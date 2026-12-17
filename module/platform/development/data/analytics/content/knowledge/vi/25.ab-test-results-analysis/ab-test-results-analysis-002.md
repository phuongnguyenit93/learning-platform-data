# Phân biệt intention-to-treat với phân tích theo mức sử dụng thực

Một thử nghiệm A/B không phải lúc nào cũng diễn ra như sơ đồ “người được gán A chỉ dùng A, người được gán B chỉ dùng B”. Người dùng có thể không mở tính năng được gán; người thuộc Control có thể nhìn thấy phiên bản mới do chuyển thiết bị, lỗi phiên bản hoặc tính năng đã được mở ở một kênh khác. Sau khi thử nghiệm kết thúc, một bảng log cho thấy **ai được phân nhóm** và một bảng khác cho thấy **ai thật sự dùng tính năng**. Hai bảng này thường không trùng hoàn toàn.

Khi đó có hai câu hỏi rất khác:

> **Câu hỏi theo phân nhóm:** “Việc **được gán** trải nghiệm mới làm thay đổi kết quả bao nhiêu so với được gán trải nghiệm hiện tại?”

> **Câu hỏi theo sử dụng:** “Trong những người **thực sự sử dụng** trải nghiệm mới, kết quả khác người không sử dụng bao nhiêu?”

Câu hỏi thứ nhất là nền tảng của **intention-to-treat (ITT)** trong một thử nghiệm ngẫu nhiên hóa; câu hỏi thứ hai thường xuất hiện dưới tên **as-treated**, **usage-based** hoặc **exposure-based analysis**. **Chúng không tự ước lượng cùng tác động nhân quả.** Đặc biệt, “đã sử dụng” thường là một **biến phát sinh sau khi phân nhóm**, có thể chịu ảnh hưởng của chính can thiệp và mức quan tâm sẵn có.

Bài thuộc chương **Đọc kết quả A/B test** của **DATA_ANALYTICS**. Ta sẽ dùng câu hỏi kinh doanh của một **nền tảng cho thuê giả định**, tạo số liệu học tập hoàn toàn tổng hợp, đọc kết quả A/B bằng Python hoặc R, đánh giá các giả định và viết khuyến nghị dựa trên bằng chứng. Không có dữ liệu hoặc kết quả nào bên dưới đại diện cho thử nghiệm thật của doanh nghiệp.

## 1. Mục tiêu học tập

Sau bài, bạn có thể:

1. Phân biệt **assignment**, **exposure**, **usage**, **compliance** và **outcome** theo đúng trình tự thời gian.
2. Định nghĩa **ITT estimand**, tập đủ điều kiện, đơn vị ngẫu nhiên hóa, cửa sổ outcome và mẫu số nhất quán.
3. Tính **ITT bằng nhóm được gán**, kể cả người không mở hoặc không sử dụng tính năng.
4. Tính **as-treated** theo trạng thái sử dụng thật và **naive per-protocol** theo người tuân thủ; nhận ra các con số này **không tự có diễn giải nhân quả**.
5. Giải thích **post-treatment selection**, **confounding**, **collider bias**, **noncompliance** và **crossover** bằng sơ đồ nhân quả.
6. Phân biệt **tác động của chính sách gán/cho phép dùng** với **tác động của việc thực nhận hoặc sử dụng**.
7. Hiểu điều kiện rất chặt để dùng assignment làm **instrument** và tính minh họa **complier average causal effect (CACE/LATE)**.
8. Phân biệt người **chưa dùng**, người **không có log**, người **chưa đủ ngày theo dõi** và người **chuyển phiên bản**.
9. Tạo bảng kiểm tra **sample ratio mismatch (SRM)**, tỷ lệ sử dụng ở mỗi nhóm, contamination, outcome, khác biệt tỷ lệ và độ bất định.
10. Thực hiện ví dụ tự chứa bằng **pandas/SciPy** và **base R**, đối soát số liệu, viết báo cáo kết luận và đề xuất bước tiếp theo đúng giới hạn bằng chứng.

## 2. Chốt câu hỏi, unit và phiên bản của can thiệp

Giả sử nền tảng cho thuê thử nghiệm **luồng tạo yêu cầu liên hệ mới** (`contact_flow_v2`) so với **luồng hiện tại** (`contact_flow_v1`). Một người đủ điều kiện có thể gửi yêu cầu liên hệ hợp lệ qua cả hai luồng.

Nhóm sản phẩm muốn biết:

> “Nếu một người tìm thuê đủ điều kiện được **gán luồng mới**, thay vì **được gán luồng hiện tại**, xác suất gửi **ít nhất một yêu cầu liên hệ hợp lệ trong 7 ngày** thay đổi bao nhiêu?”

Thiết kế và phạm vi bài tập:

| Thành phần | Định nghĩa |
| --- | --- |
| **Đơn vị phân ngẫu nhiên** | Một **`user_id` duy nhất** tại lần đầu đủ điều kiện |
| **Đơn vị phân tích** | Một dòng **mỗi người**, không phải mỗi phiên hoặc lần nhấp |
| **Mốc `t0`** | Thời điểm xác nhận đủ điều kiện và gán Control/Treatment |
| **Assignment `Z`** | `C` = được gán luồng cũ; `T` = được gán luồng mới |
| **Sử dụng thực `D`** | `1` = thực sự dùng phiên bản mới trong khoảng theo dõi; `0` = không dùng phiên bản mới, khi log usage đầy đủ |
| **Outcome `Y`** | `converted_7d=1` nếu người ấy có ≥1 yêu cầu liên hệ hợp lệ trong `[t0,t0+7 ngày)`; nếu không có và log đã hoàn tất thì `0` |
| **Phân tích chính** | **ITT theo `Z`**; giữ nguyên người trong nhóm ban đầu |
| **Đại lượng chính** | Hiệu số tỷ lệ `p_T-p_C`, tính bằng **điểm phần trăm** |
| **Kiểm định minh họa** | Hai phía, giả thuyết `H_0:p_T-p_C=0`, mức `\alpha=0,05` |
| **Chất lượng dữ liệu** | Assignment một lần/người; đủ cửa sổ 7 ngày; log usage và outcome được phân biệt |

Các ô số liệu trong bài được **ấn định nhằm minh họa phép tính**. Ta **giả định** cơ chế phân ngẫu nhiên ở cấp người hợp lệ, có thể có noncompliance và crossover, và mọi outcome của **ví dụ chính** đều được đo đủ bảy ngày. Việc tự đặt bảng cân đối không chứng minh cơ chế randomization thật.

### 2.1. Phân biệt câu hỏi triển khai và câu hỏi cơ chế

**ITT** phù hợp nếu quyết định thực tế là: “Có nên **gán/mở luồng mới** cho toàn bộ nhóm người đủ điều kiện không?” Chính sách triển khai thường không bảo đảm mọi người đều thực dùng tính năng.

“Nếu người dùng **thực sự dùng** luồng mới thì hiệu quả là bao nhiêu?” là câu hỏi khác, có thể hữu ích khi tối ưu onboarding hoặc tăng adoption, nhưng không thể chỉ lọc người đã dùng rồi suy ra kết quả sẽ xảy ra nếu **buộc mọi người** dùng luồng mới.

Nếu muốn biết tác động của **tăng mức sử dụng**, có thể cần thêm một thử nghiệm trực tiếp về hướng dẫn/khuyến khích sử dụng hoặc phương pháp nhân quả có giả định riêng.

## 3. Bốn trường dữ liệu không được dùng thay nhau

| Trường | Khi nào biết? | Đọc đúng | Sai lầm thường gặp |
| --- | --- | --- | --- |
| `assigned_group` | **Tại `t0`**, trước tác động | Người được **gán** C/T | Thay bằng group người đang nhìn thấy sau một tuần |
| `actually_exposed` | Khi giao diện được **hiển thị thật** | Người đã gặp trải nghiệm nào | Coi “không có log exposure” chắc là không thấy |
| `used_new_flow` | Khi người dùng **thao tác** với luồng mới | Trạng thái sử dụng thực `D` | Đồng nhất người dùng tính năng với người được phân ngẫu nhiên |
| `converted_7d` | Sau cửa sổ theo dõi/outcome đủ | Người có ≥1 liên hệ hợp lệ | Coi người chưa đủ 7 ngày hoặc log lỗi là không chuyển đổi |

Một người có thể được gán `T` nhưng không mở màn hình liên hệ; đó vẫn là một người **trong Treatment đối với ITT**. Người được gán `C` nhưng qua thiết bị khác đã dùng luồng mới là **crossover/contamination**; trong ITT họ vẫn thuộc **Control**.

### 3.1. Exposure khác usage

**Exposure** thường là “được hiển thị giao diện”, còn **usage** là “chủ động thao tác”. Nếu giao diện hiển thị nhưng người không nhấp, `exposed=1` và `used=0` cùng có thể đúng. Nếu chỉ có sự kiện `button_clicked`, **không** suy ra chắc ai không có sự kiện đã **không thấy** phiên bản mới.

Tùy câu hỏi, `D` có thể được định nghĩa là **thực nhận phiên bản**, **có nhìn thấy** hoặc **đã dùng**, nhưng các định nghĩa này dẫn đến **estimand và giả định khác nhau**. Trong ví dụ chính, `D=used_new_flow` là **sử dụng thực**, được đo qua log đã kiểm tra; không tự coi việc gán là đồng nghĩa sử dụng.

### 3.2. Không thay `t0` bằng thời điểm sử dụng

Nếu nhóm T chỉ được tính từ **ngày họ nhấp luồng mới**, còn C từ **ngày assignment**, người cần sống/ở lại đủ lâu để nhấp sẽ được chọn lọc. Đó có thể là **immortal-time/selection bias**. ITT cần cùng gốc `t0`, cửa sổ 7 ngày và quy tắc hoàn tất cho cả hai nhóm.

## 4. Bộ dữ liệu A/B giả định: assignment không trùng usage

Giả sử có **2.000 người đủ điều kiện**, được gán **1.000 vào C**, **1.000 vào T**. Trong thời gian theo dõi, có người T không dùng luồng mới và người C dùng được luồng mới do **crossover trên thiết bị/phiên bản**.

Mỗi người thuộc **đúng một ô** của bảng:

| Nhóm được gán `Z` | Có dùng luồng mới `D`? | Người | Có ≥1 liên hệ hợp lệ | Không chuyển đổi | Tỷ lệ trong ô |
| --- | --- | ---: | ---: | ---: | ---: |
| **C** | **0** — không dùng | **900** | **135** | **765** | **15,00%** |
| **C** | **1** — crossover | **100** | **30** | **70** | **30,00%** |
| **T** | **0** — không dùng | **300** | **45** | **255** | **15,00%** |
| **T** | **1** — có dùng | **700** | **175** | **525** | **25,00%** |
| **Tổng** | | **2.000** | **385** | **1.615** | **19,25%** |

Các tỷ lệ trong từng ô **cố ý khác nhau** để người học thấy nguy cơ chọn lọc theo usage. Chúng **không** phải ước lượng tác động riêng của việc dùng tính năng.

### 4.1. Đối soát số người và outcome

Theo assignment:

- C: `900+100=1.000` người, `135+30=165` chuyển đổi.
- T: `300+700=1.000` người, `45+175=220` chuyển đổi.
- Tổng: `1.000+1.000=2.000`; `165+220=385` chuyển đổi; `2.000-385=1.615` không chuyển đổi.

Theo usage:

- `D=0`: `900+300=1.200` người, `135+45=180` chuyển đổi.
- `D=1`: `100+700=800` người, `30+175=205` chuyển đổi.
- Tổng usage cũng bằng **2.000 người, 385 chuyển đổi**. Một người không được xuất hiện ở hai ô.

### 4.2. Noncompliance và crossover

| Chỉ số | Phép tính | Giá trị |
| --- | --- | ---: |
| Người T thực dùng | `700/1.000` | **70%** |
| Người T không thực dùng | `300/1.000` | **30%** |
| Người C bị crossover sang luồng mới | `100/1.000` | **10%** |
| Người C không dùng luồng mới | `900/1.000` | **90%** |
| Chênh xác suất dùng luồng mới giữa assignment | `70\%-10\%` | **60 điểm phần trăm** |

Sự lệch giữa nhóm được gán và sử dụng thật không tự có nghĩa randomization thất bại. Randomization diễn ra **trước usage**; noncompliance là chuyện có thể xảy ra **sau assignment**. Tuy nhiên, crossover có thể làm **hiệu ứng ITT loãng hơn hiệu ứng của việc thực nhận** và cần điều tra vì có thể do lỗi phân nhóm trên nhiều thiết bị hoặc tracking.

## 5. ITT: phân tích tất cả người theo nhóm ban đầu

**Intention-to-treat (ITT)** giữ **`Z` = nhóm được phân tại `t0`**, không tự chuyển người theo phiên bản sau đó. Với ví dụ đủ outcome:

\[
\widehat p_C
=\frac{135+30}{900+100}
=\frac{165}{1000}=0{,}165,
\]

\[
\widehat p_T
=\frac{45+175}{300+700}
=\frac{220}{1000}=0{,}22.
\]

Hiệu số tỷ lệ của assignment:

\[
\boxed{
\widehat\Delta_{\mathrm{ITT}}
=0{,}22-0{,}165
=0{,}055
=\textbf{+5{,}50 điểm phần trăm}.
}
\]

Mức tăng **tương đối so với Control**:

\[
\frac{0{,}22-0{,}165}{0{,}165}
=\frac{0{,}055}{0{,}165}
\approx33{,}33\%.
\]

**Không nhầm +5,50 điểm phần trăm với +33,33% tương đối.** Hai con số biểu diễn cùng hiệu số trên hai thang đo khác nhau.

### 5.1. ITT trả lời câu hỏi gì?

Trong thiết kế hợp lệ, `\widehat\Delta_{\mathrm{ITT}}` ước lượng tác động trung bình của **được gán/chính sách mở luồng mới** so với **được gán chính sách cũ**, **bao gồm thực tế một số người không dùng và một số người crossover**.

Đó là đại lượng phù hợp với quyết định “mở tính năng cho tập đủ điều kiện theo quy trình phân nhóm/triển khai tương tự”. ITT không tự cho biết “nếu mọi người đều bắt buộc dùng luồng mới, họ sẽ tăng chuyển đổi chính xác 5,5 điểm phần trăm”.

### 5.2. Người không dùng vẫn nằm trong mẫu số của ITT

**300 người T không dùng** không bị xóa; **100 người C đã dùng nhầm** không bị chuyển sang T. Nếu chỉ giữ người thực dùng ở T và không dùng ở C, ta đã **đổi mẫu**, thường đổi cả estimand và nguy cơ thiên lệch.

### 5.3. ITT không có nghĩa “đặt missing outcome bằng 0”

“Giữ mọi người đã randomize” là nguyên tắc lựa chọn quần thể, **không phải giấy phép tự tạo kết quả**. Nếu không biết một người có chuyển đổi hay chưa vì log lỗi, outcome là **không biết**, cần quy trình điều tra, imputing có giả định phù hợp, bounding/sensitivity hoặc báo giới hạn. **Ví dụ chính** giả định outcome của cả 2.000 người đầy đủ, nên các tỷ lệ trên có mẫu số 1.000 mỗi nhóm.

## 6. Độ bất định của ITT: hiệu số có cả sai số

Ngay cả trong A/B được randomize đúng, +5,5 điểm phần trăm chỉ là **ước lượng trên mẫu**. Với hai nhóm độc lập và outcome nhị phân, sai số chuẩn Wald **không gộp** cho hiệu số tỷ lệ:

\[
SE_{\widehat\Delta}
=\sqrt{
\frac{\widehat p_T(1-\widehat p_T)}{n_T}
+\frac{\widehat p_C(1-\widehat p_C)}{n_C}
}.
\]

Thay số:

\[
SE_{\widehat\Delta}
=\sqrt{\frac{0{,}22(0{,}78)}{1000}
+\frac{0{,}165(0{,}835)}{1000}}
\approx0{,}01759.
\]

Khoảng tin cậy Wald hai phía gần đúng 95%:

\[
\widehat\Delta
\pm1{,}96SE_{\widehat\Delta}
\approx0{,}055\pm0{,}03447
\approx[0{,}02053;\ 0{,}08947].
\]

Theo **điểm phần trăm**:

\[
\boxed{
\mathrm{CI}_{95\%}^{\mathrm{Wald}}
\approx[+2{,}05;\ +8{,}95]\ \text{điểm phần trăm}.
}
\]

Với giả thuyết không `H_0:p_T-p_C=0`, tỷ lệ gộp:

\[
\widehat p_{\mathrm{pool}}
=\frac{165+220}{1000+1000}
=0{,}1925.
\]

Sai số chuẩn dưới giả thuyết không:

\[
SE_0
=\sqrt{0{,}1925(1-0{,}1925)
\left(\frac{1}{1000}+\frac{1}{1000}\right)}
\approx0{,}01763,
\]

nên `z\approx0,055/0,01763\approx3,12`, p-value **hai phía ≈0,0018** theo z-test gần đúng. Ở mức `\alpha=0,05`, ví dụ **bác bỏ giả thuyết bằng nhau** theo phép kiểm định đã chọn.

**Điều này chưa tự chứng minh giá trị kinh doanh đủ lớn** hoặc không có lỗi logging, SRM, interference. Khoảng tin cậy và p-value chỉ đáng diễn giải theo điều kiện thiết kế và phương pháp thống kê; cũng không có nghĩa xác suất “giả thuyết không đúng” là 99,82%.

### 6.1. Vấn đề khi phân ngẫu nhiên theo cụm

Nếu giao diện được gán **theo tòa nhà, chủ nhà hoặc hộ gia đình** nhưng tính SE như 2.000 người độc lập, bất định có thể bị đánh giá thấp. Phải dựa vào **đơn vị randomization**, tương quan trong cụm và số cụm. Các công thức trên chỉ minh họa **phân theo người độc lập**.

## 7. As-treated: gom người theo thứ họ thật dùng

**As-treated analysis** thay biến nhóm từ **`Z`** sang **`D`**, rồi so outcome của mọi người có `D=1` với mọi người có `D=0`, bất kể assignment ban đầu.

Từ cùng bảng mục 4:

\[
\widehat p_{D=1}
=\frac{175+30}{700+100}
=\frac{205}{800}
=25{,}625\%,
\]

\[
\widehat p_{D=0}
=\frac{45+135}{300+900}
=\frac{180}{1200}
=15{,}00\%.
\]

Hiệu số mô tả theo usage:

\[
\boxed{
\widehat\Delta_{\mathrm{as-treated}}
=25{,}625\%-15{,}00\%
=\textbf{+10{,}625 điểm phần trăm}.
}
\]

**Đây là một chênh lệch quan sát theo usage**, không mặc nhiên là tác động nhân quả của việc dùng luồng mới.

### 7.1. Vì sao con số lớn hơn ITT?

Những người thật sự dùng luồng mới có thể **khác người không dùng về nhu cầu thuê, động lực liên hệ, thiết bị, thời gian rảnh, kinh nghiệm**. Những yếu tố ấy vừa dự báo `D` vừa dự báo `Y`.

Trong nhóm C, những người crossover có tỷ lệ chuyển đổi `30/100=30\%`, cao hơn `135/900=15\%` của người C không dùng. Chênh lệch ấy **không do assignment T/C**, vì cả hai đều thuộc **C**. Nó cho thấy sử dụng thật có thể liên quan mạnh tới **sự tự chọn** và không thể thay thế randomization bằng một cột event.

Đồng thời, bản thân luồng mới có thể khiến một số người sử dụng hay không; khi đó condition trên `D` có thể tạo **selection/collider bias** ngay cả khi `Z` ngẫu nhiên.

### 7.2. Không đọc `+10,625` là “hiệu quả nếu ép mọi người dùng”

Muốn suy ra tác động của việc **thực dùng** luồng mới, cần giải quyết khác biệt giữa hai tập `D=1` và `D=0`, vấn đề biến hậu can thiệp, timing và định nghĩa sử dụng. Một hồi quy điều chỉnh vài biến nền không tự loại hết confounders chưa đo và không tự khôi phục tính ngẫu nhiên của `D`.

## 8. Naive per-protocol: chỉ giữ người tuân thủ assignment

Một phương án phổ biến khác:

- Giữ người **được gán T và thật dùng luồng mới**: 700 người, 175 chuyển đổi.
- Giữ người **được gán C và không dùng luồng mới**: 900 người, 135 chuyển đổi.
- Loại **300 người được gán T nhưng không dùng** và **100 người được gán C có crossover**.

Tính:

\[
\widehat\Delta_{\mathrm{PP,naive}}
=\frac{175}{700}-\frac{135}{900}
=25\%-15\%
=\textbf{+10{,}00 điểm phần trăm}.
\]

Nhưng quần thể lúc này chỉ còn **1.600/2.000 người**. Tỷ lệ bị loại **không cân xứng**:

\[
\frac{300}{1000}=30\%\text{ ở T},\qquad
\frac{100}{1000}=10\%\text{ ở C}.
\]

**Một phân tích “chỉ người tuân thủ” bằng cách lọc như trên không tự ước lượng tác động per-protocol nhân quả.** Việc tuân thủ có thể phụ thuộc vào nhu cầu, tình trạng thiết bị, thời gian có sẵn và chính kết quả trung gian do assignment gây ra. Chọn mẫu theo compliance làm **phá cân bằng do randomization**.

### 8.1. “Per-protocol effect” là estimand, không phải lệnh WHERE

Một tác động per-protocol có ý nghĩa nhân quả có thể được định nghĩa cho **chiến lược thật sự thực hiện đúng protocol**, nhưng để ước lượng thường cần:

1. Định nghĩa rõ protocol và thời điểm tuân thủ.
2. Ghi các yếu tố dự báo compliance và outcome **được đo đúng thời điểm**.
3. Nêu các giả định về exchangeability/positivity/consistency và dữ liệu mất theo dõi.
4. Áp dụng phương pháp thích hợp như **inverse-probability-of-adherence weighting**, g-methods hoặc thiết kế bổ sung khi có căn cứ.

Trong bài này, `+10 điểm phần trăm` chỉ là **naive compliant-only contrast**, không chứng minh causal per-protocol effect.

## 9. Ba kết quả từ cùng dữ liệu — ba câu hỏi khác nhau

| Phương án | Dựa trên nhóm nào? | Nhóm 0: chuyển đổi/người | Nhóm 1: chuyển đổi/người | Chênh lệch | Đọc đúng |
| --- | --- | --- | --- | ---: | --- |
| **ITT** | **Assignment `Z`** | C: **165/1.000 = 16,5%** | T: **220/1.000 = 22,0%** | **+5,50 đ.%** | Tác động của **được gán** T so C, nếu randomization và đo lường hợp lệ |
| **As-treated** | **Usage `D`** | Không dùng: **180/1.200 = 15,0%** | Có dùng: **205/800 = 25,625%** | **+10,625 đ.%** | Liên hệ mô tả theo **đã dùng**; dễ confounding |
| **Naive per-protocol** | Chỉ người **tuân thủ `Z=D`** | C và không dùng: **135/900 = 15,0%** | T và có dùng: **175/700 = 25,0%** | **+10,00 đ.%** | So nhóm sau loại theo compliance; dễ selection bias |

**Không so ba con số bằng cách hỏi “phương án nào cho hiệu quả lớn nhất?”**. Trước hết cần hỏi chúng có **cùng dân số, cùng treatment definition, cùng đơn vị và cùng estimand** hay không. Ở đây câu trả lời là **không**.

### 9.1. Dấu của chênh lệch cũng có thể khác

Trong tình huống khác, những người có nhu cầu rất cao có thể tự tìm giao diện mới ngay cả khi giao diện gây thêm bước phiền toái; as-treated sẽ có tỷ lệ outcome cao do **selection**, trong khi ITT có thể gần 0 hoặc âm. Ngược lại, người cần hỗ trợ nhiều có thể dùng tính năng mới nhiều hơn nhưng có outcome nền thấp hơn, khiến as-treated thấp hơn ITT.

**Không có quy tắc toán học rằng as-treated luôn có hiệu ứng điểm lớn hơn ITT.** Số liệu ở bài chỉ là một tình huống cụ thể.

## 10. Sơ đồ nguyên nhân: vì sao sử dụng thật không còn ngẫu nhiên?

Gọi:

- `Z` = assignment ngẫu nhiên.
- `D` = có sử dụng luồng mới sau assignment.
- `U` = mức quan tâm/khả năng liên hệ **không đo hết**.
- `Y` = có liên hệ hợp lệ trong 7 ngày.

~~~mermaid
flowchart LR
    Z["Assignment Z (ngẫu nhiên)"] --> D["Usage D (hậu can thiệp)"]
    D --> Y["Conversion Y"]
    U["Nhu cầu thuê / khả năng thao tác U"] --> D
    U --> Y
    Z -.->|Đường tác động trực tiếp có thể tồn tại| Y
~~~

Nhờ randomization, `Z` có thể độc lập với những yếu tố nền `U` trước khi thử nghiệm. Nhưng `D` có nhiều nguyên nhân: **assignment Z** và **nhu cầu U**. Khi phân tích chỉ người dùng hoặc condition trên usage, ta đang chọn theo một biến chịu cả hai tác động, có thể tạo sự phụ thuộc giữa `Z` và `U`, đồng thời so những nhóm có phân bố `U` khác nhau.

Đường chấm **`Z→Y`** là một **khả năng cần kiểm tra**, không khẳng định chắc có trong dữ liệu. Ví dụ assignment có thể thay đổi banner, thông báo hay tốc độ tải ngay cả khi người dùng chưa thực sự dùng luồng; khi đó ITT có thể có đường tác động ngoài `D` và điều kiện **exclusion restriction** cho instrumental variables không đúng.

### 10.1. Mediator và collider không giống confounder

- **Confounder của D→Y:** `U` đã tồn tại trước usage, ảnh hưởng cả sử dụng và chuyển đổi.
- **Mediator của Z→Y:** `D` có thể là một phần cơ chế assignment tác động outcome.
- **Collider trong đường `Z→D←U`:** chọn/điều kiện hóa theo `D` có thể mở mối liên hệ giữa `Z` và `U`.

Không phải mọi cách điều chỉnh `D` đều có diễn giải nhân quả; cần mục tiêu **direct/indirect effect** riêng và giả định nhận dạng tương ứng.

## 11. Tại sao không thể “chuyển người đã dùng T từ Control sang Treatment”?

Randomization diễn ra ở `t0`; mục đích là làm nhóm so sánh **không bị người dùng tự chọn**. Nếu sau bảy ngày ta:

1. Đổi nhãn nhóm của 100 người C đã dùng luồng mới sang T;
2. Chuyển 300 người T không dùng sang C;
3. Chạy lại kiểm định như thể hai nhóm vẫn được randomize;

thì thực chất đang làm **as-treated**, trong đó nhóm do hành vi hậu assignment quyết định. **Randomization của `Z` không truyền tự động sang `D`**.

Đây không phải lỗi cú pháp SQL mà là thay đổi căn bản **đại lượng cần đo và điều kiện nhận dạng**. Để báo tác động ITT, giữ nguyên **assigned_group**, đồng thời tạo bảng **compliance/crossover** riêng để đánh giá chất lượng triển khai và giải thích sự loãng hiệu ứng.

## 12. ITT trong khung potential outcomes

Để rõ câu hỏi nhân quả, phân biệt:

- `Y_i^{Z}(1)`: outcome của người `i` nếu **được gán T**.
- `Y_i^{Z}(0)`: outcome nếu **được gán C**.
- `D_i(1)` và `D_i(0)`: việc người ấy **thực dùng luồng mới** dưới mỗi assignment khả dĩ.

Tác động trung bình của chính sách gán trên dân số đủ điều kiện:

\[
\mathrm{ITT}_Y
=E[Y^{Z}(1)-Y^{Z}(0)].
\]

Trong ngẫu nhiên hóa hợp lệ, với consistency, không có interference đáng kể và outcome đầy đủ/được xử lý hợp lý, ta có thể dùng:

\[
\widehat{\mathrm{ITT}}_Y
=\overline Y_{\{Z=T\}}-\overline Y_{\{Z=C\}}.
\]

Nếu người dùng thực sự dùng hay không phụ thuộc vào assignment, ITT đã **gộp tất cả các đường tác động do chính sách gán** (như cơ hội tiếp xúc, động lực, hành vi sử dụng, thay đổi khác kèm theo) thành một hiệu ứng tổng.

### 12.1. Hiệu ứng của “thực dùng” là một câu hỏi khác

Muốn định nghĩa tác động của treatment thật nhận, cần potential outcomes theo **một can thiệp lên việc nhận/sử dụng** được xác định rõ, chẳng hạn:

\[
Y_i^{D}(1),\quad Y_i^{D}(0).
\]

Tuy nhiên, “bắt một người sử dụng sản phẩm” không phải lúc nào cũng là can thiệp khả thi hay có nghĩa như “mở tính năng”. Cần xác định **thế nào là sử dụng**, mức độ/dose, thời điểm, phiên bản, và liệu việc thay D có làm thay những yếu tố khác không. So `E[Y\mid D=1]` với `E[Y\mid D=0]` **không đủ** để nhận dạng `E[Y^{D}(1)-Y^{D}(0)]`.

## 13. Instrumental variables: có thể dùng assignment để học về sử dụng?

Vì `Z` được randomize và làm tăng xác suất dùng luồng mới, đôi khi có thể xem `Z` là một **instrument** cho việc thực nhận `D`. Với outcome nhị phân và treatment nhị phân, tỷ số Wald minh họa:

\[
\widehat{\mathrm{LATE}}_{\mathrm{Wald}}
=\frac{
E[Y\mid Z=T]-E[Y\mid Z=C]
}{
E[D\mid Z=T]-E[D\mid Z=C]
}.
\]

Trong bộ số liệu:

\[
\underbrace{E[Y\mid Z=T]-E[Y\mid Z=C]}_{\text{ITT outcome}}
=0{,}22-0{,}165
=0{,}055,
\]

\[
\underbrace{E[D\mid Z=T]-E[D\mid Z=C]}_{\text{first stage}}
=0{,}70-0{,}10
=0{,}60.
\]

Tỷ số:

\[
\boxed{
\widehat{\mathrm{LATE}}_{\mathrm{Wald}}
=\frac{0{,}055}{0{,}60}
\approx0{,}09167
=\textbf{+9{,}17 điểm phần trăm}.
}
\]

**Đây chỉ là một phép tính IV minh họa có điều kiện**. Không tự công bố “tác động sử dụng thật chính xác +9,17 điểm phần trăm” từ bốn ô đếm nếu các giả định dưới đây chưa được bảo vệ.

### 13.1. Các giả định quan trọng của IV/CACE

1. **Random assignment/independence:** `Z` được phân ngẫu nhiên và không phụ thuộc potential outcomes và các potential compliance states theo thiết kế.
2. **Relevance (first stage):** `Z` thật sự làm đổi xác suất `D=1`; ở bài là **+60 điểm phần trăm**.
3. **Exclusion restriction:** `Z` tác động lên outcome **chỉ qua treatment D** được định nghĩa, không bằng đường khác như thông báo trực tiếp hoặc thay đổi tốc độ app ngoài usage.
4. **Monotonicity:** không có “defiers” — người sẽ dùng luồng mới nếu được gán C nhưng lại không dùng nếu được gán T, với treatment và assignment được định nghĩa nhất quán.
5. **Consistency, không có interference và đo lường đáng tin:** các phiên bản treatment và outcome có nghĩa ổn định, không làm người này tác động người khác theo cách chưa mô hình hóa; không mất dữ liệu phân biệt giữa nhóm.

Các giả định **exclusion** và **monotonicity** đặc biệt khó kiểm tra trực tiếp. Nếu assignment bản thân thay nhiều yếu tố UX ngoài việc dùng luồng mới, **exclusion có thể sai**. Nếu `D` là “đã nhấp sau khi thấy quảng bá”, assignment có thể tác động outcome qua đường **không nhấp**, càng cần thận trọng.

### 13.2. CACE/LATE chỉ dành cho compliers tại thiết kế này

Dưới monotonicity và giả định IV, có thể mô tả các *principal strata* theo cặp không quan sát được `(D_i(0),D_i(1))`:

| Loại | `D_i(0)` | `D_i(1)` | Ý nghĩa |
| --- | ---: | ---: | --- |
| **Never-takers** | 0 | 0 | Không dùng luồng mới dưới cả hai assignment |
| **Compliers** | 0 | 1 | Chỉ dùng luồng mới khi được gán T |
| **Always-takers** | 1 | 1 | Dùng luồng mới dù được gán C |
| **Defiers** | 1 | 0 | Ngược chiều assignment |

Với **monotonicity**, các tỷ lệ trong quần thể có thể suy từ first stage **theo mô hình IV**:

\[
P(\text{always-taker})=P(D=1\mid Z=C)\approx10\%,
\]

\[
P(\text{complier})\approx70\%-10\%=60\%,
\]

\[
P(\text{never-taker})=P(D=0\mid Z=T)\approx30\%.
\]

Đây là **tỷ lệ ước lượng dưới giả định**, không phải danh sách người nào thuộc tầng nào. Một người `T,D=1` có thể là **complier hoặc always-taker**; từ dữ liệu quan sát một lần không biết họ sẽ làm gì dưới assignment còn lại.

**LATE/CACE không mặc nhiên là ATE trên mọi người**. Nếu cần ra quyết định triển khai chính sách cho tất cả người đủ điều kiện, **ITT vẫn là kết quả chính quan trọng**. LATE có thể hỗ trợ hiểu một tác động cục bộ ở những người mà việc gán thật sự đổi hành vi sử dụng.

### 13.3. Bất định của tỷ số IV

Tỷ số `0,055/0,60` có **sai số trong cả tử số và mẫu số**. Không được lấy khoảng tin cậy của ITT rồi **chia hai đầu cho 0,60** như thể first stage là hằng số đã biết. Cần phương pháp suy luận IV phù hợp như delta method, bootstrap theo đơn vị ngẫu nhiên/cụm hoặc các phương pháp robust với instrument yếu khi cần; kiểm tra first-stage strength và thiết kế phân tầng.

**Phép tính 9,17 điểm phần trăm trong bài không kèm một CI nhân quả được xác nhận.**

## 14. Treatment-on-the-treated (TOT) và “hiệu ứng trên người dùng”

Trong tài liệu A/B, thuật ngữ **treatment-on-the-treated (TOT)** đôi khi được dùng khá lỏng để nói về ảnh hưởng trên những người thực nhận treatment. Cần hỏi chính xác:

- Có phải **naive as-treated**: `E[Y\mid D=1]-E[Y\mid D=0]`?
- Có phải **naive per-protocol**: chỉ những người tuân thủ `Z=D`?
- Có phải **CACE/LATE** dùng instrument ngẫu nhiên với các giả định IV?
- Có phải **ATT** hoặc tác động trung bình của thực nhận trên một tập người được định nghĩa bằng phương pháp nhân quả khác?

**Không dùng các nhãn này như từ đồng nghĩa.** Đặc biệt, công thức kiểu:

\[
\frac{\mathrm{ITT}}{\text{tỷ lệ dùng trong T}}
\]

chỉ có thể có diễn giải phù hợp trong một số thiết kế **one-sided noncompliance** với nhiều giả định, trong đó **không có crossover ở C** và first stage tương ứng đúng tỷ lệ ấy. Trong **ví dụ này có 10% Control dùng luồng mới**, nên mẫu số IV là **70%−10%=60%**, **không phải 70%**.

### 14.1. Tách hiệu ứng “được cung cấp” khỏi “đã tương tác”

Nếu mục tiêu kinh doanh là quyết định **cung cấp luồng mới** trên sản phẩm, hiệu ứng ITT phù hợp hơn việc nhân bản tác động dự đoán dựa trên nhóm tự sử dụng. Nếu mục tiêu là **tăng sử dụng sau khi cung cấp**, có thể cân nhắc thiết kế một thử nghiệm bổ sung ngẫu nhiên hóa **lời nhắc hướng dẫn**, đo cả adoption và conversion; nhưng cần tách tác động trực tiếp của lời nhắc khỏi tác động qua sử dụng nếu muốn suy luận cơ chế.

## 15. Đặc điểm baseline giải thích sự tự chọn nhưng không bảo đảm sửa được bias

Một vài yếu tố **có từ trước assignment** có thể ảnh hưởng cả usage và conversion:

- Người đã liên hệ nhiều trước thử nghiệm thường có động lực thuê cao.
- Người dùng ở thiết bị cũ có thể không thấy phiên bản mới.
- Thị trường có ít tin phù hợp có thể làm nhu cầu nhấp khác nhau.
- Tài khoản mới có thể cần hướng dẫn nhiều hơn tài khoản lâu năm.

Nếu có `prior_activity`, `device_type_pre`, `market_pre`, ta có thể:

1. Kiểm tra **cân bằng baseline theo `Z`** để chẩn đoán assignment.
2. Xem tỷ lệ **usage/crossover theo `Z` và baseline** để hiểu triển khai.
3. Ước lượng **ITT điều chỉnh biến trước assignment** theo kế hoạch để cải thiện độ chính xác.
4. Báo subgroup theo **baseline đã định trước**, kiểm định tương tác nếu mục tiêu là xem hiệu ứng gán khác nhau.

**Không đồng nghĩa** “có thể điều chỉnh mô hình để biến `D` thành ngẫu nhiên”. Người chọn dùng vẫn có thể khác nhau về nhu cầu chưa đo; biến sau treatment như **số phiên, số lần mở app, số lần nhấp** có thể là mediator/collider. Một phân tích causal về adoption cần kế hoạch nhận dạng riêng, không chỉ nhiều biến hơn trong logistic regression.

## 16. Thiết kế dữ liệu và kiểm tra trước khi diễn giải ITT

Một A/B có ngẫu nhiên hóa đúng nhưng outcome ghi sai vẫn có thể tạo kết quả không đáng tin. Checklist nguồn dữ liệu:

| Thành phần | Cần kiểm tra | Dấu hiệu cần điều tra |
| --- | --- | --- |
| **Assignment** | `user_id` duy nhất, nhóm cố định từ `t0`, version assignment | Một người ở cả C và T |
| **SRM** | Số được gán so tỷ lệ kế hoạch, ví dụ 50:50 | Chênh số lượng bất thường so thiết kế |
| **Eligibility** | Tiêu chí xác định **trước assignment** | Loại người theo hành vi sau gán |
| **Exposure/usage** | Timestamp, version, thiết bị, tính đầy đủ log | Crossover, event trùng, phiên bản lạ |
| **Outcome** | Có ≥1 contact hợp lệ, deduplicate theo người | Đếm số contact làm số người chuyển đổi |
| **Cửa sổ** | `[t0,t0+7d)`, timezone và data_as_of | Người mới 2 ngày bị gắn Y=0 |
| **Missingness** | `COMPLETE/PENDING/UNKNOWN`, khác nhau theo Z | Log T thiếu nhiều hơn C |
| **Interference** | Người dùng chia thiết bị, cùng hộ, cùng người cho thuê | Một nhóm ảnh hưởng outcome nhóm kia |
| **Metric governance** | Primary/guardrails, số outcome phụ, stopping rule | Chọn outcome hoặc thời điểm dừng sau khi xem p |

### 16.1. Sample ratio mismatch (SRM)

Nếu kế hoạch là 50:50 nhưng thực tế có `1.200` người C và `800` người T mà không có lý do phân tầng được đăng ký, cần kiểm tra hệ thống bucketing, điều kiện log và loại mẫu. Có thể dùng kiểm định binomial/chi-square phù hợp để phát hiện SRM. **Không sửa SRM bằng cách xóa ngẫu nhiên 200 người C** để “cân 1.000–1.000”.

Trong bộ dữ liệu giả định này, **1.000/1.000** khớp kế hoạch, nhưng bản thân cân bằng về `n` chưa chứng minh mọi khóa user, eligibility hay tracking đều đúng.

### 16.2. Crossover không tự làm hỏng ITT

ITT vẫn là một ước lượng có ý nghĩa của **chính sách assignment**, ngay cả khi một phần người dùng không tuân thủ, miễn các giả định và dữ liệu tương ứng được đáp ứng. Nhưng nếu control được xem phiên bản mới qua lỗi sản phẩm, cần:

- Xác định lỗi ở **tầng assignment hay tầng thực thi**.
- Báo tỷ lệ crossover và ảnh hưởng tới câu hỏi triển khai.
- Kiểm tra xem outcome/event logging có bị ảnh hưởng bởi phiên bản/thiết bị không.
- Không tự xóa người crossover khỏi ITT để “làm hiệu ứng đẹp hơn”.

## 17. Outcome thiếu khác với “không dùng”

Sự khác nhau giữa `D=0`, `D=UNKNOWN`, `Y=0`, `Y=PENDING` và `Y=UNKNOWN` cần được giữ rõ:

| Trạng thái | Ví dụ | Có được gán `0` không? |
| --- | --- | --- |
| `D=0` | Log usage được xác minh đầy đủ, không có dùng luồng mới | **Có** cho biến usage |
| `D=UNKNOWN` | Thiếu event exposure/usage, không biết có dùng không | **Không** tự gán usage=0 |
| `Y=0` | Đủ 7 ngày và không có contact hợp lệ trong log hoàn chỉnh | **Có** cho outcome |
| `Y=PENDING` | Mới được gán 2 ngày, chưa đủ thời gian | **Không** tự gán outcome=0 |
| `Y=UNKNOWN` | Mất log hoặc lỗi ghép ID ở cửa sổ outcome | **Không** tự gán outcome=0 |

**Bảng 2.000 người trong mục 4 là trường hợp đủ dữ liệu.** Phần dưới là **kịch bản chẩn đoán riêng**, không phải tự thêm missing vào bảng kết quả đã hoàn tất ở mục 4.

### 17.1. Một kịch bản thiếu outcome độc lập

Giả sử một snapshot khác có:

| Assignment | Người được gán | Outcome đã biết | Chuyển đổi trong outcome đã biết | Outcome chưa biết |
| --- | ---: | ---: | ---: | ---: |
| C | **1.000** | **990** | **165** | **10** |
| T | **1.000** | **980** | **220** | **20** |

Chỉ dùng complete cases cho ra:

\[
\widehat p_C^{\mathrm{observed}}
=165/990\approx16{,}67\%,\quad
\widehat p_T^{\mathrm{observed}}
=220/980\approx22{,}45\%.
\]

Hiệu số **≈+5,78 điểm phần trăm** trong **người có outcome**, nhưng không tự là ITT cho tất cả người được phân ngẫu nhiên nếu missing không độc lập với outcome.

Với outcome nhị phân 0/1 trên **tập 1.000 người mỗi nhóm**, không cần giả định missing ngẫu nhiên để đặt **biên logic**:

\[
\Delta_{\min}
=\frac{220}{1000}-\frac{165+10}{1000}
=\textbf{+4{,}50 điểm phần trăm},
\]

\[
\Delta_{\max}
=\frac{220+20}{1000}-\frac{165}{1000}
=\textbf{+7{,}50 điểm phần trăm}.
\]

**Biên +4,50 đến +7,50 điểm phần trăm không phải khoảng tin cậy 95%.** Nó chỉ mô tả những giá trị outcome chưa biết có thể tạo ra trong **snapshot giả định này**; không phản ánh sai số do phân ngẫu nhiên, mô hình, thay đổi thời gian hay nhiễu đo khác.

Nếu outcome được ghi đầy đủ trở lại, cần phân tích bằng kết quả đã được xác minh và giữ assignment ban đầu; không trộn tùy tiện dòng “full-data” với “snapshot missing” để tăng `n`.

## 18. Phân tích theo exposure/usage chỉ phục vụ mục tiêu riêng

Một dashboard có thể yêu cầu đồng thời:

- **ITT conversion:** tác động chính sách assignment, trên toàn bộ người đủ điều kiện.
- **Take-up:** tỷ lệ thật dùng luồng mới theo `Z`, báo **70%** ở T và **10%** ở C.
- **Exposure coverage:** tỷ lệ xác minh đã nhìn thấy version được gán.
- **As-treated descriptive conversion:** conversion theo usage thật để hiểu hành vi, **không gắn nhãn “causal uplift”**.
- **Compliant-only descriptive conversion:** kết quả nhóm tuân thủ để xem chất lượng dữ liệu và hành vi, không thay ITT.

Thứ tự ưu tiên là **ITT được chốt trước** cho quyết định rollout, các phân tích usage giúp **giải thích cơ chế và triển khai**. Việc có p-value nhỏ hơn trong as-treated không phải căn cứ để thay phân tích chính.

### 18.1. Vì sao không dùng một KPI “conversion trên người dùng tính năng”?

Số người trong mẫu số của KPI này là một biến **có thể bị treatment ảnh hưởng**. Nếu giao diện mới khiến **nhiều người ít quan tâm cũng thử dùng**, conversion trên người dùng tính năng có thể giảm dù tổng conversion trên toàn bộ người được gán tăng; ngược lại, nếu chỉ những người có nhu cầu cao sử dụng, KPI có thể tăng dù ITT không đổi. Do đó KPI usage cần đọc cùng **take-up, assignment và ITT**.

## 19. Kết quả thử nghiệm và mức lợi ích tối thiểu

Giả sử nhóm sản phẩm cần tăng **ít nhất +3 điểm phần trăm** conversion để bù chi phí triển khai. Đây là **ngưỡng kinh doanh minh họa**, không phải ngưỡng thống kê tự sinh.

Kết quả mẫu:

- ITT **+5,50 điểm phần trăm**, lớn hơn 3 ở mức **ước lượng điểm**.
- Nhưng khoảng Wald gần đúng 95% **+2,05 đến +8,95 điểm phần trăm**, vẫn chứa các hiệu ứng **nhỏ hơn +3 điểm phần trăm**.
- Vì thế kiểm định `H_0:\Delta=0` có p≈0,0018 **không chứng minh** đã vượt ngưỡng lợi ích **+3** theo cùng chuẩn bất định.

Để quyết định rollout cần cân nhắc:

1. Bất định về **lợi ích kinh doanh tối thiểu**.
2. Guardrails: chất lượng liên hệ, spam, yêu cầu sai, khiếu nại, latency, chi phí hỗ trợ.
3. Crossover và khả năng triển khai ở quy mô lớn làm thay take-up.
4. Tính ổn định qua các thời điểm, thị trường và phiên bản.
5. Nguy cơ interference như một người cho thuê nhận quá nhiều yêu cầu và giảm phản hồi, ảnh hưởng đến người khác.

**Không nhân as-treated +10,625 điểm phần trăm với toàn bộ người dùng để dự báo tác động rollout.** Đó không phải ước lượng causal policy effect của việc mở tính năng.

### 19.1. Phép chiếu quy mô cần giả định

Nếu tác động ITT thật **giữ nguyên +5,5 điểm phần trăm**, mở luồng mới cho **10.000 người đủ điều kiện tương tự** sẽ gắn với khoảng `10.000×0,055=550` lượt **người chuyển đổi tăng thêm** trong kỳ theo dõi. Đây là **phép chiếu điều kiện**, không phải lời hứa: quần thể mới, take-up, supply và năng lực xử lý có thể khác. Một khoảng bất định đơn giản dựa trên CI mẫu cho hiệu ứng là khoảng **205 đến 895 người** trên 10.000, trước các vấn đề suy rộng và vận hành.

## 20. Python/pandas/SciPy: tạo dữ liệu, tính ITT và hai phân tích usage

Đoạn Python sau **tự chứa**, dùng `NumPy`, `pandas` và `SciPy`, **không đọc cơ sở dữ liệu**. Mỗi người được tạo đúng **một dòng** theo số đếm của mục 4. Chuyển đổi được sắp đặt trong mỗi ô để dễ đối soát; **không mô phỏng một tiến trình randomization thực tế**.

~~~python
import numpy as np
import pandas as pd
from scipy.stats import norm

ALPHA = 0.05

# (assigned_group, used_new_flow, n_users, n_converted)
cells = [
    ("C", 0, 900, 135),
    ("C", 1, 100,  30),
    ("T", 0, 300,  45),
    ("T", 1, 700, 175),
]

# Một dòng mỗi user_id; không được dùng sự kiện click làm unit.
records = []
for assigned, used, n, successes in cells:
    for i in range(n):
        records.append({
            "user_id": f"{assigned}_D{used}_{i+1:04d}",
            "assigned_group": assigned,
            "used_new_flow": int(used),
            "converted_7d": int(i < successes),
            "outcome_complete": True,
            "usage_log_complete": True,
        })

users = pd.DataFrame(records)
assert len(users) == 2000
assert users["user_id"].is_unique
assert users["assigned_group"].isin(["C", "T"]).all()
assert users["used_new_flow"].isin([0, 1]).all()
assert users["converted_7d"].isin([0, 1]).all()
assert users[["outcome_complete", "usage_log_complete"]].all().all()
assert int(users["converted_7d"].sum()) == 385

table = users.groupby(
    ["assigned_group", "used_new_flow"], as_index=False
).agg(
    n_users=("user_id", "size"),
    n_converted=("converted_7d", "sum")
)
print("FOUR CELLS OF ASSIGNMENT x USAGE")
print(table.to_string(index=False))

expected = pd.DataFrame(
    cells, columns=[
        "assigned_group", "used_new_flow",
        "n_users", "n_converted"
    ]
)
assert table.equals(expected)

# 1. ITT: theo nhóm ĐƯỢC GÁN, bất kể có dùng hay không.
itt = users.groupby("assigned_group").agg(
    n=("user_id", "size"),
    successes=("converted_7d", "sum"),
    actual_users=("used_new_flow", "sum")
)
itt["conversion_rate"] = itt["successes"] / itt["n"]
itt["take_up_rate"] = itt["actual_users"] / itt["n"]

assert itt.loc["C", "n"] == itt.loc["T", "n"] == 1000
assert itt.loc["C", "successes"] == 165
assert itt.loc["T", "successes"] == 220
assert np.isclose(itt.loc["C", "take_up_rate"], 0.10)
assert np.isclose(itt.loc["T", "take_up_rate"], 0.70)

pc = float(itt.loc["C", "conversion_rate"])
pt = float(itt.loc["T", "conversion_rate"])
itt_rd = pt - pc
assert np.isclose(pc, 0.165)
assert np.isclose(pt, 0.22)
assert np.isclose(itt_rd, 0.055)

# ITT uncertainty: Wald CI, unpooled SE; pooled z test.
nc, nt = int(itt.loc["C", "n"]), int(itt.loc["T", "n"])
se_unpooled = np.sqrt(
    pc*(1-pc)/nc + pt*(1-pt)/nt
)
zcrit = norm.ppf(1-ALPHA/2)
itt_ci = (
    itt_rd - zcrit*se_unpooled,
    itt_rd + zcrit*se_unpooled,
)
p_pooled = (
    itt.loc["C", "successes"] + itt.loc["T", "successes"]
) / (nc + nt)
se0 = np.sqrt(
    p_pooled*(1-p_pooled)*(1/nc + 1/nt)
)
z = itt_rd/se0
itt_pvalue = float(2*norm.sf(abs(z)))
assert 0.0015 < itt_pvalue < 0.0025
assert 0.020 < itt_ci[0] < 0.021
assert 0.089 < itt_ci[1] < 0.090

print("\nITT (assignment-based)")
print(itt.to_string())
print({
    "effect_pp": itt_rd*100,
    "95pct_CI_pp": (itt_ci[0]*100, itt_ci[1]*100),
    "two_sided_p_value": itt_pvalue,
})

# 2. AS-TREATED: theo usage; CHỈ MÔ TẢ, không tự là causal.
as_treated = users.groupby("used_new_flow").agg(
    n=("user_id", "size"),
    successes=("converted_7d", "sum")
)
as_treated["rate"] = (
    as_treated["successes"]/as_treated["n"]
)
assert as_treated.loc[0, "n"] == 1200
assert as_treated.loc[1, "n"] == 800
assert as_treated.loc[0, "successes"] == 180
assert as_treated.loc[1, "successes"] == 205
as_treated_rd = (
    as_treated.loc[1, "rate"] - as_treated.loc[0, "rate"]
)
assert np.isclose(as_treated_rd, 0.10625)
print("\nAS-TREATED descriptive difference (pp):",
      100*as_treated_rd)

# 3. NAIVE PER-PROTOCOL: lọc theo hành vi hậu assignment.
# Đây không tự là tác động per-protocol nhân quả.
compliant = users.loc[
    ((users["assigned_group"] == "T")
     & (users["used_new_flow"] == 1))
    | ((users["assigned_group"] == "C")
       & (users["used_new_flow"] == 0))
].copy()
pp = compliant.groupby("assigned_group").agg(
    n=("user_id", "size"),
    successes=("converted_7d", "sum")
)
pp["rate"] = pp["successes"]/pp["n"]
assert len(compliant) == 1600
assert pp.loc["C", "n"] == 900
assert pp.loc["T", "n"] == 700
pp_rd = pp.loc["T", "rate"]-pp.loc["C", "rate"]
assert np.isclose(pp_rd, 0.10)
print("NAIVE compliant-only difference (pp):",
      100*pp_rd)

# 4. IV Wald: chỉ diễn giải LATE nếu các GIẢ ĐỊNH IV hợp lệ.
first_stage = (
    itt.loc["T", "take_up_rate"]
    - itt.loc["C", "take_up_rate"]
)
iv_wald = itt_rd/first_stage
assert np.isclose(first_stage, 0.60)
assert np.isclose(iv_wald, 0.055/0.60)
print("First stage (pp):", 100*first_stage)
print("IV Wald ratio, conditional interpretation (pp):",
      100*iv_wald)
~~~

### 20.1. Vì sao phải có nhiều `assert`?

Một bảng 2.000 dòng có thể được tạo thành công nhưng **sai grain, bị nhân qua JOIN, thiếu một ô hoặc đếm outcome khác định nghĩa**. Các kiểm tra yêu cầu:

- Mỗi `user_id` **duy nhất**.
- Mỗi người có **một assignment** và **một status usage/outcome đã xác minh** trong ví dụ.
- C và T cùng có 1.000 người.
- Tổng conversion là **385**, phân đúng bốn ô.
- Chênh lệch ITT **5,5 điểm phần trăm**, as-treated **10,625**, naive per-protocol **10**.

**Kiểm tra số học chưa chứng minh thiết kế nhân quả hợp lệ.** Kết quả còn đòi hỏi log assignment thật, đúng thời điểm, không có interference lớn, không mất outcome lệch nhóm và không thay primary sau khi thấy dữ liệu.

### 20.2. Không so p-value của ITT và as-treated để “chọn kịch bản”

Nếu chạy thêm z-test ở hai nhóm usage, việc có một p-value thấp hơn **không làm usage trở thành randomized**. Nó chỉ phản ánh chênh lệch mô tả giữa các nhóm được chọn bởi hành vi. Trong báo cáo nên dành kiểm định chính cho **ITT đã đăng ký** và dùng phân tích usage để giải thích triển khai, kèm giới hạn.

## 21. R: tính lại ITT, as-treated, per-protocol và first stage

Mã **base R** sau làm việc trực tiếp với **bốn ô tổng hợp** đã xác minh; đủ để tự tính các tỷ lệ mà **không cần tạo 2.000 dòng**. Không yêu cầu cài gói ngoài.

~~~r
cells <- data.frame(
  assigned_group = c("C", "C", "T", "T"),
  used_new_flow = c(0L, 1L, 0L, 1L),
  n = c(900L, 100L, 300L, 700L),
  converted = c(135L, 30L, 45L, 175L)
)

stopifnot(
  sum(cells$n) == 2000L,
  sum(cells$converted) == 385L,
  all(cells$converted <= cells$n)
)

assigned <- aggregate(
  cbind(n, converted) ~ assigned_group,
  data = cells, FUN = sum
)
assigned$rate <- assigned$converted/assigned$n
pc <- assigned$rate[assigned$assigned_group == "C"]
pt <- assigned$rate[assigned$assigned_group == "T"]
itt_rd <- unname(pt-pc)

stopifnot(
  isTRUE(all.equal(pc, 0.165)),
  isTRUE(all.equal(pt, 0.22)),
  isTRUE(all.equal(itt_rd, 0.055))
)
cat("ITT T-C (percentage points):", 100*itt_rd, "\n")

# As-treated: chỉ mô tả tỷ lệ theo usage.
used <- aggregate(
  cbind(n, converted) ~ used_new_flow,
  data = cells, FUN = sum
)
used$rate <- used$converted/used$n
rate0 <- used$rate[used$used_new_flow == 0]
rate1 <- used$rate[used$used_new_flow == 1]
as_treated_rd <- unname(rate1-rate0)
stopifnot(isTRUE(all.equal(as_treated_rd, 0.10625)))
cat("As-treated descriptive difference (pp):",
    100*as_treated_rd, "\n")

# Naive per-protocol: chỉ assignment trùng usage.
compliant <- cells[
  (cells$assigned_group == "T" & cells$used_new_flow == 1L)
  | (cells$assigned_group == "C" & cells$used_new_flow == 0L),
  , drop = FALSE
]
stopifnot(sum(compliant$n) == 1600L)
pp_c <- compliant$converted[
  compliant$assigned_group == "C"
]/compliant$n[compliant$assigned_group == "C"]
pp_t <- compliant$converted[
  compliant$assigned_group == "T"
]/compliant$n[compliant$assigned_group == "T"]
pp_rd <- unname(pp_t-pp_c)
stopifnot(isTRUE(all.equal(pp_rd, 0.10)))
cat("Naive per-protocol difference (pp):", 100*pp_rd, "\n")

# Hai tỷ lệ ITT và kiểm định gần đúng.
nc <- 1000
nt <- 1000
pooled <- (165+220)/(nc+nt)
se0 <- sqrt(pooled*(1-pooled)*(1/nc+1/nt))
z <- itt_rd/se0
itt_p <- 2*pnorm(abs(z), lower.tail = FALSE)
se1 <- sqrt(pc*(1-pc)/nc + pt*(1-pt)/nt)
margin <- qnorm(0.975)*se1
ci <- itt_rd + c(-margin, margin)

stopifnot(
  itt_p > 0.0015,
  itt_p < 0.0025,
  ci[1] > 0.020,
  ci[2] < 0.090
)
cat("ITT two-sided p-value:", itt_p, "\n")
cat("ITT Wald 95% CI (pp):", 100*ci, "\n")

# First stage và tỷ số Wald có điều kiện về giả định IV.
takeup_c <- 100/1000
takeup_t <- 700/1000
first_stage <- takeup_t-takeup_c
wald <- itt_rd/first_stage
stopifnot(
  isTRUE(all.equal(first_stage, 0.60)),
  isTRUE(all.equal(wald, 0.055/0.60))
)
cat("First-stage difference (pp):", 100*first_stage, "\n")
cat("Conditional IV Wald ratio (pp):", 100*wald, "\n")
~~~

### 21.1. Hai công cụ, một câu hỏi định nghĩa

Nếu Python và R cho các tỷ lệ khác nhau, trước khi so thuật toán phải kiểm tra **thứ tự nhóm**, số người, số người đã dùng, outcome hợp lệ, missing, ngày bắt đầu và cách lấy hiệu **T−C**. Không nên để khác biệt đến từ việc một bên gọi “Treatment” theo assignment, bên kia theo usage.

## 22. SQL: tạo bảng assignment và usage riêng, không làm mất người không có event

Với dữ liệu kho, người được gán thường ở một bảng `experiment_assignments`; sự kiện usage và outcome nằm trong hai bảng khác. **Không được INNER JOIN chỉ với người có usage event**, vì ITT cần giữ cả người không dùng. SQL PostgreSQL dưới đây là **mẫu cho schema giả định**, không khẳng định các bảng tồn tại trong hệ thống thực:

- `experiment_assignments(user_id, assigned_group, assigned_at, eligible_before_assignment)`: **một dòng mỗi người**.
- `feature_usage_events(user_id, event_time, event_type, version)`: **nhiều dòng mỗi người**.
- `user_followup_status(user_id, usage_log_complete, outcome_complete)`: tình trạng log **một dòng mỗi người**.
- `valid_contact_events(user_id, event_time, event_valid)`: sự kiện liên hệ.

~~~sql
-- PostgreSQL: tạo 1 dòng/user, không đổi nhóm theo usage thật.
WITH assigned AS (
  SELECT user_id, assigned_group, assigned_at
  FROM experiment_assignments
  WHERE eligible_before_assignment = TRUE
    AND assigned_group IN ('C', 'T')
),
usage_by_user AS (
  SELECT
    a.user_id,
    MAX(
      CASE WHEN u.event_type = 'flow_used'
             AND u.version = 'contact_flow_v2'
             AND u.event_time >= a.assigned_at
             AND u.event_time < a.assigned_at + INTERVAL '7 days'
           THEN 1 ELSE 0 END
    ) AS observed_new_flow_use
  FROM assigned a
  LEFT JOIN feature_usage_events u ON u.user_id = a.user_id
  GROUP BY a.user_id
),
conversion_by_user AS (
  SELECT
    a.user_id,
    MAX(
      CASE WHEN c.event_valid = TRUE
             AND c.event_time >= a.assigned_at
             AND c.event_time < a.assigned_at + INTERVAL '7 days'
           THEN 1 ELSE 0 END
    ) AS observed_conversion
  FROM assigned a
  LEFT JOIN valid_contact_events c ON c.user_id = a.user_id
  GROUP BY a.user_id
),
analysis_users AS (
  SELECT
    a.user_id, a.assigned_group,
    CASE
      WHEN f.usage_log_complete IS TRUE
        THEN u.observed_new_flow_use
      ELSE NULL
    END AS used_new_flow,
    CASE
      WHEN f.outcome_complete IS TRUE
       AND a.assigned_at + INTERVAL '7 days' <= CURRENT_TIMESTAMP
        THEN y.observed_conversion
      ELSE NULL
    END AS converted_7d,
    COALESCE(f.usage_log_complete, FALSE) AS usage_log_complete,
    COALESCE(f.outcome_complete, FALSE) AS outcome_complete
  FROM assigned a
  LEFT JOIN usage_by_user u ON u.user_id = a.user_id
  LEFT JOIN conversion_by_user y ON y.user_id = a.user_id
  LEFT JOIN user_followup_status f ON f.user_id = a.user_id
)
SELECT
  assigned_group,
  used_new_flow,
  COUNT(*) AS n_assigned_in_usage_bucket,
  COUNT(converted_7d) AS n_known_outcomes,
  SUM(CASE WHEN converted_7d = 1 THEN 1 ELSE 0 END)
    AS n_known_converted
FROM analysis_users
GROUP BY assigned_group, used_new_flow
ORDER BY assigned_group, used_new_flow;
~~~

### 22.1. Những điều SQL trên chưa tự giải quyết

**Đây chỉ là mẫu minh họa**, cần kiểm toán trong hệ thống thật:

1. `experiment_assignments` và `user_followup_status` phải đúng **một dòng mỗi user**; nếu không, join sẽ nhân bản số người.
2. Sự kiện usage phải phân biệt **hiển thị** với **thao tác thật**, version chính xác, timestamp trước outcome hợp lý và nhiều thiết bị.
3. Cờ `usage_log_complete` **không đồng nghĩa** `used_new_flow=0`; chỉ suy 0 khi cờ hoàn tất và không có event trong cửa sổ.
4. Cờ `outcome_complete` cần gắn với **cửa sổ 7 ngày, data_as_of, ingestion delay và chất lượng tracking**. Chỉ kiểm tra `CURRENT_TIMESTAMP` không đủ để xác minh log đã hoàn chỉnh.
5. Không dùng `COUNT(*)` sau JOIN raw events để tính cỡ mẫu độc lập, vì mỗi người có thể có nhiều event.
6. Nếu outcome chỉ được tạo sau usage, cần kiểm tra khả năng **lỗi logging phân biệt nhóm** hoặc outcome không thể ghi khi Control/không usage.
7. Trước khi ước lượng ITT, cần báo **bao nhiêu người assigned thiếu outcome**, không tự dùng complete-case rồi gọi mọi người được randomize đã được giữ.

**Điểm thiết kế:** dù SQL cho thêm cột `used_new_flow` để audit compliance, cột **`assigned_group` phải được giữ nguyên** khi tính ITT.

## 23. Bảng điều hành và kiểm soát nhầm estimand

Trong một kết quả A/B đáng tin, nên công bố **hai nhóm thông tin tách biệt**:

| Nhóm chỉ số | Trường | Trình bày |
| --- | --- | --- |
| **Primary ITT** | `n_C`, `n_T` | **1.000 / 1.000** |
| **Primary ITT** | `converted_C`, `converted_T` | **165 / 220** |
| **Primary ITT** | `rate_C`, `rate_T` | **16,5% / 22,0%** |
| **Primary ITT** | `effect_pp` | **+5,50 điểm phần trăm** |
| **Primary ITT** | `ci_95_pp` | **+2,05 đến +8,95 điểm phần trăm**, Wald gần đúng |
| **Primary ITT** | `p_value` | **≈0,0018**, hai phía, z-test gần đúng |
| **Adoption QA** | `takeup_T`, `crossover_C` | **70% / 10%** |
| **Adoption QA** | `first_stage_pp` | **+60 điểm phần trăm** |
| **Usage descriptive** | `as_treated_diff_pp` | **+10,625 điểm phần trăm**, **không mặc định causal** |
| **Compliance descriptive** | `naive_pp_diff_pp` | **+10,00 điểm phần trăm**, mẫu sau chọn lọc |
| **IV exploratory** | `iv_wald_pp` | **+9,17 điểm phần trăm**, **chỉ dưới giả định IV mạnh** |
| **Data QA** | `missing_outcome_by_Z`, `unknown_usage_by_Z` | **0 trong ví dụ chính**; không được tự suy ở dữ liệu thật |

**Tránh một dashboard chỉ có “uplift = 10,625%” mà không ghi nó là chênh lệch theo usage**, không có đơn vị và mẫu số. `10,625` ở đây là **điểm phần trăm**, không phải “10,625% tăng tương đối”.

### 23.1. Tên chỉ số có tác động đến quyết định

Nếu đội sản phẩm đọc `as-treated_diff_pp` thành “causal treatment effect”, họ có thể dự báo lợi ích quá lớn. Nếu chỉ đọc ITT mà bỏ tỷ lệ take-up, họ có thể không phát hiện lỗi rollout hoặc khả năng triển khai không như thử nghiệm. **Bảng tốt giữ ITT làm dòng quyết định chính và usage làm thông tin giải thích/điều tra**.

## 24. Cách viết khuyến nghị kinh doanh có căn cứ

Với một quyết định triển khai luồng mới, nên tách bốn lớp:

**Quan sát:** “Trong 2.000 người đủ điều kiện và có đầy đủ outcome 7 ngày, tỷ lệ gửi liên hệ hợp lệ ở Treatment là 22,0%, ở Control là 16,5%.”

**Suy luận theo thiết kế:** “Hiệu số ITT là +5,50 điểm phần trăm, CI Wald gần đúng 95% +2,05 đến +8,95 điểm phần trăm; kiểm định hai phía p≈0,0018, dưới giả định ngẫu nhiên hóa và đo lường đúng.”

**Sử dụng thực:** “70% Treatment dùng phiên bản mới, trong khi 10% Control crossover. Chênh mô tả as-treated +10,625 điểm phần trăm và naive per-protocol +10,00 điểm phần trăm **không tự phản ánh tác động nhân quả của sử dụng thật**.”

**Giới hạn và quyết định:** “Cần xem guardrails, xác minh crossover, tính ổn định của triển khai và mức lợi ích tối thiểu trước khi mở rộng. Nếu câu hỏi là hiệu ứng của **việc sử dụng**, phải có chiến lược nhân quả riêng và bảo vệ các giả định.”

### 24.1. Kết luận không được chọn theo p-value thuận mắt

Một lần phân tích **ITT có ý nghĩa thống kê** không cho phép giấu tỉ lệ crossover; cũng không cho phép thay kết quả bằng **as-treated** vì nó lớn hơn. Cả ITT và các phân tích bổ sung cần được ghi rõ **vai trò (primary/secondary/exploratory)**, định nghĩa trước hay sau khi xem số liệu, và lý do nghiệp vụ.

## 25. Những lỗi diễn giải thường gặp

| Lỗi | Vì sao sai | Cách làm |
| --- | --- | --- |
| Lọc người không dùng tính năng khỏi Treatment rồi gọi là ITT | ITT giữ nhóm theo assignment | Giữ tất cả người được gán, xử lý outcome thiếu riêng |
| Chuyển 100 người Control crossover sang Treatment | Biến nhóm bị hậu can thiệp quyết định | Báo `Z` và `D` riêng |
| Nhìn `D=1` có conversion cao rồi gọi đó là tác động | Usage có thể do động lực người dùng quyết định | Diễn giải as-treated là mô tả trừ khi có nhận dạng riêng |
| Coi naive per-protocol là per-protocol causal effect | Chọn theo compliance gây selection bias | Xây estimand và phương pháp đúng giả định |
| Dùng `ITT/take-up_T` khi có Control crossover | First stage là take-up T **trừ** take-up C | Nếu đủ IV assumptions mới xét Wald ratio |
| Gọi IV Wald là ATE toàn bộ | LATE là trên compliers theo giả định | Nêu đúng đối tượng và điều kiện |
| Coi người không có usage log là `D=0` | Thiếu dữ liệu khác với không sử dụng | Lưu UNKNOWN, kiểm tra coverage |
| Coi outcome PENDING trong 7 ngày là 0 | Sai thời điểm đo | Gắn PENDING, hoàn tất follow-up |
| Đếm các event contact thay số người | Sai grain, mỗi người nhiều hành động | Tổng hợp cờ 0/1 về mỗi `user_id` |
| So hiệu số điểm phần trăm và phần trăm tương đối như nhau | Khác đơn vị và mẫu số | Báo cả hai với nhãn rõ |
| Nhìn ITT p nhỏ rồi khẳng định vượt MDE kinh doanh | Kiểm định khác ngưỡng thực dụng | Đối chiếu CI và ngưỡng lợi ích tối thiểu |
| Cho rằng sample 50:50 là đủ chứng minh randomization đúng | SRM chỉ một phần QA | Kiểm tra assignment logs, eligibility, ID |
| Dùng tỷ lệ usage làm denominator cho mọi KPI | Denominator bị can thiệp tác động | ITT lấy mẫu số theo assignment |
| Điều chỉnh cho click/phiên sau assignment như covariate nền | Có thể mediator/collider bias | Chọn biến trước assignment và thiết kế mục tiêu rõ |
| Không xét nhiều thiết bị/crossover | Có thể loãng ITT và ảnh hưởng diễn giải D | Audit version, login, session và user mapping |
| Dựa vào ITT của thử nghiệm mà chắc chắn rollout toàn bộ giống hệt | Take-up, dân số, supply và guardrails có thể đổi | Kiểm tra khả năng suy rộng và tác động hệ thống |

## 26. Bài tập vận dụng

Các câu hỏi từ **bộ dữ liệu chính 2.000 người** ở mục 4, trừ bài ghi rõ **snapshot outcome thiếu** của mục 17. **Không gộp snapshot độc lập với bảng chính.** Hãy giải trước khi mở phần tự đối chiếu.

### Bài 1 — Xác định đúng treatment và outcome

Viết đơn vị randomization, `t0`, assignment `Z`, usage `D` và outcome `Y` cho thử nghiệm luồng liên hệ. Một người được gán T, không mở luồng mới, nhưng gửi một yêu cầu hợp lệ qua luồng cũ thì đóng góp cho ITT thế nào?

### Bài 2 — Đối soát bốn ô

Từ `C,D0:900/135`; `C,D1:100/30`; `T,D0:300/45`; `T,D1:700/175`, hãy tính tổng người, tổng chuyển đổi và bảng cộng theo assignment. Trong đề, ký hiệu `900/135` lần lượt là **900 người / 135 chuyển đổi**, không phải tỷ lệ.

### Bài 3 — Tính ITT

Tính `p_C`, `p_T`, hiệu số **điểm phần trăm**, mức tăng tương đối và giải thích vì sao không được bỏ 300 người T chưa dùng khỏi mẫu số.

### Bài 4 — As-treated

Gộp theo `D`, tính hai tỷ lệ conversion và chênh lệch. Tại sao chênh lệch đó không tự là tác động nhân quả của việc sử dụng luồng mới?

### Bài 5 — Naive per-protocol

Chỉ giữ `T,D=1` và `C,D=0`. Có bao nhiêu người được giữ, bao nhiêu người bị loại ở mỗi assignment và chênh lệch conversion là bao nhiêu? Vì sao không gọi ngay nó là per-protocol causal effect?

### Bài 6 — First stage

Tính take-up T, crossover C và first-stage difference. Nếu nhóm C có crossover, tại sao công thức `ITT/takeup_T` không tương đương IV Wald chuẩn?

### Bài 7 — Tỷ số Wald và giả định

Với ITT `0,055` và first stage `0,60`, tính tỷ số IV theo điểm phần trăm. Nêu ít nhất **ba giả định nhận dạng** cần cho diễn giải LATE và tập người mà LATE hướng tới.

### Bài 8 — Tầng compliance

Theo monotonicity và IV setup, ước lượng tỷ lệ never-takers, compliers, always-takers từ take-up C/T. Tại sao không thể chỉ nhìn `Z=T,D=1` để biết chắc từng người thuộc nhóm compliers?

### Bài 9 — Missing outcome

Trong **snapshot độc lập**, C có **165 chuyển đổi đã biết trên 990 outcome quan sát** và **10 outcome không biết**; T có **220 trên 980 outcome quan sát** và **20 outcome không biết**; mỗi assignment có 1.000 người. Tính chênh complete-case và **biên thấp nhất–cao nhất** cho hiệu số trên toàn bộ người được gán. Tại sao biên ấy không phải CI 95%?

### Bài 10 — Click là biến gì?

Một đồng nghiệp đề nghị chỉ giữ người `clicked_cta=1` và đưa `number_of_sessions_after_t0` vào hồi quy để “giữ người dùng giống nhau”. Nêu những nguy cơ của lọc và điều chỉnh biến hậu can thiệp.

### Bài 11 — Kết luận về ngưỡng kinh doanh

Yêu cầu triển khai là tăng ít nhất **+3 điểm phần trăm**. ITT point estimate **+5,50**, CI **+2,05 đến +8,95** điểm phần trăm. Có thể tuyên bố đã chứng minh vượt +3 theo cùng chuẩn bất định không? Cần xem guardrails và khả năng rollout thế nào?

### Bài 12 — So sánh phương pháp

Hoàn thành bảng ITT, as-treated và naive per-protocol với **mẫu số, tử số, chênh lệch và diễn giải**, rồi viết một câu nói vì sao không chọn phương án có uplift lớn nhất.

### Bài 13 — Báo cáo cho quản lý

Viết đoạn **4–6 câu** gồm cỡ mẫu, các tỷ lệ C/T theo assignment, ITT, CI/p-value minh họa, tỷ lệ take-up/crossover và giới hạn của phân tích usage. Không mô tả as-treated như kết quả randomized.

### Bài 14 — Thiết kế đo lường tiếp theo

Đội sản phẩm muốn hiểu **tại sao 30% người T không dùng luồng mới**. Hãy đề xuất một kế hoạch đo lường hoặc thử nghiệm bổ sung, gồm ít nhất một biến trước assignment, phân biệt exposure/usage và một nguy cơ interference/measurement.

<details>
<summary>Đáp án và hướng tự đối chiếu</summary>

**Bài 1:** Unit = một `user_id`, `t0` là lúc đủ điều kiện và được gán, `Z` là C/T; `D` là đã dùng luồng mới hay không sau đó, `Y` là có ≥1 liên hệ hợp lệ trong 7 ngày. Người `Z=T,D=0,Y=1` vẫn ở **mẫu số T** và đóng **một chuyển đổi** cho ITT.

**Bài 2:** Tổng **2.000 người**, **385 chuyển đổi**. C: 900+100=**1.000 người**, 135+30=**165 chuyển đổi**. T: 300+700=**1.000 người**, 45+175=**220 chuyển đổi**. Không chuyển đổi = 2.000−385 = **1.615**.

**Bài 3:** `p_C=165/1000=16,5\%`; `p_T=220/1000=22,0\%`; ITT **+5,50 điểm phần trăm**, tăng tương đối **≈33,33%**. 300 người T không dùng vẫn thuộc tập được gán; bỏ họ sẽ đổi estimand và chọn mẫu theo hành vi hậu can thiệp.

**Bài 4:** D=1 có **205/800=25,625%**, D=0 có **180/1.200=15%**; chênh **+10,625 điểm phần trăm**. Usage không randomize và có thể liên quan tới nhu cầu, thiết bị, động lực chưa đo; conditioning theo usage gây selection bias.

**Bài 5:** Giữ **700 người T dùng**, **900 người C không dùng**, tổng **1.600**; loại **300 T** và **100 C**. Chênh `175/700−135/900=25\%-15\%=+10` điểm phần trăm. Chỉ người tuân thủ được chọn theo hành vi sau assignment, nên không tự có quan hệ nhân quả.

**Bài 6:** Take-up T **70%**, crossover C **10%**, first stage **70%−10%=60 điểm phần trăm**. IV Wald dùng **chênh xác suất sử dụng do assignment**, không phải chỉ tỷ lệ T sử dụng. Công thức `ITT/70\%` bỏ qua crossover Control và không có diễn giải LATE chuẩn trong trường hợp này.

**Bài 7:** `0,055/0,60≈0,09167`, tức **+9,17 điểm phần trăm**. Cần randomization, first stage khác 0, exclusion restriction, monotonicity, consistency/no interference và đo đúng D/Y. LATE là hiệu ứng **trên compliers bị assignment làm đổi sử dụng**, không phải mọi người.

**Bài 8:** Nếu monotonicity đúng, always-takers ≈**10%**, compliers ≈**60%**, never-takers ≈**30%**; không có defiers. Trong `Z=T,D=1` lẫn cả **always-takers** và **compliers**; trạng thái dưới assignment đối nghịch là **potential compliance chưa quan sát**, không biết chính xác từng cá nhân.

**Bài 9:** Complete cases C `165/990≈16,67\%`, T `220/980≈22,45\%`; chênh **≈+5,78 điểm phần trăm**. Biên thấp `220/1000−175/1000=+4,50` điểm phần trăm; biên cao `240/1000−165/1000=+7,50`. Đây là **biên do outcome chưa biết** trong một snapshot, không phải CI do phân ngẫu nhiên.

**Bài 10:** `clicked_cta` và số phiên sau `t0` có thể do assignment và nhu cầu người dùng cùng ảnh hưởng, là mediator và/hoặc collider; lọc hoặc điều chỉnh có thể chặn một phần hiệu ứng hoặc mở đường thiên lệch. Với ITT, giữ người theo **assignment** và chỉ cân nhắc baseline đúng thời điểm nếu có kế hoạch.

**Bài 11:** **Chưa đủ** khẳng định hiệu ứng thật vượt **+3** ở cùng chuẩn 95%, vì CI còn bao gồm mức **+2,05** nhỏ hơn ngưỡng. Cần kiểm tra guardrails, chi phí, CTR/crossover, chất lượng liên hệ, tác động hệ thống và khả năng suy rộng của population/take-up.

**Bài 12:** ITT C **165/1000** vs T **220/1000** → **+5,5 đ.%**, tác động assignment trong thiết kế hợp lệ. As-treated D0 **180/1200** vs D1 **205/800** → **+10,625 đ.%**, liên hệ usage mô tả. Naive per-protocol C,D0 **135/900** vs T,D1 **175/700** → **+10,0 đ.%**, liên hệ trong tập tuân thủ. Không chọn uplift lớn nhất vì các mẫu/biến nhóm **không cùng estimand** và selection bias.

**Bài 13:** Ví dụ: “Trong A/B giả định có **2.000 người**, mỗi assignment có 1.000 người; chuyển đổi 7 ngày là **16,5% Control** và **22,0% Treatment**, tương ứng ITT **+5,50 điểm phần trăm**. Khoảng Wald gần đúng 95% **+2,05 đến +8,95 điểm phần trăm**, z-test hai phía p≈**0,0018**, dưới các giả định về assignment và đo lường. Có **70% Treatment** dùng luồng mới và **10% Control** crossover. So theo usage cho chênh mô tả **+10,625 điểm phần trăm**, nhưng người tự sử dụng không ngẫu nhiên nên chênh này không tự là tác động nhân quả của việc dùng. Quyết định rollout còn cần guardrails, chất lượng log và xem xét ngưỡng lợi ích thực dụng.”

**Bài 14:** Ví dụ: kiểm tra baseline **thiết bị, thị trường, hoạt động trước assignment**, instrument `assignment`, log **version thực hiển thị** và **hành vi thao tác** riêng; thống kê `Z×exposure×usage` và lý do không hiển thị như phiên bản app cũ. Có thể thử nghiệm ngẫu nhiên **một thông báo hướng dẫn** bổ sung để kiểm tra tác động lên adoption, nhưng phải phân biệt tác động trực tiếp của thông báo lên outcome; xem người chung thiết bị/hộ và tính đầy đủ log.

</details>

## 27. Checklist trước khi công bố kết quả ITT và usage

- [ ] Đã viết rõ **câu hỏi kinh doanh, estimand chính và chính sách assignment**.
- [ ] **Đơn vị randomization, đơn vị phân tích, `t0` và cửa sổ outcome** nhất quán.
- [ ] `assigned_group` được giữ nguyên, không bị thay bằng exposure/usage log.
- [ ] Tất cả người đủ điều kiện đã được gán đều nằm trong **cohort ITT**, trừ tiêu chí exclusion **trước assignment** được định nghĩa rõ.
- [ ] Phân biệt **`assigned`, `exposed`, `used`, `converted`** theo thời điểm.
- [ ] Không tự coi missing usage event là `D=0` khi log không đầy đủ.
- [ ] Không coi người chưa đủ 7 ngày hoặc mất outcome là `Y=0`.
- [ ] Mỗi người xuất hiện **một dòng**; contact/event được tổng hợp về cờ nhị phân theo đúng grain.
- [ ] Đã đối soát tổng **n và conversion** theo cả assignment và usage.
- [ ] Đã kiểm tra **SRM**, eligibility, phiên bản gán, duplicate user và crossover đa thiết bị.
- [ ] ITT được báo với **tỷ lệ C/T, hiệu số điểm phần trăm, CI, p-value/phương pháp** khi phù hợp.
- [ ] Tỷ lệ **take-up, noncompliance và crossover** được báo tách biệt.
- [ ] **As-treated** được gắn nhãn **mô tả theo usage**, không tự coi causal.
- [ ] **Naive per-protocol** nêu rõ số người bị loại theo nhóm và selection bias.
- [ ] Không chọn phân tích chính chỉ vì có uplift hoặc p-value đẹp hơn.
- [ ] Nếu trình bày IV/CACE, đã nêu **randomization, first stage, exclusion, monotonicity, consistency, interference và quần thể compliers**.
- [ ] Không dùng `ITT/takeup_T` trong thiết kế có crossover Control như thể là LATE.
- [ ] Đã kiểm tra exposure/usage đo sau assignment nhưng trước outcome có ý nghĩa, không gắn nhãn bị trễ sai.
- [ ] Đã tránh điều chỉnh hoặc lọc không có cơ sở theo **click/sessions sau assignment**.
- [ ] Nếu randomization theo cụm, dùng bất định **phù hợp đơn vị cụm**.
- [ ] Nếu cần kết luận về mức lợi ích **tối thiểu**, đã đối chiếu CI với ngưỡng kinh doanh, không chỉ `H_0:\Delta=0`.
- [ ] Có guardrails về **chất lượng liên hệ, spam, hiệu suất, chi phí và interference**, không chỉ conversion.
- [ ] Có `analysis_id`, `data_as_of`, `code_version`, định nghĩa cohort và mapping version để tái lập.
- [ ] Kết luận phân biệt **tác động assignment**, **mối liên hệ usage** và **tác động sử dụng chưa được nhận dạng**.

## 28. Ghi nhớ

**Intention-to-treat (ITT)** phân tích người dùng **theo nhóm được gán lúc ban đầu**, không đổi nhóm theo việc họ có dùng tính năng hay không. Trong một A/B được ngẫu nhiên hóa hợp lệ, ITT thường là câu trả lời đáng tin và hữu ích cho quyết định **mở/triển khai một chính sách**. **As-treated** nhóm người theo **sử dụng thật**; **naive per-protocol** chỉ giữ người tuân thủ. Cả hai cách sau dùng thông tin **hậu assignment**, nên dễ mắc **confounding và selection bias**, không tự là tác động nhân quả.

Trong dữ liệu học tập **2.000 người**, Control có **165/1.000 = 16,5%** chuyển đổi, Treatment có **220/1.000 = 22,0%**. ITT là **+5,50 điểm phần trăm** (CI Wald gần đúng 95% **+2,05 đến +8,95**); as-treated mô tả **+10,625 điểm phần trăm** và naive per-protocol **+10,0 điểm phần trăm**. Sự khác nhau **không có nghĩa ITT “đánh giá thấp sai”**: chúng trả lời **những câu hỏi khác**. Nếu dùng assignment làm instrument, tỷ số Wald minh họa `5,5/60≈9,17` điểm phần trăm chỉ có thể là **LATE trên compliers** khi các giả định IV mạnh được bảo vệ.

Khi làm **DATA_ANALYTICS**, hãy bắt đầu bằng **câu hỏi quyết định → treatment/control rõ → assignment, exposure, usage và outcome tách biệt → tính ITT trên đúng đơn vị → đánh giá uncertainty và guardrails → báo compliance/crossover → xem xét phân tích sử dụng với đúng nhãn và giả định → khuyến nghị có giới hạn**. Một kết quả A/B hữu ích không phải con số uplift lớn nhất, mà là **con số trả lời đúng câu hỏi với thiết kế và bằng chứng đủ đáng tin**.
