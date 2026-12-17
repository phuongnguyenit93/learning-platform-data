# Monte Carlo learning và temporal-difference learning

## 1. Vì sao cần học từ trải nghiệm?

Một robot giao hàng phải học cách di chuyển trong kho. Mỗi lần di chuyển, robot nhận quan sát trạng thái hiện tại, chọn hành động, rồi nhận phần thưởng hoặc hình phạt sau khi môi trường phản hồi. Robot không được cung cấp sẵn nhãn “hành động tốt” cho mọi tình huống; nó cần học từ các chuỗi trải nghiệm.

Trong học tăng cường (Reinforcement Learning, RL), một tác nhân tương tác với môi trường theo thời gian. Mục tiêu thường là học chính sách lựa chọn hành động để tối đa hóa tổng phần thưởng tích lũy. Hai họ phương pháp cơ bản để học giá trị từ trải nghiệm là:

- **Monte Carlo (MC) learning:** ước lượng giá trị bằng return thu được sau khi một episode kết thúc.
- **Temporal-difference (TD) learning:** cập nhật giá trị ngay sau mỗi bước bằng phần thưởng vừa nhận và ước lượng giá trị của trạng thái kế tiếp.

Cả hai đều học từ kinh nghiệm mà không cần biết trước mô hình chuyển trạng thái của môi trường. Khác biệt cốt lõi nằm ở mục tiêu cập nhật: MC dùng toàn bộ return đã quan sát; TD dùng một bước quan sát kết hợp với giá trị đang ước lượng, tức là bootstrapping.

Ví dụ một robot đi qua nhiều vị trí trước khi đến đích. MC đợi kết thúc hành trình rồi tính tổng phần thưởng chiết khấu để cập nhật các trạng thái đã đi qua. TD cập nhật ngay khi robot chuyển từ một vị trí sang vị trí tiếp theo, dùng phần thưởng vừa nhận cộng với giá trị dự đoán của vị trí mới.

Trong module **AI_MACHINE_LEARNING**, người học chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy, chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình, phân tích sai số và khả năng khái quát hóa. Bài học này đặt MC và TD trong quy trình học tăng cường, từ dự đoán giá trị trạng thái đến cải thiện chính sách điều khiển.

Sau bài học, người học có thể:

1. Mô tả MDP, policy, state value, action value, episode và return.
2. Tính return chiết khấu và cập nhật giá trị bằng Monte Carlo.
3. Phân biệt First-Visit và Every-Visit Monte Carlo.
4. Giải thích on-policy và off-policy MC cùng importance sampling.
5. Tính TD target, TD error và cập nhật TD(0).
6. Phân biệt SARSA, Q-learning và Expected SARSA.
7. Giải thích bias-variance trade-off, bootstrapping và n-step returns.
8. Xử lý đúng trạng thái terminal và episode bị cắt do time limit.
9. So sánh MC và TD bằng thí nghiệm có kiểm soát và learning curve.
10. Triển khai ví dụ tabular bằng Python và nhận biết giới hạn khi mở rộng.

## 2. Nền tảng: MDP và giá trị của trải nghiệm

### 2.1. Markov Decision Process

Một bài toán RL thường được mô hình hóa bằng Markov Decision Process (MDP):

**MDP = (S, A, P, R, γ)**

Trong đó:

- **S:** tập trạng thái.
- **A:** tập hành động.
- **P(s′|s,a):** xác suất chuyển từ trạng thái s sang s′ khi thực hiện hành động a.
- **R(s,a,s′):** phần thưởng nhận được khi chuyển trạng thái.
- **γ (gamma):** hệ số chiết khấu, thường thuộc [0,1).

Giả định Markov nói rằng trạng thái hiện tại chứa đủ thông tin cần thiết để mô tả phân phối tương lai khi biết hành động hiện tại. Nếu thông tin lịch sử quan trọng bị thiếu, cần mở rộng trạng thái hoặc dùng mô hình xử lý quan sát một phần.

### 2.2. Policy

Policy π(a|s) mô tả xác suất chọn hành động a khi ở trạng thái s.

- Policy tất định: chọn một hành động cố định cho mỗi trạng thái.
- Policy ngẫu nhiên: phân phối xác suất trên các hành động.

MC và TD có thể dùng để đánh giá một policy hoặc cải thiện policy để tìm hành động tốt hơn.

### 2.3. Episode và trajectory

Một episode là chuỗi tương tác bắt đầu từ trạng thái khởi tạo và kết thúc tại trạng thái terminal theo định nghĩa bài toán:

**S₀, A₀, R₁, S₁, A₁, R₂, …, Sₜ**.

Một trajectory lưu các trạng thái, hành động và phần thưởng theo thứ tự. Trong bài toán episodic, episode kết thúc khi đạt terminal state. Một episode cũng có thể bị cắt bởi time limit của môi trường; cần phân biệt việc cắt do giới hạn tính toán với terminal thật.

### 2.4. Return

Return tại thời điểm t là tổng phần thưởng tương lai được chiết khấu:

**Gₜ = Rₜ₊₁ + γRₜ₊₂ + γ²Rₜ₊₃ + …**

Với episode kết thúc tại T:

**Gₜ = Σₖ₌₀ᴛ⁻ᵗ⁻¹ γᵏ Rₜ₊ₖ₊₁**.

γ điều khiển mức độ coi trọng phần thưởng xa:
- γ gần 0: ưu tiên phần thưởng gần.
- γ gần 1: coi trọng phần thưởng dài hạn hơn.
- γ=1 có thể dùng cho episode hữu hạn khi tổng return có kỳ vọng hữu hạn.

Return là tín hiệu mục tiêu trực tiếp của Monte Carlo. TD dùng một phần return và ước lượng giá trị còn lại.

### 2.5. State-value và action-value

Giá trị trạng thái dưới policy π:

**Vπ(s) = Eπ[Gₜ | Sₜ=s]**.

Giá trị hành động:

**Qπ(s,a) = Eπ[Gₜ | Sₜ=s, Aₜ=a]**.

V(s) trả lời “ở trạng thái này, policy hiện tại có triển vọng tốt đến đâu?”. Q(s,a) trả lời “nếu ở trạng thái này và chọn hành động a, triển vọng return là bao nhiêu?”.

Và:

**Vπ(s) = Σₐ π(a|s) Qπ(s,a)**.

Nếu biết Q, có thể cải thiện policy bằng cách ưu tiên hành động có Q cao, đồng thời vẫn duy trì exploration khi cần.

## 3. Monte Carlo learning

### 3.1. Ý tưởng

Monte Carlo ước lượng giá trị bằng cách quan sát các episode hoàn chỉnh. Với mỗi lần một trạng thái xuất hiện, thuật toán ghi nhận return từ thời điểm đó đến cuối episode. Giá trị được cập nhật từ các return đã quan sát.

MC không cần biết xác suất chuyển trạng thái P hoặc hàm reward đầy đủ. Nó chỉ cần các episode được tạo theo policy đang đánh giá và phần thưởng quan sát được.

Điểm quan trọng: MC thường phải đợi episode kết thúc mới biết đầy đủ return Gₜ. Vì vậy, MC chuẩn phù hợp tự nhiên với bài toán episodic.

### 3.2. Ước lượng giá trị bằng trung bình mẫu

Nếu trạng thái s được quan sát trong nhiều episode, một ước lượng đơn giản:

**V(s) = (1/N(s)) Σᵢ₌₁ᴺ⁽ˢ⁾ Gᵢ(s)**.

Trong đó N(s) là số return đã ghi nhận cho trạng thái s.

Khi số mẫu tăng, trung bình return có thể hội tụ về giá trị kỳ vọng dưới policy nếu các điều kiện lấy mẫu phù hợp.

### 3.3. Incremental update

Không cần lưu tất cả return. Có thể cập nhật trung bình trực tuyến:

**V(s) ← V(s) + (1/N(s))[Gₜ − V(s)]**.

Hoặc dùng learning rate cố định α:

**V(s) ← V(s) + α[Gₜ − V(s)]**.

- Dùng 1/N(s) tạo trung bình mẫu.
- Dùng α cố định giúp thích nghi khi phân phối thay đổi, nhưng giá trị có thể dao động và không còn là trung bình mẫu chính xác.

### 3.4. First-Visit Monte Carlo

First-Visit MC chỉ cập nhật một trạng thái tại lần xuất hiện đầu tiên của nó trong mỗi episode.

Quy trình:
1. Thu thập episode hoàn chỉnh.
2. Tính return Gₜ cho từng thời điểm, đi ngược từ cuối episode.
3. Duyệt episode từ đầu.
4. Với mỗi trạng thái chỉ gặp lần đầu trong episode, cập nhật V(s) bằng return tại lần đó.

Ưu điểm:
- Mỗi episode đóng góp tối đa một return cho mỗi trạng thái.
- Dễ giải thích và phù hợp với cách trình bày MC cổ điển.

### 3.5. Every-Visit Monte Carlo

Every-Visit MC cập nhật tại mọi lần xuất hiện của trạng thái trong episode.

Nếu một trạng thái xuất hiện nhiều lần trong cùng episode, mỗi lần có thể có return khác nhau vì phần thưởng tương lai còn lại khác nhau.

Ưu điểm:
- Tận dụng tất cả lần quan sát.
- Có thể thu thập nhiều mẫu cập nhật hơn.

First-Visit và Every-Visit đều có thể hội tụ về Vπ(s) trong thiết lập tabular với các điều kiện thích hợp; chúng khác nhau về cách sử dụng các return trong mỗi episode và đặc tính phương sai hữu hạn mẫu.

### 3.6. Ví dụ tính return

Một episode có phần thưởng:

**R₁=0, R₂=1, R₃=2**, với γ=0,9.

Return:
- G₂ = 2.
- G₁ = 1 + 0,9×2 = **2,8**.
- G₀ = 0 + 0,9×1 + 0,9²×2 = **2,52**.

Nếu V(S₀)=2,0 và α=0,1:

**V(S₀) ← 2,0 + 0,1(2,52−2,0) = 2,052**.

MC dùng return đã quan sát đến cuối episode làm mục tiêu cập nhật.

### 3.7. MC prediction

MC prediction đánh giá một policy cố định π:
- Thu thập episode bằng cách hành động theo π.
- Tính return cho mỗi lần xuất hiện trạng thái.
- Cập nhật Vπ(s) hoặc Qπ(s,a).
- Lặp lại qua nhiều episode.

Nếu mục tiêu là đánh giá policy, không thay đổi policy giữa các episode. Nếu vừa đánh giá vừa cải thiện policy, đó là MC control hoặc generalized policy iteration.

## 4. Monte Carlo control

### 4.1. Từ đánh giá đến cải thiện policy

MC control học Q(s,a) rồi cải thiện policy bằng cách ưu tiên hành động có giá trị cao.

Một vòng generalized policy iteration:
1. Dùng policy hiện tại tạo episode.
2. Cập nhật Q từ return.
3. Cải thiện policy theo Q.
4. Duy trì exploration để tiếp tục thử các hành động.
5. Lặp lại.

### 4.2. Epsilon-soft policy

Nếu luôn chọn hành động có Q lớn nhất, thuật toán có thể ngừng khám phá quá sớm. Epsilon-greedy chọn:
- Hành động greedy với xác suất 1−ε.
- Một hành động ngẫu nhiên với xác suất ε.

Với |A| hành động, một cách triển khai là chọn đều trong tất cả hành động khi exploration; khi exploitation, chọn một trong các hành động có Q lớn nhất. Cách phân bổ xác suất chính xác cần nhất quán khi tính xác suất policy.

Epsilon-soft policy bảo đảm mỗi hành động có xác suất dương nếu ε>0, hỗ trợ khám phá và có ích cho một số thiết lập on-policy MC control.

### 4.3. First-Visit MC control

Có thể lưu các cặp (Sₜ,Aₜ) trong episode và cập nhật Q từ return tại lần xuất hiện đầu tiên của mỗi cặp.

**Q(Sₜ,Aₜ) ← Q(Sₜ,Aₜ) + α[Gₜ − Q(Sₜ,Aₜ)]**.

Sau episode, policy được cải thiện theo Q nhưng vẫn giữ tính epsilon-soft.

### 4.4. Exploring starts

Một giả định kinh điển của MC control là exploring starts: mọi cặp trạng thái-hành động có xác suất dương được chọn làm điểm bắt đầu episode.

Trong nhiều ứng dụng, ta không thể tùy ý khởi tạo môi trường tại mọi cặp (s,a). Khi đó có thể dùng epsilon-soft policies hoặc cơ chế exploration khác thay cho exploring starts.

### 4.5. Khi MC control gặp khó khăn

- Episode dài làm thời gian chờ cập nhật lớn.
- Return có phương sai cao.
- Một số trạng thái hiếm xuất hiện khiến cần nhiều episode.
- Policy thay đổi có thể làm phân phối return thay đổi.
- Episode không kết thúc hoặc có time limit cần cách xử lý rõ ràng.

MC hữu ích khi episode hoàn chỉnh có thể thu thập và return là tín hiệu phù hợp; nhưng nó không tận dụng được bootstrap để cập nhật sớm.

## 5. Off-policy Monte Carlo và importance sampling

### 5.1. On-policy và off-policy

**On-policy:** policy tạo dữ liệu cũng là policy đang được đánh giá hoặc cải thiện.

**Off-policy:** policy dùng để thu thập dữ liệu (behavior policy b) khác policy mục tiêu (target policy π).

Ví dụ:
- Robot dùng policy b có exploration mạnh để thử nhiều hành động.
- Nhóm nghiên cứu muốn đánh giá một policy π ít khám phá hơn bằng dữ liệu đã thu thập.

### 5.2. Importance sampling

Để dùng episode sinh bởi b nhằm ước lượng return dưới π, mỗi trajectory được gán trọng số likelihood ratio:

**ρₜ:ₜ₊ₙ₋₁ = Πₖ₌ₜᵗ⁺ⁿ⁻¹ [π(Aₖ|Sₖ) / b(Aₖ|Sₖ)]**.

Với episode hoàn chỉnh đến T:

**ρₜ:ₜ₋₁ = Πₖ₌ₜᵀ⁻¹ [π(Aₖ|Sₖ) / b(Aₖ|Sₖ)]**.

Trọng số điều chỉnh việc trajectory được behavior policy tạo ra có xác suất khác với target policy.

Điều kiện quan trọng: mọi hành động có thể được target policy chọn phải có xác suất dương dưới behavior policy. Nếu b(a|s)=0 trong khi π(a|s)>0, không thể ước lượng phần đó từ dữ liệu behavior hiện có.

### 5.3. Ordinary importance sampling

Ước lượng ordinary IS dùng trung bình có trọng số:

**Vπ(s) ≈ [Σᵢ ρᵢGᵢ] / N**.

Ước lượng này không chệch trong điều kiện hỗ trợ phù hợp, nhưng phương sai có thể rất lớn vì tích nhiều tỷ số xác suất.

### 5.4. Weighted importance sampling

Weighted IS chuẩn hóa theo tổng trọng số:

**Vπ(s) ≈ [Σᵢ ρᵢGᵢ] / [Σᵢ ρᵢ]**.

Weighted IS thường có phương sai thấp hơn trong thực tế và hội tụ tốt dưới điều kiện phù hợp, nhưng có thể có bias hữu hạn mẫu.

### 5.5. Vì sao trọng số có thể bùng nổ?

Nếu trajectory dài, nhiều tỷ số π/b được nhân với nhau. Một vài hành động hiếm có thể tạo trọng số rất lớn, khiến một episode chi phối ước lượng.

Có thể theo dõi effective sample size:

**ESS = (Σᵢ wᵢ)² / Σᵢ wᵢ²**.

ESS nhỏ cho thấy dù có nhiều episode, chỉ một số ít có trọng số hiệu dụng lớn. Có thể cân nhắc clipping hoặc self-normalized weights, nhưng các biện pháp này thay đổi tính chất thống kê và cần đánh giá sai lệch.

### 5.6. Off-policy MC control

Một thiết lập thường gặp:
- Behavior policy b giữ exploration.
- Target policy π được cải thiện theo Q.
- Importance sampling điều chỉnh return thu thập từ b để đánh giá π.

Với target policy tất định greedy, nếu một hành động trong trajectory không trùng hành động greedy của π tại trạng thái tương ứng, trọng số tích lũy có thể trở về 0. Đây là lý do off-policy MC có thể có phương sai lớn hoặc sử dụng rất ít episode hiệu dụng.

## 6. Temporal-difference learning

### 6.1. Ý tưởng bootstrapping

TD cập nhật ước lượng giá trị ngay sau một chuyển trạng thái, không cần chờ episode kết thúc.

Với chuyển trạng thái:

**Sₜ → Aₜ → Rₜ₊₁ → Sₜ₊₁**

TD(0) dùng mục tiêu một bước:

**Targetₜ = Rₜ₊₁ + γV(Sₜ₊₁)**

Nếu Sₜ₊₁ là terminal, không bootstrap từ trạng thái terminal:

**Targetₜ = Rₜ₊₁**.

### 6.2. TD error

TD error:

**δₜ = Rₜ₊₁ + γV(Sₜ₊₁) − V(Sₜ)**

với trạng thái kế tiếp không terminal.

Cập nhật:

**V(Sₜ) ← V(Sₜ) + αδₜ**.

TD error đo chênh lệch giữa mục tiêu một bước và giá trị hiện tại. Nếu δ dương, quan sát mới tốt hơn dự đoán; nếu âm, quan sát mới kém hơn dự đoán.

### 6.3. Ví dụ TD(0)

Giả sử:
- V(Sₜ)=4.
- Rₜ₊₁=1.
- V(Sₜ₊₁)=5.
- γ=0,9.
- α=0,1.

Target:

**1 + 0,9×5 = 5,5**.

TD error:

**δ = 5,5−4 = 1,5**.

Giá trị mới:

**V(Sₜ) = 4 + 0,1×1,5 = 4,15**.

Mô hình chỉ cần một bước chuyển trạng thái và ước lượng hiện tại của trạng thái kế tiếp.

### 6.4. TD prediction

TD prediction đánh giá một policy π:
1. Khởi tạo V.
2. Tạo tương tác theo π.
3. Sau mỗi transition, tính TD target.
4. Cập nhật V(Sₜ).
5. Tiếp tục cho đến khi đủ dữ liệu hoặc hội tụ theo tiêu chí.

TD có thể cập nhật online từng bước, kể cả trong môi trường continuing không có episode kết thúc tự nhiên, nếu bài toán và thuật toán được định nghĩa phù hợp.

### 6.5. Bootstrapping

Bootstrapping nghĩa là dùng một ước lượng hiện tại làm một phần mục tiêu học.

TD(0) dùng V(Sₜ₊₁) để ước lượng phần return còn lại. Mục tiêu không phải toàn bộ return quan sát được, vì vậy nó phụ thuộc vào chất lượng của ước lượng đang có.

Bootstrapping giúp cập nhật sớm và thường giảm phương sai mục tiêu so với full return, nhưng tạo ra bias khi giá trị bootstrap chưa chính xác.

## 7. TD control: SARSA và Q-learning

### 7.1. SARSA

SARSA là thuật toán TD control on-policy. Tên gọi đến từ bộ năm phần tử:

**(Sₜ, Aₜ, Rₜ₊₁, Sₜ₊₁, Aₜ₊₁)**.

Cập nhật:

**Q(Sₜ,Aₜ) ← Q(Sₜ,Aₜ) + α[Rₜ₊₁ + γQ(Sₜ₊₁,Aₜ₊₁) − Q(Sₜ,Aₜ)]**.

Nếu transition kết thúc ở terminal, target chỉ là Rₜ₊₁.

SARSA dùng hành động Aₜ₊₁ thực sự được policy tiếp tục chọn. Vì vậy, nếu policy là epsilon-greedy, giá trị Q học phản ánh cả tác động của exploration.

### 7.2. Q-learning

Q-learning là TD control off-policy. Target dùng hành động tốt nhất ở trạng thái kế tiếp:

**Q(Sₜ,Aₜ) ← Q(Sₜ,Aₜ) + α[Rₜ₊₁ + γ maxₐ Q(Sₜ₊₁,a) − Q(Sₜ,Aₜ)]**.

Nếu transition terminal, target chỉ là reward.

Behavior policy có thể epsilon-greedy để khám phá, trong khi target tương ứng policy greedy theo Q. Vì vậy Q-learning học giá trị policy greedy mục tiêu dù dữ liệu được tạo ra bởi một policy có exploration.

### 7.3. Expected SARSA

Expected SARSA dùng kỳ vọng Q theo policy tại trạng thái kế tiếp:

**Target = Rₜ₊₁ + γΣₐ π(a|Sₜ₊₁)Q(Sₜ₊₁,a)**.

Nó không lấy một hành động kế tiếp cụ thể như SARSA và cũng không nhất thiết lấy max như Q-learning. Expected SARSA có thể giảm nhiễu do hành động kế tiếp được lấy ngẫu nhiên.

### 7.4. So sánh SARSA và Q-learning

| Đặc điểm | SARSA | Q-learning |
| --- | --- | --- |
| Loại | On-policy TD control | Off-policy TD control |
| Target | Q của hành động tiếp theo được chọn | Max Q ở trạng thái tiếp theo |
| Phản ánh exploration của behavior | Có | Không trực tiếp trong target greedy |
| Cập nhật | Sau khi biết Aₜ₊₁ | Không cần Aₜ₊₁ |
| Điểm cần chú ý | Policy và cách chọn Aₜ₊₁ | Overestimation do max và lệch phân phối behavior/target |

Không có thuật toán luôn tốt hơn. Kết quả phụ thuộc reward, exploration, cấu trúc môi trường, learning rate và cách triển khai.

### 7.5. Ví dụ trực giác: đường đi an toàn

Một robot có thể đi qua lối ngắn gần vùng nguy hiểm hoặc lối dài an toàn hơn.

- SARSA học từ hành động tiếp theo mà policy epsilon-greedy thực sự chọn, nên có thể phản ánh rủi ro do exploration.
- Q-learning dùng max Q ở bước kế tiếp, giả định target tiếp tục chọn hành động tốt nhất; nó có thể học policy greedy khác với behavior đang tạo dữ liệu.

Đây là trực giác minh họa. Hành vi cụ thể phụ thuộc reward và xác suất exploration.

## 8. So sánh Monte Carlo và TD

### 8.1. Khác biệt cốt lõi

| Tiêu chí | Monte Carlo | Temporal Difference |
| --- | --- | --- |
| Mục tiêu cập nhật | Full return Gₜ | Reward + bootstrap value |
| Thời điểm cập nhật | Sau episode hoàn chỉnh | Sau mỗi bước hoặc n-step |
| Bootstrapping | Không trong MC chuẩn | Có |
| Dùng episode chưa kết thúc | Không trực tiếp với full-return MC | Có thể cập nhật |
| Phương sai mục tiêu | Thường cao hơn | Thường thấp hơn |
| Bias mục tiêu | Return mẫu là mục tiêu không bootstrap | Có bias từ giá trị bootstrap |
| Môi trường continuing | Cần biến thể/truncation rõ ràng | Tự nhiên hơn với TD |
| Phụ thuộc policy dữ liệu | On/off-policy với IS | On/off-policy tùy thuật toán |

### 8.2. Bias-variance trade-off

MC dùng return thực tế của episode, nên với policy cố định và episode đầy đủ, return là mẫu từ phân phối return mục tiêu. Mục tiêu cập nhật không phụ thuộc vào V ước lượng ở trạng thái tương lai, do đó không có bootstrap bias.

Tuy nhiên, return có thể biến động lớn do nhiều phần thưởng tương lai và transition ngẫu nhiên. MC thường có variance cao.

TD dùng ước lượng V(Sₜ₊₁) thay cho toàn bộ phần còn lại. Điều này giảm độ dài phần ngẫu nhiên được cộng trực tiếp vào target, nhưng nếu V(Sₜ₊₁) sai thì target cũng sai theo. TD có thể có bias nhưng thường giảm variance.

### 8.3. Khi nào chọn MC?

MC có thể phù hợp khi:
- Môi trường có episode rõ ràng và độ dài hữu hạn.
- Có thể thu thập episode hoàn chỉnh.
- Muốn dùng return thực tế để đánh giá policy.
- Bootstrapping từ value function chưa đáng tin.
- Dữ liệu được lưu thành các trajectory hoàn chỉnh.

### 8.4. Khi nào chọn TD?

TD có thể phù hợp khi:
- Muốn cập nhật ngay sau mỗi transition.
- Episode dài hoặc không có terminal tự nhiên.
- Cần học online.
- Muốn dùng bootstrapping để truyền tín hiệu reward sớm.
- Có thể duy trì value estimate ổn định.

### 8.5. Không nên so sánh chỉ bằng số episode

Hai thuật toán có thể dùng số episode bằng nhau nhưng số transition khác nhau. Nên báo:
- Tổng số environment steps.
- Tổng số episode.
- Số lần cập nhật.
- Wall-clock training time.
- Số lần gọi oracle/environment.
- Return trung bình và độ lệch.
- Tỷ lệ thành công hoặc vi phạm constraint.

## 9. n-step TD và TD(λ)

### 9.1. n-step return

TD(0) dùng một bước reward rồi bootstrap. MC dùng toàn bộ phần thưởng đến cuối episode. n-step TD nằm giữa hai cách:

**Gₜ:ₜ₊ₙ = Rₜ₊₁ + γRₜ₊₂ + … + γⁿ⁻¹Rₜ₊ₙ + γⁿV(Sₜ₊ₙ)**

nếu chưa gặp terminal trước n bước.

Nếu episode kết thúc trước n, return dừng ở terminal và không bootstrap từ trạng thái terminal.

- n=1: TD(0).
- n lớn hơn: dùng nhiều reward quan sát trực tiếp hơn.
- n kéo dài đến cuối episode: MC return.

n-step cho phép điều chỉnh trade-off giữa bootstrap và phần thưởng quan sát.

### 9.2. TD(λ)

TD(λ) kết hợp nhiều n-step returns bằng trọng số phụ thuộc λ. Một cách nhìn khác là eligibility traces, ghi lại mức độ các trạng thái trước đó đủ điều kiện nhận credit từ TD error hiện tại.

- λ=0: tương ứng TD(0).
- λ tiến gần 1: trong thiết lập episodic, update tiến gần cách dùng return dài kiểu MC.
- Giá trị trung gian: kết hợp thông tin reward gần và xa.

### 9.3. Eligibility traces

Eligibility trace eₜ(s) theo dõi mức độ trạng thái s gần đây được kích hoạt:

**eₜ(s) = γλeₜ₋₁(s) + I(Sₜ=s)**

với accumulating traces trong tabular setting.

Sau khi có TD error δₜ, có thể cập nhật nhiều trạng thái:

**V(s) ← V(s) + αδₜeₜ(s)**.

Nhờ đó một reward mới có thể cập nhật cả các trạng thái đã đi qua gần đây, thay vì chỉ trạng thái hiện tại.

### 9.4. Khi nào dùng n-step hoặc TD(λ)?

- Reward đến chậm nhưng vẫn muốn cập nhật trước khi episode kết thúc.
- TD(0) truyền tín hiệu quá chậm qua nhiều bước.
- MC có variance cao.
- Cần một cơ chế kết hợp bootstrap với nhiều reward quan sát.

Việc chọn n hoặc λ cần được đánh giá trên validation environment hoặc nhiều seed, không có một giá trị tối ưu chung.

## 10. On-policy và off-policy trong MC/TD

### 10.1. Phân biệt theo dữ liệu và mục tiêu

On-policy dùng policy tạo dữ liệu để đánh giá/cải thiện chính policy đó. Off-policy tách behavior policy và target policy.

| Thuật toán | Phân loại phổ biến |
| --- | --- |
| On-policy MC prediction | On-policy |
| Off-policy MC với importance sampling | Off-policy |
| SARSA | On-policy |
| Q-learning | Off-policy |
| Expected SARSA | Phụ thuộc policy dùng trong kỳ vọng; thường có thể dùng on-policy hoặc target policy được chỉ định |

### 10.2. Behavior policy và target policy

Behavior policy b quyết định dữ liệu được thu thập. Target policy π là policy mà thuật toán muốn đánh giá hoặc tối ưu.

Trong Q-learning:
- Behavior có thể epsilon-greedy để khám phá.
- Target dùng greedy max Q.
- Không cần importance sampling trong update Q-learning tabular chuẩn, vì update được xây dựng trực tiếp với Bellman optimality target.

Trong off-policy MC evaluation, dữ liệu behavior cần được điều chỉnh bằng importance sampling để ước lượng return của target policy.

### 10.3. Coverage và support

Một behavior policy cần có xác suất dương cho mọi hành động mà target policy có thể chọn tại các trạng thái liên quan. Nếu behavior không bao giờ chọn một hành động, dữ liệu không cung cấp thông tin để ước lượng target có hành động đó.

Đây là điều kiện support/coverage quan trọng của off-policy evaluation.

## 11. Terminal state, truncation và continuing tasks

### 11.1. Terminal thật

Terminal state là trạng thái kết thúc MDP. Sau khi đến terminal:
- Không có reward tương lai trong episode.
- Không bootstrap từ V(terminal).
- TD target cho transition cuối là reward cuối cùng.
- MC return dừng tại terminal.

### 11.2. Time-limit truncation

Một môi trường có thể cắt episode sau một số bước vì giới hạn thời gian hoặc tính toán. Điều này không nhất thiết có nghĩa MDP đã kết thúc.

Nếu truncation chỉ là giới hạn bên ngoài và trạng thái cuối vẫn có thể tiếp tục:
- Với TD, có thể bootstrap từ observation cuối.
- Với MC, full return chưa được quan sát; có thể tiếp tục rollout hoặc dùng bootstrap tail trong một phương pháp lai/n-step.
- Không tự động coi truncated là terminal thật nếu mục tiêu là continuing task.

Nếu horizon hữu hạn là một phần định nghĩa bài toán, việc hết horizon có thể được mô hình hóa như terminal; cần nhất quán trong state, reward và evaluation.

### 11.3. Gymnasium terminated và truncated

Gymnasium trả về hai cờ:
- terminated: episode kết thúc theo điều kiện terminal của task.
- truncated: episode bị dừng do điều kiện bên ngoài, ví dụ time limit.

Khi viết TD target:
- Nếu terminated=True, không bootstrap.
- Nếu terminated=False và truncated=True, thường bootstrap từ final observation nếu đây là time-limit truncation của một continuing task.
- Nếu task được định nghĩa hữu hạn và truncation chính là terminal của task, không bootstrap.

Cần biết chính sách wrapper và cách môi trường định nghĩa horizon; không gộp hai cờ thành một biến done rồi mặc định mọi trường hợp đều terminal.

## 12. Điều kiện hội tụ và giới hạn thực tế

### 12.1. Tabular prediction

Trong MDP hữu hạn, policy cố định, dữ liệu đủ bao phủ và learning rate phù hợp, MC sample averages có thể hội tụ về giá trị policy. TD(0) tabular với điều kiện stochastic approximation phù hợp cũng có thể hội tụ.

Các điều kiện thường liên quan:
- Trạng thái/hành động quan trọng được thăm đủ nhiều.
- Phần thưởng có moment hữu hạn.
- Learning rate giảm phù hợp, ví dụ tổng α vô hạn và tổng α² hữu hạn trong thiết lập cổ điển.
- Policy và môi trường đáp ứng giả định của thuật toán.

Không nên hiểu “MC/TD luôn hội tụ” mà bỏ qua exploration, learning rate, trạng thái không được thăm hoặc thay đổi môi trường.

### 12.2. Function approximation

Khi trạng thái rất lớn hoặc liên tục, không thể lưu bảng V(s)/Q(s,a). Có thể dùng:
- Linear function approximation.
- Neural networks.
- Feature embeddings.
- Tile coding hoặc state aggregation.

Ví dụ với V(s;w), TD update theo gradient semi-gradient:

**w ← w + αδₜ∇w V(Sₜ;w)**.

Khi dùng function approximation, đảm bảo hội tụ phụ thuộc kiến trúc, dữ liệu và thuật toán. Không thể suy rộng bảo đảm tabular một cách máy móc.

### 12.3. Deadly triad

Sự kết hợp của:
1. Function approximation.
2. Bootstrapping.
3. Off-policy learning.

có thể gây bất ổn hoặc divergence trong một số thiết lập. Đây thường được gọi là deadly triad.

Cần dùng thuật toán ổn định phù hợp, replay/target networks hoặc phương pháp gradient-based có bảo đảm trong setting tương ứng; chỉ thêm neural network vào Q-learning tabular không tự động tạo ra một hệ thống ổn định.

### 12.4. Reward design

MC và TD tối ưu theo reward được định nghĩa. Nếu reward không phản ánh đúng mục tiêu, thuật toán có thể học hành vi không mong muốn dù return tăng.

Cần kiểm tra:
- Reward shaping có làm thay đổi mục tiêu tối ưu không.
- Có reward hacking không.
- Phần thưởng có thang đo ổn định không.
- Phạt an toàn có đủ mạnh và đúng vị trí không.
- Metric đánh giá độc lập có phản ánh mục tiêu thật không.

## 13. Python: First-Visit Monte Carlo prediction

Ví dụ dùng episode đã thu thập. Mỗi episode là danh sách các cặp (state, reward nhận sau state đó). Episode kết thúc sau phần thưởng cuối cùng.

~~~python
import numpy as np


def first_visit_mc_prediction(
    episodes,
    n_states,
    gamma=0.99,
    alpha=None,
):
    values = np.zeros(n_states, dtype=float)
    returns_sum = np.zeros(n_states, dtype=float)
    returns_count = np.zeros(n_states, dtype=int)

    for episode in episodes:
        returns = np.zeros(len(episode), dtype=float)
        G = 0.0

        # Tính return từ cuối episode về đầu.
        for t in reversed(range(len(episode))):
            state, reward = episode[t]
            G = reward + gamma * G
            returns[t] = G

        visited = set()

        # Duyệt xuôi để chỉ cập nhật lần xuất hiện đầu tiên.
        for t, (state, _) in enumerate(episode):
            if state in visited:
                continue

            visited.add(state)
            returns_count[state] += 1
            returns_sum[state] += returns[t]

            if alpha is None:
                values[state] = (
                    returns_sum[state] / returns_count[state]
                )
            else:
                values[state] += alpha * (
                    returns[t] - values[state]
                )

    return values, returns_count


episodes = [
    [(0, 0.0), (1, 1.0), (2, 2.0)],
    [(0, 1.0), (1, 0.0), (2, 3.0)],
    [(1, 1.0), (2, 1.0)],
]

values, counts = first_visit_mc_prediction(
    episodes,
    n_states=3,
    gamma=0.9,
)

print("Values:", values)
print("Visit counts:", counts)
~~~

### 13.1. Đọc ví dụ

- Return được tính ngược từ cuối episode.
- Duyệt episode xuôi để chỉ dùng lần xuất hiện đầu tiên của mỗi state.
- alpha=None dùng trung bình mẫu.
- Nếu alpha là hằng số, cập nhật incremental với learning rate cố định.
- Hàm giả định episode đã kết thúc thật và mỗi cặp lưu reward sau state tương ứng.
- Nếu dữ liệu bị cắt do time limit trong continuing task, cần thêm bootstrap tail hoặc thu thập đủ episode trước khi dùng full-return MC.

## 14. Python: TD(0) prediction

Ví dụ sau dùng các transition đã thu thập. Mỗi transition có dạng (state, reward, next_state, terminated).

~~~python
import numpy as np


def td0_prediction(
    episodes,
    n_states,
    alpha=0.1,
    gamma=0.99,
):
    values = np.zeros(n_states, dtype=float)

    for episode in episodes:
        for state, reward, next_state, terminated in episode:
            if terminated:
                target = reward
            else:
                target = reward + gamma * values[next_state]

            td_error = target - values[state]
            values[state] += alpha * td_error

    return values


transitions = [
    [
        (0, 0.0, 1, False),
        (1, 1.0, 2, False),
        (2, 2.0, 0, True),
    ],
    [
        (0, 1.0, 1, False),
        (1, 0.0, 2, False),
        (2, 3.0, 0, True),
    ],
]

values = td0_prediction(
    transitions,
    n_states=3,
    alpha=0.1,
    gamma=0.9,
)

print("TD(0) values:", values)
~~~

### 14.1. Đọc ví dụ

- Mỗi transition được cập nhật ngay, không đợi episode kết thúc.
- Terminal transition chỉ dùng reward.
- Non-terminal transition bootstrap từ giá trị trạng thái kế tiếp.
- Kết quả phụ thuộc thứ tự dữ liệu, learning rate và số lượt cập nhật.
- Ví dụ dùng bảng giá trị nên chỉ phù hợp khi state có thể ánh xạ thành chỉ số rời rạc.

## 15. Python: Monte Carlo control update cho Q-table

Đoạn code dưới đây thực hiện cập nhật First-Visit MC cho các cặp (state, action) trong một episode. Policy epsilon-greedy được tạo từ Q ở vòng tương tác tiếp theo.

~~~python
import numpy as np


def first_visit_mc_control_update(
    Q,
    episode,
    gamma=0.99,
    alpha=0.1,
):
    # episode gồm các bộ (state, action, reward).
    returns = np.zeros(len(episode), dtype=float)
    G = 0.0

    for t in reversed(range(len(episode))):
        state, action, reward = episode[t]
        G = reward + gamma * G
        returns[t] = G

    visited_pairs = set()

    for t, (state, action, _) in enumerate(episode):
        pair = (state, action)

        if pair in visited_pairs:
            continue

        visited_pairs.add(pair)
        Q[state, action] += alpha * (
            returns[t] - Q[state, action]
        )

    return Q


def epsilon_greedy_action(Q, state, epsilon, rng):
    n_actions = Q.shape[1]

    if rng.random() < epsilon:
        return int(rng.integers(n_actions))

    best_actions = np.flatnonzero(
        Q[state] == np.max(Q[state])
    )

    return int(rng.choice(best_actions))
~~~

Cập nhật MC chỉ chạy sau khi episode hoàn chỉnh. Để có MC control đầy đủ, cần lặp: sinh episode theo epsilon-greedy policy từ Q, gọi hàm cập nhật, rồi tiếp tục episode kế tiếp với Q mới.

## 16. Python: Q-learning với Gymnasium

Ví dụ sau minh họa tabular Q-learning trên FrozenLake. Môi trường được cấu hình rời rạc để bảng Q có thể lưu trực tiếp theo state và action.

~~~python
import numpy as np
import gymnasium as gym


env = gym.make(
    "FrozenLake-v1",
    is_slippery=False,
)

rng = np.random.default_rng(42)

n_states = env.observation_space.n
n_actions = env.action_space.n

Q = np.zeros((n_states, n_actions), dtype=float)

alpha = 0.1
gamma = 0.99
epsilon = 0.2
n_episodes = 5000

for episode in range(n_episodes):
    state, info = env.reset(
        seed=42 if episode == 0 else None
    )

    terminated = False
    truncated = False

    while not (terminated or truncated):
        if rng.random() < epsilon:
            action = int(rng.integers(n_actions))
        else:
            best_actions = np.flatnonzero(
                Q[state] == np.max(Q[state])
            )
            action = int(rng.choice(best_actions))

        next_state, reward, terminated, truncated, info = env.step(
            action
        )

        # Terminal thật thì không bootstrap.
        # Nếu chỉ bị time-limit truncation, bootstrap từ final observation.
        target = reward
        if not terminated:
            target += gamma * np.max(Q[next_state])

        td_error = target - Q[state, action]
        Q[state, action] += alpha * td_error

        state = next_state

env.close()
~~~

### 16.1. Đọc ví dụ và giới hạn

- Q được lưu dưới dạng bảng với một hàng cho mỗi state và một cột cho mỗi action.
- Behavior policy epsilon-greedy tạo exploration.
- Target Q-learning dùng max Q ở trạng thái kế tiếp.
- Khi terminated=True, target không bootstrap.
- Khi truncated=True nhưng terminated=False, ví dụ bootstrap từ final observation vì giả định đây là time limit bên ngoài, không phải terminal của MDP.
- Nếu horizon là một phần định nghĩa task, cần xử lý hết horizon như terminal và không bootstrap.
- Ví dụ không giảm epsilon và không tuning hyperparameter; trong thí nghiệm thực cần validation qua nhiều seed và theo dõi return.

## 17. Đánh giá và so sánh MC với TD

### 17.1. Prediction: biết giá trị đúng trong môi trường nhỏ

Với một MDP nhỏ có transition/reward đã biết, có thể giải Bellman equation để tính Vπ chính xác. Sau đó so sánh:
- RMSE của V ước lượng so với Vπ.
- Sai số theo số episode hoặc số transition.
- Độ dao động qua nhiều seed.
- Thời gian cần để đạt sai số mục tiêu.

Đây là cách đánh giá tốt để nghiên cứu đặc tính MC/TD trong môi trường kiểm soát.

### 17.2. Control: đo chất lượng policy

Trong bài toán control thực tế, không phải lúc nào cũng biết Q* hoặc V* chính xác. Có thể đánh giá:
- Return trung bình trên nhiều episode độc lập.
- Tỷ lệ thành công.
- Chi phí, thời gian hoàn thành.
- Tỷ lệ vi phạm constraint hoặc lỗi an toàn.
- Độ ổn định qua random seeds.
- Số environment steps cần để đạt mức hiệu năng.

Không dùng reward của episode huấn luyện làm metric duy nhất vì policy đang exploration và dữ liệu được dùng để học.

### 17.3. Learning curve

Vẽ hiệu năng theo:
- Số environment steps.
- Số episode.
- Số lần cập nhật.
- Wall-clock time.

MC có thể cần chờ episode kết thúc mới cập nhật; TD có thể cải thiện dần sau từng bước. So sánh theo số episode đơn thuần có thể không công bằng nếu độ dài episode khác nhau.

### 17.4. Cùng điều kiện thí nghiệm

Để so sánh công bằng:
- Cùng môi trường và reward.
- Cùng tập seed hoặc tập khởi tạo.
- Cùng ngân sách environment interactions.
- Cùng preprocessing/state representation.
- Cùng tiêu chí dừng.
- Báo trung bình và độ phân tán qua nhiều lần chạy.
- Giữ evaluation policy riêng, không exploration nếu mục tiêu đo policy đã học.

### 17.5. Confidence interval

Return giữa các episode có thể biến động mạnh. Có thể báo mean và confidence interval qua nhiều seeds hoặc bootstrap theo episode/seed phù hợp.

Nếu nhiều episode liên tiếp có phụ thuộc do cùng policy và môi trường, không nên giả định mọi episode là quan sát độc lập mà không kiểm tra.

## 18. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Nhầm reward một bước với return | Tính sai MC target | Cộng toàn bộ reward tương lai có chiết khấu |
| Cập nhật MC trước khi episode kết thúc | Return chưa đầy đủ | Chờ terminal hoặc dùng phương pháp bootstrap lai được định nghĩa rõ |
| Dùng every-visit nhưng gọi là first-visit | Đếm nhiều lần một state trong episode | Duyệt từ đầu và kiểm tra visited set |
| Không duy trì exploration | Một số state-action không được thăm | Epsilon-soft hoặc chiến lược exploration khác |
| Dùng xác suất behavior sai trong IS | Ước lượng off-policy lệch | Lưu đúng π(a|s) và b(a|s) |
| Importance weights bùng nổ | Phương sai lớn, ESS thấp | Theo dõi ESS, cân nhắc weighted IS hoặc clipping có đánh giá |
| TD bootstrap từ terminal | Giá trị bị cộng thêm tương lai không tồn tại | Terminal target chỉ là reward |
| Gộp terminated và truncated | Xử lý sai time limit | Phân biệt terminal MDP và external truncation |
| Nhầm SARSA với Q-learning | Dùng sai target | SARSA dùng Q(s′,a′), Q-learning dùng max Q(s′,·) |
| Chỉ so sánh theo số episode | Ngân sách tương tác có thể khác | Báo environment steps và wall-clock |
| Chỉ xem reward train | Exploration làm méo đánh giá | Đánh giá policy trên episode riêng |
| Learning rate quá lớn | Giá trị dao động hoặc phân kỳ | Tune α, theo dõi TD error và learning curve |
| Learning rate quá nhỏ | Học chậm | Kiểm tra tốc độ hội tụ theo ngân sách |
| Trạng thái không được thăm | Giá trị không có dữ liệu cập nhật | Cải thiện exploration và coverage |
| Áp dụng tabular lên state liên tục | Bảng quá lớn hoặc không thể lập chỉ số | Function approximation/representation |
| Kết hợp off-policy, bootstrap và function approximation thiếu ổn định | Có thể divergence | Chọn thuật toán có điều kiện ổn định phù hợp |
| Reward không phản ánh mục tiêu | Policy tối ưu sai hành vi | Kiểm tra reward design và metric độc lập |

## 19. Quy trình thực hành

1. **Mô hình hóa MDP:** xác định state, action, transition, reward và terminal condition.
2. **Chọn policy ban đầu:** xác định behavior policy và mức exploration.
3. **Xác định mục tiêu:** prediction giá trị hay control policy.
4. **Chọn phương pháp:** MC nếu dùng full episode return; TD nếu cần bootstrap cập nhật từng bước.
5. **Chọn representation:** bảng cho state rời rạc hoặc function approximation cho không gian lớn.
6. **Thiết kế dữ liệu trải nghiệm:** lưu state, action, reward, next state, terminated và truncated.
7. **Đặt hyperparameter:** γ, α, ε, n hoặc λ.
8. **Huấn luyện:** MC cập nhật sau episode; TD cập nhật từng transition hoặc n-step.
9. **Kiểm tra exploration:** bảo đảm state-action quan trọng được thăm.
10. **Đánh giá độc lập:** return, success, cost, safety và learning curve.
11. **So sánh baseline:** random policy, simple heuristic và phương pháp RL khác.
12. **Phân tích lỗi:** reward sparsity, terminal handling, state coverage, high variance và instability.
13. **Lặp qua nhiều seed:** báo trung bình, độ phân tán và ngân sách tương tác.
14. **Lưu mô hình:** policy, value/Q table, hyperparameter, environment version và training steps.
15. **Giám sát triển khai:** hiệu năng, drift, constraint violations và thay đổi phân phối trạng thái.

## 20. Bài tập tự luyện

### Bài 1 — Tính return Monte Carlo

Một episode có phần thưởng R₁=2, R₂=−1, R₃=3 và γ=0,5.

1. Tính G₂.
2. Tính G₁.
3. Tính G₀.
4. Nếu V(S₀)=1 và α=0,2, tính giá trị mới theo MC update.

### Bài 2 — First-Visit và Every-Visit

Một episode đi qua chuỗi trạng thái:

**A, B, A, C**

Return tương ứng tại từng lần xuất hiện:
- Lần A đầu: 5.
- B: 4.
- Lần A thứ hai: 2.
- C: 1.

1. First-Visit MC dùng return nào để cập nhật A?
2. Every-Visit MC dùng những return nào cho A?
3. Nếu lấy trung bình hai return của A, kết quả là bao nhiêu?
4. Vì sao hai phương pháp có thể khác nhau trên một tập episode hữu hạn?

### Bài 3 — TD(0) update

Cho:
- V(Sₜ)=3.
- Reward Rₜ₊₁=2.
- V(Sₜ₊₁)=4.
- γ=0,9.
- α=0,1.

1. Tính TD target.
2. Tính TD error.
3. Tính V mới.
4. Nếu Sₜ₊₁ là terminal, target thay đổi thế nào?

### Bài 4 — SARSA và Q-learning

Một transition có:
- R=1.
- γ=0,9.
- Q(Sₜ,Aₜ)=2.
- Q(Sₜ₊₁,Aₜ₊₁)=3.
- maxₐ Q(Sₜ₊₁,a)=5.
- α=0,2.

1. Tính target SARSA.
2. Tính target Q-learning.
3. Tính giá trị Q mới theo từng thuật toán.
4. Vì sao hai kết quả khác nhau?

### Bài 5 — Importance sampling

Một trajectory có hai hành động. Với từng hành động:
- π(A₁|S₁)=0,8; b(A₁|S₁)=0,4.
- π(A₂|S₂)=0,5; b(A₂|S₂)=0,25.

1. Tính importance ratio của trajectory.
2. Nếu return G=10, weighted contribution ρG là bao nhiêu?
3. Vì sao tích ratio có thể gây variance lớn khi episode dài?
4. Điều kiện support nào cần thỏa mãn?

### Bài 6 — n-step TD

Một chuỗi reward có:
- Rₜ₊₁=1.
- Rₜ₊₂=2.
- Rₜ₊₃=3.
- γ=0,5.
- V(Sₜ₊₃)=4.

1. Tính 3-step return nếu Sₜ₊₃ chưa terminal.
2. Tính TD(0) target nếu chỉ dùng bước đầu và V(Sₜ₊₁)=5.
3. Điều gì xảy ra nếu episode kết thúc tại bước thứ hai?
4. n-step nằm giữa MC và TD(0) như thế nào?

### Bài 7 — Terminal và truncation

Một môi trường trả về:
- terminated=False.
- truncated=True.
- reward=1.
- V(final observation)=5.
- γ=0,9.

1. TD target là bao nhiêu nếu truncation chỉ do time limit bên ngoài?
2. TD target là bao nhiêu nếu hết horizon là terminal theo định nghĩa task?
3. Vì sao không nên gộp hai cờ thành một biến done rồi luôn bỏ bootstrap?
4. MC cần xử lý thế nào nếu episode bị cắt nhưng task thực tế vẫn tiếp tục?

---

## 21. Đáp án tự đối chiếu

**Bài 1.**

- G₂ = R₃ = **3**.
- G₁ = −1 + 0,5×3 = **0,5**.
- G₀ = 2 + 0,5×(−1) + 0,5²×3 = **2,25**.
- V mới = 1 + 0,2×(2,25−1) = **1,25**.

**Bài 2.**

- First-Visit dùng return **5** tại lần A đầu tiên.
- Every-Visit dùng cả **5 và 2**.
- Trung bình = (5+2)/2 = **3,5**.
- Trên tập hữu hạn, các lần xuất hiện có return khác nhau và được lấy mẫu khác nhau; cách chọn mẫu tạo khác biệt hữu hạn mẫu dù có thể cùng hội tụ dưới điều kiện phù hợp.

**Bài 3.**

- Target = 2 + 0,9×4 = **5,6**.
- TD error = 5,6−3 = **2,6**.
- V mới = 3 + 0,1×2,6 = **3,26**.
- Nếu next state terminal, target chỉ là reward **2**, không bootstrap.

**Bài 4.**

- SARSA target = 1 + 0,9×3 = **3,7**.
- Q-learning target = 1 + 0,9×5 = **5,5**.
- SARSA Q mới = 2 + 0,2×(3,7−2) = **2,34**.
- Q-learning Q mới = 2 + 0,2×(5,5−2) = **2,70**.
- SARSA dùng hành động kế tiếp thực sự được policy chọn; Q-learning dùng giá trị hành động lớn nhất ở trạng thái kế tiếp.

**Bài 5.**

- ρ = (0,8/0,4)×(0,5/0,25) = 2×2 = **4**.
- ρG = 4×10 = **40**.
- Episode dài nhân nhiều tỷ số; các tỷ số lớn có thể tạo trọng số cực đoan và khiến một trajectory chi phối.
- Nếu π(a|s)>0 thì cần b(a|s)>0 tại trạng thái liên quan để behavior có thể tạo dữ liệu cho hành động target.

**Bài 6.**

- 3-step return = 1 + 0,5×2 + 0,5²×3 + 0,5³×4 = **3,25**.
- TD(0) target = 1 + 0,5×5 = **3,5**.
- Nếu episode kết thúc sau reward thứ hai, return dừng tại terminal: 1 + 0,5×2 = **2**, không bootstrap từ Sₜ₊₃.
- n-step dùng nhiều reward trực tiếp hơn TD(0), nhưng vẫn bootstrap nếu chưa terminal; khi n kéo dài đến cuối episode, nó trở thành MC return.

**Bài 7.**

- Nếu chỉ là time-limit truncation và task tiếp tục: target = 1 + 0,9×5 = **5,5**.
- Nếu hết horizon là terminal thật: target = **1**.
- Gộp hai cờ sẽ làm mất thông tin liệu trạng thái cuối còn giá trị tương lai hay không.
- MC cần tiếp tục rollout đến terminal thật hoặc dùng bootstrap tail/n-step hybrid đã được định nghĩa; không coi phần return chưa quan sát là bằng 0 một cách máy móc.

## 22. Ghi nhớ

- **Monte Carlo** dùng full return của episode để cập nhật giá trị sau khi episode kết thúc.
- **First-Visit MC** cập nhật lần xuất hiện đầu tiên của state/state-action trong episode; **Every-Visit MC** dùng mọi lần xuất hiện.
- **Importance sampling** cho phép off-policy MC dùng dữ liệu từ behavior policy để đánh giá target policy, nhưng trọng số có thể có variance lớn.
- **TD(0)** cập nhật sau mỗi transition bằng reward cộng giá trị bootstrap của trạng thái kế tiếp.
- **TD error** là chênh lệch giữa TD target và value hiện tại.
- **SARSA** là on-policy TD control; **Q-learning** là off-policy TD control với greedy target; **Expected SARSA** dùng kỳ vọng theo policy.
- MC không bootstrap trong dạng chuẩn; TD có bootstrap nên thường cập nhật sớm hơn và có trade-off bias-variance.
- **n-step TD** và **TD(λ)** kết hợp reward quan sát với bootstrap ở các khoảng thời gian khác nhau.
- Phải phân biệt terminal thật với time-limit truncation; chỉ bootstrap khi trạng thái cuối còn continuation value theo định nghĩa task.
- So sánh thuật toán bằng cùng ngân sách environment interactions, nhiều seed, learning curve và metric policy độc lập.

Monte Carlo và temporal-difference là hai cách học giá trị từ trải nghiệm. MC chờ return đầy đủ để cập nhật; TD dùng reward mới cùng ước lượng hiện tại để học từng bước. Lựa chọn phù hợp phụ thuộc **độ dài episode, khả năng thu thập trajectory hoàn chỉnh, mức độ bất định của return và nhu cầu cập nhật online**.
