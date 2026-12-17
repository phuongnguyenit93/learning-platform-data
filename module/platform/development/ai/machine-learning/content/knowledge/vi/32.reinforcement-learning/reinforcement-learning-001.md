# Mô hình hóa Markov Decision Process với trạng thái, hành động và phần thưởng

Trong chương **Học tăng cường** của học phần **AI_MACHINE_LEARNING**, một tác nhân (*agent*) học cách hành động bằng cách tương tác với môi trường (*environment*). Sau mỗi hành động, môi trường chuyển sang trạng thái mới và trả về phần thưởng. Mục tiêu là tìm một chiến lược hành động giúp tối đa hóa tổng phần thưởng tích lũy theo thời gian.

Để mô tả bài toán một cách chính xác, ta cần xác định tác nhân quan sát được gì, có thể làm gì, môi trường phản hồi ra sao và điều gì được xem là kết quả tốt. **Markov Decision Process (MDP)** là mô hình toán học nền tảng cho các bài toán ra quyết định tuần tự trong điều kiện có thể biểu diễn trạng thái và động lực chuyển trạng thái.

Một MDP thường được mô tả bằng trạng thái, hành động, xác suất chuyển trạng thái, hàm phần thưởng và hệ số chiết khấu. Các thành phần này không chỉ là ký hiệu toán học: chúng quyết định tác nhân học được điều gì, phần thưởng có phản ánh mục tiêu thật hay không, và mô hình có mô tả đúng môi trường khi triển khai hay không.

Bài học này trình bày cách chuyển một tình huống thực tế thành MDP, kiểm tra tính Markov, mô hình hóa hành động và chuyển trạng thái, thiết kế phần thưởng, chọn horizon và discount factor, rồi liên hệ với policy, return và phương trình Bellman. Ví dụ robot di chuyển trong kho và đoạn mã Python giúp cụ thể hóa các thành phần.

Học phần **AI_MACHINE_LEARNING** hướng đến việc chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển, phân tích sai số và khả năng khái quát hóa. Bài học giúp người học mô hình hóa bài toán ra quyết định tuần tự bằng MDP trước khi lựa chọn thuật toán học tăng cường.

Sau bài học, bạn có thể:

1. Giải thích tác nhân, môi trường, trạng thái, hành động, chuyển trạng thái và phần thưởng.
2. Viết một bài toán dưới dạng bộ thành phần MDP.
3. Kiểm tra xác suất chuyển trạng thái và cách định nghĩa reward.
4. Giải thích tính Markov và xây dựng trạng thái đủ thông tin.
5. Phân biệt episodic và continuing tasks, terminal state và absorbing state.
6. Hiểu vai trò của policy, trajectory, return, value function và Bellman equations.
7. Nhận biết khi nào MDP không đủ và cần mô hình POMDP.
8. Xây dựng một MDP nhỏ bằng Python và thực hiện một bước cập nhật giá trị.

## 1. Học tăng cường và mô hình ra quyết định

Trong supervised learning, mô hình thường học từ cặp đầu vào–nhãn. Trong reinforcement learning (RL), tác nhân không chỉ dự đoán nhãn; nó chọn hành động, nhận phản hồi và ảnh hưởng đến dữ liệu sẽ xuất hiện tiếp theo.

Một vòng tương tác cơ bản:

1. Môi trường ở trạng thái $S_t$.
2. Tác nhân chọn hành động $A_t$ theo policy.
3. Môi trường chuyển sang trạng thái $S_{t+1}$.
4. Tác nhân nhận reward $R_{t+1}$.
5. Quá trình lặp lại.

Có thể biểu diễn:

$$
S_t \xrightarrow{A_t}
(R_{t+1},S_{t+1}).
$$

Tác nhân cần cân bằng hành động mang lại phần thưởng ngay lúc này với hành động có thể tạo lợi ích trong tương lai.

### 1.1. Agent và environment

- **Agent (tác nhân):** thành phần chọn hành động, ví dụ robot, chương trình điều khiển hoặc bộ lập lịch.
- **Environment (môi trường):** hệ thống phản hồi với hành động, ví dụ kho hàng, trò chơi, mạng điện hoặc hệ thống phục vụ.
- **Observation (quan sát):** thông tin tác nhân nhận được. Trong MDP đầy đủ, observation thường chính là state; trong POMDP, observation chỉ phản ánh một phần state.
- **Action (hành động):** lựa chọn tác nhân có thể thực hiện tại thời điểm hiện tại.
- **Reward (phần thưởng):** tín hiệu số mô tả mức độ tốt/xấu của kết quả theo mục tiêu đã thiết kế.

### 1.2. Vì sao cần mô hình hóa trước?

Nếu chưa xác định state, action và reward rõ ràng, việc chọn thuật toán như Q-learning hay policy gradient thường chỉ là chọn công cụ trước khi hiểu bài toán.

Mô hình hóa giúp trả lời:

- Tác nhân đang ra quyết định dựa trên thông tin nào?
- Hành động có khả thi ở mọi trạng thái không?
- Môi trường thay đổi thế nào sau mỗi hành động?
- Phần thưởng xuất hiện ngay hay trễ?
- Một episode kết thúc khi nào?
- Có thể mô phỏng môi trường để huấn luyện không?

## 2. Định nghĩa Markov Decision Process

Một MDP rời rạc thường được ký hiệu:

$$
\mathcal M=(\mathcal S,\mathcal A,P,R,\gamma).
$$

Trong đó:

| Thành phần | Ý nghĩa |
| --- | --- |
| $\mathcal S$ | Tập trạng thái có thể có. |
| $\mathcal A$ | Tập hành động có thể chọn. |
| $P(s'\mid s,a)$ | Xác suất chuyển từ $s$ sang $s'$ khi chọn $a$. |
| $R(s,a,s')$ | Phần thưởng khi thực hiện chuyển trạng thái đó. |
| $\gamma$ | Hệ số chiết khấu, thường nằm trong $[0,1]$. |

Một số tài liệu dùng hàm reward $R(s,a)$ là phần thưởng kỳ vọng khi ở trạng thái $s$ và chọn $a$. Cả hai quy ước đều dùng được nếu nhất quán. Trong bài học này, $R(s,a,s')$ giúp mô tả reward phụ thuộc vào trạng thái kế tiếp.

Với không gian liên tục, $\mathcal S$ hoặc $\mathcal A$ có thể là tập giá trị thực; xác suất chuyển được mô tả bằng mật độ hoặc kernel thay vì bảng xác suất hữu hạn.

### 2.1. Trạng thái (state)

State $s_t$ là biểu diễn thông tin về môi trường tại thời điểm $t$ đủ để mô tả động lực tương lai cho mục tiêu ra quyết định.

Ví dụ robot trong kho:

- Vị trí hiện tại.
- Hướng di chuyển.
- Vị trí kiện hàng cần lấy.
- Trạng thái pin.
- Những lối đi đang bị chặn.

Nếu chỉ dùng tọa độ robot mà bỏ qua pin, hai tình huống có cùng tọa độ nhưng pin 90% và pin 2% có thể cần hành động khác nhau. Khi đó state chưa đủ thông tin cho bài toán lập kế hoạch.

### 2.2. Hành động (action)

Action $a_t$ là lựa chọn mà agent có thể thực hiện trong state hiện tại.

Ví dụ:

- Di chuyển lên, xuống, trái, phải.
- Chờ.
- Sạc pin.
- Nhấc kiện hàng.
- Đặt kiện hàng vào vị trí giao.

Không phải hành động nào cũng hợp lệ ở mọi trạng thái. Ta có thể dùng tập hành động khả thi $\mathcal A(s)\subseteq\mathcal A$ cho từng state. Ví dụ robot không thể nhấc hàng khi đang ở xa kiện hàng.

### 2.3. Transition probability

$P(s'\mid s,a)$ mô tả xác suất môi trường chuyển từ state $s$ sang $s'$ khi agent thực hiện action $a$:

$$
P(s'\mid s,a)=
Pr(S_{t+1}=s'\mid S_t=s,A_t=a).
$$

Với mỗi cặp $(s,a)$ hợp lệ:

$$
\sum_{s'\in\mathcal S}P(s'\mid s,a)=1.
$$

Nếu môi trường xác định hoàn toàn, một hành động chỉ dẫn đến một state kế tiếp với xác suất 1. Nếu có trượt bánh, nhiễu sensor, người đi bộ hoặc biến động tải, transition có thể ngẫu nhiên.

### 2.4. Reward function

Reward $R(s,a,s')$ là tín hiệu số nhận được khi chuyển từ $s$ sang $s'$ sau action $a$:

$$
R(s,a,s')=
\mathbb E[R_{t+1}\mid S_t=s,A_t=a,S_{t+1}=s'].
$$

Reward có thể biểu diễn lợi ích tức thời, chi phí, mức tiến triển hoặc vi phạm ràng buộc. Reward không nhất thiết là số tiền; đó là cách mã hóa mục tiêu tối ưu hóa.

### 2.5. Discount factor

Hệ số $\gamma$ điều chỉnh mức độ coi trọng reward tương lai:

$$
0\le\gamma\le1.
$$

- $\gamma$ nhỏ: ưu tiên reward gần hiện tại.
- $\gamma$ gần 1: coi trọng kết quả dài hạn hơn.
- $\gamma=0$: chỉ tối ưu reward bước kế tiếp.

Với bài toán continuing vô hạn, thường dùng $\gamma<1$ để return có thể hội tụ khi reward bị chặn.

## 3. Tính Markov và biểu diễn trạng thái đủ thông tin

Tính Markov là giả định cốt lõi của MDP: khi biết state hiện tại và action hiện tại, lịch sử trước đó không cung cấp thêm thông tin cần thiết để dự đoán state tiếp theo.

$$
P(S_{t+1}=s'\mid S_t=s,A_t=a,
S_{t-1},A_{t-1},\ldots)
=P(s'\mid s,a).
$$

Đây là **Markov property**.

### 3.1. Ví dụ trạng thái chưa đủ

Một robot có state chỉ gồm vị trí $(x,y)$. Nhưng môi trường có cửa tự động mở/đóng theo chu kỳ và chu kỳ phụ thuộc thời gian. Nếu robot ở cùng vị trí và thực hiện cùng hành động nhưng kết quả phụ thuộc thời điểm, state $(x,y)$ không đủ để mô tả transition.

Có thể mở rộng state thành:

$$
s_t=(x_t,y_t,\text{door\_phase}_t).
$$

Khi bổ sung pha cửa, động lực chuyển trạng thái có thể trở nên Markov.

### 3.2. Lịch sử có thể cần được đưa vào state

Nếu kết quả hiện tại phụ thuộc:

- Số lần thử trước đó.
- Lịch sử các hành động.
- Năng lượng đã tiêu hao.
- Tồn kho hoặc hàng đang chờ.
- Thời gian đã trôi qua trong episode.

thì cần bổ sung thông tin đủ để xác định ảnh hưởng của các yếu tố đó. Không nhất thiết phải lưu toàn bộ lịch sử; chỉ cần một thống kê trạng thái đủ cho dự đoán tương lai theo giả định mô hình.

### 3.3. Markov state không có nghĩa môi trường không có lịch sử

Lịch sử có thể ảnh hưởng tương lai, nhưng state cần tóm tắt phần lịch sử liên quan. Ví dụ, tồn kho hiện tại tóm tắt các nhập/xuất trước đó nếu mọi tác động đến nhu cầu và giao hàng được phản ánh trong state.

Nếu state bỏ sót yếu tố quan trọng, mô hình có thể vi phạm tính Markov và học policy không ổn định.

### 3.4. State quá lớn

Đưa quá nhiều thông tin vào state có thể làm không gian trạng thái bùng nổ:

- Bảng Q có quá nhiều phần tử.
- Mỗi state có ít dữ liệu quan sát.
- Khó mô phỏng hoặc lập kế hoạch.
- Mô hình dễ học nhiễu hoặc overfit.

Thiết kế state là bài toán cân bằng giữa đủ thông tin và khả năng học. Có thể dùng feature engineering, state aggregation hoặc function approximation khi state lớn/ liên tục.

## 4. Không gian trạng thái và biểu diễn thực tế

### 4.1. State rời rạc

State rời rạc có thể liệt kê thành các giá trị hữu hạn:

- Vị trí trên lưới.
- Mức pin thấp/vừa/cao.
- Trạng thái đơn hàng: mới, đang xử lý, hoàn tất.
- Số lượng tồn kho trong một khoảng giới hạn.

State rời rạc phù hợp với tabular methods và giúp minh họa MDP dễ hiểu.

### 4.2. State liên tục

Trong robot, state có thể chứa tọa độ, vận tốc, góc quay và lực; trong hệ thống năng lượng có thể chứa nhiệt độ, điện áp và tải. Không gian liên tục không thể liệt kê hết thành bảng.

Có thể:

- Rời rạc hóa thành các khoảng (discretization).
- Dùng mô hình hàm để xấp xỉ value hoặc policy.
- Dùng mạng neural để biểu diễn state phức tạp.

Rời rạc hóa quá thô có thể mất thông tin quan trọng; quá mịn làm số state tăng nhanh và dữ liệu cho mỗi state ít đi.

### 4.3. State phải gắn với thời điểm ra quyết định

Feature chỉ có thể được dùng nếu agent biết nó tại thời điểm chọn action. Không đưa kết quả tương lai, trạng thái được cập nhật sau hành động hoặc thông tin chỉ có trong log hậu kiểm vào state hiện tại.

Đây là nguyên tắc point-in-time quan trọng để mô hình mô phỏng và policy triển khai có cùng thông tin.

## 5. Hành động khả thi và động lực chuyển trạng thái

### 5.1. Tập hành động phụ thuộc trạng thái

Với mỗi state $s$, định nghĩa tập hành động hợp lệ:

$$
\mathcal A(s)=\{a:\ a\text{ khả thi tại }s\}.
$$

Ví dụ robot trong kho:

- Nếu robot đang ở ô sát kiện hàng, hành động nhấc hàng có thể hợp lệ.
- Nếu pin gần cạn, hành động di chuyển xa có thể bị cấm theo quy tắc an toàn.
- Nếu robot đang mang hàng, một số hành động như nhấc kiện khác có thể không hợp lệ.
- Nếu robot đang ở trạm sạc, hành động sạc có thể hợp lệ.

Mô hình hóa đúng action mask giúp policy không chọn hành động bất khả thi. Nếu thuật toán luôn giả định mọi action đều hợp lệ, cần xử lý các action không hợp lệ bằng action mask hoặc quy tắc chuyển trạng thái rõ ràng.

### 5.2. Deterministic và stochastic transitions

**Deterministic transition:** cùng state và action luôn dẫn đến cùng state kế tiếp:

$$
P(s'\mid s,a)=
\begin{cases}
1,&s'=T(s,a),\\
0,&\text{ngược lại}.
\end{cases}
$$

**Stochastic transition:** cùng state/action có thể dẫn đến nhiều kết quả:

$$
\sum_{s'}P(s'\mid s,a)=1.
$$

Ví dụ robot ra lệnh đi sang phải:

- Xác suất 0,85 đến ô bên phải.
- Xác suất 0,10 trượt và vẫn ở ô hiện tại.
- Xác suất 0,05 bị cản và chuyển sang trạng thái dừng an toàn.

Các xác suất cần dựa trên dữ liệu, mô phỏng hoặc hiểu biết kỹ thuật. Không nên tự đặt số chính xác nếu chưa có căn cứ; có thể bắt đầu bằng giả định mô phỏng rồi kiểm tra độ nhạy.

### 5.3. Transition model và simulator

Transition model có thể được cung cấp dưới dạng:

- Bảng xác suất hữu hạn.
- Hàm mô phỏng nhận state/action và trả state kế tiếp.
- Phân phối động lực học được ước lượng từ dữ liệu.
- Mô hình vật lý hoặc quy tắc nghiệp vụ.

Trong model-based RL, agent dùng transition model để lập kế hoạch hoặc học mô hình môi trường. Trong model-free RL, agent có thể học từ tương tác mà không cần biết trước $P$. Dù dùng cách nào, mô hình hóa state/action/reward vẫn giúp xác định đúng bài toán.

### 5.4. Kiểm tra tính hợp lệ của transition

Với mỗi state/action:

- Xác suất không âm.
- Tổng xác suất của các state kế tiếp bằng 1.
- Mọi state kế tiếp thuộc không gian trạng thái đã định nghĩa.
- Hành động không hợp lệ được xử lý nhất quán.
- Transition phản ánh điều kiện biên, va chạm, giới hạn và trạng thái kết thúc.

Một lỗi nhỏ trong transition model có thể khiến policy học cách khai thác lỗi mô phỏng thay vì giải quyết bài toán thực.

## 6. Thiết kế hàm phần thưởng

Reward là tín hiệu tối ưu hóa. Một reward tốt cần phản ánh mục tiêu thật, có đơn vị hoặc diễn giải nhất quán và không khuyến khích hành vi ngoài ý muốn.

### 6.1. Reward tức thời

Reward có thể bao gồm:

- Phần thưởng khi hoàn thành nhiệm vụ.
- Chi phí thời gian hoặc năng lượng.
- Phạt va chạm hoặc vi phạm quy tắc.
- Chi phí sử dụng tài nguyên.
- Phạt chậm trễ hoặc bỏ lỡ SLA.

Ví dụ:

$$
R(s,a,s')=
10\cdot\mathbb 1[\text{giao hàng thành công}]
-0.1\cdot\text{thời gian}
-5\cdot\mathbb 1[\text{va chạm}].
$$

Đây chỉ là cấu trúc minh họa. Hệ số 10, 0,1 và 5 phải được hiệu chỉnh theo mục tiêu và đơn vị thực tế.

### 6.2. Reward dày và reward thưa

- **Dense reward:** phản hồi ở nhiều bước, ví dụ mỗi bước tiến gần mục tiêu được một phần thưởng nhỏ.
- **Sparse reward:** chỉ nhận reward khi đạt mục tiêu hoặc xảy ra sự kiện quan trọng.

Dense reward có thể giúp học nhanh hơn nhưng nếu thiết kế sai, agent có thể tối ưu tín hiệu phụ thay vì mục tiêu thật. Sparse reward phản ánh mục tiêu trực tiếp hơn nhưng việc khám phá và học có thể khó.

### 6.3. Reward shaping

Reward shaping bổ sung tín hiệu hướng dẫn để agent học hiệu quả hơn. Với một potential function $\Phi(s)$, dạng shaping phổ biến bảo toàn policy tối ưu trong điều kiện lý thuyết phù hợp là:

$$
F(s,a,s')=\gamma\Phi(s')-\Phi(s).
$$

Reward mới:

$$
R'(s,a,s')=R(s,a,s')+F(s,a,s').
$$

Không phải mọi khoản thưởng/phạt bổ sung đều bảo toàn policy tối ưu. Ví dụ, thưởng mỗi bước tiến gần đích có thể khiến agent đi vòng để tiếp tục nhận thưởng nếu không thiết kế đúng. Cần kiểm tra policy sau shaping so với mục tiêu ban đầu.

### 6.4. Reward hacking

Reward hacking xảy ra khi agent tìm ra cách đạt điểm cao theo công thức reward nhưng không thực hiện mục tiêu mà con người mong muốn.

Ví dụ:

- Robot được thưởng theo số kiện hàng di chuyển nên đẩy qua lại cùng một kiện.
- Bộ điều khiển được thưởng giảm thời gian nên bỏ qua kiểm tra an toàn.
- Agent được thưởng theo số lần tương tác nên tạo hành động vô ích.

Để giảm rủi ro:

- Định nghĩa outcome cuối cùng, không chỉ proxy dễ đo.
- Đặt ràng buộc an toàn riêng nếu cần.
- Kiểm tra hành vi ngoài các tình huống huấn luyện.
- Theo dõi metric nghiệp vụ độc lập với reward.
- Thử nghiệm trong môi trường an toàn trước triển khai.

### 6.5. Reward không thay thế constraint

Một hành vi nguy hiểm không nên chỉ bị phạt nhẹ nếu nó cần bị cấm. Constraint cứng, action mask, vùng cấm hoặc safety shield có thể cần thiết. Reward tối ưu hóa kỳ vọng, còn ràng buộc an toàn có thể yêu cầu không vi phạm ngay cả khi lợi ích kỳ vọng cao.

### 6.6. Reward có thể ngẫu nhiên

Nếu reward phụ thuộc vào kết quả ngẫu nhiên, MDP dùng kỳ vọng reward:

$$
\bar R(s,a)=
\sum_{s'}P(s'\mid s,a)R(s,a,s').
$$

Trong huấn luyện, agent có thể nhận reward mẫu ở mỗi lần tương tác; hàm reward trong mô hình mô tả kỳ vọng có điều kiện.

## 7. Horizon và discount factor

Horizon mô tả thời gian mà agent cần tối ưu.

### 7.1. Finite-horizon tasks

Trong bài toán hữu hạn, episode có số bước tối đa $T$. Ví dụ:

- Robot phải hoàn tất đơn hàng trong 100 bước.
- Lập lịch sản xuất cho một ca làm.
- Agent chơi một ván game đến khi thắng/thua.

Nếu quyết định tối ưu phụ thuộc thời gian còn lại, state nên bao gồm thời điểm hoặc số bước còn lại:

$$
s_t=(x_t,T-t).
$$

Giá trị có thể phụ thuộc thời gian:

$$
V_t(s)=
\max_a\mathbb E[
R_{t+1}+\gamma V_{t+1}(S_{t+1})
\mid S_t=s,A_t=a].
$$

### 7.2. Infinite-horizon hoặc continuing tasks

Một số môi trường không có điểm kết thúc tự nhiên, ví dụ điều khiển nhiệt độ, phân phối điện hoặc quản lý mạng. Khi đó có thể tối ưu discounted return vô hạn:

$$
G_t=\sum_{k=0}^{\infty}\gamma^kR_{t+k+1}.
$$

Với $0\le\gamma<1$ và reward bị chặn, tổng kỳ vọng có thể hội tụ.

### 7.3. Ý nghĩa của gamma

Gamma không đơn thuần là tham số để tăng hiệu năng:

- $\gamma$ thấp làm agent ưu tiên lợi ích gần.
- $\gamma$ cao khuyến khích cân nhắc hậu quả dài hạn.
- $\gamma$ gần 1 làm tín hiệu tương lai có ảnh hưởng mạnh hơn và có thể làm learning khó hơn.

Chọn gamma theo thời gian đặc trưng của nhiệm vụ. Nếu một hành động chỉ đem lại lợi ích sau nhiều bước, gamma quá thấp có thể khiến agent không học được giá trị đó.

### 7.4. Terminal state và absorbing state

**Terminal state** là trạng thái kết thúc episode; sau khi kết thúc, không có quyết định tiếp theo trong episode đó.

**Absorbing state** là state mà khi đã vào thì quá trình ở lại đó với xác suất 1, thường được dùng để biểu diễn kết thúc trong mô hình toán học.

Một số môi trường khởi động episode mới ngay sau terminal. Khi tính target value, không được bootstrap qua ranh giới episode nếu episode thực sự kết thúc:

$$
Target=R_{t+1}
\quad\text{khi terminal}.
$$

Nếu chỉ là truncation do giới hạn thời gian mô phỏng nhưng trạng thái thật vẫn tiếp tục, cách xử lý bootstrap có thể khác. Cần phân biệt terminated và truncated theo ý nghĩa môi trường.

## 8. Policy, trajectory và return

MDP mô tả môi trường; policy mô tả cách agent lựa chọn hành động.

### 8.1. Policy

Policy $\pi(a\mid s)$ là phân phối xác suất chọn action $a$ khi ở state $s$:

$$
\pi(a\mid s)=P(A_t=a\mid S_t=s).
$$

Policy xác định:

- **Deterministic policy:** mỗi state chọn một action cụ thể, $a=\pi(s)$.
- **Stochastic policy:** mỗi state có phân phối xác suất trên nhiều action.

Policy stochastic hữu ích khi cần exploration hoặc khi nhiều hành động có chất lượng gần nhau.

### 8.2. Trajectory

Một trajectory là chuỗi tương tác:

$$
\tau=(S_0,A_0,R_1,S_1,A_1,R_2,\ldots).
$$

Trajectory phụ thuộc vào:

- State khởi đầu.
- Policy.
- Transition dynamics.
- Reward process.

Hai lần chạy cùng policy có thể tạo trajectory khác nhau nếu môi trường ngẫu nhiên.

### 8.3. Return

Return là tổng reward tích lũy từ thời điểm $t$:

$$
G_t=\sum_{k=0}^{T-t-1}\gamma^kR_{t+k+1}
$$

cho episode hữu hạn, hoặc tổng vô hạn discounted trong continuing task.

Agent thường tối đa hóa kỳ vọng return:

$$
J(\pi)=\mathbb E_\pi[G_0].
$$

### 8.4. Value function

State-value function:

$$
V^\pi(s)=
\mathbb E_\pi[G_t\mid S_t=s].
$$

Action-value function:

$$
Q^\pi(s,a)=
\mathbb E_\pi[G_t\mid S_t=s,A_t=a].
$$

$V^\pi(s)$ đánh giá mức tốt của việc bắt đầu ở state $s$ và làm theo policy $\pi$. $Q^\pi(s,a)$ đánh giá việc chọn action $a$ trước, rồi tiếp tục theo policy.

### 8.5. Bellman expectation equation

Giá trị của state bằng reward kỳ vọng bước kế tiếp cộng với giá trị chiết khấu của state kế tiếp:

$$
V^\pi(s)=
\sum_a\pi(a\mid s)
\sum_{s'}P(s'\mid s,a)
\left[R(s,a,s')+\gamma V^\pi(s')\right].
$$

Với action-value:

$$
Q^\pi(s,a)=
\sum_{s'}P(s'\mid s,a)
\left[
R(s,a,s')+
\gamma\sum_{a'}\pi(a'\mid s')Q^\pi(s',a')
\right].
$$

Ở state terminal, phần continuation sau reward được quy ước bằng 0 vì episode đã kết thúc; không cần chọn action tiếp theo.

### 8.6. Bellman optimality equation

Giá trị tối ưu:

$$
V^*(s)=
\max_{a\in\mathcal A(s)}\sum_{s'}P(s'\mid s,a)
\left[R(s,a,s')+\gamma V^*(s')\right].
$$

Và:

$$
Q^*(s,a)=
\sum_{s'}P(s'\mid s,a)
\left[R(s,a,s')+\gamma V^*(s')\right].
$$

Với state terminal, $V^*(s')=0$. Việc viết max trên $\mathcal A(s)$ nhấn mạnh rằng chỉ những hành động khả thi ở state hiện tại mới được xét.

Các phương trình Bellman cho thấy một quyết định hiện tại phụ thuộc reward tức thời và giá trị tương lai. Chúng là nền tảng của dynamic programming, Q-learning và nhiều thuật toán RL khác.

## 9. Ví dụ hoàn chỉnh: robot giao hàng trong kho

Xét robot cần lấy một kiện hàng rồi đưa đến điểm giao. Để minh họa, ta rút gọn môi trường thành bốn trạng thái:

| State | Ý nghĩa |
| --- | --- |
| A | Robot ở khu vực bắt đầu, chưa lấy hàng. |
| B | Robot đã đến điểm lấy hàng và sẵn sàng giao. |
| G | Giao hàng thành công, episode kết thúc. |
| P | Robot gặp sự cố và episode kết thúc. |

### 9.1. Tập hành động

- Tại A: **safe** (đi theo tuyến an toàn) hoặc **risky** (đi tắt).
- Tại B: **deliver** (thực hiện giao hàng).
- Tại G và P: không có hành động tiếp theo vì episode đã kết thúc.

### 9.2. Transition và reward

| State | Action | State kế tiếp | Xác suất | Reward |
| --- | --- | --- | ---: | ---: |
| A | safe | B | 0,8 | -1 |
| A | safe | P | 0,2 | -5 |
| A | risky | G | 0,6 | +5 |
| A | risky | P | 0,4 | -8 |
| B | deliver | G | 0,9 | +5 |
| B | deliver | P | 0,1 | -8 |

Tổng xác suất ở mỗi state/action bằng 1. Các xác suất và reward chỉ là giả định mô phỏng để học cách mô hình hóa; dự án thật phải ước lượng từ dữ liệu, mô phỏng hoặc chuyên gia kỹ thuật.

### 9.3. Discount và giá trị

Chọn $\gamma=0,9$. Vì G và P là terminal, giá trị tương lai của chúng bằng 0.

Tại B:

$$
V(B)=0,9(5)+0,1(-8)=3,7.
$$

Nếu chọn safe tại A:

$$
Q(A,safe)=
0,8[-1+0,9(3,7)]+0,2(-5)
=0,864.
$$

Nếu chọn risky tại A:

$$
Q(A,risky)=0,6(5)+0,4(-8)=-0,2.
$$

Theo mô hình giả định này, safe có giá trị kỳ vọng cao hơn risky. Kết luận phụ thuộc transition, reward và gamma; nếu xác suất thành công hoặc chi phí thay đổi, lựa chọn có thể đổi.

### 9.4. Điều gì khiến đây là MDP?

- State mô tả đủ thông tin cần thiết trong mô hình rút gọn.
- Action hợp lệ được xác định theo từng state.
- Transition cho biết xác suất state kế tiếp.
- Reward cho biết kết quả tức thời của mỗi transition.
- Gamma mô tả mức coi trọng reward tương lai.

Trong môi trường thật, state có thể cần vị trí chính xác, pin, hàng đang mang, trạng thái cửa, vị trí người đi bộ và thời gian. Mô hình bốn state chỉ phù hợp để minh họa quyết định tuyến đường ở mức đơn giản.

## 10. MDP và Partially Observable MDP

MDP giả định agent biết state hiện tại. Trong thực tế, agent có thể chỉ nhận observation không đầy đủ hoặc nhiễu.

Ví dụ robot không biết chắc một hành lang có người đi bộ hay không; camera có thể bị che hoặc sensor có nhiễu. Khi đó state thực $s_t$ không được quan sát trực tiếp.

### 10.1. POMDP

Partially Observable Markov Decision Process (POMDP) thường được mô tả bằng:

$$
(\mathcal S,\mathcal A,P,R,\mathcal O,Z,\gamma),
$$

trong đó:

- $\mathcal S$: state thực.
- $\mathcal A$: action.
- $P(s'\mid s,a)$: transition.
- $R(s,a,s')$: reward.
- $\mathcal O$: tập observation.
- $Z(o\mid s',a)$: xác suất quan sát $o$ khi state mới là $s'$ và action liên quan đã thực hiện.
- $\gamma$: discount factor.

Agent nhận observation $o_t$ thay vì state thực $s_t$.

### 10.2. Belief state

Một cách xử lý là duy trì belief state:

$$
b_t(s)=P(S_t=s\mid o_{1:t},a_{1:t-1}).
$$

Belief là phân phối xác suất trên các state có thể. Sau khi nhận observation mới, agent cập nhật belief theo transition và observation model.

Trong nhiều bài toán POMDP, belief state có thể đóng vai trò state Markov cho bài toán ra quyết định tương đương, nhưng không gian belief có thể lớn và liên tục.

### 10.3. Khi nào MDP đủ?

MDP phù hợp nếu:

- State có thể quan sát hoặc ước lượng đủ chính xác.
- Những yếu tố ảnh hưởng transition đã được đưa vào state.
- Observation không che giấu thông tin quan trọng cho quyết định.

Nếu agent chỉ nhìn camera, tín hiệu cảm biến hoặc một phần lịch sử, có thể cần POMDP, recurrent policy hoặc state estimator. Không nên gọi observation là state đầy đủ nếu nó không thỏa giả định Markov.

## 11. Quy trình chuyển bài toán thực tế thành MDP

### 11.1. Bước 1 — Xác định mục tiêu và ranh giới hệ thống

Viết rõ:

- Agent là thành phần nào?
- Environment gồm những thành phần nào?
- Agent kiểm soát được biến nào?
- Kết quả mong muốn là gì?
- Rủi ro nào phải bị giới hạn?

Đừng để reward gánh cả mục tiêu và mọi yêu cầu an toàn. Một số yêu cầu nên được mô hình hóa thành constraint cứng.

### 11.2. Bước 2 — Chọn đơn vị thời gian

Một bước có thể là:

- Một lần robot di chuyển.
- Một phút điều khiển.
- Một lượt chơi.
- Một lần ra quyết định đặt hàng.

Đơn vị thời gian quyết định transition, reward và ý nghĩa của gamma. Nếu thay một bước từ 1 giây thành 1 phút, reward theo bước và discount cũng cần xem lại.

### 11.3. Bước 3 — Định nghĩa state

Liệt kê các biến:

- Quan sát được tại thời điểm ra quyết định.
- Có ảnh hưởng đến transition hoặc reward tương lai.
- Có thể đo/ước lượng trong hệ thống.

Kiểm tra hai lịch sử khác nhau nhưng có cùng state biểu diễn có dẫn đến phân phối tương lai khác nhau không. Nếu có, state có thể thiếu thông tin.

### 11.4. Bước 4 — Định nghĩa action và action constraints

Mô tả chính xác mỗi action làm gì, thời lượng, điều kiện khả thi và hậu quả. Đặc biệt với hệ thống vật lý, action cần nằm trong giới hạn an toàn.

### 11.5. Bước 5 — Mô hình hóa transition

Xác định:

- State kế tiếp có thể xảy ra.
- Xác suất hoặc quy tắc chuyển.
- Tác động của nhiễu và các tác nhân khác.
- Cách xử lý va chạm, lỗi và trạng thái bất khả thi.

Transition có thể được ước lượng từ log, học từ dữ liệu hoặc xây từ mô phỏng/luật vật lý. Cần kiểm tra khả năng dự đoán của model trên dữ liệu giữ lại nếu dùng mô hình học được.

### 11.6. Bước 6 — Thiết kế reward và terminal condition

Xác định reward cho từng loại kết quả, thời điểm reward xuất hiện và điều kiện kết thúc episode. Kiểm tra agent có thể đạt reward cao bằng cách vi phạm mục tiêu thực tế hay không.

### 11.7. Bước 7 — Chọn horizon và gamma

Xác định nhiệm vụ hữu hạn hay continuing, thời gian tương lai quan trọng và cách episode kết thúc. Chọn gamma có ý nghĩa với nhịp thời gian của hệ thống.

### 11.8. Bước 8 — Kiểm thử mô hình

Trước khi huấn luyện:

- Kiểm tra state/action hợp lệ.
- Kiểm tra transition probabilities.
- Chạy các trajectory thủ công.
- Kiểm tra terminal, reward và constraint.
- Thử các trường hợp biên.
- So sánh mô phỏng với hành vi thực nếu có.

### 11.9. Bước 9 — Xác định metric đánh giá

Không chỉ báo tổng reward. Có thể cần:

- Tỷ lệ hoàn thành nhiệm vụ.
- Thời gian trung bình đến mục tiêu.
- Mức tiêu thụ năng lượng.
- Tỷ lệ va chạm hoặc vi phạm constraint.
- Chi phí vận hành.
- Độ ổn định qua seed, môi trường và tình huống.

Reward là tín hiệu huấn luyện; metric nghiệp vụ độc lập giúp kiểm tra reward có phản ánh mục tiêu thật hay không.

## 12. Thực hành Python: biểu diễn MDP rời rạc và Value Iteration

Ví dụ dưới đây mã hóa MDP robot bốn state ở mục 9. Mỗi kết quả transition là bộ gồm xác suất, state kế tiếp, reward và cờ kết thúc.

~~~python
states = ["A", "B", "G", "P"]
terminal_states = {"G", "P"}
gamma = 0.9

# P[state][action] = list of (probability, next_state, reward, terminated)
transitions = {
    "A": {
        "safe": [
            (0.8, "B", -1.0, False),
            (0.2, "P", -5.0, True),
        ],
        "risky": [
            (0.6, "G", 5.0, True),
            (0.4, "P", -8.0, True),
        ],
    },
    "B": {
        "deliver": [
            (0.9, "G", 5.0, True),
            (0.1, "P", -8.0, True),
        ],
    },
    "G": {},
    "P": {},
}

# Kiem tra tong xac suat va state ke tiep.
for state, action_map in transitions.items():
    for action, outcomes in action_map.items():
        total_probability = sum(item[0] for item in outcomes)
        assert abs(total_probability - 1.0) < 1e-9
        for probability, next_state, reward, terminated in outcomes:
            assert probability >= 0
            assert next_state in states

def action_value(state, action, values):
    total = 0.0
    for probability, next_state, reward, terminated in (
        transitions[state][action]
    ):
        continuation = 0.0 if terminated else values[next_state]
        total += probability * (
            reward + gamma * continuation
        )
    return total

def value_iteration(tolerance=1e-10, max_iterations=1000):
    values = {state: 0.0 for state in states}

    for iteration in range(max_iterations):
        updated = values.copy()
        delta = 0.0

        for state in states:
            if state in terminal_states:
                updated[state] = 0.0
                continue

            action_values = [
                action_value(state, action, values)
                for action in transitions[state]
            ]
            updated[state] = max(action_values)
            delta = max(
                delta,
                abs(updated[state] - values[state]),
            )

        values = updated
        if delta < tolerance:
            return values, iteration + 1

    return values, max_iterations

values, iterations = value_iteration()

policy = {}
for state in states:
    if state in terminal_states:
        continue
    action_scores = {
        action: action_value(state, action, values)
        for action in transitions[state]
    }
    policy[state] = max(
        action_scores,
        key=action_scores.get,
    )

print("Values:", values)
print("Greedy policy:", policy)
print("Iterations:", iterations)
~~~

### 12.1. Kết quả kỳ vọng

Với các xác suất, reward và gamma đã chọn:

- $V(G)=0$ và $V(P)=0$ vì đây là terminal states.
- $V(B)=0,9(5)+0,1(-8)=3,7$.
- $Q(A,safe)=0,864$.
- $Q(A,risky)=-0,2$.
- Policy tối ưu chọn safe tại A và deliver tại B.

Giá trị có thể sai khác rất nhỏ do số học dấu phẩy động. Đoạn code dùng Value Iteration để tìm giá trị tối ưu thay vì hard-code kết quả.

### 12.2. Mở rộng mô hình

Khi tăng độ thực tế, có thể:

- Thêm state pin thấp/cao.
- Thêm trạng thái kiện hàng đã lấy/chưa lấy.
- Thêm hành động sạc và các hướng di chuyển.
- Thêm xác suất trượt, vật cản hoặc người đi bộ.
- Thêm giới hạn số bước và điều kiện hết pin.

Khi state/action tăng, bảng transition sẽ lớn nhanh. Có thể chuyển sang hàm mô phỏng thay vì lưu toàn bộ bảng.

## 13. Những sai lầm thường gặp khi mô hình hóa MDP

| Sai lầm | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| State thiếu thông tin quan trọng | Cùng state/action nhưng tương lai phụ thuộc lịch sử. | Bổ sung biến đủ để thỏa Markov gần đúng. |
| Đưa thông tin tương lai vào state | Agent học từ dữ liệu không có khi triển khai. | Chỉ dùng thông tin sẵn có tại thời điểm quyết định. |
| Action không phản ánh điều kiện khả thi | Policy chọn hành động bất hợp lệ. | Định nghĩa $\mathcal A(s)$ hoặc action mask. |
| Transition probabilities không cộng thành 1 | Mô hình không phải phân phối xác suất hợp lệ. | Kiểm tra và chuẩn hóa từ nguồn có căn cứ. |
| Bỏ qua tính ngẫu nhiên của môi trường | Policy quá lạc quan trong mô phỏng. | Mô hình hóa stochastic transitions và nhiễu. |
| Reward chỉ đo proxy | Agent tối ưu điểm số nhưng không đạt mục tiêu. | Đánh giá metric nghiệp vụ và kiểm tra reward hacking. |
| Dùng phạt mềm cho ràng buộc an toàn cứng | Agent vẫn có thể chọn hành động nguy hiểm nếu lợi ích đủ cao. | Dùng constraint, action mask hoặc safety shield. |
| Chọn gamma tùy tiện | Bỏ qua reward trễ hoặc tối ưu quá ngắn/dài. | Gắn gamma với horizon và nhịp thời gian. |
| Nhầm terminated với truncated | Tính target value sai ở ranh giới episode. | Phân biệt kết thúc thật và dừng do giới hạn mô phỏng. |
| Gọi observation là state trong môi trường thiếu quan sát | Mô hình Markov không đúng. | Xem xét belief state/POMDP hoặc state estimator. |
| Chỉ đánh giá tổng reward | Không thấy va chạm, chậm trễ hoặc lỗi hiếm. | Báo metric nghiệp vụ và constraint riêng. |
| Tin simulator mà không kiểm chứng | Policy khai thác lỗi của mô hình mô phỏng. | Kiểm tra model fidelity và thử nghiệm an toàn. |

## 14. Bài tập tự luyện

### Bài 1 — Nhận diện thành phần MDP

Một robot giao hàng trong bệnh viện di chuyển giữa các phòng, mang thuốc và phải sạc pin định kỳ.

a. Đề xuất ít nhất năm biến cho state.

b. Liệt kê bốn hành động.

c. Nêu ba yếu tố làm transition stochastic.

d. Đề xuất reward và một constraint an toàn.

### Bài 2 — Kiểm tra tính Markov

Một robot có state chỉ gồm vị trí. Cửa hành lang đóng/mở theo lịch và chu kỳ cửa ảnh hưởng khả năng di chuyển.

a. Vì sao vị trí chưa đủ để tạo MDP Markov?

b. Đề xuất biến cần bổ sung.

c. Nêu một ví dụ khác về lịch sử cần được tóm tắt trong state.

### Bài 3 — Transition probabilities

Từ state $s$, action $a$ có ba kết quả:

- $s_1$ với xác suất 0,7.
- $s_2$ với xác suất 0,2.
- $s_3$ với xác suất 0,2.

a. Mô hình có hợp lệ không?

b. Nếu xác suất cuối là 0,1 thì tổng có bằng 1 không?

c. Vì sao không nên tự chuẩn hóa xác suất sai mà không điều tra nguồn dữ liệu?

### Bài 4 — Reward kỳ vọng

Một action có hai kết quả:

- Xác suất 0,8 nhận reward +5.
- Xác suất 0,2 nhận reward -10.

a. Tính reward kỳ vọng tức thời.

b. Vì sao reward kỳ vọng không mô tả đầy đủ rủi ro?

c. Nêu một metric rủi ro nên theo dõi thêm.

### Bài 5 — Discounted return

Một trajectory nhận reward lần lượt là 2, 3, 5; gamma = 0,9.

a. Tính return từ thời điểm đầu.

b. Nếu gamma = 0 thì return là bao nhiêu?

c. Gamma gần 1 có ý nghĩa gì trong bài toán này?

### Bài 6 — Giá trị hành động

Tại state A:

- Action safe: xác suất 0,8 đến B với reward -1; xác suất 0,2 đến terminal P với reward -5.
- Action risky: xác suất 0,6 đến terminal G với reward +5; xác suất 0,4 đến terminal P với reward -8.

Biết $V(B)=3,7$, $\gamma=0,9$ và terminal value bằng 0.

a. Tính $Q(A,safe)$.

b. Tính $Q(A,risky)$.

c. Action nào có giá trị cao hơn theo MDP này?

### Bài 7 — Reward hacking

Một robot được thưởng +1 cho mỗi lần di chuyển kiện hàng và không bị phạt khi di chuyển lặp lại.

a. Agent có thể học hành vi không mong muốn nào?

b. Sửa reward hoặc constraint ra sao?

c. Vì sao cần đánh giá bằng metric độc lập với reward?

### Bài 8 — MDP hay POMDP?

Một xe tự hành chỉ nhận hình ảnh camera và không quan sát trực tiếp vị trí chính xác của các vật thể bị che khuất.

a. Vì sao observation không phải state đầy đủ?

b. Belief state là gì?

c. Nêu một cách bổ sung thông tin lịch sử hoặc cảm biến.

### Bài 9 — Thiết kế quy trình

Một hệ thống điều khiển năng lượng cần giảm chi phí điện nhưng không được vượt giới hạn nhiệt độ thiết bị.

a. Xác định agent và environment.

b. Đề xuất state, action, transition và reward.

c. Giới hạn nhiệt độ nên được thể hiện thế nào?

d. Nêu ít nhất ba metric đánh giá ngoài tổng reward.

### Gợi ý tự đối chiếu

1. (a) Vị trí, pin, thuốc đang mang, điểm giao, trạng thái cửa/người đi bộ. (b) Di chuyển, lấy thuốc, giao thuốc, sạc. (c) Người đi bộ, trượt bánh, cửa đóng/mở hoặc nhiễu sensor. (d) Reward cho giao đúng hạn, chi phí thời gian/năng lượng; constraint tránh va chạm và vùng cấm.
2. (a) Cùng vị trí và action nhưng cửa ở pha khác nhau tạo transition khác. (b) Thêm trạng thái/pha cửa hoặc thời gian đến lần đổi trạng thái. (c) Tồn kho hiện tại, số bước còn lại hoặc năng lượng còn lại.
3. (a) Không; tổng = 1,1. (b) Có; 0,7+0,2+0,1=1. (c) Sai lệch có thể phản ánh outcome bị thiếu, đếm trùng hoặc dữ liệu lỗi; chuẩn hóa che giấu lỗi mô hình.
4. (a) $0,8(5)+0,2(-10)=2$. (b) Cùng mean có thể có phân phối rủi ro khác nhau. (c) Variance, xác suất thua lỗ, tail risk hoặc tỷ lệ sự cố.
5. (a) $G_0=2+0,9(3)+0,9^2(5)=8,75$. (b) 2. (c) Reward tương lai được coi trọng hơn, phù hợp khi mục tiêu dài hạn quan trọng.
6. (a) $0,8[-1+0,9(3,7)]+0,2(-5)=0,864$. (b) $0,6(5)+0,4(-8)=-0,2$. (c) Safe.
7. (a) Di chuyển cùng kiện hàng qua lại để nhận thưởng. (b) Thưởng theo giao hàng hoàn tất, phạt thời gian/năng lượng hợp lý và đặt constraint chống thao tác lặp vô ích. (c) Reward proxy có thể không phản ánh chất lượng thật.
8. (a) Vật thể bị che khuất khiến state thực không được quan sát. (b) Phân phối xác suất trên các state có thể dựa trên lịch sử observation/action. (c) Dùng camera nhiều góc, radar/lidar, tracking hoặc recurrent state estimator.
9. (a) Agent là bộ điều khiển; environment là hệ thống năng lượng/thiết bị. (b) State gồm tải, nhiệt độ, thời gian, mức pin; action điều chỉnh công suất/lịch chạy; transition phản ánh động lực vật lý và nhu cầu; reward giảm chi phí và phạt vi phạm. (c) Dùng constraint cứng/safety shield hoặc action mask; không chỉ phạt mềm. (d) Chi phí điện, tỷ lệ vượt nhiệt, thời gian đáp ứng, độ ổn định và tuổi thọ thiết bị.

## 15. Checklist trước khi chốt mô hình MDP

- [ ] Đã xác định agent, environment và mục tiêu tối ưu?
- [ ] State chứa đủ thông tin để dự đoán tương lai theo giả định Markov?
- [ ] State chỉ dùng thông tin có sẵn tại thời điểm ra quyết định?
- [ ] Đã định nghĩa đơn vị thời gian và horizon?
- [ ] Action và điều kiện khả thi được mô tả rõ?
- [ ] Transition bao phủ các outcome quan trọng và xác suất hợp lệ?
- [ ] Đã mô hình hóa nhiễu và tính ngẫu nhiên?
- [ ] Reward phản ánh mục tiêu thật, thời điểm và đơn vị rõ ràng?
- [ ] Đã kiểm tra reward hacking và proxy objective?
- [ ] Ràng buộc an toàn quan trọng được mô hình hóa riêng?
- [ ] Đã xác định episodic/continuing và terminal/truncated?
- [ ] Gamma phù hợp với thời gian tác động của nhiệm vụ?
- [ ] Đã xác định policy, return và metric đánh giá?
- [ ] Đã phân biệt MDP với POMDP nếu state không quan sát đầy đủ?
- [ ] Transition model/simulator đã được kiểm tra với dữ liệu hoặc quy tắc miền?
- [ ] Đã kiểm tra trajectory thủ công và trường hợp biên?
- [ ] Đã xác định metric nghiệp vụ độc lập với reward?

## 16. Tổng kết

Markov Decision Process mô hình hóa một bài toán ra quyết định tuần tự bằng trạng thái, hành động, xác suất chuyển trạng thái, reward và discount factor. State phải chứa đủ thông tin để động lực tương lai phụ thuộc vào state/action hiện tại thay vì toàn bộ lịch sử; action phải phản ánh lựa chọn thực sự khả thi; transition phải mô tả cả kết quả xác định lẫn ngẫu nhiên.

Reward mã hóa mục tiêu tức thời nhưng có thể tạo hành vi ngoài ý muốn nếu chỉ là proxy. Horizon, terminal condition và gamma quyết định cách agent đánh giá kết quả dài hạn. Policy tạo ra trajectory; return, value function và Bellman equations mô tả giá trị của quyết định hiện tại cùng tương lai.

Khi agent không quan sát state đầy đủ, bài toán có thể cần POMDP và belief state. Trong mọi trường hợp, hãy xác định rõ đơn vị thời gian, state, action, transition, reward, constraint và giao thức đánh giá trước khi chọn thuật toán RL. Mô hình mô phỏng cần được kiểm chứng để agent không học cách khai thác lỗi của simulator.

**Một MDP tốt là mô hình đủ trung thực để mô tả những quyết định và hậu quả quan trọng của môi trường, đồng thời đủ gọn để có thể học, kiểm tra và vận hành.**
