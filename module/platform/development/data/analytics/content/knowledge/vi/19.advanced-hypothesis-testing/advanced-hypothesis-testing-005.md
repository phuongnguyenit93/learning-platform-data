# Phân biệt nguy cơ sai ít nhất một lần với tỷ lệ phát hiện sai

> **Chương:** Kiểm định nâng cao  
> **Học phần:** DATA_ANALYTICS — chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu. Dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ.  
> **Mục tiêu:** phân biệt **family-wise error rate (FWER)** — nguy cơ bác bỏ sai ít nhất một giả thuyết không — và **false discovery rate (FDR)** — kỳ vọng tỷ lệ phát hiện sai trong các kết quả được công bố; tính ví dụ minh họa, thực hành Bonferroni/Holm/Benjamini–Hochberg, nhận biết giả định phụ thuộc và xác định nhóm giả thuyết cần kiểm soát trước phân tích.

## 1. Một p-value nhỏ trong mười kiểm định có thể dẫn tới quyết định sai

Nhóm phát triển sản phẩm thử một thay đổi giao diện và xem **10 phân khúc khách hàng**. Với mỗi phân khúc, họ kiểm định giả thuyết không rằng thay đổi không làm khác tỷ lệ chuyển đổi. Nếu báo tất cả kết quả có `p < 0,05` mà không tính đến việc đã kiểm định nhiều lần, một vài phân khúc có thể bị gắn nhãn “có hiệu quả” **chỉ do dao động ngẫu nhiên**.

Hai câu hỏi kiểm soát sai lầm thường được dùng:

1. **Nguy cơ sai ít nhất một lần:** “Trong toàn bộ nhóm kiểm định đã định, xác suất mắc **ít nhất một kết luận dương tính giả** là bao nhiêu?” → **FWER**.
2. **Tỷ lệ phát hiện sai:** “Trong số các giả thuyết bị bác bỏ mà chúng ta gọi là ‘phát hiện’, **tỷ lệ phát hiện sai trung bình qua các lần nghiên cứu lặp lại** là bao nhiêu?” → **FDR**.

Đây là **hai mục tiêu thống kê khác nhau**. Một quy trình có thể cho phép đôi khi xuất hiện một phát hiện sai để tìm được nhiều tín hiệu thật hơn, nhưng vẫn khống chế **kỳ vọng tỷ lệ phát hiện sai**; quy trình khác đặt ưu tiên rất cao vào việc **không mắc bất kỳ sai lầm nào trong cả nhóm**.

**Chú ý về ngôn ngữ:** FWER/FDR được định nghĩa theo xác suất và kỳ vọng **trên các lần lấy mẫu/nghiên cứu lặp lại** phù hợp với mô hình, không chỉ dựa vào một bảng p-value đã quan sát. Trong **một** lần phân tích, có thể nói số phát hiện sai thực tế (nếu biết sự thật để giảng dạy) và tỷ lệ sai đã quan sát, nhưng **không thể dùng một lần ấy để đo trực tiếp FWER hoặc FDR của thủ tục**.

## 2. Ký hiệu: phân biệt số phát hiện, số sai và xác suất sai

Giả sử đã chốt một **family** gồm `m` giả thuyết. Trong mỗi lần nghiên cứu:

- `R` = **số giả thuyết bị bác bỏ** — tức số “phát hiện” được công bố theo quy tắc.
- `V` = **số giả thuyết `H_0` thực sự đúng nhưng vẫn bị bác bỏ**; đó là số **dương tính giả (false positive)**.
- `S` = số giả thuyết `H_0` sai trong thực tế và bị bác bỏ, tức **phát hiện đúng**.
- Vì vậy `R = V + S`.

Để tránh nhầm lẫn, bảng dưới tập trung vào hai đại lượng chính:

| Đại lượng | Định nghĩa | Nó trả lời điều gì? |
|:--|:--|:--|
| **FWER** | `P(V \ge 1)` | Khả năng có **ít nhất một** dương tính giả trong family. |
| **FDP** (*false discovery proportion*) | `V/\max(R,1)` | **Tỷ trọng sai trong một lần phân tích cụ thể**; quy ước bằng 0 nếu `R=0`. |
| **FDR** (*false discovery rate*) | `E[\mathrm{FDP}]=E[V/\max(R,1)]` | **Kỳ vọng** tỷ trọng sai trên các lần nghiên cứu lặp lại. |
| **pFDR** (*positive FDR*) | `E[V/R \mid R>0]` | Tỷ lệ sai kỳ vọng **chỉ trong các lần có ít nhất một phát hiện**; khác FDR khi có thể không phát hiện gì. |

Trong quy ước trên, `\mathrm{FDR}=P(R>0)\times\mathrm{pFDR}` khi `P(R>0)>0`. Vì thế không thể nói “FDR = xác suất một kết luận bất kỳ đã công bố là sai” mà không nêu rõ cách lấy mẫu/nghiên cứu và chọn kết luận.

**Điều FDR không hứa hẹn:** nếu dùng mức `q=5%`, không có nghĩa **mọi lần nghiên cứu** đều có nhiều nhất 5% phát hiện sai; cũng không đồng nghĩa “mỗi kết luận được công bố có đúng 5% khả năng là sai”. FDR là **một kỳ vọng của tỷ lệ** dưới giả định của thủ tục.

### 2.1. Một bảng ví dụ qua năm lần nghiên cứu

Để hiểu sự khác biệt về phép tính, tưởng tượng một thủ tục đã được áp dụng **năm lần độc lập** trong những tình huống minh họa; người biên soạn biết `V` chỉ để dạy học:

| Lượt nghiên cứu | Số phát hiện `R` | Số phát hiện sai `V` | FDP của lượt | Có ít nhất một sai? |
|:--|--:|--:|--:|:--|
| 1 | 5 | 1 | `1/5 = 20%` | Có |
| 2 | 4 | 0 | `0/4 = 0%` | Không |
| 3 | 2 | 1 | `1/2 = 50%` | Có |
| 4 | 0 | 0 | **0% theo quy ước** | Không |
| 5 | 10 | 0 | `0/10 = 0%` | Không |

**Tỷ lệ các lượt có ít nhất một sai trong bảng học tập** là `2/5 = 40%`. **Trung bình FDP qua năm lượt** là `(0,20+0+0,50+0+0)/5=14%`. Các lượt có ít nhất một phát hiện là **1, 2, 3, 5**, tức **4 lượt**; trung bình FDP có điều kiện trên `R>0` của bảng là `(0,20+0+0,50+0)/4=17,5%`.

Ba con số **40%**, **14%**, **17,5%** lần lượt minh họa cách đọc **tần suất có sai**, **trung bình tỷ trọng sai** và **trung bình tỷ trọng sai khi có phát hiện**. **Chỉ có năm lượt giả định** nên chúng không phải ước lượng chính xác FWER/FDR/pFDR trong một nghiên cứu thật; bảng chỉ giải thích sự khác nhau về định nghĩa.

## 3. Vì sao làm nhiều kiểm định riêng lẻ làm tăng nguy cơ sai?

Giả sử có **20 giả thuyết không đều đúng**, mỗi p-value hợp lệ và **độc lập** dưới `H_0`. Nếu dùng một kiểm định không điều chỉnh ở ngưỡng `\alpha=0,05` cho từng giả thuyết, xác suất dương tính giả của mỗi kiểm định là 5% dưới mô hình này.

Khi có 20 kiểm định độc lập:

\[
\mathrm{FWER}=1-(1-\alpha)^{m}.
\]

```text
m = 20, α = 0,05.
P(không có dương tính giả) = 0,95^20 ≈ 0,3585.
P(ít nhất một dương tính giả)
  = 1 − 0,95^20
  ≈ 0,6415 = 64,15%.
```

**Có khoảng 64,15% nguy cơ xuất hiện ít nhất một phát hiện sai** trong điều kiện **cả 20 `H_0` đều đúng và các kiểm định độc lập** của ví dụ. Trung bình số dương tính giả là `20×0,05=1`, nhưng **số kỳ vọng bằng 1 không có nghĩa xác suất ít nhất một sai bằng 100%**.

**Khi tất cả `H_0` đều đúng**, mọi phát hiện đều sai: nếu `R>0` thì `V=R`, còn nếu `R=0` thì `FDP=0`. Vì thế trong trường hợp *global null* này:

\[
\mathrm{FDR}=P(R>0)=\mathrm{FWER}.
\]

Do đó, nếu vẫn bác bỏ riêng lẻ ở mức 5% trong ví dụ trên, **FDR cũng bằng khoảng 64,15%** theo các giả định đã cho; không được nhầm rằng “vì mỗi test có α=5% nên FDR của cả 20 test là 5%”.

**Giới hạn công thức:** `1-(1-\alpha)^m` cần giả định các sự kiện báo động giả **độc lập** và có xác suất đúng bằng `\alpha`. Nếu p-value/test phụ thuộc, không được dùng nó như một đẳng thức tổng quát. Các thủ tục kiểm soát FWER như Bonferroni vẫn có thể có bảo đảm dưới phụ thuộc bất kỳ khi **p-value đơn lẻ hợp lệ**, nhờ bất đẳng thức hợp.

## 4. Kiểm soát FWER: Bonferroni và Holm

### 4.1. Bonferroni — chia ngân sách sai lầm cho toàn bộ family

Nếu chốt `m` giả thuyết và mức FWER `\alpha`, Bonferroni bác bỏ `H_i` khi:

\[
p_i \le \frac{\alpha}{m}.
\]

Hoặc báo p-value điều chỉnh `p_{i,\mathrm{Bonf}}=\min(1,m p_i)` và so với `\alpha`.

Với `m=20` và `\alpha=0,05`:

```text
Ngưỡng riêng từng kiểm định = 0,05 / 20 = 0,0025.
```

Bonferroni khống chế `P(V\ge1)\le\alpha` cho family đã chốt nếu từng p-value hợp lệ, **không cần giả định các p-value độc lập**. Đổi lại, khi kiểm định nhiều giả thuyết, ngưỡng rất nhỏ có thể làm bỏ sót tín hiệu thật (giảm power).

### 4.2. Holm — phương pháp FWER step-down

**Holm–Bonferroni** sắp p-value theo thứ tự tăng dần:

\[
p_{(1)}\le p_{(2)}\le\cdots\le p_{(m)}.
\]

Kiểm tra lần lượt:

```text
p_(1) ≤ α/m?
p_(2) ≤ α/(m−1)?
p_(3) ≤ α/(m−2)?
...
```

**Dừng ở bước đầu tiên không đạt**; chỉ bác bỏ các giả thuyết trước đó. Với p-value hợp lệ, Holm kiểm soát **FWER mạnh** ở mức `\alpha` dưới phụ thuộc bất kỳ và **không kém Bonferroni về tập bác bỏ** khi dùng cùng family và ngưỡng.

**“Mạnh” nghĩa là gì?** Thủ tục duy trì kiểm soát FWER cho **mọi cấu hình** giả thuyết thật/sai trong family, chứ không chỉ trường hợp tất cả `H_0` đều đúng.

**Đừng tính Holm bằng cách** so từng p-value với ngưỡng của thứ hạng riêng rồi bỏ qua bước đã thất bại: đó là **step-down**, không phải “bác bỏ mọi hàng đạt ngưỡng bất kể hàng trước”.

## 5. Kiểm soát FDR: Benjamini–Hochberg (BH)

Nếu mục tiêu phù hợp là **khám phá nhiều tín hiệu tiềm năng**, có thể ưu tiên kiểm soát FDR ở mức `q`. Quy trình **Benjamini–Hochberg (BH)** phổ biến:

1. Chốt family gồm `m` giả thuyết, mức mục tiêu `q`, quy tắc tính p-value và các phân tích chính trước khi xem kết quả.
2. Sắp p-value tăng dần `p_{(1)}\le\cdots\le p_{(m)}`.
3. Tìm **thứ hạng lớn nhất** `k` thỏa:

\[
p_{(k)}\le\frac{k}{m}q.
\]

4. Nếu có `k` thì bác bỏ **toàn bộ `H_{(1)},\ldots,H_{(k)}`**. Nếu không có thứ hạng nào đạt, không bác bỏ giả thuyết nào.

**Điểm khác Holm:** BH là **step-up**. Phải tìm **`k` lớn nhất thỏa ngưỡng**, rồi lấy tất cả p-value có thứ hạng từ 1 đến `k`; không dùng quy tắc “thấy một bước không đạt thì dừng” của Holm.

### 5.1. BH bảo đảm dưới điều kiện nào?

Thủ tục BH chuẩn kiểm soát FDR ở mức `q` khi các p-value **hợp lệ dưới các `H_0` đúng** (có tính *super-uniform*), cùng các giả định phụ thuộc thích hợp — ví dụ **độc lập** hoặc một số cấu trúc **phụ thuộc dương PRDS**. Dữ liệu phân khúc chồng lấn, cùng nhóm đối chứng hoặc nhiều KPI trên một người có thể làm p-value phụ thuộc theo cách cần kiểm tra.

Khi **không thể biện minh** dạng phụ thuộc phù hợp cho BH, có thể cân nhắc **Benjamini–Yekutieli (BY)** với ngưỡng chặt hơn để kiểm soát FDR dưới **phụ thuộc tùy ý** khi các điều kiện về p-value hợp lệ được đáp ứng. Với:

\[
c_m=\sum_{j=1}^{m}\frac{1}{j},
\]

ngưỡng BY ở thứ hạng `i` là `i q/(m c_m)`. BY thường bảo thủ hơn BH. Đây không phải lý do để luôn dùng BY: cần cân nhắc mục tiêu, thiết kế, sức mạnh và tính phù hợp của giả định.

**Không được hứa:** áp BH ở `q=0,05` bảo đảm “không quá 5% các phát hiện trong báo cáo cụ thể là sai”. Điều được nhắm tới là **kỳ vọng FDP** qua các lần lặp lại dưới điều kiện đã nêu.

## 6. Ví dụ so sánh trên mười giả thuyết

**Tình huống giả định độc lập với ví dụ 20 giả thuyết ở mục 3:** sản phẩm phân tích sự thay đổi tỷ lệ chuyển đổi ở **10 phân khúc**; trong bài, các p-value hai phía đã được tính hợp lệ từ một thiết kế kiểm định phù hợp và để minh họa quy trình BH, ta **giả định tính độc lập thích hợp** giữa các kiểm định. Mức kiểm soát:

- **FWER:** `\alpha=0,05`.
- **FDR:** `q=0,05`.
- Family gồm **toàn bộ 10 giả thuyết đã xác định trước**, không phải chỉ các p-value nhỏ được chọn để báo cáo.

Tình trạng `H_0` **thật sự đúng/sai** chỉ người biên soạn biết trong bài học. Trong nghiên cứu thực, **không có cột sự thật đó**; ta không thể đếm `V` chính xác từ một bảng p-value.

| Thứ hạng | Giả thuyết | p-value | Sự thật giả định | Ngưỡng BH `i×0,05/10` |
|--:|:--|--:|:--|--:|
| 1 | H01 | **0,001** | Có hiệu ứng (`H_0` sai) | **0,005** |
| 2 | H02 | **0,004** | Có hiệu ứng | **0,010** |
| 3 | H03 | **0,006** | Có hiệu ứng | **0,015** |
| 4 | H04 | **0,015** | **Không có hiệu ứng (`H_0` đúng)** | **0,020** |
| 5 | H05 | **0,024** | Có hiệu ứng | **0,025** |
| 6 | H06 | **0,041** | **Không có hiệu ứng** | **0,030** |
| 7 | H07 | **0,055** | Có hiệu ứng | **0,035** |
| 8 | H08 | **0,090** | **Không có hiệu ứng** | **0,040** |
| 9 | H09 | **0,210** | Có hiệu ứng | **0,045** |
| 10 | H10 | **0,800** | **Không có hiệu ứng** | **0,050** |

### 6.1. Bonferroni ở FWER 5%

```text
Ngưỡng Bonferroni = 0,05/10 = 0,005.
H01: 0,001 ≤ 0,005 → bác bỏ.
H02: 0,004 ≤ 0,005 → bác bỏ.
H03: 0,006 > 0,005 → không bác bỏ.
Các giả thuyết còn lại cũng không đạt ngưỡng.
```

**Kết quả Bonferroni:** `R=2`, bác bỏ **H01–H02**. Theo cột “sự thật” giả định, `V=0` nên FDP quan sát ở bài này là `0/2=0%`. Nhưng **một lượt không có sai không chứng minh FWER của thủ tục bằng 0**.

### 6.2. Holm ở FWER 5%

```text
H01: 0,001 ≤ 0,05/10 = 0,005000 → đạt.
H02: 0,004 ≤ 0,05/9  ≈ 0,005556 → đạt.
H03: 0,006 ≤ 0,05/8  = 0,006250 → đạt.
H04: 0,015 > 0,05/7  ≈ 0,007143 → KHÔNG đạt.
Dừng ở H04; không bác bỏ H04–H10.
```

**Kết quả Holm:** `R=3`, bác bỏ **H01–H03**. Cả ba đều là hiệu ứng thật **theo sự thật giả định của bài**, `V=0`, FDP = 0%. Holm phát hiện thêm H03 so với Bonferroni, trong khi cả hai vẫn có mục tiêu **kiểm soát FWER ≤5%** theo điều kiện phương pháp.

### 6.3. BH ở FDR 5%

So tất cả p-value đã sắp với ngưỡng BH trong bảng. Thứ hạng cao nhất thỏa `p_{(k)}\le k q/m` là **`k=5`**:

```text
H05 (hạng 5): 0,024 ≤ 5 × 0,05/10 = 0,025 → đạt.
H06 (hạng 6): 0,041 > 0,030               → không đạt.
H07 (hạng 7): 0,055 > 0,035               → không đạt.
H08–H10 cũng không đạt.
⇒ k = 5; bác bỏ H01, H02, H03, H04, H05.
```

**Kết quả BH:** `R=5`, trong đó **H04 là `H_0` đúng** nhưng vẫn bị bác bỏ. Vì trong tình huống giảng dạy biết sự thật, `V=1` và:

\[
\mathrm{FDP}_{\text{lượt này}}=\frac{V}{R}=\frac{1}{5}=20\%.
\]

**20% phát hiện sai trong một lần** không mâu thuẫn với việc một thủ tục BH hợp lệ **kiểm soát FDR ở mức 5% qua nhiều lần nghiên cứu**. Quy tắc về kỳ vọng **không đặt trần 5% FDP cho từng lần cụ thể**.

| Thủ tục | Mục tiêu kiểm soát | Phát hiện `R` | Sai `V` trong **lượt giả định** | FDP của lượt |
|:--|:--|--:|--:|--:|
| Bonferroni | FWER ≤ 5% | **2** (H01–H02) | **0** | **0%** |
| Holm | FWER ≤ 5% | **3** (H01–H03) | **0** | **0%** |
| BH | FDR ≤ 5% theo giả định BH | **5** (H01–H05) | **1** (H04) | **20%** |

Đừng nói từ bảng này rằng “BH có FDR 20%”, “Holm có FWER 0%” hay “BH luôn kém an toàn hơn trong mọi dữ liệu”. Bảng chỉ cho biết **FDP và việc xảy ra dương tính giả của đúng một bộ số giả định**. Muốn đánh giá FWER/FDR thực tế của một quy trình cần mô hình, thiết kế và lập luận/xác minh qua các lần lấy mẫu có liên quan.

### 6.4. Nếu nhóm chấp nhận FDR mục tiêu 10%?

Giữ nguyên **cùng mười p-value**, nhưng thay **`q=0,10` đã được lựa chọn có lý do trước khi phân tích**, ngưỡng BH thứ `i` thành `i×0,01`. Hạng 7 có `0,055\le0,070`; hạng 8 có `0,090>0,080`; hạng 9 và 10 đều không đạt. Vì vậy `k=7`, bác bỏ **H01–H07**.

Trong **bộ dữ liệu minh họa**, `R=7` và **H04, H06** là hai phát hiện sai, nên `FDP=2/7≈28,57%`. Mục tiêu `q=10%` vẫn là **kỳ vọng FDP**, không phải ràng buộc tỷ lệ sai tối đa 10% ở bảng vừa thấy.

**Không nên** đổi từ `q=5%` sang `q=10%` sau khi thấy số phát hiện chưa đủ cho một câu chuyện kinh doanh hấp dẫn. Nếu làm phân tích nhạy cảm với nhiều mức `q`, phải ghi rõ chúng là các **kịch bản hậu nghiệm**, không thay thế mức đã chốt.

## 7. Kiểm định nhiều lần: thế nào là một “family”?

Định nghĩa family là bước thiết kế cốt lõi; nếu chọn lại family **sau khi xem p-value**, mọi phương pháp hiệu chỉnh cũng có thể bị lạm dụng.

**Ví dụ:** một thí nghiệm giao diện có:

- 4 KPI: chuyển đổi, doanh thu/khách, tỷ lệ lỗi thanh toán, thời gian tải;
- 3 thiết bị: desktop, iOS, Android;
- 5 khu vực;
- 2 lần phân tích trung gian đã dự định.

Nhìn riêng số phép so sánh theo **KPI × thiết bị × khu vực** đã có tối đa `4×3×5=60` kiểm định nếu thực sự kiểm tra đủ mọi tổ hợp. Hai lần xem dữ liệu thêm có thể làm tăng cơ hội đưa ra quyết định sai nếu dùng ngưỡng cố định sai cách.

**Không bắt buộc gom mọi phân tích của cả công ty vào một family khổng lồ.** Family phải bám **quyết định khoa học/kinh doanh chung và tuyên bố xác nhận**. Ví dụ có thể có:

1. **Một KPI chính** với kế hoạch kiểm định xác nhận riêng, cùng quy tắc dừng và giám sát an toàn.
2. **Một family giả thuyết xác nhận thứ cấp** được xác định trước với mức lỗi và thứ tự/điều chỉnh thích hợp.
3. **Một family khám phá theo phân khúc** để dùng FDR và chọn giả thuyết cần kiểm tra lại trong dữ liệu mới.

Một cơ cấu có nhiều family chỉ hợp lệ khi có **lý do và quy tắc phân bổ mức lỗi/ra quyết định đã chốt**; không được đưa những phát hiện thất bại sang một family nhỏ mới rồi tuyên bố `m` đã giảm.

### 7.1. Những kiểm định nào phải tính vào m?

Mẫu số `m` của Bonferroni/BH bao gồm **toàn bộ giả thuyết trong family đã được đưa vào quy trình**, kể cả p-value lớn, kết quả âm và kết quả không được chọn hiển thị. Không được chỉ lọc các p-value `<0,05` rồi hiệu chỉnh trên danh sách đã lọc.

Nếu có giả thuyết không thể kiểm định vì dữ liệu thiếu, phải ghi quy tắc xử lý/loại từ **trước** hoặc theo kế hoạch có kiểm soát; không chọn loại theo p-value. Phân tích thực tế còn cần cách xử lý:

- Hai phía hay một phía theo câu hỏi đã đăng ký;
- Các phân tích phân khúc chồng lấn hoặc có chung nhóm đối chứng;
- Nhiều thời điểm đọc p-value (*peeking*);
- Việc điều chỉnh theo đồng biến, lựa chọn mô hình hoặc ngưỡng KPI sau khi xem kết quả;
- Các báo cáo nhiều đợt từ cùng dữ liệu hoặc cùng nghiên cứu.

FWER/FDR là công cụ cho **nhiều giả thuyết trong một family đã xác định**; chúng **không tự giải quyết** mọi vấn đề lựa chọn kết quả, thiếu dữ liệu, phân tầng ngẫu nhiên hoặc kiểm định tuần tự.

## 8. Mẫu thử nghiệm Python/pandas với p-value điều chỉnh

Đoạn mã sử dụng `pandas` và `statsmodels.stats.multitest.multipletests`. Nó đọc **mười p-value giả định** và một cột “`is_true_null`” **chỉ người biên soạn biết để kiểm tra bài học**. Trong nghiên cứu thực, không có cột sự thật và **không thể đo FDP thật** từ các p-value quan sát.

Đây là **mã mẫu để người học chạy** trong môi trường có gói phù hợp, **không tuyên bố đã thực thi** trong quá trình viết bài.

```python
import pandas as pd
from math import isclose
from statsmodels.stats.multitest import multipletests

tests = pd.DataFrame(
    [
        ("H01", 0.001, False),
        ("H02", 0.004, False),
        ("H03", 0.006, False),
        ("H04", 0.015, True),
        ("H05", 0.024, False),
        ("H06", 0.041, True),
        ("H07", 0.055, False),
        ("H08", 0.090, True),
        ("H09", 0.210, False),
        ("H10", 0.800, True),
    ],
    columns=["hypothesis", "p_value", "is_true_null"],
)

# 1. Kiểm tra family cố định trước khi so các phương pháp.
m = len(tests)
alpha = 0.05
q = 0.05
assert m == 10
assert tests["hypothesis"].is_unique
assert tests["p_value"].between(0, 1).all()
assert tests["p_value"].is_monotonic_increasing

# 2. Bonferroni, Holm: kiểm soát FWER theo điều kiện p hợp lệ.
rej_bonf, p_bonf, _, _ = multipletests(
    tests["p_value"], alpha=alpha, method="bonferroni"
)
rej_holm, p_holm, _, _ = multipletests(
    tests["p_value"], alpha=alpha, method="holm"
)

# 3. Benjamini-Hochberg: kiểm soát FDR khi điều kiện BH phù hợp.
rej_bh, p_bh, _, _ = multipletests(
    tests["p_value"], alpha=q, method="fdr_bh"
)

tests["reject_bonf"] = rej_bonf
tests["reject_holm"] = rej_holm
tests["reject_bh"] = rej_bh
tests["p_adj_bonf"] = p_bonf
tests["p_adj_holm"] = p_holm
tests["p_adj_bh"] = p_bh

assert tests.loc[rej_bonf, "hypothesis"].tolist() == ["H01", "H02"]
assert tests.loc[rej_holm, "hypothesis"].tolist() == ["H01", "H02", "H03"]
assert tests.loc[rej_bh, "hypothesis"].tolist() == [
    "H01", "H02", "H03", "H04", "H05"
]

# Cách kiểm tra ngưỡng BH step-up bằng tay.
ordered = tests.sort_values("p_value").reset_index(drop=True)
ordered["rank"] = range(1, m + 1)
ordered["bh_threshold"] = ordered["rank"] * q / m
eligible = ordered.loc[
    ordered["p_value"] <= ordered["bh_threshold"], "rank"
]
k = int(eligible.max()) if not eligible.empty else 0
assert k == 5
assert isclose(float(tests.loc[
    tests["hypothesis"].eq("H05"), "p_adj_bh"
].iloc[0]), 0.048)

# 4. Chỉ bài học này mới cho phép biết H0 nào thực sự đúng.
def realized_fdp(rejections, truth_null):
    r = int(rejections.sum())
    v = int((rejections & truth_null).sum())
    return r, v, v / max(r, 1)

truth = tests["is_true_null"]
bonf_r, bonf_v, bonf_fdp = realized_fdp(tests["reject_bonf"], truth)
holm_r, holm_v, holm_fdp = realized_fdp(tests["reject_holm"], truth)
bh_r, bh_v, bh_fdp = realized_fdp(tests["reject_bh"], truth)
assert (bonf_r, bonf_v) == (2, 0)
assert (holm_r, holm_v) == (3, 0)
assert (bh_r, bh_v) == (5, 1)
assert isclose(bh_fdp, 0.20)

# 5. Kịch bản phụ BH với q = 10%; KHÔNG thay mức chính đã chốt.
rej_bh10, _, _, _ = multipletests(
    tests["p_value"], alpha=0.10, method="fdr_bh"
)
bh10_r, bh10_v, bh10_fdp = realized_fdp(
    pd.Series(rej_bh10), truth
)
assert (bh10_r, bh10_v) == (7, 2)
assert isclose(bh10_fdp, 2/7)

print(tests[[
    "hypothesis", "p_value", "p_adj_bonf",
    "p_adj_holm", "p_adj_bh",
    "reject_bonf", "reject_holm", "reject_bh"
]])
print("Bonferroni: R, V, FDP =", bonf_r, bonf_v, bonf_fdp)
print("Holm:        R, V, FDP =", holm_r, holm_v, holm_fdp)
print("BH q=5%:    R, V, FDP =", bh_r, bh_v, bh_fdp)
print("BH q=10%:   R, V, FDP =", bh10_r, bh10_v, bh10_fdp)
```

**Ý nghĩa của p-value điều chỉnh:** khi dùng một thủ tục cụ thể (Bonferroni/Holm/BH), `p_adj ≤ alpha` hoặc `≤q` theo đúng loại kiểm soát tương ứng xác định việc bác bỏ trong family đó. **P-value điều chỉnh không phải xác suất `H_0` đúng**, và `p_adj_BH` không phải xác suất riêng rằng kết quả ấy là dương tính giả.

### 8.1. R: cùng danh sách p-value với p.adjust

`base R` hỗ trợ nhiều phương pháp qua `p.adjust()`:

```r
p <- c(0.001, 0.004, 0.006, 0.015, 0.024,
       0.041, 0.055, 0.090, 0.210, 0.800)
names(p) <- sprintf("H%02d", seq_along(p))

alpha <- 0.05
q <- 0.05

p_bonf <- p.adjust(p, method = "bonferroni")
p_holm <- p.adjust(p, method = "holm")
p_bh <- p.adjust(p, method = "BH")
p_by <- p.adjust(p, method = "BY")  # Lựa chọn thận trọng hơn khi cần.

reject_bonf <- names(p_bonf)[p_bonf <= alpha]
reject_holm <- names(p_holm)[p_holm <= alpha]
reject_bh <- names(p_bh)[p_bh <= q]

stopifnot(
  identical(reject_bonf, c("H01", "H02")),
  identical(reject_holm, c("H01", "H02", "H03")),
  identical(reject_bh, paste0("H0", 1:5)),
  abs(p_bh["H05"] - 0.048) < 1e-12
)

print(data.frame(
  hypothesis = names(p),
  raw_p = unname(p),
  Bonferroni = unname(p_bonf),
  Holm = unname(p_holm),
  BH = unname(p_bh),
  BY = unname(p_by)
))
```

Kết quả R/Python cùng danh sách p-value chỉ giúp **đối chiếu công thức**, không tạo bằng chứng rằng p-value đầu vào hợp lệ, các giả thuyết thực sự độc lập hoặc nghiên cứu đã được tiền đăng ký.

## 9. Chọn FWER hay FDR theo mục tiêu kinh doanh

| Tình huống | Hướng cân nhắc | Lý do và giới hạn |
|:--|:--|:--|
| **Kiểm định xác nhận** của một KPI chính quan trọng, một tuyên bố sản phẩm có rủi ro cao | Ưu tiên kế hoạch kiểm soát **FWER** và thiết kế thử nghiệm chặt chẽ. | Một kết luận sai có thể dẫn đến quyết định triển khai/tác động lớn; `FWER≤\alpha` nhắm đến nguy cơ ít nhất một sai trong family. |
| Nhiều KPI hoặc nhóm kết quả dùng làm cơ sở khẳng định “đã chứng minh tác động” | Xác định family xác nhận; cân nhắc **Holm, Bonferroni, phân cấp kiểm định** hoặc phương pháp phù hợp. | Tránh công bố chọn lọc một kết quả từ nhiều lần thử. |
| **Khám phá hàng chục/hàng trăm đặc trưng hoặc phân khúc** để tìm ứng viên cần kiểm tra tiếp | Có thể ưu tiên **FDR (BH/BY khi điều kiện thích hợp)**. | Chấp nhận khả năng có một số dương tính giả đổi lấy power; phải xác nhận phát hiện ở dữ liệu mới nếu dùng cho quyết định lớn. |
| Kiểm định nhiều phân khúc có **chồng lấn khách hàng hoặc dùng cùng đối chứng** | Xem **cấu trúc phụ thuộc p-value** và các phương pháp phù hợp, không mặc định BH luôn bảo đảm. | Sự phụ thuộc, cỡ mẫu nhỏ và thay đổi mô hình hậu nghiệm có thể làm bảo đảm sai lệch. |
| Một KPI an toàn/tuân thủ có hậu quả khi bỏ sót tác hại | Xây dựng kế hoạch về **cả loại I, loại II, power, biên an toàn và giám sát**. | Chỉ đặt FWER thấp không có nghĩa đủ power để phát hiện tác hại; không bác bỏ không chứng minh an toàn. |

**Không có một tỷ lệ sai nào tự tạo “ngưỡng quyết định kinh doanh đúng”.** Ngay cả khi kiểm soát FWER/FDR, vẫn cần kích thước hiệu ứng, khoảng tin cậy tương ứng, rủi ro quyết định, cơ chế dữ liệu thiếu, độ ổn định theo thời gian và đánh giá nhân quả nếu cần.

### 9.1. So sánh các lời hứa đúng và sai

| Cách nói | Đánh giá |
|:--|:--|
| “Holm ở `\alpha=5%` kiểm soát xác suất có ít nhất một dương tính giả trong family, nếu các p-value hợp lệ và quy trình đã chốt.” | **Đúng về mục tiêu bảo đảm**. |
| “BH ở `q=5%` kiểm soát **kỳ vọng tỷ lệ** dương tính giả trong các phát hiện theo giả định phụ thuộc phù hợp.” | **Đúng về mục tiêu bảo đảm**. |
| “BH `q=5%` nghĩa là mỗi kết luận có 95% xác suất đúng.” | **Sai**. |
| “FDR 5% nghĩa là báo cáo nào cũng có tối đa 5% kết quả sai.” | **Sai**. |
| “FWER 5% nghĩa là sẽ không bao giờ có phát hiện sai.” | **Sai**; rủi ro vẫn có thể xảy ra, chỉ được khống chế ở mức đã chọn. |
| “Nhóm phân tích được phép chỉ hiệu chỉnh các p-value nhỏ đã tìm thấy.” | **Sai** nếu làm như vậy thay đổi family sau khi nhìn dữ liệu. |

## 10. Những lỗi thường gặp làm mất bảo đảm của điều chỉnh

1. **Định nghĩa family sau khi thấy kết quả:** chọn 3 phân khúc đẹp từ 30 phân khúc rồi hiệu chỉnh theo `m=3`. Điều này không bảo vệ được rủi ro do 30 lần tìm kiếm ban đầu.
2. **Nhìn p-value nhiều lần và dừng khi đạt:** một lần hiệu chỉnh BH/Holm ở lần cuối **không tự chữa** việc chọn thời điểm báo cáo sau nhiều lần nhìn dữ liệu. Cần thiết kế tuần tự/multiplicity theo thời gian.
3. **Kiểm định trên dữ liệu có chọn lọc:** chỉ nhìn khách đã quay lại, chỉ giữ đơn đã ghi nhận, hoặc loại phân khúc có kết quả xấu sau khi xem. Điều chỉnh p-value không sửa thiên lệch chọn mẫu hay sai estimand.
4. **Giả định độc lập khi dữ liệu cùng người/cùng cửa hàng/cùng nhóm đối chứng:** SE và p-value gốc có thể đã sai; điều chỉnh từ những p-value không hợp lệ không cứu được kết luận.
5. **Bỏ qua sự phụ thuộc giữa p-value của các kiểm định:** BH tiêu chuẩn không bảo đảm FDR dưới mọi cấu trúc phụ thuộc. Cần xem thiết kế, PRDS hay các lựa chọn khác như BY khi phù hợp.
6. **Nhầm FDR với FDP của một lần:** thấy 1/5 = 20% rồi kết luận “BH luôn có FDR 20%”, hoặc thấy 0 sai trong một lượt rồi kết luận “Holm có FWER bằng 0”.
7. **Nhầm p-value điều chỉnh với xác suất giả thuyết đúng/sai:** p-value là xác suất dữ liệu dưới mô hình giả thuyết không và quy tắc kiểm định; không tự chuyển thành xác suất hậu nghiệm của giả thuyết.
8. **Đổi `q`/`\alpha` vì số phát hiện:** thử mức 1%, 5%, 10% rồi chỉ công bố mức tạo câu chuyện mong muốn, không ghi là phân tích nhạy cảm/hậu nghiệm.
9. **Không đo power và độ lớn hiệu ứng:** phương pháp bảo thủ có thể bỏ sót tín hiệu quan trọng; phương pháp phát hiện nhiều hơn có thể trả về hiệu ứng rất nhỏ không đáng triển khai.
10. **Không tách khám phá và xác nhận:** một phát hiện qua sàng lọc FDR cần được gắn nhãn khám phá và có kế hoạch xác nhận độc lập trước tuyên bố tác động mạnh.

## 11. Quy trình áp dụng vào DATA_ANALYTICS

Một kế hoạch phân tích nhiều giả thuyết nên có các bước:

1. **Định nghĩa câu hỏi và tổng thể:** KPI, thời gian, đơn vị phân tích, nhóm khách và tác động có ý nghĩa kinh doanh.
2. **Liệt kê family trước khi nhìn p-value:** toàn bộ giả thuyết chính/phụ/phân khúc, quy tắc chọn, cỡ mẫu và các phân tích trung gian.
3. **Chọn mục tiêu lỗi:** FWER nếu cần ngăn nguy cơ có bất kỳ dương tính giả nào trong một tập tuyên bố xác nhận; FDR nếu mục đích chủ yếu là sàng lọc nhiều tín hiệu.
4. **Chọn phương pháp và mức lỗi:** Bonferroni/Holm với `\alpha`; BH/BY với `q`, cân nhắc cấu trúc phụ thuộc và các điều kiện.
5. **Chốt thiết kế và tính hợp lệ của p-value:** độc lập/cụm, điều chỉnh nền, mô hình, kiểm định một/hai phía, thiếu dữ liệu, power và quy tắc dừng.
6. **Tính toàn bộ p-value của family:** lưu cả kết quả không đạt, không lọc trước theo p hoặc dấu hiệu ứng.
7. **Áp thủ tục đã chốt:** ghi p-value thô, p-value điều chỉnh, thứ hạng (nếu có), mức lỗi và trạng thái bác bỏ.
8. **Báo kích thước hiệu ứng và độ bất định:** lưu ý **khoảng tin cậy 95% riêng rẽ chưa tự tạo khoảng đồng thời 95% cho cả family**; khi cần báo bảo đảm đồng thời, chọn phương pháp khoảng phù hợp.
9. **Tách phát hiện xác nhận và khám phá:** ghi rõ giới hạn, các thay đổi hậu nghiệm và nhu cầu tái kiểm định.
10. **Lưu khả năng tái chạy:** snapshot, mã, danh sách family, cấu trúc phụ thuộc được giả định, ngưỡng, điều chỉnh, toàn bộ số kiểm định và các quyết định.

**Báo cáo tốt** không chỉ viết “5 phân khúc có ý nghĩa thống kê”. Nên nói rõ: *Trong family 10 kiểm định hai phía đã chốt, Benjamini–Hochberg ở mức FDR mục tiêu 5% chọn 5 phân khúc. Đây là danh sách ứng viên theo thủ tục và giả định được dùng, không có nghĩa ta biết chính xác tỷ lệ phát hiện sai trong lần nghiên cứu này hoặc đã chứng minh lợi ích nhân quả.*

## 12. Bài tập tự kiểm tra

**Tình huống độc lập:** một nhóm nghiên cứu thử thay đổi nội dung trên **6 phân khúc**. Các p-value **hai phía** đã được tính hợp lệ và sắp tăng dần. Mục tiêu khám phá được chốt từ trước là **BH ở `q=10%`**; nếu cần một tập kết luận xác nhận, nhóm cũng minh họa **Bonferroni/Holm với FWER `\alpha=5%`**.

| Thứ hạng | Giả thuyết | p-value | Sự thật giả định, **chỉ người biên soạn biết** |
|--:|:--|--:|:--|
| 1 | G01 | 0,004 | Có hiệu ứng (`H_0` sai) |
| 2 | G02 | 0,011 | **Không có hiệu ứng (`H_0` đúng)** |
| 3 | G03 | 0,030 | Có hiệu ứng |
| 4 | G04 | 0,045 | Có hiệu ứng |
| 5 | G05 | 0,090 | **Không có hiệu ứng** |
| 6 | G06 | 0,300 | **Không có hiệu ứng** |

**Yêu cầu — làm trước khi xem đáp án:**

1. Tính ngưỡng Bonferroni với `m=6`, `\alpha=0,05` và liệt kê giả thuyết bị bác bỏ.
2. Áp dụng **Holm step-down** ở `\alpha=0,05`. Đừng bỏ qua quy tắc dừng ở bước đầu không đạt.
3. Tạo bảng ngưỡng BH `i×0,10/6` ở các thứ hạng từ 1 đến 6; tìm `k` lớn nhất và danh sách phát hiện.
4. Từ **sự thật giả định được cung cấp**, tính `R`, `V` và **FDP** của lượt phân tích BH. Có được gọi kết quả đó là “FDR thật của BH” không?
5. Nếu thực hiện **6 kiểm định độc lập, tất cả `H_0` đều đúng**, và bác bỏ mỗi `H_0` riêng ở `\alpha=0,05` mà không điều chỉnh, nguy cơ có ít nhất một sai xấp xỉ bao nhiêu? Vì sao trong trường hợp toàn bộ `H_0` đúng thì FDR bằng FWER?
6. Nếu cả sáu kiểm định đều dùng **chung đối chứng và các phân khúc chồng lấn**, cần xem lại giả định nào trước khi tuyên bố BH đảm bảo FDR `q=10%`?

### Đáp án tự đối chiếu

**1. Bonferroni:** `0,05/6≈0,008333`. Chỉ **G01 (0,004)** đạt ngưỡng; `R=1`, `V=0` theo sự thật giả định.

**2. Holm:**

```text
G01: 0,004 ≤ 0,05/6 ≈ 0,008333 → đạt.
G02: 0,011 > 0,05/5 = 0,010000 → không đạt.
DỪNG tại G02. Chỉ bác bỏ G01.
```

**3. BH ở `q=0,10`:**

| Thứ hạng `i` | p-value | Ngưỡng `i×0,10/6` | Đạt điều kiện ở hạng này? |
|--:|--:|--:|:--|
| 1 | 0,004 | ≈ 0,01667 | Có |
| 2 | 0,011 | ≈ 0,03333 | Có |
| 3 | 0,030 | = 0,05000 | Có |
| 4 | 0,045 | ≈ 0,06667 | Có |
| 5 | 0,090 | ≈ 0,08333 | Không |
| 6 | 0,300 | = 0,10000 | Không |

Thứ hạng lớn nhất đạt điều kiện là **`k=4`**. BH bác bỏ **G01–G04**.

**4. FDP của một lượt:** `R=4`, trong đó **G02 là một `H_0` đúng bị bác bỏ** nên `V=1`. `FDP=1/4=25%`. **Không được gọi đây là FDR của thủ tục**, vì FDR là **kỳ vọng FDP trên nhiều lần nghiên cứu**, còn 25% chỉ thuộc bảng giả định này.

**5. Toàn bộ sáu `H_0` đúng, các kiểm định độc lập:**

```text
FWER = 1 − 0,95^6 ≈ 0,2649 = 26,49%.
```

Khi tất cả `H_0` đúng, nếu có phát hiện thì **mọi phát hiện đều sai** (`V=R`). Do đó `FDP=1` khi `R>0` và `0` khi không phát hiện gì; từ đó `FDR=P(R>0)=FWER≈26,49%` trong mô hình này.

**6. Cấu trúc phụ thuộc:** p-value có thể **tương quan vì dùng chung người/đối chứng hoặc phân khúc chồng lấn**. Phải kiểm tra từng p-value hợp lệ và liệu phụ thuộc có đáp ứng điều kiện cho BH (ví dụ độc lập hoặc PRDS) hay không. Nếu không bảo đảm, cân nhắc phương pháp phù hợp như BY, kế hoạch kiểm định có cấu trúc hoặc phương pháp chuyên biệt; không mặc định BH cơ bản đảm bảo FDR dưới mọi dạng phụ thuộc.

## 13. Checklist trước khi công bố các phát hiện

- [ ] Đã xác định **family**, tổng số giả thuyết `m` và quy tắc chọn trước khi nhìn kết quả.
- [ ] Đã tách rõ **FWER = P(ít nhất một phát hiện sai)** và **FDR = E(tỷ lệ phát hiện sai)**, không dùng nhầm FDP của một lượt.
- [ ] Đã xác định **mục tiêu kiểm soát `\alpha` hay `q`** dựa trên rủi ro và mục đích xác nhận/khám phá.
- [ ] Đã kiểm tra p-value hợp lệ, thiết kế lấy mẫu, **phụ thuộc giữa kiểm định** và mức độ hoàn tất dữ liệu.
- [ ] Đã chọn Bonferroni/Holm/BH/BY **theo điều kiện áp dụng**, không chọn sau khi thấy số phát hiện.
- [ ] Đã dùng đúng **step-down của Holm** và **step-up của BH**, kiểm tra thứ hạng/ngưỡng khi cần.
- [ ] Đã tính cả những kiểm định **không đạt**, không tự giảm `m` bằng cách loại p-value lớn.
- [ ] Đã quản lý **nhiều KPI, phân khúc và nhiều lần xem dữ liệu**, không coi một lần chỉnh p-value là đủ sửa mọi sai lệch.
- [ ] Đã báo **kích thước hiệu ứng, khoảng tin cậy và ý nghĩa kinh doanh** bên cạnh kết luận thống kê.
- [ ] Đã phân biệt **phát hiện khám phá với bằng chứng xác nhận**, không suy tác động nhân quả từ p-value một mình.
- [ ] Đã lưu kế hoạch, phiên bản dữ liệu, danh sách giả thuyết, phương pháp điều chỉnh và kết quả để **tái chạy/kiểm toán**.

**Ghi nhớ:** FWER kiểm soát **nguy cơ mắc ít nhất một sai lầm trong toàn family**; FDR kiểm soát **kỳ vọng tỷ trọng dương tính giả trong các kết quả được bác bỏ**. Bonferroni/Holm thường phù hợp khi cần bảo vệ một tập tuyên bố xác nhận; BH có thể giúp khám phá nhiều tín hiệu hơn khi các điều kiện của nó phù hợp. **Cả hai đều không bảo đảm “không bao giờ sai”, không cho biết sự thật của mỗi giả thuyết và không sửa được thiết kế nghiên cứu sai.** Trong DATA_ANALYTICS, hãy chốt family, mục tiêu lỗi và phương pháp trước phân tích, rồi gắn kết quả với độ lớn tác động, độ bất định và quyết định kinh doanh có căn cứ.
