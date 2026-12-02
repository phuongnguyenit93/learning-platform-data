# Chi phí theo độ dài khóa và kích thước bảng chữ cái

**Trie** (*prefix tree*) lưu các khóa chuỗi theo đường đi qua từng ký tự. Mỗi cạnh biểu diễn một ký tự; đường từ gốc tới một nút biểu diễn một tiền tố (*prefix*). Vì vậy, tìm kiếm một khóa thường đi qua từng ký tự của khóa, thay vì so sánh toàn bộ khóa với nhiều khóa khác như trong cây tìm kiếm hoặc bảng băm.

Để phân tích chi phí trie chính xác, cần phân biệt ba đại lượng:

- **L**: độ dài của khóa hoặc truy vấn, tính theo đơn vị ký tự mà trie sử dụng.
- **σ**: kích thước bảng chữ cái (*alphabet size*), tức số ký hiệu có thể xuất hiện.
- **N**: số nút thực tế trong trie, tương ứng với số tiền tố phân biệt được lưu.

Thời gian tìm kiếm thường là O(L) khi mỗi bước chọn cạnh con trong O(1). Nhưng bộ nhớ có thể là O(Nσ) nếu mỗi nút cấp phát một mảng con cho toàn bộ bảng chữ cái, hoặc gần O(N) cạnh nếu chỉ lưu những nhánh thực sự tồn tại. Do đó, **kích thước bảng chữ cái ảnh hưởng mạnh tới cách biểu diễn và bộ nhớ, dù số bước đi theo một khóa vẫn chủ yếu phụ thuộc độ dài khóa**.

Bài thuộc chương **Trie và chỉ mục chuỗi** của học phần cấu trúc dữ liệu. Ta sẽ so sánh mảng con trực tiếp, bảng băm con và cấu trúc con có thứ tự; phân tích tìm kiếm, chèn, xóa, truy vấn tiền tố; rồi đối chiếu trie với hash table và cây tìm kiếm.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt độ dài khóa L, kích thước bảng chữ cái σ và số nút trie N.
- Giải thích vì sao tìm kiếm một khóa trong trie thường tốn O(L), không phụ thuộc trực tiếp vào số lượng khóa K.
- Tính bộ nhớ của cách lưu con bằng mảng đặc và bằng bảng băm thưa.
- Phân tích chi phí khi mỗi nút dùng mảng, hash map hoặc map có thứ tự.
- Mô tả chi phí insert, search, delete, prefix search và liệt kê các khóa cùng tiền tố.
- Giải thích ảnh hưởng của alphabet lớn, Unicode, chuẩn hóa và đơn vị ký tự.
- So sánh trie với hash table, sorted array và balanced BST.
- Chọn biểu diễn trie phù hợp với alphabet, mật độ nhánh, workload và giới hạn bộ nhớ.

## 1. Ba đại lượng không nên nhầm lẫn

Giả sử lưu các từ:

~~~text
to, tea, ted, ten, in, inn
~~~

Trie dùng chung các tiền tố. Những từ bắt đầu bằng `te` chia sẻ hai cạnh đầu tiên; `in` và `inn` chia sẻ cạnh `i -> n`.

~~~text
(root)
  ├── t
  │   ├── o*
  │   └── e
  │       ├── a*
  │       ├── d*
  │       └── n*
  └── i
      └── n*
          └── n*
~~~

Dấu * đánh dấu nút kết thúc một khóa. Nút biểu diễn một tiền tố chưa chắc là một khóa hoàn chỉnh: chẳng hạn `te` là tiền tố của `tea`, `ted` và `ten` nhưng không nhất thiết được đánh dấu terminal.

### Độ dài khóa L

L là số ký hiệu phải đi qua cho một khóa. Với khóa `ten`, L=3 nếu trie đi theo ký tự Unicode code point hoặc ký tự ASCII đơn giản.

Trong phân tích thuật toán, L thường là độ dài truy vấn đang xét. Nếu tất cả khóa có độ dài tối đa L_max, ta có thể dùng L_max làm cận cho một thao tác.

### Kích thước bảng chữ cái σ

σ là số ký hiệu có thể xuất hiện tại mỗi vị trí:

- Chữ thường tiếng Anh: σ=26.
- Chữ cái ASCII: tối đa 128 mã, hoặc 256 giá trị byte nếu lưu byte.
- Byte UTF-8: σ=256 giá trị có thể có.
- Unicode code point: miền ký hiệu lớn hơn một triệu giá trị có thể, tùy quy ước loại trừ surrogate và ký tự chưa gán.

Không phải mỗi nút đều có đủ σ nhánh. Gọi d_v là số con thực tế tại nút v; luôn có d_v ≤ σ.

### Số nút N và số khóa K

N là số nút được tạo bởi các tiền tố phân biệt, tính cả root. Nếu lưu K khóa có tổng độ dài ký hiệu là M, thì:

\[
N\le 1+M.
\]

Dấu bằng đạt được trong trường hợp gần như không có tiền tố chung giữa các khóa. Nếu nhiều khóa chia sẻ prefix dài, N nhỏ hơn đáng kể.

N không nhất thiết bằng K: một nút có thể là tiền tố của nhiều khóa, và một nút terminal có thể đồng thời có con.

## 2. Tại sao tìm kiếm thường là O(L)?

Để tìm khóa `word`, bắt đầu ở root rồi lần lượt theo từng ký hiệu:

1. Đọc ký tự đầu tiên.
2. Tìm cạnh tương ứng trong tập con của nút hiện tại.
3. Đi tới nút con.
4. Lặp lại cho tới khi hết L ký tự.
5. Kiểm tra nút cuối có được đánh dấu terminal hay không.

Nếu mỗi lần tìm cạnh tốn O(1), tổng thời gian là:

\[
T_{\text{search}}(L)=O(L).
\]

Chi phí này không tăng theo K chỉ vì có thêm nhiều khóa trong trie. Nếu các khóa dài tối đa L, đường tìm kiếm vẫn chỉ đi qua tối đa L cạnh.

### Vì sao vẫn phải kiểm tra terminal?

Giả sử trie lưu `carpet`. Đường `c -> a -> r` tồn tại, nhưng nếu không có khóa `car` được chèn thì nút `r` chưa chắc terminal. Truy vấn `car` có thể đi hết đường mà vẫn không phải khóa có trong tập.

Do đó, tìm kiếm chính xác cần hai điều kiện:

- Tồn tại đường đi cho toàn bộ ký hiệu của khóa.
- Nút cuối được đánh dấu kết thúc khóa.

Kiểm tra prefix khác với kiểm tra exact key: prefix chỉ cần đường đi tồn tại, không bắt buộc nút cuối terminal.

## 3. Biểu diễn A: mảng con đặc (dense child array)

Nếu alphabet cố định và nhỏ, mỗi nút có thể lưu một mảng σ vị trí con. Với alphabet chữ thường tiếng Anh, ánh xạ `a -> 0`, `b -> 1`, ..., `z -> 25`.

Ví dụ:

~~~text
Alphabet a-z:
children[0]  = child_for_a
children[1]  = child_for_b
...
children[17] = child_for_r
...
children[25] = child_for_z

Nếu cạnh không tồn tại, slot tương ứng là `None`.
~~~

Mỗi ký tự được đổi thành chỉ số rồi truy cập trực tiếp:

\[
child=children[index(character)].
\]

Nếu phép ánh xạ ký tự sang index là O(1), tra một cạnh là O(1) worst-case. Vì vậy:

- Search: O(L).
- Insert: O(Lσ) worst-case nếu mỗi nút mới phải khởi tạo mảng σ slot; với alphabet cố định như 26 chữ cái, σ là hằng số nên thường viết O(L).
- Delete: O(L) để đi tới khóa và gỡ các liên kết trên đường đi; nếu implementation chủ động xóa/khởi tạo lại toàn bộ slot của từng mảng con, chi phí thu hồi có thể thêm O(Lσ).
- Duyệt mọi nhánh của một nút: O(σ), kể cả các vị trí rỗng nếu phải quét toàn bộ mảng.

### Bộ nhớ của mảng đặc

Mỗi nút cấp σ ô con, dù chỉ có một hoặc hai nhánh thực sự tồn tại. Với N nút:

\[
S_{\text{dense}}=O(N\sigma).
\]

Ví dụ, nếu σ=26 và mỗi nút chỉ có trung bình 2 cạnh thực tế, phần lớn ô con vẫn là `None`. Mảng đặc có thể nhanh và đơn giản nhưng lãng phí bộ nhớ khi trie thưa.

Lưu ý: chi phí khởi tạo một mảng σ slot mới là O(σ) trong mô hình thông thường. Vì thế, phát biểu insert O(L) thường ngầm giả định σ cố định hoặc chi phí cấp phát mảng con được xem là hằng số.

### Khi nào phù hợp?

- Alphabet nhỏ, cố định, chẳng hạn 26 chữ cái.
- Nhiều nút có mật độ con cao.
- Muốn truy cập cạnh nhanh và dự đoán được.
- Bộ nhớ đủ lớn để cấp σ slot cho mỗi nút.

Với Unicode code point, cấp hơn một triệu slot cho mỗi nút là không thực tế; mảng đặc chỉ phù hợp khi ký hiệu đã được ánh xạ về một alphabet nhỏ.

## 4. Biểu diễn B: bảng băm con (sparse hash map)

Thay vì cấp σ slot, mỗi nút chỉ lưu những cạnh đang tồn tại:

~~~text
Node "c":
children = {
    "a": node_a,
    "o": node_o,
    "u": node_u
}
~~~

Mỗi nút có d_v entry, trong đó d_v là số con thực tế. Tra cạnh bằng hash map thường có thời gian O(1) kỳ vọng/amortized theo số cạnh của nút.

Vì vậy, dưới giả định hash map hoạt động bình thường:

- Search: O(L) kỳ vọng.
- Insert: O(L) kỳ vọng.
- Delete: O(L) kỳ vọng để tìm và dọn đường đi.
- Duyệt các con: O(d_v) tại một nút, không phải O(σ).

Một bảng băm có thể có trường hợp xấu khi va chạm hash nhiều; khi cần cận worst-case xác định, phải xem hợp đồng của cấu trúc map cụ thể. Không nên trình bày O(1) kỳ vọng như một bảo đảm worst-case cho mọi triển khai.

### Bộ nhớ của bảng băm thưa

Một trie dạng cây có N nút thì có đúng N−1 cạnh nếu không tính root như một cạnh. Mỗi cạnh lưu một ký hiệu và tham chiếu tới nút con:

\[
S_{\text{sparse}}=O(N+E)=O(N),
\]

với E=N−1.

Cận O(N) mô tả số nút và số cạnh; trong thực tế còn có overhead của dictionary/hash table tại từng nút, dung lượng bucket dư, object header và tham chiếu. Mỗi dictionary rỗng cũng có thể có chi phí riêng nếu implementation tạo nó cho mọi lá.

### Khi nào phù hợp?

- Alphabet lớn hoặc thay đổi.
- Trie thưa, mỗi nút chỉ có ít nhánh thực tế.
- Cần thêm ký hiệu mà không cấp phát lại mảng lớn.
- Chấp nhận chi phí hash table và độ phức tạp bộ nhớ của nhiều map nhỏ.

## 5. Biểu diễn C: map con có thứ tự

Một số ứng dụng cần duyệt các nhánh theo thứ tự ký tự để liệt kê từ điển. Khi đó mỗi nút có thể dùng balanced map hoặc cấu trúc con đã sắp xếp.

Nếu d_v là số con tại nút v:

- Tìm cạnh bằng balanced map: O(log d_v).
- Chèn/xóa cạnh: O(log d_v).
- Duyệt các con theo thứ tự: O(d_v).

Trên một đường dài L, chi phí tìm kiếm bị chặn bởi:

\[
O\left(\sum_{v\text{ trên đường đi}}\log(d_v+1)\right)
\le O(L\log(\sigma+1)).
\]

Nếu dùng sorted array thay cho balanced map, binary search cạnh tốn O(log d_v), nhưng chèn một con mới có thể phải dịch O(d_v) phần tử. Vì vậy cần phân biệt chi phí tìm cạnh và chi phí cập nhật cấu trúc con.

### So sánh ba cách lưu con

| Biểu diễn | Tìm một cạnh | Chi phí thao tác theo khóa dài L | Bộ nhớ cấu trúc con |
|---|---:|---:|---:|
| Mảng đặc σ slot | O(1) worst-case | O(L) search; O(Lσ) insert nếu phải khởi tạo slot mới | O(Nσ) |
| Hash map thưa | O(1) kỳ vọng | O(L) kỳ vọng | O(N+E), có hash overhead |
| Balanced map | O(log d_v) | O(L log(σ+1)) | O(N+E) cộng metadata |
| Sorted array con | O(log d_v) | O(L log(σ+1)) | O(N+E); insert có thể O(d_v) |

Nếu chỉ cần exact lookup và alphabet nhỏ, mảng đặc đơn giản. Nếu alphabet lớn và trie thưa, hash map thường tiết kiệm bộ nhớ. Nếu cần liệt kê theo thứ tự hoặc muốn cận tìm cạnh có cấu trúc, map có thứ tự là lựa chọn đáng cân nhắc.

## 6. Chi phí insert và delete

### Insert

Chèn một khóa dài L:

1. Bắt đầu tại root.
2. Với mỗi ký hiệu, tìm cạnh tương ứng.
3. Nếu cạnh chưa tồn tại, tạo nút con.
4. Đi tiếp tới cuối khóa.
5. Đánh dấu nút cuối là terminal và lưu payload nếu có.

Thời gian:

- Dense array: O(L) worst-case.
- Sparse hash map: O(L) kỳ vọng.
- Ordered child map: O(L log(σ+1)) worst-case theo cận đơn giản.

Số nút mới được tạo phụ thuộc số prefix chưa tồn tại, không nhất thiết bằng L. Nếu khóa mới chia sẻ prefix dài với khóa cũ, chỉ cần tạo phần suffix còn thiếu.

### Delete

Xóa một khóa:

1. Đi theo toàn bộ đường ký tự.
2. Nếu đường không tồn tại hoặc nút cuối không terminal, không xóa gì.
3. Bỏ đánh dấu terminal và payload.
4. Đi ngược đường đã đi; xóa nút con nếu nó không terminal và không còn con.
5. Dừng khi gặp nút còn được dùng bởi một khóa khác.

Chi phí đi và dọn đường tối đa O(L) nếu thao tác cạnh O(1), hoặc O(L log σ) với ordered map. Không được xóa toàn bộ prefix chung: ví dụ xóa `car` không được làm mất `cart`.

Trong implementation Python ở phần sau, thao tác delete giữ một danh sách đường đi gồm tối đa L cạnh, nên dùng O(L) bộ nhớ phụ trợ. Có thể dùng đệ quy thay cho danh sách này, nhưng khi đó call stack cũng có thể sâu O(L).

### Vì sao cần terminal riêng?

Một nút có thể vừa kết thúc một khóa vừa có con. Ví dụ chèn cả `car` và `cart`: nút `r` phải terminal nhưng vẫn giữ cạnh `t`. Khi xóa `car`, nút `r` vẫn phải tồn tại để biểu diễn prefix của `cart`.

## 7. Chi phí truy vấn prefix và liệt kê kết quả

Trie được thiết kế đặc biệt tốt cho truy vấn prefix.

### Kiểm tra một prefix có đường đi hay không

`starts_with(prefix)` chỉ cần đi qua L ký hiệu. Nếu mọi cạnh tồn tại, trả về True:

\[
T_{\text{prefix-exists}}=O(L).
\]

Không cần nút cuối terminal.

### Liệt kê tất cả khóa bắt đầu bằng prefix

Đầu tiên, đi từ root tới nút biểu diễn prefix trong O(L). Sau đó duyệt cây con bên dưới nút đó để tìm các nút terminal.

Gọi:

- V_p: số nút được thăm trong cây con prefix.
- R: tổng số ký hiệu cần xuất ra trong tất cả khóa kết quả.

Chi phí có thể mô tả:

\[
O(L+V_p+R).
\]

V_p phụ thuộc kích thước cây con; R là chi phí tạo/ghi kết quả. Nếu có rất nhiều khóa cùng prefix, không thể trả tất cả trong O(L) vì bản thân output đã lớn.

Nếu chỉ muốn **đếm** số khóa có prefix, có thể lưu metadata `subtree_terminal_count` ở mỗi nút. Khi insert/delete, cập nhật bộ đếm trên đường đi; truy vấn prefix sau khi tìm nút có thể trả count trong O(L). Đổi lại, mỗi cập nhật phải duy trì metadata và kiểm tra tính nhất quán.

### Liệt kê theo thứ tự từ điển

Nếu children là mảng theo alphabet đã sắp hoặc ordered map, duyệt con theo thứ tự ký hiệu sẽ tạo thứ tự từ điển theo quy ước so sánh đã chọn. Với hash map thông thường, thứ tự duyệt không được mặc định là thứ tự từ điển; cần sắp các cạnh hoặc dùng cấu trúc có thứ tự.

## 8. Số nút và bộ nhớ theo tổng độ dài khóa

Giả sử có K khóa và tổng độ dài là:

\[
M=\sum_{j=1}^{K}|key_j|.
\]

Mỗi ký tự có thể tạo tối đa một nút mới, nên:

\[
N\le 1+M.
\]

Nếu các khóa chia sẻ nhiều prefix, N giảm. Vì vậy bộ nhớ không chỉ phụ thuộc số lượng khóa K; nó phụ thuộc cấu trúc prefix chung.

### Ví dụ chia sẻ prefix

Tập A:

~~~text
car
cart
care
careful
~~~

Các khóa chia sẻ prefix `car`, nên phần đầu của đường đi chỉ lưu một lần.

Tập B:

~~~text
ax
by
cz
du
~~~

Các khóa chia sẻ ít prefix hơn; số nút có thể gần tổng số ký tự cộng một.

### Công thức bộ nhớ gần đúng

Với sparse trie:

\[
S=O(N+E+K_{\text{payload}}),
\]

trong đó E=N−1 và K_payload là phần lưu terminal/payload (nếu payload có kích thước riêng). Nếu bỏ qua payload, cận cấu trúc là O(N).

Với dense trie:

\[
S=O(N\sigma).
\]

Hai công thức này cho thấy cùng một tập khóa có thể dùng lượng bộ nhớ rất khác tùy cách biểu diễn children. Một alphabet lớn khiến dense trie đắt hơn rất nhiều, kể cả khi mỗi nút chỉ có một hoặc hai nhánh.

## 9. Ảnh hưởng của kích thước bảng chữ cái σ

σ ảnh hưởng tới trie ở ít nhất bốn khía cạnh:

1. **Số slot nếu dùng dense array:** mỗi nút cần σ vị trí.
2. **Số nhánh có thể có:** d_v không vượt σ.
3. **Chi phí duyệt con:** dense array có thể quét σ slot; sparse map duyệt d_v entry.
4. **Chi phí chuẩn hóa/mapping ký hiệu:** alphabet lớn có thể cần mã hóa ký hiệu thành ID hoặc dùng hash map.

### Ví dụ so sánh

Giả sử N=1.000.000 nút:

| Alphabet | σ | Số slot dense theo cấp bậc |
|---|---:|---:|
| Chữ thường a-z | 26 | 26.000.000 |
| Byte | 256 | 256.000.000 |
| Unicode code point (xấp xỉ miền scalar) | hơn 1.000.000 | Hơn 1.000.000.000.000 |

Bảng chỉ đếm số vị trí con lý thuyết, chưa nhân kích thước một tham chiếu và chưa tính overhead. Nó minh họa vì sao dense array không phù hợp với alphabet rất lớn.

Trong thực tế, trie Unicode thường dùng map thưa, radix tree, byte-oriented trie hoặc một cách mã hóa ký hiệu khác. Không nên cấp mảng con theo toàn bộ miền Unicode cho mỗi nút.

## 10. Unicode: “độ dài ký tự” được tính như thế nào?

Với văn bản, L không phải lúc nào cũng là số ký tự mà người dùng nhìn thấy.

Một chuỗi Unicode có thể được đo theo:

- **Byte:** số byte trong encoding như UTF-8.
- **Code point:** số mã Unicode trong chuỗi.
- **Grapheme cluster:** đơn vị gần với ký tự hiển thị mà người dùng cảm nhận.

Một chữ có dấu có thể được biểu diễn bằng một code point dựng sẵn hoặc một chữ cái cộng dấu kết hợp. Hai chuỗi nhìn giống nhau có thể có biểu diễn code point khác nhau.

Do đó, trước khi chèn/tìm kiếm, ứng dụng thường cần xác định:

- Có chuẩn hóa Unicode (ví dụ NFC) hay không.
- Có chuyển chữ hoa/thường (case folding) hay không.
- So sánh theo byte, code point hay grapheme.
- Có loại bỏ dấu, khoảng trắng hoặc dấu câu hay không.
- Quy tắc collation/ngôn ngữ nào được áp dụng.

### Độ phức tạp theo byte và theo code point

Nếu trie đi theo byte UTF-8, L là số byte; một ký tự hiển thị có thể chiếm nhiều cạnh. Nếu trie đi theo code point, L là số code point. Cả hai vẫn có thời gian O(L) theo đơn vị được chọn, nhưng L có giá trị khác nhau.

Không được so sánh hiệu năng hai implementation mà không nói rõ chúng dùng cùng đơn vị ký hiệu và cùng chính sách chuẩn hóa.

## 11. Đường nén (radix trie) và ảnh hưởng tới chi phí

Trie cơ bản có thể tạo nhiều nút chỉ có một con. **Radix tree** hoặc **compressed trie** nén một chuỗi cạnh đơn thành một nhãn cạnh dài hơn.

Ví dụ:

~~~text
Trie thường:

(root) - c - a - r - t

Radix trie:

(root) - "cart"
~~~

Nén đường đơn làm giảm số node object và pointer, nhất là khi khóa dài và chia sẻ ít nhánh. Tuy nhiên, khi đi qua một cạnh mang nhãn dài, cần so sánh một đoạn ký tự:

- Thời gian tìm kiếm vẫn O(L) vì tổng số ký hiệu được kiểm tra trên đường đi không vượt quá độ dài khóa cộng phần so sánh thất bại.
- Bộ nhớ nút giảm; nhãn cạnh phải lưu chuỗi hoặc slice/offset.
- Split một cạnh khi chèn khóa mới có thể cần tạo nút phân nhánh và chia nhãn.
- Xóa có thể gộp các nút một-con để tiếp tục nén.

Radix trie thay đổi layout và số nút, nhưng không làm mất vai trò của L. Kích thước alphabet vẫn ảnh hưởng cấu trúc lưu các nhánh tại nút phân nhánh.

## 12. Đối chiếu trie với hash table và balanced BST

| Cấu trúc | Exact lookup | Prefix query | Thứ tự từ điển | Bộ nhớ |
|---|---|---|---|---|
| Trie | O(L) với cạnh O(1) | Tự nhiên, O(L + phần cây con/output) | Có nếu duyệt children có thứ tự | Phụ thuộc N, σ và cách lưu con |
| Hash table | O(L) kỳ vọng để hash/so sánh chuỗi | Không tự nhiên; thường phải quét khóa | Không tự nhiên | O(K) entry cộng key/payload |
| Balanced BST theo chuỗi | O(L log K) theo cận so sánh chuỗi | Có thể dùng range/prefix bound | Có qua inorder | O(K) nút cộng key/payload |
| Sorted array | O(L log K) cho binary search chuỗi | Có thể binary search cận prefix | Có sẵn | O(K) entry cộng key/payload |

Trie không nhất thiết ít bộ nhớ hơn hash table. Một khóa dài có thể tạo nhiều nút và cạnh. Trie thường đáng giá khi workload có nhiều prefix query, autocomplete, routing theo tiền tố hoặc chia sẻ prefix lớn.

Hash table thường phù hợp khi chủ yếu cần exact lookup và không cần truy vấn prefix. Balanced BST hoặc sorted array hữu ích khi cần thứ tự toàn cục và range query theo khóa.

## 13. Cài đặt Trie thưa bằng Python

Ví dụ sau dùng dictionary cho children. Đây là lựa chọn thưa: một nút chỉ lưu các ký tự có cạnh thực sự.

~~~python
from __future__ import annotations


_MISSING = object()


class TrieNode:
    def __init__(self):
        self.children: dict[str, TrieNode] = {}
        self.value: object = _MISSING


class Trie:
    def __init__(self):
        self.root = TrieNode()

    def _walk(self, text: str) -> TrieNode | None:
        node = self.root

        for char in text:
            node = node.children.get(char)
            if node is None:
                return None

        return node

    def insert(self, word: str, value: object = True) -> None:
        node = self.root

        for char in word:
            child = node.children.get(char)
            if child is None:
                child = TrieNode()
                node.children[char] = child
            node = child

        node.value = value

    def contains(self, word: str) -> bool:
        node = self._walk(word)
        return node is not None and node.value is not _MISSING

    def starts_with(self, prefix: str) -> bool:
        return self._walk(prefix) is not None

    def get(self, word: str, default=None):
        node = self._walk(word)
        if node is None or node.value is _MISSING:
            return default
        return node.value

    def delete(self, word: str) -> bool:
        node = self.root
        path: list[tuple[TrieNode, str, TrieNode]] = []

        for char in word:
            child = node.children.get(char)
            if child is None:
                return False

            path.append((node, char, child))
            node = child

        if node.value is _MISSING:
            return False

        node.value = _MISSING

        # Chỉ xóa nút không terminal và không còn con.
        for parent, char, child in reversed(path):
            if child.value is not _MISSING or child.children:
                break
            del parent.children[char]

        return True


trie = Trie()
trie.insert("car", 1)
trie.insert("cart", 2)
trie.insert("care", 3)

assert trie.contains("car")
assert trie.contains("cart")
assert not trie.contains("ca")
assert trie.starts_with("ca")
assert trie.get("care") == 3

assert trie.delete("car")
assert not trie.contains("car")
assert trie.contains("cart")
assert trie.contains("care")
~~~

### Đọc mã theo bất biến

- `children` chỉ chứa các cạnh thực sự tồn tại; không cấp σ slot cho mỗi nút.
- `value` dùng sentinel `_MISSING` để phân biệt “không phải khóa” với payload hợp lệ là `None`.
- `_walk` chỉ kiểm tra đường đi; nó không tự khẳng định nút cuối terminal.
- `contains` kiểm tra cả đường đi và terminal marker.
- `starts_with` chỉ cần đường đi tồn tại.
- `delete` bỏ terminal marker trước, rồi chỉ prune nút không còn payload và không có con.

Ví dụ xóa `car` nhưng vẫn giữ `cart` và `care`. Các nút prefix chung không bị xóa khi còn được khóa khác sử dụng.

Khóa rỗng (chuỗi độ dài 0) được biểu diễn bằng chính root: chèn khóa rỗng đánh dấu root là terminal; `starts_with("")` luôn đúng, còn exact lookup chuỗi rỗng phụ thuộc root có terminal hay không.

## 14. Ước lượng chi phí theo workload

Không có một cách biểu diễn trie tốt nhất cho mọi workload. Hãy xem các câu hỏi sau:

| Workload | Lựa chọn thường phù hợp | Lý do |
|---|---|---|
| Alphabet nhỏ, lookup/insert nhiều | Dense array | Tra cạnh O(1), layout đơn giản |
| Alphabet lớn, trie thưa | Sparse hash map | Chỉ lưu cạnh tồn tại |
| Cần liệt kê prefix theo thứ tự | Ordered child map hoặc sorted children | Duyệt nhánh theo thứ tự |
| Khóa dài, nhiều chuỗi một-con | Radix/compressed trie | Giảm node và pointer |
| Chủ yếu exact lookup, không cần prefix | Hash table | Ít cấu trúc prefix riêng |
| Cần thứ tự toàn cục và range query | Balanced BST hoặc sorted index | Hỗ trợ thứ tự khóa |

### Mật độ nhánh quan trọng hơn σ đơn thuần

Hai trie có cùng σ có thể có bộ nhớ rất khác nếu d_v khác nhau:

- Trie A có nhiều nút với d_v gần σ; dense array có thể hợp lý.
- Trie B có hàng triệu nút nhưng mỗi nút chỉ có 1–2 con; sparse map thường tiết kiệm hơn.

Một chỉ số trực giác là tỷ lệ lấp đầy:

\[
\rho=\frac{E}{N\sigma}.
\]

Với trie dạng cây, E=N−1, nên tỷ lệ này thường rất thấp khi σ lớn. Dense array phải dành chỗ cho những cạnh không tồn tại; sparse representation chỉ giữ E cạnh.

ρ không tự quyết định lựa chọn vì còn có kích thước con trỏ, overhead hash map, cache locality và chi phí cấp phát. Nhưng nó giúp nhận ra trường hợp dense array lãng phí rõ rệt.

## 15. Các lỗi thường gặp

1. **Nhầm L với K:** độ dài khóa L quyết định số ký tự đi qua; K là số khóa được lưu.
2. **Nhầm σ với N:** σ là alphabet size; N là số prefix/node thực tế.
3. **Nói trie luôn O(L) mà không nêu cách lưu children:** dense array cho O(1) worst-case; hash map thường O(1) kỳ vọng; ordered map O(log d).
4. **Bỏ qua terminal marker:** có đường đi chưa có nghĩa khóa đầy đủ tồn tại.
5. **Dùng dense array cho Unicode:** mỗi nút sẽ cần quá nhiều slot.
6. **Cho rằng sparse map không có overhead:** dictionary/hash table có bucket dư và metadata riêng.
7. **Quên prefix chung làm giảm số nút:** N phụ thuộc các prefix phân biệt, không chỉ số khóa.
8. **Xóa cả nhánh khi xóa một khóa:** có thể làm mất khóa khác dùng chung prefix.
9. **Nhầm exact search với prefix search:** exact search cần terminal; prefix search chỉ cần đường đi.
10. **Cho rằng trie tự trả kết quả prefix trong O(L):** cần duyệt cây con hoặc có metadata đếm được duy trì.
11. **Quên chi phí output:** liệt kê k khóa dài tổng cộng R ký hiệu ít nhất phải tốn Ω(R).
12. **Mặc định hash map luôn O(1) worst-case:** cần nói rõ kỳ vọng/amortized và giả định hashing.
13. **Mặc định hash map duyệt theo từ điển:** thứ tự duyệt không phải hợp đồng từ điển.
14. **Không xác định đơn vị Unicode:** byte, code point và grapheme có thể cho L khác nhau.
15. **Bỏ qua chuẩn hóa Unicode:** chuỗi nhìn giống nhau có thể có biểu diễn khác.
16. **Quên chi phí nén radix:** ít node hơn nhưng phải so sánh nhãn cạnh và split/merge nhãn khi cập nhật.
17. **Dùng trie cho exact lookup mà không so sánh workload:** hash table có thể gọn hơn nếu không cần prefix.
18. **Bỏ qua payload:** lưu record/value lớn có thể chiếm phần lớn bộ nhớ, vượt xa chi phí node.

## 16. Bài tập tự kiểm tra

**Câu 1.** Phân biệt L, σ, N và K trong phân tích trie. Đại lượng nào chủ yếu quyết định số bước của exact search?

**Câu 2.** Một trie lưu 10.000 khóa, mỗi khóa dài tối đa 20 ký hiệu. Vì sao exact search không cần duyệt 10.000 khóa?

**Câu 3.** Với N=100.000 nút và σ=26, dense array cần cấp bao nhiêu slot con theo cận đơn giản? Chưa tính byte và overhead.

**Câu 4.** Một trie có N nút và là cây liên thông. Có bao nhiêu cạnh? Vì sao sparse child map lưu O(N) cạnh?

**Câu 5.** Khi nào hash map con cho thời gian O(L) kỳ vọng? Vì sao không nên gọi đó là worst-case bảo đảm?

**Câu 6.** Nếu mỗi nút dùng balanced map, cận đơn giản cho search khóa dài L là gì?

**Câu 7.** Trie có đường đi cho `car` nhưng nút `r` không terminal. `contains("car")` và `starts_with("car")` trả gì?

**Câu 8.** Khi xóa `car` khỏi trie có `car`, `cart` và `care`, vì sao không được xóa nút `r`?

**Câu 9.** Để liệt kê mọi khóa bắt đầu bằng prefix p, ngoài O(|p|) tìm nút prefix còn phải tính đến những chi phí nào?

**Câu 10.** Vì sao dense array có thể nhanh nhưng tốn bộ nhớ khi σ lớn và d_v nhỏ?

**Câu 11.** Hai chuỗi Unicode nhìn giống nhau nhưng dùng cách mã hóa dấu khác nhau. Điều gì cần làm trước khi đưa chúng vào trie nếu muốn xem là cùng khóa?

**Câu 12.** So sánh trie và hash table khi workload chỉ có exact lookup với workload có nhiều prefix query.

**Câu 13.** Radix trie giảm loại overhead nào? Vì sao thời gian vẫn phụ thuộc tổng số ký hiệu L?

**Câu 14.** Nếu muốn đếm số khóa có prefix trong O(L), metadata nào có thể lưu ở mỗi nút và phải cập nhật khi nào?

### Gợi ý đáp án

1. L là độ dài khóa/truy vấn; σ là số ký hiệu có thể có; N là số prefix/nút phân biệt; K là số khóa terminal. Exact search chủ yếu đi qua L ký hiệu.
2. Search đi theo đúng một đường ký tự từ root, không so sánh lần lượt với từng khóa. Nếu mỗi cạnh được tra O(1), thời gian là O(L).
3. **2.600.000 slot** (100.000 × 26).
4. **N−1 cạnh**, vì cây liên thông có N nút có đúng N−1 cạnh. Sparse map chỉ lưu cạnh tồn tại nên O(N).
5. Mỗi ký tự được tra trong hash map với chi phí O(1) kỳ vọng/amortized theo giả định hashing bình thường; va chạm xấu có thể làm chi phí lớn hơn.
6. \(O(L\log(\sigma+1))\) theo cận đơn giản, hoặc tổng \(O(\sum \log(d_v+1))\) trên các nút của đường đi.
7. `contains("car")` trả False vì chưa terminal; `starts_with("car")` trả True vì đường đi tồn tại.
8. Nút `r` vẫn là prefix và có con `t`, `e` cho các khóa `cart` và `care`; chỉ bỏ terminal marker của `car`.
9. Số nút được duyệt trong cây con, số khóa kết quả và tổng độ dài output; có thể mô tả O(L+V_p+R).
10. Mỗi nút dành σ slot kể cả vị trí rỗng; khi σ lớn và chỉ có ít cạnh thực tế, phần lớn bộ nhớ bị lãng phí.
11. Chuẩn hóa Unicode theo chính sách như NFC và xác định quy tắc case folding/collation trước khi insert/search.
12. Hash table thường hợp cho exact lookup; trie tự nhiên hỗ trợ prefix, autocomplete và duyệt theo tiền tố nhưng có thể tốn node/pointer hơn.
13. Radix trie gộp các đường một-con, giảm số node và pointer; vẫn phải so sánh các ký hiệu trên nhãn cạnh nên tổng công việc phụ thuộc L.
14. Lưu số terminal trong cây con (`subtree_terminal_count`); cập nhật dọc đường insert/delete và đọc sau khi đi tới nút prefix.

## Ghi nhớ

Độ dài khóa **L**, kích thước alphabet **σ**, số nút prefix **N** và số khóa **K** là các đại lượng khác nhau. Với cách tra cạnh O(1), exact search/insert/delete trên một khóa dài L thường O(L), nhưng cách lưu children quyết định bộ nhớ và chi phí thực tế.

Dense array cho O(1) worst-case mỗi cạnh nhưng cần O(Nσ) slot. Sparse hash map chỉ lưu cạnh thực tế, có O(L) thời gian kỳ vọng và O(N+E)=O(N) cấu trúc cạnh, đổi lại có hash-table overhead. Ordered child map cho cận O(L log(σ+1)) và hỗ trợ duyệt nhánh theo thứ tự. Trie có prefix query tự nhiên; liệt kê kết quả còn phải duyệt cây con và trả output.

Với alphabet lớn hoặc Unicode, tránh cấp mảng con theo toàn bộ miền ký hiệu; chọn map thưa, radix trie hoặc cách mã hóa alphabet phù hợp. Luôn xác định đơn vị độ dài (byte, code point hay grapheme), chính sách chuẩn hóa và terminal marker. Hãy chọn biểu diễn theo **mật độ nhánh, kích thước alphabet, workload prefix và ngân sách bộ nhớ**, không chỉ dựa vào độ phức tạp O(L).
