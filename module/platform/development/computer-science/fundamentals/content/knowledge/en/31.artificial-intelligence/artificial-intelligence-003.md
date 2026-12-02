# Học có giám sát, không giám sát và học tăng cường

Trong trí tuệ nhân tạo (Artificial Intelligence — AI), nhiều hệ thống cải thiện hành vi bằng cách học từ dữ liệu hoặc từ kết quả tương tác với môi trường. Ba cách tổ chức bài toán học máy quan trọng là **học có giám sát** (supervised learning), **học không giám sát** (unsupervised learning) và **học tăng cường** (reinforcement learning — RL). Chúng khác nhau trước hết ở **tín hiệu mà hệ thống nhận được để học** và **mục tiêu cần tối ưu**, chứ không đơn thuần ở thuật toán hay ngôn ngữ lập trình.

Bài học đặt ba cách học trong nền tảng khoa học máy tính: cách biểu diễn thông tin thành đặc trưng, cách thuật toán xử lý dữ liệu, chi phí tính toán, phương pháp đánh giá và việc kết nối mô hình với chương trình, cơ sở dữ liệu, mạng và hệ thống thực tế.

## 1. Bức tranh chung: Hệ thống học từ điều gì?

Hãy xét một nền tảng học trực tuyến:

- **Học có giám sát:** Từ lịch sử luyện tập và kết quả kiểm tra đã biết, dự đoán người học có thể hoàn thành bài đánh giá tiếp theo hay không.
- **Học không giám sát:** Từ các đặc điểm hoạt động, tìm ra những nhóm hành vi học tập có nét tương đồng khi chưa có nhãn nhóm được định nghĩa sẵn.
- **Học tăng cường:** Một tác nhân thử lựa chọn bài tập tiếp theo, quan sát phản hồi của môi trường học tập và điều chỉnh cách lựa chọn nhằm tối ưu hiệu quả học dài hạn.

Sự khác biệt cốt lõi:

| Tiêu chí | Học có giám sát | Học không giám sát | Học tăng cường |
|---|---|---|---|
| Dữ liệu/tín hiệu | Các cặp đầu vào và nhãn đúng `(x, y)` | Các đầu vào `x`, không có nhãn mục tiêu cho nhiệm vụ học | Các tương tác `(s, a, r, s')`: trạng thái, hành động, phần thưởng, trạng thái tiếp theo |
| Câu hỏi chính | “Với đầu vào này, kết quả nào hợp lý?” | “Dữ liệu có cấu trúc hoặc quy luật gì?” | “Nên hành động thế nào để đạt kết quả tốt về lâu dài?” |
| Kết quả thường gặp | Bộ phân loại, bộ dự báo giá trị | Cụm dữ liệu, biểu diễn gọn, cấu trúc tiềm ẩn | Chính sách chọn hành động |
| Phản hồi học tập | So sánh dự đoán với nhãn | Tiêu chí cấu trúc được thiết kế, như khoảng cách trong cụm | Phần thưởng có thể đến sau nhiều hành động |
| Đánh giá | Trên tập dữ liệu có nhãn tách riêng | Chất lượng cấu trúc và tính hữu ích theo mục tiêu sử dụng | Tổng phần thưởng, độ an toàn, hiệu quả trên các lượt tương tác |

```mermaid
flowchart TB
    A["Bài toán AI"] --> B{"Nguồn tín hiệu học?"}
    B -->|"Có đầu ra đúng cho từng ví dụ"| C["Học có giám sát"]
    B -->|"Dữ liệu không có nhãn mục tiêu"| D["Học không giám sát"]
    B -->|"Hành động → môi trường → phần thưởng"| E["Học tăng cường"]
    C --> F["Dự đoán nhãn hoặc giá trị"]
    D --> G["Phát hiện cấu trúc dữ liệu"]
    E --> H["Học chính sách hành động"]
```

Đây là cách **phân loại bài toán**, không phải ba kiểu phần mềm hoàn toàn tách biệt. Một hệ thống có thể vừa dùng phân cụm để khám phá dữ liệu, vừa dùng mô hình có giám sát để dự báo và dùng các dự báo đó trong một hệ thống ra quyết định.

## 2. Học có giám sát: Học từ ví dụ đã có đáp án

### 2.1. Đầu vào, nhãn và hàm dự đoán

Một tập huấn luyện có giám sát thường có dạng:

\[
D = \{(x_1,y_1),(x_2,y_2),\ldots,(x_n,y_n)\}.
\]

Trong đó, `x_i` là **vector đặc trưng** (feature vector) mô tả một đối tượng, còn `y_i` là **nhãn mục tiêu** (target) đã quan sát. Mô hình học hàm `f_\theta(x)`, với tham số `\theta` được điều chỉnh để dự đoán gần với nhãn nhất theo một hàm mất mát.

Ví dụ: để dự đoán khả năng hoàn thành bài kiểm tra cuối tuần, `x` có thể chứa số bài đã luyện và tỷ lệ làm đúng trong **các ngày trước bài kiểm tra**; `y` là kết quả hoàn thành đã biết của những tuần trong quá khứ. Thông tin chỉ xuất hiện sau thời điểm dự đoán không được đưa vào `x`.

Hai dạng thường gặp:

- **Phân loại (classification):** `y` là một lớp, chẳng hạn “thư rác/không phải thư rác”, “có lỗi/không lỗi”. Với nhiều lớp, mô hình có thể xuất xác suất cho từng lớp rồi chọn lớp phù hợp.
- **Hồi quy (regression):** `y` là giá trị số liên tục, chẳng hạn thời gian hoàn thành một tác vụ hoặc nhu cầu tài nguyên máy chủ trong giờ tới.

Huấn luyện thường tìm tham số làm nhỏ tổn thất trung bình:

\[
\min_{\theta}\ \frac{1}{n}\sum_{i=1}^{n}
\ell(f_\theta(x_i),y_i).
\]

Hàm `\ell` phụ thuộc bài toán: sai số bình phương thường gặp trong hồi quy; hàm mất mát phân loại phù hợp với xác suất dự đoán thường gặp trong phân loại. Một số mô hình còn thêm **điều chuẩn (regularization)** để hạn chế việc học quá sát các ví dụ đã thấy.

### 2.2. Quy trình thực hiện

1. **Xác định mục tiêu:** Dự đoán điều gì, vào thời điểm nào, để hỗ trợ quyết định nào?
2. **Chuẩn bị nhãn:** Thu thập hoặc gán nhãn đủ đáng tin cậy; kiểm tra nhãn thiếu, sai và thiên lệch.
3. **Biểu diễn dữ liệu:** Chuyển văn bản, số liệu, sự kiện thành đặc trưng. Các thuộc tính định lượng có thang đo rất khác nhau có thể cần chuẩn hóa.
4. **Tách tập dữ liệu:** Tập huấn luyện dùng học mô hình; tập xác thực dùng chọn cấu hình; tập kiểm tra độc lập dùng ước lượng hiệu quả cuối cùng.
5. **Huấn luyện và so sánh:** Bắt đầu từ mô hình đơn giản để có mốc tham chiếu; điều chỉnh mô hình dựa trên tập xác thực.
6. **Đánh giá và triển khai:** Kiểm tra sai số theo nhóm/tình huống quan trọng, sau đó theo dõi chất lượng khi dữ liệu thực tế thay đổi.

Với dữ liệu theo thời gian, cần chú ý thứ tự thời gian: huấn luyện từ quá khứ và kiểm tra trên giai đoạn sau thường phản ánh tình huống vận hành tốt hơn cách chia ngẫu nhiên.

### 2.3. Ví dụ lập trình: Bộ phân loại k láng giềng gần nhất

Thuật toán **k-nearest neighbors (k-NN)** dự đoán nhãn dựa trên `k` điểm có nhãn gần nhất. Ví dụ Python dưới đây dùng hai đặc trưng đã chuẩn hóa trong khoảng 0–1 và nhãn minh họa 0/1:

```python
from collections import Counter

# Mỗi bản ghi: ([đặc_trưng_1, đặc_trưng_2], nhãn)
training_data = [
    ([0.10, 0.20], 0),
    ([0.20, 0.30], 0),
    ([0.80, 0.70], 1),
    ([0.90, 0.80], 1),
]

def predict_knn(features, k=3):
    def squared_distance(record):
        known_features, _ = record
        return sum(
            (a - b) ** 2
            for a, b in zip(features, known_features)
        )

    nearest = sorted(training_data, key=squared_distance)[:k]
    votes = Counter(label for _, label in nearest)
    return votes.most_common(1)[0][0]

print(predict_knn([0.75, 0.65]))  # 1
```

k-NN minh họa trực tiếp tư duy “đầu vào giống ví dụ đã biết thì có thể cho đầu ra giống nhau”. Nó gần như lưu các ví dụ khi “huấn luyện”, sau đó tính khoảng cách lúc dự đoán. Các giá trị đặc trưng và nhãn trong đoạn mã chỉ là dữ liệu giả lập; muốn dùng thực tế cần chọn đặc trưng phù hợp và kiểm tra mô hình trên dữ liệu chưa thấy.

### 2.4. Đánh giá mô hình có giám sát

Với phân loại, có thể xem **ma trận nhầm lẫn** gồm dự đoán dương/âm và kết quả thực tế dương/âm:

| Chỉ số | Ý nghĩa | Khi nào hữu ích? |
|---|---|---|
| Accuracy | Tỷ lệ dự đoán đúng trên toàn bộ mẫu | Các lớp tương đối cân bằng và chi phí lỗi gần nhau |
| Precision | Trong các mẫu dự đoán dương, bao nhiêu mẫu thực sự dương? | Khi báo động nhầm gây tốn kém |
| Recall | Trong các mẫu thực sự dương, phát hiện được bao nhiêu? | Khi bỏ sót là rủi ro chính |
| F1 | Trung bình điều hòa của precision và recall | Khi cần cân bằng hai chỉ số trên |

Với hồi quy, **MAE** (trung bình sai số tuyệt đối) dễ giải thích theo đơn vị mục tiêu; **RMSE** (căn bậc hai trung bình sai số bình phương) phạt sai số lớn mạnh hơn. Độ chính xác trên tập huấn luyện tự nó không đủ: mô hình có thể **quá khớp** (overfitting), ghi nhớ nhiễu thay vì khái quát hóa sang dữ liệu mới. Ngược lại, mô hình quá đơn giản có thể **thiếu khớp** (underfitting).

Ví dụ, nếu 98% thông điệp không phải thư rác, mô hình luôn đoán “không phải thư rác” đạt accuracy 98% nhưng hoàn toàn không phát hiện thư rác. Vì vậy, phải chọn chỉ số theo mục tiêu nghiệp vụ và phân bố lớp.

## 3. Học không giám sát: Khám phá cấu trúc khi chưa có nhãn mục tiêu

### 3.1. Hệ thống cố gắng tìm điều gì?

Trong học không giám sát, tập dữ liệu chủ yếu là:

\[
D = \{x_1,x_2,\ldots,x_n\}.
\]

Không có nhãn mục tiêu `y_i` cho nhiệm vụ học đang xét. Thuật toán tìm một **cấu trúc hữu ích** do tiêu chí của nó xác định. “Không có nhãn” không có nghĩa là thuật toán tự hiểu được ý nghĩa xã hội hoặc nghiệp vụ của mọi nhóm tạo ra.

Các nhiệm vụ tiêu biểu:

- **Phân cụm (clustering):** Nhóm các điểm tương đồng, ví dụ nhóm máy chủ theo mẫu tiêu thụ CPU và bộ nhớ hoặc nhóm cách học tập dựa trên hành vi.
- **Giảm chiều (dimensionality reduction):** Tạo biểu diễn với ít biến hơn để hỗ trợ khám phá, nén hoặc tiền xử lý. PCA tìm các hướng giữ lại nhiều phương sai trong dữ liệu đã biến đổi phù hợp.
- **Phát hiện bất thường (anomaly detection):** Tìm các quan sát khác biệt đáng kể so với cấu trúc bình thường đã mô hình hóa. Đây là một cách tiếp cận thường dùng, nhưng một số bài toán bất thường cũng có thể học có giám sát nếu có nhãn.

### 3.2. Ví dụ k-means: Phân cụm dựa trên khoảng cách

**k-means** biểu diễn mỗi cụm bằng một tâm cụm (centroid), rồi lặp lại hai thao tác:

1. Gán từng điểm vào tâm cụm gần nhất.
2. Cập nhật mỗi tâm bằng trung bình của các điểm đã được gán.

Với `k` tâm `\mu_1,\ldots,\mu_k` và hàm gán cụm `c(i)`, mục tiêu thường viết là:

\[
\min_{\mu_1,\ldots,\mu_k,c}\ 
\sum_{i=1}^{n}\|x_i-\mu_{c(i)}\|_2^2.
\]

Ví dụ một chiều: dữ liệu `[1,2,3,8,9,10]`, chọn `k=2` và hai tâm ban đầu `1`, `8`. Sau một lần gán và cập nhật, ta có hai nhóm `[1,2,3]` và `[8,9,10]`, với tâm mới lần lượt là `2` và `9`. Thuật toán khám phá rằng các giá trị gần nhau hình thành hai vùng, nhưng không biết sẵn các vùng này mang tên gì.

```python
points = [1.0, 2.0, 3.0, 8.0, 9.0, 10.0]
centers = [1.0, 8.0]  # k = 2, khởi tạo minh họa

for _ in range(10):
    groups = [[], []]
    for value in points:
        cluster = min(
            range(2),
            key=lambda i: abs(value - centers[i])
        )
        groups[cluster].append(value)

    updated = [
        sum(group) / len(group) if group else centers[i]
        for i, group in enumerate(groups)
    ]
    if updated == centers:
        break
    centers = updated

print(groups)   # [[1.0, 2.0, 3.0], [8.0, 9.0, 10.0]]
print(centers)  # [2.0, 9.0]
```

Trong dữ liệu nhiều chiều, mỗi điểm là một vector; khoảng cách thường dùng là Euclid. **Chuẩn hóa đặc trưng** quan trọng: nếu “thời lượng” nằm trong khoảng 0–10.000 còn “tỷ lệ đúng” nằm trong khoảng 0–1, khoảng cách thô dễ bị chi phối bởi thời lượng. k-means cũng nhạy với khởi tạo và điểm ngoại lai, và phù hợp hơn với các cụm tương đối gọn theo khoảng cách đã chọn; nó không bảo đảm tìm đúng mọi hình dạng cụm.

### 3.3. Đánh giá khi không có đáp án chuẩn

Không có nhãn mục tiêu không đồng nghĩa với việc không thể đánh giá. Có ít nhất ba góc nhìn:

1. **Tiêu chí nội tại:** Điểm trong cùng cụm có gần nhau không, các cụm có tách biệt không? Chỉ số silhouette là một ví dụ, nhưng phụ thuộc khái niệm khoảng cách và hình dạng cụm.
2. **Độ ổn định:** Cấu trúc có còn tương tự khi thay đổi mẫu dữ liệu, khởi tạo hoặc cấu hình một cách hợp lý không?
3. **Giá trị đối với mục tiêu:** Những cụm này có giúp giải thích dữ liệu, hỗ trợ phân tích hoặc cải thiện bước xử lý tiếp theo không? Có thể dùng đánh giá của chuyên gia hoặc tập nhãn độc lập **chỉ để kiểm chứng**, nếu có.

Không nên mặc định hai cụm có nghĩa là “người học giỏi” và “người học yếu” chỉ vì thuật toán tách được hai nhóm. Tên và ý nghĩa của nhóm là **diễn giải cần kiểm chứng**, còn thuật toán chỉ tối ưu tiêu chí đã lập trình.

## 4. Học tăng cường: Học chuỗi hành động thông qua phần thưởng

### 4.1. Khác biệt căn bản so với học có giám sát

Trong học tăng cường, một **tác nhân** (agent) ra hành động trong **môi trường** (environment), rồi nhận quan sát trạng thái mới và phần thưởng (reward). Hành động có thể thay đổi dữ liệu và các tình huống mà tác nhân sẽ gặp sau đó.

```mermaid
flowchart LR
    A["Tác nhân (agent)"] -->|"Hành động aₜ"| E["Môi trường"]
    E -->|"Trạng thái sₜ₊₁ và phần thưởng rₜ₊₁"| A
```

Các khái niệm chính:

| Ký hiệu | Ý nghĩa |
|---|---|
| `s_t` | Trạng thái tại thời điểm `t`; mô tả tình huống hiện tại |
| `a_t` | Hành động tác nhân chọn |
| `r_{t+1}` | Phần thưởng môi trường trả về sau hành động |
| `s_{t+1}` | Trạng thái tiếp theo |
| `\pi(a\mid s)` | Chính sách (policy): quy tắc/phân bố chọn hành động theo trạng thái |
| `\gamma` | Hệ số chiết khấu, thường từ 0 đến 1, điều chỉnh trọng số phần thưởng tương lai |

Một mô hình nền tảng thường dùng là **quá trình quyết định Markov (MDP)**. Với giả thiết Markov, trạng thái hiện tại chứa đủ thông tin liên quan để mô tả phân bố trạng thái/phần thưởng tiếp theo khi đã biết hành động. Trong ứng dụng thực tế, xây dựng được trạng thái thỏa giả thiết này là một thách thức, đặc biệt khi tác nhân chỉ quan sát một phần môi trường.

Tác nhân thường muốn tối đa hóa **tổng phần thưởng chiết khấu kỳ vọng**:

\[
\mathbb{E}_\pi\left[\sum_{t=0}^{T}\gamma^t r_{t+1}\right].
\]

Phần thưởng **không phải nhãn đúng cho từng hành động**. Ví dụ, một hành động có thể làm giảm kết quả tức thời nhưng mở đường đến kết quả tốt hơn ở nhiều bước sau. Vì thế, học tăng cường phải giải quyết bài toán **gán công cho hành động** (credit assignment) trên chuỗi thời gian.

### 4.2. Thăm dò và khai thác

- **Khai thác (exploitation):** Chọn hành động hiện có vẻ đem lại phần thưởng cao nhất.
- **Thăm dò (exploration):** Thử hành động chưa chắc chắn để biết chúng có tốt hơn hay không.

Nếu chỉ khai thác, tác nhân dễ mắc kẹt ở lựa chọn khá tốt nhưng chưa tối ưu. Nếu chỉ thăm dò, hệ thống liên tục thử mà không tận dụng tri thức đã học. Một chiến lược đơn giản là **ε-greedy**: chọn ngẫu nhiên với xác suất `\varepsilon`, còn lại chọn hành động có giá trị ước lượng cao nhất.

Trong hệ thống có tác động đến con người hoặc thiết bị thật, thăm dò cần được giới hạn bởi các quy tắc an toàn; không nên để tác nhân tùy ý thử mọi hành động chỉ vì phần thưởng chưa rõ.

### 4.3. Q-learning và ví dụ từng bước

Với không gian trạng thái và hành động nhỏ, **Q-learning** có thể dùng bảng `Q(s,a)` để ước lượng tổng phần thưởng tương lai khi chọn hành động `a` ở trạng thái `s`. Một cập nhật cơ bản:

\[
Q(s,a)\leftarrow Q(s,a)+\alpha\Big[
r+\gamma\max_{a'}Q(s',a')-Q(s,a)
\Big].
\]

Ở đây, `\alpha` là tốc độ học; `r+\gamma\max_{a'}Q(s',a')` là **mục tiêu cập nhật**. Khi `s'` là trạng thái kết thúc, phần giá trị tương lai được đặt bằng 0.

Ví dụ số: `Q(s,a)=0{,}30`, `r=0`, `\gamma=0{,}9`, `\max Q(s',a')=0{,}80` và `\alpha=0{,}5`. Mục tiêu là `0+0{,}9\times0{,}80=0{,}72`; giá trị mới là `0{,}30+0{,}5(0{,}72-0{,}30)=0{,}51`.

Một mô phỏng Python nhỏ: tác nhân xuất phát ở ô 0, cần đi đến ô 3 trên đường thẳng. Mỗi bước thường nhận `-0{,}05`, đi đến đích nhận `+1` và kết thúc lượt:

```python
import random

random.seed(7)
actions = (-1, 1)                # sang trái hoặc phải
q = {(s, a): 0.0 for s in range(3) for a in actions}
alpha, gamma, epsilon = 0.2, 0.9, 0.2

for episode in range(600):
    state = 0
    for step in range(20):
        if random.random() < epsilon:
            action = random.choice(actions)             # thăm dò
        else:
            action = max(actions, key=lambda a: q[state, a])

        next_state = max(0, min(3, state + action))
        terminal = (next_state == 3)
        reward = 1.0 if terminal else -0.05
        future = (
            0.0 if terminal
            else max(q[next_state, a] for a in actions)
        )

        target = reward + gamma * future
        q[state, action] += alpha * (target - q[state, action])
        state = next_state
        if terminal:
            break

# Chạy chính sách đã học, không thăm dò.
state, route = 0, [0]
for _ in range(10):
    action = max(actions, key=lambda a: q[state, a])
    state = max(0, min(3, state + action))
    route.append(state)
    if state == 3:
        break

print(route)  # Thường là [0, 1, 2, 3] với cấu hình này
```

Đoạn mã dùng môi trường đơn giản, thưởng/phạt do người lập trình xác định và bảng Q nhỏ. Trong bài toán lớn, trạng thái có thể là hình ảnh, lịch sử tương tác hoặc cảm biến; bảng Q khi đó trở nên quá lớn, nên nhiều phương pháp dùng mô hình xấp xỉ. Đồng thời, phần thưởng thiết kế sai có thể khiến tác nhân tìm cách đạt điểm cao nhưng làm lệch mục tiêu thực tế (reward hacking).

### 4.4. Đánh giá học tăng cường

Thử chính sách đã học qua nhiều lượt trong các điều kiện phù hợp và theo dõi **tổng phần thưởng**, xác suất đạt mục tiêu, số bước cần thiết, phương sai kết quả và các vi phạm giới hạn an toàn. Cần so sánh với chính sách mốc, đánh giá trên nhiều tình huống chứ không chỉ môi trường huấn luyện. Với các quyết định ảnh hưởng người thật, đánh giá trên mô phỏng hoặc dữ liệu lịch sử có giới hạn riêng; dữ liệu thu được dưới một chính sách cũ không tự động chứng minh một chính sách mới sẽ hoạt động tốt khi triển khai.

## 5. Đặt cùng một vấn đề dưới ba cách học

Giả sử một chương trình muốn hỗ trợ người học ôn tập thuật toán:

| Nhu cầu sản phẩm | Dữ liệu có thể dùng | Cách học phù hợp và đầu ra |
|---|---|---|
Ước lượng khả năng hoàn thành bài kiểm tra tuần tới | Đặc trưng trước kỳ kiểm tra và kết quả các kỳ trước | **Có giám sát:** mô hình dự đoán xác suất hoàn thành |
| Khám phá các kiểu sử dụng nền tảng | Thời lượng, loại bài thường chọn, nhịp ôn tập; không có nhãn nhóm chuẩn | **Không giám sát:** các cụm hành vi để chuyên gia phân tích |
| Chọn bài tập kế tiếp để cải thiện mức độ thành thạo theo thời gian | Trạng thái năng lực ước lượng, bài tập được giao, phản hồi sau học | **Tăng cường:** chính sách lựa chọn bài tập dựa trên phần thưởng dài hạn |

Những bài toán này không thể tráo đổi cho nhau chỉ vì cùng liên quan đến dữ liệu người học. Nếu có nhãn “đúng/sai” cho từng câu, dự đoán câu trả lời đúng là học có giám sát. Nếu hệ thống **chủ động chọn câu hỏi** và kết quả lựa chọn ảnh hưởng đến hiểu biết của người học ở những bước sau, bài toán quyết định liên tiếp có thể cần phương pháp tăng cường. Dù vậy, không nhất thiết phải dùng RL nếu một quy tắc đơn giản hoặc mô hình dự đoán đã giải quyết được yêu cầu.

## 6. Chọn phương pháp từ yêu cầu và dữ liệu

Có thể ra quyết định theo trình tự:

1. **Xác định đầu ra cần có.** Nếu cần dự đoán một giá trị đã được ghi nhận trong lịch sử, hãy xem xét có giám sát. Nếu cần tìm cấu trúc tiềm ẩn, xem xét không giám sát. Nếu cần tối ưu chuỗi lựa chọn tác động đến môi trường, xem xét tăng cường.
2. **Kiểm tra tín hiệu học.** Nhãn có đủ và đáng tin không? Những đặc trưng được phép sử dụng tại thời điểm dự đoán là gì? Với RL, phần thưởng có phản ánh đúng mục tiêu và được quan sát sau hành động không?
3. **Xem xét dữ liệu, chi phí và rủi ro.** Huấn luyện có giám sát có thể cần nhiều nhãn; phân cụm phụ thuộc vào cách biểu diễn khoảng cách; RL thường cần nhiều tương tác hoặc môi trường mô phỏng.
4. **Thiết lập mốc tham chiếu.** So với quy tắc thủ công, dự báo đơn giản, kết quả phân cụm dễ diễn giải hoặc chính sách cố định, kỹ thuật phức tạp có thực sự cải thiện mục tiêu không?
5. **Chọn phép kiểm chứng phù hợp.** Chỉ số có giám sát, kiểm chứng cấu trúc không giám sát và tổng phần thưởng tăng cường đo những điều khác nhau.

Trong thực tế còn có các cách học kết hợp. **Học bán giám sát** dùng một ít dữ liệu có nhãn cùng nhiều dữ liệu chưa gán nhãn. **Học tự giám sát** tạo tín hiệu huấn luyện từ chính dữ liệu (chẳng hạn dự đoán phần bị che của văn bản). Chúng giúp hiểu vì sao ranh giới “có nhãn/không nhãn” trong hệ thống hiện đại không phải lúc nào cũng tuyệt đối; tuy nhiên ba nhóm chính ở trên vẫn là nền tảng để nhận diện dạng phản hồi của bài toán.

## 7. Liên hệ với cấu trúc dữ liệu, độ phức tạp và kiến trúc hệ thống

### 7.1. Biểu diễn thông tin quyết định thuật toán có thể học gì

Máy tính không tự nhìn thấy các khái niệm như “học tập chăm chỉ” hay “mức độ khó” dưới dạng ý nghĩa trừu tượng. Chương trình phải biểu diễn chúng thành số, danh mục, văn bản đã mã hóa, vector hoặc trạng thái. Cách chọn đặc trưng có thể ảnh hưởng đến kết quả nhiều không kém thuật toán:

- Biến thời lượng, số lần thử và tỷ lệ đúng thành các đặc trưng rõ nghĩa; xử lý giá trị thiếu và giá trị bất thường.
- Dùng cùng quy tắc chuẩn hóa khi huấn luyện và dự đoán; không tính tham số chuẩn hóa từ tập kiểm tra rồi đưa ngược vào huấn luyện.
- Khi phân cụm, chọn khoảng cách phù hợp với loại dữ liệu; mã số danh mục không tự nhiên tạo ra quan hệ khoảng cách có ý nghĩa.
- Khi học tăng cường, xác định trạng thái đủ hữu ích để tác nhân dự đoán hậu quả của hành động.

### 7.2. Chi phí tính toán mang tính thuật toán

Gọi `n` là số bản ghi, `d` là số chiều đặc trưng, `k` là số cụm/láng giềng tùy ngữ cảnh và `I` là số vòng lặp:

| Ví dụ thuật toán | Chi phí/giới hạn minh họa |
|---|---|
Tìm k láng giềng bằng cách quét toàn bộ dữ liệu | Tính khoảng cách tốn khoảng `O(nd)` cho mỗi truy vấn; lưu dữ liệu tốn khoảng `O(nd)` |
| k-means thông thường | Một lần lặp gán cụm khoảng `O(nkd)`; `I` lần lặp khoảng `O(Inkd)` |
| Q-learning dạng bảng | Lưu `Q(s,a)` tốn `O(\lvert S\rvert\lvert A\rvert)`; số trạng thái/hành động lớn làm bảng khó sử dụng |

Đây là ví dụ cho cách tư duy về độ phức tạp, không phải một bảng xếp hạng tốc độ ba phương pháp. Chi phí thực tế còn phụ thuộc cấu trúc chỉ mục, số lần tương tác, phần cứng, thuật toán cụ thể và chi phí thu thập dữ liệu.

### 7.3. Mô hình là một phần của hệ thống phần mềm

Trong một sản phẩm thật, thuật toán thường nằm trong luồng:

```text
Ứng dụng / cảm biến
       ↓ sự kiện
Hàng đợi / API / cơ sở dữ liệu
       ↓ trích xuất và kiểm tra dữ liệu
Tiền xử lý → Huấn luyện → Đánh giá → Lưu phiên bản mô hình
                                      ↓
Người dùng ← Ứng dụng ← Dịch vụ suy luận / ra quyết định
                                      ↓
                          Ghi nhận phản hồi và giám sát
```

Hệ điều hành cấp tài nguyên CPU/GPU, bộ nhớ và tiến trình; mạng chuyển dữ liệu và yêu cầu suy luận; cơ sở dữ liệu lưu lịch sử, đặc trưng và phiên bản mô hình; thuật toán biến dữ liệu thành dự đoán hoặc hành động. Nếu thiếu một mắt xích — chẳng hạn độ trễ mạng quá lớn, dữ liệu trễ, sự kiện không đồng nhất hay phiên bản đặc trưng khác nhau giữa huấn luyện và chạy thực tế — mô hình có thể hoạt động kém dù kết quả thử nghiệm ban đầu tốt.

## 8. Những lỗi tư duy thường gặp và cách phòng tránh

| Nhận định dễ nhầm | Cách hiểu chính xác hơn |
|---|---|
“Có nhiều dữ liệu là đủ để học có giám sát.” | Còn cần nhãn mục tiêu, chất lượng nhãn, đặc trưng đúng thời điểm và cách đánh giá phù hợp. |
“Độ chính xác tập huấn luyện cao chứng tỏ mô hình tốt.” | Phải kiểm tra khả năng khái quát trên dữ liệu độc lập và so với mốc tham chiếu. |
“Học không giám sát sẽ tìm ra những nhóm có ý nghĩa đúng.” | Thuật toán tìm cấu trúc theo tiêu chí đã chọn; ý nghĩa nghiệp vụ cần kiểm chứng. |
“Khi không có nhãn, không thể kiểm tra kết quả.” | Vẫn có thể kiểm tra tiêu chí nội tại, độ ổn định và lợi ích khi sử dụng. |
“Phần thưởng là đáp án đúng giống nhãn trong học có giám sát.” | Phần thưởng đánh giá hậu quả hành động; tác động có thể xuất hiện sau nhiều bước. |
“Thưởng cao đồng nghĩa với kết quả tốt cho con người.” | Tác nhân tối ưu phần thưởng được lập trình; phải kiểm tra mục tiêu, giới hạn an toàn và tác dụng ngoài ý muốn. |
“Một mô hình tốt có thể dùng mãi.” | Phân bố dữ liệu, hành vi và hệ thống có thể thay đổi; cần giám sát sai lệch dữ liệu và kết quả. |

Với mọi cách học, dữ liệu thu thập từ người dùng cần được xử lý đúng mục đích, giới hạn quyền truy cập và giảm rủi ro lộ thông tin. Khi mô hình ảnh hưởng đến cơ hội hoặc quyết định quan trọng, nên đánh giá lỗi theo các nhóm/tình huống liên quan, giải thích được cách đo chất lượng và thiết kế khả năng can thiệp của con người.

## 9. Ghi nhớ bản chất

**Học có giám sát** học ánh xạ từ đầu vào đến nhãn đã biết; bài toán chính là **dự đoán và khái quát hóa**. **Học không giám sát** phân tích đầu vào chưa có nhãn mục tiêu; bài toán chính là **khám phá và biểu diễn cấu trúc**. **Học tăng cường** học cách lựa chọn hành động từ phần thưởng qua các tương tác; bài toán chính là **ra quyết định liên tiếp và tối ưu hệ quả dài hạn**.

Khi đứng trước bài toán AI mới, hãy trả lời ba câu hỏi trước khi chọn thư viện hoặc mô hình: **Đầu ra mong muốn là gì? Hệ thống học được từ tín hiệu nào? Kết quả sẽ được kiểm chứng bằng tiêu chí nào?** Từ đó mới lựa chọn biểu diễn dữ liệu, thuật toán, kiến trúc triển khai và mức chi phí tính toán phù hợp.
