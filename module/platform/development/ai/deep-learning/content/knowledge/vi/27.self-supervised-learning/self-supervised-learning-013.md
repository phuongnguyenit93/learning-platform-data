# Học tương phản từ nhật ký tương tác giữa người dùng và sản phẩm để huấn luyện mô hình truy hồi two-tower

Các hệ thống gợi ý và tìm kiếm sản phẩm thường phải chọn một tập ứng viên phù hợp từ hàng triệu sản phẩm trong thời gian ngắn. Nhật ký tương tác giữa người dùng và sản phẩm (interaction logs) cung cấp tín hiệu hành vi như xem, nhấp, thêm vào giỏ hoặc mua hàng. Dù phần lớn sự kiện không có nhãn đánh giá tường minh, chúng vẫn có thể được dùng để học biểu diễn: một người dùng và sản phẩm có tương tác tích cực nên có embedding gần nhau hơn các cặp không liên quan.

**Học tương phản (contrastive learning)** biến các cặp tương tác thành positive pairs và các sản phẩm được lấy mẫu thành negative candidates. Mô hình học sao cho user embedding gần item embedding tích cực, đồng thời cách xa những item âm trong cùng batch hoặc được lấy mẫu riêng. Kiến trúc **two-tower** có một tower mã hóa người dùng/ngữ cảnh và một tower mã hóa sản phẩm. Hai tower tạo vector trong cùng không gian, cho phép tính điểm tương đồng nhanh và tiền tính embedding sản phẩm để truy hồi bằng vector index.

Tuy nhiên, interaction log không phải ground truth hoàn hảo. Không nhấp không đồng nghĩa không thích; sản phẩm chưa được hiển thị không phải negative; một người dùng có thể quan tâm nhiều sản phẩm cùng lúc. Sampling sai, dữ liệu tương lai lọt vào train, popularity bias và false negatives có thể làm mô hình học lệch. Bài học này trình bày toàn bộ quy trình từ log đến huấn luyện contrastive two-tower và đánh giá retrieval.

Bài học thuộc chương **Học tự giám sát** của module **AI_DEEP_LEARNING**. Module tập trung thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm. Chủ đề này sử dụng hành vi tương tác như supervision tự nhiên để học embedding truy hồi sản phẩm.

Sau bài học, người học có thể:

1. Chuyển interaction logs thành positive pairs và training examples có thời điểm hợp lệ.
2. Thiết kế user tower, item tower và hàm similarity cho candidate retrieval.
3. Giải thích InfoNCE/in-batch softmax loss và temperature.
4. Chọn negative sampling strategy, nhận diện false negatives và popularity bias.
5. Xây dựng pipeline train/validation/test theo thời gian, tránh leakage.
6. Triển khai baseline two-tower bằng PyTorch.
7. Đánh giá Recall@K, NDCG@K, MRR và khả năng truy hồi trong điều kiện catalog thay đổi.

## 1. Bài toán truy hồi người dùng–sản phẩm

Giả sử hệ thống có tập người dùng \(U\) và tập sản phẩm \(I\). Tại một thời điểm \(t\), hệ thống cần tìm các sản phẩm phù hợp với người dùng \(u\):

\[
\operatorname{Retrieve}(u,t)\rightarrow
\{i_1,i_2,\ldots,i_K\}.
\]

Mục tiêu là đưa những sản phẩm có khả năng được người dùng quan tâm lên đầu danh sách. Truy hồi (retrieval) thường là tầng đầu trong hệ thống gợi ý nhiều tầng:

1. Candidate retrieval: lấy vài trăm/vài nghìn ứng viên từ catalog lớn.
2. Ranking: chấm điểm chi tiết hơn cho từng cặp user–item.
3. Re-ranking/business rules: áp dụng tồn kho, chính sách, đa dạng và giới hạn hiển thị.

Two-tower thường đảm nhiệm candidate retrieval vì điểm số được tính bằng dot product hoặc cosine similarity giữa hai embedding.

## 2. Interaction logs chứa những gì?

Một interaction event thường có các trường:

| Trường | Ví dụ | Vai trò |
|---|---|---|
| `user_id` | `u_104` | Người thực hiện hành vi |
| `item_id` | `p_982` | Sản phẩm liên quan |
| `event_type` | impression, click, cart, purchase | Loại tương tác |
| `event_time` | timestamp | Thời điểm sự kiện |
| `session_id` | `s_31` | Nhóm phiên |
| `position` | 1, 2, 3 | Vị trí hiển thị |
| `request_id` | `r_77` | Liên kết impression với phản hồi |
| `surface` | search, home, category | Ngữ cảnh hiển thị |
| `device/context` | mobile, region | Feature ngữ cảnh |

Không phải log nào cũng có đủ trường. Đặc biệt, log impression (sản phẩm đã thực sự được hiển thị) rất quan trọng để hiểu exposure. Nếu chỉ có click/purchase, ta biết positive event nhưng khó xác định sản phẩm nào đã được xem mà không tương tác.

### 2.1. Implicit feedback và explicit feedback

- **Explicit feedback:** rating, like/dislike hoặc câu trả lời trực tiếp của người dùng.
- **Implicit feedback:** click, dwell time, add-to-cart, purchase, save, skip hoặc view.

Implicit feedback phổ biến vì dễ thu thập ở quy mô lớn, nhưng ý nghĩa của nó không chắc chắn. Click có thể do tò mò hoặc click nhầm; không click có thể vì sản phẩm không xuất hiện trên màn hình.

### 2.2. Sự kiện không có cùng mức độ tích cực

Có thể xây một thứ tự tín hiệu khởi đầu:

| Event | Tín hiệu có thể dùng | Cần lưu ý |
|---|---|---|
| Impression | Exposure, không phải positive mặc định | Phải biết item thực sự được render |
| Click | Interest yếu/vừa | Bị ảnh hưởng bởi vị trí và thumbnail |
| Dwell/long view | Interest bổ sung | Cần định nghĩa ngưỡng và loại bỏ tab bỏ quên |
| Add to cart | Intent mạnh hơn | Có thể bị hủy |
| Purchase | Conversion mạnh | Bị ảnh hưởng giá, tồn kho, khuyến mãi |
| Return/refund | Negative/quality signal tiềm năng | Cần thời gian chờ đủ để quan sát |

Không nên mặc định một hệ số trọng số cố định phù hợp mọi sản phẩm. Có thể dùng event weights hoặc tách các task, rồi chọn trên validation theo mục tiêu kinh doanh.

## 3. Từ log thành positive pairs

Positive pair cơ bản là:

\[
(u,i^+),
\]

trong đó người dùng \(u\) đã có tương tác được xem là tích cực với sản phẩm \(i^+\). Mỗi event hợp lệ có thể tạo một pair, nhưng cần quyết định:

- Event nào được coi là positive?
- Có gộp nhiều event của cùng cặp user–item không?
- Có giới hạn số event theo user/session không?
- Có dùng recency decay để sự kiện gần đây có trọng số cao hơn không?
- Tương tác phải xảy ra trước thời điểm prediction nào?

Ví dụ, cùng một người dùng click một sản phẩm 10 lần trong một phiên không nhất thiết tương đương 10 positive examples độc lập. Có thể deduplicate theo `(user_id, item_id, session_id)` hoặc aggregate thành một event với count/dwell features.

### 3.1. Event weighting

Một objective có trọng số:

\[
\mathcal L=
\sum_{(u,i)\in\mathcal P}
w_{u,i}\,\ell(u,i),
\]

trong đó \(w_{u,i}\) có thể phụ thuộc event type, confidence, recency hoặc business value. Nếu purchase hiếm nhưng quan trọng, tăng trọng số purchase là một lựa chọn; cần theo dõi việc này có làm model bỏ qua các tín hiệu khám phá/engagement hay không.

### 3.2. Recency weighting

Có thể giảm trọng số event cũ:

\[
w_{\mathrm{time}}(\Delta t)=
\exp(-\Delta t/\tau),
\]

trong đó \(\Delta t\) là tuổi của event và \(\tau\) là time constant. Với sản phẩm có chu kỳ sống ngắn, recency quan trọng hơn; với sản phẩm bền hoặc sở thích ổn định, decay quá nhanh có thể làm mất tín hiệu dài hạn.

Đơn vị của \(\Delta t\) và \(\tau\) phải giống nhau (ví dụ cùng tính bằng giờ hoặc ngày).

## 4. Exposure và selection bias

Người dùng chỉ có thể click những sản phẩm được hệ thống hiển thị. Vì thế, interaction log phản ánh đồng thời:

- Sở thích tiềm ẩn của người dùng.
- Candidate/ranking policy trước đó.
- Vị trí hiển thị, giao diện và nội dung quảng bá.
- Tồn kho, giá, khuyến mãi và điều kiện phân phối.

Đây là **exposure bias** (thiên lệch do mức độ được hiển thị) và selection bias. Một sản phẩm không có click có thể chưa từng được nhìn thấy. Nếu biến mọi cặp không click thành negative, model có thể học lại policy cũ và củng cố popularity bias.

Khi có impression logs, có thể xây negative candidates từ sản phẩm đã hiển thị nhưng không nhận tín hiệu tích cực trong một cửa sổ quan sát đủ dài. Ngay cả vậy, non-click vẫn là weak negative; dwell time, viewport visibility và position cần được cân nhắc.

## 5. Kiến trúc two-tower

Two-tower gồm hai encoder riêng:

\[
z_u=f_\theta(\text{user/context}),
\qquad
z_i=g_\phi(\text{item}).
\]

Hai embedding có cùng chiều \(d\). Hàm điểm số đơn giản:

\[
s(u,i)=z_u^\top z_i.
\]

Có thể chuẩn hóa embedding và dùng cosine similarity:

\[
s(u,i)=
\frac{z_u^\top z_i}
{\|z_u\|_2\|z_i\|_2}.
\]

~~~mermaid
flowchart LR
    A["User ID + history + context"] --> B["User tower"]
    C["Item ID + metadata + content"] --> D["Item tower"]
    B --> E["User embedding"]
    D --> F["Item embedding"]
    E --> G["Dot product / cosine"]
    F --> G
    G --> H["Retrieval score"]
~~~

### 5.1. User tower

Feature đầu vào có thể gồm:

- User ID embedding.
- Lịch sử tương tác gần đây.
- Category/brand preferences.
- Region, locale hoặc device.
- Thời điểm và surface hiện tại.
- Aggregate behavior features được tính chỉ từ quá khứ.

User tower có thể là MLP, pooling trên history embeddings, GRU/Transformer encoder hoặc kết hợp nhiều nhánh.

### 5.2. Item tower

Feature có thể gồm:

- Item ID embedding.
- Category/brand embeddings.
- Text/title/description embedding.
- Image/audio representation.
- Price, availability và metadata.

Item tower thường được tính offline cho toàn catalog rồi lưu trong vector index. Vì vậy, feature của item cần ổn định và có thể tiền tính trước. Nếu item embedding phụ thuộc trực tiếp vào user-specific context, lợi thế precompute có thể mất.

### 5.3. Vì sao tách thành hai tower?

- Có thể tính trước item embeddings.
- Truy hồi bằng nearest-neighbor search.
- Dễ mở rộng đến catalog lớn.
- User và item có thể dùng feature encoder khác nhau.
- Có thể cập nhật user embedding theo session mà không tính lại toàn bộ item embeddings.

Hạn chế: dot product tách được user và item representations nhưng không mô hình hóa mọi tương tác chéo phức tạp. Ranking tầng sau có thể dùng cross features và deep interaction model.

## 6. Embedding space và similarity

Embedding user và item được học trong cùng không gian. Positive pairs có xu hướng có score cao, negative pairs score thấp. Nếu dùng dot product, vector norm cũng ảnh hưởng score:

\[
z_u^\top z_i=
\|z_u\|_2\|z_i\|_2\cos\theta.
\]

Mô hình có thể tăng norm thay vì chỉ học hướng. L2 normalization giới hạn norm bằng 1 và biến dot product thành cosine similarity. Không chuẩn hóa cũng có thể hữu ích khi norm mã hóa confidence/popularity; cần thử nghiệm.

### 6.1. Embedding dimension

Dimension \(d\) quá nhỏ có thể không đủ biểu diễn nhiều sở thích; quá lớn tăng memory, latency và nguy cơ overfit. Chọn qua retrieval metrics, index size và throughput.

### 6.2. Bias terms

Có thể thêm user/item bias:

\[
s(u,i)=z_u^\top z_i+b_u+b_i.
\]

Item bias có thể học popularity chung; user bias học xu hướng tương tác. Cần kiểm tra mô hình không chỉ xếp hạng sản phẩm phổ biến cho mọi user.

## 7. Contrastive learning: kéo gần positive, đẩy xa negative

Với mỗi user \(u\), ta có positive item \(i^+\) và một tập negative candidates:

\[
\mathcal N(u)=\{i_1^-,i_2^-,\ldots,i_M^-\}.
\]

Mục tiêu contrastive là score positive cao hơn score negative:

\[
s(u,i^+) > s(u,i^-).
\]

Một loss phổ biến là InfoNCE (noise-contrastive estimation dạng softmax):

\[
\mathcal L_u=
-\log
\frac{\exp(s(u,i^+)/\tau)}
{\exp(s(u,i^+)/\tau)+
\sum_{j=1}^{M}\exp(s(u,i_j^-)/\tau)},
\]

trong đó \(\tau>0\) là temperature. Loss giảm khi positive score lớn hơn các negative scores.

### 7.1. Temperature

Temperature điều chỉnh độ sắc của softmax:

- \(\tau\) nhỏ: phân phối tập trung hơn vào candidate có score cao nhất; gradient nhấn mạnh các negative khó.
- \(\tau\) lớn: phân phối mềm hơn; chênh lệch score được giảm tác động.

Temperature quá nhỏ có thể làm gradient tập trung vào false negatives hoặc gây training instability. Cần tune trên validation và có thể kết hợp L2 normalization.

### 7.2. Vì sao dùng log-softmax?

Softmax biến scores thành phân phối trên candidate set:

\[
p(i^+\mid u,\mathcal C)=
\frac{\exp(s(u,i^+)/\tau)}
{\sum_{j\in\mathcal C}\exp(s(u,j)/\tau)}.
\]

Cross-entropy tối đa hóa xác suất positive là candidate đúng trong tập \(\mathcal C\). Đây là mục tiêu phân biệt positive khỏi các negatives đã chọn, không trực tiếp ước lượng xác suất mua hàng tuyệt đối trong toàn catalog.

## 8. In-batch negatives

Một cách tiết kiệm là dùng các positive items của người dùng khác trong cùng batch làm negative candidates. Với batch \(B\):

\[
U=[u_1,\ldots,u_B],\qquad
I=[i_1^+,\ldots,i_B^+].
\]

Tính ma trận scores:

\[
S=\frac{Z_UZ_I^\top}{\tau}
\in\mathbb R^{B\times B}.
\]

Phần tử \(S_{a,b}\) là score user \(u_a\) với item positive của user \(u_b\). Nhãn đúng cho hàng \(a\) là cột \(a\), nên target labels là:

\[
y=[0,1,\ldots,B-1].
\]

Loss:

\[
\mathcal L_{\mathrm{inbatch}}=
\frac1B\sum_{a=1}^{B}
\operatorname{CE}(S_{a,:},a).
\]

Ưu điểm:

- Không cần một lần forward riêng cho từng negative item.
- Batch lớn cung cấp nhiều negatives.
- Tính toán ma trận bằng GEMM hiệu quả trên GPU.

Hạn chế: item positive của user khác không chắc là negative đối với user hiện tại. Một item có thể phù hợp với nhiều người dùng; nếu cùng batch chứa item mà user \(u_a\) cũng thích, nó trở thành false negative.

### 8.1. Duplicate items và multi-positive

Nếu cùng một item xuất hiện nhiều lần trong batch, loss diagonal đơn giản có thể coi bản sao ở cột khác là negative. Một số giải pháp:

- Deduplicate positive items trong batch.
- Mask các cặp duplicate khỏi denominator.
- Dùng multi-positive contrastive loss, cho phép nhiều cột đúng trên mỗi hàng.
- Group các interaction của cùng user/item theo batch policy.

Không nên âm thầm coi mọi cặp ngoài đường chéo là negative nếu dữ liệu có nhiều tương tác lặp hoặc item phổ biến.

### 8.2. Symmetric contrastive loss

Có thể huấn luyện cả hai chiều:

- User truy hồi item: \(Z_UZ_I^\top\).
- Item truy hồi user: \(Z_IZ_U^\top\).

\[
\mathcal L=
\frac12\left(
\operatorname{CE}(S,y)+
\operatorname{CE}(S^\top,y)
\right).
\]

Loss hai chiều có thể cải thiện alignment của hai embedding spaces, nhưng không bắt buộc cho mọi recommender retrieval task. Cần xác định chiều nào phù hợp với cách serving thực tế.

## 9. Negative sampling

Negative sampling quyết định mô hình học phân biệt positive với loại ứng viên nào. Một số chiến lược:

| Chiến lược | Cách lấy negative | Ưu điểm | Rủi ro |
|---|---|---|---|
| Uniform | Lấy ngẫu nhiên từ catalog | Đơn giản, dễ triển khai | Quá dễ, nhiều item không có exposure |
| Popularity-based | Lấy theo phân phối popularity | Negative thường có chất lượng/độ phổ biến tương đương hơn | Tăng bias về item phổ biến |
| In-batch | Dùng positive item của mẫu khác | Rẻ, tận dụng batch | False negatives |
| Impression-based | Item đã hiển thị nhưng không tương tác | Có exposure evidence | Non-click vẫn không chắc là dislike |
| Hard negative | Item có score cao nhưng không phải positive | Tăng độ khó và chất lượng ranking | Dễ lấy nhầm item thực sự phù hợp |
| Temporal negative | Item có mặt trong catalog tại thời điểm đó nhưng không có positive | Phù hợp lịch sử thời gian | Cần log/catalog snapshot chính xác |

### 9.1. Uniform negative sampling

Lấy item đều từ tập candidate hợp lệ:

\[
i^-\sim\operatorname{Uniform}(I_t).
\]

Không nên lấy từ toàn bộ item IDs nếu một số item chưa được phát hành hoặc không khả dụng tại thời điểm interaction. Candidate universe phải phản ánh catalog tại thời điểm đó.

### 9.2. Popularity-based sampling

Có thể sample theo:

\[
q(i)\propto(\operatorname{pop}(i)+\epsilon)^\alpha,
\]

với \(0\le\alpha\le1\). \(\alpha=0\) gần uniform; \(\alpha=1\) tỷ lệ theo popularity. Đây là cách kiểm soát độ khó và phân phối negative.

Sampling theo popularity không tự động loại bỏ popularity bias. Cần phân tích kết quả theo popularity buckets và xem mô hình có bỏ qua long-tail items không.

### 9.3. Impression-based negatives

Nếu log có impression, có thể chọn item đã được render nhưng không click trong thời gian quan sát. Nên loại:

- Impression chưa đủ thời gian để người dùng phản hồi.
- Item không thực sự vào viewport nếu có visibility data.
- Item hết hàng hoặc giá thay đổi bất thường.
- Event bị mất do tracking lỗi.

Impression non-click vẫn là weak negative; không gán nhãn dislike chắc chắn.

### 9.4. Hard negative mining

Hard negatives là item có score cao theo model hiện tại nhưng không phải positive. Chúng buộc mô hình phân biệt các ứng viên gần nhau.

Quy trình:

1. Dùng checkpoint hiện tại truy hồi top candidates.
2. Loại positive items và các item đã biết người dùng quan tâm.
3. Chọn một phần candidates còn lại làm hard negatives.
4. Huấn luyện vòng tiếp theo.

Nếu hard negative được chọn từ item mà user chưa từng thấy, nó có thể là unlabeled positive. Dùng quá nhiều hard negatives dễ làm model quá tự tin hoặc giảm recall.

## 10. False negatives và multi-interest users

Một negative candidate chỉ là “không quan sát thấy positive”, không nhất thiết là “user không thích”. False negative xuất hiện khi item bị đánh dấu negative nhưng thực ra phù hợp hoặc được quan tâm.

Nguyên nhân:

- User đã mua item ở một kênh khác không được log.
- User tương tác với item trong tương lai.
- Item là một lựa chọn thay thế cùng nhu cầu.
- User có nhiều sở thích và batch chứa item thuộc một sở thích khác.
- Log bị thiếu event hoặc tracking.

Giảm false negatives:

- Mask các item user đã tương tác tích cực trong cửa sổ lịch sử.
- Dùng multi-positive loss.
- Loại item cùng session/intent khỏi negative pool.
- Hạn chế hard negatives quá giống positive.
- Dùng confidence weights thay vì nhãn 0/1 cứng.

Một người dùng có thể quan tâm nhiều nhóm sản phẩm cùng lúc. Single-vector user embedding có thể làm trung bình nhiều sở thích; có thể thử history encoder, multi-interest embeddings hoặc session-specific user tower.

## 11. Bias và chất lượng dữ liệu

### 11.1. Position bias

Item ở vị trí đầu thường có xác suất được click cao hơn chỉ vì dễ nhìn thấy. Nếu không kiểm soát position, model có thể học tương tác của vị trí thay vì sở thích.

Giải pháp có thể gồm:

- Ghi impression và position.
- So sánh trong cùng position/surface.
- Dùng propensity weighting khi có propensity đáng tin cậy.
- Thu thập exploration traffic để tăng coverage.

### 11.2. Popularity bias

Item phổ biến có nhiều interaction và thường xuất hiện làm positive. Model có thể ưu tiên item đã phổ biến, khiến long-tail ít được khám phá.

Theo dõi Recall/NDCG theo popularity buckets, catalog coverage, diversity và novelty. Không chỉ nhìn aggregate Recall@K.

### 11.3. Feedback loop

Model chọn item để hiển thị; những item được hiển thị tạo thêm interaction; các interaction lại được dùng để train model. Đây là feedback loop. Nếu không có exploration hoặc logging đủ, model có thể củng cố những lựa chọn trước đó và giảm đa dạng.

## 12. Tạo training examples theo thời gian

Một training example cần có thời điểm prediction \(t\):

\[
(\text{user history}_{<t},\text{context}_t,
\text{positive item}_t).
\]

User features chỉ được tính từ thông tin có sẵn trước hoặc tại thời điểm prediction. Ví dụ:

- Recent clicks trước \(t\).
- Category counts trong 30 ngày trước \(t\).
- Last interaction time trước \(t\).
- Device/region của request tại \(t\).

Không dùng tổng số purchase trong toàn bộ dataset nếu một phần xảy ra sau \(t\). Đây là temporal leakage.

### 12.1. Temporal train/validation/test split

Ví dụ:

- Train: interaction đến hết tháng 8.
- Validation: tháng 9.
- Test: tháng 10.

Mốc thực tế phụ thuộc chu kỳ sản phẩm và lượng dữ liệu. Nếu cần đánh giá user mới, tách thêm users chưa xuất hiện trong train. Nếu cần đánh giá item mới, kiểm tra catalog cold-start riêng.

### 12.2. Catalog snapshot

Một item chỉ có thể là candidate nếu đã được phát hành và khả dụng tại thời điểm \(t\). Khi đánh giá test tháng 10, không cho model truy hồi item chỉ được tạo sau tháng 10. Cần lưu catalog snapshot hoặc availability intervals.

### 12.3. History cutoff

Với mỗi request tại \(t\), history phải được cắt trước \(t\). Không để chính positive event mục tiêu xuất hiện trong history encoder. Với nhiều event cùng timestamp, cần quy tắc tie-break hoặc xử lý theo session.

## 13. User history encoder

User tower có thể chỉ dùng ID embedding, nhưng lịch sử tương tác thường mang thông tin phong phú hơn:

\[
H_u=(i_1,i_2,\ldots,i_L).
\]

Các cách mã hóa:

- Mean/sum pooling item embeddings.
- Recency-weighted pooling.
- GRU/LSTM sequence encoder.
- Transformer history encoder.
- Attention pooling theo candidate context (có thể làm serving phức tạp hơn).

Ví dụ recency-weighted pooling:

\[
z_u=
\frac{\sum_{j=1}^{L}w_j e(i_j)}
{\sum_{j=1}^{L}w_j},
\qquad
w_j=\exp(-\Delta t_j/\tau).
\]

History cần giới hạn chiều dài, loại event không phù hợp và xử lý người dùng không có history. User ID embedding có thể bổ sung cho history encoder nhưng không thay thế cold-start features.

## 14. Cold-start users và items

### 14.1. New user

Người dùng mới không có history. User tower có thể dùng context (region, device, entry source), popular/trending priors hoặc default embedding. Cần đánh giá riêng nhóm new users.

### 14.2. New item

Item mới chưa có interaction. Item tower có thể dùng category, title/description, image, brand, price và metadata. Nếu chỉ dùng item ID embedding, item mới không có vector đã học.

### 14.3. Hybrid item tower

Kết hợp ID embedding và content features:

\[
z_i=g_\phi(e_{\mathrm{id}}(i),
e_{\mathrm{category}}(i),e_{\mathrm{text}}(i),\ldots).
\]

ID embedding học collaborative signal; content embeddings hỗ trợ generalization tới item ít tương tác hoặc mới. Cần bảo đảm content metadata có sẵn tại thời điểm item được đưa vào catalog.

## 15. Huấn luyện two-tower bằng InfoNCE

Trong mỗi batch có \(B\) positive pairs:

\[
\mathcal B=\{(u_1,i_1^+),\ldots,(u_B,i_B^+)\}.
\]

Tính user embeddings \(Z_U\in\mathbb R^{B\times d}\), item embeddings \(Z_I\in\mathbb R^{B\times d}\). Logits:

\[
S=\frac{Z_UZ_I^\top}{\tau}.
\]

Phần tử \(S_{a,b}\) là score user \(u_a\) với positive item của user \(u_b\). Với mỗi hàng \(a\), cột \(a\) là positive; các cột khác được dùng làm in-batch negatives. Labels là `[0, 1, ..., B-1]`.

\[
\mathcal L_{\mathrm{inbatch}}=
\frac1B\sum_{a=1}^{B}
\operatorname{CE}(S_{a,:},a).
\]

### 15.1. PyTorch model tối giản

Ví dụ sau dùng user ID và item ID embeddings. Trong hệ thống thực tế, thay hoặc bổ sung chúng bằng feature encoders, history encoder và content features.

~~~python
import torch
from torch import nn
import torch.nn.functional as F

class TwoTower(nn.Module):
    def __init__(self, num_users, num_items, embedding_dim=64):
        super().__init__()
        self.user_embedding = nn.Embedding(num_users, embedding_dim)
        self.item_embedding = nn.Embedding(num_items, embedding_dim)

    def encode_user(self, user_ids):
        return F.normalize(
            self.user_embedding(user_ids), p=2, dim=-1
        )

    def encode_item(self, item_ids):
        return F.normalize(
            self.item_embedding(item_ids), p=2, dim=-1
        )

    def forward(self, user_ids, item_ids, temperature=0.07):
        user_vectors = self.encode_user(user_ids)
        item_vectors = self.encode_item(item_ids)
        logits = user_vectors @ item_vectors.T
        return logits / temperature
~~~

L2 normalization làm dot product thành cosine similarity. Temperature là hyperparameter; `0.07` chỉ là giá trị minh họa, không phải mặc định tối ưu cho mọi dataset.

### 15.2. In-batch contrastive loss

~~~python
import torch
import torch.nn.functional as F

def in_batch_contrastive_loss(
    model, user_ids, positive_item_ids, temperature=0.07
):
    # Baseline này giả định mỗi user và positive item chỉ xuất hiện
    # một lần trong batch; batch sampler phải bảo đảm điều kiện đó.
    if torch.unique(user_ids).numel() != user_ids.numel():
        raise ValueError("Batch cần user IDs duy nhất")
    if torch.unique(positive_item_ids).numel() != positive_item_ids.numel():
        raise ValueError("Batch cần positive item IDs duy nhất")

    logits = model(
        user_ids,
        positive_item_ids,
        temperature=temperature,
    )
    labels = torch.arange(
        user_ids.size(0), device=user_ids.device
    )
    return F.cross_entropy(logits, labels)
~~~

Kiểm tra uniqueness tránh trường hợp cùng một item positive bị xem là negative ở cột khác. Tuy nhiên, nó chưa giải quyết mọi false negatives: một item khác trong batch vẫn có thể là item phù hợp với user hiện tại dù chưa xuất hiện trong positive pair của batch.

### 15.3. Training loop

~~~python
import torch

device = torch.device(
    "cuda" if torch.cuda.is_available() else "cpu"
)
model = TwoTower(
    num_users=num_users,
    num_items=num_items,
    embedding_dim=64,
).to(device)
optimizer = torch.optim.AdamW(
    model.parameters(),
    lr=1e-3,
    weight_decay=1e-5,
)

for user_ids, positive_item_ids in train_loader:
    user_ids = user_ids.to(device)
    positive_item_ids = positive_item_ids.to(device)

    model.train()
    optimizer.zero_grad(set_to_none=True)
    loss = in_batch_contrastive_loss(
        model, user_ids, positive_item_ids,
        temperature=0.07,
    )
    loss.backward()
    optimizer.step()
~~~

`train_loader` cần dùng batch sampler tạo unique users và unique positive items trong batch. Với interaction logs thật, sampler thường cần lọc duplicate pairs và áp dụng positive-history mask. Không shuffle qua ranh giới thời gian nếu mỗi example có feature được tính tại một timestamp cụ thể.

## 16. Multi-positive contrastive loss

Một user có thể có nhiều positive items trong batch. Khi đó, chỉ cột diagonal là positive sẽ coi các positive khác là negative. Có thể tạo positive mask \(P_{a,b}\):

\[
P_{a,b}=
\begin{cases}
1,&(u_a,i_b)\text{ là positive đã biết},\\
0,&\text{ngược lại}.
\end{cases}
\]

Một dạng multi-positive objective:

\[
\mathcal L_a=
-\log
\frac{\sum_{b:P_{a,b}=1}\exp(S_{a,b})}
{\sum_{b\in\mathcal C_a}\exp(S_{a,b})}.
\]

Trong đó \(\mathcal C_a\) là tập candidates hợp lệ sau khi loại các cặp bị mask. Có thể thêm weights cho positive pairs nếu các event có confidence khác nhau.

### 16.1. Mask known positives

Nếu biết user \(u_a\) đã tương tác tích cực với nhiều item, có thể mask các item đó khỏi negative denominator hoặc đưa vào positive numerator. Quyết định phụ thuộc task:

- Nếu mục tiêu là tìm bất kỳ item phù hợp nào, multi-positive thường tự nhiên hơn.
- Nếu mục tiêu là dự đoán next item, các item xảy ra sau target time không được đưa vào history hoặc positive set của example đó.
- Nếu các positive thuộc các intent khác nhau, có thể cần session/intent-specific representation.

## 17. Explicit negatives và pairwise ranking

Ngoài InfoNCE, có thể dùng pairwise logistic loss:

\[
\mathcal L_{\mathrm{pair}}=
\log\left(1+\exp\left(-(s(u,i^+)-s(u,i^-))\right)\right).
\]

Hoặc Bayesian Personalized Ranking (BPR):

\[
\mathcal L_{\mathrm{BPR}}=
-\log\sigma(s(u,i^+)-s(u,i^-)).
\]

Mỗi positive pair đi cùng một hoặc nhiều negative items. Pairwise loss trực tiếp tối ưu thứ tự positive > negative, trong khi InfoNCE phân loại positive trong một candidate set. Cả hai đều phụ thuộc chất lượng negative sampling.

## 18. Regularization và ổn định embedding

Các kỹ thuật thường dùng:

- L2 normalization cho embeddings.
- Weight decay trên tower parameters.
- Dropout ở feature MLP/history encoder.
- Gradient clipping khi history encoder sâu hoặc batch nhỏ.
- Embedding norm monitoring.
- Temperature tuning.
- Early stopping theo retrieval validation metrics.

Kiểm tra embedding norms, score distributions và số lượng item có embedding gần như trùng nhau. Nếu tất cả embeddings co cụm, mô hình có thể bị representation collapse; nếu norm tăng mạnh trong dot-product model, scores có thể bị chi phối bởi vector magnitude.

## 19. Batch construction và sampling thực tế

Batch size lớn tăng số in-batch negatives, nhưng cũng tăng nguy cơ false negatives và memory. Batch sampler nên cân nhắc:

- Giảm duplicate users/items.
- Giữ đa dạng category/popularity.
- Không trộn các event tương lai vào feature context.
- Giữ các positive có timestamp hợp lệ.
- Tránh batch bị chi phối bởi một vài user hoạt động quá nhiều.

Có thể sample tối đa một event cho mỗi user trong batch hoặc sample một positive theo user/session. Với multi-positive training, giữ nhiều positives nhưng dùng positive masks.

### 19.1. Popularity correction

Khi negatives được lấy từ phân phối \(q(i)\), objective học phân biệt theo sampling distribution đó. Nếu muốn điều chỉnh sampling bias, có thể áp dụng logit adjustment hoặc importance weighting dựa trên \(q(i)\), nhưng công thức phải khớp mục tiêu xác suất và cách lấy mẫu thực tế.

Không trừ \(\log q(i)\) một cách máy móc. Cần xác định liệu muốn tối ưu retrieval theo catalog uniform, exposure distribution hay phân phối tương tác; mỗi mục tiêu có thể cần correction khác nhau.

## 20. Offline evaluation cho retrieval

Sau khi train, cần đánh giá liệu positive item có được truy hồi trong top \(K\) hay không. Với mỗi test request \(u\), có:

- User context/history tại thời điểm request.
- Candidate catalog hợp lệ tại thời điểm đó.
- Một hoặc nhiều ground-truth relevant items trong cửa sổ target.

Model tính score cho candidates và xếp hạng giảm dần.

### 20.1. Recall@K

Với một relevant item:

\[
\operatorname{Recall@K}(u)=
\mathbb 1[i^+\in\operatorname{TopK}(u)].
\]

Với nhiều relevant items \(R_u\):

\[
\operatorname{Recall@K}(u)=
\frac{|R_u\cap\operatorname{TopK}(u)|}{|R_u|}.
\]

Recall@K đo tỷ lệ relevant items được tìm thấy trong top K. Đây thường là metric quan trọng ở retrieval stage vì ranking stage chỉ có thể sắp xếp các ứng viên đã được retrieval trả về.

### 20.2. Hit Rate@K

Hit Rate@K bằng 1 nếu top K có ít nhất một relevant item:

\[
\operatorname{HR@K}(u)=
\mathbb 1[|R_u\cap\operatorname{TopK}(u)|>0].
\]

Khác với Recall@K, Hit Rate không tăng thêm khi tìm thấy nhiều relevant items trong cùng top K.

### 20.3. NDCG@K

NDCG tính vị trí của relevant items:

\[
\operatorname{DCG@K}(u)=
\sum_{r=1}^{K}
\frac{2^{rel_r}-1}{\log_2(r+1)},
\]

\[
\operatorname{NDCG@K}(u)=
\frac{\operatorname{DCG@K}(u)}
{\operatorname{IDCG@K}(u)}.
\]

`rel_r` là relevance của item ở rank \(r\); IDCG là DCG tối ưu nếu sắp đúng thứ tự. Với binary relevance, item đúng ở rank cao đóng góp nhiều hơn item ở rank thấp.

### 20.4. Mean Reciprocal Rank (MRR)

Nếu chỉ quan tâm relevant item đầu tiên:

\[
\operatorname{RR}(u)=
\frac{1}{\operatorname{rank}_u(i^+)}.
\]

MRR là trung bình reciprocal rank trên các requests. Nếu không có relevant item trong candidate set/top cutoff, reciprocal rank được tính bằng 0 theo protocol.

### 20.5. Coverage và diversity

Ngoài relevance metrics, nên đo:

- Catalog coverage: tỷ lệ catalog items được truy hồi ít nhất một lần.
- Long-tail coverage: mức độ truy hồi item ít phổ biến.
- Intra-list diversity: mức đa dạng giữa các item trong top K.
- Novelty: mức độ ít phổ biến của items được đề xuất.

Tối ưu Recall@K đơn thuần có thể làm hệ thống thiên về sản phẩm phổ biến.

## 21. Candidate set và sampled evaluation

Một lỗi thường gặp là đánh giá positive item cùng một số lượng nhỏ random negatives thay vì toàn bộ catalog. Cách này rẻ nhưng có thể làm metric cao hơn đáng kể so với retrieval thực tế.

Nếu candidate set gồm 1 positive và 100 random negatives, bài toán dễ hơn nhiều so với xếp hạng trên 1 triệu item. Kết quả sampled Recall@K phụ thuộc:

- Số lượng negatives.
- Phân phối negative sampling.
- Có loại bỏ item đã tương tác hay không.
- Candidate catalog snapshot.
- Cách tính metric khi user có nhiều positives.

Khi không thể đánh giá full catalog, phải ghi rõ sampled protocol và tránh so sánh trực tiếp với kết quả dùng candidate set khác.

### 21.1. Full-catalog retrieval

Với item embeddings đã tiền tính:

\[
S_u=Z_I z_u,
\]

trong đó \(Z_I\in\mathbb R^{|I|\times d}\). Sort score để lấy top K. Với catalog lớn, không cần materialize toàn bộ scores; dùng approximate nearest neighbor (ANN) index để truy hồi nhanh.

### 21.2. Exclude known positives

Trong next-item evaluation, thường loại các items user đã tương tác trước target time khỏi candidate set, tùy mục tiêu. Không loại positive target hoặc items mà task cho phép tái tương tác. Protocol phải nêu rõ vì các cách lọc khác nhau tạo metrics khác nhau.

## 22. Retrieval và ranking là hai mục tiêu khác nhau

Two-tower được tối ưu để đưa relevant items vào candidate set. Ranking model có thể nhận thêm:

- User-item cross features.
- Giá, khuyến mãi, tồn kho và vị trí.
- Session context chi tiết.
- Interaction features phức tạp.

Retrieval ưu tiên tốc độ và recall; ranking tối ưu thứ tự chi tiết trên tập ứng viên nhỏ. Không nên đánh giá two-tower chỉ bằng NDCG của toàn bộ hệ thống cuối nếu không tách được đóng góp của retrieval.

## 23. Approximate nearest neighbor (ANN) và serving

Sau huấn luyện:

1. Chạy item tower cho toàn bộ catalog items hợp lệ.
2. Chuẩn hóa embeddings giống lúc train.
3. Xây vector index (ví dụ HNSW, IVF hoặc các ANN indexes phù hợp).
4. Tại request, chạy user tower để tạo \(z_u\).
5. Query top K nearest item vectors.
6. Lọc item không còn khả dụng và áp business constraints.
7. Gửi candidates sang ranking stage.

### 23.1. Exact search và ANN

- Exact search trả kết quả chính xác theo embedding similarity nhưng tốn chi phí khi catalog lớn.
- ANN đánh đổi một phần recall để giảm latency và tài nguyên.

Cần đo ANN Recall@K so với exact nearest neighbors, latency p50/p95, throughput, memory và thời gian index build/update.

Đây là kiểm tra chất lượng ANN retrieval trong không gian embedding, tách biệt với Recall@K theo ground-truth relevance.

### 23.2. Item embedding freshness

Item metadata, giá, tồn kho và nội dung có thể thay đổi. Cần xác định:

- Khi nào tính lại item embeddings.
- Khi nào cập nhật vector index.
- Cách xử lý item mới/xóa/hết hàng.
- Model version nào tương thích với index version.

Không query user embedding của model mới trên item index cũ nếu hai embedding spaces không tương thích. Model và index cần được version hóa đồng bộ.

### 23.3. User embedding freshness

User embedding có thể được tính tại request từ history gần nhất hoặc cache theo session. Cần cân bằng freshness và latency. Nếu cache, invalidation/update policy phải phản ánh event mới.

## 24. Monitoring sau triển khai

Theo dõi:

- Retrieval Recall@K trên tập audit có nhãn.
- Candidate count và tỷ lệ item bị filter.
- Phân bố user/item embedding norms.
- Score distribution và top item popularity.
- Catalog coverage, long-tail coverage và diversity.
- Tỷ lệ cold-start users/items.
- ANN latency, index freshness và query failure.
- Tỷ lệ event logging/impression logging bị thiếu.

Offline metrics có thể tốt nhưng online performance không tăng do exposure bias, UX, inventory, pricing hoặc ranking stage. Cần online A/B test có guardrails khi đủ điều kiện.

## 25. A/B testing và counterfactual evaluation

Khi triển khai candidate retrieval mới, A/B test phân ngẫu nhiên traffic vào control và treatment theo đơn vị phù hợp (user/session), sau đó đo engagement/conversion và guardrail metrics. Cần kiểm soát interference giữa users, sample ratio mismatch và thời lượng thử nghiệm.

Nếu chưa thể chạy A/B test, có thể dùng replay evaluation hoặc inverse propensity scoring khi logging policy và exposure propensities đủ tin cậy. Counterfactual estimates phụ thuộc overlap/positivity: nếu một item gần như không bao giờ được hiển thị, dữ liệu cũ không đủ để ước lượng đáng tin hiệu quả của item đó.

Không diễn giải offline Recall@K như bằng chứng chắc chắn rằng doanh thu hoặc satisfaction sẽ tăng.

## 26. Các lỗi thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Coi mọi non-click là negative | Học nhầm exposure thành dislike | Dùng impression/visibility và weak-negative policy |
| Dùng event tương lai trong history | Temporal leakage | Cắt history tại prediction timestamp |
| In-batch duplicate items | Positive của mẫu khác bị xem là negative | Deduplicate hoặc multi-positive mask |
| Quá nhiều hard negatives | False negatives, giảm recall | Audit hard negatives và mix easy/hard |
| Chỉ dùng item ID embedding | Không xử lý tốt cold-start items | Bổ sung content/category features |
| Chỉ dùng user ID | New users không có embedding phù hợp | Dùng context/history features |
| Sampling negatives ngoài catalog snapshot | Negative không khả dụng tại thời điểm đó | Dùng time-aware candidate universe |
| Train/test random split theo event | User/item future signals lọt vào train | Temporal split và group policy |
| Tính feature aggregates trên toàn dataset | Leakage | Point-in-time feature generation |
| Đánh giá với ít random negatives | Metric lạc quan | Full catalog hoặc ghi rõ sampled protocol |
| Dùng dot product mà bỏ qua vector norms | Popularity/norm dominance | Monitor norms, thử L2 normalization |
| Chỉ tối ưu Recall@K | Long-tail/coverage có thể suy giảm | Báo coverage, diversity và subgroup metrics |
| Item index không đồng bộ model | Scores không còn cùng embedding space | Version model và index cùng nhau |
| Dùng ANN mà không đo recall loss | Candidate retrieval mất relevant items | So ANN với exact search |
| Đồng nhất retrieval với ranking | Không đo đúng vai trò two-tower | Đánh giá recall tầng retrieval riêng |
| Suy diễn online lift từ offline metrics | Kết luận kinh doanh thiếu căn cứ | A/B test và guardrails |

## 27. Quy trình xây dựng two-tower retrieval

1. **Định nghĩa use case:** truy hồi cho homepage, search, related items hay next-item recommendation.
2. **Audit logs:** event coverage, impression visibility, timestamp, duplicates và tracking quality.
3. **Chọn positive policy:** event types, aggregation, recency và confidence weights.
4. **Định nghĩa candidate universe:** catalog availability theo timestamp.
5. **Xây negatives:** in-batch, impression-based, popularity, uniform hoặc hard negatives.
6. **Tạo point-in-time features:** user history/context và item metadata chỉ dùng thông tin hợp lệ.
7. **Chia dữ liệu:** temporal train/validation/test, group split khi cần.
8. **Xây baseline:** ID-only two-tower và popularity baseline.
9. **Huấn luyện:** InfoNCE/BPR, temperature, batch sampling và regularization.
10. **Đánh giá retrieval:** Recall@K, NDCG@K, MRR, coverage và subgroup metrics.
11. **Kiểm tra candidate generation:** full catalog hoặc sampled protocol rõ ràng.
12. **Triển khai:** precompute item vectors, ANN index, user tower serving và filters.
13. **Monitoring:** freshness, latency, embedding drift, catalog coverage và online outcomes.
14. **Cải tiến:** hard negative mining, multi-interest, content features hoặc debiasing theo kết quả phân tích.

## 28. Ví dụ user tower có history pooling

ID-only baseline dễ triển khai nhưng không xử lý tốt người dùng mới hoặc sở thích thay đổi theo thời gian. Có thể mở rộng user tower bằng history item embeddings và context features.

~~~python
import torch
from torch import nn
import torch.nn.functional as F

class HistoryUserTower(nn.Module):
    def __init__(
        self,
        num_users,
        num_items,
        embedding_dim=64,
        context_dim=8,
    ):
        super().__init__()
        self.user_embedding = nn.Embedding(num_users, embedding_dim)
        self.history_item_embedding = nn.Embedding(
            num_items, embedding_dim, padding_idx=0
        )
        self.context_projection = nn.Linear(
            context_dim, embedding_dim
        )
        self.mlp = nn.Sequential(
            nn.Linear(embedding_dim * 3, embedding_dim),
            nn.ReLU(),
            nn.Linear(embedding_dim, embedding_dim),
        )

    def forward(
        self, user_ids, history_item_ids,
        history_mask, context_features
    ):
        user_vec = self.user_embedding(user_ids)
        history_vecs = self.history_item_embedding(
            history_item_ids
        )
        mask = history_mask.unsqueeze(-1).to(history_vecs.dtype)
        history_sum = (history_vecs * mask).sum(dim=1)
        history_count = mask.sum(dim=1).clamp_min(1.0)
        history_mean = history_sum / history_count

        context_vec = torch.relu(
            self.context_projection(context_features)
        )
        combined = torch.cat(
            [user_vec, history_mean, context_vec], dim=-1
        )
        return F.normalize(self.mlp(combined), p=2, dim=-1)
~~~

`history_item_ids` có shape `[B,L]`; `history_mask` có shape `[B,L]`, bằng 1 ở vị trí event hợp lệ và 0 ở padding. `context_features` có shape `[B,context_dim]` và phải được point-in-time feature generation. `padding_idx=0` là quy ước dành riêng ID 0 cho PAD; mapping ID thật phải bắt đầu từ 1.

Mean pooling không giữ thứ tự và có thể làm mờ nhiều intent. Có thể thay bằng GRU/Transformer history encoder, recency-weighted pooling hoặc multi-interest representation. Khi dùng shared item embedding cho history và item tower, cần nhất quán mapping và kiểm tra cách cập nhật embedding.

## 29. Ví dụ item tower kết hợp metadata

~~~python
import torch
from torch import nn
import torch.nn.functional as F

class MetadataItemTower(nn.Module):
    def __init__(
        self,
        num_items,
        num_categories,
        embedding_dim=64,
        numeric_dim=4,
    ):
        super().__init__()
        self.item_embedding = nn.Embedding(num_items, embedding_dim)
        self.category_embedding = nn.Embedding(
            num_categories, embedding_dim
        )
        self.numeric_projection = nn.Linear(
            numeric_dim, embedding_dim
        )
        self.mlp = nn.Sequential(
            nn.Linear(embedding_dim * 3, embedding_dim),
            nn.ReLU(),
            nn.Linear(embedding_dim, embedding_dim),
        )

    def forward(self, item_ids, category_ids, numeric_features):
        item_vec = self.item_embedding(item_ids)
        category_vec = self.category_embedding(category_ids)
        numeric_vec = torch.relu(
            self.numeric_projection(numeric_features)
        )
        combined = torch.cat(
            [item_vec, category_vec, numeric_vec], dim=-1
        )
        return F.normalize(self.mlp(combined), p=2, dim=-1)
~~~

`numeric_features` phải được chuẩn hóa bằng thống kê train và chỉ gồm metadata có sẵn tại thời điểm item được phát hành/được truy hồi. Giá hoặc tồn kho thay đổi theo thời gian có thể cần snapshot feature thay vì metadata hiện tại.

## 30. Tạo pair dataset từ interaction events

Một quy trình tạo pair có thể mô tả bằng pseudo-code:

~~~python
def build_positive_pairs(events, allowed_events, cutoff):
    # events đã decode và sắp theo event_time.
    pairs = []
    for event in events:
        if event["event_time"] >= cutoff:
            continue
        if event["event_type"] not in allowed_events:
            continue
        if not event["user_id"] or not event["item_id"]:
            continue
        pairs.append({
            "user_id": event["user_id"],
            "item_id": event["item_id"],
            "event_time": event["event_time"],
            "event_type": event["event_type"],
            "session_id": event.get("session_id"),
        })
    return pairs
~~~

Đoạn mã minh họa bộ lọc cơ bản; pipeline production cần thêm deduplication, event validity, catalog availability, bot/fraud filtering, consent/retention policy và point-in-time feature joins. `cutoff` phải là timestamp của split hoặc prediction example, không phải một giá trị được chọn sau khi nhìn test outcomes.

### 30.1. Gộp repeated interactions

Cùng cặp user-item có thể xuất hiện nhiều lần. Có thể:

- Giữ event-level pairs nếu muốn học recency/session behavior.
- Gộp theo user-item trong một cửa sổ thời gian.
- Gộp theo user-item-session để tránh một session hoạt động mạnh chi phối.
- Dùng event counts/dwell summary làm confidence weights.

Quy tắc gộp phải được áp dụng nhất quán và không dùng các event sau prediction time để tạo feature cho example cũ.

## 31. Ví dụ tính Recall@K

Giả sử user có relevant items:

\[
R_u=\{i_2,i_5,i_9\}.
\]

Model trả top-5:

\[
\operatorname{Top5}(u)=
[i_1,i_5,i_3,i_9,i_7].
\]

Hai trong ba relevant items xuất hiện:

\[
\operatorname{Recall@5}(u)=\frac23\approx0.667.
\]

Hit Rate@5 bằng 1 vì tìm thấy ít nhất một relevant item. Thứ tự \(i_5\) ở rank 2 và \(i_9\) ở rank 4 sẽ được phản ánh trong NDCG/MRR.

### 31.1. Hàm Recall@K đơn giản

~~~python
def recall_at_k(recommended_ids, relevant_ids, k):
    relevant = set(relevant_ids)
    if not relevant:
        return None
    top_k = set(recommended_ids[:k])
    return len(top_k & relevant) / len(relevant)
~~~

Trong offline evaluation, cần định nghĩa `relevant_ids` theo cửa sổ target, loại trừ hay giữ repeat purchases, và candidate catalog snapshot. Không lấy positives tương lai làm history features.

## 32. Bài tập thực hành

### Bài A — Xác định positive và negative

Một user trong một session có các sự kiện:

- 09:00: impression sản phẩm A ở vị trí 1.
- 09:01: click A.
- 09:03: impression B ở vị trí 4.
- 09:04: không có click B.
- 09:07: add-to-cart A.
- 09:10: purchase A.

1. Những cặp nào có thể tạo positive?
2. B có thể dùng làm negative không? Nêu điều kiện.
3. Vì sao không nên tạo 3 positive độc lập từ click, cart và purchase A mà không cân nhắc aggregation?

### Bài B — In-batch logits

Batch có 3 positive pairs: \((u_0,i_4)\), \((u_1,i_7)\), \((u_2,i_9)\). Ma trận dot product trước temperature là:

\[
S=
\begin{bmatrix}
0.8&0.1&0.2\\
0.2&0.7&0.3\\
0.1&0.4&0.9
\end{bmatrix}.
\]

1. Positive index của từng hàng là gì?
2. Với temperature \(\tau=0.5\), logits là ma trận nào?
3. Vì sao phần tử ngoài đường chéo được coi là negative trong baseline?

### Bài C — False negatives

Một batch có positive pairs \((u_1,i_A)\) và \((u_2,i_B)\). Nhật ký lịch sử cho biết \(u_1\) từng mua \(i_B\) tuần trước.

1. Vì sao \(i_B\) là false negative đối với \(u_1\)?
2. Nêu hai cách xử lý.
3. Nếu task là next-item prediction, cần xác định history cutoff thế nào?

### Bài D — Temporal leakage

Một request xảy ra lúc 10:00 ngày 15/10. Feature `user_purchase_count_30d` được tính từ toàn bộ tháng 10.

1. Vì sao feature này bị leakage?
2. Cửa sổ tính feature đúng phải kết thúc lúc nào?
3. Item được phát hành ngày 20/10 có được làm candidate cho request này không?

### Bài E — Chọn negative sampling

Một catalog có 1 triệu items, nhưng impression logs chỉ lưu 2 tuần gần nhất. Model đang bỏ lỡ sản phẩm long-tail.

1. So sánh uniform và popularity-based negatives.
2. Vì sao impression negatives không thể đại diện đầy đủ catalog?
3. Đề xuất một thí nghiệm để kiểm tra ảnh hưởng negative sampling đến long-tail Recall@K.

### Bài F — Retrieval metrics

Relevant items của user là \(\{A,B,C\}\). Top-5 model trả `[X, B, Y, C, Z]`.

1. Recall@5 là bao nhiêu?
2. Hit Rate@5 là bao nhiêu?
3. Vì sao NDCG@5 có thêm thông tin so với Recall@5?

### Bài G — Cold start

Một sản phẩm mới vừa được thêm vào catalog, chưa có interaction. Item tower hiện chỉ dùng `item_id` embedding.

1. Vì sao item mới không có representation tốt?
2. Những content features nào có thể bổ sung?
3. Cần thay đổi quy trình item embedding/index thế nào?

### Bài H — Đánh giá toàn catalog

Offline benchmark có 1 positive và 100 random negatives cho mỗi user. Model đạt Recall@10 cao.

1. Vì sao chưa thể kết luận retrieval tốt trên catalog 1 triệu items?
2. Cần báo rõ những yếu tố nào của sampled protocol?
3. Nêu hai cách đánh giá gần serving hơn.

## 33. Tự đối chiếu

**Bài A:** Click A, add-to-cart A và purchase A đều là positive signals có thể dùng; có thể gộp thành một user-item-session pair với event strength/weight hoặc giữ event-level theo mục tiêu. B chỉ là weak negative nếu impression được render/nhìn thấy, đã có đủ thời gian phản hồi, không có click/purchase muộn và không có tracking failure; non-click không chứng minh dislike. Ba event A trong cùng session tương quan, không phải ba quan sát độc lập.

**Bài B:** Positive indices `[0,1,2]`. Chia toàn ma trận cho 0.5:

\[
\frac{S}{0.5}=
\begin{bmatrix}
1.6&0.2&0.4\\
0.4&1.4&0.6\\
0.2&0.8&1.8
\end{bmatrix}.
\]

Baseline coi item positive của user khác là negative vì mỗi hàng chỉ có một positive diagonal được cung cấp. Đây là giả định sampling, không phải sự thật về sở thích; cần mask known positives/duplicates khi có thông tin.

**Bài C:** \(u_1\) đã mua \(i_B\), nên coi \(i_B\) là negative sẽ mâu thuẫn với positive history. Có thể mask \(i_B\) khỏi negative set hoặc dùng multi-positive objective. Với next-item task, history phải chỉ chứa events trước prediction timestamp; không dùng event mục tiêu hoặc tương lai.

**Bài D:** Feature tổng tháng chứa purchases sau 10:00 ngày 15/10. Cần tính từ dữ liệu trong khoảng 30 ngày kết thúc ngay trước thời điểm request (theo timezone/cutoff quy định). Item phát hành 20/10 không thể là candidate ngày 15/10.

**Bài E:** Uniform phủ đều catalog nhưng có thể tạo negatives rất dễ; popularity-based tạo ứng viên phổ biến khó hơn nhưng có thể củng cố bias. Impression logs hai tuần không phủ đầy đủ catalog hoặc lịch sử exposure cũ; chúng chỉ phản ánh policy/traffic gần đây. Có thể train cùng split với uniform, popularity và mixture negatives; so Recall@K theo popularity buckets, catalog coverage và overall metrics.

**Bài F:** Hai trong ba relevant items nằm trong top 5, nên Recall@5 \(=2/3\approx0.667\). Hit Rate@5 \(=1\). NDCG@5 xét vị trí B ở rank 2 và C ở rank 4, nên phân biệt chất lượng thứ tự.

**Bài G:** ID embedding mới chưa được cập nhật bằng interaction nên có thể là vector ngẫu nhiên/chưa học. Bổ sung category, brand, title/text, image, price và metadata có sẵn khi phát hành. Recompute item tower embeddings cho item mới rồi cập nhật ANN index; giữ model/index versions tương thích.

**Bài H:** 100 negatives làm candidate task dễ hơn nhiều so với 1 triệu items và kết quả phụ thuộc phân phối negatives. Cần báo số negatives, sampling distribution, catalog snapshot, filtering policy, positives per user và metric definition. Đánh giá full-catalog exact search trên tập nhỏ hơn hoặc ANN retrieval trên catalog snapshot giống serving, rồi đo ANN recall/latency.

## 34. Ghi nhớ

- Interaction logs là implicit feedback chịu ảnh hưởng exposure, vị trí, policy và tracking; non-click không tự động là dislike.
- Positive pairs cần có event policy, timestamp, aggregation và confidence rõ ràng.
- Two-tower mã hóa user/context và item thành embeddings cùng không gian; dot product/cosine giúp truy hồi nhanh.
- InfoNCE tối đa hóa xác suất positive trong candidate set; temperature điều chỉnh độ sắc của softmax.
- In-batch negatives rẻ nhưng có thể tạo false negatives khi user có nhiều sở thích hoặc batch chứa item trùng.
- Negative sampling (uniform, popularity, impression, hard) định hình mục tiêu học; phải audit false negatives và bias.
- Point-in-time features, temporal split và catalog snapshots giúp tránh leakage.
- Recall@K/NDCG@K/MRR đánh giá retrieval; sampled metrics phụ thuộc candidate protocol.
- Item vectors cần tiền tính và đồng bộ với model version; ANN cần đo recall-latency trade-off.
- Offline metrics không bảo đảm online lift; cần monitoring và A/B testing phù hợp.

Contrastive two-tower biến hành vi tương tác thành biểu diễn user–item có thể truy hồi hiệu quả. Chất lượng không chỉ đến từ kiến trúc hoặc loss mà còn phụ thuộc cách định nghĩa positive, candidate universe, negative sampling và protocol đánh giá. Khi xử lý đúng exposure bias, false negatives và thời gian phát sinh dữ liệu, embedding retrieval mới phản ánh tốt hơn sở thích và nhu cầu tại thời điểm hệ thống đưa ra đề xuất.
