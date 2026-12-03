# Quy hoạch động theo giá trị và ranh giới giả đa thức

Quy hoạch động thường được mô tả bằng số trạng thái và số phép chuyển. Tuy nhiên, với bài toán số học tổ hợp, kích thước bảng có thể phụ thuộc trực tiếp vào giá trị số của đầu vào chứ không chỉ vào số bit dùng để mã hóa đầu vào. Một thuật toán có thời gian `O(nW)` có vẻ tuyến tính theo giới hạn `W`, nhưng nếu `W` được viết bằng nhị phân thì bản thân `W` có thể lớn theo hàm mũ của độ dài biểu diễn.

Đây là ranh giới giữa thuật toán đa thức và giả đa thức. Thuật toán giả đa thức chạy trong thời gian đa thức theo các giá trị số nguyên của đầu vào, nhưng không nhất thiết đa thức theo độ dài mã hóa nhị phân của chúng. Quy hoạch động theo giá trị là một ví dụ quan trọng: nó có thể giải 0/1 Knapsack hiệu quả khi tổng giá trị nhỏ, ngay cả khi giới hạn trọng lượng rất lớn.

Trong module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, phân tích đúng độ phức tạp cần tính cả số trạng thái, độ lớn số nguyên và số bit cần đọc/ghi. Bài này trình bày DP theo trọng lượng và theo giá trị, phân tích độ phức tạp theo tổng giá trị `V`, chỉ ra vì sao `O(nV)` là giả đa thức, rồi liên hệ với bit complexity, weak/strong NP-hardness và FPTAS.

## 1. Đầu vào nhị phân và độ lớn số nguyên

Một số nguyên dương `x` có độ dài biểu diễn nhị phân:

`ℓ(x) = floor(log2 x) + 1`.

Ví dụ, số 1.000.000 chỉ cần khoảng 20 bit để biểu diễn. Một số có `b` bit có thể lớn tới `2^b-1`. Vì vậy, giá trị số `x` có thể lớn theo hàm mũ của số bit `ℓ(x)`.

Khi phân tích độ phức tạp, cần phân biệt:

- **Giá trị số:** `x`, đại lượng được dùng làm chỉ số hoặc giới hạn của bảng DP.
- **Độ dài mã hóa:** `ℓ(x)`, số bit cần để lưu đầu vào.
- **Kích thước đầu vào:** tổng số bit của tất cả số và cấu trúc dữ liệu trong instance.

Một thuật toán chạy `O(x)` bước là đa thức theo giá trị `x`, nhưng không nhất thiết đa thức theo `ℓ(x)`. Nếu `x=2^b`, thì `O(x)=O(2^b)`, là thời gian mũ theo số bit `b`.

## 2. Bài toán 0/1 Knapsack

Cho `n` món đồ. Món `i` có trọng lượng nguyên dương `w_i` và giá trị nguyên không âm `v_i`. Ba lô có sức chứa `W`. Mỗi món được chọn tối đa một lần. Mục tiêu là chọn tập `S` sao cho:

- `Σ(i∈S) w_i ≤ W`.
- Tổng giá trị `Σ(i∈S) v_i` là lớn nhất.

Đặt `V = Σ(i=1..n) v_i` là tổng giá trị của tất cả món. Ta có thể xây dựng DP theo trọng lượng hoặc DP theo giá trị. Hai cách dùng hai trục trạng thái khác nhau, và cách nào hiệu quả hơn phụ thuộc vào các số `W` và `V`.

## 3. DP theo trọng lượng

Một cách quen thuộc là đặt `dp[x]` bằng giá trị lớn nhất có thể đạt được với tổng trọng lượng chính xác `x`. Khởi tạo `dp[0]=0`, các trạng thái khác là không thể đạt; khi xử lý món `i`, cập nhật theo chiều giảm của `x` để không dùng cùng món nhiều lần:

```text
dp[0] = 0
dp[1..W] = -infinity
for each item i:
    for x from W down to w[i]:
        dp[x] = max(dp[x], dp[x - w[i]] + v[i])
answer = max(dp[x] for 0 <= x <= W)
```

Vòng lặp giảm dần bảo đảm trạng thái `dp[x-w_i]` ở vế phải chưa bị cập nhật bởi chính món `i` trong lượt hiện tại. Nếu duyệt tăng dần, thuật toán sẽ biến thành biến thể cho phép lấy một món nhiều lần.

Thời gian là `O(nW)` phép cập nhật và bộ nhớ là `O(W)` ô. Nếu `W` nhỏ, cách này rất hiệu quả. Nhưng nếu `W` có giá trị rất lớn được mã hóa bằng ít bit, bảng có thể quá lớn.

## 4. DP theo giá trị

Thay vì hỏi giá trị lớn nhất đạt được ở mỗi trọng lượng, ta hỏi trọng lượng nhỏ nhất cần có để đạt một tổng giá trị xác định.

Đặt `dp[x]` là trọng lượng nhỏ nhất của một tập món có tổng giá trị chính xác bằng `x`. Nếu không thể đạt `x`, đặt `dp[x]=∞`. Khởi tạo `dp[0]=0` và `dp[x]=∞` với mọi `x>0`.

Khi xử lý món `i`, với mỗi tổng giá trị `x≥v_i`, cập nhật:

`dp[x] = min(dp[x], dp[x-v_i] + w_i)`.

Phải duyệt `x` theo chiều giảm từ `V` về `v_i` để mỗi món chỉ được dùng một lần. Sau khi xử lý hết các món, đáp án là giá trị lớn nhất `x` sao cho `dp[x]≤W`.

```text
V = sum(v[i] for i = 1..n)
dp[0] = 0
dp[1..V] = infinity
for each item i:
    for x from V down to v[i]:
        dp[x] = min(dp[x], dp[x - v[i]] + w[i])
answer = largest x with dp[x] <= W
```

Ta không cần lập bảng theo mọi trọng lượng từ `0` đến `W`. Chỉ số lớn nhất là tổng giá trị `V`, nên thời gian là `O(nV)` phép cập nhật và bộ nhớ là `O(V)` ô.

## 5. Ví dụ DP theo giá trị

Giả sử có ba món:

| Món | Trọng lượng `w_i` | Giá trị `v_i` |
|---|---:|---:|
| A | 4 | 6 |
| B | 3 | 5 |
| C | 2 | 3 |

Sức chứa ba lô là `W=5`, tổng giá trị `V=14`. DP theo giá trị tìm trọng lượng nhỏ nhất để đạt từng tổng giá trị. Một số trạng thái sau khi xử lý đủ ba món:

| Tổng giá trị `x` | Tập món tốt nhất tương ứng | Trọng lượng nhỏ nhất | Có vừa W=5? |
|---:|---|---:|---|
| 0 | Không chọn món | 0 | Có |
| 3 | C | 2 | Có |
| 5 | B | 3 | Có |
| 6 | A | 4 | Có |
| 8 | B + C | 5 | Có |
| 9 | A + C | 6 | Không |
| 11 | A + B | 7 | Không |
| 14 | A + B + C | 9 | Không |

Giá trị lớn nhất có trọng lượng không vượt 5 là 8, đạt được bằng cách chọn B và C. DP theo giá trị tìm kết quả bằng cách quét các chỉ số `x` và lấy chỉ số lớn nhất thỏa `dp[x]≤5`.

## 6. Chọn trục DP: W hay V?

Hai cách quy hoạch động có chi phí:

| Cách DP | Số trạng thái | Thời gian | Bộ nhớ một chiều |
|---|---:|---:|---:|
| Theo trọng lượng | `W+1` | `O(nW)` | `O(W)` |
| Theo giá trị | `V+1` | `O(nV)` | `O(V)` |

Vì vậy:

- Nếu `W` nhỏ nhưng giá trị món lớn, DP theo trọng lượng thường phù hợp.
- Nếu tổng giá trị `V` nhỏ nhưng `W` rất lớn, DP theo giá trị thường phù hợp.
- Nếu cả `W` và `V` đều lớn, cả hai bảng có thể không khả thi; cần xem cấu trúc khác, meet-in-the-middle, branch-and-bound hoặc thuật toán xấp xỉ.

Không có cách nào tự động tốt hơn trong mọi instance. Cần so sánh đại lượng số thực sự được dùng làm trục bảng, không chỉ nhìn số lượng món `n`.

## 7. Vì sao O(nV) là giả đa thức?

Giả sử mỗi giá trị `v_i` được mã hóa nhị phân. Độ dài biểu diễn của `v_i` là `Θ(log(v_i+1))` bit, nhưng DP theo giá trị có số trạng thái tỷ lệ với `V = Σ(i=1..n) v_i`.

Trong trường hợp mỗi `v_i` có tối đa `b` bit, ta chỉ biết `v_i < 2^b`, nên `V < n·2^b`. Thời gian `O(nV)` có thể lên tới `O(n²·2^b)`, không phải đa thức theo `n` và `b`.

Ví dụ, nếu chỉ có một món với giá trị `v_1=2^b`, DP theo giá trị cần một mảng có hơn `2^b` vị trí dù đầu vào chỉ chứa số `v_1` với `b+1` bit. Kích thước bảng phụ thuộc giá trị số, không phụ thuộc tuyến tính vào độ dài mã hóa.

Thuật toán như vậy được gọi là **giả đa thức (pseudo-polynomial)**: thời gian đa thức theo `n` và các giá trị số nguyên, nhưng có thể là hàm mũ theo số bit của đầu vào.

## 8. Phân tích theo bit complexity

Đếm `O(nV)` phép cập nhật là phân tích theo số thao tác trên ô DP hoặc mô hình word-RAM. Trong mô hình bit, mỗi ô `dp[x]` lưu một trọng lượng có thể lớn tới `Σw_i`; độ dài số lưu trữ là `O(log(Σw_i+1))` bit.

Gọi `L` là độ dài bit lớn nhất của một số đầu vào hoặc một giá trị trung gian cần xử lý. Phép cộng và so sánh các trọng lượng có thể cần `O(L)` thao tác bit bằng thuật toán phổ thông. Một cận đơn giản cho DP theo giá trị là:

`O(nV·L)` bit operations,

và bộ nhớ bảng là `O(V·L)` bit nếu tính cả độ rộng của từng ô. Cận cụ thể có thể tinh chỉnh theo độ dài các số ở từng trạng thái, nhưng điều đó không thay đổi vấn đề chính: số ô `V+1` có thể đã là mũ theo độ dài bit của các giá trị.

Vì vậy, phân tích nên báo cáo ít nhất hai đại lượng: số trạng thái/phép chuyển theo giá trị số, và độ dài bit của các số được lưu hoặc tính toán.

## 9. Liên hệ với weakly và strongly NP-hard

Một bài toán NP-hard được gọi là **weakly NP-hard** nếu nó vẫn có thể có thuật toán giả đa thức cho các trường hợp số nguyên. 0/1 Knapsack là ví dụ kinh điển: DP theo trọng lượng `O(nW)` hoặc theo giá trị `O(nV)` là giả đa thức.

Một bài toán **strongly NP-hard** vẫn NP-hard ngay cả khi các số nguyên trong instance bị chặn bởi một đa thức theo kích thước cấu trúc đầu vào. Bài toán 3-Partition là ví dụ nổi tiếng.

Điều này giải thích vì sao một thuật toán giả đa thức có thể tồn tại cho Knapsack nhưng không được kỳ vọng cho mọi bài toán NP-hard. Nếu một bài toán strongly NP-hard có thuật toán giả đa thức tổng quát, ta có thể chuyển thành thuật toán đa thức trên các instance có số bị chặn đa thức, dẫn đến `P=NP` theo giả định chuẩn.

Không nên kết luận rằng mọi bài toán có số lớn đều strongly NP-hard, hoặc mọi DP theo giá trị đều giải được bài toán trong thời gian đa thức theo bit. Cần xác định đúng độ khó và cách mã hóa của từng bài toán.

## 10. Từ DP giả đa thức đến FPTAS cho Knapsack

DP theo giá trị chính xác có thể tốn `O(nV)` khi tổng giá trị lớn. Một cách tạo thuật toán xấp xỉ là làm co các giá trị trước khi chạy DP.

Đặt `V_max = max_i v_i` trên các món có `w_i≤W` và chọn độ chính xác `0<ε<1`. Bỏ qua món có trọng lượng lớn hơn `W` vì chúng không thể được chọn. Chọn hệ số tỷ lệ:

`K = ε·V_max/n`.

Định nghĩa giá trị đã co:

`v_i' = floor(v_i/K)`.

Chạy DP theo giá trị trên các `v_i'` thay vì `v_i`. Tổng giá trị đã co bị chặn:

`Σv_i' ≤ n·V_max/K = n²/ε`.

Do đó, số phép cập nhật là `O(n³/ε)` và bộ nhớ một chiều là `O(n²/ε)` ô, bỏ qua các chi phí số học đa thức theo độ dài bit.

Mỗi món bị giảm giá trị chưa tới `K`, nên tổng sai lệch giá trị của một tập có tối đa `n` món nhỏ hơn `nK=εV_max`. Nếu `OPT` là giá trị tối ưu và `V_max≤OPT` (khi có ít nhất một món khả thi có giá trị dương), nghiệm tối ưu theo giá trị co có thể được chuyển thành nghiệm khả thi với giá trị gốc ít nhất:

`OPT - nK ≥ OPT - εV_max ≥ (1-ε)OPT`.

Vì vậy ta thu được một FPTAS: với `ε` cố định, thời gian là đa thức theo `n`; khi `ε` nhỏ hơn, thời gian tăng theo một đa thức của `1/ε`. Cần xử lý riêng trường hợp không có món khả thi hoặc `V_max=0`, khi nghiệm tối ưu bằng 0.

FPTAS không còn trả nghiệm tối ưu chính xác trong mọi trường hợp; nó bảo đảm chất lượng nghiệm gần tối ưu. Đây là đánh đổi có kiểm soát giữa thời gian chạy và sai số.

## 11. Những lỗi thường gặp

**Gọi `O(nV)` là đa thức theo kích thước đầu vào mà không xét mã hóa.** Nếu `V` được viết nhị phân, `V` có thể lớn theo hàm mũ của số bit.

**Nhầm DP theo giá trị với DP theo trọng lượng.** Một cách lập chỉ số theo tổng giá trị và lưu trọng lượng nhỏ nhất; cách kia lập chỉ số theo trọng lượng và lưu giá trị lớn nhất.

**Duyệt tăng khi giải 0/1 Knapsack một chiều.** Điều này có thể dùng một món nhiều lần; phải duyệt chỉ số giảm.

**Quên tổng giá trị V.** Số trạng thái của DP theo giá trị là `V+1`, không chỉ là `n`.

**Bỏ qua bit length của ô DP.** Trọng lượng lưu trong mỗi ô cũng là số nguyên có thể cần nhiều bit.

**Nói pseudo-polynomial nghĩa là luôn chậm.** Nếu `W` hoặc `V` nhỏ trong miền ứng dụng, DP giả đa thức có thể rất thực dụng.

**Nhầm FPTAS với thuật toán chính xác.** FPTAS trả nghiệm gần tối ưu với bảo đảm phụ thuộc `ε`, không nhất thiết là optimum.

## 12. Quy trình chọn và phân tích DP theo giá trị

Khi thiết kế DP cho bài toán tối ưu có các giá trị số nguyên, hãy thực hiện:

1. **Định nghĩa trạng thái:** xác định bảng được đánh chỉ số theo trọng lượng, giá trị hay một đại lượng khác.
2. **Định nghĩa ý nghĩa ô:** nói rõ mỗi ô lưu giá trị lớn nhất, trọng lượng nhỏ nhất hay trạng thái khả thi.
3. **Viết chuyển trạng thái:** chứng minh mỗi phương án hợp lệ được xét và mỗi món được dùng đúng số lần.
4. **Chọn chiều duyệt:** với 0/1 Knapsack một chiều, duyệt giảm để tránh tái sử dụng món trong cùng lượt.
5. **Đếm trạng thái:** tính miền chỉ số, chẳng hạn `0..W` hoặc `0..V`.
6. **Phân tích thời gian và bộ nhớ:** nhân số trạng thái với số món; tính thêm độ dài bit của giá trị lưu.
7. **So với encoding length:** xác định thời gian có đa thức theo số bit hay chỉ đa thức theo giá trị số.
8. **Chọn trục phù hợp:** so sánh `W` và `V`; không mặc định một dạng DP luôn tốt hơn.
9. **Xem kỹ thuật xấp xỉ:** nếu tổng giá trị lớn, cân nhắc scaling và FPTAS khi yêu cầu cho phép sai số.
10. **Nêu giả định:** số nguyên không âm, cách mã hóa, giới hạn tham số và mô hình tính toán.

Quy hoạch động theo giá trị giúp giải 0/1 Knapsack bằng cách lưu trọng lượng nhỏ nhất để đạt từng tổng giá trị. Cận `O(nV)` có thể rất hiệu quả khi `V` nhỏ, nhưng là giả đa thức vì `V` có thể lớn theo hàm mũ của số bit đầu vào. Phân tích bit complexity cần tính cả độ rộng các số lưu trong bảng; khi muốn kiểm soát sai số, co giá trị và dùng FPTAS có thể đổi thời gian giả đa thức theo `V` thành thời gian đa thức theo `n` và `1/ε`.
