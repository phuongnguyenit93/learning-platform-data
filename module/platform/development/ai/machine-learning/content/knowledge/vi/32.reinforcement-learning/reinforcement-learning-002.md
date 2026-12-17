# Return, discount factor và mục tiêu tối ưu theo thời gian

Trong học tăng cường (*reinforcement learning*), tác nhân tương tác với môi trường theo từng bước: quan sát trạng thái, chọn hành động, nhận phần thưởng và chuyển sang trạng thái tiếp theo. Một hành động có thể đem lại phần thưởng ngay lập tức nhưng khiến các bước sau khó khăn hơn; một hành động khác có thể chưa đem lại gì ngay bây giờ nhưng mở ra lợi ích lớn về sau. Vì vậy, tác nhân cần đánh giá cả chuỗi phần thưởng trong tương lai, không chỉ phần thưởng của bước hiện tại.

**Return** là tổng phần thưởng tích lũy từ một thời điểm trở đi. **Discount factor** (hệ số chiết khấu) quy định mức trọng số giảm dần dành cho phần thưởng càng xa trong tương lai. Hai khái niệm này xác định mục tiêu mà tác nhân học cách tối ưu.

Trong mô-đun **AI_MACHINE_LEARNING**, bài này xây dựng định nghĩa return cho bài toán hữu hạn và liên tục, giải thích ý nghĩa của gamma, liên hệ return với value function và phương trình Bellman, rồi chỉ ra cách lựa chọn mục tiêu phù hợp với thời gian và yêu cầu của bài toán.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt reward tại một bước với return tích lũy.
2. Tính return cho một chuỗi phần thưởng với discount factor cho trước.
3. Phân biệt return hữu hạn theo episode và return vô hạn trong môi trường liên tục.
4. Giải thích ảnh hưởng của gamma đối với phần thưởng gần và xa.
5. Viết mục tiêu kỳ vọng return của một policy.
6. Liên hệ return với state-value, action-value và phương trình Bellman.
7. Nhận diện các lỗi khi xử lý terminal state, horizon và dữ liệu episode.
8. Chọn discount factor dựa trên mục tiêu nghiệp vụ và kiểm tra độ nhạy của mô hình.

## 1. Reward và return là hai đại lượng khác nhau

### 1.1. Reward là tín hiệu tại một bước

Tại thời điểm \(t\), tác nhân ở trạng thái \(S_t\), chọn hành động \(A_t\), môi trường chuyển sang \(S_{t+1}\) và trả về reward \(R_{t+1}\).

Reward mô tả kết quả tức thời của một chuyển tiếp. Ví dụ:

- Robot tiến gần vị trí đích nhận reward dương.
- Robot va vào vật cản nhận reward âm.
- Hệ thống hoàn thành một tác vụ nhận reward khi tác vụ kết thúc.
- Một lượt chơi đạt điểm khi thu thập vật phẩm.

Reward không tự mô tả toàn bộ giá trị của hành động. Một bước có reward thấp có thể là cần thiết để đạt phần thưởng lớn ở bước sau.

### 1.2. Return là tổng phần thưởng từ hiện tại trở đi

Return tại thời điểm \(t\) là tổng các reward tương lai, có thể được chiết khấu:

\[
G_t=R_{t+1}+\gamma R_{t+2}
+\gamma^2R_{t+3}+\cdots.
\]

Trong đó:

- \(G_t\): return bắt đầu từ thời điểm \(t\).
- \(R_{t+k}\): reward nhận được tại thời điểm tương ứng.
- \(\gamma\): discount factor, thường gọi là gamma.

Nếu \(\gamma=1\), mọi reward tương lai có cùng trọng số. Nếu \(0<\gamma<1\), reward càng xa càng có trọng số nhỏ hơn.

Reward trả lời câu hỏi “bước vừa rồi tốt đến mức nào theo tín hiệu được thiết kế?”. Return trả lời câu hỏi “từ thời điểm này, toàn bộ kết quả tích lũy có giá trị bao nhiêu theo mục tiêu đã chọn?”.

### 1.3. Ví dụ cộng dồn có chiết khấu

Giả sử một episode có ba reward liên tiếp:

\[
R_{t+1}=2,\qquad R_{t+2}=3,\qquad R_{t+3}=4.
\]

Với \(\gamma=0{,}9\):

\[
\begin{aligned}
G_t
&=2+0{,}9(3)+0{,}9^2(4)\\
&=2+2{,}7+3{,}24\\
&=7{,}94.
\end{aligned}
\]

Nếu không chiết khấu, return là \(2+3+4=9\). Sự khác biệt đến từ việc phần thưởng ở bước xa hơn được nhân với lũy thừa gamma nhỏ hơn.

## 2. Return trong episode hữu hạn

### 2.1. Công thức hữu hạn

Giả sử episode bắt đầu ở thời điểm \(0\) và kết thúc sau \(T\) bước. Return tại thời điểm \(t\):

\[
\boxed{
G_t=\sum_{k=0}^{T-t-1}\gamma^kR_{t+k+1}
}
\]

Số hạng cuối cùng là reward ở bước kết thúc episode. Không có reward nào sau terminal state trong episode đó.

Nếu episode kết thúc sau ba bước và reward lần lượt là 1, 0, 10, thì:

\[
G_0=1+\gamma(0)+\gamma^2(10).
\]

Với \(\gamma=0{,}9\), \(G_0=1+8{,}1=9{,}1\).

### 2.2. Episode có thể kết thúc sớm

Trong môi trường có terminal state, độ dài episode có thể khác nhau:

- Robot hoàn thành nhiệm vụ trước giới hạn thời gian.
- Nhân vật trò chơi chạm đích hoặc hết lượt.
- Một quy trình bị kết thúc do điều kiện thất bại.

Return của mỗi episode được tính đến terminal transition thực tế. Không được cộng thêm reward giả bằng 0 hoặc lặp lại reward cuối để làm cho mọi episode có cùng độ dài, trừ khi đó là quy ước rõ ràng của môi trường.

### 2.3. Horizon hữu hạn có thể làm thay đổi chính sách tối ưu

Nếu nhiệm vụ có deadline rõ ràng, trạng thái đầy đủ có thể cần chứa thời gian còn lại. Cùng một vị trí và cùng tài nguyên có thể dẫn đến hành động khác nhau khi còn 20 bước so với khi chỉ còn 1 bước.

Vì vậy, trong bài toán hữu hạn, policy tối ưu có thể phụ thuộc thời điểm:

\[
\pi_t(a\mid s)
\]

thay vì luôn dùng một policy dừng không phụ thuộc thời gian \(\pi(a\mid s)\). Nếu thời gian còn lại ảnh hưởng đến phần thưởng hoặc lựa chọn hành động, hãy đưa nó vào state hoặc dùng mô hình finite-horizon có chỉ số thời gian.

## 3. Discount factor gamma

### 3.1. Trọng số của phần thưởng tương lai

Trong return chiết khấu:

\[
G_t=\sum_{k=0}^{\infty}\gamma^kR_{t+k+1},
\]

reward ở bước tương lai thứ \(k+1\) có trọng số \(\gamma^k\).

| Khoảng cách từ hiện tại | Trọng số |
| --- | --- |
| Bước kế tiếp | \(1\) |
| Sau 1 bước nữa | \(\gamma\) |
| Sau 2 bước nữa | \(\gamma^2\) |
| Sau 3 bước nữa | \(\gamma^3\) |
| Sau \(k\) bước nữa | \(\gamma^k\) |

Reward gần nhất trong chuỗi không bị nhân với gamma; reward ở bước kế tiếp có trọng số 1. Các reward sau đó mới lần lượt được chiết khấu.

### 3.2. Các giá trị gamma thường gặp

- \(\gamma=0\): chỉ quan tâm reward ngay ở bước kế tiếp; các reward sau đó không ảnh hưởng đến return.
- \(\gamma\) gần 0: ưu tiên kết quả ngắn hạn mạnh.
- \(\gamma\) gần 1: coi trọng phần thưởng dài hạn hơn.
- \(\gamma=1\): không chiết khấu; phù hợp với episode hữu hạn có return hữu hạn, nhưng có thể không phù hợp cho môi trường liên tục.

Trong nhiều bài toán discounted continuing, chọn \(0\leq\gamma<1\) giúp tổng return hội tụ khi reward bị chặn.

### 3.3. Ví dụ chọn hành động

Một tác nhân có hai lựa chọn:

- Hành động A nhận reward 5 ngay ở bước tiếp theo, sau đó kết thúc.
- Hành động B nhận reward 0 ở bước tiếp theo và reward 8 ở bước sau đó.

Return của A là:

\[
G_A=5.
\]

Return của B là:

\[
G_B=0+\gamma(8)=8\gamma.
\]

| Gamma | Return A | Return B | Lựa chọn có return cao hơn |
| ---: | ---: | ---: | --- |
| 0,5 | 5 | 4 | A |
| 0,7 | 5 | 5,6 | B |
| 0,9 | 5 | 7,2 | B |

Khi gamma tăng, phần thưởng xa của B có trọng số lớn hơn. Ngưỡng đổi lựa chọn được xác định bởi \(8\gamma>5\), tức \(\gamma>0{,}625\).

Đây là minh họa cho mục tiêu toán học, không có nghĩa một gamma cao luôn tốt hơn. Nếu phần thưởng xa không phản ánh mục tiêu thật hoặc môi trường thay đổi mạnh, gamma cao có thể khiến việc học khó hơn mà không cải thiện quyết định thực tế.

### 3.4. Gamma và horizon hiệu dụng

Với gamma nhỏ hơn 1, tổng trọng số của toàn bộ phần thưởng tương lai là:

\[
1+\gamma+\gamma^2+\cdots=\frac{1}{1-\gamma}.
\]

Đại lượng \(1/(1-\gamma)\) thường được dùng như một cách diễn giải gần đúng về horizon hiệu dụng:

| Gamma | \(1/(1-\gamma)\) |
| ---: | ---: |
| 0,90 | 10 |
| 0,95 | 20 |
| 0,99 | 100 |
| 0,995 | 200 |

Đây không phải giới hạn cứng: reward ở các bước xa vẫn có trọng số khác 0. Nó cho biết quy mô tổng trọng số mà mô hình dành cho tương lai.

### 3.5. Gamma không phải xác suất thành công

Gamma là hệ số trọng số trong mục tiêu tối ưu. Trong một số cách diễn giải toán học, chiết khấu có thể tương đương với việc một quá trình có xác suất tiếp tục nhất định, nhưng trong triển khai RL, không nên mặc định gamma là xác suất tác nhân sống sót, xác suất môi trường không kết thúc hoặc xác suất hành động thành công.

Gamma cũng không tự sửa được reward design. Nếu reward được định nghĩa sai, việc chọn gamma chỉ thay đổi cách cân trọng số của tín hiệu sai đó.

## 4. Return vô hạn và bài toán liên tục

### 4.1. Discounted return

Với môi trường tiếp diễn không có terminal state tự nhiên, return thường được định nghĩa:

\[
\boxed{
G_t=\sum_{k=0}^{\infty}\gamma^kR_{t+k+1}
}
\]

Nếu reward bị chặn, tức \(|R_t|\leq R_{\max}\), và \(0\leq\gamma<1\), ta có:

\[
|G_t|
\leq \sum_{k=0}^{\infty}\gamma^kR_{\max}
=\frac{R_{\max}}{1-\gamma}.
\]

Do đó return có giới hạn hữu hạn. Đây là một lý do quan trọng khiến discounted objective thuận tiện trong continuing MDP.

### 4.2. Điều gì xảy ra nếu gamma bằng 1?

Nếu môi trường tiếp diễn và reward trung bình dương kéo dài mãi, tổng không chiết khấu có thể tăng vô hạn:

\[
G_t=1+1+1+\cdots=\infty.
\]

Nếu reward âm kéo dài mãi, tổng có thể tiến đến âm vô hạn. Vì vậy, \(\gamma=1\) thường cần cấu trúc episode hữu hạn hoặc điều kiện hội tụ đặc biệt.

### 4.3. Average-reward objective

Một số continuing tasks không muốn chiết khấu tương lai mà muốn tối đa hóa reward trung bình dài hạn:

\[
\rho^\pi=
\lim_{T\to\infty}
\frac{1}{T}
\mathbb{E}_{\pi}
\left[\sum_{t=0}^{T-1}R_{t+1}\right].
\]

Đây là average-reward criterion. Nó đánh giá tốc độ tích lũy reward trung bình theo thời gian, thay vì tổng discounted return. Hai tiêu chí có thể tạo ra policy tối ưu khác nhau.

Ví dụ, một hệ thống vận hành liên tục có thể cần tối đa hóa số tác vụ hoàn thành trung bình mỗi giờ. Khi đó average reward có thể gần với mục tiêu nghiệp vụ hơn discounted return, nếu giả định về trạng thái ổn định phù hợp.

## 5. Mục tiêu tối ưu policy

### 5.1. Policy tạo ra phân phối hành động

Policy \(\pi(a\mid s)\) quy định xác suất chọn hành động \(a\) khi đang ở trạng thái \(s\). Policy có thể xác định (deterministic) hoặc ngẫu nhiên (stochastic).

Một policy cùng với động lực học của môi trường tạo ra phân phối trên các quỹ đạo:

\[
\tau=(S_0,A_0,R_1,S_1,A_1,R_2,\ldots).
\]

Mỗi quỹ đạo tạo ra một return. Vì hành động và môi trường có thể ngẫu nhiên, mục tiêu thường là tối đa hóa kỳ vọng return:

\[
\boxed{
J(\pi)=\mathbb{E}_{\tau\sim\pi}[G_0]
}
\]

Với discounted objective:

\[
J(\pi)=
\mathbb{E}_{\pi}
\left[
\sum_{t=0}^{\infty}\gamma^tR_{t+1}
\right].
\]

Với episode hữu hạn, tổng dừng ở terminal transition. Kỳ vọng được tính trên trạng thái ban đầu, hành động do policy chọn và chuyển tiếp ngẫu nhiên của môi trường.

### 5.2. Tối ưu kỳ vọng khác với tối đa hóa reward từng bước

Một policy không nhất thiết chọn hành động có reward tức thời cao nhất. Nó chọn hành động tối đa hóa return kỳ vọng từ hiện tại.

Ví dụ, một robot có thể phải đi vòng qua một con đường dài hơn, nhận reward thấp hơn ở vài bước đầu, để tránh va chạm và đạt mục tiêu an toàn. Nếu chỉ tối đa hóa reward hiện tại, robot có thể chọn đường tắt nguy hiểm.

### 5.3. Từ mục tiêu policy đến value function

State-value của policy \(\pi\):

\[
\boxed{
V^\pi(s)=
\mathbb{E}_{\pi}[G_t\mid S_t=s]
}
\]

Action-value:

\[
\boxed{
Q^\pi(s,a)=
\mathbb{E}_{\pi}[G_t\mid S_t=s,A_t=a]
}
\]

\(V^\pi(s)\) đo return kỳ vọng khi bắt đầu từ state \(s\) và tiếp tục làm theo policy \(\pi\). \(Q^\pi(s,a)\) đo return kỳ vọng khi chọn hành động \(a\) trước, rồi tiếp tục theo policy.

Value function là công cụ để ước lượng chất lượng dài hạn của trạng thái và hành động, từ đó hỗ trợ policy cải thiện.

## 6. Phương trình Bellman và cấu trúc return

### 6.1. Phương trình Bellman expectation

Return có thể tách thành reward bước kế tiếp và phần return còn lại:

\[
G_t=R_{t+1}+\gamma G_{t+1}.
\]

Lấy kỳ vọng theo policy:

\[
\boxed{
V^\pi(s)=
\mathbb{E}_{\pi}
\left[
R_{t+1}+\gamma V^\pi(S_{t+1})
\mid S_t=s
\right].
}
\]

Đây là Bellman expectation equation. Giá trị của trạng thái bằng reward kỳ vọng ngay sau hành động cộng với gamma nhân giá trị kỳ vọng của trạng thái tiếp theo.

### 6.2. Bellman equation cho action-value

\[
Q^\pi(s,a)=
\mathbb{E}
\left[
R_{t+1}+
\gamma\sum_{a'}\pi(a'\mid S_{t+1})Q^\pi(S_{t+1},a')
\mid s,a
\right].
\]

Sau hành động hiện tại, môi trường tạo state tiếp theo; policy chọn hành động tiếp theo theo phân phối của nó. Gamma chiết khấu phần giá trị tiếp nối.

### 6.3. Bellman optimality

Giá trị tối ưu thỏa:

\[
V^*(s)=
\max_a
\mathbb{E}
\left[
R_{t+1}+\gamma V^*(S_{t+1})
\mid s,a
\right].
\]

Với action-value:

\[
Q^*(s,a)=
\mathbb{E}
\left[
R_{t+1}+\gamma\max_{a'}Q^*(S_{t+1},a')
\mid s,a
\right].
\]

Đây là cơ sở của nhiều thuật toán value-based như Q-learning. Trong Q-learning, mục tiêu cập nhật một mẫu thường có dạng:

\[
y_t=R_{t+1}+
\gamma(1-\text{terminal})\max_{a'}Q(S_{t+1},a').
\]

Khi chuyển tiếp kết thúc episode thật sự, phần bootstrap từ trạng thái tiếp theo bị loại bỏ. Trong một số môi trường có time limit chỉ để cắt đoạn thu thập dữ liệu, cách xử lý bootstrap cần phân biệt với terminal state thực.

## 7. Reward timing và terminal state

### 7.1. Thời điểm nhận reward

Quy ước phổ biến trong MDP là tác nhân ở \(S_t\), chọn \(A_t\), nhận \(R_{t+1}\) và đi đến \(S_{t+1}\). Do đó return bắt đầu tại \(t\) có reward đầu tiên là \(R_{t+1}\), không phải \(R_t\).

Khi đọc dữ liệu hoặc viết code, cần xác định reward đang được lưu cùng state hiện tại hay cùng transition. Lệch một chỉ số thời gian có thể làm sai return, target của value function và đánh giá policy.

### 7.2. Terminal transition

Nếu episode kết thúc sau transition \(t\rightarrow t+1\), reward \(R_{t+1}\) vẫn được tính vào return. Nhưng không có continuation value sau terminal:

\[
G_t=R_{t+1}
\]

cho bước cuối cùng của episode.

Trong Bellman target, có thể dùng cờ terminal để tắt phần bootstrap:

\[
y=R+\gamma(1-d)V(S'),
\]

trong đó \(d=1\) nếu chuyển tiếp đi vào terminal state.

### 7.3. Termination và truncation

Một episode có thể dừng vì:

- **Termination:** nhiệm vụ kết thúc theo định nghĩa môi trường, chẳng hạn đạt đích hoặc thua cuộc.
- **Truncation:** dữ liệu bị cắt do giới hạn thời gian hoặc giới hạn thu thập, dù trạng thái có thể tiếp tục về mặt động lực học.

Hai trường hợp không phải lúc nào cũng được xử lý giống nhau khi bootstrap. Nếu truncation chỉ là giới hạn thu thập và state tiếp theo còn có ý nghĩa, một số thuật toán vẫn bootstrap từ state đó. Nếu giới hạn thời gian là một phần thật của nhiệm vụ và hết giờ đồng nghĩa thất bại/kết thúc, nó có thể được mô hình hóa như terminal. Phải dựa trên định nghĩa task, không chỉ dựa vào tên cờ trong code.

## 8. Ví dụ Python tính return

### 8.1. Hàm tính discounted return

~~~python
def discounted_return(rewards, gamma):
    total = 0.0
    for reward in reversed(rewards):
        total = reward + gamma * total
    return total

rewards = [2, 3, 4]
print(discounted_return(rewards, gamma=0.9))
# 7.94
~~~

Tính ngược từ reward cuối giúp tránh phải tạo riêng danh sách các lũy thừa gamma. Công thức đệ quy là:

\[
G_t=R_{t+1}+\gamma G_{t+1},
\]

với return sau terminal được đặt bằng 0.

### 8.2. Tính return tại mọi bước trong một episode

~~~python
def returns_to_go(rewards, gamma):
    result = [0.0] * len(rewards)
    running_return = 0.0

    for index in range(len(rewards) - 1, -1, -1):
        running_return = rewards[index] + gamma * running_return
        result[index] = running_return

    return result

episode_rewards = [1, 0, 10]
print(returns_to_go(episode_rewards, gamma=0.9))
# [9.1, 9.0, 10.0]
~~~

Danh sách kết quả ở vị trí \(t\) là return bắt đầu từ reward tương ứng với bước \(t\). Ví dụ này giả định episode kết thúc ngay sau reward cuối và không có continuation value.

### 8.3. Kiểm tra gamma

~~~python
for gamma in [0.0, 0.5, 0.9, 0.99, 1.0]:
    value = discounted_return([2, 3, 4], gamma)
    print(gamma, value)
~~~

Với episode hữu hạn, gamma bằng 1 vẫn cho tổng hữu hạn. Với continuing task vô hạn, không nên dùng đoạn tính hữu hạn này để kết luận return vô hạn hội tụ; phải chọn discounted objective với gamma nhỏ hơn 1 hoặc một tiêu chí average-reward phù hợp.

## 9. Chọn discount factor theo bài toán

### 9.1. Bắt đầu từ ý nghĩa nghiệp vụ

Hãy tự hỏi:

- Lợi ích trong bao lâu còn có ý nghĩa với quyết định?
- Môi trường có episode hữu hạn hay tiếp diễn?
- Có deadline hoặc ngân sách bước cố định không?
- Phần thưởng xa có đáng tin và có thể quy trách nhiệm cho hành động hiện tại không?
- Hệ thống cần ưu tiên hiệu quả ngắn hạn, dài hạn hay trung bình ổn định?

Ví dụ:

- Robot né vật cản trong một nhiệm vụ ngắn có thể cần tối ưu kết quả đến khi hoàn thành.
- Hệ thống quản lý năng lượng liên tục có thể cần cân bằng lợi ích lâu dài và average reward.
- Tác nhân chơi trò chơi có thể cần gamma cao nếu chiến thắng cuối cùng quan trọng hơn điểm nhỏ trước mắt.

### 9.2. Gamma quá thấp

Gamma thấp có thể:

- Khiến tác nhân ưu tiên reward tức thời.
- Bỏ qua hành động đầu tư có lợi ích ở xa.
- Học nhanh hơn trong một số trường hợp do return ít phụ thuộc tương lai xa.
- Tạo policy ngắn hạn không đạt mục tiêu cuối cùng.

### 9.3. Gamma quá cao

Gamma gần 1 có thể:

- Làm các reward xa ảnh hưởng mạnh đến target hiện tại.
- Tăng horizon hiệu dụng.
- Khiến target value phụ thuộc nhiều vào ước lượng dài hạn chưa chính xác.
- Làm learning target có phương sai lớn hoặc khó ổn định hơn trong một số thuật toán.

Gamma cao không luôn làm thuật toán mất ổn định, nhưng thường tăng mức phụ thuộc vào việc ước lượng tương lai. Cần đánh giá thực nghiệm thay vì chỉ chọn giá trị gần 1 theo trực giác.

### 9.4. Phân biệt gamma với reward scale

Gamma điều chỉnh trọng số theo khoảng cách thời gian; reward scale điều chỉnh độ lớn tín hiệu. Nếu nhân mọi reward với một hằng số dương \(c\), return cũng nhân với \(c\), và trong bài toán tối ưu lý tưởng, thứ tự policy theo expected return không đổi. Tuy nhiên, trong thuật toán học thực tế, scale reward có thể ảnh hưởng gradient, learning rate, clipping và độ ổn định.

Không nên dùng gamma để bù cho reward quá lớn hoặc quá nhỏ. Hãy thiết kế reward có ý nghĩa, kiểm tra scale, rồi chọn gamma theo horizon cần tối ưu.

## 10. Những lỗi thường gặp

1. **Tối ưu reward tức thời thay vì return:** hành động tốt ở bước hiện tại có thể dẫn đến kết quả dài hạn kém.
2. **Chiết khấu sai chỉ số:** reward đầu tiên sau thời điểm \(t\) có trọng số 1, không phải gamma.
3. **Quên dừng tại terminal:** cộng continuation value sau khi episode đã kết thúc.
4. **Nhầm truncation với termination:** có thể làm target bootstrap sai.
5. **Dùng gamma bằng 1 cho continuing task không có điều kiện hội tụ:** tổng return có thể vô hạn.
6. **So sánh policy với horizon khác nhau:** policy được đánh giá trên số bước khác nhau không còn cùng mục tiêu.
7. **Chọn gamma chỉ vì thuật toán mẫu dùng giá trị đó:** gamma cần phản ánh mục tiêu và horizon của task.
8. **Nhầm gamma với xác suất thành công hoặc xác suất kết thúc:** đây là hệ số chiết khấu trong hàm mục tiêu.

## 11. Quy trình xây dựng mục tiêu return

~~~mermaid
flowchart TD
    A["Định nghĩa state, action và reward"] --> B["Xác định episode hữu hạn hay continuing"]
    B --> C["Xác định terminal và truncation"]
    C --> D["Chọn mục tiêu: finite discounted, infinite discounted hoặc average reward"]
    D --> E["Chọn gamma và horizon"]
    E --> F["Viết return và value function"]
    F --> G["Kiểm tra Bellman target và reward timing"]
    G --> H["Đánh giá policy qua nhiều episode hoặc time window"]
    H --> I["Phân tích độ nhạy gamma và reward scale"]
~~~

Trước khi huấn luyện, ghi rõ:

- Reward được phát ra ở transition nào.
- Episode kết thúc khi nào.
- Có time limit hay không và nó mang ý nghĩa gì.
- Return tính đến terminal hay dùng average reward.
- Gamma áp dụng cho reward ở khoảng cách nào.
- Mục tiêu là kỳ vọng return từ phân phối trạng thái ban đầu nào.
- Cách đánh giá có dùng cùng horizon và điều kiện môi trường giữa các policy không.

## 12. Bài tập tự luyện

Hãy tự giải trước khi xem phần tự đối chiếu.

### Bài 1 — Tính return

Một episode có reward lần lượt là 3, 0, 5. Discount factor là 0,8.

a. Tính \(G_0\).

b. Tính \(G_1\).

c. Nếu gamma bằng 1, \(G_0\) là bao nhiêu?

### Bài 2 — So sánh hai hành động

Ở một trạng thái, hành động A nhận reward 4 ở bước kế tiếp rồi kết thúc. Hành động B nhận reward 1 ở bước kế tiếp và reward 5 ở bước sau đó.

a. Viết return của A và B.

b. Với gamma bằng 0,5, hành động nào có return cao hơn?

c. Tìm điều kiện gamma để B có return lớn hơn A.

### Bài 3 — Gamma và horizon hiệu dụng

Một tác nhân dùng gamma bằng 0,95.

a. Tính \(1/(1-\gamma)\).

b. Đại lượng này diễn giải điều gì?

c. Nó có nghĩa mọi reward sau đúng 20 bước bị bỏ qua không?

### Bài 4 — Episode hay continuing?

Một robot vận hành trong nhà máy. Ca làm việc kết thúc sau 8 giờ, nhưng robot có thể tiếp tục hoạt động ở ca sau và trạng thái máy không bị reset.

a. Việc hết 8 giờ có nhất thiết là terminal state của MDP không?

b. Nếu chỉ cắt dữ liệu huấn luyện tại cuối ca, nên cân nhắc điều gì khi bootstrap?

c. Nêu một tiêu chí mục tiêu có thể phù hợp cho hệ thống hoạt động liên tục.

### Bài 5 — Bellman target

Một mẫu chuyển tiếp có reward \(R=2\), gamma bằng 0,9 và giá trị ước lượng của state tiếp theo là 10.

a. Tính target nếu transition không terminal.

b. Tính target nếu transition đi vào terminal state.

c. Giải thích vai trò của cờ terminal.

### Bài 6 — Chọn mục tiêu

Một trò chơi có episode kết thúc khi người chơi thắng hoặc thua. Reward lớn chỉ được phát ở cuối episode; các bước trước có reward bằng 0.

a. Vì sao return hữu ích hơn reward tức thời để đánh giá hành động sớm?

b. Gamma gần 1 ảnh hưởng thế nào đến reward cuối episode?

c. Vì sao vẫn cần kiểm tra độ nhạy theo gamma?

### Gợi ý tự đối chiếu

**Bài 1.** a. \(3+0{,}8(0)+0{,}8^2(5)=6{,}2\). b. \(0+0{,}8(5)=4\). c. \(3+0+5=8\).

**Bài 2.** a. \(G_A=4\), \(G_B=1+5\gamma\). b. A=4, B=3,5 nên A cao hơn. c. \(1+5\gamma>4\), do đó \(\gamma>0{,}6\).

**Bài 3.** a. \(1/(1-0{,}95)=20\). b. Đây là quy mô tổng trọng số discounted, một cách diễn giải gần đúng horizon hiệu dụng. c. Không; các reward xa hơn vẫn có trọng số dương, chỉ giảm theo lũy thừa gamma.

**Bài 4.** a. Không nhất thiết; nếu trạng thái máy và quá trình vận hành tiếp tục, hết ca có thể chỉ là ranh giới báo cáo. b. Nếu trạng thái tiếp theo còn thuộc cùng quá trình, cắt dữ liệu không nên tự động đặt continuation value bằng 0. c. Average-reward objective có thể phù hợp nếu cần tối đa hóa reward trung bình dài hạn.

**Bài 5.** a. \(2+0{,}9(10)=11\). b. \(2\). c. Terminal cho biết không còn phần return tương lai trong episode để bootstrap.

**Bài 6.** a. Hành động sớm có thể dẫn đến thắng hoặc thua sau nhiều bước dù reward hiện tại bằng 0; return truyền giá trị cuối episode về các quyết định trước. b. Gamma gần 1 giữ trọng số lớn cho reward cuối, dù nó đến sau nhiều bước. c. Gamma quá thấp có thể làm tín hiệu cuối bị suy giảm; gamma quá cao có thể tăng độ khó ước lượng return dài hạn.

## Tổng kết

Reward là tín hiệu ở một transition; return là tổng phần thưởng từ thời điểm hiện tại trở đi. Discount factor gamma quyết định trọng số của reward theo khoảng cách thời gian. Episode hữu hạn có thể dùng return không chiết khấu nếu tổng hữu hạn; continuing tasks thường dùng discounted return với gamma nhỏ hơn 1 hoặc average-reward objective. Mục tiêu RL thường là tối đa hóa kỳ vọng return của policy. Value function và phương trình Bellman biểu diễn return theo cách đệ quy, tạo nền tảng cho nhiều thuật toán học tăng cường. Để tối ưu đúng, cần định nghĩa rõ reward timing, terminal state, horizon và giao thức đánh giá.
