# Điều chỉnh theo Holm hoặc Benjamini–Hochberg cho một họ giả thuyết

> **Chương:** Kiểm định nâng cao  
> **Phạm vi:** DATA_ANALYTICS — chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ.

## 1. Bài toán: kiểm định sáu phân khúc, có bao nhiêu kết luận đáng tin?

Nhóm sản phẩm của một **nền tảng cho thuê giả định** thực hiện A/B test giao diện đặt thuê mới B so với A. Sau khi khóa dữ liệu, nhóm kiểm tra KPI **tỷ lệ người có ít nhất một đơn thuê hoàn tất trong 14 ngày** trên sáu phân khúc thị trường được định nghĩa trước.

Các phép kiểm định cho p-value lần lượt nhỏ hơn 0,05 ở **năm trong sáu** phân khúc. Một báo cáo vội vàng có thể viết:

> “Phiên bản B có tác động có ý nghĩa thống kê ở năm phân khúc.”

Vấn đề: nếu mỗi phân khúc được thử riêng ở mức 5%, việc thử **sáu giả thuyết** tạo ra nhiều cơ hội cho **phát hiện dương tính giả**. Cần quyết định **họ giả thuyết** nào cùng được xem xét và muốn kiểm soát **loại rủi ro sai lầm nào**:

- **Holm:** kiểm soát **family-wise error rate (FWER)** — xác suất mắc **ít nhất một** lỗi bác bỏ giả thuyết không đúng trong họ.
- **Benjamini–Hochberg (BH):** kiểm soát **false discovery rate (FDR)** — **kỳ vọng** về tỷ phần kết luận bác bỏ sai trong các kết luận bác bỏ, dưới những điều kiện của phương pháp.

Cùng một bộ p-value có thể dẫn đến hai tập kết luận khác nhau **mà không có phép tính nào sai**. Hai thủ tục bảo vệ **hai mục tiêu lỗi khác nhau**; lựa chọn phải căn cứ vào cách nhóm sẽ dùng phát hiện, **không** căn cứ vào phương pháp nào cho nhiều ô “đạt” hơn.

**Sau bài học, người học có thể:**

1. Định nghĩa đúng **một họ giả thuyết** theo các kết luận dự định công bố.
2. Giải thích, phân biệt và chọn mục tiêu **FWER** hoặc **FDR**.
3. Sắp xếp p-value và áp dụng đúng thuật toán **Holm step-down** và **BH step-up**.
4. Tự tính p-value đã điều chỉnh, đối soát với Python và R, giữ nguyên ID giả thuyết.
5. Hiểu các giả định về p-value, phụ thuộc, dừng thử nghiệm và lựa chọn giả thuyết.
6. Báo cáo kết quả kèm **ước lượng hiệu ứng, hướng, cỡ mẫu và giới hạn**, không chỉ cột `significant`.

**Mọi con số và mã phân khúc trong bài là dữ liệu học tập giả định**, không phải số liệu sản phẩm thật.

## 2. Chốt thiết kế và đơn vị đo trước khi điều chỉnh p-value

Giả sử nhóm sản phẩm **đã chốt kế hoạch phân tích trước khi xem outcome**:

| Thành phần | Định nghĩa minh họa |
| --- | --- |
| Thiết kế | A/B test gán biến thể ngẫu nhiên ở cấp **người dùng** |
| Outcome | `completed_14d=1` nếu user có ít nhất một đơn `COMPLETED` hợp lệ trong 14 ngày sau phân bổ; ngược lại bằng 0 |
| Đơn vị phân tích | Một user đủ điều kiện trong một phân khúc, không phải số dòng đơn |
| Phương pháp phân tích | So sánh **hai tỷ lệ độc lập** trong từng phân khúc, dùng kiểm định hợp lệ với thiết kế và mẫu tương ứng |
| Cửa sổ quan sát | Mọi người trong tập phân tích đã có đủ 14 ngày theo dõi trước mốc trích xuất |
| Phân khúc | Sáu nhóm **M_A, M_B, M_C, M_D, M_E, M_F**, loại trừ nhau, do kế hoạch xác định trước |
| Họ công bố | **Sáu** tuyên bố xác nhận “A và B khác nhau về KPI chính trong phân khúc M_i” |
| Hướng so sánh | Hai phía, B khác A; không tự đổi thành một phía sau khi xem kết quả |
| Ngưỡng Holm | \(\alpha=0{,}05\) cho **cả họ** |
| Ngưỡng BH | \(q=0{,}05\) cho **FDR của họ** |
| P-value đầu vào | Sáu p-value giả định, mỗi giá trị đã được tính đúng cho một giả thuyết và kiểm định tương ứng |
| Kỳ/snapshot | Cùng một phiên bản metric, một bản chốt dữ liệu, không xem lặp để dừng theo p |

Đối với phân khúc \(g\), định nghĩa:

\[
\Delta_g=p_{B,g}-p_{A,g},
\]

trong đó \(p_{B,g}\) và \(p_{A,g}\) là xác suất hoàn tất trong 14 ngày của người dùng thuộc phân khúc \(g\) nếu nhận B hoặc A, theo quần thể đích và thiết kế đã xác định.

Với từng nhóm \(g\):

\[
H_{0,g}:\Delta_g=0,
\qquad
H_{1,g}:\Delta_g\ne0.
\]

**Một giả thuyết = một tuyên bố xác nhận dự kiến**, không phải một kết quả có p nhỏ.

Ở đây sáu nhóm được định nghĩa để minh họa **một họ**. Mã M_A–M_F không tương ứng với tên địa lý, thương hiệu hoặc nhóm khách hàng thực tế. Không tự lấy tên phân khúc khác từ dữ liệu của bài khác để thay thế.

### Một điều kiện quan trọng về p-value

Để điều chỉnh nhiều phép kiểm định, trước hết mỗi p-value phải **hợp lệ dưới giả thuyết không của riêng nó** theo mô hình/thiết kế sử dụng. Nếu phép thử gốc sai vì event trùng, phân bổ theo cụm nhưng xử lý người dùng như độc lập, dữ liệu chưa đủ 14 ngày hoặc nhìn nhiều lần rồi dừng tùy ý, **Holm và BH không sửa được** p-value sai ấy.

Bài này tập trung vào **điều chỉnh trên sáu p-value đã hợp lệ theo giả định**; không bịa bảng lượt thuê để suy lại chúng.

## 3. “Một họ giả thuyết” là gì và vì sao phải quyết định trước?

**Họ giả thuyết (family of hypotheses)** là tập những phép thử được liên kết bởi một mục tiêu suy luận hoặc một tập kết luận mà nhóm định **đồng thời công bố/ra quyết định**.

Một số cách chọn họ có thể có căn cứ:

- **Cùng KPI trên sáu phân khúc:** công bố “B tác động ở phân khúc nào?” → sáu kiểm định trong **một họ**, như ví dụ.
- **Sáu KPI cùng được dùng để tuyên bố B cải thiện sản phẩm:** có thể cần kiểm soát lỗi cho tập KPI ấy, tùy kế hoạch xác nhận và quy tắc quyết định.
- **Một KPI chính và nhiều KPI phụ khám phá:** có thể thiết kế **kiểm định chính một lần**, một họ riêng cho câu hỏi khám phá, và cách báo cáo khác biệt rõ ràng.
- **Thiết kế phân cấp:** chỉ thử các giả thuyết tiếp theo khi giả thuyết cấp trên đạt điều kiện, theo chiến lược gatekeeping đã chốt.
- **Tất cả kết quả mà báo cáo sẽ lựa chọn để quảng bá:** phải tính đến **toàn bộ cơ hội chọn lọc** liên quan, không chỉ những dòng được giữ lại vì p nhỏ.

**Không có cách phân họ duy nhất đúng cho mọi công ty.** Nhưng cách chọn phải **đủ nhất quán với những tuyên bố người đọc sẽ hiểu**, có tài liệu xác nhận từ trước và không được tối ưu sau khi xem p-value.

### Ví dụ về lỗi chọn họ theo kết quả

Nhà phân tích thử 30 phân khúc, thấy sáu phân khúc có p nhỏ, sau đó chỉ đưa sáu vào hàm `p.adjust` và gọi đó là “đã điều chỉnh cho họ sáu phép thử”. Họ đã **loại 24 cơ hội tìm phát hiện** ra khỏi mẫu số điều chỉnh. Kết quả **không bảo đảm** mức lỗi như công bố cho quá trình đã thực hiện.

Nếu 30 phép thử cùng phục vụ một tập tuyên bố, **m=30** hoặc một kế hoạch chọn lọc/kiểm định phân cấp thích hợp mới là điểm xuất phát, không phải **m=6 sau khi lọc p**.

### Họ có thể tách không?

Có thể — nếu hai bộ câu hỏi có **mục tiêu suy luận và quy tắc ra quyết định độc lập, được phân định có lý do từ trước**. Tuy nhiên, “tách thành nhiều họ nhỏ” chỉ để tránh điều chỉnh lớn hơn là một dạng thay đổi quy tắc theo dữ liệu.

Một báo cáo minh bạch phải nêu: **“Tôi kiểm soát lỗi đối với những tuyên bố nào, trên bao nhiêu phép thử, và không kiểm soát lỗi đối với những tuyên bố nào?”**

## 4. FWER, FDR và FDP: ba khái niệm không được đánh đồng

Xét \(m\) giả thuyết. Sau khi kiểm định, gọi:

- \(R\): tổng số giả thuyết **bị bác bỏ** trong họ.
- \(V\): số trong các bác bỏ đó mà **H0 thực sự đúng** — các **false discoveries**.
- \(S=R-V\): số bác bỏ đúng (nếu biết trạng thái thật).
- \(m_0\): số giả thuyết mà **H0 thực sự đúng** trong họ.

Trong bài toán thực tế, **V và m0 không quan sát trực tiếp**. Ta chỉ có dữ liệu, p-value và quyết định; không biết chắc giả thuyết nào thật sự đúng.

### 4.1. Family-wise error rate — FWER

\[
\boxed{\operatorname{FWER}=P(V\ge1)}.
\]

FWER là xác suất, khi lặp lại quy trình lấy mẫu và kiểm định, mắc **ít nhất một lỗi bác bỏ H0 thật** trong cả họ.

Kiểm soát FWER ở mức 0,05 có nghĩa: dưới các điều kiện bảo đảm của thủ tục, xác suất có ít nhất một false rejection trong họ **không vượt quá 5%**.

**Không có nghĩa:** xác suất mỗi phát hiện riêng lẻ đúng ít nhất 95%, hay trong 20 báo cáo chắc chắn chỉ có một báo cáo sai.

### 4.2. False discovery proportion — FDP

Với một lần phân tích:

\[
\boxed{\operatorname{FDP}=\frac{V}{\max(R,1)}}.
\]

Nếu \(R=0\), quy ước FDP = 0. FDP là **tỷ phần bác bỏ sai trong những bác bỏ của chính lần phân tích** — nhưng V thường **không biết**.

### 4.3. False discovery rate — FDR

\[
\boxed{\operatorname{FDR}=E[\operatorname{FDP}]
=E\left[\frac{V}{\max(R,1)}\right]}.
\]

FDR là **kỳ vọng** của FDP qua các lần lặp quy trình dưới mô hình/giả định.

Kiểm soát FDR ở mức \(q=0{,}05\) **không** có nghĩa:

- Mỗi phát hiện có “5% xác suất sai”.
- Trong **bốn** phát hiện được báo, chắc chắn có ít hơn 0,2 phát hiện sai.
- FDP của **một lần phân tích cụ thể** không bao giờ vượt 5%.
- Các kết quả được bảo đảm đúng với mọi dạng phụ thuộc p-value.

**Khác biệt thực hành:** FWER thường phù hợp khi **một lỗi cũng gây hậu quả lớn**, còn FDR có thể phù hợp khi đánh giá **một danh sách khám phá** và chấp nhận rủi ro một phần kết luận cần được xác minh. Cần kết hợp tác động sai lầm với cơ chế quyết định.

## 5. Bộ sáu p-value giả định và nguyên tắc giữ nguyên ID

Kết quả sáu phép thử độc lập về mặt **danh sách giả thuyết** (chưa khẳng định thống kê độc lập) được lưu theo thứ tự hệ thống:

| ID giả thuyết | Phân khúc | P-value hai phía **chưa điều chỉnh** | Tuyên bố đang kiểm tra |
| --- | --- | ---: | --- |
| H_A | M_A | **0,030** | A và B có tỷ lệ hoàn tất khác nhau trong M_A |
| H_B | M_B | **0,001** | A và B có tỷ lệ hoàn tất khác nhau trong M_B |
| H_C | M_C | **0,210** | A và B có tỷ lệ hoàn tất khác nhau trong M_C |
| H_D | M_D | **0,009** | A và B có tỷ lệ hoàn tất khác nhau trong M_D |
| H_E | M_E | **0,049** | A và B có tỷ lệ hoàn tất khác nhau trong M_E |
| H_F | M_F | **0,018** | A và B có tỷ lệ hoàn tất khác nhau trong M_F |

**Bộ p-value này là dữ kiện minh họa để học điều chỉnh**, không phải kết quả ước lượng từ bảng user/event đã cho. Không thể tính mức tăng tỷ lệ, cỡ mẫu hay độ mạnh thống kê chỉ từ sáu p-value này. Mỗi phép thử trong một thí nghiệm thật phải đi kèm đếm user A/B, tỷ lệ và hiệu ứng đo được.

Ta sử dụng đúng họ:

\[
\mathcal F=\{H_A,H_B,H_C,H_D,H_E,H_F\},
\qquad m=6.
\]

Để áp dụng Holm hoặc BH, **sắp p tăng dần** nhưng giữ khóa ID:

| Hạng \(i\) | ID | P-value đã sắp \(p_{(i)}\) |
| ---: | --- | ---: |
| 1 | H_B | **0,001** |
| 2 | H_D | **0,009** |
| 3 | H_F | **0,018** |
| 4 | H_A | **0,030** |
| 5 | H_E | **0,049** |
| 6 | H_C | **0,210** |

Các ký hiệu \(p_{(i)}\) nói về **vị trí sau sắp xếp**, không phải tên nhóm. Sau khi tính xong phải **gán lại p-value điều chỉnh và quyết định theo ID gốc**.

Nếu chỉ lấy p nhỏ rồi quên ghép ID, có thể gắn nhầm phát hiện cho phân khúc khác — đây là lỗi thực thi, không phải lỗi công thức.

## 6. Nếu không điều chỉnh, kết luận sẽ như thế nào?

Ở ngưỡng **0,05 cho từng phép thử**, quy tắc đơn giản là bác bỏ khi \(p_i\le0{,}05\):

- H_A: 0,030 → bác bỏ.
- H_B: 0,001 → bác bỏ.
- H_C: 0,210 → không bác bỏ.
- H_D: 0,009 → bác bỏ.
- H_E: 0,049 → bác bỏ.
- H_F: 0,018 → bác bỏ.

Có **5/6** p-value nhỏ hơn hoặc bằng 0,05. Nhưng **5/6 không phải tỷ lệ “phát hiện đúng”**.

Nếu **tất cả sáu H0 đều đúng** và các phép thử độc lập, xác suất ít nhất một p-value nhỏ hơn 0,05 khi kiểm định riêng từng phép sẽ là:

\[
1-(1-0{,}05)^6
=1-0{,}95^6
\approx\boxed{26{,}49\%}.
\]

Đây là **ví dụ mô hình về xác suất ít nhất một báo động giả** khi kiểm định sáu lần độc lập và mức 5%; nó **không** phải xác suất H0 đúng trong bộ dữ liệu đã quan sát.

Nếu các phép thử phụ thuộc, công thức \(1-0{,}95^6\) **không áp dụng nguyên dạng**. Chính vì vậy, việc lựa chọn thủ tục và nêu giả định phụ thuộc là một phần của kế hoạch phân tích.

## 7. Holm: kiểm soát FWER bằng quy trình step-down

Thủ tục **Holm** (Holm–Bonferroni) là một cách điều chỉnh FWER. Với các p-value hợp lệ dưới từng H0, Holm kiểm soát **FWER mạnh (strong control)** ở mức \(\alpha\) **dưới phụ thuộc bất kỳ giữa các phép thử**, không yêu cầu giả định p-value độc lập.

### Thuật toán Holm step-down

1. Chốt **m** và \(\alpha\), sắp \(p_{(1)}\le\dots\le p_{(m)}\).
2. Ở hạng \(i=1\), so sánh \(p_{(1)}\) với \(\alpha/m\).
3. Nếu đạt, bác bỏ H0 tương ứng, chuyển sang hạng \(i=2\), so với \(\alpha/(m-1)\).
4. Tiếp tục theo hạng \(i\), với ngưỡng:

\[
\boxed{t_i^{\mathrm{Holm}}=\frac{\alpha}{m-i+1}}.
\]

5. **Ngay tại hạng đầu tiên không đạt, dừng:** không bác bỏ giả thuyết ở hạng đó và **mọi hạng còn lại**, kể cả khi một p phía sau trông có vẻ đạt ngưỡng riêng.

Đó là **step-down**: bắt đầu từ p nhỏ nhất, chỉ tiếp tục khi tất cả bước trước đã qua.

### Vì sao ngưỡng tăng dần?

Ở bước 1 đang bảo vệ một họ **m=6** phép thử. Sau khi qua các bước đầu, thủ tục cho phép so sánh p còn lại với ngưỡng ít nghiêm ngặt hơn, đồng thời vẫn giữ bảo đảm FWER của cả quy trình. Không nên diễn giải rằng “đã chứng minh H0 ở các bước đầu là sai” — đây là cách tổ chức kiểm định theo tính chất của thủ tục.

Không được tự ý lấy \(\alpha/(m-i+1)\) cho mọi dòng và quyết định **độc lập từng dòng**; phải giữ quy tắc **dừng khi lần đầu không đạt**.

## 8. Tính tay Holm từng bước với sáu giả thuyết

Với \(\alpha=0{,}05\), \(m=6\):

| Hạng | ID | \(p_{(i)}\) | Ngưỡng Holm \(\alpha/(m-i+1)\) | Kết quả quy trình |
| ---: | --- | ---: | ---: | --- |
| 1 | H_B | **0,001** | **0,008333** | Đạt → bác bỏ H_B, tiếp tục |
| 2 | H_D | **0,009** | **0,010000** | Đạt → bác bỏ H_D, tiếp tục |
| 3 | H_F | **0,018** | **0,012500** | **Không đạt → dừng** |
| 4 | H_A | 0,030 | 0,016667 | Không bác bỏ vì đã dừng |
| 5 | H_E | 0,049 | 0,025000 | Không bác bỏ vì đã dừng |
| 6 | H_C | 0,210 | 0,050000 | Không bác bỏ vì đã dừng |

Kết quả theo Holm:

\[
\boxed{\text{Bác bỏ }H_B,\ H_D;\ \text{không bác bỏ }H_F,H_A,H_E,H_C.}
\]

Có **2/6** bác bỏ theo Holm. Điều đó không có nghĩa bốn H0 còn lại đã được chứng minh đúng, cũng không có nghĩa hai phát hiện có hiệu ứng kinh doanh đủ lớn.

### So với Bonferroni đơn giản

Bonferroni so **mọi p** với cùng ngưỡng:

\[
\alpha/m=0{,}05/6\approx0{,}008333.
\]

Theo đó **chỉ H_B = 0,001** được bác bỏ; H_D = 0,009 không đạt ngưỡng. Holm bác bỏ **cả H_B lẫn H_D**, minh họa lợi thế **step-down** so với Bonferroni đơn giản trên cùng họ.

**Cả Bonferroni lẫn Holm nhắm FWER**, không nên gọi chúng là “cách tính FDR”.

## 9. P-value điều chỉnh Holm: làm sao tái hiện bằng công thức?

Thay vì chỉ báo đạt/không đạt ở một mức \(\alpha\), có thể báo **p-value đã điều chỉnh**.

Với p đã sắp, đặt:

\[
\boxed{
\tilde p_{(i)}^{\mathrm{Holm}}
=\min\left(1,\ \max_{1\le j\le i}
\{(m-j+1)p_{(j)}\}\right).
}
\]

**Giải thích:**

- Tại mỗi hạng \(j\), nhân \(p_{(j)}\) với số giả thuyết còn lại \(m-j+1\).
- Lấy **max lũy tích từ trái sang phải**, để p điều chỉnh **không giảm** khi đi theo p đã sắp.
- Chặn kết quả trên ở **1** vì p-value nằm trong \([0,1]\).
- Bác bỏ khi \(\tilde p_i^{\mathrm{Holm}}\le\alpha\) (giữ quy ước so sánh biên nhất quán).

Tính tay:

| Hạng | ID | \(p_{(i)}\) | \((m-i+1)p_{(i)}\) | Max lũy tích = Holm adjusted p |
| ---: | --- | ---: | ---: | ---: |
| 1 | H_B | 0,001 | 6 × 0,001 = 0,006 | **0,006** |
| 2 | H_D | 0,009 | 5 × 0,009 = 0,045 | **0,045** |
| 3 | H_F | 0,018 | 4 × 0,018 = 0,072 | **0,072** |
| 4 | H_A | 0,030 | 3 × 0,030 = 0,090 | **0,090** |
| 5 | H_E | 0,049 | 2 × 0,049 = 0,098 | **0,098** |
| 6 | H_C | 0,210 | 1 × 0,210 = 0,210 | **0,210** |

Ví dụ này tình cờ có các giá trị nhân đã tăng sẵn nên phép **max lũy tích** không làm thay đổi số. **Vẫn phải thực hiện max lũy tích cho dữ liệu khác**, không được bỏ bước ấy khỏi thuật toán.

Khi đối chiếu \(\tilde p^{\mathrm{Holm}}\le0{,}05\), chỉ H_B và H_D đạt. Đây là **cùng một quy tắc quyết định** với bảng step-down ở mục 8.

**Không diễn giải** p đã điều chỉnh 0,045 của H_D là “4,5% khả năng H_D là phát hiện sai”. Nó là giá trị dùng trong một **thủ tục kiểm soát lỗi nhiều phép thử**, không phải xác suất hậu nghiệm H0 đúng.

## 10. Benjamini–Hochberg: kiểm soát FDR bằng step-up

Thủ tục **Benjamini–Hochberg (BH)** thường dùng để kiểm soát **FDR** khi đánh giá một tập nhiều giả thuyết, đặc biệt ở các bài toán khám phá. Nó cho phép nhiều phát hiện hơn trong một số bộ dữ liệu nhưng **đổi mục tiêu bảo vệ** từ FWER sang FDR.

### Thuật toán BH step-up

1. Chốt \(m\), ngưỡng FDR \(q\) và họ giả thuyết.
2. Sắp \(p_{(1)}\le\dots\le p_{(m)}\).
3. Với mỗi hạng \(i\), tính **ngưỡng BH**:

\[
\boxed{t_i^{\mathrm{BH}}=\frac{i}{m}q}.
\]

4. Tìm **hạng lớn nhất \(k\)** thỏa:

\[
\boxed{p_{(k)}\le(k/m)q}.
\]

5. Nếu có \(k\), bác bỏ **toàn bộ** giả thuyết ở hạng **1 đến k**. Nếu không có hạng nào thỏa, không bác bỏ giả thuyết nào.

Đây là **step-up**: tìm **hạng đạt cao nhất** rồi nhận **toàn bộ tiền tố**. Không phải “bước nào không đạt thì dừng” — đó là logic khác của Holm.

### Vì sao không kiểm tra mỗi dòng độc lập?

Ví dụ **riêng biệt**, không cộng thêm vào họ sáu giả thuyết: có hai p-value \(0{,}030\) và \(0{,}040\), \(m=2\), \(q=0{,}05\).

- Hạng 1: \(0{,}030>0{,}025\), không đạt ngưỡng riêng.
- Hạng 2: \(0{,}040\le0{,}050\), đạt.
- **Hạng lớn nhất đạt là k=2, BH bác bỏ cả hai**.

Nếu vừa thấy hạng 1 không đạt đã dừng, kết quả BH sẽ **sai**. Khi dùng phần mềm, nên đối soát logic **largest k** thay vì suy từ từng cờ theo hàng không có quy tắc chung.

## 11. Tính tay BH cho đúng bộ sáu p-value

Với \(q=0{,}05\), \(m=6\):

| Hạng \(i\) | ID | \(p_{(i)}\) | Ngưỡng BH \((i/6)0{,}05\) | Đạt ngưỡng riêng? |
| ---: | --- | ---: | ---: | --- |
| 1 | H_B | 0,001 | **0,008333** | Có |
| 2 | H_D | 0,009 | **0,016667** | Có |
| 3 | H_F | 0,018 | **0,025000** | Có |
| 4 | H_A | 0,030 | **0,033333** | Có |
| 5 | H_E | 0,049 | **0,041667** | Không |
| 6 | H_C | 0,210 | **0,050000** | Không |

Hạng lớn nhất đạt là:

\[
\boxed{k=4}.
\]

BH bác bỏ **H_B, H_D, H_F, H_A**, tức **4/6**. H_E có p chưa điều chỉnh **0,049 < 0,05** nhưng **không được bác bỏ** khi kiểm soát BH FDR ở \(q=0{,}05\) cho cả họ.

Điều đó không chứng minh H_E không có tác động; nó chỉ nói rằng **quy tắc ra quyết định của họ tại ngưỡng đã chốt không bác bỏ H_E**.

### Câu hỏi “BH có ưu việt hơn Holm không?”

Không có câu trả lời đúng nếu **chưa nói mục tiêu lỗi**:

- Trong bộ ví dụ, BH cho **4** bác bỏ và Holm cho **2**.
- Holm có bảo đảm về **ít nhất một** false rejection trong họ.
- BH nhắm **kỳ vọng tỷ phần** false rejections trong các bác bỏ và cần các điều kiện phụ thuộc p phù hợp.

Do đó, **không được chọn BH chỉ vì báo cáo trông ấn tượng hơn** hoặc gọi phát hiện BH là kết quả xác nhận an toàn theo tiêu chuẩn FWER.

## 12. P-value điều chỉnh BH: dùng min lũy tích từ phải sang trái

Với p đã sắp theo hạng, BH adjusted p được tính:

\[
\boxed{
\tilde p_{(i)}^{\mathrm{BH}}
=\min\left(1,\ \min_{i\le j\le m}
\left\{\frac{m}{j}p_{(j)}\right\}\right).
}
\]

Quy tắc:

1. Tính ứng viên \(\frac{m}{i}p_{(i)}\) cho từng hạng.
2. Từ **hạng cuối về đầu**, lấy **minimum lũy tích** của các ứng viên.
3. Chặn trên ở 1.
4. Gán p điều chỉnh lại đúng ID gốc.

Bảng tính:

| Hạng | ID | p gốc | \((6/i)p_{(i)}\) | BH adjusted p sau min từ phải |
| ---: | --- | ---: | ---: | ---: |
| 1 | H_B | 0,001 | **0,0060** | **0,0060** |
| 2 | H_D | 0,009 | **0,0270** | **0,0270** |
| 3 | H_F | 0,018 | **0,0360** | **0,0360** |
| 4 | H_A | 0,030 | **0,0450** | **0,0450** |
| 5 | H_E | 0,049 | **0,0588** | **0,0588** |
| 6 | H_C | 0,210 | **0,2100** | **0,2100** |

Trong bộ ví dụ, các ứng viên cũng đã tăng sẵn, nên min từ phải không đổi. **Không được bỏ bước min lũy tích khỏi chương trình tổng quát.**

So \(\tilde p_i^{\mathrm{BH}}\le q=0{,}05\), ta bác bỏ H_B, H_D, H_F, H_A. Kết quả **khớp** với thuật toán largest-k.

**Lưu ý thuật ngữ:** p-value điều chỉnh BH đôi khi được gọi không chính thức là “q-value” trên dashboard, nhưng khái niệm **q-value theo một số thủ tục ước lượng FDR khác** (ví dụ Storey) không nhất thiết giống BH adjusted p. Nên đặt tên trường `p_bh_adjusted` và nêu phương pháp, tránh nhầm.

## 13. Bảng đối chiếu cuối: raw, Bonferroni, Holm và BH

Dưới đây là **cùng một họ sáu giả thuyết** và các ngưỡng 0,05 được ghi rõ, trình bày theo thứ tự **ID gốc** để tránh gắn nhầm kết quả:

| ID | Raw p | Holm adjusted p | BH adjusted p | Raw ≤ 0,05? | Holm bác bỏ? | BH bác bỏ? |
| --- | ---: | ---: | ---: | --- | --- | --- |
| **H_A** | 0,030 | **0,090** | **0,0450** | Có | Không | **Có** |
| **H_B** | 0,001 | **0,006** | **0,0060** | Có | **Có** | **Có** |
| **H_C** | 0,210 | **0,210** | **0,2100** | Không | Không | Không |
| **H_D** | 0,009 | **0,045** | **0,0270** | Có | **Có** | **Có** |
| **H_E** | 0,049 | **0,098** | **0,0588** | Có | Không | Không |
| **H_F** | 0,018 | **0,072** | **0,0360** | Có | Không | **Có** |
| **Tổng bác bỏ** | — | — | — | **5** | **2** | **4** |

Với Bonferroni ngưỡng \(\alpha/6\), **1** giả thuyết (H_B) bị bác bỏ.

**Điều quan trọng nhất của bảng:** số bác bỏ **không phải số phát hiện chắc chắn đúng**. Muốn quyết định triển khai B, phải xem các ước lượng tác động, chiều tăng/giảm, cỡ mẫu, KPI bảo vệ, mức lợi ích tối thiểu và khả năng tái lập qua thời gian.

Mỗi phương pháp nên có tên riêng:

- `raw_p`: p-value chưa điều chỉnh.
- `holm_p_adj`: p điều chỉnh cho mục tiêu FWER.
- `bh_p_adj`: p điều chỉnh cho mục tiêu FDR.
- `reject_holm_alpha05`, `reject_bh_q05`: quyết định theo phương pháp và ngưỡng tương ứng.

Không gọi chung cột quyết định là `significant` mà không nêu phương pháp, họ và ngưỡng.

## 14. Chọn Holm hay BH dựa trên chi phí sai lầm, không dựa vào bảng kết quả

| Tình huống sử dụng | Mục tiêu lỗi hợp lý để cân nhắc | Lý do |
| --- | --- | --- |
| Sáu tuyên bố xác nhận được dùng để **triển khai trực tiếp** một thay đổi có rủi ro lớn tại từng nhóm | **Holm / FWER** | Một phát hiện giả cũng có thể dẫn đến quyết định đắt giá |
| Sàng lọc hàng chục phân khúc để chọn danh sách **nghiên cứu tiếp**, có thử nghiệm xác nhận độc lập sau đó | **BH / FDR** nếu điều kiện phù hợp | Chấp nhận rủi ro trong danh sách khám phá để tìm nhiều tín hiệu |
| Một KPI chính và nhiều KPI bảo vệ cần đồng thời thỏa điều kiện | **Kế hoạch xác nhận/guardrail riêng**, có thể kết hợp họ và gatekeeping | Một p của KPI chính không thay thế kiểm soát an toàn |
| Nhiều KPI, nhiều phân khúc, nhiều đợt nhìn | Phải xét **toàn bộ thiết kế nhiều thử**, có thể bao gồm sequential/multiplicity | Điều chỉnh một họ cố định sau khi dừng tùy ý là chưa đủ |
| Các kiểm định có phụ thuộc không rõ | **Holm** là lựa chọn FWER có tính vững theo phụ thuộc; nếu muốn FDR cần xét giả định/phương pháp khác | BH chuẩn không được bảo đảm dưới mọi cấu trúc phụ thuộc |

**Không nên áp một nguyên tắc máy móc** kiểu “dưới 10 phép thử dùng Holm, trên 10 dùng BH”. Số phép thử ảnh hưởng sức mạnh phát hiện, nhưng **mục tiêu ra quyết định và bảo đảm lỗi** mới là cơ sở chọn.

### Ví dụ quyết định kinh doanh phù hợp

Nếu mục tiêu chỉ là **xác định phân khúc để kiểm chứng bằng một A/B mới**, một danh sách bốn tín hiệu BH có thể hữu ích như **đầu mối khám phá**. Báo rõ H_A/H_F chỉ được phát hiện ở tiêu chuẩn BH, chưa đạt Holm FWER 5% của cả họ.

Nếu tổ chức muốn **công bố chắc sáu tuyên bố xác nhận** với rủi ro một false positive phải được kiểm soát chặt, báo cáo Holm có hai kết luận bác bỏ ở ngưỡng đã chốt.

**Kết luận phương pháp phải được định trước**; không nên tính cả hai rồi chọn phương pháp đưa ra nhiều “thành công” hơn mà không nêu đây là phân tích so sánh hậu kiểm.

## 15. Phụ thuộc giữa p-value: bảo đảm của Holm và điều kiện của BH

### 15.1. Holm và phụ thuộc

Holm điều chỉnh dựa trên tính hợp lệ của từng p-value dưới null. Với điều kiện đó, thủ tục **không yêu cầu các p-value độc lập** để kiểm soát FWER mạnh.

Đây là ưu điểm thực tế khi cùng một nhóm người dùng có thể xuất hiện trong nhiều KPI hoặc các test chia sẻ nguồn biến thiên, miễn là **kiểm định gốc hợp lệ** cho cấu trúc dữ liệu thật.

### 15.2. BH và phụ thuộc

BH chuẩn kiểm soát FDR ở mức \(q\) dưới những điều kiện điển hình như:

- Các p-value tương ứng thỏa **độc lập phù hợp** theo giả định; hoặc
- Một số dạng **phụ thuộc dương** được quy định về mặt lý thuyết (thường gọi là **PRDS** đối với các null p-value).

Nếu có phụ thuộc âm phức tạp, chọn mẫu thích nghi hoặc nhiều phép thử trên cùng dữ liệu theo cơ chế khó xác định, **không mặc nhiên tuyên bố BH kiểm soát FDR ở 5%**.

Trong ví dụ sáu phân khúc **loại trừ nhau**, ta giả định mô hình tạo p-value đủ hợp lệ và **độc lập hoặc thỏa điều kiện phụ thuộc cho BH** nếu muốn đưa ra bảo đảm FDR. Việc người dùng không trùng nhóm **hỗ trợ** nhưng **không tự chứng minh** hoàn toàn độc lập nếu có hiệu ứng thị trường chung, chia sẻ nguồn dữ liệu hoặc quy trình dừng/hiệu chỉnh chung.

### 15.3. Nếu phụ thuộc bất kỳ mà vẫn muốn kiểm soát FDR?

Có thể cân nhắc **Benjamini–Yekutieli (BY)** hoặc phương pháp phù hợp khác khi điều kiện cho BH không được xác nhận. BY điều chỉnh ngưỡng BH bằng hệ số điều hòa:

\[
H_m=\sum_{j=1}^{m}\frac1j.
\]

Với \(m=6\):

\[
H_6=1+\frac12+\frac13+\frac14+\frac15+\frac16
=\boxed{2{,}45}.
\]

Ngưỡng BY trở thành:

\[
t_i^{\mathrm{BY}}
=\frac{i}{m}\frac{q}{H_m}.
\]

BY thường **thận trọng hơn**, đổi lại bảo đảm FDR trong điều kiện phụ thuộc rộng hơn khi các p-value đầu vào hợp lệ. Đây là kiến thức mở rộng để **biết giới hạn** của BH, không phải yêu cầu đổi bộ ví dụ sang BY hoặc tự chọn BY sau khi xem p.

**Không tự điều chỉnh tùy tiện hệ số phụ thuộc**; nếu cần một thủ tục khác BH chuẩn, cần nêu tên, giả định và phiên bản phương pháp trong kế hoạch phân tích.

## 16. Những gì điều chỉnh p-value KHÔNG sửa được

Một bảng có cột `holm_p_adj` hoặc `bh_p_adj` **chưa đủ** để gọi kết quả đáng tin.

| Vấn đề của dữ liệu hoặc nghiên cứu | Vì sao Holm/BH không giải quyết? | Cách xử lý |
| --- | --- | --- |
| Nhóm A/B phân bổ không ngẫu nhiên nhưng kết luận nhân quả | Có thể còn nhiễu/selection | Thiết kế ngẫu nhiên hoặc phương pháp nhân quả phù hợp |
| Random theo cửa hàng nhưng kiểm định ở cấp user độc lập | SE/p gốc sai vì cụm | Kiểm định/phương sai theo cụm |
| Cùng người có nhiều dòng đơn, bị đếm nhiều lần | Grain sai, tử/mẫu sai | Một dòng/user/outcome theo kế hoạch |
| Một biến thể theo dõi 7 ngày, biến thể kia 14 ngày | KPI không so được | Chốt cửa sổ và maturity |
| Chọn 6 trong 30 test dựa trên p rồi chỉ điều chỉnh 6 | Không tính hết cơ hội chọn lọc | Họ phải phản ánh mục tiêu công bố và quy trình |
| Xem dashboard mỗi ngày rồi dừng khi p nhỏ | Không còn bảo đảm lỗi của fixed-horizon test | Sequential design hoặc lịch dừng được chốt |
| Thay đổi H1 hai phía thành một phía khi thấy chiều mong muốn | P gốc không hợp lệ cho kế hoạch ban đầu | Chốt chiều trước, phân tích hậu kiểm ghi rõ |
| Có p-value gần bằng 0 vì phần mềm underflow | Có thể hiểu nhầm p=0 tuyệt đối | Kiểm tra số học/biểu diễn, báo đúng giới hạn |
| Cỡ mẫu quá nhỏ cho xấp xỉ chuẩn | P gốc không được hiệu chuẩn | Exact/permutation/score phù hợp |
| Outcome có ý nghĩa kinh doanh ngược chiều | P nhỏ không nói B tốt hay xấu | Báo hiệu ứng có dấu, CI, guardrails |
| Thiếu dữ liệu khác nhau theo nhóm A/B | Rủi ro selection/outcome bias | Quality checks và phân tích nhạy cảm |
| Chọn phân khúc sau khi soi dữ liệu | Tập tuyên bố không được định trước | Báo exploratory, kiểm chứng độc lập |

**Quy tắc gốc:** correction chỉ điều chỉnh **rủi ro do nhiều phép kiểm định hợp lệ**, không thay thế **định nghĩa KPI, tính đúng của p-value và thiết kế suy luận**.

## 17. Hiệu ứng, khoảng tin cậy và sự khác biệt giữa “phát hiện” với “hành động”

Một p-value nhỏ (kể cả đã điều chỉnh) không cho biết:

- B làm **tăng hay giảm** hoàn tất thuê.
- Chênh lệch là **0,2 hay 10 điểm phần trăm**.
- Mức tác động có vượt ngưỡng **tối thiểu có giá trị kinh doanh** không.
- Tỷ lệ hủy, khiếu nại hoặc chi phí hỗ trợ có bị xấu đi không.
- Nhóm có đủ cỡ mẫu và dữ liệu hoàn chỉnh để triển khai không.

Vì vậy, với mỗi ID giả thuyết cần ghép thêm:

~~~text
hypothesis_id
segment_id
n_A, n_B
completed_A, completed_B
rate_A, rate_B
estimated_lift_pp
effect_direction
raw_p
holm_p_adj
bh_p_adj
ci_method
confidence_interval
family_id
family_size_m
multiplicity_method
error_target_and_threshold
metric_version
data_as_of
design_and_assumptions
decision_role  # confirmatory hoặc exploratory
~~~

### Khoảng tin cậy thông thường và điều chỉnh nhiều phép thử

**Sáu khoảng tin cậy 95% riêng lẻ** không đồng nghĩa **bao phủ đồng thời 95% cho cả sáu tham số**. Khi muốn kết luận đồng thời về nhiều hiệu ứng với bảo đảm FWER, cần xét **khoảng tin cậy đồng thời hoặc phương pháp xây khoảng phù hợp với thủ tục kiểm định đã chọn**.

Không suy rằng “Holm adjusted p ≤ 0,05” đồng nghĩa “mọi CI 95% riêng lẻ có bảo đảm đồng thời” — đây là hai mức bảo đảm khác nhau.

Với BH FDR, không thể tự chuyển từ quyết định bác bỏ thành tuyên bố các khoảng tin cậy hậu chọn lọc đều có bao phủ 95% thông thường. Nếu mục tiêu công bố dải hiệu ứng cho các phát hiện đã chọn, cần kế hoạch phù hợp cho **selective inference** hoặc diễn giải CI cá biệt có giới hạn.

### Một câu báo cáo tốt hơn “bốn nhóm significant”

> “Với sáu kiểm định hai phía đã xác định trước, tại ngưỡng \(q=0{,}05\), BH bác bỏ H_B, H_D, H_F và H_A theo mục tiêu FDR; Holm ở mức \(\alpha=0{,}05\) chỉ bác bỏ H_B và H_D theo mục tiêu FWER. Các kết quả này **chưa cung cấp riêng** hướng và độ lớn hiệu ứng; cần đối chiếu tỷ lệ A/B, CI, ngưỡng kinh doanh và KPI bảo vệ trước quyết định triển khai.”

## 18. Python: tính tự động Holm, BH và đối chiếu công thức tay

Đoạn code sử dụng **Python**, `NumPy`, `pandas` và `statsmodels`; dựng đúng bộ sáu p-value, không cần file dữ liệu ngoài. `statsmodels.stats.multitest.multipletests` trả về cờ bác bỏ và p-value đã điều chỉnh. Cần cài gói tương ứng trong môi trường của người học nếu chưa có.

~~~python
import numpy as np
import pandas as pd
from statsmodels.stats.multitest import multipletests

# Thứ tự gốc KHÔNG sắp theo p: bảo toàn ID giả thuyết.
results = pd.DataFrame(
    {
        "hypothesis_id": ["H_A", "H_B", "H_C", "H_D", "H_E", "H_F"],
        "segment_id": ["M_A", "M_B", "M_C", "M_D", "M_E", "M_F"],
        "raw_p": [0.030, 0.001, 0.210, 0.009, 0.049, 0.018],
    }
)

FAMILY_ID = "completion_14d_by_six_prespecified_segments"
ALPHA = 0.05
Q_FDR = 0.05

assert results["hypothesis_id"].is_unique
assert results["segment_id"].is_unique

p = results["raw_p"].to_numpy(dtype=float)
m = len(p)
assert m == 6
assert np.isfinite(p).all()
assert ((p >= 0) & (p <= 1)).all()

# Tính theo hàm chuẩn, cờ reject trả về theo thứ tự p đầu vào.
reject_holm, p_holm, _, _ = multipletests(
    p, alpha=ALPHA, method="holm"
)
reject_bh, p_bh, _, _ = multipletests(
    p, alpha=Q_FDR, method="fdr_bh"
)

results["holm_p_adj"] = p_holm
results["bh_p_adj"] = p_bh
results["reject_holm"] = reject_holm
results["reject_bh"] = reject_bh
results["family_id"] = FAMILY_ID

# Giá trị mong đợi theo thứ tự ID gốc A, B, C, D, E, F.
assert np.allclose(
    results["holm_p_adj"].to_numpy(),
    [0.090, 0.006, 0.210, 0.045, 0.098, 0.072]
)
assert np.allclose(
    results["bh_p_adj"].to_numpy(),
    [0.045, 0.006, 0.210, 0.027, 0.0588, 0.036]
)

assert results.loc[
    results["reject_holm"], "hypothesis_id"
].tolist() == ["H_B", "H_D"]

assert results.loc[
    results["reject_bh"], "hypothesis_id"
].tolist() == ["H_A", "H_B", "H_D", "H_F"]

assert int(results["raw_p"].le(0.05).sum()) == 5
assert int(results["reject_holm"].sum()) == 2
assert int(results["reject_bh"].sum()) == 4

print(results)
~~~

**Lưu ý:** `p_holm` và `p_bh` từ `multipletests` đã được đưa về **thứ tự đầu vào**. Khi tự cài đặt phép sắp xếp, phải làm đúng việc **unsort** trước khi ghép lại bảng ID.

### 18.1. Tự viết công thức để kiểm tra thư viện

~~~python
# Đối chiếu thuật toán tay, không thay thế thư viện đã kiểm chứng.
order = np.argsort(p, kind="stable")
p_sorted = p[order]
rank = np.arange(1, m + 1)

holm_candidates = (m - rank + 1) * p_sorted
holm_sorted = np.minimum(
    1.0,
    np.maximum.accumulate(holm_candidates)
)

bh_candidates = (m / rank) * p_sorted
bh_sorted = np.minimum(
    1.0,
    np.minimum.accumulate(bh_candidates[::-1])[::-1]
)

holm_manual = np.empty_like(p)
bh_manual = np.empty_like(p)

# Cần trả giá trị về đúng vị trí ID ban đầu.
holm_manual[order] = holm_sorted
bh_manual[order] = bh_sorted

assert np.allclose(holm_manual, p_holm)
assert np.allclose(bh_manual, p_bh)

# Quyết định từ adjusted p phải khớp hàm chuẩn.
assert np.array_equal(holm_manual <= ALPHA, reject_holm)
assert np.array_equal(bh_manual <= Q_FDR, reject_bh)
~~~

Đây cũng là kiểm tra trực tiếp cho hai công thức khác nhau:

- **Holm:** max lũy tích **từ trái sang phải**.
- **BH:** min lũy tích **từ phải sang trái**.

Không cần chuẩn hóa sáu p-value để chúng cộng thành 1: **p-value không phải các trọng số xác suất trên sáu giả thuyết**.

## 19. R: p.adjust giữ đúng họ và thứ tự giả thuyết

Trong R cơ bản, hàm `stats::p.adjust()` hỗ trợ cả `"holm"` và `"BH"`. Code sau dùng **cùng sáu p-value** và không cần gói mở rộng:

~~~r
results <- data.frame(
  hypothesis_id = c("H_A", "H_B", "H_C", "H_D", "H_E", "H_F"),
  segment_id = c("M_A", "M_B", "M_C", "M_D", "M_E", "M_F"),
  raw_p = c(0.030, 0.001, 0.210, 0.009, 0.049, 0.018),
  stringsAsFactors = FALSE
)

alpha <- 0.05
q_fdr <- 0.05
m <- nrow(results)

stopifnot(
  m == 6L,
  !anyDuplicated(results$hypothesis_id),
  !anyNA(results$raw_p),
  all(is.finite(results$raw_p)),
  all(results$raw_p >= 0 & results$raw_p <= 1)
)

results$holm_p_adj <- p.adjust(
  results$raw_p, method = "holm"
)
results$bh_p_adj <- p.adjust(
  results$raw_p, method = "BH"
)

results$reject_holm <- results$holm_p_adj <= alpha
results$reject_bh <- results$bh_p_adj <= q_fdr

stopifnot(
  isTRUE(all.equal(
    results$holm_p_adj,
    c(0.090, 0.006, 0.210, 0.045, 0.098, 0.072)
  )),
  isTRUE(all.equal(
    results$bh_p_adj,
    c(0.045, 0.006, 0.210, 0.027, 0.0588, 0.036)
  )),
  identical(
    results$hypothesis_id[results$reject_holm],
    c("H_B", "H_D")
  ),
  identical(
    results$hypothesis_id[results$reject_bh],
    c("H_A", "H_B", "H_D", "H_F")
  )
)

print(results)
~~~

### 19.1. Tham số n trong p.adjust

`p.adjust()` có đối số `n` cho phép thay đổi **tổng số giả thuyết được xem xét** so với độ dài vector p truyền vào, với những quy tắc của từng phương pháp. Trong thực tế, **không tùy tiện khai `n=6` nếu đã xét 30 phép thử** hoặc đưa dữ liệu chỉ có sáu p đã chọn lọc.

**Cách minh bạch nhất** là truyền **đúng danh sách p của toàn bộ họ đã định nghĩa**, đầy đủ cả p không nhỏ, cùng ID và phiên bản kế hoạch; nếu cần một trường hợp đặc biệt với `n` lớn hơn vector, phải ghi rõ giả thuyết nào không có p và căn cứ của phương pháp.

Không thể chữa tình trạng cherry-picking bằng cách bí mật xóa p lớn rồi coi `n` mới bằng số p còn lại.

## 20. Các trường hợp biên và quy tắc QA về đầu vào

### 20.1. P-value thiếu, NaN hoặc ngoài khoảng [0,1]

Một p-value phải thuộc \([0,1]\); giá trị `NA`/`NaN` hoặc `1.4` là **lỗi hoặc chưa có kết quả**.

Không nên tự chạy `dropna()` rồi giảm `m` từ 6 còn 5 nếu **họ sáu giả thuyết vẫn được định nghĩa**. Phải xác minh:

- Vì sao không tính được p? Thiếu số liệu, phân khúc không có mẫu, kiểm định không phù hợp hay lỗi pipeline?
- Quy tắc kế hoạch cho phép không kiểm định H đó, coi không bác bỏ, hoặc dùng một cách xử lý khác không?
- Phương pháp nào giữ đúng mức kiểm soát lỗi trong bối cảnh giả thuyết thiếu kết quả?

**Quy tắc minh họa an toàn:** chặn xuất bản bảng quyết định, đưa p thiếu vào bảng ngoại lệ và xử lý theo kế hoạch đã phê duyệt; không tự giảm mẫu số họ để có ngưỡng dễ hơn.

### 20.2. P-value bằng 0 hoặc 1

- **0** thường có thể là giá trị làm tròn/underflow số học khi p cực nhỏ, không phải xác suất null “bằng 0” theo nghĩa hậu nghiệm.
- **1** là giá trị hợp lệ, thường không bị bác bỏ tại ngưỡng nhỏ.
- Đầu ra điều chỉnh phải được chặn trong \([0,1]\).

Cần lưu p ở **độ chính xác tính toán đủ cao**, không điều chỉnh trên giá trị đã làm tròn để hiển thị. P được in `0.000` có thể thực ra là `0.0004`, dẫn đến sai thứ tự/điều chỉnh khi dùng bản in thay bản gốc.

### 20.3. P-value bằng nhau và thứ tự sắp xếp

Nếu hai giả thuyết có cùng p-value:

- Dùng thứ tự sắp xếp ổn định để báo cáo và giữ ID.
- Cả Holm/BH vẫn có quy tắc toán học xác định; không tự bẻ tie để ưu tiên phân khúc mong muốn.
- Kiểm tra p điều chỉnh theo đúng thư viện và phép gán lại ID.

### 20.4. Nhóm không có dữ liệu hoặc p không thể tính

Ví dụ nhóm M_F chưa đủ 14 ngày quan sát. Không được bỏ M_F sau khi xem các kết quả của nhóm khác để tăng số phát hiện. Có thể:

1. Trì hoãn phân tích đến khi đủ dữ liệu theo kế hoạch; hoặc
2. Báo rõ M_F không có kiểm định hợp lệ và xử lý họ theo protocol được chốt, có thể xem đó là **không có bác bỏ**; hoặc
3. Thiết kế một lần phân tích bổ sung, gắn nhãn riêng và kiểm soát lỗi theo kế hoạch phù hợp.

Không dùng một p ngẫu nhiên cho phân khúc thiếu dữ liệu.

### 20.5. Ngưỡng bằng nhau và quy ước biên

Công thức thường dùng \(p\le\alpha\) hoặc \(p\le(i/m)q\). Thực thi trong code và phần mô tả phải **nhất quán**, nhất là các p nằm sát ngưỡng. Nhiều API có thể dùng tiêu chí so sánh chính xác nội bộ khác ở ranh giới; hãy báo phương pháp và tránh quyết định dựa trên giá trị chỉ được làm tròn.

## 21. Định trước family, dừng thử nghiệm và cách sử dụng kết quả khám phá

### 21.1. Không gộp nhiều thời điểm nhìn thành một họ sáu phép

Bộ ví dụ giả định **một lần phân tích cuối**. Nếu nhóm kiểm tra sáu p mỗi ngày trong 30 ngày và dừng khi có kết quả “đẹp”, số lần nhìn làm thay đổi phân phối của quyết định.

**Holm/BH tại ngày cuối chỉ điều chỉnh sáu p của ngày đó**, không tự bù cho chiến lược **dừng theo p-value** suốt 30 ngày.

Cần dùng thiết kế **fixed horizon**, **group-sequential**, **alpha-spending**, **always-valid p-values**, hoặc chiến lược đã được thẩm định phù hợp với mục tiêu. Không tùy tiện gọi bất kỳ p từ dashboard xem liên tục là p-value hợp lệ.

### 21.2. Phân khúc định trước và phân khúc phát hiện sau

Nếu M_A–M_F được chọn vì sản phẩm có lý do kinh doanh và ghi trong kế hoạch, sáu test có thể được xem là **confirmatory** theo điều kiện thiết kế.

Nếu sáu nhóm được **tạo ra sau khi khám phá dữ liệu**, kết quả nên được ghi là **exploratory**; để xác nhận cần dữ liệu mới, sample splitting hoặc phương pháp chọn lọc/đa kiểm định được thiết kế cho quy trình thực tế.

**Không đặt lại tên khám phá thành xác nhận chỉ vì đã áp dụng BH.**

### 21.3. Có nên dùng Holm và BH trên cùng bảng?

Có thể **báo song song như một phân tích so sánh phương pháp**, với mục tiêu lỗi được giải thích minh bạch. Nhưng phải xác định trước:

- **Phương pháp nào dùng ra quyết định chính?**
- Kết quả theo phương pháp kia chỉ là **sensitivity/exploratory** hay một quyết định phụ?
- Có ảnh hưởng tới ngưỡng, kế hoạch thử nghiệm tiếp và mức tin cậy khi công bố không?

Việc thử nhiều thủ tục rồi chọn cái đưa ra nhiều phát hiện nhất **không giữ nguyên bảo đảm** của một thủ tục đã chọn trước.

## 22. Khung báo cáo thực hành: từ sáu p-value đến khuyến nghị

Một báo cáo nghiệp vụ nên gồm **bảng phát hiện**, **tuyên bố lỗi kiểm soát**, **giới hạn** và **bước tiếp theo**.

### 22.1. Bảng khuyến nghị trình bày

| Trường | Ví dụ cần điền trong báo cáo thực |
| --- | --- |
| Mục tiêu kinh doanh | Chọn phân khúc cần nghiên cứu hoặc triển khai B |
| Family ID | `completion_14d_by_six_prespecified_segments` |
| KPI | Xác suất user có ít nhất một COMPLETED trong 14 ngày |
| Quần thể | Users được random hóa đủ điều kiện, 14 ngày quan sát đầy đủ |
| Tập H0/H1 | \(H_{0,g}:\Delta_g=0,\ H_{1,g}:\Delta_g\ne0\), sáu g |
| Chiều hiệu ứng | \(\Delta_g=p_{B,g}-p_{A,g}\) |
| `m` | **6** |
| Phương pháp quyết định | Chọn trước **Holm FWER** hoặc **BH FDR** |
| Mức lỗi | Holm \(\alpha=0{,}05\); BH \(q=0{,}05\) |
| Raw/adjusted p | Lưu cả hai cho từng ID; không chỉ lưu cờ |
| Kết quả ví dụ | Holm bác bỏ **H_B,H_D**; BH bác bỏ **H_B,H_D,H_F,H_A** |
| Thiết kế & giả định | P gốc hợp lệ; BH có giả định phụ thuộc phù hợp; không peeking |
| Hiệu ứng & CI | Phải bổ sung từ dữ liệu gốc; bài không cung cấp các giá trị này |
| Chất lượng | Grain user, maturity, missingness, test flags, outliers |
| Guardrails | Tỷ lệ hủy, hỗ trợ, lỗi thanh toán hoặc KPI bảo vệ khác |
| Metadata | `as_of`, code/version, metric version, family version |
| Bước ra quyết định | Xác minh hiệu ứng, tác động kinh doanh, thí nghiệm xác nhận nếu exploratory |

### 22.2. Mẫu kết luận đúng phạm vi của bài

> Sáu giả thuyết về chênh lệch tỷ lệ hoàn tất trong 14 ngày giữa A và B theo sáu phân khúc đã được xác định trước trong cùng một họ. Theo Holm ở mức FWER 5%, H_B và H_D bị bác bỏ; theo BH ở mức FDR 5% và dưới các giả định phụ thuộc phù hợp, H_B, H_D, H_F và H_A bị bác bỏ. Năm trong sáu p-value chưa điều chỉnh nhỏ hơn 0,05 **không** phải năm kết luận đã được kiểm soát lỗi cho cả họ. Vì bộ ví dụ chỉ có p-value mà không có **độ lớn, hướng, cỡ mẫu và khoảng tin cậy** của từng nhóm, **không đủ căn cứ** để khẳng định B tốt hơn hoặc triển khai B ở bất kỳ phân khúc nào chỉ từ bảng này. Bước tiếp theo là đối soát dữ liệu và hiệu ứng, KPI bảo vệ và kế hoạch xác nhận theo mục tiêu ra quyết định.

**Một phát hiện thống kê không phải lệnh triển khai.** Với nhiều phép kiểm định, điều quan trọng không chỉ là đếm số p đạt mà là bảo đảm tương ứng với **loại tuyên bố** mà doanh nghiệp sẽ công bố.

## 23. Bài tập thực hành và tự đối chiếu

### Đề bài

Dùng đúng **sáu p-value** và ID từ mục 5, với \(\alpha=q=0{,}05\). Các ví dụ phụ ở mục 10/15 chỉ để hiểu thuật toán, **không thêm vào họ sáu giả thuyết**.

1. Viết \(H_{0,g}\), \(H_{1,g}\), \(\Delta_g\) cho một phân khúc trong họ.
2. Vì sao sáu phép thử này được đặt vào **một họ**? Nếu đã chạy thêm 24 kiểm định để chọn sáu p đẹp, có thể vẫn ghi \(m=6\) không?
3. Sắp sáu p-value tăng dần và ghi lại đúng chuỗi ID tương ứng.
4. Nếu dùng mỗi phép thử ở mức 5% không điều chỉnh, có bao nhiêu bác bỏ? Những ID nào?
5. Nếu mọi H0 đều đúng và sáu test độc lập, tính \(1-0{,}95^6\) và diễn giải đúng.
6. Tính ngưỡng **Holm** của từng hạng trong họ sáu test. Tại hạng nào phải dừng?
7. Liệt kê các giả thuyết bị bác bỏ theo Holm và so với Bonferroni đơn giản.
8. Tính \(\tilde p^{\mathrm{Holm}}\) cho **H_D**, **H_F**, **H_A**; giải thích vì sao phải lấy max lũy tích.
9. Tính sáu ngưỡng \((i/6)q\) của BH. Hạng lớn nhất đạt là bao nhiêu?
10. Liệt kê bác bỏ theo BH; vì sao **H_E = 0,049** không được bác bỏ tại q=0,05?
11. Tính BH adjusted p của **H_A**, **H_D**, **H_E**. Vì sao phải lấy min lũy tích từ phải?
12. So sánh tổng bác bỏ của Bonferroni, Holm và BH. Có được kết luận “BH chính xác hơn Holm” không?
13. FWER và FDR khác nhau thế nào? Tại sao FDR 5% **không bảo đảm FDP của một lần báo cáo ≤5%**?
14. Nếu p-value của sáu test có phụ thuộc phức tạp không rõ, phương pháp nào trong Holm/BH có bảo đảm FWER dưới phụ thuộc bất kỳ? BH cần điều kiện gì?
15. Nếu M_C không có đủ dữ liệu và p là NA, có được drop M_C rồi tự đổi \(m=5\) không?
16. Một người tính p.adjust trên sáu p đã được làm tròn ba chữ số. Rủi ro gì khi một số p thật nằm sát ngưỡng?
17. Nếu nhóm kiểm tra kết quả mỗi ngày và dừng khi thấy p nhỏ, chỉ áp Holm ngày dừng có tự khắc phục lỗi do peeking không?
18. Tại sao cần cả **ước lượng chênh lệch có dấu** và **KPI bảo vệ** bên cạnh adjusted p?
19. Hãy viết 4–6 câu báo cáo kết quả so Holm/BH mà không tuyên bố B tốt hơn khi chưa biết hướng và độ lớn.
20. Nếu dự án muốn **một sai lầm xác nhận cũng gây thiệt hại lớn**, nên ưu tiên mục tiêu FWER hay FDR, và cần chốt điều gì trước khi xem p?

### Tự đối chiếu

1. \(\Delta_g=p_{B,g}-p_{A,g}\); \(H_{0,g}:\Delta_g=0\); \(H_{1,g}:\Delta_g\ne0\).
2. Vì sáu tuyên bố xác nhận theo phân khúc được định trước cho cùng KPI. Nếu 30 test đã tạo cơ hội chọn kết quả thì **không** được chỉ điều chỉnh sáu p được chọn mà bỏ 24 test còn lại khỏi quy trình.
3. **H_B: 0,001; H_D: 0,009; H_F: 0,018; H_A: 0,030; H_E: 0,049; H_C: 0,210.**
4. **5**: H_A, H_B, H_D, H_E, H_F; không bác bỏ H_C.
5. \(1-0{,}95^6\approx\boxed{26{,}49\%}\). Đây là xác suất ít nhất một false rejection **trong mô hình độc lập khi tất cả null đúng**, không là xác suất H0 đúng sau khi xem kết quả.
6. Ngưỡng Holm lần lượt **0,008333; 0,010000; 0,012500; 0,016667; 0,025000; 0,050000**. **Dừng ở hạng 3 (H_F)** vì 0,018 > 0,0125.
7. Holm: **H_B, H_D** (2); Bonferroni: **H_B** (1).
8. Holm adjusted p: **H_D=0,045**, **H_F=0,072**, **H_A=0,090**. Max lũy tích bảo đảm tính đơn điệu sau sắp xếp và đồng nhất với step-down.
9. Ngưỡng BH: **0,008333; 0,016667; 0,025000; 0,033333; 0,041667; 0,050000**. Hạng lớn nhất đạt **k=4**.
10. BH bác bỏ **H_B, H_D, H_F, H_A**. H_E có \(p=0{,}049>0{,}041667\) tại hạng 5, và không có hạng lớn hơn đạt để đưa H_E vào tiền tố bác bỏ.
11. BH adjusted: **H_A=0,045**, **H_D=0,027**, **H_E=0,0588**. Min lũy tích từ phải khớp quy tắc largest-k và giữ giá trị đã điều chỉnh đơn điệu.
12. Bonferroni **1**, Holm **2**, BH **4**. Không thể so “chính xác hơn” khi mục tiêu khác: FWER so với FDR.
13. FWER là \(P(V\ge1)\); FDR là \(E[V/\max(R,1)]\). Kỳ vọng qua lặp mẫu không ràng buộc FDP của từng lần phân tích.
14. **Holm** kiểm soát FWER mạnh dưới phụ thuộc bất kỳ nếu các p gốc hợp lệ; BH chuẩn cần độc lập hoặc một số phụ thuộc dương phù hợp như PRDS để có bảo đảm FDR.
15. **Không** giảm m âm thầm; cần kiểm tra nguyên nhân p thiếu, ghi ngoại lệ và xử lý theo kế hoạch họ đã chốt.
16. Làm tròn có thể thay thứ tự, ngưỡng biên hoặc adjusted p; tính trên p đầy đủ và chỉ làm tròn khi hiển thị.
17. **Không.** Cần điều chỉnh theo thiết kế nhìn lặp/dừng tùy dữ liệu (sequential/always-valid, v.v.).
18. P nhỏ không nói tác động tăng/giảm hay đủ lớn; guardrails đo rủi ro khác khi triển khai.
19. Có thể dựa đoạn báo cáo ở mục 22, nêu **hai phương pháp, hai mục tiêu lỗi, ID bác bỏ, điều kiện BH và giới hạn thiếu effect size**.
20. Thường ưu tiên **FWER/Holm** nếu phù hợp chi phí một false rejection; cần xác định **họ, alpha, kiểm định, horizon, hướng, nguồn và kế hoạch quyết định** trước khi xem p.

## 24. Checklist trước khi công bố hiệu chỉnh nhiều giả thuyết

~~~text
THIẾT KẾ VÀ HỌ GIẢ THUYẾT
[ ] Câu hỏi kinh doanh và vai trò exploratory/confirmatory đã xác định.
[ ] Mỗi H0/H1 gắn đúng estimand, KPI, grain và nhóm được phân tích.
[ ] Family ID, danh sách toàn bộ giả thuyết và m được lưu từ trước.
[ ] Không chọn nhóm/KPI theo p rồi loại test không thuận lợi khỏi họ.
[ ] Phép thử một/hai phía và ngưỡng được định trước.
[ ] Có quy tắc dừng/peeking và xử lý phân tích lặp qua thời gian.

P-VALUE ĐẦU VÀO
[ ] P-value cho mỗi H0 hợp lệ theo thiết kế/thống kê tương ứng.
[ ] Không đếm event như user hoặc dùng SE độc lập khi dữ liệu theo cụm.
[ ] Cửa sổ 14 ngày và cutoff đồng nhất; không có dữ liệu trễ sai kỳ.
[ ] Xử lý missing, duplicate, test account và mã nhóm chưa map.
[ ] Không có p NA/NaN/ngoài [0,1] bị bỏ âm thầm.
[ ] Giữ raw p đầy đủ, không tính trên bản làm tròn để hiển thị.

PHƯƠNG PHÁP VÀ TÍNH TOÁN
[ ] Nếu chọn Holm: mục tiêu FWER, alpha; áp step-down và dừng đúng.
[ ] Nếu chọn BH: mục tiêu FDR, q; áp largest-k step-up.
[ ] Điều kiện phụ thuộc phù hợp với bảo đảm của phương pháp đã nêu.
[ ] Holm adjusted p dùng max lũy tích từ trái sang phải.
[ ] BH adjusted p dùng min lũy tích từ phải sang trái.
[ ] P-value adjusted và quyết định được gán lại đúng ID gốc.
[ ] Tự đối soát Python/R hoặc cách tính tay ở một bộ dữ liệu mẫu.
[ ] Các trường hợp p trùng, 0, 1 và số hạng lớn được kiểm soát.

BÁO CÁO VÀ QUYẾT ĐỊNH
[ ] Báo raw p, adjusted p, phương pháp, ngưỡng và family size.
[ ] Nêu FWER khác FDR; không diễn giải FDR thành xác suất mỗi phát hiện sai.
[ ] Báo effect size có dấu, CI phù hợp, n_A/n_B và tỷ lệ nền.
[ ] Nêu giới hạn CI cá biệt so với bảo đảm đồng thời nếu có.
[ ] Kiểm tra KPI bảo vệ, ngưỡng kinh doanh và hướng tác động.
[ ] Giải thích vì sao chọn Holm hoặc BH trước khi thấy kết quả.
[ ] Không ngoại suy phân khúc/kỳ khác hoặc kết luận nhân quả sai thiết kế.
[ ] Lưu data_as_of, code, metric version và phương pháp điều chỉnh.
[ ] Có kế hoạch xác nhận độc lập nếu kết quả chỉ phục vụ khám phá.
~~~

**Ghi nhớ:** **Holm kiểm soát FWER**, còn **Benjamini–Hochberg kiểm soát FDR dưới các điều kiện thích hợp**. Trước khi điều chỉnh phải **định nghĩa đầy đủ họ giả thuyết**, tính p gốc hợp lệ và chọn đúng mục tiêu lỗi. Trong bộ ví dụ sáu phép thử, năm p chưa điều chỉnh nhỏ hơn 0,05 nhưng **Holm chỉ bác bỏ H_B, H_D**, còn **BH bác bỏ H_B, H_D, H_F, H_A** ở ngưỡng 0,05. Những kết luận ấy vẫn cần **hiệu ứng có dấu, khoảng bất định, dữ liệu đúng grain và ngưỡng kinh doanh** trước khi trở thành quyết định sản phẩm.
