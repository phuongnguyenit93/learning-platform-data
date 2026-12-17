# Đề xuất thử nghiệm cải thiện theo tác động kỳ vọng và bằng chứng

> **Chương:** Funnel và chuyển đổi  
> **Học phần:** DATA_ANALYTICS — chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ.  
> **Mục tiêu:** biến điểm rơi rụng trên funnel thành giả thuyết cải thiện có thể kiểm chứng; ước lượng tác động cuối phễu từ thay đổi ở từng bước; phân biệt số liệu quan sát, giả định và bằng chứng nhân quả; ưu tiên ý tưởng theo tác động có điều chỉnh bất định, chi phí và rủi ro; lập kế hoạch A/B test với mẫu số đúng, đơn vị ngẫu nhiên hóa, MDE, power, guardrails và quy tắc quyết định.

## 1. Từ “bước nào rơi nhiều nhất?” đến “nên thử điều gì trước?”

Đội sản phẩm của một ứng dụng bán hàng thấy nhiều người **bắt đầu thanh toán nhưng không có đơn trả tiền**. Một cách ra quyết định vội vã là:

> “Bước địa chỉ làm mất nhiều khách nhất; hãy sửa bước này và chờ doanh thu tăng.”

Lý luận ấy bỏ qua bốn câu hỏi:

1. **Bước rơi nhiều có thật sự do trải nghiệm kém không?** Có thể có người chỉ xem giá vận chuyển, lỗi ghi sự kiện hoặc không đủ điều kiện mua.
2. **Can thiệp có thể cải thiện bước ấy bao nhiêu?** Không phải toàn bộ người rời đi đều có thể được thuyết phục.
3. **Người đi thêm một bước có thật sự tới đơn thanh toán không?** Nếu bước sau vẫn rơi nhiều, cải thiện ở đầu funnel chưa chuyển toàn bộ thành đơn.
4. **Bằng chứng nào ủng hộ tác động và chi phí/rủi ro bao nhiêu?** Một giả thuyết lớn nhưng ít khả năng thành công có thể kém ưu tiên hơn một thay đổi nhỏ, chắc và dễ thử.

Mục tiêu của phân tích funnel không chỉ là **phát hiện chỗ rơi**, mà là lập **danh sách thử nghiệm đo được, có thứ tự ưu tiên và đủ căn cứ để quyết định**.

Chuỗi công việc của bài:

```mermaid
flowchart LR
    A["Khóa định nghĩa funnel & kiểm dữ liệu"] --> B["Tính tỷ lệ và rơi rụng"]
    B --> C["Nêu nguyên nhân giả thuyết"]
    C --> D["Thu thập chứng cứ độc lập"]
    D --> E["Mô hình tác động cuối phễu"]
    E --> F["Ưu tiên theo hiệu quả, rủi ro, chi phí"]
    F --> G["Thiết kế thử nghiệm có đối chứng"]
    G --> H["Quy tắc đọc kết quả và triển khai"]
```

**Phân biệt ba loại phát biểu:** “8.000 tài khoản rơi sau bước A” là **mô tả số liệu**; “rơi vì form địa chỉ khó dùng” là **giả thuyết cơ chế**; “sửa form sẽ làm tăng đơn thanh toán” là **giả thuyết tác động nhân quả cần kiểm định**. Không biến loại thứ nhất thành loại thứ ba chỉ bằng một biểu đồ.

## 2. Hợp đồng funnel phải chốt trước khi ước lượng tác động

Giả sử các bước trong quy trình checkout:

| Bước | Sự kiện đáng tin | Ý nghĩa nghiệp vụ |
|:--|:--|:--|
| **A** | `checkout_started` | Tài khoản bắt đầu một lượt checkout đủ điều kiện. |
| **B** | `shipping_validated` | Địa chỉ/phương thức giao hàng đã vượt kiểm tra hợp lệ. |
| **C** | `payment_submitted` | Người dùng gửi yêu cầu thanh toán hợp lệ. |
| **D** | `order_paid` | Backend ghi nhận đơn hàng đã thanh toán thành công. |

**Quy tắc đo của ví dụ:**

- **Đơn vị:** một **tài khoản xác thực** với **lượt checkout đủ điều kiện đầu tiên** trong kỳ; một tài khoản chỉ có một quan sát funnel.
- **Điểm vào:** phễu **đóng**, bắt buộc bắt đầu bằng A.
- **Trình tự:** A → B → C → D theo `event_at`; bước tiếp theo được công nhận khi bước trước đã đạt; các event không liên quan có thể xen giữa.
- **Cửa sổ:** từ A đến trước `A+7×24 giờ`, giữ cố định từ A. Trạng thái hoàn tất theo dõi đã được đối soát.
- **Thời gian:** một snapshot giả định đã đầy đủ sự kiện của tất cả lượt checkout trong cohort; không trộn người còn chờ D7 vào mẫu số.
- **Định danh:** `user_id` từ backend đáng tin; không nối hai người dùng chung cookie thành một tài khoản.
- **Điều kiện D:** `order_paid` do nguồn giao dịch xác nhận; không tính `order_created`, `payment_clicked`, retry trùng hoặc thanh toán thất bại.

Trong dữ liệu thực, nếu một người checkout nhiều lần, có thể chuyển sang **attempt-level funnel** với `checkout_attempt_id`, nhưng khi đó **mẫu số và ý nghĩa của tỷ lệ thay đổi**. Không đưa số attempt vào tử số rồi dùng số tài khoản làm mẫu số.

### 2.1. Cần kiểm định dữ liệu ở đâu?

Trước khi đề xuất bất kỳ thay đổi UX nào:

1. Kiểm tra `event_id` có trùng do retry không, `user_id`/`attempt_id` có khớp backend không.
2. Xác nhận chuỗi A/B/C/D thực sự là đường đi bắt buộc; nếu có **guest checkout**, lưu giỏ hàng hoặc deep link đi tắt, phải thiết kế **nhánh** hoặc phân đoạn trước.
3. Kiểm tra `event_at` và `ingested_at`, lag sau cửa sổ và watermark cho kết quả D.
4. So sánh số `order_paid` từ hệ thống giao dịch với log tracking theo `order_id`, phát hiện trả tiền nhưng mất event C.
5. Kiểm tra sample ratio mismatch/assignment/exposure nếu dữ liệu được dùng để đo một thí nghiệm đã chạy.
6. Đối soát tracking theo platform, phiên bản app, vùng, phương thức trả tiền, người mới/cũ; missing không phải lúc nào cũng ngẫu nhiên.

Một funnel không đáng tin có thể khiến đội làm **thử nghiệm sửa UX** cho một **lỗi instrumentation**. Trong bài, số liệu bên dưới được giả định đã vượt các bước kiểm tra đó.

## 3. Ví dụ xuyên suốt: 20.000 hành trình checkout đã đủ thời hạn

**Toàn bộ số liệu là giả định để học, không phải số đo của doanh nghiệp thật.** Giả sử trong một tuần tuyển mẫu đã hoàn tất cửa sổ theo dõi, hệ thống ghi nhận **20.000 tài khoản** bắt đầu checkout. Đếm số tài khoản **đã đạt từng bước theo đúng thứ tự**:

| Bước | Số tài khoản đến bước | Tỷ lệ trên bước trước | Rơi rụng từ bước trước | Tỷ lệ trên A |
|:--|--:|--:|--:|--:|
| **A — Bắt đầu checkout** | **20.000** | — | — | **100,00%** |
| **B — Địa chỉ hợp lệ** | **12.000** | **12.000/20.000 = 60,00%** | **8.000** | **60,00%** |
| **C — Gửi thanh toán** | **9.600** | **9.600/12.000 = 80,00%** | **2.400** | **48,00%** |
| **D — Thanh toán thành công** | **7.200** | **7.200/9.600 = 75,00%** | **2.400** | **36,00%** |

Đặt:

\[
p_{AB}=0,60,\qquad p_{BC}=0,80,\qquad p_{CD}=0,75.
\]

Vì đây là **cùng một phễu đóng tuần tự với một cohort cố định**:

\[
p_{AD}=p_{AB}p_{BC}p_{CD}
=0,60\times0,80\times0,75=0,36.
\]

Số đơn thanh toán dự kiến theo tỷ lệ quan sát:

\[
N_D=N_Ap_{AD}=20.000\times0,36=7.200.
\]

**Ý nghĩa:** có **36 tài khoản thanh toán trên 100 tài khoản bắt đầu checkout** trong mẫu này. Đây là **tỷ lệ quan sát**, chưa phải tác động của một can thiệp.

### 3.1. Bước rơi rụng nhiều nhất có phải cơ hội tốt nhất?

Độ rơi rụng từng bước:

```text
A→B: 20.000 − 12.000 = 8.000 tài khoản.
B→C: 12.000 − 9.600 = 2.400 tài khoản.
C→D: 9.600 − 7.200 = 2.400 tài khoản.
```

Không nên kết luận “cứ sửa A→B là chắc chắn có thêm 8.000 đơn”, vì:

- Nhiều người rời A **không có ý định mua** hoặc không đủ điều kiện giao hàng.
- Tỷ lệ A→B tăng **không bảo đảm** B→C và C→D giữ nguyên.
- Người được “cứu” có thể có **xác suất mua thấp hơn** người vốn vượt B.
- Cải thiện conversion có thể kèm **biên lợi nhuận thấp, hoàn hàng, khiếu nại hoặc lỗi gian lận**.

Số 8.000 là **quy mô nhóm chưa đạt bước**, không phải **số đơn tăng thêm** và cũng không tự là **giới hạn khả thi của can thiệp cụ thể**.

### 3.2. Điểm đòn bẩy của 1 điểm phần trăm

Trong mô hình funnel đơn giản, giả sử chỉ tăng **một** chuyển bước, các bước khác giữ nguyên:

| Chuyển bước tăng tuyệt đối **+1 pp** | Công thức đơn tăng thêm | Đơn tăng thêm trên 20.000 checkout |
|:--|:--|--:|
| **A→B: 60%→61%** | `20.000×0,01×0,80×0,75` | **120** |
| **B→C: 80%→81%** | `20.000×0,60×0,01×0,75` | **90** |
| **C→D: 75%→76%** | `20.000×0,60×0,80×0,01` | **96** |

Điều quan trọng là **đơn tăng thêm cuối phễu**, không chỉ số người đi thêm tới bước kế tiếp. Nếu một ý tưởng cải thiện B→C thêm 3 pp, **3 pp ở B→C không đồng nghĩa 3 pp ở A→D**.

## 4. Công thức tác động kỳ vọng từ một can thiệp ở bước giữa

Gọi `p_1,p_2,p_3` là các tỷ lệ A→B, B→C, C→D. Khi chỉ thay đổi bước `j` thêm một lượng tuyệt đối `\delta_j`:

\[
\Delta N_D^{(j)}
\approx N_A\delta_j\prod_{k\ne j}p_k.
\]

Trong chuỗi ba chuyển bước này, công thức trên là **chính xác trong mô hình nhân đơn giản nếu các tỷ lệ bước khác thật sự không đổi**; từ “xấp xỉ” nhắc rằng hành vi thực tế và tác động giữa bước có thể khác giả định.

Ví dụ khi tăng B→C từ `80\%` lên `83\%`:

\[
\Delta N_D^{(BC)}
=20.000\times0,60\times0,03\times0,75
=270.
\]

Tỷ lệ toàn funnel khi đó:

\[
0,60\times0,83\times0,75=0,3735=37,35\%.
\]

Mức tăng toàn funnel là:

\[
37,35\%-36,00\%=+1,35\text{ điểm phần trăm},
\]

không phải +3 pp.

### 4.1. Không áp công thức cơ học khi hành vi phụ thuộc

Phép nhân đơn giản dựa trên giả định:

1. **Quy mô đầu vào `N_A` giữ nguyên**, không tăng/giảm vì can thiệp.
2. Can thiệp chỉ thay đổi **một** tỷ lệ bước được mô hình hóa.
3. Những người mới qua bước đó có tỷ lệ đi tiếp **tương tự** người cũ, hoặc sự khác biệt đã được mô hình hóa.
4. Không làm đổi cấu trúc nhánh, identity, tracking, thời hạn, fraud/refund hoặc định nghĩa D.
5. Biến động do tuần, kênh, thiết bị, mùa vụ đã được xem xét khi ngoại suy.

Trong thực tế, một form thanh toán đơn giản hơn có thể làm tăng B→C nhưng **làm giảm C→D** do lỗi xác thực, hoặc tăng đơn giá thấp không có biên. Vì vậy những con số “+270” nên được gọi là **kịch bản giả định**, **không phải dự báo chắc chắn**.

### 4.2. Phân biệt điểm phần trăm và phần trăm tương đối

```text
B→C: 80% → 83%
Mức tăng tuyệt đối: +3 điểm phần trăm.
Mức tăng tương đối: 3/80 = +3,75% so với baseline.

A→D: 36,00% → 37,35%
Mức tăng tuyệt đối: +1,35 điểm phần trăm.
Mức tăng tương đối: 1,35/36 = +3,75%.
```

Hai tỷ lệ tăng tương đối cùng 3,75% ở đây là hệ quả phép nhân **khi chỉ B→C thay đổi**. Đừng dùng dấu “+3%” mà không nói đó là **3 pp** hay **3% tương đối**.

## 5. Ba giả thuyết can thiệp — cùng funnel, khác cơ chế

Nhóm sản phẩm tạo ba đề xuất độc lập để ưu tiên **chạy thử trước**, không phải ba kết quả đã được kiểm nghiệm:

| ID | Vấn đề giả định | Thay đổi cần thử | Giả thuyết tác động trên một bước | Rủi ro/guardrail đáng chú ý |
|:--|:--|:--|:--|:--|
| **H1 — Địa chỉ** | Nhập địa chỉ, tính vận chuyển rườm rà | Gợi ý địa chỉ, thông báo lỗi rõ | **A→B: 60%→64% (+4 pp)** | Địa chỉ xác minh sai, hoàn hàng, phí vận chuyển tăng. |
| **H2 — Thanh toán** | Form nhập phương thức thanh toán quá nhiều thao tác | Rút gọn màn hình và lưu lựa chọn hợp lệ | **B→C: 80%→83% (+3 pp)** | Lỗi submit, bỏ consent, tăng khiếu nại/hủy. |
| **H3 — Cổng thanh toán** | Retry hoặc timeout khi nhận kết quả ngân hàng | Cơ chế retry an toàn và trạng thái rõ | **C→D: 75%→78% (+3 pp)** | Double charge, gian lận, race condition, payment latency. |

**Mọi mức tăng trong bảng đều là kịch bản planning do đội đề xuất**, không phải dữ liệu thí nghiệm, không phải cam kết engineering. Khi bằng chứng mới xuất hiện, phải cập nhật giả định và lưu phiên bản.

### 5.1. Chuyển từng giả thuyết thành đơn tăng thêm

| Ý tưởng | Tỷ lệ A→D giả định | Đơn D trong 20.000 hành trình | Tăng so với 7.200 đơn |
|:--|--:|--:|--:|
| **Không can thiệp** | **36,00%** | **7.200** | — |
| **H1: tăng A→B lên 64%** | `0,64×0,80×0,75=38,40\%` | **7.680** | **+480** |
| **H2: tăng B→C lên 83%** | `0,60×0,83×0,75=37,35\%` | **7.470** | **+270** |
| **H3: tăng C→D lên 78%** | `0,60×0,80×0,78=37,44\%` | **7.488** | **+288** |

**Không cộng đơn giản +480+270+288=+1.038 thành kết quả của “bật cả ba”.** Nếu các can thiệp cùng được triển khai, những tỷ lệ chuyển bước có thể thay đổi lẫn nhau; cơ cấu người đến các bước sau cũng thay đổi. Với giả định không có tương tác, mô hình nhân **0,64×0,83×0,78** có thể tạo một kịch bản riêng, nhưng vẫn cần kiểm nghiệm trước khi dùng làm quyết định.

### 5.2. Thay đổi một bước không nhất thiết cải thiện mục tiêu cuối

Ví dụ **khác với kịch bản H2 chính**: màn hình mới làm B→C tăng từ 80% lên 83%, nhưng C→D giảm từ 75% xuống 72%.

\[
p_{AD,\mathrm{new}}
=0,60\times0,83\times0,72
=35,856\%,
\]

thấp hơn baseline `36,00\%`:

\[
\Delta p_{AD}=-0,144\text{ pp}.
\]

Trên 20.000 checkout, mô hình cho **7.171,2** đơn kỳ vọng thay vì 7.200, tức **giảm khoảng 28,8 đơn** theo kỳ vọng (không phải số đơn thực có phần thập phân).

**Thông điệp:** đẩy mạnh một tỷ lệ trung gian có thể **hại tỷ lệ cuối**. Đề xuất thử nghiệm phải có **outcome cuối phễu** hoặc guardrail liên quan, không chỉ đo xem nút submit được click nhiều hơn.

## 6. Bằng chứng nào xứng đáng đứng sau một giả thuyết?

Một danh sách “ý tưởng cải thiện” sẽ vô ích nếu mọi ý tưởng đều được gắn “tiềm năng cao” mà không có nguồn.

### 6.1. Một thang bằng chứng thực hành

| Cấp bằng chứng | Ví dụ | Có thể kết luận | Không thể kết luận |
|:--|:--|:--|:--|
| **E0 — Ý kiến/chẩn đoán ban đầu** | Stakeholder tin form khó | Có giả thuyết để khám phá | Đã có tác động định lượng. |
| **E1 — Log/quan sát mô tả** | Người có lỗi địa chỉ ít qua B hơn | Tồn tại tương quan hoặc điểm nghẽn | Sửa lỗi sẽ gây tăng B bao nhiêu. |
| **E2 — Cơ chế được kiểm tra** | Session replay được phép, phỏng vấn, QA reproduction | Có dấu hiệu cơ chế cụ thể và phạm vi ảnh hưởng | Tổng uplift trên toàn bộ người dùng. |
| **E3 — Kiểm nghiệm gần tương tự** | Thay đổi tương tự ở một thị trường/giai đoạn khác | Có cơ sở đặt prior/MDE, cần xét tính vận chuyển | Kết quả chắc sẽ lặp lại ở mẫu hiện tại. |
| **E4 — Thử nghiệm có đối chứng hợp lệ** | Random assignment, SRM/QA đạt, CI theo outcome | Ước lượng tác động nhân quả trong quần thể/thời gian thử nghiệm | Tác động vĩnh viễn ở mọi thị trường, mọi thời điểm. |

**Càng nhiều bằng chứng không đồng nghĩa chất lượng cao hơn** nếu tất cả đều cùng sai lệch. Một báo cáo lặp lại từ cùng log lỗi không trở thành độc lập vì có mười biểu đồ.

### 6.2. “Sổ chứng cứ” giả định cho ba ý tưởng

Các con số ở bảng này **chỉ minh họa cách tổ chức nghiên cứu nguyên nhân**, không phải kết quả một khảo sát thật:

| Ý tưởng | Chứng cứ quan sát/điều tra giả định | Điểm chưa biết | Mức tin cậy dùng khi lên kế hoạch |
|:--|:--|:--|:--|
| **H1** | Phản hồi hỗ trợ và kiểm thử cho thấy nhiều địa chỉ nhập sai; log có lỗi validation lặp | Bao nhiêu người được cứu thực sự mua? | **Trung bình/thấp** — chưa có effect size nhân quả. |
| **H2** | Phản hồi người dùng về form thanh toán dài, prototype giảm thao tác ở nghiên cứu usability | Giảm thao tác có làm tăng `order_paid` không? | **Tương đối cao hơn**, nhưng vẫn là giả thuyết. |
| **H3** | Log ghi nhận payment timeout và đối soát thấy cần phân biệt lỗi thật với trạng thái trả chậm | Retry có thu hồi giao dịch hay gây double-charge? | **Thấp**, rủi ro kỹ thuật/pháp lý cao. |

Trước khi thí nghiệm, nên viết **mỗi giả thuyết thành một câu có thể bác bỏ**:

> “Nếu rút gọn bước thanh toán cho tài khoản đã hoàn tất nhập địa chỉ, tỷ lệ `order_paid` trong bảy ngày tính từ khi được phân bổ tại bước B sẽ tăng, và không làm tăng lỗi thanh toán hoặc tỷ lệ hoàn tiền vượt ngưỡng đã chốt.”

Nói “trang mới sẽ làm khách hài lòng hơn” là quá rộng nếu không có **biến kết quả, mẫu số, thời hạn và điều kiện kiểm định**.

### 6.3. Các xác suất thành công chỉ là giả định ưu tiên

Một nhóm có thể dùng **xác suất chủ quan** rằng giả thuyết sẽ đạt **mức tăng giả định**:

- `q_1=0,45` cho H1;
- `q_2=0,70` cho H2;
- `q_3=0,25` cho H3.

**Đây không phải p-value, không phải power, không phải xác suất Bayes đã được ước lượng từ dữ liệu**. Chúng là **trọng số giả định trong bài toán ưu tiên**; muốn dùng ở doanh nghiệp thật phải giải thích nguồn hiệu chuẩn, thang chấm, người đánh giá và phân tích độ nhạy.

Ta có thể lập **kịch bản hai trạng thái đơn giản**: can thiệp đạt đúng mức tăng đã nêu với xác suất `q`, hoặc không tạo thêm đơn nếu thất bại. Với giả định cực kỳ đơn giản đó:

\[
E[\Delta D_j]_{\mathrm{planning}}
=q_j\times\Delta D_j^{\mathrm{scenario}}.
\]

| Ý tưởng | Đơn tăng nếu đạt giả định | Xác suất planning `q` | Đơn tăng **có điều chỉnh xác suất** |
|:--|--:|--:|--:|
| **H1** | +480 | **45%** | **216** |
| **H2** | +270 | **70%** | **189** |
| **H3** | +288 | **25%** | **72** |

Con số `216,189,72` là **expected-value heuristic theo giả định**, không phải kết quả dự báo thống kê được xác nhận. Một mô hình đầy đủ hơn phải có **phân phối hiệu ứng**, xác suất tác động âm, tác động không đạt MDE, thay đổi volume và các chi phí/rủi ro; không chỉ “thành công hoặc 0”.

## 7. Đưa chi phí, biên đóng góp và rủi ro vào xếp ưu tiên

Giả định đơn vị năng lực thực thi là **ngày công kỹ thuật** (engineer-day), tính cả phát triển, kiểm thử và rollout sơ bộ:

| Ý tưởng | Chi phí thực hiện giả định | Tăng đơn kỳ vọng theo heuristic | **Đơn tăng kỳ vọng / ngày công** |
|:--|--:|--:|--:|
| **H1** | **12 ngày công** | **216** | **18,00** |
| **H2** | **4 ngày công** | **189** | **47,25** |
| **H3** | **7 ngày công** | **72** | **10,29** |

Nếu team có ít năng lực trong kỳ và chưa phát hiện rủi ro lớn khác, **H2 là ứng viên thử nghiệm đầu tiên hợp lý** theo chỉ tiêu `expected incremental orders / engineer-day` và bằng chứng cơ chế tốt hơn. **H1** có tác động kỳ vọng tổng **216** lớn hơn **189** của H2, nên vẫn đáng nghiên cứu khi đội có nguồn lực hoặc khi mục tiêu là tổng lượng đơn tăng tối đa.

**Không có thứ hạng “đúng tuyệt đối” khi mục tiêu thay đổi:**

- Nếu tối đa hóa **đơn kỳ vọng trên mỗi ngày công**, H2 đứng đầu.
- Nếu tối đa hóa **tổng đơn kỳ vọng** không xét chi phí, H1 có thể đứng trên H2.
- Nếu H3 có nguy cơ double-charge dù rất nhỏ, H3 có thể bị **chặn bởi guardrail** dù phép tính tiền thuần hấp dẫn.
- Nếu H1 giúp cả tỷ lệ giao hàng thành công hoặc giảm chi phí hỗ trợ, lợi ích có thể vượt số đơn tăng trong bảng.
- Nếu giả định xác suất `q` thay đổi, thứ tự có thể đảo.

### 7.1. Quy đổi tiền: dùng **biên đóng góp**, không dùng doanh thu thô

Giả định **biên đóng góp tăng thêm** là **80.000 VND trên mỗi đơn thanh toán thực sự hợp lệ**, sau các chi phí biến đổi đã xét trong ví dụ.

```text
Nếu giả thuyết đạt mức tăng của kịch bản:
  H1: 480 × 80.000 = 38.400.000 VND/kỳ đầu vào tương đương.
  H2: 270 × 80.000 = 21.600.000 VND/kỳ.
  H3: 288 × 80.000 = 23.040.000 VND/kỳ.

Điều chỉnh xác suất heuristic:
  H1: 216 × 80.000 = 17.280.000 VND/kỳ.
  H2: 189 × 80.000 = 15.120.000 VND/kỳ.
  H3: 72  × 80.000 =  5.760.000 VND/kỳ.
```

Đây **không phải lợi nhuận ròng và không phải NPV**:

- Ngày công kỹ thuật còn phải quy đổi thành chi phí thực, kể cả vận hành/QA.
- Cần xét **thời gian hiệu lực**, quy mô traffic thực, biến động mùa vụ, tăng trưởng, hoàn tiền, rủi ro và chi phí cơ hội.
- Nếu đơn tăng có giỏ hàng/biên thấp hơn, **80.000 VND/đơn** có thể không áp dụng.
- Không được kéo số đơn tăng của một tuần mẫu lên cả năm mà không có kịch bản volume và tính ổn định hành vi.

### 7.2. Độ nhạy thứ hạng

Thứ hạng H2 không chắc chắn nếu các giả định thay đổi. Ví dụ:

```text
H2 có +270 đơn nếu thành công, chi phí 4 ngày công.
H1 có +480 đơn nếu thành công, chi phí 12 ngày công.

H2 tốt hơn H1 theo đơn kỳ vọng / ngày công khi:
  (270 × q2)/4 > (480 × q1)/12
  67,5 q2 > 40 q1.
  q2 > (40/67,5) × q1 ≈ 0,5926 q1.

Nếu q1=0,45, ngưỡng là q2>0,2667.
Với q2=0,70 giả định, H2 đứng trên H1 theo tiêu chí này.
```

Đây là **phân tích độ nhạy của tiêu chí ưu tiên**, không phải kiểm định thống kê. Các “xác suất” vẫn cần nguồn và có thể phản ánh thiên lệch nhận định của người đánh giá.

## 8. Chọn H2 làm ứng viên kiểm định: viết hồ sơ thử nghiệm

Giả sử đội quyết định kiểm định **H2 — rút gọn bước thanh toán** trước.

| Trường đề xuất | Thiết kế |
|:--|:--|
| **Đối tượng** | Tài khoản đủ điều kiện vừa đạt B (địa chỉ hợp lệ), trong luồng checkout được phép sử dụng giao diện mới. |
| **Randomization unit** | **Tài khoản**, phân ngẫu nhiên đúng tại **thời điểm lần đầu đủ điều kiện ở B**; duy trì arm ổn định. |
| **Control** | Giao diện bước thanh toán hiện hành. |
| **Treatment** | Form gọn hơn với trường và trạng thái được thiết kế/kiểm thử trước; không giảm xác minh bắt buộc. |
| **Tỷ lệ phân bổ** | 50/50 ở cấp tài khoản, có thể phân tầng theo nền tảng trước phân bổ. |
| **Primary KPI** | `order_paid` trong **7×24 giờ kể từ thời điểm được gán tại B**, trên **tất cả tài khoản được random tại B** (ITT theo trigger B). |
| **Secondary metrics** | B→C (`payment_submitted`), thời gian thao tác, lỗi form, tốc độ đạt thanh toán. |
| **Guardrails** | Payment failures, duplicate charges, refund/chargeback, phí thanh toán, lỗi API, khiếu nại, accessibility và độ trễ. |
| **Hypothesis** | Tỷ lệ trả tiền trên tài khoản được gán ở B tăng; guardrails không xấu vượt ngưỡng đã chốt. |
| **Khoảng theo dõi** | Đủ 7 ngày cho mỗi tài khoản và thời gian dự phòng sự kiện đến muộn đã xác định. |
| **Phân tích** | Difference in proportions ITT, CI 95% và kiểm định hai phía khi thiết kế cho phép; đánh giá tác động kinh doanh và guardrails. |

### 8.1. Vì sao ngẫu nhiên hóa **tại B** có ích cho can thiệp H2?

Giao diện H2 **chỉ xuất hiện sau khi hoàn tất B**. Khi random hóa ngay lúc B đủ điều kiện, tập B là **điều kiện kích hoạt ngẫu nhiên hóa trước treatment**, không phải nhóm con được lọc dựa vào một sự kiện mà treatment có thể gây ra.

Mọi tài khoản đến B rồi được phân ngẫu nhiên phải được tính trong mẫu số **kể cả không thấy giao diện vì lỗi exposure** (tùy định nghĩa và cơ chế phân bổ đã chốt). **Không chỉ đếm người có log exposure**, vì selection sau assignment có thể phá tính ngẫu nhiên.

Điểm cần phân biệt:

1. **Randomize at B:** ước lượng tác động của H2 trên **những tài khoản đạt B và được random**. Đây là quần thể có điều kiện **trước randomization**, phù hợp để kiểm tra cơ chế H2.
2. **Randomize at A:** ước lượng tác động trên **toàn bộ tài khoản bắt đầu checkout ở A**. Lúc đó lọc riêng người đạt B **sau randomization** để làm primary comparison có thể gây bias nếu treatment ảnh hưởng A→B hoặc hành vi đủ điều kiện.

Nếu quyết định triển khai cho mọi checkout của nền tảng, câu hỏi cuối phễu **trên A** vẫn rất quan trọng. Có thể đo A→D trong một thử nghiệm gán từ A hoặc **ngoại suy tác động tại B với giả định rõ**, nhưng không được tráo hai estimand.

### 8.2. Primary KPI tại B khác uplift giả định trên toàn A

Ở baseline:

\[
p_{BD}^{\mathrm{control}}
=p_{BC}\,p_{CD}
=0,80\times0,75=0,60.
\]

Nếu H2 thật sự đạt B→C = 83% và không làm đổi C→D:

\[
p_{BD}^{\mathrm{treat}}
=0,83\times0,75=0,6225.
\]

Do đó **MDE của primary KPI** trong thiết kế random tại B là:

\[
\delta_{BD}=0,6225-0,60=+2,25\text{ pp}.
\]

Trên mẫu giả định gốc có 12.000 người đạt B, mô hình cho:

```text
Baseline D sau B: 12.000 × 0,60 = 7.200.
Giả định H2:        12.000 × 0,6225 = 7.470.
Chênh:                                       +270 đơn.
```

**Lưu ý:** `+2,25 pp` là uplift **trên người ở B**; `+1,35 pp` là uplift **trên người ở A** trong mô hình. Cùng **+270 đơn** nhưng chia mẫu số **12.000** hoặc **20.000** cho ra hai đại lượng khác nhau.

## 9. Cỡ mẫu và power: phân biệt mục tiêu khả thi với kỳ vọng tác động

Để thử nghiệm đủ khả năng phát hiện chênh lệch của **primary KPI B→D**, dùng planning giả định:

- `p_0=0,60` ở control;
- `p_1=0,6225` ở treatment;
- `\delta=0,0225`;
- `\alpha=0,05` hai phía;
- power mục tiêu `1-\beta=0,80`;
- random cá thể cân bằng 1:1, account độc lập hợp lý, một tài khoản chỉ được phân một lần.

Với `\bar p=(p_0+p_1)/2=0,61125`, một công thức xấp xỉ normal cho cỡ mẫu **mỗi arm**:

\[
n_{\mathrm{arm}}\approx
\frac{
\left[
z_{1-\alpha/2}\sqrt{2\bar p(1-\bar p)}
+z_{1-\beta}\sqrt{p_0(1-p_0)+p_1(1-p_1)}
\right]^2
}{(p_1-p_0)^2}.
\]

Thay `z_{0,975}\approx1,96` và `z_{0,80}\approx0,842`:

```text
n_arm ≈ 7.367,03 tài khoản đủ điều kiện ở B / arm.
Làm tròn lên: ít nhất 7.368 / arm theo công thức xấp xỉ.
Tổng xấp xỉ: 14.736 tài khoản được random tại B.
```

Nếu gán từ A và primary là **A→D = 36,00%→37,35%** (`+1,35 pp`), **cùng công thức** cho khoảng **20.003 tài khoản/arm**, cao hơn nhiều. Đây là hệ quả **estimand và chênh cần phát hiện khác nhau**, không phải một phương pháp random tốt hơn phương pháp kia trong mọi tình huống.

**Đừng lấy 20.000 tài khoản A trong một cohort quan sát làm “20.000 người mỗi arm”**. Đó là tổng đầu vào giả định, không phải cỡ mẫu phân bổ A/B. Với volume B khoảng 12.000 người một kỳ tương đương, 50/50 cho khoảng 6.000 account/arm/kỳ **nếu volume giữ nguyên**, nên kế hoạch cần tính số kỳ tuyển đủ người **và** chờ kết quả D7 của người vào cuối; không dừng chỉ vì con số `n_arm` vừa chạm mà data chưa chín.

### 9.1. Cỡ mẫu xấp xỉ chưa phải toàn bộ kế hoạch

Trước khi duyệt, phải xét:

- Dữ liệu mỗi tài khoản có thật **độc lập hợp lý** không? Nếu random theo cửa hàng/đơn vị chung, cần SE và power **theo cụm**.
- Có **multiple experiments**, phân tích giữa chừng hoặc multiple comparisons? Cần alpha spending/điều chỉnh theo kế hoạch.
- Kích thước mẫu theo **trigger B** có ổn định và đủ traffic theo nền tảng không?
- Primary outcome có bị **delay, mất log hoặc khác nhau giữa arm** không?
- Guardrail nào cần đủ power để phát hiện **tác hại quan trọng**, không chỉ test KPI chính?
- Treatment có hoạt động ổn định trước thí nghiệm? Có cần **A/A test hoặc canary** để đối soát randomizer và tracking?
- Có khả năng **novelty effect, weekday cycle** và gián đoạn vận hành không?

**Không điều chỉnh MDE sau khi nhìn dữ liệu chỉ để hợp thức hóa kết quả.** MDE nên là chênh **có ý nghĩa quyết định** và hợp lý với prior, năng lực mẫu; nếu KPI quan trọng cần phát hiện chênh nhỏ hơn thì phải tính lại cỡ mẫu/thiết kế.

## 10. Đo đúng hiệu ứng khi chạy A/B: từ assignment tới kết quả cuối

### 10.1. Ba tập người có thể khác nhau

Một thử nghiệm H2 cần lưu:

1. **Eligible at B:** tài khoản vừa đạt B và phù hợp quy tắc tham gia.
2. **Assigned:** tài khoản đã được random vào control/treatment, với `variant_assigned` được ghi tại **thời điểm B**.
3. **Exposed:** tài khoản có log đã nhìn thấy giao diện mới/cũ.

Chúng không nhất thiết bằng nhau. Một phần người được phân treatment có thể không thấy UI vì lỗi mạng, timeout, phiên hết hạn hoặc event tracking không ghi lại.

**Phân tích primary ITT** dựa trên **tập đã được phân hợp lệ**, không âm thầm lọc theo `exposed=true`. Những người không có `order_paid` trong cửa sổ đã quan sát đầy đủ vẫn nằm trong mẫu số. Nếu loại người không exposed sau phân bổ, ta có thể ưu tiên nhóm có trải nghiệm nhanh, thiết bị tốt hoặc quan tâm mua cao hơn và làm **selection bias**.

### 10.2. Sample ratio mismatch phải kiểm tra trên đơn vị được random

Nếu phân bổ 50/50, hãy so **số tài khoản được gán control/treatment**, không dùng số lượt click, impression hoặc paid order làm dữ liệu SRM.

Một kiểm tra nhanh:

\[
\chi^2=\sum_{a\in\{C,T\}}\frac{(O_a-E_a)^2}{E_a},
\]

trong đó `E_C=E_T=N_{\mathrm{assigned}}/2` nếu thiết kế 1:1. SRM bất thường có thể do randomizer, eligibility, mất log assignment hoặc lọc dữ liệu sau phân bổ.

**SRM pass không chứng minh thử nghiệm hợp lệ hoàn toàn.** Còn cần kiểm cross-arm contamination, user ID trùng, exposure, outcome maturity và tracking khác nhau giữa arm.

### 10.3. Một báo cáo thử nghiệm cần phân biệt bốn câu hỏi

| Câu hỏi | Chỉ số | Cảnh báo |
|:--|:--|:--|
| B có làm nhiều tài khoản tới C hơn? | B→C theo assignment tại B | Là chỉ số **trung gian**, có thể tốt lên khi D xấu đi. |
| B có làm nhiều tài khoản thanh toán hơn? | **B→D (primary ITT)** trong 7 ngày | Mẫu số phải là **tất cả tài khoản được random tại B**. |
| B có tăng giá trị thực không? | Contribution margin trên tài khoản được phân | Tỷ lệ đơn tăng chưa chắc margin tăng. |
| B có gây hại gì? | Duplicate charges, refunds, timeout, khiếu nại, accessibility | Không triển khai chỉ vì KPI chính tốt nếu guardrail rủi ro nghiêm trọng thất bại. |

Nếu B→C tăng nhưng B→D không tăng hoặc xấu đi, cần kiểm cơ chế như `C→D`, lỗi xác thực, retry và chất lượng thanh toán. **Không bỏ qua D chỉ vì uplift ở C có p-value nhỏ.**

### 10.4. Giới hạn phép so thời gian

Người được gán vào cuối kỳ vẫn cần **đủ bảy ngày theo dõi** và thời gian nhận event đến muộn. Việc gán `order_paid=0` cho người chưa đủ hạn là nhầm dữ liệu **chưa biết** với thất bại thực.

Có hai cách tổ chức hợp lệ tùy mục tiêu:

- **Khóa tuyển mẫu theo kỳ**, chờ tất cả outcome đủ hạn rồi phân tích cuối;
- Dùng thiết kế phân tích thời gian tới giao dịch có kế hoạch censoring riêng, nếu phù hợp.

Ở bài học này, chọn **khóa kỳ tuyển và chờ dữ liệu chín**, để phép tính tỷ lệ nhị phân đơn giản và mẫu số ổn định.

## 11. Đọc kết quả và ra quyết định: một ví dụ mô phỏng độc lập

Giả sử một **thử nghiệm giả định khác** đã tuyển đủ thời hạn, random tại B, có **8.000 account/arm**, guardrail đo đầy đủ. Dữ liệu dưới đây **được dựng để minh họa phép đọc thống kê**, **không phải kết quả thực của H2**:

| Arm | Tài khoản được phân | Tài khoản `order_paid` trong 7 ngày | Tỷ lệ paid ITT |
|:--|--:|--:|--:|
| **Control** | **8.000** | **4.800** | **60,00%** |
| **Treatment** | **8.000** | **4.980** | **62,25%** |
| **Chênh T−C** | — | **+180 trên mỗi 8.000 người giả định** | **+2,25 pp** |

**Không được gọi +180 là số đơn tăng tổng cộng của một quần thể 16.000 người nếu cả hai arm cùng tồn tại.** Chúng ta quan sát **hai nhóm khác nhau**: chênh +180 chỉ là so `4.980−4.800` khi mỗi arm có cùng 8.000 người. Tác động trên một tập thực khi triển khai toàn bộ cần **ngoại suy theo số người mục tiêu, kết quả phản thực và giả định vận hành**.

### 11.1. Sai số chuẩn, khoảng tin cậy và p-value

Với giả định random cá thể độc lập, đủ số mẫu và không dùng phân tích tuần tự, sai số chuẩn của chênh hai tỷ lệ:

\[
SE(\hat p_T-\hat p_C)
=\sqrt{
\frac{\hat p_T(1-\hat p_T)}{n_T}
+\frac{\hat p_C(1-\hat p_C)}{n_C}
}.
\]

Thay số:

```text
p_C = 4.800 / 8.000 = 0,6000.
p_T = 4.980 / 8.000 = 0,6225.
Delta = 0,0225 = +2,25 pp.

SE = sqrt(0,6000×0,4000/8.000
        + 0,6225×0,3775/8.000)
   ≈ 0,0077055 = 0,7706 pp.

CI Wald normal 95%:
  0,0225 ± 1,96×0,0077055
  ≈ [0,00740; 0,03760]
  ≈ [+0,74; +3,76] pp.

z ≈ 0,0225 / 0,0077055 ≈ 2,92.
p hai phía (normal xấp xỉ) ≈ 0,0035.
```

Trong **ví dụ giả định** này, CI không chứa 0 và p hai phía nhỏ hơn 0,05. Nhưng không thể vì thế tuyên bố H2 thành công ngoài thực tế: ta **chưa có dữ liệu thí nghiệm thật**, chưa kiểm tra guardrail, tính đại diện, chất lượng số liệu và bất định khi rollout.

**Cách đọc 95% CI:** theo phương pháp lặp lại lấy mẫu/ngẫu nhiên hóa và giả định mô hình, quy trình tạo CI được thiết kế để bao phủ tham số đúng khoảng 95% lần. Không diễn giải cơ học thành “có 95% xác suất tác động thật nằm trong khoảng” trong khung frequentist.

### 11.2. P-value chưa phải điều kiện triển khai

Ngay cả nếu một nghiên cứu thực có p nhỏ:

- Chênh có **đủ lớn để bù chi phí** không?
- **Guardrail bảo mật/thanh toán** có bằng chứng không xấu vượt mức chấp nhận không?
- Tỷ lệ paid có đi cùng **margin/order quality** không?
- Kết quả có nhất quán qua **nền tảng và cohort** hay chỉ một segment nhỏ?
- Có **peeking**, dừng sớm hoặc thử nhiều chỉ số không điều chỉnh không?
- Có yếu tố rollout làm thay đổi hiệu ứng (tải hệ thống, mùa vụ, phân bố traffic)?

**Không bác bỏ `H_0`** cũng không chứng minh “không có tác động”. Khi CI rộng, thử nghiệm có thể thiếu precision; nếu muốn kết luận **không thua kém (non-inferiority)** hoặc **tương đương**, cần thiết kế/ngưỡng riêng từ trước, không dùng p>0,05 làm bằng chứng.

### 11.3. Một ma trận quyết định trước khi biết kết quả

| Primary `order_paid` | Guardrails | Hành động gợi ý |
|:--|:--|:--|
| Uplift đủ giá trị, CI phù hợp với ngưỡng quyết định | Không phát hiện hại quan trọng, đủ precision | Cân nhắc rollout có giám sát, kiểm ổn định. |
| Uplift rõ nhưng duplicate charge/refund xấu vượt mức chặn | **Không đạt** | **Không rollout**; sửa nguyên nhân an toàn trước. |
| Uplift nhỏ/không chắc, CI còn chứa cả tốt và xấu có ý nghĩa | Chưa có vấn đề lớn | Không vội kết luận; xem khả năng thử tiếp và chi phí. |
| Chỉ B→C tốt, B→D không cải thiện hoặc giảm | Cần điều tra | Không thay mục tiêu cuối bằng proxy để tuyên bố thắng. |
| SRM, dữ liệu phân bổ, exposure hoặc outcome có lỗi | Không thể tin phân tích | Dừng kết luận, sửa dữ liệu và đánh giá lại khả năng sử dụng thí nghiệm. |

Ngưỡng guardrail và tác động tối thiểu nên được **chốt trước**, không đặt lại sau khi xem số liệu nhằm hợp thức hóa ý tưởng ưa thích.

## 12. Python/pandas: mô hình ưu tiên, cỡ mẫu và phép đọc mô phỏng

Đoạn dưới đây **tự chứa** và dùng số giả định của bài. Nó tạo bảng xếp hạng ý tưởng, tính **đơn tăng cuối phễu** thay vì chỉ tại bước, ước lượng **cỡ mẫu** cho B→D, và đối chiếu ví dụ **8.000/arm**. Các `assert` giúp người học phát hiện sửa nhầm công thức.

**Đây là mã trình bày để tự học; chưa thực thi trong quá trình biên soạn.** Môi trường học cần `numpy`, `pandas` và `scipy`.

```python
from math import ceil, sqrt
import numpy as np
import pandas as pd
from scipy.stats import norm

# 1. Hợp đồng funnel giả định: một account/first eligible checkout.
n_A = 20_000
n_B = 12_000
n_C = 9_600
n_D = 7_200
steps = pd.Series(
    {"A": n_A, "B": n_B, "C": n_C, "D": n_D}
)
assert steps.is_monotonic_decreasing

p_ab = n_B / n_A
p_bc = n_C / n_B
p_cd = n_D / n_C
p_ad = p_ab * p_bc * p_cd
assert np.allclose([p_ab, p_bc, p_cd, p_ad],
                   [0.60, 0.80, 0.75, 0.36])
assert np.isclose(n_A * p_ad, n_D)

# 2. Các tình huống cạnh tranh, KHÔNG phải kết quả A/B.
hypotheses = pd.DataFrame([
    ("H1", "A_to_B", 0.04, 0.45, 12),
    ("H2", "B_to_C", 0.03, 0.70,  4),
    ("H3", "C_to_D", 0.03, 0.25,  7),
], columns=[
    "hypothesis", "target_step", "delta_pp_as_fraction",
    "subjective_q", "engineer_days",
])

def impact_scenario(row):
    p = [p_ab, p_bc, p_cd]
    index = {
        "A_to_B": 0, "B_to_C": 1, "C_to_D": 2
    }[row["target_step"]]
    p[index] += row["delta_pp_as_fraction"]
    assert 0 <= p[index] <= 1
    new_rate = float(np.prod(p))
    new_paid = n_A * new_rate
    return pd.Series({
        "new_checkout_to_paid_rate": new_rate,
        "scenario_paid": new_paid,
        "incremental_paid_scenario": new_paid - n_D,
    })

hypotheses = pd.concat(
    [hypotheses, hypotheses.apply(impact_scenario, axis=1)],
    axis=1
)
hypotheses["expected_paid_heuristic"] = (
    hypotheses["incremental_paid_scenario"]
    * hypotheses["subjective_q"]
)
hypotheses["expected_paid_per_engineer_day"] = (
    hypotheses["expected_paid_heuristic"]
    / hypotheses["engineer_days"]
)
margin_vnd = 80_000
hypotheses["expected_margin_vnd_heuristic"] = (
    hypotheses["expected_paid_heuristic"] * margin_vnd
)

assert np.allclose(
    hypotheses["scenario_paid"], [7680, 7470, 7488]
)
assert np.allclose(
    hypotheses["incremental_paid_scenario"],
    [480, 270, 288]
)
assert np.allclose(
    hypotheses["expected_paid_heuristic"], [216, 189, 72]
)
assert np.allclose(
    hypotheses["expected_paid_per_engineer_day"],
    [18.0, 47.25, 72/7]
)
ranked = hypotheses.sort_values(
    "expected_paid_per_engineer_day", ascending=False
)
assert ranked["hypothesis"].tolist() == ["H2", "H1", "H3"]

# 3. Primary tại B cho H2: paid trong 7 ngày theo assignment.
p0 = p_bc * p_cd             # 0.60
p1 = (p_bc + 0.03) * p_cd    # 0.6225
mde = p1-p0                  # +2.25 pp
alpha, power = 0.05, 0.80
z_alpha = norm.ppf(1-alpha/2)
z_power = norm.ppf(power)
p_bar = (p0+p1)/2
n_ind = (
    z_alpha * sqrt(2*p_bar*(1-p_bar))
    + z_power * sqrt(p0*(1-p0) + p1*(1-p1))
)**2 / mde**2
n_per_arm = ceil(n_ind)

assert np.isclose(p0, 0.60)
assert np.isclose(p1, 0.6225)
assert np.isclose(mde, 0.0225)
assert n_per_arm == 7368

# So với thiết kế random từ A và primary là A→D.
a0, a1 = p_ad, p_ab*(p_bc+0.03)*p_cd
abar = (a0+a1)/2
n_A_arm = (
    z_alpha*sqrt(2*abar*(1-abar))
    + z_power*sqrt(a0*(1-a0)+a1*(1-a1))
)**2 / (a1-a0)**2
assert ceil(n_A_arm) == 20003

# 4. Chỉ là ví dụ số HẬU thử nghiệm giả định, không phải dữ liệu thật.
control_n, treatment_n = 8000, 8000
control_paid, treatment_paid = 4800, 4980
control_rate = control_paid/control_n
treatment_rate = treatment_paid/treatment_n
diff = treatment_rate-control_rate
se = sqrt(
    control_rate*(1-control_rate)/control_n
    + treatment_rate*(1-treatment_rate)/treatment_n
)
ci = (
    diff - norm.ppf(0.975)*se,
    diff + norm.ppf(0.975)*se
)
z = diff/se
p_two = 2*norm.sf(abs(z))

assert np.isclose(diff, 0.0225)
assert 0.0076 < se < 0.0079
assert 0.0073 < ci[0] < 0.0076
assert 0.0374 < ci[1] < 0.0378
assert 0.003 < p_two < 0.004

print(ranked[[
    "hypothesis", "incremental_paid_scenario",
    "expected_paid_heuristic", "engineer_days",
    "expected_paid_per_engineer_day",
    "expected_margin_vnd_heuristic"
]])
print("Sample size B randomization, per arm:", n_per_arm)
print("Sample size A randomization, per arm:", ceil(n_A_arm))
print("Hypothetical trial: uplift pp", diff*100)
print("95% CI pp:", [100*x for x in ci], "p(two-sided):", p_two)
```

### 12.1. Bốn điều không được suy từ đoạn mã

1. **Không có dữ liệu thử nghiệm thật** trong đoạn mã; mọi uplift scenario, `q` và `engineer_days` là giả định.
2. `q=0,70` **không** nghĩa H2 có p-value 0,70 hoặc power 70%; đó chỉ là trọng số ưu tiên chủ quan.
3. Khoảng tin cậy chỉ hợp lệ dưới **giả định random và quan sát độc lập** của bảng 8.000/arm, không xử lý cluster hoặc peeking.
4. Cỡ mẫu cần chốt theo **thiết kế thực**, guardrail, số tài khoản đủ điều kiện, metric maturity, sự kiện late và khả năng nhiều phân tích.

Khi thay đổi `p_bc`, `p_cd` hoặc traffic, hãy cập nhật cả **downstream product** và **thang đo primary KPI**; không chỉ đổi một con số uplift trong slide.

## 13. R cơ bản: đối chiếu thứ tự ưu tiên và cỡ mẫu

Đoạn R dùng **base R** để kiểm tra các phép tính chính, không cần tải CSV ngoài hoặc truy cập hệ thống sản phẩm.

```r
# 1. Funnel giả định: một tài khoản một hành trình.
nA <- 20000
nB <- 12000
nC <- 9600
nD <- 7200
pAB <- nB/nA
pBC <- nC/nB
pCD <- nD/nC
pAD <- pAB*pBC*pCD
stopifnot(
  abs(pAB-0.60)<1e-12,
  abs(pBC-0.80)<1e-12,
  abs(pCD-0.75)<1e-12,
  abs(pAD-0.36)<1e-12
)

# 2. Giả thuyết, q chủ quan và công sức.
ideas <- data.frame(
  id=c("H1","H2","H3"),
  step=c(1L,2L,3L),
  delta=c(0.04,0.03,0.03),
  q=c(0.45,0.70,0.25),
  engineer_days=c(12,4,7),
  stringsAsFactors=FALSE
)
base_probs <- c(pAB,pBC,pCD)
calc_paid <- function(step, delta) {
  p <- base_probs
  p[step] <- p[step] + delta
  stopifnot(all(p>=0 & p<=1))
  nA*prod(p)
}
ideas$scenario_paid <- mapply(
  calc_paid, ideas$step, ideas$delta
)
ideas$incremental_paid <- ideas$scenario_paid - nD
ideas$expected_paid <- ideas$incremental_paid * ideas$q
ideas$per_day <- ideas$expected_paid/ideas$engineer_days
ideas$margin_vnd <- ideas$expected_paid*80000

stopifnot(
  all(abs(ideas$scenario_paid-c(7680,7470,7488))<1e-9),
  all(abs(ideas$incremental_paid-c(480,270,288))<1e-9),
  all(abs(ideas$expected_paid-c(216,189,72))<1e-9),
  all(abs(ideas$per_day-c(18,47.25,72/7))<1e-9),
  identical(ideas$id[order(-ideas$per_day)],
            c("H2","H1","H3"))
)

# 3. Cỡ mẫu xấp xỉ random tại B.
p0 <- pBC*pCD
p1 <- (pBC+0.03)*pCD
delta <- p1-p0
pbar <- (p0+p1)/2
zalpha <- qnorm(0.975)
zpower <- qnorm(0.80)
nind <- (
  zalpha*sqrt(2*pbar*(1-pbar)) +
  zpower*sqrt(p0*(1-p0)+p1*(1-p1))
)^2/delta^2
stopifnot(ceiling(nind)==7368)

# Random tại A: primary A→D, MDE nhỏ hơn.
pa0 <- pAD
pa1 <- pAB*(pBC+0.03)*pCD
pabar <- (pa0+pa1)/2
na <- (
  zalpha*sqrt(2*pabar*(1-pabar)) +
  zpower*sqrt(pa0*(1-pa0)+pa1*(1-pa1))
)^2/(pa1-pa0)^2
stopifnot(ceiling(na)==20003)

# 4. Bảng 8000/arm là dữ liệu minh họa, không phải kết quả thật.
ncontrol <- 8000
ntreat <- 8000
pc <- 4800/ncontrol
pt <- 4980/ntreat
effect <- pt-pc
se <- sqrt(pc*(1-pc)/ncontrol + pt*(1-pt)/ntreat)
ci <- effect + c(-1,1)*qnorm(0.975)*se
p_two <- 2*pnorm(-abs(effect/se))
stopifnot(
  abs(effect-0.0225)<1e-12,
  ci[1]>0.0073, ci[1]<0.0076,
  ci[2]>0.0374, ci[2]<0.0378,
  p_two>0.003, p_two<0.004
)

print(ideas[order(-ideas$per_day), ])
cat("Cỡ mẫu/arm tại B:", ceiling(nind), "\n")
cat("Cỡ mẫu/arm tại A:", ceiling(na), "\n")
cat("Trial giả định: effect", effect, "CI", ci, "p", p_two, "\n")
```

**Lưu ý:** Python và R cho kết quả tương đương về số học không thay thế **kiểm chứng thiết kế khoa học**. Các phép tính số học ở đây chưa bao gồm tính phi tuyến của hành vi người dùng, heterogeneity theo nền tảng, tác động lên traffic hoặc chi phí vận hành.

## 14. SQL: lấy đúng tập account ở funnel, không nhân số từ event log

Một bảng funnel để lập giả thuyết cần **một dòng mỗi tài khoản/hành trình đủ điều kiện**, xác định mốc B/C/D **sau mốc trước** trong hạn.

Giả sử dữ liệu PostgreSQL có hai nguồn đã kiểm toán:

- `eligible_checkout_first_attempt`: **một dòng cho mỗi account** có `user_id, a_at` là thời điểm bắt đầu attempt đầu đủ điều kiện, đúng cohort đã chín.
- `canonical_product_events`: mỗi `event_id` một dòng, có `user_id, event_name, event_at`, đã đối chiếu `order_paid` từ backend và xử lý sự kiện đến muộn.

Ví dụ sau là **SQL minh họa cụ thể** cho strict ordered funnel; cần điều chỉnh schema/timezone và định nghĩa nghiệp vụ trong hệ thống thật.

```sql
WITH start_accounts AS (
    SELECT user_id, a_at
    FROM eligible_checkout_first_attempt
    -- Upstream bảo đảm một user_id chỉ có một hàng và
    -- cohort được theo dõi đủ 7 ngày + nguồn event hoàn tất.
),
ordered_milestones AS (
    SELECT
        a.user_id,
        a.a_at,
        b.b_at,
        c.c_at,
        d.d_at
    FROM start_accounts a
    LEFT JOIN LATERAL (
        SELECT MIN(e.event_at) AS b_at
        FROM canonical_product_events e
        WHERE e.user_id = a.user_id
          AND e.event_name = 'shipping_validated'
          AND e.event_at >= a.a_at
          AND e.event_at < a.a_at + INTERVAL '7 days'
    ) b ON TRUE
    LEFT JOIN LATERAL (
        SELECT MIN(e.event_at) AS c_at
        FROM canonical_product_events e
        WHERE e.user_id = a.user_id
          AND e.event_name = 'payment_submitted'
          AND e.event_at >= b.b_at
          AND e.event_at < a.a_at + INTERVAL '7 days'
    ) c ON TRUE
    LEFT JOIN LATERAL (
        SELECT MIN(e.event_at) AS d_at
        FROM canonical_product_events e
        WHERE e.user_id = a.user_id
          AND e.event_name = 'order_paid'
          AND e.event_at >= c.c_at
          AND e.event_at < a.a_at + INTERVAL '7 days'
    ) d ON TRUE
)
SELECT
    COUNT(*) AS count_A,
    COUNT(b_at) AS count_B,
    COUNT(c_at) AS count_C,
    COUNT(d_at) AS count_D,
    ROUND(COUNT(b_at)::numeric / NULLIF(COUNT(*),0),4)
        AS p_A_to_B,
    ROUND(COUNT(c_at)::numeric / NULLIF(COUNT(b_at),0),4)
        AS p_B_to_C,
    ROUND(COUNT(d_at)::numeric / NULLIF(COUNT(c_at),0),4)
        AS p_C_to_D,
    ROUND(COUNT(d_at)::numeric / NULLIF(COUNT(*),0),4)
        AS p_A_to_D
FROM ordered_milestones;
```

**Dự kiến khi chạy trên bộ dữ liệu tương ứng bài học:** A = 20.000, B = 12.000, C = 9.600, D = 7.200, và tỷ lệ 0,60; 0,80; 0,75; 0,36.

### 14.1. Không được bỏ qua giới hạn của query

- `a_at` phải là mốc **first eligible checkout** được chuẩn hóa từ upstream, không lấy `MIN` tùy tiện sau một phép join làm nhân dòng.
- Nếu `event_at` có cùng timestamp nhưng thứ tự nhân quả không rõ, cần **sequence/state ID đáng tin**; `>=` không tự chứng minh A→B→C→D đã xảy ra theo thứ tự khi timestamp bằng nhau.
- Với account có nhiều checkout attempt, bảng event cấp tài khoản có thể chứa B của attempt khác. Khi sản phẩm cho phép nhiều attempt, nên nối thêm **`checkout_attempt_id`** và không chỉ `user_id`.
- Nếu có đường đi tắt hợp lệ (guest checkout, mua lại trực tiếp), query strict này **không đo hết đơn của nền tảng**; cần branching funnel hoặc metric `order_paid` riêng.
- `MIN(e.event_at)` theo từng bước đúng ở ví dụ sequence tuyến tính khi chuỗi kế tiếp có điều kiện **sau bước trước**, nhưng với state machine có reset, hủy, hoàn tiền hoặc nhiều vòng lặp, nên mô hình hóa rõ trạng thái.
- Đối với thử nghiệm, **không** chỉ chọn account có D để dựng mẫu số. Phải giữ assignment cohort, kể cả người không có D.

### 14.2. Các assert đầu nguồn nên có

```text
COUNT(*) ở eligible_checkout_first_attempt
  = COUNT(DISTINCT user_id)
  = 20.000 trong ví dụ.

COUNT stage A >= COUNT stage B >= COUNT stage C >= COUNT stage D.

Nếu công thức A→D đúng cùng cohort:
  count_D / count_A
  = (count_B/count_A)×(count_C/count_B)×(count_D/count_C).

Mọi D được đếm phải có C trước đó, C phải có B,
B phải có A cùng attempt/trong hạn.

Không dùng tỷ lệ đến C cao hơn nhưng D thấp hơn
để tự tuyên bố thử nghiệm đã thành công.
```

## 15. Những lỗi thường làm ưu tiên thử nghiệm sai

| Lỗi | Vì sao sai? | Cách làm tốt hơn |
|:--|:--|:--|
| **Xếp ưu tiên theo số drop-off thô** | Drop-off lớn chưa chắc cứu được và chưa chắc tới D. | Ước lượng **đơn D tăng thêm** từ tỷ lệ bước và downstream. |
| **Giả định mọi drop-off có thể chuyển đổi** | Một số người không có ý định hoặc không đủ điều kiện. | Tách quy mô vấn đề với tác động khả thi, đặt phạm vi giả định. |
| **Lấy uplift 3 pp ở B→C thành uplift 3 pp toàn funnel** | Mẫu số khác và còn C→D. | Nhân downstream, báo +1,35 pp ở A→D theo mô hình. |
| **Gọi “expected” là tác động đã chứng minh** | Đây chỉ là prior/giả định. | Gắn nhãn scenario, confidence heuristic, cập nhật khi có test. |
| **Nhân confidence với uplift mà không nêu mô hình** | Không có phân phối hiệu ứng, bỏ qua khả năng tác động âm. | Nêu mô hình hai trạng thái và phân tích độ nhạy. |
| **Lấy doanh thu toàn đơn làm lợi ích ròng** | Không trừ chi phí biến đổi, công sức, refund/chargeback. | Dùng incremental contribution margin và cost-to-build/operate. |
| **Cộng các uplift của nhiều can thiệp như độc lập** | Can thiệp thay đổi flow và mix người ở bước sau. | Mô hình tương tác hoặc thử nghiệm factorial khi phù hợp. |
| **Thử nghiệm theo người nhưng đo theo click** | Một người nhiều click làm sai mẫu số/SE. | Đếm theo randomization unit, giữ event cho audit. |
| **Random từ A, rồi chỉ phân tích người tới B** | Tập B có thể thay đổi sau assignment. | Primary ITT theo A, hoặc random hợp lệ tại trigger B. |
| **Chỉ phân tích người có log exposure** | Exposure/missing có thể khác nhau giữa arm. | Primary theo assignment; exposure chỉ phân tích bổ sung. |
| **Dừng khi p nhỏ trong lúc nhìn hằng ngày** | Tăng false positive nếu không có kế hoạch tuần tự. | Khóa sample/analysis hoặc dùng sequential design đã định. |
| **Chỉ chọn mẫu test thành công** | Số liệu không còn phản ánh nhóm được random. | Đối soát eligibility, assignment, SRM, outcome missing. |
| **Dùng B→C làm thắng dù D giảm** | Proxy có thể không tăng giá trị kinh doanh. | Primary paid/margin; guardrail C→D, lỗi payment. |
| **Coi p>0,05 nghĩa là không tác động** | Không bác bỏ không phải bằng chứng tương đương. | Đọc CI, MDE và power; dùng thiết kế equivalence nếu cần. |
| **Gộp kênh có traffic mix khác nhau** | Aggregate tăng dù mọi segment không cải thiện. | Báo theo phân đoạn pre-treatment và chuẩn hóa khi có cơ sở. |
| **Không chờ đủ thời hạn kết quả** | Người còn đang có cơ hội mua bị ghi nhận là thất bại. | Snapshot, grace/watermark, chỉ tính cohort đã chín. |
| **Thiếu guardrail an toàn** | Uplift paid có thể đi kèm double charge/refund. | Pre-register ngưỡng chặn và kiểm soát rollout. |
| **Thấy kênh giảm rồi mặc định do UX** | Tracking, mùa vụ hoặc fraud rule thay đổi. | Kiểm dữ liệu, đối soát nghiệp vụ và thiết kế đối chứng. |

## 16. Bài tập tự kiểm tra: chọn thử nghiệm với ngân sách hạn chế

**Tình huống độc lập với ví dụ 20.000 checkout:** một ứng dụng dịch vụ có **10.000 hành trình đầu tiên** đã đủ theo dõi, cùng phễu đóng A→B→C→D với:

| Bước | Số tài khoản đã đạt theo thứ tự |
|:--|--:|
| **A** | **10.000** |
| **B** | **5.000** |
| **C** | **4.000** |
| **D** | **3.000** |

Đội có ba ý tưởng can thiệp **không phải kết quả đo thực nghiệm**:

| Ý tưởng | Bước tác động giả định | Mức tăng kịch bản | Trọng số thành công chủ quan `q` | Chi phí kỹ thuật |
|:--|:--|--:|--:|--:|
| **X** | A→B | **+5 pp** | **30%** | **6 ngày công** |
| **Y** | B→C | **+4 pp** | **80%** | **4 ngày công** |
| **Z** | C→D | **+5 pp** | **50%** | **10 ngày công** |

Giả sử các bước **không bị thay đổi ngoài bước mục tiêu**, traffic A không đổi; “đạt mức tăng” có xác suất bằng `q`, “không đạt” tương ứng tăng 0 để lập bảng heuristic. Biên đóng góp tăng thêm giả định **60.000 VND/đơn**. Không giả định ba can thiệp có thể cộng độc lập.

**Yêu cầu:**

1. Tính `p_{AB},p_{BC},p_{CD}`, `p_{AD}`, số drop-off từng bước.
2. Cho mỗi X/Y/Z, tính tỷ lệ A→D mới và **đơn thanh toán tăng thêm** nếu đạt giả định.
3. Dùng `q` để tính số đơn tăng **theo heuristic** và chia cho ngày công. Ý tưởng nào đứng đầu khi mục tiêu là **đơn tăng kỳ vọng/ngày công**? Ý tưởng nào đứng đầu nếu **không xét chi phí**?
4. Với biên 60.000 VND/đơn, tính **biên đóng góp kỳ vọng theo heuristic** của ba ý tưởng. Giải thích vì sao đó chưa phải ROI ròng.
5. Chọn Y để thử: nếu random tại **B**, primary `B→D` baseline và treatment dự kiến là bao nhiêu? Uplift bao nhiêu pp? Còn uplift tương ứng **trên A→D** theo mô hình?
6. Tại sao không nên random toàn bộ ở A rồi chỉ phân tích những người **đã tới B** sau phân bổ như thể đó là một mẫu hoàn toàn ngẫu nhiên?
7. Với primary tại B `p_0=0,60` và `p_1=0,63`, dùng công thức hai tỷ lệ độc lập hai phía `\alpha=0,05`, power 80%, ước lượng **số account cần/arm**. Nêu ít nhất hai điều có thể buộc phải điều chỉnh cỡ mẫu trong thực tế.
8. Viết **một câu giả thuyết có thể bác bỏ**, gồm primary KPI, cửa sổ và ít nhất hai guardrail.

### 16.1. Đáp án tự đối chiếu

**1. Funnel nền:**

```text
A→B: 5.000/10.000 = 50%; rơi 5.000.
B→C: 4.000/5.000  = 80%; rơi 1.000.
C→D: 3.000/4.000  = 75%; rơi 1.000.
A→D: 3.000/10.000 = 30%.
```

**2. Tác động kịch bản từng ý tưởng:**

```text
X: A→B = 55%, các bước sau 80% và 75%.
   A→D = 0,55×0,80×0,75 = 33%.
   D mới = 10.000×0,33 = 3.300 → +300 đơn.

Y: B→C = 84%, các bước khác 50% và 75%.
   A→D = 0,50×0,84×0,75 = 31,50%.
   D mới = 3.150 → +150 đơn.

Z: C→D = 80%, các bước khác 50% và 80%.
   A→D = 0,50×0,80×0,80 = 32%.
   D mới = 3.200 → +200 đơn.
```

**3. Điều chỉnh trọng số `q` và ngày công:**

| Ý tưởng | Đơn tăng nếu đạt kịch bản | `q` | Đơn tăng theo heuristic | Ngày công | **Đơn kỳ vọng/ngày công** |
|:--|--:|--:|--:|--:|--:|
| **X** | **300** | **30%** | **90** | **6** | **15** |
| **Y** | **150** | **80%** | **120** | **4** | **30** |
| **Z** | **200** | **50%** | **100** | **10** | **10** |

Theo **đơn kỳ vọng/ngày công**, ưu tiên **Y→X→Z**. Nếu chỉ nhìn **tổng đơn kỳ vọng**, vẫn **Y=120** đứng trước **Z=100**, **X=90**. Tuy nhiên nếu chỉ nhìn **tác động khi kịch bản thành công** mà bỏ `q` và chi phí, **X=300** đứng đầu. Ba cách chấm là **ba mục tiêu đánh giá khác nhau**.

**4. Biên đóng góp heuristic:**

```text
X: 90 × 60.000 = 5.400.000 VND/kỳ.
Y: 120 × 60.000 = 7.200.000 VND/kỳ.
Z: 100 × 60.000 = 6.000.000 VND/kỳ.
```

Chưa trừ chi phí phát triển/vận hành, rủi ro, hoàn tiền, thời gian hiệu lực hay opportunity cost, nên **chưa phải ROI ròng**.

**5. Primary khi random tại B cho Y:**

```text
Baseline B→D = 0,80×0,75 = 0,60 = 60%.
Treatment B→D dự kiến = 0,84×0,75 = 0,63 = 63%.
Uplift primary tại B = +3,00 pp.

Trên toàn bộ A:
  baseline A→D = 30,00%.
  treatment A→D theo mô hình = 31,50%.
  uplift = +1,50 pp.
```

**6. Random tại A rồi lọc B:** vì điều kiện “đã đạt B” có thể chịu ảnh hưởng của treatment hoặc thay đổi exposure/tracking **sau assignment**; lọc post-treatment có thể phá cân bằng. Nếu muốn đo primary tại B, hãy **random sau khi B đủ điều kiện** (trước khi hiển thị Y) và giữ toàn bộ assignment. Nếu random tại A, primary nên là **ITT trên A** theo thiết kế và có điều chỉnh cỡ mẫu.

**7. Cỡ mẫu xấp xỉ:** dùng `p_0=0,60, p_1=0,63`, `\bar p=0,615`, `z_{0,975}\approx1,96`, `z_{0,80}\approx0,842`:

```text
n_ind mỗi arm ≈ 4.128,64.
Làm tròn lên: 4.129 tài khoản/arm.
Tổng ≈ 8.258 tài khoản random tại B.
```

Phải xem thêm **đơn vị random/cluster, attrition, dữ liệu đến muộn, guardrail power, SRM, nhiều phép kiểm định hoặc sequential design**, không tự bảo đảm đủ mẫu chỉ vì công thức normal cho ra 4.129.

**8. Ví dụ giả thuyết có thể bác bỏ:**

> “Với các tài khoản lần đầu đủ điều kiện ở B và được phân ngẫu nhiên 1:1, giao diện Y làm tăng tỷ lệ `order_paid` trong **7 ngày từ assignment** so với giao diện hiện hành, đồng thời không làm tăng tỷ lệ **thanh toán bị lặp** và **refund/chargeback** vượt ngưỡng guardrail đã đăng ký trước.”

### 16.2. Mã Python ngắn để kiểm tra số học bài tập

```python
from math import ceil, sqrt
from scipy.stats import norm

nA, nB, nC, nD = 10000, 5000, 4000, 3000
pAB, pBC, pCD = nB/nA, nC/nB, nD/nC
assert (pAB, pBC, pCD) == (0.5, 0.8, 0.75)

# Kịch bản thay đúng một bước.
X = nA*(pAB+0.05)*pBC*pCD-nD
Y = nA*pAB*(pBC+0.04)*pCD-nD
Z = nA*pAB*pBC*(pCD+0.05)-nD
assert abs(X-300)<1e-9
assert abs(Y-150)<1e-9
assert abs(Z-200)<1e-9

expected = [X*0.30, Y*0.80, Z*0.50]
per_day = [expected[0]/6, expected[1]/4, expected[2]/10]
assert all(abs(a-b)<1e-9 for a,b in zip(
    expected, [90,120,100]
))
assert all(abs(a-b)<1e-9 for a,b in zip(
    per_day, [15,30,10]
))

p0, p1 = pBC*pCD, (pBC+0.04)*pCD
zalpha, zpower = norm.ppf(0.975), norm.ppf(0.80)
pbar=(p0+p1)/2
n_ind = (
    zalpha*sqrt(2*pbar*(1-pbar)) +
    zpower*sqrt(p0*(1-p0)+p1*(1-p1))
)**2/(p1-p0)**2
assert abs(p0-0.60)<1e-12
assert abs(p1-0.63)<1e-12
assert ceil(n_ind) == 4129

print("Scenario incremental paid:", X,Y,Z)
print("Expected heuristic:", expected)
print("Expected per engineer-day:", per_day)
print("Eligible at B, n/arm:", ceil(n_ind))
```

## 17. Mẫu đề xuất thử nghiệm một trang gửi product manager

Một đề xuất tốt có thể được viết ngắn gọn nhưng không làm mất bằng chứng và điều kiện kiểm định.

| Mục | Nội dung cho H2 của bài |
|:--|:--|
| **Vấn đề đo được** | 12.000/20.000 người qua B, nhưng chỉ 9.600/12.000 = **80%** gửi thanh toán C. |
| **Giả thuyết** | Form rút gọn giảm thao tác, tăng B→C và cuối cùng B→D. |
| **Chứng cứ hiện có** | Log funnel đã QA, phỏng vấn/usability giả định; **chưa có bằng chứng causal**. |
| **Tác động kịch bản** | B→C +3 pp ⇒ A→D +1,35 pp, khoảng **+270 đơn trên 20.000 checkout** nếu downstream giữ nguyên. |
| **Trọng số ưu tiên** | `q=0,70` chủ quan; `189` đơn kỳ vọng heuristic; **4 ngày công**; **47,25 đơn/ngày công**. |
| **Đề xuất thí nghiệm** | Random 1:1 tại B, account-level; control UI cũ, treatment UI rút gọn. |
| **Primary KPI** | Paid trong 7 ngày / mọi account được phân tại B, theo ITT. |
| **MDE và cỡ mẫu** | `60%→62,25%` trên B→D, **+2,25 pp**, sơ bộ **7.368/arm**. |
| **Guardrails** | Duplicate charge, refund/chargeback, lỗi API, latency, accessibility. |
| **Tiêu chí go/no-go** | Primary có tác động đủ giá trị và precision, tracking/SRM đạt, guardrails không xấu vượt ngưỡng. |
| **Phụ thuộc cần xử lý** | QA payment events, eligibility/exposure logging, tính đủ D7, chi phí và review an toàn. |

**Câu kết luận đúng mức:**

> “Ưu tiên **thử H2 trước** theo tiêu chí tác động kỳ vọng trên mỗi ngày công, không phải triển khai rộng ngay. Các mức +270 đơn và `q=70\%` chỉ là kịch bản lập kế hoạch; thử nghiệm A/B với primary paid/eligible B và guardrail an toàn mới cho bằng chứng nhân quả về tác động thực tế.”

Nếu stakeholder chỉ muốn “một con số impact”, hãy báo **phạm vi giả định** và **mốc kiểm chứng** thay vì làm tròn một kịch bản thành KPI cam kết.

## 18. Checklist trước khi gửi đề xuất hoặc công bố kết quả

- [ ] Funnel có **đơn vị, cohort, thứ tự, cửa sổ, mô hình closed/open** và mẫu số định nghĩa rõ.
- [ ] Đã xác minh **event_id, user_id/attempt_id, timestamp, watermark, backend order_paid** và tracking theo thiết bị/kênh.
- [ ] Drop-off được báo bằng **count và tỷ lệ**, nhưng không tự quy mọi người rơi là doanh thu có thể cứu.
- [ ] Ý tưởng cải thiện được viết thành **giả thuyết cơ chế có thể bác bỏ**, gắn một hoặc nhiều bước rõ ràng.
- [ ] Đã phân biệt **giả thuyết uplift, số liệu quan sát, bằng chứng nhân quả**, không gọi scenario là thực tế.
- [ ] Đã tính tác động lên **D cuối phễu** bằng downstream và kiểm giả định các tỷ lệ không đổi.
- [ ] Số **điểm phần trăm** và **tăng tương đối** không bị lẫn nhau; mẫu số A/B/C/D nhất quán.
- [ ] Đã lập sổ bằng chứng theo **nguồn, độ tin cậy, cơ chế, điểm chưa biết**, tránh dùng cùng log lỗi làm nhiều bằng chứng.
- [ ] Trọng số `q` được ghi rõ là **heuristic chủ quan**, có phân tích độ nhạy, không giả vờ là p-value hoặc posterior.
- [ ] Đã xét **biên đóng góp**, chi phí phát triển/vận hành, rủi ro, tác động âm và thời gian hiệu lực.
- [ ] Đã chọn **tiêu chí ưu tiên** (tổng impact, impact/ngày công, giá trị rủi ro điều chỉnh...) trước khi xếp hạng.
- [ ] Thí nghiệm có **trigger eligibility, đơn vị randomization, thời điểm assignment, control/treatment và quần thể mục tiêu** rõ ràng.
- [ ] Primary KPI đo **outcome giá trị cuối**, có cửa sổ đồng nhất; proxy funnel chỉ là secondary/diagnostic.
- [ ] Đã tính **MDE, power, cỡ mẫu/arm** theo đúng nơi random (A hay B), không nhầm account với click hoặc exposure.
- [ ] Có quy tắc **ITT, SRM, outcome maturity, guardrail và stopping/peeking** đã chốt trước.
- [ ] Không lọc người dựa trên **bước xảy ra sau randomization** để tuyên bố hiệu ứng nhân quả.
- [ ] Khi đọc kết quả, báo **estimate, CI, p-value nếu thích hợp, count, business value**, không chỉ “thắng/thua”.
- [ ] Guardrail an toàn có quyền **chặn rollout** kể cả primary KPI dương.
- [ ] Đã lưu **snapshot, truy vấn/mã, phiên bản KPI, giả định impact/q/cost, preregistration và QA** để tái lập.
- [ ] Quyết định cuối chỉ vượt khỏi phạm vi thử nghiệm khi có **lập luận về khả năng áp dụng và triển khai**, không coi thí nghiệm là phép chứng minh vĩnh viễn.

**Ghi nhớ:** Funnel giúp chỉ ra **nơi người dùng chưa đi tiếp**, nhưng **điểm rơi lớn nhất không tự là thử nghiệm tốt nhất**. Hãy chuyển mỗi điểm nghẽn thành **giả thuyết rõ cơ chế**, lượng hóa thay đổi đến **chỉ số cuối phễu**, ghi riêng **chứng cứ, giả định, chi phí và rủi ro**, rồi ưu tiên theo mục tiêu kinh doanh. Cuối cùng, A/B test có **đơn vị random đúng, mẫu số ITT, outcome đủ thời hạn, CI và guardrails** mới cho cơ sở tin cậy để quyết định triển khai. Đó là cách DATA_ANALYTICS biến quan sát chuyển đổi thành khuyến nghị cải thiện có thể kiểm chứng và chịu trách nhiệm.

