# Phân tích hiệu quả theo chiến dịch và phân khúc khi cơ cấu khách hàng thay đổi

## Mục tiêu học tập

Trong chương **Hiệu quả kênh marketing** của module **DATA_ANALYTICS**, một con số tổng hợp như conversion rate (CVR), customer acquisition cost (CAC), doanh thu trên mỗi lượt truy cập hay contribution sau quảng cáo có thể thay đổi rất mạnh **chỉ vì tỷ trọng các loại khách hàng thay đổi**, ngay cả khi hiệu quả thực sự **trong từng nhóm** không đổi.

Ví dụ: chiến dịch A có tỷ lệ chuyển đổi **cao hơn chiến dịch B ở cả hai phân khúc**, nhưng nếu A thu hút chủ yếu một nhóm vốn ít chuyển đổi và B chủ yếu một nhóm vốn chuyển đổi cao, **CVR gộp của A có thể thấp hơn B**. Đây là một biểu hiện của **Simpson's paradox** và vấn đề **composition/mix effect**, không nhất thiết là bug.

Bài học này trả lời câu hỏi:

> **Khi hai chiến dịch thu hút cơ cấu khách hàng khác nhau, làm sao tách hiệu quả trong từng phân khúc khỏi ảnh hưởng của tỷ trọng phân khúc, rồi chuyển kết quả thành quyết định marketing có căn cứ?**

Sau bài, bạn có thể:

1. Chốt **đơn vị đo, thời điểm, attribution window, phân khúc được xác định trước campaign**, quy tắc dedup và mẫu số đủ điều kiện.
2. Tính **click-to-acquisition CVR**, **CPC**, **CAC**, **gross contribution** và **contribution sau media spend** ở cấp campaign × segment.
3. Phát hiện trường hợp **đảo chiều thứ hạng khi gộp nhóm**.
4. Phân tích vì sao trung bình tỷ lệ theo nhóm **không có trọng số** khác với tỷ lệ trên toàn bộ lượt tiếp cận.
5. **Chuẩn hóa** hiệu quả hai chiến dịch theo **cùng một cơ cấu khách hàng mục tiêu**, phân biệt **tỷ lệ giả định đã chuẩn hóa** với **outcome đã quan sát thực tế**.
6. Phân rã chênh lệch tỷ lệ gộp thành **within-segment rate effect** và **segment mix effect** bằng phép phân rã đối xứng chính xác.
7. Kiểm tra hiệu quả tài chính khi hai nhóm khác nhau ở **chi phí tiếp cận và giá trị mỗi khách được thu hút**.
8. Tránh nhầm **attributed conversions** với **incremental conversions** do chiến dịch gây ra; biết khi nào cần thử nghiệm holdout.
9. Thực hành **Python/pandas, SQL và base R**, có đối soát số học, phương pháp kiểm tra nguồn dữ liệu, bài tập và lời giải.
10. Đưa ra **khuyến nghị kinh doanh có căn cứ**, không quyết định ngân sách chỉ dựa trên một thứ hạng CVR tổng.

> **Toàn bộ chiến dịch, đối tượng, số lượt, chi phí và tiền tệ trong ví dụ là giả lập.** Không có dữ liệu quảng cáo thật nào được truy xuất. Những khác biệt mô tả giữa chiến dịch **không tự chứng minh quan hệ nhân quả**, vì lựa chọn kênh, audience targeting, thời điểm và attribution có thể khác nhau.

## 1. Vì sao cơ cấu khách hàng làm dashboard “đổi kết luận”?

Giả sử một nền tảng cho thuê chạy hai chiến dịch:

- **A — Tiếp cận rộng:** quảng cáo tìm khách mới ở nhiều nhu cầu sử dụng.
- **B — Nhắm đối tượng tổ chức:** nhắm nhiều tới nhóm có nhu cầu đặt thuê thường xuyên.

Có hai phân khúc **được xác định trước khi tiếp xúc chiến dịch**:

- **Cá nhân** (`Ca_nhan`).
- **Tổ chức** (`To_chuc`).

Trên mỗi nhóm, A có thể cải thiện thông điệp và làm tăng tỷ lệ chuyển đổi **so với B**. Nhưng B dành nhiều traffic vào nhóm Tổ chức vốn có xác suất chuyển đổi cao hơn. Nếu chỉ đọc **CVR gộp**, người quản lý có thể xếp nhầm chiến dịch.

Trước khi tính, hãy phân biệt ba cấp:

| Cấp so sánh | Câu hỏi | Đơn vị |
| --- | --- | --- |
| **Within segment** | Trong cùng nhóm khách, A và B đạt CVR bao nhiêu? | Conversion / eligible click của từng nhóm |
| **Observed overall** | Trong cơ cấu traffic thực tế của từng chiến dịch, tỷ lệ gộp là bao nhiêu? | Tổng conversions / tổng eligible clicks |
| **Standardized mix** | Nếu hai chiến dịch nhận **cùng cơ cấu khách mục tiêu**, tỷ lệ dự kiến khác thế nào? | Tổng có trọng số chung của CVR từng nhóm |

Ba cấp có ý nghĩa khác nhau. **CVR gộp đúng về mặt phép đếm** vẫn có thể dẫn tới **so sánh không tương đồng** do mix.

### 1.1. Chọn segment trước khi quan sát outcome

Nếu gọi “nhóm chất lượng cao” là **những người đã chuyển đổi** rồi so CVR của nhóm, ta đã sử dụng outcome để chia nhóm và khiến kết quả vô nghĩa.

Trong bài, phân khúc là **loại khách được xác định trước exposure**, không dựa vào việc click, mua hay đăng ký thành công. Trong thực tế, phân loại có thể đến từ firmographic được phép sử dụng, business/account type đã xác thực, hoặc dữ liệu pre-treatment hợp lệ. Nếu chỉ biết segment **sau** khi khách đăng ký, ta không tự động có thể chia denominator của người chưa chuyển đổi theo segment đó; cần xây data contract bổ sung, đánh dấu unknown và kiểm tra selection bias.

### 1.2. Campaign không nhất thiết là randomization arm

Hai chiến dịch A và B có thể được thuật toán phân phối quảng cáo tới hai audience khác nhau. Cho dù A có CVR cao hơn trong từng segment, đó vẫn là **chênh lệch quan sát**, không tự chứng minh việc chuyển một người từ B sang A sẽ làm họ có khả năng chuyển đổi cao hơn.

Người dùng có thể nhìn thấy cả hai chiến dịch, kênh có thể tranh nhau credit, ngân sách ảnh hưởng giá đấu thầu, và conversion có thể xảy ra sau nhiều điểm chạm. Bài sẽ tách **phép phân tích mô tả** khỏi **đánh giá tăng thêm (incrementality)**.

## 2. Định nghĩa chỉ số và ranh giới dữ liệu

### 2.1. Đơn vị của ví dụ giả lập

- **Cửa sổ tiếp cận:** toàn bộ tháng **11/2026 theo UTC**.
- **Observation unit:** một `qualified_prospect_click_id` duy nhất, thuộc đúng **một campaign và một segment**.
- **Population:** mỗi click giả lập thuộc **một prospect độc lập**, không có nhiều click từ cùng một prospect, không có trùng người giữa A và B. Giả định này chỉ để phép tính minh bạch.
- **Outcome:** prospect tạo **một tài khoản khách mới đủ điều kiện**, có attribution theo chính sách mô phỏng, trong cửa sổ **7 ngày sau click**.
- **Maturity:** snapshot **08/12/2026 00:00 UTC**, toàn bộ lượt click của tháng 11 đã có đủ attribution 7 ngày và nguồn được giả định hoàn tất. Click vào cuối 30/11 cần được quan sát đến hết 07/12; snapshot ở đầu 08/12 đáp ứng điều kiện thời gian trong mô phỏng.
- **Chi phí media:** cost per eligible click, được ghi nhận theo click, không nhân lại khi có conversion.
- **Doanh thu/giá trị:** contribution trực tiếp tạo ra **trong 30 ngày sau acquisition**, **trước media spend**, được giả lập như một **giá trị đã có đủ follow-up ở một báo cáo bổ sung sau 31/12/2026**.

**Hai snapshot khác nhau:** phần CVR/CPC/CAC của click tháng 11 có thể chốt ngày **08/12**, nhưng phần **contribution 30 ngày sau acquisition** chưa mature với người đăng ký muộn. Để báo chi tiêu và contribution trong cùng bảng tài chính, ví dụ đặt snapshot tài chính muộn hơn: **15/01/2027 00:00 UTC** với dữ liệu hoàn tất. Không ghi gross contribution 30 ngày là kết quả đã biết tại 08/12.

> Tất cả số tổng hợp ở bài dùng một **cohort click tháng 11**. Khi ghi financial results, hiểu rằng đã chờ đủ thời gian hoàn tất outcome sau conversion. Không cộng clicks mới của tháng 12 vào cohort này.

### 2.2. Metric contract

Với campaign \(c\), segment \(s\):

- \(n_{cs}\): số qualified prospect clicks hợp lệ, distinct.
- \(y_{cs}\): số account mới đủ điều kiện được atrib cho các click tương ứng; tối đa một account/click trong mô phỏng.
- \(S_{cs}\): media spend, đơn vị **triệu VND (m VND)**.
- \(G_{cs}\): 30-day gross contribution **trước media spend**, tổng theo converted accounts; các direct/service costs liên quan đã được trừ trong gross contribution theo hợp đồng giả lập.
- \(w_{cs}=n_{cs}/\sum_s n_{cs}\): **traffic share** của segment trong campaign.

Các tỷ lệ:

\[
\boxed{\mathrm{CVR}_{cs}=\frac{y_{cs}}{n_{cs}}}
\]

\[
\boxed{\mathrm{CPC}_{cs}=\frac{S_{cs}}{n_{cs}}}
\qquad
\boxed{\mathrm{CAC}_{cs}=\frac{S_{cs}}{y_{cs}}}
\]

\[
\boxed{
\mathrm{GrossContributionPerClick}_{cs}
=\frac{G_{cs}}{n_{cs}}
}
\]

\[
\boxed{
\mathrm{NetContributionPerClick}_{cs}
=\frac{G_{cs}-S_{cs}}{n_{cs}}.
}
\]

Trong bài, “CAC” là **media-only attributed CAC cho cohort click**: chưa bao gồm agency fee, sales, chi phí thương hiệu hoặc các chi phí acquisition khác. Không đổi nhãn thành **fully loaded CAC**.

Nếu \(y_{cs}=0\), CAC không xác định; không đặt bằng 0 rồi bảo chiến dịch rất tiết kiệm. Các tỷ lệ account **được gán attribution** cũng không tự bằng **incremental acquired customers**.

## 3. Bộ dữ liệu giả lập: hai chiến dịch × hai phân khúc

Mọi tiền trong bảng theo **triệu VND**. CPC của Cá nhân là **0,020 triệu = 20.000 VND/click**; Tổ chức là **0,060 triệu = 60.000 VND/click**.

| Chiến dịch | Segment | Eligible clicks \(n\) | New accounts \(y\) | CPC (m VND) | Media spend (m VND) | Gross CM/acquired account (m VND) |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| **A** | Cá nhân | **800** | **80** | **0,020** | **16** | **0,30** |
| **A** | Tổ chức | **200** | **60** | **0,060** | **12** | **1,00** |
| **B** | Cá nhân | **200** | **16** | **0,020** | **4** | **0,30** |
| **B** | Tổ chức | **800** | **224** | **0,060** | **48** | **1,00** |
| **Tổng** | | **2.000** | **380** | — | **80** | — |

Kiểm tra tiền:

\[
S_{A,CN}=800\times0{,}020=16,\qquad
S_{A,TC}=200\times0{,}060=12.
\]

\[
S_{B,CN}=200\times0{,}020=4,\qquad
S_{B,TC}=800\times0{,}060=48.
\]

Như vậy:

- A: **1.000 clicks, 140 acquired, 28 triệu VND spend**.
- B: **1.000 clicks, 240 acquired, 52 triệu VND spend**.
- Tổng: **2.000 clicks, 380 acquired, 80 triệu VND spend**.

**Giả lập được cố ý xây dựng để tạo hiện tượng đảo chiều thứ hạng.** Không có giả định rằng thị trường thật luôn có CVR tổ chức cao hơn CVR cá nhân, hoặc CPC thật là các giá trị này.

### 3.1. Phân khúc có cơ cấu click rất khác nhau

| Campaign | Cá nhân | Tổ chức |
| --- | ---: | ---: |
| **A** | \(800/1000=\) **80%** | \(200/1000=\) **20%** |
| **B** | \(200/1000=\) **20%** | \(800/1000=\) **80%** |

Vì Tổ chức có CVR nền trong ví dụ cao hơn, B có lợi thế về **cơ cấu traffic** khi đọc CVR gộp.

## 4. Simpson's paradox: A tốt hơn trong mỗi nhóm, B cao hơn khi gộp

Tính CVR trong từng ô:

| Segment | CVR A | CVR B | Chênh **A−B** |
| --- | ---: | ---: | ---: |
| **Cá nhân** | \(80/800=\) **10%** | \(16/200=\) **8%** | **+2 pp** |
| **Tổ chức** | \(60/200=\) **30%** | \(224/800=\) **28%** | **+2 pp** |

**A cao hơn B ở cả hai nhóm**, với chênh lệch **+2 điểm phần trăm**.

Nhưng gộp campaign:

\[
\mathrm{CVR}_A=\frac{80+60}{800+200}
=\frac{140}{1000}=\boxed{14\%}.
\]

\[
\mathrm{CVR}_B=\frac{16+224}{200+800}
=\frac{240}{1000}=\boxed{24\%}.
\]

Vậy:

\[
\boxed{\mathrm{CVR}_A-\mathrm{CVR}_B=-10\text{ pp}.}
\]

**Đảo chiều thứ hạng:** A có CVR cao hơn B trong **cả hai segment**, nhưng CVR gộp của A lại thấp hơn B **10 pp**. Đây là một dạng Simpson's paradox do **mẫu số không có cùng cơ cấu**.

### 4.1. Không phải phép cộng nào cũng hợp lệ

Sai:

\[
\frac{10\%+30\%}{2}=20\%
\]

rồi gọi là **observed CVR của A**. A có **800 clicks Cá nhân và 200 clicks Tổ chức**, nên trọng số phải là **80%/20%**:

\[
0{,}8(10\%)+0{,}2(30\%)
=8\%+6\%=\boxed{14\%}.
\]

B có trọng số **20%/80%**:

\[
0{,}2(8\%)+0{,}8(28\%)
=1{,}6\%+22{,}4\%=\boxed{24\%}.
\]

Trung bình không trọng số **có thể** được dùng như tỷ lệ **chuẩn hóa 50/50** khi có lý do rõ, nhưng không được trình bày thành observed total.

### 4.2. B có thực sự “hiệu quả hơn” không?

Còn tùy **mục tiêu**:

- Nếu hỏi “campaign nào đã tạo **nhiều acquired accounts hơn** trong cohort?” → B: **240 so với 140**, với spend lớn hơn.
- Nếu hỏi “campaign nào có **observed CVR cao hơn** trong cơ cấu traffic riêng?” → B: **24% so với 14%**.
- Nếu hỏi “trong **cùng segment**, observed CVR campaign nào cao hơn?” → A ở cả hai.
- Nếu hỏi “ở **cùng cơ cấu traffic**, campaign nào có expected CVR cao hơn?” → cần **chuẩn hóa**, A hơn B trong ví dụ.
- Nếu hỏi “campaign nào **gây ra** thêm nhiều account hoặc contribution nếu chuyển ngân sách?” → **chưa thể kết luận** từ bảng quan sát này.

Không có một ranking duy nhất đúng cho mọi quyết định.

## 5. Python: tái tạo bảng và đối soát mọi tổng

Code dưới đây dùng pandas/NumPy, không cần file ngoài. Có đúng **bốn dòng grain campaign×segment**, nên không xảy ra ngẫu nhiên.

~~~python
import numpy as np
import pandas as pd

cells = pd.DataFrame([
    {"campaign":"A", "segment":"Ca_nhan",
     "clicks":800, "acquired":80,
     "cpc_m":0.020, "gross_cm_per_acquired_m":0.30},
    {"campaign":"A", "segment":"To_chuc",
     "clicks":200, "acquired":60,
     "cpc_m":0.060, "gross_cm_per_acquired_m":1.00},
    {"campaign":"B", "segment":"Ca_nhan",
     "clicks":200, "acquired":16,
     "cpc_m":0.020, "gross_cm_per_acquired_m":0.30},
    {"campaign":"B", "segment":"To_chuc",
     "clicks":800, "acquired":224,
     "cpc_m":0.060, "gross_cm_per_acquired_m":1.00},
])

assert cells[["campaign","segment"]].duplicated().sum()==0
assert (cells["clicks"]>0).all()
assert (cells["acquired"]<=cells["clicks"]).all()
assert (cells["acquired"]>=0).all()

cells["spend_m"] = cells["clicks"]*cells["cpc_m"]
cells["gross_cm_m"] = (
    cells["acquired"]*cells["gross_cm_per_acquired_m"]
)
cells["net_cm_after_media_m"] = (
    cells["gross_cm_m"]-cells["spend_m"]
)

cells["cvr"] = cells["acquired"]/cells["clicks"]
cells["cac_m"] = cells["spend_m"]/cells["acquired"]
cells["net_cm_per_click_m"] = (
    cells["net_cm_after_media_m"]/cells["clicks"]
)

assert cells["clicks"].sum()==2000
assert cells["acquired"].sum()==380
assert np.isclose(cells["spend_m"].sum(),80.0)
assert np.isclose(cells["gross_cm_m"].sum(),312.8)
assert np.isclose(cells["net_cm_after_media_m"].sum(),232.8)

print(cells.round(4).to_string(index=False))
~~~

### 5.1. Đọc kết quả theo campaign

~~~python
campaigns = (
    cells.groupby("campaign",as_index=False)
    .agg(
        clicks=("clicks","sum"),
        acquired=("acquired","sum"),
        spend_m=("spend_m","sum"),
        gross_cm_m=("gross_cm_m","sum"),
        net_cm_after_media_m=("net_cm_after_media_m","sum"),
    )
    .set_index("campaign")
)

campaigns["observed_cvr"] = (
    campaigns["acquired"]/campaigns["clicks"]
)
campaigns["media_cac_m"] = (
    campaigns["spend_m"]/campaigns["acquired"]
)
campaigns["net_cm_per_click_m"] = (
    campaigns["net_cm_after_media_m"]/campaigns["clicks"]
)

assert np.isclose(campaigns.loc["A","observed_cvr"],0.14)
assert np.isclose(campaigns.loc["B","observed_cvr"],0.24)
assert np.isclose(campaigns.loc["A","media_cac_m"],0.20)
assert np.isclose(campaigns.loc["B","media_cac_m"],52/240)

print(campaigns.round(5))
~~~

Khi triển khai thực, không tạo trực tiếp một dòng per prospect nếu **prospect và acquisition attribution chưa dedup**. Bài dùng bảng tổng bốn ô chỉ để minh họa logic. Các phần sau sẽ chỉ rõ cách xây bảng cell từ nguồn an toàn.

## 6. Chuẩn hóa theo cùng một cơ cấu khách hàng

### 6.1. Chọn target population trước khi so sánh

Nếu định hướng của doanh nghiệp là phục vụ **50% Cá nhân, 50% Tổ chức** trong đợt tiếp theo, dùng trọng số **chung**:

\[
q_{CN}=0{,}5,\qquad q_{TC}=0{,}5.
\]

Tỷ lệ chuẩn hóa:

\[
\boxed{R^{std}_c=\sum_s q_s R_{cs}}.
\]

Trong ví dụ:

\[
R^{std}_A
=0{,}5(0{,}10)+0{,}5(0{,}30)
=\boxed{20\%}.
\]

\[
R^{std}_B
=0{,}5(0{,}08)+0{,}5(0{,}28)
=\boxed{18\%}.
\]

**Cùng mix 50/50, A cao hơn B 2 pp.** Thứ hạng đảo so với observed overall, vì chúng ta đang trả lời **câu hỏi khác**.

### 6.2. Standardized rate không phải số conversion đã quan sát

Giả sử một **kịch bản giả định** có 1.000 qualified clicks **cho mỗi campaign** và **500 clicks/segment**.

- A dự kiến \(500\times10\%+500\times30\%=50+150=\boxed{200}\) accounts.
- B dự kiến \(500\times8\%+500\times28\%=40+140=\boxed{180}\) accounts.

Đây là **giá trị kỳ vọng theo các rate quan sát**, giả định rate mỗi segment vẫn phù hợp và được mang sang target mix. Không gọi “A đã thu hút 200 accounts” ở dữ liệu thật; A chỉ **quan sát 140** ở mix 80/20.

### 6.3. Nếu target mix khác 50/50?

Ví dụ target **70% Cá nhân, 30% Tổ chức**:

\[
R^{std}_{A,70/30}=0{,}7(0{,}10)+0{,}3(0{,}30)
=\boxed{16\%}.
\]

\[
R^{std}_{B,70/30}=0{,}7(0{,}08)+0{,}3(0{,}28)
=\boxed{14\%}.
\]

Chênh vẫn **+2 pp** vì hai rate trong từng segment đều chênh +2 pp, bất kể trọng số không âm tổng bằng 1. Đây là tính chất **đặc biệt của bảng giả lập**, không phải luật áp dụng cho mọi campaign.

### 6.4. Khi nào không được chuẩn hóa một cách máy móc?

Direct standardization cần:

- Target mix có **ý nghĩa quyết định** và được định nghĩa trước.
- Có dữ liệu trong **từng ô campaign×segment** tương ứng; không dự đoán một ô không hề có exposure nếu thiếu mô hình và giả định.
- Segment được xác định **trước exposure**.
- Outcome, thời gian, nguồn tracking, bid environment đủ tương đồng để đem rate mỗi segment sang target.
- Chấp nhận độ bất định khi ô sample nhỏ, đặc biệt nếu target đặt trọng số lớn cho một ô chỉ vài chục lượt.

**Nếu A không thể tiếp cận Tổ chức hoặc B không thể tiếp cận Cá nhân**, việc gán trọng số positive tới ô thiếu dữ liệu vi phạm **common support/positivity**. Không tự bịa CVR của ô đó. Có thể giới hạn target population vào vùng overlap, dùng mô hình dự báo có kiểm định hoặc thử nghiệm bổ sung.

## 7. Python: tính standardized CVR và target mix

~~~python
import numpy as np
import pandas as pd

segment_order = ["Ca_nhan","To_chuc"]
campaign_order = ["A","B"]

rates = (
    cells.pivot(
        index="segment",columns="campaign",values="cvr"
    )
    .reindex(index=segment_order,columns=campaign_order)
)

clicks = (
    cells.pivot(
        index="segment",columns="campaign",values="clicks"
    )
    .reindex(index=segment_order,columns=campaign_order)
)

observed_weights = clicks.div(clicks.sum(axis=0),axis=1)

q_50 = pd.Series(
    {"Ca_nhan":0.50,"To_chuc":0.50}
)
q_70 = pd.Series(
    {"Ca_nhan":0.70,"To_chuc":0.30}
)

std_50 = rates.mul(q_50,axis=0).sum(axis=0)
std_70 = rates.mul(q_70,axis=0).sum(axis=0)

assert np.allclose(rates["A"],[0.10,0.30])
assert np.allclose(rates["B"],[0.08,0.28])
assert np.allclose(observed_weights["A"],[0.8,0.2])
assert np.allclose(observed_weights["B"],[0.2,0.8])

assert np.isclose(std_50["A"],0.20)
assert np.isclose(std_50["B"],0.18)
assert np.isclose(std_70["A"],0.16)
assert np.isclose(std_70["B"],0.14)

print("Observed weights:",observed_weights)
print("Std 50/50:",std_50)
print("Std 70/30:",std_70)
~~~

### 7.1. Dùng mix gốc của A và của B cho hai chuẩn hóa là sai so sánh

Nếu chuẩn hóa A bằng 80/20 và B bằng 20/80, ta chỉ **tính lại hai số observed**, không giải quyết khác biệt thành phần.

Phải dùng **cùng một vector \(q_s\)** cho cả hai campaign khi muốn so dưới cùng population.

### 7.2. Target weights có thể từ đâu?

- Mix dự kiến khi triển khai trong quý tới, theo kế hoạch kinh doanh có bằng chứng.
- Mix của **toàn thị trường đủ điều kiện** nếu đo market-wide effectiveness.
- Mix của một **reference cohort cố định** để giám sát theo thời gian.
- Một mix chuẩn 50/50 được gắn nhãn là **phân tích độ nhạy**, không phải forecast population nếu tỷ trọng thật khác 50/50.

Không chọn target mix **sau khi xem kết quả** chỉ để làm campaign ưa thích có thứ hạng đẹp hơn.

## 8. Phân rã chính xác: within-segment effect và composition effect

Việc gọi chung “Simpson's paradox” giúp nhận biết vấn đề, nhưng để ra quyết định cần lượng hóa **bao nhiêu phần do rate trong nhóm** và **bao nhiêu phần do mix**.

### 8.1. Định nghĩa

Gọi:

\[
R_A=\sum_s w_{As}r_{As},\qquad
R_B=\sum_s w_{Bs}r_{Bs},
\]

với \(r_{cs}=\mathrm{CVR}_{cs}\).

Một cách phân rã **đối xứng và cộng chính xác**:

\[
\boxed{
R_A-R_B=
\underbrace{\sum_s\frac{w_{As}+w_{Bs}}{2}
(r_{As}-r_{Bs})}_{\text{within-segment rate effect}}
+
\underbrace{\sum_s(w_{As}-w_{Bs})
\frac{r_{As}+r_{Bs}}{2}}_{\text{mix effect}}.
}
\]

Đây là một **đẳng thức số học**, tương tự phân rã Kitagawa, không tự là ước lượng tác động nhân quả. Với nhiều kỳ hoặc nhiều biến tương tác, chọn decomposition cần nêu **reference weights và policy**.

### 8.2. Tính từng thành phần

Trọng số A/B:

\[
w_A=(0{,}8,0{,}2),\qquad w_B=(0{,}2,0{,}8).
\]

Trọng số trung bình:

\[
\overline w=(0{,}5,0{,}5).
\]

Rate trung bình theo segment:

\[
\overline r_{CN}=\frac{0{,}10+0{,}08}{2}=0{,}09,
\]

\[
\overline r_{TC}=\frac{0{,}30+0{,}28}{2}=0{,}29.
\]

**Rate effect:**

\[
\sum_s\overline w_s(r_{As}-r_{Bs})
=0{,}5(0{,}02)+0{,}5(0{,}02)
=\boxed{+0{,}02=+2\text{ pp}}.
\]

**Mix effect:**

\[
(0{,}8-0{,}2)(0{,}09)
+(0{,}2-0{,}8)(0{,}29)
\]

\[
=0{,}054-0{,}174
=\boxed{-0{,}12=-12\text{ pp}}.
\]

**Đối soát:**

\[
\boxed{R_A-R_B=+2-12=-10\text{ pp}}.
\]

| Thành phần chênh CVR A−B | Giá trị |
| --- | ---: |
| Within-segment rate effect | **+2 pp** |
| Composition/mix effect | **−12 pp** |
| **Observed overall difference** | **−10 pp** |

Diễn giải cẩn thận: A có CVR **quan sát tốt hơn trong hai nhóm** (+2 pp theo cách phân rã), nhưng mix 80% Cá nhân của A so với 80% Tổ chức của B kéo **chênh lệch tổng** xuống thêm 12 pp. Điều này **không** nói điều gì sẽ xảy ra nếu chủ động chuyển ngân sách, vì bid price, saturation và khách ở rìa có thể thay đổi.

### 8.3. Phân rã không phải kiểm định thống kê

Đẳng thức đúng với các tổng đã quan sát. Trong dữ liệu thật, các cell rates là **ước lượng có sai số**, và thiếu sự tương đồng về targeting/placement/seasonality có thể khiến “within-segment rate effect” vẫn chứa confounding.

Không gọi +2 pp là **tác động nhân quả của campaign A** nếu không có thiết kế nhận dạng tương ứng.

## 9. Python: phân rã đối xứng và QA tổng cộng

~~~python
import numpy as np
import pandas as pd

w_a = observed_weights["A"]
w_b = observed_weights["B"]
r_a = rates["A"]
r_b = rates["B"]

rate_component = (
    ((w_a+w_b)/2)*(r_a-r_b)
).sum()

mix_component = (
    (w_a-w_b)*((r_a+r_b)/2)
).sum()

observed_diff = (
    campaigns.loc["A","observed_cvr"]
    - campaigns.loc["B","observed_cvr"]
)

assert np.isclose(rate_component,0.02)
assert np.isclose(mix_component,-0.12)
assert np.isclose(observed_diff,-0.10)
assert np.isclose(
    rate_component+mix_component,observed_diff
)

print({
    "within_rate_effect_pp":100*rate_component,
    "mix_effect_pp":100*mix_component,
    "observed_gap_pp":100*observed_diff,
})
~~~

### 9.1. Nếu số nhóm lớn hơn hai

Công thức vẫn áp dụng khi phân khúc là một phân hoạch **đầy đủ, loại trừ nhau**, từng trọng số theo campaign cộng bằng 1 và các cell rates có thể ước lượng.

Nếu có khách `segment_unknown`, phải quyết định có **giữ nhóm unknown riêng** hay thay đổi population; không loại silently những clicks không biết segment rồi gọi tỷ lệ còn lại là overall trên mọi khách.

Nếu segment definitions thay đổi qua phiên bản, decomposition có thể phân tích **một thước đo không còn so sánh được**. Cần thống nhất version.

## 10. Cơ cấu thay đổi theo thời gian: tăng CVR gộp không chắc là sản phẩm tốt lên

Dùng **một kịch bản độc lập để hiểu biến động mix**, không thêm dữ liệu này vào 2.000 clicks quan sát.

Giả sử campaign A **giữ nguyên CVR mỗi segment**:

- Cá nhân 10%.
- Tổ chức 30%.

Chỉ đổi cơ cấu:

| Kỳ giả định | Share Cá nhân | Share Tổ chức | Overall CVR kỳ vọng |
| --- | ---: | ---: | ---: |
| Kỳ 0 | **80%** | **20%** | \(0,8(10\%)+0,2(30\%)=\) **14%** |
| Kỳ 1 | **20%** | **80%** | \(0,2(10\%)+0,8(30\%)=\) **26%** |

Chênh **+12 pp** trong expected overall CVR dù **các within-segment rates hoàn toàn không đổi**.

**Kết luận đúng:** nếu traffic chuyển từ Cá nhân sang Tổ chức, CVR tổng có thể tăng do composition. Không được báo “creative mới giúp CVR tăng 12 pp” nếu chưa tách mix và các thay đổi khác.

### 10.1. Làm thế nào để giám sát hiệu quả chiến dịch qua các tháng?

- Cố định **định nghĩa qualified click và conversion**, attribution policy.
- Kiểm tra các cohort đã đủ conversion window trước khi chốt.
- Theo dõi **segment share theo kỳ**.
- Báo **within-segment CVR** và **standardized CVR dùng cùng target mix cố định**.
- So **CPC và spend** vì đấu giá media có thể thay đổi theo tháng.
- Theo dõi segment mới/unknown và phần traffic không thể phân loại.
- Dùng decomposition để giải thích **gap observed**, nhưng không gán causal effect nếu còn changes in ad auctions, audience selection, pricing và seasonality.

### 10.2. Không phải mọi thay đổi cơ cấu là “nhiễu cần loại bỏ”

Nếu mục tiêu kinh doanh là **chủ động thu hút thêm tổ chức**, mix tăng tỷ trọng Tổ chức là **một phần chủ đích chiến lược**, không phải điều xấu phải loại hết khi đánh giá.

Nên báo song song:

- **Observed result** để biết tiền và account thực sự có được.
- **Mix-standardized result** để biết khác biệt trong nhóm ở cùng composition.
- **Business objective/constraints** để đánh giá có đạt kế hoạch audience và unit economics không.

Không dùng standardized CVR để thay thế tuyệt đối doanh thu, ngân sách và quy mô quan sát.

## 11. Cùng CVR nhưng khác giá trị khách hàng: nhìn CPC, CAC và contribution

Trong mô phỏng, **chi phí cho một click Cá nhân là 20.000 VND**, Tổ chức **60.000 VND**. Người đã chuyển đổi thuộc Cá nhân tạo **0,30 triệu VND gross contribution trước media**, Tổ chức tạo **1,00 triệu VND** sau đủ 30 ngày quan sát.

### 11.1. Tính media CAC theo nhóm

| Ô | Spend, m VND | Acquired | Media CAC, m VND/account |
| --- | ---: | ---: | ---: |
| **A × Cá nhân** | 16 | 80 | **0,200** |
| **A × Tổ chức** | 12 | 60 | **0,200** |
| **B × Cá nhân** | 4 | 16 | **0,250** |
| **B × Tổ chức** | 48 | 224 | **0,214286** |
| **A tổng** | 28 | 140 | **0,200** |
| **B tổng** | 52 | 240 | **0,216667** |

**A có media CAC thấp hơn B trong cả hai segment**, đồng thời thấp hơn khi gộp. Đây là một đặc điểm **của bảng số giả lập**, không có quy luật rằng gộp CAC lúc nào cũng bảo toàn thứ hạng; vì CAC là tỷ lệ spend/conversions và weights khác với CVR.

### 11.2. Doanh thu/giá trị đóng góp trước media spend

| Ô | Acquired | Gross CM/account, m VND | Gross CM, m VND |
| --- | ---: | ---: | ---: |
| **A × Cá nhân** | 80 | 0,30 | **24,0** |
| **A × Tổ chức** | 60 | 1,00 | **60,0** |
| **B × Cá nhân** | 16 | 0,30 | **4,8** |
| **B × Tổ chức** | 224 | 1,00 | **224,0** |
| **A tổng** | 140 | — | **84,0** |
| **B tổng** | 240 | — | **228,8** |
| **Toàn bộ** | 380 | — | **312,8** |

**Gross contribution/account** ở đây được thiết kế bằng nhau giữa campaigns **trong cùng segment**. Nếu số liệu thật cho thấy khách từ các campaign có giá trị khác nhau ngay trong segment, đó là yếu tố bổ sung cần kiểm tra: chất lượng khách, điều kiện hợp đồng, customer mix còn lại và bias theo thời gian.

### 11.3. Contribution sau media spend

\[
\boxed{\mathrm{NetCM}_{cs}=G_{cs}-S_{cs}.}
\]

| Ô | Gross CM, m VND | Media spend, m VND | Net CM sau media, m VND |
| --- | ---: | ---: | ---: |
| **A × Cá nhân** | 24 | 16 | **8,0** |
| **A × Tổ chức** | 60 | 12 | **48,0** |
| **B × Cá nhân** | 4,8 | 4 | **0,8** |
| **B × Tổ chức** | 224 | 48 | **176,0** |
| **A tổng** | **84,0** | **28** | **56,0** |
| **B tổng** | **228,8** | **52** | **176,8** |

Điều kiện hạch toán: gross contribution **đã trừ direct/service costs được quy định**, nhưng **chưa trừ media spend**; chỉ trừ media spend **một lần** để có net CM. Không gọi net CM này là **lợi nhuận ròng công ty**, vì chưa chắc đã có đủ chi phí acquisition khác, overhead, thuế và vốn.

### 11.4. Vì sao B có net contribution lớn hơn?

B tiếp cận rất nhiều Tổ chức, nhóm có gross contribution/account cao hơn. B cũng **chi nhiều tiền hơn**, **52 so với 28 triệu**. Net CM tổng B **176,8**, A **56,0** không có nghĩa nếu chuyển ngân sách A sang B mọi đồng chi đều tạo cùng hiệu quả; có thể phát sinh **diminishing returns, auction price increase, audience saturation**.

Để so hiệu quả ở cùng mix và quy mô click, cần chuẩn hóa cả **rate, CPC và gross contribution** — không chỉ standardized CVR. Phần tiếp theo sẽ làm việc đó.


## 12. Chuẩn hóa contribution khi CPC và giá trị account khác nhau

**Tỷ lệ chuyển đổi không phải toàn bộ mục tiêu tài chính.** Một click có thể tạo account với xác suất cao nhưng contribution thấp, trong khi click khác ít chuyển đổi hơn nhưng account đóng góp nhiều.

Chúng ta giữ định nghĩa:

\[
\mathrm{NetCMPerClick}_{cs}
=\frac{G_{cs}-S_{cs}}{n_{cs}}.
\]

### 12.1. Net contribution trên mỗi click trong từng ô

| Campaign × Segment | Gross CM, m VND | Spend, m VND | Clicks | Net CM/click, m VND | Tương đương VND/click |
| --- | ---: | ---: | ---: | ---: | ---: |
| **A × Cá nhân** | 24 | 16 | 800 | **0,010** | **10.000** |
| **A × Tổ chức** | 60 | 12 | 200 | **0,240** | **240.000** |
| **B × Cá nhân** | 4,8 | 4 | 200 | **0,004** | **4.000** |
| **B × Tổ chức** | 224 | 48 | 800 | **0,220** | **220.000** |

**Trong mỗi segment, A có net CM/click cao hơn B.** Nhưng observed overall:

\[
N_A=\frac{56}{1000}
=\boxed{0{,}056\text{ m VND/click}=56.000\text{ VND/click}}.
\]

\[
N_B=\frac{176{,}8}{1000}
=\boxed{0{,}1768\text{ m VND/click}=176.800\text{ VND/click}}.
\]

**B có net CM/click gộp cao hơn**, vì B có 80% clicks thuộc Tổ chức, nhóm có expected contribution/click cao trong ví dụ.

Đây là một dạng đảo chiều do mix ở **metric tài chính**, không chỉ ở CVR.

### 12.2. Standardized net CM/click với target 50/50

Dùng **cùng trọng số** \(q=(0{,}5,0{,}5)\):

\[
N_A^{std}=0{,}5(0{,}010)+0{,}5(0{,}240)
=\boxed{0{,}125\text{ m VND/click}}.
\]

\[
N_B^{std}=0{,}5(0{,}004)+0{,}5(0{,}220)
=\boxed{0{,}112\text{ m VND/click}}.
\]

Tức **125.000** so với **112.000 VND/click**, chênh A−B = **+13.000 VND/click** trong kịch bản target mix. Không gọi các con số này là actual contribution của A và B tháng 11.

### 12.3. Dự toán cho 1.000 clicks mục tiêu 50/50

Với 500 clicks Cá nhân và 500 Tổ chức **cho mỗi campaign**:

| Thành phần kịch bản | A | B |
| --- | ---: | ---: |
| Dự kiến acquired Cá nhân | \(500×10\%=50\) | \(500×8\%=40\) |
| Dự kiến acquired Tổ chức | \(500×30\%=150\) | \(500×28\%=140\) |
| **Tổng acquired kỳ vọng** | **200** | **180** |
| Gross CM Cá nhân, m VND | \(50×0,30=15\) | \(40×0,30=12\) |
| Gross CM Tổ chức, m VND | \(150×1=150\) | \(140×1=140\) |
| **Gross CM kỳ vọng, m VND** | **165** | **152** |
| Media spend giả định, m VND | \(500×0,020+500×0,060=40\) | **40** |
| **Net CM sau media, m VND** | **125** | **112** |
| **Media CAC giả định, m VND/account** | **0,200** | **0,2222** |

**Đây là một phép chuẩn hóa/ngoại suy có điều kiện**, không phải dự báo đã được kiểm chứng. Nếu chiến dịch nhận thêm audience ngoài phạm vi đang quan sát, **CPC, CVR, quality và giá trị khách mới có thể đổi** do auction/saturation. Không nhân 125.000 VND/click cho số triệu clicks mới rồi gọi ngay là lợi nhuận sẽ thu.

### 12.4. Phân rã cả net contribution/click

Phép phân rã đối xứng ở mục 8 cũng áp dụng với \(m_{cs}=\mathrm{NetCMPerClick}_{cs}\).

Chênh observed:

\[
N_A-N_B=0{,}056-0{,}1768
=\boxed{-0{,}1208\text{ m VND/click}}.
\]

**Within-segment component**:

\[
0{,}5(0{,}010-0{,}004)
+0{,}5(0{,}240-0{,}220)
=\boxed{+0{,}013\text{ m VND/click}}.
\]

**Mix component**:

\[
(0{,}8-0{,}2)\frac{0{,}010+0{,}004}{2}
+
(0{,}2-0{,}8)\frac{0{,}240+0{,}220}{2}
\]

\[
=0{,}6(0{,}007)-0{,}6(0{,}230)
=\boxed{-0{,}1338\text{ m VND/click}}.
\]

Đối soát:

\[
\boxed{+0{,}013-0{,}1338=-0{,}1208.}
\]

| Chênh net CM/click A−B | Giá trị |
| --- | ---: |
| Chênh trong nhóm | **+13.000 VND/click** |
| Chênh cơ cấu | **−133.800 VND/click** |
| Chênh observed tổng | **−120.800 VND/click** |

**Không tráo mẫu số:** con số +13.000 là chênh per-click với trọng số cân bằng, khác với tổng net CM trong chiến dịch thật. Cũng không được gọi “mix effect = −133.800” là số tiền có thể tiết kiệm khi đổi quảng cáo; nó là decomposition của **observed group mix**.

## 13. Python: chuẩn hóa tài chính và phân rã contribution

~~~python
import numpy as np
import pandas as pd

unit_net = (
    cells.pivot(
        index="segment",
        columns="campaign",
        values="net_cm_per_click_m",
    )
    .reindex(index=segment_order,columns=campaign_order)
)

unit_cpc = (
    cells.pivot(
        index="segment",
        columns="campaign",
        values="cpc_m",
    )
    .reindex(index=segment_order,columns=campaign_order)
)

unit_gross_per_click = (
    cells.assign(
        gross_per_click_m=(
            cells["gross_cm_m"]/cells["clicks"]
        )
    ).pivot(
        index="segment",columns="campaign",
        values="gross_per_click_m"
    ).reindex(index=segment_order,columns=campaign_order)
)

std_net_per_click = unit_net.mul(q_50,axis=0).sum(axis=0)
std_cpc = unit_cpc.mul(q_50,axis=0).sum(axis=0)
std_gross_per_click = (
    unit_gross_per_click.mul(q_50,axis=0).sum(axis=0)
)

assert np.isclose(std_net_per_click["A"],0.125)
assert np.isclose(std_net_per_click["B"],0.112)
assert np.isclose(std_cpc["A"],0.040)
assert np.isclose(std_cpc["B"],0.040)
assert np.isclose(std_gross_per_click["A"],0.165)
assert np.isclose(std_gross_per_click["B"],0.152)

target_clicks = 1000
target_finance = pd.DataFrame({
    "expected_new_accounts":std_50*target_clicks,
    "expected_media_spend_m":std_cpc*target_clicks,
    "expected_gross_cm_m":std_gross_per_click*target_clicks,
    "expected_net_cm_m":std_net_per_click*target_clicks,
})
target_finance["expected_media_cac_m"] = (
    target_finance["expected_media_spend_m"]
    / target_finance["expected_new_accounts"]
)

assert np.isclose(
    target_finance.loc["A","expected_new_accounts"],200
)
assert np.isclose(
    target_finance.loc["B","expected_new_accounts"],180
)
assert np.isclose(
    target_finance.loc["A","expected_net_cm_m"],125
)
assert np.isclose(
    target_finance.loc["B","expected_net_cm_m"],112
)

print(target_finance.round(4))
~~~

### 13.1. Decomposition trên net contribution/click

~~~python
m_a = unit_net["A"]
m_b = unit_net["B"]

margin_rate_component = (
    ((w_a+w_b)/2)*(m_a-m_b)
).sum()

margin_mix_component = (
    (w_a-w_b)*((m_a+m_b)/2)
).sum()

observed_margin_gap = (
    campaigns.loc["A","net_cm_per_click_m"]
    - campaigns.loc["B","net_cm_per_click_m"]
)

assert np.isclose(margin_rate_component,0.013)
assert np.isclose(margin_mix_component,-0.1338)
assert np.isclose(observed_margin_gap,-0.1208)
assert np.isclose(
    margin_rate_component+margin_mix_component,
    observed_margin_gap
)

print({
    "within_thousand_vnd_per_click":
        margin_rate_component*1000,
    "mix_thousand_vnd_per_click":
        margin_mix_component*1000,
    "gap_thousand_vnd_per_click":
        observed_margin_gap*1000,
})
~~~

**Giải thích unit:** 1 triệu VND = 1.000 nghìn VND, nên nhân các giá trị **triệu VND/click** với 1.000 ra **nghìn VND/click**. Ví dụ 0,013 triệu = 13 nghìn VND/click.

## 14. Khi trọng số chuẩn hóa khác xa cơ cấu thật: cẩn thận precision

Standardized rates dựa trên các ô cell counts:

- A × Tổ chức chỉ có **200 clicks**.
- B × Cá nhân chỉ có **200 clicks**.

Khi chuẩn hóa 50/50, hai ô 200 clicks được tăng ảnh hưởng so với observed mix của chúng. Điều này phù hợp với mục tiêu target nhưng có thể làm **độ bất định** tăng.

### 14.1. Trọng số của từng click

Nếu muốn gán trọng số cho từng click từ observed mix \(w_{cs}\) sang target \(q_s\):

\[
a_{cs}=\frac{q_s}{w_{cs}},
\]

với điều kiện \(w_{cs}>0\) khi \(q_s>0\).

Với target 50/50:

| Campaign | Segment | Observed share \(w\) | Target share \(q\) | Weight \(q/w\) |
| --- | --- | ---: | ---: | ---: |
| A | Cá nhân | 0,8 | 0,5 | **0,625** |
| A | Tổ chức | 0,2 | 0,5 | **2,5** |
| B | Cá nhân | 0,2 | 0,5 | **2,5** |
| B | Tổ chức | 0,8 | 0,5 | **0,625** |

Nếu mỗi campaign có 1.000 clicks, trọng số trong campaign cộng về 1.000:

\[
800(0{,}625)+200(2{,}5)=1000
\]

và tương tự cho B.

### 14.2. Effective sample size (ESS) của trọng số

Một chỉ số mô tả mức độ tập trung trọng số:

\[
\boxed{
n_{\mathrm{eff}}
=\frac{(\sum_i a_i)^2}{\sum_i a_i^2}.
}
\]

A:

\[
n_{\mathrm{eff},A}=
\frac{1000^2}{
800(0{,}625)^2+200(2{,}5)^2}
=\frac{1000000}{1562{,}5}
=\boxed{640}.
\]

B cho **640** do cơ cấu đối xứng.

**ESS 640 không nói rằng ta chỉ còn 640 clicks thật**, và không phải là số account quan sát được. Nó mô tả hiệu ứng tập trung trọng số; sai số thực còn phụ thuộc đặc điểm outcome, phụ thuộc giữa các click và nguồn dữ liệu.

Nếu nhóm target được gán trọng số rất lớn nhưng chỉ có vài click, standardized rate có thể rất bất định. Cần báo cell counts, overlap, và các phân tích nhạy cảm theo target mix.

### 14.3. Độ bất định xấp xỉ cho standardized CVR

Trong mô hình minh họa đơn giản mỗi click là **một Bernoulli độc lập** và target weights cố định:

\[
\widehat{\operatorname{Var}}(R_c^{std})
\approx\sum_s q_s^2\frac{
\widehat p_{cs}(1-\widehat p_{cs})
}{n_{cs}}.
\]

Với target 50/50:

\[
\widehat{\operatorname{Var}}(R_A^{std})
=0{,}25\left(\frac{0{,}10(0{,}90)}{800}
+\frac{0{,}30(0{,}70)}{200}\right)
=\boxed{0{,}000290625}.
\]

\[
\widehat{\operatorname{Var}}(R_B^{std})
=0{,}25\left(\frac{0{,}08(0{,}92)}{200}
+\frac{0{,}28(0{,}72)}{800}\right)
=\boxed{0{,}000155}.
\]

Ước lượng SE cho chênh A−B:

\[
SE_{\Delta}\approx
\sqrt{0{,}000290625+0{,}000155}
\approx\boxed{0{,}02111}.
\]

Với chênh chuẩn hóa **+0,02**, một khoảng Wald 95% xấp xỉ:

\[
0{,}02\pm1{,}96(0{,}02111)
\approx[-0{,}0214;\ 0{,}0614].
\]

Khoảng gồm **0**. Trong mô hình đơn giản này, **chênh CVR chuẩn hóa 2 pp chưa đủ bằng chứng thống kê để khẳng định A cao hơn B** ở mức ý nghĩa 5%.

**Không áp máy móc CI này nếu:**

- Một prospect có nhiều clicks hoặc xuất hiện ở cả hai campaign.
- Account thuộc cùng tổ chức/nhóm và conversion phụ thuộc nhau.
- Marketing auction phân phối traffic có selection phức tạp.
- Trọng số target được ước lượng từ dữ liệu khác có bất định.
- Có multiple testing khi đã xem nhiều campaign/segment.
- Segment được đo sai hoặc thiếu common support.

Quan trọng hơn, **CI cho chênh quan sát có điều kiện không biến một so sánh observational thành causal estimate**.

### 14.4. Python kiểm tra variance/ESS

~~~python
import numpy as np

# Giả định chỉ phục vụ bài minh họa:
# clicks độc lập giữa và trong các cell.
var_a = (
    (q_50**2)*rates["A"]*(1-rates["A"])/clicks["A"]
).sum()

var_b = (
    (q_50**2)*rates["B"]*(1-rates["B"])/clicks["B"]
).sum()

se_diff = np.sqrt(var_a+var_b)
std_gap = std_50["A"]-std_50["B"]
ci_95 = (
    std_gap-1.96*se_diff,
    std_gap+1.96*se_diff,
)

ess = {}
for campaign in ["A","B"]:
    weights_per_segment = q_50/observed_weights[campaign]
    n_by_segment = clicks[campaign]
    weighted_sum = (
        n_by_segment*weights_per_segment
    ).sum()
    weighted_squares = (
        n_by_segment*(weights_per_segment**2)
    ).sum()
    ess[campaign] = weighted_sum**2/weighted_squares

assert np.isclose(var_a,0.000290625)
assert np.isclose(var_b,0.000155)
assert np.isclose(ess["A"],640)
assert np.isclose(ess["B"],640)
assert ci_95[0]<0<ci_95[1]

print("SE:",se_diff)
print("Approximate CI:",ci_95)
print("ESS:",ess)
~~~

## 15. Nguồn đo lường: campaign, channel, audience và attribution

Trong một báo cáo hiệu quả kênh marketing, cần phân biệt:

- **Channel:** Paid search, social ads, email, referral, organic...
- **Campaign:** một tập quảng cáo/thông điệp với campaign ID và ngân sách, **có thể chạy trên một hoặc nhiều channel** tùy cấu trúc hệ thống.
- **Ad set/audience:** tập đối tượng nhắm đến và ngân sách/đấu thầu.
- **Segment:** thuộc tính khách hàng được xác định trước exposure; khác với tên ad set.
- **Touchpoint:** impression/click/visit được ghi nhận.
- **Acquisition:** account mới đủ điều kiện trên nguồn nghiệp vụ.
- **Attribution:** chính sách gán credit từ acquisition cho touchpoints/campaign.

**Campaign không đồng nghĩa channel.** Nếu A và B ở hai kênh khác nhau, chênh observed có thể phản ánh cả đặc điểm kênh, audience và chiến lược nhắm mục tiêu. Nếu cần kết luận **hiệu quả kênh**, phải kiểm tra liệu campaign mix và segment mix trong kênh có thay đổi không.

### 15.1. Một click và một account không phải một quan sát giống nhau

Ví dụ giả lập chính giả định **mỗi eligible click là một prospect duy nhất** và chỉ một conversion tối đa. Trên dữ liệu thật:

- Một prospect có thể click 5 lần.
- Một account có thể hình thành sau 3 kênh tiếp xúc.
- Một user có thể tạo nhiều account; một account có nhiều user.
- Một click có thể chưa đủ điều kiện do bot/fraud.
- Conversion có thể đến muộn hoặc bị hoàn/hủy.

Do đó cần **metric contract riêng** cho:

\[
\text{click-to-account rate}
=\frac{\text{attributed acquired accounts}}{\text{eligible clicks}},
\]

và

\[
\text{prospect-to-account rate}
=\frac{\text{unique prospects acquired}}{\text{unique eligible prospects}}.
\]

Hai mẫu số **khác nhau**. Không dùng click volume làm unique prospect volume, và không tự giả định account có thể được gán trùng vào nhiều campaign mà vẫn cộng số.

### 15.2. Attribution window và conversion maturity

Với một click 30/11/2026 lúc 23:55 UTC và cửa sổ attribution **7×24 giờ**, có thể cần theo dõi tới **07/12/2026 23:55 UTC**. Nếu snapshot 01/12, conversion chưa đến **không được tự coi là non-conversion đã mature**.

Để chốt CVR:

1. Xác định eligible clicks, click timestamp và kênh.
2. Chờ đủ attribution window và pipeline watermark cho conversion.
3. Loại account conversion chưa xác minh hoặc duplicate theo policy.
4. Giữ click chưa trưởng thành là pending trong phân tích cohort, thay vì ép outcome 0.
5. Nếu báo gross contribution 30 ngày sau acquisition, phải chờ **thêm 30 ngày sau ngày tạo account** và đủ sổ nghiệp vụ.

Ví dụ tài chính ở mục 11–13 chỉ đúng khi snapshot **15/01/2027** giả định đủ dữ liệu; tại **08/12/2026**, chỉ có thể chốt performance conversion ngắn hạn, không báo 30-day CM của những khách mới muộn như sự kiện đã xảy ra.

### 15.3. First-touch, last-touch và multi-touch

Một account có thể nhìn thấy campaign A rồi B rồi đăng ký. **First-touch** có thể gán account cho A, **last-touch** cho B, còn **multi-touch** chia credit.

Nếu đổi attribution policy mà tổng account thực không đổi, conversion count **theo campaign vẫn thay đổi**. Do vậy:

- Lưu **attribution version** và window.
- Đối soát tổng attributed accounts với account ledger.
- Không cộng first-touch conversions và last-touch conversions như hai nhóm sự kiện độc lập.
- Nếu dùng fractional credit, mẫu số và tiền cần được diễn giải đúng; fractional conversions không phải số tài khoản nguyên thực tế.
- Không diễn giải attributed CAC như **incremental CAC**.

Một ví dụ độc lập: 20 account được đổi credit từ A sang B khi chuyển last-touch sang first-touch, dù không có tài khoản mới nào tạo thêm. Đó là **phân bổ credit khác**, không phải tác động của quảng cáo.

### 15.4. Channel mix và segment mix có thể chồng lên nhau

Giả sử Paid search có tỷ lệ tổ chức cao hơn Social. Nếu chiến dịch B xuất hiện chủ yếu trong Paid search, phân rã chỉ theo segment **chưa** tách được ảnh hưởng **placement/channel mix**.

Cách mở rộng là phân tích các ô:

\[
\mathrm{campaign}\times\mathrm{segment}
\times\mathrm{channel}\times\mathrm{period},
\]

nhưng số ô nhỏ rất nhanh, có thể gặp **sparse cells** và positivity violations. Chọn độ chi tiết theo câu hỏi quyết định, cỡ mẫu và khả năng đo lường; dùng shrinkage/hierarchical models khi hợp lý, không ép phân nhóm quá nhỏ rồi coi rate ổn định.

## 16. SQL PostgreSQL: aggregate đúng grain và chuẩn hóa

Các bảng bên dưới là **schema minh họa**, chưa xác minh có tồn tại. Không chạy SQL trên hệ thống sản xuất khi chưa chốt nguồn và quyền dữ liệu.

Giả định bảng `marketing.qualified_prospect_clicks` đã được chuẩn hóa:

- `qualified_click_id`: khóa click đủ điều kiện duy nhất.
- `prospect_id`: một prospect duy nhất/click trong **bài giả lập**; nếu có nhiều clicks/prospect ở production cần sửa contract.
- `campaign_id`: A hoặc B.
- `segment_pre_exposure`: Cá nhân hoặc Tổ chức, có trước click.
- `qualified_at`: timestamptz UTC.
- `media_cost_m`: triệu VND/click.
- `acquired_account_id`: account được gán cho click, có thể NULL.
- `gross_cm_30d_m`: contribution/account trong 30 ngày đã đủ trưởng thành; chỉ có giá trị đáng tin nếu conversion có account tương ứng.

**Không lấy multiple rows/status versions của cùng qualified_click_id làm clicks mới.**

### 16.1. QA nguồn và uniqueness trước khi tính

~~~sql
-- Phát hiện duplicate qualified click.
SELECT
    qualified_click_id,
    COUNT(*) AS n_rows
FROM marketing.qualified_prospect_clicks
WHERE qualified_at >= TIMESTAMPTZ '2026-11-01 00:00:00+00'
  AND qualified_at < TIMESTAMPTZ '2026-12-01 00:00:00+00'
GROUP BY qualified_click_id
HAVING COUNT(*) > 1;

-- Trong contract mô phỏng, mỗi account mới chỉ được
-- attributed một lần trong cohort của cả hai campaigns.
SELECT
    acquired_account_id,
    COUNT(*) AS n_attributions
FROM marketing.qualified_prospect_clicks
WHERE acquired_account_id IS NOT NULL
  AND qualified_at >= TIMESTAMPTZ '2026-11-01 00:00:00+00'
  AND qualified_at < TIMESTAMPTZ '2026-12-01 00:00:00+00'
GROUP BY acquired_account_id
HAVING COUNT(*) > 1;
~~~

Nếu có duplicate, không tùy tiện `DISTINCT(account_id,amount)`; hai clicks khác nhau có thể có giá giống nhau. Cần lineage, event ID và attribution model. Nếu một account bị gán cho hai campaign vì lỗi, giải quyết trên **nguồn attribution** trước khi báo CAC.

### 16.2. Lấy bảng campaign × segment

~~~sql
-- PostgreSQL: contract nguồn giả định đã dedup,
-- có permission phù hợp và outcome đủ maturity.
WITH cell AS (
    SELECT
        campaign_id AS campaign,
        segment_pre_exposure AS segment,
        COUNT(*) AS clicks,
        COUNT(acquired_account_id) AS acquired,
        SUM(media_cost_m) AS spend_m,
        SUM(
            CASE
                WHEN acquired_account_id IS NOT NULL
                THEN gross_cm_30d_m
                ELSE 0
            END
        ) AS gross_cm_m
    FROM marketing.qualified_prospect_clicks
    WHERE qualified_at >=
        TIMESTAMPTZ '2026-11-01 00:00:00+00'
      AND qualified_at <
        TIMESTAMPTZ '2026-12-01 00:00:00+00'
      AND campaign_id IN ('A','B')
      AND segment_pre_exposure IN ('Ca_nhan','To_chuc')
    GROUP BY campaign_id, segment_pre_exposure
)
SELECT
    campaign, segment, clicks, acquired,
    spend_m, gross_cm_m,
    acquired::numeric / NULLIF(clicks,0) AS cvr,
    spend_m / NULLIF(clicks,0) AS cpc_m,
    spend_m / NULLIF(acquired,0) AS media_cac_m,
    (gross_cm_m-spend_m) / NULLIF(clicks,0)
        AS net_cm_per_click_m
FROM cell
ORDER BY campaign, segment;
~~~

**Không dùng nguồn này khi chưa đủ data contract:**

- Nếu `gross_cm_30d_m` NULL vì ledger còn thiếu cho account đã acquired, tổng có thể bị thiếu; cần chặn report bằng completeness check.
- `COUNT(acquired_account_id)` đúng khi mỗi account thuộc tối đa một row click và không trùng attribution; nếu không, phải giải quyết dedup trước, không chỉ thay bằng COUNT DISTINCT rồi bỏ qua spend fan-out.
- Các clicks có segment unknown cần một dòng unknown hoặc population coverage report; không được âm thầm loại nếu đang gọi đây là tất cả traffic.
- Cửa sổ conversion và contribution đã mature; nếu chưa, báo **pending** chứ không ép các click chưa đủ theo dõi thành converted=FALSE.

### 16.3. SQL thực hành chạy được độc lập từ bảng VALUES bốn ô

Đoạn dưới **không cần bảng nguồn thật**. Nó tính số observed và standardized cùng một query.

~~~sql
WITH input (
    campaign, segment, clicks, acquired,
    cpc_m, gross_cm_per_acquired_m
) AS (
    VALUES
      ('A','Ca_nhan',800,80,0.020::numeric,0.30::numeric),
      ('A','To_chuc',200,60,0.060::numeric,1.00::numeric),
      ('B','Ca_nhan',200,16,0.020::numeric,0.30::numeric),
      ('B','To_chuc',800,224,0.060::numeric,1.00::numeric)
),
cell AS (
    SELECT
        *,
        acquired::numeric / clicks AS cvr,
        clicks*cpc_m AS spend_m,
        acquired*gross_cm_per_acquired_m AS gross_cm_m,
        acquired*gross_cm_per_acquired_m-clicks*cpc_m
            AS net_cm_m
    FROM input
),
weights(segment, target_share) AS (
    VALUES ('Ca_nhan',0.50::numeric),
           ('To_chuc',0.50::numeric)
),
weighted AS (
    SELECT
        c.*,
        w.target_share
    FROM cell AS c
    JOIN weights AS w USING (segment)
)
SELECT
    campaign,
    SUM(clicks) AS observed_clicks,
    SUM(acquired) AS observed_acquired,
    SUM(acquired)::numeric/SUM(clicks)
        AS observed_cvr,
    SUM(spend_m) AS observed_spend_m,
    SUM(net_cm_m) AS observed_net_cm_m,
    SUM(target_share*cvr)
        AS standardized_cvr,
    SUM(target_share*net_cm_m/clicks)
        AS standardized_net_cm_per_click_m,
    SUM(target_share*cpc_m)
        AS standardized_cpc_m
FROM weighted
GROUP BY campaign
ORDER BY campaign;
~~~

Kỳ vọng:

| Campaign | Observed clicks | Acquired | Observed CVR | Spend | Net CM | Std CVR | Std net CM/click |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| A | 1.000 | 140 | 14% | 28 | 56 | 20% | 0,125 |
| B | 1.000 | 240 | 24% | 52 | 176,8 | 18% | 0,112 |

Đơn vị tiền: **triệu VND** (hoặc triệu VND/click khi chia). Với benchmark tài chính, luôn báo cả observed net CM và standardized net CM/click, không hoán đổi chúng.

### 16.4. SQL tính decomposition CVR

~~~sql
WITH input(campaign,segment,clicks,acquired) AS (
    VALUES
      ('A','Ca_nhan',800,80),
      ('A','To_chuc',200,60),
      ('B','Ca_nhan',200,16),
      ('B','To_chuc',800,224)
),
cell AS (
    SELECT
        campaign,segment,
        clicks::numeric
          / SUM(clicks) OVER (PARTITION BY campaign)
          AS weight,
        acquired::numeric/clicks AS rate
    FROM input
),
paired AS (
    SELECT
        a.segment,
        a.weight AS wa, b.weight AS wb,
        a.rate AS ra, b.rate AS rb
    FROM cell AS a
    JOIN cell AS b USING (segment)
    WHERE a.campaign='A'
      AND b.campaign='B'
)
SELECT
    SUM((wa+wb)/2*(ra-rb)) AS within_component,
    SUM((wa-wb)*(ra+rb)/2) AS mix_component,
    SUM((wa+wb)/2*(ra-rb)
        +(wa-wb)*(ra+rb)/2) AS observed_difference
FROM paired;
~~~

Kết quả lần lượt **0,02; −0,12; −0,10**. Cần bảo đảm dữ liệu ở một campaign không thiếu một segment có target weight dương trước khi ghép.

## 17. Base R: tái tạo CVR, decomposition và contribution

Các khối R dưới đây dùng **base R**, tự chứa, không cần bảng từ Python hay tệp ngoài.

### 17.1. Dựng bốn cell và observed metrics

~~~r
cell <- data.frame(
  campaign=c("A","A","B","B"),
  segment=c("Ca_nhan","To_chuc","Ca_nhan","To_chuc"),
  clicks=c(800L,200L,200L,800L),
  acquired=c(80L,60L,16L,224L),
  cpc_m=c(.020,.060,.020,.060),
  gross_per_acquired_m=c(.30,1.00,.30,1.00),
  stringsAsFactors=FALSE
)

cell$cvr <- cell$acquired/cell$clicks
cell$spend_m <- cell$clicks*cell$cpc_m
cell$gross_cm_m <- (
  cell$acquired*cell$gross_per_acquired_m
)
cell$net_cm_m <- cell$gross_cm_m-cell$spend_m
cell$net_per_click_m <- cell$net_cm_m/cell$clicks

stopifnot(
  nrow(cell)==4,
  sum(cell$clicks)==2000,
  sum(cell$acquired)==380,
  isTRUE(all.equal(sum(cell$spend_m),80)),
  isTRUE(all.equal(sum(cell$gross_cm_m),312.8)),
  isTRUE(all.equal(sum(cell$net_cm_m),232.8))
)

observed <- aggregate(
  cell[,c("clicks","acquired","spend_m",
          "gross_cm_m","net_cm_m")],
  by=list(campaign=cell$campaign),FUN=sum
)
observed$rate <- observed$acquired/observed$clicks
observed$media_cac_m <- observed$spend_m/observed$acquired
observed$net_per_click_m <- (
  observed$net_cm_m/observed$clicks
)

print(cell)
print(observed)

stopifnot(
  isTRUE(all.equal(observed$rate,c(.14,.24))),
  isTRUE(all.equal(observed$net_per_click_m,c(.056,.1768)))
)
~~~

### 17.2. R chuẩn hóa mix 50/50

~~~r
segments <- c("Ca_nhan","To_chuc")
q <- c(.5,.5)
names(q) <- segments

a <- cell[cell$campaign=="A",]
b <- cell[cell$campaign=="B",]

a <- a[match(segments,a$segment),]
b <- b[match(segments,b$segment),]

wa <- a$clicks/sum(a$clicks)
wb <- b$clicks/sum(b$clicks)

std_a <- sum(q*a$cvr)
std_b <- sum(q*b$cvr)

std_margin_a <- sum(q*a$net_per_click_m)
std_margin_b <- sum(q*b$net_per_click_m)

stopifnot(
  isTRUE(all.equal(std_a,.20)),
  isTRUE(all.equal(std_b,.18)),
  isTRUE(all.equal(std_margin_a,.125)),
  isTRUE(all.equal(std_margin_b,.112))
)

cat("Std CVR:",std_a,std_b,"\n")
cat("Std net CM/click, million VND:",
    std_margin_a,std_margin_b,"\n")
~~~

### 17.3. R phân rã rate/mix và kiểm tra tổng

~~~r
rate_effect <- sum(
  (wa+wb)/2*(a$cvr-b$cvr)
)
mix_effect <- sum(
  (wa-wb)*(a$cvr+b$cvr)/2
)

margin_within <- sum(
  (wa+wb)/2*(a$net_per_click_m-b$net_per_click_m)
)
margin_mix <- sum(
  (wa-wb)*(a$net_per_click_m+b$net_per_click_m)/2
)

stopifnot(
  isTRUE(all.equal(rate_effect,.02)),
  isTRUE(all.equal(mix_effect,-.12)),
  isTRUE(all.equal(rate_effect+mix_effect,-.10)),
  isTRUE(all.equal(margin_within,.013)),
  isTRUE(all.equal(margin_mix,-.1338)),
  isTRUE(all.equal(
    margin_within+margin_mix,-.1208
  ))
)

print(data.frame(
  metric=c("CVR","NetCM_per_click_m"),
  within=c(rate_effect,margin_within),
  mix=c(mix_effect,margin_mix),
  observed_gap=c(
    rate_effect+mix_effect,
    margin_within+margin_mix
  )
))
~~~

R và Python có thể khác cách in số thập phân, nhưng kết quả **14%/24%, 20%/18%, +2pp/−12pp/−10pp và +13/−133,8/−120,8 nghìn VND/click** phải nhất quán.

## 18. Trực quan hóa để không che mất Simpson's paradox

Một dashboard có thể đặt ba phần cạnh nhau:

1. **Observed overall CVR theo campaign**, gắn rõ sample size và mix.
2. **CVR theo từng segment**, đặt A/B cạnh nhau trong **cùng nhóm**.
3. **Standardized CVR theo mix chung**, ghi target weights 50/50 và rằng đây là kịch bản chuẩn hóa, không phải actual.

Ví dụ đọc:

| Chế độ nhìn | A | B | Nhóm có tỷ lệ cao hơn |
| --- | ---: | ---: | --- |
| Observed tổng, A/B có mix riêng | **14%** | **24%** | **B** |
| Cá nhân | **10%** | **8%** | **A** |
| Tổ chức | **30%** | **28%** | **A** |
| Standardized 50/50 | **20%** | **18%** | **A** |

### 18.1. Python: hai biểu đồ riêng, không trộn loại tỷ lệ

~~~python
import matplotlib.pyplot as plt
import numpy as np

# Biểu đồ 1: observed tổng.
fig, ax = plt.subplots(figsize=(7,4))
series = campaigns["observed_cvr"].reindex(["A","B"])
bars = ax.bar(series.index,series*100)
ax.bar_label(
    bars,labels=[f"{v:.1f}%" for v in series*100],
    padding=3
)
ax.set_ylim(0,35)
ax.set_ylabel("Observed CVR (%)")
ax.set_title("CVR tổng — mix mỗi campaign khác nhau")
fig.tight_layout()
plt.show()

# Biểu đồ 2: CVR trong từng segment.
fig, ax = plt.subplots(figsize=(8,4.5))
x = np.arange(len(segment_order))
width = 0.35

bar_a = ax.bar(
    x-width/2,rates["A"].to_numpy()*100,
    width,label="A"
)
bar_b = ax.bar(
    x+width/2,rates["B"].to_numpy()*100,
    width,label="B"
)
ax.set_xticks(x)
ax.set_xticklabels(segment_order)
ax.set_ylabel("Within-segment CVR (%)")
ax.set_title("So sánh chiến dịch trong cùng segment")
ax.legend()
fig.tight_layout()
plt.show()
~~~

**QA hình:** không để trục phần trăm ghi “VND”; nếu minh họa normalized net CM/click, dùng biểu đồ riêng đơn vị **nghìn VND/click**. Nên cung cấp bảng/alt text vì người xem có thể không phân biệt màu, đồng thời báo **n clicks và n conversions** để hiểu độ bất định.

### 18.2. Không vẽ đường trend mà gắn nhãn “campaign cải thiện” khi mix đổi

Nếu traffic Tổ chức tăng từ 20% lên 80%, CVR tổng có thể tăng ngay cả khi rate mỗi segment cố định. Khi trình bày trend:

- Hiển thị mix theo thời gian.
- Dùng một đường **fixed-mix CVR** để kiểm soát composition.
- Ghi định nghĩa segment và conversion window không đổi.
- Thận trọng với các kỳ attribution chưa mature.
- Không kết luận creative hay bid strategy gây tăng nếu chưa có thiết kế causal.

## 19. Causality và quyết định dịch chuyển ngân sách

### 19.1. Chênh quan sát khác tác động campaign

Bảng dữ liệu đã cho thấy:

- A có higher within-segment CVR và net CM/click.
- B đã có observed conversions và net CM tổng lớn hơn.
- Phân rã giải thích **tại sao khác biệt observed**.

Nhưng nó **không** cho biết điều gì xảy ra nếu chuyển ngân sách từ B sang A:

- A có thể không tiếp cận thêm được audience Tổ chức với cùng CPC.
- B đang được nền tảng tối ưu tới prospect dễ chuyển đổi hơn ngay trong segment.
- Segment “Tổ chức” có thể còn khác nhau về tuổi tài khoản, hành vi trước exposure, khu vực.
- Các campaigns có thể chạy ở giờ/ngày/vị trí hiển thị khác nhau.
- Tăng bid có thể làm CPM/CPC cao hơn, conversion rate thấp hơn ở marginal audience.
- Attribution có thể gán credit cho khách vốn sẽ đăng ký qua organic.

**Within-segment comparison giảm một loại confounding do mix nhưng không loại bỏ tất cả confounding.**

### 19.2. Thiết kế holdout hoặc A/B có phân tầng

Khi mục tiêu là đánh giá **incremental conversions/net contribution** của hai chiến lược:

1. Xác định **đơn vị randomization** hợp lệ: prospect, account hoặc geo, tránh một người nằm cả hai arm.
2. Phân tầng randomization theo **segment biết trước** nếu muốn estimate segment-specific effects.
3. Chốt eligibility, conversion window, 30-day contribution outcome, retention/complaint guardrails.
4. Giữ đúng **intention-to-treat population** đã được phân bổ, không chỉ những người click hoặc converted nếu click là biến hậu assignment.
5. Đảm bảo follow-up và tracking maturity ngang nhau.
6. Kiểm tra sample ratio mismatch, spillovers, cross-channel exposure và ngân sách/bid constraints.
7. Báo **incremental gross CM − incremental media spend**, không chỉ attributed ROAS.
8. Báo độ bất định và guardrails, không quyết định chỉ dựa trên điểm ước lượng.

**Quan trọng:** Nếu randomization diễn ra **trước click**, phân tích chỉ người đã click có thể tạo **selection bias do conditioning on post-treatment click**. Chỉ dùng click-level CVR làm causal estimand khi thiết kế và điều kiện đảm bảo click là đơn vị đủ điều kiện được gán từ trước hoặc khi câu hỏi mục tiêu thực sự có điều kiện đúng cách.

### 19.3. Incremental CAC khác attributed CAC

\[
\mathrm{AttributedCAC}
=\frac{\mathrm{MediaSpend}}{\mathrm{AttributedNewAccounts}}.
\]

Khi có control hợp lệ:

\[
\boxed{
\mathrm{IncrementalCAC}
=\frac{\mathrm{IncrementalMediaSpend}}{
\mathrm{IncrementalNewAccounts}
}.
}
\]

Nếu incremental new accounts gần 0, tỷ lệ có thể rất lớn/không xác định. Nếu hiệu âm, không nên diễn giải một số “CAC âm” như acquisition rẻ bất thường; phải nhìn impact và định nghĩa.

Attribution đo **credit theo quy tắc**, incrementality đo **phần kết quả thay đổi so với counterfactual**. Hai số không được coi thay thế nhau.

### 19.4. Marketing mix modeling và geo experiments

Khi chạy nhiều kênh có spillover, hạn chế user-level attribution hoặc ngân sách theo khu vực, có thể cần:

- **Geo randomized experiments** với vùng treatment/control được thiết kế phù hợp.
- **Marketing mix modeling (MMM)** để ước lượng theo chuỗi thời gian tổng hợp, với giả định rõ về adstock, saturation, controls và uncertainty.
- **Platform lift study** nếu đơn vị và việc nhóm đối chứng có thể xác minh.

Không phải lúc nào cũng thực hiện được user-level A/B cho paid media. Các phương pháp khác vẫn cần kiểm tra **điều kiện nhận dạng, confounding, đo outcome và độ nhạy mô hình**.

### 19.5. Cân nhắc marginal contribution, không chỉ average

Trong dữ liệu giả lập, campaign B đã chi **52 triệu VND** và A **28 triệu**. Không biết performance ở **đồng ngân sách tiếp theo**. Trung bình net CM/click lịch sử không phải marginal ROI, vì **đấu giá, frequency cap, saturation và giá trị người dùng biên** có thể đổi.

Khuyến nghị hợp lý là **thử nghiệm bổ sung có giới hạn và có guardrails** khi cần kiểm tra audience/channel có khả năng mở rộng, thay vì lập tức chuyển toàn bộ ngân sách theo rank chuẩn hóa.

## 20. Quy trình QA cho báo cáo marketing khi mix thay đổi

| Vấn đề | Dấu hiệu | Cách kiểm tra/sửa |
| --- | --- | --- |
| **Grain click** | Click retry được đếm lặp | Unique qualified_click_id |
| **Prospect/identity** | Một người nhiều click/thiết bị | Hợp đồng click vs prospect, join có quyền |
| **Segment leakage** | Segment chỉ biết sau conversion | Segment pre-exposure hoặc unknown |
| **Unknown segment** | Unknown bị loại âm thầm | Báo coverage và nhóm unknown |
| **Campaign taxonomy** | Một campaign ID bị tái dùng | Version/validity window |
| **Channel mix** | Paid search tăng tỷ trọng | Phân lớp channel nếu cần |
| **Exposure overlap** | Cùng account credit nhiều campaign | Attribution policy, dedup |
| **Attribution version** | Last-touch đổi sang first-touch | Lưu version và đối chiếu |
| **Conversion maturity** | Click mới bị xem non-converted | Window + event watermark |
| **30-day CM maturity** | Account mới chưa đủ 30 ngày | Separate finance cutoff |
| **Spend currency** | Đồng/tr VND hoặc currency mix | Unit và FX mapping |
| **Gross vs net contribution** | Đã trừ ads một lần lại trừ nữa | Cost taxonomy |
| **Spend fan-out** | Cost ledger nhân qua account/click rows | Aggregate theo grain |
| **Conversion definition** | Signup vs qualified acquired đổi | Metric contract |
| **Small cells** | Segment chỉ vài chục click | CI, ESS, suppression |
| **Positivity** | Không có exposure trong một segment | Giới hạn common support |
| **Period comparison** | Seasonality hoặc pricing khác | Same period/standardization |
| **Causality** | Attributed được gọi incremental | Randomized holdout/causal model |
| **Privacy/fairness** | Proxy nhạy cảm dùng định giá bất lợi | Review policy và quyền dữ liệu |
| **Repeated decisions** | Chọn metric sau khi xem nhiều plots | Pre-specify KPI và hypotheses |

### 20.1. Python assertions tối thiểu

~~~python
# Chạy sau các khối Python mục 5–14.
assert len(cells)==4
assert cells[["campaign","segment"]].duplicated().sum()==0
assert cells["clicks"].sum()==2000
assert cells["acquired"].sum()==380
assert np.isclose(cells["spend_m"].sum(),80)
assert np.isclose(cells["gross_cm_m"].sum(),312.8)
assert np.isclose(cells["net_cm_after_media_m"].sum(),232.8)

assert np.isclose(campaigns.loc["A","observed_cvr"],.14)
assert np.isclose(campaigns.loc["B","observed_cvr"],.24)
assert np.isclose(std_50["A"],.20)
assert np.isclose(std_50["B"],.18)

assert np.isclose(rate_component+mix_component,-.10)
assert np.isclose(
    margin_rate_component+margin_mix_component,-.1208
)
assert np.isclose(
    target_finance.loc["A","expected_net_cm_m"],125
)
assert np.isclose(
    target_finance.loc["B","expected_net_cm_m"],112
)

print("CAMPAIGN_SEGMENT_MIX_QA=PASS")
~~~

**QA số học không chứng minh dữ liệu thật đúng**: nguồn attribution, dedup, spend ledger, segment pre-exposure và maturity vẫn phải kiểm tra riêng. Không chạy toàn bộ Content QA học thuật của hệ thống ở bước biên soạn một bài; quy trình QA chuyên môn là bước khác.

## 21. Cách viết bản ghi nhớ quyết định cho người quản lý

Một báo cáo tốt có ít nhất:

1. **Mục tiêu:** acquisition volume, CAC, contribution hay incremental return?
2. **Population:** segment pre-exposure, eligible clicks, account attribution, time window.
3. **Observed:** totals thật của cohort, spend và conversions.
4. **Within segment:** rates, counts và sự khác biệt trong từng nhóm.
5. **Mix/standardization:** tỷ trọng mỗi campaign, target weights và chênh standardized.
6. **Decomposition:** within-vs-mix, để giải thích sự khác biệt tổng.
7. **Finance:** CPC, CAC, net contribution/click với **maturity** phù hợp.
8. **Uncertainty:** cell counts, CI/ESS và rủi ro selection/unknown.
9. **Limitations:** attribution vs incrementality, auction/saturation, privacy.
10. **Next decision:** kiểm chứng thêm bằng holdout, geo test hoặc thử ngân sách nhỏ có guardrails.

### 21.1. Ví dụ tóm tắt đúng

> “Trong cohort click giả lập tháng 11/2026, A có observed CVR **14%** trên 1.000 clicks, còn B **24%** trên 1.000 clicks. Tuy nhiên, A có CVR cao hơn B ở cả Cá nhân (10% so với 8%) và Tổ chức (30% so với 28%). Sự đảo chiều do A có 80% traffic Cá nhân, còn B có 80% traffic Tổ chức. Chuẩn hóa cơ cấu 50/50, CVR kỳ vọng là **20%** cho A và **18%** cho B; decomposition observed gap A−B = **+2 pp rate −12 pp mix = −10 pp**. B đã tạo nhiều acquired accounts và net CM tổng hơn, nhưng cũng chi nhiều hơn và tiếp cận một cơ cấu có giá trị cao hơn. Các so sánh đều mang tính mô tả, chưa chứng minh campaign A gây hiệu quả tốt hơn. Cần kiểm tra dữ liệu theo cohort, giá đấu thầu và thiết kế một thử nghiệm đủ maturity trước khi chuyển ngân sách lớn.”

### 21.2. Những câu nên tránh

- “B chắc chắn hiệu quả hơn A vì CVR gộp 24% lớn hơn 14%.”
- “A chắc chắn thắng B vì standardized CVR 20% lớn hơn 18%.”
- “Nếu chuyển mọi ngân sách B sang A, công ty sẽ tăng 13.000 VND/click.”
- “A nâng CVR nhờ creative vì within-segment rate tốt hơn.”
- “Tổ chức là khách tốt hơn trong mọi thị trường vì contribution/account giả lập cao.”
- “Attribution dashboard chứng minh 240 account do campaign B tạo ra.”

Mọi khẳng định trên vượt quá những gì dữ liệu mô tả cho phép.

## 22. Bài tập thực hành

**Bài 1–22 và 24** dùng bộ dữ liệu giả lập **2.000 clicks, 380 acquired accounts** ở mục 3–14 trừ khi có chỉ dẫn tình huống riêng. **Bài 23** là tình huống ra quyết định không thêm dữ liệu vào bảng chính. Không cộng các kịch bản target mix vào observed 2.000 clicks.

### Bài 1 — Grain và cohort

Hãy nêu unit của denominator, conversion, thời điểm cohort, conversion window, snapshot CVR và snapshot financial. Vì sao cần hai snapshot khác nhau?

### Bài 2 — Tính CVR trong từng ô

Tính CVR A/B ở Cá nhân và Tổ chức. Campaign nào có CVR cao hơn ở **mỗi** segment? Chênh bao nhiêu điểm phần trăm?

### Bài 3 — Observed CVR tổng

Tính tổng conversions, clicks và observed CVR của A/B. Vì sao thứ hạng ngược câu trả lời bài 2?

### Bài 4 — Sai lầm trung bình không trọng số

Một người tính A=(10%+30%)/2=20% rồi báo “A có CVR tổng 20%”. Sai ở đâu? Khi nào con số 20% là hợp lệ?

### Bài 5 — Cơ cấu traffic

Tính share clicks Cá nhân/Tổ chức trong A và B. Vì sao cơ cấu đó có thể làm observed CVR của B cao hơn A?

### Bài 6 — Standardized mix 50/50

Dùng target share 50%/50% tính CVR chuẩn hóa A/B và chênh lệch.

### Bài 7 — Standardized mix 70/30

Dùng target Cá nhân/Tổ chức 70%/30% tính CVR chuẩn hóa và chênh. Vì sao chênh trong mô phỏng vẫn +2 pp?

### Bài 8 — Số account kỳ vọng, không phải observed

Mỗi campaign giả định nhận 500 clicks Cá nhân và 500 clicks Tổ chức. Tính acquired accounts **kỳ vọng** và giải thích vì sao không cộng vào observed acquired.

### Bài 9 — Decomposition CVR

Với \(w_A=(0,8;0,2)\), \(w_B=(0,2;0,8)\), rate A=(0,10;0,30), rate B=(0,08;0,28), tính rate effect, mix effect và observed gap A−B.

### Bài 10 — Khi mix đổi theo thời gian

Nếu A vẫn 10% CVR Cá nhân, 30% CVR Tổ chức, nhưng tỷ trọng Tổ chức tăng từ 20% lên 80%, CVR kỳ vọng tổng thay đổi thế nào? Có thể gán đổi này cho creative không?

### Bài 11 — Media spend và CPC

Tính media spend ở từng ô và tổng A/B. Vì sao không so chi phí 28 triệu và 52 triệu mà quên khác biệt mix/volume?

### Bài 12 — Media CAC

Tính CAC A×Cá nhân, A×Tổ chức, B×Cá nhân, B×Tổ chức, A tổng và B tổng. Chỉ số này có phải incremental CAC không?

### Bài 13 — Gross contribution

Với contribution/account Cá nhân 0,30 triệu, Tổ chức 1,00 triệu, tính gross CM ở từng ô và A/B tổng.

### Bài 14 — Net contribution sau media

Tính net CM từng ô, tổng A, tổng B. Có được gọi đây là net profit công ty không?

### Bài 15 — Contribution trên mỗi click

Tính net CM/click ở từng ô và observed overall. Xác nhận tình huống A cao hơn từng ô nhưng B cao hơn ở tổng.

### Bài 16 — Standardized finance

Với 1.000 clicks/campaign và target 50/50, tính expected new accounts, spend, gross CM, net CM và media CAC của A/B.

### Bài 17 — Decomposition financial

Dùng các rate net CM/click A=(0,010;0,240), B=(0,004;0,220), trọng số mục 9. Tính within effect, mix effect và observed gap theo **nghìn VND/click**.

### Bài 18 — Effective sample size

Với weights 0,625 cho 800 clicks và 2,5 cho 200 clicks ở A, tính ESS. Tại sao ESS không bằng số clicks thật?

### Bài 19 — Ước lượng bất định

Tính phương sai CVR standardized A/B khi q=(0,5;0,5), giả định Bernoulli độc lập. CI 95% xấp xỉ cho chênh 2 pp có chứa 0 không?

### Bài 20 — Click vs prospect

Một prospect có 4 clicks và 1 acquired account. Nếu dùng clicks làm mẫu số so với unique prospects, KPI khác nhau thế nào? Viết metric contract cần thiết.

### Bài 21 — Missing segment và positivity

Nếu campaign B không có clicks Tổ chức, có thể dùng chuẩn hóa 50/50 bằng cách tự đặt CVR B×Tổ chức = 0 không? Nêu cách xử lý.

### Bài 22 — Python/SQL/R end-to-end

Chạy các khối đã cung cấp. Đối soát: 2.000 clicks, 380 acquired, spend 80 triệu, gross CM 312,8, net CM 232,8; CVR observed 14%/24%; CVR standardized 20%/18%; decomposition CVR +2/−12/−10 pp.

### Bài 23 — Thử nghiệm quyết định (tình huống riêng)

Một PM muốn chuyển ngay 100% ngân sách B sang A vì A có standardized CVR và standardized CM/click cao hơn. Nêu ít nhất **sáu** kiểm tra, giới hạn hoặc điều kiện trước khi quyết định, gồm tối thiểu một yêu cầu causal/incrementality.

### Bài 24 — Viết bản ghi nhớ

Soạn 7–9 câu giải thích Simpson's paradox trong bộ dữ liệu, cả tiền thực, tiền standardized, giới hạn bất định và bước kiểm chứng. Không gọi chênh giữa chiến dịch là tác động nhân quả.

### Gợi ý tự đối chiếu

1. **Bài 1:** Đơn vị là qualified prospect click (mô phỏng unique prospect), conversion là một acquired account được attributed; cohort click tháng 11, attribution **7 ngày**, CVR snapshot **08/12**, contribution 30 ngày sau acquisition đủ tại financial snapshot **15/01/2027**.
2. **Bài 2:** Cá nhân A **10%**, B **8%**; Tổ chức A **30%**, B **28%**. A hơn **2 pp** trong mỗi segment.
3. **Bài 3:** A **140/1.000=14%**, B **240/1.000=24%**; khác mix 80/20 và 20/80, Simpson's paradox.
4. **Bài 4:** A observed phải theo share 80/20 → **14%**. **20%** là standardized CVR giả định target **50/50**, không phải observed.
5. **Bài 5:** A Cá nhân **80%**, Tổ chức **20%**; B Cá nhân **20%**, Tổ chức **80%**. Tổ chức có rate 28–30% cao hơn Cá nhân 8–10%.
6. **Bài 6:** Standardized A **20%**, B **18%**, chênh **+2 pp**.
7. **Bài 7:** Standardized 70/30: A **16%**, B **14%**; +2 pp vì chênh trong từng segment đều bằng +2 pp.
8. **Bài 8:** A **50+150=200**, B **40+140=180** kỳ vọng trên 1.000 clicks giả định/campaign. Observed vẫn A=140, B=240.
9. **Bài 9:** Rate effect **+2 pp**, mix effect **−12 pp**, observed A−B **−10 pp**.
10. **Bài 10:** Từ \(0,8×10\%+0,2×30\%=14\%\) thành \(0,2×10\%+0,8×30\%=26\%\): **+12 pp do mix**, chưa có bằng chứng creative gây tăng.
11. **Bài 11:** A P16+O12=**28 triệu**, B P4+O48=**52 triệu**, tổng **80**. Cả hai đều 1.000 clicks nhưng mix CPC rất khác.
12. **Bài 12:** CAC m VND/account A-P **0,200**, A-O **0,200**, B-P **0,250**, B-O **48/224≈0,214286**; A tổng **0,200**, B tổng **52/240≈0,216667**. Đây là **attributed media CAC**, không phải incremental.
13. **Bài 13:** Gross CM m VND A-P **24**, A-O **60** ⇒ A **84**; B-P **4,8**, B-O **224** ⇒ B **228,8**; tổng **312,8**.
14. **Bài 14:** Net CM m VND A-P **8**, A-O **48**, A **56**; B-P **0,8**, B-O **176**, B **176,8**; tổng **232,8**. Chưa gồm mọi overhead/acquisition costs và không là net profit.
15. **Bài 15:** A-P **10 nghìn**, A-O **240 nghìn**, B-P **4 nghìn**, B-O **220 nghìn VND/click**; observed A **56 nghìn**, B **176,8 nghìn**.
16. **Bài 16:** Target 500+500 clicks/campaign: A acquired **200**, spend **40m**, gross CM **165m**, net **125m**, CAC **0,200m**; B acquired **180**, spend **40m**, gross **152m**, net **112m**, CAC **0,2222m**.
17. **Bài 17:** Within **+13 nghìn**, mix **−133,8 nghìn**, observed gap **−120,8 nghìn VND/click**.
18. **Bài 18:** ESS \(1000^2/[800(0,625)^2+200(2,5)^2]=\mathbf{640}\). Có vẫn **1.000 clicks thật**; ESS phản ánh độ tập trung trọng số, không phải số event còn lại.
19. **Bài 19:** \(\widehat Var_A=0,000290625\), \(\widehat Var_B=0,000155\), \(SE_{\Delta}\approx0,02111\). CI Wald xấp xỉ \([-0,0214;0,0614]\) **chứa 0**; chưa đủ kết luận A cao hơn theo mô hình độc lập đơn giản.
20. **Bài 20:** Nếu 4 clicks/1 prospect/1 account, click-to-acquisition là **1/4=25%**, unique prospect-to-account là **1/1=100%** trong ví dụ riêng. Phải ghi denominator/unit, attribution window và dedup policy.
21. **Bài 21:** Không được điền 0 vì **chưa quan sát**, không phải CVR=0. Giới hạn target vào common support, thu thập dữ liệu bổ sung hoặc mô hình hóa có giả định/CI, báo coverage.
22. **Bài 22:** Tổng **2.000/380**, spend **80m**, gross **312,8m**, net **232,8m**. CVR observed A14/B24; CVR standardized A20/B18; rate/mix/total **+2/−12/−10 pp**, code phải cùng ý nghĩa đơn vị.
23. **Bài 23:** Kiểm tra overlap, segment pre-exposure, metric/maturity, click duplication/account attribution, CPC khi mở rộng, saturation/marginal profitability, net contribution đã trừ cost đúng, cell uncertainty/ESS, privacy/fairness, audience eligibility, capacity, incremental lift qua holdout/geo test và guardrails. Không chuyển toàn ngân sách từ một bảng mô tả.
24. **Bài 24:** Ví dụ: “Trong cohort click giả lập tháng 11, chiến dịch A đạt 140 tài khoản mới/1.000 clicks, tương đương CVR 14%, còn B đạt 240/1.000=24%. Tuy nhiên, A cao hơn B ở cả Cá nhân (10% so với 8%) và Tổ chức (30% so với 28%), nên tỷ lệ gộp đảo chiều do A có 80% traffic Cá nhân, B có 80% Tổ chức. Chuẩn hóa cùng mix 50/50, CVR kỳ vọng A/B lần lượt là 20%/18%. Phân rã chênh observed A−B là +2 pp từ within-segment và −12 pp từ mix, cộng −10 pp. A đã chi 28 triệu media và tạo 56 triệu net CM sau media, còn B chi 52 triệu và tạo 176,8 triệu net CM, với cơ cấu khác nhau. Ở mix 50/50 và 1.000 clicks/campaign giả định, expected net CM lần lượt là 125 và 112 triệu, **không phải actual**. Chênh standardized 2 pp còn bất định và CI xấp xỉ chứa 0, đồng thời dữ liệu chỉ là attribution mô tả. Nên kiểm tra nguồn và thiết kế holdout/geo experiment cùng điều kiện bid/maturity trước khi thay đổi ngân sách.”

## 23. Kết luận

**Hiệu quả chiến dịch không thể tách khỏi cơ cấu khách hàng nếu chỉ nhìn một tỷ lệ gộp.** Trong ví dụ DATA_ANALYTICS, A có CVR cao hơn B **+2 pp ở cả hai segment** nhưng lại có **overall CVR 14% so với 24%** vì 80% clicks của A thuộc Cá nhân, trong khi 80% clicks của B thuộc Tổ chức. Dùng cùng mix 50/50 cho ra **20% so với 18%**; phân rã tổng chênh A−B thành **+2 pp within-segment** và **−12 pp mix** cộng chính xác **−10 pp observed**.

Về tài chính, B đã tạo **net contribution sau media tổng cao hơn** trong cơ cấu và quy mô chi tiêu quan sát, nhưng A có **net CM/click cao hơn ở từng segment**; chuẩn hóa 50/50 cho ra **125.000 so với 112.000 VND/click**. Cả hai cách nhìn đều đúng với câu hỏi tương ứng. Kết luận còn phụ thuộc **định nghĩa attribution, quyền dữ liệu, conversion/financial maturity, segment coverage, chi phí media, precision, bid saturation và thời kỳ**.

Quy trình chuẩn là **đọc observed results để hiểu điều đã xảy ra, so within-segment để phát hiện cấu trúc, chuẩn hóa theo target mix hợp lý, phân rã để giải thích nguồn chênh lệch và kiểm chứng incrementality trước khi ra quyết định ngân sách**. Đó là cách tránh một thứ hạng marketing gây hiểu lầm và tạo **khuyến nghị kinh doanh có căn cứ**.
