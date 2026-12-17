# Tìm palindrome bằng thuật toán Manacher

Manacher tính bán kính palindrome lớn nhất tại mọi tâm của một chuỗi trong O(n) thời gian. Từ các bán kính ấy, có thể tìm đoạn palindrome dài nhất, đếm số lần xuất hiện palindrome và trả lời một đoạn có đối xứng hay không mà không so lại từng ký tự.

Trong lập trình thi đấu, ưu điểm này quan trọng khi n lên tới hàng trăm nghìn hoặc hàng triệu. Cách mở rộng độc lập từ mỗi tâm có thể đúng nhưng mất O(n²) trên chuỗi lặp; Manacher giữ lại phần đối xứng đã biết để tránh so sánh lại.

Bài học dùng chỉ số bắt đầu từ 0, các đoạn [L, R] **bao gồm cả hai đầu**, và hai mảng riêng cho tâm lẻ, tâm chẵn. Không cần chèn ký tự phân cách trong cài đặt chính.

## 1. Hiểu đúng đối tượng cần tìm

### 1.1. Palindrome của một đoạn liên tiếp

Một đoạn s[L..R] là palindrome nếu:

~~~text
s[L + t] = s[R - t]
với mọi t từ 0 đến R - L
~~~

Ví dụ:

~~~text
"a", "aba", "abba", "aaaa"
~~~

đều là palindrome. Trong chuỗi "cabac", cả chuỗi là palindrome; đoạn "aba" ở vị trí 1..3 cũng là palindrome.

Đoạn phải liên tiếp. Bài tìm **dãy con** đối xứng dài nhất cho phép bỏ ký tự là bài toán khác. Chẳng hạn trong "bbbab", dãy con "bbbb" có độ dài 4 nhưng không xuất hiện như một đoạn liên tiếp. Manacher trong bài này không giải bài toán dãy con.

Cũng cần phân biệt:

- **Palindrome dài nhất:** chọn một đoạn có độ dài lớn nhất.
- **Palindrome lớn nhất tại một tâm:** không thể mở rộng thêm quanh chính tâm đó.
- **Các palindrome phân biệt theo nội dung:** chẳng hạn nhiều đoạn "a" có cùng nội dung.
- **Các lần xuất hiện palindrome theo vị trí:** mỗi cặp chỉ số [L, R] là một lần xuất hiện.

Hai mảng bán kính biểu diễn gọn các lần xuất hiện theo vị trí. Không được cộng bán kính rồi gọi đó là số chuỗi palindrome phân biệt.

### 1.2. Hai loại tâm

Mọi đoạn đối xứng không rỗng thuộc đúng một trong hai loại:

~~~text
Độ dài lẻ:
    a b a
      ^
    tâm là một ký tự

Độ dài chẵn:
    a b | b a
        ^
    tâm là một khe giữa hai ký tự
~~~

Có n tâm lẻ. Trong mảng tâm chẵn của bài này, chỉ số i biểu diễn khe **ngay trước ký tự s[i]**, giữa s[i − 1] và s[i]. Khe trước s[0] có bán kính 0. Khe sau ký tự cuối cũng chỉ có bán kính 0 nên không cần lưu.

Hai loại tâm cần công thức khác nhau. Cố dùng tâm ký tự cho mọi palindrome sẽ bỏ lỡ những đoạn như "abba".

## 2. Vì sao cách mở rộng từ từng tâm có thể chậm?

Với tâm lẻ i, bắt đầu từ s[i], rồi lần lượt so:

~~~text
s[i - 1] với s[i + 1]
s[i - 2] với s[i + 2]
...
~~~

Với tâm chẵn trước i, bắt đầu so:

~~~text
s[i - 1] với s[i]
s[i - 2] với s[i + 1]
...
~~~

Dừng khi có một cặp khác nhau hoặc vượt biên. Cách này dễ cài đặt, dùng làm lời giải cho n nhỏ hoặc bộ đối chiếu, nhưng ở chuỗi toàn cùng ký tự, nhiều tâm phải mở rộng rất xa:

~~~text
aaaaaaaaaa...
~~~

Tổng công có bậc n². Đây không chỉ là nhược điểm của một ví dụ hiếm: chuỗi lặp là ca kiểm thử đơn giản mà hệ thống chấm có thể dùng.

Bảng định hướng:

| Cách làm | Thời gian | Bộ nhớ phụ điển hình | Khi phù hợp |
|---|---:|---:|---|
| Liệt kê mọi đoạn rồi so trực tiếp | O(n³) | O(1) nếu không sao chép đoạn | Chỉ làm đối chiếu rất nhỏ |
| Quy hoạch động trên mọi đoạn | O(n²) | O(n²) với bảng đầy đủ | Cần tính chất theo mọi đoạn ở n nhỏ |
| Mở rộng độc lập từng tâm | O(n²) xấu nhất | O(1) nếu chỉ lấy đáp án | Dễ triển khai, n vừa nhỏ |
| Manacher | O(n) | O(n) | Cần bán kính mọi tâm hoặc longest palindrome với n lớn |

Không dùng substr để tạo từng đoạn rồi kiểm tra, vì mỗi lần sao chép còn tạo chi phí theo độ dài. Trong C++, substr tạo một chuỗi con và có chi phí tuyến tính theo số ký tự lấy. [cppreference — basic_string::substr](https://en.cppreference.com/cpp/string/basic_string/substr).

## 3. Định nghĩa chính xác hai mảng bán kính

### 3.1. Mảng odd

odd[i] là số ký tự tính từ tâm i tới biên phải của palindrome lẻ lớn nhất, **kể cả ký tự tâm**.

Nếu odd[i] = k, đoạn lớn nhất là:

~~~text
L = i - k + 1
R = i + k - 1
độ dài = 2k - 1
~~~

Do một ký tự luôn đối xứng:

~~~text
odd[i] >= 1
~~~

Ví dụ với "abacaba":

~~~text
i:       0 1 2 3 4 5 6
s[i]:    a b a c a b a
odd[i]:  1 2 1 4 1 2 1
~~~

Tại i = 3, k = 4, đoạn là [0, 6], dài 7. Tại i = 1, k = 2, đoạn là [0, 2], dài 3.

odd[i] không phải độ dài của palindrome. Với "aba", bán kính ở tâm là 2, còn độ dài là 3.

### 3.2. Mảng even

even[i] là số ký tự ở **mỗi nửa** của palindrome chẵn lớn nhất có tâm tại khe trước i.

Nếu even[i] = k, đoạn lớn nhất là:

~~~text
L = i - k
R = i + k - 1
độ dài = 2k
~~~

Có thể k = 0, nghĩa là không có palindrome chẵn không rỗng ở khe ấy. Khi đó công thức [i, i − 1] chỉ biểu diễn đoạn rỗng, không phải đoạn hợp lệ để truy cập ký tự.

Ví dụ với "abba":

~~~text
i:        0 1 2 3
s[i]:     a b b a
even[i]:  0 0 2 0
~~~

Tại i = 2, tâm nằm giữa hai ký tự b. Bán kính 2 cho đoạn [0, 3], dài 4.

Bảng công thức nên giữ cạnh phần cài đặt:

| Đại lượng | Tâm lẻ i | Tâm chẵn trước i |
|---|---|---|
| Bán kính tối thiểu | 1 | 0 |
| Biên trái với bán kính k | i − k + 1 | i − k |
| Biên phải với bán kính k | i + k − 1 | i + k − 1 |
| Độ dài | 2k − 1 | 2k |
| Cặp tiếp theo cần so | s[i − k], s[i + k] | s[i − k − 1], s[i + k] |

Một số tài liệu dùng bán kính không kể tâm, biên mở hoặc tâm chẵn tại khe sau i. Đều có thể đúng, nhưng không được trộn công thức của hai quy ước. Cách lưu số palindrome mỗi tâm và xử lý riêng hai parity cũng được mô tả trong [CP-Algorithms — Manacher](https://cp-algorithms.com/string/manacher.html).

### 3.3. Vì sao chỉ cần một số tại mỗi tâm?

Nếu có palindrome lẻ bán kính k tại i, thì bỏ hai đầu cho các palindrome bán kính:

~~~text
k - 1, k - 2, ..., 1
~~~

Tương tự, tâm chẵn bán kính k biểu diễn các palindrome chẵn có bán kính 1..k.

Ví dụ tâm giữa "abacaba" biểu diễn đồng thời:

~~~text
"c"
"aca"
"bacab"
"abacaba"
~~~

Như vậy, tối đa 2n số nguyên đã biểu diễn thông tin của một tập có thể có Θ(n²) lần xuất hiện. Tính tuyến tính là cho việc tính **biểu diễn gọn**, không phải in ra toàn bộ các đoạn.

## 4. Ý tưởng tái sử dụng một palindrome đã biết

Xét trước tâm lẻ. Duyệt i từ trái sang phải và giữ một palindrome [l, r] có biên phải xa nhất trong những tâm đã xử lý.

Điều cần giữ là **biên phải xa nhất**, không phải palindrome dài nhất đã thấy. Một palindrome ngắn hơn nhưng nằm về bên phải vẫn có thể hữu ích cho các tâm tiếp theo.

Trong đoạn [l, r]:

~~~text
s[x] = s[l + r - x]
~~~

Do đó, với tâm mới i nằm trong đoạn, tâm đối xứng của nó là:

~~~text
j = l + r - i
~~~

Các bán kính tại j đã được tính, vì tâm của [l, r] nằm trước i và j nằm bên trái i.

Sơ đồ:

~~~text
l               j       c       i               r
|---------------|-------|-------|---------------|
                        tâm của [l, r]

j + i = l + r
~~~

Bán kính tại j cho biết một vùng quanh i chắc chắn cũng đối xứng, miễn là vùng ấy còn nằm trong [l, r].

Đây là phần tiết kiệm công: không mở rộng lại từ bán kính 1 ở mọi tâm. Chỉ kiểm tra những cặp chưa suy ra được từ đoạn đã biết.

### 4.1. Vì sao không sao chép nguyên odd[j]?

Tính đối xứng của [l, r] chỉ được bảo đảm **bên trong** đoạn đó. Nếu palindrome ở j vượt qua l, ảnh đối xứng của phần vượt ấy nằm sau r; chưa biết ký tự ngoài r có khớp hay không.

Với tâm lẻ i, bán kính lớn nhất không vượt r là:

~~~text
room = r - i + 1
~~~

Vì vậy, bán kính khởi đầu an toàn là:

~~~text
k = min(odd[j], room)
~~~

Công thức này chỉ thiết lập phần đã biết chắc. Sau đó vẫn thử mở rộng bằng so sánh thật.

Bỏ min có thể nhận một đoạn không đối xứng và thậm chí tính ra biên vượt chuỗi. Ngược lại, chỉ dùng room mà không xét odd[j] có thể nhảy qua một cặp đã biết là không khớp.

### 4.2. Ba tình huống của tâm đối xứng

Với i <= r:

| Quan hệ | Điều suy ra |
|---|---|
| odd[j] < room | Palindrome ở j nằm gọn trong [l, r]; bán kính thật ở i bằng odd[j] |
| odd[j] = room | Đối xứng đã biết vừa chạm r; có thể mở rộng tiếp hoặc dừng |
| odd[j] > room | Chỉ sao chép được đến r; phần vượt r cần được xác nhận |

Có thể viết các nhánh tối ưu riêng, nhưng cài đặt gọn chỉ cần min rồi một vòng while mở rộng cho tất cả trường hợp.

Ở trường hợp nhỏ hơn room, phép so cặp tiếp theo sẽ thất bại trong [l, r], vì đó là ảnh đối xứng của cặp đã làm bán kính tại j dừng. Không có một chuỗi so sánh thành công dài bị lặp lại trong vùng đã biết.

## 5. Tính mảng odd từng bước

Ban đầu chưa có đoạn đã biết:

~~~text
l = 0
r = -1
~~~

Với mỗi i:

1. Nếu i > r, lấy k = 1.
2. Nếu i <= r, lấy j = l + r − i và k = min(odd[j], r − i + 1).
3. Trong khi hai chỉ số i − k, i + k hợp lệ và ký tự bằng nhau, tăng k.
4. Gán odd[i] = k.
5. Nếu i + k − 1 > r, cập nhật:

~~~text
l = i - k + 1
r = i + k - 1
~~~

Sau bước 3, đoạn [i − k + 1, i + k − 1] là palindrome lẻ lớn nhất tại i.

### 5.1. Một lượt tính có hiện tượng cắt bán kính

Dùng chuỗi tự xét:

~~~text
s = "babcbaz"

i:     0 1 2 3 4 5 6
s[i]:  b a b c b a z
~~~

Bảng dưới ghi đoạn [l, r] **trước khi xử lý i**:

| i | [l, r] trước | j nếu dùng được | k khởi đầu | odd[i] cuối | [l, r] sau |
|---:|---|---:|---:|---:|---|
| 0 | r = −1 | — | 1 | 1 | [0, 0] |
| 1 | [0, 0] | — | 1 | 2 | [0, 2] |
| 2 | [0, 2] | 0 | 1 | 1 | [0, 2] |
| 3 | [0, 2] | — | 1 | 3 | [1, 5] |
| 4 | [1, 5] | 2 | 1 | 1 | [1, 5] |
| 5 | [1, 5] | 1 | 1 | 1 | [1, 5] |
| 6 | [1, 5] | — | 1 | 1 | [6, 6] |

Tại i = 3, mở rộng qua b–b và a–a, rồi dừng vì s[0] = b khác s[6] = z. Đoạn mới là "abcba" ở [1, 5].

Tại i = 5:

~~~text
j = 1 + 5 - 5 = 1
odd[j] = 2
room = 5 - 5 + 1 = 1
k = min(2, 1) = 1
~~~

Nếu sao chép nguyên 2, sẽ coi đoạn [4, 6] = "baz" là palindrome. Đó là kết luận sai. Phép so thật ở bước tiếp theo thấy b khác z, nên odd[5] = 1.

Kết quả:

~~~text
odd = [1, 2, 1, 3, 1, 1, 1]
~~~

Palindrome dài nhất là "abcba", bắt đầu tại 1 và dài 5.

### 5.2. Tâm trong đoạn vẫn có thể mở rộng xa hơn r

Với "aaaaa", sau khi xử lý i = 1, có [l, r] = [0, 2].

Ở i = 2:

~~~text
j = 0
odd[j] = 1
room = 1
k khởi đầu = 1
~~~

Đây chỉ là phần chắc chắn đã biết. Sau đó:

~~~text
s[1] = s[3]  => k = 2
s[0] = s[4]  => k = 3
~~~

Đoạn mới là [0, 4]. Nếu chỉ gán theo đối xứng rồi không mở rộng, chương trình sẽ bỏ lỡ palindrome dài 5.

Kết quả đầy đủ cho chuỗi này:

~~~text
odd = [1, 2, 3, 2, 1]
~~~

## 6. Bất biến và tính đúng cho tâm lẻ

Trước khi xử lý i, duy trì hai tính chất:

1. odd[0..i − 1] đã là bán kính lớn nhất đúng.
2. [l, r] là một palindrome từ các tâm đã xử lý có biên phải xa nhất; ban đầu chưa có đoạn và r = −1.

Nếu i > r, một ký tự tại i là điểm bắt đầu đúng. Vòng mở rộng kiểm tra tuần tự từng cặp cho tới cặp không khớp hoặc biên chuỗi, nên thu được bán kính lớn nhất.

Nếu i <= r, đối xứng trong [l, r] bảo đảm bán kính min(odd[j], r − i + 1) hợp lệ. Không có ký tự nào trong phần được khởi tạo bị bỏ qua mà chưa có căn cứ.

Từ một bán kính hợp lệ, vòng while chỉ tăng khi cặp ngoài cùng mới khớp. Mỗi lần tăng giữ đoạn là palindrome. Khi dừng, không thể mở rộng thêm một lớp, nên bán kính cuối là lớn nhất tại i.

Cuối cùng, nếu biên phải mới vượt r thì thay [l, r]; nếu không thì giữ nguyên. Vì vậy, bất biến vẫn đúng cho i + 1. Khi duyệt hết, mảng odd đúng ở mọi tâm.

Lập luận này không giả sử chuỗi có bảng chữ cái nhỏ. Chỉ cần việc so hai phần tử bằng nhau và truy cập chỉ số có chi phí O(1).

## 7. Vì sao tổng thời gian là O(n)?

Thấy vòng for chứa vòng while chưa đủ để kết luận O(n²). Cần xét phần công có thể lặp trên toàn lượt duyệt.

Với một tâm nằm trong [l, r]:

- Nếu bán kính đối xứng nhỏ hơn room, không có lần mở rộng thành công; cặp tiếp theo đã bị quyết định bởi đối xứng.
- Nếu bán kính khởi đầu chạm room, cặp tiếp theo có đầu bên phải là r + 1.
- Mỗi lần mở rộng thành công tiếp tục đi qua một vị trí phải mới.

Với tâm ngoài [l, r], mọi lần mở rộng thành công cũng vươn sang phải của biên r cũ.

Sau khi xử lý tâm, biên phải mới được ghi lại và không bao giờ giảm. Số lần mở rộng thành công trên toàn lượt bị chặn bởi O(n), vì biên phải không thể vượt n − 1.

Mỗi tâm còn có tối đa một lần so ký tự thất bại làm while dừng, hoặc dừng do điều kiện biên. Phần khởi tạo và cập nhật mỗi tâm đều O(1). Do đó:

~~~text
Thời gian tính odd: O(n)
Bộ nhớ mảng odd: O(n)
~~~

Không cần khẳng định “mỗi ký tự chỉ được so đúng một lần”; một ký tự có thể tham gia nhiều so sánh. Điều bị chặn tuyến tính là **tổng công mở rộng biên phải và số lần dừng theo tâm**.

Đây là phân tích khấu hao theo một biên đơn điệu. Tư tưởng duy trì palindrome có biên phải xa nhất cùng thông tin tâm đối xứng cũng xuất hiện trong các mô tả hình thức của [Manacher trên mảng](https://www.cslib.io/cslib-frontier/CslibFrontier/Algorithms/Lean/Palindrome/Manacher.html).


## 8. Xử lý tâm chẵn

### 8.1. Suy lại công thức thay vì sửa thử

Với tâm chẵn trước i, bán kính k biểu diễn:

~~~text
[i - k, i + k - 1]
~~~

Cặp tiếp theo cần so là:

~~~text
s[i - k - 1] và s[i + k]
~~~

Nếu chưa biết gì, bắt đầu k = 0, vì ngay cả hai ký tự kề khe cũng có thể khác nhau.

Lượt chẵn duy trì riêng một palindrome chẵn [l, r] có biên phải xa nhất. Tâm khe của nó là:

~~~text
c = (l + r + 1) / 2
~~~

Tâm khe đối xứng với khe trước i là:

~~~text
j = 2c - i
  = l + r - i + 1
~~~

Đây là nguồn của số +1 trong công thức even. Nó xuất phát từ tâm nằm giữa hai chỉ số, không phải một sửa chữa tùy ý.

Bán kính còn nằm trong biên phải r vẫn là:

~~~text
room = r - i + 1
~~~

Do đó:

~~~text
nếu i > r:
    k = 0
ngược lại:
    k = min(even[l + r - i + 1], r - i + 1)
~~~

Sau khi mở rộng và gán even[i] = k, đoạn mới có:

~~~text
l_mới = i - k
r_mới = i + k - 1
~~~

Trong cài đặt bên dưới, chỉ dùng một palindrome chẵn **không rỗng** để cập nhật [l, r]. Nếu chưa có đoạn như vậy thì r vẫn bằng −1. Điều kiện k > 0 làm ý nghĩa của [l, r] nhất quán mà không ảnh hưởng kết quả.

### 8.2. Ví dụ "aabbaa"

~~~text
i:     0 1 2 3 4 5
s[i]:  a a b b a a
~~~

Bảng lượt chẵn:

| i | [l, r] trước | j nếu dùng được | k khởi đầu | even[i] | [l, r] sau |
|---:|---|---:|---:|---:|---|
| 0 | r = −1 | — | 0 | 0 | r = −1 |
| 1 | r = −1 | — | 0 | 1 | [0, 1] |
| 2 | [0, 1] | — | 0 | 0 | [0, 1] |
| 3 | [0, 1] | — | 0 | 3 | [0, 5] |
| 4 | [0, 5] | 2 | 0 | 0 | [0, 5] |
| 5 | [0, 5] | 1 | 1 | 1 | [0, 5] |

Ở i = 3, tâm nằm giữa hai b:

~~~text
s[2] = s[3] => k = 1
s[1] = s[4] => k = 2
s[0] = s[5] => k = 3
~~~

Không thể mở rộng thêm vì chạm biên chuỗi.

Ở i = 4, tâm đối xứng là khe trước 2. even[2] = 0, nên bắt đầu từ 0 rồi thấy s[3] = b khác s[4] = a. Không được sao chép một giá trị odd ở đây.

Kết quả:

~~~text
odd  = [1, 1, 1, 1, 1, 1]
even = [0, 1, 0, 3, 0, 1]
~~~

Palindrome chẵn lớn nhất là toàn chuỗi, dài 6.

### 8.3. Tính đúng và độ phức tạp

Chứng minh giống lượt lẻ, với đối xứng của các **khe** thay cho ký tự:

- Bán kính khởi tạo hợp lệ trong đoạn đã biết.
- Vòng while chỉ thêm một cặp bằng nhau ở hai đầu.
- Khi không mở rộng được nữa, bán kính đã lớn nhất tại khe ấy.
- Biên phải [l, r] không giảm.
- Các lần mở rộng thành công vươn sang phải của biên cũ; mỗi khe có tối đa một lần so ký tự thất bại.

Vì vậy, lượt even cũng O(n). Chạy cả hai lượt vẫn O(n), dùng hai mảng tổng cộng 2n số nguyên.

Không dùng chung một [l, r] từ lượt odd sang lượt even. Hai lượt đang dựa trên hai loại tâm và hai mảng thông tin khác nhau; phải khởi tạo lại cửa sổ.

## 9. Cài đặt C++17 hoàn chỉnh

### 9.1. Bài toán mẫu và định dạng

Cho một chuỗi s gồm các chữ cái thường a–z:

~~~text
1 <= độ dài s <= 2 000 000
~~~

Hãy tìm một đoạn palindrome dài nhất. Nếu có nhiều đoạn cùng độ dài, chọn đoạn có vị trí bắt đầu nhỏ nhất.

Input:

~~~text
s
~~~

Output:

~~~text
start length
nội_dung_đoạn
~~~

start dùng chỉ số 0. Đây là định dạng mẫu của bài học; khi nộp bài khác, phải đổi phần xuất theo đúng đề.

Hàm tính bán kính cũng xử lý được chuỗi rỗng và hàm tìm đoạn trả về (0, 0) trong trường hợp ấy. Chương trình mẫu đọc bằng toán tử >> và đặc tả input không có chuỗi rỗng.

### 9.2. Mã nguồn

~~~cpp
#include <algorithm>
#include <iostream>
#include <string>
#include <utility>
#include <vector>
using namespace std;

struct PalindromeRadii {
    vector<int> odd;
    vector<int> even;
};

// Tien dieu kien cua bai mau: s.size() <= 2 000 000.
// Moi phan tu s[i] la mot ky tu mot byte cua alphabet dau vao.
PalindromeRadii manacher(const string& s) {
    int n = static_cast<int>(s.size());
    PalindromeRadii result;
    result.odd.assign(n, 0);
    result.even.assign(n, 0);

    int l = 0;
    int r = -1;

    // Palindrome le: [i - k + 1, i + k - 1].
    for (int i = 0; i < n; ++i) {
        int k = 1;
        if (i <= r) {
            int mirror = l + r - i;
            k = min(result.odd[mirror], r - i + 1);
        }

        while (i - k >= 0 &&
               i + k < n &&
               s[i - k] == s[i + k]) {
            ++k;
        }

        result.odd[i] = k;

        if (i + k - 1 > r) {
            l = i - k + 1;
            r = i + k - 1;
        }
    }

    l = 0;
    r = -1;

    // Palindrome chan: [i - k, i + k - 1].
    for (int i = 0; i < n; ++i) {
        int k = 0;
        if (i <= r) {
            int mirror = l + r - i + 1;
            k = min(result.even[mirror], r - i + 1);
        }

        while (i - k - 1 >= 0 &&
               i + k < n &&
               s[i - k - 1] == s[i + k]) {
            ++k;
        }

        result.even[i] = k;

        if (k > 0 && i + k - 1 > r) {
            l = i - k;
            r = i + k - 1;
        }
    }

    return result;
}

pair<int, int> longestSpan(const PalindromeRadii& radii) {
    int n = static_cast<int>(radii.odd.size());
    int bestStart = 0;
    int bestLength = 0;

    auto consider = [&](int start, int length) {
        if (length > bestLength ||
            (length == bestLength && start < bestStart)) {
            bestStart = start;
            bestLength = length;
        }
    };

    for (int i = 0; i < n; ++i) {
        int oddRadius = radii.odd[i];
        consider(i - oddRadius + 1, 2 * oddRadius - 1);

        int evenRadius = radii.even[i];
        if (evenRadius > 0) {
            consider(i - evenRadius, 2 * evenRadius);
        }
    }

    return {bestStart, bestLength};
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    string s;
    if (!(cin >> s)) {
        return 0;
    }

    PalindromeRadii radii = manacher(s);
    auto [start, length] = longestSpan(radii);

    cout << start << ' ' << length << '\n';
    cout << s.substr(start, length) << '\n';
}
~~~

Ví dụ input:

~~~text
babcbaz
~~~

Output:

~~~text
1 5
abcba
~~~

Ví dụ có hai đáp án dài bằng nhau:

~~~text
babad
~~~

Output theo quy tắc chọn vị trí nhỏ nhất:

~~~text
0 3
bab
~~~

Đoạn "aba" ở vị trí 1 cũng dài 3, nhưng nằm sau "bab".

### 9.3. Các quyết định cài đặt đáng chú ý

**Truyền chuỗi bằng tham chiếu const.** Hàm không sao chép s và không thay đổi nội dung input.

**Chỉ số tính toán dùng kiểu có dấu.** Biểu thức i − k − 1 có thể âm để kiểm tra biên. Nếu dùng size_t không dấu, phép trừ có thể vòng thành một số dương rất lớn. Chuyển s.size() sang int chỉ hợp lệ vì đặc tả mẫu giới hạn n đủ nhỏ.

**Kiểm tra biên trước khi đọc ký tự.** Toán tử && trong C++ đánh giá từ trái sang phải và dừng khi điều kiện trước sai. Do đó hai phép truy cập s[...] chỉ diễn ra sau kiểm tra chỉ số.

**Đặt lại l, r giữa hai lượt.** Lượt chẵn không được dùng cửa sổ của lượt lẻ.

**Không tạo chuỗi con trong vòng lặp tâm.** Chỉ lưu start, length rồi lấy substr một lần ở cuối. Việc xuất đáp án dài Θ(n) vẫn phù hợp tổng thời gian O(n).

**Có quy tắc hòa rõ ràng.** Chọn độ dài lớn hơn, hoặc cùng độ dài nhưng start nhỏ hơn. Không dựa vào thứ tự quét hai loại tâm để ngầm quyết định một yêu cầu chưa được mã hóa.

Nếu dùng một miền n lớn hơn rất nhiều, phải xét lại các phép l + r, 2 × radius và phép ép s.size(); không chỉ tăng giới hạn mảng. Với n <= 2 000 000, các biểu thức chỉ số trong bản mẫu nằm trong miền int32 có dấu thông dụng.

## 10. Thu lại một đoạn từ bán kính

Mọi đáp án lớn nhất toàn chuỗi xuất hiện trong một trong các ứng viên lớn nhất theo tâm:

~~~text
Tâm lẻ i:
    start = i - odd[i] + 1
    length = 2 × odd[i] - 1

Tâm chẵn trước i:
    start = i - even[i]
    length = 2 × even[i]
~~~

Chỉ cần xét tối đa 2n ứng viên. Không cần thử lại những bán kính nhỏ hơn ở mỗi tâm: chúng không thể dài hơn ứng viên lớn nhất tại cùng tâm.

Nếu yêu cầu **mọi lần xuất hiện đạt độ dài lớn nhất**, trước hết tìm bestLength rồi quét lại các tâm, lấy ứng viên có độ dài đúng bằng bestLength. Một đoạn có duy nhất một tâm, nên việc lấy theo tâm không tạo trùng cùng một cặp chỉ số.

Nếu đề cho phép in bất kỳ nghiệm nào, một quy tắc hòa như chọn sớm nhất vẫn hợp lệ. Nếu đề yêu cầu palindrome nhỏ nhất theo thứ tự từ điển trong số các nghiệm dài nhất, điều kiện start nhỏ nhất không giải quyết yêu cầu đó. Phải có cách so nội dung ứng viên với chi phí đã được phân tích.

## 11. Đếm số lần xuất hiện palindrome

Một tâm lẻ i có đúng odd[i] palindrome không rỗng:

~~~text
bán kính 1, 2, ..., odd[i]
~~~

Một tâm chẵn trước i có đúng even[i] palindrome không rỗng. Mỗi đoạn thuộc duy nhất một loại tâm và một bán kính, nên:

~~~text
số lần xuất hiện = Σ odd[i] + Σ even[i]
~~~

Hàm bổ sung:

~~~cpp
#include <cstdint>

int64_t countOccurrences(const PalindromeRadii& radii) {
    int64_t total = 0;
    for (int radius : radii.odd) {
        total += radius;
    }
    for (int radius : radii.even) {
        total += radius;
    }
    return total;
}
~~~

Với "aabbaa":

~~~text
Σ odd  = 6
Σ even = 5
tổng   = 11
~~~

Sáu đoạn một ký tự, hai đoạn "aa", một đoạn "bb", một đoạn "abba" và một đoạn "aabbaa" tạo thành 11 lần xuất hiện. Hai đoạn "aa" có nội dung giống nhau nhưng được đếm riêng theo vị trí.

Với n ký tự đều giống nhau, mọi đoạn không rỗng đều đối xứng:

~~~text
số lần xuất hiện = n(n + 1) / 2
~~~

Khi n = 1 000 000, đáp án là 500 000 500 000. Biến đếm int32 có thể tràn dù từng bán kính vẫn vừa int32. Dùng int64 cho tổng; nếu tính công thức trực tiếp, mở rộng kiểu trước phép nhân.

Với chuỗi rỗng, hai tổng rỗng bằng 0.

## 12. Trả lời một đoạn có đối xứng trong O(1)

Sau khi có hai mảng, không cần so lại s[L] với s[R], rồi đi vào trong.

Với đoạn không rỗng [L, R], đặt:

~~~text
length = R - L + 1
~~~

Nếu length lẻ:

~~~text
center = L + length / 2
needed = length / 2 + 1

đối xứng <=> odd[center] >= needed
~~~

Nếu length chẵn:

~~~text
center = L + length / 2
needed = length / 2

đối xứng <=> even[center] >= needed
~~~

center ở trường hợp chẵn là chỉ số ký tự bên phải khe giữa.

Hàm dưới coi những chỉ số không mô tả một đoạn không rỗng hợp lệ là false:

~~~cpp
bool isPalindrome(
    const PalindromeRadii& radii,
    int L,
    int R
) {
    int n = static_cast<int>(radii.odd.size());
    if (L < 0 || R >= n || L > R) {
        return false;
    }

    int length = R - L + 1;
    int center = L + length / 2;

    if (length % 2 == 1) {
        return radii.odd[center] >= length / 2 + 1;
    }
    return radii.even[center] >= length / 2;
}
~~~

Ví dụ "aabbaa":

~~~text
[1, 4] = "abba"
length = 4, center = 3, needed = 2
even[3] = 3 >= 2 => true

[0, 3] = "aabb"
length = 4, center = 2, needed = 2
even[2] = 0 < 2 => false
~~~

Với q truy vấn trên một chuỗi tĩnh, tổng thời gian tính bán kính và trả lời là O(n + q). Không cần bảng bool n × n.

Các bán kính không tự cập nhật khi sửa s[i]. Một thay đổi có thể ảnh hưởng nhiều tâm, nên dùng lại mảng cũ sẽ trả lời sai. Nếu đề có cập nhật, cần phương án dữ liệu động phù hợp hoặc tính lại khi giới hạn cho phép.

## 13. Biến đổi chuỗi để chỉ xử lý một loại tâm

Một cách khác là chèn phần tử phân cách vào trước, giữa và sau các ký tự:

~~~text
abba -> #a#b#b#a#
~~~

Lúc đó palindrome lẻ và chẵn của chuỗi gốc đều tương ứng palindrome lẻ của chuỗi biến đổi.

Để nói rõ cách ánh xạ, giả sử:

- Chuỗi gốc có độ dài n.
- Dãy biến đổi T có độ dài 2n + 1.
- Ký tự gốc s[i] nằm ở T[2i + 1].
- Các vị trí chẵn là phần tử phân cách.
- q[c] là bán kính lẻ **kể cả tâm**, cùng định nghĩa với odd, trên T.
- Các phép mở rộng vẫn kiểm tra biên.

Khi đó ứng viên ở tâm c cho chuỗi gốc có:

~~~text
length = q[c] - 1
start = (c - length) / 2
~~~

Ví dụ "abba" biến thành dãy 9 phần tử, tâm c = 4 có q[c] = 5:

~~~text
length = 4
start = (4 - 4) / 2 = 0
~~~

Các công thức trên không áp dụng nguyên xi cho một mảng p đếm số bước mở rộng **không kể tâm**, hoặc cho chuỗi đã thêm hai sentinel ngoài cùng. Trước khi dùng công thức từ một cài đặt khác, phải kiểm tra định nghĩa bán kính, vị trí ký tự gốc và chỉ số bắt đầu.

Có thể dùng vector<int> với mã ký tự không âm và phần tử phân cách −1 để phần tử phụ chắc chắn khác dữ liệu gốc. Nếu dùng sentinel để loại bỏ kiểm tra biên, hai sentinel phải được thiết kế để không tạo khớp giả với dữ liệu hoặc với nhau; cách kiểm tra biên tường minh dễ kiểm soát hơn cho bài học này.

Biến đổi không cải thiện bậc thời gian: vẫn O(n). Nó tăng độ dài dãy gần gấp đôi và thêm bước ánh xạ. Hai mảng odd, even trực tiếp tránh phần biến đổi nhưng cần hai bộ công thức. Chọn một cách rồi giữ nhất quán, không trộn bán kính của cách này với công thức của cách kia.


## 14. Một số cách khai thác thêm hai mảng

### 14.1. Đếm palindrome theo từng độ dài

Nếu cần số lần xuất hiện có độ dài đúng bằng x, có thể quét mọi tâm và kiểm tra bán kính đủ lớn hay không. Làm vậy cho mọi x riêng biệt sẽ mất O(n²).

Để tính phân bố mọi độ dài trong O(n), dùng tần suất bán kính:

~~~text
freqOdd[k] = số tâm i có odd[i] = k
freqEven[k] = số khe i có even[i] = k
~~~

Sau đó tính tổng hậu tố:

~~~text
atLeastOdd[t] = Σ freqOdd[k] với k >= t
atLeastEven[t] = Σ freqEven[k] với k >= t
~~~

Một tâm có odd[i] >= t tạo đúng một palindrome dài 2t − 1. Một khe có even[i] >= t tạo đúng một palindrome dài 2t. Vì vậy:

~~~text
số đoạn dài 2t - 1 = atLeastOdd[t]
số đoạn dài 2t     = atLeastEven[t]
~~~

Chỉ xét các độ dài không vượt n. Phần freqEven[0] không tạo palindrome không rỗng.

Ví dụ "aaaa":

~~~text
độ dài:         1 2 3 4
số lần xuất hiện: 4 3 2 1
~~~

Tổng phân bố là 10, khớp tổng bán kính. Không cần liệt kê nội dung từng đoạn.

### 14.2. Đếm các đoạn dài ít nhất K

Với K >= 1, số bán kính lẻ tại một tâm thỏa:

~~~text
2t - 1 >= K
t >= ceil((K + 1) / 2)
~~~

Số bán kính chẵn thỏa:

~~~text
2t >= K
t >= ceil(K / 2)
~~~

Do đó, nếu đặt needOdd và needEven theo hai ngưỡng trên:

~~~text
đóng góp lẻ tại i  = max(0, odd[i] - needOdd + 1)
đóng góp chẵn tại i = max(0, even[i] - needEven + 1)
~~~

Cộng bằng kiểu int64. Đây là đếm theo vị trí, vẫn không phải số nội dung phân biệt.

Với "aaaa" và K = 3:

~~~text
needOdd = 2
needEven = 2
~~~

Có hai đoạn "aaa" và một đoạn "aaaa", tổng 3.

Nếu K rất lớn hoặc do input cung cấp ở kiểu rộng, tính ngưỡng bằng kiểu đủ rộng; không để phép K + 1 hoặc K + 2 tràn chỉ vì công thức chia nguyên thuận tiện.

### 14.3. Palindrome tiền tố và hậu tố

Một palindrome là tiền tố khi biên trái bằng 0; là hậu tố khi biên phải bằng n − 1.

Quét các đoạn lớn nhất theo tâm, lấy những đoạn chạm biên cần tìm. Với một tâm cố định, nếu đoạn lớn nhất chưa chạm biên trái thì mọi đoạn nhỏ hơn cũng không chạm được; nếu đã chạm thì đó là ứng viên tiền tố tại tâm ấy. Lập luận tương tự cho hậu tố.

Ví dụ "aacecaaa" có tiền tố palindrome dài nhất là "aacecaa", dài 7. Thông tin này có thể dùng trong bài thêm ít ký tự vào đầu để tạo palindrome: với s = P + T và P đối xứng, chuỗi reverse(T) + P + T cũng đối xứng.

Tuy nhiên, nếu một bài chỉ yêu cầu một tiền tố palindrome, có thể có cách dùng hàm tiền tố hoặc Z phù hợp hơn với phần còn lại của lời giải. Chọn thuật toán theo dữ liệu cần dùng, không mặc định mọi bài có chữ palindrome đều phải dùng Manacher.

## 15. Phạm vi áp dụng và các giới hạn thực tế

### 15.1. Chuỗi tĩnh và so sánh chính xác

Manacher dùng so sánh trực tiếp giữa các ký tự, nên kết quả không có xác suất va chạm như khi dùng hash không kèm kiểm chứng. Các ứng dụng trực tiếp gồm:

- Một đoạn palindrome dài nhất.
- Bán kính lớn nhất ở mọi tâm.
- Đếm các lần xuất hiện.
- Truy vấn một đoạn trên chuỗi cố định.
- Phân bố độ dài và tìm các palindrome chạm biên.

Bản cài đặt này không phải cấu trúc hỗ trợ cập nhật nhanh. Thêm, xóa hoặc sửa ký tự rồi tiếp tục dùng nguyên các bán kính cũ là không đúng.

Nếu cần số palindrome **phân biệt** trong quá trình thêm ký tự, cây palindrome, thường gọi là eertree, là một hướng nghiên cứu khác. Không thể suy số phân biệt chỉ từ việc cộng tất cả bán kính.

### 15.2. Không thay bài toán bằng một phép so với chuỗi đảo thiếu ràng buộc

Nếu s[L..R] là palindrome, nó bằng ảnh đảo của chính đoạn đó. Nhưng một đoạn xuất hiện ở cả s và reverse(s) chưa chắc là palindrome: hai lần xuất hiện có thể thuộc các vị trí không tương ứng.

Ví dụ "abacdfgdcaba" và chuỗi đảo của nó đều chứa "abacd", nhưng "abacd" không đối xứng. Vì vậy, tìm đoạn chung với chuỗi đảo mà không kiểm tra quan hệ vị trí không trực tiếp giải đúng bài longest palindromic substring.

Manacher làm việc ngay trên tâm và hai đầu của **cùng một đoạn**, nên điều kiện vị trí được bảo toàn.

### 15.3. Đơn vị ký tự phải khớp đặc tả

Với input a–z, std::string có thể được xem là dãy byte, mỗi byte là một ký tự của đề. Bản mẫu dùng giả định đó.

Nếu đề định nghĩa phần tử là mã Unicode thay vì byte UTF-8, cần giải mã thành một dãy phần tử phù hợp rồi chạy cùng ý tưởng trên dãy ấy. Vị trí theo byte và vị trí theo mã ký tự không giống nhau. Nếu còn cần xuất lại đoạn gốc, phải giữ ánh xạ vị trí.

Định nghĩa đối xứng cũng phải nói rõ có phân biệt hoa/thường, dấu câu hay khoảng trắng không. Không tự lọc hay chuyển chữ nếu đề không yêu cầu. Bản mẫu so đúng các phần tử đã đọc.

### 15.4. Ngân sách bộ nhớ và xuất dữ liệu

Nếu int có 4 byte, hai mảng bán kính cần:

~~~text
2n × 4 = 8n byte
~~~

Cộng khoảng n byte nội dung chuỗi, mốc dữ liệu chính là khoảng 9n byte, chưa tính capacity, ký tự kết thúc, đối tượng vector/string và phần phụ.

Với n = 2 000 000, khoảng 18 triệu byte dữ liệu chính, xấp xỉ 17,17 MiB. Đây là ước lượng theo biểu diễn, không phải bộ nhớ tiến trình đã đo.

Nếu chỉ cần một đáp án dài nhất hoặc một tổng đếm, có thể xử lý xong đóng góp lượt lẻ rồi tái sử dụng vùng bán kính cho lượt chẵn. Nếu còn cần truy vấn cả hai parity sau đó, phải giữ thông tin tương ứng. Độ phức tạp vẫn O(n), nhưng hằng số bộ nhớ khác.

Manacher không thể in Θ(n²) đoạn trong O(n) thời gian. Nếu đề yêu cầu liệt kê mọi [L, R], tổng thời gian tối thiểu còn phụ thuộc số kết quả; nếu in cả nội dung từng đoạn, lượng ký tự xuất còn lớn hơn số đoạn.

## 16. Thiết kế ca kiểm thử có chủ đích

Các bảng dưới là kết quả kỳ vọng để người học tự đối chiếu. Đây không phải báo cáo đã chạy chương trình.

### 16.1. Bộ ca nhỏ

Trong cột đáp án, dùng (start, length) theo quy tắc lấy vị trí bắt đầu nhỏ nhất.

| Chuỗi | odd | even | Đáp án | Tổng số lần xuất hiện |
|---|---|---|---|---:|
| Chuỗi rỗng | [] | [] | (0, 0) | 0 |
| "a" | [1] | [0] | (0, 1) | 1 |
| "ab" | [1, 1] | [0, 0] | (0, 1) | 2 |
| "aa" | [1, 1] | [0, 1] | (0, 2) | 3 |
| "aba" | [1, 2, 1] | [0, 0, 0] | (0, 3) | 4 |
| "abba" | [1, 1, 1, 1] | [0, 0, 2, 0] | (0, 4) | 6 |
| "aaaa" | [1, 2, 2, 1] | [0, 1, 2, 1] | (0, 4) | 10 |
| "babad" | [1, 2, 2, 1, 1] | [0, 0, 0, 0, 0] | (0, 3) | 7 |
| "babcbaz" | [1, 2, 1, 3, 1, 1, 1] | Toàn 0 | (1, 5) | 10 |

Ca rỗng dùng để gọi trực tiếp các hàm hỗ trợ, vì main của bài mẫu đọc một token không rỗng.

Mỗi nhóm nhắm một lỗi khác nhau:

- "a", "ab": biên đầu/cuối và bán kính nhỏ nhất.
- "aa", "abba": có thật sự xử lý tâm chẵn không.
- "aaaa": tái sử dụng và mở rộng qua biên đã biết.
- "babad": quy tắc hòa.
- "babcbaz": phải cắt bán kính theo room.

### 16.2. Các họ ca lớn

**Toàn ký tự giống nhau.**

~~~text
s = a^n
odd[i] = min(i + 1, n - i)
even[i] = min(i, n - i)
tổng số đoạn = n(n + 1) / 2
~~~

Đây là ca làm cách mở rộng độc lập mất O(n²). Đồng thời kiểm tra việc dùng int64 cho tổng.

**Chuỗi luân phiên.**

~~~text
abababab...
~~~

Không có palindrome chẵn không rỗng vì hai ký tự kề nhau luôn khác. Nhiều palindrome lẻ vẫn rất dài. Ca này giúp phát hiện việc vô tình suy rằng “ít cặp bằng nhau kề nhau thì không có palindrome dài”.

**Palindrome chẵn lớn ở giữa hoặc sát biên.**

~~~text
xabcddcbay
abcddcba
~~~

Kiểm tra tâm khe, độ dài 2k và công thức start. Các ký tự bao ngoài được chọn để thấy rõ đoạn cần lấy.

**Đỉnh bán kính hẹp nhưng cao.**

~~~text
abacaba
~~~

Bán kính không nhất thiết tăng/giảm từng đơn vị giữa các tâm. Không được tối ưu bằng giả định các bán kính “mượt”; tại tâm c có thể rất lớn, còn tâm sát nó chỉ có bán kính 1.

Khi đánh giá hiệu năng, đo thời gian tính bán kính riêng với thời gian in kết quả. Không in mọi palindrome để đo tốc độ lõi thuật toán trên chuỗi toàn a.

## 17. Xây một bộ đối chiếu độc lập cho n nhỏ

Một oracle đơn giản là liệt kê các đoạn và kiểm tra bằng hai con trỏ:

~~~text
naivePalindrome(L, R):
    trong khi L < R:
        nếu s[L] != s[R]:
            trả về false
        L tăng 1
        R giảm 1
    trả về true
~~~

Sau đó:

~~~text
expectedOdd[0..n-1] = 0
expectedEven[0..n-1] = 0
expectedCount = 0
expectedBest = (0, 0)

với L từ 0 đến n-1:
    với R từ L đến n-1:
        nếu naivePalindrome(L, R):
            tăng expectedCount
            length = R - L + 1
            center = L + length / 2

            nếu length lẻ:
                expectedOdd[center] =
                    max(expectedOdd[center], length / 2 + 1)
            ngược lại:
                expectedEven[center] =
                    max(expectedEven[center], length / 2)

            cập nhật expectedBest theo độ dài, rồi start nhỏ nhất
~~~

Oracle có thời gian O(n³), nên chỉ dùng cho chuỗi ngắn, chẳng hạn n <= 40 ở một bộ thử ban đầu. Nó xác định palindrome trực tiếp theo từng đoạn, không sử dụng cửa sổ đối xứng của Manacher.

Khi tự viết bộ kiểm thử, so:

1. Toàn bộ mảng odd.
2. Toàn bộ mảng even.
3. Cặp start, length.
4. Tổng số lần xuất hiện.
5. Kết quả isPalindrome cho mọi đoạn không rỗng.

Chỉ so độ dài lớn nhất có thể bỏ qua lỗi ở nhiều tâm không tạo đáp án cuối. Một mảng bán kính sai còn có thể làm các truy vấn hoặc số đếm sai dù longest palindrome vẫn đúng.

Có thể sinh mọi chuỗi rất ngắn trên bảng chữ cái {a, b}, rồi thêm chuỗi ngẫu nhiên với nhiều mức độ lặp. Khi có ca thất bại, giữ chuỗi ngắn nhất có thể tái hiện và ghi rõ tâm, giá trị kỳ vọng, giá trị tính được.

Các tính chất hỗ trợ phát hiện lỗi:

- Đảo toàn chuỗi giữ nguyên độ dài palindrome lớn nhất và tổng số lần xuất hiện.
- Đổi tên ký tự bằng một ánh xạ một-một giữ nguyên mọi bán kính.
- Nối thêm một ký tự không thể làm giảm độ dài palindrome lớn nhất hoặc tổng số lần xuất hiện.
- Với n > 0, tổng số lần xuất hiện ít nhất là n và không quá n(n + 1)/2.
- Mọi odd[i] nằm trong [1, min(i + 1, n − i)].
- Mọi even[i] nằm trong [0, min(i, n − i)].

Các cận bán kính là điều kiện cần, chưa đủ: một giá trị nằm trong cận vẫn có thể nhận một đoạn không đối xứng. Vì vậy cần cả oracle hoặc kiểm tra nội dung trên ca nhỏ.

## 18. Chẩn đoán các lỗi thường gặp

| Lỗi | Dấu hiệu | Cách sửa |
|---|---|---|
| Chỉ tính odd | Sai với "aa", "abba" | Thêm lượt even hoặc dùng phép biến đổi nhất quán |
| Coi odd[i] là độ dài | Kết quả thiếu gần một nửa | Dùng 2 × odd[i] − 1 |
| Coi even[i] là vị trí tâm ký tự | Lệch đoạn chẵn | Tâm là khe trước i; start = i − even[i] |
| Bỏ min với room | Có thể nhận palindrome ngoài vùng đã biết | Cắt bán kính trước khi thử mở rộng |
| Chỉ sao chép, không while mở rộng | Bỏ lỡ đoạn vượt r | Mở rộng từ bán kính khởi tạo |
| Dùng mirror chẵn = l + r − i | Có thể khởi tạo một đoạn không đối xứng | Dùng l + r − i + 1 theo quy ước của bài |
| Lưu palindrome dài nhất thay cho biên phải xa nhất | Mất cơ sở tiết kiệm công | Cập nhật theo biên phải mới lớn hơn r |
| Quên reset l, r giữa hai lượt | Dùng thông tin khác parity | Khởi tạo riêng từng lượt |
| Trừ chỉ số bằng size_t | Truy cập chỉ số dương rất lớn | Dùng kiểu có dấu trong tính toán biên |
| Đọc s[...] trước kiểm tra biên | Truy cập ngoài chuỗi | Đặt điều kiện chỉ số trước phép so ký tự |
| Dùng int cho tổng số đoạn | Sai ở chuỗi lặp dài | Dùng int64 và mở rộng kiểu trước phép nhân |
| Lấy substr ở mọi bước mở rộng | Tốn thời gian và cấp phát | Lưu chỉ số, chỉ lấy chuỗi cần xuất |
| Cộng bán kính rồi gọi là số nội dung khác nhau | Sai với "aaaa" | Phân biệt occurrence với distinct palindrome |
| Sửa input nhưng giữ nguyên hai mảng | Truy vấn sau sửa sai | Dùng cách hỗ trợ cập nhật hoặc tính lại |
| Sao chép công thức từ bản có sentinel | Lệch một hoặc hai chỉ số | Suy lại tâm, bán kính, vị trí ký tự gốc |

Một phản ví dụ cho lỗi mirror chẵn là "aabbaa". Sau khi có cửa sổ [0, 5], xử lý i = 4:

~~~text
mirror đúng = 0 + 5 - 4 + 1 = 2
even[2] = 0

mirror sai = 0 + 5 - 4 = 1
even[1] = 1
~~~

Dùng mirror sai có thể khởi tạo k = 1 và mặc nhiên coi đoạn [3, 4] = "ba" là đối xứng. Vòng while tiếp theo không sửa lại phần đã bị giả định sai, vì nó chỉ thử mở rộng. Đó là lý do bán kính khởi tạo phải là một **chặn dưới hợp lệ**, không phải một con số gần đúng.

## 19. Bài tập thực hành

### 19.1. Đề bài

**Bài 1 — Tính bán kính và đếm.**

Với s = "ababa", hãy viết odd, even, tìm đoạn dài nhất và đếm số lần xuất hiện palindrome. Liệt kê riêng các đoạn theo từng độ dài để đối chiếu tổng.

**Bài 2 — Kiểm tra đoạn.**

Với s = "abacaba", trả lời các đoạn:

~~~text
[0, 6]
[1, 5]
[2, 4]
[1, 4]
[0, 2]
~~~

Với mỗi đoạn, ghi loại tâm, chỉ số tâm và bán kính cần thiết. Không kiểm tra bằng cách tạo chuỗi con.

**Bài 3 — Hiểu phép cắt theo biên.**

Ở chuỗi "babcbaz", sau khi xử lý tâm 3 có [l, r] = [1, 5]. Tính các đại lượng ở i = 5 và giải thích cụ thể vì sao k = odd[mirror] sẽ sai.

**Bài 4 — Chuỗi lặp và kiểu số.**

Cho s gồm 100 000 ký tự a. Tìm độ dài palindrome lớn nhất, số lần xuất hiện và số palindrome phân biệt theo nội dung. Viết công thức odd[i], even[i]. Giải thích biến nào cần int64.

**Bài 5 — Ánh xạ chuỗi biến đổi.**

Biến "baab" thành dãy có phần tử phân cách trước, giữa và sau các ký tự, dùng chỉ số 0. Tìm tâm c và bán kính q[c] kể cả tâm cho palindrome toàn chuỗi. Suy start, length theo công thức ở phần 13.

**Bài 6 — Tìm lỗi khởi tạo.**

Một chương trình chẵn dùng:

~~~text
k = min(even[l + r - i], r - i + 1)
~~~

Với trạng thái [l, r] = [0, 5] ở "aabbaa", chỉ ra một i mà chương trình khởi tạo sai. Đoạn nào bị nhận là đối xứng dù hai ký tự khác nhau?

**Bài 7 — Thống kê độ dài.**

Với "aaaa", tính số lần xuất hiện có độ dài đúng bằng 1, 2, 3, 4. Sau đó dùng công thức bán kính để đếm số lần xuất hiện dài ít nhất 3.

**Bài 8 — Nộp bài chấm tự động.**

Giải [CSES — Longest Palindrome](https://cses.fi/problemset/task/1111). Đề cho chuỗi chữ thường có độ dài tới một triệu và yêu cầu in một palindrome dài nhất; nếu có nhiều nghiệm, có thể in bất kỳ.

Khi dùng bản mẫu, chỉnh phần xuất cho phù hợp: đề này không yêu cầu dòng start, length. Tự tạo các ca lẻ, chẵn, lặp và nhiều nghiệm trước khi nộp.

### 19.2. Phần tự đối chiếu

**Bài 1.**

~~~text
odd  = [1, 2, 3, 2, 1]
even = [0, 0, 0, 0, 0]
~~~

Đoạn dài nhất là [0, 4], dài 5. Có năm đoạn dài 1, ba đoạn dài 3 và một đoạn dài 5, tổng 9. Hai lần xuất hiện "aba" được đếm riêng.

**Bài 2.**

~~~text
odd  = [1, 2, 1, 4, 1, 2, 1]
even = [0, 0, 0, 0, 0, 0, 0]
~~~

| Đoạn | Loại | Tâm | Bán kính cần | Kết quả |
|---|---|---:|---:|---|
| [0, 6] | Lẻ | 3 | 4 | true |
| [1, 5] | Lẻ | 3 | 3 | true |
| [2, 4] | Lẻ | 3 | 2 | true |
| [1, 4] | Chẵn | Khe trước 3 | 2 | false |
| [0, 2] | Lẻ | 1 | 2 | true |

**Bài 3.**

~~~text
mirror = 1
odd[mirror] = 2
room = 1
k = 1
~~~

Bán kính 2 tại i = 5 tương ứng [4, 6] = "baz", không đối xứng. Sau khi khởi tạo đúng k = 1, phép so s[4] với s[6] thất bại.

**Bài 4.**

~~~text
độ dài lớn nhất = 100 000
số lần xuất hiện = 100 000 × 100 001 / 2
                 = 5 000 050 000
số nội dung phân biệt = 100 000
~~~

Mỗi độ dài 1..100 000 có đúng một nội dung a^length, nhưng có nhiều vị trí xuất hiện.

~~~text
odd[i] = min(i + 1, n - i)
even[i] = min(i, n - i)
~~~

Các chỉ số và bán kính vừa int32 theo giới hạn này; tổng số lần xuất hiện vượt miền int32 có dấu. Phép tính n(n + 1) cũng phải mở rộng kiểu trước khi nhân.

**Bài 5.**

~~~text
T = #b#a#a#b#
c = 4
q[c] = 5
length = q[c] - 1 = 4
start = (4 - 4) / 2 = 0
~~~

q[c] đang dùng bán kính lẻ kể cả phần tử tâm; nếu dùng một định nghĩa khác, con số và công thức chuyển đổi sẽ khác.

**Bài 6.**

Chọn i = 4. Công thức sai lấy even[1] = 1, trong khi công thức đúng lấy even[2] = 0. Bán kính 1 tại khe trước 4 tạo đoạn [3, 4] = "ba", nên giả định khởi đầu đã sai.

**Bài 7.**

~~~text
độ dài 1: 4 lần
độ dài 2: 3 lần
độ dài 3: 2 lần
độ dài 4: 1 lần
~~~

Dài ít nhất 3 có 3 lần. Cộng đóng góp bán kính lẻ từ t >= 2 được 2 lần; đóng góp chẵn từ t >= 2 được 1 lần.

**Bài 8.**

Chỉ in nội dung một đáp án dài nhất theo định dạng đề. Chuỗi xuất phải là một đoạn liên tiếp của input, phải đối xứng và có độ dài tối ưu. Nếu hệ thống cho phép nhiều nghiệm, việc khác nội dung với đáp án ví dụ không tự động là lỗi.

## 20. Tài liệu đọc thêm

- [CP-Algorithms — Manacher](https://cp-algorithms.com/string/manacher.html): biểu diễn gọn theo bán kính, tận dụng đối xứng và biến đổi parity. Lưu ý tài liệu có quy ước biên riêng.
- [Cslib — Manacher trên mảng](https://www.cslib.io/cslib-frontier/CslibFrontier/Algorithms/Lean/Palindrome/Manacher.html): mô tả bất biến và bổ đề tâm đối xứng trong một cách hình thức hóa.
- [CSES — Longest Palindrome](https://cses.fi/problemset/task/1111): bài thực hành lấy một đoạn dài nhất trên chuỗi lớn.
- [cppreference — basic_string::substr](https://en.cppreference.com/cpp/string/basic_string/substr): tham số vị trí, độ dài và chi phí sao chép đoạn.

Điểm cần giữ xuyên suốt khi cài Manacher là ý nghĩa của bán kính và hai đầu đoạn. Tâm đối xứng chỉ cho phép tái sử dụng phần nằm trong palindrome đã biết; phần ngoài phải được kiểm tra thật. Nhờ biên phải chỉ đi tới, toàn bộ các bước mở rộng của mỗi lượt có tổng công tuyến tính.
