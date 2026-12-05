# Không gian trạng thái và ý nghĩa của một trạng thái

Khi thiết kế quy hoạch động, quyết định quan trọng đầu tiên không phải là chọn mảng một chiều hay hai chiều, mà là xác định **một trạng thái đại diện cho bài toán con nào**. Nếu trạng thái thiếu thông tin, hai bài toán con có kết quả khác nhau có thể bị gộp nhầm. Nếu trạng thái giữ quá nhiều lịch sử không cần thiết, số trạng thái tăng lên và cơ hội chia sẻ kết quả bị bỏ lỡ. Một mô hình trạng thái tốt phải vừa đủ để xác định kết quả của bài toán con, đồng thời cho phép xây dựng các trạng thái nhỏ hơn hoặc đã biết.

**Không gian trạng thái** là tập hợp tất cả trạng thái mà thuật toán có thể cần xem xét. Mỗi trạng thái có một ý nghĩa rõ ràng, chẳng hạn số cách đến một ô, giá trị lớn nhất với một sức chứa, hoặc độ dài dãy con tăng kết thúc tại một vị trí. Bảng dp chỉ là cách lưu các giá trị đó; bản thân mảng hay bảng không định nghĩa ý nghĩa của trạng thái.

Bài học thuộc chương **Quy hoạch động** của module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. Module phân tích tính đúng đắn, thời gian và bộ nhớ bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời xem xét cận dưới, độ khó, thuật toán song song, chi phí I/O và đo thực nghiệm. Trong bài này, ta tập trung xây dựng không gian trạng thái đủ chính xác để mô hình hóa bài toán con, chứng minh chuyển tiếp và tính đúng thời gian, bộ nhớ.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích trạng thái quy hoạch động là gì và phân biệt trạng thái với ô nhớ trong bảng dp.
- Mô tả bằng lời chính xác giá trị được lưu tại mỗi trạng thái.
- Xác định những thông tin bắt buộc phải có trong trạng thái để kết quả không phụ thuộc lịch sử đã đi đến đó.
- Phân biệt trạng thái thiếu thông tin, trạng thái đủ thông tin và trạng thái chứa thông tin thừa.
- Xây dựng không gian trạng thái, trạng thái đầu, trạng thái kết thúc và các chuyển tiếp.
- Phân tích số trạng thái, số chuyển tiếp, thời gian và bộ nhớ.
- Nhận biết khi không gian trạng thái quá lớn và cân nhắc cách biểu diễn thưa hoặc nén bộ nhớ.

## 1. Trạng thái là mô tả của một bài toán con

Quy hoạch động giải một bài toán bằng cách chia nó thành các bài toán con có cấu trúc lặp lại. Để lưu và tái sử dụng kết quả, thuật toán cần một cách nhận diện bài toán con. Cách nhận diện đó là **trạng thái**.

Ta có thể xem trạng thái \(s\) là một mô tả đủ của bài toán con. Giá trị quy hoạch động tại trạng thái đó được ký hiệu:

\[
DP[s]
\]

Ý nghĩa của \(DP[s]\) phụ thuộc vào bài toán. Nó có thể là:

- Số cách để đạt đến trạng thái \(s\).
- Chi phí nhỏ nhất để đạt đến \(s\).
- Giá trị lớn nhất có thể đạt được trong điều kiện của \(s\).
- Một giá trị đúng/sai cho biết có thể đạt đến \(s\) hay không.
- Độ dài hoặc một đại lượng tối ưu gắn với \(s\).

Không được mặc định mọi trạng thái đều lưu một giá trị tối ưu. Trước khi viết công thức, hãy mô tả bằng một câu đầy đủ: “DP[s] là ... trong điều kiện ...”.

### Trạng thái không đồng nghĩa với ô trong mảng

Ví dụ, nếu trạng thái là cặp \((i,j)\), ta có thể lưu nó trong dp[i][j]. Nếu trạng thái là tập con \(S\) và một đỉnh \(v\), ta có thể mã hóa tập \(S\) thành bitmask rồi lưu dp[mask][v].

Mảng chỉ là cấu trúc vật lý để tra cứu. Trạng thái là ý nghĩa logic của khóa. Một cách lưu khác nhau vẫn có thể biểu diễn cùng một không gian trạng thái; ngược lại, hai mảng có cùng kích thước có thể lưu những trạng thái hoàn toàn khác nhau.

### Một trạng thái phải trả lời được câu hỏi nào?

Khi đã biết trạng thái \(s\), ta cần xác định:

1. Bài toán con nào đang được giải?
2. Kết quả của bài toán con được định nghĩa ra sao?
3. Những trạng thái nào có thể dẫn đến \(s\), hoặc được dùng để tính \(s\)?
4. Kết quả có phụ thuộc vào lịch sử trước đó ngoài những gì đã ghi trong \(s\) hay không?

Nếu câu hỏi thứ tư có câu trả lời “có”, trạng thái hiện tại chưa đủ thông tin hoặc thuật toán đang dựa vào dữ liệu ngoài trạng thái mà chưa mô hình hóa.

## 2. Không gian trạng thái là tập những trạng thái có thể có

Gọi \(S\) là không gian trạng thái. Một trạng thái thường được biểu diễn bằng một hoặc nhiều thành phần:

- Một chỉ số \(i\), ví dụ vị trí đang xét trong dãy.
- Một cặp chỉ số \((i,j)\), ví dụ hai tiền tố của hai chuỗi.
- Một vị trí \((r,c)\) trên lưới.
- Một chỉ số cùng tài nguyên còn lại \((i,w)\).
- Một tập con hoặc bitmask \(M\), có thể đi kèm vị trí hiện tại.
- Một bộ tham số mô tả giai đoạn, vị trí và điều kiện của bài toán.

Không gian trạng thái có thể là tích Descartes của các miền giá trị. Nếu trạng thái có \(k\) thành phần và thành phần thứ \(q\) có \(m_q\) giá trị, số tổ hợp tối đa là:

\[
|S|\leq\prod_{q=1}^{k}m_q
\]

Đây thường là cận trên của số trạng thái có thể lưu. Không phải mọi tổ hợp đều nhất thiết đạt tới hoặc hợp lệ.

### Không gian lý thuyết và trạng thái thực sự đạt tới

Ví dụ, bảng dp[i][w] có thể được cấp phát cho mọi \(0\leq i\leq n\) và \(0\leq w\leq W\), nên có \((n+1)(W+1)\) ô. Nhưng một số trạng thái có thể không đạt tới do ràng buộc của bài toán hoặc do chuyển tiếp không tạo ra chúng.

Phân biệt:

- **Không gian khả dĩ:** mọi trạng thái thỏa miền giá trị và điều kiện hợp lệ.
- **Không gian đạt tới:** các trạng thái thực sự được thuật toán thăm từ trạng thái đầu.
- **Không gian được cấp phát:** các ô hoặc mục bộ nhớ mà cách cài đặt dành chỗ.

Ba tập này có thể khác nhau. Memoization thường chỉ lưu trạng thái được yêu cầu; tabulation với bảng dày có thể cấp phát và tính cả những ô không cần thiết.

## 3. Điều kiện đủ thông tin: trạng thái phải tóm tắt đúng lịch sử

Một trạng thái tốt giữ lại những thông tin của quá khứ có ảnh hưởng đến các lựa chọn và kết quả trong tương lai. Những chi tiết lịch sử không còn ảnh hưởng có thể được bỏ đi.

Có thể diễn đạt điều kiện này như sau: nếu hai lịch sử khác nhau dẫn đến cùng trạng thái \(s\), thì phần bài toán còn lại từ thời điểm đó phải giống nhau về các lựa chọn hợp lệ, chi phí tương lai và kết quả cần tính. Khi điều kiện này đúng, ta có thể dùng chung một giá trị DP[s] cho cả hai lịch sử.

### Ví dụ trực quan: đường đi trên lưới

Giả sử ta đếm số đường đi từ ô trên trái đến một ô \((i,j)\), chỉ được đi xuống hoặc sang phải. Nhiều đường đi khác nhau có thể đến cùng ô \((i,j)\). Nếu từ ô đó trở đi, các nước đi hợp lệ chỉ phụ thuộc vào tọa độ hiện tại và các ô bị chặn cố định, thì lịch sử đường đi trước đó không còn quan trọng.

Do đó, trạng thái \((i,j)\) là đủ. Ta không cần lưu toàn bộ chuỗi bước đã đi để tính số đường đến ô đó.

### Ví dụ ngược lại: cùng vị trí nhưng tài nguyên khác nhau

Trong bài toán tìm đường có giới hạn nhiên liệu, hai hành trình có thể cùng đến thành phố \(v\), nhưng một hành trình còn 8 lít nhiên liệu và hành trình kia còn 2 lít. Các lựa chọn tiếp theo khác nhau, nên chỉ lưu thành phố \(v\) là không đủ.

Một trạng thái phù hợp có thể là:

\[
s=(v,f)
\]

trong đó \(f\) là lượng nhiên liệu còn lại. Nếu còn phụ thuộc vào số lần tiếp nhiên liệu hoặc thời gian đã dùng, những đại lượng đó cũng có thể phải được đưa vào trạng thái.

## 4. Trạng thái thiếu thông tin và trạng thái thừa thông tin

### Thiếu thông tin: gộp nhầm các bài toán khác nhau

Giả sử cần giải ba lô 0/1. Có \(n\) vật, vật \(i\) có trọng lượng \(w_i\) và giá trị \(v_i\), sức chứa tối đa là \(W\).

Nếu ta định nghĩa dp[i] là “giá trị tốt nhất sau khi xét i vật”, thì trạng thái này chưa nói rõ sức chứa còn lại hoặc sức chứa đang được giới hạn ra sao. Hai cách chọn khác nhau có thể cùng xét \(i\) vật nhưng đã dùng lượng trọng lượng khác nhau, nên các lựa chọn tiếp theo không giống nhau.

Một trạng thái đủ thông tin phổ biến là:

\[
DP(i,c)=\text{giá trị lớn nhất có thể đạt được khi chỉ xét }i
\text{ vật đầu và sức chứa không vượt }c
\]

Ở đây cả \(i\) và \(c\) đều cần thiết.

### Thừa thông tin: lưu cả lịch sử không cần thiết

Với bài toán đường đi trên lưới, nếu trạng thái lưu toàn bộ đường đi đã đi qua trước khi đến \((i,j)\), hai lịch sử khác nhau sẽ tạo ra hai khóa cache khác nhau, dù phần bài toán còn lại giống hệt nhau. Số trạng thái có thể tăng theo số đường đi, thay vì chỉ theo số ô.

Một trạng thái tốt nên loại bỏ lịch sử không ảnh hưởng đến tương lai. Tuy nhiên, không được bỏ thông tin chỉ vì muốn giảm số chiều: phải chứng minh rằng thông tin bị bỏ thực sự không cần thiết.

### Mục tiêu là trạng thái vừa đủ

| Thiết kế trạng thái | Hệ quả |
| --- | --- |
| Thiếu thông tin | Gộp các bài toán con khác nhau, có thể cho kết quả sai |
| Vừa đủ | Chia sẻ được kết quả mà vẫn giữ đúng ý nghĩa bài toán con |
| Thừa thông tin | Tạo nhiều trạng thái tương đương, tăng thời gian và bộ nhớ |

Việc tối giản trạng thái là một quá trình dựa trên lập luận về tính độc lập của phần tương lai, không phải thao tác xóa tùy ý một tham số.

## 5. Ý nghĩa trạng thái quyết định công thức chuyển tiếp

Sau khi định nghĩa trạng thái, ta mới xây dựng được công thức chuyển tiếp. Công thức phải diễn tả chính xác cách một bài toán con được tạo từ các bài toán con nhỏ hơn.

Một công thức DP thường có bốn thành phần:

1. **Ý nghĩa trạng thái:** giá trị nào được lưu và điều kiện nào đang áp dụng.
2. **Trạng thái cơ sở:** những trường hợp có kết quả biết trực tiếp.
3. **Chuyển tiếp:** cách tính trạng thái hiện tại từ các trạng thái liên quan.
4. **Đáp án:** trạng thái hoặc phép tổng hợp trạng thái nào trả lời bài toán ban đầu.

Nếu chưa mô tả được ý nghĩa trạng thái bằng lời, việc viết một công thức có vẻ hợp lý vẫn có thể sai vì không rõ mỗi số hạng đại diện cho trường hợp nào.

### Mẫu mô tả trạng thái

Có thể dùng mẫu:

> DP[tham số] là [đại lượng cần tối ưu/đếm/kiểm tra] trong bài toán con thỏa [các điều kiện của tham số].

Ví dụ:

- \(ways[i]\) là số cách tạo tổng \(i\) từ các đồng xu được phép.
- \(best[i]\) là chi phí nhỏ nhất để hoàn thành \(i\) công việc đầu tiên.
- \(dp[i][w]\) là giá trị lớn nhất khi chỉ xét \(i\) vật và giới hạn trọng lượng là \(w\).
- \(lis[i]\) là độ dài dãy con tăng dài nhất kết thúc chính xác tại vị trí \(i\).

Các câu mô tả này khác nhau dù đều có thể được lưu trong mảng. Chúng dẫn đến chuyển tiếp và cách lấy đáp án khác nhau.

## 6. Ví dụ đầy đủ: số đường đi trên lưới

Cho lưới có \(r\) hàng và \(c\) cột. Bắt đầu ở ô \((0,0)\), chỉ được đi xuống hoặc sang phải. Mọi ô đều đi được. Cần đếm số đường đi đến ô \((r-1,c-1)\).

### Xác định trạng thái

Định nghĩa:

\[
DP[i][j]=\text{số đường đi từ }(0,0)\text{ đến }(i,j)
\]

Trạng thái gồm hai chỉ số hàng và cột. Tọa độ xác định đủ vị trí hiện tại; vì không có hạn chế phụ thuộc đường đi trước đó, ta không cần lưu toàn bộ lịch sử.

### Trạng thái cơ sở

Chỉ có một cách đứng tại ô bắt đầu mà chưa đi bước nào:

\[
DP[0][0]=1
\]

### Chuyển tiếp

Để đến \((i,j)\), bước cuối cùng phải đến từ ô phía trên \((i-1,j)\) hoặc ô bên trái \((i,j-1)\). Hai trường hợp loại trừ nhau theo bước cuối:

\[
DP[i][j]=DP[i-1][j]+DP[i][j-1]
\]

Ta chỉ cộng những ô tiền nhiệm tồn tại trong lưới. Có thể xử lý hàng đầu và cột đầu bằng điều kiện biên riêng.

### Đáp án và độ phức tạp

Đáp án là \(DP[r-1][c-1]\). Không gian trạng thái có \((r)(c)\) trạng thái. Mỗi trạng thái được tính trong thời gian hằng số từ tối đa hai trạng thái trước đó, nên thời gian là \(O(rc)\). Bảng đầy đủ dùng \(O(rc)\) bộ nhớ.

Nếu chỉ cần kết quả cuối, ta có thể lưu một hàng và cập nhật từ trái sang phải. Mỗi ô mới dùng giá trị ở phía trên (hàng cũ) và bên trái (đã cập nhật ở hàng hiện tại), nên bộ nhớ giảm còn \(O(c)\).

### Minh họa bảng trạng thái

Với lưới 3 hàng, 4 cột:

| \(i\backslash j\) | 0 | 1 | 2 | 3 |
| --- | ---: | ---: | ---: | ---: |
| 0 | 1 | 1 | 1 | 1 |
| 1 | 1 | 2 | 3 | 4 |
| 2 | 1 | 3 | 6 | 10 |

Giá trị tại mỗi ô là số cách đến ô đó. Bảng này cho thấy trạng thái là một tọa độ, còn giá trị DP là số đường đi ứng với tọa độ ấy.

## 7. Ví dụ đầy đủ: ba lô 0/1

Có \(n\) vật. Vật thứ \(i\) có trọng lượng \(w_i\) và giá trị \(v_i\). Mỗi vật được chọn tối đa một lần. Ba lô có sức chứa \(W\). Cần tối đa hóa tổng giá trị mà tổng trọng lượng không vượt quá \(W\).

### Xác định trạng thái

Định nghĩa:

\[
DP[i][c]=\text{giá trị lớn nhất có thể đạt được khi chọn trong }i
\text{ vật đầu tiên, với tổng trọng lượng không vượt }c
\]

Tham số \(i\) cho biết những vật nào được phép dùng. Tham số \(c\) mô tả tài nguyên còn lại theo giới hạn. Nếu bỏ một trong hai tham số, ta không còn xác định được bài toán con.

### Trạng thái cơ sở

Khi chưa xét vật nào hoặc sức chứa bằng 0, giá trị tốt nhất là 0:

\[
DP[0][c]=0,\qquad DP[i][0]=0
\]

### Chuyển tiếp

Với vật thứ \(i\) (đánh số từ 1):

- Không chọn vật: giá trị là \(DP[i-1][c]\).
- Chọn vật nếu \(w_i\leq c\): giá trị là \(DP[i-1][c-w_i]+v_i\).

Do đó:

\[
DP[i][c]=
\begin{cases}
DP[i-1][c], & c<w_i\\
\max(DP[i-1][c],DP[i-1][c-w_i]+v_i), & c\geq w_i
\end{cases}
\]

Chỉ dùng hàng \(i-1\) ở vế phải bảo đảm mỗi vật được chọn tối đa một lần. Nếu dùng nhầm hàng \(i\), một vật có thể bị lấy nhiều lần, biến bài toán thành biến thể khác.

### Đáp án và độ phức tạp

Đáp án là \(DP[n][W]\). Có \((n+1)(W+1)\) trạng thái, mỗi trạng thái làm số phép toán hằng số, nên thời gian \(O(nW)\), bộ nhớ bảng là \(O(nW)\). Có thể nén còn \(O(W)\) bộ nhớ bằng cách cập nhật sức chứa theo thứ tự giảm dần để không dùng lại vật hiện tại.

Lưu ý: \(O(nW)\) là giả đa thức nếu \(W\) được mã hóa bằng nhị phân; độ dài biểu diễn của \(W\) chỉ là \(O(\log W)\). Khi phân tích độ phức tạp theo kích thước đầu vào, cần nêu rõ tham số này.

## 8. Ví dụ: dãy con tăng dài nhất

Cho dãy \(A[0],A[1],\ldots,A[n-1]\). Cần tìm độ dài dãy con tăng dài nhất, trong đó các phần tử được giữ theo thứ tự chỉ số nhưng không nhất thiết liên tiếp.

Một cách định nghĩa trạng thái là:

\[
L[i]=\text{độ dài dãy con tăng dài nhất kết thúc chính xác tại vị trí }i
\]

Trạng thái phải nói rõ dãy con **kết thúc tại i**. Nếu chỉ nói “xét i phần tử đầu”, ta đang mô tả một bài toán con khác và cần công thức khác.

### Trạng thái cơ sở

Mỗi phần tử tự nó tạo thành dãy con tăng có độ dài 1:

\[
L[i]=1
\]

trước khi xét các phần tử đứng trước.

### Chuyển tiếp

Nếu \(j<i\) và \(A[j]<A[i]\), ta có thể nối \(A[i]\) vào một dãy con tăng kết thúc tại \(j\):

\[
L[i]=1+\max_{\substack{0\leq j<i\\A[j]<A[i]}}L[j]
\]

Nếu không có \(j\) thỏa điều kiện, giá trị vẫn là 1. Đáp án không nhất thiết là \(L[n-1]\), vì dãy con tăng dài nhất có thể kết thúc ở bất kỳ vị trí nào:

\[
\operatorname{LIS}(A)=\max_{0\leq i<n}L[i]
\]

### Độ phức tạp

Có \(n\) trạng thái. Để tính trạng thái \(i\), ta xét tối đa \(i\) vị trí trước đó. Tổng số cặp được kiểm tra là:

\[
\sum_{i=0}^{n-1}i=\Theta(n^2)
\]

Do đó thời gian là \(O(n^2)\), bộ nhớ \(O(n)\). Cách định nghĩa trạng thái làm rõ vì sao phải lấy max trên mọi vị trí kết thúc thay vì chỉ lấy phần tử cuối.

Một thuật toán LIS khác đạt \(O(n\log n)\) bằng cách duy trì mảng các giá trị đuôi tốt nhất theo độ dài. Mảng đó có ý nghĩa trạng thái khác với \(L[i]\); không nên trộn hai cách diễn giải trong cùng một công thức.

## 9. Đồ thị trạng thái và thứ tự tính

Ta có thể biểu diễn quy hoạch động bằng một đồ thị có hướng:

- Mỗi đỉnh là một trạng thái.
- Có cạnh từ trạng thái \(s\) đến trạng thái \(t\) nếu tính \(s\) cần kết quả của \(t\).
- Trạng thái cơ sở là những đỉnh có kết quả biết trực tiếp.

Trong nhiều bài toán quy hoạch động, đồ thị phụ thuộc là DAG (đồ thị có hướng không chu trình). Khi đó tồn tại thứ tự topo để tính mỗi trạng thái sau các trạng thái mà nó phụ thuộc.

Ví dụ:

- Lưới: tính từ trên xuống dưới và trái sang phải nếu mỗi ô phụ thuộc ô phía trên và bên trái.
- Ba lô: tăng dần số vật đã xét, vì hàng \(i\) phụ thuộc hàng \(i-1\).
- LIS dạng \(L[i]\): tăng dần chỉ số \(i\), vì \(L[i]\) phụ thuộc các chỉ số \(j<i\).

Thứ tự vòng lặp phải tôn trọng quan hệ phụ thuộc. Nếu cập nhật theo thứ tự sai, thuật toán có thể đọc giá trị chưa được tính hoặc vô tình dùng một trạng thái đã cập nhật nhiều lần trong cùng một bước.

### Memoization và tabulation

**Memoization** bắt đầu từ trạng thái cần trả lời, gọi đệ quy đến các trạng thái phụ thuộc và lưu kết quả khi tính xong. Nó thường chỉ thăm những trạng thái thực sự cần thiết, nhưng sử dụng stack lời gọi.

**Tabulation** chọn thứ tự tính trước, sau đó điền bảng bằng vòng lặp. Nó tránh stack đệ quy và dễ kiểm soát thứ tự, nhưng bảng dày có thể tính cả trạng thái không đạt tới.

Cả hai cách đều cần cùng một định nghĩa trạng thái và cùng ý nghĩa của giá trị DP. Chúng khác nhau ở chiến lược duyệt không gian trạng thái.

## 10. Từ không gian trạng thái suy ra thời gian và bộ nhớ

Khi đã xác định trạng thái, ta có cơ sở để phân tích độ phức tạp. Một ước lượng tổng quát là:

\[
T=\sum_{s\in S_{\mathrm{visited}}}
\left(C_{\mathrm{state}}(s)+
\sum_{t\in Next(s)}C_{\mathrm{transition}}(s,t)\right)
\]

Trong đó:

- \(S_{\mathrm{visited}}\) là tập trạng thái thuật toán thực sự tính.
- \(C_{\mathrm{state}}(s)\) là công việc cố định khi xử lý trạng thái \(s\).
- \(Next(s)\) là tập trạng thái được xét trong chuyển tiếp của \(s\).
- \(C_{\mathrm{transition}}(s,t)\) là chi phí kiểm tra hoặc kết hợp một chuyển tiếp.

Nếu mỗi trạng thái có tối đa \(d\) chuyển tiếp, mỗi chuyển tiếp và thao tác xử lý đều tốn \(O(1)\), thì:

\[
T=O(|S_{\mathrm{visited}}|\cdot d)
\]

Khi \(d\) là hằng số, thời gian tuyến tính theo số trạng thái đã thăm. Nếu một trạng thái duyệt qua \(O(n)\) lựa chọn, cần nhân thêm yếu tố đó.

### Ví dụ về số trạng thái và số chuyển tiếp

| Bài toán | Trạng thái | Số trạng thái tối đa | Chuyển tiếp mỗi trạng thái |
| --- | --- | ---: | ---: |
| Đường đi trên lưới | \((i,j)\) | \(O(rc)\) | Tối đa 2 |
| Ba lô 0/1 | \((i,c)\) | \(O(nW)\) | Tối đa 2 |
| LIS cơ bản | \(i\) | \(O(n)\) | Tối đa \(O(n)\) |
| LCS | \((i,j)\) | \(O(mn)\) | Tối đa 3 |
| Tập đỉnh đã thăm và đỉnh hiện tại | \((M,v)\) | \(O(n2^n)\) | Có thể \(O(n)\) |

Không gian trạng thái cho biết số bài toán con. Số chuyển tiếp cho biết số lựa chọn hoặc quan hệ phụ thuộc phải xét. Cả hai đều ảnh hưởng đến thời gian.

### Bộ nhớ

Nếu mỗi trạng thái lưu một giá trị có kích thước \(O(1)\) từ máy, bảng DP dày cần:

\[
S_{\mathrm{table}}=O(|S|)
\]

Nếu mỗi giá trị có kích thước biến thiên, phải cộng kích thước biểu diễn thực tế. Ngoài bảng còn có thể có stack đệ quy, hàng đợi trạng thái, metadata và dữ liệu đầu vào.

Với memoization, bộ nhớ cache thường tỷ lệ với số trạng thái đã tính. Với tabulation, bộ nhớ bảng dày thường tỷ lệ với toàn bộ miền chỉ số đã cấp phát, kể cả những trạng thái không đạt tới.

## 11. Không gian dày và không gian thưa

Một bảng nhiều chiều thuận tiện khi các chỉ số nằm trong miền nhỏ, liên tục và phần lớn trạng thái đều có thể được sử dụng. Nhưng nếu miền rất lớn và chỉ một phần nhỏ trạng thái đạt tới, bảng dày có thể lãng phí bộ nhớ.

### Bảng dày

Ví dụ, nếu trạng thái là \((i,j)\) với \(0\leq i\leq n\) và \(0\leq j\leq W\), ta có thể cấp phát mảng hai chiều. Truy cập theo chỉ số nhanh và chi phí bộ nhớ dễ dự đoán:

\[
O(nW)
\]

### Bảng thưa hoặc map

Nếu chỉ một phần nhỏ các cặp \((i,j)\) được yêu cầu, có thể dùng map hoặc hash map để lưu những trạng thái đã tính. Bộ nhớ tỷ lệ với số trạng thái được thăm:

\[
O(|S_{\mathrm{visited}}|)
\]

Đổi lại, tra cứu và cấp phát có overhead; thứ tự duyệt có thể kém tuần tự và locality bộ nhớ kém hơn mảng. Nếu hầu hết trạng thái đều được dùng, bảng dày thường đơn giản và hiệu quả hơn.

### Ví dụ: trạng thái có bitmask

Một trạng thái có thể gồm tập đỉnh đã thăm \(M\) và đỉnh cuối \(v\). Với \(n\) đỉnh:

- Có \(2^n\) bitmask có thể có.
- Có tối đa \(n\) lựa chọn cho đỉnh cuối.
- Số trạng thái tối đa là \(O(n2^n)\).

Không gian này tăng theo hàm mũ. Dùng map thưa có thể tiết kiệm nếu chỉ một phần nhỏ trạng thái đạt tới, nhưng không thay đổi cận xấu nhất nếu thuật toán vẫn có thể thăm gần như tất cả trạng thái.

## 12. Nén bộ nhớ không làm thay đổi ý nghĩa trạng thái

Sau khi xây dựng bảng DP, đôi khi ta nhận thấy mỗi trạng thái chỉ phụ thuộc vào một số lớp trạng thái trước đó. Khi ấy có thể bỏ những giá trị cũ sau khi chúng không còn cần thiết.

Ví dụ đường đi lưới chỉ cần hàng hiện tại và hàng trước. Ta có thể lưu một mảng một chiều:

~~~text
for i = 0 to r - 1:
    for j = 0 to c - 1:
        if i == 0 and j == 0:
            dp[j] = 1
        else:
            from_top = dp[j] if i > 0 else 0
            from_left = dp[j - 1] if j > 0 else 0
            dp[j] = from_top + from_left
~~~

Khi cập nhật từ trái sang phải:

- dp[j] trước khi cập nhật là giá trị từ hàng trên.
- dp[j-1] sau khi cập nhật là giá trị ở bên trái trong hàng hiện tại.

Nhờ hiểu đúng ý nghĩa của mỗi ô trước và sau khi cập nhật, ta giữ được công thức ban đầu trong khi giảm bộ nhớ từ \(O(rc)\) xuống \(O(c)\).

Với ba lô 0/1, có thể nén bảng xuống một chiều theo sức chứa, nhưng phải duyệt sức chứa giảm dần. Nếu duyệt tăng dần, trạng thái mới có thể dùng lại chính vật hiện tại nhiều lần. Thứ tự cập nhật là một phần của tính đúng đắn, không chỉ là chi tiết tối ưu.

Không nên nén bộ nhớ trước khi xác định quan hệ phụ thuộc và thời điểm một giá trị không còn được sử dụng. Nếu xóa một trạng thái vẫn cần cho bước sau, thuật toán sẽ sai.

## 13. Chứng minh tính đúng đắn từ ý nghĩa trạng thái

Một định nghĩa trạng thái rõ ràng giúp chứng minh thuật toán. Cách chứng minh phổ biến là quy nạp theo thứ tự tính hoặc theo kích thước bài toán con.

Với mỗi trạng thái \(s\), ta cần chứng minh:

1. **Cơ sở:** các trạng thái cơ sở có giá trị đúng theo định nghĩa.
2. **Giả thiết quy nạp:** các trạng thái phụ thuộc được tính đúng.
3. **Bước chuyển:** công thức xét đủ mọi lựa chọn hợp lệ và không thêm lựa chọn không hợp lệ.
4. **Kết luận:** giá trị được tính cho trạng thái hiện tại đúng theo ý nghĩa đã định nghĩa.
5. **Đáp án:** trạng thái cuối hoặc phép tổng hợp trạng thái trả về đúng lời giải bài toán gốc.

### Ví dụ lập luận cho ba lô 0/1

Với \(DP[i][c]\) là giá trị lớn nhất khi xét \(i\) vật đầu và sức chứa không vượt \(c\), mọi lời giải tối ưu thuộc đúng một trong hai nhóm:

- Không chọn vật thứ \(i\). Khi đó giá trị tốt nhất là \(DP[i-1][c]\).
- Có chọn vật thứ \(i\). Khi đó \(w_i\leq c\), và phần còn lại phải là lời giải tốt nhất trên \(i-1\) vật đầu với sức chứa \(c-w_i\), có giá trị \(DP[i-1][c-w_i]+v_i\).

Hai nhóm bao phủ mọi lời giải và công thức lấy giá trị lớn hơn. Theo quy nạp theo \(i\), bảng DP tính đúng.

Nếu trạng thái chỉ có \(i\) mà không có \(c\), ta không thể diễn đạt phần còn lại phải thỏa sức chứa nào. Đây là lý do trạng thái thiếu thông tin cũng làm cho chứng minh chuyển tiếp không đầy đủ.

## 14. Những lỗi thường gặp khi thiết kế không gian trạng thái

- **Viết công thức trước khi định nghĩa trạng thái:** các số hạng trong công thức không có ý nghĩa rõ ràng.
- **Mô tả trạng thái mơ hồ:** câu “đáp án tốt nhất đến i” không cho biết kết thúc tại i, dùng i phần tử đầu hay đang ở giai đoạn i.
- **Bỏ tham số ảnh hưởng tương lai:** cùng vị trí nhưng tài nguyên, tập lựa chọn hoặc giới hạn khác nhau có thể là các trạng thái khác nhau.
- **Lưu toàn bộ lịch sử không cần thiết:** số trạng thái tăng theo các đường đi hoặc chuỗi quyết định dù tương lai chỉ phụ thuộc một phần lịch sử.
- **Nhầm miền cấp phát với trạng thái đạt tới:** bảng có thể lớn hơn số trạng thái thực sự được tính.
- **Chỉ đếm trạng thái mà quên chuyển tiếp:** một trạng thái có thể duyệt nhiều lựa chọn và chi phí không hằng số.
- **Lấy sai trạng thái cuối:** LIS là ví dụ đáp án là max trên mọi điểm kết thúc, không nhất thiết ở chỉ số cuối.
- **Cập nhật sai thứ tự khi nén bộ nhớ:** giá trị mới có thể bị dùng nhầm thay cho giá trị của lớp trước.
- **Cho rằng memoization tự làm không gian nhỏ:** số trạng thái duy nhất vẫn có thể tăng theo hàm mũ.
- **Bỏ qua kích thước giá trị lưu:** số trạng thái ít nhưng mỗi trạng thái chứa một chuỗi hoặc số nguyên lớn vẫn có thể cần nhiều bộ nhớ.

## 15. Quy trình xây dựng không gian trạng thái

Khi bắt đầu một bài quy hoạch động, hãy làm theo các bước:

1. Xác định quyết định hoặc tiến trình mà bài toán đang mô hình hóa.
2. Chia bài toán thành các bài toán con có thể tái sử dụng.
3. Viết một câu định nghĩa chính xác giá trị DP tại một trạng thái.
4. Liệt kê những thông tin của lịch sử ảnh hưởng đến các lựa chọn và chi phí tương lai.
5. Loại bỏ thông tin không ảnh hưởng, nhưng chỉ sau khi có lập luận.
6. Xác định miền giá trị của từng thành phần trạng thái.
7. Đếm số trạng thái tối đa và ước lượng số trạng thái thực sự đạt tới.
8. Xác định trạng thái cơ sở, chuyển tiếp và trạng thái hoặc phép tổng hợp tạo đáp án.
9. Vẽ đồ thị phụ thuộc để tìm thứ tự tính hợp lệ.
10. Tính chi phí xử lý một trạng thái và số chuyển tiếp để suy ra thời gian.
11. Tính bộ nhớ cho bảng, cache, stack và dữ liệu phụ.
12. Chỉ sau đó mới xem xét bảng dày/thưa, memoization, tabulation hoặc nén bộ nhớ.

## Kết luận

Không gian trạng thái là mô hình logic của các bài toán con mà quy hoạch động cần giải. Một trạng thái phải chứa đủ thông tin để phần bài toán còn lại được xác định, nhưng không nên giữ lịch sử không còn ảnh hưởng. Ý nghĩa của trạng thái quyết định công thức chuyển tiếp, trạng thái cơ sở, cách lấy đáp án và cách chứng minh tính đúng đắn.

Khi không gian trạng thái đã rõ, ta có thể đếm số trạng thái, số chuyển tiếp, ước lượng thời gian và bộ nhớ. Bảng dày, map thưa, memoization, tabulation và nén bộ nhớ chỉ là các cách triển khai khác nhau của mô hình đó. Thiết kế trạng thái đúng ngay từ đầu giúp tránh gộp nhầm bài toán, giảm công việc lặp lại và đưa ra phân tích độ phức tạp đáng tin cậy.
# Không gian trạng thái và ý nghĩa của một trạng thái

Quy hoạch động giải một bài toán bằng cách chia nó thành các bài toán con có thể tái sử dụng kết quả. Trọng tâm của cách làm này không phải là viết một mảng hai chiều hay ghi nhớ kết quả đệ quy, mà là xác định **trạng thái**: một mô tả đủ chính xác về bài toán con đang cần giải. Mỗi trạng thái phải trả lời được hai câu hỏi: nó đại diện cho trường hợp nào, và giá trị được lưu tại đó có ý nghĩa gì?

Nếu định nghĩa trạng thái thiếu thông tin, hai tình huống khác nhau có thể bị gộp làm một dù các quyết định tiếp theo của chúng khác nhau. Khi đó, thuật toán có thể cho kết quả sai. Nếu trạng thái chứa quá nhiều thông tin không cần thiết, không gian trạng thái phình to và làm tăng thời gian hoặc bộ nhớ. Thiết kế trạng thái vì thế là bước quan trọng nhất trong nhiều bài toán quy hoạch động.

Trong module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, ta cần đánh giá số trạng thái, số chuyển tiếp, bộ nhớ lưu kết quả và chi phí tính từng trạng thái. Bài học này xây dựng cách hiểu chính xác về trạng thái, không gian trạng thái, ý nghĩa của giá trị DP, tính đầy đủ của thông tin, trạng thái cơ sở và trạng thái không thể đạt tới. Các ví dụ từ dãy số, đường đi trên lưới, ba lô 0/1 và dãy con tăng dài nhất sẽ minh họa cách chọn trạng thái và suy ra độ phức tạp.

## 1. Trạng thái là một mô tả của bài toán con

Một trạng thái là một khóa hoặc một bộ tham số xác định một bài toán con cụ thể. Giá trị DP gắn với trạng thái đó là câu trả lời cho bài toán con theo một ý nghĩa đã được định nghĩa.

Ví dụ, với dãy Fibonacci:

\[
F(0)=0,\qquad F(1)=1,\qquad
F(n)=F(n-1)+F(n-2)\quad(n\ge2).
\]

Ta có thể định nghĩa trạng thái \(n\) là “chỉ số của số Fibonacci cần tính”, còn giá trị tại trạng thái \(n\) là \(F(n)\). Ở đây trạng thái chỉ cần một số nguyên \(n\), vì toàn bộ thông tin cần thiết để tính kết quả tiếp theo đã được thể hiện qua chỉ số đó.

Với một bài toán phức tạp hơn, trạng thái có thể gồm nhiều thành phần:

\[
s=(i,c,\ell,\ldots).
\]

Chẳng hạn, \(i\) có thể là số phần tử đã xét, \(c\) là dung lượng còn lại và \(\ell\) là một thông tin về phần tử cuối cùng. Mỗi thành phần chỉ nên xuất hiện nếu nó ảnh hưởng đến các lựa chọn hoặc kết quả của phần còn lại.

Trạng thái không nhất thiết là cấu hình vật lý đầy đủ của chương trình. Nó là phần tóm tắt đủ để xác định bài toán con và các chuyển tiếp cần xét.

## 2. Phân biệt trạng thái, giá trị DP và không gian trạng thái

Ba khái niệm này có liên quan nhưng không đồng nghĩa:

- **Trạng thái:** mô tả một bài toán con, thường được biểu diễn bằng một hoặc nhiều chỉ số.
- **Giá trị DP:** đáp án hoặc thông tin cần lưu cho trạng thái đó, chẳng hạn chi phí nhỏ nhất, số cách, giá trị lớn nhất hoặc tính khả thi.
- **Không gian trạng thái:** tập hợp tất cả trạng thái được mô hình cho phép hoặc có thể cần xét.

Ví dụ trong bài toán đường đi trên lưới:

- Trạng thái \((r,c)\) biểu diễn ô ở hàng \(r\), cột \(c\).
- Giá trị \(dp[r][c]\) là chi phí nhỏ nhất để đi từ ô xuất phát đến ô \((r,c)\).
- Không gian trạng thái gồm các cặp \((r,c)\) thuộc lưới hợp lệ.

Chỉ nhìn tên mảng DP không cho biết ý nghĩa của trạng thái. Một bảng có thể lưu số cách, chi phí tối thiểu hoặc một giá trị Boolean. Phải phát biểu ngữ nghĩa trước khi viết công thức chuyển.

## 3. Định nghĩa trạng thái bằng một câu chính xác

Một cách thực hành tốt là viết câu:

> DP tại [...] là [đại lượng cần tối ưu, đếm hoặc kiểm tra] trong bài toán con được xác định bởi [...].

Ví dụ:

- DP tại \(i\) là độ dài lớn nhất của dãy con tăng kết thúc đúng tại vị trí \(i\).
- DP tại \((i,c)\) là tổng giá trị lớn nhất có thể chọn từ \(i\) món đầu tiên với tổng trọng lượng không vượt quá \(c\).
- DP tại \((r,c)\) là chi phí nhỏ nhất để đi từ ô xuất phát đến ô \((r,c)\).
- DP tại một bitmask là số cách hoặc chi phí tốt nhất khi tập phần tử đã chọn được mã hóa bởi mặt nạ bit đó.

Các cụm từ như “kết quả tốt nhất đến \(i\)” hoặc “chi phí ở ô \(r,c\)” thường chưa đủ chính xác. Cần nói rõ:

- “Đến \(i\)” là đã xét \(i\) phần tử đầu, hay kết quả kết thúc đúng tại phần tử \(i\)?
- “Ở ô \(r,c\)” là đi từ đâu đến đó, hay bắt đầu từ đó đi đến đích?
- “Tốt nhất” là nhỏ nhất hay lớn nhất, có cho phép chọn rỗng không?
- “Số cách” có phân biệt thứ tự, vị trí hoặc các lựa chọn trùng giá trị không?

Một câu định nghĩa trạng thái rõ ràng giúp tránh nhầm lẫn trong khởi tạo và chuyển tiếp.

## 4. Trạng thái phải giữ đủ thông tin cho các quyết định còn lại

Một trạng thái tốt giữ lại mọi thông tin của lịch sử có thể ảnh hưởng đến phần bài toán chưa giải. Nếu hai lịch sử dẫn đến cùng trạng thái, phần còn lại phải có cùng tập lựa chọn hợp lệ và cùng cách tính chi phí tương lai, theo mô hình của bài toán.

Có thể hình dung như sau:

~~~text
Lịch sử A ─┐
           ├──> cùng trạng thái s ───> cùng bài toán còn lại
Lịch sử B ─┘

Nếu A và B dẫn đến các lựa chọn tương lai khác nhau,
thì trạng thái s đã bỏ sót thông tin cần thiết.
~~~

Ví dụ, khi tìm đường đi có chi phí nhỏ nhất trên lưới chỉ được di chuyển sang phải hoặc xuống dưới, nếu chi phí đến một ô chỉ phụ thuộc vào ô ngay trên và ô bên trái, trạng thái có thể chỉ cần tọa độ \((r,c)\). Nhưng nếu bài toán giới hạn số lần đổi hướng, tọa độ không đủ: hai đường đi đến cùng ô có thể đã dùng số lần đổi hướng khác nhau. Khi đó phải thêm thông tin như hướng trước đó hoặc số lần đổi hướng đã dùng.

Nguyên tắc là: hai lịch sử chỉ được gộp nếu phần thông tin bị bỏ đi không làm thay đổi bài toán còn lại.

## 5. Trạng thái và tính chất con tối ưu

Trong bài toán tối ưu, quy hoạch động thường dựa trên tính chất con tối ưu: một lời giải tối ưu có thể được xây dựng từ lời giải tối ưu của các bài toán con phù hợp.

Giả sử một lời giải cho trạng thái \(s\) chọn hành động \(a\), chuyển sang trạng thái con \(s'\) và chịu chi phí \(w(s,a)\). Với bài toán tối thiểu hóa, một dạng chuyển tổng quát là:

\[
dp[s]=\min_{a\in A(s)}
\left(w(s,a)+dp[next(s,a)]\right),
\]

trong đó \(A(s)\) là tập hành động hợp lệ tại trạng thái \(s\).

Với bài toán tối đa hóa, thay hàm min bằng hàm max. Nếu mục tiêu là đếm số cách, ta thường cộng số cách của các lựa chọn; nếu mục tiêu là kiểm tra khả thi, ta kết hợp các kết quả Boolean.

Định nghĩa trạng thái phải làm cho tập hành động \(A(s)\), chi phí tức thời và trạng thái kế tiếp được xác định. Nếu cần biết thêm lịch sử để xác định một trong các thành phần đó, trạng thái hiện tại chưa đủ.

## 6. Không gian trạng thái là tập nào?

Không gian trạng thái có thể được mô tả bằng một tích Descartes của các miền chỉ số. Ví dụ:

\[
S=\{0,\ldots,n\}\times\{0,\ldots,W\}
\]

có \((n+1)(W+1)\) cặp trạng thái.

Tuy nhiên, không phải mọi trạng thái trong tích đó đều nhất thiết được thăm hoặc đạt tới. Cần phân biệt:

- **Không gian ứng viên:** tất cả khóa trạng thái mà cấu trúc DP cho phép.
- **Trạng thái hợp lệ:** các khóa tương ứng với bài toán con có nghĩa.
- **Trạng thái đạt tới:** các trạng thái thực sự có thể phát sinh từ trạng thái khởi đầu qua các chuyển tiếp.
- **Trạng thái đã tính:** các trạng thái mà thuật toán thực sự đánh giá, đặc biệt trong cách đệ quy có ghi nhớ.

Một bảng DP dạng lưới có thể cấp phát toàn bộ không gian ứng viên, kể cả các ô không thể đạt tới. Cách đệ quy có ghi nhớ có thể chỉ lưu những trạng thái được gọi. Độ phức tạp thời gian phụ thuộc số trạng thái thực sự được tính và chi phí chuyển tiếp của chúng; bộ nhớ phụ thuộc cách lưu trữ và số trạng thái được giữ.

## 7. Ví dụ 1: trạng thái của Fibonacci

Ta định nghĩa:

\[
dp[n]=F(n),
\]

nghĩa là giá trị Fibonacci tại chỉ số \(n\).

Truy hồi:

\[
dp[n]=dp[n-1]+dp[n-2],\qquad n\ge2.
\]

Điều kiện cơ sở:

\[
dp[0]=0,\qquad dp[1]=1.
\]

Mã giả tính từ nhỏ đến lớn:

~~~text
fib(n):
    if n == 0:
        return 0
    dp[0] = 0
    dp[1] = 1
    for i = 2 to n:
        dp[i] = dp[i - 1] + dp[i - 2]
    return dp[n]
~~~

Không gian trạng thái là các chỉ số \(0,1,\ldots,n\), có \(n+1\) trạng thái. Mỗi trạng thái sau hai trạng thái cơ sở cần một phép cộng, nên thời gian là \(O(n)\). Nếu lưu toàn bộ bảng, bộ nhớ là \(O(n)\). Vì trạng thái \(i\) chỉ phụ thuộc hai trạng thái ngay trước, có thể chỉ giữ hai giá trị gần nhất để giảm bộ nhớ phụ xuống \(O(1)\).

Việc nén bộ nhớ không thay đổi ý nghĩa toán học của trạng thái; nó chỉ thay đổi cách lưu những giá trị còn cần cho các chuyển tiếp sau.

## 8. Ví dụ 2: trạng thái trên lưới

Cho lưới có \(R\) hàng và \(C\) cột. Bắt đầu tại \((0,0)\), chỉ được đi sang phải hoặc xuống dưới. Mỗi ô có một chi phí không âm \(cost[r][c]\). Ta cần tìm tổng chi phí nhỏ nhất để đến \((R-1,C-1)\), tính cả ô bắt đầu và ô đích.

Định nghĩa:

\[
dp[r][c]=\text{chi phí nhỏ nhất của đường đi từ }(0,0)
\text{ đến }(r,c).
\]

Đối với ô xuất phát:

\[
dp[0][0]=cost[0][0].
\]

Với các ô còn lại, đường đi cuối cùng phải đến từ ô phía trên hoặc ô bên trái:

\[
dp[r][c]=cost[r][c]+
\min\left(dp[r-1][c],dp[r][c-1]\right),
\]

chỉ lấy các tiền nhiệm nằm trong lưới và có thể đi tới.

Ví dụ, nếu một ô nằm ở hàng đầu tiên thì không có tiền nhiệm phía trên; nếu nằm ở cột đầu tiên thì không có tiền nhiệm bên trái. Có thể xử lý riêng các biên hoặc dùng giá trị \(+\infty\) cho tiền nhiệm không hợp lệ.

Không gian ứng viên có \(RC\) trạng thái. Mỗi trạng thái có tối đa hai chuyển tiếp đến từ các ô tiền nhiệm, nên thời gian là \(O(RC)\). Bảng đầy đủ dùng \(O(RC)\) bộ nhớ; nếu chỉ cần giá trị hàng hiện tại và hàng trước, có thể giảm bộ nhớ xuống \(O(C)\).

Nếu bài toán bổ sung giới hạn số lần rẽ, trạng thái \((r,c)\) không còn đủ. Ta có thể cần:

\[
dp[r][c][d],
\]

trong đó \(d\) là số lần đổi hướng đã dùng. Số chiều tăng vì thông tin mới ảnh hưởng đến các lựa chọn hợp lệ trong tương lai.

## 9. Ví dụ 3: ba lô 0/1 và ý nghĩa của hai chiều

Có \(n\) món đồ. Món \(i\) có trọng lượng \(w_i\) và giá trị \(v_i\). Mỗi món chỉ được chọn hoặc không chọn, và tổng trọng lượng không vượt quá sức chứa \(W\). Ta muốn tối đa hóa tổng giá trị.

Định nghĩa:

\[
dp[i][c]=
\text{giá trị lớn nhất có thể đạt được khi chỉ xét }i
\text{ món đầu tiên và sức chứa không vượt quá }c.
\]

Ở đây:

- Chỉ số \(i\) xác định phần đầu của danh sách món đã được xét.
- Chỉ số \(c\) là sức chứa cho phép.
- Giá trị DP là tổng giá trị lớn nhất của một tập món hợp lệ.

Khi xét món thứ \(i\) (đánh số từ 1), có hai lựa chọn:

1. Không chọn món đó: giá trị là \(dp[i-1][c]\).
2. Chọn món đó nếu \(w_i\le c\): giá trị là \(v_i+dp[i-1][c-w_i]\).

Vì vậy:

\[
dp[i][c]=
\begin{cases}
dp[i-1][c],&w_i>c,\\
\max\{dp[i-1][c],\ v_i+dp[i-1][c-w_i]\},&w_i\le c.
\end{cases}
\]

Điều kiện cơ sở:

\[
dp[0][c]=0\quad\text{với mọi }0\le c\le W.
\]

Nếu không có món nào, giá trị tốt nhất là 0 với mọi sức chứa không âm, vì ta có thể không chọn món nào.

Mã giả:

~~~text
for c = 0 to W:
    dp[0][c] = 0

for i = 1 to n:
    for c = 0 to W:
        dp[i][c] = dp[i - 1][c]
        if weight[i] <= c:
            dp[i][c] = max(
                dp[i][c],
                value[i] + dp[i - 1][c - weight[i]]
            )

return dp[n][W]
~~~

Không gian trạng thái có \((n+1)(W+1)\) trạng thái. Mỗi trạng thái cần thời gian \(O(1)\) để so sánh tối đa hai lựa chọn, nên thời gian là \(O(nW)\), bộ nhớ bảng là \(O(nW)\). Đây là độ phức tạp giả đa thức vì phụ thuộc giá trị số \(W\), không chỉ số bit cần để biểu diễn \(W\).

Nếu bỏ chiều \(i\), ta không còn biết những món nào đã được xét và có thể vô tình chọn cùng một món nhiều lần. Nếu bỏ chiều \(c\), ta không còn biết sức chứa còn lại và không thể xác định lựa chọn có hợp lệ hay không. Hai chiều đều mang thông tin cần thiết.

## 10. Ví dụ 4: trạng thái kết thúc đúng tại vị trí

Cho dãy số \(a_1,a_2,\ldots,a_n\). Ta muốn tìm độ dài dãy con tăng dài nhất (các phần tử giữ nguyên thứ tự, không yêu cầu liên tiếp).

Một định nghĩa trạng thái hữu ích là:

\[
dp[i]=\text{độ dài lớn nhất của một dãy con tăng kết thúc đúng tại }i.
\]

Từ trạng thái \(j<i\), ta có thể nối \(a_i\) vào dãy con kết thúc tại \(j\) nếu \(a_j<a_i\). Do đó:

\[
dp[i]=1+\max_{\substack{j<i\\a_j<a_i}}dp[j],
\]

với quy ước giá trị lớn nhất của tập rỗng là 0. Điều này tương đương khởi tạo \(dp[i]=1\) trước khi xét các vị trí trước đó.

Đáp án cuối cùng là:

\[
\max_{1\le i\le n}dp[i].
\]

Điểm quan trọng là DP tại \(i\) mô tả dãy con kết thúc **đúng tại** \(i\), không phải dãy con tốt nhất trong toàn bộ đoạn từ 1 đến \(i\). Nếu muốn định nghĩa theo nghĩa “tốt nhất trong tiền tố”, công thức chuyển và cách lấy đáp án sẽ khác.

Mỗi trạng thái \(i\) xét tối đa \(i-1\) trạng thái trước, nên tổng thời gian là \(O(n^2)\); bộ nhớ là \(O(n)\). Định nghĩa trạng thái rõ ràng giúp chứng minh rằng mọi dãy con tăng kết thúc tại \(i\) đều có một phần tử cuối trước đó phù hợp, hoặc chỉ gồm \(a_i\).

## 11. Trạng thái tối thiểu và trạng thái dư thừa

Một trạng thái phải đủ thông tin, nhưng không cần mang toàn bộ lịch sử. Ta muốn giữ phần thông tin tối thiểu cần thiết để:

- Xác định các hành động tiếp theo hợp lệ.
- Tính chi phí hoặc đóng góp của hành động tiếp theo.
- Xác định trạng thái mới sau hành động.
- Kết hợp các lời giải con mà không cần truy cập lại lịch sử đã bỏ đi.

Ví dụ, trong bài toán đường đi lưới chỉ đi phải hoặc xuống, lịch sử đường đi đầy đủ không cần lưu nếu chi phí tương lai chỉ phụ thuộc tọa độ hiện tại. Hai đường khác nhau đến cùng ô có thể gộp thành một trạng thái \((r,c)\) khi ta chỉ cần giá trị chi phí nhỏ nhất đến ô đó.

Nhưng nếu có quy tắc “không được đi xuống hai lần liên tiếp”, tọa độ không đủ. Ta phải thêm hướng di chuyển trước đó:

\[
dp[r][c][dir].
\]

Nếu thêm toàn bộ chuỗi bước đi vào trạng thái, ta sẽ giữ quá nhiều thông tin và có thể làm không gian trạng thái tăng theo số đường đi. Chỉ cần thêm thành phần phân biệt những lịch sử có tương lai hợp lệ khác nhau.

## 12. Hai cách định nghĩa khác nhau có thể cùng giải một bài toán

Một bài toán có thể có nhiều mô hình trạng thái đúng. Ví dụ với bài toán đường đi:

- \(dp[r][c]\) là chi phí nhỏ nhất từ nguồn đến ô \((r,c)\).
- \(costToGo[r][c]\) là chi phí nhỏ nhất từ ô \((r,c)\) đến đích.

Hai định nghĩa này nhìn cùng lưới từ hai hướng khác nhau. Công thức chuyển và điều kiện cơ sở cũng đảo chiều:

- Với DP từ nguồn, khởi tạo ở ô xuất phát và xét tiền nhiệm.
- Với DP về đích, khởi tạo ở ô đích và xét các ô kế tiếp.

Một mô hình có thể thuận tiện hơn nếu bài toán có nhiều truy vấn nguồn hoặc đích, hoặc nếu cần khôi phục đường đi. Điều quan trọng là ngữ nghĩa phải nhất quán với thứ tự tính.

Không nên trộn định nghĩa của hai hướng, chẳng hạn khởi tạo theo hướng đi từ nguồn nhưng lại dùng công thức của hướng đi về đích.

## 13. Trạng thái cơ sở, trạng thái không hợp lệ và trạng thái không đạt tới

Ba loại trạng thái sau cần được phân biệt:

### 13.1. Trạng thái cơ sở

Đây là trạng thái có thể trả lời trực tiếp, không cần phụ thuộc vào trạng thái nhỏ hơn. Ví dụ:

\[
dp[0]=0
\]

cho bài toán tổng giá trị tối đa khi chưa xét món nào.

### 13.2. Trạng thái không hợp lệ

Một khóa có thể nằm trong miền chỉ số của mảng nhưng không đại diện cho một bài toán con hợp lệ. Ví dụ, sức chứa âm trong ba lô không phải trạng thái hợp lệ. Có thể loại bỏ nó bằng cách không tạo chuyển tiếp đến đó hoặc gán một giá trị đánh dấu phù hợp.

### 13.3. Trạng thái hợp lệ nhưng không đạt tới

Một trạng thái có thể có ý nghĩa toán học nhưng không thể phát sinh từ trạng thái ban đầu theo các quy tắc chuyển. Trong cách tính bảng đầy đủ, trạng thái này có thể vẫn được cấp phát nhưng không đóng góp vào đáp án.

Không nên gán cùng một ý nghĩa cho “không thể đạt tới” và “giá trị tối ưu bằng 0”. Trong bài toán đếm, số cách bằng 0 có thể là một kết quả hợp lệ; trong bài toán tối thiểu hóa, một trạng thái không thể đạt tới thường được biểu diễn bằng \(+\infty\); trong bài toán tối đa hóa, có thể dùng \(-\infty\) hoặc một cờ khả thi riêng.

## 14. Giá trị DP phụ thuộc loại câu hỏi

Một không gian trạng thái có thể lưu các kiểu giá trị khác nhau. Phải xác định loại câu hỏi trước khi chọn phép kết hợp.

| Mục tiêu | Giá trị lưu tại trạng thái | Phép kết hợp thường gặp |
|---|---|---|
| Tối thiểu hóa | Chi phí nhỏ nhất | min |
| Tối đa hóa | Giá trị lớn nhất | max |
| Đếm số cách | Số lượng cách hợp lệ | Cộng |
| Kiểm tra tồn tại | Có/không có lời giải | OR logic |
| Kiểm tra mọi cách | Tất cả lựa chọn đều thỏa | AND logic |

Ví dụ, với cùng các trạng thái biểu diễn tiền tố và tổng tiền, bài toán đổi tiền có thể hỏi số cách tạo ra số tiền \(x\), số đồng ít nhất để tạo ra \(x\), hoặc có thể tạo ra \(x\) hay không. Các câu hỏi này dùng không gian chỉ số tương tự nhưng ý nghĩa giá trị DP và phép chuyển khác nhau.

Vì vậy, không gian trạng thái không tự quyết định toàn bộ thuật toán. Nó mô tả các bài toán con; mục tiêu của bài toán quyết định thông tin nào được lưu và cách kết hợp.

## 15. Trạng thái trong quy hoạch động có ghi nhớ và quy hoạch động bảng

Hai cách triển khai phổ biến sử dụng cùng ý nghĩa trạng thái.

### 15.1. Đệ quy có ghi nhớ (top-down)

Ta viết hàm đệ quy theo định nghĩa bài toán con. Trước khi tính một trạng thái, kiểm tra xem kết quả đã có trong bộ nhớ ghi nhớ chưa:

~~~text
solve(state):
    if state is a base state:
        return baseValue(state)

    if memo contains state:
        return memo[state]

    answer = combine(
        solve(nextState1),
        solve(nextState2),
        ...
    )
    memo[state] = answer
    return answer
~~~

Ưu điểm là chỉ tính những trạng thái được yêu cầu và đạt tới. Cách này thuận tiện khi không gian ứng viên lớn nhưng chỉ một phần nhỏ trạng thái có thể xuất hiện.

### 15.2. Tính bảng từ dưới lên (bottom-up)

Ta xác định thứ tự sao cho các trạng thái phụ thuộc đã được tính trước:

~~~text
initialize base states
for state in dependency-compatible order:
    compute dp[state] from predecessor states
return answer state
~~~

Ưu điểm là không cần ngăn xếp đệ quy và thứ tự tính thường rõ ràng. Nhược điểm là cách cài đặt bảng đơn giản có thể tính cả trạng thái không cần thiết.

Hai cách này không thay đổi ý nghĩa của trạng thái. Nếu top-down và bottom-up cho kết quả khác nhau, cần kiểm tra định nghĩa trạng thái, điều kiện cơ sở, chuyển tiếp và thứ tự tính.

## 16. Từ trạng thái đến đồ thị phụ thuộc

Có thể xem mỗi trạng thái là một đỉnh của đồ thị. Có cạnh từ trạng thái \(s\) đến trạng thái \(s'\) nếu tính DP tại \(s\) cần kết quả DP tại \(s'\).

Nếu đồ thị phụ thuộc không có chu trình, nó là đồ thị có hướng không chu trình (DAG). Ta có thể tính DP theo một thứ tự tô-pô để mọi trạng thái phụ thuộc được xử lý trước trạng thái cần nó.

<CodeBlock language="mermaid" editable>
flowchart LR
    A["dp[0]"] --> C["dp[2]"]
    B["dp[1]"] --> C
    C --> D["dp[3]"]
    B --> D
</CodeBlock>

Trong sơ đồ, DP tại 2 cần kết quả tại 0 và 1; DP tại 3 cần kết quả tại 2 và 1. Ta có thể tính theo thứ tự 0, 1, 2, 3.

Nếu chuyển tiếp tạo chu trình, một phép tính DP theo thứ tự đơn giản có thể không áp dụng trực tiếp. Một số bài toán cần thuật toán điểm bất động, quy hoạch động trên chu trình có cấu trúc đặc biệt hoặc biến đổi mô hình để khôi phục tính không chu trình.

## 17. Số trạng thái và độ phức tạp

Độ phức tạp thời gian của DP thường có thể ước lượng bằng:

\[
T \approx
\sum_{s\in S_{\mathrm{computed}}}
\text{chi phí xử lý trạng thái }s.
\]

Nếu có \(N\) trạng thái được tính và mỗi trạng thái xét tối đa \(K\) chuyển tiếp, mỗi chuyển tiếp tốn \(O(1)\), thì:

\[
T(N)=O(NK).
\]

Nếu lưu kết quả cho mọi trạng thái đã tính, bộ nhớ thường là \(O(N)\), chưa kể dữ liệu đầu vào, cấu trúc phụ trợ và ngăn xếp đệ quy.

Ví dụ:

| Bài toán | Số trạng thái | Chuyển tiếp mỗi trạng thái | Thời gian điển hình |
|---|---:|---:|---:|
| Fibonacci | \(O(n)\) | \(O(1)\) | \(O(n)\) |
| Đường đi trên lưới | \(O(RC)\) | \(O(1)\) hoặc tối đa 2 | \(O(RC)\) |
| Ba lô 0/1 | \(O(nW)\) | \(O(1)\) hoặc 2 lựa chọn | \(O(nW)\) |
| Dãy con tăng dài nhất dạng cơ bản | \(O(n)\) | \(O(n)\) | \(O(n^2)\) |

Không gian trạng thái có thể là tích của nhiều chiều. Nếu có \(d\) chiều với kích thước lần lượt \(N_1,\ldots,N_d\), số trạng thái ứng viên tối đa là:

\[
N=\prod_{i=1}^{d}N_i.
\]

Thêm một chiều có thể làm số trạng thái tăng rất nhanh. Vì vậy, mỗi chiều mới phải được biện minh bằng thông tin cần thiết cho bài toán con.

## 18. Không gian trạng thái lớn nhưng số trạng thái đạt tới nhỏ

Giả sử một trạng thái có dạng \((i,j,k)\), với:

\[
0\le i\le n,\quad 0\le j\le W,\quad 0\le k\le K.
\]

Không gian ứng viên có \((n+1)(W+1)(K+1)\) trạng thái. Nhưng nếu từ trạng thái khởi đầu chỉ có một phần nhỏ tổ hợp \((i,j,k)\) có thể đạt tới, đệ quy có ghi nhớ có thể chỉ tính phần đó.

Ví dụ, một bài toán chọn phần tử có tổng trọng lượng và số nhóm đã dùng. Nếu quy tắc chuyển chỉ cho phép \(j\le i\cdot w_{\max}\) và \(k\le i\), nhiều tổ hợp chỉ số không thể xuất hiện ở các tiền tố nhỏ.

Có hai cách tiếp cận:

- Cấp phát bảng đầy đủ để truy cập nhanh và có thứ tự tính đơn giản.
- Dùng bảng băm hoặc cấu trúc thưa để chỉ lưu trạng thái được thăm.

Bảng đầy đủ có thể có chi phí bộ nhớ dự đoán được và truy cập chỉ số nhanh. Lưu thưa giảm bộ nhớ khi số trạng thái đạt tới nhỏ, nhưng có thêm chi phí băm, đối tượng và cấp phát. Cần chọn theo kích thước thực tế và mật độ trạng thái.

## 19. Nén trạng thái mà không làm mất ý nghĩa

Sau khi xác định trạng thái đúng, có thể tìm cách lưu ít hơn mà vẫn giữ đủ các giá trị cần cho tương lai.

Trong Fibonacci, DP tại \(i\) chỉ phụ thuộc DP tại \(i-1\) và \(i-2\). Vì vậy không cần giữ toàn bộ mảng:

~~~text
fib(n):
    if n == 0:
        return 0
    prev2 = 0
    prev1 = 1
    for i = 2 to n:
        current = prev1 + prev2
        prev2 = prev1
        prev1 = current
    return prev1
~~~

Thời gian vẫn \(O(n)\), bộ nhớ phụ giảm từ \(O(n)\) xuống \(O(1)\).

Với ba lô 0/1, có thể nén bảng hai chiều thành một chiều theo sức chứa. Nhưng phải duyệt \(c\) theo thứ tự giảm:

~~~text
for each item i:
    for c = W down to weight[i]:
        dp[c] = max(
            dp[c],
            value[i] + dp[c - weight[i]]
        )
~~~

Duyệt giảm bảo đảm DP tại \(c-weight[i]\) vẫn là giá trị của hàng trước, nên mỗi món chỉ được dùng một lần. Nếu duyệt tăng, trạng thái vừa cập nhật có thể bị dùng lại trong cùng lượt, biến bài toán thành một dạng cho phép chọn món nhiều lần.

Nén bộ nhớ chỉ đúng khi thứ tự ghi đè không phá hủy giá trị cũ còn cần. Đây là thay đổi cách lưu trạng thái, không phải thay đổi ngữ nghĩa toán học.

## 20. Trạng thái có thể lưu nhiều thành phần kết quả

Đôi khi một trạng thái cần lưu nhiều đại lượng cùng lúc. Ví dụ, nếu cần tìm cả chi phí nhỏ nhất và số đường đi đạt chi phí nhỏ nhất, có thể lưu:

\[
dp[s]=(bestCost[s],ways[s]).
\]

Khi kết hợp hai tiền nhiệm:

- Chọn tiền nhiệm có chi phí nhỏ hơn.
- Nếu chi phí bằng nhau, cộng số cách từ hai tiền nhiệm.

Không nên cố gộp hai mục tiêu vào một số duy nhất nếu phép gộp làm mất thông tin cần trả lời. Một cấu trúc giá trị dạng cặp hoặc bộ có thể biểu diễn rõ ràng hơn.

Tương tự, một DP có thể lưu cờ khả thi cùng giá trị tốt nhất, hoặc giá trị tốt nhất cùng thông tin truy vết để khôi phục lời giải.

## 21. Khôi phục lời giải từ trạng thái

Giá trị DP thường chỉ cho biết đáp án tối ưu, chưa chắc cho biết các lựa chọn tạo ra đáp án đó. Để khôi phục một lời giải cụ thể, có thể lưu thêm quyết định hoặc lần theo trạng thái tiền nhiệm.

Trong bài toán ba lô, ngoài bảng giá trị, ta có thể lưu:

- Có chọn món \(i\) ở trạng thái \((i,c)\) hay không.
- Hoặc so sánh DP tại \((i,c)\) với trạng thái \((i-1,c)\) và \((i-1,c-w_i)\) để lần ngược quyết định.

Bắt đầu từ \((n,W)\), nếu giá trị bằng DP tại \((i-1,c)\), có thể bỏ món \(i\). Nếu giá trị bằng \(v_i+dp[i-1][c-w_i]\), chọn món \(i\) và chuyển về \((i-1,c-w_i)\). Khi nhiều lựa chọn bằng nhau, có thể có nhiều lời giải tối ưu; thuật toán cần quy tắc chọn nếu chỉ muốn trả một lời giải.

Lưu thêm quyết định có thể tăng bộ nhớ, nhưng thường không đổi bậc thời gian nếu mỗi trạng thái chỉ lưu một lượng thông tin hằng số.

## 22. Các dấu hiệu cho thấy định nghĩa trạng thái chưa tốt

Hãy xem lại trạng thái nếu gặp một trong các dấu hiệu:

- Không thể viết công thức chuyển mà không đọc lại toàn bộ lịch sử.
- Cùng một khóa trạng thái nhưng các lời gọi có tập lựa chọn tương lai khác nhau.
- Công thức chuyển phải dùng nhiều điều kiện đặc biệt để sửa những trường hợp bị gộp sai.
- Không xác định được ý nghĩa của giá trị DP bằng một câu rõ ràng.
- Điều kiện cơ sở không khớp với định nghĩa trạng thái.
- Thứ tự tính có phụ thuộc chưa được giải quyết.
- Số chiều quá lớn vì trạng thái lưu cả những chi tiết không ảnh hưởng đến tương lai.
- Kết quả DP có vẻ đúng ở ví dụ nhỏ nhưng thất bại khi thay đổi thứ tự đầu vào hoặc trường hợp biên.

Một trạng thái tốt không nhất thiết có ít chiều nhất về mặt hình thức. Nó cần đủ thông tin để chứng minh chuyển tiếp đúng và đủ gọn để tính toán hiệu quả.

## 23. Quy trình thiết kế không gian trạng thái

Khi bắt đầu một bài toán quy hoạch động, hãy làm theo các bước:

1. **Xác định câu hỏi cần trả lời.** Tối thiểu hóa, tối đa hóa, đếm số cách hay kiểm tra khả thi?
2. **Xác định quyết định và tiến trình.** Những phần tử, vị trí, thời điểm hoặc tài nguyên nào đã được xử lý?
3. **Viết nghĩa trạng thái bằng lời.** Dùng câu “DP tại ... là ... trong bài toán ...”.
4. **Tìm thông tin lịch sử còn ảnh hưởng đến tương lai.** Chỉ giữ các thông tin cần để xác định lựa chọn hợp lệ và chi phí tiếp theo.
5. **Định nghĩa miền của từng thành phần.** Chỉ số bắt đầu từ đâu, có giới hạn nào, giá trị nào không hợp lệ?
6. **Xác định trạng thái cơ sở.** Những bài toán con nào có thể trả lời trực tiếp?
7. **Viết chuyển tiếp.** Mỗi lựa chọn dẫn đến trạng thái nào và đóng góp gì?
8. **Kiểm tra tính đầy đủ.** Chứng minh mọi lời giải hợp lệ đều được biểu diễn qua các chuyển tiếp.
9. **Kiểm tra tính không dư thừa.** Xem có thể bỏ một chiều hoặc nén lưu trữ mà vẫn giữ đủ thông tin không.
10. **Đếm trạng thái và chuyển tiếp.** Tính thời gian và bộ nhớ từ kích thước không gian thực sự cần xét.
11. **Xác định thứ tự tính.** Bảo đảm mọi trạng thái phụ thuộc đã có kết quả trước khi dùng.
12. **Kiểm tra bằng ví dụ nhỏ và trường hợp biên.** Đối chiếu ý nghĩa trạng thái với hành vi của thuật toán.

## 24. Những lỗi thường gặp

- **Chỉ đặt tên mảng DP mà không định nghĩa ý nghĩa.** Khi không rõ DP tại \((i,j)\) trả lời câu hỏi nào, công thức chuyển và cơ sở dễ mâu thuẫn.
- **Bỏ sót thông tin ảnh hưởng tương lai.** Hai lịch sử bị gộp có thể có tập lựa chọn hợp lệ khác nhau.
- **Lưu toàn bộ lịch sử vào trạng thái.** Không gian trạng thái tăng mạnh dù phần lớn thông tin không ảnh hưởng đến tương lai.
- **Nhầm trạng thái với giá trị DP.** Chỉ số là khóa bài toán con; số lưu tại ô là kết quả của bài toán con.
- **Nhầm trạng thái không đạt tới với giá trị 0.** Trạng thái bất khả thi cần được biểu diễn riêng nếu 0 là một đáp án hợp lệ.
- **Đếm số ô bảng thay cho số trạng thái cần tính.** Top-down có ghi nhớ có thể chỉ thăm một phần không gian ứng viên.
- **Thêm chiều nhưng không tính chi phí.** Số trạng thái thường là tích kích thước các chiều.
- **Nén bảng sai thứ tự.** Ghi đè giá trị còn cần có thể làm chuyển tiếp dùng nhầm kết quả của lượt hiện tại.
- **Dùng cùng ký hiệu cho hai nghĩa trạng thái khác nhau.** “Kết thúc đúng tại i” và “tốt nhất trong tiền tố i” là hai định nghĩa khác nhau.
- **Quên xác định thứ tự tính.** Một trạng thái không thể dùng giá trị phụ thuộc chưa được tính, trừ khi thuật toán giải được quan hệ phụ thuộc theo cách khác.

## 25. Tự kiểm tra

**Câu 1.** Trạng thái và giá trị DP khác nhau như thế nào?

**Đáp án:** Trạng thái xác định bài toán con; giá trị DP là đáp án hoặc thông tin được lưu cho bài toán con đó.

**Câu 2.** Vì sao tọa độ \((r,c)\) có thể đủ cho bài toán đường đi chỉ sang phải hoặc xuống dưới, nhưng không đủ khi giới hạn số lần đổi hướng?

**Đáp án:** Khi chỉ xét hai hướng đơn điệu, các lựa chọn tiếp theo được xác định bởi tọa độ. Nếu giới hạn số lần đổi hướng, lịch sử hướng và số lần rẽ đã dùng ảnh hưởng lựa chọn còn lại, nên cần thêm thông tin vào trạng thái.

**Câu 3.** Với DP tại \((i,c)\) của ba lô 0/1, hai thành phần \(i\) và \(c\) có ý nghĩa gì?

**Đáp án:** \(i\) là số món đầu tiên được phép xét; \(c\) là sức chứa tối đa. Giá trị DP là tổng giá trị lớn nhất có thể đạt được trong hai giới hạn đó.

**Câu 4.** Một không gian ứng viên có 10.000 trạng thái có nghĩa thuật toán top-down chắc chắn tính cả 10.000 trạng thái không?

**Đáp án:** Không. Cách top-down có ghi nhớ chỉ tính các trạng thái được gọi và đạt tới từ trạng thái ban đầu.

**Câu 5.** Trong bài toán dãy con tăng dài nhất, vì sao DP tại \(i\) cần được định nghĩa là dãy con kết thúc đúng tại \(i\)?

**Đáp án:** Định nghĩa này cho phép xét phần tử cuối trước đó \(j<i\) với \(a_j<a_i\), rồi nối \(a_i\). Nếu định nghĩa là tốt nhất trong tiền tố, công thức chuyển phải khác.

**Câu 6.** Vì sao nén DP ba lô 0/1 cần duyệt sức chứa theo chiều giảm?

**Đáp án:** Để giá trị ở sức chứa nhỏ hơn vẫn thuộc lượt xử lý món trước, ngăn món hiện tại được sử dụng lại nhiều lần trong cùng lượt.

---

Không gian trạng thái là mô hình các bài toán con mà quy hoạch động cần giải. Mỗi trạng thái phải có ý nghĩa rõ ràng, giữ đủ thông tin để xác định các quyết định còn lại và không mang theo lịch sử dư thừa. Sau khi định nghĩa trạng thái, hãy xác định giá trị được lưu, miền hợp lệ, trạng thái cơ sở và chuyển tiếp; cuối cùng đếm số trạng thái cùng chi phí xử lý để suy ra thời gian và bộ nhớ. Một định nghĩa tốt giúp cả chứng minh tính đúng đắn lẫn đánh giá độ phức tạp trở nên minh bạch.
