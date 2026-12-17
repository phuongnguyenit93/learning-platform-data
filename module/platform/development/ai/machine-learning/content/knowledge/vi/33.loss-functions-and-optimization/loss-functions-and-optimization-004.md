# Gradient descent, stochastic gradient descent và mini-batch

## 1. Vì sao mô hình cần thuật toán tối ưu?

Một mô hình hồi quy tuyến tính có thể dự đoán giá nhà bằng diện tích, số phòng và khoảng cách đến trung tâm. Sau khi chọn cấu trúc mô hình và hàm mất mát, ta cần tìm các tham số khiến sai số trên dữ liệu huấn luyện nhỏ. Với mô hình đơn giản, có thể giải bằng công thức đóng; nhưng nhiều mô hình thực tế không có nghiệm giải tích thuận tiện. Khi đó, ta dùng thuật toán tối ưu lặp để điều chỉnh tham số.

**Gradient descent (hạ gradient)** là họ thuật toán tối ưu cập nhật tham số theo hướng ngược với gradient của hàm mục tiêu. Ba cách triển khai phổ biến khác nhau ở lượng dữ liệu dùng để tính gradient cho mỗi lần cập nhật:

- **Batch gradient descent (full-batch GD):** dùng toàn bộ tập huấn luyện để tính một gradient.
- **Stochastic gradient descent (SGD):** dùng một mẫu tại mỗi lần cập nhật.
- **Mini-batch gradient descent:** dùng một nhóm nhỏ mẫu tại mỗi lần cập nhật.

Cả ba cùng tối ưu một mục tiêu, nhưng có nhịp cập nhật, chi phí mỗi bước và mức nhiễu gradient khác nhau. Full-batch có gradient ổn định nhưng mỗi bước tốn nhiều tính toán. SGD cập nhật thường xuyên và có thể học trực tuyến, nhưng gradient dao động mạnh. Mini-batch cân bằng hai yếu tố, đồng thời tận dụng tính toán vector hóa trên CPU/GPU.

Trong module **AI_MACHINE_LEARNING**, người học chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy, chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển, phân tích sai số và khả năng khái quát hóa. Bài học này giải thích cách tối ưu tham số bằng gradient, cách chọn batch size và learning rate, cùng quy trình đánh giá để tránh nhầm lẫn giữa tốc độ giảm training loss và khả năng dự đoán trên dữ liệu mới.

Sau bài học, người học có thể:

1. Viết hàm mục tiêu dưới dạng empirical risk và giải thích vai trò của regularization.
2. Tính gradient và cập nhật tham số bằng full-batch GD.
3. Phân biệt SGD với mini-batch theo số mẫu mỗi lần cập nhật.
4. Giải thích vì sao gradient trên một mẫu là ước lượng ngẫu nhiên của gradient toàn tập.
5. Phân tích ảnh hưởng của learning rate, batch size, epoch và số optimizer steps.
6. Nhận biết hội tụ, dao động, divergence và gradient noise.
7. Dùng shuffling, feature scaling và learning-rate schedule đúng cách.
8. So sánh ba phương pháp trên cùng dữ liệu và ngân sách tính toán.
9. Triển khai ví dụ hồi quy tuyến tính bằng NumPy và đánh giá trên test độc lập.

## 2. Bài toán tối ưu hóa tham số

### 2.1. Empirical risk

Cho tập huấn luyện gồm N mẫu:

**D = {(xᵢ,yᵢ)}ᵢ₌₁ᴺ**.

Mô hình có tham số θ và dự đoán:

**ŷᵢ = f(xᵢ; θ)**.

Với loss trên một mẫu là ℓ(f(xᵢ;θ), yᵢ), empirical risk:

**J_data(θ) = (1/N) Σᵢ₌₁ᴺ ℓ(f(xᵢ;θ), yᵢ)**.

Mục tiêu huấn luyện là tìm:

**θ* = argminθ J(θ)**.

Nếu có regularization:

**J(θ) = (1/N) Σᵢ ℓ(f(xᵢ;θ), yᵢ) + λR(θ)**.

Trong đó:
- ℓ đo sai số dự đoán trên từng mẫu.
- R(θ) phạt độ phức tạp hoặc độ lớn tham số.
- λ điều khiển mức regularization.

Ví dụ L2 regularization thường dùng R(θ)=½||θ||². Với mô hình có intercept, thông thường không regularize intercept; cần nêu rõ quy ước.

### 2.2. Gradient

Gradient là vector đạo hàm riêng theo các tham số:

**∇θJ(θ) = [∂J/∂θ₁, …, ∂J/∂θd]ᵀ**.

Gradient chỉ hướng tăng nhanh nhất cục bộ của hàm mục tiêu. Vì vậy, đi theo hướng âm gradient thường làm loss giảm khi bước cập nhật đủ nhỏ và các giả định trơn phù hợp.

Gradient không phải lúc nào cũng hướng thẳng đến nghiệm toàn cục. Với hàm không lồi, nó có thể dẫn đến điểm dừng cục bộ, saddle point hoặc vùng phẳng.

### 2.3. Quy tắc cập nhật gradient descent

Công thức cơ bản:

**θₜ₊₁ = θₜ − η∇θJ(θₜ)**.

Trong đó:
- θₜ là tham số hiện tại.
- η (learning rate) là kích thước bước.
- ∇J là gradient tại tham số hiện tại.

Learning rate quá lớn có thể khiến cập nhật vượt qua vùng tối ưu, dao động hoặc divergence. Learning rate quá nhỏ khiến tiến triển chậm.

### 2.4. Ví dụ hình học một chiều

Xét:

**J(θ) = (θ−3)²**.

Gradient:

**dJ/dθ = 2(θ−3)**.

Nếu θ₀=0 và η=0,1:

- Gradient tại θ₀ là −6.
- θ₁ = 0 − 0,1×(−6) = 0,6.
- θ₂ = 0,6 − 0,1×2(0,6−3) = 1,08.

Tham số tiến gần 3, là điểm tối thiểu. Nếu η quá lớn, các bước có thể nhảy qua lại quanh điểm này hoặc đi xa dần.

## 3. Gradient descent cho hồi quy tuyến tính

### 3.1. Mô hình

Với ma trận đặc trưng X có N hàng và d cột, tham số θ:

**ŷ = Xθ**.

Nếu X đã có cột intercept là 1, θ₀ là bias. Mean squared error có thể viết:

**J(θ) = (1/(2N)) ||Xθ−y||²**.

Hệ số ½ giúp đạo hàm gọn hơn. Gradient:

**∇θJ(θ) = (1/N)Xᵀ(Xθ−y)**.

Nếu thêm L2 regularization không phạt intercept:

**∇θJ(θ) = (1/N)Xᵀ(Xθ−y) + λMθ**,

trong đó M là ma trận đường chéo có phần tử đầu bằng 0 cho intercept và các phần tử còn lại bằng 1.

### 3.2. Một bước cập nhật

Với learning rate η:

**θ ← θ − η(1/N)Xᵀ(Xθ−y)**.

Mỗi lần cập nhật cần tính dự đoán và gradient trên toàn bộ N mẫu huấn luyện. Khi N lớn, chi phí một bước tăng theo kích thước dữ liệu.

### 3.3. Batch GD theo epoch

Một epoch full-batch gồm một lần duyệt toàn bộ tập huấn luyện để tính gradient và cập nhật tham số một lần.

Nếu chạy E epoch:
- Số optimizer updates = E.
- Mỗi update dùng N mẫu.
- Tổng lượt xử lý mẫu xấp xỉ E×N.

Full-batch GD có đường loss thường mượt hơn do gradient ít nhiễu từ việc lấy mẫu. Tuy nhiên, một lần cập nhật có thể tốn thời gian và bộ nhớ, nhất là khi dữ liệu lớn.

## 4. Stochastic gradient descent

### 4.1. Ý tưởng

SGD chọn một mẫu i tại mỗi bước và dùng gradient loss của mẫu đó để cập nhật:

**gₜ = ∇θℓ(f(xᵢ;θₜ), yᵢ) + λ∇R(θₜ)**.

Cập nhật:

**θₜ₊₁ = θₜ − ηₜgₜ**.

Nếu i được lấy ngẫu nhiên đều từ N mẫu, gradient loss theo một mẫu là ước lượng không chệch của gradient empirical risk:

**Eᵢ[∇ℓᵢ(θ)] = (1/N)Σᵢ∇ℓᵢ(θ)**.

Regularization được cộng với hệ số đúng một lần trong mỗi stochastic gradient nếu mục tiêu được định nghĩa là mean loss cộng λR(θ).

### 4.2. Vì sao gọi là stochastic?

Mỗi mẫu có thể tạo gradient khác nhau. Ngay cả khi tham số không đổi, chọn mẫu khác cũng có thể tạo hướng cập nhật khác.

Do đó:
- Loss có thể tăng ở một bước dù xu hướng dài hạn đang giảm.
- Tham số có thể dao động quanh vùng tối ưu.
- Một số mẫu khó hoặc outlier có thể tạo gradient lớn.
- Nhiễu có thể giúp thoát khỏi một số vùng phẳng, nhưng không bảo đảm tìm được nghiệm tốt hơn.

### 4.3. Cập nhật theo từng mẫu

Một epoch SGD thường:
1. Xáo trộn thứ tự mẫu.
2. Lặp qua từng mẫu.
3. Tính gradient trên mẫu đó.
4. Cập nhật θ ngay.
5. Kết thúc epoch khi mọi mẫu đã được xử lý.

Với N mẫu, một epoch có khoảng N optimizer updates. Vì tham số thay đổi sau mỗi mẫu, gradient ở mẫu tiếp theo được tính tại θ mới.

### 4.4. SGD online

Nếu dữ liệu đến liên tục, có thể cập nhật sau mỗi quan sát mới mà không cần lưu toàn bộ dataset. Đây là một ưu điểm của SGD.

Tuy nhiên, dữ liệu online có thể drift. Learning rate, thứ tự dữ liệu và cách xử lý mẫu lặp cần được thiết kế để mô hình không bị quên hoặc phản ứng quá mạnh với nhiễu ngắn hạn.

## 5. Mini-batch gradient descent

### 5.1. Ý tưởng

Mini-batch GD dùng một tập con B mẫu ở mỗi bước:

**gₜ = (1/|Bₜ|) Σᵢ∈Bₜ ∇θℓᵢ(θₜ) + λ∇R(θₜ)**.

Cập nhật:

**θₜ₊₁ = θₜ − ηₜgₜ**.

Batch size b=|Bₜ|:
- b=1: gần với SGD theo từng mẫu.
- b=N: full-batch GD.
- 1<b<N: mini-batch.

Trong thực tế, mini-batch thường được dùng vì tính toán ma trận hiệu quả và gradient ít nhiễu hơn một mẫu đơn lẻ.

### 5.2. Số bước trong một epoch

Với N mẫu và batch size b, số batch mỗi epoch:

**steps_per_epoch = ceil(N/b)**.

Batch cuối có thể nhỏ hơn b nếu N không chia hết cho b. Khi tính mean gradient, cần chia theo kích thước batch thực tế, không luôn chia theo b.

Ví dụ N=1.000 và b=100:
- 10 batch mỗi epoch.
- 10 optimizer updates mỗi epoch.
- Mỗi update xử lý 100 mẫu.

Nếu b=128:
- 8 batch đầy đủ và một batch cuối 104 mẫu.
- Tổng 9 optimizer updates.

### 5.3. Vì sao mini-batch hiệu quả?

Mini-batch:
- Tận dụng vectorization và matrix multiplication.
- Giảm số lần cập nhật so với SGD từng mẫu.
- Tạo gradient ít nhiễu hơn một mẫu.
- Có thể tận dụng GPU tốt hơn khi batch đủ lớn.
- Không yêu cầu toàn bộ dữ liệu nằm trong bộ nhớ tại một lần cập nhật.

Batch size tối ưu phụ thuộc dữ liệu, kiến trúc, phần cứng, learning rate và mục tiêu wall-clock time.

### 5.4. Gradient variance theo batch size

Nếu lấy mẫu độc lập và gradient từng mẫu có phương sai hữu hạn, phương sai của trung bình gradient thường giảm khi batch size tăng; trong trường hợp độc lập cùng phân phối, nó giảm xấp xỉ theo 1/b.

Nhưng batch lớn không miễn phí:
- Bộ nhớ tăng.
- Số update mỗi epoch giảm.
- Có thể cần learning rate khác.
- Lợi ích phần cứng có thể bão hòa.
- Generalization không nhất thiết tốt hơn chỉ vì batch lớn.

## 6. So sánh ba phương pháp

| Tiêu chí | Full-batch GD | SGD | Mini-batch GD |
| --- | --- | --- | --- |
| Mẫu mỗi update | Toàn bộ N | 1 | b mẫu |
| Update mỗi epoch | 1 | Khoảng N | ceil(N/b) |
| Gradient noise | Thấp nhất theo toàn tập | Cao | Trung bình |
| Chi phí mỗi update | Cao | Thấp | Trung bình |
| Vectorization | Tốt | Ít tận dụng | Tốt |
| Cập nhật online | Không tự nhiên | Phù hợp | Có thể theo lô |
| Đường loss | Thường mượt | Dao động | Dao động vừa phải |
| Bộ nhớ mỗi update | Có thể lớn | Nhỏ | Điều chỉnh theo b |

Không có phương pháp tốt nhất trong mọi trường hợp. Cần so sánh theo cùng dữ liệu, metric, ngân sách và điều kiện phần cứng.

## 7. Learning rate và lịch giảm learning rate

### 7.1. Learning rate quá lớn

Dấu hiệu:
- Loss dao động mạnh hoặc tăng.
- Tham số có bước nhảy rất lớn.
- Loss trở thành NaN hoặc vô hạn.
- Training không ổn định giữa các seed.

Cách xử lý:
- Giảm η.
- Chuẩn hóa feature.
- Kiểm tra gradient và dữ liệu bất thường.
- Dùng gradient clipping khi phù hợp.
- Dùng learning-rate schedule.

### 7.2. Learning rate quá nhỏ

Dấu hiệu:
- Loss giảm rất chậm.
- Tham số thay đổi rất ít.
- Mô hình chưa đạt vùng tối ưu trong ngân sách huấn luyện.
- Early stopping có thể kích hoạt trước khi học đủ.

Cách xử lý:
- Tăng η có kiểm soát.
- Kiểm tra scale của feature và target.
- Theo dõi gradient norm.
- Dùng schedule khởi đầu cao rồi giảm dần.

### 7.3. Constant learning rate

Dùng η cố định:
- Đơn giản.
- Dễ làm baseline.
- Có thể phù hợp khi dữ liệu và mục tiêu ổn định.
- Với SGD có noise, tham số có thể tiếp tục dao động quanh nghiệm thay vì hội tụ chính xác.

### 7.4. Step decay

Giảm learning rate theo mốc epoch:

**ηₜ = η₀ × rᵏ**

trong đó k là số lần đã qua mốc giảm và 0<r<1.

Cách này giữ bước lớn lúc đầu, giảm bước về sau để tinh chỉnh.

### 7.5. Exponential decay

**ηₜ = η₀ exp(−kt)**.

Learning rate giảm liên tục theo thời gian hoặc số bước. Cần chọn k để mức giảm phù hợp với tổng ngân sách huấn luyện.

### 7.6. Inverse-time decay và cosine schedule

Inverse-time decay có dạng:

**ηₜ = η₀/(1+kt)**.

Cosine schedule giảm learning rate theo đường cosine từ mức ban đầu đến mức nhỏ trong một horizon đã chọn. Các schedule có thể được kết hợp warmup nếu mô hình cần giai đoạn đầu ổn định.

Không có schedule nào tự động tốt hơn. Chọn dựa trên validation loss và metric mục tiêu, không dùng test để điều chỉnh.

## 8. Epoch, iteration và optimizer step

Các khái niệm thường bị nhầm:

- **Sample:** một quan sát.
- **Batch:** nhóm mẫu dùng cho một update.
- **Iteration/step:** một lần optimizer cập nhật tham số.
- **Epoch:** một lượt xử lý toàn bộ tập huấn luyện theo quy ước sampler.

Ví dụ N=2.400 và batch size 200:
- 12 iterations mỗi epoch.
- 5 epochs tương ứng 60 optimizer steps.
- Mỗi epoch xử lý 2.400 mẫu.

Nếu dùng SGD batch size 1, một epoch có khoảng 2.400 steps. Vì vậy, so sánh hai mô hình theo số epoch mà không báo số optimizer steps có thể gây hiểu nhầm.

Trong framework phân tán, gradient accumulation có thể cộng gradient của nhiều micro-batch trước khi update. Khi đó effective batch size bằng micro-batch size × số accumulation steps × số worker (nếu mỗi worker có batch riêng), với điều kiện cách đồng bộ gradient tương ứng.

## 9. Shuffling và cách lấy mẫu

### 9.1. Shuffle mỗi epoch

Với SGD và mini-batch, nên xáo trộn thứ tự mẫu mỗi epoch trong nhiều bài toán i.i.d. Điều này giảm rủi ro batch luôn chứa cùng nhóm dữ liệu theo thứ tự nguồn.

### 9.2. Sampling có hoàn lại và không hoàn lại

- Lấy mẫu có hoàn lại: một mẫu có thể xuất hiện nhiều lần trong epoch và mẫu khác có thể chưa xuất hiện.
- Shuffle rồi chia batch: mỗi mẫu thường xuất hiện đúng một lần trong epoch, nếu không có sampler đặc biệt.

Hai cách tạo ra lịch cập nhật khác nhau. Cần cố định quy tắc khi so sánh thí nghiệm.

### 9.3. Class imbalance

Nếu lớp hiếm rất ít, random mini-batch có thể chứa rất ít hoặc không có mẫu lớp hiếm. Có thể dùng:
- Stratified batch sampling.
- Class weights trong loss.
- Oversampling có kiểm soát.
- Focal loss hoặc phương pháp phù hợp với tác vụ.

Sampling thay đổi phân phối mẫu mỗi batch. Nếu muốn ước lượng đúng empirical risk gốc, cần cân nhắc trọng số hoặc cách định nghĩa mục tiêu; không nên thay đổi sampler mà bỏ qua hệ quả.

### 9.4. Time series không được shuffle tùy tiện

Với dự báo chuỗi thời gian, feature và target phải tuân thủ thứ tự thời gian. Không shuffle để tạo leakage giữa tương lai và quá khứ. Có thể shuffle các cửa sổ train đã được tạo đúng cutoff trong một số thiết lập, nhưng validation/test vẫn phải mô phỏng tương lai và preprocessing chỉ fit trên train.

## 10. Feature scaling và conditioning

### 10.1. Vì sao scale ảnh hưởng gradient descent?

Giả sử feature diện tích có giá trị hàng nghìn, còn số phòng chỉ từ 1 đến 5. Loss surface theo các tham số có thể có độ cong rất khác nhau giữa các chiều. Gradient descent dùng một learning rate chung nên đường đi có thể zig-zag và hội tụ chậm.

### 10.2. Standardization

Với feature j:

**zᵢⱼ = (xᵢⱼ−μⱼ)/σⱼ**.

μ và σ phải được tính từ tập train, sau đó dùng cùng tham số để transform validation/test.

### 10.3. Min-max scaling

**x′ = (x−x_min)/(x_max−x_min)**.

Cần xử lý trường hợp x_max=x_min. Min/max cũng phải fit trên train để tránh leakage.

### 10.4. Conditioning

Condition number lớn của ma trận Hessian hoặc cấu trúc loss có thể khiến một số hướng cần bước rất nhỏ trong khi hướng khác có thể bước lớn. Feature scaling, whitening hoặc preconditioning có thể cải thiện conditioning.

Không phải mọi mô hình đều cần standardization theo cùng cách; cây quyết định thường ít nhạy với scale hơn mô hình tối ưu dựa trên gradient.

## 11. Regularization trong gradient update

### 11.1. L2 regularization

Với mục tiêu:

**J(θ)=J_data(θ)+(λ/2)||θ||²**,

gradient:

**∇J = ∇J_data + λθ**.

Update:

**θ ← θ − η(∇J_data + λθ)**.

L2 kéo tham số về gần 0 và có thể giảm overfitting. Nếu không muốn regularize intercept, bỏ thành phần intercept khỏi λθ.

### 11.2. L1 regularization

L1 thêm λ||θ||₁. Hàm có điểm gấp tại 0 nên không khả vi tại đó theo nghĩa cổ điển. Có thể dùng subgradient hoặc proximal methods. Không nên áp dụng công thức L2 gradient cho L1 mà không điều chỉnh.

### 11.3. Weight decay

Với gradient của loss g và L2 penalty, update có thể viết:

**θ ← (1−ηλ)θ − ηg**.

Trong một số optimizer thích nghi, decoupled weight decay không hoàn toàn tương đương với thêm L2 vào loss. Cần phân biệt nếu dùng AdamW hoặc framework tương tự.

## 12. Gradient noise, convergence và stopping

### 12.1. Full-batch convergence

Với hàm lồi và gradient L-Lipschitz, full-batch GD có thể hội tụ về nghiệm toàn cục dưới learning rate phù hợp. Với hàm strongly convex và bước phù hợp, tốc độ hội tụ có thể tuyến tính theo số bước.

Các kết quả này dựa trên giả định toán học. Với mô hình phi tuyến sâu, không thể mặc định mọi điều kiện đều thỏa.

### 12.2. SGD convergence

SGD dùng gradient ngẫu nhiên. Với learning rate cố định, variance của gradient có thể khiến tham số tiếp tục dao động quanh vùng tối ưu. Learning rate giảm dần thích hợp có thể giúp hội tụ trong các thiết lập lý thuyết nhất định.

### 12.3. Mini-batch variance

Trung bình nhiều gradient mẫu thường giảm variance so với một mẫu. Tuy vậy, gradient trong batch có thể tương quan hoặc không độc lập; mức giảm không nhất thiết chính xác theo 1/b trong dữ liệu thực.

### 12.4. Stopping criteria

Có thể dừng khi:
- Đạt số epoch/steps tối đa.
- Validation metric không cải thiện trong patience.
- Norm gradient đủ nhỏ.
- Mức thay đổi objective nhỏ.
- Đạt giới hạn thời gian hoặc chi phí.

Early stopping dùng validation để chọn checkpoint. Test chỉ đánh giá sau khi đã cố định quy trình và mô hình cuối.

## 13. Momentum và các biến thể liên quan

### 13.1. Momentum

Momentum tích lũy một phần hướng cập nhật trước đó:

**vₜ = βvₜ₋₁ + gₜ**

**θₜ₊₁ = θₜ − ηvₜ**.

β thường nằm trong [0,1). Momentum có thể làm mượt dao động theo hướng có gradient thay đổi dấu liên tục và tăng tốc theo hướng gradient ổn định.

### 13.2. Nesterov momentum

Nesterov momentum đánh giá gradient tại vị trí nhìn trước theo vận tốc hiện tại rồi cập nhật. Cách này có thể cải thiện một số bài toán, nhưng vẫn cần tuning learning rate và momentum.

### 13.3. Adaptive optimizers

AdaGrad, RMSProp và Adam điều chỉnh bước cập nhật theo thống kê gradient. Chúng thường hữu ích khi các tham số có scale hoặc tần suất cập nhật khác nhau.

Dù dùng optimizer nào, vẫn cần:
- Chọn learning rate.
- Theo dõi train/validation.
- Kiểm tra gradient và loss.
- Kiểm soát leakage.
- So sánh bằng ngân sách hợp lý.

### 13.4. Optimizer không thay thế hàm mục tiêu

Optimizer quyết định cách cập nhật tham số; loss quyết định mô hình được khuyến khích dự đoán điều gì. Thay optimizer không sửa được nhãn sai, feature leakage hoặc objective không phản ánh yêu cầu nghiệp vụ.

## 14. Python: triển khai ba phương pháp bằng NumPy

Ví dụ dưới đây dùng cùng một bài toán hồi quy tuyến tính. Dữ liệu được chia train/test trước; scaler chỉ fit trên train. Ba phương pháp dùng cùng hàm loss, cùng feature và cùng test set. Learning rate được đặt riêng để minh họa, vì mỗi phương pháp có độ nhiễu gradient khác nhau.

~~~python
import numpy as np

from sklearn.datasets import make_regression
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler


# 1. Tạo dữ liệu minh họa.
X, y = make_regression(
    n_samples=3000,
    n_features=10,
    noise=12.0,
    random_state=42,
)

X_train, X_remaining, y_train, y_remaining = train_test_split(
    X,
    y,
    test_size=0.4,
    random_state=42,
)

# Tách validation và test độc lập.
X_validation, X_test, y_validation, y_test = train_test_split(
    X_remaining,
    y_remaining,
    test_size=0.5,
    random_state=43,
)

# 2. Fit scaler chỉ trên train.
scaler = StandardScaler()
X_train = scaler.fit_transform(X_train)
X_validation = scaler.transform(X_validation)
X_test = scaler.transform(X_test)

# Thêm intercept.
X_train = np.column_stack([
    np.ones(len(X_train)),
    X_train,
])
X_validation = np.column_stack([
    np.ones(len(X_validation)),
    X_validation,
])
X_test = np.column_stack([
    np.ones(len(X_test)),
    X_test,
])


def loss_value(X_batch, y_batch, theta):
    residual = X_batch @ theta - y_batch
    return 0.5 * np.mean(residual ** 2)


def gradient(X_batch, y_batch, theta, l2=0.0):
    residual = X_batch @ theta - y_batch
    grad = X_batch.T @ residual / len(y_batch)

    # Không regularize intercept theta[0].
    grad[1:] += l2 * theta[1:]
    return grad


def fit_batch_gd(X, y, learning_rate, epochs, l2=0.0):
    theta = np.zeros(X.shape[1], dtype=float)
    history = []

    for epoch in range(epochs):
        grad = gradient(X, y, theta, l2=l2)
        theta -= learning_rate * grad
        history.append(loss_value(X, y, theta))

    return theta, history


def fit_sgd(X, y, learning_rate, epochs, rng, l2=0.0):
    theta = np.zeros(X.shape[1], dtype=float)
    history = []

    for epoch in range(epochs):
        order = rng.permutation(len(y))

        for index in order:
            X_one = X[index:index + 1]
            y_one = y[index:index + 1]

            grad = gradient(X_one, y_one, theta, l2=l2)
            theta -= learning_rate * grad

        # Ghi full training loss một lần mỗi epoch.
        history.append(loss_value(X, y, theta))

    return theta, history


def fit_minibatch_gd(
    X,
    y,
    learning_rate,
    epochs,
    batch_size,
    rng,
    l2=0.0,
):
    theta = np.zeros(X.shape[1], dtype=float)
    history = []

    for epoch in range(epochs):
        order = rng.permutation(len(y))

        for start in range(0, len(y), batch_size):
            batch_indices = order[start:start + batch_size]
            X_batch = X[batch_indices]
            y_batch = y[batch_indices]

            grad = gradient(
                X_batch,
                y_batch,
                theta,
                l2=l2,
            )
            theta -= learning_rate * grad

        history.append(loss_value(X, y, theta))

    return theta, history


def evaluate(X, y, theta):
    predictions = X @ theta
    mse = np.mean((predictions - y) ** 2)
    mae = np.mean(np.abs(predictions - y))
    return {"MSE": float(mse), "MAE": float(mae)}


epochs = 60
l2 = 0.0

theta_batch, history_batch = fit_batch_gd(
    X_train,
    y_train,
    learning_rate=0.05,
    epochs=epochs,
    l2=l2,
)

theta_sgd, history_sgd = fit_sgd(
    X_train,
    y_train,
    learning_rate=0.002,
    epochs=epochs,
    rng=np.random.default_rng(10),
    l2=l2,
)

theta_minibatch, history_minibatch = fit_minibatch_gd(
    X_train,
    y_train,
    learning_rate=0.02,
    epochs=epochs,
    batch_size=64,
    rng=np.random.default_rng(10),
    l2=l2,
)

print("Full-batch train:", evaluate(X_train, y_train, theta_batch))
print("Full-batch validation:", evaluate(X_validation, y_validation, theta_batch))
print("Full-batch test:", evaluate(X_test, y_test, theta_batch))

print("SGD train:", evaluate(X_train, y_train, theta_sgd))
print("SGD validation:", evaluate(X_validation, y_validation, theta_sgd))
print("SGD test:", evaluate(X_test, y_test, theta_sgd))

print("Mini-batch train:", evaluate(X_train, y_train, theta_minibatch))
print("Mini-batch validation:", evaluate(X_validation, y_validation, theta_minibatch))
print("Mini-batch test:", evaluate(X_test, y_test, theta_minibatch))
~~~

### 14.1. Đọc kết quả

- fit_batch_gd cập nhật một lần sau khi dùng toàn bộ train.
- fit_sgd cập nhật sau từng mẫu và shuffle lại mỗi epoch.
- fit_minibatch_gd cập nhật sau mỗi batch, batch cuối có thể nhỏ hơn batch size.
- Hàm loss dùng hệ số ½ để gradient có dạng trung bình residual nhân X.
- L2 penalty chỉ áp dụng cho hệ số đặc trưng, không áp dụng intercept.
- Learning rate riêng cho từng phương pháp chỉ là điểm khởi đầu minh họa; cần tuning trên validation.
- Scaler chỉ fit trên train; validation và test dùng cùng phép biến đổi đã fit.
- Validation hỗ trợ chọn learning rate và batch size; test được giữ độc lập để đánh giá sau khi đã cố định cấu hình.

Số epoch bằng nhau không có nghĩa số optimizer steps bằng nhau. Full-batch có 1 step/epoch; SGD có một step/mẫu; mini-batch có ceil(N/b) steps/epoch. Khi so sánh tốc độ học, cần xem cả số bước, số mẫu đã xử lý và thời gian thực.

## 15. Python: kiểm tra gradient bằng finite differences

Khi tự triển khai loss và gradient, một lỗi dấu hoặc hệ số có thể làm mô hình không học. Gradient checking so sánh đạo hàm giải tích với sai phân hữu hạn.

Với tham số θⱼ:

**gⱼ ≈ [J(θ+εeⱼ)−J(θ−εeⱼ)]/(2ε)**.

~~~python
import numpy as np


def finite_difference_gradient(loss_fn, theta, epsilon=1e-5):
    numerical_grad = np.zeros_like(theta, dtype=float)

    for j in range(len(theta)):
        theta_plus = theta.copy()
        theta_minus = theta.copy()

        theta_plus[j] += epsilon
        theta_minus[j] -= epsilon

        numerical_grad[j] = (
            loss_fn(theta_plus) - loss_fn(theta_minus)
        ) / (2 * epsilon)

    return numerical_grad


rng = np.random.default_rng(7)
X_small = rng.normal(size=(20, 4))
y_small = rng.normal(size=20)
theta = rng.normal(size=4)


def objective(theta_value):
    residual = X_small @ theta_value - y_small
    return 0.5 * np.mean(residual ** 2)


def analytic_gradient(X, y, theta):
    residual = X @ theta - y
    return X.T @ residual / len(y)


analytic = analytic_gradient(X_small, y_small, theta)
numerical = finite_difference_gradient(objective, theta)

relative_error = (
    np.linalg.norm(analytic - numerical)
    / max(
        1e-12,
        np.linalg.norm(analytic) + np.linalg.norm(numerical),
    )
)

print("Analytic gradient:", analytic)
print("Numerical gradient:", numerical)
print("Relative error:", relative_error)
~~~

Sai số tương đối nhỏ thường cho thấy gradient triển khai nhất quán với objective tại điểm kiểm tra. Finite differences chỉ là phép kiểm tra số gần đúng; epsilon quá lớn hoặc quá nhỏ đều có thể gây sai số làm tròn hoặc sai số xấp xỉ.

## 16. Chẩn đoán quá trình tối ưu

### 16.1. Training loss và validation loss

Theo dõi:
- Training loss theo optimizer steps hoặc epochs.
- Validation loss theo cùng checkpoint.
- Metric phù hợp với tác vụ.
- Learning rate hiện tại.
- Gradient norm.
- Thời gian mỗi epoch và tổng thời gian.

Training loss giảm nhưng validation loss tăng có thể là dấu hiệu overfitting. Cần kiểm tra cả chất lượng dữ liệu, split và preprocessing.

### 16.2. Gradient norm

Gradient norm:

**||gₜ||₂ = sqrt(Σⱼ gₜ,ⱼ²)**.

- Quá lớn: có thể gây bước cập nhật quá mạnh.
- Gần 0: có thể đã hội tụ, hoặc đang ở vùng phẳng/saddle point.
- Dao động mạnh: có thể do learning rate, batch composition hoặc dữ liệu outlier.

Gradient norm nhỏ không tự động chứng minh nghiệm tốt; cần kiểm tra objective và validation metric.

### 16.3. Gradient clipping

Global norm clipping thay gradient g bằng:

**g′ = g × min(1, c/||g||₂)**.

Nếu norm vượt ngưỡng c, gradient được co lại để giới hạn độ lớn update. Clipping hữu ích trong một số mô hình có gradient lớn, nhưng không thay thế việc sửa dữ liệu bất thường hoặc chọn learning rate hợp lý.

### 16.4. Loss NaN hoặc vô hạn

Kiểm tra:
- NaN/Inf trong feature, target hoặc gradient.
- Learning rate quá lớn.
- Chia cho 0 trong preprocessing/loss.
- Log của xác suất bằng 0.
- Overflow trong phép toán.
- Regularization hoặc normalization sai.

Nên phát hiện dữ liệu lỗi trước huấn luyện và thêm assertion cho loss/gradient khi debug.

### 16.5. Early stopping

Có thể lưu checkpoint có validation loss tốt nhất và dừng nếu validation không cải thiện trong một số epoch liên tiếp (patience).

Early stopping là một dạng regularization thực nghiệm. Cần chọn checkpoint bằng validation, không dùng test.

## 17. Cách chọn batch size

### 17.1. Batch nhỏ

Ưu điểm:
- Nhiều lần cập nhật hơn trên cùng số mẫu đã xử lý.
- Bộ nhớ thấp.
- Gradient noise có thể giúp khám phá vùng tham số.

Hạn chế:
- Loss/gradient dao động.
- Khó tận dụng phần cứng vector hóa ở batch quá nhỏ.
- Cần learning rate và schedule phù hợp.

### 17.2. Batch lớn

Ưu điểm:
- Gradient ổn định hơn.
- Tính toán song song hiệu quả.
- Có thể tăng throughput trên GPU.

Hạn chế:
- Tốn bộ nhớ.
- Ít update hơn trong một epoch.
- Có thể cần tuning learning rate và warmup.
- Không bảo đảm generalization tốt hơn.

### 17.3. Batch size và learning rate cùng nhau

Khi tăng batch size, có thể điều chỉnh learning rate nhưng không có quy tắc scaling đúng cho mọi bài toán. Một số thiết lập dùng linear scaling rule và warmup, nhưng phải kiểm tra thực nghiệm.

Không nên tăng batch size mà giữ nguyên mọi hyperparameter rồi kết luận thuật toán tốt/xấu chỉ từ một lần chạy.

### 17.4. Effective batch size

Nếu dùng gradient accumulation:

**effective batch size = micro_batch_size × accumulation_steps × number_of_workers**

trong thiết lập data-parallel đồng bộ, nếu mỗi worker xử lý batch riêng. Cần kiểm tra framework có chia/average gradient giữa worker và accumulation như thế nào.

## 18. Quy trình thực hành tối ưu mô hình

1. **Xác định objective:** loss, regularization và metric nghiệp vụ.
2. **Chia dữ liệu:** train/validation/test theo đúng giả định i.i.d., group hoặc thời gian.
3. **Fit preprocessing:** scaler/encoder chỉ fit trên train.
4. **Kiểm tra gradient:** đối chiếu đạo hàm giải tích với finite differences trên mẫu nhỏ.
5. **Tạo baseline:** full-batch hoặc mini-batch với learning rate thận trọng.
6. **Chọn batch size:** cân bằng bộ nhớ, throughput và gradient noise.
7. **Tune learning rate:** tìm vùng loss giảm ổn định bằng validation.
8. **Chọn optimizer:** SGD/mini-batch, momentum hoặc adaptive method nếu có căn cứ.
9. **Theo dõi:** train/validation loss, gradient norm, steps và wall-clock.
10. **Chẩn đoán:** divergence, plateau, overfit, noisy updates hoặc data issues.
11. **Regularize:** L1/L2, early stopping hoặc phương pháp phù hợp.
12. **So sánh công bằng:** cùng split, objective, ngân sách và tiêu chí.
13. **Chọn checkpoint:** dùng validation.
14. **Đánh giá cuối:** chạy test sau khi đã cố định mô hình và quy trình.
15. **Lưu kết quả:** seed, hyperparameter, batch size, learning rate, số steps, preprocessing và model version.

## 19. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Learning rate quá lớn | Loss dao động hoặc divergence | Giảm η, kiểm tra scale và gradient |
| Learning rate quá nhỏ | Hội tụ chậm | Tune η và schedule trên validation |
| Không shuffle SGD/mini-batch | Batch phụ thuộc thứ tự nguồn | Shuffle mỗi epoch khi giả định dữ liệu cho phép |
| Dùng batch cuối chia cho batch size cố định | Gradient batch cuối bị scale sai | Chia theo số mẫu thực tế trong batch |
| So sánh theo epoch mà không báo steps | Ngân sách cập nhật khác nhau | Báo epochs, optimizer steps và samples processed |
| Chọn batch size lớn vì nghĩ luôn tốt hơn | Tốn bộ nhớ, ít update, generalization không chắc tốt | Đo throughput và validation |
| Không scale feature | Loss surface điều kiện kém | Fit scaler trên train và transform các tập còn lại |
| Fit scaler trên toàn bộ dữ liệu | Data leakage | Chỉ fit trên train |
| Regularize intercept ngoài ý muốn | Bias bị co không phù hợp | Dùng mask hoặc quy ước rõ |
| Nhầm L1 với L2 gradient | Cập nhật sai objective | Dùng subgradient/proximal cho L1 |
| Không kiểm tra gradient | Lỗi dấu/hệ số khó phát hiện | Finite-difference gradient check |
| Dùng test để chọn learning rate | Test bị rò rỉ vào tuning | Chọn trên validation |
| Coi training loss giảm là đủ | Có thể overfit | Theo dõi validation và metric phù hợp |
| Gradient quá lớn không được kiểm soát | Update mất ổn định | Kiểm tra dữ liệu, learning rate và clipping |
| Shuffle dữ liệu chuỗi thời gian tùy tiện | Leakage giữa quá khứ và tương lai | Dùng temporal split và feature đúng cutoff |
| Thay sampler mà không xét phân phối | Objective thực tế bị thay đổi | Dùng sampling weights hoặc nêu rõ mục tiêu mới |

## 20. Bài tập tự luyện

### Bài 1 — Một bước full-batch gradient descent

Cho dữ liệu hồi quy không có intercept:

- x = [1, 2].
- y = [2, 4].
- Mô hình ŷ = θx.
- Loss: J(θ) = (1/(2N))Σᵢ(θxᵢ−yᵢ)².
- θ₀=0 và learning rate η=0,1.

1. Tính gradient tại θ₀.
2. Tính θ₁ sau một bước full-batch GD.
3. Tính loss tại θ₀ và θ₁.

### Bài 2 — SGD trên một mẫu

Dùng mẫu đầu tiên của Bài 1: x=1, y=2, θ₀=0 và η=0,1.

1. Tính gradient của loss mẫu.
2. Tính tham số sau một SGD update.
3. So sánh với full-batch update.
4. Vì sao một bước SGD có thể không đi đúng hướng giảm loss toàn tập mạnh nhất?

### Bài 3 — Mini-batch gradient

Dùng hai mẫu ở Bài 1 nhưng batch chỉ chứa mẫu x=2, y=4. Với θ₀=0 và η=0,1:

1. Tính gradient trung bình trong batch.
2. Tính θ sau update.
3. Nếu batch chứa cả hai mẫu, kết quả update khác thế nào?
4. Batch size ảnh hưởng độ nhiễu gradient ra sao?

### Bài 4 — Số optimizer steps

Một tập train có N=2.400 mẫu, batch size b=200 và huấn luyện 5 epochs.

1. Full-batch GD có bao nhiêu optimizer steps?
2. SGD batch size 1 có khoảng bao nhiêu steps?
3. Mini-batch GD có bao nhiêu steps?
4. Vì sao không thể chỉ dùng số epoch để so sánh tốc độ học?

### Bài 5 — Learning rate

Với J(θ)=(θ−3)², θ₀=0:

1. Tính gradient tại θ₀.
2. Cập nhật với η=0,1.
3. Cập nhật với η=1.
4. Cập nhật với η=1,1.
5. Quan sát nào cho thấy learning rate quá lớn có thể làm thuật toán dao động hoặc không ổn định?

### Bài 6 — Feature scaling và leakage

Một dataset có feature diện tích từ 20 đến 300, feature số phòng từ 1 đến 6. Nhóm nghiên cứu fit StandardScaler trên toàn bộ dữ liệu rồi chia train/test.

1. Vì sao scale chênh lệch có thể làm gradient descent chậm?
2. Vì sao fit scaler trước khi chia tập gây leakage?
3. Quy trình đúng là gì?
4. Mô hình cây quyết định có nhạy với scaling như mô hình tuyến tính tối ưu bằng gradient không?

### Bài 7 — Chọn batch size trong thực tế

Một nhóm thử batch size 1, 32 và 512. Batch 512 có training loss giảm mượt nhất nhưng validation metric thấp hơn batch 32.

1. Vì sao loss mượt hơn không bảo đảm generalization tốt hơn?
2. Cần so sánh thêm những chỉ số nào?
3. Có nên tune learning rate riêng cho từng batch size không?
4. Làm sao bảo đảm kết quả không phụ thuộc một random seed?

---

## 21. Đáp án tự đối chiếu

**Bài 1.**

Với J(θ)=(1/2N)Σ(θxᵢ−yᵢ)²:

**dJ/dθ = (1/N)Σ xᵢ(θxᵢ−yᵢ)**.

Tại θ₀=0:

- Gradient = [1×(−2) + 2×(−4)]/2 = **−5**.
- θ₁ = 0 − 0,1×(−5) = **0,5**.

Loss tại θ₀:

**J(0) = (1/4)[(−2)²+(−4)²] = 5**.

Loss tại θ₁=0,5:

- Dự đoán: [0,5; 1].
- Residual: [−1,5; −3].
- J(0,5) = (1/4)(2,25+9) = **2,8125**.

Loss giảm sau bước cập nhật.

**Bài 2.**

- Gradient mẫu = x(θx−y)=1×(0−2)=**−2**.
- θ mới = 0−0,1×(−2)=**0,2**.
- Full-batch cho θ=0,5; SGD cho θ=0,2.
- Một mẫu chỉ ước lượng gradient toàn tập; mẫu khác có thể tạo gradient khác. SGD có variance nên một bước đơn lẻ không nhất thiết giảm loss toàn tập nhiều nhất.

**Bài 3.**

- Gradient batch một mẫu = 2×(0−4)=**−8**.
- θ mới = 0−0,1×(−8)=**0,8**.
- Nếu batch gồm cả hai mẫu, gradient trung bình là −5 và θ mới là **0,5**.
- Batch lớn hơn thường giảm variance của trung bình gradient trong điều kiện lấy mẫu phù hợp, nhưng tốn bộ nhớ và số update mỗi epoch giảm.

**Bài 4.**

- Full-batch: 1 step/epoch × 5 = **5 steps**.
- SGD: 2.400 steps/epoch × 5 = **12.000 steps**.
- Mini-batch: 2.400/200 = 12 steps/epoch; 12×5 = **60 steps**.
- Mỗi phương pháp xử lý số mẫu mỗi update khác nhau; cần báo optimizer steps, samples processed và wall-clock time.

**Bài 5.**

Gradient = 2(θ−3). Tại θ₀=0, gradient = **−6**.

- η=0,1: θ₁=0,6.
- η=1: θ₁=6.
- η=1,1: θ₁=6,6.

Với η=1, bước nhảy qua điểm tối ưu 3 đến 6 nhưng do hàm bậc hai có độ cong cố định, các bước tiếp theo có thể dao động. Với η=1,1, độ lệch khỏi 3 tăng theo hệ số 1,2 mỗi bước, nên divergence. Ví dụ cho thấy bước lớn hơn ngưỡng ổn định có thể làm thuật toán không hội tụ.

**Bài 6.**

1. Các feature có scale khác nhau tạo độ cong loss surface khác nhau; một learning rate chung có thể gây zig-zag hoặc phải chọn rất nhỏ.
2. Scaler dùng mean/std của test, tức preprocessing đã nhìn thấy phân phối dữ liệu đánh giá.
3. Chia train/validation/test trước; fit scaler trên train; transform validation/test bằng scaler đã fit.
4. Cây quyết định thường ít nhạy với scale đơn điệu vì split theo ngưỡng; mô hình tuyến tính tối ưu bằng gradient thường hưởng lợi từ scaling.

**Bài 7.**

1. Batch lớn làm gradient trung bình ít nhiễu hơn nên loss mượt, nhưng không bảo đảm nghiệm có generalization tốt hơn; batch size còn ảnh hưởng noise, số update và learning dynamics.
2. So sánh validation loss/metric, test cuối, throughput, wall-clock, số optimizer steps, memory và độ ổn định qua seeds.
3. Có. Learning rate và batch size tương tác; tuning riêng trên validation là hợp lý.
4. Chạy nhiều random seeds với cùng protocol, báo trung bình và độ phân tán hoặc confidence interval.

## 22. Ghi nhớ

- **Gradient descent** cập nhật tham số theo hướng âm gradient của objective.
- **Full-batch GD** dùng toàn bộ tập train cho mỗi update; gradient ổn định nhưng mỗi bước tốn kém.
- **SGD** dùng một mẫu mỗi update; cập nhật nhanh, phù hợp online nhưng gradient nhiễu.
- **Mini-batch GD** dùng một nhóm mẫu; cân bằng variance, throughput và chi phí bộ nhớ.
- Với lấy mẫu đều, trung bình gradient mẫu là ước lượng không chệch của gradient empirical risk.
- **Batch size**, **learning rate**, số **optimizer steps** và số **epochs** là các khái niệm khác nhau; cần báo rõ khi so sánh.
- Shuffle, feature scaling và regularization ảnh hưởng chất lượng tối ưu; fit preprocessing chỉ trên train.
- Training loss giảm không bảo đảm validation/test tốt; dùng validation để tuning và test cho đánh giá cuối.
- Finite-difference gradient checking giúp phát hiện lỗi triển khai đạo hàm.
- Momentum và adaptive optimizers là các biến thể hữu ích, nhưng không thay thế objective đúng và quy trình đánh giá đáng tin cậy.

Ba phương pháp full-batch, stochastic và mini-batch cùng tìm cách giảm một hàm mục tiêu bằng gradient. Khác biệt nằm ở lượng dữ liệu dùng cho mỗi lần cập nhật và mức nhiễu của gradient. Chọn phương pháp phù hợp cần cân bằng **độ ổn định, tốc độ cập nhật, khả năng vector hóa, bộ nhớ và chất lượng trên dữ liệu chưa thấy**.
