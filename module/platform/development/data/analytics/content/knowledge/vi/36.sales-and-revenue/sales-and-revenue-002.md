# Đo tỷ lệ thắng và thời gian chốt theo giai đoạn của cơ hội bán hàng

## Mục tiêu học tập

Trong chương **Bán hàng và doanh thu** thuộc module **DATA_ANALYTICS**, một bảng CRM có thể báo “tỷ lệ thắng 50%” và “thời gian chốt trung bình 14,8 ngày” nhưng chưa trả lời được liệu quy trình bán hàng đang thực sự tốt lên. Tỷ lệ thắng phụ thuộc **mẫu số**, cách chọn cohort, tình trạng cơ hội chưa chốt và quy ước tính giá trị; thời gian chốt phụ thuộc vào **mốc bắt đầu, mốc kết thúc và những cơ hội chưa có mốc kết thúc**. Khi phân tích theo giai đoạn, các vấn đề này càng dễ bị che khuất bởi một ảnh chụp trạng thái CRM.

Câu hỏi xuyên suốt:

> **Trong một cohort cơ hội bán hàng, tỷ lệ thắng, thời gian chốt và khả năng tiến qua từng giai đoạn là bao nhiêu; phần nào đã quan sát chắc chắn, phần nào còn phải theo dõi?**

Hoàn thành bài này, bạn sẽ:

1. Chọn đúng **grain opportunity**, định nghĩa trạng thái **Won/Lost/Open**, ngày tạo, ngày đóng và **snapshot cutoff**.
2. Phân biệt **closed-deal win rate**, **won/created as-of rate**, **value-weighted win rate**, và **cohort outcome khi đã đủ theo dõi**.
3. Tái dựng **stage-entry, stage-exit và episode duration** từ lịch sử sự kiện, không lấy current_stage để đo thời gian của các giai đoạn trước.
4. Phân biệt **tỷ lệ tiến sang bước kế tiếp**, **tỷ lệ kết thúc thành công tại giai đoạn**, **số cơ hội từng đến giai đoạn** và **tỷ lệ Won quan sát sau khi đến giai đoạn**.
5. Tính **time-to-close**, **time-to-Won**, **time-to-Lost**, thời gian hoàn tất ở từng stage và **tuổi cơ hội đang mở** với đơn vị ngày.
6. Xử lý **right censoring** và hiểu vì sao cơ hội Lost là **competing event** khi phân tích xác suất Won theo thời gian.
7. So sánh nguồn Inbound/Outbound và pipeline value mà không lẫn **số deal, giá trị hợp đồng dự kiến và doanh thu đã ghi nhận**.
8. Thực hành **Python/pandas, SQL PostgreSQL và base R** trên dữ liệu giả lập có thể tái tạo và tự kiểm tra số học.
9. Phát hiện lỗi thường gặp: **join fan-out, stage re-entry, sự kiện đến muộn, thay đổi stage mapping, dữ liệu tương lai và chỉ đo deal đã chốt**.
10. Chuyển kết quả thành khuyến nghị cải thiện pipeline, nhưng không coi chênh lệch CRM quan sát là **tác động nhân quả** của hoạt động sales.

> **Toàn bộ opportunity IDs, lịch sử và giá trị hợp đồng đều giả lập**, không phải dữ liệu kinh doanh nội bộ. Các so sánh Inbound/Outbound chỉ có giá trị mô tả đối với ví dụ; chưa được dùng để kết luận một kênh tạo win rate cao hơn theo nghĩa nhân quả.

## 1. Tại sao “win rate” là câu hỏi về mẫu số?

Một người nói:

> “Trong CRM có 10 cơ hội Won và 10 Lost, vậy tỷ lệ thắng là 50%.”

Câu này **đúng nếu** mẫu số của KPI là **20 cơ hội đã đóng**, Won hoặc Lost. Nhưng nếu còn **4 cơ hội đang mở**, thì 10/24 là **41,67% đã ghi nhận Won tính trên toàn cohort được tạo**, và **không thể gọi 4 cơ hội chưa đóng là đã Lost**.

Ngoài ra, nếu những cơ hội Won có giá trị nhỏ hơn Lost, tỷ lệ thắng theo **giá trị cơ hội** còn khác tỷ lệ theo **số lượng cơ hội**.

Trước khi có dashboard, cần ghi rõ:

- **Opportunity là gì?** Một nhu cầu bán hàng cụ thể được CRM quản lý dưới một `opp_id` duy nhất, không phải mỗi cuộc gọi hoặc mỗi báo giá.
- **Tạo khi nào?** `created_at` từ hệ thống nghiệp vụ, không phải ngày event được gửi lên analytics.
- **Đóng khi nào?** `closed_at` gắn với sự kiện chuyển trạng thái terminal `Won` hoặc `Lost`.
- **Làm thế nào nếu reopen?** Có version/episode riêng hay chính sách sửa thời điểm đóng? Bài chính giả định **không reopen**.
- **Số tiền nào?** `deal_amount_m_vnd` là **giá trị cơ hội kỳ vọng tại ngày tạo**, đơn vị triệu VND; không phải số doanh thu đã ghi nhận.
- **So giai đoạn nào?** Thời gian ở `Qualified`, `Discovery`, `Proposal`, `Negotiation` được tính từ **vào stage** tới **event ra stage**, không phải tổng tuổi opportunity.
- **Chưa chốt thì sao?** Vẫn thuộc cohort ban đầu, được ghi `Open` và thời gian quan sát tới cutoff, **không tự loại** khi cần đánh giá độ trưởng thành.

## 2. Dữ liệu và mốc thời gian trong ví dụ

### 2.1. Population và snapshot

- **Cohort:** 24 opportunity tạo vào **01/07/2026 00:00 UTC**.
- **Nguồn lead tại t0:** 12 `Inbound`, 12 `Outbound`, không đổi trong mô phỏng.
- **Giá trị giả lập tại t0:** Inbound **100 triệu VND/opportunity**; Outbound **200 triệu VND/opportunity**.
- **CRM snapshot cutoff:** **15/08/2026 00:00 UTC**, tức **45 ngày sau t0**.
- **Quan sát as-of:** chỉ sử dụng stage events có `event_ts < cutoff`; event được gửi vào kho sau cutoff nhưng có event-time trước cutoff cần policy late-arrival/versioning khi tái lập snapshot thực.
- **Kết thúc hợp lệ:** `Won` hoặc `Lost`. Các trạng thái còn lại đều **Open** tại cutoff.
- **Không có** partial wins, splits, stage backward, reopen hoặc amount changes trong dữ liệu chính.

### 2.2. Bốn giai đoạn hoạt động và hai trạng thái terminal

**Trình tự đường đi có thể xảy ra:**

- **Qualified → Discovery → Proposal → Negotiation → Won.**
- **Lost** có thể xảy ra ở Qualified, Discovery hoặc Proposal. **Won trực tiếp từ Proposal** được chấp nhận, không bắt buộc qua Negotiation.
- Một opportunity cũng có thể còn **Open** ở bất kỳ stage nào tại cutoff.

Ý nghĩa đề xuất cho hợp đồng sự kiện:

| Stage | Mục đích CRM | Bắt đầu khi | Kết thúc khi |
| --- | --- | --- | --- |
| **Qualified** | Đủ điều kiện mở cơ hội | Event vào Qualified (t0 trong ví dụ) | Sang Discovery, Lost hoặc còn Open |
| **Discovery** | Tìm hiểu nhu cầu/điều kiện | Event vào Discovery | Sang Proposal, Lost hoặc còn Open |
| **Proposal** | Đề xuất phương án/báo giá | Event vào Proposal | Sang Negotiation, Won trực tiếp, Lost hoặc Open |
| **Negotiation** | Thương lượng điều kiện | Event vào Negotiation | Won hoặc Open trong ví dụ |
| **Won** | Cơ hội đóng thành công | Event terminal | Không tính duration ở terminal |
| **Lost** | Cơ hội đóng thất bại | Event terminal | Không tính duration ở terminal |

**Stage entry** là một sự kiện với thời gian thực; **current stage** chỉ cho biết vị trí tại snapshot. Lấy `current_stage=Negotiation` rồi giả định khách đã ở đó từ lúc tạo cơ hội sẽ tính sai thời gian Discovery/Proposal.

### 2.3. Hai khái niệm thời gian không được trộn

1. **Opportunity age/time to close:** từ `created_at` tới `closed_at` hoặc tới cutoff nếu chưa đóng.
2. **Stage duration:** từ `entered_at` của một **episode giai đoạn** tới `exited_at` của episode đó, hoặc **stage age tại cutoff** nếu chưa ra stage.

Trong mô phỏng, thời gian tính theo **ngày chính xác** (24 giờ), không phải “số ngày làm việc” hay khoảng cách giữa hai số ngày lịch khi bỏ giờ. Nếu nghiệp vụ dùng giờ làm việc, cần lịch ngày nghỉ/múi giờ và công thức khác.

## 3. Bộ dữ liệu giả lập 24 opportunity, tự chứa

### 3.1. Mã trạng thái và đường đi

Để người học có thể tái tạo chính xác, bảng dùng các mã **chỉ phục vụ tạo dữ liệu**:

| Mã | Đường đi đến cutoff | Ngày ra stage/kết thúc |
| --- | --- | --- |
| `LQ` | Qualified → Lost | Lost **D2** |
| `LD` | Qualified → Discovery → Lost | Discovery D3, Lost **D7** |
| `LP` | Qualified → Discovery → Proposal → Lost | Discovery D3, Proposal D8, Lost **D12** |
| `WP` | Qualified → Discovery → Proposal → Won | Discovery D3, Proposal D8, Won **D13** |
| `WN` | Qualified → Discovery → Proposal → Negotiation → Won | D3, D8, D15, Won **D25** |
| `OQ` | Qualified còn Open | Qualified từ **D0** |
| `OD` | Qualified → Discovery còn Open | Discovery từ **D3** |
| `OP` | Qualified → Discovery → Proposal còn Open | Proposal từ **D8** |
| `ON` | Qualified → Discovery → Proposal → Negotiation còn Open | Negotiation từ **D15** |

Mọi dòng vào Qualified tại D0. Ký hiệu **Dk** nghĩa là **k×24 giờ sau t0**, nên D25 là **26/07/2026 00:00 UTC**, D45 là **15/08/2026 00:00 UTC**.

### 3.2. Danh sách tất cả cơ hội

| Opportunity | Lead source | Mã đường đi | Trạng thái tại D45 | Giá trị tại tạo, triệu VND |
| --- | --- | --- | --- | ---: |
| **O01** | Inbound | LQ | Lost | 100 |
| **O02** | Inbound | LD | Lost | 100 |
| **O03** | Inbound | LP | Lost | 100 |
| **O04** | Inbound | WP | Won | 100 |
| **O05–O10** (6 cơ hội) | Inbound | WN | Won (6) | 100 mỗi cơ hội |
| **O11** | Inbound | ON | Open/Negotiation | 100 |
| **O12** | Inbound | OP | Open/Proposal | 100 |
| **O13–O14** (2) | Outbound | LQ | Lost (2) | 200 mỗi cơ hội |
| **O15–O17** (3) | Outbound | LD | Lost (3) | 200 mỗi cơ hội |
| **O18–O19** (2) | Outbound | LP | Lost (2) | 200 mỗi cơ hội |
| **O20** | Outbound | WP | Won | 200 |
| **O21–O22** (2) | Outbound | WN | Won (2) | 200 mỗi cơ hội |
| **O23** | Outbound | OD | Open/Discovery | 200 |
| **O24** | Outbound | OQ | Open/Qualified | 200 |

**Kiểm đếm:**

- Inbound: **12 = 7 Won + 3 Lost + 2 Open**.
- Outbound: **12 = 3 Won + 7 Lost + 2 Open**.
- Toàn bộ: **24 = 10 Won + 10 Lost + 4 Open**.
- Có **2 cơ hội Won trực tiếp từ Proposal** (O04, O20) và **8 Won từ Negotiation**.
- Không có cơ hội nào bị lặp hoặc tham gia hai nguồn lead.

### 3.3. Các giá trị deal amount không phải revenue

Tổng pipeline face value tại t0:

\[
12\times100+12\times200
=\boxed{3600\text{ triệu VND}}.
\]

Nhưng chỉ có 10 Won theo trạng thái CRM. **“Giá trị Won” của opportunity** chưa đồng nghĩa doanh thu được ghi nhận: còn tùy hợp đồng, thực hiện dịch vụ, hoàn/hủy, loại tiền, thời điểm xuất hóa đơn và chuẩn kế toán.

## 4. Ba định nghĩa tỷ lệ thắng, ba câu hỏi

### 4.1. Closed-deal win rate

Đây là KPI thường thấy trong dashboard sales:

\[
\boxed{
WR_{\mathrm{closed}}=
\frac{N_{\mathrm{Won}}}
{N_{\mathrm{Won}}+N_{\mathrm{Lost}}}.
}
\]

Ở snapshot:

\[
WR_{\mathrm{closed}}=\frac{10}{10+10}
=\boxed{50\%}.
\]

**Mẫu số chỉ gồm closed deals**. Nó trả lời: trong các cơ hội đã đóng **được quan sát tại cutoff**, bao nhiêu phần trăm đóng ở Won?

**Giới hạn:** nếu các cơ hội khó mất nhiều thời gian hơn, tập closed có thể nghiêng về những deal dễ chốt nhanh; KPI này có thể chịu **selection bias từ thời gian đóng** và không phải xác suất thắng cuối cùng của mọi cơ hội được tạo.

### 4.2. Won trên toàn cohort được tạo, tính tới cutoff

\[
\boxed{
WR_{\mathrm{won\ as\ of}}(t)=
\frac{N_{\mathrm{Won\ by}\ t}}{N_{\mathrm{Created\ in\ cohort}}}.
}
\]

Tại D45:

\[
WR_{\mathrm{won\ as\ of}}(45)=\frac{10}{24}
=\boxed{41{,}67\%}.
\]

Trong 24 deal có 4 vẫn Open: **41,67% là tỷ lệ đã thắng quan sát được tới D45**, **không** phải tỷ lệ thắng cuối cùng. Không được gán 4 Open thành Lost.

Nếu cohort ngày càng cũ, tỷ lệ đã Won có thể tăng khi những cơ hội Open chốt. Với nhóm được tạo gần cutoff, tỷ lệ Won-as-of thấp có thể chỉ do **thiếu thời gian theo dõi**.

### 4.3. Win rate theo giá trị các cơ hội đã đóng

Nếu `amount_at_created` cố định và mỗi opportunity có tiền:

\[
\boxed{
WR_{\mathrm{closed,value}}=
\frac{\sum_{\mathrm{Won}} amount_i}
{\sum_{\mathrm{Won}\cup\mathrm{Lost}} amount_i}.
}
\]

Trong bộ dữ liệu:

- Giá trị Won Inbound: \(7\times100=\) **700 triệu VND**.
- Giá trị Won Outbound: \(3\times200=\) **600 triệu VND**.
- Tổng Won: **1.300 triệu VND**.
- Giá trị Lost Inbound: \(3\times100=\) **300 triệu VND**.
- Giá trị Lost Outbound: \(7\times200=\) **1.400 triệu VND**.
- Tổng Lost: **1.700 triệu VND**.

Do đó:

\[
WR_{\mathrm{closed,value}}=
\frac{1300}{1300+1700}
=\boxed{43{,}33\%}.
\]

**50% theo số lượng** và **43,33% theo giá trị** đều đúng với **định nghĩa riêng**. Không được dùng cùng tên trống `win_rate` trong schema mà không ghi số lượng hay value-weighted.

**Cảnh báo:** value-weighted win rate dựa giá trị cơ hội **tại t0** đã đóng, không phải tỷ lệ realized revenue. Nếu amount update sau khi biết Won/Lost, phép so theo amount cuối có thể bị **post-outcome leakage** hoặc thiên lệch thương lượng.

### 4.4. Bảng tổng đối chiếu

| Chỉ số | Tử | Mẫu | Kết quả | Được suy ra |
| --- | ---: | ---: | ---: | --- |
| **Closed-deal WR** | 10 Won | 20 Won+Lost | **50,00%** | Tỷ trọng thắng trên cơ hội đã đóng |
| **Won-as-of/cohort** | 10 Won | 24 created | **41,67%** | Đã ghi nhận Won đến D45 |
| **Value-weighted closed WR** | 1.300 m VND | 3.000 m VND closed amount | **43,33%** | Tỷ trọng giá trị cơ hội thắng trong pool đã đóng |
| **Open share** | 4 Open | 24 created | **16,67%** | Phần cohort chưa xác định outcome cuối |
| **Open face value share** | 600 m VND Open | 3.600 m VND created | **16,67%** | Giá trị cơ hội còn mở tại D45 |

Việc open count share và open value share cùng 16,67% trong ví dụ là **trùng hợp của bộ số**, không phải quy luật.

## 5. Theo nguồn Inbound/Outbound: đừng nhầm khác biệt với tác động

| Nguồn lead tại t0 | Created | Won | Lost | Open | Closed-deal WR | Won-as-of |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| **Inbound** | 12 | 7 | 3 | 2 | **7/10 = 70%** | **7/12 = 58,33%** |
| **Outbound** | 12 | 3 | 7 | 2 | **3/10 = 30%** | **3/12 = 25%** |
| **Tổng** | 24 | 10 | 10 | 4 | **50%** | **41,67%** |

Khác biệt closed-deal WR **40 điểm phần trăm** (70% − 30%). Nhưng **không thể nói** “Inbound gây tỷ lệ thắng cao hơn Outbound 40 pp”:

- Người tự đến có thể có ý định mua cao hơn từ đầu.
- Deal Outbound có giá trị lớn hơn trong mô phỏng.
- Hai nguồn có thể khác ở quy mô, loại đối tác, khả năng nhận cuộc gọi.
- Có thể khác **thời gian đóng**, nên các deal đã chốt chưa đại diện toàn cohort.
- CRM coding, thông tin thiếu và chính sách attribution có thể lệch giữa nguồn.

**Cỡ mẫu chỉ 12 cơ hội/nguồn**; các tỷ lệ mô phỏng không nên dùng để ra quyết định ngân sách hoặc đánh giá nhân sự thật.

### 5.1. Chọn cohort theo ngày tạo hay theo ngày đóng?

Hai câu hỏi khác nhau:

1. **Created cohort:** toàn bộ opportunity tạo trong tháng 7, theo dõi outcome cho tới D45/D90/... → dùng để hiểu **hành trình và kết quả của đầu vào sales**.
2. **Closed period:** các opportunity đóng trong tháng 8, dù tạo từ các tháng trước → dùng để hiểu **kết quả chốt trong kỳ báo cáo**.

Một nhóm đóng trong tháng 8 có thể chứa nhiều deal tạo rất lâu trước đó. **Không lấy Won đóng tháng 8 chia opportunity tạo tháng 8** và gọi đó là win rate, trừ khi đã chứng minh cùng cohort/phân tích mục đích đặc biệt.

Trong ví dụ, **mọi deal được tạo cùng t0** và các deal đã đóng đều chốt trước D25; vì vậy không có sự trộn cohort. Dữ liệu thật hiếm khi đơn giản như vậy.

## 6. Python: tạo 24 opportunity và event log nguyên vẹn

Đoạn Python sau **tự chứa**, không cần CSV hay hệ thống CRM. Nó tạo `opps` (mỗi opportunity một dòng) và `events` (mỗi stage transition một dòng).

~~~python
import pandas as pd
import numpy as np

t0 = pd.Timestamp("2026-07-01T00:00:00Z")
cutoff = pd.Timestamp("2026-08-15T00:00:00Z")

# 24 path codes theo bảng ở mục 3; 12 Inbound trước.
codes = (
    ["LQ", "LD", "LP", "WP"]
    + ["WN"] * 6
    + ["ON", "OP"]
    + ["LQ"] * 2
    + ["LD"] * 3
    + ["LP"] * 2
    + ["WP"]
    + ["WN"] * 2
    + ["OD", "OQ"]
)

assert len(codes) == 24

opps = pd.DataFrame({
    "opp_id": [f"O{i:02d}" for i in range(1, 25)],
    "source": ["Inbound"] * 12 + ["Outbound"] * 12,
    "created_at": t0,
    # Opportunity face value at t0 (million VND).
    "amount_at_created_m": [100.0] * 12 + [200.0] * 12,
    "synthetic_path_code": codes,
})

# Event sequence per synthetic path; offsets are days after t0.
paths = {
    "LQ": [("Qualified", 0), ("Lost", 2)],
    "LD": [
        ("Qualified", 0), ("Discovery", 3), ("Lost", 7)
    ],
    "LP": [
        ("Qualified", 0), ("Discovery", 3),
        ("Proposal", 8), ("Lost", 12)
    ],
    "WP": [
        ("Qualified", 0), ("Discovery", 3),
        ("Proposal", 8), ("Won", 13)
    ],
    "WN": [
        ("Qualified", 0), ("Discovery", 3),
        ("Proposal", 8), ("Negotiation", 15),
        ("Won", 25)
    ],
    "OQ": [("Qualified", 0)],
    "OD": [("Qualified", 0), ("Discovery", 3)],
    "OP": [
        ("Qualified", 0), ("Discovery", 3),
        ("Proposal", 8)
    ],
    "ON": [
        ("Qualified", 0), ("Discovery", 3),
        ("Proposal", 8), ("Negotiation", 15)
    ],
}

event_rows = []
for r in opps.itertuples(index=False):
    for stage, day_offset in paths[r.synthetic_path_code]:
        event_rows.append({
            "event_id": f"E{len(event_rows)+1:03d}",
            "opp_id": r.opp_id,
            "event_ts": t0 + pd.Timedelta(days=day_offset),
            "entered_stage": stage,
        })

events = pd.DataFrame(event_rows)
STAGES = ["Qualified", "Discovery", "Proposal", "Negotiation"]
TERMINAL = ["Won", "Lost"]

assert opps["opp_id"].is_unique
assert events["event_id"].is_unique
assert events["opp_id"].isin(opps["opp_id"]).all()
assert (events["event_ts"] < cutoff).all()
assert (events["event_ts"] >= t0).all()

print(opps.groupby(["source","synthetic_path_code"]).size())
print(events.head(15).to_string(index=False))
~~~

### 6.1. Tại sao tách opportunity fact và event history?

`opps` giữ các thuộc tính tại t0, như nguồn và face value. `events` giữ **mốc vào stage** và terminal status. Một opportunity đi qua ba stage có **ba hoặc nhiều events**, nhưng vẫn chỉ **một opportunity** trong mẫu số win rate.

Không join `opps` vào `events` rồi `COUNT(*)` như số deal, vì khi đó cơ hội qua nhiều stage được đếm nhiều lần. Cần `COUNT(DISTINCT opp_id)` đúng phạm vi hoặc tổng hợp trước về opportunity grain.

### 6.2. Mã tạo dữ liệu không phải feature production

`synthetic_path_code` cho biết toàn bộ hành trình **đã được thiết kế trong mô phỏng**; nó tiết lộ outcome. Không dùng code này để dự báo khả năng Won tại t0 hoặc như một thuộc tính account có thật.

## 7. Python: tái dựng trạng thái as-of và tỷ lệ thắng

Lấy **event mới nhất theo event-time** nhưng chỉ trong các events có `event_ts < cutoff`. Khi event_ts bằng nhau, cần thứ tự hiệu lực/tie-breaker chính thức; mã giả lập có event_ts tăng trong mỗi opportunity.

~~~python
import pandas as pd
import numpy as np

history = (
    events.loc[events["event_ts"] < cutoff]
    .sort_values(["opp_id", "event_ts", "event_id"])
    .copy()
)

latest_event = (
    history.groupby("opp_id", as_index=False)
    .tail(1)
    [["opp_id", "event_ts", "entered_stage"]]
    .rename(columns={
        "event_ts": "latest_stage_entered_at",
        "entered_stage": "stage_as_of",
    })
)

snapshot = opps.merge(
    latest_event, on="opp_id",
    how="left", validate="one_to_one"
)

assert len(snapshot) == 24
assert snapshot["stage_as_of"].notna().all()

snapshot["status_as_of"] = np.select(
    [
        snapshot["stage_as_of"].eq("Won"),
        snapshot["stage_as_of"].eq("Lost"),
    ],
    ["Won", "Lost"],
    default="Open",
)

status_counts = (
    snapshot["status_as_of"]
    .value_counts()
    .reindex(["Won","Lost","Open"], fill_value=0)
)

assert status_counts.to_dict() == {
    "Won": 10, "Lost": 10, "Open": 4
}

closed = snapshot.loc[
    snapshot["status_as_of"].isin(["Won","Lost"])
].copy()

count_wr = (
    closed["status_as_of"].eq("Won").sum() / len(closed)
)
won_as_of = (
    snapshot["status_as_of"].eq("Won").sum()
    / len(snapshot)
)

won_value = snapshot.loc[
    snapshot["status_as_of"].eq("Won"),
    "amount_at_created_m"
].sum()
lost_value = snapshot.loc[
    snapshot["status_as_of"].eq("Lost"),
    "amount_at_created_m"
].sum()
open_value = snapshot.loc[
    snapshot["status_as_of"].eq("Open"),
    "amount_at_created_m"
].sum()

value_wr = won_value / (won_value+lost_value)

assert np.isclose(count_wr, 0.5)
assert np.isclose(won_as_of, 10/24)
assert np.isclose(won_value, 1300)
assert np.isclose(lost_value, 1700)
assert np.isclose(open_value, 600)
assert np.isclose(value_wr, 1300/3000)

print(status_counts)
print({
    "closed_count_win_rate":count_wr,
    "won_by_cutoff_per_created":won_as_of,
    "closed_value_win_rate":value_wr,
})
~~~

### 7.1. Theo nguồn và điều kiện tạo nhóm

~~~python
counts = (
    snapshot.assign(
        won=snapshot["status_as_of"].eq("Won"),
        lost=snapshot["status_as_of"].eq("Lost"),
        open_=snapshot["status_as_of"].eq("Open"),
    )
    .groupby("source")
    .agg(
        created=("opp_id","nunique"),
        won=("won","sum"),
        lost=("lost","sum"),
        open_=("open_","sum"),
    )
)

counts["closed"] = counts["won"]+counts["lost"]
counts["closed_deal_wr"] = counts["won"]/counts["closed"]
counts["won_as_of_created"] = (
    counts["won"]/counts["created"]
)

assert counts.loc["Inbound", "won"] == 7
assert counts.loc["Outbound", "won"] == 3
assert counts.loc["Inbound", "lost"] == 3
assert counts.loc["Outbound", "lost"] == 7
assert np.isclose(
    counts.loc["Inbound","closed_deal_wr"],0.70
)
assert np.isclose(
    counts.loc["Outbound","closed_deal_wr"],0.30
)

print(counts)
~~~

**Nếu một group không có closed deals**, closed-deal win rate **không xác định**, không thể điền 0 và gọi group “chưa thắng lần nào trong deal đã đóng”. Các nhóm có sample nhỏ phải báo số deal và không so chỉ bằng phần trăm.

## 8. Đo thời gian chốt: calendar days, không phải tuổi stage

### 8.1. Opportunity cycle time

Với deal đã đóng \(i\):

\[
\boxed{
T_i^{close}=
\frac{\mathrm{closed\_at}_i-\mathrm{created\_at}_i}
{24\text{ giờ}}
}
\]

Đơn vị: **ngày 24 giờ**. Trong ví dụ D2=2 ngày, D7=7 ngày...

Với deal còn Open, không có `closed_at`. Quan sát thời gian hiện tại:

\[
\boxed{
T_i^{observed}=
\frac{\mathrm{cutoff}-\mathrm{created\_at}_i}
{24\text{ giờ}}=45\text{ ngày}.
}
\]

**Không thay `closed_at` bằng cutoff để gọi cơ hội Open là đã đóng 45 ngày.** Đây chỉ là **thời gian theo dõi tới thời điểm kiểm duyệt phải (right censoring)**.

### 8.2. Kết quả từ 20 deal đã đóng

| Loại kết thúc | Số deal | Thời gian sau t0 | Tổng deal-days |
| --- | ---: | --- | ---: |
| **Lost tại Qualified** | 3 | 2 ngày | **6** |
| **Lost tại Discovery** | 4 | 7 ngày | **28** |
| **Lost tại Proposal** | 3 | 12 ngày | **36** |
| **Won tại Proposal** | 2 | 13 ngày | **26** |
| **Won tại Negotiation** | 8 | 25 ngày | **200** |
| **Tổng closed** | **20** | | **296** |

Thời gian chốt **trung bình trong nhóm đã đóng**:

\[
\overline{T}_{closed}
=\frac{296}{20}
=\boxed{14{,}8\text{ ngày}}.
\]

Thời gian chốt cho **Won**:

\[
\overline{T}_{Won}
=\frac{2(13)+8(25)}{10}
=\frac{226}{10}
=\boxed{22{,}6\text{ ngày}}.
\]

Cho **Lost**:

\[
\overline{T}_{Lost}
=\frac{3(2)+4(7)+3(12)}{10}
=\frac{70}{10}
=\boxed{7{,}0\text{ ngày}}.
\]

Như vậy **Won tốn thời gian hơn Lost** trong mô phỏng, vì nhiều deal Lost bị loại sớm. Không được kết luận **kéo dài cuộc thương lượng gây tăng khả năng thắng** — các deal tiếp tục thương lượng là tập đã được chọn.

### 8.3. Median và distribution

Các deal đóng có thời gian sorted:

- D2: 3 deal.
- D7: 4 deal.
- D12: 3 deal.
- D13: 2 deal.
- D25: 8 deal.

Có 20 deal, median là trung bình vị trí thứ 10 (12 ngày) và thứ 11 (13 ngày):

\[
\boxed{\mathrm{Median}_{closed}=12{,}5\text{ ngày}}.
\]

Median among Won = **25 ngày**; median among Lost = **7 ngày**.

**Mean dễ bị kéo bởi deal chốt rất muộn.** Báo thêm median/P75/P90, nhóm Won/Lost, số lượng và thời gian theo dõi. Nếu một nhóm có nhiều deal Open, median closed có thể không phản ánh quãng thời gian của toàn cohort.

## 9. Python: tính time-to-close và tuổi opportunity còn mở

~~~python
import numpy as np

snapshot["duration_observed_days"] = (
    np.where(
        snapshot["status_as_of"].eq("Open"),
        (cutoff-snapshot["created_at"]).dt.total_seconds()/86400,
        (
            snapshot["latest_stage_entered_at"]
            - snapshot["created_at"]
        ).dt.total_seconds()/86400,
    )
)

# 'observed duration' dùng cutoff cho Open,
# nhưng chỉ lấy time_to_close ở deal terminal.
snapshot["time_to_close_days"] = (
    snapshot["duration_observed_days"]
    .where(snapshot["status_as_of"].isin(["Won","Lost"]))
)

closed_times = snapshot.loc[
    snapshot["status_as_of"].isin(["Won","Lost"]),
    ["opp_id","status_as_of","time_to_close_days"]
]

assert np.isclose(
    closed_times["time_to_close_days"].mean(),14.8
)
assert np.isclose(
    closed_times["time_to_close_days"].median(),12.5
)
assert np.isclose(
    closed_times.loc[
        closed_times["status_as_of"].eq("Won"),
        "time_to_close_days"
    ].mean(),22.6
)
assert np.isclose(
    closed_times.loc[
        closed_times["status_as_of"].eq("Lost"),
        "time_to_close_days"
    ].mean(),7.0
)
assert (
    snapshot.loc[snapshot["status_as_of"].eq("Open"),
                 "time_to_close_days"].isna().all()
)
assert (
    snapshot.loc[snapshot["status_as_of"].eq("Open"),
                 "duration_observed_days"].eq(45).all()
)

print(closed_times.groupby("status_as_of")[
    "time_to_close_days"
].agg(["count","mean","median"]))
~~~

**Giới hạn:** nếu người dùng muốn “time to win” cho **cả cohort**, không được chỉ lấy trung bình 10 người đã Won rồi coi 22,6 là expected days for any new opportunity. Những người Lost **không thể** có Won tương lai trong quy trình terminal và những người Open còn chưa rõ kết quả. Đây là bài toán **time-to-event với competing risks**, không chỉ bài toán mean.

## 10. Tại sao phải xem từng giai đoạn?

Nếu chỉ nhìn 14,8 ngày trung bình khi đóng, sales leader không biết:

- Delay nằm ở giai đoạn Qualified hay Proposal?
- Bao nhiêu deal chưa đủ điều kiện chuyển Discovery?
- Bao nhiêu deal Won trực tiếp tại Proposal mà không cần Negotiation?
- Có bao nhiêu deal **đang bị kẹt** tại từng stage và đã ở đó bao lâu?
- Có phải Lost xuất hiện sớm làm average close time trông tốt hơn?

Để trả lời, cần **lịch sử stage events** ở đúng episode grain, không thể dùng bảng CRM chứa chỉ `current_stage` và `last_modified_at`.

### 10.1. Stage entry ≠ current stage

Một cơ hội đi:

`Qualified (D0) → Discovery (D3) → Proposal (D8) → Negotiation (D15) → Won (D25)`.

Thời gian stage:

- Qualified: **3 ngày**.
- Discovery: **5 ngày**.
- Proposal: **7 ngày**.
- Negotiation: **10 ngày**.

Tổng:

\[
3+5+7+10=25\text{ ngày}
\]

trùng thời gian close trong **trường hợp tiến một chiều, không gap** này.

Với hệ thống thực có pause, “On hold”, stage re-entry, đổi owner hoặc backdated events, không được áp luôn phép cộng này nếu chưa định nghĩa chính sách tính thời gian.

### 10.2. Sự kiện đầu vào và sự kiện đầu ra

| Opportunity | Stage | Entered day | Exited day | Duration |
| --- | --- | ---: | ---: | ---: |
| O01 | Qualified | 0 | Lost D2 | **2** |
| O02 | Qualified | 0 | Discovery D3 | **3** |
| O02 | Discovery | 3 | Lost D7 | **4** |
| O03 | Proposal | 8 | Lost D12 | **4** |
| O04 | Proposal | 8 | Won D13 | **5** |
| O05 | Proposal | 8 | Negotiation D15 | **7** |
| O05 | Negotiation | 15 | Won D25 | **10** |
| O11 | Negotiation | 15 | **chưa có exit** | **censored tại D45** |

Dòng O11 là **đã ở Negotiation 30 ngày tại cutoff**, không phải một duration **đã hoàn tất 30 ngày**; không trộn vào mean completed stage duration.

## 11. Stage-level funnel: mẫu số chuyển giai đoạn và terminal outcomes

Từ 24 opportunity, số **từng đi vào** các stages:

| Stage | Entered | Sang stage kế tiếp | Won trực tiếp từ stage | Lost từ stage | Còn Open trong stage tại D45 |
| --- | ---: | ---: | ---: | ---: | ---: |
| **Qualified** | **24** | **20** → Discovery | **0** | **3** | **1** |
| **Discovery** | **20** | **15** → Proposal | **0** | **4** | **1** |
| **Proposal** | **15** | **9** → Negotiation | **2** | **3** | **1** |
| **Negotiation** | **9** | **0** | **8** | **0** | **1** |

**Đối soát từng dòng:**

\[
24=20+0+3+1,\quad
20=15+0+4+1,
\]

\[
15=9+2+3+1,\quad
9=0+8+0+1.
\]

Mỗi dòng mô tả **một cohort đã vào stage đó**; khác với phép tính số deal ở current stage tại snapshot. Các stage-entry cohorts lồng nhau, nên **không cộng 24+20+15+9 làm số opportunity duy nhất**.

### 11.1. Progression rate và successful-exit rate khác nhau

**Đến đúng stage kế tiếp** trên toàn số đã vào stage:

\[
Progression_{Q\to D}=\frac{20}{24}=\boxed{83{,}33\%}.
\]

\[
Progression_{D\to P}=\frac{15}{20}=\boxed{75{,}00\%}.
\]

\[
Progression_{P\to N}=\frac{9}{15}=\boxed{60{,}00\%}.
\]

Đối với Proposal, **2 deal Won trực tiếp** là thành công nghiệp vụ nhưng không đi sang Negotiation. Nếu KPI là **ra stage theo hướng tích cực (next stage hoặc Won)**:

\[
SuccessExit_{Proposal}=
\frac{9+2}{15}=\boxed{73{,}33\%}.
\]

Đối với Negotiation, success là Won:

\[
SuccessExit_{Negotiation}
=\frac{8}{9}=\boxed{88{,}89\%}.
\]

**Không gọi 9/15 là “Proposal win rate”**: đó là tỷ lệ sang Negotiation. Cũng không gọi 11/15 là xác suất cuối cùng Won sau Proposal, vì 9 deal tiếp tục Negotiation có thể về sau Lost trong dữ liệu khác.

### 11.2. Cần thận trọng với denominator chỉ những người đã rời stage

Nếu bỏ tất cả Open khỏi mẫu số stage và tính **success/observed exits**:

| Stage | Observed exits | Positive exits | Positive/exit |
| --- | ---: | ---: | ---: |
| Qualified | 23 | 20 | **86,96%** |
| Discovery | 19 | 15 | **78,95%** |
| Proposal | 14 | 11 | **78,57%** |
| Negotiation | 8 | 8 | **100%** |

Tỷ lệ **Negotiation positive among exits =100%** nghe hoàn hảo, nhưng còn **1 deal đang Open 30 ngày** tại stage. Bỏ open và coi kết quả này là “xác suất chắc chắn thắng ở Negotiation” là **selection do chỉ quan sát người đã exit**.

Báo cả:

- **N entered**.
- **N positive / negative / open**.
- **Duration của những người exit**.
- **Tuổi của những người open**.
- **Cửa sổ theo dõi**.

### 11.3. “Won sau khi từng đến stage” là KPI khác

Với cutoff D45:

- Từng vào Qualified: **10 Won / 24 = 41,67%**.
- Từng vào Discovery: **10 Won / 20 = 50%**.
- Từng vào Proposal: **10 Won / 15 = 66,67%**.
- Từng vào Negotiation: **8 Won / 9 = 88,89%**.

Đây là **Won-as-of trong từng stage-entry cohort**, không phải tỷ lệ chuyển stage ở trên, không phải xác suất Won cuối cùng của mọi account. Các nhóm đã vào stage sâu **được chọn theo tiến trình trước đó**; tỷ lệ Won có xu hướng cao hơn không chứng minh việc “đẩy deal sang stage sâu” sẽ làm nó thắng.

## 12. Python: stage episodes, exits và bottleneck

### 12.1. Ghép event kế tiếp trong từng opportunity

Mọi dòng thuộc một episode stage; event tiếp theo đánh dấu **kết thúc episode trước**.

~~~python
import pandas as pd
import numpy as np

ordered = history.sort_values(
    ["opp_id","event_ts","event_id"]
).copy()

ordered["next_stage"] = (
    ordered.groupby("opp_id")["entered_stage"]
    .shift(-1)
)
ordered["next_ts"] = (
    ordered.groupby("opp_id")["event_ts"]
    .shift(-1)
)

episodes = ordered.loc[
    ordered["entered_stage"].isin(STAGES)
].copy()

episodes["exit_observed"] = episodes["next_ts"].notna()
episodes["duration_if_exited_days"] = (
    (episodes["next_ts"]-episodes["event_ts"])
    .dt.total_seconds()/86400
)
episodes["age_at_cutoff_days"] = (
    (cutoff-episodes["event_ts"])
    .dt.total_seconds()/86400
)

# Positive exit ở từng stage: next stage OR Won.
positive_destinations = {
    "Qualified": {"Discovery"},
    "Discovery": {"Proposal"},
    "Proposal": {"Negotiation","Won"},
    "Negotiation": {"Won"},
}

episodes["positive_exit"] = [
    next_stage in positive_destinations[stage]
    if pd.notna(next_stage) else False
    for stage, next_stage in zip(
        episodes["entered_stage"],episodes["next_stage"]
    )
]
episodes["lost_exit"] = episodes["next_stage"].eq("Lost")
episodes["open_censored"] = episodes["next_stage"].isna()

# Chỉ ví dụ tiến một chiều, mỗi opp vào mỗi stage tối đa 1 lần.
assert not episodes.duplicated(
    ["opp_id","entered_stage"]
).any()

assert len(episodes) == 24+20+15+9
assert episodes["open_censored"].sum() == 4
assert not (
    episodes["positive_exit"] & episodes["lost_exit"]
).any()
assert (
    episodes["positive_exit"].sum()
    + episodes["lost_exit"].sum()
    + episodes["open_censored"].sum()
) == len(episodes)

print(episodes[[
    "opp_id","entered_stage","event_ts",
    "next_stage","next_ts",
    "duration_if_exited_days",
    "age_at_cutoff_days",
]].head(14))
~~~

**Khái niệm cốt lõi:** `next_ts` của một stage episode là timestamp **event rời stage**, không nhất thiết là Won/Lost. Để tính **opportunity time-to-close**, phải lấy event terminal Won/Lost từ snapshot, không cộng tùy tiện các episode thiếu.

### 12.2. Tỷ lệ và mean duration theo stage

~~~python
stage_summary = (
    episodes.groupby("entered_stage")
    .agg(
        stage_episodes=("opp_id","size"),
        unique_opp_entered=("opp_id","nunique"),
        observed_exits=("exit_observed","sum"),
        positive_exits=("positive_exit","sum"),
        lost_exits=("lost_exit","sum"),
        still_open=("open_censored","sum"),
        mean_days_among_exits=(
            "duration_if_exited_days","mean"
        ),
    )
    .reindex(STAGES)
)

stage_summary["positive_per_entered"] = (
    stage_summary["positive_exits"]
    / stage_summary["unique_opp_entered"]
)
stage_summary["positive_per_exited"] = (
    stage_summary["positive_exits"]
    / stage_summary["observed_exits"]
)

assert stage_summary["unique_opp_entered"].tolist() == [
    24,20,15,9
]
assert stage_summary["observed_exits"].tolist() == [
    23,19,14,8
]
assert stage_summary["positive_exits"].tolist() == [
    20,15,11,8
]
assert stage_summary["lost_exits"].tolist() == [
    3,4,3,0
]
assert stage_summary["still_open"].tolist() == [
    1,1,1,1
]
assert np.allclose(
    stage_summary["mean_days_among_exits"].to_numpy(),
    [66/23,91/19,85/14,10]
)

print(stage_summary.round(4))
~~~

**Trong bài, “positive”** không nhất thiết là **Won ngay**: Qualified/Discovery positive chỉ là chuyển stage, Proposal positive là Negotiation **hoặc Won**, Negotiation positive mới là Won. Khi đặt tên dashboard, phải ghi định nghĩa để người dùng không nhầm các tỷ lệ là cùng một win rate.

### 12.3. Tính tuổi của bốn cơ hội đang mở tại cutoff

~~~python
pending_stages = episodes.loc[
    episodes["open_censored"],
    ["opp_id","entered_stage","age_at_cutoff_days"]
].copy()

pending_stages = pending_stages.sort_values(
    "entered_stage"
)

print(pending_stages)

assert set(pending_stages["opp_id"]) == {
    "O11","O12","O23","O24"
}
assert set(pending_stages["age_at_cutoff_days"]) == {
    30,37,42,45
}
~~~

Các tuổi Open đúng theo stage:

- **O24, Qualified từ D0:** 45 ngày.
- **O23, Discovery từ D3:** 42 ngày.
- **O12, Proposal từ D8:** 37 ngày.
- **O11, Negotiation từ D15:** 30 ngày.

**Không đưa những tuổi đó vào mean completed stage durations** và không gọi các opportunity này Lost.

### 12.4. Số ngày đã hoàn tất ở từng stage

| Stage | Những episode đã exit | Tổng days của episode đã exit | Mean completed duration |
| --- | ---: | ---: | ---: |
| Qualified | **23** | \(3×2+20×3=\) **66** | \(66/23≈\) **2,87 ngày** |
| Discovery | **19** | \(4×4+15×5=\) **91** | \(91/19≈\) **4,79 ngày** |
| Proposal | **14** | \(3×4+2×5+9×7=\) **85** | \(85/14≈\) **6,07 ngày** |
| Negotiation | **8** | \(8×10=\) **80** | **10,00 ngày** |

Mean completed stage duration là **trung bình trên các episode đã exit**. Khi các deal khó vẫn Open, nó có thể thấp giả so với phân phối thời gian cuối cùng cần để exit stage. **Một stage có mean duration ngắn không nhất thiết tốt:** nó có thể có nhiều Lost nhanh; cần xem **exit reason** cùng duration.

### 12.5. Đo “stale opportunity” để tác nghiệp

Nếu sales operations đặt ngưỡng rà soát **14 ngày trong stage** (ngưỡng minh họa, không phải chuẩn ngành), cả bốn opportunity Open của mô phỏng đều đã vượt ngưỡng.

Nhưng phân loại “stale” là **rule triage cho sales team**, không phải bằng chứng khách chắc chắn Lost. Nên kèm:

- Opportunity ID, owner, stage, last meaningful customer activity.
- Age in current stage và expected next action date.
- Deal amount/priority, nguồn lead.
- Lý do tồn đọng nếu CRM có mã sự kiện đáng tin.
- Policy liên hệ và quyền dữ liệu.

Một deal Negotiation đang chờ pháp lý có thể cần xử lý khác một deal Qualified không liên hệ được. Không tự động đóng Lost chỉ vì số ngày vượt ngưỡng.


## 13. Right censoring: deal Open không phải deal chưa bao giờ chốt

### 13.1. Sự khác nhau giữa dữ liệu chưa đủ và outcome bằng 0

Một deal O11 vào Negotiation D15, tại D45 vẫn Open. Ta biết:

\[
T^{Negotiation}_{O11}>30\text{ ngày}
\]

theo nghĩa **chưa có sự kiện exit trong 30 ngày quan sát tại stage**.

Không biết:

- Nó sẽ Won ở D50 hay Lost ở D90?
- Nó có bị hủy hoặc đổi chủ sở hữu trong tương lai?
- Có sự kiện đến muộn chưa được ghi nhận?

Khi đo **time to any close**, O11 được theo dõi 45 ngày mà **chưa xảy ra event**, nên thời gian chính xác tới close **bị kiểm duyệt phải (right-censored)** ở 45 ngày. Cùng cơ chế áp dụng cho O12, O23, O24.

### 13.2. Event indicator và follow-up time

Với opportunity \(i\):

\[
Y_i=\min(T_i,C_i),\qquad
\delta_i=\mathbf1(T_i\le C_i),
\]

trong đó:

- \(T_i\) là thời gian thực đến kết thúc Won **hoặc** Lost.
- \(C_i\) là thời gian quan sát khả dụng tới cutoff (45 ngày cho mọi deal trong mô phỏng).
- \(Y_i\) là số ngày đã quan sát.
- \(\delta_i=1\) nếu đã đóng, \(0\) nếu còn Open tại cutoff.

Dữ liệu chính có:

- **20 events đóng:** \(\delta=1\).
- **4 right-censored:** \(\delta=0\), tất cả ở D45.

**Không điền \(T_i=45\) như một closure time của 4 deal Open.** Cũng không xóa họ khỏi cohort khi phân tích thời gian chốt tổng quát.

### 13.3. Kaplan–Meier cho “đến bất kỳ kết thúc Won/Lost”

Với endpoint **any close**, hai loại terminal Won và Lost đều là **event cùng loại** “đã đóng”. Kaplan–Meier (KM) ước lượng:

\[
\widehat S(t)=
\prod_{t_j\le t}
\left(1-\frac{d_j}{n_j}\right),
\]

với \(d_j\) là số kết thúc tại thời điểm \(t_j\) và \(n_j\) là số còn có nguy cơ (at risk) ngay trước đó.

Trong bộ số giả lập:

| Ngày | At risk ngay trước | Đã đóng tại ngày | Trong đó Won | Trong đó Lost | Survival chưa đóng sau ngày |
| --- | ---: | ---: | ---: | ---: | ---: |
| **D2** | **24** | **3** | 0 | 3 | **21/24 = 87,50%** |
| **D7** | **21** | **4** | 0 | 4 | **17/24 = 70,83%** |
| **D12** | **17** | **3** | 0 | 3 | **14/24 = 58,33%** |
| **D13** | **14** | **2** | 2 | 0 | **12/24 = 50,00%** |
| **D25** | **12** | **8** | 8 | 0 | **4/24 = 16,67%** |
| **D45** | **4** | **0** | 0 | 0 | 4 censored, không giảm survival |

Trong ví dụ **không có censoring trước D45**, nên product-limit rút về số chưa đóng/tổng ban đầu tại các thời điểm event.

**Median time-to-any-close KM** là thời điểm đầu tiên \(\widehat S(t)\le0,5\): **D13**. Điều này **khác** median **12,5 ngày** của **20 deal đã đóng**, vì median closed-only chỉ dùng mẫu đã chốt.

### 13.4. Caution về giả định KM

Một biểu đồ KM cần:

- Thời điểm cơ hội bắt đầu có nguy cơ rõ ràng.
- Censoring phù hợp với giả định **non-informative** có điều kiện (kiểm duyệt không báo trước outcome ngoài thông tin đã xét).
- Cùng metric event-time, đủ theo dõi, không lấy current stage làm ngày tạo.
- Xử lý cohort vào rải rác theo lịch, có thể phải phân tầng theo thời điểm tạo hoặc nguồn.
- Không tự ngoại suy đường cong sau thời điểm dữ liệu không còn người ở risk set.

Kết quả **13 ngày** không có nghĩa mọi cơ hội cuối cùng sẽ đóng trong 13 ngày; nó là **median của phân phối time-to-any-close ước lượng từ cohort và cửa sổ hiện có**.

## 14. Time-to-Won là competing-risks problem

Một cơ hội có thể kết thúc ở:

- **Won** (thành công).
- **Lost** (thất bại, terminal).
- **Chưa đóng tại cutoff**.

Nếu mục tiêu là “xác suất Won trong 30 ngày từ tạo”, Lost là **một outcome cạnh tranh**, bởi một opportunity đã Lost sẽ **không còn khả năng chuyển thành Won** trong quy trình không reopen của bài.

### 14.1. Vì sao KM treat Lost như censored là sai câu hỏi?

Một cách làm sai phổ biến:

> “Chỉ đếm Won là event và đánh dấu Lost như censored. Sau đó lấy 1−KM là tỷ lệ thắng cộng dồn.”

Cách làm này xem Lost như những deal đã dừng quan sát nhưng **vẫn có hazard Won như người chưa Lost**. Điều đó không phù hợp với xác suất Won trong thế giới có **competing terminal Lost**.

Trong dữ liệu minh họa:

- **10 Lost xảy ra trước D13** (D2:3, D7:4, D12:3).
- D13: **2 Won** trên **14** cơ hội chưa đóng.
- D25: **8 Won** trên **12** cơ hội còn chưa đóng ngay trước D25.

Nếu xem Lost như censored, Kaplan–Meier cho Won sẽ cho:

\[
1-\left(1-\frac{2}{14}\right)
\left(1-\frac{8}{12}\right)
=1-\frac{12}{14}\frac{4}{12}
=\boxed{\frac{10}{14}\approx71{,}43\%}.
\]

Nhưng observed cohort có **10 Won/24 = 41,67%** tại D45. Chênh lớn vì 10 Lost **không có cơ hội Won sau khi đóng Lost**.

**Không dùng 71,43% làm tỷ lệ Won đã quan sát hoặc dự báo không điều kiện trong mô phỏng.**

### 14.2. Cumulative incidence function (CIF)

Với cause-specific hazards \(h_W(t_j)\) cho Won và \(h_L(t_j)\) cho Lost, xác suất thắng tích lũy được ước lượng theo **Aalen–Johansen / competing risks**:

\[
\boxed{
\widehat F_W(t)
=
\sum_{t_j\le t}
\widehat S(t_j^-)
\frac{d_{W,j}}{n_j},
}
\]

trong đó \(\widehat S(t_j^-)\) là xác suất **chưa xảy ra bất kỳ terminal event** ngay trước \(t_j\).

Trong bài:

- D13: CIF Won \(= 2/24 \approx\) **8,33%**.
- D25: CIF Won \(= 10/24 \approx\) **41,67%**.
- D45: không có thêm event, CIF Won giữ **41,67%**, CIF Lost **10/24=41,67%**, Open **4/24=16,67%**.

Khi **không có censoring trước event** và mọi cơ hội có cùng ngày tạo như mô phỏng, CIF đơn giản bằng số Won tích lũy/tổng cohort tới thời điểm đó. Với staggered cohorts và censoring trước khi events xảy ra, cần estimator phù hợp, không chỉ cộng counts.

### 14.3. Stage success là multi-state analysis khi có đường đi phức tạp

Với stage-entry và terminal path một chiều, ta có thể xem pipeline như một **multi-state process**:

`Qualified → Discovery → Proposal → Negotiation → Won/Lost`, với nhánh `Proposal → Won`.

Nếu thêm:

- Proposal → Discovery (quay lại làm rõ nhu cầu).
- Negotiation → Proposal (sửa báo giá).
- Won → Reopened.
- On-hold/Parked.
- Deal split/merge.

Thì công thức funnel “mỗi opportunity vào mỗi stage một lần” không còn đủ. Cần **episode-level event history**, multi-state transitions và **chính sách terminal/reopen** trước khi tính xác suất chuyển stage hoặc thời gian.

### 14.4. Python tự tính KM cho any close và CIF cho Won

~~~python
import pandas as pd
import numpy as np

life = snapshot[[
    "opp_id","status_as_of","duration_observed_days"
]].copy()

event_days = sorted(
    life.loc[
        life["status_as_of"].ne("Open"),
        "duration_observed_days"
    ].unique()
)

survival = 1.0
cif_won = 0.0
cif_lost = 0.0
risk_rows = []

for day in event_days:
    at_risk = int(
        life["duration_observed_days"].ge(day).sum()
    )
    won_now = int((
        life["duration_observed_days"].eq(day)
        & life["status_as_of"].eq("Won")
    ).sum())
    lost_now = int((
        life["duration_observed_days"].eq(day)
        & life["status_as_of"].eq("Lost")
    ).sum())

    closed_now = won_now+lost_now
    before = survival

    cif_won += before*(won_now/at_risk)
    cif_lost += before*(lost_now/at_risk)
    survival *= (1-closed_now/at_risk)

    risk_rows.append({
        "day":day,
        "at_risk":at_risk,
        "new_won":won_now,
        "new_lost":lost_now,
        "survival_any_close":survival,
        "cif_won":cif_won,
        "cif_lost":cif_lost,
    })

risk = pd.DataFrame(risk_rows)

assert risk["at_risk"].tolist() == [24,21,17,14,12]
assert risk["new_lost"].tolist() == [3,4,3,0,0]
assert risk["new_won"].tolist() == [0,0,0,2,8]
assert np.allclose(
    risk["survival_any_close"].to_numpy(),
    [21/24,17/24,14/24,12/24,4/24],
)
assert np.isclose(risk["cif_won"].iloc[-1],10/24)
assert np.isclose(risk["cif_lost"].iloc[-1],10/24)

# KM median for time-to-any-terminal event:
km_median = risk.loc[
    risk["survival_any_close"].le(0.5),"day"
].iloc[0]
assert km_median == 13

print(risk.round(4))
print("KM median any close (days):",km_median)
~~~

Mã trên đơn giản vì **toàn bộ event đóng xảy ra trước bốn censoring ở D45**. Với production có censoring xen giữa và nhiều thời điểm nhập cohort, cần library survival/multi-state có hỗ trợ competing risks, cách xử lý ties và validation riêng.

### 14.5. Python đối chiếu phương pháp Won sai

~~~python
# Chỉ minh họa kết quả SAI nếu coi Lost là
# "ordinary censoring" cho một endpoint Won.
naive_win_probability = 1-(1-2/14)*(1-8/12)

correct_win_cif = risk["cif_won"].iloc[-1]

assert np.isclose(naive_win_probability,10/14)
assert np.isclose(correct_win_cif,10/24)
assert naive_win_probability > correct_win_cif

print({
    "naive_1_minus_KM_treat_lost_censored":
        naive_win_probability,
    "competing_risk_CIF_won":
        correct_win_cif,
})
~~~

**Đọc đúng:** 71,43% là một **ước lượng cho câu hỏi không phù hợp với quy trình có Lost terminal**, không phải “mức upper bound chắc chắn” của win probability dài hạn. Hai cách đo có các giả định khác nhau; không suy quan hệ chung cho mọi dữ liệu.

## 15. Những bẫy khi thời gian và giai đoạn thay đổi

### 15.1. Stage re-entry và episode grain

Xét một **tình huống riêng**, không cộng vào 24 cơ hội chính:

`Qualified D0 → Discovery D3 → Proposal D8 → Discovery D10 → Proposal D13 → Won D18`.

Cơ hội này:

- **Từng vào Discovery một lần theo distinct opportunity**, nhưng có **hai Discovery episodes**.
- Discovery episode 1 dài **5 ngày** (D3→D8).
- Discovery episode 2 dài **3 ngày** (D10→D13).
- Tổng thời gian ở Discovery = **8 ngày**.
- “Time to first Proposal” = **8 ngày từ t0**; “time to last Proposal” = **13 ngày từ t0**.

Nếu dashboard đếm `COUNT(*)` stage entries, sẽ là **2 visits**. Nếu đếm `COUNT(DISTINCT opp_id)`, là **1 opportunity từng vào Discovery**. Cả hai đúng theo metric riêng; không tráo hai mẫu số.

Nếu muốn tính **first-entry conversion**, cần quy tắc first entry; nếu muốn tổng thời gian service trong stage, có thể cộng tất cả episodes đủ điều kiện. Nếu có stage không có exit, episode cuối bị right-censored.

### 15.2. Backdated events, thời gian ingest và snapshot phiên bản

Nguồn CRM thường có hai loại thời gian:

- `event_ts`: khi stage transition được coi là có hiệu lực nghiệp vụ.
- `ingested_at`: khi analytics nhận bản ghi.

Nếu event xảy ra D12 nhưng tới D14 mới ingest, báo cáo dựng lại snapshot “as of D13” có hai lựa chọn khác nhau:

1. **Event-time as-of corrected:** dùng event_ts trước D13 nhưng cho phép thông tin đến muộn khi chạy lại báo cáo sau này.
2. **Knowledge as-of D13:** chỉ dùng sự kiện có ingested_at ≤ D13 để phản ánh điều hệ thống **biết tại D13**.

Phải chọn và ghi **version/bitemporal policy**. Nếu không, hai người chạy cùng SQL ở hai ngày khác nhau có thể nhận “snapshot D13” khác nhau.

### 15.3. Không lấy stage update timestamp làm last activity thực

Một nhân viên sửa chính tả mô tả opportunity có thể làm `updated_at` tăng nhưng không phải khách có tương tác mới. Nếu KPI là **sales follow-up cadence**, cần `last_meaningful_customer_activity_at` có định nghĩa và nguồn event riêng; không dùng mọi CRM update làm tín hiệu tương tác.

### 15.4. Thay đổi định nghĩa Won/Lost

Nếu tháng trước Won nghĩa **hợp đồng đã ký**, tháng này Won nghĩa **khách đã đồng ý qua email**, time-to-Won và win rate không còn so sánh tương đương. Cần metric version và data contracts.

Nếu Lost có lý do như **không đủ điều kiện, quá giá, đối thủ, không có ngân sách**, hãy phân tích reason codes ở **đúng thời điểm** và coverage; đừng tự gán mọi Lost vào một nguyên nhân từ câu ghi chú tự do thiếu tin cậy.

### 15.5. Chú ý “survivorship” ở các stage sâu

Stage Negotiation trong ví dụ có observed Won-as-of **8/9=88,89%**. Những cơ hội tới đó đã vượt qua Qualified, Discovery, Proposal. Không được so “gắn nhãn Negotiation giúp tăng xác suất thắng 47,22 pp so với Qualified” — việc vào Negotiation là **kết quả của quá trình lựa chọn trước đó**, không phải intervention ngẫu nhiên.

## 16. Khi nào thời gian chốt “giảm” nhưng hiệu quả không cải thiện?

Giả sử một đội sales bắt đầu đóng Lost các deal khó **sớm hơn**:

- Mean time-to-close của mọi closed deals giảm.
- Tỷ lệ deals closed trong kỳ tăng.
- Nhưng số Won không đổi hoặc thấp hơn.
- Open backlog có thể chuyển sang Lost nhanh.

Nếu dashboard chỉ thưởng “đóng deal nhanh”, có thể khuyến khích **đóng Lost quá sớm** hoặc **đẩy stage sớm không đủ điều kiện**.

Do đó khi đánh giá thời gian chốt cần xem:

| Loại chỉ số | Mục đích | Ví dụ |
| --- | --- | --- |
| **Win outcomes** | Deal có thắng không? | Closed WR, Won/cohort, value WR |
| **Cycle time theo outcome** | Won/Lost chốt mất bao lâu? | Median time-to-Won vs time-to-Lost |
| **Stage transitions** | Bước nào làm pipeline rơi rụng? | Positive/negative/open từ mỗi stage |
| **Stage aging** | Đang tồn ở bước nào quá lâu? | Open stage age P50/P90, n stale |
| **Cohort maturity** | Có đủ thời gian quan sát không? | N at risk, days since created |
| **Quality/revenue** | Won có tạo giá trị không? | Won amount, realized revenue, margin |
| **Fairness/process QA** | Ghi chép stage có nhất quán? | Completeness, timeliness, owner mix |

**Thời gian chốt ngắn không luôn tốt.** Nếu nhóm Won cần thương lượng pháp lý lâu hơn nhưng tạo margin lớn, cần so **giá trị thắng và chi phí sales effort** chứ không tối ưu chỉ độ ngắn của D25.

### 16.1. Stage-specific bottleneck không chỉ là mean

Trong dữ liệu:

- Negotiation completed exits mất trung bình **10 ngày**, lớn nhất trong bốn stages.
- Còn **O11 ở Negotiation 30 ngày** chưa exit.
- Proposal có **O12 37 ngày** chưa exit.
- Qualified/Discovery cũng còn Open **45/42 ngày**.

Nên đề xuất **triage các opportunity đang Open** và kiểm tra process trước, không khẳng định một stage nhất định “gây mất doanh thu”.

## 17. SQL PostgreSQL: snapshot trạng thái đúng opportunity grain

**Schema giả định** (không có truy vấn thật):

- `crm.opportunities(opp_id, source, created_at, amount_at_created_m)`.
- `crm.stage_events(event_id, opp_id, entered_stage, event_ts)`.

Trong thực tế có thể thêm `ingested_at`, `transition_seq`, `is_deleted`, `valid_from/valid_to`, versioning và permissions. SQL này chỉ minh họa **cohort một ngày và trạng thái as-of**, chưa xử lý reopen.

### 17.1. Chuẩn hóa trạng thái bằng event cuối

~~~sql
-- PostgreSQL minh họa.
-- stage_events phải có thứ tự event-time đáng tin.
WITH cohort AS (
    SELECT
        opp_id, source, created_at, amount_at_created_m
    FROM crm.opportunities
    WHERE created_at >=
        TIMESTAMPTZ '2026-07-01 00:00:00+00'
      AND created_at <
        TIMESTAMPTZ '2026-07-02 00:00:00+00'
),
asof AS (
    SELECT
        o.*,
        e.entered_stage AS stage_as_of,
        e.event_ts AS stage_entered_at,
        CASE
            WHEN e.entered_stage IN ('Won','Lost')
                 THEN e.event_ts
            ELSE NULL
        END AS closed_at
    FROM cohort AS o
    LEFT JOIN LATERAL (
        SELECT entered_stage,event_ts
        FROM crm.stage_events AS h
        WHERE h.opp_id=o.opp_id
          AND h.event_ts>=o.created_at
          AND h.event_ts<
             TIMESTAMPTZ '2026-08-15 00:00:00+00'
        ORDER BY h.event_ts DESC,h.event_id DESC
        LIMIT 1
    ) AS e ON TRUE
),
classified AS (
    SELECT
        *,
        CASE
            WHEN stage_as_of='Won' THEN 'Won'
            WHEN stage_as_of='Lost' THEN 'Lost'
            WHEN stage_as_of IS NULL THEN 'MissingEvents'
            ELSE 'Open'
        END AS status_as_of
    FROM asof
)
SELECT
    source,
    COUNT(*) AS created,
    COUNT(*) FILTER (WHERE status_as_of='Won') AS won,
    COUNT(*) FILTER (WHERE status_as_of='Lost') AS lost,
    COUNT(*) FILTER (WHERE status_as_of='Open') AS open,
    COUNT(*) FILTER (WHERE status_as_of='MissingEvents')
        AS missing_events,
    COUNT(*) FILTER (WHERE status_as_of='Won')::numeric
      / NULLIF(
          COUNT(*) FILTER (
              WHERE status_as_of IN ('Won','Lost')
          ),0
      ) AS closed_win_rate,
    COUNT(*) FILTER (WHERE status_as_of='Won')::numeric
      / NULLIF(COUNT(*),0) AS won_asof_per_created,
    SUM(amount_at_created_m)
      FILTER (WHERE status_as_of='Won')::numeric
      / NULLIF(
          SUM(amount_at_created_m)
          FILTER (WHERE status_as_of IN ('Won','Lost')),0
      ) AS value_weighted_closed_wr,
    AVG(
        EXTRACT(EPOCH FROM (closed_at-created_at))/86400
    ) FILTER (
        WHERE status_as_of IN ('Won','Lost')
    ) AS mean_days_to_close_closed_only
FROM classified
GROUP BY source
ORDER BY source;
~~~

Câu query phải trả **Inbound/Outbound** theo hợp đồng dữ liệu. Nếu không có stage event nào cho một opportunity, trả `MissingEvents` để kiểm tra thay vì tự xem nó là Open trong Q.

**Các giới hạn production:**

- Thứ tự `event_id` lexicographic chỉ là tie-breaker minh họa; hệ thống thật nên có **monotonic transition_seq/effective order**.
- LATERAL latest event chỉ đúng nếu Won/Lost **không bị reopen**, terminal event là trạng thái hiệu lực tại cutoff; nếu CRM cho reopen cần chính sách khác.
- Cần eligibility/permissions/currency và nhân sự owner snapshot nếu phân tích theo đội.
- Nếu stage version đổi, event names phải được ánh xạ cùng một taxonomy trước khi so qua tháng.

### 17.2. Vì sao không chỉ dùng trường current_stage của opportunity?

Một bảng `crm.opportunities.current_stage` là **snapshot hiện tại**. Nếu chạy query hôm nay để đo “as-of tháng trước”, current_stage có thể đã là Won/Lost trong khi ở cutoff tháng trước còn Negotiation.

Cần lịch sử event với event-time, hoặc bảng trạng thái **slowly changing dimension** có `valid_from/valid_to`. Không dùng current stage mới nhất để tái lập trạng thái lịch sử nếu không có version.

### 17.3. SQL tính stage durations từ LEAD

~~~sql
-- Giai đoạn của một opportunity được xác định bằng
-- event vào stage và event tiếp theo của chính opportunity.
WITH cohort AS (
    SELECT opp_id,created_at
    FROM crm.opportunities
    WHERE created_at >=
        TIMESTAMPTZ '2026-07-01 00:00:00+00'
      AND created_at <
        TIMESTAMPTZ '2026-07-02 00:00:00+00'
),
hist AS (
    SELECT
        h.opp_id,h.event_id,h.event_ts,h.entered_stage
    FROM crm.stage_events AS h
    JOIN cohort AS o ON o.opp_id=h.opp_id
    WHERE h.event_ts>=o.created_at
      AND h.event_ts<
        TIMESTAMPTZ '2026-08-15 00:00:00+00'
),
seq AS (
    SELECT
        *,
        LEAD(entered_stage) OVER (
            PARTITION BY opp_id
            ORDER BY event_ts,event_id
        ) AS next_stage,
        LEAD(event_ts) OVER (
            PARTITION BY opp_id
            ORDER BY event_ts,event_id
        ) AS exit_ts
    FROM hist
),
episodes AS (
    SELECT
        *,
        (
            (entered_stage='Qualified' AND
                next_stage='Discovery')
            OR (entered_stage='Discovery' AND
                next_stage='Proposal')
            OR (entered_stage='Proposal' AND
                next_stage IN ('Negotiation','Won'))
            OR (entered_stage='Negotiation' AND
                next_stage='Won')
        ) AS positive_exit
    FROM seq
    WHERE entered_stage IN (
        'Qualified','Discovery','Proposal','Negotiation'
    )
)
SELECT
    entered_stage,
    COUNT(*) AS stage_episodes,
    COUNT(DISTINCT opp_id) AS unique_opp_entered,
    COUNT(*) FILTER (WHERE exit_ts IS NOT NULL)
        AS exited_episodes,
    COUNT(*) FILTER (WHERE positive_exit)
        AS positive_exits,
    COUNT(*) FILTER (WHERE next_stage='Lost')
        AS lost_exits,
    COUNT(*) FILTER (WHERE exit_ts IS NULL)
        AS censored_episodes,
    AVG(
        EXTRACT(EPOCH FROM (exit_ts-event_ts))/86400
    ) FILTER (WHERE exit_ts IS NOT NULL)
        AS mean_days_among_exits,
    MAX(
        EXTRACT(EPOCH FROM (
            TIMESTAMPTZ '2026-08-15 00:00:00+00'-event_ts
        ))/86400
    ) FILTER (WHERE exit_ts IS NULL)
        AS max_age_censored_days
FROM episodes
GROUP BY entered_stage
ORDER BY
    CASE entered_stage
        WHEN 'Qualified' THEN 1
        WHEN 'Discovery' THEN 2
        WHEN 'Proposal' THEN 3
        WHEN 'Negotiation' THEN 4
    END;
~~~

Kỳ vọng từ ví dụ: stage-entry **24, 20, 15, 9**; exited **23, 19, 14, 8**; positive **20, 15, 11, 8**; lost **3,4,3,0**; censored **một ở mỗi stage**; mean duration **2,87/4,79/6,07/10 ngày**.

**Cẩn trọng:** query nhóm theo episodes; nếu opportunity trở lại cùng stage hai lần, `COUNT(*)` khác `COUNT(DISTINCT opp_id)`. Nếu CRM ghi hai duplicate events trong một stage, cần chuẩn hóa transition event trước khi dùng LEAD. Không tự xem mỗi lần `updated_at` đổi là một stage transition.

### 17.4. SQL kiểm tra duplicates và thứ tự thời gian

~~~sql
-- ID sự kiện phải unique.
SELECT event_id,COUNT(*) AS n
FROM crm.stage_events
GROUP BY event_id
HAVING COUNT(*)>1;

-- Duplicate opportunity fact không được nhân với event log.
SELECT opp_id,COUNT(*) AS n
FROM crm.opportunities
GROUP BY opp_id
HAVING COUNT(*)>1;

-- Sự kiện stage trước ngày tạo là dấu hiệu lỗi dữ liệu.
SELECT h.opp_id,h.event_id,h.event_ts,o.created_at
FROM crm.stage_events AS h
JOIN crm.opportunities AS o
  ON o.opp_id=h.opp_id
WHERE h.event_ts<o.created_at;
~~~

Một sequence thiếu stage entry có thể tạo duration sai dù không có duplicate. Cần thêm kiểm tra transition graph hợp lệ, terminal reopen, stage-level invariants và ingestion lag.

## 18. Base R: tái tạo 24 opportunity và stage durations

Dùng **base R**, không cần tệp và không cần package ngoài. Code độc lập với ví dụ Python; kết quả cần giống nhau theo số học, dù in thứ tự khác.

### 18.1. Dựng opportunity fact và event log

~~~r
t0 <- as.POSIXct("2026-07-01 00:00:00",tz="UTC")
cutoff <- as.POSIXct("2026-08-15 00:00:00",tz="UTC")

codes <- c(
  "LQ","LD","LP","WP",
  rep("WN",6),"ON","OP",
  rep("LQ",2),rep("LD",3),rep("LP",2),
  "WP",rep("WN",2),"OD","OQ"
)

stopifnot(length(codes)==24)

opps <- data.frame(
  opp_id=sprintf("O%02d",1:24),
  source=c(rep("Inbound",12),rep("Outbound",12)),
  created_at=rep(t0,24),
  amount_at_created_m=c(rep(100,12),rep(200,12)),
  synthetic_path_code=codes,
  stringsAsFactors=FALSE
)

paths <- list(
  LQ=list(stage=c("Qualified","Lost"),day=c(0,2)),
  LD=list(
    stage=c("Qualified","Discovery","Lost"),
    day=c(0,3,7)
  ),
  LP=list(
    stage=c("Qualified","Discovery","Proposal","Lost"),
    day=c(0,3,8,12)
  ),
  WP=list(
    stage=c("Qualified","Discovery","Proposal","Won"),
    day=c(0,3,8,13)
  ),
  WN=list(
    stage=c(
      "Qualified","Discovery","Proposal",
      "Negotiation","Won"
    ),
    day=c(0,3,8,15,25)
  ),
  OQ=list(stage="Qualified",day=0),
  OD=list(stage=c("Qualified","Discovery"),day=c(0,3)),
  OP=list(
    stage=c("Qualified","Discovery","Proposal"),
    day=c(0,3,8)
  ),
  ON=list(
    stage=c(
      "Qualified","Discovery","Proposal","Negotiation"
    ),
    day=c(0,3,8,15)
  )
)

rows <- list()

for (i in seq_len(nrow(opps))) {
  path <- paths[[opps$synthetic_path_code[i]]]
  for (j in seq_along(path$stage)) {
    rows[[length(rows)+1L]] <- data.frame(
      event_id=sprintf("E%03d",length(rows)+1L),
      opp_id=opps$opp_id[i],
      event_ts=t0+path$day[j]*86400,
      stage=path$stage[j],
      stringsAsFactors=FALSE
    )
  }
}

events <- do.call(rbind,rows)
row.names(events) <- NULL

stopifnot(
  !anyDuplicated(opps$opp_id),
  !anyDuplicated(events$event_id),
  all(events$event_ts>=t0),
  all(events$event_ts<cutoff)
)

print(head(events,12))
~~~

### 18.2. R tính trạng thái as-of, win rate và time-to-close

~~~r
# Events được tạo theo opp_id, nhưng vẫn sort để tường minh.
events <- events[order(
  events$opp_id,events$event_ts,events$event_id
),]

last_rows <- do.call(rbind,lapply(
  split(events,events$opp_id),
  function(z) z[nrow(z),,drop=FALSE]
))
row.names(last_rows) <- NULL

idx <- match(opps$opp_id,last_rows$opp_id)
opps$stage_as_of <- last_rows$stage[idx]
opps$status_as_of <- ifelse(
  opps$stage_as_of %in% c("Won","Lost"),
  opps$stage_as_of,
  "Open"
)

stopifnot(
  sum(opps$status_as_of=="Won")==10,
  sum(opps$status_as_of=="Lost")==10,
  sum(opps$status_as_of=="Open")==4
)

opps$duration_observed_days <- ifelse(
  opps$status_as_of=="Open",
  as.numeric(difftime(cutoff,t0,units="days")),
  as.numeric(difftime(
    last_rows$event_ts[idx],t0,units="days"
  ))
)

closed <- opps[opps$status_as_of!="Open",]
won <- closed[closed$status_as_of=="Won",]
lost <- closed[closed$status_as_of=="Lost",]

stopifnot(
  isTRUE(all.equal(
    nrow(won)/nrow(closed),0.5
  )),
  isTRUE(all.equal(
    nrow(won)/nrow(opps),10/24
  )),
  isTRUE(all.equal(
    mean(closed$duration_observed_days),14.8
  )),
  isTRUE(all.equal(
    mean(won$duration_observed_days),22.6
  )),
  isTRUE(all.equal(
    mean(lost$duration_observed_days),7.0
  ))
)

value_wr <- sum(won$amount_at_created_m) /
  sum(closed$amount_at_created_m)
stopifnot(isTRUE(all.equal(value_wr,1300/3000)))

print(table(opps$source,opps$status_as_of))
cat("Win rates:",nrow(won)/nrow(closed),
    nrow(won)/nrow(opps),value_wr,"\n")
~~~

### 18.3. R tạo stage episodes và tính mean duration

~~~r
stages <- c(
  "Qualified","Discovery","Proposal","Negotiation"
)
visits <- list()

for (id in opps$opp_id) {
  e <- events[events$opp_id==id,]
  e <- e[order(e$event_ts,e$event_id),]
  for (j in seq_len(nrow(e))) {
    st <- e$stage[j]
    if (!st %in% stages) next

    next_stage <- if (j<nrow(e)) {
      e$stage[j+1L]
    } else NA_character_

    elapsed <- if (j<nrow(e)) {
      as.numeric(difftime(
        e$event_ts[j+1L],e$event_ts[j],units="days"
      ))
    } else NA_real_

    visits[[length(visits)+1L]] <- data.frame(
      opp_id=id,
      entered_stage=st,
      next_stage=next_stage,
      duration_if_exited_days=elapsed,
      age_at_cutoff_days=as.numeric(difftime(
        cutoff,e$event_ts[j],units="days"
      )),
      stringsAsFactors=FALSE
    )
  }
}

visits <- do.call(rbind,visits)

positive_destination <- list(
  Qualified="Discovery",
  Discovery="Proposal",
  Proposal=c("Negotiation","Won"),
  Negotiation="Won"
)

stage_metrics <- do.call(rbind,lapply(
  stages,
  function(st) {
    z <- visits[visits$entered_stage==st,]
    positive <- !is.na(z$next_stage) &
      z$next_stage %in% positive_destination[[st]]

    data.frame(
      stage=st,
      entered=nrow(z),
      exited=sum(!is.na(z$next_stage)),
      positive=sum(positive),
      lost=sum(z$next_stage=="Lost",na.rm=TRUE),
      pending=sum(is.na(z$next_stage)),
      mean_exited_days=mean(
        z$duration_if_exited_days,na.rm=TRUE
      ),
      stringsAsFactors=FALSE
    )
  }
))
row.names(stage_metrics) <- NULL

stopifnot(
  identical(as.integer(stage_metrics$entered),c(24L,20L,15L,9L)),
  identical(as.integer(stage_metrics$exited),c(23L,19L,14L,8L)),
  identical(as.integer(stage_metrics$positive),c(20L,15L,11L,8L)),
  identical(as.integer(stage_metrics$lost),c(3L,4L,3L,0L)),
  identical(as.integer(stage_metrics$pending),rep(1L,4)),
  isTRUE(all.equal(
    stage_metrics$mean_exited_days,
    c(66/23,91/19,85/14,10)
  ))
)

print(stage_metrics)
~~~

**R và Python đều dùng cùng định nghĩa:** duration stage = event vào stage → event kế tiếp, chỉ đưa episode đã exit vào mean; open episode báo riêng stage age. R code có một stage episode trên mỗi opportunity/stage trong dữ liệu chính. Khi có re-entry, stage_metrics phải nói rõ đang đo **episodes** hay **unique opportunities**.

## 19. Trực quan hóa tỷ lệ thắng và thời gian theo stage

### 19.1. Tách biểu đồ rate khỏi duration

Nên dùng các biểu đồ riêng, cùng bảng dữ liệu đầu vào:

- **Tỷ lệ thắng theo lead source:** số Won/Lost/Open và closed-deal WR, kèm n=12 mỗi nhóm.
- **Stage transition composition:** số positive/lost/open theo stage-entry cohort, không cộng các stages để ra tổng opportunity.
- **Mean completed stage duration:** ngày, chỉ trên observed exits, kèm n exited.
- **Open stage age:** một hoặc nhiều observations chưa có exit, gắn nhãn **right-censored**.
- **Time-to-any-close KM:** trục x ngày từ created, trục y phần cohort chưa đóng.
- **Win CIF vs Lost CIF:** nếu mục tiêu là probability terminal outcome theo thời gian, không dùng 1−KM treats Lost censored.

### 19.2. Python: stacked bar theo stage exit outcomes

~~~python
import matplotlib.pyplot as plt
import numpy as np

plot_df = stage_summary[[
    "positive_exits","lost_exits","still_open"
]].copy()

fig, ax = plt.subplots(figsize=(9,5))
left = np.zeros(len(plot_df))

for column, label in [
    ("positive_exits","Positive exit"),
    ("lost_exits","Lost"),
    ("still_open","Still open"),
]:
    vals = plot_df[column].to_numpy()
    ax.barh(
        plot_df.index,vals,left=left,label=label
    )
    left = left+vals

ax.set(
    xlabel="Số stage episodes trong entry cohort",
    ylabel="Stage",
    title="Transition outcomes by stage — dữ liệu giả lập"
)
ax.legend()
fig.tight_layout()
plt.show()
~~~

Mỗi thanh có mẫu số khác nhau: Qualified24, Discovery20, Proposal15, Negotiation9. Nếu dùng trục % cho từng stage, **phải** chia cho stage-entered tương ứng, không chia mọi thanh cho 24 mà gọi “tỷ lệ của từng stage”.

### 19.3. Python: KM bất kỳ closure, CIF cho Won/Lost

~~~python
import matplotlib.pyplot as plt

fig, ax = plt.subplots(figsize=(9,5))

x = [0.0]+risk["day"].tolist()+[45.0]
km_y = [1.0]+risk["survival_any_close"].tolist()+[
    risk["survival_any_close"].iloc[-1]
]
won_y = [0.0]+risk["cif_won"].tolist()+[
    risk["cif_won"].iloc[-1]
]
lost_y = [0.0]+risk["cif_lost"].tolist()+[
    risk["cif_lost"].iloc[-1]
]

ax.step(x,km_y,where="post",label="Not yet closed (KM)")
ax.step(x,won_y,where="post",label="Won CIF")
ax.step(x,lost_y,where="post",label="Lost CIF")

ax.set(
    xlabel="Ngày kể từ opportunity created",
    ylabel="Tỷ phần ước lượng",
    title="Time-to-close và competing risks — dữ liệu giả lập"
)
ax.set_ylim(0,1.05)
ax.set_xlim(0,45)
ax.legend()
fig.tight_layout()
plt.show()
~~~

Đường Won/Lost CIF **tổng** cộng với KM chưa đóng cho ra 1 tại các thời điểm trong ví dụ do không có censoring trước events. Đường KM any close sau D25 giữ nguyên tới D45 và bốn deal Open được kiểm duyệt tại D45. Không ngoại suy đồ thị này thành xác suất eventual win sau D45.

## 20. Pipeline value, dự báo và sự khác biệt với doanh thu

### 20.1. Count-weighted và value-weighted win khác nhau

Trong ví dụ:

| Nhóm | Won amount | Lost amount | Open amount | Tổng created face value |
| --- | ---: | ---: | ---: | ---: |
| **Inbound** | **700** | **300** | **200** | **1.200** |
| **Outbound** | **600** | **1.400** | **400** | **2.400** |
| **Tổng** | **1.300** | **1.700** | **600** | **3.600** |

Đơn vị: **triệu VND**, face value của opportunity tại tạo. **Không phải doanh thu thực tế**.

Giả sử muốn ước lượng giá trị có thể Won từ **600 triệu VND vẫn Open**. Không được tự lấy closed-deal WR 50% × 600 = 300 triệu rồi gọi đó là forecast chắc chắn, vì:

- Open pipeline có mix stage và tuổi khác closed cohort.
- Closed-deal WR chịu selection do nhanh/chậm.
- Value-weighted WR khác count-weighted.
- Xác suất Won còn phụ thuộc source, amount, age, activity, calendar.
- Deal face value có thể thay đổi khi ký hợp đồng.
- Có thể có thêm Lost, hold hoặc reopen.

### 20.2. Forecast stage probabilities là mô hình cần kiểm định

Nếu CRM dùng trọng số “Qualified 10%, Discovery 30%, Proposal 60%, Negotiation 80%” để tính weighted pipeline, đó là **quy tắc/probability model** phải được kiểm tra **out-of-time**, calibration và bias theo segment.

Trong dữ liệu chính, stage-entry Won-as-of:

\[
10/24,\quad10/20,\quad10/15,\quad8/9
\]

**không được mặc định** là forecast probabilities cho người đang ở các stages tại D45, bởi:

- Nó đo **ever entered** và đã thắng **trước cutoff**.
- Những người còn Open có **age in stage** rất khác.
- Stage-entry cohort có thời gian theo dõi không tương đồng trong dữ liệu thật.
- CIF của Won có competing Lost.
- Có thể có segmentation bias hoặc price changes.

Một mô hình forecast hợp lý cần biết **tình trạng as-of, ngày tạo, stage-entry time, amount snapshot, source, đủ follow-up và calibration theo cohort**. Nếu dùng propensity để quyết định ưu tiên sales, cần kiểm tra fairness và không biến model score thành lời khẳng định nhân quả.

### 20.3. Một cơ hội Won chưa chắc là revenue

Cơ hội Won có thể:

- Hợp đồng đã ký nhưng dịch vụ chưa cung cấp.
- Có booking thay đổi/hủy.
- Có phần tiền trả cho đối tác.
- Có điều khoản thanh toán sau 30–90 ngày.
- Có giảm giá sau thương lượng.

Do đó cần nối CRM Won sang `contract_id`, `booking_id` và **recognized net revenue** theo data contract riêng, không tự ghi `deal_amount_m` vào finance revenue.

## 21. Checklist chất lượng dữ liệu và các lỗi phân tích thường gặp

| Vấn đề | Hậu quả | Kiểm tra/cách sửa |
| --- | --- | --- |
| **Một opp nhiều event** | COUNT(*) thổi số cơ hội | Opportunity grain / distinct opp ID |
| **Trùng opp_id** | Win rate & value nhân lên | Uniqueness of opportunity fact |
| **Event trùng ID** | Lịch sử stage sai | Dedup theo transition id |
| **Latest current stage** | Sai snapshot quá khứ | event_ts / SCD history as-of |
| **Backdated event** | Recompute báo cáo đổi | Event-time vs ingestion-time policy |
| **Không có event Qualified** | Không tính được stage duration | MissingEvents & QA |
| **Stage mapping đổi** | Trend mất so sánh | Versioned stage taxonomy |
| **Sang Proposal trực tiếp Won** | Nhầm không tới Negotiation là failure | Positive exit bao gồm Won |
| **Re-entry stage** | Đếm một opp nhiều visits | Episode vs ever-entered metrics |
| **Reopen Won/Lost** | Terminal time mất ý nghĩa | Opportunity lifecycle/version |
| **Open bị xem Lost** | Win rate thấp giả | Censored/Open state riêng |
| **Chỉ lấy closed deals** | Selection bởi close speed | Created cohort + censoring |
| **Chia Won month N cho created month N** | Mẫu tử khác cohort | Closed-period vs created-cohort |
| **Amount đổi sau outcome** | Value WR post-outcome bias | Amount-at-created & version |
| **Won amount gọi revenue** | Sai accounting | Contract/revenue ledger |
| **Không ghi đơn vị ngày/giờ** | Duration lệch | UTC, 24h vs business days |
| **Time-to-Won dùng KM, Lost censored** | Phóng đại win probability | Competing risks CIF |
| **Stage entry rate gọi win rate** | Sai business metric | Stage transition vs terminal Won |
| **Censoring không đều** | So nhóm mới/cũ sai | Cohort maturity, risk set |
| **Cơ hội nhỏ/large mix khác nhau** | Count WR khác value WR | Báo cả 2 |
| **Nhóm nguồn bị confounding** | Gán chênh là causal effect | Thiết kế phù hợp |
| **Lỗi timestamp/timezone** | Âm/zero duration | Timestamp validity |
| **Missing owner/source** | Nhóm không đầy đủ | Unknown coverage |
| **CRM auto-close** | Time-to-close tốt giả | Lịch sử policy automation |
| **Lấy last updated làm customer interaction** | Stale score giả | Meaningful activity events |
| **Chỉ nhìn mean** | Outlier che phân phối | Median, P90, n |
| **Sales KPI gây gaming** | Đẩy stage không đủ điều kiện | Guardrails & audit |
| **Deal pipeline không mature** | Conversion rate thấp giả | As-of + follow-up |

### 21.1. Assertions Python cần có

~~~python
assert opps["opp_id"].is_unique
assert events["event_id"].is_unique
assert len(opps) == 24
assert snapshot["opp_id"].is_unique

assert len(snapshot.loc[snapshot["status_as_of"].eq("Won")]) == 10
assert len(snapshot.loc[snapshot["status_as_of"].eq("Lost")]) == 10
assert len(snapshot.loc[snapshot["status_as_of"].eq("Open")]) == 4

assert np.isclose(value_wr,1300/3000)
assert np.isclose(closed_times["time_to_close_days"].mean(),14.8)
assert np.isclose(risk["survival_any_close"].iloc[-1],4/24)
assert np.isclose(risk["cif_won"].iloc[-1],10/24)

assert stage_summary["unique_opp_entered"].tolist() == [
    24,20,15,9
]
assert stage_summary["still_open"].tolist() == [
    1,1,1,1
]
print("OPPORTUNITY_STAGE_METRICS_READINESS=PASS")
~~~

Các assertions chỉ kiểm tra nhất quán trên **bộ dữ liệu giả lập**, chưa xác minh CRM production. Trong bước biên soạn bài này không chạy vòng **Content QA/refactor chuyên môn**; quy trình học thuật/đối soát độc lập sẽ thực hiện ở bước QA tiếp theo.

## 22. Quy trình phân tích cho một câu hỏi kinh doanh thực

### Bước 1 — Chọn estimand/KPI theo quyết định

Nếu câu hỏi là “pipeline tháng 8 tạo bao nhiêu deals đã thắng?”, dùng closed-period metrics; nếu hỏi “100 cơ hội mới tạo đầu quý sẽ đi đến đâu?”, dùng created cohort với đủ follow-up/censor.

Nếu hỏi “đâu là stage cần hỗ trợ?”, xem **transition outcomes + stage duration + open aging**, không chỉ closed WR.

### Bước 2 — Khóa opportunity, stage và terminal definitions

- Unique opp_id, account_id (nếu phù hợp), owner/source snapshot.
- Created_at, event_ts, ingested_at, stage names/version.
- Reopen/merge/split policy.
- Won/Lost terminal conditions.
- Amount tại thời điểm nào và đơn vị tiền.

### Bước 3 — Tái dựng event history as-of

- Chỉ events hợp lệ trước cutoff.
- Dedup event IDs và thứ tự hiệu lực.
- Ghi MissingEvents thay vì coi không thấy event là Lost.
- Lấy trạng thái cuối ở opportunity grain.
- Dựng stage-entry/exit episodes bằng next transition.

### Bước 4 — Phân tích outcome và tiền

- Closed WR.
- Won-as-of/created, Open share.
- Value-weighted closed WR theo amount-at-created.
- N Won/Lost/Open theo nguồn, segment, owner (nếu mẫu đủ).

### Bước 5 — Phân tích thời gian

- Mean/median time-to-close Won, Lost và overall closed.
- Time-to-any-close với censored deals.
- Time-to-Won competing Lost nếu cần probability theo horizon.
- Stage duration among observed exits và tuổi của Open trong stage.
- Common follow-up horizon khi so cohorts.

### Bước 6 — Giải thích bất thường và phân nhóm

Chênh Inbound/Outbound có thể do khách khác nhau, deal amount, timing, owner, product. Phân biệt **descriptive segmentation** với **causal diagnosis**.

### Bước 7 — Xác định action, owner và guardrails

Nếu Proposal aging cao, kiểm tra năng lực phản hồi báo giá, legal review, kênh liên hệ và pending customer decisions. Thử thay đổi quy trình trong phạm vi kiểm soát, theo dõi **Won amount, cycle time Won, Lost reasons, customer complaints và workload**, tránh tăng tỷ lệ ảo do đóng Lost vội.

### Bước 8 — Đánh giá thay đổi có thiết kế

- Cohort comparison với điều chỉnh mix/seasonality nếu phù hợp.
- Pilot rollout có nhóm đối chứng theo **đơn vị sales team/owner** khi có spillover.
- Randomized trial theo opportunity nếu quy trình và policy cho phép.
- Difference-in-differences/other quasi-experiments với giả định nhận dạng rõ.

Không công bố “đổi kịch bản gọi khách làm win rate tăng” khi chỉ nhìn hai ảnh chụp CRM khác nhau.

## 23. Bài tập thực hành

Sử dụng bộ dữ liệu **24 cơ hội O01–O24** ở mục 3–21, trừ khi bài nói rõ **tình huống độc lập**. Không cộng re-entry example hoặc các tình huống phát sinh riêng vào bảng 24 deal.

### Bài 1 — Định nghĩa opportunity và timestamp

Vì sao `opp_id` là đơn vị trong mẫu số win rate, không phải stage event? Nêu hai loại timestamp cần có để dựng báo cáo trạng thái tại cutoff.

### Bài 2 — Closed-deal win rate

Trong 24 cơ hội có 10 Won, 10 Lost, 4 Open. Tính closed-deal WR và giải thích câu hỏi KPI này trả lời.

### Bài 3 — Won-as-of/created

Tính tỷ lệ Won ghi nhận trên 24 cơ hội tại D45. Có được gọi kết quả là xác suất thắng cuối cùng không?

### Bài 4 — Value-weighted win rate

Inbound 7 Won×100 triệu, Outbound 3 Won×200 triệu; Lost Inbound 3×100, Lost Outbound 7×200. Tính value-weighted closed WR.

### Bài 5 — Win rate theo nguồn

Tính closed-deal WR cho Inbound và Outbound. Vì sao chênh 40 pp không đủ để kết luận kênh lead **gây ra** tỷ lệ thắng khác nhau?

### Bài 6 — Closed-period vs created-cohort

Nếu một dashboard tháng 8 lấy Won đóng tháng 8 chia opportunity tạo tháng 8, chỗ nào sai? Nêu hai cohort đúng cần phân biệt.

### Bài 7 — Tổng thời gian chốt

Biết Lost D2 có 3, Lost D7 có 4, Lost D12 có 3, Won D13 có 2, Won D25 có 8. Tính mean time-to-close trên 20 deal đã đóng.

### Bài 8 — Thời gian Won và Lost

Tính mean thời gian cho riêng 10 Won, riêng 10 Lost. Có được nói “kéo dài sales cycle sẽ làm tăng win rate” không?

### Bài 9 — Median closed

Tính median days-to-close của 20 deal đã đóng. Vì sao khác median time-to-any-close theo Kaplan–Meier?

### Bài 10 — Stage-entry counts

Tính số cơ hội từng vào Qualified, Discovery, Proposal, Negotiation. Vì sao không cộng cả bốn thành tổng cơ hội?

### Bài 11 — Stage progression

Tính tỷ lệ Qualified→Discovery, Discovery→Proposal và Proposal→Negotiation trên người từng vào stage tương ứng.

### Bài 12 — Proposal positive exit

Proposal có 9 sang Negotiation, 2 Won trực tiếp, 3 Lost, 1 Open. Tính **positive exit per entered** và **per observed exits**. Vì sao khác nhau?

### Bài 13 — Negotiation perfect-looking exit

Negotiation có 8 Won và 1 Open. Vì sao positive among observed exits bằng 100% không bảo đảm mọi Negotiation sẽ Won?

### Bài 14 — Mean completed duration theo stage

Tính mean stage duration Qualified và Proposal từ bảng: Qualified 3×2d +20×3d; Proposal 3×4d +2×5d +9×7d. Mẫu số là gì?

### Bài 15 — Tuổi Open trong stage

O11 vào Negotiation D15, O12 vào Proposal D8, O23 vào Discovery D3, O24 vào Qualified D0; cutoff D45. Tính stage age từng deal. Có được đưa các tuổi này vào mean completed duration?

### Bài 16 — Right censoring và KM

Tại D45 có 4 deal Open, không có close event. Viết \((Y_i,\delta_i)\) cho O11 và giải thích vì sao không xem D45 là closed_at. KM time-to-any-close median trong ví dụ bằng ngày nào?

### Bài 17 — Competing risks

Giải thích tại sao Lost không nên được coi như ordinary censored khi muốn ước lượng probability Won theo thời gian. Tính naive 1−KM win ở D25 và CIF Won ở D25 trong ví dụ.

### Bài 18 — Stage re-entry (tình huống riêng)

Một cơ hội có Discovery ở D3→D8 và D10→D13. Đếm số episodes, unique opportunity và tổng thời gian ở Discovery. Tác động đến COUNT(*) và COUNT(DISTINCT)?

### Bài 19 — Pipeline value vs revenue

Tính giá trị open pipeline tại D45, và cho biết vì sao không thể gọi tất cả Won amount hoặc open amount là doanh thu chắc chắn được ghi nhận.

### Bài 20 — Python end-to-end

Chạy các khối Python ở mục 6–14; kiểm tra 24 opp, Won10/Lost10/Open4, WR 50%, won-as-of 41,67%, value WR 43,33%; stage counts và mean duration; KM median D13, CIF Won 41,67%.

### Bài 21 — SQL/R end-to-end

Chạy base R tại mục 18 và xem SQL ở mục 17. Vì sao SQL LEAD đúng trên episode grain nhưng vẫn cần account/opportunity uniqueness và stage event dedup? Đối chiếu tổng kết quả R với Python.

### Bài 22 — Maturity theo cohort

Hai nhóm opportunity được tạo cùng số lượng nhưng nhóm A tạo trước nhóm B 40 ngày. Nếu cùng snapshot và chưa đủ follow-up, việc so Won-as-of thô có vấn đề gì? Đề xuất cách so công bằng hơn.

### Bài 23 — Đánh giá vận hành

Một sales manager muốn giảm thời gian chốt bằng cách đóng Lost các deal chậm ngay sau 14 ngày. Nêu ít nhất bốn KPI và guardrails để đo tác dụng, tránh tối ưu một chỉ số sai.

### Bài 24 — Bản ghi nhớ lãnh đạo

Viết 7–9 câu phân biệt closed WR, won-as-of/cohort, time-to-close, stage conversion, open aging và competing-risks CIF. Kết bằng hành động kiểm chứng, không tuyên bố quan hệ nhân quả từ mô tả.

### Gợi ý tự đối chiếu

1. **Bài 1:** Opportunity là một `opp_id`, có nhiều events; cần ít nhất `created_at`, `event_ts`, cùng chính sách `ingested_at`/snapshot để tái dựng lịch sử.
2. **Bài 2:** **10/(10+10)=50%**, thắng trên **deal đã đóng** tại snapshot, không phải toàn cohort.
3. **Bài 3:** **10/24=41,67%** đã Won tại D45; 4 Open chưa xác định outcome cuối.
4. **Bài 4:** Won value **700+600=1.300**, Lost value **300+1.400=1.700**, weighted closed WR **1.300/3.000=43,33%**.
5. **Bài 5:** Inbound **7/10=70%**, Outbound **3/10=30%**. Có confounding theo nguồn, loại khách, amount, thời gian đóng và selection; sample nhỏ.
6. **Bài 6:** Tử và mẫu có thể là **hai tập opportunity không trùng nhau**. Created-cohort theo ngày tạo + follow-up; closed-period theo ngày terminal + chính sách chọn các deal đóng.
7. **Bài 7:** Deal-days \(3×2+4×7+3×12+2×13+8×25=296\); mean **296/20=14,8 ngày**.
8. **Bài 8:** Won \((2×13+8×25)/10=\mathbf{22,6}\); Lost \((3×2+4×7+3×12)/10=\mathbf{7,0}\). Thời gian dài ở Won là selection theo đường đi, không phải bằng chứng nhân quả của trì hoãn.
9. **Bài 9:** Closed-only median **12,5 ngày**; KM median any close **D13**, vì KM tính cả risk set Open bị kiểm duyệt phải.
10. **Bài 10:** **24/20/15/9** từng vào Q/D/P/N. Cùng một opp xuất hiện ở nhiều stage-entry cohorts.
11. **Bài 11:** Qualified→Discovery **20/24≈83,33%**; Discovery→Proposal **15/20=75%**; Proposal→Negotiation **9/15=60%**.
12. **Bài 12:** Positive Proposal exits = 9+2=11; per entered **11/15≈73,33%**; per exited **11/14≈78,57%**. Một Open chưa có exit nên mẫu số khác.
13. **Bài 13:** Positive among exits **8/8=100%**, nhưng 1 Open 30 ngày chưa có outcome; positive among entrants **8/9≈88,89%** tại D45, không phải eventual probability chắc chắn.
14. **Bài 14:** Qualified \(66/23≈2,87\) ngày, Proposal \(85/14≈6,07\) ngày. Mẫu số = số **episodes có observed exit**.
15. **Bài 15:** O11 Negotiation **30d**, O12 Proposal **37d**, O23 Discovery **42d**, O24 Qualified **45d**. Đây là censored current-stage age, không phải completed duration.
16. **Bài 16:** O11 \((Y=45,\delta=0)\); không có closed_at tại D45. KM any close lần đầu survival≤0,5 ở **D13**.
17. **Bài 17:** Lost terminal loại khả năng Won tương lai. Naive win 1−KM khi Lost censored = **10/14≈71,43%**; đúng competing-risks CIF Won D25 **10/24≈41,67%** trong ví dụ không censor trước event.
18. **Bài 18:** Discovery có **2 episodes**, **1 unique opportunity**, tổng duration **5+3=8 ngày**; COUNT(*) visits=2, COUNT DISTINCT opp=1.
19. **Bài 19:** Open 2 Inbound×100 + 2 Outbound×200 = **600 triệu VND face value**. Won 1.300 triệu face value, chưa phải recognized revenue; open càng chưa chắc Won.
20. **Bài 20:** 24 opp, 10/10/4; count WR **50%**, cohort Won **41,67%**, weighted closed WR **43,33%**; stage entrants **24/20/15/9**, exited **23/19/14/8**, positive **20/15/11/8**, lost **3/4/3/0**, pending mỗi stage1; mean completed days **66/23,91/19,85/14,10**; KM median D13, CIF Won **10/24**.
21. **Bài 21:** LEAD trên sự kiện sau khi dedup, đúng thứ tự thời gian cho mỗi opportunity, không nhân do joins; R/Python phải cùng sums/counts và duration. Nếu re-entry, phải phân biệt visits với unique opp.
22. **Bài 22:** Nhóm B được theo dõi ít ngày hơn có thể chưa kịp Won. Dùng **same horizon D30/D45** khi đủ trưởng thành, hoặc survival/CIF có điều kiện censoring phù hợp và báo n at risk/maturity.
23. **Bài 23:** Theo dõi Won count/value, Lost reasons, time-to-Won, stage conversion, open backlog/age, customer satisfaction, revenue realized, compliance và sales workload; không chỉ mean close time, tránh đóng Lost ảo.
24. **Bài 24:** Mẫu: “Trong cohort giả lập 24 cơ hội tạo ngày 01/07, tại snapshot D45 có 10 Won, 10 Lost và 4 Open. Closed-deal WR là **50%** trên 20 deal đã đóng, trong khi tỷ lệ Won trên toàn cohort tới D45 là **41,67%** và không phải xác suất thắng cuối cùng. Nếu tính theo face value của deal đã đóng, tỷ lệ thắng là **43,33%**, phản ánh giá trị deal khác nhau giữa hai nguồn. Mean time-to-close của 20 deal đã đóng là **14,8 ngày**, nhưng trung bình Won **22,6 ngày** và Lost **7,0 ngày**. Stage Proposal có 15 deal từng vào, 9 sang Negotiation, 2 Won trực tiếp, 3 Lost và 1 Open; positive exit là **11/15** trên stage entrants. Bốn deal Open có tuổi stage **30–45 ngày** và không được tính như completed durations. KM time-to-any-close có median **D13**, còn xác suất Won trong competing-risks CIF đến D25 là **41,67%**; không thay Lost bằng censored trong KM cho Won. Nên kiểm tra chất lượng event log, nguyên nhân stage aging và thử cải tiến quy trình có guardrails trước khi quy kết thay đổi win rate cho can thiệp sales.”

## 24. Kết luận

**Tỷ lệ thắng và thời gian chốt chỉ có ý nghĩa khi đi cùng định nghĩa cohort, trạng thái cuối, mẫu số, event-time và kiểm duyệt phải.** Với bộ dữ liệu giả lập DATA_ANALYTICS, **24 opportunity** có **10 Won, 10 Lost và 4 Open** tại D45. Closed-deal win rate là **50%**, tỷ lệ đã Won trên cohort là **41,67%**, còn value-weighted closed win rate là **43,33%**. Mean time-to-close trên 20 deal đã đóng là **14,8 ngày**, nhưng mean theo Won **22,6 ngày** và theo Lost **7 ngày** — không nên diễn giải chênh thời gian thành quan hệ nhân quả.

Phân tích stage-entry/exit cho thấy **24 → 20 → 15 → 9** opportunity từng vào Qualified, Discovery, Proposal, Negotiation; có **2 Won trực tiếp từ Proposal**, nên tiến lên Negotiation và thành công tại Proposal là hai KPI khác nhau. Mean duration của stage đã exit lần lượt khoảng **2,87; 4,79; 6,07; 10 ngày**, trong khi bốn cơ hội Open vẫn có **stage age 30, 37, 42, 45 ngày** và không có exit. Kaplan–Meier cho **time to any close** ước lượng median D13, nhưng **time to Won** phải tính Lost là **competing risk** để tránh đánh giá phóng đại xác suất thắng.

Muốn dùng phân tích để cải thiện bán hàng, cần **lịch sử stage đúng grain, cohort và maturity rõ ràng, báo kết quả theo số lượng lẫn giá trị, đánh giá bottleneck không bỏ người đang Open, kiểm soát re-entry và hậu quả của chỉ tiêu vận hành**. Khi đề xuất thay đổi quy trình hay phân bổ nguồn lực, hãy xác định cách kiểm chứng và guardrails thay vì dựa vào một chỉ số CRM tách khỏi bối cảnh. Đó là nền tảng cho **khuyến nghị kinh doanh có căn cứ**.
