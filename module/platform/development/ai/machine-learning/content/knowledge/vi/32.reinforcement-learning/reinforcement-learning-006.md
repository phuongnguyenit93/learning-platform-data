# Học mô hình chuyển trạng thái và phần thưởng để lập kế hoạch rồi kiểm tra sai lệch tích lũy do mô hình

Trong học tăng cường, tác nhân thường phải chọn hành động khi chưa biết đầy đủ môi trường sẽ phản ứng ra sao. **Model-based reinforcement learning** giải quyết bài toán này bằng cách học một mô hình của môi trường từ dữ liệu tương tác, sau đó dùng mô hình để dự đoán kết quả của hành động và lập kế hoạch trước khi hành động thật.

Một mô hình môi trường thường mô tả hai thành phần: **động lực chuyển trạng thái** \(P(s'\mid s,a)\) và **phần thưởng** \(R(s,a,s')\) hoặc kỳ vọng phần thưởng \(r(s,a)\). Từ hai thành phần đó, thuật toán có thể mô phỏng các bước tương lai, tính giá trị của hành động, tìm chính sách hoặc lập kế hoạch theo một chân trời hữu hạn.

Điểm khó là mô hình chỉ là một phép xấp xỉ. Sai số nhỏ ở một bước có thể làm trạng thái dự đoán lệch đi; những bước sau lại dựa trên trạng thái đã lệch đó. Khi rollout dài, sai số có thể tích lũy và kế hoạch tối ưu trong mô hình có thể hoạt động kém trong môi trường thật. Bài học này tập trung vào cách học mô hình, dùng mô hình để lập kế hoạch và kiểm tra sai lệch tích lũy trước khi tin vào chính sách.

Bài học thuộc chương **Học tăng cường** của module **AI_MACHINE_LEARNING**. Các ví dụ dùng môi trường hữu hạn và số liệu giả lập để minh họa quy trình.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt model-based RL và model-free RL.
2. Xác định mô hình chuyển trạng thái, mô hình phần thưởng và xác suất kết thúc episode.
3. Ước lượng mô hình môi trường từ các transition thu thập được.
4. Dùng mô hình đã học để thực hiện value iteration hoặc lập kế hoạch theo horizon.
5. Giải thích vì sao sai số một bước có thể tích lũy trong rollout nhiều bước.
6. Đánh giá mô hình bằng cả sai số dự đoán một bước và chất lượng rollout nhiều bước.
7. Nhận diện model exploitation và dữ liệu nằm ngoài vùng đã quan sát.
8. Thiết kế vòng lặp thu thập dữ liệu, học mô hình, lập kế hoạch và kiểm tra chính sách.

## 1. Model-based reinforcement learning là gì?

### 1.1. Bài toán tương tác với môi trường

Một môi trường học tăng cường thường được mô tả bằng Markov Decision Process (MDP):

\[
\mathcal M=(\mathcal S,\mathcal A,P,R,\gamma).
\]

Trong đó:

- \(\mathcal S\): tập trạng thái.
- \(\mathcal A\): tập hành động.
- \(P(s'\mid s,a)\): xác suất trạng thái kế tiếp là \(s'\) khi đang ở \(s\) và chọn \(a\).
- \(R(s,a,s')\): phần thưởng nhận được sau chuyển tiếp.
- \(\gamma\in[0,1)\): hệ số chiết khấu phần thưởng tương lai.

Một transition được ghi nhận dưới dạng:

\[
(s_t,a_t,r_t,s_{t+1},d_t),
\]

trong đó \(d_t\) cho biết episode đã kết thúc sau transition hay chưa. Trong môi trường thực, trạng thái có thể là vector cảm biến, ảnh hoặc biểu diễn đặc trưng; mô hình khi đó có thể là mạng neural hoặc mô hình xác suất phức tạp.

### 1.2. Model-free và model-based

| Cách tiếp cận | Học trực tiếp điều gì? | Cách chọn hành động |
| --- | --- | --- |
| Model-free | Giá trị \(V(s)\), \(Q(s,a)\) hoặc chính sách \(\pi(a\mid s)\). | Dựa vào giá trị hoặc chính sách đã học. |
| Model-based | Mô hình động lực \(P(s'\mid s,a)\) và phần thưởng \(R\) hoặc \(r\). | Mô phỏng kết quả, lập kế hoạch rồi chọn hành động. |

Model-free có thể học chính sách mà không cần dự đoán trạng thái kế tiếp một cách tường minh. Model-based dùng một mô hình dự đoán để suy ra giá trị hoặc hành động. Hai cách không loại trừ nhau: một hệ thống có thể dùng mô hình để tạo dữ liệu mô phỏng, đồng thời dùng cập nhật giá trị model-free như trong Dyna.

### 1.3. Vì sao học mô hình?

Mô hình có ích khi:

- Mỗi lần tương tác thật tốn thời gian, tiền hoặc tài nguyên.
- Có thể dự đoán môi trường đủ tốt để thử nhiều phương án trong mô phỏng.
- Cần lập kế hoạch nhiều bước thay vì chỉ phản ứng với quan sát hiện tại.
- Muốn phân tích tác động của hành động và thử các tình huống giả định.

Ví dụ, một robot kho hàng có thể học cách vận tốc và hướng quay ảnh hưởng đến vị trí kế tiếp. Nó dùng mô hình đó để thử một số chuỗi điều khiển trong bộ lập kế hoạch, sau đó chỉ thực hiện bước đầu tiên và quan sát lại. Nếu mô hình chưa đủ tin cậy ở một khu vực, robot cần thu thập thêm dữ liệu hoặc giảm mức độ tin tưởng vào dự đoán ở khu vực đó.

## 2. Học mô hình chuyển trạng thái và phần thưởng

### 2.1. Mô hình chuyển trạng thái

Mục tiêu là ước lượng:

\[
\hat P_\theta(s'\mid s,a)\approx P(s'\mid s,a).
\]

Với trạng thái và hành động rời rạc, có thể đếm số lần quan sát được chuyển tiếp:

\[
N(s,a,s')=\#\{(s,a,s')\text{ trong dữ liệu}\}.
\]

Ước lượng cực đại khả năng:

\[
\boxed{
\hat P(s'\mid s,a)
=\frac{N(s,a,s')}{\sum_x N(s,a,x)}.
}
\]

Đây là ước lượng theo tần suất thực nghiệm. Nếu một cặp \((s,a)\) chưa từng xuất hiện, mẫu số bằng 0 và mô hình không có bằng chứng để ước lượng hàng xác suất đó. Không nên tự gán một phân phối tùy ý rồi coi đó là kiến thức đã học. Có thể dùng prior/pseudocount, quy tắc khám phá hoặc đánh dấu cặp đó là chưa được hỗ trợ bởi dữ liệu.

Với trạng thái liên tục, mô hình có thể dự đoán phân phối của độ thay đổi trạng thái:

\[
\Delta s_t=s_{t+1}-s_t,
\qquad
\hat s_{t+1}=s_t+\widehat{\Delta s}_\theta(s_t,a_t).
\]

Dự đoán một phân phối thay vì chỉ một giá trị trung bình giúp biểu diễn bất định của động lực môi trường. Các lựa chọn gồm Gaussian có phương sai dự đoán, mixture density network, ensemble hoặc mô hình latent dynamics.

### 2.2. Mô hình phần thưởng

Phần thưởng có thể phụ thuộc vào trạng thái, hành động và trạng thái kế tiếp:

\[
\hat R_\phi(s,a,s')\approx R(s,a,s').
\]

Nếu chỉ cần kỳ vọng phần thưởng theo cặp trạng thái-hành động, có thể học:

\[
\hat r_\phi(s,a)\approx
\mathbb E[r_t\mid s_t=s,a_t=a].
\]

Với bài toán rời rạc, lấy trung bình phần thưởng quan sát cho mỗi cặp \((s,a)\) là một baseline đơn giản. Với bài toán liên tục, có thể dùng hồi quy để dự đoán phần thưởng từ các đặc trưng. Nếu phần thưởng hiếm hoặc có đuôi phân phối dài, chỉ số MAE/MSE trung bình có thể che giấu sai số ở các tình huống quan trọng; cần xem thêm phân phối sai số và các trường hợp rủi ro.

### 2.3. Mô hình kết thúc episode

Một transition có thể kết thúc episode do đạt mục tiêu, thất bại hoặc chạm giới hạn thời gian. Mô hình nên dự đoán cả:

\[
\hat d_\psi(s,a,s')
=P(d_t=1\mid s,a,s').
\]

Khi lập kế hoạch, nếu transition kết thúc thì không cộng giá trị tương lai của trạng thái kế tiếp. Nếu bỏ qua cờ kết thúc, bộ lập kế hoạch có thể tưởng tượng rằng tác nhân tiếp tục nhận phần thưởng sau khi episode đã chấm dứt, làm giá trị hành động bị phóng đại.

### 2.4. Mục tiêu huấn luyện

Với transition rời rạc, có thể tối thiểu hóa negative log-likelihood:

\[
\mathcal L_{\text{transition}}(\theta)
=-\sum_t\log\hat P_\theta(s_{t+1}\mid s_t,a_t).
\]

Với phần thưởng liên tục, một lựa chọn phổ biến là squared error:

\[
\mathcal L_{\text{reward}}(\phi)
=\sum_t\left(\hat r_\phi(s_t,a_t)-r_t\right)^2.
\]

Với trạng thái liên tục, nếu mô hình dự đoán phân phối Gaussian có trung bình \(\mu_\theta\) và hiệp phương sai \(\Sigma_\theta\), có thể tối ưu negative log-likelihood của trạng thái kế tiếp. Cách này khuyến khích mô hình vừa dự đoán đúng vừa biểu diễn mức bất định phù hợp.

Không có một loss duy nhất phù hợp cho mọi môi trường. Chọn loss theo loại trạng thái, phân phối nhiễu và mục tiêu quyết định; đồng thời giữ một tập dữ liệu theo episode hoặc thời gian để đánh giá ngoài mẫu.

## 3. Thu thập dữ liệu và huấn luyện mô hình

### 3.1. Dữ liệu phải phản ánh hành động đã thực hiện

Mô hình chuyển trạng thái cần các cặp đầu vào-kết quả có quan hệ nhân quả theo thời gian: trạng thái trước hành động, hành động được chọn và trạng thái/phần thưởng quan sát sau hành động. Một bản ghi tối thiểu là:

| Trường | Nội dung |
| --- | --- |
| `state` | Trạng thái trước khi hành động. |
| `action` | Hành động thực sự được thực hiện. |
| `reward` | Phần thưởng quan sát sau hành động. |
| `next_state` | Trạng thái kế tiếp. |
| `terminated` | Episode đã kết thúc tự nhiên hay chưa. |
| `truncated` | Episode bị cắt do giới hạn thời gian hoặc điều kiện thu thập hay chưa, nếu môi trường phân biệt trường hợp này. |

Không được trộn lẫn `terminated` và `truncated` một cách máy móc. Khi episode kết thúc tự nhiên, thường không bootstrap giá trị tương lai. Khi dữ liệu chỉ bị cắt vì giới hạn thu thập, trạng thái có thể vẫn tiếp tục trong môi trường và cách xử lý bootstrap cần theo định nghĩa bài toán.

### 3.2. Thu thập dữ liệu và độ bao phủ

Mô hình chỉ học được những gì dữ liệu cho phép quan sát. Nếu chính sách thu thập luôn chọn cùng một hành động trong một vùng trạng thái, mô hình sẽ ít biết về kết quả của các hành động khác tại vùng đó. Đây là vấn đề **coverage**.

Một bộ dữ liệu hữu ích cần:

- Bao phủ những trạng thái có khả năng xuất hiện khi triển khai.
- Bao phủ các hành động mà bộ lập kế hoạch có thể cân nhắc.
- Có đủ mẫu ở những vùng có phần thưởng, kết thúc hoặc chuyển tiếp hiếm nhưng quan trọng.
- Ghi lại điều kiện môi trường và phiên bản thiết bị/phần mềm nếu động lực thay đổi theo thời gian.

Có thể dùng chính sách thăm dò, hành động ngẫu nhiên có ràng buộc, hoặc kết hợp nhiều chính sách thu thập. Trong hệ thống an toàn, thăm dò phải tuân theo giới hạn vận hành; không đánh đổi an toàn thực tế chỉ để tăng độ đa dạng dữ liệu.

### 3.3. Chia dữ liệu theo episode hoặc thời gian

Các transition liền kề trong cùng episode có tương quan. Nếu chia ngẫu nhiên từng hàng, trạng thái gần như giống nhau có thể xuất hiện ở cả train và validation, khiến kết quả đánh giá lạc quan.

Ưu tiên chia theo episode, phiên chạy, thiết bị hoặc khoảng thời gian. Tập test nên phản ánh điều kiện triển khai dự kiến và không được dùng để chọn mô hình. Nếu môi trường thay đổi theo thời gian, một phép chia theo thời gian thường phù hợp hơn phép chia ngẫu nhiên.

### 3.4. Đánh giá mô hình một bước

Với mô hình chuyển trạng thái rời rạc:

- Negative log-likelihood đo xác suất mô hình gán cho trạng thái kế tiếp thật.
- Accuracy có thể hữu ích khi chỉ cần dự đoán trạng thái phổ biến nhất, nhưng không phản ánh chất lượng toàn bộ phân phối.
- Brier score hoặc calibration theo nhóm xác suất giúp kiểm tra xác suất dự đoán có đáng tin cậy hay không.

Với trạng thái liên tục, có thể đo MAE/RMSE của trạng thái kế tiếp, nhưng cần xem sai số theo từng chiều, theo vùng trạng thái và theo hành động. Nếu mô hình xuất ra phân phối, đánh giá cả likelihood và calibration của khoảng dự đoán.

Với phần thưởng, dùng MAE/RMSE hoặc negative log-likelihood tùy đầu ra. Với cờ kết thúc, dùng log loss, Brier score, precision/recall nếu sự kiện kết thúc hiếm. Không nên gộp mọi mục tiêu vào một con số duy nhất mà bỏ qua lỗi ở thành phần quan trọng.

## 4. Lập kế hoạch bằng mô hình đã học

### 4.1. Phương trình Bellman với mô hình

Khi đã có mô hình, có thể thay \(P\) và \(R\) thật bằng các ước lượng \(\hat P\) và \(\hat R\). Với MDP hữu hạn và phần thưởng phụ thuộc chuyển tiếp:

\[
Q(s,a)=\sum_{s'}\hat P(s'\mid s,a)
\left[
\hat R(s,a,s')
+\gamma(1-\hat d(s,a,s'))\max_{a'}Q(s',a')
\right].
\]

Ở đây \(\hat d(s,a,s')\) là xác suất transition kết thúc episode. Nếu mô hình đã đưa trạng thái kết thúc vào một trạng thái hấp thụ có giá trị tương lai bằng 0, có thể biểu diễn termination theo cách đó thay vì dùng riêng \(\hat d\). Điều quan trọng là không bootstrap qua một transition đã kết thúc.

Với mô hình xác định, tổng trên \(s'\) rút gọn thành giá trị tại trạng thái kế tiếp được dự đoán. Với mô hình xác suất, phải lấy kỳ vọng trên tất cả trạng thái kế tiếp có thể.

### 4.2. Value iteration

Một cách lập kế hoạch cơ bản là lặp phương trình Bellman tối ưu:

\[
Q_{k+1}(s,a)=
\sum_{s'}\hat P(s'\mid s,a)
\left[
\hat R(s,a,s')
+\gamma(1-\hat d(s,a,s'))V_k(s')
\right],
\]

\[
V_{k+1}(s)=\max_a Q_{k+1}(s,a).
\]

Lặp đến khi giá trị thay đổi rất ít hoặc đạt số vòng tối đa. Chính sách suy ra bằng:

\[
\pi(s)=\arg\max_a Q(s,a).
\]

Value iteration phù hợp với MDP rời rạc có số trạng thái và hành động vừa phải. Khi trạng thái liên tục hoặc rất lớn, không thể lưu bảng \(Q(s,a)\) đầy đủ; cần xấp xỉ hàm giá trị, tìm kiếm có giới hạn hoặc bộ lập kế hoạch khác.

### 4.3. Lập kế hoạch theo horizon

Trong nhiều hệ thống, ta chỉ lập kế hoạch \(H\) bước phía trước:

\[
\hat G_H=
\sum_{k=0}^{H-1}\gamma^k\hat r_{t+k}
+\gamma^H\hat V_{\text{terminal}}(\hat s_{t+H}).
\]

Nếu không có hàm giá trị cuối, có thể đặt phần cuối bằng 0, nhưng cách đó có thể đánh giá thấp lợi ích nằm ngoài horizon. Một hàm giá trị cuối học được hoặc ước lượng từ dữ liệu có thể giảm hiệu ứng này, song bản thân nó cũng có sai số.

Horizon dài giúp nhìn xa hơn nhưng đòi hỏi mô hình dự đoán chính xác trong nhiều bước. Horizon ngắn giảm sai số rollout nhưng có thể bỏ lỡ hậu quả xa hoặc chọn hành động thiển cận.

### 4.4. Model Predictive Control (MPC)

Một chiến lược thực tế là **receding-horizon planning**:

1. Nhận trạng thái hiện tại từ môi trường thật.
2. Dùng mô hình dự đoán các chuỗi hành động trong horizon đã chọn.
3. Chọn chuỗi có return dự đoán tốt nhất.
4. Chỉ thực hiện hành động đầu tiên của chuỗi.
5. Nhận trạng thái thật mới, cập nhật mô hình/dự đoán và lập kế hoạch lại.

MPC giúp kế hoạch được hiệu chỉnh liên tục bằng quan sát thật. Nó hạn chế việc thực thi nguyên một chuỗi dài dựa trên dự đoán cũ. Tuy vậy, MPC không tự loại bỏ sai số mô hình: nếu hành động đầu tiên đi vào vùng mô hình chưa được kiểm chứng, bước lập kế hoạch tiếp theo vẫn có thể bắt đầu từ một tình huống bất ngờ.

### 4.5. Dyna: kết hợp trải nghiệm thật và mô phỏng

Dyna là một ví dụ kết hợp model-based và model-free. Sau mỗi transition thật, thuật toán:

- Cập nhật mô hình từ dữ liệu mới.
- Cập nhật giá trị \(Q\) bằng transition thật.
- Lấy một số cặp trạng thái-hành động đã biết, dùng mô hình tạo transition giả lập và tiếp tục cập nhật \(Q\).

Một bước cập nhật Q-learning có dạng:

\[
Q(s,a)\leftarrow Q(s,a)+\alpha
\left[r+\gamma(1-d)\max_{a'}Q(s',a')-Q(s,a)\right].
\]

Trong đó \(d=1\) nếu transition kết thúc episode. Các cập nhật từ mô phỏng giúp tái sử dụng dữ liệu và truyền thông tin về những trạng thái liên quan; chúng vẫn chịu ảnh hưởng của sai số mô hình.

## 5. Ví dụ lập kế hoạch trong môi trường rời rạc

### 5.1. Bài toán

Một robot ở một trong ba vị trí \(A,B,G\). \(G\) là đích kết thúc episode. Robot có hai hành động `left` và `right`. Bộ dữ liệu thu thập được cho thấy:

- Từ \(A\), `right` thường đưa robot đến \(B\), nhận phần thưởng nhỏ.
- Từ \(B\), `right` thường đưa robot đến \(G\), nhận phần thưởng lớn và kết thúc.
- Hành động `left` có thể đưa robot lùi lại.

Ta ước lượng \(\hat P\), \(\hat R\) và xác suất kết thúc từ các transition. Sau đó dùng value iteration để so sánh hành động tại \(A\) và \(B\). Nếu dữ liệu về `left` tại \(B\) quá ít, giá trị dự đoán cho hành động này không đáng tin dù bộ lập kế hoạch có thể tính được một con số.

### 5.2. Một bước Bellman

Giả sử tại \(B\), hành động `right` có hai kết quả:

| Trạng thái kế tiếp | Xác suất mô hình | Phần thưởng | Kết thúc? |
| --- | ---: | ---: | --- |
| \(G\) | 0.8 | 5 | Có |
| \(A\) | 0.2 | -1 | Không |

Nếu \(\gamma=0.9\) và \(V(A)=2\), giá trị hành động là:

\[
Q(B,\text{right})
=0.8(5+0)+0.2(-1+0.9\times2)
=4.16.
\]

Ở nhánh kết thúc tại \(G\), không cộng giá trị tương lai. Ở nhánh quay về \(A\), mô hình tiếp tục bootstrap với \(V(A)\).

Con số 4.16 chỉ là giá trị theo mô hình đã học. Nếu xác suất 0.8 được ước lượng từ rất ít mẫu, độ bất định của kết quả có thể lớn; bộ lập kế hoạch cần xem cả độ tin cậy của mô hình chứ không chỉ giá trị trung bình.

## 6. Sai số mô hình và sai lệch tích lũy

### 6.1. Các nguồn sai số

Mô hình học được có thể sai vì nhiều lý do:

- **Thiếu dữ liệu:** một số trạng thái-hành động ít xuất hiện nên ước lượng chuyển tiếp không ổn định.
- **Sai dạng mô hình:** kiến trúc hoặc giả định không biểu diễn được động lực thật.
- **Nhiễu ngẫu nhiên:** cùng trạng thái và hành động có thể dẫn đến nhiều kết quả hợp lệ.
- **Sai phần thưởng hoặc kết thúc:** dự đoán sai thời điểm nhận thưởng, mức thưởng hay điều kiện episode kết thúc.
- **Trạng thái không đầy đủ:** biểu diễn \(s_t\) thiếu thông tin lịch sử cần thiết, khiến giả định Markov không còn phù hợp.
- **Môi trường thay đổi:** thiết bị, người dùng hoặc quy tắc vận hành thay đổi theo thời gian.

Cần phân biệt **aleatoric uncertainty** (bất định vốn có của môi trường) với **epistemic uncertainty** (bất định do mô hình chưa có đủ dữ liệu hoặc chưa biết đúng tham số). Thu thập thêm dữ liệu thường giúp giảm phần epistemic; không thể loại bỏ hoàn toàn nhiễu ngẫu nhiên chỉ bằng cách huấn luyện lâu hơn.

### 6.2. Vì sao sai số tăng theo horizon?

Giả sử mô hình dự đoán trạng thái kế tiếp lệch một chút. Ở bước tiếp theo, bộ lập kế hoạch đưa trạng thái dự đoán đó vào mô hình lần nữa. Nếu trạng thái đã lệch, mô hình đang được hỏi về một đầu vào khác với trạng thái thật. Các sai số sau đó có thể cộng dồn hoặc đẩy rollout sang một vùng mà dữ liệu huấn luyện hầu như chưa bao phủ.

Ví dụ, robot dự đoán mỗi bước đi được 1 mét, nhưng thực tế có độ trượt nhỏ phụ thuộc mặt sàn. Sau nhiều bước, vị trí dự đoán có thể lệch đáng kể. Khi đó mô hình tiếp tục dự đoán từ vị trí ảo; chướng ngại vật và phần thưởng mà bộ lập kế hoạch nhìn thấy có thể khác môi trường thật.

Sai số không nhất thiết tăng đơn điệu ở mọi chuỗi: một sai số có thể tự triệt tiêu hoặc động lực có thể ổn định. Tuy nhiên, rollout dài làm tăng số lần mô hình được dùng và thường làm tăng rủi ro lệch phân phối.

### 6.3. Một cận sai lệch minh họa

Có thể thấy tác động của sai số chuyển trạng thái bằng một cận đơn giản. Giả sử:

- Horizon có \(H\) bước và dùng cùng một chính sách trong mô hình lẫn môi trường thật.
- Với mọi trạng thái-hành động liên quan, khoảng cách total variation giữa phân phối chuyển thật và mô hình không vượt quá \(\epsilon_p\).
- Phần thưởng kỳ vọng theo trạng thái-hành động nằm trong \([0,R_{\max}]\), và sai số tuyệt đối của mô hình phần thưởng không vượt quá \(\epsilon_r\).

Khi đó, sai khác phân phối trạng thái sau \(t\) bước có thể bị chặn bởi \(t\epsilon_p\) (cận này có thể lỏng). Tổng sai khác return hữu hạn có cận:

\[
|J_H(\pi)-\hat J_H(\pi)|
\le H\epsilon_r
+R_{\max}\epsilon_p\frac{H(H-1)}{2}.
\]

Đây là cận minh họa dưới các giả định đã nêu, với quy ước total variation là \(\sup_A|P(A)-Q(A)|\). Nó cho thấy sai số chuyển tiếp có thể tạo thành thành phần tăng theo bình phương horizon trong cận đơn giản này. Không nên dùng công thức như dự báo chính xác cho mọi môi trường; nó giúp hiểu vì sao kế hoạch dài nhạy với sai số mô hình.

Nếu có chiết khấu \(\gamma\), có thể thay tổng theo thời gian bằng tổng có trọng số:

\[
\sum_{t=0}^{H-1}\gamma^t\epsilon_r
+R_{\max}\epsilon_p
\sum_{t=0}^{H-1}t\gamma^t.
\]

### 6.4. Model exploitation

Một bộ lập kế hoạch tối ưu hóa chính xác mục tiêu **trong mô hình**. Vì vậy, nó có thể tìm ra hành động khiến mô hình dự đoán phần thưởng rất cao nhưng mô hình lại sai ở vùng đó. Hiện tượng bộ lập kế hoạch khai thác lỗi dự đoán được gọi là *model exploitation*.

Ví dụ, mô hình robot chưa từng thấy một bề mặt trơn. Nó dự đoán robot có thể tăng tốc mạnh mà vẫn dừng đúng vị trí; bộ lập kế hoạch chọn hành động đó vì return dự đoán cao. Trong môi trường thật, robot trượt quá đích. Mô hình có thể đạt loss trung bình tốt trên dữ liệu cũ nhưng vẫn sai nghiêm trọng ở hành động mới mà planner ưa thích.

Vì vậy, đánh giá mô hình chỉ trên dữ liệu do chính sách cũ thu thập là chưa đủ. Cần kiểm tra các trạng thái-hành động mà chính sách được lập kế hoạch thực sự sẽ đi tới.

## 7. Kiểm tra độ tin cậy của kế hoạch

### 7.1. Đánh giá rollout nhiều bước

Ngoài kiểm tra dự đoán một bước, hãy đánh giá dự đoán nhiều bước trên các episode giữ lại:

1. Bắt đầu từ cùng trạng thái ban đầu trong môi trường và mô hình.
2. Dùng cùng chuỗi hành động hoặc cùng chính sách để tạo rollout.
3. So sánh trạng thái, phần thưởng và thời điểm kết thúc ở từng bước.
4. Lặp lại trên nhiều episode và nhiều lần mô phỏng để xét biến thiên.

Với môi trường ngẫu nhiên, một rollout dự đoán không cần trùng chính xác với một đường đi thật đơn lẻ. Nên so sánh phân phối trạng thái, trung bình/phương sai phần thưởng, xác suất kết thúc và các chỉ số theo horizon. Đánh giá nhiều bước nên báo cáo sai số theo độ dài rollout để thấy lỗi tăng ở đâu.

### 7.2. Ensemble và độ bất đồng dự đoán

Huấn luyện nhiều mô hình với bootstrap samples hoặc khởi tạo khác nhau. Với cùng \((s,a)\), nếu các mô hình dự đoán trạng thái kế tiếp hoặc phần thưởng khác nhau nhiều, đó là dấu hiệu bất định do thiếu kiến thức.

Một thước đo đơn giản cho trạng thái liên tục:

\[
U(s,a)=\operatorname{Var}_{m=1,\ldots,M}
\left[\hat s'_{m}(s,a)\right].
\]

Với trạng thái rời rạc, có thể dùng độ phân tán giữa các phân phối dự đoán hoặc entropy của phân phối trung bình. Độ bất đồng không phải xác suất lỗi đã được hiệu chuẩn; cần kiểm tra trên dữ liệu giữ lại để biết nó có thực sự báo hiệu sai số lớn hay không.

### 7.3. Phạt rủi ro hoặc bất định trong bộ lập kế hoạch

Một mục tiêu lập kế hoạch thận trọng có thể dùng:

\[
\hat r_{\text{safe}}(s,a)
=\hat r(s,a)-\lambda U(s,a),
\]

trong đó \(U(s,a)\) là chỉ số bất định và \(\lambda\ge0\) điều chỉnh mức thận trọng. Đây là heuristic nếu \(U\) chưa được hiệu chuẩn thành rủi ro; cần chọn \(\lambda\) bằng validation và theo yêu cầu an toàn của ứng dụng.

Các lựa chọn khác:

- Giới hạn horizon ở vùng mô hình đã được kiểm tra.
- Giới hạn thay đổi chính sách để hành động mới không quá xa dữ liệu đã thu thập.
- Dùng mô hình ensemble hoặc Bayesian để mô phỏng nhiều động lực khả dĩ.
- Tối ưu worst-case hoặc lower-confidence return khi chi phí sai lầm cao.
- Đưa các trạng thái-hành động có bất đồng cao vào danh sách cần thu thập dữ liệu có kiểm soát.

### 7.4. Đánh giá chính sách trong môi trường thật

Cuối cùng, một chính sách được chọn bằng mô hình vẫn cần được đánh giá trong môi trường thật hoặc một môi trường kiểm thử độc lập có độ tin cậy cao. So sánh:

- Return trung bình và độ phân tán qua nhiều episode.
- Tỷ lệ thành công, tỷ lệ kết thúc bất thường và vi phạm ràng buộc.
- Kết quả theo nhóm điều kiện, trạng thái ban đầu hoặc phiên bản môi trường.
- Khoảng tin cậy hoặc sai số chuẩn, thay vì chỉ báo một lần chạy tốt nhất.

Không dùng lại episode test để tuning mô hình hoặc chính sách. Nếu kết quả thật kém hơn nhiều so với dự đoán, hãy xem đó là bằng chứng mô hình đang thiếu coverage, sai cấu trúc hoặc môi trường đã thay đổi.

## 8. Thực hành Python: học mô hình tabular rồi lập kế hoạch

Ví dụ dưới đây dùng một MDP nhỏ có ba trạng thái và hai hành động. Trạng thái được mã hóa bằng số nguyên; mỗi transition có reward và cờ `terminated`. Mục đích là minh họa cách tách việc **ước lượng mô hình** khỏi việc **lập kế hoạch**.

### 8.1. Thu thập transition giả lập

~~~python
import numpy as np

N_STATES = 3
N_ACTIONS = 2

# State 2 is terminal. Actions: 0 = left, 1 = right.
transitions = [
    (0, 0, -1.0, 0, False),
    (0, 0, -1.0, 0, False),
    (0, 0,  0.0, 1, False),
    (0, 1,  1.0, 1, False),
    (0, 1,  1.0, 1, False),
    (0, 1,  1.0, 1, False),
    (1, 0, -1.0, 0, False),
    (1, 1,  5.0, 2, True),
    (1, 1,  5.0, 2, True),
    (1, 1,  5.0, 2, True),
    (1, 1,  5.0, 2, True),
    (1, 1, -1.0, 0, False),
]
~~~

Đây là dữ liệu minh họa, không phải dữ liệu của một robot thực. Một bộ dữ liệu triển khai cần được thu thập có kiểm soát và chia train/validation/test theo episode hoặc phiên chạy.

### 8.2. Ước lượng transition, reward và termination

~~~python
transition_count = np.zeros((N_STATES, N_ACTIONS, N_STATES))
reward_sum = np.zeros_like(transition_count)
continue_count = np.zeros_like(transition_count)

for state, action, reward, next_state, terminated in transitions:
    transition_count[state, action, next_state] += 1
    reward_sum[state, action, next_state] += reward
    continue_count[state, action, next_state] += int(not terminated)

pair_count = transition_count.sum(axis=2)
supported = pair_count > 0

transition_model = np.zeros_like(transition_count)
np.divide(
    transition_count,
    pair_count[:, :, None],
    out=transition_model,
    where=pair_count[:, :, None] > 0,
)

reward_model = np.zeros_like(reward_sum)
np.divide(
    reward_sum,
    transition_count,
    out=reward_model,
    where=transition_count > 0,
)

continue_probability = np.zeros_like(continue_count)
np.divide(
    continue_count,
    transition_count,
    out=continue_probability,
    where=transition_count > 0,
)

# Only state-action pairs observed in the data are supported.
assert np.allclose(
    transition_model[supported].sum(axis=1),
    1.0,
)
~~~

`transition_model[s, a, s_next]` là xác suất chuyển ước lượng. `reward_model` là reward trung bình có điều kiện theo transition. `continue_probability` là xác suất episode tiếp tục sau transition đó. Mảng `supported` cho biết cặp trạng thái-hành động nào đã có dữ liệu; các cặp chưa quan sát không được tự động xem là có giá trị bằng 0.

### 8.3. Value iteration trên mô hình đã học

~~~python
def value_iteration(
    transition_model,
    reward_model,
    continue_probability,
    supported,
    terminal_states,
    gamma=0.9,
    max_iterations=500,
    tolerance=1e-10,
):
    n_states, n_actions, _ = transition_model.shape
    supported = np.asarray(supported, dtype=bool)
    terminal_states = np.asarray(terminal_states, dtype=bool)
    if supported.shape != (n_states, n_actions):
        raise ValueError("supported must have shape (S, A)")
    if terminal_states.shape != (n_states,):
        raise ValueError("terminal_states must have shape (S,)")
    if not 0.0 <= gamma < 1.0:
        raise ValueError("gamma must be in [0, 1)")
    if not supported.any():
        raise ValueError("the model contains no observed state-action pair")
    if np.any(~supported.any(axis=1) & ~terminal_states):
        raise ValueError("a non-terminal state has no supported action")
    q_values = np.zeros((n_states, n_actions))

    for _ in range(max_iterations):
        state_values = np.max(
            np.where(supported, q_values, -np.inf),
            axis=1,
        )
        state_values[terminal_states] = 0.0

        updated = np.full_like(q_values, -np.inf)
        for state in range(n_states):
            for action in range(n_actions):
                if not supported[state, action]:
                    continue

                expected_reward = np.sum(
                    transition_model[state, action]
                    * reward_model[state, action]
                )
                expected_future = np.sum(
                    transition_model[state, action]
                    * continue_probability[state, action]
                    * state_values
                )
                updated[state, action] = (
                    expected_reward + gamma * expected_future
                )

        difference = np.max(
            np.abs(updated[supported] - q_values[supported])
        )
        q_values = updated
        if difference < tolerance:
            break

    policy = np.full(n_states, -1, dtype=int)
    for state in range(n_states):
        if not terminal_states[state]:
            policy[state] = np.argmax(q_values[state])

    return q_values, policy


q_values, policy = value_iteration(
    transition_model,
    reward_model,
    continue_probability,
    supported,
    terminal_states=np.array([False, False, True]),
)

print("Q values:\n", q_values)
print("Policy (0=left, 1=right, -1=no supported action):", policy)
~~~

Hàm trên bỏ qua các cặp \((s,a)\) chưa được hỗ trợ thay vì gán cho chúng một transition giả. Mảng `terminal_states` đánh dấu trạng thái kết thúc đã biết; một trạng thái không kết thúc nhưng không có hành động được hỗ trợ sẽ làm hàm báo lỗi. Trong ứng dụng lớn hơn, có thể dùng prior hoặc mô hình tổng quát hóa, nhưng cần theo dõi rõ vùng nào là dự đoán ngoại suy.

### 8.4. Kiểm tra rollout nhiều bước

Khi đã có mô hình, hãy so sánh dự đoán với dữ liệu giữ lại theo nhiều horizon. Với môi trường ngẫu nhiên, lấy nhiều rollout từ cùng phân phối trạng thái ban đầu và so sánh phân phối kết quả; không kết luận mô hình sai chỉ vì một mẫu ngẫu nhiên khác một dự đoán đơn lẻ.

Một báo cáo nên có ít nhất:

| Horizon | Kiểm tra |
| ---: | --- |
| 1 bước | NLL/accuracy hoặc MAE/RMSE của trạng thái kế tiếp; sai số reward và termination. |
| 3 bước | Sai lệch phân phối trạng thái và tổng reward dự đoán. |
| 5 bước | Tỷ lệ rollout rơi vào trạng thái không được hỗ trợ; sai lệch return. |
| Horizon dùng khi triển khai | Return, tỷ lệ kết thúc, vi phạm ràng buộc và độ bất định. |

Các horizon cụ thể cần phù hợp với thời gian ra quyết định của ứng dụng. Bảng này là khung đánh giá, không phải ngưỡng chất lượng chung cho mọi bài toán.

## 9. Quy trình phát triển một hệ thống model-based RL

Một quy trình thực tế có thể tổ chức thành các vòng lặp:

1. **Xác định MDP và ràng buộc:** xác định trạng thái, hành động, reward, điều kiện kết thúc, giới hạn an toàn và horizon có ý nghĩa.
2. **Thu thập dữ liệu ban đầu:** chạy chính sách an toàn hoặc chính sách thăm dò có kiểm soát; lưu đầy đủ transition và thông tin phiên chạy.
3. **Chia dữ liệu:** tách theo episode/phiên/thời gian để có train, validation và test độc lập.
4. **Huấn luyện mô hình:** fit transition, reward và termination; lưu phiên bản mô hình, dữ liệu và cấu hình.
5. **Đánh giá một bước:** đo likelihood hoặc sai số trạng thái, reward, termination; kiểm tra calibration và coverage.
6. **Đánh giá rollout:** so sánh nhiều horizon trên episode giữ lại, đồng thời đánh dấu vùng mô hình chưa có dữ liệu.
7. **Lập kế hoạch có giới hạn:** chọn horizon, số candidate, penalty bất định và ràng buộc hành động phù hợp.
8. **Thử chính sách trong môi trường kiểm thử:** đo return, độ ổn định, tỷ lệ thất bại và vi phạm ràng buộc.
9. **Triển khai có giám sát:** bắt đầu ở phạm vi nhỏ, theo dõi sai lệch giữa dự đoán và kết quả thực, có cơ chế dừng hoặc quay lại chính sách an toàn.
10. **Cập nhật vòng tiếp theo:** bổ sung dữ liệu từ những vùng có sai số hoặc bất định cao, huấn luyện lại và đánh giá lại bằng tập kiểm thử được quản lý riêng.

Không nên coi việc giảm loss mô hình là điều kiện đủ để triển khai. Mục tiêu cuối cùng là chính sách hoạt động tốt trong môi trường thật; một mô hình có loss trung bình thấp vẫn có thể sai ở những tình huống hiếm nhưng có hậu quả lớn.

## 10. Lỗi thường gặp

| Lỗi | Vì sao nguy hiểm? | Cách khắc phục |
| --- | --- | --- |
| Chỉ học trạng thái kế tiếp, bỏ reward | Bộ lập kế hoạch không thể xếp hạng hành động theo mục tiêu thật. | Học reward hoặc kỳ vọng reward cùng mô hình chuyển tiếp. |
| Bỏ qua cờ kết thúc | Giá trị tương lai có thể bị cộng sau khi episode đã dừng. | Dự đoán termination hoặc dùng trạng thái hấp thụ có giá trị bằng 0. |
| Đánh giá chỉ bằng accuracy một bước | Không cho biết xác suất có được hiệu chuẩn hay rollout dài có ổn định không. | Đánh giá phân phối, reward, termination và sai số theo horizon. |
| Chia ngẫu nhiên từng transition | Dữ liệu tương quan của cùng episode có thể lọt vào cả train và test. | Chia theo episode, phiên chạy hoặc thời gian. |
| Lập kế hoạch quá xa với mô hình chưa kiểm chứng | Sai số nhỏ có thể đưa rollout sang vùng ngoài phân phối. | Giảm horizon, dùng MPC, đo uncertainty và kiểm tra rollout. |
| Tối ưu reward dự đoán mà bỏ qua bất định | Planner có thể khai thác lỗi mô hình. | Phạt bất định, giới hạn vùng hành động và đánh giá trong môi trường thật. |
| Xem dự đoán trung bình là toàn bộ phân phối | Bỏ qua các kết quả hiếm hoặc phương sai lớn. | Dùng mô hình xác suất/ensemble và báo cáo phân phối kết quả. |
| Gán giá trị cho cặp trạng thái-hành động chưa thấy mà không ghi nhận | Planner có thể chọn hành động chỉ vì giá trị mặc định tùy tiện. | Đánh dấu coverage, dùng prior rõ ràng hoặc hạn chế hành động chưa hỗ trợ. |
| Dùng cùng tập test để chỉnh chính sách | Kết quả test không còn là đánh giá độc lập. | Chọn mô hình và chính sách trên train/validation; giữ test cho lần đánh giá cuối. |
| Cho rằng MPC loại bỏ mọi sai số | MPC chỉ cập nhật kế hoạch sau khi có quan sát mới; mô hình vẫn có thể sai trong horizon. | Theo dõi sai số, giới hạn hành động và có cơ chế an toàn độc lập. |

## 11. Bài tập tự luyện

### Đề bài

**Bài 1 — Mô hình môi trường.** Một MDP có những thành phần nào? Giải thích ý nghĩa của \(P(s'\mid s,a)\), \(R(s,a,s')\) và \(\gamma\).

**Bài 2 — Ước lượng chuyển trạng thái.** Từ cặp \((s,a)\), dữ liệu ghi nhận 6 lần đến \(s_1\) và 4 lần đến \(s_2\). Tính hai xác suất chuyển theo ước lượng tần suất thực nghiệm.

**Bài 3 — Phần thưởng.** Với cùng \((s,a,s')\), ba phần thưởng quan sát là \(2,4,6\). Ước lượng phần thưởng trung bình có điều kiện.

**Bài 4 — Termination.** Vì sao bộ lập kế hoạch cần biết một transition có kết thúc episode hay không? Viết hạng tử bootstrap khi có xác suất kết thúc \(d(s,a,s')\).

**Bài 5 — Bellman.** Tại trạng thái \(B\), một hành động có hai kết quả: xác suất 0.8 đến trạng thái kết thúc với reward 5; xác suất 0.2 quay về \(A\) với reward -1. Cho \(\gamma=0.9\), \(V(A)=2\). Tính \(Q(B,a)\).

**Bài 6 — Horizon.** Nêu một lợi ích và một rủi ro khi tăng horizon từ 3 lên 20 bước trong bộ lập kế hoạch dùng mô hình học được.

**Bài 7 — Model exploitation.** Giải thích vì sao planner có thể chọn một hành động có return dự đoán cao nhưng kết quả thực tế kém.

**Bài 8 — Đánh giá.** Vì sao NLL/MAE một bước tốt chưa bảo đảm rollout 10 bước chính xác? Nêu ít nhất hai phép kiểm tra bổ sung.

**Bài 9 — Bất định.** Phân biệt aleatoric uncertainty và epistemic uncertainty. Ensemble bất đồng nhiều thường gợi ý loại nào?

**Bài 10 — MPC.** Mô tả quy trình receding-horizon và giải thích vì sao chỉ thực hiện hành động đầu tiên của chuỗi đã lập kế hoạch.

### Gợi ý đối chiếu

1. MDP gồm tập trạng thái, tập hành động, phân phối chuyển trạng thái, hàm reward và hệ số chiết khấu. \(P\) mô tả kết quả kế tiếp; \(R\) mô tả reward; \(\gamma\) điều chỉnh trọng số reward tương lai.
2. \(\hat P(s_1\mid s,a)=6/10=0.6\); \(\hat P(s_2\mid s,a)=4/10=0.4\).
3. Reward trung bình là \((2+4+6)/3=4\).
4. Nếu episode kết thúc thì không bootstrap giá trị tương lai. Hạng tử tương lai là \(\gamma(1-d(s,a,s'))\max_{a'}Q(s',a')\).
5. \(Q=0.8(5+0)+0.2(-1+0.9\times2)=4.16\).
6. Horizon dài có thể nhìn thấy reward/hậu quả xa hơn; rủi ro là sai số mô hình tích lũy và rollout đi vào vùng ngoài phân phối.
7. Planner tối ưu chính xác theo mô hình; nếu mô hình dự đoán quá lạc quan ở vùng ít dữ liệu, planner có thể tìm và khai thác vùng sai đó.
8. Sai số một bước không đo được sự thay đổi phân phối đầu vào qua rollout. Cần đo sai số theo horizon, so sánh phân phối trạng thái/reward, xác suất termination và tỷ lệ rollout ra khỏi vùng có dữ liệu.
9. Aleatoric là nhiễu vốn có của môi trường; epistemic là bất định do thiếu kiến thức về mô hình. Ensemble bất đồng lớn thường gợi ý epistemic uncertainty, nhưng phải hiệu chuẩn trên dữ liệu giữ lại.
10. Lập kế hoạch nhiều bước từ trạng thái thật, chọn chuỗi tốt nhất, thực hiện bước đầu, quan sát trạng thái thật mới rồi lập kế hoạch lại. Làm vậy giảm phụ thuộc vào dự đoán dài đã lỗi thời.

## Ghi nhớ

- Model-based RL học mô hình chuyển trạng thái, reward và có thể cả xác suất kết thúc để lập kế hoạch.
- Mô hình rời rạc có thể được ước lượng bằng đếm transition; mô hình liên tục thường dùng hồi quy hoặc mô hình xác suất.
- Bellman/value iteration, MPC và Dyna là những cách khai thác mô hình để cải thiện quyết định.
- Sai số một bước có thể làm rollout đi lệch phân phối; horizon càng dài càng cần kiểm tra kỹ độ chính xác.
- Đánh giá cần gồm dự đoán một bước, rollout nhiều bước, độ bất định và hiệu quả chính sách trong môi trường thật.
- Ensemble, penalty bất định, horizon giới hạn và thu thập dữ liệu có mục tiêu giúp giảm rủi ro model exploitation.
- Một mô hình tốt là phương tiện hỗ trợ chính sách; kết quả cuối cùng phải được kiểm tra trong môi trường mục tiêu.
