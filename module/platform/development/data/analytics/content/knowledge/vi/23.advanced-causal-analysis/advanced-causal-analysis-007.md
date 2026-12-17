# Kiểm tra giả dược bằng thời điểm giả và kết quả không chịu tác động

## 1. Placebo test giúp kiểm tra điều gì trong phân tích nhân quả?

Trong **DATA_ANALYTICS**, một đánh giá sản phẩm có thể cho thấy tỷ lệ booking confirmed tăng sau khi triển khai tính năng mới. Nhưng việc nhìn thấy chênh lệch trước–sau **không chứng minh** tính năng gây ra mức tăng đó: mùa vụ, thay đổi nguồn khách, hệ thống ghi nhận, chiến dịch quảng cáo hoặc xu hướng đã tồn tại trước triển khai đều có thể tạo tín hiệu tương tự.

**Placebo test (kiểm tra giả dược)** là một phép **kiểm định tính hợp lý của thiết kế**: cố ý yêu cầu phương pháp phân tích ước lượng một “tác động” ở nơi **theo kiến thức và thiết kế lẽ ra không có tác động thật**. Hai dạng quan trọng:

1. **Placebo bằng thời điểm giả (in-time placebo, fake intervention date):** giả sử can thiệp bắt đầu ở một ngày **trước ngày triển khai thật**, rồi áp dụng lại thiết kế trên dữ liệu **chỉ thuộc giai đoạn chưa can thiệp**. Nếu mô hình báo một “hiệu ứng” mạnh ở thời điểm giả, có thể có xu hướng lệch, mùa vụ hoặc cú sốc không được mô hình hóa.
2. **Placebo bằng kết quả không chịu tác động (negative-control outcome):** thay outcome chính bằng một outcome mà **can thiệp không thể gây thay đổi theo cơ chế đã định nghĩa**, nhưng vẫn có liên hệ hữu ích với quá trình chọn nhóm hoặc các nguồn sai lệch. Nếu kết quả giả này cũng “chịu tác động”, ta có lý do điều tra confounding, selection bias, thay đổi thành phần mẫu, tracking hoặc sự thiếu phù hợp của giả định.

Trong cả hai trường hợp, **placebo không phải một kỹ thuật để tự chứng minh nhân quả**. Kết quả placebo gần 0 chỉ cho thấy dữ liệu **chưa phát hiện một loại vi phạm cụ thể**, không bảo đảm thiết kế đã loại hết sai lệch. Kết quả khác 0 là **cờ cảnh báo**, nhưng cần phân biệt lỗi thiết kế, nhiễu lấy mẫu, thiếu power, can thiệp sớm, spillover và sai cơ chế lựa chọn placebo.

Bài này thuộc chương **Phân tích nhân quả nâng cao**. Mục tiêu là chuyển câu hỏi kinh doanh thành kế hoạch đánh giá đáng kiểm chứng, dùng Python hoặc R để đối soát dữ liệu và giả định, rồi báo khuyến nghị với mức độ chắc chắn tương xứng.

Sau bài học, người học có thể:

- Định nghĩa mốc triển khai thật, outcome chính, nhóm đối chứng và cửa sổ quan sát.
- Thiết kế placebo-date chỉ sử dụng dữ liệu **trước điều trị thật**, tránh nhiễm tác động.
- Xác định negative-control outcome có cơ sở về **không có đường nhân quả** từ treatment tới outcome.
- Tính tay difference-in-differences (DiD) thực và placebo trên cùng hợp đồng dữ liệu.
- Đọc kết quả placebo như **diagnostic**, không như một chứng nhận “parallel trends đúng”.
- Tạo biểu đồ, code Python/R và bảng báo cáo gồm ước lượng, SE/CI phù hợp, các giới hạn và bước kiểm tra tiếp.

## 2. Đặt hợp đồng nhân quả: treatment, mốc thời gian, outcome

Tình huống giả định: nền tảng đặt thuê thử **một khối gợi ý sản phẩm** ở một tập thị trường thí điểm (**Pilot**) từ **ngày 01/07/2026**, trong khi một tập thị trường tương tự (**Control**) chưa triển khai trong thời gian đánh giá. Đơn vị kết quả là người dùng đủ điều kiện ở **phiên đầu tiên** của từng cohort tháng.

| Thành phần | Quy ước học tập |
| --- | --- |
| **Can thiệp** | Hiển thị khối gợi ý theo cấu hình đã chốt ở Pilot từ **01/07/2026** |
| **Đối chứng** | Control không được triển khai và không bị ảnh hưởng gián tiếp theo giả định |
| **Thời gian trước can thiệp** | **Tháng 01–06/2026** |
| **Thời gian sau can thiệp** | **Tháng 07–09/2026** |
| **Outcome chính** | **Tỷ lệ người dùng có ≥1 booking confirmed trong 7 ngày** từ phiên đủ điều kiện |
| **Mẫu số** | Người dùng đủ điều kiện, phân nhóm theo thị trường và tháng bắt đầu phiên |
| **Cửa sổ trưởng thành** | Chỉ dùng cohort đã đủ **7 ngày theo dõi** và nguồn confirmed đã COMPLETE |
| **Outcome đối chứng âm** | Tỷ lệ người **đã hoàn tất xác thực hồ sơ ít nhất 7 ngày trước phiên đầu tiên**, đo từ snapshot trước phiên |
| **Dữ liệu mô phỏng** | Mỗi nhóm–tháng có 1.000 người, **hai tập thị trường**, 9 tháng; chỉ dùng để thực hành tính toán |
| **Estimand thực muốn học** | Tác động trung bình của chính sách lên outcome Pilot ở giai đoạn sau triển khai (dạng ATT trong thiết kế DiD) |

Trong ví dụ này, mỗi người chỉ thuộc **một cohort tháng** và có **một phiên đầu tiên** để tránh lặp người. Mọi số liệu là **giả định**, không đại diện hoạt động của một doanh nghiệp cụ thể. Hai tập thị trường là đơn vị triển khai: 1.000 người không thể mặc nhiên được coi là 1.000 đơn vị ngẫu nhiên hóa độc lập để tính độ bất định.

**Ràng buộc quan trọng với outcome âm:** trạng thái xác thực hồ sơ được **đóng băng trước phiên và trước lần đầu có khả năng tiếp xúc khối gợi ý**. Ta giả định tính năng chỉ hoạt động trong phiên đủ điều kiện, **không thể quay ngược thời gian** để thay đổi trạng thái đã có. Nếu người dùng từng tiếp xúc tính năng ở phiên trước, hoặc gợi ý có thể tác động đến quyết định xác thực hồ sơ ở những lần sau, outcome này **không còn là đối chứng âm đáng tin**; phải điều chỉnh định nghĩa/quần thể thay vì cứ gọi nó là placebo.

## 3. Placebo không giống “chạy thêm một kiểm định xem p nhỏ không”

Ba câu hỏi phải được phân biệt:

| Kiểm tra | Dữ liệu cần | Điều được đặt về mặt nhân quả | Kết quả mong đợi trong thiết kế phù hợp |
| --- | --- | --- | --- |
| **Phân tích chính** | Trước và sau 01/07, Pilot & Control, outcome confirmed | Tính năng có thể ảnh hưởng confirmed trong giai đoạn sau | Có thể khác 0 hoặc bằng 0 |
| **Thời điểm giả** | **Chỉ trước 01/07**, đổi “ngày can thiệp” thành 01/04 chẳng hạn | Không có treatment ở cả hai cửa sổ so sánh | Hiệu ứng giả kỳ vọng gần **0** |
| **Kết quả âm** | Trước/sau và cùng nhóm, nhưng thay outcome bằng biến được chứng minh không bị treatment tác động | Đường nhân quả từ treatment đến negative-control outcome bằng 0 theo định nghĩa | Hiệu ứng placebo kỳ vọng gần **0** |

**Placebo-date** thử tính ổn định theo thời gian và các tiền xu hướng có liên quan. **Negative-control outcome** thử một nhóm cơ chế sai lệch mà outcome âm cùng chia sẻ, như thay đổi cấu trúc người dùng được chọn vào mẫu. Hai kiểm tra **bổ sung**, không thay thế nhau.

Một kết quả placebo gần 0 chỉ là **bằng chứng chẩn đoán giới hạn**: vẫn có thể có một cú sốc đúng ngày 01/07 chỉ tác động tới Pilot và outcome chính, hoặc một confounder không ảnh hưởng tới outcome âm.

## 4. Vì sao difference-in-differences cần một phản thực?

Gọi \(G=1\) là Pilot, \(G=0\) là Control. \(Post=1\) cho giai đoạn sau mốc triển khai thật. Với \(Y\) là tỷ lệ confirmed, ước lượng DiD hai giai đoạn:

\[
\widehat\delta_{\mathrm{DiD}}=
\big(\bar Y_{G=1,Post=1}-\bar Y_{G=1,Post=0}\big)
-\big(\bar Y_{G=0,Post=1}-\bar Y_{G=0,Post=0}\big).
\]

DiD so **mức thay đổi Pilot** với **mức thay đổi Control** nhằm loại đi những biến động chung của hai nhóm. Muốn gọi chênh lệch này là tác động nhân quả, thường cần giả định **parallel trends** cho kết quả **khi không có can thiệp**, chứ không phải chỉ thấy đường tỷ lệ trước can thiệp “trông song song”.

Một cách viết ở mức quần thể:

\[
E[Y^0_{\mathrm{post}}-Y^0_{\mathrm{pre}}\mid G=1]
=E[Y^0_{\mathrm{post}}-Y^0_{\mathrm{pre}}\mid G=0],
\]

trong đó \(Y^0\) là kết quả tiềm năng **nếu không triển khai tính năng**. Vế trái ở giai đoạn post của Pilot là một phần **phản thực không thể quan sát trực tiếp**, vì Pilot đã được can thiệp. Không thể kiểm tra trực tiếp toàn bộ giả định này chỉ bằng dữ liệu thật.

Trong bối cảnh lý tưởng, với treatment bắt đầu một thời điểm và không có tác động trước thời điểm đó, DiD còn cần các điều kiện như:

- **Không anticipation:** người dùng hoặc hệ thống không thay đổi hành vi trước 01/07 do biết trước rollout.
- **Không spillover:** Control không bị tính năng Pilot, chia sẻ tồn kho, chiến dịch hoặc routing ảnh hưởng.
- **Nhất quán trong đo lường:** cùng định nghĩa eligibility, confirmed, cửa sổ bảy ngày và nguồn dữ liệu qua nhóm/thời gian.
- **Không thay đổi thành phần mẫu gây sai lệch:** chính sách không vô tình thay đổi ai đi vào denominator theo cách làm hai nhóm không so sánh được.
- **Nhận diện đúng đơn vị triển khai và phụ thuộc:** thị trường/cohort có thể tương quan theo thời gian.

Placebo là công cụ để thách thức những điều kiện ấy; nó không làm chúng tự động đúng.

## 5. Bộ dữ liệu giả định: 9 tháng, 2 nhóm, hai outcome

Mỗi ô nhóm–tháng gồm **1.000 người dùng đủ điều kiện**. Mọi tỷ lệ bên dưới đều là tỷ lệ trên **chính 1.000 người** của ô đó, không phải tỷ lệ trên số event.

| Tháng 2026 | Pilot: confirmed 7 ngày | Control: confirmed 7 ngày | Chênh Pilot−Control | Pilot: xác thực trước phiên | Control: xác thực trước phiên |
| --- | ---: | ---: | ---: | ---: | ---: |
| **01** | 20% | 18% | **+2 đpt** | 40% | 35% |
| **02** | 22% | 20% | **+2 đpt** | 42% | 37% |
| **03** | 21% | 19% | **+2 đpt** | 41% | 36% |
| **04** | 23% | 21% | **+2 đpt** | 43% | 38% |
| **05** | 22% | 20% | **+2 đpt** | 42% | 37% |
| **06** | 24% | 22% | **+2 đpt** | 44% | 39% |
| **07 – bắt đầu rollout thật** | **30%** | **23%** | **+7 đpt** | 44% | 39% |
| **08** | 31% | 24% | **+7 đpt** | 45% | 40% |
| **09** | 32% | 25% | **+7 đpt** | 46% | 41% |

Trong dữ liệu học tập:

- Có **18 ô nhóm–tháng**, mỗi ô **n = 1.000**, tổng cộng 18.000 lượt quan sát cấp người giả định và **18.000 người phân biệt** theo quy ước cohort không lặp.
- Giai đoạn pre gồm **6 tháng**, post gồm **3 tháng**, mỗi tháng có cả Pilot/Control.
- Chênh lệch confirmed Pilot−Control luôn **+2 đpt** ở pre và **+7 đpt** ở post.
- Chênh lệch của outcome xác thực trước phiên Pilot−Control luôn **+5 đpt** ở cả pre lẫn post.
- Trong từng ô không có thiếu outcome, không có người chưa đủ 7 ngày và không có người bị đếm trùng — đây là **giả định dạy học**, không phải điều mặc định của dữ liệu sản xuất.

Số đếm có thể suy ra, chẳng hạn tháng 07 Pilot có **300/1.000** confirmed, Control có **230/1.000**; Pilot có **440/1.000** xác thực trước phiên, Control có **390/1.000**. Chuyển đổi thành **số nguyên** là đơn giản vì mỗi ô có 1.000 người; trong dữ liệu thật, đừng khôi phục số đếm bằng làm tròn tỷ lệ hiển thị trên dashboard nếu có nguồn gốc tử/mẫu số.

**Không giả định hai nhóm được randomize.** Đây là ví dụ DiD của hai tập thị trường; “tác động” tính ra dưới đây chỉ có thể được diễn giải nhân quả nếu các giả định nhận diện phù hợp, điều mà dữ liệu mô phỏng này không tự chứng minh.

## 6. Tính DiD tại ngày triển khai thật

Chia dữ liệu thành pre = tháng 01–06 và post = tháng 07–09.

| Nhóm | Mean pre confirmed | Mean post confirmed | Thay đổi post−pre |
| --- | ---: | ---: | ---: |
| **Pilot** | \((20+22+21+23+22+24)/6=\mathbf{22\%}\) | \((30+31+32)/3=\mathbf{31\%}\) | **+9 đpt** |
| **Control** | \((18+20+19+21+20+22)/6=\mathbf{20\%}\) | \((23+24+25)/3=\mathbf{24\%}\) | **+4 đpt** |

Chênh lệch của các thay đổi:

\[
\begin{aligned}
\widehat\delta_{\mathrm{thật}}
&=(31\%-22\%)-(24\%-20\%)\\
&=9\ \mathrm{đpt}-4\ \mathrm{đpt}\\
&=\boxed{+5\ \text{điểm phần trăm}}.
\end{aligned}
\]

Một cách nhìn khác:

\[
\big[\bar Y_{\mathrm{Pilot}}-\bar Y_{\mathrm{Control}}\big]_{\mathrm{post}}
-\big[\bar Y_{\mathrm{Pilot}}-\bar Y_{\mathrm{Control}}\big]_{\mathrm{pre}}
=7\ \mathrm{đpt}-2\ \mathrm{đpt}
=\mathbf{+5\ đpt}.
\]

Đây là **ước lượng DiD mô tả trong dữ liệu giả định**. Để chuyển thành tác động nhân quả, cần cơ sở cho parallel trends của kết quả không can thiệp, không anticipation, không spillover, cấu trúc cohort ổn định và suy luận đúng đơn vị triển khai.

Vì trong mỗi ô có cùng n=1.000, lấy trung bình tỷ lệ theo tháng **tình cờ tương đương** lấy tổng success chia tổng người của giai đoạn. Nếu n từng tháng khác nhau, phải định nghĩa estimand và dùng cách gộp đúng: trung bình tháng không trọng số, trung bình theo người có trọng số n hoặc một mô hình panel phù hợp có thể cho những câu trả lời khác.

## 7. Placebo bằng thời điểm giả: đặt rollout giả ở 01/04/2026

**Không được dùng dữ liệu tháng 07–09** trong kiểm tra này, vì từ tháng 07 Pilot đã có thể chịu tác động thật. Ta giả sử, chỉ để kiểm tra, tính năng “được bật” từ **01/04/2026**, nhưng thực tế tháng 04–06 vẫn **chưa ai được triển khai tính năng**.

Chia **chỉ sáu tháng pre thật**:

- **Pre của placebo:** tháng **01–03/2026**.
- **Post giả của placebo:** tháng **04–06/2026**.

| Nhóm | Mean tháng 01–03 | Mean tháng 04–06 | Thay đổi |
| --- | ---: | ---: | ---: |
| **Pilot** | \((20+22+21)/3=\mathbf{21\%}\) | \((23+22+24)/3=\mathbf{23\%}\) | **+2 đpt** |
| **Control** | \((18+20+19)/3=\mathbf{19\%}\) | \((21+20+22)/3=\mathbf{21\%}\) | **+2 đpt** |

Hiệu ứng DiD **tại ngày giả**:

\[
\begin{aligned}
\widehat\delta_{\mathrm{fake\ date}}
&=(23\%-21\%)-(21\%-19\%)\\
&=+2\ \mathrm{đpt}-(+2\ \mathrm{đpt})\\
&=\boxed{0\ \text{điểm phần trăm}}.
\end{aligned}
\]

Tức phương pháp **không tìm thấy chênh lệch thay đổi** trong ví dụ đơn giản tại một ngày giả mà ta đã biết không có treatment.

**Diễn giải vừa đủ:** placebo bằng 0 phù hợp với chênh lệch trước triển khai ổn định trong bộ số liệu này; nó **không chứng minh** diễn biến sau 01/07 sẽ có parallel trends nếu không có treatment. Cú sốc riêng ở Pilot đúng ngày 01/07 vẫn có thể tạo DiD = +5 đpt dù tính năng không có tác động.

## 8. Chọn ngày giả cần quy tắc thời gian chặt chẽ

Một place­bo-date hợp lệ thường cần:

1. **Ngày giả hoàn toàn trước ngày bắt đầu treatment thật**, bao gồm rollout mềm, thử nghiệm nội bộ, thông báo trước hoặc thay đổi routing có thể gây anticipation.
2. Cả **pre giả** và **post giả** phải đủ số kỳ và **đều thuộc dữ liệu chưa chịu treatment**.
3. Giữ **cùng định nghĩa outcome, eligibility, vùng thị trường, cách xử lý thiếu và model specification**, trừ thay đổi thời điểm được công bố trước.
4. Chọn **cửa sổ so sánh có lý do**; không tìm hàng chục mốc rồi chỉ báo mốc cho p-value mong muốn.
5. Với seasonality mạnh, cần cửa sổ và mô hình kiểm soát thích hợp; một so sánh ngắn có thể lẫn tính mùa vụ.
6. Không chọn mốc quá sát thời điểm thật để “post giả” vô tình chứa **ngày đã triển khai**.
7. Nếu rollout thực tế theo **từng thị trường**, fake date phải đặt theo **lịch tiếp xúc thực** của các đơn vị liên quan, không chỉ một ngày thông báo trung tâm.

### Ví dụ các cửa sổ rolling chỉ dùng pre thật

| Ngày giả | Hai tháng trước giả | Hai tháng sau giả | Hợp lệ trong ví dụ? |
| --- | --- | --- | --- |
| **01/03/2026** | 01–02 | 03–04 | **Có**: tất cả trước 01/07 |
| **01/04/2026** | 02–03 | 04–05 | **Có** |
| **01/05/2026** | 03–04 | 05–06 | **Có** |
| **01/06/2026** | 04–05 | **06–07** | **Không**: tháng 07 là post thật |

Trong bộ số liệu có chênh Pilot−Control = +2 đpt **mọi tháng pre thật**, cả ba placebo hợp lệ theo cửa sổ 2+2 đều cho **0 đpt**. Không được xem các placebo này là **ba phép thử độc lập**: cửa sổ của chúng chồng lấn nhiều tháng.

Một kiểm tra theo nhiều mốc nên trình bày **toàn bộ mốc đã xác định trước**, số kỳ và ước lượng/độ bất định, không “lọc chỉ placebo đạt”.

## 9. Placebo-date dương có thể phơi bày một xu hướng giả

Xét một **kịch bản giả định độc lập** với bảng chính: giữ nguyên Control trong tháng 01–06, nhưng tăng tỷ lệ Pilot **thêm 3 điểm phần trăm ở cả tháng 04, 05, 06** (thành **26%, 25%, 27%** thay cho 23%, 22%, 24%). Không có treatment thật trước 01/07 trong kịch bản này.

- Pilot tháng 01–03 vẫn có mean **21%**.
- Pilot tháng 04–06 mới có mean **26%**.
- Control tháng 01–03 = **19%**, tháng 04–06 = **21%**.

Vậy placebo ngày 01/04:

\[
\widehat\delta_{\mathrm{fake,\ kịch\ bản\ lệch}}
=(26\%-21\%)-(21\%-19\%)
=5-2=\boxed{+3\ \mathrm{đpt}}.
\]

Vì tháng 04–06 **không có treatment**, con số +3 đpt **không thể quy cho khối gợi ý** dưới mô tả giả định. Nó có thể báo xu hướng riêng, sự kiện thị trường, thay đổi tracking hoặc thay đổi thành phần người dùng Pilot.

**Không nhập kịch bản thay thế này vào kết quả +5 đpt của bảng chính.** Nếu dữ liệu đầu vào thay đổi, ước lượng chính và các kiểm tra cũng phải tính lại trên bộ dữ liệu mới; các con số thuộc **hai kịch bản độc lập về giả định**.

Placebo khác 0 có thể do may rủi khi mẫu hữu hạn. Bởi vậy trên dữ liệu thật cần **ước lượng, SE/CI thích hợp, mức ý nghĩa thực tế và kiểm tra độ nhạy**, thay vì coi bất kỳ khác 0 nào là bằng chứng chắc chắn thiết kế sai.

## 10. Negative-control outcome: chọn biến không thể bị tính năng gây thay đổi

Một **negative-control outcome** là kết quả \(N\) được cho là **không chịu tác động nhân quả** từ treatment được nghiên cứu, nhưng được lựa chọn để giúp phát hiện một số nguồn bias liên quan.

Trong ví dụ, \(N=1\) nếu người dùng **đã xác thực hồ sơ ít nhất bảy ngày trước phiên đầu tiên** (được ghi nhận trong snapshot trước phiên và trước cơ hội tiếp xúc treatment). Nếu khối gợi ý chỉ có thể xuất hiện khi phiên bắt đầu và người chưa từng tiếp xúc nó trước đó:

\[
N_i(1)=N_i(0)
\]

theo định nghĩa thời gian — hiển thị gợi ý **không thể thay đổi quá khứ**.

Tuy nhiên, **không phải mọi biến được đo trước outcome chính đều là negative control tốt**:

- Biến cần thực sự **không nằm trên đường tác động của treatment**, kể cả qua hiệu ứng tích lũy các phiên trước.
- Đo lường phải ổn định giữa Pilot/Control và trước/sau rollout.
- Nên có lý do biến đó **chia sẻ ít nhất một nguồn bias** với outcome chính. Nếu biến hoàn toàn không liên quan đến chọn mẫu, confounding và tracking, placebo âm gần 0 có thể mang rất ít thông tin chẩn đoán.
- Nếu treatment thay đổi **ai được vào cohort**, ngay cả đặc điểm cố định trước phiên cũng có thể thay đổi trong **phân bố của tập quan sát**. Placebo khác 0 lúc này là dấu hiệu composition/selection, không phải treatment “đi ngược thời gian”.
- Không dùng outcome dự kiến là **guardrail** nhưng thực chất có thể bị treatment tác động, chẳng hạn số lượt xem sản phẩm, thời gian phiên, yêu cầu hỗ trợ sau phiên hoặc tỷ lệ hủy booking. Chúng là **outcome khác của can thiệp**, không phải negative control.

Một negative control tốt cần **lập luận cơ chế và thời điểm**, không chỉ đặt tên nghe có vẻ “không liên quan”.

## 11. Tính placebo bằng outcome không chịu tác động

Với outcome “đã xác thực hồ sơ từ trước phiên”, từ bảng 9 tháng:

| Nhóm | Mean pre (01–06) | Mean post (07–09) | Thay đổi |
| --- | ---: | ---: | ---: |
| **Pilot** | \((40+42+41+43+42+44)/6=\mathbf{42\%}\) | \((44+45+46)/3=\mathbf{45\%}\) | **+3 đpt** |
| **Control** | \((35+37+36+38+37+39)/6=\mathbf{37\%}\) | \((39+40+41)/3=\mathbf{40\%}\) | **+3 đpt** |

Hiệu ứng placebo trên negative-control outcome:

\[
\begin{aligned}
\widehat\delta_{\mathrm{neg\ outcome}}
&=(45\%-42\%)-(40\%-37\%)\\
&=3\ \mathrm{đpt}-3\ \mathrm{đpt}\\
&=\boxed{0\ \text{điểm phần trăm}}.
\end{aligned}
\]

Điều cần lưu ý:

- Outcome âm **có biến động thời gian** trong cả hai nhóm: Pilot từ 42% lên 45%, Control từ 37% lên 40%. Placebo test **không đòi raw outcome bất biến**, mà xét **chênh lệch trong thay đổi giữa các nhóm** dưới thiết kế.
- Trước và sau đều có khoảng cách mức cơ sở Pilot−Control = **5 đpt**; chênh lệch mức không phải điều ta gọi là “tác động” của tính năng.
- Placebo bằng 0 phù hợp với việc **không có thay đổi chênh lệch** ở biến này, nhưng chưa cho phép suy rằng các nguồn bias gây ảnh hưởng tới confirmed cũng đã bị triệt tiêu.

### Nếu outcome âm lại cho +2 đpt thì sao?

Trong một **kịch bản thay thế**, giữ Control và giai đoạn pre như bảng chính, nhưng tăng số người có trạng thái xác thực trước phiên tại Pilot tháng 07–09 thêm **20/1.000 người mỗi tháng**, tức tăng tỷ lệ **2 đpt**. Khi đó post Pilot mean = **47%**, post Control = 40%; pre Pilot = 42%, pre Control = 37%:

\[
\widehat\delta_{\mathrm{negative,\ thay\ thế}}
=(47-42)-(40-37)
=\boxed{+2\ \mathrm{đpt}}.
\]

Vì tính năng không thể thay đổi trạng thái **đã xảy ra trước phiên lần đầu**, placebo +2 đpt gợi ý điều tra **cơ cấu cohort, chiến dịch thu hút người dùng, quy tắc eligibility, tracking hoặc một chính sách khác**, chứ không thể kết luận tính năng làm người dùng đã xác thực trong quá khứ.

Đây là **một kịch bản thay thế**, không được cộng với bảng kết quả chính hay kịch bản fake-date +3 đpt ở mục 9.

## 12. Hai placebo trả lời hai câu hỏi khác nhau

| Khía cạnh | Fake intervention date | Negative-control outcome |
| --- | --- | --- |
| **Thay đổi cái gì?** | Dời ngày điều trị giả, **giữ outcome chính** | Giữ ngày can thiệp thật, **thay outcome** |
| **Dữ liệu để kiểm tra** | Chỉ dữ liệu **chưa treatment** trước ngày thật | Có thể dùng cả pre/post nếu outcome thật sự bất khả tác động |
| **Tìm dấu hiệu** | Xu hướng khác trước rollout, anticipation, shock trước triển khai | Selection/composition, measurement shift, confounding có chia sẻ |
| **Placebo bằng 0** | Chưa phát hiện thay đổi chênh trước rollout tại các mốc thử | Chưa phát hiện thay đổi chênh ở outcome âm |
| **Placebo khác 0** | Cần kiểm tra giả ngày, mô hình, dữ liệu và xu hướng pre | Cần xác minh outcome thực sự âm, chọn mẫu và pipeline |
| **Không chứng minh được** | Parallel trends phản thực trong toàn bộ post | Outcome chính không còn unmeasured confounding |

**Cùng chạy hai placebo vẫn không tự tạo một nhận diện nhân quả đáng tin** nếu một cú sốc chỉ ảnh hưởng Pilot và confirmed đúng ngày triển khai. Vì vậy, còn cần lập luận về quy trình chọn thị trường, thay đổi đồng thời, kiểm định tiền xu hướng, độ ổn định cơ cấu, spillover, mô hình phù hợp và độ bất định.

## 13. Đọc placebo đúng: phân biệt “không bác bỏ” với “gần bằng 0”

Trong các nghiên cứu thật, ước lượng placebo thường có **sai số chuẩn và khoảng tin cậy**, không phải bằng đúng 0 như ví dụ dựng số.

Giả sử hai tình huống minh họa **không thuộc bảng dữ liệu chính**:

| Ước lượng placebo | Khoảng tin cậy giả định 95% | Đọc thế nào |
| --- | --- | --- |
| **+0,5 đpt** | **[−0,2; +1,2] đpt** | Gần 0 nhưng vẫn có sai lệch dương tới 1,2 đpt theo khoảng |
| **+0,5 đpt** | **[−8; +9] đpt** | Không đủ độ chính xác để loại trừ một vi phạm kinh doanh lớn |

Cả hai khoảng chứa 0, nhưng **không mang cùng mức bảo đảm** về độ nhỏ của sai lệch. Với câu hỏi cần chứng minh “placebo nằm trong ±2 đpt”, một kiểm định không bác bỏ H0=0 **không đủ**. Có thể xem **equivalence test** theo một ngưỡng đã định nghĩa trước, nếu mô hình và thiết kế suy luận thích hợp.

Ngưỡng placebo “đủ nhỏ” cần xuất phát từ quyết định, chẳng hạn nếu tác động chính kỳ vọng chỉ +1 đpt thì sai lệch placebo +0,8 đpt không hề nhỏ. Nếu tác động chính +15 đpt, cùng giá trị placebo có thể mang ý nghĩa khác. Tuy vậy, **không được đơn giản lấy tác động chính trừ placebo như một hiệu chỉnh bias chính xác**, trừ khi có mô hình nhận diện quan hệ giữa bias của hai outcome hoặc hai thời điểm.

## 14. Event study và placebo leads

Trong DiD có nhiều giai đoạn, có thể dùng **event-study specification** để báo hệ số theo **thời gian tương đối** với ngày triển khai:

\[
Y_{it}
=\alpha_i+\lambda_t
+\sum_{k\ne-1}\beta_k\,
\mathbf 1\{G_i=1,\ t-T_i=k\}
+\varepsilon_{it}.
\]

Ở thiết kế đơn giản với một cohort triển khai, \(\beta_k\) với \(k<0\) là các **lead coefficients** trước can thiệp, được đọc như chênh lệch so với kỳ tham chiếu (thường \(k=-1\)) sau khi điều chỉnh fixed effects theo mô hình.

Nếu mô hình phù hợp, không có anticipation và tiền xu hướng phản thực song song, ta mong các hệ số lead **không có mẫu hình lệch có hệ thống khỏi 0**. Nhưng:

- **Lead gần 0** không chứng minh parallel trends sau can thiệp.
- **Lead không có ý nghĩa thống kê** có thể do thiếu power hoặc SE lớn.
- **Kiểm định chung** các lead có thể hữu ích, nhưng còn phụ thuộc cấu trúc phụ thuộc và số cụm.
- **Lead khác 0** có thể do pretrend, anticipation, seasonality, thay đổi thành phần, hoặc mô hình event-study không phù hợp.
- Với **staggered adoption**, hồi quy two-way fixed effects (TWFE) kiểu truyền thống có thể tạo các so sánh không phù hợp giữa cohort đã và chưa treatment, và hệ số lead bị ảnh hưởng bởi **treatment-effect heterogeneity**. Khi đó cân nhắc estimator DiD theo **cohort–time** hoặc event study phù hợp với staggered timing.

Đừng dùng hệ số lead “đẹp” để tuyên bố giả định đã được kiểm chứng đầy đủ. Nó chỉ là một **kiểm tra chẩn đoán trên dữ liệu trước can thiệp** và đặc tả đã chọn.

## 15. Placebo cho synthetic control, interrupted time series và các thiết kế khác

Placebo không thuộc riêng DiD; ý tưởng chung là **đưa phương pháp vào trạng thái lẽ ra không có tác động**.

### Synthetic control

Khi một thị trường được triển khai và các thị trường khác tạo **synthetic control**, có thể:

- **In-time placebo:** dời mốc rollout giả vào giai đoạn pre, ước lượng lại synthetic control chỉ dùng thông tin sẵn trước mốc giả, rồi xem khoảng cách Pilot–synthetic có bật lên trước treatment thật không.
- **In-space placebo:** gán “treatment giả” cho một thị trường đối chứng **chưa triển khai**, tái ước lượng synthetic control và xem gap của các đơn vị giả.
- So **post/pre RMSPE ratio** hoặc phân phối statistic thích hợp, vì đơn vị có **pre-fit rất kém** không nên được so thô với đơn vị pre-fit rất tốt.
- Không gọi tỷ lệ số đơn vị placebo vượt statistic của đơn vị thật là một p-value ngẫu nhiên hóa chính xác nếu **cơ chế gán điều trị không cho phép hoán đổi đơn vị**. Cần nêu điều kiện suy luận và tính so sánh được.

### Interrupted time series (ITS)

Trong ITS không có control group, có thể dời breakpoint giả trong pre hoặc kiểm tra outcome âm. Tuy nhiên, **mùa vụ, tự tương quan, thay đổi xu hướng dài hạn và can thiệp đồng thời** có thể làm mô hình báo break giả. Placebo bằng 0 không thay thế nhóm đối chứng hoặc lập luận loại trừ các cú sốc chung.

### Regression discontinuity (RD)

Trong RD, một dạng placebo là đặt **ngưỡng giả** ở những điểm **không có quy tắc can thiệp thay đổi**, rồi kiểm tra có jump bất thường hay không; cũng có thể kiểm tra covariate xác định **trước điều trị**. Phải bảo đảm ngưỡng giả không nằm trên ngưỡng can thiệp thật và cân nhắc bandwidth, khả năng thao túng running variable.

### Instrumental variables (IV)

Trong IV, negative-control outcome/exposure có thể giúp kiểm tra một số đường gây nhiễu hoặc vi phạm exclusion restriction, nhưng **không chứng minh exclusion restriction đúng**. Những kiểm tra phải được gắn với DAG và thiết kế IV cụ thể.

**Nguyên tắc chung:** placebo nên được thiết kế theo **cơ chế nhận diện của phương pháp** đang dùng, không sao chép nguyên một phép kiểm tra giữa các phương pháp.

## 16. Thực hành Python: xây dữ liệu 9 tháng đúng grain

Đoạn code dưới đây **tự chứa toàn bộ dữ liệu giả định** của mục 5. Người học có thể chạy với pandas/NumPy; **mã không được thực thi trong bước biên soạn bài này**.

~~~python
import numpy as np
import pandas as pd

months = pd.date_range("2026-01-01", periods=9, freq="MS")
real_start = pd.Timestamp("2026-07-01")

# Tỷ lệ theo phần trăm của từng tập thị trường.
conversion_pct = {
    "Pilot": [20, 22, 21, 23, 22, 24, 30, 31, 32],
    "Control": [18, 20, 19, 21, 20, 22, 23, 24, 25],
}
negative_pct = {
    "Pilot": [40, 42, 41, 43, 42, 44, 44, 45, 46],
    "Control": [35, 37, 36, 38, 37, 39, 39, 40, 41],
}

rows = []
for group in ["Pilot", "Control"]:
    for i, month in enumerate(months):
        rows.append({
            "month": month,
            "group": group,
            "n_users": 1000,
            "confirmed_7d": 10 * conversion_pct[group][i],
            "verified_before_session": 10 * negative_pct[group][i],
        })

df = pd.DataFrame(rows).sort_values(
    ["month", "group"]
).reset_index(drop=True)
df["conversion_rate"] = df["confirmed_7d"] / df["n_users"]
df["negative_rate"] = (
    df["verified_before_session"] / df["n_users"]
)
df["post_real"] = df["month"] >= real_start

# Gate: 18 ô nhóm-tháng, hai nhóm đủ chín tháng.
assert len(df) == 18
assert not df.duplicated(["month", "group"]).any()
assert df.groupby("group")["month"].nunique().to_dict() == {
    "Control": 9, "Pilot": 9
}
assert df["n_users"].eq(1000).all()
assert df["confirmed_7d"].between(0, df["n_users"]).all()
assert df["verified_before_session"].between(
    0, df["n_users"]
).all()
assert df.loc[df["post_real"]].groupby("group").size().eq(3).all()
assert df.loc[~df["post_real"]].groupby("group").size().eq(6).all()

print(df)
~~~

**Tại sao dùng số đếm thay vì chỉ có tỷ lệ?** Khi n từng tháng khác nhau, dữ liệu tử/mẫu số cho phép tính tỷ lệ gộp có trọng số theo người một cách chính xác. Trong thực tế cần trích xuất **distinct eligible user_id**, đối soát confirmed theo cửa sổ 7 ngày và snapshot verified trước exposure. Không suy số đếm bằng cách nhân tổng event với một phần trăm đã làm tròn.

## 17. Python: một hàm DiD cho outcome chính và outcome âm

Code tiếp nối **df** ở mục 16. Hàm dưới đây nhận **tử số outcome** và **mẫu số n_users**, chia theo mốc thời gian đã truyền. Nó tính chênh lệch tỷ lệ theo người trong mỗi nhóm–giai đoạn, vốn phù hợp với dữ liệu demo có n=1.000 mỗi tháng.

~~~python
import numpy as np
import pandas as pd

def did_from_counts(frame, outcome_count, cutoff):
    if outcome_count not in (
        "confirmed_7d", "verified_before_session"
    ):
        raise ValueError("Outcome không nằm trong hợp đồng ví dụ.")
    if frame.empty:
        raise ValueError("Cần có dữ liệu.")

    data = frame.copy()
    data["phase"] = np.where(
        data["month"] < cutoff, "pre", "post"
    )
    agg = (
        data.groupby(["group", "phase"])
        .agg(
            events=(outcome_count, "sum"),
            n=("n_users", "sum"),
        )
    )
    if set(agg.index) != {
        ("Pilot", "pre"), ("Pilot", "post"),
        ("Control", "pre"), ("Control", "post")
    }:
        raise ValueError("Mỗi group cần đủ pre và post.")
    rate = agg["events"] / agg["n"]
    p_pre = rate.loc[("Pilot", "pre")]
    p_post = rate.loc[("Pilot", "post")]
    c_pre = rate.loc[("Control", "pre")]
    c_post = rate.loc[("Control", "post")]
    return {
        "pilot_pre": p_pre,
        "pilot_post": p_post,
        "control_pre": c_pre,
        "control_post": c_post,
        "did": (p_post - p_pre) - (c_post - c_pre),
    }

# Kết quả chính, dùng 6 tháng pre + 3 tháng post.
main = did_from_counts(
    df, "confirmed_7d", real_start
)
assert np.isclose(main["pilot_pre"], 0.22)
assert np.isclose(main["pilot_post"], 0.31)
assert np.isclose(main["control_pre"], 0.20)
assert np.isclose(main["control_post"], 0.24)
assert np.isclose(main["did"], 0.05)  # +5 đpt.

# Negative-control outcome, giữ nguyên ngày thật.
negative = did_from_counts(
    df, "verified_before_session", real_start
)
assert np.isclose(negative["pilot_pre"], 0.42)
assert np.isclose(negative["pilot_post"], 0.45)
assert np.isclose(negative["control_pre"], 0.37)
assert np.isclose(negative["control_post"], 0.40)
assert np.isclose(negative["did"], 0.0)

print("Main DiD:", main)
print("Negative-control outcome DiD:", negative)
~~~

**Hàm này chỉ tính point estimate**, không báo causal identification, p-value, standard error hay confidence interval. Trong dữ liệu thật, cần chọn estimand và cách gộp theo thiết kế, đồng thời xử lý sự phụ thuộc trong thị trường theo thời gian; dùng số người làm cỡ mẫu suy luận độc lập có thể tạo **precision giả**.

## 18. Python: fake date chỉ sử dụng dữ liệu pre thật

Đây là phần dễ mắc lỗi nhất. Để kiểm tra mốc giả **01/04/2026**, hãy **lọc trước** dữ liệu để chỉ giữ tháng **trước 01/07**, rồi mới tách tháng 01–03/04–06 theo ngày giả. Không để mốc giả làm “post” bao gồm các tháng đã có treatment.

~~~python
pre_real = df.loc[df["month"] < real_start].copy()
fake_start = pd.Timestamp("2026-04-01")

assert len(pre_real) == 12  # 6 tháng x 2 nhóm.
assert pre_real["month"].max() == pd.Timestamp("2026-06-01")
assert not pre_real["post_real"].any()

fake = did_from_counts(
    pre_real, "confirmed_7d", fake_start
)
assert np.isclose(fake["pilot_pre"], 0.21)
assert np.isclose(fake["pilot_post"], 0.23)
assert np.isclose(fake["control_pre"], 0.19)
assert np.isclose(fake["control_post"], 0.21)
assert np.isclose(fake["did"], 0.0)

print("Fake-date 2026-04-01 DiD:", fake)
~~~

### Thử thêm ba ngày giả với cửa sổ cố định 2+2 tháng

~~~python
fake_dates = [
    pd.Timestamp("2026-03-01"),
    pd.Timestamp("2026-04-01"),
    pd.Timestamp("2026-05-01"),
]
rows_placebo = []

for cut in fake_dates:
    # Hai tháng trước giả và hai tháng từ giả trở đi.
    start = cut - pd.DateOffset(months=2)
    stop = cut + pd.DateOffset(months=2)
    assert stop <= real_start  # Mọi tháng dùng đều pre thật.

    window = df.loc[
        (df["month"] >= start) & (df["month"] < stop)
    ].copy()
    assert len(window) == 8  # 4 tháng x 2 nhóm.
    assert window["month"].max() < real_start

    estimate = did_from_counts(
        window, "confirmed_7d", cut
    )
    rows_placebo.append({
        "fake_date": cut,
        "window_start": start,
        "window_end_exclusive": stop,
        "did_placebo": estimate["did"],
    })

placebo_grid = pd.DataFrame(rows_placebo)
assert np.allclose(placebo_grid["did_placebo"], 0)
print(placebo_grid)
~~~

**Cảnh báo:** các cửa sổ chồng lấn không độc lập, và việc chọn “2+2 tháng” là quy ước minh họa. Với nghiên cứu thật, nên định nghĩa cửa sổ theo **đặc trưng mùa vụ, số kỳ pre và power**, sau đó giữ nhất quán với mục đích kiểm tra, không thay đổi cho tới khi placebo đạt.

## 19. Python: minh họa một placebo-date thất bại

Để hiểu vì sao placebo có giá trị, ta tạo **một bản sao độc lập** của dữ liệu pre, thêm **30 confirmed trên mỗi 1.000 người Pilot trong tháng 04–06**. Đây là kịch bản giả lập xu hướng Pilot đi lên **trước rollout thật**; không thay đổi các dòng gốc của df.

~~~python
broken_pre = pre_real.copy()
mask = (
    broken_pre["group"].eq("Pilot")
    & broken_pre["month"].between(
        pd.Timestamp("2026-04-01"),
        pd.Timestamp("2026-06-01")
    )
)
broken_pre.loc[mask, "confirmed_7d"] += 30

assert mask.sum() == 3
assert broken_pre.loc[mask, "confirmed_7d"].tolist() == [
    260, 250, 270
]

broken_placebo = did_from_counts(
    broken_pre,
    "confirmed_7d",
    pd.Timestamp("2026-04-01"),
)
assert np.isclose(broken_placebo["pilot_pre"], 0.21)
assert np.isclose(broken_placebo["pilot_post"], 0.26)
assert np.isclose(broken_placebo["control_pre"], 0.19)
assert np.isclose(broken_placebo["control_post"], 0.21)
assert np.isclose(broken_placebo["did"], 0.03)

print("Broken pretrend placebo:", broken_placebo)
~~~

Nếu trên dữ liệu thật phát hiện loại thay đổi như vậy, hãy điều tra **lịch chiến dịch, rollout mềm, timestamp, chọn nhóm, seasonality và mô hình xu hướng**. Không nên tiếp tục công bố tác động chính mà chỉ viết “placebo có p-value nhỏ, tuy nhiên bỏ qua vì kết quả chính mạnh”.

**Quan trọng:** không có phép tính nào ở đoạn này chứng minh riêng **nguyên nhân** của pretrend. Placebo thất bại chỉ cảnh báo rằng một thiết kế không thể mặc nhiên dùng các xu hướng pre như đã giả định.

## 20. Python: trực quan hóa cả outcome chính và negative control

Hai biểu đồ dùng **cùng trục thời gian và cùng mốc triển khai**, nhưng đại lượng phụ thuộc khác nhau. Nhãn đồ thị cần cho biết một đường là **confirmed trong 7 ngày**, đường còn lại là **xác thực trước phiên**, để không diễn giải nhầm.

~~~python
import matplotlib.pyplot as plt

for rate_col, outcome_name in [
    ("conversion_rate", "Booking confirmed trong 7 ngày"),
    ("negative_rate", "Xác thực hồ sơ trước phiên"),
]:
    fig, ax = plt.subplots(figsize=(9, 4))
    for group in ["Pilot", "Control"]:
        x = df.loc[df["group"].eq(group), "month"]
        y = df.loc[df["group"].eq(group), rate_col]
        ax.plot(x, y * 100, marker="o", label=group)

    ax.axvline(
        real_start, linestyle="--", linewidth=1.4,
        label="Triển khai thật 01/07/2026"
    )
    ax.set_title(outcome_name)
    ax.set_xlabel("Tháng cohort 2026")
    ax.set_ylabel("Tỷ lệ người dùng (%)")
    ax.legend()
    ax.grid(alpha=0.20)
    fig.autofmt_xdate()
    fig.tight_layout()
    plt.show()
~~~

**Cách đọc hình:** trước triển khai, hai đường có thể tăng/giảm theo tháng nhưng **chênh lệch** ổn định. Outcome chính trong ví dụ có khoảng cách Pilot−Control tăng ở tháng 07, còn outcome âm giữ khoảng cách ổn định. Đừng dùng biểu đồ có trục Y bị cắt quá hẹp mà không nói rõ, vì sẽ làm khác biệt trông lớn hơn nhiều.

## 21. R base: một phép tính minh bạch không cần thêm thư viện

Khối R sau tự tạo dữ liệu và tính DiD từ số đếm, cùng fake date và outcome âm. Nó độc lập với session Python.

~~~r
months <- as.Date(sprintf("2026-%02d-01", 1:9))
real_start <- as.Date("2026-07-01")

rates <- list(
  Pilot = c(20, 22, 21, 23, 22, 24, 30, 31, 32),
  Control = c(18, 20, 19, 21, 20, 22, 23, 24, 25)
)
negative_rates <- list(
  Pilot = c(40, 42, 41, 43, 42, 44, 44, 45, 46),
  Control = c(35, 37, 36, 38, 37, 39, 39, 40, 41)
)

dat <- do.call(rbind, lapply(c("Pilot", "Control"), function(g) {
  data.frame(
    month = months,
    group = g,
    n_users = 1000,
    confirmed_7d = rates[[g]] * 10,
    verified_before_session = negative_rates[[g]] * 10
  )
}))
rownames(dat) <- NULL

stopifnot(
  nrow(dat) == 18L,
  !anyDuplicated(dat[c("month", "group")]),
  all(dat$n_users == 1000L)
)

did_counts <- function(data, column, cutoff) {
  pre <- data[data$month < cutoff, ]
  post <- data[data$month >= cutoff, ]
  if (nrow(pre) == 0L || nrow(post) == 0L) {
    stop("Cần đủ pre và post")
  }
  rate <- function(d, g) {
    d_g <- d[d$group == g, ]
    sum(d_g[[column]]) / sum(d_g$n_users)
  }
  pilot_pre <- rate(pre, "Pilot")
  pilot_post <- rate(post, "Pilot")
  control_pre <- rate(pre, "Control")
  control_post <- rate(post, "Control")
  (pilot_post - pilot_pre) - (control_post - control_pre)
}

main_did <- did_counts(dat, "confirmed_7d", real_start)
negative_did <- did_counts(
  dat, "verified_before_session", real_start
)
only_pre <- dat[dat$month < real_start, ]
fake_did <- did_counts(
  only_pre, "confirmed_7d", as.Date("2026-04-01")
)

stopifnot(
  isTRUE(all.equal(main_did, 0.05)),
  isTRUE(all.equal(negative_did, 0)),
  isTRUE(all.equal(fake_did, 0))
)

print(c(
  main_did = main_did,
  negative_control_did = negative_did,
  fake_date_did = fake_did
))
~~~

Đối soát: **DiD chính = +0,05**, **negative-control DiD = 0** và **fake-date DiD = 0**, tất cả ở dạng tỷ lệ (0,05 = **5 điểm phần trăm**). Khối R/Python chỉ minh họa số học; chưa có đủ đơn vị rollout để suy luận SE/CI vững chắc.

## 22. Suy luận thống kê: placebo cũng cần sai số chuẩn phù hợp

Ở dữ liệu thực, một placebo estimate khác 0 có thể do **biến động lấy mẫu** hoặc **sai lệch hệ thống**. Muốn đánh giá, cần xem:

| Yếu tố | Vì sao quan trọng |
| --- | --- |
| **Đơn vị treatment** | Nếu rollout theo thị trường, số thị trường độc lập mới quyết định mạnh độ chính xác, không phải tổng số user |
| **Tương quan chuỗi thời gian** | Một thị trường nhiều tháng có phần dư tương quan; SE từng tháng độc lập là sai |
| **Cụm và số cụm** | Cluster-robust SE có thể không đáng tin nếu số cụm rất nhỏ; cân nhắc phương pháp phù hợp với few clusters |
| **Trọng số và thành phần mẫu** | Tỷ lệ theo người, theo thị trường hoặc theo tháng có thể cho estimand khác nhau |
| **Multiple testing** | Thử nhiều ngày giả/outcome âm tạo cơ hội false positive; phải có kế hoạch |
| **Cỡ mẫu và power** | Không phát hiện giả tác động có thể do placebo test yếu, không do không có bias |
| **Tính phù hợp của phép thử** | Randomization inference, wild cluster bootstrap, permutation hay asymptotic tests cần điều kiện riêng |

**Đặc biệt trong ví dụ này:** chỉ có **hai tập thị trường tổng hợp**, không được cung cấp số thị trường cụ thể hay đơn vị rollout độc lập bên trong mỗi tập. Vì vậy **không tính p-value hoặc khoảng tin cậy dựa trên 18 ô nhóm–tháng như thể 18 đơn vị ngẫu nhiên hóa độc lập**. Việc code chỉ kiểm tra point estimate, không chạy t-test naïve trên 18 dòng, là chủ ý.

Đối với một nghiên cứu thật, cần metadata thị trường/đơn vị triển khai, số cụm, lịch rollout, mô hình DiD đã đăng ký và phương pháp SE/CI phù hợp. Với rất ít đơn vị treated, các phương pháp kiểm định chuyên biệt hoặc thiết kế lại nghiên cứu có thể cần thiết; không dựa hoàn toàn vào cluster-robust SE large-sample mặc định.

## 23. Placebo có thể cùng “đạt” nhưng kết luận nhân quả vẫn sai

Hãy tưởng tượng vào **01/07/2026**, Pilot đồng thời được tăng ngân sách quảng cáo mà Control không có, đúng khi tính năng gợi ý được bật. Giả sử quảng cáo thu hút nhóm có ý định mua cao hơn, làm tăng confirmed:

- **Fake date 01/04** vẫn cho 0, vì chiến dịch chỉ bắt đầu tháng 07.
- **Xác thực hồ sơ trước phiên** có thể vẫn cho placebo 0, nếu chiến dịch thu hút người dùng có xác thực giống trước nhưng nhu cầu mua cao hơn.
- **Outcome chính** vẫn có DiD +5 đpt, dù một phần hoặc toàn bộ có thể đến từ quảng cáo chứ không do gợi ý.

Đây là **counterexample về giới hạn của chẩn đoán**: hai placebo bằng 0 **không loại trừ các cú sốc đồng thời chỉ tác động tới outcome chính**. Cần điều tra lịch phát hành và chiến dịch, thiết kế nhóm đối chứng hợp lý hơn hoặc tìm nguồn nhận diện mạnh hơn, chẳng hạn randomization trong phạm vi khả thi.

### Placebo thất bại cũng không tự chứng minh treatment vô hiệu

Nếu mốc giả cho +3 đpt, vẫn có thể có **tác động thật của treatment** sau tháng 07, nhưng DiD hiện tại có nguy cơ bị trộn với pretrend. Phải **xây lại cách nhận diện hoặc ước lượng**, chứ không chỉ đổi trạng thái “không có tác động”.

## 24. Dễ nhầm: outcome âm, guardrail, biến trước treatment và placebo unit

| Loại biến/đơn vị | Ví dụ | Có phải negative-control outcome? |
| --- | --- | --- |
| **Kết quả được khóa trước lần tiếp xúc** | Đã xác thực tài khoản trước phiên đầu tiên | **Có thể**, nếu không có exposure trước đó và chia sẻ cơ chế bias hữu ích |
| **Outcome hậu treatment mà tính năng có thể thay đổi** | Số sản phẩm đã xem, click, yêu cầu hỗ trợ | **Không**; có thể là mediator hoặc kết quả phụ |
| **Guardrail sản phẩm** | Tỷ lệ hủy booking sau khi gợi ý | **Không tự là negative control**, vì tính năng có thể gây thay đổi |
| **Covariate pre-treatment** | Thiết bị/nhóm khách trước t0 | Có thể dùng **balance/placebo check** nhưng cần định nghĩa và phương pháp riêng |
| **Thị trường chưa triển khai giả vờ treated** | Placebo-in-space trong synthetic control | Là **placebo unit**, không phải outcome âm |
| **Kết quả trước thời điểm thật** | Confirmed trong những tháng pre | Hữu ích cho **fake-time placebo**, không gọi outcome hậu treatment |

Sự khác nhau không chỉ là tên gọi. Chọn nhầm outcome **bị tác động thật** làm negative control có thể dẫn đến kết luận sai rằng thiết kế bị confounding trong khi placebo đang phát hiện **một tác động phụ hợp lệ**.

### Placebo với covariates có tính quyết định trước điều trị

Kiểm tra thay đổi thành phần khách mới/cũ, nguồn traffic hoặc mức hoạt động trước phiên có thể giúp phát hiện **selection drift**. Tuy nhiên, khi chính sách làm thay đổi **ai được mời/ai đủ điều kiện/ai truy cập**, biến “đo trước phiên” vẫn có thể khác theo cohort; khi ấy cần xét **selection vào sample** và target population, không chỉ cộng covariate vào hồi quy.

## 25. Quy trình kiểm tra có thể kiểm toán

~~~mermaid
flowchart TD
    A["Câu hỏi kinh doanh và estimand"] --> B["Khóa treatment, t0, outcome và eligibility"]
    B --> C["Kiểm tra rollout thật, dữ liệu trưởng thành, contamination"]
    C --> D["Lập DiD chính trên cùng grain, cohort và weighting"]
    D --> E["Chọn ngày giả hoàn toàn trong pre thật"]
    E --> F["Chạy placebo-time với pre giả và post giả"]
    F --> G["Chọn negative-control outcome bằng cơ chế không thể bị tác động"]
    G --> H["Chạy placebo outcome trên thiết kế gốc"]
    H --> I["Kiểm tra SE/CI, số cụm, power và multiple testing"]
    I --> J{"Placebo có tín hiệu đáng ngại?"}
    J -->|"Có"| K["Điều tra pretrend, anticipation, composition, tracking, concurrent shocks"]
    J -->|"Không"| L["Ghi rõ những vi phạm chưa được kiểm tra"]
    K --> M["Cân nhắc thiết kế, nhóm đối chứng hoặc estimator khác"]
    L --> N["Kết luận có điều kiện với sensitivity và giới hạn"]
    M --> N
    N --> O["Lưu data snapshot, giả định, code và lịch triển khai"]
~~~

### Bảng audit bắt buộc trong báo cáo

| Nội dung | Ví dụ cần ghi |
| --- | --- |
| **Treatment thật** | Pilot từ 01/07/2026; kiểm tra soft launch |
| **Outcome chính** | ≥1 confirmed trong 7 ngày, denominator unique eligible user |
| **Ngày giả** | 01/04/2026; placebo chỉ dùng dữ liệu tháng 01–06 |
| **Negative-control outcome** | Đã xác thực hồ sơ ít nhất 7 ngày trước phiên, chưa có exposure |
| **Mốc gộp** | Pre 01–06, post 07–09; trong place­bo pre 01–03, fake post 04–06 |
| **Giá trị điểm** | DiD chính **+5 đpt**; fake-date **0 đpt**; negative-outcome **0 đpt** |
| **Độ bất định** | Chưa ước lượng vì dữ liệu demo không có metadata đơn vị rollout |
| **Giới hạn** | Không chứng minh parallel trends post, loại bỏ confounding hoặc concurrent shocks |
| **Khuyến nghị** | Đối soát rollout/campaign, kiểm tra thêm thị trường và giả định; không tuyên bố nhân quả chắc chắn |

## 26. Những lỗi thường gặp khi chạy placebo

| Lỗi | Vì sao làm kết luận sai | Cách sửa |
| --- | --- | --- |
| Dời t0 giả nhưng vẫn dùng tháng đã triển khai thật làm post giả | Placebo bị **nhiễm tác động thật** | Giới hạn cả hai cửa sổ giả trong pre thật |
| Chọn fake date ngay sau thấy breakpoint trên hình | Selection/p-hacking | Đăng ký mốc, cửa sổ, hoặc báo toàn bộ mốc được thử |
| Dùng outcome có thể bị treatment tác động | “Placebo” không có hiệu ứng 0 theo cơ chế | Viết đường nhân quả và lý do outcome không thể bị ảnh hưởng |
| Lấy “không có p<0,05” làm bằng chứng bias bằng 0 | Thiếu power/CI quá rộng | Báo CI và ngưỡng equivalence nếu mục tiêu chứng minh sai lệch nhỏ |
| Gán toàn bộ user là đơn vị độc lập dù rollout theo thị trường | SE quá nhỏ, false precision | SE theo đơn vị triển khai và phụ thuộc thời gian |
| Test nhiều ngày giả rồi chỉ báo ngày đẹp nhất | Sai lệch báo cáo | Công bố đầy đủ grid và mục tiêu chẩn đoán |
| Sử dụng baseline cohort khác nhau giữa test thật và placebo | Đổi estimand ngoài ý muốn | Ghi cohort, weighting và eligibility cho mỗi cửa sổ |
| Gọi placebo 0 là “parallel trends proven” | Không quan sát xu hướng phản thực sau t0 | Trình bày giới hạn, xem concurrent shocks và thiết kế |
| Thấy placebo dương rồi tự trừ nó khỏi treatment estimate | Không có công thức bias correction được nhận diện | Điều tra và dùng thiết kế điều chỉnh có giả định riêng |
| Lẫn negative-control outcome với guardrail | Guardrail có thể bị treatment tác động | Phân biệt cơ chế và trạng thái hậu treatment |
| Lấy đặc điểm trước phiên của người đã exposure lần trước | Biến tưởng âm nhưng đã chịu ảnh hưởng lịch sử | Chặn prior exposure, dùng snapshot đúng thời điểm |
| Không kiểm tra thay đổi measurement/schema giữa nhóm | Placebo dương do tracking, không do confounding | Audit logging, metric definition, as_of và watermark |
| Chỉ chọn thị trường control có đồ thị khớp sau khi nhìn post | Có thể gây overfitting/cố ý chọn đối chứng | Xây quy tắc matching/pre-fit từ dữ liệu pre và báo lựa chọn |
| Bỏ seasonality/cú sốc ở tháng giả | DiD giả báo biến động không do treatment | Thiết kế cửa sổ và mô hình mùa vụ có lý do |
| Gộp tác động theo tháng nhưng không kiểm tra n tháng | Đổi người trọng số khi denominator biến động | Chọn weighted aggregation theo estimand và lưu counts |
| Dùng phương pháp TWFE naïve cho staggered rollout | Lead/placebo có thể bị nhiễm heterogeneity | Dùng estimator cohort–time phù hợp |

## 27. Bài tập thực hành độc lập

### Đề bài A: tính placebo date với mốc thật riêng

Một công ty **giả định khác** triển khai giao diện mới cho thị trường **Treated** vào **01/05/2026**, Control chưa triển khai. Mỗi nhóm–tháng có đúng **500 người đủ điều kiện**, tất cả outcome nhị phân đã trưởng thành.

| Tháng 2026 | Treated: tỷ lệ confirmed | Control: tỷ lệ confirmed |
| --- | ---: | ---: |
| **01** | 12% | 10% |
| **02** | 14% | 12% |
| **03** | 16% | 13% |
| **04** | 18% | 15% |
| **05 – rollout thật** | 25% | 17% |
| **06** | 27% | 19% |

Yêu cầu:

1. Tính DiD chính dùng pre thật **01–04** và post thật **05–06**.
2. Giả sử treatment bắt đầu **01/03** để làm placebo, chỉ dùng tháng **01–04**: tính DiD placebo với pre giả **01–02** và post giả **03–04**.
3. Diễn giải khi placebo khác 0 trong lúc treatment thật chưa bắt đầu; có được lấy placebo trừ cơ học khỏi DiD chính để ra “tác động đã hiệu chỉnh” không?
4. Nếu muốn thêm placebo ngày 01/04 với **hai tháng post giả**, có đủ dữ liệu pre thật không? Vì sao?

### Đề bài B: outcome không chịu tác động

Với **một bộ dữ liệu khác và độc lập** với đề A, giả sử tỷ lệ đã xác thực hồ sơ **trước lần đầu có thể exposure** như sau:

| Nhóm | Mean pre | Mean post |
| --- | ---: | ---: |
| Treated | 45% | 50% |
| Control | 40% | 42% |

Yêu cầu:

1. Tính DiD placebo cho outcome này.
2. Nêu **ít nhất ba điều kiện** để coi đây là negative-control outcome đáng tin.
3. Nếu phép thử placebo khác 0, phân tích cần điều tra những cơ chế gì?
4. Nêu một outcome hậu treatment **không được** dùng làm negative-control outcome nếu tính năng có thể ảnh hưởng tới nó.

### Đề bài C: phản biện kết luận

Một báo cáo ghi: “Placebo date p=0,41 và negative-control outcome p=0,62, nên **chắc chắn** treatment gây tăng conversion 4,0 đpt”. Hãy viết lại kết luận cho đúng về **phạm vi chứng cứ**, và nêu ít nhất hai kiểm tra còn thiếu.

## 28. Tự đối chiếu bài tập

### Đáp án A

**1. DiD chính:** pre Treated \((12+14+16+18)/4=\mathbf{15\%}\); post Treated \((25+27)/2=\mathbf{26\%}\). Pre Control \((10+12+13+15)/4=\mathbf{12,5\%}\); post Control \((17+19)/2=\mathbf{18\%}\). Vậy:

\[
\widehat\delta_{\mathrm{thật}}
=(26-15)-(18-12,5)
=11-5,5=\boxed{+5,5\ \mathrm{đpt}}.
\]

**2. Placebo giả ở 01/03:** pre giả Treated tháng 01–02 = \((12+14)/2=\mathbf{13\%}\), Control = \((10+12)/2=\mathbf{11\%}\); post giả Treated tháng 03–04 = \((16+18)/2=\mathbf{17\%}\), Control = \((13+15)/2=\mathbf{14\%}\):

\[
\widehat\delta_{\mathrm{placebo}}
=(17-13)-(14-11)
=4-3=\boxed{+1\ \mathrm{đpt}}.
\]

Mốc giả cho +1 đpt vì chênh Treated−Control tăng từ +2 đpt ở tháng 01–02 lên +3 đpt ở tháng 03–04, mặc dù chưa triển khai treatment.

**3.** Placebo +1 đpt gợi ý kiểm tra xu hướng, thay đổi thành phần, mùa vụ và tracking trước tháng 05. **Không được tự trừ +1 khỏi +5,5** để tuyên bố tác động đã hiệu chỉnh +4,5 đpt, trừ khi có thiết kế nhận diện **quy tắc bias correction** phù hợp.

**4.** Không đủ **hai tháng post giả hoàn toàn trước 01/05** nếu đặt mốc giả **01/04**: post giả sẽ gồm tháng 04 và 05, mà tháng 05 là **đã treatment thật**. Chỉ có một tháng 04 là post giả sạch. Phải đổi cửa sổ, bổ sung các tháng pre từ sớm hơn, hoặc không chạy mốc ấy theo quy tắc 2+2.

### Đáp án B

**1.** Placebo outcome:

\[
\widehat\delta_{\mathrm{neg}}
=(50-45)-(42-40)
=5-2=\boxed{+3\ \mathrm{đpt}}.
\]

**2.** Các điều kiện quan trọng: kết quả được xác định **trước cơ hội treatment**; người dùng không từng exposure từ lần trước; đo lường cùng định nghĩa và pipeline; outcome có liên hệ hữu ích với nguồn selection/confounding; không có tác động qua spillover hoặc thay đổi cách vào cohort; dữ liệu được chốt trước lúc treatment có thể ảnh hưởng.

**3.** Placebo +3 đpt cần điều tra khác biệt thành phần người dùng, rollout mềm, chương trình xác thực song hành, cách lấy snapshot, đổi nguồn xác thực, eligibility và tracking. **Chưa biết chắc** vi phạm nào gây ra.

**4.** Số sản phẩm xem sau khi hiện gợi ý hoặc tỷ lệ click là outcome có thể bị treatment tác động, **không** phải negative-control outcome phù hợp.

### Đáp án C

Một cách viết phù hợp:

> “Ước lượng chính cho thấy chênh lệch DiD **+4,0 điểm phần trăm** trong mẫu nghiên cứu. Hai kiểm tra placebo được công bố chưa bác bỏ giả thuyết hiệu ứng placebo bằng 0 ở các mức ý nghĩa thông dụng, nhưng riêng các p-value **0,41 và 0,62 không chứng minh placebo thật sự bằng 0 hoặc nhận diện nhân quả đã đúng**. Cần xem khoảng tin cậy, độ mạnh thống kê, số đơn vị rollout, giả định xu hướng song song, thời điểm triển khai thực và các cú sốc đồng thời trước khi diễn giải mức +4,0 đpt như tác động của chính sách.”

Các kiểm tra có thể bổ sung: lịch rollout và tracking, **pre-trend/event-study**, negative-control outcome có cơ chế rõ, **overlap và cơ cấu người dùng**, tính độc lập/cluster SE, giả định không spillover, chiến dịch đồng thời, phân tích độ nhạy với mốc và cửa sổ tiền kỳ.

## 29. Checklist trước khi công bố placebo trong nghiên cứu nhân quả

- [ ] Treatment và đối chứng có định nghĩa rõ; thời điểm **rollout thật**, soft launch và anticipation được xác minh.
- [ ] Outcome chính, cohort, grain, thời điểm chốt, denominator và trạng thái COMPLETE được ghi.
- [ ] **Estimand** (ATT/ATE hoặc mục tiêu khác) và cách DiD/synthetic control nhận diện được nêu.
- [ ] Đã kiểm tra cơ sở của parallel trends, không anticipation, không spillover và cấu trúc nhóm.
- [ ] Fake intervention date được chọn **trước treatment thật** và chỉ dùng các kỳ chưa chịu treatment.
- [ ] Cửa sổ pre giả/post giả có đủ số kỳ và phù hợp mùa vụ, không chạm tháng đã rollout.
- [ ] Đã báo **toàn bộ các ngày giả đã chọn**, không chỉ những ngày cho kết quả đẹp.
- [ ] Negative-control outcome có **lý do nhân quả** không chịu treatment và không có prior exposure.
- [ ] Outcome âm có liên hệ hữu ích với ít nhất một nguồn confounding/selection/measurement bias cần chẩn đoán.
- [ ] Không dùng guardrail, mediator hay outcome hậu treatment có thể bị ảnh hưởng làm biến âm.
- [ ] Đã kiểm tra phiên bản metric, tracking, snapshot và biến đổi eligibility giữa nhóm/thời gian.
- [ ] Có bảng counts, rates, số kỳ, số cụm và chính sách weighting cho cả main lẫn placebo.
- [ ] Cả hai placebo dùng **cùng hợp đồng phân tích** ngoại trừ mốc hoặc outcome thay thế đã ghi.
- [ ] Placebo point estimate có SE/CI hoặc thừa nhận chưa đủ thiết kế để suy luận; không chỉ báo p-value.
- [ ] Không nhầm **không bác bỏ hiệu ứng placebo bằng 0** với chứng minh tương đương/không sai lệch.
- [ ] Đã xét multiple testing, tương quan giữa các cửa sổ, power và ngưỡng sai lệch quan trọng.
- [ ] Với staggered adoption hoặc nhiều đơn vị rollout, estimator và inference phù hợp heterogeneity/cluster.
- [ ] Nếu placebo thất bại, đã điều tra và công bố hạn chế; không trừ placebo cơ học khỏi tác động chính.
- [ ] Nếu placebo đạt, vẫn kiểm tra cú sốc đồng thời chỉ ảnh hưởng outcome chính và cơ chế chọn đối chứng.
- [ ] Kết luận cuối tách **chênh lệch quan sát, nhận diện nhân quả, độ bất định và quyết định**.
- [ ] Có lưu snapshot, lịch treatment, danh sách placebo, code, phiên bản mô hình và giả định để tái lập.

**Ghi nhớ:** Placebo bằng **thời điểm giả** hỏi: *“Phương pháp có tìm ra tác động ở giai đoạn chắc chắn chưa can thiệp hay không?”* Placebo bằng **kết quả không chịu tác động** hỏi: *“Phương pháp có gán tác động cho một biến mà can thiệp không thể gây thay đổi hay không?”* Hai kiểm tra giúp phát hiện những sai lệch mà một ước lượng tác động chính không tự phơi bày, nhưng **không bao giờ đủ để chứng minh toàn bộ giả định nhân quả đúng**. Giá trị lớn nhất của placebo nằm ở việc định nghĩa rõ phản thực, chạy kiểm tra có kỷ luật, báo cả kết quả thuận và nghịch, rồi điều chỉnh mức độ tin tưởng và khuyến nghị kinh doanh theo bằng chứng thực sự có được.
