# Tránh kết luận sai từ chỉ số tổng hợp và thay đổi cơ cấu nhóm

## 1. Khi mọi nhóm đều cải thiện nhưng KPI chung lại giảm

Một pipeline trong module **DATA_QUALITY** kiểm tra dữ liệu đơn hàng đến từ hai hệ thống nguồn: `DIRECT` (kênh trực tiếp) và `LEGACY` (hệ thống cũ). Mỗi bản ghi phải có `amount` hợp lệ theo hợp đồng. Ở kỳ tham chiếu và kỳ hiện tại, kết quả được tổng hợp như sau:

| Kỳ | Nguồn | Số đơn cần kiểm tra | Số đơn đạt | Tỷ lệ đạt |
|---|---|---:|---:|---:|
| BASE | DIRECT | 900 | 810 | **90%** |
| BASE | LEGACY | 100 | 50 | **50%** |
| CURRENT | DIRECT | 100 | 95 | **95%** |
| CURRENT | LEGACY | 900 | 540 | **60%** |

Từng nguồn đều **cải thiện**: DIRECT tăng **5 điểm phần trăm**, LEGACY tăng **10 điểm phần trăm**. Nhưng tỷ lệ đạt trên tất cả đơn hàng:

\[
\begin{aligned}
R_{\mathrm{BASE}}&=\frac{810+50}{900+100}=86\%,\\
R_{\mathrm{CURRENT}}&=\frac{95+540}{100+900}=63{,}5\%.
\end{aligned}
\]

Tỷ lệ chung **giảm 22,5 điểm phần trăm**, dù cả hai tỷ lệ theo nhóm đều tăng. Điều gì đang xảy ra?

Ở BASE, DIRECT chiếm **90%** số đơn; ở CURRENT, DIRECT chỉ còn **10%**. Tỷ trọng chuyển mạnh sang LEGACY — nguồn có tỷ lệ đạt thấp hơn DIRECT trong cả hai kỳ. Đây là một ví dụ của **Simpson’s paradox (nghịch lý Simpson)**: xu hướng của chỉ số trong từng phân nhóm có thể trái chiều với xu hướng khi gộp các nhóm vì **trọng số/cơ cấu nhóm thay đổi**.

**Không có phép tính nào ở trên sai.** Chúng trả lời *hai câu hỏi khác nhau*:

1. **Chất lượng nội tại của từng nguồn đã thay đổi thế nào?** Cả DIRECT và LEGACY đều cải thiện trong ví dụ.
2. **Trong toàn bộ cơ cấu dữ liệu hiện tại, bao nhiêu bản ghi đạt kiểm tra?** Tỷ lệ chung giảm do LEGACY chiếm phần lớn hơn.

Đây là tình huống điển hình khi đánh giá chất lượng dữ liệu theo **độ đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời**. Một dashboard chỉ có dòng `quality_pass_rate_total` có thể dẫn đội vận hành đến kết luận sai: “mọi nguồn đều xuống cấp”. Ngược lại, chỉ nhìn hai tỷ lệ theo nguồn có thể khiến họ tuyên bố “chất lượng đã tốt hơn” mà bỏ qua thực tế phần lớn dữ liệu current còn nằm ở nguồn rủi ro cao.

> **Thông điệp trọng tâm:** *Tỷ lệ chung đo kết quả thực tế dưới cơ cấu hiện tại; tỷ lệ theo nhóm đo kết quả trong từng nhóm; tỷ lệ chuẩn hóa cơ cấu giúp so sánh hai kỳ theo cùng một bộ trọng số.* Ba đại lượng này bổ sung cho nhau, không thay thế nhau.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **tổng tỷ lệ từ tử số/mẫu số**, **trung bình các tỷ lệ nhóm** và **tỷ lệ chuẩn hóa theo trọng số cố định**.
2. Nhận diện Simpson’s paradox, **composition/mix shift**, thay đổi nội bộ nhóm (*within-group change*) và rủi ro confounding.
3. Tính **phân rã thay đổi** theo cơ cấu và theo tỷ lệ nhóm, cả cách giữ trọng số BASE lẫn cách đối xứng.
4. Thiết kế các lát cắt dữ liệu theo source, channel, tenant, loại sản phẩm, thời gian và grain mà không làm nhân dòng.
5. Bảo vệ mẫu số khỏi lỗi `INNER JOIN`, lọc bỏ `NULL`, dữ liệu chưa đến, duplicate, revision và taxonomy change.
6. Thực hành bằng **PostgreSQL** và **Java 17**, lập báo cáo có thể giải thích, theo dõi distribution drift và áp quality gate có kiểm soát.

## 2. Chốt grain, population và định nghĩa tỷ lệ trước khi nhóm

Không có “tỷ lệ chất lượng” chung chung. Trong ví dụ, ta đo **tỷ lệ bản ghi có số tiền hợp lệ theo một rule cố định**, tại **grain một đơn hàng logic** thuộc một snapshot đã chốt.

| Thành phần | Định nghĩa trong ví dụ |
|---|---|
| `rule_id` | `DQ-SALE-AMOUNT-VALIDITY`. |
| `rule_version` | `2026-12-v1` ở cả hai kỳ. |
| Grain | Một `logical_order_id` sau khi phân giải retry/revision. |
| Population | Tất cả logical orders thuộc hai kỳ, đã xác nhận đủ theo manifest và đến hạn SLA. |
| Segment | `source_system` trong tập `DIRECT` / `LEGACY`. |
| Tử số | Số đơn có kết luận cuối **`PASS`** của rule. |
| Mẫu số cho tỷ lệ pass quan sát | Số đơn thuộc phạm vi có kết luận cuối **`PASS/FAIL`**. |
| Mẫu số coverage | Số đơn **kỳ vọng** theo manifest, kể cả đơn chưa đến/chưa đánh giá. |
| Time window | Hai kỳ business calendar tương đương, chốt cutoff và watermark. |
| Normalization/taxonomy | Mã nguồn ổn định; nếu có rename thì ánh xạ vào taxonomy chung. |

Trong bốn dòng ví dụ, **mọi đơn kỳ vọng đều đến và được đánh giá PASS/FAIL**: BASE có 1.000 đơn, CURRENT có 1.000 đơn. Do đó tỷ lệ từ `PASS/(PASS+FAIL)` cũng bằng `PASS/EXPECTED`. **Không được tự áp giả định này cho production.**

### 2.1. Phân biệt expected, observed và evaluated

- **Expected:** đơn hàng mà manifest/sổ kiểm soát nguồn xác nhận phải có trong population.
- **Observed:** đơn hàng logic đã đến và được nhận diện theo `logical_order_id`.
- **Evaluated:** đơn hàng đã có kết luận cuối `PASS` hoặc `FAIL` cho rule.
- **Not evaluated:** đơn hàng chưa đến, không parse được, thiếu bằng chứng hoặc đang review.
- **Not applicable:** đơn hàng không thuộc phạm vi áp dụng rule theo hợp đồng (ví dụ refund có rule khác), cần loại **trước khi chốt expected scope** hoặc báo bằng trạng thái riêng.

**Không được coi dữ liệu chưa đến là `FAIL` của amount validity**, vì chưa có số tiền để chứng minh vi phạm. Nhưng cũng **không được tính chưa đến thành `PASS` hoặc âm thầm loại khỏi coverage**.

### 2.2. Điều kiện phân nhóm hợp lệ

Muốn cộng các nhóm thành toàn tập, các nhóm phải tạo một phép **phân hoạch**:

1. **Không chồng lặp:** một đơn chỉ thuộc **một** source segment ở một snapshot và grain đã chốt.
2. **Đầy đủ:** mọi đơn thuộc tập đánh giá được gán một segment hoặc nằm trong bucket missing/invalid được theo dõi.
3. **Cùng quy tắc:** hai kỳ dùng chung ý nghĩa source, rule version, đơn vị đo và cutoff.
4. **Không tự gộp nhầm:** `source_system=NULL` không tự được suy là DIRECT hay LEGACY; metadata phải được xác minh.
5. **Không đếm retry:** một đơn có ba receipt/raw rows vẫn là một logical order nếu đó là ba lần nhận cùng bản hợp lệ.

Nếu nhóm không loại trừ nhau, ví dụ một giao dịch gắn nhiều nhãn sản phẩm trong bảng quan hệ nhiều–nhiều, `SUM(group_count)` có thể lớn hơn tổng đơn thực. Phải chọn một primary category đã được phê duyệt, hoặc ghi rõ rằng metric ở grain **order–category membership** chứ không phải order.

### 2.3. Ba tỷ lệ trả lời ba câu hỏi khác nhau

Với `n_g` là số bản ghi đủ điều kiện của nhóm `g`, `a_g` là số PASS, `p_g=a_g/n_g`:

**Tỷ lệ trên toàn bộ bản ghi (micro/pooled):**

\[
R_{\mathrm{pooled}}
=\frac{\sum_g a_g}{\sum_g n_g}
=\sum_g\underbrace{\frac{n_g}{\sum_h n_h}}_{w_g}p_g.
\]

**Trung bình không trọng số của tỷ lệ nhóm (macro):**

\[
R_{\mathrm{macro}}=\frac1G\sum_{g=1}^{G}p_g.
\]

**Tỷ lệ được chuẩn hóa theo một cơ cấu cố định `w_g^*`:**

\[
R_{\mathrm{standardized}}(t;w^*)
=\sum_g w_g^*p_{g,t},
\quad\sum_gw_g^*=1.
\]

Ba công thức đều hợp lệ với **câu hỏi và population riêng**. Không gọi `AVG(p_g)` là `overall_pass_rate` nếu người dùng kỳ vọng tỷ lệ trên từng đơn.

## 3. Nhìn thẳng vào nghịch lý Simpson trong số liệu

### 3.1. Tỷ lệ từng nguồn đều đi lên

| Segment | BASE PASS/total | CURRENT PASS/total | Thay đổi tỷ lệ |
|---|---:|---:|---:|
| DIRECT | `810/900 = 90%` | `95/100 = 95%` | **+5,0 điểm %** |
| LEGACY | `50/100 = 50%` | `540/900 = 60%` | **+10,0 điểm %** |
| Toàn bộ | `860/1000 = 86%` | `635/1000 = 63,5%` | **−22,5 điểm %** |

Không nên viết “nguồn DIRECT giảm từ 810 xuống 95 PASS nên chất lượng DIRECT suy giảm”: **tử số giảm cùng quy mô nhóm**, trong khi `95/100 > 810/900`. Ngược lại, không nên viết “LEGACY từ 50 lên 540 PASS, vậy chất lượng LEGACY tăng 10,8 lần”: số lượng ghi nhận tăng 9 lần, còn tỷ lệ tăng từ 50% lên 60%.

### 3.2. Tỷ trọng cơ cấu đảo chiều

| Segment | Số BASE | Trọng số BASE | Số CURRENT | Trọng số CURRENT |
|---|---:|---:|---:|---:|
| DIRECT | 900 | `0,90` | 100 | `0,10` |
| LEGACY | 100 | `0,10` | 900 | `0,90` |
| Tổng | 1.000 | 1,00 | 1.000 | 1,00 |

```mermaid
flowchart TD
    A["BASE: 90% DIRECT + 10% LEGACY"] --> B["Pooled PASS = 86%"]
    C["CURRENT: 10% DIRECT + 90% LEGACY"] --> D["Pooled PASS = 63,5%"]
    E["DIRECT 90% -> 95% (cải thiện)"] --> F["Within-group trend: TĂNG"]
    G["LEGACY 50% -> 60% (cải thiện)"] --> F
    B --> H["KPI chung: GIẢM 22,5 điểm %"]
    D --> H
    F --> I["Phân biệt hiệu ứng chất lượng và hiệu ứng cơ cấu"]
    H --> I
```

### 3.3. Tính đúng pooled rate

Ở BASE:

\[
R_B=0{,}90(0{,}90)+0{,}10(0{,}50)
=0{,}81+0{,}05=0{,}86.
\]

Ở CURRENT:

\[
R_C=0{,}10(0{,}95)+0{,}90(0{,}60)
=0{,}095+0{,}54=0{,}635.
\]

Đây không phải lỗi chia số, và **không có nghĩa CURRENT “tệ hơn ở cả mọi nguồn”**. Nó có nghĩa **dưới cơ cấu current**, nhiều đơn thuộc nhóm có tỷ lệ pass tương đối thấp hơn.

### 3.4. Trung bình các tỷ lệ nguồn có vẻ “kể một câu chuyện khác”

Nếu lấy trung bình không trọng số:

\[
R_{\mathrm{macro},B}
=\frac{90\%+50\%}{2}=70\%.
\]

\[
R_{\mathrm{macro},C}
=\frac{95\%+60\%}{2}=77{,}5\%.
\]

Macro average tăng **7,5 điểm phần trăm**, đồng thời pooled rate giảm **22,5 điểm phần trăm**. Hai kết quả có thể cùng đúng:

- `macro` trả lời “trung bình một **nguồn** có tỷ lệ pass là bao nhiêu?”, coi DIRECT và LEGACY quan trọng như nhau.
- `pooled` trả lời “chọn ngẫu nhiên một **đơn trong population hiện tại**, xác suất thuộc nhóm PASS là bao nhiêu?”, mỗi đơn đóng góp một lần.

**Sai lầm** là đặt nhãn `quality_pass_rate_total` lên macro và diễn giải như pooled; hoặc lấy pooled để đánh giá chất lượng nội tại một nguồn mà không nói đến cơ cấu.

## 4. Cố định cơ cấu nhóm để so sánh công bằng qua hai kỳ

Một cách nhìn khác là hỏi: “Nếu **cơ cấu DIRECT/LEGACY vẫn giữ như BASE**, các tỷ lệ nhóm hiện tại sẽ tạo ra KPI bao nhiêu?”

Chọn `w^*=(0,90;\,0,10)` (trọng số nguồn ở BASE), rồi áp vào tỷ lệ CURRENT:

\[
R_{C\mid w_B}
=0{,}90(0{,}95)+0{,}10(0{,}60)
=0{,}915=91{,}5\%.
\]

Tỷ lệ chuẩn hóa current **91,5%** cao hơn tỷ lệ BASE thực tế **86%** đúng **5,5 điểm phần trăm**. Có thể nói: *với cùng cơ cấu BASE, mức cải thiện tỷ lệ nhóm tạo ra mức tăng chuẩn hóa 5,5 điểm phần trăm*.

**Không được nói CURRENT đã đạt 91,5% trong thực tế.** Đây là **phản thực tế chuẩn hóa (standardized counterfactual)**. Tỷ lệ quan sát của CURRENT vẫn là **63,5%** và phải được báo khi mô tả tình trạng của các đơn thật.

### 4.1. Phân rã đúng thứ tự: thay tỷ lệ, rồi thay cơ cấu

Viết `w_{g,B}, w_{g,C}` là tỷ trọng nhóm hai kỳ; `p_{g,B},p_{g,C}` là tỷ lệ PASS:

\[
R_C-R_B=
\underbrace{\sum_g w_{g,B}(p_{g,C}-p_{g,B})}
_{\text{thay đổi tỷ lệ nhóm, giữ cơ cấu BASE}}
+
\underbrace{\sum_g (w_{g,C}-w_{g,B})p_{g,C}}
_{\text{thay đổi cơ cấu, giữ tỷ lệ CURRENT}}.
\]

Áp vào ví dụ:

**Hiệu ứng nội bộ nhóm với cơ cấu BASE:**

\[
0{,}90(0{,}95-0{,}90)+0{,}10(0{,}60-0{,}50)
=0{,}045+0{,}010
=\boxed{+5{,}5\text{ điểm phần trăm}}.
\]

**Hiệu ứng thay đổi cơ cấu với tỷ lệ CURRENT:**

\[
(0{,}10-0{,}90)(0{,}95)
+(0{,}90-0{,}10)(0{,}60)
=-0{,}76+0{,}48
=\boxed{-28{,}0\text{ điểm phần trăm}}.
\]

Hai hiệu ứng cộng lại:

\[
+5{,}5-28{,}0
=-22{,}5\text{ điểm phần trăm}.
\]

Đây là **phân rã đại số chính xác**. Nó mô tả đóng góp theo **một thứ tự giả định**: trước hết thay tỷ lệ nhóm dưới trọng số BASE, sau đó thay trọng số sang CURRENT. Nó **không tự chứng minh nguyên nhân nhân quả** — chẳng hạn quyết định chuyển từ DIRECT sang LEGACY có thể cùng chịu tác động của mùa vụ hoặc chính sách sản phẩm.

### 4.2. Thứ tự phân rã ảnh hưởng cách gọi “đóng góp”

Nếu thay **trọng số trước**, rồi thay tỷ lệ nhóm, các thành phần sẽ khác; tổng vẫn bằng −22,5 điểm phần trăm. Để giảm phụ thuộc thứ tự, có thể dùng phân rã đối xứng (*midpoint/Shapley-style two-factor decomposition*):

\[
\Delta_{\mathrm{within}}^{sym}
=\sum_g\frac{w_{g,B}+w_{g,C}}{2}
(p_{g,C}-p_{g,B});
\]

\[
\Delta_{\mathrm{mix}}^{sym}
=\sum_g(w_{g,C}-w_{g,B})
\frac{p_{g,B}+p_{g,C}}{2}.
\]

Từ ví dụ:

\[
\Delta_{\mathrm{within}}^{sym}
=0{,}50(0{,}05)+0{,}50(0{,}10)
=\boxed{+7{,}5\text{ điểm phần trăm}};
\]

\[
\Delta_{\mathrm{mix}}^{sym}
=(-0{,}80)(0{,}925)+(0{,}80)(0{,}55)
=\boxed{-30{,}0\text{ điểm phần trăm}}.
\]

\[
+7{,}5-30{,}0=-22{,}5\text{ điểm phần trăm}.
\]

Hai cách không mâu thuẫn: chúng phân bổ phần **tương tác giữa trọng số và tỷ lệ** khác nhau. Khi báo cáo cần ghi phương pháp `decomposition_method`, trọng số tham chiếu và version; không trích `-28` ở báo cáo này, `-30` ở báo cáo khác rồi coi đó là sự thay đổi thực tế.

### 4.3. Chọn trọng số chuẩn như thế nào?

| Trọng số `w^*` | Câu hỏi hỗ trợ | Cảnh báo |
|---|---|---|
| Cơ cấu BASE | Nếu giữ cơ cấu cũ, chất lượng nguồn thay đổi thế nào? | Có thể lỗi thời nếu BASE không còn đại diện nghiệp vụ. |
| Cơ cấu CURRENT | Nếu áp cùng cơ cấu mới lên cả hai kỳ, so sánh ra sao? | Current có thể bị tác động bởi dữ liệu thiếu/đến muộn. |
| Target mix được nghiệp vụ phê duyệt | KPI chuẩn hóa theo cơ cấu khách hàng/nguồn mục tiêu. | Trọng số phải có owner, hiệu lực và tổng = 1. |
| Cơ cấu tham chiếu bên ngoài | So sánh nhiều đơn vị trên cùng một reference population. | Reference phải tương thích và có đầy đủ segment. |

Một tỷ lệ chuẩn hóa chỉ có nghĩa khi **mỗi nhóm có tỷ lệ đánh giá được** tại các kỳ, các nhóm có chung ý nghĩa và có đủ mẫu. Nếu xuất hiện nhóm mới **không có số liệu baseline**, không thể tự gán tỷ lệ 0 rồi thực hiện chuẩn hóa như thể không có vấn đề. Phải ghi `NEW_SEGMENT_NO_REFERENCE`, so trên tập common segments có nhãn giới hạn, hoặc dùng mô hình/mapping được duyệt.

## 5. Những kiểu kết luận sai ngoài Simpson’s paradox

### 5.1. Trung bình của tỷ lệ không phải tỷ lệ của tổng

Một chiến dịch có hai nguồn:

| Nguồn | Đạt | Được đánh giá | Tỷ lệ |
|---|---:|---:|---:|
| A | 9 | 10 | 90% |
| B | 100 | 200 | 50% |

`AVG(90%,50%) = 70%` là **macro source rate**, trong khi tỷ lệ trên tất cả records là `109/210 ≈ 51,90%`. Không có phép nào “đúng hơn” về mặt toán; nhãn và mục tiêu phân tích quyết định nên dùng phép nào.

### 5.2. Tử số tăng nhưng tỷ lệ giảm

Trong bộ dữ liệu chính, LEGACY có `50→540` PASS nhưng tỷ lệ chỉ `50%→60%` vì tổng đơn `100→900`. Nếu chỉ quan sát count sẽ ngộ nhận nguồn tạo ra nhiều dữ liệu chất lượng hơn theo tỷ lệ tương ứng, bỏ qua `360` đơn FAIL ở CURRENT.

### 5.3. Lọc trên bản ghi đã đạt làm mẫu số biến mất

```sql
-- SAI nếu mục tiêu là pass rate của toàn bộ expected events:
SELECT COUNT(*) AS passed_orders
FROM dq_validation_results
WHERE run_id = :run_id
  AND outcome = 'PASS';
-- Từ COUNT(PASS) không suy ra pass rate nếu không biết expected/evaluated.
```

Tương tự, lấy `AVG(amount)` rồi bỏ mọi `amount IS NULL` là cách tính trung bình trên **những giá trị có mặt**, không phải xác nhận đủ dữ liệu. Nếu NULL tập trung tại LEGACY, `AVG` hoặc phân bố current chỉ phản ánh dữ liệu đã xuất hiện và có thể có **selection bias**.

### 5.4. Chỉ nhìn `COUNT(*)` tổng làm mất dấu thiếu dữ liệu có chọn lọc

Hai ngày đều có 1.000 đơn nhưng:

- Ngày A: 900 DIRECT + 100 LEGACY.
- Ngày B: 100 DIRECT + 900 LEGACY.

Tổng count giống nhau **không bác bỏ** việc thiếu một partition DIRECT hoặc nhận nhầm nhiều partition LEGACY. Phải đối chiếu manifest, source watermark và expected IDs **theo nhóm**, không chỉ tổng ngày.

### 5.5. Đếm nhiều lần cùng một thực thể

JOIN bảng orders với order_items rồi `COUNT(*)` trên kết quả có thể đếm một đơn ba lần nếu đơn có ba dòng hàng. Nếu orders với 5 items chủ yếu thuộc LEGACY, tỷ trọng nguồn sẽ bị thổi phồng và pooled quality rate có thể lệch hướng. Không dùng `DISTINCT` tùy tiện để “sửa”: xác định grain và pre-aggregate/deduplicate dựa trên khóa có thẩm quyền.

### 5.6. Đổi taxonomy giữa hai kỳ

Nếu current đổi nhãn `LEGACY` thành `PARTNER_OLD` mà chưa mapping, hệ thống có thể báo “LEGACY biến mất, PARTNER_OLD xuất hiện”, mặc dù nguồn vẫn một. Cần **taxonomy_version**, bảng mapping có hiệu lực và quy tắc gộp/không gộp do owner phê duyệt.

### 5.7. Cắt lát dữ liệu sau khi nhìn kết quả

Có thể chia dữ liệu thành rất nhiều nhóm cho đến khi tìm được một lát cắt ủng hộ kết luận mong muốn. Đây là rủi ro **cherry-picking/multiple comparisons**. Xác định các segment có ý nghĩa và rule mục tiêu **trước** khi xem KPI, phân biệt phân tích khám phá với kết quả đã được xác nhận.

## 6. Thiết kế bộ KPI giúp người dùng không hiểu nhầm

Dashboard tối thiểu nên đặt các con số sau **cạnh nhau**:

| Metric | BASE | CURRENT | Ghi chú |
|---|---:|---:|---|
| Expected orders | 1.000 | 1.000 | Theo manifest của ví dụ. |
| Evaluated orders | 1.000 | 1.000 | Không có NOT_EVALUATED trong ví dụ. |
| Evaluation coverage | 100% | 100% | `evaluated/expected`. |
| Pooled pass rate | 86% | 63,5% | Kết quả trên cơ cấu thực tế từng kỳ. |
| DIRECT pass rate | 90% | 95% | +5 điểm %. |
| LEGACY pass rate | 50% | 60% | +10 điểm %. |
| DIRECT population share | 90% | 10% | −80 điểm %. |
| LEGACY population share | 10% | 90% | +80 điểm %. |
| Macro average of source rates | 70% | 77,5% | Hai nguồn có trọng số bằng nhau. |
| Fixed BASE-mix standardized rate | 86% | 91,5% | Giá trị giả định/counterfactual. |
| Observed pooled delta | — | −22,5 điểm % | `63,5%-86%`. |
| Within, fixed BASE-mix | — | +5,5 điểm % | Thành phần thay đổi tỷ lệ nhóm. |
| Mix effect, current rates | — | −28,0 điểm % | Thành phần thay đổi cơ cấu. |

### 6.1. Nên viết câu kết luận thế nào?

**Không nên:**

> “Tỷ lệ chung giảm 22,5% chứng tỏ hai hệ thống nguồn đều giảm chất lượng.”

Sai vì **22,5 là điểm phần trăm**, không phải mức thay đổi tương đối 22,5%; đồng thời hai tỷ lệ theo nguồn **đang tăng**.

**Không nên:**

> “Hai nguồn đã cải thiện nên chất lượng chung CURRENT đã đạt 91,5%.”

Sai vì **91,5% là tỷ lệ đã chuẩn hóa theo cơ cấu BASE**, còn observed pooled rate CURRENT vẫn là **63,5%**.

**Nên:**

> “Trong population được đánh giá đầy đủ, tỷ lệ PASS chung giảm từ 86% xuống 63,5% (−22,5 điểm phần trăm). Tuy nhiên DIRECT tăng từ 90% lên 95% và LEGACY tăng từ 50% lên 60%. Cơ cấu đơn chuyển từ 90% DIRECT sang 90% LEGACY. Khi giữ cơ cấu BASE, tỷ lệ CURRENT được chuẩn hóa đạt 91,5% (+5,5 điểm phần trăm). Cần xác minh nguyên nhân thay đổi tỷ trọng nguồn trước khi kết luận về lỗi pipeline hoặc thay đổi nghiệp vụ.”

**Điểm mấu chốt:** báo **giá trị thực, tỷ lệ theo nhóm, trọng số nhóm, standardized comparison và giới hạn bằng chứng**. Các quyết định cải thiện nguồn LEGACY vẫn quan trọng: dù tỷ lệ LEGACY đã tăng, nó đóng góp **360 đơn FAIL** ở CURRENT — nhiều nhất trong dataset.

## 7. PostgreSQL: tái hiện nghịch lý và phân rã chính xác

Ví dụ SQL này **chạy độc lập** trên PostgreSQL; các số liệu được nhập trong `VALUES` và không cần bảng bên ngoài. Bốn hàng là những **nhóm thống kê đã được kiểm chứng**, không phải bốn bản ghi đơn hàng. Với production phải chứng minh số đếm được tạo từ expected population đúng grain ở mục 8.

### 7.1. Tính tỷ lệ từng nhóm và tỷ lệ chung

```sql
WITH segment_counts(period, source_system, expected_n, pass_n) AS (
    VALUES
        ('BASE'::text,    'DIRECT'::text, 900::bigint, 810::bigint),
        ('BASE',          'LEGACY',       100::bigint,  50::bigint),
        ('CURRENT',       'DIRECT',       100::bigint,  95::bigint),
        ('CURRENT',       'LEGACY',       900::bigint, 540::bigint)
),
segment_rates AS (
    SELECT
        period, source_system, expected_n, pass_n,
        expected_n - pass_n AS fail_n,
        pass_n::numeric / NULLIF(expected_n, 0) AS pass_rate,
        expected_n::numeric /
            NULLIF(SUM(expected_n) OVER (PARTITION BY period), 0)
            AS population_weight
    FROM segment_counts
)
SELECT
    period,
    source_system,
    expected_n, pass_n, fail_n,
    ROUND(100 * pass_rate, 2) AS segment_pass_pct,
    ROUND(100 * population_weight, 2) AS segment_share_pct
FROM segment_rates
ORDER BY period, source_system;
```

Kết quả `segment_pass_pct` phải lần lượt là **90, 50, 95, 60**, trong khi `segment_share_pct` lần lượt là **90, 10, 10, 90** theo các hàng kỳ/nguồn trên.

Tính ba đại lượng mà dashboard thường dễ gộp nhầm:

```sql
WITH segment_counts(period, source_system, expected_n, pass_n) AS (
    VALUES
        ('BASE'::text,    'DIRECT'::text, 900::bigint, 810::bigint),
        ('BASE',          'LEGACY',       100::bigint,  50::bigint),
        ('CURRENT',       'DIRECT',       100::bigint,  95::bigint),
        ('CURRENT',       'LEGACY',       900::bigint, 540::bigint)
)
SELECT
    period,
    SUM(expected_n) AS total_expected,
    SUM(pass_n) AS total_pass,
    SUM(expected_n - pass_n) AS total_fail,
    ROUND(
        100 * SUM(pass_n)::numeric /
        NULLIF(SUM(expected_n), 0), 2
    ) AS pooled_pass_pct,
    ROUND(
        100 * AVG(pass_n::numeric / NULLIF(expected_n, 0)), 2
    ) AS macro_source_pass_pct
FROM segment_counts
GROUP BY period
ORDER BY period;
```

| Kỳ | Pooled pass | Macro pass | Diễn giải |
|---|---:|---:|---|
| BASE | **86,00%** | **70,00%** | DIRECT chiếm trọng số lớn; pooled cao hơn macro. |
| CURRENT | **63,50%** | **77,50%** | LEGACY chiếm trọng số lớn; pooled thấp hơn macro. |

**Lưu ý:** `AVG(pass_n / expected_n)` ở đây cố ý tính **macro source average**; nó không sai nếu dashboard thật sự muốn coi mỗi nguồn có trọng số như nhau. Sai là dùng tên `overall_record_pass_pct` hoặc gắn KPI này vào mẫu số từng đơn hàng.

### 7.2. SQL phân rã observed delta thành hiệu ứng within và mix

Khi hai kỳ có **cùng tập segment có số đếm dương**, có thể ghép bảng tỷ lệ nhóm theo `source_system` rồi tính decomposition theo công thức ở mục 4. Truy vấn sau **chỉ dùng INNER JOIN vì dataset huấn luyện đã xác nhận hai nguồn có mặt ở cả hai kỳ**.

```sql
WITH segment_counts(period, source_system, expected_n, pass_n) AS (
    VALUES
        ('BASE'::text,    'DIRECT'::text, 900::bigint, 810::bigint),
        ('BASE',          'LEGACY',       100::bigint,  50::bigint),
        ('CURRENT',       'DIRECT',       100::bigint,  95::bigint),
        ('CURRENT',       'LEGACY',       900::bigint, 540::bigint)
),
rates AS (
    SELECT
        period, source_system,
        pass_n::numeric / NULLIF(expected_n, 0) AS p,
        expected_n::numeric /
            NULLIF(SUM(expected_n) OVER (PARTITION BY period), 0)
            AS w
    FROM segment_counts
),
paired AS (
    SELECT
        b.source_system,
        b.p AS p_base, c.p AS p_current,
        b.w AS w_base, c.w AS w_current
    FROM rates AS b
    JOIN rates AS c
      ON c.source_system = b.source_system
     AND c.period = 'CURRENT'
    WHERE b.period = 'BASE'
),
components AS (
    SELECT
        SUM(w_base * p_base) AS base_pooled,
        SUM(w_current * p_current) AS current_pooled,
        SUM(w_base * p_current) AS current_fixed_base_mix,
        SUM(w_base * (p_current - p_base))
            AS within_base_weight,
        SUM((w_current - w_base) * p_current)
            AS mix_at_current_rates,
        SUM(
            ((w_base + w_current) / 2) *
            (p_current - p_base)
        ) AS symmetric_within,
        SUM(
            (w_current - w_base) *
            ((p_base + p_current) / 2)
        ) AS symmetric_mix
    FROM paired
)
SELECT
    ROUND(100 * base_pooled, 2) AS base_pct,
    ROUND(100 * current_pooled, 2) AS current_pct,
    ROUND(100 * (current_pooled - base_pooled), 2)
        AS observed_delta_pp,
    ROUND(100 * current_fixed_base_mix, 2)
        AS current_standardized_pct,
    ROUND(100 * within_base_weight, 2)
        AS within_fixed_base_pp,
    ROUND(100 * mix_at_current_rates, 2)
        AS mix_current_rates_pp,
    ROUND(100 * symmetric_within, 2)
        AS symmetric_within_pp,
    ROUND(100 * symmetric_mix, 2)
        AS symmetric_mix_pp
FROM components;
```

**Kết quả mong đợi, theo đúng thứ tự các cột:**

| Base | Current | Delta | Current standardized | Within (base weights) | Mix (current rates) | Within symmetric | Mix symmetric |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 86,00% | 63,50% | −22,50 đ.% | 91,50% | +5,50 đ.% | −28,00 đ.% | +7,50 đ.% | −30,00 đ.% |

**Không để phép `JOIN` che group mới hoặc group biến mất:** nếu CURRENT có `PARTNER` mới hoặc LEGACY không còn bản ghi, `INNER JOIN` bỏ một nguồn khỏi decomposition, khiến tổng trọng số `paired` không còn bằng 1 ở một kỳ. Khi làm production:

1. Tạo **hợp tập segment** của BASE/CURRENT qua `FULL OUTER JOIN` trên khóa taxonomy đã version hóa.
2. Báo missing/new/retired segment và tổng tỷ trọng hai phía.
3. **Không tự gán `p_g=0` khi nhóm không có denominator.** `weight=0` không có nghĩa rate=0; rate chưa xác định.
4. Chỉ tính standardized/decomposition trên tập common segment nếu có policy và ghi rõ mức **coverage của các segment chung**; hoặc dùng mapping/counterfactual model đã được phê duyệt.
5. Chặn/đánh `NOT_EVALUATED_NO_COMMON_SEGMENT` khi không thể đưa hai kỳ lên cùng một phân hoạch đáng tin.

### 7.3. Kiểm tra thuộc tính của dữ liệu nhóm

Trong production, trước decomposition phải xác nhận cho mỗi `(period,source_system)`:

- `expected_n` là số nguyên không âm và không trùng nhóm.
- `pass_n >= 0` và `pass_n <= evaluated_n <= expected_n`.
- `expected_n > 0` nếu muốn tính rate của nhóm; nếu bằng 0, giữ group và `rate = NULL`.
- Không có `NOT_EVALUATED` trong `pass_n`/`fail_n`.
- Tổng `expected_n` trên các nhóm bằng expected population của cùng period.
- Mỗi nhóm có khóa version/tenant/source đúng và không chồng lặp.

Nếu `pass_n > expected_n`, đây là lỗi xây bảng aggregate, thường do JOIN fanout hoặc đếm lặp. Không dùng `LEAST(pass_n,expected_n)` để che số sai, vì mọi decomposition sau đó đều thiếu tin cậy.

## 8. PostgreSQL: tạo báo cáo từ expected records thay vì chỉ đếm PASS

Ví dụ bốn hàng ở trên đã có `expected_n` và `pass_n` đúng. Trong hệ thống thực, phải tạo chúng từ **từng đơn hàng logic** và bảng kết quả rule đã chốt.

### 8.1. Schema và hợp đồng kết quả

Giả sử có:

```text
dq_expected_orders(
  run_id, period_label, source_system,
  tenant_id, logical_order_id, expected_batch_id
)

dq_amount_validation_results(
  run_id, period_label, source_system,
  tenant_id, logical_order_id,
  rule_id, rule_version, outcome, reason_code
)
```

Một `dq_expected_orders` phải duy nhất theo `(run_id,period_label,source_system,tenant_id,logical_order_id)`. Một kết quả cuối phải duy nhất theo **khóa ấy + `rule_id`/`rule_version`**. Lưu các attempt chạy lại vào bảng history riêng.

Trước khi đánh giá, hệ thống phải đã xác định **mỗi order thuộc một source** trong run. Nếu source không biết, giữ dòng ở nhóm `SOURCE_UNKNOWN` và ghi `NOT_EVALUATED_SOURCE` thay vì xóa khỏi expected population.

### 8.2. Tạo pooled/segment counts mà không mất dòng chưa đánh giá

```sql
WITH expected AS (
    SELECT
        run_id, period_label, source_system,
        tenant_id, logical_order_id
    FROM dq_expected_orders
    WHERE run_id = :run_id
      AND period_label IN ('BASE','CURRENT')
),
result_final AS (
    SELECT
        run_id, period_label, source_system,
        tenant_id, logical_order_id, outcome
    FROM dq_amount_validation_results
    WHERE run_id = :run_id
      AND rule_id = 'DQ-SALE-AMOUNT-VALIDITY'
      AND rule_version = :rule_version
),
joined AS (
    SELECT
        e.period_label, e.source_system, e.tenant_id,
        e.logical_order_id, r.outcome
    FROM expected AS e
    LEFT JOIN result_final AS r
      ON r.run_id = e.run_id
     AND r.period_label = e.period_label
     AND r.source_system = e.source_system
     AND r.tenant_id = e.tenant_id
     AND r.logical_order_id = e.logical_order_id
),
counts AS (
    SELECT
        period_label, source_system,
        COUNT(*) AS expected_n,
        COUNT(*) FILTER (
            WHERE outcome = 'PASS'
        ) AS pass_n,
        COUNT(*) FILTER (
            WHERE outcome = 'FAIL'
        ) AS fail_n,
        COUNT(*) FILTER (
            WHERE outcome = 'NOT_EVALUATED' OR outcome IS NULL
        ) AS not_evaluated_n
    FROM joined
    GROUP BY period_label, source_system
)
SELECT
    period_label, source_system,
    expected_n, pass_n, fail_n, not_evaluated_n,
    pass_n + fail_n AS evaluated_n,
    ROUND(
        100 * pass_n::numeric / NULLIF(pass_n + fail_n, 0),
        2
    ) AS pass_rate_among_evaluated_pct,
    ROUND(
        100 * (pass_n + fail_n)::numeric / NULLIF(expected_n, 0),
        2
    ) AS evaluation_coverage_pct,
    ROUND(
        100 * pass_n::numeric / NULLIF(expected_n, 0),
        2
    ) AS confirmed_pass_among_expected_pct
FROM counts
ORDER BY period_label, source_system;
```

**Ba cột cuối không đồng nghĩa:**

- `pass_rate_among_evaluated_pct` chỉ đo những event thực sự đã có PASS/FAIL. Nếu coverage thấp, chỉ số này có thể lạc quan do **selection bias**.
- `evaluation_coverage_pct` báo bao nhiêu expected đã được đánh giá. Nó không nói chúng đạt hay sai.
- `confirmed_pass_among_expected_pct` là tỷ lệ **đã xác nhận PASS** trong expected population, **không phải ước lượng rằng phần chưa đến là FAIL**. Các bản ghi NOT_EVALUATED chưa được kết luận.

Ví dụ một nguồn kỳ vọng **1.000** đơn, chỉ đánh giá được **800**, trong đó **760 PASS** và **40 FAIL**:

\[
\mathrm{PassAmongEvaluated}=760/800=95\%.
\]

\[
\mathrm{EvaluationCoverage}=800/1000=80\%.
\]

\[
\mathrm{ConfirmedPassAmongExpected}=760/1000=76\%.
\]

Không tuyên bố “đã đạt 95% trong toàn bộ 1.000 đơn” và cũng không tự khẳng định “24% đơn bị lỗi”. **200 đơn chưa đánh giá** chưa được xác minh; cần xử lý source presence/timeliness.

### 8.3. Vì sao `INNER JOIN` thường cho một câu chuyện sai?

```sql
-- SAI: các expected orders chưa có kết quả sẽ biến mất.
SELECT
    e.source_system,
    COUNT(*) AS looks_like_all_orders
FROM dq_expected_orders AS e
INNER JOIN dq_amount_validation_results AS r
  ON r.run_id = e.run_id
 AND r.logical_order_id = e.logical_order_id
WHERE e.run_id = :run_id
  AND r.outcome = 'PASS'
GROUP BY e.source_system;
```

Truy vấn sai này còn thiếu `period_label`, `tenant_id`, `source_system` và rule version trong JOIN, nên có nguy cơ **nối chéo hai kỳ hoặc nhiều tenant**, làm số PASS lớn hơn population. Nó cũng loại mọi FAIL và expected missing. Phải dùng khóa đầy đủ theo grain và `LEFT JOIN` expected→final result như ví dụ chuẩn.

**Một anti-pattern khác:** `COUNT(outcome='PASS')` trên PostgreSQL đếm cả biểu thức Boolean `TRUE` và `FALSE` vì cả hai đều khác NULL. Dùng `COUNT(*) FILTER (WHERE outcome='PASS')` hoặc `SUM(CASE WHEN ... THEN 1 ELSE 0 END)`.

### 8.4. Kiểm tra trùng khóa trước khi tin mọi tỷ lệ

```sql
-- Expected key phải duy nhất trong từng run/kỳ/nguồn/tenant.
SELECT
    run_id, period_label, source_system, tenant_id,
    logical_order_id, COUNT(*) AS duplicates
FROM dq_expected_orders
WHERE run_id = :run_id
GROUP BY
    run_id, period_label, source_system,
    tenant_id, logical_order_id
HAVING COUNT(*) > 1;

-- Final result cũng chỉ có đúng một kết quả cho một rule version.
SELECT
    run_id, period_label, source_system, tenant_id,
    logical_order_id, rule_id, rule_version,
    COUNT(*) AS duplicate_results
FROM dq_amount_validation_results
WHERE run_id = :run_id
GROUP BY
    run_id, period_label, source_system, tenant_id,
    logical_order_id, rule_id, rule_version
HAVING COUNT(*) > 1;
```

Hai truy vấn không phát hiện riêng **null/blank key**, cần thêm kiểm tra completeness và domain. `logical_order_id` null không được tự nhóm mọi dòng null thành một đơn logic. Chỉ sau khi preflight PASS mới báo KPI và decomposition chính thức.

### 8.5. Khi segment mới hoặc segment không có dòng

Một nhóm `source_system=PARTNER` có thể xuất hiện ở CURRENT nhưng không tồn tại ở BASE. Nếu chỉ chọn các nguồn có dữ liệu cả hai kỳ, tổng số đơn bị giảm mà người xem không biết. Cần:

1. Xác định **taxonomy hợp lệ** với effective date; phân biệt `NEW_SEGMENT` và `INVALID_SOURCE_CODE`.
2. Tạo bảng **segment universe** theo taxonomy, `CROSS JOIN` với hai kỳ để biểu diễn cả nguồn count=0.
3. Ghi `expected_n=0` và `pass_rate=NULL` cho nhóm không có population; không ép `0/0` thành 0%.
4. Báo tỷ trọng nguồn mới và độ bao phủ của common segments.
5. Không công bố chuẩn hóa toàn tập nếu thiếu group rate cần thiết; có thể mở quy trình định nghĩa baseline mới.

Trong bối cảnh dữ liệu real-time, nếu một nguồn mới bắt đầu hoạt động giữa kỳ, phải xác định thời điểm hiệu lực và mốc cutover; không đem 30 phút current của nguồn mới so thẳng 24 giờ baseline mà không tính time exposure.

## 9. Java 17: kiểm tra bộ đếm và phân rã theo nhóm có thể tái hiện

Với dữ liệu đã aggregate theo `(period,source_system)`, Java có thể tính KPI và kiểm tra các bất biến trước khi công bố. Ví dụ sau cố ý:

- Sử dụng `BigDecimal` để tính tỷ lệ và điểm phần trăm, tránh sai số từ `double` khi hiển thị.
- Phân biệt `passed`, `failed`, `notEvaluated` trong từng source.
- Không cho tính decomposition kiểu “đã đủ dữ liệu” khi vẫn còn `NOT_EVALUATED`; trả lỗi **eligibility** để orchestration ghi kết quả `NOT_EVALUATED_COVERAGE`.
- Kiểm tra **cùng tập segment** giữa hai kỳ; không im lặng bỏ nhóm mới/biến mất.
- Tính cả pooled, macro, fixed-mix và symmetric decomposition; kết quả sắp theo khóa source nên không phụ thuộc thứ tự input.

**Giới hạn đã biết:** record Java là **bảng đếm đã được xác nhận**, không có quyền suy rằng số đếm raw/expected là đúng. Data profiling, manifest reconciliation, source taxonomy và deduplication phải được thực hiện trước.

### 9.1. Bộ phân tích Java 17

```java
import java.math.BigDecimal;
import java.math.MathContext;
import java.math.RoundingMode;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.TreeSet;

public final class GroupMixQualityAnalyzer {
    private static final MathContext MC = MathContext.DECIMAL128;
    private static final BigDecimal TWO = new BigDecimal("2");
    private static final BigDecimal HUNDRED = new BigDecimal("100");

    public record GroupCounts(
        String period,
        String source,
        long expected,
        long passed,
        long failed,
        long notEvaluated
    ) {}

    public record GroupComparison(
        String source,
        BigDecimal baseRate,
        BigDecimal currentRate,
        BigDecimal baseWeight,
        BigDecimal currentWeight
    ) {}

    public record Report(
        List<GroupComparison> groups,
        long baseExpected,
        long currentExpected,
        BigDecimal basePooled,
        BigDecimal currentPooled,
        BigDecimal baseMacro,
        BigDecimal currentMacro,
        BigDecimal currentFixedBaseMix,
        BigDecimal withinFixedBaseMix,
        BigDecimal mixAtCurrentRates,
        BigDecimal symmetricWithin,
        BigDecimal symmetricMix
    ) {
        public BigDecimal observedDelta() {
            return currentPooled.subtract(basePooled);
        }
    }

    private static BigDecimal ratio(long numerator, long denominator) {
        if (denominator <= 0) {
            throw new IllegalArgumentException(
                "NOT_EVALUATED_ZERO_DENOMINATOR");
        }
        return BigDecimal.valueOf(numerator)
            .divide(BigDecimal.valueOf(denominator), MC);
    }

    private static Map<String, GroupCounts> index(
        List<GroupCounts> rows, String period
    ) {
        Map<String, GroupCounts> result = new HashMap<>();
        for (GroupCounts g : rows) {
            Objects.requireNonNull(g);
            if (!period.equals(g.period())) continue;
            if (g.source() == null || g.source().isBlank()) {
                throw new IllegalArgumentException(
                    "Missing source: not eligible for mix analysis");
            }
            if (g.expected() <= 0
                    || g.passed() < 0 || g.failed() < 0
                    || g.notEvaluated() < 0) {
                throw new IllegalArgumentException(
                    "Invalid population counts: " + g.source());
            }
            long assessed = Math.addExact(
                g.passed(), g.failed());
            long accounted = Math.addExact(
                assessed, g.notEvaluated());
            if (accounted != g.expected()) {
                throw new IllegalArgumentException(
                    "PASS+FAIL+NOT_EVALUATED != EXPECTED");
            }
            if (g.notEvaluated() != 0) {
                throw new IllegalStateException(
                    "NOT_EVALUATED_COVERAGE: " + period
                    + " / " + g.source());
            }
            if (result.putIfAbsent(g.source(), g) != null) {
                throw new IllegalArgumentException(
                    "Duplicate period/source summary");
            }
        }
        return result;
    }

    private static long total(Map<String, GroupCounts> groups) {
        long sum = 0;
        for (GroupCounts g : groups.values()) {
            sum = Math.addExact(sum, g.expected());
        }
        return sum;
    }

    public static Report analyze(List<GroupCounts> sourceCounts) {
        Objects.requireNonNull(sourceCounts);
        if (sourceCounts.isEmpty()) {
            throw new IllegalArgumentException("No groups");
        }
        for (GroupCounts g : sourceCounts) {
            if (!("BASE".equals(g.period())
                    || "CURRENT".equals(g.period()))) {
                throw new IllegalArgumentException(
                    "Unknown period in summary");
            }
        }

        Map<String, GroupCounts> base = index(sourceCounts, "BASE");
        Map<String, GroupCounts> current = index(sourceCounts, "CURRENT");
        if (base.isEmpty() || current.isEmpty()
                || !base.keySet().equals(current.keySet())) {
            throw new IllegalStateException(
                "NOT_EVALUATED_SEGMENT_SET_CHANGED");
        }

        long baseTotal = total(base);
        long currentTotal = total(current);
        List<GroupComparison> groups = new ArrayList<>();

        BigDecimal pooledBase = BigDecimal.ZERO;
        BigDecimal pooledCurrent = BigDecimal.ZERO;
        BigDecimal macroBaseSum = BigDecimal.ZERO;
        BigDecimal macroCurrentSum = BigDecimal.ZERO;
        BigDecimal standardizedCurrent = BigDecimal.ZERO;
        BigDecimal withinBase = BigDecimal.ZERO;
        BigDecimal mixCurrentRates = BigDecimal.ZERO;
        BigDecimal symmetricWithin = BigDecimal.ZERO;
        BigDecimal symmetricMix = BigDecimal.ZERO;

        // TreeSet giúp thứ tự nhóm ổn định khi input được shuffle.
        Set<String> sources = new TreeSet<>(base.keySet());
        for (String source : sources) {
            GroupCounts b = base.get(source);
            GroupCounts c = current.get(source);
            BigDecimal pb = ratio(b.passed(), b.expected());
            BigDecimal pc = ratio(c.passed(), c.expected());
            BigDecimal wb = ratio(b.expected(), baseTotal);
            BigDecimal wc = ratio(c.expected(), currentTotal);

            groups.add(new GroupComparison(source, pb, pc, wb, wc));
            pooledBase = pooledBase.add(wb.multiply(pb, MC));
            pooledCurrent = pooledCurrent.add(wc.multiply(pc, MC));
            macroBaseSum = macroBaseSum.add(pb);
            macroCurrentSum = macroCurrentSum.add(pc);

            standardizedCurrent = standardizedCurrent.add(
                wb.multiply(pc, MC));
            BigDecimal deltaP = pc.subtract(pb);
            BigDecimal deltaW = wc.subtract(wb);

            withinBase = withinBase.add(
                wb.multiply(deltaP, MC));
            mixCurrentRates = mixCurrentRates.add(
                deltaW.multiply(pc, MC));

            BigDecimal avgWeight = wb.add(wc)
                .divide(TWO, MC);
            BigDecimal avgRate = pb.add(pc)
                .divide(TWO, MC);
            symmetricWithin = symmetricWithin.add(
                avgWeight.multiply(deltaP, MC));
            symmetricMix = symmetricMix.add(
                deltaW.multiply(avgRate, MC));
        }

        BigDecimal sourceCount = BigDecimal.valueOf(groups.size());
        return new Report(
            List.copyOf(groups), baseTotal, currentTotal,
            pooledBase, pooledCurrent,
            macroBaseSum.divide(sourceCount, MC),
            macroCurrentSum.divide(sourceCount, MC),
            standardizedCurrent,
            withinBase, mixCurrentRates,
            symmetricWithin, symmetricMix);
    }

    // Hiển thị tỷ lệ x100 và thay đổi theo điểm phần trăm.
    public static String pct(BigDecimal fraction) {
        return fraction.multiply(HUNDRED)
            .setScale(2, RoundingMode.HALF_UP) + "%";
    }

    public static String percentagePoints(BigDecimal delta) {
        return delta.multiply(HUNDRED)
            .setScale(2, RoundingMode.HALF_UP) + " pp";
    }
}
```

### 9.2. Đối chiếu cùng bốn nhóm số liệu

```java
import java.util.List;

class GroupMixQualityDemo {
    public static void main(String[] args) {
        var groups = List.of(
            new GroupMixQualityAnalyzer.GroupCounts(
                "BASE", "DIRECT", 900, 810, 90, 0),
            new GroupMixQualityAnalyzer.GroupCounts(
                "BASE", "LEGACY", 100, 50, 50, 0),
            new GroupMixQualityAnalyzer.GroupCounts(
                "CURRENT", "DIRECT", 100, 95, 5, 0),
            new GroupMixQualityAnalyzer.GroupCounts(
                "CURRENT", "LEGACY", 900, 540, 360, 0)
        );
        var report = GroupMixQualityAnalyzer.analyze(groups);

        System.out.println(
            GroupMixQualityAnalyzer.pct(report.basePooled()));
        // 86.00%
        System.out.println(
            GroupMixQualityAnalyzer.pct(report.currentPooled()));
        // 63.50%
        System.out.println(
            GroupMixQualityAnalyzer.percentagePoints(
                report.observedDelta()));
        // -22.50 pp
        System.out.println(
            GroupMixQualityAnalyzer.pct(
                report.currentFixedBaseMix()));
        // 91.50%
        System.out.println(
            GroupMixQualityAnalyzer.percentagePoints(
                report.withinFixedBaseMix()));
        // 5.50 pp
        System.out.println(
            GroupMixQualityAnalyzer.percentagePoints(
                report.mixAtCurrentRates()));
        // -28.00 pp
        System.out.println(
            GroupMixQualityAnalyzer.percentagePoints(
                report.symmetricWithin()));
        // 7.50 pp
        System.out.println(
            GroupMixQualityAnalyzer.percentagePoints(
                report.symmetricMix()));
        // -30.00 pp

        for (var g : report.groups()) {
            System.out.println(
                g.source() + ": BASE="
                + GroupMixQualityAnalyzer.pct(g.baseRate())
                + ", CURRENT="
                + GroupMixQualityAnalyzer.pct(g.currentRate()));
        }
    }
}
```

### 9.3. Những kiểm thử cần có trước khi dùng trong production

| Kiểm thử | Kết quả mong đợi |
|---|---|
| Shuffle bốn GroupCounts. | Kết quả numeric và thứ tự nhóm ổn định. |
| Đổi CURRENT LEGACY từ `passed=540` sang 550 và `failed=350`. | Tỷ lệ CURRENT LEGACY tăng thành `550/900`; toàn bộ decomposition được tính lại. |
| Một nhóm `pass_n > expected_n`. | **Reject** số đếm; không tự clip kết quả. |
| Một nhóm có `notEvaluated > 0`. | `NOT_EVALUATED_COVERAGE`; cần dashboard partial/coverage riêng. |
| Thêm nguồn `PARTNER` chỉ trong CURRENT. | `NOT_EVALUATED_SEGMENT_SET_CHANGED`; không tự bỏ nhóm. |
| Gỡ mọi DIRECT tại CURRENT. | Không tính rate DIRECT từ `0/0`; cần cách xử lý segment biến mất. |
| Hai hàng cùng `CURRENT/LEGACY`. | Reject duplicate group; không để source bị đếm đôi. |
| Đổi số thứ tự group nhưng giữ counts. | Same result; không có `min/max` tùy tiện. |
| Đổi `rule_version` giữa hai kỳ mà không mapping. | **Chặn từ orchestration**, Java không thể tự biết semantic change. |
| Lưu `0.055` dưới tên `5.5% change`. | Sai đơn vị nếu đây là chênh lệch rate; phải trình bày **+5,5 điểm phần trăm**. |

### 9.4. Giới hạn của bộ phân tích

1. Chương trình Java cố tình yêu cầu **đầy đủ expected population và cùng tập source** để có thể đối chiếu trực tiếp với ví dụ SQL. Một pipeline thực có thể báo pooled/coverage tạm cho batch chưa đủ nhưng **không được công bố decomposition đầy đủ** từ phần vắng.
2. `GroupCounts` không mang `tenant_id`, cutoff hay taxonomy version vì ví dụ chỉ có một tenant và một policy đã chốt. Production cần đưa các trường scope/version vào khóa nhóm, metadata kết quả và kiểm tra compatibility.
3. Dùng `BigDecimal` không chứng minh nguồn đúng. Nếu `expected`/`passed` được tạo từ JOIN nhân bản hoặc dựa trên manifest thiếu, kết quả toán học vẫn đúng với dữ liệu sai.
4. Các giá trị decomposition là **đại số mô tả**, không cho phép kết luận một thay đổi hành vi hay chính sách đã gây ra bao nhiêu phần trăm KPI nếu không có thiết kế nhân quả phù hợp.
5. Với nhóm rất nhỏ, một thay đổi từ `1/2` lên `2/2` làm tăng 50 điểm phần trăm dù chỉ một sự kiện khác. Luôn báo **số đếm và mức tin cậy/độ bất định**, không chỉ phần trăm.

## 10. Chẩn đoán cơ cấu thay đổi, đừng đoán nguyên nhân từ số tổng

### 10.1. Trước hết đo chính cơ cấu nguồn

Tỷ trọng DIRECT/LEGACY ở hai kỳ:

```text
BASE:     DIRECT 0.90 | LEGACY 0.10
CURRENT:  DIRECT 0.10 | LEGACY 0.90
```

Độ lệch phân bố **Total Variation Distance (TVD)** trên hai nhóm:

\[
\mathrm{TVD}_{source}
=\frac12(|0{,}90-0{,}10|+|0{,}10-0{,}90|)
=\boxed{0{,}80}.
\]

Đây là một **mix shift rất lớn trong ví dụ**, giải thích vì sao nên phân rã trước khi nói “chất lượng của mỗi nguồn suy giảm”. Tuy nhiên, **TVD = 0,80 không chứng minh** tỷ trọng đổi vì thay đổi nghiệp vụ; cũng có thể do sự kiện DIRECT chưa đến, đổi tên source, nhân bản LEGACY, đổi scope hoặc lỗi batch.

Kiểm tra lần lượt:

1. **Population count:** có đủ expected logical orders theo nguồn không?
2. **Source watermark:** các nguồn có cùng độ hoàn tất theo event time, ingestion time và SLA?
3. **Taxonomy/version:** source code có đổi tên, merge hoặc split giữa kỳ?
4. **Source/event IDs:** có retry, CDC revision hoặc nhiều receipt cho một đơn?
5. **Business scope:** đã tính cùng event type, tenant, currency, product portfolio và geographic region?
6. **Seasonality:** hai kỳ có cùng business calendar, thứ trong tuần, ngày lễ, campaign và khoảng thời gian hoạt động?
7. **Downstream filters:** có filter mới loại một loại đơn, hoặc JOIN làm mất/nhân một nhóm?

### 10.2. Khi KPI thay đổi mà mix không đổi

Nếu cơ cấu nguồn cố định ở `w_B=w_C`, hiệu ứng mix bằng 0. Khi đó:

\[
R_C-R_B=\sum_g w_g(p_{g,C}-p_{g,B}).
\]

Đây là trường hợp dễ diễn giải hơn về **thay đổi tỷ lệ nhóm**, nhưng vẫn không tự chứng minh nguyên nhân. Chẳng hạn trong DIRECT có thể đã thay đổi cơ cấu sản phẩm, nên tỷ lệ DIRECT cải thiện không nhất thiết là do sửa quy tắc DQ. Cần nhìn phân đoạn sâu hơn nếu có cơ sở nghiệp vụ.

### 10.3. Khi KPI chung không đổi mà lỗi nội bộ vẫn xảy ra

Một kỳ có thể gặp:

- DIRECT giảm chất lượng;
- LEGACY tăng chất lượng;
- Cơ cấu hai nhóm đổi theo hướng bù trừ;
- Tổng pooled rate **không thay đổi**.

Nếu quality gate chỉ cảnh báo khi pooled rate đổi quá ngưỡng, nó sẽ bỏ qua một nhóm xuống cấp nghiêm trọng. Vì thế phải có **threshold tổng thể lẫn threshold theo source**, cùng điều kiện min sample. Một sự thay đổi phân bố không nhất thiết phải làm đổi trung bình, và một trung bình không đổi không đồng nghĩa các nhóm ổn định.

### 10.4. Phân tầng nhiều mức — Simpson’s paradox có thể lặp lại

Ngay cả khi DIRECT và LEGACY đều cải thiện, trong mỗi source còn có các chiều:

- `tenant_id` hoặc khách hàng;
- `country/region` và timezone;
- `channel` bán hàng;
- `product_family` và sản phẩm mới/cũ;
- `event_type` (SALE/REFUND);
- `account_age` hoặc cohort đăng ký;
- `schema_version` và `source_release`.

Ví dụ nguồn DIRECT tăng tỷ lệ PASS vì cơ cấu đơn chuyển từ sản phẩm khó kiểm tra sang sản phẩm dễ kiểm tra. Một kết luận “DIRECT đã tự cải thiện chất lượng xử lý” vẫn có thể sai nếu không phân tầng theo loại sản phẩm hoặc thời gian.

**Không phân tầng vô hạn:** nhóm càng nhỏ càng dễ có số mẫu không đủ, kết quả dao động mạnh và nguy cơ chọn lát cắt có lợi. Dựa vào **causal context/thiết kế hệ thống** để chọn segment, công bố các lát cắt đã định trước và báo uncertainty.

### 10.5. Correlation, confounding và nhân quả

Phân rã `+5,5/-28,0 điểm phần trăm` chỉ là **một phép đồng nhất đại số**:

- Nó mô tả điều gì xảy ra nếu giữ `w_B` khi thay `p_g`, rồi dùng `w_C`.
- Nó **không** chứng minh rằng việc chuyển đơn sang LEGACY **gây ra** đúng 28 điểm phần trăm giảm chất lượng.
- Tỷ lệ nguồn có thể chịu ảnh hưởng của loại sản phẩm, quy trình, thời gian, vùng, khách hàng và mức rủi ro của hồ sơ. Những biến ấy đồng thời ảnh hưởng tới cơ cấu và pass rate.

Nếu mục tiêu là **quyết định chính sách** (“Chuyển traffic sang LEGACY có làm giảm chất lượng không?”), cần thiết kế thực nghiệm, đối sánh nhóm tương đồng hoặc phương pháp nhân quả với giả định rõ. Không tự chuyển một báo cáo DQ mô tả thành bằng chứng tác động của chiến lược kinh doanh.

## 11. Quality gate: chặn đúng lỗi, không chặn mọi thay đổi tỷ trọng

### 11.1. Ba lớp kết luận độc lập

| Lớp | Giá trị minh họa | Câu hỏi |
|---|---|---|
| **Input/data readiness** | `PASS, FAIL, NOT_EVALUATED` | Snapshot có đủ expected records, đúng schema/rule và grain để đánh giá? |
| **Metric signal** | `POOLED_DROP, WITHIN_IMPROVEMENT, MIX_SHIFT, NOT_FLAGGED` | Tổng tỷ lệ, từng nguồn và trọng số đang thay đổi thế nào? |
| **Business disposition** | `VERIFIED_BUSINESS_SHIFT, PIPELINE_DEFECT, REVIEW_PENDING, INCONCLUSIVE` | Nguyên nhân có bằng chứng nào? |

Trong ví dụ chính:

- `input_readiness = PASS` theo giả định tất cả 1.000 đơn mỗi kỳ đều đánh giá được.
- `pooled_signal = DROP_22_5_PP`, `within_direct=IMPROVED`, `within_legacy=IMPROVED`.
- `mix_signal = SHIFT_TO_LEGACY`, TVD trên tỷ trọng nguồn = **0,80**.
- `business_disposition` **chưa thể kết luận chỉ từ bảng số**; cần xác minh manifest/source mix/business changes.

**Không có mâu thuẫn** khi pooled rate dưới ngưỡng business nhưng tỷ lệ theo từng nguồn vẫn tăng: một chỉ số đo **rủi ro hiện hữu trong dữ liệu current**, một chỉ số đo **thay đổi năng lực theo nhóm**.

### 11.2. Bảng phản ứng có kiểm soát

| Tình huống | Quyết định đề xuất | Bằng chứng cần |
|---|---|---|
| Current mất nguồn DIRECT, manifest còn thiếu, coverage thấp. | `NOT_EVALUATED / HOLD` trước khi công bố kết luận drift. | Expected IDs, partition status, watermark và SLA. |
| Từng nguồn đều cải thiện, pooled giảm do mix shift đã được business xác nhận. | `ALLOW + WATCH` hoặc hạn chế theo mức tác động; **không xóa cảnh báo pooled**. | Source releases, kế hoạch chuyển traffic, số FAIL tuyệt đối. |
| Tỷ lệ DIRECT giảm mạnh dù pooled không đổi. | Cảnh báo nhóm DIRECT, ưu tiên điều tra. | Source contract, sample count, attribute reasons. |
| Trùng event ID/nhân bản record làm trọng số LEGACY tăng. | `BLOCK/QUARANTINE` phần ảnh hưởng, sửa deduplication. | Raw event IDs, payload fingerprint, source version. |
| Đổi tên LEGACY→PARTNER_OLD chưa mapping. | `NOT_EVALUATED_TAXONOMY_MISMATCH`. | Mapping, taxonomy version/effective date. |
| Một nhóm mới có 1 event và pass rate 100%. | Không tự cho chất lượng hoàn hảo hoặc standardization. | Min sample count, common segment coverage. |
| Pooled và mọi nhóm đều tăng nhưng rủi ro tài chính có một FAIL nghiêm trọng. | Rule severity riêng có thể chặn một record/partition. | Lỗi cụ thể, tác động, giá trị tiền và consumer. |

### 11.3. Không bỏ qua mức độ nghiêm trọng của bản ghi

`PASS rate` cân bằng số lượng bản ghi, **không đo giá trị tiền bị ảnh hưởng**. Một nguồn có 1% FAIL nhưng các bản ghi FAIL là chứng từ giá trị rất lớn có thể gây tác động lớn hơn nguồn có 20% FAIL ở các giao dịch nhỏ.

Vì vậy ngoài pass rate, có thể tính:

- `affected_amount` và `affected_amount_share` trên bản ghi FAIL khi amount hợp lệ và việc dùng amount không tạo thiên lệch.
- `critical_failure_count` theo severity của rule.
- `consumer_impact`: nguồn nào phục vụ thanh toán, kế toán, phân quyền hoặc báo cáo quan trọng?
- `age_of_unresolved_records` và `review_backlog` khi có bản ghi chưa đánh giá.

Không tự đổi định nghĩa pooled pass rate thành “tỷ lệ theo số tiền” mà vẫn dùng tên cũ. Nếu sử dụng **value-weighted rate**, cần ghi mẫu số, ý nghĩa, số âm/NULL, đơn vị tiền và quy tắc ngoại lệ; với amount sai, trọng số tự nó có thể không đáng tin.

## 12. Quy trình vận hành và điều tra một KPI trái chiều

```mermaid
flowchart TD
    A["KPI pooled đổi / dashboard cảnh báo"] --> B["Xác minh expected, evaluated và cutoff"]
    B --> C{"Coverage, rule version, grain hợp lệ?"}
    C -->|Không| D["NOT_EVALUATED + sửa nguồn/JOIN/snapshot"]
    C -->|Có| E["Tính pass rate + source share theo từng kỳ"]
    E --> F["Kiểm tra Simpson, macro vs pooled"]
    F --> G["Cố định mix tham chiếu + phân rã delta"]
    G --> H["Kiểm tra source mix drift, segment mới, nested groups"]
    H --> I{"Xác minh nguyên nhân?"}
    I -->|Lỗi pipeline| J["QUARANTINE + sửa + replay"]
    I -->|Thay đổi nghiệp vụ| K["VERIFIED_SHIFT + vẫn giám sát pooled"]
    I -->|Chưa đủ| L["REVIEW_PENDING + owner/SLA"]
    D --> M["Metrics, evidence, publish gate"]
    J --> M
    K --> M
    L --> M
```

### 12.1. Các bước theo thứ tự

1. **Chốt kết quả đang nói tới:** rule nào, đánh giá cột gì, ở grain nào, snapshot và cutoff nào?
2. **Đếm expected/observed/evaluated/not evaluated:** có mất dữ liệu, lọc sai, batch đến muộn, partial failure không?
3. **Kiểm tra chất lượng các khóa:** có duplicate, join fanout, nhiều source gán cùng một order, null source code không?
4. **Kiểm tra rule và taxonomy version:** hai kỳ có thực sự so cùng hợp đồng và cùng định nghĩa nguồn?
5. **Tính pooled đúng mẫu số**, sau đó xuất bảng từng nhóm gồm `expected_n`, `pass_n`, `fail_n`, `coverage` và `source_share`.
6. **So macro/pooled/standardized**, giải thích câu hỏi mà mỗi KPI trả lời.
7. **Phân rã delta theo quy ước đã phê duyệt**, lưu phương pháp và trọng số.
8. **Đào sâu các nhóm đáng chú ý**, nhưng tránh cherry-picking và nhóm quá nhỏ.
9. **Đối chiếu nguồn nghiệp vụ và pipeline:** kế hoạch chuyển traffic, chiến dịch, release, queue, manifest, audit logs.
10. **Quyết định quality gate**, ghi reviewer, phạm vi, severity và evidence; không tự thay dữ liệu để KPI đẹp hơn.
11. **Replay có version khi dữ liệu/policy thay đổi**, giữ kết quả cũ để giải thích khác biệt.

### 12.2. Đừng chặn việc học từ lỗi bằng cách “làm đẹp dashboard”

Các phương pháp sai:

- Đổi mẫu số từ `expected` sang `evaluated` mà không công bố coverage.
- Bỏ hết LEGACY khỏi report để pooled không còn giảm.
- Dùng `AVG(group_rate)` làm `overall` nhưng không đổi tên metric.
- Gộp DIRECT/LEGACY thành một nhãn sau khi phát hiện Simpson’s paradox.
- Chọn nguồn có tỷ lệ cao nhất làm reference “tự nhiên” mà không có policy.
- Cập nhật baseline weights bằng chính current rồi gọi nó là “fixed mix”, khiến comparison không còn cố định.
- Xóa các nhóm có `expected_n=0` hoặc `notEvaluated>0` mà không báo sự vắng mặt.
- Chọn `MIN/MAX` event khi trùng ID, hoặc `COUNT(DISTINCT ...)` để che một key có payload mâu thuẫn.

Những cách này có thể làm tỷ lệ trông tốt hơn nhưng **giảm khả năng tin cậy của dữ liệu và làm mất bằng chứng**.

### 12.3. Data drift không đồng nghĩa concept drift

Trong thuật ngữ phân tích, tỷ trọng nguồn thay đổi là **thay đổi phân bố của một biến quan sát** `P(source)`. Các tỷ lệ `P(PASS|source)` trong ví dụ cũng thay đổi. Tuy nhiên:

- Drift tỷ trọng nhóm chưa chứng minh quan hệ nguyên nhân giữa source và khả năng PASS.
- Một mô hình machine learning có thể gặp covariate/label/concept drift theo định nghĩa riêng, nhưng từ dashboard DQ chỉ gồm pass counts không thể mặc nhiên kết luận **concept drift của model**.
- Nếu muốn đánh giá hiệu năng mô hình hoặc tác động chính sách, cần nhãn đúng, thiết kế thời gian, population và phương pháp kiểm định phù hợp.

### 12.4. Audit metadata

```text
run_id / comparison_id / snapshot_base_id / snapshot_current_id
period_base_start/end / period_current_start/end
as_of / knowledge_cutoff / evaluated_at
tenant_id / event_type / source_system / source_taxonomy_version
rule_id / rule_version / expected_manifest_version
logical_grain / dedupe_policy_version / normalization_version
expected_n / observed_n / evaluated_n / not_evaluated_n
pass_n / fail_n / source_share / source_pass_rate
pooled_base / pooled_current / macro_base / macro_current
reference_weight_version / current_fixed_mix_rate
decomposition_method / within_effect_pp / mix_effect_pp
population_mix_tvd / min_sample_count / threshold_version
quality_gate / business_disposition / evidence_reference
owner / reviewer / reviewed_at / replay_parent_run
```

Phân quyền với raw identifiers và dữ liệu nhạy cảm; chỉ công bố số liệu nhóm sau kiểm tra rủi ro lộ danh tính ở nhóm có rất ít bản ghi. Không lưu PII vô hạn chỉ vì muốn kiểm toán.

### 12.5. Reproduce so với re-evaluate

**Reproduce**: cố định raw snapshot/manifest, taxonomy, rule version, cutoff, deduplication, denominators và `reference_weight_version` để tái tạo số đo của run đã báo.

**Re-evaluate**: khi DIRECT gửi thêm partition, LEGACY có correction, taxonomy được phê duyệt thay đổi, hoặc business mix target mới được duyệt, tạo **run mới**. Phải lưu:

- Phân bố/tỷ lệ trước và sau thay đổi;
- Nguyên nhân thay đổi `expected_n`, `pass_n`, `segment weights`;
- Khác biệt do bổ sung dữ liệu hay do đổi định nghĩa rule;
- Những báo cáo/consumer cần backfill và cách giải thích kết quả cũ.

Không âm thầm ghi đè run cũ khiến lịch sử trông như “không từng xảy ra cảnh báo”.

## 13. Bài thực hành: tránh kết luận từ KPI tổng hợp

Các bài tập dùng bảng bốn nhóm ở mục 1. Đây là **số liệu giả lập**, có đủ 1.000 logical orders mỗi kỳ, cùng rule validity và source taxonomy, không có NOT_EVALUATED trừ khi đề bài thay đổi. Người học cần ghi **công thức, tử số/mẫu số, đơn vị phần trăm/điểm phần trăm và cách diễn giải**.

### Bài 1 — Tính lại bốn tỷ lệ và nhận diện nghịch lý

1. Tính số FAIL của DIRECT và LEGACY từng kỳ.
2. Tính pooled pass rate BASE/CURRENT từ `SUM(pass_n)/SUM(expected_n)`.
3. Tính macro average từ tỷ lệ DIRECT/LEGACY mỗi kỳ.
4. Tính thay đổi tỷ lệ từng nguồn theo **điểm phần trăm**.
5. Tính thay đổi pooled rate theo điểm phần trăm; nếu tính mức thay đổi **tương đối** so với BASE thì kết quả là bao nhiêu phần trăm?
6. Vì sao “mọi nguồn đều cải thiện, vậy tỷ lệ đạt chung phải tăng” là kết luận sai?
7. Nếu một báo cáo lấy `AVG(source_pass_pct)` và đặt nhãn `pass_rate_all_orders`, cần sửa tên metric hay công thức?

### Bài 2 — Cố định trọng số và phân rã

1. Tính tỷ trọng DIRECT/LEGACY theo số đơn ở mỗi kỳ.
2. Dùng tỷ trọng BASE làm trọng số cố định; tính tỷ lệ CURRENT chuẩn hóa và delta so với BASE.
3. Tách observed delta thành hiệu ứng within-group theo trọng số BASE và mix theo tỷ lệ CURRENT.
4. Tính phân rã đối xứng theo trung bình trọng số và trung bình tỷ lệ.
5. Dùng **trọng số CURRENT** cho cả hai kỳ, tính tỷ lệ BASE theo cơ cấu CURRENT và chênh lệch CURRENT so với mức ấy.
6. Giải thích vì sao hai cách tách thành phần khác nhau nhưng tổng delta bằng nhau.
7. Có được kết luận thay đổi nguồn đã **gây ra** toàn bộ hiệu ứng mix theo nghĩa nhân quả không?

### Bài 3 — Đọc bảng nguồn và câu kết luận vận hành

1. Một báo cáo viết: “LEGACY đã cải thiện vì PASS tăng từ 50 lên 540, tức tăng 980%”. Vì sao cách diễn giải này không phản ánh đúng chất lượng theo tỷ lệ?
2. Một báo cáo khác viết: “CURRENT chất lượng 91,5%”. Thiếu điều kiện gì trong câu này?
3. Dùng **hai câu** để mô tả kết quả quan sát và kết quả chuẩn hóa mà không làm người đọc nhầm.
4. Nếu mục tiêu consumer là **số bản ghi FAIL thực tế phải xử lý**, nên xem metric nào ngoài within-group improvement?
5. Nếu business đã phê duyệt chuyển 800 đơn từ DIRECT sang LEGACY, có nên tắt mọi cảnh báo pooled rate vì mix shift hợp lệ không?
6. Nếu vấn đề chính là **làm giảm số lỗi bị ảnh hưởng tài chính**, tỷ lệ PASS theo số đơn có đủ để ưu tiên mọi trường hợp không?

### Bài 4 — PostgreSQL và Java 17

1. Chạy SQL `segment_counts` ở mục 7.1. Vì sao `AVG(pass_n::numeric/expected_n)` khác với `SUM(pass_n)/SUM(expected_n)`?
2. Chạy SQL decomposition mục 7.2, xác minh `+5,5 + (−28,0) = −22,5` và `+7,5 + (−30,0) = −22,5`.
3. Đảo thứ tự bốn `GroupCounts` trong Java. Kết quả có thay đổi không?
4. Thêm `CURRENT/PARTNER expected=10, passed=10, failed=0`, nhưng BASE không có PARTNER. Java phải báo gì và vì sao?
5. Tạo duplicate `CURRENT/LEGACY` trong bảng đếm. Có được phép `DISTINCT` để “dọn” lỗi không?
6. Chạy phép tổng hợp từ `dq_expected_orders` với một số event chưa có final result. Chúng có bị loại khỏi mẫu số `expected_n` không?
7. Viết một truy vấn `HAVING` tìm source có nhiều hơn một kết quả cuối trên cùng `(run_id,period,tenant,logical_order_id,rule_id,rule_version)`.

### Bài 5 — Mẫu số, coverage và missingness có chọn lọc

Một nguồn có:

```text
Expected logical orders:         1.000
Observed logical orders:           800
PASS among evaluated:             760
FAIL among evaluated:              40
NOT_EVALUATED or missing:         200
```

1. Tính `pass_rate_among_evaluated`, `evaluation_coverage` và `confirmed_pass_among_expected`.
2. Có được ghi rằng “95% trong 1.000 đơn đã đạt” không?
3. Nếu 200 đơn thiếu đều là đơn hàng giá trị cao thuộc LEGACY, việc tính observed pass rate có thể lệch thế nào?
4. Giả sử tất cả 200 đơn khi đến cuối cùng đều PASS; pooled pass rate cuối kỳ sẽ thành bao nhiêu? Nếu tất cả đều FAIL thì bao nhiêu?
5. Có được nói 200 đơn chưa được đánh giá là “200 đơn lỗi amount” không?
6. Nếu số observed events bằng expected count nhưng ID không khớp, liệu completeness đã chắc chắn PASS không?
7. Trong những điều kiện nào một query `INNER JOIN` khiến tỷ lệ chất lượng có vẻ tăng dù nguồn thực tế đang mất dữ liệu?

### Bài 6 — Segment mới, phân nhóm chồng lặp và sample bias

1. Kỳ CURRENT có thêm nguồn PARTNER, kỳ BASE không có. Vì sao không được tự gán `p_{PARTNER,BASE}=0` để tính decomposition?
2. Một order có cả hai category `DIGITAL` và `GIFT` trong bảng many-to-many; nếu cùng đếm ở hai nhóm, `SUM(group_n)` có thể sai thế nào?
3. Một source chỉ có 2 đơn và đều PASS. Có nên dùng `100%` của source ấy để khẳng định nó đáng tin hơn nguồn có 950/1000 PASS không?
4. Nếu chỉ chọn những nhóm mà pass rate đi lên để chứng minh “hệ thống đã cải thiện”, có nguy cơ phương pháp nào?
5. Nếu mọi nhóm theo source đều cải thiện, có thể vẫn có một nhóm `(source,product_type)` giảm không? Vì sao?
6. Để tách **business mix shift** khỏi **pipeline defect**, cần chứng cứ ở cấp manifest, mapping, watermark và business process nào?

### Bài 7 — Thiết kế dashboard và quality gate

Hãy đề xuất một bảng `dq_quality_mix_comparisons` có khóa cuối `(run_id,rule_id,rule_version,segment_taxonomy_version,decomposition_version)`, cùng bảng chi tiết `dq_quality_mix_segments`. Trả lời:

1. Nêu tối thiểu 12 trường metadata cần lưu để tái hiện kết quả.
2. Thiết kế alert cho **pooled rate giảm**, **một nhóm giảm**, **population share biến động** và **coverage thấp**.
3. Điều kiện nào trả `NOT_EVALUATED` thay vì `PASS`/`NO_DRIFT`?
4. Một thay đổi nguồn đã được business xác nhận hợp lệ có được xóa khỏi metric drift không?
5. Khi sửa source mapping hoặc nạp thêm partition đến muộn, cách nào giữ lịch sử run trước và sau?
6. Viết một đoạn diễn giải cho nhà quản lý, tránh hai lỗi: đánh đồng điểm phần trăm với phần trăm tương đối, và khẳng định nhân quả không có bằng chứng.

## 14. Đáp án và lời giải đối chiếu

### 14.1. Bài 1 — Tỷ lệ theo nguồn và tỷ lệ tổng

| Kỳ/nguồn | PASS | FAIL | Tổng | Rate |
|---|---:|---:|---:|---:|
| BASE/DIRECT | 810 | 90 | 900 | 90% |
| BASE/LEGACY | 50 | 50 | 100 | 50% |
| CURRENT/DIRECT | 95 | 5 | 100 | 95% |
| CURRENT/LEGACY | 540 | 360 | 900 | 60% |

Pooled `86% → 63,5%`, thay đổi **−22,5 điểm phần trăm**. Macro `70% → 77,5%`, thay đổi **+7,5 điểm phần trăm**. Trong từng nguồn: DIRECT **+5**, LEGACY **+10 điểm phần trăm**.

Thay đổi **tương đối** của pooled rate so với BASE:

\[
\frac{63{,}5\%-86\%}{86\%}
\approx-26{,}16\%.
\]

Do vậy “giảm 22,5%” là cách nói **mơ hồ/sai đơn vị** nếu ý là chênh lệch rate; chuẩn là “giảm **22,5 điểm phần trăm**” hoặc “giảm khoảng **26,16% tương đối** so với mức 86% ban đầu”.

Macro không sai nếu metric là trung bình theo nguồn, nhưng không được gọi nó là tỷ lệ trên tất cả đơn. Cơ cấu BASE bị DIRECT chi phối, CURRENT bị LEGACY chi phối; hai xu hướng theo nhóm và pooled có thể trái chiều.

### 14.2. Bài 2 — Chuẩn hóa và phân rã

Tỷ trọng BASE: `DIRECT=0,90`, `LEGACY=0,10`. CURRENT: `DIRECT=0,10`, `LEGACY=0,90`.

```text
Observed BASE pooled:                 86.0%
Observed CURRENT pooled:              63.5%
Observed delta:                      -22.5 điểm %

CURRENT với trọng số BASE:            91.5%
Within khi giữ trọng số BASE:         +5.5 điểm %
Mix khi áp tỷ lệ CURRENT:            -28.0 điểm %
Tổng:                                 -22.5 điểm %

Đối xứng:
Within symmetric:                     +7.5 điểm %
Mix symmetric:                       -30.0 điểm %
Tổng:                                 -22.5 điểm %
```

Nếu giữ trọng số CURRENT khi tính BASE:

\[
R_{B\mid w_C}
=0{,}10(0{,}90)+0{,}90(0{,}50)
=0{,}54=54\%.
\]

CURRENT vẫn 63,5% ⇒ **within effect theo cơ cấu CURRENT = +9,5 điểm phần trăm**. Thay trọng số trước làm BASE giảm từ 86% xuống 54% (**mix effect −32,0 điểm phần trăm**), rồi thay tỷ lệ nhóm tăng từ 54% lên 63,5% (**+9,5 điểm phần trăm**). Tổng vẫn `−32+9,5=−22,5`.

Phân rã đối xứng chia tương tác giữa thay đổi mix và tỷ lệ theo quy tắc trung bình: within là trung bình `(+5,5,+9,5)=+7,5`, mix là trung bình `(−28,−32)=−30`. Đây là **một quy ước phân bổ**, không phải bằng chứng nhân quả.

### 14.3. Bài 3 — Ngôn ngữ báo cáo đúng

Số PASS của LEGACY tăng `50→540` chủ yếu vì số đơn nguồn LEGACY tăng `100→900`; chỉ số chất lượng theo tỷ lệ tăng **50%→60%**, không phải “tăng 980% chất lượng”. CURRENT thực tế chỉ có **635/1000 = 63,5%** PASS, trong khi **91,5%** là tỷ lệ **giả định nếu giữ cơ cấu BASE**.

Một báo cáo đúng có thể viết:

> “Tỷ lệ đạt chung giảm từ 86% xuống 63,5% (−22,5 điểm phần trăm), dù tỷ lệ đạt DIRECT tăng 5 điểm phần trăm và LEGACY tăng 10 điểm phần trăm. Tỷ trọng LEGACY tăng từ 10% lên 90%; dưới cơ cấu cố định của kỳ BASE, tỷ lệ đạt CURRENT sẽ là 91,5%. Cần đối chiếu thay đổi tỷ trọng nguồn với manifest và kế hoạch nghiệp vụ trước khi kết luận nguyên nhân.”

Ở CURRENT, **LEGACY có 360 FAIL**, DIRECT có **5 FAIL**. Nếu consumer quan tâm số lỗi phải xử lý, cần theo dõi cả số FAIL, mức độ nghiêm trọng, giá trị/tác động và thời gian tồn đọng. Business mix đã được xác minh **không làm mất** rủi ro pooled rate thấp. Rate theo số đơn cũng không đủ để ưu tiên chứng từ tài chính có giá trị cao; cần rule và chỉ số impact riêng.

### 14.4. Bài 4 — SQL và Java

- SQL trả pooled BASE **86,00%**, CURRENT **63,50%**; macro BASE **70,00%**, CURRENT **77,50%**. `AVG` cho hai nguồn bằng trọng số, còn `SUM(PASS)/SUM(expected)` cho mỗi đơn bằng trọng số.
- Phân rã fixed BASE: `+5,50−28,00=−22,50`. Đối xứng: `+7,50−30,00=−22,50`.
- Đảo input không ảnh hưởng Java do gom theo khóa và xuất theo `TreeSet`.
- PARTNER chỉ có CURRENT: Java trả `NOT_EVALUATED_SEGMENT_SET_CHANGED`; không thể tự tính rate PARTNER BASE vì không có denominator.
- Duplicate nhóm phải bị preflight từ chối; không dùng `DISTINCT` nếu hai record có counts mâu thuẫn.
- `LEFT JOIN` từ expected giữ event chưa có final result dưới `NOT_EVALUATED`; không làm mất mẫu số.
- Truy vấn mẫu kiểm tra duplicate kết quả cuối chính là `GROUP BY ... HAVING COUNT(*)>1` tại mục 8.4; trước khi chạy cần chốt đúng source/tenant/period/rule version theo contract.

### 14.5. Bài 5 — Coverage và giới hạn tỷ lệ đã quan sát

\[
\mathrm{PassAmongEvaluated}=760/800=95\%.
\]

\[
\mathrm{EvaluationCoverage}=800/1000=80\%.
\]

\[
\mathrm{ConfirmedPassAmongExpected}=760/1000=76\%.
\]

Nếu **200 đơn chưa được đánh giá** cuối cùng đều PASS, kết quả đủ 1.000 sẽ là `(760+200)/1000=96%`. Nếu tất cả đều FAIL, tỷ lệ đủ population là `760/1000=76%`. Trong kịch bản đơn giản gồm outcome nhị phân PASS/FAIL, kết quả cuối nằm trong **[76%,96%]**, nhưng không được giả định phân bố nào trong khoảng nếu chưa có bằng chứng.

200 đơn thiếu có thể không ngẫu nhiên (ví dụ tập trung tại LEGACY hoặc loại đơn lớn); vì thế tỷ lệ observed **95%** không tự là ước lượng không chệch cho tất cả 1.000 đơn. Đơn chưa đến **không được tự coi là amount FAIL**, nhưng source presence/coverage có thể đã vi phạm SLA. Tổng số observed bằng expected cũng không đủ nếu IDs khác nhau.

### 14.6. Bài 6 — Nhóm mới và phân hoạch

Với PARTNER chưa có ở BASE, mẫu số `n_{PARTNER,BASE}=0` nên tỷ lệ `p_{PARTNER,BASE}=0/0` **không xác định**. Gán 0 tạo ra một “nguồn 0% chất lượng” hư cấu. Cần một policy chuẩn hóa nhóm mới, common-segment coverage hoặc đánh `NOT_EVALUATED_NO_REFERENCE`.

Một order thuộc nhiều danh mục sẽ bị đếm nhiều lần nếu metric gắn grain là order mà grouping trên quan hệ many-to-many. `100%` từ 2/2 cần nhìn cùng cỡ mẫu/độ bất định với `95%` từ 950/1000; không tự suy nguồn nào “tốt hơn”. Cherry-picking là chọn nhóm thuận lợi sau khi xem kết quả. Nhóm con `source×product` có thể giảm dù tỷ lệ source-level tăng do **cơ cấu bên trong source cũng thay đổi**. Để xác nhận business shift cần manifest, watermark/late arrival, taxonomy effective date, event ID uniqueness, campaign/source-release và bằng chứng nghiệp vụ.

### 14.7. Bài 7 — Bảng kết quả và alert

Tối thiểu lưu `run_id`, `reference/current_snapshot_id`, `as_of`, `knowledge_cutoff`, `rule_id`, `rule_version`, `source_taxonomy_version`, `expected/evaluated/pass/fail/not_evaluated_n` theo nhóm, `source_weights`, `pooled/macro/standardized`, `reference_weight_version`, `decomposition_method`, `within/mix_effect_pp`, `owner` và `business_disposition`.

Các alert nên **tách riêng**:

1. `POOLED_PASS_DROP` với delta và số FAIL thật.
2. `SEGMENT_PASS_DROP` có `min_sample_n`, nguồn cụ thể và severity.
3. `SEGMENT_MIX_DRIFT` với thay đổi trọng số, ví dụ TVD = 0,80 của ví dụ.
4. `LOW_EVALUATION_COVERAGE` hoặc `SNAPSHOT_INCOMPLETE` theo expected population, source và cutoff.
5. `REVIEW_OVER_SLA` nếu nguyên nhân drift chưa được owner xác minh.

Trả `NOT_EVALUATED` khi expected/observed mismatch chưa giải quyết, snapshot chưa chốt, nhóm mới không có reference, taxonomy/rule version bất đồng, duplicate hoặc sample không đủ. Một business shift hợp lệ vẫn được ghi là **mix drift đã xác nhận**, không xóa history. Sau correction hoặc late-arrival dùng run mới có `replay_parent_run`, giữ số liệu và lý do trước–sau.

## 15. Checklist triển khai tránh kết luận sai từ tổng hợp và cơ cấu nhóm

1. **Chốt câu hỏi KPI:** tỷ lệ của bản ghi, trung bình nguồn, hay tỷ lệ dưới cơ cấu tham chiếu cố định?
2. **Ghi rõ grain:** logical event/order, version, source, tenant, rule và snapshot.
3. **Tách population:** expected, observed, evaluated, PASS, FAIL, NOT_EVALUATED và NOT_APPLICABLE.
4. **Kiểm tra độ đầy đủ:** manifest, batch presence, expected IDs, watermark, allowed lateness và cutoff.
5. **Phân hoạch nhóm đúng:** không overlap, không rơi null, taxonomy thống nhất, không nhân bản qua JOIN.
6. **Bảo toàn chất lượng đầu vào:** ID uniqueness, schema, valid amount/units, version của rule và source.
7. **Tính pooled từ tổng tử số/mẫu số**, không lấy macro average rồi gắn nhãn tổng.
8. **Luôn công bố counts và trọng số nhóm** cùng tỷ lệ từng nhóm, nhất là khi mix thay đổi mạnh.
9. **Nhận diện Simpson’s paradox:** các xu hướng theo nhóm có thể khác xu hướng pooled mà không mâu thuẫn về toán.
10. **Tính standardized comparison đúng cách:** tham chiếu cơ cấu cố định có owner/version, nói rõ đây là giá trị phản thực tế.
11. **Phân rã theo quy ước cố định:** nêu rõ reference weights, current rates hoặc symmetric; tổng phải khớp observed delta.
12. **Không tự gán rate=0 cho nhóm vắng:** denominator=0 nghĩa là không đủ dữ liệu cho rate đó.
13. **Đánh giá sample size và độ bất định:** một nhóm vài sự kiện dễ có phần trăm dao động mạnh.
14. **Kiểm tra cơ cấu sâu hơn có mục đích:** source, product, tenant, region, cohort, calendar; tránh cherry-picking.
15. **Không suy nhân quả từ đại số:** cần evidence/thiết kế riêng để kết luận thay đổi quy trình gây ra kết quả.
16. **Quality gate nhiều lớp:** pooled risk, segment degradation, completeness/coverage và pipeline defects có luật riêng.
17. **Giữ raw và lineage:** final results có run/rule/taxonomy/decomposition version, attempts tách biệt.
18. **Reproduce và re-evaluate:** khi data đến muộn hoặc mapping thay đổi, phát hành comparison mới và lưu nguyên lịch sử.

**Ghi nhớ:** Một **KPI tổng hợp** luôn là sự kết hợp giữa **kết quả của từng nhóm** và **tỷ trọng các nhóm**. Khi cơ cấu thay đổi, tỷ lệ chung có thể giảm dù từng nhóm đều cải thiện, hoặc đứng yên dù có nhóm xuống cấp. Muốn tránh kết luận sai, hãy **giữ đúng mẫu số và grain**, báo đồng thời **pooled, group-level và fixed-mix standardized rate**, kiểm tra **coverage**, phân rã biến động theo phương pháp có version và xác minh nguyên nhân bằng evidence. Khi đó **DATA_QUALITY** không chỉ “tính đúng phần trăm” mà còn giúp người học giải thích đúng điều dữ liệu thực sự cho thấy.
