# Giới hạn chuyển giao từ môi trường mô phỏng sang điều kiện thực

> **Chương:** Học tăng cường sâu  
> **Module:** AI_DEEP_LEARNING — thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích sim-to-real transfer và phân biệt zero-shot transfer, calibration, adaptation và fine-tuning trên dữ liệu thực.
2. Mô hình hóa môi trường mô phỏng và môi trường thực bằng các MDP có tham số động lực, quan sát và điều khiển khác nhau.
3. Phân loại reality gap thành sai lệch vật lý, cảm biến, hình ảnh, actuator, thời gian, tương tác và phân phối tình huống.
4. Giải thích vì sao một policy có reward cao trong simulator vẫn có thể thất bại khi triển khai.
5. Thiết kế domain randomization có cơ sở vật lý, chọn khoảng biến thiên và kiểm tra các tham số tương quan.
6. Sử dụng system identification và calibration để giảm sai lệch giữa simulator và hệ thống thực.
7. Chọn giữa robust policy, domain adaptation, fine-tuning, residual control và policy distillation.
8. Nhận diện rủi ro từ privileged information, action scaling, latency và observation normalization.
9. Thiết kế quy trình triển khai tăng dần với safety constraints, fallback controller và tiêu chí dừng.
10. Đánh giá sim-to-real bằng nhiều lần thử thực, success rate, safety metrics, robustness và uncertainty.

## 1. Sim-to-real transfer là gì?

Trong deep reinforcement learning (DRL), agent thường được huấn luyện bằng cách tương tác với một môi trường mô phỏng. Simulator cho phép tạo nhiều episode, reset nhanh, điều chỉnh tham số và thu thập trải nghiệm mà không phải tiêu hao thiết bị hoặc gây rủi ro trực tiếp.

**Sim-to-real transfer** là quá trình đưa policy hoặc representation đã học trong mô phỏng sang điều khiển hay dự đoán trên hệ thống thực. Mục tiêu là tận dụng dữ liệu và khả năng thử nghiệm rẻ của simulator, đồng thời đạt hiệu năng đáng tin cậy trong môi trường thật.

Ví dụ:
- Robot học cách di chuyển và tránh vật cản trong mô phỏng, sau đó vận hành trên sàn thật.
- Cánh tay robot học cách gắp vật thể với nhiều khối lượng và ma sát mô phỏng, sau đó gắp sản phẩm từ dây chuyền.
- Agent điều khiển hệ thống năng lượng trong digital twin, sau đó hỗ trợ vận hành thiết bị thực.
- Policy điều khiển phương tiện trong simulator, sau đó được đánh giá trên nền tảng thử nghiệm có kiểm soát.

Chuyển giao không đơn giản là sao chép trọng số từ simulator sang thiết bị thật. Policy chỉ hoạt động tốt nếu các quan hệ mà nó đã học còn đủ đúng trong môi trường đích.

### 1.1. Vì sao cần mô phỏng?

Simulator có một số lợi thế:
- Có thể tạo hàng triệu transitions với chi phí biên thấp.
- Có thể reset về cùng initial state.
- Có thể thử các tình huống hiếm hoặc khó tái tạo.
- Có thể cung cấp state và reward chính xác để huấn luyện.
- Có thể chạy song song nhiều môi trường.
- Có thể kiểm tra thuật toán trước khi dùng thiết bị thật.

Tuy nhiên, mô phỏng luôn là một mô hình gần đúng của thực tế. Nếu simulator bỏ sót một lực ma sát, độ trễ cảm biến hoặc cách vật thể biến dạng, policy có thể học cách tận dụng một đặc tính không tồn tại ngoài đời.

### 1.2. Sim-to-real không chỉ dành cho robot

Bất kỳ hệ thống học tăng cường nào dùng simulator làm môi trường huấn luyện đều có thể gặp bài toán này:
- Điều khiển công nghiệp.
- Tối ưu vận hành hạ tầng.
- Mạng viễn thông và hệ thống phân tán.
- Logistics và kho tự động.
- Hệ thống năng lượng.
- Môi trường tương tác người–máy.

Ở mỗi lĩnh vực, reality gap có hình thức khác nhau. Với robot, sai lệch vật lý và cảm biến nổi bật; với hệ thống số, sai lệch tải, độ trễ, cơ chế hàng đợi và hành vi người dùng có thể quan trọng hơn.

## 2. Mô hình hóa môi trường nguồn và môi trường đích

Có thể biểu diễn một môi trường bằng MDP:

\[
\mathcal M=(\mathcal S,\mathcal A,P,r,\gamma,\rho_0).
\]

Trong đó:
- \(\mathcal S\): không gian trạng thái.
- \(\mathcal A\): không gian hành động.
- \(P(s'|s,a)\): phân phối chuyển trạng thái.
- \(r(s,a)\): reward hoặc cost.
- \(\gamma\): discount factor.
- \(\rho_0\): phân phối trạng thái ban đầu.

Môi trường mô phỏng và môi trường thực có thể khác nhau ở từng thành phần:

\[
\mathcal M_{\mathrm{sim}}\ne\mathcal M_{\mathrm{real}}.
\]

Trong thực tế, state có thể không quan sát trực tiếp. Agent nhận observation:

\[
o_t\sim O(o_t|s_t),
\]

và policy thực thi:

\[
a_t\sim\pi_\theta(a_t|o_t).
\]

Vì vậy, chuyển giao còn phụ thuộc observation model, sensor processing, thời gian lấy mẫu và cách action được thực thi.

### 2.1. Tham số hóa domain

Gọi \(\xi\) là vector tham số mô tả một cấu hình môi trường:

\[
\xi=(\xi_{\mathrm{physics}},
\xi_{\mathrm{sensor}},
\xi_{\mathrm{actuator}},
\xi_{\mathrm{render}},
\xi_{\mathrm{timing}},
\xi_{\mathrm{task}}).
\]

Ví dụ:
- Physics: khối lượng, ma sát, damping, độ cứng, trọng lực.
- Sensor: noise, bias, dropout, resolution.
- Actuator: gain, saturation, dead zone, response delay.
- Rendering: ánh sáng, texture, camera pose.
- Timing: control frequency, latency, jitter.
- Task: vị trí vật thể, tải, chướng ngại vật, mục tiêu.

Simulator thường được cấu hình bằng một giá trị \(\xi_{\mathrm{sim}}\) hoặc một phân phối các giá trị \(\xi\). Hệ thống thực có tham số \(\xi_{\mathrm{real}}\) chưa biết chính xác và có thể thay đổi theo thời gian.

### 2.2. Chính sách tối ưu trên một simulator

Nếu huấn luyện trên một cấu hình cố định, policy tối ưu kỳ vọng return theo simulator đó:

\[
J_{\mathrm{sim}}(\pi)
=\mathbb E_{\tau\sim P_{\mathrm{sim}}^\pi}
\left[\sum_{t=0}^{T}\gamma^t r_t\right].
\]

Điểm số cao trên simulator chỉ cho thấy policy hoạt động tốt theo dynamics và observation model của simulator. Nó không tự động bảo đảm \(J_{\mathrm{real}}(\pi)\) cao.

### 2.3. Mục tiêu robust trên nhiều domain

Một hướng là tối ưu kỳ vọng trên phân phối tham số môi trường:

\[
J_{\mathrm{DR}}(\pi)
=\mathbb E_{\xi\sim p(\xi)}
[J(\pi;\xi)].
\]

Một hướng thận trọng hơn tối ưu hiệu năng trong nhóm domain khó:

\[
J_{\mathrm{robust}}(\pi)
=\min_{\xi\in\Xi}J(\pi;\xi).
\]

Tối ưu worst-case có thể làm policy quá bảo thủ nếu tập \(\Xi\) quá rộng. Chọn objective cần phản ánh mức biến thiên thật và mức rủi ro được chấp nhận.

## 3. Reality gap: những nguồn sai lệch chính

Reality gap là khoảng cách giữa những gì simulator mô tả và những gì hệ thống thực thể hiện. Nó không phải một loại lỗi đơn lẻ.

| Nhóm sai lệch | Ví dụ | Hệ quả với policy |
|---|---|---|
| Dynamics | Ma sát, khối lượng, quán tính, va chạm | Action tạo ra chuyển động khác dự kiến |
| Sensor | Noise, bias, dropout, drift | Observation sai hoặc thiếu |
| Rendering | Ánh sáng, texture, phản xạ, camera | Perception nhận diện sai |
| Actuator | Saturation, dead zone, độ trễ | Lệnh không được thực thi như simulator |
| Timing | Jitter, sampling rate, scheduling | Policy phản ứng chậm hoặc lệch pha |
| Contact/material | Biến dạng, trượt, backlash | Tương tác vật thể không đúng |
| Task distribution | Vị trí, vật thể, tải, người dùng | Policy gặp tình huống chưa được huấn luyện |
| Reward/constraints | Cost mô phỏng khác mục tiêu thật | Policy tối ưu proxy không mong muốn |

### 3.1. Sai lệch mô hình không nhất thiết độc lập

Khối lượng, ma sát và độ cứng có thể tương quan. Ánh sáng và exposure camera có thể cùng thay đổi. Latency và control frequency có thể phụ thuộc bộ xử lý.

Nếu randomize từng tham số độc lập trong simulator, có thể tạo ra cấu hình không thực tế. Ngược lại, một số tương quan quan trọng bị bỏ qua sẽ làm policy kém bền khi gặp tổ hợp tham số thật.

### 3.2. Sai lệch nhỏ có thể quan trọng ở vùng nhạy cảm

Một sai lệch dynamics nhỏ có thể không ảnh hưởng khi robot di chuyển chậm trên mặt phẳng, nhưng có thể quyết định thành công khi gắp vật trơn hoặc tiếp xúc gần giới hạn ổn định.

Do đó, đánh giá reality gap cần gắn với task phase và state region, không chỉ so sánh một vài tham số trung bình.

## 4. Dynamics gap

Dynamics gap là sự khác nhau giữa quy luật chuyển trạng thái trong simulator và hệ thống thực.

### 4.1. Tham số vật lý

Các tham số thường gặp:
- Khối lượng và phân bố khối lượng.
- Moment of inertia.
- Ma sát tĩnh và động.
- Damping.
- Độ cứng và độ đàn hồi.
- Trọng lực.
- Contact friction.
- Backlash và compliance của cơ cấu.

Nếu simulator giả định vật thể cứng tuyệt đối nhưng vật thật có biến dạng, policy học được chiến lược tiếp xúc có thể không còn hiệu quả.

### 4.2. Sai số contact và collision

Mô phỏng va chạm phụ thuộc solver, timestep, contact model và tham số vật liệu. Sai số có thể biểu hiện ở:
- Độ nảy sau va chạm.
- Lực tiếp xúc cực đại.
- Hiện tượng xuyên vật thể.
- Ma sát tại điểm tiếp xúc.
- Độ ổn định khi nhiều điểm tiếp xúc đồng thời.

Policy học dựa vào contact dynamics sai có thể tạo hành động quá mạnh hoặc không đủ lực.

### 4.3. Timestep và numerical integration

Simulator dùng timestep rời rạc để xấp xỉ dynamics liên tục. Timestep quá lớn có thể làm sai chuyển động nhanh hoặc tương tác cứng. Timestep quá nhỏ tăng chi phí tính toán.

Control timestep cũng phải khớp với hệ thống thực. Nếu policy được huấn luyện với control frequency khác deployment, thời gian tác động của mỗi action sẽ thay đổi.

### 4.4. Phân biệt sai lệch tham số và sai lệch cấu trúc

- **Parameter mismatch:** simulator đúng dạng phương trình nhưng tham số như ma sát hoặc damping sai.
- **Model-structure mismatch:** simulator thiếu một cơ chế, ví dụ backlash, hysteresis hoặc biến dạng.

System identification có thể ước lượng tham số của mô hình hiện có, nhưng khó sửa một cơ chế hoàn toàn bị bỏ sót. Khi đó cần nâng cấp simulator hoặc dùng mô hình residual/learned dynamics.

## 5. Observation và sensor gap

Policy chỉ có thể phản ứng dựa trên thông tin nó nhận được. Observation model thực khác simulator có thể làm policy thất bại ngay cả khi dynamics tương đối chính xác.

### 5.1. Noise và bias

Sensor có thể có:
- Gaussian-like noise.
- Bias cố định.
- Drift theo nhiệt độ hoặc thời gian.
- Quantization.
- Saturation.
- Missing values.
- Outliers.

Noise ngẫu nhiên và bias hệ thống có tác động khác nhau. Noise có thể được giảm bằng lọc; bias cần calibration hoặc state estimation.

### 5.2. Camera và thị giác máy tính

Ảnh thực có thể khác ảnh mô phỏng ở:
- Ánh sáng và bóng.
- Texture và vật liệu.
- Phản xạ, transparency.
- Motion blur.
- Exposure và white balance.
- Lens distortion.
- Camera pose.
- Occlusion và background.

Một policy thị giác có thể học shortcut như màu nền hoặc hướng chiếu sáng. Khi môi trường thật thay đổi, các dấu hiệu đó không còn đáng tin.

### 5.3. Sensor fusion

Simulator có thể cung cấp state hoàn hảo, trong khi hệ thống thật phải kết hợp camera, IMU, encoder, GPS hoặc cảm biến lực.

Nếu policy huấn luyện bằng state simulator nhưng triển khai chỉ có ảnh/noisy sensors, input semantics và độ bất định thay đổi mạnh. Cần huấn luyện actor bằng đúng loại observation có thể có ở deployment hoặc có một bộ ước lượng trạng thái tương thích.

### 5.4. Partial observability

Một observation đơn lẻ có thể không đủ để xác định state. Có thể dùng:
- Frame stacking.
- Recurrent policy.
- Temporal Transformer.
- State estimator.
- Belief-state representation.

Tuy nhiên, memory của policy cũng cần được kiểm tra với sensor dropout, reset và episode boundary. Hidden state không được mang thông tin từ episode trước.

## 6. Actuator và control interface gap

Policy xuất action số, nhưng thiết bị thật thực thi lệnh qua actuator và low-level controller.

### 6.1. Action scaling

Cần thống nhất:
- Đơn vị vật lý.
- Dấu và thứ tự các action dimensions.
- Biên độ tối thiểu/tối đa.
- Action là absolute command hay delta command.
- Có clipping, rate limit hoặc safety filter không.

Sai scale có thể biến action nhỏ trong simulator thành lệnh quá mạnh ngoài đời.

### 6.2. Saturation và dead zone

Actuator thực có giới hạn lực, tốc độ, điện áp hoặc hành trình. Một số vùng lệnh nhỏ không tạo chuyển động đáng kể (dead zone). Simulator lý tưởng có thể không mô hình hóa các hiện tượng này.

Nếu policy thường xuyên xuất action vượt giới hạn, clipping sau inference có thể làm hành vi khác đáng kể với hành vi đã học. Cần đo tỷ lệ saturation và huấn luyện với giới hạn phù hợp.

### 6.3. Độ trễ và jitter

Độ trễ xuất hiện ở:
- Sensor acquisition.
- Image processing.
- Policy inference.
- Communication.
- Actuator response.

Jitter là biến thiên độ trễ giữa các bước. Một policy được huấn luyện trong vòng điều khiển đồng bộ có thể mất ổn định khi hệ thống thực có latency biến động.

### 6.4. Low-level controller

Nhiều hệ thống dùng policy cấp cao phát target position/velocity, còn PID hoặc controller khác thực thi ở tần số cao. Simulator và thiết bị thực phải dùng cùng semantics của tầng giao tiếp này.

Nếu low-level controller khác, policy cấp cao đang điều khiển một hệ thống có dynamics hiệu dụng khác. Cần xem controller là một phần của plant, không coi nó là chi tiết triển khai không quan trọng.

## 7. Reward gap và specification gap

Ngay cả khi dynamics giống nhau, reward trong simulator có thể không phản ánh đúng mục tiêu thực.

Ví dụ:
- Reward khuyến khích tốc độ nhưng không phạt đủ hao mòn.
- Reward gắp thành công nhưng bỏ qua lực tác động lên vật.
- Reward tránh va chạm nhưng không tính vùng an toàn của con người.
- Reward giảm độ trễ trung bình nhưng bỏ qua tail latency.

Policy tối ưu reward sai có thể tìm cách khai thác lỗ hổng của simulator (reward hacking).

### 7.1. Proxy objective

Reward thường là proxy cho mục tiêu thật. Cần liệt kê:
- Mục tiêu chính.
- Ràng buộc cứng.
- Chi phí phụ.
- Sự kiện thất bại.
- Các chỉ số không được phép đánh đổi.

### 7.2. Constraint thay vì chỉ penalty

Một penalty hữu hạn có thể bị policy đánh đổi nếu reward chính đủ lớn. Với ràng buộc an toàn nghiêm ngặt, nên dùng safety monitor, constraint handling hoặc shield độc lập thay vì chỉ tăng hệ số penalty.

### 7.3. Kiểm tra hành vi ngoài reward

Bên cạnh return, kiểm tra video, state trajectory, safety events, energy, wear và các chỉ số chất lượng thực tế. Một policy đạt reward cao nhưng có hành vi không mong muốn cần bị loại hoặc sửa objective.

## 8. Policy distribution shift và sai số tích lũy

Policy tạo ra trajectory bằng cách liên tục tương tác với môi trường. Nếu dynamics hoặc observation khác simulator, action ban đầu có thể đưa hệ thống vào state ngoài vùng đã học.

Vòng lặp có thể là:
1. Policy nhận observation hơi khác mô phỏng.
2. Action bị lệch so với action phù hợp.
3. Hệ thống thực chuyển sang state khác simulator dự đoán.
4. Observation tiếp theo càng khác.
5. Policy tiếp tục hành động trên state ít được huấn luyện.
6. Sai số tăng hoặc episode thất bại.

### 8.1. State distribution phụ thuộc policy

Gọi \(d_{\mathrm{sim}}^\pi\) là phân phối state do policy tạo trong simulator và \(d_{\mathrm{real}}^\pi\) là phân phối state trong môi trường thực.

Ngay cả khi initial-state distributions giống nhau:

\[
d_{\mathrm{sim}}^\pi(s_0)\approx
d_{\mathrm{real}}^\pi(s_0),
\]

sau nhiều bước ta vẫn có thể có:

\[
d_{\mathrm{sim}}^\pi(s_t)\ne
d_{\mathrm{real}}^\pi(s_t).
\]

Chênh lệch nhỏ ở transition model có thể tích lũy qua horizon.

### 8.2. Policy có thể khai thác lỗi simulator

Trong RL, agent tối ưu trực tiếp theo simulator. Nếu simulator có một lỗ hổng, policy có thể học hành vi tận dụng lỗ hổng đó, ví dụ dựa vào contact artifact hoặc chuyển động phi vật lý để đạt reward.

Hiện tượng này đôi khi được gọi là simulator exploitation. Tăng số bước train không giải quyết được nếu policy càng học cách khai thác sai lệch.

### 8.3. Robustness không chỉ là noise tolerance

Policy chịu được sensor noise nhỏ chưa chắc chịu được dynamics shift hoặc thay đổi task. Cần phân biệt:
- Observation robustness.
- Dynamics robustness.
- Initial-state robustness.
- Environment/domain generalization.
- Long-horizon stability.

## 9. Domain randomization

Domain randomization tạo nhiều cấu hình simulator bằng cách lấy tham số môi trường từ một phân phối:

\[
\xi\sim p_{\mathrm{train}}(\xi).
\]

Policy được huấn luyện trên các domain thay đổi thay vì một cấu hình duy nhất:

\[
\max_\theta
\mathbb E_{\xi\sim p_{\mathrm{train}}}
[J(\pi_\theta;\xi)].
\]

Ý tưởng là policy học hành vi đủ bền với biến thiên, để môi trường thật có khả năng nằm trong vùng đã được bao phủ.

### 9.1. Physics randomization

Có thể randomize:
- Khối lượng vật thể.
- Ma sát.
- Damping.
- Độ cứng.
- Vị trí trọng tâm.
- Actuator gain.
- Sensor noise.
- Control latency.

Khoảng randomization nên dựa trên đo đạc, datasheet hoặc ước lượng hợp lý. Không chọn range tùy ý chỉ vì muốn tăng độ khó.

### 9.2. Visual domain randomization

Thay đổi:
- Texture.
- Màu nền.
- Ánh sáng.
- Vị trí và cường độ nguồn sáng.
- Camera pose.
- Background objects.
- Material appearance.
- Rendering noise.

Mục tiêu là giảm phụ thuộc vào chi tiết hình ảnh không ổn định. Nhưng nếu randomization quá xa ảnh thực, encoder có thể học feature không hữu ích.

### 9.3. Randomize correlated parameters

Ví dụ:
- Tải lớn có thể đi kèm actuator response chậm hơn.
- Camera exposure liên quan đến điều kiện ánh sáng.
- Ma sát phụ thuộc vật liệu và bề mặt.
- Latency tổng phụ thuộc cả inference và communication.

Có thể lấy mẫu từ joint distribution hoặc dùng rule ràng buộc để giữ cấu hình vật lý hợp lý. Randomize độc lập mọi tham số có thể tạo ra thế giới không thể tồn tại.

### 9.4. Quá hẹp và quá rộng

- Range quá hẹp: real domain nằm ngoài train distribution.
- Range quá rộng: policy phải giải bài toán quá khó, học chậm hoặc trở nên bảo thủ.
- Range sai tương quan: policy học robustness với các cấu hình không thực tế nhưng bỏ lỡ cấu hình thực.
- Range không bao phủ cấu trúc sai lệch: randomization tham số không sửa được model-structure gap.

Cần dùng validation domains để điều chỉnh range và giữ một tập test domains chưa dùng tuning.

## 10. Adaptive domain randomization và curriculum

### 10.1. Curriculum randomization

Có thể bắt đầu với simulator gần nominal, sau đó mở rộng range:
1. Huấn luyện trên cấu hình cơ bản.
2. Đo policy trên một tập biến thiên.
3. Tăng dần mức randomization khi policy ổn định.
4. Bổ sung các domain policy còn yếu.
5. Giữ test domains riêng.

Cách này giảm nguy cơ policy phải học từ một phân phối quá rộng ngay từ đầu.

### 10.2. Automatic domain randomization

Một bộ điều khiển có thể điều chỉnh mức khó dựa trên success rate hoặc performance. Nếu policy giải task ổn định, tăng độ khó; nếu thất bại quá nhiều, giảm hoặc thay đổi tham số.

Cần tránh để curriculum chỉ tối ưu một metric dễ hoặc bỏ qua safety failures.

### 10.3. Adversarial domain randomization

Có thể tìm các cấu hình môi trường khiến policy hoạt động kém rồi đưa chúng vào training. Phương pháp này có thể phát hiện điểm yếu, nhưng adversary cần bị ràng buộc trong miền vật lý hợp lý. Nếu không, policy bị tối ưu cho các domain phi thực tế.

### 10.4. Validation domain

Chia domain configurations thành:
- Train domains.
- Validation domains để chọn randomization range và checkpoint.
- Test domains chỉ dùng đánh giá cuối.
- Real evaluation conditions.

Không dùng test domains lặp đi lặp lại để tinh chỉnh policy rồi vẫn gọi đó là test độc lập.

## 11. System identification và simulator calibration

Domain randomization tăng độ đa dạng; system identification tìm tham số mô tả hệ thống thực.

### 11.1. Thu thập dữ liệu nhận dạng

Thực hiện các phép thử có kiểm soát để quan sát:
- Input command.
- Sensor response.
- Position/velocity.
- Delay.
- Contact response.
- Disturbance.
- Điều kiện tải và môi trường.

Dữ liệu nhận dạng cần bao phủ vùng vận hành dự kiến. Không suy ra mô hình toàn cục từ một vài phép thử ở một điểm làm việc.

### 11.2. Ước lượng tham số

Có thể chọn \(\hat\xi\) để giảm sai số giữa trajectory thực và simulator:

\[
\hat\xi=
\arg\min_\xi
\sum_t
\|y_t^{\mathrm{real}}-
y_t^{\mathrm{sim}}(\xi)\|_W^2.
\]

Trong đó W là trọng số theo sensor hoặc đơn vị. Cần chuẩn hóa residual để một sensor có scale lớn không chi phối toàn bộ objective.

### 11.3. Calibration và validation

- Fit tham số trên calibration episodes.
- Đánh giá trên các trajectories khác.
- Kiểm tra residual theo state/action region.
- Kiểm tra bias theo thời gian.
- So sánh cả one-step prediction và multi-step rollout.
- Không dùng cùng một trajectory để vừa fit vừa tuyên bố simulator đã được xác nhận.

### 11.4. Khi calibration không đủ

Nếu residual có cấu trúc rõ ràng, có thể simulator thiếu cơ chế. Ví dụ sai lệch chỉ xuất hiện khi contact, ở vận tốc cao hoặc khi actuator đổi chiều.

Các hướng:
- Bổ sung cơ chế vật lý.
- Học residual dynamics.
- Dùng ensemble dynamics để biểu diễn bất định.
- Thu thập thêm dữ liệu ở vùng sai lệch.
- Thu hẹp operational envelope.

Không nên ép một bộ tham số duy nhất giải thích mọi sai lệch nếu dynamics thay đổi theo mode.

## 12. Domain adaptation và fine-tuning trên dữ liệu thực

Khi có dữ liệu từ hệ thống thực, có thể điều chỉnh representation hoặc policy.

### 12.1. Unsupervised adaptation

Dùng observation thực không nhãn để điều chỉnh encoder hoặc normalization. Ví dụ:
- Cập nhật thống kê feature theo domain.
- Self-supervised representation adaptation.
- Domain alignment.
- Test-time adaptation theo protocol kiểm soát.

Cần tránh adaptation làm hỏng representation hoặc dùng thông tin tương lai/test không được phép.

### 12.2. Supervised fine-tuning

Nếu có action labels, expert interventions hoặc trajectory có đánh giá, có thể fine-tune policy trên dữ liệu thực. Tuy nhiên, dữ liệu thực thường ít và tập trung ở vùng an toàn, dẫn tới overfitting.

Nên:
- Giữ test trajectories riêng.
- Dùng learning rate nhỏ.
- So với policy gốc.
- Theo dõi performance trên simulator và real validation.
- Có rollback checkpoint.

### 12.3. Reinforcement learning trên hệ thống thực

Có thể tiếp tục RL trên real system, nhưng chi phí và rủi ro cao hơn. Cần:
- Safety constraints.
- Limited action envelope.
- Human supervision.
- Reset/recovery procedure.
- Conservative update.
- Dừng tự động khi vi phạm ngưỡng.

Không nên chuyển thẳng một policy chưa được xác minh sang exploration tự do trên thiết bị thật.

### 12.4. Replay và mixed-domain training

Có thể kết hợp:
- Simulation transitions.
- Real demonstrations.
- Real offline trajectories.
- Synthetic perturbations.
- Recovery data.

Cần cân bằng dữ liệu để model không quên dynamics thực hoặc quá thiên về simulator. Báo tỷ lệ dữ liệu từng nguồn và cách sampling.

## 13. Robust policy và objective khi có bất định

### 13.1. Expected return trên domain distribution

Tối ưu trung bình trên \(p(\xi)\) thường phù hợp khi phân phối deployment đã biết tương đối tốt.

### 13.2. Risk-sensitive objective

Nếu failure cost lớn, có thể tối ưu thêm tail risk, ví dụ Conditional Value at Risk (CVaR):

\[
\operatorname{CVaR}_\alpha(C)
\]

đo mức cost trung bình trong phần đuôi xấu nhất theo convention được chọn. Cần nêu rõ \(\alpha\) và cách ước lượng.

### 13.3. Worst-case robustness

Tối ưu worst-case trong một tập domain có giới hạn có thể tăng độ bền, nhưng nếu tập quá rộng policy có thể hy sinh hiệu năng bình thường.

### 13.4. Ensemble và uncertainty

Ensemble dynamics hoặc policy uncertainty có thể phát hiện vùng model disagreement. Khi bất định cao, hệ thống có thể:
- Giảm tốc độ.
- Chuyển sang controller an toàn.
- Yêu cầu quan sát thêm.
- Dừng và xin can thiệp.

Uncertainty score không tự động là xác suất thất bại đã calibration. Phải đánh giá trên các tình huống độc lập.

## 14. Privileged information và asymmetric actor-critic

Simulator thường cung cấp thông tin không có sẵn ngoài đời, ví dụ:
- Ground-truth object pose.
- Contact forces chính xác.
- Vận tốc không nhiễu.
- Vị trí mọi vật thể.
- Trạng thái nội bộ của simulator.

Nếu actor được train bằng những feature này nhưng deployment không có, policy không thể chạy đúng input schema.

### 14.1. Asymmetric actor-critic

Một cách thiết kế là:
- Actor chỉ nhận observation có thể có trong thực tế.
- Critic trong huấn luyện được nhận privileged state để ước lượng value tốt hơn.

Khi deployment, chỉ actor được sử dụng. Privileged information không được đưa vào actor input.

### 14.2. Distillation

Có thể huấn luyện teacher policy dùng privileged state trong simulator, sau đó distill sang student chỉ nhận observation thực tế có thể cung cấp.

Student cần được đánh giá bằng rollout riêng. Teacher tốt trong simulator không đảm bảo student sau distillation tốt trên hệ thống thực.

### 14.3. Kiểm tra input parity

Lập danh sách:
- Tên và thứ tự feature.
- Shape và dtype.
- Đơn vị.
- Normalization.
- Missing-value policy.
- Sampling rate.
- Timestamp alignment.

Một lỗi nhỏ ở thứ tự action hoặc feature có thể làm policy hỏng dù checkpoint load thành công.

## 15. Representation learning cho sim-to-real

### 15.1. Visual representation

Có thể pretrain encoder bằng ảnh mô phỏng và ảnh thực chưa nhãn. Mục tiêu là học feature ổn định với thay đổi rendering nhưng giữ thông tin task-relevant.

Các cách:
- Domain randomization.
- Self-supervised contrastive learning.
- Masked image modeling.
- Feature alignment.
- Multi-domain training.

### 15.2. Sensor representation

Với IMU, lực, âm thanh hoặc chuỗi thời gian, có thể dùng:
- Masked sensor modeling.
- Temporal prediction.
- Noise augmentation.
- Cross-sensor consistency.
- Domain-invariant feature learning.

Không loại bỏ mọi khác biệt domain; một số khác biệt như ma sát hoặc rung động có ý nghĩa trực tiếp với control.

### 15.3. Domain-invariant không có nghĩa bỏ domain information

Nếu policy cần biết vật thể nặng hay nhẹ để điều chỉnh lực, ép embedding bất biến với khối lượng sẽ làm mất tín hiệu quan trọng. Cần học representation bỏ qua nuisance factors nhưng vẫn giữ latent variables cần cho hành động.

### 15.4. Adaptation không nhãn và rủi ro confirmation bias

Pseudo-label hoặc self-training trên real observations có thể củng cố dự đoán sai. Theo dõi confidence, consistency, domain coverage và hiệu năng trên một tập real validation có nhãn/đánh giá độc lập nếu có.

## 16. Residual control và policy composition

Một hướng chuyển giao là không để policy học toàn bộ điều khiển từ đầu. Có thể kết hợp policy học được với controller nền đã kiểm chứng.

### 16.1. Residual policy

Action tổng hợp:

\[
a_t=a_{\mathrm{base}}(o_t)+\Delta a_\theta(o_t).
\]

Trong đó:
- \(a_{\mathrm{base}}\): controller nền.
- \(\Delta a_\theta\): phần hiệu chỉnh do policy học.

Residual có thể bị giới hạn biên độ để giảm ảnh hưởng của policy mới.

### 16.2. Ưu điểm

- Giữ lại hành vi cơ bản đã biết.
- Policy chỉ cần học phần còn thiếu.
- Có thể giảm exploration risk.
- Dễ đặt giới hạn cho action residual.

### 16.3. Hạn chế

- Controller nền có thể không phù hợp domain mới.
- Residual nhỏ có thể không đủ sửa sai lệch lớn.
- Hai controller có thể xung đột.
- Safety không tự được bảo đảm chỉ vì có baseline.

Cần đánh giá riêng base controller, residual policy và hệ thống kết hợp.

## 17. An toàn khi chuyển từ simulator sang hệ thống thực

Sim-to-real là quá trình kỹ thuật có rủi ro vật lý hoặc vận hành. Mỗi bước cần có tiêu chí dừng và người chịu trách nhiệm.

### 17.1. Staged deployment

Một trình tự thận trọng:
1. Unit tests và kiểm tra interface offline.
2. Replay policy trên dữ liệu đã ghi.
3. Hardware-in-the-loop hoặc digital twin đã hiệu chuẩn.
4. Chạy shadow mode: policy dự đoán nhưng chưa điều khiển.
5. Chạy với action envelope giới hạn và giám sát.
6. Tăng dần phạm vi sau khi tiêu chí kiểm tra đạt.
7. Theo dõi drift và có rollback.

### 17.2. Safety envelope

Xác định:
- Giới hạn position/velocity/force.
- Vùng hoạt động.
- Điều kiện dừng.
- Ngưỡng sensor validity.
- Maximum latency.
- Giới hạn action rate.
- Quy trình emergency stop.
- Cơ chế fallback.

Safety monitor nên độc lập đủ mức với policy để có thể chặn hành động không hợp lệ.

### 17.3. Human supervision

Ở giai đoạn đầu:
- Có người giám sát.
- Dùng chế độ takeover rõ ràng.
- Ghi lại mọi can thiệp.
- Không tắt safety monitor để đạt reward cao.
- Chỉ mở rộng deployment khi có bằng chứng đủ mạnh.

### 17.4. Không suy rộng từ một lần thành công

Một lần rollout thành công chỉ chứng minh một episode cụ thể đã hoàn thành. Cần nhiều initial states, nhiều điều kiện và stress tests. Đặc biệt, rare failure cần được tìm kiếm có chủ đích.

## 18. Protocol thực nghiệm sim-to-real

Một báo cáo đáng tin cậy nên chia thành các giai đoạn.

### 18.1. Simulator validation

- So sánh trajectory mô phỏng với trajectory thực trên các input đã biết.
- Kiểm tra sensor noise, latency và actuator response.
- Đánh giá one-step và multi-step prediction error.
- Kiểm tra contact, saturation và các vùng dynamics nhạy.
- Lưu version simulator và cấu hình.

### 18.2. Simulation policy evaluation

Đánh giá trên:
- Train domains.
- Validation domains.
- Held-out test domains.
- Initial states mới.
- Stress scenarios.
- Nhiều random seeds.

Không chỉ báo mean return; cần báo worst-case hoặc tail metrics nếu rủi ro quan trọng.

### 18.3. Real-world evaluation

Chạy trên nhiều episodes và điều kiện:
- Initial states khác nhau.
- Tải/vật thể khác nhau.
- Sensor conditions khác nhau.
- Nhiều thời điểm vận hành.
- Các trường hợp recovery.

Báo cả success rate, failure mode, safety violations và số lần can thiệp.

### 18.4. So sánh baseline

Có thể so:
- Expert hoặc controller truyền thống.
- Policy train trên simulator cố định.
- Policy domain-randomized.
- Policy đã calibration/adaptation.
- Residual policy.
- Policy có safety shield.

Giữ cùng task definition và evaluation conditions khi so sánh.

## 19. Metrics và cách báo cáo

| Metric | Ý nghĩa | Lưu ý |
|---|---|---|
| Success rate | Tỷ lệ episode hoàn thành | Báo số episode và CI |
| Return/cumulative cost | Hiệu quả theo reward/cost | Nêu định nghĩa reward |
| Constraint violation rate | Tỷ lệ vi phạm giới hạn | Phân loại mức độ |
| Collision/contact events | Sự kiện va chạm hoặc tiếp xúc không mong muốn | Định nghĩa rõ |
| Recovery rate | Tỷ lệ phục hồi sau perturbation | Nêu recovery criterion |
| Intervention rate | Tần suất cần người hoặc safety system can thiệp | Ghi trigger |
| Episode length | Số bước/ thời gian hoàn thành | Phân biệt timeout |
| Action saturation | Tỷ lệ lệnh bị clip hoặc bão hòa | Đo theo dimension |
| Latency/jitter | Độ trễ và biến thiên độ trễ | Báo median và tail |
| Domain gap | Chênh lệch sim và real metrics | Không gộp mất điều kiện |
| Worst-case/tail performance | Hiệu năng ở nhóm điều kiện xấu | Nêu cách lấy mẫu |

### 19.1. Confidence interval

Với success rate \(\hat p=k/n\), có thể báo khoảng tin cậy nhị thức phù hợp như Wilson interval. Không nên chỉ báo tỷ lệ phần trăm mà không có số episode.

Nếu episodes được nhóm theo thiết bị, ngày hoặc operator, bootstrap theo nhóm độc lập có thể phù hợp hơn bootstrap từng episode tùy tiện.

### 19.2. Mean và tail metrics

Mean return có thể che các failure hiếm nhưng nghiêm trọng. Cân nhắc:
- Median.
- Percentile thấp của return.
- CVaR.
- Maximum constraint violation.
- Worst scenario group.
- Failure rate theo từng điều kiện.

### 19.3. Paired conditions

Nếu có thể, chạy policy và baseline trên cùng initial states/conditions. So sánh paired differences giúp giảm nhiễu do độ khó của scenario.

## 20. Ví dụ code: cấu hình domain randomization

Đoạn code dưới đây minh họa cách lấy mẫu tham số domain. Đây là cấu hình ví dụ, không phải range vật lý phù hợp cho mọi robot hoặc simulator. Các giá trị phải được xác định bằng đo đạc và giới hạn thiết bị.

~~~python
from dataclasses import dataclass
import random

@dataclass
class DomainParams:
    mass_scale: float
    friction: float
    actuator_gain: float
    sensor_noise_std: float
    control_delay_steps: int


def sample_domain(rng=None):
    rng = rng or random.Random()

    # Ví dụ minh họa: các khoảng cần hiệu chuẩn theo hệ thống thật.
    mass_scale = rng.uniform(0.85, 1.15)
    friction = rng.uniform(0.5, 1.2)
    actuator_gain = rng.uniform(0.9, 1.1)
    sensor_noise_std = rng.uniform(0.0, 0.02)
    control_delay_steps = rng.choice([0, 0, 1, 2])

    return DomainParams(
        mass_scale=mass_scale,
        friction=friction,
        actuator_gain=actuator_gain,
        sensor_noise_std=sensor_noise_std,
        control_delay_steps=control_delay_steps,
    )


params = sample_domain(random.Random(7))
print(params)
~~~

Trong simulator, cần áp dụng các tham số này trước khi reset episode hoặc theo thời điểm phù hợp. Không thay đổi tham số giữa episode nếu điều đó không phản ánh môi trường thật.

### 20.1. Giữ joint constraints

Khi tham số có tương quan, lấy mẫu theo một cấu trúc chung thay vì độc lập. Ví dụ, nếu tải tăng thì actuator gain hiệu dụng hoặc response time có thể thay đổi theo mô hình đã đo.

~~~python
def sample_correlated_domain(rng):
    load_scale = rng.uniform(0.8, 1.2)
    friction_base = rng.uniform(0.6, 1.0)

    # Quan hệ minh họa; cần thay bằng quan hệ đo được.
    friction = friction_base * (1.0 - 0.1 * (load_scale - 1.0))
    response_delay = 0 if load_scale < 1.0 else 1

    return {
        "load_scale": load_scale,
        "friction": friction,
        "response_delay_steps": response_delay,
    }
~~~

Không sử dụng quan hệ minh họa này như một định luật vật lý. Mục tiêu là thể hiện cách giữ tương quan trong sampler.

## 21. Ví dụ PyTorch: policy với observation normalization

Observation normalization phải được fit hoặc cập nhật theo protocol đã định và dùng cùng thống kê ở inference. Không được để train và real deployment dùng hai thứ tự feature hoặc hai đơn vị khác nhau.

~~~python
import torch
from torch import nn

class RunningNormalizer:
    def __init__(self, dimension, epsilon=1e-5):
        self.count = 0
        self.mean = torch.zeros(dimension)
        self.m2 = torch.zeros(dimension)
        self.epsilon = epsilon

    def update(self, batch):
        batch = batch.detach().cpu()
        batch_count = batch.shape[0]
        batch_mean = batch.mean(dim=0)
        batch_m2 = ((batch - batch_mean) ** 2).sum(dim=0)

        if self.count == 0:
            self.count = batch_count
            self.mean = batch_mean
            self.m2 = batch_m2
            return

        delta = batch_mean - self.mean
        total = self.count + batch_count

        self.mean = self.mean + delta * batch_count / total
        self.m2 = (
            self.m2
            + batch_m2
            + delta.square() * self.count * batch_count / total
        )
        self.count = total

    def normalize(self, values):
        if self.count < 2:
            return values
        variance = self.m2 / max(self.count - 1, 1)
        mean = self.mean.to(values.device)
        std = torch.sqrt(variance.to(values.device) + self.epsilon)
        return (values - mean) / std


class PolicyNetwork(nn.Module):
    def __init__(self, observation_dim, action_dim, hidden=256):
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(observation_dim, hidden),
            nn.ReLU(),
            nn.Linear(hidden, hidden),
            nn.ReLU(),
            nn.Linear(hidden, action_dim),
        )

    def forward(self, normalized_observation):
        return self.net(normalized_observation)
~~~

Normalizer ở ví dụ trên là skeleton để minh họa thống kê running mean/variance. Khi dùng thực tế:
- Cần lưu count, mean, m2 cùng checkpoint.
- Xác định rõ có tiếp tục update statistics khi deployment hay đóng băng.
- Xử lý vectorized observations và batch rỗng.
- Kiểm tra clipping và out-of-range values.
- Không dùng dữ liệu test để fit statistics nếu protocol yêu cầu inductive evaluation.

### 21.1. Kiểm tra interface trước khi điều khiển

~~~python
def validate_policy_io(observation, expected_dim, action, action_low, action_high):
    if observation.shape[-1] != expected_dim:
        raise ValueError("Observation dimension mismatch")

    if action.shape[-1] != len(action_low):
        raise ValueError("Action dimension mismatch")

    low_ok = (action >= action_low).all()
    high_ok = (action <= action_high).all()

    if not bool(low_ok and high_ok):
        raise ValueError("Action outside configured bounds")

    return True
~~~

Đây là kiểm tra phần mềm, không thay thế safety monitor độc lập trên thiết bị. Cần kiểm tra đơn vị và thứ tự action dimensions, không chỉ shape.

## 22. Thiết kế thí nghiệm: từ simulator đến điều kiện thực

Một ma trận thí nghiệm nên tách được tác động của từng chiến lược.

| Nhóm | Policy | Điều kiện đánh giá | Mục đích |
|---|---|---|---|
| A | Train trên simulator nominal | Nominal sim | Baseline mô phỏng |
| B | Train domain-randomized | Held-out sim domains | Robustness trong mô phỏng |
| C | Policy A zero-shot | Real conditions có kiểm soát | Đo reality gap trực tiếp |
| D | Policy B zero-shot | Cùng real conditions | Đo lợi ích randomization |
| E | Policy đã calibration | Real validation/test riêng | Đo lợi ích system identification |
| F | Fine-tuned/adapted policy | Real test mới | Đo lợi ích adaptation |
| G | Residual/safety-shielded policy | Stress conditions | Đo trade-off hiệu năng/an toàn |

### 22.1. Khóa protocol

Trước khi chạy:
- Xác định success và failure.
- Khóa action limits và safety constraints.
- Chọn initial states.
- Chọn số episode.
- Định nghĩa reset và recovery.
- Khóa checkpoint.
- Khóa metric và evaluator.
- Chọn người giám sát và điều kiện dừng.

### 22.2. Ablation

Thử:
- Không randomization so với physics randomization.
- Physics-only so với visual-only và combined randomization.
- Range hẹp so với range rộng.
- Simulator nominal so với calibrated simulator.
- Zero-shot so với fine-tuning.
- Policy thuần so với residual/safety layer.
- Privileged critic so với critic không privileged.

Giữ compute và training budget tương đương khi muốn cô lập một thành phần.

### 22.3. Nhiều seed và nhiều điều kiện thật

RL có variance lớn theo seed. Real-world evaluation còn có variance theo thiết bị, ngày, operator, vật liệu và môi trường. Báo cả hai loại biến thiên nếu có thể.

Không chọn seed tốt nhất để đại diện cho phương pháp.

## 23. Ví dụ tình huống: robot gắp vật thể

Giả sử policy được train trong simulator với camera cố định, vật thể cứng và ma sát được đặt ở một giá trị danh định.

Khi chuyển sang dây chuyền thật, robot thường gắp trượt hoặc chạm lệch.

### 23.1. Các giả thuyết

- Camera thực có calibration hoặc exposure khác.
- Vật thể có khối lượng/trọng tâm khác.
- Ma sát gripper–vật thể thấp hơn mô phỏng.
- Actuator có độ trễ hoặc saturation.
- Observation/action timestamp bị lệch.
- Policy chỉ được train với vật thể ở một số vị trí.
- Simulator contact solver không mô phỏng đúng biến dạng.

### 23.2. Kế hoạch chẩn đoán

1. Kiểm tra camera calibration và tọa độ frame.
2. So sánh action command với actuator response.
3. Đo ma sát và tải trong điều kiện an toàn.
4. Replay observations thực qua policy để kiểm tra output offline.
5. So trajectory simulator và thực trên cùng command.
6. Phân tích thời điểm đầu tiên sai lệch tăng.
7. Bổ sung domain randomization hoặc hiệu chỉnh simulator theo bằng chứng.
8. Thu recovery demonstrations nếu policy thiếu hành vi xử lý trượt.

### 23.3. Tiêu chí thành công

Không chỉ đếm số lần gắp thành công. Cần báo:
- Success rate theo loại vật thể.
- Slip rate.
- Collision/contact severity.
- Số lần can thiệp.
- Thời gian hoàn thành.
- Tỷ lệ action saturation.
- Hiệu năng sau perturbation nhỏ.
- Khoảng tin cậy qua nhiều lần thử.

## 24. Giới hạn của các chiến lược sim-to-real

### 24.1. Domain randomization không sửa simulator sai cấu trúc

Nếu simulator thiếu một hiện tượng quan trọng, randomize các tham số hiện có có thể không bao phủ được hành vi thật. Cần nhận dạng model mismatch và bổ sung cơ chế.

### 24.2. System identification phụ thuộc dữ liệu kích thích

Nếu chỉ thu dữ liệu ở một vùng vận hành hẹp, nhiều tham số có thể không nhận dạng được. Cần thiết kế thí nghiệm an toàn nhưng đủ đa dạng để quan sát dynamics cần mô hình hóa.

### 24.3. Fine-tuning có thể overfit real data ít

Dữ liệu thực thường đắt và ít. Fine-tune quá mạnh có thể làm mất kiến thức mô phỏng, overfit một thiết bị hoặc một điều kiện.

### 24.4. Adaptation có thể gây drift

Test-time adaptation nếu cập nhật liên tục mà không có kiểm soát có thể làm representation thay đổi theo noise hoặc pseudo-label sai. Cần rollback và theo dõi drift.

### 24.5. Robust policy có thể bảo thủ

Tối ưu worst-case hoặc randomization quá rộng có thể khiến policy hoạt động an toàn nhưng chậm, kém hiệu quả hoặc không hoàn thành task khó.

### 24.6. Simulator fidelity tốn kém

Mô phỏng chính xác mọi vật liệu, tiếp xúc, sensor và latency có thể rất tốn chi phí. Không phải lúc nào cũng cần mô phỏng hoàn hảo; cần ưu tiên fidelity ở các cơ chế ảnh hưởng trực tiếp đến quyết định của policy.

## 25. Bài tập tự kiểm tra

### Bài 1 — Phân loại reality gap

Một robot học gắp vật trong simulator nhưng ngoài đời thường gắp trượt. Camera và action dimensions đã khớp.

1. Nêu bốn nguyên nhân dynamics/actuator có thể gây trượt.
2. Phân biệt parameter mismatch với model-structure mismatch.
3. Đề xuất hai phép đo để kiểm tra giả thuyết.

### Bài 2 — Domain randomization

Policy chỉ được train với ma sát \(\mu=0.8\). Hệ thống thực có ma sát thay đổi trong khoảng 0.5–1.1.

1. Vì sao một cấu hình cố định có thể không transfer?
2. Đề xuất sampler cho friction và một tham số liên quan.
3. Vì sao không nên randomize mọi tham số độc lập với range rất rộng?

### Bài 3 — Sensor gap

Policy dùng ground-truth object pose trong simulator, nhưng camera thực chỉ cung cấp ảnh noisy.

1. Đây là loại gap nào?
2. Vì sao chỉ randomize mass/friction không giải quyết được?
3. Đề xuất hai cách huấn luyện actor với observation phù hợp deployment.

### Bài 4 — Latency

Policy được train với action áp dụng ngay lập tức, nhưng thiết bị thật có latency thay đổi.

1. Latency ảnh hưởng transition như thế nào?
2. Nêu hai cách đưa delay vào simulator.
3. Cần báo metric thời gian nào khi đánh giá?

### Bài 5 — Privileged information

Critic và actor đều nhận simulator state đầy đủ; ngoài đời chỉ có camera và encoder.

1. Vì sao actor hiện tại không thể triển khai trực tiếp?
2. Mô tả asymmetric actor-critic.
3. Mô tả một phương án teacher-student distillation.

### Bài 6 — Đánh giá policy

Policy đạt reward cao trong 1.000 simulator episodes nhưng chỉ thành công 4/10 lần trên hệ thống thực.

1. Vì sao không thể kết luận policy đã transfer?
2. Nêu protocol so sánh domain-randomized và nominal policy.
3. Những safety metrics nào cần báo?

### Bài 7 — System identification

Trajectory simulator khớp thực ở vận tốc thấp nhưng sai nhiều khi tiếp xúc.

1. Có thể simulator đang thiếu cơ chế nào?
2. Vì sao fit tham số từ dữ liệu vận tốc thấp chưa đủ?
3. Đề xuất cách thu thập calibration data an toàn và đánh giá held-out.

### Bài 8 — Thiết kế sim-to-real experiment

Bạn có một policy điều khiển robot di chuyển đã train trong simulator. Hãy lập protocol gồm:
- Simulator calibration.
- Domain randomization.
- Held-out simulation domains.
- Kiểm tra sensor/action interface.
- Staged real deployment.
- Baseline controller.
- Success/safety/tail metrics.
- Nhiều seed và điều kiện thử.

### Đáp án và hướng dẫn đối chiếu

**Bài 1.** Nguyên nhân có thể gồm ma sát gripper thấp hơn, khối lượng/trọng tâm khác, lực kẹp không đủ, actuator saturation/delay, contact compliance hoặc vật thể biến dạng. Parameter mismatch là sai giá trị tham số trong mô hình có sẵn; model-structure mismatch là simulator thiếu cơ chế. Đo lực kẹp/ma sát, actuator response, slip trajectory hoặc contact force trong điều kiện an toàn.

**Bài 2.** Một cấu hình cố định khiến policy chuyên biệt vào một dynamics. Có thể sample friction trong range đo được và kết hợp với load hoặc contact damping theo quan hệ đã xác định. Randomization quá rộng tạo domain phi thực tế và làm task khó không cần thiết; các tham số có thể tương quan.

**Bài 3.** Đây là observation/sensor gap và privileged-information mismatch. Randomize mass/friction chỉ thay dynamics, không dạy actor xử lý ảnh hoặc noise camera. Dùng actor nhận ảnh/camera-derived features trong training; hoặc distill teacher dùng state đầy đủ sang student chỉ nhận observation triển khai được.

**Bài 4.** Action cũ còn ảnh hưởng state trong khi policy đã nhận observation mới, làm thay đổi closed-loop dynamics. Có thể randomize fixed delay và delay distribution/jitter; hoặc đưa action history vào simulator. Báo end-to-end latency, median/p95/p99, jitter và control frequency.

**Bài 5.** Actor phụ thuộc input không có ở deployment. Asymmetric actor-critic cho actor chỉ nhận observation thực tế, còn critic có thể nhận privileged state trong training. Teacher dùng state đầy đủ tạo action/latent target; student học từ camera/encoder input, sau đó được đánh giá độc lập bằng rollout.

**Bài 6.** Simulator không đại diện hoàn toàn cho dynamics/observation thực; 4/10 cho thấy real success còn thấp và số episode nhỏ. So nominal và domain-randomized policies trên cùng held-out sim domains rồi trên cùng real conditions, có nhiều seeds. Báo collision/constraint violations, intervention, action saturation, emergency stop và failure reasons.

**Bài 7.** Simulator có thể mô hình contact, friction, compliance hoặc solver chưa đúng. Dữ liệu vận tốc thấp không kích thích các cơ chế xuất hiện khi tiếp xúc; nhiều tham số không thể nhận dạng ở vùng đó. Thu calibration trajectories có kiểm soát ở các contact modes liên quan, fit trên một phần và đánh giá residual/rollout trên held-out conditions.

**Bài 8.** Hiệu chuẩn sensor/actuator và dynamics; xác định tham số bất định; randomize trong range có cơ sở; đánh giá trên held-out domains. Kiểm tra feature/action units, latency và normalization. Chạy shadow mode, giới hạn action envelope, có fallback và emergency stop. So với baseline controller bằng success rate, return/cost, safety events, tail metrics, latency và nhiều seeds/conditions.

## 26. Checklist trước khi chuyển policy ra điều kiện thực

- [ ] Đã định nghĩa operational envelope và điều kiện deployment.
- [ ] Đã liệt kê các thành phần reality gap: dynamics, sensor, rendering, actuator, timing, task và reward.
- [ ] Observation/action schema giống deployment về tên, thứ tự, shape và đơn vị.
- [ ] Đã xác minh control frequency, latency, jitter và action hold semantics.
- [ ] Simulator đã được calibration trên dữ liệu nhận dạng.
- [ ] Calibration được đánh giá trên trajectories held-out.
- [ ] Domain randomization dựa trên range đo được và joint constraints hợp lý.
- [ ] Có held-out simulation domains và stress scenarios.
- [ ] Actor không phụ thuộc privileged information không có ở thực tế.
- [ ] Observation normalization và checkpoint được version hóa.
- [ ] Action bounds, clipping và saturation được đo.
- [ ] Có baseline controller và safety monitor độc lập.
- [ ] Đã kiểm tra offline/replay và hardware-in-the-loop nếu có.
- [ ] Real deployment diễn ra theo staged rollout.
- [ ] Có người giám sát, takeover và emergency stop phù hợp.
- [ ] Có tiêu chí dừng/rollback rõ ràng.
- [ ] Đã chạy nhiều initial states, conditions và seeds.
- [ ] Báo success rate cùng confidence interval.
- [ ] Báo safety, intervention, recovery và tail metrics.
- [ ] Không dùng test conditions lặp đi lặp lại để tuning rồi vẫn gọi là test độc lập.

## Kết luận

Sim-to-real transfer bị giới hạn bởi reality gap giữa mô hình mô phỏng và hệ thống thực. Sai lệch có thể đến từ dynamics, contact, sensor, rendering, actuator, timing, task distribution hoặc reward specification. Khi policy được tối ưu trong simulator, nó có thể khai thác đặc tính mô phỏng hoặc đi vào các trạng thái mà demonstrations và training domains chưa bao phủ. Sai lệch ban đầu vì thế có thể lan truyền qua closed-loop interaction và làm hiệu năng thực thấp hơn nhiều so với simulator score.

Domain randomization giúp policy tiếp xúc với nhiều cấu hình; system identification và calibration giúp simulator gần thực tế hơn; domain adaptation, fine-tuning, residual control và teacher-student distillation cung cấp các con đường chuyển giao khác. Không phương pháp nào tự bảo đảm thành công: randomization cần range hợp lý, calibration cần dữ liệu đủ kích thích, adaptation cần kiểm soát overfitting và privileged information phải được loại khỏi actor khi không có ở deployment.

Đánh giá sim-to-real cần tách simulator validation, held-out simulation evaluation và real-world rollout. Phải đo success, return/cost, safety violations, intervention, recovery, latency và tail performance qua nhiều điều kiện. Triển khai theo từng giai đoạn, với action envelope, fallback và tiêu chí dừng, giúp kiểm chứng từng giả định trước khi mở rộng phạm vi vận hành. Chỉ khi policy hoạt động ổn định ngoài phân phối mô phỏng và trong operational envelope đã xác định mới có cơ sở kết luận khả năng chuyển giao.
