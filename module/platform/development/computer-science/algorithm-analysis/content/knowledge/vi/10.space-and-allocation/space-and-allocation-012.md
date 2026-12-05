# Đánh đổi thời gian–không gian qua tiền xử lý và lưu thông tin phụ

Một thuật toán có thể dùng thêm bộ nhớ để giảm thời gian xử lý. Thay vì quét lại toàn bộ dữ liệu cho mỗi truy vấn, ta có thể tiền xử lý dữ liệu một lần, lưu chỉ mục hoặc bảng tổng hợp, rồi trả lời truy vấn nhanh hơn. Ngược lại, nếu bộ nhớ hạn chế, ta có thể bỏ bớt thông tin đã tính và chấp nhận tính lại khi cần.

Đó là **đánh đổi thời gian–không gian** (time–space tradeoff). Quyết định phù hợp phụ thuộc vào kích thước dữ liệu, số lần truy vấn, tần suất cập nhật, giới hạn bộ nhớ và chi phí tạo cũng như duy trì thông tin phụ. Một cấu trúc dữ liệu chiếm thêm \(O(n)\) bộ nhớ có thể rất đáng giá nếu nó giảm hàng nghìn lần quét \(O(n)\) xuống các truy vấn \(O(1)\) hoặc \(O(\log n)\). Nhưng nếu chỉ có một truy vấn hoặc dữ liệu thay đổi liên tục, chi phí tiền xử lý và cập nhật có thể lớn hơn phần thời gian tiết kiệm được.

Bài học thuộc module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, nơi người học phân tích tính đúng đắn, thời gian và bộ nhớ bằng ký pháp tiệm cận, phân tích vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất. Phạm vi học tập còn kết hợp cận dưới, độ khó tính toán, thuật toán song song, chi phí I/O và đo thực nghiệm để đánh giá giải pháp theo quy mô đầu vào. Bài này tập trung mô hình hóa chi phí tiền xử lý, thông tin phụ và việc sử dụng chúng qua nhiều truy vấn.

## 1. Mô hình hóa thời gian và không gian

Khi đánh giá một phương án có tiền xử lý, không nên chỉ nhìn vào thời gian của một truy vấn. Hãy tách quá trình thành các phần:

- \(n\): kích thước dữ liệu đầu vào.
- \(q\): số truy vấn được thực hiện trên dữ liệu đó.
- \(P(n)\): thời gian tiền xử lý.
- \(Q(n)\): thời gian trả lời một truy vấn sau tiền xử lý.
- \(U(n)\): thời gian cập nhật thông tin phụ khi dữ liệu thay đổi.
- \(S_{\mathrm{aux}}(n)\): bộ nhớ phụ cần để lưu thông tin đã tính.

Nếu dữ liệu tĩnh và có \(q\) truy vấn, tổng thời gian có dạng:

\[
T(n,q)=P(n)+qQ(n).
\]

Nếu không tiền xử lý mà mỗi truy vấn quét trực tiếp dữ liệu với chi phí \(L(n)\), tổng thời gian là:

\[
T_{\mathrm{scan}}(n,q)=qL(n).
\]

Phương án tiền xử lý có lợi về thời gian khi:

\[
P(n)+qQ(n)<qL(n).
\]

Nếu \(L(n)>Q(n)\), có thể biến đổi thành:

\[
q>\frac{P(n)}{L(n)-Q(n)}.
\]

Vế phải là ngưỡng truy vấn hòa vốn theo mô hình đang dùng. Số truy vấn thực tế phải đủ lớn để bù chi phí chuẩn bị. Công thức chỉ có ý nghĩa khi các hàm chi phí cùng đo một đơn vị và các giả định về dữ liệu, truy vấn được giữ nhất quán.

### 1.1. Phân tích bộ nhớ

Bộ nhớ cần được chia thành các phần:

\[
S_{\mathrm{total}}
=S_{\mathrm{input}}+S_{\mathrm{aux}}+S_{\mathrm{output}}+S_{\mathrm{runtime}}.
\]

Trong đó:

- \(S_{\mathrm{input}}\): dữ liệu đầu vào đang được lưu.
- \(S_{\mathrm{aux}}\): bảng, chỉ mục, bộ nhớ đệm và cấu trúc phụ.
- \(S_{\mathrm{output}}\): kết quả cần giữ lại.
- \(S_{\mathrm{runtime}}\): ngăn xếp lời gọi, đối tượng tạm, bộ cấp phát và phần phụ trợ của môi trường chạy.

Trong phân tích thuật toán, \(O(n)\) bộ nhớ phụ thường không tính vùng chứa đầu vào đã có sẵn, nhưng cần nêu rõ quy ước. Nếu thuật toán tạo một bản sao toàn bộ dữ liệu, bản sao đó là bộ nhớ phụ dù dữ liệu gốc đã tồn tại.

Ngoài tổng bộ nhớ, cần quan tâm **bộ nhớ đỉnh** (peak memory): lượng bộ nhớ lớn nhất được sử dụng đồng thời trong quá trình chạy. Một thuật toán có thể cần vùng nhớ tạm lớn khi xây chỉ mục rồi giải phóng sau đó; mức sử dụng cuối cùng không phản ánh bộ nhớ đỉnh.

## 2. Quét trực tiếp hay tiền xử lý?

Xét bài toán có \(n\) bản ghi và nhiều truy vấn hỏi một khóa có xuất hiện hay không.

**Cách 1 — Quét trực tiếp.** Với mỗi truy vấn, duyệt từ đầu đến cuối cho đến khi tìm thấy khóa hoặc hết dữ liệu. Thời gian xấu nhất mỗi truy vấn là \(O(n)\), bộ nhớ phụ \(O(1)\).

**Cách 2 — Xây chỉ mục.** Duyệt dữ liệu một lần và tạo bảng băm ánh xạ khóa đến vị trí hoặc danh sách vị trí. Việc xây chỉ mục có thời gian kỳ vọng \(O(n)\), bộ nhớ \(O(n)\). Sau đó, truy vấn thành viên có thời gian kỳ vọng \(O(1)\), với giả định phù hợp về hàm băm và phân bố khóa.

| Thành phần | Quét trực tiếp | Chỉ mục băm |
|---|---:|---:|
| Tiền xử lý | \(O(1)\) | \(O(n)\) kỳ vọng |
| Một truy vấn | \(O(n)\) | \(O(1)\) kỳ vọng |
| \(q\) truy vấn | \(O(qn)\) | \(O(n+q)\) kỳ vọng |
| Bộ nhớ phụ | \(O(1)\) | \(O(n)\) |

Nếu chỉ có một truy vấn, quét trực tiếp có thể đơn giản và đủ nhanh. Nếu có nhiều truy vấn trên cùng dữ liệu, chỉ mục có thể giảm tổng thời gian đáng kể.

### 2.1. Ví dụ về ngưỡng hòa vốn

Giả sử mô hình đơn giản cho chi phí quét là \(L(n)=n\), xây chỉ mục tốn \(P(n)=4n\), và mỗi truy vấn qua chỉ mục tốn \(Q(n)=3\) đơn vị.

Quét trực tiếp có chi phí:

\[
T_{\mathrm{scan}}=qn.
\]

Dùng chỉ mục có chi phí:

\[
T_{\mathrm{index}}=4n+3q.
\]

Chỉ mục có lợi khi:

\[
4n+3q<qn
\]

hay:

\[
q>\frac{4n}{n-3}
\qquad(n>3).
\]

Với \(n\) lớn, ngưỡng này tiến gần 4 truy vấn. Đây chỉ là mô hình minh họa để thấy vai trò của chi phí tiền xử lý và chi phí truy vấn; các hệ số thực tế phải được đo trên môi trường mục tiêu.

## 3. Bảng tổng tiền tố: đổi O(n) mỗi truy vấn thành O(1)

Một ví dụ điển hình của đánh đổi thời gian–không gian là **mảng tổng tiền tố** (prefix sums).

Cho mảng \(A[0\ldots n-1]\). Định nghĩa:

\[
P[0]=0,
\qquad
P[i+1]=P[i]+A[i].
\]

Khi đó, tổng đoạn nửa mở \([l,r)\) là:

\[
\sum_{i=l}^{r-1}A[i]=P[r]-P[l].
\]

### 3.1. Xây bảng tiền tố

~~~text
P = array of length n + 1
P[0] = 0

for i = 0 to n - 1:
    P[i + 1] = P[i] + A[i]
~~~

Mỗi phần tử được đọc và cộng đúng một lần. Thời gian tiền xử lý \(O(n)\), bộ nhớ phụ \(O(n)\).

### 3.2. Trả lời truy vấn

~~~text
RANGE-SUM(P, left, right):
    # Sum A[left .. right - 1]
    return P[right] - P[left]
~~~

Sau khi xây bảng, mỗi truy vấn chỉ cần một phép trừ, tức \(O(1)\) thời gian.

Nếu có \(q\) truy vấn, tổng thời gian là:

\[
O(n+q),
\]

thay vì \(O(qn)\) nếu mỗi truy vấn quét lại đoạn hoặc toàn mảng.

### 3.3. Ví dụ

Cho:

\[
A=[3,1,4,2,5].
\]

Bảng tiền tố là:

\[
P=[0,3,4,8,10,15].
\]

Tổng đoạn chỉ số từ 1 đến 3, tức \(A[1]+A[2]+A[3]\), được tính bằng:

\[
P[4]-P[1]=10-3=7.
\]

Không cần cộng lại ba phần tử cho mỗi truy vấn.

### 3.4. Chứng minh công thức

Theo định nghĩa:

\[
P[r]=A[0]+\cdots+A[r-1]
\]

và:

\[
P[l]=A[0]+\cdots+A[l-1].
\]

Lấy \(P[r]-P[l]\), các phần tử có chỉ số nhỏ hơn \(l\) bị triệt tiêu, chỉ còn:

\[
A[l]+A[l+1]+\cdots+A[r-1].
\]

Do đó, công thức trả về đúng tổng đoạn \([l,r)\).

### 3.5. Giới hạn khi dữ liệu thay đổi

Nếu \(A[k]\) thay đổi, mọi giá trị \(P[i]\) với \(i>k\) đều thay đổi. Cập nhật trực tiếp bảng tiền tố có thể tốn \(O(n)\) trong trường hợp xấu nhất.

Nếu cần cả truy vấn lẫn cập nhật, có thể dùng Fenwick tree hoặc segment tree. Chúng thường cần \(O(n)\) bộ nhớ, hỗ trợ cập nhật điểm và truy vấn tổng đoạn trong \(O(\log n)\). Đây là một đánh đổi khác: tăng chi phí mỗi truy vấn từ \(O(1)\) lên \(O(\log n)\), đổi lại dữ liệu có thể được cập nhật hiệu quả.

## 4. Chỉ mục băm và chỉ mục có thứ tự

### 4.1. Chỉ mục băm

Giả sử mỗi bản ghi có khóa. Ta xây một bảng ánh xạ khóa sang vị trí bản ghi:

~~~text
index = empty hash map

for position = 0 to n - 1:
    key = records[position].key
    append position to index[key]
~~~

Nếu khóa có thể lặp, giá trị của bảng nên là danh sách vị trí, không chỉ một vị trí duy nhất. Nếu bài toán chỉ hỏi có tồn tại hay không, có thể lưu một cờ hoặc một vị trí đại diện.

Với giả định thao tác băm có thời gian kỳ vọng \(O(1)\), xây chỉ mục mất \(O(n)\) kỳ vọng và truy vấn mất \(O(1)\) kỳ vọng. Bộ nhớ phụ là \(O(n)\), cộng chi phí lưu khóa, con trỏ và metadata của bảng.

Không nên biến cận kỳ vọng thành bảo đảm xấu nhất. Va chạm nhiều hoặc một hàm băm không phù hợp có thể làm thao tác chậm hơn. Nếu cần bảo đảm xác định theo thứ tự khóa, cây tìm kiếm cân bằng thường cho truy vấn và cập nhật \(O(\log n)\).

### 4.2. Chỉ mục đã sắp xếp

Một phương án khác là tạo mảng các cặp (khóa, vị trí), sắp xếp theo khóa rồi dùng tìm kiếm nhị phân.

- Xây chỉ mục: \(O(n\log n)\).
- Một truy vấn: \(O(\log n)\).
- Bộ nhớ phụ: \(O(n)\), nếu lưu bản sao các cặp.

Phương án này thường có chi phí tiền xử lý cao hơn bảng băm nhưng có các lợi ích như thứ tự khóa, truy vấn khoảng và hành vi dễ dự đoán hơn trong một số mô hình.

### 4.3. Truy vấn khoảng

Chỉ mục có thứ tự có thể trả lời câu hỏi như “có bao nhiêu khóa nằm trong đoạn \([a,b]\)?” bằng cách tìm vị trí đầu tiên không nhỏ hơn \(a\) và vị trí đầu tiên lớn hơn \(b\). Nếu dùng hai lần tìm kiếm nhị phân, thời gian là \(O(\log n)\), không cần quét mọi bản ghi trong khoảng khi chỉ cần số lượng.

Nếu cần liệt kê tất cả kết quả, thời gian phải cộng số phần tử xuất ra \(k\):

\[
O(\log n+k).
\]

Đây là một ví dụ cho thấy thời gian truy vấn phụ thuộc vào loại đầu ra được yêu cầu, không chỉ vào cấu trúc chỉ mục.

## 5. Mảng đánh địa chỉ trực tiếp và miền khóa

Nếu khóa là số nguyên trong một miền nhỏ \([0,U)\), có thể dùng mảng đánh địa chỉ trực tiếp:

~~~text
present = array of U false values

for each key in input:
    present[key] = true

QUERY(key):
    return present[key]
~~~

- Khởi tạo mảng: \(O(U)\).
- Đánh dấu \(n\) khóa: \(O(n)\).
- Truy vấn: \(O(1)\).
- Bộ nhớ: \(O(U)\).

Phương pháp này rất nhanh và đơn giản khi \(U\) nhỏ. Nhưng nếu có \(n\) khóa phân tán trong một miền rất lớn, \(U\) có thể lớn hơn \(n\) nhiều bậc, gây lãng phí bộ nhớ.

Khi miền khóa thưa, bảng băm thường phù hợp hơn vì bộ nhớ tỷ lệ với số khóa thực sự được lưu, thay vì toàn bộ miền giá trị.

Một cách chọn khác là nén tọa độ: lấy các khóa xuất hiện, sắp xếp và ánh xạ chúng thành các chỉ số từ 0 đến \(d-1\), trong đó \(d\) là số khóa phân biệt. Cách này cần tiền xử lý sắp xếp \(O(n\log n)\) nhưng có thể cho phép dùng mảng hoặc Fenwick tree nhỏ theo \(d\).

## 6. Memoization: lưu kết quả bài toán con

**Memoization** là kỹ thuật lưu kết quả của một lời gọi hoặc trạng thái đã tính. Khi cùng trạng thái xuất hiện lần nữa, thuật toán trả lại kết quả lưu sẵn thay vì tính lại.

### 6.1. Ví dụ Fibonacci

Định nghĩa:

\[
F(0)=0,\quad F(1)=1,\quad
F(n)=F(n-1)+F(n-2).
\]

Cách đệ quy trực tiếp gọi lại nhiều trạng thái giống nhau. Số lời gọi tăng theo hàm mũ, xấp xỉ \(O(\varphi^n)\), với \(\varphi\) là tỷ lệ vàng.

Memoization:

~~~text
memo = empty map

FIB(n):
    if n <= 1:
        return n

    if n in memo:
        return memo[n]

    value = FIB(n - 1) + FIB(n - 2)
    memo[n] = value
    return value
~~~

Mỗi trạng thái từ 0 đến \(n\) được tính tối đa một lần. Thời gian \(O(n)\), bộ nhớ \(O(n)\) cho bảng nhớ và tối đa \(O(n)\) cho ngăn xếp đệ quy.

### 6.2. Lưu toàn bộ hay chỉ giữ trạng thái cần thiết?

Nếu chỉ cần \(F(n)\), có thể dùng hai biến để lưu hai giá trị gần nhất:

~~~text
if n == 0:
    return 0

previous = 0
current = 1

for i = 2 to n:
    next_value = previous + current
    previous = current
    current = next_value

return current
~~~

Cách lặp này vẫn có thời gian \(O(n)\) nhưng chỉ cần \(O(1)\) bộ nhớ phụ. Nó tiết kiệm bộ nhớ vì không cần giữ toàn bộ bảng \(F(0),\ldots,F(n)\).

Tuy nhiên, nếu cần truy vấn lại nhiều giá trị Fibonacci, khôi phục lời giải hoặc sử dụng trạng thái trung gian ở bước sau, lưu bảng có thể hữu ích. Lựa chọn phụ thuộc thông tin nào cần giữ lại.

### 6.3. Quy hoạch động tổng quát

Giả sử có \(M\) trạng thái và mỗi trạng thái có tối đa \(d\) chuyển tiếp. Nếu mỗi trạng thái được tính một lần, thời gian thường là \(O(Md)\), bộ nhớ bảng là \(O(M)\).

Có thể giảm bộ nhớ nếu trạng thái hiện tại chỉ phụ thuộc một số lớp trước. Nhưng không phải bài toán nào cũng cho phép bỏ trạng thái cũ: nếu cần truy vết đường đi, tái tạo tập lựa chọn hoặc trả lời truy vấn về trạng thái cũ, phải lưu thêm thông tin như bảng cha hoặc quyết định.

## 7. Bộ nhớ đệm và tái sử dụng kết quả

Cache lưu kết quả hoặc dữ liệu được truy cập thường xuyên để tránh tính toán hoặc đọc lại từ nguồn chậm.

Ví dụ, một dịch vụ có thể lưu kết quả truy vấn cơ sở dữ liệu trong bộ nhớ. Lần đầu truy vấn cần đọc và xử lý dữ liệu; các lần sau có thể trả kết quả từ cache.

Nếu chi phí tạo kết quả là \(C\), chi phí đọc cache là \(h\), và một kết quả được dùng \(r\) lần, mô hình đơn giản cho thấy:

- Không cache: \(rC\).
- Cache: \(C+(r-1)h\), chưa tính chi phí quản lý và bộ nhớ.

Cache có lợi khi chi phí tiết kiệm lớn hơn chi phí lưu, tra cứu, đồng bộ và làm mới dữ liệu.

### 7.1. Cache có giới hạn

Bộ nhớ thường hữu hạn nên cache cần chính sách loại bỏ, chẳng hạn LRU (loại mục ít được dùng gần đây nhất) hoặc LFU (loại mục có tần suất dùng thấp). Khi cache đầy, một mục cũ có thể bị loại và phải tính hoặc tải lại sau này.

Vì vậy, cache không tự động biến mọi truy vấn thành \(O(1)\). Cần tính cả:

- Tỷ lệ cache hit và cache miss.
- Chi phí tìm mục trong cache.
- Chi phí nạp lại khi miss.
- Chi phí đồng bộ khi nhiều luồng cùng truy cập.
- Chi phí bộ nhớ và metadata.
- Tính đúng đắn khi dữ liệu nguồn thay đổi.

### 7.2. Vô hiệu hóa cache

Nếu dữ liệu gốc thay đổi mà cache vẫn giữ kết quả cũ, chương trình có thể trả lời sai. Cần một cơ chế làm mới hoặc vô hiệu hóa cache, ví dụ:

- Xóa mục liên quan khi dữ liệu thay đổi.
- Gắn phiên bản dữ liệu vào khóa cache.
- Đặt thời hạn hết hiệu lực.
- Dùng thông điệp cập nhật để đồng bộ các bản sao.

Đánh đổi thời gian–không gian luôn phải giữ đúng ngữ nghĩa dữ liệu. Một cache nhanh nhưng trả kết quả lỗi thời không phải là tối ưu hợp lệ nếu yêu cầu tính nhất quán nghiêm ngặt.

## 8. Bảng tra cứu và tiền tính toán

Một số bài toán có thể tiền tính toán kết quả cho mọi trạng thái nhỏ trong một miền hữu hạn, rồi tra cứu trực tiếp.

Ví dụ, nếu cần tính nhiều lần số ước của các số từ 1 đến \(N\), có thể xây bảng bằng cách duyệt các bội:

~~~text
divisor_count = array of N + 1 zeros

for d = 1 to N:
    for multiple = d to N step d:
        divisor_count[multiple] += 1
~~~

Mỗi số \(d\) đóng góp cho các bội của nó. Tổng số lần cập nhật là:

\[
\sum_{d=1}^{N}\left\lfloor\frac{N}{d}\right\rfloor
=O(N\log N).
\]

Sau tiền xử lý, truy vấn số ước của một số \(x\) trong miền chỉ cần đọc bảng, \(O(1)\) thời gian. Bộ nhớ \(O(N)\).

Nếu chỉ có vài truy vấn và \(N\) rất lớn, tính riêng từng số có thể rẻ hơn xây bảng toàn miền. Nếu có nhiều truy vấn hoặc cần kết quả cho hầu hết các giá trị, bảng tiền tính toán có thể tiết kiệm tổng thời gian.

Đây là dạng tổng quát của đánh đổi: trả chi phí trước để có truy vấn nhanh về sau.

## 9. Cấu trúc dữ liệu tiền xử lý cho truy vấn tĩnh

Với dữ liệu không thay đổi, có thể dùng cấu trúc chuyên biệt để tăng tốc truy vấn.

Ví dụ, **Sparse Table** hỗ trợ truy vấn giá trị nhỏ nhất trên đoạn. Bảng lưu kết quả cho các đoạn có độ dài là lũy thừa của 2.

- Tiền xử lý: \(O(n\log n)\) thời gian.
- Bộ nhớ: \(O(n\log n)\).
- Truy vấn min trên đoạn: \(O(1)\), dùng hai đoạn chồng lấn có độ dài là lũy thừa lớn nhất của 2 không vượt độ dài truy vấn.

Cách trả lời \(O(1)\) dựa vào phép min có tính lũy đẳng:

\[
\min(x,x)=x.
\]

Hai đoạn chồng lấn có thể cùng chứa một phần tử; việc tính min hai lần không làm thay đổi kết quả. Kỹ thuật này không áp dụng nguyên xi cho mọi phép toán, chẳng hạn tổng, vì phần giao sẽ bị đếm hai lần.

Sparse Table phù hợp khi dữ liệu tĩnh và có rất nhiều truy vấn. Nếu cần cập nhật phần tử, phải xây lại bảng hoặc dùng cấu trúc khác như segment tree.

## 10. Phân tích ngưỡng hòa vốn theo số truy vấn

Giả sử có hai phương án:

- A: quét trực tiếp, mỗi truy vấn tốn \(L(n)\).
- B: tiền xử lý tốn \(P(n)\), mỗi truy vấn sau đó tốn \(Q(n)\), bộ nhớ phụ \(S(n)\).

Tổng thời gian:

\[
T_A(n,q)=qL(n),
\]

\[
T_B(n,q)=P(n)+qQ(n).
\]

Nếu \(L(n)>Q(n)\), B nhanh hơn khi:

\[
q>\frac{P(n)}{L(n)-Q(n)}.
\]

### 10.1. Ví dụ: sắp xếp trước rồi tìm kiếm nhị phân

Cho mảng chưa sắp xếp và cần thực hiện \(q\) truy vấn tìm khóa.

- Quét tuyến tính mỗi truy vấn: \(O(n)\), tổng \(O(qn)\).
- Sắp xếp một lần: \(O(n\log n)\), mỗi truy vấn nhị phân \(O(\log n)\), tổng \(O(n\log n+q\log n)\).

Bỏ qua hệ số hằng, phương án sắp xếp trước có lợi khi:

\[
n\log n+q\log n<qn.
\]

Chuyển vế:

\[
q(n-\log n)>n\log n.
\]

Với \(n>\log n\), ngưỡng là:

\[
q>\frac{n\log n}{n-\log n}.
\]

Khi \(n\) lớn, ngưỡng xấp xỉ \(\log n\). Điều này cho thấy nếu có đủ nhiều truy vấn trên cùng tập dữ liệu, tiền xử lý sắp xếp có thể đáng giá.

Phân tích này giả định mọi truy vấn dùng chung một bản dữ liệu đã sắp xếp. Nếu dữ liệu thay đổi giữa các truy vấn, cần cộng chi phí cập nhật hoặc sắp xếp lại.

### 10.2. Không chỉ có một ngưỡng

Điểm hòa vốn có thể phụ thuộc nhiều tham số:

\[
q,\quad n,\quad \text{tần suất cập nhật},\quad
\text{giới hạn bộ nhớ}.
\]

Một chỉ mục có thể tốt khi \(q\) lớn và dữ liệu tĩnh, nhưng không phù hợp nếu mỗi truy vấn đi kèm nhiều cập nhật. Khi đó, phải so sánh tổng chi phí trong toàn bộ vòng đời dữ liệu, không chỉ chi phí truy vấn.

## 11. Dữ liệu động: chi phí duy trì thông tin phụ

Tiền xử lý chỉ thực sự có lợi nếu thông tin phụ vẫn phản ánh đúng dữ liệu gốc. Khi dữ liệu thay đổi, cần tính chi phí cập nhật.

Gọi:

- \(P(n)\): chi phí xây ban đầu.
- \(Q(n)\): chi phí mỗi truy vấn.
- \(U(n)\): chi phí mỗi cập nhật.
- \(q\): số truy vấn.
- \(u\): số cập nhật.

Tổng chi phí có thể mô hình hóa:

\[
T(n,q,u)=P(n)+qQ(n)+uU(n).
\]

Một chỉ mục có truy vấn nhanh nhưng cập nhật rất đắt có thể không phù hợp với dữ liệu thay đổi thường xuyên.

| Cấu trúc | Truy vấn | Cập nhật | Bộ nhớ phụ |
|---|---:|---:|---:|
| Prefix sums tĩnh | \(O(1)\) | \(O(n)\) nếu cập nhật trực tiếp | \(O(n)\) |
| Fenwick tree | \(O(\log n)\) | \(O(\log n)\) | \(O(n)\) |
| Segment tree | \(O(\log n)\) | \(O(\log n)\) | \(O(n)\) |
| Hash index | \(O(1)\) kỳ vọng | \(O(1)\) kỳ vọng | \(O(n)\) |
| Chỉ mục sắp xếp dạng mảng | \(O(\log n)\) tìm kiếm | Có thể \(O(n)\) khi chèn/xóa | \(O(n)\) |

Bảng là các cận điển hình trong mô hình phù hợp; chi phí thực tế còn phụ thuộc cách cài đặt, loại truy vấn và giả định về khóa.

## 12. Giảm bộ nhớ bằng cách tính lại

Đánh đổi không phải lúc nào cũng là “dùng thêm bộ nhớ để nhanh hơn”. Đôi khi ta chủ động tiết kiệm bộ nhớ bằng cách tính lại thông tin khi cần.

Ví dụ:

- Lưu toàn bộ bảng quy hoạch động để truy vết lời giải.
- Chỉ lưu hai hàng gần nhất nếu chỉ cần giá trị cuối cùng.
- Tạo chỉ mục cho mọi trường dữ liệu hay chỉ cho trường được truy vấn thường xuyên.
- Giữ cache không giới hạn hay đặt dung lượng tối đa.
- Lưu bản sao dữ liệu đã chuẩn hóa hay chuẩn hóa lại mỗi lần sử dụng.

Nếu một thông tin có chi phí tính lại thấp và ít được dùng, không nhất thiết phải lưu nó. Nếu thông tin khó tính và được dùng lặp lại, lưu kết quả có thể tiết kiệm thời gian đáng kể.

### 12.1. Đánh đổi giữa lưu và tính lại

Giả sử một giá trị có chi phí tính lại \(C\), chi phí lưu và đọc lại là \(M\), và được sử dụng \(r\) lần.

- Tính lại mỗi lần: \(rC\).
- Tính một lần rồi lưu: \(C+(r-1)M\), chưa tính chi phí quản lý bộ nhớ.

Lưu có lợi khi:

\[
C+(r-1)M<rC.
\]

Tương đương:

\[
(r-1)(C-M)>0.
\]

Nếu \(C>M\) và \(r>1\), lưu có thể giảm thời gian. Nhưng nếu bộ nhớ khan hiếm hoặc dữ liệu cần được cập nhật, chi phí phụ khác có thể làm lựa chọn thay đổi.

## 13. Bộ nhớ phụ và kiến trúc máy tính

Một cấu trúc dữ liệu có kích thước \(O(n)\) không nhất thiết có thời gian thực tế tỷ lệ thuận đơn giản với số phần tử. Cách bố trí dữ liệu và hệ thống phân cấp bộ nhớ ảnh hưởng lớn đến hiệu năng.

### 13.1. Cache CPU

Mảng liên tục thường có tính cục bộ không gian tốt: khi đọc một phần tử, các phần tử lân cận có thể được nạp vào cache cùng một dòng cache. Bảng băm lớn hoặc cấu trúc con trỏ rải rác có thể gây nhiều cache miss.

Vì vậy, hai chỉ mục có cùng số thao tác tiệm cận có thể có thời gian khác nhau do:

- Số lần truy cập bộ nhớ.
- Mức độ liên tục của địa chỉ.
- Kích thước cấu trúc có vừa cache hay không.
- Số lần cấp phát và giải phóng đối tượng.

### 13.2. RAM và bộ nhớ ngoài

Nếu chỉ mục lớn hơn RAM, hệ thống có thể phải phân trang hoặc đọc ghi đĩa. Một phương án tiết kiệm phép tính CPU nhưng truy cập dữ liệu ngẫu nhiên trên đĩa có thể chậm hơn phương án quét tuần tự.

Trong mô hình I/O, cần đếm số khối đọc/ghi thay vì chỉ đếm phép toán. Một cấu trúc phụ lớn có thể giảm số phép so sánh nhưng tăng số lần truy cập ngẫu nhiên. Do đó, giới hạn bộ nhớ và chi phí I/O phải được xem xét cùng thời gian CPU.

### 13.3. Bộ nhớ đỉnh và cấp phát

Khi xây chỉ mục, chương trình có thể đồng thời giữ dữ liệu gốc, vùng chứa mới và bộ đệm tạm. Bộ nhớ đỉnh có thể lớn hơn đáng kể kích thước chỉ mục cuối cùng.

Nếu dữ liệu lớn, có thể xây chỉ mục theo từng lô, dùng bộ nhớ ánh xạ tệp hoặc ghi cấu trúc trung gian ra đĩa. Các cách này giảm RAM đỉnh nhưng thường tăng I/O và độ phức tạp triển khai.

## 14. Cách chọn thông tin phụ phù hợp

Trước khi thêm bảng hoặc chỉ mục, hãy trả lời:

1. Truy vấn nào đang tốn thời gian?
2. Có thể tiền xử lý thông tin nào để trả lời truy vấn nhanh hơn?
3. Thông tin đó có kích thước \(O(n)\), \(O(n\log n)\) hay phụ thuộc miền khóa \(U\)?
4. Dữ liệu có tĩnh hay thường xuyên cập nhật?
5. Có bao nhiêu truy vấn được thực hiện trước khi dữ liệu bị thay thế?
6. Chi phí xây và cập nhật chỉ mục là bao nhiêu?
7. Giới hạn RAM và bộ nhớ đỉnh là bao nhiêu?
8. Thời gian truy vấn có phải trường hợp xấu nhất hay kỳ vọng?
9. Có thể dùng cấu trúc gọn hơn hoặc tính lại một phần thông tin không?
10. Kết quả có thể bị lỗi thời nếu dữ liệu gốc thay đổi không?

Một phương án tốt cần cân bằng thời gian, bộ nhớ, chi phí cập nhật và yêu cầu đúng đắn. Không có cấu trúc “nhanh nhất” trong mọi tình huống.

## 15. Những sai lầm thường gặp

- **Chỉ so sánh thời gian một truy vấn.** Phải cộng chi phí tiền xử lý và nhân chi phí truy vấn với số lần sử dụng.
- **Bỏ qua bộ nhớ phụ.** Bảng tiền tố, chỉ mục, cache và bảng quy hoạch động đều cần dung lượng.
- **Cho rằng truy vấn hash luôn \(O(1)\) trong mọi trường hợp.** Đây thường là cận kỳ vọng dưới giả định về hàm băm và phân bố khóa.
- **Dùng prefix sums cho dữ liệu thay đổi mà không tính chi phí cập nhật.** Một cập nhật có thể làm thay đổi nhiều phần tử tiền tố.
- **Lưu mọi trạng thái dù không cần dùng lại.** Có thể giảm bộ nhớ bằng cách chỉ giữ các trạng thái cần thiết.
- **Tính lại mọi thứ dù truy vấn lặp nhiều.** Có thể làm tổng thời gian tăng mạnh.
- **Không xử lý khóa trùng.** Chỉ mục cần lưu danh sách vị trí hoặc thông tin đủ để đáp ứng đặc tả.
- **Nhầm miền khóa với số phần tử.** Mảng đánh địa chỉ trực tiếp tốn \(O(U)\) bộ nhớ, không nhất thiết là \(O(n)\).
- **Bỏ qua chi phí vô hiệu hóa cache.** Cache lỗi thời có thể làm kết quả sai.
- **Bỏ qua cache miss và I/O.** Một cấu trúc lớn, truy cập rải rác có thể chậm hơn dự đoán từ số phép toán.
- **Nhầm bộ nhớ cuối cùng với bộ nhớ đỉnh.** Các vùng tạm có thể cùng tồn tại trong lúc xây dựng.
- **Coi tiền xử lý là miễn phí.** Chỉ mục phải được tạo, lưu và duy trì.

## 16. Quy trình phân tích một phương án có tiền xử lý

Có thể dùng trình tự sau:

1. **Mô tả thao tác cần tăng tốc.** Xác định truy vấn và chi phí hiện tại.
2. **Chọn thông tin phụ.** Xác định bảng, chỉ mục, tiền tố, cache hoặc trạng thái cần lưu.
3. **Chứng minh thông tin phụ đủ dùng.** Giải thích vì sao nó giữ đúng dữ liệu cần cho truy vấn.
4. **Tính chi phí xây dựng.** Phân tích thời gian và bộ nhớ tiền xử lý.
5. **Tính chi phí truy vấn.** Bao gồm cận xấu nhất hoặc kỳ vọng và các giả định tương ứng.
6. **Tính chi phí cập nhật.** Nếu dữ liệu động, xác định cách duy trì chỉ mục.
7. **Tính tổng theo số lần sử dụng.** Dùng \(P(n)+qQ(n)+uU(n)\) khi phù hợp.
8. **Tìm ngưỡng hòa vốn.** So sánh với phương án quét hoặc tính lại.
9. **Kiểm tra giới hạn bộ nhớ.** Xét bộ nhớ phụ, bộ nhớ đỉnh, cache và I/O.
10. **Đo thực nghiệm.** Kiểm tra trên kích thước, số truy vấn và tần suất cập nhật đại diện.

## 17. Bài tập tự kiểm tra

1. Một thuật toán quét \(n\) phần tử cho mỗi truy vấn. Nếu có \(q\) truy vấn, tổng thời gian là bao nhiêu?
2. Bảng tổng tiền tố cần bao nhiêu thời gian xây dựng, bộ nhớ và thời gian cho một truy vấn tổng đoạn?
3. Vì sao prefix sums không phù hợp nếu cần cập nhật điểm liên tục mà vẫn muốn truy vấn tổng nhanh?
4. Chỉ mục băm có bảo đảm truy vấn \(O(1)\) trong trường hợp xấu nhất không?
5. Một mảng đánh địa chỉ trực tiếp có miền khóa kích thước \(U\) và chỉ chứa \(n\) khóa. Bộ nhớ phụ phụ thuộc vào \(n\) hay \(U\)?
6. Memoization Fibonacci giảm thời gian từ hàm mũ xuống tuyến tính bằng cách trả giá bộ nhớ nào?
7. Nếu chỉ cần \(F(n)\), vì sao có thể dùng hai biến thay cho toàn bộ bảng?
8. Với \(P(n)=4n\), \(Q(n)=3\), \(L(n)=n\), điều kiện hòa vốn của chỉ mục là gì?
9. Vì sao một cache cần cơ chế vô hiệu hóa khi dữ liệu gốc thay đổi?
10. Khi nào một cấu trúc có bộ nhớ \(O(n\log n)\) có thể không khả thi dù truy vấn rất nhanh?

**Đáp án gợi ý**

1. \(O(qn)\) trong trường hợp mỗi truy vấn quét toàn bộ dữ liệu.
2. Xây dựng \(O(n)\) thời gian, \(O(n)\) bộ nhớ; mỗi truy vấn tổng đoạn \(O(1)\).
3. Vì một cập nhật có thể làm thay đổi nhiều giá trị tiền tố; cập nhật trực tiếp có thể tốn \(O(n)\).
4. Không. \(O(1)\) thường là thời gian kỳ vọng dưới giả định phù hợp; trường hợp xấu nhất có thể chậm hơn.
5. Phụ thuộc vào \(U\), vì phải cấp phát một ô cho mỗi khóa trong miền trực tiếp.
6. Bảng nhớ lưu tối đa \(n+1\) trạng thái, cần \(O(n)\) bộ nhớ; ngăn xếp đệ quy cũng có thể cần \(O(n)\).
7. Vì mỗi giá trị mới chỉ phụ thuộc hai giá trị trước; các giá trị cũ hơn không cần giữ lại nếu chỉ trả một kết quả.
8. \(4n+3q<qn\), tương đương \(q>4n/(n-3)\) khi \(n>3\).
9. Vì nếu dữ liệu gốc thay đổi mà cache không được làm mới, chương trình có thể trả kết quả cũ và sai.
10. Khi giới hạn RAM hoặc bộ nhớ đỉnh thấp hơn lượng cần thiết, hoặc chi phí cache miss và I/O làm phương án không đáp ứng yêu cầu vận hành.

## 18. Ghi nhớ

Tiền xử lý và lưu thông tin phụ giúp giảm thời gian truy vấn bằng cách chuyển công việc sang giai đoạn chuẩn bị và dành thêm bộ nhớ. Tổng chi phí cần tính cả xây dựng, truy vấn và cập nhật; bộ nhớ cần tính cả cấu trúc phụ và bộ nhớ đỉnh. Prefix sums, chỉ mục băm, chỉ mục sắp xếp, memoization, cache và bảng tiền tính toán là những ví dụ khác nhau của cùng một nguyên tắc.

Hãy chọn phương án theo số lần truy vấn, tần suất cập nhật, kích thước miền khóa, giới hạn RAM và đặc tính I/O. Một quyết định đúng phải chứng minh thông tin phụ giữ đủ dữ liệu cần thiết, nêu rõ giả định về cận kỳ vọng hay xấu nhất, và tính cả chi phí duy trì khi dữ liệu thay đổi.
