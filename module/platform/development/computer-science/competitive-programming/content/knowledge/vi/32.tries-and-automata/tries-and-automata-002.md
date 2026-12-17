# Duy trì số lượng và truy vấn thứ tự trong trie

Một trie chỉ đánh dấu “có từ hay không” chưa đủ cho nhiều bài thi: cùng một từ có thể được thêm nhiều lần, cần xóa đúng một bản sao, đếm từ có một tiền tố, tìm từ thứ k theo thứ tự từ điển hoặc đếm có bao nhiêu từ nhỏ hơn một truy vấn.

Để hỗ trợ những việc đó, mỗi nút cần biết **bao nhiêu bản sao kết thúc ngay tại nút** và **bao nhiêu bản sao nằm trong toàn bộ cây con**. Khi các bộ đếm được duy trì đúng, truy vấn thứ tự trở thành quá trình bỏ qua từng khối từ liên tiếp thay vì duyệt mọi từ.

Bài học dùng alphabet a–z, thứ tự a < b < ... < z, gốc có chỉ số 0 và k được đánh số từ 1. Cài đặt chính xử lý một đa tập chuỗi, tính cả bản sao trùng nhau.

## 1. Chốt nghĩa của “số lượng” và “thứ tự”

### 1.1. Tập hợp hay đa tập?

Nếu thêm:

~~~text
"an", "ant", "an"
~~~

thì đa tập hiện có ba phần tử:

~~~text
1: an
2: an
3: ant
~~~

Số từ phân biệt là 2 nhưng số bản sao là 3.

Trong bài này:

- Thêm một từ tăng số bản sao của nó thêm 1.
- Xóa một lần chỉ bỏ một bản sao nếu từ đang tồn tại.
- Đếm tiền tố tính tất cả bản sao.
- Phần tử thứ k được lấy trong danh sách đã sắp xếp có cả phần tử trùng.
- Đếm nhỏ hơn chỉ tính các từ có nội dung nhỏ hơn, không tính các bản sao bằng truy vấn.

Nếu đề chỉ duy trì tập hợp, phải đổi quy tắc cập nhật khi thêm trùng. Không được lấy nguyên bộ đếm đa tập rồi báo thứ tự của các từ phân biệt.

### 1.2. Thứ tự từ điển

Hai từ được so tại ký tự khác nhau đầu tiên. Từ có ký tự nhỏ hơn đứng trước. Nếu một từ là tiền tố đúng của từ còn lại, từ ngắn hơn đứng trước:

~~~text
"a" < "an" < "ant" < "b"
"bat" < "bath" < "cat"
~~~

Điều này có một hệ quả trực tiếp cho trie: tại nút biểu diễn tiền tố p, các bản sao của **chính p** phải đứng trước tất cả từ dài hơn bắt đầu bằng p.

Nếu đi xuống các con trước khi xét từ kết thúc ở nút, thứ tự sẽ sai ở những cặp như "a" và "an".

### 1.3. Những thao tác cần hỗ trợ

| Thao tác | Kết quả |
|---|---|
| insert(s) | Thêm một bản sao s |
| eraseOne(s) | Xóa một bản sao, trả có xóa được không |
| countExact(s) | Số bản sao đúng bằng s |
| countPrefix(p) | Số bản sao có tiền tố p |
| kth(k) | Phần tử thứ k toàn đa tập, tính từ 1 |
| countLess(s) | Số bản sao có nội dung nhỏ hơn s |
| kthWithPrefix(p, k) | Phần tử thứ k trong các từ có tiền tố p |

Cần quy định rõ k ngoài miền. Bản mẫu trả một kết quả “không tồn tại”, không tự chặn k về biên hay chuyển sang phần tử gần nhất.

## 2. Mỗi nút biểu diễn một tiền tố

Đường từ gốc qua các cạnh a, n, t biểu diễn tiền tố "ant". Một nút có thể đồng thời:

- Là điểm kết thúc của một từ đã lưu.
- Là tiền tố của những từ dài hơn.
- Còn tồn tại trong bộ nhớ dù mọi bản sao đi qua nó đã bị xóa.

Với mỗi nút v, lưu:

~~~text
child[v][c]: nút con qua ký tự c, hoặc -1 nếu chưa từng tạo
terminal[v]: số bản sao kết thúc đúng tại v
subtree[v]: số bản sao có tiền tố là đường từ gốc tới v
~~~

subtree cũng thường được gọi là pass hoặc cnt. Bài dùng tên subtree để nhấn mạnh đây là số bản sao trong toàn cây con, **kể cả terminal tại chính nút**.

Tại gốc:

~~~text
subtree[root] = tổng số bản sao trong đa tập
~~~

Nếu cho phép chuỗi rỗng, terminal[root] là số bản sao chuỗi rỗng. Các hàm trong bài xử lý được trường hợp ấy; định dạng input của chương trình mẫu chỉ dùng từ không rỗng.

Cấu trúc một đường ứng với một tiền tố và ứng dụng tra từ điển được trình bày trong [OI Wiki — Trie](https://oiwiki-en-ospp20.netlify.app/string/trie/). Phần bộ đếm dưới đây mở rộng trie để quản lý đa tập và thứ tự.

## 3. Bất biến cốt lõi

Với mọi nút đang được cấp phát:

~~~text
subtree[v] = terminal[v] + Σ subtree[child[v][c]]
~~~

Tổng chỉ lấy trên những con thực sự tồn tại. Đồng thời:

~~~text
terminal[v] >= 0
subtree[v] >= 0
~~~

Nếu một nhánh còn được lưu nhưng không có phần tử sống:

~~~text
subtree[v] = 0
~~~

Khi ấy terminal[v] và mọi số lượng trong các con cũng phải bằng 0.

Không cần có một từ kết thúc ở mọi nút. Chẳng hạn chỉ thêm "ant", nút "a" và "an" có subtree bằng 1 nhưng terminal bằng 0.

### 3.1. Ví dụ có từ trùng và quan hệ tiền tố

Cho đa tập:

~~~text
"a"   × 2
"an"  × 1
"ant" × 1
"bat" × 2
"bath"× 1
"cat" × 1
~~~

Danh sách tăng dần:

~~~text
1: a
2: a
3: an
4: ant
5: bat
6: bat
7: bath
8: cat
~~~

Một số nút:

| Tiền tố của nút | terminal | subtree |
|---|---:|---:|
| Gốc | 0 | 8 |
| "a" | 2 | 4 |
| "an" | 1 | 2 |
| "ant" | 1 | 1 |
| "b" | 0 | 3 |
| "ba" | 0 | 3 |
| "bat" | 2 | 3 |
| "bath" | 1 | 1 |
| "c" | 0 | 1 |
| "ca" | 0 | 1 |
| "cat" | 1 | 1 |

Tại "bat":

~~~text
subtree["bat"] = terminal["bat"] + subtree["bath"]
               = 2 + 1
               = 3
~~~

Một cờ bool kết thúc từ chỉ biết "bat" có tồn tại; nó không biểu diễn được hai bản sao. Ngược lại, subtree["bat"] = 3 cũng không thay terminal["bat"], vì một trong ba phần tử là "bath".

### 3.2. Vai trò của gốc

Mọi từ đều có tiền tố rỗng, nên mọi lần thêm/xóa thành công đều phải cập nhật subtree[root]. Nếu quên gốc, truy vấn kích thước và việc kiểm tra k hợp lệ có thể sai dù số lượng tại các tiền tố không rỗng trông vẫn đúng.

Với tiền tố rỗng:

~~~text
countPrefix("") = tổng số bản sao
~~~

Nếu có chuỗi rỗng, nó đứng trước mọi chuỗi không rỗng theo thứ tự từ điển.

## 4. Thêm một bản sao

Với s dài L:

1. Đảm bảo đường đi của s tồn tại, tạo các nút còn thiếu.
2. Tăng subtree ở gốc và mọi nút trên đường thêm 1.
3. Tăng terminal ở nút cuối thêm 1.

Có thể kết hợp bước tạo đường và tăng đếm trong một lượt nếu mọi tiền điều kiện đã được bảo đảm. Cài đặt chính tạo xong đường trước rồi đi lại để tăng bộ đếm, giúp tách rõ cấu trúc với số lượng.

Thêm "an" vào ví dụ:

~~~text
subtree[root]: 8 -> 9
subtree["a"]:  4 -> 5
subtree["an"]: 2 -> 3
terminal["an"]:1 -> 2
~~~

Các nút "ant" và nhánh b, c không đổi. Không có nút mới vì đường đã tồn tại.

### 4.1. Vì sao bất biến được giữ?

Tại nút cuối, terminal và subtree cùng tăng 1. Tại mỗi tổ tiên, đúng một cây con trên đường tăng 1 và subtree của tổ tiên cũng tăng 1. Các nút ngoài đường không thay đổi.

Do đó, đẳng thức subtree = terminal + tổng các con vẫn đúng ở mọi nơi.

### 4.2. Dữ liệu ký tự phải được xác nhận trước

Với mảng 26 con, chỉ số c − 'a' chỉ hợp lệ khi c thuộc a–z. Nếu input có ký tự ngoài alphabet, không được dùng trực tiếp làm chỉ số.

Trong bài thi có đặc tả a–z, xem đây là tiền điều kiện input. Trong một API nhận dữ liệu chưa được bảo đảm, cần kiểm tra toàn bộ từ trước khi thay đổi bộ đếm; không đi được vài ký tự rồi mới phát hiện ký tự sai và để lại cập nhật một phần.

Việc kiểm tra ký tự là khác với xử lý bộ nhớ cấp phát thất bại. Cài đặt thi đấu ở bài này giả định ngân sách đã được phân tích đủ cho mọi thao tác hợp lệ.

## 5. Đếm đúng từ và đếm tiền tố

### 5.1. Đếm đúng từ

Đi theo toàn bộ ký tự của s. Nếu một cạnh chưa tồn tại, kết quả là 0. Nếu tới được nút cuối:

~~~text
countExact(s) = terminal[nút cuối]
~~~

Đường đi có thể tồn tại chỉ vì s là tiền tố của từ khác. Với chỉ một từ "ant" trong trie:

~~~text
countExact("an") = 0
countPrefix("an") = 1
~~~

Kiểm tra “đi hết đường” không đủ để kết luận s đã được lưu như một từ.

### 5.2. Đếm theo tiền tố

Đi tới nút của p. Nếu không có đường, trả 0. Nếu có:

~~~text
countPrefix(p) = subtree[nút p]
~~~

Không DFS xuống mọi hậu duệ, vì subtree đã lưu tổng.

Trong ví dụ:

~~~text
countExact("a") = 2
countPrefix("a") = 4

countExact("bat") = 2
countPrefix("bat") = 3

countExact("ba") = 0
countPrefix("ba") = 3

countPrefix("dog") = 0
~~~

Mỗi truy vấn trên chuỗi dài L cần O(L) thời gian với mảng chuyển trạng thái truy cập O(1).

Nếu nhánh đã bị xóa về số lượng 0 nhưng còn cấu trúc, việc đi tới nó vẫn có thể thành công; giá trị bộ đếm 0 mới thể hiện rằng không còn phần tử.

## 6. Xóa một bản sao mà không phá đa tập

Quy tắc an toàn:

1. Tra countExact(s).
2. Nếu bằng 0, trả thất bại và không thay bộ đếm nào.
3. Nếu dương, giảm subtree ở gốc và mọi nút trên đường đi 1.
4. Giảm terminal ở nút cuối 1.

Không giảm số lượng ngay khi bắt đầu đi rồi mới kiểm tra cuối từ. Nếu s không tồn tại hoặc chỉ là tiền tố, cách đó làm hỏng các đếm của những từ khác.

Ví dụ xóa "a" một lần:

~~~text
terminal["a"]: 2 -> 1
subtree["a"]:  4 -> 3
subtree[root]: 8 -> 7
~~~

"an" và "ant" vẫn sống. Không được xóa toàn bộ nút "a" hoặc cắt nhánh chỉ vì đã xóa một từ kết thúc tại đó.

Nếu xóa "bat" hai lần liên tiếp:

~~~text
terminal["bat"]: 2 -> 1 -> 0
subtree["bat"]:  3 -> 2 -> 1
~~~

Nhánh "bath" vẫn giữ một phần tử. Lần xóa "bat" thứ ba phải thất bại, không được lấy nhầm "bath" để bù số lượng.

Các tình huống từ vẫn còn nhiều bản sao hoặc có hậu duệ khi xóa cũng được minh họa trong [bài giảng UCF về xóa chuỗi trong trie](https://www.cs.ucf.edu/~dmarino/ucf/transparency/cop3502/lec/Tries-Sean.pdf).

### 6.1. Xóa logic và thu hồi nút là hai việc khác nhau

Cài đặt chính chỉ giảm bộ đếm, không thu hồi nút. Ưu điểm:

- Không làm mất đường của từ còn sống.
- Không cần quản lý bộ nhớ rảnh.
- Thêm lại một từ có thể dùng lại đường cũ.
- Các chỉ số nút cũ vẫn ổn định.

Nhược điểm: bộ nhớ phụ thuộc số tiền tố **từng được tạo**, không chỉ số từ hiện còn. Một đa tập hiện rỗng vẫn có thể giữ nhiều nút từ lịch sử thao tác.

Khi chọn một nhánh cho truy vấn thứ tự, kiểm tra subtree dương hoặc dùng kích thước 0 để bỏ qua. Sự tồn tại của child không chứng minh nhánh còn phần tử.

Nếu đề buộc tiết kiệm theo số nút sống, có thể thiết kế thu hồi cả nhánh khi subtree = 0 và tái sử dụng nút qua danh sách rảnh. Điều đó cần thêm quy tắc quản lý liên kết; không được gọi vector.erase để xóa một nút trong mảng chỉ số chung, vì các chỉ số sau nó sẽ bị dịch.

## 7. Thứ tự từ điển là các khối liên tiếp

Tại nút của tiền tố p, thứ tự các phần tử trong cây con là:

~~~text
terminal[p] bản sao của chính p
toàn bộ cây con p + 'a'
toàn bộ cây con p + 'b'
...
toàn bộ cây con p + 'z'
~~~

Mỗi cây con là một khối liên tiếp trong thứ tự từ điển. Hai từ thuộc nhánh ký tự khác nhau được quyết định ngay tại ký tự đầu tiên khác nhau ấy, không cần xem hậu tố.

Thứ tự duyệt “xét nút trước, rồi các con có nhãn tăng dần” cũng là cách trie tạo thứ tự từ điển khi sắp xếp các khóa. [Trie — Lexicographic sorting](https://en.wikipedia.org/wiki/Trie).

Cộng kích thước khối giúp bỏ qua cả nhóm. Không cần tạo danh sách đã sắp xếp sau mỗi thao tác.

## 8. Tìm phần tử thứ k

Giả sử đang ở nút v, chuỗi đang dựng là p, và muốn phần tử thứ k trong cây con v.

### 8.1. Thuật toán chọn khối

Trước hết cần:

~~~text
1 <= k <= subtree[v]
~~~

Sau đó:

1. Nếu k <= terminal[v], trả p.
2. Nếu không, trừ k đi terminal[v].
3. Duyệt c từ a tới z:
   - Gọi cnt là subtree của con c, hoặc 0 nếu không có con.
   - Nếu k > cnt, bỏ qua khối và đặt k -= cnt.
   - Nếu k <= cnt, chọn con đó, thêm c vào p rồi tiếp tục từ bước 1.

Các nhánh cnt = 0 không chứa thứ hạng hợp lệ. Nếu có nhánh chết còn trong cấu trúc, nó được bỏ qua như một khối rỗng.

Bản sao trùng không cần có mã riêng: một đoạn thứ hạng dài terminal[v] cùng trả về p.

### 8.2. Theo dõi k = 6 trong ví dụ

Ban đầu tổng là 8:

~~~text
k = 6
~~~

Ở gốc:

~~~text
terminal = 0
nhánh a có 4 phần tử: bỏ qua, k = 6 - 4 = 2
nhánh b có 3 phần tử: chọn b vì k = 2 <= 3
~~~

Qua b rồi ba, mỗi bước chỉ có một nhánh sống cần theo. Tới "bat":

~~~text
terminal["bat"] = 2
k = 2
~~~

k nằm trong hai bản sao của "bat", nên trả "bat". Không đi xuống "bath".

Với k = 7, sau khi bỏ nhánh a, k = 3 ở nhánh b. Tại "bat", trừ hai bản sao terminal, còn k = 1 rồi đi xuống h, trả "bath".

### 8.3. Vì sao không thể bị lạc giữa các khối?

Bất biến truy vấn:

~~~text
k là thứ hạng còn lại bên trong cây con hiện tại
1 <= k <= subtree[v]
~~~

Các khối terminal và từng con phân hoạch toàn bộ cây con, tổng đúng bằng subtree[v]. Khi bỏ một khối đứng trước, trừ đúng số phần tử của nó. Khi chọn khối chứa k, k mới là thứ hạng bên trong khối đó.

Vì đã kiểm tra miền ban đầu và giữ bất biến, luôn tồn tại một khối chứa k. Mỗi lần xuống con thêm một ký tự; khi tới phần tử cần chọn, phải dừng ở terminal dương. Đây là chứng minh tính đúng, không phụ thuộc trie cân bằng.

## 9. Đếm các phần tử nhỏ hơn một chuỗi

Gọi less(s) là số bản sao có nội dung nhỏ hơn s. Không yêu cầu s tồn tại trong đa tập.

Duyệt s từ trái sang phải. Tại nút của tiền tố đã khớp, với ký tự tiếp theo x:

1. Cộng terminal của nút hiện tại, vì tiền tố ngắn hơn s.
2. Cộng subtree của mọi con có ký tự nhỏ hơn x.
3. Đi qua con x nếu còn phần tử ở nhánh ấy.
4. Nếu không có nhánh x hoặc số lượng nhánh bằng 0, dừng và trả tổng.

Khi đã dùng hết ký tự s, trả tổng, **không cộng terminal của chính s**. Những bản sao đó bằng s, không nhỏ hơn. Các từ dài hơn có tiền tố s cũng lớn hơn s.

### 9.1. Ví dụ less("bath")

Dùng đa tập ban đầu:

- Ở gốc, nhánh a nhỏ hơn b: cộng 4.
- Ở b, không có từ kết thúc tại b và không có nhánh nhỏ hơn a cần cộng.
- Ở ba, không có terminal; đi qua t.
- Ở bat, terminal = 2: hai bản sao "bat" đều nhỏ hơn "bath".
- Đi qua h rồi hết truy vấn, không cộng terminal của "bath".

Kết quả:

~~~text
less("bath") = 6
~~~

Dù một truy vấn không tồn tại, cách đếm vẫn hoạt động. Với "bad", cộng 4 phần tử nhánh a rồi dừng trước d vì nhánh ba chỉ có t, mà t > d:

~~~text
less("bad") = 4
~~~

### 9.2. Không đếm trùng các phần tử được cộng

Một từ nhỏ hơn s thuộc đúng một tình huống:

- Nó kết thúc trước khi s kết thúc, tại một tiền tố đang khớp.
- Tại vị trí khác nhau đầu tiên, ký tự của nó nhỏ hơn ký tự s.

Các terminal và các nhánh nhỏ hơn được cộng đúng tại vị trí tương ứng. Sau đó chỉ tiếp tục trong nhánh bằng ký tự s, nên những phần tử đã cộng không bị xét lại.

Thuật toán vì vậy đếm đủ và không trùng.


## 10. Từ countLess tới các truy vấn thứ tự khác

Đặt:

~~~text
a = countLess(s)
e = countExact(s)
N = tổng số bản sao
~~~

Khi e > 0, các bản sao của s chiếm đoạn thứ hạng:

~~~text
[a + 1, a + e]
~~~

Từ đó suy ra:

| Truy vấn | Cách lấy |
|---|---|
| Số phần tử <= s | a + e |
| Số phần tử > s | N − a − e |
| Thứ hạng đầu tiên của s nếu tồn tại | a + 1 |
| Thứ hạng cuối cùng của s nếu tồn tại | a + e |
| Phần tử đầu tiên >= s | kth(a + 1), nếu a < N |
| Phần tử đầu tiên > s | kth(a + e + 1), nếu a + e < N |
| Phần tử lớn nhất < s | kth(a), nếu a > 0 |

“Rank của một từ” có thể mang các nghĩa khác nhau trong đề. Bài dùng countLess như một đại lượng không mơ hồ; khi xuất rank 1-based cần cộng 1 và nói rõ có yêu cầu từ tồn tại hay không.

### 10.1. Tính chất rank–select khi có bản sao

Nếu kth(k) trả về s thì:

~~~text
countLess(s) < k
k <= countLess(s) + countExact(s)
~~~

Không thể khẳng định countLess(kth(k)) + 1 = k cho mọi k. Hai bản sao giống nhau trả cùng s nhưng có thể nằm ở hai thứ hạng khác nhau.

Trong ví dụ, kth(5) và kth(6) đều là "bat", còn:

~~~text
countLess("bat") = 4
~~~

Do đó khoảng thứ hạng của "bat" là [5, 6].

Đây là một tính chất hữu ích để tự kiểm tra truy vấn: nó áp dụng đúng cho cả từ đơn lẫn từ có nhiều bản sao.

### 10.2. Đếm trong một khoảng từ điển

Với low <= high:

~~~text
số phần tử trong [low, high)
    = countLess(high) - countLess(low)

số phần tử trong [low, high]
    = countLess(high) + countExact(high) - countLess(low)
~~~

Các dấu ngoặc ở đây là biên theo thứ tự từ điển của **nội dung từ**, không phải chỉ số ký tự.

Nếu low > high, phải xác định bài toán muốn trả 0 hay xem là truy vấn không hợp lệ. Không để phép trừ âm rồi diễn giải thành một số lượng.

Không dùng countLess(high + một_ký_tự_tùy_ý) để thay cho số <= high nếu chưa chứng minh cách xây cận trên. Từ dài hơn có tiền tố high khiến cách “cộng ký tự cuối” dễ sai.

## 11. Phần tử thứ k trong một tiền tố

Tất cả từ có chung tiền tố p tạo thành một khoảng liên tiếp trong thứ tự từ điển. Có hai cách truy vấn:

**Đi thẳng tới nút tiền tố.**

1. Tìm nút u của p.
2. Kiểm tra 1 <= k <= subtree[u].
3. Chạy lại thuật toán chọn khối từ u, với chuỗi kết quả ban đầu là p.

terminal[u] phải được xét trước các con. Nếu p cũng là một từ đã lưu, các bản sao ấy đứng đầu nhóm.

**Chuyển sang thứ hạng toàn cục.**

~~~text
offset = countLess(p)
đáp án = kth(offset + k)
~~~

nhưng chỉ sau khi đã kiểm tra k <= countPrefix(p). Nếu bỏ kiểm tra, offset + k có thể trỏ sang một từ không có tiền tố p.

Ví dụ ban đầu:

~~~text
nhóm tiền tố "an" = ["an", "ant"]

k = 1 -> "an"
k = 2 -> "ant"
k = 3 -> không tồn tại
~~~

Sau khi thêm một bản sao "an", nhóm là:

~~~text
["an", "an", "ant"]
~~~

Thuật toán không cần sắp xếp lại nhóm; chỉ số lượng ở nút "an" thay đổi.

## 12. Cài đặt C++17 đầy đủ

### 12.1. Giới hạn và định dạng mẫu

Cho q thao tác trên một đa tập ban đầu rỗng:

~~~text
q <= 200 000
mọi từ trong input không rỗng, chỉ gồm a-z
tổng độ dài các từ xuất hiện trong thao tác ADD <= B
0 <= B <= 1 000 000
tổng độ dài các từ đầu vào của mọi thao tác <= 2 000 000
tổng độ dài các từ được xuất <= 2 000 000
~~~

Dòng đầu là:

~~~text
q B
~~~

B là chặn tổng độ dài của **mọi lần thêm**, kể cả thêm từ trùng hoặc thêm lại sau khi xóa. Nó giúp dự kiến tối đa B + 1 nút.

Các thao tác:

| Cú pháp | Ý nghĩa và output |
|---|---|
| ADD s | Thêm một bản sao, không in |
| DEL s | Xóa một bản sao; in 1 nếu thành công, 0 nếu không |
| COUNT s | In số bản sao đúng bằng s |
| PREFIX p | In số bản sao có tiền tố p |
| KTH k | In phần tử thứ k, hoặc NONE |
| RANK s | In số bản sao nhỏ hơn s |
| PKTH p k | In phần tử thứ k trong nhóm tiền tố p, hoặc NONE |

k được đọc bằng kiểu có dấu 64 bit để có thể phát hiện cả k <= 0. Định dạng mẫu không có cách nhập chuỗi rỗng bằng toán tử >>; các phương thức của lớp vẫn có thể được gọi trực tiếp với "".

### 12.2. Mã nguồn

~~~cpp
#include <array>
#include <cassert>
#include <cstdint>
#include <iostream>
#include <optional>
#include <string>
#include <vector>
using namespace std;

class OrderedMultisetTrie {
private:
    static constexpr int ALPHABET = 26;

    struct Node {
        array<int, ALPHABET> child;
        int64_t terminal = 0;
        int64_t subtree = 0;

        Node() {
            child.fill(-1);
        }
    };

    vector<Node> nodes;

    static bool isLowercaseWord(const string& s) {
        for (char ch : s) {
            if (ch < 'a' || ch > 'z') {
                return false;
            }
        }
        return true; // Chuoi rong cung hop le khi goi API.
    }

    int locate(const string& s) const {
        assert(isLowercaseWord(s));

        int u = 0;
        for (char ch : s) {
            int c = ch - 'a';
            int v = nodes[u].child[c];
            if (v == -1) {
                return -1;
            }
            u = v;
        }
        return u;
    }

    optional<string> selectFrom(
        int u,
        int64_t k,
        string answer
    ) const {
        if (k <= 0 || k > nodes[u].subtree) {
            return nullopt;
        }

        while (true) {
            if (k <= nodes[u].terminal) {
                return answer;
            }
            k -= nodes[u].terminal;

            bool moved = false;

            for (int c = 0; c < ALPHABET; ++c) {
                int v = nodes[u].child[c];
                if (v == -1) {
                    continue;
                }

                int64_t blockSize = nodes[v].subtree;

                if (k > blockSize) {
                    k -= blockSize;
                    continue;
                }

                answer.push_back(static_cast<char>('a' + c));
                u = v;
                moved = true;
                break;
            }

            // Theo bat bien, k hop le phai nam trong mot khoi.
            assert(moved);
            if (!moved) {
                return nullopt;
            }
        }
    }

public:
    explicit OrderedMultisetTrie(size_t nodeCapacityHint = 1) {
        if (nodeCapacityHint < 1) {
            nodeCapacityHint = 1;
        }
        nodes.reserve(nodeCapacityHint);
        nodes.emplace_back(); // Goc co chi so 0.
    }

    int64_t size() const {
        return nodes[0].subtree;
    }

    void insert(const string& s) {
        assert(isLowercaseWord(s));

        // Tao duong di. Khong giu tham chieu qua emplace_back.
        int u = 0;
        for (char ch : s) {
            int c = ch - 'a';
            int v = nodes[u].child[c];

            if (v == -1) {
                v = static_cast<int>(nodes.size());
                nodes.emplace_back();
                nodes[u].child[c] = v;
            }
            u = v;
        }

        // Duong di da du. Tang dem tren goc va tung tien to.
        ++nodes[0].subtree;
        u = 0;
        for (char ch : s) {
            u = nodes[u].child[ch - 'a'];
            ++nodes[u].subtree;
        }
        ++nodes[u].terminal;
    }

    int64_t countExact(const string& s) const {
        int u = locate(s);
        return (u == -1 ? 0 : nodes[u].terminal);
    }

    int64_t countPrefix(const string& prefix) const {
        int u = locate(prefix);
        return (u == -1 ? 0 : nodes[u].subtree);
    }

    bool eraseOne(const string& s) {
        // Kiem tra truoc; that bai khong thay doi bo dem.
        if (countExact(s) == 0) {
            return false;
        }

        --nodes[0].subtree;
        int u = 0;
        for (char ch : s) {
            u = nodes[u].child[ch - 'a'];
            --nodes[u].subtree;
        }
        --nodes[u].terminal;
        return true;
    }

    int64_t countLess(const string& s) const {
        assert(isLowercaseWord(s));

        int u = 0;
        int64_t answer = 0;

        for (char ch : s) {
            // Tu ket thuc o tien to hien tai nho hon s.
            answer += nodes[u].terminal;

            int c = ch - 'a';
            for (int smaller = 0; smaller < c; ++smaller) {
                int v = nodes[u].child[smaller];
                if (v != -1) {
                    answer += nodes[v].subtree;
                }
            }

            int next = nodes[u].child[c];
            if (next == -1 || nodes[next].subtree == 0) {
                return answer;
            }
            u = next;
        }

        // Khong cong terminal cua chinh s.
        return answer;
    }

    optional<string> kth(int64_t k) const {
        return selectFrom(0, k, "");
    }

    optional<string> kthWithPrefix(
        const string& prefix,
        int64_t k
    ) const {
        int u = locate(prefix);
        if (u == -1) {
            return nullopt;
        }
        return selectFrom(u, k, prefix);
    }
};

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int q;
    size_t totalInsertedLengthBound;
    if (!(cin >> q >> totalInsertedLengthBound)) {
        return 0;
    }

    OrderedMultisetTrie trie(totalInsertedLengthBound + 1);

    for (int query = 0; query < q; ++query) {
        string operation;
        cin >> operation;

        if (operation == "ADD") {
            string s;
            cin >> s;
            trie.insert(s);
        } else if (operation == "DEL") {
            string s;
            cin >> s;
            cout << (trie.eraseOne(s) ? 1 : 0) << '\n';
        } else if (operation == "COUNT") {
            string s;
            cin >> s;
            cout << trie.countExact(s) << '\n';
        } else if (operation == "PREFIX") {
            string prefix;
            cin >> prefix;
            cout << trie.countPrefix(prefix) << '\n';
        } else if (operation == "RANK") {
            string s;
            cin >> s;
            cout << trie.countLess(s) << '\n';
        } else if (operation == "KTH") {
            int64_t k;
            cin >> k;
            auto answer = trie.kth(k);

            if (answer.has_value()) {
                cout << *answer << '\n';
            } else {
                cout << "NONE\n";
            }
        } else if (operation == "PKTH") {
            string prefix;
            int64_t k;
            cin >> prefix >> k;
            auto answer = trie.kthWithPrefix(prefix, k);

            if (answer.has_value()) {
                cout << *answer << '\n';
            } else {
                cout << "NONE\n";
            }
        }
    }
}
~~~

### 12.3. Ví dụ thao tác hỗn hợp

Input:

~~~text
19 11
ADD an
ADD ant
ADD an
ADD bat
ADD a
COUNT an
PREFIX a
KTH 3
RANK ant
PKTH an 3
DEL an
COUNT an
KTH 3
RANK bat
DEL bath
PREFIX b
KTH 0
KTH 5
PKTH z 1
~~~

Output kỳ vọng:

~~~text
2
4
an
3
ant
1
1
ant
3
0
1
NONE
NONE
NONE
~~~

Sau năm lần thêm, đa tập là:

~~~text
[a, an, an, ant, bat]
~~~

Sau DEL an thành công:

~~~text
[a, an, ant, bat]
~~~

DEL bath thất bại, dù đường đi bắt đầu bằng b có tồn tại. KTH 5 không hợp lệ vì lúc đó chỉ còn bốn bản sao.

### 12.4. Vì sao dùng optional?

Một chuỗi rỗng có thể là một phần tử hợp lệ khi gọi trực tiếp API. Nếu dùng "" để biểu diễn thất bại, không phân biệt được:

~~~text
đã tìm được chuỗi rỗng
không có phần tử thứ k
~~~

optional<string> phân biệt hai tình huống. Trong định dạng mẫu, NONE không phải từ hợp lệ vì input chỉ a–z và không có chữ hoa; do đó có thể dùng nó để thông báo không tồn tại.

Nếu chuyển sang alphabet khác, cần chọn định dạng output không mơ hồ theo đề.

## 13. Những chi tiết C++ ảnh hưởng tính đúng

### 13.1. Không giữ tham chiếu vào vector khi thêm nút

Mẫu dễ sai:

~~~cpp
// Khong dung mau nay neu vector co the tai cap phat:
//
// int& next = nodes[u].child[c];
// if (next == -1) {
//     next = static_cast<int>(nodes.size());
//     nodes.emplace_back();
// }
// u = next; // next co the da thanh tham chieu het hieu luc.
~~~

Khi vector phải cấp vùng mới, các tham chiếu và con trỏ vào vùng cũ mất hiệu lực. emplace_back không tránh được quy tắc đó. [cppreference — vector::emplace_back](https://en.cppreference.com/cpp/container/vector/emplace_back).

Cài đặt chính lưu u, v bằng **chỉ số**. Sau emplace_back, truy cập lại nodes[u] trong vùng hiện tại rồi gán child. Thứ tự nút trong vector không bị đổi, nên chỉ số vẫn chỉ đúng nút nếu không xóa hoặc sắp xếp các phần tử.

reserve giúp hạn chế tái cấp phát, nhưng không nên dùng nó làm lý do giữ một mẫu tham chiếu dễ sai khi giới hạn thay đổi.

### 13.2. Khởi tạo mọi con là -1

Gốc có id 0, vì vậy dùng -1 để biểu diễn không có cạnh là rõ ràng. Không được để mảng con chưa khởi tạo. Nếu dùng 0 làm sentinel ở một cài đặt khác, mọi logic tạo nút và kiểm tra cạnh phải được đổi nhất quán.

terminal và subtree bắt đầu bằng 0. Mỗi nút mới chưa mang bản sao nào trước bước cập nhật số lượng.

### 13.3. Bộ đếm và chỉ số có miền khác nhau

Số bản sao có thể lớn dù số nút nhỏ: thêm "a" một tỷ lần vẫn chỉ dùng gốc và một nút a, nhưng terminal["a"] và subtree[root] rất lớn.

Vì vậy, dùng int64_t cho các bộ đếm, k và tổng rank. Theo q <= 200 000 của bài mẫu, int32 vẫn đủ về số bản sao, nhưng kiểu rộng giúp giữ ý nghĩa và tránh sửa đồng loạt khi bài khác cho cập nhật có trọng số.

Chỉ số nút dùng int và được bảo đảm nhỏ hơn B + 1 <= 1 000 001. Không suy rằng dùng int64 cho đếm cũng tự giải quyết việc nodes.size() vượt miền int; hai việc cần chặn riêng.

### 13.4. Không đệ quy theo độ dài từ

Mọi thao tác chính đều dùng vòng lặp. Một từ rất dài không tạo độ sâu lời gọi bằng số ký tự. Nếu muốn duyệt toàn trie bằng DFS đệ quy để debug, cần xét riêng rủi ro stack.

Truy vấn kth xây chuỗi bằng push_back, không ghép một chuỗi mới tại mỗi nút bằng phép answer = answer + ch có sao chép lặp. Chi phí tạo đáp án ít nhất phải theo độ dài từ được trả.

### 13.5. Các assert là kiểm tra phát triển

Các assert về alphabet giúp phát hiện đầu vào/API bị dùng sai khi đang phát triển. Khi biên dịch với NDEBUG, assert có thể bị bỏ qua. Cài đặt bài thi dựa trên tiền điều kiện a–z được nêu rõ, không dựa vào assert để “làm sạch” mọi input.

Nếu cần một giao diện chấp nhận từ bất kỳ rồi trả lỗi, phải bổ sung bước xác thực trước cập nhật. Đó là một yêu cầu giao diện khác với đặc tả bài mẫu.

## 14. Phân tích độ phức tạp

Gọi:

~~~text
σ: kích thước alphabet, ở đây là 26
L: độ dài từ hoặc tiền tố truy vấn
H: số ký tự phải đi xuống để tới từ đáp án
D: tổng độ dài các từ trong mọi lần thêm từ trước tới nay
U: số nút đã tạo
~~~

Có:

~~~text
U <= D + 1
~~~

Các từ trùng hoặc chung tiền tố có thể làm số nút nhỏ hơn chặn này rất nhiều.

| Thao tác | Thời gian với mảng σ con |
|---|---|
| countExact, countPrefix | O(L) |
| eraseOne | O(L), gồm tra trước rồi cập nhật |
| insert | O(L) duyệt đường, cộng O(σ) cho mỗi nút mới để khởi tạo các con |
| countLess | O(σL) |
| kth | O(σH), cộng chi phí dựng chuỗi |
| kthWithPrefix | O(L + σH), cộng việc sao chép tiền tố vào đáp án |

Với σ = 26 cố định, thường viết các thời gian theo độ dài là O(L), O(H). Giữ σ trong bảng giúp thấy vì sao cách quét mọi con không còn rẻ khi alphabet rất lớn.

Không có hệ số log số từ trong độ sâu trie: một đường đi có độ dài bằng số ký tự. Đây cũng là giới hạn của nó khi từ cực dài: không thể tìm/đọc/xuất một từ dài L mà không tốn công theo L trong mô hình input/output thông thường.

Với vector, thêm nút có chi phí khấu hao nếu phải tái cấp phát. Constructor reserve theo chặn B + 1 giúp tránh việc di chuyển cả mảng nút trong bài mẫu khi chặn input được tuân thủ. Cấp vùng chứa không có nghĩa mọi Node đã được xây; mỗi emplace_back mới khởi tạo một nút.

## 15. Tính bộ nhớ trước khi cài

Node có 26 chỉ số int, một terminal và một subtree. Nếu int 4 byte, int64_t 8 byte và bố trí môi trường cho sizeof(Node) = 120:

~~~text
26 × 4 + 2 × 8 = 120 byte
~~~

Với một triệu nút:

~~~text
khoảng 120 triệu byte ≈ 114,44 MiB
~~~

Đây mới là phần tử của mảng nút. Còn vùng capacity, chuỗi truy vấn, chuỗi đáp án, runtime và các thành phần phụ. Dùng sizeof trên môi trường cụ thể để xác nhận padding; không coi một kích thước struct là quy tắc cố định mọi nền tảng.

Chặn theo tổng độ dài mọi ADD quan trọng vì cài đặt không thu hồi nút. Nếu đề chỉ cho “tối đa 100 từ đang sống” nhưng có hàng triệu lần thêm từ mới rồi xóa, vẫn có thể tạo nhiều tiền tố lịch sử.

Một số lựa chọn biểu diễn:

| Biểu diễn con | Điểm mạnh | Phần cần cân nhắc |
|---|---|---|
| Mảng σ chỉ số mỗi nút | Truy cập theo ký tự O(1), quét thứ tự đơn giản | O(σU) bộ nhớ dù nhiều con rỗng |
| Danh sách cạnh con đã sắp | Gọn khi bậc nhỏ, giữ thứ tự | Tìm/chèn cạnh có chi phí theo cách lưu |
| Map có thứ tự | Dễ giữ alphabet rộng và duyệt tăng | Overhead mỗi cạnh/nút và chi phí tìm kiếm |
| Hash map | Tìm cạnh trung bình thuận tiện | Không tự giữ thứ tự; không giải quyết rank nếu chưa có cấu trúc bổ sung |

Một map có thứ tự không tự lưu tổng số bản sao trong các nhánh nhỏ hơn. Nếu muốn rank nhanh theo alphabet lớn, cần quét các con hoặc dùng một cấu trúc có tổng trọng số và truy vấn tổng tiền tố tại mỗi nút. Không đổi từ mảng sang map rồi giữ nguyên lời hứa O(L) cho mọi truy vấn thứ tự.


## 16. Đổi sang thứ tự của các từ phân biệt

Nếu đề muốn mỗi nội dung chỉ tính một lần, cần số lượng khác với subtree đa tập.

Có thể giữ terminal làm số bản sao gốc, đồng thời lưu thêm:

~~~text
distinct[v] = số nội dung khác nhau còn sống trong cây con v
~~~

Bất biến:

~~~text
distinct[v] = (terminal[v] > 0 ? 1 : 0)
              + Σ distinct[con]
~~~

Khi thêm s:

- Nếu terminal ở nút cuối đang 0, s chuyển từ chưa có sang có; tăng distinct ở toàn đường 1.
- Nếu terminal đã dương, chỉ thêm bản sao; distinct không đổi.

Khi xóa một bản sao s:

- Nếu terminal đang 1, thao tác làm s biến mất; giảm distinct ở toàn đường 1.
- Nếu terminal đang lớn hơn 1, s vẫn còn; distinct không đổi.
- Nếu terminal bằng 0, thao tác thất bại, không cập nhật.

Sau đó, truy vấn kth phân biệt dùng:

~~~text
khối tại nút = 1 nếu terminal > 0, ngược lại 0
khối nhánh   = distinct[con]
~~~

Không dùng terminal nguyên số làm kích thước khối nếu đang hỏi theo nội dung phân biệt.

Với đa tập:

~~~text
[a, a, an, ant, bat, bat, bath, cat]
~~~

danh sách phân biệt là:

~~~text
[a, an, ant, bat, bath, cat]
~~~

Phần tử thứ 2 của đa tập là "a"; phần tử thứ 2 phân biệt là "an". Hai đáp án đều có thể đúng trong hai đặc tả khác nhau.

Nếu bài chỉ duy trì một tập hợp và không cần biết số bản sao, có thể bỏ qua ADD khi từ đã tồn tại, DEL khi chưa tồn tại. Khi ấy terminal chỉ là 0 hoặc 1 và subtree trực tiếp đếm từ phân biệt. Phải chọn mô hình từ đầu, không sửa riêng truy vấn kth mà giữ cập nhật đếm theo đa tập.

## 17. Mở rộng bộ đếm có trọng số

Một thao tác có thể thêm x bản sao cùng lúc, với x > 0:

~~~text
terminal[nút cuối] += x
subtree trên mọi nút đường đi += x
~~~

Xóa x bản sao chỉ hợp lệ nếu countExact(s) >= x. Kiểm tra trước khi giảm; không xóa được một phần rồi báo thất bại nếu đặc tả yêu cầu thao tác nguyên vẹn.

Thuật toán kth không cần đổi, vì mọi khối vẫn có số lượng không âm. Tổng số lượng có thể lớn hơn q rất nhiều, nên cần kiểm tra tràn cả bộ đếm lẫn k.

Có thể hiểu subtree là tổng trọng số dương và chọn phần tử theo đơn vị trọng số. Nhưng nếu đề hỏi thứ k theo **số nội dung**, trọng số đó không phải đại lượng để dùng.

Số âm không phù hợp trực tiếp với ý tưởng chọn khối: một cây con phải có kích thước không âm và tổng đủ để xác định khoảng thứ hạng. Việc dùng một tổng đại số âm rồi trừ k theo nó không tạo ra thứ tự đa tập có nghĩa.

Nếu cập nhật distinct cùng với trọng số, sự kiện quan trọng vẫn là terminal chuyển qua ngưỡng 0: từ 0 sang dương hoặc từ dương về 0.

## 18. Liên hệ với một số cấu trúc và mục tiêu khác

### 18.1. Trie nhị phân cho thứ tự số

Với số nguyên không âm biểu diễn bằng đúng W bit, có thể dùng cùng bộ đếm cây con trong trie hai nhánh 0, 1:

- Duyệt từ bit cao xuống thấp.
- Nhánh 0 đứng trước nhánh 1.
- Chọn kth bằng cách so với số lượng nhánh 0.
- Đếm nhỏ hơn x bằng cách cộng nhánh 0 khi bit đang xét của x là 1, rồi theo nhánh 1.

Vì mọi số được đệm 0 ở đầu cho đủ W bit, thứ tự từ điển trên bit trùng thứ tự số không âm. Nếu lưu độ dài bit biến đổi, quy tắc “từ ngắn hơn đứng trước khi là tiền tố” có thể làm thứ tự sai.

Số có dấu cần một phép mã hóa thứ tự thích hợp hoặc cách xử lý bit dấu riêng. Không dùng nguyên thuật toán cho số không âm rồi mong các số âm tự đứng đúng.

Truy vấn tối đa XOR cũng dùng trie nhị phân nhưng tiêu chí chọn nhánh khác: cố làm bit kết quả XOR cao bằng 1. Không đồng nhất “kth theo số tăng” với “kth theo XOR với x” nếu chưa đổi thứ tự khối theo truy vấn.

### 18.2. Khi có thể nén tọa độ các từ

Nếu biết trước mọi nội dung có thể được thêm:

1. Thu thập các từ phân biệt và sắp theo từ điển.
2. Gán một chỉ số tăng cho mỗi nội dung.
3. Duy trì tần suất bằng Fenwick tree hoặc segment tree.
4. Dùng tổng tiền tố cho rank, tìm thứ k bằng tổng trọng số.

Đây là một phương án thay thế, đặc biệt khi tập nội dung có thể xử lý offline và không cần đi theo ký tự để sinh gợi ý.

Trie phù hợp khi muốn khai thác các tiền tố chung, tiếp nhận từ mới theo ký tự hoặc truy vấn trực tiếp trong một tiền tố. Cấu trúc theo chỉ số có thể gọn hơn ở những tập từ có ít tiền tố chung, nhưng cần tính chi phí so/sắp xếp chuỗi và tìm đoạn chỉ số ứng với tiền tố.

Không có một cấu trúc luôn tốt nhất chỉ dựa trên tên “truy vấn thứ tự”. Cần xét alphabet, tổng độ dài, dữ liệu biết trước hay chưa và yêu cầu tiền tố.

### 18.3. Thứ tự từ điển không phải thứ tự theo tần suất

Nếu cần gợi ý các từ phổ biến nhất, terminal lớn hơn có thể được ưu tiên hơn một từ nhỏ hơn theo từ điển. Thuật toán kth ở bài này chỉ chia khối theo **từ điển**, còn số lượng dùng để xác định độ dài khối.

Ví dụ:

~~~text
"apple" xuất hiện 1 lần
"zoo" xuất hiện 100 lần
~~~

Phần tử đầu tiên theo từ điển vẫn là "apple". Đây không phải gợi ý có tần suất cao nhất. Truy vấn top theo tần suất cần thông tin và cách duyệt khác, chẳng hạn cực đại trong cây con hoặc danh sách ứng viên theo đúng đặc tả.

Không đưa yêu cầu xếp hạng theo độ phổ biến vào một cấu trúc chỉ duy trì tổng rồi mong tổng ấy quyết định được từ có tần suất lớn nhất.

## 19. Các ca biên cần kiểm tra

Phần này nêu kết quả kỳ vọng để người học tự chạy. Không phải báo cáo đã thực thi mã nguồn.

### 19.1. Đa tập rỗng và k không hợp lệ

Trên trie mới:

~~~text
size() = 0
countExact("a") = 0
countPrefix("a") = 0
countLess("a") = 0
eraseOne("a") = false
kth(1) = không tồn tại
kth(0) = không tồn tại
kth(-1) = không tồn tại
~~~

Không kiểm tra riêng k = 1 mà bỏ qua k <= 0. Nếu k = 0 đi vào thuật toán chọn khối, điều kiện k <= terminal có thể nhận một từ không hợp lệ ngay tại gốc.

### 19.2. Nhiều bản sao của một từ

Sau ba lần thêm "aa":

~~~text
size() = 3
countExact("aa") = 3
countPrefix("a") = 3

kth(1) = kth(2) = kth(3) = "aa"
countLess("aa") = 0
countLess("aaa") = 3
~~~

Xóa "aa" hai lần vẫn còn một bản sao; xóa lần thứ ba làm mọi số lượng trên nhánh về 0. Lần thứ tư phải thất bại.

Sau khi xóa hết:

~~~text
countPrefix("a") = 0
kth(1) = không tồn tại
~~~

Đường a–a vẫn có thể còn trong vector. Thêm "aa" lại một lần phải khôi phục các đếm thành 1 mà không cần tạo nút mới.

### 19.3. Từ là tiền tố của từ khác

Đa tập:

~~~text
["a", "ab", "abc"]
~~~

Thứ tự phải đúng như trên. Xóa "ab":

~~~text
["a", "abc"]
~~~

Các truy vấn:

~~~text
countExact("ab") = 0
countPrefix("ab") = 1
kth(2) = "abc"
countLess("ab") = 1
~~~

Không xóa cây con của "ab", vì "abc" còn sống.

Nếu chỉ xóa "a" thay cho "ab", phải giữ nguyên đường tới cả hai từ dài hơn, đồng thời đổi terminal["a"] về 0.

### 19.4. Xóa một tiền tố chưa từng là từ

Chỉ thêm "abc", sau đó gọi eraseOne("ab"):

~~~text
kết quả = false
size() vẫn bằng 1
countExact("abc") vẫn bằng 1
countPrefix("ab") vẫn bằng 1
~~~

Ca này phát hiện lỗi dùng “đường đi tồn tại” thay cho “terminal dương” trước khi xóa.

### 19.5. Nhánh cũ số lượng 0 đứng trước nhánh sống

Thêm rồi xóa "a", sau đó thêm "z":

~~~text
kth(1) = "z"
countLess("z") = 0
countPrefix("a") = 0
~~~

Nếu kth ưu tiên nhánh chỉ vì child tồn tại, nó có thể đi vào a và không tìm được terminal. Kích thước khối phải được lấy từ subtree hiện tại.

### 19.6. Từ truy vấn không có trong đa tập

Với ["an", "ant", "bat"]:

~~~text
countLess("a") = 0
countLess("ana") = 1
countLess("az") = 2
countLess("b") = 2
countLess("bath") = 3
countLess("z") = 3
~~~

"ana" không tồn tại nhưng "an" là tiền tố ngắn hơn nó, nên phải được tính. "b" cũng không tồn tại; hai từ bắt đầu bằng a vẫn nhỏ hơn b.

### 19.7. Chuỗi rỗng khi gọi API

Có thể thử trực tiếp:

~~~text
insert("")
insert("")
insert("a")
~~~

Khi ấy:

~~~text
size() = 3
countExact("") = 2
countPrefix("") = 3
countLess("") = 0
countLess("a") = 2

kth(1) = ""
kth(2) = ""
kth(3) = "a"
~~~

Sau eraseOne(""), chỉ còn một bản sao rỗng. optional trả giá trị "" là thành công, khác nullopt.

Đây là kiểm tra cho lớp hỗ trợ, không phải một dòng input hợp lệ trong định dạng token không rỗng của bài mẫu.

### 19.8. Từ dài và lịch sử nhiều nhánh

Các nhóm lớn cần phản ánh giới hạn:

- Một từ rất dài: xác nhận các thao tác không đệ quy theo ký tự.
- Nhiều từ có tiền tố chung dài: kiểm tra countPrefix và việc tạo ít nút hơn tổng độ dài.
- Nhiều từ ít chung tiền tố: gần chặn số nút D + 1, dùng để tính bộ nhớ.
- Thêm từ mới rồi xóa liên tục: trie hiện nhỏ nhưng số nút lịch sử tăng.
- Nhiều từ bắt đầu bằng z: kth và countLess phải quét qua nhiều nhánh trước.
- Nhiều phần tử trùng: kiểm tra k nằm ở giữa một khối terminal lớn.
- Tổng output lớn: tính cả công dựng và in từ, không chỉ thời gian đi trie.

## 20. Xây bộ đối chiếu bằng đa tập đã sắp xếp

Với dữ liệu nhỏ, dùng một vector hoặc map tần suất làm mô hình đơn giản:

~~~text
ADD s:
    thêm một bản sao s

DEL s:
    nếu có s thì xóa đúng một bản sao
    nếu không thì giữ nguyên

Sau khi cần truy vấn:
    tạo danh sách tất cả bản sao và sắp theo từ điển
~~~

Oracle cho từng yêu cầu:

~~~text
COUNT s:
    đếm các phần tử bằng s

PREFIX p:
    đếm các phần tử có ít nhất |p| ký tự
    và các ký tự đầu bằng p

KTH k:
    lấy phần tử vị trí k - 1 nếu 1 <= k <= N

RANK s:
    đếm trực tiếp các phần tử nhỏ hơn s

PKTH p k:
    lọc nhóm tiền tố p, rồi lấy vị trí k - 1
~~~

Cách này chậm hơn trie nhưng dễ hiểu và phù hợp làm chuẩn cho vài chục từ ngắn. Khi tự sinh một chuỗi thao tác, sau mỗi cập nhật có thể so toàn bộ truy vấn mẫu thay vì chỉ so đáp án cuối.

Nếu dùng std::multiset trong oracle, chú ý erase(key) xóa **mọi phần tử bằng key**, còn muốn xóa một bản sao thì tìm iterator rồi erase(iterator). Một oracle xóa sai có thể khiến người học sửa nhầm cài đặt trie vốn đúng.

### 20.1. Các bất biến có thể kiểm tra trực tiếp

Nếu có một phương thức debug truy cập mảng nút, kiểm tra:

~~~text
terminal[v] >= 0
subtree[v] >= 0
subtree[v] = terminal[v] + tổng subtree các con
subtree[root] = kích thước đa tập chuẩn
~~~

Bởi vì không thu hồi nút, các nhánh chết cũng phải thỏa đẳng thức với toàn số lượng 0. Không bỏ qua chúng chỉ vì không xuất hiện trong truy vấn hiện tại.

Không cần chạy một lượt kiểm tra O(Uσ) sau mọi thao tác trong bài nộp lớn. Đây là công cụ phát triển trên dữ liệu nhỏ, không phải phần bắt buộc của mỗi truy vấn.

### 20.2. Các quan hệ giúp phát hiện lỗi

- ADD rồi DEL cùng một từ một lần, khi DEL thành công, phải khôi phục mọi số lượng và kết quả thứ tự ban đầu.
- DEL một từ không tồn tại phải giữ nguyên mọi kết quả.
- Tổng countExact của các nội dung phân biệt bằng size().
- Với mọi tiền tố p, countExact(p) <= countPrefix(p).
- Với các tiền tố p và p + c, countPrefix(p + c) <= countPrefix(p).
- Nếu s = kth(k), thì countLess(s) < k <= countLess(s) + countExact(s).
- Các đáp án kth(1), kth(2), ... không giảm theo từ điển.
- Nếu một từ có e bản sao, các vị trí của nó trong danh sách thứ tự tạo một khối liên tiếp dài e.
- Trong nhóm p, kthWithPrefix(p, k) phải bắt đầu bằng p và trùng kth(countLess(p) + k) khi k hợp lệ.
- Thay thứ tự các thao tác ADD trước khi thực hiện truy vấn, với cùng đa tập cuối, không đổi kết quả.
- Khi thêm một bản sao s, countLess(x) tăng 1 đúng khi s < x.

Các quan hệ này bổ sung cho oracle, không thay thế việc xác nhận toàn bộ yêu cầu. Ví dụ các đáp án kth không giảm chưa chứng minh chúng có đúng số bản sao của từng từ.

## 21. Chẩn đoán lỗi theo biểu hiện

| Biểu hiện | Nguyên nhân nên xem xét |
|---|---|
| Đếm từ đúng nhưng đếm tiền tố thiếu | subtree không được tăng ở mọi nút hoặc không gồm terminal |
| size sai sau cập nhật | Quên cập nhật gốc |
| Thêm trùng không làm đổi kth | Dùng bool kết thúc thay cho tần suất |
| Xóa từ chưa có làm số lượng âm | Giảm trước khi kiểm tra terminal |
| Xóa "a" làm mất "ab" | Cắt nhánh mà không xét cây con |
| kth trả từ dài trước tiền tố ngắn | Duyệt con trước terminal |
| kth sai ở ranh giới khối | Dùng k >= cnt thay cho k > cnt khi bỏ qua, hoặc trộn k 0-based/1-based |
| Rank lớn hơn dự kiến ở từ đang có | Cộng terminal của chính truy vấn, thành số <= thay vì số < |
| Rank thiếu các từ ngắn hơn | Quên cộng terminal trên đường trước khi đi ký tự tiếp |
| Chỉ sai sau xóa hết rồi thêm lại | Nhầm cạnh tồn tại với nhánh sống hoặc khởi tạo lại đếm không đúng |
| PKTH trả sang tiền tố khác | Chưa kiểm tra k <= countPrefix(p) khi đổi sang thứ hạng toàn cục |
| Crash ngẫu nhiên lúc trie lớn dần | Giữ tham chiếu/con trỏ qua vector tái cấp phát |
| MLE dù hiện còn ít từ | Đếm bộ nhớ theo tập sống thay cho số nút lịch sử |
| Sai với từ có ký tự ngoài a-z | Chỉ số alphabet chưa được kiểm tra hoặc mô hình không khớp đề |
| Thứ k phân biệt bị lặp | Dùng subtree bản sao thay cho distinct |
| TLE với alphabet lớn | Quét toàn alphabet ở mỗi ký tự trong rank/kth |

Một lỗi ranh giới quan trọng: nếu một khối có 4 phần tử và k = 4, đáp án vẫn nằm trong khối. Chỉ bỏ qua khi k > 4, không khi k >= 4.

Tại terminal cũng dùng k <= terminal để dừng. Nếu terminal = 2 và k = 2, đó vẫn là bản sao thứ hai của chính từ, chưa phải phần tử ở nhánh con.

## 22. Bài tập thực hành

### 22.1. Đề bài

**Bài 1 — Điền bộ đếm.** Thêm lần lượt:

~~~text
"to", "tea", "ten", "to", "a"
~~~

Điền terminal và subtree ở gốc, các nút "a", "t", "te", "tea", "ten", "to". Viết danh sách tăng dần có đủ bản sao.

**Bài 2 — Xóa có kiểm tra.** Từ đa tập ở bài 1, thực hiện:

~~~text
DEL "te"
DEL "to"
DEL "to"
DEL "to"
~~~

Với mỗi thao tác, ghi thành công/thất bại, size, countExact("to"), countPrefix("t"). Không thu hồi nút.

**Bài 3 — Rank và select có từ trùng.** Quay lại đa tập ban đầu của bài 1. Tính:

~~~text
kth(2)
kth(4)
kth(5)
countLess("to")
countLess("teb")
~~~

Ghi đoạn thứ hạng của mọi bản sao "to", rồi kiểm tra bất đẳng thức rank–select cho k = 5.

**Bài 4 — Nhóm tiền tố.** Vẫn dùng đa tập bài 1, tìm:

~~~text
countPrefix("te")
kthWithPrefix("t", 3)
kthWithPrefix("te", 2)
kthWithPrefix("te", 3)
~~~

Với truy vấn hợp lệ, tính lại bằng offset = countLess(prefix) và kth toàn cục.

**Bài 5 — Đổi sang từ phân biệt.** Với:

~~~text
["a", "a", "ab", "ab", "abc"]
~~~

Tìm phần tử thứ 3 theo bản sao và theo nội dung phân biệt. Khi xóa một bản sao "ab", distinct trên đường có đổi không? Khi xóa bản sao "ab" cuối cùng thì sao?

**Bài 6 — Khoảng từ điển.** Cho đa tập:

~~~text
["a", "an", "an", "ant", "bat", "cat"]
~~~

Đếm số phần tử trong ["an", "bat") và ["an", "bat"], có tính bản sao. Viết công thức chỉ dùng countLess và countExact.

**Bài 7 — Tính bộ nhớ.** Tổng độ dài mọi lần ADD không quá 800 000. Dùng Node có 26 chỉ số int 4 byte và hai bộ đếm int64 8 byte; giả sử sizeof(Node) = 120. Cho chặn số nút và mốc byte của phần tử nút. Nếu mọi từ sau đó đều bị xóa, vector có tự về một nút không?

**Bài 8 — Viết bộ đối chiếu.** Sinh vài chục thao tác ADD, DEL, COUNT, PREFIX, KTH và RANK trên alphabet {a, b}, từ dài tối đa 4. Dùng một danh sách các bản sao đã sắp xếp làm chuẩn. Chọn thêm các ca k = 0, k = N và k = N + 1 sau mỗi cập nhật. Mô tả dữ liệu cần in khi phát hiện khác biệt.

### 22.2. Phần tự đối chiếu

**Bài 1.**

Danh sách:

~~~text
[a, tea, ten, to, to]
~~~

| Nút | terminal | subtree |
|---|---:|---:|
| Gốc | 0 | 5 |
| "a" | 1 | 1 |
| "t" | 0 | 4 |
| "te" | 0 | 2 |
| "tea" | 1 | 1 |
| "ten" | 1 | 1 |
| "to" | 2 | 2 |

**Bài 2.**

| Thao tác | Kết quả | size | countExact("to") | countPrefix("t") |
|---|---|---:|---:|---:|
| DEL "te" | Thất bại | 5 | 2 | 4 |
| DEL "to" | Thành công | 4 | 1 | 3 |
| DEL "to" | Thành công | 3 | 0 | 2 |
| DEL "to" | Thất bại | 3 | 0 | 2 |

"te" có đường đi nhưng terminal bằng 0, nên không thể xóa nó như một từ. Sau khi xóa hết "to", nhánh ấy còn được cấp phát nhưng subtree bằng 0.

**Bài 3.**

~~~text
kth(2) = "tea"
kth(4) = "to"
kth(5) = "to"

countLess("to") = 3
countLess("teb") = 2
~~~

Hai phần tử nhỏ hơn "teb" là "a", "tea"; "ten" lớn hơn vì n > b tại vị trí khác nhau đầu tiên.

Các bản sao "to" nằm ở [4, 5]. Với k = 5:

~~~text
3 < 5 <= 3 + 2
~~~

**Bài 4.**

~~~text
countPrefix("te") = 2
kthWithPrefix("t", 3) = "to"
kthWithPrefix("te", 2) = "ten"
kthWithPrefix("te", 3) = không tồn tại
~~~

countLess("t") = 1 và countLess("te") = 1. Vì thế, hai truy vấn hợp lệ tương ứng kth(4) và kth(3). Không được lấy kth(4) cho truy vấn thứ ba của nhóm "te", vì thứ hạng đó đã sang "to".

**Bài 5.**

Theo bản sao:

~~~text
[a, a, ab, ab, abc]
phần tử thứ 3 = "ab"
~~~

Theo phân biệt:

~~~text
[a, ab, abc]
phần tử thứ 3 = "abc"
~~~

Xóa một trong hai bản sao "ab" không đổi distinct. Xóa bản sao cuối làm distinct giảm 1 ở gốc và các nút trên đường "ab"; "abc" vẫn giữ cây con sống.

**Bài 6.**

~~~text
["an", "bat"):
    countLess("bat") - countLess("an")
    = 4 - 1 = 3

["an", "bat"]:
    countLess("bat") + countExact("bat") - countLess("an")
    = 4 + 1 - 1 = 4
~~~

Khoảng nửa mở gồm hai "an" và một "ant"; khoảng đóng thêm "bat".

**Bài 7.**

~~~text
U <= 800 001
B_nút <= 800 001 × 120
      = 96 000 120 byte
      ≈ 91,55 MiB
~~~

Đây là chặn phần tử theo giả định sizeof. Nếu reserve theo chặn, vùng capacity có thể tương ứng chặn được cấp từ trước. Xóa logic không tự thu hồi các nút, nên vector không tự về kích thước 1.

**Bài 8.**

Khi khác biệt, giữ toàn bộ đoạn thao tác đủ tái hiện, đa tập chuẩn đã sắp, loại truy vấn, tham số, kết quả kỳ vọng và kết quả trie. Nếu kiểm tra được nội bộ, thêm nút tiền tố và terminal/subtree nơi bất biến thất bại.

Bộ đối chiếu phải xóa đúng một bản sao. Không dùng một tập hợp bỏ qua trùng lặp hoặc một thao tác xóa toàn bộ các giá trị bằng nhau để làm chuẩn cho đa tập.

## 23. Tài liệu đọc thêm

- [OI Wiki — Trie](https://oiwiki-en-ospp20.netlify.app/string/trie/): cách biểu diễn đường tiền tố và tra từ.
- [UCF — Tries and deletion](https://www.cs.ucf.edu/~dmarino/ucf/transparency/cop3502/lec/Tries-Sean.pdf): các tình huống xóa từ có tần suất và từ chia sẻ đường.
- [Trie — Lexicographic sorting](https://en.wikipedia.org/wiki/Trie): liên hệ giữa duyệt tiền thứ tự theo nhãn con và thứ tự từ điển.
- [cppreference — vector::emplace_back](https://en.cppreference.com/cpp/container/vector/emplace_back): quy tắc tái cấp phát và mất hiệu lực tham chiếu.

Bộ đếm cây con là cầu nối giữa trie và truy vấn thứ tự: nó cho biết có bao nhiêu phần tử trong một khối có chung tiền tố. Giữ đúng đẳng thức subtree = terminal + tổng các con, xét từ kết thúc trước các nhánh và xác định rõ có tính bản sao hay không là cơ sở để đếm, xóa, rank và kth cùng hoạt động nhất quán.
