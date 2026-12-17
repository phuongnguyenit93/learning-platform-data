# Dự đoán đồng thời lượt nhấp và mua hàng để xếp hạng gợi ý rồi phân tích xung đột giữa các mục tiêu

Trong **AI_DEEP_LEARNING**, học đa nhiệm (*multi-task learning*, MTL) huấn luyện một mô hình giải quyết nhiều mục tiêu liên quan bằng cách chia sẻ một phần biểu diễn. Trong hệ thống gợi ý, hai hành vi quan trọng là **nhấp vào gợi ý** và **mua hàng sau khi tương tác**. Dự đoán đồng thời hai hành vi giúp hệ thống xếp hạng sản phẩm theo nhiều tín hiệu: một gợi ý có thể dễ thu hút lượt nhấp nhưng ít tạo ra giao dịch, trong khi một gợi ý khác có tỷ lệ mua cao hơn dù ít được nhấp.

Mô hình đa nhiệm thường dùng một backbone chung để học biểu diễn user, item và context, sau đó có các prediction heads riêng cho click và purchase. Tuy nhiên, hai mục tiêu không phải lúc nào cũng đồng thuận. Click có nhiều nhãn hơn và thường xuất hiện sớm; purchase hiếm hơn, đến muộn hơn và có thể chỉ quan sát được sau click. Nếu tối ưu click quá mạnh, mô hình có thể ưu tiên sản phẩm gây tò mò nhưng không đáp ứng nhu cầu. Nếu ưu tiên purchase mà bỏ qua click, mô hình có thể không học tốt khả năng thu hút tương tác hoặc gặp khó khăn với tín hiệu chuyển đổi thưa.

Bài này xây dựng một pipeline từ định nghĩa xác suất, dữ liệu và loss đến ranking score và chẩn đoán xung đột gradient. Trọng tâm là phân biệt **purchase probability trên impression** với **conversion rate có điều kiện sau click**. Hai đại lượng này có quan hệ xác suất khác nhau; nhầm lẫn chúng có thể làm score xếp hạng sai ngay cả khi từng head có metric tốt.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Định nghĩa impression, click, purchase, CTR, CVR và CTCVR.
2. Phân biệt xác suất mua hàng trên toàn bộ impression với xác suất mua hàng sau click.
3. Xây dựng tập dữ liệu đa nhiệm và xử lý conversion delay, attribution và negative labels.
4. Giải thích shared-bottom, multi-head, MMoE và PLE.
5. Hiểu selection bias khi chỉ huấn luyện CVR trên các mẫu đã click và vai trò của ESMM.
6. Xây dựng weighted multi-task loss cho click và purchase.
7. Phân tích xung đột giữa gradient của các task bằng cosine similarity.
8. So sánh loss weighting, GradNorm, uncertainty weighting và PCGrad.
9. Kết hợp dự đoán click/purchase thành expected utility score để xếp hạng.
10. Thiết kế đánh giá offline/online và thí nghiệm ablation có kiểm soát.

## 1. Bài toán gợi ý: click và purchase là hai tín hiệu khác nhau

Một recommendation request có thể hiển thị nhiều item cho user. Mỗi lần một item được hiển thị trong một vị trí cụ thể tạo thành một **impression**. Sau impression, user có thể:

- Không tương tác.
- Nhấp vào item.
- Nhấp rồi rời đi.
- Nhấp rồi mua hàng sau một khoảng thời gian.
- Mua qua một kênh khác nhưng vẫn được attribution cho impression theo quy tắc của hệ thống.

Click thường phản ánh mức độ thu hút hoặc phù hợp ban đầu. Purchase phản ánh kết quả kinh doanh sâu hơn, nhưng hiếm hơn và phụ thuộc nhiều bước trong funnel.

### 1.1. Đơn vị quan sát

Một training example thường đại diện cho một cặp (user, item) tại một impression:

\[
\mathbf{x}=(u,i,c,t,p),
\]

trong đó:

- \(u\): user hoặc user representation.
- \(i\): item/product representation.
- \(c\): context như thiết bị, vị trí, thời gian, phiên truy cập và danh sách cạnh tranh.
- \(t\): thời điểm impression.
- \(p\): vị trí hiển thị hoặc ranking position.

Hai nhãn nhị phân cơ bản:

\[
y_{\mathrm{click}}\in\{0,1\},\qquad
y_{\mathrm{purchase}}\in\{0,1\}.
\]

Tuy nhiên, `purchase` phải được định nghĩa rõ: purchase trong attribution window sau impression, purchase sau click, hay một event purchase đã được gán cho impression. Nếu purchase chỉ có thể được ghi nhận sau click, hai nhãn có quan hệ funnel; nếu attribution có thể đến từ kênh khác, quan hệ này cần được mô hình hóa theo business rules.

### 1.2. Ví dụ trực quan

| Gợi ý | Impression | Click | Purchase được attribution |
|---|---:|---:|---:|
| Item A | 10.000 | 1.200 | 12 |
| Item B | 10.000 | 800 | 40 |

Item A có nhiều click hơn, nhưng Item B tạo nhiều purchase hơn. Nếu chỉ xếp hạng theo click, Item A sẽ có lợi thế dù Item B có hiệu quả chuyển đổi tốt hơn. Hệ thống cần xác định mục tiêu xếp hạng thực tế: engagement, số đơn hàng, doanh thu, lợi nhuận hay một tổ hợp có trọng số.

## 2. Định nghĩa xác suất: CTR, CVR và CTCVR

Đây là phần cần thống nhất trước khi thiết kế model heads.

### 2.1. CTR

Click-through rate là xác suất click trên một impression:

\[
\operatorname{CTR}(x)=P(C=1\mid x),
\]

trong đó \(C\) là event click. Model click head dự đoán:

\[
\hat p_{\mathrm{CTR}}(x)=\sigma(f_{\mathrm{click}}(x)).
\]

### 2.2. CVR sau click

Nếu conversion chỉ được quan sát trong funnel sau click, conversion rate thường được định nghĩa:

\[
\operatorname{CVR}(x)
=P(P=1\mid C=1,x),
\]

trong đó \(P\) là event purchase theo attribution rule. Model CVR head khi đó ước lượng xác suất mua có điều kiện trên nhóm đã click:

\[
\hat p_{\mathrm{CVR}}(x)
=\sigma(f_{\mathrm{purchase}\mid\mathrm{click}}(x)).
\]

CVR không phải xác suất mua trên mọi impression. Nó là xác suất mua trong tập điều kiện đã click.

### 2.3. CTCVR: xác suất click rồi purchase trên impression

Nếu purchase được định nghĩa là conversion sau click trong cùng funnel, xác suất một impression dẫn đến cả click và purchase là:

\[
\begin{aligned}
\operatorname{CTCVR}(x)
&=P(C=1,P=1\mid x)\\
&=P(C=1\mid x)P(P=1\mid C=1,x)\\
&=\operatorname{CTR}(x)\operatorname{CVR}(x).
\end{aligned}
\]

Vì vậy:

\[
\boxed{
\hat p_{\mathrm{CTCVR}}(x)
=\hat p_{\mathrm{CTR}}(x)\hat p_{\mathrm{CVR}}(x)
}
\]

Đẳng thức này dựa trên định nghĩa purchase là event trong funnel sau click và cùng attribution population/window. Nếu nhãn purchase có thể xảy ra mà không có click được ghi nhận, không thể tự động dùng tích CTR × CVR làm xác suất purchase tổng thể.

### 2.4. Phân biệt các đại lượng

| Đại lượng | Mẫu số/điều kiện | Diễn giải |
|---|---|---|
| CTR | Tất cả impression đủ điều kiện | Xác suất user click |
| CVR | Impression đã click, đủ điều kiện quan sát | Xác suất purchase sau click |
| CTCVR | Tất cả impression đủ điều kiện | Xác suất click rồi purchase |
| Purchase rate trên impression | Tất cả impression đủ điều kiện | Xác suất purchase được attribution cho impression theo rule đã định |

Nếu purchase chỉ xảy ra sau click và attribution nhất quán, purchase rate trên impression bằng CTCVR. Cần ghi rõ quy ước này trong dataset, metric và model documentation.

### 2.5. Ví dụ tính xác suất

Giả sử một item có:

\[
\hat p_{\mathrm{CTR}}=0.12,\qquad
\hat p_{\mathrm{CVR}}=0.05.
\]

Khi đó:

\[
\hat p_{\mathrm{CTCVR}}=0.12\times0.05=0.006.
\]

Mô hình ước lượng 0,6% impression dẫn đến click và purchase. CVR 5% chỉ áp dụng cho nhóm click; không được đọc 5% như xác suất purchase trên mọi impression.

## 3. Thiết kế dữ liệu và nhãn cho hai task

### 3.1. Impression log

Một impression log tối thiểu nên lưu:

- User ID hoặc feature representation và trạng thái consent.
- Item ID, category, price và item availability tại thời điểm hiển thị.
- Timestamp, session, device, region hoặc context hợp lệ.
- Position, layout, candidate set và policy/ranker đã tạo impression.
- Click event cùng timestamp và liên kết tới impression.
- Purchase event, order status, value và attribution reference.
- Các biến cần thiết để tái tạo feature tại đúng thời điểm prediction.

Phải lưu candidate exposure và position vì item không được hiển thị thì không có cơ hội click trong impression đó. Click labels từ impression logs không đại diện cho sở thích không điều kiện của user; chúng phụ thuộc policy hiển thị trước đó.

### 3.2. Nhãn click

Với mỗi impression đủ điều kiện:

- \(y_{\mathrm{click}}=1\) nếu có click hợp lệ gắn với impression.
- \(y_{\mathrm{click}}=0\) nếu impression đã đủ thời gian quan sát mà không có click.
- Chưa đủ thời gian quan sát hoặc tracking lỗi phải được đánh dấu unknown/censored, không tự gán thành negative.

### 3.3. Nhãn purchase và conversion delay

Purchase thường xảy ra sau click một khoảng thời gian. Ví dụ, user có thể xem sản phẩm hôm nay và mua vào ngày hôm sau. Nếu gán negative ngay khi chưa có purchase, các mẫu chưa trưởng thành sẽ bị gán sai nhãn.

Một nhãn purchase cần:

1. Attribution window \(W\) được định nghĩa, ví dụ số giờ/ngày kể từ click hoặc impression.
2. Event purchase hợp lệ và trạng thái đơn hàng rõ ràng (đã thanh toán, không hủy/hoàn theo quy ước).
3. Quy tắc deduplication cho nhiều event/order.
4. Quy tắc attribution khi user có nhiều touchpoints.
5. Một maturity rule: chỉ coi là negative khi cửa sổ quan sát đã kết thúc và dữ liệu đã đến đủ.

Nếu conversion window là 7 ngày, impression/click xảy ra hôm qua chưa thể coi là negative purchase chỉ vì hiện chưa thấy đơn hàng.

### 3.4. Clicked-only CVR training và selection bias

Một cách huấn luyện CVR truyền thống là chỉ lấy các impression đã click:

\[
\mathcal{D}_{CVR}=\{x:C=1\}.
\]

Mô hình học \(P(P=1\mid C=1,x)\) trên tập này. Đây là xác suất có điều kiện phù hợp với CVR, nhưng có một vấn đề: tập click là một tập con được chọn bởi hành vi user và ranking policy. Phân phối feature của clicked samples khác toàn bộ impression population.

Nếu chỉ nhìn metric trên clicked validation set, ta có thể đánh giá tốt CVR trong tập đã click nhưng không đảm bảo model tổng thể xếp hạng tốt trên mọi impression. Đây là **sample selection bias** trong conversion modeling.

### 3.5. Leakage và point-in-time correctness

Không đưa vào feature tại thời điểm impression những thông tin chỉ xuất hiện sau đó, ví dụ:

- Purchase timestamp, order status hoặc refund sau impression.
- Click-derived feature nếu prediction được thực hiện trước click.
- User aggregate đã tính từ tương lai.
- Item availability/price hiện tại thay cho giá tại thời điểm impression.

Feature pipeline phải tái tạo được thông tin sẵn có tại thời điểm ranking. Train/validation/test nên chia theo thời gian hoặc theo protocol phù hợp để tránh tương lai lọt vào quá khứ.

## 4. Kiến trúc multi-task cho click và purchase

Một mô hình đa nhiệm thường có ba phần:

1. **Input embeddings:** biểu diễn user, item, context, categorical features và dense features.
2. **Shared representation:** backbone học tín hiệu dùng chung giữa các mục tiêu.
3. **Task-specific heads:** mỗi head dự đoán một target với loss và mask tương ứng.

Một kiến trúc khái quát:

```mermaid
flowchart TD
    A["User / Item / Context features"] --> B["Embedding + feature encoder"]
    B --> C["Shared representation"]
    C --> D["Click head"]
    C --> E["Purchase head"]
    D --> F["pCTR"]
    E --> G["pCVR or pPurchase"]
    F --> H["Ranking utility"]
    G --> H
    H --> I["Rank candidate items"]
```

### 4.1. Shared-bottom

Shared-bottom dùng một backbone chung:

\[
h=f_{\mathrm{shared}}(x),
\]

sau đó các head riêng:

\[
\hat p_c=\sigma(g_c(h)),\qquad
\hat p_p=\sigma(g_p(h)).
\]

Ưu điểm:

- Chia sẻ dữ liệu và biểu diễn, đặc biệt hữu ích khi một task có ít nhãn.
- Giảm số parameters so với hai model độc lập.
- Dễ triển khai, dễ huấn luyện và làm baseline.

Hạn chế:

- Nếu click và purchase cần feature representations khác nhau, shared layers có thể tạo negative transfer.
- Gradient của một task có thể làm giảm hiệu năng task kia.
- Task có nhiều mẫu hoặc gradient lớn có thể chi phối shared backbone.

### 4.2. Multi-head và task-specific towers

Sau shared-bottom, mỗi task có thể dùng một tower sâu hơn:

\[
h_c=g_c^{\mathrm{tower}}(h),\qquad
h_p=g_p^{\mathrm{tower}}(h).
\]

Click tower và purchase tower có thể học cách kết hợp feature khác nhau. Với purchase hiếm, tower sâu hơn không tự động tốt hơn; nó có thể overfit nếu dữ liệu conversion ít.

### 4.3. Multi-gate Mixture-of-Experts (MMoE)

MMoE dùng nhiều expert networks dùng chung và một gate riêng cho từng task. Expert \(e\) tạo:

\[
h_e=f_e(x).
\]

Gate của task \(k\) tạo trọng số:

\[
g_k(x)=\operatorname{softmax}(W_kx),
\]

và biểu diễn task:

\[
h_k=\sum_{e=1}^{E}g_{k,e}(x)h_e.
\]

Click và purchase có thể chọn các tổ hợp expert khác nhau. Khi hai task liên quan một phần nhưng không hoàn toàn giống nhau, MMoE cho phép chia sẻ có chọn lọc.

Ưu điểm:

- Task-specific gates học mức độ chia sẻ theo input.
- Giảm áp lực buộc mọi task dùng cùng một shared representation.
- Có thể cải thiện negative transfer nếu có đủ dữ liệu để học gates/experts.

Giới hạn:

- Nhiều experts làm tăng compute và parameters.
- Gate có thể collapse vào một số experts.
- Nếu task rất mất cân bằng, task có ít nhãn có thể học gate kém ổn định.

### 4.4. Progressive Layered Extraction (PLE)

PLE tách shared experts và task-specific experts qua nhiều tầng extraction. Mỗi task nhận kết hợp từ shared experts và expert riêng của task; shared branch cũng được cập nhật từ các experts dùng chung.

Ý tưởng là phân tách rõ:

- Kiến thức dùng chung giữa click và purchase.
- Kiến thức chuyên biệt cho click.
- Kiến thức chuyên biệt cho purchase.

PLE phù hợp khi có nhiều task với mức độ liên quan khác nhau và shared-bottom/MMoE vẫn gặp negative transfer. Đổi lại, kiến trúc phức tạp hơn và cần theo dõi routing/expert utilization.

### 4.5. So sánh kiến trúc

| Kiến trúc | Cách chia sẻ | Khi nên thử | Rủi ro |
|---|---|---|---|
| Shared-bottom | Toàn bộ backbone chung | Baseline, task liên quan mạnh | Negative transfer |
| Shared-bottom + towers | Backbone chung, tower riêng | Task cần head representation khác nhau | Task-specific overfit |
| MMoE | Nhiều experts, gate riêng từng task | Chia sẻ phụ thuộc task/input | Expert/gate imbalance |
| PLE | Shared experts và task-specific experts nhiều tầng | Task liên quan một phần, conflict rõ | Phức tạp, tốn compute |
| Two-tower độc lập | Ít hoặc không chia sẻ backbone | Task rất khác nhau hoặc baseline độc lập | Lặp parameters, ít transfer |

Nên bắt đầu bằng shared-bottom để có baseline rõ, sau đó thử MMoE/PLE khi có bằng chứng negative transfer. Không nên mặc định kiến trúc phức tạp sẽ tốt hơn.

## 5. ESMM: mô hình hóa click và conversion trên toàn bộ impression space

Khi CVR chỉ được huấn luyện trên clicked samples, mô hình gặp sample selection bias. **Entire Space Multi-task Model (ESMM)** khai thác quan hệ xác suất giữa CTR, CVR và CTCVR để huấn luyện trên toàn bộ impression space.

### 5.1. Hai sub-networks và tích xác suất

ESMM có hai nhánh:

- CTR network dự đoán \(\hat p_{\mathrm{CTR}}(x)\).
- CVR network dự đoán \(\hat p_{\mathrm{CVR}}(x)\).

Xác suất click rồi conversion trên impression:

\[
\hat p_{\mathrm{CTCVR}}(x)
=\hat p_{\mathrm{CTR}}(x)\hat p_{\mathrm{CVR}}(x).
\]

CTR task được giám sát trên mọi impression đủ điều kiện. CTCVR task dùng nhãn \(y_{\mathrm{CTCVR}}=1\) nếu impression dẫn đến click và purchase theo attribution rule, và 0 nếu funnel đã đủ thời gian quan sát mà không có conversion.

### 5.2. ESMM objective

Binary cross-entropy cho CTR:

\[
\mathcal{L}_{CTR}
=-\mathbb{E}_{x}
\left[
y_c\log\hat p_{\mathrm{CTR}}
+(1-y_c)\log(1-\hat p_{\mathrm{CTR}})
\right].
\]

Binary cross-entropy cho CTCVR:

\[
\mathcal{L}_{CTCVR}
=-\mathbb{E}_{x}
\left[
y_{cc}\log\hat p_{\mathrm{CTCVR}}
+(1-y_{cc})\log(1-\hat p_{\mathrm{CTCVR}})
\right].
\]

Tổng loss:

\[
\boxed{
\mathcal{L}_{ESMM}
=\mathcal{L}_{CTR}
+\lambda_{cc}\mathcal{L}_{CTCVR}.
}
\]

Vì \(\hat p_{\mathrm{CTCVR}}\) là tích của hai nhánh, CTCVR loss truyền gradient tới cả CTR network và CVR network.

### 5.3. ESMM giảm selection bias như thế nào?

CVR branch không được giám sát bằng nhãn purchase độc lập trên clicked subset theo cách thông thường. Thay vào đó, product \(\hat p_{\mathrm{CTR}}\hat p_{\mathrm{CVR}}\) được giám sát trên toàn bộ impression space thông qua CTCVR label. Nhờ vậy, model tận dụng tất cả impression để học xác suất funnel và tránh việc chỉ fit CVR trên phân phối clicked samples.

Điều này không có nghĩa ESMM loại bỏ mọi bias. Nó dựa trên giả định click-to-conversion funnel và attribution labels đúng; exposure bias, unobserved confounding, delayed conversions và policy shift vẫn cần được xử lý.

### 5.4. Khi nào ESMM phù hợp?

- Purchase được định nghĩa là conversion sau click.
- Có impression-level CTR labels và CTCVR labels trưởng thành.
- Cần ước lượng xác suất click-and-convert trên toàn bộ impression.
- CVR training trên clicked-only data cho thấy selection bias đáng kể.

Nếu purchase có thể xảy ra mà không có click hoặc attribution không tuân theo funnel, cần định nghĩa lại target và xác suất; không áp dụng máy móc tích CTR × CVR.

## 6. Xây dựng multi-task loss

### 6.1. BCE cho từng task

Với logit \(z\) và nhãn \(y\), binary cross-entropy with logits:

\[
\ell_{\mathrm{BCE}}(z,y)
=-\left[y\log\sigma(z)
+(1-y)\log(1-\sigma(z))\right].
\]

Một mô hình hai head cơ bản có:

\[
\mathcal{L}_{click}
=\frac{1}{N_c}\sum_{n\in\mathcal{I}_c}
\ell_{\mathrm{BCE}}(z_{c,n},y_{c,n}),
\]

\[
\mathcal{L}_{purchase}
=\frac{1}{N_p}\sum_{n\in\mathcal{I}_p}
\ell_{\mathrm{BCE}}(z_{p,n},y_{p,n}),
\]

trong đó \(\mathcal{I}_c\) là các impression có click label hợp lệ; \(\mathcal{I}_p\) là các mẫu đủ điều kiện cho purchase target đã định nghĩa.

Nếu purchase head dự đoán CVR sau click, \(\mathcal{I}_p\) thường chỉ gồm clicked samples có conversion window đã trưởng thành. Nếu head dự đoán purchase/CTCVR trên impression space, target và tập mẫu phải được định nghĩa theo toàn bộ impression đủ điều kiện.

### 6.2. Weighted sum

Objective MTL thông dụng:

\[
\boxed{
\mathcal{L}_{total}
=\lambda_c\mathcal{L}_{click}
+\lambda_p\mathcal{L}_{purchase}.
}
\]

Các hệ số \(\lambda_c,\lambda_p\) điều chỉnh đóng góp của từng task. Nếu purchase hiếm, loss trung bình trên clicked samples có thể có variance lớn; đồng thời click có nhiều mẫu hơn và có thể chi phối shared layers nếu normalization/weighting không được thiết kế cẩn thận.

Không nên chọn \(\lambda\) chỉ để làm hai scalar loss bằng nhau. Scale của loss, gradient norm và tốc độ học có thể khác nhau; mục tiêu cuối cùng là hiệu năng và utility trên validation/online metrics.

### 6.3. Mask các nhãn chưa quan sát

Một mẫu chưa đủ thời gian quan sát purchase không phải negative. Dùng mask \(m_p\in\{0,1\}\):

\[
\mathcal{L}_{purchase}
=\frac{\sum_n m_{p,n}\ell_{\mathrm{BCE}}(z_{p,n},y_{p,n})}
{\sum_n m_{p,n}+\varepsilon}.
\]

Mask cũng cần loại bỏ tracking errors, invalid impressions, bot traffic hoặc orders không thuộc attribution rule. Nếu denominator bằng 0 trong batch, bỏ task loss của batch đó hoặc xử lý theo policy ổn định; không chia cho 0.

### 6.4. Ví dụ PyTorch: shared-bottom hai head

Ví dụ này giả định click labels có trên toàn bộ impressions và purchase head học CVR trên clicked samples đã trưởng thành. Biến `purchase_mask` bằng 1 cho các clicked examples có nhãn conversion đã đủ maturity; bằng 0 cho các mẫu khác.

```python
import torch
import torch.nn as nn
import torch.nn.functional as F

class ClickPurchaseMTL(nn.Module):
    def __init__(self, input_dim, hidden_dim):
        super().__init__()
        self.shared = nn.Sequential(
            nn.Linear(input_dim, hidden_dim),
            nn.ReLU(),
            nn.Linear(hidden_dim, hidden_dim),
            nn.ReLU(),
        )
        self.click_head = nn.Linear(hidden_dim, 1)
        self.cvr_head = nn.Linear(hidden_dim, 1)

    def forward(self, features):
        shared = self.shared(features)
        click_logit = self.click_head(shared).squeeze(-1)
        cvr_logit = self.cvr_head(shared).squeeze(-1)
        return click_logit, cvr_logit

def masked_bce_with_logits(logits, targets, mask):
    per_example = F.binary_cross_entropy_with_logits(
        logits, targets.float(), reduction="none"
    )
    mask = mask.float()
    return (per_example * mask).sum() / mask.sum().clamp_min(1.0)

model = ClickPurchaseMTL(input_dim, hidden_dim).to(device)
optimizer = torch.optim.AdamW(model.parameters(), lr=1e-3)

for features, click_y, cvr_y, cvr_mask in train_loader:
    features = features.to(device)
    click_y = click_y.to(device).float()
    cvr_y = cvr_y.to(device).float()
    cvr_mask = cvr_mask.to(device).float()

    click_logit, cvr_logit = model(features)
    click_loss = F.binary_cross_entropy_with_logits(
        click_logit, click_y
    )
    cvr_loss = masked_bce_with_logits(cvr_logit, cvr_y, cvr_mask)

    loss = lambda_click * click_loss + lambda_cvr * cvr_loss
    optimizer.zero_grad(set_to_none=True)
    loss.backward()
    optimizer.step()
```

Trong ví dụ, `cvr_head` ước lượng \(P(P=1\mid C=1,x)\). Khi suy luận trên một impression chưa click, có thể tính CTCVR bằng sigmoid(click_logit) nhân sigmoid(cvr_logit), theo giả định funnel ở phần ESMM. Nếu muốn huấn luyện CTCVR trên toàn bộ impression theo ESMM, dùng product output và CTCVR loss trên impression-level labels thay cho clicked-only CVR loss.

## 7. Xung đột giữa mục tiêu và negative transfer

Hai task có thể cùng hưởng lợi từ shared features nhưng cũng có thể yêu cầu cập nhật tham số theo hai hướng khác nhau.

### 7.1. Gradient interference

Gọi \(\theta_s\) là shared parameters:

\[
g_c=\nabla_{\theta_s}\mathcal{L}_{click},
\qquad
g_p=\nabla_{\theta_s}\mathcal{L}_{purchase}.
\]

Cosine similarity:

\[
\operatorname{cos}(g_c,g_p)
=\frac{g_c^\top g_p}
{\|g_c\|_2\|g_p\|_2+\varepsilon}.
\]

Diễn giải:

- **Dương:** hai gradient có xu hướng hỗ trợ nhau.
- **Gần 0:** hai task ít tương tác theo hướng gradient tại batch/checkpoint đó.
- **Âm:** cập nhật giảm loss của task này có thể làm tăng loss task kia tại điểm hiện tại.

Cosine âm là tín hiệu conflict cục bộ, không tự động chứng minh kiến trúc MTL thất bại. Cần đo theo nhiều batches, thời điểm, segments và layer.

### 7.2. Gradient magnitude imbalance

Ngay cả khi cosine dương, một task có gradient norm lớn hơn nhiều vẫn có thể chi phối shared backbone:

\[
\|g_c\|_2\gg\|g_p\|_2
\quad\text{hoặc}\quad
\|g_p\|_2\gg\|g_c\|_2.
\]

Điều này có thể xuất hiện do:

- Số lượng mẫu và tần suất positive khác nhau.
- Loss reduction khác nhau hoặc masking không đúng.
- Target noise và label maturity khác nhau.
- Một head học nhanh hơn hoặc logits quá tự tin.
- Feature scale hoặc task difficulty khác nhau.

### 7.3. Dấu hiệu negative transfer trong hệ thống

- MTL cải thiện CTR nhưng purchase rate/CTCVR giảm so với model riêng.
- Thêm task click làm CVR calibration xấu đi.
- Purchase head tốt trên clicked validation nhưng ranking toàn impression không cải thiện.
- Gradient cosine thường âm trên shared layers hoặc một số segment.
- Một task loss giảm trong khi task còn lại tăng kéo dài.
- MMoE/PLE cho gate/expert utilization lệch mạnh hoặc một task không dùng được expert hữu ích.

Không kết luận conflict chỉ từ hai loss curves. Cần xem task metrics, calibration, ranking utility và gradient behavior cùng lúc.

## 8. Cách xử lý xung đột giữa các task

### 8.1. Điều chỉnh loss weights thủ công

Tìm \(\lambda_c,\lambda_p\) trên validation bằng grid/random search hoặc staged tuning. Theo dõi cả hai task và business utility.

Ưu điểm là đơn giản, dễ giải thích và ít thay đổi kiến trúc. Hạn chế là weights tĩnh có thể không phù hợp khi task balance thay đổi theo training stage hoặc segment.

### 8.2. Uncertainty weighting

Với giả định likelihood tương ứng, uncertainty weighting học trọng số task từ tham số log-variance \(s_k=\log\sigma_k^2\). Dạng loss thường dùng cho regression/Gaussian likelihood:

\[
\mathcal{L}
=\sum_k\left(
\frac{1}{2}e^{-s_k}\mathcal{L}_k
+\frac{1}{2}s_k
\right).
\]

Với binary classification, cần dùng dạng likelihood/temperature derivation phù hợp; không áp công thức Gaussian trên như một quy luật chính xác cho mọi BCE. Một số implementation dùng learned task temperatures hoặc log-variance parameterization để điều chỉnh scale.

### 8.3. GradNorm

GradNorm điều chỉnh task weights để cân bằng gradient norms của các task trên shared parameters. Ý tưởng:

1. Đo \(G_k=\|\nabla_{\theta_s}(w_k\mathcal{L}_k)\|_2\).
2. Theo dõi tốc độ giảm loss tương đối của mỗi task.
3. Tạo target gradient norm dựa trên training rate.
4. Cập nhật weights \(w_k\) để giảm sai lệch giữa gradient norm thực và target.

GradNorm hữu ích khi task có tốc độ học khác nhau. Cần chọn layer dùng để đo gradient và hệ số điều khiển; gradient norm cân bằng không bảo đảm mục tiêu kinh doanh tối ưu.

### 8.4. PCGrad

Projecting Conflicting Gradients (PCGrad) điều chỉnh gradient khi hai task có dot product âm. Với gradient task \(g_i\) và gradient task khác \(g_j\), phép chiếu:

\[
\tilde g_i
=g_i-\frac{g_i^\top g_j}{\|g_j\|_2^2}g_j,
\qquad\text{khi }g_i^\top g_j<0.
\]

Sau khi project theo các task khác, kết hợp các gradient đã điều chỉnh để cập nhật shared parameters. Task-specific head parameters vẫn có thể nhận gradient riêng của task tương ứng.

PCGrad giảm thành phần xung đột theo phép chiếu cục bộ, nhưng thêm chi phí tính gradient từng task và không thay thế việc kiểm tra label quality, task definition hay kiến trúc chia sẻ.

### 8.5. Cấu trúc chia sẻ có chọn lọc

Nếu conflict tập trung ở shared-bottom, cân nhắc:

- Tách một số layer/task-specific towers.
- Dùng MMoE để task chọn expert khác nhau.
- Dùng PLE để tách shared và task-specific experts.
- Chia sẻ embeddings nhưng tách upper layers.
- Dùng two-model baseline để đo xem chia sẻ có thực sự có lợi.

Đôi khi giải pháp đúng là giảm chia sẻ thay vì cố ép gradient đồng thuận.

### 8.6. Bảng lựa chọn

| Dấu hiệu | Biện pháp nên thử | Kiểm chứng |
|---|---|---|
| Loss scale lệch nhưng gradient cùng hướng | Loss normalization/weight tuning | Gradient norms và task metrics |
| Một task học chậm hơn rõ rệt | GradNorm hoặc uncertainty-based weighting | Relative training rates |
| Gradient cosine âm thường xuyên | PCGrad, CAGrad hoặc tách một phần shared layers | Cosine sau điều chỉnh và validation |
| Task dùng feature khác nhau theo input | MMoE/PLE | Gate distribution, expert utilization |
| Click nhiều nhãn, purchase rất ít | Replay/positive sampling có kiểm soát, ESMM nếu đúng funnel | Calibration, PR-AUC, CTCVR |
| Model MTL kém hơn hai model riêng | Giảm chia sẻ hoặc dùng task-specific towers | So sánh cùng compute/data budget |

### 8.7. Đo gradient cosine bằng PyTorch

Có thể đo gradient trên shared parameters bằng `torch.autograd.grad` mà chưa cập nhật optimizer:

```python
import torch
import torch.nn.functional as F

shared_params = [
    p for p in model.shared.parameters() if p.requires_grad
]

g_click = torch.autograd.grad(
    click_loss, shared_params, retain_graph=True, allow_unused=True
)
g_purchase = torch.autograd.grad(
    cvr_loss, shared_params, retain_graph=True, allow_unused=True
)

def flatten_grads(grads, params):
    pieces = []
    for grad, param in zip(grads, params):
        if grad is None:
            pieces.append(torch.zeros_like(param).reshape(-1))
        else:
            pieces.append(grad.detach().reshape(-1))
    return torch.cat(pieces)

v_click = flatten_grads(g_click, shared_params)
v_purchase = flatten_grads(g_purchase, shared_params)
cosine = F.cosine_similarity(v_click, v_purchase, dim=0, eps=1e-8)
norm_click = torch.linalg.vector_norm(v_click)
norm_purchase = torch.linalg.vector_norm(v_purchase)
```

Đoạn code chỉ phân tích shared backbone. Nên log cosine và gradient norms trên nhiều batches, task segments và checkpoints; một batch duy nhất có thể không đại diện. Với mô hình lớn, có thể lấy mẫu layer hoặc dùng gradient sketches để giảm chi phí.

### 8.8. PCGrad cho hai task trên shared parameters

Với hai task, có thể project mỗi gradient khỏi thành phần xung đột của gradient còn lại rồi lấy trung bình:

```python
def project_conflict(g_i, g_j, eps=1e-12):
    dot = torch.dot(g_i, g_j)
    if dot < 0:
        g_i = g_i - dot / (torch.dot(g_j, g_j) + eps) * g_j
    return g_i

# Use the original task gradients for the pairwise projections.
g_click_projected = project_conflict(v_click.clone(), v_purchase)
g_purchase_projected = project_conflict(v_purchase.clone(), v_click)
g_shared = 0.5 * (g_click_projected + g_purchase_projected)
```

Đây là minh họa cho shared parameters đã flatten. Khi triển khai đầy đủ, cần gán các đoạn của g_shared trở lại gradient theo đúng thứ tự parameter; head-specific parameters nhận gradient từ loss riêng. Với nhiều task, PCGrad thực hiện phép chiếu theo các task khác theo thứ tự được xáo trộn. Cần so sánh với weighted-sum baseline vì PCGrad không luôn cải thiện business metric.

## 9. Từ xác suất sang ranking score

Mô hình dự đoán xác suất; ranker cần một score phản ánh utility của item trong mục tiêu sản phẩm.

### 9.1. Expected value khi purchase xảy ra sau click

Nếu \(p_{\mathrm{CVR}}\) là xác suất purchase có điều kiện sau click, xác suất order trên impression là:

\[
p_{\mathrm{order}}=p_{\mathrm{CTCVR}}
=p_{\mathrm{CTR}}p_{\mathrm{CVR}}.
\]

Nếu \(V(x)\) là giá trị kỳ vọng của một order (ví dụ contribution margin hoặc expected order value), expected value trên mỗi impression:

\[
\operatorname{EV}_{purchase}(x)
=p_{\mathrm{CTR}}(x)p_{\mathrm{CVR}}(x)V(x).
\]

Đây thường là score phù hợp khi mục tiêu chính là doanh thu/lợi nhuận từ purchase.

### 9.2. Kết hợp engagement và purchase utility

Nếu click cũng có utility riêng \(r_c\) (ví dụ giá trị engagement được định nghĩa rõ), một score cộng có thể là:

\[
\boxed{
S(x)=w_c\,p_{\mathrm{CTR}}(x)r_c
+w_p\,p_{\mathrm{CTCVR}}(x)V(x).
}
\]

Các hệ số phải chuyển đổi hai thành phần về cùng utility scale hoặc phản ánh business trade-off đã được quyết định. Nếu click chỉ là bước trung gian để mua hàng và không có utility độc lập, không nên cộng click reward tùy tiện.

### 9.3. Không nhân CTR hai lần

Nếu model purchase head đã dự đoán:

\[
p_{\mathrm{purchase\mid impression}}
=P(P=1\mid x),
\]

thì expected purchase value là \(p_{\mathrm{purchase\mid impression}}V\). Không nhân thêm CTR. Chỉ khi head dự đoán CVR có điều kiện trên click mới nhân với CTR để suy ra CTCVR.

### 9.4. Ví dụ xếp hạng

Giả sử giá trị một purchase được quy đổi thành 100 điểm và click không có utility riêng:

| Item | pCTR | pCVR sau click | pCTCVR | Expected purchase value |
|---|---:|---:|---:|---:|
| A | 0,12 | 0,05 | 0,006 | 0,60 |
| B | 0,08 | 0,10 | 0,008 | 0,80 |
| C | 0,20 | 0,02 | 0,004 | 0,40 |

Nếu xếp theo CTR, thứ tự là C, A, B. Nếu xếp theo expected purchase value, thứ tự là B, A, C. Item C thu hút click tốt nhưng xác suất chuyển đổi thấp; Item B ít click hơn nhưng tạo expected purchase value cao hơn.

Ví dụ giả định các xác suất đã được calibration và giá trị order như nhau. Trong hệ thống thực tế, \(V(x)\) có thể thay đổi theo giá, margin, returns, inventory hoặc promotion cost.

### 9.5. Ranking theo nhiều mục tiêu

Một số cách kết hợp:

- **Weighted utility:** cộng expected click reward và expected purchase value.
- **Constrained ranking:** tối đa hóa purchase value trong khi giữ CTR/engagement trên một ngưỡng.
- **Pareto analysis:** quan sát trade-off giữa CTR, CTCVR, revenue và user experience thay vì ép tất cả thành một scalar duy nhất.
- **Business rules:** thêm giới hạn inventory, diversity, policy hoặc fairness constraints sau khi score dự đoán được tính.

Trọng số ranking là quyết định sản phẩm/kinh doanh, khác với loss weights dùng khi huấn luyện. Không nên mặc định \(\lambda_c,\lambda_p\) trong training phải bằng \(w_c,w_p\) trong ranking.

## 10. Calibration và đánh giá từng task

Một model có AUC tốt nhưng xác suất không calibration có thể tạo expected value score sai. Khi ranking dựa trên xác suất, calibration là một phần quan trọng của chất lượng.

### 10.1. Click metrics

- **Log loss:** đánh giá chất lượng xác suất, phạt mạnh dự đoán tự tin nhưng sai.
- **ROC-AUC:** đo khả năng xếp thứ tự positive/negative.
- **PR-AUC:** hữu ích khi click positives hiếm hoặc quan tâm precision/recall ở vùng positive.
- **GAUC:** có thể đo ranking discrimination theo user/group, tùy cách định nghĩa group weighting.
- **Calibration:** so sánh predicted CTR với empirical CTR theo bins hoặc reliability curve.

### 10.2. Purchase/CTCVR metrics

Purchase thường hiếm hơn click, vì vậy accuracy dễ gây hiểu nhầm. Nên theo dõi:

- Log loss và PR-AUC trên population đúng với target.
- ROC-AUC nhưng không dùng riêng nó để kết luận.
- Calibration của CVR trên clicked population nếu head dự đoán \(P(P=1\mid C=1,x)\).
- Calibration của CTCVR trên toàn bộ impression nếu ranker dùng \(P(C=1,P=1\mid x)\).
- Purchase rate, orders/impression, revenue/impression và margin/impression.

Không đánh giá CVR head trên mọi impression như thể mọi impression đều thuộc clicked population. Cũng không so calibration của CVR và CTCVR mà bỏ qua khác biệt mẫu số.

### 10.3. Calibration methods

Platt scaling, temperature scaling hoặc isotonic regression có thể hiệu chỉnh xác suất trên validation data đại diện. Cần:

- Fit calibrator riêng cho từng target/population.
- Không fit trên test set.
- Recalibrate khi logging policy, candidate distribution hoặc feature pipeline thay đổi đáng kể.
- Kiểm tra calibration theo device, user segment, item category và position.

### 10.4. Ranking metrics

Nếu có relevance labels hoặc utility labels phù hợp, có thể dùng NDCG@K, MAP@K, Recall@K hoặc metrics chuyên biệt cho ranking. Với mục tiêu kinh doanh, cần bổ sung expected orders/revenue/margin ở top-K và kiểm tra coverage/diversity.

Offline ranking metrics phụ thuộc candidate set và exposure policy. Một item không được hiển thị không có nhãn click quan sát; do đó offline replay trên logs có thể thiên lệch theo ranker cũ.

## 11. Mất cân bằng nhãn, sampling và exposure bias

### 11.1. Purchase là positive hiếm

Purchase thường có base rate thấp. Nếu một batch có quá ít positives, gradient của purchase head có thể nhiễu hoặc model học cách dự đoán gần 0 cho mọi mẫu.

Các cách thường dùng:

- Tăng batch size hoặc dùng sampling để batch có đủ positive examples.
- Dùng class/sample weights trong loss.
- Lấy mẫu negatives có kiểm soát.
- Dùng focal loss khi muốn giảm ảnh hưởng của easy negatives.
- Theo dõi PR-AUC, recall/precision tại operating point và calibration thay vì accuracy.

### 11.2. Negative downsampling và calibration

Downsample negatives có thể giảm chi phí huấn luyện, nhưng làm thay đổi class prior trong training set. Xác suất dự đoán từ model có thể không còn là xác suất trong production population nếu không hiệu chỉnh.

Nếu sampling phụ thuộc nhãn và có xác suất chọn mẫu đã biết, có thể dùng sample weights hoặc điều chỉnh intercept/prior theo sampling scheme. Sau đó vẫn cần calibration trên validation set có phân phối đại diện production.

### 11.3. Position bias và exposure policy

Item ở vị trí đầu thường có xác suất được nhìn thấy/click cao hơn item ở cuối, ngay cả khi mức độ phù hợp tương đương. Click logs vì vậy phản ánh cả item relevance lẫn policy hiển thị.

Biện pháp:

- Ghi position và candidate set trong impression logs.
- Dùng randomized exploration traffic nhỏ khi phù hợp để tăng coverage.
- Dùng propensity weighting hoặc counterfactual evaluation nếu propensity được ước lượng đáng tin cậy.
- Đánh giá theo position và theo logging policy.
- Tránh dùng click labels từ item không thực sự được hiển thị.

Propensity weighting có thể có variance lớn nếu xác suất exposure rất thấp. Cần clipping/regularization theo protocol rõ ràng và báo cáo độ nhạy.

### 11.4. Label delay và censoring

Nếu purchase window chưa kết thúc, nhãn purchase chưa được quan sát đầy đủ. Có thể:

- Chỉ huấn luyện trên cohorts đã trưởng thành.
- Dùng mask/censoring-aware loss.
- Dùng survival/time-to-event modeling nếu thời gian tới purchase là mục tiêu quan trọng.
- Theo dõi label arrival curve để chọn maturity window phù hợp.

Không trộn negatives đã trưởng thành với samples còn censored mà không có cách xử lý rõ ràng.

## 12. Thiết kế thí nghiệm và triển khai ranking

### 12.1. Baselines nên có

1. Click-only ranker: xếp hạng theo pCTR.
2. Purchase-only model: dự đoán purchase target đã định nghĩa.
3. Hai model độc lập: click và purchase có backbone riêng.
4. Shared-bottom MTL: baseline chia sẻ representation.
5. MMoE hoặc PLE: chia sẻ có chọn lọc.
6. ESMM: nếu purchase là conversion sau click và có CTCVR labels trên impression space.
7. MTL có conflict mitigation: GradNorm/PCGrad nếu có bằng chứng gradient imbalance/conflict.

### 12.2. Giữ thí nghiệm công bằng

- Dùng cùng impression logs, time split, candidate generation và feature availability.
- Dùng cùng attribution window, maturity rule và label mapping.
- Giữ cùng train/validation/test periods và evaluation population.
- So sánh theo compute budget hoặc training updates; báo parameters và latency.
- Tune loss weights trên validation, không dùng test.
- Báo task metrics riêng, ranking utility và calibration.
- Dùng nhiều random seeds hoặc repeated time windows nếu dữ liệu biến động.

### 12.3. Offline evaluation

Offline evaluation nên bao gồm:

- CTR log loss/AUC/PR-AUC và calibration.
- CVR metrics trên clicked population nếu head là conditional CVR.
- CTCVR metrics trên impression population nếu model/ranker dùng CTCVR.
- Expected orders/revenue/margin per impression trên holdout có nhãn trưởng thành.
- NDCG@K hoặc utility-based ranking metrics trên candidate sets có thể đánh giá hợp lệ.
- Segment analysis theo user, category, device, position và new/returning users.

Nếu dùng inverse propensity scoring, cần log xác suất exposure/action của logging policy và ghi rõ estimator, clipping và variance. Nếu không có propensities đáng tin cậy, không nên diễn giải offline replay như một ước lượng unbiased của hiệu quả online.

### 12.4. Online A/B test

Khi offline checks đạt yêu cầu, A/B test có thể đo tác động thật của ranking policy. Các metric thường gồm:

- Clicks/impression hoặc CTR.
- Orders/impression và purchase conversion.
- Revenue, gross margin hoặc contribution margin per impression/session.
- User retention, repeat visits hoặc long-term engagement.
- Guardrails: cancellation/refund, latency, diversity, inventory, complaints và policy constraints.

Phân nhóm ở đơn vị user hoặc session phù hợp để tránh cùng một user nhận cả hai rankers trong thời gian test. Xác định trước primary metric, guardrails, sample size/power và thời gian test; kiểm tra novelty effects và seasonality.

### 12.5. Theo dõi sau triển khai

- Calibration drift của CTR/CVR/CTCVR.
- Base rates và label delay theo ngày/tuần.
- Feature distribution và missingness.
- Task metrics theo segment và candidate source.
- Ranking utility, revenue và guardrails.
- Exposure policy changes và tỷ lệ traffic exploration.

Nếu conversion attribution hoặc candidate policy thay đổi, model có thể cần recalibration/retraining ngay cả khi backbone không thay đổi.

## 13. Quy trình xây dựng mô hình click-purchase đa nhiệm

1. **Định nghĩa business objective:** click, order, revenue, margin hay utility kết hợp.
2. **Chốt event semantics:** impression, click, purchase, attribution window, deduplication và maturity rule.
3. **Chọn xác suất mục tiêu:** CTR + conditional CVR/CTCVR hay purchase probability trực tiếp trên impression.
4. **Xây dataset point-in-time:** tránh leakage, xử lý censored labels, position và exposure.
5. **Lập baselines:** click-only, purchase-only và hai model độc lập.
6. **Huấn luyện shared-bottom MTL:** dùng task masks, weighted BCE và theo dõi từng task.
7. **Chẩn đoán conflict:** log gradient norms/cosine trên shared parameters và phân tích theo segment.
8. **Thử mitigation:** điều chỉnh loss weights, GradNorm/PCGrad, MMoE/PLE hoặc ESMM khi giả định phù hợp.
9. **Hiệu chỉnh xác suất:** fit calibrator riêng cho đúng target population.
10. **Xây ranking score:** chuyển xác suất thành expected utility theo giá trị kinh doanh.
11. **Đánh giá offline:** metrics task-specific, ranking metrics, calibration và counterfactual limitations.
12. **A/B test và monitor:** đo primary metric/guardrails và chuẩn bị rollback.

## 14. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Gọi CVR là purchase probability trên mọi impression | Diễn giải sai mẫu số | Ghi rõ \(P(P=1\mid C=1,x)\) hay \(P(P=1\mid x)\) |
| Nhân CTR hai lần | Underestimate purchase probability | Chỉ nhân CTR với CVR conditional-on-click |
| Chỉ huấn luyện CVR trên clicked data nhưng rank trên toàn bộ impressions mà bỏ qua selection bias | CVR có thể lệch khi dùng trong funnel ranking | Xem xét ESMM/entire-space modeling và đánh giá CTCVR |
| Gán purchase negative trước khi attribution window kết thúc | Label noise và bias | Dùng maturity window/mask/censoring |
| Dùng event purchase chưa deduplicate | Một order tạo nhiều positives | Deduplicate theo order/attribution rule |
| Chỉ tối ưu CTR | Ranker có thể ưu tiên clickbait | Đưa expected purchase value vào objective/ranking |
| Chỉ tối ưu CVR trên clicked samples | Bỏ qua khả năng tạo click và exposure funnel | Kết hợp CTR × CVR hoặc target phù hợp |
| Shared-bottom gây conflict nhưng không đo gradient | Negative transfer khó chẩn đoán | Log cosine/norm và so với model riêng |
| Dùng loss weights để sửa mọi vấn đề | Không xử lý được task representation conflict | Thử MMoE/PLE hoặc giảm chia sẻ khi cần |
| PCGrad trên toàn bộ parameters | Có thể làm sai gradient của task-specific heads | Project shared gradients; giữ head gradients riêng |
| Downsample negatives nhưng không calibrate | Xác suất lệch production prior | Điều chỉnh sampling prior và calibrate trên population thật |
| Bỏ position/candidate policy | Model học bias của ranker cũ | Ghi exposure context và đánh giá theo policy |
| So sánh AUC nhưng bỏ calibration | Expected-value ranking có thể sai | Theo dõi log loss, calibration và business utility |
| Offline replay không có propensity nhưng tuyên bố unbiased | Ước lượng hiệu quả online sai lệch | Nêu giới hạn hoặc dùng randomized traffic/propensity |
| Chỉ báo average metric | Regression ở segment hiếm bị che khuất | Báo per-segment metrics và guardrails |

## 15. Bài tập tự luyện

**Câu 1 — Xác suất.** Giải thích sự khác nhau giữa CTR, CVR và CTCVR. Viết quan hệ giữa ba đại lượng khi purchase là conversion sau click.

**Câu 2 — Tính CTCVR.** Một item có pCTR = 0,08 và pCVR = 0,10. Tính xác suất click rồi purchase trên mỗi impression.

**Câu 3 — Ranking.** Item A có pCTR = 0,15, pCVR = 0,04; item B có pCTR = 0,09, pCVR = 0,09. Nếu order value bằng nhau và mục tiêu là expected orders, item nào nên xếp cao hơn?

**Câu 4 — Label maturity.** Vì sao impression mới xảy ra hôm qua chưa nên được gán purchase label bằng 0 nếu attribution window là 7 ngày?

**Câu 5 — Selection bias.** Vì sao huấn luyện CVR chỉ trên clicked samples có thể tạo sample selection bias? ESMM dùng target nào để huấn luyện trên toàn bộ impression space?

**Câu 6 — Kiến trúc.** So sánh shared-bottom, MMoE và PLE về cách chia sẻ biểu diễn và trade-off.

**Câu 7 — Gradient conflict.** Nếu cosine similarity giữa click gradient và purchase gradient trên shared parameters thường âm, điều đó gợi ý gì? Nêu hai cách xử lý.

**Câu 8 — Loss weighting.** Vì sao không nên chỉ đặt hai task weights sao cho scalar losses bằng nhau?

**Câu 9 — Expected utility.** Nếu purchase head dự đoán trực tiếp \(P(P=1\mid impression)\), có cần nhân thêm pCTR không? Giải thích.

**Câu 10 — Đánh giá.** Đề xuất một protocol offline và online để so sánh click-only ranker với click-purchase MTL.

### Đáp án tự đối chiếu

1. CTR là \(P(C=1\mid x)\); CVR là \(P(P=1\mid C=1,x)\); CTCVR là \(P(C=1,P=1\mid x)\). Khi purchase xảy ra sau click theo cùng attribution rule, CTCVR = CTR × CVR.
2. \(0,08\times0,10=0,008\), tức 0,8% impression dẫn đến click rồi purchase.
3. A: \(0,15\times0,04=0,006\). B: \(0,09\times0,09=0,0081\). B có expected orders cao hơn.
4. Conversion có thể đến muộn trong cửa sổ quan sát. Chưa thấy purchase chưa có nghĩa purchase sẽ không xảy ra; gán negative sớm tạo censored-label noise.
5. Clicked samples được chọn bởi hành vi user và ranking policy, nên phân phối khác toàn bộ impressions. ESMM huấn luyện CTR trên impression labels và CTCVR product trên toàn bộ impression-level CTCVR labels.
6. Shared-bottom dùng một backbone chung; MMoE dùng experts chung với gate riêng theo task; PLE tách shared experts và task-specific experts qua nhiều tầng. Mức chia sẻ linh hoạt tăng dần nhưng compute/complexity cũng tăng.
7. Hai task có gradient xung đột cục bộ trên shared representation. Có thể thử PCGrad/GradNorm hoặc tách một phần shared layers bằng MMoE/PLE.
8. Loss scale không phản ánh trực tiếp gradient magnitude, tốc độ học hay business utility. Cần theo dõi gradient norms, task metrics và validation utility.
9. Không. Đây đã là xác suất purchase trên impression; nhân thêm CTR sẽ tính click lần thứ hai và làm xác suất bị giảm sai.
10. Dùng cùng logs, time split, attribution window và candidate set; so click-only, independent models và MTL trên CTR/CVR/CTCVR metrics, calibration, expected orders/revenue per impression và segment slices. Sau offline evaluation, chạy randomized A/B test với primary metric và guardrails được xác định trước.

## Ghi nhớ

- CTR là xác suất click trên impression; CVR thường là xác suất purchase có điều kiện sau click; CTCVR là xác suất click rồi purchase trên impression.
- Khi purchase thuộc funnel sau click, CTCVR = CTR × CVR. Không nhân CTR thêm lần nữa nếu purchase head đã dự đoán xác suất trên impression.
- Purchase labels cần attribution window, deduplication và maturity rule; mẫu chưa trưởng thành là censored/unknown, không phải negative.
- Shared-bottom là baseline MTL; MMoE và PLE cho phép chia sẻ có chọn lọc khi task representations khác nhau.
- ESMM huấn luyện CTR và CTCVR trên toàn bộ impression space, giúp giảm sample selection bias của clicked-only CVR training khi funnel assumptions đúng.
- Weighted multi-task loss cần mask nhãn hợp lệ và cân bằng task; scalar loss bằng nhau không bảo đảm gradient hoặc business impact cân bằng.
- Gradient cosine âm gợi ý conflict cục bộ; GradNorm, PCGrad và kiến trúc chia sẻ có chọn lọc là các hướng thử nghiệm.
- Ranking score nên phản ánh expected utility: pCTCVR nhân order value, cộng click reward chỉ khi click có utility riêng.
- Calibration của CTR, CVR và CTCVR phải được đo trên đúng population/denominator.
- Offline evaluation chịu exposure/policy bias; cần propensity hoặc randomized traffic phù hợp và xác nhận bằng A/B test với guardrails.

Dự đoán click và purchase đồng thời giúp ranker học cả engagement lẫn conversion funnel. Hiệu quả phụ thuộc vào định nghĩa target, chất lượng impression logs, kiến trúc chia sẻ, cách xử lý gradient conflict và việc chuyển xác suất thành expected business utility. Một mô hình đa nhiệm tốt cần cải thiện mục tiêu xếp hạng tổng thể mà vẫn giữ calibration và hiệu năng ổn định trên từng task trong **AI_DEEP_LEARNING**.
