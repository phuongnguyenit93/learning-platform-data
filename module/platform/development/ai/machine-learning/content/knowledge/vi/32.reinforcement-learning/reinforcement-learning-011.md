# Đánh giá chính sách khác chính sách thu thập bằng importance sampling hoặc ước lượng hàm giá trị với giả định cùng độ bất định

Trong học tăng cường, một chính sách mới có thể trông hứa hẹn trên dữ liệu lịch sử nhưng việc triển khai trực tiếp để thử nghiệm có thể tốn kém hoặc rủi ro. **Off-policy evaluation (OPE)** ước lượng hiệu quả của một chính sách mục tiêu bằng dữ liệu được thu thập dưới một chính sách khác. Hai hướng thường dùng là **importance sampling (IS)**, điều chỉnh dữ liệu theo tỷ lệ xác suất hành động, và **ước lượng hàm giá trị**, xây dựng mô hình phần thưởng hoặc giá trị để dự đoán kết quả dưới chính sách mục tiêu.

Tiêu đề bài học giữ nguyên cụm “giả định cùng độ bất định” theo metadata của chương trình. Tuy nhiên, đây không phải thuật ngữ chuẩn hay điều kiện lý thuyết của OPE. Trong nội dung kỹ thuật, cụm này được diễn giải theo ý Prime xác nhận là **giả định hỗ trợ chung (common support), còn gọi là overlap hoặc coverage**: mọi hành động mà chính sách mục tiêu có thể chọn tại trạng thái liên quan phải có xác suất dương dưới chính sách thu thập. Không yêu cầu hai chính sách có “độ bất định” bằng nhau. Đối với importance sampling, ngoài hỗ trợ chung còn phải quan tâm propensity quá nhỏ, vì trọng số lớn làm ước lượng có phương sai cao. Các phương pháp dựa trên hàm giá trị lại phụ thuộc vào giả định của mô hình phần thưởng, chuyển trạng thái và khả năng khái quát hóa; có thể kết hợp chúng với IS bằng ước lượng doubly robust.

Bài thuộc chương **Học tăng cường**, tập trung vào đánh giá chính sách khác chính sách thu thập bằng importance sampling hoặc ước lượng hàm giá trị. Nội dung đi từ thiết lập dữ liệu offline, các giả định nhận dạng, công thức IS theo quỹ đạo và theo thời điểm, đến Direct Method, Fitted Q Evaluation, doubly robust, độ bất định của ước lượng và quy trình đánh giá an toàn trước triển khai.

## 1. Kết quả học tập

Sau bài học, người học có thể:

1. Phân biệt chính sách thu thập (behavior policy) và chính sách mục tiêu (target policy).
2. Xác định đại lượng cần ước lượng là expected return của chính sách mục tiêu.
3. Giải thích điều kiện common support/overlap/coverage và phân biệt nó với “cùng độ bất định”.
4. Tính importance ratio và ước lượng value bằng trajectory IS.
5. Phân biệt per-decision IS, weighted IS và các đánh đổi bias–variance.
6. Giải thích vì sao propensity nhỏ hoặc horizon dài làm trọng số và phương sai tăng.
7. Mô tả Direct Method và Fitted Q Evaluation (FQE).
8. Nêu các giả định và rủi ro khi dùng mô hình phần thưởng/chuyển trạng thái hoặc hàm Q.
9. Giải thích cách kết hợp mô hình giá trị với importance sampling bằng doubly robust.
10. Thiết kế đánh giá offline có holdout, khoảng tin cậy, kiểm tra coverage và quy trình ra quyết định có kiểm soát.

## 2. Bối cảnh đánh giá chính sách offline

Giả sử một hệ thống đề xuất hành động cho người dùng. Hệ thống hiện tại chọn hành động theo chính sách \(\mu\), ghi lại trạng thái, hành động và phần thưởng. Nhóm phát triển xây dựng chính sách mới \(\pi\) với mục tiêu cải thiện trải nghiệm hoặc kết quả dài hạn. Trước khi triển khai, nhóm muốn biết chính sách mới có thể hoạt động ra sao dựa trên log hiện có.

Nếu đưa \(\pi\) vào hệ thống để thu thập dữ liệu mới, nhóm sẽ phải chịu rủi ro của các hành động chưa được kiểm chứng. OPE tìm cách sử dụng dữ liệu do \(\mu\) tạo ra để ước lượng kết quả nếu \(\pi\) đã được dùng.

### 2.1. Hai chính sách có vai trò khác nhau

- **Behavior policy \(\mu(a\mid s)\):** xác suất chính sách thu thập chọn hành động \(a\) tại trạng thái \(s\). Chính sách này tạo ra log.
- **Target policy \(\pi(a\mid s)\):** chính sách đang được đánh giá. Đây là chính sách ta muốn ước lượng hiệu quả.

Nếu \(\pi=\mu\), đánh giá gần với việc tính return trung bình từ log. Nếu \(\pi\ne\mu\), cần điều chỉnh khác biệt trong cách chọn hành động hoặc dựa vào mô hình để ngoại suy.

### 2.2. Dữ liệu log

Một episode hoặc trajectory có dạng:

\[
\tau_i=(s_{i,0},a_{i,0},r_{i,0},s_{i,1},\ldots,s_{i,T_i}).
\]

Một bản ghi tối thiểu thường cần:

- Trạng thái hoặc context tại thời điểm quyết định;
- Hành động đã thực hiện;
- Phần thưởng quan sát;
- Trạng thái kế tiếp hoặc cờ kết thúc episode;
- Xác suất behavior policy đã chọn hành động đó;
- ID episode, thời điểm và phiên bản chính sách thu thập.

Xác suất behavior \(\mu(a_t\mid s_t)\), còn gọi là propensity, cần được log chính xác nếu có thể. Nếu chỉ lưu hành động mà không lưu xác suất chính sách đã chọn hành động, IS có thể không tính được trọng số đúng. Việc ước lượng lại propensity từ dữ liệu cũng đưa thêm sai số mô hình vào estimator.

### 2.3. OPE khác online policy evaluation

Online evaluation cho chính sách chạy thật trên môi trường, có thể dùng A/B test hoặc thử nghiệm có kiểm soát. OPE dùng log lịch sử để ước lượng trước khi triển khai.

OPE hữu ích để sàng lọc chính sách, so sánh ứng viên và phát hiện rủi ro. Nó không tự thay thế thử nghiệm online khi log không đủ coverage, môi trường thay đổi hoặc các giả định không đáng tin.

## 3. Mô hình hóa bài toán và đại lượng cần ước lượng

Xem môi trường là một Markov Decision Process (MDP):

\[
\mathcal{M}=(\mathcal{S},\mathcal{A},P,R,\gamma),
\]

trong đó:

- \(\mathcal{S}\): không gian trạng thái;
- \(\mathcal{A}\): không gian hành động;
- \(P(s'\mid s,a)\): xác suất chuyển sang trạng thái kế tiếp;
- \(R(s,a)\): phần thưởng kỳ vọng;
- \(\gamma\in[0,1)\): hệ số chiết khấu.

Với chính sách \(\pi\), return của một episode là:

\[
G(\tau)=\sum_{t=0}^{T-1}\gamma^t r_t.
\]

Đại lượng OPE thường quan tâm:

\[
V(\pi)=\mathbb{E}_{\tau\sim\pi}[G(\tau)].
\]

Kỳ vọng lấy theo các trajectory sẽ được tạo ra nếu dùng chính sách \(\pi\), với phân phối trạng thái ban đầu của quần thể mục tiêu.

### 3.1. Giá trị từ trạng thái ban đầu

Nếu các episode bắt đầu từ phân phối \(\rho_0(s)\), giá trị chính sách:

\[
V(\pi)=
\mathbb{E}_{s_0\sim\rho_0}
[V^\pi(s_0)].
\]

Khi so sánh hai chính sách, cần dùng cùng phân phối trạng thái ban đầu hoặc nêu rõ cách chuẩn hóa nếu hai tập log có phân phối ban đầu khác nhau.

### 3.2. Chính sách ngẫu nhiên và chính sách xác định

Với chính sách ngẫu nhiên, \(\pi(a\mid s)\) là phân phối xác suất trên hành động. Với chính sách xác định \(a=\pi(s)\), xác suất target policy bằng 1 cho hành động được chọn và 0 cho các hành động khác.

Chính sách xác định có thể làm vấn đề coverage rõ hơn: nếu behavior policy không bao giờ chọn hành động mà target policy chọn tại một trạng thái, log không chứa bằng chứng trực tiếp cho kết quả của hành động đó.

### 3.3. Đơn vị độc lập của dữ liệu

Trong RL, các bước trong cùng trajectory phụ thuộc nhau. Khi tính sai số chuẩn hoặc bootstrap, đơn vị lấy mẫu thường nên là episode hoặc đơn vị độc lập ở cấp cao hơn, thay vì xem mọi timestep là quan sát độc lập.

Nếu log có nhiều episode của cùng người dùng hoặc thiết bị, có thể cần bootstrap theo user/device để phản ánh sự phụ thuộc giữa episode.

## 4. Các giả định nhận dạng quan trọng

OPE không thể suy ra hiệu quả của mọi chính sách từ mọi bộ log. Cần xác định điều kiện mà dữ liệu quan sát có thể hỗ trợ ước lượng phản thực.

### 4.1. Common support, overlap và coverage

Điều kiện hỗ trợ chung yêu cầu rằng mọi hành động mà target policy có thể chọn trong vùng trạng thái liên quan đều có xác suất dương dưới behavior policy:

\[
\pi(a\mid s)>0
\quad\Longrightarrow\quad
\mu(a\mid s)>0.
\]

Điều kiện này thường được gọi là positivity, overlap hoặc coverage ở mức hành động. Trong bối cảnh trajectory, cần có hỗ trợ cho các chuỗi hành động mà target policy có thể tạo ra; chỉ có xác suất dương riêng lẻ ở một số trạng thái chưa chắc đủ nếu các trạng thái liên quan không xuất hiện trong log.

Ý nghĩa thực tế: nếu target policy chọn một hành động mà behavior policy chưa từng chọn tại trạng thái tương tự, dữ liệu không có cơ sở quan sát trực tiếp để đánh giá hành động đó. IS không thể tạo thông tin từ vùng không có hỗ trợ; mô hình giá trị có thể dự đoán nhưng phải ngoại suy dựa trên giả định.

### 4.2. “Cùng độ bất định” không phải giả định OPE

Cụm “cùng độ bất định” trong tiêu đề là cách diễn đạt không chuẩn cho điều kiện được bàn trong bài. OPE không yêu cầu entropy, variance hoặc mức bất định của hai chính sách phải bằng nhau.

Điều cần kiểm tra là **overlap/coverage của hành động**. Hai chính sách có thể có entropy khác nhau đáng kể mà vẫn thỏa common support. Ngược lại, hai chính sách có entropy giống nhau vẫn có thể không có overlap nếu chúng đặt xác suất lên các hành động khác nhau.

### 4.3. Propensity dương nhưng quá nhỏ

Common support chỉ yêu cầu xác suất dương, nhưng một propensity rất nhỏ vẫn gây vấn đề thực tiễn. Nếu:

\[
\mu(a\mid s)=0.001,\qquad
\pi(a\mid s)=0.5,
\]

thì importance ratio tại quyết định đó bằng 500. Một quan sát có trọng số rất lớn có thể chi phối ước lượng và làm phương sai tăng mạnh.

Do đó, cần xem phân phối propensity, tỷ lệ hành động target có propensity nhỏ, cực đại của importance weight và effective sample size. Điều kiện dương về mặt toán học không đồng nghĩa dữ liệu có đủ thông tin hữu ích trong mẫu hữu hạn.

### 4.4. Tính nhất quán và chất lượng log

Cần giả định hành động, trạng thái và phần thưởng trong log được ghi đúng định nghĩa; propensity tương ứng với chính sách thực sự đã tạo hành động; và reward được đo theo cùng quy tắc mà target policy sẽ chịu.

Nếu hệ thống có can thiệp thủ công, rule override, giới hạn an toàn hoặc chính sách thay đổi theo thời gian mà log không ghi nhận, xác suất behavior có thể sai. Điều này làm sai trọng số IS và có thể gây sai lệch cả các mô hình được huấn luyện từ log.

### 4.5. Không có nhiễu gây nhiễu chưa quan sát trong bài toán bandit

Trong contextual bandit, để diễn giải hành động được chọn như một cơ chế lựa chọn có thể điều chỉnh bằng propensity, thường cần giả định assignment của hành động độc lập với potential outcomes sau khi điều kiện hóa trên context đã ghi nhận.

Nếu người vận hành dùng thông tin riêng không có trong log để chọn hành động, propensity theo context quan sát có thể không đủ. Đây là vấn đề unobserved confounding.

Trong MDP, giả định Markov và tính đầy đủ của state cũng quan trọng: trạng thái cần chứa thông tin liên quan tới phần thưởng và chuyển trạng thái. Nếu thiếu lịch sử quan trọng, mô hình và propensity có điều kiện trên state ghi nhận có thể không mô tả đúng cơ chế thực.

### 4.6. Môi trường và quần thể mục tiêu

Cần xem xét tính ổn định của dynamics, reward, định nghĩa hành động và phân phối trạng thái giữa giai đoạn thu thập log và giai đoạn triển khai. Nếu sản phẩm, chính sách vận hành hoặc người dùng thay đổi đáng kể, OPE trên log cũ có thể không đại diện cho môi trường mới.

## 5. Importance sampling: điều chỉnh khác biệt chính sách

Importance sampling sử dụng tỷ lệ giữa xác suất target policy và behavior policy để tái trọng số các quan sát từ behavior distribution.

Tại một trạng thái \(s_t\), hành động đã quan sát \(a_t\) có importance ratio:

\[
w_t=
\frac{\pi(a_t\mid s_t)}
{\mu(a_t\mid s_t)}.
\]

Nếu một hành động được target policy ưu tiên hơn behavior policy, trọng số tăng. Nếu target policy ít chọn hành động đó hơn, trọng số giảm.

### 5.1. Trực giác

Giả sử behavior policy chọn hành động A với xác suất 0.2, còn target policy chọn A với xác suất 0.6 tại cùng trạng thái. Các bản ghi có hành động A cần được tăng trọng số theo tỷ lệ:

\[
w=\frac{0.6}{0.2}=3.
\]

Điều này không có nghĩa phần thưởng của từng bản ghi được nhân lên vì hành động tốt hơn; nó là phép hiệu chỉnh để mẫu có trọng số đại diện hơn cho cách target policy sẽ chọn hành động.

### 5.2. Trajectory importance ratio

Với một trajectory, giả sử điều kiện chuyển trạng thái và reward giống nhau khi điều kiện hóa trên state-action, tỷ lệ giữa xác suất sinh trajectory dưới target và behavior policy là tích các tỷ lệ hành động:

\[
\rho_{i,0:T-1}
=
\prod_{t=0}^{T-1}
\frac{\pi(a_{i,t}\mid s_{i,t})}
{\mu(a_{i,t}\mid s_{i,t})}.
\]

Đặt \(\rho_i\) là trọng số toàn trajectory. Ước lượng trajectory IS:

\[
\widehat V_{\mathrm{IS}}(\pi)
=
\frac{1}{n}
\sum_{i=1}^{n}
\rho_i G_i.
\]

Trong đó \(G_i\) là discounted return quan sát được của trajectory thứ \(i\).

### 5.3. Vì sao tích trọng số có thể rất lớn?

Nếu mỗi timestep có ratio trung bình lớn hơn 1, tích qua nhiều bước có thể tăng nhanh. Ngay cả khi ratio trung bình gần 1, độ phân tán của các tích có thể lớn.

Ví dụ, một trajectory có 20 bước và mỗi bước có ratio 2 thì trọng số toàn trajectory bằng \(2^{20}\). Đây là minh họa cực đoan, nhưng cho thấy vì sao horizon dài và policy khác nhau mạnh có thể khiến trajectory IS không ổn định.

### 5.4. IS không sửa được thiếu coverage

Nếu \(\mu(a\mid s)=0\) nhưng \(\pi(a\mid s)>0\), ratio không xác định. Không thể gán một trọng số hữu hạn để biến dữ liệu chưa từng quan sát thành bằng chứng cho hành động đó.

Đây là giới hạn nhận dạng, không chỉ là vấn đề số học. Cần giới hạn chính sách mục tiêu vào vùng được log hỗ trợ, thu thập dữ liệu có coverage tốt hơn hoặc dùng một mô hình ngoại suy với giả định được nêu rõ.

## 6. Per-decision importance sampling

Trajectory IS dùng tích ratio của toàn bộ episode để tái trọng số toàn bộ return. Cách này có thể tạo phương sai lớn vì phần thưởng ở thời điểm sớm bị nhân với cả các tỷ lệ hành động ở những thời điểm sau.

Per-decision importance sampling (PDIS) dùng tích ratio chỉ đến thời điểm phần thưởng được nhận:

\[
\rho_{i,0:t}
=
\prod_{k=0}^{t}
\frac{\pi(a_{i,k}\mid s_{i,k})}
{\mu(a_{i,k}\mid s_{i,k})}.
\]

Ước lượng:

\[
\widehat V_{\mathrm{PDIS}}(\pi)
=
\frac{1}{n}
\sum_{i=1}^{n}
\sum_{t=0}^{T_i-1}
\gamma^t\rho_{i,0:t}r_{i,t}.
\]

PDIS không đưa các quyết định tương lai vào trọng số của reward đã xảy ra trước đó. Trong nhiều bài toán, điều này có thể giảm phương sai so với trajectory IS, dù vẫn có thể tăng nhanh theo thời gian do tích ratio đến \(t\).

### 6.1. Khi nào PDIS hữu ích?

PDIS phù hợp khi phần thưởng được ghi theo từng bước và muốn tận dụng thông tin thời điểm. Nó đặc biệt có ý nghĩa khi horizon dài, vì reward ở bước sớm không cần chịu ảnh hưởng của các action ratio trong tương lai.

### 6.2. Hạn chế

PDIS vẫn phụ thuộc propensity chính xác và common support. Các trọng số tích lũy vẫn có thể rất lớn ở các timestep muộn. Cần theo dõi trọng số theo thời điểm và effective sample size từng bước, thay vì chỉ xem một con số tổng thể.


## 7. Weighted importance sampling và kiểm soát trọng số

Trajectory IS là estimator trung bình có trọng số chưa chuẩn hóa. Một biến thể thường dùng là **weighted importance sampling (WIS)**, còn gọi là self-normalized IS:

\[
\widehat V_{\mathrm{WIS}}(\pi)
=
\frac{\sum_{i=1}^{n}\rho_iG_i}
{\sum_{i=1}^{n}\rho_i}.
\]

WIS chuẩn hóa tổng trọng số về 1. Nó thường giảm độ nhạy với một số trọng số cực lớn, nhưng có thể có bias trong mẫu hữu hạn; dưới điều kiện thích hợp, estimator vẫn nhất quán khi kích thước mẫu tăng.

### 7.1. Weighted per-decision IS

Có thể chuẩn hóa trọng số riêng ở mỗi thời điểm:

\[
\widehat V_{\mathrm{WPDIS}}(\pi)
=
\sum_{t=0}^{H-1}\gamma^t
\frac{\sum_{i=1}^{n}\rho_{i,0:t}r_{i,t}}
{\sum_{i=1}^{n}\rho_{i,0:t}}.
\]

Cách này không dùng một mẫu số chung cho toàn bộ episode; mỗi timestep có phân phối trọng số tích lũy riêng. Cần xử lý thời điểm mà tổng trọng số bằng 0, vì điều đó cho thấy không có trajectory quan sát nào hỗ trợ phần reward đó.

### 7.2. Clipping hoặc truncation trọng số

Một cách giảm phương sai là giới hạn trọng số:

\[
\tilde\rho_i=\min(\rho_i,c),
\]

với \(c\) là ngưỡng clipping. Có thể áp dụng ở mức ratio từng bước hoặc trọng số tích lũy, nhưng phải ghi rõ cách làm vì hai cách không tương đương.

Clipping giảm ảnh hưởng của các trọng số rất lớn nhưng đưa thêm bias: những trajectory có trọng số cao bị đánh giá thấp hơn so với IS không clipping. Chọn \(c\) dựa trên validation hoặc phân tích độ nhạy, không chọn để làm kết quả trông đẹp hơn.

### 7.3. Effective sample size

Số mẫu hiệu dụng (ESS) ước lượng mức thông tin tương đương của một mẫu có trọng số:

\[
ESS=
\frac{\left(\sum_{i=1}^{n}w_i\right)^2}
{\sum_{i=1}^{n}w_i^2}.
\]

Nếu mọi trọng số bằng nhau, \(ESS=n\). Nếu một vài trọng số chi phối, ESS có thể rất nhỏ dù log có hàng nghìn trajectory.

ESS thấp là dấu hiệu estimator phụ thuộc vào rất ít trajectory. Cần báo cáo ESS cùng số trajectory ban đầu và phân phối trọng số; không diễn giải ESS như số quan sát độc lập chính xác trong mọi thiết kế.

### 7.4. Kiểm tra phân phối trọng số

Nên xem:

- Trung vị, phân vị cao và cực đại của ratio;
- Tỷ lệ propensity nhỏ dưới các ngưỡng đã chọn;
- ESS toàn trajectory và theo timestep;
- Tỷ lệ trọng số bị clipping;
- Mức đóng góp của một số trajectory lớn nhất;
- Độ nhạy kết quả khi thay ngưỡng clipping.

Nếu kết quả thay đổi mạnh khi điều chỉnh nhẹ clipping hoặc loại một trajectory, ước lượng chưa ổn định và cần thêm dữ liệu hoặc thu hẹp target policy.

## 8. Vì sao importance sampling có phương sai cao?

IS là estimator dựa trên trọng số. Phương sai cao thường xuất hiện khi target policy và behavior policy khác nhau mạnh, propensity nhỏ hoặc trajectory dài.

### 8.1. Propensity nhỏ

Nếu behavior policy hiếm khi chọn một hành động nhưng target policy chọn hành động đó thường xuyên, ratio lớn. Một reward cao hoặc thấp ở trajectory đó có thể làm thay đổi mạnh ước lượng.

Ví dụ:

\[
\mu(a\mid s)=0.01,\qquad
\pi(a\mid s)=0.5
\quad\Rightarrow\quad w=50.
\]

Nếu chỉ một vài quan sát có trọng số 50, estimator có thể gần như bị quyết định bởi chúng.

### 8.2. Horizon dài

Trajectory ratio là tích nhiều tỷ lệ. Các ratio nhỏ hoặc lớn tích lũy qua thời gian có thể tạo phân phối trọng số rất lệch. PDIS giảm việc áp dụng trọng số tương lai cho reward quá khứ nhưng vẫn chịu tích lũy theo thời gian.

### 8.3. Policy mismatch

Nếu target policy đặt xác suất lớn vào những hành động behavior policy hiếm khi chọn, dữ liệu có ít mẫu phù hợp để tái trọng số. Điều này vừa làm ESS giảm vừa làm phương sai tăng.

### 8.4. Propensity ước lượng sai

Nếu behavior policy không được log và phải ước lượng từ dữ liệu, mô hình propensity có thể sai do thiếu biến, drift hoặc đặc tả không phù hợp. Ratio dùng propensity sai có thể gây bias và phương sai lớn.

### 8.5. Cách giảm rủi ro

- Dùng PDIS hoặc WIS khi phù hợp;
- Kiểm tra coverage trước khi tính OPE;
- Tránh target policy quá xa behavior policy khi log không đủ hỗ trợ;
- Thu thập thêm dữ liệu với exploration có kiểm soát;
- Dùng clipping có phân tích độ nhạy;
- Kết hợp estimator dựa trên mô hình;
- Bootstrap theo episode để đo bất định;
- Báo cáo ESS và giới hạn kết luận khi ESS thấp.

Không có phép biến đổi trọng số nào tạo thêm dữ liệu cho hành động chưa từng được quan sát.

## 9. Ước lượng dựa trên hàm giá trị: Direct Method

Thay vì tái trọng số trajectory, một hướng khác là học mô hình phần thưởng hoặc hàm giá trị rồi tính kết quả dưới target policy. Nhóm phương pháp này thường được gọi là **Direct Method (DM)** hoặc model-based/value-model OPE tùy cách triển khai.

### 9.1. Mô hình phần thưởng và chuyển trạng thái

Có thể học:

\[
\hat R(s,a)\approx\mathbb{E}[r\mid s,a],
\]

và:

\[
\hat P(s'\mid s,a)\approx P(s'\mid s,a).
\]

Sau đó mô phỏng target policy trong mô hình đã học để ước lượng return. Cách này cần mô hình reward và dynamics đủ chính xác trên các trạng thái-hành động mà target policy sẽ thăm.

Sai số mô hình có thể tích lũy qua nhiều bước. Nếu target policy đi vào vùng ngoài dữ liệu log, mô hình có thể ngoại suy sai nhưng vẫn tạo ra dự đoán có vẻ hợp lý.

### 9.2. Hàm Q và hàm V

Hàm giá trị hành động dưới chính sách \(\pi\):

\[
Q^\pi(s,a)
=
\mathbb{E}_\pi
\left[
\sum_{k=0}^{T-t-1}\gamma^k r_{t+k}
\mid s_t=s,a_t=a
\right].
\]

Hàm giá trị trạng thái:

\[
V^\pi(s)
=
\sum_{a\in\mathcal{A}}
\pi(a\mid s)Q^\pi(s,a).
\]

Nếu có ước lượng \(\hat Q^\pi\), có thể tính:

\[
\hat V_{\mathrm{DM}}(\pi)
=
\frac{1}{n}\sum_{i=1}^{n}
\sum_a\pi(a\mid s_{i,0})\hat Q^\pi(s_{i,0},a),
\]

với các trạng thái ban đầu lấy từ quần thể mục tiêu. Đây là Direct Method dựa trên Q-value.

### 9.3. Ưu điểm và giới hạn

Ưu điểm:

- Không cần nhân các importance ratio qua toàn bộ trajectory;
- Có thể có phương sai thấp hơn IS;
- Có thể dùng dữ liệu để học cấu trúc reward/value và đánh giá nhiều chính sách;
- Tính toán nhanh sau khi đã fit mô hình.

Giới hạn:

- Bias nếu mô hình reward, dynamics hoặc Q sai;
- Có thể ngoại suy kém ở state-action ít dữ liệu;
- Kết quả phụ thuộc đặc trưng, kiến trúc và regularization;
- Validation theo log không tự phát hiện mọi sai số phản thực.

DM có thể ổn định về số học nhưng sai lệch có hệ thống nếu mô hình không đúng.

## 10. Fitted Q Evaluation (FQE)

FQE là phương pháp học hàm \(Q^\pi\) cho một chính sách mục tiêu cố định bằng cách lặp cập nhật hồi quy trên dữ liệu offline. FQE không cần trực tiếp ước lượng toàn bộ transition distribution nếu có các bộ chuyển tiếp state, action, reward, next_state trong log.

### 10.1. Phương trình Bellman cho target policy

Với một hàm Q hiện tại \(Q_k\), mục tiêu hồi quy:

\[
y_t^{(k)}
=
r_t+\gamma(1-d_t)
\sum_{a'}\pi(a'\mid s_{t+1})Q_k(s_{t+1},a'),
\]

trong đó \(d_t=1\) nếu episode đã kết thúc sau bước \(t\). Khi terminal, phần giá trị tương lai bằng 0.

Fit mô hình hồi quy \(Q_{k+1}(s_t,a_t)\) để dự đoán \(y_t^{(k)}\). Lặp đến khi hội tụ hoặc đạt số vòng cố định.

### 10.2. Các bước FQE

1. Khởi tạo một mô hình Q đơn giản hoặc hằng số;
2. Tạo target từ reward và giá trị kỳ vọng dưới target policy ở next state;
3. Fit mô hình hồi quy trên cặp state-action trong log;
4. Tính lại target bằng mô hình mới;
5. Lặp nhiều vòng;
6. Ước lượng giá trị chính sách bằng cách lấy trung bình \(V^\pi(s_0)\) trên trạng thái ban đầu.

FQE học giá trị của target policy, không học lại target policy. Chính sách \(\pi\) được cố định trong phép tính kỳ vọng trên hành động kế tiếp.

### 10.3. Giả định và giới hạn của FQE

FQE cần:

- Dữ liệu log bao phủ đủ state-action liên quan;
- State chứa thông tin cần thiết để dự đoán reward và dynamics;
- Hàm xấp xỉ Q đủ khả năng biểu diễn giá trị cần học;
- Tối ưu hồi quy và regularization phù hợp;
- Phân phối dữ liệu đánh giá gần với quần thể mục tiêu.

Nếu target policy chọn hành động không có trong log, FQE vẫn có thể xuất ra một giá trị do mô hình ngoại suy. Con số đó không có nghĩa dữ liệu đã xác nhận hành động ấy.

### 10.4. Tránh overfit trong FQE

Có thể dùng validation theo episode hoặc nhóm để chọn kiến trúc và regularization. Nên kiểm tra sai số Bellman, độ ổn định qua seed, hiệu quả trên vùng state-action có coverage và độ nhạy với cách biểu diễn.

Sai số Bellman nhỏ không bảo đảm OPE không bias: mô hình có thể fit tốt các chuyển tiếp quan sát nhưng sai ở vùng mà target policy sẽ đi tới.

## 11. Doubly robust: kết hợp IS và mô hình giá trị

IS phụ thuộc propensity và coverage; Direct Method phụ thuộc chất lượng mô hình giá trị. **Doubly robust (DR)** kết hợp dự đoán từ mô hình với phần hiệu chỉnh dựa trên importance weighting để tận dụng ưu điểm của cả hai hướng.

### 11.1. Trực giác

Mô hình giá trị cung cấp dự đoán cơ sở cho target policy. Phần residual giữa reward quan sát và dự đoán của mô hình được tái trọng số để điều chỉnh sai số mô hình trên những hành động đã được quan sát.

Nếu mô hình giá trị tốt, residual thường nhỏ và estimator ít phụ thuộc vào trọng số lớn. Nếu mô hình có sai số nhưng propensity được ước lượng đúng và coverage đủ, phần hiệu chỉnh có thể bù một phần sai lệch. Tính “doubly robust” có điều kiện và không miễn trừ yêu cầu coverage hay chất lượng dữ liệu.

### 11.2. Công thức DR cho contextual bandit

Với context \(x_i\), hành động \(a_i\), reward \(r_i\), behavior propensity \(\mu(a_i\mid x_i)\) và mô hình reward \(\hat q(x,a)\), estimator DR là:

\[
\widehat V_{\mathrm{DR}}
=
\frac{1}{n}\sum_{i=1}^{n}
\left[
\sum_a\pi(a\mid x_i)\hat q(x_i,a)
+
\frac{\pi(a_i\mid x_i)}
{\mu(a_i\mid x_i)}
\left(r_i-\hat q(x_i,a_i)\right)
\right].
\]

Thành phần thứ nhất là Direct Method. Thành phần thứ hai hiệu chỉnh residual của hành động thực tế bằng importance ratio.

### 11.3. DR cho chuỗi quyết định

Trong MDP, một dạng sequential DR dùng ước lượng \(\hat Q^\pi\), \(\hat V^\pi(s)=\sum_a\pi(a\mid s)\hat Q^\pi(s,a)\) và trọng số tích lũy:

\[
\widehat V_{\mathrm{SDR}}
=
\frac{1}{n}\sum_{i=1}^{n}
\left[
\hat V^\pi(s_{i,0})
+
\sum_{t=0}^{T_i-1}
\gamma^t\rho_{i,0:t}
\left(
r_{i,t}
+\gamma(1-d_{i,t})\hat V^\pi(s_{i,t+1})
-\hat Q^\pi(s_{i,t},a_{i,t})
\right)
\right].
\]

Biểu thức này minh họa cách kết hợp giá trị dự đoán với residual được tái trọng số. Các biến thể sequential DR có thể khác nhau về cách chuẩn hóa, ước lượng density ratio và xử lý terminal; khi triển khai cần xác định chính xác estimator và giả định đi kèm.

### 11.4. Khi nào DR có lợi?

DR đáng thử khi:

- Có thể xây dựng mô hình reward/Q hợp lý;
- Propensity được log hoặc ước lượng đáng tin;
- Có common support;
- IS thuần có phương sai cao;
- DM thuần có nguy cơ bias do mô hình.

DR không bảo đảm tốt hơn mọi estimator trên mọi bộ dữ liệu. Nếu propensity gần 0, residual correction vẫn có thể tạo trọng số lớn. Nếu cả mô hình và propensity đều sai, estimator có thể sai lệch đáng kể.

Trong thiết lập contextual bandit tiêu chuẩn, dưới các điều kiện regularity và overlap, estimator DR có thể nhất quán nếu mô hình reward hoặc mô hình propensity được đặc tả đúng. Với MDP nhiều bước, tính chất tương ứng phụ thuộc biến thể sequential DR, cách ước lượng các thành phần và các giả định bổ sung; không nên tự động suy rộng bảo đảm của công thức bandit sang mọi bài toán RL.


## 12. Đo độ bất định và độ tin cậy của ước lượng OPE

Một con số OPE không đủ để quyết định triển khai. Cần biết ước lượng biến động bao nhiêu theo mẫu, độ nhạy với giả định và liệu dữ liệu có đủ coverage.

### 12.1. Bootstrap theo episode

Vì các timestep trong một episode phụ thuộc nhau, nên bootstrap thường lấy mẫu lại toàn bộ episode thay vì lấy từng timestep độc lập:

1. Lấy ngẫu nhiên \(n\) episode có hoàn lại từ tập log;
2. Tính lại estimator OPE trên mẫu bootstrap;
3. Lặp nhiều lần;
4. Dùng phân vị của các ước lượng để lập khoảng tin cậy.

Nếu nhiều episode thuộc cùng một người dùng hoặc thiết bị, nên cân nhắc bootstrap theo cụm user/device để giữ cấu trúc phụ thuộc.

### 12.2. Khoảng tin cậy không bao gồm mọi sai số

Khoảng tin cậy bootstrap chủ yếu phản ánh biến thiên lấy mẫu theo dữ liệu và estimator đã chọn. Nó không tự bao gồm bias do:

- Thiếu common support;
- Propensity log sai hoặc mô hình propensity sai;
- Mô hình reward/Q sai;
- State thiếu thông tin;
- Drift giữa dữ liệu log và môi trường triển khai;
- Sai định nghĩa reward hoặc episode.

Vì vậy, một khoảng tin cậy hẹp không chứng minh OPE đúng nếu giả định nhận dạng bị vi phạm.

### 12.3. Cross-fitting khi ước lượng nuisance models

Nếu phải học propensity hoặc hàm giá trị từ chính dữ liệu OPE, có thể dùng cross-fitting:

1. Chia dữ liệu theo episode hoặc nhóm độc lập thành các fold;
2. Fit mô hình nuisance trên các fold còn lại;
3. Tạo dự đoán propensity/value cho fold đang giữ lại;
4. Ghép các dự đoán ngoài fold để tính estimator.

Cách này giảm nguy cơ estimator được đánh giá trên chính các mẫu đã dùng để fit nuisance model. Cross-fitting không sửa được thiếu coverage hoặc mô hình sai cấu trúc.

### 12.4. So sánh chính sách bằng chênh lệch giá trị

Nếu mục tiêu là biết chính sách mới có tốt hơn chính sách hiện tại hay không, đại lượng quan tâm có thể là:

\[
\Delta V=V(\pi_{\mathrm{new}})-V(\mu).
\]

Nên báo cáo cả ước lượng giá trị từng chính sách và chênh lệch, cùng khoảng bất định. Nếu có thể đánh giá trên cùng phân phối trạng thái ban đầu, việc so sánh sẽ dễ diễn giải hơn.

### 12.5. Phân tích độ nhạy

Thử các lựa chọn hợp lý và ghi lại mức thay đổi của kết quả:

- IS, PDIS, WIS và DR;
- Nhiều ngưỡng clipping;
- Nhiều mô hình Q hoặc reward;
- Các cách ước lượng propensity;
- Các ngưỡng loại vùng propensity rất nhỏ;
- Các phân đoạn trạng thái và thời gian.

Nếu kết luận đổi dấu giữa các cấu hình hợp lý, bằng chứng chưa đủ mạnh để quyết định triển khai.

## 13. Quy trình OPE thực tế

Một quy trình đánh giá chính sách offline có thể tổ chức như sau:

1. **Định nghĩa estimand:** reward, discount, horizon, phân phối trạng thái ban đầu và quần thể mục tiêu.
2. **Kiểm tra log:** state, action, reward, next_state, done, timestamp và propensity.
3. **Xác định behavior policy:** phiên bản chính sách, rule override và cơ chế exploration.
4. **Kiểm tra common support:** so sánh action support, propensity và vùng state mà target policy đi tới.
5. **Chia dữ liệu:** giữ holdout theo episode, nhóm hoặc thời gian phù hợp.
6. **Chọn estimator:** IS/PDIS/WIS, DM/FQE hoặc DR theo chất lượng log và mô hình.
7. **Fit nuisance models:** propensity, reward hoặc Q trên đúng phần train.
8. **Tính ước lượng:** ghi rõ estimator, clipping, normalization và các giả định.
9. **Đo bất định:** bootstrap theo episode/cụm và báo cáo ESS.
10. **Phân tích độ nhạy:** thay estimator, mô hình, ngưỡng và phân đoạn.
11. **So sánh baseline:** đánh giá target policy cùng behavior policy hoặc baseline đáng tin cậy.
12. **Quyết định triển khai:** chỉ thử nghiệm online có kiểm soát khi bằng chứng và biện pháp an toàn đáp ứng yêu cầu.

### 13.1. Checklist coverage

Với các trạng thái hoặc nhóm trạng thái quan trọng, cần hỏi:

- Target policy có chọn hành động mà behavior chưa từng chọn không?
- Có hành động target nào chỉ có vài quan sát hỗ trợ không?
- Propensity nhỏ nhất và các phân vị thấp là bao nhiêu?
- Có state-action region nào của target policy nằm ngoài dữ liệu log?
- Kết quả có bị chi phối bởi một vài trajectory không?
- Có sự khác biệt giữa các phiên bản behavior policy trong log không?

Nếu coverage kém, có thể giới hạn target policy trong vùng được hỗ trợ, thu thập thêm log với exploration an toàn hoặc báo kết quả là chưa nhận dạng được. Không nên dùng một estimator phức tạp để che giấu thiếu dữ liệu.

### 13.2. Khi nào ưu tiên estimator nào?

| Điều kiện dữ liệu | Estimator nên thử | Điểm cần kiểm tra |
|---|---|---|
| Propensity được log tốt, overlap tốt | IS hoặc PDIS | Trọng số, ESS và horizon |
| Trọng số có đuôi dài | WIS/weighted PDIS | Bias hữu hạn mẫu và độ nhạy |
| Mô hình reward/Q đáng tin, IS variance lớn | DM/FQE | Sai số mô hình và extrapolation |
| Có cả propensity và mô hình giá trị | Doubly robust | Coverage, residual và nuisance model |
| Target policy lệch xa behavior | Chưa nên kết luận từ log hiện tại | Thiếu overlap, cần thêm dữ liệu |
| Log không có propensity và khó tái dựng | FQE/DM có điều kiện | Giả định mô hình mạnh và giới hạn kết luận |

Không có một estimator luôn tốt nhất. Nên dùng nhiều estimator phù hợp và kiểm tra xem kết luận có nhất quán hay không.

## 14. Ví dụ tính toán IS, WIS và ESS

Giả sử có ba trajectory từ behavior policy. Return đã chiết khấu lần lượt là 10, 4 và 8; importance weight toàn trajectory lần lượt là 1, 2 và 0.5.

| Trajectory | Return \(G_i\) | Weight \(\rho_i\) | \(\rho_iG_i\) |
|---|---:|---:|---:|
| 1 | 10 | 1.0 | 10 |
| 2 | 4 | 2.0 | 8 |
| 3 | 8 | 0.5 | 4 |

Trajectory IS:

\[
\widehat V_{\mathrm{IS}}
=
\frac{10+8+4}{3}
=
7.33.
\]

Weighted IS:

\[
\widehat V_{\mathrm{WIS}}
=
\frac{10+8+4}{1+2+0.5}
=
6.29.
\]

Effective sample size:

\[
ESS=
\frac{(1+2+0.5)^2}{1^2+2^2+0.5^2}
=
\frac{12.25}{5.25}
\approx 2.33.
\]

Mặc dù có ba trajectory, trọng số không đồng đều làm ESS thấp hơn ba. Ví dụ nhỏ này chỉ minh họa cách tính, không đủ để đánh giá độ tin cậy thống kê.

### 14.1. Một propensity rất nhỏ

Nếu tại một trạng thái:

\[
\pi(a\mid s)=0.5,\qquad \mu(a\mid s)=0.01,
\]

thì:

\[
w=\frac{0.5}{0.01}=50.
\]

Nếu trajectory chứa hành động này có reward bất thường, đóng góp của nó có thể chi phối estimator. Clipping trọng số có thể giảm biến động nhưng đưa bias; cần báo cáo cả kết quả không clipping và phân tích độ nhạy.

### 14.2. Diễn giải kết quả đúng mức

Không kết luận rằng WIS “đúng hơn” IS chỉ vì con số nhỏ hơn hoặc ổn định hơn. WIS tự chuẩn hóa trọng số nên có đặc tính bias/variance khác. Cần so sánh trên nhiều lần bootstrap, xem ESS, overlap và tính nhất quán với FQE/DR nếu có.


## 15. Ví dụ Python: tính IS, WIS và ESS

Ví dụ dùng ba trajectory với hai quyết định mỗi trajectory. Mảng propensity lưu xác suất của **hành động thực tế đã được chọn** theo target policy và behavior policy. Trong dữ liệu thật, các xác suất này phải được ghi hoặc ước lượng theo đúng state/context tại từng thời điểm.

```python
import numpy as np

target_action_probs = np.array([
    [0.60, 0.50],
    [0.40, 0.50],
    [0.50, 1.00],
])

behavior_action_probs = np.array([
    [0.60, 0.50],
    [0.20, 0.50],
    [1.00, 1.00],
])

discounted_returns = np.array([10.0, 4.0, 8.0])

if np.any(behavior_action_probs <= 0):
    raise ValueError("Propensity của hành động đã log phải dương.")

step_ratios = target_action_probs / behavior_action_probs
trajectory_weights = np.prod(step_ratios, axis=1)

is_value = np.mean(trajectory_weights * discounted_returns)

weight_sum = trajectory_weights.sum()
if weight_sum == 0:
    raise ValueError("Không có trajectory hỗ trợ target policy.")

wis_value = np.sum(
    trajectory_weights * discounted_returns
) / weight_sum

effective_sample_size = (
    weight_sum ** 2
    / np.sum(trajectory_weights ** 2)
)

print("Trajectory weights:", trajectory_weights)
print("IS estimate:", is_value)
print("WIS estimate:", wis_value)
print("ESS:", effective_sample_size)
```

Kết quả mong đợi:

- Trọng số trajectory: [1.0, 2.0, 0.5];
- IS xấp xỉ `7.33`;
- WIS xấp xỉ `6.29`;
- ESS xấp xỉ `2.33`.

Đoạn code minh họa trường hợp các propensity đã có và dương. Nếu target policy đặt xác suất dương lên hành động mà behavior policy có xác suất 0, không thể thay giá trị 0 bằng một epsilon tùy tiện rồi coi như đã khắc phục coverage. Cần đánh dấu vùng không được hỗ trợ và xử lý ở cấp thiết kế chính sách/dữ liệu.

## 16. Ví dụ Python: khung Fitted Q Evaluation

Ví dụ sau minh họa FQE cho không gian hành động rời rạc và trạng thái đã được biểu diễn thành vector số. Hàm `policy_probs(states)` phải trả ma trận xác suất target policy có kích thước số mẫu × số hành động. Dữ liệu đầu vào gồm các transition đã log.

Đây là khung thực hành để hiểu vòng lặp Bellman regression. Với dữ liệu thật, cần chia train/validation theo episode hoặc nhóm, chọn mô hình và siêu tham số bằng validation, đồng thời kiểm tra coverage trước khi tin vào kết quả.

```python
import numpy as np
from sklearn.ensemble import ExtraTreesRegressor

def state_action_features(states, actions, n_actions):
    states = np.asarray(states, dtype=float)
    actions = np.asarray(actions, dtype=int)
    action_features = np.eye(n_actions)[actions]
    return np.concatenate([states, action_features], axis=1)

def fitted_q_evaluation(
    states,
    actions,
    rewards,
    next_states,
    dones,
    initial_states,
    policy_probs,
    n_actions,
    gamma=0.99,
    n_iterations=20,
):
    states = np.asarray(states, dtype=float)
    next_states = np.asarray(next_states, dtype=float)
    actions = np.asarray(actions, dtype=int)
    rewards = np.asarray(rewards, dtype=float)
    dones = np.asarray(dones, dtype=float)

    x_sa = state_action_features(states, actions, n_actions)
    targets = rewards.copy()

    q_model = ExtraTreesRegressor(
        n_estimators=200,
        min_samples_leaf=5,
        random_state=42,
        n_jobs=-1,
    )

    for _ in range(n_iterations):
        q_model.fit(x_sa, targets)

        q_next = np.column_stack([
            q_model.predict(
                state_action_features(
                    next_states,
                    np.full(len(next_states), action_id),
                    n_actions,
                )
            )
            for action_id in range(n_actions)
        ])

        next_policy_probs = policy_probs(next_states)
        next_values = np.sum(next_policy_probs * q_next, axis=1)

        targets = rewards + gamma * (1.0 - dones) * next_values

    q_model.fit(x_sa, targets)

    q_initial = np.column_stack([
        q_model.predict(
            state_action_features(
                initial_states,
                np.full(len(initial_states), action_id),
                n_actions,
            )
        )
        for action_id in range(n_actions)
    ])

    initial_policy_probs = policy_probs(initial_states)
    initial_values = np.sum(
        initial_policy_probs * q_initial,
        axis=1,
    )

    return float(np.mean(initial_values)), q_model
```

Diễn giải:

- Mỗi mẫu huấn luyện là cặp state-action đã xuất hiện trong log;
- Target Bellman gồm reward quan sát và giá trị kỳ vọng ở next state theo target policy;
- Khi `done=1`, phần giá trị tương lai bị loại;
- Mô hình hồi quy xấp xỉ \(Q^\pi(s,a)\);
- Giá trị cuối được tính bằng kỳ vọng Q theo target policy trên các initial state.

### 16.1. Giới hạn của ví dụ FQE

- Ví dụ giả định action space rời rạc và mã hóa one-hot;
- State phải được chuyển thành vector số phù hợp;
- Hàm target policy phải trả xác suất hợp lệ và cùng thứ tự action;
- Extra Trees là một lựa chọn mô hình minh họa, không phải estimator tối ưu cho mọi dữ liệu;
- FQE không tự kiểm tra common support;
- Dữ liệu thiếu action của target policy có thể khiến Q model ngoại suy không đáng tin;
- Chưa có cross-fitting, bootstrap hoặc tuning trong đoạn code rút gọn.

Trong triển khai, hãy đánh giá độ nhạy theo model class, độ sâu/cỡ lá, số vòng FQE, preprocessing và tập dữ liệu. Không dùng test để chọn những cấu hình này.

## 17. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Nhầm behavior policy với target policy | Tính sai propensity ratio | Ghi rõ chính sách tạo log và chính sách được đánh giá |
| Hiểu “cùng độ bất định” là entropy hai chính sách phải bằng nhau | Áp đặt điều kiện không thuộc OPE | Dùng thuật ngữ common support/overlap/coverage |
| Chỉ kiểm tra propensity dương | Bỏ qua propensity quá nhỏ và variance lớn | Xem phân phối ratio, ESS và đóng góp trajectory |
| Dùng IS khi behavior propensity bằng 0 | Ratio không xác định, thiếu nhận dạng | Không ngoại suy bằng cách thay 0 bằng epsilon |
| Nhân trọng số toàn trajectory cho mọi reward | Phương sai cao hơn cần thiết ở reward sớm | Cân nhắc PDIS |
| Chỉ báo cáo WIS vì con số ổn định | Bỏ qua bias hữu hạn mẫu | Báo cáo estimator, ESS và sensitivity |
| Clipping mà không ghi ngưỡng | Không thể tái lập và che giấu bias | Nêu ngưỡng, cách clipping và phân tích độ nhạy |
| Coi FQE là không cần coverage | Mô hình ngoại suy ngoài log | Kiểm tra state-action support và đánh dấu extrapolation |
| Chỉ dùng Direct Method | Bias nếu mô hình giá trị sai | So sánh IS/DR và kiểm tra model assumptions |
| Cho rằng doubly robust không cần giả định | Bỏ qua overlap và sai số cả hai thành phần | Nêu rõ propensity, value model và điều kiện hỗ trợ |
| Xem timestep là độc lập khi bootstrap | Khoảng tin cậy quá hẹp | Bootstrap theo episode hoặc cluster phù hợp |
| Dùng test để chọn clipping/model | Test bị rò rỉ vào phát triển | Dùng validation, khóa quy trình rồi mới test |
| Chỉ nhìn một ước lượng điểm | Không thấy độ bất định và độ nhạy | Báo cáo CI, ESS, coverage và estimator khác |
| Bỏ qua phiên bản behavior policy | Trộn dữ liệu do các cơ chế khác nhau tạo ra | Log policy version, override và thời gian |

## 18. Bài tập tự luyện

### Bài 1 – Phân biệt hai chính sách và common support

Tại một trạng thái \(s\), có ba hành động A, B, C. Behavior policy có:

\[
\mu(\cdot\mid s)=(0.7,0.3,0),
\]

target policy có:

\[
\pi(\cdot\mid s)=(0.2,0.5,0.3).
\]

1. Chính sách nào tạo ra dữ liệu log?
2. Tính importance ratio cho hành động A và B.
3. Điều kiện common support có được thỏa mãn không?
4. Vì sao không thể đánh giá trực tiếp phần xác suất 0.3 mà target policy dành cho C từ log này?
5. Việc hai chính sách có entropy gần nhau có giải quyết được vấn đề không?

### Bài 2 – Tính trajectory IS và WIS

Có ba trajectory với return đã chiết khấu:

\[
G=(10,4,8)
\]

và importance weight:

\[
\rho=(1,2,0.5).
\]

1. Tính trajectory IS.
2. Tính WIS.
3. Tính ESS.
4. Vì sao ESS nhỏ hơn số trajectory?
5. Nêu một rủi ro nếu trajectory có trọng số 2 mang reward rất bất thường.

### Bài 3 – Propensity nhỏ và clipping

Tại một quyết định, target policy có xác suất 0.6 cho hành động được log, còn behavior policy có xác suất 0.01.

1. Tính importance ratio.
2. Nếu clipping tại \(c=10\), trọng số được dùng là bao nhiêu?
3. Clipping làm thay đổi bias và variance theo hướng nào?
4. Vì sao clipping không sửa được trường hợp behavior propensity bằng 0?
5. Cần báo cáo thêm chỉ số nào để biết estimator còn dựa vào đủ dữ liệu?

### Bài 4 – Direct Method và FQE

Một nhóm dùng FQE để đánh giá target policy. Validation Bellman error thấp nhưng target policy thường chọn một số hành động rất hiếm trong log.

1. Vì sao Bellman error thấp chưa đủ chứng minh OPE đáng tin?
2. Mô hình Q có thể gặp rủi ro gì ở state-action ít dữ liệu?
3. Cần kiểm tra coverage và phân phối state-action như thế nào?
4. Vì sao nên so sánh FQE với IS hoặc DR nếu propensity có sẵn?
5. Nêu một cách chia dữ liệu để hạn chế overfit khi chọn kiến trúc FQE.

### Bài 5 – Chọn estimator và ra quyết định

Một hệ thống có propensity được log, nhưng nhiều hành động target có propensity dưới 0.005. IS có ESS rất thấp; FQE ổn định hơn nhưng mô hình reward có sai số ở nhóm trạng thái hiếm.

1. Có nên kết luận target policy tốt hơn behavior policy chỉ từ FQE không?
2. Đề xuất cách dùng DR và những giả định phải kiểm tra.
3. Nêu các biện pháp cải thiện dữ liệu hoặc giới hạn target policy.
4. Thiết kế bootstrap và sensitivity analysis phù hợp.
5. Khi nào nên từ chối kết luận OPE và yêu cầu thêm dữ liệu?

<details>
<summary>Đáp án và gợi ý tự đối chiếu</summary>

**Bài 1.** Behavior policy \(\mu\) tạo log. Ratio cho A là \(0.2/0.7\approx0.286\), cho B là \(0.5/0.3\approx1.667\). Common support không thỏa vì target policy chọn C với xác suất 0.3 trong khi behavior policy có xác suất 0. Entropy hai chính sách không tạo ra dữ liệu cho C; “cùng độ bất định” không phải điều kiện thay thế overlap.

**Bài 2.** IS bằng \((1\cdot10+2\cdot4+0.5\cdot8)/3=22/3\approx7.33\). WIS bằng \(22/(1+2+0.5)\approx6.29\). ESS bằng \(3.5^2/(1+4+0.25)\approx2.33\). Trọng số không đồng đều khiến một số trajectory có ảnh hưởng lớn hơn. Reward bất thường trên trajectory trọng số 2 có thể kéo ước lượng đáng kể.

**Bài 3.** Ratio bằng \(0.6/0.01=60\); clipping ở 10 thay trọng số bằng 10. Clipping thường giảm variance nhưng thêm bias. Khi propensity bằng 0, không có dữ liệu hỗ trợ hành động; clipping không tạo ra quan sát bị thiếu. Cần xem ESS, phân phối ratio, tỷ lệ bị clipping và số trajectory hỗ trợ.

**Bài 4.** Bellman error chỉ đo độ khớp mục tiêu hồi quy trên phân phối dữ liệu được quan sát, không bảo đảm ngoại suy đúng ở vùng hiếm. Q model có thể dự đoán sai hoặc quá tự tin ở action thiếu coverage. Kiểm tra tần suất state-action, propensity và khoảng cách tới vùng train. So sánh IS/DR giúp nhận diện sự phụ thuộc vào mô hình, dù IS có thể variance lớn. Chia theo episode hoặc nhóm; fit FQE trên fold train và đánh giá lựa chọn trên fold validation riêng.

**Bài 5.** Không nên kết luận chỉ từ FQE vì sai số mô hình ở trạng thái hiếm có thể chi phối target policy. DR có thể kết hợp Q model và propensity, nhưng vẫn cần common support, propensity đáng tin và state đủ thông tin. Có thể giới hạn target policy, thu thập thêm exploration an toàn, tăng dữ liệu cho hành động hiếm hoặc chọn chính sách gần behavior hơn. Bootstrap theo episode/cluster, so sánh IS/PDIS/WIS/FQE/DR, thay clipping và mô hình Q. Nếu coverage thiếu nghiêm trọng hoặc kết quả đổi dấu theo giả định hợp lý, nên báo chưa đủ bằng chứng và yêu cầu thêm dữ liệu.

</details>

## 19. Mẫu đặc tả thí nghiệm Off-policy Evaluation

| Thành phần | Nội dung cần ghi |
|---|---|
| Mục tiêu | Chính sách cần đánh giá và quyết định dự kiến |
| Môi trường | MDP/contextual bandit, state, action, reward, horizon, discount |
| Target policy | Phiên bản, xác suất hành động và ngày đóng băng |
| Behavior policy | Phiên bản tạo log, propensity và rule override |
| Dữ liệu | Episode, thời gian, nhóm, initial-state distribution |
| Logging | State/action/reward/next_state/done và propensity |
| Common support | Định nghĩa overlap, vùng thiếu coverage và tiêu chí kiểm tra |
| Propensity | Được log hay ước lượng, mô hình và validation |
| Estimator | IS, PDIS, WIS, DM, FQE hoặc DR |
| Trọng số | Cách tính ratio, clipping, normalization và ngưỡng |
| Value model | Kiến trúc Q/reward, feature, regularization và số vòng |
| Validation | Chia theo episode, group hoặc thời gian |
| Bất định | Bootstrap unit, số lần lặp và confidence interval |
| Chẩn đoán | ESS, weight tail, propensity nhỏ, Bellman error |
| Sensitivity | Estimator, clipping, model class và phân đoạn |
| Baseline | Behavior policy hoặc chính sách tham chiếu |
| Giới hạn | Confounding, state thiếu, drift, extrapolation |
| Quyết định | Điều kiện tiếp tục, giới hạn rollout và giám sát |
| Tái lập | Snapshot log, code, seed, policy/model version |

**Nguyên tắc cốt lõi:** OPE dùng log từ behavior policy để ước lượng giá trị của target policy. Importance sampling cần propensity và common support; propensity rất nhỏ hoặc horizon dài làm trọng số biến động và phương sai tăng. Direct Method/FQE có thể giảm phương sai nhưng phụ thuộc mô hình reward/value và khả năng dự đoán ở vùng target policy đi tới. Doubly robust kết hợp mô hình với hiệu chỉnh IS, song vẫn cần coverage và log đáng tin. Không yêu cầu hai chính sách có cùng entropy hay cùng độ bất định; hãy báo cáo overlap, ESS, khoảng tin cậy và phân tích độ nhạy trước khi dùng OPE làm căn cứ triển khai.
