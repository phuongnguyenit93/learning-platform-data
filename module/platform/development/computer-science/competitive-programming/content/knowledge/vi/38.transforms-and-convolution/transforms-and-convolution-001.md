# Nhận diện bài toán tích chập từ ghép chỉ số và đếm cặp

Một bài đếm cặp có thể được mô tả bằng hai vòng lặp, nhưng điều quan trọng là nhận ra **các cặp được gom theo đại lượng nào**. Nếu các đóng góp có dạng “lấy một phần tử từ mỗi dãy, nhân trọng số của chúng, rồi cộng vào ô mang chỉ số bằng tổng hai chỉ số”, đó chính là tích chập.

Trong lập trình thi đấu, nhận diện đúng mô hình này giúp chuyển từ duyệt từng cặp sang tính đồng thời cả phân bố tổng. Tuy nhiên, không phải cứ thấy hai vòng lặp hay một phép cộng trong đề là phải dùng FFT hoặc NTT. Trước hết cần xây dựng đúng công thức, xác định miền chỉ số và kiểm tra ràng buộc thời gian, bộ nhớ.

## 1. Mục tiêu và kiến thức cần có

Sau bài này, bạn có thể:

- Viết công thức tích chập từ một bài đếm cặp hoặc ghép chỉ số.
- Phân biệt chỉ số của dãy với giá trị của phần tử.
- Dùng mảng tần suất để chuyển bài đếm tổng giá trị thành tích chập.
- Sửa kết quả khi cặp không có thứ tự, không được dùng lại cùng phần tử.
- Dịch miền giá trị âm và đảo một dãy khi điều kiện là hiệu hoặc độ lệch.
- Chọn cách tính dựa trên kích thước miền giá trị, thay vì chỉ nhìn số phần tử.

Bạn cần biết mảng, vòng lặp, độ phức tạp và ý nghĩa của mảng tần suất. Chưa cần biết cách cài đặt FFT hoặc NTT.

## 2. Công thức cốt lõi: gom các cặp có cùng tổng chỉ số

Cho hai dãy:

- A có n phần tử, chỉ số từ 0 đến n − 1.
- B có m phần tử, chỉ số từ 0 đến m − 1.

Tích chập tuyến tính C = A * B được định nghĩa bởi:

\[
C[k] = \sum_{\substack{0 \le i < n\\0 \le j < m\\i+j=k}} A[i]B[j].
\]

Có thể viết tương đương:

\[
C[k] = \sum_{i=\max(0,k-m+1)}^{\min(n-1,k)} A[i]B[k-i].
\]

C có n + m − 1 phần tử, với k từ 0 đến n + m − 2. Mỗi cặp (i, j) đóng góp đúng một lần vào C[i + j].

Cách tính trực tiếp làm rõ ý nghĩa:

~~~cpp
vector<long long> convolution_naive(
    const vector<long long>& a,
    const vector<long long>& b
) {
    if (a.empty() || b.empty()) return {};
    vector<long long> c(a.size() + b.size() - 1, 0);
    for (size_t i = 0; i < a.size(); ++i) {
        for (size_t j = 0; j < b.size(); ++j) {
            c[i + j] += a[i] * b[j];
        }
    }
    return c;
}
~~~

Đây là định nghĩa tích chập với độ phức tạp O(nm), chưa phải thuật toán nhanh. Kiểu long long chỉ an toàn khi tích và tổng tích nằm trong giới hạn của nó.

### Ví dụ số nhỏ

Với A = [1, 2, 1] và B = [3, 4]:

| k | Các tích được cộng | C[k] |
|---|---|---:|
| 0 | A[0]B[0] | 3 |
| 1 | A[0]B[1] + A[1]B[0] | 10 |
| 2 | A[1]B[1] + A[2]B[0] | 11 |
| 3 | A[2]B[1] | 4 |

Kết quả là C = [3, 10, 11, 4]. Mỗi “đường chéo” có tổng chỉ số không đổi tạo thành một hệ số.

### Góc nhìn đa thức

Đặt:

\[
P(x)=\sum_{i=0}^{n-1}A[i]x^i,\qquad
Q(x)=\sum_{j=0}^{m-1}B[j]x^j.
\]

Trong tích P(x)Q(x), hai hạng A[i]x^i và B[j]x^j sinh ra A[i]B[j]x^{i+j}. Vì vậy C[k] chính là hệ số của x^k.

Góc nhìn này giải thích vì sao **ghép chỉ số bằng phép cộng** dẫn đến phép nhân đa thức và vì sao các thuật toán biến đổi có thể tính tích chập nhanh.

## 3. Từ đếm cặp giá trị đến mảng tần suất

Xét bài toán:

> Cho hai danh sách X và Y. Với mỗi tổng s, đếm số cặp chọn một phần tử của X và một phần tử của Y sao cho tổng giá trị bằng s.

Nếu duyệt từng cặp phần tử, chi phí là O(|X||Y|). Khi giá trị nằm trong miền nhỏ, ta gom các phần tử bằng nhau:

- F[v] = số lần giá trị v xuất hiện trong X.
- G[v] = số lần giá trị v xuất hiện trong Y.

Với một cặp giá trị i và j, có F[i] cách chọn từ X và G[j] cách chọn từ Y. Số cặp phần tử mang hai giá trị ấy là F[i]G[j].

Do đó:

\[
\operatorname{count}[s] = \sum_{i+j=s} F[i]G[j] = (F*G)[s].
\]

Đây là bước mô hình hóa quan trọng nhất: **giá trị trong bài gốc trở thành chỉ số của mảng tần suất**.

### Ví dụ có phần tử trùng

Cho:

- X = [0, 1, 1, 3].
- Y = [1, 2, 2].

Khi đó F = [1, 2, 0, 1], G = [0, 1, 2].

| Tổng s | Cách ghép giá trị | Số cặp |
|---|---|---:|
| 0 | Không có | 0 |
| 1 | 0 + 1 | 1 × 1 = 1 |
| 2 | 0 + 2; 1 + 1 | 1 × 2 + 2 × 1 = 4 |
| 3 | 1 + 2 | 2 × 2 = 4 |
| 4 | 3 + 1 | 1 × 1 = 1 |
| 5 | 3 + 2 | 1 × 2 = 2 |

Tổng các hệ số bằng 12 = |X||Y|, đúng bằng tổng số cặp có thể chọn.

Nếu chỉ đặt F[v] = 1 khi v xuất hiện, bạn đang đếm **cặp giá trị**, không còn đếm cặp phần tử theo số lần xuất hiện. Cần đọc rõ đề yêu cầu đối tượng nào.

## 4. Ba câu hỏi phải trả lời về “cặp”

Cùng một tích chập có thể cho kết quả sai nếu hiểu sai cách chọn cặp.

### 4.1. Hai nguồn khác nhau hay cùng một mảng?

Nếu chọn một phần tử từ X và một phần tử từ Y, hai vai trò đã phân biệt. Cặp gồm phần tử ở X và phần tử ở Y được tính một lần trong F * G.

Ngay cả khi X và Y có nội dung giống nhau, không được tự động chia đôi: chúng có thể là hai nhóm độc lập.

Nếu chọn hai phần tử từ cùng một mảng X, dùng F * F sẽ đếm các cặp **có thứ tự**, bao gồm cả việc chọn cùng một vị trí hai lần.

### 4.2. Có được dùng cùng một vị trí hai lần không?

Gọi:

\[
C[s] = (F*F)[s].
\]

Các cặp tự ghép một vị trí với chính nó chỉ xuất hiện khi s chẵn. Số cặp như vậy là:

\[
D[s] =
\begin{cases}
F[s/2], & s \text{ chẵn và } s/2 \text{ thuộc miền giá trị},\\
0, & \text{các trường hợp khác}.
\end{cases}
\]

Lưu ý trừ F[s/2], **không phải** F[s/2]^2. Nếu có t phần tử cùng giá trị v, tích chập đếm t² cách chọn có thứ tự; trong đó chỉ t cách dùng cùng một vị trí. Còn t(t − 1) cách dùng hai vị trí khác nhau vẫn hợp lệ.

### 4.3. Cặp có thứ tự hay không?

Với cùng một mảng:

| Quy tắc chọn | Số cặp có tổng s |
|---|---|
| Có thứ tự, cho phép cùng vị trí | C[s] |
| Có thứ tự, hai vị trí khác nhau | C[s] − D[s] |
| Không có thứ tự, hai vị trí khác nhau | (C[s] − D[s]) / 2 |

Ở dòng cuối, sau khi bỏ các cặp tự ghép, mỗi cặp hai vị trí khác nhau xuất hiện hai lần: (p, q) và (q, p).

Nếu đề cho phép cặp không thứ tự có p = q, kết quả là (C[s] + D[s]) / 2: chia đôi phần khác vị trí rồi thêm lại các cặp tự ghép.

### Ví dụ đối chiếu

X = [1, 1, 2, 3], nên F[1] = 2, F[2] = 1, F[3] = 1.

| s | C[s] | D[s] | Số cặp p < q |
|---|---:|---:|---:|
| 2 | 4 | 2 | 1 |
| 3 | 4 | 0 | 2 |
| 4 | 5 | 1 | 2 |
| 5 | 2 | 0 | 1 |
| 6 | 1 | 1 | 0 |

Tổng cột cuối bằng 6 = 4 × 3 / 2.

Điều kiện p < q ở đây chỉ dùng để chọn mỗi cặp một lần. Nếu đề còn yêu cầu q − p ≤ K hoặc một điều kiện về thứ tự xuất hiện, mảng tần suất toàn cục có thể làm mất thông tin cần thiết.

## 5. Miền giá trị âm: dịch chỉ số, không đổi phép cộng

Mảng không dùng chỉ số âm. Giả sử:

- Giá trị trong X thuộc [α, β].
- Giá trị trong Y thuộc [γ, δ].

Lưu:

\[
F[x-\alpha] = \text{số lần xuất hiện của } x,\qquad
G[y-\gamma] = \text{số lần xuất hiện của } y.
\]

Trong tích chập, chỉ số nhận được là:

\[
k=(x-\alpha)+(y-\gamma)=x+y-\alpha-\gamma.
\]

Vì vậy, tổng gốc s ứng với:

\[
\operatorname{count}[s] = C[s-\alpha-\gamma].
\]

Nếu cả hai mảng dùng chung phép dịch +M, tổng s nằm ở C[s + 2M], không phải C[s + M].

### Ví dụ

X = [−2, 1, 1], Y = [−1, 2].

Chọn α = −2 và γ = −1. Kết quả tích chập ở chỉ số k biểu diễn tổng gốc s = k − 3.

Các tổng có số cặp khác 0 là:

- s = −3: 1 cặp, nằm ở C[0].
- s = 0: 3 cặp, nằm ở C[3].
- s = 3: 2 cặp, nằm ở C[6].

Khi sửa đường chéo cho một mảng đã dịch, cách ít nhầm nhất là duyệt giá trị gốc v hoặc chỉ số t = v − α rồi trừ F[t] ở ô C[2t].

### Vì sao nén tọa độ thông thường không dùng được?

Nén tọa độ chỉ giữ thứ tự, không giữ phép cộng.

Ví dụ các giá trị 10, 20, 100 được đổi thành hạng 0, 1, 2. Sau nén, 0 + 2 = 1 + 1, nhưng trong dữ liệu gốc, 10 + 100 khác 20 + 20.

Vì vậy, không thể tích chập trên hạng nén rồi xem chỉ số kết quả như tổng gốc. Dịch bởi một hằng số giữ được cấu trúc cộng; thay bằng thứ hạng thì không.

## 6. Khi điều kiện là hiệu: đảo một dãy

Giả sử cần tính đồng thời:

\[
H[d] = \sum_{i-j=d} A[i]B[j].
\]

Đây là tương quan theo độ lệch. Ta chuyển nó thành tích chập bằng cách đảo B.

Nếu B dài m, đặt:

\[
R[t] = B[m-1-t].
\]

Một cặp chỉ số i, j trong dữ liệu gốc xuất hiện ở chỉ số:

\[
i+(m-1-j)=m-1+(i-j).
\]

Do đó, nếu C = A * R thì:

\[
H[d] = C[m-1+d].
\]

Miền d hợp lệ là từ −(m − 1) đến n − 1.

### Ví dụ kiểm tra dấu

A = [1, 0, 2], B = [3, 4]. Đảo B được R = [4, 3].

C = A * R = [4, 3, 8, 6].

| d = i − j | H[d] | Ô trong C |
|---|---:|---|
| −1 | 1 × 4 = 4 | C[0] |
| 0 | 1 × 3 + 0 × 4 = 3 | C[1] |
| 1 | 0 × 3 + 2 × 4 = 8 | C[2] |
| 2 | 2 × 3 = 6 | C[3] |

Nếu đề định nghĩa d = j − i, công thức tra chỉ số đổi thành m − 1 − d. Đừng nhớ máy móc “hiệu thì đảo”; hãy viết lại phương trình chỉ số để kiểm tra dấu.

### Ứng dụng: khớp một mẫu nhị phân

Cho văn bản T dài n và mẫu P dài m ≤ n, các ký tự chỉ là 0 hoặc 1. Với một ký tự b, tạo:

- A_b[i] = 1 nếu T[i] = b, ngược lại bằng 0.
- B_b[j] = 1 nếu P[j] = b, ngược lại bằng 0.

Đảo B_b và tích chập với A_b. Ở vị trí bắt đầu t của mẫu, hệ số tại t + m − 1 bằng:

\[
\sum_{j=0}^{m-1} A_b[t+j]B_b[j].
\]

Đó là số vị trí cùng mang ký tự b. Cộng kết quả cho b = 0 và b = 1 được số ký tự khớp; số sai khác bằng m trừ số khớp.

Chỉ xét t từ 0 đến n − m để mẫu nằm trọn trong văn bản. Ví dụ T = 10110 và P = 110 cho số vị trí khớp tại ba vị trí bắt đầu lần lượt là 1, 1, 3.

Điểm chung với đếm cặp tổng vẫn là: mỗi tích của hai chỉ báo được gom vào một chỉ số xác định bởi tổng sau phép đảo.

## 7. Khi nào nên nghĩ đến tích chập?

Hãy thử mô hình tích chập khi gặp các dấu hiệu:

1. Cần kết quả cho **nhiều hoặc tất cả tổng/độ lệch**, không chỉ một tổng.
2. Đóng góp của một cặp tách được thành A[i]B[j].
3. Ô kết quả chỉ phụ thuộc i + j, hoặc i − j sau phép đảo.
4. Có thể biểu diễn miền chỉ số bằng các mảng đủ ngắn.
5. Phép kết hợp các đóng góp là cộng thông thường hoặc cộng theo mô-đun.

Một cách đặt câu hỏi hữu ích:

> Nếu cố định ô kết quả k, tôi có viết được nó thành tổng các A[i]B[k − i] không?

Nếu có, đã nhận diện được tích chập. Bước kế tiếp mới là chọn thuật toán tính nó.

### Những bài trông giống nhưng không phải tích chập thông thường

| Dạng bài | Điều cần lưu ý |
|---|---|
| Chỉ hỏi một tổng s | Mảng tần suất, bảng băm hoặc hai con trỏ thường đơn giản hơn |
| Cần tổng nhỏ nhất/lớn nhất của hai chi phí | Min-plus/max-plus không phải phép cộng các tích thông thường |
| Ô kết quả mang chỉ số i XOR j | Đây là dạng tích chập khác, không dùng trực tiếp tích chập cộng |
| Điều kiện x + y ≤ s | Có thể tính phân bố tổng rồi lấy tổng tiền tố, nếu miền đủ nhỏ |
| Ràng buộc thêm theo vị trí, màu hoặc thời gian | Cần giữ/phân tách thông tin đó, không gộp tần suất tùy tiện |
| Giá trị đến 10⁹ nhưng chỉ có ít phần tử | Mảng phủ toàn miền thường không khả thi |

Việc nhận ra một công thức tích chập không bảo đảm rằng dùng biến đổi là phương án tốt nhất trong mọi ràng buộc.

## 8. Phân tích ràng buộc trước khi chọn thuật toán

Gọi r và t là độ dài hai mảng **sau khi biểu diễn miền giá trị hoặc chỉ số**.

- Tính trực tiếp: O(rt) thời gian, O(r + t) bộ nhớ cho kết quả.
- Tích chập nhanh bằng FFT/NTT: thường O(L log L) thời gian, O(L) bộ nhớ, với L đủ chứa r + t − 1 hệ số.
- Trong cách cài đặt radix-2 thông dụng, chọn L là lũy thừa của 2 nhỏ nhất không dưới r + t − 1.

Không dùng |X| thay cho r một cách máy móc. Với một triệu phần tử nhưng giá trị chỉ từ 0 đến 100, mảng tần suất chỉ dài 101.

### Ví dụ so sánh

Cho hai danh sách, mỗi danh sách tối đa 2 × 10⁵ phần tử:

- Nếu giá trị nằm trong [0, 2000], nhân trực tiếp hai mảng tần suất chỉ cần khoảng 4 triệu cặp chỉ số.
- Nếu giá trị nằm trong [0, 200000], cách trực tiếp có khoảng 4 × 10¹⁰ cặp chỉ số, thường quá chậm.
- Ở trường hợp sau, kết quả dài 400001; một cài đặt radix-2 cần L = 524288.

L là độ dài biến đổi có đệm, không phải độ dài kết quả phải in. Nếu dùng biến đổi mà không đệm đủ, các hệ số có thể bị cuộn vòng, tạo tích chập tuần hoàn thay vì tích chập tuyến tính.

### Chọn miền số đúng

Số cặp có thể lên đến |X||Y|. Với hai danh sách dài 2 × 10⁵, cận này là 4 × 10¹⁰, vượt số nguyên có dấu 32 bit nhưng nằm trong long long.

Cần phân biệt:

- **Đếm chính xác:** một NTT theo một mô-đun chỉ cho phần dư. Nếu hệ số thật có thể vượt mô-đun, không được xem phần dư là đáp án nguyên. Có thể cần nhiều mô-đun và khôi phục số nguyên, hoặc một cách tính khác có bảo đảm phù hợp.
- **Đáp án theo mô-đun:** phải tính theo đúng mô-đun và điều kiện của thuật toán sử dụng.
- **FFT số thực:** có sai số làm tròn; độ chính xác phụ thuộc cỡ hệ số và cách cài đặt. Không mặc định mọi tích chập đếm lớn đều khôi phục đúng chỉ bằng làm tròn.

Nếu làm việc theo mô-đun, phép “chia 2” để bỏ thứ tự cũng không được áp dụng trực tiếp lên một phần dư bằng phép chia nguyên. Với mô-đun lẻ có thể dùng nghịch đảo của 2; khi cần đáp án nguyên, nên khôi phục hệ số chính xác trước khi hiệu chỉnh và chia.

## 9. Bài mẫu hoàn chỉnh: nhiều truy vấn tổng của hai vị trí khác nhau

### Đề bài

Cho mảng X gồm N số nguyên trong [0, 2000]. Với mỗi truy vấn s, in số cặp chỉ số p < q sao cho X[p] + X[q] = s.

Ràng buộc:

- 1 ≤ N ≤ 200000.
- 1 ≤ Q ≤ 200000.
- Mỗi s là số nguyên trong [−10⁹, 10⁹].

Định dạng vào:

- Dòng đầu chứa N, Q.
- Dòng thứ hai chứa N giá trị.
- Q dòng tiếp theo, mỗi dòng chứa một tổng s.

### Phân tích

Đặt F[v] là tần suất của v. Ta cần:

1. Tính C = F * F để có số cặp có thứ tự, kể cả tự ghép.
2. Với mỗi v, trừ F[v] khỏi C[2v].
3. Chia mọi hệ số cho 2.
4. Trả lời mỗi truy vấn bằng một lần truy cập; tổng ngoài [0, 2U] có đáp án 0, với U là giá trị lớn nhất xuất hiện.

Do U ≤ 2000, dùng tích chập trực tiếp là đủ. Bài này minh họa mô hình tích chập nhưng **không cần dùng FFT/NTT chỉ để làm thuật toán phức tạp hơn**.

### Cài đặt C++17

~~~cpp
#include <bits/stdc++.h>
using namespace std;

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, q;
    cin >> n >> q;

    vector<long long> freq(2001, 0);
    int u = 0;
    for (int i = 0; i < n; ++i) {
        int x;
        cin >> x;
        ++freq[x];
        u = max(u, x);
    }
    freq.resize(u + 1);

    // Đếm các cặp có thứ tự, bao gồm cùng vị trí.
    vector<long long> count(2 * u + 1, 0);
    for (int x = 0; x <= u; ++x) {
        if (freq[x] == 0) continue;
        for (int y = 0; y <= u; ++y) {
            if (freq[y] == 0) continue;
            count[x + y] += freq[x] * freq[y];
        }
    }

    // Bỏ các cặp dùng cùng một vị trí hai lần.
    for (int x = 0; x <= u; ++x) {
        count[2 * x] -= freq[x];
    }

    // Mỗi cặp hai vị trí khác nhau đang được tính hai lần.
    for (long long& ways : count) {
        ways /= 2;
    }

    while (q--) {
        long long s;
        cin >> s;
        if (s < 0 || s >= static_cast<long long>(count.size())) {
            cout << 0 << '\n';
        } else {
            cout << count[static_cast<size_t>(s)] << '\n';
        }
    }
    return 0;
}
~~~

Độ phức tạp: O(N + U² + Q) thời gian và O(U) bộ nhớ. Vòng nhân có (U + 1)² lượt trước khi xét các nhánh bỏ qua. Mỗi phép nhân đã dùng long long vì hai toán hạng đều thuộc kiểu này.

### Ví dụ vào/ra

Đầu vào:

~~~text
4 6
1 1 2 3
1
2
3
4
5
6
~~~

Đầu ra:

~~~text
0
1
2
2
1
0
~~~

Với s = 4, có hai cặp: chọn một trong hai số 1 cùng số 3. Không được tính số 2 ghép với chính nó vì mảng chỉ có một phần tử mang giá trị 2.

### Vì sao lời giải đúng?

Với mọi s, vòng nhân cộng F[x]F[y] cho mọi x + y = s. Nó đếm đúng toàn bộ cặp vị trí có thứ tự, kể cả hai vị trí trùng nhau.

Mỗi vị trí mang giá trị x tạo đúng một cặp tự ghép ở tổng 2x, nên trừ F[x] loại chính xác các cặp không hợp lệ đó.

Sau khi trừ, mỗi cặp p < q còn lại xuất hiện đúng hai lần theo hai thứ tự. Chia 2 cho số cặp cần tìm. Vì mỗi truy vấn lấy đúng hệ số của tổng s, kết quả truy vấn là đúng.

## 10. Tự tạo ca kiểm thử để bắt lỗi mô hình hóa

Đừng chỉ thử các giá trị khác nhau. Những lỗi tích chập trong bài đếm cặp thường xuất phát từ trùng giá trị, đường chéo hoặc ánh xạ chỉ số.

| Ca thử cho bài mẫu | Kết quả cần có |
|---|---|
| X = [0] | Mọi tổng đều có 0 cặp |
| X = [2, 2, 2] | Tổng 4 có 3 cặp |
| X = [0, 0, 1] | Tổng 0 có 1 cặp; tổng 1 có 2 cặp |
| X = [0, 2000] | Tổng 2000 có 1 cặp; các tổng khác bằng 0 |
| X có 200000 số 0 | Tổng 0 có 19999900000 cặp |
| Truy vấn âm hoặc lớn hơn 2U | Đáp án bằng 0 |

Các bất biến hữu ích:

- Với hai nguồn độc lập, tổng mọi hệ số của F * G phải bằng |X||Y|.
- Với cùng một mảng và cặp p < q, tổng mọi đáp án phải bằng N(N − 1)/2.
- Sau khi trừ đường chéo trong số học nguyên chính xác, các hệ số phải chẵn và không âm.
- Độ dài tích chập của hai mảng không rỗng phải là r + t − 1.

Khi phát triển một cài đặt nhanh, có thể dùng thuật toán duyệt mọi p < q làm lời giải đối chứng cho nhiều mảng ngẫu nhiên rất nhỏ, rồi so sánh toàn bộ phân bố tổng. Nếu hệ thống chấm báo Wrong Answer, hãy kiểm tra cách đếm cặp và phép dịch/đảo trước; nếu Time Limit Exceeded, kiểm tra số lượt theo độ rộng miền; nếu Memory Limit Exceeded, kiểm tra kích thước mảng sau đệm.

## 11. Bài tập tự luyện

### Bài 1: Hai nguồn độc lập

X = [0, 2, 2], Y = [1, 2]. Hãy viết F, G và phân bố tổng. Có cần chia 2 không?

### Bài 2: Đường chéo

X = [1, 1, 1, 2]. Hãy tính số cặp p < q có từng tổng 2, 3, 4 bằng F * F, đồng thời chỉ rõ lượng phải trừ trước khi chia 2.

### Bài 3: Ánh xạ chỉ số âm

Giá trị X thuộc [−3, 2], giá trị Y thuộc [−1, 4]. Nếu dịch từng mảng để chỉ số nhỏ nhất bằng 0, tổng s = −2 nằm ở chỉ số nào của tích chập?

### Bài 4: Chọn thuật toán

Có N = 100000 số trong [0, 1000].

1. Nếu cần số cặp p < q cho mọi tổng, tích chập trực tiếp trên tần suất có phù hợp không?
2. Nếu chỉ hỏi một tổng duy nhất, có bắt buộc tính cả phân bố không?
3. Nếu giữ N nhưng mở miền giá trị đến 10⁹, việc tạo mảng tần suất phủ toàn miền có còn hợp lý không?

## 12. Tự đối chiếu

### Bài 1

F = [1, 0, 2], G = [0, 1, 1]. Tích chập là [0, 1, 1, 2, 2].

Không chia 2 vì hai nguồn có vai trò khác nhau. Tổng số cặp là 6 = 3 × 2.

### Bài 2

F[1] = 3, F[2] = 1.

- Tổng 2: C[2] = 9, trừ 3 cặp tự ghép, được (9 − 3)/2 = 3.
- Tổng 3: C[3] = 6, không có cặp tự ghép, được 6/2 = 3.
- Tổng 4: C[4] = 1, trừ 1 cặp tự ghép, được 0.

Tổng đáp án bằng 6 = 4 × 3 / 2.

### Bài 3

Chỉ số k = s − α − γ = −2 − (−3) − (−1) = 2. Vì vậy tra C[2].

### Bài 4

1. Có. Hai mảng tần suất dài 1001, khoảng một triệu lượt nhân là quy mô nhỏ so với duyệt gần 10¹⁰ cặp phần tử.
2. Không. Có thể duyệt các giá trị v và tìm phần bù s − v, xử lý việc trùng vị trí và thứ tự; không cần tính các tổng khác.
3. Không. Cần cân nhắc miền giá trị thực tế, cách lưu thưa, hoặc thuật toán khác theo truy vấn. Nén tọa độ theo hạng không tự bảo toàn phép cộng.

## 13. Checklist trước khi cài đặt

- Đang ghép **chỉ số** hay ghép **giá trị**?
- Mảng hệ số là tần suất, chỉ báo xuất hiện hay trọng số?
- Ô kết quả gom theo tổng, hiệu hay một phép ghép khác?
- Nếu là hiệu, d được định nghĩa theo chiều nào?
- Hai phần tử thuộc hai nguồn độc lập hay cùng một mảng?
- Có được dùng cùng vị trí không? Cặp có thứ tự không?
- Phép dịch giá trị làm tổng s rơi vào ô nào?
- Miền giá trị và độ dài kết quả là bao nhiêu?
- Cần một tổng hay cả phân bố tổng?
- Cận số đếm có vừa kiểu số, mô-đun hoặc độ chính xác đang dùng không?
- Đã có ca trùng giá trị, một phần tử và tổng ngoài miền chưa?

**Ý chính:** tích chập là phép gom các tích theo tổng chỉ số. Nhận diện đúng phải đi từ đối tượng được đếm đến công thức và ánh xạ chỉ số; FFT/NTT chỉ là bước tăng tốc khi ràng buộc thực sự cần.

