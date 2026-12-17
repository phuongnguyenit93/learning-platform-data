# Phân biệt bất thường điểm, bất thường theo bối cảnh và bất thường tập thể

Một ngày có **247 yêu cầu** trong khi phần lớn các ngày dao động quanh 70–150 có vẻ rất đáng báo động. Nhưng một Chủ nhật có **124 yêu cầu** cũng có thể bất thường dù 124 là mức hoàn toàn phổ biến của ngày làm việc. Ngược lại, bốn ngày liên tiếp ghi nhận **ít hơn kỳ vọng 25 yêu cầu/ngày** có thể không ngày nào vượt ngưỡng cảnh báo riêng lẻ, song cả chuỗi lại là dấu hiệu một quá trình đang gặp vấn đề. Cùng một thước đo, có ít nhất ba kiểu tín hiệu cần nhận diện khác nhau.

Bài học thuộc chương **Phát hiện bất thường** của module **DATA_ANALYTICS**, nơi câu hỏi kinh doanh được chuyển thành kế hoạch phân tích dữ liệu bằng Python hoặc R, khám phá dữ liệu, kiểm định giả thuyết và đưa ra khuyến nghị có căn cứ. Ở đây, nhiệm vụ không chỉ là “tìm outlier” mà là **xác định thế nào là bình thường đối với đúng đối tượng, thời điểm và khoảng quan sát; phân biệt bất thường điểm (point), theo bối cảnh (contextual) và tập thể (collective); kiểm tra chất lượng nguồn; quyết định cách cảnh báo, điều tra và đo giá trị của hệ thống phát hiện**.

Ví dụ xuyên suốt là dữ liệu **giả định hoàn toàn** về số **yêu cầu dịch vụ S được hệ thống tiếp nhận thành công mỗi ngày**, theo múi giờ Việt Nam, trong **28 ngày từ 02/11 đến 29/11/2026**. Mức bình thường do người viết cài vào fixture gồm mô hình theo **thứ trong tuần**, xu hướng tăng **+5 yêu cầu/ngày ở mỗi tuần kế tiếp** và nhiễu nhỏ. Tổng mức không có các biến cố đang học là **3.090**, còn tổng quan sát là **3.155**. Các thay đổi cài có chủ đích: **11/11 +120** (điểm), **Chủ nhật 22/11 +45** (theo bối cảnh), **23–26/11 −25 mỗi ngày** (tập thể). Đây là các nhãn học tập biết trước khi dựng số liệu, **không phải bằng chứng đã tìm ra nguyên nhân trong dữ liệu thật**.

> **Điểm phân biệt cần nhớ:** một giá trị có thể thuộc nhiều mô tả bất thường tùy phương pháp; ba nhóm không nhất thiết là các “loại trừ lẫn nhau” trong toán học. Một điểm rất lớn có thể đồng thời khác bối cảnh, một chuỗi bất thường có thể gồm các điểm vượt ngưỡng riêng. Khi vận hành, nên lưu **các tín hiệu/nhãn độc lập**, nếu cần phân loại ưu tiên thì đặt **quy tắc triage rõ ràng**, không đổi định nghĩa thống kê để ép một nhãn duy nhất.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **bất thường điểm, theo bối cảnh và tập thể** bằng ví dụ nghiệp vụ cụ thể.
2. Phân biệt **anomaly, outlier, incident, fraud, data-quality defect, change point** và **nguyên nhân nhân quả**.
3. Khóa **metric, đơn vị quan sát, thời gian, vùng/nhóm, timezone, as-of** trước khi thiết kế cảnh báo.
4. Xây baseline có **weekly seasonality, trend và nhiễu**, hiểu vì sao dữ liệu thật **không có sẵn mức không biến cố**.
5. Đối soát bảng 28 ngày, tổng baseline **3.090**, quan sát **3.155**, delta ròng **+65**.
6. Phát hiện điểm cực trị **11/11 =247** bằng một ngưỡng toàn cục minh họa.
7. Nhận diện Chủ nhật **22/11 =124** là cao so với baseline theo ngữ cảnh **79**, dù không vượt ngưỡng toàn cục.
8. Phát hiện bốn ngày **23–26/11**, mỗi ngày chỉ lệch **−25**, nhưng cùng tạo chênh **−100** so baseline bốn ngày.
9. Phân biệt **phát hiện hồi cứu** (đánh nhãn cả chuỗi sau khi nhìn đủ 4 ngày) với **cảnh báo online** (chỉ phát sau ngày thứ tư).
10. Sử dụng residual, robust statistics, IQR/MAD, seasonal decomposition, rolling windows và run-length với giả định phù hợp.
11. Nhận diện lỗi **look-ahead leakage, reporting delay, missing-as-zero, segment mix** và tác động của sự kiện lịch.
12. Chọn ngưỡng dựa trên **chi phí false positive/false negative**, không chỉ z-score đẹp.
13. Đánh giá precision, recall, false-alert rate, detection delay và coverage theo loại bất thường.
14. Thiết kế cách điều tra nguyên nhân **tách biệt** với thuật toán phát hiện.
15. Viết Python/pandas tạo fixture và ba loại tín hiệu, giữ toàn bộ phép tính có thể kiểm tra.
16. Viết SQL chuẩn hóa số yêu cầu theo ngày và phát hiện chuỗi ngày có residual âm mà không nhân bản dòng do JOIN.
17. Thiết kế kiểm thử hồi cứu đúng thời gian, đối soát baseline và lưu các phiên bản ngưỡng/model.
18. Viết báo cáo cho vận hành/sản phẩm/marketing với **evidence, độ lớn, phạm vi, guardrail và bước xác minh**.

## 2. Bất thường là khác với “bình thường” theo một quy ước

Một quan sát là **anomaly candidate** khi nó khác rõ rệt so với **mô hình hoặc tập quy tắc mô tả hoạt động bình thường** ở đúng phạm vi. Điều này cần trả lời:

- **Bình thường đối với ai?** Toàn quốc, một khu vực, một đối tác, một phân khúc người dùng hay một hệ thống?
- **Bình thường khi nào?** Thứ trong tuần, giờ làm việc, ngày lễ, kỳ campaign hoặc ngày cuối tháng?
- **Bình thường trên thước đo nào?** Requests, conversion rate, error rate, backlog, giá trị thanh toán, latency?
- **Bình thường trong bao lâu?** Một điểm thời gian, một cửa sổ 30 phút, bốn ngày hay nhiều tuần?
- **Bình thường theo snapshot nào?** Dữ liệu đã đủ watermark/đối soát hay vẫn có hàng đợi nạp muộn?

Không có đáp án duy nhất cho mọi bài toán. Một mô hình theo ngưỡng cực trị **rất đơn giản** vẫn hữu ích để phát hiện sự cố lớn; nhưng nếu chỉ áp ngưỡng ấy vào tổng ngày, các dấu hiệu **phụ thuộc bối cảnh và thứ tự thời gian** có thể bị bỏ qua.

### 2.1. Ba nhãn là mô tả tín hiệu, không phải bản án nguyên nhân

| Kiểu | Đơn vị phát hiện | Câu hỏi so sánh | Ví dụ trong bài |
| --- | --- | --- | --- |
| **Bất thường điểm** | Một giá trị đơn lẻ | “Giá trị này có cực trị so với phân bố tham chiếu không?” | 11/11: **247**, vượt ngưỡng toàn cục **200**. |
| **Bất thường theo bối cảnh** | Một giá trị **kèm ngữ cảnh** | “Giá trị này có lạ với **Chủ nhật/nhóm này** không?” | 22/11: **124** so mức kỳ vọng Chủ nhật **79**. |
| **Bất thường tập thể** | Một **tập/chuỗi** điểm có quan hệ | “Cả chuỗi có cấu trúc đáng ngờ dù từng điểm chưa cực trị không?” | 23–26/11: **4 residual −25 liên tiếp**. |

## 3. So sánh hình dung trước khi làm toán

~~~text
POINT: giá trị cực trị riêng lẻ
  ngày:       ... 09  10   11   12  13 ...
  quan sát:   ...103 116  247  114 136 ...
                              ↑ spike đơn lẻ

CONTEXTUAL: mức toàn cục bình thường nhưng sai theo nhóm thứ
  Chủ nhật:     08/11=69   15/11=76   22/11=124   29/11=83
                                       ↑ lệch so Chủ nhật

COLLECTIVE: nhiều residual vừa phải nhưng có cấu trúc liên tiếp
  ngày:          23     24     25     26     27
  residual:     -25    -25    -25    -25      0
                 └────── chuỗi 4 ngày ──────┘
~~~

**Nhãn ở trên dựa trên một fixture có baseline biết trước.** Trong dữ liệu thật, chưa có các delta “đúng” để nhìn: người phân tích phải xây baseline từ lịch sử **không nhìn tương lai**, định nghĩa cửa sổ, đánh giá lỗi cảnh báo và điều tra.

## 4. Khóa bài toán kinh doanh và hợp đồng dữ liệu

Ví dụ yêu cầu có thể kiểm chứng:

> “Đối với **số `request_id` duy nhất được dịch vụ S tiếp nhận thành công** theo **ngày địa phương**, trong **02–29/11/2026**, hãy phân loại các tín hiệu tăng/giảm **đơn lẻ**, **lệch so với weekday baseline** và **liên tiếp nhiều ngày**. Ghi lại thời điểm sớm nhất cảnh báo có thể được phát hành, kiểm tra dữ liệu có đủ và đề xuất bước điều tra, không tự tuyên bố nguyên nhân”.

| Hợp đồng | Fixture | Lưu ý production |
| --- | --- | --- |
| **Metric** | `accepted_requests` (số request gửi và được server chấp nhận). | Không trộn `attempts`, `completed_jobs`, `revenue`. |
| **Observation unit** | Một `request_id` duy nhất sau dedup. | Retry/client log có thể tạo bản sao. |
| **Time grain** | Một hàng trên **ngày × dịch vụ S × phạm vi thị trường đã khóa**. | Với hourly alerts phải thiết kế lại granularity. |
| **Timezone** | `Asia/Ho_Chi_Minh` (UTC+07). | Chuyển UTC sang local trước group by date. |
| **Historical window** | `[2026-11-02, 2026-11-30)` — đủ 28 ngày. | Cửa sổ nửa mở tránh đếm ngày 30/11 hai lần. |
| **As-of hậu kiểm** | Snapshot giả định `2026-12-02T12:00:00+07:00`. | Chỉ dùng records posted trước cutoff và đã đạt completeness. |
| **Alert cadence** | Theo **ngày đã chốt**; phát sáng ngày kế tiếp nếu đủ nguồn. | Không xem dữ liệu ngày chưa đóng là zero/đầy đủ. |
| **Ground truth** | `fixture_baseline`, `planted_delta`, `teaching_label`. | **Không có sẵn** trong dữ liệu vận hành bình thường. |
| **Incident evidence** | Không có log nguyên nhân trong fixture. | Cần log triển khai, campaign, hệ thống, nguồn ETL để xác minh. |

Khi hệ thống không nhận request do outage, `accepted_requests` có thể giảm dù **nhu cầu tiềm ẩn của khách** không giảm. Khi warehouse chậm nạp, một “dip” cũng có thể chỉ là **dữ liệu chưa đủ**. Việc nhận diện bất thường chỉ là **bước đầu**, không tự phân loại business impact.

## 5. Tạo baseline theo thứ, xu hướng tuần và nhiễu

Bài đặt mức gốc theo thứ:

| Thứ | Mức gốc không biến cố (request/ngày) |
| --- | ---: |
| Hai | 100 |
| Ba | 110 |
| Tư | 120 |
| Năm | 110 |
| Sáu | 130 |
| Bảy | 80 |
| Chủ nhật | 70 |
| **Tổng tuần** | **720** |

Với \(w=0,1,2,3\) cho tuần 1–4 và \(j=0,\ldots,6\) cho thứ Hai–Chủ nhật:

\[
\boxed{
b_{w,j}=\mathrm{weekdayBase}_j+5w+\varepsilon_{w,j}.
}
\]

Nhiễu \(\varepsilon_{w,j}\) là các số nhỏ **được cài trong fixture**, tổng **0 mỗi tuần** để đối soát. Vì có 7 ngày/tuần, phần tăng trend theo tuần là **35 requests**:

\[
\sum_{j=0}^6b_{w,j}=720+35w.
\]

Do vậy baseline tuần lần lượt:

\[
\boxed{720,\ 755,\ 790,\ 825}.
\]

Tổng baseline của 28 ngày:

\[
720+755+790+825=\boxed{3090}.
\]

**Cực kỳ quan trọng:** \(b_{w,j}\) này là **oracle baseline của dữ liệu do tác giả dựng**. Với dữ liệu kinh doanh thật, nó phải là **ước lượng có sai số** từ quá khứ có thể dùng tại thời điểm cảnh báo; không có cột “nếu biến cố không xảy ra” để lôi ra khỏi hệ thống.

## 6. Ba thay đổi được cài vào fixture

Đặt \(y_t\) là số quan sát và \(b_t\) là baseline do mô phỏng tạo:

\[
\boxed{y_t=b_t+\delta_t.}
\]

| Nhóm mục đích giảng dạy | Ngày | Planted delta | Mô tả |
| --- | --- | ---: | --- |
| **Point** | Thứ Tư **11/11/2026** | **+120** | Một spike rất lớn. |
| **Contextual** | Chủ nhật **22/11/2026** | **+45** | Tăng mạnh so Chủ nhật nhưng không vượt ngưỡng toàn cục. |
| **Collective** | **23–26/11/2026** (Hai–Năm) | **−25/ngày**, tổng **−100** | Chuỗi bốn ngày thấp vừa phải nhưng bền bỉ. |
| **Các ngày khác** | 22 ngày không cài biến cố | **0** | Nhiễu baseline nhỏ vẫn có. |

Tổng chênh do ba nhóm:

\[
120+45-4(25)=\boxed{65}.
\]

Vì thế số quan sát cả kỳ:

\[
\boxed{3155=3090+65}.
\]

Không diễn giải **+65 là tăng trưởng do sự kiện** của doanh nghiệp thật. Nó chỉ là phần hiệu chỉnh được **tác giả cài sẵn** để người học đối chiếu phép tính và thuật toán.

## 7. Bảng dữ liệu 28 ngày

Đơn vị: **yêu cầu được tiếp nhận thành công/ngày**. Cột `No-event baseline` và `Planted delta` chỉ có trong **bài mô phỏng**, không phải hai trường có thể quan sát trực tiếp của production.

| Ngày | Thứ | Tuần | No-event baseline | Planted delta | Observed | Nhãn học tập |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| 02/11 | Hai | 1 | **100** | 0 | **100** | Bình thường |
| 03/11 | Ba | 1 | **113** | 0 | **113** | Bình thường |
| 04/11 | Tư | 1 | **118** | 0 | **118** | Bình thường |
| 05/11 | Năm | 1 | **112** | 0 | **112** | Bình thường |
| 06/11 | Sáu | 1 | **127** | 0 | **127** | Bình thường |
| 07/11 | Bảy | 1 | **81** | 0 | **81** | Bình thường |
| 08/11 | CN | 1 | **69** | 0 | **69** | Bình thường |
| 09/11 | Hai | 2 | **103** | 0 | **103** | Bình thường |
| 10/11 | Ba | 2 | **116** | 0 | **116** | Bình thường |
| **11/11** | Tư | 2 | **127** | **+120** | **247** | **Point** |
| 12/11 | Năm | 2 | **114** | 0 | **114** | Bình thường |
| 13/11 | Sáu | 2 | **136** | 0 | **136** | Bình thường |
| 14/11 | Bảy | 2 | **83** | 0 | **83** | Bình thường |
| 15/11 | CN | 2 | **76** | 0 | **76** | Bình thường |
| 16/11 | Hai | 3 | **112** | 0 | **112** | Bình thường |
| 17/11 | Ba | 3 | **118** | 0 | **118** | Bình thường |
| 18/11 | Tư | 3 | **131** | 0 | **131** | Bình thường |
| 19/11 | Năm | 3 | **117** | 0 | **117** | Bình thường |
| 20/11 | Sáu | 3 | **142** | 0 | **142** | Bình thường |
| 21/11 | Bảy | 3 | **91** | 0 | **91** | Bình thường |
| **22/11** | CN | 3 | **79** | **+45** | **124** | **Contextual** |
| **23/11** | Hai | 4 | **114** | **−25** | **89** | **Collective 1/4** |
| **24/11** | Ba | 4 | **127** | **−25** | **102** | **Collective 2/4** |
| **25/11** | Tư | 4 | **133** | **−25** | **108** | **Collective 3/4** |
| **26/11** | Năm | 4 | **128** | **−25** | **103** | **Collective 4/4** |
| 27/11 | Sáu | 4 | **144** | 0 | **144** | Bình thường |
| 28/11 | Bảy | 4 | **96** | 0 | **96** | Bình thường |
| 29/11 | CN | 4 | **83** | 0 | **83** | Bình thường |
| **Tổng** | | | **3.090** | **+65** | **3.155** | 28 ngày |

### 7.1. Đối soát theo tuần

| Tuần | Baseline | Point | Contextual | Collective | Observed |
| --- | ---: | ---: | ---: | ---: | ---: |
| **W1: 02–08/11** | 720 | 0 | 0 | 0 | **720** |
| **W2: 09–15/11** | 755 | +120 | 0 | 0 | **875** |
| **W3: 16–22/11** | 790 | 0 | +45 | 0 | **835** |
| **W4: 23–29/11** | 825 | 0 | 0 | −100 | **725** |
| **Tổng** | **3.090** | **+120** | **+45** | **−100** | **3.155** |

Đẳng thức W4:

\[
825-25-25-25-25=\boxed{725}.
\]

Tổng W1–W4:

\[
720+875+835+725=\boxed{3155}.
\]

Một lỗi đếm duplicate `request_id`, mất 1 ngày dữ liệu hay nhầm timezone có thể phá các đẳng thức này. Vì vậy phải **đối soát đầu vào** trước khi tối ưu thuật toán phát hiện.

## 8. Loại 1: bất thường điểm (point anomaly)

Một **point anomaly** là một quan sát đơn lẻ cực trị so với thang tham chiếu đã chọn. Nó có thể là tăng rất cao hoặc giảm rất thấp. Cách đơn giản nhất:

\[
\mathrm{PointFlag}_t
=\mathbf 1(y_t>U\ \mathrm{hoặc}\ y_t<L),
\]

trong đó \(U,L\) là ngưỡng toàn cục được **định nghĩa trước hoặc học từ dữ liệu lịch sử đã đủ chất lượng**.

Trong bài, chỉ để minh họa, chọn **\(U=200\)** và **\(L=50\)** requests/ngày. Dữ liệu 28 ngày có **một điểm vượt 200**: ngày 11/11 với \(y=247\); **không có ngày nào dưới 50**.

**11/11:** so với mức fixture không biến cố \(b=127\), chênh:

\[
\Delta_{\mathrm{11/11}}=247-127=\boxed{+120}.
\]

Mức tương đối:

\[
\frac{120}{127}\times100\%
\approx\boxed{94{,}49\%}.
\]

**Không suy nguyên nhân chỉ từ cực trị**: nó có thể là chiến dịch thành công, lỗi nạp trùng, hành vi hợp lệ đặc biệt, bot abuse hoặc thay đổi định nghĩa event. Detector chỉ nên tạo **candidate cần điều tra**, không tự xóa 120 yêu cầu như thể đã biết là lỗi.

### 8.1. Ngưỡng global hữu dụng khi nào?

Thường dùng cho:

- Bảo vệ hệ thống trước **burst cực lớn**.
- Giám sát tỷ lệ lỗi vượt giới hạn an toàn đã thống nhất.
- Cảnh báo latency p99 vượt SLO.
- Đánh dấu dữ liệu bị vượt giới hạn vật lý hoặc nghiệp vụ.

Hạn chế: nếu có **weekday seasonality**, nhiều mức bình thường theo segment hoặc xu hướng dài hạn, ngưỡng global dễ **bỏ sót** các biến cố có ý nghĩa theo ngữ cảnh hoặc phát báo động giả khi baseline dịch chuyển.

## 9. Loại 2: bất thường theo bối cảnh (contextual anomaly)

Giá trị được xem xét **có điều kiện** theo thông tin bối cảnh: weekday, giờ, khu vực, loại khách hàng, mùa, mức hoạt động bình thường của một nhóm hoặc giai đoạn sản phẩm.

**22/11 là Chủ nhật**. Trong fixture:

- Baseline Chủ nhật tuần 3: **79**.
- Quan sát: **124**.
- Chênh: **+45**.
- Tỷ lệ: \(45/79\approx\boxed{56{,}96\%}\).

124 **không vượt ngưỡng toàn cục 200**, thậm chí còn thấp hơn thứ Sáu 20/11 (**142**, hoàn toàn bình thường theo fixture). Nhưng **124 là cao so với mức thường thấy ở Chủ nhật**: 08/11 =69, 15/11 =76, 29/11 =83 (trong đánh giá hồi cứu).

Một chỉ báo minh họa:

\[
\mathrm{ContextResidual}_t=y_t-\widehat b_t,
\]

\[
\mathrm{ContextFlag}_t=\mathbf1(\mathrm{ContextResidual}_t\ge40).
\]

**Trong fixture**, nếu dùng baseline oracle \(b_t\), 22/11 có residual **+45**; nhưng 11/11 cũng có residual +120. Để trình bày một **nhãn ưu tiên** không trùng, bài dùng **point-priority**: các ngày vượt ngưỡng global được ưu tiên ghi `point`, sau đó mới ghi `contextual`. **Các tín hiệu gốc vẫn cần lưu** để không mất thông tin.

### 9.1. Cảnh báo theo bối cảnh không đồng nghĩa luật “Chủ nhật luôn thấp”

Nếu sản phẩm thay đổi giờ làm hoặc có một campaign thường kỳ vào Chủ nhật, mức 124 có thể trở thành bình thường. Detector phải được **recalibrate** khi cấu trúc thay đổi có bằng chứng, đồng thời tránh “học quá nhanh” từ chính sự cố mới xảy ra rồi coi sự cố là baseline.

## 10. Loại 3: bất thường tập thể (collective anomaly)

**Collective anomaly** là một tập quan sát có **cấu trúc bất thường khi xét chung**, mặc dù từng giá trị riêng lẻ có thể không nổi bật. Cấu trúc có thể là:

- Nhiều ngày **thấp hơn kỳ vọng liên tiếp**.
- Một chuỗi **tăng rồi giảm** có pattern khác chu kỳ bình thường.
- Những giao dịch có **trình tự đáng ngờ** dù số tiền đơn lẻ bình thường.
- Một burst requests **đến từ nhiều tài khoản liên hệ** với nhau.
- Một chuỗi latency bị lệch trong một cửa sổ ngắn.

Trong fixture, 23–26/11 có residual:

\[
(-25,\,-25,\,-25,\,-25).
\]

Mỗi \(|-25|\) **nhỏ hơn ngưỡng residual \(\lvert r\rvert\ge40\)**, nên **không ngày nào bị gắn là điểm dị biệt bởi ngưỡng đó**. Tuy nhiên nếu một quy tắc cảnh báo tập thể là:

> “Có **ít nhất bốn ngày liên tiếp** với residual \(r_t\le-15\)”,

thì chuỗi W4 **thỏa điều kiện**.

Mức không biến cố của bốn ngày:

\[
114+127+133+128=\boxed{502}.
\]

Observed bốn ngày:

\[
89+102+108+103=\boxed{402}.
\]

Chênh cả chuỗi:

\[
402-502=\boxed{-100},
\qquad
\frac{-100}{502}\approx\boxed{-19{,}92\%}.
\]

**Đây là bất thường của mẫu hình bốn ngày**, không phải bốn “outlier” lớn độc lập. Nguyên nhân có thể là thay đổi hành vi khách, hệ thống giảm tiếp nhận, vấn đề kinh doanh hoặc data ingestion; shape không tự chứng minh nguyên nhân.

## 11. Ba loại có thể chồng lấn; hãy đặt ưu tiên một cách tường minh

Trong lý thuyết, không có quy tắc toán học buộc:

\[
\mathrm{Point}\cap\mathrm{Contextual}=\varnothing.
\]

Ngày 11/11 **247** vừa vượt global threshold, vừa rất cao so baseline ngày thứ Tư. Nếu trình bày nhiều loại tín hiệu, có thể lưu:

| Ngày/đoạn | Global threshold | Context residual | Collective run | Nhãn ưu tiên minh họa |
| --- | --- | --- | --- | --- |
| 11/11 | **True** | **+120**, vượt +40 | Không | **Point** |
| 22/11 | False | **+45**, vượt +40 | Không | **Contextual** |
| 23–26/11 | False | **−25/ngày**, chưa tới ±40 | **4 ngày liền ≤−15** | **Collective** |

Để tính **precision/recall**, cần thống nhất: một **incident** có thể tạo **nhiều flag** và mỗi flag có thể ghi nhiều loại. Nếu không gom event IDs, một sự cố kéo dài bốn ngày có thể bị tính thành bốn “true positives” dù đội xử lý chỉ có **một incident ticket**.

## 12. Phát hiện hồi cứu và cảnh báo online khác nhau

Nếu xem cả tuần W4 sau khi kết thúc, người phân tích có thể **đánh dấu lại** cả 23–26/11 là một đoạn tập thể. Nhưng trong giám sát thực tế:

| Khi đã đóng dữ liệu tới ngày | Residual âm liên tiếp | Có đủ quy tắc bốn ngày? |
| --- | ---: | --- |
| 23/11 | 1 | Chưa |
| 24/11 | 2 | Chưa |
| 25/11 | 3 | Chưa |
| **26/11** | **4** | **Có — alert sớm nhất sau khi ngày 26/11 hoàn tất và dữ liệu đạt watermark** |
| 27/11 | 0 | Chuỗi đã kết thúc |

Nếu nguồn daily chỉ chốt vào **08:00 ngày kế**, alert online đầu tiên của quy tắc 4 ngày có thể phát **27/11/2026 08:00+07**, **không phải ngày 23/11**. Việc tô màu 23–26/11 trong báo cáo hậu kiểm là **retrospective segment attribution**, không phải bằng chứng detector cảnh báo sớm ở ngày đầu.

**Không dùng ngày 29/11 để tính baseline dự báo ngày 22/11** trong backtest, trừ khi ghi rõ đó là một phân tích hậu kiểm chứ không đánh giá năng lực phát hiện online.

## 13. Đơn vị anomaly không luôn bằng đơn vị quan sát

| Quan sát đầu vào | Tín hiệu mong muốn | Đơn vị alert nên thiết kế |
| --- | --- | --- |
| Một request event | Giá trị bất hợp lý/duplicate | `request_id`, loại lỗi |
| Requests/ngày | Spike riêng lẻ | `date × service × scope` |
| Requests/ngày và weekday | Chủ nhật lệch mức thường | `date × service × scope × context` |
| Requests/ngày nhiều ngày | Dip kéo dài | `episode_id × start/end × service` |
| Requests/giờ ở nhiều API | Sự cố liên ngành | `incident_id × impacted_scope` |
| Giao dịch khách hàng | Pattern gian lận | `account_id × ordered_sequence` |

Mỗi alert phải có **thời điểm phát hiện, phạm vi, score/độ lệch, baseline version, trạng thái dữ liệu và bằng chứng liên quan**. Khi nhóm chỉ muốn một incident ticket thay vì 4 email/ngày, phải **gộp cảnh báo theo episode**, có quy tắc reopen/resolve.

## 14. Bất thường, outlier và change point khác nhau thế nào?

**Outlier** là điểm xa phân bố theo một phép đo; có thể là dữ liệu hợp lệ. **Anomaly** là tín hiệu được coi là đáng quan tâm theo **ngữ cảnh và mục đích quản trị**. **Change point** là thời điểm cơ chế phân phối/mức/xu hướng có thể đã chuyển sang trạng thái mới. **Incident** là sự kiện vận hành có bằng chứng đã/đang xảy ra.

Ví dụ:

- 11/11: một spike rồi quay về baseline — **point candidate**.
- 22/11: một Chủ nhật cao so những Chủ nhật khác — **contextual candidate**.
- 23–26/11: một đoạn lệch liên tiếp rồi phục hồi — **collective episode**.
- Nếu sau 23/11 mức requests **thấp dai dẳng nhiều tuần**, nên xem **structural break/change point**, không cố coi đó chỉ là bốn outliers.

Một change point được xác nhận về mặt thống kê **vẫn chưa giải thích nguyên nhân**. Có thể do rollout sản phẩm, seasonality thay đổi, đối tượng khách hàng chuyển dịch hoặc pipeline đổi tracking.

## 15. Vì sao global mean dễ đánh lừa?

Tổng observed toàn kỳ **3.155** nên:

\[
\bar y_{\mathrm{global}}=3155/28
\approx\boxed{112{,}68\text{ requests/ngày}}.
\]

Nếu so mọi ngày với mean toàn kỳ, **Chủ nhật bình thường 69** trông “thấp”, còn **Chủ nhật 124** có vẻ chỉ nhỉnh hơn mean, trong khi nó khác baseline Chủ nhật gần **57%**. Ngược lại thứ Sáu 142 có thể hoàn toàn bình thường.

Global mean còn bị **spike 247 kéo lên**, làm bẩn thước tham chiếu. Vì vậy cần:

1. Định nghĩa **mức thông thường theo context**.
2. Cân nhắc **median/MAD hoặc trimmed statistics** để bớt bị point outlier kéo lệch.
3. Tách **level/trend/seasonality** trước khi đánh giá residual.
4. So cùng **product, vùng, channel và loại ngày** khi chúng quyết định baseline.
5. Ước lượng baseline **chỉ từ những thông tin có thể dùng tại alert time**, không học từ chính target tương lai.

## 16. Residual và cách diễn giải độ lớn

Với baseline dự báo \(\widehat b_t\):

\[
\boxed{r_t=y_t-\widehat b_t}.
\]

Một score dễ hiểu hơn z-score tuyệt đối khi denominator dương:

\[
\mathrm{RelativeResidual}_t
=\frac{y_t-\widehat b_t}{\widehat b_t}.
\]

Nhưng tỷ lệ trở nên **không ổn định** khi \(\widehat b_t\) gần 0; với những nhóm thưa, nên dùng absolute count thresholds, mô hình cho count data hoặc điều kiện mẫu số tối thiểu.

| Ví dụ | Observed | Baseline fixture | Residual | Relative residual |
| --- | ---: | ---: | ---: | ---: |
| **11/11 point** | 247 | 127 | **+120** | **+94,49%** |
| **22/11 contextual** | 124 | 79 | **+45** | **+56,96%** |
| **23–26/11 collective tổng** | 402 | 502 | **−100** | **−19,92%** |

Với dữ liệu thật, residual luôn gắn với **mô hình baseline và mức bất định của dự báo**; lệch +45 không tự bất thường nếu sai số dự báo Chủ nhật thường ±60.

## 17. Robust statistics: median, IQR và MAD

Các thước đo cơ bản:

**IQR**:

\[
\mathrm{IQR}=Q_{0{,}75}-Q_{0{,}25},
\]

quy tắc thường minh họa ngoài khoảng

\[
[Q_{0{,}25}-1{,}5\mathrm{IQR},
 \ Q_{0{,}75}+1{,}5\mathrm{IQR}].
\]

**Median absolute deviation (MAD)**:

\[
\mathrm{MAD}
=\mathrm{median}_i\left(\lvert x_i-\mathrm{median}(x)\rvert\right).
\]

Một *robust z-score* đôi khi viết:

\[
z_i^{\mathrm{robust}}
=0{,}6745\frac{x_i-\mathrm{median}(x)}{\mathrm{MAD}},
\]

với giả định scale phù hợp và **MAD dương**. Khi **MAD = 0**, không chia cho 0; cần fallback/regularization hoặc mô hình khác. Hệ số 0,6745 dùng để nối với độ lệch chuẩn dưới giả định chuẩn xấp xỉ, không có nghĩa mọi dữ liệu đều chuẩn.

**Điểm yếu:** dùng IQR/MAD trên **28 ngày gộp nhiều thứ** vẫn có thể trộn weekday; trước tiên cần tách context hoặc áp dụng lên **residual theo seasonal baseline**. Chỉ có **bốn Chủ nhật** cũng **không đủ** để ước lượng tail MAD của riêng Chủ nhật một cách đáng tin.

## 18. Chọn seasonal baseline thực tế

Không phải mọi trường hợp đều cần deep learning. Các lựa chọn:

1. **Seasonal naive**: dự báo cùng thứ tuần trước, phù hợp benchmark, nhưng spike tuần trước sẽ bị sao chép.
2. **Rolling median theo weekday**: ít bị spike kéo lệch hơn mean; cần đủ lịch sử của mỗi thứ và xử lý trend.
3. **STL decomposition**: tách trend/seasonality/residual khi có nhiều chu kỳ; **không thể dựa vào 28 ngày để khẳng định ổn định dài hạn**.
4. **Regression với weekday + trend + known events**: hỗ trợ giải thích nhưng phải kiểm tra đa cộng tuyến và sai số tự tương quan.
5. **Forecasting model** có holiday/exogenous features: dùng các biến **đã biết tại forecast origin**, không đưa outage tương lai vào backtest.
6. **Conditional quantiles/count distribution**: xây ngưỡng dựa trên phân phối kỳ vọng theo ngày/segment, hữu ích khi phương sai tăng theo mean.

Một detector nên có **baseline fallback đơn giản** để đối chiếu, chẳng hạn rolling median/seasonal naive, và chỉ dùng model phức tạp khi có lợi ích **ngoài mẫu, theo alert costs và detection latency**.

## 19. Khung ngưỡng phát hiện minh họa cho cả ba loại

Trong fixture dùng **baseline oracle chỉ để kiểm tra khái niệm**:

| Tầng phát hiện | Quy tắc dạy học | Đầu ra trên fixture |
| --- | --- | --- |
| **Global point** | \(y_t>200\) hoặc \(y_t<50\). | **11/11 =247**. |
| **Contextual residual** | \(r_t\ge40\), ưu tiên `point` nếu đã vượt global. | **22/11 =124**, \(r=+45\). |
| **Collective** | Bốn **ngày liền** \(r_t\le-15\). | **23–26/11**, \(r=-25\) mỗi ngày. |

**Ngưỡng được chọn để minh họa** và cố ý khớp các tín hiệu đã cài. Không được dùng kết quả phát hiện trên 28 ngày để tuyên bố mô hình có độ chính xác/recall cao. Với dữ liệu thật, phải ước lượng threshold trên train/validation ở các thời kỳ trước, kiểm tra **false alarms và missed incidents** ở holdout, ghi chính xác loại alarm.

## 20. Ngưỡng điểm và ngưỡng chuỗi không thể thay thế nhau

Giả sử detector chỉ có quy tắc \(|r_t|\ge40\):

- 11/11 **+120** → bị bắt.
- 22/11 **+45** → bị bắt, nếu có baseline theo weekday.
- 23–26/11 **−25** → **không** ngày nào bị bắt.

Nếu chỉ áp ngưỡng toàn cục \(y_t>200\) hoặc \(y_t<50\):

- Chỉ thấy **11/11**.
- Bỏ sót **Chủ nhật 22/11** và **bốn ngày giảm kéo dài**.

Nếu chỉ áp rule bốn ngày \(r_t\le-15\), có thể bỏ sót spike +120, vì nó **không thuộc chuỗi giảm**. Vì vậy pipeline thực tế có thể dùng **tầng detectors bổ sung cho nhau** rồi hợp nhất thành một cảnh báo có ngữ cảnh.

## 21. Phát hiện tập thể với cửa sổ và thống kê tích lũy

Một cách tổng quát hơn rule bốn ngày:

\[
R_{t,k}=\sum_{j=0}^{k-1}r_{t-j},
\]

trong đó \(k=4\) là cửa sổ bốn ngày. **Trong fixture**:

\[
R_{\mathrm{26/11},4}
=-25-25-25-25=\boxed{-100}.
\]

Có thể cảnh báo nếu **tổng residual ≤−80** và đủ bốn ngày liên tiếp đã mature. Nhưng kiểu cửa sổ này cũng cần kiểm tra:

- Nhiều **overlapping windows** có thể phát nhiều alert về cùng một incident.
- Một spike lớn âm trong cửa sổ khác với bốn mức giảm vừa phải; nếu muốn **tính liên tục**, cần thêm quy tắc min run length.
- Baseline có bias âm kéo dài sẽ tạo cửa sổ “bất thường” giả.
- Tự tương quan của residual làm mức hiếm của \(-100\) khác giả định bốn sai số độc lập.
- Bốn ngày ở **cuối tháng** có thể có hiệu ứng lịch/closing, cần đưa context.

Trong môi trường realtime, **EWMA/CUSUM** có thể theo dõi tích lũy lệch nhỏ; việc chọn decay/drift allowance/threshold phải **calibrate theo ARL, detection delay và chi phí false alerts** trên chuỗi đủ dài.

## 22. Bẫy trung bình toàn kỳ che mất collective dip

W3 observed **835**, W4 observed **725**, nên:

\[
725-835=\boxed{-110}.
\]

Nhưng phần này gồm:

- Baseline W4 cao hơn W3 **825−790=+35**.
- Spike contextual Chủ nhật 22/11 làm W3 tăng **+45**.
- Chuỗi tập thể W4 làm W4 thấp **−100**.

Do đó:

\[
\mathrm{W4-W3}=35-45-100=\boxed{-110}.
\]

**Không nói “collective anomaly làm mất 110 yêu cầu”** chỉ từ before/after hai tuần; biến cố tập thể được cài là **−100 so baseline cùng bối cảnh**, còn −110 trộn trend và sự kiện tuần trước. Trong thực tế, ngay cả −100 so *estimated* baseline cũng **chưa phải causal impact**.

## 23. Một sự kiện quan sát được không đồng nghĩa nguyên nhân đã xác nhận

| Phát hiện | Giả thuyết kiểm tra | Dữ liệu cần đối chiếu |
| --- | --- | --- |
| **Spike 11/11** | Marketing push, bot, replay event, đối tác mới, rollout sản phẩm. | Campaign calendar, source logs, distinct IDs, account mix, deploy changes. |
| **Chủ nhật 22/11 cao** | Event địa phương, flash sale, lịch dịch vụ thay đổi, user mix. | Ngày lễ/hoạt động đặc biệt thực tế, kênh, khách mới/cũ, exposure. |
| **Chuỗi giảm 23–26/11** | Lỗi nhận request, nguồn ETL chậm, giới hạn công suất, churn tạm thời. | Attempts vs accepted, API error rates, ingestion completeness, capacity/availability. |

**Không có log root cause thật trong fixture.** Vì vậy chỉ ghi **hypotheses**, không khẳng định “11/11 do bot” hoặc “23/11 do outage”. Một investigation cần evidence từ hệ thống liên quan; nếu không xác định được, trạng thái có thể là **`UNEXPLAINED`**.

## 24. Business impact cần phân biệt các thước đo

Nếu accepted requests giảm so baseline, chưa chắc nhu cầu thật biến mất:

~~~text
Khách muốn sử dụng dịch vụ (latent demand)
                    │
             Visits / attempts
                    │
           Server accepted requests
                    │
             Processing backlog
                    │
            Fulfilled / paid
                    │
             Net contribution
~~~

Sự cố API có thể làm **accepted** giảm nhưng **attempts** không giảm; lỗi ETL có thể chỉ làm **observed logs** thiếu; giới hạn capacity có thể làm **completed jobs** giảm dù accepted không đổi. Không lấy `delta accepted × giá bán` rồi gọi đó là doanh thu đã mất. Nếu mục tiêu ưu tiên sự cố, hãy đo thêm **khách bị ảnh hưởng, thời gian gián đoạn, backlog aging, refunds, SLA và chi phí xử lý**.

## 25. Data-quality anomaly phải được điều tra trước business anomaly

Checklist nguồn:

1. **Distinct request_id**: retry và replay không được tạo nhiều accepted requests.
2. **Event timestamp**: dùng thời điểm server acceptance thay vì browser event nếu metric quy ước thế.
3. **Timezone**: chuyển `accepted_at_utc` sang `Asia/Ho_Chi_Minh` trước `DATE`.
4. **Daily completeness**: ngày không có record là **true zero** hay **missing warehouse**?
5. **Watermark/as-of**: toàn bộ ngày đã đủ matured theo SLA nguồn chưa?
6. **Schema changes**: tên event, định nghĩa accepted và status có đổi?
7. **Scope**: region/market/service thay đổi hoặc được mapping mới?
8. **Join grain**: join log campaign/event không được nhân số requests.
9. **Data revision**: các accepted requests gửi muộn có được bổ sung sau report?
10. **Duplicate episode**: một incident gây 4 alert không thành 4 root causes.

Nếu kiểm tra thất bại, ưu tiên `QUALITY_HOLD` và điều tra nguồn, không tự trình bày các dip/spike ấy là thay đổi nhu cầu khách.

## 26. Phân khúc và nghịch lý của số tổng

Một công ty có thể có tổng requests bình thường nhưng:

- Vùng A tăng +100, vùng B giảm −100.
- Tỷ lệ lỗi của phiên bản app mới tăng dù tổng request không đổi.
- Khách lớn chuyển ngày sử dụng từ cuối tuần sang giữa tuần.
- Campaign mang khách mới nhưng người dùng trả tiền giảm.

Do đó detector nên có thể xét **service × region × channel × cohort đủ quy mô**, nhưng càng chia nhỏ thì mẫu càng ít và alert càng nhiễu. Cần:

- Ngưỡng **minimum volume/sample size** để tránh tỷ lệ 100% do một quan sát.
- Hiệu chỉnh **multiple testing** khi theo dõi hàng nghìn phân khúc.
- Kiểm tra **mix shift/Simpson's paradox**.
- Tách **anomaly of composition** (mix thay đổi) với **anomaly within segment**.
- Hạn chế truy cập dữ liệu nhạy cảm; không gắn nhãn cá nhân “gian lận” chỉ từ score bất thường.

## 27. Alert design: tín hiệu nào cần ai xử lý?

| Severity/nhóm | Ví dụ | Người đầu mối | Bước đầu |
| --- | --- | --- | --- |
| **Critical system** | Accepted requests sụt cùng error rate tăng rõ. | SRE/Operations | Kiểm tra API, availability, rollback; bảo vệ dịch vụ. |
| **Data quality** | Record count đột ngột tăng do replay, source watermark sai. | Data engineering | Pause decision downstream, dedup/đối soát. |
| **Commercial opportunity** | Chủ nhật cao bất thường cùng campaign confirmed. | Product/Marketing | Kiểm tra source, capacity, funnel quality; không tự gọi uplift. |
| **Collective degradation** | Bốn ngày thấp theo seasonal baseline. | Product/Operations/Data | Tìm thay đổi policy, outages, phân khúc ảnh hưởng. |
| **Unexplained low-severity** | Residual nhẹ, ít tác động kinh doanh. | Analyst triage | Theo dõi, gộp episode, không spam pager. |

Mỗi alert nên có **`alert_id`, `episode_id`, `detected_at`, `data_as_of`, `metric`, `scope`, `baseline_version`, `detector_version`, `score`, `severity`, `owner`, `evidence`, `status`, `resolution`**. Với alert tập thể, `episode_start` có thể là 23/11 nhưng `detected_at` **không được ghi trước ngày 26/11 được đóng và có đủ dữ liệu**.

## 28. False positive, false negative và chi phí

**False positive (FP):** detector báo động nhưng không có vấn đề đúng tiêu chuẩn nhãn; **false negative (FN):** một incident có thật bị bỏ sót. Không phải tất cả anomalies đều có cost như nhau. Ví dụ outage ảnh hưởng thanh toán nghiêm trọng hơn một spike traffic hợp lệ.

Trong **một ví dụ đánh giá hoàn toàn độc lập**, có:

- Detector phát **50 alert**.
- **12 alert** được xác nhận có vấn đề theo protocol.
- **38 alert** là false positive.
- Còn **8 sự cố** cùng phạm vi đánh giá chưa được detector bắt (false negative).

Khi đó:

\[
\mathrm{Precision}=\frac{12}{50}=\boxed{24\%},
\]

\[
\mathrm{Recall}=\frac{12}{12+8}=\boxed{60\%}.
\]

Ví dụ này **không cộng** vào 28 ngày fixture và không có nghĩa một hệ thống thật đạt các chỉ số đó. Nếu nhãn sự cố chưa đầy đủ, recall đo từ tập đã xác nhận có thể bị lệch. Ngoài precision/recall, đo **số alert/tuần, false alert per 1.000 entity-days, detection delay, episode dedup, severity-weighted misses, chi phí điều tra**.

## 29. Chọn threshold dựa trên năng lực xử lý và độ trễ

Đặt ngưỡng quá thấp: gần như ngày nào cũng cảnh báo, analyst/SRE mệt mỏi, mất cảnh giác. Quá cao: không thấy các bất thường vừa phải kéo dài.

Cách chọn có căn cứ:

1. Định nghĩa **một incident cần can thiệp** là gì và outcome được xác nhận sau bao lâu.
2. Tách alert loại **system safety**, **business triage** và **data-quality hold**.
3. Dùng chuỗi lịch sử đủ dài, chia train/validation theo **thời gian**.
4. Tối ưu kết hợp **precision/recall, alert volume, time-to-detect và expected cost**.
5. Đặt **cooldown, grouping, suppression** để không tạo nhiều ticket cho cùng đợt.
6. Chọn **threshold theo segment/context** nếu phương sai/volume khác nhau, nhưng giữ khả năng giải thích.
7. Thiết lập **escalation path và SLA xử lý alert**, không chỉ gửi email.
8. Đánh giá lại khi drift, thay schema, kênh hoặc business policy thay đổi.

Ngưỡng **200/50, +40 và bốn ngày ≤−15** trong bài chỉ là **dụng cụ học tập**; không phải tiêu chuẩn áp cho doanh nghiệp khác.

## 30. Backtesting theo thời gian và nguy cơ nhìn trước

Để đánh giá detector thật, cần phân biệt **phát hiện online** với **mô tả hồi cứu**:

| Thành phần | Online tại ngày \(t\) | Hậu kiểm sau kỳ |
| --- | --- | --- |
| **Baseline** | Ước lượng từ dữ liệu và calendar **đã biết trước \(t\)**. | Có thể xây baseline mới, nhưng phải ghi là model sau kỳ. |
| **Dữ liệu ngày \(t\)** | Chỉ sử dụng khi đạt watermark/maturity. | Có thể dùng bản actual chốt cuối cùng. |
| **Threshold** | Phiên bản đã chọn trước khi nhìn outcome. | Có thể phân tích độ nhạy ngưỡng, không coi là online result. |
| **Collective alert** | Chỉ sau khi tích lũy đủ số ngày/điểm. | Có thể đánh dấu lại toàn bộ đoạn đã phát hiện. |
| **Root-cause label** | Có thể chưa rõ hoặc đang điều tra. | Có thêm incident reports/campaign logs sau này. |
| **Đánh giá** | Detection delay, false alerts, severity, actionability. | Thêm điều tra nguyên nhân, phân tích model improvement. |

Một quy trình backtest tối thiểu:

1. Chọn nhiều **forecast/detection origins** ở các tuần/tháng trước, không random shuffle ngày.
2. Với mỗi origin, lấy **data vintage**, `model_version` và `event_calendar_version` biết tại đó.
3. Fit baseline trên train trước origin; tạo threshold bằng calibration window **không chồng target tương lai**.
4. Chạy detection **tuần tự** từng ngày đúng với thời gian completeness và state của run detector.
5. Ghi `detected_at`, `episode_start`, `alert_type`, `severity` và trigger rule ở thời điểm thật có thể phát.
6. Chờ nhãn incident được xác nhận, gắn protocol và deadline đánh giá.
7. Báo metrics **tách point/contextual/collective**, không gộp ba nhóm vào một con số “accuracy”.
8. So với baseline **global/static threshold** để biết hệ thống phức tạp có thực sự thêm giá trị.

**Không lấy cả 28 ngày fixture để học ngưỡng rồi báo kết quả trên chính 28 ngày đó là precision/recall ngoài mẫu.** Threshold đã được chọn nhằm bắt đúng ba cấu trúc được cài sẵn, nên số hit là phép kiểm lý thuyết chứ chưa đánh giá tính tổng quát.

## 31. Drift, thay đổi cơ chế và cập nhật detector

Một dịch vụ có thể đổi mức bình thường vì:

- Mở thêm thị trường, có khách hàng lớn mới hoạt động.
- Giá hoặc quy định tiếp nhận thay đổi.
- Hành vi người dùng chuyển từ ngày thường sang cuối tuần.
- Version sản phẩm đổi funnel hoặc event instrumentation.
- Traffic tăng trưởng có mùa vụ năm/chương trình dài hạn.

**Data drift** là phân bố biến đầu vào thay đổi; **concept drift** là quan hệ giữa đầu vào và target/nhãn thay đổi; **instrumentation drift** là cơ chế đo thay đổi. Một chuỗi tăng sau ra mắt thị trường mới có thể cần **recalibrate baseline** thay vì gắn cờ “bất thường” mãi.

Nhưng cũng không được **cập nhật baseline tức thì theo chính dữ liệu bất thường**, vì detector sẽ nhanh chóng học rằng sự cố đang diễn ra là bình thường. Cần **quy tắc giữ/loại các ngày incident confirmed, retraining cadence, monitoring độ lệch baseline, human review và fallback**. Khi có structural change đã xác nhận, ghi version và lý do đổi rule; không chỉnh lại lịch sử để backtest trước đây có vẻ đúng hơn.

### 31.1. Hai thước đo chất lượng cần song hành

- **Detection quality:** bắt đúng loại sự cố, độ trễ chấp nhận được, số alert không quá tải.
- **Business decision quality:** phản ứng có thực sự giảm downtime, lost requests, backlog hoặc chi phí so quy trình cũ không?

Detector có precision cao nhưng phát sau 10 ngày có thể **ít ích lợi vận hành** hơn một detector sớm hơn một chút với số FP kiểm soát được. Quyết định cần **định lượng chi phí từng loại sai sót**.

## 32. Python: tạo fixture 28 ngày tự chứa

Các khối Python tiếp theo dùng `pandas` và `NumPy`, có thể chạy **theo thứ tự trong cùng một notebook** nếu môi trường được cài đặt. Đây là **code minh họa, chưa được thực thi trong quá trình biên soạn bài**. Các cột có chữ `fixture` và `planted` là **tham số dạy học**; **không được giả định chúng có trong hệ thống thật**.

~~~python
import numpy as np
import pandas as pd

TZ = "Asia/Ho_Chi_Minh"
AS_OF = pd.Timestamp("2026-12-02T12:00:00+07:00")
days = pd.date_range(
    "2026-11-02", periods=28, freq="D", tz=TZ
)
weekday_base = np.array([100, 110, 120, 110, 130, 80, 70])
noise_by_week = np.array([
    [0, 3, -2, 2, -3, 1, -1],
    [-2, 1, 2, -1, 1, -2, 1],
    [2, -2, 1, -3, 2, 1, -1],
    [-1, 2, -2, 3, -1, 1, -2],
])
assert np.all(noise_by_week.sum(axis=1) == 0)

daily = pd.DataFrame({
    "local_date": days,
    "week_idx": np.repeat(np.arange(4), 7),
    "weekday": [d.weekday() for d in days],
    "fixture_noise": noise_by_week.flatten(),
})
daily["fixture_baseline"] = (
    weekday_base[daily["weekday"].to_numpy()]
    + 5 * daily["week_idx"].to_numpy()
    + daily["fixture_noise"].to_numpy()
)

# Chỉ biết trước vì người viết chủ động CÀI các anomalies.
planted_shocks = {
    "2026-11-11": +120,
    "2026-11-22": +45,
    "2026-11-23": -25,
    "2026-11-24": -25,
    "2026-11-25": -25,
    "2026-11-26": -25,
}
date_keys = daily["local_date"].dt.strftime("%Y-%m-%d")
daily["planted_delta"] = (
    date_keys.map(planted_shocks).fillna(0).astype(int)
)
daily["observed_requests"] = (
    daily["fixture_baseline"] + daily["planted_delta"]
)
daily["fixture_residual"] = (
    daily["observed_requests"] - daily["fixture_baseline"]
)

assert len(daily) == 28
assert daily["local_date"].is_unique
assert (daily["observed_requests"] >= 0).all()
assert int(daily["fixture_baseline"].sum()) == 3_090
assert int(daily["planted_delta"].sum()) == 65
assert int(daily["observed_requests"].sum()) == 3_155
assert daily.groupby("week_idx")["observed_requests"].sum().tolist() == [
    720, 875, 835, 725
]
~~~

**Trong thực tế**, chỉ có `observed_requests` và những features thực sự biết tại thời điểm dự báo; để tính residual phải sinh một cột `estimated_baseline_asof` từ mô hình **fit trước alert time**. `fixture_baseline` **không phải** đầu ra một quy trình dự báo đã kiểm định.

## 33. Python: phát hiện point và contextual, lưu cả hai flags

~~~python
# Ngưỡng minh họa cho fixture; chưa được hiệu chỉnh ngoài mẫu.
GLOBAL_UPPER = 200
GLOBAL_LOWER = 50
CONTEXT_UPPER_RESIDUAL = 40

daily["point_flag"] = (
    daily["observed_requests"].gt(GLOBAL_UPPER)
    | daily["observed_requests"].lt(GLOBAL_LOWER)
)
daily["context_signal"] = (
    daily["fixture_residual"] >= CONTEXT_UPPER_RESIDUAL
)
# Dùng point-priority chỉ cho cột báo cáo; không xóa signal gốc.
daily["context_only_flag"] = (
    daily["context_signal"] & ~daily["point_flag"]
)

point_days = daily.loc[
    daily["point_flag"], "local_date"
].dt.strftime("%Y-%m-%d").tolist()
context_days = daily.loc[
    daily["context_only_flag"], "local_date"
].dt.strftime("%Y-%m-%d").tolist()

assert point_days == ["2026-11-11"]
assert context_days == ["2026-11-22"]
assert daily["context_signal"].sum() == 2

point = daily.loc[
    daily["local_date"] == pd.Timestamp(
        "2026-11-11T00:00:00+07:00"
    )
].iloc[0]
context = daily.loc[
    daily["local_date"] == pd.Timestamp(
        "2026-11-22T00:00:00+07:00"
    )
].iloc[0]
assert (point["fixture_baseline"], point["observed_requests"]) == (
    127, 247
)
assert (context["fixture_baseline"], context["observed_requests"]) == (
    79, 124
)
assert np.isclose(120 / 127, 0.9448818897637795)
assert np.isclose(45 / 79, 0.569620253164557)
~~~

Trong code, `context_signal` bắt cả ngày point vì cùng là **residual dương**. Một hệ thống có thể giữ **đa nhãn** hoặc đặt `priority_label` để đưa việc tới đúng nhóm; không ngụy tạo ba tập flag rời nhau khi định nghĩa gốc có giao.

### 33.1. Minh họa baseline Chủ nhật chỉ từ quá khứ

Trong fixture, trước 22/11 chỉ có **hai Chủ nhật quan sát**: **08/11 =69** và **15/11 =76**. Median thô là:

\[
\mathrm{median}(69,76)=\boxed{72{,}5}.
\]

Nếu so 22/11 với median thô này:

\[
124-72{,}5=\boxed{+51{,}5}.
\]

Điều đó cho tín hiệu cần xem, nhưng **hai điểm là quá ít** để biết độ phân tán, xu hướng và mức false positive. Việc dùng 29/11 =83 để lập baseline rồi *tuyên bố đã phát hiện online 22/11* là **leakage**; chỉ được dùng ngày 29 trong phân tích hồi cứu hoặc forecast origin sau đó.

## 34. Python: phát hiện collective run và thời gian alert online

~~~python
LOW_RESIDUAL_CUTOFF = -15
MIN_RUN_DAYS = 4
is_low = daily["fixture_residual"].le(LOW_RESIDUAL_CUTOFF)

# Hindsight: chỉ đánh dấu toàn bộ episode sau khi biết tất cả ngày.
run_group = is_low.ne(
    is_low.shift(fill_value=False)
).cumsum()
daily["episode_size_hindsight"] = (
    is_low.astype(int).groupby(run_group).transform("sum")
)
daily["collective_episode_hindsight"] = (
    is_low & daily["episode_size_hindsight"].ge(MIN_RUN_DAYS)
)

# Online: số ngày âm liên tiếp tính tới HIỆN TẠI, không nhìn sau.
run_lengths = []
streak = 0
for flag in is_low.tolist():
    streak = streak + 1 if flag else 0
    run_lengths.append(streak)
daily["negative_run_asof_day"] = run_lengths
daily["collective_alert_online"] = (
    daily["negative_run_asof_day"].ge(MIN_RUN_DAYS)
)

episode_dates = daily.loc[
    daily["collective_episode_hindsight"], "local_date"
].dt.strftime("%Y-%m-%d").tolist()
alert_dates = daily.loc[
    daily["collective_alert_online"], "local_date"
].dt.strftime("%Y-%m-%d").tolist()
assert episode_dates == [
    "2026-11-23", "2026-11-24",
    "2026-11-25", "2026-11-26"
]
assert alert_dates == ["2026-11-26"]
assert daily.loc[
    daily["collective_episode_hindsight"],
    "fixture_residual"
].tolist() == [-25, -25, -25, -25]

collective = daily.loc[
    daily["collective_episode_hindsight"]
]
assert int(collective["fixture_baseline"].sum()) == 502
assert int(collective["observed_requests"].sum()) == 402
assert int(collective["fixture_residual"].sum()) == -100
assert np.isclose(-100 / 502, -0.199203187250996)
~~~

`episode_size_hindsight` sử dụng cả chuỗi nên **không phải feature được phép dùng tại ngày 23–25 để báo online**. `negative_run_asof_day` mới là trạng thái có thể cập nhật mỗi ngày. Nếu dữ liệu bị **thiếu ngày 24/11**, phải reset run hoặc đánh dấu `QUALITY_HOLD`, không nối ngày 23 và ngày 25 như hai ngày liên tiếp chỉ vì bảng không có dòng ngày 24.

## 35. Python: gộp nhãn ưu tiên và kiểm tra summary

~~~python
daily["priority_label"] = np.select(
    [
        daily["point_flag"],
        daily["collective_episode_hindsight"],
        daily["context_only_flag"],
    ],
    ["point", "collective", "contextual"],
    default="normal",
)
label_counts = daily["priority_label"].value_counts()
assert int(label_counts["point"]) == 1
assert int(label_counts["contextual"]) == 1
assert int(label_counts["collective"]) == 4
assert int(label_counts["normal"]) == 22

by_week = daily.groupby("week_idx").agg(
    fixture_baseline=("fixture_baseline", "sum"),
    planted_delta=("planted_delta", "sum"),
    observed=("observed_requests", "sum"),
)
assert by_week["fixture_baseline"].tolist() == [
    720, 755, 790, 825
]
assert by_week["planted_delta"].tolist() == [
    0, 120, 45, -100
]
assert by_week["observed"].tolist() == [
    720, 875, 835, 725
]
assert (
    by_week["fixture_baseline"] + by_week["planted_delta"]
    == by_week["observed"]
).all()

# Kiểm tra continuity: đủ đúng 28 ngày địa phương.
expected_days = pd.date_range(
    "2026-11-02", periods=28, freq="D", tz=TZ
)
assert daily["local_date"].tolist() == list(expected_days)
assert int(daily["observed_requests"].sum()) == 3_155
print(by_week)
print(daily.loc[
    daily["priority_label"] != "normal",
    ["local_date", "observed_requests",
     "fixture_residual", "priority_label",
     "collective_alert_online"]
])
~~~

Trong production, các câu `assert` về **3.090 baseline** hoặc **đúng 6 ngày được cài** là kiểm thử fixture, **không phải điều kiện cần áp vào dữ liệu tương lai**. Điều cần giữ là kiểm tra grain, completeness, metric units, numerical sanity và không có leakage.

## 36. SQL: tổng hợp requests theo ngày mà không biến missing thành zero

Giả sử `requests_canonical` đã có một request record duy nhất hợp lệ với `request_id`, `service_id`, `accepted_at_utc`, `posted_at` và `quality_status`; các nguồn khác cần mapping chuẩn tương ứng. Query PostgreSQL:

~~~sql
-- Daily accepted requests, tại snapshot sau kỳ để hậu kiểm.
WITH params AS (
    SELECT TIMESTAMPTZ '2026-12-02 12:00:00+07' AS as_of
),
calendar AS (
    SELECT x::date AS local_date
    FROM generate_series(
        DATE '2026-11-02',
        DATE '2026-11-29',
        INTERVAL '1 day'
    ) AS x
),
daily_requests AS (
    SELECT
        (r.accepted_at_utc AT TIME ZONE
            'Asia/Ho_Chi_Minh')::date AS local_date,
        COUNT(DISTINCT r.request_id)::bigint AS observed_requests
    FROM requests_canonical AS r
    CROSS JOIN params AS p
    WHERE r.service_id = 'S'
      AND r.accepted_at_utc >=
          TIMESTAMPTZ '2026-11-02 00:00:00+07'
      AND r.accepted_at_utc <
          TIMESTAMPTZ '2026-11-30 00:00:00+07'
      AND r.posted_at <= p.as_of
      AND r.quality_status = 'PASS'
    GROUP BY 1
)
SELECT
    c.local_date,
    d.observed_requests
FROM calendar c
LEFT JOIN daily_requests d
    ON c.local_date = d.local_date
ORDER BY c.local_date;
~~~

Query **giữ NULL** ở ngày không có request record, thay vì tự `COALESCE` thành 0. Chỉ sau khi `source_day_completeness` xác nhận **TRUE_ZERO** hoặc **FINAL** mới được gán 0 cho một ngày hợp lệ. Nếu không làm bước này, một ingestion outage có thể bị gắn nhãn **collective demand decline** giả. Dữ liệu thật cũng phải kiểm tra lại distinct request semantics giữa kênh.

## 37. SQL: dùng feature baseline đúng phiên bản và phát hiện run online

Giả sử `daily_anomaly_feature_vintages` đã được tính **đúng một dòng/`issue_id × local_date × service_id`**, chứa `observed_requests`, `expected_requests` (baseline **được mô hình dự báo từ thời điểm trước target**), `feature_quality_status`, và có `issue_id` để giữ version. Đây **không phải oracle baseline của fixture**.

Với một `issue_id` được khóa, query minh họa các ngày residual ≤−15 và streak liên tiếp trong PostgreSQL:

~~~sql
-- Feature table phải đã qua QA, đủ calendar, không dùng future outcome.
WITH features AS (
    SELECT
        f.local_date,
        f.observed_requests,
        f.expected_requests,
        f.observed_requests - f.expected_requests AS residual,
        CASE WHEN f.observed_requests - f.expected_requests <= -15
             THEN 1 ELSE 0 END AS is_low
    FROM daily_anomaly_feature_vintages f
    WHERE f.issue_id = 'daily_issue_demo'
      AND f.service_id = 'S'
      AND f.local_date BETWEEN
          DATE '2026-11-02' AND DATE '2026-11-29'
      AND f.feature_quality_status = 'FINAL'
),
islands AS (
    SELECT
        f.*,
        f.local_date - (
            ROW_NUMBER() OVER (
                PARTITION BY f.is_low
                ORDER BY f.local_date
            )
        )::integer AS run_key
    FROM features f
),
streaks AS (
    SELECT
        i.*,
        CASE WHEN i.is_low = 1
             THEN ROW_NUMBER() OVER (
                 PARTITION BY i.is_low, i.run_key
                 ORDER BY i.local_date
             )
             ELSE 0 END AS streak_to_date
    FROM islands i
)
SELECT
    local_date,
    observed_requests,
    expected_requests,
    residual,
    streak_to_date
FROM streaks
WHERE is_low = 1
  AND streak_to_date >= 4
ORDER BY local_date;
~~~

**Giải thích:** khi các ngày `is_low=1` liên tiếp, hiệu giữa `local_date` và thứ tự dòng trong **chính nhóm `is_low=1`** giữ nguyên, tạo `run_key`; các nhóm khác nhau hoặc ngày bị gián đoạn sẽ đổi khóa. `streak_to_date` tăng trong từng chuỗi; với fixture, **chỉ ngày 26/11** đạt 4. **Lưu ý**: query này dùng một bảng đã chứa **feature đủ maturity và baseline không leakage**; khi triển khai stream, detector phải cập nhật trạng thái theo từng ngày vừa đóng. Cần bổ sung **calendar completeness**, uniqueness và trạng thái issue để tránh việc feature thiếu bị hiểu là không có anomaly.

### 37.1. Vì sao không được join event table rồi SUM request?

Nếu một ngày vừa có campaign vừa có deploy, bảng sự kiện có **hai hàng**. JOIN trực tiếp một hàng daily `observed_requests=100` với hai hàng ấy rồi SUM sẽ thành **200**. Hãy gộp flags về **một hàng/ngày/scope** trước:

~~~sql
-- PostgreSQL: calendar label để điều tra, KHÔNG kết luận nguyên nhân.
WITH event_flags AS (
    SELECT
        e.local_date,
        MAX(CASE WHEN e.event_type = 'campaign'
                 THEN 1 ELSE 0 END) AS has_campaign,
        MAX(CASE WHEN e.event_type = 'deployment'
                 THEN 1 ELSE 0 END) AS has_deployment,
        MAX(CASE WHEN e.event_type = 'incident'
                 THEN 1 ELSE 0 END) AS has_incident,
        COUNT(DISTINCT e.event_id) AS n_events
    FROM verified_event_day_facts e
    WHERE e.service_id = 'S'
      AND e.local_date BETWEEN
          DATE '2026-11-02' AND DATE '2026-11-29'
      AND e.posted_at <=
          TIMESTAMPTZ '2026-12-02 12:00:00+07'
    GROUP BY e.local_date
)
SELECT
    d.local_date, d.observed_requests,
    COALESCE(f.has_campaign, 0) AS has_campaign,
    COALESCE(f.has_deployment, 0) AS has_deployment,
    COALESCE(f.has_incident, 0) AS has_incident,
    COALESCE(f.n_events, 0) AS n_events
FROM daily_accepted_requests_final d
LEFT JOIN event_flags f
    ON d.local_date = f.local_date
WHERE d.service_id = 'S'
  AND d.local_date BETWEEN
      DATE '2026-11-02' AND DATE '2026-11-29'
ORDER BY d.local_date;
~~~

Trong production, `daily_accepted_requests_final` phải đã có **một dòng duy nhất/ngày/scope** hoặc JOIN sẽ còn trùng. Một flag sự kiện trùng ngày chỉ là **đầu mối điều tra**, không phải chứng cứ causal; để đo incrementality cần thiết kế đối chứng, không gán mọi residual cho sự kiện.

## 38. Bảng đối chiếu thuật toán: dùng gì cho mục tiêu nào?

| Phương pháp | Bắt tốt | Đầu vào tối thiểu | Giới hạn cần kiểm tra |
| --- | --- | --- | --- |
| **Global hard threshold** | Spike/vi phạm ngưỡng vật lý. | Giá trị \(y_t\), bounds. | Bỏ sót contextual/collective, nhạy trend. |
| **Robust IQR/MAD** | Điểm cực trị so phân bố. | Nhiều mẫu ổn định, có đủ biến thiên. | Seasonality, MAD=0, nhiễu theo quy mô. |
| **Seasonal residual detector** | Điểm khác weekday/hour/segment. | Baseline fit as-of, event calendar. | Lệch do baseline misspecification. |
| **Rolling sum/mean residual** | Đoạn tăng/giảm vừa phải. | Chuỗi liên tục, cửa sổ và cutoff. | Chọn \(k\) tùy tiện, overlapping alerts. |
| **Run-length rule** | Nhiều điểm lệch cùng chiều. | Residual sign/cutoff; daily completeness. | Alert delay, không thấy các pattern không đơn điệu. |
| **EWMA/CUSUM** | Thay đổi nhỏ nhưng kéo dài. | Baseline, scale/variance, calibration. | Tự tương quan, thay đổi cơ chế. |
| **Change point detector** | Structural break/regime shift. | Chuỗi đủ dài, mô hình trạng thái. | Không tự tìm được nguyên nhân. |
| **Multivariate/sequence model** | Pattern nhiều metrics/đối tượng liên hệ. | Features liên quan, đủ lịch sử. | Khó giải thích, nhạy data drift/leakage. |

**Lựa chọn theo câu hỏi:** nếu mục tiêu là không bỏ qua sự cố API trong 5 phút thì daily count detector không đáp ứng, dù có điểm số tốt. Nếu mục tiêu là nhận biết một tuần conversion giảm nhẹ mà kéo dài, nhìn threshold trên một ngày riêng lẻ có thể không đủ.

## 39. Mẫu báo cáo/anomaly triage

Một báo cáo quản lý có thể ghi:

| Thuộc tính | Kết quả theo fixture |
| --- | --- |
| **Khoảng quan sát** | 02–29/11/2026, 28 ngày `Asia/Ho_Chi_Minh`. |
| **Metric** | Distinct accepted requests/ngày, dịch vụ S. |
| **Observed total** | **3.155**, baseline mô phỏng **3.090**. |
| **Point candidate** | 11/11 quan sát **247**, baseline fixture 127, delta **+120**. |
| **Contextual candidate** | Chủ nhật 22/11 quan sát **124**, baseline fixture 79, delta **+45**. |
| **Collective episode** | 23–26/11, bốn residual **−25**, tổng **−100**. |
| **Online detection rule** | Ngày 26/11 là ngày thứ tư; alert có thể phát **sáng 27/11** nếu data maturity đạt. |
| **Data quality** | Fixture đầy đủ; production phải xác nhận accepted event, dedup, completeness và timezone. |
| **Cause status** | **Chưa xác nhận**; cần campaign, operations, SRE và ingestion logs. |
| **Next step** | Điều tra điểm theo từng loại; không gán nguyên nhân khi chưa có evidence. |

### 39.1. Ví dụ đoạn báo cáo có thể gửi người quản lý

> “Trong 28 ngày giả định 02–29/11/2026, dịch vụ S có **3.155 yêu cầu tiếp nhận thành công**, so với **3.090** của mô hình nền được cài trong fixture. Detector toàn cục đánh dấu **11/11 =247** là point anomaly, còn kiểm tra theo bối cảnh ngày Chủ nhật cho thấy **22/11 =124** cao hơn baseline **79**. Chuỗi **23–26/11** có bốn ngày liên tiếp thấp hơn mức nền **25 yêu cầu/ngày**, tổng chênh **−100**, dù không ngày nào vượt ngưỡng residual ±40. Nếu dữ liệu mỗi ngày chỉ hoàn tất lúc 08:00 ngày kế, quy tắc bốn ngày phát alert sớm nhất **27/11 08:00**, không phải ngay ngày 23/11. Những nhãn trên chỉ thể hiện hình dạng tín hiệu trong dữ liệu mô phỏng, **chưa xác định nguyên nhân**, và cần kiểm tra logs, lịch sự kiện, nguồn dữ liệu cùng ảnh hưởng tới attempts/SLA. Trước triển khai detector thật, cần baseline fit theo thời gian, backtest alert cost/latency và bộ quy tắc triage có owner.”

## 40. Checklist triển khai detector phục vụ quyết định

| Lớp kiểm tra | PASS khi |
| --- | --- |
| **Metric contract** | Unit, grain, thời điểm acceptance, distinct request ID và scope cố định. |
| **Calendar** | Đủ từng ngày theo timezone, true zero khác missing. |
| **Vintage/as-of** | Baseline và threshold chỉ dùng dữ liệu có thể biết lúc issue, source đạt watermark. |
| **Baseline** | Có weekday/seasonality, trend và biết những event đã công bố. |
| **Thresholds** | Chọn trên dữ liệu quá khứ và tối ưu cost/latency, có fallback nếu variance=0. |
| **Signal taxonomy** | Point/contextual/collective có định nghĩa rõ, multi-label được bảo toàn. |
| **Episode grouping** | Một đợt không sinh nhiều root-cause tickets; lưu start và detected_at riêng. |
| **Validation** | Rolling-origin, precision/recall, false-alert volume, detection delay by type. |
| **Root cause** | Có trạng thái confirmed/suspected/unexplained và evidence/owner. |
| **Safety & fairness** | Không tự kết luận gian lận của cá nhân từ score, review phù hợp và giới hạn truy cập. |
| **Business impact** | Đối soát attempts, accepted, completed, SLA và cost, không gọi residual là revenue lost. |
| **Governance** | Lưu code/model version, training cutoff, threshold revision, alert status/feedback. |

## 41. Những lỗi diễn giải thường gặp

1. **Gọi mọi điểm xa trung bình là lỗi dữ liệu** rồi xóa mà không điều tra.
2. **Dùng global threshold duy nhất** và bỏ qua seasonality/weekday.
3. **Coi 124 vào Chủ nhật là bình thường vì dưới 200**, không so bối cảnh.
4. **Coi bốn residual −25 là không đáng kể** vì không vượt ngưỡng ±40.
5. **Gọi bất thường tập thể là bốn outliers độc lập** và tạo bốn ticket trùng nhau.
6. **Ghi detected_at=23/11 cho rule 4 ngày**, nhìn trước tới 26/11.
7. **Gắn nhãn point và contextual thành các loại tuyệt đối không giao nhau**, bỏ mất signal.
8. **Dùng cả ngày 29/11 để phát cảnh báo “online” cho 22/11**.
9. **Lấy fixture baseline oracle trong production**, giả vờ biết counterfactual.
10. **Đặt ngưỡng sau khi nhìn anomaly rồi gọi backtest ngoài mẫu**, overfitting.
11. **Dùng mean toàn kỳ trộn Chủ nhật với thứ Sáu** để tính z-score.
12. **Không kiểm tra MAD=0**, chia cho zero/score vô hạn.
13. **Dùng rolling window trùng nhau** và tính mỗi window là một independent incident.
14. **Không tính autocorrelation**, đặt ngưỡng run quá nhạy.
15. **Nhầm structural change kéo dài với một lỗi ngẫu nhiên** và không cập nhật baseline sau xác nhận.
16. **Bỏ qua calendar events/giờ mở**, gán biến động hợp lệ thành fraud.
17. **COALESCE ngày thiếu dữ liệu thành 0**, tạo collective dip giả.
18. **JOIN nhiều event facts vào một ngày rồi SUM request**, tạo spike giả.
19. **Đánh đồng accepted requests giảm với latent demand giảm**, bỏ attempts/errors.
20. **Lấy chênh W4−W3 =−110 để kết luận sự cố giảm 110**, bỏ baseline +35 và contextual +45 W3.
21. **Gọi +120 là incremental campaign uplift**, chưa có đối chứng nhân quả.
22. **Làm ngơ segment mix**, giữ global total ổn dù một vùng có sự cố lớn.
23. **Chọn ngưỡng chỉ tối đa recall**, khiến triage team quá tải FP.
24. **Chỉ báo “accuracy” tổng**, không theo loại signal/episode/latency.
25. **Dùng nhãn nghi gian lận để tự động xử phạt khách hàng**, không có bằng chứng/quy trình review.
26. **Không lưu `alert_id`, `episode_id`, baseline/threshold version** để truy xuất quyết định.

## 42. Bài tập vận dụng

**Bài 1–17** chỉ dùng fixture **28 ngày 02–29/11/2026**, baseline theo thứ \([100,110,120,110,130,80,70]\), trend **+5 mỗi ngày cho mỗi tuần tiếp theo**, nhiễu từng tuần có tổng 0, điểm **11/11 +120**, Chủ nhật **22/11 +45**, chuỗi **23–26/11 −25/ngày**, mọi ngày khác delta 0. **Bài 18–20** là tình huống/thiết kế độc lập; không cộng các số khác vào fixture. Hãy giải thích cả **ngưỡng, đơn vị, thời điểm phát hiện và giới hạn kết luận**.

1. Định nghĩa **point, contextual, collective anomaly**. Một điểm có thể đồng thời là point và contextual không?
2. Nêu metric, grain, timezone, kỳ quan sát và snapshot as-of của fixture. Vì sao phải dedup `request_id`?
3. Tính tổng weekday baseline tuần 1 và mức baseline W2/W3/W4 từ trend +5 requests/ngày mỗi tuần.
4. Tính baseline cả 28 ngày và delta ròng từ ba nhóm anomalies, suy ra observed toàn kỳ.
5. Tính observed ngày 11/11 từ baseline 127 và delta +120, tính phần trăm vượt baseline và kiểu anomaly.
6. Với global point rule \(y>200\) hoặc \(y<50\), những ngày nào trong fixture bị phát hiện? Có ngày dưới 50 không?
7. Tính baseline, observed, delta tuyệt đối/tương đối của Chủ nhật 22/11. Vì sao global rule bỏ sót?
8. Dùng các Chủ nhật **08/11=69** và **15/11=76**, tính median trước 22/11. Nếu observed 22/11=124, chênh là bao nhiêu? Median này đã đủ đáng tin chưa?
9. Liệt kê residual của **23–26/11**, so với ngưỡng \(|r|\ge40\) và rule bốn ngày \(r\le-15\).
10. Tính tổng baseline và observed bốn ngày 23–26/11, chênh tuyệt đối và tương đối.
11. Giả sử mỗi ngày chỉ finalized **08:00 hôm sau**, rule bốn ngày có thể cảnh báo sớm nhất lúc nào? Có thể dán nhãn hồi cứu ngày bắt đầu là khi nào?
12. Tính observed W1/W2/W3/W4 và kiểm tra tổng 3.155.
13. Tính W4−W3 và phân rã thay đổi baseline trend, contextual anomaly của W3 và collective anomaly của W4. Vì sao không thể gọi −110 là toàn bộ tác động của collective?
14. Tính global mean requests/ngày của 28 ngày. Giải thích vì sao không dùng mean này làm mốc duy nhất cho mọi thứ.
15. Với `context_signal` là residual≥40 và `point_flag` là global vượt 200/dưới 50, có bao nhiêu ngày thuộc context signal? Bao nhiêu thuộc context-only khi ưu tiên point?
16. Nếu warehouse thiếu ngày 24/11, có được COALESCE=0 hoặc nối 23 và 25 thành hai ngày liên tiếp không? Nêu cách QA đúng.
17. Viết ba giả thuyết nguyên nhân có thể kiểm tra cho từng kiểu anomaly, chỉ ra nguồn dữ liệu xác minh, không tuyên bố causal.
18. **Tình huống độc lập:** detector phát **50 alert**, trong đó **12** được xác nhận có vấn đề; còn **8 vấn đề thực** không bị phát hiện. Tính precision, recall và số FP.
19. **Tình huống độc lập:** một ngày có 100 accepted requests và **2 event rows**, JOIN rồi SUM requests ra bao nhiêu nếu không aggregate event trước? Nêu cách sửa.
20. Viết báo cáo 5–7 câu cho quản lý: ngày/đoạn bất thường, số liệu, signal taxonomy, earliest alert time, root-cause uncertainty, checklist dữ liệu và bước tiếp theo.

### Tự đối chiếu

1. **Point**: một giá trị cực trị (11/11=247). **Contextual**: một giá trị lệch so phân bố có điều kiện (22/11 Chủ nhật 124 vs 79). **Collective**: một chuỗi có cấu trúc chung (23–26/11 residual −25 liên tục). **Có**, point có thể đồng thời khác contextual; nhãn ưu tiên chỉ là quy tắc báo cáo.
2. **Distinct accepted requests/ngày**, dịch vụ S và market đã khóa, timezone **Asia/Ho_Chi_Minh**, kỳ `[02/11/2026,30/11/2026)`, hậu kiểm `as_of=02/12/2026 12:00+07`. Dedup tránh retry hoặc event replay tạo spike giả.
3. Weekday base \(100+110+120+110+130+80+70=\boxed{720}\). W2 \(720+7\times5=\boxed{755}\); W3 \(720+7\times10=\boxed{790}\); W4 \(720+7\times15=\boxed{825}\).
4. Tổng baseline \(720+755+790+825=\boxed{3090}\). Delta \(120+45-4\times25=\boxed{+65}\). Observed \(3090+65=\boxed{3155}\).
5. \(127+120=\boxed{247}\) requests, residual **+120**, tỷ lệ \(120/127\approx\boxed{94,49\%}\). Đây là **point anomaly candidate** theo ngưỡng toàn cục; không xác nhận nguyên nhân.
6. Chỉ **11/11=247** vượt 200; **không có ngày nào dưới 50**. Ngưỡng global bỏ sót 22/11 và tập thể 23–26/11.
7. Chủ nhật 22/11 baseline **79**, observed **124**, residual \(\boxed{+45}\), phần trăm \(45/79\approx\boxed{56,96\%}\). Vì 124 nằm trong [50,200] toàn cục nhưng khác mức Chủ nhật bình thường.
8. Median \((69+76)/2=\boxed{72,5}\). Chênh \(124-72,5=\boxed{51,5}\). **Chưa**, hai Chủ nhật trước quá ít để ước lượng tail, trend và false-positive rate; không dùng 29/11 khi muốn backtest online 22/11.
9. Residual \([-25,-25,-25,-25]\); từng \(|r|=25<40\) nên **không** qua ngưỡng điểm contextual ±40, nhưng đủ **bốn ngày liên tục \(r\le-15\)** nên thuộc collective episode.
10. Baseline \(114+127+133+128=\boxed{502}\). Observed \(89+102+108+103=\boxed{402}\). Residual \(\boxed{-100}\), tỷ lệ \(-100/502\approx\boxed{-19,92\%}\).
11. Nếu ngày 26/11 finalized lúc 08:00 **27/11/2026**, rule cần đủ bốn ngày mới phát được **27/11 08:00+07**. Báo cáo hậu kiểm có thể dán `episode_start=23/11`, nhưng không đặt `detected_at=23/11`.
12. W1 **720**, W2 **875**, W3 **835**, W4 **725**, tổng \(720+875+835+725=\boxed{3155}\).
13. \(725-835=\boxed{-110}\). Baseline tăng \(825-790=+35\), contextual chỉ W3 **+45** nên khi so tuần sau đóng góp **−45**, collective W4 **−100**: \(+35-45-100=\boxed{-110}\). Mức −110 là **before/after hỗn hợp**, không phải riêng chênh collective −100, càng chưa là causal effect.
14. \(\bar y=3155/28\approx\boxed{112,68}\) requests/ngày. Thứ Sáu bình thường cao hơn Chủ nhật; global mean trộn weekday/trend và bị spike 247 kéo lên, nên không phản ánh đúng từng context.
15. `context_signal` residual≥40 có **2 ngày**: 11/11 (+120) và 22/11 (+45). `context_only` sau `~point_flag` còn **1 ngày 22/11**. Lưu cả hai flags để phân biệt tín hiệu và nhãn ưu tiên.
16. **Không** được coi missing là true zero hoặc nối hai ngày có khoảng trống như liên tiếp. Cần daily calendar đủ 28 ngày, source completeness/posted watermark, status `MISSING/FINAL`, giữ hoặc tạm dừng detector cho tới khi dữ liệu đạt chất lượng; khi khôi phục phải tính lại episode với chronology đúng.
17. Ví dụ: **point 11/11** có thể do CRM push, bot hoặc ETL replay → kiểm tra campaign IDs, log, distinct request IDs. **Contextual 22/11** có thể do chương trình cuối tuần/đổi giờ mở → xem marketing calendar, segment mix, lịch hoạt động. **Collective 23–26/11** có thể do API errors, thay funnel hoặc warehouse delay → đối chiếu attempts, accepted, error rates, deployment history, source watermark. Chỉ ghi **giả thuyết**, không kết luận nguyên nhân nếu thiếu evidence.
18. TP **12**, FP \(50-12=\boxed{38}\), FN **8**. Precision \(12/50=\boxed{24\%}\), recall \(12/(12+8)=\boxed{60\%}\). Đây là bài độc lập và giả định incident labels đã đủ.
19. JOIN một hàng **100** với hai event rows tạo hai hàng **100**; SUM sai thành \(\boxed{200}\). Aggregate event flags về **một row/ngày/scope** trước khi JOIN với daily accepted count, dùng `COUNT(DISTINCT event_id)` cho số event nếu cần.
20. Ví dụ: “Trong 28 ngày 02–29/11/2026, dịch vụ S có **3.155 yêu cầu nhận thành công**, so baseline mô phỏng **3.090**. Detector point phát **11/11=247**, cao hơn baseline **127** là 120. Chủ nhật **22/11=124** cao hơn mức Chủ nhật kỳ vọng **79** là 45 dù không vượt global threshold. Giai đoạn **23–26/11** có **bốn residual −25 liên tiếp**, tổng thấp hơn baseline **100 yêu cầu**, đủ rule tập thể; nếu ngày chỉ đóng lúc 08:00 hôm sau thì alert sớm nhất **27/11 08:00**. Các dấu hiệu chưa chỉ ra nguyên nhân, nên cần kiểm tra **dedup, timezone, completeness, attempts/errors, calendar/deploy logs** trước khi quy trách nhiệm hoặc ước lượng tổn thất. Đề nghị lưu `detected_at`, `episode_start`, baseline version, triage owner và backtest false-alert/detection-delay trước triển khai.”

## Ghi nhớ

**Bất thường điểm** nổi bật ở **một giá trị**; **bất thường theo bối cảnh** chỉ rõ khi so với đúng **thứ, giờ, nhóm, giai đoạn**; **bất thường tập thể** nằm ở **cấu trúc của một đoạn** dù từng điểm không cực trị. Với fixture 28 ngày, baseline giả định **3.090**, observed **3.155**: điểm **11/11=247** lệch **+120**, Chủ nhật **22/11=124** lệch **+45** so mức Chủ nhật **79**, còn bốn ngày **23–26/11** lệch **−25/ngày**, tổng **−100**. Global threshold **>200/<50** chỉ bắt điểm 11/11; contextual residual và rule chuỗi bổ sung khả năng phát hiện. **Không nhầm hồi cứu với cảnh báo online**: quy tắc bốn ngày chỉ đủ tín hiệu sau khi ngày 26/11 đóng, có thể phát **sáng 27/11**. Các `planted_delta` và `fixture_baseline` trong bài là **ground truth do tác giả dựng**, không có sẵn trong dữ liệu thật; detector thật phải **ước lượng baseline đúng as-of, kiểm tra dữ liệu đầy đủ, chống leakage, đo false positive/false negative và latency, điều tra nguyên nhân bằng evidence**. Một anomaly **không đồng nghĩa lỗi, gian lận, causal effect hoặc doanh thu mất**, và một bộ phát hiện chỉ có giá trị khi dẫn đến **quyết định/điều tra phù hợp với chi phí và rủi ro**.

