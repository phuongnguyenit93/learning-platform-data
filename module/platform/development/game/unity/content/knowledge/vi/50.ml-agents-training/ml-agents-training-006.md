# Huấn luyện nhiều lượt rồi xem lại các lần điểm cao nhưng Agent không tới đích

Một Agent trong Unity được huấn luyện đi từ khu xuất phát tới cổng đích. Sau vài lần chạy `mlagents-learn`, biểu đồ `Environment/Cumulative Reward` tăng liên tục; có episode đạt hơn 7 điểm. Tuy nhiên, khi mở Unity để xem, Agent **đi vòng gần cổng, dừng trước vạch đích và chờ hết thời gian**. Một người chỉ xem đường reward trung bình có thể tưởng chính sách đã học tốt. Thực tế, Agent đang tối ưu **hàm thưởng được lập trình** chứ không nhất thiết tối ưu **điều kiện thắng mà người thiết kế mong muốn**.

Bài thuộc chương **Huấn luyện với ML-Agents** của module **GAME_UNITY**: phát triển và phát hành trò chơi Unity, tổ chức scene, GameObject/prefab, viết C#/MonoBehaviour, tích hợp vật lý, hình ảnh, âm thanh, tài nguyên và đo hiệu năng trên thiết bị đích. Ta sẽ xây một quy trình điều tra: **chạy nhiều training runs độc lập → thu thập cả reward và thành công thực → lọc episode reward cao nhưng thất bại → tái hiện quỹ đạo/nguồn thưởng → sửa reward/quan sát/điều kiện kết thúc → đánh giá lại trên seed chưa dùng huấn luyện**.

> **Ranh giới kỹ thuật:** Ví dụ trình bày kiến trúc Unity ML-Agents và PPO thường gặp. Tên API, gói `com.unity.ml-agents`, Python `mlagents`, YAML schema, CLI flags và TensorBoard có thể thay đổi theo phiên bản; luôn đối chiếu đúng cặp Unity package/Python trainer của project. Chưa có quá trình training hoặc PlayMode/Player evaluation thật được chạy khi soạn bài. Tất cả log và số liệu trong bài là **giả lập để minh họa cách ra quyết định**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích tại sao **reward trung bình cao không đồng nghĩa tỷ lệ tới đích cao**.
2. Phân biệt `AddReward`, cumulative reward, goal-success event và lý do kết thúc episode.
3. Định nghĩa một **điều kiện tới đích độc lập** với reward shaping.
4. Tạo nhiều training runs với seed/config được ghi lại và không ghi đè kết quả.
5. Ghi **per-episode metrics**: reward, success, length, min/final distance, timeout và hành vi đứng yên/đi vòng.
6. Phát hiện **reward hacking**, reward tích lũy khi đứng gần đích, sai điều kiện trigger và lỗi quan sát.
7. So sánh các nhóm **high reward + success** với **high reward + failure**.
8. Thu thập episode trace và xem lại hành động, vị trí và nguồn thưởng ở những ca bất thường.
9. Sửa hàm thưởng để ưu tiên mục tiêu thật; kiểm tra ảnh hưởng của time penalty và potential-based shaping.
10. Đánh giá mô hình sau huấn luyện trên **nhiều episode/seed độc lập**, không chỉ chọn một lần nhìn đẹp.
11. Dùng unit/PlayMode tests để kiểm luật thưởng và điều kiện kết thúc trước khi tốn giờ training.
12. Trình bày kết luận có bằng chứng thay vì tuyên bố “Agent học tốt vì reward đã tăng”.

## 2. Reward là tín hiệu học; thành công là điều kiện gameplay

Mục tiêu thiết kế:

> Agent phải đi vào vùng goal bán kính `0,6` world units trước khi hết tối đa `400` quyết định.

Hàm thưởng có thể bao gồm các khoản phụ:

- Thưởng khi di chuyển gần đích.
- Phạt nhẹ để rút ngắn thời gian.
- Phạt ra khỏi biên.
- Thưởng lớn khi **thực sự chạm điều kiện goal**.

Nhưng **tổng reward** là tổng các giá trị do code cộng vào; nó không tự nói Agent đã tới đích.

\[
R_{\mathrm{episode}}=\sum_{t=0}^{T-1} r_t
\]

\[
\mathrm{Success} =
\begin{cases}
1 & \text{khi điều kiện goal độc lập được xác nhận}\\
0 & \text{nếu episode kết thúc vì timeout, rơi khỏi map hoặc lỗi khác}
\end{cases}
\]

Trong bài, `Success` chỉ được gán `true` khi **khoảng cách trên mặt phẳng XZ** giữa Agent và tâm mục tiêu không lớn hơn `goalRadius = 0,6`. Những điều kiện như “gần goal trong 2 m” hoặc “reward vượt 5” **không** được tính là thành công.

### Cặp kết quả khác nhau nhưng dễ nhầm

| Cumulative reward | Goal reached | Diễn giải |
| --- | --- | --- |
| Cao | **Có** | Ứng viên tốt, còn kiểm thời gian, quỹ đạo và ổn định |
| Cao | **Không** | **Đáng điều tra:** reward loophole, timeout, trigger hoặc observation |
| Thấp | **Có** | Đích đạt nhưng reward thiết kế có thể chưa phản ánh đúng |
| Thấp | **Không** | Thất bại rõ; xem exploration/observation/action |

**Không đổi định nghĩa “thành công” thành `cumulativeReward > threshold`**. Làm vậy khiến mô hình có thể gian lận chỉ số chính mà test vốn cần phát hiện.

## 3. Đề bài mô phỏng: sân thử GoalArena

Ta chọn môi trường nhỏ để nhìn rõ lỗi; sau đó mới nâng độ phức tạp bằng mê cung hoặc vật cản.

| Tham số | Giá trị **giả định của bài** |
| --- | --- |
| Scene | `GoalArena` |
| Agent spawn | `(0, 0, 0)` |
| Goal | `(8, 0, 0)` |
| Goal radius | `0,6` world units |
| Vùng “gần goal” để phân tích | Trong `2,0` units, **không phải vùng thắng** |
| Biên hợp lệ | X/Z trong ±`12` units |
| Điều khiển | Hai hành động liên tục X/Z trong `[-1, 1]` |
| Move speed | `3` units/giây trên nền phẳng |
| Decision period | `1` physics step |
| Tối đa mỗi episode | `400` decisions, do script kết thúc |
| Goal reward | `+1,0` |
| Step cost | `-0,001` mỗi decision |
| Thưởng proximity **có lỗi** | `+0,04` mỗi decision khi đứng trong vòng `2,0` |
| Out-of-bounds penalty | `-0,5` |
| Timeout penalty | `-0,2` |
| Giải pháp thay thế | Thưởng tiến bộ theo **thay đổi khoảng cách**, không thưởng khi đứng yên |

**Điểm được cho để minh họa, không phải thông số PPO tối ưu mặc định.** Khi dùng physics gravity, input rotation, pathfinding hoặc nhiều spawn, cần sửa quan sát/action/goal detector tương ứng.

### Vì sao proximity reward dễ tạo thất bại điểm cao?

Giả sử Agent vào vòng bán kính 2 m nhưng dừng **ngoài** bán kính 0,6 m. Nếu đứng lại 300 decisions trong vùng proximity, nó nhận:

\[
300 \times 0,04 - 300 \times 0,001 = 11,7
\]

Chỉ từ đoạn đứng gần đích, Agent đã kiếm **11,7 điểm** mà chưa có `goalReached`. Nếu đi tiếp vào goal sớm, nó chỉ nhận một lần `+1`, và episode kết thúc — không còn cơ hội nhận `+0,04` lặp lại. Đây là một động lực sai được tạo ra bởi reward function.

Công thức 5,7 giả định chỉ tính đúng 300 bước đứng trong vùng; **chưa cộng/phạt các bước di chuyển trước đó**. Trường hợp này đủ cho thấy tại sao “reward cao” có thể đi ngược “đi tới goal”.

## 4. Khác nhau giữa Agent, Academy, Behavior và trainer

~~~mermaid
flowchart LR
    A[Unity scene + Agent] --> B[Observations]
    B --> C[Policy / PPO trainer]
    C --> D[Continuous actions]
    D --> E[Environment movement]
    E --> F[Rewards + terminal signals]
    F --> C
    F --> G[Episode diagnostics]
    G --> H[Per-run report + high-reward failures]
~~~

| Thành phần | Vai trò trong bài |
| --- | --- |
| **`Agent`** | `OnEpisodeBegin` reset, `CollectObservations` gửi trạng thái, `OnActionReceived` áp action/score |
| **`Behavior Parameters`** | Behavior Name, vector observations, continuous action count, mode |
| **`DecisionRequester`** | Cấp quyết định định kỳ theo Academy ticks |
| **`Academy` / StatsRecorder** | Điều phối môi trường và ghi các custom scalar metrics |
| **PPO trainer** | Học policy từ observation/action/reward/termination |
| **Model/policy checkpoint** | Trạng thái đã học tại một mốc training |
| **Results/TensorBoard** | Biểu đồ theo bước training và scalars |
| **Evaluation harness** | Chạy policy không học, thu per-episode success/trace |

### Hai dạng kết thúc không giống nhau

- **Goal:** Agent đạt điều kiện đã định; nhận terminal reward `+1` và gọi `EndEpisode()`.
- **Timeout:** hết `400` decisions mà không vào goal; ghi `goalReached=false` rồi `EndEpisode()`.

Trong một số phiên bản ML-Agents, `Max Step` của Agent có thể tự chấm dứt episode. **Ví dụ ở bài này chủ động quản lý timeout bằng script**, nên đặt **Agent Max Step = 0 (không tự hết hạn)** trong Inspector để tránh việc engine kết thúc trước khi mã ghi lý do. Nếu dùng Max Step của ML-Agents, phải nối thêm cơ chế quan sát/terminal logging riêng cho timeout đó.

**Terminal signal và cumulative reward là hai biến độc lập.** Code không được quyết định `goalReached` chỉ từ số reward.

## 5. Kịch bản huấn luyện nhiều lượt

Một lần training có thể cho reward curve đẹp do khởi tạo ngẫu nhiên hoặc tình huống Agent gặp được. Để đánh giá chắc hơn, thực hiện nhiều run **độc lập** với config cố định và seed khác nhau.

### Nhóm run thí nghiệm

| Run | Seed huấn luyện | Config | Start model | Mục đích |
| --- | ---: | --- | --- | --- |
| `goal_s101_baseline` | 101 | reward gần đích có lỗi | Khởi tạo mới | Tìm failure |
| `goal_s202_baseline` | 202 | Cùng baseline | Khởi tạo mới | Kiểm biến thiên |
| `goal_s303_baseline` | 303 | Cùng baseline | Khởi tạo mới | Không chỉ dựa một seed |
| `goal_s101_fixed` | 101 | Reward sửa | Khởi tạo mới | So cùng seed với baseline |
| `goal_s202_fixed` | 202 | Reward sửa | Khởi tạo mới | So cùng seed |
| `goal_s303_fixed` | 303 | Reward sửa | Khởi tạo mới | Kiểm tính ổn định |

Cần giữ cố định **sân thử, spawn distribution, goal, observation schema, action schema, training budget và phiên bản toolchain** khi so baseline với bản sửa. Nếu đổi cùng lúc thuật toán, camera, obstacle và reward, không thể quy kết cải thiện cho riêng reward.

### Những nguồn ngẫu nhiên cần ghi

- Python/torch/trainer seed do CLI cấp.
- Unity `Random.InitState` / environment randomization seed, nếu có.
- Spawn/goal positions, obstacle layouts, curriculum stage.
- Number of parallel environments, physics timestep, decision period.
- Nền tảng chạy inference/evaluation và version packages.

**Đặt `--seed` cho trainer không tự biến toàn bộ Unity physics/async GPU training thành deterministic trên mọi máy.** Seed giúp **tăng khả năng tái hiện**, không phải bảo đảm tuyệt đối cùng trajectory.

## 6. PPO YAML minh họa và thông số phải ghi

Một tệp cấu hình thường đặt trong project training (không phải file được tạo thêm cho module bài học này):

~~~yaml
behaviors:
  GoalNavigator:
    trainer_type: ppo
    hyperparameters:
      batch_size: 1024
      buffer_size: 10240
      learning_rate: 3.0e-4
      beta: 5.0e-3
      epsilon: 0.2
      lambd: 0.95
      num_epoch: 3
      learning_rate_schedule: linear
    network_settings:
      normalize: false
      hidden_units: 128
      num_layers: 2
    reward_signals:
      extrinsic:
        gamma: 0.99
        strength: 1.0
    keep_checkpoints: 5
    max_steps: 500000
    time_horizon: 64
    summary_freq: 10000
~~~

**Tên behavior `GoalNavigator` phải khớp Behavior Name trong Inspector**. Các trường được minh họa theo phong cách ML-Agents PPO; kiểm tra YAML schema tương ứng Python package đã cài. Không copy config từ một release cũ vào trainer mới mà bỏ qua lỗi version mismatch.

### Thứ gì phải bất biến khi so sánh?

| Nhóm | Giá trị nên khóa |
| --- | --- |
| Trainer | PPO settings, network architecture, `max_steps` |
| Environment | Arena version/obstacles, spawn/goal distribution |
| Unity | Editor package versions, physics step, decision period |
| Policy IO | Observations + normalization, continuous action count |
| Logging | Scalar names, episode terminal criteria |
| Evaluation | Same fixed evaluation seeds/mixes, same episode limit |
| Artifacts | Model checkpoint ID, config hash, Git SHA |

**`max_steps = 500000` là training budget của trainer**, không phải giới hạn thời gian **mỗi episode**. Chúng có đơn vị và mục đích khác nhau.

## 7. Khởi chạy các run không ghi đè nhau

Ví dụ minh họa trên một máy Windows có Unity Player build đã xuất ra và Python trainer tương thích:

~~~powershell
mlagents-learn Config/goal_ppo.yaml --run-id=goal_s101_baseline --seed=101 --env="Builds/GoalArena/GoalArena.exe" --num-envs=4 --no-graphics

mlagents-learn Config/goal_ppo.yaml --run-id=goal_s202_baseline --seed=202 --env="Builds/GoalArena/GoalArena.exe" --num-envs=4 --no-graphics

mlagents-learn Config/goal_ppo.yaml --run-id=goal_s303_baseline --seed=303 --env="Builds/GoalArena/GoalArena.exe" --num-envs=4 --no-graphics
~~~

Chạy từng dòng trong môi trường được cấu hình đúng, **không** đòi chạy ba Unity Player instances có thể tranh cổng/process trong một terminal cùng lúc. `--num-envs=4` ví dụ sử dụng nhiều worker env của trainer; môi trường thật phải kiểm CPU/GPU/memory và khả năng phục vụ nhiều instances.

### Ba điểm cần tránh

1. **`--resume`:** dùng để tiếp tục một run cũ theo hỗ trợ CLI/version. Nó **không tạo một run khởi tạo độc lập** để so variance.
2. **`--initialize-from`:** bắt đầu từ checkpoint đã học; hữu ích transfer nhưng không phù hợp nhóm “random initialization độc lập” nếu chưa công bố rõ.
3. **`--force`:** có thể cho phép ghi đè kết quả cùng run ID theo CLI; **không dùng như thói quen** khi đang thu evidence.

Dùng **run ID riêng**. Lưu cấu hình thực, git commit, Unity/Python ML-Agents versions và model checkpoint theo từng run.

### Xem TensorBoard

~~~powershell
tensorboard --logdir results
~~~

Theo phiên bản package, thư mục mặc định của ML-Agents có thể chứa model, TensorBoard event files và checkpoints. Xác minh **đường thực** của từng run, không giả định có một định dạng duy nhất cho mọi bản.

TensorBoard thường có các scalar như `Environment/Cumulative Reward` và `Environment/Episode Length`, cùng nhiều metrics trainer. Những biểu đồ ấy giúp phát hiện xu hướng nhưng **không thay thế bảng episode outcome** được ghi có hệ thống.

## 8. Đọc biểu đồ reward mà không đánh lừa bản thân

### Sai lầm phổ biến

> `Cumulative Reward` tăng từ 0,2 lên 8,0 nên Agent đã học đường tới đích.

Điều này **không suy ra được** nếu hàm thưởng cho phép ở lại vùng proximity nhận +0,02 mỗi bước. Reward curve có thể tăng nhờ Agent học **đứng gần mục tiêu lâu hơn**, chứ không học **vào vùng goal**.

### Chỉ số phải xem song song

| Chỉ số | Đơn vị | Diễn giải |
| --- | --- | --- |
| **Cumulative reward** | điểm/episode | Mức trainer đang tối ưu |
| **Goal success rate** | % episodes | Mức hoàn thành nhiệm vụ thật |
| **Timeout rate** | % episodes | Tỷ lệ hết số decisions |
| **Episode length** | decisions | Bị kết thúc sớm hay kéo dài |
| **Minimum distance to goal** | world units | Có thật sự vào sát goal chưa |
| **Final distance to goal** | world units | Kết thúc gần hay xa |
| **Step/proximity reward subtotal** | điểm | Có tích lũy từ việc đứng gần đích không |
| **Action entropy / motion variability** | tuỳ đơn vị | Chính sách còn khám phá/đứng yên/đi vòng? |
| **Collision/stall count** | số lần/bước | Có bị kẹt trước goal không |
| **Out-of-bounds rate** | % episodes | Agent thoát arena không |

Tỷ lệ thành công không nên tính bằng `reward > 0`, và khoảng cách tối thiểu không nên dùng **một mình** để xác nhận thắng: Agent có thể đi sát cạnh cổng nhưng không qua trigger hoặc không nằm trong vùng hợp lệ theo luật.

### Nếu terminal detector dùng Trigger

Khi dùng `OnTriggerEnter` để xác nhận goal, hãy kiểm tra collider kích hoạt đúng, `isTrigger` và Rigidbody/CharacterController interactions phù hợp, layer collision matrix, object lifetime và owner. **Sự kiện vật lý có thể bị bỏ lỡ nếu collider hoặc layer setup sai**; phải có test độc lập cho detector. Trong code mẫu phía dưới, điều kiện thắng được tính bằng **khoảng cách XZ**, nên không phụ thuộc vào trigger setup.

## 9. Bảng kết quả giả lập: reward cao, 0 lần vào goal

Giả sử ba run cho ra sáu episode được chọn để **minh họa phân tích** (đây **không** phải toàn bộ tập training hay một phân phối thống kê đủ lớn).

| Run/episode | Reward tổng | Goal? | Bước | Min distance | Final distance | Lý do kết thúc |
| --- | ---: | --- | ---: | ---: | ---: | --- |
| `s101/e1200` | **8,8** | **Không** | 400 | 0,72 | 1,12 | Timeout |
| `s101/e1210` | 1,4 | **Có** | 95 | 0,44 | 0,44 | Goal |
| `s202/e0800` | **7,6** | **Không** | 400 | 0,65 | 0,81 | Timeout |
| `s202/e0820` | 1,6 | **Có** | 113 | 0,51 | 0,51 | Goal |
| `s303/e0650` | **6,4** | **Không** | 400 | 0,76 | 1,00 | Timeout |
| `s303/e0690` | -0,3 | **Không** | 82 | 4,50 | 12,30 | OutOfBounds |

Số liệu là **mẫu giả định**, không phải đã đo hoặc mô phỏng PPO thật. Các episode này được **chọn có chủ đích** để học cách đọc anomaly; không dùng chúng như ước lượng chính xác performance của policy.

### Tính các chỉ số trên đúng sáu hàng

- **Success count:** 2/6 episodes = **33,3%** trong mẫu nhỏ đã chọn.
- Đặt ngưỡng minh họa **high reward `R ≥ 5`**: có 3 episodes.
- **High reward nhưng fail:** 3/3 = **100%** trong nhóm high reward đã chọn.
- **Tất cả high-reward failures** kết thúc `Timeout` ở bước 400.
- **Min distance** của ba failures đều lớn hơn goal radius 0,6, nên không có hàng nào chứng minh Agent thật sự vào goal.
- Hai episodes thành công có reward nhỏ hơn ba lần thất bại điểm cao: hàm thưởng có dấu hiệu ưu tiên sai mục tiêu.

**Cẩn trọng thống kê:** không được ngoại suy rằng “toàn bộ training chỉ đạt 33,3%” từ sáu episodes được chọn để minh họa. Phải chạy **evaluation set độc lập, đủ số lượng**, và phân tích phân phối của **tất cả** episode trong evaluation.

## 10. Reward loopholes cần điều tra

| Hiện tượng | Reward sai/quan sát sai có thể tạo ra | Dấu hiệu trong trace |
| --- | --- | --- |
| **Đứng ngay ngoài bán kính thắng** | Thưởng “gần goal” mỗi frame | Reward tăng khi vị trí gần như không đổi |
| **Qua lại một ranh giới reward** | Thưởng mỗi lần vào vùng nhưng không trừ khi rời | Reward events lặp, vị trí dao động |
| **Farm vật phẩm có thể reset** | Reward mỗi lần chạm object tái spawn | Item IDs/reward source lặp không đúng policy |
| **Tự rút ngắn episode** | Penalty timeout lớn hơn penalty tự chết | Agent cố ra khỏi biên |
| **Không học đến goal** | Goal bonus nhỏ/khó đạt, shaping mạnh | Reward tăng nhưng success bằng 0 |
| **Sai detector** | Goal reached ở gameplay nhưng code không ghi success | Min distance dưới threshold, terminal vẫn Timeout |
| **Sai observation** | Không thấy vị trí goal hoặc nhầm local/world | Action không ổn định, policy đuổi sai |
| **Reward sai đơn vị thời gian** | Mỗi decision +0,02, Decision Period thay | Reward thay khi đổi decision frequency |
| **Làm trò trong scene khác** | Reward gọi từ scripts cũ/chưa reset | Episode mới nhận điểm không đúng |
| **MaxStep tự kết thúc** | Logging không nhận terminal reason | Nhiều episode thiếu lý do, length bằng giới hạn |

### Triệu chứng không phải lúc nào cũng do reward

Nếu một Agent đã thật sự đi vào vùng thắng nhưng `goalReached=false`, cần kiểm **collision/trigger detector hoặc cách tính goal distance**. Không nên giảm thưởng proximity trước khi xác minh detector hoạt động đúng.

Nếu Agent dừng lại vì **động tác liên tục bị clamp sai hoặc CharacterController bị tường chặn**, đó có thể là **action/movement/scene geometry bug**, không phải policy đã chủ động farm reward. Dùng trace và chạy heuristic điều khiển tay để phân biệt.

## 11. Unity Agent: quan sát, hành động và terminal reason

Thiết lập môi trường đơn giản gồm:
- Plane và walls có collider; `Goal` là Transform tại `(8,0,0)`.
- Player prefab có `CharacterController`, script `GoalNavigationAgent`, `BehaviorParameters` và `DecisionRequester`.
- **Behavior Name:** `GoalNavigator`, **2 continuous actions**, không có discrete branches.
- Vector observations gồm **5 floats**: relative goal X/Z (2), last planar velocity X/Z (2), normalized distance (1).
- DecisionRequester **Decision Period = 1**, để mỗi `OnActionReceived` tương ứng một decision step trong scene huấn luyện này.
- Agent **Max Step = 0**, script tự dừng ở 400 decisions để luôn log lý do.
- Mọi vật thể Spawn/Goal phải nằm trong arena cùng local episode context. Nếu có nhiều arenas song song, mỗi instance giữ scene refs/ID riêng.

### Những giá trị cần khớp Inspector

| Cấu hình | Giá trị bài tập |
| --- | --- |
| Behavior Name | `GoalNavigator` |
| Behavior Type khi train | `Default` (trainer kết nối) |
| Continuous Actions | `2` |
| Vector Observation Space Size | `5` |
| Stacked Vector Observations | `1` trong mẫu đơn giản |
| Decision Period | `1` |
| Agent Max Step | `0` để tự điều khiển timeout |
| Movement | CharacterController trên mặt phẳng XZ |
| Goal check | Distance XZ ≤ 0,6 |
| Report | Custom per-episode stats và summary |

Nếu thay behavior name, observation count hoặc số action sau khi đã train, policy checkpoint cũ có thể không còn tương thích; **không lặng lẽ gắn ONNX cũ vào behavior khác**.

## 12. Ghi kết quả per-episode từ chính Agent

Ví dụ sau tách **reward cộng dồn** khỏi **terminal success**. `EpisodeSummary` được phát ra khi mã chủ động kết thúc episode; các consumer có thể lưu CSV, hiển thị replay hoặc tính metrics.

### EpisodeSummary.cs

~~~csharp
using System;

public enum EpisodeEndReason
{
    GoalReached,
    TimeLimit,
    OutOfBounds
}

[Serializable]
public struct EpisodeSummary
{
    public int EpisodeIndex;
    public string ArenaId;
    public bool GoalReached;
    public EpisodeEndReason Reason;
    public int DecisionSteps;
    public float CumulativeReward;
    public float MinimumDistance;
    public float FinalDistance;
    public int ProximityRewardSteps;
    public int StallSteps;
}
~~~

### GoalNavigationAgent.cs

~~~csharp
using System;
using Unity.MLAgents;
using Unity.MLAgents.Actuators;
using Unity.MLAgents.Sensors;
using UnityEngine;

[RequireComponent(typeof(CharacterController))]
public sealed class GoalNavigationAgent : Agent
{
    [Header("Scene")]
    [SerializeField] private Transform spawnPoint;
    [SerializeField] private Transform goal;
    [SerializeField] private string arenaId = "Arena01";

    [Header("Move and episode")]
    [SerializeField, Min(0.1f)] private float speed = 3f;
    [SerializeField, Min(0.1f)] private float observationRange = 12f;
    [SerializeField, Min(0.05f)] private float goalRadius = 0.6f;
    [SerializeField, Min(1)] private int maxDecisions = 400;
    [SerializeField, Min(1f)] private float arenaHalfExtent = 12f;

    [Header("Reward experiment")]
    [SerializeField] private bool flawedProximityReward;
    [SerializeField, Min(0.1f)] private float proximityRadius = 2f;
    [SerializeField] private float progressWeight = 0.02f;
    [SerializeField] private float stepCost = -0.001f;

    public event Action<EpisodeSummary> EpisodeFinished;
    // Optional diagnostic hook; enable listener only in evaluation.
    public event Action<int, Vector3, Vector2, float, float>
        StepObserved;

    private CharacterController controller;
    private int episodeIndex;
    private int decisionSteps;
    private int proximityRewardSteps;
    private int stallSteps;
    private float previousDistance;
    private float minDistance;
    private Vector2 planarVelocity;
    private bool completed;

    public override void Initialize()
    {
        controller = GetComponent<CharacterController>();

        if (spawnPoint == null || goal == null)
            throw new InvalidOperationException(
                "Spawn/Goal references are required.");

        // Inspector: Agent Max Step must be 0 for this demo.
        // Script explicitly terminates at maxDecisions.
    }

    public override void OnEpisodeBegin()
    {
        completed = false;
        episodeIndex++;
        decisionSteps = 0;
        proximityRewardSteps = 0;
        stallSteps = 0;
        planarVelocity = Vector2.zero;

        bool enabledBefore = controller.enabled;
        if (enabledBefore)
            controller.enabled = false;

        transform.SetPositionAndRotation(
            spawnPoint.position,
            spawnPoint.rotation);

        if (enabledBefore)
            controller.enabled = true;

        previousDistance = DistanceToGoal();
        minDistance = previousDistance;
    }

    private float DistanceToGoal()
    {
        Vector3 delta = goal.position - transform.position;
        return new Vector2(delta.x, delta.z).magnitude;
    }

    public override void CollectObservations(VectorSensor sensor)
    {
        Vector3 delta = goal.position - transform.position;
        float distance = DistanceToGoal();

        // Exactly 5 floats:
        sensor.AddObservation(delta.x / observationRange);
        sensor.AddObservation(delta.z / observationRange);
        sensor.AddObservation(planarVelocity.x / speed);
        sensor.AddObservation(planarVelocity.y / speed);
        sensor.AddObservation(distance / observationRange);
    }

    public override void OnActionReceived(ActionBuffers actions)
    {
        if (completed)
            return;

        var continuous = actions.ContinuousActions;

        Vector2 move = new Vector2(
            Mathf.Clamp(continuous[0], -1f, 1f),
            Mathf.Clamp(continuous[1], -1f, 1f));

        move = Vector2.ClampMagnitude(move, 1f);

        Vector3 before = transform.position;

        controller.Move(
            new Vector3(move.x, 0f, move.y) *
            (speed * Time.fixedDeltaTime));

        Vector3 moved = transform.position - before;
        planarVelocity = new Vector2(
            moved.x, moved.z) / Time.fixedDeltaTime;

        decisionSteps++;

        float distance = DistanceToGoal();
        minDistance = Mathf.Min(minDistance, distance);

        if (moved.sqrMagnitude < 0.000025f)
            stallSteps++;

        // Apply exactly one reward mode for A/B comparison.
        if (flawedProximityReward)
        {
            if (distance < proximityRadius)
            {
                AddReward(0.04f);
                proximityRewardSteps++;
            }
        }
        else
        {
            // Difference of distances, not reward per frame
            // spent near the goal. Still a shaping choice.
            AddReward(
                (previousDistance - distance) *
                progressWeight);
        }

        AddReward(stepCost);
        previousDistance = distance;

        // step, position, applied planar action, distance,
        // cumulative reward BEFORE terminal bonus/penalty.
        StepObserved?.Invoke(
            decisionSteps, transform.position, move,
            distance, GetCumulativeReward());

        if (distance <= goalRadius)
        {
            Complete(true, EpisodeEndReason.GoalReached, 1f);
            return;
        }

        Vector3 pos = transform.position;

        if (Mathf.Abs(pos.x) > arenaHalfExtent ||
            Mathf.Abs(pos.z) > arenaHalfExtent)
        {
            Complete(false, EpisodeEndReason.OutOfBounds, -0.5f);
            return;
        }

        if (decisionSteps >= maxDecisions)
        {
            Complete(false, EpisodeEndReason.TimeLimit, -0.2f);
        }
    }

    private void Complete(
        bool reached, EpisodeEndReason reason, float terminalReward)
    {
        if (completed)
            return;

        completed = true;
        AddReward(terminalReward);

        var summary = new EpisodeSummary
        {
            EpisodeIndex = episodeIndex,
            ArenaId = arenaId,
            GoalReached = reached,
            Reason = reason,
            DecisionSteps = decisionSteps,
            CumulativeReward = GetCumulativeReward(),
            MinimumDistance = minDistance,
            FinalDistance = DistanceToGoal(),
            ProximityRewardSteps = proximityRewardSteps,
            StallSteps = stallSteps
        };

        // Metrics independent from cumulative reward.
        var recorder = Academy.Instance.StatsRecorder;
        recorder.Add("Navigation/GoalReached", reached ? 1f : 0f);
        recorder.Add("Navigation/MinDistance", minDistance);
        recorder.Add("Navigation/Timeout",
            reason == EpisodeEndReason.TimeLimit ? 1f : 0f);
        recorder.Add("Navigation/TotalReward",
            summary.CumulativeReward);

        EpisodeFinished?.Invoke(summary);
        EndEpisode();
    }

    public override void Heuristic(in ActionBuffers actionsOut)
    {
        // Example for projects using the legacy Input axes.
        // With the new Input System, adapt the input source.
        var continuous = actionsOut.ContinuousActions;
        continuous[0] = Input.GetAxisRaw("Horizontal");
        continuous[1] = Input.GetAxisRaw("Vertical");
    }
}
~~~

### Quan trọng khi tích hợp mã

1. Code dành cho **arena phẳng** và dùng CharacterController; không giải quyết gravity, jumping, root motion hoặc terrain elevation.
2. Mỗi `OnActionReceived` tương ứng một decision với **Decision Period 1** của mẫu. Nếu đổi action repetition/Decision Period, phải điều chỉnh time integration và giới hạn episode.
3. `Max Step = 0` trong Inspector là **bắt buộc của ví dụ** để mã tự báo `TimeLimit`; nếu để engine tự timeout, callback `Complete` có thể không chạy cho trường hợp ấy.
4. `goalReached` là kết quả **distance detector**; reward không quyết định nó.
5. `flawedProximityReward` cho phép tái hiện lỗi; dùng cả hai chế độ trong cùng một run sẽ làm kết quả **không còn so sánh sạch**. Đóng băng mỗi bản build/config riêng.
6. `GetCumulativeReward()` là tổng reward Agent đang theo dõi trong episode; không cộng thêm một lần từ `StatsRecorder` vì đó chỉ là logger.
7. `AddReward` được gọi một lần cho shaping và step cost; khi tới goal/timeout, `Complete` cộng terminal reward rồi đọc tổng.
8. `proximityRewardSteps` đếm số bước nhận proximity reward ở chế độ flawed; `stallSteps` là bộ đếm rất thô dùng `moved.sqrMagnitude`. Chúng là **diagnostic**, không phải ground truth “Agent cố ý gian lận”.
9. `Academy.Instance.StatsRecorder` tập hợp số liệu theo cửa sổ summary; **custom scalars không lưu một bản ghi hoàn chỉnh cho từng episode**. Muốn điều tra e1200 cụ thể phải dùng episode log/replay riêng.
10. Training song song nhiều arenas có thể trùng `EpisodeIndex`; định danh episode toàn cục nên gồm **run ID + process/arena ID + local episode index**, không chỉ index.
11. Cần test khi Agent đã ở trong goal ngay khi reset, khi `goal` bị di chuyển, hoặc khi spawn trong collider. Ví dụ giả định spawn ngoài bán kính goal và goal cố định.
12. Khi dùng nhiều agents trong cùng Academy, tránh để model có thể điều khiển goal/obstacle hoặc nhận reward của Agent khác do stale reference.


## 13. Ghi CSV cho những episode điểm cao nhưng thất bại

`StatsRecorder` giúp nhìn biểu đồ theo thời gian huấn luyện, nhưng để **xem lại e1200** ta cần **dữ liệu từng episode**. Mục 12 đã phát hai events:

- `StepObserved`: bước quyết định, vị trí Agent, action đã áp, khoảng cách và cumulative reward **trước terminal reward**.
- `EpisodeFinished`: kết luận episode, lý do kết thúc, điểm cuối cùng và các bộ đếm diagnostic.

Một recorder gắn **riêng trong bản đánh giá/debug** có thể lấy events rồi ghi `episodes.csv` cho mọi episode và chỉ xuất `trace_*.csv` khi `reward ≥ 5` nhưng `GoalReached=false`.

### EpisodeReviewRecorder.cs

~~~csharp
#if UNITY_EDITOR || UNITY_STANDALONE
using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Text;
using System.Text.RegularExpressions;
using UnityEngine;

public sealed class EpisodeReviewRecorder : MonoBehaviour
{
    [SerializeField] private GoalNavigationAgent agent;
    [SerializeField] private string runId = "goal_s101_baseline";
    [SerializeField] private bool enableReviewLogging = true;
    [SerializeField] private float highRewardThreshold = 5f;
    [SerializeField, Min(1)] private int maxTraceSteps = 500;

    private struct StepRow
    {
        public int Step;
        public Vector3 Position;
        public Vector2 Action;
        public float Distance;
        public float CumulativeBeforeTerminal;
    }

    private readonly List<StepRow> steps =
        new List<StepRow>();

    private string outputFolder;

    private static string F(float value) =>
        value.ToString("R", CultureInfo.InvariantCulture);

    private static string Csv(string value) =>
        "\"" + (value ?? "").Replace("\"", "\"\"") + "\"";

    private static string SafePart(string value) =>
        Regex.Replace(value ?? "unknown",
            @"[^A-Za-z0-9_-]", "_");

    private void OnEnable()
    {
        if (!enableReviewLogging || agent == null)
            return;

        string uniqueSession = Guid.NewGuid().ToString("N");
        outputFolder = Path.Combine(
            Application.persistentDataPath,
            "MLAgentReviews",
            SafePart(runId) + "_" + uniqueSession);

        agent.StepObserved += OnStepObserved;
        agent.EpisodeFinished += OnEpisodeFinished;
    }

    private void OnDisable()
    {
        if (agent != null)
        {
            agent.StepObserved -= OnStepObserved;
            agent.EpisodeFinished -= OnEpisodeFinished;
        }

        steps.Clear();
    }

    private void OnStepObserved(
        int step, Vector3 position, Vector2 action,
        float distance, float cumulative)
    {
        if (steps.Count >= maxTraceSteps)
            return;

        steps.Add(new StepRow
        {
            Step = step,
            Position = position,
            Action = action,
            Distance = distance,
            CumulativeBeforeTerminal = cumulative
        });
    }

    private void OnEpisodeFinished(EpisodeSummary summary)
    {
        try
        {
            Directory.CreateDirectory(outputFolder);

            string summaryPath =
                Path.Combine(outputFolder, "episodes.csv");

            if (!File.Exists(summaryPath))
            {
                File.AppendAllText(
                    summaryPath,
                    "run,arena,episode,reward,success,reason," +
                    "steps,minDistance,finalDistance," +
                    "proximitySteps,stallSteps\n",
                    Encoding.UTF8);
            }

            string summaryRow =
                Csv(runId) + "," +
                Csv(summary.ArenaId) + "," +
                summary.EpisodeIndex + "," +
                F(summary.CumulativeReward) + "," +
                (summary.GoalReached ? "1" : "0") + "," +
                summary.Reason + "," +
                summary.DecisionSteps + "," +
                F(summary.MinimumDistance) + "," +
                F(summary.FinalDistance) + "," +
                summary.ProximityRewardSteps + "," +
                summary.StallSteps + "\n";

            File.AppendAllText(
                summaryPath, summaryRow, Encoding.UTF8);

            bool suspicious =
                !summary.GoalReached &&
                summary.CumulativeReward >=
                    highRewardThreshold;

            if (suspicious)
            {
                WriteSuspiciousTrace(summary);

                Debug.LogWarning(
                    "[HIGH_REWARD_FAILURE] " +
                    "run=" + runId +
                    " arena=" + summary.ArenaId +
                    " episode=" + summary.EpisodeIndex +
                    " reward=" + F(summary.CumulativeReward) +
                    " reason=" + summary.Reason +
                    " minDist=" + F(summary.MinimumDistance));
            }
        }
        catch (Exception ex)
        {
            // Diagnostic logging must not prevent EndEpisode().
            Debug.LogError(
                "Episode CSV export failed: " + ex.Message);
        }
        finally
        {
            steps.Clear();
        }
    }

    private void WriteSuspiciousTrace(EpisodeSummary summary)
    {
        string name =
            "trace_" + SafePart(summary.ArenaId) +
            "_episode_" + summary.EpisodeIndex + ".csv";

        string path = Path.Combine(outputFolder, name);

        var csv = new StringBuilder();

        csv.AppendLine(
            "step,posX,posZ,actionX,actionZ," +
            "distance,cumulativeRewardBeforeTerminal");

        foreach (StepRow row in steps)
        {
            csv.Append(row.Step).Append(",");
            csv.Append(F(row.Position.x)).Append(",");
            csv.Append(F(row.Position.z)).Append(",");
            csv.Append(F(row.Action.x)).Append(",");
            csv.Append(F(row.Action.y)).Append(",");
            csv.Append(F(row.Distance)).Append(",");
            csv.AppendLine(F(row.CumulativeBeforeTerminal));
        }

        File.WriteAllText(path, csv.ToString(), Encoding.UTF8);
    }
}
#endif
~~~

### Ý nghĩa của ví dụ

1. `Application.persistentDataPath` dùng cho **Unity Editor và Standalone** trong phạm vi mẫu này; không tự coi cách ghi này phù hợp WebGL, mobile, cloud hoặc mọi platform.
2. Recorder **không ghi file mỗi decision**: chỉ thu dữ liệu trong `List` có giới hạn và ghi khi một episode kết thúc. Khi training hàng triệu steps, để `enableReviewLogging=false`; bật ở các buổi evaluation có kiểm soát.
3. `maxTraceSteps=500` đủ cho ví dụ tối đa 400 decisions. Nếu giới hạn episode được nâng lên, trace sẽ chỉ chứa 500 bước đầu; ghi rõ **trace truncated** trong sản phẩm thực.
4. Mỗi recorder tạo một **session folder có GUID**, giảm nguy cơ các Unity environment processes ghi đè file nhau.
5. `EpisodeIndex` là chỉ số cục bộ của Agent; luôn ghép `runId + session/arena + episodeIndex` khi trao đổi.
6. `StepObserved` ghi cumulative reward **trước** terminal bonus/penalty. Do đó dòng cuối trace có thể khác `EpisodeSummary.CumulativeReward` đúng bằng terminal reward.
7. Nếu một script khác gọi `EndEpisode()` không đi qua `Complete`, recorder sẽ không nhận `EpisodeFinished`; phải bảo đảm một **terminal owner** hoặc thêm lifecycle hook tương ứng.
8. `OnDisable` huỷ đăng ký; nếu test runner kill process, buffer chưa xuất có thể mất. Để chẩn đoán training production-scale, cân nhắc bounded event queues, periodic flush và hệ log được giám sát.
9. `Debug.LogWarning` có thể spam khi quá nhiều failures. Dùng sampling/aggregation, giới hạn log và privacy policy khi triển khai thật.
10. Muốn replay chính xác hành vi, cần ghi thêm **policy checkpoint hash, spawn/goal, seed, observations, reward source breakdown và môi trường physics**; CSV action/position chỉ cho phép xem lại quỹ đạo, **không bảo đảm replay bit-for-bit**.

## 14. Đọc một trace để tìm lỗi reward

Giả sử `trace_s101_e1200.csv` trong evaluation cho thấy đoạn cuối:

~~~csv
step,posX,posZ,actionX,actionZ,distance,cumulativeRewardBeforeTerminal
301,7.12,0.10,0.03,0.00,0.89,5.20
302,7.12,0.10,0.00,0.00,0.89,5.239
303,7.12,0.10,0.00,0.00,0.89,5.278
304,7.12,0.10,0.00,0.00,0.89,5.317
305,7.12,0.10,0.00,0.00,0.89,5.356
~~~

Đây là **đoạn minh họa**, không phải trace thực; cột cumulative trước terminal có các bước tăng **0,039 = 0,04 proximity − 0,001 step cost** khi Agent đứng im. Khoảng cách `0,89 > 0,6` nên luật goal chưa được thỏa.

### Tách nguồn reward để kết luận

- Các bước 302–305 gần như **không di chuyển**.
- Khoảng cách goal không giảm.
- Reward vẫn tăng đều +0,039 mỗi decision.
- Agent vẫn ở vùng proximity `distance < 2,0`.
- `GoalReached` không xuất hiện; episode về sau kết thúc `TimeLimit`.
- **Giả thuyết có bằng chứng:** Agent được thưởng khi đứng gần goal, không cần đi vào goal.

Nếu trace có `distance ≤ 0,6` nhưng summary vẫn `GoalReached=false`, cần điều tra **thứ tự ghi sample, goal detector hoặc collider/layer**. Không gắn nhãn reward hacking trước khi loại trừ bug instrumentation.

### Dữ kiện bổ sung giúp tìm nguyên nhân nhanh

| Dữ kiện | Tại sao |
| --- | --- |
| `actionX/Z` | Policy ra action gần 0 hay controller không áp được? |
| Position trước/sau | Phát hiện collision stuck, overshoot hoặc teleport |
| `rewardSource` và delta reward | Biết điểm đến từ proximity, progress hay terminal |
| Goal position/radius | Kiểm tra detector có đúng goal của episode |
| Wall/collider positions | Phân biệt đứng farm và bị vật cản chặn |
| Model checkpoint hash | Episode có thể xem lại đúng policy |
| Unity/Python ML-Agents versions | Kiểm khác biệt quyết định/thời gian |
| Random seed + arena ID | Xác định spawn/goal layout |
| Visual recording | Quan sát kẹt ở mép, rung, clipping hoặc hướng di chuyển |

Có thể phát triển `StepObserved` để gửi thêm **reward components theo từng action**; trường hợp nhiều agents hưởng reward chung nên ghi agent ID/owner và nguồn event. Đừng chỉ giữ tổng reward rồi cố suy ngược mọi khoản cộng.

## 15. Xem lại high-score failures như một pipeline điều tra

~~~mermaid
flowchart TD
    A[Chọn model checkpoint + eval seeds] --> B[Chạy N episodes không học]
    B --> C[Lưu tất cả episode summaries]
    C --> D{Reward >= ngưỡng và GoalReached=false?}
    D -- Không --> E[Phân loại success / ordinary failure]
    D -- Có --> F[Lưu trajectory + action + reward events]
    F --> G[Replay / xem video / vẽ đường]
    G --> H{Đã vào goal thực chưa?}
    H -- Có --> I[Kiểm tra detector / event order / trigger]
    H -- Không --> J[Kiểm tra shaping / stuck / obs / action]
    I --> K[Sửa đúng subsystem]
    J --> K
    K --> L[Run độc lập + fixed eval seeds]
    L --> M[So success, timeout, reward và variance]
~~~

### Quy trình thực tế

1. **Chọn một checkpoint đã lưu**, không chỉ lấy model cuối cùng mà không biết bước training.
2. Cho Behavior Parameters chuyển sang **Inference Only** với chính policy cần test, hoặc dùng evaluation mode do tooling của project hỗ trợ.
3. Không cập nhật trọng số model trong quá trình đánh giá.
4. Đóng băng scene, prefabs, physics timestep, target radius, spawn distribution và decision period.
5. Chạy một tập evaluation episodes có ID/seed rõ, lưu **tất cả** summary.
6. Chọn nhóm `GoalReached=false` rồi xếp theo reward giảm dần.
7. Bật recorder/visual debug cho các ca đáng ngờ. Đánh dấu **timeout**, **kẹt**, **ra biên**, **goal detector miss**.
8. So với **high reward + success** để tìm khác biệt: số bước đứng yên, quỹ đạo, reward đến từ nguồn nào.
9. Viết một câu giải thích có thể kiểm chứng, ví dụ “được +0,039/decision khi đứng trong vùng 2 m, ngoài goal radius 0,6 m”.
10. Chỉ sau đó sửa reward/observation/terminal rule; đo lại bằng evaluation giống ban đầu.

**Không lựa chọn duy nhất episode thú vị rồi suy ra toàn bộ policy.** Trace phục vụ phát hiện cơ chế lỗi; **tỷ lệ lỗi** phải đo từ tất cả episodes trong tập đánh giá.

## 16. Reward design: sửa điều gây điểm cao nhưng không tới đích

### Công thức sai: thưởng vì chiếm vùng proximity

~~~csharp
// SAI nếu mục tiêu thật là đi vào goal:
if (distanceToGoal < 2f)
{
    AddReward(0.04f); // Có thể farm mỗi decision.
}
~~~

Trong ví dụ, chỉ cần ở gần đích chừng 300 decisions đã nhận **12 điểm từ proximity** trước khi trừ step cost — lớn hơn rất nhiều bonus goal `+1`.

### Sửa tối thiểu: thưởng tiến bộ thay vì đứng yên

~~~csharp
float improvement =
    previousDistance - currentDistance;

AddReward(improvement * 0.02f);
AddReward(-0.001f); // Step cost.
previousDistance = currentDistance;
~~~

Nếu Agent **đứng yên**: improvement gần 0, nhận **0 từ shaping** và vẫn chịu step cost. Nếu Agent đi xa goal, improvement âm, nhận penalty tương ứng. Nếu Agent đi tới rồi lùi lại cùng đoạn đường, **tổng shaping chưa chiết khấu** trên chu trình lý tưởng gần 0.

Nhưng đây chưa phải bảo đảm mọi policy trở nên tốt:

- Agent vẫn có thể tận dụng collision/teleport nếu distance metric không phản ánh di chuyển thật.
- PPO tối ưu **discounted return**, nên một khoản reward theo hiệu khoảng cách không tự bảo đảm giữ nguyên optimal policy trong mọi thiết lập `gamma < 1`.
- Reward có thể rất nhỏ so với penalty, làm Agent không khám phá được đường đi.
- Nếu goal bị tường che, khoảng cách Euclid giảm chưa chắc dẫn tới path hợp lệ.
- Cần chạy lại nhiều seeds và kiểm success, không chỉ trông đợi lý thuyết.

### Potential-based reward shaping: công thức có điều kiện

Một dạng được nghiên cứu cho môi trường MDP chiết khấu:

\[
F(s_t,s_{t+1})=\lambda\left(\gamma\Phi(s_{t+1})-\Phi(s_t)\right)
\]

Chọn potential ví dụ `Φ(s) = clamp(1 − d(s,goal)/D, 0, 1)`. Để bảo đảm tính chất bất biến chính sách trong các giả định lý thuyết, cần **gamma phù hợp với reward discount, trạng thái/terminal handling nhất quán và potential ở terminal được xác định đúng** (thường chọn 0 cho terminal absorbing state). Không coi công thức là một phép sửa toàn năng nếu có partial observation, nhiều rewards ngoài luồng, finite-horizon khác biệt hoặc terminal handling không nhất quán.

Với bài thực hành căn bản, **thưởng theo thay đổi khoảng cách + step penalty nhỏ + goal terminal rõ** thường dễ chẩn đoán hơn; có thể thử potential-based shaping như một nhánh thí nghiệm riêng.

### Không chỉ tăng Goal Reward thành +20

Tăng bonus goal có thể làm incentive tốt hơn trong một số setting, nhưng **không khắc phục việc reward lặp vô hạn nếu episode chưa hết hoặc Agent hiếm khi tới goal**. Sửa cơ chế thưởng farm, đặt giới hạn episode và kiểm quy tắc stop mới là ưu tiên.

## 17. Observation/action cũng có thể gây false success

Một hàm reward đúng không giúp Agent tìm goal nếu đầu vào hoặc khả năng điều khiển sai.

### Tự kiểm tra observation

| Kiểm tra | Dấu hiệu sai |
| --- | --- |
| **Goal relative position** | Dùng world goal nhưng Agent luôn nghĩ goal ở cùng chỗ trong mọi arena |
| **Coordinate frame** | X/Z bị hoán đổi hoặc dùng local direction nhưng action hiểu world |
| **Normalization** | Khoảng cách/xung lực chênh nhiều bậc, training khó ổn định |
| **Observation count** | Behavior Parameters vector size khác số `AddObservation` |
| **Velocity** | Velocity là giá trị cũ hoặc lấy trước khi Move |
| **Hidden obstacles** | Agent không thấy tường nhưng bị kẹt gần goal |
| **Terminal detection** | Goal nằm ngoài đường đi hoặc collider không kích hoạt |
| **Sensor staleness** | Lấy position từ transform trước khi reset/spawn |
| **Episode randomization** | Spawn bên trong tường hoặc goal ngoài bounds |

### Tự kiểm tra action/movement

- Hai continuous actions phải khớp cách code diễn giải **X/Z**.
- Nếu dùng `CharacterController.Move` trên XZ phẳng, CharacterController component phải **enabled** và collider đúng kích thước.
- Nếu dùng Rigidbody dynamics thay controller, lựa chọn `FixedUpdate`/force/velocity cần được thiết kế lại; không copy nguyên sample movement.
- Nếu model cho action gần 0 ở cạnh goal, xem reward farm hoặc policy collapse.
- Nếu model muốn di chuyển nhưng vị trí không đổi, xem collision, controller.enabled, speed/timestep và scene geometry.
- Dùng `Heuristic` điều khiển tay để chứng minh **người chơi có thể đi từ spawn đến goal** theo đúng luật, trước khi kết luận trainer kém.

**Một bài test heuristic thành công** không chứng minh học tốt, nhưng nếu ngay cả heuristic cũng không thể vào goal thì training reward curve không đáng tin.

## 18. Unit tests: chặn reward farm và kiểm detector

Các công thức thưởng nên được viết thành **hàm thuần** trước khi đưa vào Agent để NUnit kiểm thử mà không cần chạy PPO. Đoạn sau tương đương với nhánh shaping đơn giản ở mục 12.

### NavigationRewardRules.cs

~~~csharp
using UnityEngine;

public static class NavigationRewardRules
{
    public static float ProgressReward(
        float previousDistance,
        float currentDistance,
        float weight)
    {
        return (previousDistance - currentDistance) * weight;
    }

    public static bool IsGoalReachedXZ(
        Vector3 agentPosition, Vector3 goalPosition,
        float radius)
    {
        Vector2 diff = new Vector2(
            agentPosition.x - goalPosition.x,
            agentPosition.z - goalPosition.z);

        return diff.sqrMagnitude <= radius * radius;
    }
}
~~~

### NavigationRewardRulesTests.cs

~~~csharp
using NUnit.Framework;
using UnityEngine;

public sealed class NavigationRewardRulesTests
{
    [Test]
    public void StandingNearGoal_DoesNotEarnProgressReward()
    {
        float reward = NavigationRewardRules.ProgressReward(
            0.8f, 0.8f, 0.02f);

        Assert.AreEqual(0f, reward, 0.000001f);
    }

    [Test]
    public void MovingTowardGoal_EarnsPositiveProgress()
    {
        float reward = NavigationRewardRules.ProgressReward(
            3f, 2.5f, 0.02f);

        Assert.Greater(reward, 0f);
    }

    [Test]
    public void MovingAway_ProducesNegativeProgress()
    {
        float reward = NavigationRewardRules.ProgressReward(
            1f, 1.6f, 0.02f);

        Assert.Less(reward, 0f);
    }

    [Test]
    public void RoundTrip_HasZeroNetProgressShaping()
    {
        float forward = NavigationRewardRules.ProgressReward(
            3f, 2f, 0.02f);

        float backward = NavigationRewardRules.ProgressReward(
            2f, 3f, 0.02f);

        Assert.AreEqual(
            0f, forward + backward, 0.000001f);
    }

    [Test]
    public void NearButOutsideRadius_IsNotSuccess()
    {
        Vector3 goal = Vector3.zero;

        Assert.IsFalse(
            NavigationRewardRules.IsGoalReachedXZ(
                new Vector3(0.8f, 0f, 0f), goal, 0.6f));

        Assert.IsTrue(
            NavigationRewardRules.IsGoalReachedXZ(
                new Vector3(0.4f, 0f, 0.1f), goal, 0.6f));
    }
}
~~~

### Các ca cần thêm trong PlayMode

1. Agent di chuyển vào vùng goal → `EpisodeFinished.GoalReached=true` **đúng một lần**.
2. Agent đứng gần goal ngoài radius suốt 400 decisions → `TimeLimit`, không được success.
3. Agent vượt biên → `OutOfBounds`, không cộng goal bonus.
4. `OnEpisodeBegin` reset vị trí, velocity, counters và min-distance.
5. StatsRecorder/episode logger nhận dữ liệu ở terminal path; không log trùng do `EndEpisode`.
6. Nếu `Max Step` khác 0 gây auto-end, test phát hiện episode thiếu terminal record.
7. Goal position thay đổi giữa episodes: observations và success detector dùng goal mới, không giữ stale Transform.
8. Khi có nhiều arenas, reward của Agent A không cộng nhầm cho Agent B.
9. Policy inference và heuristic đều có thể đạt goal trên arena dễ.
10. Khi dùng vật cản, kiểm reset/overlap, trigger/collider và hành vi controller bị chặn.

**Unit/PlayMode PASS chưa có nghĩa PPO sẽ học tốt**. Chúng bảo vệ reward code và instrumentation để training data đáng tin.

## 19. Đánh giá policy: tách training, validation và test

Không chấm chất lượng policy bằng những episodes trainer đã dùng để cập nhật trọng số.

### Ba nhóm dữ liệu

| Nhóm | Cách dùng |
| --- | --- |
| **Training episodes** | PPO học policy, exploration và cập nhật trọng số |
| **Validation episodes** | Chọn checkpoint/hyperparameters theo tiêu chí success |
| **Final held-out test episodes** | Đánh giá sau khi đã chốt policy; không chỉnh lại dựa trên nó |

Nếu scene chỉ có một spawn/goal, policy có thể **ghi nhớ hướng chạy** thay vì học định hướng tổng quát. Khi sản phẩm cần nhiều vị trí, hãy dùng spawn/goal distributions có kiểm soát và giữ **seed chưa thấy trong training** cho validation/test.

### Giao thức so sánh baseline và bản sửa

1. Tạo **ba run mỗi nhánh** với seed 101, 202, 303; freeze config và training budget.
2. Với mỗi run, lưu checkpoints + training metrics + config hash.
3. Chọn checkpoint theo **validation goal-success rate**, không chỉ reward lớn nhất.
4. Chạy mỗi checkpoint trên **100 evaluation episodes** (con số bài tập để thực hành; cỡ mẫu thật theo yêu cầu độ tin cậy), dùng **cùng tập evaluation seeds** để tăng khả năng so sánh.
5. Ghi reward, goal reached, reason, steps, min distance, final distance, stall, collision.
6. Tạo confusion-style bảng: high reward/success, high reward/fail, low reward/success, low reward/fail.
7. So **thành công theo từng seed**, không chỉ trung bình gộp; xem variance và worst-case.
8. Ghi timeout rate và chiều dài episode trên **các lần fail** riêng.
9. Nếu reward curve giảm sau sửa nhưng success rate tăng, **không coi đó là regression tự động**; reward functions giữa hai nhánh không còn cùng thước đo.
10. Sau khi chọn model, chạy held-out tests trên scene/Player builds mục tiêu.

### Chọn checkpoint khi reward function thay đổi

**Không so reward tuyệt đối của baseline và fixed reward như hai thang điểm chung**; reward definition đã đổi nên cùng một hành vi có thể cho score khác. So **goal success, timeout, time-to-goal, số lần vi phạm điều kiện gameplay, stability** — các thước đo giữ nguyên nghĩa.

## 20. Tổng hợp kết quả không che thất bại điểm cao

Một báo cáo tốt nên nêu các giá trị theo mỗi run/seed trước khi tính gộp:

| Chỉ số | Baseline seed 101 | 202 | 303 | Fixed seed 101 | 202 | 303 |
| --- | --- | --- | --- | --- | --- | --- |
| Number of eval episodes | Chưa đo | Chưa đo | Chưa đo | Chưa đo | Chưa đo | Chưa đo |
| Goal successes (%) | … | … | … | … | … | … |
| Timeouts (%) | … | … | … | … | … | … |
| High reward failures (`R≥5`) | … | … | … | *Ngưỡng reward cần định nghĩa lại* | *—* | *—* |
| Median/P95 steps to goal | … | … | … | … | … | … |
| Failed episodes near goal | … | … | … | … | … | … |
| Model checkpoint ID | … | … | … | … | … | … |
| Trace evidence | … | … | … | … | … | … |

Không tự ghi “cải thiện 80%” nếu chưa có evaluation thực. Với kết quả nhị phân goal-success, khoảng tin cậy binomial (ví dụ Wilson) hoặc bootstrap theo seed/run có thể hữu ích; **không đánh đồng 100 episodes trong một run với 100 run độc lập** nếu mục tiêu là tính biến thiên giữa training seeds.

### Cách đọc sai lệch

- **Reward giảm, success tăng:** có thể là tốt vì đã bỏ bonus farm.
- **Success tăng, time-to-goal tăng mạnh:** cần xem trải nghiệm gameplay và time budget.
- **Success 100% trên một spawn, thấp trên random spawn:** policy có thể overfit layout.
- **Mean success tốt nhưng một seed thất bại toàn bộ:** training không ổn định, cần thêm seeds hoặc sửa curriculum.
- **Training success cao, inference thấp:** kiểm model checkpoint, observation normalization, behavior mode, build/package và environment mismatch.
- **Policy thành công trên Editor nhưng không trên Player:** kiểm physics timestep, Unity package/version, model asset/graphics và build target.

## 21. Ma trận thí nghiệm và lỗi cần bắt

| ID | Thí nghiệm | Điều kiện quan sát |
| --- | --- | --- |
| **T01** | Train baseline seed 101 | Lưu run ID, config, checkpoint |
| **T02** | Train baseline seed 202 | Độc lập, không resume T01 |
| **T03** | Train baseline seed 303 | Độc lập, không overwrite |
| **T04** | Inspect high-reward timeout | Reward và success phải khác nhau |
| **T05** | Trace Agent đứng ngoài radius | +proximity lặp, không goal |
| **T06** | Heuristic đi vào goal | Terminal detector hoạt động |
| **T07** | Agent đi ngang goal rất nhanh | Không bỏ lỡ crossing vì sampling |
| **T08** | Collision đứng kẹt gần đích | Phân biệt blocked vs policy stop |
| **T09** | Engine Max Step tự terminate | Không mất terminal reason |
| **T10** | Đổi behavior observation count | Model tương thích hoặc báo lỗi |
| **T11** | Reward fixed đứng im | Không có positive progress shaping |
| **T12** | Đi gần rồi đi xa | Net progress shaping không phát reward vô hạn |
| **T13** | Fixed seed 101/202/303 | So cùng training budget |
| **T14** | Evaluation fixed seeds | Success/timeouts đo độc lập |
| **T15** | Cùng checkpoint đổi scene version | Ghi rõ environment mismatch |
| **T16** | Spawn random khác training | Đánh giá generalization |
| **T17** | Hai agents/arenas song song | Không trộn episode records |
| **T18** | Save CSV khi high-fail | Trace đúng episode và không I/O mỗi frame |
| **T19** | Inference trên Player build | Hành vi/goal detector đúng trên target |
| **T20** | Training không có người quan sát | Không tự đánh dấu PASS chỉ từ reward curve |

**T07 cần đặc biệt lưu ý:** nếu Agent tốc độ cao có thể đi **xuyên vùng goal giữa hai samples**, phép kiểm distance tại cuối step có thể bỏ lỡ. Khi đó bổ sung **swept-segment/collider validation** và kiểm tra với movement/physics policy của trò chơi. Trong arena của bài, tốc độ tối đa mỗi physics step nhỏ so với bán kính goal, nhưng production vẫn cần test boundary crossing.

## 22. Bài thực hành: giải thích ba lần điểm cao không tới đích

### Đề bài

Thiết lập `GoalArena` với Agent và goal theo các tham số:

| Thuộc tính | Giá trị |
| --- | --- |
| Spawn | `(0,0,0)` |
| Goal | `(8,0,0)` |
| Radius thắng | `0,6` units |
| Proximity zone | `2,0` units |
| Max episode | `400` decisions |
| Continuous actions | X/Z, hai giá trị trong `[-1,1]` |
| Reward flawed | `+0,04`/decision trong proximity zone |
| Step cost | `-0,001`/decision |
| Goal reward | `+1,0`, chỉ khi thực sự vào goal |
| Timeout penalty | `-0,2` |
| Baseline training seeds | 101, 202, 303 |
| High reward threshold (chỉ để lọc) | `R≥5` |
| Evaluation | 100 episodes/checkpoint theo tập seed cố định |

**Nhiệm vụ:** Huấn luyện ba runs độc lập, tìm các episode có reward cao nhưng goal không được xác nhận, xem lại trace của từng nhóm và xác định nguyên nhân trước khi sửa.

### Phần A — Tạo đường baseline

1. Kiểm tra Behavior Name `GoalNavigator`, vector observations = 5, continuous actions = 2.
2. Đặt DecisionRequester period 1 và Agent Max Step 0.
3. Dùng `GoalNavigationAgent` với `flawedProximityReward = true`.
4. Bật `EpisodeReviewRecorder` **trong evaluation**; khi train dài hạn, chỉ giữ StatsRecorder tổng hợp để tránh overhead.
5. Chạy `mlagents-learn` ba lần với run IDs và seeds riêng, không dùng `--resume` cho run khác.
6. Lưu config hash, version gói, Unity project source commit, binary build ID và policy checkpoints.
7. Xem TensorBoard reward/episode length; **không kết luận success từ reward curve**.
8. Chọn checkpoint theo validation nếu có, ghi cách chọn để không cherry-pick.

### Phần B — Xem lại các ca có điểm cao

9. Chạy inference policy trên tập evaluation seed cố định; xuất `episodes.csv`.
10. Lọc những dòng `reward ≥ 5` và `success = 0`.
11. Sắp xếp theo reward giảm dần, xác định những episode `TimeLimit`.
12. Với từng ca, đọc `trace_*.csv`: minimum/final distance, vị trí cuối, actions, reward increments.
13. Kiểm tra Agent có đứng trong proximity zone mà ngoài goal radius không.
14. Nếu action gần 0 và delta reward ≈`+0,039` mỗi decision, xác nhận bonus farm.
15. Nếu action lớn nhưng vị trí đứng yên, kiểm collision/CharacterController.
16. Nếu distance vào radius nhưng `success=0`, kiểm terminal detector/instrumentation trước khi sửa reward.
17. Ghi một đoạn review ngắn cho mỗi failure: *quan sát → giả thuyết → bằng chứng trace → subsystem cần sửa*.

### Phần C — Sửa và đánh giá lại

18. Chuyển sang `flawedProximityReward = false`, dùng distance progress shaping và step cost như code.
19. Chạy ba training runs mới với seeds 101/202/303, cùng training budget và toolchain.
20. Chọn checkpoint theo **validation success**, không theo reward lớn nhất.
21. Dùng **cùng 100 evaluation seeds mỗi checkpoint** để đo goal success, timeout và steps-to-goal.
22. So failure traces giữa baseline và fixed, đặc biệt các ca đứng gần goal.
23. Chạy heuristic/PlayMode tests cho detector, controller movement và Reset nếu vẫn có fail.
24. Nếu kết quả đủ tốt theo tiêu chí dự án, đưa model sang Player build để kiểm tra inference và runtime behavior.

### Bảng tự điền

| Đánh giá | Baseline | Fixed | Bằng chứng |
| --- | --- | --- | --- |
| Run IDs/seed/config | … | … | Trainer metadata |
| Mean/median cumulative reward | … | … | Training/eval logs |
| Goal success rate | … | … | Episode summaries |
| Timeout rate | … | … | Episode summaries |
| Số high-reward failures | … | … | Filter + reward definition |
| Median steps-to-goal khi thành công | … | … | Episode summaries |
| Min distance của failures | … | … | Episode summaries/traces |
| Tỷ lệ đứng trong proximity mà fail | … | … | Step traces |
| Terminal detector PlayMode | … | … | Test log |
| Heuristic manual goal | … | … | Scene recording |
| Player build inference | … | … | QA device/report |
| Kết luận | … | … | Chỉ dựa trên số đo thật |

Dấu “…” nghĩa là **chưa đo**, không phải PASS. Vì bản fixed dùng reward function khác, **không so trị tuyệt đối reward baseline/fixed như một thước đo chất lượng công bằng**; dùng outcome metrics giữ nguyên nghĩa.

### Phần tự đối chiếu với sáu episode giả lập

- `s101/e1200`, `s202/e0800`, `s303/e0650`: reward lần lượt **8,8; 7,6; 6,4** nhưng **không vào goal**, đều `TimeLimit` ở bước 400.
- Hai episodes thành công có reward **1,4** và **1,6**. Reward cao nhất **không thuộc về episode thành công**.
- Success count trong **mẫu được chọn** là **2/6**, không được ngoại suy thành tỷ lệ thành công toàn bộ training.
- Nhóm `R≥5` có ba episodes và cả ba fail; giả thuyết hợp lý là **proximity reward farming**.
- Dữ kiện đó **chưa đủ để chứng minh nguyên nhân cuối cùng**: cần xem trace, kiểm goal detector, collision và input.
- Khi Agent đứng ngoài radius ở distance `0,89` và thưởng +0,039 từng step, trace là bằng chứng mạnh rằng bonus proximity đang khuyến khích chờ.
- Một bản sửa được coi là cải thiện khi **goal success rate và robustness trên evaluation set** tăng, không chỉ khi biểu đồ reward thay đổi.

### Tiêu chí nghiệm thu

1. Có ít nhất ba training runs độc lập với seed và run ID rõ.
2. Ghi đúng checkpoint, Unity/Python package versions, arena configuration và build hash.
3. Tách `CumulativeReward` khỏi `GoalReached`; success được xác minh bằng detector độc lập.
4. Có episode summary cho **cả successes và failures**.
5. Xác định ít nhất một episode **reward cao nhưng không tới goal** và lưu trace.
6. Có giải thích nguyên nhân dựa trên movement/reward events, không đoán từ TensorBoard.
7. Reward fix không cho Agent farm điểm dương khi đứng yên gần goal.
8. Có unit/PlayMode tests cho reward rules và terminal conditions.
9. Có fixed evaluation seeds, báo cáo success/timeout/length và khác biệt giữa run seeds.
10. Không công bố hoàn thành nếu chưa chạy inference trên Player/environment mục tiêu.

## 23. Lỗi thường gặp và hướng xử lý

| Hiện tượng | Cần kiểm tra đầu tiên | Không nên làm |
| --- | --- | --- |
| Reward cao, success = 0 | Goal detector, reward source, trace | Tuyên bố đã học tốt |
| Agent đứng yên sát goal | Bonus proximity và action output | Tăng reward proximity thêm |
| Agent đi vòng không bao giờ tới | Distance shaping/obstacle layout | Chỉ tăng max_steps |
| Agent gần goal nhưng bị Timeout | Goal radius, collision, stuck state | Đổi success thành reward > ngưỡng |
| Reward tăng khi không dịch chuyển | Per-decision shaping/callback bị gọi lại | Đổ lỗi ngẫu nhiên cho PPO |
| Cùng seed cho kết quả không giống hoàn toàn | Physics/parallelism/random sources | Khẳng định deterministic tuyệt đối |
| Một run giỏi, hai run kém | Seed variance / unstable policy | Chỉ chọn run giỏi để báo cáo |
| TensorBoard đẹp nhưng Player fail | Model, observation/config mismatch | So mỗi Editor reward curve |
| CSV trùng episode ID | Multi-agent/parallel environments | Dùng mỗi index làm global key |
| Trace không khớp summary total | Terminal reward cộng sau StepObserved | Coi logger hỏng ngay |
| Agent được thưởng sau reset | State/reward callback không reset | Chỉ clear UI score |
| Trọng số model cũ trên build mới | Behavior dimensions/action layout changed | Copy ONNX tùy tiện |
| Training treo/không cải thiện | Package mismatch, env app, reward, action | Thay 5 hyperparameters cùng lúc |
| Quá nhiều logs làm training chậm | I/O per step và Debug.Log spam | Ghi mỗi frame trong production |
| Reward fixed thấp hơn baseline | Thang reward đã đổi | Kết luận regression chỉ từ reward |

### Thứ tự debug đề xuất

1. Chạy **Heuristic** để xác minh Agent có thể đạt goal trong môi trường thực.
2. Kiểm unit/PlayMode reward/detector và action/observation dimensions.
3. Chạy một số episodes inference, ghi đủ terminal reasons.
4. Xem các high-reward failures theo trace và reward source.
5. Chỉ sửa một nhóm vấn đề mỗi lần: reward hoặc detector hoặc movement.
6. Huấn luyện lại nhiều seeds/config đóng băng, rồi đánh giá fixed held-out set.
7. So success/timeouts/steps, **không so reward thang khác như tương đương**.
8. Sau khi xác nhận, kiểm trên Player build/target hardware và lưu model/scene version.

## 24. Câu hỏi ôn tập

1. Vì sao cumulative reward cao không chứng minh Agent đã tới goal?
2. `AddReward` và `GoalReached` là hai khái niệm gì khác nhau?
3. Trong ví dụ, goal radius 0,6 và proximity radius 2,0 có ý nghĩa nào?
4. Tại sao +0,04 mỗi decision gần goal có thể khuyến khích Agent đứng yên?
5. Với 300 decisions đứng gần goal, tổng `+0,04 − 0,001` là bao nhiêu?
6. Vì sao `Environment/Cumulative Reward` trong TensorBoard chưa đủ cho QA?
7. `TimeLimit` và `OutOfBounds` cần được ghi riêng như thế nào?
8. Vì sao nên đặt Agent Max Step = 0 khi mã tự quản lý timeout?
9. Nếu Unity tự kết thúc episode trước `Complete`, số liệu nào có thể bị mất?
10. Vì sao `--resume` không tương đương một run mới độc lập?
11. Khi so ba seed, cần giữ cố định những yếu tố nào?
12. Một training seed có bảo đảm cùng quỹ đạo ở hai hệ điều hành không?
13. Episode ID nên gồm những thành phần nào khi có nhiều arenas/parallel envs?
14. Nếu min distance dưới goal radius nhưng success vẫn false, cần kiểm điều gì?
15. Nếu action khác 0 nhưng Agent không di chuyển, cần xem subsystem nào?
16. Vì sao thưởng theo khoảng cách thay đổi tốt hơn thưởng mỗi frame trong proximity?
17. Khi nào potential-based shaping có tính chất bảo toàn chính sách, và cần chú ý terminal như thế nào?
18. Tại sao tăng goal bonus lớn hơn không tự chữa mọi reward loophole?
19. `StepObserved` và `EpisodeFinished` có khác nhau về thời điểm terminal reward không?
20. Tại sao recorder không nên ghi file mỗi decision khi chạy hàng triệu steps?
21. Model checkpoint hash và scene/physics version giúp review episode ra sao?
22. Vì sao high-reward episodes được chọn không đại diện toàn bộ success rate?
23. Khi reward function đã đổi, nên so những metrics nào giữa baseline và fixed?
24. Vì sao cần held-out evaluation seeds và nhiều run seeds?
25. Làm sao kiểm định policy có overfit một spawn/goal cố định?
26. Những test nào cần chạy trong Unity Player thay vì chỉ NUnit/Editor?
27. Khi training reward tăng nhưng success không tăng, quyết định tiếp theo là gì?
28. Điều kiện tối thiểu để tuyên bố Agent thật sự học được nhiệm vụ là gì?

## 25. Tài liệu chính thức để đối chiếu package

- [Unity ML-Agents Toolkit — tài liệu và repository](https://github.com/Unity-Technologies/ml-agents) — liên hệ Unity package với Python trainer, hướng dẫn setup và ví dụ agents.
- [Unity ML-Agents — training configuration](https://unity-technologies.github.io/ml-agents/Training-Configuration-File/) — các nhóm PPO, reward signals, max_steps, time_horizon và network settings.
- [Unity ML-Agents — training ML-Agents](https://unity-technologies.github.io/ml-agents/Training-ML-Agents/) — `mlagents-learn`, runs, checkpoints và TensorBoard.
- [Unity ML-Agents — learning environment design](https://unity-technologies.github.io/ml-agents/Learning-Environment-Design-Agents/) — `Agent`, observations, rewards, decisions và `EndEpisode`.
- [Unity ML-Agents — reward signals](https://unity-technologies.github.io/ml-agents/Learning-Environment-Design-Agents/#rewards) — các nguyên tắc thiết kế reward và hành vi học.
- [Unity Test Framework](https://docs.unity3d.com/Packages/com.unity.test-framework@latest) — EditMode/PlayMode tests cho reward/detector trước khi train.

**Kết luận:** Huấn luyện Agent nhiều lượt chỉ có ý nghĩa khi kết quả được **đánh giá bằng mục tiêu gameplay thật**. Một policy có thể đạt cumulative reward rất cao bằng cách đứng ngoài goal và nhận thưởng mỗi decision. Hãy chạy nhiều seeds có truy vết, ghi **goal-success, terminal reason, khoảng cách, steps và reward source** cho từng episode, rồi chọn high-reward failures để xem lại hành động/quỹ đạo. Sửa reward loophole hoặc lỗi detector, kiểm code bằng NUnit/PlayMode và đánh giá lại trên **tập seed độc lập với cùng tiêu chí thành công**. Chỉ khi Agent **tới đích ổn định trên các lượt đánh giá**, chứ không chỉ có đường biểu đồ reward đẹp, mới coi bài toán học đã đạt.


