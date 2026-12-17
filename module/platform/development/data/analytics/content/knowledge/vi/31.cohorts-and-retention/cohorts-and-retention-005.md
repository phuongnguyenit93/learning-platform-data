# Lập cohort table, retention curve và so sánh các thế hệ người dùng

## Mục tiêu học tập

Một nền tảng thuê bất động sản báo cáo rằng **MAU tháng 3 cao hơn tháng 2**. Nhưng nhóm người mới bắt đầu sử dụng sản phẩm vào tháng 3 có **quay lại** tốt như các nhóm bắt đầu vào tháng 1 và 2 không? Nếu mức tăng MAU chỉ nhờ thu hút nhiều người mới, trải nghiệm giữ chân chưa chắc được cải thiện.

**Cohort analysis** giải quyết bài toán đó bằng cách gom những người dùng có **cùng mốc khởi đầu** thành một *thế hệ người dùng* (*cohort*), rồi so hành vi của họ ở **cùng độ tuổi kể từ mốc khởi đầu**. Kết quả thường được trình bày thành **cohort retention table** (bảng ma trận), **retention curve** (đường tỷ lệ quay lại theo tuổi) và một bản so sánh giữa các thế hệ.

Sau bài học, bạn có thể:

1. Chọn rõ **cohort anchor**: tháng đăng ký, tháng hoạt động đủ điều kiện lần đầu hoặc tháng hoàn thành mốc kích hoạt sản phẩm.
2. Chốt **retention event**, đơn vị người dùng, lịch tháng, múi giờ, thời điểm chốt dữ liệu và quy tắc identity.
3. Tạo **một dòng trên user–cohort** và **một dòng trên user–activity-month**, không đếm trùng nhiều event trong tháng.
4. Tính các ô `M0`, `M1`, `M2`, ... bằng **mẫu số cohort gốc cố định**.
5. Phân biệt **exact-period retention**, **consecutive retention**, **conditional month-to-month retention** và **unbounded retention**.
6. Biết vì sao người dùng **bỏ một tháng rồi quay lại** có thể nằm trong exact retention mà không nằm trong consecutive retention.
7. Để ô **chưa đủ thời gian quan sát** là **NA/không đủ kỳ**, không tự biến thành **0%**.
8. Đọc heatmap và retention curve có **cùng tuổi cohort**, đồng thời nhận ra calendar/seasonality, acquisition mix, tracking drift và sai lệch do cỡ mẫu.
9. Tái tạo phép tính với **SQL PostgreSQL**, **Python/pandas** và **R base**, kiểm tra các đẳng thức quan trọng trước khi đưa ra khuyến nghị.

Bài thuộc chương **Cohort và giữ chân** của **DATA_ANALYTICS**: chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu, dùng Python hoặc R để khám phá, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ. **Mọi tài khoản, sự kiện và con số trong ví dụ đều giả định để học tập**, không phải dữ liệu thực tế của doanh nghiệp.

## 1. Cohort là gì và dùng để trả lời câu hỏi nào?

### 1.1. Từ “bao nhiêu người đang hoạt động?” đến “ai còn hoạt động sau khi bắt đầu?”

Một báo cáo MAU chỉ cho biết:

\[
\operatorname{MAU}_{t}
=\#\{\text{người dùng duy nhất có hoạt động hợp lệ tháng }t\}.
\]

MAU có thể tăng khi:

- Có thêm người mới hoạt động.
- Người dùng từ tháng trước được giữ lại.
- Người từng vắng mặt nay quay lại.
- Có thay đổi trong event tracking hoặc chính sách xác định “active”.

**Retention theo cohort** dùng một nhóm người được cố định tại thời điểm bắt đầu, nên có thể hỏi:

> “Trong những người hoạt động lần đầu vào tháng 1, bao nhiêu phần trăm tiếp tục có hoạt động ở tháng 2, 3 và 4?”

Từ đó, ta so nhóm tháng 1 với nhóm tháng 2 ở **M1**, thay vì so hai tháng lịch có người dùng ở nhiều độ tuổi khác nhau.

### 1.2. Cohort không nhất thiết là nhóm đăng ký mới

Các lựa chọn phổ biến:

| Loại cohort | Mốc `cohort_date` | Phù hợp với câu hỏi |
|---|---|---|
| **Signup cohort** | Thời điểm tài khoản được tạo | Trong người đăng ký, bao nhiêu người sử dụng sản phẩm sau 1, 2, 3 tháng? |
| **First-qualified-activity cohort** | Lần đầu có hành động đủ điều kiện | Người đã bắt đầu trải nghiệm sản phẩm có quay lại không? |
| **First-value/activated cohort** | Lần đầu hoàn thành mốc giá trị, ví dụ gửi yêu cầu thuê hợp lệ | Người đã thật sự nhận giá trị có được giữ lại không? |
| **First-payment cohort** | Lần thanh toán/đặt thuê hợp lệ đầu tiên | Khách đã trả tiền có đặt thuê lặp lại không? |
| **Campaign/feature exposure cohort** | Lần đầu được tiếp xúc với chiến dịch/tính năng | Mô tả hành vi sau tiếp xúc; **không tự suy nhân quả**. |

Ba cohort đầu thường có **mẫu số rất khác**. Ví dụ người đăng ký tháng 1 nhưng tháng 2 mới xem listing:

- Thuộc **signup cohort tháng 1**.
- Thuộc **first-active cohort tháng 2**.
- Chưa chắc đã thuộc **activated cohort**, nếu mốc activation đòi hỏi liên hệ chủ nhà.

**Trong toàn bộ ví dụ chính của bài, cohort được định nghĩa bằng THÁNG CÓ HOẠT ĐỘNG ĐỦ ĐIỀU KIỆN ĐẦU TIÊN.** Không thay bằng tháng đăng ký khi tính.

### 1.3. Chốt hành vi giữ chân

Giả sử nền tảng có các event:

| Event | Có tính là qualified activity trong bài? | Lý do |
|---|---|---|
| `account_created` | Không | Đăng ký chưa phải hoạt động sản phẩm. |
| `push_received` | Không | Thông báo được gửi không chứng minh user dùng sản phẩm. |
| `app_opened` | Không | Mở ứng dụng có thể chưa thể hiện giá trị. |
| `listing_viewed` | **Có** | Người dùng chủ động xem một listing. |
| `landlord_contacted` | **Có** | Có hành động liên hệ về thuê. |
| `booking_requested` | **Có** | Gửi yêu cầu thuê. |

Theo data contract minh họa, một user **active ở một tháng** nếu có **≥1 event hợp lệ thuộc ba event cuối** trong tháng lịch theo **Asia/Ho_Chi_Minh**.

Đây là **lựa chọn phục vụ bài học**, không phải danh sách dùng được cho mọi sản phẩm. Có những sản phẩm phải chọn “đặt thuê thành công”, hoặc “đạt một ngưỡng phiên” mới đại diện cho giá trị cốt lõi. **Cùng một bảng cohort chỉ so sánh được khi định nghĩa event và identity nhất quán qua các thế hệ.**

### 1.4. Grain: một người trong một tháng được tính tối đa một lần

Gọi `A_t` là tập user có ít nhất một qualified activity trong tháng `t`:

\[
A_t=\{i:\exists\text{ event hợp lệ của user }i\text{ tại tháng }t\}.
\]

Nếu người U01 xem 20 listings ở tháng 2 thì:

- Có thể có **20 qualified events**.
- Nhưng chỉ có **1 cặp `(user_id,activity_month)`**.
- Và U01 chỉ đóng góp **1** vào tử số retention tháng 2 của cohort mình.

**Không dùng `COUNT(*)` raw events làm số người retained.** Cần gom `DISTINCT canonical_user_id, activity_month` hoặc một bảng active user-month tương đương.

## 2. Cohort age, lịch tháng và thời điểm snapshot

### 2.1. Calendar month khác tuổi cohort

Trong bài:

- **`M0`:** tháng có qualified activity **đầu tiên** của user.
- **`M1`:** tháng lịch ngay sau `M0`.
- **`M2`:** tháng lịch thứ hai sau `M0`.
- **`M3`:** tháng lịch thứ ba sau `M0`.

Nếu user thuộc cohort **2026-01**:

| Tuổi cohort | Tháng lịch |
|---|---|
| `M0` | 01/2026 |
| `M1` | 02/2026 |
| `M2` | 03/2026 |
| `M3` | 04/2026 |

Nếu user thuộc cohort **2026-03**, `M1` là **04/2026**, còn `M2` là **05/2026**. Vì vậy **cột `M1` của hai cohort không nằm ở cùng tháng lịch**, nhưng cùng nghĩa “một tháng sau lần active đầu”.

### 2.2. Múi giờ và khoảng nửa mở

Tháng 4/2026 tại **Asia/Ho_Chi_Minh** được định nghĩa:

\[
[\texttt{2026-04-01 00:00 +07},
\texttt{2026-05-01 00:00 +07}).
\]

Biên trái được tính, biên phải không tính; sự kiện đúng **00:00 ngày 01/05** thuộc tháng **5**, không phải tháng **4**.

Trong warehouse nên lưu timestamps UTC, **chuyển sang múi giờ nghiệp vụ trước khi lấy tháng**. Trộn cohort theo UTC với activity theo giờ địa phương có thể chuyển người dùng qua ranh giới tháng.

### 2.3. Quy tắc trưởng thành dữ liệu (maturity)

Để so bảng đơn giản, bài giả định:

- Cohorts bắt đầu **tháng 1, 2, 3 năm 2026**.
- Hoạt động chỉ được tính cho những **tháng đã kết thúc hết ngày 30/04/2026**.
- Kho dữ liệu được chốt tại **03/05/2026 00:00 +07**, sau một khoảng đệm ingestion giả định **48 giờ** kể từ đầu 01/05.
- Mọi qualified event đúng cửa sổ của 24 user toy đã được nhận đầy đủ trước snapshot.
- Toàn bộ lịch sử qualified activity trước tháng 1 của những user này được biết và chứng minh họ **chưa từng active trước cohort được ghi**.

Với các giả định ấy:

- Cohort **01/2026** quan sát đủ **`M0–M3`**.
- Cohort **02/2026** quan sát đủ **`M0–M2`**, nhưng **chưa đủ `M3`** vì đó là tháng 5.
- Cohort **03/2026** quan sát đủ **`M0–M1`**, nhưng **chưa đủ `M2`** vì đó là tháng 5, `M3` là tháng 6.

**Không coi tháng chưa hoàn thành là 0% retention.** Với tháng chưa quan sát, ghi **NA / chưa đủ kỳ**, không có mẫu số đủ điều kiện ở tuổi ấy cho pooled estimate.

### 2.4. Cohort M0 bằng 100% là kết quả của định nghĩa

Vì cohort được xác định bằng **qualified activity đầu tiên**, mọi thành viên cohort đã có hoạt động hợp lệ ở `M0`:

\[
\operatorname{Retention}(c,0)=100\%.
\]

**Đừng diễn giải M0=100% là hiệu quả activation hoàn hảo.** Đây là một đẳng thức do cách chọn tập người dùng. Nếu dùng **signup cohort** thay thế, `M0` có thể nhỏ hơn 100%, vì không phải ai đăng ký cũng thực hiện qualified activity ngay trong tháng đó.

## 3. Bộ dữ liệu giả định: 24 người ở ba cohort

### 3.1. Bảng user-level đầy đủ để tự tính

Có **24 user độc lập**, 8 user trong mỗi cohort. Các ô chứa:

- **1:** user có ≥1 qualified activity tại tuổi `Mk`.
- **0:** user **không** có qualified activity trong **tháng đã quan sát đủ**.
- **NA:** tháng `Mk` **chưa kết thúc tại snapshot** — không phải user inactive.

Không có nhập nhằng identity, bot/test traffic, late events hoặc mốc đầu không chắc chắn **trong bộ toy**.

| User | Cohort first active | M0 | M1 | M2 | M3 |
|---|---|---:|---:|---:|---:|
| J01 | **2026-01** | 1 | 1 | 1 | 1 |
| J02 | 2026-01 | 1 | 1 | 1 | 1 |
| J03 | 2026-01 | 1 | 1 | 1 | 0 |
| J04 | 2026-01 | 1 | 1 | 0 | **1** |
| J05 | 2026-01 | 1 | 1 | 0 | 0 |
| J06 | 2026-01 | 1 | 1 | 0 | 0 |
| J07 | 2026-01 | 1 | 0 | **1** | **1** |
| J08 | 2026-01 | 1 | 0 | 0 | 0 |
| F01 | **2026-02** | 1 | 1 | 1 | NA |
| F02 | 2026-02 | 1 | 1 | 1 | NA |
| F03 | 2026-02 | 1 | 1 | 0 | NA |
| F04 | 2026-02 | 1 | 1 | 0 | NA |
| F05 | 2026-02 | 1 | 1 | 0 | NA |
| F06 | 2026-02 | 1 | 0 | **1** | NA |
| F07 | 2026-02 | 1 | 0 | **1** | NA |
| F08 | 2026-02 | 1 | 0 | 0 | NA |
| M01 | **2026-03** | 1 | 1 | NA | NA |
| M02 | 2026-03 | 1 | 1 | NA | NA |
| M03 | 2026-03 | 1 | 1 | NA | NA |
| M04 | 2026-03 | 1 | 0 | NA | NA |
| M05 | 2026-03 | 1 | 0 | NA | NA |
| M06 | 2026-03 | 1 | 0 | NA | NA |
| M07 | 2026-03 | 1 | 0 | NA | NA |
| M08 | 2026-03 | 1 | 0 | NA | NA |

**Quan trọng:**

1. J07 **vắng M1 nhưng quay lại M2 và M3**.
2. J04 **vắng M2 nhưng quay lại M3**.
3. F06 và F07 **vắng M1 nhưng quay lại M2**.
4. M03 active ở M1; chưa hề có dữ liệu **M2** cho cohort March. Không thể xếp M03 là “churned tại M2” chỉ từ ô NA.

### 3.2. Đếm số user active theo từng tuổi

Từ bảng:

| Cohort | Cỡ cohort `n_c` | Active M0 | Active M1 | Active M2 | Active M3 |
|---|---:|---:|---:|---:|---:|
| **2026-01** | **8** | **8** | **6** | **4** | **4** |
| **2026-02** | **8** | **8** | **5** | **4** | **NA** |
| **2026-03** | **8** | **8** | **3** | **NA** | **NA** |

Kiểm tra bằng danh sách:

\[
\begin{aligned}
J,M1&=\{J01,J02,J03,J04,J05,J06\}\ (6),\\
J,M2&=\{J01,J02,J03,J07\}\ (4),\\
J,M3&=\{J01,J02,J04,J07\}\ (4),\\
F,M1&=\{F01,F02,F03,F04,F05\}\ (5),\\
F,M2&=\{F01,F02,F06,F07\}\ (4),\\
M,M1&=\{M01,M02,M03\}\ (3).
\end{aligned}
\]

**Không cộng các `M2=NA` của March hoặc `M3=NA` của February vào số user không active.** Đó là những tháng chưa có dữ liệu theo cutoff.

## 4. Lập cohort retention table

### 4.1. Exact-period retention

Gọi:

- `C_c`: tập user có qualified activity đầu tiên ở tháng `c`.
- `n_c=|C_c|`: cỡ cohort gốc, cố định.
- `A_{c+k}`: tập user có qualified activity trong tháng lịch tương ứng `Mk`.

**Exact-period retention** tại tuổi `k`:

\[
\boxed{
R(c,k)=
\frac{|C_c\cap A_{c+k}|}{|C_c|}
}
\]

với điều kiện tháng `c+k` **đã quan sát đủ**. Nếu không, `R(c,k)=NA` theo policy bài, không gán 0.

**Mẫu số vẫn là `n_c` cho mọi tuổi `k`.** Không lấy số active M1 làm mẫu số M2 nếu đang báo **cohort exact retention từ gốc**.

### 4.2. Tính bằng tay cho cohort tháng 1

Vì `n_{Jan}=8`:

\[
R(Jan,0)=8/8=\boxed{100\%},
\]

\[
R(Jan,1)=6/8=\boxed{75\%},
\]

\[
R(Jan,2)=4/8=\boxed{50\%},
\]

\[
R(Jan,3)=4/8=\boxed{50\%}.
\]

**Vì sao M2 và M3 đều 50% nhưng không phải cùng bốn người?**

- M2: **J01,J02,J03,J07**.
- M3: **J01,J02,J04,J07**.

**J03 rời tập hoạt động**, **J04 quay lại**. Hai luồng **bù đúng nhau**, khiến tổng exact retention giữ 50%. Nếu chỉ nhìn đường retention, ta không thấy các chuyển trạng thái này.

### 4.3. Tính bằng tay cho cohort tháng 2 và 3

February:

\[
R(Feb,0)=8/8=100\%,\quad
R(Feb,1)=5/8=\boxed{62{,}5\%},\quad
R(Feb,2)=4/8=\boxed{50\%}.
\]

`R(Feb,3)` = **NA**: tháng 5 chưa kết thúc tại cutoff.

March:

\[
R(Mar,0)=8/8=100\%,\quad
R(Mar,1)=3/8=\boxed{37{,}5\%}.
\]

`R(Mar,2)` và `R(Mar,3)` = **NA**, không phải 0.

### 4.4. Ma trận cohort cuối cùng

| Cohort first active | Size | **M0** | **M1** | **M2** | **M3** |
|---|---:|---:|---:|---:|---:|
| **Jan 2026** | **8** | **100%** | **75%** | **50%** | **50%** |
| **Feb 2026** | **8** | **100%** | **62,5%** | **50%** | **NA — chưa đủ kỳ** |
| **Mar 2026** | **8** | **100%** | **37,5%** | **NA — chưa đủ kỳ** | **NA — chưa đủ kỳ** |

Đây là một **tam giác cohort**: các cohort mới hơn có **ít cột tuổi đã quan sát** hơn. **Một cohort có nhiều NA ở bên phải không đồng nghĩa kém retention.**

### 4.5. Lập bảng count và bảng rate song song

Trong báo cáo thật, nên giữ cả:

**Bảng count:** số người active ở mỗi tuổi (6, 5, 3...), cùng cỡ cohort gốc.

**Bảng rate:** phần trăm tương ứng với cohort size (75%, 62,5%, 37,5%...).

Vì:

- `3/8=37,5%` và `300/800=37,5%` có **cùng tỷ lệ** nhưng uncertainty rất khác.
- Tỷ lệ có thể thay đổi do thay đổi mix user và cách tracking.
- Cần xác định cụ thể `n_c` để so sánh các cohort.

**Không trình bày 37,5% mà giấu đi mẫu số chỉ có 8 người.**

## 5. Retention curve: đọc độ dốc và mẫu số

### 5.1. Trục và điểm đúng

Với **retention curve theo cohort age**:

- **Trục X:** `M0, M1, M2, M3` — **tuổi kể từ first qualified activity**, không phải tháng lịch.
- **Trục Y:** `R(c,k)`, từ **0% đến 100%**.
- Mỗi đường biểu diễn **một cohort**.
- **Chỉ nối các điểm đã trưởng thành**; không kéo đường tới 0 ở tuổi chưa đủ quan sát.

Dữ liệu điểm:

```text
         M0      M1      M2      M3
Jan      100%    75%     50%     50%
Feb      100%    62,5%   50%     NA
Mar      100%    37,5%   NA      NA
```

**Diễn giải mô tả:** March có M1 retention thấp hơn January và February trong **bộ toy**. Không thể đánh giá March ở M2 từ dữ liệu đã chốt.

### 5.2. Độ giảm đầu kỳ không phải lúc nào cũng đều nhau

Với Jan:

\[
100\%\to75\%\to50\%\to50\%.
\]

Mất **25 điểm phần trăm** từ M0→M1, thêm **25 điểm** từ M1→M2 rồi **0 điểm** từ M2→M3 về tỷ lệ exact retention.

Nhưng điều đó **không có nghĩa không có ai rời đi giữa M2 và M3**: J03 rời, J04 quay lại. **Đường retention mô tả tỷ lệ active ở từng tuổi, không phải hành trình liên tục của cùng một tập user.**

### 5.3. Retention curve có thể tăng trở lại không?

**Có, với exact-period retention.** Ví dụ một cohort có 8 người, M1 chỉ 2 người active, M2 có 3 người active vì một số user vắng M1 rồi trở lại. Khi đó:

\[
R(c,1)=2/8=25\%,\quad
R(c,2)=3/8=37{,}5\%.
\]

Đây là **tình huống độc lập**, không thay dữ liệu toy ở mục 3. Đường exact retention có thể đi lên vì **reactivation**. Không phải mọi retention curve đều bắt buộc giảm đơn điệu.

Ngược lại, nếu metric được định nghĩa là **consecutive survival / retention liên tiếp** thì một user đã vắng một kỳ **không được vào lại nhóm survived**, nên đường consecutive retention **không thể tăng theo tuổi** với cùng cohort gốc và cùng dữ liệu đã chốt.

### 5.4. Đừng vẽ chưa đủ dữ liệu thành 0

Nếu biểu đồ tự thay NA bằng 0:

```text
Feb: 100 -> 62,5 -> 50 -> 0    (SAI)
Mar: 100 -> 37,5 -> 0  -> 0    (SAI)
```

Người đọc sẽ thấy một cú “sụp retention” không hề được quan sát. Đúng là **kết thúc đường ở điểm cuối đã trưởng thành**, rồi cập nhật khi kỳ sau kết thúc và dữ liệu đã đủ latency.

### 5.5. Không suy nguyên nhân từ đường

Ngay cả khi January M1 cao hơn March M1:

\[
75\%-37{,}5\%
=\boxed{37{,}5\text{ điểm phần trăm}},
\]

chênh lệch có thể liên quan:

- Khác tỷ trọng user ở nguồn acquisition/market/platform.
- Mùa vụ, lễ, điều kiện thị trường thuê.
- Khác product onboarding hoặc chiến dịch nhưng không được phân ngẫu nhiên.
- Tracking/identity migration.
- Mẫu chỉ **8 người mỗi cohort**, dao động ngẫu nhiên lớn.

**Cohort comparison là phân tích mô tả có cấu trúc.** Để nói thay đổi sản phẩm **gây** cải thiện retention, cần thiết kế nhân quả phù hợp, ví dụ A/B test hợp lệ với cùng exposure và cửa sổ.

## 6. Exact, consecutive, conditional và unbounded retention

### 6.1. Exact-period retention: đã định nghĩa

\[
R_{\mathrm{exact}}(c,k)
=\frac{\#\{i\in C_c:A_{i,c+k}=1\}}{n_c}.
\]

Người vắng M1 rồi quay lại M2 **được tính trong M2**, nhưng không trong M1.

### 6.2. Consecutive retention: chưa từng đứt chuỗi

Nếu câu hỏi là “bao nhiêu người hoạt động **ở mọi tháng liên tiếp kể từ M0 đến Mk**?”:

\[
\boxed{
R_{\mathrm{consecutive}}(c,k)
=\frac{
\#\{i\in C_c:\forall j=0,\dots,k,\ A_{i,c+j}=1\}
}{
n_c
}
}
\]

Với cohort Jan:

- M0: cả 8 → **8/8 = 100%**.
- M1: J01–J06 → **6/8 = 75%**.
- M2: J01,J02,J03 → **3/8 = 37,5%** (**J07 đã vắng M1**, không vào lại).
- M3: J01,J02 → **2/8 = 25%** (**J04 vắng M2**, J07 vắng M1).

Với Feb:

- M0: **8/8 = 100%**.
- M1: **5/8 = 62,5%**.
- M2: chỉ F01,F02 hoạt động liên tiếp → **2/8 = 25%**, dù exact M2 là **4/8 = 50%** nhờ F06/F07 quay lại.

**Consecutive retention ≤ exact retention** ở mọi tuổi cùng cohort; nó **không tăng theo tuổi**. Tên “classic retention” có thể bị dùng khác nhau ở các sản phẩm analytics; khi cần chính xác hãy ghi **định nghĩa điều kiện** thay vì chỉ tên.

### 6.3. Conditional retention: xác suất từ một kỳ sang kỳ sau

Nếu muốn biết trong những người **active ở M(k−1)**, bao nhiêu người **active tiếp ở Mk**:

\[
\boxed{
Q(c,k)
=\frac{
\#\{i\in C_c:A_{i,c+k-1}=1
\land A_{i,c+k}=1\}
}{
\#\{i\in C_c:A_{i,c+k-1}=1\}
}
}
\]

Chỉ tính khi cả hai tuổi **đã quan sát đủ**, và mẫu số kỳ trước **lớn hơn 0**; nếu bằng 0, tỷ lệ **không xác định**, không tự gán 0.

Ví dụ Jan:

- M0→M1: **6/8 = 75%**.
- M1→M2: trong 6 người J01–J06, chỉ J01,J02,J03 active ở M2 → **3/6 = 50%**.
- M2→M3: trong 4 người J01,J02,J03,J07, có J01,J02,J07 active M3 → **3/4 = 75%**.

Feb M1→M2: F01,F02 trong 5 người M1 → **2/5 = 40%**.

**Không nhầm conditional retention Jan M2=3/6 với exact retention M2=4/8.** Hai tỷ lệ trả lời hai câu hỏi khác nhau và có mẫu số khác.

### 6.4. Unbounded retention: có hoạt động tại kỳ `k` hoặc về sau

Một định nghĩa hay gặp:

\[
R_{\mathrm{unbounded}}(c,k;T)
=\frac{
\#\{i\in C_c:\exists j\ge k,\ c+j\le T,\
A_{i,c+j}=1\}
}{
n_c
},
\]

với `T` là **tuổi cuối đã trưởng thành của cohort** trong snapshot.

Đây là **“quay lại ở hoặc sau Mk cho tới cutoff”**, không phải exact-period retention.

Trong cohort Jan và chỉ quan sát đến M3:

- Unbounded từ M3: **4/8 = 50%**, vì chỉ M3 nằm sau/trùng M3.
- Unbounded từ M2: hợp người active M2 hoặc M3 là `\{J01,J02,J03,J04,J07\}` → **5/8 = 62,5%**.
- Unbounded từ M1: hợp người active M1/M2/M3 là `\{J01,J02,J03,J04,J05,J06,J07\}` → **7/8 = 87,5%**.

**Bẫy:** Unbounded M1 của cohort cũ có nhiều tháng để “quay lại bất kỳ lúc nào” hơn cohort mới. Nếu hai cohort có **khác độ dài follow-up**, so unbounded retention một cách máy móc sẽ tạo **time-at-risk bias**. Cần chuẩn hóa **cùng chân trời quan sát** hoặc dùng phương pháp survival/time-to-event phù hợp.

### 6.5. Bảng phân biệt bốn cách đo trên cohort Jan

| Metric | M0 | M1 | M2 | M3 |
|---|---:|---:|---:|---:|
| **Exact** từ cohort gốc | 100% | **75%** | **50%** | **50%** |
| **Consecutive** từ cohort gốc | 100% | **75%** | **37,5%** | **25%** |
| **Conditional** từ kỳ ngay trước | — | **75%** | **50%** | **75%** |
| **Unbounded đến M3** | 100% | **87,5%** | **62,5%** | **50%** |

**Đọc cẩn thận:** Conditional retention M0 không có một “kỳ trước” trong cohort, nên thường để **—**. Unbounded M0=100% là hiển nhiên vì cohort được tạo từ first qualified activity.

## 7. Người dùng quay lại làm sai lệch cách hiểu “churn”

### 7.1. Đếm reactivated bên trong cohort không đổi cohort gốc

Ở cohort Jan:

- J07 active M0, vắng M1, quay lại M2.
- J04 active M0/M1, vắng M2, quay lại M3.

Khi J07 quay lại M2:

- Vẫn thuộc **cohort Jan**.
- Được tính trong **exact retention Jan M2**.
- **Không được tạo cohort mới March**.
- Không được tính trong **consecutive retention Jan M2**.

“Cohort membership” thường được **gán một lần theo anchor** và cố định. “Reactivated” là **trạng thái theo thời gian**, không tự tạo ra một cohort acquisition mới.

### 7.2. Monthly churned không phải churn vĩnh viễn

Nếu người active M1 nhưng không active M2, ta có thể nói họ **không được giữ từ M1 sang M2**. Không được kết luận họ đã:

- Hủy tài khoản.
- Hủy gói trả phí.
- Vĩnh viễn rời sản phẩm.

Chính J04 cho thấy có thể **vắng M2 rồi quay lại M3**. Với sản phẩm thuê bất động sản có chu kỳ nhu cầu dài, khoảng vắng một tháng có thể là hành vi tự nhiên. **Chọn retention horizon phù hợp tần suất sản phẩm** là bước cần thiết trước khi tối ưu.

### 7.3. Có nên chuyển sang weekly hoặc quarterly cohorts?

**Weekly** hữu ích khi sản phẩm có giá trị thường xuyên, user có nhiều cơ hội quay lại mỗi tuần và cần phát hiện sớm vấn đề onboarding.

**Monthly** phù hợp khi chu kỳ dùng ít dày hơn và dữ liệu ngày quá nhiễu; đây là lựa chọn của bài.

**Quarterly** có thể phù hợp với sản phẩm chu kỳ dài, nhưng thường mất độ chi tiết về thời điểm lỗi release và cần thời gian quan sát dài hơn.

Không có một frequency nào luôn đúng. Cần xét:

- Chu kỳ sử dụng thực.
- Mức độ biến động/event volume.
- Độ dài cohort follow-up và tốc độ đưa ra quyết định.
- Kích thước mẫu ở từng cohort.
- Ngữ nghĩa “user có cơ hội thực hiện hành động” trong mỗi kỳ.

**Đổi weekly sang monthly không chỉ đổi đơn vị hiển thị:** người hoạt động một ngày trong tháng có thể retained theo tháng, nhưng vắng nhiều tuần. Phải tạo lại cohort/age theo quy tắc mới.

## 8. So sánh các thế hệ người dùng một cách công bằng

### 8.1. So ở cùng tuổi, không so cùng tháng lịch

Tháng 4 là:

- **M3** của cohort January.
- **M2** của cohort February.
- **M1** của cohort March.

Vì vậy, nếu chỉ so tỷ lệ active tháng 4 của ba cohort rồi nói “cohort nào tốt hơn”, ta đang trộn ba **độ tuổi cohort khác nhau**.

So đúng:

| Tuổi so sánh | Jan 2026 | Feb 2026 | Mar 2026 |
|---|---:|---:|---:|
| **M1** | **75%** | **62,5%** | **37,5%** |
| **M2** | **50%** | **50%** | **NA** |
| **M3** | **50%** | **NA** | **NA** |

**M1:** có thể so cả ba cohort **cùng một độ tuổi**. **M2:** chỉ có thể so Jan với Feb. **M3:** chỉ Jan có dữ liệu nên **không có cặp cohort để so**.

### 8.2. Cỡ cohort và độ bất định

Trong toy, `n_c=8` cho mỗi cohort. Một user tương ứng:

\[
\frac18=\boxed{12{,}5\text{ điểm phần trăm}}.
\]

Nếu March có thêm đúng **một người active M1**, retention của March sẽ đổi từ:

\[
3/8=37{,}5\%
\quad\text{thành}\quad
4/8=50\%.
\]

**Chỉ một người đã làm dịch 12,5 điểm phần trăm.** Do đó:

- Hiển thị **cỡ mẫu thực tế** bên cạnh mỗi đường/ô.
- Không vẽ các đường retention của cohort 8 người như “quy luật mượt” của toàn thị trường.
- Khi so chính thức có thể báo **khoảng tin cậy cho tỷ lệ** (ví dụ Wilson), và **khoảng tin cậy cho chênh lệch**, với phương pháp phù hợp nếu các user độc lập.
- Với các cohort không độc lập, có phân cụm, lựa chọn user hoặc churn do dữ liệu thiếu, phép tính uncertainty cần mô hình/thiết kế tương ứng.

**Khoảng tin cậy hẹp hoặc p-value nhỏ không tự tạo tính nhân quả.** Chênh cohort có thể do thay đổi ai được thu hút vào sản phẩm.

### 8.3. Không tự chọn cohort cũ “đẹp nhất” làm chuẩn

Cohort tháng 1 có M1 cao hơn tháng 3 trong toy nhưng:

- Có thể January thu hút user đến từ referral, còn March từ quảng cáo rộng.
- Người dùng January có thể thuộc một thị trường hoạt động mạnh hơn.
- Chính sách sản phẩm và chất lượng listing có thể đổi.
- Tháng 2 sau cohort January có thể là mùa nhu cầu cao, còn tháng 4 sau cohort March là mùa thấp.

Để hiểu so sánh:

1. Phân nhóm theo các **biến xác định tại/before cohort start**, như acquisition channel, market, platform hoặc phân loại người dùng mới.
2. Kiểm tra sự khác nhau của **cohort mix**.
3. Dùng cùng định nghĩa qualified activity và cùng tuổi `Mk`.
4. Báo raw rate và rate theo **phân tầng/chuẩn hóa** khi cần, ghi rõ trọng số population đích.
5. Không điều chỉnh bằng biến **bị tác động sau khi bắt đầu** nếu đang hỏi tác động của một thay đổi.

**Không có biến phân khúc trong bảng toy 24 người**, nên không tự đưa ra câu chuyện về referral, marketing hoặc chất lượng listing như thể đã quan sát.

### 8.4. Pooled retention theo tuổi: mẫu số phải là cohort đủ điều kiện

Nếu muốn tính retention **gộp các cohort đã đủ tuổi `Mk`**:

\[
\boxed{
R_{\mathrm{pooled}}(k)=
\frac{
\sum_{c\in E_k}\#\{\text{user cohort }c\text{ active tại }Mk\}
}{
\sum_{c\in E_k} n_c
}
}
\]

với `E_k` là tập cohort đã **hoàn thành kỳ `Mk` và đủ dữ liệu**.

Trong toy:

| Tuổi | Cohort đủ điều kiện | Active numerator | Base denominator | Pooled exact retention |
|---|---|---:|---:|---:|
| **M0** | Jan, Feb, Mar | **8+8+8 = 24** | **24** | **100%** |
| **M1** | Jan, Feb, Mar | **6+5+3 = 14** | **24** | **58,33%** |
| **M2** | Jan, Feb | **4+4 = 8** | **16** | **50%** |
| **M3** | Jan | **4** | **8** | **50%** |

**Không lấy `8/24=33,33%` làm M2 pooled rate**: cohort March chưa có M2, nên **8 người March không thuộc mẫu số đủ điều kiện**.

Nếu cohort sizes khác nhau, pooled rate phải **trọng số theo `n_c`**, không lấy trung bình đơn giản tỷ lệ phần trăm của các cohort.

Ví dụ độc lập:

- Cohort A: 2/4 = 50%.
- Cohort B: 90/100 = 90%.

Trung bình không trọng số `(50\%+90\%)/2=70\%` nhưng **pooled user-weighted retention** là:

\[
\frac{2+90}{4+100}
=\frac{92}{104}
\approx\boxed{88{,}46\%}.
\]

Hai kết quả phục vụ **hai estimand khác nhau**: trung bình của một cohort điển hình so với tỷ lệ trong một user gộp có trọng số theo cỡ cohort.

### 8.5. Pooled curve theo tuổi có thể bị composition bias

Trong bảng pooled toy:

- M1 có **3 cohort**.
- M2 chỉ còn **2 cohort**.
- M3 chỉ còn **1 cohort**.

Ngay cả khi từng cohort có retention giảm theo tuổi, pooled curve cũng có thể **tăng** nếu những cohort có retention thấp nhất **chưa đủ tuổi M2/M3 và bị loại khỏi mẫu số**. Không nên đọc đường pooled theo tuổi như một cohort duy nhất với cùng population cố định.

**Hai cách trình bày minh bạch:**

1. Báo **`n` cohort đủ điều kiện** ở từng tuổi và nhấn mạnh composition thay đổi.
2. Dùng **balanced cohort panel**: chỉ lấy những cohort đã đạt tối thiểu một chân trời `H` (ví dụ M2) để so M0–M2 trên cùng cohort set.

Trong toy, balanced panel đến M2 chỉ gồm **Jan và Feb**:

\[
\begin{aligned}
M0 &: 16/16=100\%,\\
M1 &: (6+5)/16=11/16=\boxed{68{,}75\%},\\
M2 &: (4+4)/16=8/16=\boxed{50\%}.
\end{aligned}
\]

Khác **M1 pooled tất cả cohort=14/24≈58,33%**, vì balanced M2 panel **không gồm March**. Cần ghi tên và thành phần cohort trước khi so.

### 8.6. Calendar cohorts và survivor selection

**Cohort table theo first active month** có population là những người **đã từng thực hiện qualified activity**. Người đăng ký nhưng chưa hoạt động **không nằm trong các cohort này**. Vì vậy tỷ lệ giữ chân có thể cao hơn khi dùng signup cohort, chỉ do **điều kiện để được đưa vào cohort** khác nhau.

Nếu muốn đánh giá onboarding/acquisition đầy đủ:

- Tạo cohort theo **signup time**.
- Đo **first activation** trong 7/14/30 ngày sau signup.
- Đo retention sau đó theo **cohort gốc**, đồng thời có thể báo một phân tích riêng trên **activated users**.
- Không so tỷ lệ signup retention với first-active retention rồi kết luận kênh nào tốt hơn nếu mẫu số khác nhau.

### 8.7. Phân biệt “cohort tốt hơn” với “retention cải thiện do release”

Nếu một sản phẩm phát hành feature đúng lúc cohort March bắt đầu, M1 March thấp có thể là:

- Feature làm trải nghiệm kém hơn.
- Feature không liên quan nhưng cohort mix thay đổi.
- Tháng 4 có mùa vụ khác tháng 2/3.
- App version mới thay đổi tên/khả năng ghi nhận event.
- Dao động mẫu của 8 người.

**Muốn nói release gây ra chênh lệch**, phải dùng thiết kế phù hợp như A/B ngẫu nhiên hoặc phương pháp nhân quả khác với giả định nhận diện rõ, và metric tracking đủ tin cậy. **Cohort retention không tự loại bỏ confounding theo thời gian.**

## 9. Bẫy dữ liệu khiến cohort table sai

### 9.1. Thiếu lịch sử làm “người cũ thành người mới”

Nếu bảng sự kiện chỉ còn dữ liệu từ **01/01/2026**, một người đã xem listing vào tháng 12/2025 nhưng quay lại tháng 1/2026 có thể bị gán thành **first-active cohort January**.

Đây là **left-truncation / history coverage**:

\[
\text{first observed in warehouse}
\ne \text{first-ever qualified activity}.
\]

Giải pháp:

- Tái dựng từ nguồn lịch sử đáng tin đã có từ ngày sản phẩm ra mắt, nếu được phép.
- Lưu `first_qualified_event_at` được xác định bằng hệ thống nguồn đáng tin và versioned definition.
- Gắn nhãn **history unknown** hoặc loại riêng cohort thiếu lịch sử theo policy công khai, không gọi họ là “new” như thể đã xác minh.
- Không gán cohort cũ hơn ra ngoài dữ liệu rồi âm thầm giữ họ trong mẫu tính retention của cohort mới.

Trong toy, **đã giả định đủ lịch sử trước tháng 1 cho 24 user**, vì vậy không có người hoạt động cũ bị gán nhầm.

### 9.2. Mẫu chưa đủ thời gian quan sát

**Right censoring ở mức khả năng quan sát kỳ tương lai:** nếu May chưa kết thúc, Feb M3/Mar M2 chưa có đủ cửa sổ để khẳng định người dùng vắng mặt.

Theo chính sách monthly-completed trong bài, các ô ấy là **NA**. Nếu cần đo sớm, có thể:

- Báo **month-to-date** với cùng số ngày ở các cohort và nhãn rõ.
- Dùng phương pháp survival/time-to-event phù hợp nếu sự kiện kết quả là “thời gian đến lần quay lại”, với censoring và giả định được xử lý.
- Dùng nowcasting có dải bất định.

**Không tự điền 0 để hoàn thành bảng nhiệt.** Việc đó tạo ra “churn” giả.

### 9.3. Event time so với ingestion time

Giả sử người dùng xem listing lúc **23:59 30/04 +07**, sự kiện đến ingestion lúc **02/05**:

- Theo **event_at**, hoạt động thuộc **tháng 4**.
- Theo **ingested_at**, message đến tháng **5**.

Nếu gán tháng bằng ingestion time, sự kiện bị đặt nhầm tuổi cohort. Cần:

1. Dùng event-time đã xác minh và timezone nghiệp vụ để tính `activity_month`.
2. Dùng ingestion time để chốt watermark, đo trễ và quyết định có cần backfill.
3. Version dataset/snapshot nếu báo cáo tháng cũ được tính lại khi có event đến trễ.

### 9.4. Tracking drift, bot/test và identity migration

Những lỗi phổ biến:

- Bản app mới đổi `listing_viewed` thành `property_detail_opened` nhưng SQL vẫn chỉ lọc tên cũ.
- Duplicate ID sau login khiến người cũ trở thành một **cohort mới giả**.
- Có người nhiều thiết bị và bị tính thành hai users.
- Bot hoặc test account gửi hàng trăm events.
- Người dùng bị xóa tài khoản hoặc thay đổi consent làm dữ liệu lịch sử không còn đầy đủ.
- Thực thể user/account khác đơn vị người thật, nhưng dashboard vẫn gọi là “unique people”.

**Định nghĩa identity phải phù hợp quyền riêng tư.** Không tự nối hai danh tính thiếu căn cứ chỉ để làm retention tăng; nếu metric là **account retention**, hãy gọi đúng tên.

### 9.5. Định nghĩa cohort và retention phải cùng population

Ví dụ không đúng:

- Cohort theo **người đăng ký**.
- Tử số M1 theo **tổng số sessions**.
- Mẫu số là **người từng mở app**.

Ba đơn vị khác nhau không tạo thành một tỷ lệ retention có nghĩa.

Đúng hơn:

\[
\frac{
\#\text{user thuộc cohort gốc active tại M1}
}{
\#\text{unique user thuộc cohort gốc}
}.
\]

Nếu muốn tính **sessions per retained user**, đó là metric bổ sung (mức độ tương tác), không phải tỷ lệ người dùng retained.

### 9.6. Không loại người bị inactive khỏi mẫu số sau từng tháng

Một lỗi khác là:

```text
January: M0=8 → M1=6 → M2=4
Retention M2 = 4/6 = 66,67%   [SAI cho exact retention từ M0]
```

Với cùng cohort gốc January, **exact M2 = 4/8 = 50%**. Giá trị `4/6` cũng **không phải conditional retention** cho toy January, vì chỉ **3 trong 6 người M1** hoạt động ở M2; **người thứ tư là J07 quay lại**.

**Conditional retention đúng** M1→M2 là **3/6=50%**, không phải `4/6`. Đây là ví dụ cho thấy hai sai lầm khác nhau:

1. Dùng mẫu số của kỳ trước cho **exact retention**.
2. Dùng **tổng active Mk** làm tử số **conditional retention** mà không kiểm tra giao với active M(k−1).

### 9.7. Mẫu số zero hoặc thiếu

Nếu một cohort có **0 user**, tỷ lệ chia cho 0 phải là **NA/undefined**, không phải 0%. Không nên cho cohort chưa trưởng thành vào pooled denominator.

Nếu một cohort có cỡ mẫu **rất nhỏ**, có thể:

- Gộp thành cohort theo quý **khi hợp logic nghiệp vụ**.
- Hiển thị cỡ mẫu và khoảng tin cậy.
- Tránh xếp hạng quá mức theo một vài chấm phần trăm.
- Dùng nguyên tắc minimum-n khi ra quyết định.

**Không thay vì quá ít mẫu mà tự làm trơn các đường và công bố số làm trơn như số đo quan sát** nếu không có ghi chú và mô hình phù hợp.

## 10. SQL PostgreSQL: từ event log tới bảng retention

**SQL dưới là mã minh họa, không chạy trên dữ liệu doanh nghiệp.** Giả sử `product_events` có:

- `canonical_user_id`: account/user ID đã áp một chính sách identity nhất quán.
- `event_name`, `event_at` và `ingested_at` kiểu `TIMESTAMPTZ`.
- `environment`, `is_test` và `is_bot`.
- Dataset đủ lịch sử **trước January 2026** để xác định **first-ever qualified activity**.

Các truy vấn sử dụng cú pháp **PostgreSQL** và cutoff:

- **Event-time cutoff:** `2026-05-01 00:00+07`, chỉ gồm activity trước khi tháng 5 bắt đầu.
- **Ingestion snapshot:** `2026-05-03 00:00+07`, giả định đã đủ độ trễ 48 giờ.
- Cohort anchor: tháng first qualified activity Jan/Feb/Mar.

### 10.1. Audit trước khi phân nhóm

Một vài kiểm tra dữ liệu nguồn:

```sql
SELECT
    event_name,
    environment,
    COUNT(*) AS event_rows,
    COUNT(*) FILTER (
        WHERE canonical_user_id IS NULL
    ) AS rows_without_user_id,
    COUNT(DISTINCT canonical_user_id) AS unique_users
FROM product_events
WHERE event_at <
    TIMESTAMPTZ '2026-05-01 00:00:00+07'
  AND ingested_at <=
    TIMESTAMPTZ '2026-05-03 00:00:00+07'
  AND event_name IN (
      'listing_viewed',
      'landlord_contacted',
      'booking_requested'
  )
GROUP BY event_name, environment
ORDER BY event_name, environment;
```

**Đây là kiểm tra tổng số event rows**, không phải phép tính MAU hay cohort retention. Nếu metadata version đang migrate, cần kiểm tra cả tên canonical tương ứng. Với user ID null, phải đo số bị loại; đừng gán mọi null thành cùng “một người”.

### 10.2. Tạo `active_months` và mốc đầu tiên từ lịch sử

```sql
WITH qualified_event_months AS (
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
          TIMESTAMPTZ '2026-05-01 00:00:00+07'
      AND ingested_at <=
          TIMESTAMPTZ '2026-05-03 00:00:00+07'
),
active_months AS (
    SELECT DISTINCT user_id, activity_month
    FROM qualified_event_months
),
first_active AS (
    SELECT
        user_id,
        MIN(activity_month) AS cohort_month
    FROM active_months
    GROUP BY user_id
)
SELECT
    cohort_month,
    COUNT(*) AS cohort_size
FROM first_active
WHERE cohort_month >= DATE '2026-01-01'
  AND cohort_month < DATE '2026-04-01'
GROUP BY cohort_month
ORDER BY cohort_month;
```

**Nếu nạp đúng dữ liệu toy và các tháng hoạt động tương ứng**, kỳ vọng:

| cohort_month | cohort_size |
|---|---:|
| 2026-01-01 | **8** |
| 2026-02-01 | **8** |
| 2026-03-01 | **8** |

**Điểm dễ sai nhất:** không thêm một bộ lọc `event_at>=2026-01-01` ngay trong `qualified_event_months` rồi tuyên bố mọi user thấy lần đầu trong January là new. Muốn xác định **first-ever**, phải dùng toàn bộ lịch sử đáng tin hoặc bảng mốc first-active đã được quản lý chính xác.

### 10.3. Tạo `cohort × age` đã trưởng thành rồi đo retention

Truy vấn sau **tự chứa trong một câu SQL**. Mỗi user của cohort được nhân với các tuổi `0..3`, nhưng **chỉ giữ tuổi có tháng lịch đã hoàn thành trước May**, sau đó nối lại bảng active user-month bằng **LEFT JOIN**.

```sql
WITH qualified_event_months AS (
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
          TIMESTAMPTZ '2026-05-01 00:00:00+07'
      AND ingested_at <=
          TIMESTAMPTZ '2026-05-03 00:00:00+07'
),
active_months AS (
    SELECT DISTINCT user_id, activity_month
    FROM qualified_event_months
),
first_active AS (
    SELECT
        user_id,
        MIN(activity_month) AS cohort_month
    FROM active_months
    GROUP BY user_id
),
cohort_members AS (
    SELECT user_id, cohort_month
    FROM first_active
    WHERE cohort_month >= DATE '2026-01-01'
      AND cohort_month < DATE '2026-04-01'
),
eligible_user_ages AS (
    SELECT
        c.user_id,
        c.cohort_month,
        age.age_index,
        (
            c.cohort_month
            + age.age_index * INTERVAL '1 month'
        )::date AS activity_month
    FROM cohort_members c
    CROSS JOIN GENERATE_SERIES(0,3) AS age(age_index)
    WHERE (
        c.cohort_month
        + (age.age_index + 1) * INTERVAL '1 month'
    )::date <= DATE '2026-05-01'
),
cohort_age_counts AS (
    SELECT
        e.cohort_month,
        e.age_index,
        COUNT(*) AS eligible_cohort_users,
        COUNT(a.user_id) AS retained_users
    FROM eligible_user_ages e
    LEFT JOIN active_months a
      ON a.user_id = e.user_id
     AND a.activity_month = e.activity_month
    GROUP BY e.cohort_month, e.age_index
)
SELECT
    cohort_month,
    age_index,
    eligible_cohort_users AS cohort_size,
    retained_users,
    retained_users::numeric
      / NULLIF(eligible_cohort_users,0)
      AS exact_retention
FROM cohort_age_counts
ORDER BY cohort_month, age_index;
```

**Kết quả kỳ vọng từ bộ toy:**

| Cohort | Age | Size | Retained | Exact rate |
|---|---:|---:|---:|---:|
| Jan | 0 | 8 | 8 | **1,000** |
| Jan | 1 | 8 | 6 | **0,750** |
| Jan | 2 | 8 | 4 | **0,500** |
| Jan | 3 | 8 | 4 | **0,500** |
| Feb | 0 | 8 | 8 | **1,000** |
| Feb | 1 | 8 | 5 | **0,625** |
| Feb | 2 | 8 | 4 | **0,500** |
| Mar | 0 | 8 | 8 | **1,000** |
| Mar | 1 | 8 | 3 | **0,375** |

**Không có các dòng February/M3, March/M2 hoặc March/M3**. Dashboard pivot cần hiển thị chúng thành **NA** (chưa đủ kỳ) thay vì mặc định 0.

### 10.4. Giải thích hai phép JOIN quan trọng

**`CROSS JOIN GENERATE_SERIES(0,3)`:** tạo bốn tuổi lý thuyết cho mỗi member. Điều kiện `(cohort_month+(age+1) months)<=2026-05-01` loại tuổi mà tháng **chưa kết thúc**, trước khi tính denominator.

**`LEFT JOIN active_months`:** giữ cả người **không có qualified activity** ở tuổi đã đủ kỳ; họ vẫn là thành viên cohort denominator nhưng không tăng retained count.

Nếu dùng **INNER JOIN** thay `LEFT JOIN` rồi `COUNT(*)` làm denominator, chỉ còn các user active và retained rate có thể thành **100% giả ở mọi ô**. Mẫu số phải cố định từ **cohort membership**, không chỉ gồm người quay lại.

### 10.5. Pooled retention với dữ liệu đủ tuổi

Trong cùng câu `WITH` ở mục 10.3, có thể **thay câu `SELECT` cuối** bằng:

```sql
-- Dùng cùng WITH ... cohort_age_counts từ mục 10.3.
SELECT
    age_index,
    SUM(retained_users) AS active_numerator,
    SUM(eligible_cohort_users) AS eligible_denominator,
    SUM(retained_users)::numeric
      / NULLIF(SUM(eligible_cohort_users),0)
      AS pooled_exact_retention
FROM cohort_age_counts
GROUP BY age_index
ORDER BY age_index;
```

Kết quả: **M0=24/24**, **M1=14/24**, **M2=8/16**, **M3=4/8**.

**Đừng dùng `AVG(exact_retention)` để thay phép gộp người có trọng số** nếu cohort sizes khác nhau. `AVG` là trung bình theo cohort, một estimand riêng.

### 10.6. Kiểm tra cặp user–month trùng

Ngay cả khi code sử dụng `DISTINCT`, pipeline nên có một data contract và kiểm tra:

```sql
-- Đây là audit event volume, không phải lỗi nếu một người
-- có nhiều hành động hợp lệ trong cùng tháng.
SELECT
    canonical_user_id AS user_id,
    DATE_TRUNC(
        'month',
        event_at AT TIME ZONE 'Asia/Ho_Chi_Minh'
    )::date AS activity_month,
    COUNT(*) AS qualified_event_rows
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
      TIMESTAMPTZ '2026-05-01 00:00:00+07'
  AND ingested_at <=
      TIMESTAMPTZ '2026-05-03 00:00:00+07'
GROUP BY canonical_user_id, activity_month
HAVING COUNT(*) > 1
ORDER BY qualified_event_rows DESC;
```

**Nhiều qualified events của cùng user trong tháng không nhất thiết là dữ liệu sai.** Chúng chỉ phải được **gộp thành một dòng user–month** khi tính retention theo người dùng. Nếu sự kiện bị phát lặp vì SDK retry, vẫn cần kiểm tra `event_id` và event quality riêng.

## 11. Python/pandas: dựng cohort matrix từ 24 user

Các đoạn dưới dùng **Python 3, pandas, numpy và matplotlib**. Mọi dòng dữ liệu được khai báo trong bài; không cần đọc bất cứ dataset ngoài nào. Chạy đoạn dựng dữ liệu trước khi chạy các đoạn tiếp theo.

### 11.1. Dựng dữ liệu synthetic đúng nguyên bảng

```python
import numpy as np
import pandas as pd

# M0, M1, M2, M3: 1=active, 0=inactive,
# None=tháng CHƯA ĐỦ kỳ theo snapshot.
records = [
    ("J01", "2026-01", 1, 1, 1, 1),
    ("J02", "2026-01", 1, 1, 1, 1),
    ("J03", "2026-01", 1, 1, 1, 0),
    ("J04", "2026-01", 1, 1, 0, 1),
    ("J05", "2026-01", 1, 1, 0, 0),
    ("J06", "2026-01", 1, 1, 0, 0),
    ("J07", "2026-01", 1, 0, 1, 1),
    ("J08", "2026-01", 1, 0, 0, 0),
    ("F01", "2026-02", 1, 1, 1, None),
    ("F02", "2026-02", 1, 1, 1, None),
    ("F03", "2026-02", 1, 1, 0, None),
    ("F04", "2026-02", 1, 1, 0, None),
    ("F05", "2026-02", 1, 1, 0, None),
    ("F06", "2026-02", 1, 0, 1, None),
    ("F07", "2026-02", 1, 0, 1, None),
    ("F08", "2026-02", 1, 0, 0, None),
    ("M01", "2026-03", 1, 1, None, None),
    ("M02", "2026-03", 1, 1, None, None),
    ("M03", "2026-03", 1, 1, None, None),
    ("M04", "2026-03", 1, 0, None, None),
    ("M05", "2026-03", 1, 0, None, None),
    ("M06", "2026-03", 1, 0, None, None),
    ("M07", "2026-03", 1, 0, None, None),
    ("M08", "2026-03", 1, 0, None, None),
]

ages = ["M0", "M1", "M2", "M3"]
df = pd.DataFrame(
    records,
    columns=["user_id", "cohort_month", *ages],
)
df[ages] = df[ages].astype("Int64")  # Nullable integers.

assert len(df) == 24
assert df["user_id"].is_unique
assert df.groupby("cohort_month").size().to_dict() == {
    "2026-01": 8,
    "2026-02": 8,
    "2026-03": 8,
}
assert df["M0"].eq(1).all()
assert df[ages].stack().isin([0, 1]).all()

print(df)
```

**Vì sao dùng `Int64` có thể chứa NA thay cho tự điền 0?** Tháng Feb M3 và Mar M2/M3 **chưa quan sát đủ**. Nếu làm `fillna(0)`, chúng trở thành **người không quay lại**, làm retention sai. Khi dùng SQL/CSV, cũng cần một **cohort-age maturity mask** chứ không chỉ dựa vào null trong cột.

### 11.2. Xác minh maturity theo tháng thực

```python
# Reporting cutoff: các tháng < May/2026 đã hoàn chỉnh.
first_unobserved_month = pd.Period("2026-05", freq="M")

for _, row in df.iterrows():
    anchor = pd.Period(
        row["cohort_month"], freq="M"
    )
    for age, col in enumerate(ages):
        target_month = anchor + age
        is_mature = target_month < first_unobserved_month

        if is_mature:
            assert pd.notna(row[col])
            assert row[col] in (0, 1)
        else:
            assert pd.isna(row[col])

assert df.loc[
    df["cohort_month"].eq("2026-02"), "M3"
].isna().all()
assert df.loc[
    df["cohort_month"].eq("2026-03"), ["M2", "M3"]
].isna().all().all()

print("Maturity mask verified")
```

**Một quy tắc QA sản xuất:** nếu một cohort chỉ có một số user M2 bị null trong khi các user khác M2 có 0/1, phải kiểm tra **missing instrumentation, identity hoặc follow-up**. Trong toy, maturity là thuộc tính **cohort × age**, nên toàn bộ user của cohort cùng được quan sát hoặc cùng NA ở tuổi đó.

### 11.3. Tính bảng count và retention rate

```python
count_rows = []
rate_rows = []

for cohort, group in df.groupby(
    "cohort_month", sort=True
):
    size = len(group)
    count_result = {"cohort_month": cohort, "size": size}
    rate_result = {"cohort_month": cohort, "size": size}

    for col in ages:
        v = group[col]
        if v.isna().all():
            count_result[col] = np.nan
            rate_result[col] = np.nan
        else:
            if not v.notna().all():
                raise ValueError(
                    f"Partial maturity: {cohort}/{col}"
                )
            active_n = int(v.sum())
            count_result[col] = active_n
            rate_result[col] = active_n/size

    count_rows.append(count_result)
    rate_rows.append(rate_result)

count_table = pd.DataFrame(
    count_rows
).set_index("cohort_month")
rate_table = pd.DataFrame(
    rate_rows
).set_index("cohort_month")

assert count_table.loc[
    "2026-01", ages
].tolist() == [8, 6, 4, 4]
assert count_table.loc[
    "2026-02", ["M0", "M1", "M2"]
].tolist() == [8, 5, 4]
assert count_table.loc[
    "2026-03", ["M0", "M1"]
].tolist() == [8, 3]

assert np.isclose(
    rate_table.loc["2026-01", "M1"], .75
)
assert np.isclose(
    rate_table.loc["2026-02", "M1"], .625
)
assert np.isclose(
    rate_table.loc["2026-03", "M1"], .375
)
assert np.isclose(
    rate_table.loc["2026-01", "M3"], .50
)
assert pd.isna(
    rate_table.loc["2026-02", "M3"]
)
assert pd.isna(
    rate_table.loc["2026-03", "M2"]
)
assert pd.isna(
    rate_table.loc["2026-03", "M3"]
)

print("COUNTS")
print(count_table)
print("RATES (%)")
print(rate_table[ages].mul(100).round(2))
```

**Đừng dùng `mean()` trên cả cột `M2` của user-level table mà không hiểu population.** Vì NA không được tính, Pandas có thể trả đúng `8/16` cho toy này, nhưng cách làm khó audit khi có **null do ingestion** trong tháng đã trưởng thành. Tốt hơn là **kiểm tra maturity mask và hiện denominator rõ ràng**.

### 11.4. Pooled retention có trọng số theo cohort size

```python
pooled = []

for col in ages:
    eligible = count_table.loc[
        count_table[col].notna()
    ]
    numerator = int(eligible[col].sum())
    denominator = int(eligible["size"].sum())
    rate = (
        numerator/denominator
        if denominator > 0 else np.nan
    )
    pooled.append({
        "age": col,
        "eligible_cohorts": len(eligible),
        "active_n": numerator,
        "cohort_base_n": denominator,
        "pooled_rate": rate,
    })

pooled_table = pd.DataFrame(pooled).set_index("age")

assert pooled_table["active_n"].tolist() == [
    24, 14, 8, 4
]
assert pooled_table["cohort_base_n"].tolist() == [
    24, 24, 16, 8
]
assert np.allclose(
    pooled_table["pooled_rate"].to_numpy(),
    [1, 14/24, 1/2, 1/2],
)

print(pooled_table)
```

**M2 pooled = 8/16 = 50%**, không phải 8/24. **M3 pooled chỉ dựa trên cohort January**. Khi báo đường pooled, bắt buộc ghi `eligible_cohorts` và `cohort_base_n` theo từng tuổi.

### 11.5. Balanced cohort panel tới M2

Nếu muốn một đường gộp **trên cùng hai cohort** Jan và Feb từ M0 tới M2:

```python
eligible_to_m2 = count_table.loc[
    count_table["M2"].notna()
]

balanced_n = int(
    eligible_to_m2["size"].sum()
)
balanced_curve = (
    eligible_to_m2[["M0", "M1", "M2"]]
    .sum(axis=0)/balanced_n
)

assert balanced_n == 16
assert np.allclose(
    balanced_curve.to_numpy(),
    [1, 11/16, 8/16],
)

print({
    "balanced_cohorts":
        eligible_to_m2.index.tolist(),
    "balanced_base_n": balanced_n,
    "balanced_M1": float(balanced_curve["M1"]),
    "balanced_M2": float(balanced_curve["M2"]),
})
```

**Balanced M1 = 11/16 = 68,75%**, khác pooled M1 **14/24 ≈ 58,33%**. Hai tỷ lệ không mâu thuẫn; chúng **đo trên hai tập cohort khác nhau**.

### 11.6. Exact, consecutive, conditional và unbounded bằng code

```python
jan = df.loc[
    df["cohort_month"].eq("2026-01")
].copy()
feb = df.loc[
    df["cohort_month"].eq("2026-02")
].copy()

def exact_rates(group, columns):
    """Exact retention from fixed cohort denominator."""
    n = len(group)
    return {
        col: float(group[col].eq(1).sum()/n)
        for col in columns
    }

def consecutive_rates(group, columns):
    """Active in every month M0..Mk."""
    n = len(group)
    return {
        col: float(
            group[columns[:k+1]].eq(1)
            .all(axis=1).sum()/n
        )
        for k, col in enumerate(columns)
    }

def conditional_rates(group, columns):
    """P(active at Mk | active at M(k-1))."""
    result = {}
    for k in range(1, len(columns)):
        prev = group[columns[k-1]].eq(1)
        current = group[columns[k]].eq(1)
        denominator = int(prev.sum())
        numerator = int((prev & current).sum())
        result[columns[k]] = (
            numerator/denominator
            if denominator > 0 else np.nan
        )
    return result

def unbounded_rates(group, columns):
    """Any activity at or after age k through final observed age."""
    n = len(group)
    return {
        col: float(
            group[columns[k:]].eq(1)
            .any(axis=1).sum()/n
        )
        for k, col in enumerate(columns)
    }

jan_exact = exact_rates(jan, ages)
jan_consecutive = consecutive_rates(jan, ages)
jan_conditional = conditional_rates(jan, ages)
jan_unbounded = unbounded_rates(jan, ages)

assert np.allclose(
    list(jan_exact.values()),
    [1, .75, .50, .50],
)
assert np.allclose(
    list(jan_consecutive.values()),
    [1, .75, .375, .25],
)
assert np.allclose(
    list(jan_conditional.values()),
    [.75, .50, .75],
)
assert np.allclose(
    list(jan_unbounded.values()),
    [1, .875, .625, .50],
)

feb_consecutive_m2 = consecutive_rates(
    feb, ["M0", "M1", "M2"]
)
feb_conditional_m2 = conditional_rates(
    feb, ["M0", "M1", "M2"]
)
assert np.isclose(feb_consecutive_m2["M2"], .25)
assert np.isclose(feb_conditional_m2["M2"], 2/5)

print({
    "Jan exact": jan_exact,
    "Jan consecutive": jan_consecutive,
    "Jan conditional": jan_conditional,
    "Jan unbounded": jan_unbounded,
    "Feb consecutive M2": feb_consecutive_m2["M2"],
    "Feb conditional M2": feb_conditional_m2["M2"],
})
```

**Giới hạn của các hàm ví dụ:** Chúng nhận một danh sách `columns` **đã trưởng thành hoàn toàn**. Không truyền `["M0","M1","M2","M3"]` của February hoặc March mà chưa lọc tuổi NA, vì `pd.NA` khác với 0 và có thể khiến cách tính bị hiểu sai. Với production, hãy xây bảng maturity riêng và kiểm tra mọi tháng bắt buộc trước khi tính.

### 11.7. Kiểm tra các trường hợp quay lại sau gap

```python
def active_ids(group, age):
    return set(group.loc[
        group[age].eq(1), "user_id"
    ])

jan_m1 = active_ids(jan, "M1")
jan_m2 = active_ids(jan, "M2")
jan_m3 = active_ids(jan, "M3")
feb_m1 = active_ids(feb, "M1")
feb_m2 = active_ids(feb, "M2")

assert jan_m1 == {
    "J01", "J02", "J03", "J04", "J05", "J06"
}
assert jan_m2 == {"J01", "J02", "J03", "J07"}
assert jan_m3 == {"J01", "J02", "J04", "J07"}

# Returners at M2 after M1 inactivity:
assert jan_m2 - jan_m1 == {"J07"}
assert feb_m2 - feb_m1 == {"F06", "F07"}

# Returners at M3 after M2 inactivity:
assert jan_m3 - jan_m2 == {"J04"}

assert jan_m1 & jan_m2 == {"J01", "J02", "J03"}
assert jan_m2 & jan_m3 == {"J01", "J02", "J07"}

print("Jan M2 return after M1 gap:", jan_m2-jan_m1)
print("Jan M3 return after M2 gap:", jan_m3-jan_m2)
print("Feb M2 return after M1 gap:", feb_m2-feb_m1)
```

**J07 không chuyển cohort từ Jan sang Mar.** Khi quay lại M2, người đó vẫn đóng góp cho **exact Jan M2 retention**, nhưng không đóng góp cho **consecutive Jan M2 retention**.

## 12. Vẽ heatmap và retention curve bằng Python

### 12.1. Heatmap có ô NA thật sự trống

```python
import matplotlib.pyplot as plt

heat = rate_table[ages].to_numpy(dtype=float)
masked = np.ma.masked_invalid(heat)

fig, ax = plt.subplots(figsize=(8, 4.5))
im = ax.imshow(
    masked,
    aspect="auto",
    vmin=0,
    vmax=1,
)

ax.set_xticks(range(len(ages)))
ax.set_xticklabels(ages)
ax.set_yticks(range(len(rate_table.index)))
ax.set_yticklabels(rate_table.index.tolist())
ax.set(
    xlabel="Tuổi cohort kể từ first active",
    ylabel="First-active cohort",
    title="Exact retention — ô NA chưa đủ kỳ",
)

for i in range(heat.shape[0]):
    for j in range(heat.shape[1]):
        value = heat[i, j]
        label = (
            f"{100*value:.1f}%"
            if np.isfinite(value) else "NA"
        )
        ax.text(
            j, i, label,
            ha="center", va="center"
        )

fig.colorbar(im, ax=ax, label="Tỷ lệ giữ chân từ 0 đến 1")
plt.tight_layout()
plt.show()
```

**Ô NA được gắn nhãn “NA”**, chứ không thay bằng số 0 để tô màu. Hãy hiển thị **cohort size=8** ở nhãn hoặc bảng đi kèm, vì màu đậm ở cohort 8 người có uncertainty khác cohort 80.000 người.

### 12.2. Retention curve chỉ nối các tuổi quan sát

```python
fig, ax = plt.subplots(figsize=(9, 4.5))

for cohort, row in rate_table[ages].iterrows():
    values = row.to_numpy(dtype=float)
    observed = np.isfinite(values)
    x = np.arange(len(ages))[observed]
    y_pct = 100*values[observed]

    ax.plot(
        x, y_pct, marker="o",
        label=f"{cohort} (n=8)"
    )

ax.set_xticks(range(len(ages)))
ax.set_xticklabels(ages)
ax.set_ylim(0, 105)
ax.set(
    xlabel="Tháng kể từ qualified activity đầu tiên",
    ylabel="Exact-period retention (%)",
    title="Retention curve theo tuổi cohort",
)
ax.legend(title="Cohort")
ax.grid(axis="y", alpha=.3)
plt.tight_layout()
plt.show()
```

Đường February kết thúc ở **M2**, March kết thúc ở **M1**. **Không vẽ tiếp về 0%**. Nếu vẽ từng tháng lịch thay vì tuổi cohort, sẽ không thể so công bằng các thế hệ ở cùng giai đoạn đời sống.

### 12.3. Biểu đồ pooled với mẫu số thay đổi

```python
fig, ax = plt.subplots(figsize=(8, 4.5))

ax.plot(
    range(len(pooled_table)),
    pooled_table["pooled_rate"].to_numpy()*100,
    marker="o",
)

for k, row in enumerate(
    pooled_table.itertuples()
):
    ax.annotate(
        (
            f"{row.active_n}/{row.cohort_base_n}\n"
            f"{row.eligible_cohorts} cohort(s)"
        ),
        (k, 100*row.pooled_rate),
        textcoords="offset points",
        xytext=(0, 10),
        ha="center",
    )

ax.set_xticks(range(len(ages)))
ax.set_xticklabels(ages)
ax.set_ylim(0, 115)
ax.set(
    xlabel="Tuổi cohort",
    ylabel="Pooled exact retention (%)",
    title="Pooled rate: cohort đủ kỳ thay đổi theo tuổi",
)
plt.tight_layout()
plt.show()
```

M1 dựa trên **24 người**, M2 dựa trên **16**, M3 dựa trên **8**. Việc thêm chú thích `num/den` dưới đường pooled là cần thiết để tránh hiểu sai nó là hành trình của cùng 24 người.

### 12.4. Một khoảng tin cậy minh họa cho tỷ lệ cohort nhỏ

Với user độc lập được xem như những phép thử Bernoulli theo định nghĩa tại một tuổi, có thể dùng **Wilson score interval** để thấy uncertainty của `x/n`:

```python
from math import sqrt

def wilson_interval(success, n, z=1.96):
    if n <= 0 or not (0 <= success <= n):
        raise ValueError("Invalid successes or denominator")
    p = success/n
    z2 = z*z
    denominator = 1+z2/n
    center = (p + z2/(2*n))/denominator
    half = (
        z/denominator
        * sqrt(p*(1-p)/n + z2/(4*n*n))
    )
    return max(0,center-half), min(1,center+half)

jan_m1_ci = wilson_interval(6,8)
mar_m1_ci = wilson_interval(3,8)

assert jan_m1_ci[0] < .75 < jan_m1_ci[1]
assert mar_m1_ci[0] < .375 < mar_m1_ci[1]

print({
    "Jan M1 6/8 Wilson ~95%": jan_m1_ci,
    "Mar M1 3/8 Wilson ~95%": mar_m1_ci,
})
```

**Wilson interval không tự giải quyết selection bias, seasonality, identity hoặc việc cohort có độc lập hay không.** Đây chỉ là xấp xỉ bất định lấy mẫu cho một tỷ lệ trong các giả định phù hợp. Muốn so hai cohort phải có phương pháp interval/test **cho chênh lệch**, và với thiết kế không ngẫu nhiên vẫn chỉ là bằng chứng mô tả, không phải tác động nhân quả của feature/release.

## 13. Python: tái dựng cohort từ event log, không chỉ dùng bảng có sẵn

Các đoạn trên bắt đầu từ bảng user-level đã biết cohort. Trong pipeline thực tế, cần **dựng cohort từ qualified event history**.

Để học cách làm này, ta chuyển **chính bảng 24 user** thành event log giả định:

- Với mỗi ô `Mk=1`, tạo **một `listing_viewed`** ngày 15 của tháng tương ứng.
- Thêm **một `listing_viewed` thứ hai** cho J01 ở February, để chứng minh nhiều event/user-month không làm retention tăng.
- Thêm một `push_received` cho J08 ở March và một `app_opened` cho M04 ở April; hai event **không đủ điều kiện**.
- Không tạo event cho ô `Mk=0`, **không tạo event** cho ô `Mk=NA`.
- Giả định các user không có qualified event **trước M0**.

Theo bảng `3`:

\[
\text{Qualified user-months}
=24(M0)+14(M1)+8(M2)+4(M3)
=\boxed{50}.
\]

Có thêm một qualified event trùng user-month và hai passive events, nên event log mô phỏng có **53 raw rows**, trong đó **51 qualified event rows**, tạo thành **50 distinct user-months**.

### 13.1. Sinh event log từ bảng toy

```python
raw_events = []

def emit(user_id, month, event_name):
    raw_events.append({
        "user_id": user_id,
        "event_name": event_name,
        "event_time_local": f"{month}-15T10:00:00+07:00",
    })

for _, row in df.iterrows():
    anchor = pd.Period(row["cohort_month"], freq="M")
    for k, col in enumerate(ages):
        if pd.notna(row[col]) and row[col] == 1:
            emit(
                row["user_id"],
                str(anchor + k),
                "listing_viewed",
            )

emit("J01", "2026-02", "listing_viewed")
emit("J08", "2026-03", "push_received")
emit("M04", "2026-04", "app_opened")

events = pd.DataFrame(raw_events)
events["event_at"] = pd.to_datetime(
    events["event_time_local"], utc=True
)
events["activity_month"] = (
    events["event_at"]
    .dt.tz_convert("Asia/Ho_Chi_Minh")
    .dt.strftime("%Y-%m")
)

qualified = {
    "listing_viewed",
    "landlord_contacted",
    "booking_requested",
}
qualified_events = events.loc[
    events["event_name"].isin(qualified)
].copy()

user_months = (
    qualified_events[["user_id", "activity_month"]]
    .drop_duplicates()
    .sort_values(["user_id", "activity_month"])
    .reset_index(drop=True)
)

assert len(events) == 53
assert len(qualified_events) == 51
assert len(user_months) == 50
assert not user_months.duplicated(
    ["user_id", "activity_month"]
).any()
assert user_months["user_id"].nunique() == 24

print({
    "raw_event_rows": len(events),
    "qualified_event_rows": len(qualified_events),
    "unique_qualified_user_months": len(user_months),
})
```

**Không đếm `push_received` của J08 ở March như reactivation**, và không đếm `app_opened` của M04 ở April là retained. Một **event whitelist ổn định** quyết định cohort và retention.

### 13.2. Xác định first active month từ lịch sử sự kiện

```python
user_months["cohort_month"] = (
    user_months.groupby("user_id")[
        "activity_month"
    ].transform("min")
)

# Tháng được mã hóa bằng year*12 + month để tính age.
def month_number(series):
    return (
        series.str.slice(0,4).astype(int)*12
        + series.str.slice(5,7).astype(int)
    )

user_months["age_index"] = (
    month_number(user_months["activity_month"])
    - month_number(user_months["cohort_month"])
)

assert (user_months["age_index"] >= 0).all()
assert (user_months["age_index"] <= 3).all()

cohort_members = (
    user_months[["user_id", "cohort_month"]]
    .drop_duplicates()
)
assert len(cohort_members) == 24

expected_members = df[
    ["user_id", "cohort_month"]
].sort_values("user_id").reset_index(drop=True)
actual_members = cohort_members.sort_values(
    "user_id"
).reset_index(drop=True)

pd.testing.assert_frame_equal(
    actual_members, expected_members
)

observed_counts = (
    user_months.groupby(["cohort_month", "age_index"])
    ["user_id"].nunique()
    .unstack(fill_value=0)
)

assert observed_counts.loc["2026-01"].tolist() == [
    8, 6, 4, 4
]
assert observed_counts.loc["2026-02", [0,1,2]].tolist() == [
    8, 5, 4
]
assert observed_counts.loc["2026-03", [0,1]].tolist() == [
    8, 3
]

print(observed_counts)
```

**Cảnh báo về `fill_value=0` trong `unstack`:** Nó **chỉ tạo bảng raw observed counts**, nên có thể hiển thị 0 ở April/May chưa được quan sát nếu không kết hợp maturity. **Không xuất bảng này thẳng thành cohort retention table**. Hãy tạo **cohort-age grid với điều kiện trưởng thành** (như SQL mục 10.3 hoặc Python mục 11.2) rồi mới gắn NA phù hợp.

### 13.3. Tính lại count bằng cohort-age grid đã trưởng thành

```python
rebuilt_rows = []

for cohort, members in cohort_members.groupby(
    "cohort_month"
):
    base_n = len(members)
    anchor = pd.Period(cohort, freq="M")

    for age in range(4):
        target = anchor + age

        if target >= first_unobserved_month:
            rebuilt_rows.append({
                "cohort_month": cohort,
                "age": f"M{age}",
                "base_n": base_n,
                "retained_n": np.nan,
                "exact_retention": np.nan,
                "matured": False,
            })
            continue

        ids_at_target = set(user_months.loc[
            user_months["activity_month"].eq(
                str(target)
            ),
            "user_id",
        ])
        members_set = set(members["user_id"])
        retained_n = len(ids_at_target & members_set)

        rebuilt_rows.append({
            "cohort_month": cohort,
            "age": f"M{age}",
            "base_n": base_n,
            "retained_n": retained_n,
            "exact_retention": retained_n/base_n,
            "matured": True,
        })

rebuilt = pd.DataFrame(rebuilt_rows)
rebuild_matrix = rebuilt.pivot(
    index="cohort_month",
    columns="age",
    values="exact_retention",
).reindex(
    index=["2026-01", "2026-02", "2026-03"],
    columns=ages,
)

assert np.allclose(
    rebuild_matrix.to_numpy(dtype=float),
    rate_table[ages].to_numpy(dtype=float),
    equal_nan=True,
)

assert rebuilt.groupby(
    "cohort_month"
)["matured"].sum().to_dict() == {
    "2026-01": 4,
    "2026-02": 3,
    "2026-03": 2,
}

print(rebuild_matrix.mul(100).round(2))
```

**Đây là một triển khai chậm nhưng dễ kiểm tra** cho bộ 24 user. Với hệ thống lớn, nên dùng SQL/warehouse pre-aggregation và bảng cohort-membership/materialized user-months có versioning rõ ràng thay vì lặp lọc từng tập user trong Python.

## 14. R base: tính ma trận và đường retention

Ví dụ R sau là **base R**, không cần package bổ sung. Chạy theo thứ tự trong từng mục. Dữ liệu và phép kiểm tra phải tương ứng chính xác với 24 người đã công bố.

### 14.1. Dựng bảng 24 user trong R

```r
users <- data.frame(
  user_id=c(
    sprintf("J%02d",1:8),
    sprintf("F%02d",1:8),
    sprintf("M%02d",1:8)
  ),
  cohort_month=rep(
    c("2026-01","2026-02","2026-03"),
    each=8
  ),
  M0=rep(1L,24),
  M1=c(
    1,1,1,1,1,1,0,0,
    1,1,1,1,1,0,0,0,
    1,1,1,0,0,0,0,0
  ),
  M2=c(
    1,1,1,0,0,0,1,0,
    1,1,0,0,0,1,1,0,
    rep(NA_integer_,8)
  ),
  M3=c(
    1,1,0,1,0,0,1,0,
    rep(NA_integer_,16)
  ),
  stringsAsFactors=FALSE
)

ages <- c("M0","M1","M2","M3")

stopifnot(
  nrow(users)==24L,
  !anyDuplicated(users$user_id),
  identical(as.integer(table(users$cohort_month)),
            c(8L,8L,8L)),
  all(users$M0==1L),
  all(is.na(users$M3[
    users$cohort_month!="2026-01"
  ])),
  all(is.na(users$M2[
    users$cohort_month=="2026-03"
  ]))
)

print(users)
```

### 14.2. Tạo count matrix và rate matrix

```r
cohort_names <- sort(unique(users$cohort_month))
cohort_sizes <- as.numeric(
  table(users$cohort_month)[cohort_names]
)

counts <- matrix(
  NA_real_, nrow=length(cohort_names), ncol=4,
  dimnames=list(cohort_names,ages)
)

for (cohort in cohort_names) {
  members <- users[
    users$cohort_month==cohort,,drop=FALSE
  ]

  for (age in ages) {
    values <- members[[age]]
    if (all(is.na(values))) {
      next  # Chưa trưởng thành: giữ NA.
    }
    if (anyNA(values)) {
      stop(paste("Partial maturity",cohort,age))
    }
    counts[cohort,age] <- sum(values)
  }
}

rates <- sweep(counts,1,cohort_sizes,FUN="/")

stopifnot(
  identical(as.numeric(counts["2026-01",]),
            c(8,6,4,4)),
  identical(as.numeric(counts["2026-02",1:3]),
            c(8,5,4)),
  identical(as.numeric(counts["2026-03",1:2]),
            c(8,3)),
  is.na(counts["2026-02","M3"]),
  is.na(counts["2026-03","M2"]),
  is.na(counts["2026-03","M3"]),
  isTRUE(all.equal(rates["2026-01","M1"],.75)),
  isTRUE(all.equal(rates["2026-02","M1"],.625)),
  isTRUE(all.equal(rates["2026-03","M1"],.375))
)

print("Counts:")
print(counts)
print("Retention rate (%):")
print(round(100*rates,2))
```

**Cần giữ NA trong R.** Nếu gọi `replace(is.na(counts),0)` để chuẩn bị heatmap, February M3 và March M2/M3 sẽ bị báo “0% giữ chân” dù chưa đủ kỳ quan sát.

### 14.3. Pooled và balanced retention trong R

```r
pooled_rate <- setNames(
  rep(NA_real_,length(ages)), ages
)
pooled_numerator <- pooled_denominator <-
  setNames(rep(0,length(ages)),ages)

for (age in ages) {
  eligible <- !is.na(counts[,age])
  numerator <- sum(counts[eligible,age])
  denominator <- sum(cohort_sizes[eligible])

  pooled_numerator[age] <- numerator
  pooled_denominator[age] <- denominator
  pooled_rate[age] <- if (
    denominator > 0
  ) numerator/denominator else NA_real_
}

stopifnot(
  identical(as.numeric(pooled_numerator),
            c(24,14,8,4)),
  identical(as.numeric(pooled_denominator),
            c(24,24,16,8)),
  isTRUE(all.equal(as.numeric(pooled_rate),
                   c(1,14/24,.5,.5)))
)

balanced <- counts[
  !is.na(counts[,"M2"]),
  c("M0","M1","M2"),drop=FALSE
]
balanced_base <- sum(
  cohort_sizes[!is.na(counts[,"M2"])]
)
balanced_rate <- colSums(balanced)/balanced_base

stopifnot(
  balanced_base==16,
  isTRUE(all.equal(as.numeric(balanced_rate),
                   c(1,11/16,8/16)))
)

print(data.frame(
  age=ages,
  numerator=pooled_numerator,
  denominator=pooled_denominator,
  pooled_retention=pooled_rate
))
print(balanced_rate)
```

**Không so hai đường gộp mà bỏ qua population:** pooled M1 toàn bộ là **14/24**, còn balanced M1 trên Jan/Feb là **11/16**.

### 14.4. Exact, consecutive và conditional trên cohort January

```r
jan <- users[
  users$cohort_month=="2026-01",
  ,drop=FALSE
]
feb <- users[
  users$cohort_month=="2026-02",
  ,drop=FALSE
]

exact_jan <- colSums(jan[,ages,drop=FALSE])/nrow(jan)

consecutive_jan <- sapply(
  seq_along(ages),
  function(k) {
    sum(
      rowSums(jan[,ages[seq_len(k)],drop=FALSE])==k
    )/nrow(jan)
  }
)
names(consecutive_jan) <- ages

conditional_jan <- sapply(2:4,function(k) {
  prev <- jan[[ages[k-1L]]]==1L
  curr <- jan[[ages[k]]]==1L
  denominator <- sum(prev)
  if (denominator==0L) return(NA_real_)
  sum(prev & curr)/denominator
})
names(conditional_jan) <- ages[2:4]

unbounded_jan <- sapply(
  seq_along(ages),
  function(k) {
    any_from_k <- rowSums(
      jan[,ages[k:4],drop=FALSE]
    )>0
    sum(any_from_k)/nrow(jan)
  }
)
names(unbounded_jan) <- ages

stopifnot(
  isTRUE(all.equal(as.numeric(exact_jan),
                   c(1,.75,.5,.5))),
  isTRUE(all.equal(as.numeric(consecutive_jan),
                   c(1,.75,.375,.25))),
  isTRUE(all.equal(as.numeric(conditional_jan),
                   c(.75,.5,.75))),
  isTRUE(all.equal(as.numeric(unbounded_jan),
                   c(1,.875,.625,.5)))
)

# February consecutive đến M2.
feb_consecutive_m2 <- sum(
  rowSums(feb[,c("M0","M1","M2")])==3
)/nrow(feb)
stopifnot(isTRUE(all.equal(feb_consecutive_m2,.25)))

print(list(
  exact=exact_jan,
  consecutive=consecutive_jan,
  conditional=conditional_jan,
  unbounded=unbounded_jan,
  feb_consecutive_m2=feb_consecutive_m2
))
```

**Các hàm trên chỉ nhận các cột tháng đã trưởng thành của cohort.** Không chạy `rowSums` trên `M2/M3` của March rồi mặc định `na.rm=TRUE` cho đó là người inactive; kết quả sẽ thay sai ngữ nghĩa.

### 14.5. Vẽ heatmap và retention curve trong base R

```r
# Ma trận giữ NA; image() không tô NA.
z <- t(rates[nrow(rates):1,,drop=FALSE])
image(
  x=seq_along(ages),
  y=seq_along(cohort_names),
  z=z,
  xlab="Tuổi cohort",
  ylab="Cohort",
  main="Exact-period retention (NA chưa đủ kỳ)",
  axes=FALSE,
  zlim=c(0,1)
)
axis(1,at=seq_along(ages),labels=ages)
axis(2,at=seq_along(cohort_names),
     labels=rev(cohort_names))

# Đường retention: chỉ vẽ các tuổi có quan sát.
plot(
  NA, xlim=c(0,3), ylim=c(0,1),
  xlab="Tháng kể từ first active",
  ylab="Exact-period retention",
  xaxt="n",
  main="Retention curve theo tuổi cohort"
)
axis(1,at=0:3,labels=ages)

for (i in seq_along(cohort_names)) {
  y <- as.numeric(rates[i,])
  observed <- which(!is.na(y))
  lines(
    x=observed-1L,
    y=y[observed],
    type="b",pch=i,lty=i
  )
}
legend(
  "topright",legend=cohort_names,
  pch=seq_along(cohort_names),
  lty=seq_along(cohort_names),
  bty="n"
)
```

**Ghi chú về phần heatmap R:** `image()` yêu cầu số chiều `z` khớp số điểm trục; đoạn mã tạo ma trận xoay/đảo dòng để hiển thị cohort và tuổi. Nếu thư viện hiển thị chiều khác với mong đợi, luôn đối chiếu **các giá trị count/rate đã được assert** trước khi diễn giải màu. **NA không được đọc là 0**.

## 15. Từ cohort table đến báo cáo sản phẩm

### 15.1. Một dashboard nên có ít nhất ba lớp thông tin

**Lớp 1 — Phân bố population:**

- Tên cohort và mốc anchor.
- **Cỡ cohort gốc** và số user đủ điều kiện.
- Những cohort đã hoàn tất tuổi `M1/M2/M3`.
- Tỷ trọng acquisition channel, market, platform và phiên bản app nếu dữ liệu cho phép.

**Lớp 2 — Retention:**

- Ma trận **count** và ma trận **exact-period percentage**.
- Heatmap chỉ tô ô có đủ dữ liệu.
- Retention curve cùng trục tuổi và các đường chỉ tới điểm mature.
- Ghi rõ định nghĩa: **exact** hay **consecutive**, **first active** hay **signup**, **calendar month** hay rolling window.

**Lớp 3 — Chất lượng và giá trị kinh doanh:**

- Số cohort/user bị loại do missing ID, bot/test hoặc history unknown.
- First activation/engagement depth (qualified actions per active user).
- Tỷ lệ booking/lead hợp lệ theo cohort nếu có event outcome riêng.
- Số user quay lại sau gap, thời gian đến lần quay lại.
- Tracking/schema drift, data freshness, event coverage.

**Không dùng một biểu đồ retention để thay toàn bộ funnel và KPI giá trị kinh doanh.** Người quay lại xem một listing có thể khác người thực hiện booking hợp lệ.

### 15.2. Mẫu báo cáo định lượng đúng cho dữ liệu toy

> “Trong bộ dữ liệu giả định gồm **24 người dùng**, chia đều ba cohort hoạt động đủ điều kiện đầu tiên vào tháng 1, 2 và 3/2026 (**8 người/cohort**), tỷ lệ exact-period retention ở **M1** lần lượt là **75%, 62,5% và 37,5%**. Ở **M2**, chỉ January và February đủ thời gian quan sát; cả hai bằng **50%**. January giữ **50%** ở M3, còn February M3 và March M2/M3 được ghi **NA** vì chưa đủ kỳ. February có **2 người** quay lại ở M2 sau khi vắng M1, nên exact M2 là **4/8**, nhưng consecutive M2 chỉ **2/8**. Cỡ mẫu rất nhỏ và cohort khác cả thời điểm lịch lẫn khả năng thu hút user; kết quả này mô tả hành vi trong toy, chưa cho thấy nguyên nhân của chênh lệch hay khả năng lặp lại trong sản phẩm thật.”

**Không viết:** “March M2 retention bằng 0%, vì March không có dữ liệu ở M2.” Đó là **ô chưa quan sát**, không phải một thất bại hành vi.

Nếu cộng số active **theo tháng lịch** của riêng 24 user toy (không phải toàn bộ sản phẩm), ta được **January=8**, **February=6+8=14**, **March=4+5+8=17**, **April=4+4+3=11**. Đây là **monthly active count của tập 24 user đã chọn**, không phải MAU của một doanh nghiệp có đủ các cohort khác. April thấp hơn March một phần vì bộ toy **không có cohort new-active April**; không được suy “sản phẩm mất 6 MAU” từ tập dữ liệu cố ý chỉ chọn ba cohort. Điều này cho thấy **calendar active trend** và **retention theo cohort age** là hai lát cắt khác nhau.

### 15.3. Một câu hỏi điều tra có căn cứ

Từ `M1 Jan=75\%` và `M1 Mar=37,5\%`, câu hỏi tiếp theo hợp lý:

> “Liệu trong cohort tháng 3 có khác biệt về acquisition channel, thiết bị, thị trường hoặc thời gian đến giá trị đầu tiên so với tháng 1? Sau khi kiểm soát định nghĩa tracking và so các phân khúc có thể so sánh, chênh lệch M1 còn bao nhiêu?”

**Đây là một hướng phân tích**; bảng toy chưa chứa những biến đó. Nếu muốn nói onboarding/release **gây** cải thiện retention, cần thí nghiệm/thiết kế nhân quả phù hợp, không chỉ phân tầng mô tả.

### 15.4. Bảng so sánh các cohort nên công bố thêm số người

| Cohort | M1 count | M1 rate | M2 count | M2 rate | Ghi chú |
|---|---:|---:|---:|---:|---|
| Jan | **6/8** | **75%** | **4/8** | **50%** | M3=4/8; có reactivation M2/M3. |
| Feb | **5/8** | **62,5%** | **4/8** | **50%** | M3 chưa trưởng thành; có 2 người trở lại M2. |
| Mar | **3/8** | **37,5%** | **NA** | **NA** | Chỉ đủ follow-up đến M1. |

**Khi cohort sizes không bằng nhau**, báo **`n` và `x`** đặc biệt quan trọng. Một màu “90% retention” ở cohort 10 người có thể ít đáng tin cậy hơn “88%” ở cohort 10.000 người; không nên xếp hạng và phân ngân sách chỉ từ điểm %.

### 15.5. “Ngày khởi đầu” ảnh hưởng đến độ tuổi quan sát trong M0

Với monthly cohorts theo **tháng first activity**, người bắt đầu **01/03** và người bắt đầu **31/03** đều thuộc March cohort:

- Cùng `M0=March`.
- Cùng `M1=April`.
- Nhưng người bắt đầu 31/03 có **ít ngày sau anchor** trong M0 hơn người bắt đầu 01/03.

Khi onboarding retention cần độ chính xác **D1/D7/D30 từ thời điểm bắt đầu**, monthly calendar cohort có thể làm méo thời gian tiếp xúc thực tế. Lúc đó nên dùng:

\[
D7_i=\mathbf 1\{\text{user có qualified event trong một cửa sổ
được định nghĩa rõ quanh ngày +7}\}.
\]

Cần chốt **D7 nghĩa “đúng ngày thứ bảy”, hay “bất kỳ lúc nào trong 7 ngày đầu”**; hai định nghĩa khác nhau, nhất là khi `M0` tự chứa event khởi đầu.

**Bài toy chỉ có tháng, không có timestamps per user**, nên **không tính D7/D30** từ bảng này. Muốn làm day-level retention phải có event-time và opportunity window.

### 15.6. Hai lỗi về tỷ lệ phần trăm khi làm báo cáo

**Điểm phần trăm (percentage points):**

\[
75\%-37{,}5\%
=\boxed{37{,}5\text{ pp}}.
\]

**Chênh lệch tương đối lấy March làm chuẩn:**

\[
\frac{75\%-37{,}5\%}{37{,}5\%}
=\boxed{100\%}.
\]

Nói “January M1 cao hơn March **37,5%**” là **mơ hồ**: có thể bị hiểu thành tương đối thay vì pp. Nên viết **“cao hơn 37,5 điểm phần trăm, tương đương gấp đôi tỷ lệ March trong toy”** và luôn kèm `6/8` so `3/8`.

### 15.7. Đừng biến chỉ số retention thành mục tiêu tối ưu đơn lẻ

Tỷ lệ giữ chân cao không tự bảo đảm lợi nhuận:

- Một cohort có nhiều user quay lại nhưng chỉ xem listing không phù hợp.
- Cohort khác có ít user quay lại nhưng booking hợp lệ và doanh thu cao hơn.
- Tăng thông báo có thể kéo người quay lại nhưng cũng tăng unsubscribe/spam complaints.

**Cohort retention nên được đọc cùng chất lượng engagement, conversion/booking outcomes, chi phí acquisition và guardrails.** Một phân tích có căn cứ phải phân biệt rõ **user-level behavior** với **business outcome**.

## 16. Sơ đồ quy trình phân tích cohort

```mermaid
flowchart TD
    A["Câu hỏi kinh doanh: nhóm bắt đầu tháng nào quay lại?"] --> B["Chốt cohort anchor, qualified event, ID, calendar/timezone"]
    B --> C["Audit tracking, full history, bot/test, identity"]
    C --> D{"History đủ xác nhận first-ever?"}
    D -->|Không| E["Gắn unknown / khôi phục lịch sử; không gọi bừa new"]
    D -->|Có| F["Một dòng trên user + cohort_month"]
    F --> G["Một dòng trên user + activity_month"]
    G --> H["Tạo cohort-age grid và maturity mask"]
    H --> I["LEFT JOIN active flags, đếm retained / cohort size"]
    I --> J["Count table, rate heatmap, retention curve"]
    J --> K["So cùng tuổi; kiểm tra mix, sample n, uncertainty"]
    K --> L["Khuyến nghị điều tra hoặc thiết kế thí nghiệm"]
```

**Lưu ý:** Khi xác nhận thiếu lịch sử, có thể vẫn phân tích các cohort **có lịch sử đủ tin cậy**, nhưng phải nói rõ population đã chọn và báo số người có lịch sử unknown. Không tự loại họ chỉ để tăng retention rồi gọi kết quả là toàn bộ người dùng.

## 17. Các sai lầm phổ biến khi lập bảng và đọc đường retention

| Sai lầm | Điều gì sai? | Cách sửa |
|---|---|---|
| Gọi mọi người đăng ký tháng 1 là “cohort first active Jan” | Signup và first activity khác nhau | Chốt `cohort_anchor` bằng sự kiện/nguồn đúng. |
| `M0=100%` nên tuyên bố activation tốt | M0=100% vì first-active cohort **được chọn theo activity** | Đo first-value activation riêng trên signup cohort. |
| Có hai events trong M1 nên đếm hai retained users | Tử số sai đơn vị | `COUNT(DISTINCT user_id)` trong cohort và tháng. |
| Dùng `COUNT(*)` sau INNER JOIN event vào cohort | Chỉ giữ người active, làm mẫu số giảm hoặc nhân dòng | LEFT JOIN user-months và giữ cohort size. |
| Dùng người active M1 làm mẫu số exact M2 | Đổi estimand từ cohort gốc | Exact retention M2 = active M2 / **M0 size**. |
| Tính conditional M1→M2 bằng `active(M2)/active(M1)` | Người quay lại từ trước có thể không thuộc M1 | Dùng **giao** `A_{M1}\cap A_{M2}`. |
| Coi mọi người có event quá khứ là retained consecutive | Không kiểm tra khoảng trống giữa hai tháng | So previous observed với previous calendar month. |
| Coi J07 là cohort mới khi quay lại M2 | Thay cohort membership bất hợp lý | Cohort theo **first-ever anchor** cố định. |
| Exact retention phải luôn đi xuống | Người dùng có thể reactivated | Đường exact có thể tăng; consecutive mới không tăng. |
| Tháng chưa trưởng thành = 0 | Right-censoring tạo “churn” giả | Để NA, ghi maturity cutoff. |
| Dùng mẫu số March ở M2 pooled | March chưa quan sát đủ M2 | Chỉ dùng các cohort có `Mk` mature. |
| Pooled rate = trung bình % các cohort khác cỡ | Trộn estimand average cohort vs average user | Dùng `\sum active/\sum cohort size` khi pooled user-weighted. |
| So pooled M1/M3 như cùng một tập user | Cohort đủ điều kiện khác nhau theo tuổi | Ghi eligible cohort count hoặc dùng balanced panel. |
| So April retention của Jan/Feb/Mar như cùng “M1” | April lần lượt M3/M2/M1 | So **cùng tuổi cohort**, không cùng tháng lịch. |
| Xóa những người vắng một kỳ khỏi denominator của kỳ sau | Survivor selection | Dùng cohort size gốc cho exact curve. |
| Thiếu lịch sử trước January nhưng vẫn coi first seen là first-ever | Left-truncation làm người cũ thành cohort mới | Lấy lịch sử đáng tin hoặc nhãn history unknown. |
| Gán cohort bằng `ingested_at` | Late events làm lệch tháng | Dùng `event_at` + timezone, ingestion chỉ cho watermark. |
| Cắt March M2 xuống 0 để heatmap đầy hình chữ nhật | Gây sụp retention giả | Mask NA, giữ tam giác cohort. |
| Đổi định nghĩa qualified event giữa app versions | Trend và cohort membership không so được | Canonical event mapping + schema QA. |
| Dùng device ID khi KPI là user | Multi-device double count | Identity policy đúng, kiểm tra migration. |
| Giữ bot/test traffic | First activity và retention bị lệch | Lọc traffic và công bố policy. |
| Dùng D7 retention từ bảng monthly cohort | Không đủ event-time/day anchor | Dựng day-level metric riêng. |
| Cohort Jan n=8, Mar n=8 nhưng nói March “chắc chắn kém” | Bỏ qua uncertainty và confounding | Báo numerator/denominator, CI và phân khúc. |
| Gọi chênh 75%−37,5% là “+37,5% tương đối” | Nhầm pp với phần trăm tương đối | Ghi **+37,5 pp**. |
| Gán sự cải thiện retention cho feature release từ cohort chart | Cohort calendar không randomized | A/B/thiết kế nhân quả nếu cần xác định tác động. |
| Lấy unbounded M1 cohort cũ so cohort mới | Khác follow-up horizon | Chuẩn hóa chân trời hoặc survival analysis. |
| Chỉ báo tỷ lệ không ghi size/CI | Một người trong n=8 đổi 12,5 pp | Luôn có count, size, maturity, uncertainty. |
| Gộp inactive với “đã hủy thuê bao” | Active churn không đồng nghĩa subscription churn | Tách product activity và paid/subscription state. |
| Báo MAU của toàn sản phẩm bằng 24-user toy | Toy không gồm mọi cohort, nhất là April | Nêu rõ toy chỉ là một tập cohort chọn lọc. |

## 18. Bài tập tự luyện

**Bài 1–14 và 18** sử dụng **duy nhất bộ dữ liệu 24 người ở mục 3**, trừ phần giả định được nêu rõ. **Bài 15–17** là các tình huống độc lập; không cộng số liệu của chúng vào bảng 24 người.

### Bài 1 — Cohort anchor và M0

Giải thích vì sao `M0=100%` cho cả ba cohort ở bài này. Nếu chuyển sang **signup cohort** thì M0 có nhất thiết bằng 100% không? Người đăng ký tháng 1 nhưng xem listing đầu tiên tháng 2 sẽ thuộc cohort nào trong hai định nghĩa?

### Bài 2 — Số người từng cohort

Lập bảng số người active ở `M0, M1, M2, M3` từ 24 dòng. Điền **NA**, không điền 0, ở tuổi nào của February và March?

### Bài 3 — Bảng retention từ cohort gốc

Tính bảng exact-period retention theo `R(c,k)=|C_c\cap A_{c+k}|/|C_c|`. Chứng minh January M1=75%, February M2=50%, March M1=37,5%.

### Bài 4 — Cohort age khác tháng lịch

Tháng April 2026 là tuổi nào của January, February và March? Vì sao không dùng toàn bộ active count April để so “M1 retention” của ba cohort?

### Bài 5 — Người quay lại sau gap

Trong cohort January, những user nào active ở M2 nhưng **không active M1**? Ai active M3 nhưng **không active M2**? Họ có được tạo cohort mới ở March/April không?

### Bài 6 — Exact và consecutive

Tính **consecutive M2** và **M3** của cohort January, so với exact retention ở cùng tuổi. Tại sao exact M3=50% mà consecutive M3=25%?

### Bài 7 — Conditional retention

Trong January, tính conditional `M1→M2` và `M2→M3`. Chứng minh vì sao `4/6` **không** phải conditional M1→M2 dù active M1=6 và M2=4.

### Bài 8 — February và sự tái kích hoạt

Tính February exact M2, consecutive M2 và conditional `M1→M2`. Liệt kê những người khiến exact cao hơn consecutive.

### Bài 9 — Pooled retention theo tuổi

Tính pooled exact retention `M0–M3` trên các cohort **đã trưởng thành ở từng tuổi**. Mẫu số lần lượt là gì? Tại sao March không được cộng vào mẫu số M2?

### Bài 10 — Balanced cohort panel

Chỉ giữ cohort có đủ dữ liệu đến M2. Các cohort nào còn lại? Tính đường pooled trên **cùng population** từ M0 tới M2 và giải thích vì sao M1 balanced khác M1 pooled tất cả cohort.

### Bài 11 — Unbounded retention của January

Với cutoff ở M3, tính số người đã active **ở M1 hoặc bất kỳ tháng nào sau**, rồi tính unbounded retention M1. Tính thêm unbounded retention M2. Vì sao nó khác exact?

### Bài 12 — Một đường retention đi ngang có nghĩa gì?

January exact M2 và M3 đều 50%. Liệu có thể kết luận **không ai rời cohort active** từ M2 sang M3? Nêu ID người rời và ID người quay lại.

### Bài 13 — Chênh lệch pp và tương đối

So March M1 với January M1. Chênh lệch **điểm phần trăm** là bao nhiêu? January cao hơn March bao nhiêu **phần trăm tương đối** nếu March là mốc? Tại sao không nên coi chênh toy là bằng chứng tác động release?

### Bài 14 — Dữ liệu event log tạo từ toy

Theo quy tắc tạo event ở mục 13, có bao nhiêu **qualified user-month pairs**, bao nhiêu **qualified event rows** và bao nhiêu **raw rows tổng**? Vì sao J01 có hai listing views tháng 2 không làm thay đổi January M1 retention?

### Bài 15 — Pooled rate với cohort sizes khác (tình huống độc lập)

Cohort A có 4 người với 2 retained ở M1. Cohort B có 100 người với 90 retained ở M1. Tính **pooled user-weighted retention** và **average cohort retention** không trọng số. Hai số liệu nào trả lời hai câu hỏi khác nhau?

### Bài 16 — Event tracking đổi tên (tình huống độc lập)

Một release đổi `listing_viewed` thành `property_detail_opened`. Một dashboard chỉ lọc tên cũ. Điều gì có thể xảy ra với cohort membership, retention curve và pooled retention, dù hành vi thực tế không đổi?

### Bài 17 — Signup retention vs first-active retention (tình huống độc lập)

Một signup cohort có 100 người, chỉ 60 người có qualified activity trong M0 và 50 người có activity trong M1. Tỷ lệ activity M0/M1 trên signup cohort là bao nhiêu? Vì sao không báo 50/60 làm **M1 exact signup-cohort retention**? Nếu muốn activation-in-7-days, cần dữ liệu nào?

### Bài 18 — Thiết kế báo cáo và khuyến nghị

Viết đoạn 6–8 câu cho nhóm sản phẩm, nêu cohort sizes, M1 của ba cohort, M2 đã đủ tuổi, quy tắc NA, một khác biệt exact/consecutive, giới hạn cỡ mẫu và một bước điều tra hoặc thí nghiệm tiếp theo. Tránh kết luận March kém vì một tính năng mới khi không có bằng chứng nhân quả.

## 19. Đáp án và cách tự đối chiếu

<details>
<summary>Mở đáp án sau khi tự làm bài</summary>

**Bài 1.** Vì cohort theo **first-ever qualified activity**, mọi thành viên có activity ở M0 nên M0=100% theo định nghĩa. Signup cohort có thể chỉ một phần có activity M0. Người đăng ký Jan nhưng active đầu Feb nằm trong **signup Jan** và **first-active Feb**, không thể dùng hai nhãn thay nhau.

**Bài 2.** January **8,6,4,4**; February **8,5,4,NA**; March **8,3,NA,NA**. February M3 là May chưa mature; March M2 là May và M3 là June chưa mature.

**Bài 3.** January **100%,75%,50%,50%**; February **100%,62,5%,50%,NA**; March **100%,37,5%,NA,NA**. Tử số January M1=6, February M2=4, March M1=3, tất cả mẫu số=8 cho cohort tương ứng.

**Bài 4.** April là **M3 của January**, **M2 của February** và **M1 của March**. Chúng khác tuổi, nên so tỷ lệ ở April là một câu hỏi **calendar-month behavior**, không phải so cùng một tuổi M1.

**Bài 5.** January M2 active sau khi vắng M1: **J07**. January M3 active sau khi vắng M2: **J04**. Cohort membership cố định ở **January**, không tạo cohort mới cho người quay lại.

**Bài 6.** January consecutive M2: J01,J02,J03 = **3/8=37,5%**; M3: J01,J02 = **2/8=25%**. Exact M2/M3 đều **4/8=50%** vì J07 và J04 quay lại, nhưng họ đã đứt chuỗi liên tục trước đó.

**Bài 7.** January conditional M1→M2 có **J01,J02,J03** trong **6** người M1 → **3/6=50%**. M2→M3 có **J01,J02,J07** trong **4** người M2 → **3/4=75%**. `4/6` sai vì người thứ tư active M2 là J07 **không active M1**, nên không nằm trong giao M1∩M2.

**Bài 8.** February exact M2: **4/8=50%** gồm F01,F02,F06,F07. Consecutive M2: chỉ F01,F02 → **2/8=25%**. Conditional M1→M2: **2/5=40%**. F06/F07 là hai người quay lại sau khi vắng M1.

**Bài 9.** M0 **24/24=100%**; M1 **14/24≈58,33%**; M2 **8/16=50%**; M3 **4/8=50%**. March chưa có May nên không được thêm 8 người vào denominator M2.

**Bài 10.** Balanced panel tới M2 gồm **January và February**. M0=16/16=100%, M1=(6+5)/16=**11/16=68,75%**, M2=(4+4)/16=**8/16=50%**. Pooled M1 trên tất cả cohort là **14/24≈58,33%** vì bao gồm March; hai phép tính đo trên **hai population khác nhau**.

**Bài 11.** January có người active ở M1 hoặc sau: J01,J02,J03,J04,J05,J06,J07 = **7 người** → unbounded M1 **7/8=87,5%**. M2 hoặc sau: J01,J02,J03,J04,J07 = **5 người** → **5/8=62,5%**. Exact chỉ hỏi **đúng một tuổi**, còn unbounded hỏi **có activity ở hoặc sau tuổi đó** đến cutoff.

**Bài 12.** Không. January M2 active gồm J01,J02,J03,J07; M3 gồm J01,J02,J04,J07. **J03** không còn active ở M3, **J04** trở lại sau khi vắng M2. Hai luồng bù nhau, nên exact retention giữ 50%.

**Bài 13.** January M1 **75%**, March **37,5%**, chênh **37,5 điểm phần trăm**. Tương đối lấy March làm gốc: `(75-37,5)/37,5=100\%`, tức January cao gấp đôi tỷ lệ March trong toy. Mỗi cohort chỉ 8 người, không ngẫu nhiên hóa và khác thời điểm lịch, nên không quy kết release.

**Bài 14.** Có **50 unique qualified user-month pairs** (24+14+8+4), **51 qualified event rows** nhờ thêm một listing view của J01 February, và **53 raw rows** khi thêm hai passive events. Retention theo unique user–month nên J01 vẫn chỉ là **một retained user** tại M1.

**Bài 15.** Pooled user-weighted: `(2+90)/(4+100)=92/104≈88,46\%`. Unweighted average của cohort rates: `(50\%+90\%)/2=70\%`. Số trước hỏi xác suất một user ngẫu nhiên trong population gộp được retained; số sau cho trọng số như nhau cho mỗi cohort.

**Bài 16.** Nếu không map event name mới, một số user thực sự active bị nhìn thành inactive, có thể làm first-active month gán sai sang kỳ sau, retention giảm giả, cohort sizes sai và pooled retention bị lệch. Cần canonical event mapping theo schema/app version, theo dõi event capture, kiểm tra identity, backfill có lineage và tái dựng cùng định nghĩa qua các kỳ.

**Bài 17.** Trên **100 signup users**, M0 activity rate `60/100=60\%`, M1 activity rate `50/100=50\%`. `50/60≈83,33\%` **không** phải exact signup retention vì 50 người hoạt động M1 không nhất thiết là chính 60 người active M0; giao hai tập có thể nhỏ hơn 50. Muốn activation-in-7-days cần thời điểm signup, event milestone, thời điểm hoàn thành mốc, quy tắc eligibility và đủ thời gian theo dõi.

**Bài 18.** Ví dụ: “Dữ liệu toy có 24 user được chia đều ba cohort first-active tháng 1, 2 và 3, mỗi cohort 8 người. M1 exact retention là 75% ở January, 62,5% ở February và 37,5% ở March. January và February đều đạt 50% ở M2; March M2 chưa mature nên ghi NA, không phải 0%. January M3=50%, còn February M3 chưa đủ quan sát. January exact M2=4/8 khác consecutive M2=3/8 vì J07 quay lại sau khi vắng M1. Cỡ cohort rất nhỏ nên chỉ một user đã làm tỷ lệ thay 12,5 điểm phần trăm, chưa đủ để suy kết luận tổng thể. Cần kiểm tra qualified event tracking, identity, acquisition mix và seasonality, rồi dùng thiết kế thử nghiệm nếu muốn xác định một thay đổi sản phẩm có làm retention tốt lên hay không.”

</details>

## Checklist kiểm tra cohort table trước khi công bố

- [ ] Đã ghi rõ **cohort anchor** là signup, first qualified activity hay first-value activation.
- [ ] Đã ghi rõ **retention event** có ý nghĩa, có canonical mapping ổn định qua app versions.
- [ ] Đã kiểm tra **canonical user ID**, bot/test, anonymous/login stitching và quyền riêng tư.
- [ ] Có lịch sử đủ tin cậy để nhận diện **first-ever**; nếu không, công bố **history unknown**.
- [ ] Đã chốt **calendar month/timezone**, hay đổi sang weekly/day-level với data contract riêng.
- [ ] Dữ liệu dựa trên **event_at** và có watermark **ingested_at**, độ trễ/backfill được quản lý.
- [ ] Đã phân biệt **user-month** và event rows; một user hoạt động nhiều lần vẫn chỉ count 1.
- [ ] Cỡ cohort gốc `n_c` được **giữ nguyên** qua tất cả tuổi của cohort.
- [ ] Đã loại những tuổi chưa mature bằng **maturity mask**, hiển thị **NA**, không ghi 0%.
- [ ] Đã dùng **LEFT JOIN** hoặc logic tương đương để giữ người inactive trong mẫu số.
- [ ] Đã đối chiếu count table và percentage table; mọi tỷ lệ đều `x/n_c` với `0≤x≤n_c`.
- [ ] Có ghi rõ **exact, consecutive, conditional hay unbounded**; không dùng từ “retention” chung chung.
- [ ] Nếu dùng conditional, tử số là **giao** active hai kỳ, không phải toàn bộ active kỳ hiện tại.
- [ ] Nếu dùng unbounded, đã bảo đảm **follow-up horizon so sánh công bằng**.
- [ ] Heatmap không tô NA như 0; retention curve **không nối điểm tới tháng chưa quan sát**.
- [ ] Các cohort được so ở **cùng tuổi `Mk`**, không trộn tháng lịch khác tuổi.
- [ ] Đường pooled có **numerator/denominator**, số cohort đủ tuổi và giải thích composition shift.
- [ ] Nếu cần balanced panel, đã chốt cùng cohort set và chân trời `H` cho toàn đường.
- [ ] Bảng/đường có cohort sizes; với n nhỏ, báo uncertainty và không xếp hạng quá mức.
- [ ] Đã xem sự khác biệt acquisition channel, market, platform, seasonality và tracking drift.
- [ ] Không biến chênh lệch mô tả thành **causal effect** nếu thiếu thiết kế nhận diện.
- [ ] Cohort retention được đọc cùng engagement depth, activation/booking value và guardrails phù hợp.
- [ ] Báo cáo có **định nghĩa, snapshot, phương pháp tính, giới hạn** và bước phân tích tiếp theo.

## Ghi nhớ

**Cohort table và retention curve giúp so người dùng ở cùng độ tuổi sau mốc khởi đầu, không chỉ so tổng MAU giữa các tháng lịch.** Trong bộ dữ liệu giả định 24 user, ba cohort **January, February, March 2026** đều có **8 người hoạt động lần đầu**. Exact-period retention ở **M1** lần lượt là **75%, 62,5%, 37,5%**; **M2** của January và February đều **50%**, còn March M2 **chưa trưởng thành nên là NA**. January M3 đạt **50%**, nhưng **consecutive M3 chỉ 25%**, do một số user từng vắng mặt rồi quay lại. **Mẫu số exact retention luôn là cỡ cohort gốc**, conditional retention dùng **giao hai kỳ liền trước/hiện tại**, còn unbounded dùng **hoạt động ở hoặc sau tuổi quan tâm** và chịu ảnh hưởng của follow-up horizon. Với pooled retention, chỉ gộp cohort **đã đủ tuổi**: M1=**14/24≈58,33%**, M2=**8/16=50%**, M3=**4/8=50%**; đừng coi các điểm pooled là cùng một population theo thời gian. Trong **DATA_ANALYTICS**, hãy kiểm chứng lịch sử, event, identity, maturity, cỡ mẫu và định nghĩa retention trước khi so các thế hệ hay khuyến nghị thay đổi sản phẩm; muốn khẳng định **nguyên nhân**, cần một thiết kế nhân quả phù hợp.




