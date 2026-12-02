# Huấn luyện, suy luận và sự khác nhau về chi phí thực hiện

## 1. Hai công việc khác nhau trong một hệ thống trí tuệ nhân tạo

Một hệ thống trí tuệ nhân tạo (Artificial Intelligence, AI) có thể học từ các ví dụ để tạo ra một mô hình, rồi dùng mô hình đó giải quyết những yêu cầu mới. Hai hoạt động quan trọng nhất là:

- **Huấn luyện (training):** tìm hoặc điều chỉnh các **tham số** của mô hình dựa trên dữ liệu và một mục tiêu học tập.
- **Suy luận (inference):** sử dụng mô hình đã có tham số để tính đầu ra cho dữ liệu mới, chẳng hạn dự đoán nhãn, tính điểm gợi ý hoặc sinh câu trả lời.

Trong chương **Trí tuệ nhân tạo** của nền tảng **COMPUTER_SCIENCE_FUNDAMENTALS**, sự phân biệt này kết nối trực tiếp với các khái niệm đã quen thuộc trong khoa học máy tính: thuật toán, cấu trúc dữ liệu, độ phức tạp tính toán, quản lý bộ nhớ, xử lý song song, hệ điều hành, mạng và cơ sở dữ liệu.

**Ví dụ trên nền tảng học tập:** Để nhận biết một câu trả lời thuộc chủ đề “cấu trúc dữ liệu” hay “mạng máy tính”, hệ thống có thể huấn luyện một bộ phân loại từ nhiều câu trả lời đã gắn nhãn. Khi người học nhập câu trả lời mới, hệ thống chạy suy luận để dự đoán chủ đề. Không cần huấn luyện lại mô hình mỗi lần có một yêu cầu; nhưng sau một thời gian, hệ thống có thể dùng dữ liệu mới để huấn luyện lại nếu có lý do chính đáng.

### Mục tiêu học tập

Sau bài học, người học có thể:

1. Mô tả đầu vào, phép tính và đầu ra của quá trình huấn luyện so với suy luận.
2. Giải thích vai trò của hàm mất mát, lan truyền ngược, thuật toán tối ưu và tham số mô hình.
3. Ước lượng chi phí tính toán bằng số mẫu, số vòng lặp, kích thước mô hình và số yêu cầu suy luận.
4. Phân biệt **chi phí tính toán**, **bộ nhớ**, **độ trễ**, **thông lượng** và **chi phí vận hành tổng thể**.
5. Phân tích cách lựa chọn mô hình, phần cứng và kỹ thuật tối ưu theo một kịch bản thực tế.

## 2. Một mô hình là một hàm có tham số

Xét mô hình có đầu vào \(x\), đầu ra \(\hat{y}\) và tập tham số \(\theta\):

\[
\hat{y}=f_{\theta}(x).
\]

Với bài toán phân loại, \(\hat{y}\) có thể là điểm số hoặc xác suất của các lớp; với hồi quy, đó có thể là một con số; với mô hình ngôn ngữ, đầu ra thường được xây dựng bằng việc dự đoán token tiếp theo nhiều lần.

- **Trong suy luận**, chương trình nhận \(x\), đọc các tham số \(\theta\), tính \(f_{\theta}(x)\) và trả kết quả.
- **Trong huấn luyện**, chương trình cần dữ liệu mẫu \(D=\{(x_i,y_i)\}_{i=1}^{N}\), đo sai số, rồi cập nhật \(\theta\) để mô hình tạo đầu ra phù hợp hơn với mục tiêu.

Không phải mọi hệ AI đều học theo cách này. Các hệ luật (rule-based) có thể không có tham số cần huấn luyện; một số kỹ thuật học không giám sát, học tăng cường hay tìm kiếm sử dụng tín hiệu học và quy trình khác. Trong bài, mô hình **học có giám sát với tối ưu bằng gradient** được dùng làm ví dụ để làm rõ phép tính và chi phí.

| Câu hỏi | Huấn luyện | Suy luận |
| --- | --- | --- |
| Mục đích | Điều chỉnh mô hình để giảm sai số theo mục tiêu | Sử dụng mô hình để tạo đầu ra |
| Đầu vào điển hình | Dữ liệu, nhãn/tín hiệu học, tham số hiện tại và cấu hình tối ưu | Dữ liệu mới, tham số đã huấn luyện và cấu hình chạy |
| Đầu ra chính | Bộ tham số mới, thống kê huấn luyện, bản lưu mô hình | Dự đoán, điểm số, phân loại hoặc nội dung sinh ra |
| Phép tính | Chạy mô hình, tính mất mát, gradient, cập nhật | Chủ yếu chạy mô hình theo chiều tiến |
| Tần suất | Theo đợt, lịch định kỳ hoặc liên tục tùy hệ thống | Theo yêu cầu hoặc theo lô |
| Đặc trưng vận hành | Thường cần nhiều dữ liệu, bộ nhớ và phép tính lặp | Thường ưu tiên thời gian phản hồi và năng lực phục vụ nhiều yêu cầu |
| Thay đổi tham số? | Có | Thông thường không |

## 3. Huấn luyện diễn ra như thế nào?

### 3.1. Từ dữ liệu đến hàm mất mát

Với \(N\) ví dụ huấn luyện và hàm đo sai số \(\ell\), một cách định nghĩa mục tiêu là:

\[
L(\theta)=\frac{1}{N}\sum_{i=1}^{N}\ell(f_\theta(x_i),y_i).
\]

Hàm **mất mát** (loss) cho biết mô hình hiện tại sai lệch thế nào so với mục tiêu đã chọn. Một thuật toán tối ưu như **stochastic gradient descent (SGD)** cập nhật tham số theo hướng làm giảm mất mát:

\[
\theta_{t+1}=\theta_t-\eta\nabla_{\theta}L_B(\theta_t).
\]

Trong đó:

- \(\eta\) là **tốc độ học** (learning rate).
- \(B\) là một **mini-batch**, tức nhóm ví dụ dùng cho một lần cập nhật.
- \(\nabla_{\theta}L_B\) là **gradient**, cho biết mất mát thay đổi ra sao khi thay đổi từng tham số.

Đối với mạng nơ-ron, quá trình tính gradient thường dùng **lan truyền ngược (backpropagation)** kết hợp quy tắc dây chuyền trong đạo hàm. Việc cập nhật tham số có thể dùng SGD, Adam hoặc thuật toán khác.

### 3.2. Các bước của một vòng huấn luyện

~~~mermaid
flowchart TD
    A["Tập dữ liệu huấn luyện"] --> B["Chọn mini-batch"]
    B --> C["Forward pass: tính dự đoán"]
    C --> D["Tính hàm mất mát"]
    D --> E["Backward pass: tính gradient"]
    E --> F["Optimizer cập nhật tham số"]
    F --> G{"Còn bước huấn luyện?"}
    G -- "Có" --> B
    G -- "Không" --> H["Đánh giá và lưu mô hình"]
    H --> I["Triển khai phục vụ suy luận"]
~~~

Một **epoch** là một lượt đi qua toàn bộ tập dữ liệu huấn luyện theo quy trình đã chọn. Nếu có \(N\) mẫu và mini-batch kích thước \(B\), số bước cập nhật trong mỗi epoch thường xấp xỉ \(\lceil N/B\rceil\). Huấn luyện \(E\) epoch tạo khoảng \(E\lceil N/B\rceil\) bước cập nhật; số bước thực tế có thể khác nếu lấy mẫu đặc biệt, bỏ batch cuối hoặc dừng sớm.

Huấn luyện không chỉ là tính toán. Dữ liệu còn phải được đọc từ ổ lưu trữ, giải mã, làm sạch, chuyển đổi và đưa lên bộ nhớ của thiết bị tính toán. Với hệ nhiều máy, các máy còn cần truyền gradient hoặc tham số qua mạng để phối hợp.

### 3.3. Dữ liệu huấn luyện, xác thực và kiểm thử

Ba tập dữ liệu phục vụ ba mục đích khác nhau:

| Tập dữ liệu | Vai trò | Có được dùng để cập nhật tham số trực tiếp? |
| --- | --- | --- |
| **Training** | Tính mất mát và gradient để học | Có |
| **Validation** | Chọn siêu tham số, theo dõi overfitting, quyết định dừng sớm | Không, trong quy trình tách tập thông thường |
| **Test** | Đánh giá cuối trên dữ liệu chưa dùng để lựa chọn mô hình | Không |

Nếu thông tin từ tập test bị dùng lặp lại để chỉnh mô hình, phép đánh giá có thể trở nên quá lạc quan. Với dữ liệu theo thời gian, cách chia tập cũng nên phản ánh thời điểm triển khai, nhằm hạn chế **rò rỉ dữ liệu (data leakage)**.

## 4. Ví dụ tính tay: một bước huấn luyện khác gì một lần suy luận?

Xét mô hình hồi quy tuyến tính:

\[
\hat{y}=wx+b.
\]

Giả sử một ví dụ có \(x=2\), giá trị đúng \(y=5\), tham số ban đầu \(w=1,\ b=0\). Ta dùng mất mát cho một mẫu:

\[
\ell=\tfrac12(\hat{y}-y)^2.
\]

**Bước 1 – chạy chiều tiến:** \(\hat{y}=1\times2+0=2\).

**Bước 2 – đo sai số:** \(\ell=\tfrac12(2-5)^2=4{,}5\).

**Bước 3 – tính gradient:**

\[
\frac{\partial\ell}{\partial w}=(\hat{y}-y)x=(-3)\times2=-6,\quad
\frac{\partial\ell}{\partial b}=\hat{y}-y=-3.
\]

**Bước 4 – cập nhật với \(\eta=0{,}1\):**

\[
w_{\mathrm{mới}}=1-0{,}1(-6)=1{,}6,\qquad
b_{\mathrm{mới}}=0-0{,}1(-3)=0{,}3.
\]

Ở lần chạy tiếp theo trên chính đầu vào này, dự đoán là \(1{,}6\times2+0{,}3=3{,}5\), mất mát còn \(1{,}125\). Đây là minh họa về **một bước cập nhật**, không chứng minh mô hình đã khái quát tốt trên dữ liệu chưa gặp.

Ngược lại, một lần **suy luận** chỉ tính \(wx+b\) với tham số đang có. Không cần giá trị đúng \(y\), không tính gradient và không thay đổi \(w,b\).

### 4.1. Đoạn mã Python tối giản

Đoạn mã này thực hiện hồi quy tuyến tính bằng vòng lặp thuần Python để làm rõ sự khác biệt. Với bài toán lớn, các thư viện học máy dùng phép toán ma trận và phần cứng chuyên dụng hiệu quả hơn.

~~~python
# Dữ liệu minh họa: quy luật mục tiêu y = 2*x + 1
train_data = [(0.0, 1.0), (1.0, 3.0), (2.0, 5.0), (3.0, 7.0)]
w, b = 0.0, 0.0
learning_rate = 0.1

def predict(x, weight, bias):
    # Suy luận: chỉ tính kết quả, không cập nhật tham số
    return weight * x + bias

# Huấn luyện bằng gradient descent trên toàn bộ tập nhỏ
for epoch in range(300):
    grad_w, grad_b = 0.0, 0.0

    for x, y in train_data:
        error = predict(x, w, b) - y
        grad_w += error * x
        grad_b += error

    n = len(train_data)
    w -= learning_rate * grad_w / n
    b -= learning_rate * grad_b / n

# Sau huấn luyện: giữ nguyên w, b khi phục vụ dự đoán
new_x = 4.0
print(f"Tham số đã học: w={w:.3f}, b={b:.3f}")
print(f"Dự đoán cho x={new_x}: {predict(new_x, w, b):.3f}")
~~~

Hãy quan sát: vòng lặp <code>for epoch</code> và phép tính <code>grad_w</code>, <code>grad_b</code> chỉ phục vụ huấn luyện; lời gọi <code>predict</code> sau cùng là suy luận. Một hệ thống thực tế sẽ còn có bước lưu/nạp mô hình, đánh giá độc lập và kiểm soát phiên bản.

## 5. Vì sao huấn luyện thường đắt hơn một lần suy luận?

### 5.1. Phép tính nhiều hơn trên cùng một ví dụ

Một lần chạy chiều tiến (**forward pass**) biến đầu vào thành đầu ra. Huấn luyện mạng nơ-ron còn phải:

1. Lưu hoặc tái tạo thông tin trung gian cần thiết để tính đạo hàm.
2. Chạy chiều ngược (**backward pass**) để tính gradient.
3. Cập nhật nhiều tham số bằng thuật toán tối ưu.
4. Lặp lại các bước trên với rất nhiều mini-batch qua nhiều epoch hoặc bước huấn luyện.

Trong khi đó, suy luận thông thường chỉ thực hiện forward pass; nhiều thư viện còn tắt cơ chế ghi đồ thị đạo hàm để giảm chi phí và bộ nhớ.

Với một số mạng nơ-ron dày đặc, ta thường gặp ước lượng kinh nghiệm: chi phí forward + backward của một bước huấn luyện có thể **gấp vài lần** một forward tương ứng. Tuy nhiên, không có hệ số chung đúng cho mọi mô hình: kiến trúc, thuật toán tối ưu, kích thước batch, độ dài chuỗi, cách triển khai và phần cứng đều làm thay đổi tỷ lệ.

### 5.2. Bộ nhớ trong huấn luyện và suy luận

| Loại dữ liệu trong bộ nhớ | Huấn luyện | Suy luận |
| --- | --- | --- |
| Tham số mô hình (weights) | Cần | Cần |
| Kích hoạt trung gian (activations) | Thường cần giữ để tính gradient hoặc tái tính khi backward | Chủ yếu cần cho phép tính hiện tại; thường có thể giải phóng sớm hơn |
| Gradient của tham số | Cần khi học bằng gradient | Thường không |
| Trạng thái optimizer, như các moment của Adam | Có thể đáng kể | Không cần khi chỉ chạy suy luận |
| Batch dữ liệu | Có | Có thể có |
| KV cache của Transformer tự hồi quy | Tùy quy trình huấn luyện | Thường quan trọng khi sinh token tuần tự |

Vì vậy, cùng một mô hình có thể cần nhiều bộ nhớ hơn trong huấn luyện. Dẫu vậy, suy luận mô hình ngôn ngữ với **ngữ cảnh rất dài**, **batch lớn** hoặc nhiều yêu cầu đồng thời vẫn có thể tiêu tốn nhiều bộ nhớ do KV cache và các bộ đệm tạm.

### 5.3. Dữ liệu, phần cứng và giao tiếp qua mạng

GPU và bộ tăng tốc AI phù hợp với nhiều phép toán ma trận song song. Khi huấn luyện phân tán, các thiết bị phải truyền dữ liệu hoặc đồng bộ gradient; băng thông và độ trễ mạng có thể trở thành nút thắt. Trong suy luận, chi phí truyền yêu cầu, nạp mô hình và trả kết quả cũng có thể chiếm phần đáng kể của thời gian phản hồi đối với mô hình nhỏ.

Hệ điều hành và runtime thực hiện lập lịch tác vụ, cấp phát bộ nhớ và truy xuất thiết bị; hệ thống lưu trữ và cơ sở dữ liệu phục vụ việc đọc tập dữ liệu huấn luyện, nạp checkpoint, lưu kết quả và theo dõi vận hành. **Chi phí tính toán thực tế** vì vậy không chỉ phụ thuộc vào số phép toán số học.

## 6. Ước lượng chi phí bằng độ phức tạp thuật toán

### 6.1. Mô hình chi phí cơ bản

Đặt:

- \(N\): số mẫu huấn luyện;
- \(E\): số epoch;
- \(c_{\mathrm{train}}\): chi phí trung bình xử lý **một mẫu trong một epoch**, gồm forward/backward/cập nhật được phân bổ;
- \(Q\): tổng số yêu cầu suy luận;
- \(c_{\mathrm{infer}}\): chi phí trung bình xử lý **một yêu cầu**.

Ta có mô hình gần đúng:

\[
C_{\mathrm{training}}\approx E\,N\,c_{\mathrm{train}}+C_{\mathrm{chuẩn\ bị}},
\]

\[
C_{\mathrm{inference,\ total}}\approx Q\,c_{\mathrm{infer}}+C_{\mathrm{phục\ vụ}}.
\]

Trong đó chi phí chuẩn bị có thể gồm xử lý dữ liệu và đánh giá; chi phí phục vụ có thể gồm nạp mô hình, máy chủ sẵn sàng, mạng, lưu trữ và giám sát. Các đại lượng phải dùng **cùng một đơn vị** (chẳng hạn GPU-giây, phép toán hay tiền) trước khi cộng và so sánh.

Với một mô hình và một kích thước đầu vào cố định, nếu chi phí xử lý mỗi mẫu tương đối ổn định thì tăng số epoch hoặc số mẫu thường làm tăng công việc huấn luyện gần tuyến tính. Nhưng tổng thời gian có thể thay đổi không tuyến tính do batching, song song hóa, I/O và truyền thông.

### 6.2. Kích thước mô hình và độ dài đầu vào

Một lớp kết nối đầy đủ ánh xạ vector \(d\) chiều sang vector \(h\) chiều thực hiện khoảng \(O(dh)\) phép nhân-cộng cho một mẫu (không xét chi tiết hằng số và bias). Với nhiều lớp, chi phí phụ thuộc tổng kích thước các phép biến đổi và số lần chúng được chạy.

Đối với một lớp **self-attention chuẩn**, chi phí tính attention trên chuỗi dài \(L\), bề rộng ẩn \(d\) thường được mô tả xấp xỉ bằng \(O(L^2d)\); phần chiếu tuyến tính có thể đóng góp \(O(Ld^2)\). Tỷ lệ này thay đổi với các kiến trúc hoặc kỹ thuật attention khác. Khi \(L\) tăng, chi phí và bộ nhớ attention có thể trở nên rất đáng kể.

Với Transformer ngôn ngữ **dense** trong một số giả định phổ biến, người ta đôi khi dùng phép tính gần đúng:

\[
\text{FLOPs huấn luyện}\approx 6PT,
\qquad
\text{FLOPs forward}\approx 2PT,
\]

với \(P\) là số tham số và \(T\) là số token được xử lý. Đây chỉ là **ước lượng bậc lớn**; nó bỏ qua hoặc giản lược một số chi phí attention, embedding, trình tối ưu và hạ tầng. Đặc biệt, không được suy từ đó rằng thời gian hoặc tiền huấn luyện luôn gấp đúng ba lần suy luận: hai quy trình thường có lượng token, batch, mức sử dụng phần cứng và cách phục vụ rất khác nhau.

### 6.3. Chi phí tính toán khác với thời gian và tiền

| Thước đo | Đơn vị ví dụ | Câu hỏi |
| --- | --- | --- |
| **Số phép tính** | FLOPs (số phép toán dấu phẩy động) | Thuật toán cần bao nhiêu công việc tính toán? |
| **Năng lực xử lý** | FLOP/s, token/s, request/s | Hệ thống xử lý được bao nhiêu trong một giây? |
| **Thời gian một yêu cầu** | mili giây, giây | Người dùng phải chờ bao lâu? |
| **Bộ nhớ đỉnh** | GB RAM/VRAM | Có đủ bộ nhớ để chạy cấu hình này? |
| **Mức sử dụng thiết bị** | GPU-giây, GPU-giờ | Tổng tài nguyên tính toán đã chiếm dụng bao lâu? |
| **Chi phí tài chính** | tiền/đợt huấn luyện, tiền/1.000 yêu cầu | Phải trả bao nhiêu cho hạ tầng và dịch vụ? |
| **Năng lượng** | kWh | Tác vụ tiêu thụ bao nhiêu điện? |

Hai chương trình có số FLOPs như nhau vẫn có thời gian khác nhau nếu một chương trình thường xuyên chờ đọc bộ nhớ hoặc mạng, trong khi chương trình kia tận dụng tốt phép tính song song. Giá thuê thiết bị, tỷ lệ nhàn rỗi, bộ nhớ, mạng, lưu trữ, làm mát và mô hình thanh toán cũng ảnh hưởng chi phí tiền.

## 7. Suy luận của mô hình ngôn ngữ có những đặc điểm riêng

Suy luận bộ phân loại nhỏ thường là một forward pass. Suy luận mô hình ngôn ngữ tự hồi quy sinh nhiều token lại có hai giai đoạn quan trọng:

1. **Prefill:** xử lý các token đầu vào (prompt), xây dựng biểu diễn ngữ cảnh và thường tạo KV cache.
2. **Decode:** sinh token mới lần lượt; mỗi token mới phụ thuộc các token đã có nên không thể song song hóa toàn bộ chuỗi đầu ra theo cùng cách với prefill.

~~~mermaid
flowchart LR
    A["Prompt: L token đầu vào"] --> B["Prefill"]
    B --> C["Trạng thái / KV cache"]
    C --> D["Sinh token 1"]
    D --> E["Cập nhật cache"]
    E --> F["Sinh token 2"]
    F --> G["... đến khi dừng"]
~~~

KV cache giúp tránh tính lại toàn bộ key/value của các token trước trong nhiều kiến trúc, qua đó tăng hiệu quả decode. Đổi lại, cache chiếm bộ nhớ tăng theo số token được giữ và số chuỗi đang phục vụ. Cách quản lý, chia sẻ hoặc giới hạn KV cache vì thế là một bài toán cấu trúc dữ liệu và quản lý bộ nhớ quan trọng.

### 7.1. Vì sao prompt dài và câu trả lời dài có chi phí khác nhau?

Một mô hình ngôn ngữ có thể trả lời hai yêu cầu:

- **Yêu cầu A:** prompt ngắn, sinh 800 token.
- **Yêu cầu B:** prompt rất dài, sinh 30 token.

A có nhiều bước decode tuần tự; B có công việc prefill lớn nhưng ít bước decode. Vì vậy, chỉ nhìn **tổng số token** đôi khi không đủ để dự đoán độ trễ. Các hệ phục vụ thường theo dõi thêm:

- **Time to first token (TTFT):** thời gian đến token đầu tiên; chịu ảnh hưởng của xếp hàng, prefill và overhead.
- **Time per output token (TPOT):** thời gian trung bình cho mỗi token sinh tiếp theo theo định nghĩa đo cụ thể.
- **Latency tổng:** thời gian từ khi gửi yêu cầu tới khi nhận đủ câu trả lời.
- **Throughput:** số token hoặc yêu cầu xử lý trong một đơn vị thời gian.

**Batching** cho phép xử lý nhiều yêu cầu cùng lúc để tận dụng GPU. Batch lớn có thể tăng thông lượng nhưng cũng tạo thêm độ trễ xếp hàng hoặc áp lực bộ nhớ. Một hệ trợ giảng đối thoại có thể ưu tiên TTFT và độ trễ; một tác vụ chấm hàng nghìn bài theo lô có thể ưu tiên thông lượng và chi phí trên mỗi bài.

## 8. Chi phí một lần và chi phí lặp lại: bài toán điểm hòa vốn

Huấn luyện thường tạo **chi phí ban đầu lớn**, trong khi suy luận phát sinh **chi phí theo từng lần sử dụng**. Khi có hàng triệu yêu cầu, tổng chi phí suy luận có thể vượt xa chi phí huấn luyện ban đầu.

Xét hai phương án cho cùng một tác vụ phân loại, với số liệu **giả định chỉ để học cách tính**:

| Giả định | Phương án A: huấn luyện mô hình tối ưu cho tác vụ | Phương án B: dùng mô hình có sẵn |
| --- | ---: | ---: |
| Tài nguyên huấn luyện bổ sung ban đầu | 500 GPU-giờ | 0 GPU-giờ |
| Tài nguyên suy luận trung bình trên yêu cầu | 0,6 GPU-giây | 1,5 GPU-giây |
| Chất lượng đầu ra | Giả định đáp ứng yêu cầu | Giả định đáp ứng tương đương |

Giả sử cùng một loại GPU, cùng cách hạch toán thời gian, không có chênh lệch hạ tầng khác, và chưa tính thời gian chuẩn bị dữ liệu, phí bản quyền hay độ trễ xếp hàng.

Với \(Q\) yêu cầu:

\[
C_A(Q)=500+\frac{0{,}6Q}{3600}\quad\text{(GPU-giờ)},
\]

\[
C_B(Q)=\frac{1{,}5Q}{3600}\quad\text{(GPU-giờ)}.
\]

Điểm hòa vốn thỏa \(C_A(Q)=C_B(Q)\):

\[
500=\frac{(1{,}5-0{,}6)Q}{3600}
\quad\Rightarrow\quad Q=2\,000\,000\ \text{yêu cầu}.
\]

| Tổng yêu cầu | Phương án A (GPU-giờ, xấp xỉ) | Phương án B (GPU-giờ, xấp xỉ) | Phương án ít GPU-giờ hơn |
| --- | ---: | ---: | --- |
| 100.000 | 516,7 | 41,7 | B |
| 2.000.000 | 833,3 | 833,3 | Ngang nhau |
| 5.000.000 | 1.333,3 | 2.083,3 | A |

Điểm hòa vốn ở đây **không phải dự báo giá thực tế**. Sự khác nhau về phần cứng, khả năng chạy batch, phí API, lưu trữ, việc phải huấn luyện lại và yêu cầu độ chính xác có thể làm kết luận thay đổi. Nếu mô hình A kém chính xác hơn mức chấp nhận được thì tiết kiệm GPU-giờ cũng không khiến nó trở thành lựa chọn đúng.

### 8.1. Chọn theo toàn bộ vòng đời

Một cách đánh giá tổng quát:

\[
\begin{aligned}
C_{\mathrm{vòng\ đời}}
=&\ C_{\mathrm{dữ\ liệu}}+C_{\mathrm{huấn\ luyện}}+C_{\mathrm{đánh\ giá}}\\
 &+C_{\mathrm{suy\ luận}}+C_{\mathrm{vận\ hành}}+C_{\mathrm{cập\ nhật}}.
\end{aligned}
\]

Hãy định rõ **khoảng thời gian**: tổng chi phí một tháng, một năm hoặc toàn bộ thời gian sản phẩm được sử dụng. Với dịch vụ có lưu lượng thất thường, máy chủ giữ sẵn nhưng không có yêu cầu vẫn có thể phát sinh chi phí. Nếu dùng dịch vụ tính tiền theo yêu cầu, cơ cấu chi phí lại khác.

## 9. Khi nào huấn luyện lại, tinh chỉnh hay chỉ suy luận?

Một số lựa chọn thường gặp:

| Giải pháp | Công việc bổ sung | Khi nào phù hợp? | Điểm cần cân nhắc |
| --- | --- | --- | --- |
| **Dùng mô hình có sẵn** | Chủ yếu suy luận và đánh giá trên dữ liệu của mình | Tác vụ phổ biến, ít dữ liệu gắn nhãn, muốn triển khai nhanh | Độ phù hợp, chi phí theo yêu cầu, quyền riêng tư |
| **Tinh chỉnh (fine-tuning)** | Huấn luyện thêm từ mô hình đã có | Cần điều chỉnh hành vi/định dạng hoặc nâng kết quả cho nhiệm vụ cụ thể | Dữ liệu chất lượng, nguy cơ overfitting, bảo trì phiên bản |
| **Huấn luyện từ đầu** | Xây dựng và huấn luyện mô hình mới | Có yêu cầu đặc thù lớn và nguồn lực/dữ liệu phù hợp | Chi phí phát triển, tính toán và đánh giá cao |
| **Truy xuất tăng cường (RAG)** | Lập chỉ mục tài liệu, truy xuất rồi đưa ngữ cảnh vào mô hình | Cần trả lời dựa trên tài liệu cập nhật và có căn cứ | Chi phí nhúng/index/truy xuất, độ dài prompt, chất lượng nguồn |
| **Mô hình đơn giản hơn** | Huấn luyện hoặc cấu hình thuật toán gọn | Phân loại/hồi quy có đặc trưng tốt và yêu cầu giải thích hoặc tốc độ rõ ràng | Có thể không đủ năng lực cho bài toán phức tạp |

**RAG không đồng nghĩa với huấn luyện lại mô hình sinh văn bản.** Nó thường bổ sung bước tìm tài liệu từ cơ sở dữ liệu hoặc chỉ mục trước suy luận. Chi phí tìm kiếm, nhúng dữ liệu và token ngữ cảnh vẫn cần đưa vào tổng chi phí của hệ thống.

Trong nhiều hệ thống, vòng đời có thể như sau:

~~~mermaid
flowchart TD
    A["Thu thập và kiểm tra dữ liệu"] --> B["Huấn luyện / tinh chỉnh"]
    B --> C["Đánh giá trên tập tách biệt"]
    C --> D{"Đáp ứng yêu cầu?"}
    D -- "Chưa" --> A
    D -- "Có" --> E["Lưu phiên bản, triển khai"]
    E --> F["Suy luận cho yêu cầu mới"]
    F --> G["Theo dõi chất lượng, độ trễ, chi phí"]
    G --> H{"Có dấu hiệu cần cập nhật?"}
    H -- "Có" --> A
    H -- "Chưa" --> F
~~~

Phải có tiêu chí đánh giá trước khi quyết định cập nhật. Dữ liệu mới không tự động là dữ liệu huấn luyện tốt; có thể chứa nhãn sai, nhiễu, thông tin riêng tư hoặc phản hồi không đại diện.

## 10. Giảm chi phí: tối ưu đúng giai đoạn

### 10.1. Với huấn luyện

| Biện pháp | Cơ chế tiết kiệm | Đánh đổi hoặc rủi ro |
| --- | --- | --- |
| Chọn mô hình nhỏ hơn, phù hợp tác vụ | Giảm phép tính và bộ nhớ | Có thể giảm chất lượng trên bài khó |
| Tinh chỉnh thay vì huấn luyện từ đầu | Tận dụng tham số đã học | Vẫn cần dữ liệu phù hợp và kiểm thử |
| Tinh chỉnh tiết kiệm tham số (ví dụ LoRA) | Chỉ cập nhật một phần nhỏ tham số bổ sung | Không phải mọi bài toán đều đạt chất lượng mong muốn; forward/backward vẫn tốn tài nguyên |
| Mixed precision | Dùng định dạng số tiết kiệm bộ nhớ/tăng tốc trên phần cứng phù hợp | Phải kiểm soát ổn định số |
| Batch hợp lý và gradient accumulation | Cân bằng tận dụng GPU và giới hạn bộ nhớ | Tăng số bước tích lũy, ảnh hưởng thời gian |
| Checkpointing các activation | Tái tính một số activation thay vì giữ hết trong bộ nhớ | Giảm bộ nhớ nhưng tăng phép tính |
| Early stopping | Ngừng khi cải thiện trên validation không còn phù hợp | Cần tiêu chí và dữ liệu xác thực đáng tin |
| Làm sạch, chọn dữ liệu có giá trị | Giảm lãng phí huấn luyện trên mẫu lỗi/trùng lặp | Có nguy cơ làm mất tính đa dạng nếu lọc sai |

### 10.2. Với suy luận

| Biện pháp | Cơ chế | Đánh đổi hoặc rủi ro |
| --- | --- | --- |
| **Quantization** | Lưu và tính với biểu diễn số ít bit hơn | Có thể giảm độ chính xác, phụ thuộc phần cứng |
| **Batching/continuous batching** | Ghép yêu cầu để tận dụng thiết bị | Phải điều phối hàng đợi, độ trễ và bộ nhớ |
| **Caching** | Dùng lại kết quả trung gian hoặc đầu ra khi điều kiện trùng lặp | Cần quản lý hiệu lực, phiên bản và quyền truy cập |
| **Giới hạn ngữ cảnh/token đầu ra** | Giảm phép tính prefill/decode | Có thể thiếu thông tin hoặc câu trả lời quá ngắn |
| **Chọn mô hình theo độ khó** | Tác vụ dễ dùng mô hình gọn; tác vụ khó dùng mô hình mạnh hơn | Cần bộ định tuyến có chất lượng và tiêu chí rõ |
| **Tối ưu KV cache** | Giảm tính lại và tổ chức bộ nhớ phục vụ sinh token | Quản lý cache phức tạp, dễ thiếu bộ nhớ khi tải cao |
| **Distillation** | Huấn luyện mô hình nhỏ học từ mô hình lớn, phục vụ rẻ hơn | Có thêm chi phí huấn luyện và rủi ro mất chất lượng |

Một biện pháp tối ưu có thể làm **tăng chi phí ở giai đoạn khác**. Ví dụ distillation tốn thêm một đợt huấn luyện nhưng có thể giảm chi phí suy luận lặp lại; checkpointing giảm bộ nhớ huấn luyện nhưng tăng số phép tính; batching giảm chi phí trung bình mỗi yêu cầu nhưng có thể tăng thời gian đợi.

## 11. Đánh giá hiệu năng và chi phí một cách công bằng

Khi so sánh hai mô hình hoặc hai cách triển khai, cần thống nhất:

1. **Bài toán và chất lượng đầu ra:** cùng bộ dữ liệu đánh giá, cùng tiêu chí đạt (ví dụ accuracy, F1, mức lỗi có thể chấp nhận).
2. **Thiết bị và môi trường:** ghi loại CPU/GPU, bộ nhớ, cách cấp phát tài nguyên, phiên bản phần mềm và mức đồng thời.
3. **Khối lượng công việc:** cùng kích thước batch, độ dài đầu vào/đầu ra hoặc cùng phân phối yêu cầu thực tế.
4. **Thước đo:** thời gian huấn luyện, GPU-giờ, bộ nhớ đỉnh, TTFT, độ trễ p50/p95 và throughput; xác định rõ phạm vi bao gồm thời gian mạng/xếp hàng hay không.
5. **Điều kiện đo:** warm-up, số lần lặp, độ biến thiên; phân biệt benchmark trên máy đơn với kết quả dịch vụ có nhiều người dùng.

**Độ trễ p95** là giá trị mà khoảng 95% quan sát không vượt quá; nó giúp nhận biết nhóm yêu cầu chậm. Dù latency trung bình thấp, p95 cao vẫn khiến nhiều người dùng cảm thấy ứng dụng phản hồi kém. Ngược lại, hệ thống xử lý theo lô có thể chấp nhận thời gian chờ cao để tăng throughput.

### 11.1. Mẫu bảng ghi số liệu

| Chỉ số | Thiết kế A | Thiết kế B |
| --- | --- | --- |
| Chất lượng trên cùng tập test | ... | ... |
| Thời gian huấn luyện / tinh chỉnh | ... | ... |
| GPU-giờ để huấn luyện | ... | ... |
| Bộ nhớ đỉnh | ... | ... |
| Độ trễ p50 / p95 | ... | ... |
| Số yêu cầu mỗi giây | ... | ... |
| Chi phí trên 1.000 yêu cầu | ... | ... |
| Tổng chi phí theo lưu lượng dự kiến | ... | ... |

Đây là mẫu để thu thập số liệu; không điền kết quả khi chưa đo. Nếu tính điện năng sơ bộ, có thể lấy **công suất trung bình (kW) × thời gian (giờ)** để ra kWh, nhưng phải ghi rõ có bao gồm CPU, bộ nhớ, thiết bị mạng và hạ tầng trung tâm dữ liệu hay không.

## 12. Những nhầm lẫn thường gặp

**“Huấn luyện xong thì không còn tốn chi phí.”** Sai. Việc phục vụ suy luận, nạp mô hình, lưu trữ, kết nối mạng, giám sát và bảo trì đều có chi phí; với số lượt dùng lớn, chi phí suy luận có thể chiếm phần chính.

**“Suy luận luôn nhanh và rẻ.”** Không nhất thiết. Mô hình rất lớn, prompt dài, nhiều token sinh ra hoặc nhiều yêu cầu đồng thời có thể làm suy luận tốn tài nguyên và chậm. Một lần huấn luyện trên dữ liệu nhỏ cũng có thể rẻ hơn một lần suy luận cực lớn.

**“Nhiều FLOPs đồng nghĩa với độ trễ lớn hơn theo đúng tỷ lệ.”** Chưa đủ. Tính song song, bộ nhớ, thông lượng đọc dữ liệu, truyền mạng và hàng đợi có thể quyết định thời gian thực tế.

**“Tăng số epoch luôn giúp mô hình tốt hơn.”** Không đúng. Mô hình có thể overfit tập train; cần dựa vào validation và chất lượng trên dữ liệu ngoài mẫu.

**“Chỉ cần quantization là mô hình giữ nguyên chất lượng.”** Không bảo đảm. Cần đánh giá lại chất lượng, độ ổn định và hiệu năng trên chính phần cứng phục vụ.

**“Mỗi lượt hỏi mô hình là một lần huấn luyện.”** Thông thường sai. Suy luận không tự cập nhật các trọng số. Một hệ thống có thể lưu lịch sử hoặc cập nhật cơ sở dữ liệu, nhưng điều đó không đồng nghĩa với việc tham số mô hình đã được huấn luyện lại.

## 13. Bài tập vận dụng

### Bài 1: Tính số bước huấn luyện

Một tập dữ liệu có 48.000 mẫu, batch size 128 và huấn luyện 5 epoch. Giả sử mỗi epoch dùng mọi mẫu đúng một lần, không bỏ batch cuối. Hãy tính số batch/bước cập nhật cho một epoch và tổng số bước cập nhật.

**Gợi ý:** \(\lceil48.000/128\rceil=375\); tổng bằng \(375\times5=1.875\) bước.

### Bài 2: So sánh vòng đời

Phương án X cần 120 GPU-giờ để tinh chỉnh, sau đó dùng 0,2 GPU-giây mỗi yêu cầu. Phương án Y không cần tinh chỉnh, dùng 0,8 GPU-giây mỗi yêu cầu. Cả hai đạt chất lượng tương đương và dùng cùng loại GPU.

Tính điểm hòa vốn về GPU-giờ; giải thích thêm hai yếu tố có thể khiến kết luận thay đổi khi triển khai thật.

**Đáp án tham khảo:** \(120\times3600/(0{,}8-0{,}2)=720.000\) yêu cầu. Kết luận còn tùy chi phí dữ liệu/bảo trì, mức đồng thời, bộ nhớ, khả năng batching và mô hình thanh toán.

### Bài 3: Thiết kế trợ giảng AI

Một nền tảng học trực tuyến cần trả lời câu hỏi dựa trên giáo trình cập nhật hằng tuần. Hãy phân tích ba hướng:

- Dùng mô hình ngôn ngữ có sẵn với prompt cố định.
- Dùng RAG truy xuất tài liệu mới từ cơ sở dữ liệu.
- Tinh chỉnh mô hình trên các ví dụ hỏi đáp.

Với mỗi hướng, mô tả dữ liệu cần chuẩn bị, bước nào là huấn luyện và bước nào là suy luận, loại chi phí nổi bật, rủi ro chất lượng và cách đánh giá bằng số liệu. Giải thích vì sao **tài liệu liên tục đổi** có thể khiến truy xuất tài liệu hữu ích, nhưng vẫn phải kiểm tra tính chính xác và quyền truy cập nguồn.

## 14. Tổng kết

Huấn luyện tối ưu **tham số** qua nhiều lần xử lý dữ liệu; suy luận dùng **tham số đã có** để tạo kết quả cho yêu cầu mới. Huấn luyện thường cần forward, backward, cập nhật và bộ nhớ trạng thái tối ưu, trong khi suy luận ưu tiên phục vụ hiệu quả theo độ trễ và thông lượng. Với mô hình ngôn ngữ, prefill, decode tuần tự và KV cache là những yếu tố riêng cần tính đến.

Phân tích chi phí đúng cách phải xét **toàn bộ vòng đời**: dữ liệu, huấn luyện, đánh giá, suy luận, thiết bị, lưu trữ, mạng và cập nhật. Chọn mô hình bằng cách cân bằng **chất lượng yêu cầu**, **tài nguyên**, **độ trễ** và **số lượt sử dụng dự kiến**; không dựa duy nhất vào số tham số hoặc giá của một lần chạy.

### Tài liệu đọc thêm

- [Google – Machine Learning Crash Course](https://developers.google.com/machine-learning/crash-course): khái niệm mô hình, dữ liệu, hàm mất mát và tối ưu.
- [PyTorch – Automatic Differentiation with torch.autograd](https://docs.pytorch.org/tutorials/beginner/basics/autogradqs_tutorial.html): cách framework tính gradient phục vụ huấn luyện.
- [PyTorch – Optimization Loop](https://docs.pytorch.org/tutorials/beginner/basics/optimization_tutorial.html): ví dụ vòng lặp huấn luyện, loss và optimizer.
- [Hugging Face – LLM Inference Optimization](https://huggingface.co/docs/transformers/llm_optims): các khái niệm và kỹ thuật tối ưu suy luận cho mô hình ngôn ngữ.
