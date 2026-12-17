# Dùng phản ví dụ để kiểm tra kết luận nhân quả do AI đề xuất

## 1. AI nói “hành động làm tăng chuyển đổi” — cần kiểm tra điều gì?

Một analyst yêu cầu AI xem dashboard sau khi phát hành tính năng nhắc xác nhận booking. AI trả lời:

> “Tỷ lệ confirmed booking tăng từ 20% lên 24% sau khi bật tính năng. Điều này cho thấy tính năng đã làm conversion tăng 4 điểm phần trăm. Nên mở rộng cho toàn bộ người dùng.”

Câu trả lời nghe hợp lý, có con số rõ ràng và một khuyến nghị hành động. Nhưng kết luận nhân quả có thể sai. Cùng khoảng thời gian đó có thể có mùa cao điểm, chiến dịch marketing, thay đổi giá, nguồn cung tốt hơn, thay đổi thành phần traffic hoặc cách ghi nhận event. Những yếu tố này có thể làm conversion tăng ngay cả khi tính năng không tạo thêm booking nào.

Một cách kiểm tra hữu ích là yêu cầu AI và người phân tích xây dựng **phản ví dụ**: một tình huống hợp lý trong đó dữ liệu quan sát vẫn giống những gì ta thấy, nhưng tác động nhân quả thật bằng không hoặc ngược chiều. Sau đó xác định dữ liệu nào có thể phân biệt câu chuyện do AI đề xuất với phản ví dụ đó.

**Phản ví dụ không phải là tìm một câu chuyện bất kỳ để bác bỏ AI.** Đó là một phép thử có thể kiểm tra, gắn với một giả định nhân quả cụ thể và một dấu hiệu có thể quan sát.

Trong mô-đun **DATA_ANALYTICS**, người học chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu, dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo. Bài thuộc chương **Phân tích có AI hỗ trợ** này hướng dẫn cách dùng phản ví dụ để kiểm tra kết luận nhân quả do AI đề xuất, rồi chuyển kết quả kiểm tra thành khuyến nghị có mức độ chắc chắn phù hợp.

**Tất cả tổ chức, tính năng, số liệu, thời gian và kết quả trong bài đều là dữ liệu giả định phục vụ học tập.** Không có số liệu nào đại diện cho kết quả thực tế của một sản phẩm.

## 2. Mục tiêu học tập

Sau bài học, người học có thể:

1. Tách một câu trả lời của AI thành claim mô tả, claim dự báo và claim nhân quả.
2. Xác định population, treatment, outcome, estimand, time window và counterfactual.
3. Giải thích vì sao tương quan hoặc before–after chưa đủ chứng minh nhân quả.
4. Liệt kê các giả định quan trọng của thiết kế nhân quả.
5. Tạo phản ví dụ về confounding, selection bias, reverse causality, measurement error, survivorship và interference.
6. Dùng placebo date, pre-trend, negative-control outcome và alternative comparison group để tìm dấu hiệu phản bác.
7. Nhận diện Simpson's paradox và thay đổi thành phần nhóm.
8. Phân biệt kiểm tra falsification với kiểm định xác nhận tác động.
9. Dùng AI để tạo danh sách giả thuyết cạnh tranh, không giao quyền quyết định cho AI.
10. Tái tính effect/CI bằng Python hoặc R từ bảng dữ liệu tổng hợp.
11. Ghi evidence ledger với trạng thái supported, weakened, contradicted hoặc not testable.
12. Viết kết luận và khuyến nghị có giới hạn, nêu rõ dữ liệu nào còn thiếu.

## 3. Phân biệt ba loại câu AI có thể đưa ra

| Loại câu | Ví dụ | Cần kiểm tra |
| --- | --- | --- |
| **Mô tả** | “Conversion tăng từ 20% lên 24%.” | Metric, tử số, mẫu số, thời gian, nguồn |
| **Dự báo** | “Conversion tháng sau có thể đạt 25%.” | Validation ngoài mẫu, uncertainty, drift |
| **Nhân quả** | “Tính năng làm conversion tăng 4 pp.” | Counterfactual, design, assumptions, confounding |

Một con số mô tả đúng vẫn có thể dẫn tới giải thích nhân quả sai. Bài này tập trung vào câu thứ ba. Khi AI đưa ra khuyến nghị rollout, câu nhân quả thường là mắt xích quan trọng nhất cần thử thách.

## 4. Phản ví dụ trong phân tích dữ liệu là gì?

Có hai dạng cần phân biệt:

**Phản ví dụ logic:** một tình huống thỏa những điều kiện được nêu nhưng khiến kết luận tổng quát không còn đúng. Ví dụ: “Mọi nhóm đều tăng conversion vì tính năng” bị phản bác nếu có một nhóm được đo đúng nhưng conversion không tăng.

**Phản ví dụ nhân quả/thực nghiệm:** một cơ chế thay thế có thể tạo ra cùng pattern quan sát mà không cần tác động của treatment. Ví dụ: conversion tăng sau rollout vì chiến dịch marketing đồng thời tăng traffic có ý định mua cao.

Phản ví dụ thực nghiệm hữu ích khi có:

- **Cơ chế thay thế:** điều gì khác có thể tạo ra pattern?
- **Dấu hiệu dự kiến:** nếu cơ chế đó đúng, ta sẽ thấy gì trong dữ liệu?
- **Phép thử:** dữ liệu hoặc thiết kế nào có thể kiểm tra?
- **Giới hạn:** phép thử có thể bác bỏ điều gì và không thể chứng minh điều gì?

Một phản ví dụ làm yếu một claim không nhất thiết chứng minh tác động bằng không. Nó có thể chỉ cho thấy **bằng chứng hiện tại chưa phân biệt được các cách giải thích**.

## 5. Trước khi kiểm tra, hãy viết lại claim thành một câu có thể đánh giá

Không kiểm tra một câu mơ hồ như “AI nói tính năng hiệu quả”. Viết thành cấu trúc:

> “Đối với [population], việc được gán [treatment] thay cho [control] làm thay đổi [outcome] trong [time window], đo bằng [metric], theo [estimand/design].”

Ví dụ:

> “Đối với eligible users trong đợt rollout giả định, việc được gán quy trình nhắc xác nhận mới thay cho quy trình hiện tại làm thay đổi tỷ lệ có ít nhất một booking confirmed trong 7 ngày sau assignment; tác động mục tiêu là ITT difference giữa treatment và control.”

Claim này xác định:

- **Population:** eligible users.
- **Treatment:** được gán quy trình nhắc xác nhận mới.
- **Control:** quy trình hiện tại.
- **Outcome:** có ít nhất một booking confirmed.
- **Window:** 7 ngày sau assignment.
- **Estimand:** ITT difference, treatment trừ control.

Nếu AI chỉ phân tích người đã bấm thông báo, nó đang trả lời một câu hỏi khác với tác động của việc **được gán** tính năng.

## 6. Counterfactual và potential outcomes

Với mỗi đơn vị \(i\), ký hiệu:

- \(Y_i(1)\): outcome nếu đơn vị nhận treatment.
- \(Y_i(0)\): outcome nếu đơn vị nhận control.

Individual treatment effect:

\[
\tau_i=Y_i(1)-Y_i(0).
\]

Ta không quan sát đồng thời cả hai potential outcomes của cùng một đơn vị. Đây là vấn đề **fundamental problem of causal inference**. Thiết kế nhân quả tìm cách ước lượng counterfactual chưa quan sát được bằng randomization hoặc giả định có thể biện minh.

Một phản ví dụ tốt hỏi: **điều gì có thể làm nhóm treatment có outcome cao hơn ngay cả khi tác động trung bình \(E[Y_i(1)-Y_i(0)]\) bằng 0?**

Ví dụ: treatment được bật đúng vào tuần nhu cầu tăng. Nếu không có nhóm so sánh cùng thời gian, thay đổi nhu cầu có thể bị gán nhầm cho tính năng.

## 7. Các giả định nhân quả cần thử thách

| Giả định | Ý nghĩa ngắn gọn | Phản ví dụ có thể xảy ra |
| --- | --- | --- |
| **Exchangeability** | Treatment/control có thể so sánh sau điều kiện hóa hoặc do randomization | Nhóm treatment vốn có ý định đặt thuê cao hơn |
| **Positivity** | Mỗi nhóm covariate liên quan có khả năng nhận cả hai treatment levels | Một thị trường chỉ có treatment |
| **Consistency** | Treatment được định nghĩa đủ rõ, cùng nhãn không che nhiều phiên bản khác nhau | Một số user nhận thông báo A, số khác nhận B |
| **No interference** | Treatment của một đơn vị không làm đổi outcome của đơn vị khác | Người nhận nhắc làm hết nguồn xe, ảnh hưởng control |
| **Correct measurement** | Treatment/outcome/covariates được ghi đúng | Event confirmed bị thiếu hoặc duplicate |
| **Temporal ordering** | Treatment xảy ra trước outcome | Người sắp booking được ưu tiên nhận nhắc |
| **No differential attrition** | Mất theo dõi không làm lệch so sánh | Treatment có tỷ lệ mất event cao hơn |
| **Model/design validity** | Estimator phù hợp dữ liệu và cấu trúc | Dùng standard error độc lập cho dữ liệu cluster |

Không phải phép thử nào cũng kiểm chứng trực tiếp được một giả định. Hãy ghi rõ **assumption, observable implication, test và residual uncertainty**.

## 8. DAG giúp nhìn ra câu chuyện thay thế

Một DAG minh họa cho trường hợp treatment không được randomize:

~~~mermaid
flowchart LR
    U["Ý định đặt thuê ban đầu"] --> T["Nhận / thấy nhắc xác nhận"]
    U --> Y["Booking confirmed D7"]
    C["Campaign / mùa cao điểm"] --> T
    C --> Y
    T --> Y
    P["Giá và nguồn cung"] --> Y
~~~

Trong sơ đồ:

- Tác động cần quan tâm là đường \(T\rightarrow Y\).
- Ý định ban đầu \(U\) có thể ảnh hưởng cả khả năng thấy nhắc và booking.
- Campaign \(C\) có thể thay đổi cả treatment exposure và outcome.
- Giá/nguồn cung \(P\) có thể làm outcome thay đổi cùng thời điểm.

Nếu AI chỉ thấy người đã mở thông báo có conversion cao, đường \(U\rightarrow T\) và \(U\rightarrow Y\) là một lời giải thích thay thế. Nếu AI chỉ so trước/sau, campaign và mùa cao điểm có thể là confounders theo thời gian.

## 9. Quy trình dùng phản ví dụ để kiểm tra claim AI

1. **Chụp claim:** lưu nguyên văn kết luận, dữ liệu và thời điểm AI tạo câu trả lời.
2. **Chuẩn hóa estimand:** xác định population, treatment, outcome, window và comparator.
3. **Liệt kê assumptions:** randomization, exchangeability, consistency, positivity, measurement, no interference.
4. **Tạo alternative data-generating stories:** mỗi story phải giải thích được pattern quan sát.
5. **Dự đoán dấu hiệu:** nếu alternative đúng, dữ liệu nào sẽ khác?
6. **Thiết kế test:** placebo, negative control, pre-trend, stratification, sensitivity hoặc experiment.
7. **Tính lại bằng dữ liệu:** truy vấn độc lập, không dựa hoàn toàn vào bảng AI tóm tắt.
8. **Đánh giá test:** hỗ trợ, làm yếu, mâu thuẫn hay không đủ khả năng phân biệt?
9. **Cập nhật claim:** sửa phạm vi, mức chắc chắn và khuyến nghị.
10. **Lưu evidence ledger:** ai kiểm, source/version, test result, limitation và decision.

Không bắt đầu bằng câu hỏi “AI đúng hay sai?”. Hãy bắt đầu bằng “**những cách giải thích nào còn phù hợp với dữ liệu hiện tại?**”

## 10. Danh mục phản ví dụ nên xem xét

| Nhóm phản ví dụ | Câu hỏi kiểm tra |
| --- | --- |
| **Seasonality/trend** | Outcome có tăng ở nhóm không nhận treatment cùng thời gian không? |
| **Concurrent intervention** | Có campaign, giá hoặc policy thay đổi đồng thời không? |
| **Selection bias** | Người nhận/nhìn thấy treatment có khác từ trước không? |
| **Reverse causality** | Outcome/ý định có khiến treatment được gửi hoặc được nhìn thấy không? |
| **Composition/Simpson** | Tỷ trọng các nhóm có thay đổi giữa treatment/control không? |
| **Measurement error** | Logging hoặc định nghĩa metric có đổi khi rollout không? |
| **Survivorship/attrition** | Ai biến mất khỏi dữ liệu và vì sao? |
| **Regression to the mean** | Hành động có được bật sau một giai đoạn outcome bất thường thấp/cao không? |
| **Spillover/interference** | Treatment có ảnh hưởng control qua supply, staff hoặc network không? |
| **Model/specification** | Kết luận có phụ thuộc cách điều chỉnh hoặc functional form không? |
| **Multiple testing** | AI có chọn metric/subgroup/window thuận lợi sau khi thử nhiều lựa chọn không? |
| **Placebo/negative control** | Có “tác động” ở thời điểm hoặc outcome không thể bị treatment ảnh hưởng không? |

Danh sách này là điểm khởi đầu. Chọn phản ví dụ theo cơ chế thực tế của sản phẩm và thiết kế, không chạy mọi phép thử một cách máy móc.

## 11. Ví dụ chính: conversion tăng ở cả treatment và control

AI phân tích một rollout giả định bằng cách so sánh treatment market trước và sau:

| Nhóm | Kỳ trước | Kỳ sau | Chênh lệch |
| --- | ---: | ---: | ---: |
| **Treatment market T** | 20,0% | 24,0% | **+4,0 pp** |
| **Comparison market C** | 19,0% | 23,0% | **+4,0 pp** |

AI chỉ nhìn T và kết luận tính năng làm conversion tăng **+4,0 pp**. Nhưng C cũng tăng đúng **+4,0 pp** trong cùng thời gian.

Nếu xu hướng chung là nguyên nhân và hai nhóm có xu hướng song song, ước lượng difference-in-differences:

\[
\widehat{DiD}
=(24\%-20\%)-(23\%-19\%)
=4\%-4\%
=\boxed{0\ \mathrm{pp}}.
\]

Đây là một **phản ví dụ cho cách diễn giải before–after**: dữ liệu tương thích với câu chuyện rằng nhu cầu chung tăng, còn tính năng không tạo thêm uplift.

## 12. Tính difference-in-differences đúng dấu

Ký hiệu:

- \(Y_{T,pre}=0{,}20\)
- \(Y_{T,post}=0{,}24\)
- \(Y_{C,pre}=0{,}19\)
- \(Y_{C,post}=0{,}23\)

Công thức:

\[
\widehat{DiD}
=(Y_{T,post}-Y_{T,pre})
-(Y_{C,post}-Y_{C,pre}).
\]

Thay số:

\[
=(0{,}24-0{,}20)-(0{,}23-0{,}19)=0.
\]

**DiD bằng 0 không chứng minh tác động thật bằng 0.** Nó cho thấy trong bộ số liệu toy này, chênh lệch tăng trưởng giữa hai nhóm bằng 0. Diễn giải nhân quả còn phụ thuộc parallel trends, không có cú sốc riêng của treatment, thành phần nhóm ổn định, không spillover và các giả định khác.

## 13. CI minh họa cho bốn tỷ lệ độc lập

Để thực hành số học, giả sử mỗi ô có 10.000 users độc lập. Standard error đơn giản của DiD là:

\[
SE(\widehat{DiD})=
\sqrt{
\sum_{g\in\{T,C\},t\in\{pre,post\}}
\frac{\widehat p_{g,t}(1-\widehat p_{g,t})}{n_{g,t}}
}.
\]

Thay bốn tỷ lệ 0,20; 0,24; 0,19; 0,23 và \(n=10000\):

\[
SE\approx0{,}0082061.
\]

Wald interval 95%:

\[
0\pm1{,}96(0{,}0082061)
\approx[-0{,}016084;\ +0{,}016084].
\]

\[
\boxed{CI_{95\%}\approx[-1{,}608;\ +1{,}608]\ \mathrm{pp}.}
\]

Đây chỉ là phép tính **đơn giản cho bốn tỷ lệ độc lập**. Dữ liệu DiD thực tế thường có nhiều kỳ, panel/cluster và tương quan theo thời gian; phải dùng standard error phù hợp với đơn vị treatment và thiết kế. Không dùng Wald độc lập này để phân tích rollout theo market nếu market là đơn vị được can thiệp.

## 14. Một phản ví dụ khác: DiD dương nhưng vẫn có cú sốc riêng

Giả sử treatment market đồng thời nhận một chiến dịch marketing, còn comparison market không nhận:

| Nhóm | Trước | Sau | Chênh lệch |
| --- | ---: | ---: | ---: |
| **Treatment T** | 20,0% | 25,0% | **+5,0 pp** |
| **Comparison C** | 19,0% | 23,0% | **+4,0 pp** |

DiD:

\[
(25\%-20\%)-(23\%-19\%)=\boxed{+1{,}0\ \mathrm{pp}}.
\]

AI có thể nói “tính năng tạo +1 pp”. Nhưng một phản ví dụ hợp lý là:

- Xu hướng chung làm cả hai market tăng +4 pp.
- Chiến dịch marketing riêng tại T tạo thêm +1 pp.
- Tính năng nhắc xác nhận có tác động bằng 0.

Khi đó dữ liệu vẫn cho DiD +1 pp, nhưng tác động được gán cho tính năng thực chất do campaign. **Parallel trends bị vi phạm bởi cú sốc khác biệt cùng thời điểm.**

Phép kiểm tra cần thêm: lịch campaign, nguồn traffic, giá, supply, pre-trend, nhóm comparison khác hoặc thiết kế randomize campaign/tính năng riêng biệt.

## 15. Vì sao một comparison group không tự bảo đảm nhân quả?

Một nhóm so sánh chỉ hữu ích nếu nó đại diện hợp lý cho xu hướng counterfactual của nhóm treatment. Kiểm tra:

- Các xu hướng outcome trước treatment có tương đồng không?
- Population và eligibility có ổn định không?
- Có campaign, giá, supply, policy hoặc staffing thay đổi khác nhau không?
- Có spillover từ treatment sang control không?
- Có thay đổi cách thu thập dữ liệu khác nhau giữa hai nhóm không?
- Có nhiều nhóm comparison hợp lý và kết quả có nhạy với lựa chọn nhóm không?

Một chart pre-trend phẳng hoặc một kiểm định không có ý nghĩa thống kê **không chứng minh parallel trends**. Đó chỉ là bằng chứng hạn chế về một phần giả định; cần lý do thiết kế và hiểu biết nghiệp vụ.

## 16. Phản ví dụ về selection bias: người nhìn thấy tính năng vốn đã khác

AI có thể so sánh:

- Người dùng đã thấy thông báo: conversion 28%.
- Người dùng không thấy thông báo: conversion 16%.

Rồi kết luận exposure làm conversion tăng 12 pp. Nhưng người thường xuyên mở app, có nhu cầu cao, có booking đang chờ hoặc đã sẵn sàng xác nhận có thể vừa dễ thấy thông báo vừa dễ hoàn tất booking.

Sơ đồ:

~~~mermaid
flowchart LR
    U["Ý định / mức độ tương tác trước treatment"] --> E["Đã thấy thông báo"]
    U --> Y["Confirmed booking"]
    E --> Y
~~~

Chênh lệch 28%−16% trộn tác động có thể có của exposure với khác biệt sẵn có giữa hai nhóm. Nếu assignment ban đầu được randomize, ITT phải so **tất cả người được gán T với tất cả người được gán C**, không chỉ người thực sự thấy thông báo.

## 17. Post-treatment selection và collider bias

Exposure, click, adoption hoặc completion một bước trung gian thường xảy ra **sau assignment**. Lọc theo biến sau treatment có thể làm mất lợi ích của randomization hoặc tạo liên hệ giả.

Ví dụ:

- Assignment T ảnh hưởng khả năng thấy thông báo E.
- Mức độ quan tâm U cũng ảnh hưởng E và booking Y.
- Khi chỉ giữ E=1, ta điều kiện hóa trên một biến chịu ảnh hưởng từ cả T và U.

Kết quả có thể làm T và U liên hệ trong mẫu đã lọc, dù chúng độc lập trước assignment. Vì thế:

- **ITT:** câu hỏi tác động của việc được gán treatment.
- **As-treated:** kết quả theo treatment thực nhận; dễ confounding.
- **Per-protocol:** kết quả trong nhóm tuân thủ protocol; cần assumptions và phương pháp phù hợp.
- **Complier effect/CACE:** estimand khác, thường cần instrumental-variable assumptions.

Không đổi ITT sang exposed-only rồi tiếp tục gọi kết quả là randomized causal effect.

## 18. Phản ví dụ về reverse causality

AI có thể cho rằng người nhận nhắc xác nhận có khả năng hoàn tất booking cao hơn. Nhưng hệ thống có thể gửi nhắc ưu tiên cho người đã có tín hiệu sắp hoàn tất, hoặc người dùng mở app vì đã định xác nhận.

Hai chiều quan hệ:

- Giả thuyết: reminder \(\rightarrow\) completion.
- Phản ví dụ: intent/completion readiness \(\rightarrow\) reminder exposure.

Để phân biệt:

- Kiểm tra timestamp assignment, send, delivery, exposure và outcome.
- Xác minh eligibility/trigger được quyết định trước outcome.
- Xem assignment log có random hay dựa trên score.
- Kiểm tra outcome trước thời điểm exposure.
- Nếu khả thi, randomize **assignment/encouragement**, không randomize việc người dùng có tự click hay không.

Nếu event timestamp chỉ là ingestion time, thứ tự thời gian có thể bị đảo giả tạo. Cần phân biệt event time với warehouse arrival time.

## 19. Simpson's paradox: kết luận tổng hợp đảo chiều trong từng nhóm

Giả sử treatment và control có tỷ trọng người mới/người quay lại rất khác:

| Nhóm | Control: thành công / tổng | Rate C | Treatment: thành công / tổng | Rate T |
| --- | ---: | ---: | ---: | ---: |
| **Người mới** | 800 / 8.000 | **10%** | 180 / 2.000 | **9%** |
| **Người quay lại** | 800 / 2.000 | **40%** | 3.120 / 8.000 | **39%** |
| **Tổng** | 1.600 / 10.000 | **16%** | 3.300 / 10.000 | **33%** |

Trong từng nhóm, treatment thấp hơn control **1 pp**. Nhưng aggregate treatment cao hơn **17 pp** vì treatment chứa nhiều người quay lại, vốn có baseline conversion cao hơn.

Đây là phản ví dụ mạnh đối với kết luận từ aggregate rate khi allocation không cân bằng hoặc population khác nhau. Cần:

- Xem counts và tỷ trọng từng segment.
- Xác định segment là biến pre-treatment hay post-treatment.
- Chuẩn hóa về một population/mix chung nếu mục tiêu là so sánh có điều kiện phù hợp.
- Nếu treatment được randomize đúng trong cùng population, kiểm tra randomization và variation; không tự động điều chỉnh mọi biến sau treatment.

Không chỉ báo “đã kiểm tra segment” mà không đưa ra denominator, effect và uncertainty từng nhóm.

## 20. Phản ví dụ về regression to the mean

Một nhóm có conversion giảm bất thường trong tuần trước. Nhóm quản lý bật tính năng mới ngay sau tuần thấp đó. Tuần kế tiếp conversion trở lại gần mức thông thường.

AI so tuần thấp với tuần sau và gọi phần phục hồi là lift của tính năng. Nhưng các giá trị cực đoan thường có xu hướng gần trung bình hơn ở lần đo tiếp theo, ngay cả khi không can thiệp.

Phép thử:

- Xem nhiều tuần trước rollout, không chỉ tuần thấp nhất.
- Chọn comparison group có điều kiện tương tự.
- Kiểm tra liệu action có được quyết định chính vì outcome bất thường không.
- Thử placebo date và kiểm tra các lần phục hồi tự nhiên ở kỳ khác.

Không chọn baseline ở thời điểm xấu nhất nếu không có lý do định trước.

## 21. Phản ví dụ về measurement error và thay đổi logging

Giả sử trước rollout, một booking chỉ được ghi nhận khi backend xác nhận trạng thái cuối. Sau rollout, client event “confirmation_success” được thêm vào dashboard và được đếm như booking confirmed. Numerator có thể tăng dù hành vi thật không đổi.

Ví dụ aggregate:

| Kỳ | Confirmed theo backend source | Client events được thêm nhầm | Dashboard đếm |
| --- | ---: | ---: | ---: |
| Trước | 2.000 | 0 | 2.000 |
| Sau | 2.000 | 400 | 2.400 |

Dashboard tăng 20% lên 24% trên denominator 10.000, nhưng authoritative confirmed bookings không đổi.

Kiểm tra:

- Metric contract và source-of-truth có thay đổi không?
- Event schema/version có đổi cùng ngày rollout không?
- Có duplicate, retry, client/server double counting không?
- Có reconciliation với booking state table hoặc finance/operations records không?
- Backfill hoặc late-arriving events có khác nhau theo kỳ/arm không?

Nếu đo sai outcome, mô hình nhân quả tinh vi cũng không cứu được kết luận.

## 22. Phản ví dụ về survivorship và differential attrition

Một AI có thể chỉ phân tích những người còn xuất hiện trong dữ liệu đến D7. Nếu treatment khiến một nhóm user mất tracking, còn control vẫn có đầy đủ event, mẫu phân tích sau treatment không còn đại diện như ban đầu.

Ví dụ:

- Treatment users có app crash và mất event ở nhóm ít tương tác.
- Control users có log đầy đủ.
- Dashboard chỉ giữ người có activity event.
- Conversion trong tập còn lại tăng, vì những user ít tương tác bị loại khỏi denominator.

Kiểm tra:

- Cohort flow từ eligible/assigned tới observed outcome.
- Missingness/attrition theo arm và pre-treatment covariates.
- Tỷ lệ user không có event và trạng thái source completeness.
- Sensitivity bounds nếu outcome bị thiếu không ngẫu nhiên.
- Đối soát denominator theo assignment log, không theo activity log.

**Không có event** không tự động đồng nghĩa **không chuyển đổi** nếu pipeline chưa complete.

## 23. Phản ví dụ về interference và spillover

Giả sử reminder làm nhiều người trong treatment hoàn tất booking nhanh hơn. Nguồn xe có giới hạn; những booking này chiếm xe mà control users có thể đã thuê. Khi đó treatment ảnh hưởng cả outcome của người khác.

No-interference assumption bị vi phạm:

\[
Y_i=Y_i(Z_i,\ Z_{-i}),
\]

outcome của user i có thể phụ thuộc assignment của những user khác.

Ví dụ khác:

- Nhân viên support được đào tạo cho treatment và thay đổi cách phục vụ control.
- Một chương trình referral khiến người treatment mời bạn bè ở control.
- Giá/supply thay đổi ở cấp market do treatment traffic tăng.

Kiểm tra:

- Xác định unit randomization: user, household, seller, location hay market.
- Đo mức exposure của control với treatment.
- Theo dõi capacity, inventory, queue và network spillover.
- Cân nhắc cluster randomization hoặc saturation design.
- Báo tác động trực tiếp và tác động hệ thống nếu estimand yêu cầu.

Một thử nghiệm user-level không luôn trả lời được tác động khi triển khai toàn thị trường.

## 24. Placebo date: áp dụng ngày can thiệp giả

Nếu action thật bắt đầu ở tuần 5, thử giả định action bắt đầu ở tuần 3, khi thực tế chưa có action. Nếu mô hình vẫn tìm thấy “effect” ở placebo date, điều đó cảnh báo trend, seasonality hoặc cấu trúc mô hình có thể tạo ra hiệu ứng giả.

Một placebo date test:

1. Chọn ngày giả **trước treatment thật** theo quy tắc định trước.
2. Giữ logic metric và estimator như phân tích chính.
3. Ước lượng effect ở cửa sổ placebo.
4. Xem estimate và CI có cho thấy “tác động” không hợp lý không.
5. Báo cả các placebo đã thử, không chỉ chọn placebo cho kết quả đẹp.

Placebo test có thể làm yếu mô hình nếu phát hiện effect giả. Không có effect placebo cũng không chứng minh treatment effect thật là causal.

## 25. Negative-control outcome

Một negative-control outcome là kết quả **không có cơ chế hợp lý để bị treatment ảnh hưởng trong cửa sổ đang xét**, nhưng có thể phản ánh cùng nguồn confounding hoặc bias.

Ví dụ với reminder xác nhận booking:

- Outcome chính: booking confirmed D7 sau assignment.
- Một metric lịch sử **trước assignment** là placebo outcome/temporal negative control: treatment tương lai không thể gây ra nó.
- Một **negative-control outcome** khác có thể là kết quả độc lập mà reminder không có cơ chế tác động, nhưng chịu chung nguồn confounding với outcome chính.

Nếu mô hình cho thấy treatment “tác động” lên outcome xảy ra **trước treatment**, đó là dấu hiệu selection, leakage hoặc time alignment sai.

Chọn negative control cẩn thận:

- Không chọn outcome có thể chịu ảnh hưởng gián tiếp từ treatment.
- Nêu lý do cơ chế khiến outcome được xem là unaffected.
- Giữ cùng nguồn confounding nếu mục đích là phát hiện bias.
- Không coi một negative control duy nhất là chứng minh mọi confounding đã được loại bỏ.

## 26. Negative-control exposure và outcome trước treatment

Một negative-control exposure có thể là một treatment giả trong tương lai, dùng để kiểm tra liệu assignment tương lai có liên hệ với outcome trong quá khứ hay không.

Ví dụ:

- Xếp user vào nhóm sẽ nhận reminder ở tuần 5.
- Dùng nhóm này để so sánh booking trong tuần 3–4, khi chưa có reminder.
- Nếu nhóm “sẽ được treatment” đã có outcome khác trước đó, khả năng có selection hoặc nhóm không tương đương.

Đây là **falsification check**, không phải một estimand treatment effect. Kết quả khác 0 gợi ý vấn đề; kết quả gần 0 không bảo đảm mọi giả định khác đều đúng.

## 27. Pre-trend và event-study leads

Với DiD nhiều kỳ, có thể ước lượng hiệu ứng theo thời gian tương đối với ngày treatment:

\[
Y_{it}=\alpha_i+\lambda_t+
\sum_{k\ne -1}\beta_k
I(t-T_i=k)+\epsilon_{it}.
\]

Các hệ số ở kỳ **trước treatment** (leads) đáng lẽ không cho thấy một xu hướng khác biệt có hệ thống nếu parallel trends hợp lý.

Kiểm tra:

- Plot estimates và confidence intervals cho từng lead/lag.
- Định nghĩa kỳ tham chiếu rõ.
- Cluster standard errors theo unit treatment phù hợp.
- Kiểm tra anticipation: người dùng/đội vận hành có biết rollout trước ngày bật không?
- Không kết luận parallel trends chỉ vì lead coefficients “không significant”; power thấp cũng có thể không phát hiện được sai lệch.

Pre-trend là một phần bằng chứng về thiết kế, không phải giấy chứng nhận causal validity.

## 28. Alternative comparison groups và sensitivity

Một kết luận có thể phụ thuộc vào việc chọn comparison group. Hãy thử các nhóm có lý do nghiệp vụ:

- Thị trường tương tự về xu hướng trước action.
- Kênh hoặc cohort không đủ điều kiện nhận action.
- Nhóm rollout muộn nếu thời điểm rollout được phân bổ phù hợp.
- Synthetic control/donor pool nếu có nhiều đơn vị so sánh.

Báo:

- Tiêu chí chọn từng nhóm.
- Pre-trend và mức độ tương đồng.
- Ước lượng với từng comparator.
- Những comparator nào không phù hợp và vì sao.

Không chọn comparator sau khi xem effect để tìm kết quả có lợi. Nếu kết quả đổi dấu giữa các nhóm hợp lý, hãy hạ mức chắc chắn và tìm nguyên nhân.

## 29. Alternative specifications và researcher degrees of freedom

AI có thể thử nhiều lựa chọn:

- D1, D7, D14 hoặc D30.
- User-level, booking-level hoặc session-level.
- Nhiều exclusion rules.
- Nhiều cách xử lý missing.
- Nhiều subgroup và model forms.

Nếu chỉ báo specification có effect dương lớn nhất, kết luận bị selection bias do phân tích. Hãy:

1. Định trước primary metric, window và estimator.
2. Liệt kê sensitivity analyses và lý do chọn.
3. Báo toàn bộ kết quả đã thử theo nhóm.
4. Điều chỉnh multiplicity hoặc ghi exploratory.
5. Xác nhận lại trên sample/period độc lập khi có thể.

Robustness không có nghĩa “thử mọi thứ cho đến khi kết quả đẹp”. Nó là kiểm tra có kế hoạch xem kết luận phụ thuộc giả định nào.

## 30. Bảng ánh xạ phản ví dụ sang phép thử

| Phản ví dụ | Dấu hiệu cần tìm | Phép thử/nguồn dữ liệu |
| --- | --- | --- |
| Seasonality | Cùng kỳ control cũng tăng | Holdout, time controls, comparison |
| Campaign đồng thời | Campaign chỉ tác động treatment market | Campaign calendar, alternate control |
| Selection bias | Exposure liên hệ với intent trước treatment | Assignment log, pre-treatment covariates |
| Reverse causality | Outcome/intent xảy ra trước exposure | Event timestamps, placebo outcome |
| Simpson/composition | Segment weights đổi | Stratified rates, standardization |
| Measurement change | Event schema/source thay đổi | Schema diff, backend reconciliation |
| Attrition | Missingness khác giữa arm | Cohort flow, source completeness |
| Regression to mean | Action bắt đầu sau kỳ cực đoan | Nhiều kỳ pre, placebo date |
| Interference | Control bị spillover/capacity effect | Network/market exposure, cluster design |
| Model dependence | Effect đổi theo spec hợp lý | Pre-specified sensitivity |
| Multiple testing | Nhiều metric/subgroup được thử | Analysis history, correction/replication |

## 31. Dùng AI để sinh phản ví dụ có cấu trúc

Đừng chỉ hỏi AI: “Kết luận này có đúng không?”. Hãy yêu cầu AI nêu những cơ chế có thể tạo ra cùng dữ liệu quan sát.

Prompt mẫu:

~~~text
Bạn là reviewer phản biện một kết luận nhân quả.

Claim:
[Dán claim nguyên văn]

Thiết kế và dữ liệu:
[Population, treatment, control, outcome, window, estimator, counts]

Hãy:
1. Viết lại estimand chính xác.
2. Liệt kê assumptions cần để diễn giải nhân quả.
3. Tạo ít nhất 8 phản ví dụ có cơ chế rõ, trong đó có trường hợp effect thật bằng 0 hoặc âm.
4. Với từng phản ví dụ, nêu dấu hiệu có thể quan sát.
5. Đề xuất phép thử và dữ liệu cần có.
6. Nêu điều gì sẽ làm claim yếu đi và điều gì không thể kết luận.
7. Phân biệt falsification test với bằng chứng xác nhận.

Không giả vờ đã truy cập dữ liệu hoặc chạy kiểm định.
Không tạo số liệu, citation hay nguồn không được cung cấp.
Không chọn một kết quả thuận lợi làm kết luận cuối.
~~~

AI nên trả ra **giả thuyết cạnh tranh và kế hoạch kiểm tra**, không phải một danh sách câu chuyện không thể kiểm chứng.

## 32. Prompt để AI tự tìm điểm yếu trong DAG

~~~text
Đây là DAG và claim nhân quả của tôi:
[Dán DAG, định nghĩa biến và estimand]

Hãy kiểm tra:
- Confounders còn thiếu?
- Biến nào là mediator hoặc collider?
- Có biến post-treatment nào bị điều chỉnh nhầm?
- Có đường reverse causality?
- Có spillover/interference?
- Đơn vị assignment có phù hợp đơn vị inference?
- Có positivity hoặc overlap problem?

Với mỗi nhận xét, hãy nêu đường đi trong DAG,
observable implication, dữ liệu cần để kiểm tra,
và phần nào vẫn cần chuyên gia quyết định.
~~~

Yêu cầu AI nêu rõ biến nào đo **trước** và **sau** treatment. Một biến có tên giống nhau nhưng thời điểm đo khác có thể có vai trò nhân quả khác.

## 33. Prompt để xếp hạng phép thử

~~~text
Từ danh sách phản ví dụ dưới đây:
[Danh sách alternative explanations]

Hãy lập bảng:
1. Mức độ nghiêm trọng nếu đúng.
2. Mức độ hợp lý theo bối cảnh nghiệp vụ.
3. Dữ liệu hiện có để kiểm tra.
4. Phép thử có khả năng phân biệt cao nhất.
5. Chi phí/thời gian lấy dữ liệu.
6. Hạn chế của phép thử.

Ưu tiên kiểm tra những phản ví dụ có thể làm đổi quyết định.
Không gán xác suất số học nếu không có cơ sở.
~~~

Ưu tiên không chỉ theo “AI nghĩ có khả năng cao”, mà theo **mức độ có thể đảo quyết định** và khả năng kiểm tra bằng dữ liệu.

## 34. Prompt để phản biện code và truy vấn do AI sinh

~~~text
Đây là SQL/Python/R do AI đề xuất:
[Dán code đã loại secrets và dữ liệu nhạy cảm]

Hãy rà:
- Grain của từng bảng và join cardinality.
- Numerator/denominator có cùng population không.
- Duplicate, null, pending và late events.
- Timezone, time origin, window boundary.
- Filter có dùng biến post-treatment không.
- Assignment, crossover và exclusions.
- Có thể tạo outcome leakage hoặc survivorship bias không.
- Có invariant/test nào cần thêm?

Trả lại test cases nhỏ và lý do; không tuyên bố code chạy
nếu chưa thực sự được thực thi trong môi trường phù hợp.
~~~

Một truy vấn chạy không lỗi vẫn có thể đếm sai đơn vị hoặc join nhân bản dòng. Reviewer cần kiểm tra **logic và dữ liệu**, không chỉ syntax.

## 35. Đánh giá chất lượng phản ví dụ AI tạo ra

| Tiêu chí | Phản ví dụ tốt | Phản ví dụ yếu |
| --- | --- | --- |
| **Cơ chế** | Nêu đường gây sai lệch cụ thể | Chỉ nói “có thể còn yếu tố khác” |
| **Dấu hiệu** | Nêu observable implication | Không thể biết điều gì sẽ xuất hiện |
| **Phép thử** | Chỉ rõ dữ liệu và estimator | Chỉ yêu cầu “kiểm tra thêm” |
| **Thời điểm** | Phân biệt pre/post treatment | Trộn mediator và confounder |
| **Khả năng bác bỏ** | Nêu test có thể làm claim yếu | Mọi kết quả đều được diễn giải là đúng |
| **Giới hạn** | Nói test không chứng minh điều gì | Gọi một placebo pass là bằng chứng tuyệt đối |
| **Tính độc lập** | Không dựa vào cùng kết luận AI đã đưa | Lặp lại số liệu và lời giải thích AI |

Một phản ví dụ chất lượng phải có khả năng **thua cuộc trước dữ liệu**. Nếu không có kết quả nào có thể làm nó sai, đó chưa phải giả thuyết kiểm chứng được.

## 36. Bằng chứng phản bác không đồng nghĩa bằng chứng không có tác động

Các trạng thái kết luận:

| Trạng thái | Ý nghĩa |
| --- | --- |
| **Supported under stated assumptions** | Kết quả phù hợp claim trong phạm vi thiết kế và assumptions đã nêu |
| **Weakened** | Một hoặc nhiều phản ví dụ còn hợp lý, hoặc test làm giả định kém đáng tin |
| **Contradicted** | Dữ liệu/logic mâu thuẫn trực tiếp với claim như đã viết |
| **Not testable with current data** | Thiếu nguồn, biến, thời gian hoặc comparator |
| **Inconclusive** | Khoảng bất định quá rộng hoặc các giải thích chưa phân biệt được |

Ví dụ: placebo outcome có “effect” trước treatment làm yếu diễn giải nhân quả; điều đó không chứng minh treatment effect sau treatment bằng 0. Tương tự, CI chứa 0 không chứng minh không có tác động.

## 37. Evidence ledger: nối claim, phản ví dụ và quyết định

| ID | Claim AI | Phản ví dụ | Phép thử | Kết quả | Trạng thái |
| --- | --- | --- | --- | --- | --- |
| C01 | Reminder làm D7 tăng 4 pp | Seasonality | Comparison cùng kỳ | C cũng tăng 4 pp | Weakened |
| C02 | Reminder làm D7 tăng 4 pp | Campaign riêng tại T | Campaign calendar/alternate control | Chưa có dữ liệu | Not testable |
| C03 | Exposure làm tăng conversion | User intent gây cả exposure và conversion | Assignment/pre-treatment covariates | Exposed-only comparison | Weakened |
| C04 | Effect xuất hiện sau rollout | Logging đổi cùng thời điểm | Backend reconciliation/schema diff | Chưa xác minh | Not testable |

Ledger thật nên có thêm source, data as-of, query/code version, reviewer, ngày chạy và link đến output. Không đánh dấu PASS chỉ vì AI tự đánh giá câu trả lời của nó.

## 38. Python: tính DiD và Wald interval cho ví dụ chính

Đoạn mã dùng pandas và Python standard library. Mỗi hàng là một aggregate cell giả định độc lập:

~~~python
from math import sqrt, isclose
import pandas as pd

df = pd.DataFrame([
    {"group": "T", "period": "pre",  "n": 10_000, "y": 2_000},
    {"group": "T", "period": "post", "n": 10_000, "y": 2_400},
    {"group": "C", "period": "pre",  "n": 10_000, "y": 1_900},
    {"group": "C", "period": "post", "n": 10_000, "y": 2_300},
])

df["rate"] = df["y"] / df["n"]
rates = df.pivot(index="group", columns="period", values="rate")

change_t = rates.loc["T", "post"] - rates.loc["T", "pre"]
change_c = rates.loc["C", "post"] - rates.loc["C", "pre"]
did = change_t - change_c

se = sqrt(
    sum(
        row.rate * (1-row.rate) / row.n
        for row in df.itertuples()
    )
)
ci = (did-1.96*se, did+1.96*se)

assert isclose(change_t, .04)
assert isclose(change_c, .04)
assert isclose(did, 0.0)
assert isclose(se, .008206095295571458)
assert isclose(ci[0], -.016083946779320057)
assert isclose(ci[1], .016083946779320057)

print({
    "rates": rates.to_dict(),
    "treatment_change_pp": 100*change_t,
    "comparison_change_pp": 100*change_c,
    "did_pp": 100*did,
    "simple_wald_ci_pp": [100*ci[0], 100*ci[1]],
})
~~~

Kết quả:

| Đại lượng | Kết quả |
| --- | ---: |
| T trước → sau | 20% → 24% |
| C trước → sau | 19% → 23% |
| T change | +4 pp |
| C change | +4 pp |
| DiD | **0 pp** |
| Wald CI minh họa | **[−1,608; +1,608] pp** |

Đây là standard error của bốn tỷ lệ độc lập. Với market-level rollout, cần inference ở cấp market/cluster và nhiều kỳ trước/sau; không dùng phép tính đơn giản này làm kết luận production.

## 39. R base: tính lại DiD

~~~r
cells <- data.frame(
  group = c("T", "T", "C", "C"),
  period = c("pre", "post", "pre", "post"),
  n = c(10000, 10000, 10000, 10000),
  y = c(2000, 2400, 1900, 2300)
)

cells$rate <- cells$y / cells$n
get_rate <- function(g, p) {
  cells$rate[cells$group == g & cells$period == p]
}

change_t <- get_rate("T", "post") - get_rate("T", "pre")
change_c <- get_rate("C", "post") - get_rate("C", "pre")
did <- change_t - change_c
se <- sqrt(sum(cells$rate * (1-cells$rate) / cells$n))
ci <- did + c(-1, 1) * 1.96 * se

stopifnot(
  abs(change_t - .04) < 1e-12,
  abs(change_c - .04) < 1e-12,
  abs(did) < 1e-12,
  abs(se - .008206095295571458) < 1e-12
)

cat("T change pp:", 100*change_t, "\n")
cat("C change pp:", 100*change_c, "\n")
cat("DiD pp:", 100*did, "\n")
cat("Simple Wald CI pp:", 100*ci, "\n")
~~~

Python và R kiểm tra cùng một phép tính, không tạo thêm bằng chứng nhân quả. Hai ngôn ngữ cho cùng kết quả không sửa được một comparison group sai.

## 40. Python: tái hiện Simpson's paradox

~~~python
import pandas as pd

segments = pd.DataFrame([
    {"arm": "C", "segment": "new",      "n": 8000, "y": 800},
    {"arm": "C", "segment": "returning","n": 2000, "y": 800},
    {"arm": "T", "segment": "new",      "n": 2000, "y": 180},
    {"arm": "T", "segment": "returning","n": 8000, "y": 3120},
])
segments["rate"] = segments["y"] / segments["n"]

by_segment = segments.pivot(
    index="segment", columns="arm", values="rate"
)
totals = segments.groupby("arm")[["y", "n"]].sum()
totals["rate"] = totals["y"] / totals["n"]

assert by_segment.loc["new", "T"] < by_segment.loc["new", "C"]
assert by_segment.loc["returning", "T"] < by_segment.loc["returning", "C"]
assert totals.loc["T", "rate"] > totals.loc["C", "rate"]

print("By segment:\n", by_segment)
print("Aggregate:\n", totals)
~~~

Kết quả kiểm tra: treatment thấp hơn trong từng segment nhưng cao hơn khi gộp. Đây là dấu hiệu cần xem composition và thiết kế phân bổ trước khi đưa ra claim nhân quả.

## 41. Kiểm tra robustness mà không biến thành tìm kết quả đẹp

Một robustness plan có thể gồm:

- Primary outcome và estimator đã định trước.
- Một số time windows có ý nghĩa nghiệp vụ.
- Alternative comparison groups có lý do.
- Placebo dates/outcomes.
- Pre-trend và event-study leads.
- Missingness/attrition sensitivity.
- Negative controls.
- Alternative reasonable model specifications.
- Sensitivity với unmeasured confounding khi phù hợp.

Mỗi phép thử phải có **câu hỏi và cách diễn giải trước khi xem kết quả**. Nếu thử 30 biến thể rồi chỉ báo biến thể ủng hộ AI, đó là selective reporting, không phải robustness.

## 42. Sensitivity với unmeasured confounding

Trong dữ liệu quan sát, có thể còn confounder không đo được. Một phân tích sensitivity hỏi:

> “Một yếu tố chưa quan sát cần mạnh đến mức nào để giải thích hết estimate?”

Các cách làm tùy thiết kế:

- Quantitative bias analysis với mức prevalence/association giả định.
- E-value cho một số loại risk ratio và assumptions phù hợp.
- Rosenbaum bounds trong matched observational studies.
- Sensitivity của DiD với deviations khỏi parallel trends.
- Bounds cho missing outcomes hoặc attrition.

Không áp dụng một con số sensitivity như phép màu chung cho mọi estimator. Ghi rõ **estimand, effect measure, assumptions và giới hạn phương pháp**.

## 43. Phản ví dụ về model specification

AI có thể chọn regression với nhiều covariates và tuyên bố hệ số treatment là causal. Nhưng:

- Có thể bỏ sót confounder.
- Có thể điều chỉnh nhầm mediator.
- Có thể điều kiện hóa collider.
- Functional form có thể sai.
- Extrapolation ngoài vùng overlap có thể chi phối estimate.
- Standard errors có thể không phản ánh clustering.

Hãy yêu cầu AI giải thích **vì sao mỗi biến được điều chỉnh**, đo trước hay sau treatment, và đường nhân quả nào được chặn. So sánh model không có nghĩa chọn model cho kết quả lớn nhất; chọn theo estimand và design.

## 44. Phản ví dụ về multiple testing và p-hacking

AI có thể thử:

- Nhiều outcome.
- Nhiều time windows.
- Nhiều subgroup.
- Nhiều cách loại outlier.
- Nhiều model specifications.

Nếu chọn kết quả có p-value nhỏ nhất, xác suất tìm thấy “hiệu ứng” giả tăng. Kiểm tra:

1. Analysis plan/pre-registration có tồn tại không?
2. Primary outcome và primary horizon được chọn khi nào?
3. Bao nhiêu specification đã thử?
4. Kết quả nào được bỏ khỏi báo cáo và vì sao?
5. Có multiple-testing adjustment hoặc validation sample không?

Không thể sửa p-hacking chỉ bằng cách nhờ AI “kiểm tra lại thống kê”. Cần minh bạch lịch sử phân tích và xác nhận độc lập.

## 45. Phản ví dụ phải gắn với cơ chế sản phẩm

Một danh sách generic có thể bỏ sót rủi ro quan trọng. Ví dụ:

| Bối cảnh | Phản ví dụ đặc thù |
| --- | --- |
| **Marketplace** | Treatment làm đổi supply/liquidity, ảnh hưởng cả control |
| **Pricing** | Giá/khuyến mãi đổi cùng thời điểm với feature |
| **Notifications** | User intent quyết định exposure; fatigue làm churn tăng |
| **Fraud/risk** | Policy mới đổi cách ghi nhận fraud, không phải fraud thật |
| **Support operations** | Nhân viên thay SOP cho cả treatment và control |
| **Retention** | Người mất tracking bị loại, còn user tích cực ở lại |
| **Forecasting** | AI dùng feature tương lai/leakage trong train set |
| **Experimentation** | SRM, crossovers hoặc repeated users làm inference sai |

Hãy hỏi người vận hành **quy trình nào đã đổi**, không chỉ hỏi analyst về bảng dữ liệu. Domain knowledge giúp tạo phản ví dụ đúng cơ chế.

## 46. Khi nào một phản ví dụ đủ mạnh để thay đổi kết luận?

Một phản ví dụ đặc biệt quan trọng nếu:

- Nó có cơ chế hợp lý theo bối cảnh.
- Nó giải thích được pattern quan sát.
- Nó có bằng chứng trực tiếp hoặc phép thử phân biệt.
- Nó làm vi phạm một giả định thiết yếu của thiết kế.
- Nó có thể đổi dấu, độ lớn hoặc quyết định kinh doanh.

Ví dụ: nếu treatment và control cùng tăng +4 pp trong cùng kỳ, kết luận “treatment market tăng +4 pp do feature” không còn được hỗ trợ bởi before–after. Nếu phát hiện event logging thay đổi khiến numerator tăng, metric chính có thể không còn đo cùng một outcome.

Một phản ví dụ chỉ là giả thuyết chưa có dấu hiệu quan sát thì nên ghi **open risk**, không tự động bác bỏ claim.

## 47. Khi nào không nên dùng phản ví dụ như bằng chứng bác bỏ?

Không nên:

- Dùng một anecdote của một user để bác bỏ average treatment effect.
- Tạo một scenario cực đoan không có cơ chế thực tế rồi coi claim đã sai.
- Dùng một negative-control outcome có thể chịu ảnh hưởng gián tiếp từ treatment.
- Dùng placebo test có power thấp rồi kết luận giả định chắc chắn đúng.
- Chọn một comparator bất lợi chỉ để effect biến mất.
- Điều chỉnh post-treatment variables để “loại bỏ” treatment effect.
- Gọi CI rộng là chứng minh effect bằng không.

Phản biện tốt cần công bằng với cả claim và alternative explanation.

## 48. Từ kết quả phản biện đến quyết định

| Kết quả kiểm tra | Cách cập nhật claim | Khuyến nghị có thể cân nhắc |
| --- | --- | --- |
| **Placebo effect rõ trước treatment** | Causal claim yếu; có thể có selection/trend | Chưa mở rộng; sửa design |
| **Concurrent campaign chưa tách được** | Effect chưa nhận diện riêng cho feature | Bổ sung campaign data hoặc thử nghiệm factorial |
| **Outcome logging không nhất quán** | Metric chưa đáng tin | Dừng readout, sửa instrumentation |
| **Simpson/composition** | Aggregate effect không đại diện so sánh cùng mix | Re-estimate theo estimand phù hợp |
| **Exposure-only selection** | Exposed comparison không phải ITT | Quay lại assignment hoặc dùng design khác |
| **Negative controls đạt, pre-trends hợp lý** | Tăng độ tin cậy có giới hạn | Tiếp tục review assumptions và sensitivity |
| **Nhiều phép thử cho kết quả trái chiều** | Kết luận phụ thuộc specification | Báo uncertainty, xác nhận độc lập |
| **Không đủ data để test** | Not testable | Thu thập dữ liệu hoặc giữ kết luận provisional |

Không biến kết quả phản biện thành quyết định tự động. Owner vẫn cần xem chi phí, rủi ro, khả năng rollback và mức độ reversibility.

## 49. Bài tập độc lập: AI đề xuất tác động của nhắc lịch trả xe

Một analyst yêu cầu AI phân tích tính năng nhắc lịch trả xe. AI trả lời:

> “Completion trong 7 ngày ở treatment tăng từ 16% lên 21%, trong khi control chỉ tăng từ 15% lên 18%. Do đó tính năng tạo thêm 2 điểm phần trăm completion và nên rollout.”

Dữ liệu tổng hợp độc lập:

| Nhóm | Kỳ P1 trước action | Kỳ P2 trước action | Kỳ sau action |
| --- | ---: | ---: | ---: |
| **Treatment T** | **700/5.000 = 14%** | **800/5.000 = 16%** | **1.050/5.000 = 21%** |
| **Comparison C** | **650/5.000 = 13%** | **750/5.000 = 15%** | **900/5.000 = 18%** |

Giả định bài tập:

- P1 và P2 đều trước ngày action.
- Kỳ sau action là cùng thời gian cho T và C.
- Mỗi ô có 5.000 eligible users; dữ liệu tổng hợp độc lập để thực hành số học.
- Metric là user-level completion D7, source COMPLETE trong toy.
- Chưa có thông tin campaign, giá, supply hoặc randomization.
- Wald 95% CI đơn giản cho bốn tỷ lệ độc lập chỉ dùng làm bài tập; không thay thế inference panel/cluster.

### 49.1. Câu hỏi tự giải

1. Viết lại claim AI thành một estimand nhân quả có population, treatment, control, outcome và window.
2. Tính naive before–after change của T từ P2 tới kỳ sau.
3. Tính change của C và DiD.
4. Tính SE và Wald 95% CI minh họa cho DiD.
5. Kiểm tra pre-trend P1→P2 của T và C.
6. Nêu ít nhất năm phản ví dụ vẫn có thể giải thích DiD dương.
7. Thiết kế một placebo date test và một negative-control outcome.
8. Nếu treatment market có chiến dịch riêng làm completion tăng thêm 2 pp, DiD có còn là tác động của feature không?
9. AI chỉ phân tích người đã mở notification. Nêu bias có thể xảy ra và estimand bị thay đổi thế nào.
10. Viết một evidence ledger có ít nhất bốn dòng.
11. Viết kết luận 4–6 câu với trạng thái evidence và hành động tiếp theo.

## 50. Đáp án bài tập: DiD, pre-trend và uncertainty

### 50.1. Claim và thay đổi quan sát

Claim AI cần được viết lại:

> “Đối với eligible users trong các nhóm được theo dõi, việc được gán quy trình nhắc lịch trả xe mới thay cho quy trình hiện tại làm thay đổi tỷ lệ completion D7; estimand mong muốn là chênh lệch thay đổi T so với C.”

T change từ P2 tới post:

\[
21\%-16\%=\boxed{+5\ \mathrm{pp}}.
\]

C change:

\[
18\%-15\%=\boxed{+3\ \mathrm{pp}}.
\]

DiD:

\[
\widehat{DiD}=5-3=\boxed{+2\ \mathrm{pp}}.
\]

### 50.2. Pre-trend

T từ P1 đến P2:

\[
16\%-14\%=+2\ \mathrm{pp}.
\]

C từ P1 đến P2:

\[
15\%-13\%=+2\ \mathrm{pp}.
\]

Hai nhóm có pre-trend quan sát được bằng nhau trong hai kỳ này. Điều đó **phù hợp với** parallel trends ở khoảng quan sát ngắn này, nhưng hai điểm trước treatment chưa đủ để chứng minh xu hướng song song sẽ tiếp tục sau treatment.

### 50.3. Wald interval minh họa

Với bốn tỷ lệ dùng trong DiD: 16%, 21%, 15%, 18%, mỗi ô \(n=5000\):

\[
SE=\sqrt{
\frac{0{,}16(0{,}84)}{5000}
+
\frac{0{,}21(0{,}79)}{5000}
+
\frac{0{,}15(0{,}85)}{5000}
+
\frac{0{,}18(0{,}82)}{5000}
}
\approx0{,}0107275.
\]

\[
CI_{95\%}\approx0{,}02\pm1{,}96(0{,}0107275)
=[-0{,}001026;\ +0{,}041026].
\]

\[
\boxed{CI_{95\%}\approx[-0{,}103;\ +4{,}103]\ \mathrm{pp}.}
\]

Khoảng đơn giản này chứa 0 và khá rộng. Nếu dữ liệu được triển khai theo market/cluster hoặc panel, cần estimator và standard errors phù hợp. Không được xem các aggregate cell là hàng nghìn đơn vị độc lập nếu treatment được gán ở cấp market.

### 50.4. Phản ví dụ campaign

Nếu một chiến dịch riêng tại T tạo thêm +2 pp trong kỳ sau, còn xu hướng chung là +3 pp, ta quan sát:

- T tăng +5 pp.
- C tăng +3 pp.
- DiD = +2 pp.

Nhưng tác động của feature có thể bằng 0; toàn bộ +2 pp DiD do campaign riêng. Parallel trends bị vi phạm sau thời điểm can thiệp. Cần campaign logs, comparator khác hoặc thiết kế tách riêng feature và campaign.

### 50.5. Các phản ví dụ khác

- **Selection:** treatment market có user intent cao hơn hoặc thay đổi acquisition mix.
- **Measurement:** hệ thống mới ghi nhận completion event khác.
- **Supply/capacity:** treatment làm thay đổi availability ảnh hưởng control.
- **Regression to mean:** action được triển khai sau một giai đoạn thấp bất thường.
- **Attrition:** user ít tương tác mất tracking khác nhau giữa nhóm.
- **Reverse causality:** user sắp hoàn tất được ưu tiên nhận notification.
- **Multiple testing:** AI chọn đúng window D7 vì window khác không có uplift.

### 50.6. Placebo và negative control

- **Placebo date:** coi P1 là kỳ post giả và P2 là kỳ sau placebo, trước ngày action thật. DiD placebo là \((16-14)-(15-13)=0\) pp. Kết quả này phù hợp với pre-trend quan sát được, nhưng không loại được campaign xuất hiện đúng lúc action thật.
- **Placebo outcome:** dùng một outcome được đo trước assignment, không thể bị treatment tương lai tác động; effect apparent gợi ý selection hoặc time leakage.
- **Negative-control outcome:** chọn một outcome khác không có cơ chế bị reminder tác động nhưng chia sẻ nguồn confounding; giải thích vì sao không có đường tác động trực tiếp/gián tiếp.
- Nếu negative control cho effect khác 0, xem lại selection, time alignment và source.

## 51. Evidence ledger mẫu cho bài tập

| ID | Claim/assumption | Phản ví dụ | Test | Kết quả toy | Trạng thái |
| --- | --- | --- | --- | --- | --- |
| E01 | T tăng 5 pp do feature | Xu hướng chung | So C cùng kỳ | C tăng 3 pp; DiD +2 pp | Weakened |
| E02 | Parallel trends | Trend khác trước action | P1→P2 pre-trend | Cả hai +2 pp | Supported narrowly |
| E03 | Không có shock riêng T | Campaign riêng | Campaign calendar | Chưa có dữ liệu | Not testable |
| E04 | Outcome được đo ổn định | Logging đổi | Schema/backend audit | Chưa có dữ liệu | Not testable |
| E05 | Exposure comparison không selection | Intent làm tăng exposure | Assignment vs exposure audit | Chưa có dữ liệu | Not testable |

Ledger không thể thay thế dữ liệu còn thiếu. “Not testable” là một kết quả trung thực và cần được phản ánh trong khuyến nghị.

## 52. Python: kiểm tra bài tập độc lập

~~~python
from math import sqrt, isclose
import pandas as pd

cells = pd.DataFrame([
    {"group": "T", "period": "P1",   "n": 5000, "y": 700},
    {"group": "T", "period": "P2",   "n": 5000, "y": 800},
    {"group": "T", "period": "post", "n": 5000, "y": 1050},
    {"group": "C", "period": "P1",   "n": 5000, "y": 650},
    {"group": "C", "period": "P2",   "n": 5000, "y": 750},
    {"group": "C", "period": "post", "n": 5000, "y": 900},
])
cells["rate"] = cells["y"] / cells["n"]
rates = cells.pivot(index="group", columns="period", values="rate")

pretrend_t = rates.loc["T", "P2"] - rates.loc["T", "P1"]
pretrend_c = rates.loc["C", "P2"] - rates.loc["C", "P1"]
change_t = rates.loc["T", "post"] - rates.loc["T", "P2"]
change_c = rates.loc["C", "post"] - rates.loc["C", "P2"]
did = change_t-change_c

# Simple independent-cell Wald illustration only.
post_pre_cells = cells[cells["period"].isin(["P2", "post"])]
se = sqrt(sum(
    row.rate*(1-row.rate)/row.n
    for row in post_pre_cells.itertuples()
))
ci = (did-1.96*se, did+1.96*se)
placebo_did = pretrend_t-pretrend_c

assert isclose(pretrend_t, .02)
assert isclose(pretrend_c, .02)
assert isclose(change_t, .05)
assert isclose(change_c, .03)
assert isclose(did, .02)
assert isclose(se, .01072753466552311)
assert isclose(ci[0], -.001025967944425294)
assert isclose(ci[1], .0410259679444253)
assert isclose(placebo_did, 0.0)

print({
    "pretrend_T_pp": 100*pretrend_t,
    "pretrend_C_pp": 100*pretrend_c,
    "T_change_pp": 100*change_t,
    "C_change_pp": 100*change_c,
    "DiD_pp": 100*did,
    "simple_Wald_CI_pp": [100*ci[0], 100*ci[1]],
    "placebo_DiD_pp": 100*placebo_did,
})
~~~

Mã chỉ tái lập số học trên bảng toy. Không có test nào trong code này xác nhận parallel trends, loại trừ campaign riêng hay xử lý cluster dependence.

## 53. R base: kiểm tra bài tập độc lập

~~~r
cells <- data.frame(
  group = c("T", "T", "T", "C", "C", "C"),
  period = c("P1", "P2", "post", "P1", "P2", "post"),
  n = rep(5000, 6),
  y = c(700, 800, 1050, 650, 750, 900)
)
cells$rate <- cells$y / cells$n

rate <- function(g, p) {
  cells$rate[cells$group == g & cells$period == p]
}

pre_t <- rate("T", "P2") - rate("T", "P1")
pre_c <- rate("C", "P2") - rate("C", "P1")
change_t <- rate("T", "post") - rate("T", "P2")
change_c <- rate("C", "post") - rate("C", "P2")
did <- change_t-change_c

selected <- cells[cells$period %in% c("P2", "post"), ]
se <- sqrt(sum(selected$rate*(1-selected$rate)/selected$n))
ci <- did + c(-1, 1)*1.96*se
placebo <- pre_t-pre_c

stopifnot(
  abs(pre_t-.02)<1e-12,
  abs(pre_c-.02)<1e-12,
  abs(change_t-.05)<1e-12,
  abs(change_c-.03)<1e-12,
  abs(did-.02)<1e-12,
  abs(se-.01072753466552311)<1e-12,
  abs(placebo)<1e-12
)

cat("Pre-trend T/C pp:", 100*pre_t, 100*pre_c, "\n")
cat("Change T/C pp:", 100*change_t, 100*change_c, "\n")
cat("DiD pp:", 100*did, "\n")
cat("Simple Wald CI pp:", 100*ci, "\n")
cat("Placebo DiD pp:", 100*placebo, "\n")
~~~

## 54. Nếu thiết kế là randomized experiment thì sao?

Randomization làm giảm confounding ở kỳ vọng, nhưng không làm mọi vấn đề biến mất. Vẫn cần kiểm tra:

- **Sample Ratio Mismatch (SRM):** số assignment thực tế lệch đáng kể so với allocation dự kiến.
- **Duplicate assignment:** một user bị gán nhiều arm.
- **Crossovers:** user nhận sai treatment.
- **Exposure logging:** treatment assignment và exposure event không khớp.
- **Differential attrition:** mất outcome khác nhau giữa arms.
- **Interference:** treatment ảnh hưởng control.
- **Metric implementation:** source/definition thay đổi theo arm hoặc theo thời gian.
- **Repeated looks/multiple testing:** chọn kết quả có lợi sau nhiều lần xem.

Nếu allocation là 50/50 nhưng dashboard chỉ có 40/60, đừng vội dùng p-value để “chứng minh randomization lỗi”; kiểm tra assignment pipeline, eligibility, bucketing, bot filtering và data join trước. SRM là tín hiệu điều tra, không phải lời giải nguyên nhân.

Trong RCT, các phản ví dụ nên tập trung vào **việc trial có được thực hiện và đo đúng như protocol hay không**, cùng với external validity. Một thử nghiệm nội bộ tốt không đảm bảo tác động giữ nguyên khi mở rộng ra toàn thị trường.

## 55. AI có thể sai ở đâu khi đưa ra kết luận nhân quả?

| Lỗi AI | Biểu hiện | Cách phản biện |
| --- | --- | --- |
| **Causal language inflation** | Gọi correlation là cause | Yêu cầu estimand/counterfactual |
| **Omitted confounder** | Không nhắc campaign/seasonality | Sinh DAG và alternative stories |
| **Wrong denominator** | Chỉ tính người active/exposed | Rebuild cohort từ assignment |
| **Temporal leakage** | Dùng biến xảy ra sau outcome | Kiểm tra timestamps |
| **Post-treatment adjustment** | Điều chỉnh mediator/collider | Xác định thời điểm đo covariate |
| **Simpson's paradox** | Dựa vào aggregate rate | Stratify và kiểm tra mix |
| **Metric drift** | Trộn client event với backend state | Metric contract/source audit |
| **Unsupported certainty** | “Chắc chắn”, “đã chứng minh” | Yêu cầu uncertainty và assumptions |
| **Invented evidence** | Tự tạo citation/test results | Truy ngược query/source thật |
| **P-hacking by search** | Chọn window/subgroup đẹp nhất | Xem analysis history |
| **Code confidence** | Code trông đúng nhưng join sai | Unit tests và independent reproduction |

AI có thể giúp tạo câu hỏi, viết query nháp và giải thích phương pháp. Nó không thể tự chứng nhận rằng nguồn dữ liệu, assignment, counterfactual hoặc giả định nghiệp vụ là đúng nếu không có bằng chứng tương ứng.

## 56. Quy tắc làm việc với AI trong phân tích nhân quả

1. **Cung cấp context đủ dùng:** định nghĩa metric, grain, time window, design và giới hạn dữ liệu.
2. **Ẩn dữ liệu nhạy cảm:** không gửi raw PII, credentials hoặc dữ liệu không được phép.
3. **Yêu cầu phân biệt fact/assumption/hypothesis:** không để câu AI viết biến giả định thành dữ kiện.
4. **Yêu cầu alternative explanations:** ít nhất một cơ chế effect bằng 0 và một cơ chế effect ngược chiều.
5. **Yêu cầu testable implications:** mỗi phản ví dụ có dấu hiệu và phép thử.
6. **Kiểm tra code độc lập:** chạy trong môi trường được kiểm soát và đối chiếu bằng cách khác.
7. **Ghi lại prompt/model/version khi policy yêu cầu:** phục vụ audit và hiểu provenance.
8. **Giữ human review:** analyst và decision owner chịu trách nhiệm cho claim cuối.

Không yêu cầu AI “tìm bằng chứng xác nhận quyết định của lãnh đạo”. Hãy yêu cầu nó **tìm cách quyết định có thể sai** và dữ liệu nào giúp phát hiện điều đó.

## 57. Khi dữ liệu chưa đủ để kiểm tra phản ví dụ

Thiếu dữ liệu không phải lý do để giả định phản ví dụ không tồn tại. Hãy ghi cụ thể:

| Thiếu gì | Rủi ro | Việc cần làm |
| --- | --- | --- |
| Campaign calendar | Không loại được concurrent shock | Kết nối marketing logs |
| Assignment history | Không đánh giá selection/randomization | Lấy bucketing/eligibility logs |
| Event schema history | Không loại được metric drift | So schema/version và backend state |
| Pre-period outcomes | Không kiểm tra pre-trend/placebo | Lấy thêm lịch sử |
| User intent covariates | Confounding còn mở | Tìm pre-treatment proxies hoặc randomize |
| Supply/inventory | Spillover và capacity | Kết nối inventory/market data |
| Attrition indicators | Missingness có thể khác nhau | Cohort flow và source completeness |

Trạng thái đúng có thể là **NOT TESTABLE**. Khuyến nghị khi đó nên giới hạn rollout, giữ holdout nếu phù hợp, thu thập dữ liệu hoặc thiết kế thử nghiệm mới.

## 58. Từ phản biện đến một kế hoạch phân tích có thể thực hiện

Một work plan ngắn:

| Bước | Deliverable | Owner gợi ý |
| --- | --- | --- |
| **1. Claim freeze** | Claim ID, estimand, metric contract | Analyst |
| **2. Alternative stories** | DAG và danh sách phản ví dụ | Analyst + domain owner |
| **3. Data audit** | Source, assignment, timestamps, missingness | Data Engineering |
| **4. Falsification tests** | Placebo, negative controls, pre-trends | Analyst |
| **5. Re-estimation** | Estimate, CI, sensitivity, subgroup plan | Analyst/reviewer |
| **6. Decision review** | Evidence ledger, limits, action options | Decision owner |
| **7. Follow-up** | Additional data/design, review date | Product/Operations |

Ưu tiên phép thử có thể thay đổi quyết định, thay vì làm thật nhiều kiểm tra hình thức.

## 59. Checklist phản biện kết luận nhân quả do AI đề xuất

### Claim và estimand

- [ ] Có lưu nguyên văn AI claim và thời điểm tạo?
- [ ] Đã xác định population, treatment, control, outcome và time window?
- [ ] Đã xác định grain, numerator, denominator và metric version?
- [ ] Đã nói rõ estimand: ITT, ATT, ATE, DiD hay descriptive change?
- [ ] Đã phân biệt claim mô tả với claim nhân quả?

### Thiết kế và giả định

- [ ] Có counterfactual hợp lý?
- [ ] Assignment/randomization được audit?
- [ ] Exchangeability, positivity, consistency được xem xét?
- [ ] Có spillover/interference hoặc cluster effects?
- [ ] Covariates có được đo trước treatment?
- [ ] Có attrition, missingness hoặc outcome maturity khác nhau?
- [ ] Có concurrent interventions và temporal shocks?

### Phản ví dụ và phép thử

- [ ] Có ít nhất một alternative story với effect thật bằng 0?
- [ ] Có cân nhắc một scenario effect ngược chiều?
- [ ] Có placebo date hoặc pre-trend khi phù hợp?
- [ ] Có negative-control outcome/exposure có lý do?
- [ ] Có kiểm tra composition/Simpson?
- [ ] Có kiểm tra measurement/logging change?
- [ ] Có alternative comparator/sensitivity được định trước?
- [ ] Đã báo tất cả phép thử quan trọng, không chọn kết quả thuận lợi?

### AI, code và quyết định

- [ ] AI không tự tạo nguồn hoặc tuyên bố đã chạy test?
- [ ] Query/code đã được reviewer kiểm tra grain và joins?
- [ ] Số liệu đã được tái tính từ source có thẩm quyền?
- [ ] Uncertainty và giới hạn inference được nêu?
- [ ] Evidence ledger có trạng thái supported/weakened/contradicted/not testable?
- [ ] Khuyến nghị tương xứng mức bằng chứng và có owner/review date?

## 60. Mẫu evidence ledger dùng lại

~~~yaml
claim_id: CAUSAL-001
claim_text: "Treatment làm tăng confirmed booking D7"
claim_version: "v1"
created_at: "2026-12-15"
estimand:
  population: "eligible assigned users"
  treatment: "new reminder flow"
  control: "current flow"
  outcome: "confirmed_user_rate_d7"
  window: "7x24h after assignment"
  contrast: "ITT treatment minus control"
design:
  type: "difference-in-differences"
  assumptions:
    - "parallel trends"
    - "no differential concurrent shock"
    - "stable measurement"
counterexamples:
  - id: "CE-001"
    mechanism: "campaign in treatment market"
    observable_signature: "campaign intensity changes only in treatment market"
    test: "join campaign calendar and alternative control"
    status: "NOT_TESTABLE"
  - id: "CE-002"
    mechanism: "seasonal demand increase"
    observable_signature: "comparison group rises in same period"
    test: "same-period comparison"
    status: "WEAKENED"
evidence:
  data_snapshot: "replace-with-approved-snapshot"
  analysis_version: "replace-with-commit"
  reviewer: "assigned-reviewer"
  result: "replace-with-verified-result"
decision:
  status: "INCONCLUSIVE"
  limitations:
    - "concurrent campaign not ruled out"
  next_step: "obtain campaign data and review again"
~~~

Các placeholder chỉ là khung. Không lưu raw user data, credentials hoặc thông tin truy cập bí mật trong ledger.

## 61. Mẫu báo cáo ngắn cho ví dụ chính

| Thành phần | Kết quả giả định |
| --- | --- |
| **AI claim** | Feature làm conversion tăng +4 pp |
| **Phép so sánh AI** | T trước 20%, sau 24% |
| **Comparison cùng kỳ** | C trước 19%, sau 23% |
| **Treatment change** | +4 pp |
| **Control change** | +4 pp |
| **DiD point** | **0 pp** |
| **Wald CI minh họa** | **[−1,608; +1,608] pp** |
| **Phản ví dụ chính** | Seasonality/common demand trend |
| **Phản ví dụ còn mở** | Campaign riêng, composition, logging, spillover |
| **Trạng thái** | Causal claim +4 pp **WEAKENED** |
| **Dữ liệu cần thêm** | Campaign calendar, source audit, pre-trends, alternate comparator |
| **Hành động** | Không rollout toàn bộ chỉ dựa trên before–after; hoàn tất kiểm tra và cân nhắc holdout |

Đoạn có thể đọc trong review:

> “AI báo conversion tại treatment market tăng **4 điểm phần trăm** sau rollout. Tuy nhiên, comparison market cùng kỳ cũng tăng **4 điểm phần trăm**, nên DiD point estimate là **0 pp** trong bộ số liệu giả định; Wald interval đơn giản là **[−1,608; +1,608] pp**. Điều này làm yếu cách diễn giải before–after rằng tính năng tự tạo +4 pp. Phép so sánh vẫn chưa loại trừ campaign riêng, thay đổi composition, logging hoặc spillover. Đề xuất chưa mở rộng dựa trên claim nhân quả của AI; cần bổ sung campaign/source audit và thiết kế comparison/holdout phù hợp trước khi kết luận.”

## 62. Kết luận: dùng AI để mở rộng phản biện, không thay thế bằng chứng

Một kết luận nhân quả do AI đề xuất nên được kiểm tra theo chuỗi:

\[
\boxed{
\text{Claim}
\rightarrow\text{Estimand}
\rightarrow\text{Assumptions}
\rightarrow\text{Counterexamples}
\rightarrow\text{Falsification tests}
\rightarrow\text{Evidence ledger}
\rightarrow\text{Decision}.
}
\]

Ví dụ chính cho thấy conversion treatment tăng **+4 pp** trước/sau, nhưng comparison cùng kỳ cũng tăng **+4 pp** nên DiD bằng **0 pp**. Một phản ví dụ khác cho thấy DiD dương vẫn có thể bị giải thích bởi campaign riêng. Bài tập độc lập cho thấy pre-trend có thể trông song song mà concurrent shock sau treatment vẫn chưa được loại trừ.

**Ghi nhớ:** **Đừng hỏi AI chỉ cách chứng minh nó đúng. Hãy hỏi dữ liệu nào sẽ xuất hiện nếu kết luận của nó sai, cơ chế thay thế nào có thể tạo ra cùng pattern, và phép thử nào phân biệt được các cách giải thích đó.** Phản ví dụ không làm phân tích yếu đi; nó giúp xác định claim nào thực sự được dữ liệu hỗ trợ, claim nào còn mở và quyết định nào cần chờ thêm bằng chứng.
