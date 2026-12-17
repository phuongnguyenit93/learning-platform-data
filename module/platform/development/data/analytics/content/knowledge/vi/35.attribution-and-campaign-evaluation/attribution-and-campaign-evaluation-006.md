# Đo chuyển đổi theo nhóm tiếp cận khi thời gian ra quyết định mua kéo dài

> **Chương:** Quy gán và đánh giá chiến dịch  
> **Học phần:** DATA_ANALYTICS — chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ.  
> **Mục tiêu:** định nghĩa nhóm tiếp cận và nhóm so sánh tại cùng thời điểm bắt đầu; đo chuyển đổi D7/D30/D60 khi khách hàng quyết định mua chậm; xử lý cohort chưa đủ thời hạn, right-censoring, trùng đơn và độ trễ dữ liệu; phân biệt conversion theo cohort, attribution theo điểm chạm và tác động tăng thêm (incrementality); dùng survival/Kaplan–Meier có điều kiện thích hợp, thiết kế randomized holdout, Python/R/SQL, kiểm tra chất lượng và khuyến nghị có căn cứ.

## 1. Khi khách ra quyết định mua sau vài tuần, tỷ lệ “đến hôm nay” dễ gây hiểu nhầm

Một nền tảng B2B quảng bá phần mềm quản lý đặt chỗ. Khách hàng có thể thấy quảng cáo ngay hôm nay, trao đổi nội bộ, xem bản demo rồi **thanh toán sau 20–45 ngày**. Đội marketing báo:

> “Nhóm được quảng cáo tiếp cận chuyển đổi 32,5%, nhóm chưa tiếp cận 23,5%; vậy chiến dịch tăng chuyển đổi thêm 9 điểm phần trăm.”

Phát biểu ấy chưa đủ căn cứ. Có thể:

- Nhóm “đã tiếp cận” vốn **quan tâm sản phẩm hơn** nên nền tảng phân phối quảng cáo cho họ; hai nhóm chưa được ngẫu nhiên hóa.
- Một phần khách mới chỉ có **25 ngày theo dõi**, trong khi khách đăng ký đợt trước có **hơn 60 ngày** để mua.
- Tỷ lệ “đã có mua hàng tới hôm nay” không phải tỷ lệ mua **trong 30 ngày** hay **trong 60 ngày** từ một mốc chung.
- Attribution window của nền tảng có thể tính **7 ngày sau click**, còn hành trình ra quyết định tới **60 ngày**; hai thước đo không trả lời cùng câu hỏi.
- Có người mua do nhu cầu sẵn có, thương hiệu hoặc kênh khác, nên **được ghi nhận chuyển đổi** không đồng nghĩa **do quảng cáo tạo thêm chuyển đổi**.

Bài này xây một quy trình có thể kiểm toán:

```mermaid
flowchart LR
    A["Khóa eligibility và mốc bắt đầu t0"] --> B["Khóa E/U tại t0"]
    B --> C["Đối soát purchase và timestamp"]
    C --> D["Tính độ dài theo dõi từng cohort"]
    D --> E["Đo D7/D30/D60 mature-only"]
    E --> F["Xử lý censoring / survival"]
    F --> G["Phân biệt attribution và causal lift"]
    G --> H["Đề xuất holdout + quyết định"]
```

**Điểm xuất phát quan trọng nhất:** phải so **cùng tập đủ điều kiện, cùng mốc thời gian, cùng độ dài cơ hội mua và cùng định nghĩa đơn hàng**, trước khi diễn giải số liệu hoặc đề xuất thay đổi ngân sách.

## 2. Ba câu hỏi khác nhau thường bị gọi chung là “chuyển đổi do chiến dịch”

| Câu hỏi | Chỉ số phù hợp | Có chứng minh quảng cáo gây chuyển đổi không? |
|:--|:--|:--|
| **Người ở nhóm tiếp cận mua trong H ngày bao nhiêu?** | Conversion rate D_H theo cohort, `purchase_within_H / eligible_matured_H`. | **Không** nếu nhóm tiếp cận không được phân ngẫu nhiên. |
| **Nền tảng quy công cho điểm chạm nào?** | Attributed conversions theo quy tắc click/view lookback, thứ tự điểm chạm, conversion date. | **Không**; đó là quy tắc phân bổ công trạng trên dữ liệu quan sát. |
| **Chiến dịch làm phát sinh thêm bao nhiêu người mua?** | Incremental lift trên nhóm **randomized assignment/holdout** với outcome và horizon giống nhau. | Có thể hỗ trợ suy luận nhân quả nếu randomization, đo lường và các giả định được bảo vệ. |

**Ví dụ:** người thấy quảng cáo ngày 0, không mua cho đến ngày 45:

- Với **D60 cohort conversion**, người đó được tính nếu mua hợp lệ trong `[t0,t0+60d)`.
- Với **D30 cohort conversion**, **không** được tính.
- Với **7-day click attribution**, đơn ngày 45 thường **không** nằm trong 7 ngày sau click ngày 0, nếu không có điểm chạm mới hợp lệ theo quy tắc.
- Với **randomized holdout D60**, đơn có thể được tính vào outcome của arm đã phân, kể cả người không được gắn “attributed conversion” bởi nền tảng.

Không dùng một con số attributed conversion, một con số D60 và một con số incremental conversion như ba tên cho cùng một kết quả.

## 3. Hợp đồng đo: ai là một quan sát, t0 ở đâu và “tiếp cận” được xác định khi nào?

### 3.1. Đơn vị và điều kiện đủ

Trong ví dụ giả định:

- **Đơn vị phân tích:** một tài khoản doanh nghiệp mới có `account_id` duy nhất, đủ điều kiện xem quảng cáo theo một cơ hội phân phối cụ thể.
- **Eligibility:** tài khoản đang cân nhắc mua lần đầu, chưa có đơn `first_paid_order` trước `t0`, không thuộc test/internal/bot theo quy tắc chốt trước.
- **`t0`:** thời điểm **cơ hội quảng cáo đầu tiên được xử lý** trong một cohort. Đây là mốc tồn tại cho **cả hai nhóm**, không phải thời điểm mua.
- **E — tiếp cận tại t0:** có bằng chứng một impression thực sự được phân phối trong cơ hội này.
- **U — chưa tiếp cận tại t0:** tài khoản đủ điều kiện cùng loại cơ hội nhưng **không được phân phối impression ngay tại cơ hội t0**.
- **Nhóm cố định:** không đổi E/U khi quan sát về sau. Nếu một người U bị quảng cáo tiếp cận sau t0, ghi nhận là **later exposure/crossover**, không âm thầm chuyển người sang E.
- **Outcome:** **đơn thanh toán hợp lệ đầu tiên** của tài khoản sau `t0`; đã trừ/đánh dấu các trạng thái hủy, fraud hoặc refund theo metric contract. Một tài khoản chỉ đóng góp **1** chuyển đổi vào phép đo binary.
- **Thời gian:** dùng `event_at_utc` của cơ hội và `paid_at_utc` đáng tin. Timestamp đơn, impression và eligibility phải cùng đơn vị timezone-aware; không trừ hai chuỗi ngày local của hai hệ thống.

**E và U ở đây là hai nhóm quan sát được, không phải treatment/control randomized.** Tài khoản nhận impression tại t0 có thể khác U về nhu cầu, mức bid, điểm chất lượng, tần suất đăng nhập, sản phẩm đã xem hoặc đặc điểm nền tảng. So sánh E−U trực tiếp chỉ là **chênh mô tả**.

### 3.2. Tránh immortal-time bias khi định nghĩa nhóm

**Cách sai:** lấy “mọi tài khoản **từng thấy ít nhất một quảng cáo trong 60 ngày**” làm E, còn tài khoản không thấy làm U; rồi tính thời gian mua từ ngày đăng ký. Để vào E, tài khoản phải “sống sót/được quan sát” tới lúc impression trong tương lai xảy ra, dẫn đến **immortal-time bias** hoặc selection theo hành vi sau t0.

**Cách nhất quán của ví dụ:** phân loại ngay tại **cơ hội t0** và khóa nhóm trước khi bắt đầu outcome follow-up. Nếu chiến dịch thực có nhiều điểm tiếp cận thay đổi theo thời gian, dùng mô hình **time-varying exposure** với ràng buộc phân tích thích hợp, không giả vờ exposure là một đặc tính baseline bất biến.

### 3.3. Randomized assignment khác delivered impression

Trong thử nghiệm nhân quả có holdout, cần lưu:

```text
eligible_at             = thời điểm đủ điều kiện trước random.
variant_assigned        = ENABLE_CAMPAIGN hoặc HOLDOUT.
assignment_at           = mốc phân trước delivery.
impression_delivered    = có/không nhận impression thực tế.
first_paid_at           = đơn hợp lệ đầu tiên sau t0.
outcome_maturity        = đã đủ H ngày và watermark chưa.
```

**Primary ITT** phải so theo **variant_assigned** chứ không lọc “chỉ người đã nhìn thấy quảng cáo”. Không phải mọi tài khoản được gán ENABLE đều nhất thiết thấy impression; biến thể phân phối là một phần cơ chế can thiệp. Chọn mẫu chỉ người được nhìn thấy có thể phá randomization.

### 3.4. Cửa sổ đo chuyển đổi

Chọn:

\[
\mathrm{Convert}_u(H)
=\mathbf{1}\{0\le\mathrm{first\_paid\_at}_u-t0_u<H\},
\]

với `H` tính bằng **ngày đủ 24 giờ**, không nhất thiết là “hết ngày lịch” tại một timezone. Dùng khoảng `[t0,t0+H)` **nửa mở**:

- Đơn lúc `t0+6d 23h` nằm trong **D7**.
- Đơn đúng `t0+7d` nằm ngoài D7, nhưng nằm trong D30.
- Đơn đúng `t0+30d` nằm ngoài D30, nhưng trong D60.
- Đơn đúng `t0+60d` nằm ngoài D60.

Nếu doanh nghiệp chọn “đến hết ngày thứ 7 theo lịch”, phải đặt metric khác và không trộn hai cách đếm khi đối chiếu.

## 4. Maturity và right-censoring khi khách chưa quyết định xong

### 4.1. Theo dõi mỗi tài khoản được bao lâu?

Ở snapshot `2026-12-15T00:00:00Z`, ví dụ có hai cohort có cùng `t0` trong cohort:

| Cohort cơ hội | `t0` theo UTC | Thời gian đã theo dõi tới snapshot | D7 đã đủ? | D30 đã đủ? | D60 đã đủ? |
|:--|:--|--:|:--|:--|:--|
| **Cũ** | **01/09/2026 00:00 UTC** | **105 ngày** | **Có** | **Có** | **Có** |
| **Mới** | **20/11/2026 00:00 UTC** | **25 ngày** | **Có** | **Chưa** | **Chưa** |

Mọi dữ liệu được giả định đã được backend đối soát đầy đủ tới snapshot; **không có thêm ingestion grace trong bộ số minh họa**. Khi làm thật, nếu hệ thống thanh toán có late events hoặc refunds cần chờ, maturity nên yêu cầu:

\[
\mathrm{t0}+H+\mathrm{grace}\le\mathrm{snapshot},
\]

và **watermark nguồn đạt mức yêu cầu**, không chỉ dựa trên thời gian đồng hồ.

Khách chưa mua và mới quan sát 25 ngày **chưa thể kết luận** “không mua trong 60 ngày”. Họ đang bị **right-censored** khi đánh giá horizon D60.

### 4.2. Mature-only rate: phép đo đơn giản và ít giả định hơn

Với một nhóm `g` và horizon `H`:

\[
\widehat{CR}^{\mathrm{mature}}_{g,H}
=\frac{
\#\{u:\ g_u=g,\;t0_u+H\le\mathrm{snapshot},\;
\mathrm{Convert}_u(H)=1\}
}{
\#\{u:\ g_u=g,\;t0_u+H\le\mathrm{snapshot}\}
}.
\]

**Mẫu số chỉ gồm tài khoản đủ toàn bộ cơ hội quan sát H**. Nếu chỉ có dữ liệu mới 25 ngày, D30/D60 của cohort ấy phải **NULL/chưa đủ**, không đặt thành 0% hay chia bằng mọi người đăng ký.

Ưu điểm: dễ giải thích, không cần giả định survival extrapolation. Hạn chế: chỉ dùng cohort cũ, dễ kém đại diện cho hành vi ở campaign mới nhất.

### 4.3. Time-to-event và Kaplan–Meier

Khi muốn tận dụng phần theo dõi **có thông tin** của người chưa đủ H, có thể dùng survival analysis. Định nghĩa:

- `T_u`: thời gian từ `t0` tới đơn thanh toán đầu tiên;
- `C_u`: thời gian theo dõi khả dụng cho tài khoản `u`;
- `Y_u=\min(T_u,C_u,H)`: duration quan sát;
- `\delta_u=\mathbf{1}\{T_u\le C_u,\ T_u<H\}`: có conversion event trước khi bị censor hoặc hết H.

**Survival không chuyển đổi** tới `t`:

\[
S_g(t)=P(T>t\mid g).
\]

Kaplan–Meier:

\[
\widehat S_g(t)
=\prod_{t_j\le t}
\left(1-\frac{d_{g,j}}{n_{g,j}}\right),
\]

với `n_{g,j}` số tài khoản **đang có nguy cơ mua ngay trước thời điểm sự kiện** `t_j`, `d_{g,j}` số conversion tại thời điểm đó. Tỷ lệ chuyển đổi tích lũy ước lượng:

\[
\widehat F_g(H)=1-\widehat S_g(H).
\]

**Không gọi `1−S(H)` là “xác suất do quảng cáo gây mua”**. Đây là ước lượng tỷ lệ xảy ra event trong một nhóm theo các giả định của survival, chưa xác định nhân quả.

### 4.4. Điều kiện then chốt: censoring có cung cấp thông tin hay không?

KM thường cần **non-informative censoring**: trong những người đang có nguy cơ, lý do dừng theo dõi không làm thay đổi phân phối thời gian mua tương lai theo cách mô hình bỏ qua. Censoring hành chính do snapshot là trường hợp thường xử lý được, **nhưng** cohort mới có thể khác cohort cũ về mùa vụ, giá, channel mix hoặc chính sách bán hàng.

Nếu khách cohort mới có purchase delay khác, một đường KM gộp cũ/mới có thể **thiên lệch** khi dùng cohort cũ đại diện phần đuôi chưa quan sát của cohort mới. Phải:

1. So conversion ở các tuổi t đã chín giữa cohort cũ/mới.
2. Phân tầng cohort/calendar hoặc đưa covariates trước outcome vào survival model phù hợp.
3. Báo số còn ở risk set theo thời gian; khi chỉ cohort cũ còn ở d45, kết quả **phụ thuộc mạnh vào cohort cũ**.
4. Không ngoại suy ngoài vùng thời gian có đủ quan sát mà không có mô hình/giả định bổ sung.

**Nếu có competing events** như hủy eligibility vĩnh viễn hoặc mua qua một quy trình không còn thuộc outcome, phải quyết định đó là competing risk hay censor; dùng `1−KM` máy móc có thể không phải xác suất tích lũy của outcome cần đo. Khi competing risks thực sự loại trừ khả năng mua, cân nhắc **cumulative incidence function** với định nghĩa nghiệp vụ rõ ràng.

## 5. Bộ dữ liệu giả định: 400 tài khoản, hai nhóm và hai cohort

**Tất cả con số được dựng để học, không phải số liệu từ chiến dịch thật.** Mỗi cohort có **100 tài khoản E và 100 tài khoản U**. Mỗi tài khoản có nhiều nhất một đơn mua đầu tiên hợp lệ sau t0. Để dễ đối soát, giả định mọi đơn đến vào **ngày thứ 5, 20 hoặc 45** tính từ t0. Với cohort mới, ngày 45 **chưa tới** tại snapshot 15/12; chỗ trống không được đọc là 0.

| Cohort | Nhóm tại t0 | Tài khoản đủ điều kiện | Đơn **D5** | Đơn **D20** | Đơn **D45** đã có khả năng quan sát | Độ dài theo dõi |
|:--|:--|--:|--:|--:|--:|:--|
| **01/09** | **E: được tiếp cận** | **100** | **10** | **20** | **15** | Đủ D60 |
| **01/09** | **U: chưa tiếp cận** | **100** | **8** | **12** | **12** | Đủ D60 |
| **20/11** | **E: được tiếp cận** | **100** | **12** | **8** | **Chưa quan sát được** | Mới 25 ngày |
| **20/11** | **U: chưa tiếp cận** | **100** | **10** | **5** | **Chưa quan sát được** | Mới 25 ngày |

**D5, D20 và D45 là ba nhóm số đơn đầu tiên ở những ngày mô phỏng; một tài khoản chỉ được tính trong một nhóm.** Trong ví dụ, không có đơn ở các ngày còn lại; với dữ liệu thật phải lấy timestamp của đơn, không suy giờ từ các bucket.

### 5.1. Những con số dễ bị trộn

| Câu hỏi và nhóm | E | U | Cách hiểu |
|:--|--:|--:|:--|
| **Tài khoản đã thấy mua bất kỳ lúc nào tới snapshot** | **65/200 = 32,50%** | **47/200 = 23,50%** | Trộn cohort 105 ngày và 25 ngày; không phải D60. |
| **D30 “tính vội” trên mọi account với đơn đã biết ≤30 ngày** | **50/200 = 25,00%** | **35/200 = 17,50%** | Người cohort mới chưa đủ D30 nhưng bị cho vào mẫu số; kết quả là **snapshot partial**, không phải mature D30. |
| **D7 của cả hai cohort (đều đủ hạn)** | **22/200 = 11,00%** | **18/200 = 9,00%** | So D7 hợp lệ về **độ dài quan sát**, vẫn là observational. |
| **D30 mature-only (cohort cũ)** | **30/100 = 30,00%** | **20/100 = 20,00%** | So D30 có cơ hội mua đủ 30 ngày. |
| **D60 mature-only (cohort cũ)** | **45/100 = 45,00%** | **32/100 = 32,00%** | So D60 đủ 60 ngày, nhưng chỉ đại diện cohort cũ. |

Đây là **năm chỉ số khác nhau**; không được lấy 32,5% rồi tuyên bố đó là “D60 của nhóm E”, hoặc lấy 25% của E làm D30 chính thức mà không nói nguồn cohort mới chưa chín.

### 5.2. Đối chiếu count của toàn bộ bộ dữ liệu

```text
Cohort cũ 01/09:
  E: 100 account; D5=10, D20=20, D45=15.
     D7=10, D30=30, D60=45; chưa mua D60=55.
  U: 100 account; D5=8,  D20=12, D45=12.
     D7=8, D30=20, D60=32; chưa mua D60=68.

Cohort mới 20/11:
  E: 100 account; D5=12, D20=8; observed to day25=20.
     Chưa mua đến day25=80, chưa biết kết quả D30/D60.
  U: 100 account; D5=10, D20=5; observed to day25=15.
     Chưa mua đến day25=85, chưa biết kết quả D30/D60.

Tổng 400 account, E=200, U=200.
Đã mua bất kỳ thời điểm đã thấy:
  E=10+20+15+12+8  = 65.
  U=8+12+12+10+5  = 47.
  Tổng 112 tài khoản có first paid order đã quan sát.
```

**Đừng gọi 112 đơn là “112 đơn chiến dịch tạo ra”.** Ta chỉ biết chúng thuộc những tài khoản được đưa vào phép đo E/U; những đơn ấy có thể đã xảy ra dù chiến dịch không được phân phối.

## 6. Đo conversion ở đúng horizon theo nhóm đã đủ hạn

### 6.1. D7 — cả cohort cũ và mới đều đủ

D7 chỉ gồm đơn ngày 5:

\[
\widehat{CR}_{E,7}
=\frac{10+12}{100+100}
=\frac{22}{200}=11\%.
\]

\[
\widehat{CR}_{U,7}
=\frac{8+10}{100+100}
=\frac{18}{200}=9\%.
\]

**Chênh quan sát:** `+2 điểm phần trăm`. **Tăng tương đối:** `2/9\approx22,22\%` so với tỷ lệ U (nếu lấy U làm mốc). Chênh quan sát chưa phải causal lift.

### 6.2. D30 — chỉ cohort 01/09 đã chín

\[
\widehat{CR}_{E,30}=\frac{10+20}{100}=30\%,\qquad
\widehat{CR}_{U,30}=\frac{8+12}{100}=20\%.
\]

Chênh **+10 pp**. Điều này **không** có nghĩa thời gian mua bị rút ngắn 10 ngày hay chiến dịch gây thêm 10 người mua mỗi 100 tài khoản: mẫu E/U không random, chưa có kiểm soát nhu cầu nền, và kết quả hiện chỉ của cohort cũ.

### 6.3. D60 — cùng cohort cũ, sau thời hạn dài hơn

\[
\widehat{CR}_{E,60}=\frac{10+20+15}{100}=45\%,\qquad
\widehat{CR}_{U,60}=\frac{8+12+12}{100}=32\%.
\]

Chênh quan sát:

\[
\Delta_{60}^{\mathrm{obs}}=45\%-32\%=+13\text{ pp}.
\]

Tăng tương đối:

\[
\frac{45\%-32\%}{32\%}
=40,625\%,
\]

khác với tăng **13 điểm phần trăm**. Không báo “tăng 40,625 điểm phần trăm”.

### 6.4. Tại sao chênh theo horizon có thể khác nhau?

| Horizon | E | U | Chênh quan sát |
|:--|--:|--:|--:|
| **D7, cả hai cohort** | **11%** | **9%** | **+2 pp** |
| **D30, cohort cũ** | **30%** | **20%** | **+10 pp** |
| **D60, cohort cũ** | **45%** | **32%** | **+13 pp** |

Vừa **thay horizon**, vừa **thay quần thể**: D7 có cả cohort cũ/mới; D30/D60 chỉ có cohort cũ. Vì vậy **không được** lấy `13−2=11 pp` rồi tuyên bố chiến dịch “tạo thêm 11 pp conversion chậm”. Muốn phân tích đường chuyển đổi theo thời gian một cách nhất quán, phải giữ **cùng cohort/nhóm** hoặc dùng survival model được kiểm tra.

Ví dụ trên chỉ cohort cũ:

```text
E: D7=10%, D30=30%, D60=45%.
U: D7= 8%, D30=20%, D60=32%.

Trong cùng cohort cũ:
  chênh E−U D7  = +2 pp,
  chênh E−U D30 = +10 pp,
  chênh E−U D60 = +13 pp.
```

Ngay cả trong cùng cohort, đây là **chênh quan sát theo thời gian**, không phải bằng chứng chiến dịch gây lift.

## 7. Kaplan–Meier: tận dụng phần quan sát của cohort mới mà không gán 0

### 7.1. Dựng risk set tại từng thời điểm

Để ước lượng D60 bằng cả hai cohort, giả sử **điều kiện censoring độc lập hợp lý trong mỗi nhóm** và một đường survival gộp đủ phù hợp qua hai cohort. Hãy dùng đơn hàng đầu tiên ở ngày 5, 20, 45:

| Nhóm E | `t` ngày | Đang at-risk ngay trước `t` | Conversion `d_t` | Censored `c_t` | Sống sót **chưa mua** sau thời điểm |
|:--|--:|--:|--:|--:|--:|
| E | **5** | **200** | **22** | 0 | `178/200=0,8900` |
| E | **20** | **178** | **28** | 0 | `150/200=0,7500` |
| E | **25** | **150** | 0 | **80** cohort mới chưa mua | `0,7500` (không đổi do censoring) |
| E | **45** | **70** | **15** cohort cũ | 0 | `0,7500×55/70≈0,589286` |

Từ `S_E(60)=0,589286`:

\[
\widehat F_E(60)
=1-0,589286
\approx41,0714\%.
\]

Nhóm U:

| Nhóm U | `t` ngày | Đang at-risk ngay trước `t` | Conversion `d_t` | Censored `c_t` | Sống sót chưa mua sau thời điểm |
|:--|--:|--:|--:|--:|--:|
| U | **5** | **200** | **18** | 0 | `182/200=0,9100` |
| U | **20** | **182** | **17** | 0 | `165/200=0,8250` |
| U | **25** | **165** | 0 | **85** cohort mới chưa mua | `0,8250` (không đổi do censoring) |
| U | **45** | **80** | **12** cohort cũ | 0 | `0,8250×68/80=0,70125` |

\[
\widehat F_U(60)
=1-0,70125
=29,8750\%.
\]

Chênh ước lượng theo đường Kaplan–Meier:

\[
\widehat F_E(60)-\widehat F_U(60)
\approx\boxed{+11,1964\text{ điểm phần trăm}}.
\]

**Đây là ước lượng từ mô hình có censoring**, không phải `65/200−47/200=+9 pp` và cũng không phải chênh mature-only `45/100−32/100=+13 pp`. Cả ba con số có mẫu số và giả định khác nhau.

### 7.2. Tại sao censoring không làm giảm survival ngay tại ngày 25?

Khách chưa mua vào ngày 25 **rời risk set** vì snapshot kết thúc theo dõi, **không phải** vì họ chuyển đổi hoặc đã churn. Vì vậy ở thời điểm 25:

```text
E trước censor: 150 người chưa mua, sau censor còn 70.
U trước censor: 165 người chưa mua, sau censor còn 80.

S(t) không đổi tại thời điểm chỉ có censoring.
Risk set cho conversion sau ngày 25 nhỏ đi.
```

Nếu gán 80 và 85 người ấy là “không bao giờ mua”, bạn vừa thêm một giả định không có bằng chứng. Nếu gán họ là “đã mua” cũng sai.

### 7.3. Tại sao KM D60 không nhất thiết bằng mature-only D60?

Đường KM lấy dữ liệu ngày 5,20 của **cả cohort cũ và mới**, sau đó ước lượng hazard ngày 45 chủ yếu từ **cohort cũ** vì người mới bị censor lúc 25. Kết quả **41,07% / 29,875%** khác mature-only **45% / 32%** do hai cohort có tỷ lệ mua sớm khác nhau.

Điều này **không chứng minh KM tốt hơn mature-only**. Nếu cohort mới có hành vi mua về sau khác, KM gộp có thể sai. Báo rõ:

- Bao nhiêu người còn ở risk set ở ngày 45?
- Đường conversion đã khác giữa cohort cũ/mới ở D7/D20 chưa?
- Giả định censoring hợp lý sau khi xét cohort/calendar/region không?
- Mô hình có hỗ trợ tới D60 hay tail chỉ do một cohort ít người?
- Có cần báo **mature-only** làm kết quả chính và KM là **phân tích độ nhạy** không?

### 7.4. Một khoảng tin cậy không giải quyết được confounding

Với mature-only D60 E45/100 và U32/100, sai số chuẩn hai tỷ lệ độc lập kiểu Wald để **minh họa**:

\[
SE(\hat p_E-\hat p_U)
=\sqrt{\frac{0,45(0,55)}{100}+
\frac{0,32(0,68)}{100}}
\approx0,06820.
\]

Khoảng 95% xấp xỉ cho chênh quan sát:

\[
0,13\pm1,96(0,06820)
\approx[-0,0037;\ 0,2637],
\]

tức **[-0,37; +26,37] điểm phần trăm**. Cỡ mẫu nhỏ khiến bất định rộng; phương pháp Wald là xấp xỉ, có lựa chọn CI tốt hơn và cần SE phù hợp khi có clustering.

**Ngay cả nếu CI không chứa 0, điều đó không tự biến so sánh E/U được phân phối theo thuật toán thành hiệu ứng nhân quả.** Tương quan do selection vẫn có thể tồn tại với mẫu rất lớn.

## 8. Attribution lag và conversion cohort — hai “đồng hồ” khác nhau

### 8.1. Conversion theo ngày mua hay theo ngày tiếp cận?

Có ít nhất ba lựa chọn tổ chức báo cáo:

| Trục thời gian | Câu hỏi chính | Hạn chế |
|:--|:--|:--|
| **Theo ngày `paid_at`** | Hôm nay phát sinh bao nhiêu đơn đã thanh toán? | Có thể do exposure từ nhiều ngày/tuần trước; sai khi so ngay với spend hôm nay. |
| **Theo cohort `t0` của cơ hội chiến dịch** | Người đủ điều kiện từ ngày X có bao nhiêu đơn trong D7/D30/D60? | Phải chờ đủ horizon, cohort mới còn thiếu dữ liệu. |
| **Theo điểm chạm attribution** | Bao nhiêu đơn được quy công cho click/view theo lookback và model? | Được quy công không đồng nghĩa thêm đơn nhờ chiến dịch; có thể double count giữa vendor. |

**Ví dụ:** khách chạm quảng cáo tại `t0`, mua ở `t0+45d`. Ngày đơn xuất hiện trên bảng doanh số kỳ mua; cohort t0 ghi nhận nó trong **D60**; last-click lookback 7 ngày tại t0 **không được tự gán** conversion đó nếu không có touch mới.

### 8.2. Lookback window không phải “thời gian người dùng có thể mua”

Nền tảng có thể quy định conversion được gán cho click trong **7 ngày** hoặc view trong **1 ngày**. Cửa sổ này là **quy tắc attribution**, không phải kết luận người dùng chắc không chịu ảnh hưởng của touch sau 7 ngày, và cũng không phải **cửa sổ đúng** cho bài toán “người dùng ra quyết định B2B trong 60 ngày”.

Để so sánh:

- Lưu **touch timestamp**, loại touch, campaign, account/customer ID trong phạm vi cho phép, cùng conversion timestamp.
- Chốt model `first-touch/last-touch/multi-touch` và click/view priority.
- Chốt `attribution_window` và policy xử lý cross-device, consent, missing identifiers.
- Tạo **conversion cohort metric độc lập** theo `t0` nếu câu hỏi là hành vi mua trong H ngày.
- Khi muốn **incrementality**, dùng randomization hoặc thiết kế nhân quả phù hợp, không thay bằng số attributed conversion.

### 8.3. Một ví dụ hành trình nhiều touch

| Thời điểm | Sự kiện | Điều dễ nhầm |
|:--|:--|:--|
| **Ngày 0** | Người A thấy impression của Campaign X | E tại t0, nhưng impression chưa chứng minh uplift. |
| **Ngày 12** | Người A tự tìm thương hiệu và xem nội dung hữu ích | Organic touch có thể được ghi. |
| **Ngày 40** | Người A click email chăm sóc hợp lệ | Một kênh khác cùng tham gia hành trình. |
| **Ngày 45** | Người A thanh toán | D60 cohort tính 1 order. |

Một model last-touch có thể quy cho email; first-touch có thể quy cho Campaign X; một nền tảng quảng cáo có thể vẫn báo conversion theo window riêng; còn **số đơn hợp lệ trên toàn doanh nghiệp chỉ có một**. Attribution thay đổi **phân bổ công trạng**, không làm thay đổi số giao dịch thật.

### 8.4. Attribution delay làm số hôm nay thay đổi ngày mai

Có hai loại delay cần tách:

1. **Decision lag:** `paid_at−t0` có thể 45 ngày; đến ngày 25, kết cục D60 chưa biết.
2. **Reporting lag:** đơn đã xảy ra nhưng event ingestion, refund settlement, identity linking hoặc vendor attribution backfill đến muộn.

Một cohort có thể đủ 60 ngày **theo lịch** nhưng chưa đủ **theo nguồn**. Hãy đặt `maturity=H+grace` hoặc một completeness watermark kiểm toán; không làm report FINAL chỉ vì ngày đã đi qua.

## 9. Đánh giá nhân quả: nhóm tiếp cận không phải nhóm được random

### 9.1. Tại sao chênh E/U không phải causal lift?

Ở ví dụ, nền tảng quyết định ai được impression tại t0 dựa trên nhiều tín hiệu. Một số tín hiệu đó có thể **cùng liên quan đến xác suất mua**:

```text
Ý định mua trước cơ hội ──> Được phân phối impression
            │
            └─────────────> Khả năng mua trong D60
```

Khi E và U khác **buying intent**, so E−U có thể cao ngay cả khi quảng cáo **không gây thêm** một đơn nào. Ngược lại, targeting có thể ưu tiên người khó chuyển đổi, làm E trông thấp hơn U dù quảng cáo thực có ích.

**Matching, regression hoặc propensity weighting** chỉ giảm sai lệch nếu có đủ covariates **trước t0**, có overlap/positivity và giả định không còn unmeasured confounding phù hợp. Chúng không thể bảo đảm nhân quả trong mọi trường hợp; phải báo sensitivity và hạn chế.

### 9.2. Các vấn đề khiến đo observational thất bại

| Rủi ro | Ví dụ | Cách kiểm |
|:--|:--|:--|
| **Selection do thuật toán phân phối** | Ads ưu tiên người có intent cao. | Đặc trưng trước t0, balance/overlap, cân nhắc holdout. |
| **Immortal-time bias** | E = từng thấy ad trong 60 ngày nhưng tính t0 từ signup. | Định nghĩa group tại t0 hoặc time-varying exposure. |
| **Later exposure crossover** | U bị ad tiếp cận sau t0. | Giữ baseline group, đo contamination, thiết kế holdout. |
| **Right-censoring** | Cohort mới chỉ 25 ngày nhưng đưa vào D60 denominator. | Mature-only hoặc survival với giả định rõ. |
| **Reporting lag** | Event mua ngày 30 tới warehouse ngày 33. | Grace/watermark, immutable as-of. |
| **Identity fragmentation** | Người xem trên mobile, mua desktop. | Identity policy, dedup, consent, đối soát CRM/backend. |
| **Repeated purchases** | Một khách tạo ba đơn hoặc retry webhook. | Đếm first valid paid order/account, lưu order_id. |
| **Cross-channel attribution** | Vendor X và Y cùng claim một đơn. | Conversion ID toàn doanh nghiệp, attribution model version. |
| **Calendar drift** | Cohort tháng 9 khác tháng 11 do giá/khuyến mại. | Phân tầng cohort, backtest, kiểm giả định tail. |
| **Post-treatment conditioning** | Chỉ giữ người mở email sau impression. | Tránh lọc outcome/sample theo biến chịu tác động sau t0. |

### 9.3. Khi nào nên khuyến nghị randomized holdout?

Nếu câu hỏi là **“chiến dịch có tạo thêm đơn trong 60 ngày không?”**, thiết kế tối ưu khi khả thi là randomize **tại eligibility trước khi phân phối**:

- **Arm A — ENABLE:** được phép nhận campaign theo chính sách bình thường.
- **Arm B — HOLDOUT:** bị suppress campaign đó trong window đã đăng ký; các yếu tố khác cố gắng giữ cân bằng.
- **Outcome primary:** `first_valid_paid_order_within_60d` kể từ **eligibility t0** trên **mọi tài khoản đã được phân**.
- **Estimate ITT:** `P(purchase D60 | ENABLE assignment)−P(purchase D60 | HOLDOUT assignment)`.

Đó là hiệu ứng của **chính sách cho phép chiến dịch** trên quần thể eligible, **không nhất thiết** là “hiệu ứng đối với riêng những người thật sự nhìn thấy một impression”. Đừng chia lift ITT cho exposure share để biến thành effect per exposed nếu không có giả định/thiết kế instrumental variables cụ thể.

## 10. Thiết kế randomized holdout khi cần quyết định có nên tăng ngân sách

### 10.1. Viết estimand trước khi thiết kế dashboard

**Câu hỏi:** “Nếu cho phép chiến dịch tiếp cận các tài khoản đủ điều kiện mới trong giai đoạn tuyển mẫu, tỷ lệ có đơn thanh toán hợp lệ trong 60 ngày từ lần đầu đủ điều kiện sẽ thay đổi bao nhiêu so với việc suppress chiến dịch đó?”

| Thành phần | Thiết kế minh họa |
|:--|:--|
| **Population** | Tài khoản B2B mới đủ điều kiện tại opportunity t0, chưa từng trả phí trước t0. |
| **Randomization** | Một lần/account ngay tại t0, 50% ENABLE_CAMPAIGN, 50% HOLDOUT. |
| **Treatment** | Cho phép nhận chiến dịch theo ngân sách, thuật toán và tần suất bình thường. |
| **Control** | Suppress **chính chiến dịch đang đánh giá**; kênh khác tiếp tục theo chính sách đã chốt. |
| **Primary KPI** | Tỷ lệ có **first valid paid order trong 60 ngày từ t0**, theo **assignment ITT**. |
| **Secondary** | D7/D30 purchase, time-to-purchase, first-value activation, số lead chất lượng, contribution margin. |
| **Guardrails** | CAC/incremental spend, fatigue/frequency, opt-out, complaints, fraud/refunds, cancellation, sales capacity. |
| **Maturity** | Tất cả tài khoản của phân tích cuối đã hết 60 ngày + ingestion/settlement grace đáng tin. |
| **Diagnostic** | SRM của assignment, exposure compliance, U/H contamination, conversion lag, missing outcomes, balance covariates trước t0. |
| **Quy tắc quyết định** | Uplift có ý nghĩa thực tế và đủ precision, nguồn dữ liệu đạt QA, guardrails không vượt ngưỡng chặn. |

**Lưu ý:** đây là **thiết kế thí nghiệm mới**, không phải hai nhóm E/U quan sát ở bộ dữ liệu 400 account. Không gọi nhóm U của ví dụ là holdout đã được randomized.

### 10.2. Cần khóa assignment trước exposure

Một trình tự hợp lệ:

```text
eligible opportunity t0
    → kiểm account chưa mua và điều kiện hợp lệ
    → random ENABLE/HOLDOUT, lưu assignment
    → mới quyết định phân phối campaign theo arm
    → chờ purchase outcome trong [t0,t0+60d)
    → chốt sau ingestion grace và đối soát
    → phân tích theo assignment (ITT)
```

**Sai thường gặp:** sau khi random tại t0, chỉ đưa vào primary những người thực sự thấy một impression hoặc tương tác với quảng cáo. Exposure có thể chịu tác động của arm, intent hoặc việc tải trang thành công, nên lọc ấy phá tính cân bằng ban đầu.

**Interference/crossover:** tài khoản HOLDOUT vẫn có thể gặp chiến dịch trên kênh khác, đồng nghiệp trong cùng doanh nghiệp xem quảng cáo, hoặc account dùng nhiều thiết bị. Phải xác định đơn vị random đủ cách ly (account, doanh nghiệp hoặc cụm) và theo dõi contamination. Nếu random theo công ty mà outcome theo account, tính power và sai số theo **cụm**, không theo số tài khoản độc lập.

### 10.3. Chọn 60 ngày hay 90 ngày?

Trong ví dụ, có conversion ở ngày 45 nên D7 có thể **đánh giá thiếu phần chuyển đổi đến muộn**. Nhưng lựa chọn D60 không thể chỉ dựa trên quan sát một bảng đẹp:

1. Xem phân phối **time-to-purchase** của nhiều cohort đủ hạn, theo loại khách hàng.
2. Xác định horizon phù hợp chu kỳ bán hàng, cash flow và kỳ ra quyết định.
3. Chốt primary và secondary **trước khi chạy**.
4. Nếu mua thường xảy ra sau ngày 60, cân nhắc D90/D120 hoặc survival endpoint định nghĩa phù hợp, cùng chi phí chờ kết quả.
5. Không mở rộng từ D30 lên D60 **sau khi thấy D30 không có ý nghĩa thống kê** rồi gọi đó là kiểm định chính không điều chỉnh.

Trong bài này, **D60** là primary minh họa; **D7/D30** là secondary để hiểu đường tích lũy và thời điểm tác động.

### 10.4. Power và cỡ mẫu khi purchase là outcome nhị phân

**Giả định thiết kế riêng**, không phải uplift đã quan sát từ E/U:

- Baseline holdout D60 `p_0=0,32`.
- Mức tăng nhỏ nhất có ý nghĩa kinh doanh (MDE) **+5 pp**, nên `p_1=0,37`.
- Phân 1:1 ở cấp tài khoản độc lập, `\alpha=0,05` hai phía, power `80\%`.
- Không dùng peeking hoặc multiple-primary testing không được hoạch định.

Với `\bar p=(p_0+p_1)/2=0,345`:

\[
n_{\mathrm{arm}}\approx
\frac{\left[
z_{1-\alpha/2}\sqrt{2\bar p(1-\bar p)}
+z_{1-\beta}\sqrt{p_0(1-p_0)+p_1(1-p_1)}
\right]^2}{(p_1-p_0)^2}.
\]

Thay `z_{0,975}\approx1,96`, `z_{0,80}\approx0,842`:

```text
n_arm ≈ 1.417,74 eligible account / arm.
Làm tròn lên: 1.418 / arm.
Tổng xấp xỉ: 2.836 account randomized.
```

Nếu có **400 eligible account/tuần** và chia 50/50, tương đương **200/arm/tuần**, tuyển đủ `1.418`/arm cần khoảng **8 tuần tuyển mẫu**, **sau đó chờ thêm 60 ngày từ t0 của tài khoản vào cuối cùng** cộng grace để kết quả chính chín. Nếu mẫu được random theo cụm, traffic thay đổi hoặc outcome có missing, phải tính lại thiết kế.

**Power không phải xác suất giả thuyết đúng.** Nó là xác suất quy tắc kiểm định sẽ phát hiện hiệu ứng trong những thử nghiệm lặp lại **nếu effect thật đúng bằng mức lập kế hoạch** và các giả định giữ được.

### 10.5. ROI và incrementality cần thêm thông tin kinh tế

Nếu randomized trial thực ước lượng **+5 pp D60** ổn định trên quần thể tương ứng, và khi rollout có **10.000 eligible account** tương tự:

```text
Incremental purchases theo giả định rollout:
  10.000 × 0,05 = 500 tài khoản mua thêm.

Giả sử incremental contribution / tài khoản mua thêm:
  400.000 VND, đã trừ chi phí biến đổi phù hợp.

Tăng contribution giả định:
  500 × 400.000 = 200.000.000 VND.

Giả sử incremental spend để triển khai chiến dịch:
  60.000.000 VND.

Incremental net contribution giả định:
  200.000.000 − 60.000.000 = 140.000.000 VND.
```

Đây là **bài toán kịch bản**, không phải ROI đo được. Cần tính **tác động trên chi phí, chất lượng đơn, refund, capacity, thời hạn CLV và cannibalization**. Nếu doanh nghiệp đã bỏ tiền để có conversion ở kênh khác, không coi toàn bộ revenue của người thuộc ENABLE là doanh thu tăng thêm.

## 11. Cách đọc báo cáo theo nhiều horizon mà không chọn kết quả có lợi

### 11.1. Dashboard nên tách ba tầng số liệu

| Tầng | Nội dung | Trạng thái |
|:--|:--|:--|
| **Descriptive observed** | Bất kỳ conversion đã thấy tại snapshot, count theo E/U, cohort và thời gian. | Có thể bao gồm người chưa đủ D60, phải có nhãn. |
| **Mature-only D_H** | `converted_within_H / eligible_with_full_H`, chốt theo cohort. | FINAL nếu nguồn và maturity đạt. |
| **Survival adjusted** | `1−S(H)` với risk set/censor, confidence interval và giả định. | MODELLED/ESTIMATED, không làm mờ giả định. |

Tách thêm một tầng khác nếu có **randomized experiment**: `ITT lift D60` theo assignment, có QC và CI riêng. Không đặt “modelled observational E−U” cạnh “experimental incremental lift” mà bỏ nhãn khác biệt phương pháp.

### 11.2. Maturity matrix phải xuất hiện cạnh biểu đồ

| Cohort | D7 | D30 | D60 |
|:--|:--|:--|:--|
| **01/09 (105 ngày quan sát)** | **FINAL** | **FINAL** | **FINAL** |
| **20/11 (25 ngày quan sát)** | **FINAL** | **PENDING** | **PENDING** |

Nếu chart hiển thị `0\%` tại D60 cho cohort mới thay vì **NULL**, người đọc có thể tưởng chiến dịch mới thất bại. Các hệ thống BI nên dùng **trạng thái** cùng `eligible_n, mature_n, event_n`, không chỉ một cột rate.

### 11.3. Phân khúc và chuẩn hóa phải dùng đặc trưng trước t0

Nếu E có nhiều tài khoản doanh nghiệp lớn, U nhiều doanh nghiệp nhỏ, D60 khác nhau có thể phản ánh segment mix. Có thể báo:

- E/U theo **quy mô account, ngành, địa lý, product plan, lịch sử nhu cầu** đã biết trước t0;
- Balance/overlap và sample size từng strata;
- Standardized comparison trên cơ cấu tham chiếu cố định;
- Survival stratified hoặc regression nếu giả định hợp lệ.

**Không** phân khúc theo “đã yêu cầu demo trong tuần sau quảng cáo” rồi coi đó là baseline segment. Demo có thể là trung gian do chiến dịch tác động; điều kiện hóa theo nó làm thay đổi câu hỏi nhân quả.

### 11.4. Không chọn horizon sau khi biết p-value

Nếu đã dự kiến báo D7, D30, D60:

- Chọn **một primary** (ví dụ D60) theo business decision.
- Nêu secondary, exploratory, adjustment cho multiple hypotheses khi phù hợp.
- Không báo “D60 là thành công duy nhất” rồi giấu D7/D30 hoặc đổi quy tắc dừng.
- Đọc **effect size, confidence interval, mẫu số, data maturity và guardrails**, không chỉ màu xanh của p-value.
- Nếu test chưa mature, báo tiến độ chất lượng nguồn, không kết luận kết quả cuối.

## 12. Python/pandas: dựng 400 tài khoản, tính mature rates và Kaplan–Meier

Đoạn dưới đây **tự sinh bộ dữ liệu giả định trong bài** để người học có thể đối chiếu từng số, sử dụng `pandas` và `numpy`; thêm `scipy` chỉ ở phần tính power. Trong quy trình biên soạn Worker, **không thực thi mã Python mẫu**, và dữ liệu không phải dữ liệu sản phẩm thật.

### 12.1. Tạo account-level sample, một đơn đầu tiên mỗi account

```python
from math import ceil, sqrt
import numpy as np
import pandas as pd
from scipy.stats import norm

SNAPSHOT = pd.Timestamp("2026-12-15T00:00:00Z")
HORIZON_DAYS = 60

# Mỗi tuple: (cohort, group, first-paid at day5, day20, day45).
# Cohort 20/11 chưa tới day45, nên n45=None, KHÔNG phải 0.
SPECS = [
    ("2026-09-01", "E", 10, 20, 15),
    ("2026-09-01", "U",  8, 12, 12),
    ("2026-11-20", "E", 12,  8, None),
    ("2026-11-20", "U", 10,  5, None),
]

rows = []
for cohort, group, n5, n20, n45 in SPECS:
    t0 = pd.Timestamp(f"{cohort}T00:00:00Z")
    for i in range(100):
        # Các nhóm mua là ba tập RỜI nhau.
        if i < n5:
            purchase_lag = 5
        elif i < n5 + n20:
            purchase_lag = 20
        elif n45 is not None and i < n5 + n20 + n45:
            purchase_lag = 45
        else:
            purchase_lag = None

        rows.append({
            "account_id": f"{cohort}-{group}-{i:03d}",
            "cohort": cohort,
            "group_at_t0": group,
            "t0_utc": t0,
            "first_paid_at": (
                t0 + pd.Timedelta(days=purchase_lag)
                if purchase_lag is not None else pd.NaT
            ),
        })

df = pd.DataFrame(rows)
df["first_paid_at"] = pd.to_datetime(
    df["first_paid_at"], utc=True
)
assert len(df) == 400
assert df["account_id"].is_unique
assert df.groupby(["cohort", "group_at_t0"]).size().eq(100).all()

# Độ dài cơ hội quan sát thực sự tại snapshot.
df["followup_days"] = (
    (SNAPSHOT - df["t0_utc"]).dt.total_seconds() / 86400
)
df["purchase_lag_days"] = (
    (df["first_paid_at"] - df["t0_utc"]).dt.total_seconds()
    / 86400
)
assert df.loc[
    df["cohort"].eq("2026-09-01"), "followup_days"
].eq(105).all()
assert df.loc[
    df["cohort"].eq("2026-11-20"), "followup_days"
].eq(25).all()
assert df["purchase_lag_days"].dropna().ge(0).all()
assert df.loc[
    df["first_paid_at"].notna(), "first_paid_at"
].le(SNAPSHOT).all()

# 1. Chỉ số "ever observed as-of": KHÔNG gọi là D60.
as_of_counts = (
    df.groupby("group_at_t0")["first_paid_at"]
    .agg(
        n="size",
        observed=lambda s: int(s.notna().sum())
    )
)
assert as_of_counts.loc["E"].tolist() == [200, 65]
assert as_of_counts.loc["U"].tolist() == [200, 47]

# 2. Naive partial D30: NGƯỜI CHƯA ĐỦ HẠN VẪN VÀO DENOM.
df["partial_d30_observed"] = (
    df["purchase_lag_days"].ge(0)
    & df["purchase_lag_days"].lt(30)
)
naive_d30 = (
    df.groupby("group_at_t0")["partial_d30_observed"]
    .agg(["size", "sum"])
)
assert naive_d30.loc["E"].tolist() == [200, 50]
assert naive_d30.loc["U"].tolist() == [200, 35]

# 3. Mature-only D7/D30/D60: filter theo follow-up H.
def mature_conversion_table(H):
    matured = df.loc[df["followup_days"].ge(H)].copy()
    matured["converted"] = (
        matured["purchase_lag_days"].ge(0)
        & matured["purchase_lag_days"].lt(H)
    )
    result = (
        matured.groupby("group_at_t0")["converted"]
        .agg(n="size", purchases="sum")
    )
    result["conversion_rate"] = (
        result["purchases"] / result["n"]
    )
    return result

expected = {
    7: {"E": (200, 22), "U": (200, 18)},
    30: {"E": (100, 30), "U": (100, 20)},
    60: {"E": (100, 45), "U": (100, 32)},
}
for H, e in expected.items():
    t = mature_conversion_table(H)
    for group, (n, buys) in e.items():
        assert int(t.loc[group, "n"]) == n
        assert int(t.loc[group, "purchases"]) == buys
    print(f"MATURE D{H}\\n", t)

# 4. Right-censoring cho H=60.
# Censor ở min(followup,60); nếu có mua trước đó:
# duration bằng ngày mua, event=True.
valid_event = (
    df["purchase_lag_days"].notna()
    & df["purchase_lag_days"].ge(0)
    & df["purchase_lag_days"].lt(HORIZON_DAYS)
    & df["purchase_lag_days"].le(df["followup_days"])
)
df["event"] = valid_event
df["duration_days"] = np.where(
    valid_event,
    df["purchase_lag_days"],
    np.minimum(df["followup_days"], HORIZON_DAYS),
)
assert df.loc[df["event"], "duration_days"].isin(
    [5., 20., 45.]
).all()
assert df.loc[
    ~df["event"], "duration_days"
].isin([25., 60.]).all()

# 5. Kaplan–Meier đơn giản, các sự kiện đồng thời
# được nhóm theo ngày, censor không làm giảm S(t).
def km_from_account_rows(sample):
    s = 1.0
    event_times = sorted(
        sample.loc[sample["event"], "duration_days"].unique()
    )
    steps = []
    for t in event_times:
        at_risk = int(sample["duration_days"].ge(t).sum())
        events = int((
            sample["event"]
            & sample["duration_days"].eq(t)
        ).sum())
        assert 0 < events <= at_risk
        s *= 1.0 - events / at_risk
        steps.append((t, at_risk, events, s, 1-s))
    return pd.DataFrame(steps, columns=[
        "day", "at_risk", "events", "survival", "conversion"
    ])

km_e = km_from_account_rows(
    df.loc[df["group_at_t0"].eq("E")]
)
km_u = km_from_account_rows(
    df.loc[df["group_at_t0"].eq("U")]
)
assert km_e["at_risk"].tolist() == [200, 178, 70]
assert km_e["events"].tolist() == [22, 28, 15]
assert km_u["at_risk"].tolist() == [200, 182, 80]
assert km_u["events"].tolist() == [18, 17, 12]

f60_e = float(km_e["conversion"].iloc[-1])
f60_u = float(km_u["conversion"].iloc[-1])
assert np.isclose(f60_e, 0.4107142857142857)
assert np.isclose(f60_u, 0.29875)
assert np.isclose(f60_e-f60_u, 0.1119642857142857)

day25_censored = df.loc[
    ~df["event"] & df["duration_days"].eq(25)
].groupby("group_at_t0").size()
assert day25_censored.to_dict() == {"E": 80, "U": 85}
print("Kaplan–Meier E:\\n", km_e)
print("Kaplan–Meier U:\\n", km_u)
print("KM estimated F60 E / U:", f60_e, f60_u)

# 6. Planning cho một thí nghiệm HOÀN TOÀN KHÁC:
# holdout baseline D60 32% và MDE +5pp lên 37%.
p0, p1 = 0.32, 0.37
zalpha, zpower = norm.ppf(0.975), norm.ppf(0.80)
pbar = (p0+p1)/2
n_arm = (
    zalpha*sqrt(2*pbar*(1-pbar))
    + zpower*sqrt(p0*(1-p0)+p1*(1-p1))
)**2 / (p1-p0)**2
assert ceil(n_arm) == 1418
print("Randomized holdout planning n/arm:", ceil(n_arm))
```

### 12.2. Đọc đúng output

- `df["account_id"].is_unique` bảo vệ grain một account; nếu raw orders có nhiều giao dịch/account, phải lọc **first valid paid** trước.
- `followup_days=105/25` bảo đảm phân biệt cohort đã chín D60 với cohort chưa chín.
- `naive_d30` dùng toàn bộ 200 account mỗi nhóm, **chỉ để cho thấy phép tính partial**; không dùng làm KPI chính thức.
- `mature_conversion_table(60)` chỉ có **100 tài khoản mỗi nhóm**, vì cohort mới chưa đủ 60 ngày.
- `km_from_account_rows` dùng thời gian từ t0 và risk set/censoring, không tự điều chỉnh confounding do exposure.
- Mọi `assert` chỉ kiểm số học của **dữ liệu dựng sẵn**; không xác minh tính đại diện hoặc tính đúng của tracking ngoài thực tế.
- `n_arm=1418` là cỡ mẫu sơ bộ cho **randomized experiment mới**, không làm hai nhóm E/U quan sát trở thành thử nghiệm.

### 12.3. Điều cần mở rộng cho dữ liệu thực

**Bảng eligible opportunity** cần một hàng/account với `t0, group/assignment, cohort, eligibility_version`. **Bảng orders** cần `order_id, account_id, paid_at_utc, order_status, refund_policy`, dedup và xác minh backend. **Bảng impression/click** cần timestamp và campaign ID để biết group E tại t0 cũng như later exposure; không dùng impression được ghi đến sau ngày mua để suy “đã được tiếp cận trước khi mua”.

Trong production, dùng timezone-aware timestamps, late-event watermarks, chính sách refund, unit randomization và account/company identities đã QA. Tính KM với library survival được kiểm chứng, Greenwood/bootstrap CI và kiểm assumption; code minimal ở đây chỉ minh họa tích hazard.

## 13. R cơ bản: tái tạo cohort, mature conversion và Kaplan–Meier

Mã R **base R** dưới đây dùng cùng bộ số 400 tài khoản, với event ngày 5/20/45 và administrative censor day 25/60. Không cần dataset ngoài, không thực thi mã trong quy trình biên soạn.

```r
snapshot <- as.POSIXct(
  "2026-12-15 00:00:00",
  format="%Y-%m-%d %H:%M:%S", tz="UTC"
)
specs <- data.frame(
  cohort=c("2026-09-01","2026-09-01",
           "2026-11-20","2026-11-20"),
  group=c("E","U","E","U"),
  n5=c(10L,8L,12L,10L),
  n20=c(20L,12L,8L,5L),
  n45=c(15L,12L,NA_integer_,NA_integer_),
  stringsAsFactors=FALSE
)

rows <- list()
k <- 0L
for (j in seq_len(nrow(specs))) {
  z <- specs[j, ]
  t0 <- as.POSIXct(
    paste(z$cohort, "00:00:00"),
    format="%Y-%m-%d %H:%M:%S", tz="UTC"
  )
  for (i in 0:99) {
    lag <- if (i < z$n5) {
      5L
    } else if (i < z$n5+z$n20) {
      20L
    } else if (!is.na(z$n45) &&
               i < z$n5+z$n20+z$n45) {
      45L
    } else {
      NA_integer_
    }
    paid_seconds <- if (is.na(lag)) NA_real_ else
      as.numeric(t0) + lag*86400
    k <- k+1L
    rows[[k]] <- data.frame(
      account_id=sprintf("%s-%s-%03d",z$cohort,z$group,i),
      cohort=z$cohort, group=z$group,
      t0=t0,
      first_paid=as.POSIXct(
        paid_seconds, origin="1970-01-01", tz="UTC"
      ),
      stringsAsFactors=FALSE
    )
  }
}
users <- do.call(rbind,rows)
stopifnot(nrow(users)==400, !anyDuplicated(users$account_id))

users$followup_days <- as.numeric(
  difftime(snapshot,users$t0,units="days")
)
users$purchase_lag <- as.numeric(
  difftime(users$first_paid,users$t0,units="days")
)
stopifnot(
  all(users$followup_days[users$cohort=="2026-09-01"]==105),
  all(users$followup_days[users$cohort=="2026-11-20"]==25)
)

# 1. Ever observed as-of snapshot (khác D60).
ever <- aggregate(
  !is.na(users$first_paid),
  by=list(group=users$group),FUN=sum
)
ever <- ever[order(ever$group), ]
stopifnot(identical(as.integer(ever$x),c(65L,47L)))

# 2. Mature-only rate cho mỗi horizon.
mature_table <- function(H) {
  z <- users[users$followup_days>=H, ]
  z$converted <- (
    !is.na(z$purchase_lag) &
    z$purchase_lag>=0 &
    z$purchase_lag<H
  )
  n <- table(z$group)
  conv <- tapply(as.integer(z$converted),z$group,sum)
  data.frame(
    group=names(n), n=as.integer(n),
    purchases=as.integer(conv),
    rate=as.numeric(conv/n),
    row.names=NULL
  )
}
d7 <- mature_table(7)
d30 <- mature_table(30)
d60 <- mature_table(60)
stopifnot(
  identical(d7$n,c(200L,200L)),
  identical(d7$purchases,c(22L,18L)),
  identical(d30$n,c(100L,100L)),
  identical(d30$purchases,c(30L,20L)),
  identical(d60$n,c(100L,100L)),
  identical(d60$purchases,c(45L,32L))
)

# 3. Censor ở min(followup,60).
users$event <- (
  !is.na(users$purchase_lag) &
  users$purchase_lag>=0 &
  users$purchase_lag<60 &
  users$purchase_lag<=users$followup_days
)
users$duration <- ifelse(
  users$event,users$purchase_lag,
  pmin(users$followup_days,60)
)
stopifnot(
  all(users$duration[users$event] %in% c(5,20,45)),
  all(users$duration[!users$event] %in% c(25,60))
)

# 4. Kaplan–Meier bằng product-limit tự minh họa.
km <- function(z) {
  times <- sort(unique(z$duration[z$event]))
  s <- 1
  result <- data.frame(
    day=numeric(0),at_risk=integer(0),
    events=integer(0),survival=numeric(0)
  )
  for (tt in times) {
    n_risk <- sum(z$duration>=tt)
    n_event <- sum(z$event & z$duration==tt)
    stopifnot(n_risk>=n_event,n_event>0)
    s <- s*(1-n_event/n_risk)
    result <- rbind(
      result,
      data.frame(day=tt,at_risk=n_risk,
                 events=n_event,survival=s)
    )
  }
  result
}
e <- km(users[users$group=="E", ])
u <- km(users[users$group=="U", ])
stopifnot(
  identical(as.integer(e$at_risk),c(200L,178L,70L)),
  identical(as.integer(e$events),c(22L,28L,15L)),
  identical(as.integer(u$at_risk),c(200L,182L,80L)),
  identical(as.integer(u$events),c(18L,17L,12L))
)
fE <- 1-tail(e$survival,1)
fU <- 1-tail(u$survival,1)
stopifnot(
  abs(fE-0.4107142857142857)<1e-12,
  abs(fU-0.29875)<1e-12
)
print(d7)
print(d30)
print(d60)
print(e)
print(u)
cat("KM D60 E:",fE,"U:",fU,"delta:",fE-fU,"\n")

# 5. Sample size planning cho holdout MDE +5pp:
p0 <- .32
p1 <- .37
zalpha <- qnorm(.975)
zpower <- qnorm(.80)
pbar <- (p0+p1)/2
n_arm <- (
  zalpha*sqrt(2*pbar*(1-pbar)) +
  zpower*sqrt(p0*(1-p0)+p1*(1-p1))
)^2/(p1-p0)^2
stopifnot(ceiling(n_arm)==1418)
cat("Randomized holdout estimated n/arm:",ceiling(n_arm),"\n")
```

**Lưu ý R:** phép tính KM ở đây chỉ là product-limit đơn giản cho một outcome. Với dữ liệu thật cần cân nhắc ties, truncation, competing risks, phân tầng cohort, variance, clustering, late events và library thống kê chuyên dụng; không dùng đoạn mã giả định này như một công cụ causal inference đã được xác nhận.

## 14. SQL: lấy first paid order và mẫu số mature mà không nhân tài khoản

Một hệ thống thực nên có:

| Bảng | Grain bắt buộc | Trường tối thiểu |
|:--|:--|:--|
| `campaign_eligible_opportunities` | Một lần eligibility t0 đầu tiên/account/experiment đã chốt | `account_id`, `eligible_at_utc`, `group_at_t0`, `cohort`, `eligibility_version`. |
| `canonical_paid_orders` | Một dòng/order ID logic sau xử lý retry | `order_id`, `account_id`, `paid_at_utc`, `paid_status`, refund/fraud policy. |
| `canonical_ad_touches` | Một dòng/touch ID | `touch_id`, `account_id`, `campaign_id`, `touch_at_utc`, `touch_type`. |
| `experiment_assignment` (nếu có holdout) | Một dòng/account cho experiment | `account_id`, `assigned_at_utc`, `variant_assigned`. |
| `source_watermarks` | Một dòng/source/snapshot | `data_complete_through_utc`, version, phương pháp late arrival. |

**Không nên join trực tiếp một account với nhiều impressions và nhiều orders rồi `COUNT(*)`**, vì phép join many-to-many có thể nhân số mua hàng. Cần chuẩn hóa **one row per eligible account** trước khi tính tỷ lệ; event/touch raw dành cho audit và attribution.

### 14.1. PostgreSQL minh họa với các bảng nguồn đã được chuẩn hóa

Query dưới đây dùng **ngày UTC ở t0**, lấy **first valid paid order sau t0**, tính số đủ thời hạn D7/D30/D60 và chuyển đổi đúng hạn. `snapshot` được khóa như bộ bài; ingestion grace mặc định **0 ngày trong ví dụ**, nhưng ở dữ liệu thật cần thêm quy tắc nguồn hoàn tất.

```sql
WITH report_params AS (
    SELECT
        TIMESTAMPTZ '2026-12-15 00:00:00+00'
            AS snapshot_at_utc
),
eligible AS (
    SELECT
        e.account_id,
        e.eligible_at_utc AS t0_utc,
        e.group_at_t0,
        (e.eligible_at_utc AT TIME ZONE 'UTC')::date
            AS cohort_utc
    FROM campaign_eligible_opportunities e
    CROSS JOIN report_params p
    WHERE e.is_eligible = TRUE
      AND e.eligible_at_utc < p.snapshot_at_utc
      AND e.group_at_t0 IN ('E','U')
      -- Đã kiểm unique account_id, một baseline opportunity.
      -- Nếu một account có nhiều opportunity, upstream
      -- phải cố định t0/experiment trước khi nhìn order.
),
per_account AS (
    SELECT
        e.*,
        p.snapshot_at_utc,
        o.first_paid_at
    FROM eligible e
    CROSS JOIN report_params p
    LEFT JOIN LATERAL (
        SELECT MIN(o.paid_at_utc) AS first_paid_at
        FROM canonical_paid_orders o
        WHERE o.account_id=e.account_id
          AND o.is_valid_paid = TRUE
          AND o.paid_at_utc >= e.t0_utc
          AND o.paid_at_utc < p.snapshot_at_utc
    ) o ON TRUE
),
flags AS (
    SELECT
        *,
        (t0_utc + INTERVAL '7 days'  <= snapshot_at_utc)
            AS matured_7,
        (t0_utc + INTERVAL '30 days' <= snapshot_at_utc)
            AS matured_30,
        (t0_utc + INTERVAL '60 days' <= snapshot_at_utc)
            AS matured_60,
        (first_paid_at IS NOT NULL
         AND first_paid_at < t0_utc + INTERVAL '7 days')
            AS conv_7,
        (first_paid_at IS NOT NULL
         AND first_paid_at < t0_utc + INTERVAL '30 days')
            AS conv_30,
        (first_paid_at IS NOT NULL
         AND first_paid_at < t0_utc + INTERVAL '60 days')
            AS conv_60
    FROM per_account
),
cohort_counts AS (
    SELECT
        cohort_utc, group_at_t0,
        COUNT(*) AS eligible_n,
        COUNT(*) FILTER (WHERE first_paid_at IS NOT NULL)
            AS ever_observed_n,
        COUNT(*) FILTER (WHERE matured_7) AS mature_7_n,
        COUNT(*) FILTER (WHERE matured_7 AND conv_7)
            AS converted_7_n,
        COUNT(*) FILTER (WHERE matured_30) AS mature_30_n,
        COUNT(*) FILTER (WHERE matured_30 AND conv_30)
            AS converted_30_n,
        COUNT(*) FILTER (WHERE matured_60) AS mature_60_n,
        COUNT(*) FILTER (WHERE matured_60 AND conv_60)
            AS converted_60_n
    FROM flags
    GROUP BY cohort_utc, group_at_t0
)
SELECT
    cohort_utc, group_at_t0, eligible_n, ever_observed_n,
    mature_7_n, converted_7_n,
    converted_7_n::numeric / NULLIF(mature_7_n,0)
        AS conversion_d7_mature,
    mature_30_n, converted_30_n,
    converted_30_n::numeric / NULLIF(mature_30_n,0)
        AS conversion_d30_mature,
    mature_60_n, converted_60_n,
    converted_60_n::numeric / NULLIF(mature_60_n,0)
        AS conversion_d60_mature
FROM cohort_counts
ORDER BY cohort_utc, group_at_t0;
```

**Kỳ vọng với dữ liệu bài nếu nhập đúng các hàng account-level:**

| Cohort | Nhóm | Eligible | Ever observed | D7 mature / converted | D30 mature / converted | D60 mature / converted |
|:--|:--|--:|--:|:--|:--|:--|
| **01/09** | E | **100** | **45** | **100 / 10** | **100 / 30** | **100 / 45** |
| **01/09** | U | **100** | **32** | **100 / 8** | **100 / 20** | **100 / 32** |
| **20/11** | E | **100** | **20** | **100 / 12** | **0 / 0 → NULL** | **0 / 0 → NULL** |
| **20/11** | U | **100** | **15** | **100 / 10** | **0 / 0 → NULL** | **0 / 0 → NULL** |

Không dùng `COALESCE(conversion_d60_mature,0)` cho cohort chưa chín. `NULL` có nghĩa **chưa thể kết luận**, không phải tỷ lệ chuyển đổi bằng 0%.

### 14.2. Những điều query này không tự làm

- Không xây Kaplan–Meier; muốn KM cần truyền **duration, event_flag, cohort và censor time** cấp account cho công cụ survival.
- Không bảo đảm các event thanh toán nguồn đã **mature theo watermark**, chỉ cho thấy đã qua calendar horizon. Cần áp quy tắc completeness hoặc `grace` từ nguồn.
- Không xây attribution theo impression/click; attribution có **touch/lookback/model** riêng.
- Không loại confounding do thuật toán chọn E; group E/U không random.
- Không xử lý multi-account business hoặc shared-company interference; metric contract phải xác định đúng entity.
- Không tự chặn post-treatment selection nếu bảng `eligible` đã bị lọc bằng dữ liệu sau t0.
- Không tự sửa đổi nếu có order refund/chargeback về sau; cần snapshot policy và restatement.

**Quan trọng:** Nếu chiến dịch được random hóa, hãy dùng `experiment_assignment.variant_assigned` thay `group_at_t0` trong primary ITT query. Người phân ENABLE nhưng không được delivered ad vẫn nằm trong denominator ENABLE.

## 15. Từ phát hiện đến bản khuyến nghị chiến dịch có điều kiện

### 15.1. Mẫu báo cáo dành cho product/marketing manager

> **Phạm vi:** 400 tài khoản có cơ hội quảng cáo tại t0, chia đều thành E (được phân phối impression) và U (không được phân phối tại t0), hai cohort 01/09 và 20/11/2026. Đây là **nhóm quan sát**, không randomized.  
> **Độ chín:** tại snapshot 15/12/2026 00UTC, cohort 01/09 đã đủ D60, cohort 20/11 mới 25 ngày nên chỉ đủ D7.  
> **Phát hiện:** D7 mature-only E **11%**, U **9%**; D30 chỉ cohort cũ E **30%**, U **20%**; D60 chỉ cohort cũ E **45%**, U **32%**.  
> **Ước lượng với censoring:** Kaplan–Meier gộp hai cohort cho D60 khoảng **41,07%** (E) và **29,88%** (U), chênh **11,20 pp**, phụ thuộc giả định censoring/độ tương đồng theo lịch.  
> **Giới hạn:** E/U không random; không thể gọi chênh trên là incremental lift. Ngày mua kéo dài và attribution window nền tảng không nhất thiết khớp D60.  
> **Hành động:** QA identity/first paid/maturity, phân tích conversion delay và segment trước t0, sau đó ưu tiên randomized holdout 60 ngày nếu cần đánh giá hiệu ứng chiến dịch trước khi tăng ngân sách.

**Không viết:** “Chiến dịch tạo ra thêm 13 đơn trên mỗi 100 tài khoản vì nhóm E D60 45% còn U 32%.” Đó là **chênh E/U quan sát trong cohort cũ**, chưa chứng minh đơn nào thực sự phát sinh thêm nhờ chiến dịch.

### 15.2. Chia rõ phần mô tả, suy luận và hành động

| Thành phần | Có thể nói | Chưa được phép nói |
|:--|:--|:--|
| **Định nghĩa và chất lượng** | “D60 của cohort 20/11 chưa đủ; nguồn đơn chỉ xác nhận tới snapshot.” | “Người cohort mới không mua D60.” |
| **Mô tả** | “Trong cohort cũ E45/100, U32/100.” | “E gây tăng 13 pp.” |
| **Modelled** | “KM D60 khoảng 41,07%/29,875% nếu giả định censoring hợp lý.” | “KM chứng minh hiệu quả nhân quả.” |
| **Attribution** | “Một đơn được gán cho kênh X theo lookback đã chọn.” | “Kênh X chắc chắn tạo thêm đơn đó.” |
| **Thử nghiệm** | “Random holdout giúp ước lượng ITT nếu QA/SRM/maturity đạt.” | “Chỉ người exposed trong arm ENABLE mới tính.” |
| **Kinh tế** | “Nếu lift ổn định và margin/spend đúng giả định, có thể ước lượng incremental value.” | “Attributed revenue = lợi nhuận tăng thêm.” |

### 15.3. Công việc kế tiếp có thể giao cụ thể

| Công việc | Ai thường chịu trách nhiệm | Kết quả có thể kiểm |
|:--|:--|:--|
| Đối soát paid order, refund và identity | Data engineering/Finance | Một first valid paid/account, late-event watermark. |
| Xây cohort t0 và maturity matrix | Analytics | Counts D7/D30/D60 với NULL cho cohort chưa chín. |
| Dựng conversion-delay curves | Analytics/DS | Time-to-purchase theo cohort, risk set, CI và cảnh báo assumption. |
| Kiểm exposure/opportunity logging | Marketing engineering | E/U được phân tại t0, ghi later touch và source completeness. |
| Kiểm cross-channel attribution | Marketing analytics | Conversion ID dedup, lookback và model version. |
| Thiết kế random holdout | Product/Experimentation/Marketing | Unit, trigger, sample, primary D60, guardrails, stopping. |
| Phân tích hiệu quả sau maturity | Analytics/Finance | ITT difference, CI, incremental contribution/cost, quyết định. |

### 15.4. Nếu không thể randomize

Có thể cân nhắc **geo holdout, staggered rollout, difference-in-differences, synthetic control hoặc observational weighting** tùy đơn vị, thời gian và nguồn dữ liệu. Mỗi lựa chọn mang giả định:

- Geo test cần vùng đủ độc lập, ít spillover và power cụm phù hợp.
- Difference-in-differences cần **parallel trends** phù hợp và kiểm tiền xu hướng, không tự đạt do chỉ có nhóm trước/sau.
- Matching/weighting cần **overlap** và không có confounding quan trọng chưa đo.
- Regression discontinuity cần ngưỡng assignment thật, không được bịa ngưỡng từ điểm số.

Những phương pháp này có thể cải thiện suy luận so với so hai group E/U trực tiếp, nhưng **không** tự làm được bằng chứng nhân quả nếu giả định không thể bảo vệ.

## 16. Bài tập tự kiểm tra: chiến dịch bán dịch vụ có chu kỳ 45 ngày

**Tình huống độc lập** với bảng 400 account ở mục 5. Một dịch vụ B2B có hai cơ hội eligibility cohort giống quy tắc của bài, snapshot `2026-12-15 00:00 UTC`. Hai nhóm E/U là **nhóm tiếp cận tại t0 do nền tảng phân phối**, không random; mọi account mới đều chưa có đơn trước t0. Đơn đầu tiên của các tài khoản được giả định chỉ xảy ra ở ngày 5, 20 và 45; các bucket là **tập người khác nhau**, một account mua tối đa một lần trong outcome binary.

| Cohort | Nhóm | Eligible | Đơn D5 | Đơn D20 | Đơn D45 | Theo dõi hiện có |
|:--|:--|--:|--:|--:|--:|:--|
| **01/09/2026** | E | **80** | **8** | **12** | **12** | **105 ngày**, đủ D60 |
| **01/09/2026** | U | **80** | **4** | **8** | **8** | **105 ngày**, đủ D60 |
| **20/11/2026** | E | **120** | **12** | **18** | **Chưa quan sát được** | **25 ngày**, chưa đủ D30/D60 |
| **20/11/2026** | U | **120** | **9** | **12** | **Chưa quan sát được** | **25 ngày**, chưa đủ D30/D60 |

Giả định event dữ liệu đã đầy đủ tới snapshot và trong ví dụ không có competing event. Khi dùng KM, các tài khoản chưa mua của cohort mới bị censor ở **ngày 25**; cohort cũ chưa mua bị censor hành chính ở **ngày 60**. Người đã mua trước censor đóng góp một event ở thời điểm mua.

**Câu hỏi:**

1. Định nghĩa **t0, E, U, D7, D30, D60**; giải thích vì sao E/U chưa phải causal experiment.
2. Tính tỷ lệ **“đã có đơn bất kỳ tới snapshot”** trên tổng 200 người mỗi nhóm và giải thích vì sao không được gọi đó là D60.
3. Nếu một analyst tính D30 “ngây thơ” bằng cách lấy đơn trong ngày 5 và 20 của cả hai cohort chia 200 account/nhóm, hãy tính tỷ lệ và nêu lỗi mẫu số.
4. Tính **D7 mature-only** dùng cả hai cohort; D30 và D60 mature-only dùng cohort nào? Tính chênh E−U theo điểm phần trăm.
5. Tính Kaplan–Meier D60 khi dùng cả hai cohort: risk set và event counts ở ngày 5,20,45, censor day25; cho `F_E(60),F_U(60)` và chênh pp. Nêu **một giả định** khiến con số này không nên dùng làm kết quả causal.
6. Một tài khoản E có touch ở t0 nhưng mua ngày 45. Nó có được tính trong **D60 cohort metric** không? Còn attribution click **7 ngày tính từ t0**, giả sử **không có touch nào khác**?
7. Đề xuất một randomized holdout để đo **incremental D60**. Nêu randomization unit, thời điểm phân, primary ITT, maturity và hai guardrails.
8. Với baseline holdout `p_0=25\%` và MDE `+5 pp` (treatment 30%), `\alpha=0,05` hai phía, power 80%, 1:1 random account độc lập; cần khoảng bao nhiêu account/arm theo công thức normal? Có thể dùng ngay cohort quan sát E/U để tuyên bố có hiệu ứng không?
9. Viết một kết luận ba câu: **số liệu được hỗ trợ**, **giới hạn do censoring và selection**, **bước kiểm nghiệm tiếp theo**.

## 17. Đáp án bài tập và phép kiểm số học

### 17.1. Chốt điều kiện, ngày và các mẫu số

**1. Định nghĩa:**

- `t0` là cơ hội phân phối quảng cáo của tài khoản đủ điều kiện tại ngày cohort.
- E = được phân phối impression ngay tại cơ hội t0; U = đủ điều kiện nhưng không nhận impression tại t0.
- D7/D30/D60 = có first valid paid order trong `[t0,t0+7d)`, `[t0,t0+30d)` hoặc `[t0,t0+60d)`.
- E/U **không random**; nhu cầu mua hoặc phân phối ad có thể gây confounding.

**2. Đã mua bất kỳ tới snapshot:**

```text
E:
  Cohort cũ: 8+12+12 = 32.
  Cohort mới: 12+18 = 30.
  Ever observed as-of = (32+30)/200 = 62/200 = 31,00%.

U:
  Cohort cũ: 4+8+8 = 20.
  Cohort mới: 9+12 = 21.
  Ever observed as-of = (20+21)/200 = 41/200 = 20,50%.
```

Hai nhóm có **200 account** nhưng bao gồm **80 account cũ có 105 ngày theo dõi** và **120 account mới chỉ 25 ngày**. Đây là snapshot ever observed, **không phải D60**.

**3. D30 “partial” dùng sai mẫu số:**

\[
\mathrm{E}_{\mathrm{partial\,D30}}
=\frac{8+12+12+18}{200}
=\frac{50}{200}=25\%.
\]

\[
\mathrm{U}_{\mathrm{partial\,D30}}
=\frac{4+8+9+12}{200}
=\frac{33}{200}=16,5\%.
\]

Chênh naïve **+8,5 pp**. Vấn đề: **120 người/cohort mới chưa có cơ hội hoàn tất D30**, nhưng bị tính như không mua nếu chưa có order. Chỉ mature-only hoặc survival phù hợp mới trả lời D30 một cách có hợp đồng.

### 17.2. Mature-only conversion cho từng horizon

**4. D7 cả hai cohort đã đủ:**

```text
E: (8+12)/(80+120) = 20/200 = 10,00%.
U: (4+9)/(80+120)  = 13/200 =  6,50%.
Chênh E−U = +3,50 pp.
```

**D30 chỉ cohort 01/09 đã đủ:**

```text
E: (8+12)/80 = 20/80 = 25,00%.
U: (4+8)/80  = 12/80 = 15,00%.
Chênh E−U = +10,00 pp.
```

**D60 chỉ cohort 01/09 đã đủ:**

```text
E: (8+12+12)/80 = 32/80 = 40,00%.
U: (4+8+8)/80   = 20/80 = 25,00%.
Chênh E−U = +15,00 pp.
```

Không lấy chênh `+15 pp` D60 của cohort cũ và `+3,5 pp` D7 của cả hai cohort rồi diễn giải đơn giản như tăng thêm tác động theo thời gian; **horizon và quần thể khác nhau**.

### 17.3. Kaplan–Meier của bài tập

**5. Risk set khi nhóm E/U gộp hai cohort:**

| Nhóm | Ngày | At-risk trước event | Events | Censored | `S(t)` sau ngày này |
|:--|--:|--:|--:|--:|--:|
| E | **5** | **200** | **20** | 0 | **0,9000** |
| E | **20** | **180** | **30** | 0 | **0,7500** |
| E | **25** | **150** | 0 | **90** người cohort mới chưa mua | **0,7500** |
| E | **45** | **60** | **12** | 0 | **0,7500×48/60 = 0,6000** |
| U | **5** | **200** | **13** | 0 | **0,9350** |
| U | **20** | **187** | **20** | 0 | **0,8350** |
| U | **25** | **167** | 0 | **99** người cohort mới chưa mua | **0,8350** |
| U | **45** | **68** | **8** | 0 | **0,8350×60/68≈0,736765** |

\[
\widehat F_E(60)=1-0,6000=40,00\%.
\]

\[
\widehat F_U(60)=1-0,736765\approx26,3235\%.
\]

Chênh `\widehat F_E-\widehat F_U\approx+13,6765` **điểm phần trăm**.

**Giới hạn:** sau day25, cohort mới chưa có dữ liệu, hazard ngày45 chỉ từ cohort cũ. Nếu hai cohort có quyết định mua theo lịch khác nhau, giả định independent censoring/pooled tail không phù hợp. Dù KM đúng theo giả định, E/U vẫn **không random**, không chứng minh quảng cáo tạo thêm 13,68 pp.

### 17.4. Attribution, holdout và power

**6. Touch tại t0, mua day45:**

- **D60 cohort:** **có**, nếu mua hợp lệ ở `t0+45d`.
- **D30 cohort:** **không**.
- **Click attribution 7 ngày** chỉ cho click tại t0 và không có touch sau đó: **không**, vì day45 ngoài lookback 7 ngày.
- Đây không phải bằng chứng chiến dịch không ảnh hưởng tới người mua; nó chỉ nói quy tắc attribution 7 ngày **không quy công** cho touch đó.

**7. Một randomized holdout hợp lệ:**

```text
Eligibility tại t0, account chưa mua trước t0.
Random 50/50 trước khi phân phối:
  ENABLE = đủ điều kiện nhận chiến dịch.
  HOLDOUT = suppress chính chiến dịch.

Primary ITT:
  Số account có first valid paid order trước t0+60d
  / toàn bộ account đã được random vào từng arm.

Maturity:
  Đủ 60 ngày sau t0 + ingestion/payment grace đã chốt.

Guardrails:
  Tỷ lệ refund/fraud hoặc hủy hợp đồng sớm.
  Incremental media spend/CAC, complaints hoặc opt-out.
```

Không phân tích primary chỉ trong **người thật sự có impression** sau random. Nếu có spillover giữa các account cùng doanh nghiệp, chọn randomization unit/SE theo cụm phù hợp.

**8. Cỡ mẫu thiết kế từ holdout baseline 25% lên 30%:**

\[
p_0=0,25,\qquad p_1=0,30,\qquad
\bar p=0,275,\qquad\delta=0,05.
\]

```text
z_(1-alpha/2)≈1,96, z_(power)≈0,842.
n_arm ≈ 1.250,72.
Làm tròn lên: 1.251 account/arm.
Tổng xấp xỉ: 2.502 account được random.
```

Đây là cỡ mẫu **sơ bộ** với độc lập account; random cụm, mất dữ liệu, conversion lag, multiple testing hoặc guardrail power có thể làm tăng số cần tuyển. Không dùng hai nhóm E/U quan sát làm bằng chứng causal dù đã có đủ D60.

**9. Mẫu kết luận:**

> “Trong dữ liệu mô phỏng, D7 mature-only của E/U là 10% và 6,5%; D60 chỉ cohort cũ lần lượt 40% và 25%. Cohort mới chỉ theo dõi 25 ngày nên không được đưa vào D60 theo cách gán người chưa mua thành thất bại, và E/U không random nên chênh quan sát không chứng minh tăng thêm đơn nhờ chiến dịch. Nên đối soát first paid/order identity, xem maturity và conversion lag, rồi chạy holdout được random tại cơ hội eligibility với primary ITT D60 và guardrails.”

### 17.5. Python ngắn để tự kiểm toán số học bài tập

```python
from math import ceil, sqrt
from scipy.stats import norm

# Cohort cũ: E/U n80; cohort mới: E/U n120.
old_E, old_U = (8,12,12), (4,8,8)
new_E, new_U = (12,18), (9,12)
assert sum(old_E)==32 and sum(old_U)==20
assert sum(new_E)==30 and sum(new_U)==21

ever_E = (sum(old_E)+sum(new_E))/200
ever_U = (sum(old_U)+sum(new_U))/200
assert (ever_E,ever_U)==(.31,.205)

partial_E = (sum(old_E[:2])+sum(new_E))/200
partial_U = (sum(old_U[:2])+sum(new_U))/200
assert (partial_E,partial_U)==(.25,.165)

d7_E = (old_E[0]+new_E[0])/200
d7_U = (old_U[0]+new_U[0])/200
d30_E = sum(old_E[:2])/80
d30_U = sum(old_U[:2])/80
d60_E = sum(old_E)/80
d60_U = sum(old_U)/80
assert (d7_E,d7_U)==(.10,.065)
assert (d30_E,d30_U)==(.25,.15)
assert (d60_E,d60_U)==(.40,.25)

# Kaplan–Meier sau censor ngày25, dùng hazard ngày45.
# E: ở ngày20 còn 150/200, censor90 → risk60 ở day45.
# U: ở ngày20 còn 167/200, censor99 → risk68 ở day45.
f60_E = 1 - (150/200)*(48/60)
f60_U = 1 - (167/200)*(60/68)
assert abs(f60_E-.40)<1e-12
assert abs(f60_U-.2632352941176471)<1e-12
assert abs(f60_E-f60_U-.1367647058823529)<1e-12

# Cỡ mẫu mới cho randomized holdout 25% -> 30%.
p0,p1=.25,.30
pa=(p0+p1)/2
za=norm.ppf(.975)
zb=norm.ppf(.80)
n = (
    za*sqrt(2*pa*(1-pa)) +
    zb*sqrt(p0*(1-p0)+p1*(1-p1))
)**2/(p1-p0)**2
assert ceil(n)==1251
print("Ever observed", ever_E,ever_U)
print("Mature D7/D30/D60", (d7_E,d7_U),
      (d30_E,d30_U), (d60_E,d60_U))
print("KM F60",f60_E,f60_U)
print("Planned randomized n/arm",ceil(n))
```

## 18. Checklist trước khi kết luận chiến dịch làm tăng chuyển đổi

- [ ] **Eligibility và t0** được chốt như nhau cho E/U; không chọn người “từng exposed trong tương lai” rồi quay lại tính t0 ở quá khứ.
- [ ] Nêu rõ **exposure group quan sát** hay **randomized assignment/holdout**, không gọi chung là treatment/control.
- [ ] Đơn vị là account, người dùng hay doanh nghiệp, có cơ chế identity và dedup cross-device rõ ràng.
- [ ] Nhóm tại t0 được cố định, và **later exposure/crossover** được ghi nhận thay vì đổi nhóm hậu nghiệm.
- [ ] Chỉ số mua là **first valid paid order**, đã xử lý retry, refund, fraud và status theo metric contract.
- [ ] Cửa sổ D7/D30/D60 có dạng **`[t0,t0+H)`**, đúng timezone và không bao gồm ranh giới cuối.
- [ ] Có `snapshot_at` và **watermark/ingestion grace**, không coi sự kiện đến muộn là không mua.
- [ ] Maturity matrix cho biết cohort nào đủ hạn D7, D30, D60; người chưa đủ không bị gán thành D60 failure.
- [ ] Báo **eligible_n, mature_n, converted_n** theo group/cohort, tránh bảng chỉ có mỗi tỷ lệ.
- [ ] Phân biệt **ever observed as-of**, **partial snapshot**, **mature-only D_H** và **KM modelled D_H**.
- [ ] Nếu dùng KM, có **event/censor definition, at-risk n, ties, competing risks**, giả định censoring và khoảng CI hợp lệ.
- [ ] Đã kiểm cohort mới có khác cohort cũ theo mùa vụ/giá/thiết bị trước khi dùng phần đuôi KM của cohort cũ đại diện cohort mới.
- [ ] Không suy **causal lift** từ E−U không random, kể cả khi p-value nhỏ hoặc sample lớn.
- [ ] Phân tích covariates chỉ dùng biến **trước t0** khi muốn giải thích confounding; không condition theo post-exposure response.
- [ ] **Conversion date cohort**, **attribution click/view window** và **experimental incremental conversion** được lưu thành ba metric khác nhau.
- [ ] Cross-channel dedup dùng **business order ID**, không cộng conversion do nhiều vendor cùng nhận công.
- [ ] Chọn **primary horizon** theo buying cycle từ trước, không đổi D7→D60 sau khi nhìn kết quả.
- [ ] Nếu chạy holdout: randomization unit/trigger, allocation, SRM, compliance, contamination và sample power được đăng ký trước.
- [ ] Phân tích primary **ITT trên tất cả assigned account**, không chỉ người có impression hoặc click.
- [ ] Thử nghiệm chỉ được đọc kết quả D60 khi **mọi account đủ 60 ngày + grace**, hoặc dùng thiết kế survival/sequential được đăng ký.
- [ ] Báo **effect size, CI, business contribution, incremental spend/CAC, guardrails** thay vì chỉ attributed ROAS.
- [ ] Lưu snapshot, metric definition/version, query, mã, randomization manifest, source QA và decision log để tái tạo.

**Ghi nhớ:** Khi người dùng cần nhiều tuần để quyết định mua, số **“đã chuyển đổi tới hôm nay”** không thể thay thế một tỷ lệ **D30/D60 được quan sát đủ hạn**. Trong ví dụ, E/U có **65/200 và 47/200** đơn đã thấy tới snapshot, nhưng **D60 mature-only** phải dùng cohort cũ với **45/100 và 32/100**, hoặc dùng mô hình survival khi có giả định censoring phù hợp. Chênh lệch giữa hai nhóm được nền tảng chọn phân phối quảng cáo **không tự chứng minh incrementality**. DATA_ANALYTICS cần khóa **mốc t0, nhóm baseline, cohort, cửa sổ chuyển đổi, độ chín, attribution rule và chất lượng đơn**, rồi mới đề xuất randomized holdout và đánh giá giá trị tăng thêm với guardrails.


