# Phân tích giỏ hàng bằng support, confidence và lift

Một nhà phân tích nhận thấy người đặt **thùng đóng đồ** thường đồng thời đặt **dịch vụ chuyển nhà**. Một dashboard báo “60% giỏ có thùng đồ cũng có chuyển nhà”, và đề xuất quảng bá chuyển nhà cho mọi người mua thùng. Nhưng nếu chuyển nhà vốn đã có trong **50% tất cả giỏ**, tỷ lệ 60% thật sự bổ sung bao nhiêu thông tin? Liệu đó là dấu hiệu một gói dịch vụ phù hợp, một mối liên hệ ngẫu nhiên trong mẫu nhỏ, hay chỉ là hệ quả của chương trình khuyến mại chung?

Ba thước đo cơ bản của **market basket analysis** — **support, confidence và lift** — giúp trả lời phần định lượng của câu hỏi. Tuy nhiên, để quyết định có nên giới thiệu gói sản phẩm, nhà phân tích còn phải xác định **giỏ hàng là gì**, sản phẩm nào được đếm, mẫu số lấy từ đâu, cách lọc giỏ hợp lệ, thời điểm dữ liệu, độ vững của luật và hậu quả kinh doanh.

Bài thuộc chương **Giá trị khách hàng** của **DATA_ANALYTICS**, nơi một câu hỏi kinh doanh cần được chuyển thành kế hoạch phân tích dữ liệu bằng Python hoặc R để hình thành **khuyến nghị có căn cứ**. Ví dụ sử dụng **một sàn dịch vụ chuyển nhà giả định**: người chuẩn bị thuê/chuyển chỗ ở có thể thêm thùng đồ, dịch vụ chuyển nhà, vệ sinh, lắp internet hoặc lưu kho vào một đơn. Đây là **bối cảnh học tập**, không phải mô tả dịch vụ, khách hàng hoặc chính sách đang tồn tại ở một công ty cụ thể.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Định nghĩa **transaction/basket**, **item**, **itemset**, **antecedent**, **consequent** và **association rule** theo đúng đơn vị.
2. Chọn cohort đơn hàng, khoảng thời gian, trạng thái hoàn tất và cách xử lý giỏ rỗng, đơn hoàn/hủy, sản phẩm trùng.
3. Tính **support, confidence, lift** bằng **xác suất có điều kiện và số đếm**.
4. Giải thích **lift = 1**, **lift lớn hơn 1** và **lift nhỏ hơn 1** mà không suy ra nhân quả.
5. Nhận ra **confidence cao vì sản phẩm đích quá phổ biến** và **lift rất cao vì mẫu quá ít**.
6. Phân biệt hai chiều luật `X\to Y` và `Y\to X`; giải thích vì sao **support/lift đối xứng** nhưng **confidence không đối xứng**.
7. Viết luật nhiều mặt hàng ở vế trái, kiểm tra **support của toàn bộ tập** và tránh chia cho mẫu số sai.
8. Áp dụng ngưỡng **min_support**, **min_confidence**, **min_lift**, đánh giá độ ổn định và tính thực dụng.
9. Tạo bảng one-hot và khai thác tập phổ biến bằng **Python/pandas**; tính luật bằng **base R**; tạo số đếm kiểm chứng bằng **SQL**.
10. Hiểu nguyên lý **Apriori**, giới hạn tính toán, nhiều phép so sánh và nguy cơ overfitting khi quét hàng nghìn luật.
11. Kiểm tra **biến thiên theo kênh, mùa vụ, nhóm đơn hàng**, nguồn cung và sự thay đổi chính sách.
12. Phân biệt **association** với **recommendation uplift**, bảo vệ quyền riêng tư và thiết kế hậu kiểm/A/B có guardrails.

## 2. Câu hỏi kinh doanh và phạm vi mô tả

Ví dụ câu hỏi:

> “Trong các đơn dịch vụ chuyển chỗ ở đã hoàn tất của tháng giả định, những cặp nhóm dịch vụ nào xuất hiện cùng nhau đủ thường xuyên, và việc thấy dịch vụ X trong giỏ có liên quan thế nào tới xác suất giỏ cũng có Y?”

Định nghĩa kết quả cần giao:

- **Một bảng số đếm** cho các dịch vụ và cặp dịch vụ.
- **Một bảng luật X→Y** có support, confidence, lift, số giỏ ở tử số và mẫu số.
- **Một shortlist** luật vượt ngưỡng đã chốt, với cảnh báo mẫu nhỏ.
- **Một phân tích độ nhạy** theo kỳ, kênh, loại người mua/nhóm dịch vụ khi đủ dữ liệu.
- **Một khuyến nghị hành động cần kiểm chứng**, không tự khẳng định đưa gợi ý sẽ làm khách mua thêm.

**Không phải câu hỏi bài này:** “Người mua thùng đồ **sẽ** mua chuyển nhà trong tương lai?” vì giỏ trong cùng giao dịch không cung cấp trình tự tương lai. Đây cũng không phải mô hình **customer lifetime value (CLV)**: luật mua kèm mô tả sự đồng hiện diện, chưa quy đổi lợi nhuận, tần suất quay lại, chi phí phục vụ hoặc thời gian tồn tại của khách hàng.

## 3. Định nghĩa giỏ hàng đúng grain

Trong bài, mỗi **giỏ hàng** là **một đơn đã hoàn tất** (`order_id`), trong cửa sổ:

\[
[2026\text{-}11\text{-}01\ 00{:}00\ \mathrm{UTC},\
 2026\text{-}12\text{-}01\ 00{:}00\ \mathrm{UTC}).
\]

Quy tắc:

| Thành phần | Định nghĩa minh họa | Vì sao cần |
| --- | --- | --- |
| **Unit** | `order_id` duy nhất | Không trộn số dòng item, session hay người |
| **Cohort** | Đơn hoàn tất, hợp lệ, được phép phân tích trong kỳ | Mẫu số không thay khi lọc luật |
| **Item** | Một **nhóm dịch vụ**: B, M, C, I, S | Hàng trăm SKU thùng khác cỡ không gây nổ luật |
| **Presence** | `1` nếu nhóm dịch vụ xuất hiện hợp lệ ít nhất một lần trong đơn | Một đơn có 5 thùng vẫn chỉ có B=1 |
| **Missing** | Chưa rõ sản phẩm do dữ liệu lỗi = **unknown**, không tự đặt 0 | Phân biệt không mua và không đo được |
| **Refund/cancel** | Quy tắc trạng thái theo snapshot đã được công bố | Không trộn đơn thất bại với đơn hoàn tất |
| **Thời điểm** | `order_completed_at` cho cohort, `data_as_of` đủ độ trễ | Tránh backfill và hoàn tiền muộn đổi số |
| **Khoảng phân tích** | Toàn bộ 20 đơn ví dụ có ít nhất một nhóm dịch vụ | Các giỏ có thực sự cùng cơ hội mua không? |

Nếu một khách tạo **ba đơn khác nhau**, họ đóng góp **ba giỏ**. Đây là **basket-level association**, không đồng nghĩa “60% số người mua thùng cũng mua chuyển nhà”. Nếu cần xác suất **theo người** trong 30 ngày, phải đổi unit thành **customer-period** và định nghĩa giỏ tập hợp từ các đơn — lúc đó các số đếm sẽ khác.

### 3.1. Dòng đơn hàng khác sự có mặt của item

Ví dụ đơn T01 có 3 dòng thùng đồ B, 1 dòng chuyển nhà M và 1 dòng vệ sinh C. Sau khi chuyển thành one-hot theo nhóm:

| order_id | B | M | C | I | S |
| --- | ---: | ---: | ---: | ---: | ---: |
| T01 | **1** | **1** | **1** | 0 | 0 |

**Không** dùng số lượng 3 thùng để đếm B ba lần trong support. Số lượng thùng, tiền chi cho thùng và doanh thu là **những metric bổ sung** nếu mục tiêu kinh doanh cần.

### 3.2. Chọn giỏ “đã hoàn tất” có thể thay kết luận

Chỉ các đơn đã hoàn tất thường loại những giỏ người dùng đã bỏ dở. Phân tích từ `completed_orders` trả lời **“sản phẩm nào xuất hiện cùng nhau trong đơn mua thành công?”**, không trực tiếp trả lời **“nên hiển thị gợi ý gì để cứu giỏ bỏ dở?”**. Muốn nghiên cứu cart abandonment, cần một cohort **mọi giỏ được tạo**, trạng thái giỏ đầy đủ và quy tắc snapshot riêng.

## 4. Năm nhóm dịch vụ và bộ dữ liệu 20 đơn

Ký hiệu:

| Mã | Tên nhóm dịch vụ giả định |
| --- | --- |
| **B** | Thùng đóng đồ (*Boxes*) |
| **M** | Chuyển nhà (*Moving*) |
| **C** | Vệ sinh (*Cleaning*) |
| **I** | Lắp internet (*Internet installation*) |
| **S** | Lưu kho (*Storage*) |

Đây là **20 giỏ được dựng có chủ đích cho học tập**; mỗi dòng là đúng một đơn đã hoàn tất, không phải khách hàng khác nhau, và mỗi item liệt kê tối đa một lần:

| Đơn | Các nhóm dịch vụ trong giỏ | Đơn | Các nhóm dịch vụ trong giỏ |
| --- | --- | --- | --- |
| T01 | B, M, C | T11 | M, C |
| T02 | B, M | T12 | M, C, I |
| T03 | B, M, I | T13 | M, S |
| T04 | B, M, C, I | T14 | M |
| T05 | B, M, S | T15 | C, I |
| T06 | B, M | T16 | C, I |
| T07 | B, C | T17 | C |
| T08 | B, C, I | T18 | I |
| T09 | B, I | T19 | I, S |
| T10 | B | T20 | S |

Ký hiệu số giỏ:

\[
N=20,\qquad n(X)=\#\{\text{giỏ chứa tất cả item trong }X\}.
\]

Nếu `X=\{B,M\}` thì `n(X)` là số đơn **có cả B và M**, không đòi chỉ có đúng hai sản phẩm; T01 có B, M, C **vẫn được tính** vào `n(B,M)`.

### 4.1. Đối soát tần suất từng item

| Item | Các đơn có item | Count | Support |
| --- | --- | ---: | ---: |
| B | T01–T10 | **10** | **50%** |
| M | T01–T06, T11–T14 | **10** | **50%** |
| C | T01, T04, T07, T08, T11, T12, T15, T16, T17 | **9** | **45%** |
| I | T03, T04, T08, T09, T12, T15, T16, T18, T19 | **9** | **45%** |
| S | T05, T13, T19, T20 | **4** | **20%** |

Tổng số **lượt hiện diện item theo giỏ** là `10+10+9+9+4=42`. **42 không phải N**; mẫu số để tính support là **20 giỏ**, không phải 42 item-presences.

### 4.2. Đối soát các cặp

| Cặp `X\cup Y` | Số đơn chứa cả hai | Count | Support |
| --- | --- | ---: | ---: |
| B, M | T01–T06 | **6** | **30%** |
| B, C | T01, T04, T07, T08 | **4** | **20%** |
| B, I | T03, T04, T08, T09 | **4** | **20%** |
| B, S | T05 | **1** | **5%** |
| M, C | T01, T04, T11, T12 | **4** | **20%** |
| M, I | T03, T04, T12 | **3** | **15%** |
| M, S | T05, T13 | **2** | **10%** |
| C, I | T04, T08, T12, T15, T16 | **5** | **25%** |
| C, S | — | **0** | **0%** |
| I, S | T19 | **1** | **5%** |

Các số này là **nguồn duy nhất cho mọi ví dụ tính luật chính**. Các ví dụ độc lập về 1.000 đơn hoặc 100 đơn ở phần sau **không được cộng vào bộ 20 đơn**.

## 5. Itemset và luật liên kết là gì?

Một **itemset** là một tập sản phẩm, ví dụ:

- `\{B\}`: một item (*1-itemset*).
- `\{B,M\}`: cặp (*2-itemset*).
- `\{B,M,C\}`: bộ ba (*3-itemset*).

Một **luật liên kết** (*association rule*) có dạng:

\[
\boxed{X\longrightarrow Y,\qquad X\cap Y=\varnothing.}
\]

Vế trái `X` là **antecedent** (điều kiện quan sát), vế phải `Y` là **consequent** (item cùng xuất hiện được quan tâm). Cả hai có thể chứa một hoặc nhiều item, nhưng trong bài này phần lớn minh họa `Y` một item.

Đọc `\{B\}\to\{M\}`:

> “Trong các giỏ **có B**, chúng ta quan tâm tỷ lệ giỏ **cũng có M**.”

**Không** đọc thành “mua B khiến người dùng mua M sau đó”. Một giỏ hàng cùng thời điểm không cung cấp bằng chứng thứ tự hoặc nguyên nhân.

## 6. Support: mức phổ biến của một itemset

Support là **tỷ lệ giỏ** có tất cả item trong tập:

\[
\boxed{\operatorname{support}(X)=\frac{n(X)}{N}.}
\]

Với luật `X\to Y`, **support của luật** là support **hợp hai vế**:

\[
\boxed{
\operatorname{support}(X\to Y)
=\operatorname{support}(X\cup Y)
=\frac{n(X\cup Y)}{N}.
}
\]

Trong bộ 20 đơn:

\[
\operatorname{support}(B)=\frac{10}{20}=0{,}50,
\]
\[
\operatorname{support}(M)=\frac{10}{20}=0{,}50,
\]
\[
\operatorname{support}(B\to M)
=\frac{n(B,M)}{N}
=\frac{6}{20}=0{,}30.
\]

**Diễn giải:** 30% của **toàn bộ 20 giỏ** có cả thùng đóng đồ và dịch vụ chuyển nhà. Support **không** trả lời “bao nhiêu % giỏ có B có M” — đó là **confidence**.

### 6.1. Support của bộ ba

T01 và T04 chứa cả B, M, C:

\[
\operatorname{support}(\{B,M,C\})=\frac{2}{20}=0{,}10.
\]

Khi thêm item vào một tập:

\[
X\subseteq Y\ \Rightarrow\
\operatorname{support}(Y)\le\operatorname{support}(X).
\]

Đây là **tính phản đơn điệu** (*anti-monotonicity*) quan trọng của thuật toán Apriori.

### 6.2. Support cao hữu ích nhưng chưa đủ

Một cặp có support cao có thể là vì **hai item riêng lẻ đều rất phổ biến**. Nếu support của cặp đúng bằng tích support riêng trong mẫu, hai item **không có dấu hiệu liên hệ** theo thước đo lift, dù số giỏ mua cùng nhiều.

Ngược lại, cặp hiếm support **0,1%** có thể có lift lớn, nhưng quá ít đơn để triển khai một đề xuất thương mại đáng tin cậy.

## 7. Confidence: xác suất điều kiện trong dữ liệu giỏ

Confidence của `X\to Y`:

\[
\boxed{
\operatorname{confidence}(X\to Y)
=\frac{\operatorname{support}(X\cup Y)}
{\operatorname{support}(X)}
=\frac{n(X\cup Y)}{n(X)}
}
\]

với `n(X)>0`.

Cho luật B→M:

\[
\operatorname{confidence}(B\to M)
=\frac{6}{10}
=\boxed{60\%}.
\]

**Diễn giải:** trong **10 giỏ có B**, **6 giỏ cũng có M**.

Đây là **tần suất điều kiện thực nghiệm**, ước lượng `P(M\mid B)` trên cohort giỏ định nghĩa. Nó không tự là xác suất mua trong tương lai cho một khách mới, vì dữ liệu có thể đổi theo kỳ, kênh hoặc nhóm khách hàng.

### 7.1. Confidence có hướng; support và lift không có hướng

Xét cặp M,S:

\[
\operatorname{confidence}(S\to M)
=\frac{2}{4}=50\%,
\]
\[
\operatorname{confidence}(M\to S)
=\frac{2}{10}=20\%.
\]

Hai luật có **cùng support = 2/20=10%** nhưng confidence khác nhau vì **mẫu số khác nhau**. Hướng của luật mô tả **điều kiện**, không phải hướng nhân quả.

### 7.2. Vì sao confidence cao có thể gây ngộ nhận?

Trong **ví dụ độc lập 1.000 đơn**, có:

- **900 đơn** có dịch vụ Y.
- **100 đơn** có X.
- **90 đơn** có cả X và Y.

Khi đó:

\[
\operatorname{confidence}(X\to Y)=90/100=90\%.
\]

Nghe rất ấn tượng. Nhưng xác suất nền `P(Y)=900/1000=90\%`, nghĩa là **có X hay không, tỷ lệ Y quan sát trong ví dụ vẫn như mức nền**. Lift sẽ bằng 1. **Không cộng các con số 1.000 đơn này vào dữ liệu 20 đơn.**

## 8. Lift: tỷ lệ điều kiện so với xác suất nền

Lift chuẩn hóa confidence bằng mức phổ biến của consequent:

\[
\boxed{
\operatorname{lift}(X\to Y)
=\frac{\operatorname{confidence}(X\to Y)}
{\operatorname{support}(Y)}
=\frac{
\operatorname{support}(X\cup Y)
}{
\operatorname{support}(X)\operatorname{support}(Y)
}.
}
\]

Với B→M:

\[
\operatorname{lift}(B\to M)
=\frac{0{,}60}{0{,}50}
=\boxed{1{,}20}.
\]

**Diễn giải:** trong dữ liệu này, tỷ lệ có M ở các giỏ có B **cao bằng 1,20 lần mức phổ biến M trong toàn cohort**. Ta cũng có thể nói **cao hơn 20% theo tỷ lệ tương đối so với nền**, không phải “tăng 20 điểm phần trăm” hoặc “giỏ được gợi ý sẽ mua thêm 20%”.

Sự chênh lệch **tuyệt đối** so với nền:

\[
P(M\mid B)-P(M)=60\%-50\%=10\text{ điểm phần trăm}.
\]

Lưu ý: **10 điểm phần trăm này cũng chỉ là mô tả liên hệ**, không là incremental uplift do một can thiệp.

### 8.1. Cách đọc ba miền lift

| Lift | Mô tả liên hệ trong cohort | Điều **không** được kết luận |
| --- | --- | --- |
| **>1** | X và Y xuất hiện cùng nhau **nhiều hơn** so với mức kỳ vọng từ support riêng trong giả định độc lập | Không chứng minh X gây Y |
| **=1** | Không thấy dư/thiếu đồng xuất hiện so với sản phẩm support riêng | Không chứng minh hai hành vi luôn độc lập ngoài mẫu |
| **<1** | X và Y xuất hiện cùng nhau **ít hơn** kỳ vọng độc lập | Không chứng minh một item cạnh tranh trực tiếp hoặc phải tránh gợi ý |

Giá trị lift đối xứng khi đổi hai vế:

\[
\operatorname{lift}(X\to Y)
=\operatorname{lift}(Y\to X),
\]

miễn là ta đang dùng **cùng một cohort và cùng support**. Điều này không đúng với confidence nói chung.

### 8.2. Một ví dụ lift = 1 ngay trong 20 giỏ

Tập S có **4/20=20%**, M có **10/20=50%**, cặp S,M có **2/20=10%**:

\[
\operatorname{confidence}(S\to M)=2/4=50\%,
\]
\[
\operatorname{lift}(S\to M)
=\frac{0{,}50}{0{,}50}
=\boxed{1}.
\]

Đặc biệt, **confidence 50% không chứng tỏ S kéo theo M** vì M vốn đã có ở 50% giỏ. Trường hợp này là một mẫu “confidence không thêm thông tin so với base rate”.

### 8.3. Một ví dụ lift < 1

Trong 20 giỏ, B và C cùng xuất hiện **4 lần**:

\[
\operatorname{confidence}(B\to C)=4/10=40\%,
\]
\[
\operatorname{support}(C)=9/20=45\%,
\]
\[
\operatorname{lift}(B\to C)
=0{,}40/0{,}45
\approx\boxed{0{,}889}.
\]

Ta quan sát C **ít gặp hơn ở giỏ có B** so với mức phổ biến chung, trong cohort nhỏ này. Không được vội kết luận B và C là sản phẩm **thay thế nhau** — khác biệt có thể do nhóm khách hàng, thời điểm, các gói khuyến mại hoặc ngẫu nhiên.

## 9. Ba thước đo trong cùng một bảng luật

| Luật | `n(X)` | `n(X\cup Y)` | Support | Confidence | Lift |
| --- | ---: | ---: | ---: | ---: | ---: |
| **B→M** | 10 | 6 | **30%** | **60%** | **1,200** |
| **M→B** | 10 | 6 | **30%** | **60%** | **1,200** |
| **C→I** | 9 | 5 | **25%** | **55,56%** | **1,235** |
| **I→C** | 9 | 5 | **25%** | **55,56%** | **1,235** |
| **S→M** | 4 | 2 | **10%** | **50%** | **1,000** |
| **M→S** | 10 | 2 | **10%** | **20%** | **1,000** |
| **B→C** | 10 | 4 | **20%** | **40%** | **0,889** |

Ví dụ C→I:

\[
\operatorname{support}(C,I)=\frac{5}{20}=25\%,
\]
\[
\operatorname{confidence}(C\to I)=\frac59\approx55{,}56\%,
\]
\[
\operatorname{lift}(C\to I)
=\frac{5/9}{9/20}
=\frac{100}{81}
\approx\boxed{1{,}235}.
\]

**Nhận xét:** B→M có **support cao hơn C→I** (30% vs 25%), nhưng C→I có **lift lớn hơn** (≈1,235 vs 1,200). Không thể xếp hạng “luật tốt hơn” bằng một trục duy nhất, nhất là khi các difference nhỏ và chỉ có 20 giỏ.

### 9.1. Luật chỉ được tính khi mẫu số hợp lệ

Nếu không có giỏ nào chứa X, `n(X)=0`, confidence **không định nghĩa**. Nếu không có giỏ nào chứa Y, lift không định nghĩa theo công thức chia cho `support(Y)=0`. Không tự gán `Inf` hoặc 0 để xếp hạng như một luật có bằng chứng.

## 10. Tính luật nhiều mặt hàng bên trái

Luật:

\[
\{B,C\}\longrightarrow I
\]

có:

- `n(B,C)=4` (T01, T04, T07, T08).
- `n(B,C,I)=2` (T04, T08).
- `n(I)=9`.

Do đó:

\[
\operatorname{support}(\{B,C\}\to I)=2/20=10\%,
\]
\[
\operatorname{confidence}(\{B,C\}\to I)=2/4=50\%,
\]
\[
\operatorname{lift}(\{B,C\}\to I)
=0{,}50/0{,}45
\approx1{,}111.
\]

**Sai lầm thường gặp:** chia `n(B,C,I)=2` cho `n(B)=10` rồi nói confidence của `\{B,C\}\to I` là 20%. Mẫu số đúng là **số giỏ có đầy đủ antecedent `\{B,C\}`**, tức `4`.

### 10.1. Luật antecedent dài dễ có confidence cao tình cờ

Trong dữ liệu chính, `\{M,I\}` có 3 giỏ, và 2 giỏ trong đó có C:

\[
\operatorname{confidence}(\{M,I\}\to C)=2/3\approx66{,}67\%,
\]
\[
\operatorname{lift}(\{M,I\}\to C)
=\frac{2/3}{9/20}\approx1{,}481.
\]

Lift này cao hơn B→M nhưng **toàn bộ luật chỉ dựa trên 2 đơn đồng xuất hiện** (support 10%). Tăng thêm hoặc bớt một đơn có thể thay đổi confidence rất mạnh. **Không lấy một luật antecedent dài, mẫu số 3, làm cơ sở duy nhất cho ngân sách chiến dịch.**

## 11. Apriori: cắt tỉa bằng tính phản đơn điệu của support

Thuật toán **Apriori** tìm các **frequent itemsets** có support vượt một ngưỡng `min\_support`, rồi sinh các luật từ chúng.

Mấu chốt:

\[
X\subseteq Y\ \Rightarrow\ \operatorname{support}(Y)\le\operatorname{support}(X).
\]

Vì vậy, nếu `\{B,S\}` chỉ có support 5%, thì mọi tập **chứa cả B và S**, ví dụ `\{B,M,S\}`, cũng có support **không quá 5%**. Nếu đặt `min\_support=20\%`, không cần xét tập lớn ấy như một frequent itemset.

~~~mermaid
flowchart TD
    A["Chọn cohort giao dịch và quy tắc item hợp lệ"] --> B["Tạo one-hot: 1 dòng/giỏ, 1 cột/item"]
    B --> C["Đếm support 1-itemsets"]
    C --> D["Giữ tập >= min_support"]
    D --> E["Sinh candidate (k+1)-itemsets từ tập phổ biến"]
    E --> F["Loại candidate có tập con không phổ biến"]
    F --> G["Đếm support candidate"]
    G --> H{"Còn frequent itemsets lớn hơn?"}
    H -->|Có| E
    H -->|Không| I["Sinh X→Y từ frequent itemsets"]
    I --> J["Tính confidence, lift và counts"]
    J --> K["Lọc ngưỡng và hậu kiểm nghiệp vụ"]
~~~

### 11.1. Ngưỡng minh họa của bài

Đặt trước:

- `min\_support=0{,}20`: ít nhất 20% của 20 đơn, tức **ít nhất 4 giỏ**.
- `min\_confidence=0{,}50`.
- `min\_lift>1{,}05` (điều kiện **nghiêm** `>`, không `\ge`).
- Vế trái và vế phải không trùng item; vế phải **một item** trong bảng shortlist.

Các frequent 1-itemsets: **B (10), M (10), C (9), I (9), S (4)**.

Các frequent 2-itemsets: **BM (6), BC (4), BI (4), MC (4), CI (5)**.

Không có bộ ba đạt support ≥20%, vì các bộ ba xuất hiện tối đa **2 giỏ** trong dữ liệu học tập này.

Khi sinh luật và lọc cả ba ngưỡng:

| Luật đạt điều kiện | Support | Confidence | Lift |
| --- | ---: | ---: | ---: |
| **B→M** | 30% | 60% | 1,200 |
| **M→B** | 30% | 60% | 1,200 |
| **C→I** | 25% | 55,56% | ≈1,235 |
| **I→C** | 25% | 55,56% | ≈1,235 |

Đây là **bốn luật vượt bộ lọc đã chọn**, **không phải bốn đề xuất triển khai đã được kiểm chứng**. Một luật hai chiều đều vượt ngưỡng **không** có nghĩa gợi ý theo cả hai hướng đều có cùng hiệu quả thương mại.

## 12. Lọc luật: confidence, lift và số giỏ cùng quan trọng

Nên giữ các cột:

| Tên trường | Cách đọc |
| --- | --- |
| `antecedent`, `consequent` | Quy tắc mặt hàng hai vế |
| `n_all_baskets` | Mẫu số chung của support |
| `n_antecedent` | Mẫu số của confidence |
| `n_consequent` | Base rate consequent |
| `n_joint` | Số giỏ có cả hai vế |
| `support_joint` | `n_joint/n_all_baskets` |
| `confidence` | `n_joint/n_antecedent` |
| `consequent_support` | `n_consequent/n_all_baskets` |
| `lift` | `confidence/consequent_support` |
| `snapshot`, `scope` | Cửa sổ, loại giỏ, chính sách hàng trả |

Một bảng chỉ có confidence và lift nhưng **không có counts** rất dễ làm quá mức độ tin cậy. `lift=2` từ 2 đơn đồng xuất hiện không có cùng độ chắc với `lift=2` từ 20.000 đơn hợp lệ.

### 12.1. Trường hợp lift cực lớn nhưng cực hiếm

**Ví dụ độc lập, không thuộc 20 giỏ:** trong `N=1000`, item X chỉ có `2` đơn, item Y chỉ có `5` đơn và **hai đơn X đều có Y**.

\[
\operatorname{support}(X,Y)=2/1000=0{,}2\%,
\]
\[
\operatorname{confidence}(X\to Y)=2/2=100\%,
\]
\[
\operatorname{lift}(X\to Y)
=1/(5/1000)=\boxed{200}.
\]

Lift **200** gây ấn tượng nhưng chỉ dựa trên **hai giỏ**. Nó có thể là một tín hiệu nghiên cứu item hiếm nếu business cho phép, **không đủ chứng minh một quy luật bền vững**. Việc kiểm tra quét hàng nghìn cặp trên dữ liệu hiếm càng dễ tạo các điểm số cực trị do ngẫu nhiên.

## 13. Các thước đo bổ sung: leverage và conviction

Ba thước đo cốt lõi thường đủ để bắt đầu, nhưng đôi khi cần thêm đại lượng để nhìn **mức chênh tuyệt đối** và **bất cân xứng của luật**.

### 13.1. Leverage

\[
\boxed{
\operatorname{leverage}(X\to Y)
=P(X\cap Y)-P(X)P(Y).
}
\]

Với B,M:

\[
0{,}30-(0{,}50)(0{,}50)
=\boxed{0{,}05}.
\]

Leverage 0,05 nghĩa là **cao hơn kỳ vọng độc lập 5 điểm phần trăm trên tổng số giỏ**, tương ứng **1 giỏ trên 20** trong ví dụ (6 quan sát so với 5 kỳ vọng theo tích tần suất). Đây vẫn không phải số đơn tăng thêm do giới thiệu sản phẩm.

Với S,M, leverage `0{,}10-(0{,}20)(0{,}50)=0`.

### 13.2. Conviction

Một định nghĩa thường dùng:

\[
\operatorname{conviction}(X\to Y)
=\frac{1-P(Y)}{1-\operatorname{confidence}(X\to Y)},
\]

khi mẫu số khác 0. Với B→M:

\[
\frac{1-0{,}5}{1-0{,}6}
=0{,}5/0{,}4=\boxed{1{,}25}.
\]

Conviction có **hướng** (khác lift), chú ý những giỏ có X nhưng không Y. Nếu confidence đúng 100%, công thức có mẫu số 0, thường được biểu diễn vô cùng; **đừng coi “vô cùng” là mức chắc chắn thống kê** khi `n(X)` rất nhỏ.

### 13.3. Odds ratio không phải lift

Trong bảng 2×2 của B và M trên 20 đơn:

|  | Có M | Không M | Tổng |
| --- | ---: | ---: | ---: |
| **Có B** | 6 | 4 | 10 |
| **Không B** | 4 | 6 | 10 |
| **Tổng** | 10 | 10 | 20 |

Odds ratio:

\[
OR=\frac{6\times6}{4\times4}
=\boxed{2{,}25},
\]

trong khi **lift=1,2**. OR so **odds**, lift so **tỷ số xác suất với mức nền**. Không gọi OR “lift 2,25” hoặc thay một thước đo bằng thước kia khi báo cáo.

## 14. Association không chứng minh trình tự hay quan hệ nhân quả

Hai sản phẩm cùng nằm trong một giỏ cho biết **co-occurrence**. Có ít nhất năm lời giải thích khả dĩ cho B→M có lift 1,2:

1. Người đang chuyển nhà **có nhu cầu chung** nên chọn cả thùng và dịch vụ.
2. Một **chiến dịch giảm giá gói** được hiển thị chung.
3. Kênh quảng cáo mang tới nhiều khách có nhu cầu chuyển nhà mạnh.
4. Hai dịch vụ nằm gần nhau trên UI hoặc là lựa chọn mặc định.
5. Chênh lệch do **dao động ngẫu nhiên** trong chỉ 20 giỏ.

Không thể biết lý do nào đúng từ support, confidence và lift một mình.

**Quan trọng:** Nếu một khách đã thêm cả B và M vào đơn, luật B→M trên **đơn hoàn tất** không có nghĩa là sau khi họ mua B, hệ thống còn cơ hội gợi ý M. Muốn thiết kế **next-best-offer**, phải biết **thời điểm hành động, giỏ tại thời điểm gợi ý và item chưa được chọn**, không chỉ quan hệ cùng mua ở cuối đơn.

### 14.1. Hai chiến lược khác nhau

- **Cross-sell trong giỏ đang xây:** khi B vừa được thêm, có thể thử **hiển thị gợi ý M nếu M chưa có**, với tính sẵn có, mức giá và ý định người dùng phù hợp.
- **Sequential recommendation:** phân tích lịch sử hành động `B\text{ tại }t_1` rồi `M\text{ tại }t_2>t_1`, dùng sequence mining hoặc mô hình theo thời gian. Đây là **bài toán khác** với association rule trên đơn hoàn tất.

**Hiệu quả** của mỗi chiến lược cần được đánh giá bằng thử nghiệm có đối chứng hoặc thiết kế nhân quả thích hợp, không suy từ lift của giỏ lịch sử.

## 15. Ý nghĩa kinh doanh: giá trị khách hàng không đồng nhất với đồng mua

Trong chương **Giá trị khách hàng**, luật giỏ hàng có thể hỗ trợ phát hiện **nhóm nhu cầu** và gợi ý nghiên cứu sản phẩm:

- **B→M:** cân nhắc nghiên cứu liệu người mua thùng có được lợi từ gợi ý chuyển nhà hay không.
- **C→I:** nghiên cứu xem vệ sinh và internet xuất hiện trong cùng giai đoạn chuyển nhà có nhu cầu gói đồng thời hay không.
- **B→C có lift thấp hơn 1:** kiểm tra liệu cơ cấu khách/giá/kênh dẫn tới ít đồng mua hơn hay chỉ là dao động mẫu.

Nhưng một quyết định kinh doanh phải xem thêm:

| Thành phần | Ví dụ câu hỏi |
| --- | --- |
| **Nhu cầu** | Item Y có thật sự hữu ích ở thời điểm hiển thị gợi ý? |
| **Biên lợi nhuận** | Thêm một đơn Y sau chi phí phục vụ, giảm giá, hoàn tiền có tạo giá trị? |
| **Nguồn cung** | Dịch vụ có đủ khả năng cung cấp ở nơi người dùng cần không? |
| **Trải nghiệm** | Có gây khó chịu, nhầm lẫn hoặc làm giảm conversion chính? |
| **Chất lượng** | Gợi ý làm tăng đơn hợp lệ hay chỉ tăng nhấp/đơn hủy? |
| **Phạm vi** | Luật có giữ trên kênh/thiết bị/thời gian khác không? |
| **Quyền riêng tư** | Việc sử dụng hành vi giỏ và gợi ý có đúng mục đích/quyền xử lý? |

**Một luật có lift cao là giả thuyết phân tích, không phải khuyến nghị bán thêm đã được chứng minh hiệu quả.**

## 16. Python/pandas: dựng 20 giỏ và bảng one-hot

Đoạn mã **tự chứa**, không tải dữ liệu thật. Một dòng trong `X` là một `order_id`, mỗi cột là một nhóm dịch vụ. Giá trị Boolean `True` nghĩa là nhóm xuất hiện **ít nhất một lần**.

~~~python
from itertools import combinations
import numpy as np
import pandas as pd

# Dữ liệu giả định y như bảng T01–T20 ở mục 4.
ITEMS = ["B", "M", "C", "I", "S"]
item_names = {
    "B": "Thùng đóng đồ",
    "M": "Chuyển nhà",
    "C": "Vệ sinh",
    "I": "Lắp internet",
    "S": "Lưu kho",
}
basket_items = [
    ["B", "M", "C"],       # T01
    ["B", "M"],            # T02
    ["B", "M", "I"],       # T03
    ["B", "M", "C", "I"],  # T04
    ["B", "M", "S"],       # T05
    ["B", "M"],            # T06
    ["B", "C"],            # T07
    ["B", "C", "I"],       # T08
    ["B", "I"],            # T09
    ["B"],                 # T10
    ["M", "C"],            # T11
    ["M", "C", "I"],       # T12
    ["M", "S"],            # T13
    ["M"],                 # T14
    ["C", "I"],            # T15
    ["C", "I"],            # T16
    ["C"],                 # T17
    ["I"],                 # T18
    ["I", "S"],            # T19
    ["S"],                 # T20
]
order_ids = [f"T{i:02d}" for i in range(1, 21)]

assert len(basket_items) == 20
assert all(len(x) == len(set(x)) for x in basket_items)
assert all(set(x).issubset(ITEMS) for x in basket_items)

X = pd.DataFrame(
    False, index=order_ids, columns=ITEMS, dtype=bool
)
for order_id, items in zip(order_ids, basket_items):
    X.loc[order_id, items] = True

assert X.shape == (20, 5)
assert X.index.is_unique
assert X.sum(axis=0).to_dict() == {
    "B": 10, "M": 10, "C": 9, "I": 9, "S": 4
}
assert int(X.to_numpy().sum()) == 42

print("One-hot basket matrix:")
print(X.astype(int))
print("Số giỏ có item:")
print(X.sum(axis=0))
~~~

### 16.1. Nếu raw order có hai dòng cùng SKU

Trong pipeline thực, cần `drop_duplicates(["order_id","item_group"])` **sau khi đã xác nhận các dòng hợp lệ**, không xóa những khoản tiền/chi tiết đơn gốc. Tạo bảng presence riêng phục vụ association; giữ bảng số lượng/giá riêng nếu cần nghiên cứu giá trị giỏ.

Nếu một đơn có dòng sản phẩm **trả lại**, việc giữ/loại item phải theo **quy tắc trạng thái chốt sẵn**, ví dụ `net_completed_items` tại snapshot. Không tự xóa một item sau khi thấy lift không phù hợp kỳ vọng.

## 17. Python: tính support, confidence và lift trực tiếp

Từ `X`:

~~~python
def count_baskets(items):
    """Số đơn chứa TẤT CẢ item; set rỗng = toàn bộ N."""
    cols = list(items)
    if not cols:
        return len(X)
    return int(X.loc[:, cols].all(axis=1).sum())

def support(items):
    return count_baskets(items) / len(X)

def rule_metrics(antecedent, consequent):
    lhs = frozenset(antecedent)
    rhs = frozenset(consequent)
    if not lhs or not rhs or (lhs & rhs):
        raise ValueError("Hai vế phải khác rỗng và không giao nhau.")

    n_lhs = count_baskets(lhs)
    n_rhs = count_baskets(rhs)
    n_joint = count_baskets(lhs | rhs)
    if n_lhs == 0 or n_rhs == 0:
        raise ValueError("Không thể chia cho support bằng 0.")

    s_lhs = n_lhs / len(X)
    s_rhs = n_rhs / len(X)
    s_joint = n_joint / len(X)
    conf = n_joint / n_lhs
    lift = conf / s_rhs
    return {
        "antecedent": ",".join(sorted(lhs)),
        "consequent": ",".join(sorted(rhs)),
        "n_all": len(X),
        "n_lhs": n_lhs,
        "n_rhs": n_rhs,
        "n_joint": n_joint,
        "support": s_joint,
        "confidence": conf,
        "consequent_support": s_rhs,
        "lift": lift,
        "leverage": s_joint - s_lhs * s_rhs,
        "conviction": (
            (1 - s_rhs) / (1 - conf) if conf < 1
            else np.inf
        ),
    }

check_rules = [
    (["B"], ["M"]),
    (["M"], ["B"]),
    (["C"], ["I"]),
    (["I"], ["C"]),
    (["S"], ["M"]),
    (["M"], ["S"]),
    (["B"], ["C"]),
    (["B", "C"], ["I"]),
    (["M", "I"], ["C"]),
]
checked = pd.DataFrame([
    rule_metrics(a, b) for a, b in check_rules
])
print(checked.round(4).to_string(index=False))

r_bm = rule_metrics(["B"], ["M"])
assert r_bm["n_lhs"] == 10
assert r_bm["n_joint"] == 6
assert np.isclose(r_bm["support"], .30)
assert np.isclose(r_bm["confidence"], .60)
assert np.isclose(r_bm["lift"], 1.20)
assert np.isclose(r_bm["leverage"], .05)
assert np.isclose(r_bm["conviction"], 1.25)

r_ci = rule_metrics(["C"], ["I"])
assert (r_ci["n_lhs"], r_ci["n_rhs"],
        r_ci["n_joint"]) == (9, 9, 5)
assert np.isclose(r_ci["lift"], 100/81)

assert np.isclose(rule_metrics(["S"], ["M"])["lift"], 1.)
assert np.isclose(rule_metrics(["B"], ["C"])["lift"], 8/9)
assert np.isclose(rule_metrics(["B", "C"], ["I"])["confidence"], .5)
assert np.isclose(rule_metrics(["M", "I"], ["C"])["confidence"], 2/3)
~~~

### 17.1. Đừng dùng mẫu số tùy ý theo từng luật

`support` luôn chia cho **cùng 20 giỏ của cohort**, không phải giỏ đã có antecedent. `confidence` chia cho số giỏ có **toàn bộ antecedent**. `lift` lại chia confidence cho **support consequent** trên **cùng cohort**.

Nếu lấy support B của toàn thị trường nhưng support M của riêng kênh app, công thức lift sẽ **trộn hai quần thể**, không còn ý nghĩa liên hệ nhất quán.

## 18. Python: sinh tập phổ biến và bốn luật qua bộ lọc

Với năm item, có thể liệt kê toàn bộ `2^5-1=31` tập không rỗng để học công thức. **Đây là phép liệt kê đầy đủ**, chưa phải triển khai Apriori tối ưu có cắt tỉa trên không gian lớn. Nó cho **cùng kết quả** frequent itemsets với Apriori ở ngưỡng đã chốt.

~~~python
MIN_SUPPORT = .20
MIN_CONFIDENCE = .50
MIN_LIFT = 1.05

frequent_sets = []
for size in range(1, len(ITEMS) + 1):
    for item_tuple in combinations(ITEMS, size):
        n = count_baskets(item_tuple)
        s = n / len(X)
        if s >= MIN_SUPPORT:
            frequent_sets.append({
                "items": frozenset(item_tuple),
                "n": n,
                "support": s,
            })

freq_table = pd.DataFrame([
    {
        "items": ",".join(sorted(r["items"])),
        "size": len(r["items"]),
        "n": r["n"],
        "support": r["support"],
    } for r in frequent_sets
])
assert len(frequent_sets) == 10  # 5 singleton + 5 pairs.
assert sorted(freq_table.loc[
    freq_table["size"].eq(2), "items"
].tolist()) == ["B,C", "B,I", "B,M", "C,I", "C,M"]
assert not freq_table["size"].ge(3).any()

rule_rows = []
for itemset_row in frequent_sets:
    union = itemset_row["items"]
    if len(union) < 2:
        continue
    for a_size in range(1, len(union)):
        for a_tuple in combinations(sorted(union), a_size):
            lhs = frozenset(a_tuple)
            rhs = union - lhs
            if len(rhs) != 1:    # Chỉ xét vế phải một item.
                continue
            score = rule_metrics(lhs, rhs)
            if (
                score["support"] >= MIN_SUPPORT
                and score["confidence"] >= MIN_CONFIDENCE
                and score["lift"] > MIN_LIFT
            ):
                rule_rows.append(score)

shortlist = pd.DataFrame(rule_rows).sort_values(
    ["lift", "support"],
    ascending=[False, False]
).reset_index(drop=True)

actual = set(zip(
    shortlist["antecedent"],
    shortlist["consequent"]
))
assert actual == {
    ("B", "M"), ("M", "B"), ("C", "I"), ("I", "C")
}
assert len(shortlist) == 4
print("Frequent itemsets:")
print(freq_table.sort_values(
    ["size", "support"], ascending=[True, False]
).to_string(index=False))
print("Bốn luật vượt bộ lọc:")
print(shortlist[[
    "antecedent", "consequent",
    "n_lhs", "n_joint", "support",
    "confidence", "lift"
]].round(4).to_string(index=False))
~~~

### 18.1. Khi có hàng ngàn SKU

Liệt kê mọi tập là bất khả thi vì số tập tăng theo `2^p` với `p` loại item. Có thể dùng **Apriori** để cắt tỉa dựa trên support, hoặc **FP-Growth** để khai thác tập phổ biến hiệu quả hơn trong nhiều trường hợp. Tuy nhiên:

- Số luật sinh ra vẫn có thể rất lớn.
- Item quá chi tiết (SKU riêng, phiên bản gói) làm dữ liệu thưa.
- Ngưỡng `min_support` cần chọn theo **cỡ mẫu và quy mô vận hành**, không chỉ default của thư viện.
- Cần đặt giới hạn **độ dài itemset**, quyền quan sát, taxonomy và mục tiêu đề xuất.

### 18.2. Minh họa thư viện Python (tùy chọn)

Khi môi trường đã cài `mlxtend` phù hợp phiên bản, có thể dùng `apriori`. Đoạn dưới là **thay thế** cho phép liệt kê năm item, không cần dùng để hiểu bài:

~~~python
# Tùy chọn: chỉ chạy nếu đã cài mlxtend tương thích.
# from mlxtend.frequent_patterns import apriori
# frequent = apriori(
#     X.astype(bool),
#     min_support=.20,
#     use_colnames=True,
# )
# print(frequent)
#
# Tên tham số của association_rules có thể đổi theo
# phiên bản mlxtend; xem tài liệu phiên bản đang dùng
# trước khi đưa vào pipeline. Luôn kiểm tra lại counts.
~~~

Không sử dụng output thư viện như “hộp đen”: với bộ 20 giỏ, hãy đối soát B,M là `6/20`, C,I `5/20` và tính confidence/lift bằng tay để phát hiện lọc sai.

## 19. Base R: tính luật từ đúng 20 giỏ

Đoạn **base R tự chứa** tái tạo giỏ, định nghĩa support bằng điều kiện “chứa tất cả item”, rồi tính confidence và lift với cùng mẫu số.

~~~r
baskets <- list(
  c("B","M","C"),        # T01
  c("B","M"),            # T02
  c("B","M","I"),        # T03
  c("B","M","C","I"),    # T04
  c("B","M","S"),        # T05
  c("B","M"),            # T06
  c("B","C"),            # T07
  c("B","C","I"),        # T08
  c("B","I"),            # T09
  c("B"),                # T10
  c("M","C"),            # T11
  c("M","C","I"),        # T12
  c("M","S"),            # T13
  c("M"),                # T14
  c("C","I"),            # T15
  c("C","I"),            # T16
  c("C"),                # T17
  c("I"),                # T18
  c("I","S"),            # T19
  c("S")                 # T20
)
names(baskets) <- sprintf("T%02d", seq_along(baskets))
stopifnot(length(baskets) == 20L)

count_baskets <- function(items) {
  sum(vapply(
    baskets,
    function(b) all(items %in% b),
    logical(1)
  ))
}
support <- function(items) count_baskets(items)/length(baskets)

rule_metrics <- function(lhs, rhs) {
  stopifnot(
    length(lhs) >= 1,
    length(rhs) >= 1,
    length(intersect(lhs, rhs)) == 0
  )
  n_lhs <- count_baskets(lhs)
  n_rhs <- count_baskets(rhs)
  n_joint <- count_baskets(union(lhs, rhs))
  if (n_lhs == 0 || n_rhs == 0)
    stop("Confidence/lift khong xac dinh voi mau so 0.")
  conf <- n_joint/n_lhs
  sup_rhs <- n_rhs/length(baskets)
  data.frame(
    lhs = paste(lhs, collapse = ","),
    rhs = paste(rhs, collapse = ","),
    n_lhs = n_lhs,
    n_rhs = n_rhs,
    n_joint = n_joint,
    support = n_joint/length(baskets),
    confidence = conf,
    lift = conf/sup_rhs
  )
}

single_counts <- sapply(
  c("B","M","C","I","S"), count_baskets
)
stopifnot(
  identical(unname(as.integer(single_counts)),
            c(10L, 10L, 9L, 9L, 4L)),
  count_baskets(c("B", "M")) == 6,
  count_baskets(c("C", "I")) == 5,
  count_baskets(c("M", "S")) == 2
)

bm <- rule_metrics("B", "M")
ci <- rule_metrics("C", "I")
sm <- rule_metrics("S", "M")
stopifnot(
  isTRUE(all.equal(bm$support, 0.30)),
  isTRUE(all.equal(bm$confidence, 0.60)),
  isTRUE(all.equal(bm$lift, 1.20)),
  isTRUE(all.equal(ci$confidence, 5/9)),
  isTRUE(all.equal(ci$lift, 100/81)),
  isTRUE(all.equal(sm$lift, 1.0))
)
print(rbind(bm, ci, sm))
~~~

### 19.1. Base R: liệt kê các cặp và lọc luật

Để hiểu nguyên lý, với 5 item chỉ cần dùng `combn`. Nếu có nhiều item và nhiều giao dịch, nên cân nhắc thư viện chuyên biệt và giới hạn tập frequent itemsets.

~~~r
items <- c("B","M","C","I","S")
pair_matrix <- combn(items, 2)
all_directional_rules <- do.call(
  rbind, lapply(seq_len(ncol(pair_matrix)), function(j) {
    a <- pair_matrix[1,j]
    b <- pair_matrix[2,j]
    rbind(rule_metrics(a, b), rule_metrics(b, a))
  })
)

selected <- subset(
  all_directional_rules,
  support >= 0.20 & confidence >= 0.50 & lift > 1.05
)
stopifnot(nrow(selected) == 4L)
print(selected[order(-selected$lift), ])
~~~

**Lưu ý:** đoạn R ở đây chỉ sinh **luật một-item→một-item**; nó chưa sinh `\{B,C\}\to I`. Nếu cần luật đa-item, phải sinh frequent itemsets rộng hơn và chia tập thành hai phần không giao nhau giống logic Python.

## 20. SQL: neo mẫu số đơn hàng, không neo vào item đã mua

Giả định schema **để học SQL**:

- `orders(order_id, completed_at, status, allowed_for_analysis)`: một dòng/đơn, cohort lấy từ đơn **completed** trong tháng.
- `order_lines(order_id, line_id, item_group, line_status)`: nhiều dòng/đơn, đã gắn nhóm B/M/C/I/S. Dòng `line_status='net_valid'` mới được tính vào basket.

Ví dụ PostgreSQL đếm **N, B, M, B∩M, C, I, C∩I, S, M∩S**, giữ đúng một dòng/đơn:

~~~sql
WITH eligible_orders AS (
  SELECT o.order_id
  FROM orders AS o
  WHERE o.status = 'completed'
    AND o.allowed_for_analysis = TRUE
    AND o.completed_at >= TIMESTAMPTZ '2026-11-01 00:00+00'
    AND o.completed_at <  TIMESTAMPTZ '2026-12-01 00:00+00'
),
item_presence AS (
  SELECT DISTINCT
    l.order_id,
    l.item_group
  FROM order_lines AS l
  JOIN eligible_orders AS o
    ON o.order_id = l.order_id
  WHERE l.line_status = 'net_valid'
    AND l.item_group IN ('B', 'M', 'C', 'I', 'S')
),
one_row_per_order AS (
  SELECT
    o.order_id,
    COALESCE(BOOL_OR(p.item_group = 'B'), FALSE) AS has_b,
    COALESCE(BOOL_OR(p.item_group = 'M'), FALSE) AS has_m,
    COALESCE(BOOL_OR(p.item_group = 'C'), FALSE) AS has_c,
    COALESCE(BOOL_OR(p.item_group = 'I'), FALSE) AS has_i,
    COALESCE(BOOL_OR(p.item_group = 'S'), FALSE) AS has_s
  FROM eligible_orders AS o
  LEFT JOIN item_presence AS p
    ON p.order_id = o.order_id
  GROUP BY o.order_id
),
counts AS (
  SELECT
    COUNT(*)::numeric AS n,
    COUNT(*) FILTER (WHERE has_b)::numeric AS n_b,
    COUNT(*) FILTER (WHERE has_m)::numeric AS n_m,
    COUNT(*) FILTER (WHERE has_c)::numeric AS n_c,
    COUNT(*) FILTER (WHERE has_i)::numeric AS n_i,
    COUNT(*) FILTER (WHERE has_s)::numeric AS n_s,
    COUNT(*) FILTER (
      WHERE has_b AND has_m
    )::numeric AS n_bm,
    COUNT(*) FILTER (
      WHERE has_c AND has_i
    )::numeric AS n_ci,
    COUNT(*) FILTER (
      WHERE has_m AND has_s
    )::numeric AS n_ms
  FROM one_row_per_order
)
SELECT
  n, n_b, n_m, n_c, n_i, n_s, n_bm, n_ci, n_ms,
  n_bm / NULLIF(n, 0) AS support_bm,
  n_bm / NULLIF(n_b, 0) AS confidence_b_to_m,
  (n_bm / NULLIF(n_b, 0))
    / NULLIF(n_m / NULLIF(n, 0), 0) AS lift_b_to_m,
  n_ci / NULLIF(n, 0) AS support_ci,
  n_ci / NULLIF(n_c, 0) AS confidence_c_to_i,
  (n_ci / NULLIF(n_c, 0))
    / NULLIF(n_i / NULLIF(n, 0), 0) AS lift_c_to_i
FROM counts;
~~~

### 20.1. Các điều kiện SQL không tự chứng minh

1. `orders` phải thật sự có **một bản ghi hợp lệ mỗi `order_id`**; nếu dùng event status changes, phải chốt trạng thái cuối theo `data_as_of`.
2. Những dòng dịch vụ **hủy hoặc hoàn** được xử lý theo chính sách đã thống nhất.
3. `line_id` và `item_group` phải chuẩn, không đếm các biến thể SKU trùng thành nhiều nhóm một cách vô ý.
4. `BOOL_OR` chỉ phát hiện item có mặt; `COUNT(DISTINCT)` trong `item_presence` tránh retry/duplicate dòng item.
5. **Giỏ không có item hợp lệ** vẫn ở mẫu số trong query trên nếu order còn completed. Trong **bộ 20 giỏ học tập**, không có giỏ như thế. Trên dữ liệu thật, phải **chốt rõ có loại giỏ rỗng hay không** và không đổi tiêu chí giữa các phép tính.
6. Đơn từ nhiều kênh/vùng/loại khách hàng có thể có **item universe khác**, tạo liên hệ giả do điều kiện có cơ hội mua khác nhau.
7. Data quality và quyền xử lý **không được quyết định bằng việc câu lệnh có chạy được hay không**.

### 20.2. Không dùng INNER JOIN để làm mất mẫu số lặng lẽ

Nếu bắt đầu từ `order_lines` và đếm `COUNT(DISTINCT order_id)`, đơn completed mà **không có dòng item hợp lệ** sẽ biến mất. Khi mục tiêu là **mọi đơn completed**, mẫu số phải neo từ `eligible_orders` và LEFT JOIN item presence.

Nếu business chọn “đơn completed có ít nhất một nhóm dịch vụ thuộc taxonomy”, đó là một **cohort khác hợp lệ**, nhưng phải định nghĩa và lưu thành một chỉ số khác, không lặng lẽ so hai loại cohort.

## 21. Đọc score đúng: hỗ trợ quy mô nhưng không đo độ chắc chắn

**Support, confidence và lift là các thống kê mẫu mô tả, không tự có khoảng tin cậy.** Trong N=20, việc thêm một giỏ B,M vào kỳ tiếp theo sẽ làm:

- Cỡ mẫu tăng từ `20` lên `21`.
- Số giỏ B tăng từ `10` lên `11`.
- Số giỏ M tăng từ `10` lên `11`.
- Số giỏ B,M tăng từ `6` lên `7`.

Các tỷ lệ mới:

\[
\operatorname{support}(B,M)=7/21\approx33{,}33\%,
\]
\[
\operatorname{confidence}(B\to M)=7/11\approx63{,}64\%,
\]
\[
\operatorname{lift}(B\to M)
=\frac{7/21}{(11/21)(11/21)}
=\frac{147}{121}
\approx1{,}215.
\]

**Ví dụ bổ sung giả định một giỏ mới**, chỉ để minh họa **độ nhạy khi mẫu nhỏ**; nó **không cập nhật bảng chính 20 giỏ** ở các mục trước. Một vài đơn có thể làm thay đổi thứ hạng luật hoặc việc vượt ngưỡng.

### 21.1. Confidence có thể có khoảng bất định

Với B→M, quan sát `6` thành công trong `10` giỏ B. Nếu giả định các giỏ B là những quan sát nhị phân **độc lập và đại diện cho một cơ chế lấy mẫu phù hợp**, có thể dùng **Wilson interval** cho tỷ lệ `P(M\mid B)`:

\[
\widehat p=\frac{x}{n},\quad
\mathrm{Wilson}_{95\%}=
\frac{\widehat p+z^2/(2n)\ \pm\
z\sqrt{\widehat p(1-\widehat p)/n+z^2/(4n^2)}}
{1+z^2/n},\quad z=1{,}96.
\]

Với `n=10`, `x=6`, khoảng 95% **xấp xỉ [31,3%; 83,2%]**. Khoảng rộng nhắc rằng 60% không phải “chân lý chính xác của thị trường”. Đó là khoảng cho **tỷ lệ có M trong giỏ B** dưới các giả định, **không** là khoảng tin cậy cho tác động của recommendation.

### 21.2. Khi một khách tạo nhiều đơn

Nếu một khách tạo nhiều giỏ, các giỏ có thể **không độc lập**. Wilson tính trên từng giỏ có thể đánh giá thiếu độ bất định. Khi cần suy luận rộng hơn, cân nhắc **bootstrap theo khách hàng** (resample clusters of orders), mô hình/hệ sai số cluster phù hợp và phân biệt estimand **mỗi đơn** với **mỗi khách**.

### 21.3. Support threshold không thay thế statistical validation

`min_support=20\%` là một **bộ lọc quy mô**, không phải kiểm định ý nghĩa. Một luật có support 20%, confidence 60% và lift>1 vẫn có thể do ngẫu nhiên, thiên lệch cohort hoặc quét nhiều luật. Nếu cần kiểm định mối liên hệ, có thể xây bảng **2×2**, dùng **Fisher exact** cho số đếm nhỏ hoặc cách kiểm định phù hợp, và xử lý **multiple testing** khi có nhiều candidate.

**Không** chọn luật theo p-value sau khi đã nhìn hàng nghìn tổ hợp mà không có kế hoạch kiểm soát false discoveries hoặc tập validation độc lập.

## 22. Trộn kênh/nhóm người mua có thể tạo lift giả

Association của toàn cohort có thể chỉ phản ánh **thành phần traffic**. Xét một **ví dụ độc lập 200 đơn**, có hai kênh A và B, mỗi kênh 100 đơn:

| Nhóm độc lập | N | Giỏ có X | Giỏ có Y | Giỏ có cả X,Y | Confidence X→Y | Lift X→Y |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| **Kênh A** | 100 | 80 | 80 | 64 | 64/80=80% | **1,00** |
| **Kênh B** | 100 | 20 | 20 | 4 | 4/20=20% | **1,00** |
| **Gộp** | **200** | **100** | **100** | **68** | **68/100=68%** | **1,36** |

Trong từng kênh:

\[
P(X,Y\mid A)=0{,}64=0{,}8\times0{,}8,
\]
\[
P(X,Y\mid B)=0{,}04=0{,}2\times0{,}2.
\]

Nghĩa là trong **cả hai kênh**, lift bằng **1**. Nhưng khi gộp:

\[
P(X,Y)=68/200=0{,}34,\quad
P(X)=P(Y)=0{,}5,
\]
\[
\operatorname{lift}_{\mathrm{gộp}}
=0{,}34/(0{,}5\times0{,}5)
=\boxed{1{,}36}.
\]

Một liên hệ dương **xuất hiện sau khi gộp**, dù không có phần dư so với mức nền trong từng kênh. Đây là ví dụ về **nhiễu bởi hỗn hợp quần thể**, có quan hệ với hiện tượng Simpson trong diễn giải số liệu tổng hợp. **Không** cộng 200 đơn này với 20 đơn chính.

### 22.1. Phải phân tầng những chiều nào?

Những chiều phù hợp tùy sản phẩm và quyền dữ liệu:

- **Kênh**: website, app, quầy bán, nguồn chiến dịch.
- **Vai trò/loại nhu cầu**: đang chuyển nhà, đang hoàn thiện nhà mới, lưu kho.
- **Thời gian**: tháng, mùa chuyển chỗ ở, sự kiện khuyến mại.
- **Vùng cung ứng**: các dịch vụ có sẵn ở từng vùng, mức giá/gói khác nhau.
- **Loại đơn**: đơn mới, đơn bổ sung, đơn có ưu đãi hay không.

Phân tầng quá nhỏ lại khiến count giảm và lift dao động mạnh. Hãy **chọn chiều phân tích có lý do**, ghi quy mô mỗi nhóm và kiểm tra cả tổng lẫn nhóm, không chọn phân khúc sau khi thấy luật thuận mắt.

### 22.2. Chiều phân tầng không tự chứng minh nguyên nhân

Nếu lift giảm về gần 1 sau khi chia kênh, đó là dấu hiệu **kênh giải thích một phần liên hệ tổng** trong mẫu. Không tự khẳng định kênh **gây** mua cùng; có thể còn các yếu tố chung khác, như nhu cầu chuyển nhà hoặc nguồn cung dịch vụ.

## 23. Theo thời gian: luật tháng này có còn dùng được tháng sau?

Association rules dễ bị ảnh hưởng bởi:

- Mùa vụ chuyển nhà, kỳ thanh toán và thay đổi nhu cầu.
- Chương trình gói/giảm giá làm các item được chọn đồng thời.
- Thay đổi danh mục, taxonomy SKU hoặc mặc định giỏ.
- Dịch vụ hết hàng/chưa phủ địa lý.
- Phí vận chuyển hoặc điều kiện hoàn tiền.
- Thay đổi chất lượng tracking, trạng thái completed/refunded.

Một luật được tìm trên tháng 11 cần được **xác minh trên một kỳ thời gian khác**, không chỉ đo lại trên chính mẫu dùng chọn luật. Quy trình thực dụng:

1. Chốt cohort **train/discovery** ở các tháng trước.
2. Chốt định nghĩa item và luật **trước khi mở validation**.
3. Trên tập **validation theo thời gian**, tính lại `n(X)`, `n(Y)`, `n(X,Y)`, confidence và lift.
4. Kiểm tra sự khác biệt support/coverage/supply. Nếu Y hiếm hơn vì hết hàng, confidence giảm chưa chắc do hành vi đổi.
5. Kiểm tra consistency theo kênh và khách hàng lặp lại.
6. Chỉ đưa vào thí nghiệm hoặc triển khai giới hạn khi luật còn **mức độ vững tương ứng với chi phí quyết định**.

### 23.1. Không dùng validation để tiếp tục chọn vô hạn

Nếu thử hàng chục ngưỡng, luật và subgroup trên validation rồi chỉ giữ luật tốt nhất, tập validation đã trở thành **discovery mới**. Muốn đánh giá thực sự ngoài mẫu, cần **một tập holdout sau cùng** hoặc kế hoạch nested validation/lặp theo thời gian, có công bố phạm vi lựa chọn.

## 24. Khi số luật quá nhiều: hỗ trợ chuyên môn và kiểm soát false discoveries

Với `p` loại sản phẩm, số tập item khác rỗng là `2^p-1`; số luật có hai vế không rỗng, không giao nhau tăng rất nhanh theo `p`. Vì vậy ngay cả dữ liệu hoàn toàn ngẫu nhiên cũng có thể chứa **một số luật có lift rất cao** nếu tìm đủ nhiều kết hợp.

Các biện pháp:

| Biện pháp | Mục đích |
| --- | --- |
| **Ngưỡng support/count trước** | Tránh dựa trên 1–2 giao dịch |
| **Giới hạn độ dài itemset** | Không sinh luật quá đặc thù không sử dụng được |
| **Item taxonomy** | Gộp SKU trùng nghĩa; không tách chỉ vì mã |
| **Loại luật hiển nhiên** | Bỏ những điều do cấu hình bundle hoặc nghĩa vụ kỹ thuật |
| **Minimum lift delta** | Lọc liên hệ rất sát 1 nhưng dễ dao động |
| **Validation theo thời gian/kênh** | Chống overfit một ảnh chụp dữ liệu |
| **Kiểm định/CI khi cần** | Đánh giá tính bất định dưới giả định lấy mẫu |
| **Multiple testing control** | Kiểm soát false discovery nếu có nhiều phép kiểm định |
| **Review chuyên môn** | Kiểm tra cơ hội, chi phí, tình huống sản phẩm |

### 24.1. Các ngưỡng không phải định luật

`support≥20\%` trong bộ N=20 đồng nghĩa ít nhất 4 đơn, **không đủ cho một chính sách mua quảng cáo có chi phí lớn**. Trong 1 triệu đơn, support 0,2% đã là 2.000 giỏ, có thể đủ quy mô để nghiên cứu. Cần điều chỉnh threshold theo:

- **Số giỏ tuyệt đối**.
- **Bề rộng sản phẩm** và độ hiếm tự nhiên.
- **Chi phí/rủi ro** của hành động.
- **Khả năng phát triển một thử nghiệm** có đủ power.
- **Vấn đề quyền riêng tư và nhóm quá nhỏ**.

Đừng đặt support quá cao đến mức chỉ giữ sản phẩm phổ biến; cũng đừng đặt quá thấp khiến quét vô số luật ngẫu nhiên.

## 25. So luật bằng giá trị thương mại thay vì chỉ lift

Giả sử hai luật có:

| Luật giả định | Support | Lift | Vấn đề cần kiểm tra |
| --- | ---: | ---: | --- |
| X→Y | 30% | 1,20 | Dễ tiếp cận nhiều giỏ nhưng có thể là mức nền cao |
| U→V | 1% | 2,50 | Ít giỏ, rủi ro doanh số không đủ trả chi phí |

Không thể kết luận U→V đáng đầu tư hơn chỉ vì 2,50 > 1,20. Một đánh giá sản phẩm cần thêm:

\[
\text{Lợi nhuận tăng thêm kỳ vọng}
=
\text{Số cơ hội được gợi ý}
\times
\text{Uplift chuyển đổi do gợi ý}
\times
\text{Biên lợi nhuận trên đơn hợp lệ}
-\text{Chi phí tăng thêm}.
\]

Trong công thức, **uplift do gợi ý chưa biết** từ lift; nó phải được đo qua thí nghiệm/đánh giá nhân quả. Nếu không có estimate uplift phù hợp, chỉ nên trình bày **kịch bản giả định** và độ nhạy theo các giá trị uplift, không gọi đó là lợi nhuận dự báo đã xác nhận.

### 25.1. Khi luật gợi ý đúng item đã có trong giỏ

Nếu khách **đã có M**, việc gợi ý M thêm lần nữa có thể vô ích hoặc gây khó chịu. Hệ thống recommendation cần xét **giỏ tại thời điểm ra quyết định**:

- Item Y chưa có hay đã có?
- Y có thể mua thêm hợp lệ hay chỉ tối đa một lần?
- Y có sẵn theo vùng và thời gian người dùng cần không?
- Y có được phép hiện như một lời gợi ý, hay có ràng buộc hợp đồng/chính sách?
- Có giới hạn tần suất giới thiệu, khả năng ẩn và opt-out không?

**Association table là đầu vào nghiên cứu**, không phải một danh sách quy tắc kích hoạt trong sản phẩm đã được phê duyệt.

## 26. Thiết kế A/B để biết gợi ý có thực sự tạo giá trị

Một giả thuyết có thể kiểm chứng:

> “Khi người dùng có B trong giỏ, chưa có M, thuộc phạm vi M có thể cung cấp và đủ điều kiện nhận gợi ý, hiển thị lời gợi ý chuyển nhà đúng ngữ cảnh sẽ làm tăng **biên lợi nhuận hợp lệ trên mỗi giỏ đủ điều kiện** mà không làm tăng hủy đơn hoặc khiếu nại.”

### 26.1. Sơ đồ thiết kế

~~~mermaid
flowchart TD
    A["Giỏ đang được xây: có B, chưa có M"] --> B["Kiểm tra eligibility trước assignment"]
    B --> C["Ngẫu nhiên A/B theo user hoặc cluster hợp lý"]
    C --> D["Control: không hiển thị gợi ý mới"]
    C --> E["Treatment: hiển thị gợi ý M"]
    D --> F["Đo outcome tại cửa sổ đã chốt"]
    E --> F
    F --> G["So incremental margin, valid orders, guardrails"]
~~~

### 26.2. Điểm cần chốt trước

- **Unit ngẫu nhiên hóa:** nếu một khách có nhiều giỏ và bị ảnh hưởng xuyên giỏ, randomize theo **user** để giảm spillover; dùng sai số phù hợp cluster.
- **Eligibility:** xác định **trước khi thấy treatment**, ví dụ có B, chưa có M, M còn cung cấp, hợp lệ cho gợi ý.
- **Primary ITT:** mọi đơn/khách được gán theo tiêu chí, **kể cả không click gợi ý**; không chỉ đo người mở widget.
- **Primary outcome:** có thể là **incremental gross margin/eligible user**, có trừ chi phí ưu đãi hoặc vận hành theo contract kinh doanh.
- **Secondary:** tỷ lệ thêm M, hoàn tất đơn, doanh thu ròng, chất lượng dịch vụ.
- **Guardrails:** hủy/hoàn, spam, khiếu nại, trải nghiệm, thời gian checkout, opt-out và fairness.
- **Power/MDE:** cỡ mẫu theo outcome và đơn vị randomize, không lấy số N=20 làm đủ cho A/B.
- **Data quality:** kiểm tra assignment ratio, event exposure, outcome server, độ trễ và nhiều phép thử.

### 26.3. Không biến co-purchase thành can thiệp chắc có lợi

Trong 20 đơn lịch sử, **B→M lift 1,2** chỉ nói về **mối liên hệ các dịch vụ có mặt trong cùng đơn hoàn tất**. A/B mới ước lượng **tác động của việc hiển thị gợi ý** cho nhóm có cơ hội mà chưa có M. Hai đại lượng có **mẫu số khác nhau** và không thể thay thế.

## 27. Quyền riêng tư và công bằng trong phân tích giỏ

- Chỉ thu và xử lý `order_id`, danh mục item, trạng thái đơn và các trường thật sự cần thiết theo quyền/consent/chính sách áp dụng.
- Nếu mục tiêu chỉ là luật **tổng hợp**, hạn chế dùng thông tin nhận dạng khách hàng; chỉ dùng `customer_id` khi cần **đơn vị khách hàng hoặc bootstrap theo khách** và có căn cứ xử lý hợp lệ.
- Không kết hợp dữ liệu đơn hàng với dữ liệu nhạy cảm hoặc lịch sử ngoài mục đích đã cho phép để suy định thuộc tính cá nhân.
- Kiểm soát công bố **nhóm giỏ rất hiếm**, đặc biệt nếu giỏ chứa một dịch vụ đặc thù dễ nhận diện cá nhân.
- Không dùng các luật như công cụ phân biệt đối xử trong khả năng tiếp cận nhà ở/dịch vụ, hay để suy danh tính/khả năng chi trả từ nhóm sản phẩm.
- Kiểm tra gợi ý không gây **ép mua, che giá, tính sẵn có giả** hoặc làm nhóm người dùng khác nhau chịu chất lượng phục vụ bất hợp lý.
- Giữ **audit trail**: logic lọc giỏ, taxonomy sản phẩm, khoảng thời gian, bản snapshot, phiên bản luật và người chịu trách nhiệm đánh giá.

Một luật có thể **đúng toán học nhưng không phù hợp để cá nhân hóa** nếu nguồn dữ liệu hoặc hành động dự kiến không đáp ứng yêu cầu quyền riêng tư và chính sách.

## 28. Dashboard giúp đọc support, confidence, lift cùng nhau

Một dashboard đơn giản gồm:

| Vùng | Hiển thị | Giá trị sử dụng |
| --- | --- | --- |
| **Cohort** | N đơn, kỳ, loại đơn, snapshot, kênh | Mẫu số nào đang được phân tích? |
| **Top items** | B 10/20, M 10/20, C/I 9/20, S 4/20 | Base rate nào chi phối confidence? |
| **Co-purchase table** | B,M = 6; C,I = 5; M,S = 2 | Số đồng hiện diện thật |
| **Rule table** | LHS, RHS, n_lhs, n_joint, support, confidence, lift | Xem cả ba tiêu chí và kích thước mẫu |
| **Quality/validation** | Dedupe, missingness, kỳ xác minh, CI nếu cần | Độ vững và giới hạn |
| **Decision notes** | Có cơ hội gợi ý? còn hàng? thử nghiệm? | Tránh biến luật thành quyết định tự động |

### 28.1. Mẫu thông điệp phù hợp

> “Trong **20 đơn hoàn tất giả định**, cặp thùng đồ–chuyển nhà xuất hiện cùng ở **6 đơn (support 30%)**. Trong **10 đơn có thùng đồ**, **6 đơn cũng có chuyển nhà (confidence 60%)**. Mức phổ biến chuyển nhà trên mọi đơn là **50%**, nên **lift 1,20**. Đây là dấu hiệu đồng mua trong một mẫu rất nhỏ, không chứng minh gợi ý dịch vụ sẽ làm tăng mua thêm. Đề xuất xác minh trên dữ liệu nhiều kỳ, kiểm tra kênh và thử nghiệm có đối chứng nếu phù hợp.”

### 28.2. Trực quan hóa: tránh so ba metric trên cùng một trục

Support và confidence là tỷ lệ `[0,1]`; lift là tỷ số có thể lớn hơn 1 nhiều lần. Không xếp ba đường trên cùng trục 0–100% rồi gọi lift “120% conversion”. Ưu tiên **bảng kèm số đếm**, hoặc nhiều biểu đồ 2D riêng với trục/tên đơn vị rõ.

## 29. Các lỗi thường gặp

| Lỗi | Vì sao gây sai | Cách sửa |
| --- | --- | --- |
| Dùng `COUNT(*)` trên dòng sản phẩm làm N | Mỗi giỏ có nhiều dòng | Neo N ở **đơn đủ điều kiện duy nhất** |
| Một SKU xuất hiện 3 lần được tính ba giỏ | Nhầm quantity với presence | One-hot item theo `order_id` |
| `support(B→M)=6/10` | Nhầm mẫu số của support | `support=6/20=30%` |
| `confidence(B→M)=6/20` | Nhầm mẫu số của confidence | `confidence=6/10=60%` |
| Confidence 60% được gọi là uplift 60% | Đó là tỷ lệ điều kiện, không causal effect | So base rate, lift và thử nghiệm |
| Lift 1,2 = tăng 20 điểm phần trăm | Nhầm tỷ số tương đối với điểm % | 60%/50%=1,2; chênh **10 điểm % mô tả** |
| `confidence(X→Y)=confidence(Y→X)` | Mẫu số antecedent có thể khác | Tính từng hướng |
| `lift(X→Y)` khác `lift(Y→X)` với cùng cohort | Công thức lift đối xứng | Đối soát cùng N, cùng support |
| Có nhiều item, vẫn chia cho n của một item | Sai antecedent | `n(X)` là số giỏ có **tất cả item trong X** |
| Chọn luật có confidence cao nhất | Consequent phổ biến làm confidence cao sẵn | Kiểm tra `support(Y)` và lift |
| Chọn luật có lift=200 từ 2 giỏ | Mẫu ít, điểm số cực đoan | Minimum counts, CI, validation |
| Dùng lift để suy trình tự “mua sau” | Same-basket không có time ordering | Sequence/event-time analysis riêng |
| Tự gợi ý Y dù giỏ đã có Y | Không có cơ hội cross-sell hợp lệ | Eligibility theo giỏ tại thời điểm gợi ý |
| Lọc chỉ giỏ có X rồi tính `support(Y)` mới | Trộn mẫu số, lift trở nên vô nghĩa | Tính mọi support trên cùng cohort |
| JOIN chỉ đơn có dòng item rồi gọi “mọi đơn completed” | Đơn rỗng biến mất | Neo từ eligible orders, chốt chính sách giỏ rỗng |
| Trộn các đơn hủy/hoàn không thống nhất | Cohort và item presence không rõ | Chính sách trạng thái theo snapshot |
| Gộp kênh rồi kết luận liên hệ ở từng kênh | Mix có thể tạo lift giả | Phân tầng, kiểm tra seasonality |
| Chọn 200 luật tốt nhất và không giữ holdout | Selection/multiple testing | Tập validation độc lập, quản lý false discovery |
| Dùng luật B→M trên completed orders để đo tác động gợi ý | Co-purchase khác causal incremental effect | Randomized ITT và guardrails |
| Dùng mua kèm để xếp hạng giá trị người dùng | Còn chi phí, chất lượng, thời gian, nhu cầu | Margin, lifetime value và kết quả hợp lệ riêng |
| Đưa cụm giỏ rất hiếm ra dashboard cá nhân hóa | Rủi ro nhận diện và profiling không phù hợp | Aggregate, tối thiểu hóa, kiểm tra quyền dữ liệu |
| Không version taxonomy | Đổi SKU→nhóm làm support nhảy giả | Item dictionary + version + snapshot |

## 30. Bài tập vận dụng

Các bài sử dụng **20 đơn T01–T20** ở mục 4, trừ khi ghi rõ **ví dụ độc lập**. Không cộng các tập dữ liệu độc lập vào mẫu số 20. Hãy tự giải trước khi mở đáp án.

### Bài 1 — Xác định mẫu số

Một đơn có 3 dòng thùng B và 1 dòng M. Nếu `unit=order_id` và dùng one-hot theo nhóm dịch vụ, đơn ấy đóng góp mấy vào `n(B)`, `n(M)` và `n(B,M)`? Mẫu số support của cả bộ là bao nhiêu?

### Bài 2 — Support của item riêng

Từ 20 đơn, tính support của B, C và S. Tại sao tổng các support đơn có thể vượt 100%?

### Bài 3 — Support của luật

Tính support của B→M, C→I và M→S. Support của X→Y có khác Y→X trên cùng cohort không?

### Bài 4 — Confidence có hướng

Tính confidence của S→M và M→S. Vì sao khác nhau dù cùng một cặp giỏ?

### Bài 5 — Lift của B→M

Tính confidence B→M, support M và lift B→M. Chênh tuyệt đối về điểm phần trăm giữa `P(M|B)` và `P(M)` là bao nhiêu? Đó có phải uplift do gợi ý sản phẩm không?

### Bài 6 — Luật không thêm thông tin so với nền

Từ số đếm S=4, M=10, S∩M=2, chứng minh lift S→M=1. Điều này có khẳng định độc lập ngoài mẫu hay không?

### Bài 7 — Lift thấp hơn 1

Tính confidence và lift của B→C từ B=10, C=9, B∩C=4. Có thể gọi B là “nguyên nhân” làm giảm nhu cầu vệ sinh không?

### Bài 8 — Luật C→I

Tính support, confidence và lift của C→I từ C=9, I=9, C∩I=5. So với B→M, luật nào có support cao hơn, luật nào có lift cao hơn?

### Bài 9 — Antecedent đa-item

Từ B∩C=4, B∩C∩I=2 và I=9, tính luật `\{B,C\}\to I`. Vì sao không dùng mẫu số 10 của B cho confidence?

### Bài 10 — Luật antecedent hiếm

M∩I=3, M∩I∩C=2, C=9 trên N=20. Tính confidence và lift của `\{M,I\}\to C`. Vì sao không nên tự ưu tiên nó hơn B→M chỉ nhờ lift cao hơn?

### Bài 11 — Apriori và support threshold

Đặt `min_support=20\%`. Có bao nhiêu **giỏ tối thiểu** phải chứa một itemset để nó đạt ngưỡng? Kể tên tất cả các cặp phổ biến trong 20 đơn. Bộ ba có đạt không?

### Bài 12 — Bộ lọc ba ngưỡng

Với `min_support≥20\%`, `min_confidence≥50\%` và `lift>1,05`, hãy kể tên **bốn luật** một-item→một-item vượt bộ lọc. Tại sao S→M không được giữ?

### Bài 13 — Base rate và confidence cao

Trong **ví dụ độc lập 1.000 đơn** có X=100, Y=900, X∩Y=90, tính support(X,Y), confidence X→Y, support(Y) và lift. Vì sao luật có confidence 90% chưa chắc hữu ích?

### Bài 14 — Lift 200 ở item hiếm

Trong **ví dụ độc lập 1.000 đơn** có X=2, Y=5 và X∩Y=2. Tính ba metric và nêu hai rủi ro khi đưa luật thành chiến dịch.

### Bài 15 — Leverage và odds ratio

Với B/M từ bộ 20 đơn, bảng 2×2 là both=6, B-only=4, M-only=4, neither=6. Tính leverage và odds ratio; giải thích vì sao chúng khác lift.

### Bài 16 — Gộp kênh gây liên hệ giả

Trong **ví dụ độc lập mục 22**, kênh A có N=100, X=80, Y=80, joint=64; kênh B có N=100, X=20, Y=20, joint=4. Tính lift trong từng kênh và lift gộp. Rút ra điều gì về phân tầng?

### Bài 17 — Thêm một giỏ

Nếu thêm **một giỏ B,M** vào 20 đơn chính để tạo tập 21 đơn riêng, tính `n(B)`, `n(M)`, `n(B,M)`, confidence và lift B→M mới. Đây có phải bằng chứng thị trường đã cải thiện không?

### Bài 18 — Lựa chọn đơn vị

Cùng một người tạo ba đơn, trong đó một đơn B,M và hai đơn chỉ B. Với `unit=order_id`, confidence B→M của riêng ba đơn người đó là bao nhiêu? Nếu unit là **customer-month**, kết quả presence “có B, có M” sẽ được đếm thế nào và vì sao không dùng phép chia 1/3?

### Bài 19 — Cơ hội khuyến nghị

Một giỏ đang được xây đã có B và M. Có nên dùng luật B→M để tiếp tục gợi ý thêm M? Nêu ba điều kiện cần trước khi dùng luật cho giỏ đang xây.

### Bài 20 — Thiết kế đo hiệu quả

Nêu treatment, control, đối tượng eligible trước assignment, primary outcome và hai guardrails cho thử nghiệm gợi ý chuyển nhà M khi giỏ có B nhưng chưa có M. Vì sao không chỉ so conversion của người nhấn gợi ý?

### Bài 21 — Quyền riêng tư và độ tin cậy

Một nhóm hiếm chỉ có 2 giỏ mua một dịch vụ đặc thù, lift rất cao. Có thể công bố các ID giỏ hoặc gắn nhãn thuộc tính nhạy cảm cho người mua không? Nêu cách báo an toàn hơn và cách kiểm chứng.

### Bài 22 — Báo cáo quản lý

Viết **5–7 câu** gồm N, B/M counts, support, confidence, lift, base rate, giới hạn đồng mua và một đề xuất kiểm chứng trước khi triển khai gợi ý.

<details>
<summary>Đáp án và hướng tự đối chiếu</summary>

**Bài 1:** Đơn có B và M đóng góp **1 giỏ** vào `n(B)`, **1 giỏ** vào `n(M)`, **1 giỏ** vào `n(B,M)`, dù thùng B có ba dòng hoặc số lượng ba. Support chia cho **N=20 đơn** trong bộ chính, không chia cho tổng số dòng.

**Bài 2:** `support(B)=10/20=50\%`; `support(C)=9/20=45\%`; `support(S)=4/20=20\%`. Tổng support từng item có thể vượt 100% vì **một giỏ chứa nhiều item**; `10+10+9+9+4=42` item-presences trên 20 giỏ.

**Bài 3:** `support(B\to M)=6/20=30\%`; `support(C\to I)=5/20=25\%`; `support(M\to S)=2/20=10\%`. **Không đổi khi đảo chiều**, vì support luật là tỷ lệ giỏ có hợp hai vế.

**Bài 4:** `confidence(S\to M)=2/4=50\%`; `confidence(M\to S)=2/10=20\%`. Confidence chia cho `n(antecedent)`, khác theo hướng.

**Bài 5:** `confidence(B\to M)=6/10=60\%`, `support(M)=10/20=50\%`, `lift=0,60/0,50=1,20`. Chênh **+10 điểm phần trăm** so base rate M. Đây là **liên hệ thống kê trong completed baskets**, không phải incremental lift do gợi ý.

**Bài 6:** `confidence(S\to M)=2/4=0,50`, `support(M)=10/20=0,50`, nên `lift=1`. Trong cohort này không có dư đồng mua so với tích các support, **không chứng minh quan hệ độc lập vĩnh viễn** hay ở mọi quần thể.

**Bài 7:** `confidence(B\to C)=4/10=40\%`; `support(C)=9/20=45\%`; `lift=0,40/0,45=8/9\approx0,889`. Không đủ bằng chứng quan hệ nhân quả; khác biệt có thể do kênh, nhóm nhu cầu hoặc dao động mẫu.

**Bài 8:** `support(C,I)=5/20=25\%`; `confidence(C\to I)=5/9\approx55,56\%`; `lift=(5/9)/(9/20)=100/81\approx1,235`. B→M có **support cao hơn** (30% >25%); C→I có **lift cao hơn** (1,235 >1,20).

**Bài 9:** `support(B,C,I)=2/20=10\%`; `confidence(\{B,C\}\to I)=2/4=50\%`; `lift=(2/4)/(9/20)=10/9\approx1,111`. Vì vế trái là `\{B,C\}`, mẫu số phải là **4 giỏ có cả B và C**, không chỉ 10 giỏ có B.

**Bài 10:** `confidence(\{M,I\}\to C)=2/3\approx66,67\%`; `lift=(2/3)/(9/20)=40/27\approx1,481`; support luật **2/20=10%**. Count joint chỉ **2 giỏ** và antecedent chỉ **3 giỏ**, nên luật rất nhạy khi thêm/bớt đơn, cần validation; không ưu tiên tuyệt đối theo lift.

**Bài 11:** `20\%\times20=4` giỏ tối thiểu. Frequent pairs: **BM=6, BC=4, BI=4, MC=4, CI=5**; các cặp khác dưới ngưỡng. Không có frequent triple vì count tối đa **2**, dưới 4.

**Bài 12:** **B→M**, **M→B**, **C→I**, **I→C**. Luật S→M có support `2/20=10\%<20\%` và lift **1≤1,05**, dù confidence=50%; nên bị loại.

**Bài 13:** Trong ví dụ 1.000 đơn riêng, `support(X,Y)=90/1000=9\%`; `confidence(X\to Y)=90/100=90\%`; `support(Y)=900/1000=90\%`; `lift=0,90/0,90=1`. Confidence cao chỉ phản ánh Y phổ biến; không thêm tín hiệu so base rate.

**Bài 14:** Trong ví dụ 1.000 đơn riêng, `support(X,Y)=2/1000=0,2\%`; `confidence(X\to Y)=2/2=100\%`; `support(Y)=5/1000=0,5\%`; `lift=1/0,005=200`. Rủi ro: **mẫu chỉ 2 giỏ** dẫn tới điểm cực đoan, và quét nhiều luật dễ gây false discoveries; ngoài ra cơ hội/chi phí, quyền riêng tư nhóm hiếm cần kiểm tra.

**Bài 15:** `leverage=6/20-(10/20)(10/20)=0,30-0,25=0,05`, tức **5 điểm phần trăm trên N giỏ** so tích support. `OR=(6\times6)/(4\times4)=36/16=2,25`. Lift **1,20** là tỷ số xác suất điều kiện và base rate; OR là tỷ số **odds** hai hàng 2×2.

**Bài 16:** Kênh A: `lift=(64/100)/((80/100)(80/100))=1`. Kênh B: `lift=(4/100)/((20/100)(20/100))=1`. Gộp: `N=200`, joint `68`, X/Y `100`; `lift=(68/200)/((100/200)(100/200))=1,36`. Liên hệ gộp có thể do **khác thành phần kênh**, cần phân tầng có lý do trước diễn giải/triển khai.

**Bài 17:** Tập **21 đơn** có `n(B)=11`, `n(M)=11`, `n(B,M)=7`. Confidence `7/11\approx63,64\%`; support `7/21\approx33,33\%`; lift `(7/11)/(11/21)=147/121\approx1,215`. Đây là **phép tính thay mẫu minh họa**, không chứng minh thị trường tăng hay một hành động gây ra tăng.

**Bài 18:** Với **ba đơn** của một người: cả ba có B, một có M nên confidence giỏ B→M của **ba đơn riêng** là `1/3\approx33,33\%`. Với **customer-month unit** và chỉ một người/tháng, tập item hợp đơn có B,M; người đó đóng góp **1 đơn vị có cả B,M**, không còn ba lần. Nếu chỉ có một customer-month, confidence là `1/1=100\%` trong mẫu tí hon ấy, **không được so trực tiếp** với tỷ lệ theo giỏ hoặc suy ra toàn thị trường.

**Bài 19:** Không nên gợi ý **M giống hệt** nếu giỏ đã có M và M không thể mua bổ sung hợp lý. Điều kiện ít nhất: **Y chưa có trong giỏ tại thời điểm gợi ý**, **Y sẵn có/phù hợp vùng và nhu cầu**, **quyền/consent và giới hạn tần suất hiển thị phù hợp**. Có thể cần kiểm tra giá, ưu đãi và chất lượng.

**Bài 20:** Eligible: người/giỏ đang xây có **B, chưa có M, M khả dụng, hợp lệ cho gợi ý trước assignment**. Randomize control **không có lời gợi ý mới** và treatment **hiển thị lời gợi ý M**; primary có thể là **lợi nhuận tăng thêm/eligible user hoặc giỏ** với định nghĩa đơn vị rõ; guardrails: **đơn hủy/hoàn**, **khiếu nại** (cũng có thể checkout friction/opt-out). Chỉ người click là **nhóm tự chọn sau treatment**, không thay cho ITT của mọi người assigned.

**Bài 21:** **Không** công bố ID hay suy thuộc tính nhạy cảm từ hai giỏ. Báo aggregate khi đáp ứng ngưỡng privacy, ẩn nhóm quá nhỏ, ghi sample count và cảnh báo không ổn định, kiểm tra trên thời gian/cohort độc lập có quyền dữ liệu hợp lệ; không gán nhãn cá nhân chỉ từ lift cao.

**Bài 22:** Ví dụ: “Trên **20 đơn completed giả định** của kỳ nghiên cứu, **10 đơn có thùng đồ B** và **10 đơn có dịch vụ chuyển nhà M**. Có **6 đơn chứa cả hai**, nên **support B→M là 6/20=30%**. Trong các giỏ có B, **confidence B→M=6/10=60%**, trong khi base rate của M toàn cohort là **50%**. Do đó **lift=1,20**, thể hiện đồng mua cao hơn tỷ lệ nền theo cách tính của cohort này. Với **mẫu chỉ 20 đơn**, mức chênh có thể dao động mạnh, chưa chứng minh B gây mua M hoặc gợi ý M sẽ tăng doanh thu. Đề xuất xác minh trên nhiều kỳ và kênh, xem cơ hội gợi ý khi giỏ có B nhưng chưa có M, rồi thử nghiệm ngẫu nhiên có guardrails nếu quyết định triển khai.”

</details>

## 31. Checklist nghiệm thu phân tích giỏ hàng

- [ ] Câu hỏi kinh doanh rõ: khám phá đồng mua, thiết kế gói, hay đánh giá gợi ý?
- [ ] Đã xác định **unit = order/basket** hoặc đổi thành **customer-period** có giải thích.
- [ ] Cohort đơn hàng theo trạng thái, khoảng thời gian, timezone, `data_as_of` và quyền phân tích.
- [ ] Có **item taxonomy** ổn định, mapping SKU→nhóm item và phiên bản.
- [ ] Một giỏ có item nhiều dòng chỉ được đếm **presence một lần**.
- [ ] Dòng trả/hủy và chính sách refund được xử lý nhất quán tại snapshot.
- [ ] Không nhầm **0 item hợp lệ** với dữ liệu item **UNKNOWN/mất tracking**.
- [ ] `N` là **số giỏ đủ điều kiện**, không phải số dòng order_items hoặc số item-presences.
- [ ] Các `n(X)` và `n(X\cup Y)` được đối soát bằng bảng đơn hàng minh bạch.
- [ ] `support(X\to Y)=n(X\cup Y)/N`, không chia cho `n(X)`.
- [ ] `confidence(X\to Y)=n(X\cup Y)/n(X)`, mẫu số đúng vế trái.
- [ ] `lift=confidence/support(Y)` dùng **cùng cohort** ở mọi xác suất.
- [ ] Đã giải thích **lift=1**, **lift>1**, **lift<1** dưới góc đồng mua, không nhân quả.
- [ ] Không nhầm **20% tương đối** với **20 điểm phần trăm**.
- [ ] Biết confidence **đổi theo hướng**, support và lift **không đổi theo hướng**.
- [ ] Với antecedent nhiều item, mẫu số là tập giỏ có **toàn bộ antecedent**.
- [ ] `min_support` được gắn với cả **tỷ lệ và count tuyệt đối**.
- [ ] `min_confidence` và `min_lift` đã chốt trước khi chọn shortlist.
- [ ] Có giới hạn độ dài itemset và kiểm tra **tính phản đơn điệu support** nếu dùng Apriori.
- [ ] Không chọn luật chỉ vì **lift cực đại trên vài giỏ hiếm**.
- [ ] Scorecard hiển thị **n_lhs, n_rhs, n_joint, N** cùng ba metric.
- [ ] Khi cần suy luận, có xem **sampling dependence, khoảng bất định và multiple testing**.
- [ ] Đã phân tầng hợp lý theo kênh/thời gian/supply; kiểm tra khả năng **lift gộp khác lift từng nhóm**.
- [ ] Luật đã qua **validation ngoài mẫu/theo thời gian**, không chỉ cùng discovery cohort.
- [ ] Không suy trình tự/hành động từ **cùng giỏ cuối cùng**.
- [ ] Trước khi đề xuất gợi ý Y, kiểm tra **Y chưa có trong giỏ, còn cung cấp và hợp nhu cầu**.
- [ ] Nếu muốn đo incremental value, có **A/B ITT**, outcome kinh tế và guardrails.
- [ ] Không dùng association thay thế **CLV/margin/chất lượng dịch vụ** khi đo giá trị khách hàng.
- [ ] Có privacy review, hạn chế nhóm quá nhỏ, không suy nhãn cá nhân nhạy cảm.
- [ ] Báo cáo lưu **metric version, cohort spec, taxonomy version, snapshot, code và quyết định**.

## 32. Ghi nhớ

**Phân tích giỏ hàng là phân tích các item xuất hiện đồng thời trong cùng đơn vị giỏ đã định nghĩa.** Ba thước đo phải dùng **cùng cohort** và ba mẫu số đúng:

\[
\boxed{
\operatorname{support}(X\to Y)=\frac{n(X\cup Y)}{N},\qquad
\operatorname{confidence}(X\to Y)=\frac{n(X\cup Y)}{n(X)},\qquad
\operatorname{lift}(X\to Y)=\frac{\operatorname{confidence}(X\to Y)}{n(Y)/N}.
}
\]

Trong bộ **20 đơn giả định**, **B→M** có support **6/20=30%**, confidence **6/10=60%**, lift **1,20** so base rate M **50%**. **S→M** có confidence **50%** nhưng lift **1**, vì M vốn đã xuất hiện ở **50%** đơn. **C→I** có support **25%**, confidence **5/9≈55,56%** và lift **≈1,235**. Với ngưỡng support ≥20%, confidence ≥50% và lift >1,05, có **bốn luật** được giữ để nghiên cứu: **B→M, M→B, C→I, I→C**. Bộ lọc này không tự biến chúng thành các chính sách gợi ý đã có hiệu quả được chứng minh.

Trong **DATA_ANALYTICS**, quy trình có căn cứ là **xác định mục đích → chốt unit và cohort → QA order/items/refunds → tạo item presence theo giỏ → đối soát counts → tính support/confidence/lift → khai thác itemsets và lọc luật → xem base rates, tính bất định, phân tầng → xác minh ngoài mẫu → đánh giá cơ hội, biên lợi nhuận và quyền riêng tư → thử nghiệm nếu cần biết hiệu quả can thiệp**. Một luật tốt không chỉ có số đẹp; nó phải **đúng đơn vị, đủ dữ liệu, ổn định, không bị giải thích quá mức và giúp đặt ra quyết định có thể kiểm chứng**.
