# Kết hợp thuật toán chuỗi với DP và đếm tổ hợp

Trong thực hành tổng hợp, đề bài thường không gọi tên thuật toán. Một yêu cầu như “đếm các chuỗi có đúng số ký tự cho trước và không chứa một mẫu cấm” đồng thời chứa ba vấn đề:

- **Tổ hợp:** có bao nhiêu cách phân bố ký tự?
- **Thuật toán chuỗi:** sau khi thêm một ký tự, mẫu đã xuất hiện chưa?
- **Quy hoạch động (DP):** gộp những tiền tố khác nhau nhưng có cùng khả năng mở rộng.

Bài học này xây dựng trọn vẹn một lời giải theo hướng đó, từ phân tích ràng buộc đến cài đặt C++17, chứng minh và thiết kế ca kiểm thử. Trọng tâm là đếm **chuỗi phân biệt**, không phải đếm số lần thử sinh chuỗi hay số vị trí khớp mẫu.

## 1. Bài thực hành trung tâm

Cho hai số nguyên \(N,K\) và một mẫu nhị phân không rỗng \(P\). Hãy đếm các chuỗi \(S\) thỏa mãn đồng thời:

1. \(S\) có đúng \(N\) ký tự, mỗi ký tự là \(\texttt{0}\) hoặc \(\texttt{1}\).
2. \(S\) có đúng \(K\) ký tự \(\texttt{1}\).
3. \(P\) **không xuất hiện dưới dạng xâu con liên tiếp** của \(S\).

In số lượng chuỗi hợp lệ lấy dư theo \(10^9+7\).

### Ràng buộc

- \(0 \le N \le 500\).
- \(0 \le K \le N\).
- \(1 \le |P| \le 50\).
- \(P\) chỉ gồm ký tự \(\texttt{0}\) và \(\texttt{1}\).

Nếu \(N=0\), có một chuỗi rỗng. Chuỗi rỗng không chứa mẫu không rỗng.

### Dữ liệu vào

- Dòng đầu chứa \(N,K\).
- Dòng thứ hai chứa \(P\).

### Dữ liệu ra

Một số nguyên là số chuỗi hợp lệ modulo \(10^9+7\).

### Ví dụ 1

~~~text
Input
4 2
11

Output
3
~~~

Có \(\binom{4}{2}=6\) chuỗi có đúng hai ký tự \(\texttt{1}\):

| Chuỗi | Có chứa \(\texttt{11}\)? | Hợp lệ? |
|---|---|---|
| \(\texttt{0011}\) | Có | Không |
| \(\texttt{0101}\) | Không | Có |
| \(\texttt{0110}\) | Có | Không |
| \(\texttt{1001}\) | Không | Có |
| \(\texttt{1010}\) | Không | Có |
| \(\texttt{1100}\) | Có | Không |

### Ví dụ 2

~~~text
Input
5 2
101

Output
7
~~~

Có \(\binom{5}{2}=10\) chuỗi có đúng hai ký tự \(\texttt{1}\). Ba chuỗi không hợp lệ là \(\texttt{10100}\), \(\texttt{01010}\), \(\texttt{00101}\). Chúng ứng với hai vị trí đặt ký tự \(\texttt{1}\) cách nhau đúng hai đơn vị. Vì vậy đáp án là \(10-3=7\).

> Xâu con liên tiếp khác dãy con. Chẳng hạn, \(\texttt{1001}\) có dãy con \(\texttt{11}\), nhưng không có xâu con liên tiếp \(\texttt{11}\).

## 2. Tại sao không chỉ dùng công thức tổ hợp?

Nếu bỏ điều kiện cấm mẫu, mỗi chuỗi được xác định duy nhất bằng tập \(K\) vị trí đặt ký tự \(\texttt{1}\):

\[
\text{số chuỗi}=\binom{N}{K}.
\]

Nhưng “trừ số chuỗi chứa mẫu” không đơn giản bằng “trừ số vị trí có thể đặt mẫu”.

Một chuỗi có thể chứa mẫu nhiều lần. Các lần xuất hiện còn có thể chồng lấn. Ví dụ, mẫu \(\texttt{11}\) xuất hiện hai lần trong \(\texttt{111}\), nhưng \(\texttt{111}\) chỉ là **một chuỗi** cần loại.

Nếu đặt \(A_i\) là tập chuỗi có mẫu bắt đầu tại vị trí \(i\), ta cần loại:

\[
\left|\bigcup_i A_i\right|,
\]

không phải \(\sum_i |A_i|\). Nguyên lý bù trừ có thể xử lý giao các tập, nhưng cấu trúc giao phụ thuộc vào các phần tiền tố và hậu tố trùng nhau của mẫu. Khi số vị trí lớn, cách làm trực tiếp trở nên khó kiểm soát.

Một hướng khác là sinh toàn bộ \(2^N\) chuỗi rồi kiểm tra. Cách này chỉ phù hợp làm lời giải vét cạn cho dữ liệu rất nhỏ, không phù hợp với \(N=500\).

**Hướng thiết kế:** xây chuỗi từ trái sang phải. Mỗi khi sắp tạo ra mẫu cấm, bỏ nhánh ngay. DP sẽ gộp các nhánh có trạng thái tương đương.

## 3. Tìm thông tin tối thiểu cần giữ

Sau khi xây một tiền tố \(T\), để quyết định có thể nối thêm gì, ta cần biết:

- Đã xây bao nhiêu ký tự?
- Đã dùng bao nhiêu ký tự \(\texttt{1}\)?
- Phần cuối của \(T\) đang khớp với bao nhiêu ký tự đầu của \(P\)?

Hai thông tin đầu là các bộ đếm. Thông tin thứ ba là nơi thuật toán chuỗi tham gia.

Gọi \(M=|P|\). Định nghĩa:

\[
q(T)=\max\{\ell \mid P[0..\ell-1]\text{ là hậu tố của }T\}.
\]

Nói cách khác, \(q(T)\) là độ dài tiền tố dài nhất của mẫu đang nằm ở cuối chuỗi đã xây. Giá trị \(q=0\) nghĩa là chưa có tiền tố không rỗng nào của mẫu khớp với đuôi chuỗi.

Nếu \(T\) chưa chứa mẫu cấm thì \(0\le q(T)<M\). Khi nối một ký tự làm trạng thái đạt \(M\), một lần xuất hiện của mẫu vừa kết thúc; nhánh đó phải bị loại.

### Ví dụ với mẫu \(\texttt{101}\)

| Tiền tố đã xây | Trạng thái \(q\) | Giải thích |
|---|---:|---|
| \(\texttt{0}\) | 0 | Không có tiền tố không rỗng của mẫu ở cuối |
| \(\texttt{1}\) | 1 | Hậu tố \(\texttt{1}\) khớp tiền tố dài 1 |
| \(\texttt{10}\) | 2 | Hậu tố \(\texttt{10}\) khớp tiền tố dài 2 |
| \(\texttt{100}\) | 0 | Không còn hậu tố phù hợp |
| \(\texttt{1001}\) | 1 | Hậu tố \(\texttt{1}\) lại bắt đầu khớp |
| \(\texttt{101}\) | 3 | Đã hoàn thành mẫu; loại |

Không cần giữ toàn bộ tiền tố \(T\). Mọi lần xuất hiện mới sau khi thêm ký tự đều phải kết thúc ở ký tự vừa thêm. Để phát hiện nó, chỉ cần biết các hậu tố của \(T\) có thể nối tiếp thành mẫu.

## 4. Từ KMP đến bảng chuyển trạng thái

### 4.1. Hàm tiền tố

Với mẫu \(P\), hàm tiền tố \(\pi[i]\) là độ dài tiền tố thực sự dài nhất của \(P[0..i]\) đồng thời là hậu tố của đoạn đó.

“Thực sự” nghĩa là độ dài phải nhỏ hơn \(i+1\), không lấy cả đoạn đang xét.

Ví dụ:

~~~text
P  = 1 0 1
pi = 0 0 1
~~~

Khi đang khớp \(q\) ký tự nhưng ký tự mới không bằng \(P[q]\), KMP thử phần khớp ngắn hơn:

\[
q \leftarrow \pi[q-1].
\]

Đó là một hậu tố của phần đã khớp, đồng thời cũng là tiền tố của mẫu. Ta tiếp tục lùi đến khi có thể khớp ký tự mới hoặc về trạng thái 0.

### 4.2. Tiền xử lý bảng go

Đặt:

\[
go[q][c]=\text{trạng thái sau khi nối ký tự }c,
\]

với \(0\le q<M\) và \(c\in\{0,1\}\).

Bảng có thể chứa giá trị \(M\) để báo rằng vừa hoàn thành mẫu. Tuy nhiên, DP không lưu trạng thái \(M\).

Ta tính theo thứ tự tăng của \(q\):

\[
go[q][c]=
\begin{cases}
q+1 & \text{nếu }P[q]=c,\\
0 & \text{nếu }q=0\text{ và }P[0]\ne c,\\
go[\pi[q-1]][c] & \text{trong trường hợp còn lại}.
\end{cases}
\]

Vì \(\pi[q-1]<q\), ô được dùng ở nhánh cuối đã được tính trước đó. Nhờ vậy, toàn bộ bảng chuyển cho bảng chữ cái nhị phân được dựng trong \(O(M)\), sau khi tính \(\pi\) trong \(O(M)\).

Nếu chạy vòng lùi KMP riêng cho từng phép chuyển của DP, ta sẽ lặp lại cùng một công việc rất nhiều lần. Bảng chuyển biến mỗi lần nối ký tự thành thao tác \(O(1)\).

### Bảng chuyển cho mẫu \(\texttt{101}\)

| Trạng thái \(q\) | Phần mẫu đang khớp | Thêm \(\texttt{0}\) | Thêm \(\texttt{1}\) |
|---:|---|---:|---:|
| 0 | Rỗng | 0 | 1 |
| 1 | \(\texttt{1}\) | 2 | 1 |
| 2 | \(\texttt{10}\) | 0 | 3, loại |

Ở trạng thái 1, thêm \(\texttt{1}\) không đưa ta về 0: ký tự \(\texttt{1}\) mới vẫn là tiền tố dài 1 của mẫu. Đây là lỗi thường gặp khi tự viết kiểm tra mẫu mà không xử lý phần khớp chồng lấn.

## 5. Thiết kế DP đếm chuỗi

### 5.1. Định nghĩa trạng thái

Đặt:

\[
dp[i][j][q]
\]

là số chuỗi nhị phân phân biệt thỏa mãn:

- Có độ dài đúng \(i\).
- Có đúng \(j\) ký tự \(\texttt{1}\).
- Chưa chứa \(P\).
- Có trạng thái KMP cuối cùng là \(q\).

Mọi giá trị đếm đều được lưu modulo \(MOD=10^9+7\).

### 5.2. Khởi tạo

\[
dp[0][0][0]=1.
\]

Đây là một cách xây chuỗi rỗng. Các trạng thái còn lại bằng 0.

Không khởi tạo giá trị này bằng 0: DP đang đếm số cách, và cần một cách bắt đầu để sinh các chuỗi tiếp theo.

### 5.3. Chuyển trạng thái

Từ trạng thái \((i,j,q)\), thử nối \(c=0\) hoặc \(c=1\).

Tính:

\[
j'=j+c,\qquad q'=go[q][c].
\]

Chỉ chuyển khi:

\[
j'\le K \quad\text{và}\quad q'<M.
\]

Sau đó:

\[
dp[i+1][j'][q']
\mathrel{+}=dp[i][j][q]\pmod{MOD}.
\]

- Điều kiện \(j'\le K\) bỏ những tiền tố đã dùng quá nhiều ký tự \(\texttt{1}\).
- Điều kiện \(q'<M\) bỏ đúng những bước tạo ra mẫu cấm.
- Mỗi ký tự nối thêm là một lựa chọn riêng. Nếu nhiều lựa chọn dẫn về cùng một trạng thái, cộng số cách chứ không chỉ đánh dấu trạng thái là “đã tới”.

Có thể cắt thêm các trạng thái không còn đủ vị trí để đạt \(K\):

\[
j+(N-i)<K.
\]

Đây chỉ là tối ưu phụ; lời giải dưới đây không cần dùng.

### 5.4. Lấy đáp án

Sau khi xây đủ \(N\) ký tự:

\[
ans=\sum_{q=0}^{M-1}dp[N][K][q]\pmod{MOD}.
\]

Không chỉ lấy trạng thái \(q=0\). Một chuỗi hợp lệ được phép kết thúc bằng một phần của mẫu, miễn chưa hoàn thành toàn bộ mẫu.

### Minh họa với \(N=4,K=2,P=\texttt{11}\)

Với mẫu này, trạng thái 0 nghĩa là chuỗi không kết thúc bằng \(\texttt{1}\); trạng thái 1 nghĩa là đang kết thúc bằng \(\texttt{1}\).

Sau ba ký tự, chỉ có một chuỗi hợp lệ có hai ký tự \(\texttt{1}\): \(\texttt{101}\), ở trạng thái 1.

Sau bốn ký tự, các trạng thái có đúng hai ký tự \(\texttt{1}\) là:

| Trạng thái cuối | Chuỗi được đếm | Số cách |
|---:|---|---:|
| 0 | \(\texttt{1010}\) | 1 |
| 1 | \(\texttt{0101},\texttt{1001}\) | 2 |

Đáp án là \(1+2=3\). Việc gộp hai chuỗi ở trạng thái 1 không làm mất thông tin cần thiết: cả hai có cùng số ký tự đã xây, cùng số ký tự \(\texttt{1}\), và cùng các khả năng nối tiếp.

## 6. Chứng minh tính đúng đắn

### Bổ đề 1: Bảng chuyển xác định đúng trạng thái khớp

Giả sử tiền tố hiện tại chưa chứa mẫu và có trạng thái \(q\). Khi nối ký tự \(c\), bảng \(go[q][c]\) cho đúng độ dài tiền tố dài nhất của \(P\) là hậu tố của chuỗi mới.

Nếu \(P[q]=c\), phần khớp hiện tại được kéo dài thêm một ký tự. Nếu không, các ứng viên ngắn hơn phải vừa là hậu tố của phần đã khớp, vừa là tiền tố của mẫu. Chuỗi liên kết \(\pi[q-1]\), rồi các liên kết tiếp theo, liệt kê các ứng viên đó theo độ dài giảm dần. Công thức của bảng chuyển thực hiện đúng quy tắc này.

### Bổ đề 2: Phép chuyển chỉ sinh các chuỗi hợp lệ

Một chuỗi trong trạng thái DP chưa chứa \(P\). Khi nối thêm một ký tự, nếu có lần xuất hiện đầu tiên của \(P\), nó phải kết thúc tại ký tự vừa thêm.

Theo Bổ đề 1, điều đó xảy ra đúng khi \(q'=M\). DP loại trường hợp này, đồng thời loại trường hợp dùng quá \(K\) ký tự \(\texttt{1}\). Mọi chuỗi còn lại đều thỏa các điều kiện của trạng thái mới.

### Bổ đề 3: Mỗi chuỗi hợp lệ được đếm đúng một lần

Một chuỗi độ dài \(i+1\) có duy nhất một tiền tố độ dài \(i\) và một ký tự cuối. Tiền tố đó xác định duy nhất số ký tự \(\texttt{1}\) và trạng thái KMP.

Do đó, chuỗi có duy nhất một đường đi qua các lớp DP, chính là dãy ký tự của nó. Hai chuỗi khác nhau có thể được cộng vào cùng trạng thái, nhưng không trở thành cùng một chuỗi; giá trị DP giữ tổng số cách của chúng.

### Kết luận

Khởi tạo đếm đúng chuỗi rỗng. Từ ba bổ đề và quy nạp theo độ dài, mỗi trạng thái DP đếm đúng tập chuỗi đã định nghĩa. Cộng các trạng thái có độ dài \(N\), đúng \(K\) ký tự \(\texttt{1}\), với mọi \(q<M\), thu được đúng đáp án.

Lấy modulo không thay đổi phép đếm về mặt cấu trúc vì các phép chuyển chỉ dùng phép cộng.

## 7. Cài đặt C++17

Lớp \(i+1\) chỉ phụ thuộc lớp \(i\), nên dùng hai mảng hai chiều thay vì lưu cả ba chiều.

~~~cpp
#include <bits/stdc++.h>
using namespace std;

constexpr int MOD = 1'000'000'007;

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, k;
    string p;
    cin >> n >> k >> p;

    // Theo de bai, 0 <= k <= n; giu kiem tra de tranh cap phat sai.
    if (k < 0 || k > n) {
        cout << 0 << '\n';
        return 0;
    }

    int m = static_cast<int>(p.size());

    // 1. Ham tien to cua mau.
    vector<int> pi(m, 0);
    for (int i = 1; i < m; ++i) {
        int j = pi[i - 1];
        while (j > 0 && p[i] != p[j]) {
            j = pi[j - 1];
        }
        if (p[i] == p[j]) {
            ++j;
        }
        pi[i] = j;
    }

    // 2. Bang chuyen: chi luu hang q < m.
    // Gia tri go[q][c] == m co nghia la vua khop ca mau.
    vector<array<int, 2>> go(m);
    for (int q = 0; q < m; ++q) {
        for (int c = 0; c <= 1; ++c) {
            char ch = static_cast<char>('0' + c);
            if (p[q] == ch) {
                go[q][c] = q + 1;
            } else if (q == 0) {
                go[q][c] = 0;
            } else {
                go[q][c] = go[pi[q - 1]][c];
            }
        }
    }

    // dp[j][q] ung voi lop do dai hien tai.
    vector<vector<int>> dp(k + 1, vector<int>(m, 0));
    vector<vector<int>> ndp(k + 1, vector<int>(m, 0));
    dp[0][0] = 1;

    for (int i = 0; i < n; ++i) {
        for (auto& row : ndp) {
            fill(row.begin(), row.end(), 0);
        }

        for (int j = 0; j <= min(i, k); ++j) {
            for (int q = 0; q < m; ++q) {
                int ways = dp[j][q];
                if (ways == 0) {
                    continue;
                }

                for (int c = 0; c <= 1; ++c) {
                    int nj = j + c;
                    if (nj > k) {
                        continue;
                    }

                    int nq = go[q][c];
                    if (nq == m) {
                        continue;  // Khong truy cap ndp[nj][m].
                    }

                    int& cell = ndp[nj][nq];
                    cell += ways;
                    if (cell >= MOD) {
                        cell -= MOD;
                    }
                }
            }
        }

        dp.swap(ndp);
    }

    int answer = 0;
    for (int q = 0; q < m; ++q) {
        answer += dp[k][q];
        if (answer >= MOD) {
            answer -= MOD;
        }
    }

    cout << answer << '\n';
    return 0;
}
~~~

### Chi tiết cần chú ý

- Mẫu không rỗng là điều kiện của đề, nên việc truy cập \(p[0]\) và tạo trạng thái 0 luôn hợp lệ.
- \(go\) chỉ có \(M\) hàng. Giá trị chuyển bằng \(M\) được kiểm tra và loại **trước khi** dùng làm chỉ số.
- Phải xóa toàn bộ \(\texttt{ndp}\) ở mỗi lớp. Sau thao tác đổi mảng, nó đang chứa dữ liệu cũ.
- Không cập nhật trực tiếp vào \(\texttt{dp}\): làm vậy có thể dùng lại ký tự vừa thêm trong cùng lớp và phá ý nghĩa độ dài.
- Mỗi số hạng được giữ nhỏ hơn \(MOD\). Tổng của hai số nhỏ hơn \(MOD\) tối đa là \(2{,}000{,}000{,}012\), vẫn nằm trong kiểu \(\texttt{int}\) 32 bit có dấu. Nếu thay phép cộng bằng phép nhân hoặc cộng dồn nhiều số chưa rút gọn, phải xét lại kiểu dữ liệu.
- Khi \(N=0,K=0\), vòng chuyển không chạy; tổng trạng thái khởi tạo cho đáp án 1.

## 8. Độ phức tạp và giới hạn tài nguyên

- Tính hàm tiền tố: \(O(M)\).
- Dựng bảng chuyển nhị phân: \(O(2M)\).
- DP: \(O(2N(K+1)M)\) thời gian.
- Bộ nhớ: \(O((K+1)M)\), do chỉ giữ hai lớp.

Với \(N=K=500\), \(M=50\), một chặn trên đơn giản là khoảng 25 triệu lượt thử chuyển. Thực tế vòng lặp chỉ xét \(j\le i\), nên số lượt còn nhỏ hơn chặn này.

Hai lớp DP chứa:

\[
2(K+1)M
\]

số nguyên. Ở giới hạn trên, phần dữ liệu số nguyên chiếm \(200{,}400\) byte, chưa kể phần quản lý của các vector. Đây là quy mô nhỏ hơn nhiều so với việc lưu mọi lớp độ dài.

Không nên áp dụng máy móc cho \(N=10^9\) hay \(K,N\) cùng rất lớn: tích số trạng thái và số lớp mới là thứ quyết định tính khả thi, không phải chỉ riêng việc “đã dùng DP”.

## 9. Vai trò của công thức tổ hợp trong lời giải

DP không thay thế hoàn toàn tư duy tổ hợp. Công thức giúp nhận diện trường hợp đặc biệt, hiểu không gian đáp án và tạo đối chiếu độc lập.

### 9.1. Không thể xuất hiện mẫu vì mẫu quá dài

Nếu \(M>N\), mọi chuỗi có đúng \(K\) ký tự \(\texttt{1}\) đều hợp lệ:

\[
ans=\binom{N}{K}\pmod{MOD}.
\]

Chương trình trên vẫn cho kết quả này mà không cần nhánh riêng.

Ở ràng buộc nhỏ, có thể tính tổ hợp bằng tam giác Pascal:

\[
C(n,0)=C(n,n)=1,
\qquad
C(n,k)=C(n-1,k-1)+C(n-1,k).
\]

Nếu dùng công thức giai thừa và nghịch đảo modulo, cần kiểm tra điều kiện của phép nghịch đảo. Trong bài này \(N<MOD\) và \(MOD\) là số nguyên tố nên các giai thừa từ \(0!\) đến \(N!\) đều có nghịch đảo modulo.

### 9.2. Mẫu cấm là hai ký tự một liên tiếp

Nếu \(P=\texttt{11}\), hai ký tự \(\texttt{1}\) không được kề nhau.

Đặt trước \(N-K\) ký tự \(\texttt{0}\). Chúng tạo ra \(N-K+1\) khe, gồm hai đầu chuỗi và các khoảng giữa hai số 0. Để không có hai số 1 kề nhau, mỗi khe chứa nhiều nhất một số 1.

Vì vậy:

\[
ans=\binom{N-K+1}{K}.
\]

Quy ước \(\binom{a}{b}=0\) nếu \(b<0\) hoặc \(b>a\). Công thức tự trả về 0 khi không đủ khe.

Ví dụ \(N=4,K=2\):

\[
\binom{4-2+1}{2}=\binom{3}{2}=3.
\]

Đây là công thức riêng cho mẫu \(\texttt{11}\), không phải công thức tổng quát cho mọi mẫu dài 2.

### 9.3. Công thức tổ hợp là nền, trạng thái chuỗi là ràng buộc

Nếu đề đếm chuỗi không có điều kiện vị trí, hãy tìm công thức trước. Khi tính hợp lệ phụ thuộc vào các ký tự gần cuối hoặc lịch sử khớp mẫu, hãy tìm trạng thái đủ để mô tả phần phụ thuộc đó.

Cách nhìn tổng quát:

\[
\text{lựa chọn tổ hợp}
+\text{bộ nhớ hữu hạn về mẫu}
\longrightarrow
\text{DP trên bộ đếm và trạng thái chuỗi}.
\]

Về số nguyên thông thường, đáp án không vượt quá \(\binom{N}{K}\). Tuy nhiên, không so sánh trực tiếp hai giá trị đã lấy modulo để kiểm tra bất đẳng thức: phép lấy dư không bảo toàn thứ tự.

## 10. Mở rộng: mẫu xuất hiện đúng R lần

Đây là một biến thể của cùng bài, không phải yêu cầu của chương trình ở trên.

Thay vì cấm hoàn toàn mẫu, yêu cầu mẫu xuất hiện đúng \(R\) lần, **tính cả những lần chồng lấn**. Nếu vẫn giữ điều kiện đúng \(K\) ký tự \(\texttt{1}\), thêm một chiều:

\[
f[i][j][r][q].
\]

Khi nối ký tự \(c\):

1. Tính \(t=go[q][c]\).
2. Nếu \(t<M\), giữ số lần xuất hiện và chuyển trạng thái chuỗi sang \(t\).
3. Nếu \(t=M\), tăng số lần xuất hiện thêm 1, rồi chuyển trạng thái chuỗi sang \(\pi[M-1]\).
4. Bỏ nhánh nếu số lần xuất hiện vượt \(R\) hoặc số ký tự \(\texttt{1}\) vượt \(K\).

Tại sao không đưa về 0 sau khi khớp mẫu? Vì một hậu tố của lần khớp vừa hoàn thành có thể là đầu của lần khớp tiếp theo.

Ví dụ với \(P=\texttt{101}\):

~~~text
Chuoi: 1 0 1 0 1
Lan 1: 1 0 1
Lan 2:     1 0 1
~~~

Sau lần khớp đầu, giữ trạng thái \(\pi[2]=1\), tương ứng ký tự \(\texttt{1}\) ở cuối. Hai ký tự tiếp theo \(\texttt{01}\) hoàn thành lần khớp thứ hai. Nếu đặt lại trạng thái 0, lời giải sẽ bỏ sót lần chồng lấn này.

Độ phức tạp của biến thể là \(O(N(K+1)(R+1)M)\) với bảng chữ cái nhị phân, bộ nhớ hai lớp là \(O((K+1)(R+1)M)\). Nếu đề không yêu cầu đúng \(K\) ký tự \(\texttt{1}\), bỏ chiều \(j\), không giữ một chiều đếm không cần thiết.

## 11. Chọn trạng thái theo dạng đề

| Điều kiện của đề | Công cụ phù hợp | Thông tin DP thường giữ |
|---|---|---|
| Đếm chuỗi theo số lượng ký tự, không ràng buộc mẫu | Tổ hợp hoặc DP đếm đơn giản | Độ dài, số ký tự đã dùng |
| Tránh một mẫu cố định | KMP và DP | Độ dài, trạng thái khớp |
| Tránh một mẫu, đúng \(K\) ký tự loại nào đó | KMP và DP đếm | Độ dài, số ký tự, trạng thái khớp |
| Một mẫu xuất hiện đúng \(R\) lần | KMP và DP đếm lần khớp | Độ dài, số lần, trạng thái khớp |
| Tránh nhiều mẫu | Automaton Aho–Corasick và DP | Độ dài, nút automaton, các bộ đếm cần thiết |

Với nhiều mẫu cấm, trạng thái Aho–Corasick phải được đánh dấu nguy hiểm cả khi mẫu kết thúc ở nút hiện tại **hoặc qua liên kết thất bại**. Không thể chỉ kiểm tra nút có đánh dấu kết thúc trực tiếp.

Ngược lại, với đúng một mẫu như bài trung tâm, KMP đã cung cấp đủ trạng thái; không cần đưa cấu trúc phức tạp hơn vào lời giải.

## 12. Tự tạo ca kiểm thử và đọc kết quả chấm

### 12.1. Các ca nhỏ có đáp án xác định

Mỗi dòng trong bảng là một lần chạy độc lập.

| \(N\) | \(K\) | \(P\) | Đáp án | Điều cần kiểm tra |
|---:|---:|---|---:|---|
| 0 | 0 | \(\texttt{1}\) | 1 | Khởi tạo chuỗi rỗng |
| 1 | 0 | \(\texttt{0}\) | 0 | Mẫu dài 1 bị hoàn thành ngay |
| 1 | 1 | \(\texttt{0}\) | 1 | Không loại nhầm ký tự còn lại |
| 4 | 2 | \(\texttt{11}\) | 3 | Cộng mọi trạng thái cuối |
| 3 | 2 | \(\texttt{1111}\) | 3 | Mẫu dài hơn chuỗi |
| 5 | 2 | \(\texttt{101}\) | 7 | Mẫu có tiền tố và hậu tố trùng nhau |
| 3 | 1 | \(\texttt{0}\) | 0 | Mọi chuỗi có số 0 đều bị cấm |
| 3 | 3 | \(\texttt{0}\) | 1 | Chuỗi duy nhất là \(\texttt{111}\) |
| 5 | 3 | \(\texttt{11}\) | 1 | Chỉ còn \(\texttt{10101}\) |
| 4 | 3 | \(\texttt{11}\) | 0 | Không đủ khe để tách các số 1 |

### 12.2. Đối chiếu bằng vét cạn trên dữ liệu nhỏ

Khi tự triển khai, có thể viết một chương trình tham chiếu riêng:

1. Chọn \(N\le 12\).
2. Sinh mọi mặt nạ từ 0 đến \(2^N-1\).
3. Chỉ giữ mặt nạ có đúng \(K\) bit 1.
4. Chuyển thành chuỗi có **đúng \(N\) ký tự**, giữ cả các số 0 ở đầu.
5. Dùng phép tìm xâu con trực tiếp để kiểm tra mẫu.
6. So sánh số đếm với kết quả DP.

Nên thử mọi \(K\) từ 0 đến \(N\), các mẫu ngắn và các mẫu có chồng lấn như \(\texttt{000}\), \(\texttt{111}\), \(\texttt{101}\), \(\texttt{0101}\).

Vét cạn ở đây là công cụ kiểm thử, không phải lời giải cho giới hạn chính.

### 12.3. Liên hệ lỗi với phản hồi hệ thống chấm

| Phản hồi | Các nguyên nhân nên kiểm tra |
|---|---|
| Wrong Answer | Quên cộng các trạng thái cuối; khởi tạo sai; không xóa lớp kế; nhầm xâu con với dãy con |
| Runtime Error | Dùng giá trị \(M\) làm chỉ số; truy cập ngoài mẫu; cấp phát sai khi xử lý dữ liệu ngoài điều kiện |
| Time Limit Exceeded | Sinh toàn bộ chuỗi; dò lại toàn bộ tiền tố cho mỗi bước; thêm các chiều DP không cần thiết |
| Memory Limit Exceeded | Lưu tất cả lớp độ dài dù chỉ cần hai lớp |
| Chỉ sai ở mẫu tự chồng lấn | Tự viết chuyển trạng thái sai; đặt về 0 sau khi khớp trong biến thể đếm số lần |

Khi nhận Wrong Answer, hãy giảm phản ví dụ về kích thước nhỏ rồi theo dõi các bộ \((i,j,q)\). Việc nhìn cả mảng lớn thường khó tìm nguyên nhân hơn việc xác định chính xác bước nối ký tự đầu tiên làm số đếm lệch.

## 13. Bài tự luyện

1. Bỏ điều kiện đúng \(K\) ký tự \(\texttt{1}\). Viết lại trạng thái và phân tích thời gian, bộ nhớ sau khi bỏ chiều không cần thiết.
2. Vẫn dùng chuỗi nhị phân, yêu cầu đúng \(K\) ký tự \(\texttt{1}\), nhưng mẫu phải xuất hiện **ít nhất một lần**. Tìm cách dùng kết quả bài trung tâm thay vì thêm chiều DP.
3. Yêu cầu mẫu xuất hiện đúng \(R\) lần. Mô tả phép chuyển cho mẫu có độ dài 1 và kiểm tra rằng không có trường hợp biên riêng bị bỏ sót.
4. Với \(P=\texttt{11}\), chứng minh đáp án bằng công thức khe rồi dùng nó đối chiếu nhiều cặp \(N,K\).

### Gợi ý tự đối chiếu

- Bài 1 chỉ cần \(dp[i][q]\), thời gian \(O(NM)\), bộ nhớ hai lớp \(O(M)\).
- Bài 2 lấy \(\binom{N}{K}-\text{avoid}(N,K,P)\). Khi tính modulo, chuẩn hóa thành \((\text{total}-\text{avoid}+MOD)\bmod MOD\).
- Bài 3 khi khớp mẫu dài 1, tăng số lần và trở về \(\pi[0]=0\). Mỗi ký tự phù hợp tạo đúng một lần xuất hiện mới.
- Bài 4 số khe là \(N-K+1\); chọn \(K\) khe phân biệt, mỗi khe đặt một ký tự \(\texttt{1}\).

## 14. Checklist trước khi nộp

- Đã xác định đối tượng đếm là chuỗi phân biệt, có phân biệt vị trí các ký tự.
- Đã phân biệt xâu con liên tiếp với dãy con.
- Mỗi trạng thái DP có ý nghĩa đầy đủ, không chỉ là một bộ chỉ số.
- Bảng chuyển giữ được các hậu tố có thể bắt đầu khớp lại.
- Trạng thái hoàn thành mẫu được loại trước khi truy cập mảng.
- Cập nhật theo lớp độ dài, không dùng lại dữ liệu vừa tạo.
- Đáp án cộng mọi trạng thái khớp chưa hoàn thành.
- Xử lý đúng \(N=0\), \(K=0\), \(K=N\), mẫu dài 1 và mẫu dài hơn chuỗi.
- Thời gian được ước lượng từ tích số lớp, số bộ đếm và số trạng thái chuỗi.
- Có ca nhỏ tự tính được và cách đối chiếu độc lập bằng tổ hợp hoặc vét cạn.

Điểm cốt lõi không nằm ở việc ghép tên “KMP + DP”. Hãy tìm phần lịch sử thật sự ảnh hưởng đến tương lai, mã hóa nó bằng trạng thái chuỗi, rồi dùng DP để đếm các cách đi qua những trạng thái đó.

