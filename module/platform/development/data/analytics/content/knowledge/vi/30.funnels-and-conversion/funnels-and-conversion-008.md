# Phân biệt biến động do lưu lượng với biến động do tỷ lệ chuyển đổi

> **Nguyên tắc:** Số chuyển đổi là kết quả của **quy mô cơ hội chuyển đổi** nhân với **xác suất/tỷ lệ chuyển đổi trên mỗi cơ hội**. Vì vậy, số booking tăng không chứng minh funnel hiệu quả hơn; ngược lại, tỷ lệ chuyển đổi giảm không nhất thiết làm tổng booking giảm. Khi phân tích cần tách rõ **traffic**, **conversion rate**, **cơ cấu nguồn traffic**, **các bước funnel** và **thay đổi do cách đo**, thay vì suy diễn từ một đường KPI tổng.

Bài thuộc chương **Funnel và chuyển đổi** của module **DATA_ANALYTICS**. Theo định hướng module, nhà phân tích chuyển câu hỏi kinh doanh thành kế hoạch phân tích, dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, nhằm đưa ra khuyến nghị có căn cứ. Nội dung ở đây tập trung vào việc **phân rã biến động KPI một cách chính xác về số học**, sau đó phân biệt phần mô tả được với phần còn cần kiểm định nhân quả.

**Sau khi học, bạn có thể:**

1. Định nghĩa `traffic`, `converted` và `CVR` trên **cùng một đơn vị cơ hội chuyển đổi** và cùng cửa sổ theo dõi.
2. Tách biến động số chuyển đổi thành **hiệu ứng lưu lượng** và **hiệu ứng tỷ lệ**, bằng phân rã theo thứ tự và phân rã đối xứng kiểu Shapley.
3. Đọc đúng **% thay đổi tương đối** so với **điểm phần trăm** và không cộng sai các tỷ lệ tăng trưởng.
4. Phân tích nguyên nhân tổng hợp khi **cơ cấu kênh thay đổi**; phân biệt *mix effect* với *within-channel rate effect*.
5. Hiểu vì sao kết quả phân rã phụ thuộc **cấp tổng hợp và quy tắc quy trách nhiệm**, không phải phép chứng minh nguyên nhân.
6. Phân biệt biến động **đầu funnel**, **tỷ lệ chuyển qua từng bước**, **số người/số phiên** và **attribution window**.
7. Tái hiện ví dụ bằng **Python/pandas**, **R**, SQL có kiểm tra khóa/mẫu số, và viết báo cáo quyết định đúng giới hạn dữ liệu.

**Dữ liệu trong bài là giả định phục vụ học tập**. Hai kỳ P0/P1 và kênh Organic/Paid không mô tả kết quả thực của bất kỳ công ty nào. Các tình huống phụ và ví dụ A/B được ghi rõ là **độc lập**, không cộng số liệu vào bộ dữ liệu chính.

## 1. Câu hỏi kinh doanh: booking tăng 10% có phải một chiến thắng?

Giả sử một nền tảng cho thuê có báo cáo:

- Kỳ **P0**: 10.000 phiên đủ điều kiện, **600 phiên** có ít nhất một booking hợp lệ.
- Kỳ **P1**: 12.000 phiên đủ điều kiện, **660 phiên** có ít nhất một booking hợp lệ.

Một bản tin chỉ nhìn số booking có thể viết:

> “Chuyển đổi tăng 10% sau khi nhóm sản phẩm thay đổi trang checkout; funnel đang tốt lên.”

Kết luận này **chưa đủ căn cứ**. Ta cần ít nhất ba câu hỏi:

1. **Traffic tăng bao nhiêu?** Có nhiều cơ hội booking hơn không?
2. **Trong mỗi 100 phiên đủ điều kiện, có bao nhiêu phiên chuyển đổi?** Funnel xử lý cơ hội đó tốt hơn hay kém đi?
3. **Traffic đến từ đâu?** Cơ cấu Organic/Paid, khách mới/cũ, thị trường, thiết bị hoặc chiến dịch đã đổi không?

Và một câu hỏi khác, nghiêm ngặt hơn:

4. **Điều gì gây ra sự thay đổi?** Đó có phải tác động của sản phẩm hay chỉ là mùa vụ, nguồn traffic và instrumentation? Phép phân rã số học **không tự trả lời** câu hỏi này.

## 2. Metric contract: mỗi conversion phải có một mẫu số tương thích

Trong bài, quy ước đơn vị là **phiên đủ điều kiện** (*eligible session*):

- `V_t`: số **session_id duy nhất** đủ điều kiện bắt đầu ở kỳ `t`. Đây là lưu lượng (*traffic*) theo phiên, **không** phải page views, raw events hay số người duy nhất.
- `B_t`: số **session_id** trong tập `V_t` có ít nhất một `booking_confirmed` hợp lệ, được quy attribution vào phiên trong **cửa sổ bảy ngày** kể từ lúc phiên bắt đầu.
- `r_t`: tỷ lệ chuyển đổi theo phiên (*session conversion rate*) `B_t/V_t`.
- `t=0` là P0, `t=1` là P1.

\[
\boxed{r_t=\frac{B_t}{V_t}},\qquad
\boxed{B_t=V_t r_t}.
\]

Vì mỗi phiên có kết quả nhị phân **đã chuyển đổi / chưa chuyển đổi**, ta có:

\[
0\le B_t\le V_t,\qquad 0\le r_t\le1,
\]

với điều kiện `V_t>0`.

**Cửa sổ và thời gian:** Hai kỳ P0/P1 trong ví dụ là hai **cohort phiên đã đủ bảy ngày theo dõi**. Một phiên thuộc kỳ theo **`session_started_at`**, không theo ngày collector nhận booking. Một booking được xác nhận sau ngày cuối kỳ vẫn được tính cho phiên thuộc kỳ ấy **nếu nằm trong bảy ngày attribution và được ghi nhận đủ**. Không bao gồm phiên chưa trưởng thành ở P1 trong denominator rồi mặc định chưa booking là thất bại.

### 2.1. Những mẫu số không được tráo nhau

| Tên chỉ số | Tử số | Mẫu số | Giải thích |
|---|---|---|---|
| **Session CVR** | Phiên có ≥1 booking hợp lệ | Phiên đủ điều kiện | Dùng trong ví dụ chính |
| **User CVR** | Người dùng đủ điều kiện có ≥1 booking | Người dùng đủ điều kiện | Một user có nhiều phiên vẫn tính một lần |
| **Booking/session** | Số booking hợp lệ | Phiên đủ điều kiện | Có thể lớn hơn session CVR nếu một phiên tạo nhiều booking |
| **Page-view conversion** | Tùy định nghĩa conversion | Page views | Không so trực tiếp với session CVR |
| **Checkout completion** | Phiên có booking sau checkout | Phiên đã bắt đầu checkout | Chỉ một bước sâu hơn trong funnel |
| **Revenue/session** | Doanh thu hợp lệ | Phiên đủ điều kiện | Không phải xác suất chuyển đổi |

Không đặt cùng nhãn “conversion rate” cho một ngày dùng `B/\text{sessions}` và ngày khác dùng `B/\text{users}`. Nếu unit thay đổi, mức tăng/giảm có thể chỉ phản ánh **đổi định nghĩa**.

### 2.2. Cẩn trọng với đơn vị và ngẫu nhiên hóa

Một user có thể tạo nhiều session trong cả hai kỳ. Phép phân rã `B=Vr` vẫn là đẳng thức **mô tả trên session**, nhưng khi kiểm định khác biệt hoặc đánh giá A/B gán theo user, **không** được coi mọi phiên là các quan sát độc lập. Hãy tính uncertainty theo **đơn vị gán / cụm user**, hoặc chuyển sang một outcome trên user theo kế hoạch.

## 3. Dữ liệu chính: hai kỳ, hai kênh, ba mốc funnel

Giả sử có hai kênh tương hỗ và bao phủ toàn bộ traffic: **Organic** và **Paid**. Mỗi phiên được gán **một kênh acquisition duy nhất** theo quy tắc attribution cố định khi vào cohort.

Bảng số liệu đã dedup theo session, đủ cửa sổ outcome:

| Kỳ | Kênh | Phiên đủ điều kiện `V` | Phiên checkout_start `K` | Phiên booking hợp lệ `B` | Session CVR `B/V` |
|---|---|---:|---:|---:|---:|
| **P0** | Organic | **6.000** | **1.200** | **480** | **8,00%** |
| P0 | Paid | **4.000** | **600** | **120** | **3,00%** |
| **P1** | Organic | **6.000** | **1.320** | **510** | **8,50%** |
| P1 | Paid | **6.000** | **780** | **150** | **2,50%** |

Ở mỗi hàng:

\[
0\le B\le K\le V.
\]

**Giả định riêng của ví dụ:** một phiên chỉ được tính tối đa **một lần tại mỗi bước**; mọi booking được gắn với checkout thuộc cùng phiên và các mốc có thứ tự nghiệp vụ hợp lệ; một phiên được gán một kênh; P0/P1 có cùng độ dài và cùng định nghĩa eligibility. Các điều kiện này phải được **kiểm tra**, không suy ra chỉ từ bảng tổng.

### 3.1. Tổng trên từng kỳ

| Kỳ | Traffic `V_t` | Checkout `K_t` | Converted sessions `B_t` | Session CVR `r_t` |
|---|---:|---:|---:|---:|
| **P0** | **10.000** | **1.800** | **600** | **6,00%** |
| **P1** | **12.000** | **2.100** | **660** | **5,50%** |
| **Chênh lệch P1−P0** | **+2.000** | **+300** | **+60** | **−0,50 điểm phần trăm** |

Đối soát:

\[
V_0=6.000+4.000=10.000,\quad
B_0=480+120=600,
\]

\[
V_1=6.000+6.000=12.000,\quad
B_1=510+150=660.
\]

\[
r_0=\frac{600}{10.000}=0{,}06,\qquad
r_1=\frac{660}{12.000}=0{,}055.
\]

**Hiện tượng chính:** số phiên chuyển đổi **tăng 60** nhưng xác suất chuyển đổi theo phiên **giảm từ 6,0% xuống 5,5%**.

### 3.2. Ba loại thay đổi không cùng đơn vị

**Số converted sessions:**

\[
\Delta B=660-600=\boxed{+60\text{ phiên chuyển đổi}},
\]

\[
\frac{\Delta B}{B_0}=\frac{60}{600}=\boxed{+10\%}.
\]

**Traffic:**

\[
\Delta V=12.000-10.000=\boxed{+2.000\text{ phiên}},
\]

\[
\frac{\Delta V}{V_0}=\frac{2.000}{10.000}=\boxed{+20\%}.
\]

**Conversion rate:**

\[
\Delta r=0{,}055-0{,}06=-0{,}005
=\boxed{-0{,}50\text{ điểm phần trăm}},
\]

\[
\frac{r_1-r_0}{r_0}
=\frac{-0{,}005}{0{,}06}
=\boxed{-8{,}33\%\text{ tương đối}}.
\]

**Không viết “CVR giảm 0,5%”** nếu muốn nói từ 6,0% tới 5,5%: đó là giảm **0,5 điểm phần trăm**, tương đương **8,33% tương đối** so với mức cũ.

## 4. Nhìn theo tỷ lệ nhân: tại sao +20% và −8,33% tạo +10%?

Đẳng thức:

\[
\frac{B_1}{B_0}
=\frac{V_1}{V_0}\times\frac{r_1}{r_0}
=\frac{12.000}{10.000}\times
  \frac{0{,}055}{0{,}06}.
\]

\[
=\boxed{1{,}20\times0{,}916\overline6=1{,}10}.
\]

Do vậy số phiên chuyển đổi tăng **10%**, không phải:

\[
20\%-8{,}33\%=11{,}67\%.
\]

Sai số **1,67 điểm phần trăm** trong phép cộng trực tiếp là vì hai tỷ lệ thay đổi **nhân nhau**, có thành phần tương tác. Viết đúng:

\[
\begin{aligned}
\frac{\Delta B}{B_0}
&=
\left(1+\frac{\Delta V}{V_0}\right)
\left(1+\frac{\Delta r}{r_0}\right)-1\\
&=20\%+(-8{,}33\%)
+20\%\times(-8{,}33\%)\\
&\approx10\%.
\end{aligned}
\]

Hình thức nhân hữu ích để nói về **tăng trưởng tương đối**. Nhưng khi đội kinh doanh hỏi “bao nhiêu phiên chuyển đổi tăng/giảm do từng thành phần?”, cần phân rã theo **đơn vị converted sessions**.

## 5. Phân rã chính xác theo điểm xuất phát: volume trước, rate sau

Từ `B=Vr`:

\[
\begin{aligned}
\Delta B
&=V_1r_1-V_0r_0\\
&=(V_1-V_0)r_0+V_1(r_1-r_0).
\end{aligned}
\]

Quy tắc này chọn **thứ tự giả định**:

1. Thay traffic từ `V_0` sang `V_1`, **giữ CVR cũ `r_0`**.
2. Sau đó thay CVR từ `r_0` sang `r_1`, **giữ traffic mới `V_1`**.

### 5.1. Bước traffic: nếu hiệu suất giữ nguyên

\[
\Delta B_{\mathrm{volume}}
=(12.000-10.000)\times0{,}06
=\boxed{+120}.
\]

Nếu có 12.000 phiên mà CVR **vẫn là 6%**, số chuyển đổi dự kiến theo **giả định giữ nguyên rate** là:

\[
B_{\mathrm{counterfactual}}=12.000\times0{,}06
=\boxed{720}.
\]

**720** là một **counterfactual số học**, không phải kết quả thử nghiệm nhân quả. Nó chỉ nói “nếu rate cũ áp lên traffic mới”.

### 5.2. Bước rate: so thực tế với counterfactual trên traffic mới

\[
\Delta B_{\mathrm{rate}}
=12.000\times(0{,}055-0{,}06)
=\boxed{-60}.
\]

Thực tế có **660** phiên chuyển đổi, thấp hơn mức **720** theo CVR cũ **60** phiên.

\[
\boxed{\Delta B=+120-60=+60}.
\]

**Cách diễn giải:** Quy mô traffic lớn hơn tạo ra **+120 conversion-equivalent opportunities** nếu giữ 6%; tỷ lệ chuyển đổi thấp hơn kéo kết quả xuống **−60**, nên ròng vẫn **+60**. Đây là mô tả theo **thứ tự phân rã đã định**, chưa xác định nguyên nhân rate giảm.

### 5.3. Đảo thứ tự cũng chính xác, nhưng ra phần đóng góp khác

Ta có thể thay rate **trước**, traffic **sau**:

\[
\Delta B=V_0(r_1-r_0)+(V_1-V_0)r_1.
\]

\[
=10.000(-0{,}005)+2.000(0{,}055)
=\boxed{-50+110=+60}.
\]

Bảng so sánh:

| Quy tắc phân rã | Đóng góp traffic | Đóng góp rate | Tổng |
|---|---:|---:|---:|
| Traffic trước, rate sau | **+120** | **−60** | **+60** |
| Rate trước, traffic sau | **+110** | **−50** | **+60** |

Cả hai là **đẳng thức đúng**, nhưng con số “đóng góp” phụ thuộc **thứ tự thay đổi giả định**. Vì vậy, không nên gọi một cột đơn lẻ là “tác động do marketing” hay “tác động do checkout” nếu chưa xác định mô hình nhân quả.

## 6. Phân rã đối xứng kiểu Shapley: chia đều thành phần tương tác

Một cách mô tả không ưu tiên thứ tự là lấy **trung bình hai chuỗi thay đổi** ở mục 5:

\[
\boxed{
\Delta B_{\mathrm{traffic}}
=(V_1-V_0)\frac{r_0+r_1}{2}
}
\]

\[
\boxed{
\Delta B_{\mathrm{rate}}
=(r_1-r_0)\frac{V_0+V_1}{2}
}
\]

Vì:

\[
(V_1-V_0)\frac{r_0+r_1}{2}
+
(r_1-r_0)\frac{V_0+V_1}{2}
=V_1r_1-V_0r_0.
\]

Đây là **phân rã Shapley-style cho hai yếu tố** của một hàm tích, bằng cách chia đều tương tác `\Delta V\Delta r` cho hai chiều.

### 6.1. Áp dụng bộ số chính

\[
\bar r=\frac{0{,}06+0{,}055}{2}
=0{,}0575.
\]

\[
\Delta B_{\mathrm{traffic}}
=2.000\times0{,}0575
=\boxed{+115\text{ phiên chuyển đổi}}.
\]

\[
\bar V=\frac{10.000+12.000}{2}=11.000.
\]

\[
\Delta B_{\mathrm{rate}}
=(-0{,}005)\times11.000
=\boxed{-55\text{ phiên chuyển đổi}}.
\]

\[
\boxed{+115-55=+60}.
\]

| Phương pháp | Traffic | Rate | Net |
|---|---:|---:|---:|
| Giữ rate P0 rồi đổi traffic | +120 | −60 | +60 |
| Giữ traffic P0 rồi đổi rate | +110 | −50 | +60 |
| **Đối xứng hai thứ tự** | **+115** | **−55** | **+60** |

**Nên chọn phương pháp theo câu hỏi:**

- Hỏi “nếu P1 vẫn giữ CVR P0, P1 sẽ có bao nhiêu conversions?” → `V_1r_0=720`, dùng **traffic-first counterfactual**.
- Hỏi “phân bổ chênh lệch tổng giữa hai nhân tử một cách cân bằng, không ưu tiên thứ tự?” → dùng **Shapley-style đối xứng**.
- Hỏi “thay đổi sản phẩm gây ra bao nhiêu conversion?” → **chưa trả lời được** từ bất kỳ phép chia số học nào; cần nhận diện nhân quả.

### 6.2. Khi dùng gần đúng log-change

Với `V,r,B>0`, ta có:

\[
\log B_1-\log B_0
=(\log V_1-\log V_0)+(\log r_1-\log r_0).
\]

Đây là đẳng thức **chính xác trên log scale**, hữu ích để mô tả phân rã **tỷ lệ tăng trưởng**. Nhưng kết quả ở **log point**, không tự là số **phiên chuyển đổi**; đừng cộng nó vào waterfall bằng đơn vị booking.

Nếu rate bằng 0 ở một kỳ, log không xác định; khi đó dùng cách phân rã khác và nêu rõ trường hợp mẫu nhỏ.

## 7. Ba bước funnel: traffic tổng, vào checkout, hoàn tất checkout

Bộ số chính có ba mốc:

```mermaid
flowchart LR
    A["Eligible sessions (V)"] --> B["Checkout-start sessions (K)"]
    B --> C["Booking-confirmed sessions (B)"]
```

Ta có đẳng thức:

\[
\frac BV=\frac KV\times\frac BK.
\]

Đặt:

- `q=K/V`: tỷ lệ **bắt đầu checkout** trên eligible sessions.
- `c=B/K`: tỷ lệ **có booking xác nhận** trên checkout-start sessions, theo cùng attribution contract.

| Kỳ | `K/V` vào checkout | `B/K` hoàn tất checkout | `(K/V)(B/K)=B/V` |
|---|---:|---:|---:|
| **P0** | 1.800/10.000 = **18,00%** | 600/1.800 = **33,33%** | **6,00%** |
| **P1** | 2.100/12.000 = **17,50%** | 660/2.100 = **31,43%** | **5,50%** |

Như vậy:

- **Số checkout starts tăng 300**: 1.800→2.100 (**+16,67%**).
- Nhưng **tỷ lệ vào checkout giảm 0,50 điểm phần trăm**: 18,0%→17,5%.
- **Tỷ lệ hoàn tất sau khi bắt đầu checkout cũng giảm** khoảng **1,90 điểm phần trăm**: 33,33%→31,43%.
- Số booking vẫn tăng vì lượng cơ hội đầu funnel tăng.

### 7.1. Không cộng các bước dưới dạng “điểm phần trăm cuối funnel”

Từ `q=18\%` và `c=33{,}33\%`, conversion cuối là:

\[
r=q\times c\approx0{,}18\times0{,}3333=6\%,
\]

**không** phải `18\%+33{,}33\%=51{,}33\%`.

Tương tự, không cộng trực tiếp hai mức giảm điểm phần trăm của `q` và `c` để báo CVR cuối giảm bao nhiêu. Các tỷ lệ có **mẫu số khác nhau** và liên kết bằng **phép nhân**.

### 7.2. Chẩn đoán theo bước nhưng không bỏ qua thành phần traffic

Nếu marketing tăng sessions rất mạnh, cả số checkout start và số booking có thể tăng **dù tỷ lệ ở hai bước giảm**. Vì vậy biểu đồ nên hiển thị cùng lúc:

- `V` theo kỳ;
- `K/V`;
- `B/K`;
- `B/V`;
- `B` và kết quả kinh doanh.

**Đừng dùng một đồ thị chỉ có funnel counts rồi kết luận trải nghiệm từng bước tốt hơn.**

## 8. Phân rã theo kênh: rate tổng chịu ảnh hưởng của cơ cấu traffic

Tỷ lệ chung là trung bình **có trọng số theo traffic** của tỷ lệ từng kênh:

\[
r_t=\sum_{g} w_{g,t}r_{g,t},
\]

với `g` là Organic hoặc Paid và:

\[
w_{g,t}=\frac{V_{g,t}}{V_t},
\qquad\sum_gw_{g,t}=1.
\]

### 8.1. Tỷ trọng kênh và hiệu suất riêng

| Kênh | Share traffic P0 | CVR P0 | Share traffic P1 | CVR P1 |
|---|---:|---:|---:|---:|
| **Organic** | 6.000/10.000 = **60%** | **8,0%** | 6.000/12.000 = **50%** | **8,5%** |
| **Paid** | 4.000/10.000 = **40%** | **3,0%** | 6.000/12.000 = **50%** | **2,5%** |
| **Tổng** | **100%** | **6,0%** | **100%** | **5,5%** |

P0:

\[
r_0=0{,}60(0{,}08)+0{,}40(0{,}03)
=0{,}048+0{,}012=\boxed{0{,}06}.
\]

P1:

\[
r_1=0{,}50(0{,}085)+0{,}50(0{,}025)
=0{,}0425+0{,}0125=\boxed{0{,}055}.
\]

**Organic tăng CVR từ 8,0% lên 8,5%**, Paid giảm từ 3,0% xuống 2,5%, và tỷ trọng Paid tăng từ **40% lên 50%**. Vì Paid có CVR thấp hơn Organic trong cả hai kỳ, **dịch chuyển cơ cấu** có thể kéo CVR tổng đi xuống.

**Không gọi Paid là “khách hàng kém chất lượng” từ bảng này**: paid/organic có quần thể, mục đích, attribution và chi phí khác nhau; cần phân tích giá trị ròng, incrementality và chất lượng tracking.

## 9. Tách rate tổng thành mix effect và within-channel effect

Vì `r_t=\sum_gw_{g,t}r_{g,t}`, ta có phân rã đối xứng:

\[
\boxed{
\Delta r_{\mathrm{mix}}
=\sum_g(w_{g,1}-w_{g,0})
\frac{r_{g,0}+r_{g,1}}2
}
\]

\[
\boxed{
\Delta r_{\mathrm{within}}
=\sum_g(r_{g,1}-r_{g,0})
\frac{w_{g,0}+w_{g,1}}2
}
\]

Và:

\[
\boxed{\Delta r=\Delta r_{\mathrm{mix}}+\Delta r_{\mathrm{within}}}.
\]

Đây là **phân rã hai nhân tố đối xứng** của **CVR có trọng số**, dùng cùng tập nhóm qua hai kỳ. Nó mô tả rate giảm bao nhiêu do **phân bố tỷ trọng khác** và **rate thay đổi trong từng nhóm**, không chứng minh nguyên nhân của biến động từng rate.

### 9.1. Tính phần mix

Organic có:

\[
\Delta w_O=0{,}50-0{,}60=-0{,}10,
\quad \bar r_O=(0{,}08+0{,}085)/2=0{,}0825.
\]

Paid có:

\[
\Delta w_P=0{,}50-0{,}40=+0{,}10,
\quad \bar r_P=(0{,}03+0{,}025)/2=0{,}0275.
\]

\[
\begin{aligned}
\Delta r_{\mathrm{mix}}
&=(-0{,}10)(0{,}0825)+(0{,}10)(0{,}0275)\\
&=-0{,}00825+0{,}00275\\
&=\boxed{-0{,}0055=-0{,}55\text{ điểm phần trăm}}.
\end{aligned}
\]

**Diễn giải:** Dịch tỷ trọng traffic từ kênh có rate cao sang kênh có rate thấp kéo CVR tổng xuống khoảng **0,55 điểm phần trăm** theo quy tắc phân rã đối xứng.

### 9.2. Tính phần thay đổi rate bên trong kênh

Organic:

\[
\Delta r_O=0{,}085-0{,}08=+0{,}005,\quad
\bar w_O=(0{,}60+0{,}50)/2=0{,}55.
\]

Paid:

\[
\Delta r_P=0{,}025-0{,}03=-0{,}005,\quad
\bar w_P=(0{,}40+0{,}50)/2=0{,}45.
\]

\[
\begin{aligned}
\Delta r_{\mathrm{within}}
&=(+0{,}005)(0{,}55)+(-0{,}005)(0{,}45)\\
&=+0{,}00275-0{,}00225\\
&=\boxed{+0{,}0005=+0{,}05\text{ điểm phần trăm}}.
\end{aligned}
\]

Tổng:

\[
\boxed{-0{,}55+0{,}05=-0{,}50\text{ điểm phần trăm}}.
\]

| Thành phần biến động CVR tổng | Đóng góp |
|---|---:|
| **Mix effect** | **−0,55 điểm phần trăm** |
| **Within-channel rate effect** | **+0,05 điểm phần trăm** |
| **CVR tổng P1−P0** | **−0,50 điểm phần trăm** |

**Thông điệp:** Nếu chỉ nhìn CVR tổng giảm, ta có thể đề xuất “sửa checkout mọi nơi”. Nhưng phân rã cho thấy **thay đổi cơ cấu traffic** là một thành phần lớn, trong khi rate Organic tăng và rate Paid giảm. Hướng điều tra hợp lý là **nguồn/cơ cấu Paid**, tỷ lệ rời ở bước checkout của Paid, và cách attribution — chưa phải kết luận nguyên nhân.

### 9.3. Sự khác nhau giữa “mix” và “within” phụ thuộc cách chuẩn hóa

Nếu cố định trọng số **P0**, mức rate giả định áp lên mix cũ nhưng dùng rates P1 là:

\[
r_{\mathrm{P1|mixP0}}
=0{,}60(0{,}085)+0{,}40(0{,}025)
=\boxed{0{,}061=6{,}10\%}.
\]

Nó **cao hơn 6% của P0 0,10 điểm phần trăm**, dù observed rate P1 chỉ 5,5%.

Nếu cố định mix **P1** nhưng dùng rates P0:

\[
r_{\mathrm{P0|mixP1}}
=0{,}50(0{,}08)+0{,}50(0{,}03)
=\boxed{0{,}055=5{,}50\%}.
\]

Hai counterfactual khác nhau vì lựa chọn mix tham chiếu. Phân rã đối xứng trung bình các đường thay đổi, thay vì chọn một trọng số đặc quyền. **Không dùng tỷ lệ chuẩn hóa 6,10% như một rate thực đã quan sát**: đó là giá trị giả định để so cấu trúc.

## 10. Phân rã booking theo từng kênh sẽ phân bổ “traffic effect” khác

Thay vì tổng hợp toàn hệ thống trước, ta có thể phân rã từng kênh:

\[
\Delta B_g=
(V_{g,1}-V_{g,0})\bar r_g
+(r_{g,1}-r_{g,0})\bar V_g.
\]

### 10.1. Organic

Organic có `V:6.000\to6.000`, `r:8,0\%\to8,5\%`:

\[
\Delta B_{O,\mathrm{traffic}}
=(6.000-6.000)\times0{,}0825=0,
\]

\[
\Delta B_{O,\mathrm{rate}}
=(0{,}085-0{,}08)\times6.000=\boxed{+30}.
\]

Số booking Organic: `510-480=+30`.

### 10.2. Paid

Paid có `V:4.000\to6.000`, `r:3,0\%\to2,5\%`:

\[
\Delta B_{P,\mathrm{traffic}}
=2.000\times(0{,}03+0{,}025)/2
=\boxed{+55},
\]

\[
\Delta B_{P,\mathrm{rate}}
=(-0{,}005)\times(4.000+6.000)/2
=\boxed{-25}.
\]

Số booking Paid: `150-120=+30`.

### 10.3. So hai cấp phân rã

| Cấp phân rã Shapley-style | Traffic | Rate | Tổng ΔB |
|---|---:|---:|---:|
| **Tính ở cấp tổng `B=Vr`** | **+115** | **−55** | **+60** |
| **Tính theo từng kênh rồi cộng** | **+55** | **+5** | **+60** |

**Vì sao khác nhau đến 60 phiên ở cột traffic?** Vì phân rã **ở cấp tổng** xem 2.000 phiên bổ sung ở **rate gộp bình quân 5,75%**; phân rã **ở cấp kênh** biết toàn bộ 2.000 phiên bổ sung đều ở **Paid có rate 2,5–3,0%**, nên chỉ gán **55** conversions cho phần tăng volume. Ảnh hưởng **dịch chuyển mix** được gộp vào các cột khác nhau tùy cách mô hình hóa.

Đây là điểm rất quan trọng:

> **Tổng chênh lệch +60 là bất biến về số học. Các thành phần “do traffic” và “do CVR” không có một giá trị duy nhất nếu chưa nêu rõ cấp phân rã và định nghĩa mix.**

Không được chọn cấp/phương pháp chỉ vì nó kể một câu chuyện thuận lợi cho một bộ phận. Chốt phương pháp và bảng đối soát trong metric contract.

## 11. Tình huống độc lập: mọi kênh đều cải thiện rate nhưng tổng CVR vẫn giảm

**Không cộng bảng ở mục này với bộ số P0/P1 chính.** Xét một ví dụ khác có hai kênh:

| Kỳ | Kênh | Traffic | Converted | CVR |
|---|---|---:|---:|---:|
| **Q0** | Organic | **8.000** | **640** | **8%** |
| Q0 | Paid | **2.000** | **40** | **2%** |
| **Q1** | Organic | **4.000** | **360** | **9%** |
| Q1 | Paid | **8.000** | **240** | **3%** |

**Cả hai kênh đều cải thiện +1 điểm phần trăm**, nhưng:

\[
r_{Q0}=\frac{640+40}{8.000+2.000}
=\frac{680}{10.000}=\boxed{6{,}8\%},
\]

\[
r_{Q1}=\frac{360+240}{4.000+8.000}
=\frac{600}{12.000}=\boxed{5{,}0\%}.
\]

Tỷ lệ chung **giảm 1,8 điểm phần trăm** dù trong mỗi kênh đều tăng. Vì tỷ trọng traffic chuyển mạnh từ Organic (rate cao) sang Paid (rate thấp), kết quả tổng đảo chiều với diễn biến từng nhóm — một dạng **Simpson's paradox**.

### 11.1. Đối soát mix / within trong ví dụ Q

Share Organic thay đổi từ **80%** sang **33,33%**, Paid từ **20%** sang **66,67%**. Rate Organic `8\%\to9\%`, Paid `2\%\to3\%`.

Phân rã đối xứng:

\[
\Delta r_{\mathrm{within}}
=(+0{,}01)\left(
\frac{0{,}80+1/3}{2}
+\frac{0{,}20+2/3}{2}
\right)
=\boxed{+1{,}00\text{ điểm phần trăm}}.
\]

Vì share tăng/giảm cộng bằng 0, phần mix là:

\[
\Delta r_{\mathrm{mix}}
=\boxed{-2{,}80\text{ điểm phần trăm}}.
\]

\[
\boxed{+1{,}00-2{,}80=-1{,}80\text{ điểm phần trăm}}.
\]

Số converted sessions cũng giảm:

\[
B_{Q1}-B_{Q0}=600-680=\boxed{-80},
\]

dù traffic tăng `10.000\to12.000` (**+20%**). Theo phân rã **traffic trước, rate sau**:

\[
+2.000(0{,}068)+12.000(0{,}05-0{,}068)
=+136-216=\boxed{-80}.
\]

**Bài học:** Bảng kênh có thể đổi kết luận về xu hướng tổng mà không có dữ liệu sai. Nhưng Simpson's paradox là một **hiện tượng tổng hợp**, không tự chứng minh bất kỳ thay đổi có tác động nhân quả.

## 12. Phân biệt “traffic quality”, thay đổi mix và biến động CVR thật

Dùng `r=B/V` không đồng nghĩa xác suất chuyển đổi của từng người không đổi khi traffic tăng. Các kênh có thể dẫn tới **quần thể cơ hội khác nhau**:

- Paid campaign mới nhắm người **đầu phễu**, còn Organic có nhiều người tìm kiếm có ý định booking cao.
- Một thị trường mới có mức giá/tồn kho khác.
- Tỷ trọng khách mới tăng; khách mới thường trải qua nhiều bước hơn trước khi booking.
- Người dùng quay lại nhiều phiên hơn làm mẫu số sessions tăng nhưng người unique không tăng tương ứng.
- Cơ cấu thiết bị, thời gian trong tuần, search intent hoặc inventory thay đổi.
- Tracking session/cookie hoặc attribution source đổi sau release.

Khi một rate tổng giảm, nên kiểm tra **đồng thời**:

1. `V` và `B` theo toàn hệ thống.
2. `V_g`, `B_g`, `r_g`, `w_g` theo các nhóm được định trước.
3. Những thay đổi trong **định nghĩa eligible**, tracking và cửa sổ attribution.
4. Biến động **bước funnel nào**: traffic→checkout, checkout→booking.
5. Các chỉ số **giá trị kinh doanh**: revenue, margin, CAC, refund, cancellation và complaint.

Một cơ cấu traffic rẻ hơn/đắt hơn hoặc ít sẵn sàng mua hơn có thể làm CVR tổng giảm, nhưng vẫn có **lợi nhuận tăng**; không ra quyết định chỉ từ rate.

## 13. Ba phương pháp chuẩn hóa: chọn cách theo câu hỏi

| Mục tiêu | Cách tính | Khi báo cáo |
|---|---|---|
| **Giữ rate P0 trên traffic P1** | `V_1r_0=720` | Cho biết kỳ P1 dự kiến có bao nhiêu conversion nếu rate tổng cũ áp lên volume mới |
| **Giữ mix P0, thay rate từng kênh P1** | `\sum_gw_{g,0}r_{g,1}=6{,}10\%` | So rate “trên cùng cơ cấu kênh cũ” |
| **Giữ mix P1, thay rate từng kênh P0** | `\sum_gw_{g,1}r_{g,0}=5{,}50\%` | So rate baseline trên traffic composition hiện tại |
| **Trung bình hai thứ tự (Shapley-style)** | Tổng ΔB `+115-55=+60`; rate mix `-0{,}55` pp, within `+0{,}05` pp | Muốn chia tương tác đối xứng, không ưu tiên một kỳ |
| **Phân rã từng kênh rồi cộng** | Traffic `+55`, rate `+5` | Muốn đo đóng góp theo traffic cụ thể của từng kênh |

**Đặc biệt:** Khi hai nhóm không tồn tại ở một kỳ (kênh mới, nước mới), công thức có thể thiếu rate ở nhóm/kỳ đối chiếu. Không điền `r=0` tự tiện; cần định nghĩa phương pháp decomposition có **entry/exit groups**, báo phần không so được hoặc dùng thiết kế riêng.

Nếu mục tiêu là **causal effect** của một chiến dịch, cần dữ liệu nhận diện (randomization hoặc quasi-experiment đáng tin); chuẩn hóa và decomposition một mình **không loại confounding**.

## 14. Biến động theo ngày, lịch và mùa vụ

So **một thứ Hai** với **một Chủ nhật** hoặc hai kỳ không cùng độ dài có thể khiến traffic trông tăng/giảm vì khác ngày trong tuần. Với phân tích mô tả đáng tin:

- Dùng **cùng số ngày**, timezone và cùng vị trí chu kỳ (ví dụ cả hai đều trọn tuần).
- Nêu **ngày nghỉ, chiến dịch, lương về, thời tiết, sự kiện địa phương** nếu có liên quan nhưng chưa gán nguyên nhân.
- Kiểm tra traffic và CVR **theo ngày** để phát hiện một ngày bất thường kéo tổng kỳ.
- Cân nhắc so **các ngày tương đồng** hoặc điều chỉnh lịch/mùa vụ trong mô hình.
- Đảm bảo các phiên trong kỳ đã **đủ outcome maturity**, tránh P1 thiếu conversion vì gần hiện tại hơn P0.

### 14.1. Biến động do trùng ngày và denominator

Một chiến dịch đẩy nhiều người quay lại trong một ngày có thể làm:

- Sessions tăng, vì mỗi người mở app nhiều lần.
- Unique users gần như không tăng.
- Converted sessions tăng chậm hơn, vì mỗi user có thể chỉ book một lần.
- Session CVR giảm nhưng **user CVR hoặc booking/user** không nhất thiết giảm.

Vì vậy luôn có bảng song song **sessions, unique users, session CVR, user CVR**, khi đủ dữ liệu. Không dùng tương quan tổng để suy hành vi trên mỗi người.

### 14.2. Kỳ và window attribution

Một session cuối kỳ P1 có thể book sau khi hết kỳ. Nếu warehouse chỉ quét event booking trong cùng kỳ lịch, số `B_1` có thể bị **đếm thiếu** dù người dùng chuyển đổi thật. Chuẩn:

1. Cohort sessions theo `session_started_at`.
2. Outcome booking theo `business_confirmed_at` và **session link**.
3. Cửa sổ `[session_started_at,session_started_at+7\text{ ngày})` hoặc chính sách đã chốt.
4. Snapshot sau khi cohort **đủ kỳ** và late-event grace/reconciliation đủ.
5. Ghi `as_of`/pipeline version để tái lập.

**Đừng thay ngày booking bằng ngày nhận event** mà không có chủ đích: dữ liệu đến trễ có thể làm số P1 thấp giả.

## 15. Bảy bẫy dữ liệu khiến traffic hoặc conversion “đổi” mà hành vi không đổi

### 15.1. Join nhân dòng

Một session có 5 page views, 2 checkout events và 1 booking. Join thô ba bảng theo `session_id` có thể tạo nhiều dòng và làm cả numerator/denominator phình. Cần tổng hợp **một outcome/session** hoặc dùng `COUNT DISTINCT` đúng khóa; kiểm tra grain sau join.

### 15.2. Retry booking event

Backend gửi lại `booking_confirmed` với cùng `booking_id`. Nếu đếm `COUNT(*)`, số “bookings” tăng mà số session chuyển đổi không đổi. Hãy phân biệt **số booking logic**, **số session có booking**, **số event message**.

### 15.3. Lỗi tracking hoặc release thay event taxonomy

Một bản mobile release phát `session_started` hai lần hoặc làm mất `checkout_start` trên Android. Funnel step rates đổi vì instrumentation; phải đối soát app/version, thiết bị, missing keys và server ledger.

### 15.4. Bot và traffic không đủ điều kiện

Paid chiến dịch có nhiều bot/session thử nghiệm. Nếu không loại theo chính sách thống nhất, `V_1` tăng mạnh trong khi `B_1` gần như không đổi, khiến CVR sụt. Không được loại traffic sau khi biết nó không chuyển đổi rồi tự gọi đó là “làm sạch hợp lệ”; tiêu chí eligibility phải độc lập với outcome.

### 15.5. Cửa sổ conversion ngắn lại

P0 dùng 7 ngày nhưng P1 chỉ có 2 ngày quan sát, rate giảm vì **chưa đủ cơ hội book**. Cần matured cohorts hoặc mô hình time-to-event/censoring phù hợp.

### 15.6. Identity và sessionization đổi

Thay inactivity timeout 30 phút thành 5 phút có thể nhân nhiều session cho cùng một user, làm `V` tăng nhưng `B` không đổi tương ứng. Đó là **đổi đơn vị đo**, không phải chắc chắn traffic tăng thực.

### 15.7. Kênh attribution bị tái phân loại

Chuyển last-click attribution hoặc UTM parser có thể làm sessions chạy từ Organic sang Paid, khiến `w_g` đổi mà tổng traffic và tổng booking không đổi. Khi phân tích mix, cần lưu **attribution_model_version** và tránh so hai kỳ dùng schema khác.

### 15.8. Bảng chẩn đoán

| Triệu chứng | Kiểm tra trước | Giải thích có thể |
|---|---|---|
| Traffic tăng, users không tăng | Session/user, timeout, bot rate | Nhiều phiên lặp hoặc instrumentation |
| Booking events tăng, converted sessions không tăng | `booking_id`/`session_id` dedup | Retry hoặc nhiều booking/phiên |
| CVR giảm tập trung app version mới | SDK/event missing | Lỗi tracking, không nhất thiết drop-off |
| P1 gần hiện tại có CVR thấp | Outcome maturity, late events | Conversion chưa đến hoặc chưa tới warehouse |
| Paid share tăng đột ngột | UTM, campaign, attribution policy | Mix thật hoặc thay logic gán kênh |
| Checkout rate giảm nhưng booking tổng tăng | `V`, `K/V`, `B/K` | Lưu lượng bù rate yếu hơn |
| CVR gộp giảm, từng kênh tăng | Weights, subgroup coverage | Simpson's paradox/mix shift |
| Traffic cao ở một ngày | Calendar/day type, bot, event replay | Mùa vụ hoặc lỗi log |

## 16. Python: tái hiện dữ liệu, rate và phân rã exact

Đoạn Python 3 dùng **pandas và NumPy**, hoàn toàn tự chứa. Các hàng khớp bảng mục 3; đây là dữ liệu **tổng hợp** đã được kiểm tra, không phải raw events. Không truy cập API hoặc dữ liệu thật.

```python
import numpy as np
import pandas as pd

df = pd.DataFrame([
    ("P0", "Organic", 6000, 1200, 480),
    ("P0", "Paid",    4000,  600, 120),
    ("P1", "Organic", 6000, 1320, 510),
    ("P1", "Paid",    6000,  780, 150),
], columns=[
    "period", "channel", "sessions", "checkout", "converted"
])

# Chỉ một dòng / period × channel; hai kênh bao phủ traffic.
assert len(df) == 4
assert not df.duplicated(["period", "channel"]).any()
assert set(df["period"]) == {"P0", "P1"}
assert set(df["channel"]) == {"Organic", "Paid"}
assert (df["sessions"] > 0).all()
assert (df["converted"] >= 0).all()
assert (
    (df["converted"] <= df["checkout"])
    & (df["checkout"] <= df["sessions"])
).all()

df["cvr"] = df["converted"] / df["sessions"]
df["checkout_rate"] = df["checkout"] / df["sessions"]
df["complete_rate"] = df["converted"] / df["checkout"]

periods = (
    df.groupby("period")[["sessions", "checkout", "converted"]]
      .sum()
      .loc[["P0", "P1"]]
      .copy()
)
periods["cvr"] = periods["converted"] / periods["sessions"]
periods["checkout_rate"] = periods["checkout"] / periods["sessions"]
periods["complete_rate"] = periods["converted"] / periods["checkout"]

assert periods["sessions"].tolist() == [10_000, 12_000]
assert periods["checkout"].tolist() == [1_800, 2_100]
assert periods["converted"].tolist() == [600, 660]
assert np.allclose(periods["cvr"], [0.06, 0.055])

V0, V1 = periods["sessions"].astype(float).to_numpy()
B0, B1 = periods["converted"].astype(float).to_numpy()
r0, r1 = periods["cvr"].to_numpy()

# Phân rã "volume trước, rate sau".
traffic_first = (V1 - V0) * r0
rate_after = V1 * (r1 - r0)
assert np.isclose(traffic_first, 120)
assert np.isclose(rate_after, -60)
assert np.isclose(traffic_first + rate_after, B1 - B0)

# Phân rã "rate trước, volume sau".
rate_first = V0 * (r1 - r0)
traffic_after = (V1 - V0) * r1
assert np.isclose(rate_first, -50)
assert np.isclose(traffic_after, 110)
assert np.isclose(rate_first + traffic_after, B1 - B0)

# Shapley-style hai yếu tố: trung bình hai thứ tự.
traffic_shapley = (V1 - V0) * (r0 + r1) / 2
rate_shapley = (r1 - r0) * (V0 + V1) / 2
assert np.isclose(traffic_shapley, 115)
assert np.isclose(rate_shapley, -55)
assert np.isclose(traffic_shapley + rate_shapley, 60)

# Multiplicative growth identity.
growth_traffic = V1 / V0
growth_rate = r1 / r0
growth_bookings = B1 / B0
assert np.isclose(growth_traffic, 1.2)
assert np.isclose(growth_rate, 11 / 12)
assert np.isclose(growth_bookings, 1.1)
assert np.isclose(growth_traffic * growth_rate, growth_bookings)

print("Tổng hai kỳ:")
print(periods.round(6))
print("Volume-first:", traffic_first, rate_after)
print("Shapley-style:", traffic_shapley, rate_shapley)
```

**Kết quả mong đợi:** traffic **+115**, rate **−55** theo cách đối xứng, cộng thành **+60**; theo traffic-first là **+120−60=+60**. Không chọn kết quả để tối ưu thông điệp marketing; đây là các quy ước đã có công thức xác định.

## 17. Python: mix / within và phân rã booking theo từng kênh

Dùng tiếp `df` và `V0,V1` ở mục 16.

```python
# Pivot để khớp đúng kênh giữa P0 và P1.
channels = ["Organic", "Paid"]
visits = df.pivot(
    index="channel", columns="period", values="sessions"
).loc[channels, ["P0", "P1"]]
bookings = df.pivot(
    index="channel", columns="period", values="converted"
).loc[channels, ["P0", "P1"]]

v0 = visits["P0"].to_numpy(dtype=float)
v1 = visits["P1"].to_numpy(dtype=float)
b0 = bookings["P0"].to_numpy(dtype=float)
b1 = bookings["P1"].to_numpy(dtype=float)

channel_r0 = b0 / v0
channel_r1 = b1 / v1
w0 = v0 / v0.sum()
w1 = v1 / v1.sum()

assert np.allclose(channel_r0, [0.08, 0.03])
assert np.allclose(channel_r1, [0.085, 0.025])
assert np.allclose(w0, [0.6, 0.4])
assert np.allclose(w1, [0.5, 0.5])

# Rate-level decomposition.
mix_parts = (w1 - w0) * (channel_r0 + channel_r1) / 2
within_parts = (
    (channel_r1 - channel_r0) * (w0 + w1) / 2
)
mix_effect = float(mix_parts.sum())
within_effect = float(within_parts.sum())

assert np.isclose(mix_effect, -0.0055)
assert np.isclose(within_effect, 0.0005)
assert np.isclose(mix_effect + within_effect, r1 - r0)

# Tính chênh lệch converted sessions theo từng kênh.
channel_traffic = (v1 - v0) * (
    channel_r0 + channel_r1
) / 2
channel_rate = (channel_r1 - channel_r0) * (
    v0 + v1
) / 2

assert np.allclose(channel_traffic, [0, 55])
assert np.allclose(channel_rate, [30, -25])
assert np.allclose(
    channel_traffic + channel_rate, b1 - b0
)
assert np.isclose(channel_traffic.sum(), 55)
assert np.isclose(channel_rate.sum(), 5)
assert np.isclose(
    channel_traffic.sum() + channel_rate.sum(), B1 - B0
)

contributions = pd.DataFrame({
    "channel": channels,
    "mix_rate_pp": mix_parts * 100,
    "within_rate_pp": within_parts * 100,
    "volume_contribution_bookings": channel_traffic,
    "rate_contribution_bookings": channel_rate,
    "net_bookings": b1 - b0
})
print("Rate mix/within:", mix_effect, within_effect)
print(contributions.round(4))
```

**Cách đọc:** `mix_effect=-0,0055` là **−0,55 điểm phần trăm**, không phải −0,55%. Ngược lại, `volume_contribution_bookings=55` tính bằng **converted sessions**, không phải tỷ lệ. Các đơn vị phải được ghi rõ trong tên cột và báo cáo.

### 17.1. Python: kiểm tra tình huống Simpson độc lập

```python
q = pd.DataFrame([
    ("Q0", "Organic", 8000, 640),
    ("Q0", "Paid",    2000,  40),
    ("Q1", "Organic", 4000, 360),
    ("Q1", "Paid",    8000, 240),
], columns=["period", "channel", "sessions", "converted"])

q["cvr"] = q["converted"] / q["sessions"]
pivot_q = q.pivot(
    index="channel", columns="period", values="cvr"
)
assert (pivot_q["Q1"] > pivot_q["Q0"]).all()

agg_q = q.groupby("period")[
    ["sessions", "converted"]
].sum()
agg_q["cvr"] = agg_q["converted"] / agg_q["sessions"]

assert np.isclose(agg_q.loc["Q0", "cvr"], 0.068)
assert np.isclose(agg_q.loc["Q1", "cvr"], 0.05)
assert (
    agg_q.loc["Q1", "converted"] -
    agg_q.loc["Q0", "converted"]
) == -80

print(agg_q)
```

Đây là **ví dụ Q độc lập**; không cộng hoặc nối `q` với `df` vì hai bảng không cùng trường hợp nghiên cứu.

## 18. Python: minh họa trực quan mà không trộn trục

Để không khiến người xem nhầm volume với rate, nên dùng **hai biểu đồ riêng**, hoặc một dashboard có panel tách đơn vị rõ ràng. Ví dụ:

```python
import matplotlib.pyplot as plt

period_labels = ["P0", "P1"]

fig1, ax1 = plt.subplots(figsize=(6, 3.5))
ax1.bar(period_labels, [V0, V1])
ax1.set_ylim(0, 14_000)
ax1.set_ylabel("Eligible sessions")
ax1.set_title("Traffic tăng +20%")
for i, n in enumerate([V0, V1]):
    ax1.text(i, n + 300, f"{n:,.0f}", ha="center")
plt.show()

fig2, ax2 = plt.subplots(figsize=(6, 3.5))
ax2.bar(period_labels, [100*r0, 100*r1])
ax2.set_ylim(0, 8)
ax2.set_ylabel("Session CVR (%)")
ax2.set_title("CVR giảm 0,50 điểm phần trăm")
for i, rate in enumerate([r0, r1]):
    ax2.text(i, 100*rate + 0.2, f"{100*rate:.2f}%",
             ha="center")
plt.show()
```

**Không vẽ hai chỉ số khác đơn vị cùng một trục y rồi cho rằng hai đường giao nhau có ý nghĩa.** Nếu vẽ waterfall booking, ba mốc nên có nhãn:

```text
P0 bookings                600
Contribution: traffic     +115  (đối xứng ở cấp tổng)
Contribution: session CVR  -55  (đối xứng ở cấp tổng)
P1 bookings                660
```

Ghi **phương pháp phân rã** ngay dưới biểu đồ waterfall. Nếu dùng cấp kênh, các cột đóng góp sẽ khác.

## 19. R: tái hiện cả hai cấp phân rã

Đoạn R base khớp dữ liệu và phương pháp ở Python. Không cần chạy mô hình thống kê; đây là số học trên bảng tổng hợp.

```r
df <- data.frame(
  period = c("P0", "P0", "P1", "P1"),
  channel = c("Organic", "Paid", "Organic", "Paid"),
  sessions = c(6000, 4000, 6000, 6000),
  checkout = c(1200, 600, 1320, 780),
  converted = c(480, 120, 510, 150),
  stringsAsFactors = FALSE
)

stopifnot(
  nrow(df) == 4L,
  !anyDuplicated(df[c("period", "channel")]),
  all(df$sessions > 0),
  all(df$converted <= df$checkout),
  all(df$checkout <= df$sessions)
)

totals <- aggregate(
  cbind(sessions, checkout, converted) ~ period,
  data = df,
  FUN = sum
)
totals <- totals[match(c("P0", "P1"), totals$period), ]
totals$cvr <- totals$converted / totals$sessions

V0 <- totals$sessions[1]
V1 <- totals$sessions[2]
B0 <- totals$converted[1]
B1 <- totals$converted[2]
r0 <- totals$cvr[1]
r1 <- totals$cvr[2]

traffic_first <- (V1 - V0) * r0
rate_after <- V1 * (r1 - r0)
traffic_sym <- (V1 - V0) * (r0 + r1) / 2
rate_sym <- (r1 - r0) * (V0 + V1) / 2

stopifnot(
  isTRUE(all.equal(c(V0, V1), c(10000, 12000))),
  isTRUE(all.equal(c(B0, B1), c(600, 660))),
  isTRUE(all.equal(traffic_first, 120)),
  isTRUE(all.equal(rate_after, -60)),
  isTRUE(all.equal(traffic_sym, 115)),
  isTRUE(all.equal(rate_sym, -55)),
  isTRUE(all.equal(traffic_sym + rate_sym, B1 - B0))
)

# Luôn ghép cùng channel trước khi trừ P0/P1.
channels <- c("Organic", "Paid")
p0 <- df[df$period == "P0", ]
p1 <- df[df$period == "P1", ]
p0 <- p0[match(channels, p0$channel), ]
p1 <- p1[match(channels, p1$channel), ]

v0 <- p0$sessions
v1 <- p1$sessions
b0 <- p0$converted
b1 <- p1$converted
r0_g <- b0 / v0
r1_g <- b1 / v1
w0 <- v0 / sum(v0)
w1 <- v1 / sum(v1)

mix <- sum((w1 - w0) * (r0_g + r1_g) / 2)
within <- sum((r1_g - r0_g) * (w0 + w1) / 2)

channel_volume <- (v1 - v0) * (r0_g + r1_g) / 2
channel_rate <- (r1_g - r0_g) * (v0 + v1) / 2

stopifnot(
  isTRUE(all.equal(mix, -0.0055)),
  isTRUE(all.equal(within, 0.0005)),
  isTRUE(all.equal(mix + within, r1 - r0)),
  isTRUE(all.equal(channel_volume, c(0, 55))),
  isTRUE(all.equal(channel_rate, c(30, -25))),
  isTRUE(all.equal(
    sum(channel_volume + channel_rate), 60
  ))
)

print(totals)
print(c(
  traffic_first = traffic_first,
  rate_after = rate_after,
  traffic_symmetric = traffic_sym,
  rate_symmetric = rate_sym,
  mix_pp = mix * 100,
  within_pp = within * 100
))
```

**Đọc đầu ra:** `mix_pp=-0,55` và `within_pp=+0,05` dùng **điểm phần trăm**, không phải conversion counts. `traffic_symmetric` và `rate_symmetric` dùng **converted sessions**. Không trộn hai thang đo trong một phép cộng.

## 20. SQL: tính numerator, denominator đúng grain

Một phân rã chính xác cần đầu vào nhất quán; nếu SQL tạo ra `V` hoặc `B` sai, công thức phân rã vẫn “đúng” về đại số trên dữ liệu **sai**.

Giả sử mô hình dữ liệu có:

- `eligible_sessions(session_id,user_id,channel,session_started_at,period_label)`: **một dòng/session** sau dedup và lọc bot/test traffic theo rule định trước.
- `valid_booking_confirmations(booking_id,session_id,user_id,confirmed_at,valid_status)`: trạng thái giao dịch có nguồn backend đáng tin; có thể có nhiều booking cho một phiên.
- `as_of` đủ muộn để outcome bảy ngày hoàn chỉnh.
- `period_label` ∈ `{P0,P1}` và hai kỳ không chồng nhau.
- `session_id` có định danh toàn cục; nếu không, dùng composite key theo source/tenant.

Đây là **khung SQL theo phong cách PostgreSQL**, cần kiểm tra cú pháp/kiểu dữ liệu và điều kiện time attribution theo engine khi áp dụng.

### 20.1. Một outcome/session bằng EXISTS, không nhân bản do join

```sql
-- Pseudocode PostgreSQL-style: :as_of do job truyền vào.
WITH matured_sessions AS (
  SELECT
    s.session_id,
    s.user_id,
    s.channel,
    s.period_label,
    s.session_started_at
  FROM eligible_sessions AS s
  WHERE s.period_label IN ('P0', 'P1')
    AND s.session_started_at < (:as_of - INTERVAL '7 days')
),
session_outcomes AS (
  SELECT
    s.session_id,
    s.channel,
    s.period_label,
    CASE WHEN EXISTS (
      SELECT 1
      FROM valid_booking_confirmations AS b
      WHERE b.session_id = s.session_id
        AND b.user_id = s.user_id
        AND b.valid_status = TRUE
        AND b.confirmed_at >= s.session_started_at
        AND b.confirmed_at < (
          s.session_started_at + INTERVAL '7 days'
        )
    ) THEN 1 ELSE 0 END AS converted
  FROM matured_sessions AS s
)
SELECT
  period_label,
  channel,
  COUNT(*) AS traffic_sessions,
  SUM(converted) AS converted_sessions,
  SUM(converted) * 1.0 / NULLIF(COUNT(*), 0) AS session_cvr
FROM session_outcomes
GROUP BY period_label, channel
ORDER BY period_label, channel;
```

**Điều kiện bắt buộc:**

- `eligible_sessions` phải có **đúng một dòng trên session_id**. Nếu không, phải dedup và điều tra tại nguồn trước query.
- `EXISTS` trả một chỉ báo conversion nhị phân, tránh nhân session do nhiều booking.
- `period_label` gắn với **cohort phiên**, không với thời điểm booking nhận được.
- `:as_of` phải xét cả **outcome window** và **late receipt / reconciliation**; đoạn đơn giản mới kiểm soát mốc 7 ngày, **chưa tự xác nhận data completeness**.
- `b.valid_status` phải phản ánh hợp đồng: confirmed, có loại canceled/refunded không, xử lý corrections và timestamp nào có thẩm quyền.
- Nếu mục tiêu là **user CVR**, phải dựng lại ở grain user; đừng tiếp tục gọi query session là tỷ lệ user.

### 20.2. QA trước và sau khi tổng hợp

```sql
-- Bản ghi session lặp khiến COUNT(*) sai.
SELECT
  session_id,
  COUNT(*) AS row_count
FROM eligible_sessions
GROUP BY session_id
HAVING COUNT(*) > 1;

-- Kiểm tra kết quả đã tổng hợp theo đúng grain:
SELECT
  period_label, channel,
  COUNT(*) AS rows_per_key
FROM funnel_by_period_channel
GROUP BY period_label, channel
HAVING COUNT(*) <> 1;
```

Trong bảng cuối, kiểm tra:

\[
\sum_g V_{g,t}=V_t,\quad
\sum_g B_{g,t}=B_t,\quad
0\le B_{g,t}\le V_{g,t},
\]

và:

\[
\sum_g \frac{V_{g,t}}{V_t}\frac{B_{g,t}}{V_{g,t}}
=\frac{B_t}{V_t},
\]

cho mọi kỳ có mẫu số dương.

## 21. Độ bất định và lựa chọn kiểm định: số tổng không nói hết

Mọi chênh lệch trong bài tới đây là **đẳng thức trên dữ liệu giả định**, không phải phát hiện thống kê về toàn bộ khách hàng tương lai.

### 21.1. Một ví dụ về uncertainty có giả định mạnh

Nếu **giả định riêng** rằng 10.000 phiên ở P0 và 12.000 phiên ở P1 là các Bernoulli observations **độc lập trong từng kỳ và giữa các kỳ**, thì sai số chuẩn xấp xỉ của chênh lệch hai tỷ lệ là:

\[
SE(\hat r_1-\hat r_0)
\approx\sqrt{
\frac{0{,}06(0{,}94)}{10.000}
+\frac{0{,}055(0{,}945)}{12.000}
}
\approx\boxed{0{,}00316}.
\]

Một Wald CI 95% **xấp xỉ dưới giả định vừa nêu**:

\[
-0{,}005\pm1{,}96(0{,}00316)
\approx[-0{,}0112;\ 0{,}0012].
\]

Diễn đạt bằng **điểm phần trăm**, khoảng xấp xỉ:

\[
\boxed{[-1{,}12;\ +0{,}12]\text{ điểm phần trăm}}.
\]

Khoảng này chứa 0. Nhưng **không** được dùng nó như kết luận suy luận chắc chắn cho hệ thống thực vì:

- Một user có thể có nhiều phiên và xuất hiện cả hai kỳ.
- Độ trễ outcome, selection, chiến dịch và seasonality có thể khác.
- Conversion probability có thể thay đổi theo kênh, thị trường và user.
- P0/P1 không nhất thiết là hai random samples độc lập.
- Các kỳ có thể có clustering/time dependence và số liệu giao dịch khác mô hình Bernoulli.

**Khác biệt “không đủ bằng chứng về rate” không có nghĩa “hai rate bằng nhau”.** Với kiểm định khác biệt trên dữ liệu quan sát theo thời gian, cần thiết kế rõ ràng và phương sai theo đơn vị phù hợp. Phân rã +115/−55 không tự có p-value nhân quả.

### 21.2. Phân tích độ nhạy

Có thể kiểm tra:

- Lặp phân rã theo user CVR, nếu có population user phù hợp.
- Tính theo từng ngày và theo weekday/market/device/channel.
- Loại **bots và invalid sessions** bằng quy tắc cố định trước quan sát outcome.
- Phân rã theo **paid subchannel** hoặc cohort mới/quay lại nếu đủ mẫu.
- Áp cùng attribution window 1d/7d theo những **định nghĩa được báo cáo riêng**, không chọn cửa sổ cho kết quả thuận lợi.
- So raw vs canonical events, snapshot sớm vs finalized.
- Báo độ nhạy với mix P0, mix P1 và phân rã đối xứng.

Mỗi lần đổi denominator hoặc cửa sổ là **một estimand khác**; không gộp những kết quả khác định nghĩa thành một phép kiểm định.

## 22. A/B test: muốn biết sản phẩm làm tăng conversion phải đổi thiết kế

**Ví dụ độc lập, không dùng lại số P0/P1.** Một thử nghiệm A/B có 5.000 **eligible users được gán** cho Control và 5.000 cho Treatment, theo dõi outcome booking hợp lệ đủ kỳ:

| Arm | Assigned eligible users | Users with ≥1 valid booking | User CVR |
|---|---:|---:|---:|
| Control | 5.000 | 300 | 6,0% |
| Treatment | 5.000 | 330 | 6,6% |

Chênh lệch ước lượng điểm:

\[
\hat\Delta=6{,}6\%-6{,}0\%
=\boxed{+0{,}6\text{ điểm phần trăm}}.
\]

Đây là kết quả **trên user được gán**, không phải session CVR. Muốn suy luận nhân quả cần:

- Randomization thành công, **SRM** được kiểm tra, assignment sticky.
- Estimand **ITT** trên mọi user đủ điều kiện, kể cả user không active.
- Outcome window và logging giống nhau giữa hai arm; đơn vị đo user-level.
- CI/test theo thiết kế, cỡ mẫu và các guardrails.
- Nếu có nhiều treatment/metrics/lần xem, kiểm soát multiplicity/sequential testing phù hợp.

Không dùng thay đổi traffic **sau treatment** làm denominator conditioning rồi tự coi `B/V` per-session là ITT effect. Treatment có thể thay đổi số phiên mà user tạo ra; phân tích trên tập sessions phát sinh sau gán có thể tạo selection và diễn giải khác user-level ITT.

**Tính toán phân rã lịch sử chỉ gợi ý điểm cần điều tra; A/B hoặc một thiết kế nhân quả phù hợp mới kiểm tra liệu thay đổi sản phẩm có gây ra khác biệt hay không.**

## 23. Cách trình bày dashboard và báo cáo quyết định

Một dashboard giải thích biến động booking nên có ít nhất:

| Khối | Hiển thị | Vì sao |
|---|---|---|
| **Outcome** | Converted sessions `B` theo kỳ, Δ tuyệt đối/tương đối | KPI kinh doanh trực tiếp |
| **Traffic** | Eligible sessions `V`, unique users, cơ cấu kênh | Cho biết độ lớn đầu funnel và duplication |
| **Rate** | `B/V`, thay đổi điểm phần trăm và tương đối | Phân biệt hiệu suất trên một cơ hội |
| **Funnel steps** | `K/V` và `B/K` | Nhận diện bước có rate thay đổi |
| **Mix** | `V_g`, `w_g`, `r_g` theo các kênh | Tránh bỏ qua Simpson/mix effect |
| **Decomposition** | +115 traffic, −55 rate ở cấp tổng; tên phương pháp | Đối soát ΔB=+60 |
| **Quality** | Window maturity, bot rate, dedup, event loss, attribution | Bảo đảm dữ liệu so được |
| **Uncertainty** | CI/SE/test phù hợp khi ra quyết định | Tránh kết luận từ dao động ngẫu nhiên |
| **Business guardrails** | CAC, margin, refund, support, latency | CVR cao không nhất thiết tạo giá trị ròng |

### 23.1. Đoạn báo cáo mẫu, đúng với dữ liệu học tập

> “Trong hai cohort phiên đã hoàn tất cửa sổ attribution 7 ngày, **eligible sessions tăng từ 10.000 lên 12.000 (+20%)** và **converted sessions từ 600 lên 660 (+10%)**. Tuy nhiên, **session CVR giảm từ 6,0% xuống 5,5% (−0,50 điểm phần trăm; −8,33% tương đối)**. Phân rã đối xứng ở cấp tổng cho thấy phần biến động tương ứng với **traffic là +115** và với **CVR là −55**, ròng **+60**. CVR tổng giảm chịu đóng góp **−0,55 điểm phần trăm từ đổi mix kênh** và **+0,05 điểm phần trăm từ thay đổi rate trong kênh** theo cách phân rã đối xứng, trong khi Organic tăng rate và Paid giảm. Đây là **mô tả kế toán thống kê**, chưa xác nhận nguyên nhân. Đề xuất đối soát attribution/channel mix, chất lượng phiên Paid và tỷ lệ bước checkout, đồng thời kiểm tra margin/CAC và dữ liệu đã đủ kỳ trước quyết định.”

### 23.2. Một quy trình làm việc

```mermaid
flowchart TD
    A["Câu hỏi: bookings thay đổi vì sao?"] --> B["Chốt V, B, unit và attribution window"]
    B --> C["QA: unique keys, eligibility, maturity, event logs"]
    C --> D["Tính V, B, r trên cùng cohort"]
    D --> E["Đối soát B=V*r và P0/P1"]
    E --> F["Phân rã volume / CVR; ghi phương pháp"]
    F --> G["Phân tầng traffic mix và within rates"]
    G --> H["Kiểm tra rates từng bước funnel"]
    H --> I["Độ bất định, guardrails và dữ liệu khác"]
    I --> J{"Có cần kết luận nhân quả?"}
    J -->|Có| K["Thiết kế A/B hoặc phương pháp nhận diện phù hợp"]
    J -->|Chưa| L["Báo mô tả + điểm cần điều tra"]
    K --> M["Khuyến nghị có điều kiện và giới hạn"]
    L --> M
```

## 24. Những ngộ nhận thường gặp

| Nhận định | Vì sao sai hoặc chưa đủ? | Cách sửa |
|---|---|---|
| “Bookings +10%, funnel tốt hơn 10%.” | Bookings là `V×r`; traffic +20% có thể bù rate giảm. | Báo cả `V,B,r`. |
| “CVR giảm 0,5%.” | Từ 6,0% tới 5,5% là **−0,5 điểm phần trăm**, **−8,33% tương đối**. | Ghi rõ đơn vị pp và % tương đối. |
| “20% traffic tăng −8,33% CVR giảm = +11,67% bookings.” | Hai nhân tố **nhân**, không cộng tuyến tính trên % tăng trưởng. | Dùng `1,20×0,9167≈1,10`. |
| “+120 conversion do marketing.” | +120 là traffic-first **counterfactual số học**, không phải causal increment. | Ghi “đóng góp theo quy tắc traffic-first”, kiểm tra nhân quả riêng. |
| “Shapley +115 là số chuyển đổi mới chắc chắn do quảng cáo.” | Phân rã đối xứng vẫn là quy ước trên dữ liệu quan sát. | Không gán nguyên nhân nếu chưa có thiết kế. |
| “Phân rã trên toàn hệ thống hay theo kênh cho cùng contribution.” | Rate tổng chịu ảnh hưởng mix; kết quả cột khác theo cấp phân rã. | Báo **+115/−55** hoặc **+55/+5**, kèm định nghĩa, không tráo. |
| “Organic tăng rate nên CVR tổng phải tăng.” | Paid share tăng, Paid rate thấp hơn; mix kéo rate tổng xuống. | Tính trọng số và mix effect. |
| “Mọi kênh tăng rate thì total không thể giảm.” | Có thể xảy ra **Simpson's paradox**. | Kiểm tra phân bổ traffic. |
| “Traffic là page views còn CVR là booking/users.” | Sai đơn vị; `B\ne V×r` theo contract đó. | Chốt một grain và numerator/denominator tương thích. |
| “P1 chưa đủ bảy ngày, cứ đếm thiếu là không conversion.” | Right censoring / immature outcomes. | Chỉ dùng matured sessions hoặc mô hình phù hợp. |
| “Checkout starts tăng thì checkout step tốt hơn.” | `K` có thể tăng vì `V` tăng trong khi `K/V` giảm. | Báo count và step rate. |
| “Tổng rate là trung bình đơn giản của rate hai kênh.” | Traffic khác nhau; phải trọng số theo `V_g`. | `r=\sum w_gr_g`. |
| “Rate giảm vì chiến dịch Paid kém.” | Có thể do mix, seasonality, user intent, instrumentation hoặc pricing. | Điều tra và thiết kế nhận diện. |
| “Một user có 10 sessions là 10 mẫu độc lập cho A/B.” | Phụ thuộc cùng user; randomization unit khác. | Tổng hợp theo user hoặc cluster-robust. |
| “P-value lịch sử nhỏ chứng minh release có tác động.” | Không randomization, có thời gian/mix confounding. | A/B hoặc quasi-experiment có giả định rõ. |
| “Chỉ cần CVR, không cần margin/CAC.” | Paid traffic thêm có thể đắt, refund tăng. | Đặt KPI cạnh chi phí và guardrails. |
| “Mean các subgroup CVR là total CVR.” | Nếu subgroup n khác nhau, mean sai trọng số. | Tổng tử số/tổng mẫu số. |
| “Bỏ sessions không booking để tính ‘traffic chất lượng’.” | Lọc theo outcome gây selection và thổi rate lên. | Eligibility độc lập với kết quả. |
| “Gộp kênh mới có 0% baseline.” | Chưa có data thì rate **không xác định**, không phải 0%. | Tách nhóm mới/biến mất và báo độ nhạy. |
| “Đã tính đúng số học nên không cần QA.” | Join nhân dòng, retry và sessionization có thể làm input sai. | Đối soát grain, lineage và snapshots. |

## 25. Bài tập thực hành

Các bài **1–17** dùng **bộ P0/P1 ở mục 3**, trừ khi có ghi độc lập. Bài **18** dùng bộ Q0/Q1 ở mục 11. Bài **19** dùng A/B độc lập ở mục 22. Không cộng dữ liệu của các tình huống khác nhau.

**Bài 1 — Định nghĩa.** Viết công thức liên hệ `V`, `B`, `r`; trong bài unit của `V` là gì?

**Bài 2 — Mẫu số.** Vì sao `COUNT(booking_id)/COUNT(session_id)` không nhất thiết bằng session CVR?

**Bài 3 — Tổng kỳ.** Tính `V_0,B_0,V_1,B_1` từ bảng kênh.

**Bài 4 — Tỷ lệ.** Tính CVR hai kỳ; chênh lệch **điểm phần trăm** và phần trăm **tương đối**.

**Bài 5 — Count và rate.** Với số converted sessions tăng 60, tại sao chưa thể nói funnel tốt lên?

**Bài 6 — Multiplicative growth.** Tính `V_1/V_0`, `r_1/r_0` và chứng minh tích bằng `B_1/B_0`.

**Bài 7 — Counterfactual giữ rate cũ.** Có 12.000 sessions nhưng rate vẫn 6% thì có bao nhiêu converted sessions? So với thực tế.

**Bài 8 — Phân rã traffic-first.** Tính đóng góp traffic, rate, net với công thức `\Delta B=\Delta V r_0+V_1\Delta r`.

**Bài 9 — Phân rã rate-first.** Tính theo `V_0\Delta r+\Delta V r_1`. Vì sao con số hai cột khác bài 8 nhưng net bằng nhau?

**Bài 10 — Shapley đối xứng.** Tính `\bar V,\bar r`, hai contribution và kiểm tra tổng.

**Bài 11 — Funnel.** Tính tỷ lệ `K/V` và `B/K` ở mỗi kỳ; nêu bước nào có rate giảm và vì sao `K` vẫn tăng.

**Bài 12 — Channel shares.** Tính share Organic/Paid ở mỗi kỳ và rate theo từng kênh.

**Bài 13 — Weighted rate.** Dùng `r_t=\sum_gw_{g,t}r_{g,t}` để tái tạo CVR tổng P0 và P1.

**Bài 14 — Mix effect.** Dùng công thức đối xứng tính đóng góp mix theo điểm phần trăm.

**Bài 15 — Within effect.** Dùng công thức đối xứng tính phần thay đổi rate trong từng kênh và kiểm tra `mix+within`.

**Bài 16 — Chênh lệch phân rã cấp độ.** Tính channel-level Shapley contributions cho Organic và Paid rồi cộng. Vì sao contribution “traffic” khác +115 ở cấp tổng?

**Bài 17 — Standardization.** Cố định cơ cấu P0 (60% Organic, 40% Paid), dùng rate P1. CVR chuẩn hóa bằng bao nhiêu? Đây có phải rate quan sát thực của P1 không?

**Bài 18 — Simpson, ví dụ độc lập.** Với bảng Q0/Q1, cả hai kênh đều tăng rate bao nhiêu? CVR gộp và booking gộp thay đổi ra sao? Nêu nguyên nhân số học.

**Bài 19 — A/B độc lập.** 5.000 users/arm, có booking 300 Control và 330 Treatment. Tính chênh lệch user CVR, giải thích vì sao không thay được bằng session CVR cho causal ITT.

**Bài 20 — QA.** Nêu năm lỗi dữ liệu khiến traffic hoặc booking counts đổi giả dù hành vi cơ bản không đổi.

**Bài 21 — Maturity.** Vì sao session cuối kỳ chưa đủ 7 ngày follow-up không được tự coi là không booking? Đề xuất một cách xử lý.

**Bài 22 — Dashboard.** Thiết kế một bảng với các cột tối thiểu để người đọc nhìn rõ traffic, CVR, mix, step rates, đối soát và guardrails.

**Bài 23 — Quyết định.** Nếu Paid volume tăng, Paid rate giảm và Organic rate tăng, đề xuất ba kiểm tra tiếp theo trước khi tăng ngân sách quảng cáo.

**Bài 24 — Báo cáo.** Viết đoạn 5–7 câu giải thích +60 converted sessions mà không gán nguyên nhân nhân quả, có cả traffic, CVR, phân rã và giới hạn.

## 26. Đáp án và gợi ý tự đối chiếu

1. `B=Vr,\;r=B/V` với `V` là **eligible sessions**, `B` là **số phiên có ≥1 booking hợp lệ** cùng cohort và attribution window.
2. Một phiên có thể có **nhiều booking**; `COUNT(booking_id)` đo booking count, còn numerator của session CVR là `COUNT DISTINCT session_id` có ≥1 booking hợp lệ.
3. `V_0=10.000,B_0=600,V_1=12.000,B_1=660`.
4. `r_0=6,0\%`, `r_1=5,5\%`, Δ **−0,50 điểm phần trăm**; tương đối `−0,5/6≈−8,33\%`.
5. Vì traffic tăng **20%** trong khi CVR giảm; converted sessions tăng không chứng minh hiệu quả trên mỗi phiên tăng.
6. `V_1/V_0=1,20`; `r_1/r_0=0,055/0,06=11/12`; tích `1,20(11/12)=1,10=B_1/B_0`.
7. `12.000×6\%=720`, thực tế **660**, thấp hơn counterfactual giữ rate cũ **60**; đây không phải causal estimate.
8. Traffic `+2.000×6\%=+120`; rate `12.000×(5,5\%-6\%)=-60`; tổng **+60**.
9. Rate trước `10.000×(-0,005)=-50`; traffic sau `2.000×0,055=+110`; tổng **+60**. Thay thứ tự nên tương tác được phân bổ khác.
10. `\bar r=(6\%+5,5\%)/2=5,75\%`, `\bar V=11.000`. Traffic `+2.000×5,75\%=+115`, rate `11.000×(-0,005)=-55`, net **+60**.
11. P0 `K/V=18\%`, `B/K≈33,33\%`; P1 `K/V=17,5\%`, `B/K≈31,43\%`. Cả hai rate giảm; `K` vẫn **+300** do volume tăng.
12. P0 shares Organic/Paid **60%/40%**, rates **8%/3%**; P1 shares **50%/50%**, rates **8,5%/2,5%**.
13. P0 `0,6(0,08)+0,4(0,03)=0,06`; P1 `0,5(0,085)+0,5(0,025)=0,055`.
14. Mix `(-0,1)(0,0825)+(+0,1)(0,0275)=-0,0055` ⇒ **−0,55 điểm phần trăm**.
15. Within `(+0,005)(0,55)+(-0,005)(0,45)=+0,0005` ⇒ **+0,05 điểm phần trăm**; tổng `−0,55+0,05=−0,50` pp.
16. Organic traffic **0**, rate **+30**; Paid traffic **+55**, rate **−25** ⇒ traffic tổng **+55**, rate tổng **+5**, net **+60**. Tại cấp tổng, traffic +115 vì áp rate gộp và mix nằm trong biến động rate tổng; hai cấp phân bổ mix khác.
17. `0,6(0,085)+0,4(0,025)=0,061=6,10\%`. Đây là **standardized counterfactual**, không phải observed P1 rate 5,5%.
18. Q0→Q1: Organic **8%→9%**, Paid **2%→3%** (mỗi kênh +1pp), nhưng tổng **6,8%→5,0%** (−1,8pp), converted **680→600** (−80), traffic **10.000→12.000**. Vì share chuyển sang Paid có rate thấp; mix **−2,8pp**, within **+1pp**.
19. `330/5000-300/5000=6,6\%-6,0\%=+0,6` điểm phần trăm. ITT cần denominator **assigned users**, không phải sessions xuất hiện sau treatment.
20. Ví dụ: session ID reset, bot traffic, retry booking, join nhân dòng, thiếu data P1, app release đổi logging, attribution source đổi, đổi eligibility/outcome window.
21. Session chưa đủ bảy ngày có thể booking ở những ngày còn lại; dùng **matured cohorts** sau latency grace/reconciliation hoặc phương pháp censored outcome đã định trước.
22. Cột tối thiểu: `period,channel,V,K,B,B/V,K/V,B/K,w_g`, chênh lệch, phương pháp decomposition, quality flags, snapshot/maturity, CAC/margin/guardrail.
23. Kiểm tra **quality & mix của Paid traffic** (subchannels, cohort intent); **checkout step rates theo channel/device**; **chi phí và outcome có giá trị** (CAC, margin, cancellations), cộng QA attribution/SDK.
24. Bài viết đúng nêu **+2.000 traffic (+20%)**, **+60 converted (+10%)**, **CVR 6,0%→5,5% (−0,50pp)**, **+115/−55** theo Shapley-style cấp tổng; mix effect **−0,55pp** và within effect **+0,05pp** theo kênh. Nêu đây là **phân rã mô tả**, cần kiểm tra logging/maturity, acquisition mix, business value và thiết kế nhân quả nếu muốn quy cho sản phẩm.

## 27. Ghi nhớ

- Đặt KPI trên **cùng grain và attribution window** rồi dùng `B=V\times r`. **Traffic tăng không đồng nghĩa CVR tăng**, và bookings tăng không đủ để kết luận funnel hiệu quả hơn.
- Trong bộ số chính, `V:10.000\to12.000` (**+20%**), `B:600\to660` (**+10%**), nhưng `r:6,0\%\to5,5\%` (**−0,50 điểm phần trăm; −8,33% tương đối**).
- Phân rã **traffic-first**: `+120-60=+60`; phân rã **đối xứng** ở cấp tổng: `+115-55=+60`. Các đóng góp khác theo **thứ tự**, **cấp phân rã** và cách xử lý mix, nhưng **net +60** phải luôn khớp.
- **CVR tổng là trung bình có trọng số traffic** của CVR từng kênh. Ở ví dụ, mix effect **−0,55pp** và within-channel **+0,05pp**, ròng **−0,50pp**. Rate tổng có thể giảm ngay cả khi rate mọi kênh đều tăng (Simpson's paradox).
- Funnel nhiều bước thỏa `B/V=(K/V)(B/K)`; số bước tăng có thể chỉ do volume. Không cộng trực tiếp tỷ lệ của các bước có mẫu số khác nhau.
- **Phân rã số học không chứng minh nguyên nhân**. Kiểm tra quality, unit, maturity, source attribution, chi phí/guardrails và uncertainty; dùng A/B hoặc thiết kế nhân quả thích hợp nếu cần kết luận sản phẩm **gây ra** thay đổi.

