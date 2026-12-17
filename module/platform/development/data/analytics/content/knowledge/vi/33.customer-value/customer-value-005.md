# Phân tích chi phí thu hút, phục vụ và giữ chân theo nhóm

## Mục tiêu học tập

Trong chương **Giá trị khách hàng** của module **DATA_ANALYTICS**, giá trị một khách hàng không thể được đánh giá chỉ từ doanh thu hay số booking. Để thu hút, phục vụ và duy trì quan hệ với khách, doanh nghiệp phải chi nhiều khoản khác nhau. Cùng một tổng chi phí có thể mang ý nghĩa rất khác nếu chia cho **tài khoản mới**, **booking được phục vụ** hay **tài khoản thực sự quay lại**.

Câu hỏi xuyên suốt bài:

> **Nhóm tài khoản nào có cấu trúc chi phí thu hút, phục vụ và giữ chân phù hợp với giá trị tạo ra trong 90 ngày đầu, và các chênh lệch đó có đủ cơ sở để quyết định không?**

Sau bài học, bạn có thể:

1. Xác định đúng **cohort, phân khúc tại t0, đơn vị account, đơn vị booking và cửa sổ tài chính/retention**.
2. Phân biệt **Customer Acquisition Cost (CAC)**, **cost-to-serve (CTS)**, **chi phí trực tiếp booking**, **retention spend** và **shared overhead**.
3. Tính chi phí theo **account**, theo **booking** và theo **account có D90 return** mà không tráo mẫu số.
4. Dùng dữ liệu giả lập gồm **270 tài khoản, 2.700 booking và 183 tài khoản quay lại D90** để đối soát số liệu.
5. Xây cầu nối **doanh thu thuần → contribution sau direct → sau serve → sau retention → sau CAC**.
6. Đánh giá **hiệu quả chi phí theo nhóm** nhưng không nhầm số chi tiêu lớn với kém hiệu quả trên mỗi giao dịch.
7. Thực hành **Python/pandas, SQL và R**, tránh join fan-out và trừ cùng một khoản hai lần.
8. Phân tích tác động của **cách phân bổ overhead** và sự khác nhau giữa average allocated cost với marginal/avoidable cost.
9. Nhận ra vì sao **retention spend/observed retained** không phải chi phí nhân quả để giữ thêm một khách.
10. Viết kết luận với **giới hạn dữ liệu, cửa sổ quan sát và kế hoạch kiểm chứng** thay vì tự khẳng định CLV hoặc tác động chiến dịch.

> **Toàn bộ tài khoản, giao dịch và số tiền ở đây là dữ liệu giả lập.** Mọi con số chỉ phục vụ học phương pháp, không phải dữ liệu thực tế của Rental App. Chênh lệch chi phí, doanh thu hoặc retention giữa các nhóm **không tự chứng minh nguyên nhân**; việc lựa chọn chính sách cần dữ liệu đáng tin và thiết kế đánh giá thích hợp.

## 1. Chi phí khách hàng có nhiều tầng

Một nền tảng cho thuê giả lập muốn hiểu ba nhóm tài khoản đã xác định **ngay tại lúc đăng ký**:

- **Ca_nhan:** khách có tài khoản cá nhân.
- **Doi_nho:** nhóm vận hành nhỏ dùng một tài khoản chung cho nghiệp vụ đặt thuê.
- **Doanh_nghiep:** tài khoản tổ chức phát sinh nhiều booking.

Một tài khoản thuộc **đúng một nhóm** trong bài. Trong sản phẩm thực, phân đoạn theo account hay user sẽ quyết định mẫu số và cách phân quyền; **không được đổi từ account sang user giữa tử số và mẫu số**.

Các dòng chi phí cần tách:

| Khoản mục | Mục tiêu | Ví dụ | Cần tránh |
| --- | --- | --- | --- |
| **Acquisition** | Có tài khoản mới đủ điều kiện | Paid media, referral, sales liên quan onboarding | Tính click/lead như account mới |
| **Direct booking costs** | Thực hiện booking | Chiết khấu tại booking, transaction fees đã phân loại trực tiếp | Trừ khoản đã nằm trong doanh thu thuần thêm lần nữa |
| **Cost-to-serve** | Phục vụ hoạt động của account/booking | CSKH phản hồi, vận hành và phần hạ tầng biến đổi | Tính chung cost pool này lại ở retention |
| **Retention programs** | Khuyến khích dùng lại/tiếp tục quan hệ | CRM chủ động, customer-success campaign, ưu đãi quay lại | Coi chi phí chia retained là hiệu quả nhân quả |
| **Shared overhead** | Duy trì năng lực chung | Quản lý, platform fixed capacity | Tự coi chi phí phân bổ là tiền mặt tránh được |

**Điều kiện hạch toán:** một cost line chỉ được trừ **một lần** trong cầu nối contribution margin. Nếu voucher đã làm giảm `net_platform_revenue`, **không trừ voucher thêm lần nữa** ở direct hoặc retention.

### 1.1. Chi phí có mục đích khác nhau không nên gộp vì cùng do một đội chi

Một nhân viên có thể vừa xử lý sự cố booking vừa chủ động liên hệ khách để giữ chân. Nếu toàn bộ lương nhân viên được đưa vào **service** rồi thêm lần nữa vào **retention**, chi phí đã bị đếm đôi.

Cần phân bổ bằng activity/time tracking đáng tin hoặc áp một chính sách nhất quán, có reconciliation với sổ chi phí gốc. Nếu chưa tách được, công bố phần **unallocated/shared** thay vì bịa tỷ lệ để tạo kết quả mong muốn.

### 1.2. Không phải mọi chi phí đều biến đổi theo số booking

Một phần hạ tầng hoặc nhân sự có thể cố định trong ngắn hạn. **Average cost** sau phân bổ không đồng nghĩa **marginal cost** để tiếp nhận một account/booking thêm, và cũng không đồng nghĩa khoản doanh nghiệp sẽ tiết kiệm nếu loại một nhóm.

## 2. Đơn vị đo và dòng thời gian của cohort giả lập

### 2.1. Grain chính là account_id

- **Account mới:** một `account_id` duy nhất, không phải một lượt app open, device_id, user_id hoặc booking_id.
- **Cohort entry t0:** **01/07/2026 00:00 UTC**.
- **Segment:** `account_type_at_signup` được chốt tại t0, không phân nhóm bằng doanh thu hoặc retention hậu t0.
- **Booking:** `booking_id` hoàn tất duy nhất trong cửa sổ đã chốt.
- **Retention D90:** có ít nhất một `value_action` từ account đúng **ngày lịch thứ 90** sau ngày cohort, ở timezone UTC.

### 2.2. Các cửa sổ không nằm hoàn toàn trong cùng tháng

| Giai đoạn | Thời gian UTC | Vai trò |
| --- | --- | --- |
| Acquisition | **01–30/06/2026** | Chi phí đã được xác minh gắn cohort đăng ký ngày 01/07 |
| t0 | **01/07/2026 00:00** | Bắt đầu cohort 270 account |
| D0–D89 | **[01/07, 29/09/2026)** | 90 ngày booking, doanh thu, direct/service/retention costs |
| D90 | **29/09/2026** | Exact-day return của từng account |
| Snapshot | **01/10/2026 00:00** | Đánh giá khi D90 đã kết thúc và có buffer ingestion giả lập |

D0–D89 là **01/07–28/09** (90 ngày), D90 là **29/09**. Dữ liệu bài giả định giá trị và sự kiện đã được ghi đầy đủ trước snapshot. Dữ liệu thật phải kiểm tra **event-time watermark và late arrivals** trước khi gán 0 cho account không thấy quay lại.

**Đây là cohort analysis**, tức gán acquisition cost đã phát sinh trước t0 và outcome trong 90 ngày sau t0 cho **cùng cohort**; không gọi đây là P&L của riêng tháng 9.

### 2.3. Doanh thu sử dụng trong bài là gì?

Cột `net_platform_revenue_m` là **doanh thu phí nền tảng đã ghi nhận** từ booking trong D0–D89, sau các điều chỉnh **đã phản ánh vào con số đó**. Nó **không phải**:

- Gross merchandise value (GMV), nếu GMV còn gồm phần đối tác được hưởng.
- Toàn bộ tiền khách thanh toán khi có khoản phải trả đối tác.
- Dự báo doanh thu tương lai.
- Dòng tiền thu trước chưa đủ điều kiện ghi nhận.

**Đơn vị tài chính của mọi bảng:** **triệu VND**, viết tắt **m VND**. Chẳng hạn **0,80 triệu VND/booking = 800.000 VND/booking**, không phải 0,80 VND.

## 3. Hợp đồng nguồn chi phí và tránh trùng lặp

Một data contract nên quy định:

| Thành phần | Khóa gắn | Quy tắc ghi nhận |
| --- | --- | --- |
| Acquisition | campaign_id, cohort, segment | Tổng tiền thực chi đủ điều kiện, phân bổ đúng một lần |
| Direct booking | booking_id | Booking completed, điều chỉnh/hoàn đã xử lý nhất quán |
| Support | case_id/booking_id/account_id | Không trùng với CRM campaign hoặc operations |
| Variable ops | booking/usage/cost center | Đơn giá và allocation driver rõ |
| Retention | retention_campaign_id, cohort/segment | Chi phí chương trình chủ động, không trùng support |
| Shared costs | Cost pool chung | Giữ riêng hoặc phân bổ với sensitivity analysis |

**Quy tắc QA:** tổng chi phí đã phân bổ theo segment phải bằng **cost pool gốc trong phạm vi**, trừ khoản chưa phân bổ có lý do. Nếu paid marketing được gán cả Cá nhân lẫn Đội nhỏ, không được tính **cùng một hóa đơn** đủ 100% cho hai nhóm.

Không lấy raw event `booking_completed` có retry làm số booking: chuẩn hóa theo **booking_id** và nguồn trạng thái nghiệp vụ trước khi tổng hợp tiền.

### 3.1. Service costs trong bài gồm gì?

Bài chủ ý tách:

\[
S_s=\mathrm{SupportCost}_s+\mathrm{VariableOps}_s.
\]

**Support** là xử lý phục vụ booking (phản hồi hoặc nghiệp vụ liên quan); **operations** là biến phí phục vụ thực hiện booking và hạ tầng. **Direct booking costs** là một nhóm hạch toán khác, không nằm trong hai thành phần trên.

Trong sản xuất, các mục này có thể được kế toán phân loại khác; cần viết lại công thức tương ứng và chắc chắn **không double count**.

### 3.2. Nếu account chưa có booking vẫn phát sinh support?

Có thể có onboarding, hỗ trợ kỹ thuật, account management và usage hạ tầng. Dữ liệu mô phỏng bên dưới **chỉ có account đã booking và gán service costs theo từng booking**. Không suy ra rằng **account không đặt thuê ngoài đời có service cost bằng 0**.

## 4. Các KPI đúng mẫu số

Với segment \(s\), đặt:

- \(N_s\): số **account mới** thuộc cohort.
- \(B_s\): số **booking hoàn tất duy nhất** ở D0–D89.
- \(R_s\): số **account có value_action đúng D90**, khi mọi account đã đủ follow-up.
- \(V_s\): doanh thu thuần.
- \(A_s\): acquisition spend.
- \(D_s\): direct booking costs.
- \(S_s\): cost-to-serve.
- \(H_s\): retention program spend.

Các đại lượng tiền \(V,A,D,S,H\) đều đo bằng **triệu VND**.

### 4.1. Customer Acquisition Cost (CAC)

\[
\boxed{
CAC_s=\frac{A_s}{N_s}.
}
\]

Đơn vị: **triệu VND/account mới**. Không tính trên số lượt click, số lead hoặc tổng account hiện có.

### 4.2. Cost-to-serve theo booking và account

\[
\boxed{
CTS^{booking}_s=\frac{S_s}{B_s}
}
\qquad
\boxed{
CTS^{account}_s=\frac{S_s}{N_s}.
}
\]

Quan hệ đơn vị:

\[
\frac{S_s}{N_s}
=
\frac{S_s}{B_s}\times\frac{B_s}{N_s}.
\]

Doanh nghiệp có thể **tốn service/account hơn** nhưng **ít service/booking hơn**, nếu mỗi account tạo nhiều booking.

### 4.3. Retention spend và D90 retention

\[
\boxed{RetentionSpendPerAccount_s=\frac{H_s}{N_s}.}
\]

\[
\boxed{D90Retention_s=\frac{R_s}{N_s}.}
\]

Có thể báo thêm:

\[
\boxed{
RetentionSpendPerObservedRetained_s=\frac{H_s}{R_s}.
}
\]

Nhưng \(H_s/R_s\) chỉ là **tỷ lệ chi tiêu mô tả trên người quan sát thấy quay lại**, **không** phải chi phí tăng thêm để **tạo ra** một retained account. Account có thể quay lại dù không nhận chiến dịch; không có đối chứng thì không biết phần nào là incremental.

### 4.4. Trường hợp mẫu số bằng 0

- Không có account mới ⇒ CAC/account **không xác định**.
- Không có booking ⇒ CTS/booking **không xác định**.
- Không có retained account ⇒ spend/observed retained **không xác định**.

Trong SQL dùng `NULLIF(denominator,0)`, trong Python dùng NA/NaN với cảnh báo; **không tự điền 0 rồi nói chi phí đơn vị bằng 0**.

## 5. Bộ dữ liệu 270 account: điều kiện giả lập minh bạch

### 5.1. Ba phân khúc được định nghĩa tại t0

| Tham số | Cá nhân | Đội nhỏ | Doanh nghiệp |
| --- | ---: | ---: | ---: |
| **Account mới** \(N_s\) | **120** | **90** | **60** |
| **Booking/account ở D0–D89** | **5** | **10** | **20** |
| **Booking completed** \(B_s\) | **600** | **900** | **1.200** |
| **Net platform revenue/booking**, m VND | **0,80** | **0,90** | **0,95** |
| **Direct cost/booking**, m VND | **0,25** | **1/3** | **0,40** |
| **Support cost/booking**, m VND | **0,08** | **0,06** | **0,05** |
| **Variable ops/booking**, m VND | **0,20** | **0,10** | **0,10** |
| **D90 retained accounts** \(R_s\) | **72** | **63** | **48** |

Số **1/3 triệu VND** là **333.333,33... VND/booking**, cố ý chọn để nhóm Đội nhỏ có tổng direct costs **300 triệu VND** trên 900 booking. Dữ liệu số thực có thể có sai số dấu phẩy động, nên dùng `np.isclose` khi đối soát.

Mọi account trong cùng nhóm được giả định có **cùng số booking** để dễ kiểm chứng phép tính. Thực tế cần xem **phân phối booking, median, P90, outlier và account không booking** trước khi kết luận.

### 5.2. Sổ tài chính gắn cùng cohort

| Chỉ số, **triệu VND** | Cá nhân | Đội nhỏ | Doanh nghiệp | **Tổng** |
| --- | ---: | ---: | ---: | ---: |
| Net platform revenue | **480** | **810** | **1.140** | **2.430** |
| Direct booking costs | **150** | **300** | **480** | **930** |
| Support | **48** | **54** | **60** | **162** |
| Variable operations | **120** | **90** | **120** | **330** |
| **Cost-to-serve = support + ops** | **168** | **144** | **180** | **492** |
| Retention program spend | **36** | **54** | **90** | **180** |
| Acquisition spend | **120** | **180** | **330** | **630** |

Đối soát:

\[
168=48+120,\quad144=54+90,\quad180=60+120.
\]

\[
492=162+330.
\]

**Không trừ thêm tổng 162 support và 330 operations sau khi đã trừ 492 cost-to-serve.**

### 5.3. Chi phí cao tuyệt đối có thể chỉ phản ánh nhiều giao dịch

Cá nhân có 168 triệu VND service trên 600 booking. Doanh nghiệp có 180 triệu service trên 1.200 booking. Tức:

\[
CTS^{booking}_{Ca\_nhan}=\frac{168}{600}=0{,}28.
\]

\[
CTS^{booking}_{Doanh\_nghiep}=\frac{180}{1200}=0{,}15.
\]

Mặc dù doanh nghiệp có **chi phí phục vụ tổng và trên mỗi account cao**, service cost **trên mỗi booking** lại thấp hơn. Một phân tích tốt luôn nêu **số lượng được phục vụ** cùng với tổng chi phí.

## 6. Python: dựng accounts, bookings, return events và cost pools

Mã sau **độc lập**, cần pandas và NumPy. Tạo:

- 270 account, mỗi account một `account_id` và segment.
- 2.700 booking có `booking_id` duy nhất trong **D0–D89**.
- 183 `value_action` D90, mỗi account retained một event.
- 3 acquisition cost entries và 3 retention cost entries tại segment.

~~~python
import numpy as np
import pandas as pd

t0 = pd.Timestamp("2026-07-01T00:00:00Z")
snapshot_at = pd.Timestamp("2026-10-01T00:00:00Z")

spec = pd.DataFrame([
    {
        "segment": "Ca_nhan", "prefix": "C",
        "n_accounts": 120, "n_retained_d90": 72,
        "bookings_per_account": 5,
        "net_revenue_per_booking_m": 0.80,
        "direct_per_booking_m": 0.25,
        "support_per_booking_m": 0.08,
        "ops_per_booking_m": 0.20,
        "acquisition_spend_m": 120.0,
        "retention_spend_m": 36.0,
    },
    {
        "segment": "Doi_nho", "prefix": "T",
        "n_accounts": 90, "n_retained_d90": 63,
        "bookings_per_account": 10,
        "net_revenue_per_booking_m": 0.90,
        "direct_per_booking_m": 1/3,
        "support_per_booking_m": 0.06,
        "ops_per_booking_m": 0.10,
        "acquisition_spend_m": 180.0,
        "retention_spend_m": 54.0,
    },
    {
        "segment": "Doanh_nghiep", "prefix": "D",
        "n_accounts": 60, "n_retained_d90": 48,
        "bookings_per_account": 20,
        "net_revenue_per_booking_m": 0.95,
        "direct_per_booking_m": 0.40,
        "support_per_booking_m": 0.05,
        "ops_per_booking_m": 0.10,
        "acquisition_spend_m": 330.0,
        "retention_spend_m": 90.0,
    },
])

accounts_rows, booking_rows, d90_rows = [], [], []

for s in spec.itertuples(index=False):
    for i in range(1, s.n_accounts + 1):
        account_id = f"{s.prefix}{i:03d}"

        accounts_rows.append({
            "account_id": account_id,
            "segment": s.segment,
            "acquired_at": t0,
        })

        if i <= s.n_retained_d90:
            d90_rows.append({
                "account_id": account_id,
                "event_name": "value_action",
                "event_ts": t0 + pd.Timedelta(days=90, hours=11),
            })

        for j in range(1, s.bookings_per_account + 1):
            day_offset = (3*i + 7*j) % 90

            booking_rows.append({
                "booking_id": f"B-{account_id}-{j:02d}",
                "account_id": account_id,
                "completed_at": (
                    t0 + pd.Timedelta(days=day_offset, hours=10)
                ),
                "status": "completed",
                "net_revenue_m": s.net_revenue_per_booking_m,
                "direct_cost_m": s.direct_per_booking_m,
                "support_cost_m": s.support_per_booking_m,
                "ops_cost_m": s.ops_per_booking_m,
            })

accounts = pd.DataFrame(accounts_rows)
bookings = pd.DataFrame(booking_rows)
d90_events = pd.DataFrame(d90_rows)

acq_ledger = spec[[
    "segment", "acquisition_spend_m"
]].copy()
retention_ledger = spec[[
    "segment", "retention_spend_m"
]].copy()

assert len(accounts) == 270
assert accounts["account_id"].is_unique
assert len(bookings) == 2700
assert bookings["booking_id"].is_unique
assert len(d90_events) == 183
assert d90_events["account_id"].is_unique

assert (bookings["completed_at"] >= t0).all()
assert (
    bookings["completed_at"] < t0 + pd.Timedelta(days=90)
).all()
assert (
    d90_events["event_ts"].dt.normalize()
    == t0 + pd.Timedelta(days=90)
).all()
assert (d90_events["event_ts"] < snapshot_at).all()

print(len(accounts), len(bookings), len(d90_events))
~~~

**Vì sao không cần seed?** Dữ liệu được tạo từ quy tắc xác định, không gọi hàm random. Đây là công cụ tự đối soát số học, không phải mô phỏng phân phối khách hàng thực.

Trong sản xuất, `booking_id` phải được lấy từ sổ nghiệp vụ có kiểm soát trạng thái và điều chỉnh. Nếu booking có nhiều dòng lịch sử, không lấy `SUM(amount)` trực tiếp từ bảng trạng thái khi có thể nhân tiền.

## 7. Python: tổng hợp ở account grain trước khi nối campaign costs

Sai thường gặp nhất là nối một dòng acquisition cost của segment vào **mỗi booking** rồi mới `SUM`, dẫn đến cost bị nhân theo số booking.

Trình tự đúng:

1. Booking ledger đúng một dòng/booking_id.
2. Tổng hợp booking trên account.
3. Nối với cohort account theo quan hệ `one_to_one`.
4. Tính D90 return bằng tập account IDs.
5. Tổng hợp sang segment.
6. Nối cost pool acquisition/retention theo segment **sau cùng**.

~~~python
import pandas as pd
import numpy as np

valid_bookings = bookings.loc[
    bookings["status"].eq("completed")
    & (bookings["completed_at"] >= t0)
    & (bookings["completed_at"] < t0 + pd.Timedelta(days=90))
].copy()

assert valid_bookings["booking_id"].is_unique

bookings_by_account = (
    valid_bookings.groupby("account_id", as_index=False)
    .agg(
        n_bookings=("booking_id", "nunique"),
        revenue_m=("net_revenue_m", "sum"),
        direct_m=("direct_cost_m", "sum"),
        support_m=("support_cost_m", "sum"),
        ops_m=("ops_cost_m", "sum"),
    )
)

returned_ids = set(
    d90_events.loc[
        d90_events["event_name"].eq("value_action"),
        "account_id",
    ]
)

account_facts = accounts.merge(
    bookings_by_account,
    how="left",
    on="account_id",
    validate="one_to_one",
)

numeric_cols = [
    "n_bookings", "revenue_m", "direct_m",
    "support_m", "ops_m",
]
account_facts[numeric_cols] = (
    account_facts[numeric_cols].fillna(0)
)

account_facts["retained_d90"] = (
    account_facts["account_id"].isin(returned_ids)
)

group = (
    account_facts.groupby("segment", as_index=False)
    .agg(
        n_accounts=("account_id", "nunique"),
        n_bookings=("n_bookings", "sum"),
        n_retained=("retained_d90", "sum"),
        revenue_m=("revenue_m", "sum"),
        direct_m=("direct_m", "sum"),
        support_m=("support_m", "sum"),
        ops_m=("ops_m", "sum"),
    )
    .merge(acq_ledger, on="segment", validate="one_to_one")
    .merge(retention_ledger, on="segment", validate="one_to_one")
)

group["serve_m"] = group["support_m"] + group["ops_m"]
group = group.set_index("segment").sort_index()

expected = {
    "Ca_nhan": [120, 600, 72, 480, 150, 168, 36, 120],
    "Doi_nho": [90, 900, 63, 810, 300, 144, 54, 180],
    "Doanh_nghiep": [60, 1200, 48, 1140, 480, 180, 90, 330],
}

cols = [
    "n_accounts", "n_bookings", "n_retained",
    "revenue_m", "direct_m", "serve_m",
    "retention_spend_m", "acquisition_spend_m",
]

for segment, target in expected.items():
    actual = group.loc[segment, cols].astype(float).to_numpy()
    assert np.allclose(actual, target)

assert int(group["n_accounts"].sum()) == 270
assert int(group["n_bookings"].sum()) == 2700
assert int(group["n_retained"].sum()) == 183

print(group[cols].round(3))
~~~

**Điều kiện của `fillna(0)`:** chỉ dùng khi đã biết account **không có booking hợp lệ trong cửa sổ**, và số 0 là đúng theo metric booking. Nếu cost ledger **bị thiếu**, không tự điền 0 rồi làm contribution tăng giả.

## 8. Tính chi phí đơn vị và tỷ lệ D90 theo ba nhóm

| Chỉ tiêu | Cá nhân | Đội nhỏ | Doanh nghiệp |
| --- | ---: | ---: | ---: |
| **CAC, m VND/account** | \(120/120=\) **1,000** | \(180/90=\) **2,000** | \(330/60=\) **5,500** |
| **CTS, m VND/booking** | \(168/600=\) **0,280** | \(144/900=\) **0,160** | \(180/1200=\) **0,150** |
| **CTS, m VND/account** | \(168/120=\) **1,400** | \(144/90=\) **1,600** | \(180/60=\) **3,000** |
| **Retention spend, m VND/account** | \(36/120=\) **0,300** | \(54/90=\) **0,600** | \(90/60=\) **1,500** |
| **D90 exact retention** | \(72/120=\) **60%** | \(63/90=\) **70%** | \(48/60=\) **80%** |
| **Retention spend/observed retained, m VND** | \(36/72=\) **0,500** | \(54/63\approx\) **0,857** | \(90/48=\) **1,875** |

Tổng D90 retention theo account:

\[
\boxed{\frac{72+63+48}{120+90+60}=\frac{183}{270}\approx67{,}78\%.}
\]

Không lấy trung bình không trọng số \((60\%+70\%+80\%)/3=70\%\) rồi gọi là retention **trên tất cả account** vì ba nhóm có kích thước khác nhau.

### 8.1. Python tính các KPI và kiểm tra đơn vị

~~~python
import numpy as np

group["cac_m_per_account"] = (
    group["acquisition_spend_m"] / group["n_accounts"]
)
group["serve_m_per_booking"] = (
    group["serve_m"] / group["n_bookings"]
)
group["serve_m_per_account"] = (
    group["serve_m"] / group["n_accounts"]
)
group["retention_spend_m_per_account"] = (
    group["retention_spend_m"] / group["n_accounts"]
)
group["retention_spend_m_per_observed_retained"] = (
    group["retention_spend_m"] / group["n_retained"]
)
group["d90_retention"] = (
    group["n_retained"] / group["n_accounts"]
)

assert np.isclose(
    group.loc["Doanh_nghiep", "cac_m_per_account"], 5.5
)
assert np.isclose(
    group.loc["Ca_nhan", "serve_m_per_booking"], 0.28
)
assert np.isclose(
    group.loc["Doi_nho", "serve_m_per_booking"], 0.16
)
assert np.isclose(
    group.loc["Doanh_nghiep", "serve_m_per_booking"], 0.15
)
assert np.isclose(
    group.loc["Doi_nho", "d90_retention"], 0.70
)

print(group[[
    "cac_m_per_account",
    "serve_m_per_booking",
    "serve_m_per_account",
    "retention_spend_m_per_account",
    "retention_spend_m_per_observed_retained",
    "d90_retention",
]].round(4))
~~~

**Cách đọc chính xác:** Doanh nghiệp có **CAC cao nhất** và **cost-to-serve/account cao nhất**, nhưng **cost-to-serve/booking thấp nhất**. Từ bảng này không được kết luận họ **có lợi nhất**, vì còn doanh thu, direct costs và retention spend; cũng không được gọi 1,875 triệu/observed retained là **mức chi phí giữ chân tăng thêm**.

## 9. Cầu nối contribution margin: nhìn giá trị sau các tầng chi phí

Theo hợp đồng của bài:

\[
CM_{1,s}=V_s-D_s
\]

\[
CM_{2,s}=V_s-D_s-S_s
\]

\[
CM_{3,s}=V_s-D_s-S_s-H_s
\]

\[
\boxed{
CM90_{\mathrm{after\ CAC},s}
=V_s-D_s-S_s-H_s-A_s.
}
\]

**Các ký hiệu CM1/CM2/CM3 chỉ là quy ước trong bài.** Tổ chức khác có thể phân loại cost khác, nhưng phải giữ taxonomy nhất quán khi đối soát.

| Chỉ tiêu, **triệu VND** | Cá nhân | Đội nhỏ | Doanh nghiệp | **Tổng** |
| --- | ---: | ---: | ---: | ---: |
| Net platform revenue | 480 | 810 | 1.140 | **2.430** |
| Trừ direct booking costs | −150 | −300 | −480 | **−930** |
| **CM1** | **330** | **510** | **660** | **1.500** |
| Trừ cost-to-serve | −168 | −144 | −180 | **−492** |
| **CM2** | **162** | **366** | **480** | **1.008** |
| Trừ retention spend | −36 | −54 | −90 | **−180** |
| **CM3, trước acquisition** | **126** | **312** | **390** | **828** |
| Trừ acquisition spend | −120 | −180 | −330 | **−630** |
| **CM90 sau CAC** | **6** | **132** | **60** | **198** |

**Không gọi 198 triệu VND là lợi nhuận ròng công ty.** Con số chỉ là contribution sau **những cost pools được nêu**, chưa bao gồm tất cả fixed overhead, R&D, pháp lý, chi phí vốn, thuế và các khoản ngoài hợp đồng.

### 9.1. Chuẩn hóa contribution về account

| Nhóm | CM90 sau CAC, m VND | Account | **CM90/account, m VND** |
| --- | ---: | ---: | ---: |
| Cá nhân | 6 | 120 | **0,050** |
| Đội nhỏ | 132 | 90 | **1,467** |
| Doanh nghiệp | 60 | 60 | **1,000** |
| **Tổng** | 198 | 270 | **0,733** |

Trong **90 ngày đầu và theo cấu trúc chi phí của bài**, nhóm Đội nhỏ có contribution/account cao nhất; doanh nghiệp có nhiều booking và doanh thu/account hơn nhưng CAC lớn. **Không thể suy ra CLV lifetime xếp hạng giống CM90.**

### 9.2. Python kiểm tra cầu nối tiền

~~~python
group["cm1_m"] = group["revenue_m"] - group["direct_m"]
group["cm2_m"] = group["cm1_m"] - group["serve_m"]
group["cm3_m"] = (
    group["cm2_m"] - group["retention_spend_m"]
)
group["cm90_after_cac_m"] = (
    group["cm3_m"] - group["acquisition_spend_m"]
)
group["cm90_m_per_account"] = (
    group["cm90_after_cac_m"] / group["n_accounts"]
)

expected_cm = {
    "Ca_nhan": [330, 162, 126, 6],
    "Doi_nho": [510, 366, 312, 132],
    "Doanh_nghiep": [660, 480, 390, 60],
}

for segment, values in expected_cm.items():
    assert np.allclose(
        group.loc[
            segment,
            ["cm1_m","cm2_m","cm3_m","cm90_after_cac_m"]
        ].astype(float).to_numpy(),
        values,
    )

assert np.isclose(group["cm1_m"].sum(), 1500)
assert np.isclose(group["cm2_m"].sum(), 1008)
assert np.isclose(group["cm3_m"].sum(), 828)
assert np.isclose(group["cm90_after_cac_m"].sum(), 198)

print(group[[
    "cm1_m", "cm2_m", "cm3_m",
    "cm90_after_cac_m", "cm90_m_per_account"
]].round(3))
~~~

### 9.3. Chi phí bình quân khác chi phí tăng thêm

Một đội support có lương cố định, vẫn đủ sức xử lý booking tăng 10% mà chưa cần tuyển. Khi đó:

- Allocated support cost/booking có thể dương.
- Marginal support cost của booking tiếp theo có thể thấp.
- Nếu vượt công suất và phải tuyển thêm, marginal cost có thể tăng đột ngột.

Ngược lại, nếu có phí bên thứ ba tính **trên từng booking**, khoản đó thường tăng theo volume. Để đưa ra quyết định cắt/đầu tư, cần **avoidable cost** và **capacity constraints**, không chỉ average allocated cost.

## 10. Sensitivity: phân bổ cùng một shared pool theo hai driver

Giả sử còn **54 triệu VND chi phí chung** trong 90 ngày, **chưa nằm trong bảng CM90**. Có hai cách phân bổ minh họa — **chỉ chọn một cách tại một thời điểm**, không cộng cùng một pool hai lần.

### 10.1. Theo số account mới

Chi phí chung/account:

\[
54/270=0{,}20\text{ triệu VND/account}.
\]

| Nhóm | Account | Allocated shared cost | CM90 sau phân bổ |
| --- | ---: | ---: | ---: |
| Cá nhân | 120 | **24** | **−18** |
| Đội nhỏ | 90 | **18** | **114** |
| Doanh nghiệp | 60 | **12** | **48** |
| **Tổng** | 270 | **54** | **144** |

### 10.2. Theo số booking completed

Chi phí chung/booking:

\[
54/2700=0{,}02\text{ triệu VND/booking}.
\]

| Nhóm | Booking | Allocated shared cost | CM90 sau phân bổ |
| --- | ---: | ---: | ---: |
| Cá nhân | 600 | **12** | **−6** |
| Đội nhỏ | 900 | **18** | **114** |
| Doanh nghiệp | 1.200 | **24** | **36** |
| **Tổng** | 2.700 | **54** | **144** |

Tổng contribution sau shared overhead đều là **144 triệu VND**, nhưng profit phân bổ theo segment **khác nhau**. Lý do là **phương pháp allocation**, không phải tổng chi phí công ty thay đổi.

### 10.3. Python tự đối soát hai driver

~~~python
import numpy as np
import pandas as pd

shared_pool_m = 54.0

allocated_by_account = (
    shared_pool_m * group["n_accounts"]
    / group["n_accounts"].sum()
)
allocated_by_booking = (
    shared_pool_m * group["n_bookings"]
    / group["n_bookings"].sum()
)

sensitivity = pd.DataFrame({
    "base_cm90_m": group["cm90_after_cac_m"],
    "shared_by_account_m": allocated_by_account,
    "cm_after_account_alloc_m": (
        group["cm90_after_cac_m"] - allocated_by_account
    ),
    "shared_by_booking_m": allocated_by_booking,
    "cm_after_booking_alloc_m": (
        group["cm90_after_cac_m"] - allocated_by_booking
    ),
})

assert np.isclose(allocated_by_account.sum(), 54)
assert np.isclose(allocated_by_booking.sum(), 54)
assert np.isclose(
    sensitivity["cm_after_account_alloc_m"].sum(), 144
)
assert np.isclose(
    sensitivity["cm_after_booking_alloc_m"].sum(), 144
)
assert np.isclose(
    sensitivity.loc["Ca_nhan", "cm_after_account_alloc_m"],
    -18,
)
assert np.isclose(
    sensitivity.loc["Ca_nhan", "cm_after_booking_alloc_m"],
    -6,
)

print(sensitivity.round(2))
~~~

**Không suy ra** loại bỏ khách Cá nhân sẽ tiết kiệm ngay 24 triệu VND chỉ vì driver account gán 24 triệu overhead cho nhóm. Cần biết shared pool có **thực sự tránh được** khi giảm account hay không.

## 11. Attribution, cohort denominator và tính hợp lệ của nhóm

### 11.1. CAC không phải cost per lead

Nếu một campaign có 10.000 impression, 500 visit, 160 lead và **120 account mới**, chi phí acquisition tương ứng là 120 triệu VND, thì:

\[
CAC=120/120=1\text{ triệu VND/account mới}.
\]

Không dùng mẫu số **10.000 impression** hoặc **160 lead** rồi cũng gọi kết quả là CAC. Đó là các chỉ số phễu thu hút khác.

Nếu một account qua cả paid và sales, cần quy tắc attribution. **Một cost line không được gán 100% cho hai segment** rồi cộng tổng như có hai lần chi.

### 11.2. Đừng lọc người có booking làm mẫu số CAC sau khi thấy outcome

Ví dụ **riêng**, không cộng vào mô phỏng chính: một cohort 270 account có acquisition spend 630 triệu, nhưng chỉ 220 account có booking.

\[
CAC=630/270\approx2{,}333\text{ triệu/new account}.
\]

\[
CostPerNewTransactingAccount=630/220\approx2{,}864\text{ triệu}.
\]

Cả hai tỷ lệ đều có thể tính nếu định nghĩa rõ, nhưng **không được cùng gọi là CAC/new account**. Lọc theo việc booking xảy ra sau t0 có thể làm lệch phân tích acquisition gốc.

### 11.3. Phân khúc theo dữ liệu hậu t0 là bẫy

Nếu định nghĩa “nhóm giá trị cao” là những người **đã tạo doanh thu cao trong D0–D89**, rồi so CM90 cao giữa nhóm ấy và phần còn lại, chênh lệch gần như là hệ quả **của cách tạo nhóm**.

Trong bài, `account_type_at_signup` được chốt trước outcome. Dữ liệu thực có thể có nhiều account/user chồng lấp hoặc đổi loại account; khi đó cần chính sách phân đoạn **snapshot tại t0**, version, quyền dữ liệu và quy tắc đổi segment theo thời gian.

### 11.4. Maturity và cohort calendar

D90 exact retention chỉ đo được nếu **ngày D90 đã kết thúc** và **nguồn tracking đủ tin cậy**. Account đăng ký 01/09/2026 sẽ chưa tới D90 tại snapshot 01/10; gán họ “không quay lại” bằng 0 tạo churn giả.

Các nhóm có thời điểm gia nhập khác nhau cũng có thể lệch seasonality, campaign và giá; nên so **cohort đủ follow-up**, xem **mature n theo nhóm** và kiểm tra cohort mix. Dữ liệu chính có cùng t0 và đủ D90 cho 270 account, nhưng đó chỉ là giả định mô phỏng.


## 12. Đánh giá chi phí giữ chân: correlation không phải incrementality

Trong dữ liệu chính, ba nhóm có:

| Nhóm | Retention spend, m VND | D90 retained/account | D90 retention |
| --- | ---: | ---: | ---: |
| Cá nhân | 36 | 72/120 | **60%** |
| Đội nhỏ | 54 | 63/90 | **70%** |
| Doanh nghiệp | 90 | 48/60 | **80%** |

Một nhận xét sai thường gặp:

> “Doanh nghiệp được chi 90 triệu và có retention 80%, vậy chi nhiều tiền giữ chân chắc chắn làm tăng retention.”

Các nhóm vốn khác nhau ở **mục đích, quy mô booking, loại hợp đồng, khả năng quay lại và chi phí phục vụ**. Không có nhóm đối chứng phù hợp, không thể suy rằng mức chi retention **gây ra** D90 cao hơn.

### 12.1. Retention cost per observed retained chỉ là một tỷ lệ kế toán

\[
\frac{36}{72}=0{,}500,\quad
\frac{54}{63}\approx0{,}857,\quad
\frac{90}{48}=1{,}875
\]

triệu VND/account **được thấy quay lại**.

Đây **không phải** incremental cost per retained, vì chưa biết bao nhiêu account sẽ quay lại **mà không có chiến dịch**. Nếu chỉ nhắm người vốn sắp quay lại, chỉ số mô tả này có thể thấp mà tác động nhân quả gần bằng 0.

### 12.2. Tình huống A/B riêng biệt

**Không cộng số liệu này vào cohort 270 account.** Giả sử 200 account đủ điều kiện **trước randomization** được chia:

- **Treatment:** 100 account nhận chiến dịch; **68** account retained D30.
- **Control:** 100 account không nhận chiến dịch; **60** account retained D30.
- Chi retention chương trình **tăng thêm** ở treatment: **9 triệu VND**; control không phát sinh khoản chương trình này.
- Contribution bình quân **trước retention program cost** trong 30 ngày: treatment **0,42 triệu/account**, control **0,35 triệu/account**.
- Hai arm có cửa sổ D30 đã trưởng thành và nguồn outcome được đo nhất quán.

Chênh lệch retention:

\[
\widehat\Delta_R=\frac{68}{100}-\frac{60}{100}
=\boxed{8\text{ điểm phần trăm}}.
\]

Với 100 account được treatment, **số retained tăng thêm kỳ vọng ước lượng**:

\[
\widehat{N}_{inc}=100(0{,}08)=\boxed{8\text{ account}}.
\]

Đây không phải thông tin nhận diện chính xác **tám account cụ thể nào** nhờ campaign mới quay lại.

Incremental cost per retained ước lượng:

\[
\boxed{ICPR=\frac{9}{8}
=1{,}125\text{ triệu VND/account retained tăng thêm}.}
\]

Chỉ số ICPR **không ổn định** nếu \(\widehat\Delta_R\) gần 0 hoặc âm. Không lấy 9/68 và gọi là incremental cost nếu đang muốn đo hiệu quả nhân quả.

### 12.3. Incremental contribution có thể âm dù return tăng

Chênh lệch contribution trước retention program cost:

\[
100(0{,}42-0{,}35)=\boxed{7\text{ triệu VND}}.
\]

Trừ **9 triệu** retention spend tăng thêm:

\[
\boxed{\Delta CM_{\mathrm{net}}=7-9=-2\text{ triệu VND}}
\]

cho cửa sổ 30 ngày. Vậy **ước lượng contribution ngắn hạn sau chi retention là âm**, dù D30 retention treatment cao hơn.

Điều này **không chứng minh** chương trình chắc chắn không có giá trị dài hạn. Dữ liệu chưa đo hậu quả các tháng sau, độ bất định và khả năng tổng hợp kết quả cho khách khác.

### 12.4. Kiểm tra bất định, không chỉ hiệu điểm

Độ lệch chuẩn xấp xỉ cho chênh lệch hai tỷ lệ độc lập:

\[
SE\approx\sqrt{
\frac{0{,}68(1-0{,}68)}{100}
+\frac{0{,}60(1-0{,}60)}{100}
}
=\sqrt{0{,}004576}\approx0{,}0676.
\]

Khoảng Wald 95% gần đúng:

\[
0{,}08\pm1{,}96(0{,}0676)
\approx[-0{,}053,\ 0{,}213].
\]

Khoảng **chứa 0**: không đủ bằng chứng để công bố campaign làm tăng D30 ở mức ý nghĩa 5% chỉ từ ví dụ này. Đây là minh họa gần đúng; phép phân tích thật cần mô hình sai số/phương pháp CI phù hợp thiết kế randomization, clustering, kiểm tra phân bổ và maturity.

~~~python
import numpy as np

n_t, n_c = 100, 100
returned_t, returned_c = 68, 60
incremental_retention_spend_m = 9.0

p_t = returned_t / n_t
p_c = returned_c / n_c
uplift = p_t - p_c
extra_retained_est = n_t * uplift

cost_per_extra_retained_m = (
    incremental_retention_spend_m / extra_retained_est
    if extra_retained_est > 0 else np.nan
)

extra_cm_before_spend_m = n_t*(0.42-0.35)
extra_cm_after_spend_m = (
    extra_cm_before_spend_m
    - incremental_retention_spend_m
)

se = np.sqrt(
    p_t*(1-p_t)/n_t + p_c*(1-p_c)/n_c
)
ci_approx = (uplift-1.96*se, uplift+1.96*se)

assert np.isclose(uplift, 0.08)
assert np.isclose(extra_retained_est, 8)
assert np.isclose(cost_per_extra_retained_m, 1.125)
assert np.isclose(extra_cm_before_spend_m, 7)
assert np.isclose(extra_cm_after_spend_m, -2)

print(uplift, extra_retained_est, cost_per_extra_retained_m)
print(extra_cm_after_spend_m, ci_approx)
~~~

**Ràng buộc:** cần randomize ở đúng đơn vị (account nếu outcome và cost ở account), không điều kiện hóa hậu assignment vào “người mở email”, không trộn event của nhiều thành viên trong cùng tổ chức như các quan sát độc lập. Theo dõi guardrails về khiếu nại, lỗi, unsubscribe và giá trị booking thay vì chỉ D30 return.

## 13. LTV/CAC và payback: không biến 90 ngày thành lifetime

Trong dữ liệu chính, CM90 sau CAC của cả ba nhóm đều dương. Nhưng:

- Chưa có hành vi sau D90.
- Chưa biết churn dài hạn, seasonality hoặc số booking các kỳ sau.
- Chưa có toàn bộ fixed overhead/chi phí vốn/thuế.
- Chưa biết dòng tiền thu/chi có cùng lúc với ghi nhận doanh thu không.
- Có thể có refund, chargeback hoặc hợp đồng thay đổi sau snapshot.

**Không được gọi CM90 sau CAC là CLV lifetime**, cũng không mặc định nhân CM90 với bốn quý để tính CLV năm sau.

### 13.1. Tỷ lệ CM3/acquisition spend chỉ là 90-day proxy

\[
Q_{90,s}=\frac{CM_{3,s}}{A_s}.
\]

| Nhóm | CM3, m VND | Acquisition, m VND | **Q90** |
| --- | ---: | ---: | ---: |
| Cá nhân | 126 | 120 | **1,05** |
| Đội nhỏ | 312 | 180 | **1,73** |
| Doanh nghiệp | 390 | 330 | **1,18** |

Đây là **contribution trong 90 ngày trước CAC trên mỗi đồng acquisition**, không phải **LTV/CAC** dự báo cho cả đời khách.

Để ước tính CLV theo hướng contribution, có thể mô hình hóa:

\[
CLV_{s,H}=
\sum_{t=1}^{H}
\frac{
E[\text{net revenue}_t
-\text{direct}_t
-\text{serve}_t
-\text{retention}_t\mid s]
}{
(1+r)^t
},
\]

với các kỳ và lãi suất chiết khấu \(r\) **nhất quán**. Muốn dùng tỷ lệ CLV/CAC, phải chọn rõ CLV **trước hay sau acquisition**, tránh trừ acquisition hai lần.

### 13.2. Thời gian hoàn vốn (payback) cần dòng theo thời gian

Nếu tổng contribution sau 90 ngày lớn hơn CAC, bảng tổng **vẫn không cho biết ngày cụ thể** contribution tích lũy vượt CAC. Cần:

- Phân bổ revenue và từng cost theo ngày/tháng hoặc booking thực.
- Xác định **accrual payback hay cash payback**.
- Xét invoice, collection delay và working capital.
- Đóng băng source snapshot và policy hoàn/hủy.

Một account doanh nghiệp trả tiền sau 60 ngày có thể tạo accrual contribution sớm nhưng cash payback muộn. Không kết luận “payback ngày 30” từ tổng 90 ngày.

## 14. SQL PostgreSQL: chi phí theo nhóm mà không nhân số dòng

Các bảng sau là **schema giả định**, không có truy vấn nào được chạy trên hệ thống thật:

- `core.accounts(account_id,account_type_at_signup,acquired_at)`.
- `core.bookings(booking_id,account_id,completed_at,status,net_revenue_m,direct_cost_m,support_cost_m,ops_cost_m)`.
- `analytics.events(account_id,event_name,event_ts)`.
- `finance.acquisition_cost_by_cohort(cohort_date,segment,cost_m)`.
- `finance.retention_cost_by_cohort(cohort_date,segment,cost_m)`.

Hai bảng tài chính cuối được giả định là **mỗi cohort/segment một dòng đã phân bổ đúng cost pools**, không phải raw campaign log. Acquisition cost gắn tháng 6 cho cohort 01/07; retention cost gắn D0–D89. Với nguồn thật phải xác minh bảng đã aggregate đúng và **không trùng khoản**.

### 14.1. Ví dụ SQL sai do fan-out

~~~sql
-- MINH HỌA SAI, không dùng trong báo cáo:
SELECT
    a.account_type_at_signup AS segment,
    SUM(c.cost_m) AS acquisition_cost_wrong
FROM core.accounts AS a
JOIN core.bookings AS b
  ON b.account_id = a.account_id
JOIN finance.acquisition_cost_by_cohort AS c
  ON c.segment = a.account_type_at_signup
 AND c.cohort_date = DATE '2026-07-01'
WHERE a.acquired_at = TIMESTAMPTZ '2026-07-01 00:00:00+00'
GROUP BY a.account_type_at_signup;
~~~

Nếu Cá nhân có một cost row **120 triệu** và 600 booking, `SUM(c.cost_m)` thành **120×600=72.000 triệu VND**. Đó là chi phí **bị nhân bởi join**, không phải tiền chi thật.

### 14.2. Đúng: chuẩn hóa booking, tổng hợp account, rồi mới nối cost pools

~~~sql
-- PostgreSQL minh họa.
-- core.bookings phải là một dòng chuẩn trên mỗi booking_id;
-- mọi source đã áp policy status, refund và quyền dữ liệu.
WITH cohort AS (
    SELECT
        account_id,
        account_type_at_signup AS segment,
        acquired_at
    FROM core.accounts
    WHERE acquired_at = TIMESTAMPTZ '2026-07-01 00:00:00+00'
),
booking_by_account AS (
    SELECT
        c.account_id,
        COUNT(DISTINCT b.booking_id) AS n_bookings,
        COALESCE(SUM(b.net_revenue_m), 0) AS revenue_m,
        COALESCE(SUM(b.direct_cost_m), 0) AS direct_m,
        COALESCE(SUM(b.support_cost_m), 0) AS support_m,
        COALESCE(SUM(b.ops_cost_m), 0) AS ops_m
    FROM cohort AS c
    LEFT JOIN core.bookings AS b
      ON b.account_id = c.account_id
     AND b.status = 'completed'
     AND b.completed_at >= c.acquired_at
     AND b.completed_at < c.acquired_at + INTERVAL '90 days'
    GROUP BY c.account_id
),
d90_returners AS (
    SELECT DISTINCT c.account_id
    FROM cohort AS c
    JOIN analytics.events AS e
      ON e.account_id = c.account_id
     AND e.event_name = 'value_action'
     AND (e.event_ts AT TIME ZONE 'UTC')::date
         = (c.acquired_at AT TIME ZONE 'UTC')::date + 90
),
account_facts AS (
    SELECT
        c.account_id, c.segment,
        COALESCE(b.n_bookings, 0) AS n_bookings,
        COALESCE(b.revenue_m, 0) AS revenue_m,
        COALESCE(b.direct_m, 0) AS direct_m,
        COALESCE(b.support_m, 0) AS support_m,
        COALESCE(b.ops_m, 0) AS ops_m,
        (r.account_id IS NOT NULL) AS retained_d90
    FROM cohort AS c
    LEFT JOIN booking_by_account AS b
      ON b.account_id = c.account_id
    LEFT JOIN d90_returners AS r
      ON r.account_id = c.account_id
),
segment_facts AS (
    SELECT
        segment,
        COUNT(*) AS n_accounts,
        SUM(n_bookings) AS n_bookings,
        COUNT(*) FILTER (WHERE retained_d90) AS n_retained,
        SUM(revenue_m) AS revenue_m,
        SUM(direct_m) AS direct_m,
        SUM(support_m + ops_m) AS serve_m
    FROM account_facts
    GROUP BY segment
)
SELECT
    f.segment,
    f.n_accounts,
    f.n_bookings,
    f.n_retained,
    f.revenue_m,
    f.direct_m,
    f.serve_m,
    a.cost_m AS acquisition_m,
    h.cost_m AS retention_m,
    a.cost_m / NULLIF(f.n_accounts, 0) AS cac_m_per_account,
    f.serve_m / NULLIF(f.n_bookings, 0) AS cts_m_per_booking,
    f.n_retained::numeric
        / NULLIF(f.n_accounts, 0) AS d90_retention,
    (
        f.revenue_m - f.direct_m - f.serve_m
        - h.cost_m - a.cost_m
    ) AS cm90_after_cac_m
FROM segment_facts AS f
LEFT JOIN finance.acquisition_cost_by_cohort AS a
  ON a.segment = f.segment
 AND a.cohort_date = DATE '2026-07-01'
LEFT JOIN finance.retention_cost_by_cohort AS h
  ON h.segment = f.segment
 AND h.cohort_date = DATE '2026-07-01'
ORDER BY f.segment;
~~~

**Những giả định cần kiểm tra trước sản xuất:**

1. `core.bookings` thật sự có **một dòng hợp lệ/booking_id** sau xử lý refund/status. `COUNT(DISTINCT booking_id)` **không sửa được SUM tiền bị nhân đôi** nếu nhiều dòng của cùng booking vẫn tồn tại.
2. `core.accounts` có **một dòng/account_id** trong cohort, không join thay đổi account type qua các phiên bản.
3. Finance cost tables có **một dòng/cohort/segment**; nếu chưa, aggregate từ ledger và đối soát trước khi join.
4. Nếu thiếu cost row, `NULL` phải báo **missing cost**. Không `COALESCE` thành 0 nếu chưa xác minh thật sự không phát sinh tiền.
5. D90 đã mature; event_time đáng tin, loại bot/test và tuân analytics permission.
6. Segment allocation tổng hợp phải reconcile với sổ kế toán; không dùng cùng cost pool vào nhiều nhóm.

### 14.3. SQL kiểm tra duplicate và dữ liệu tài chính

~~~sql
-- Một account có nhiều bản ghi bất thường.
SELECT account_id, COUNT(*) AS n_rows
FROM core.accounts
GROUP BY account_id
HAVING COUNT(*) > 1;

-- Một booking_id có nhiều dòng, cần tìm nguồn chuẩn.
SELECT booking_id, COUNT(*) AS n_rows
FROM core.bookings
GROUP BY booking_id
HAVING COUNT(*) > 1;

-- Nhiều cost rows cho cùng cohort/segment là nguy cơ fan-out.
SELECT cohort_date, segment, COUNT(*) AS n_rows
FROM finance.acquisition_cost_by_cohort
GROUP BY cohort_date, segment
HAVING COUNT(*) > 1;
~~~

Không tùy tiện dedup booking bằng `DISTINCT(account_id, amount)`: hai booking hợp lệ có thể cùng số tiền. Cần booking_id + trạng thái và adjustment ledger.

## 15. Base R: tạo lại mô phỏng và tính unit economics

Khối R này **độc lập với Python**, không cần file. Các giá trị đã cố định nên không cần `set.seed`.

### 15.1. Sinh 270 account, 2.700 booking, 183 event D90

~~~r
t0 <- as.POSIXct("2026-07-01 00:00:00", tz="UTC")

spec <- data.frame(
  segment=c("Ca_nhan", "Doi_nho", "Doanh_nghiep"),
  prefix=c("C","T","D"),
  n_accounts=c(120L,90L,60L),
  n_retained=c(72L,63L,48L),
  bookings_per_account=c(5L,10L,20L),
  revenue_per_booking_m=c(.80,.90,.95),
  direct_per_booking_m=c(.25,1/3,.40),
  support_per_booking_m=c(.08,.06,.05),
  ops_per_booking_m=c(.20,.10,.10),
  acquisition_spend_m=c(120,180,330),
  retention_spend_m=c(36,54,90),
  stringsAsFactors=FALSE
)

account_rows <- list()
booking_rows <- list()
return_rows <- list()

for (s in seq_len(nrow(spec))) {
  for (i in seq_len(spec$n_accounts[s])) {
    id <- sprintf("%s%03d",spec$prefix[s],i)

    account_rows[[length(account_rows)+1L]] <- data.frame(
      account_id=id,
      segment=spec$segment[s],
      acquired_at=t0,
      stringsAsFactors=FALSE
    )

    if (i<=spec$n_retained[s]) {
      return_rows[[length(return_rows)+1L]] <- data.frame(
        account_id=id,
        event_name="value_action",
        event_ts=t0+(90*24+11)*3600,
        stringsAsFactors=FALSE
      )
    }

    for (j in seq_len(spec$bookings_per_account[s])) {
      day_offset <- (3*i+7*j) %% 90

      booking_rows[[length(booking_rows)+1L]] <- data.frame(
        booking_id=sprintf("B-%s-%02d",id,j),
        account_id=id,
        completed_at=t0+(day_offset*24+10)*3600,
        status="completed",
        net_revenue_m=spec$revenue_per_booking_m[s],
        direct_cost_m=spec$direct_per_booking_m[s],
        support_cost_m=spec$support_per_booking_m[s],
        ops_cost_m=spec$ops_per_booking_m[s],
        stringsAsFactors=FALSE
      )
    }
  }
}

accounts <- do.call(rbind,account_rows)
bookings <- do.call(rbind,booking_rows)
d90_events <- do.call(rbind,return_rows)

row.names(accounts) <- NULL
row.names(bookings) <- NULL
row.names(d90_events) <- NULL

stopifnot(
  nrow(accounts)==270,
  nrow(bookings)==2700,
  nrow(d90_events)==183,
  !anyDuplicated(accounts$account_id),
  !anyDuplicated(bookings$booking_id),
  !anyDuplicated(d90_events$account_id),
  all(bookings$completed_at>=t0),
  all(bookings$completed_at<t0+90*24*3600)
)

cat("Accounts:",nrow(accounts),"\n")
cat("Bookings:",nrow(bookings),"\n")
cat("D90 retained:",nrow(d90_events),"\n")
~~~

### 15.2. Tổng hợp theo segment và đối soát contribution

~~~r
# Booking có một account chủ; lấy segment qua khóa đúng.
idx <- match(bookings$account_id,accounts$account_id)
stopifnot(!anyNA(idx))
bookings$segment <- accounts$segment[idx]

n_acct <- aggregate(
  account_id ~ segment, accounts, FUN=length
)
names(n_acct)[2] <- "n_accounts"

n_book <- aggregate(
  booking_id ~ segment, bookings, FUN=length
)
names(n_book)[2] <- "n_bookings"

ridx <- match(d90_events$account_id,accounts$account_id)
rsegment <- accounts$segment[ridx]

n_ret <- aggregate(
  x=rep(1L,length(rsegment)),
  by=list(segment=rsegment),
  FUN=sum
)
names(n_ret)[2] <- "n_retained"

money_cols <- c(
  "net_revenue_m","direct_cost_m",
  "support_cost_m","ops_cost_m"
)
money <- aggregate(
  bookings[,money_cols],
  by=list(segment=bookings$segment),
  FUN=sum
)

group <- Reduce(
  function(x,y) merge(x,y,by="segment",all=TRUE),
  list(n_acct,n_book,n_ret,money)
)
costs <- spec[,c(
  "segment","acquisition_spend_m","retention_spend_m"
)]
group <- merge(group,costs,by="segment")

group <- group[match(
  c("Ca_nhan","Doi_nho","Doanh_nghiep"),
  group$segment
), ]

group$serve_m <- group$support_cost_m+group$ops_cost_m
group$cac_m <- group$acquisition_spend_m/group$n_accounts
group$cts_m_booking <- group$serve_m/group$n_bookings
group$cts_m_account <- group$serve_m/group$n_accounts
group$d90_retention <- group$n_retained/group$n_accounts

group$cm1_m <- group$net_revenue_m-group$direct_cost_m
group$cm2_m <- group$cm1_m-group$serve_m
group$cm3_m <- group$cm2_m-group$retention_spend_m
group$cm90_after_cac_m <- (
  group$cm3_m-group$acquisition_spend_m
)

print(group)

stopifnot(
  all(group$n_accounts==c(120,90,60)),
  all(group$n_bookings==c(600,900,1200)),
  all(group$n_retained==c(72,63,48)),
  isTRUE(all.equal(group$serve_m,c(168,144,180))),
  isTRUE(all.equal(group$cm1_m,c(330,510,660))),
  isTRUE(all.equal(group$cm2_m,c(162,366,480))),
  isTRUE(all.equal(group$cm3_m,c(126,312,390))),
  isTRUE(all.equal(group$cm90_after_cac_m,c(6,132,60))),
  isTRUE(all.equal(sum(group$cm90_after_cac_m),198))
)
~~~

### 15.3. R kiểm tra hai phương án shared cost

~~~r
shared_m <- 54

shared_account <- (
  shared_m*group$n_accounts/sum(group$n_accounts)
)
shared_booking <- (
  shared_m*group$n_bookings/sum(group$n_bookings)
)

cm_after_account_driver <- group$cm90_after_cac_m-shared_account
cm_after_booking_driver <- group$cm90_after_cac_m-shared_booking

stopifnot(
  isTRUE(all.equal(shared_account,c(24,18,12))),
  isTRUE(all.equal(shared_booking,c(12,18,24))),
  isTRUE(all.equal(cm_after_account_driver,c(-18,114,48))),
  isTRUE(all.equal(cm_after_booking_driver,c(-6,114,36)))
)

print(data.frame(
  segment=group$segment,
  cm_after_account_driver=cm_after_account_driver,
  cm_after_booking_driver=cm_after_booking_driver
))
~~~

**Không được kỳ vọng** thứ tự dòng của pandas/R giống nhau; cần đối soát **theo segment ID**, monetary units và định nghĩa. Dữ liệu thật cũng cần kiểm tra số tiền được ghi sau hoàn/hủy, account ownership, timezone và cost-pool reconciliation.

## 16. Dashboard: không chỉ xếp nhóm theo CAC thấp

Một dashboard nên có nhiều lớp để tránh quyết định sai từ một KPI:

| Lớp | Metric kèm đơn vị | Câu hỏi |
| --- | --- | --- |
| **Quy mô** | Account mới, booking completed, booking/account | Nhóm nào có volume? |
| **Doanh thu** | Net platform revenue, revenue/account | Nhóm nào tạo nguồn giá trị đã ghi nhận? |
| **Thu hút** | Acquisition spend, CAC/account | Chi phí có account mới? |
| **Phục vụ** | Cost-to-serve/booking và /account | Hiệu quả phục vụ hay cường độ sử dụng? |
| **Giữ chân** | Spend/account, D90 retained/eligible | Chi bao nhiêu và ai có return? |
| **Contribution** | CM1/CM2/CM3/CM90 sau CAC | Tầng nào làm đổi kết luận? |
| **Chất lượng** | Cost completeness, maturity, ledger coverage | Có chắc số đủ và đúng grain? |
| **Độ nhạy** | CM theo các phương pháp overhead allocation | Kết luận có phụ thuộc driver? |

**Không đặt số triệu VND/account và % retention trên cùng một trục tung** rồi nhận xét nhóm có thanh cao hơn là tốt hơn. Dùng bảng đơn vị rõ hoặc small multiples, ghi cohort window và sample size.

### 16.1. Python: biểu đồ đóng góp/account

~~~python
import matplotlib.pyplot as plt

plot_data = group[[
    "cm90_m_per_account"
]].sort_values("cm90_m_per_account")

fig, ax = plt.subplots(figsize=(8,4.5))
bars = ax.barh(
    plot_data.index,
    plot_data["cm90_m_per_account"]
)

ax.bar_label(
    bars,
    labels=[
        f"{v:.3f}"
        for v in plot_data["cm90_m_per_account"]
    ],
    padding=3,
)
ax.axvline(0,linewidth=1)
ax.grid(axis="x",alpha=0.2)
ax.set(
    title="CM90 sau CAC — dữ liệu giả lập",
    xlabel="Triệu VND / account mới",
    ylabel="Phân khúc tại t0",
)

fig.tight_layout()
plt.show()
~~~

Đây là chart **mô tả dữ liệu chế tác**, không có confidence interval. Trong phân tích thật, cần xem phân phối contribution/account (median, P10/P90), số account, độ bất định sampling và độ nhạy cost policy.

### 16.2. Ví dụ nhận định tốt

> “Nhóm doanh nghiệp có CAC 5,5 triệu/account, cao hơn đội nhỏ 2,0; đồng thời CTS/booking thấp hơn, 0,15 so với 0,16 triệu. CM90 sau các cost pools trong mô phỏng là 1,0 triệu/account ở doanh nghiệp và khoảng 1,467 triệu/account ở đội nhỏ. Đây là kết quả 90 ngày đầu và còn nhạy với shared overhead, không đủ để xếp hạng giá trị vòng đời hay hiệu quả nhân quả của chiến dịch giữ chân.”

Không viết:

> “Doanh nghiệp có D90 retention cao nhất nên chi thêm ngân sách cho họ chắc chắn đem lại ROI tốt nhất.”

## 17. Checklist QA trước khi dùng số liệu

| Kiểm tra | Lỗi có thể gặp | Hành động |
| --- | --- | --- |
| **Account uniqueness** | Một account nhiều dòng theo snapshot | Snapshot `account_id` và join `one_to_one` |
| **Booking uniqueness** | Một booking có nhiều event/retry | Ledger chuẩn theo `booking_id` |
| **Nhóm tại t0** | Segment xác định bằng outcome hậu kỳ | Freeze `account_type_at_signup` |
| **Cohort calendar** | Chi phí tháng khác gắn sai đối tượng | Attribution/cohort mapping |
| **Revenue definition** | GMV bị coi là platform revenue | Accounting source of truth |
| **Refund/chargeback** | Doanh thu/chi phí lịch sử đổi | Versioned snapshot |
| **Cost taxonomy** | Voucher/CSKH bị trừ hai lần | Reconciliation mỗi cost pool |
| **Cost completeness** | Missing cost điền 0 | Missingness flag, audit ledger |
| **Unit conversion** | Đồng vs triệu đồng | Unit metadata/test |
| **Join fan-out** | Cost dòng segment bị nhân bởi booking | Aggregate trước join |
| **Service drivers** | Per-booking allocation che account support | Support time/usage ledger |
| **Shared overhead** | Driver không có căn cứ | Sensitivity + avoidability |
| **Retention maturity** | D90 chưa tới bị gán 0 | Maturity mask/watermark |
| **Identity/permissions** | Account có nhiều user, consent khác | Actor unit và quyền dữ liệu |
| **Outliers/mix** | Một account cực lớn kéo mean | Phân phối và sample size |
| **Comparability** | Các nhóm khác seasonality/cohort | Same maturity, standardized view |
| **Causality** | Chi retention cao gán là nguyên nhân tốt | Holdout/A/B/quasi-experiment |
| **Cash vs accrual** | Payback ảo | Time-series contribution và cashflow |

### 17.1. Assertions tối thiểu cho kết quả Python

~~~python
# Chạy sau các mục 6–10.
assert accounts["account_id"].is_unique
assert valid_bookings["booking_id"].is_unique

assert int(group["n_accounts"].sum()) == 270
assert int(group["n_bookings"].sum()) == 2700
assert int(group["n_retained"].sum()) == 183

assert np.isclose(group["revenue_m"].sum(), 2430)
assert np.isclose(group["direct_m"].sum(), 930)
assert np.isclose(group["support_m"].sum(), 162)
assert np.isclose(group["ops_m"].sum(), 330)
assert np.isclose(group["serve_m"].sum(), 492)
assert np.isclose(group["retention_spend_m"].sum(), 180)
assert np.isclose(group["acquisition_spend_m"].sum(), 630)
assert np.isclose(group["cm90_after_cac_m"].sum(), 198)

assert np.isclose(
    account_facts["retained_d90"].mean(),183/270
)
print("COHORT_COST_RECONCILIATION=PASS")
~~~

**Không chạy các asserts trên dữ liệu production mà chưa cập nhật source contract.** Kiểm tra này chỉ xác nhận các tổng đúng với **bộ dữ liệu giả lập đã khai báo**, không bảo đảm các khoản kế toán thật được phân bổ chính xác.

## 18. Quy trình chuyển phát hiện thành quyết định

1. **Xác định quyết định:** ngân sách acquisition, tối ưu support, hay retention campaign? Mỗi quyết định cần metric và experiment khác nhau.
2. **Freeze cohort & segment tại t0:** không đổi population để làm đẹp số.
3. **Khóa nguồn kế toán:** net platform revenue, booking direct costs, service, retention và acquisition, mỗi chi phí một lần.
4. **Tổng hợp grain đúng:** booking→account→segment, rồi nối ledger cost đã aggregate.
5. **Báo số tuyệt đối + đơn vị:** account, booking, CAC/account, CTS/booking, CTS/account, CM90/account.
6. **Stress test:** overhead driver, refund lag, support capacity, account mix, thời gian đủ mature.
7. **Đặt giả thuyết:** ví dụ “Cá nhân có biên CM90 mỏng; kiểm tra phương án giảm xử lý lặp mà không làm hỏng trải nghiệm”.
8. **Chọn cách kiểm chứng:** test tối ưu support với guardrails lỗi/SLA; retention holdout với primary incremental contribution; acquisition mix với lifetime model và thiết kế phù hợp.
9. **Review privacy/fairness:** không dùng dữ liệu nhạy cảm hoặc proxy không được phép để phân biệt đối xử.
10. **Ghi quyết định có điều kiện:** owner, deadline kiểm tra, nguồn dữ liệu, metric, maturity, ngưỡng dừng và nguồn tài chính đối soát.

Một phân khúc có biên 90 ngày thấp **có thể** đáng đầu tư nếu mang lại giá trị bổ trợ cho hệ sinh thái, hiệu ứng mạng hoặc đóng góp dài hạn. Nhưng lợi ích ấy phải được **ước lượng và kiểm chứng**, không tự thêm vào bảng contribution.

## 19. Sai lầm thường gặp và cách sửa

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| GMV được gọi là net revenue | Contribution phình | Đúng accounting definition |
| Tính CAC từ click/lead | Mẫu số sai | Distinct acquired account |
| Dùng account ở CAC nhưng user ở retention | Sai unit | Cùng actor unit |
| Join cost pool segment vào booking trước SUM | Cost bị nhân lần | Aggregate theo grain trước |
| Dùng COUNT DISTINCT booking mà SUM amount raw | Tiền vẫn double count | Booking-level fact đúng |
| Trừ voucher trong doanh thu và cost | Double count | Một policy recognition |
| Cost-to-serve/account cao gọi kém hiệu quả | Không xét booking volume | Xem CTS/booking và CM |
| Coi shared allocation là tiền tránh được | Dự báo tiết kiệm sai | Marginal/avoidable cost |
| Retention spend/retained gọi incremental | Thiếu counterfactual | Holdout/experiment |
| D90 chưa mature điền 0 | Churn ảo | Watermark và NA |
| Lấy CM90 = net profit | Bỏ overhead, tax | Nêu cost boundary |
| CM90 dương ⇒ payback ngày xác định | Không có cashflow timing | Cumulative contribution |
| Phân nhóm bằng revenue sau t0 | Outcome leakage | Segment tại t0 |
| Bỏ khách churn khỏi cost cohort | Survivorship bias | Giữ full eligible cohort |
| Đánh giá CLV từ một quý | Ngoại suy không có căn cứ | Longitudinal model |
| So chi phí không cùng tiền tệ | Sai tỷ lệ | Unit and FX contract |
| Dùng 95% CI trên event rows như account độc lập | SE nhỏ giả | Cluster/randomization unit |
| Không đối soát refund sau kỳ | Số lịch sử thay đổi | Snapshot + adjustments |
| Chọn chiến dịch từ observed retained cao nhất | Selection/confounding | Incrementality + guardrails |
| Phân quyền sai trên dữ liệu nhóm nhỏ | Rủi ro riêng tư | Access control + suppression |

## 20. Bài tập thực hành

**Bài 1–16 và 19–23** dùng bộ dữ liệu giả lập 270 account mục 5–11, trừ khi ghi rõ **tình huống riêng**. **Bài 17–18** dùng A/B độc lập mục 12. Không cộng số liệu giữa những trường hợp độc lập.

### Bài 1 — Grain và thời gian

Nêu đơn vị, cửa sổ của CAC, CTS, revenue và D90 retention. Vì sao không thể gọi bảng này là P&L của tháng 9?

### Bài 2 — Booking theo nhóm

Có 120 tài khoản Cá nhân tạo 5 booking/account, 90 Đội nhỏ tạo 10 booking/account và 60 Doanh nghiệp tạo 20 booking/account. Tính tổng booking.

### Bài 3 — Doanh thu

Revenue/booking của ba nhóm là 0,80; 0,90; 0,95 triệu VND. Tính doanh thu thuần từng nhóm và tổng; phân biệt với GMV.

### Bài 4 — Direct booking cost

Chi phí trực tiếp/booking là 0,25; 1/3; 0,40 triệu VND. Tính direct cost từng nhóm và tổng.

### Bài 5 — Support và operations

Tính service cost từ support 48/54/60 và ops 120/90/120. Vì sao không trừ tổng support + ops **thêm lần nữa** sau service?

### Bài 6 — CAC

Acquisition spend lần lượt 120, 180, 330 triệu VND. Tính CAC/account. Một account có hai marketing touches thì đếm mấy account mới?

### Bài 7 — CTS/booking và CTS/account

Tính cả hai tỷ lệ của doanh nghiệp. Vì sao hai tỷ lệ xếp hạng khác nhau?

### Bài 8 — Retention D90 gộp

Tính retained D90 từng nhóm và pooled retention 270 account. Có được dùng trung bình không trọng số 60%, 70%, 80% để gọi overall user/account retention không?

### Bài 9 — Chi phí trên observed retained

Tính retention spend/observed retained của Cá nhân, Đội nhỏ, Doanh nghiệp. Nêu một lý do tỷ lệ đó không đo tác động campaign.

### Bài 10 — CM1 và CM2

Tính CM1=net revenue−direct và CM2=CM1−service từng nhóm, đối soát tổng.

### Bài 11 — CM3 và CM90 sau CAC

Tính CM3=CM2−retention spend, CM90=CM3−acquisition. Vì sao CM90 không phải net income?

### Bài 12 — CM90/account và lifetime

Nhóm nào có CM90/account cao nhất? Có thể kết luận nhóm đó cũng có lifetime value cao nhất không?

### Bài 13 — Shared overhead

Phân bổ pool 54 triệu VND theo account rồi theo booking. Tính CM sau phân bổ của Cá nhân trong mỗi phương án.

### Bài 14 — CAC vs cost per transacting account (tình huống riêng)

Một cohort có 270 account mới, 220 account tạo booking, acquisition cost 630 triệu. Tính CAC/new account và cost/new transacting account.

### Bài 15 — Fan-out

Nếu acquisition cost 120 triệu của Cá nhân bị join tới 600 booking và SUM, tổng sai thành bao nhiêu? Nêu cách khắc phục.

### Bài 16 — Q90 và payback

Tính \(CM3/A\) của Doanh nghiệp. Có thể suy ra payback chính xác ở ngày thứ 30, 60 hay 90 không?

### Bài 17 — Retention A/B (dữ liệu riêng)

Treatment 68/100, control 60/100, incremental spend 9 triệu. Tính uplift, số retained tăng thêm ước lượng và cost/incremental retained.

### Bài 18 — Incremental CM (dữ liệu riêng)

Treatment CM trước retention 0,42 triệu/account, control 0,35, cùng 100 account/arm; cost tăng thêm 9 triệu. Tính incremental CM sau chi retention. Nêu giới hạn suy luận.

### Bài 19 — Account và user

Một account doanh nghiệp có 8 user. CAC được gán theo account, D90 retention được đếm theo user. Vì sao không chia tiền CAC/account cho số user retained rồi gọi cost/retained account?

### Bài 20 — Chưa trưởng thành

Một account đăng ký 01/09/2026, snapshot 01/10/2026. Có được gán D90=0 vì chưa thấy return không? Điều kiện dữ liệu nào cần kiểm tra?

### Bài 21 — Cost allocation và avoidable cost

Nếu lương đội hỗ trợ là chi phí cố định và công ty giảm 10% booking nhưng không giảm nhân sự, chi phí được phân bổ giảm có phải tiền mặt tiết kiệm không?

### Bài 22 — Python/R end-to-end

Chạy mã Python mục 6–10 và R mục 15. Đối soát 270 account, 2.700 booking, 183 D90 returns; revenue/direct/serve/retention/acquisition là 2.430/930/492/180/630 triệu; CM1/CM2/CM3/CM90 là 1.500/1.008/828/198.

### Bài 23 — Phân bổ ngân sách

Một PM đề nghị tăng retention budget Doanh nghiệp vì 80% D90 retention cao nhất. Nêu ít nhất bốn điều kiện kiểm tra trước khi quyết định.

### Bài 24 — Báo cáo lãnh đạo

Viết 6–8 câu về CAC, CTS, CM90 ba nhóm; ghi rõ cửa sổ và đơn vị, hạn chế của overhead allocation, chênh lệch retention mô tả và một kế hoạch kiểm chứng hành động.

### Gợi ý tự đối chiếu

1. **Bài 1:** Acquisition tháng 6 gắn cohort đăng ký **01/07**; booking/revenue/direct/service/retention spend D0–D89 **01/07–28/09**; D90 ngày **29/09**; snapshot **01/10**. CAC/account, CTS/booking hoặc /account, D90/account. Cohort analysis khác P&L tháng.
2. **Bài 2:** Booking **600, 900, 1.200**, tổng **2.700**.
3. **Bài 3:** Revenue **480, 810, 1.140**, tổng **2.430 triệu VND**; phí nền tảng thuần không phải GMV.
4. **Bài 4:** Direct **150, 300, 480**, tổng **930 triệu VND**.
5. **Bài 5:** Service **168, 144, 180**, tổng **492**. Service đã bằng support+ops, trừ một lần.
6. **Bài 6:** CAC **1,00; 2,00; 5,50 triệu/account**. Một account mới đếm một lần, nhiều touches xử lý ở cost attribution.
7. **Bài 7:** Doanh nghiệp CTS/booking **180/1.200=0,15 triệu**; CTS/account **180/60=3,00 triệu**. Account tạo 20 booking, không thể so tỷ lệ khác denominator như cùng một chỉ số.
8. **Bài 8:** D90 **60%, 70%, 80%**, pooled **183/270≈67,78%**. Trung bình không trọng số bằng 70%, không đúng pooled account retention.
9. **Bài 9:** **0,500; 0,857; 1,875 triệu/observed retained**; thiếu counterfactual về những người sẽ tự quay lại.
10. **Bài 10:** CM1 **330/510/660**, tổng **1.500**. CM2 **162/366/480**, tổng **1.008**.
11. **Bài 11:** CM3 **126/312/390**, tổng **828**. CM90 sau CAC **6/132/60**, tổng **198 triệu**; thiếu shared overhead, R&D, tax, financing.
12. **Bài 12:** CM90/account **0,050/1,467/1,000 triệu**; **Đội nhỏ** cao nhất trên 90 ngày, chưa biết lifetime.
13. **Bài 13:** Theo account phân bổ **24/18/12**, CM Cá nhân **−18**. Theo booking phân bổ **12/18/24**, CM Cá nhân **−6**. Tổng CM sau shared = **144** ở hai phương án.
14. **Bài 14:** **630/270≈2,333 triệu/new account** và **630/220≈2,864 triệu/new transacting account**; khác KPI.
15. **Bài 15:** Nhân sai thành **120×600=72.000 triệu VND**. Tổng hợp booking account/segment, cost pool một dòng/segment rồi join.
16. **Bài 16:** Doanh nghiệp \(390/330≈1,18\), chỉ là **Q90**, không phải LTV/CAC. Thiếu time-series contribution/cash để xác định ngày payback.
17. **Bài 17:** Uplift **8 điểm phần trăm**, retained tăng thêm **8 account kỳ vọng/100 treatment**, ICPR **9/8=1,125 triệu/account tăng thêm** với giả định thử nghiệm hợp lệ.
18. **Bài 18:** Incremental CM trước retention **(0,42−0,35)×100=7 triệu**; sau spend **7−9=−2 triệu**. Chênh lệch retention còn bất định, cần guardrail và đủ follow-up.
19. **Bài 19:** Không, account và user khác đơn vị. Dùng outcome/account hoặc thiết kế hẳn metric per-user với cost attribution nhất quán.
20. **Bài 20:** Chưa mature; D90 của 01/09 rơi vào khoảng **30/11/2026**. Tại snapshot 01/10 phải ghi **NA/pending**, chờ hết ngày target và watermark.
21. **Bài 21:** Không. Allocation giảm không tự tạo cash saving; cần marginal/avoidable cost và xem đội hỗ trợ có đổi capacity không.
22. **Bài 22:** **270/2.700/183**; tiền m VND **2.430/930/492/180/630**; CM **1.500/1.008/828/198**. Đối chiếu theo segment, không dựa row order.
23. **Bài 23:** Kiểm tra incrementality bằng holdout, retention maturity/source, CM sau retention và CAC, cost allocation, nhu cầu nhóm, guardrails và privacy; không suy causality từ 80% retention quan sát.
24. **Bài 24:** Ví dụ: “Trong cohort giả lập 270 tài khoản mới, CAC của Cá nhân/Đội nhỏ/Doanh nghiệp là **1,00/2,00/5,50 triệu VND/account**. Doanh nghiệp có CAC cao nhất nhưng CTS/booking thấp nhất ở **0,15 triệu**, so với Cá nhân **0,28 triệu**. Sau direct, serve, retention và acquisition costs, CM90/account lần lượt là **0,050/1,467/1,000 triệu**, trong đó Đội nhỏ cao nhất ở cửa sổ 90 ngày. Kết quả chưa tính mọi shared overhead; khi phân bổ thêm 54 triệu bằng hai driver, CM theo phân khúc thay đổi. D90 retention 60/70/80% chỉ là tương quan mô tả, chưa chứng minh chương trình giữ chân nào hiệu quả. Nhóm nên đối soát sổ chi phí, kiểm tra kết quả dài hạn và thiết kế một thử nghiệm retention có đối chứng, guardrails và maturity rõ ràng trước khi đổi ngân sách. Một quyết định chính thức phải phản ánh chi phí tránh được và cơ hội tạo giá trị thật.”

## 21. Kết luận

**Phân tích chi phí thu hút, phục vụ và giữ chân theo nhóm phải nhất quán về account, booking, cohort, cửa sổ thời gian và cost taxonomy.** CAC đo chi phí trên mỗi account mới; cost-to-serve cần cả trên account lẫn booking; retention spend/observed retained là mô tả nếu chưa có counterfactual. Không lấy một cost pool nhân theo nhiều booking, không trừ voucher hay support hai lần, không coi allocated overhead là khoản có thể cắt ngay.

Trong dữ liệu giả lập DATA_ANALYTICS, **270 account mới** tạo **2.700 booking** và **183 account có value_action D90**. Doanh thu thuần **2.430 triệu VND**, direct costs **930**, service **492**, retention spend **180** và acquisition spend **630** để lại **198 triệu VND contribution 90 ngày trong phạm vi cost pools đã định nghĩa**. Doanh nghiệp có CAC cao nhưng CTS/booking thấp; Đội nhỏ có CM90/account cao nhất trong cửa sổ này. Kết luận còn chịu ảnh hưởng của **shared-cost allocation, khả năng quan sát D90, thay đổi cohort mix và giá trị sau ngày 90**.

Một báo cáo tốt không chỉ hỏi **“nhóm nào chi phí thấp?”** mà còn hỏi **“thấp trên đơn vị nào, chi phí nào thực sự tránh được, giá trị nào đã ghi nhận, dữ liệu nào còn thiếu và tác động nào vẫn chỉ là giả thuyết?”**. Chính những câu hỏi đó hỗ trợ **khuyến nghị kinh doanh có căn cứ**.
