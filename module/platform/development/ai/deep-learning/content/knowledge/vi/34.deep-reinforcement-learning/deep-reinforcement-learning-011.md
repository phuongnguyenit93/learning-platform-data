# Chuẩn bị trajectory minh họa với quan sát, hành động và mốc thời gian rồi đánh giá chất lượng cùng độ phủ tình huống

> **Học phần:** **AI_DEEP_LEARNING** — chương **Học tăng cường sâu**. Trong deep reinforcement learning (DRL), dữ liệu thường được tổ chức thành các episode gồm chuỗi quan sát, hành động, reward và trạng thái kế tiếp theo thời gian. Một tập trajectory hữu ích phải ghi đúng thứ tự tương tác, ranh giới episode, thời điểm hành động có hiệu lực và điều kiện môi trường. Số lượng transition lớn chưa bảo đảm dữ liệu tốt: trajectory có thể thiếu timestamp, reward sai, episode bị cắt không rõ lý do hoặc chỉ bao phủ một vài tình huống dễ. Bài học xây dựng trajectory minh họa cho một robot di chuyển trong kho, sau đó đánh giá tính toàn vẹn, tính nhất quán, chất lượng tín hiệu reward và độ phủ của state, action cùng scenario. Các nguyên tắc này đặc biệt quan trọng khi tạo replay buffer, huấn luyện offline RL hoặc kiểm tra chính sách trước triển khai.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích trajectory, episode, transition và mối quan hệ với MDP.
2. Xác định các trường cần lưu cho một transition: observation, action, reward, next observation và terminal flags.
3. Phân biệt thời điểm quan sát, thời điểm phát hành hành động và thời điểm nhận quan sát kế tiếp.
4. Tạo trajectory minh họa có timestamp và metadata tình huống.
5. Phân biệt terminated với truncated và xử lý ranh giới episode.
6. Kiểm tra dữ liệu thiếu, trùng lặp, sai thứ tự thời gian, reward bất thường và transition không hợp lệ.
7. Đánh giá chất lượng trajectory theo episode, transition, outcome và nguồn sinh dữ liệu.
8. Đo độ phủ scenario, state, action, state-action và nhóm tình huống hiếm.
9. Nhận diện giới hạn của coverage counts, entropy và các thống kê phân phối.
10. Thiết kế train/validation/test split theo episode, thời gian hoặc scenario.
11. Cài đặt các hàm Python để kiểm tra trajectory và lập báo cáo coverage.
12. Diễn giải độ phủ dữ liệu trong bối cảnh replay buffer và offline RL.
13. Xây dựng quy trình bổ sung dữ liệu an toàn cho những tình huống còn thiếu.

## 2. Trajectory trong học tăng cường sâu

### 2.1. MDP và transition

Một bài toán Markov Decision Process (MDP) thường được mô tả bởi:

\[
(\mathcal S,\mathcal A,P,R,\gamma),
\]

trong đó:
- \(\mathcal S\): không gian trạng thái;
- \(\mathcal A\): không gian hành động;
- \(P(s'|s,a)\): động lực chuyển trạng thái;
- \(R(s,a,s')\): hàm reward;
- \(\gamma\): discount factor.

Agent quan sát trạng thái hoặc observation, chọn action, môi trường chuyển sang trạng thái tiếp theo và trả reward. Với môi trường quan sát một phần (POMDP), agent chỉ nhận observation \(o_t\), không nhất thiết thấy đầy đủ state \(s_t\).

Một transition cơ bản:

\[
(o_t,a_t,r_{t+1},o_{t+1},d_t).
\]

Trong đó \(d_t\) biểu thị episode đã kết thúc theo một quy ước cụ thể. Dataset thực tế nên lưu riêng terminated và truncated để không gộp hai nguyên nhân kết thúc khác nhau.

### 2.2. Episode và trajectory

Episode là một lần tương tác từ reset tới khi kết thúc hoặc bị giới hạn. Trajectory là chuỗi transition được ghi trong episode:

\[
\tau =
(o_0,a_0,r_1,o_1,\ldots,
o_{T-1},a_{T-1},r_T,o_T).
\]

Một episode có thể:
- kết thúc thành công;
- kết thúc do thất bại;
- chạm điều kiện terminal của môi trường;
- bị dừng vì time limit hoặc giới hạn thu thập;
- bị ngắt do lỗi hệ thống.

Không phải mọi lần dừng ghi log đều là terminal state của MDP. Cần phân biệt episode kết thúc theo định nghĩa môi trường với collector dừng ghi dữ liệu.

### 2.3. Transition không phải các mẫu IID

Các transition trong cùng episode phụ thuộc nhau:
- observation hiện tại liên quan next observation trước;
- action được chọn dựa trên history/policy;
- reward phụ thuộc trạng thái và hành động;
- môi trường có thể có dynamics chậm hoặc chu kỳ.

Vì vậy, không nên mặc định xáo trộn mọi dòng rồi chia ngẫu nhiên train/test. Với dữ liệu đánh giá tổng quát hóa sang episode mới, thường split theo episode. Với đánh giá sang môi trường hoặc scenario mới, cần giữ nguyên scenario ở test.

### 2.4. On-policy, off-policy và offline data

- **On-policy data:** thu thập từ chính sách đang được đánh giá/cập nhật.
- **Off-policy data:** thu thập từ một hoặc nhiều behavior policies khác.
- **Offline RL dataset:** dữ liệu tương tác đã thu thập trước; thuật toán học từ dataset cố định mà không tiếp tục tương tác môi trường trong quá trình tối ưu chính.

Một trajectory cần ghi behavior policy hoặc nguồn thu thập khi biết. Dataset trộn nhiều policy có thể chứa chất lượng và mức khám phá khác nhau. Thiếu provenance khiến khó diễn giải vì sao một action xuất hiện và liệu dataset có hỗ trợ hành động mà policy mới muốn chọn hay không.

## 3. Schema cho trajectory

### 3.1. Một hàng đại diện cho một transition

Một schema dạng bảng thường thuận tiện cho kiểm tra và thống kê:

| Trường | Kiểu dữ liệu gợi ý | Ý nghĩa |
| --- | --- | --- |
| episode_id | string/int | ID duy nhất của episode |
| step_index | int | Chỉ số transition trong episode |
| observed_at | timestamp | Thời điểm observation được ghi nhận |
| action_at | timestamp | Thời điểm action được phát hoặc có hiệu lực |
| next_observed_at | timestamp | Thời điểm observation kế tiếp được ghi nhận |
| observation | vector/object | Observation tại thời điểm t |
| action | scalar/vector/category | Action được agent chọn |
| reward | float | Reward theo quy ước môi trường |
| next_observation | vector/object | Observation sau action |
| terminated | bool | Môi trường đạt trạng thái terminal |
| truncated | bool | Episode bị dừng do giới hạn ngoài terminal |
| scenario_id | string | ID tình huống hoặc cấu hình môi trường |
| scenario_type | category | Nhóm tình huống |
| behavior_policy | string | Tên hoặc ID policy sinh dữ liệu |
| policy_version | string | Phiên bản policy/checkpoint |
| seed | int/string | Seed mô phỏng nếu có |
| info | object | Metadata, event, safety flags |

Có thể bổ sung:
- episode_start_at và episode_end_at;
- action duration hoặc control interval;
- sensor timestamp riêng cho từng modality;
- reward components;
- safety violations;
- reset reason;
- environment version;
- robot/device ID;
- operator intervention;
- human override;
- data quality flags.

### 3.2. Tại sao cần ba mốc thời gian?

Ba mốc thời gian giúp phân biệt:
1. **observed_at:** khi agent nhận được dữ liệu để ra quyết định;
2. **action_at:** khi action được phát hoặc bắt đầu có hiệu lực;
3. **next_observed_at:** khi agent nhận được dữ liệu tiếp theo.

Thông thường cần kiểm tra:

\[
t_{\mathrm{observed}}
\le t_{\mathrm{action}}
\le t_{\mathrm{next\ observed}}.
\]

Trong hệ thống bất đồng bộ, action có thể có start/end time, latency và thời lượng giữ action. Nếu action được gửi lúc 10:00:00 nhưng chỉ có hiệu lực lúc 10:00:00.2, hãy ghi rõ mốc nào đang được lưu.

Không gán timestamp từ thứ tự dòng nếu thời điểm thực tế đã có. Timestamp tổng hợp chỉ nên dùng trong dữ liệu mô phỏng và phải ghi rõ là synthetic.

### 3.3. Observation và state

Trong môi trường quan sát đầy đủ, observation có thể chính là state. Trong POMDP, observation chỉ là một phần tín hiệu:
- ảnh camera;
- lidar scan;
- âm thanh;
- telemetry cảm biến;
- văn bản trạng thái;
- lịch sử quan sát.

Không đặt tên trường observation thành state nếu agent không thật sự truy cập trạng thái đầy đủ. Có thể lưu ground-truth simulator state trong một trường riêng chỉ dùng cho audit, nhưng phải ngăn nó rò rỉ vào policy input nếu production không có.

### 3.4. Action semantics

Action cần có đơn vị và quy ước:
- discrete action ID: 0 = tiến, 1 = rẽ trái, 2 = rẽ phải, 3 = dừng;
- continuous action: vận tốc tuyến tính (m/s), vận tốc góc (rad/s);
- normalized action: giá trị trong [-1,1] cùng mapping sang actuator;
- parameterized action: loại hành động và các tham số.

Không lưu một vector [0.2, 0.4] mà không mô tả dimension, scale và cách chuyển đổi. Với continuous control, ghi cả action được policy yêu cầu và action thực tế sau clipping/safety controller nếu hai giá trị khác nhau.

### 3.5. Reward semantics

Reward có thể được tính:
- tại mỗi transition;
- tại cuối episode;
- từ nhiều thành phần như tiến gần mục tiêu, năng lượng, va chạm và thời gian.

Ghi rõ:
- reward là \(r_t\) hay \(r_{t+1}\) theo convention;
- đơn vị và scale;
- reward clipping/normalization;
- các thành phần reward;
- thời điểm reward được tính;
- reward có được sửa hậu kỳ hay không.

Không suy ra reward từ episode outcome nếu môi trường đã có reward từng bước. Nếu reward được tái tính, cần lưu version hàm reward và dữ liệu đầu vào dùng để tái tính.

## 4. Ví dụ trajectory: robot di chuyển trong kho

### 4.1. Mô tả môi trường

Xét robot tự hành trong kho. Observation rút gọn gồm:
- x, y: vị trí robot (m);
- speed: tốc độ (m/s);
- obstacle_distance: khoảng cách vật cản gần nhất (m);
- goal_distance: khoảng cách tới đích (m);
- battery: phần trăm pin.

Action là một trong bốn lệnh:
- MOVE_FORWARD;
- TURN_LEFT;
- TURN_RIGHT;
- STOP.

Đây là ví dụ minh họa có số liệu giả lập. Nó không phải dữ liệu vận hành thật và không dùng để khẳng định hiệu suất của một policy.

### 4.2. Episode A: hoàn thành nhiệm vụ

| Episode | Step | observed_at | action_at | next_observed_at | Observation t (x,y; speed; obstacle; goal; battery) | Action | Reward | Next observation | Terminated | Truncated |
| --- | ---: | --- | --- | --- | --- | --- | ---: | --- | --- | --- |
| A | 0 | 09:00:00.000 | 09:00:00.020 | 09:00:00.500 | (0,0; 0.0; 3.0; 8.0; 90) | MOVE_FORWARD | +0.8 | (0.4,0; 0.8; 2.6; 7.6; 90) | false | false |
| A | 1 | 09:00:00.500 | 09:00:00.520 | 09:00:01.000 | (0.4,0; 0.8; 2.6; 7.6; 90) | TURN_LEFT | +0.4 | (0.7,0.1; 0.5; 2.8; 7.3; 90) | false | false |
| A | 2 | 09:00:01.000 | 09:00:01.020 | 09:00:01.500 | (0.7,0.1; 0.5; 2.8; 7.3; 90) | MOVE_FORWARD | +1.2 | (1.1,0.2; 0.8; 3.1; 6.8; 89) | false | false |
| A | 3 | 09:00:01.500 | 09:00:01.520 | 09:00:02.000 | (1.1,0.2; 0.8; 3.1; 6.8; 89) | MOVE_FORWARD | +10.0 | (1.5,0.2; 0.0; 3.5; 0.0; 89) | true | false |

Episode A có bốn transitions. Transition cuối đánh dấu terminated=True vì robot đạt mục tiêu. Trạng thái kế tiếp vẫn được lưu để kiểm tra terminal observation và tính toán return nếu cần.

### 4.3. Episode B: bị giới hạn thời gian

| Episode | Step | observed_at | action_at | next_observed_at | Observation t (x,y; speed; obstacle; goal; battery) | Action | Reward | Next observation | Terminated | Truncated |
| --- | ---: | --- | --- | --- | --- | --- | ---: | --- | --- | --- |
| B | 0 | 09:10:00.000 | 09:10:00.020 | 09:10:00.500 | (0,0; 0.0; 1.0; 12.0; 65) | MOVE_FORWARD | +0.2 | (0.2,0; 0.4; 0.8; 11.8; 65) | false | false |
| B | 1 | 09:10:00.500 | 09:10:00.520 | 09:10:01.000 | (0.2,0; 0.4; 0.8; 11.8; 65) | TURN_RIGHT | -0.5 | (0.2,-0.1; 0.1; 0.9; 11.9; 65) | false | false |
| B | 2 | 09:10:01.000 | 09:10:01.020 | 09:10:01.500 | (0.2,-0.1; 0.1; 0.9; 11.9; 65) | STOP | -0.1 | (0.2,-0.1; 0.0; 0.9; 11.9; 65) | false | true |

Episode B bị truncation do time limit của collector/môi trường. Truncated=True và terminated=False. Không nên coi đây là trạng thái terminal theo mục tiêu của MDP nếu giới hạn thời gian chỉ là giới hạn thu thập.

### 4.4. Scenario metadata

| Episode | Scenario | Obstacle density | Sensor noise | Payload | Lighting | Outcome |
| --- | --- | --- | --- | ---: | --- | --- |
| A | corridor_clear | low | low | 5 kg | normal | success |
| B | narrow_corridor | high | medium | 20 kg | dim | timeout |

Metadata scenario giải thích điều kiện mà trajectory được tạo ra. Chỉ ghi “episode B thất bại” là chưa đủ để biết policy gặp khó khăn do hành lang hẹp, tải trọng, ánh sáng hay nhiễu cảm biến.

### 4.5. Episode return

Return không chiết khấu:

\[
G_0=\sum_{t=0}^{T-1}r_{t+1}.
\]

Với Episode A:

\[
G_A=0.8+0.4+1.2+10.0=12.4.
\]

Với Episode B:

\[
G_B=0.2-0.5-0.1=-0.4.
\]

Nếu dùng discount factor:

\[
G_0=\sum_{t=0}^{T-1}\gamma^t r_{t+1}.
\]

Với thời lượng bước không đồng đều, discount theo số bước có thể không phản ánh thời gian thực. Có thể định nghĩa discount theo elapsed time, chẳng hạn \(\gamma(\Delta t)=e^{-\beta\Delta t}\), nếu bài toán được xây dựng theo continuous-time semantics. Phải dùng nhất quán trong training và evaluation.

## 5. Tạo trajectory ở dạng bảng và JSONL

### 5.1. JSONL cho transition

Mỗi dòng JSONL là một transition. Ví dụ rút gọn:

~~~json
{"episode_id":"A","step_index":0,"observed_at":"2026-01-10T09:00:00.000Z","action_at":"2026-01-10T09:00:00.020Z","next_observed_at":"2026-01-10T09:00:00.500Z","observation":{"x":0.0,"y":0.0,"speed":0.0,"obstacle_distance":3.0,"goal_distance":8.0,"battery":90.0},"action":"MOVE_FORWARD","reward":0.8,"next_observation":{"x":0.4,"y":0.0,"speed":0.8,"obstacle_distance":2.6,"goal_distance":7.6,"battery":90.0},"terminated":false,"truncated":false,"scenario_id":"A","scenario_type":"corridor_clear","behavior_policy":"policy_v1"}
{"episode_id":"A","step_index":1,"observed_at":"2026-01-10T09:00:00.500Z","action_at":"2026-01-10T09:00:00.520Z","next_observed_at":"2026-01-10T09:00:01.000Z","observation":{"x":0.4,"y":0.0,"speed":0.8,"obstacle_distance":2.6,"goal_distance":7.6,"battery":90.0},"action":"TURN_LEFT","reward":0.4,"next_observation":{"x":0.7,"y":0.1,"speed":0.5,"obstacle_distance":2.8,"goal_distance":7.3,"battery":90.0},"terminated":false,"truncated":false,"scenario_id":"A","scenario_type":"corridor_clear","behavior_policy":"policy_v1"}
{"episode_id":"A","step_index":2,"observed_at":"2026-01-10T09:00:01.000Z","action_at":"2026-01-10T09:00:01.020Z","next_observed_at":"2026-01-10T09:00:01.500Z","observation":{"x":0.7,"y":0.1,"speed":0.5,"obstacle_distance":2.8,"goal_distance":7.3,"battery":90.0},"action":"MOVE_FORWARD","reward":1.2,"next_observation":{"x":1.1,"y":0.2,"speed":0.8,"obstacle_distance":3.1,"goal_distance":6.8,"battery":89.0},"terminated":false,"truncated":false,"scenario_id":"A","scenario_type":"corridor_clear","behavior_policy":"policy_v1"}
{"episode_id":"A","step_index":3,"observed_at":"2026-01-10T09:00:01.500Z","action_at":"2026-01-10T09:00:01.520Z","next_observed_at":"2026-01-10T09:00:02.000Z","observation":{"x":1.1,"y":0.2,"speed":0.8,"obstacle_distance":3.1,"goal_distance":6.8,"battery":89.0},"action":"MOVE_FORWARD","reward":10.0,"next_observation":{"x":1.5,"y":0.2,"speed":0.0,"obstacle_distance":3.5,"goal_distance":0.0,"battery":89.0},"terminated":true,"truncated":false,"scenario_id":"A","scenario_type":"corridor_clear","behavior_policy":"policy_v1"}
~~~

Trong log thật, observation thường có nhiều chiều hơn. JSONL giữ được nested object nhưng cần schema/version để biết ý nghĩa từng key. Nếu dùng Parquet, có thể lưu nested columns hoặc flatten theo một schema cố định.

### 5.2. Chuẩn hóa schema

Một dataset cần có:
- schema version;
- observation feature names và units;
- action mapping;
- reward version;
- timestamp timezone;
- terminal/truncation convention;
- scenario taxonomy;
- policy provenance.

Nếu observation vector thay đổi thứ tự giữa các phiên bản, model có thể đọc sai feature dù shape không đổi. Ghi schema version và feature mapping cùng checkpoint.

### 5.3. Đồng bộ và resampling

Nếu sensor chạy ở tần suất khác nhau:
- đồng bộ theo timestamp;
- chọn interpolation/hold-last-value policy;
- ghi age của từng observation;
- đánh dấu sensor missing;
- tránh dùng dữ liệu đến sau action time.

Resampling có thể làm mất transient hoặc tạo dữ liệu giả. Không nội suy qua một khoảng mất dữ liệu dài mà không gắn quality flag.

## 6. Đánh giá chất lượng trajectory

### 6.1. Năm chiều chất lượng

Chất lượng dataset trajectory nên được đánh giá theo ít nhất năm chiều:

1. **Structural integrity:** schema, field types, episode IDs, step indices và ranh giới episode.
2. **Temporal integrity:** timestamp hợp lệ, thứ tự thời gian, latency và sampling intervals.
3. **Transition consistency:** observation, action, next observation và reward khớp semantics môi trường.
4. **Outcome quality:** success/failure, return, safety events và reward components.
5. **Provenance and reproducibility:** policy, environment version, seed, collector và reward version.

Một dataset có đủ trường nhưng timestamp sai vẫn không đáng tin. Một dataset có return cao nhưng chỉ chứa tình huống dễ cũng chưa đủ để huấn luyện policy robust.

### 6.2. Structural checks

Kiểm tra:
- episode_id không rỗng;
- step_index duy nhất trong episode;
- step bắt đầu theo convention đã chọn;
- transition không trùng;
- required fields không thiếu;
- observation/action có shape và dtype đúng;
- terminal flags là boolean;
- action thuộc miền hợp lệ;
- mỗi episode có ranh giới rõ.

Nếu episode bị chia thành nhiều file, cần ID ổn định và metadata cho biết các phần có nối tiếp nhau hay không.

### 6.3. Temporal checks

Kiểm tra:
- timestamp parse được và có timezone;
- observed_at không đi lùi trong episode;
- action_at không sớm hơn observed_at nếu semantics yêu cầu;
- next_observed_at không sớm hơn action_at;
- interval quá dài hoặc quá ngắn;
- duplicate timestamps bất thường;
- clock drift giữa sensor streams.

Khoảng thời gian lớn không tự động là lỗi: action có thể được giữ lâu hoặc collector chạy event-driven. Cần so với control frequency dự kiến.

### 6.4. Transition consistency

Với mỗi cặp transition liên tiếp trong cùng episode, thường kỳ vọng:

\[
o_{t+1}^{\mathrm{stored}}
\approx o_{t+1}^{\mathrm{next\_observation}}.
\]

Sai khác có thể đến từ:
- sensor noise;
- observation transformation;
- frame stacking;
- asynchronous sensor;
- serialization bug;
- dữ liệu bị lệch một bước.

Đặt tolerance theo feature và đơn vị. Với ảnh hoặc point clouds, có thể dùng hash, timestamp hoặc feature-level checks thay vì so sánh số học đơn giản.

### 6.5. Reward audit

Reward cần được kiểm tra:
- finite (không NaN/Inf);
- range và quantiles hợp lý;
- reward components có dấu đúng;
- reward terminal phù hợp event;
- clipping/normalization có được ghi;
- reward không bị cộng lặp do retry hoặc logging duplication.

Một reward outlier có thể là sự kiện hiếm hợp lệ, không nên tự động xóa. Hãy kiểm tra simulator logs, event flags và reward function version.

### 6.6. Episode outcome

Tùy tác vụ, ghi outcome:
- success;
- collision/failure;
- timeout;
- safety intervention;
- manual override;
- aborted due to infrastructure;
- unknown/incomplete.

Không suy success chỉ từ terminated=True vì terminal có thể biểu thị cả thành công lẫn thất bại. Cần outcome label hoặc terminal reason riêng.

## 7. Đánh giá độ phủ tình huống (scenario coverage)

### 7.1. Scenario taxonomy

Scenario mô tả điều kiện môi trường và nhiệm vụ. Với robot kho, có thể phân loại:

| Chiều tình huống | Mức ví dụ |
| --- | --- |
| Obstacle density | low, medium, high |
| Corridor width | wide, normal, narrow |
| Payload | empty, light, heavy |
| Lighting | normal, dim, glare |
| Sensor noise | low, medium, high |
| Dynamic obstacles | none, occasional, dense |
| Floor condition | dry, slippery, uneven |
| Goal location | near, far, occluded |
| Traffic | isolated, shared aisle, crossing |

Taxonomy nên gắn với yêu cầu an toàn và use case. Không cần tạo tích Descartes của mọi giá trị nếu nhiều tổ hợp không thể xảy ra hoặc không liên quan.

### 7.2. Scenario coverage ratio

Nếu có tập scenario cần kiểm thử \(\mathcal C_{\mathrm{required}}\), coverage:

\[
Coverage_{\mathrm{scenario}}=
\frac{|\mathcal C_{\mathrm{observed}}
\cap\mathcal C_{\mathrm{required}}|}
{|\mathcal C_{\mathrm{required}}|}.
\]

Chỉ số này trả lời bao nhiêu scenario bắt buộc đã xuất hiện. Nó không đo số episode, chất lượng trajectory hay mức đa dạng bên trong từng scenario.

Cần báo cả:
- số scenario đã thấy;
- số episode/transition mỗi scenario;
- số lần thành công/thất bại;
- số seed/biến thể;
- scenario chưa được quan sát.

### 7.3. Marginal coverage và joint coverage

Marginal coverage xem từng chiều riêng:
- có low/medium/high obstacle density không?
- có light/heavy payload không?
- có low/high sensor noise không?

Joint coverage xem tổ hợp:
- high obstacle density + heavy payload;
- dim lighting + high sensor noise;
- narrow corridor + dynamic obstacles.

Một dataset có đủ mọi giá trị riêng lẻ nhưng thiếu tổ hợp nguy hiểm vẫn có thể có joint coverage kém.

Không yêu cầu mọi tổ hợp đều phải có mặt nếu tổ hợp đó không khả thi. Hãy định nghĩa danh sách scenario hợp lệ và quan trọng trước khi tính coverage.

### 7.4. State-space coverage

State-space coverage xem các vùng trạng thái có được quan sát hay không. Ví dụ chia:
- speed thành các bins;
- obstacle distance thành các bins;
- goal distance thành các bins;
- battery thành các bins.

Với feature liên tục, có thể dùng domain bins được xác định trước. Nếu dùng quantile bins từ chính dataset, mọi bin có thể có số mẫu gần bằng nhau nhưng không cho biết vùng vật lý nào còn thiếu.

Coverage ratio theo bin:

\[
Coverage_{\mathrm{state}}=
\frac{\text{số state bins có ít nhất một quan sát}}
{\text{số state bins khả thi đã định nghĩa}}.
\]

Báo số lượng mẫu mỗi bin vì một bin có một observation chưa đủ để học dynamics ổn định.

### 7.5. Action coverage

Action coverage đo mức độ phong phú của hành động:
- discrete: số action xuất hiện/tổng action hợp lệ;
- continuous: histogram hoặc density theo từng chiều;
- parameterized: loại action và phân phối tham số.

Chỉ nhìn tần suất action tổng thể có thể gây hiểu lầm. MOVE_FORWARD xuất hiện nhiều có thể hợp lý vì robot thường di chuyển thẳng, nhưng cần xem action trong từng state/scenario.

### 7.6. State-action coverage

Offline RL cần dữ liệu hỗ trợ các action mà policy học được dự định chọn. Có thể xem số lần quan sát từng vùng state-action:

\[
N(s\text{-bin},a\text{-bin}).
\]

Nếu một vùng state có nhiều dữ liệu nhưng chỉ một action được thực hiện, policy tối ưu hóa có thể chọn action ngoài support của behavior data. Điều này làm tăng rủi ro extrapolation error ở offline RL.

State-action coverage không chứng minh policy mới an toàn. Nó chỉ cho biết dataset có bao phủ một số tổ hợp quan sát được theo cách phân bins đã chọn.

### 7.7. Rare-event coverage

Các tình huống hiếm thường quan trọng:
- obstacle xuất hiện đột ngột;
- sensor dropout;
- emergency stop;
- robot bị chặn;
- payload lệch;
- giao lộ đông;
- mất kết nối;
- safety override.

Báo số episode và số transition cho mỗi rare event, không chỉ tỷ lệ phần trăm. Với event rất hiếm, tỷ lệ nhỏ có thể tương ứng với quá ít ví dụ để học hoặc đánh giá.

## 8. Chỉ số đa dạng và phân phối

### 8.1. Entropy của action/scenario

Với phân phối category \(p_i\), entropy:

\[
H(X)=-\sum_i p_i\log p_i.
\]

Entropy cao có thể biểu thị phân phối đa dạng hơn. Entropy thấp có thể phản ánh policy tập trung vào vài hành động hoặc dataset chỉ có vài scenario.

Tuy nhiên, entropy cao không tự động tốt:
- hành động ngẫu nhiên có thể làm tăng entropy nhưng kém an toàn;
- scenario không quan trọng có thể chiếm nhiều dữ liệu;
- entropy không cho biết vùng hiếm quan trọng có đủ support hay không.

Có thể chuẩn hóa bằng \(\log K\) nếu có K categories hợp lệ, nhưng phải nêu K và danh sách categories.

### 8.2. Effective number of categories

Một cách diễn giải entropy là số category hiệu dụng:

\[
N_{\mathrm{eff}}=\exp(H(X)).
\]

Ví dụ entropy tương ứng với khoảng 4 category hiệu dụng không có nghĩa dataset thực tế chỉ có 4 category; nó là mức đa dạng tương đương một phân phối đều trên 4 nhóm.

### 8.3. Coverage không đồng nghĩa uniformity

Mục tiêu thường không phải làm mọi scenario có tần suất bằng nhau. Dữ liệu có thể cần:
- đại diện phân phối vận hành tự nhiên;
- tăng cường rare safety scenarios;
- giữ một tập challenge riêng;
- tách balanced evaluation khỏi prevalence-weighted evaluation.

Nên báo cả coverage và frequency distribution. Nếu oversample rare scenarios để training, giữ test theo phân phối mục tiêu hoặc báo cả hai kiểu evaluation.

### 8.4. Distribution distance

Có thể so sánh phân phối scenario/state giữa train và evaluation:
- histogram distance;
- Jensen–Shannon divergence;
- Wasserstein distance cho feature liên tục;
- population stability index;
- MMD hoặc embedding-space distance.

Các chỉ số này phát hiện khác biệt phân phối nhưng không tự chứng minh policy sẽ thất bại. Cần kết hợp với return, success rate, safety metrics và scenario-wise evaluation.

## 9. Đánh giá outcome và safety

### 9.1. Return distribution

Báo:
- mean return;
- median return;
- standard deviation;
- quantiles;
- worst-case hoặc lower-tail return;
- return theo scenario.

Mean return có thể che một nhóm episode thất bại nặng. Với hệ thống an toàn, cần xem phân phối và lower tail thay vì chỉ mean.

### 9.2. Success rate

\[
SuccessRate=
\frac{\text{số episode thành công}}
{\text{số episode hợp lệ đã đánh giá}}.
\]

Định nghĩa success phải rõ. Ví dụ robot đến goal trong tolerance, không va chạm và không cần manual intervention.

Nếu episode bị aborted do lỗi logging, không tự động tính là failure hoặc success. Ghi riêng incomplete/invalid và báo mẫu số.

### 9.3. Safety metrics

Tùy môi trường:
- collision rate;
- near-collision rate;
- emergency-stop rate;
- constraint violation rate;
- time outside safe region;
- maximum impact/force;
- human intervention rate;
- unsafe action rate.

Một policy có return cao nhưng collision rate cao không thể được đánh giá tốt chỉ bằng return. Safety metrics nên được xác định trước.

### 9.4. Episode length và efficiency

Báo:
- số steps;
- elapsed time;
- distance travelled;
- energy used;
- time-to-goal;
- idle time;
- number of interventions.

Episode ngắn không nhất thiết tốt: nó có thể kết thúc nhanh do va chạm. Cần liên hệ length với outcome.

### 9.5. Reward hacking và reward specification

Agent có thể tối đa hóa reward theo cách không phản ánh mục tiêu thật. Ví dụ:
- đứng yên để tránh collision penalty;
- đi vòng dài để tích reward progress;
- liên tục reset;
- khai thác bug trong simulator.

Audit reward components cùng outcome và safety events giúp phát hiện. Không xem return cao là bằng chứng đầy đủ của hành vi mong muốn.

## 10. Split và protocol cho trajectory dataset

### 10.1. Split theo episode

Không chia các transition ngẫu nhiên giữa train và test nếu mục tiêu là đánh giá trên episode mới. Các transition trong cùng episode có liên hệ mạnh và có thể chia sẻ cùng scenario/seed.

Một cách:
- train episodes: phần lớn episode;
- validation episodes: dùng chọn hyperparameters;
- test episodes: chỉ dùng báo cáo cuối.

### 10.2. Split theo scenario

Để đo khả năng generalization, giữ một số scenario hoặc tổ hợp scenario khỏi train:
- train: corridor wide/normal;
- validation: corridor narrow;
- test: narrow + high obstacle density + heavy payload.

Đây là đánh giá OOD theo scenario. Cần có đủ test episodes và seed để metric không bị chi phối bởi một episode đơn lẻ.

### 10.3. Split theo thời gian hoặc policy version

Nếu môi trường hoặc policy thay đổi theo thời gian:
- train dùng giai đoạn trước;
- validation dùng giai đoạn sau;
- test dùng giai đoạn mới nhất hoặc policy version chưa thấy.

Cách này phản ánh distribution shift và thay đổi collector. Ghi rõ version vì policy mới có thể thay đổi action distribution.

### 10.4. Replay buffer và dataset split

Replay buffer trong online RL thường lấy transition từ nhiều episode và có thể ưu tiên theo TD error. Dataset offline thường cố định và cần provenance rõ. Khi tạo split:
- không để một episode bị chia thành nhiều split;
- giữ scenario metadata;
- lưu subset indices;
- không dùng test để tune reward/model;
- ghi rõ prioritized sampling nếu dùng.

## 11. Python: kiểm tra tính toàn vẹn trajectory

Ví dụ dùng pandas với một bảng đã flatten observation thành các cột. Đây là schema minh họa; có thể điều chỉnh theo môi trường.

~~~python
import numpy as np
import pandas as pd


REQUIRED_COLUMNS = [
    "episode_id",
    "step_index",
    "observed_at",
    "action_at",
    "next_observed_at",
    "obs_x",
    "obs_y",
    "obs_speed",
    "obs_obstacle_distance",
    "obs_goal_distance",
    "reward",
    "next_obs_x",
    "next_obs_y",
    "action",
    "terminated",
    "truncated",
    "scenario_id",
    "scenario_type",
]


def validate_trajectory_table(frame):
    errors = []
    warnings = []

    missing_columns = [
        column for column in REQUIRED_COLUMNS
        if column not in frame.columns
    ]
    if missing_columns:
        return {
            "valid": False,
            "errors": [f"Missing columns: {missing_columns}"],
            "warnings": [],
        }

    data = frame.copy()

    if data["episode_id"].isna().any():
        errors.append("episode_id contains missing values")

    if data["step_index"].isna().any():
        errors.append("step_index contains missing values")

    if data.duplicated(["episode_id", "step_index"]).any():
        errors.append("Duplicate episode_id/step_index pairs")

    for flag in ("terminated", "truncated"):
        if data[flag].isna().any():
            errors.append(f"{flag} contains missing values")
        elif not data[flag].isin([True, False]).all():
            errors.append(f"{flag} must contain boolean values")

    if data["action"].isna().any():
        errors.append("action contains missing values")

    timestamp_columns = [
        "observed_at",
        "action_at",
        "next_observed_at",
    ]
    for column in timestamp_columns:
        data[column] = pd.to_datetime(
            data[column],
            errors="coerce",
            utc=True,
        )
        if data[column].isna().any():
            errors.append(f"{column} has missing or invalid timestamps")

    if data[timestamp_columns].notna().all().all():
        bad_action_time = (
            data["action_at"] < data["observed_at"]
        )
        bad_next_time = (
            data["next_observed_at"] < data["action_at"]
        )

        if bad_action_time.any():
            errors.append("action_at precedes observed_at")
        if bad_next_time.any():
            errors.append("next_observed_at precedes action_at")

    numeric_columns = [
        "obs_x",
        "obs_y",
        "obs_speed",
        "obs_obstacle_distance",
        "obs_goal_distance",
        "reward",
        "next_obs_x",
        "next_obs_y",
    ]
    for column in numeric_columns:
        values = pd.to_numeric(data[column], errors="coerce")
        if not np.isfinite(values.to_numpy(dtype=float)).all():
            errors.append(f"{column} contains non-finite values")

    if (pd.to_numeric(data["obs_speed"], errors="coerce") < 0).any():
        errors.append("obs_speed contains negative values")

    if (
        pd.to_numeric(
            data["obs_obstacle_distance"], errors="coerce"
        ) < 0
    ).any():
        errors.append("obs_obstacle_distance contains negative values")

    for episode_id, group in data.groupby("episode_id", sort=False):
        group = group.sort_values("step_index")
        steps = group["step_index"].to_numpy()

        if len(steps) > 0 and not np.array_equal(
            steps,
            np.arange(steps[0], steps[0] + len(steps)),
        ):
            errors.append(
                f"Non-consecutive step_index in episode {episode_id}"
            )

        if not group["observed_at"].is_monotonic_increasing:
            errors.append(
                f"observed_at is not monotonic in episode {episode_id}"
            )

        terminal = (
            group["terminated"].astype(bool)
            | group["truncated"].astype(bool)
        ).to_numpy()

        if terminal[:-1].any():
            errors.append(
                f"Terminal flag appears before final row in episode {episode_id}"
            )

        if terminal.sum() == 0:
            warnings.append(
                f"No terminal/truncation flag in episode {episode_id}; "
                "confirm whether this is an intentionally partial segment"
            )

        if (
            group["terminated"].astype(bool)
            & group["truncated"].astype(bool)
        ).any():
            errors.append(
                f"Both terminated and truncated are true in episode {episode_id}"
            )

    return {
        "valid": len(errors) == 0,
        "errors": errors,
        "warnings": warnings,
        "n_episodes": int(data["episode_id"].nunique()),
        "n_transitions": int(len(data)),
    }
~~~

Hàm trên kiểm tra các điều kiện cơ bản của schema ví dụ. Trong môi trường thật, cần bổ sung feature bounds, action bounds, timestamp semantics, sensor-specific missingness và transition consistency. Một số environment có thể cho phép terminal và truncation cùng xuất hiện theo quy ước riêng; nếu vậy phải sửa validator theo semantics đã định nghĩa thay vì áp dụng quy tắc cứng.

### 11.1. Kiểm tra continuity giữa transitions

~~~python
def check_observation_continuity(
    frame,
    columns=("x", "y"),
    atol=1e-5,
):
    issues = []

    for episode_id, group in frame.groupby("episode_id", sort=False):
        group = group.sort_values("step_index")

        for column in columns:
            current = group[f"next_obs_{column}"].to_numpy()[:-1]
            following = group[f"obs_{column}"].to_numpy()[1:]

            if len(current) and not np.allclose(
                current,
                following,
                atol=atol,
                rtol=0.0,
                equal_nan=False,
            ):
                issues.append({
                    "episode_id": episode_id,
                    "feature": column,
                    "issue": "next observation differs from following observation",
                })

    return issues
~~~

Continuity chính xác chỉ phù hợp nếu hai trường được tạo từ cùng snapshot và cùng preprocessing. Với sensor noise, asynchronous sampling hoặc frame stacking, dùng tolerance hoặc đồng bộ theo timestamp trước khi so sánh.

## 12. Python: báo cáo chất lượng episode và reward

~~~python
def episode_quality_report(frame):
    required = {
        "episode_id",
        "step_index",
        "reward",
        "terminated",
        "truncated",
    }
    missing = required - set(frame.columns)
    if missing:
        raise ValueError(f"Missing columns: {sorted(missing)}")

    rows = []

    for episode_id, group in frame.groupby("episode_id", sort=False):
        group = group.sort_values("step_index")
        rewards = pd.to_numeric(
            group["reward"], errors="coerce"
        ).to_numpy(dtype=float)

        rows.append({
            "episode_id": episode_id,
            "n_transitions": len(group),
            "return": float(np.nansum(rewards)),
            "mean_reward": float(np.nanmean(rewards)),
            "terminated": bool(group["terminated"].astype(bool).iloc[-1]),
            "truncated": bool(group["truncated"].astype(bool).iloc[-1]),
        })

    return pd.DataFrame(rows)
~~~

Hàm này dùng undiscounted return để minh họa. Nếu reward có discount hoặc elapsed time không đều, hãy tính return theo convention của môi trường. Cần loại/đánh dấu episode có reward thiếu thay vì để nansum biến toàn bộ reward thiếu thành zero mà không cảnh báo trong báo cáo cuối.

## 13. Python: scenario và action coverage

### 13.1. Coverage theo taxonomy đã định nghĩa

~~~python
def scenario_coverage(
    frame,
    required_scenarios,
    scenario_column="scenario_type",
):
    observed = set(
        frame[scenario_column].dropna().astype(str).unique()
    )
    required = set(map(str, required_scenarios))

    covered = sorted(observed & required)
    missing = sorted(required - observed)

    ratio = (
        len(covered) / len(required)
        if required else float("nan")
    )

    counts = (
        frame[frame[scenario_column].astype(str).isin(required)]
        .groupby(scenario_column)
        .size()
        .to_dict()
    )

    return {
        "coverage_ratio": ratio,
        "covered_scenarios": covered,
        "missing_scenarios": missing,
        "transition_counts": counts,
    }
~~~

Danh sách required_scenarios cần được định nghĩa trước dựa trên use case. Nếu scenario có nhiều mức kết hợp, hãy dùng scenario_id hoặc key tổng hợp đã chuẩn hóa thay vì chỉ một cột scenario_type.

### 13.2. Phân phối action

~~~python
def action_coverage(frame, valid_actions):
    counts = (
        frame["action"]
        .value_counts(dropna=False)
        .reindex(valid_actions, fill_value=0)
    )

    observed = int((counts > 0).sum())
    total = len(valid_actions)

    probabilities = counts / counts.sum() if counts.sum() else counts
    nonzero = probabilities[probabilities > 0]

    entropy = float(
        -(nonzero * np.log(nonzero)).sum()
    ) if len(nonzero) else float("nan")

    return {
        "counts": counts.to_dict(),
        "action_coverage_ratio": (
            observed / total if total else float("nan")
        ),
        "entropy": entropy,
        "effective_action_count": (
            float(np.exp(entropy)) if np.isfinite(entropy)
            else float("nan")
        ),
    }
~~~

Action coverage ở đây chỉ đếm action xuất hiện trong toàn dataset. Cần bổ sung phân phối action theo scenario và state bins để biết action có xuất hiện trong điều kiện phù hợp hay không.

### 13.3. State bins và state-action coverage

~~~python
def state_action_coverage(
    frame,
    state_column,
    bin_edges,
    valid_actions,
):
    data = frame[[state_column, "action"]].copy()
    data["state_bin"] = pd.cut(
        data[state_column],
        bins=bin_edges,
        include_lowest=True,
        right=False,
    )

    data = data.dropna(subset=["state_bin", "action"])

    observed_pairs = set(
        zip(data["state_bin"].astype(str), data["action"].astype(str))
    )

    feasible_pairs = {
        (str(state_bin), str(action))
        for state_bin in data["state_bin"].cat.categories
        for action in valid_actions
    }

    coverage = (
        len(observed_pairs & feasible_pairs) / len(feasible_pairs)
        if feasible_pairs else float("nan")
    )

    counts = (
        data.groupby(["state_bin", "action"], observed=False)
        .size()
        .rename("count")
        .reset_index()
    )

    return {
        "state_action_coverage_ratio": coverage,
        "observed_pairs": len(observed_pairs),
        "feasible_pairs_assumed": len(feasible_pairs),
        "counts": counts,
    }
~~~

Hàm trên giả định mọi action đều khả thi ở mọi state bin. Trong thực tế, giả định này có thể sai, ví dụ một số action bị safety controller vô hiệu hóa trong vùng nguy hiểm. Khi đó hãy truyền danh sách feasible state-action pairs từ domain rules; nếu không, coverage ratio có thể bị đánh giá thấp một cách giả tạo.

### 13.4. Scenario coverage theo nhiều chiều

Có thể tạo key tổ hợp:

~~~python
def add_scenario_key(frame, columns):
    data = frame.copy()
    data["scenario_key"] = (
        data[columns]
        .astype("string")
        .fillna("UNKNOWN")
        .agg("|".join, axis=1)
    )
    return data


scenario_columns = [
    "obstacle_density",
    "corridor_width",
    "payload_group",
    "sensor_noise",
]

# scenario_frame = add_scenario_key(frame, scenario_columns)
# joint_counts = scenario_frame["scenario_key"].value_counts()
~~~

Trước khi tính joint coverage, chuẩn hóa category labels và xác định các tổ hợp khả thi. Giá trị UNKNOWN phải được báo riêng; không coi missing scenario metadata là một scenario hợp lệ đã được phủ.

## 14. Diễn giải chất lượng và độ phủ cùng nhau

### 14.1. Dataset sạch nhưng thiếu coverage

Ví dụ dataset có:
- timestamp hoàn chỉnh;
- reward hợp lệ;
- episode boundaries đúng;
- không có transition duplicate;
- nhưng 95% episode là corridor rộng, không có dynamic obstacles.

Đây là dataset chất lượng cấu trúc tốt nhưng coverage không phù hợp nếu policy cần hoạt động trong kho đông đúc.

### 14.2. Coverage rộng nhưng chất lượng kém

Dataset có thể chứa đủ scenario nhưng:
- timestamp bị lệch;
- action mapping sai;
- reward không nhất quán;
- episode ID bị trùng;
- sensor values không đúng đơn vị.

Coverage cao không cứu được transition sai. Trước tiên phải bảo đảm data integrity.

### 14.3. Return cao nhưng thiếu rare-event support

Một behavior policy có thể đạt return cao vì chỉ gặp tình huống dễ. Dataset như vậy có thể hữu ích để học hành vi cơ bản nhưng không đủ cho policy cần xử lý rare safety events.

Báo riêng:
- return theo scenario;
- collision/near-collision;
- rare-event episode count;
- behavior policy distribution;
- action support trong vùng khó.

### 14.4. Coverage cao nhưng action support yếu

Một scenario có thể xuất hiện hàng nghìn lần nhưng behavior policy chỉ thực hiện một action. Offline RL có thể thiếu dữ liệu để đánh giá các action thay thế trong vùng đó.

Cần xem state-action support, không chỉ scenario count. Coverage theo bin vẫn là xấp xỉ; dữ liệu liên tục có thể cần density estimation, nearest-neighbor support hoặc representation-space analysis.

### 14.5. Không gộp mọi chiều thành một score tùy tiện

Có thể lập dashboard nhiều chiều:
- structural validity;
- temporal validity;
- transition consistency;
- outcome/safety;
- scenario coverage;
- state-action support;
- provenance completeness.

Nếu tạo một composite score, phải công bố weights và lý do. Trong nhiều trường hợp, một bảng chỉ số riêng hữu ích và dễ kiểm toán hơn một điểm tổng.

## 15. Thu thập bổ sung khi coverage còn thiếu

### 15.1. Xác định gap trước khi thu thập

Dựa trên scenario matrix, liệt kê:
- scenario chưa xuất hiện;
- scenario có quá ít episodes;
- state bins có support thấp;
- action hiếm trong vùng state quan trọng;
- rare events chưa được quan sát;
- policy versions còn thiếu.

Không thu thập thêm dữ liệu chỉ để tăng tổng transition count.

### 15.2. Targeted scenario generation

Trong simulator, có thể tạo scenario có chủ đích:
- tăng obstacle density;
- giảm corridor width;
- thay payload;
- thêm sensor noise;
- thay initial position;
- tạo dynamic obstacles.

Giữ seed và cấu hình để tái lập. Scenario synthetic cần được đánh dấu và đánh giá khoảng cách với môi trường thật.

### 15.3. Behavior policy diversity

Có thể thu thập từ:
- scripted baseline;
- random policy có giới hạn an toàn;
- trained checkpoints ở nhiều giai đoạn;
- expert demonstrations;
- policy có exploration khác nhau.

Không đưa random actions vào môi trường thật nếu chưa có safety constraints. Trong simulator, vẫn cần ghi policy identity và giới hạn hành động.

### 15.4. Active data collection

Một vòng thu thập có thể:
1. đánh giá coverage hiện tại;
2. xác định scenario/state-action gap;
3. chọn scenario hoặc initial conditions;
4. chạy collector với policy phù hợp;
5. kiểm tra dữ liệu mới;
6. cập nhật coverage dashboard;
7. đánh giá lại outcome và safety.

Đây là quy trình lặp. Dữ liệu mới có thể mở thêm vùng state chưa biết, vì vậy coverage phải được tính lại sau mỗi batch.

## 16. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ lưu observation và action | Không thể tái dựng transition/reward đầy đủ | Lưu reward, next observation và flags |
| Không có episode_id | Không biết ranh giới episode | Gán ID duy nhất |
| Dùng step index thay timestamp | Mất thông tin latency và thời lượng | Lưu timestamp và time delta |
| Gộp terminated và truncated | Bootstrap/return semantics sai | Lưu hai flags riêng |
| Gọi mọi terminated là success | Success rate sai | Lưu terminal reason/outcome |
| Reward không có version | Không tái lập reward | Lưu reward function version |
| Action thiếu đơn vị/mapping | Không diễn giải được control | Lưu action schema và actuator mapping |
| Observation thiếu feature units | Feature sai scale | Version hóa schema/units |
| Split transition ngẫu nhiên | Leakage giữa cùng episode | Split theo episode/scenario/time |
| Chỉ báo tổng return | Che thất bại ở scenario hiếm | Báo outcome theo scenario |
| Chỉ đếm scenario đã xuất hiện | Một episode cũng được tính là coverage | Báo cả episode/transition support |
| Dùng marginal coverage thay joint coverage | Bỏ sót tổ hợp rủi ro | Theo dõi joint scenarios |
| Entropy cao được coi là tốt | Có thể chỉ phản ánh action ngẫu nhiên | Kết hợp quality, safety và support |
| Mọi state-action bin đều coi khả thi | Coverage bị đánh giá sai | Định nghĩa feasible pairs |
| Xóa reward outlier tự động | Mất rare event hoặc terminal reward | Audit event và reward components |
| Nội suy sensor gap không đánh dấu | Tạo observation giả | Ghi missingness và data age |
| Dùng dữ liệu tương lai trong observation | Temporal leakage | Kiểm tra availability timestamp |
| Dataset rộng nhưng policy provenance thiếu | Không biết hành vi sinh dữ liệu | Ghi policy/version/seed |
| Tăng transition count mà không tăng diversity | Coverage không cải thiện | Targeted scenario collection |

## 17. Quy trình đánh giá trajectory dataset

1. **Khóa schema:** định nghĩa observation, action, reward, timestamps và flags.
2. **Xác định episode semantics:** reset, success, failure, terminated và truncated.
3. **Kiểm tra structural integrity:** missing, duplicates, types và shapes.
4. **Kiểm tra temporal integrity:** timezone, ordering, latency và interval.
5. **Kiểm tra transition consistency:** observation-next observation, action và dynamics constraints.
6. **Audit reward:** range, components, clipping và version.
7. **Tổng hợp episode outcomes:** return, length, success, timeout và safety.
8. **Xây scenario taxonomy:** định nghĩa marginal/joint scenarios cần thiết.
9. **Đo state/action coverage:** bins, distributions và state-action support.
10. **Đánh giá rare events:** số episode, outcome và support.
11. **Chọn split:** episode, time hoặc held-out scenarios.
12. **Bổ sung dữ liệu:** targeted simulator runs hoặc behavior policies đa dạng.
13. **Tái kiểm tra:** chạy validator và coverage report trên dataset mới.
14. **Lưu provenance:** environment, policy, seed, schema, reward và collector version.

### 17.1. Mẫu báo cáo dataset

| Hạng mục | Kết quả cần ghi |
| --- | --- |
| Dataset/schema version | ... |
| Environment/version | ... |
| Number of episodes | ... |
| Number of transitions | ... |
| Episode length distribution | ... |
| Timestamp validity/latency | ... |
| Missing/duplicate rate | ... |
| Transition consistency | ... |
| Reward distribution/version | ... |
| Success/failure/timeout rates | ... |
| Safety event counts | ... |
| Behavior policy versions | ... |
| Scenario coverage | ... |
| Joint scenario coverage | ... |
| State-bin coverage | ... |
| Action distribution | ... |
| State-action support | ... |
| Rare-event support | ... |
| Train/validation/test split | ... |
| Known limitations | ... |

## 18. Bài tập và tự đối chiếu

### 18.1. Đề bài

1. Phân biệt transition, episode và trajectory.
2. Một transition có observation, action, reward và next observation. Vì sao vẫn cần episode_id và step_index?
3. Giải thích khác biệt giữa terminated và truncated.
4. Vì sao nên lưu observed_at, action_at và next_observed_at riêng?
5. Với Episode A có rewards 0,8; 0,4; 1,2; 10,0, tính undiscounted return.
6. Với Episode B có rewards 0,2; -0,5; -0,1, tính undiscounted return.
7. Một dataset có 100.000 transitions nhưng 99% từ corridor rộng. Có thể kết luận coverage tốt không?
8. Mỗi giá trị obstacle density, payload và sensor noise đều xuất hiện riêng lẻ. Vì sao vẫn cần joint coverage?
9. Action entropy cao có luôn tốt cho offline RL không?
10. Một episode kết thúc bằng terminated=True. Có thể kết luận robot thành công không?
11. Vì sao random transition split có thể gây leakage?
12. Một source sensor được lấy mẫu 10 Hz, source khác 25 Hz. Có nên ghép theo index không?
13. Dataset có đủ scenario nhưng reward chứa NaN ở 2% transitions. Cần đánh giá thế nào?
14. Vì sao cần ghi behavior policy và policy version?
15. State-action bin có count bằng zero. Điều đó chứng minh action đó không thể thực hiện trong state đó không?
16. Nêu ba chỉ số nên báo ngoài mean return cho hệ thống robot.
17. Nếu scenario rare safety chưa có trong dataset, nên bổ sung dữ liệu thế nào trong simulator?
18. Một trajectory bị collector dừng giữa episode. Có nên đặt terminated=True không?

### 18.2. Tự đối chiếu

1. Transition là một bước tương tác; episode là một lần chạy từ reset tới kết thúc; trajectory là chuỗi transition theo thứ tự trong episode.
2. Hai trường này xác định thứ tự và nhóm transition, giúp tái dựng episode, phát hiện gap/duplicate và split không leakage.
3. Terminated là trạng thái terminal theo MDP; truncated là dừng do giới hạn ngoài terminal, ví dụ time limit. Cách bootstrap phụ thuộc semantics thuật toán và môi trường.
4. Ba mốc cho biết thời điểm agent quan sát, phát action và nhận dữ liệu kế tiếp; từ đó tính latency, elapsed time và kiểm tra temporal ordering.
5. \(G_A=0,8+0,4+1,2+10,0=12,4\).
6. \(G_B=0,2-0,5-0,1=-0,4\).
7. Không. Transition count lớn nhưng scenario distribution lệch, thiếu coverage ở các tình huống khó. Cần báo scenario support và mục tiêu triển khai.
8. Các yếu tố có thể tương tác. Ví dụ heavy payload cùng high obstacle density có thể tạo dynamics khó mà không xuất hiện trong từng marginal category riêng.
9. Không. Entropy cao có thể đến từ action ngẫu nhiên hoặc unsafe. Cần xem action theo state, return, safety và behavior policy.
10. Không. Terminated chỉ cho biết episode chạm terminal condition. Cần terminal reason hoặc outcome label để phân biệt success/failure.
11. Các transition cùng episode phụ thuộc và chia sẻ scenario/state history; nếu tách ngẫu nhiên, train và test có thể chứa những bước gần kề của cùng episode.
12. Không. Index tương ứng thời điểm khác nhau do sampling rates khác; cần timestamp alignment, resampling hoặc windowing.
13. Dataset có thể có coverage rộng nhưng quality chưa đạt. Cần xác định NaN là logging failure hay missing reward có chủ đích; sửa/loại theo policy có kiểm toán và báo support còn lại.
14. Để biết dữ liệu được tạo từ chính sách nào, mức exploration và phiên bản nào; điều này quan trọng cho behavior distribution và offline policy support.
15. Không. Có thể action bị policy không chọn, dữ liệu quá ít hoặc binning quá thô. Cần phân biệt thiếu quan sát với action infeasible theo domain constraints.
16. Success rate, collision/near-collision rate, lower-tail return, timeout rate, intervention rate hoặc energy/time efficiency.
17. Dùng targeted scenario generation với cấu hình/seed có kiểm soát; chạy collector/policy phù hợp trong simulator, ghi scenario metadata và đánh giá safety/outcome. Không coi synthetic coverage là bằng chứng hoàn toàn tương đương thực địa.
18. Không. Nếu collector dừng ngoài terminal condition, ghi truncated=True hoặc partial/incomplete theo schema; không gán terminated=True giả tạo.

## 19. Checklist chuẩn bị và đánh giá trajectory

- [ ] Đã định nghĩa episode, transition và trajectory semantics.
- [ ] Đã lưu episode_id và step_index ổn định.
- [ ] Đã lưu observation, action, reward và next observation.
- [ ] Đã ghi action units, dimensions và actuator mapping.
- [ ] Đã ghi observed_at, action_at và next_observed_at.
- [ ] Đã chuẩn hóa timezone, clock source và timestamp precision.
- [ ] Đã phân biệt terminated, truncated và collector interruption.
- [ ] Đã lưu terminal reason và outcome label.
- [ ] Đã version hóa observation schema và reward function.
- [ ] Đã lưu behavior policy, policy version, environment version và seed.
- [ ] Đã kiểm tra missing values, duplicate transitions và step gaps.
- [ ] Đã kiểm tra timestamp order, latency và sampling intervals.
- [ ] Đã kiểm tra transition continuity theo tolerance phù hợp.
- [ ] Đã audit reward outliers và reward components.
- [ ] Đã báo episode return, length, success, timeout và safety events.
- [ ] Đã định nghĩa scenario taxonomy và required scenarios.
- [ ] Đã báo marginal và joint scenario coverage.
- [ ] Đã đo state-bin, action và state-action support.
- [ ] Đã báo số episode/transition của rare events.
- [ ] Đã split theo episode/time/scenario phù hợp mục tiêu.
- [ ] Đã xác định feasible state-action pairs trước khi tính coverage.
- [ ] Đã lập kế hoạch thu thập bổ sung cho những gap quan trọng.
- [ ] Đã lưu schema, split indices, policy provenance và validator results.

**Kết luận:** Một trajectory hữu ích phải tái dựng được điều agent quan sát, hành động nào được thực hiện, reward nào phát sinh và môi trường phản hồi vào thời điểm nào. Chất lượng cần được kiểm tra ở mức transition lẫn episode, bao gồm schema, timestamp, continuity, reward và outcome. Độ phủ cần xem đồng thời scenario, state, action và state-action; marginal coverage không thay thế joint coverage, còn entropy cao không tự chứng minh dữ liệu tốt. Khi dùng cho offline RL, provenance của behavior policy và support của các hành động đặc biệt quan trọng. Chỉ sau khi kiểm tra cả integrity, outcome và coverage mới có thể quyết định dataset đã đủ đại diện cho tình huống triển khai hay cần thu thập bổ sung.
