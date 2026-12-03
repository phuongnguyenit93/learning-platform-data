# Chi phí khôi phục lời giải bên cạnh chỉ tính giá trị tối ưu

Quy hoạch động (Dynamic Programming, DP) thường được giới thiệu như một cách tính giá trị tối ưu bằng cách giải các trạng thái con và lưu kết quả để tránh tính lặp. Nhưng trong nhiều bài toán, biết giá trị tối ưu vẫn chưa đủ. Ta còn cần biết **lựa chọn cụ thể nào tạo ra giá trị đó**: những món hàng nào được chọn, chuỗi con nào là lời giải, đường đi đi qua các đỉnh nào, hoặc các công việc được phân công ra sao.

Hai nhiệm vụ này có chi phí khác nhau:

- **Tính giá trị tối ưu:** tính \(OPT\), chẳng hạn tổng giá trị lớn nhất hoặc chi phí nhỏ nhất.
- **Khôi phục lời giải:** truy vết các quyết định để tạo ra một cấu hình cụ thể đạt \(OPT\).

Phần khôi phục thường rẻ hơn phần tính DP, nhưng không phải lúc nào cũng miễn phí. Nó có thể cần bảng quyết định hoặc con trỏ tiền nhiệm, thêm bộ nhớ, thêm lượt duyệt, hoặc thậm chí tính lại các trạng thái đã bỏ đi khi tối ưu bộ nhớ. Vì vậy, khi phân tích thuật toán, cần ghi riêng thời gian và bộ nhớ của hai giai đoạn.

## 1. Giá trị tối ưu và lời giải tối ưu là hai đầu ra khác nhau

Giả sử một bài toán có các lời giải khả thi \(S\), mỗi lời giải có giá trị \(value(S)\). Bài toán tối đa hóa tìm:

\[
OPT=\max_{S\in\mathcal{F}} value(S)
\]

trong đó \(\mathcal{F}\) là tập lời giải khả thi.

Một thuật toán DP có thể chỉ trả về số \(OPT\). Nhưng ứng dụng thường cần một lời giải \(S^*\) sao cho:

\[
S^*\in\mathcal{F}
\quad\text{và}\quad
value(S^*)=OPT
\]

Ví dụ:

| Bài toán | Giá trị DP có thể trả về | Lời giải cần khôi phục |
|---|---|---|
| Ba lô 0/1 | Tổng giá trị lớn nhất | Danh sách món hàng được chọn |
| Dãy con chung dài nhất (LCS) | Độ dài LCS | Chính chuỗi con chung |
| Đường đi ngắn nhất | Khoảng cách nhỏ nhất | Danh sách đỉnh trên đường đi |
| Lập lịch | Tổng lợi ích lớn nhất hoặc độ trễ nhỏ nhất | Các công việc và thứ tự thực hiện |
| Cắt thanh | Doanh thu tối đa | Các độ dài đoạn được cắt |

Nếu yêu cầu chỉ là giá trị, không cần trả chi phí để dựng một cấu hình không được sử dụng. Nếu yêu cầu đầu ra là một lời giải cụ thể, phân tích chỉ phần điền bảng DP là chưa đầy đủ.

## 2. Mô hình hai giai đoạn

Gọi:

- \(N\): số trạng thái DP được tính.
- \(E\): tổng số chuyển tiếp được xét giữa các trạng thái.
- \(L\): độ dài hoặc kích thước biểu diễn của lời giải được xuất ra.
- \(C_{\text{DP}}\): thời gian tính các giá trị tối ưu.
- \(C_{\text{recon}}\): thời gian khôi phục lời giải.

Tổng thời gian là:

\[
T_{\text{total}}=C_{\text{DP}}+C_{\text{recon}}+C_{\text{output}}
\]

Nếu mỗi trạng thái được xử lý một lần và mỗi chuyển tiếp được xét trong thời gian hằng số, chi phí DP thường là:

\[
C_{\text{DP}}=O(N+E)
\]

Khôi phục lời giải phụ thuộc cách lưu quyết định:

- Nếu mỗi bước đi theo một con trỏ tiền nhiệm, chi phí thường \(O(L)\).
- Nếu mỗi bước phải kiểm tra tối đa \(d\) chuyển tiếp, chi phí có thể \(O(Ld)\).
- Nếu phải quét lại nhiều trạng thái hoặc tính lại các bảng con, chi phí có thể lớn hơn đáng kể.

Việc ghi ra \(L\) phần tử cần ít nhất \(\Omega(L)\) thời gian trong mô hình mỗi phần tử được xuất bằng một thao tác. Do đó, ngay cả khi truy vết rất đơn giản, không thể xuất một lời giải dài \(L\) trong thời gian nhỏ hơn bậc \(L\).

Về bộ nhớ, cần tách:

\[
S_{\text{total}}=
S_{\text{DP}}+
S_{\text{decision}}+
S_{\text{reconstruction}}+
S_{\text{output}}
\]

Một số vùng có thể dùng chung hoặc được giải phóng trước khi tạo vùng khác, nên khi tính bộ nhớ đỉnh cần xét vùng nào cùng tồn tại tại một thời điểm.

## 3. Các chiến lược khôi phục lời giải

Có bốn chiến lược phổ biến.

### Lưu toàn bộ bảng giá trị rồi truy vết ngược

Ta giữ bảng DP đủ lâu để từ trạng thái cuối lần theo các trạng thái trước đó. Ở mỗi bước, so sánh giá trị hiện tại với các trạng thái tiền nhiệm để xác định quyết định đã tạo ra nó.

- Ưu điểm: không cần bảng quyết định riêng nếu chuyển tiếp có thể suy ra từ các giá trị.
- Chi phí: phải giữ bảng DP; truy vết có thể cần kiểm tra các chuyển tiếp.
- Phù hợp: bảng không quá lớn và mỗi trạng thái có ít tiền nhiệm.

### Lưu quyết định hoặc con trỏ tiền nhiệm

Trong lúc tính DP, lưu lựa chọn đã tạo ra giá trị tối ưu của từng trạng thái. Sau khi hoàn tất, bắt đầu từ trạng thái đích và lần theo các quyết định.

- Ưu điểm: truy vết nhanh và ít phải suy luận lại.
- Chi phí: thêm bộ nhớ cho bảng quyết định hoặc con trỏ.
- Phù hợp: cần khôi phục thường xuyên, muốn truy vết đơn giản hoặc bảng giá trị đã được nén.

### Tính lại các trạng thái cần thiết

Không lưu toàn bộ quyết định. Khi cần khôi phục, tính lại một phần DP để biết lựa chọn trước đó.

- Ưu điểm: giảm bộ nhớ lưu lâu dài.
- Chi phí: thời gian tính lại có thể tăng đáng kể.
- Phù hợp: bộ nhớ là giới hạn chính và có thể chấp nhận thời gian bổ sung.

### Chia để trị hoặc lưu mốc trung gian

Lưu một số hàng, cột hoặc trạng thái tại các mốc. Khi truy vết, tính lại từng đoạn giữa hai mốc. Một số thuật toán như Hirschberg chia bài toán khôi phục thành các bài toán con để giảm bộ nhớ.

- Ưu điểm: cân bằng giữa bộ nhớ và thời gian tính lại.
- Chi phí: thuật toán và chứng minh phức tạp hơn.
- Phù hợp: bảng DP đầy đủ quá lớn, nhưng vẫn cần dựng lời giải.

## 4. Ví dụ 1: Ba lô 0/1 — từ giá trị tối ưu đến danh sách món hàng

Có \(n\) món hàng. Món \(i\) có trọng lượng \(w_i\) và giá trị \(v_i\). Ba lô có sức chứa \(W\). Mỗi món được chọn tối đa một lần.

Đặt:

\[
DP[i][c]
\]

là giá trị lớn nhất có thể đạt được khi xét \(i\) món đầu tiên với sức chứa \(c\).

Công thức:

\[
DP[i][c]=
\begin{cases}
DP[i-1][c], & w_i>c\\
\max(DP[i-1][c],DP[i-1][c-w_i]+v_i), & w_i\leq c
\end{cases}
\]

Điều kiện cơ sở:

\[
DP[0][c]=0
\]

Có \(O(nW)\) trạng thái, mỗi trạng thái tính trong \(O(1)\), nên:

\[
T_{\text{DP}}=O(nW)
\]

Bảng đầy đủ cần \(O(nW)\) ô nhớ.

### Khôi phục bằng cách so sánh hai hàng

Sau khi tính \(DP[n][W]\), bắt đầu từ \(i=n\), \(c=W\). Với mỗi món:

- Nếu \(DP[i][c]=DP[i-1][c]\), có thể bỏ món \(i\) và giảm \(i\).
- Nếu giá trị khác nhau, lựa chọn tối ưu hiện tại cần món \(i\); ghi nhận món đó, giảm sức chứa \(c\) đi \(w_i\), rồi giảm \(i\).

Pseudocode:

~~~python
def reconstruct_knapsack(dp, weights, n, capacity):
    chosen = []

    for i in range(n, 0, -1):
        if dp[i][capacity] == dp[i - 1][capacity]:
            continue

        chosen.append(i - 1)
        capacity -= weights[i - 1]

    chosen.reverse()
    return chosen
~~~

Mỗi bước giảm \(i\) đi 1, nên có tối đa \(n\) bước. Khôi phục tốn \(O(n)\) thời gian và \(O(k)\) bộ nhớ cho danh sách \(k\) món được chọn (không tính vùng lưu bảng DP đã có).

### Ví dụ cụ thể

Có ba món:

| Món | Trọng lượng | Giá trị |
|---:|---:|---:|
| 1 | 2 | 3 |
| 2 | 3 | 4 |
| 3 | 4 | 5 |

Sức chứa \(W=5\). Lời giải tối ưu chọn món 1 và món 2, có tổng trọng lượng 5 và tổng giá trị 7.

Khi truy vết từ \(DP[3][5]=7\):

1. \(DP[3][5]=DP[2][5]=7\), bỏ món 3.
2. \(DP[2][5]=7\neq DP[1][5]=3\), chọn món 2, sức chứa còn 2.
3. \(DP[1][2]=3\neq DP[0][2]=0\), chọn món 1, sức chứa còn 0.

Kết quả khôi phục là \(\{1,2\}\), có giá trị 7.

Nếu hai lựa chọn cùng đạt giá trị tối ưu, phép so sánh bằng nhau cho phép bỏ món hiện tại và vẫn giữ được một lời giải tối ưu. Nếu muốn một quy tắc chọn cụ thể trong các lời giải đồng hạng, cần xác định tie-breaking rõ ràng.

### Lưu bảng quyết định riêng

Thay vì giữ toàn bộ bảng giá trị, có thể lưu một bit **take[i][c]** cho biết trạng thái \((i,c)\) có chọn món \(i\) hay không. Khi truy vết:

- Nếu bit là 1, ghi nhận món \(i\) và giảm sức chứa.
- Nếu bit là 0, bỏ qua món.
- Sau mỗi bước, giảm \(i\).

Bảng bit có \(O(nW)\) bit, trong khi bảng giá trị có \(O(nW)\) số nguyên. Cách này hữu ích khi giá trị DP có kích thước lớn hoặc bảng giá trị chỉ được dùng trong lúc tính.

## 5. Tối ưu bộ nhớ DP có thể làm khôi phục khó hơn

Với ba lô 0/1, có thể nén bảng hai chiều thành mảng một chiều:

\[
dp[c]=\text{giá trị tốt nhất với sức chứa }c
\]

Cập nhật sức chứa theo thứ tự giảm:

~~~python
dp = [0] * (W + 1)

for i in range(n):
    for c in range(W, weights[i] - 1, -1):
        dp[c] = max(dp[c], dp[c - weights[i]] + values[i])
~~~

Duyệt \(c\) giảm bảo đảm mỗi món chỉ được dùng một lần. Bộ nhớ giá trị giảm từ \(O(nW)\) xuống \(O(W)\).

Nhưng sau khi hoàn tất, mảng **dp** chỉ còn hàng cuối cùng. Các giá trị của hàng trước đã bị ghi đè. Không thể dùng trực tiếp phép so sánh \(DP[i][c]\) với \(DP[i-1][c]\) vì hàng trước không còn tồn tại.

Có ba lựa chọn:

1. **Giữ bảng quyết định:** lưu một bit cho mỗi cặp \((i,c)\), trong khi vẫn dùng mảng giá trị một chiều. Thời gian DP vẫn \(O(nW)\), bộ nhớ là \(O(W)\) số giá trị cộng \(O(nW)\) bit quyết định.
2. **Tính lại các tiền tố:** khi truy vết món \(i\), tính lại DP cho \(i-1\) món để so sánh. Cách đơn giản này có thể tốn \(O(W\sum_{i=1}^{n}i)=O(n^2W)\) thời gian, nhưng chỉ cần \(O(W)\) bộ nhớ giá trị tại một thời điểm.
3. **Dùng chia để trị hoặc checkpoint:** lưu một số mốc của DP, rồi tính lại từng đoạn để khôi phục. Cách này giảm phần quyết định phải lưu và giới hạn lượng tính lại, nhưng cần thiết kế riêng cho bài toán.

Ví dụ này cho thấy tối ưu bộ nhớ của giai đoạn tính giá trị có thể làm mất thông tin cần cho giai đoạn dựng lời giải. Không thể kết luận toàn bộ thuật toán dùng \(O(W)\) bộ nhớ nếu sau đó vẫn cần một bảng quyết định \(O(nW)\) bit.

## 6. Ví dụ 2: LCS — truy vết trên bảng và Hirschberg

Cho hai chuỗi \(X\) có độ dài \(m\), \(Y\) có độ dài \(n\). Dãy con chung dài nhất (Longest Common Subsequence, LCS) là dãy ký tự xuất hiện theo đúng thứ tự trong cả hai chuỗi, không nhất thiết liên tiếp.

Đặt \(DP[i][j]\) là độ dài LCS của hai tiền tố \(X[0:i]\) và \(Y[0:j]\).

\[
DP[i][j]=
\begin{cases}
0, & i=0\text{ hoặc }j=0\\
DP[i-1][j-1]+1, & X[i-1]=Y[j-1]\\
\max(DP[i-1][j],DP[i][j-1]), & X[i-1]\neq Y[j-1]
\end{cases}
\]

Có \(O(mn)\) trạng thái, nên tính độ dài LCS mất \(O(mn)\) thời gian và bảng đầy đủ dùng \(O(mn)\) bộ nhớ.

### Khôi phục bằng truy vết ngược

Bắt đầu tại \((m,n)\):

- Nếu \(X[i-1]=Y[j-1]\), ký tự này thuộc một LCS; ghi lại nó rồi đi đến \((i-1,j-1)\).
- Nếu hai ký tự khác nhau và \(DP[i-1][j]\geq DP[i][j-1]\), đi lên \((i-1,j)\).
- Ngược lại, đi sang trái \((i,j-1)\).
- Dừng khi \(i=0\) hoặc \(j=0\).

Các ký tự được thu thập theo chiều ngược, nên cần đảo lại trước khi trả về.

Mỗi bước giảm ít nhất một chỉ số. Vì vậy, số bước truy vết không vượt quá \(m+n\), và:

\[
T_{\text{recon}}=O(m+n)
\]

Lời giải đầu ra có độ dài không vượt quá \(\min(m,n)\). Nếu chỉ cần độ dài, có thể nén DP xuống \(O(\min(m,n))\) bộ nhớ bằng hai hàng. Nhưng hai hàng cuối không đủ để truy vết trực tiếp toàn bộ đường đi trong bảng.

### Hirschberg: khôi phục với bộ nhớ tuyến tính

Thuật toán Hirschberg khôi phục một LCS mà không cần giữ toàn bộ bảng \(m\times n\):

1. Chia chuỗi \(X\) thành hai nửa \(X_L\), \(X_R\).
2. Dùng DP hai hàng để tính độ dài LCS giữa \(X_L\) và mọi tiền tố của \(Y\).
3. Tính tương tự độ dài LCS giữa \(X_R\) và mọi hậu tố của \(Y\).
4. Chọn vị trí chia \(j\) sao cho tổng hai độ dài đạt cực đại.
5. Đệ quy khôi phục LCS của hai cặp đoạn con tương ứng.
6. Ghép hai kết quả.

Mỗi mức thực hiện lượng công việc tuyến tính theo kích thước hai chuỗi con ở mức đó; tổng thời gian vẫn là \(O(mn)\). Bộ nhớ phụ có thể giảm xuống \(O(\min(m,n))\) cho các hàng DP và phần quản lý đệ quy, không tính chuỗi đầu ra. Hằng số thời gian và độ phức tạp cài đặt cao hơn so với cách giữ bảng đầy đủ.

Đây là một ví dụ rõ ràng về việc thay đổi chiến lược khôi phục để đổi thời gian và bộ nhớ.

## 7. Lưu con trỏ tiền nhiệm trong bài toán đường đi

Trong nhiều bài toán đường đi, mỗi trạng thái biểu diễn một đỉnh hoặc một cặp trạng thái. Khi tìm được một giá trị tốt hơn cho đỉnh \(v\) qua đỉnh \(u\), ta lưu:

\[
parent[v]=u
\]

Ví dụ, trong thuật toán đường đi ngắn nhất trên đồ thị có trọng số không âm, khi cập nhật:

\[
dist[v]>dist[u]+w(u,v)
\]

ta đặt:

\[
dist[v]=dist[u]+w(u,v),
\qquad parent[v]=u
\]

Sau khi tìm được khoảng cách đến đích \(t\), lần theo **parent[t]**, **parent[parent[t]]**, ... cho đến nguồn \(s\), rồi đảo thứ tự danh sách.

Nếu có \(V\) đỉnh:

- Mảng **dist** cần \(O(V)\) bộ nhớ.
- Mảng **parent** cần thêm \(O(V)\) bộ nhớ.
- Truy vết một đường đi dài \(L\) cần \(O(L)\) thời gian.
- Xuất đường đi cũng cần \(O(L)\) thời gian.

Việc lưu một con trỏ tiền nhiệm cho mỗi đỉnh thường không làm thay đổi bậc thời gian của thuật toán tìm đường, nhưng làm tăng bộ nhớ thêm \(O(V)\). Nếu chỉ cần khoảng cách, có thể bỏ mảng **parent**.

Nếu có nhiều đường đi cùng khoảng cách tối ưu, cập nhật **parent** chỉ lưu một lựa chọn. Muốn lưu tất cả đường đi tối ưu, phải giữ tập tiền nhiệm và việc liệt kê kết quả có thể tốn thời gian theo số lượng đường đi; số đường đi tối ưu có thể rất lớn, thậm chí tăng theo hàm mũ.

## 8. Khôi phục một lời giải hay tất cả lời giải tối ưu?

Một trạng thái DP có thể có nhiều lựa chọn cùng đạt giá trị tối ưu.

Ví dụ:

\[
DP[s]=\max(DP[p_1]+w_1,\ DP[p_2]+w_2)
\]

Nếu hai vế bằng nhau, có ít nhất hai tiền nhiệm tối ưu. Có ba yêu cầu khác nhau:

- **Một lời giải tối ưu bất kỳ:** chỉ cần lưu một lựa chọn đạt tối ưu.
- **Một lời giải tối ưu theo quy tắc:** cần tie-breaking nhất quán, ví dụ ưu tiên chỉ số nhỏ hơn hoặc ưu tiên không chọn phần tử hiện tại.
- **Tất cả lời giải tối ưu:** phải lưu hoặc tái tạo mọi nhánh đồng hạng, rồi liệt kê các kết hợp.

Yêu cầu cuối có thể làm chi phí đầu ra rất lớn. Nếu có \(K\) lời giải cần xuất, thời gian ít nhất là \(\Omega(\text{kích thước tổng của }K\text{ lời giải})\). Không thể gộp chi phí này vào chi phí khôi phục một lời giải duy nhất.

Cần phân biệt việc đếm số lời giải tối ưu với việc liệt kê chúng. Trong nhiều bài toán có cấu trúc DP phù hợp, có thể đếm số cách mà không cần dựng từng lời giải; chi phí cụ thể còn phụ thuộc số trạng thái và kích thước các số đếm. Liệt kê toàn bộ vẫn có thể mất thời gian theo cấp số mũ nếu số kết quả rất lớn.

## 9. Bộ nhớ quyết định: số bit cần lưu

Nếu mỗi trạng thái có tối đa \(d\) lựa chọn, với \(d\geq2\), để ghi một lựa chọn ta cần khoảng:

\[
\lceil\log_2 d\rceil
\]

bit, giả sử các lựa chọn được mã hóa bằng một chỉ số.

Với \(N\) trạng thái, lưu một quyết định cho mỗi trạng thái cần:

\[
O(N\log d)\text{ bit}
\]

Nếu \(d=1\), không cần lưu lựa chọn vì chỉ có một chuyển tiếp. Nếu \(d\) là hằng số lớn hơn 1, bộ nhớ quyết định là \(O(N)\) bit. Trong thực tế, cài đặt có thể dùng một byte hoặc một số nguyên cho mỗi trạng thái nên lượng bộ nhớ vật lý lớn hơn biểu diễn bit tối thiểu.

Nếu mỗi trạng thái cần lưu một mã tiền nhiệm trong tập \(N\) trạng thái, một mã cần \(O(\log N)\) bit; tổng cộng \(O(N\log N)\) bit. Nhưng nếu cấu trúc trạng thái có thể biểu diễn tiền nhiệm bằng một số chỉ số nhỏ hoặc phép biến đổi cố định, chi phí có thể thấp hơn.

Khi báo cáo bộ nhớ, hãy nói rõ đang đếm số ô, số byte hay số bit. Không nên so sánh trực tiếp \(O(N)\) số nguyên với \(O(N)\) bit như thể chúng có cùng lượng bộ nhớ.

## 10. Đổi thời gian lấy bộ nhớ: lưu, tính lại hay checkpoint?

Có thể hình dung ba điểm lựa chọn:

| Chiến lược | Bộ nhớ lưu quyết định | Thời gian khôi phục | Khi phù hợp |
|---|---:|---:|---|
| Lưu mọi quyết định | \(O(N)\) mục hoặc số bit tương ứng | Thường \(O(L)\) | Muốn truy vết nhanh, bộ nhớ đủ |
| Tính lại từ đầu/tiền tố | Ít hoặc không lưu quyết định | Có thể tăng nhiều lần | Bộ nhớ rất hạn chế, thời gian dư |
| Checkpoint theo khối | Ít hơn lưu toàn bộ | Có thêm thời gian tính lại | Muốn cân bằng hai tài nguyên |

Với checkpoint, giả sử chia \(n\) bước thành các khối dài \(B\). Ta lưu trạng thái DP ở mỗi ranh giới khối, nên có khoảng \(n/B\) checkpoint. Khi khôi phục một khối, ta nạp checkpoint đầu khối và tính lại các bước bên trong để tái tạo quyết định.

Nếu mỗi checkpoint có kích thước \(S\), bộ nhớ checkpoint là khoảng \(O((n/B)S)\). Bộ nhớ tạm để tính lại một khối phụ thuộc số trạng thái cần giữ trong khối. Việc chọn \(B\) tạo ra đánh đổi: khối nhỏ cần nhiều checkpoint hơn nhưng ít tính lại hơn; khối lớn giảm checkpoint nhưng cần tái tính nhiều hơn.

Checkpointing thường gặp trong tối ưu hóa bộ nhớ cho thuật toán chuỗi, mô phỏng, tính gradient và các quy trình có trạng thái tuần tự. Cách áp dụng cụ thể phụ thuộc việc một trạng thái có thể được tái tạo từ checkpoint hay không.

## 11. Không gian đầu ra và không gian phụ

Khi nói thuật toán khôi phục dùng \(O(L)\) bộ nhớ, cần hỏi vùng lưu lời giải có được tính là bộ nhớ phụ không.

- **Không gian đầu ra:** vùng chứa lời giải được trả về, thường có kích thước \(O(L)\).
- **Không gian phụ:** bộ nhớ dùng trong quá trình tính toán ngoài đầu vào và đầu ra, theo quy ước của bài phân tích.
- **Bộ nhớ đỉnh:** tổng lượng bộ nhớ cùng tồn tại, bao gồm bảng DP, quyết định, ngăn xếp và đầu ra nếu tất cả cùng được giữ.

Ví dụ, truy vết một đường đi bằng mảng **parent** có thể chỉ cần \(O(1)\) biến phụ ngoài danh sách kết quả. Nhưng nếu danh sách kết quả được tính vào bộ nhớ sử dụng, nó vẫn cần \(O(L)\) phần tử.

Một thuật toán có thể khôi phục bằng cách ghi trực tiếp vào bộ đệm đầu ra, giảm nhu cầu tạo danh sách trung gian. Tuy nhiên, bộ đệm đầu ra vẫn chiếm dung lượng theo kích thước kết quả.

## 12. Lỗi thường gặp khi phân tích chi phí khôi phục

**Chỉ báo cáo thời gian điền bảng DP.** Nếu đầu ra cần danh sách lựa chọn, đường đi hoặc chuỗi, phải tính thêm truy vết và xuất kết quả.

**Cho rằng truy vết luôn miễn phí.** Mỗi bước có thể cần tìm tiền nhiệm hoặc kiểm tra nhiều chuyển tiếp; chi phí phụ thuộc cấu trúc trạng thái.

**Nén bộ nhớ nhưng vẫn kỳ vọng truy vết từ bảng đã xóa.** DP một chiều có thể mất các giá trị trung gian cần cho quyết định. Cần lưu lựa chọn hoặc có kế hoạch tính lại.

**Lưu toàn bộ trạng thái mà không cần thiết.** Nếu mỗi trạng thái chỉ cần một bit lựa chọn, có thể không cần giữ thêm một bảng số nguyên thứ hai.

**Không xác định tie-breaking.** Nhiều lựa chọn cùng tối ưu có thể tạo ra các lời giải khác nhau. Nếu yêu cầu đầu ra có quy tắc, phải mã hóa quy tắc đó.

**Nhầm một lời giải với tất cả lời giải.** Liệt kê mọi lời giải tối ưu có thể có chi phí đầu ra theo hàm mũ.

**Bỏ qua kích thước đầu ra.** Một lời giải gồm \(L\) phần tử cần ít nhất \(\Omega(L)\) thao tác để tạo và xuất.

**Tính trùng bộ nhớ.** Bảng DP, bảng quyết định và dữ liệu đầu ra có thể được giải phóng ở các thời điểm khác nhau; phải tính bộ nhớ cùng tồn tại khi tìm bộ nhớ đỉnh.

## 13. Quy trình phân tích một thuật toán DP có khôi phục lời giải

Khi mô tả thuật toán, hãy làm rõ các bước:

1. Xác định trạng thái và giá trị tối ưu mà mỗi trạng thái lưu.
2. Ghi công thức chuyển và số chuyển tiếp được xét.
3. Tính thời gian và bộ nhớ của giai đoạn điền DP.
4. Xác định thông tin cần để biết lựa chọn tối ưu: bảng giá trị, bit quyết định hay con trỏ tiền nhiệm.
5. Chọn cách khôi phục: truy vết, lưu lựa chọn, tính lại, checkpoint hoặc chia để trị.
6. Đếm số bước truy vết và số chuyển tiếp phải kiểm tra.
7. Tính kích thước lời giải \(L\) và chi phí xuất.
8. Tính bộ nhớ quyết định, bộ nhớ tạm, ngăn xếp và đầu ra.
9. Nêu cách xử lý nhiều lời giải đồng hạng.
10. Nếu nén DP, xác minh thông tin còn lại có đủ để khôi phục hoặc mô tả chính xác phần tính lại.

Một bảng kết quả phân tích nên trình bày riêng:

| Thành phần | Thời gian | Bộ nhớ |
|---|---|---|
| Tính giá trị DP | \(T_{\text{DP}}\) | \(S_{\text{DP}}\) |
| Lưu quyết định/tiền nhiệm | Thường cộng vào lúc cập nhật | \(S_{\text{decision}}\) |
| Khôi phục | \(T_{\text{recon}}\) | \(S_{\text{recon}}\) |
| Xuất lời giải | \(\Omega(L)\) | \(S_{\text{output}}\) |
| Toàn bộ | Tổng các giai đoạn | Bộ nhớ đỉnh theo thời điểm cùng tồn tại |

## 14. Tự kiểm tra

**Câu 1.** Vì sao tính được giá trị tối ưu của bài toán ba lô chưa đồng nghĩa với việc đã có danh sách món hàng được chọn?

**Gợi ý:** Giá trị tối ưu chỉ là một số. Muốn có danh sách món hàng, cần biết quyết định chọn/bỏ ở các trạng thái trên đường truy vết.

**Câu 2.** Với bảng DP ba lô \(DP[i][c]\), có thể khôi phục một lời giải trong bao nhiêu thời gian?

**Gợi ý:** Nếu mỗi bước so sánh hai hàng và giảm \(i\) một đơn vị, có tối đa \(n\) bước, nên \(O(n)\) ngoài chi phí xuất kết quả.

**Câu 3.** Vì sao nén bảng ba lô thành một chiều có thể làm mất khả năng truy vết?

**Gợi ý:** Các hàng trước bị ghi đè. Muốn khôi phục cần lưu bit quyết định, giữ thêm thông tin hoặc tính lại.

**Câu 4.** Bảng LCS đầy đủ cần bao nhiêu thời gian và bộ nhớ để tính độ dài? Truy vết cần bao nhiêu thời gian?

**Gợi ý:** Tính bảng là \(O(mn)\) thời gian và \(O(mn)\) bộ nhớ; truy vết đi qua tối đa \(m+n\) bước, nên \(O(m+n)\).

**Câu 5.** Lưu mảng **parent** trong bài toán đường đi ngắn nhất có tác dụng gì và tốn thêm bao nhiêu bộ nhớ?

**Gợi ý:** Nó lưu tiền nhiệm để dựng lại đường đi; thường tốn \(O(V)\) bộ nhớ cho \(V\) đỉnh.

**Câu 6.** Vì sao liệt kê tất cả lời giải tối ưu có thể tốn thời gian theo hàm mũ dù tính giá trị tối ưu chỉ tốn đa thức?

**Gợi ý:** Số lời giải đồng hạng có thể rất lớn. Chỉ riêng việc xuất \(K\) lời giải đã cần thời gian tỷ lệ với tổng kích thước đầu ra.

**Câu 7.** Checkpointing tạo ra đánh đổi nào?

**Gợi ý:** Lưu ít mốc hơn giảm bộ nhớ nhưng phải tính lại nhiều hơn khi khôi phục; lưu nhiều mốc tăng bộ nhớ nhưng giảm công việc tính lại.

