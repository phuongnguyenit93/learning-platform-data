# Suy luận gần đúng bằng lấy mẫu và Monte Carlo

## 1. Khi nào cần suy luận gần đúng?

Một hệ thống hỗ trợ vận hành quan sát thấy sân cỏ **đang ướt** và cần ước lượng khả năng **trời đã mưa**. Hệ thống có thể biết rằng cỏ ướt do mưa, do vòi tưới hoặc do cả hai. Nếu có đủ bảng xác suất, ta có thể tính đúng bằng cách cộng các trường hợp. Nhưng với hàng trăm biến phụ thuộc và nhiều dữ kiện quan sát, việc cộng mọi cấu hình có thể vượt quá ngân sách tính toán.

**Suy luận gần đúng (approximate inference)** tìm một giá trị đủ hữu ích cho câu hỏi xác suất khi tính đúng (exact inference) quá tốn kém hoặc không khả thi trong giới hạn thời gian, bộ nhớ. **Monte Carlo** là họ phương pháp dùng các giá trị được lấy mẫu ngẫu nhiên để ước lượng xác suất, kỳ vọng hoặc những đại lượng khác của phân phối.

Trong module **AI_MACHINE_LEARNING**, việc xây dựng mô hình xác suất giúp chuyển bài toán thực tế thành **suy luận dưới bất định**, bổ sung cho bài toán tìm kiếm và học máy. Tư duy thiết kế thử nghiệm, đánh giá sai số, so sánh thời gian tính và khả năng khái quát hóa cũng áp dụng khi lựa chọn phương pháp lấy mẫu.

Sau bài học, người học có thể:

1. Phát biểu truy vấn dạng **P(Q | E=e)** và phân biệt **lấy mẫu từ mô hình** với **tính xác suất có điều kiện**.
2. Ước lượng xác suất, kỳ vọng bằng Monte Carlo và hiểu vì sao **sai số lấy mẫu** giảm chậm theo số mẫu.
3. Mô phỏng **prior sampling**, **rejection sampling**, **likelihood weighting** và **importance sampling**.
4. Giải thích ý tưởng **Markov chain Monte Carlo (MCMC)**, đặc biệt **Gibbs sampling**, và giới hạn của những mẫu có tương quan.
5. Đọc và báo cáo **số mẫu được chấp nhận**, **trọng số**, **effective sample size (ESS)**, **độ ổn định qua nhiều lần chạy** và thời gian.
6. Tìm lỗi thường gặp khi bằng chứng hiếm, phân phối đề xuất không phù hợp hoặc chuỗi Markov trộn chậm.

## 2. Truy vấn xác suất và mô hình sinh

### 2.1. Câu hỏi cần tính

Giả sử:

- **Q** là biến hoặc sự kiện cần suy luận: “có mưa”.
- **E=e** là bằng chứng: “đã quan sát thấy cỏ ướt”.
- **Z** là những biến chưa quan sát, như “vòi tưới đã bật”.

Mục tiêu là tính:

**P(Q | E=e)**.

Theo định nghĩa xác suất có điều kiện, nếu **P(E=e) > 0**:

**P(Q | E=e) = P(Q, E=e) / P(E=e)**.

Trong mô hình có biến ẩn Z:

**P(Q, E=e) = Σ_z P(Q, Z=z, E=e)**,

**P(E=e) = Σ_q Σ_z P(Q=q, Z=z, E=e)**.

Với số biến rời rạc nhỏ, có thể **liệt kê tất cả tổ hợp** để tính đúng. Nhưng nếu có n biến nhị phân, số tổ hợp đầy đủ có thể lên tới **2ⁿ**, trước khi tận dụng cấu trúc độc lập hoặc thuật toán tối ưu khác.

> Không phải mô hình lớn nào cũng buộc phải dùng Monte Carlo: nhiều mạng Bayes có cấu trúc đặc biệt cho phép suy luận chính xác hiệu quả. Quyết định dùng lấy mẫu phụ thuộc cấu trúc đồ thị, kiểu biến, truy vấn, yêu cầu chính xác và ngân sách tài nguyên.

### 2.2. Mạng Bayes là một ví dụ phù hợp

Một **mạng Bayes (Bayesian network)** biểu diễn phân phối đồng thời qua đồ thị có hướng không chu trình cùng các phân phối điều kiện:

**P(X₁,…,Xₙ) = ∏ᵢ P(Xᵢ | Parents(Xᵢ))**.

Từ phân phối chung, ta có thể:

- **Sinh mẫu tiến** theo thứ tự cha trước, con sau.
- **Điều kiện hóa** theo những biến đã được quan sát.
- **Ước lượng hậu nghiệm** của biến chưa biết.

**Sinh mẫu từ phân phối chung** không giống **sinh trực tiếp mẫu từ hậu nghiệm**: việc đã quan sát E=e cần được xử lý bằng một phương pháp thích hợp.

## 3. Monte Carlo ước lượng đại lượng gì?

### 3.1. Từ xác suất sang trung bình mẫu

Nếu có mẫu **X₁, X₂, …, X_N** độc lập, cùng phân phối theo **p(x)** và một hàm **f(x)** có kỳ vọng hữu hạn, ta ước lượng:

**μ = E_p[f(X)]** bằng **μ̂_N = (1/N) Σᵢ f(Xᵢ)**.

Với biến cố **A**, đặt **f(x)=1_A(x)**, trong đó hàm chỉ thị bằng 1 nếu A xảy ra và 0 nếu không. Khi đó:

**P(A) ≈ (số mẫu thuộc A) / N**.

Ví dụ, khi lấy 10.000 mẫu độc lập từ một mô hình mà sự kiện A xuất hiện trong 2.040 mẫu, ước lượng thực nghiệm là:

**P̂(A) = 2.040 / 10.000 = 0,204**.

Đây là **ước lượng**, không phải một xác suất đúng tuyệt đối. Nếu dùng seed khác hoặc lấy lại mẫu, kết quả thường sẽ khác.

### 3.2. Sai số Monte Carlo giảm theo căn bậc hai

Khi các mẫu **độc lập cùng phân phối** và phương sai hữu hạn:

**Var(μ̂_N) = Var(f(X))/N**.

Vì vậy **standard error (SE)** của trung bình thường giảm theo bậc **1/√N**. Để giảm SE khoảng một nửa, thông thường phải tăng số mẫu lên **bốn lần**.

Với ước lượng tỷ lệ Bernoulli p, một SE xấp xỉ là:

**SE(P̂) ≈ √[P̂(1−P̂)/N]**.

Ví dụ nếu P̂ ≈ 0,20 và N = 10.000 mẫu độc lập:

**SE ≈ √(0,2×0,8/10.000) = 0,004**.

Một khoảng xấp xỉ theo quy tắc chuẩn là **P̂ ± 1,96 SE**, tức khoảng 0,1922 đến 0,2078 trong ví dụ. Khoảng này chỉ có ý nghĩa khi điều kiện xấp xỉ phù hợp; với xác suất rất gần 0 hoặc 1, N nhỏ, hay các mẫu có phụ thuộc, cần cách tính bất định khác.

**Phân biệt hai loại sai số:**

- **Sai số lấy mẫu (Monte Carlo error):** xuất hiện vì chỉ dùng số mẫu hữu hạn, ngay cả khi mô hình đúng.
- **Sai số mô hình (model error):** mô hình xác suất hoặc các tham số không phản ánh thực tế. Tăng N không tự sửa được lỗi mô hình, thiên lệch lấy dữ liệu hoặc thông tin quan sát sai.

### 3.3. Ước lượng có điều kiện khó hơn một xác suất thông thường

Với hai biến cố Q và E:

**P(Q | E) = E[1_Q(X) 1_E(X)] / E[1_E(X)]**.

Một cách đơn giản là sinh mẫu từ phân phối chung, **giữ lại những mẫu thỏa E** và tính tỷ lệ Q trong nhóm giữ lại. Đây là **rejection sampling**. Nhưng nếu bằng chứng E rất hiếm, số mẫu có ích có thể quá ít. Những phương pháp khác giúp dùng mẫu hiệu quả hơn bằng cách điều chỉnh **phân phối sinh** hoặc **trọng số**.

## 4. Ví dụ xuyên suốt: mưa, vòi tưới và cỏ ướt

Xét ba biến nhị phân:

- **R**: có mưa (Rain).
- **S**: vòi tưới bật (Sprinkler).
- **W**: cỏ ướt (Wet).

Cấu trúc phụ thuộc giả định:

~~~text
        R: Mưa
        |      \
        v       v
   S: Vòi tưới  |
        |       |
        +-----> W: Cỏ ướt
~~~

Đây là mạng Bayes có các cạnh **R → S**, **R → W**, **S → W**. Phân phối đồng thời phân rã thành:

**P(R,S,W) = P(R) × P(S|R) × P(W|R,S)**.

Các con số **giả định để học tập**, không phải dữ liệu khí tượng thực:

**Xác suất mưa:**

- **P(R=1) = 0,20**, do đó P(R=0)=0,80.

**Xác suất vòi tưới bật:**

| Điều kiện | P(S=1 | R) |
| --- | ---: |
| R=1: có mưa | 0,10 |
| R=0: không mưa | 0,40 |

**Xác suất cỏ ướt:**

| R | S | P(W=1 | R,S) |
| --- | --- | ---: |
| 1 | 1 | 0,99 |
| 1 | 0 | 0,80 |
| 0 | 1 | 0,90 |
| 0 | 0 | 0,05 |

Truy vấn: **Nếu quan sát W=1 (cỏ ướt), xác suất R=1 (có mưa) là bao nhiêu?**

### 4.1. Tính đúng để làm mốc đối chiếu

Liệt kê bốn trường hợp của R và S. Mỗi hàng có:

**P(R,S,W=1) = P(R) P(S|R) P(W=1|R,S)**.

| R | S | P(R,S) | P(W=1|R,S) | P(R,S,W=1) |
| --- | --- | ---: | ---: | ---: |
| 1 | 1 | 0,20×0,10 = 0,02 | 0,99 | **0,0198** |
| 1 | 0 | 0,20×0,90 = 0,18 | 0,80 | **0,1440** |
| 0 | 1 | 0,80×0,40 = 0,32 | 0,90 | **0,2880** |
| 0 | 0 | 0,80×0,60 = 0,48 | 0,05 | **0,0240** |
| **Tổng** | | **1,00** | | **0,4758** |

Vì vậy:

**P(W=1) = 0,0198 + 0,1440 + 0,2880 + 0,0240 = 0,4758**.

**P(R=1, W=1) = 0,0198 + 0,1440 = 0,1638**.

Áp dụng Bayes:

**P(R=1 | W=1) = 0,1638 / 0,4758 ≈ 0,3443 = 34,43%**.

Trước khi nhìn thấy cỏ ướt, xác suất mưa là **20%**; sau khi thấy cỏ ướt, xác suất mưa tăng lên khoảng **34,43%**, nhưng vẫn thấp hơn 50% vì vòi tưới cũng là một nguyên nhân phổ biến.

Các phương pháp lấy mẫu ở phần sau sẽ ước lượng lại cùng giá trị **34,43%**. Bảng liệt kê chính xác giúp kiểm chứng cách thực hiện; trong hệ lớn, phép liệt kê này có thể không còn thực dụng.

## 5. Prior sampling: lấy mẫu tiến từ phân phối chung

**Prior sampling** trong mạng Bayes là lấy mẫu từng biến theo thứ tự các nút cha có trước:

1. Sinh **R** theo Bernoulli(0,20).
2. Từ R, sinh **S** theo P(S|R).
3. Từ R và S, sinh **W** theo P(W|R,S).
4. Nhận được một cấu hình đầy đủ **(R,S,W)**.

Ví dụ một mẫu có thể là **(R=0,S=1,W=1)**. Điều đó có nghĩa: mô hình đã sinh một tình huống **không mưa, vòi tưới bật, cỏ ướt**.

Nếu sinh N cấu hình độc lập, có thể tính:

**P̂(R=1) = #{i : Rᵢ=1}/N**,

**P̂(W=1) = #{i : Wᵢ=1}/N**.

Tuy nhiên, nếu truy vấn là **P(R=1|W=1)**, việc đếm P(R=1) trên mọi mẫu vẫn chỉ cho giá trị khoảng 0,20, **không phải hậu nghiệm**. Muốn điều kiện hóa, phải xử lý những mẫu theo bằng chứng W=1.

> Không được kết luận rằng cứ gọi hàm lấy mẫu một mạng Bayes là tự động nhận được mẫu hậu nghiệm. Prior sampling cho mẫu từ **P(R,S,W)**, còn truy vấn muốn **P(R,S | W=1)**.

## 6. Rejection sampling: lọc mẫu theo bằng chứng

### 6.1. Thuật toán

**Rejection sampling** dùng prior sampling rồi **loại bỏ những mẫu không khớp bằng chứng**:

~~~text
Lặp N lần:
    Sinh (R,S,W) ~ P(R,S,W)
    Nếu W != 1:
        Loại bỏ mẫu
    Nếu W == 1:
        Giữ mẫu; ghi nhận R

P̂(R=1 | W=1) =
    Số mẫu được giữ có R=1
    -----------------------
          Tổng số mẫu giữ
~~~

Nếu không có mẫu nào được giữ, mẫu số bằng 0 và **không thể tính ước lượng**. Trong mã thực tế cần xử lý trường hợp này, thay vì gán kết quả bằng 0.

### 6.2. Vì sao rejection sampling đúng?

Những mẫu được giữ là các mẫu từ phân phối chung **có điều kiện thỏa W=1**. Khi đủ nhiều mẫu được giữ, tần suất R=1 trong nhóm này tiến gần:

**P(R=1 | W=1) = 0,3443**.

Với **N mẫu đề xuất**, số mẫu được chấp nhận **M** là biến ngẫu nhiên và có kỳ vọng:

**E[M] = N × P(W=1)**.

Trong ví dụ P(W=1)=0,4758, nếu sinh 10.000 mẫu, số được giữ dự kiến khoảng **4.758**. Con số thực tế sẽ dao động.

### 6.3. Điểm yếu khi bằng chứng hiếm

Giả sử bằng chứng E có xác suất chỉ **0,001**. Nếu sinh 10.000 mẫu theo prior, trung bình chỉ khoảng:

**10.000 × 0,001 = 10 mẫu được giữ**.

Độ tin cậy khi ước lượng posterior từ 10 mẫu thường rất thấp, nhất là với những lớp hiếm hơn trong nhóm chấp nhận.

Nếu muốn có trung bình 1.000 mẫu được chấp nhận:

**N ≈ 1.000 / 0,001 = 1.000.000 mẫu**.

Tổng chi phí có thể rất lớn, và vẫn không bảo đảm chính xác có đúng 1.000 mẫu vì số chấp nhận ngẫu nhiên.

Rejection sampling phù hợp khi bằng chứng **không quá hiếm**, dễ sinh mẫu từ prior và việc kiểm tra bằng chứng rẻ. Khi sự kiện điều kiện có xác suất cực thấp hoặc ràng buộc liên tục dạng **E=e** với xác suất đúng bằng 0, phương pháp lọc bằng **so sánh bằng đúng** có thể không khả thi.

### 6.4. Điều phải báo cáo

Khi sử dụng rejection sampling, nên ghi:

- **N_generated**: số mẫu đã sinh.
- **N_accepted**: số mẫu khớp toàn bộ bằng chứng.
- **Acceptance rate = N_accepted / N_generated**.
- **Posterior estimate**: tỷ lệ biến cố truy vấn trong nhóm được giữ.
- **Thời gian**: chi phí sinh, kiểm tra và giữ mẫu.

Đối với mẫu được giữ là độc lập và số M đủ lớn, có thể dùng công thức SE tỷ lệ Bernoulli với **M** (không phải N) để xấp xỉ độ bất định có điều kiện theo M.

## 7. Likelihood weighting: giữ mẫu, điều chỉnh trọng số

Rejection sampling thường lãng phí các cấu hình không khớp bằng chứng. **Likelihood weighting** là kỹ thuật lấy mẫu trong mạng Bayes giúp giữ lại các mẫu của **biến chưa quan sát**, còn các biến bằng chứng được **cố định** tại giá trị đã thấy.

### 7.1. Cách làm với mạng mưa

Truy vấn vẫn là **P(R=1 | W=1)**. Ta thực hiện:

1. Sinh **R** từ P(R).
2. Sinh **S** từ P(S|R).
3. **Không sinh W ngẫu nhiên**; đặt W=1 theo quan sát.
4. Gán cho cấu hình (R,S) trọng số:

**w = P(W=1 | R,S)**.

5. Ước lượng:

**P̂(R=1 | W=1) = [Σᵢ wᵢ 1(Rᵢ=1)] / [Σᵢ wᵢ]**.

Với mỗi mẫu R,S:

| R | S | Trọng số w |
| --- | --- | ---: |
| 1 | 1 | 0,99 |
| 1 | 0 | 0,80 |
| 0 | 1 | 0,90 |
| 0 | 0 | 0,05 |

Cấu hình **không mưa, vòi tưới tắt** vẫn được giữ nhưng có trọng số thấp vì nếu cả hai đều không xảy ra, xác suất cỏ ướt theo mô hình chỉ là 5%.

### 7.2. Minh họa bằng năm mẫu

Giả sử năm mẫu R,S độc lập được lấy từ phân phối chung trước bằng chứng có kết quả:

| Mẫu | R | S | w=P(W=1|R,S) |
| --- | --- | --- | ---: |
| 1 | 1 | 0 | 0,80 |
| 2 | 0 | 1 | 0,90 |
| 3 | 0 | 0 | 0,05 |
| 4 | 1 | 1 | 0,99 |
| 5 | 0 | 0 | 0,05 |

Tổng trọng số:

**Σw = 0,80 + 0,90 + 0,05 + 0,99 + 0,05 = 2,79**.

Tổng trọng số của mẫu có mưa:

**Σw × 1(R=1) = 0,80 + 0,99 = 1,79**.

Ước lượng từ **chỉ năm mẫu**:

**P̂(R=1 | W=1) = 1,79/2,79 ≈ 0,6416**.

Giá trị 64,16% còn rất xa kết quả chính xác 34,43%. Đây là **biến động do mẫu ít**; không phải công thức sai. Khi tăng số mẫu độc lập từ phân phối đề xuất đúng, ước lượng có thể tiến gần kết quả chính xác.

Không được tính tỷ lệ **2/5 = 40%** mà bỏ trọng số vì đó là tỷ lệ theo phân phối sinh R,S, không phải phân phối có điều kiện W=1.

### 7.3. Tại sao trọng số làm được điều kiện hóa?

Trong ví dụ:

**P(R,S,W=1) = P(R,S) P(W=1|R,S)**.

Ta sinh từ **P(R,S)**, rồi nhân đúng bằng **P(W=1|R,S)**. Về trung bình trên các mẫu:

**E_{P(R,S)}[w 1(R=1)] = P(R=1,W=1)**,

**E_{P(R,S)}[w] = P(W=1)**.

Lấy tỷ số hai trung bình thu được hậu nghiệm. Tỷ số trên số mẫu hữu hạn **không nhất thiết không chệch**, nhưng dưới các điều kiện thông thường sẽ **nhất quán** khi N tăng và P(W=1)>0.

### 7.4. Hạn chế của likelihood weighting

Phương pháp có thể hoạt động kém khi:

- Nhiều biến bằng chứng cùng xuất hiện, làm tích các xác suất điều kiện trở nên **rất nhỏ**.
- Phân phối sinh tạo nhiều cấu hình **không tương thích hoặc rất ít phù hợp** với bằng chứng, khiến phần lớn trọng số gần bằng 0.
- Bằng chứng nằm “đầu nguồn” hoặc tạo tương quan mạnh mà quá trình sinh các biến chưa quan sát không thích ứng được.

Khi đó, vài mẫu có trọng số cao có thể chi phối toàn bộ ước lượng. Ta cần đo mức **phân tán trọng số** thay vì chỉ nhìn vào số mẫu N.

## 8. Importance sampling: khung tổng quát

### 8.1. Từ phân phối đích sang phân phối đề xuất

Giả sử muốn tính kỳ vọng theo phân phối đích **p(x)** nhưng khó lấy mẫu trực tiếp. Ta chọn phân phối **đề xuất (proposal)** **q(x)** dễ lấy mẫu hơn, với điều kiện:

**q(x) > 0 ở mọi x mà p(x)f(x) đóng góp khác 0**.

Khi đó:

**E_p[f(X)] = E_q[f(X) × p(X)/q(X)]**,

nếu tích phân/kỳ vọng tồn tại thích hợp. Hệ số:

**w(x) = p(x)/q(x)**

được gọi là **importance weight**.

Nếu cần hậu nghiệm p(x|e) nhưng chỉ biết phân phối chung chưa chuẩn hóa:

**p(x|e) ∝ p(x,e)**,

ta có thể lấy mẫu xᵢ ~ q(x) rồi tính trọng số chưa chuẩn hóa:

**w̃ᵢ = p(xᵢ,e)/q(xᵢ)**.

Ước lượng hậu nghiệm theo **self-normalized importance sampling (SNIS)**:

**E[f(X)|e] ≈ Σᵢ w̃ᵢ f(xᵢ) / Σᵢ w̃ᵢ**.

Nếu tổng trọng số bằng 0 thì không tính được tỷ số; cần xem lại bằng chứng, khả năng xảy ra theo mô hình và proposal.

### 8.2. Likelihood weighting là một trường hợp đặc biệt

Trong mạng mưa, chọn:

**q(R,S) = P(R,S)**.

Phân phối đích chưa chuẩn hóa khi W=1:

**P(R,S,W=1) = P(R,S)P(W=1|R,S)**.

Vì thế:

**w̃(R,S) = P(R,S,W=1) / q(R,S) = P(W=1|R,S)**.

Đó chính là trọng số của likelihood weighting.

Nếu bằng chứng rất hiếm, ta có thể thiết kế q ưu tiên những vùng có **P(x,e)** lớn hơn, miễn là tính được tỷ số thích hợp và bảo đảm **không bỏ sót vùng có đóng góp xác suất**.

### 8.3. Tránh nhầm thiên lệch và phương sai

Importance sampling không tự bảo đảm phương sai nhỏ hơn. Nếu q đặt quá ít xác suất lên những vùng quan trọng của phân phối đích, vài mẫu sẽ có trọng số cực lớn. Ước lượng có thể dao động mạnh, thậm chí có phương sai vô hạn trong những tình huống nhất định.

Đối với SNIS, do mẫu số cũng là một đại lượng ước lượng ngẫu nhiên, kết quả ở N hữu hạn nói chung có **thiên lệch hữu hạn mẫu**, dù có thể nhất quán khi tăng N. Không nên gọi tỷ số trọng số “hoàn toàn không chệch” chỉ vì từng tổng riêng lẻ có kỳ vọng đúng.

### 8.4. Effective sample size của trọng số

Với các trọng số **không âm**, một chỉ số thường dùng là:

**ESS_w = (Σᵢ wᵢ)² / Σᵢ wᵢ²**.

Nếu mọi trọng số bằng nhau và khác 0, **ESS_w = N**. Nếu chỉ một trọng số chi phối, ESS_w tiến gần 1.

Ví dụ với trọng số **[1,1,1,1]**, ESS_w = 4. Với **[1,0,0,0]**, ESS_w = 1.

Đây là **chỉ báo phân tán trọng số**, không phải một phép biến đổi luôn cho sai số chuẩn chính xác của mọi đại lượng f. Một bộ mẫu có ESS_w tương đối cao vẫn có thể đánh giá sai nếu proposal bỏ sót vùng quan trọng, mô hình sai hoặc số mẫu còn ít.

Nếu trọng số là tích nhiều số rất nhỏ, nên tính trong **log-space** rồi chuẩn hóa bằng phép toán số học ổn định như **log-sum-exp** để giảm nguy cơ underflow.

## 9. MCMC: lấy mẫu bằng chuỗi Markov

### 9.1. Khác gì với importance sampling?

Các phương pháp ở trên thường sinh mẫu **độc lập từ một phân phối đề xuất** rồi lọc hoặc gán trọng số. **Markov chain Monte Carlo (MCMC)** tạo một chuỗi trạng thái:

**X₀ → X₁ → X₂ → …**

trong đó phân phối của **X_{t+1}** phụ thuộc vào **X_t** theo một **kernel chuyển tiếp**.

Mục tiêu là xây dựng chuỗi có **phân phối dừng (stationary distribution)** bằng phân phối muốn lấy mẫu, thường là **posterior**. Khi có điều kiện phù hợp để chuỗi hội tụ và được khảo sát đủ lâu, trung bình của các mẫu theo chuỗi có thể ước lượng kỳ vọng hậu nghiệm.

**Mẫu MCMC thường có tương quan**. Có N bước chuỗi không đồng nghĩa N mẫu độc lập, nên không được áp dụng máy móc SE của mẫu i.i.d. với N.

### 9.2. Gibbs sampling

**Gibbs sampling** là một phương pháp MCMC. Ta luân phiên lấy mẫu từng biến theo phân phối có điều kiện của nó khi biết những biến còn lại và bằng chứng.

Với mạng mưa, quan sát **W=1** và cần lấy mẫu từ **P(R,S|W=1)**. Một vòng Gibbs gồm:

1. Giữ S hiện tại, sinh R mới từ **P(R | S,W=1)**.
2. Giữ R mới, sinh S mới từ **P(S | R,W=1)**.
3. Lưu trạng thái (R,S) sau vòng nếu thuộc phần muốn thống kê.
4. Lặp lại.

**Bằng chứng W=1 luôn được cố định**, không lấy mẫu W lại trong quá trình Gibbs.

Công thức tính R khi biết S=s và W=1:

**P(R=1 | S=s,W=1) = A₁ / (A₁ + A₀)**,

với:

**A₁ = P(R=1) P(S=s | R=1) P(W=1 | R=1,S=s)**,

**A₀ = P(R=0) P(S=s | R=0) P(W=1 | R=0,S=s)**.

Tương tự, khi biết R=r và W=1:

**P(S=1 | R=r,W=1) = B₁ / (B₁+B₀)**,

trong đó:

**B₁ = P(S=1|R=r)P(W=1|R=r,S=1)**,

**B₀ = P(S=0|R=r)P(W=1|R=r,S=0)**.

Các mẫu sau thời gian ổn định được dùng để tính tỷ lệ **R=1**.

### 9.3. Vì sao cần burn-in và kiểm tra hội tụ?

Nếu khởi tạo chuỗi ở trạng thái không đại diện cho hậu nghiệm, các bước đầu có thể chịu ảnh hưởng mạnh từ điểm khởi tạo. Người thực hành thường bỏ một số mẫu đầu, gọi là **warm-up/burn-in**.

Nhưng việc bỏ 1.000 hay 10.000 bước đầu **không tự chứng minh chuỗi đã hội tụ**. Cần quan sát:

- **Trace plot**: giá trị của thống kê theo số bước có bị mắc kẹt lâu một vùng không?
- **Nhiều chuỗi độc lập khởi tạo khác nhau**: chúng có đi đến phân phối tương tự không?
- **Autocorrelation** và **ESS_MCMC**: số thông tin tương đương mẫu độc lập ít hơn bao nhiêu?
- Các chỉ số hội tụ như **R-hat** trong quy trình nhiều chuỗi, khi có thư viện và thiết kế phù hợp.
- Kết quả có ổn định khi kéo dài số bước hoặc thay đổi khởi tạo không?

Nếu chuỗi khó đi qua những vùng có hậu nghiệm cao tách biệt, nó có thể **trộn chậm (poor mixing)** và một ước lượng có vẻ ổn định nhưng sai.

### 9.4. Effective sample size của MCMC khác ESS trọng số

Một biểu thức trực giác cho số mẫu hiệu dụng theo **tự tương quan** của một chuỗi dừng là:

**ESS_MCMC ≈ N / [1 + 2 Σ_{k≥1} ρ_k]**,

trong đó ρ_k là tự tương quan ở độ trễ k, và tổng được hiểu theo các điều kiện thích hợp.

Đây là khái niệm khác với:

**ESS_w = (Σw)² / Σw²** của importance sampling.

- **ESS_w** phản ánh mức chênh lệch trọng số của mẫu có trọng số.
- **ESS_MCMC** phản ánh lượng thông tin bị giảm do phụ thuộc tuần tự trong chuỗi.

Không được lấy công thức ESS_w rồi dùng trực tiếp cho mẫu Gibbs **không có trọng số** để kết luận về sự độc lập của chuỗi; khi đó mọi trọng số bằng nhau và ESS_w=N, dù mẫu có thể tương quan mạnh.

### 9.5. Metropolis–Hastings và phạm vi MCMC

Trong những bài toán khó lấy trực tiếp các phân phối có điều kiện của Gibbs, có thể dùng **Metropolis–Hastings (MH)**: đề xuất một trạng thái mới x′ rồi chấp nhận theo một xác suất phụ thuộc tỷ số phân phối đích và proposal.

Với target chưa chuẩn hóa **π(x)** và proposal **q(x′|x)**, xác suất chấp nhận điển hình là:

**α(x,x′) = min{1, [π(x′)q(x|x′)] / [π(x)q(x′|x)]}**,

khi các đại lượng trong tỷ số được xác định và proposal thỏa những điều kiện cần thiết. Tỷ lệ chuẩn hóa của π thường triệt tiêu.

Một chuỗi MH từ chối đề xuất sẽ **ở lại trạng thái cũ**; trạng thái bị lặp cũng là một phần của chuỗi mẫu. Không tự xóa hết các bước lặp và coi phần còn lại là những mẫu độc lập. Với proposal không hợp lý, tỷ lệ chấp nhận quá thấp hoặc các bước quá nhỏ có thể làm chuỗi trộn chậm.

## 10. So sánh các phương pháp theo điều kiện sử dụng

| Phương pháp | Cách sinh mẫu | Xử lý bằng chứng E=e | Điểm mạnh | Rủi ro chính |
| --- | --- | --- | --- | --- |
| **Prior sampling** | Sinh từ phân phối chung P(X) | Chưa điều kiện hóa | Đơn giản; kiểm thử mô hình sinh và tính đại lượng vô điều kiện | Không trực tiếp giải truy vấn posterior |
| **Rejection sampling** | Sinh từ P(X), bỏ mẫu sai E | Giữ đúng các mẫu E=e | Dễ cài đặt, trực quan | Bằng chứng hiếm làm tỷ lệ giữ thấp |
| **Likelihood weighting** | Sinh biến chưa quan sát; cố định evidence | Gán trọng số likelihood của evidence | Không loại bỏ toàn bộ mẫu không khớp | Trọng số suy biến khi nhiều evidence hoặc phụ thuộc mạnh |
| **Importance sampling** | Sinh từ proposal q | Dùng tỷ số target/proposal | Có thể tập trung vào vùng posterior quan trọng | Khó chọn q tốt; trọng số lớn, phương sai cao |
| **Gibbs / MCMC** | Sinh chuỗi trạng thái theo conditional/kernel | Giữ evidence cố định trong phân phối target | Hữu ích khi hậu nghiệm khó lấy mẫu độc lập | Mẫu tương quan; hội tụ và mixing khó đánh giá |
| **Suy luận chính xác** | Cộng/khử biến hoặc thuật toán chính xác thích hợp | Tính trực tiếp P(Q,E)/P(E) | Không có sai số Monte Carlo | Có thể tốn thời gian/bộ nhớ lớn |

Không có một phương pháp luôn thắng ở mọi bài toán. Cần xem cấu trúc mô hình, số chiều, độ hiếm của bằng chứng, mức độ tương quan giữa các biến và yêu cầu thời gian trả lời.

## 11. Python thực hành: bốn cách trả lời cùng một truy vấn

Mã dưới đây dùng **thư viện chuẩn Python**. Nó tính trước hậu nghiệm chính xác từ bốn cấu hình để làm mốc, rồi ước lượng bằng **rejection sampling**, **likelihood weighting** và **Gibbs sampling**.

Các ước lượng số được tạo ra khi chạy với seed đã chọn; chúng có thể dao động quanh hậu nghiệm chính xác. Không nên chờ các phương pháp cho cùng một số sau 20.000 mẫu.

~~~python
from random import Random


def p_r(r):
    """P(R=r), r thuộc {False, True}."""
    return 0.20 if r else 0.80


def p_s_true_given_r(r):
    """P(S=True | R=r)."""
    return 0.10 if r else 0.40


def p_s_given_r(s, r):
    p_true = p_s_true_given_r(r)
    return p_true if s else (1.0 - p_true)


def p_w_true_given_rs(r, s):
    """P(W=True | R=r, S=s)."""
    table = {
        (True, True): 0.99,
        (True, False): 0.80,
        (False, True): 0.90,
        (False, False): 0.05,
    }
    return table[(r, s)]


def draw_prior(rng):
    """Lấy một cấu hình (R,S,W) từ mạng Bayes."""
    r = rng.random() < p_r(True)
    s = rng.random() < p_s_true_given_r(r)
    w = rng.random() < p_w_true_given_rs(r, s)
    return r, s, w


def exact_posterior():
    """Liệt kê tất cả trạng thái ẩn để đối chiếu."""
    numerator = 0.0
    denominator = 0.0
    for r in (False, True):
        for s in (False, True):
            joint = (
                p_r(r)
                * p_s_given_r(s, r)
                * p_w_true_given_rs(r, s)
            )
            denominator += joint
            if r:
                numerator += joint
    return numerator / denominator


def rejection_sampling(n, seed=123):
    rng = Random(seed)
    accepted = 0
    rainy = 0

    for _ in range(n):
        r, s, w = draw_prior(rng)
        if w:  # Chỉ giữ mẫu khớp W=True.
            accepted += 1
            rainy += int(r)

    if accepted == 0:
        return None, 0

    return rainy / accepted, accepted


def likelihood_weighting(n, seed=456):
    rng = Random(seed)
    sum_weights = 0.0
    sum_squared_weights = 0.0
    weighted_rain = 0.0

    for _ in range(n):
        # Sinh R, S theo prior; W là evidence nên không sinh.
        r = rng.random() < p_r(True)
        s = rng.random() < p_s_true_given_r(r)

        w = p_w_true_given_rs(r, s)
        sum_weights += w
        sum_squared_weights += w * w
        if r:
            weighted_rain += w

    if sum_weights == 0.0:
        return None, 0.0

    estimate = weighted_rain / sum_weights
    ess_weights = (
        sum_weights * sum_weights / sum_squared_weights
    )
    return estimate, ess_weights


def gibbs_sampling(n, burn_in=2000, seed=789):
    """Gibbs cho P(R,S | W=True), giữ W cố định."""
    rng = Random(seed)
    r = False
    s = False
    rainy_after_burn_in = 0

    for step in range(n + burn_in):
        # Lấy R từ P(R | S=s, W=True).
        a1 = (
            p_r(True)
            * p_s_given_r(s, True)
            * p_w_true_given_rs(True, s)
        )
        a0 = (
            p_r(False)
            * p_s_given_r(s, False)
            * p_w_true_given_rs(False, s)
        )
        prob_r_true = a1 / (a1 + a0)
        r = rng.random() < prob_r_true

        # Lấy S từ P(S | R=r, W=True).
        b1 = (
            p_s_given_r(True, r)
            * p_w_true_given_rs(r, True)
        )
        b0 = (
            p_s_given_r(False, r)
            * p_w_true_given_rs(r, False)
        )
        prob_s_true = b1 / (b1 + b0)
        s = rng.random() < prob_s_true

        if step >= burn_in:
            rainy_after_burn_in += int(r)

    return rainy_after_burn_in / n


N = 20_000

print("Exact:", round(exact_posterior(), 6))

reject_est, accepted = rejection_sampling(N)
print(
    "Rejection:",
    round(reject_est, 6) if reject_est is not None else None,
    "accepted =", accepted,
)

weighted_est, ess_w = likelihood_weighting(N)
print(
    "Likelihood weighting:",
    round(weighted_est, 6)
    if weighted_est is not None else None,
    "weight ESS =", round(ess_w, 1),
)

gibbs_est = gibbs_sampling(N, burn_in=2_000)
print("Gibbs:", round(gibbs_est, 6))
~~~

### 11.1. Cách đọc kết quả

Kết quả **Exact** phải gần:

**0,344262...**.

Các dòng khác là ước lượng ngẫu nhiên. Khi chạy 20.000 mẫu:

- **Rejection** thường chỉ có một phần trong 20.000 mẫu được giữ; số accepted dự kiến khoảng **20.000×0,4758 = 9.516**.
- **Likelihood weighting** dùng cả 20.000 mẫu R,S với trọng số và báo **ESS_w**, thường thấp hơn N nếu trọng số không đều.
- **Gibbs** dùng 2.000 bước warm-up rồi thống kê 20.000 trạng thái sau đó. Kết quả chịu ảnh hưởng của sự phụ thuộc theo chuỗi.

**Không sử dụng con số ESS_w ở dòng likelihood weighting để suy ra ESS_MCMC của Gibbs.** Mã Gibbs chỉ minh họa phép cập nhật, chưa triển khai phân tích trace, tự tương quan và kiểm tra hội tụ nhiều chuỗi. Những chẩn đoán này cần được bổ sung nếu dùng MCMC cho kết luận đáng tin.

### 11.2. Vì sao dùng ba seed khác nhau?

Các bộ tạo số ngẫu nhiên **Random(seed)** giúp chạy lại phương pháp với cùng dữ liệu và seed thường thu được cùng kết quả trên môi trường tương thích. Dùng seed khác nhau tránh vô tình dựa vào một chuỗi số chung không được thiết kế để so sánh có kiểm soát.

Một seed **không chứng minh thuật toán đúng**. Để đánh giá sai số, nên thử nhiều seed độc lập, tăng N, và khi có thể so sánh với kết quả chính xác trên các bài toán nhỏ.

### 11.3. Code tính đúng khác code lấy mẫu

Trong **exact_posterior()**, mã liệt kê bốn cấu hình (R,S) và cộng xác suất có trọng số. Đó là **suy luận chính xác**, không có nhiễu Monte Carlo.

Trong **rejection_sampling()**, mỗi vòng sinh đầy đủ (R,S,W), dùng một chỉ thị W để loại mẫu.

Trong **likelihood_weighting()**, W cố định; trọng số phản ánh xác suất của bằng chứng đối với R,S đã sinh.

Trong **gibbs_sampling()**, cập nhật R và S bằng những phân phối điều kiện đã chuẩn hóa **khi W=True**. Mẫu sau cập nhật không độc lập, khác về bản chất với các mẫu proposal của rejection/likelihood weighting.

## 12. Kiểm tra sai số, tốc độ và chất lượng mẫu

### 12.1. Sai số tuyệt đối trên bài toán có nghiệm chính xác

Nếu biết giá trị đối chiếu **p***, ta có thể báo:

**Absolute error = |p̂ − p*|**.

Ví dụ, giả sử một lần chạy ước lượng **p̂=0,35** khi **p*=0,3443**:

**|0,35−0,3443| = 0,0057**.

Nhưng một lần chạy có sai số nhỏ có thể chỉ do may mắn. Cần đo **phân phối sai số qua nhiều seed** và số mẫu khác nhau, không chọn seed cho kết quả đẹp nhất.

### 12.2. Độ chính xác so với ngân sách tính

Một bản báo cáo thực nghiệm nên có:

| Phương pháp | Số mẫu sinh / bước | Số mẫu hữu ích / ESS phù hợp | Ước lượng posterior | Sai số với exact | Thời gian |
| --- | ---: | --- | ---: | ---: | ---: |
| Rejection | N | N_accepted | p̂ | \|p̂−p*\| | … |
| Likelihood weighting | N | ESS_w | p̂ | \|p̂−p*\| | … |
| Gibbs | warm-up + N | ESS_MCMC nếu đo được | p̂ | \|p̂−p*\| | … |

Không nên kết luận chỉ từ **thời gian trên 10.000 bước** nếu một phương pháp có phần lớn mẫu bị loại và phương pháp khác có mẫu tương quan. Một so sánh hữu ích hơn là **thời gian để đạt mức sai số mong muốn**, trong ngân sách đo có quy định rõ.

Khi benchmark, giữ cố định:

- Mạng xác suất, tham số và truy vấn.
- Cấu hình máy, phiên bản phần mềm, quy tắc tính thời gian.
- Tiêu chí dừng, số lần lặp, khởi tạo, burn-in nếu là MCMC.
- Cách tính sai số và báo cáo các lần thất bại.

### 12.3. Theo dõi kết quả khi tăng N

Chạy với N tăng dần, chẳng hạn:

**N ∈ {100, 1.000, 10.000, 100.000}**.

Với nhiều seed, vẽ hoặc lập bảng p̂ theo N. Đối với rejection/likelihood weighting, mong đợi kết quả tiến gần p* khi điều kiện thống kê phù hợp. Với MCMC, phải kiểm tra thêm khả năng trộn và tự tương quan; một chuỗi dài nằm kẹt một vùng có thể không khắc phục bằng cách chỉ nhân N.

### 12.4. Mẫu độc lập, mẫu có trọng số và mẫu tương quan

Ba kiểu dữ liệu cho **ba cách đánh giá sai số**:

1. **Mẫu i.i.d. Bernoulli hậu nghiệm:** dùng công thức SE tỷ lệ nếu điều kiện xấp xỉ phù hợp.
2. **Importance sampling:** ước lượng là **tỷ số tổng có trọng số**, cần phương pháp ước lượng phương sai phù hợp cho trọng số và hàm truy vấn; ESS_w là chỉ báo, không tự thay thế tính SE.
3. **MCMC:** cần tính đến **autocorrelation/ESS_MCMC**, kiểm tra trộn và bất định của chuỗi.

Đừng gộp ba nhóm này thành “N mẫu nên sai số bằng √[p(1−p)/N]” trong mọi trường hợp.

## 13. Chọn kỹ thuật phù hợp với bài toán thực tế

### 13.1. Bằng chứng phổ biến hay hiếm?

- **Bằng chứng tương đối phổ biến:** rejection sampling đơn giản và dễ kiểm thử.
- **Bằng chứng hiếm hoặc nhiều bằng chứng:** thử likelihood weighting hoặc importance sampling có proposal tốt; theo dõi phân tán trọng số.
- **Hậu nghiệm rất phức tạp, có nhiều biến liên quan:** cân nhắc MCMC, nhưng phải kiểm tra convergence/mixing và thời gian cần thiết.

Ví dụ hệ thống chẩn đoán lỗi sản phẩm muốn tính **P(lỗi thiết bị | cảnh báo hiếm)**. Nếu cảnh báo rất hiếm trong dữ liệu sinh, prior sampling rồi lọc có thể tốn quá nhiều mẫu. Tuy nhiên, chọn MCMC không bảo đảm tự động tốt hơn; nếu hậu nghiệm có nhiều vùng tách rời, chuỗi cũng có thể trộn rất chậm.

### 13.2. Nhiều bước thời gian và quan sát mới

Với hệ thống theo dõi trạng thái qua thời gian, ví dụ **tình trạng máy theo chuỗi cảm biến**, phân phối thay đổi sau mỗi quan sát. Các phương pháp **Sequential Monte Carlo (SMC)** hay **particle filter** thường được xem xét: mỗi “hạt” biểu diễn một giả thuyết trạng thái có trọng số; cập nhật quan sát, có thể **resample** để tập trung tài nguyên vào những hạt thích hợp.

Resampling giúp giảm mức suy biến trọng số nhưng có thể gây **mất đa dạng hạt**. Đây là một hướng mở rộng, không phải một tên gọi khác của rejection sampling hay Gibbs.

### 13.3. Tích hợp với học máy

Suy luận gần đúng có thể tham gia vào:

- **Học tham số Bayes:** lấy mẫu tham số θ từ posterior P(θ|D) sau khi quan sát dữ liệu D.
- **Dự đoán có tích phân bất định:** ước lượng **P(y|x,D) = ∫ P(y|x,θ) P(θ|D)dθ** bằng trung bình trên các θ được lấy mẫu.
- **Mô hình đồ thị xác suất:** suy luận biến ẩn khi chỉ quan sát một phần dữ liệu.
- **Kiểm thử mô hình sinh:** lấy mẫu từ mô hình và đối chiếu đặc trưng của dữ liệu sinh với dữ liệu thực.

Cần phân biệt **suy luận với tham số mô hình đã biết** (như ví dụ mưa) và **học tham số từ dữ liệu**. Kỹ thuật lấy mẫu cũng được dùng trong học máy để huấn luyện, bootstrap hoặc đánh giá; không phải mọi hình thức “random sampling” đều là **Monte Carlo posterior inference**.

Trong triển khai, ngoài sai số lấy mẫu phải kiểm tra **chất lượng mô hình**, **tỷ lệ nền**, **dịch chuyển phân phối dữ liệu**, **độ phù hợp của bằng chứng** và yêu cầu thời gian trả lời.

## 14. Những lỗi thường gặp

| Nhầm lẫn hoặc lỗi | Tại sao nguy hiểm? | Cách khắc phục |
| --- | --- | --- |
| Dùng prior sampling rồi báo P(R) như P(R|W) | Không điều kiện hóa theo bằng chứng | Lọc, gán trọng số hoặc sinh từ posterior |
| Rejection không có mẫu được giữ nhưng trả 0 | Biến “không ước lượng được” thành xác suất bằng 0 | Báo không có ước lượng, tăng mẫu hoặc đổi phương pháp |
| Bằng chứng hiếm nhưng chỉ báo N_generated | Mẫu thực sự có ích có thể gần 0 | Báo N_accepted và acceptance rate |
| Likelihood weighting nhưng quên nhân trọng số | Ước lượng phân phối sinh, không phải hậu nghiệm | Tính tỷ số tổng trọng số |
| Chọn proposal q bỏ sót vùng target | Không thể sửa phần xác suất bị bỏ sót bằng trọng số | Đảm bảo điều kiện support của q |
| Trọng số cực nhỏ bị underflow | Tổng trọng số có thể thành 0 sai về số học | Dùng log-weight, log-sum-exp |
| Chỉ một mẫu có trọng số lớn | ESS_w thấp, ước lượng dao động | Cải thiện proposal và giám sát trọng số |
| Coi N mẫu Gibbs là N mẫu độc lập | Đánh giá quá thấp sai số Monte Carlo | Kiểm tra autocorrelation/ESS_MCMC |
| Bỏ burn-in rồi khẳng định đã hội tụ | Chuỗi có thể vẫn kẹt vùng phân phối | Chạy nhiều chuỗi, chẩn đoán và kéo dài nếu cần |
| MH chỉ giữ đề xuất được chấp nhận | Thay đổi cách thống kê chuỗi và làm sai ý nghĩa | Ghi cả bước ở lại trạng thái cũ |
| Dùng SE Bernoulli i.i.d. cho SNIS/MCMC | Khoảng sai số có thể quá hẹp | Dùng đánh giá bất định phù hợp từng phương pháp |
| Tăng số mẫu để sửa tham số mô hình sai | Sai số mô hình không giảm khi N tăng | Đánh giá lại giả định, dữ liệu và tham số |
| Thay seed cho đến khi kết quả gần “đáp án đẹp” | Thiên lệch báo cáo thực nghiệm | Báo nhiều seed với quy tắc chọn trước |
| So sánh thời gian mà bỏ khâu tiền xử lý đắt | Ưu ái một phương pháp không công bằng | Báo rõ chi phí khởi tạo và suy luận |
| Quên rằng P(E)=0 | Mẫu số posterior không xác định theo phép chia thông thường | Kiểm tra mô hình bằng chứng; với biến liên tục dùng mật độ/phương pháp phù hợp |

## 15. Quy trình tự kiểm khi dùng Monte Carlo

Trước khi đưa một ước lượng xác suất vào báo cáo hoặc hệ thống AI:

1. **Định nghĩa truy vấn:** điều gì đang được ước lượng, với bằng chứng nào và ở thời điểm nào?
2. **Định nghĩa mô hình:** những biến nào, quan hệ phụ thuộc nào, tham số lấy từ đâu?
3. **Thử bài toán nhỏ:** nếu liệt kê được, tính exact để kiểm tra công thức và mã.
4. **Chọn phương pháp:** prior sampling cho vô điều kiện, rejection hoặc weighting cho evidence, MCMC khi cần.
5. **Kiểm tra đúng phân phối:** các mẫu sinh từ prior, proposal hay posterior? Nếu có trọng số, đã chuẩn hóa đúng chưa?
6. **Theo dõi lượng thông tin:** N_accepted, ESS_w hoặc ESS_MCMC tùy phương pháp, không chỉ N.
7. **Kiểm soát sai số:** nhiều seed, tăng số mẫu, chẩn đoán MCMC và bất định thống kê phù hợp.
8. **Ghi chi phí:** thời gian xử lý, số lượt tính likelihood, bộ nhớ, tiền xử lý, giới hạn thời gian.
9. **Kiểm tra ca khó:** evidence hiếm, giá trị gần 0/1, bằng chứng mâu thuẫn, không có mẫu chấp nhận.
10. **Diễn giải cẩn thận:** kết quả là ước lượng **theo mô hình đã giả định**, không phải một khẳng định chắc chắn về thế giới thực.

## 16. Bài tập tự luyện

### Bài 1 — Ước lượng tỷ lệ Monte Carlo

Một mô hình sinh 5.000 mẫu **độc lập**, trong đó 1.100 mẫu thỏa sự kiện A.

a. Tính P̂(A).  
b. Ước lượng SE theo công thức Bernoulli.  
c. Để giảm SE khoảng một nửa, cần tăng N từ 5.000 lên khoảng bao nhiêu mẫu, giả sử phương sai gần như không đổi?

### Bài 2 — Rejection sampling và bằng chứng hiếm

Bạn muốn ước lượng **P(Q|E)** với **P(E)=0,02**, sử dụng rejection sampling.

a. Nếu tạo 20.000 mẫu prior, dự kiến giữ được bao nhiêu mẫu?  
b. Muốn có trung bình 2.000 mẫu được chấp nhận, cần sinh khoảng bao nhiêu mẫu?  
c. Nếu chạy và không có mẫu nào thỏa E, có nên trả xác suất bằng 0 không?

### Bài 3 — Tính hậu nghiệm bằng likelihood weighting

Có năm mẫu biến ẩn như sau:

| Mẫu | Q=1? | Trọng số |
| --- | --- | ---: |
| 1 | Có | 0,7 |
| 2 | Không | 0,2 |
| 3 | Có | 0,4 |
| 4 | Không | 0,1 |
| 5 | Có | 0,6 |

a. Tính ước lượng xác suất hậu nghiệm của Q=1.  
b. Nếu bỏ qua trọng số, tỷ lệ Q=1 là bao nhiêu? Vì sao không dùng tỷ lệ này để trả lời truy vấn có điều kiện?  
c. Tính ESS_w từ năm trọng số trên.

### Bài 4 — Phân biệt hai ESS

Hai thử nghiệm đều tạo 10.000 giá trị:

- **Thử nghiệm A**: 10.000 mẫu proposal độc lập, nhưng vài mẫu có trọng số lớn.
- **Thử nghiệm B**: 10.000 bước Gibbs không dùng trọng số, nhưng các trạng thái lặp lại nhiều lần và có tương quan mạnh.

a. Nên xem xét loại ESS nào cho A và B?  
b. Vì sao không được kết luận thử nghiệm B có 10.000 mẫu độc lập chỉ vì mọi trọng số bằng nhau?  
c. Với B, đề xuất ít nhất hai bước chẩn đoán.

### Bài 5 — Tính đúng mạng mưa

Sử dụng mạng mưa ở mục 4 với **P(R=1)=0,20**, **P(S=1|R=1)=0,10**, **P(S=1|R=0)=0,40**, và bảng P(W=1|R,S) đã cho.

a. Tính P(W=1,R=1).  
b. Tính P(W=1).  
c. Suy ra P(R=1|W=1).  
d. Khi dùng likelihood weighting, một mẫu **R=0,S=0** mang trọng số bao nhiêu?

### Bài 6 — Đọc báo cáo thuật toán

Một nhóm công bố kết quả:

- Rejection: sinh 100.000 mẫu, chấp nhận 80 mẫu, ước lượng posterior = 0,60.
- Importance sampling: sinh 5.000 mẫu, ESS_w = 35, ước lượng posterior = 0,45.
- Gibbs: 50.000 vòng, không công bố burn-in, trace, autocorrelation hay nhiều chuỗi, ước lượng posterior = 0,52.

a. Có thể khẳng định phương pháp nào chính xác nhất chỉ từ ba dòng này không?  
b. Nêu ít nhất một rủi ro riêng của mỗi phương pháp.  
c. Đề xuất các thông tin cần báo cáo thêm để so sánh đáng tin cậy.

---

## 17. Đáp án tự đối chiếu

**Bài 1.**

- a. **P̂(A)=1.100/5.000=0,22**.
- b. **SE≈√[0,22×0,78/5.000]≈0,00586**.
- c. Để SE giảm một nửa, tăng số mẫu lên **4 lần**, tức khoảng **20.000 mẫu**.

**Bài 2.**

- a. Số mẫu được giữ kỳ vọng **20.000×0,02=400**.
- b. N≈2.000/0,02=**100.000 mẫu**.
- c. **Không**. Không có mẫu chấp nhận thì mẫu số bằng 0, chưa thể đưa ra ước lượng. Cần tăng mẫu hoặc dùng kỹ thuật khác.

**Bài 3.**

- a. Tổng trọng số **0,7+0,2+0,4+0,1+0,6=2,0**. Tổng trọng số của mẫu Q=1 là **0,7+0,4+0,6=1,7**. Ước lượng **1,7/2,0=0,85**.
- b. Tỷ lệ không trọng số là **3/5=0,60**, chỉ phản ánh mẫu theo proposal; không phản ánh đúng việc mẫu nào phù hợp với evidence hơn.
- c. Tổng bình phương trọng số **0,49+0,04+0,16+0,01+0,36=1,06**; **ESS_w=(2,0)²/1,06≈3,77**.

**Bài 4.**

- a. A: **ESS_w** theo độ phân tán trọng số. B: **ESS_MCMC** theo tự tương quan.
- b. Mẫu Gibbs có quan hệ phụ thuộc giữa các thời điểm, không độc lập chỉ vì không gán trọng số; công thức ESS_w lúc này không đo được mức giảm thông tin do autocorrelation.
- c. Kiểm tra **trace plot**, **nhiều chuỗi với điểm khởi tạo khác nhau**, **autocorrelation/ESS_MCMC** hoặc chỉ số hội tụ thích hợp; xem độ ổn định khi kéo dài chuỗi.

**Bài 5.**

- a. **P(R=1,W=1) = 0,20×0,10×0,99 + 0,20×0,90×0,80 = 0,0198+0,1440=0,1638**.
- b. **P(W=1) = 0,1638 + 0,80×0,40×0,90 + 0,80×0,60×0,05 = 0,1638+0,2880+0,0240=0,4758**.
- c. **P(R=1|W=1)=0,1638/0,4758≈0,3443**.
- d. **w=P(W=1|R=0,S=0)=0,05**.

**Bài 6.**

- a. **Không**. Số mẫu tạo ra, giá trị ước lượng và ESS riêng lẻ chưa chứng minh độ chính xác. Không có giá trị đối chiếu, độ bất định và chẩn đoán MCMC; mỗi phương pháp có cơ chế sai số khác nhau.
- b. Rejection: chỉ **80 mẫu chấp nhận** nên ước lượng dễ dao động. Importance sampling: **ESS_w=35** trên 5.000 mẫu cho thấy trọng số có thể tập trung mạnh. Gibbs: có thể chưa hội tụ hoặc trộn chậm; 50.000 vòng không chứng minh được chất lượng.
- c. Cần báo thêm **nhiều lần chạy/seed**, thời gian thực, số mẫu hữu ích, độ bất định thích hợp, thống kê trọng số, trace/autocorrelation và nhiều chuỗi MCMC. Nếu có thể, kiểm thử trên bài toán nhỏ có exact và bài khó đại diện.

## 18. Ghi nhớ

- **Monte Carlo** dùng mẫu để ước lượng xác suất hoặc kỳ vọng; sai số do số mẫu hữu hạn không đồng nghĩa mô hình sai.
- **Prior sampling** sinh từ phân phối chung, không tự tạo mẫu hậu nghiệm.
- **Rejection sampling** lọc mẫu theo evidence, trực quan nhưng kém hiệu quả nếu bằng chứng hiếm.
- **Likelihood weighting** cố định evidence và gán trọng số; **importance sampling** tổng quát hóa bằng tỷ số giữa target và proposal.
- **MCMC** tạo mẫu có tương quan qua chuỗi Markov; **Gibbs** cập nhật lần lượt từng biến theo phân phối có điều kiện.
- **ESS_w** và **ESS_MCMC** đo hai nguyên nhân khác nhau làm giảm thông tin hữu ích; không thay thế được cho nhau.
- Muốn so sánh phương pháp, phải xem **độ chính xác, số mẫu hữu ích, bất định, thời gian và tính phù hợp của mô hình**.

Trước khi tin một xác suất được trả về từ Monte Carlo, hãy hỏi: **Mẫu được sinh từ phân phối nào? Bằng chứng đã được xử lý ra sao? Có bao nhiêu thông tin hiệu dụng? Sai số và khả năng hội tụ đã được kiểm tra chưa?**
