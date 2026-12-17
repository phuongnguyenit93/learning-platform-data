# So sánh ngẫu nhiên hóa với nghiên cứu quan sát

> **Chương:** Cơ sở suy luận nhân quả  
> **Học phần:** DATA_ANALYTICS — chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu. Dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ.  
> **Mục tiêu:** phân biệt so sánh có ngẫu nhiên hóa với nghiên cứu quan sát; xác định tác động nhân quả, biến gây nhiễu và đơn vị phân bổ; tính chênh lệch thô và chênh lệch chuẩn hóa theo nhóm; nêu các giả định nhận diện, giới hạn suy rộng và tiêu chí lựa chọn thiết kế nghiên cứu.

## 1. Cùng một bảng dữ liệu, có thể hỏi hai câu hoàn toàn khác

Nhóm tăng trưởng đang cân nhắc hiển thị **ưu đãi B** thay cho trải nghiệm hiện tại **A**. Trong dữ liệu, người nhìn thấy B thường mua hàng nhiều hơn. Hai câu hỏi cần phân biệt:

1. **Câu hỏi mô tả/dự báo:** “Trong dữ liệu đã quan sát, tỷ lệ mua của người thấy B khác tỷ lệ mua của người thấy A bao nhiêu?”
2. **Câu hỏi nhân quả:** “Nếu những người ấy được **phân bổ** sang B thay vì A, tỷ lệ mua sẽ thay đổi bao nhiêu, khi các điều kiện khác không đổi?”

Một mô hình dự báo có thể ước lượng `P(Y=1\mid X,T)` rất tốt mà vẫn **không trả lời** câu hỏi thứ hai. Những người được hiển thị ưu đãi có thể vốn đã có ý định mua mạnh; họ sẽ mua nhiều ngay cả **nếu không nhận ưu đãi**.

Hai loại thiết kế thường gặp là:

- **Thử nghiệm ngẫu nhiên có đối chứng (randomized controlled experiment, RCT/A/B test):** cơ chế ngẫu nhiên quyết định ai được **phân bổ** vào B hoặc A.
- **Nghiên cứu quan sát (observational study):** người dùng nhận B/A qua lựa chọn của hệ thống, nhân viên, khách hàng hoặc quy tắc nghiệp vụ **không được ngẫu nhiên hóa cho mục tiêu nghiên cứu**; nhà phân tích quan sát sự khác biệt sau đó.

**Thông điệp trung tâm:** ngẫu nhiên hóa có thể giúp tạo phép so sánh nhân quả đáng tin hơn **theo thiết kế**, còn nghiên cứu quan sát phải dựa nhiều hơn vào **các giả định nhận diện và cách điều chỉnh yếu tố gây nhiễu**. Không có thiết kế nào tự khắc phục dữ liệu sai, đo thiếu kết quả, can thiệp lan truyền hoặc mục tiêu suy rộng không rõ.

## 2. Khung kết quả tiềm năng: ta muốn ước lượng điều gì?

Gọi `T_i=1` nếu người `i` **nhận** B, `T_i=0` nếu nhận A; `Y_i=1` nếu người đó chuyển đổi trong bảy ngày, `Y_i=0` nếu không. Với từng người, xét hai kết quả tiềm năng:

\[
Y_i(1)=\text{kết quả nếu người }i\text{ nhận B},
\qquad
Y_i(0)=\text{kết quả nếu người }i\text{ nhận A}.
\]

Tác động ở cấp cá thể sẽ là `\tau_i=Y_i(1)-Y_i(0)`. Nhưng cùng một người ở cùng thời điểm và điều kiện chỉ nhận **một** trong hai phương án, nên **không quan sát trực tiếp cả hai kết quả tiềm năng**. Đây là vấn đề phản thực (*counterfactual*).

Ta thường nhắm đến **tác động trung bình trên tổng thể mục tiêu**:

\[
\mathrm{ATE}=E[Y(1)-Y(0)]
=E[Y(1)]-E[Y(0)].
\]

Nếu `Y` nhị phân, ATE có thể diễn giải bằng **điểm phần trăm (pp)** thay đổi xác suất chuyển đổi. Ví dụ ATE = `0,10` tương đương **+10 pp** (không phải “tăng 10% tương đối”).

Những đại lượng khác cần phân biệt:

| Estimand | Ý nghĩa | Khi nào phù hợp? |
|:--|:--|:--|
| **ATE** | `E[Y(1)-Y(0)]` trên tổng thể đích. | Cân nhắc áp dụng B cho tất cả người đủ điều kiện. |
| **ATT** | `E[Y(1)-Y(0)\mid T=1]` — tác động trung bình với nhóm đã nhận B trong nghiên cứu quan sát. | Đánh giá tác động lên **những người hiện đang được nhắm tới**. |
| **ITT** (*intention-to-treat*) | Tác động của **phân bổ** vào B thay vì A, bất kể có tuân thủ/nhận đúng B hay không. | Một thử nghiệm có ngẫu nhiên hóa **phân bổ**, nhưng có thể có không tuân thủ. |
| **CATE** | `E[Y(1)-Y(0)\mid X=x]`, tác động theo đặc điểm `X` trước can thiệp. | Hiểu khác biệt giữa nhóm khách, nếu đủ dữ liệu và kế hoạch phù hợp. |

Trong bài này, để tính ví dụ chính, giả định người được phân bổ B **thực sự thấy B**, người được phân bổ A thực sự thấy A, và không có dữ liệu kết quả bị mất. Khi đó chênh lệch theo phân bổ có thể ước lượng tác động theo điều kiện thử nghiệm. **Nếu không tuân thủ, không được chuyển tự động từ ITT sang “tác động của những người thực sự nhận B”.**

### 2.1. Những điều kiện nền cần nêu rõ

Để diễn giải kết quả theo kết quả tiềm năng, cần xác định:

- **Consistency:** nhận đúng một phiên bản B/A như định nghĩa; kết quả quan sát khớp kết quả tiềm năng của phương án thực nhận.
- **Không can thiệp chéo (*no interference*):** việc một người nhận B không làm đổi kết quả của người khác, hoặc thiết kế/mô hình đã xử lý tác động lan truyền.
- **Thời điểm và mẫu số:** biến quan tâm và cửa sổ theo dõi là như nhau ở A/B; không loại có chọn lọc người dùng sau phân bổ.
- **Đối tượng đích:** người đủ điều kiện được xác định trước, tránh thay đổi dân số mục tiêu theo kết quả.

Nếu ưu đãi cho một người khiến bạn bè họ mua nhiều hơn hoặc công suất bán hàng của cả cửa hàng thay đổi, giả định **không can thiệp chéo** có thể bị vi phạm. Lúc đó cần thiết kế theo cụm hoặc phương pháp xét tác động lan truyền.

## 3. Vì sao nghiên cứu quan sát dễ bị gây nhiễu?

Giả sử `X` là **mức sẵn sàng mua đã biết trước lúc quyết định ưu đãi**, gồm hai nhóm:

- `X=\text{high}`: **sẵn sàng mua cao**;
- `X=\text{low}`: **sẵn sàng mua thấp**.

Trong nghiên cứu quan sát, đội kinh doanh có thể ưu tiên gửi ưu đãi cho người **có khả năng mua cao**. Khi đó `X` ảnh hưởng **cả** xác suất nhận B và xác suất chuyển đổi. `X` là một **yếu tố gây nhiễu đo được (*measured confounder*)** đối với so sánh B/A.

```mermaid
flowchart LR
    X["X: sẵn sàng mua trước can thiệp"] --> T["T: nhận B hay A"]
    X --> Y["Y: chuyển đổi trong 7 ngày"]
    T --> Y
```

Đường `T\leftarrow X\rightarrow Y` là **backdoor path** khiến mối liên hệ quan sát giữa T và Y pha trộn tác động của T với khác biệt cơ cấu người dùng.

Trong thử nghiệm, cơ chế **ngẫu nhiên hóa** làm phân bổ vào T không phụ thuộc có hệ thống vào X và các kết quả tiềm năng **theo phân bố ngẫu nhiên**. Điều đó **không bảo đảm một mẫu hữu hạn cân bằng hoàn hảo** từng đặc điểm, nhưng giúp phép so sánh ít phụ thuộc vào việc đo đủ mọi yếu tố gây nhiễu trước can thiệp.

### 3.1. Nếu còn một yếu tố không đo được?

Ví dụ ngoài `X` còn có `U` là mức quan tâm thật của khách hàng, ảnh hưởng cả việc nhân viên chọn gửi B và việc mua, nhưng không được ghi trong hệ thống:

```mermaid
flowchart LR
    X["X: đặc điểm đã đo"] --> T["T: nhận ưu đãi"]
    X --> Y["Y: chuyển đổi"]
    U["U: mức quan tâm chưa đo"] --> T
    U --> Y
    T --> Y
```

Khi ấy, điều chỉnh `X` **không tự loại được** đường gây nhiễu qua `U`. Một hồi quy phức tạp, propensity score chính xác cho các biến đã đo hoặc trọng số cân bằng `X` vẫn có thể còn **unmeasured confounding**.

### 3.2. Không phải biến nào “liên quan” cũng nên điều chỉnh

Nếu B làm người dùng nhấp xem chi tiết nhiều hơn, và việc nhấp dẫn đến mua, thì **số lượt nhấp sau khi thấy B** có thể là **biến trung gian (mediator)**:

```mermaid
flowchart LR
    T["T: ưu đãi B/A"] --> M["M: lượt nhấp sau can thiệp"]
    M --> Y["Y: chuyển đổi"]
    T --> Y
```

Điều chỉnh `M` khi muốn **tổng tác động** có thể **chặn một phần đường tác động thật**, khiến estimand thay đổi. Tương tự, chỉ giữ người “đã ở lại trang đủ lâu” sau khi thấy ưu đãi có thể tạo **selection/collider bias**. Chọn biến điều chỉnh cần dựa trên **thời điểm, giả thuyết nhân quả và DAG**, không chỉ p-value hoặc tương quan.

## 4. Hai bộ dữ liệu giả định để đối chiếu đúng thiết kế

Để làm rõ khác biệt, bài sử dụng **hai nghiên cứu giả định độc lập**, mỗi nghiên cứu có **1.000 khách** thuộc một tổng thể cân bằng gồm **500 người sẵn sàng mua cao** và **500 người sẵn sàng mua thấp**. Hai bảng **không phải hai lần đo trên cùng 1.000 người**, và **không được cộng gộp** để tăng cỡ mẫu.

**Quy ước chung:** `T=1` nhận B, `T=0` nhận A, `Y=1` nếu chuyển đổi trong bảy ngày. Mọi số đếm là học liệu tự tạo; bảng có **grain nhóm ý định mua × phương án**. Hai loại phân nhóm, định nghĩa chuyển đổi, cửa sổ theo dõi và mẫu số đều đã được giả định nhất quán.

### 4.1. Nghiên cứu I — Phân bổ ngẫu nhiên trong từng nhóm

Nhà nghiên cứu **phân bổ ngẫu nhiên 50/50 trong mỗi nhóm X**: 250 người nhận A và 250 nhận B ở nhóm `high`; tương tự ở nhóm `low`. Đây là **randomization phân tầng (*stratified randomization*)**; các nhóm `X` được xác định trước khi phân bổ.

| Ý định mua trước can thiệp | Phương án | Số người | Chuyển đổi | Không chuyển đổi | Tỷ lệ chuyển đổi |
|:--|:--|--:|--:|--:|--:|
| **High** | B (`T=1`) | **250** | **175** | 75 | **70%** |
| High | A (`T=0`) | **250** | **150** | 100 | **60%** |
| **Low** | B (`T=1`) | **250** | **50** | 200 | **20%** |
| Low | A (`T=0`) | **250** | **25** | 225 | **10%** |
| **Tổng B** | — | **500** | **225** | 275 | **45%** |
| **Tổng A** | — | **500** | **175** | 325 | **35%** |

Đối soát:

```text
Số người = 250×4 = 1.000.
Tổng chuyển đổi = 175 + 150 + 50 + 25 = 400.
Nhóm high có 500 người, nhóm low có 500 người.
Trong mỗi nhóm X, phân bổ B và A là 250/250.
```

**Chênh lệch tỷ lệ gộp trong RCT:**

\[
\widehat{\mathrm{ATE}}_{\mathrm{RCT}}
=\frac{225}{500}-\frac{175}{500}
=0,45-0,35=0,10.
\]

Tức **+10 điểm phần trăm**; cứ 100 người cùng cơ cấu và trong các điều kiện mô hình phù hợp, chênh lệch kỳ vọng tương ứng với **10 chuyển đổi tăng thêm**, nhưng con số thật trong một rollout cụ thể vẫn có biến thiên.

**Trong từng nhóm X**, tỷ lệ B − A cũng bằng:

```text
High: 70% − 60% = +10 điểm phần trăm.
Low:  20% − 10% = +10 điểm phần trăm.
```

Ở đây tình cờ mức chênh giống nhau trong hai nhóm vì dữ liệu được thiết kế như vậy. **RCT không đòi hỏi hiệu ứng phải đồng nhất theo nhóm**; dữ liệu thực có thể có tác động dị biệt.

### 4.2. Nghiên cứu II — B/A được chọn theo ý định mua, không ngẫu nhiên

Một hệ thống kinh doanh **ưu tiên B cho nhóm high** và ít hiển thị B với nhóm low. Tổng số người theo ý định mua vẫn là **500 high và 500 low**, nhưng phân bổ khác nhau mạnh:

| Ý định mua trước can thiệp | Phương án quan sát | Số người | Chuyển đổi | Không chuyển đổi | Tỷ lệ chuyển đổi |
|:--|:--|--:|--:|--:|--:|
| **High** | B (`T=1`) | **400** | **280** | 120 | **70%** |
| High | A (`T=0`) | **100** | **60** | 40 | **60%** |
| **Low** | B (`T=1`) | **100** | **20** | 80 | **20%** |
| Low | A (`T=0`) | **400** | **40** | 360 | **10%** |
| **Tổng B** | — | **500** | **300** | 200 | **60%** |
| **Tổng A** | — | **500** | **100** | 400 | **20%** |

Đối soát:

```text
High: 400 + 100 = 500 người.
Low:  100 + 400 = 500 người.
Nhóm B: 400 + 100 = 500 người, 280 + 20 = 300 chuyển đổi.
Nhóm A: 100 + 400 = 500 người, 60 + 40 = 100 chuyển đổi.
Tổng: 1.000 người, 400 chuyển đổi.
```

**Chênh lệch quan sát thô:**

\[
\widehat D_{\mathrm{naive}}
=\frac{300}{500}-\frac{100}{500}
=0,60-0,20=0,40.
\]

Tức **+40 điểm phần trăm**. Nhưng bên trong từng nhóm:

```text
High: 280/400 − 60/100 = 70% − 60% = +10 pp.
Low:   20/100 − 40/400 = 20% − 10% = +10 pp.
```

**Vì sao thô lại +40 pp?** Cơ cấu của hai nhóm nhận B/A khác nhau:

| Chỉ số cơ cấu | Trong nhóm B | Trong nhóm A |
|:--|--:|--:|
| Tỷ trọng người **high** | **400/500 = 80%** | **100/500 = 20%** |
| Tỷ trọng người **low** | **100/500 = 20%** | **400/500 = 80%** |

Người có sẵn ý định mua cao xuất hiện nhiều hơn ở B. Chênh lệch thô **40 pp** vừa phản ánh khác biệt trong mỗi nhóm, vừa phản ánh **sự lệch cơ cấu X**. **Không được diễn giải +40 pp là tác động nhân quả** của B.

**Điểm sư phạm:** cả hai nghiên cứu có cùng các tỷ lệ chuyển đổi **trong từng tổ hợp X × T**, nhưng tổng chênh lệch khác hẳn vì thiết kế phân bổ khác. Các con số được **thiết kế có chủ ý**; trùng nhau không phải bằng chứng mọi dữ liệu quan sát có thể tái hiện RCT sau khi điều chỉnh.

## 5. Chuẩn hóa theo X trong dữ liệu quan sát

Vì ta biết cơ cấu mục tiêu là **50% high, 50% low**, có thể tính tỷ lệ giả định khi **cả B và A đều áp dụng cho cùng cơ cấu này**, sử dụng tỷ lệ đã quan sát trong từng nhóm:

\[
\widehat\mu_t^{\mathrm{std}}
=\sum_{x\in\{\mathrm{high,low}\}}
P_{\mathrm{target}}(X=x)\,
\widehat P(Y=1\mid T=t,X=x).
\]

### 5.1. Tính bằng tay

**Với B:**

```text
Tỷ lệ chuyển đổi chuẩn hóa của B
= 50% × 70% + 50% × 20%
= 35% + 10%
= 45%.
```

**Với A:**

```text
Tỷ lệ chuyển đổi chuẩn hóa của A
= 50% × 60% + 50% × 10%
= 30% + 5%
= 35%.
```

**Chênh lệch đã chuẩn hóa:**

```text
45% − 35% = +10 điểm phần trăm.

Chênh thô quan sát          = +40 pp.
Chênh sau chuẩn hóa cơ cấu = +10 pp.
Khác biệt giữa hai phép tính = 30 pp.
```

Phép tính cho thấy **30 pp của khoảng cách giữa hai thống kê thô và chuẩn hóa** xuất phát từ việc dùng các **trọng số cơ cấu khác nhau** trong ví dụ. Đó là **phân rã số học**, không tự chứng minh “chính xác 30 pp là thiên lệch nhân quả” trong nghiên cứu thật: vẫn có thể tồn tại các yếu tố gây nhiễu chưa đo, sai biến hoặc lựa chọn mẫu.

### 5.2. Khi nào +10 pp có thể được diễn giải nhân quả?

Trong nghiên cứu quan sát, nếu muốn coi giá trị chuẩn hóa là ước lượng ATE, cần **ít nhất** những giả định sau:

1. **Consistency và can thiệp rõ nghĩa:** nhận B/A mang cùng ý nghĩa trên mọi người; không có phiên bản ẩn hoặc giao thoa chưa xử lý.
2. **Conditional exchangeability (không còn gây nhiễu sau khi điều kiện hóa):**

\[
(Y(1),Y(0))\ \perp\!\!\!\perp\ T\mid X.
\]

Nói cách khác, sau khi xét `X`, nhóm B và A có thể so sánh về các kết quả tiềm năng. Đây là **giả định mạnh, không kiểm chứng đầy đủ chỉ từ dữ liệu quan sát**.
3. **Positivity/overlap:** với mọi giá trị `X` có trong tổng thể đích, cả hai phương án đều có cơ hội xuất hiện:

\[
0<P(T=1\mid X=x)<1.
\]

4. **Mẫu số và nguồn dữ liệu hợp lệ:** kết quả được đo đủ ở cả hai nhóm, không có mất theo dõi khác biệt theo B/A, không đếm trùng và tổng thể suy rộng được định nghĩa rõ.

**Nếu các giả định trên đúng**, chuẩn hóa g-formula có thể ước lượng ATE trong tổng thể đích. **Nếu không**, cách viết chính xác hơn là **“chênh lệch liên hệ đã điều chỉnh theo mức sẵn sàng mua”**, không phải **“tác động chắc chắn +10 pp”**.

### 5.3. Kiểm tra positivity trong ví dụ

Xác suất **nhận B** theo nhóm ý định mua quan sát được:

```text
e(high) = P(T=1|high) = 400/500 = 0,80.
e(low)  = P(T=1|low)  = 100/500 = 0,20.
```

Cả hai nằm trong khoảng **(0,1)**, nên có **overlap trong hai nhóm X đã đo**. Tuy nhiên việc có một ít người nhận mỗi phương án chưa bảo đảm overlap tốt với **mọi biến chưa xét** hoặc không có vùng gần xác suất 0/1 trong dữ liệu thật.

Nếu tất cả người high đều nhận B và **không một ai high nhận A**, không thể trực tiếp ước lượng `P(Y=1\mid T=0,X=\mathrm{high})` từ dữ liệu ấy. Mô hình vẫn có thể **ngoại suy**, nhưng không được gọi là so sánh có hỗ trợ dữ liệu trực tiếp.

## 6. Propensity score và trọng số xác suất nghịch đảo

Trong dữ liệu quan sát, đặt **propensity score**:

\[
e(X)=P(T=1\mid X).
\]

Với các điều kiện nhận diện nêu ở mục 5, một cách ước lượng ATE là **inverse probability weighting (IPW)**. Trực giác: người có xác suất thấp được đưa vào một phương án sẽ nhận **trọng số lớn hơn** để đại diện cho những người tương tự vốn ít xuất hiện ở phương án đó.

| Ý định mua | `e(X)` | Trọng số người nhận B: `1/e(X)` | Trọng số người nhận A: `1/(1-e(X))` |
|:--|--:|--:|--:|
| High | **0,80** | **1,25** | **5,00** |
| Low | **0,20** | **5,00** | **1,25** |

### 6.1. Tính bằng số đếm tổng hợp

**Tỷ lệ có trọng số của B**:

```text
Số chuyển đổi có trọng số = 280/0,80 + 20/0,20
                          = 350 + 100 = 450.

Số người có trọng số = 400/0,80 + 100/0,20
                     = 500 + 500 = 1.000.

Tỷ lệ B sau IPW = 450/1.000 = 45%.
```

**Tỷ lệ có trọng số của A**:

```text
Số chuyển đổi có trọng số = 60/(1−0,80) + 40/(1−0,20)
                          = 300 + 50 = 350.

Số người có trọng số = 100/0,20 + 400/0,80
                     = 500 + 500 = 1.000.

Tỷ lệ A sau IPW = 350/1.000 = 35%.
Chênh IPW chuẩn hóa = 45% − 35% = +10 pp.
```

**1.000 “người có trọng số” ở mỗi arm không phải số người thực sự được quan sát trong arm đó**. Dữ liệu gốc vẫn có **500 người nhận B và 500 người nhận A**. Trọng số dựng lại cơ cấu dùng để ước lượng trung bình đích; nó **không tạo thêm dữ liệu**, không tự sửa các yếu tố gây nhiễu chưa đo và có thể làm phương sai tăng.

Đây là **IPW chuẩn hóa theo tổng trọng số trong arm** (thường gọi *Hájek-style normalized estimator*). Công thức **Horvitz–Thompson** không chuẩn hóa bằng tổng trọng số được viết khác; với các số đã chọn, hai cách cho cùng kết quả vì trọng số cộng đúng 1.000 ở mỗi arm.

### 6.2. Những vấn đề khi ước lượng propensity score thực tế

- Với nhiều biến `X`, `e(X)` thường được **ước lượng**, ví dụ bằng logistic regression; giá trị được dự báo tốt về việc **nhận B** không tự chứng minh đã cân bằng đủ biến gây nhiễu.
- Cần kiểm tra **phân bố propensity và overlap theo arm**, đặc biệt các vùng `e\approx0` hoặc `e\approx1`. Trọng số cực lớn làm kết quả nhạy với ít quan sát.
- Kiểm tra **balance sau khi gán trọng số**: phân bố biến gây nhiễu đo được giữa A/B nên tương đồng trên thang phù hợp, ví dụ *standardized mean difference*. Không chọn biến điều chỉnh chỉ dựa trên mức p-value.
- Có thể cân nhắc giới hạn trọng số (*trimming/truncation*) nhưng phải ghi lý do, độ nhạy và **thay đổi tổng thể mục tiêu** khi loại vùng không overlap.
- Nếu `e(X)` được ước lượng thay vì biết sẵn, sai số chuẩn và CI cần phản ánh cách ước lượng đó; không coi trọng số ước lượng là hằng số chắc chắn.

**Vì sao cả g-formula và IPW cùng ra +10 pp trong bài?** Vì dữ liệu được dựng với hai nhóm có các tỷ lệ và propensity đơn giản, và hai cách cùng dùng cơ cấu đích 50/50. Trong dữ liệu thực, chúng có thể khác nhau do mô hình sai, dữ liệu ít, overlap yếu hoặc biến điều chỉnh chưa đủ. So chúng với nhau là **chẩn đoán**, không phải bằng chứng chắc chắn hết nhiễu.

## 7. So sánh RCT và nghiên cứu quan sát theo cùng tiêu chí

| Tiêu chí | Ngẫu nhiên hóa (RCT/A/B) | Nghiên cứu quan sát |
|:--|:--|:--|
| **Ai quyết định B/A?** | Cơ chế phân bổ ngẫu nhiên được kiểm soát và ghi lại. | Quy tắc kinh doanh, lựa chọn người dùng, khu vực, thời gian hoặc cơ chế khác. |
| **Tính so sánh ban đầu** | Phân bổ độc lập với kết quả tiềm năng **theo thiết kế trong kỳ vọng**, nếu thực hiện đúng. | Có thể mất cân bằng cả biến đo được và chưa đo; cần giả định để nhận diện. |
| **Biến gây nhiễu** | Ngẫu nhiên hóa giúp xử lý gây nhiễu trước can thiệp theo cơ chế phân bổ. | Cần nhận diện và điều chỉnh đủ biến gây nhiễu thích hợp; **unmeasured confounding** vẫn là rủi ro. |
| **Cách ước lượng thường thấy** | Chênh trung bình/tỷ lệ theo **phân bổ**, phân tầng trước, phương sai theo thiết kế. | Standardization, matching, IPW, doubly robust, DiD, RDD, IV… tùy bài toán/giả định. |
| **Thước đo chính** | ITT nếu phân bổ ngẫu nhiên; estimand khác cần xác định riêng. | ATE, ATT hoặc estimand khác tùy tổng thể mục tiêu và điều kiện nhận diện. |
| **Khả năng kết luận nhân quả** | Thường mạnh hơn về **internal validity** nếu randomization, follow-up và đo lường hợp lệ. | Có thể đáng tin với thiết kế bán thực nghiệm, giả định rõ và kiểm định độ nhạy. |
| **Tính khả thi/đạo đức** | Có thể tốn kém, không khả thi hoặc không phù hợp đạo đức với một số can thiệp. | Tận dụng dữ liệu sẵn có, phù hợp khi không thể phân bổ; vẫn cần quyền truy cập, chất lượng và tính đại diện. |
| **Suy rộng ngoài mẫu** | Không tự động nếu người tham gia khác dân số triển khai hoặc hiệu ứng theo bối cảnh. | Dữ liệu nhiều khu vực/thời gian có thể hỗ trợ external validity, nhưng cũng có selection và đo lường không đồng nhất. |
| **Sai lầm dễ mắc** | Không tuân thủ phân bổ, rò rỉ điều trị, attrition, spillover, phân tích theo người đã dùng thay vì được phân bổ. | Gây nhiễu, reverse causality, post-treatment adjustment, positivity kém, mô hình phụ thuộc giả định. |

**Không nên xếp hạng tuyệt đối rằng “RCT luôn đúng, dữ liệu quan sát luôn vô ích”.** Một RCT thiếu theo dõi hoặc phân bổ sai có thể không đáng tin; một thiết kế quan sát tốt với nguồn tự nhiên và phép kiểm tra chặt có thể trả lời câu hỏi quan trọng mà RCT không khả thi. Sự khác biệt nằm ở **cơ chế nhận diện và bằng chứng hỗ trợ các giả định**.

## 8. Thiết kế và đọc kết quả ngẫu nhiên hóa một cách đúng đắn

### 8.1. Quy trình tối thiểu cho A/B test

1. **Định nghĩa đối tượng và can thiệp:** ai đủ điều kiện; B và A khác nhau ở điều gì; người dùng hay cửa hàng là đơn vị phân bổ.
2. **Chốt estimand:** ví dụ **ITT của được phân bổ B** lên chuyển đổi trong bảy ngày.
3. **Phân bổ và ghi lại:** random seed hoặc dịch vụ phân bổ, tỷ lệ A/B, khóa phân bổ ổn định và thời điểm đủ điều kiện.
4. **Không để arm nhận sai trải nghiệm:** xác nhận exposure, tách biến **assigned** khỏi **actually_exposed** và đo không tuân thủ.
5. **Đo kết quả cùng quy tắc:** bảy ngày theo dõi đủ, xử lý đơn hủy/hoàn, trạng thái đến muộn, log mất.
6. **Kiểm tra SRM (*sample ratio mismatch*):** tỷ lệ phân bổ thực so với kế hoạch; sai lệch lớn có thể do lỗi kỹ thuật hoặc bộ lọc sau phân bổ.
7. **Đánh giá cân bằng trước can thiệp:** mô tả biến nền và kiểm tra logic phân bổ; không “chọn lại” nhóm từ các biến cho kết quả thuận lợi.
8. **Tính ước lượng và bất định theo thiết kế:** số đơn vị độc lập, phân tầng, cụm, quy tắc dừng, nhiều KPI hoặc nhiều lần xem dữ liệu.
9. **Kiểm tra chỉ số an toàn và ý nghĩa kinh doanh:** lợi ích chuyển đổi so với biên lợi nhuận, trải nghiệm, lỗi hệ thống và chi phí.
10. **Ghi giới hạn suy rộng:** thử nghiệm trên nhóm khách nào, thời kỳ nào, điều kiện nào; liệu khi triển khai 100% có hiệu ứng mạng/công suất khác không.

**SRM không được dùng như một máy “xóa” kết quả theo ý muốn.** Nếu mẫu A/B lệch bất ngờ, phải kiểm tra cơ chế phân bổ, ghi nhận sự kiện và các bộ lọc, không chỉ thử loại thêm người cho đến khi tỷ lệ hợp kế hoạch.

### 8.2. ITT khác so sánh “người thực sự sử dụng B”

Giả sử phân bổ ngẫu nhiên 500 người vào B nhưng chỉ 400 người **thực thấy** B vì lỗi hiển thị. Nếu chỉ so 400 người đã thấy B với nhóm A, ta đã **chọn người sau phân bổ**. Nhóm có exposure có thể khác nhóm còn lại về thiết bị, tốc độ mạng, hoạt động và khả năng mua.

**ITT** so theo **phân bổ ban đầu** để giữ lợi ích ngẫu nhiên hóa, khi dữ liệu kết quả của các nhóm được đo hợp lệ. Muốn ước lượng tác động của **thực nhận** B có thể cần phương pháp tuân thủ/biến công cụ và giả định riêng (ví dụ exclusion restriction, monotonicity trong bài toán phù hợp), không dùng phép lọc đơn giản rồi gọi là RCT.

### 8.3. Sai số chuẩn trong ví dụ RCT

Với ví dụ randomization **phân tầng** ở mục 4, nếu tạm dùng mô hình Bernoulli độc lập **trong từng nhóm** để minh họa, trọng số đích `w_{\mathrm{high}}=w_{\mathrm{low}}=0,5`:

\[
\widehat\tau
=\sum_x w_x(\hat p_{1x}-\hat p_{0x}),
\]

\[
\widehat{\operatorname{Var}}(\widehat\tau)
\approx
\sum_x w_x^2
\left[
\frac{\hat p_{1x}(1-\hat p_{1x})}{n_{1x}}
+\frac{\hat p_{0x}(1-\hat p_{0x})}{n_{0x}}
\right].
\]

Thay số:

```text
High: 0,7×0,3/250 + 0,6×0,4/250 = 0,0018.
Low:  0,2×0,8/250 + 0,1×0,9/250 = 0,0010.
Phương sai xấp xỉ = 0,5²×0,0018 + 0,5²×0,0010 = 0,0007.
SE = sqrt(0,0007) ≈ 0,02646 = 2,646 pp.

Khoảng Wald chuẩn 95% minh họa:
  0,10 ± 1,96×0,02646 ≈ [0,0481; 0,1519]
  tương đương [+4,81; +15,19] điểm phần trăm.
```

**Đây là công thức xấp xỉ dưới giả định được nêu, không phải khoảng chính xác do ngẫu nhiên hóa hữu hạn.** Trong RCT có phân bổ cố định, cụm, nhiều thời điểm, mất dữ liệu hoặc biến kết quả khác, cần phương sai phù hợp **thiết kế phân bổ và mục tiêu estimand**; có thể dùng randomization inference hoặc phương pháp khác. Không suy rằng vì một khoảng chưa chứa 0 nên hiệu ứng sẽ giữ nguyên sau rollout.

## 9. Lựa chọn phương pháp nghiên cứu quan sát

Khi không thể ngẫu nhiên hóa, không có một lệnh “điều chỉnh tất cả biến” là đủ. Quy trình phải bắt đầu từ **cơ chế gán can thiệp** và **thời điểm đo**.

| Phương pháp | Ý tưởng | Giả định và bẫy chính |
|:--|:--|:--|
| **Stratification / g-formula** | So tỷ lệ B/A trong các nhóm `X`, rồi chuẩn hóa về cùng cơ cấu đích. | Cần đo đủ confounder, overlap, mô hình outcome/nhóm phù hợp. |
| **Matching** | Ghép người nhận B và A tương tự ở biến trước can thiệp. | Chỉ cân bằng biến đã đo; có thể đổi tổng thể đích, mất mẫu, overlap kém. |
| **IPW / propensity score** | Cân bằng cơ cấu bằng trọng số nghịch đảo xác suất nhận can thiệp. | Đúng mô hình propensity hoặc điều kiện nhận diện, trọng số cực lớn, dữ liệu đo thiếu. |
| **Doubly robust/AIPW** | Kết hợp mô hình outcome và propensity. | Có thể nhất quán nếu một trong hai mô hình được chỉ định đúng dưới các giả định nhận diện; **không sửa unmeasured confounding**. |
| **Difference-in-differences (DiD)** | So **thay đổi qua thời gian** giữa nhóm bị tác động và nhóm so sánh. | Cần giả định **xu hướng song song phản thực** cùng điều kiện phù hợp; chú ý can thiệp nhiều thời điểm/hiệu ứng không đồng nhất. |
| **Regression discontinuity (RDD)** | So các đơn vị rất gần **ngưỡng phân bổ**. | Không thao túng/nhảy tại ngưỡng, tính liên tục tiềm năng; hiệu ứng thường **cục bộ gần ngưỡng**. |
| **Instrumental variables (IV)** | Dùng biến ảnh hưởng đến nhận can thiệp nhưng không tác động outcome ngoài kênh phù hợp. | Relevance, exclusion restriction và các giả định liên quan; estimand có thể là **LATE**, không phải ATE. |
| **Interrupted time series / synthetic control** | Dùng cấu trúc chuỗi thời gian hoặc kết hợp các đơn vị so sánh để tạo phản thực. | Cần đánh giá xu thế, các cú sốc đồng thời, tính ổn định và pre-trend phù hợp. |

**Quan trọng:** không nên dùng DiD, RDD hay IV chỉ vì kết quả đơn giản “không có ý nghĩa”. Mỗi phương pháp nhận diện một **câu hỏi và estimand riêng**. Phải kiểm tra điều kiện dữ liệu có hỗ trợ thiết kế đó không trước khi áp dụng.

### 9.1. Khi nào điều chỉnh theo X vẫn chưa đủ?

Trong ví dụ, chuẩn hóa theo `high/low` khử được sự **khác biệt cơ cấu có thể quan sát**. Nhưng có thể nhân viên chọn B dựa trên một tín hiệu `U` tinh tế **trong cùng nhóm high hoặc low**, ví dụ thời gian khách vừa xem sản phẩm hoặc mức quan tâm không được ghi nhận.

Nếu `U` ảnh hưởng cả B và Y, thì:

\[
P(Y=1\mid T=1,X=x)
-P(Y=1\mid T=0,X=x)
\]

vẫn có thể khác tác động nhân quả `E[Y(1)-Y(0)\mid X=x]`. Không có công thức nào tự nhận diện và loại `U` chỉ vì dữ liệu có hàng triệu dòng.

**Cách báo cáo:** “Chênh lệch đã điều chỉnh theo mức sẵn sàng mua là +10 pp; cách diễn giải nhân quả **phụ thuộc giả định không còn gây nhiễu trong từng nhóm, positivity và đo lường đúng**. Các giả định này chưa được chứng minh bằng bảng hiện có.”

## 10. Python/pandas: đối chiếu RCT, quan sát và IPW

Đoạn Python sau tạo **đúng tám dòng tổng hợp** của hai nghiên cứu **giả định độc lập**. Không ghép dữ liệu giữa hai nghiên cứu và không tạo thêm bản ghi thực. Mã chỉ cần `pandas`, `numpy`; phần kiểm tra CI ở RCT dùng xấp xỉ mô tả tại mục 8.

**Đây là mã để người học thực hành, không phải kết quả đã thực thi trên dữ liệu thật.**

```python
import numpy as np
import pandas as pd

# Một dòng = một tổ hợp nghiên cứu × ý định mua × phương án.
# converted là số người chuyển đổi trên n người; hai study là
# hai bộ dữ liệu giả định KHÔNG CHỒNG LẤN.
df = pd.DataFrame(
    [
        ("randomized", "high", 1, 250, 175),
        ("randomized", "high", 0, 250, 150),
        ("randomized", "low",  1, 250,  50),
        ("randomized", "low",  0, 250,  25),
        ("observational", "high", 1, 400, 280),
        ("observational", "high", 0, 100,  60),
        ("observational", "low",  1, 100,  20),
        ("observational", "low",  0, 400,  40),
    ],
    columns=["study", "intent", "treated", "n", "converted"],
)

# 1. Hợp đồng dữ liệu và đối soát số dòng.
assert not df.duplicated(["study", "intent", "treated"]).any()
assert df["treated"].isin([0, 1]).all()
assert df["n"].gt(0).all()
assert df["converted"].between(0, df["n"]).all()
assert df.groupby("study")["n"].sum().to_dict() == {
    "randomized": 1000, "observational": 1000
}
assert df.groupby("study")["converted"].sum().to_dict() == {
    "randomized": 400, "observational": 400
}

def summarize_study(study):
    d = df[df["study"].eq(study)].copy()
    d["rate"] = d["converted"] / d["n"]

    # 2. So sánh thô không điều chỉnh: pooled rates của từng arm.
    arm = d.groupby("treated")[["n", "converted"]].sum()
    raw_t = arm.loc[1, "converted"] / arm.loc[1, "n"]
    raw_c = arm.loc[0, "converted"] / arm.loc[0, "n"]
    crude_difference = float(raw_t - raw_c)

    # 3. So theo từng nhóm ý định mua có trước can thiệp.
    n_wide = d.pivot(index="intent", columns="treated", values="n")
    rate_wide = d.pivot(index="intent", columns="treated", values="rate")
    within = rate_wide[1] - rate_wide[0]

    # Cơ cấu đích: high 500/1000, low 500/1000.
    target = d.groupby("intent")["n"].sum() / d["n"].sum()
    standardized_t = float((target * rate_wide[1]).sum())
    standardized_c = float((target * rate_wide[0]).sum())
    standardized_difference = standardized_t - standardized_c
    return {
        "data": d, "arm": arm, "n_wide": n_wide,
        "rate_wide": rate_wide, "within": within,
        "target": target,
        "raw_t": raw_t, "raw_c": raw_c,
        "crude": crude_difference,
        "std_t": standardized_t, "std_c": standardized_c,
        "adjusted": standardized_difference,
    }

rct = summarize_study("randomized")
obs = summarize_study("observational")

# 4. Cùng các tỷ lệ bên trong nhóm, khác phân bổ.
assert np.allclose(rct["within"].sort_index(), [0.1, 0.1])
assert np.allclose(obs["within"].sort_index(), [0.1, 0.1])
assert np.isclose(rct["raw_t"], 0.45)
assert np.isclose(rct["raw_c"], 0.35)
assert np.isclose(rct["crude"], 0.10)
assert np.isclose(obs["raw_t"], 0.60)
assert np.isclose(obs["raw_c"], 0.20)
assert np.isclose(obs["crude"], 0.40)
assert np.isclose(obs["std_t"], 0.45)
assert np.isclose(obs["std_c"], 0.35)
assert np.isclose(obs["adjusted"], 0.10)
assert np.isclose(obs["crude"] - obs["adjusted"], 0.30)

# 5. Propensity được tính từ việc phân B theo intent ở mẫu quan sát.
obs_df = obs["data"].copy()
n_wide = obs["n_wide"]
propensity = n_wide[1] / (n_wide[1] + n_wide[0])
assert np.isclose(propensity.loc["high"], 0.8)
assert np.isclose(propensity.loc["low"], 0.2)
obs_df["e"] = obs_df["intent"].map(propensity)

# IPW chuẩn hóa theo tổng trọng số trong mỗi arm.
treated = obs_df[obs_df["treated"].eq(1)]
control = obs_df[obs_df["treated"].eq(0)]
ipw_t = (treated["converted"] / treated["e"]).sum() / (
    treated["n"] / treated["e"]
).sum()
ipw_c = (control["converted"] / (1 - control["e"])).sum() / (
    control["n"] / (1 - control["e"])
).sum()
assert np.isclose(ipw_t, 0.45)
assert np.isclose(ipw_c, 0.35)
assert np.isclose(ipw_t - ipw_c, 0.10)

# 6. Xấp xỉ SE trong nghiên cứu randomization phân tầng,
# theo mô hình Bernoulli độc lập trong từng tổ hợp.
se_sq = 0.0
for intent in ["high", "low"]:
    w = rct["target"].loc[intent]
    p1 = rct["rate_wide"].loc[intent, 1]
    p0 = rct["rate_wide"].loc[intent, 0]
    n1 = rct["n_wide"].loc[intent, 1]
    n0 = rct["n_wide"].loc[intent, 0]
    se_sq += w**2 * (
        p1 * (1 - p1) / n1 + p0 * (1 - p0) / n0
    )

se_rct = np.sqrt(se_sq)
ci_rct_approx = (
    rct["adjusted"] - 1.96 * se_rct,
    rct["adjusted"] + 1.96 * se_rct,
)
assert np.isclose(se_sq, 0.0007)
assert np.isclose(se_rct, np.sqrt(0.0007))
assert 0.048 < ci_rct_approx[0] < 0.049
assert 0.151 < ci_rct_approx[1] < 0.152

print("RCT chênh thô:", f"{100*rct['crude']:.2f} pp")
print("Quan sát chênh thô:", f"{100*obs['crude']:.2f} pp")
print("Quan sát sau chuẩn hóa:", f"{100*obs['adjusted']:.2f} pp")
print("Quan sát IPW:", f"{100*(ipw_t-ipw_c):.2f} pp")
print("RCT CI xấp xỉ (pp):", np.array(ci_rct_approx) * 100)
```

**Cách đọc đúng phần mã:**

- `crude` là **chênh lệch quan sát của các arm**; trong RCT, nhờ phân bổ ngẫu nhiên hợp lệ, nó ước lượng tác động trung bình theo thiết kế. Trong nghiên cứu quan sát, không được coi thô là nhân quả.
- `adjusted` dùng cùng cơ cấu high/low **trên tổng thể mục tiêu**; nếu không có exchangeability sau X thì nó chỉ là **chênh lệch đã chuẩn hóa**, chưa phải ATE nhân quả.
- `ipw_t` và `ipw_c` sử dụng số thành công/không thành công nhóm và trọng số thích hợp. Không gọi **tổng trọng số** là số người mới được đo.
- `ci_rct_approx` chỉ là **xấp xỉ Bernoulli** cho thiết kế đã mô tả, không tự phù hợp với RCT có phân bổ theo cụm hoặc tỉ lệ mất kết quả khác nhau.
- Đoạn mã **không tính CI cho ước lượng quan sát** vì phương sai phụ thuộc việc propensity có được ước lượng hay không, cấu trúc dữ liệu cá thể/cụm và giả định mô hình. Không sao chép CI RCT gán cho nghiên cứu quan sát.

## 11. R cơ bản: đối chiếu phân tầng và IPW

Đoạn R dùng **hai bộ số liệu tổng hợp độc lập** như bảng đã cho, giữ nguyên mẫu số:

```r
dat <- data.frame(
  study = c(rep("randomized", 4), rep("observational", 4)),
  intent = rep(c("high", "high", "low", "low"), 2),
  treated = rep(c(1, 0, 1, 0), 2),
  n = c(250, 250, 250, 250, 400, 100, 100, 400),
  converted = c(175, 150, 50, 25, 280, 60, 20, 40)
)
stopifnot(
  nrow(dat) == 8L,
  all(dat$n > 0),
  all(dat$converted >= 0),
  all(dat$converted <= dat$n)
)

summarize_study <- function(d) {
  t <- d[d$treated == 1, ]
  c <- d[d$treated == 0, ]
  crude <- sum(t$converted) / sum(t$n) -
           sum(c$converted) / sum(c$n)

  # Mỗi nhóm high/low được tính theo cơ cấu đích của study.
  total_n <- sum(d$n)
  adjusted <- 0
  for (g in c("high", "low")) {
    sub <- d[d$intent == g, ]
    target_weight <- sum(sub$n) / total_n
    p1 <- sum(sub$converted[sub$treated == 1]) /
          sum(sub$n[sub$treated == 1])
    p0 <- sum(sub$converted[sub$treated == 0]) /
          sum(sub$n[sub$treated == 0])
    adjusted <- adjusted + target_weight * (p1 - p0)
  }
  c(crude = crude, standardized = adjusted)
}

rct <- subset(dat, study == "randomized")
obs <- subset(dat, study == "observational")
rr <- summarize_study(rct)
oo <- summarize_study(obs)

stopifnot(
  abs(rr["crude"] - 0.10) < 1e-12,
  abs(rr["standardized"] - 0.10) < 1e-12,
  abs(oo["crude"] - 0.40) < 1e-12,
  abs(oo["standardized"] - 0.10) < 1e-12
)

# Propensity từ cơ cấu B/A trong từng intent quan sát.
obs$e <- ifelse(obs$intent == "high", 0.80, 0.20)
t <- subset(obs, treated == 1)
c <- subset(obs, treated == 0)

ipw_t <- sum(t$converted / t$e) / sum(t$n / t$e)
ipw_c <- sum(c$converted / (1 - c$e)) /
         sum(c$n / (1 - c$e))
stopifnot(
  abs(ipw_t - 0.45) < 1e-12,
  abs(ipw_c - 0.35) < 1e-12,
  abs((ipw_t - ipw_c) - 0.10) < 1e-12
)

cat("RCT: chênh thô:", rr["crude"], "\n")
cat("Quan sát: chênh thô:", oo["crude"], "\n")
cat("Quan sát: chênh sau chuẩn hóa:", oo["standardized"], "\n")
cat("Quan sát: chênh IPW:", ipw_t - ipw_c, "\n")
```

**Lưu ý:** khi chuyển sang dữ liệu thật, `T` và `Y` cần định nghĩa theo **thời điểm**, và biến điều chỉnh phải có trước T. Mã R ở đây dùng `e(high)=0,8`, `e(low)=0,2` tính chính xác từ bảng tổng hợp giả định; với dữ liệu nhiều biến, cần ước lượng propensity và kiểm tra cân bằng/overlap đúng phương pháp.

## 12. Đánh giá độ tin cậy trước khi viết khuyến nghị

### 12.1. Một câu trả lời tốt không chỉ là “bao nhiêu pp?”

Để đưa kết quả vào quyết định kinh doanh, cần biết:

1. **Đây là hiệu ứng của cái gì?** B/A khác nhau ở một ưu đãi hay đồng thời khác thời gian gửi, nhóm người nhận, nội dung, trải nghiệm?
2. **Ai là đối tượng mục tiêu?** Người mới, người quay lại, khách đủ điều kiện trong tháng hay toàn bộ người dùng tương lai?
3. **Lợi ích kinh doanh thực tế?** +10 pp tương đương thêm bao nhiêu giao dịch, biên đóng góp bao nhiêu, chi phí ưu đãi là bao nhiêu?
4. **Thiết kế hỗ trợ nhân quả tới đâu?** RCT hợp lệ hay điều chỉnh quan sát theo X; có thể còn U chưa đo không?
5. **Có rủi ro ngược chiều không?** Hoàn tiền, doanh thu trên mỗi đơn, doanh nghiệp chi nhiều ưu đãi cho khách vốn đã mua?
6. **Độ bất định là bao nhiêu?** Cỡ mẫu và số đơn vị phân bổ độc lập, phương sai, CI, phân tích độ nhạy và độ ổn định theo thời gian?

Ví dụ trong **một kịch bản kinh tế giả định riêng**, nếu 10.000 người đủ điều kiện được triển khai và **ATE thật có thể vận chuyển sang nhóm đó bằng +10 pp**, thì số chuyển đổi tăng thêm **kỳ vọng** là `10.000×0,10=1.000`. Nhưng đây **không phải** 1.000 giao dịch đã thực hiện, và muốn tính ROI còn cần **giá trị biên trên mỗi chuyển đổi tăng thêm trừ chi phí ưu đãi và vận hành**. Nếu ATE thay đổi theo đối tượng, công thức phải chuẩn hóa theo cơ cấu rollout.

### 12.2. Phân tích độ nhạy trong nghiên cứu quan sát

Không thể kiểm chứng đầy đủ **không còn gây nhiễu chưa đo** từ chính dữ liệu. Vì vậy có thể:

- Thử các tập biến `X` hợp lý có trước can thiệp, đã định nghĩa từ DAG; xem kết quả có ổn định không.
- Báo balance và overlap sau matching/weighting; nêu vùng không hỗ trợ so sánh.
- Dùng **negative-control outcomes/exposures** khi có lập luận hợp lý, hoặc placebo test với kết quả không thể bị tác động theo thời gian.
- Kiểm tra **thời điểm tác động**: nếu “tác động” xuất hiện **trước** can thiệp, cần nghi ngờ khác biệt sẵn có hoặc mô hình sai.
- Thực hiện độ nhạy đối với yếu tố gây nhiễu chưa đo, chẳng hạn nêu mức độ gây nhiễu cần lớn bao nhiêu để giải thích hết chênh lệch quan sát.
- Nếu có thể, xác nhận bằng một **RCT nhỏ hoặc triển khai từng bước có phân bổ ngẫu nhiên**.

**Không được coi việc hai mô hình khác nhau cùng cho +10 pp là chứng minh nhân quả.** Hai mô hình có thể cùng mắc sai lầm do cùng bỏ sót `U`, xử lý sai dữ liệu hoặc cùng chỉ xét người dùng còn hoạt động.

## 13. Những sai lầm thường gặp

| Nhận định hoặc thao tác sai | Vì sao sai | Cách sửa |
|:--|:--|:--|
| “B có 60%, A có 20%, vậy B gây tăng 40 pp.” | B được gửi nhiều cho nhóm high; **selection/confounding**. | Xem cơ chế phân bổ và so trong nhóm phù hợp. |
| “Đã hồi quy thêm `X` nên chắc chắn ra tác động nhân quả.” | Có thể còn `U` chưa đo, positivity kém hoặc biến sau can thiệp. | DAG, giả định trao đổi có điều kiện, sensitivity analysis. |
| “Randomization làm các nhóm chắc chắn giống nhau về mọi biến.” | Cân bằng là tính chất của **phân bố ngẫu nhiên**, không cam kết mẫu hữu hạn cân hoàn hảo. | Kiểm tra thiết kế/phân bổ và báo bất định. |
| “Đã random nên có thể chỉ giữ người thực thấy B.” | Lọc sau phân bổ phá **so sánh theo ITT** và tạo lựa chọn có điều kiện. | Giữ nhóm theo phân bổ; tách không tuân thủ và estimand. |
| “Mỗi dòng đơn hàng là một người dùng độc lập.” | Có người/cửa hàng nhiều dòng; sai cỡ mẫu độc lập. | Chốt grain, phân bổ cụm, dùng SE phù hợp. |
| “Điều chỉnh theo số lượt nhấp sau ưu đãi giúp công bằng hơn.” | Lượt nhấp có thể là **mediator**, làm đổi estimand hoặc tạo bias. | Chỉ định biến điều chỉnh theo DAG và thời điểm. |
| “IPW tạo thêm 500 khách mới.” | Trọng số không phải dữ liệu quan sát mới. | Báo cả `n` thật, phân bố trọng số và ESS. |
| “Propensity bằng 0/1 thì vẫn dùng IPW.” | Thiếu overlap, trọng số không xác định/vô hạn. | Giới hạn estimand, thiết kế lại hoặc thừa nhận không nhận diện. |
| “Nhiều dữ liệu sẽ tự sửa gây nhiễu.” | Bias hệ thống có thể tồn tại dù `n` rất lớn. | Xem thiết kế và dữ liệu phản thực, không chỉ sample size. |
| “Khoảng CI RCT có thể gán nguyên cho ước lượng IPW.” | Phương sai và đơn vị độc lập khác. | Ước lượng phương sai phù hợp từng thiết kế. |
| “Không có p-value nhỏ nghĩa là hai phương án tương đương.” | Thiếu power không chứng minh tương đương. | Dùng biên tương đương/non-inferiority và thiết kế phù hợp. |
| “RCT trong một thành phố áp dụng chắc chắn cho mọi nơi.” | Suy rộng phụ thuộc cơ cấu dân số và bối cảnh. | Xác định tổng thể, kiểm tra external validity và dị biệt hiệu ứng. |

### 13.1. Cách diễn đạt trung thực kết quả

**Với RCT giả định** ở mục 4:

> Trong một thử nghiệm giả định có phân bổ ngẫu nhiên B/A trong hai nhóm ý định mua, tỷ lệ chuyển đổi của B là 45% và A là 35%; chênh lệch **+10 điểm phần trăm**. Dưới thiết kế ngẫu nhiên hóa, định nghĩa kết quả và giả định theo dõi được nêu rõ, đây là ước lượng tác động của việc phân bổ B trong mẫu và tổng thể thích hợp; chưa phải bảo đảm mức tăng sẽ cố định sau triển khai.

**Với nghiên cứu quan sát giả định** ở mục 4:

> Trong dữ liệu không ngẫu nhiên, B đạt 60% và A đạt 20%, chênh thô **+40 điểm phần trăm**. B được ưu tiên cho khách có mức sẵn sàng mua cao. Khi chuẩn hóa theo hai nhóm ý định mua có trước can thiệp, chênh lệch còn **+10 điểm phần trăm**. Diễn giải chênh lệch này là tác động nhân quả **chỉ có thể đặt ra nếu giả định không còn gây nhiễu trong từng nhóm, positivity và đo lường nhất quán là hợp lý**.

Hai câu báo cáo **khác nhau về độ mạnh của kết luận**, dù cùng có con số +10 pp sau khi cân bằng cơ cấu.

## 14. Bài tập tự kiểm tra

**Tình huống độc lập với hai nghiên cứu ở mục 4:** một nền tảng học tập gửi thông báo khuyến khích dùng thử tính năng mới. Nhóm vận hành **không phân ngẫu nhiên**: người quan tâm cao (`high`) thường nhận thông báo hơn người quan tâm thấp (`low`).

Mỗi người được tính một lần, `Y=1` nếu dùng thử trong vòng bảy ngày; `T=1` nếu nhận thông báo, `T=0` nếu không. Biến ý định quan tâm được đo **trước thông báo**. Tổng thể nghiên cứu gồm **1.000 người**, trong đó **600 high** và **400 low**.

| Ý định trước can thiệp | Nhận thông báo `T` | Số người | Số dùng thử |
|:--|--:|--:|--:|
| High | 1 | **480** | **336** |
| High | 0 | **120** | **72** |
| Low | 1 | **80** | **16** |
| Low | 0 | **320** | **32** |

**Yêu cầu — làm trước khi xem đáp án:**

1. Tính tổng người nhận và không nhận thông báo, tổng số dùng thử và tỷ lệ dùng thử **thô** của hai phương án. Chênh lệch thô bằng bao nhiêu **điểm phần trăm**?
2. Tính tỷ lệ dùng thử khi có/không có thông báo **trong từng nhóm high/low** và chênh lệch của từng nhóm.
3. Chuẩn hóa về đúng cơ cấu đích **60% high, 40% low**. Tỷ lệ dự báo nếu toàn bộ cùng nhận thông báo, cùng không nhận thông báo và chênh lệch chuẩn hóa là bao nhiêu?
4. Tính propensity nhận thông báo `e(high)` và `e(low)`; viết trọng số IPW cho người nhận và người không nhận ở mỗi nhóm.
5. Tính lại các tỷ lệ bằng IPW chuẩn hóa, đối chiếu với câu 3. Có thể khẳng định chênh lệch chuẩn hóa là nhân quả chỉ từ bảng này không?
6. Giả sử có thể làm **một RCT phân tầng mới** với đúng **600 high và 400 low**, chia ngẫu nhiên 50/50 **trong từng nhóm**, hãy đề xuất số người được phân bổ mỗi phương án theo nhóm. Nếu tỷ lệ kết quả **tình cờ** khớp các tỷ lệ trong bảng quan sát, chênh lệch gộp của RCT sẽ là bao nhiêu? Nêu rõ đây là **kịch bản giả định khác**, không phải dữ liệu đã thu.

### Đáp án tự đối chiếu

**1. Chênh thô:**

```text
Nhận T=1: n=480+80=560; dùng thử=336+16=352.
Tỷ lệ nhận = 352/560 ≈ 62,86%.

Không nhận T=0: n=120+320=440; dùng thử=72+32=104.
Tỷ lệ không nhận = 104/440 ≈ 23,64%.

Chênh thô = 352/560 − 104/440
          ≈ 0,392208 = +39,22 điểm phần trăm.
```

**2. Trong từng nhóm:**

```text
High: 336/480 = 70%; 72/120 = 60%; chênh +10 pp.
Low:  16/80 = 20%;   32/320 = 10%; chênh +10 pp.
```

**3. Chuẩn hóa theo cơ cấu đích:**

```text
Tỷ lệ nếu nhận theo mô hình trong nhóm
  = 0,60×0,70 + 0,40×0,20 = 0,50 = 50%.

Tỷ lệ nếu không nhận theo mô hình trong nhóm
  = 0,60×0,60 + 0,40×0,10 = 0,40 = 40%.

Chênh chuẩn hóa = 50% − 40% = +10 pp.
Chênh thô ≈ +39,22 pp; chênh chuẩn hóa = +10 pp.
```

**4. Propensity và trọng số:**

```text
e(high) = 480/600 = 0,80.
e(low)  =  80/400 = 0,20.

Nhóm high: nhận T=1 trọng số 1/0,80 = 1,25;
           không nhận T=0 trọng số 1/0,20 = 5,00.

Nhóm low:  nhận T=1 trọng số 1/0,20 = 5,00;
           không nhận T=0 trọng số 1/0,80 = 1,25.
```

**5. IPW chuẩn hóa theo tổng trọng số:**

```text
Nhận thông báo:
  chuyển đổi có trọng số = 336/0,80 + 16/0,20
                         = 420 + 80 = 500.
  người có trọng số = 480/0,80 + 80/0,20
                    = 600 + 400 = 1.000.
  tỷ lệ = 500/1.000 = 50%.

Không nhận thông báo:
  dùng thử có trọng số = 72/0,20 + 32/0,80
                       = 360 + 40 = 400.
  người có trọng số = 120/0,20 + 320/0,80
                    = 600 + 400 = 1.000.
  tỷ lệ = 400/1.000 = 40%.

Chênh IPW = +10 pp.
```

Kết quả IPW và chuẩn hóa theo nhóm khớp. Nhưng **không đủ căn cứ khẳng định tác động nhân quả** nếu còn yếu tố `U` chưa đo khiến người quan tâm hơn được chọn nhận thông báo ngay trong nhóm high/low. Cần giả định exchangeability, consistency, positivity, đo đủ kết quả và cân nhắc nghiên cứu xác nhận.

**6. RCT phân tầng giả định khác:**

```text
High 600 người: random 300 nhận, 300 không nhận.
Low  400 người: random 200 nhận, 200 không nhận.

Giả sử kết quả mỗi nhóm tình cờ bằng tỷ lệ trên:
  High nhận:     300×70% = 210 dùng thử;
  High không:    300×60% = 180 dùng thử;
  Low nhận:      200×20% =  40 dùng thử;
  Low không:     200×10% =  20 dùng thử.

Nhóm nhận: 250/500 = 50%.
Nhóm không: 200/500 = 40%.
Chênh RCT: +10 pp.
```

Đó là **kịch bản tính toán giả định riêng**, không được gộp số liệu RCT tưởng tượng với bộ quan sát. Cơ chế ngẫu nhiên hóa mới, khi thực thi hợp lệ và đo kết quả đầy đủ, hỗ trợ cách diễn giải nhân quả mạnh hơn; nó **không bảo đảm** lần thử nghiệm thật sẽ cho chính xác các số đếm dự kiến.

## 15. Checklist chọn và báo thiết kế suy luận nhân quả

- [ ] Đã viết rõ **câu hỏi nhân quả**, hai phương án can thiệp, kết quả và thời gian quan sát.
- [ ] Đã xác định **ATE, ATT, ITT hay estimand khác**, tổng thể mục tiêu và đơn vị phân bổ độc lập.
- [ ] Đã phân biệt **phân bổ ngẫu nhiên** với **quan sát ai đã nhận**, và đối soát actual exposure/tuân thủ nếu là RCT.
- [ ] Đã mô tả **DAG hợp lý**, các confounder có trước T, mediator sau T và nguy cơ collider/selection bias.
- [ ] Đã so **cơ cấu ban đầu** giữa hai phương án; không chỉ so tỷ lệ chuyển đổi gộp.
- [ ] Với nghiên cứu quan sát, đã ghi rõ **conditional exchangeability**, positivity, consistency và giới hạn unmeasured confounding.
- [ ] Nếu dùng chuẩn hóa/IPW, đã kiểm tra **overlap, propensity, cân bằng sau điều chỉnh, trọng số lớn** và nguồn bất định.
- [ ] Với RCT, đã kiểm tra **đúng ngẫu nhiên hóa, SRM, cỡ mẫu, missing, spillover và phân tích theo phân bổ**.
- [ ] Đã nêu **ước lượng điểm, độ bất định phù hợp thiết kế, mức tác động có ý nghĩa kinh doanh và chỉ số an toàn**.
- [ ] Đã phân biệt **internal validity** với khả năng **suy rộng** sang bối cảnh và đối tượng khác.
- [ ] Đã lưu **định nghĩa KPI, dữ liệu, giả định, mã, thiết kế phân bổ, quy tắc lọc và phân tích độ nhạy** để tái chạy.

**Ghi nhớ:** Trong dữ liệu có ngẫu nhiên hóa hợp lệ, khác biệt B/A có cơ sở mạnh hơn để ước lượng tác động của **phân bổ can thiệp**. Trong dữ liệu quan sát, chênh lệch thô có thể bị pha trộn bởi **ai được chọn nhận can thiệp**; chuẩn hóa theo biến đã đo có thể cải thiện phép so sánh nhưng **không tự chứng minh không còn nhiễu**. Với DATA_ANALYTICS, hãy chọn thiết kế dựa trên câu hỏi nhân quả, định nghĩa rõ estimand, đối soát dữ liệu và chỉ đưa ra khuyến nghị khi giả định nhận diện, độ bất định và giới hạn suy rộng được trình bày minh bạch.
