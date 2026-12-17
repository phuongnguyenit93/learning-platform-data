# Phân biệt tăng trưởng người dùng mới, quay lại và được kích hoạt lại

## Mục tiêu học tập

Một báo cáo ghi: **“Người dùng hoạt động tháng 10 tăng 22% so với tháng 9.”** Nhóm marketing nói nhờ thu hút người mới, nhóm chăm sóc nói nhờ gọi lại khách cũ, còn đội sản phẩm cho rằng retention được cải thiện. Cả ba cách giải thích đều **có thể đúng một phần**, nhưng chỉ nhìn tổng MAU không xác định được **ai đóng góp vào mức tăng**, ai đã ngừng hoạt động, và đâu là bằng chứng về nguyên nhân.

Bài học này xây dựng cách chia người dùng hoạt động thành ba nhóm **không chồng lấn**: **mới hoạt động lần đầu**, **tiếp tục hoạt động từ kỳ trước**, và **hoạt động trở lại sau thời gian vắng mặt**. Từ đó ta đối soát tăng trưởng ròng với số người **rời tập hoạt động**.

Sau bài, bạn có thể:

1. Phân biệt **đăng ký mới** (*new signups*), **hoạt động lần đầu** (*new active*), **đạt mốc kích hoạt sản phẩm** (*first activation*) và **kích hoạt lại** (*reactivation/resurrection*).
2. Định nghĩa **active user** theo một sự kiện có ý nghĩa, đơn vị `user_id`, khung thời gian và múi giờ nhất quán.
3. Xác định **new**, **retained/continuing**, **reactivated** và **churned/inactive this period** theo lịch sử hoạt động.
4. Hiểu từ **“returning users”** có thể chỉ người dùng đã từng hoạt động nói chung hoặc chỉ người tiếp tục từ kỳ ngay trước; phải ghi rõ cách dùng.
5. Kiểm tra đẳng thức **`MAU_t=retained_t+new_t+reactivated_t`** và **`\Delta MAU=new+reactivated-churned`**.
6. Tính **retention kỳ trước**, tỷ lệ người mới/tái kích hoạt trong MAU, và **reactivation rate có mẫu số dormant** mà không nhầm lẫn.
7. Dựng bảng trạng thái theo kỳ bằng **SQL, Python hoặc R**, xử lý identity stitching, thiếu lịch sử, late events, hoạt động lặp lại và thay đổi event tracking.
8. Đọc dashboard acquisition–retention–reactivation đúng giới hạn, tránh quy kết nhân quả cho marketing hay tính năng chỉ từ biểu đồ mô tả.

Bài thuộc chương **Kích hoạt và tương tác** của dịch vụ **DATA_ANALYTICS**: chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, rồi đưa ra khuyến nghị có căn cứ. **Tất cả người dùng, tháng hoạt động và số liệu trong bài là dữ liệu giả định phục vụ học tập**, không phải dữ liệu nội bộ hay bằng chứng về hiệu quả sản phẩm thực.

## 1. Chốt “người dùng hoạt động” trước khi nói đến tăng trưởng

### 1.1. Một người dùng có thể tương tác theo nhiều mức

Ví dụ một nền tảng thuê bất động sản ghi nhận:

| Sự kiện | Có mặc định tính là active trong bài? | Lý do |
|---|---|---|
| `account_created` | **Không** | Tạo tài khoản không chứng minh đã dùng giá trị cốt lõi. |
| `push_received` | **Không** | Server gửi thông báo không đồng nghĩa người dùng có hành động. |
| `app_opened` | **Không** | Mở ứng dụng có thể do thao tác tình cờ và chưa thấy sản phẩm. |
| `listing_viewed` | **Có** | Người dùng chủ động xem thông tin một nơi thuê. |
| `landlord_contacted` | **Có** | Người dùng liên hệ về một listing. |
| `booking_requested` | **Có** | Người dùng gửi yêu cầu thuê. |
| `payment_succeeded` | **Không thêm vào định nghĩa toy** | Có thể là metric kết quả riêng; chỉ thêm nếu data contract active quy định. |

**Quy ước cố định của bài:**

> Một người dùng được xem là **active trong tháng `t`** nếu có **ít nhất một** sự kiện hợp lệ thuộc tập `{listing_viewed, landlord_contacted, booking_requested}`, trong tháng lịch theo múi giờ **Asia/Ho_Chi_Minh**, từ production và không phải traffic test/bot. Mỗi người được đếm **tối đa một lần mỗi tháng**, dù có 1 hay 1.000 sự kiện.

Đó là **định nghĩa minh họa**. Sản phẩm khác có thể yêu cầu liên hệ chủ nhà, đặt thuê hoặc một ngưỡng phiên để tính engagement có ý nghĩa. Không có một danh sách sự kiện active “đúng cho mọi doanh nghiệp”.

### 1.2. Đơn vị: người dùng, không phải phiên hay lượt sự kiện

Gọi `A_t` là tập **`user_id` duy nhất** có hoạt động đủ điều kiện trong tháng `t`:

\[
A_t=\bigl\{i:\exists\ \text{qualified event của }i
\text{ trong tháng }t\bigr\}.
\]

Khi đó:

\[
\operatorname{MAU}_t=|A_t|.
\]

Nếu U01 xem 12 listing và liên hệ chủ nhà một lần trong tháng 10, U01 đóng góp:

- **13** sự kiện đủ điều kiện, nếu cả 13 sự kiện đúng như mô tả.
- **1 MAU**, không phải 13 MAU.
- Có thể là **người tiếp tục hoạt động**, **người mới hoạt động** hoặc **người tái kích hoạt**, tùy lịch sử các tháng trước.

Không suy trạng thái new/reactivated chỉ từ **tần suất event trong tháng hiện tại**.

### 1.3. Lịch tháng và cửa sổ rolling khác nhau

Trong bài dùng những tháng lịch **không chồng lấn**: tháng 8, 9, 10 năm 2026 theo **Asia/Ho_Chi_Minh**.

Với giờ địa phương `t`:

\[
M_{2026\text{-}10}=
[\text{01/10/2026 00:00},
\text{01/11/2026 00:00}).
\]

Sự kiện lúc **00:00 ngày 01/11** thuộc tháng **11**, không thuộc tháng 10. Nên chuyển `event_at` UTC sang múi giờ nghiệp vụ **trước** khi gán tháng.

**Rolling 30-day active users** là một metric khác MAU theo **tháng lịch**. Nếu so cửa sổ 30 ngày **chồng lấn mạnh**, phần giao lớn một cách cơ học, có thể làm “retained” trông cao dù hành vi thực không thay đổi. Muốn dùng rolling periods, phải thiết kế rõ cách tính chuyển trạng thái và chồng lấn.

### 1.4. “Kích hoạt” khác “được kích hoạt lại”

Trong phân tích tăng trưởng, chữ *activation* thường chỉ lần đầu người dùng đạt **mốc nhận giá trị sản phẩm**; ví dụ:

\[
\operatorname{FirstActivation7d}
=\mathbf 1\{\text{người đăng ký gửi liên hệ thuê hợp lệ
trong 7 ngày đầu}\}.
\]

Trong khi đó, **reactivation** là một **người đã có hoạt động từ trước**, vắng mặt đủ lâu theo quy tắc, rồi **quay lại hoạt động**.

Một người có thể:

- Đăng ký tháng 9.
- Xem listing lần đầu trong tháng 10 (**new active tháng 10**).
- Chưa từng liên hệ chủ nhà (**chưa đạt first activation** theo ví dụ).
- Vì chưa từng active trước tháng 10, **không thể được gọi là reactivated** trong tháng 10.

**Đừng dùng `new signups`, `new active`, `activated users` và `reactivated users` như bốn tên thay thế được cho nhau.**

## 2. Hệ phân loại trạng thái theo tháng

### 2.1. Định nghĩa dựa trên lịch sử

Đặt:

\[
H_{<t}=\bigcup_{s<t}A_s
\]

là tập người đã từng hoạt động **trước tháng `t`**, theo toàn bộ lịch sử đáng tin của hệ thống.

Với người **đang active ở tháng `t`**, định nghĩa:

| Nhóm loại trừ nhau | Biểu thức tập hợp | Ý nghĩa |
|---|---|---|
| **New active `N_t`** | `A_t\setminus H_{<t}` | Lần đầu có hoạt động đủ điều kiện ở tháng hiện tại. |
| **Retained/continuing `R_t`** | `A_t\cap A_{t-1}` | Active **liên tiếp** cả tháng trước và tháng hiện tại. |
| **Reactivated `Z_t`** | `(A_t\cap H_{<t})\setminus A_{t-1}` | Đã từng active, **không active tháng trước**, nay active lại. |

Ở đây “reactivated” yêu cầu **ít nhất một tháng lịch liền trước vắng mặt**, không yêu cầu phải vắng hai hay ba tháng. Đây là **lựa chọn định nghĩa** của bài, không phải chuẩn chung cho mọi công ty.

Người active tháng trước nhưng **không active tháng này**:

\[
C_t=A_{t-1}\setminus A_t
\]

được gọi là **churned from active base** hoặc **inactive this period**. Đây là **dòng rời tập MAU của kỳ trước**, không nhất thiết là người đóng tài khoản hay “mất khách vĩnh viễn”.

### 2.2. Tại sao ba nhóm active không chồng lấn?

- **New active** chưa hề có hoạt động trước `t`.
- **Retained** đã active trong tháng `t-1`, nên chắc chắn có lịch sử trước `t`.
- **Reactivated** đã có lịch sử trước `t` nhưng **không active tháng `t-1`**.

Do đó:

\[
\boxed{
A_t=N_t\ \dot\cup\ R_t\ \dot\cup\ Z_t
}
\]

với ký hiệu `\dot\cup` chỉ hợp **không giao nhau**.

\[
\boxed{
\operatorname{MAU}_t=|N_t|+|R_t|+|Z_t|
}
\]

Ngược lại, mọi người active kỳ trước hoặc **giữ hoạt động sang kỳ hiện tại**, hoặc **không active kỳ hiện tại**:

\[
A_{t-1}=R_t\ \dot\cup\ C_t.
\]

Suy ra **công thức cầu tăng trưởng (growth bridge)**:

\[
\begin{aligned}
\operatorname{MAU}_t-\operatorname{MAU}_{t-1}
&=(|R_t|+|N_t|+|Z_t|)
-(|R_t|+|C_t|)\\
&=\boxed{|N_t|+|Z_t|-|C_t|}.
\end{aligned}
\]

**Tăng trưởng ròng không bằng số người mới**. Số người tái kích hoạt đóng góp dương, còn số người rời tập active kỳ trước đóng góp âm.

### 2.3. Từ “returning users” có hai cách dùng rất dễ nhầm

Trong một số dashboard:

1. **Returning (broad)** = đang active và **đã từng active trước tháng này**:

\[
\operatorname{ReturningBroad}_t=R_t\cup Z_t.
\]

2. **Returning from immediately previous month** = **retained/continuing**:

\[
\operatorname{ReturningConsecutive}_t=R_t.
\]

Nếu dashboard chỉ có **“new vs returning”**, nhóm returning (broad) sẽ **bao gồm cả reactivated**. Khi tách thêm một cột “reactivated”, phải **trừ họ khỏi returning broad** hoặc đổi nhãn nhóm còn lại thành **retained**, nếu không **double count**.

Một nghĩa khác, “người có từ hai phiên trong **cùng một tháng**”, lại là metric **repeat sessions/visits**, **không** đồng nghĩa retained theo tháng. Trong báo cáo luôn ghi định nghĩa cạnh tên metric.

### 2.4. “Resurrected”, “reactivated”, “win-back” và “retained”

Một số tài liệu gọi nhóm `Z_t` là **resurrected users**, một số dùng **reactivated users**. **Win-back** đôi khi dùng cho người quay lại sau chiến dịch CRM; nhưng việc user tái xuất hiện **không tự chứng minh chiến dịch khiến họ quay lại**.

Nếu doanh nghiệp yêu cầu reactivated sau **≥2 tháng hoàn toàn vắng mặt**, cần:

- Viết lại điều kiện rõ ràng.
- Có nhóm “**short-gap return**” cho người chỉ bỏ qua một tháng, hoặc một thiết kế phân loại khác để vẫn **đầy đủ và không chồng lấn**.
- Không áp công thức `MAU=new+retained+reactivated` với định nghĩa mới mà bỏ quên nhóm short-gap.

**Trong toàn bộ ví dụ và mã của bài, quy tắc vẫn là vắng ít nhất tháng liền trước.**

## 3. Bộ dữ liệu thực hành: 18 tài khoản qua tháng 8–10/2026

### 3.1. Các mốc và giả định

Giả sử 18 tài khoản `U01`–`U18` đều thuộc cùng một thị trường, không phải bot, đã được gắn `canonical_user_id` duy nhất. Có lịch sử sự kiện đủ điều kiện **từ ít nhất tháng 5/2026**, không thiếu các hoạt động trước tháng 8 được ghi ở cột lịch sử. Mọi sự kiện đã đủ thời gian ingest và quy tắc active không thay đổi giữa các tháng.

**Chú ý:** `first_active_month` là tháng **đầu tiên có sự kiện đủ điều kiện**, **không phải tháng đăng ký**. Dấu `—` nghĩa là **chưa từng active** trong lịch sử dữ liệu toy.

| User | Tháng đăng ký | Tháng active lần đầu | Aug 2026 | Sep 2026 | Oct 2026 |
|---|---|---|---:|---:|---:|
| U01 | 2026-06 | 2026-07 | **1** | **1** | **1** |
| U02 | 2026-08 | 2026-08 | **1** | **1** | 0 |
| U03 | 2026-07 | 2026-08 | **1** | 0 | **1** |
| U04 | 2026-08 | 2026-08 | **1** | 0 | 0 |
| U05 | 2026-08 | 2026-09 | 0 | **1** | **1** |
| U06 | 2026-09 | 2026-09 | 0 | **1** | 0 |
| U07 | 2026-09 | 2026-10 | 0 | 0 | **1** |
| U08 | 2026-10 | 2026-10 | 0 | 0 | **1** |
| U09 | 2026-06 | 2026-07 | **1** | **1** | **1** |
| U10 | 2026-07 | 2026-08 | **1** | 0 | **1** |
| U11 | 2026-08 | 2026-08 | **1** | **1** | **1** |
| U12 | 2026-06 | 2026-07 | 0 | **1** | **1** |
| U13 | 2026-09 | 2026-09 | 0 | **1** | 0 |
| U14 | 2026-10 | 2026-10 | 0 | 0 | **1** |
| U15 | 2026-08 | 2026-08 | **1** | 0 | 0 |
| U16 | 2026-07 | 2026-08 | **1** | **1** | 0 |
| U17 | 2026-05 | 2026-06 | 0 | 0 | **1** |
| U18 | 2026-09 | — | 0 | 0 | 0 |
| **Tổng active** | — | — | **9** | **9** | **11** |

Ý nghĩa:

- `1` = người có **≥1 qualified event** trong tháng; `0` = **không có qualified event**, không phải đóng tài khoản.
- U12 đã hoạt động **tháng 7**, **vắng tháng 8**, **quay lại tháng 9**, và **tiếp tục tháng 10**.
- U17 đã hoạt động **tháng 6**, vắng cả tháng 7, 8 và 9, rồi **quay lại tháng 10**.
- U07 **đăng ký tháng 9 nhưng active lần đầu tháng 10** → thuộc **new active tháng 10**, **không thuộc new signup tháng 10**.
- U18 **đăng ký tháng 9 nhưng chưa active** → không nằm trong MAU 8, 9 hoặc 10.

**Không có dữ liệu số lượt liên hệ/booking của 18 tài khoản** trong bảng trạng thái này, nên chưa thể tính activation milestone “liên hệ chủ nhà trong 7 ngày” hay conversion rate. Bảng chỉ đủ để phân loại **active months**.

### 3.2. Tập active theo từng tháng

\[
\begin{aligned}
A_{\mathrm{Aug}}=\{&
U01,U02,U03,U04,U09,U10,U11,U15,U16\},\\
|A_{\mathrm{Aug}}|&=\boxed{9}.
\end{aligned}
\]

\[
\begin{aligned}
A_{\mathrm{Sep}}=\{&
U01,U02,U05,U06,U09,U11,U12,U13,U16\},\\
|A_{\mathrm{Sep}}|&=\boxed{9}.
\end{aligned}
\]

\[
\begin{aligned}
A_{\mathrm{Oct}}=\{&
U01,U03,U05,U07,U08,U09,U10,U11,U12,U14,U17\},\\
|A_{\mathrm{Oct}}|&=\boxed{11}.
\end{aligned}
\]

Tổng MAU **tháng 8 = 9**, **tháng 9 = 9**, **tháng 10 = 11**. Số người đăng ký trong tháng không được cộng trực tiếp vào MAU nếu họ chưa có qualified activity.

## 4. Giải thích tăng trưởng từ tháng 9 sang tháng 10

### 4.1. Nhóm tiếp tục từ tháng 9 (retained)

Người active **cả tháng 9 và tháng 10**:

\[
R_{\mathrm{Oct}}
=A_{\mathrm{Oct}}\cap A_{\mathrm{Sep}}
=\boxed{\{U01,U05,U09,U11,U12\}}.
\]

\[
|R_{\mathrm{Oct}}|=\boxed{5}.
\]

Họ là người **quay lại liên tiếp**, kể cả U05 active lần đầu tháng 9 và U12 từng vắng tháng 8. **Một khi đã active ở tháng 9, việc active tiếp tháng 10 được phân vào retained**, không gắn nhãn reactivated ở cả tháng 9 lẫn tháng 10.

### 4.2. Nhóm mới active lần đầu

Những người có qualified activity đầu tiên của đời tài khoản vào tháng 10:

\[
N_{\mathrm{Oct}}
=\boxed{\{U07,U08,U14\}},
\quad |N_{\mathrm{Oct}}|=\boxed{3}.
\]

U07 đăng ký từ **tháng 9**, nhưng vẫn là **new active tháng 10** vì lần đầu thực sự xem listing có ý nghĩa diễn ra tháng 10 trong quy tắc bài.

Vì thế:

\[
\text{new active tháng 10}=3
\ne \text{new signups tháng 10}=2
\]

**trong đúng bộ 18 tài khoản toy** (U08, U14 là hai tài khoản đăng ký tháng 10).

### 4.3. Nhóm kích hoạt lại (reactivated)

Người active tháng 10, đã active ở **một tháng cũ hơn**, nhưng **không active tháng 9**:

\[
Z_{\mathrm{Oct}}
=\boxed{\{U03,U10,U17\}},
\quad |Z_{\mathrm{Oct}}|=\boxed{3}.
\]

- U03: active tháng 8 → vắng tháng 9 → trở lại tháng 10.
- U10: cùng mẫu hình tháng 8 → tháng 10.
- U17: có lịch sử từ tháng 6 → vắng tháng 7, 8, 9 → trở lại tháng 10.

**Không được gọi U17 là new active chỉ vì bảng báo cáo bắt đầu từ tháng 8**. Nếu thiếu lịch sử tháng 6, việc phân loại sẽ có **left-censoring / history truncation bias**.

### 4.4. Nhóm ngừng active so với tháng trước (churned)

Những người active tháng 9 nhưng **không active tháng 10**:

\[
C_{\mathrm{Oct}}
=A_{\mathrm{Sep}}\setminus A_{\mathrm{Oct}}
=\boxed{\{U02,U06,U13,U16\}}.
\]

\[
|C_{\mathrm{Oct}}|=\boxed{4}.
\]

“Churned” ở đây nghĩa **không có qualified activity trong tháng 10 sau khi đã active tháng 9**, **không** nghĩa là họ đã hủy tài khoản hay không thể quay lại trong tháng 11.

### 4.5. Phương trình kiểm tra: hai cách đều đúng

**Cấu phần MAU tháng 10:**

\[
\operatorname{MAU}_{Oct}
=\underbrace{5}_{retained}
+\underbrace{3}_{new}
+\underbrace{3}_{reactivated}
=\boxed{11}.
\]

**Cầu tăng trưởng từ tháng 9 sang tháng 10:**

\[
\begin{aligned}
\operatorname{MAU}_{Oct}
&=\operatorname{MAU}_{Sep}
-C_{Oct}+N_{Oct}+Z_{Oct}\\
&=9-4+3+3
=\boxed{11}.
\end{aligned}
\]

\[
\Delta\operatorname{MAU}=11-9=\boxed{+2\text{ người}},
\]

\[
\text{MoM growth}
=\frac{11-9}{9}
=\frac29
\approx\boxed{+22{,}22\%}.
\]

**Không nói “đã có thêm 3 người mới nên MAU tăng 3”.** Tăng ròng thực là **+2**, vì có **3 người tái kích hoạt và 4 người rời active base**.

### 4.6. Trực quan hóa bằng một growth bridge

```mermaid
flowchart LR
    A["MAU Sep = 9"] --> B["−4: không active Oct"]
    B --> C["+3: new active Oct"]
    C --> D["+3: reactivated Oct"]
    D --> E["MAU Oct = 11"]
```

Đây là **cầu kế toán tập người dùng**, không phải mô hình giải thích tác động của marketing. Nó cho biết **nguồn đóng góp số học** vào thay đổi MAU, không khẳng định campaign đã gây ra từng sự trở lại.

### 4.7. “Returning” tháng 10 là 5 hay 8?

Nếu định nghĩa **returning broad = đã từng active trước tháng 10 và active trong tháng 10**:

\[
\operatorname{ReturningBroad}_{Oct}
=R_{Oct}\cup Z_{Oct},
\quad 5+3=\boxed{8}.
\]

Nếu định nghĩa **returning from Sep = retained**:

\[
\operatorname{ReturningConsecutive}_{Oct}
=\boxed{5}.
\]

Cả hai con số đều có thể đúng **với tên metric được viết rõ**, nhưng **không được cộng “returning=8” với “reactivated=3”** rồi tính MAU `=3+8+3=14`. Đây là lỗi **double count nhóm reactivated**.

## 5. Các tỷ lệ dễ nhầm: phải giữ đúng mẫu số

### 5.1. Retention và churn của active base kỳ trước

**Tháng 9 → tháng 10**:

\[
\operatorname{MonthlyRetention}_{Oct}
=\frac{|A_{Sep}\cap A_{Oct}|}{|A_{Sep}|}
=\frac59
\approx\boxed{55{,}56\%}.
\]

\[
\operatorname{MonthlyInactivity}_{Oct}
=\frac{|A_{Sep}\setminus A_{Oct}|}{|A_{Sep}|}
=\frac49
\approx\boxed{44{,}44\%}.
\]

Với định nghĩa hai trạng thái active/not-active cho đúng **cùng base tháng 9**:

\[
\operatorname{Retention}+\operatorname{Inactivity}=100\%.
\]

**Không dùng `8/9`** (gộp retained + reactivated trên mẫu số tháng 9) làm retention: U03, U10 và U17 **không active tháng 9**, nên họ không thuộc tập `A_{Sep}` có thể được “giữ lại” từ tháng trước.

### 5.2. Thành phần trong MAU tháng 10

Nếu câu hỏi là “Trong **11 người active tháng 10**, thành phần nào chiếm bao nhiêu?”:

\[
\operatorname{RetainedShare}=\frac5{11}
\approx\boxed{45{,}45\%},
\]

\[
\operatorname{NewActiveShare}=\frac3{11}
\approx\boxed{27{,}27\%},
\]

\[
\operatorname{ReactivatedShare}=\frac3{11}
\approx\boxed{27{,}27\%}.
\]

Tổng ba tỷ lệ bằng **100%** theo đúng cách chia rời nhau.

**Khác biệt về câu hỏi:**

- `5/9=55,56%` hỏi **bao nhiêu người active tháng 9 được giữ tới tháng 10**.
- `5/11=45,45%` hỏi **người được giữ từ tháng 9 chiếm bao nhiêu trong MAU tháng 10**.

Đừng thay một mẫu số bằng mẫu số kia rồi giữ nguyên tên “retention rate”.

### 5.3. Tỷ lệ kích hoạt lại cần mẫu số người đủ điều kiện

Nếu muốn đánh giá xác suất **người đang dormant quay lại tháng 10**, mẫu số nên là tập người:

\[
D_{Sep}
=H_{<Oct}\setminus A_{Sep},
\]

tức **đã từng active trước tháng 10 nhưng không active tháng 9**.

Trong bộ toy, người thuộc dormant pool:

\[
D_{Sep}=\boxed{\{U03,U04,U10,U15,U17\}},
\quad |D_{Sep}|=\boxed{5}.
\]

Trong số đó quay lại tháng 10:

\[
Z_{Oct}=\{U03,U10,U17\},\quad |Z_{Oct}|=3.
\]

Do đó, với quy tắc đủ điều kiện của bài:

\[
\operatorname{ReactivationRate}_{Oct}
=\frac{|Z_{Oct}|}{|D_{Sep}|}
=\frac35
=\boxed{60\%}.
\]

**Đừng nhầm 60% với `3/11=27,27%`:**

- `3/5`: **tỷ lệ quay lại trong số người dormant đủ điều kiện**.
- `3/11`: **tỷ trọng người tái kích hoạt trong MAU tháng 10**.

Đây là **dữ liệu toy chỉ có năm người dormant**; 60% không phải dự báo reactivation rate thật của doanh nghiệp. Trong dữ liệu thật, cần chốt **độ dài dormancy**, eligibility, suppression rules và cửa sổ quan sát.

### 5.4. New signups không phải new active, càng không tự là first activation

Trong toy:

- **Đăng ký mới tháng 9:** U06, U07, U13, U18 → **4 tài khoản**.
- **Đăng ký mới tháng 10:** U08, U14 → **2 tài khoản**.
- **Active lần đầu tháng 10:** U07, U08, U14 → **3 người**.

U07 đăng ký tháng 9 nhưng hoạt động đủ điều kiện đầu tiên trong tháng 10. U18 đăng ký tháng 9 nhưng chưa có hoạt động đủ điều kiện. Nếu activation milestone của sản phẩm yêu cầu **liên hệ chủ nhà trong 7 ngày sau đăng ký**, bảng trạng thái chỉ cho biết có `listing_viewed/landlord_contacted/booking_requested` nào đó, không đủ thông tin xác định người đã **đạt mốc activation** hay chưa.

**Đừng áp một tỷ lệ 3/2 >100% rồi gọi là “activation rate của signup tháng 10”.** Tử số 3 bao gồm U07 **đăng ký từ tháng 9**, không cùng cohort với hai người đăng ký tháng 10.

## 6. Cầu tăng trưởng tháng 8 → tháng 9: phép đối chiếu thứ hai

Để kiểm tra hệ công thức không chỉ khớp tình cờ ở tháng 10, ta tính thêm kỳ liền trước.

### 6.1. Bốn dòng chuyển trạng thái trong tháng 9

**Retained từ tháng 8 sang tháng 9**:

\[
R_{Sep}=\{U01,U02,U09,U11,U16\},\quad |R_{Sep}|=5.
\]

**New active tháng 9**:

\[
N_{Sep}=\{U05,U06,U13\},\quad |N_{Sep}|=3.
\]

**Reactivated tháng 9**:

\[
Z_{Sep}=\{U12\},\quad |Z_{Sep}|=1.
\]

U12 đã active tháng 7 nhưng vắng tháng 8. **Không được xếp U12 vào “new active tháng 9”** chỉ vì không có event trong tháng 8.

**Churned từ tháng 8 sang tháng 9**:

\[
C_{Sep}=\{U03,U04,U10,U15\},\quad |C_{Sep}|=4.
\]

Kiểm tra:

\[
\underbrace{9}_{MAU\ Aug}
-\underbrace{4}_{churn}
+\underbrace{3}_{new}
+\underbrace{1}_{reactivated}
=\underbrace{9}_{MAU\ Sep}.
\]

Tháng 9 có **ba new active và một người reactivated**, nhưng MAU không tăng vì bốn người đã rời active base. Nói “không tăng trưởng” **không đồng nghĩa không có người dùng mới**.

### 6.2. Bảng hai kỳ liên tiếp

| Chỉ tiêu | Tháng 9 so với tháng 8 | Tháng 10 so với tháng 9 |
|---|---:|---:|
| MAU tháng trước | **9** | **9** |
| Retained/continuing | **5** | **5** |
| New active | **3** | **3** |
| Reactivated | **1** | **3** |
| Churned từ tháng trước | **4** | **4** |
| MAU tháng hiện tại | **9** | **11** |
| Thay đổi tuyệt đối | **0** | **+2** |
| Thay đổi tương đối | **0%** | **+22,22%** |

Trong toy, **số new active bằng nhau** giữa tháng 9 và tháng 10 (đều 3), **số churned cũng bằng nhau** (đều 4). Khác biệt trong mức tăng MAU đến từ **reactivated tăng từ 1 lên 3**.

Đây chỉ là **phân rã số học**, không chứng minh một chiến dịch win-back hay thay đổi sản phẩm gây ra mức tăng của reactivated.

## 7. Tách retention, resurrection và cohort retention

### 7.1. Retention từ tháng liền trước khác retention từ cohort gốc

**Adjacent-month retention** là:

\[
P(A_t=1\mid A_{t-1}=1)
\]

theo tập người active tháng trước. Với toy tháng 9 → tháng 10, đó là **5/9 = 55,56%**.

**Cohort retention** thường theo dõi một cohort được hình thành bởi sự kiện gốc như đăng ký hoặc hoạt động đầu tiên:

\[
\operatorname{CohortRetention}(c,k)
=\frac{
\#\{\text{user thuộc cohort }c\text{ active ở kỳ }c+k\}
}{
\#\{\text{user thuộc cohort }c\}
}.
\]

Ví dụ, cohort **new active tháng 9** có U05, U06, U13 (3 người). Trong tháng 10 chỉ **U05** active:

\[
\operatorname{M1Retention}_{new\ active\ Sep}
=\frac13\approx\boxed{33{,}33\%}.
\]

Đây là **retention của cohort đầu hoạt động tháng 9 ở kỳ kế tiếp**, không phải tỷ lệ giữ chân **toàn bộ 9 MAU của tháng 9**.

### 7.2. Classic, unbounded và rolling retention

Những tên metric có thể được dùng khác nhau giữa công cụ:

- **Exact-period retention:** người thuộc cohort gốc có hoạt động **đúng kỳ `k`** (không nhất thiết mọi kỳ ở giữa).
- **Consecutive retention:** yêu cầu hoạt động liên tiếp từng kỳ từ khi bắt đầu; chặt hơn.
- **Unbounded retention:** có hoạt động **ở kỳ `k` hoặc bất kỳ kỳ nào sau `k`** trong cửa sổ dữ liệu; không tương đương exact-period.
- **Rolling active/retention:** hoạt động trong một cửa sổ trượt `N` ngày; cần chốt cách chồng lấn.

U12 active tháng 7, không active tháng 8, rồi active tháng 9 và 10:

- **Không** có consecutive retention qua **tháng 8**.
- Có thể là **exact-period retained ở tháng 9** khi nhìn cohort tháng 7.
- Được phân loại **reactivated tháng 9**, sau đó **retained tháng 10** theo trạng thái monthly bridge.

**Đây không phải mâu thuẫn.** Các phép phân loại trả lời **những câu hỏi khác nhau** và có mẫu số/điều kiện khác nhau.

### 7.3. “Churned” theo hoạt động không phải paid-subscription churn

Một người ngừng xem listing tháng 10 chưa chắc đã:

- Hủy tài khoản.
- Hủy hợp đồng thuê.
- Ngừng trả phí gói đăng ký.
- Không bao giờ quay lại.

**Product-activity churn** ở đây là **không còn thuộc MAU tháng hiện tại dù tháng trước có**. Nếu muốn đo **subscription churn**, cần trạng thái hợp đồng/thuê bao và cửa sổ gia hạn riêng. Không dùng cùng nhãn “churn rate” cho hai định nghĩa mà không nói rõ.

### 7.4. Một người có thể nhiều lần tái kích hoạt

Giả sử U03:

```text
Aug: active → Sep: inactive → Oct: active → Nov: inactive → Dec: active
```

Theo quy tắc một tháng vắng:

- U03 reactivated tháng **10**.
- Nếu đúng chuỗi giả định, U03 cũng reactivated tháng **12**.

Vì vậy số **reactivation events** trong nhiều tháng có thể **lớn hơn số người unique từng reactivated**. Khi báo quý/năm, phải nói rõ đếm **user-month reactivation occurrences** hay **unique users reactivated at least once**.

Chuỗi Aug–Dec này là **kịch bản minh họa độc lập**, không bổ sung hoạt động tháng 11–12 vào bộ toy chính.

### 7.5. Tính chất engagement của người reactivated

Một lần mở listing sau ba tháng vắng **chưa chắc đã là tăng trưởng bền vững**. Cần xem:

- Có tiếp tục hoạt động trong **tháng kế tiếp sau reactivation** không?
- Có liên hệ chủ nhà hoặc gửi booking hợp lệ sau khi quay lại không?
- Hoạt động có đến từ một thông báo/khuyến mãi ngắn hạn rồi biến mất không?
- Có dấu hiệu ảnh hưởng không mong muốn như spam push, unsubscribe hoặc chất lượng lead thấp không?

**Tái kích hoạt là một trạng thái hành vi đo được, không tự là lợi ích kinh doanh ròng.**

## 8. Lịch sử hoạt động bị thiếu có thể biến người cũ thành “new”

### 8.1. Left-censoring: bẫy lớn nhất trong phân loại first-time

Nếu dữ liệu warehouse bắt đầu lưu qualified events từ **01/08/2026**:

- U12 xuất hiện lần đầu trong bảng vào tháng 9 nhưng thật ra đã active tháng 7.
- U17 xuất hiện lần đầu trong bảng vào tháng 10 nhưng thật ra đã active tháng 6.

Khi thiếu lịch sử, phép tính:

```text
first_seen_in_available_data = MIN(month)
```

**không chắc** bằng:

```text
true_first_qualified_activity_month
```

Hệ quả:

- Người reactivated bị gán nhầm thành new active.
- New active share bị phóng đại.
- Reactivation share bị thấp đi.
- Cohort retention bị sai vì cohort đầu vào không phản ánh lần đầu thật.

**Giải pháp:** giữ historical coverage, ghi mốc bắt đầu tracking đáng tin, dùng backfill/identity mapping khi hợp lệ và gắn nhãn **unknown history** nếu không chứng minh được lần đầu.

### 8.2. Một bảng phân loại có thêm “unknown history” có thể tốt hơn bịa số

Khi dữ liệu không đủ chứng minh người dùng chưa từng hoạt động, không nên ép mọi người vào ba nhãn như thể có đầy đủ lịch sử.

Có thể báo:

| Trạng thái | Điều kiện |
|---|---|
 **New confirmed** | Có bằng chứng từ thời điểm đăng ký hoặc nguồn lịch sử đầy đủ rằng đây là first qualified activity. |
| **Retained** | Có activity ở tháng trước trong dữ liệu tin cậy. |
| **Reactivated confirmed** | Có activity cũ hơn, tháng trước vắng, nay active. |
| **History unknown** | Nay active, không có activity trước trong nguồn hiện có, nhưng lịch sử chưa đủ để xác nhận “new”. |

Khi có nhóm **history unknown**, công thức phân rã MAU phải **bổ sung nhóm đó** và không còn là dạng ba nhóm nếu các user chưa phân loại. **Không được âm thầm bỏ họ khỏi MAU**: tổng MAU vẫn phải bằng tổng các nhóm loại trừ nhau đã công bố.

### 8.3. Anonymous → logged-in identity stitching

Giả sử U07 xem listing trên thiết bị không đăng nhập tháng 9 với `anonymous_id`, rồi đăng nhập với `user_id=U07` tháng 10. Có hai kịch bản:

- **Không có quy tắc linking đáng tin**: theo metric đăng nhập, U07 lần đầu active ở tháng 10.
- **Có identity graph hợp lệ nối anonymous activity tháng 9 với U07**: U07 có thể đã active tháng 9, nên tháng 10 thuộc retained, không còn new active.

Không có một cách gán luôn đúng. Quyết định phụ thuộc **metric identity policy**, bằng chứng hợp nhất, consent/privacy và tính nhất quán lịch sử. Khi hệ thống identity stitching được nâng cấp, số **new/reactivated/retained** trong quá khứ có thể bị **restated**.

**Trong bộ toy chính, giả định identity U07 thống nhất và không có qualified anonymous activity trước tháng 10.**

### 8.4. Một user nhiều thiết bị hoặc thay account

Một người có thể dùng nhiều `device_id`, session và email. Khi tính MAU:

- Nếu metric dựa trên `device_id`, một người hai thiết bị có thể bị đếm hai lần.
- Nếu tài khoản được merge, nhóm new/reactivated có thể thay đổi.
- Nếu đổi `user_id` hoặc migrate account, user cũ có thể bị báo là new.
- Nếu không được phép hợp nhất danh tính vì quyền riêng tư, phải nói rõ **đơn vị đo là account/device, không phải người thật duy nhất**.

Đối với phân loại growth bridge, lựa chọn `canonical_user_id` **ổn định theo thời gian** quan trọng hơn việc làm đẹp số MAU.

## 9. Đồng nhất cửa sổ thời gian và dữ liệu đo

### 9.1. Không so tháng chưa kết thúc với tháng đã kết thúc

Tháng 10 có 31 ngày. Nếu xem dashboard vào **ngày 10/10**, chỉ một phần tháng đã quan sát; so MAU lúc đó với **toàn bộ tháng 9** sẽ tạo kết luận dễ sai.

Chọn một trong các chính sách:

- So **hai tháng hoàn chỉnh**, đã qua ingestion lag.
- So **month-to-date với cùng số ngày** của tháng trước, nhưng nêu rõ đây là metric MTD và không đánh đồng với monthly-final MAU.
- Ước lượng nowcast có độ bất định minh bạch khi tháng còn dở.

Trong toy, **tháng 8, 9 và 10 đều được giả định đã hoàn tất, nguồn đủ trưởng thành**, nên phép so 9→11 là monthly-final.

### 9.2. Event-time khác ingestion-time

Một người xem listing lúc **23:59 ngày 31/10 theo giờ TP.HCM** nhưng event đến server ngày 01/11:

- Theo `event_at` local, họ thuộc **MAU tháng 10**.
- Theo `ingested_at`, event đến **tháng 11**.

Nếu dashboard phân kỳ theo ingestion time, activity có thể nhảy tháng và biến retained thành churned rồi reactivated giả tạo. Cần ghi rõ:

\[
\text{activity_month}
=\operatorname{month}(
\operatorname{convertTimezone}(event\_at,\text{Asia/Ho\_Chi\_Minh})
).
\]

Và dùng `ingested_at` để chốt **watermark**, tính độ trễ và quyết định có đủ dữ liệu chưa.

### 9.3. Event tracking đổi giữa các phiên bản ứng dụng

Ví dụ một release đổi tên:

- Bản cũ: `listing_viewed`.
- Bản mới: `property_detail_opened`.

Nếu SQL chỉ lọc tên cũ, một nhóm người hoạt động thực vẫn bị xem là inactive:

- MAU giảm giả.
- Retained giảm giả.
- Churned tăng giả.
- Khi sửa tracking, những người ấy có thể bị gắn nhầm reactivated.

Giải pháp: **canonical event mapping theo app/schema version**, kiểm tra event capture, ID, duplicate, log client/server và lịch triển khai. Đừng suy tăng trưởng/re-engagement khi tracking thay đổi mà chưa đối soát.

### 9.4. Count event tăng không đồng nghĩa MAU tăng

Một người có thể:

- Tháng 9 xem **2 listings**.
- Tháng 10 xem **100 listings**.

Số sự kiện tăng 50 lần nhưng user này đóng góp **1 vào MAU ở cả hai tháng**; với phân loại bài, họ là **retained**.

Ngược lại, 100 người xem 1 listing mỗi người có thể tạo cùng 100 events nhưng **100 MAU**. Vì vậy dashboard nên giữ riêng:

\[
\text{active users},\quad
\text{qualified events per active user},\quad
\text{conversion-to-value event}.
\]

Tương tác sâu (*depth of engagement*) và độ rộng tập người dùng (*breadth*) là hai câu hỏi khác nhau.

### 9.5. Không gộp paid acquisition và reactivation như cùng một nguồn tăng

New active có thể đến từ **người đăng ký mới** hoặc **người đăng ký cũ nhưng nay mới có hoạt động**. Reactivated là người **đã từng active trước đó**, có thể quay lại tự nhiên hoặc sau can thiệp.

Nếu chỉ dùng `UTM campaign` gắn với event gần nhất, có thể gán nhiều “reactivated” cho chiến dịch một cách sai:

- Khách đã định quay lại vì nhu cầu thuê mới.
- Email/push chỉ là touchpoint đi kèm.
- Những người được target vốn có khả năng quay lại cao hơn.

**Muốn đo lift do chiến dịch reactivation**, hãy cân nhắc một **holdout ngẫu nhiên trong tập dormant đủ điều kiện**, chốt outcome/cửa sổ, kiểm tra guardrails và so tỷ lệ reactivation giữa treatment và control. Số reactivated quan sát chỉ là **kết quả mô tả**, không phải incremental lift.

## 10. Thiết kế dashboard tăng trưởng theo trạng thái

### 10.1. Hai hình nên đi cùng nhau

**Hình 1 — Stacked columns cho thành phần MAU:**

- Trục X: từng tháng đã hoàn chỉnh.
- Trục Y: **unique active users** (cùng đơn vị).
- Ba phần không chồng lấn: **new active**, **retained/continuing**, **reactivated**.
- Tổng độ cao cột là MAU.

**Hình 2 — Growth bridge / waterfall:**

- Đi từ **MAU tháng trước**.
- Trừ **churned** (người active kỳ trước nhưng không active kỳ hiện tại).
- Cộng **new active**.
- Cộng **reactivated**.
- Kết thúc bằng **MAU tháng hiện tại**.

Từ bộ toy:

| Kỳ | New active | Retained | Reactivated | Tổng MAU |
|---|---:|---:|---:|---:|
| **Sep 2026** | **3** | **5** | **1** | **9** |
| **Oct 2026** | **3** | **5** | **3** | **11** |

Đây là hai cột có **cùng định nghĩa tháng và active event**. Ở biểu đồ waterfall, tháng 10 có `-4,+3,+3` và đích `11`.

### 10.2. Một bảng trạng thái tháng 10 để chống double count

| Status (không chồng lấn) | User IDs | Số người |
|---|---|---:|
| **retained** | U01, U05, U09, U11, U12 | **5** |
| **new_active** | U07, U08, U14 | **3** |
| **reactivated** | U03, U10, U17 | **3** |
| **Tổng active tháng 10** | Hợp ba nhóm | **11** |
| **churned from Sep** | U02, U06, U13, U16 | **4** |

**Dòng churned không nằm trong MAU tháng 10**. Nếu xếp nó vào cùng một cột stacked MAU rồi cộng lên, tổng sẽ sai. Churned thuộc **cầu thay đổi**, không thuộc **thành phần người đang active**.

### 10.3. Nhìn số tuyệt đối lẫn tỷ lệ

Một dashboard hữu ích nên thể hiện:

- `MAU` tuyệt đối và `MoM change` tuyệt đối/tương đối.
- **New active count/share**.
- **Retained count**, **retention rate trên prior active base**.
- **Reactivated count/share**, và **reactivation rate trên dormant eligible base**.
- **Churned count/rate** từ prior base.
- **New signups** và **first-value activation** như các KPI riêng.

**Không ghép các tỷ lệ có mẫu số khác nhau trong một biểu đồ stacked 100%**. Ví dụ:

- `5/9` retention.
- `3/5` reactivation rate.
- `3/11` reactivated share.

Chúng không cộng thành 100% vì **mẫu số khác nhau**. Chỉ có các **share trên cùng `MAU_t`** như `5/11,3/11,3/11` mới tạo thành cột 100%.

### 10.4. Không gán “người tăng trưởng” thành một chỉ số nhân quả

Một bridge trả lời **“Số MAU thay đổi do dòng nào theo phương trình tập hợp?”**, không trả lời:

- Chiến dịch marketing có làm tăng user mới không?
- Feature release có tăng retention không?
- Push notification có khiến dormant quay lại không?

Những câu hỏi này cần **thiết kế nhận diện nhân quả** (A/B, holdout, quasi-experiment phù hợp) và kiểm tra tính hợp lệ, không chỉ một biểu đồ phân loại.

## 11. SQL PostgreSQL: phân loại từ lịch sử sự kiện đầy đủ

SQL dưới mang tính **minh họa**, dùng các bảng/trường giả định chứ không chạy trên dữ liệu công ty. Giả sử bảng `product_events` có:

- `canonical_user_id`: user/account ID đã chuẩn hóa.
- `event_name`, `event_at` (*TIMESTAMPTZ*), `ingested_at`.
- `environment`, `is_test`, `is_bot`.
- `event_id` và `schema_version` cho QA.

**Điều kiện quan trọng:** bảng lịch sử phải bao phủ được **hoạt động đủ điều kiện trước tháng 8/2026** (như hoạt động tháng 6 của U17, tháng 7 của U12). Nếu không, status `new_active` chỉ là **first observed** trong phần lịch sử có sẵn, không chắc là first-ever.

### 11.1. Từ raw events tới một hàng `user_id × activity_month`

```sql
WITH qualified_events AS (
    SELECT
        canonical_user_id AS user_id,
        DATE_TRUNC(
            'month',
            event_at AT TIME ZONE 'Asia/Ho_Chi_Minh'
        )::date AS activity_month
    FROM product_events
    WHERE environment = 'production'
      AND is_test = FALSE
      AND is_bot = FALSE
      AND canonical_user_id IS NOT NULL
      AND event_name IN (
          'listing_viewed',
          'landlord_contacted',
          'booking_requested'
      )
      -- Chỉ chốt đến hết Oct, sau ingestion watermark.
      AND event_at <
          TIMESTAMPTZ '2026-11-01 00:00:00+07'
      AND ingested_at <= :snapshot_at
),
active_months AS (
    SELECT DISTINCT
        user_id,
        activity_month
    FROM qualified_events
)
SELECT
    activity_month,
    COUNT(*) AS active_users
FROM active_months
WHERE activity_month IN (
    DATE '2026-08-01',
    DATE '2026-09-01',
    DATE '2026-10-01'
)
GROUP BY activity_month
ORDER BY activity_month;
```

**Kỳ vọng nếu nguồn lưu đúng bộ toy:** 9, 9, 11.

**Vì sao `DISTINCT (user_id,activity_month)`?** Người có nhiều listing views trong cùng tháng chỉ đóng góp **1 active user**. `COUNT(*)` trên raw events đếm số hành động, **không phải MAU**.

**Lưu ý:** `:snapshot_at` là tham số do công cụ query truyền vào; không phải literal SQL phổ quát. Query trên cũng cần **quy tắc giới hạn lịch sử/canonical mapping phù hợp** khi hệ thống sản phẩm có nhiều phiên bản event names.

### 11.2. Phân loại new/retained/reactivated theo lịch sử

```sql
WITH qualified_events AS (
    SELECT
        canonical_user_id AS user_id,
        DATE_TRUNC(
            'month',
            event_at AT TIME ZONE 'Asia/Ho_Chi_Minh'
        )::date AS activity_month
    FROM product_events
    WHERE environment = 'production'
      AND is_test = FALSE
      AND is_bot = FALSE
      AND canonical_user_id IS NOT NULL
      AND event_name IN (
          'listing_viewed',
          'landlord_contacted',
          'booking_requested'
      )
      AND event_at <
          TIMESTAMPTZ '2026-11-01 00:00:00+07'
      AND ingested_at <= :snapshot_at
),
active_months AS (
    SELECT DISTINCT user_id, activity_month
    FROM qualified_events
),
ordered_active_months AS (
    SELECT
        user_id,
        activity_month,
        MIN(activity_month) OVER (
            PARTITION BY user_id
        ) AS first_active_month,
        LAG(activity_month) OVER (
            PARTITION BY user_id
            ORDER BY activity_month
        ) AS previous_observed_active_month
    FROM active_months
),
classified AS (
    SELECT
        user_id,
        activity_month,
        first_active_month,
        previous_observed_active_month,
        CASE
            WHEN activity_month = first_active_month
                THEN 'new_active'
            WHEN previous_observed_active_month =
                 (activity_month - INTERVAL '1 month')::date
                THEN 'retained'
            ELSE 'reactivated'
        END AS growth_status
    FROM ordered_active_months
)
SELECT
    activity_month,
    growth_status,
    COUNT(*) AS active_users
FROM classified
WHERE activity_month IN (
    DATE '2026-09-01',
    DATE '2026-10-01'
)
GROUP BY activity_month, growth_status
ORDER BY activity_month, growth_status;
```

Kỳ vọng:

| Tháng | new_active | retained | reactivated | MAU |
|---|---:|---:|---:|---:|
| **2026-09** | 3 | 5 | 1 | **9** |
| **2026-10** | 3 | 5 | 3 | **11** |

**Giải thích `LAG`:** Nó lấy **tháng active liền trước trong lịch sử những tháng có activity**, không nhất thiết là **tháng lịch liền trước**. Do đó phải so:

```sql
previous_observed_active_month
    = (activity_month - INTERVAL '1 month')::date
```

nếu muốn phân loại **retained consecutive**. U03 có `previous_observed_active_month=2026-08-01` khi active lại tháng 10, **không bằng 2026-09-01**, nên thuộc reactivated. U17 có tháng trước quan sát là tháng 6, cũng thuộc reactivated.

**Lỗi thường gặp:** Chỉ dùng `LAG` và coi mọi dòng có previous active month là retained. Cách đó sẽ **gộp cả người quay lại sau nhiều tháng** vào retained, khiến reactivation count bằng 0 giả.

### 11.3. Tính số người churned từ tháng 9 sang tháng 10

Giả sử `active_months` từ CTE phía trên:

```sql
-- Đặt trong cùng câu lệnh WITH định nghĩa active_months.
SELECT
    COUNT(*) AS churned_from_sep
FROM active_months AS sep
LEFT JOIN active_months AS oct
  ON oct.user_id = sep.user_id
 AND oct.activity_month = DATE '2026-10-01'
WHERE sep.activity_month = DATE '2026-09-01'
  AND oct.user_id IS NULL;
```

Kỳ vọng **4** user `U02,U06,U13,U16`. Nếu muốn danh sách để kiểm tra:

```sql
-- Giữ cùng CTE active_months.
SELECT sep.user_id
FROM active_months sep
LEFT JOIN active_months oct
  ON oct.user_id = sep.user_id
 AND oct.activity_month = DATE '2026-10-01'
WHERE sep.activity_month = DATE '2026-09-01'
  AND oct.user_id IS NULL
ORDER BY sep.user_id;
```

**Không đếm tất cả user không active tháng 10 là churned tháng 10.** U04, U15 đã inactive từ tháng 9, nên **không thuộc** `C_{Oct}` mặc dù tháng 10 họ vẫn vắng mặt.

### 11.4. Tỷ lệ tái kích hoạt với mẫu số dormant

Đoạn SQL dưới khai báo lại dữ liệu gốc để **có thể chạy độc lập**. Nó dùng đúng định nghĩa event và lịch sử như mục 11.2:

```sql
WITH qualified_events AS (
    SELECT
        canonical_user_id AS user_id,
        DATE_TRUNC(
            'month',
            event_at AT TIME ZONE 'Asia/Ho_Chi_Minh'
        )::date AS activity_month
    FROM product_events
    WHERE environment = 'production'
      AND is_test = FALSE
      AND is_bot = FALSE
      AND canonical_user_id IS NOT NULL
      AND event_name IN (
          'listing_viewed',
          'landlord_contacted',
          'booking_requested'
      )
      AND event_at <
          TIMESTAMPTZ '2026-11-01 00:00:00+07'
      AND ingested_at <= :snapshot_at
),
active_months AS (
    SELECT DISTINCT user_id, activity_month
    FROM qualified_events
),
historically_active_before_oct AS (
    SELECT DISTINCT user_id
    FROM active_months
    WHERE activity_month < DATE '2026-10-01'
),
sep_active AS (
    SELECT user_id
    FROM active_months
    WHERE activity_month = DATE '2026-09-01'
),
oct_active AS (
    SELECT user_id
    FROM active_months
    WHERE activity_month = DATE '2026-10-01'
),
dormant_pool AS (
    SELECT h.user_id
    FROM historically_active_before_oct h
    LEFT JOIN sep_active s USING (user_id)
    WHERE s.user_id IS NULL
)
SELECT
    COUNT(*) AS dormant_eligible,
    COUNT(o.user_id) AS reactivated,
    COUNT(o.user_id)::numeric
        / NULLIF(COUNT(*),0) AS reactivation_rate
FROM dormant_pool d
LEFT JOIN oct_active o USING (user_id);
```

Kỳ vọng **5 dormant**, **3 reactivated**, tỷ lệ **0,60**. SQL dùng `NULLIF` để tránh chia cho 0 nếu không có người dormant, lúc đó tỷ lệ nên là **không xác định (NULL)**, không ép bằng 0% như thể có một nhóm đủ điều kiện mà không ai quay lại.

**Cẩn thận:** Đây là dormant pool **đã từng active trong toàn bộ lịch sử toy**. Với dự án thật, cần quy tắc eligibility, tài khoản xóa, consent, phạm vi sản phẩm và giới hạn lookback; không dùng ngay toàn bộ user từng xuất hiện để target quảng cáo.

### 11.5. New signups và new active cần hai nguồn riêng

Giả sử bảng `users` có `registered_at`, `canonical_user_id` và lọc production:

```sql
SELECT
    DATE_TRUNC(
        'month',
        registered_at AT TIME ZONE 'Asia/Ho_Chi_Minh'
    )::date AS signup_month,
    COUNT(DISTINCT canonical_user_id) AS new_signups
FROM users
WHERE is_test = FALSE
  AND registered_at >=
      TIMESTAMPTZ '2026-09-01 00:00:00+07'
  AND registered_at <
      TIMESTAMPTZ '2026-11-01 00:00:00+07'
GROUP BY signup_month
ORDER BY signup_month;
```

Với **đúng 18 user toy đã nêu**, tháng 9 có **4 signup (U06,U07,U13,U18)** và tháng 10 **2 signup (U08,U14)**. **Chỉ bảng signup không thể cho biết ai active**, còn bảng activity không thay thế được cohort đăng ký.

Để đo **first activation trong 7 ngày sau đăng ký**, cần thêm event activation thực sự (ví dụ `landlord_contacted` hoặc `booking_requested`) cùng thời gian phát, chốt window `[registered_at,registered_at+7d)` và đủ **7 ngày + ingestion lag**; không lấy `first_active_month` thay thế bằng chứng đã đạt mốc.

## 12. Python/pandas: tính trạng thái từ bảng 18 người dùng

Các đoạn mã sau dùng `pandas`, `numpy` và phần vẽ có `matplotlib`. Dữ liệu tự chứa, không cần file bên ngoài. Mục đích là **tái tạo phép tính trên bộ toy**, không phải kiểm thử production.

### 12.1. Tạo đúng bảng lịch sử

```python
import numpy as np
import pandas as pd

users = pd.DataFrame(
    [
        ("U01", "2026-06", "2026-07", 1, 1, 1),
        ("U02", "2026-08", "2026-08", 1, 1, 0),
        ("U03", "2026-07", "2026-08", 1, 0, 1),
        ("U04", "2026-08", "2026-08", 1, 0, 0),
        ("U05", "2026-08", "2026-09", 0, 1, 1),
        ("U06", "2026-09", "2026-09", 0, 1, 0),
        ("U07", "2026-09", "2026-10", 0, 0, 1),
        ("U08", "2026-10", "2026-10", 0, 0, 1),
        ("U09", "2026-06", "2026-07", 1, 1, 1),
        ("U10", "2026-07", "2026-08", 1, 0, 1),
        ("U11", "2026-08", "2026-08", 1, 1, 1),
        ("U12", "2026-06", "2026-07", 0, 1, 1),
        ("U13", "2026-09", "2026-09", 0, 1, 0),
        ("U14", "2026-10", "2026-10", 0, 0, 1),
        ("U15", "2026-08", "2026-08", 1, 0, 0),
        ("U16", "2026-07", "2026-08", 1, 1, 0),
        ("U17", "2026-05", "2026-06", 0, 0, 1),
        ("U18", "2026-09", None,      0, 0, 0),
    ],
    columns=[
        "user_id", "registered_month", "first_active_month",
        "2026-08", "2026-09", "2026-10",
    ],
)

periods = ["2026-08", "2026-09", "2026-10"]

assert len(users) == 18
assert users["user_id"].is_unique
assert users[periods].isin([0, 1]).all().all()
assert users[periods].sum().to_dict() == {
    "2026-08": 9, "2026-09": 9, "2026-10": 11
}
assert users.loc[
    users["user_id"].eq("U18"), "first_active_month"
].isna().all()

print(users)
```

### 12.2. Chia trạng thái ở từng tháng

Vì tháng 8 có thể có hoạt động trước đó trong tháng 7, ta **chỉ phân loại tháng 9 và 10** theo cột `first_active_month` và tháng liền trước.

```python
def classify_month(row, current_month, previous_month):
    if row[current_month] == 0:
        return None  # Không thuộc MAU current month.

    if row["first_active_month"] == current_month:
        return "new_active"

    if row[previous_month] == 1:
        return "retained"

    if pd.isna(row["first_active_month"]):
        raise ValueError("Active user nhưng thiếu first_active_month")

    # Đã từng active nhưng không active kỳ trước.
    return "reactivated"

status_rows = []
for current, previous in [
    ("2026-09", "2026-08"),
    ("2026-10", "2026-09"),
]:
    for _, row in users.iterrows():
        status = classify_month(row, current, previous)
        if status is not None:
            status_rows.append({
                "activity_month": current,
                "user_id": row["user_id"],
                "growth_status": status,
            })

classified = pd.DataFrame(status_rows)
status_counts = (
    classified.groupby(
        ["activity_month", "growth_status"]
    ).size().unstack(fill_value=0)
    .reindex(
        index=["2026-09", "2026-10"],
        columns=["new_active", "retained", "reactivated"],
        fill_value=0,
    )
)

assert status_counts.loc["2026-09"].to_dict() == {
    "new_active": 3, "retained": 5, "reactivated": 1
}
assert status_counts.loc["2026-10"].to_dict() == {
    "new_active": 3, "retained": 5, "reactivated": 3
}
assert status_counts.sum(axis=1).to_dict() == {
    "2026-09": 9, "2026-10": 11
}
assert not classified.duplicated(
    ["activity_month", "user_id"]
).any()

print(status_counts)
```

**Điểm cần chú ý:** `classify_month` trả `None` cho người **không active tháng hiện tại**; họ không được gắn vào một trong ba thành phần `MAU_t`. Để tính **churn**, phải so **hai tập active riêng** như phần tiếp theo.

### 12.3. Tính churn, dormant base và growth bridge

```python
aug_ids = set(users.loc[
    users["2026-08"].eq(1), "user_id"
])
sep_ids = set(users.loc[
    users["2026-09"].eq(1), "user_id"
])
oct_ids = set(users.loc[
    users["2026-10"].eq(1), "user_id"
])

oct_new = set(classified.loc[
    classified["activity_month"].eq("2026-10")
    & classified["growth_status"].eq("new_active"),
    "user_id",
])
oct_retained = set(classified.loc[
    classified["activity_month"].eq("2026-10")
    & classified["growth_status"].eq("retained"),
    "user_id",
])
oct_reactivated = set(classified.loc[
    classified["activity_month"].eq("2026-10")
    & classified["growth_status"].eq("reactivated"),
    "user_id",
])

oct_churned = sep_ids - oct_ids
assert oct_new == {"U07", "U08", "U14"}
assert oct_retained == {
    "U01", "U05", "U09", "U11", "U12"
}
assert oct_reactivated == {
    "U03", "U10", "U17"
}
assert oct_churned == {
    "U02", "U06", "U13", "U16"
}

assert not (oct_new & oct_retained)
assert not (oct_new & oct_reactivated)
assert not (oct_retained & oct_reactivated)
assert (
    oct_new | oct_retained | oct_reactivated
) == oct_ids
assert (oct_retained | oct_churned) == sep_ids

prior_active_ids = set(users.loc[
    users["first_active_month"]
        .fillna("9999-99").lt("2026-10"),
    "user_id",
])
dormant_before_oct = prior_active_ids - sep_ids

assert dormant_before_oct == {
    "U03", "U04", "U10", "U15", "U17"
}
assert oct_reactivated == dormant_before_oct & oct_ids

net_growth = len(oct_ids)-len(sep_ids)
bridge_growth = (
    len(oct_new)+len(oct_reactivated)-len(oct_churned)
)
assert net_growth == bridge_growth == 2
assert len(sep_ids) - len(oct_churned) + (
    len(oct_new)+len(oct_reactivated)
) == len(oct_ids)

print({
    "MAU_Sep": len(sep_ids),
    "MAU_Oct": len(oct_ids),
    "new_active_Oct": len(oct_new),
    "retained_Oct": len(oct_retained),
    "reactivated_Oct": len(oct_reactivated),
    "churned_from_Sep": len(oct_churned),
    "dormant_before_Oct": len(dormant_before_oct),
    "net_MAU_growth": net_growth,
})
```

**Chú ý:** `prior_active_ids` dựa trên cột lịch sử **được giả định đã đầy đủ**. Nếu cột `first_active_month` chỉ được tính từ tháng 8, dormant pool và nhóm new/reactivated sẽ sai.

### 12.4. Tính các tỷ lệ với mẫu số đúng

```python
retention_rate = (
    len(oct_retained)/len(sep_ids)
)
period_churn_rate = (
    len(oct_churned)/len(sep_ids)
)
reactivation_rate = (
    len(oct_reactivated)/len(dormant_before_oct)
)
new_share = len(oct_new)/len(oct_ids)
retained_share = len(oct_retained)/len(oct_ids)
reactivated_share = len(oct_reactivated)/len(oct_ids)
returning_broad_share = (
    len(oct_retained | oct_reactivated)/len(oct_ids)
)
mom_growth = (
    len(oct_ids)-len(sep_ids)
)/len(sep_ids)

assert np.isclose(retention_rate, 5/9)
assert np.isclose(period_churn_rate, 4/9)
assert np.isclose(
    retention_rate+period_churn_rate, 1
)
assert np.isclose(reactivation_rate, 3/5)
assert np.isclose(new_share, 3/11)
assert np.isclose(retained_share, 5/11)
assert np.isclose(reactivated_share, 3/11)
assert np.isclose(
    new_share+retained_share+reactivated_share, 1
)
assert np.isclose(returning_broad_share, 8/11)
assert np.isclose(mom_growth, 2/9)

print({
    "retention_rate_pct": 100*retention_rate,
    "churn_from_prior_pct": 100*period_churn_rate,
    "reactivation_rate_dormant_pct": 100*reactivation_rate,
    "new_share_current_pct": 100*new_share,
    "retained_share_current_pct": 100*retained_share,
    "reactivated_share_current_pct": 100*reactivated_share,
    "returning_broad_share_pct": 100*returning_broad_share,
    "MAU_growth_MoM_pct": 100*mom_growth,
})
```

Trong toy:

| Metric | Phép tính | Kết quả |
|---|---:|---:|
| Retention từ Sep → Oct | 5/9 | **55,56%** |
| Không active Oct trong số Sep MAU | 4/9 | **44,44%** |
| Reactivation trong dormant eligible | 3/5 | **60,00%** |
| New active share trong Oct MAU | 3/11 | **27,27%** |
| Retained share trong Oct MAU | 5/11 | **45,45%** |
| Reactivated share trong Oct MAU | 3/11 | **27,27%** |
| Returning broad share trong Oct MAU | 8/11 | **72,73%** |
| MoM MAU growth | (11−9)/9 | **22,22%** |

**Không có quy tắc cộng tất cả các phần trăm trong bảng trên**: chúng dùng những mẫu số khác nhau. Chỉ nhóm **share của Oct MAU** mới cộng thành 100%.

### 12.5. New signups so với new active

```python
signup_counts = users[
    "registered_month"
].value_counts()

assert signup_counts["2026-09"] == 4
assert signup_counts["2026-10"] == 2

first_active_counts = users[
    "first_active_month"
].value_counts(dropna=True)

assert first_active_counts["2026-09"] == 3
assert first_active_counts["2026-10"] == 3

u07 = users.loc[users["user_id"].eq("U07")].iloc[0]
u18 = users.loc[users["user_id"].eq("U18")].iloc[0]

assert u07["registered_month"] == "2026-09"
assert u07["first_active_month"] == "2026-10"
assert u18["registered_month"] == "2026-09"
assert pd.isna(u18["first_active_month"])

print({
    "signups_Sep": int(signup_counts["2026-09"]),
    "signups_Oct": int(signup_counts["2026-10"]),
    "new_active_Sep": int(first_active_counts["2026-09"]),
    "new_active_Oct": int(first_active_counts["2026-10"]),
})
```

**Không dùng `first_active_counts` để tính activation conversion** nếu activation nghĩa **liên hệ chủ nhà hoặc booking trong 7 ngày từ signup**: bộ toy không có event milestone hay timestamp chi tiết để tính chỉ số đó.

## 13. Python: dựng event log, rồi tái lập status không dùng cột trạng thái có sẵn

Để tránh chỉ tin bảng đã gán nhãn, ta tạo một **log hoạt động giả định** từ dữ liệu mục 3:

- Mỗi user-month có `1` được tạo **một `listing_viewed` hợp lệ** vào ngày 15 tháng đó.
- U01 có thêm **một `listing_viewed`** tháng 10 (vẫn chỉ là **một MAU**).
- Những user có first active từ **trước tháng 8** được thêm một sự kiện lịch sử vào first-active month: U01, U09, U12 tháng 7 và U17 tháng 6.
- U03 nhận `push_received` tháng 9; U18 có `app_opened` tháng 9. Hai event **không đủ điều kiện active**.

Đây là **cách dựng synthetic event rows từ bộ toy**, không phải dữ liệu mới của người thật. Các qualified events trước tháng 8 được đưa vào để chứng minh vì sao **không được cắt lịch sử quá sớm**.

### 13.1. Tạo log và kiểm tra số lượng

```python
event_rows = []

def add_event(user_id, month, event_name):
    event_rows.append({
        "user_id": user_id,
        "event_at_local": (
            f"{month}-15T12:00:00+07:00"
        ),
        "event_name": event_name,
    })

for _, row in users.iterrows():
    first = row["first_active_month"]

    # Giữ sự kiện lịch sử June/July, không tự cắt ở August.
    if pd.notna(first) and first < "2026-08":
        add_event(row["user_id"], first, "listing_viewed")

    for month in periods:
        if row[month] == 1:
            add_event(
                row["user_id"], month, "listing_viewed"
            )

# Một qualified event bổ sung trong cùng user-month.
add_event("U01", "2026-10", "listing_viewed")

# Hai passive/non-qualified events.
add_event("U03", "2026-09", "push_received")
add_event("U18", "2026-09", "app_opened")

events = pd.DataFrame(event_rows)
events["event_at_utc"] = pd.to_datetime(
    events["event_at_local"], utc=True
)
events["activity_month"] = (
    events["event_at_utc"]
    .dt.tz_convert("Asia/Ho_Chi_Minh")
    .dt.strftime("%Y-%m")
)

qualified_names = {
    "listing_viewed",
    "landlord_contacted",
    "booking_requested",
}
qualified_events = events.loc[
    events["event_name"].isin(qualified_names)
].copy()

user_months = (
    qualified_events[
        ["user_id", "activity_month"]
    ].drop_duplicates()
    .sort_values(["user_id", "activity_month"])
    .reset_index(drop=True)
)

assert len(events) == 36  # 33 base +1 extra +2 passive.
assert len(qualified_events) == 34
assert len(user_months) == 33  # 4 historic + 9+9+11.
assert not user_months.duplicated(
    ["user_id", "activity_month"]
).any()
assert (
    user_months.groupby("activity_month").size()
    .loc[["2026-08", "2026-09", "2026-10"]]
    .tolist()
) == [9, 9, 11]

print(events.head())
print(
    user_months.groupby("activity_month").size()
)
```

**Tại sao 34 qualified events nhưng chỉ 33 user-months?** U01 có **hai qualified events trong tháng 10**, nhưng được đếm một lần ở `(U01,2026-10)`. Hai passive events **không tạo thêm MAU**.

### 13.2. Phân loại từ lịch sử events thực sự quan sát

```python
user_months["first_active_month"] = (
    user_months.groupby("user_id")[
        "activity_month"
    ].transform("min")
)
user_months["previous_observed_month"] = (
    user_months.groupby("user_id")[
        "activity_month"
    ].shift(1)
)
user_months["previous_calendar_month"] = (
    user_months["activity_month"].map(
        lambda m: str(pd.Period(m, freq="M") - 1)
    )
)

user_months["growth_status"] = np.select(
    [
        user_months["activity_month"].eq(
            user_months["first_active_month"]
        ),
        user_months["previous_observed_month"].eq(
            user_months["previous_calendar_month"]
        ),
    ],
    ["new_active", "retained"],
    default="reactivated",
)

event_counts = (
    user_months.loc[
        user_months["activity_month"].isin(
            ["2026-09", "2026-10"]
        )
    ]
    .groupby(["activity_month", "growth_status"])
    .size()
    .unstack(fill_value=0)
    .reindex(
        index=["2026-09", "2026-10"],
        columns=["new_active", "retained", "reactivated"],
        fill_value=0,
    )
)

assert event_counts.equals(status_counts)
assert (
    user_months.loc[
        user_months["user_id"].eq("U12")
        & user_months["activity_month"].eq("2026-09"),
        "growth_status",
    ].iloc[0] == "reactivated"
)
assert (
    user_months.loc[
        user_months["user_id"].eq("U17")
        & user_months["activity_month"].eq("2026-10"),
        "growth_status",
    ].iloc[0] == "reactivated"
)

print(event_counts)
```

Kết quả SQL và Python đều phải cho:

- Tháng 9: **3 new, 5 retained, 1 reactivated = 9 MAU**.
- Tháng 10: **3 new, 5 retained, 3 reactivated = 11 MAU**.

**Quan trọng:** `previous_observed_month` là lần **có activity gần nhất**, không phải đương nhiên tháng lịch liền trước. So sánh với `previous_calendar_month` là bước giúp phân biệt **retained** và **reactivated**.

### 13.3. Vẽ stacked bars có kiểm tra tổng

```python
import matplotlib.pyplot as plt

plot_df = status_counts[[
    "new_active", "retained", "reactivated"
]].copy()

assert plot_df.sum(axis=1).tolist() == [9, 11]

fig, ax = plt.subplots(figsize=(8, 4.5))
plot_df.plot(
    kind="bar", stacked=True,
    ax=ax, rot=0
)
ax.set(
    xlabel="Tháng hoạt động",
    ylabel="Người dùng active duy nhất",
    title="MAU theo new / retained / reactivated",
)
ax.legend(title="Trạng thái")
plt.tight_layout()
plt.show()
```

**Không vẽ thêm nhóm “returning broad = 8” như phần thứ tư trong cột tháng 10**, vì nó đã bao gồm **5 retained + 3 reactivated**.

### 13.4. Vẽ growth bridge đơn giản

```python
labels = [
    "MAU Sep", "Churned", "New active",
    "Reactivated", "MAU Oct",
]

# Cột đầu/cuối là tổng; các cột ở giữa đi từ
# mức trước bước tới mức sau bước.
heights = [9, 4, 3, 3, 11]
bottoms = [0, 5, 5, 8, 0]
step_text = ["9", "−4", "+3", "+3", "11"]

assert 9-4+3+3 == 11

fig, ax = plt.subplots(figsize=(9, 4.5))
ax.bar(labels, heights, bottom=bottoms)

for i, (bottom, height, caption) in enumerate(
    zip(bottoms, heights, step_text)
):
    ax.text(
        i, bottom + height + 0.2,
        caption, ha="center"
    )

ax.set(
    ylabel="Số người active",
    title="Cầu tăng trưởng MAU từ Sep sang Oct",
)
ax.set_ylim(0, 13)
plt.tight_layout()
plt.show()
```

Với cầu này, **churned = −4** là **thay đổi âm**, dù chiều cao cột trong mã là `4` và được đặt từ mức 5 tới 9. **Không dùng biểu đồ bridge để suy nguyên nhân** của tăng trưởng.

## 14. R base: kiểm chứng cùng bộ dữ liệu

Những đoạn mã dưới dùng **base R**, có thể chạy độc lập với Python. Chúng dùng **đúng 18 tài khoản** và cách định nghĩa active theo tháng như trong bài. Không cần package ngoài.

### 14.1. Dựng bảng và kiểm tra MAU

```r
users <- data.frame(
  user_id = sprintf("U%02d", 1:18),
  registered_month = c(
    "2026-06","2026-08","2026-07","2026-08",
    "2026-08","2026-09","2026-09","2026-10",
    "2026-06","2026-07","2026-08","2026-06",
    "2026-09","2026-10","2026-08","2026-07",
    "2026-05","2026-09"
  ),
  first_active_month = c(
    "2026-07","2026-08","2026-08","2026-08",
    "2026-09","2026-09","2026-10","2026-10",
    "2026-07","2026-08","2026-08","2026-07",
    "2026-09","2026-10","2026-08","2026-08",
    "2026-06",NA_character_
  ),
  aug = c(
    1,1,1,1,0,0,0,0,1,1,1,0,0,0,1,1,0,0
  ),
  sep = c(
    1,1,0,0,1,1,0,0,1,0,1,1,1,0,0,1,0,0
  ),
  oct = c(
    1,0,1,0,1,0,1,1,1,1,1,1,0,1,0,0,1,0
  ),
  stringsAsFactors = FALSE
)

stopifnot(
  nrow(users)==18L,
  !anyDuplicated(users$user_id),
  all(users$aug %in% 0:1),
  all(users$sep %in% 0:1),
  all(users$oct %in% 0:1),
  sum(users$aug)==9L,
  sum(users$sep)==9L,
  sum(users$oct)==11L,
  is.na(users$first_active_month[users$user_id=="U18"])
)

print(users)
```

### 14.2. Phân loại trạng thái current-month

```r
classify <- function(
  active_current, active_previous, first_active, month
) {
  result <- rep(NA_character_,length(active_current))
  idx <- active_current==1L

  # Chỉ phân loại người thực sự active tháng current.
  stopifnot(!any(is.na(first_active[idx])))

  result[idx] <- ifelse(
    first_active[idx]==month,
    "new_active",
    ifelse(active_previous[idx]==1L,
           "retained","reactivated")
  )
  result
}

users$sep_status <- classify(
  users$sep,users$aug,
  users$first_active_month,"2026-09"
)
users$oct_status <- classify(
  users$oct,users$sep,
  users$first_active_month,"2026-10"
)

status_levels <- c(
  "new_active","retained","reactivated"
)
sep_counts <- table(factor(
  users$sep_status,levels=status_levels
))
oct_counts <- table(factor(
  users$oct_status,levels=status_levels
))

stopifnot(
  identical(as.integer(sep_counts),c(3L,5L,1L)),
  identical(as.integer(oct_counts),c(3L,5L,3L)),
  sum(sep_counts)==9L,
  sum(oct_counts)==11L
)

print(sep_counts)
print(oct_counts)
```

**Lưu ý:** Các nhãn trạng thái **không được gán cho người tháng hiện tại không active**; nếu người dùng đã active tháng trước mà hiện không active, đó là dòng **churned** riêng.

### 14.3. Churned, dormant pool và reactivation rate

```r
aug_ids <- users$user_id[users$aug==1L]
sep_ids <- users$user_id[users$sep==1L]
oct_ids <- users$user_id[users$oct==1L]

oct_new <- users$user_id[
  users$oct_status=="new_active"
  & !is.na(users$oct_status)
]
oct_retained <- users$user_id[
  users$oct_status=="retained"
  & !is.na(users$oct_status)
]
oct_reactivated <- users$user_id[
  users$oct_status=="reactivated"
  & !is.na(users$oct_status)
]
oct_churned <- setdiff(sep_ids,oct_ids)

historically_active_before_oct <- users$user_id[
  !is.na(users$first_active_month)
  & users$first_active_month<"2026-10"
]
dormant_pool <- setdiff(
  historically_active_before_oct,sep_ids
)

stopifnot(
  setequal(oct_new,c("U07","U08","U14")),
  setequal(oct_retained,c(
    "U01","U05","U09","U11","U12"
  )),
  setequal(oct_reactivated,c(
    "U03","U10","U17"
  )),
  setequal(oct_churned,c(
    "U02","U06","U13","U16"
  )),
  setequal(dormant_pool,c(
    "U03","U04","U10","U15","U17"
  )),
  length(oct_ids)==(
    length(oct_new)+length(oct_retained)
    +length(oct_reactivated)
  ),
  length(oct_ids)-length(sep_ids)==(
    length(oct_new)+length(oct_reactivated)
    -length(oct_churned)
  )
)

retention_rate <- length(oct_retained)/length(sep_ids)
churn_rate <- length(oct_churned)/length(sep_ids)
reactivation_rate <- length(oct_reactivated)/length(dormant_pool)
reactivated_share <- length(oct_reactivated)/length(oct_ids)
mom_growth <- (
  length(oct_ids)-length(sep_ids)
)/length(sep_ids)

stopifnot(
  isTRUE(all.equal(retention_rate,5/9)),
  isTRUE(all.equal(churn_rate,4/9)),
  isTRUE(all.equal(reactivation_rate,3/5)),
  isTRUE(all.equal(reactivated_share,3/11)),
  isTRUE(all.equal(mom_growth,2/9))
)

print(list(
  retention_pct=100*retention_rate,
  churn_pct=100*churn_rate,
  reactivation_rate_pct=100*reactivation_rate,
  reactivated_share_pct=100*reactivated_share,
  MAU_growth_pct=100*mom_growth
))
```

### 14.4. Sinh một event log từ bảng toy

Để so với SQL, dưới đây tạo **một sự kiện đủ điều kiện cho mỗi user-month active**, thêm lịch sử June/July, thêm một qualified event của U01 trong tháng 10 và hai passive events.

```r
raw_rows <- list()
add_event <- function(uid,month,event_name) {
  raw_rows[[length(raw_rows)+1L]] <<-
    data.frame(
      user_id=uid,
      activity_month=month,
      event_name=event_name,
      stringsAsFactors=FALSE
    )
}

for (i in seq_len(nrow(users))) {
  first <- users$first_active_month[i]
  if (!is.na(first) && first < "2026-08") {
    add_event(users$user_id[i],first,"listing_viewed")
  }

  if (users$aug[i]==1L) {
    add_event(users$user_id[i],"2026-08","listing_viewed")
  }
  if (users$sep[i]==1L) {
    add_event(users$user_id[i],"2026-09","listing_viewed")
  }
  if (users$oct[i]==1L) {
    add_event(users$user_id[i],"2026-10","listing_viewed")
  }
}

add_event("U01","2026-10","listing_viewed")
add_event("U03","2026-09","push_received")
add_event("U18","2026-09","app_opened")

events <- do.call(rbind,raw_rows)
qualified_names <- c(
  "listing_viewed",
  "landlord_contacted",
  "booking_requested"
)
qualified <- events[
  events$event_name %in% qualified_names,
  ,drop=FALSE
]
active_months <- unique(
  qualified[,c("user_id","activity_month")]
)
active_months <- active_months[
  order(
    active_months$user_id,
    active_months$activity_month
  ),
  ,drop=FALSE
]

stopifnot(
  nrow(events)==36L,
  nrow(qualified)==34L,
  nrow(active_months)==33L,
  !anyDuplicated(active_months),
  sum(active_months$activity_month=="2026-08")==9L,
  sum(active_months$activity_month=="2026-09")==9L,
  sum(active_months$activity_month=="2026-10")==11L
)

print(table(active_months$activity_month))
```

**Một người có nhiều event cùng tháng vẫn chỉ là một MAU.** `push_received` và `app_opened` trong bộ toy **không đủ điều kiện active**, nên U03 không trở thành retained tháng 9 và U18 vẫn chưa từng active.

### 14.5. Tính first và previous observed từ event log

```r
active_months$first_month <- ave(
  active_months$activity_month,
  active_months$user_id,
  FUN=min
)

active_months$previous_observed <- ave(
  active_months$activity_month,
  active_months$user_id,
  FUN=function(v) c(NA_character_,head(v,-1L))
)

active_months$previous_calendar <- format(
  as.Date(paste0(active_months$activity_month,"-01")) - 1,
  "%Y-%m"
)

active_months$growth_status <- ifelse(
  active_months$activity_month==active_months$first_month,
  "new_active",
  ifelse(
    active_months$previous_observed
      ==active_months$previous_calendar,
    "retained",
    "reactivated"
  )
)

subset_months <- active_months[
  active_months$activity_month %in% c(
    "2026-09","2026-10"
  ),
  ,drop=FALSE
]
status_table <- xtabs(
  ~activity_month+growth_status,
  data=subset_months
)

stopifnot(
  status_table["2026-09","new_active"]==3L,
  status_table["2026-09","retained"]==5L,
  status_table["2026-09","reactivated"]==1L,
  status_table["2026-10","new_active"]==3L,
  status_table["2026-10","retained"]==5L,
  status_table["2026-10","reactivated"]==3L,
  active_months$growth_status[
    active_months$user_id=="U17"
    & active_months$activity_month=="2026-10"
  ]=="reactivated"
)

print(status_table)
```

**Khác biệt giữa `previous_observed` và `previous_calendar` là cốt lõi.** U17 có lần hoạt động trước đó vào **tháng 6**, không phải tháng 9; vì vậy hoạt động tháng 10 là **reactivation**, không phải retention tháng 9.

### 14.6. Vẽ stacked bars trong R

```r
display_counts <- rbind(
  "Sep 2026"=as.numeric(sep_counts),
  "Oct 2026"=as.numeric(oct_counts)
)
colnames(display_counts) <- status_levels

stopifnot(
  rowSums(display_counts)[1]==9,
  rowSums(display_counts)[2]==11
)

barplot(
  t(display_counts),
  beside=FALSE,
  legend.text=colnames(display_counts),
  args.legend=list(x="topright",bty="n"),
  main="Thành phần MAU: new, retained, reactivated",
  ylab="Số người active duy nhất",
  ylim=c(0,13)
)
```

Bar chart chỉ mô tả thành phần **new/retained/reactivated trên cùng tháng**. **Không thêm churn vào stacked MAU**; hãy dùng bảng growth bridge hoặc waterfall riêng.

## 15. QA dữ liệu: các lỗi làm sai new, retained, reactivated

### 15.1. Kiểm tra event contract trước

| Kiểm tra | Câu hỏi | Hậu quả nếu bỏ qua |
|---|---|---|
| **Qualified events** | `listing_viewed`/`landlord_contacted`/`booking_requested` có đúng semantics qua mọi app versions? | Tracking đổi tên tạo churn/reativation giả. |
| **Grain** | `COUNT(DISTINCT canonical_user_id)` theo tháng hay đếm event rows? | MAU bị phồng bởi user hoạt động nhiều. |
| **Identity** | `canonical_user_id` ổn định qua login, multi-device, account migration? | Người cũ bị nhận nhầm new. |
| **Time zone** | `event_at` được chuẩn hóa theo giờ nghiệp vụ trước khi lấy tháng? | User nhảy giữa tháng ở ranh giới ngày. |
| **Snapshot/watermark** | Dữ liệu tháng đã đủ latency và late arrivals chưa? | MAU/retention tháng cuối bị thấp giả. |
| **History coverage** | Có lịch sử trước kỳ phân tích, hoặc nhãn history unknown? | Reactivated bị gán nhầm new. |
| **Null/bot/test** | Có user ID rỗng, traffic test và hệ thống tự phát event? | Active users ảo. |
| **Dedup** | SDK retry có cùng `event_id`, event hợp lệ nhiều lần được xử lý đúng? | Với ngưỡng ≥2 events có thể bị kích hoạt giả. |
| **Definition drift** | Quy tắc “active” có đổi khi bổ sung các loại event? | Trend giữa kỳ không so sánh được. |
| **Eligibility** | Tenant/region/platform, tài khoản xóa hay hạn chế có được xử lý nhất quán? | Mẫu số retention/reaktivation sai. |

### 15.2. Các kiểm tra bất biến cần tự động hóa

Với từng tháng:

\[
\boxed{
MAU=new+retained+reactivated
}
\]

Với mỗi cặp tháng liên tiếp:

\[
\boxed{
MAU_{t-1}=retained_t+churned_t
}
\]

\[
\boxed{
MAU_t-MAU_{t-1}
=new_t+reactivated_t-churned_t
}
\]

Và:

- **Không có user_id xuất hiện ở hai status trong cùng tháng**.
- **New active** không có qualified activity **ở bất kỳ tháng nào trước**.
- **Retained** phải có activity **tháng liền trước**, không chỉ “đã từng”.
- **Reactivated** phải có activity **cũ hơn**, nhưng **không ở tháng liền trước**.
- **Churned** phải ở **prior active set** nhưng **không ở current active set**.
- **Reactivation pool** không chứa người chưa từng active.
- Không đếm user không đủ điều kiện, bot hoặc account test.

Trong toy, ba phương trình cho:

```text
Oct MAU:    5 + 3 + 3        = 11
Prior MAU:  5 + 4            =  9
Net change: 3 + 3 − 4        = +2
MAU change: 11 − 9           = +2
```

**Nếu một đẳng thức không đúng**, cần kiểm tra **định nghĩa trạng thái, grain và lịch sử** trước khi công bố dashboard; không cân bằng số bằng cách cộng một nhóm “other” không có hợp đồng dữ liệu rõ.

### 15.3. Một truy vấn kiểm tra dữ liệu người dùng chưa phân loại

Sau khi tạo `classified` ở mục 11.2, trong phạm vi có **toàn lịch sử đáng tin**, mỗi active user-month phải có đúng một nhãn. Ý tưởng SQL:

```sql
-- Đặt trong câu WITH có CTE classified của mục 11.2.
SELECT
    activity_month,
    COUNT(*) AS active_user_month_rows,
    COUNT(*) FILTER (
        WHERE growth_status NOT IN (
            'new_active','retained','reactivated'
        )
        OR growth_status IS NULL
    ) AS unclassified_rows,
    COUNT(DISTINCT user_id) AS unique_users
FROM classified
WHERE activity_month = DATE '2026-10-01'
GROUP BY activity_month;
```

Với toy: **11 rows, 0 unclassified, 11 distinct users**. Với warehouse thật, cần audit user ID null, history unknown và một người có thể bị ghi nhận hai ID trước khi kết luận.

### 15.4. Kiểm tra account age và cohort được đăng ký

Để không lẫn “người mới đăng ký” với “new active”:

- Tính `registered_at` từ **source of truth tài khoản**.
- Tính `first_active_at` từ **qualified event history**.
- Kiểm tra `first_active_at≥registered_at` nếu logic sản phẩm đòi hỏi login trước mọi active event; **nếu có anonymous event**, yêu cầu này phải được viết lại theo identity policy.
- Kiểm tra thời gian từ signup tới first qualified activity.
- Nếu đo first-value activation trong 7 ngày, chỉ dùng **người đăng ký đã đủ bảy ngày theo dõi**, trừ khi dùng phương pháp censoring phù hợp.

**Không báo “activation rate” nếu chỉ có bảng MAU mà chưa có activation event và mẫu số signup cohort.**

### 15.5. Những thay đổi làm trend sai mà không có lỗi trong công thức SQL

Một công thức đếm DISTINCT hoàn toàn đúng vẫn có thể báo sai nếu:

- SDK bản mới gửi thêm `listing_viewed` cho một sự kiện trước đây không được gửi.
- Một phần app cũ ngừng emit event, khiến user đang hoạt động bị xem là churned.
- Login migration tạo `canonical_user_id` mới cho user cũ.
- Snapshot tháng 10 chưa qua ingestion watermark.
- Một chiến dịch tăng push **nhưng push_received bị tính thành active**.
- Các event bot/test chưa được lọc.
- Cửa sổ theo UTC cho tháng 9 nhưng theo giờ HCMC cho tháng 10.

Vì thế **độ tin cậy của growth decomposition phụ thuộc vào tracking contract và identity**, không chỉ đúng số học.

## 16. Đưa số liệu thành câu hỏi và quyết định kinh doanh

### 16.1. Phát hiện mô tả và giới hạn

**Phát hiện được từ toy:**

- MAU tăng từ **9 lên 11** (+2, **+22,22%**).
- New active tháng 9 và 10 đều **3**.
- Retained từ tháng liền trước đều **5**.
- Churned từ tháng liền trước đều **4**.
- Reactivated tăng từ **1 ở tháng 9** lên **3 ở tháng 10**.

**Chưa biết:**

- Việc tái kích hoạt có **duy trì** trong tháng kế tiếp không.
- Người mới hay reactivated có tạo **lead/booking hợp lệ** không.
- Thay đổi số liệu đến từ **hành vi thật hay tracking/identity drift** trong dữ liệu thực.
- Một chiến dịch có **gây ra** sự quay lại không.
- Mẫu 18 người có đại diện cho toàn bộ sản phẩm không.

Vì vậy một khuyến nghị đúng mức:

> “Trong ví dụ giả định, mức tăng ròng MAU tháng 10 chủ yếu khác tháng 9 ở **thành phần tái kích hoạt**, không phải do tăng số người lần đầu hoạt động. Trước khi đầu tư thêm vào chiến dịch win-back, cần kiểm tra event/identity, đo engagement và conversion sau khi quay lại trên dữ liệu đủ lớn, và thử nghiệm holdout để xác định incremental lift.”

### 16.2. Phân tích sâu theo hành trình người dùng

Một bản kế hoạch tiếp theo có thể gồm:

| Nhóm | Câu hỏi cần trả lời | Dữ liệu bổ sung |
|---|---|---|
| **New active** | Người đăng ký bao lâu mới xem listing đầu tiên? | Signup cohort, first qualified event timestamp. |
| **Retained** | Người tiếp tục có tăng mức liên hệ/booking không? | Qualified actions/user, booking outcomes, cohort retention. |
| **Reactivated** | Người quay lại sau bao lâu, do nhu cầu gì? | Last active date, dormancy length, device/market. |
| **Churned this period** | Có khó tìm listing hay vấn đề thông báo? | Search success, empty result, performance, user feedback. |
| **Dormant pool** | Tỷ lệ quay lại khác nhau theo thời gian vắng mặt? | Time-since-last-activity, eligibility, contact preference. |

**Không dùng user-level PII không cần thiết** trong báo cáo. Với reactivation outreach cần tuân thủ chính sách quyền riêng tư/consent; không coi “dormant” tự động là được phép gửi thông báo.

### 16.3. Thử nghiệm đo hiệu quả tái kích hoạt

Nếu muốn đánh giá một chiến dịch gửi thông báo cho người dormant:

1. **Chốt eligibility trước khi phát thông báo:** từng active, vắng tháng trước, còn cho phép liên hệ.
2. **Phân ngẫu nhiên** người đủ điều kiện vào nhóm nhận campaign và holdout.
3. **Giữ đơn vị phân nhóm theo user** để tránh cùng người nhận hai nhánh từ nhiều thiết bị.
4. **Định nghĩa primary outcome:** qualified activity trong 14 hoặc 30 ngày theo cửa sổ phù hợp, với maturation/ingestion rõ ràng.
5. **Guardrails:** unsubscribe, complaints, spam reports, negative user experience, chi phí.
6. **Đo incremental effect:** chênh xác suất reactivation giữa campaign và holdout cùng uncertainty, không dùng toàn bộ số quay lại của nhóm nhận làm “do chiến dịch”.

**Một user reactivated được ghi nhận sau push không đủ chứng minh push khiến họ trở lại.** Nhóm holdout giúp phân biệt quay lại tự nhiên với tăng thêm do campaign, nếu randomization và tracking hợp lệ.

### 16.4. Dự báo tăng trưởng từ retention, acquisition và reactivation

Có thể dùng identity:

\[
MAU_{t+1}
=MAU_t-N_{\mathrm{churn},t+1}
+N_{\mathrm{new},t+1}
+N_{\mathrm{reactivated},t+1}
\]

làm **khung giả định dự báo**. Ví dụ nếu dự kiến có 4 người churn, 3 new và 3 react, từ 9 sẽ ra 11. Tuy nhiên:

- Các dòng trong tương lai **chưa quan sát được** và phụ thuộc mùa vụ, marketing, chất lượng sản phẩm.
- Reactivation pool thay đổi theo thời gian.
- Retention và churn không nhất thiết cố định.
- Dự báo cần kịch bản và uncertainty, không đơn giản lấy một tháng toy làm quy luật.

Trong **DATA_ANALYTICS**, cấu trúc này giúp chuyển câu hỏi “tại sao MAU tăng?” thành **kế hoạch phân tích và dự báo có giả định minh bạch**.

## 17. Sai lầm thường gặp

| Sai lầm | Vì sao sai | Cách khắc phục |
|---|---|---|
| **New signups = new active** | Người đăng ký chưa chắc đã thực hiện hành động có ý nghĩa; U07 đăng ký Sep nhưng active đầu Oct. | Tách bảng đăng ký và lịch sử qualified activity. |
| **New active = first activation** | Xem listing lần đầu có thể chưa đạt mốc liên hệ/chốt thuê. | Chốt activation milestone và cửa sổ từ signup. |
| **Returning = retained + reactivated + lại cộng reactivated** | Một user reactivated bị đếm hai lần. | Chọn một phân hoạch không chồng lấn; ghi rõ nghĩa returning. |
| **Có event trước bất kỳ lúc nào → retained** | U17 từng active tháng 6 nhưng không active Sep; quay lại Oct là reactivated. | So `previous_observed_month` với **tháng lịch liền trước**. |
| **Không có event tháng trước → new** | Bỏ mất lịch sử cũ như U03, U10, U17. | Dùng first-ever event đáng tin, phân biệt reactivated/unknown. |
| Cắt history chỉ 2 tháng để tăng tốc mà không đánh dấu | U17 thành new giả và dormant pool bị lệch. | Lưu first_active lifetime hoặc bảng lịch sử tích lũy có lineage. |
| Mọi người không active tháng này đều bị coi là churned | U04/U15 đã không active từ Sep, không phải churn mới từ Sep sang Oct. | `C_t=A_{t-1}\setminus A_t`. |
| Gọi monthly inactivity là xóa tài khoản vĩnh viễn | Người dùng có thể quay lại vào tháng sau. | Đặt tên **inactive this period**, tách account/subscription churn. |
| Lấy `8/9` làm retention từ Sep | 3 người reactivated không thuộc prior active base Sep. | Retention = `5/9` trong toy. |
| Lấy `3/11` làm reactivation rate | Đây là tỷ trọng trong current MAU, không phải tỷ lệ quay lại của dormant pool. | Nếu hỏi reactivation propensity, dùng `3/5` với eligibility rõ. |
| Cộng mọi tỷ lệ trên dashboard thành 100% | Mẫu số MAU, prior active và dormant khác nhau. | Chỉ stack các **share cùng mẫu số**. |
| Dùng `COUNT(*)` event làm MAU | U01 có hai event trong Oct nhưng vẫn một MAU. | `COUNT(DISTINCT user_id,month)` hoặc một dòng/user-month. |
| Đếm `app_opened`/`push_received` như activity có ý nghĩa | User không thực sự sử dụng giá trị cốt lõi vẫn được tính active. | Event whitelist theo hợp đồng nghiệp vụ; không đổi tùy ý. |
| Không xử lý ID đổi sau login | Người cũ bị gắn nhầm new; một người nhiều devices bị nhân đôi. | Canonical identity/versioning và audit stitching hợp lệ. |
| So calendar month và rolling 30-day như một metric | Cửa sổ chồng lấn/độ dài khác, retention không cùng nghĩa. | Chốt kỳ và so các cohort/cửa sổ cùng loại. |
| So tháng 10 đang chạy với toàn bộ tháng 9 | Kỳ hiện tại chưa đủ dữ liệu, dẫn đến kết luận sai. | Chỉ dùng tháng completed hoặc MTD cùng ngày, có nhãn. |
| Dùng `ingested_at` thay `event_at` để xác định activity month | Late event bị đẩy sang tháng sau. | Event-time + timezone, dùng ingestion cho watermark. |
| Đổi tên event ở app mới nhưng SQL vẫn lọc tên cũ | Churned tăng giả, sau backfill reactivated tăng giả. | Canonical mapping và data QA theo app/schema version. |
| Chốt toàn bộ user từng active làm nhóm CRM đủ điều kiện | Có người đã xóa tài khoản, từ chối liên hệ, dormant quá lâu. | Dormant pool cho thống kê và outreach eligibility phải được định nghĩa riêng. |
| Tự nhận reactivation là thành quả campaign | Người dùng có thể quay lại tự nhiên vì nhu cầu mới. | Holdout/randomization, so incremental lift với guardrails. |
| Nhìn MAU tăng và kết luận retention cải thiện | MAU có thể tăng nhờ new/reactivated dù retained không đổi. | Growth bridge + retention rate theo đúng prior base. |
| Đọc 60% reactivation toy như tỷ lệ ổn định | Chỉ 3/5 trong dormant pool rất nhỏ. | Báo n, uncertainty, theo dõi cohort lớn và seasonality. |
| Dùng một nhãn reactivated cho mọi mức vắng mặt | Quay lại sau 1 tháng khác quay lại sau 2 năm. | Phân tầng theo time-since-last-qualified-activity, có ngưỡng rõ. |
| Đếm số lần reactivation qua nhiều tháng như unique users | Một người có thể reactivated nhiều lần. | Tách `reactivation occurrences` và `distinct reactivated users`. |
| Chỉ tối ưu new users, bỏ qua churned | New active tăng nhưng MAU vẫn có thể không đổi. | Theo dõi đồng thời new, retained, reactivated, churned. |
| Chỉ tối ưu MAU mà bỏ qua giá trị sản phẩm | Người quay lại xem một listing chưa chắc tạo booking/lead tốt. | Kết hợp activation milestone, engagement depth và outcome hợp lệ. |

## 18. Bài tập tự luyện

**Bài 1–13 và 18** dựa trên **đúng 18 tài khoản giả định** tại mục 3; nếu có thêm tình huống thì chỉ dùng thông tin đã nêu trong đề. **Bài 14–17** là tình huống/giả định riêng, không tự thêm user vào toy chính. Trước khi mở đáp án, hãy thử lập các tập người dùng, tính bằng tay rồi so với mã Python/R.

### Bài 1 — Đơn vị và MAU

Trong bộ toy, MAU tháng 8, 9 và 10 lần lượt bằng bao nhiêu? Nếu U01 xem 12 listing và liên hệ chủ nhà một lần trong tháng 10, U01 đóng góp bao nhiêu vào MAU tháng 10?

### Bài 2 — Tìm ba nhóm active tháng 10

Liệt kê chính xác các `user_id` trong **new active**, **retained** và **reactivated** tháng 10. Chứng minh ba tập không giao nhau và hợp của chúng bằng tập MAU tháng 10.

### Bài 3 — Tìm churn từ tháng 9

Những user nào active tháng 9 nhưng không active tháng 10? Vì sao U04 và U15 **không** được tính là churned trong chuyển tiếp Sep→Oct?

### Bài 4 — Cầu tăng trưởng

Từ MAU tháng 9 là 9, dùng new/reactivated/churned để tính MAU tháng 10. Tính tăng tuyệt đối và tăng tương đối MoM. Số new active tháng 10 có bằng net MAU growth không?

### Bài 5 — Returning broad và retained

Trong toy, nếu “returning” nghĩa **mọi người active tháng 10 từng active trước đó**, có bao nhiêu? Nếu nghĩa **active liên tiếp từ tháng 9**, có bao nhiêu? Giải thích vì sao không được cộng returning broad với reactivated vào một stacked MAU.

### Bài 6 — Hai mẫu số của retention

Tính `5/9` và `5/11`. Chỉ số nào là **retention rate từ Sep sang Oct**, chỉ số nào là **retained share trong Oct MAU**? Vì sao cả hai đúng nhưng trả lời câu hỏi khác?

### Bài 7 — Reactivation pool và hai tỷ lệ

Liệt kê dormant eligible trước tháng 10 theo quy tắc bài. Tính **reactivation rate** và **reactivated share**. Có thể lấy một trong hai làm tỷ lệ tác động của chiến dịch CRM không?

### Bài 8 — Kiểm tra tháng 9

Liệt kê new active, retained và reactivated trong tháng 9; liệt kê churned từ tháng 8 sang 9. Chứng minh **9−4+3+1=9**, rồi diễn giải vì sao MAU không tăng dù có user mới.

### Bài 9 — Cohort retention và adjacent retention

Người active lần đầu tháng 9 là ai? Bao nhiêu người trong cohort đó active tháng 10? Tính **M1 retention của new-active Sep cohort**, rồi phân biệt với retention **5/9 của toàn MAU Sep**.

### Bài 10 — Signups, first active và activation

Có bao nhiêu tài khoản đăng ký tháng 9 và tháng 10 trong toy? Có bao nhiêu người active lần đầu tháng 10? U07 và U18 minh họa khác nhau ra sao? Có thể tính “first landlord contact within 7 days of signup” từ bảng toy không?

### Bài 11 — Lịch sử trước cửa sổ

Nếu kho dữ liệu chỉ có activity từ **tháng 8**, U12 có thể bị phân loại sai ở tháng 9 ra sao, và U17 ở tháng 10 ra sao? Đề xuất cách báo nếu không thể khôi phục lịch sử.

### Bài 12 — Đếm sự kiện khác đếm người

Trong event log giả định ở mục 13 có bao nhiêu raw rows, bao nhiêu qualified event rows và bao nhiêu cặp **user-month có hoạt động đủ điều kiện**? Vì sao hai passive events không tăng MAU?

### Bài 13 — Viết báo cáo tăng trưởng ròng

Viết đoạn 5–7 câu, nêu: MAU Sep/Oct, net growth, new, retained, reactivated, churned, ít nhất một giới hạn và một câu hỏi điều tra tiếp theo. Không tuyên bố chiến dịch marketing đã gây ra mức tăng khi chưa có thử nghiệm.

### Bài 14 — Cửa sổ reactivation khác (tình huống độc lập)

Một tổ chức chỉ gọi là reactivated sau **≥2 tháng lịch liên tiếp không hoạt động**. Trong bộ toy, ai trong ba người trở lại ở tháng 10 chắc chắn đáp ứng ngưỡng đó? Hai người còn lại nên thuộc nhóm nào nếu vẫn muốn phân hoạch MAU **đầy đủ**?

### Bài 15 — Anonymous identity (tình huống độc lập)

Giả sử một nguồn đáng tin bổ sung chứng minh U07 đã xem listing qua anonymous ID vào **tháng 9**, sau đó được hợp nhất hợp lệ với U07 tháng 10. U07 có thể đổi từ trạng thái nào sang trạng thái nào? Những điều kiện kỹ thuật và quyền riêng tư nào cần kiểm tra?

### Bài 16 — Định nghĩa active đổi giữa hai kỳ (tình huống độc lập)

App bản mới phát `property_detail_opened` thay `listing_viewed`, nhưng dashboard chỉ lọc `listing_viewed`. Điều gì có thể xảy ra với **MAU, retained, churned và reactivated** qua các tháng release, ngay cả khi hành vi thật không đổi?

### Bài 17 — Thử nghiệm win-back có holdout (tình huống độc lập)

Một nhóm muốn gửi thông báo cho 5.000 user dormant đủ điều kiện. Hãy phác thảo cách phân random, primary outcome, cửa sổ đo, guardrails và phương pháp kết luận **incremental reactivation lift**, thay vì chỉ đếm số người quay lại sau khi nhận thông báo.

### Bài 18 — Chọn biểu đồ và KPI

Hãy thiết kế một dashboard tối thiểu phân biệt **cấu phần MAU hiện tại**, **cầu tăng trưởng từ kỳ trước**, **retention rate**, **reactivation rate** và **new signups**. Nêu hai lỗi dễ gặp khi cộng % hoặc dùng nhóm “returning”.

## 19. Đáp án và gợi ý tự đối chiếu

<details>
<summary>Mở phần đáp án sau khi tự giải</summary>

**Bài 1.** MAU Aug = **9**, Sep = **9**, Oct = **11**. U01 có 13 qualified events theo giả định đề nhưng chỉ đóng góp **một** user vào MAU Oct.

**Bài 2.** New Oct: **U07,U08,U14** (3); retained: **U01,U05,U09,U11,U12** (5); reactivated: **U03,U10,U17** (3). Ba tập rời nhau, hợp gồm **11** user active Oct.

**Bài 3.** Churned Sep→Oct: **U02,U06,U13,U16** (4). U04/U15 active tháng 8 nhưng **đã inactive tháng 9**, nên không thuộc prior active base Sep và không phải **churn mới ở chuyển tiếp Sep→Oct**.

**Bài 4.** `MAU_{Oct}=9-4+3+3=11`. Net tăng **+2 người**, MoM **`2/9≈22,22%`**. New active count=3 **khác** net MAU growth=2 vì còn reactivated và churned.

**Bài 5.** Returning broad: **5 retained +3 reactivated = 8**. Returning consecutive từ tháng 9: **5**. Nếu báo `new=3, returning broad=8, reactivated=3` và cộng cả ba, ta được **14 sai** vì reactivated đã nằm trong returning broad. Phải dùng `new+retained+reactivated=3+5+3=11`.

**Bài 6.** `5/9≈55,56%` là retention **trên 9 người active Sep**. `5/11≈45,45%` là retained **trên 11 người active Oct**. Hai mẫu số khác nhau nên cả hai đúng nhưng không được dùng cùng tên.

**Bài 7.** Dormant đủ điều kiện trước Oct: **U03,U04,U10,U15,U17** (5). Reactivated: **U03,U10,U17** (3). Reactivation rate `3/5=60%`; reactivated share `3/11≈27,27%`. Không cái nào là incremental campaign lift nếu chưa có đối chứng ngẫu nhiên hoặc thiết kế nhận diện phù hợp.

**Bài 8.** New Sep: **U05,U06,U13** (3). Retained từ Aug: **U01,U02,U09,U11,U16** (5). Reactivated Sep: **U12** (1). Churn từ Aug: **U03,U04,U10,U15** (4). `9-4+3+1=9`; người mới và tái kích hoạt **bù đúng số rời active base**, nên MAU giữ nguyên.

**Bài 9.** Cohort new active Sep: **U05,U06,U13**, trong Oct chỉ **U05** active → M1 retention `1/3≈33,33%`. Adjacent retention của **tất cả** 9 MAU Sep là `5/9≈55,56%`; chúng có **cohort/mẫu số khác nhau**.

**Bài 10.** Signups Sep: **U06,U07,U13,U18 = 4**. Signups Oct: **U08,U14 = 2**. New active Oct: **U07,U08,U14 = 3**. U07 đăng ký trước nhưng chỉ active lần đầu vào Oct; U18 đăng ký Sep nhưng chưa active. Không thể tính activation milestone “liên hệ chủ nhà trong 7 ngày” vì thiếu **timestamp và event đạt mốc**, dù có cột first-active month.

**Bài 11.** U12 có thể bị gán **new active Sep** nếu thiếu sự kiện tháng 7; đúng ra **reactivated Sep**. U17 có thể bị gán **new active Oct** nếu thiếu hoạt động tháng 6; đúng ra **reactivated Oct**. Nếu không khôi phục được dữ liệu, nên có **history unknown**, công bố thời điểm data coverage và đừng giả là first-ever.

**Bài 12.** Có **36 raw rows**, **34 qualified event rows** (33 cặp user-month và một extra qualified event của U01 Oct), **33 unique qualified user-month pairs** gồm 4 lịch sử trước Aug +9 Aug +9 Sep +11 Oct. `push_received` của U03 và `app_opened` của U18 không nằm trong event whitelist nên không tăng MAU.

**Bài 13.** Ví dụ: “MAU tháng 9 là 9 người và tháng 10 là 11, tăng ròng 2 người (+22,22%). Tháng 10 có 3 người lần đầu hoạt động, 5 người tiếp tục từ tháng 9 và 3 người hoạt động lại sau ít nhất một tháng vắng mặt. Có 4 người active tháng 9 nhưng không active tháng 10, nên phép đối soát là 9−4+3+3=11. Số người mới hoạt động không tăng so với tháng 9; khác biệt về thành phần đến từ số reactivated tăng từ 1 lên 3. Bộ dữ liệu rất nhỏ và chỉ mô tả hoạt động, chưa cho biết giá trị booking hoặc nguyên nhân chiến dịch. Cần xác minh tracking và đo khả năng tiếp tục hoạt động/booking sau reactivation trước khi đề xuất tăng ngân sách CRM.”

**Bài 14.** Trong ba người `U03,U10,U17` reactivated theo định nghĩa bài, chỉ **U17** có **ít nhất hai tháng lịch liên tiếp vắng mặt** trước Oct (Jul, Aug, Sep đều 0). U03/U10 vắng **Sep duy nhất** giữa Aug và Oct; để phân hoạch đầy đủ dưới định nghĩa reactivation mới, có thể thêm nhóm **short-gap return** cho hai người ấy, hoặc điều chỉnh toàn bộ taxonomy và công bố rõ.

**Bài 15.** Nếu anonymous history Sep được **nối đúng, hợp lệ về consent và không tạo duplicate**, U07 có thể chuyển từ **new active Oct** thành **retained Oct**. Cần kiểm tra identity graph, quyền riêng tư, khóa bất biến, giai đoạn hiệu lực của mapping và nhất quán dữ liệu lịch sử. Đây là **tình huống bổ sung**, không thay nhãn U07 trong toy chính.

**Bài 16.** Nếu event mới không được canonical mapping, người vẫn hoạt động bằng app mới **biến mất khỏi active sets**, khiến MAU/retained giảm và churned tăng giả. Khi fix mapping hoặc người dùng dùng lại luồng có event cũ, reactivated có thể tăng giả. Cần QA schema/app version và dựng lại cùng event semantics qua thời gian.

**Bài 17.** Lấy **dormant pool đủ điều kiện**, chia ngẫu nhiên theo canonical user thành nhóm nhận và holdout, chốt primary outcome **≥1 qualified activity trong thời hạn đo** (ví dụ 14 ngày), để đủ cửa sổ/ingestion, và so tỷ lệ giữa hai nhánh kèm SE/CI, cỡ mẫu/power thích hợp. Theo dõi unsubscribe/complaints/cost và chất lượng booking, tránh treatment leakage/multi-device duplicate. **Incremental lift** là chênh so với holdout, không phải toàn bộ người nhận campaign quay lại.

**Bài 18.** Dashboard nên có (i) stacked MAU: `new+retained+reactivated`, (ii) growth bridge: `MAU_{t-1}-churn+new+reactivation`, (iii) retention `5/9`, (iv) reactivation rate `3/5` trên dormant eligible, (v) new signups tách khỏi new active. Không cộng returning broad với reactivated vì double count; không cộng tỷ lệ có **mẫu số khác nhau** thành 100%. Luôn hiện `n` và quy tắc kỳ/qualified event.

</details>

## Checklist triển khai đo tăng trưởng người dùng

- [ ] Đã định nghĩa rõ **qualified activity** theo một danh sách event có ý nghĩa và giữ nhất quán giữa phiên bản ứng dụng.
- [ ] Đã chốt **đơn vị**: canonical user/account, không phải session hay event row.
- [ ] Đã chốt **calendar month và múi giờ**, hoặc ghi rõ cửa sổ rolling, không trộn các loại kỳ.
- [ ] Đã có lịch sử đáng tin để phân biệt **first-ever active** với “first observed trong warehouse”.
- [ ] Nếu thiếu lịch sử, đã công bố **history unknown**, không gọi bừa là new.
- [ ] Không gộp **new signups**, **new active** và **first-value activation** thành một chỉ số.
- [ ] Có điều kiện chính xác cho **retained/continuing**: active tháng liền trước.
- [ ] Có điều kiện chính xác cho **reactivated**: active cũ hơn, không active tháng trước, nay active lại.
- [ ] Nếu reactivation yêu cầu độ dài dormancy khác, đã thêm nhóm còn thiếu để bảo toàn phân hoạch.
- [ ] Đã tính **churn from prior MAU** riêng, không tính tất cả người đang inactive.
- [ ] **Returning** có nhãn rõ: broad hay consecutive; không double count reactivated.
- [ ] Đã xác minh mỗi user chỉ nằm trong **một status active mỗi tháng**.
- [ ] Đã đối soát `MAU_t=new_t+retained_t+reactivated_t`.
- [ ] Đã đối soát `MAU_{t-1}=retained_t+churned_t`.
- [ ] Đã đối soát `\Delta MAU=new_t+reactivated_t-churned_t`.
- [ ] **Retention rate** dùng mẫu số `MAU_{t-1}`; share của retained dùng mẫu số `MAU_t`.
- [ ] **Reactivation rate** dùng dormant eligible pool; share reactivated dùng mẫu số `MAU_t`.
- [ ] Đã đo **new signup** và **first activation** theo cohort/window riêng khi phân tích funnel.
- [ ] Đã kiểm tra event-time, ingestion lag, trạng thái tháng đã hoàn tất, test traffic và bot.
- [ ] Đã kiểm tra app/schema migration, canonical event mapping và identity stitching qua nhiều thiết bị.
- [ ] Đã tách **user count** khỏi **event depth** và outcome booking/lead thực.
- [ ] Dashboard có cỡ mẫu, mô tả trạng thái, growth bridge, retention/reactivation rates và giới hạn dữ liệu.
- [ ] Không quy số reactivated tự nhiên thành **incremental hiệu quả chiến dịch** nếu chưa có đối chứng phù hợp.
- [ ] Khi đề xuất hành động, đã kết hợp giá trị sản phẩm, uncertainty, guardrails và quyền riêng tư.

## Ghi nhớ

**MAU tăng không đồng nghĩa người mới tăng, cũng không tự chứng minh retention tốt hơn.** Với một định nghĩa qualified activity và lịch sử đầy đủ, người active tháng hiện tại được chia không chồng lấn thành **new active**, **retained từ tháng trước** và **reactivated sau khi vắng tháng trước**. Trong bộ dữ liệu giả định 18 tài khoản, **MAU tháng 9=9** và **MAU tháng 10=11**. Tháng 10 gồm **3 new active (U07,U08,U14)**, **5 retained (U01,U05,U09,U11,U12)** và **3 reactivated (U03,U10,U17)**, trong khi **4 người tháng 9 không còn active tháng 10**; vì thế **`11-9=3+3-4=+2`**, hay **+22,22% MoM**. **Retention từ Sep=5/9≈55,56%**, **reactivation rate trên dormant pool=3/5=60%**, còn **reactivated share trong Oct MAU=3/11≈27,27%** là những tỷ lệ có **mẫu số khác nhau**. U07 đăng ký tháng 9 nhưng new active tháng 10, U17 đã active từ tháng 6 nên không thể bị gọi là new nếu thiếu lịch sử. Trong **DATA_ANALYTICS**, hãy đối soát đúng event, identity, kỳ thời gian, nguồn signup và định nghĩa trạng thái; dùng SQL/Python/R để chứng minh phân rã số học và chỉ dùng thử nghiệm/thiết kế phù hợp khi muốn khẳng định **nguyên nhân** của tăng trưởng hay tái kích hoạt.




