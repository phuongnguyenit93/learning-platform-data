# Không gian trạng thái và ý nghĩa của một trạng thái

Khi thiết kế quy hoạch động, quyết định quan trọng đầu tiên là xác định **một trạng thái đại diện cho bài toán con nào**. Mỗi trạng thái phải mô tả đủ thông tin để xác định những lựa chọn còn lại và kết quả cần tính. Nếu trạng thái thiếu thông tin, hai bài toán con khác nhau có thể bị gộp nhầm. Nếu trạng thái lưu cả lịch sử không còn ảnh hưởng đến tương lai, số trạng thái tăng lên và việc tái sử dụng kết quả kém hiệu quả.

**Không gian trạng thái** là tập hợp các trạng thái mà mô hình quy hoạch động cho phép hoặc cần xem xét. Mỗi trạng thái có một ý nghĩa cụ thể, chẳng hạn số cách đến một ô, giá trị lớn nhất với một sức chứa, hay độ dài dãy con tăng kết thúc tại một vị trí. Bảng DP chỉ là cách lưu kết quả; bản thân mảng hoặc bảng không định nghĩa ý nghĩa của trạng thái.

Bài học thuộc chương **Quy hoạch động** của module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. Module tập trung phân tích tính đúng đắn, thời gian và bộ nhớ bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời xem xét cận dưới, độ khó, thuật toán song song, chi phí I/O và đo thực nghiệm. Trong bài này, ta xây dựng mô hình trạng thái đủ chính xác để chứng minh chuyển tiếp, đếm số trạng thái và đánh giá thời gian, bộ nhớ.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt trạng thái, giá trị DP, không gian trạng thái và ô nhớ dùng để lưu kết quả.
- Viết một câu định nghĩa chính xác ý nghĩa của mỗi trạng thái.
- Xác định thông tin lịch sử nào ảnh hưởng đến các lựa chọn và chi phí tương lai.
- Phân biệt trạng thái thiếu thông tin, trạng thái vừa đủ và trạng thái dư thừa.
- Xác định miền trạng thái, trạng thái cơ sở, trạng thái hợp lệ và trạng thái đạt tới.
- Xây dựng chuyển tiếp phù hợp với mục tiêu tối thiểu hóa, tối đa hóa, đếm hoặc kiểm tra khả thi.
- Phân tích số trạng thái, số chuyển tiếp, thời gian và bộ nhớ.
- Chọn giữa bảng dày, lưu thưa, memoization, tabulation và nén bộ nhớ.
- Giải thích cách chứng minh tính đúng đắn từ ý nghĩa trạng thái và công thức chuyển.

## 1. Trạng thái, giá trị DP và không gian trạng thái

Ba khái niệm này liên quan chặt chẽ nhưng không đồng nghĩa.

- **Trạng thái** là mô tả hoặc khóa nhận diện một bài toán con, thường gồm một hay nhiều tham số.
- **Giá trị DP** là kết quả được lưu cho bài toán con đó: chi phí nhỏ nhất, giá trị lớn nhất, số cách, độ dài hoặc một giá trị Boolean.
- **Không gian trạng thái** là tập hợp các trạng thái mà mô hình có thể xét.

Ví dụ trong bài toán đường đi trên lưới:

- Trạng thái \((r,c)\) biểu diễn ô ở hàng \(r\), cột \(c\).
- Giá trị \(dp[r][c]\) có thể là số đường đi đến ô đó hoặc chi phí nhỏ nhất để đến đó.
- Không gian trạng thái gồm các cặp tọa độ hợp lệ của lưới.

Cùng một khóa trạng thái có thể lưu các loại giá trị DP khác nhau tùy câu hỏi. Vì thế, nhìn tên mảng như dp, ways hay best chưa đủ để hiểu thuật toán. Cần mô tả rõ bài toán con và ý nghĩa giá trị được lưu.

Trạng thái cũng không đồng nghĩa với ô trong mảng. Nếu trạng thái là cặp \((i,j)\), có thể lưu bằng dp[i][j]. Nếu trạng thái là tập con \(S\) và một đỉnh \(v\), có thể mã hóa \(S\) thành bitmask rồi lưu dp[mask][v]. Cấu trúc lưu trữ là lựa chọn triển khai; trạng thái là mô hình logic.

## 2. Định nghĩa trạng thái bằng một câu chính xác

Một cách thực hành tốt là viết câu:

> DP tại [các tham số] là [đại lượng cần tối ưu, đếm hoặc kiểm tra] trong bài toán con được xác định bởi [các điều kiện].

Ví dụ:

- ways[i] là số cách tạo tổng \(i\) từ tập đồng xu được phép.
- best[i] là chi phí nhỏ nhất để hoàn thành \(i\) công việc đầu tiên.
- dp[i][c] là giá trị lớn nhất khi chỉ xét \(i\) món đầu tiên và giới hạn sức chứa là \(c\).
- lis[i] là độ dài dãy con tăng dài nhất kết thúc chính xác tại vị trí \(i\).
- dp[r][c] là chi phí nhỏ nhất để đi từ ô xuất phát đến ô \((r,c)\).

Những mô tả nghe gần giống nhau có thể biểu diễn các bài toán con khác nhau. Chẳng hạn:

- “Tốt nhất đến vị trí \(i\)” có thể có nghĩa là kết thúc đúng tại \(i\), hoặc tốt nhất trong toàn bộ tiền tố từ đầu đến \(i\).
- “Chi phí ở ô \((r,c)\)” có thể là chi phí từ nguồn đến ô đó, hoặc chi phí từ ô đó đến đích.
- “Số cách tạo tổng \(x\)” cần nói rõ có phân biệt thứ tự, vị trí hay các đồng xu cùng mệnh giá hay không.
- “Giá trị tốt nhất” cần nói rõ là nhỏ nhất hay lớn nhất, và có cho phép chọn rỗng hay không.

Một câu định nghĩa rõ ràng giúp xác định trạng thái cơ sở, chuyển tiếp và đáp án. Nếu không thể viết câu đó mà không dùng những từ mơ hồ như “tốt nhất đến đây”, mô hình chưa đủ rõ để lập luận.

## 3. Trạng thái phải giữ đủ thông tin cho tương lai

Một trạng thái tốt giữ lại mọi thông tin của lịch sử có thể ảnh hưởng đến những lựa chọn hợp lệ và chi phí còn lại. Những chi tiết lịch sử không còn ảnh hưởng có thể được bỏ đi.

Một tiêu chuẩn hữu ích là: nếu hai lịch sử khác nhau dẫn đến cùng trạng thái \(s\), thì từ thời điểm đó phần bài toán còn lại phải giống nhau về tập hành động hợp lệ, chi phí tương lai và cách tính kết quả. Với bài toán đếm, trạng thái còn phải cho phép cộng gộp số lượng tiền tố một cách chính xác. Khi điều kiện này đúng, thuật toán có thể dùng chung một giá trị DP[s] cho các lịch sử đó.

### Ví dụ: đường đi trên lưới

Giả sử ta đếm số đường đi từ ô trên trái đến một ô \((i,j)\), chỉ được đi xuống hoặc sang phải. Nhiều đường đi khác nhau có thể đến cùng ô. Nếu các nước đi tiếp theo chỉ phụ thuộc tọa độ hiện tại và các ô bị chặn cố định, lịch sử đường đi trước đó không còn quan trọng.

Do đó, trạng thái \((i,j)\) là đủ. Không cần lưu toàn bộ chuỗi bước đã đi để tính số đường đến ô đó.

### Ví dụ: cùng vị trí nhưng tài nguyên khác nhau

Trong bài toán tìm đường có giới hạn nhiên liệu, hai hành trình có thể cùng đến thành phố \(v\), nhưng một hành trình còn 8 lít nhiên liệu và hành trình kia còn 2 lít. Các lựa chọn tiếp theo khác nhau, nên chỉ lưu thành phố \(v\) là không đủ.

Một trạng thái phù hợp có thể là:

\[
s=(v,f),
\]

trong đó \(f\) là lượng nhiên liệu còn lại. Nếu số lần tiếp nhiên liệu hoặc thời gian đã dùng cũng ảnh hưởng đến các lựa chọn sau, những đại lượng đó có thể phải được đưa vào trạng thái.

### Ví dụ: giới hạn số lần đổi hướng

Nếu đường đi trên lưới bị giới hạn số lần đổi hướng, tọa độ \((r,c)\) không còn đủ. Hai đường đi đến cùng ô có thể đã dùng số lần rẽ khác nhau. Ta có thể cần trạng thái:

\[
dp[r][c][d],
\]

trong đó \(d\) là số lần đổi hướng đã dùng, hoặc thêm hướng di chuyển trước đó nếu quy tắc phụ thuộc hướng.

Nguyên tắc là chỉ thêm thành phần phân biệt những lịch sử có tương lai khác nhau. Không nên thêm toàn bộ chuỗi bước đi nếu chỉ một vài thuộc tính của lịch sử ảnh hưởng đến tương lai.

## 4. Không gian trạng thái và các tập trạng thái liên quan

Gọi \(S\) là không gian trạng thái. Một trạng thái thường gồm một hoặc nhiều thành phần:

- Một chỉ số \(i\), ví dụ vị trí đang xét trong dãy.
- Một cặp chỉ số \((i,j)\), ví dụ hai tiền tố của hai chuỗi.
- Một tọa độ \((r,c)\) trên lưới.
- Một chỉ số cùng tài nguyên còn lại \((i,w)\).
- Một tập con hoặc bitmask \(M\), có thể đi kèm vị trí hiện tại.
- Một bộ tham số mô tả giai đoạn, vị trí và điều kiện của bài toán.

Nếu trạng thái có \(k\) thành phần và thành phần thứ \(q\) có \(m_q\) giá trị, số tổ hợp tối đa là:

\[
|S|\leq\prod_{q=1}^{k}m_q.
\]

Đây thường là cận trên của số trạng thái ứng viên. Không phải mọi tổ hợp đều hợp lệ hoặc có thể đạt tới.

Cần phân biệt bốn khái niệm:

- **Không gian ứng viên:** tất cả khóa trạng thái mà cấu trúc DP cho phép.
- **Trạng thái hợp lệ:** các khóa tương ứng với bài toán con có ý nghĩa.
- **Trạng thái đạt tới:** trạng thái có thể phát sinh từ trạng thái đầu thông qua các chuyển tiếp hợp lệ.
- **Trạng thái đã tính:** trạng thái mà thuật toán thực sự đánh giá và lưu kết quả.

Ngoài ra, **không gian được cấp phát** là các ô hoặc mục bộ nhớ mà cách cài đặt dành chỗ. Một bảng dày có thể cấp phát mọi ô trong miền chỉ số, kể cả trạng thái không hợp lệ hoặc không đạt tới. Memoization thường chỉ lưu trạng thái được gọi.

Ví dụ, bảng dp[i][w] có thể cấp phát cho mọi \(0\leq i\leq n\) và \(0\leq w\leq W\), nên có \((n+1)(W+1)\) ô. Nhưng một số trạng thái có thể không đạt tới do ràng buộc của bài toán hoặc do không có chuyển tiếp nào tạo ra chúng.

## 5. Trạng thái thiếu thông tin và trạng thái dư thừa

### Thiếu thông tin: gộp nhầm các bài toán con

Giả sử cần giải ba lô 0/1. Có \(n\) vật, vật \(i\) có trọng lượng \(w_i\) và giá trị \(v_i\), sức chứa tối đa là \(W\).

Nếu định nghĩa dp[i] là “giá trị tốt nhất sau khi xét i vật”, trạng thái này chưa nói rõ giới hạn sức chứa. Hai cách chọn khác nhau có thể cùng xét \(i\) vật nhưng đã dùng lượng trọng lượng khác nhau, nên các lựa chọn tiếp theo không giống nhau.

Một trạng thái đủ thông tin phổ biến là:

\[
DP(i,c)=\text{giá trị lớn nhất có thể đạt được khi chỉ xét }i
\text{ vật đầu và tổng trọng lượng không vượt }c.
\]

Ở đây cả \(i\) và \(c\) đều cần thiết.

### Thừa thông tin: lưu cả lịch sử không cần thiết

Với bài toán đường đi trên lưới, nếu trạng thái lưu toàn bộ đường đi đã đi qua trước khi đến \((i,j)\), hai lịch sử khác nhau sẽ tạo ra hai khóa cache khác nhau, dù phần bài toán còn lại giống hệt nhau. Số trạng thái có thể tăng theo số đường đi thay vì chỉ theo số ô.

Một trạng thái tốt nên loại bỏ lịch sử không ảnh hưởng đến tương lai. Tuy nhiên, không được bỏ thông tin chỉ để giảm số chiều; phải chứng minh rằng thông tin bị bỏ thực sự không cần thiết.

| Thiết kế trạng thái | Hệ quả |
|---|---|
| Thiếu thông tin | Gộp các bài toán con khác nhau, có thể cho kết quả sai |
| Vừa đủ | Chia sẻ được kết quả mà vẫn giữ đúng ý nghĩa bài toán con |
| Thừa thông tin | Tạo nhiều trạng thái tương đương, tăng thời gian và bộ nhớ |

## 6. Ý nghĩa trạng thái quyết định chuyển tiếp

Sau khi định nghĩa trạng thái, ta mới xây dựng công thức chuyển tiếp. Một công thức DP thường có bốn thành phần:

1. **Ý nghĩa trạng thái:** giá trị nào được lưu và điều kiện nào đang áp dụng.
2. **Trạng thái cơ sở:** những trường hợp có kết quả biết trực tiếp.
3. **Chuyển tiếp:** cách tính trạng thái hiện tại từ các trạng thái liên quan.
4. **Đáp án:** trạng thái hoặc phép tổng hợp trạng thái nào trả lời bài toán ban đầu.

Với bài toán tối thiểu hóa, nếu tại trạng thái \(s\) có tập hành động hợp lệ \(A(s)\), hành động \(a\) gây chi phí tức thời \(w(s,a)\) và chuyển sang trạng thái tiếp theo \(next(s,a)\), một dạng chuyển tiếp là:

\[
dp[s]=\min_{a\in A(s)}
\left(w(s,a)+dp[next(s,a)]\right).
\]

Với bài toán tối đa hóa, thay min bằng max. Nếu mục tiêu là đếm số cách, ta thường cộng số cách của các lựa chọn. Nếu mục tiêu là kiểm tra khả thi, ta kết hợp các kết quả Boolean.

Định nghĩa trạng thái phải làm cho tập hành động \(A(s)\), chi phí tức thời và trạng thái kế tiếp được xác định. Nếu cần đọc lại lịch sử đã bỏ đi để biết một hành động có hợp lệ hay không, trạng thái hiện tại chưa đủ.

## 7. Trạng thái cơ sở, không hợp lệ và không đạt tới

Ba loại trạng thái sau cần được phân biệt.

### 7.1. Trạng thái cơ sở

Đây là trạng thái có thể trả lời trực tiếp, không cần phụ thuộc vào trạng thái nhỏ hơn. Ví dụ:

\[
dp[0]=0
\]

cho bài toán tối đa hóa giá trị khi chưa xét món nào.

### 7.2. Trạng thái không hợp lệ

Một khóa có thể nằm trong miền chỉ số của mảng nhưng không đại diện cho một bài toán con hợp lệ. Ví dụ, sức chứa âm trong ba lô không phải trạng thái hợp lệ. Có thể loại bỏ nó bằng cách không tạo chuyển tiếp đến đó hoặc gán một giá trị đánh dấu phù hợp.

### 7.3. Trạng thái hợp lệ nhưng không đạt tới

Một trạng thái có thể có ý nghĩa toán học nhưng không thể phát sinh từ trạng thái ban đầu theo các quy tắc chuyển. Trong cách tính bảng đầy đủ, trạng thái này có thể vẫn được cấp phát nhưng không đóng góp vào đáp án.

Không nên đồng nhất “không thể đạt tới” với “giá trị tối ưu bằng 0”. Trong bài toán đếm, số cách bằng 0 có thể là một kết quả hợp lệ. Trong bài toán tối thiểu hóa, trạng thái không thể đạt tới thường được biểu diễn bằng \(+\infty\); trong bài toán tối đa hóa, có thể dùng \(-\infty\) hoặc một cờ khả thi riêng. Giá trị đánh dấu phải phù hợp với phép kết hợp và không được gây tràn số khi tính toán.

## 8. Giá trị DP phụ thuộc loại câu hỏi

Một không gian trạng thái có thể lưu các kiểu giá trị khác nhau. Phải xác định loại câu hỏi trước khi chọn phép kết hợp.

| Mục tiêu | Giá trị lưu tại trạng thái | Phép kết hợp thường gặp |
|---|---|---|
| Tối thiểu hóa | Chi phí nhỏ nhất | min |
| Tối đa hóa | Giá trị lớn nhất | max |
| Đếm số cách | Số lượng cách hợp lệ | Cộng |
| Kiểm tra tồn tại | Có hoặc không có lời giải | OR logic |
| Kiểm tra mọi cách | Tất cả lựa chọn đều thỏa | AND logic |

Ví dụ, với cùng các trạng thái biểu diễn tiền tố và tổng tiền, bài toán đổi tiền có thể hỏi số cách tạo ra số tiền \(x\), số đồng ít nhất để tạo ra \(x\), hoặc có thể tạo ra \(x\) hay không. Không gian chỉ số có thể tương tự, nhưng ý nghĩa giá trị DP và phép chuyển khác nhau.

Đôi khi một trạng thái cần lưu nhiều đại lượng cùng lúc. Nếu cần tìm cả chi phí nhỏ nhất và số đường đi đạt chi phí nhỏ nhất, có thể lưu:

\[
dp[s]=(bestCost[s],ways[s]).
\]

Khi kết hợp các tiền nhiệm, chọn tiền nhiệm có chi phí nhỏ hơn; nếu chi phí bằng nhau, cộng số cách từ các tiền nhiệm đó. Một cấu trúc giá trị dạng cặp giúp giữ cả hai thông tin mà không làm mất mục tiêu phụ.

## 9. Ví dụ: trạng thái của Fibonacci

Với dãy Fibonacci:

\[
F(0)=0,\qquad F(1)=1,\qquad
F(n)=F(n-1)+F(n-2)\quad(n\ge2).
\]

Ta định nghĩa trạng thái \(n\) là chỉ số của số Fibonacci cần tính, còn giá trị tại trạng thái \(n\) là:

\[
dp[n]=F(n).
\]

Chuyển tiếp:

\[
dp[n]=dp[n-1]+dp[n-2],\qquad n\ge2.
\]

Trạng thái cơ sở:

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

Không gian trạng thái gồm các chỉ số \(0,1,\ldots,n\), có \(n+1\) trạng thái. Mỗi trạng thái sau hai trạng thái cơ sở cần một phép cộng, nên thời gian là \(O(n)\). Nếu lưu toàn bộ bảng, bộ nhớ là \(O(n)\).

Vì trạng thái \(i\) chỉ phụ thuộc hai trạng thái ngay trước, có thể chỉ giữ hai giá trị gần nhất để giảm bộ nhớ phụ xuống \(O(1)\). Việc nén bộ nhớ không thay đổi ý nghĩa toán học của trạng thái; nó chỉ thay đổi cách lưu những giá trị còn cần cho các chuyển tiếp sau.

## 10. Ví dụ: đường đi trên lưới

Cho lưới có \(R\) hàng và \(C\) cột, đánh số từ 0. Bắt đầu tại ô \((0,0)\), chỉ được đi sang phải hoặc xuống dưới.

### 10.1. Đếm số đường đi

Định nghĩa:

\[
dp[r][c]=\text{số đường đi từ }(0,0)\text{ đến }(r,c).
\]

Trạng thái gồm hai chỉ số hàng và cột. Tọa độ xác định đủ vị trí hiện tại vì các nước đi tiếp theo chỉ phụ thuộc vị trí và các ô bị chặn cố định.

Chỉ có một cách đứng tại ô bắt đầu mà chưa đi bước nào:

\[
dp[0][0]=1.
\]

Để đến \((r,c)\), bước cuối cùng phải đến từ ô phía trên \((r-1,c)\) hoặc ô bên trái \((r,c-1)\):

\[
dp[r][c]=dp[r-1][c]+dp[r][c-1].
\]

Chỉ cộng những ô tiền nhiệm tồn tại và hợp lệ. Có thể xử lý hàng đầu và cột đầu bằng điều kiện biên riêng. Đáp án là \(dp[R-1][C-1]\).

Không gian trạng thái có \(RC\) trạng thái. Mỗi trạng thái được tính trong thời gian hằng số từ tối đa hai trạng thái trước đó, nên thời gian là \(O(RC)\). Bảng đầy đủ dùng \(O(RC)\) bộ nhớ.

Với lưới 3 hàng, 4 cột không có ô bị chặn:

| \(r\backslash c\) | 0 | 1 | 2 | 3 |
|---|---:|---:|---:|---:|
| 0 | 1 | 1 | 1 | 1 |
| 1 | 1 | 2 | 3 | 4 |
| 2 | 1 | 3 | 6 | 10 |

Giá trị tại mỗi ô là số cách đến ô đó. Bảng cho thấy trạng thái là tọa độ, còn giá trị DP là số đường đi ứng với tọa độ ấy.

### 10.2. Tối thiểu hóa chi phí đường đi

Nếu mỗi ô có chi phí \(cost[r][c]\), ta có thể dùng cùng khóa trạng thái nhưng định nghĩa giá trị khác:

\[
dp[r][c]=\text{chi phí nhỏ nhất của đường đi từ }(0,0)
\text{ đến }(r,c),
\]

tính cả ô bắt đầu và ô hiện tại.

Trạng thái cơ sở:

\[
dp[0][0]=cost[0][0].
\]

Với các ô còn lại:

\[
dp[r][c]=cost[r][c]+
\min\left(dp[r-1][c],dp[r][c-1]\right),
\]

chỉ lấy các tiền nhiệm nằm trong lưới và có thể đi tới. Có thể dùng \(+\infty\) cho tiền nhiệm không hợp lệ nếu cách cài đặt xử lý an toàn giá trị này.

Không gian trạng thái vẫn có \(RC\) trạng thái, mỗi trạng thái có tối đa hai tiền nhiệm, nên thời gian \(O(RC)\). Bảng đầy đủ dùng \(O(RC)\) bộ nhớ; nếu chỉ cần kết quả cuối, có thể lưu một hàng và giảm bộ nhớ xuống \(O(C)\).

Hai ví dụ trên dùng cùng tọa độ nhưng mục tiêu khác nhau: một bài toán đếm số đường, bài còn lại tối thiểu hóa chi phí. Vì thế giá trị DP, phép kết hợp và trạng thái cơ sở khác nhau.

Nếu bài toán bổ sung giới hạn số lần đổi hướng, trạng thái \((r,c)\) không còn đủ. Ta cần thêm số lần đổi hướng hoặc hướng di chuyển trước đó, vì thông tin đó ảnh hưởng đến các bước hợp lệ trong tương lai.

## 11. Ví dụ: ba lô 0/1 và ý nghĩa của hai chiều

Có \(n\) vật. Vật thứ \(i\) có trọng lượng \(w_i\) và giá trị \(v_i\). Mỗi vật được chọn tối đa một lần. Ba lô có sức chứa \(W\). Cần tối đa hóa tổng giá trị mà tổng trọng lượng không vượt quá \(W\).

Định nghĩa:

\[
dp[i][c]=
\text{giá trị lớn nhất có thể đạt được khi chỉ xét }i
\text{ vật đầu tiên và tổng trọng lượng không vượt }c.
\]

Trong đó:

- \(i\) xác định những vật nào được phép dùng.
- \(c\) là sức chứa cho phép.
- Giá trị DP là tổng giá trị lớn nhất của một tập vật hợp lệ.

Trạng thái cơ sở:

\[
dp[0][c]=0,\qquad dp[i][0]=0.
\]

Khi xét vật thứ \(i\), có hai lựa chọn:

- Không chọn vật: giá trị là \(dp[i-1][c]\).
- Chọn vật nếu \(w_i\le c\): giá trị là \(dp[i-1][c-w_i]+v_i\).

Do đó:

\[
dp[i][c]=
\begin{cases}
dp[i-1][c], & c<w_i,\\
\max(dp[i-1][c],dp[i-1][c-w_i]+v_i), & c\ge w_i.
\end{cases}
\]

Chỉ dùng hàng \(i-1\) ở vế phải bảo đảm mỗi vật được chọn tối đa một lần. Nếu dùng nhầm hàng \(i\), một vật có thể bị lấy nhiều lần, biến bài toán thành biến thể cho phép lấy lặp.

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

Đáp án là \(dp[n][W]\). Có \((n+1)(W+1)\) trạng thái, mỗi trạng thái làm số phép toán hằng số, nên thời gian \(O(nW)\), bộ nhớ bảng \(O(nW)\).

Đây là độ phức tạp giả đa thức nếu \(W\) được mã hóa bằng nhị phân: độ dài biểu diễn của \(W\) chỉ là \(O(\log W)\). Khi đánh giá độ phức tạp theo kích thước đầu vào, cần nêu rõ tham số \(W\).

Có thể nén bảng hai chiều thành một chiều theo sức chứa, nhưng phải duyệt sức chứa theo thứ tự giảm dần:

~~~text
for each item i:
    for c = W down to weight[i]:
        dp[c] = max(
            dp[c],
            value[i] + dp[c - weight[i]]
        )
~~~

Duyệt giảm bảo đảm dp[c - weight[i]] vẫn là giá trị của hàng trước, nên mỗi món chỉ được dùng một lần. Nếu duyệt tăng, trạng thái vừa cập nhật có thể bị dùng lại trong cùng lượt, biến bài toán thành dạng cho phép chọn món nhiều lần.

Nếu bỏ chiều \(i\), ta không còn biết những món nào đã được xét. Nếu bỏ chiều \(c\), ta không còn biết giới hạn sức chứa. Hai chiều đều mang thông tin cần thiết.

## 12. Ví dụ: dãy con tăng dài nhất

Cho dãy \(A[0],A[1],\ldots,A[n-1]\). Cần tìm độ dài dãy con tăng dài nhất, trong đó các phần tử được giữ theo thứ tự chỉ số nhưng không nhất thiết liên tiếp.

Định nghĩa:

\[
L[i]=\text{độ dài dãy con tăng dài nhất kết thúc chính xác tại vị trí }i.
\]

Trạng thái phải nói rõ dãy con **kết thúc tại i**. Mỗi phần tử tự nó tạo thành dãy con tăng có độ dài 1:

\[
L[i]=1
\]

trước khi xét các phần tử đứng trước.

Nếu \(j<i\) và \(A[j]<A[i]\), ta có thể nối \(A[i]\) vào một dãy con tăng kết thúc tại \(j\):

\[
L[i]=1+\max_{\substack{0\le j<i\\A[j]<A[i]}}L[j],
\]

với quy ước giá trị lớn nhất của tập rỗng là 0. Đáp án không nhất thiết là \(L[n-1]\), vì dãy con tăng dài nhất có thể kết thúc ở bất kỳ vị trí nào:

\[
\operatorname{LIS}(A)=\max_{0\le i<n}L[i].
\]

Có \(n\) trạng thái. Để tính trạng thái \(i\), ta xét tối đa \(i\) vị trí trước đó. Tổng số cặp được kiểm tra là:

\[
\sum_{i=0}^{n-1}i=\Theta(n^2).
\]

Do đó thời gian là \(O(n^2)\), bộ nhớ \(O(n)\). Một thuật toán LIS khác đạt \(O(n\log n)\) bằng cách duy trì mảng các giá trị đuôi tốt nhất theo độ dài. Mảng đó có ý nghĩa trạng thái khác với \(L[i]\); không nên trộn hai cách diễn giải trong cùng một công thức.

## 13. Nhiều cách định nghĩa trạng thái và khôi phục lời giải

Một bài toán có thể có nhiều mô hình trạng thái đúng. Với bài toán đường đi, có thể định nghĩa:

- \(dp[r][c]\) là chi phí nhỏ nhất từ nguồn đến ô \((r,c)\).
- \(costToGo[r][c]\) là chi phí nhỏ nhất từ ô \((r,c)\) đến đích.

Hai định nghĩa nhìn cùng lưới từ hai hướng khác nhau. Với DP từ nguồn, khởi tạo ở ô xuất phát và xét tiền nhiệm. Với DP về đích, khởi tạo ở ô đích và xét các ô kế tiếp. Không được trộn khởi tạo của hướng này với công thức chuyển của hướng kia.

Giá trị DP thường chỉ cho biết đáp án tối ưu, chưa chắc cho biết các lựa chọn tạo ra đáp án đó. Để khôi phục một lời giải cụ thể, có thể lưu thêm quyết định hoặc lần theo trạng thái tiền nhiệm.

Trong bài toán ba lô, ngoài bảng giá trị, ta có thể lưu có chọn món \(i\) ở trạng thái \((i,c)\) hay không. Hoặc lần ngược bằng cách so sánh:

- Nếu giá trị bằng \(dp[i-1][c]\), có thể bỏ món \(i\).
- Nếu giá trị bằng \(v_i+dp[i-1][c-w_i]\), chọn món \(i\) rồi chuyển về \((i-1,c-w_i)\).

Khi nhiều lựa chọn có cùng giá trị, có thể có nhiều lời giải tối ưu. Nếu chỉ muốn trả về một lời giải, thuật toán cần quy tắc chọn nhất quán. Lưu thêm quyết định có thể tăng bộ nhớ, nhưng thường không đổi bậc thời gian nếu mỗi trạng thái chỉ lưu một lượng thông tin hằng số.

## 14. Đồ thị phụ thuộc và thứ tự tính

Có thể xem mỗi trạng thái là một đỉnh của đồ thị. Có cạnh từ trạng thái \(t\) đến trạng thái \(s\) nếu tính DP tại \(s\) cần kết quả DP tại \(t\).

Nếu đồ thị phụ thuộc không có chu trình, nó là đồ thị có hướng không chu trình (DAG). Ta có thể tính DP theo một thứ tự tô-pô để mọi trạng thái phụ thuộc được xử lý trước trạng thái cần nó.

Ví dụ, nếu DP tại 2 cần kết quả tại 0 và 1, còn DP tại 3 cần kết quả tại 2 và 1, ta có thể tính theo thứ tự 0, 1, 2, 3.

Trong các bài toán phổ biến:

- Lưới: tính từ trên xuống dưới và trái sang phải nếu mỗi ô phụ thuộc ô phía trên và bên trái.
- Ba lô: tăng dần số vật đã xét, vì hàng \(i\) phụ thuộc hàng \(i-1\).
- LIS dạng \(L[i]\): tăng dần chỉ số \(i\), vì \(L[i]\) phụ thuộc các chỉ số \(j<i\).

Nếu chuyển tiếp tạo chu trình, một phép tính DP theo thứ tự đơn giản có thể không áp dụng trực tiếp. Một số bài toán cần thuật toán điểm bất động, quy hoạch động trên chu trình có cấu trúc đặc biệt hoặc biến đổi mô hình để khôi phục tính không chu trình.

### Memoization và tabulation

Hai cách triển khai phổ biến sử dụng cùng ý nghĩa trạng thái.

**Memoization (top-down)** bắt đầu từ trạng thái cần trả lời, gọi đệ quy đến các trạng thái phụ thuộc và lưu kết quả khi tính xong:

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

Ưu điểm là chỉ tính những trạng thái được yêu cầu và đạt tới. Cách này thuận tiện khi không gian ứng viên lớn nhưng chỉ một phần nhỏ trạng thái có thể xuất hiện. Nó sử dụng thêm ngăn xếp đệ quy.

**Tabulation (bottom-up)** xác định thứ tự sao cho các trạng thái phụ thuộc đã được tính trước:

~~~text
initialize base states
for state in dependency-compatible order:
    compute dp[state] from predecessor states
return answer state
~~~

Cách này không cần ngăn xếp đệ quy và thứ tự tính thường rõ ràng. Tuy nhiên, một bảng dày có thể tính cả trạng thái không cần thiết.

Hai cách này không thay đổi ý nghĩa của trạng thái. Nếu top-down và bottom-up cho kết quả khác nhau, cần kiểm tra định nghĩa trạng thái, điều kiện cơ sở, chuyển tiếp và thứ tự tính.

## 15. Từ không gian trạng thái suy ra thời gian và bộ nhớ

Độ phức tạp thời gian của DP có thể ước lượng bằng tổng chi phí xử lý các trạng thái thực sự được tính:

\[
T\approx
\sum_{s\in S_{\mathrm{computed}}}
\text{chi phí xử lý trạng thái }s.
\]

Nếu có \(N\) trạng thái được tính và mỗi trạng thái xét tối đa \(K\) chuyển tiếp, mỗi chuyển tiếp tốn \(O(1)\), thì:

\[
T(N)=O(NK).
\]

Khi \(K\) là hằng số, thời gian tuyến tính theo số trạng thái đã thăm. Nếu mỗi trạng thái duyệt qua \(O(n)\) lựa chọn, cần nhân thêm yếu tố đó.

| Bài toán | Trạng thái | Số trạng thái tối đa | Chuyển tiếp mỗi trạng thái | Thời gian điển hình |
|---|---|---:|---:|---:|
| Fibonacci | \(i\) | \(O(n)\) | \(O(1)\) | \(O(n)\) |
| Đường đi trên lưới | \((r,c)\) | \(O(RC)\) | Tối đa 2 | \(O(RC)\) |
| Ba lô 0/1 | \((i,c)\) | \(O(nW)\) | Tối đa 2 | \(O(nW)\) |
| LIS cơ bản | \(i\) | \(O(n)\) | \(O(n)\) | \(O(n^2)\) |
| LCS | \((i,j)\) | \(O(mn)\) | Tối đa 3 | \(O(mn)\) |
| Tập đỉnh đã thăm và đỉnh hiện tại | \((M,v)\) | \(O(n2^n)\) | Có thể \(O(n)\) | Có thể \(O(n^2 2^n)\) |

Nếu trạng thái có \(d\) chiều với kích thước lần lượt \(N_1,\ldots,N_d\), số trạng thái ứng viên tối đa là:

\[
N=\prod_{i=1}^{d}N_i.
\]

Thêm một chiều có thể làm số trạng thái tăng rất nhanh. Vì vậy, mỗi chiều mới phải được biện minh bằng thông tin cần thiết cho bài toán con.

Nếu mỗi trạng thái lưu một giá trị có kích thước \(O(1)\) từ máy, bảng DP dày cần \(O(|S|)\) bộ nhớ. Nếu mỗi giá trị có kích thước biến thiên, phải cộng kích thước biểu diễn thực tế. Ngoài bảng còn có thể có stack đệ quy, hàng đợi trạng thái, metadata và dữ liệu đầu vào.

Với bài toán ba lô, \(O(nW)\) là giả đa thức vì phụ thuộc giá trị số \(W\), không chỉ số bit cần để biểu diễn \(W\). Với trạng thái bitmask, số trạng thái có thể tăng theo hàm mũ \(2^n\), dù mỗi trạng thái chỉ cần một lượng công việc nhỏ.

## 16. Bảng dày và lưu trạng thái thưa

Một bảng nhiều chiều thuận tiện khi các chỉ số nằm trong miền nhỏ, liên tục và phần lớn trạng thái đều có thể được sử dụng. Nhưng nếu miền rất lớn và chỉ một phần nhỏ trạng thái đạt tới, bảng dày có thể lãng phí bộ nhớ.

### Bảng dày

Nếu trạng thái là \((i,j)\) với \(0\le i\le n\) và \(0\le j\le W\), ta có thể cấp phát mảng hai chiều. Truy cập theo chỉ số nhanh và chi phí bộ nhớ dễ dự đoán:

\[
O(nW).
\]

### Bảng thưa hoặc map

Nếu chỉ một phần nhỏ các cặp \((i,j)\) được yêu cầu, có thể dùng map hoặc hash map để lưu những trạng thái đã tính. Bộ nhớ tỷ lệ với số trạng thái được thăm:

\[
O(|S_{\mathrm{visited}}|).
\]

Đổi lại, tra cứu và cấp phát có overhead; thứ tự duyệt có thể kém tuần tự và locality bộ nhớ kém hơn mảng. Nếu hầu hết trạng thái đều được dùng, bảng dày thường đơn giản và hiệu quả hơn.

Ví dụ, trạng thái có dạng \((i,j,k)\) với:

\[
0\le i\le n,\quad 0\le j\le W,\quad 0\le k\le K
\]

có không gian ứng viên \((n+1)(W+1)(K+1)\) trạng thái. Nhưng nếu từ trạng thái khởi đầu chỉ có một phần nhỏ tổ hợp đạt tới, memoization có thể chỉ tính phần đó. Lưu thưa tiết kiệm bộ nhớ khi mật độ trạng thái thấp, nhưng không thay đổi cận xấu nhất nếu thuật toán vẫn có thể thăm gần như toàn bộ không gian.

## 17. Nén bộ nhớ mà không làm mất ý nghĩa

Sau khi xác định trạng thái đúng, có thể tìm cách lưu ít hơn mà vẫn giữ đủ các giá trị cần cho tương lai. Việc nén chỉ đúng khi thứ tự ghi đè không phá hủy giá trị cũ còn cần.

### Fibonacci

DP tại \(i\) chỉ phụ thuộc DP tại \(i-1\) và \(i-2\). Vì vậy không cần giữ toàn bộ mảng:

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

### Đường đi trên lưới

Nếu chỉ cần kết quả cuối, có thể lưu một hàng và cập nhật từ trái sang phải:

~~~text
for i = 0 to R - 1:
    for j = 0 to C - 1:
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

Nhờ hiểu đúng ý nghĩa của mỗi ô trước và sau khi cập nhật, ta giữ được công thức ban đầu trong khi giảm bộ nhớ từ \(O(RC)\) xuống \(O(C)\).

### Ba lô 0/1

Có thể nén bảng xuống một chiều theo sức chứa, nhưng phải duyệt sức chứa giảm dần. Nếu duyệt tăng dần, trạng thái vừa cập nhật có thể bị dùng lại trong cùng lượt, khiến một món được chọn nhiều lần. Thứ tự cập nhật là một phần của tính đúng đắn, không chỉ là chi tiết tối ưu.

Không nên nén bộ nhớ trước khi xác định quan hệ phụ thuộc và thời điểm một giá trị không còn được sử dụng. Nếu xóa một trạng thái vẫn cần cho bước sau, thuật toán sẽ sai.

## 18. Chứng minh tính đúng đắn từ ý nghĩa trạng thái

Một định nghĩa trạng thái rõ ràng giúp chứng minh thuật toán. Cách chứng minh phổ biến là quy nạp theo thứ tự tính hoặc theo kích thước bài toán con.

Với mỗi trạng thái \(s\), ta cần chứng minh:

1. **Cơ sở:** các trạng thái cơ sở có giá trị đúng theo định nghĩa.
2. **Giả thiết quy nạp:** các trạng thái phụ thuộc được tính đúng.
3. **Bước chuyển:** công thức xét đủ mọi lựa chọn hợp lệ và không thêm lựa chọn không hợp lệ.
4. **Kết luận:** giá trị được tính cho trạng thái hiện tại đúng theo ý nghĩa đã định nghĩa.
5. **Đáp án:** trạng thái cuối hoặc phép tổng hợp trạng thái trả về đúng lời giải bài toán gốc.

### Ví dụ lập luận cho ba lô 0/1

Với \(dp[i][c]\) là giá trị lớn nhất khi xét \(i\) vật đầu và sức chứa không vượt \(c\), mọi lời giải tối ưu thuộc đúng một trong hai nhóm:

- Không chọn vật thứ \(i\). Khi đó giá trị tốt nhất là \(dp[i-1][c]\).
- Có chọn vật thứ \(i\). Khi đó \(w_i\le c\), và phần còn lại phải là lời giải tốt nhất trên \(i-1\) vật đầu với sức chứa \(c-w_i\), có giá trị \(dp[i-1][c-w_i]+v_i\).

Hai nhóm bao phủ mọi lời giải và công thức lấy giá trị lớn hơn. Theo quy nạp theo \(i\), bảng DP tính đúng.

Nếu trạng thái chỉ có \(i\) mà không có \(c\), ta không thể diễn đạt phần còn lại phải thỏa sức chứa nào. Đây là lý do trạng thái thiếu thông tin cũng làm cho chứng minh chuyển tiếp không đầy đủ.

## 19. Dấu hiệu của một định nghĩa trạng thái chưa tốt

Hãy xem lại trạng thái nếu gặp một trong các dấu hiệu:

- Không thể viết công thức chuyển mà không đọc lại toàn bộ lịch sử.
- Cùng một khóa trạng thái nhưng các lịch sử có tập lựa chọn tương lai khác nhau.
- Công thức chuyển phải dùng nhiều điều kiện đặc biệt để sửa những trường hợp bị gộp sai.
- Không xác định được ý nghĩa của giá trị DP bằng một câu rõ ràng.
- Điều kiện cơ sở không khớp với định nghĩa trạng thái.
- Thứ tự tính có phụ thuộc chưa được giải quyết.
- Số chiều quá lớn vì trạng thái lưu cả những chi tiết không ảnh hưởng đến tương lai.
- Kết quả DP đúng ở ví dụ nhỏ nhưng thất bại khi thay đổi thứ tự đầu vào hoặc trường hợp biên.
- Không phân biệt được trạng thái không đạt tới với một trạng thái có giá trị 0 hợp lệ.
- Đếm số ô bảng thay cho số trạng thái thực sự được tính.

Các lỗi thường gặp khác gồm viết công thức trước khi định nghĩa trạng thái, lấy sai trạng thái cuối, cập nhật sai thứ tự khi nén bộ nhớ, quên chi phí chuyển tiếp và cho rằng memoization tự động làm không gian trạng thái nhỏ.

Một trạng thái tốt không nhất thiết có ít chiều nhất về mặt hình thức. Nó cần đủ thông tin để chứng minh chuyển tiếp đúng và đủ gọn để tính toán hiệu quả.

## 20. Quy trình thiết kế không gian trạng thái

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

## 21. Bài tập tự kiểm tra

**Câu 1.** Trạng thái và giá trị DP khác nhau như thế nào?

**Đáp án:** Trạng thái xác định bài toán con; giá trị DP là đáp án hoặc thông tin được lưu cho bài toán con đó.

**Câu 2.** Vì sao tọa độ \((r,c)\) có thể đủ cho bài toán đường đi chỉ sang phải hoặc xuống dưới, nhưng không đủ khi giới hạn số lần đổi hướng?

**Đáp án:** Khi chỉ xét hai hướng đơn điệu, các lựa chọn tiếp theo được xác định bởi tọa độ. Nếu giới hạn số lần đổi hướng, lịch sử hướng và số lần rẽ đã dùng ảnh hưởng lựa chọn còn lại, nên cần thêm thông tin vào trạng thái.

**Câu 3.** Với DP tại \((i,c)\) của ba lô 0/1, hai thành phần \(i\) và \(c\) có ý nghĩa gì?

**Đáp án:** \(i\) là số món đầu tiên được phép xét; \(c\) là sức chứa tối đa. Giá trị DP là tổng giá trị lớn nhất có thể đạt được trong hai giới hạn đó.

**Câu 4.** Một không gian ứng viên có 10.000 trạng thái có nghĩa thuật toán top-down chắc chắn tính cả 10.000 trạng thái không?

**Đáp án:** Không. Cách top-down có ghi nhớ chỉ tính các trạng thái được gọi và đạt tới từ trạng thái ban đầu.

**Câu 5.** Trong bài toán dãy con tăng dài nhất, vì sao DP tại \(i\) cần được định nghĩa là dãy con kết thúc đúng tại \(i\)?

**Đáp án:** Định nghĩa này cho phép xét phần tử cuối trước đó \(j<i\) với \(A[j]<A[i]\), rồi nối \(A[i]\). Nếu định nghĩa là tốt nhất trong tiền tố, công thức chuyển phải khác.

**Câu 6.** Vì sao nén DP ba lô 0/1 cần duyệt sức chứa theo chiều giảm?

**Đáp án:** Để giá trị ở sức chứa nhỏ hơn vẫn thuộc lượt xử lý món trước, ngăn món hiện tại được sử dụng lại nhiều lần trong cùng lượt.

**Câu 7.** Trạng thái hợp lệ nhưng không đạt tới khác trạng thái không hợp lệ như thế nào?

**Đáp án:** Trạng thái hợp lệ có ý nghĩa toán học nhưng không phát sinh từ trạng thái đầu theo các chuyển tiếp. Trạng thái không hợp lệ không đại diện cho một bài toán con có nghĩa, chẳng hạn sức chứa âm trong bài toán ba lô.

**Câu 8.** Nếu một trạng thái có tối đa \(K\) chuyển tiếp, mỗi chuyển tiếp tốn \(O(1)\), và có \(N\) trạng thái được tính, thời gian DP có cận nào?

**Đáp án:** \(O(NK)\). Nếu \(K\) là hằng số, thời gian là \(O(N)\).

**Câu 9.** Top-down và bottom-up có làm thay đổi ý nghĩa toán học của trạng thái không?

**Đáp án:** Không. Chúng khác cách duyệt và lưu trạng thái; định nghĩa trạng thái, giá trị DP và chuyển tiếp phải nhất quán.

**Câu 10.** Khi nào nên cân nhắc lưu trạng thái thưa?

**Đáp án:** Khi không gian ứng viên lớn nhưng chỉ một phần nhỏ trạng thái thực sự đạt tới. Cần cân nhắc overhead tra cứu, cấp phát và locality so với bảng dày.

## Kết luận

Không gian trạng thái là mô hình các bài toán con mà quy hoạch động cần giải. Mỗi trạng thái phải có ý nghĩa rõ ràng, giữ đủ thông tin để xác định các quyết định còn lại và không mang theo lịch sử dư thừa. Sau khi định nghĩa trạng thái, hãy xác định giá trị được lưu, miền hợp lệ, trạng thái cơ sở và chuyển tiếp; cuối cùng đếm số trạng thái cùng chi phí xử lý để suy ra thời gian và bộ nhớ. Bảng dày, lưu thưa, memoization, tabulation và nén bộ nhớ là các cách triển khai mô hình đó. Một định nghĩa trạng thái tốt giúp chứng minh tính đúng đắn và đánh giá độ phức tạp trở nên minh bạch.
