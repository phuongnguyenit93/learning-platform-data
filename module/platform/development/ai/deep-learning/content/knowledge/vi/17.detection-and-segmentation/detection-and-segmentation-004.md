# So sánh phương pháp anchor-based, anchor-free và matching theo tập

Object detection cần xác định **có đối tượng nào trong ảnh, đối tượng thuộc lớp nào và hộp giới hạn (bounding box) nằm ở đâu**. Một detector không chỉ học cách phân loại vùng ảnh; nó còn phải ghép dự đoán với các đối tượng ground truth để tạo mục tiêu huấn luyện. Cách biểu diễn ứng viên và cách gán dự đoán cho đối tượng là hai quyết định quan trọng của kiến trúc.

Ba họ phương pháp thường được so sánh là:

- **Anchor-based:** tạo trước các hộp tham chiếu (anchor boxes) với nhiều tỷ lệ và kích thước; mạng dự đoán lớp và hiệu chỉnh hộp từ từng anchor.
- **Anchor-free:** dự đoán đối tượng từ vị trí, điểm trung tâm, keypoint hoặc các điểm trên feature map mà không cần tập anchor boxes định trước.
- **Matching theo tập (set-based prediction):** tạo một tập dự đoán có số phần tử giới hạn, thường qua object queries; trong huấn luyện, dùng phép ghép một-một giữa tập dự đoán và tập ground truth, phổ biến là Hungarian matching.

Ba họ này khác nhau về cách biểu diễn ứng viên, quy tắc gán mục tiêu và xử lý dự đoán trùng. Chúng không phải lúc nào cũng là ba nhóm hoàn toàn loại trừ nhau: một detector anchor-free vẫn cần assignment để tạo target cho các vị trí dày đặc; một detector set-based cũng không dùng anchor boxes truyền thống nhưng có cơ chế matching toàn cục một-một riêng.

Bài học thuộc chương **Phát hiện và phân đoạn** của module **AI_DEEP_LEARNING**. Module tập trung thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm. Trọng tâm bài này là object detection trên ảnh và cách các chiến lược gán mục tiêu ảnh hưởng đến huấn luyện, suy luận và đánh giá.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích anchor, anchor matching, box regression và positive/negative assignment.
2. Mô tả cách detector anchor-free gán điểm hoặc vị trí feature map vào ground truth.
3. Giải thích set prediction, object queries và Hungarian one-to-one matching.
4. Tính IoU và đọc một ví dụ gán anchor/điểm/query vào đối tượng.
5. So sánh loss, NMS, duplicate predictions và chi phí huấn luyện/suy luận.
6. Phân biệt dynamic dense assignment với bipartite set matching.
7. Thiết kế thí nghiệm so sánh công bằng giữa các họ detector.
8. Chọn phương pháp phù hợp với mật độ đối tượng, kích thước vật thể, latency và điều kiện dữ liệu.

## 1. Bài toán detection và các thành phần chung

Một ảnh đầu vào được ký hiệu \(\mathbf x\). Ground truth thường là tập gồm \(M\) đối tượng:

\[
\mathcal G=\{(c_j,\mathbf b_j)\}_{j=1}^{M},
\]

trong đó \(c_j\) là nhãn lớp và \(\mathbf b_j=(x_1,y_1,x_2,y_2)\) là bounding box theo quy ước tọa độ đã chọn.

Detector tạo ra một tập dự đoán:

\[
\hat{\mathcal Y}
=\{(s_i,\hat c_i,\hat{\mathbf b}_i)\}_{i=1}^{N},
\]

với score \(s_i\), lớp dự đoán \(\hat c_i\), hộp dự đoán \(\hat{\mathbf b}_i\). Số ứng viên \(N\) có thể rất lớn ở detector dense; detector set-based thường giới hạn số queries/dự đoán tối đa.

Một detector thường có các thành phần:

1. **Backbone:** trích xuất feature từ ảnh.
2. **Neck / feature pyramid:** kết hợp đặc trưng nhiều độ phân giải, ví dụ FPN.
3. **Detection head:** dự đoán class/objectness và box.
4. **Label assignment:** xác định dự đoán nào chịu trách nhiệm cho ground truth nào khi huấn luyện.
5. **Loss:** đo sai số phân loại, objectness, vị trí và đôi khi các mục tiêu phụ.
6. **Post-processing:** lọc score, loại dự đoán trùng hoặc chuyển đổi kết quả sang định dạng đầu ra.

Khác biệt quan trọng giữa ba họ nằm ở **cách tạo ứng viên và quy tắc ghép ứng viên với ground truth**.

## 2. Anchor-based: dự đoán từ hộp tham chiếu

Anchor-based detector đặt các hộp tham chiếu tại các vị trí trên feature map. Mỗi vị trí có thể có nhiều anchor với kích thước và aspect ratio khác nhau.

Ví dụ tại một vị trí, mô hình có thể có các anchor:

- vuông nhỏ;
- vuông lớn;
- rộng và thấp;
- hẹp và cao.

Mạng dự đoán class/objectness và các độ lệch để biến anchor thành hộp dự đoán cuối cùng.

### 2.1. Anchor boxes và feature pyramid

Giả sử feature map có kích thước \(H_f\times W_f\), mỗi vị trí tạo \(A\) anchor. Số anchor ở feature map đó là:

\[
N_{\mathrm{anchor}}=H_fW_fA.
\]

Nếu có nhiều feature level, tổng số anchor là:

\[
N_{\mathrm{anchor,total}}
=\sum_{\ell}H_\ell W_\ell A_\ell.
\]

Anchor ở feature map có stride nhỏ thường phù hợp vật thể nhỏ hơn; anchor ở feature map stride lớn thường bao phủ vùng ảnh rộng hơn. FPN cho phép detector dự đoán trên nhiều độ phân giải để xử lý vật thể nhiều kích thước.

Anchor design phụ thuộc dataset. Nếu phần lớn vật thể có tỷ lệ rất dài hoặc rất nhỏ, tập anchor mặc định có thể không khớp tốt. Một số detector dùng anchor clustering hoặc thiết kế tỷ lệ theo thống kê box train.

### 2.2. Gán anchor với ground truth

Một quy tắc phổ biến là tính IoU giữa mỗi anchor và mỗi ground-truth box:

\[
\boxed{
IoU(A,G)=\frac{|A\cap G|}{|A\cup G|}.
}
\]

Sau đó phân loại anchor:

- **Positive:** IoU với một ground truth đủ cao.
- **Negative:** IoU với mọi ground truth thấp.
- **Ignore:** vùng trung gian, không đóng góp loss phân loại theo quy tắc đã chọn.

Ví dụ minh họa có thể dùng positive threshold 0.5 và negative threshold 0.4:

- IoU \(\ge 0.5\): positive.
- IoU \(<0.4\): negative.
- \(0.4\le IoU<0.5\): ignore.

Các threshold trên chỉ là ví dụ. Detector thực tế có thể dùng quy tắc khác, như low-quality match để bảo đảm mỗi ground truth có ít nhất một positive, hoặc assigner động dựa trên chất lượng dự đoán.

Nếu nhiều anchor khớp cùng một ground truth, nhiều anchor có thể trở thành positive. Đây là một khác biệt quan trọng so với set matching một-một.

### 2.3. Mã hóa box regression

Anchor-based detector thường dự đoán độ lệch tương đối từ anchor \(A=(x_a,y_a,w_a,h_a)\) đến ground truth \(G=(x_g,y_g,w_g,h_g)\):

\[
t_x=\frac{x_g-x_a}{w_a},\qquad
t_y=\frac{y_g-y_a}{h_a},
\]

\[
t_w=\log\frac{w_g}{w_a},\qquad
t_h=\log\frac{h_g}{h_a}.
\]

Mạng dự đoán \((\hat t_x,\hat t_y,\hat t_w,\hat t_h)\), sau đó giải mã thành hộp:

\[
\hat x=\hat t_xw_a+x_a,\qquad
\hat y=\hat t_yh_a+y_a,
\]

\[
\hat w=e^{\hat t_w}w_a,\qquad
\hat h=e^{\hat t_h}h_a.
\]

Tâm và kích thước sau đó được chuyển thành tọa độ góc hộp. Cách mã hóa cụ thể có thể khác giữa các implementation; cần ghi rõ tọa độ tâm/góc, normalization và weighting của regression target.

### 2.4. Loss thường gặp

Một anchor-based detector có thể dùng:

\[
L=L_{\mathrm{cls}}+\lambda_{\mathrm{box}}L_{\mathrm{box}}
+\lambda_{\mathrm{obj}}L_{\mathrm{obj}}.
\]

Không phải mọi detector đều có đủ ba hạng:

- RPN thường có objectness loss và box regression loss.
- RetinaNet dùng classification loss dạng focal loss và box regression loss.
- Faster R-CNN có loss ở proposal stage và detection head.
- SSD có classification và localization loss trên các default boxes.

Vì số anchor âm thường lớn hơn nhiều positive, mất cân bằng positive/negative là vấn đề quan trọng. Sampling, hard negative mining hoặc focal loss có thể giúp điều chỉnh đóng góp của các ứng viên dễ.

### 2.5. Ví dụ gán anchor bằng IoU

Ground truth là:

\[
G=[0,0,100,100].
\]

Xét hai anchor:

\[
A_1=[10,10,90,90],\qquad
A_2=[25,0,75,100].
\]

Với \(A_1\), diện tích giao là \(80\times80=6400\), diện tích hợp là \(10000\), nên:

\[
IoU(A_1,G)=0.64.
\]

Với \(A_2\), diện tích giao là \(50\times100=5000\), diện tích hợp là \(10000\), nên:

\[
IoU(A_2,G)=0.50.
\]

Nếu positive threshold là 0.5, cả hai anchor đều là positive theo quy tắc này. Một anchor thứ ba nằm xa ground truth và có IoU bằng 0 có thể là negative nếu negative threshold cho phép. Ví dụ cho thấy một ground truth có thể nhận nhiều anchor positive.

### 2.6. Ưu và nhược điểm

**Ưu điểm:**

- Cơ chế candidate và regression target rõ ràng.
- Có thể tận dụng prior về kích thước/aspect ratio của vật thể.
- Nhiều kiến trúc và recipe đã được nghiên cứu rộng rãi.
- Có thể kết hợp với two-stage proposal và các feature pyramid.

**Hạn chế:**

- Số anchor lớn, tạo nhiều negative candidate.
- Kết quả phụ thuộc anchor scales, ratios, strides và assignment thresholds.
- Anchor không phù hợp phân phối box có thể làm assignment khó.
- Nhiều ứng viên dương có thể dự đoán trùng một vật thể, thường cần NMS hoặc cơ chế hậu xử lý.
- Cần cân bằng loss và sampling khi positive/negative rất lệch.

## 3. Anchor-free: dự đoán từ vị trí, tâm hoặc keypoint

Anchor-free detector không tạo tập anchor boxes với kích thước/aspect ratio định trước. Thay vào đó, nó dự đoán từ các vị trí trên feature map, điểm trung tâm hoặc keypoints.

Có nhiều thiết kế anchor-free; không nên hiểu anchor-free là một thuật toán duy nhất.

### 3.1. Dense point-based prediction

Một họ phương pháp gán mỗi vị trí \((x,y)\) trên feature map vào một đối tượng nếu điểm đó nằm trong vùng ground truth và thỏa các điều kiện assignment khác.

Ví dụ FCOS dự đoán tại mỗi vị trí:

- class score;
- khoảng cách từ điểm đến bốn cạnh hộp;
- centerness score.

Với ground-truth box \((x_0,y_0,x_1,y_1)\), tại vị trí \((x,y)\) bên trong box:

\[
l=x-x_0,\quad t=y-y_0,\quad
r=x_1-x,\quad b=y_1-y.
\]

Mô hình hồi quy \((l,t,r,b)\), từ đó giải mã lại box:

\[
\hat x_0=x-\hat l,\quad
\hat y_0=y-\hat t,\quad
\hat x_1=x+\hat r,\quad
\hat y_1=y+\hat b.
\]

Không cần anchor width/height/aspect ratio định trước. Tuy nhiên, vẫn có các quy tắc gán vị trí vào đối tượng, ví dụ điểm phải nằm trong box, center sampling, giới hạn regression range theo feature level hoặc xử lý khi nhiều box cùng chứa một điểm.

### 3.2. Centerness

Trong FCOS, centerness có thể giảm trọng số của các điểm nằm gần biên hộp. Một công thức thường dùng là:

\[
\boxed{
c^*=
\sqrt{
\frac{\min(l,r)}{\max(l,r)}
\cdot
\frac{\min(t,b)}{\max(t,b)}
}.
}
\]

Giá trị gần 1 khi điểm gần trung tâm theo cả hai trục, và giảm về 0 khi điểm gần cạnh. Centerness là target phụ hỗ trợ xếp hạng dự đoán; nó không phải xác suất lớp và cũng không phải anchor.

### 3.3. Center/keypoint-based prediction

Một họ anchor-free khác dự đoán heatmap trung tâm hoặc keypoint:

- CenterNet biểu diễn đối tượng bằng center keypoint và dự đoán kích thước/offset.
- Một số detector dự đoán các điểm đại diện hoặc góc hộp.
- Các detector anchor-free hiện đại có thể dùng dense head với objectness/classification và box regression.

Trong heatmap center-based, vị trí gần tâm ground truth được gán target cao; vùng xung quanh có thể dùng Gaussian target để tạo tín hiệu mềm. Một local maximum được giải mã thành candidate object, kết hợp với kích thước và offset.

### 3.4. Assignment trong anchor-free vẫn rất quan trọng

Không dùng anchor boxes không có nghĩa không cần matching/assignment. Dense anchor-free detector vẫn phải xác định:

- Vị trí nào là positive?
- Vị trí nào là background/negative?
- Khi một điểm nằm trong nhiều ground-truth boxes thì gán cho box nào?
- Feature level nào chịu trách nhiệm cho vật thể lớn/nhỏ?
- Vị trí gần tâm hay toàn bộ vùng box được dùng làm positive?
- Các target classification, centerness và box regression được tính ra sao?

Một số phương pháp dùng quy tắc hình học cố định; một số dùng dynamic assignment dựa trên prediction quality hoặc cost. Cần tách **anchor-free representation** khỏi **assignment algorithm**: đây là hai lựa chọn liên quan nhưng không đồng nghĩa.

### 3.5. Ưu và nhược điểm

**Ưu điểm:**

- Không phải thiết kế anchor scales và aspect ratios thủ công.
- Cấu hình head có thể đơn giản hơn.
- Assignment dựa trên vị trí/center có thể phù hợp với nhiều phân phối box.
- Dễ kết hợp với feature pyramid và nhiều kiểu regression target.

**Hạn chế:**

- Dense locations vẫn có thể tạo rất nhiều candidate.
- Quy tắc chọn positive, center sampling và scale range ảnh hưởng mạnh đến chất lượng.
- Nhiều đối tượng chồng lấn có thể làm assignment phức tạp.
- Dự đoán trùng vẫn có thể xuất hiện; nhiều detector anchor-free vẫn dùng NMS.
- Không tự động nhanh hơn hoặc chính xác hơn anchor-based; cần benchmark trên cùng điều kiện.

## 4. Matching theo tập: set prediction và one-to-one assignment

Set-based detector như DETR xem detection là dự đoán một **tập đối tượng có thứ tự không quan trọng**. Mô hình có một số lượng hữu hạn object queries. Mỗi query tạo một dự đoán lớp và hộp; một số query có thể dự đoán “no object”.

Thay vì tạo hàng nghìn anchor/point candidate rồi loại trùng bằng NMS, detector set-based học để tạo các dự đoán riêng biệt. Trong huấn luyện, cần ghép tập dự đoán với tập ground truth bằng một phép matching một-một.

### 4.1. Object queries

Một Transformer detector điển hình có:

1. Backbone tạo feature map.
2. Transformer encoder xử lý feature.
3. Decoder nhận tập object queries.
4. Mỗi query tạo một class distribution và bounding box.

Nếu có \(Q\) queries, mô hình tạo tối đa \(Q\) dự đoán cho một ảnh. Khi số ground truth \(M\le Q\), một số query được ghép với đối tượng; những query còn lại được gán nhãn no-object.

Object query không phải anchor box. Nó là embedding học được hoặc trạng thái query được decoder cập nhật; vị trí hộp cuối cùng được dự đoán từ query.

### 4.2. Hungarian matching

Gọi dự đoán là:

\[
\hat{\mathcal Y}=\{\hat y_i\}_{i=1}^{Q}
\]

và ground truth:

\[
\mathcal G=\{y_j\}_{j=1}^{M}.
\]

Tìm phép ghép một-một \(\sigma\) tối thiểu hóa tổng cost:

\[
\boxed{
\sigma^*
=\arg\min_{\sigma}
\sum_{j=1}^{M}
\mathcal C(\hat y_{\sigma(j)},y_j).
}
\]

Một matching cost phổ biến kết hợp:

\[
\mathcal C(\hat y_i,y_j)
=
\lambda_{\mathrm{cls}}\mathcal C_{\mathrm{cls}}
+\lambda_{L1}\|\hat{\mathbf b}_i-\mathbf b_j\|_1
+\lambda_{\mathrm{giou}}(1-GIoU(\hat{\mathbf b}_i,\mathbf b_j)).
\]

Trong đó:

- \(\mathcal C_{\mathrm{cls}}\): cost liên quan score lớp ground truth.
- L1: khoảng cách tọa độ box đã chuẩn hóa.
- GIoU: cost hình học xem xét cả trường hợp hai box không giao nhau.
- Các hệ số \(\lambda\): trọng số cân bằng.

Một số implementation dùng \(-p_i(c_j)\), một số dùng \(-\log p_i(c_j)\) hoặc biến thể khác. Cần xem đúng công thức trong implementation được so sánh.

Hungarian algorithm tìm matching có tổng cost nhỏ nhất toàn cục dưới ràng buộc một-một. Vì vậy, mỗi ground truth được ghép tối đa một prediction và mỗi prediction chỉ ghép tối đa một ground truth.

### 4.3. Loss sau matching

Sau khi tìm \(\sigma^*\), loss thường gồm:

- Classification loss cho query được ghép vào lớp đối tượng.
- No-object/background classification loss cho query không được ghép.
- Box L1 loss cho các cặp được ghép.
- GIoU loss cho các cặp được ghép.

Có thể viết tổng quát:

\[
L=L_{\mathrm{class}}+
\lambda_{L1}L_{L1}+
\lambda_{\mathrm{giou}}L_{\mathrm{giou}}.
\]

Các query no-object thường được giảm trọng số hoặc xử lý bằng class weighting để tránh số query không khớp lấn át loss. Matching được tính trong quá trình huấn luyện; khi inference, mô hình xuất class/box từ queries và thường không cần Hungarian matching với ground truth vì ground truth không có sẵn.

### 4.4. Vì sao set-based detector thường không cần NMS?

One-to-one matching tạo mục tiêu huấn luyện khuyến khích mỗi query dự đoán một đối tượng riêng biệt, thay vì nhiều candidate cùng nhận positive assignment cho một vật thể. Nhờ đó, một số detector set-based có thể bỏ NMS trong inference.

Điều này không có nghĩa mọi kiến trúc set-based luôn tuyệt đối không có dự đoán trùng hoặc không cần bất kỳ post-processing nào. Chất lượng phụ thuộc training, số queries, matching, loss và decoder. Một số biến thể hoặc pipeline vẫn dùng bước lọc bổ sung theo mục tiêu triển khai.

### 4.5. Ưu và nhược điểm

**Ưu điểm:**

- Matching một-một có mục tiêu rõ ràng, giảm việc nhiều dự đoán cùng chịu trách nhiệm cho một object.
- Không cần anchor boxes định trước.
- Có thể tạo pipeline inference đơn giản hơn khi không cần NMS.
- Tập queries tạo cách nhìn thống nhất về detection như set prediction.

**Hạn chế:**

- Hungarian matching và Transformer có chi phí tính toán/bộ nhớ.
- Một số kiến trúc DETR ban đầu hội tụ chậm và cần training schedule dài.
- Số queries giới hạn số object tối đa mô hình có thể biểu diễn trong một ảnh.
- Đối tượng rất nhỏ hoặc dày đặc có thể khó nếu feature resolution/queries chưa phù hợp.
- Chất lượng phụ thuộc thiết kế decoder, positional information, matching cost và loss.

Các biến thể như Deformable DETR và những cải tiến query/denoising đã giải quyết một số hạn chế về hội tụ và vật thể nhỏ, nhưng không nên gộp tất cả thành một cấu hình duy nhất khi so sánh.

## 5. Phân biệt dense assignment và set matching

Cụm “matching” được dùng trong nhiều detector, nhưng không phải mọi assignment đều là Hungarian matching.

| Đặc điểm | Anchor-based | Anchor-free dense | Set-based prediction |
|---|---|---|---|
| Candidate | Anchor boxes tại vị trí feature map | Điểm/vị trí, center hoặc keypoint | Object queries |
| Target assignment | IoU/threshold hoặc dynamic assigner | Inside-box/center/range hoặc dynamic assigner | Bipartite one-to-one matching |
| Một ground truth có thể gán nhiều candidate? | Thường có | Thường có | Mỗi ground truth ghép một prediction trong matching chính |
| Background/no-object | Negative anchors | Negative locations | Queries không ghép nhận no-object |
| Box representation | Delta từ anchor hoặc biến thể | Khoảng cách từ điểm, center-size hoặc keypoint | Box trực tiếp từ query |
| Duplicate handling | Thường NMS | Thường NMS, tùy detector | Matching một-một giúp giảm trùng; thường không cần NMS trong DETR-style inference |
| Candidate count | Dense, thường rất lớn | Dense, thường rất lớn | Hữu hạn theo số queries |
| Chi phí nổi bật | Anchor generation, dense head, NMS | Dense head, assignment, NMS tùy phương pháp | Transformer, matching trong train, query count |

### 5.1. Dynamic assignment không đồng nghĩa set prediction

Một số detector dense dùng dynamic top-k, task-aligned assignment hoặc cost-based assignment. Chúng có thể chọn số positive thay đổi theo từng ground truth, nhưng vẫn hoạt động trên tập anchor/point candidate dày đặc.

Điểm phân biệt chính:

- **Dense assignment:** một ground truth có thể gán cho nhiều vị trí/anchor; assignment thường được thực hiện riêng cho từng candidate dựa trên IoU, cost hoặc quy tắc hình học.
- **Set matching:** tìm phép ghép một-một trên toàn tập prediction và ground truth theo tổng cost.

Không nên gọi mọi thuật toán dùng IoU/cost là Hungarian matching. Thuật toán matching theo tập có ràng buộc một-một toàn cục.

### 5.2. Ví dụ trực giác với hai đối tượng

Giả sử ảnh có hai ground truth \(G_1,G_2\), và detector dense tạo 6 candidate.

Một anchor-based hoặc dense anchor-free assigner có thể gán:

- candidate 1, 2, 3 vào \(G_1\);
- candidate 4, 5 vào \(G_2\);
- candidate 6 là negative.

Nhiều candidate cùng học dự đoán một object. Khi inference, NMS có thể giữ candidate score cao nhất trong nhóm trùng.

Với set-based có 6 queries, Hungarian matching có thể ghép:

- query 2 với \(G_1\);
- query 5 với \(G_2\);
- query 1, 3, 4, 6 nhận no-object.

Đây là cách đơn giản hóa để minh họa ràng buộc one-to-one. Matching thực tế chọn cặp dựa trên cost class và box, không nhất thiết query nào cố định với object nào từ đầu.

## 6. Loss, NMS và chất lượng dự đoán

### 6.1. IoU và GIoU

IoU:

\[
IoU(B_1,B_2)=
\frac{|B_1\cap B_2|}{|B_1\cup B_2|}.
\]

Khi hai box không giao nhau, IoU bằng 0 và gradient từ một số loss IoU cơ bản có thể không cung cấp hướng tối ưu hữu ích. Generalized IoU thêm vùng bao nhỏ nhất \(C\) chứa cả hai box:

\[
\boxed{
GIoU=IoU-\frac{|C\setminus(B_1\cup B_2)|}{|C|}.
}
\]

GIoU có thể phân biệt chất lượng hình học ngay cả khi hai box không giao nhau. Các loss box khác như DIoU/CIoU cũng được dùng; cần giữ cùng định nghĩa khi so sánh.

### 6.2. NMS trong dense detector

Non-maximum suppression thường thực hiện:

1. Lọc candidate theo confidence threshold.
2. Sắp xếp candidate theo score.
3. Chọn candidate có score cao nhất.
4. Loại các candidate cùng lớp có IoU với candidate đã chọn vượt NMS threshold.
5. Lặp lại đến khi hết candidate hoặc đạt giới hạn.

NMS xử lý các box dự đoán trùng, nhưng có thể loại nhầm hai đối tượng thật nằm sát nhau hoặc chồng lấn nhiều. Soft-NMS giảm score thay vì loại ngay trong một số trường hợp.

Anchor-based và nhiều anchor-free detector dùng NMS truyền thống hoặc biến thể. DETR-style set prediction thường được thiết kế để không cần NMS, nhưng phải xác minh đúng cấu hình model và evaluation code.

### 6.3. Score không chỉ là class probability

Một detector dense có thể kết hợp class score với objectness hoặc centerness. Một số detector chỉ dự đoán class score. Vì vậy, score cuối cùng có thể là tích hoặc phép kết hợp của nhiều đầu ra. Không nên so confidence threshold giữa hai họ detector mà không kiểm tra cách tính score.

## 7. Ví dụ thực hành: cùng ground truth, ba cách biểu diễn

Giả sử một ảnh \(640\times640\) có một đối tượng hình chữ nhật:

\[
G=[200,150,360,390].
\]

Box có chiều rộng 160 và chiều cao 240. Ta minh họa cách ba họ detector biểu diễn và gán mục tiêu.

### 7.1. Anchor-based

Tại các vị trí feature map, detector sinh anchor nhiều kích thước. Một anchor:

\[
A=[190,140,370,400]
\]

có diện tích \(180\times260=46800\). Ground truth có diện tích \(160\times240=38400\). Phần giao chính là ground truth, nên:

\[
IoU(A,G)=\frac{38400}{46800}\approx0.8205.
\]

Nếu positive threshold là 0.5, anchor này được gán positive. Regression head học delta để hiệu chỉnh anchor về \(G\).

### 7.2. Anchor-free point-based

Giả sử feature location có tọa độ \((280,270)\), nằm trong ground truth. Target distances:

\[
l=280-200=80,\quad t=270-150=120,
\]

\[
r=360-280=80,\quad b=390-270=120.
\]

Centerness:

\[
c^*=\sqrt{\frac{80}{80}\cdot\frac{120}{120}}=1.
\]

Điểm ở đúng tâm box nên centerness đạt 1. Mạng học dự đoán khoảng cách \((80,120,80,120)\) và class tương ứng.

### 7.3. Set-based

Một query \(q_i\) tạo class score và box \(\hat G_i\). Hungarian matcher tính cost giữa query và ground truth, rồi ghép query có cost thấp nhất theo ràng buộc một-một. Query được ghép nhận class và box target; các query còn lại nhận no-object.

Set-based không cần tạo một anchor có hình dạng gần \(G\), nhưng cần query decoder học cách tạo ra hộp đúng thông qua feature và matching loss.

Ba ví dụ cùng hướng đến một ground truth nhưng target huấn luyện khác nhau: delta từ anchor, khoảng cách từ điểm, và class/box của query được ghép.

## 8. Pseudocode: ba kiểu assignment

Các đoạn dưới đây là pseudocode mô tả logic, không phải một detector hoàn chỉnh. Chi tiết sampling, ignore regions, multi-level features và matching cost phụ thuộc implementation.

### 8.1. Anchor-based IoU assignment

~~~python
# anchors: [N, 4]
# gt_boxes: [M, 4]
# thresholds: positive_thr, negative_thr

ious = box_iou(anchors, gt_boxes)       # [N, M]
best_iou, best_gt = ious.max(dim=1)     # best match per anchor

labels = full((len(anchors),), IGNORE)
labels[best_iou < negative_thr] = BACKGROUND
labels[best_iou >= positive_thr] = POSITIVE

matched_gt = best_gt[labels == POSITIVE]

# Một số detector còn ép anchor có IoU cao nhất với mỗi GT
# thành positive để tránh GT không có positive anchor.
~~~

Trong thực tế cần xử lý trường hợp không có ground truth, crowd/ignore boxes, tie, low-quality matches và sampling positive/negative.

### 8.2. Anchor-free point assignment

~~~python
# points: [N, 2], mỗi hàng là tọa độ (x, y) trên ảnh
# gt_boxes: [M, 4] dạng (x0, y0, x1, y1)

x, y = points[:, 0], points[:, 1]
x0, y0, x1, y1 = gt_boxes.unbind(dim=1)

inside = (
    (x[:, None] >= x0[None, :]) &
    (x[:, None] <= x1[None, :]) &
    (y[:, None] >= y0[None, :]) &
    (y[:, None] <= y1[None, :])
)

# Nếu một điểm nằm trong nhiều GT, cần quy tắc chọn:
# ví dụ box nhỏ nhất, center sampling hoặc dynamic assigner.
# Sau khi chọn GT, tạo target l, t, r, b cho point đó.
~~~

Đây chỉ là phép kiểm tra inside-box. Một detector thật thường bổ sung feature-level range, center sampling, quy tắc chọn GT khi chồng lấn và ignore handling.

### 8.3. Set-based Hungarian matching

~~~python
# pred_logits: [Q, num_classes + 1]
# pred_boxes:  [Q, 4], tọa độ box đã chuẩn hóa
# gt_labels:   [M]
# gt_boxes:    [M, 4]

class_cost = -pred_prob[:, gt_labels]        # [Q, M]
l1_cost = pairwise_l1(pred_boxes, gt_boxes)  # [Q, M]
giou_cost = 1.0 - pairwise_giou(
    pred_boxes, gt_boxes
)                                              # [Q, M]

cost = (
    lambda_cls * class_cost
    + lambda_l1 * l1_cost
    + lambda_giou * giou_cost
)

query_ids, gt_ids = hungarian_assignment(cost)

# query_ids và gt_ids tạo matching một-một.
# Các query không được ghép nhận nhãn no-object.
~~~

Pseudocode minh họa cost \(-p\) cho lớp ground truth; implementation có thể dùng cost khác. Hàm Hungarian trả về các cặp chỉ số tối thiểu hóa tổng cost. Khi \(M=0\), không có cặp matching và các query được xử lý như no-object theo loss classification.

## 9. So sánh công bằng giữa ba họ detector

Một phép so sánh không công bằng có thể khiến kết luận sai về kiến trúc. Khi đánh giá anchor-based, anchor-free và set-based, cần kiểm soát:

| Yếu tố | Cần cố định hoặc báo rõ |
|---|---|
| Dataset | Cùng version, annotation, train/val/test split và quy tắc lọc |
| Backbone | Cùng backbone hoặc nêu khác biệt; pretrained weights và nguồn pretraining |
| Input | Resolution, resize/crop, normalization, augmentation |
| Training | Optimizer, scheduler, batch size, epochs/steps, warmup, gradient clipping |
| Compute | GPU, precision, số FLOPs, thời gian huấn luyện và inference |
| Assignment | Anchor thresholds, point assignment, Hungarian cost/weights, query count |
| Post-processing | Confidence threshold, NMS/Soft-NMS, max detections |
| Evaluation | IoU thresholds, class mapping, ignore/crowd policy, evaluator version |
| Tuning | Search space, số trial, compute budget và checkpoint selection |
| Variability | Seed, số lần chạy và độ bất định |

Không phải mọi yếu tố cần giống hệt. Ví dụ anchor-based cần chọn anchor scales, set-based cần chọn số queries; đó là hyperparameter đặc thù của từng họ. Công bằng nghĩa là mỗi phương pháp được cấu hình hợp lý trong một ngân sách tuning được công bố.

### 9.1. Metric nên báo cáo

- **AP / mAP:** chất lượng detection qua precision-recall và các IoU thresholds.
- **AP50:** AP tại IoU 0.50.
- **AP75:** AP tại IoU 0.75, nhấn mạnh localization chặt hơn.
- **AP small / medium / large:** chất lượng theo kích thước vật thể.
- **AR:** average recall theo số detection tối đa.
- **Latency:** thời gian suy luận theo batch size và phần cứng.
- **Throughput:** ảnh/giây.
- **Peak memory:** bộ nhớ cực đại.
- **Parameters/FLOPs:** quy mô mô hình và compute ước lượng.

Với COCO-style evaluation, AP thường được trung bình qua nhiều IoU thresholds (thường từ 0.50 đến 0.95 với bước 0.05), đồng thời phân tích theo kích thước. Cần báo đúng evaluator/protocol, không chỉ ghi “mAP” mà không nêu định nghĩa.

### 9.2. Không suy luận từ một metric

Một detector có AP cao hơn nhưng latency gấp đôi có thể không phù hợp hệ thống thời gian thực. Một detector có AP tổng thể tương đương nhưng AP-small cao hơn có thể hữu ích cho camera quan sát vật thể nhỏ. Một phương pháp có recall cao nhưng nhiều duplicate boxes có thể tăng chi phí hậu xử lý.

Nên xác định tiêu chí triển khai trước, ví dụ:

- AP tối thiểu.
- Latency tối đa.
- Giới hạn bộ nhớ.
- Recall tối thiểu cho vật thể quan trọng.
- Số false alarms tối đa.
- Khả năng xử lý ảnh có mật độ object cao.

## 10. Chọn phương pháp theo đặc điểm bài toán

| Điều kiện | Hướng nên đánh giá | Lý do và lưu ý |
|---|---|---|
| Cần baseline CNN detector đã quen thuộc | Anchor-based hoặc anchor-free dense | Dễ tìm recipe/implementation và có nhiều lựa chọn backbone. |
| Phân phối box đa dạng, muốn tránh thiết kế anchor thủ công | Anchor-free | Không cần anchor scales/ratios; vẫn phải thiết kế assignment. |
| Cần pipeline set prediction và one-to-one outputs | Set-based | Matching tạo mục tiêu một-một, thường giảm phụ thuộc NMS. |
| Vật thể rất nhỏ hoặc dày đặc | So sánh nhiều feature levels, resolution và query/point density | Không họ phương pháp nào tự động thắng; cần AP-small/recall và phân tích lỗi. |
| Latency rất thấp | Đo detector dense và model tối ưu thực tế | Set-based Transformer có thể tốn compute; nhưng không thể kết luận chỉ từ tên họ. |
| Nhiều đối tượng trùng lặp/chồng lấn | Đánh giá assignment, NMS và one-to-one matching | NMS có thể loại nhầm object gần nhau; set prediction có lợi thế mục tiêu một-một nhưng vẫn cần kiểm tra. |
| Dataset nhỏ hoặc nhãn box nhiễu | Chọn mô hình và loss ổn định, kiểm tra sensitivity | Matching cost và assignment threshold có thể phản ứng khác với annotation noise. |

Đây là định hướng tạo shortlist để thử nghiệm, không phải quy tắc chọn tự động.

## 11. Từ detection sang instance segmentation

Instance segmentation mở rộng detection bằng cách dự đoán thêm mask cho từng đối tượng. Các họ detector có thể kết hợp với mask head theo cách khác nhau:

- Anchor-based two-stage detector có thể tạo proposal rồi dự đoán box/class/mask cho từng proposal.
- Anchor-free detector có thể dự đoán mask coefficient, prototype combination hoặc mask theo điểm/instance.
- Set-based query detector có thể dự đoán class, box và mask cho từng query; matching một-một gán query với instance ground truth.

Trong set-based mask prediction, matching cost có thể thêm thành phần mask (ví dụ focal/Dice cost) ngoài class và box. Với semantic segmentation, không nhất thiết có một tập instance boxes; bài toán thường dự đoán nhãn theo pixel nên không nên áp dụng máy móc anchor matching của object detection.

Khi so sánh instance segmentation, báo thêm mask AP/mIoU/Dice theo đúng evaluator, cùng box AP nếu nhiệm vụ yêu cầu.

## 12. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách tránh |
|---|---|---|
| Cho rằng anchor-free không cần assignment | Không biết vị trí nào positive/negative | Mô tả rõ point/center assignment và xử lý overlap. |
| Gọi mọi dynamic assigner là Hungarian matching | Nhầm dense assignment với set-based one-to-one | Kiểm tra có ràng buộc ghép một-một toàn cục hay không. |
| So số positive anchor với số matched queries như cùng đơn vị | Số lượng target khác bản chất | Phân biệt dense candidates và object queries. |
| Chỉ đổi anchor ratios rồi kết luận anchor-based kém | Anchor design chưa được tuning | Báo search space và thống kê box train. |
| Bỏ qua feature stride và object scale | Vật thể nhỏ có thể không được biểu diễn đủ | Báo AP-small, feature levels và input resolution. |
| Cho rằng DETR-style luôn không cần NMS trong mọi code | Sai lệch với implementation/variant thực tế | Kiểm tra inference pipeline cụ thể. |
| Không ghi no-object weighting | Loss có thể bị query background chi phối | Báo class weighting và normalization. |
| Dùng threshold/NMS khác nhau không được giải thích | So sánh post-processing không đồng nhất | Báo confidence, IoU-NMS và max detections. |
| So sánh pretrained với scratch nhưng không ghi | Chênh lệch có thể đến từ dữ liệu pretraining | Nêu nguồn weights và điều kiện tương ứng. |
| Chỉ báo mAP tổng | Che giấu vật thể nhỏ, lớp hiếm hoặc lỗi localization | Báo AP50/AP75, AP-size, per-class và AR. |
| Bỏ qua annotation quality | Gán lỗi model cho box ground truth sai | Rà soát annotation và ignore/crowd policy. |
| Chọn mô hình chỉ theo AP | Không xem latency, memory hoặc false alarms | Đặt ràng buộc triển khai và báo cost-quality trade-off. |

## 13. Quy trình thực nghiệm so sánh ba họ

Một protocol thực tế có thể đi theo các bước:

1. **Xác định bài toán:** số lớp, mật độ object, phân phối kích thước/aspect ratio, yêu cầu latency và loại lỗi quan trọng.
2. **Kiểm tra dữ liệu:** annotation boxes/masks, duplicate, crowd, ảnh không có object và split theo nguồn/đối tượng.
3. **Chọn baseline:** một anchor-based, một anchor-free và một set-based có implementation tin cậy.
4. **Cân bằng backbone/weights:** dùng cùng backbone hoặc ghi rõ sự khác biệt và pretraining.
5. **Tuning assignment:** anchor scales/ratios/thresholds; point assignment/center sampling; query count và Hungarian costs.
6. **Cân bằng training budget:** số ảnh/token, optimizer steps, epochs, scheduler, batch size và compute.
7. **Cố định evaluator:** IoU thresholds, NMS, confidence, max detections, ignore/crowd.
8. **Chạy nhiều seed:** lưu metric từng run và độ biến thiên.
9. **Phân tích lỗi:** AP theo size/class, localization, class confusion, duplicate, missed objects và crowded scenes.
10. **Đo chi phí:** latency, throughput, peak memory, parameters và FLOPs trên cùng phần cứng.
11. **Kết luận theo mục tiêu:** nêu phương pháp nào phù hợp điều kiện đã thử, trade-off và giới hạn.

### 13.1. Mẫu bảng kết quả

| Detector | Backbone | AP | AP50 | AP75 | AP-small | Latency (ms) | Peak memory |
|---|---|---:|---:|---:|---:|---:|---:|
| Anchor-based | ... | ... | ... | ... | ... | ... | ... |
| Anchor-free | ... | ... | ... | ... | ... | ... | ... |
| Set-based | ... | ... | ... | ... | ... | ... | ... |

Dấu ba chấm là chỗ điền kết quả đo thực tế. Không dùng số giả định như kết quả benchmark. Bảng cần kèm dataset version, input resolution, batch size, phần cứng, evaluator và cấu hình post-processing.

## 14. Bài tập tự luyện

**Bài 1 — IoU và anchor assignment.** Ground truth \(G=[0,0,100,100]\). Hai anchor \(A_1=[10,10,90,90]\), \(A_2=[25,0,75,100]\). Tính IoU của từng anchor. Với positive threshold 0.5, anchor nào positive? Vì sao một ground truth có thể nhận nhiều positive anchors?

**Bài 2 — Box regression.** Anchor có tâm \((50,50)\), width=100, height=80. Ground truth có tâm \((60,40)\), width=120, height=40. Theo công thức delta ở bài học, tính \(t_x,t_y,t_w,t_h\).

**Bài 3 — Anchor-free distances.** Ground truth là \([200,150,360,390]\), feature point \((280,270)\). Tính \(l,t,r,b\) và centerness. Nếu điểm nằm sát cạnh trái, centerness thay đổi theo hướng nào?

**Bài 4 — Dense assignment và set matching.** Một ảnh có hai ground truth và 100 dense candidates. Giải thích vì sao một assigner dense có thể gán nhiều candidates cho mỗi ground truth, trong khi Hungarian matching ghép tối đa một query với mỗi ground truth. Hai cách này tạo target khác nhau thế nào?

**Bài 5 — Matching cost.** Một set-based detector dùng cost gồm class, L1 và GIoU. Giải thích vai trò từng thành phần. Nếu tăng trọng số GIoU quá lớn, điều gì có thể xảy ra trong matching?

**Bài 6 — NMS.** Hai object cùng lớp nằm gần nhau và hai box dự đoán có IoU cao. NMS threshold thấp có thể gây lỗi gì? Vì sao set prediction one-to-one có thể giảm nhu cầu NMS nhưng không bảo đảm mọi implementation đều không có duplicate?

**Bài 7 — So sánh công bằng.** Bạn có một anchor-based detector với pretrained ResNet và một DETR-style detector train from scratch. Hãy liệt kê các yếu tố cần kiểm soát hoặc báo cáo trước khi so AP và latency.

**Bài 8 — Chọn detector.** Một ứng dụng cần phát hiện nhiều vật thể nhỏ trong ảnh độ phân giải cao, đồng thời latency không được vượt giới hạn. Hãy đề xuất protocol so sánh ba họ detector, metric và phân tích lỗi cần ưu tiên. Không được kết luận họ nào thắng nếu chưa có benchmark.

<details>
<summary>Gợi ý đáp án để tự đối chiếu</summary>

1. \(IoU(A_1,G)=6400/10000=0.64\). \(IoU(A_2,G)=5000/10000=0.50\). Cả hai đạt threshold 0.5 nên đều positive. Dense anchor assignment thường cho phép nhiều ứng viên khớp một ground truth để cung cấp nhiều tín hiệu huấn luyện.
2. \(t_x=(60-50)/100=0.1\); \(t_y=(40-50)/80=-0.125\); \(t_w=\log(120/100)=\log(1.2)\approx0.1823\); \(t_h=\log(40/80)=\log(0.5)\approx-0.6931\).
3. \(l=80,t=120,r=80,b=120\). Centerness \(=\sqrt{(80/80)(120/120)}=1\). Điểm gần cạnh trái làm tỷ lệ min/max theo trục ngang giảm, nên centerness giảm.
4. Dense assignment có thể gán nhiều anchor/point positive cho một object; Hungarian one-to-one tìm matching toàn cục, mỗi GT tối đa một query. Dense loss học từ nhiều vị trí; set loss học một dự đoán đại diện cho mỗi GT và các query dư là no-object.
5. Class cost chọn query có score phù hợp lớp; L1 đo sai khác tọa độ; GIoU đo hình học và mức chồng lấn. Trọng số GIoU quá lớn có thể khiến matching ưu tiên hình học hơn phân loại, ghép query có box gần nhưng class score kém; cần tuning/ablation cost weights.
6. NMS threshold thấp có thể loại nhầm box của hai object thật ở gần nhau. One-to-one matching khuyến khích mỗi query chịu trách nhiệm một object nên giảm duplicate; chất lượng vẫn phụ thuộc training, query count, loss và implementation, nên phải kiểm tra output thực tế.
7. Cần cân bằng hoặc báo backbone, pretraining source, input resolution, augmentation, training data, optimizer/schedule, batch size, số steps/compute, tuning budget, evaluator, NMS/confidence, hardware, precision, latency batch size và số seed.
8. Chọn một model đại diện mỗi họ; cùng dataset/split, resolution, backbone/pretraining condition hợp lý, compute/tuning budget. Báo AP, AP-small, AP75, AR, per-class recall, latency, throughput, memory. Phân tích missed small objects, localization, duplicate, crowded scenes và false alarms. Chọn theo ràng buộc chất lượng-latency đã định trước.

</details>

## Ghi nhớ khi áp dụng

- **Anchor-based** dự đoán class và box delta từ các hộp tham chiếu; assignment thường dựa trên IoU/threshold hoặc dynamic assigner.
- **Anchor-free** dự đoán từ point, center hoặc keypoint; vẫn cần quy tắc positive/negative assignment và xử lý vị trí nằm trong nhiều ground truth.
- **Set-based prediction** dùng object queries và matching một-một toàn cục, thường qua Hungarian algorithm; query không ghép nhận no-object.
- **Dense dynamic assignment không đồng nghĩa Hungarian matching**. Khác biệt cốt lõi là candidate representation và ràng buộc một-một của matching theo tập.
- NMS thường xuất hiện trong dense detector; set-based detector có thể không cần NMS, nhưng phải kiểm tra implementation và chất lượng duplicate thực tế.
- So sánh công bằng cần kiểm soát dữ liệu, backbone/pretraining, resolution, training/tuning budget, assignment, post-processing và evaluator.
- Chọn detector theo **AP theo kích thước/lớp, recall, latency, bộ nhớ và điều kiện vận hành**; không có một họ luôn tốt nhất cho mọi bài toán.
