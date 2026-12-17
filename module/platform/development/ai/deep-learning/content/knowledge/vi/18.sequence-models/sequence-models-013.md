# Xây dựng gợi ý tuần tự theo phiên bằng RNN hoặc Transformer để dự đoán tương tác tiếp theo

> **Học phần:** **AI_DEEP_LEARNING** — chương **Mạng tuần tự**. Trong hệ thống gợi ý theo phiên (session-based recommendation), thứ tự tương tác cung cấp tín hiệu về ý định hiện tại: một người xem điện thoại, sau đó xem ốp lưng và miếng dán màn hình có thể đang trong một phiên mua sắm cụ thể. Mục tiêu là dùng chuỗi item đã xuất hiện để **xếp hạng item có khả năng được tương tác tiếp theo**. Bài học trình bày cách tạo dữ liệu prefix–target, biểu diễn item bằng embedding, xây dựng bộ dự đoán bằng GRU hoặc Transformer causal, huấn luyện bằng mục tiêu xếp hạng và đánh giá mà không rò rỉ thông tin tương lai.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích session-based recommendation và phân biệt nó với gợi ý dựa trên hồ sơ dài hạn của người dùng.
2. Biến các sự kiện tương tác có timestamp thành phiên và chuỗi item theo đúng thứ tự.
3. Tạo cặp huấn luyện prefix–next-item từ một phiên và chọn chiến lược cắt chuỗi dài.
4. Biểu diễn item bằng embedding và giải thích cách hidden state của GRU hoặc self-attention causal mã hóa ngữ cảnh phiên.
5. Xây dựng mô hình dự đoán item tiếp theo bằng GRU và Transformer encoder có causal mask.
6. Phân biệt full softmax, sampled negatives và pairwise ranking objective.
7. Tính và diễn giải Recall@K, Hit Rate@K, MRR@K và NDCG@K.
8. Thiết kế temporal split, candidate set và quy tắc lọc item để tránh leakage trong đánh giá.
9. Nhận diện cold-start, popularity bias, repeat-item behavior và các giới hạn của offline metrics.
10. So sánh RNN và Transformer theo chất lượng, latency, memory và chi phí huấn luyện trên cùng protocol.

## 2. Bài toán gợi ý tuần tự theo phiên

### 2.1. Sự kiện tương tác và phiên

Một sự kiện tương tác có thể được biểu diễn:

\[
e=(u,i,t,a,c),
\]

trong đó:

- \(u\): người dùng hoặc định danh phiên;
- \(i\): item được xem, nhấp, thêm giỏ hoặc mua;
- \(t\): timestamp;
- \(a\): loại hành động;
- \(c\): ngữ cảnh tùy chọn như thiết bị, nguồn truy cập hoặc vị trí.

Một người dùng có thể tạo nhiều sự kiện theo thời gian. **Session** là một nhóm sự kiện liên tiếp được xem như một lần khám phá hoặc một giai đoạn ý định tương đối ngắn. Có hai cách xác định:

- Dùng session ID do hệ thống nguồn cung cấp nếu định nghĩa của nó đáng tin cậy.
- Tạo phiên bằng quy tắc inactivity gap: bắt đầu phiên mới khi khoảng cách giữa hai sự kiện liên tiếp vượt một ngưỡng.

Ví dụ minh họa: nếu dùng ngưỡng 30 phút, các sự kiện cách nhau 5 phút có thể thuộc cùng phiên; nếu sự kiện kế tiếp cách 2 giờ thì bắt đầu phiên mới. **30 phút chỉ là ví dụ**, không phải ngưỡng phổ quát. Ngưỡng phải phù hợp với domain, nhịp tương tác và mục tiêu sản phẩm.

Khi sắp xếp sự kiện, nên dùng timestamp cùng một khóa phụ ổn định như event ID để xử lý các sự kiện trùng thời điểm. Nếu dữ liệu có event bị ghi muộn hoặc timestamp sai, cần quy định cách sửa và ghi nhận trước khi tạo chuỗi.

### 2.2. Ví dụ một phiên

Giả sử một phiên có các item theo thứ tự:

\[
S=(i_{17},i_{42},i_{08},i_{31}).
\]

Đây là một chuỗi, không phải tập hợp bốn item. Đảo thứ tự có thể làm thay đổi ý định được mô hình suy ra. Mục tiêu dự đoán là item kế tiếp sau phần lịch sử đã quan sát.

Với session-based recommendation thuần túy, mô hình chỉ dùng các tương tác trong phiên hiện tại. Một hệ thống có thể kết hợp thêm lịch sử nhiều phiên hoặc hồ sơ người dùng, nhưng đó là một thiết kế mở rộng; cần ghi rõ phần lịch sử nào có sẵn tại thời điểm dự đoán.

### 2.3. Session-based và sequential recommendation

Hai khái niệm có liên quan nhưng không hoàn toàn đồng nhất:

- **Session-based recommendation:** thường dự đoán tương tác tiếp theo từ chuỗi ngắn trong phiên hiện tại; có thể không cần user ID lâu dài.
- **Sequential recommendation:** dùng lịch sử tương tác có thứ tự của người dùng, có thể trải qua nhiều phiên và khoảng thời gian dài.

Một mô hình có thể kết hợp cả hai: encoder phiên hiện tại xử lý ý định ngắn hạn, còn user embedding hoặc long-term history biểu diễn sở thích dài hạn. Trong bài học này, ví dụ tập trung vào chuỗi item trong một phiên để dự đoán item tiếp theo.

## 3. Tạo dữ liệu prefix–target

### 3.1. Từ phiên thành ví dụ huấn luyện

Với phiên:

\[
S=(i_1,i_2,i_3,i_4),
\]

ta tạo các ví dụ dự đoán bước kế tiếp:

| Prefix đầu vào | Target |
| --- | --- |
| \((i_1)\) | \(i_2\) |
| \((i_1,i_2)\) | \(i_3\) |
| \((i_1,i_2,i_3)\) | \(i_4\) |

Mỗi ví dụ hỏi: “Sau chuỗi item đã quan sát, item nào xuất hiện tiếp theo trong phiên?” Tạo nhiều prefix từ một phiên giúp tận dụng dữ liệu và huấn luyện mô hình ở nhiều độ dài ngữ cảnh.

Có thể chỉ lấy một hoặc một số prefix cho mỗi phiên nếu dữ liệu quá lớn, nhưng quy tắc lấy mẫu phải nhất quán và không dùng target tương lai để tạo feature.

### 3.2. Giữ đúng ranh giới phiên

Không ghép sự kiện cuối của phiên này với sự kiện đầu phiên sau như thể chúng liên tiếp, trừ khi mục tiêu sản phẩm thực sự dự đoán qua ranh giới phiên. Nếu session boundary có ý nghĩa, prefix chỉ được lấy trong một phiên.

Ví dụ phiên A kết thúc bằng item 12 và phiên B bắt đầu bằng item 77. Nếu phiên B là một ý định mới, không nên tự tạo mẫu \(([12],77)\). Nếu hệ thống muốn dùng lịch sử người dùng qua phiên, cần đưa ranh giới phiên hoặc khoảng cách thời gian vào biểu diễn và định nghĩa rõ protocol.

### 3.3. Giới hạn độ dài chuỗi

Chuỗi rất dài làm tăng memory và thời gian tính toán. Có thể đặt max length \(L_{\max}\), giữ lại \(L_{\max}\) tương tác gần nhất:

\[
S'=(i_{\max(1,T-L_{\max}+1)},\ldots,i_T).
\]

Cách cắt này ưu tiên ý định gần đây. Một lựa chọn khác là giữ các tương tác đại diện hoặc dùng long-term profile riêng. Phải chọn dựa trên dữ liệu và kiểm tra xem việc cắt có loại bỏ tín hiệu quan trọng hay không.

### 3.4. Tạo session và prefix bằng Python

Ví dụ dưới đây giả định mỗi event có user, item, timestamp và timestamp đã được parse thành kiểu có thể trừ nhau. Ngưỡng phiên là tham số:

~~~python
from collections import defaultdict


def build_sessions(events, inactivity_seconds=30 * 60):
    by_user = defaultdict(list)

    for event in events:
        by_user[event["user"]].append(event)

    sessions = []
    for user, user_events in by_user.items():
        user_events.sort(
            key=lambda e: (e["timestamp"], e.get("event_id", 0))
        )

        current = []
        previous_time = None

        for event in user_events:
            current_time = event["timestamp"]

            if (
                previous_time is not None
                and (current_time - previous_time).total_seconds()
                    > inactivity_seconds
            ):
                if current:
                    sessions.append(current)
                current = []

            current.append(event["item"])
            previous_time = current_time

        if current:
            sessions.append(current)

    return sessions


def make_prefix_target_examples(sessions, max_length=None):
    examples = []

    for session in sessions:
        if len(session) < 2:
            continue

        for end in range(1, len(session)):
            prefix = session[:end]

            if max_length is not None:
                prefix = prefix[-max_length:]

            target = session[end]
            examples.append((prefix, target))

    return examples
~~~

Hàm này minh họa cách tạo phiên và prefix; trong hệ thống thật cần xử lý event bị trùng, hành động không được tính là tương tác, item đã ngừng bán, timestamp thiếu và session ID nguồn. Nếu item ID là chuỗi, phải ánh xạ sang integer ID bằng một vocabulary được quản lý rõ ràng.

## 4. Chia dữ liệu theo thời gian để tránh leakage

### 4.1. Không random split các prefix một cách tùy tiện

Các prefix từ cùng một phiên chồng lắp mạnh. Ví dụ \((i_1)\to i_2\) và \((i_1,i_2)\to i_3\) dùng chung lịch sử. Nếu random split từng prefix, các mẫu gần như giống nhau có thể xuất hiện ở train và test, làm kết quả lạc quan.

Một quy trình phù hợp:

1. Sắp xếp session theo thời gian.
2. Chia session hoặc các giai đoạn thời gian thành train, validation và test.
3. Tạo prefix–target bên trong từng split.
4. Chỉ dùng dữ liệu train để fit preprocessing, vocabulary học được và tham số thống kê.
5. Định nghĩa rõ lịch sử nào được phép dùng làm context khi đánh giá.

Nếu mục tiêu là dự đoán tương tác tương lai của người dùng hiện có, có thể dùng các session sớm làm train, session sau làm validation/test. Nếu mục tiêu là tổng quát hóa sang người dùng mới, cần split theo user. Hai giao thức trả lời hai câu hỏi khác nhau.

### 4.2. Một giao thức temporal split minh họa

| Split | Session theo thời gian | Vai trò |
| --- | --- | --- |
| Train | Các phiên trước cutoff 1 | Học item embedding và sequence encoder |
| Validation | Các phiên trong khoảng sau cutoff 1 đến cutoff 2 | Chọn kiến trúc, hyperparameter và threshold |
| Test | Các phiên sau cutoff 2 | Đánh giá cuối sau khi đã chốt mô hình |

Trong đánh giá session-based, test session thường được xem như một phiên mới: mô hình nhận prefix của phiên test và xếp hạng item kế tiếp. Nếu sản phẩm cho phép dùng lịch sử người dùng trước đó, có thể bổ sung nó vào context, nhưng chỉ dùng các sự kiện có timestamp trước target.

### 4.3. Item chưa xuất hiện trong train

Nếu item chỉ xuất hiện ở validation/test, embedding ID học từ đầu không có đủ tín hiệu để biểu diễn item đó. Đây là **item cold-start**.

Các cách xử lý:
- Báo riêng metric warm-item và cold-item.
- Dùng metadata/content encoder để tạo embedding cho item mới.
- Xây dựng fallback như popular/trending hoặc category-based recommendation.
- Xác định candidate catalog tại thời điểm đánh giá, tránh xếp hạng item chưa tồn tại hoặc chưa khả dụng.

Không nên âm thầm loại mọi item cold-start khỏi test nếu sản phẩm cần xử lý item mới. Candidate filtering và báo cáo coverage phải phản ánh use case.

## 5. Biểu diễn item và ngữ cảnh phiên

### 5.1. Item embedding

Mỗi item ID \(i\) được ánh xạ thành vector:

\[
e_i=E[i],\qquad E\in\mathbb R^{(N+1)\times d},
\]

trong đó \(N\) là số item trong vocabulary và \(d\) là embedding dimension. ID 0 thường dành cho padding; item thật được ánh xạ từ 1 đến N.

Embedding cho phép mô hình học quan hệ phân bố giữa item. Các item thường xuất hiện trong ngữ cảnh tương tự có thể có vector gần nhau, nhưng khoảng cách embedding không tự động là một giải thích nhân quả hay thuộc tính sản phẩm.

### 5.2. Feature bổ sung

Ngoài item ID, input có thể chứa:

- loại hành động: view, click, add-to-cart, purchase;
- khoảng cách thời gian giữa các sự kiện;
- vị trí item trong phiên;
- category/brand hoặc metadata;
- thiết bị, nguồn truy cập hoặc ngữ cảnh phiên.

Nếu các hành động có mức ý nghĩa khác nhau, có thể dùng action embedding hoặc trọng số loss. Cần cẩn thận với feature chỉ được biết sau tương tác; không đưa thông tin tương lai vào prefix.

### 5.3. Thời gian giữa các tương tác

Hai phiên có cùng thứ tự item nhưng khoảng cách thời gian khác nhau có thể mang ý nghĩa khác. Ví dụ người dùng nhấp liên tục trong vài giây khác với quay lại sau nhiều giờ. Có thể biểu diễn delta-time:

\[
\Delta t_k=t_k-t_{k-1}.
\]

Thường cần biến đổi như log-scale hoặc bucket hóa để xử lý phân phối lệch. Việc thêm time-gap chỉ hữu ích nếu timestamp đủ tin cậy và khoảng cách thực sự liên quan đến nhiệm vụ.

## 6. Mô hình GRU cho dự đoán item tiếp theo

### 6.1. Cách hoạt động

GRU đọc embedding của các item theo thứ tự:

\[
e_{i_1},e_{i_2},\ldots,e_{i_T}.
\]

Tại mỗi bước, hidden state cập nhật:

\[
h_t=\operatorname{GRU}(e_{i_t},h_{t-1}).
\]

Trạng thái cuối \(h_T\) là biểu diễn của prefix. Mô hình chấm điểm item ứng viên bằng phép tương đồng với embedding item:

\[
s(i\mid S)=h_T^\top e_i+b_i.
\]

Item có score cao được xếp hạng trước. Bias \(b_i\) có thể giúp mô hình học độ phổ biến riêng của item; cần theo dõi để tránh mô hình chỉ học popularity.

### 6.2. Ưu điểm và giới hạn

- GRU xử lý tuần tự và cập nhật hidden state theo từng tương tác.
- Có thể dùng hidden state để tiếp tục xử lý stream khi hệ thống giữ được trạng thái phiên.
- Chi phí mỗi bước tương đối gọn so với một số mô hình attention.
- Chuỗi dài có thể khó lưu mọi phụ thuộc xa; thông tin phải được nén vào hidden state.
- Training qua chuỗi có phụ thuộc tuần tự, nên mức song song theo timestep hạn chế hơn Transformer.

GRU là baseline mạnh và gọn cho nhiều bài toán session-based, nhưng hiệu quả phải được kiểm chứng trên dữ liệu và thiết bị đích.

### 6.3. Ví dụ PyTorch: GRU next-item scorer

Ví dụ dùng full softmax trên toàn bộ vocabulary item. Item 0 là padding và không được xem là target/candidate hợp lệ.

~~~python
import torch
from torch import nn
import torch.nn.functional as F
from torch.nn.utils.rnn import pack_padded_sequence


class GRUNextItem(nn.Module):
    def __init__(self, num_items, embedding_dim=64, hidden_size=128):
        super().__init__()
        self.item_embedding = nn.Embedding(
            num_items + 1,
            embedding_dim,
            padding_idx=0,
        )
        self.gru = nn.GRU(
            input_size=embedding_dim,
            hidden_size=hidden_size,
            batch_first=True,
        )
        self.output_projection = nn.Linear(
            hidden_size, embedding_dim, bias=False
        )
        self.item_bias = nn.Parameter(torch.zeros(num_items + 1))

    def forward(self, item_ids, lengths):
        # item_ids: [B, T], right-padded with 0
        embedded = self.item_embedding(item_ids)

        packed = pack_padded_sequence(
            embedded,
            lengths.cpu(),
            batch_first=True,
            enforce_sorted=False,
        )
        _, h_n = self.gru(packed)

        session_state = self.output_projection(h_n[-1])
        logits = F.linear(
            session_state,
            self.item_embedding.weight,
            self.item_bias,
        )
        logits[:, 0] = torch.finfo(logits.dtype).min
        return logits


# Ví dụ batch: 3 phiên, độ dài thật 4, 2 và 3.
item_ids = torch.tensor([
    [4, 8, 2, 9],
    [3, 7, 0, 0],
    [5, 6, 1, 0],
], dtype=torch.long)

lengths = torch.tensor([4, 2, 3], dtype=torch.long)
targets = torch.tensor([10, 11, 12], dtype=torch.long)

model = GRUNextItem(num_items=100)
logits = model(item_ids, lengths)

assert logits.shape == (3, 101)
loss = F.cross_entropy(logits, targets)
~~~

Trong ví dụ, item IDs 1–100 là item thật, 0 là padding. Output có 101 cột; cột 0 được gán score rất nhỏ. Target phải nằm trong vocabulary và lớn hơn 0. Khi vocabulary lớn, full softmax tốn chi phí theo số item; các phương pháp sampling được trình bày ở mục 9.

### 6.4. Xử lý chuỗi có độ dài biến thiên

Batch được right-pad về cùng chiều T và đi kèm lengths. Packed sequence giúp GRU không cập nhật hidden state trên các bước padding. Nếu bỏ packing và lấy hidden state cuối của tensor padded, trạng thái có thể phản ánh padding thay vì tương tác cuối thật.

Nếu chỉ xử lý một phiên mỗi lần ở inference, có thể truyền chuỗi không padding; với batch, lengths phải khớp chính xác số tương tác hợp lệ.

## 7. Transformer causal cho dự đoán item tiếp theo

### 7.1. Self-attention trên chuỗi item

Transformer biến mỗi item ID thành embedding, cộng positional embedding rồi áp dụng self-attention. Với query tại vị trí \(t\), attention có dạng:

\[
\operatorname{Attention}(Q,K,V)
=\operatorname{softmax}
\left(\frac{QK^\top}{\sqrt{d_k}}+M\right)V.
\]

Ma trận mask \(M\) chặn các vị trí tương lai. Vì thế biểu diễn ở vị trí \(t\) chỉ phụ thuộc item từ 1 đến \(t\), không nhìn thấy \(i_{t+1}\) hoặc các item sau đó.

### 7.2. Vì sao cần causal mask?

Nếu mô hình dùng self-attention hai chiều không mask trên toàn chuỗi, biểu diễn tại vị trí đầu có thể nhìn thấy các item ở phía sau. Khi huấn luyện dự đoán next-item, điều đó làm lộ target hoặc tương tác tương lai.

Causal mask tạo điều kiện:

\[
h_t=f(i_1,\ldots,i_t).
\]

Với dự đoán sau prefix, có thể lấy hidden output tại vị trí cuối hợp lệ và dùng nó để chấm điểm catalog.

### 7.3. Positional embedding

Self-attention không tự mã hóa thứ tự chuỗi. Cần thêm positional embedding hoặc một cơ chế position-aware khác:

\[
z_t=e_{i_t}+p_t.
\]

Nếu không có tín hiệu vị trí, self-attention chuẩn không phân biệt đầy đủ các hoán vị của cùng tập embedding. Trong gợi ý tuần tự, thứ tự click/view thường quan trọng nên positional representation là thành phần thiết yếu.

### 7.4. Ví dụ PyTorch: Transformer causal scorer

Ví dụ sau dùng TransformerEncoder với causal mask và padding mask. Boolean mask có giá trị True tại vị trí bị chặn trong API PyTorch này.

~~~python
import torch
from torch import nn
import torch.nn.functional as F


class TransformerNextItem(nn.Module):
    def __init__(
        self,
        num_items,
        max_length=50,
        d_model=64,
        nhead=4,
        num_layers=2,
        dropout=0.1,
    ):
        super().__init__()
        if d_model % nhead != 0:
            raise ValueError("d_model must be divisible by nhead")

        self.item_embedding = nn.Embedding(
            num_items + 1,
            d_model,
            padding_idx=0,
        )
        self.position_embedding = nn.Embedding(max_length, d_model)

        layer = nn.TransformerEncoderLayer(
            d_model=d_model,
            nhead=nhead,
            dim_feedforward=4 * d_model,
            dropout=dropout,
            batch_first=True,
            norm_first=True,
        )
        self.encoder = nn.TransformerEncoder(
            layer,
            num_layers=num_layers,
        )
        self.item_bias = nn.Parameter(torch.zeros(num_items + 1))

    def forward(self, item_ids, lengths):
        batch_size, seq_len = item_ids.shape
        if seq_len > self.position_embedding.num_embeddings:
            raise ValueError("sequence exceeds max_length")

        positions = torch.arange(
            seq_len, device=item_ids.device
        ).unsqueeze(0).expand(batch_size, -1)

        x = (
            self.item_embedding(item_ids)
            + self.position_embedding(positions)
        )

        # True chặn attention tới vị trí tương lai.
        causal_mask = torch.triu(
            torch.ones(
                seq_len, seq_len,
                dtype=torch.bool,
                device=item_ids.device,
            ),
            diagonal=1,
        )

        # True đánh dấu key là padding và phải bị bỏ qua.
        padding_mask = item_ids.eq(0)

        encoded = self.encoder(
            x,
            mask=causal_mask,
            src_key_padding_mask=padding_mask,
        )

        last_positions = lengths.to(item_ids.device) - 1
        batch_indices = torch.arange(
            batch_size, device=item_ids.device
        )
        session_state = encoded[batch_indices, last_positions]

        logits = F.linear(
            session_state,
            self.item_embedding.weight,
            self.item_bias,
        )
        logits[:, 0] = torch.finfo(logits.dtype).min
        return logits


model = TransformerNextItem(
    num_items=100,
    max_length=50,
    d_model=64,
    nhead=4,
    num_layers=2,
)

logits = model(item_ids, lengths)
assert logits.shape == (3, 101)
loss = F.cross_entropy(logits, targets)
~~~

Ở đây input được right-pad, lengths là số item thật và mọi chuỗi phải có độ dài lớn hơn 0. Causal mask chặn tương lai; padding mask ngăn attention dùng vị trí pad làm key/value. Mô hình lấy output ở vị trí length−1 của mỗi chuỗi. Khi thay đổi cách padding, phải kiểm tra lại cách xác định vị trí cuối hợp lệ.

### 7.5. Ưu điểm và giới hạn

- Attention cho phép một vị trí kết hợp trực tiếp thông tin từ nhiều vị trí trước đó.
- Các timestep có thể được xử lý song song trong training, khác với recurrence tuần tự của GRU.
- Causal mask bảo đảm mô hình không dùng item tương lai.
- Self-attention chuẩn có chi phí attention tăng xấp xỉ theo \(T^2\) về độ dài chuỗi.
- Positional embedding và mask phải được triển khai đúng.
- Với chuỗi ngắn, Transformer có thể không đáng chi phí so với GRU; với chuỗi dài, cần cân nhắc memory và attention implementation.

Không có kết luận Transformer luôn tốt hơn GRU. Cần so trên cùng dữ liệu, candidate set, ngân sách tuning và phần cứng.

## 8. Mục tiêu huấn luyện next-item

### 8.1. Full softmax cross-entropy

Với catalog có \(N\) item, mô hình tạo logits:

\[
s(S)\in\mathbb R^N.
\]

Xác suất item kế tiếp:

\[
p(i\mid S)=
\frac{\exp(s_i)}
{\sum_{j\in\mathcal I}\exp(s_j)}.
\]

Với target \(i^+\), loss:

\[
L_{\mathrm{CE}}=-\log p(i^+\mid S).
\]

Ưu điểm là tối ưu trực tiếp phân phối trên toàn catalog, dễ triển khai khi N vừa phải. Nhược điểm là mỗi bước cần chấm điểm tất cả item, tốn memory và compute khi catalog rất lớn.

Padding ID và item không hợp lệ phải được mask khỏi logits. Nếu item không khả dụng tại thời điểm dự đoán, cần lọc theo catalog snapshot hoặc availability rule của sản phẩm.

### 8.2. Negative sampling

Khi catalog lớn, có thể chỉ so target dương với một tập item âm được lấy mẫu. Một cách đơn giản tạo score dương \(s^+\) và score âm \(s^-_j\), rồi dùng logistic loss:

\[
L=-\log\sigma(s^+)
-\sum_{j=1}^{K}\log\sigma(-s^-_j).
\]

Cần xác định phân phối lấy mẫu: uniform, popularity-based hoặc theo nhóm item. Phân phối negative ảnh hưởng bài toán mà mô hình học. Sampled loss không nhất thiết là ước lượng không chệch của full-softmax loss nếu không hiệu chỉnh theo sampling probability.

### 8.3. Pairwise ranking và BPR

Bayesian Personalized Ranking (BPR) tối ưu việc item dương được xếp cao hơn item âm:

\[
L_{\mathrm{BPR}}
=-\log\sigma(s(S,i^+)-s(S,i^-)).
\]

BPR phù hợp với mục tiêu thứ tự tương đối. Cần lấy negative hợp lý; item âm được lấy ngẫu nhiên có thể quá dễ và không giúp mô hình phân biệt các ứng viên cạnh tranh. Hard negative có thể hữu ích nhưng phải tránh chọn nhầm một item thực ra là positive chưa được quan sát.

### 8.4. In-batch negatives

Trong một batch, target của các mẫu khác có thể được dùng làm negative cho mẫu hiện tại. Cách này tận dụng phép nhân ma trận để tính score hiệu quả. Tuy nhiên:
- hai mẫu có thể có cùng target item;
- một item là positive của người dùng/phiên khác có thể cũng là item phù hợp với mẫu hiện tại;
- duplicate và false negatives có thể làm sai gradient.

Cần mask positive trùng, xử lý duplicate và xác định rõ semantics của candidate. Không mặc định mọi target khác trong batch đều là negative hợp lệ.

## 9. Đánh giá bằng ranking metrics

Next-item recommendation thường là bài toán xếp hạng, vì hệ thống hiển thị top-K item chứ không chỉ dự đoán một nhãn duy nhất.

### 9.1. Hit Rate@K và Recall@K

Với một target duy nhất cho mỗi phiên, Hit Rate@K bằng 1 nếu target nằm trong top K, ngược lại bằng 0:

\[
HR@K=\frac{1}{M}\sum_{m=1}^{M}
\mathbb{1}[\operatorname{rank}_m\le K].
\]

Trong trường hợp mỗi ví dụ chỉ có một positive, Recall@K có cùng giá trị với Hit Rate@K. Nếu có nhiều relevant items, Recall@K là tỷ lệ relevant items xuất hiện trong top K.

### 9.2. Mean Reciprocal Rank

Với rank \(r_m\) của target:

\[
MRR@K=
\frac{1}{M}\sum_{m=1}^{M}
\begin{cases}
1/r_m,&r_m\le K\\
0,&r_m>K.
\end{cases}
\]

MRR thưởng mạnh cho target được xếp ở vị trí đầu. Nếu target đứng thứ 1 thì reciprocal rank là 1; đứng thứ 5 thì là 0,2.

### 9.3. NDCG@K

Với một positive duy nhất, discount gain tại rank r có thể viết:

\[
DCG@K=
\begin{cases}
1/\log_2(r+1),&r\le K\\
0,&r>K.
\end{cases}
\]

Với nhiều mức relevance, DCG cộng gain đã chiết khấu theo vị trí và chia cho ideal DCG để chuẩn hóa. NDCG đánh giá chất lượng thứ tự trong top K.

### 9.4. Candidate set quyết định ý nghĩa metric

Có hai thiết lập phổ biến:

- **Full ranking:** xếp target với toàn bộ item khả dụng trong catalog tại thời điểm dự đoán.
- **Sampled ranking:** xếp target cùng một tập negative được lấy mẫu.

Metric trên sampled candidates thường dễ đạt cao hơn và phụ thuộc số lượng/cách lấy negative. Vì vậy không so trực tiếp Recall@K sampled giữa hai nghiên cứu nếu candidate protocol khác nhau.

Báo cáo phải nêu:
- số candidate và cách lấy negative;
- có lọc item đã xem hay không;
- item không còn khả dụng có bị loại không;
- target có chắc chắn nằm trong candidate set không;
- metric được macro-average theo phiên, theo người dùng hay theo sự kiện.

### 9.5. Quy tắc lọc item đã tương tác

Trong một số sản phẩm, item đã mua không cần gợi ý lại; trong sản phẩm khác, item đã xem vẫn có thể được gợi ý vì người dùng có thể quay lại hoặc mua sau. Với session-based recommendation, item lặp lại trong cùng phiên cũng có thể hợp lệ.

Do đó, không tự động loại toàn bộ item đã thấy. Quy tắc seen-item filtering phải phản ánh hành vi sản phẩm và được áp dụng nhất quán trong validation, test và serving.

## 10. Hàm đánh giá top-K đơn giản

Ví dụ sau nhận scores [B, N], target [B] và tính HR, MRR cho một positive trên mỗi phiên. Giả định target đã nằm trong candidate catalog và item padding đã bị mask.

~~~python
import torch


@torch.no_grad()
def ranking_metrics(scores, targets, k=10):
    # scores: [B, N], targets: [B]
    topk = scores.topk(k, dim=1).indices
    matches = topk.eq(targets.unsqueeze(1))

    hit = matches.any(dim=1).float()

    # Rank bắt đầu từ 1; giá trị 0 nếu target không nằm top-k.
    positions = torch.arange(
        1, k + 1, device=scores.device
    ).unsqueeze(0).expand_as(matches)

    reciprocal_rank = torch.where(
        matches,
        1.0 / positions.float(),
        torch.zeros_like(positions, dtype=torch.float32),
    ).sum(dim=1)

    return {
        "hit_rate_at_k": hit.mean().item(),
        "mrr_at_k": reciprocal_rank.mean().item(),
    }
~~~

Với catalog rất lớn, không nhất thiết materialize toàn bộ score matrix cho mọi phiên; có thể dùng retrieval stage để lấy candidate rồi rerank. Khi đó phải đánh giá cả candidate generation và ranking stage, vì target không được retrieve thì reranker không thể đưa target vào top K.

## 11. So sánh GRU và Transformer trong session recommendation

| Tiêu chí | GRU | Transformer causal |
| --- | --- | --- |
| Biểu diễn ngữ cảnh | Hidden state tích lũy tuần tự | Self-attention trên các vị trí trước |
| Thông tin dài hạn | Nén vào hidden state | Truy cập trực tiếp nhiều vị trí trong context window |
| Parallel training theo timestep | Hạn chế do recurrence | Có thể song song các vị trí trong một layer |
| Chi phí theo độ dài | Gần tuyến tính theo T cho cell | Attention chuẩn có thành phần bậc hai theo T |
| Streaming | Có thể cập nhật hidden state từng event | Cần cơ chế cache/thiết kế incremental để tránh tính lại prefix |
| Padding | Packed sequence hoặc mask | Padding mask và causal mask |
| Chuỗi ngắn | Baseline gọn, thường dễ triển khai | Có thể overhead cao hơn |
| Chuỗi dài | Nút thắt hidden state và BPTT | Memory/compute attention tăng, cần giới hạn context |
| Cần kiểm soát leakage | Đọc một chiều tự nhiên | Phải dùng causal mask đúng |

### 11.1. So sánh công bằng

Một benchmark hợp lệ cần giữ ổn định:
- cùng temporal split và cùng tập phiên;
- cùng vocabulary/candidate catalog;
- cùng prefix truncation và feature;
- cùng negative sampling hoặc full-softmax objective;
- cùng ngân sách hyperparameter search;
- cùng số seed và protocol early stopping;
- cùng metric, K và candidate filtering;
- cùng thiết bị/runtime khi đo latency/memory.

Nếu GRU được train trên prefix ngắn còn Transformer dùng context dài hơn, kết quả không chỉ phản ánh khác biệt kiến trúc. Phải báo context length và compute budget.

### 11.2. Ablation nên thực hiện

Có thể thay đổi từng yếu tố:
- GRU hidden size hoặc số layer;
- Transformer d_model, số head, số layer và max length;
- có/không time-gap embedding;
- item embedding dimension;
- prefix truncation;
- full softmax so với sampled objective;
- item popularity bias;
- context chỉ trong phiên so với lịch sử nhiều phiên.

Ghi cả quality, training time, inference latency, peak memory và artifact size. Một model tăng Recall@20 nhưng chậm gấp ba lần có thể không phù hợp SLA.

## 12. Các vấn đề thực tế của hệ thống gợi ý

### 12.1. Popularity bias

Item phổ biến có nhiều tương tác và thường dễ dự đoán. Mô hình có thể đạt metric tổng thể tốt bằng cách ưu tiên item phổ biến nhưng bỏ qua item ngách hoặc sở thích mới.

Nên kiểm tra:
- metric theo popularity bucket;
- coverage số item được đề xuất;
- phân phối category/brand;
- novelty/diversity nếu sản phẩm coi trọng;
- chất lượng theo nhóm người dùng và nhóm item.

### 12.2. Repeat interactions và duplicate events

Một item có thể được xem nhiều lần trong một phiên. Có thể giữ lần lặp nếu nó phản ánh hành vi thật, hoặc gộp theo quy tắc domain. Không được deduplicate tùy tiện vì lặp lại có thể là tín hiệu quan tâm.

Event tracking có thể gửi trùng do retry. Cần phân biệt repeat behavior thật với duplicate event kỹ thuật bằng event ID, source và timestamp.

### 12.3. Feedback loop và exposure bias

Log tương tác chỉ quan sát item đã được hiển thị hoặc người dùng có cơ hội nhìn thấy. Item không được đề xuất có thể không có click không phải vì người dùng không thích, mà vì họ chưa từng thấy item đó.

Offline training trên click logs có thể học lại chính sách hiển thị cũ. Các biện pháp cần cân nhắc:
- log exposure/impression và vị trí hiển thị;
- dùng propensity hoặc debiasing method khi có cơ sở;
- đánh giá theo nhóm item và nguồn traffic;
- thử nghiệm online có kiểm soát;
- giám sát diversity, coverage và các guardrail sản phẩm.

### 12.4. Cold-start và fallback

Với item mới hoặc phiên chỉ có một tương tác, sequence encoder có thể thiếu ngữ cảnh. Fallback có thể dùng:
- item phổ biến trong category;
- nội dung/metadata similarity;
- contextual recommendation;
- trending trong thời gian gần;
- rule-based candidate generation.

Nên đo coverage và metric riêng cho phiên ngắn, item mới và user mới. Một mô hình tốt trên phiên dài có thể kém ở phiên chỉ có một click.

### 12.5. Availability và thời điểm dự đoán

Candidate catalog phải phản ánh item có thể mua/xem tại thời điểm dự đoán. Nếu item hết hàng hoặc chưa được phát hành, không nên được tính như lựa chọn hợp lệ trong serving. Trong đánh giá lịch sử, cần dùng snapshot availability theo thời gian; dùng trạng thái hiện tại để lọc một target quá khứ có thể làm thay đổi candidate set sai lệch.

## 13. Triển khai serving theo phiên

Một service session-based có thể duy trì:

~~~text
Session ID
   |
   +--> danh sách item gần nhất
   +--> timestamp / action / context
   |
   v
Sequence encoder
   |
   v
Session representation
   |
   v
Candidate retrieval
   |
   v
Scoring / ranking
   |
   v
Top-K recommendations
~~~

### 13.1. Cập nhật trạng thái phiên

Khi có event mới:
1. Kiểm tra event hợp lệ và chống duplicate.
2. Xác định event thuộc phiên hiện tại hay bắt đầu phiên mới.
3. Cập nhật chuỗi, giới hạn max length.
4. Tạo representation hoặc cập nhật hidden state.
5. Sinh candidate và xếp hạng.
6. Lưu phiên theo TTL và chính sách bảo mật phù hợp.

Với GRU có thể lưu hidden state để cập nhật incremental nếu event đến tuần tự và trạng thái tương ứng đúng model version. Khi model được cập nhật, hidden state cũ có thể không tương thích; cần reset hoặc tái tạo từ lịch sử theo chính sách rollout.

Với Transformer, có thể dùng KV cache trong một decoder/incremental implementation, nhưng ví dụ TransformerEncoder ở mục 7 tính lại cả prefix khi forward. Không nên giả định code minh họa đã tối ưu streaming.

### 13.2. Candidate generation và reranking

Với catalog hàng triệu item, chấm điểm tất cả item bằng full softmax ở serving có thể quá tốn kém. Hệ thống thường tách:
- **Candidate generation/retrieval:** tìm một tập nhỏ item có khả năng phù hợp.
- **Ranking:** dùng session representation và feature phong phú để xếp hạng candidate.
- **Post-filtering:** áp dụng availability, policy và business constraints.

Offline ranking metric trên full catalog và metric trên candidate set sau retrieval trả lời hai câu hỏi khác nhau. Cần đo Recall của retrieval riêng để biết target có được đưa vào tập ứng viên hay không.

## 14. Quy trình thực nghiệm từ dữ liệu đến mô hình

1. **Xác định event schema:** user/session, item, timestamp, action và event ID.
2. **Làm sạch log:** xử lý duplicate, timestamp lỗi, bot/traffic không hợp lệ và item mapping.
3. **Tạo session:** dùng session ID nguồn hoặc inactivity gap đã chọn qua phân tích dữ liệu.
4. **Chia temporal splits:** giữ thứ tự thời gian và ranh giới phiên.
5. **Tạo prefix–target:** chỉ tạo từ lịch sử trước target; truncate theo max length.
6. **Fit vocabulary và feature transform:** thống nhất padding ID, OOV và cold-start policy.
7. **Chọn baseline:** popularity/recently popular và GRU đơn giản.
8. **Huấn luyện:** full softmax hoặc sampled objective, theo dõi validation ranking metrics.
9. **Tuning:** so GRU và Transformer causal với ngân sách tương đương.
10. **Đánh giá:** Recall/HR@K, MRR@K, NDCG@K, coverage, nhóm popularity và cold-start.
11. **Benchmark:** latency p50/p95, throughput, peak memory và candidate scoring cost.
12. **Chốt model:** khóa cấu hình trên validation rồi đánh giá test một lần theo protocol.
13. **Online evaluation:** A/B test hoặc interleaving nếu phù hợp, theo dõi CTR/conversion cùng guardrails.

### 14.1. Baseline popularity

Một baseline đơn giản xếp item theo số lần tương tác trong train hoặc theo popularity gần đây. Baseline này không dùng thứ tự phiên, nhưng cần có để biết sequence model có thực sự tận dụng tín hiệu tuần tự hay chỉ học popularity.

Có thể bổ sung:
- most recent item co-occurrence;
- item-to-item transition count;
- popularity theo category hoặc context.

Nếu GRU/Transformer không vượt baseline đơn giản, cần kiểm tra dữ liệu, split, target definition và candidate protocol trước khi tăng độ phức tạp.

## 15. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Random split từng prefix | Prefix gần trùng xuất hiện ở train và test | Split session/time trước khi tạo prefix |
| Ghép qua session boundary | Mô hình học transition không thuộc cùng ý định | Giữ ranh giới phiên hoặc định nghĩa cross-session rõ |
| Sắp xếp event không ổn định | Thứ tự target thay đổi giữa các lần chạy | Sort theo timestamp và khóa phụ ổn định |
| Dùng event tương lai làm feature | Leakage và metric lạc quan | Chỉ dùng feature sẵn có tại prediction time |
| Không có positional embedding cho Transformer | Self-attention không biết thứ tự đầy đủ | Thêm positional/relative position mechanism |
| Quên causal mask | Hidden state có thể nhìn thấy item tương lai | Dùng mask và kiểm tra bằng test leakage |
| Không mask padding ID | Item 0 có thể được xếp hạng hoặc thành target | Mask logits và loại target pad |
| Lấy hidden state cuối trên padded GRU | Trạng thái cuối bị ảnh hưởng bởi padding | Packed sequence hoặc gather đúng length |
| Negative sampling không rõ phân phối | Training objective lệch candidate distribution | Ghi sampler và hiệu chỉnh nếu cần |
| In-batch positives bị coi là negatives | False negative làm gradient sai | Mask duplicate/known positives |
| Chỉ báo sampled Recall@K | Khó so sánh giữa candidate sets | Công bố candidate protocol, thêm full ranking nếu khả thi |
| Loại mọi item đã thấy | Có thể loại item hợp lệ được mua lại | Dùng seen-item rule theo sản phẩm |
| Không đo cold-start | Bỏ qua nhóm item mới | Báo warm/cold metrics và coverage |
| Chỉ đo accuracy | Không phản ánh thứ tự top-K | Dùng ranking metrics |
| Không đo retrieval recall | Reranker bị đánh giá thấp hoặc hiểu sai | Đánh giá candidate generation riêng |
| Chỉ tối ưu CTR | Có thể tạo popularity/feedback loop | Theo dõi diversity, coverage và guardrails |

## 16. Bài tập và tự đối chiếu

### 16.1. Đề bài

1. Một phiên có chuỗi item [A, B, C, D]. Liệt kê các cặp prefix–target có thể tạo bằng next-item training.
2. Vì sao random split các prefix sau khi tạo mẫu có thể làm metric test lạc quan?
3. Một người dùng có các event tại 09:00, 09:10, 10:00 và 13:30. Với inactivity gap 30 phút, có bao nhiêu phiên? Nêu giả định về dấu mốc đúng 30 phút.
4. Với item vocabulary có 500 item thật và padding ID 0, embedding matrix cần bao nhiêu hàng nếu ID thật từ 1 đến 500?
5. Vì sao GRU cần packed sequence khi batch chứa các prefix dài ngắn khác nhau?
6. Transformer dùng self-attention hai chiều trên prefix trong khi target là item kế tiếp. Có leakage không? Khi nào causal mask bắt buộc?
7. Nếu một batch có targets [7, 7, 12], vì sao dùng mọi target khác làm in-batch negative có thể sai?
8. Một target có rank 4. Tính Hit Rate@5 cho ví dụ đó và reciprocal rank.
9. Hai mô hình có Recall@10 lần lượt 0,35 và 0,38, nhưng một mô hình dùng 100 negative sampled còn mô hình kia dùng full catalog. Có thể kết luận mô hình thứ hai tốt hơn không?
10. Vì sao cần báo riêng warm-item và cold-item performance?
11. GRU đạt chất lượng cao hơn một chút nhưng p95 latency gấp đôi Transformer nhỏ. Cần thêm thông tin nào trước khi chọn?
12. Một hệ thống loại tất cả item đã click khỏi candidate. Vì sao quy tắc này có thể không phù hợp với mọi sản phẩm?

### 16.2. Tự đối chiếu

1. \(([A],B)\), \(([A,B],C)\), \(([A,B,C],D)\).
2. Các prefix chồng lắp từ cùng một phiên có thể bị chia sang nhiều split; train nhìn thấy phần lớn lịch sử của mẫu test, làm rò rỉ cấu trúc và tương tác gần nhau.
3. 09:00–09:10 là một phiên; 10:00 bắt đầu phiên mới vì cách 50 phút; 13:30 là phiên mới vì cách 3 giờ 30 phút. Tổng cộng 3 phiên. Nếu khoảng cách đúng 30 phút, cần quy định dùng dấu lớn hơn hay lớn hơn/bằng; ví dụ code dùng lớn hơn.
4. 501 hàng: hàng 0 dành padding và 500 hàng cho item ID 1–500.
5. Nếu không pack, GRU tiếp tục cập nhật trên bước pad; hidden state cuối có thể không còn là trạng thái ở tương tác thật cuối cùng.
6. Nếu toàn bộ input chỉ là prefix đã quan sát và target nằm sau prefix, self-attention hai chiều trong prefix không làm lộ target. Causal mask bắt buộc khi training dự đoán next-item tại từng vị trí trong cùng chuỗi, hoặc khi cần biểu diễn tại mỗi timestep chỉ dùng quá khứ. Causal mask cũng là lựa chọn an toàn cho decoder tự hồi quy.
7. Target 7 là positive của hai mẫu; với một mẫu, 7 không thể bị xem là negative chỉ vì nó là target của mẫu khác. Cần mask duplicate/positive theo semantics.
8. Hit Rate@5 = 1 vì rank 4 nằm trong top 5. Reciprocal rank = \(1/4=0,25\).
9. Không. Candidate set khác nhau làm metric không cùng protocol; full catalog thường khó hơn sampled set. Cần đánh giá trên cùng candidate policy.
10. Item mới không có embedding học từ train; metric tổng có thể che việc mô hình thất bại với cold-start. Cần báo coverage và metric riêng.
11. Cần biết SLA p95/p99, throughput, memory, candidate set, thiết bị/runtime, độ chênh quality và độ ổn định nhiều seed. Chọn theo hard constraints và Pareto tradeoff.
12. Một số sản phẩm cho phép mua lại, xem lại hoặc tương tác lặp. Loại tất cả item đã click có thể bỏ mất lựa chọn hợp lệ; filtering phải theo business rule và protocol đánh giá.

## 17. Checklist xây dựng session-based recommender

- [ ] Event schema có item, timestamp, action và session/user identity phù hợp.
- [ ] Sessionization rule được định nghĩa và kiểm tra trên phân phối khoảng cách thời gian.
- [ ] Event được sort ổn định; duplicate kỹ thuật được phân biệt với repeat behavior.
- [ ] Prefix–target chỉ dùng lịch sử trước target và không vượt session boundary ngoài chủ đích.
- [ ] Temporal split được thực hiện trước khi tạo prefix để tránh leakage.
- [ ] Padding ID, OOV, vocabulary và cold-start policy được định nghĩa.
- [ ] GRU dùng lengths/packed sequence; Transformer có positional embedding, causal mask và padding mask đúng.
- [ ] Padding item không được dùng làm target hoặc candidate.
- [ ] Negative sampling, candidate set và seen-item filtering được ghi rõ.
- [ ] Đánh giá có Recall/HR@K, MRR@K hoặc NDCG@K với K và aggregation rõ.
- [ ] Warm/cold item, popularity bucket, coverage và session length được kiểm tra.
- [ ] GRU/Transformer được so trên cùng split, context length, tuning budget và thiết bị.
- [ ] Đo latency, throughput, memory và candidate retrieval cost.
- [ ] Validation dùng để chọn model; test giữ độc lập cho đánh giá cuối.
- [ ] Online test có guardrails về diversity, coverage, latency và trải nghiệm người dùng.

**Kết luận:** Gợi ý tuần tự theo phiên dựa vào thứ tự tương tác để suy ra ý định hiện tại và xếp hạng item kế tiếp. GRU nén lịch sử vào hidden state; Transformer causal cho phép mỗi vị trí kết hợp nhiều tương tác trước đó bằng self-attention có mask. Chất lượng kết quả phụ thuộc không chỉ kiến trúc mà còn cách tạo phiên, prefix–target, temporal split, negative sampling và candidate set. Một hệ thống đáng tin phải đánh giá ranking quality cùng latency, memory, cold-start, popularity và điều kiện serving thực tế.
