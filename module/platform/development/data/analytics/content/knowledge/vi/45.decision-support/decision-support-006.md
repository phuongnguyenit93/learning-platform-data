# Phân biệt dự báo điều sẽ xảy ra với tối ưu việc nên làm

> **Chương:** Hỗ trợ quyết định  
> **Học phần:** DATA_ANALYTICS — chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu. Dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ.  
> **Mục tiêu:** phân biệt *predictive analytics* (dự báo kết quả trong điều kiện cụ thể) với *prescriptive analytics* (chọn hành động dưới mục tiêu và ràng buộc); chuyển dự báo thành bài toán quyết định có hàm mất mát, chi phí cơ hội và điều kiện khả thi; nhận ra khi forecast tốt hơn nhưng hành động kém hơn; tính *realized cost*, *decision regret* và giá trị quyết định; làm việc với phân phối kịch bản thay vì chỉ dự báo điểm; phân biệt dự báo xác suất mua với tác động nhân quả của ưu đãi; có ví dụ số, Python, R, SQL, bài tập độc lập và checklist.

## 1. Hai câu hỏi khác nhau: “sẽ xảy ra gì?” và “nên làm gì?”

Một đội vận hành ứng dụng cần sắp ca cho nhóm xử lý yêu cầu. Một mô hình dự báo “khung giờ B sẽ có 12 yêu cầu”. Dự báo đó **không tự trả lời** nên bổ sung nhân sự cho B hay không. Còn cần biết:

- Nếu không bổ sung, đội xử lý được bao nhiêu yêu cầu?
- Nếu bổ sung, công suất tăng bao nhiêu và phát sinh chi phí gì?
- Thiếu công suất có chi phí lớn hơn dư công suất không?
- Tổng ngân sách/giới hạn nhân sự cho phép bổ sung tối đa bao nhiêu ca?
- Nhu cầu chỉ được ước lượng bằng một con số hay còn bất định?
- Hành động bổ sung nhân sự có làm thay đổi **nhu cầu được ghi nhận** hay không?

**Dự báo (prediction)** ước lượng một kết quả chưa biết. **Tối ưu quyết định (optimization)** chọn một hành động khả thi để đạt mục tiêu, có xét hậu quả và ràng buộc.

| Câu hỏi | Phân tích chủ yếu | Đầu ra | Đơn vị đo | Thất bại điển hình |
|:--|:--|:--|:--|:--|
| “Ngày mai có bao nhiêu ticket đến?” | Dự báo | `\hat D_t` hoặc phân phối `P(D_t\mid X_t)` | Số ticket | Sai số MAE/RMSE lớn. |
| “Nên phân thêm người ở khung nào?” | Tối ưu quyết định | Vector hành động `a_t` | Số ca bổ sung/khung | Chi phí thực tế hoặc SLA kém. |
| “Gửi ưu đãi cho khách nào?” | Tối ưu chính sách có tác động của hành động | Đối tượng nhận ưu đãi `a_i∈\{0,1\}` | Số khách được liên hệ | Gửi cho người vốn đã mua, tốn tiền. |
| “Thêm nhân sự có làm giảm trễ SLA không?” | Đánh giá tác động nhân quả | `E[Y(1)-Y(0)]` | Phút/SLA/cost | Đồng nhất tương quan và tác động. |

**Mệnh đề cốt lõi:** một mô hình có **MAE thấp hơn** chưa chắc tạo **quyết định có chi phí thấp hơn**. Ngược lại, một quyết định tốt trên một bộ dữ liệu nhỏ cũng chưa chứng minh mô hình dự báo tổng quát hóa tốt.

### 1.1. Ba lớp của một hệ thống hỗ trợ quyết định

```mermaid
flowchart TD
    A["Dữ liệu quá khứ và thông tin đã có tại thời điểm ra quyết định"] --> B["Dự báo: nhu cầu, rủi ro, xác suất, kịch bản"]
    B --> C["Mô hình quyết định: hành động, ràng buộc, chi phí, mục tiêu"]
    C --> D["Chọn phương án khả thi và trình bày trade-off"]
    D --> E["Triển khai hoặc thí điểm có kiểm soát"]
    E --> F["Đo kết quả, chi phí, tác động và kiểm sai lệch"]
    F --> A
```

Pipeline này **không bắt buộc** mọi bài toán phải dùng mô hình dự báo phức tạp. Nếu ràng buộc và chi phí đã rõ, một quy tắc đơn giản có thể hữu ích; nếu hành động thay đổi hành vi khách, cần thêm **mô hình nhân quả hoặc thử nghiệm** chứ không chỉ dự báo lịch sử.

### 1.2. Phạm vi bài

Tất cả dữ liệu dưới đây **giả định để học**, không phải kết quả của doanh nghiệp thật, không đại diện cho mức chi phí hoặc SLA đang áp dụng. Mục tiêu là:

1. Viết một **decision contract** và một **loss function** có đơn vị.
2. Dùng dự báo nhu cầu để **liệt kê/tối ưu** phương án phân ca dưới ràng buộc.
3. So **forecast accuracy** với **decision value/regret** trên cùng kết quả thực tế giả định.
4. Dùng **phân phối nhu cầu** khi loss phi tuyến, thay vì tự thay bất định bằng mean.
5. Phân biệt **propensity** với **uplift** khi hành động ảnh hưởng outcome.
6. Triển khai bằng **Python**, **base R**, **SQL/PostgreSQL**, kèm kiểm tính đúng và bài tập có lời giải.

## 2. Ký hiệu: từ dự báo có điều kiện đến chọn hành động

### 2.1. Một dự báo được điều kiện hóa bởi thông tin và chính sách nào?

Đặt:

- `X_t`: đặc trưng đã biết **trước** thời điểm quyết định.
- `D_t`: nhu cầu **yêu cầu đến** trong khung giờ t.
- `\hat D_t = E[D_t\mid X_t]`: dự báo điểm theo một mô hình phù hợp.
- `P(D_t\mid X_t)`: phân phối hoặc các kịch bản dự báo.
- `a_t`: hành động, ví dụ 0/1 có bổ sung ca.
- `c_t(a_t)`: công suất nếu chọn hành động.
- `L(a,D)`: chi phí khi chọn hành động a và nhu cầu thật D.
- `\mathcal A`: tập hành động khả thi, bao gồm ngân sách và giới hạn nguồn lực.

**Dự báo dưới chính sách hiện hành** có thể viết:

\[
\hat Y_{\pi_0}(x)=E[Y\mid X=x,\text{chính sách hiện hành }\pi_0].
\]

Trong khi bài toán quyết định thường là:

\[
\boxed{
a^*(x)\in\arg\min_{a\in\mathcal A(x)}
E[L(a,Y(a))\mid X=x].
}
\]

Nếu hành động **không ảnh hưởng nhu cầu đến** (ví dụ thêm người chỉ tăng công suất xử lý, không làm khách tạo thêm ticket trong cùng khoảng), có thể dùng nhu cầu ngoại sinh `D` và `L(a,D)`. Nếu hành động **làm đổi hành vi/outcome**, phải xét `Y(a)`: kết quả tiềm năng **dưới hành động a**, không tự lấy `Y` quan sát dưới chính sách cũ rồi tưởng là kết quả dưới chính sách mới.

### 2.2. Khi nào chỉ cần dự báo? Khi nào cần tối ưu?

| Tình huống | Đủ với dự báo? | Còn thiếu để ra quyết định |
|:--|:--|:--|
| Báo nhu cầu theo tuần cho quản lý | Có thể đủ để mô tả và chuẩn bị | Độ bất định, dữ liệu đến muộn, giả định thị trường. |
| Chọn phân ca theo các khung | **Chưa đủ** | Công suất, chi phí, budget, SLA, ràng buộc nhân sự. |
| Xếp ưu tiên ticket để kiểm thủ công | **Chưa đủ** | Giá trị hành động, chi phí nhầm lẫn, capacity reviewer. |
| Gửi coupon nhằm tăng mua mới | **Không** | Incremental conversion do coupon, chi phí, eligible/consent. |
| Điều chỉnh giá làm cầu thay đổi | **Không** | Demand response theo giá, elasticity/causal model, giới hạn thị trường. |

Không phải cứ có forecast tốt là có lời giải prescriptive. Việc **xác định loss và feasible set** thường có tác động lớn hơn việc giảm vài phần trăm sai số.

### 2.3. Dự báo chính xác và quyết định đúng dùng thước đo khác nhau

Với n target:

\[
\mathrm{MAE}=\frac1n\sum_t|D_t-\hat D_t|,
\quad
\mathrm{RMSE}=\sqrt{\frac1n\sum_t(D_t-\hat D_t)^2}.
\]

Những metric này đo **sai số kết quả**, chưa gắn với budget/cost.

Với chính sách ra quyết định `\pi`:

\[
\mathrm{RealizedCost}(\pi)
=L(\pi(X),D_{\mathrm{observed}}).
\]

Trong tình huống **có thể tính lại chi phí của mọi hành động từ cùng nhu cầu ngoại sinh**, ta có thể định nghĩa *regret biết trước hậu quả*:

\[
\mathrm{Regret}(\pi;D)
=L(\pi(X),D)
-\min_{a\in\mathcal A}L(a,D).
\]

`\mathrm{Regret}\ge0` theo định nghĩa nếu cùng tập hành động và cùng hàm loss. Tuy nhiên “hindsight optimum” sử dụng **actual đã biết sau sự kiện**, nên chỉ là **benchmark lý tưởng bất khả thi ở thời điểm ra quyết định**. Nếu hành động làm thay đổi demand/outcome, không thể tính counterfactual loss bằng cách giữ nguyên observed D cho mọi hành động.

## 3. Decision contract cho ví dụ phân ca hỗ trợ

### 3.1. Bối cảnh và mốc thời gian

Một trung tâm hỗ trợ cần quyết định **tối đa hai ca bổ sung** cho **bốn khung 2 giờ** trong ngày **23/11/2026**, theo `Asia/Ho_Chi_Minh`. Quyết định được khóa tại:

```text
Forecast origin và deadline ra quyết định:
  22/11/2026 18:00:00 +07:00

Ngày cần phục vụ:
  23/11/2026

Khung A: 08:00–10:00
Khung B: 10:00–12:00
Khung C: 13:00–15:00
Khung D: 15:00–17:00

Evaluation as-of:
  25/11/2026 00:00:00 +07:00
  (giả định nhu cầu đã được chốt, không đến muộn).
```

**Đơn vị quan sát** là một cặp `(ngày,khung)`, không phải mỗi sự kiện trạng thái ticket. `D_t` là **số yêu cầu đến đủ điều kiện**, được dedup theo quy tắc sản phẩm, **không** phải số ticket đã giải quyết: số ticket đã giải quyết phụ thuộc công suất và vì vậy thường là outcome **bị hành động tác động**.

### 3.2. Những giả định cố định cho bài học

| Tham số | Giá trị giả định | Đơn vị/ý nghĩa |
|:--|--:|:--|
| Công suất cơ sở mỗi khung | **6** | Ticket có thể xử lý trong 2 giờ. |
| Mỗi ca bổ sung tăng công suất | **4** | Ticket/khung. |
| Chọn tối đa mỗi khung | **1** | Ca bổ sung. |
| Tổng ca bổ sung | **≤2** | Ca trên bốn khung. |
| Chi phí ca bổ sung | **6** | Đơn vị chi phí quy ước/ca. |
| Phạt thiếu công suất | **5** | Đơn vị chi phí/ticket vượt công suất. |
| Phạt công suất dư | **1** | Đơn vị chi phí/ticket công suất chưa dùng. |
| Nguồn dữ liệu nhu cầu | **giả định đã hoàn chỉnh** | Incoming tickets, không phải resolved tickets. |
| Giới hạn phụ thuộc | **không có** | Ca A/B/C/D độc lập trong ví dụ, không có overlap. |

Chi phí **6 cho ca bổ sung** được coi là chi phí nguồn lực trực tiếp, còn **1 cho mỗi đơn vị công suất dư** là **chi phí cơ hội/giảm hiệu suất tách biệt**. Trong hệ thống thật phải tránh **đếm hai lần tiền lương hoặc chi phí idle time** nếu đã nằm trong đơn giá ca. Các con số ở đây là **đơn vị chi phí giả định**, **không phải VND** hoặc giá dịch vụ thật.

Giới hạn `≤2` khác `=2`: nếu ca bổ sung không giúp giảm loss, hệ thống có thể **không dùng hết ngân sách**. Cần lưu cả điều kiện tối thiểu nếu policy thật yêu cầu bố trí đủ người hoặc tối đa giờ làm.

### 3.3. Hàm công suất và hàm mất mát

Với `a_t∈\{0,1\}`:

\[
c_t(a_t)=6+4a_t.
\]

Loss cho toàn bộ bốn khung:

\[
\boxed{
L(a,D)=6\sum_{t\in\{A,B,C,D\}}a_t
+5\sum_t\max(D_t-c_t(a_t),0)
+\sum_t\max(c_t(a_t)-D_t,0)
}
\]

với:

\[
a_t\in\{0,1\},\qquad\sum_t a_t\le2.
\]

Ba thành phần lần lượt là **phí ca bổ sung**, **phạt thiếu công suất**, **chi phí cơ hội do công suất dư**. Tất cả có cùng đơn vị chi phí. Đây là một hàm **phi tuyến từng đoạn** do `max(\cdot,0)`, nhưng tập hành động nhỏ nên có thể liệt kê chính xác.

**Không nhầm**:

- `D-c>0`: nhu cầu vượt công suất → shortage.
- `c-D>0`: công suất dư → idle/overcapacity.
- Không thể vừa shortage vừa surplus **trong cùng một khung và cùng D**.
- Các chi phí là giả định riêng của ví dụ; nếu cần đánh giá SLA/tồn kho, phải hiệu chỉnh bằng chứng kinh doanh.

## 4. Hai mô hình dự báo và actual trên cùng bốn khung

### 4.1. Dữ liệu khóa trước khi tối ưu

Hai mô hình `F1` và `F2` được giả định đã phát hành forecast **trước** 22/11/2026 18:00+07, và **không nhìn actual ngày 23/11**. Chúng dự báo cùng một target là *incoming qualified tickets*:

| Khung | Forecast `F1` | Forecast `F2` | Actual sau chốt |
|:--|--:|--:|--:|
| **A** | **8** | **9** | **9** |
| **B** | **12** | **8** | **10** |
| **C** | **7** | **8** | **8** |
| **D** | **10** | **11** | **11** |

`F1=[8,12,7,10]`, `F2=[9,8,8,11]` và `D_{\text{actual}}=[9,10,8,11]`. Các dự báo này **do đề bài cung cấp** để minh họa lựa chọn; bài không tuyên bố đã huấn luyện một mô hình thật hoặc dự đoán chính xác các con số đó.

### 4.2. Theo MAE/RMSE, F2 tốt hơn

Quy ước error `e=D_{\text{actual}}-\hat D`.

```text
Actual         [ 9, 10,  8, 11]
F1             [ 8, 12,  7, 10]
Error F1       [ 1, -2,  1,  1]
Abs error F1   [ 1,  2,  1,  1]
Squared F1     [ 1,  4,  1,  1]

F2             [ 9,  8,  8, 11]
Error F2       [ 0,  2,  0,  0]
Abs error F2   [ 0,  2,  0,  0]
Squared F2     [ 0,  4,  0,  0]
```

\[
\mathrm{MAE}_{F1}
=\frac{1+2+1+1}{4}=\boxed{1,25},
\qquad
\mathrm{RMSE}_{F1}
=\sqrt{\frac7{4}}\approx\boxed{1,3229}.
\]

\[
\mathrm{MAE}_{F2}
=\frac{0+2+0+0}{4}=\boxed{0,50},
\qquad
\mathrm{RMSE}_{F2}
=\sqrt{\frac4{4}}=\boxed{1,00}.
\]

**F2 tốt hơn theo cả MAE và RMSE trên chính bốn khung này**. Thế nhưng chọn ca dựa trên F2 có thể kém hơn theo chi phí vận hành. Đây là phản ví dụ quan trọng của bài.

### 4.3. Loss của từng khung khi chưa/đã bổ sung người

Không chọn ca: `c=6`. Chọn ca: `c=10` và phí bổ sung `6`. Bảng dưới **dùng forecast như thể nhu cầu điểm chắc chắn** (*plug-in optimization*), chỉ để ra quyết định ở thời điểm hiện tại:

| Khung | `F1` demand | Loss **không** thêm ca | Loss **có** thêm ca | Lợi ích thêm ca |
|:--|--:|--:|--:|--:|
| A | 8 | `5×(8−6)=10` | `6+1×(10−8)=8` | **2** |
| B | 12 | `5×(12−6)=30` | `6+5×(12−10)=16` | **14** |
| C | 7 | `5×(7−6)=5` | `6+1×(10−7)=9` | **−4** |
| D | 10 | `5×(10−6)=20` | `6+0=6` | **14** |

Khi các khung độc lập và chỉ bị chặn **tổng tối đa hai ca**, chọn hai lợi ích dương lớn nhất cho `F1` là **B và D**.

```text
No extra shifts based on F1:
  10 + 30 + 5 + 20 = 65 cost units.

Choose shifts B,D:
  A: 10    (no shift)
  B: 16    (shift, capacity10 vs demand12)
  C:  5    (no shift)
  D:  6    (shift, capacity10 vs demand10)
  Total forecast loss = 10+16+5+6 = 37.
  Forecast loss reduction vs no shift = 65−37 = 28.
```

**Lợi ích biên của ca** được tính bằng chi phí cơ sở trừ chi phí khi thêm ca (bao gồm phí ca). Không chọn C vì thêm ca **làm loss tăng 4** ở forecast F1; không phải cứ có ngân sách là dùng hết.

## 5. Kết quả tối ưu khác nhau dù forecast F2 có MAE thấp hơn

### 5.1. Tối ưu bằng forecast F2

Đối với `F2=[9,8,8,11]`:

| Khung | `F2` demand | Loss không thêm ca | Loss có thêm ca | Lợi ích biên |
|:--|--:|--:|--:|--:|
| A | 9 | `5×3=15` | `6+1×1=7` | **8** |
| B | 8 | `5×2=10` | `6+1×2=8` | **2** |
| C | 8 | `5×2=10` | `6+1×2=8` | **2** |
| D | 11 | `5×5=25` | `6+5×1=11` | **14** |

Chọn hai ca bổ sung **A và D**, vì lợi ích `14` và `8` lớn nhất:

\[
L((1,0,0,1),\hat D^{F2})
=7+10+10+11
=\boxed{38}.
\]

Trong khi với `F1`, phương án tốt nhất là **B,D** và cost plug-in bằng **37**. **Không so trực tiếp 37 và 38 để nói model nào tốt hơn**, vì hai số dùng **hai dự báo đầu vào khác nhau**. Để đánh giá quyết định, phải chấm trên **cùng nhu cầu actual** hoặc một tập scenario chung.

### 5.2. Chấm hai phương án trên cùng nhu cầu thực tế giả định

Actual `D=[9,10,8,11]`, cùng cost contract và ràng buộc.

| Khung | Actual | Quyết định từ F1: **B,D** | Loss thực tế F1 | Quyết định từ F2: **A,D** | Loss thực tế F2 |
|:--|--:|:--|--:|:--|--:|
| A | 9 | Không thêm, cap6 | **15** | Thêm, cap10 | **7** |
| B | 10 | Thêm, cap10 | **6** | Không thêm, cap6 | **20** |
| C | 8 | Không thêm, cap6 | **10** | Không thêm, cap6 | **10** |
| D | 11 | Thêm, cap10 | **11** | Thêm, cap10 | **11** |
| **Tổng** | | | **42** | | **48** |

Lưu ý các ô “thêm ca” đã gồm **phí 6** cho ca. Tính:

```text
F1 → chọn B,D:
  A shortage3 ×5 = 15.
  B exact capacity10 + shift cost6 = 6.
  C shortage2 ×5 = 10.
  D shortage1 ×5 + shift cost6 = 11.
  Realized total = 42.

F2 → chọn A,D:
  A idle1 ×1 + shift cost6 = 7.
  B shortage4 ×5 = 20.
  C shortage2 ×5 = 10.
  D shortage1 ×5 + shift cost6 = 11.
  Realized total = 48.
```

**Kết luận trên ví dụ giả định:** dù `MAE_{F2}=0,50 < MAE_{F1}=1,25`, quyết định dựa trên F2 tốn **48** đơn vị chi phí, nhiều hơn **6** so với quyết định dựa trên F1 (**42**). Lỗi `F2` ở đúng **khung B**, nơi lựa chọn ca tạo thay đổi chi phí đáng kể; các dự báo gần hoàn hảo ở A/C/D không bù được mất mát do không bổ sung B.

### 5.3. Tính hindsight optimum và regret

Nếu được biết actual `[9,10,8,11]` **trước khi quyết định** (điều không thể ở thời điểm forecast origin), lợi ích của ca bổ sung là:

| Khung | Không thêm ca | Có thêm ca | Tiết kiệm nếu bổ sung |
|:--|--:|--:|--:|
| A | 15 | 7 | **8** |
| B | 20 | 6 | **14** |
| C | 10 | 8 | **2** |
| D | 25 | 11 | **14** |

Tổng loss khi không thêm ca là:

\[
15+20+10+25=\boxed{70}.
\]

Chọn **B,D** tiết kiệm `14+14=28` nên hindsight minimum là:

\[
L_{\mathrm{oracle}}=70-28=\boxed{42}.
\]

Đặt:

\[
\mathrm{Regret}(a)
=L(a,D_{\mathrm{actual}})-L_{\mathrm{oracle}}.
\]

Khi đó:

| Chính sách | Quyết định | Realized loss | Regret so với hindsight |
|:--|:--|--:|--:|
| **Không thêm ca** | ∅ | **70** | **28** |
| **F1 → tối ưu** | **B,D** | **42** | **0** |
| **F2 → tối ưu** | **A,D** | **48** | **6** |

**Regret F1=0 chỉ là trùng phương án hindsight trên đúng một ngày giả định**; không có nghĩa model F1 luôn tối ưu hoặc có thể nhìn tương lai. Hindsight là benchmark diễn giải, không phải quyết định có thể triển khai tại thời điểm 22/11.

### 5.4. Vì sao các trường hợp gần ranh giới ra quyết định đặc biệt quan trọng?

Trong ví dụ này, ràng buộc **chỉ hai ca** làm các khung phải “tranh” nguồn lực. Dự báo sai một ít ở khung **B** có thể khiến chính sách chuyển ca sang A, dù lỗi MAE tổng giảm. Do đó, khi đánh giá mô hình đầu vào cho optimization:

- Kiểm **sai số ở các ranh giới quyết định**, nơi ranking nguồn lực có thể đảo;
- Báo **regret/cost**, không chỉ MAE;
- Phân tầng theo capacity/constraint binding, không gộp tất cả ngày dễ;
- Kiểm độ ổn định quyết định khi forecast thay đổi nhỏ;
- Đưa business loss và ràng buộc vào **đánh giá validation** của mô hình.

**Một ví dụ phản chứng không cho phép bỏ MAE/RMSE.** Những metric dự báo vẫn quan trọng để kiểm calibration, drift và chất lượng input; chúng chỉ **không đầy đủ** cho bài toán chọn hành động.

## 6. Từ dự báo điểm sang tối ưu dưới bất định

### 6.1. Dự báo điểm là một bản tóm tắt, không phải phân phối đầy đủ

Hai khung có cùng dự báo trung bình **10 ticket** nhưng độ dao động rất khác nhau:

- Khung ổn định: gần như luôn 10 ticket.
- Khung biến động: 50% có 0, 50% có 20 ticket.

Nếu chi phí thiếu công suất lớn hơn dư công suất, hai khung có **quyết định phân ca khác nhau**, dù `E[D]=10`. Khi `L` có các điểm gấp khúc (`\max(D-c,0)`), thông thường:

\[
E[L(a,D)]\ne L(a,E[D]).
\]

Vì vậy nên dùng **dự báo kịch bản/phân phối** cho quyết định có chi phí bất đối xứng hoặc constraints nhạy với tail, thay vì chỉ lấy một điểm `\hat D` rồi “điền vào bảng tối ưu”.

### 6.2. Bộ ba kịch bản giả định cho đúng bốn khung A–D

Đây là **một thí nghiệm suy nghĩ riêng** về bất định, dùng cùng quy tắc công suất/chi phí ở mục 3. Không tuyên bố các xác suất do mô hình F1/F2 sinh ra hoặc đã được calibration:

| Kịch bản | Xác suất *giả định* | Nhu cầu `[A,B,C,D]` |
|:--|--:|:--|
| **L — thấp** | **0,20** | **[7, 8, 6, 8]** |
| **M — trung** | **0,50** | **[9, 10, 8, 11]** |
| **H — cao** | **0,30** | **[11, 13, 10, 14]** |
| **Tổng** | **1,00** | |

Các kịch bản là **joint scenarios**: nhu cầu A/B/C/D trong cùng kịch bản có thể cùng chịu cú sốc chung. Không thể tự nhân bốn phân phối biên như chúng độc lập nếu thực tế có ngày lễ/sự cố ảnh hưởng mọi khung.

Nếu chưa biết kịch bản nào xảy ra, một phương án `a` được chọn trước theo:

\[
\boxed{
a^*=\arg\min_{a\in\mathcal A}
\sum_{s\in\{L,M,H\}}p_sL(a,D^{(s)}).
}
\]

### 6.3. So ba phương án bằng kỳ vọng chi phí

Với ∅ là không bổ sung, `BD` và `AD` là hai lựa chọn đã gặp:

| Quyết định | Loss L | Loss M | Loss H | Expected loss |
|:--|--:|--:|--:|--:|
| **∅** | 49 | 94 | 144 | **100,0** |
| **BD** | 21 | 42 | 92 | **52,8** |
| **AD** | 27 | 48 | 92 | **57,0** |

Tính cụ thể:

\[
E[L(BD,D)]
=0,2\times21+0,5\times42+0,3\times92
=4,2+21+27,6
=\boxed{52,8}.
\]

\[
E[L(AD,D)]
=0,2\times27+0,5\times48+0,3\times92
=5,4+24+27,6
=\boxed{57,0}.
\]

Trong toàn bộ **11 phương án khả thi** (chọn 0, 1 hoặc 2 trong 4 khung), `BD` cũng có **expected loss nhỏ nhất 52,8** theo đúng ba kịch bản này. Không đủ dữ liệu để khẳng định đó là chính sách tối ưu trong mọi giai đoạn; đây chỉ là nghiệm của **một phân phối giả định**.

### 6.4. Vì sao cost tại mean không bằng expected cost?

Nhu cầu trung bình theo kịch bản:

\[
E[D]=[9,2;\ 10,5;\ 8,2;\ 11,3].
\]

Nếu chọn `BD` rồi thế mean vào loss:

```text
Capacity BD = [6,10,6,10].
Shift cost = 12.

Using mean demand:
  A shortage 3,2  → 16,0.
  B shortage 0,5  →  2,5.
  C shortage 2,2  → 11,0.
  D shortage 1,3  →  6,5.

L(BD, E[D]) = 12+16+2,5+11+6,5 = 48,0.

But E[L(BD,D)] = 52,8.
```

Chênh **4,8** đơn vị chi phí chỉ từ việc thay cả **phân phối** bằng **mean**, dù cùng một hành động `BD`. Hệ quả có thể lớn hơn nếu distribution rất lệch hoặc có tail hiếm nhưng chi phí nghiêm trọng.

### 6.5. Một ví dụ nhỏ mà tối ưu bằng mean chọn sai hành động

**Độc lập với bộ bốn khung A–D**, giả sử một queue duy nhất có:

- Công suất cơ sở **5**, bổ sung thành **10**.
- Phí ca bổ sung **6**.
- Phạt thiếu **5** mỗi đơn vị; phạt dư **1** mỗi đơn vị.
- Nhu cầu: `D=0` với xác suất 0,5, `D=10` với xác suất 0,5.
- `E[D]=5`.

Nếu thay nhu cầu bằng **mean=5**:

```text
Không thêm: capacity5, cost L(5,5)=0.
Có thêm: capacity10, cost L(10,5)=6+5=11.
→ Plug-in tối ưu: KHÔNG thêm.
```

Nhưng theo phân phối:

```text
Không thêm:
  D=0: idle5 → cost5.
  D=10: shortage5 → cost25.
  Expected = 0,5×5 + 0,5×25 = 15.

Có thêm:
  D=0: shift6 + idle10 → cost16.
  D=10: shift6 + no shortage → cost6.
  Expected = 0,5×16 + 0,5×6 = 11.

→ Stochastic tối ưu: CÓ thêm.
```

**Cùng mean=5 nhưng hai phương pháp chọn hai hành động khác nhau.** Điểm khác nằm ở chi phí bất đối xứng và độ biến động, không phải lỗi phép tính mean. Trong thực tế phải xây được phân phối dự báo có calibration đủ tin cậy, không tự bịa hai kịch bản chỉ để ủng hộ một hành động.

## 7. Giá trị thông tin, regret và giới hạn của “oracle”

### 7.1. Bốn khái niệm dễ nhầm

| Thuật ngữ | Định nghĩa | Thường dùng khi |
|:--|:--|:--|
| **Predictive accuracy** | Sai lệch `\hat D` so actual `D`. | Kiểm chất lượng model đầu vào. |
| **Decision loss** | `L(\pi(X),D)` trên outcome phù hợp. | So các lựa chọn theo cùng cost. |
| **Hindsight regret** | Loss của chính sách trừ loss tốt nhất nếu **biết trước D**. | Benchmark lý tưởng, đánh giá chính sách khi D ngoại sinh. |
| **Value of information** | Mức giảm expected loss khi có thêm thông tin hợp lệ. | Xem có nên đầu tư forecast/data mới. |

Không gọi **42−70=−28** là “regret âm”; trong bài đây là **tiết kiệm 28 so baseline không thêm**, còn regret của `BD` so với oracle bằng 0.

### 7.2. Giá trị hoàn hảo của thông tin (EVPI)

Trong bài toán stochastic khi quyết định **một lần trước khi biết kịch bản**, viết:

\[
\mathrm{EVPI}
=\min_a E[L(a,D)]
-E[\min_a L(a,D)]\ge0.
\]

Nó đo **giá trị tối đa của việc biết trước kịch bản hoàn hảo**, không phải lợi nhuận chắc thu được khi mua một model dự báo khác.

Với ba kịch bản ở mục 6:

- Nếu biết trước L, có thể không dùng hết hai ca nếu không mang lại lợi ích; phải **tối ưu lại trên tập phương án đầy đủ**.
- Nếu biết trước M/H, lựa chọn có thể khác hoặc trùng chính sách `BD`.
- Giá trị thông tin phụ thuộc **toàn bộ kịch bản/chi phí/ràng buộc**, không chỉ vào MAE.

Một forecast thực tế **không hoàn hảo**, nên giá trị kỳ vọng của nó (EVSI hoặc value of predictive information) thường nhỏ hơn hoặc bằng EVPI, với điều kiện thông tin mới chỉ bổ sung dữ kiện và quyết định được tối ưu nhất quán. Cần tính bằng mô phỏng kịch bản hoặc thí điểm với **quy tắc ra quyết định** rõ, không lấy `MAE cải thiện × số giao dịch` tùy tiện.

### 7.3. Một decision regret không đánh giá toàn bộ độ tin cậy

Trong một ngày giả định, `F1` có regret 0. Tuy nhiên:

- Cùng model có thể sai lựa chọn trên ngày khác;
- Cùng dự báo có thể bị biến đổi chính sách phân ca/giá công khác làm lựa chọn đổi;
- Các khung có thể phụ thuộc nhân sự, ca có thể chuyển liên tiếp, nhân viên cần nghỉ;
- Actual demand có thể chịu ảnh hưởng của chương trình ưu đãi hoặc trải nghiệm chờ;
- Rủi ro cực đoan cần guardrail chứ không chỉ expected loss.

Đánh giá đúng phải **backtest trên nhiều ngày/decision origins** và báo **mean cost, tail cost, SLA breaches, decision regret, confidence intervals** khi có thể xác định counterfactual hợp lệ.

## 8. Bài toán khác: dự báo xác suất mua không bằng tác động của ưu đãi

### 8.1. Vì sao chọn khách có xác suất mua cao có thể lãng phí ngân sách?

Giả sử ứng dụng có **bốn khách** và chỉ có ngân sách gửi **tối đa hai ưu đãi**, phí gửi/triển khai **8 đơn vị chi phí/khách**, bất kể khách có mua hay không. Nếu khách **mua tăng thêm** nhờ ưu đãi, lợi nhuận đóng góp **100 đơn vị/một lượt mua tăng thêm** (giả định cùng margin).

Ta giả sử **đã có một nghiên cứu ngẫu nhiên đủ tốt** để ước lượng xác suất mua **dưới cả hai hành động** cho từng phân khúc/khách; đây là **số giả định**, không phải kết quả causal đã được chứng minh ngoài đời:

| Khách | `P(mua\mid do(A=0),X)` | `P(mua\mid do(A=1),X)` | **Uplift** `\Delta p` |
|:--|--:|--:|--:|
| **U1** | **0,80** | **0,82** | **+0,02** |
| **U2** | **0,20** | **0,40** | **+0,20** |
| **U3** | **0,50** | **0,55** | **+0,05** |
| **U4** | **0,10** | **0,30** | **+0,20** |

U1 có xác suất mua **khi được gửi ưu đãi** cao nhất, nhưng phần tăng thêm chỉ **2 điểm phần trăm**. U4 có xác suất mua sau ưu đãi thấp hơn U1 nhưng tăng thêm **20 điểm phần trăm**.

### 8.2. Hàm giá trị tăng thêm ròng của một ưu đãi

Nếu mỗi ưu đãi có chi phí cố định 8 và margin trên **giao dịch tăng thêm** là 100:

\[
\mathrm{IncrementalNetValue}_i
=100\big(P(Y_i(1)=1)-P(Y_i(0)=1)\big)-8.
\]

| Khách | Uplift | Expected incremental margin | Phí ưu đãi | Net value kỳ vọng |
|:--|--:|--:|--:|--:|
| U1 | 0,02 | 2 | 8 | **−6** |
| U2 | 0,20 | 20 | 8 | **+12** |
| U3 | 0,05 | 5 | 8 | **−3** |
| U4 | 0,20 | 20 | 8 | **+12** |

Với ngân sách **tối đa 2 khách**, chọn **U2 và U4**:

\[
\mathrm{ExpectedNetValue} = 12+12=\boxed{24}.
\]

Nếu chọn **hai khách có xác suất mua sau ưu đãi cao nhất** (U1=0,82; U3=0,55):

\[
(-6)+(-3)=\boxed{-9}.
\]

**Chênh giá trị kỳ vọng theo giả định là 33 đơn vị**, không phải doanh thu thực tế và không chứng minh chắc một khách cụ thể sẽ mua. Nếu tối đa hai khách nhưng không bắt buộc dùng hết quota, **không nên gửi** U1/U3 khi net value âm theo đúng hàm mục tiêu.

### 8.3. Forecast xác suất dưới chính sách cũ không phải causal uplift

Một model có thể dự báo:

\[
\hat p(x)=P(Y=1\mid X=x,A=1),
\]

trong dữ liệu lịch sử **đã chọn lọc ai được nhận ưu đãi**. Nhưng điều này không mặc nhiên là:

\[
P(Y(1)=1\mid X=x),
\]

và càng không cho:

\[
\Delta(x)=E[Y(1)-Y(0)\mid X=x].
\]

Nếu nhóm marketing chỉ gửi ưu đãi cho người có khả năng mua cao, `A` và `Y` bị **confounding**. Để ước lượng uplift, có thể dùng **thử nghiệm ngẫu nhiên có đối chứng** hoặc phương pháp nhân quả quan sát với giả định được kiểm tra (exchangeability, positivity, nhất quán, đo confounders); không chỉ fit một classifier thường rồi trừ hai điểm dự báo tùy ý.

### 8.4. Một quyết định cần thêm fairness, consent và guardrails

Ngay cả khi ước lượng uplift và cost đúng, chính sách phải tôn trọng:

- Khách đã **opt-out** hoặc không đủ điều kiện liên hệ;
- Không phân phối lợi ích gây bất công ngoài chủ đích hoặc vi phạm policy;
- Tần suất liên hệ, ngân sách, giới hạn kênh;
- Giá trị dài hạn như refund/complaints/retention, không chỉ đơn hàng tức thì;
- Spillover: khách cùng nhóm có thể ảnh hưởng lẫn nhau;
- Chi phí hủy/gian lận hoặc tác dụng ngược của ưu đãi.

Đây là bài toán **chọn hành động theo hiệu ứng tăng thêm có điều kiện**, không phải bài toán dự báo ai có nhiều khả năng mua nhất.

## 9. Khi hành động thay đổi kết quả: điểm giới hạn của mô hình quyết định đơn giản

### 9.1. Nhu cầu ngoại sinh là một giả định mạnh

Ví dụ phân ca giả định `D` là **số yêu cầu đến** và không bị đổi bởi việc thêm nhân viên trong bốn khung. Nếu thay `D` bằng số ticket **được giải quyết**, chính sách thêm nhân sự thường làm `D` đo được tăng. Khi đó:

\[
D_{\mathrm{resolved}}(a=1)
\ne D_{\mathrm{resolved}}(a=0)
\]

và việc “giữ nguyên actual” để so lịch A,D với B,D có thể không hợp lệ. Thậm chí số ticket đến cũng có thể đổi theo chất lượng phục vụ hoặc thời gian chờ nếu khách bỏ cuộc/đổi kênh, nhất là ở horizon dài.

**Phải nói rõ:** bảng regret ở mục 5 chỉ có ý nghĩa như một **cost-model replay dưới giả định incoming demand ngoại sinh, cost deterministic và công suất không ảnh hưởng demand**.

### 9.2. Đánh giá chính sách từ dữ liệu quan sát đòi hỏi phản thực

Sau triển khai, ta chỉ thấy **outcome dưới hành động thật đã làm**. Với cùng ngày, không thể đồng thời quan sát hai kịch bản “đã thêm người ở B” và “không thêm ở B”. Vì vậy:

- **Replay deterministic** phù hợp khi chi phí thay thế có thể suy từ actual **không bị ảnh hưởng bởi hành động** và luật công suất đã được kiểm chứng.
- **Mô phỏng/simulator** có thể ước lượng kết quả của quyết định khác nếu mô phỏng đã được hiệu chỉnh và kiểm.
- **A/B hoặc random rollout** có thể đo tác động của chính sách nếu các rủi ro vận hành cho phép.
- **Off-policy evaluation** có thể dùng logging propensity, IPS/doubly robust trong điều kiện hành động có xác suất quan sát dương, đồng nhất outcome và những giả định nhân quả liên quan; không “suy” từ chỉ một chính sách không có exploration.

Không nên dùng forecast accuracy trên dữ liệu do chính policy cũ tạo ra rồi tuyên bố policy mới sẽ tạo cùng phân phối outcome.

### 9.3. Phân biệt model risk và decision risk

| Rủi ro | Ví dụ | Kiểm soát |
|:--|:--|:--|
| **Forecast risk** | Model dự báo nhu cầu thấp ở ngày cao điểm. | Backtest, calibration, uncertainty, drift. |
| **Optimization risk** | Ràng buộc nhân sự không đúng; quên thời gian nghỉ. | Feasibility audit, test ràng buộc, solver checks. |
| **Cost-model risk** | Phí ca/penalty không phản ánh chi phí thực. | Phỏng vấn nghiệp vụ, sensitivity, đối soát kế toán. |
| **Causal risk** | Ưu đãi thay đổi chính tỷ lệ mua được forecast. | Uplift/experiment và kiểm confounding. |
| **Data risk** | Dùng ticket đã giải quyết thay incoming, actual chưa mature. | Data contract, as-of snapshot, QA. |
| **Execution risk** | Chọn ca hợp lệ nhưng không có nhân sự thật. | Staffing constraints, human override, audit. |
| **Fairness/safety risk** | Tối ưu cost gây SLA xấu ở nhóm khách dễ tổn thương. | Per-segment guardrails và policy. |

Một quyết định có thể sai dù solver tối ưu **chính xác** hàm mục tiêu được cung cấp. Kỹ thuật đúng không cứu được **mục tiêu/ràng buộc/đầu vào sai**.

## 10. Viết bài toán tối ưu có thể kiểm bằng tay hoặc solver

### 10.1. Từ mô tả nghiệp vụ sang toán học

Với bốn khung `T=\{A,B,C,D\}`, chọn `a_t∈\{0,1\}` là số ca bổ sung trong khung t; giới hạn `\sum_ta_t≤2`. Để sử dụng solver tuyến tính nguyên hỗn hợp, đặt thêm:

- `u_t≥0`: số ticket **vượt công suất** trong khung t;
- `v_t≥0`: số đơn vị **công suất dư** trong khung t.

Một mô hình **mixed-integer linear programming (MILP)** dùng dự báo điểm `\hat D_t`:

\[
\begin{aligned}
\min_{a,u,v}\quad
&6\sum_ta_t+5\sum_tu_t+\sum_tv_t\\
\text{s.t.}\quad
&u_t\ge\hat D_t-(6+4a_t),&&\forall t,\\
&v_t\ge(6+4a_t)-\hat D_t,&&\forall t,\\
&u_t,v_t\ge0, &&\forall t,\\
&\sum_ta_t\le2,\\
&a_t\in\{0,1\},&&\forall t.
\end{aligned}
\]

Vì hệ số của `u` và `v` đều **dương**, nghiệm tối ưu sẽ làm chúng bằng phần dương thực tương ứng; không cần ép đẳng thức bằng biến phụ và big-M trong mô hình này.

**Tính khả thi:** việc chọn ca có thể cần thêm ràng buộc không trùng nhân viên, nghỉ giữa ca, kỹ năng, công bằng theo nhóm, địa điểm hoặc an toàn. Nếu chưa mô hình hóa những ràng buộc ấy, nghiệm MILP chỉ là tối ưu **trong mô hình đơn giản**, không phải lịch phân ca có thể triển khai.

### 10.2. Stochastic optimization với biến quyết định chung

Khi có các kịch bản `s` và xác suất `p_s`, một lịch phân ca được khóa **trước khi biết kịch bản**:

\[
\begin{aligned}
\min_{a,u_s,v_s}\quad
&6\sum_ta_t
+\sum_sp_s\left(5\sum_tu_{ts}+\sum_tv_{ts}\right),\\
\text{s.t.}\quad
&u_{ts}\ge D_{ts}-(6+4a_t),\\
&v_{ts}\ge (6+4a_t)-D_{ts},\\
&u_{ts},v_{ts}\ge0,\quad\sum_ta_t\le2,\quad a_t\in\{0,1\}.
\end{aligned}
\]

**Điều kiện không biết trước kịch bản (*nonanticipativity*):** `a_t` phải **giống nhau** trong mọi scenario nếu ca được lên lịch ngay từ 22/11. Không được để solver chọn `a^{(L)}` khi L xảy ra và `a^{(H)}` khi H xảy ra, rồi báo expected cost của một hệ thống vốn **không được phép biết trước tương lai**.

Nếu trong thực tế có quyền **điều chỉnh ca sau khi thấy phần nhu cầu đầu ngày**, bài toán trở thành **multi-stage/sequential decision**, có thể dùng biến quyết định theo từng forecast origin, thông tin quan sát và ràng buộc điều chỉnh. Không trộn nó với bài một giai đoạn rồi so chi phí trực tiếp.

### 10.3. Liệt kê phương án để kiểm logic solver

Số cách chọn tối đa hai khung từ bốn:

\[
\binom40+\binom41+\binom42
=1+4+6
=\boxed{11}.
\]

Với 11 phương án, có thể **liệt kê chính xác**, rất phù hợp dạy phân biệt forecast và decision. Khi số nhân viên, kỹ năng, khung và địa điểm tăng, tổ hợp có thể bùng nổ; khi đó dùng MILP/constraint programming/heuristic phù hợp, nhưng vẫn cần **bộ test nhỏ** có đáp án liệt kê để kiểm solver.

### 10.4. Bảng kiểm toàn bộ 11 phương án trên forecast/actual

Các loss trong bảng sau đều sử dụng **cùng hàm `L` ở mục 3**, với chi phí ca bổ sung tính **một lần**:

| Phương án | Số ca | `L(a,\hat D^{F1})` | `L(a,\hat D^{F2})` | `L(a,D_{\rm actual})` |
|:--|--:|--:|--:|--:|
| ∅ | 0 | **65** | **60** | **70** |
| A | 1 | 63 | 52 | 62 |
| B | 1 | 51 | 58 | 56 |
| C | 1 | 69 | 58 | 68 |
| D | 1 | 51 | 46 | 56 |
| AB | 2 | 49 | 50 | 48 |
| AC | 2 | 67 | 50 | 60 |
| AD | 2 | 49 | **38** | 48 |
| BC | 2 | 55 | 56 | 54 |
| **BD** | **2** | **37** | 44 | **42** |
| CD | 2 | 55 | 44 | 54 |

Các hàng này là **11 phương án khả thi** duy nhất theo contract. Check:

```text
min Forecast-F1 loss = 37 at BD.
min Forecast-F2 loss = 38 at AD.
min Realized hindsight loss = 42 at BD.

Regret using F1 policy = 42−42 = 0.
Regret using F2 policy = 48−42 = 6.
```

**Không được** chọn min ở cột `L(a,D_{\rm actual})` rồi triển khai như thể ngày 22/11 đã biết actual; đó là oracle. Nhưng sau sự kiện, bảng oracle giúp kiểm **regret** khi giả định demand ngoại sinh và công suất deterministic hợp lệ.

## 11. Python tự chứa: tối ưu phân ca, so MAE và chấm regret

Ví dụ sau sử dụng **Python 3, NumPy, pandas** và thư viện chuẩn `itertools`; không cần solver thương mại. Đây là code **để học viên chạy trong môi trường của mình**, không phải mã đã thực thi/QA khi viết bài.

### 11.1. Tạo dữ liệu và định nghĩa loss có kiểm đơn vị

```python
from itertools import combinations
from math import isclose, sqrt

import numpy as np
import pandas as pd

SLOTS = ("A", "B", "C", "D")
MAX_EXTRA_SHIFTS = 2
BASE_CAPACITY = 6.0
EXTRA_CAPACITY = 4.0
SHIFT_COST = 6.0
SHORTAGE_COST = 5.0
IDLE_OPPORTUNITY_COST = 1.0

forecast_f1 = np.array([8, 12, 7, 10], dtype=float)
forecast_f2 = np.array([9, 8, 8, 11], dtype=float)
observed_demand = np.array([9, 10, 8, 11], dtype=float)

slots_df = pd.DataFrame({
    "slot": SLOTS,
    "forecast_F1": forecast_f1,
    "forecast_F2": forecast_f2,
    "actual": observed_demand,
})
assert len(slots_df) == 4
assert slots_df["slot"].is_unique
assert (slots_df[["forecast_F1","forecast_F2","actual"]] >= 0).all().all()

def checked_demand(d):
    d = np.asarray(d, dtype=float)
    if d.shape != (4,):
        raise ValueError("Expected four slot demands")
    if not np.isfinite(d).all() or np.any(d < 0):
        raise ValueError("Demands must be finite/nonnegative")
    return d

def checked_action(action):
    raw = np.asarray(action)
    if raw.shape != (4,):
        raise ValueError("One decision per slot")
    # Kiểm raw TRƯỚC khi ép kiểu: 0.5 không được
    # lặng lẽ đổi thành 0 rồi trở thành action hợp lệ.
    if not np.isin(raw, [0, 1]).all():
        raise ValueError("Binary staffing action required")
    a = raw.astype(int)
    if int(a.sum()) > MAX_EXTRA_SHIFTS:
        raise ValueError("At most two extra shifts")
    return a

def decision_cost(demand, action):
    d = checked_demand(demand)
    a = checked_action(action)
    cap = BASE_CAPACITY + EXTRA_CAPACITY * a
    shortage = np.maximum(d - cap, 0.0)
    idle = np.maximum(cap - d, 0.0)
    total = (
        SHIFT_COST * a.sum()
        + SHORTAGE_COST * shortage.sum()
        + IDLE_OPPORTUNITY_COST * idle.sum()
    )
    return float(total)

assert decision_cost(observed_demand, [0,0,0,0]) == 70
assert decision_cost(observed_demand, [0,1,0,1]) == 42
assert decision_cost(observed_demand, [1,0,0,1]) == 48
```

**Chỉ có 4 khung**, nên kiểm `shape==(4,)` và binary action đủ để tránh truyền sai cột hoặc quên một khung. Trong production phải bổ sung **đơn vị thời gian, thông số capacity theo nhân viên, rule phiên bản và kiểm conflict lịch**.

### 11.2. Liệt kê tất cả hành động khả thi

```python
def feasible_actions():
    """Yield name, binary action vector for <=2 extra shifts."""
    for k in range(MAX_EXTRA_SHIFTS + 1):
        for selected in combinations(range(len(SLOTS)), k):
            action = np.zeros(len(SLOTS), dtype=int)
            for j in selected:
                action[j] = 1
            name = "".join(SLOTS[j] for j in selected) or "NONE"
            yield name, action

actions = list(feasible_actions())
assert len(actions) == 11
assert len({name for name,_ in actions}) == 11
assert all(a.sum() <= 2 for _,a in actions)

rows = []
for name, action in actions:
    rows.append({
        "shifts": name,
        "n_shifts": int(action.sum()),
        "cost_if_F1": decision_cost(forecast_f1, action),
        "cost_if_F2": decision_cost(forecast_f2, action),
        "cost_realized": decision_cost(observed_demand, action),
    })
decision_table = pd.DataFrame(rows)

def best_row(table, cost_col):
    # Mở rộng được: tie-break ưu tiên ít ca, tên ổn định.
    return table.sort_values(
        [cost_col, "n_shifts", "shifts"],
        ascending=[True,True,True]
    ).iloc[0]

best_f1 = best_row(decision_table, "cost_if_F1")
best_f2 = best_row(decision_table, "cost_if_F2")
best_oracle = best_row(decision_table, "cost_realized")

assert best_f1["shifts"] == "BD"
assert best_f1["cost_if_F1"] == 37
assert best_f2["shifts"] == "AD"
assert best_f2["cost_if_F2"] == 38
assert best_oracle["shifts"] == "BD"
assert best_oracle["cost_realized"] == 42

print(decision_table.sort_values(
    ["n_shifts","shifts"]
).to_string(index=False))
```

**Đây là bài toán tối ưu đúng theo mô hình định nghĩa**, không chỉ một heuristic chọn hai khung lớn nhất. Khi ca bổ sung có năng suất/chi phí khác nhau hoặc ca chồng nhau, việc xếp theo demand lớn nhất **không bảo đảm tối ưu**. Ngay trong bài này, phải xếp theo **mức giảm loss biên** chứ không theo số ticket dự báo đơn thuần.

### 11.3. Tách forecast accuracy khỏi decision quality

```python
def mae(y,p):
    y,p = checked_demand(y),checked_demand(p)
    return float(np.mean(np.abs(y-p)))

def rmse(y,p):
    y,p = checked_demand(y),checked_demand(p)
    return float(np.sqrt(np.mean(np.square(y-p))))

assert isclose(mae(observed_demand, forecast_f1),1.25)
assert isclose(mae(observed_demand, forecast_f2),0.5)
assert isclose(rmse(observed_demand,forecast_f1),sqrt(7/4))
assert isclose(rmse(observed_demand,forecast_f2),1.0)

action_map = {name:a for name,a in actions}
actual_oracle_loss = decision_cost(
    observed_demand, action_map["BD"]
)
realized_f1 = decision_cost(
    observed_demand, action_map[best_f1["shifts"]]
)
realized_f2 = decision_cost(
    observed_demand, action_map[best_f2["shifts"]]
)

assert realized_f1 == 42
assert realized_f2 == 48
assert actual_oracle_loss == 42

regret_f1 = realized_f1 - actual_oracle_loss
regret_f2 = realized_f2 - actual_oracle_loss
assert regret_f1 == 0
assert regret_f2 == 6

summary = pd.DataFrame([
    {
        "model":"F1", "MAE":mae(observed_demand,forecast_f1),
        "RMSE":rmse(observed_demand,forecast_f1),
        "selected_shifts":best_f1["shifts"],
        "realized_cost":realized_f1,
        "hindsight_regret":regret_f1
    },
    {
        "model":"F2", "MAE":mae(observed_demand,forecast_f2),
        "RMSE":rmse(observed_demand,forecast_f2),
        "selected_shifts":best_f2["shifts"],
        "realized_cost":realized_f2,
        "hindsight_regret":regret_f2
    },
])
assert summary.loc[0,"MAE"] > summary.loc[1,"MAE"]
assert summary.loc[0,"realized_cost"] < summary.loc[1,"realized_cost"]
print(summary.to_string(index=False))
```

**Chính sách chọn ca** là một bước quyết định **được cố định bởi công thức**, không phải chính sách được tune theo actual rồi báo lại là performance forecast. Bảng regret chỉ hợp lệ nếu giả định nhu cầu đến **ngoại sinh** và chi phí/phương án giả định đúng.

### 11.4. Kiểm thử những trường hợp biên

```python
# Mọi quyết định phải khả thi.
for name, a in actions:
    assert len(a) == 4 and a.sum() <= 2
    assert np.isfinite(decision_cost(observed_demand,a))

# Các trường hợp edge:
assert decision_cost([6,6,6,6],[0,0,0,0]) == 0
assert decision_cost([6,6,6,6],[1,0,0,0]) == 10
# Vì thêm một ca tốn6 và dư công suất4 tốn4.

try:
    decision_cost([6,6,6,6],[1,1,1,0])
except ValueError as exc:
    assert "At most two" in str(exc)
else:
    raise AssertionError("Infeasible action must fail")

try:
    decision_cost([6,float("nan"),6,6],[0,0,0,0])
except ValueError as exc:
    assert "finite" in str(exc)
else:
    raise AssertionError("Missing demand must not be zero-imputed")
```

**Không** tự thay demand thiếu vì pipeline lỗi bằng 0 rồi tối ưu; nếu không có forecast cho một khung, cần fallback/baseline được duyệt hoặc chuyển người ra quyết định. Tương tự, không tự thay ràng buộc nhân sự thiếu bằng “vô hạn”.

## 12. Python: expected loss, kịch bản và lựa chọn dưới bất định

### 12.1. Ba kịch bản chung và xác suất

Code **tiếp tục** từ mục 11, dùng cùng `decision_cost` và `actions`. Xác suất dưới đây là **giả định**, không được hiểu là output được fit từ lịch sử:

```python
scenarios = [
    {
        "name":"L", "probability":0.20,
        "demands":np.array([7,8,6,8],dtype=float),
    },
    {
        "name":"M", "probability":0.50,
        "demands":np.array([9,10,8,11],dtype=float),
    },
    {
        "name":"H", "probability":0.30,
        "demands":np.array([11,13,10,14],dtype=float),
    },
]
assert isclose(
    sum(s["probability"] for s in scenarios),1.0
)
assert all(
    s["probability"]>=0
    for s in scenarios
)
assert all(
    checked_demand(s["demands"]).shape == (4,)
    for s in scenarios
)

def expected_cost(action, scenario_rows):
    a = checked_action(action)
    return sum(
        row["probability"] * decision_cost(row["demands"], a)
        for row in scenario_rows
    )

stochastic_rows = []
for name, action in actions:
    row = {
        "shifts":name,
        "n_shifts":int(action.sum()),
    }
    for s in scenarios:
        row["loss_"+s["name"]] = decision_cost(
            s["demands"],action
        )
    row["expected_loss"] = expected_cost(action,scenarios)
    stochastic_rows.append(row)

stochastic_table = pd.DataFrame(stochastic_rows)
stoch_best = best_row(stochastic_table,"expected_loss")
assert stoch_best["shifts"] == "BD"
assert isclose(stoch_best["expected_loss"],52.8)
assert isclose(
    expected_cost(action_map["AD"],scenarios),57.0
)
assert isclose(
    expected_cost(action_map["NONE"],scenarios),100.0
)

print(stochastic_table.sort_values(
    ["expected_loss","n_shifts","shifts"]
).to_string(index=False))
```

### 12.2. Expected loss khác loss tại forecast mean

```python
mean_scenario_demands = sum(
    (s["probability"] * s["demands"] for s in scenarios),
    start=np.zeros(4,dtype=float)
)
assert np.allclose(
    mean_scenario_demands,
    [9.2,10.5,8.2,11.3]
)

plug_in_cost = decision_cost(
    mean_scenario_demands,action_map["BD"]
)
full_expected_cost = expected_cost(
    action_map["BD"],scenarios
)
assert isclose(plug_in_cost,48.0)
assert isclose(full_expected_cost,52.8)
assert full_expected_cost > plug_in_cost
print("Loss at mean demand:",plug_in_cost)
print("Mean of scenario losses:",full_expected_cost)
```

Lý do: `\max(D-c,0)` và `\max(c-D,0)` có **độ cong/điểm gấp khúc**, nên thực hiện hàm loss sau khi lấy mean nói chung không giống lấy mean sau khi thực hiện loss.

### 12.3. Tính EVPI đúng, kể cả khi bằng 0

```python
# Đây là oracle benchmark: được giả định biết trước kịch bản
# để tính loss thấp nhất CHO RIÊNG mỗi kịch bản.
oracle_expected_cost = sum(
    s["probability"] * min(
        decision_cost(s["demands"],action)
        for _,action in actions
    )
    for s in scenarios
)
best_nonanticipative = float(stoch_best["expected_loss"])
evpi = best_nonanticipative - oracle_expected_cost

assert isclose(oracle_expected_cost,52.8)
assert isclose(evpi,0.0,abs_tol=1e-12)
print("EVPI in these scenarios:",evpi)
```

**Vì sao EVPI=0 ở bộ kịch bản cụ thể này?** `BD` là một hành động tối ưu trong **cả L, M và H** (ở H có nhiều lịch hai-ca cùng hòa). Biết trước kịch bản không thay đổi mức loss tối thiểu trong bảng hiện tại. Điều này **không** có nghĩa dự báo phân phối vô ích hoặc EVPI luôn bằng 0; các kịch bản khác có thể khiến hành động tối ưu phụ thuộc nhu cầu. Ví dụ một queue hai điểm `\{0,10\}` ở mục 6.5 cho thấy tối ưu bằng mean thậm chí chọn **ngược** với tối ưu kỳ vọng.

### 12.4. Một queue có quyết định đảo chiều dưới bất định

```python
def one_queue_loss(demand,extra_shift):
    if extra_shift not in (0,1):
        raise ValueError("binary action")
    capacity = 5 + 5*extra_shift
    return (
        6*extra_shift
        + 5*max(demand-capacity,0)
        + max(capacity-demand,0)
    )

assert one_queue_loss(5,0) == 0
assert one_queue_loss(5,1) == 11

expected_no_extra = (
    0.5*one_queue_loss(0,0)
    + 0.5*one_queue_loss(10,0)
)
expected_with_extra = (
    0.5*one_queue_loss(0,1)
    + 0.5*one_queue_loss(10,1)
)
assert expected_no_extra == 15
assert expected_with_extra == 11

print("Plug-in mean choice: no extra")
print("Stochastic expected-cost choice: extra shift")
```

**Lưu ý**: không sửa phân phối `\{0,10\}` bằng cách thay xác suất để thuận ý muốn sau khi xem actual; với dữ liệu thật phải có forecast distribution, calibration/backtest và sensitivity tới tail.

## 13. Python: tối ưu ưu đãi bằng uplift thay vì propensity

### 13.1. Các xác suất tiềm năng phải có cơ sở nhân quả

Bảng giả định ở mục 8 sẽ được mã hóa rõ ràng:

```python
customers = pd.DataFrame({
    "customer_segment":["U1","U2","U3","U4"],
    "p_purchase_no_offer":[0.80,0.20,0.50,0.10],
    "p_purchase_with_offer":[0.82,0.40,0.55,0.30],
})
INCREMENTAL_MARGIN = 100.0   # cost units per extra purchase
OFFER_COST = 8.0              # per targeted customer, fixed
MAX_OFFERS = 2

customers["uplift"] = (
    customers["p_purchase_with_offer"]
    - customers["p_purchase_no_offer"]
)
customers["expected_net_incremental"] = (
    INCREMENTAL_MARGIN * customers["uplift"] - OFFER_COST
)
assert np.allclose(
    customers["uplift"],[0.02,0.20,0.05,0.20]
)
assert np.allclose(
    customers["expected_net_incremental"],[-6,12,-3,12]
)
```

**Đây không phải code ước lượng nhân quả:** `p_purchase_no_offer` và `p_purchase_with_offer` được **cung cấp như giả định đã được xác định bằng thiết kế đủ tốt** để tập trung vào bước quyết định. Trong thực tế phải kiểm randomization/identification trước khi đem hai số trừ nhau.

### 13.2. Liệt kê ưu đãi theo max expected net value

```python
from itertools import combinations

offer_results = []
ids = customers["customer_segment"].tolist()
net = customers["expected_net_incremental"].to_numpy()
for k in range(MAX_OFFERS+1):
    for idxs in combinations(range(len(ids)),k):
        offer_results.append({
            "offered_to":",".join(ids[i] for i in idxs) or "NONE",
            "n_offers":k,
            "expected_net_value":float(
                sum(net[i] for i in idxs)
            ),
        })
offer_table = pd.DataFrame(offer_results)
optimal_offers = offer_table.sort_values(
    ["expected_net_value","n_offers","offered_to"],
    ascending=[False,True,True],
).iloc[0]
assert optimal_offers["offered_to"] == "U2,U4"
assert isclose(optimal_offers["expected_net_value"],24.0)

top_propensity_idx = customers.sort_values(
    "p_purchase_with_offer",ascending=False
).index[:2]
top_propensity_value = float(
    customers.loc[
        top_propensity_idx,"expected_net_incremental"
    ].sum()
)
assert list(customers.loc[
    top_propensity_idx,"customer_segment"
]) == ["U1","U3"]
assert isclose(top_propensity_value,-9.0)
assert isclose(24.0-top_propensity_value,33.0)

print("Optimal incremental allocation:",optimal_offers.to_dict())
print("High-propensity allocation value:",top_propensity_value)
```

**Điểm quan trọng:** chọn U2/U4 ở đây **không phải vì họ ít mua nhất**, mà vì **uplift ròng kỳ vọng cao nhất** dưới cùng một cost/eligibility contract. Nếu mỗi khách có giá trị/mức giảm giá khác nhau hoặc có nhóm consent/opt-out, phải đưa những thuộc tính đó vào **hàm giá trị và tập hành động khả thi**, chứ không dùng bảng cố định ở mọi thị trường.

### 13.3. Khi có cân bằng ngân sách và chính sách liên hệ

Một mô hình triển khai có thể viết:

\[
\max_{a_i\in\{0,1\}}
\sum_i a_i\big(m_i\Delta_i-c_i\big)
\quad
\text{s.t.}\quad
\sum_i a_i c_i\le B,
\quad
a_i=0\ \text{nếu không đủ điều kiện}.
\]

Nếu một khách có nhiều ưu đãi và các hành động tương tác, `\Delta_i` phải được xác định cho **từng chính sách/offer và tổ hợp**, không cộng uplift của hai ưu đãi như độc lập khi chưa có cơ sở. Với hành động liên tục như giá, cần **price response/demand model** chứ không chỉ p mua nhị phân.

## 14. Phân tích độ nhạy, guardrails và những giới hạn của một nghiệm tối ưu

### 14.1. Có bao nhiêu loại bất định cần phân tách?

| Bất định | Ví dụ | Kiểm tra |
|:--|:--|:--|
| **Nhu cầu tương lai** | Ngày cao điểm có nhiều ticket hơn forecast mean. | Kịch bản/quantile forecast, coverage/calibration. |
| **Tham số chi phí** | Thiếu 1 ticket gây mất SLA nhiều hơn 5 đơn vị? | Sensitivity theo under/over/shift cost. |
| **Công suất** | Nhân sự mới xử lý được 4 hay 2 ticket/khung? | Capacity distribution và staffing productivity. |
| **Ràng buộc** | Một người không thể làm ca A và D? | Feasible set, scheduling conflicts/skills. |
| **Tác động hành động** | Thêm người làm khách không bỏ cuộc? | Causal model, experiment/simulation. |
| **Thực thi** | Có thể thuê nhân sự tại deadline không? | Approval, lead time, fallback, audit. |

Không làm **scenario analysis** chỉ bằng cách tăng/giảm demand đồng loạt ±10% nếu rủi ro quan trọng là **lỗi hiếm theo riêng khung B**. Tập kịch bản phải phản ánh cơ chế bất định có ý nghĩa.

### 14.2. Sensitivity của chi phí phạt thiếu

Với cùng forecast/actual, hãy thử các giá trị của `c_{\rm shortage}`. Mục đích là xem **hành động có ổn định** khi giả định chi phí thay đổi, không chọn giá trị chỉ để ra lịch yêu thích. Mã:

```python
def param_cost(demand,action,shortage_price,shift_price=6,
               idle_price=1):
    d = checked_demand(demand)
    a = checked_action(action)
    if min(shortage_price,shift_price,idle_price) < 0:
        raise ValueError("Costs must be nonnegative")
    cap = BASE_CAPACITY + EXTRA_CAPACITY*a
    return float(
        shift_price*a.sum()
        + shortage_price*np.maximum(d-cap,0).sum()
        + idle_price*np.maximum(cap-d,0).sum()
    )

for penalty in [2.0,5.0,10.0]:
    candidates = [
        {
            "shifts": name,
            "cost": param_cost(
                forecast_f1,action,shortage_price=penalty
            ),
            "n_shifts": int(action.sum()),
        }
        for name,action in actions
    ]
    selected = sorted(
        candidates,
        key=lambda x:(x["cost"],x["n_shifts"],x["shifts"])
    )[0]
    print("Shortage penalty",penalty,selected)
```

Không báo sẵn kết quả chạy code này như phát hiện về dữ liệu thật. Trong báo cáo nên ghi rõ mỗi phương án giả định về chi phí và mức tối ưu tương ứng, để quản lý thấy **ngưỡng làm quyết định đảo**.

### 14.3. Guardrails có thể biến bài toán từ “min cost” thành bài toán ràng buộc đa mục tiêu

Một chính sách phân ca có thể phải bảo đảm:

- `P(\text{shortage}_t>0)\le\alpha` trong mỗi khung đặc biệt quan trọng;
- Số ticket chờ quá SLA nhỏ hơn giới hạn;
- Tối thiểu một chuyên viên kỹ năng P1 trong mỗi khung;
- Không có ca nào vượt giờ làm/nghỉ bắt buộc;
- Chi phí không vượt budget đã duyệt;
- Không làm nhóm yêu cầu khẩn cấp bị thiệt bất cân xứng.

Nếu chỉ tối ưu tổng cost mà bỏ guardrail, có thể ra một phương án **chi phí kỳ vọng thấp nhưng không thể chấp nhận** vì rủi ro đuôi hoặc vi phạm quy định. Trong toán học, hãy đưa guardrails thành constraints rõ, không chỉ ghi chú ở cuối.

### 14.4. Expected-cost vs worst-case vs CVaR

- **Expected-cost optimization:** tối thiểu `E[L]`, trung lập rủi ro theo cost model.
- **Robust/worst-case:** tối thiểu `\max_s L(a,D_s)` trong một tập kịch bản hợp lệ; có thể bảo thủ.
- **Conditional Value-at-Risk (CVaR):** quan tâm **loss tail** vượt mức phân vị rủi ro, cần định nghĩa confidence level và kịch bản/xác suất đúng.
- **Lexicographic multi-objective:** ưu tiên **không vi phạm an toàn/SLA** trước, sau đó trong các phương án hợp lệ mới tối thiểu cost.

Không trộn một con số CVaR với expected loss hoặc hindsight regret mà không ghi rõ định nghĩa. Risk preference cần được chủ quyết định chấp thuận trước khi chọn chính sách.

## 15. R cơ bản: liệt kê phương án và chấm chi phí cùng ví dụ

Mã **base R**, tự khai báo bộ dữ liệu A–D; không cần package ngoài. Mục tiêu là tính độc lập bảng 11 phương án và xác minh không lẫn dự báo với quyết định. **Mã minh họa chưa được thực thi trong quy trình viết bài.**

### 15.1. Tạo hàm loss có guardrails

```r
slots <- c("A","B","C","D")
f1 <- c(8,12,7,10)
f2 <- c(9,8,8,11)
actual <- c(9,10,8,11)
stopifnot(
  length(slots)==4,
  length(f1)==length(slots),
  length(f2)==length(slots),
  length(actual)==length(slots),
  all(is.finite(c(f1,f2,actual))),
  all(c(f1,f2,actual)>=0)
)

cost <- function(demand,action,shortage=5,
                 idle=1,shift=6) {
  stopifnot(
    length(demand)==4,length(action)==4,
    all(is.finite(demand)),all(demand>=0),
    all(action %in% c(0,1)),sum(action)<=2,
    all(c(shortage,idle,shift)>=0)
  )
  capacity <- 6 + 4*action
  sum(
    shift*action
    + shortage*pmax(demand-capacity,0)
    + idle*pmax(capacity-demand,0)
  )
}

stopifnot(
  cost(actual,c(0,0,0,0))==70,
  cost(actual,c(0,1,0,1))==42,
  cost(actual,c(1,0,0,1))==48
)
```

### 15.2. Danh sách 11 phương án và kết quả

```r
action_names <- c(
  "NONE","A","B","C","D",
  "AB","AC","AD","BC","BD","CD"
)
make_action <- function(name) {
  # NONE không chứa ký tự A,B,C,D.
  as.integer(vapply(
    slots,function(s) grepl(s,name,fixed=TRUE),
    logical(1)
  ))
}
all_a <- lapply(action_names,make_action)
stopifnot(
  length(all_a)==11,
  all(vapply(all_a,function(a) sum(a)<=2,logical(1)))
)

result <- data.frame(
  option=action_names,
  n_shifts=vapply(all_a,sum,integer(1)),
  loss_F1=vapply(all_a,function(a) cost(f1,a),numeric(1)),
  loss_F2=vapply(all_a,function(a) cost(f2,a),numeric(1)),
  loss_actual=vapply(
    all_a,function(a) cost(actual,a),numeric(1)
  ),
  stringsAsFactors=FALSE
)

best_f1 <- result$option[which.min(result$loss_F1)]
best_f2 <- result$option[which.min(result$loss_F2)]
best_actual <- result$option[which.min(result$loss_actual)]
stopifnot(
  best_f1=="BD",min(result$loss_F1)==37,
  best_f2=="AD",min(result$loss_F2)==38,
  best_actual=="BD",min(result$loss_actual)==42
)
print(result)
```

### 15.3. MAE và hindsight regret

```r
mae <- function(y,p) mean(abs(y-p))
rmse <- function(y,p) sqrt(mean((y-p)^2))
stopifnot(
  abs(mae(actual,f1)-1.25)<1e-12,
  abs(mae(actual,f2)-0.5)<1e-12,
  abs(rmse(actual,f1)-sqrt(7/4))<1e-12,
  abs(rmse(actual,f2)-1)<1e-12
)

oracle <- min(result$loss_actual)
realized_f1 <- result$loss_actual[
  match(best_f1,result$option)
]
realized_f2 <- result$loss_actual[
  match(best_f2,result$option)
]
stopifnot(
  realized_f1==42,realized_f2==48,
  realized_f1-oracle==0,
  realized_f2-oracle==6
)
cat("F1: MAE",mae(actual,f1),
    "realized cost",realized_f1,"\n")
cat("F2: MAE",mae(actual,f2),
    "realized cost",realized_f2,"\n")
```

### 15.4. Stochastic scenarios trong base R

```r
scenarios <- list(
  list(name="L",p=0.2,d=c(7,8,6,8)),
  list(name="M",p=0.5,d=c(9,10,8,11)),
  list(name="H",p=0.3,d=c(11,13,10,14))
)
stopifnot(
  abs(sum(vapply(scenarios,
      function(s) s$p,numeric(1)))-1)<1e-12
)

expected_cost <- function(a) {
  sum(vapply(
    scenarios,
    function(s) s$p*cost(s$d,a),
    numeric(1)
  ))
}
expected_losses <- vapply(
  all_a,expected_cost,numeric(1)
)
names(expected_losses) <- action_names
stopifnot(
  names(which.min(expected_losses))=="BD",
  abs(expected_losses[["BD"]]-52.8)<1e-12,
  abs(expected_losses[["AD"]]-57)<1e-12,
  abs(expected_losses[["NONE"]]-100)<1e-12
)

mean_d <- Reduce(
  "+",
  lapply(scenarios,function(s) s$p*s$d)
)
stopifnot(all(abs(mean_d-c(9.2,10.5,8.2,11.3))<1e-12))
stopifnot(
  abs(cost(mean_d,make_action("BD"))-48)<1e-12,
  abs(expected_losses[["BD"]]-52.8)<1e-12
)
print(sort(expected_losses))
```

### 15.5. R: thử quyết định theo uplift giả định

```r
people <- data.frame(
  id=c("U1","U2","U3","U4"),
  p0=c(0.80,0.20,0.50,0.10),
  p1=c(0.82,0.40,0.55,0.30),
  stringsAsFactors=FALSE
)
people$uplift <- people$p1-people$p0
people$net <- 100*people$uplift-8
stopifnot(
  all(abs(people$uplift-c(.02,.20,.05,.20))<1e-12),
  all(abs(people$net-c(-6,12,-3,12))<1e-12)
)

# Xếp theo net incremental value, chỉ dùng tối đa hai.
picked <- head(people$id[order(-people$net,people$id)],2)
stopifnot(identical(picked,c("U2","U4")))
stopifnot(sum(people$net[people$id %in% picked])==24)

# Top propensity under treatment = U1 và U3.
top_propensity <- head(people$id[order(-people$p1)],2)
stopifnot(identical(top_propensity,c("U1","U3")))
stopifnot(
  sum(people$net[people$id %in% top_propensity])==-9
)
```

**Điều kiện quan trọng:** mã R chỉ tối ưu **dựa trên giả định uplift đã được biết**; không tự ước lượng effect từ dữ liệu quan sát. Nghiệm U2/U4 chỉ có giá trị dưới assumptions về cost, margin và causal identification đã nêu.

## 16. SQL/PostgreSQL: liệt kê phương án mà không cần solver

SQL có thể giúp đối soát các phần của decision support trên bảng có grain rõ. Ví dụ dưới tạo 4 hàng demand và 11 phương án bằng `VALUES`, rồi tính loss dự báo F1/F2 và realized trên cùng contract.

### 16.1. Một query tự chứa

```sql
-- PostgreSQL: toàn bộ dữ liệu và đơn giá đều giả định.
WITH slots(slot,forecast_f1,forecast_f2,actual) AS (
    VALUES
    ('A', 8::numeric, 9::numeric, 9::numeric),
    ('B',12::numeric, 8::numeric,10::numeric),
    ('C', 7::numeric, 8::numeric, 8::numeric),
    ('D',10::numeric,11::numeric,11::numeric)
),
actions(option_name,a,b,c,d) AS (
    VALUES
    ('NONE',0,0,0,0),
    ('A',1,0,0,0),
    ('B',0,1,0,0),
    ('C',0,0,1,0),
    ('D',0,0,0,1),
    ('AB',1,1,0,0),
    ('AC',1,0,1,0),
    ('AD',1,0,0,1),
    ('BC',0,1,1,0),
    ('BD',0,1,0,1),
    ('CD',0,0,1,1)
),
expanded AS (
    SELECT
        a.option_name,
        a.a+a.b+a.c+a.d AS n_shifts,
        v.slot,v.extra_shift,
        s.forecast_f1,s.forecast_f2,s.actual,
        (6 + 4*v.extra_shift)::numeric AS capacity
    FROM actions a
    CROSS JOIN LATERAL (
        VALUES
          ('A',a.a),('B',a.b),('C',a.c),('D',a.d)
    ) AS v(slot,extra_shift)
    JOIN slots s ON s.slot=v.slot
    WHERE a.a+a.b+a.c+a.d <= 2
),
slot_costs AS (
    SELECT
        option_name,n_shifts,slot,
        (
          6*extra_shift
          + 5*GREATEST(forecast_f1-capacity,0)
          + GREATEST(capacity-forecast_f1,0)
        ) AS cost_f1,
        (
          6*extra_shift
          + 5*GREATEST(forecast_f2-capacity,0)
          + GREATEST(capacity-forecast_f2,0)
        ) AS cost_f2,
        (
          6*extra_shift
          + 5*GREATEST(actual-capacity,0)
          + GREATEST(capacity-actual,0)
        ) AS cost_actual
    FROM expanded
),
option_scores AS (
    SELECT
        option_name,MAX(n_shifts) AS n_shifts,
        SUM(cost_f1) AS total_f1,
        SUM(cost_f2) AS total_f2,
        SUM(cost_actual) AS total_actual,
        COUNT(*) AS n_slots
    FROM slot_costs
    GROUP BY option_name
)
SELECT
    option_name,n_shifts,n_slots,
    total_f1,total_f2,total_actual
FROM option_scores
ORDER BY n_shifts,option_name;
```

Expected output: **11 hàng**, mỗi `n_slots=4`, khớp bảng ở mục 10.4:

```text
F1 lowest: BD / 37.
F2 lowest: AD / 38.
Actual hindsight lowest: BD / 42.
NONE: F1=65,F2=60,Actual=70.
```

**Cạm bẫy SQL:** `6*extra_shift` được tính **một lần cho mỗi slot** (mỗi slot là một ca được chọn hoặc không); nếu thêm một lần `6*n_shifts` ở ngoài `SUM` sẽ **đếm đôi** phí ca bổ sung. `GREATEST` tránh chi phí shortage/idle âm.

### 16.2. Cách lưu decision log để backtest nhiều ngày

Trong sản xuất, cần lưu thông tin **ngay khi ra quyết định**:

```text
decision_id
decision_at
target_day
slot_id
forecast_origin
model_version
prediction_snapshot_id
scenario_version
cost_model_version
constraint_version
action_decided
approved_action
capacity_after_action
actual_demand_version
actual_finalized_at
evaluation_as_of
```

Khi join `forecast`, `action` và `actual`:

- Đảm bảo **một dòng trên (decision,slot)** ở phiên bản được chọn;
- Dự báo/feature được **phát hành trước deadline**, không lấy forecast đã backfill;
- Actual phải là **incoming demand** theo cùng eligibility/grain và đã final;
- Một quyết định có thể được người thật override: lưu cả **suggested_action** và **approved/executed_action**;
- Không đếm nhiều bản restatement của actual thành nhiều lần đánh giá;
- Nếu action có ảnh hưởng đến observed demand, không tính counterfactual bằng giữ nguyên actual.

### 16.3. SQL kiểm lệch grain và status

Pattern cho bảng hệ thống, **không phải query có thể chạy trực tiếp trên CTE ví dụ**:

```sql
-- decision_log là bảng giả định của hệ thống production.
SELECT
    decision_id,target_day,slot_id,
    COUNT(*) AS n
FROM decision_log
GROUP BY decision_id,target_day,slot_id
HAVING COUNT(*)>1;

-- Không chấm bằng actual chưa finalized.
SELECT *
FROM decision_log
WHERE actual_finalized_at IS NULL
   OR actual_finalized_at > evaluation_as_of;

-- Đánh dấu dự báo phát hành sau deadline quyết định.
SELECT *
FROM decision_log
WHERE forecast_origin > decision_at;
```

**Chú ý** trường `forecast_origin` là **mốc được cho phép biết thông tin**, không tự bảo đảm dự báo thực sự có ở đó. Hệ thống thật nên kiểm `issued_at≤decision_at` và feature `available_at≤issued_at`; nếu dữ liệu chỉ có tên timestamp mà không có provenance, cần quy trình audit nguồn trước khi chấm.

## 17. Từ một phép tối ưu sang khuyến nghị có thể triển khai

### 17.1. Quy trình 10 bước của DATA_ANALYTICS

Không bắt đầu từ “có model ML gì?” mà từ **một quyết định cụ thể**:

1. **Định nghĩa decision:** Ai phải quyết, ở thời điểm nào, có những hành động nào, đơn vị là gì?
2. **Khóa outcome:** Muốn giảm shortage, tăng conversion tăng thêm, giảm chi phí hay bảo đảm SLA? Theo horizon nào?
3. **Thu thập ràng buộc:** Budget, capacity, kỹ năng, lịch, eligibility, consent, chính sách công bằng.
4. **Thiết kế dữ liệu:** Dự báo chỉ nhìn thông tin `available_at≤decision_at`; target phải cùng grain và matured.
5. **Chọn mô hình dự báo:** Baseline + forecast uncertainty, đánh giá rolling-origin theo thời gian; không chỉ một MAE.
6. **Chốt cost model:** Đơn giá, giả định, cách xử lý tail và khoản đã tính ở chi phí khác; được chủ nghiệp vụ duyệt.
7. **Tối ưu khả thi:** Liệt kê hoặc dùng solver; kiểm constraints, nonanticipativity và tính ổn định.
8. **Đánh giá chính sách:** So cùng actual/kịch bản hợp lệ, decision regret và baseline; nếu action tác động outcome thì dùng causal evaluation.
9. **Ra quyết định có điều kiện:** Báo phương án, phương án dự phòng, yếu tố có thể đảo chiều lựa chọn và ai phê duyệt.
10. **Theo dõi sau thực hiện:** Record action thực, cost/SLA realized, review khi drift, cập nhật model/cost/constraints **có phiên bản**.

**Không** chuyển từ bước 5 thẳng sang “nên làm gì” nếu chưa khóa cost/constraint. Một con số điểm dự báo là **đầu vào** của quyết định, không phải quyết định.

### 17.2. Phân tách ba mốc thời gian

```text
22/11/2026 18:00+07
  └─ Forecast F1/F2 đã có; phương án phân ca phải khóa.

23/11/2026
  └─ Hệ thống thực thi phương án; nhu cầu ticket phát sinh.

25/11/2026 00:00+07
  └─ Snapshot giả định đã finalized; mới dùng actual để chấm
     lỗi dự báo và chi phí thực tế.
```

Một báo cáo retrospectively backfill forecast vào 25/11 và gán `forecast_origin=22/11` **không** tự biến forecast thành cái đã có ở deadline. Cần lưu `issued_at, run_id, feature_available_at, snapshot_id` để loại rò rỉ tương lai.

### 17.3. Một decision memo ngắn từ ví dụ chính

> **Quyết định:** bổ sung tối đa hai ca cho bốn khung ngày 23/11/2026, chốt trước 18:00 ngày 22/11.  
> **Input:** F1 dự báo [8,12,7,10], F2 dự báo [9,8,8,11] ticket, các số là dữ liệu giả định.  
> **Mục tiêu:** tối thiểu chi phí ca bổ sung 6, phạt thiếu công suất 5/ticket, phạt dư 1/ticket với capacity 6+4 nếu bổ sung.  
> **Kết quả plug-in:** F1 chọn B,D (cost forecast 37); F2 chọn A,D (cost forecast 38). Không so hai cost forecast này như cùng một kịch bản.  
> **Đánh giá sau khi biết actual [9,10,8,11]:** quyết định theo F1 có cost 42, quyết định theo F2 có cost 48; regret so hindsight lần lượt 0 và 6. Dù F2 có MAE thấp hơn (0,50 vs 1,25), nó gây lựa chọn kém hơn trong **bộ số này**.  
> **Giới hạn:** kết quả một ngày giả định, chưa chứng minh causal effect hay hiệu quả triển khai thật; phải đánh giá thêm nhiều origins, nhu cầu ngoại sinh, chi phí và constraints.

Một memo ra quyết định tốt **không** chỉ ghi “chọn F1” mà còn ghi **điều kiện lựa chọn**, số liệu gốc, chi phí, phương án thay thế và rủi ro.

### 17.4. Khi nào không nên tự động hóa hoàn toàn?

Nên có human approval/fallback khi:

- Forecast khác xa phạm vi train hoặc kịch bản tail không được mô hình hóa;
- Constraints không thể được kiểm đúng (thiếu lịch nhân sự/thông tin kỹ năng);
- Đơn giá business loss đang tranh chấp hoặc chỉ là proxy chưa được duyệt;
- Policy thay đổi sản phẩm, luật, SLA hoặc tác động trực tiếp đến nhóm khách dễ tổn thương;
- Optimizer chỉ ra nghiệm hợp lệ về mặt toán nhưng **không có người thực để triển khai**;
- Có xung đột mục tiêu khiến một nhóm được lợi và nhóm khác chịu hậu quả lớn;
- Chưa có bằng chứng causal khi hành động được dự đoán sẽ thay đổi chính outcome.

Trong các tình huống này, **khuyến nghị có điều kiện và giải thích giới hạn** vẫn có giá trị hơn một tối ưu hóa tưởng như chắc chắn nhưng sai hợp đồng.

## 18. Bài tập độc lập: phân một ca dự phòng cho ba khung

**Bộ bài tập này độc lập hoàn toàn với ví dụ bốn khung A–D và bảng ưu đãi U1–U4.** Không cộng dồn số ca, chi phí hoặc kết quả giữa các bộ giả định.

### 18.1. Hợp đồng bài tập

Một đội hỗ trợ khác cần phân **tối đa một ca bổ sung** vào một trong ba khung **X, Y, Z** của ngày **10/12/2026**, theo `Asia/Ho_Chi_Minh`. Quyết định được chốt **09/12/2026 18:00+07**; nhu cầu thực tế được giả định đã finalized tại snapshot **13/12/2026 00:00+07**.

| Tham số | Giá trị | Đơn vị/ý nghĩa |
|:--|--:|:--|
| Công suất cơ sở mỗi khung | **5** | Ticket/khung. |
| Một ca bổ sung | **+5** | Ticket/khung nếu chọn. |
| Giới hạn bổ sung | **≤1** | Ca trên cả ba khung. |
| Phí ca bổ sung | **4** | Đơn vị chi phí quy ước. |
| Phạt thiếu công suất | **3** | Đơn vị chi phí/ticket thiếu. |
| Phạt công suất dư | **1** | Đơn vị chi phí/ticket dư. |
| Demand | Số yêu cầu đến đủ điều kiện | Ngoại sinh theo giả định. |

Tập hành động khả thi là `\mathcal A=\{\varnothing,X,Y,Z\}`, với `X` nghĩa là chỉ bổ sung khung X. Không được chọn `XY` hay nhiều ca, vì vi phạm budget.

Hàm loss:

\[
L(a,D)
=4\sum_{t\in\{X,Y,Z\}}a_t
+3\sum_t\max(D_t-(5+5a_t),0)
+\sum_t\max((5+5a_t)-D_t,0).
\]

### 18.2. Hai kịch bản nhu cầu đã cho

Ở deadline quyết định, bộ phận phân tích cung cấp **hai kịch bản giả định**:

| Kịch bản | Xác suất | Nhu cầu X | Nhu cầu Y | Nhu cầu Z |
|:--|--:|--:|--:|--:|
| **L — thấp** | **0,40** | **5** | **8** | **6** |
| **H — cao** | **0,60** | **8** | **13** | **10** |
| **Tổng** | **1,00** | | | |

Giả định **không quan sát kịch bản** trước khi chọn ca; hành động phải **giống nhau cho cả L và H**. Xác suất không được cập nhật sau khi actual đã xảy ra rồi dùng để tuyên bố một forecast có trước.

### 18.3. Actual để chấm sau quyết định

Sau khi ngày 10/12 kết thúc, giả định số yêu cầu đến thực tế đã chốt:

| Khung | Actual |
|:--|--:|
| **X** | **8** |
| **Y** | **11** |
| **Z** | **7** |

Đây là dữ liệu **để đánh giá hồi cứu**, người ra quyết định tại 09/12 **không được biết**.

### 18.4. Câu hỏi tự làm

1. Viết rõ **forecast origin**, **target**, **as-of**, đơn vị và **4 phương án khả thi**. Vì sao không được chọn hai ca?
2. Với **kịch bản L**, tính loss của ∅, X, Y, Z (bao gồm phí ca). Chọn phương án tốt nhất nếu **biết chắc L**.
3. Với **kịch bản H**, tính loss của bốn phương án. Có phương án nào hòa tối ưu không?
4. Tính `E[L(a,D)]` cho bốn phương án bằng `0,4L_L+0,6L_H`, rồi chọn phương án tốt nhất khi **chưa biết kịch bản**.
5. Tính **vector nhu cầu trung bình** và `L(Y,E[D])`. Nó có bằng `E[L(Y,D)]` không? Giải thích vì sao.
6. Tính `E[\min_aL(a,D)]` và **EVPI** của hai kịch bản này. EVPI=0 có nghĩa “forecast luôn vô ích” không?
7. Với actual `[8,11,7]`, tính loss **của cả bốn phương án**. Chọn hindsight optimum và tính regret nếu đã chọn ∅, X, Y, Z.
8. Nếu mục tiêu chỉ là dự báo điểm, model dự báo **mean nhu cầu** đã đủ để tính **expected cost** chính xác không? Nêu giả định/lý do.
9. Giả sử một analyst thay actual bằng **số ticket đã giải quyết**, trong khi thêm người làm số ticket được giải quyết tăng. Khi ấy có còn dùng bảng replay như một causal comparison được không?
10. Nếu phí ca bổ sung trong thực tế **bao gồm luôn cả chi phí của công suất nhàn rỗi**, việc cộng thêm penalty idle=1 có thể gây lỗi gì?
11. Đề xuất ít nhất **bốn kiểm tra** để nâng bài tập thành hệ thống ra quyết định cho nhóm vận hành thật (data, prediction, optimization, evaluation).
12. Viết **4–6 câu** cho quản lý: phương án, expected loss, chi phí sau quan sát, giới hạn và điều cần xác minh trước rollout.

**Tự giải trước khi xem đáp án:** hãy lập bảng **4 phương án × 2 kịch bản**, sau đó mới tính expected loss. Đừng chọn lịch riêng cho L và H rồi gộp loss như thể có thể biết trước kịch bản.

## 19. Đáp án bài tập độc lập: expected cost và regret

### 19.1. Mốc quyết định và tất cả phương án

**Câu 1.** Forecast origin/deadline là **09/12/2026 18:00+07**, target là số **incoming qualified tickets** trong ba khung của **10/12/2026**, as-of **13/12/2026 00:00+07**. Một hành động là lựa chọn một trong `∅`, `X`, `Y`, `Z`. Ràng buộc `\sum a_t≤1` khiến `XY`, `XZ`, `YZ` đều **không khả thi** dù cost có thể thấp nếu không giới hạn.

### 19.2. Bảng chi phí theo từng kịch bản

**Câu 2–3.** Công suất cơ sở **5**, có ca thì **10** và phí **4**. Phạt shortage **3**, phạt idle **1**.

**Kịch bản L: nhu cầu [5,8,6].**

```text
Phương án ∅:
  X demand5, cap5 → 0.
  Y demand8, cap5 → shortage3 ×3 = 9.
  Z demand6, cap5 → shortage1 ×3 = 3.
  Total = 12.

Phương án X:
  Phí ca4; X demand5 cap10 → idle5 ×1 = 5.
  Y shortage3 ×3 = 9; Z shortage1 ×3 = 3.
  Total = 4+5+9+3 = 21.

Phương án Y:
  Phí ca4; X exact5 → 0.
  Y demand8 cap10 → idle2 ×1 = 2.
  Z shortage1 ×3 = 3.
  Total = 4+0+2+3 = 9.

Phương án Z:
  Phí ca4; X exact5 →0.
  Y shortage3 ×3=9.
  Z demand6 cap10 → idle4 ×1=4.
  Total = 4+0+9+4 = 17.
```

Nếu **biết trước L**, tốt nhất là **Y** với loss **9**.

**Kịch bản H: nhu cầu [8,13,10].**

```text
Phương án ∅:
  X shortage3 ×3 = 9.
  Y shortage8 ×3 = 24.
  Z shortage5 ×3 = 15.
  Total = 48.

Phương án X:
  Phí4; X demand8 cap10 → idle2 ×1=2.
  Y shortage8 ×3=24.
  Z shortage5 ×3=15.
  Total = 4+2+24+15 = 45.

Phương án Y:
  Phí4; X shortage3 ×3=9.
  Y demand13 cap10 → shortage3 ×3=9.
  Z shortage5 ×3=15.
  Total = 4+9+9+15 = 37.

Phương án Z:
  Phí4; X shortage3 ×3=9.
  Y shortage8 ×3=24.
  Z demand10 cap10 → 0.
  Total = 4+9+24+0 = 37.
```

Nếu **biết trước H**, **Y và Z hòa tối ưu** với loss **37**. Lưu ý khi có tie, không tự chọn lịch theo yếu tố chưa được mô tả; có thể dùng tiêu chí phụ như sự sẵn có kỹ năng/ưu tiên SLA nếu đã quy định trước.

### 19.3. Tính expected loss đúng theo xác suất

**Câu 4.** Bảng đầy đủ:

| Phương án | Loss L | Loss H | `0,4L_L+0,6L_H` |
|:--|--:|--:|--:|
| **∅** | **12** | **48** | **33,6** |
| **X** | **21** | **45** | **35,4** |
| **Y** | **9** | **37** | **25,8** |
| **Z** | **17** | **37** | **29,0** |

Tính:

\[
E[L(\varnothing,D)]=0,4(12)+0,6(48)=4,8+28,8=\boxed{33,6}.
\]

\[
E[L(X,D)]=0,4(21)+0,6(45)=8,4+27=\boxed{35,4}.
\]

\[
E[L(Y,D)]=0,4(9)+0,6(37)=3,6+22,2=\boxed{25,8}.
\]

\[
E[L(Z,D)]=0,4(17)+0,6(37)=6,8+22,2=\boxed{29,0}.
\]

**Khi chưa biết kịch bản, tối ưu kỳ vọng là bổ sung khung Y**, loss kỳ vọng **25,8 đơn vị chi phí**, giảm **33,6−25,8=7,8** so với không bổ sung theo cùng phân phối giả định.

### 19.4. Loss tại mean không bằng expected loss

**Câu 5.** Vector mean:

\[
E[D]
=0,4[5,8,6]+0,6[8,13,10]
=\boxed{[6,8;\ 11,0;\ 8,4]}.
\]

Nếu chọn Y, capacity `[5,10,5]` và phí ca4:

```text
At mean demand [6,8;11;8,4]:
  X shortage=1,8 → 1,8×3=5,4.
  Y shortage=1,0 → 1×3=3,0.
  Z shortage=3,4 → 3,4×3=10,2.
  Shift cost=4.

L(Y,E[D]) = 5,4+3,0+10,2+4
          = 22,6.

But E[L(Y,D)] = 25,8.
```

**Chênh 3,2 đơn vị** đến từ nonlinear loss của shortage/idle ở vùng Y chuyển từ **dư công suất** trong L sang **thiếu công suất** trong H. Hai con số này không nên dùng lẫn nhau làm mục tiêu cost.

### 19.5. EVPI và chi phí thực tế của từng phương án

**Câu 6.** Oracle biết trước kịch bản có thể chọn **Y** trong L (cost9) và **Y hoặc Z** trong H (cost37):

\[
E[\min_aL(a,D)]
=0,4(9)+0,6(37)
=\boxed{25,8}.
\]

Nghiệm tối ưu không biết trước kịch bản cũng là **Y** với cost kỳ vọng **25,8**:

\[
\mathrm{EVPI}=25,8-25,8=\boxed{0}.
\]

EVPI=0 trong **hai kịch bản này** vì **cùng một hành động Y** đã tối ưu ở cả hai. Nó **không nói forecast vô ích trong mọi bài toán**; đổi phân bố/penalty/capacity có thể khiến action optimum khác nhau giữa các scenario.

**Câu 7.** Nhu cầu thực `[8,11,7]`:

```text
Phương án ∅:
  X shortage3→9; Y shortage6→18; Z shortage2→6.
  Actual loss = 33.

Phương án X:
  Shift4, X cap10 → idle2→2.
  Y shortage6→18, Z shortage2→6.
  Actual loss = 4+2+18+6 = 30.

Phương án Y:
  Shift4, X shortage3→9.
  Y cap10, demand11 → shortage1→3.
  Z shortage2→6.
  Actual loss = 4+9+3+6 = 22.

Phương án Z:
  Shift4, X shortage3→9, Y shortage6→18.
  Z cap10 demand7 → idle3→3.
  Actual loss = 4+9+18+3 = 34.
```

Hindsight optimum là **Y**, cost **22**. Regret:

| Quyết định | Realized loss | Regret so hindsight |
|:--|--:|--:|
| ∅ | **33** | **11** |
| X | **30** | **8** |
| **Y** | **22** | **0** |
| Z | **34** | **12** |

**Regret=0 trong một bộ số không bảo đảm chính sách sẽ tối ưu trong tương lai**; nó chỉ nói phương án Y trùng oracle dưới actual giả định này.

### 19.6. Các câu hỏi diễn giải và thiết kế thật

**Câu 8.** Forecast mean `[6,8;11;8,4]` không đủ để suy đúng **expected loss** vì `L` là hàm gấp khúc/phi tuyến; cần thông tin về **sự phân bố kịch bản hoặc một mô hình phân phối**. Dù ở ví dụ action Y vẫn thắng khi plug-in mean, **loss tại mean 22,6** không bằng **expected loss 25,8**.

**Câu 9.** Nếu outcome đo là **ticket đã giải quyết**, thêm người có thể làm outcome tăng, nên giữ nguyên observed completed-ticket count để so mọi staffing actions là **counterfactual replay không hợp lệ**. Cần incoming demand ngoại sinh, simulator được kiểm định, randomized staffing experiment hoặc thiết kế causal thích hợp với constraints thực.

**Câu 10.** Nếu phí ca bổ sung đã bao gồm **toàn bộ chi phí lao động nhàn rỗi**, thêm idle penalty sẽ **double count** cùng một loại chi phí, có thể khiến optimizer tránh ca bổ sung quá mức. Cần định nghĩa idle penalty là **chi phí cơ hội khác** (nếu thật) và kiểm với chủ nghiệp vụ.

**Câu 11.** Ví dụ những kiểm tra tối thiểu:

- **Dữ liệu:** count incoming demand theo đúng `(ngày,khung)`, dedup, giờ địa phương, actual matured, không dùng completed tickets làm proxy khi action ảnh hưởng completed.
- **Dự báo:** origin/issued-at hợp lệ, backtest nhiều ngày, calibration các kịch bản L/H và drift theo khung.
- **Tối ưu:** kiểm các phương án được chọn đều `≤1` ca, phí ca không tính đôi, constraints nhân viên và tính hợp lệ của chi phí.
- **Đánh giá:** replay theo nhu cầu ngoại sinh khi đủ điều kiện, hoặc experiment/simulator để kiểm counterfactual; so baseline/cost/SLA/risks trên cùng mẫu.
- **Quản trị:** có người phê duyệt, fallback khi forecast thiếu hoặc phát sinh rủi ro.

**Câu 12. Kết luận mẫu:**

> “Theo hai kịch bản giả định (40% thấp, 60% cao) và giới hạn tối đa một ca, phương án bổ sung **khung Y** có **expected cost 25,8**, thấp hơn ∅ (**33,6**), X (**35,4**) và Z (**29,0**). Sau khi nhu cầu thực tế giả định `[8,11,7]` được chốt, chi phí nếu chọn Y là **22**, trùng mức thấp nhất có thể đạt nếu nhìn trước actual; vì vậy regret ở riêng ví dụ này bằng **0**. Dù vector nhu cầu mean là `[6,8;11;8,4]`, thay mean trực tiếp vào hàm loss chỉ ra **22,6**, không phải kỳ vọng cost **25,8**. Kết quả chỉ minh họa toán học dưới giả định incoming demand không bị phân ca làm thay đổi và cost cố định. Trước khi triển khai, cần kiểm calibration dự báo, chi phí thiếu/dư, lịch nhân sự thật và đánh giá nhiều decision origins.”

### 19.7. Python độc lập để kiểm đủ đáp án

Đoạn code này **không phụ thuộc các biến/đơn giá A–D** ở mục 11. Nó tạo mới toàn bộ bài tập X/Y/Z bằng Python chuẩn và chạy assertions để người học tự đối chiếu.

```python
from math import isclose

# INDEPENDENT PRACTICE: X/Y/Z, 1 extra shift, not A/B/C/D.
SLOTS_P = ("X","Y","Z")
SCENARIOS_P = [
    (0.4, (5,8,6)),    # L
    (0.6, (8,13,10)),  # H
]
ACTUAL_P = (8,11,7)
OPTIONS_P = {
    "NONE":(0,0,0),
    "X":(1,0,0),
    "Y":(0,1,0),
    "Z":(0,0,1),
}

def loss_p(demand,decision):
    if len(demand)!=3 or len(decision)!=3:
        raise ValueError("three slots required")
    if any(v<0 for v in demand):
        raise ValueError("nonnegative demand")
    if any(a not in (0,1) for a in decision):
        raise ValueError("binary actions")
    if sum(decision)>1:
        raise ValueError("at most one extra shift")
    cost = 4*sum(decision)
    for d,a in zip(demand,decision):
        capacity = 5 + 5*a
        cost += (
            3*max(d-capacity,0)
            + max(capacity-d,0)
        )
    return cost

scenario_costs = {
    name:[loss_p(d,a) for prob,d in SCENARIOS_P]
    for name,a in OPTIONS_P.items()
}
assert scenario_costs == {
    "NONE":[12,48],
    "X":[21,45],
    "Y":[9,37],
    "Z":[17,37],
}

expected = {
    name:sum(
        p*loss_p(d,a)
        for p,d in SCENARIOS_P
    )
    for name,a in OPTIONS_P.items()
}
assert isclose(expected["NONE"],33.6)
assert isclose(expected["X"],35.4)
assert isclose(expected["Y"],25.8)
assert isclose(expected["Z"],29.0)
assert min(expected,key=expected.get) == "Y"

mean_demand = tuple(
    sum(p*d[i] for p,d in SCENARIOS_P)
    for i in range(3)
)
assert all(isclose(a,b) for a,b in zip(
    mean_demand,(6.8,11,8.4)
))
assert isclose(
    loss_p(mean_demand,OPTIONS_P["Y"]),22.6
)
assert not isclose(
    loss_p(mean_demand,OPTIONS_P["Y"]),
    expected["Y"]
)

oracle_expected = sum(
    p*min(loss_p(d,a) for a in OPTIONS_P.values())
    for p,d in SCENARIOS_P
)
EVPI = min(expected.values()) - oracle_expected
assert isclose(oracle_expected,25.8)
assert isclose(EVPI,0.0,abs_tol=1e-12)

realized = {
    name:loss_p(ACTUAL_P,a)
    for name,a in OPTIONS_P.items()
}
assert realized == {
    "NONE":33,
    "X":30,
    "Y":22,
    "Z":34,
}
best_realized = min(realized.values())
regret = {name:v-best_realized for name,v in realized.items()}
assert regret == {
    "NONE":11,
    "X":8,
    "Y":0,
    "Z":12,
}
print("Scenario costs:",scenario_costs)
print("Expected costs:",expected)
print("Mean demands:",mean_demand)
print("EVPI:",EVPI)
print("Realized cost:",realized)
print("Regret:",regret)
```

### 19.8. Một kiểm tra quyết định không thể bỏ qua

Khi áp dụng cho doanh nghiệp thật, mã có thể chạy “PASS” về toán học nhưng vẫn **không hợp lệ** nếu:

1. Xác suất L/H không được kiểm calibration và chẳng phản ánh tail;
2. Chưa chắc số incoming tickets **không bị nhân sự thay đổi**;
3. Phí ca/idle penalty đếm trùng hoặc bỏ sót ràng buộc;
4. Người ra quyết định không có quyền điều phối ca Y tại deadline;
5. Forecast đến **sau** thời điểm cần chốt ca;
6. Hệ thống chỉ chấm các ngày forecast thành công, bỏ những ngày tải cao/pipeline lỗi.

Điều cần ghi trong báo cáo là **quyết định có điều kiện và chất lượng của bằng chứng**, không phải “Python đã ra Y nên phải chọn Y”.

## 20. Checklist: phân biệt dự báo, tác động và quyết định trước khi ký duyệt

### 20.1. Đã định nghĩa đúng ba tầng câu hỏi?

- [ ] Có **một quyết định cụ thể**: hành động nào, ai làm, khi nào phải chốt, trong phạm vi nào.
- [ ] Phân biệt **dự báo kết quả** (`Y`) với **tối ưu hành động** (`a`) và **tác động nhân quả** (`Y(a)`).
- [ ] Có mục tiêu và đơn vị rõ: ticket đến, ticket xử lý, thời gian/SLA, chi phí, chuyển đổi tăng thêm.
- [ ] Không dùng probability of conversion làm **treatment effect/uplift** khi không có thiết kế causal.
- [ ] Không coi forecast tốt hơn theo MAE là bằng chứng quyết định tốt hơn theo cost.
- [ ] Với mục tiêu tối ưu chính sách, có **feasible set** và **loss/utility** đã thống nhất với chủ nghiệp vụ.
- [ ] Phân biệt “đã có forecast” với “đã có câu trả lời nên làm gì”.

### 20.2. Forecast và dữ liệu có hợp lệ tại thời điểm quyết định?

- [ ] Forecast origin, target period, evaluation as-of, timezone và thời gian data maturity đều được khóa.
- [ ] Actual cùng target definition với forecast, không trộn incoming với resolved tickets.
- [ ] Chỉ dùng features đã `available_at≤forecast_origin`; không dùng actual/hindsight trong quyết định lịch sử.
- [ ] Dự báo đã phát hành trước deadline, có `issued_at`/snapshot/version, không tự backfill rồi gắn ngày cũ.
- [ ] Cùng eligibility/grain và cùng tập target khi so các mô hình; bỏ dữ liệu lỗi theo policy công bố.
- [ ] Có **baseline forecast**, đánh giá rolling-origin, per-segment MAE/RMSE/bias/calibration và uncertainty.
- [ ] Nguồn thiếu, actual đến muộn, drift, out-of-distribution được đánh dấu; không lén điền zero.
- [ ] Nếu dùng scenarios, xác suất không âm, tổng bằng 1, joint dependency có căn cứ; không bịa xác suất để chứng minh quyết định.

### 20.3. Hàm mục tiêu và ràng buộc có đúng?

- [ ] Mỗi cost term có **đơn vị** và không bị double count.
- [ ] Phân biệt cost của ca bổ sung với **idle opportunity cost**, đã hỏi kế toán/vận hành khi cần.
- [ ] Ràng buộc `≤2` không bị đổi thành `=2`; không ép dùng hết budget nếu thêm ca có net value âm.
- [ ] Có constraints giờ làm, skills, ca chồng nhau, nhân sự thật, approval và lead time nếu áp dụng.
- [ ] Đã kiểm các hành động khả thi, kể cả “không làm gì”, và tổng chi phí đúng bằng cộng từng slot.
- [ ] Solver/heuristic được so với **bài toán nhỏ có đáp án liệt kê**, không chỉ tin output.
- [ ] Stochastic decisions tuân **nonanticipativity**: không ra quyết định dựa trên scenario chưa biết.
- [ ] Nếu có chance constraint/CVaR, đã định nghĩa phân phối và tham số chấp nhận rủi ro.
- [ ] Có sensitivity theo phí ca, phạt shortage, capacity và các giả định của kịch bản.

### 20.4. Đánh giá quyết định có dùng phản thực đúng?

- [ ] Nếu dùng hindsight regret, ghi rõ đây là **oracle benchmark**, không phải chính sách triển khai được.
- [ ] Nếu replay trên cùng `D`, có bằng chứng đủ mạnh rằng `D` **không bị hành động làm thay đổi**.
- [ ] Nếu action thay đổi outcome, có thiết kế thử nghiệm/counterfactual model; không giữ nguyên observed outcome khi thay policy.
- [ ] Khi đo ưu đãi, dùng **incremental effect có căn cứ** và tính chi phí/margin trong cùng đơn vị.
- [ ] Chọn policy dựa trên validation, không tune cost/constraints/threshold nhiều lần trên holdout.
- [ ] Khi dùng observational off-policy evaluation, kiểm positivity, logging propensity và confounding.
- [ ] Báo decision cost/regret so baseline, tail loss/SLA và khoảng không chắc chắn khi đủ dữ liệu.
- [ ] Đánh giá qua nhiều ngày/decision origins, không kết luận tổng quát từ một ngày/bốn khung.

### 20.5. Giải pháp có triển khai và giám sát được?

- [ ] Lưu quyết định hệ thống **đề xuất**, quyết định **được duyệt** và hành động **thực thi**.
- [ ] Có human override, lý do override, permission, fallback khi dữ liệu/model/solver lỗi.
- [ ] Theo dõi ràng buộc, nhân sự thực, realized loss, SLA, fairness và chi phí tài chính thật.
- [ ] Có model/cost/constraint/policy version, snapshot dữ liệu, source watermark và audit trail.
- [ ] Nếu action làm đổi data distribution, có quy trình cập nhật prediction và causal model.
- [ ] Không đưa các kết quả giả định thành tuyên bố hiệu quả một doanh nghiệp thật.
- [ ] Chỉ kết luận **“file bài học đã được viết và đọc lại”** sau readback; vòng QA học thuật/triển khai phải được thực hiện riêng.

### 20.6. Bản ghi nhớ ba câu dành cho người ra quyết định

> **Dự báo:** “Với những thông tin và chính sách hiện có, chúng ta ước lượng điều gì sẽ xảy ra, và bất định bao nhiêu?”  
> **Tối ưu:** “Trong các hành động thật sự khả thi, phương án nào tối thiểu chi phí hoặc tối đa giá trị theo hàm mục tiêu đã duyệt?”  
> **Đánh giá tác động:** “Nếu chúng ta **thực hiện một hành động khác**, kết quả sẽ thay đổi bao nhiêu, và bằng chứng nhân quả nào cho phép khẳng định điều đó?”

**Ghi nhớ:** Dự báo giúp ước lượng tương lai, nhưng **không tự chọn được hành động**; tối ưu quyết định cần thêm **hàm loss/utility, ràng buộc, xác suất và thời điểm thông tin**. Trong bộ phân ca giả định, **F2 dự báo chính xác hơn F1 theo MAE (0,50 so với 1,25)**, nhưng phương án của F2 có **realized cost 48**, cao hơn **42** của phương án F1 — một lời nhắc rằng phải chấm **decision value/regret**, không chỉ forecast accuracy. Với ưu đãi, người nên nhận không nhất thiết là người có propensity mua cao nhất; cần **incremental effect** đáng tin và chi phí đầy đủ. DATA_ANALYTICS dùng các phân biệt này để chuyển từ số liệu và mô hình thành **khuyến nghị có điều kiện, giải thích được và có thể kiểm chứng**, đồng thời không nhầm tối ưu toán học với bằng chứng một hành động chắc chắn mang lại kết quả tốt.







