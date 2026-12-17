# Học bắt chước bằng behavior cloning từ dữ liệu minh họa và kiểm tra sai số tích lũy khi chính sách rời phân phối chuyên gia

> **Chương:** Học tăng cường sâu  
> **Module:** AI_DEEP_LEARNING — thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Mô tả behavior cloning (BC) như một bài toán học có giám sát từ các cặp trạng thái/quan sát và hành động chuyên gia.
2. Xây dựng tập demonstrations từ trajectory và xác định rõ observation, action, episode boundary cùng điều kiện kết thúc.
3. Chọn loss phù hợp cho action rời rạc, liên tục hoặc đa mode.
4. Giải thích khác biệt giữa phân phối trạng thái của chuyên gia và phân phối trạng thái do chính sách BC tạo ra khi rollout.
5. Phân tích vì sao lỗi hành động nhỏ có thể làm chính sách đi vào trạng thái chưa xuất hiện trong dữ liệu minh họa.
6. Phân biệt action prediction error trên dữ liệu offline với task performance trong closed-loop evaluation.
7. Thiết kế kiểm thử theo horizon, episode, môi trường và mức độ lệch khỏi phân phối demonstrations.
8. Cài đặt baseline PyTorch cho discrete và continuous behavior cloning.
9. Đánh giá success rate, cumulative reward/cost, intervention, recovery và lỗi theo thời gian.
10. Đề xuất cách giảm covariate shift, bổ sung dữ liệu phục hồi và dùng DAgger khi có thể truy vấn chuyên gia.

## 1. Behavior cloning trong học bắt chước

Học bắt chước (imitation learning) tìm cách xây dựng chính sách bằng cách học từ hành vi của một chuyên gia hoặc một nguồn demonstrations. Trong **behavior cloning**, ta coi hành động chuyên gia là target supervised cho trạng thái hoặc quan sát tương ứng.

Một chính sách có dạng:

\[
a_t\sim\pi_\theta(\cdot\mid s_t)
\]

hoặc trong môi trường quan sát một phần:

\[
a_t\sim\pi_\theta(\cdot\mid o_t),
\]

trong đó:
- \(s_t\): trạng thái môi trường, có thể không quan sát trực tiếp.
- \(o_t\): observation mà agent thực sự nhận được.
- \(a_t\): hành động.
- \(\pi_\theta\): chính sách tham số hóa bởi mạng nơ-ron.

Tập demonstrations gồm các trajectory:

\[
\mathcal D_E=
\{\tau_i\}_{i=1}^{N},\qquad
\tau_i=(o_0,a_0,o_1,a_1,\ldots,o_{T_i}).
\]

BC học một hàm ánh xạ observation sang action bằng cách giảm lỗi dự đoán trên dữ liệu chuyên gia. Khi huấn luyện xong, chính sách được chạy trong môi trường và tự quyết định hành động ở mỗi bước.

### 1.1. Ví dụ

Một robot gắp vật thể được điều khiển bởi người vận hành. Dữ liệu minh họa có:
- Ảnh camera và trạng thái khớp robot.
- Hành động điều khiển vận tốc hoặc vị trí đầu gắp.
- Cờ báo gripper đang mở/đóng.
- Trạng thái kết thúc khi gắp thành công hoặc thất bại.

BC học từ các cặp quan sát–hành động này. Khi triển khai, robot không nhận nhãn hành động đúng từ chuyên gia ở mỗi bước; nó phải dùng hành động dự đoán của chính mình. Vì thế, chất lượng rollout phụ thuộc cả độ chính xác từng bước lẫn khả năng xử lý các trạng thái mà chính sách tự tạo ra.

### 1.2. BC là một dạng imitation learning

BC là cách trực tiếp và đơn giản để học bắt chước. Các phương pháp imitation learning khác có thể:
- Truy vấn chuyên gia tại trạng thái do chính sách hiện tại tạo ra.
- Tối ưu một objective phân biệt quỹ đạo chuyên gia và quỹ đạo policy.
- Học reward từ demonstrations rồi tối ưu policy.
- Kết hợp demonstrations với reinforcement learning.

BC có ưu điểm dễ triển khai và tận dụng supervised learning ổn định. Hạn chế cốt lõi là dữ liệu huấn luyện thường được lấy dưới hành vi chuyên gia, còn khi chạy policy sẽ gặp phân phối trạng thái khác.

## 2. MDP và dữ liệu minh họa

Một môi trường ra quyết định tuần tự thường được mô tả bằng Markov Decision Process:

\[
\mathcal M=(\mathcal S,\mathcal A,P,r,\gamma,\rho_0),
\]

với:
- \(\mathcal S\): tập trạng thái.
- \(\mathcal A\): tập hành động.
- \(P(s'\mid s,a)\): động lực chuyển trạng thái.
- \(r(s,a)\): reward hoặc cost.
- \(\gamma\): discount factor.
- \(\rho_0\): phân phối trạng thái ban đầu.

Chuyên gia tạo trajectory bằng cách tương tác với môi trường. BC thường không cần dùng reward để tối ưu loss; reward vẫn hữu ích để đánh giá hiệu quả cuối cùng.

### 2.1. State và observation

Trong môi trường fully observable, observation có thể gần tương đương state. Trong môi trường partially observable, observation chỉ chứa một phần thông tin:
- Ảnh camera không trực tiếp cho biết vận tốc vật thể.
- Audio frame không cho biết toàn bộ ngữ cảnh hội thoại.
- Sensor có noise và độ trễ.
- Một quan sát đơn lẻ không thể phân biệt hai trạng thái có lịch sử khác nhau.

Khi policy cần lịch sử, input có thể là stack observations, chuỗi frame hoặc hidden state của recurrent network. Không nên dùng state nội bộ của simulator trong huấn luyện nếu khi triển khai agent chỉ có observation.

### 2.2. Action và action semantics

Cần ghi rõ action là:
- Discrete action ID.
- Vector điều khiển liên tục.
- Setpoint hoặc target position.
- Delta action so với trạng thái hiện tại.
- Action chunk gồm nhiều bước.
- Lệnh cấp cao được controller thấp hơn thực thi.

Nếu semantics action khác nhau giữa demonstrations và simulator, loss có thể giảm nhưng hành vi thực tế vẫn sai.

### 2.3. Episode boundaries

Mỗi trajectory cần lưu:
- Observation tại từng bước.
- Expert action tương ứng.
- Terminal flag.
- Truncation/time-limit flag.
- Reward/cost nếu có.
- Environment seed và metadata cần thiết.
- Phiên bản expert/controller.

Không ghép cuối episode này với đầu episode khác thành một chuỗi liên tục. Với recurrent policy, phải reset hidden state tại ranh giới episode.

## 3. Tạo tập demonstrations có chất lượng

Dữ liệu BC thường được thu thập bằng:
- Teleoperation.
- Expert controller hoặc planner.
- Người vận hành làm nhiệm vụ.
- Policy đã được xác minh.
- Bộ dữ liệu trajectory được ghi từ hệ thống thực.

### 3.1. Bao phủ các tình huống quan trọng

Một tập demonstrations tốt cần có:
- Nhiều trạng thái ban đầu.
- Các biến thể môi trường.
- Tình huống thường gặp và tình huống khó.
- Trạng thái gần biên an toàn.
- Các pha bắt đầu, tiến hành, kết thúc.
- Trường hợp recovery sau sai lệch nhỏ.

Nếu dữ liệu chỉ có trajectory thành công trong điều kiện lý tưởng, policy có thể không biết xử lý khi vật thể lệch vị trí, robot bị trượt hoặc người đi đường xuất hiện bất ngờ.

### 3.2. Chất lượng nhãn hành động

Expert action không phải lúc nào cũng hoàn hảo:
- Người vận hành có phản xạ và độ trễ.
- Controller có thể tạo lệnh rung hoặc nhiễu.
- Một observation có thể tương ứng nhiều hành động hợp lệ.
- Action có thể bị giới hạn bởi giao diện teleoperation.
- Các expert khác nhau có phong cách khác nhau.

Nên kiểm tra outliers, action discontinuities, timestamp alignment và consistency giữa observation/action. Không tự động xóa mọi hành động khác biệt; có thể đó là chiến lược hợp lệ trong trạng thái cụ thể.

### 3.3. Đồng bộ thời gian

Với dữ liệu sensor đa nguồn, observation và action phải được căn theo thời điểm:
- Camera frame timestamp.
- Robot state timestamp.
- Lệnh điều khiển timestamp.
- Sensor latency.
- Sampling rate.

Nếu action bị gán lệch một hoặc nhiều bước, BC sẽ học target sai. Với control nhanh, một độ trễ nhỏ có thể làm thay đổi đáng kể hành vi.

### 3.4. Cân bằng dữ liệu

Nếu phần lớn trajectory ở trạng thái bình thường và rất ít ở trạng thái nguy hiểm, loss trung bình có thể ưu tiên hành vi phổ biến. Có thể:
- Lấy mẫu cân bằng theo scenario.
- Reweight samples.
- Oversample recovery states.
- Báo metric riêng cho rare states.
- Bổ sung demonstrations có mục tiêu.

Cân bằng phải phản ánh rủi ro và tần suất deployment; oversample quá mức có thể làm policy phản ứng thái quá với tình huống hiếm.

## 4. Objective của behavior cloning

BC tối ưu lỗi giữa action dự đoán và action chuyên gia trên phân phối dữ liệu minh họa.

Gọi \(d_E(o)\) là phân phối observation trong demonstrations. Objective tổng quát:

\[
\min_\theta
\mathbb E_{o\sim d_E}
\left[
\mathcal L(\pi_\theta(o),a_E)
\right].
\]

Nếu policy là stochastic, ta thường tối đa hóa likelihood của action chuyên gia:

\[
\max_\theta
\mathbb E_{(o,a_E)\sim\mathcal D_E}
[\log\pi_\theta(a_E\mid o)].
\]

Tương đương minimizing negative log-likelihood:

\[
\mathcal L_{\mathrm{BC}}
=-\frac1N\sum_{i=1}^{N}
\log\pi_\theta(a_i\mid o_i).
\]

Loss cụ thể phụ thuộc action space.

## 5. Hành động rời rạc

Nếu action thuộc K lựa chọn, policy có thể xuất logits:

\[
z_\theta(o)\in\mathbb R^K,
\qquad
\pi_\theta(a=k\mid o)
=\operatorname{softmax}(z_\theta(o))_k.
\]

Dùng cross-entropy:

\[
\mathcal L_{\mathrm{CE}}
=-\frac1N\sum_i
\log\pi_\theta(a_i^E\mid o_i).
\]

Ví dụ action:
- Đi thẳng, rẽ trái, rẽ phải, dừng.
- Mở gripper, đóng gripper, giữ.
- Chọn một nút điều khiển trong giao diện.
- Chọn một thao tác ở mức high-level.

### 5.1. Class imbalance

Nếu action “đi thẳng” chiếm 90%, policy có thể đạt accuracy cao bằng cách luôn đi thẳng. Cần xem:
- Per-action precision/recall.
- Confusion matrix.
- Macro-F1.
- Task success.
- Tỷ lệ action nguy hiểm hoặc bỏ lỡ thao tác hiếm.

Có thể dùng class weights hoặc balanced sampler, nhưng phải đánh giá trên phân phối deployment thực.

### 5.2. Deterministic hay stochastic policy?

Với action rời rạc, inference có thể chọn argmax hoặc sample từ categorical distribution. Argmax dễ tái lập nhưng có thể loại bỏ các hành động ít xác suất mà vẫn hợp lệ. Sampling thể hiện bất định nhưng có thể gây hành vi dao động và cần kiểm soát an toàn.

Cần nêu rõ chế độ inference được dùng trong rollout evaluation.

## 6. Hành động liên tục

Với action vector \(a\in\mathbb R^m\), một baseline đơn giản dự đoán trực tiếp:

\[
\hat a_\theta(o)=f_\theta(o).
\]

Mean squared error:

\[
\mathcal L_{\mathrm{MSE}}
=\frac1N\sum_i
\|\hat a_\theta(o_i)-a_i^E\|_2^2.
\]

Có thể dùng L1 hoặc Huber loss khi action có outliers. Cần chuẩn hóa action dimensions nếu đơn vị và biên độ rất khác nhau.

### 6.1. Gaussian policy

Một policy xác suất có thể xuất mean và log standard deviation:

\[
\pi_\theta(a\mid o)
=\mathcal N(\mu_\theta(o),
\operatorname{diag}(\sigma_\theta^2(o))).
\]

Tối ưu negative log-likelihood của expert action. Cách này mô hình hóa bất định có điều kiện tốt hơn hồi quy điểm, nhưng Gaussian đơn mode có thể không mô tả các hành động hợp lệ đa mode.

### 6.2. Vì sao MSE có thể tạo hành động không hợp lệ?

Một observation có thể có nhiều cách hành động chuyên gia hợp lệ. Ví dụ tránh chướng ngại vật có thể đi trái hoặc đi phải. Nếu dữ liệu có hai mode tương đương, MSE học trung bình giữa chúng. Hành động trung bình có thể đi thẳng vào chướng ngại vật.

Các lựa chọn:
- Mixture Density Network.
- Mixture of Gaussians.
- Discretized action bins.
- Conditional latent policy.
- Diffusion-based action model cho action sequences.
- Thêm context/history để giảm ambiguity.

Không phải cứ dùng stochastic policy là giải quyết được multimodality; phân phối đầu ra và loss phải đủ khả năng biểu diễn nhiều mode.

### 6.3. Action bounds

Nếu action có giới hạn, có thể dùng tanh và scale về khoảng hợp lệ:

\[
a_{\mathrm{scaled}}
=a_{\min}+
\frac{\tanh(u)+1}{2}(a_{\max}-a_{\min}).
\]

Phải áp dụng nhất quán giữa train và inference. Nếu clipping sau khi dự đoán làm thay đổi action đáng kể, cần đo tỷ lệ clipping và tác động tới rollout.

## 7. Phân phối chuyên gia và phân phối do policy tạo ra

Đây là vấn đề trung tâm của behavior cloning.

Trong huấn luyện, các cặp observation-action được lấy từ trajectory chuyên gia. Gọi phân phối trạng thái/observation của expert là \(d_E\). Khi policy BC tự chạy, nó tạo ra một phân phối khác \(d_{\pi_\theta}\).

\[
o\sim d_E
\quad\text{trong train, nhưng}\quad
o\sim d_{\pi_\theta}
\quad\text{khi rollout}.
\]

Hai phân phối có thể khác nhau vì hành động policy không hoàn toàn giống expert. Một sai lệch nhỏ làm môi trường chuyển sang trạng thái khác, và observation kế tiếp có thể chưa có trong demonstrations.

### 7.1. Covariate shift

Covariate shift ở đây là sự khác biệt giữa phân phối input trong training và phân phối input mà policy gặp khi triển khai.

Trong supervised learning thông thường, ta thường giả định test inputs gần với train distribution. Trong BC, input distribution phụ thuộc vào chính policy đang được đánh giá. Vì vậy, lỗi của policy có thể thay đổi môi trường mà policy sẽ nhìn thấy ở các bước tiếp theo.

### 7.2. Vòng lặp tự khuếch đại

Một chuỗi sự kiện có thể diễn ra:
1. Policy lệch nhẹ khỏi hành động expert.
2. Môi trường chuyển sang trạng thái khác.
3. Observation mới ít giống demonstrations.
4. Policy dự đoán kém hơn.
5. Sai lệch tiếp tục tăng và task thất bại.

Đây là lý do action accuracy cao trên held-out expert states chưa đủ chứng minh policy hoạt động tốt.

### 7.3. State distribution không chỉ phụ thuộc một bước

Trong horizon dài, phân phối trạng thái ở thời điểm t được tạo bởi toàn bộ lịch sử hành động trước đó:

\[
s_t\sim d_{\pi_\theta}^{(t)}.
\]

Một lỗi ở bước đầu có thể thay đổi nhiều trạng thái tiếp theo. Mức ảnh hưởng phụ thuộc động lực môi trường, khả năng hồi phục và cách policy phản ứng.

## 8. Sai số tích lũy theo horizon

Giả sử action prediction có xác suất sai \(\epsilon\) trên một trạng thái thuộc phân phối expert. Nếu tạm giả định lỗi độc lập và xác suất lỗi không đổi qua từng bước, xác suất có ít nhất một lỗi trong T bước là:

\[
P(\text{ít nhất một lỗi})
=1-(1-\epsilon)^T.
\]

Khi \(\epsilon\) nhỏ:

\[
1-(1-\epsilon)^T\approx T\epsilon.
\]

Đây chỉ là minh họa đơn giản. Trong rollout thực, lỗi không nhất thiết độc lập và xác suất lỗi có thể tăng khi policy rời vùng trạng thái quen thuộc.

### 8.1. Ví dụ số

Nếu xác suất lỗi mỗi bước giả định là 1%:
- 10 bước: xác suất ít nhất một lỗi khoảng 9,6%.
- 50 bước: khoảng 39,5%.
- 100 bước: khoảng 63,4%.

Các con số này không phải dự báo trực tiếp về tỷ lệ thất bại của một robot hay agent. Chúng chỉ minh họa rằng rủi ro gặp ít nhất một lỗi tăng theo độ dài chuỗi ngay cả khi per-step error nhỏ.

### 8.2. Error bound trong imitation learning

Trong phân tích lý thuyết BC với horizon hữu hạn và cost bị chặn, sai số hành động đo dưới phân phối expert có thể dẫn tới chênh lệch chi phí rollout tăng theo bậc \(O(T^2\epsilon)\) trong một số giả định. Trực giác là lỗi ở bước sớm có thể ảnh hưởng đến nhiều bước sau.

Các kết quả kiểu DAgger có thể cải thiện phụ thuộc horizon xuống dạng tuyến tính \(O(T\epsilon)\) dưới các giả định về no-regret learner và cách thu thập dữ liệu on-policy. Đây không phải bảo đảm phổ quát cho mọi môi trường; hệ số, giả định và định nghĩa lỗi rất quan trọng.

### 8.3. Môi trường có khả năng phục hồi

Sai số không phải lúc nào cũng tích lũy đơn điệu:
- Robot có controller ổn định có thể tự đưa trạng thái về quỹ đạo.
- Agent có thể dừng và quan sát lại.
- Một số hành động sai nhỏ không ảnh hưởng task.
- Môi trường có feedback mạnh có thể sửa lệch.

Ngược lại, môi trường có động lực nhạy, chướng ngại vật hoặc trạng thái hấp thụ thất bại có thể khuếch đại lỗi nhanh. Vì vậy, phải đo rollout trên môi trường thực hoặc simulator đáng tin cậy.

## 9. Offline action error không thay thế closed-loop evaluation

Có hai kiểu đánh giá cần phân biệt.

### 9.1. Offline supervised evaluation

Đưa held-out expert observations vào policy, so sánh action dự đoán với expert action:

- Classification accuracy.
- Cross-entropy.
- MSE/MAE action.
- Negative log-likelihood.
- Per-action metrics.

Ưu điểm:
- Rẻ, tái lập.
- Dễ so sánh checkpoint.
- Có thể dùng trước khi chạy simulator.

Giới hạn:
- Observation đến từ expert trajectory.
- Không đo trạng thái policy tự tạo.
- Không đo success rate thực tế.
- Có thể bỏ qua sai lệch nhỏ nhưng quan trọng đối với dynamics.

### 9.2. Closed-loop rollout evaluation

Khởi tạo môi trường, để policy chọn action và quan sát trajectory mà nó tự tạo. Đo:
- Task success rate.
- Cumulative reward hoặc cost.
- Episode length.
- Constraint violation/collision.
- Recovery rate.
- Intervention rate.
- Action smoothness.
- Error theo thời gian/horizon.

Đây là cách trực tiếp để kiểm tra sai số tích lũy và distribution shift.

### 9.3. Cần cả hai

Offline action metrics giúp chẩn đoán imitation fit. Closed-loop metrics cho biết policy có hoàn thành nhiệm vụ không. Một model có offline accuracy cao nhưng rollout thấp là dấu hiệu rõ của distribution mismatch, multimodality, action semantics hoặc dynamics sensitivity.

## 10. Thiết kế split đúng cho trajectory data

Không nên random split từng timestep nếu các bước trong cùng trajectory có tương quan mạnh.

### 10.1. Split theo episode/trajectory

Chia toàn bộ episode vào train, validation hoặc test:
- Không để các timestep của cùng episode xuất hiện ở nhiều split.
- Giữ test trajectories chưa được dùng tuning.
- Nếu có nhiều environment seeds, giữ một nhóm seeds riêng.
- Nếu có nhiều expert, cân nhắc hold out expert hoặc phong cách chuyên gia.

### 10.2. Split theo môi trường và thời gian

Nếu deployment cần generalize sang domain mới:
- Train trên một số map, test map chưa thấy.
- Train trên một số camera/sensor, test thiết bị khác.
- Train trước một cutoff, test ở thời gian sau.
- Train trên một số loại vật thể, test vật thể khác.

Phải ghi rõ đây là in-distribution evaluation hay domain transfer.

### 10.3. Validation không được trở thành train ngầm

Có thể xem validation rollouts để chọn checkpoint và hyperparameter. Nhưng nếu liên tục điều chỉnh policy dựa trên test episodes, test không còn độc lập.

Khóa test seeds/scenarios và chỉ chạy đánh giá cuối sau khi protocol được xác định.

## 11. Đo mức lệch khỏi expert distribution

Không có một metric duy nhất đo distribution shift trong mọi state space. Có thể kết hợp nhiều dấu hiệu.

### 11.1. Feature-space distance

Dùng encoder tạo embedding của observation, rồi đo khoảng cách tới nearest expert embedding:

\[
d(o)=\min_{o_i\in D_E}
\|f(o)-f(o_i)\|_2.
\]

Khoảng cách lớn có thể báo hiệu observation nằm xa demonstrations. Nhưng metric phụ thuộc encoder, normalization và mật độ dữ liệu; nó không phải xác suất OOD đã được calibration.

### 11.2. Density hoặc discriminator

Có thể huấn luyện discriminator phân biệt expert observations với policy-rollout observations. Nếu discriminator phân biệt dễ, hai phân phối có khác biệt rõ trong feature space đã chọn.

Cần tách dữ liệu để huấn luyện discriminator và tránh nó chỉ nhận ra episode IDs, background hoặc simulator artifacts.

### 11.3. State/action coverage

Báo:
- Tỷ lệ rollout nằm trong vùng support của demonstrations.
- Distance quantiles tới expert data.
- Tỷ lệ state có degree/feature/range chưa thấy.
- Tỷ lệ action bị clip hoặc vượt safety envelope.
- Số bước kể từ lần đầu policy rời vùng quen thuộc.

Đây là các proxy diagnostics, không thay thế task success.

### 11.4. Performance theo distance bucket

Chia rollout states theo khoảng cách tới expert data, rồi báo action quality, success hoặc intervention trong từng bucket. Nếu hiệu năng giảm rõ khi distance tăng, đó là bằng chứng policy nhạy với distribution shift.

## 12. Protocol closed-loop evaluation

Một protocol thực tế:

1. Khóa checkpoint BC và preprocessing.
2. Chọn tập initial states/seeds độc lập.
3. Chạy expert và policy trong cùng điều kiện môi trường khi có thể.
4. Không cung cấp expert actions cho policy trong rollout trừ khi đang đo intervention protocol.
5. Ghi observation, action, reward/cost, done, termination reason và timestamps.
6. Lặp nhiều episodes.
7. Tính success rate, return/cost và các safety metrics.
8. Phân tích theo episode length, scenario, environment seed và horizon.
9. So sánh với expert và baseline controller.
10. Báo mean, standard deviation hoặc confidence interval.

### 12.1. Paired evaluation

Nếu expert và BC chạy cùng initial states/seeds, có thể tính chênh lệch episode return hoặc success trên từng cặp. Paired analysis giảm nhiễu do độ khó khác nhau giữa seeds.

Không nhất thiết dùng cùng random stream nếu hành động làm môi trường đi theo nhánh khác nhau; cần định nghĩa rõ cách reset và randomization.

### 12.2. Số episode

Một vài rollout thành công không đủ đánh giá policy. Số episode cần đủ để phản ánh variability theo initial state và scenario. Với rare failures, cần nhiều lượt hoặc targeted stress tests.

Báo confidence interval cho success rate và mô tả cách lấy mẫu episode. Không chỉ báo best seed.

## 13. Metrics cần báo cáo

| Metric | Ý nghĩa | Lưu ý |
|---|---|---|
| Action accuracy | Tỷ lệ action discrete khớp expert | Offline, không đo rollout |
| Action MSE/MAE | Sai lệch action liên tục | Nhạy với scale từng dimension |
| NLL | Likelihood của expert action | Phụ thuộc phân phối policy |
| Success rate | Tỷ lệ episode hoàn thành task | Metric triển khai quan trọng |
| Return/cumulative cost | Tổng reward hoặc cost | Nêu reward definition |
| Episode length | Số bước trước kết thúc | Cần phân biệt success và timeout |
| Collision/constraint rate | Vi phạm an toàn | Định nghĩa rõ sự kiện |
| Intervention rate | Tần suất cần chuyên gia/cơ chế an toàn can thiệp | Ghi rule intervention |
| Recovery rate | Tỷ lệ trở lại trạng thái an toàn sau sai lệch | Cần định nghĩa recovery |
| Drift by horizon | Chất lượng theo thời gian rollout | Có thể dùng bucket hoặc curve |

### 13.1. Per-step error và task success

Action MSE thấp không đảm bảo success cao. Một sai lệch nhỏ ở thời điểm nhạy cảm có thể gây va chạm, trong khi sai lệch lớn ở vùng ít quan trọng có thể không ảnh hưởng kết quả.

Nên xem action error cùng event timing, state region và outcome.

### 13.2. Safety metrics

Trong robot hoặc hệ thống điều khiển:
- Collision count.
- Constraint violations.
- Emergency stop.
- Distance to safety boundary.
- Peak force/velocity.
- Human intervention.

Không gộp mọi vi phạm vào một scalar mà không công bố định nghĩa và severity.

## 14. Phân tích lỗi theo thời gian và trạng thái

### 14.1. Horizon buckets

Chia rollout thành:
- Early horizon.
- Middle horizon.
- Late horizon.
- Trước và sau lần đầu policy lệch khỏi expert support.
- Trước và sau recovery/intervention.

So sánh action distribution, state distance, reward/cost và failure rate.

### 14.2. Error onset

Ghi bước đầu tiên mà:
- Action sai vượt ngưỡng.
- State distance vượt ngưỡng.
- Safety monitor cảnh báo.
- Policy cần can thiệp.
- Episode chuyển sang trạng thái không thể phục hồi.

Error onset giúp xác định lỗi bắt đầu từ perception, action mapping hay dynamics.

### 14.3. Recovery analysis

Sau khi policy lệch, kiểm tra:
- Có quay lại vùng trạng thái quen thuộc không?
- Mất bao nhiêu bước để phục hồi?
- Cần expert intervention không?
- Có lặp lại cùng lỗi không?
- Recovery có gây thêm cost hay risk không?

Một policy tốt không chỉ tránh sai lầm mà còn biết xử lý sai lệch nhỏ.

## 15. Vì sao random timestep split gây kết quả quá lạc quan?

Các timestep liên tiếp trong trajectory thường rất giống nhau:
- Observation chồng lấn.
- Trạng thái thay đổi chậm.
- Action gần như liên tục.
- Cùng background, vật thể và environment seed.

Nếu random split từng timestep, train và test có thể chứa các mẫu gần như trùng nhau. Offline action accuracy vì thế cao nhưng không phản ánh generalization sang episode mới.

Chia theo trajectory/episode hoặc source group phù hợp hơn. Với dữ liệu temporal, giữ nguyên thứ tự thời gian khi mục tiêu là dự đoán tương lai.

## 16. Multimodality và ambiguity trong demonstrations

Một observation có thể không xác định duy nhất hành động đúng:
- Vượt vật cản có thể đi trái hoặc phải.
- Robot có thể chọn nhiều grasp poses.
- Người lái có thể giảm tốc hoặc đổi làn.
- Nhiều chiến lược cùng đạt mục tiêu.

Nếu MSE ép policy dự đoán trung bình các hành động, output có thể không hợp lệ. Nếu cross-entropy dùng một nhãn duy nhất, các hành động thay thế hợp lệ bị xem là sai.

### 16.1. Phân phối hành động

Dùng policy xác suất để biểu diễn nhiều lựa chọn. Với discrete actions, categorical policy tự nhiên biểu diễn nhiều mode. Với continuous actions, có thể dùng mixture distribution hoặc model sinh action sequence.

### 16.2. Thêm ngữ cảnh

Một phần ambiguity có thể biến mất nếu policy nhận thêm:
- Lịch sử observation.
- Velocity hoặc state estimate.
- Goal/waypoint.
- Task instruction.
- Target object.
- Memory/recurrent hidden state.

Nếu expert dùng thông tin mà policy không nhận được, BC không thể học chính xác mapping tương ứng.

### 16.3. Expert disagreement

Nếu có nhiều expert, cần phân tích:
- Họ có cùng policy objective không?
- Họ có action conventions giống nhau không?
- Có thể hợp nhất demonstrations không?
- Có cần condition policy theo expert style không?

Gộp mọi expert action vào một target duy nhất có thể tạo distribution đa mode khó học.

## 17. Giảm distribution shift bằng dữ liệu tốt hơn

### 17.1. Thu thập demonstrations đa dạng

Thêm:
- Initial states đa dạng.
- Nhiều môi trường và điều kiện.
- Trạng thái gần failure.
- Recovery sau sai lệch.
- Các tình huống hiếm nhưng rủi ro cao.

Dữ liệu nên mở rộng support của expert distribution theo những vùng policy có thể gặp khi rollout.

### 17.2. Perturbation và noise injection

Có thể thêm perturbations nhỏ vào state/observation hoặc action trong huấn luyện để policy học robustness. Nhưng perturbation phải hợp lý với dynamics và sensor noise thực tế.

Nếu noise quá mạnh hoặc tạo trạng thái không thể xảy ra, model học hành vi không cần thiết.

### 17.3. History-aware policy

Nếu observation đơn lẻ không đủ, dùng:
- Frame stacking.
- Recurrent network.
- Temporal Transformer.
- State estimator.
- Belief state hoặc memory.

Điều này giúp policy phân biệt các trạng thái có observation hiện tại giống nhau nhưng lịch sử khác nhau.

### 17.4. Safety layer và fallback

Trong deployment có thể dùng:
- Action clipping theo giới hạn hợp lệ.
- Safety shield kiểm tra constraint.
- Emergency stop.
- Fallback controller.
- Human intervention.

Các cơ chế này giảm rủi ro nhưng cần được tính trong evaluation. Báo kết quả policy thuần và policy có safety layer riêng để biết phần nào tạo ra thành công.

## 18. DAgger và thu thập dữ liệu on-policy

DAgger (Dataset Aggregation) là một cách giảm covariate shift trong imitation learning.

Quy trình khái quát:
1. Khởi tạo policy từ BC trên expert demonstrations.
2. Chạy policy hiện tại để thu thập states/observations do chính policy tạo ra.
3. Yêu cầu expert gán action cho các states đó.
4. Thêm các cặp mới vào dataset.
5. Huấn luyện lại policy trên tập dữ liệu tổng hợp.
6. Lặp lại.

Điểm quan trọng là expert được hỏi tại states mà learner thực sự gặp, kể cả các trạng thái lệch khỏi expert demonstrations ban đầu.

### 18.1. Vì sao DAgger giúp?

BC ban đầu chỉ học trên \(d_E\). DAgger bổ sung dữ liệu từ các phân phối do policy tạo ra, làm train distribution gần hơn với trạng thái inference.

Dưới các giả định lý thuyết nhất định, cách thu thập này có thể giảm sự phụ thuộc bậc hai theo horizon của lỗi BC cổ điển. Trong thực tế, hiệu quả phụ thuộc expert có thể gán nhãn ở states mới, chất lượng rollout và cách tổng hợp dữ liệu.

### 18.2. Hạn chế của DAgger

- Cần expert oracle hoặc người vận hành.
- Expert có thể không biết hành động đúng ở trạng thái quá bất thường.
- Thu thập và gán nhãn tốn thời gian.
- Rollout policy yếu có thể gây rủi ro trong môi trường thật.
- Expert intervention có thể tạo distribution không đồng nhất.

Có thể dùng simulator, shadow mode, human takeover hoặc safety shield để thu thập dữ liệu an toàn hơn.

### 18.3. Không nhầm DAgger với chỉ thu thêm expert demos

Thu thêm trajectory expert trong điều kiện bình thường không nhất thiết giải quyết được covariate shift. Điểm cốt lõi của DAgger là lấy states từ policy hiện tại rồi yêu cầu expert cung cấp action ở chính những states đó.

## 19. PyTorch: chuẩn bị dataset cho discrete behavior cloning

Ví dụ giả định mỗi sample đã có observation vector và expert action ID. Với ảnh hoặc chuỗi, thay encoder phù hợp nhưng giữ nguyên nguyên tắc ghép đúng observation-action.

~~~python
import torch
from torch.utils.data import Dataset, DataLoader

class DemonstrationDataset(Dataset):
    def __init__(self, observations, actions):
        self.observations = torch.as_tensor(
            observations, dtype=torch.float32
        )
        self.actions = torch.as_tensor(
            actions, dtype=torch.long
        )

        if len(self.observations) != len(self.actions):
            raise ValueError("Observation/action count mismatch")

    def __len__(self):
        return len(self.actions)

    def __getitem__(self, index):
        return self.observations[index], self.actions[index]


# Tách trajectory IDs thành train/validation/test trước,
# rồi mới tạo các dataset tương ứng.
# train_dataset = DemonstrationDataset(train_obs, train_actions)
# train_loader = DataLoader(train_dataset, batch_size=128, shuffle=True)
~~~

Không random split từng timestep nếu các bước cùng trajectory có tương quan. Trước khi tạo dataset, kiểm tra timestamp, episode IDs, terminal flags và action alignment.

## 20. PyTorch: policy rời rạc và training loop

~~~python
import torch
from torch import nn
import torch.nn.functional as F

class DiscreteBCPolicy(nn.Module):
    def __init__(self, observation_dim, hidden_dim, num_actions):
        super().__init__()
        self.network = nn.Sequential(
            nn.Linear(observation_dim, hidden_dim),
            nn.ReLU(),
            nn.Linear(hidden_dim, hidden_dim),
            nn.ReLU(),
            nn.Linear(hidden_dim, num_actions),
        )

    def forward(self, observations):
        return self.network(observations)


policy = DiscreteBCPolicy(
    observation_dim=32,
    hidden_dim=128,
    num_actions=5,
)

optimizer = torch.optim.AdamW(
    policy.parameters(),
    lr=1e-3,
    weight_decay=1e-4,
)

# for observations, expert_actions in train_loader:
#     policy.train()
#     logits = policy(observations)
#     loss = F.cross_entropy(logits, expert_actions)
#     optimizer.zero_grad()
#     loss.backward()
#     optimizer.step()
~~~

Policy trả logits, không phải xác suất đã softmax. Cross-entropy của PyTorch nhận logits trực tiếp để tính ổn định số học.

### 20.1. Inference

~~~python
@torch.no_grad()
def select_action(policy, observation, deterministic=True):
    policy.eval()
    logits = policy(observation)

    if deterministic:
        return logits.argmax(dim=-1)

    distribution = torch.distributions.Categorical(logits=logits)
    return distribution.sample()
~~~

Deterministic argmax và stochastic sampling có thể tạo rollout khác nhau. Phải cố định chế độ inference trước khi so sánh checkpoint.

## 21. PyTorch: continuous behavior cloning

Một baseline hồi quy action liên tục:

~~~python
import torch
from torch import nn
import torch.nn.functional as F

class ContinuousBCPolicy(nn.Module):
    def __init__(self, observation_dim, action_dim, hidden_dim=256):
        super().__init__()
        self.network = nn.Sequential(
            nn.Linear(observation_dim, hidden_dim),
            nn.ReLU(),
            nn.Linear(hidden_dim, hidden_dim),
            nn.ReLU(),
            nn.Linear(hidden_dim, action_dim),
        )

    def forward(self, observations):
        return self.network(observations)


policy = ContinuousBCPolicy(
    observation_dim=32,
    action_dim=4,
)

# prediction = policy(observations)
# loss = F.mse_loss(prediction, expert_actions)
~~~

Nếu action dimensions có scale khác nhau, fit normalization trên train actions rồi áp dụng cùng phép biến đổi ở inference. Khi chuyển action về đơn vị môi trường, dùng đúng inverse transform.

### 21.1. Gaussian policy cơ bản

~~~python
class GaussianBCPolicy(nn.Module):
    def __init__(self, observation_dim, action_dim, hidden_dim=256):
        super().__init__()
        self.backbone = nn.Sequential(
            nn.Linear(observation_dim, hidden_dim),
            nn.ReLU(),
            nn.Linear(hidden_dim, hidden_dim),
            nn.ReLU(),
        )
        self.mean_head = nn.Linear(hidden_dim, action_dim)
        self.log_std = nn.Parameter(torch.zeros(action_dim))

    def forward(self, observations):
        features = self.backbone(observations)
        mean = self.mean_head(features)
        std = self.log_std.clamp(-5, 2).exp().expand_as(mean)
        return mean, std


def gaussian_bc_loss(policy, observations, expert_actions):
    mean, std = policy(observations)
    distribution = torch.distributions.Normal(mean, std)
    return -distribution.log_prob(expert_actions).sum(dim=-1).mean()
~~~

Đây là Gaussian diagonal với độ lệch chuẩn học được toàn cục theo action dimension. Nó không mô hình hóa covariance đầy đủ hoặc nhiều mode. Với action multimodal, cân nhắc mixture policy hoặc sequence generative model.

## 22. Closed-loop rollout evaluation

Đo action error trên demonstrations không cho biết policy sẽ hành xử ra sao khi tự điều khiển. Cần một rollout harness độc lập.

Ví dụ pseudocode theo API môi trường phổ biến:

~~~python
def evaluate_policy(env, policy, episodes, deterministic=True):
    episode_results = []

    for episode_index in range(episodes):
        observation, info = env.reset()
        done = False
        total_reward = 0.0
        steps = 0
        violations = 0

        while not done:
            action = select_action(
                policy,
                observation,
                deterministic=deterministic,
            )

            observation, reward, terminated, truncated, info = (
                env.step(action)
            )
            done = terminated or truncated

            total_reward += float(reward)
            steps += 1
            violations += int(info.get("constraint_violation", False))

        episode_results.append({
            "return": total_reward,
            "steps": steps,
            "violations": violations,
            "success": bool(info.get("success", False)),
            "termination": info.get("termination_reason", "unknown"),
        })

    return episode_results
~~~

Đây là pseudocode: cần điều chỉnh kiểu tensor/action, reset API và định nghĩa done theo simulator cụ thể. Không giả định mọi môi trường đều trả info có các khóa success hoặc constraint_violation.

### 22.1. Tính success rate và return

~~~python
def summarize_rollouts(results):
    count = len(results)
    if count == 0:
        raise ValueError("No rollout episodes were evaluated")

    success_rate = sum(
        int(item["success"]) for item in results
    ) / count

    mean_return = sum(
        item["return"] for item in results
    ) / count

    mean_steps = sum(
        item["steps"] for item in results
    ) / count

    total_violations = sum(
        item["violations"] for item in results
    )

    return {
        "episodes": count,
        "success_rate": success_rate,
        "mean_return": mean_return,
        "mean_steps": mean_steps,
        "violations_per_episode": total_violations / count,
    }
~~~

Báo thêm standard deviation hoặc confidence interval. Nếu task có nhiều scenario, báo cả aggregate và per-scenario metrics.

## 23. Thiết kế thí nghiệm kiểm tra sai số tích lũy

Một ma trận thí nghiệm hữu ích:

| Thử nghiệm | Dữ liệu train | Rollout test | Câu hỏi |
|---|---|---|---|
| Offline holdout | Expert trajectories train | Expert observations held out | Policy bắt chước action tốt đến đâu? |
| In-distribution rollout | Scenario quen thuộc | Initial states cùng nhóm | BC hoạt động trong điều kiện gần train không? |
| Initial-state shift | Một nhóm initial states | Initial states mới | Policy nhạy với trạng thái đầu đến đâu? |
| Environment shift | Một số map/device | Map/device chưa thấy | Representation và policy có transfer không? |
| Perturbation test | Expert demos sạch | Noise/perturbation có kiểm soát | Policy có phục hồi sau sai lệch nhỏ không? |
| Long-horizon test | Trajectory có độ dài nhất định | Horizon dài hơn | Lỗi có tăng theo thời gian không? |
| Recovery test | Có/không recovery demos | Bắt đầu từ trạng thái lệch | Policy có quay lại vùng an toàn không? |

### 23.1. So sánh expert và BC

Chạy expert và BC trên cùng nhóm initial states hoặc seeds khi khả thi. Báo:
- Success rate.
- Return/cost.
- Episode length.
- Safety violations.
- Failure reason.
- State-distance diagnostics.
- Intervention/recovery.

Nếu expert cũng thất bại trên một scenario, không nên quy toàn bộ lỗi đó cho BC.

### 23.2. Kiểm tra theo horizon

Ghi metric theo các bucket thời gian, ví dụ 0–10, 11–25, 26–50 và trên 50 bước. Với task có horizon khác nhau, dùng tỷ lệ tiến độ episode hoặc event-based phase.

Không chỉ so action error đầu episode. Sai số ở cuối episode có thể tăng vì policy đã đi qua nhiều trạng thái do chính nó tạo ra.

### 23.3. Stress tests

Tạo perturbations có kiểm soát:
- Lệch initial position.
- Sensor noise.
- Object pose shift.
- Delay nhỏ.
- Friction hoặc dynamics variation.
- Missing observation.
- Obstacle placement khác.

Bắt đầu từ mức nhỏ và có safety boundary. Báo mức perturbation và failure rate thay vì chỉ nói policy “robust”.

## 24. Chẩn đoán bằng expert intervention và recovery

Một cách đo khả năng rời phân phối là có người hoặc expert controller can thiệp khi policy bắt đầu lệch.

Ghi:
- Thời điểm intervention.
- Lý do can thiệp.
- State/action trước can thiệp.
- Action expert dùng để recovery.
- Số bước để quay lại vùng an toàn.
- Task có hoàn thành sau recovery không.

Intervention rate cao cho thấy policy cần hỗ trợ thường xuyên. Tuy nhiên, cần định nghĩa ngưỡng can thiệp nhất quán; nếu người đánh giá chủ quan, metric khó so sánh.

### 24.1. Recovery demonstrations

Lưu các đoạn expert recovery để bổ sung vào dataset. Đây là cách mở rộng support của demonstrations, đặc biệt ở các trạng thái policy có thể gặp sau sai lệch.

Không chỉ thêm state ngay trước khi thất bại; cần có chuỗi action giúp policy học đường quay lại trạng thái an toàn.

## 25. Những cách cải thiện BC

| Biện pháp | Cơ chế | Hạn chế |
|---|---|---|
| Thu thêm demonstrations đa dạng | Mở rộng state coverage | Tốn chi phí expert |
| Recovery demonstrations | Dạy xử lý trạng thái lệch | Khó thu thập đủ tình huống |
| DAgger | Gán nhãn state do policy tạo | Cần expert oracle |
| Noise/perturbation training | Tăng robustness cục bộ | Noise sai có thể làm hỏng task |
| Recurrent policy | Dùng lịch sử để suy ra trạng thái ẩn | Khó train và debug hơn |
| Probabilistic/multimodal policy | Biểu diễn nhiều hành động hợp lệ | Objective và sampling phức tạp |
| Safety shield/fallback | Chặn hành động nguy hiểm | Có thể giảm hiệu suất hoặc đổi hành vi |
| Domain randomization | Tăng đa dạng dynamics/appearance | Không bảo đảm bao phủ domain thực |

### 25.1. Không phải tăng dữ liệu là đủ

Nếu dữ liệu mới vẫn chỉ chứa expert states bình thường, policy có thể tiếp tục thất bại khi tự tạo ra state lệch. Cần thu thập có chủ đích tại vùng state distribution mà policy hiện tại gặp khó.

### 25.2. Không nhầm action noise với state coverage

Thêm noise vào action expert có thể giúp policy bền với sai số nhỏ, nhưng không tự động cung cấp nhãn expert cho state mới. Để học recovery đúng, cần action hợp lệ tại những state đó.

## 26. Các lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Offline accuracy cao, rollout thấp | Covariate shift và compounding error | So state distribution và horizon metrics |
| Policy lặp một action phổ biến | Class imbalance | Per-action recall, balanced sampling |
| Action liên tục nằm giữa hai mode | MSE averaging multimodal targets | Xem conditional action distribution, thử mixture policy |
| Rollout lệch sớm | Timestamp/action alignment hoặc perception error | Đồng bộ sensor, kiểm tra event đầu |
| Policy thất bại trên episode dài | Error accumulation hoặc thiếu recovery | Horizon curve, recovery test |
| Test metric cao bất thường | Random timestep split | Split lại theo trajectory/source |
| BC chỉ chạy trên map quen thuộc | Environment overfit | Hold out map/seed/domain |
| Action bị clip liên tục | Scale hoặc bounds sai | Kiểm tra normalization/inverse transform |
| Gaussian policy quá nhiễu | Log-std chưa ổn định | Theo dõi std và NLL |
| Recurrent policy phụ thuộc episode trước | Hidden state không reset | Reset state ở episode boundary |
| Expert intervention thường xuyên | Thiếu coverage hoặc safety margin | Phân tích state trước intervention |
| DAgger không cải thiện | Expert labels không nhất quán hoặc query states quá lệch | Audit oracle labels và iteration data |

## 27. Bài tập tự kiểm tra

### Bài 1 — Objective của BC

Một dataset có observation vector và 6 discrete actions do chuyên gia gán.

1. Viết objective BC dùng cross-entropy.
2. Vì sao policy nên trả logits thay vì softmax probabilities cho hàm loss tiêu chuẩn?
3. Nêu hai metric ngoài accuracy cần xem nếu action distribution mất cân bằng.

### Bài 2 — Sai số tích lũy

Giả sử xác suất action sai ở mỗi bước luôn là 0,5% và độc lập.

1. Tính xác suất có ít nhất một lỗi trong 20 bước.
2. Tính gần đúng cho 100 bước.
3. Vì sao giả định độc lập và xác suất lỗi không đổi thường không đúng trong rollout BC?

### Bài 3 — Distribution shift

Policy đạt action accuracy 98% trên expert validation nhưng success rate chỉ 45% trong simulator.

1. Nêu ba giả thuyết cần kiểm tra.
2. Cần log những thông tin nào trong rollout?
3. Vì sao không thể chỉ tăng model size và coi đó là cách giải quyết?

### Bài 4 — Split trajectory

Một bộ dữ liệu có 100 episode, mỗi episode 1.000 timestep. Nhóm random split tất cả 100.000 timestep theo tỷ lệ 80/20.

1. Vì sao cách split này gây leakage hoặc kết quả quá lạc quan?
2. Đề xuất cách chia train/validation/test.
3. Nếu cần đánh giá environment mới, phải hold out đơn vị nào?

### Bài 5 — Multimodal action

Robot có thể đi vòng trái hoặc vòng phải quanh vật cản. Cả hai hành động đều hợp lệ trong cùng observation.

1. Vì sao MSE có thể tạo action không an toàn?
2. Nêu hai cách mô hình hóa nhiều mode.
3. Cần đánh giá gì ngoài offline action loss?

### Bài 6 — DAgger

BC policy gặp trạng thái lệch nhẹ mà expert demonstrations ban đầu không có.

1. DAgger thu thập dữ liệu mới như thế nào?
2. Vì sao expert phải gán action tại state do learner tạo ra?
3. Nêu hai hạn chế thực tế của DAgger.

### Bài 7 — Closed-loop metrics

Một policy có mean return cao nhưng collision rate cũng cao.

1. Vì sao mean return đơn lẻ có thể che rủi ro?
2. Nêu metric an toàn cần báo.
3. Đề xuất cách so sánh với expert trên cùng initial states.

### Bài 8 — Thiết kế thí nghiệm

Bạn có demonstrations teleoperation cho robot gắp vật thể, nhưng policy thường trượt vật thể sau vài bước.

Hãy đề xuất protocol gồm:
- Trajectory split.
- Offline action metrics.
- Closed-loop rollout metrics.
- Horizon/error-onset analysis.
- Recovery demonstrations hoặc DAgger.
- Safety intervention.
- Ablation và nhiều seeds.

### Đáp án và hướng dẫn đối chiếu

**Bài 1.** Với logits \(z_\theta(o_i)\), objective là:

\[
\mathcal L_{\mathrm{BC}}
=-\frac1N\sum_i
\log\operatorname{softmax}(z_\theta(o_i))_{a_i^E}.
\]

Cross-entropy nhận logits trực tiếp để tính ổn định số học. Nên xem per-action recall, macro-F1, confusion matrix hoặc balanced accuracy.

**Bài 2.**

\[
P(\text{ít nhất một lỗi})=1-(1-0{,}005)^T.
\]

Với 20 bước, kết quả xấp xỉ 9,54%; với 100 bước xấp xỉ 39,42%. Trong rollout, lỗi có thể làm state distribution thay đổi nên xác suất lỗi các bước sau không còn cố định hoặc độc lập.

**Bài 3.** Có thể có covariate shift, action multimodality, timestamp mismatch, perception error hoặc dynamics sensitivity. Log observation, action, state distance, reward/cost, event timing, termination reason, intervention và safety metrics. Tăng model size không tự mở rộng support của demonstrations hoặc sửa nhãn/action alignment.

**Bài 4.** Timestep cùng episode tương quan và gần nhau, nên train/test chứa các trạng thái gần trùng. Chia toàn bộ episode thành train/validation/test; giữ test episodes độc lập. Nếu đánh giá environment mới, hold out map, device, simulator configuration hoặc domain source phù hợp deployment.

**Bài 5.** MSE có thể dự đoán trung bình giữa hai đường vòng, có thể đi vào vật cản. Dùng categorical/mode-conditioned policy, mixture density network hoặc action generative model. Đánh giá closed-loop success, collision, recovery và distribution shift, không chỉ MSE.

**Bài 6.** Chạy policy hiện tại để lấy learner states, hỏi expert action ở chính các state đó, thêm cặp state-action vào dataset và huấn luyện lại. Điều này cung cấp target tại vùng state policy thực sự gặp. Hạn chế gồm chi phí expert, state nguy hiểm/khó gán nhãn và chất lượng oracle không ổn định.

**Bài 7.** Mean return có thể che một số episode có collision nghiêm trọng. Báo collision rate, constraint violations, emergency stop, tail cost, intervention rate và success rate. Chạy expert và policy trên cùng nhóm initial states/seeds và phân tích paired outcomes.

**Bài 8.** Chia theo episode và giữ riêng test seeds. Đo offline action MSE/MAE và NLL; rollout đo grasp success, slip rate, episode return, collision/intervention và recovery. Log error onset và distance tới expert demonstrations theo horizon. Thu recovery demos hoặc DAgger states sau khi trượt, dùng safety shield khi thu thập. Ablate history, action loss, augmentation và recovery data; lặp nhiều seeds và báo confidence intervals.

## 28. Checklist trước khi triển khai behavior cloning

- [ ] Observation và action semantics được định nghĩa rõ.
- [ ] Expert demonstrations có trajectory IDs, timestamps và episode boundaries.
- [ ] Observation/action được đồng bộ đúng thời điểm.
- [ ] Train/validation/test split theo trajectory hoặc source group.
- [ ] Không random split timestep chồng lấn nếu mục tiêu là episode generalization.
- [ ] Action space rời rạc/liên tục và loss phù hợp.
- [ ] Action normalization fit trên train và inverse transform đúng ở inference.
- [ ] Class imbalance và multimodal expert actions được kiểm tra.
- [ ] Policy input chỉ chứa thông tin có sẵn khi triển khai.
- [ ] Offline action metrics được tách khỏi closed-loop task metrics.
- [ ] Rollout chạy trên initial states/seeds độc lập.
- [ ] Có success rate, return/cost, horizon và safety metrics.
- [ ] Có log error onset, state distance và recovery/intervention.
- [ ] Đã kiểm tra state distribution của policy so với expert data.
- [ ] Có stress test cho initial-state, environment và sensor perturbations.
- [ ] Recurrent hidden state được reset đúng episode boundary.
- [ ] Safety layer/fallback được báo riêng nếu có.
- [ ] DAgger hoặc recovery data được cân nhắc khi có expert oracle.
- [ ] Nhiều seeds và confidence intervals được báo cáo.
- [ ] Checkpoint, dataset manifest, preprocessing và rollout protocol được version hóa.

## Kết luận

Behavior cloning học chính sách bằng cách bắt chước hành động chuyên gia trên các observation trong demonstrations. Đây là một baseline imitation learning đơn giản, hiệu quả và dễ huấn luyện bằng supervised learning. Tuy nhiên, policy được train trên phân phối expert observations nhưng khi rollout lại nhận các trạng thái do chính hành động của nó tạo ra. Một sai lệch nhỏ có thể đưa policy ra khỏi vùng dữ liệu quen thuộc, khiến các dự đoán tiếp theo kém hơn và tạo sai số tích lũy.

Vì vậy, action accuracy, MSE hoặc NLL trên held-out demonstrations chỉ đo khả năng khớp dữ liệu offline. Cần đánh giá closed-loop bằng success rate, cumulative reward/cost, safety violations, recovery và metric theo horizon. Split phải theo trajectory/episode hoặc domain phù hợp; không random split timestep tương quan. Khi policy thường xuyên rời expert distribution, hãy mở rộng demonstrations bằng recovery states, perturbation hợp lý hoặc DAgger để lấy nhãn tại trạng thái do learner tạo ra. Kết luận về BC chỉ đáng tin khi offline fit và hành vi rollout được đo riêng, có kiểm soát và có thể tái lập.
