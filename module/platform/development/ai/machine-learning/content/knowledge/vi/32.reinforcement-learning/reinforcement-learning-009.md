# Xây dựng bài toán học tăng cường ngoại tuyến từ log hành vi với trạng thái, hành động, phần thưởng và chính sách thu thập

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích học tăng cường ngoại tuyến (offline reinforcement learning) và phân biệt nó với supervised learning, online RL và contextual bandit.
2. Xác định state, action, reward, next state, episode và thời điểm ra quyết định từ log hành vi.
3. Xây dựng transition \((s_t,a_t,r_t,s_{t+1})\) và trajectory theo đúng thứ tự thời gian.
4. Thiết kế reward có mục tiêu, cửa sổ quy kết và thành phần đủ để kiểm tra lại.
5. Mô tả behavior policy đã tạo dữ liệu, gồm policy version, candidate set và xác suất chọn hành động (propensity).
6. Kiểm tra tính đầy đủ, tính nhất quán, coverage và support của offline dataset.
7. Nhận diện selection bias, confounding, delayed feedback, censoring và các lỗi do log không đầy đủ.
8. Hiểu vai trò của off-policy evaluation (OPE), importance sampling, model-based evaluation và giới hạn khi đánh giá policy mới.
9. Thiết kế quy trình tạo, chia tập, kiểm tra và version hóa dataset để huấn luyện offline RL.

Bài thuộc chương **Học tăng cường** trong module **AI_MACHINE_LEARNING**. Module hướng tới chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển, phân tích sai số và khả năng khái quát hóa. Trọng tâm ở đây là chuyển log hành vi thành dữ liệu có cấu trúc cho một bài toán ra quyết định tuần tự. Log sự kiện thô chưa phải offline RL dataset: cần tái dựng được trạng thái tại thời điểm quyết định, hành động thực sự đã thực hiện, phần thưởng quy cho hành động, trạng thái kế tiếp và chính sách đã thu thập dữ liệu.

## 1. Bài toán thực tế: học từ các quyết định đã xảy ra

Giả sử một nền tảng học trực tuyến muốn đề xuất hoạt động học tiếp theo cho mỗi học viên. Ở mỗi bước, hệ thống có thể:

- Đề xuất một bài học mới.
- Đề xuất bài ôn tập.
- Đề xuất một câu hỏi kiểm tra.
- Đề xuất nghỉ hoặc kết thúc phiên học.

Sau khi nhận đề xuất, học viên có thể bắt đầu, hoàn thành, bỏ qua hoặc rời khỏi nền tảng. Kết quả của một hành động có thể chỉ xuất hiện sau vài phút, vài ngày hoặc qua nhiều phiên.

Một hệ thống online RL có thể thử hành động và quan sát phản hồi trực tiếp. Nhưng thử nghiệm trực tiếp có thể tốn kém hoặc ảnh hưởng trải nghiệm. Offline RL học từ những tương tác đã được ghi lại trước đó, rồi tìm policy mới mà không cần tương tác với môi trường trong giai đoạn huấn luyện.

Để làm được điều đó, dữ liệu phải trả lời được:

- Trước khi quyết định, hệ thống biết những gì?
- Những hành động nào có thể chọn tại thời điểm đó?
- Hành động nào đã thực sự được chọn và thực hiện?
- Chính sách nào đã chọn hành động đó?
- Kết quả nào xảy ra sau hành động, và được quy kết theo quy tắc nào?
- Trạng thái tiếp theo là gì?
- Khi nào episode kết thúc, và vì lý do gì?

Nếu không trả lời được những câu hỏi này, mô hình có thể học từ một chuỗi sự kiện sai thứ tự hoặc từ một hành động mà môi trường thực tế chưa từng thực hiện.

## 2. Offline RL là gì?

Offline RL (batch RL) học một policy từ một dataset cố định gồm các tương tác với môi trường. Trong giai đoạn học, agent không được tự do thực hiện hành động mới để thu thập thêm dữ liệu.

Một transition tiêu chuẩn:

\[
(s_t,a_t,r_t,s_{t+1},d_t)
\]

Trong đó:

- \(s_t\): trạng thái trước quyết định tại thời điểm \(t\).
- \(a_t\): hành động được thực hiện.
- \(r_t\): phần thưởng được quy cho hành động.
- \(s_{t+1}\): trạng thái sau hành động.
- \(d_t\): cờ kết thúc episode theo định nghĩa MDP.

Dataset thường gồm nhiều transition ghép thành episode hoặc trajectory:

\[
\tau=(s_0,a_0,r_0,s_1,a_1,r_1,\ldots,s_T).
\]

Mục tiêu là tìm policy \(\pi(a\mid s)\) tối đa hóa return kỳ vọng:

\[
J(\pi)=\mathbb{E}_{\tau\sim\pi}
\left[\sum_{t=0}^{T}\gamma^t r_t\right],
\]

với \(\gamma\in[0,1]\) là discount factor.

Điểm khó của offline RL là policy mới có thể chọn những hành động hoặc trạng thái không được đại diện trong dữ liệu thu thập. Mô hình khi đó phải ngoại suy từ dữ liệu đã thấy và có thể đánh giá quá lạc quan. Đây là lý do cần log chính sách thu thập và kiểm tra coverage/support.

## 3. Phân biệt offline RL với các thiết lập gần nhau

| Thiết lập | Dữ liệu | Agent có tương tác khi huấn luyện? | Mục tiêu chính |
|---|---|---|---|
| Supervised learning | Mẫu độc lập hoặc cặp đầu vào–nhãn | Không | Dự đoán nhãn/giá trị |
| Contextual bandit | Context, action, reward cho mỗi lượt | Có thể có hoặc học từ log | Chọn hành động cho một lượt, thường không mô hình hóa state transition dài hạn |
| Online RL | Tương tác tuần tự với môi trường | Có | Học policy qua thử nghiệm và phản hồi |
| Offline RL | Log tương tác cố định | Không trong giai đoạn học | Học policy từ các trajectory đã thu thập |

Nếu quyết định hiện tại ảnh hưởng đến trạng thái và cơ hội trong tương lai, bài toán có tính tuần tự và có thể cần RL. Nếu mỗi lượt độc lập, reward chỉ gắn với hành động của lượt đó, contextual bandit có thể phù hợp và đơn giản hơn.

Không nên dùng offline RL chỉ vì dữ liệu có timestamp. Cần có quyết định, hậu quả và trạng thái chuyển tiếp có ý nghĩa.

## 4. Mô hình hóa bài toán dưới dạng MDP

Markov Decision Process (MDP) thường được biểu diễn:

\[
\mathcal{M}=(\mathcal{S},\mathcal{A},P,R,\gamma,\rho_0).
\]

- \(\mathcal{S}\): không gian trạng thái.
- \(\mathcal{A}\): không gian hành động.
- \(P(s'\mid s,a)\): động lực chuyển trạng thái.
- \(R(s,a,s')\): hàm phần thưởng.
- \(\gamma\): discount factor.
- \(\rho_0\): phân phối trạng thái khởi đầu.

Log hành vi không trực tiếp cung cấp đầy đủ các thành phần này. Người thiết kế phải xác định chúng từ nghiệp vụ, hệ thống sự kiện và mục tiêu ra quyết định.

### 4.1. Tính Markov của state

State cần chứa đủ thông tin liên quan để phân phối trạng thái kế tiếp và reward không còn phụ thuộc đáng kể vào lịch sử chưa được biểu diễn:

\[
P(s_{t+1},r_t\mid s_t,a_t,h_t)
\approx
P(s_{t+1},r_t\mid s_t,a_t),
\]

trong đó \(h_t\) là lịch sử trước thời điểm \(t\).

Nếu state chỉ chứa số phút học hôm nay nhưng không chứa kiến thức đã nắm, lịch sử bài học hoặc mức mệt mỏi, nó có thể không đủ để mô tả phản ứng của học viên.

Không phải lúc nào cũng quan sát được state Markov hoàn chỉnh. Khi môi trường một phần quan sát được, có thể cần:

- Thêm cửa sổ lịch sử hoặc thống kê lịch sử.
- Dùng chuỗi event gần nhất.
- Dùng state ẩn/belief state do một mô hình ước lượng.
- Xem bài toán là partially observable MDP (POMDP) và nêu rõ giới hạn.

Không được thêm feature chỉ vì nó tương quan với outcome nếu feature đó chỉ xuất hiện sau hành động.

## 5. Xác định state từ log hành vi

State là bản tóm tắt thông tin mà agent có thể biết trước khi chọn action. State phải được dựng theo đúng cutoff thời gian của quyết định.

### 5.1. Ví dụ state cho nền tảng học tập

| Nhóm feature | Ví dụ | Ý nghĩa |
|---|---|---|
| Tiến độ | Tỷ lệ hoàn thành khóa học, bài đang học | Học viên đang ở giai đoạn nào |
| Năng lực | Điểm quiz gần đây, mastery estimate | Mức độ nắm kiến thức |
| Lịch sử | Số bài đã học, chuỗi bỏ qua, thời gian từ lần học trước | Hành vi trước quyết định |
| Context | Giờ, ngày trong tuần, thiết bị, loại phiên | Điều kiện hiện tại |
| Mục tiêu | Mục tiêu học tập đã khai báo, deadline | Nhu cầu có trước quyết định |
| Availability | Danh sách bài học/câu hỏi đang mở | Các action hợp lệ tại thời điểm đó |

### 5.2. State phải point-in-time correct

Giả sử một action được chọn lúc 09:00. Feature `quiz_score_latest` chỉ được lấy từ các quiz đã nộp trước 09:00. Điểm quiz lúc 09:30 là kết quả sau action, không được đưa vào \(s_t\).

Mỗi feature nên có:

- Event time: thời điểm sự kiện thực sự xảy ra.
- Ingestion/processing time: thời điểm hệ thống nhận hoặc xử lý sự kiện.
- Snapshot/cutoff: thời điểm state được dựng.
- Nguồn và phiên bản feature logic.

Khi sự kiện đến trễ, cần quyết định liệu nó đã có sẵn cho policy tại thời điểm đó hay chưa. Không dùng event time đơn thuần để giả định hệ thống đã biết sự kiện.

### 5.3. State snapshot hay state tái dựng?

Tốt nhất log trực tiếp state snapshot hoặc feature vector đã dùng tại thời điểm quyết định, kèm schema/version. Nếu chỉ có raw events, phải tái dựng state bằng dữ liệu có sẵn trước decision time và đúng logic của policy lúc đó.

Nếu feature pipeline đã thay đổi, không nên âm thầm dựng state lịch sử bằng logic hiện tại rồi xem đó là state mà policy cũ từng nhìn thấy. Cần lưu version hoặc ghi rõ đây là state tái dựng.

## 6. Xác định action và tập hành động hợp lệ

Action là quyết định mà agent/policy thực sự áp dụng, không phải mọi lựa chọn được tạo ra trong candidate list.

Ví dụ:

- `lesson_104`: đề xuất bài học số 104.
- `quiz_12`: đề xuất bài kiểm tra số 12.
- `review_topic_3`: đề xuất ôn tập chủ đề 3.
- `end_session`: kết thúc hoặc không đưa thêm nội dung.

### 6.1. Action ID phải có ngữ nghĩa ổn định

Nếu action ID được tái sử dụng cho nội dung khác sau khi catalog cập nhật, cần lưu item/content version hoặc snapshot metadata. Nếu không, cùng một action ID trong hai thời điểm có thể đại diện cho hai hành động khác nhau.

### 6.2. Candidate/action mask

Tại mỗi state, chỉ một tập hành động có thể thực hiện:

\[
\mathcal{A}(s_t)\subseteq\mathcal{A}.
\]

Ví dụ một bài học chưa được phát hành, không có quyền truy cập hoặc đã hoàn thành thì không phải action hợp lệ. Nên log:

- Candidate action IDs.
- Eligibility mask hoặc lý do loại.
- Action cuối cùng được chọn.
- Action thực sự được gửi tới môi trường.

Không nhầm candidate với action. Nếu hệ thống tạo 100 candidate nhưng chỉ hiển thị một item, transition phải ghi hành động đã được thực hiện theo định nghĩa bài toán.

### 6.3. Action dạng slate hoặc tổ hợp

Nếu policy chọn một danh sách có thứ tự, action có thể là cả slate thay vì một item riêng lẻ. Khi đó cần lưu:

- Toàn bộ slate và thứ tự.
- Candidate set tại request.
- Quy tắc chọn tuần tự hoặc xác suất joint của slate.
- Những item thực sự được render/viewable.

Tách slate thành các action độc lập có thể làm mất tương tác giữa vị trí và item. Chỉ làm vậy nếu MDP được định nghĩa rõ để xử lý từng vị trí.

## 7. Xác định reward và quy kết kết quả

Reward biểu diễn mức độ tốt/xấu của kết quả theo mục tiêu đã chọn. Đây là quyết định sản phẩm quan trọng, không chỉ là phép cộng các event có sẵn.

Ví dụ reward cho một hoạt động học:

- Hoàn thành bài học: \(+1\).
- Cải thiện điểm kiểm tra: \(+2\).
- Bỏ qua nội dung ngay lập tức: \(-0.2\).
- Rời phiên vì lỗi kỹ thuật: có thể là penalty hoặc trạng thái sự cố riêng.

Các con số trên chỉ minh họa. Cần kiểm chứng với mục tiêu học tập và không nên thưởng click nếu click không đồng nghĩa học hiệu quả.

### 7.1. Reward nhiều thành phần

Có thể lưu vector reward thô:

\[
\mathbf{r}_t=
(r_t^{completion},r_t^{learning},r_t^{retention},r_t^{cost}).
\]

Sau đó xác định reward tổng:

\[
r_t=w_1r_t^{completion}
+w_2r_t^{learning}
+w_3r_t^{retention}
-w_4r_t^{cost}.
\]

Lưu từng thành phần riêng để có thể kiểm tra và thay đổi trọng số mà không phải tái dựng event log.

### 7.2. Reward shaping

Reward shaping thêm tín hiệu phụ để hỗ trợ học. Một dạng potential-based shaping:

\[
F(s_t,s_{t+1})=
\gamma\Phi(s_{t+1})-\Phi(s_t).
\]

Trong các điều kiện lý thuyết thích hợp, dạng shaping này có thể giữ nguyên policy tối ưu. Một penalty tùy ý cho mỗi hành động hoặc một reward cho chỉ số proxy không có bảo đảm đó.

### 7.3. Reward hacking và proxy objective

Nếu thưởng số lần click, policy có thể học cách đưa nội dung giật gân lên đầu. Nếu thưởng thời lượng phiên, policy có thể kéo dài phiên thay vì giúp người học đạt mục tiêu.

Nên:

- Xác định outcome có ý nghĩa thực.
- Theo dõi guardrail như tỷ lệ bỏ học, khiếu nại hoặc kết quả học tập.
- Đánh giá theo cohort và thời gian dài hơn.
- Kiểm tra policy có khai thác loophole của reward hay không.

### 7.4. Reward attribution và delayed outcome

Một hành động ở bước \(t\) có thể dẫn đến kết quả sau nhiều bước. Cần định nghĩa:

- Cửa sổ thời gian quy kết.
- Kết quả thuộc action nào nếu có nhiều action liên tiếp.
- Cách xử lý nhiều outcome hoặc outcome trùng lặp.
- Cách xử lý outcome đến trễ, cancel hoặc đảo ngược.
- Có chia reward theo bước hay ghi reward tại thời điểm outcome.

Không gán toàn bộ kết quả cuối episode cho mọi action nếu chưa có quy tắc credit assignment. Cách phân bổ reward phải nhất quán giữa train, validation và đánh giá policy.

## 8. Next state, transition và thứ tự thời gian

Next state là trạng thái sau khi action đã tác động lên môi trường:

\[
s_t\xrightarrow{a_t,r_t}s_{t+1}.
\]

Nó không nhất thiết là dòng log kế tiếp theo thứ tự ghi vào database. Log có thể đến trễ, bị lặp hoặc xen kẽ nhiều user.

### 8.1. Xây transition theo episode

Chỉ nối hai quyết định liên tiếp nếu chúng thuộc cùng episode và cùng thực thể, theo thứ tự event time hợp lệ. Không nối bước cuối của một user với bước đầu của user khác.

### 8.2. State sau action và state trước action kế tiếp

Trong một số hệ thống, state trước action kế tiếp có thể dùng làm next state của action trước. Nhưng nếu giữa hai decision có sự kiện môi trường quan trọng, timeout hoặc thay đổi context, state snapshot sau action sẽ đáng tin hơn.

Nên log trực tiếp state sau action nếu có thể; nếu phải dựng từ decision kế tiếp, ghi rõ giả định và khoảng thời gian chuyển tiếp.

### 8.3. Thời gian không đều

Nếu các bước cách nhau không đều, discount theo step có thể không phản ánh đúng thời gian thực. Với discount liên tục theo thời gian:

\[
\gamma(\Delta t)=e^{-\beta\Delta t},
\]

trong đó \(\Delta t\) là thời gian giữa hai trạng thái và \(\beta\) là hệ số suy giảm theo thời gian.

Nếu dùng một \(\gamma\) cố định theo bước, cần bảo đảm định nghĩa step/horizon có ý nghĩa và nhất quán.

## 9. Episode, terminal và truncated

Episode là một chuỗi tương tác thuộc cùng một nhiệm vụ hoặc giai đoạn được mô hình hóa. Không nhất thiết episode phải bằng một phiên đăng nhập.

Ví dụ episode có thể là:

- Một lần học một module.
- Một phiên luyện tập đến khi đạt mục tiêu.
- Một nhiệm vụ chăm sóc khách hàng.
- Một phiên điều khiển thiết bị.

### 9.1. True terminal

Episode kết thúc vì môi trường đạt trạng thái cuối theo định nghĩa bài toán, ví dụ hoàn thành nhiệm vụ hoặc trạng thái không thể tiếp tục.

### 9.2. Truncated / censored

Episode dừng ghi nhận do timeout, hết cửa sổ dữ liệu, người dùng tạm rời đi hoặc log bị cắt, trong khi trạng thái MDP có thể chưa terminal.

Phân biệt hai trường hợp:

| Trường | Ý nghĩa |
|---|---|
| `terminated` | Môi trường thật sự đi vào trạng thái terminal |
| `truncated` | Chuỗi quan sát bị dừng theo giới hạn hoặc quy tắc thu thập |

Với nhiều thuật toán, terminal mask quyết định có bootstrap giá trị tương lai hay không. Nếu nhầm timeout thành terminal, mô hình có thể đánh giá thấp return ở cuối cửa sổ. Nếu nhầm terminal thành truncated, mô hình có thể bootstrap qua một trạng thái đã kết thúc.

### 9.3. Episode boundary phải được định nghĩa nghiệp vụ

Không tách episode chỉ vì khoảng cách giữa hai event dài tùy tiện. Nếu chọn session gap 30 phút làm ranh giới, cần ghi rõ đó là giả định. Một nhiệm vụ học có thể tiếp tục qua nhiều phiên.

## 10. Chính sách thu thập (behavior policy)

Behavior policy là policy đã chọn hành động và tạo ra log:

\[
\mu(a_t\mid s_t)
\]

hoặc tổng quát hơn:

\[
\mu(a_t\mid h_t,c_t),
\]

với \(h_t\) là lịch sử và \(c_t\) là context/candidate set.

Offline RL cần biết dữ liệu đến từ policy nào vì phân phối hành động trong dataset phụ thuộc policy đó. Một policy mới có thể chọn hành động khác hẳn hành động trong log.

### 10.1. Thông tin cần lưu

- `behavior_policy_id`.
- `behavior_policy_version`.
- Thời điểm triển khai policy.
- Feature/state schema version.
- Candidate set và action mask.
- Action được chọn.
- Xác suất chọn action tại thời điểm quyết định (propensity), nếu có.
- Exploration/randomization configuration.
- Các rule override, fallback hoặc human intervention.

### 10.2. Propensity

Propensity là xác suất behavior policy chọn hành động đã quan sát trong điều kiện state/context/candidate set:

\[
\mu(a_t\mid s_t,\mathcal{A}(s_t)).
\]

Với policy ngẫu nhiên, cần log xác suất tại thời điểm chọn action. Không thể khôi phục chính xác propensity chỉ từ tần suất action trong toàn bộ log vì xác suất còn phụ thuộc state và candidate set.

### 10.3. Policy tất định

Nếu behavior policy luôn chọn cùng một action trong một state, propensity của action đã chọn có thể bằng 1. Nhưng các action khác có xác suất 0 trong dữ liệu. Không có support cho những action đó nên không thể đánh giá đáng tin một policy mới chọn chúng chỉ bằng importance sampling.

Propensity bằng 1 cho action đã chọn không có nghĩa dataset hỗ trợ mọi action.

### 10.4. Policy mixture và thay đổi phiên bản

Nếu log được tạo bởi nhiều policy/version, cần lưu version cho từng decision. Không nên gộp tất cả thành một behavior policy duy nhất nếu hành vi thu thập khác nhau.

Khi cần đánh giá policy mục tiêu, propensity phải tương ứng với policy thực sự tạo từng dòng. Nếu không có thông tin này, cần nêu rõ OPE nào còn có thể thực hiện và mức độ tin cậy bị giới hạn.

## 11. Coverage và support của dataset

Một offline dataset có thể rất lớn nhưng vẫn không đủ để đánh giá policy mới.

### 11.1. State coverage

Dataset có đại diện các state mà policy mới sẽ gặp không? Nếu policy mới đưa hệ thống vào trạng thái hiếm hoặc chưa từng thấy, mô hình value/dynamics phải ngoại suy.

### 11.2. Action coverage

Ở các state quan trọng, dataset có chứa những action mà policy mới có thể chọn không?

### 11.3. Support / overlap

Với policy mục tiêu \(\pi\), cần có support từ behavior policy \(\mu\) cho những hành động mà \(\pi\) muốn thực hiện:

\[
\pi(a\mid s)>0
\quad\Rightarrow\quad
\mu(a\mid s)>0
\]

ở các state liên quan, theo điều kiện overlap cần thiết của phương pháp đánh giá.

Nếu behavior policy không bao giờ chọn một action trong một state, dataset không chứa bằng chứng trực tiếp về outcome của action đó tại state ấy.

### 11.4. Effective sample size

Importance weights có thể rất lệch. Một vài trajectory có trọng số cực lớn sẽ chi phối ước lượng. Effective sample size (ESS) là chỉ báo hữu ích:

\[
ESS=\frac{(\sum_i w_i)^2}{\sum_i w_i^2}.
\]

ESS thấp so với số trajectory cho thấy ước lượng dựa vào rất ít mẫu có trọng số đáng kể.

## 12. Thiết kế schema cho offline RL dataset

Nên giữ cả raw event log và bảng transition đã chuẩn hóa. Không ghi đè log gốc bằng các giá trị reward/next state đã suy diễn.

### 12.1. Bảng decision/transition

| Field | Kiểu/ý nghĩa | Bắt buộc hoặc điều kiện |
|---|---|---|
| `episode_id` | ID episode | Bắt buộc |
| `step_id` | Thứ tự bước trong episode | Bắt buộc |
| `decision_id` | ID quyết định duy nhất | Bắt buộc |
| `entity_id` | User/agent/device được theo dõi | Bắt buộc theo bài toán |
| `decision_time` | Thời điểm policy chọn action | Bắt buộc |
| `state` | Feature snapshot trước action | Bắt buộc |
| `action_id` | Action thực sự đã thực hiện | Bắt buộc |
| `candidate_set` | Các action hợp lệ | Rất nên có |
| `action_mask` | Các action bị loại/không hợp lệ | Khi action space cần mask |
| `reward` | Reward đã quy kết | Bắt buộc theo reward definition |
| `reward_components` | Thành phần reward thô | Rất nên có |
| `next_state` | Feature snapshot sau action | Bắt buộc cho transition không terminal |
| `terminated` | True terminal flag | Bắt buộc |
| `truncated` | Cờ bị cắt/timeout | Rất nên có |
| `behavior_policy_id/version` | Chính sách thu thập | Bắt buộc nếu biết |
| `behavior_propensity` | Xác suất chọn action | Cần cho nhiều OPE estimator |
| `state_schema_version` | Phiên bản state | Rất nên có |
| `reward_version` | Phiên bản reward logic | Rất nên có |
| `source` | Nguồn hoặc môi trường | Rất nên có |

### 12.2. Bảng raw events

Nên giữ event ID, event type, event time, ingestion time, entity ID, episode/session ID, decision/impression ID, payload và source. Raw event hỗ trợ tái dựng reward và điều tra sai lệch.

### 12.3. Bảng trajectory

Có thể lưu một bảng trajectory summary gồm:

- episode length.
- total return.
- start/end time.
- behavior policy versions xuất hiện.
- terminal reason.
- data completeness flags.
- source/domain.

Trajectory summary hữu ích để phân tích phân phối episode và bootstrap confidence intervals theo đơn vị độc lập.

## 13. Quy trình biến raw log thành transition

Một pipeline tham khảo:

1. Chuẩn hóa ID, timezone, event type và đơn vị.
2. Khử duplicate theo event ID/idempotency key.
3. Xác định decision event và action thực sự đã thực hiện.
4. Tái dựng state tại decision time bằng dữ liệu có sẵn lúc đó.
5. Tái dựng candidate set/action mask.
6. Gắn reward theo attribution rule và reward version.
7. Tái dựng next state sau action.
8. Xác định episode, step order, terminal và truncated.
9. Gắn behavior policy version và propensity.
10. Kiểm tra tính hợp lệ, coverage và các bất thường.
11. Tạo split theo thời gian/episode/entity theo mục tiêu đánh giá.
12. Version hóa dataset và lưu lineage về raw events.

Không tạo transition bằng cách chỉ sort mọi log theo timestamp rồi shift một dòng. Cần group đúng episode/entity, phân biệt event loại nào tạo decision, và bảo đảm next state thuộc cùng trajectory.

## 14. Kiểm tra chất lượng dữ liệu

### 14.1. Kiểm tra khóa và thứ tự

- `decision_id` không null và duy nhất.
- `episode_id`/`entity_id` hợp lệ.
- `step_id` tăng theo thứ tự trong episode.
- `decision_time` không đi ngược thời gian nếu không có lý do.
- Một transition không nối hai entity hoặc episode khác nhau.

### 14.2. Kiểm tra state/action

- Feature state không chứa outcome tương lai.
- Action có trong candidate set tại thời điểm quyết định.
- Action được log là action thực sự gửi tới môi trường.
- Action ID ánh xạ đúng phiên bản item/hành động.
- Feature không bị sai đơn vị hoặc schema.

### 14.3. Kiểm tra reward

- Reward hữu hạn, đúng kiểu và trong miền dự kiến.
- Reward được gắn đúng action/episode.
- Không cộng đôi event trùng.
- Cửa sổ attribution đã trưởng thành.
- Reward components có thể tái tạo tổng reward.

### 14.4. Kiểm tra next state và terminal

- Transition không terminal phải có next state đủ dùng.
- Terminal và truncated không bị gộp.
- Không bootstrap qua true terminal.
- Không tự xem timeout là terminal nếu MDP chưa kết thúc.
- Không tạo transition xuyên episode.

### 14.5. Kiểm tra policy/propensity

- Policy version có mặt.
- Propensity nằm trong \((0,1]\) cho action đã chọn khi được log.
- Candidate set khớp với action space tại thời điểm đó.
- Không gán propensity bằng tần suất toàn cục thay cho xác suất conditional.
- Policy deterministic phải được ghi rõ.

### 14.6. Kiểm tra phân phối

Phân tích:

- State coverage theo thời gian, segment và policy version.
- Action frequency theo state/segment.
- Reward distribution và tỷ lệ reward dương/âm.
- Episode length và terminal reasons.
- Propensity quantiles và số action có propensity rất nhỏ.
- Tỷ lệ missing, duplicate và delayed events.

## 15. Confounding và selection bias trong log hành vi

Log lịch sử không phải thí nghiệm ngẫu nhiên mặc định. Policy cũ có thể chọn action dựa trên các biến mà dataset mới không lưu.

Ví dụ nhân viên hỗ trợ chỉ đề xuất bài ôn tập khi họ nhận thấy học viên đang gặp khó khăn. Nếu trạng thái “đã được nhân viên đánh giá khó khăn” không có trong log, dữ liệu có thể cho thấy bài ôn tập liên quan với kết quả thấp. Điều đó không chứng minh bài ôn tập gây ra kết quả thấp.

### 15.1. Unobserved confounding

Một biến ẩn có thể ảnh hưởng cả action được chọn và reward. Khi đó, so sánh reward trung bình giữa các action bị nhiễu.

### 15.2. Selection bias

Chỉ một số state/action được policy cũ chọn và ghi nhận. Các trường hợp không được chọn không có outcome tương ứng. Không thể suy ra hiệu quả của chúng chỉ từ log đã quan sát.

### 15.3. Cách giảm rủi ro

- Log đầy đủ state/context mà behavior policy sử dụng.
- Log candidate set và action probability.
- Giữ các thí nghiệm randomized/exploration có kiểm soát khi phù hợp.
- Phân tích support theo segment.
- Dùng OPE với giả định rõ ràng và báo uncertainty.
- Không diễn giải tương quan hành vi thành quan hệ nhân quả.

## 16. Off-policy evaluation (OPE)

OPE ước lượng giá trị của policy mục tiêu \(\pi\) bằng dữ liệu được thu thập bởi behavior policy \(\mu\), không cần triển khai policy mới ngay.

### 16.1. Importance Sampling (IS)

Với trajectory \(\tau\), importance ratio:

\[
\rho(\tau)=
\prod_{t=0}^{T}
\frac{\pi(a_t\mid s_t)}
{\mu(a_t\mid s_t)}.
\]

Ước lượng trajectory IS:

\[
\hat V_{IS}(\pi)=
\frac{1}{N}\sum_{i=1}^{N}
\rho(\tau_i)G(\tau_i).
\]

IS reweight trajectory theo mức độ policy mục tiêu có thể tạo ra trajectory đó so với behavior policy.

### 16.2. Weighted Importance Sampling

Weighted IS chuẩn hóa trọng số:

\[
\hat V_{WIS}(\pi)=
\frac{\sum_i\rho(\tau_i)G(\tau_i)}
{\sum_i\rho(\tau_i)}.
\]

WIS thường giảm phương sai so với IS nhưng có thể có bias hữu hạn mẫu. Nếu tổng trọng số bằng 0, policy mục tiêu không được hỗ trợ trong mẫu và estimator không xác định.

### 16.3. Per-decision importance sampling

Thay vì nhân tỷ số cho cả trajectory rồi áp vào toàn bộ return, per-decision IS dùng tích tỷ số đến thời điểm \(t\) cho reward ở bước đó. Cách này có thể giảm phương sai trong một số tình huống nhưng vẫn nhạy với propensity nhỏ và support kém.

### 16.4. Direct Method và Fitted Q Evaluation

- Direct Method học mô hình reward/transition hoặc value từ dữ liệu rồi đánh giá policy trong mô hình.
- Fitted Q Evaluation (FQE) học \(Q^\pi(s,a)\) cho policy mục tiêu bằng cách lặp cập nhật trên dataset cố định.

Các phương pháp model-based có thể sai khi mô hình dynamics ngoại suy ngoài support. FQE phụ thuộc chất lượng function approximation, coverage và cách xử lý terminal/truncated.

### 16.5. Doubly Robust

Doubly Robust kết hợp mô hình value/reward với importance weighting. Trong một số điều kiện, estimator có thể vững hơn khi một trong hai thành phần được mô hình hóa đủ tốt. Nhưng nó không loại bỏ mọi bias do confounding, thiếu support hoặc log sai.

Nên so sánh nhiều estimator và báo khoảng tin cậy thay vì dựa vào một con số OPE duy nhất.

## 17. Support, extrapolation error và rủi ro policy mới

Offline RL dễ gặp extrapolation error: Q-function dự đoán giá trị cao cho action mà dataset ít hoặc chưa từng quan sát.

Một policy có thể khai thác sai số này bằng cách chọn action có Q ước lượng cao nhưng không có bằng chứng thực tế. Các thuật toán offline RL như Conservative Q-Learning (CQL), Implicit Q-Learning (IQL) hoặc Batch-Constrained methods được thiết kế để hạn chế một số dạng ngoại suy, nhưng không thể sửa một dataset sai hoặc thiếu thông tin state/action.

Trước khi huấn luyện:

- Đo coverage theo state-action.
- Kiểm tra action mới policy muốn chọn có nằm trong support không.
- Kiểm tra propensity rất nhỏ.
- So policy mới với behavior policy.
- Xem hiệu quả theo segment, không chỉ trung bình.

Nếu policy mới cần hành động ngoài support, cần thu thập thêm dữ liệu có kiểm soát, dùng constraint/behavior regularization hoặc giới hạn policy trong vùng được hỗ trợ.

## 18. Chia tập và đánh giá offline RL

Không random split từng transition nếu các transition trong cùng episode có phụ thuộc tuần tự.

Các cách split:

- Theo thời gian: train trên giai đoạn cũ, validation/test trên giai đoạn sau.
- Theo episode: giữ nguyên episode trong một split.
- Theo entity: giữ một nhóm user/device riêng để kiểm tra generalization sang đối tượng mới.
- Theo policy version: kiểm tra robustness với policy thu thập khác nhau.

Có thể cần nhiều split để trả lời nhiều câu hỏi khác nhau. Nếu mục tiêu là dự đoán trên user cũ trong tương lai, temporal split là quan trọng. Nếu mục tiêu là user mới, cần entity split.

### 18.1. Không leakage qua feature và reward

- Feature state chỉ dùng dữ liệu trước decision time.
- Reward được gắn sau action theo horizon đã định.
- Không dùng tổng return của episode làm feature tại từng bước.
- Không dùng next-state outcome để sửa state hiện tại.
- Không dùng test trajectory để tune policy hoặc reward weights.

### 18.2. Confidence interval

Các transition trong một episode không độc lập. Khi bootstrap, nên lấy mẫu theo episode hoặc entity phù hợp, không lấy mẫu ngẫu nhiên từng dòng nếu điều đó phá cấu trúc phụ thuộc.

## 19. Ví dụ Python: tái dựng transition từ decision log

Giả sử mỗi dòng trong `decision_log` là một quyết định đã được thực hiện. Log có state snapshot trước hành động, reward đã được quy kết theo reward version, next-state snapshot, terminal flags và propensity. Đây là schema dành cho dataset cần hỗ trợ OPE bằng propensity; nếu nguồn không log propensity, vẫn có thể tạo một số dạng transition dataset nhưng phải đánh dấu giới hạn đánh giá.

~~~python
import numpy as np
import pandas as pd

state_columns = [
    "mastery_score",
    "recent_skip_count",
    "minutes_since_last_session",
]
next_state_columns = [
    "next_mastery_score",
    "next_recent_skip_count",
    "next_minutes_since_last_session",
]

required = [
    "episode_id",
    "step_id",
    "decision_id",
    "user_id",
    "decision_time",
    "action_id",
    "reward",
    "terminated",
    "truncated",
    "behavior_policy_id",
    "behavior_propensity",
    *state_columns,
    *next_state_columns,
]

missing_columns = sorted(set(required) - set(decision_log.columns))
if missing_columns:
    raise ValueError(f"Missing columns: {missing_columns}")

transitions = decision_log[required].copy()
transitions["decision_time"] = pd.to_datetime(
    transitions["decision_time"], utc=True
)
transitions = transitions.sort_values(
    ["episode_id", "step_id"]
).reset_index(drop=True)

if transitions["decision_id"].isna().any():
    raise ValueError("decision_id contains null values")
if transitions["decision_id"].duplicated().any():
    raise ValueError("decision_id must be unique")
if transitions.duplicated(["episode_id", "step_id"]).any():
    raise ValueError("episode_id + step_id must be unique")
if transitions["action_id"].isna().any():
    raise ValueError("Every transition needs an executed action")
if not np.isfinite(transitions["reward"]).all():
    raise ValueError("Reward must be finite")

propensity = transitions["behavior_propensity"]
valid_propensity = propensity.between(0, 1, inclusive="right")
if propensity.isna().any() or not valid_propensity.all():
    raise ValueError("Logged propensity must be in (0, 1]")

transitions["terminated"] = transitions["terminated"].astype(bool)
transitions["truncated"] = transitions["truncated"].astype(bool)
if (transitions["terminated"] & transitions["truncated"]).any():
    raise ValueError("A step cannot be both terminated and truncated")

nonterminal = ~transitions["terminated"]
missing_next_state = transitions[next_state_columns].isna().any(axis=1)
if (nonterminal & missing_next_state).any():
    raise ValueError("Nonterminal transitions need a next-state snapshot")

print("Transitions:", len(transitions))
print("Episodes:", transitions["episode_id"].nunique())
print("Terminal steps:", int(transitions["terminated"].sum()))
print("Truncated steps:", int(transitions["truncated"].sum()))
~~~

Đây là ví dụ kiểm tra và chuẩn hóa bảng decision-level đã có next-state snapshot. Hai cột terminal flag phải được parse thành boolean trước khi chạy; không dùng chuỗi văn bản như `"False"` vì chuyển chuỗi sang bool trong Python sẽ cho kết quả True. Trong hệ thống thực, `behavior_propensity` có thể không được ghi; khi đó không được tự điền giá trị giả để làm OPE chạy được. Hãy đánh dấu thiếu propensity và giới hạn các phương pháp đánh giá tương ứng.

## 20. Ví dụ Python: dựng next state từ decision kế tiếp

Nếu hệ thống không lưu next-state snapshot nhưng mỗi decision có state snapshot, có thể dùng state ở decision tiếp theo làm proxy trong cùng episode. Chỉ dùng cách này khi hai snapshot thực sự tương ứng với trạng thái kế tiếp theo định nghĩa MDP.

~~~python
import pandas as pd

log = decision_log.sort_values(
    ["user_id", "episode_id", "step_id"]
).copy()

state_columns = [
    "mastery_score",
    "recent_skip_count",
    "minutes_since_last_session",
]

grouped = log.groupby(["user_id", "episode_id"], sort=False)
for column in state_columns:
    log[f"next_{column}"] = grouped[column].shift(-1)

log["has_next_decision"] = grouped["step_id"].shift(-1).notna()

# Một transition không terminal/truncated mà không có next decision
# cần được điều tra hoặc bổ sung final observation.
missing_continuation = (
    ~log["terminated"].astype(bool)
    & ~log["truncated"].astype(bool)
    & ~log["has_next_decision"]
)

if missing_continuation.any():
    raise ValueError(
        "Nonterminal final steps need an explicit final next-state observation"
    )
~~~

Cách dựng này không phù hợp nếu giữa hai decision có các sự kiện làm thay đổi state mà snapshot kế tiếp không phản ánh đúng thời điểm chuyển tiếp, hoặc nếu episode bị cắt mà final observation không được ghi. Khi có thể, hãy log post-action observation trực tiếp.

## 21. Ví dụ Python: Weighted Importance Sampling

Giả sử dataset đã có `target_probability` là xác suất policy mục tiêu chọn action đã log tại từng state, và `behavior_propensity` là xác suất của behavior policy. Mỗi episode có reward theo bước.

~~~python
import numpy as np

def weighted_trajectory_is(
    transitions,
    gamma=0.99,
    max_weight=None,
):
    if not 0 <= gamma <= 1:
        raise ValueError("gamma must be between 0 and 1")

    episode_returns = []
    log_weights = []

    for _, episode in transitions.groupby("episode_id", sort=False):
        episode = episode.sort_values("step_id")

        target_p = episode["target_probability"].to_numpy(dtype=float)
        behavior_p = episode["behavior_propensity"].to_numpy(dtype=float)
        rewards = episode["reward"].to_numpy(dtype=float)

        if (
            np.any(~np.isfinite(target_p))
            or np.any(~np.isfinite(behavior_p))
            or np.any(behavior_p <= 0)
            or np.any(behavior_p > 1)
            or np.any(target_p < 0)
            or np.any(target_p > 1)
            or np.any(~np.isfinite(rewards))
        ):
            raise ValueError("Invalid action probabilities")

        if "truncated" in episode and episode["truncated"].astype(bool).any():
            raise ValueError("Handle censored episodes before trajectory IS")

        if "terminated" in episode:
            terminated = episode["terminated"].astype(bool).to_numpy()
            if terminated[:-1].any():
                raise ValueError("Rows continue after a terminal step")

        if np.any(target_p == 0):
            log_weight = -np.inf
        else:
            log_weight = float(
                np.sum(np.log(target_p) - np.log(behavior_p))
            )

        if max_weight is not None:
            if not np.isfinite(max_weight) or max_weight <= 0:
                raise ValueError("max_weight must be positive")
            log_weight = min(log_weight, np.log(max_weight))

        discounts = gamma ** np.arange(len(rewards))
        episode_return = float(np.sum(discounts * rewards))

        log_weights.append(log_weight)
        episode_returns.append(episode_return)

    log_weights = np.asarray(log_weights, dtype=float)
    finite = np.isfinite(log_weights)
    if not finite.any():
        raise ValueError("No support for the target policy in these trajectories")

    # Normalize in log space to avoid overflow for long trajectories.
    weights = np.zeros_like(log_weights)
    weights[finite] = np.exp(log_weights[finite] - log_weights[finite].max())
    returns = np.asarray(episode_returns, dtype=float)
    denominator = weights.sum()

    estimate = np.sum(weights * returns) / denominator
    ess = (weights.sum() ** 2) / np.sum(weights ** 2)
    return float(estimate), float(ess)
~~~

Đây là Weighted Trajectory Importance Sampling minh họa. Tích nhiều tỷ số có thể tạo trọng số cực lớn hoặc cực nhỏ khi episode dài; clipping làm giảm phương sai nhưng đưa thêm bias. Cần báo có clipping hay không, phân phối weights, ESS và khoảng tin cậy. `target_probability` phải được tính cho đúng action đã log, đúng state/context và cùng candidate set. Ví dụ dưới đây chỉ dùng episode đầy đủ; episode bị truncated/censored cần phương pháp xử lý censoring hoặc ước lượng bootstrap phù hợp trước khi đưa vào estimator này.

Nếu action probability bằng 0 dưới target policy cho một action đã log, tỷ số tại bước đó bằng 0. Nếu behavior propensity bằng 0, transition đó không thể xuất hiện hợp lệ dưới behavior policy và phép chia không xác định; không được sửa bằng cách thay 0 thành epsilon mà không phân tích.

## 22. Diễn giải kết quả OPE một cách thận trọng

Một OPE estimate cao không đồng nghĩa policy mới chắc chắn tốt hơn khi triển khai.

Cần kiểm tra:

- Support/overlap của target policy với behavior policy.
- ESS và độ phân tán importance weights.
- Kết quả có ổn định giữa IS, WIS, FQE hoặc DR không.
- Confidence interval có đủ hẹp để ra quyết định không.
- Policy có chọn action chưa từng xuất hiện trong log không.
- Dataset có confounding hoặc logging gaps không.
- Reward có phản ánh mục tiêu sản phẩm và guardrails không.

Nếu các estimator mâu thuẫn mạnh, đó là dấu hiệu cần điều tra coverage, model error hoặc giả định OPE, không phải chọn estimator cho kết quả đẹp nhất.

Không dùng OPE để biện minh cho policy vượt khỏi support hoặc gây rủi ro lớn mà chưa có kiểm thử an toàn và thử nghiệm triển khai phù hợp.

## 23. Những giới hạn thường gặp của offline RL

### 23.1. Thiếu support

Policy mới chọn action không được log bao phủ. Mô hình value ngoại suy và có thể dự đoán quá cao.

### 23.2. Behavior policy không được ghi nhận

Thiếu policy version, candidate set hoặc propensity làm OPE yếu đi và khó giải thích selection mechanism.

### 23.3. State thiếu thông tin

State không đủ Markov hoặc thiếu context mà policy cũ đã dùng. Mô hình học quan hệ sai giữa action và reward.

### 23.4. Reward sai hoặc quá hẹp

Reward proxy có thể khuyến khích hành vi không mong muốn hoặc bỏ qua outcome dài hạn.

### 23.5. Log bị censor hoặc delayed

Episode bị cắt, outcome đến trễ hoặc event bị mất làm reward/transition sai.

### 23.6. Confounding

Policy cũ chọn action theo biến ẩn, khiến so sánh outcome không phản ánh tác động của action.

### 23.7. Thay đổi môi trường

Catalog, người dùng, chính sách hoặc hệ thống thay đổi khiến dataset lịch sử không còn đại diện.

## 24. Checklist trước khi tạo offline RL dataset

- [ ] Đã xác định bài toán có tính tuần tự và MDP/POMDP phù hợp.
- [ ] Đã định nghĩa state, action, reward, next state và episode.
- [ ] State chỉ dùng thông tin có sẵn tại decision time.
- [ ] Action là hành động thực sự được thực hiện, không chỉ candidate.
- [ ] Candidate set và action mask được lưu khi có thể.
- [ ] Reward có mục tiêu, version, thành phần và attribution window rõ.
- [ ] Delayed reward, cancel và duplicate event được xử lý.
- [ ] Next state phản ánh đúng hậu quả của action.
- [ ] Terminal và truncated được phân biệt.
- [ ] Episode boundary và step order được định nghĩa nghiệp vụ.
- [ ] Behavior policy ID/version được lưu.
- [ ] Propensity được log đúng conditional probability khi policy hỗ trợ.
- [ ] Deterministic policy và các vùng action không có support được nhận diện.
- [ ] State/action coverage được kiểm tra theo segment và thời gian.
- [ ] Confounding, selection bias và missing logs được phân tích.
- [ ] Dataset split giữ nguyên episode và phù hợp mục tiêu thời gian/entity.
- [ ] OPE có nhiều estimator, ESS và uncertainty khi áp dụng.
- [ ] Raw events, transition table và lineage được version hóa.
- [ ] Có supervised/behavior-policy baseline và guardrails để so sánh.

## 25. Bài tập thực hành

### Bài tập 1 — Xác định MDP

Một ứng dụng học tập đề xuất bài tiếp theo cho học viên. Hệ thống log tiến độ khóa học, điểm quiz trước đó, bài được đề xuất, thời gian học và trạng thái hoàn thành.

1. Đề xuất state có thể quan sát trước quyết định.
2. Xác định action space và candidate mask.
3. Đề xuất reward gồm ít nhất hai thành phần.
4. Nêu một biến có nguy cơ leakage nếu được thêm vào state.

### Bài tập 2 — Terminal hay truncated?

Một học viên kết thúc phiên vì ba lý do: hoàn thành module; đóng trình duyệt do timeout; và mất kết nối mạng trước khi hệ thống nhận được kết quả.

1. Trường hợp nào có thể là true terminal?
2. Trường hợp nào cần đánh dấu truncated/censored?
3. Cần log thêm thông tin gì để phân biệt?

### Bài tập 3 — Propensity và support

Behavior policy chọn action A với xác suất 0,8 và action B với xác suất 0,2 trong một state. Policy mới chọn B với xác suất 0,9 và A với xác suất 0,1.

1. Tính importance ratio cho action A và B.
2. Nếu behavior policy không bao giờ chọn C, có thể đánh giá policy mới chọn C ở state đó bằng IS không?
3. Vì sao propensity cần được log theo state/candidate set?

### Bài tập 4 — Reward attribution

Một học viên được đề xuất bài học A, sau đó bài quiz B, rồi hoàn thành cả module sau hai ngày. Hệ thống muốn thưởng \(+5\) cho hoàn thành.

1. Vì sao không nên tự động gán \(+5\) cho cả hai action?
2. Nêu hai quy tắc attribution có thể thử.
3. Cần lưu những event và version nào để tính lại reward?

### Bài tập 5 — Kiểm tra offline dataset

Dataset có 1 triệu transition nhưng:

- 40% thiếu propensity.
- 15% transition không có next state dù không terminal.
- 70% action thuộc một policy version cũ.
- 5% episode có step_id trùng.

1. Những lỗi nào cần xử lý trước khi huấn luyện?
2. Có thể bỏ qua 40% thiếu propensity không?
3. Đề xuất cách phân tích coverage và chia tập.

### Bài tập 6 — OPE và độ tin cậy

Một policy mới có WIS return cao hơn behavior policy 25%, nhưng ESS chỉ bằng 3 trên 10.000 episode và nhiều importance weight rất lớn.

1. Vì sao kết quả này không đáng tin để triển khai ngay?
2. Cần kiểm tra những giả định nào?
3. Nêu các bước giảm rủi ro.

## 26. Gợi ý tự đối chiếu

### Đáp án Bài tập 1

State có thể gồm mastery estimate, các bài đã hoàn thành trước thời điểm quyết định, điểm quiz gần nhất, thời gian từ lần học trước, thiết bị và mục tiêu học đã khai báo. Action là bài học/quiz/ôn tập thực sự được chọn; candidate mask loại nội dung chưa phát hành hoặc không phù hợp quyền truy cập. Reward có thể kết hợp hoàn thành và cải thiện năng lực, đồng thời có guardrail cho bỏ học hoặc quá tải. Điểm quiz sau khi đề xuất bài là outcome, không được đưa vào state trước action.

### Đáp án Bài tập 2

Hoàn thành module có thể là true terminal nếu đó là trạng thái cuối theo MDP. Timeout trình duyệt thường là truncated nếu nhiệm vụ có thể tiếp tục sau đó. Mất mạng trước khi nhận kết quả là censored/unknown outcome; cần log heartbeat, disconnect reason, final observation và trạng thái server để phân biệt sự kiện thực với mất log.

### Đáp án Bài tập 3

Importance ratio cho A là \(0,1/0,8=0,125\); cho B là \(0,9/0,2=4,5\). Nếu behavior policy không bao giờ chọn C thì propensity bằng 0 và IS không thể đánh giá action C tại state đó. Propensity phải có điều kiện theo state và candidate set vì policy có thể chọn khác nhau giữa các trạng thái; tần suất toàn cục không phản ánh xác suất conditional.

### Đáp án Bài tập 4

Gán toàn bộ reward cho cả hai action có thể đếm đôi lợi ích và không phản ánh đóng góp từng bước. Có thể gán reward về action cuối trước completion hoặc chia reward theo quy tắc credit assignment có kiểm định. Cần lưu decision/action ID, episode, thời điểm, event completion, reward components, attribution window và reward version để tái tạo.

### Đáp án Bài tập 5

Phải xử lý step_id trùng, transition không terminal thiếu next state và xác định ý nghĩa 40% thiếu propensity trước khi huấn luyện/đánh giá. Có thể dùng một phần dữ liệu thiếu propensity cho một số thuật toán offline RL, nhưng không được giả định có thể chạy IS/OPE chuẩn trên phần đó. Cần phân tích coverage theo policy version, state/action/segment; tạo split theo thời gian và episode, giữ các phiên bản policy riêng để kiểm tra robustness.

### Đáp án Bài tập 6

ESS bằng 3 cho thấy ước lượng bị chi phối bởi rất ít episode, dù có 10.000 episode ban đầu. Weight lớn cho thấy support yếu hoặc policy mục tiêu khác behavior policy nhiều. Cần kiểm tra propensity, overlap, trajectory length, reward, confounding và estimator khác như FQE/DR; báo confidence interval theo episode. Có thể constraint policy gần behavior policy hơn, thu thập dữ liệu có exploration an toàn hoặc thiết kế thử nghiệm nhỏ có guardrails trước khi mở rộng.

**Offline RL chỉ đáng tin khi log hành vi được chuyển thành những transition có ý nghĩa và có thể truy nguyên.** State phải phản ánh thông tin tại thời điểm quyết định; action phải là hành động thực hiện; reward phải có quy tắc attribution; next state, terminal và truncated phải được phân biệt; behavior policy và propensity phải được ghi nhận khi có thể. Sau đó cần kiểm tra coverage, confounding và support trước khi dùng OPE hoặc huấn luyện policy mới. Một dataset lớn nhưng thiếu các thông tin này vẫn có thể dẫn tới policy ngoại suy sai và đánh giá quá lạc quan.
