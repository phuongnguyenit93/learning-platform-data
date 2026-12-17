# Kiểm tra giới hạn chính sách trên trạng thái đầu chưa gặp, đối tác hoặc đối thủ mới và báo cáo các trường hợp thất bại

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt hiệu năng trong phân phối huấn luyện với khả năng tổng quát hóa của policy trên điều kiện chưa gặp.
2. Thiết kế evaluation splits cho initial states, environment conditions, partners và opponents mới.
3. Phân biệt zero-shot generalization với adaptation/fine-tuning sau khi policy đã quan sát dữ liệu mới.
4. Xây dựng scenario matrix để kiểm tra từng yếu tố và các tổ hợp thay đổi.
5. Đo average performance, success rate, worst-group performance và lower-tail return/CVaR.
6. Phát hiện, phân loại và lưu lại các episode thất bại để có thể tái lập.
7. Viết evaluation harness bằng PyTorch/Gymnasium để chạy policy trên nhiều scenario và seeds.
8. Báo cáo độ bất định, giới hạn, failure cases và chi phí đánh giá một cách minh bạch.

Bài thuộc chương **Học tăng cường sâu** của module **AI_DEEP_LEARNING**. Module tập trung thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm. Trong reinforcement learning, policy có thể đạt reward cao trên các initial states và agent đã quen thuộc nhưng thất bại khi điều kiện bắt đầu, đối tác hoặc đối thủ thay đổi. Đánh giá generalization vì vậy phải kiểm tra phân phối điều kiện rộng hơn các episode dùng để huấn luyện và phải báo cả những trường hợp policy không xử lý được.

> **Ý chính:** Đóng băng checkpoint trước khi kiểm tra, tách scenario/meta-test khỏi tuning, và đánh giá trên ma trận initial states × partners/opponents × environment conditions. Báo average cùng tail/worst-group metrics; lưu seed, trạng thái bắt đầu, danh tính/phiên bản agent còn lại, trajectory và failure reason. Nếu policy được thích nghi trên dữ liệu mới, báo riêng kết quả zero-shot và adaptation.

## 1. Generalization của policy là gì?

Policy được huấn luyện trên một phân phối các episode:

\[
\mathcal D_{\mathrm{train}}:
(s_0,\text{environment},\text{other agents},\text{randomness}).
\]

Khi triển khai, policy có thể gặp phân phối khác:

\[
\mathcal D_{\mathrm{test}}\ne\mathcal D_{\mathrm{train}}.
\]

Generalization là khả năng duy trì mục tiêu khi các điều kiện kiểm tra thay đổi. Một policy không chỉ cần đạt reward cao trên những episode quen thuộc; nó cần hoạt động ổn định trên các initial states, dynamics và tương tác mà quá trình train không bao phủ đầy đủ.

### 1.1. In-distribution và out-of-distribution

- **In-distribution (ID):** điều kiện test được lấy từ cùng phân phối với train, dù sample cụ thể có thể chưa xuất hiện.
- **Near-distribution shift:** điều kiện test thay đổi nhẹ, chẳng hạn vị trí bắt đầu lệch một khoảng nhỏ hoặc tốc độ đối tác thay đổi.
- **Out-of-distribution (OOD):** test condition nằm ngoài vùng hỗ trợ hoặc khác đáng kể phân phối train, ví dụ vị trí bắt đầu mới, dynamics mới hoặc chiến lược đối thủ chưa gặp.

Không nên gọi mọi sample mới là OOD. Cần mô tả biến nào thay đổi, phạm vi train/test và cách xác định mức độ lệch.

### 1.2. Generalization khác robustness

Generalization đo khả năng hoạt động trên phân phối/điều kiện chưa thấy. Robustness nhấn mạnh mức độ suy giảm khi có perturbation, noise, lỗi cảm biến, dynamics shift hoặc hành vi đối tác bất lợi. Hai khái niệm liên quan nhưng không đồng nhất: policy có thể generalize sang nhiều initial states nhưng vẫn nhạy với observation noise.

## 2. Những trục cần kiểm tra

Một protocol có thể xét các trục sau:

| Trục | Ví dụ điều kiện mới | Câu hỏi |
|---|---|---|
| Initial state | Vị trí, vận tốc, inventory hoặc cấu hình bắt đầu chưa có trong train | Policy có thoát khỏi phụ thuộc vào trạng thái quen thuộc không? |
| Environment dynamics | Ma sát, tốc độ, độ trễ, reward schedule hoặc map thay đổi | Policy có thích nghi với dynamics shift không? |
| Observation | Noise, missing features, delay hoặc sensor calibration khác | Policy có xử lý quan sát không hoàn hảo không? |
| Partner | Đồng đội/agent hợp tác có policy hoặc phong cách mới | Policy có phối hợp được với partner lạ không? |
| Opponent | Đối thủ có chiến lược, mức kỹ năng hoặc policy checkpoint mới | Policy có bị khai thác bởi chiến lược chưa gặp không? |
| Combination | Initial state mới đồng thời partner/opponent mới | Nhiều thay đổi cùng lúc có gây failure nghiêm trọng không? |

Không cần thay tất cả trục trong một lần. Bắt đầu bằng controlled tests thay đổi từng yếu tố, sau đó kiểm tra các tổ hợp quan trọng cho deployment.

## 3. Xây dựng train, validation và test scenarios

Tạo ba nhóm scenario trước khi tune policy:

- **Train scenarios:** dùng để thu thập experience và cập nhật policy.
- **Validation scenarios:** dùng chọn checkpoint, hyperparameters, reward shaping và robustness settings.
- **Held-out test scenarios:** chỉ dùng đánh giá cuối.

Tách split theo yếu tố có ý nghĩa:

- Initial-state regions hoặc state templates.
- Environment seeds/maps/dynamics configurations.
- Partner/opponent identities, policy versions hoặc behavior families.
- Session, user, device hay physical entity nếu dữ liệu có cấu trúc group.

Nếu một partner ID xuất hiện trong cả train và test nhưng policy version khác nhau, cần ghi rõ đang kiểm tra generalization sang phiên bản mới hay sang identity mới. Nếu cùng một người/agent có nhiều checkpoint, chúng có thể tương quan; không xem các checkpoint đó như các đối tác độc lập hoàn toàn.

### 3.1. Hold out theo vùng trạng thái

Với state vector liên tục, chia miền theo ranges hoặc regions có ý nghĩa. Ví dụ:

- Train: vị trí bắt đầu ở vùng trung tâm.
- Validation: vùng trung tâm mở rộng và một phần vùng rìa.
- Test: các vùng rìa chưa dùng trong tuning.

Không chỉ hold out các giá trị float chính xác vì vùng lân cận vẫn có thể gần như giống train. Nên mô tả khoảng cách, vùng không gian hoặc mức độ coverage giữa splits.

### 3.2. Không nhầm chưa gặp với không thể đạt tới

Initial state chưa có trong rollout train có thể vẫn nằm trong reachable state distribution sau vài bước. Ngược lại, một state OOD có thể không hợp lệ hoặc không thể xảy ra theo dynamics. Cần xác định state có hợp lệ theo môi trường và mục tiêu đánh giá hay không.

## 4. Định nghĩa scenario và evaluation matrix

Một scenario nên là cấu hình có thể tái tạo, gồm:

- Scenario ID và mô tả.
- Initial-state ID hoặc reset parameters.
- Environment configuration/version.
- Partner/opponent ID và checkpoint/version.
- Observation/reward perturbations nếu có.
- Phân nhóm ID, near-OOD hay OOD.
- Seed list và số episode.

Ví dụ ma trận đánh giá:

| Scenario group | Initial state | Partner/opponent | Dynamics | Mục đích |
|---|---|---|---|---|
| A | Quen thuộc | Quen thuộc | Train-like | Sanity check |
| B | Chưa gặp | Quen thuộc | Train-like | Initial-state generalization |
| C | Quen thuộc | Mới | Train-like | Agent generalization |
| D | Chưa gặp | Mới | Train-like | Combined shift |
| E | Quen thuộc | Quen thuộc | Thay đổi | Dynamics robustness |
| F | Chưa gặp | Mới | Thay đổi | Stress test |

Ma trận là thiết kế minh họa. Chọn số lượng scenario và mức độ shift theo miền ứng dụng; không cần tạo mọi tổ hợp nếu có tổ hợp vô nghĩa hoặc không khả thi.

### 4.1. Cross-play matrix cho multi-agent RL

Khi policy tương tác với nhiều partners/opponents, chạy cùng policy candidate với một pool agent cố định. Bảng cross-play có thể có hàng là policy được đánh giá, cột là partner/opponent:

| Evaluated policy | Agent A | Agent B | Agent C (held-out) |
|---|---:|---:|---:|
| Policy candidate | score | score | score |

Với cooperative tasks, score có thể là team return hoặc success rate. Với competitive tasks, dùng win rate/score differential và ghi rõ bên nào được tính là thắng. Một policy tốt với self-play partner nhưng kém với held-out partners có thể đang co-adapt vào một kiểu phối hợp hẹp.

## 5. Zero-shot evaluation và adaptation

Hai câu hỏi cần được tách riêng:

**Zero-shot generalization:** đóng băng policy và đánh giá trực tiếp trên initial states, partners hoặc opponents mới. Không cập nhật weights, normalization statistics hoặc threshold bằng test outcomes.

**Adaptation:** cho policy quan sát một lượng interaction hoặc demonstration mới rồi cập nhật policy, memory hoặc latent context. Phải công bố:

- Số environment steps/episodes được phép thích nghi.
- Có dùng reward/labels/feedback hay không.
- Thời gian và compute adaptation.
- Dữ liệu adaptation có tách khỏi test episodes đánh giá sau adaptation không.
- Policy được reset về checkpoint gốc trước mỗi scenario hay giữ state thích nghi xuyên scenario.

Không gộp kết quả adaptation vào zero-shot score. Nếu mục tiêu là online adaptation, báo cả hiệu năng ban đầu và learning curve sau từng lượng interaction.

## 6. Chọn chế độ policy khi đánh giá

Policy stochastic có thể tạo kết quả khác nhau giữa các lần chạy. Nên xác định trước:

- **Deterministic evaluation:** chọn action có xác suất lớn nhất hoặc action mean theo định nghĩa policy.
- **Stochastic evaluation:** sample action từ policy distribution.

Deterministic evaluation giúp đo hành vi cố định của policy, nhưng không phản ánh đầy đủ một policy được triển khai với sampling. Stochastic evaluation phản ánh exploration/randomness nhưng cần nhiều episodes hơn.

Với cả hai chế độ, dùng cùng seeds/scenarios khi so sánh các checkpoint và báo rõ action selection rule. Không thay policy sang deterministic chỉ vì kết quả test tốt hơn nếu production sẽ chạy stochastic.

## 7. Metrics: average không đủ

Nên báo nhiều khía cạnh:

| Metric | Ý nghĩa |
|---|---|
| Mean episode return | Mức hiệu năng trung bình |
| Median return | Kết quả episode điển hình, ít nhạy với outliers |
| Success rate | Tỷ lệ hoàn thành mục tiêu |
| Failure rate | Tỷ lệ episode có failure theo định nghĩa trước |
| Constraint/safety violation rate | Tỷ lệ vi phạm giới hạn hoặc quy tắc |
| Worst-group score | Hiệu năng của scenario group kém nhất |
| Lower-tail CVaR | Return trung bình trong nhóm kết quả thấp nhất |
| Regret/performance gap | Suy giảm so với ID hoặc baseline/reference |
| Adaptation cost | Số bước, thời gian và compute để phục hồi hiệu năng |

Chọn primary metric phù hợp với mục tiêu. Nếu reward scale khác nhau giữa scenarios, không cộng gộp raw returns mà không giải thích cách chuẩn hóa.

### 7.1. Generalization gap

Nếu metric càng cao càng tốt:

\[
\Delta_{\mathrm{gen}}=
M_{\mathrm{ID}}-M_{\mathrm{OOD}}.
\]

Gap lớn cho thấy hiệu năng giảm khi chuyển phân phối. Cũng nên báo absolute OOD score vì gap nhỏ không có ý nghĩa nếu cả ID và OOD đều kém.

### 7.2. Lower-tail CVaR

Với return \(R\), lower-tail CVaR ở mức \(\alpha\) có thể mô tả trung bình của phần \(\alpha\) kết quả thấp nhất:

\[
\operatorname{CVaR}^{\mathrm{lower}}_\alpha(R)
=\mathbb E[R\mid R\le q_\alpha],
\]

trong đó \(q_\alpha\) là quantile \(\alpha\) của return. Trong dữ liệu hữu hạn, cần ghi rõ cách lấy số lượng episodes thuộc tail. CVaR thấp cho thấy các failure episodes có thể bị che bởi mean return cao.

### 7.3. Worst-group performance

Chia test scenarios thành groups có ý nghĩa như initial-state region, partner type hoặc opponent strategy. Báo mean của từng group và group thấp nhất. Tránh chia quá nhiều group nhỏ khiến mỗi estimate chỉ dựa trên vài episodes.

## 8. Đánh giá partners và opponents mới

### 8.1. Partner generalization trong cooperative tasks

Policy cần phối hợp với agent khác mà không giả định partner có cùng policy hoặc cùng cách giao tiếp:

- Partner tuân theo quy tắc nhưng dùng chiến lược khác.
- Partner có tốc độ phản ứng hoặc mức kỹ năng khác.
- Partner có thể mắc lỗi, trì hoãn hoặc gửi tín hiệu không đầy đủ.
- Partner mới chưa được policy candidate gặp trong train.

Đo team success, shared return, coordination failures và hiệu năng của từng role nếu vai trò không đối xứng.

### 8.2. Opponent generalization trong competitive tasks

Opponent pool nên chứa nhiều behavior families:

- Chiến lược đơn giản/rule-based.
- Policy từ các checkpoint khác nhau.
- Đối thủ mạnh/yếu hoặc có mức stochastic khác nhau.
- Held-out strategies được tạo độc lập với tuning.

Báo win rate hoặc score differential theo từng opponent group, không chỉ average trên pool. Một opponent mới có thể khai thác blind spot mà self-play không bộc lộ.

### 8.3. Không để đối thủ thích nghi trong lúc so sánh nếu mục tiêu là policy cố định

Nếu opponent cũng cập nhật trong quá trình evaluation, kết quả phụ thuộc thứ tự trận đấu và lịch sử tương tác. Đối với zero-shot cross-play, đóng băng cả hai bên. Nếu nghiên cứu co-adaptation, định nghĩa đó thành protocol riêng và báo learning curves cho cả hai agent.

## 9. Phân tích failure cases

Một failure report tốt cần trả lời:

1. Điều kiện nào kích hoạt failure?
2. Hành vi policy đã thực hiện trước failure là gì?
3. Failure có lặp lại với cùng scenario/seed hoặc cùng scenario family không?
4. Tín hiệu quan sát nào báo trước failure?
5. Đây là lỗi perception, planning, control, coordination hay reward specification?
6. Có thể tái lập failure bằng checkpoint và environment config đã lưu không?

### 9.1. Failure taxonomy

| Nhóm | Biểu hiện | Dữ liệu cần lưu |
|---|---|---|
| Initial-state failure | Bị kẹt hoặc chọn hướng sai ở vùng bắt đầu mới | Reset parameters, state trajectory |
| Perception/observation failure | Phản ứng sai với noise, missing hoặc delayed observations | Raw/processed observations, masks |
| Dynamics failure | Dao động, overshoot hoặc không kiểm soát được hệ thống | Actions, transitions, environment parameters |
| Partner coordination failure | Hai agent chờ nhau, tranh chấp tài nguyên hoặc không đồng bộ | Partner ID, joint actions, communication |
| Opponent exploitation | Bị khai thác bởi strategy chưa gặp | Opponent ID/version, action sequence |
| Constraint violation | Va chạm, vượt giới hạn hoặc vi phạm quy tắc | Violation type, time step, state |
| Reward/specification failure | Tối ưu reward proxy nhưng không hoàn thành mục tiêu thật | Reward components, success criteria |
| Rare catastrophic failure | Return cực thấp hoặc sự cố nghiêm trọng hiếm gặp | Full trajectory, seed, environment snapshot |

Taxonomy phải phù hợp tác vụ. Một episode có thể có nhiều failure labels; ghi primary cause và contributing factors riêng.

### 9.2. Failure rate cần denominator rõ

Failure rate:

\[
\operatorname{FailureRate}=
\frac{\text{number of failed episodes}}
{\text{total evaluated episodes}}.
\]

Định nghĩa failure trước khi chạy test. Không tự đổi tiêu chí sau khi xem episode bất lợi. Nếu có mức độ nghiêm trọng khác nhau, báo cả tỷ lệ và severity distribution.

## 10. Tái lập và lưu bằng chứng thất bại

Với mỗi episode, lưu tối thiểu:

- Policy checkpoint identifier/hash và policy configuration.
- Environment version, wrapper và scenario ID.
- Initial-state parameters và random seed.
- Partner/opponent IDs, checkpoint hashes và action modes.
- Observation/action/reward trajectory hoặc log có thể tái dựng.
- Termination/truncation reason và success/failure labels.
- Reward components, constraint violations và timing.
- Video/rendering nếu modality trực quan là cần thiết và được phép lưu.

Không chỉ lưu các failure đã chọn để trình bày. Cần giữ manifest đầy đủ của tất cả episodes đã chạy để có thể kiểm tra selection bias.

## 11. PyTorch/Gymnasium: evaluation harness theo scenario

Ví dụ dưới đây giả định API Gymnasium đơn môi trường: reset trả về observation và info; step trả về observation, reward, terminated, truncated và info. env_factory tạo môi trường đã cấu hình partner/opponent theo scenario. policy_fn là adapter nhận observation và cờ deterministic, trả action tương thích action space.

~~~python
import numpy as np


def evaluate_policy_scenarios(
    env_factory,
    policy_fn,
    scenarios,
    seeds,
    deterministic=True,
    max_episode_steps=2000,
):
    if max_episode_steps < 1:
        raise ValueError("max_episode_steps phải >= 1")
    records = []

    for scenario in scenarios:
        for seed in seeds:
            env = env_factory(scenario)
            try:
                obs, info = env.reset(
                    seed=int(seed),
                    options=scenario.get("reset_options"),
                )
                total_reward = 0.0
                episode_length = 0
                terminated = False
                truncated = False
                evaluator_truncated = False
                final_info = info or {}

                while not (terminated or truncated):
                    action = policy_fn(
                        obs, deterministic=deterministic
                    )
                    obs, reward, terminated, truncated, info = env.step(action)
                    total_reward += float(reward)
                    episode_length += 1
                    final_info = info or {}

                    if (
                        episode_length >= max_episode_steps
                        and not terminated
                        and not truncated
                    ):
                        truncated = True
                        evaluator_truncated = True

                termination_reason = (
                    "evaluator_time_limit"
                    if evaluator_truncated
                    else final_info.get(
                        "termination_reason",
                        "terminated" if terminated else "truncated",
                    )
                )
                records.append({
                    "scenario_id": scenario["scenario_id"],
                    "group": scenario.get("group", "unspecified"),
                    "initial_state_id": scenario.get("initial_state_id"),
                    "partner_id": scenario.get("partner_id"),
                    "opponent_id": scenario.get("opponent_id"),
                    "seed": int(seed),
                    "return": total_reward,
                    "episode_length": episode_length,
                    "success": bool(final_info.get("is_success", False)),
                    "failure_code": final_info.get("failure_code"),
                    "termination_reason": termination_reason,
                    "evaluator_truncated": evaluator_truncated,
                })
            finally:
                env.close()

    return records
~~~

Harness này là khung đánh giá; adapter cần xử lý tensor/device và cách chọn action đúng với policy cụ thể. Nếu collector tự cắt episode bằng max_episode_steps, ghi rõ đây là evaluator truncation và không nhầm với true termination của MDP. Với vectorized environments, cần lấy final observation và final info theo API của vector wrapper.

## 12. PyTorch: adapter cho categorical policy

Ví dụ adapter cho actor-critic có policy head categorical. Deterministic mode chọn argmax; stochastic mode sample từ phân phối. Model phải ở eval mode và không cập nhật parameters trong evaluation.

~~~python
import torch
from torch.distributions import Categorical


def make_discrete_policy_fn(model, device):
    model.eval()

    @torch.inference_mode()
    def policy_fn(observation, deterministic=True):
        obs = torch.as_tensor(
            observation, dtype=torch.float32, device=device
        ).unsqueeze(0)
        logits, _ = model(obs)
        distribution = Categorical(logits=logits)
        if deterministic:
            action = logits.argmax(dim=-1)
        else:
            action = distribution.sample()
        return int(action.item())

    return policy_fn
~~~

Với continuous actions, adapter phải dùng đúng distribution của actor, bounds của environment và log-prob correction nếu cần. Không dùng argmax cho Gaussian continuous policy; deterministic action thường là mean hoặc transformed mean theo định nghĩa model.

## 13. Tổng hợp metrics và worst-case scenarios

Hàm sau tổng hợp mean/median return, success rate, lower-tail CVaR và mean return theo group. CVaR dùng số lượng episodes thấp nhất tương ứng với alpha; với số mẫu nhỏ, cần diễn giải tail estimate thận trọng.

~~~python
import numpy as np
from collections import defaultdict


def summarize_scenario_records(records, alpha=0.1):
    if not records:
        raise ValueError("records không được rỗng")
    if not 0.0 < alpha <= 1.0:
        raise ValueError("alpha phải thuộc (0, 1]")

    returns = np.asarray(
        [row["return"] for row in records], dtype=np.float64
    )
    successes = np.asarray(
        [row["success"] for row in records], dtype=np.float64
    )
    if not np.isfinite(returns).all():
        raise ValueError("return có NaN hoặc Inf")

    tail_count = max(1, int(np.ceil(alpha * len(returns))))
    lower_tail = np.sort(returns)[:tail_count]

    grouped = defaultdict(list)
    for row in records:
        grouped[row["group"]].append(float(row["return"]))

    group_means = {
        group: float(np.mean(values))
        for group, values in grouped.items()
    }
    return {
        "num_episodes": len(records),
        "mean_return": float(np.mean(returns)),
        "median_return": float(np.median(returns)),
        "success_rate": float(np.mean(successes)),
        "lower_tail_cvar": float(np.mean(lower_tail)),
        "worst_group": min(group_means, key=group_means.get),
        "worst_group_mean_return": min(group_means.values()),
        "group_mean_returns": group_means,
    }
~~~

Worst group ở đây được chọn theo mean return. Nếu primary metric là success rate hoặc safety violation, cần tính worst group theo metric đó thay vì mặc định dùng return.

## 14. Báo cáo từng failure case

Một failure case nên có record có cấu trúc:

| Trường | Nội dung |
|---|---|
| Failure ID | Mã episode duy nhất |
| Scenario | Initial state, dynamics, partner/opponent |
| Split | ID, near-OOD hay OOD; validation hay held-out test |
| Policy | Checkpoint, version, deterministic/stochastic |
| Seed | Random seed và environment seed |
| Outcome | Return, success, failure code, severity |
| Timeline | Timestep bắt đầu lệch hành vi và timestep xảy ra failure |
| Evidence | Trajectory, observation/action log, video hoặc state snapshot |
| Reproducibility | Số lần tái lập trên cùng seed/config |
| Hypothesis | Nguyên nhân có khả năng và bằng chứng hỗ trợ |
| Follow-up | Thí nghiệm kiểm tra giả thuyết |

Không kết luận nguyên nhân chỉ từ một video. Phân biệt observed behavior, hypothesis và root cause đã được kiểm chứng. Nếu thay đổi policy để sửa lỗi, chạy lại held-out regression suite hoặc tạo test set mới; không tiếp tục tune trên cùng test failures rồi vẫn báo đó là test độc lập.

## 15. Statistical uncertainty

RL evaluation có nhiều nguồn biến thiên:

- Training seed và checkpoint selection.
- Environment seed và stochastic transitions.
- Initial-state sampling.
- Partner/opponent selection và stochastic behavior.
- Policy action sampling.

Nên chạy nhiều training seeds nếu so sánh thuật toán, và nhiều evaluation episodes trên từng scenario. Khi so hai policy, dùng cùng scenario/seed pairs nếu có thể để giảm nhiễu so sánh.

Confidence interval cần xác định đơn vị resampling. Bootstrap trên episodes đo biến thiên episode-level nhưng có thể đánh giá thấp uncertainty nếu episodes chia sẻ cùng training seed, partner hoặc initial-state template. Với benchmark lớn, cân nhắc hierarchical bootstrap theo training seed rồi scenario/episode.

Không chỉ báo mean ± standard deviation mà không nói độ lệch chuẩn tính trên training runs hay evaluation episodes.

## 16. So sánh với baseline và reference policies

Một policy candidate nên được so với:

- Policy checkpoint dùng làm mốc trước khi thay đổi.
- Random hoặc simple rule-based baseline nếu có ý nghĩa.
- Expert/reference policy nếu sẵn có.
- Self-play và cross-play partners/opponents.
- Policy ensemble hoặc robust baseline nếu đó là phương pháp triển khai.

Với competitive games, win rate phụ thuộc opponent pool. Ghi rõ pool, rating/skill distribution và cách chọn trận. Với cooperative tasks, đánh giá partner diversity và team composition.

## 17. Lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Chỉ test trên initial states quen thuộc | Không đo state generalization | Hold out regions/templates |
| Chỉ báo average return | Che khuất failure tail | Báo success, worst-group và lower-tail CVaR |
| Partner/opponent pool trùng train | Không đo agent generalization | Hold out IDs/behavior families |
| Tune trên held-out test scenarios | Test bị biến thành validation | Dùng validation scenarios riêng |
| Gộp zero-shot và adaptation | Phóng đại generalization tự nhiên | Báo riêng hai protocol |
| Mỗi policy dùng scenario/seed khác | So sánh nhiễu | Paired scenario-seed evaluation |
| Không lưu failure trajectories | Không thể tái lập/chẩn đoán | Lưu manifest và evidence |
| Chọn vài failure để trình bày | Selection bias | Giữ manifest đầy đủ tất cả episodes |
| Nhầm truncation với termination | Episode metrics và bootstrap sai | Ghi boundary semantics |
| Chỉ test deterministic policy | Không phản ánh stochastic deployment | Báo action mode phù hợp deployment |
| Không báo uncertainty level | CI bị diễn giải sai | Ghi training/evaluation seed hierarchy |
| Thay policy trong test sau mỗi failure | Test leakage | Regression suite riêng và test mới |

## 18. Bài tập tự kiểm tra

### Bài 1 — Phân biệt ID và OOD

Policy được train với initial x trong khoảng [0, 1]. Test A dùng x mới trong [0, 1]; test B dùng x trong [1,2] và môi trường xác nhận đây là trạng thái hợp lệ.

1. Test A và B thuộc nhóm nào?
2. Vì sao không thể chỉ gọi mọi sample test mới là OOD?
3. Cần mô tả gì để kết quả tái lập?

### Bài 2 — Thiết kế scenario matrix

Bạn có hai initial-state groups (seen/unseen), hai partner groups (seen/unseen) và hai dynamics settings (nominal/shifted).

1. Có tối đa bao nhiêu tổ hợp?
2. Những tổ hợp nào kiểm tra từng yếu tố riêng?
3. Vì sao cần thêm combined-shift test?

### Bài 3 — Zero-shot và adaptation

Policy được phép tương tác 100 episodes với partner mới trước khi đánh giá.

1. Đây còn là zero-shot không?
2. Những dữ liệu nào cần tách khỏi evaluation episodes?
3. Cần báo những chi phí nào?

### Bài 4 — Tail metrics

Returns của 10 episodes đã sắp xếp tăng dần: -20, -5, 0, 2, 4, 5, 6, 7, 8, 10.

1. Mean return là bao nhiêu?
2. Lower-tail CVaR với alpha 0,2 là bao nhiêu nếu lấy hai episode thấp nhất?
3. Vì sao CVaR cung cấp thông tin khác mean?

### Bài 5 — Cross-play

Policy P đạt team return 100 với partner A, 95 với partner B và 20 với partner C chưa gặp.

1. Mean return là bao nhiêu?
2. Mean có che khuất vấn đề nào?
3. Cần thêm metrics hoặc phân tích nào?

### Bài 6 — Failure report

Một episode thất bại khi opponent dùng chiến lược mới. Policy đứng yên trong vài bước rồi bị khai thác.

1. Những dữ liệu nào cần lưu để tái lập?
2. Nêu hai giả thuyết nguyên nhân khác nhau.
3. Thiết kế một controlled test để phân biệt chúng.

### Bài 7 — Uncertainty

Bạn có 5 training seeds, mỗi seed chạy 100 episodes nhưng tất cả episodes dùng cùng 3 partners.

1. Vì sao 500 episodes không tương đương 500 mẫu độc lập về partner generalization?
2. Cần resample ở những cấp nào?
3. Nên báo SD/CI trên đại lượng nào?

### Bài 8 — Thiết kế benchmark

Thiết kế đánh giá policy multi-agent trên initial states mới và đối thủ mới:

1. Định nghĩa train/validation/test splits.
2. Xây dựng cross-play pool và scenario matrix.
3. Chọn primary metrics và tail metrics.
4. Định nghĩa failure taxonomy và evidence manifest.
5. Tách zero-shot với adaptation và kiểm soát test leakage ra sao?

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1.** Test A là ID sample mới; test B là OOD/shifted state nếu nằm ngoài vùng train. Cần mô tả ranges, reset distribution, environment version và seed.

**Bài 2.** Có tối đa \(2^3=8\) tổ hợp. Giữ hai yếu tố seen để thay đổi riêng initial state, partner hoặc dynamics. Combined tests cho biết tương tác giữa shifts có gây suy giảm lớn hơn từng shift đơn lẻ không.

**Bài 3.** Không; đây là adaptation protocol. Dữ liệu 100 episodes adaptation phải tách khỏi episodes dùng đo kết quả sau adaptation. Báo environment steps, wall-clock, feedback/reward access, compute và reset rule.

**Bài 4.** Mean \(=17/10=1,7\). Lower-tail CVaR \(=(-20-5)/2=-12,5\). Mean không cho biết mức độ nghiêm trọng của nhóm episode tệ nhất.

**Bài 5.** Mean \(=(100+95+20)/3=71,67\). Partner C gây suy giảm lớn bị che bởi A/B. Báo per-partner score, worst-partner, success/coordination failure và thêm nhiều partners/seeds.

**Bài 6.** Lưu checkpoint, scenario, opponent ID/version, seed, initial state, observations/actions/rewards, termination reason và trajectory. Giả thuyết: policy không nhận diện được pattern opponent; hoặc observation delay khiến phản ứng trễ. Controlled test giữ opponent behavior rồi thay delay, và giữ delay cố định rồi thay behavior.

**Bài 7.** Episodes chia sẻ cùng partner pool nên không độc lập ở cấp partner. Resample theo training seeds, partner IDs rồi episodes trong từng nhóm. Báo mean return/success rate và worst-partner performance cùng hierarchical CI.

**Bài 8.** Hold out state regions và opponent behavior families; validation riêng cho tuning. Dùng cross-play matrix cùng scenario-seed pairs. Metrics gồm mean return, win/success rate, worst-group, lower-tail CVaR và violation rate. Lưu full episode manifest và failure trajectories. Zero-shot đóng băng policy; adaptation dùng data budget riêng và đánh giá sau adaptation trên episodes độc lập.

</details>

## 19. Checklist trước khi kết luận policy đã generalize

- [ ] Initial-state, partner/opponent và dynamics distributions được mô tả.
- [ ] Train, validation và held-out test scenarios tách biệt.
- [ ] Class/group/identity/session leakage đã được kiểm soát.
- [ ] Có ID, near-OOD và OOD scenarios với định nghĩa rõ.
- [ ] Zero-shot và adaptation được báo riêng.
- [ ] Deterministic/stochastic action mode khớp mục tiêu deployment.
- [ ] Có paired seeds/scenarios khi so sánh policy.
- [ ] Báo mean, median, success/failure rate, worst-group và lower-tail metric.
- [ ] Cross-play results được báo theo từng partner/opponent group.
- [ ] Failure criteria được định nghĩa trước khi test.
- [ ] Lưu manifest đầy đủ và trajectory của failure episodes.
- [ ] Có training/evaluation seeds và confidence interval với resampling unit rõ.
- [ ] Không tune checkpoint hoặc threshold trên held-out test.
- [ ] Báo adaptation steps, latency, compute và environment version.

**Kết luận:** Policy generalization phải được kiểm tra trên các điều kiện có chủ đích: initial states chưa gặp, environment shifts và partners/opponents mới. Scenario matrix và cross-play giúp tách nguyên nhân suy giảm; average return cần đi cùng success/failure rate, worst-group và lower-tail CVaR. Mỗi failure phải có manifest, seed, trajectory và phân loại rõ để có thể tái lập. Zero-shot và adaptation là hai năng lực khác nhau, cần được đánh giá và báo cáo riêng.
