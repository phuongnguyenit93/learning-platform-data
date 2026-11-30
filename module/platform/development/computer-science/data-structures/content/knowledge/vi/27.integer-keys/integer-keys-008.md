# x-fast trie, y-fast trie và ý tưởng kết hợp tiền tố với bảng băm

**x-fast trie** và **y-fast trie** là các cấu trúc dữ liệu cho khóa số nguyên trong một miền hữu hạn, đặc biệt hữu ích khi cần tìm **predecessor** hoặc **successor** nhanh. x-fast trie lưu các tiền tố của khóa trong bảng băm theo từng độ sâu. Nhờ tính đơn điệu của tiền tố, nó tìm được tiền tố dài nhất của khóa truy vấn bằng tìm kiếm nhị phân trong O(log w) lần tra bảng băm kỳ vọng, với w là số bit của khóa. Đổi lại, mỗi khóa có thể đóng góp tới w tiền tố nên bộ nhớ là O(nw). y-fast trie giảm bộ nhớ bằng cách chỉ lưu một tập đại diện thưa trong x-fast trie, còn các khóa được giữ trong những bucket nhỏ dùng cây tìm kiếm cân bằng; từ đó đạt O(n) bộ nhớ kỳ vọng trong khi giữ thời gian predecessor/successor O(log w) kỳ vọng.

Bài thuộc chương **Khóa số nguyên** của module **COMPUTER_SCIENCE_DATA_STRUCTURES**. Module xây nền tảng cấu trúc dữ liệu qua mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị, đồng thời phân tích bất biến cùng chi phí thời gian/bộ nhớ để chọn cấu trúc phù hợp. Trong bài này, ta đi từ binary trie đến bảng băm tiền tố của x-fast trie, tìm hiểu jump pointers và danh sách lá có thứ tự, sau đó kết hợp x-fast trie với bucket để tạo y-fast trie. Ví dụ Python minh họa một chỉ mục tiền tố tĩnh và cách phân bucket; phần cập nhật động được giải thích bằng thuật toán và các bất biến cần duy trì.

## 1. Bài toán predecessor và successor

Cho tập S gồm các khóa số nguyên phân biệt. Ngoài việc hỏi một khóa có thuộc tập hay không, nhiều thuật toán cần tìm phần tử gần nhất theo thứ tự:

- **Predecessor(x):** khóa lớn nhất trong S nhỏ hơn x.
- **Successor(x):** khóa nhỏ nhất trong S lớn hơn x.
- **Minimum:** khóa nhỏ nhất trong S.
- **Maximum:** khóa lớn nhất trong S.

Ví dụ với S = {3, 8, 14, 21, 27}:

| Truy vấn | Kết quả |
| --- | --- |
| predecessor(14) | 8 |
| successor(14) | 21 |
| predecessor(4) | 3 |
| successor(25) | 27 |
| predecessor(3) | Không có |
| successor(27) | Không có |

Balanced BST trả lời predecessor/successor trong O(log n), với n là số khóa. Khi khóa là số nguyên trong miền U = 2^w, x-fast và y-fast trie khai thác trực tiếp w bit của khóa để đạt O(log w), tương đương O(log log U), theo kỳ vọng.

Các truy vấn này xuất hiện trong lập lịch, quản lý khoảng số, định vị giá trị gần nhất, chỉ mục dữ liệu nguyên và các thuật toán cần tìm phần tử đứng ngay trước hoặc sau một khóa.

## 2. Miền khóa và biểu diễn bằng w bit

Giả sử miền khóa là:

\[
U=\{0,1,\ldots,2^w-1\}.
\]

Mỗi khóa có biểu diễn nhị phân đúng w bit, kể cả các bit 0 ở đầu. Ta gọi w là độ rộng khóa và U là số giá trị có thể biểu diễn.

Ví dụ w = 4:

| Khóa | Biểu diễn 4-bit |
| ---: | --- |
| 3 | 0011 |
| 5 | 0101 |
| 10 | 1010 |
| 14 | 1110 |

Nếu khóa thuộc miền [L,H], có thể đổi sang miền không dấu bằng offset:

\[
x'=x-L,\qquad U=H-L+1,\qquad w=\lceil\log_2 U\rceil.
\]

Phải kiểm tra x nằm trong [L,H] trước khi lấy offset. Việc mã hóa cần bảo toàn thứ tự số: nếu khóa âm hoặc dùng biểu diễn signed cố định, hãy chọn một phép biến đổi nhất quán để thứ tự bit tương ứng với thứ tự số nguyên.

Trong phân tích, n là số khóa đang lưu, còn w là số bit của miền. Hai đại lượng khác nhau: tập có thể chỉ chứa vài trăm khóa nhưng khóa vẫn rộng 64 bit.

## 3. Binary trie: cây theo từng bit

Binary trie biểu diễn mỗi khóa bằng một đường đi từ gốc xuống lá. Mỗi mức đọc một bit:

- Bit 0 đi theo nhánh 0.
- Bit 1 đi theo nhánh 1.
- Sau w mức, ta đến lá đại diện cho khóa.

Ví dụ với w = 3 và tập {1, 3, 4, 6}:

~~~text
                    root
                   /    \
                  0      1
                 / \    / \
                0   1  0   1
                |   |  |   |
               ... ... ... ...
                001 011 100 110
                 1   3   4   6
~~~

Các khóa chia sẻ những tiền tố giống nhau sẽ đi chung một đoạn đường. Trie chỉ cần tạo một node cho mỗi tiền tố phân biệt, không tạo lại node chung cho từng khóa.

Tìm kiếm một khóa đi qua tối đa w mức nên tốn O(w). Chèn và xóa cũng phải cập nhật đường đi tối đa w mức. x-fast trie giữ ý tưởng trie nhưng bổ sung bảng băm để kiểm tra nhanh sự tồn tại của tiền tố ở một độ sâu bất kỳ.

## 4. Tiền tố và tính đơn điệu theo độ sâu

Với khóa x có biểu diễn w bit, tiền tố độ dài d là d bit đầu tiên, trong đó 0 <= d <= w. Có thể biểu diễn tiền tố dưới dạng số nguyên:

\[
prefix_d(x)=x\gg(w-d).
\]

Quy ước d = 0 là tiền tố rỗng của root; d = w là toàn bộ khóa.

Ví dụ x = 13, w = 4, biểu diễn 1101:

| Độ sâu d | Tiền tố | Giá trị |
| ---: | --- | ---: |
| 0 | Rỗng | 0 |
| 1 | 1 | 1 |
| 2 | 11 | 3 |
| 3 | 110 | 6 |
| 4 | 1101 | 13 |

Nếu tiền tố độ dài d tồn tại trong trie thì mọi tiền tố ngắn hơn của nó cũng tồn tại. Ngược lại, nếu tiền tố độ dài d không tồn tại, không thể có khóa nào mang một tiền tố dài hơn bắt đầu bằng đúng chuỗi bit đó.

Do đó, với một khóa truy vấn x, predicate “tiền tố d bit của x tồn tại” có dạng đúng liên tiếp rồi sai liên tiếp khi d tăng. Tính đơn điệu này cho phép dùng binary search trên độ sâu thay vì kiểm tra tuần tự cả w mức.

## 5. x-fast trie lưu bảng băm theo từng độ sâu

x-fast trie duy trì một bảng băm cho mỗi độ sâu:

\[
T[0],T[1],\ldots,T[w].
\]

T[d] chứa tất cả tiền tố độ dài d đang xuất hiện trên đường tới ít nhất một khóa trong tập. Mỗi khóa đóng góp tối đa một tiền tố ở mỗi mức.

Ví dụ thêm khóa 1101:

| Bảng | Tiền tố được lưu |
| --- | --- |
| T[0] | Rỗng (root) |
| T[1] | 1 |
| T[2] | 11 |
| T[3] | 110 |
| T[4] | 1101 |

Nếu một tiền tố đã được khóa khác sử dụng, nó chỉ xuất hiện một lần trong bảng tương ứng. Entry của bảng băm trỏ tới node trie đại diện cho tiền tố đó.

Có thể triển khai bằng một hash table cho mỗi độ sâu hoặc một hash table chung với khóa ghép (d, prefix). Điều quan trọng là độ sâu phải là một phần của định danh: cùng giá trị số nhưng khác độ dài bit là hai tiền tố khác nhau.

Tra cứu một tiền tố trong bảng băm tốn O(1) kỳ vọng. Tuy nhiên, kiểm tra lần lượt tất cả w độ sâu vẫn tốn O(w). x-fast trie dùng binary search để giảm số lần tra bảng xuống O(log w).

## 6. Tìm tiền tố dài nhất bằng binary search

Với khóa truy vấn x, định nghĩa:

\[
P(d)=\text{“prefix}_d(x)\text{ có trong }T[d]\text{”}.
\]

Nếu P(d) đúng thì P(j) đúng với mọi j < d. Nếu P(d) sai thì P(j) sai với mọi j > d. Ví dụ:

~~~text
Độ sâu:  0  1  2  3  4  5  6  7  8
P(d):    1  1  1  1  0  0  0  0  0
                  ^
          tiền tố dài nhất tồn tại ở d = 3
~~~

Binary search tìm ranh giới giữa mức tồn tại và mức không tồn tại bằng O(log w) lần tra bảng băm. Mỗi lần tra là O(1) kỳ vọng, nên tổng thời gian kỳ vọng là O(log w).

Nếu mức dài nhất là d = w, toàn bộ khóa x tồn tại. Nếu d < w, tiền tố tiếp theo của x không tồn tại; x không phải khóa đã lưu. Với truy vấn predecessor/successor, node ở tiền tố dài nhất cho biết nhánh nào bị thiếu và nhánh anh em nào chứa các khóa gần x.

## 7. Lá có thứ tự và jump pointers

Để tìm predecessor/successor sau khi xác định tiền tố dài nhất, x-fast trie thường giữ thêm:

- Danh sách liên kết đôi giữa các lá theo thứ tự khóa tăng dần.
- Với mỗi node nội bộ, con trỏ tới lá nhỏ nhất và lá lớn nhất trong cây con.
- Các con trỏ này thường được gọi là min-leaf/max-leaf hoặc jump pointers.

~~~text
Các lá theo thứ tự khóa:

3 <-> 5 <-> 10 <-> 14 <-> 21

Mỗi node nội bộ:
- min_leaf: lá nhỏ nhất trong cây con
- max_leaf: lá lớn nhất trong cây con
~~~

Danh sách liên kết giúp lấy lá đứng trước hoặc sau một lá đã biết trong O(1). Min/max leaf giúp nhảy trực tiếp tới biên của một cây con mà không phải đi tiếp từng bit.

Khi chèn hoặc xóa, các con trỏ min/max và liên kết lá phải được cập nhật cùng với các bảng tiền tố. Nếu chỉ cập nhật hash table mà quên jump pointers, truy vấn predecessor/successor có thể trả kết quả sai hoặc phải duyệt nhiều node.

## 8. Truy vấn predecessor và successor trong x-fast trie

Giả sử x không có trong trie. Tìm tiền tố dài nhất p của x ở độ sâu d < w. Nhánh ứng với bit tiếp theo của x bị thiếu; nhánh đối diện phải tồn tại vì node p có ít nhất một khóa bên dưới.

Có hai trường hợp:

1. Bit tiếp theo của x là 0: nhánh 0 bị thiếu, nhánh 1 tồn tại. Mọi khóa trong nhánh 1 đều lớn hơn x. Lá nhỏ nhất của nhánh 1 là successor gần nhất; predecessor là lá đứng ngay trước nó trong danh sách liên kết.
2. Bit tiếp theo của x là 1: nhánh 1 bị thiếu, nhánh 0 tồn tại. Mọi khóa trong nhánh 0 đều nhỏ hơn x. Lá lớn nhất của nhánh 0 là predecessor gần nhất; successor là lá đứng ngay sau nó.

Nếu x đã tồn tại, ta đến lá x và lấy predecessor/successor trực tiếp từ hai liên kết lá. Nếu x nhỏ hơn khóa nhỏ nhất hoặc lớn hơn khóa lớn nhất, một phía của kết quả là không có.

Ví dụ với S = {2, 5, 9, 14} và truy vấn x = 7:

~~~text
2 <-> 5 <-> 9 <-> 14

predecessor(7) = 5
successor(7)   = 9
~~~

Việc tìm tiền tố tốn O(log w) kỳ vọng; lấy nhánh đối diện, min/max leaf và lá kề tốn O(1). Vì vậy predecessor/successor có O(log w) thời gian kỳ vọng.

## 9. Chèn và xóa trong x-fast trie

Khi chèn khóa x:

1. Kiểm tra x chưa tồn tại.
2. Tạo các node tiền tố còn thiếu trên đường từ độ sâu 1 tới w.
3. Thêm mỗi tiền tố vào bảng băm ở độ sâu tương ứng.
4. Tạo lá cho x và nối lá vào danh sách lá có thứ tự.
5. Cập nhật min-leaf/max-leaf trên các node thuộc đường đi và các node bị ảnh hưởng.

Có tối đa w tiền tố, nên số lần cập nhật bảng băm và node là O(w) kỳ vọng.

Khi xóa khóa x:

1. Tìm lá x và gỡ nó khỏi danh sách liên kết.
2. Đi ngược đường từ lá lên root.
3. Xóa tiền tố ở một độ sâu chỉ khi node tương ứng không còn khóa nào bên dưới.
4. Prune các node rỗng và cập nhật min-leaf/max-leaf của các tổ tiên.

Xóa cũng chạm tối đa w mức nên có O(w) thời gian kỳ vọng. Bảng băm phải loại bỏ đúng những tiền tố không còn được khóa nào sử dụng; nếu xóa tiền tố dùng chung, các khóa còn lại sẽ không thể tìm thấy.

Các bất biến chính:

- Mỗi khóa đang có có đúng một lá.
- T[d] chứa chính xác các tiền tố độ dài d của những khóa đang có.
- Tiền tố tồn tại kéo theo mọi tiền tố ngắn hơn tồn tại.
- Mọi node nội bộ có min-leaf/max-leaf đúng.
- Danh sách lá chứa tất cả khóa đúng một lần theo thứ tự tăng dần.

## 10. Độ phức tạp và giới hạn bộ nhớ của x-fast trie

Gọi n là số khóa và w là số bit mỗi khóa.

| Thao tác | Chi phí |
| --- | --- |
| Membership qua bảng lá | O(1) kỳ vọng |
| Tìm tiền tố dài nhất | O(log w) kỳ vọng |
| Predecessor/successor | O(log w) kỳ vọng |
| Insert | O(w) kỳ vọng |
| Delete | O(w) kỳ vọng |
| Bộ nhớ | O(nw) |

Mỗi khóa có tối đa w tiền tố. Vì vậy số entry tiền tố tối đa O(nw); các lá và liên kết lá chỉ cần thêm O(n) bộ nhớ.

Bộ nhớ O(nw) là nhược điểm lớn. Với n = 1.000.000 khóa và w = 64, có thể có hàng chục triệu entry tiền tố, chưa tính overhead của hash table, node và con trỏ. x-fast trie phù hợp khi thời gian predecessor quan trọng và bộ nhớ phụ cho tiền tố chấp nhận được.

Các cận thời gian là kỳ vọng vì thao tác bảng băm có O(1) kỳ vọng. Nếu hash table suy giảm do va chạm bất lợi, thời gian thực tế có thể cao hơn.

## 11. Vì sao y-fast trie ra đời?

y-fast trie giữ tốc độ truy vấn của x-fast trie nhưng giảm số khóa phải đưa vào bảng tiền tố.

Ý tưởng:

- Chọn một tập khóa đại diện thưa từ tập dữ liệu.
- Chỉ lưu các đại diện trong x-fast trie.
- Phân chia các khóa còn lại thành những bucket theo thứ tự giữa các đại diện.
- Mỗi bucket lưu khóa thật trong balanced BST hoặc cấu trúc có thứ tự tương đương.

Nếu chỉ lưu khoảng n/w đại diện, số entry tiền tố của x-fast trie là:

\[
O((n/w)\cdot w)=O(n).
\]

Các bucket chứa tổng cộng O(n) khóa, nên tổng bộ nhớ kỳ vọng là O(n), thay vì O(nw) như x-fast trie lưu mọi khóa.

Đổi lại, một truy vấn sau khi tìm được bucket còn phải tìm bên trong bucket. Nếu bucket có kích thước kỳ vọng O(w), balanced BST xử lý bước này trong O(log w).

## 12. Bucket và đại diện trong y-fast trie

Một cách hình dung là mỗi bucket chứa một đoạn khóa liên tiếp theo thứ tự. Đại diện có thể được chọn là khóa lớn nhất của bucket trong mô hình minh họa:

~~~text
X-fast trie lưu các đại diện:

       rep 18             rep 31
          |                  |
          v                  v
Bucket A: 3, 5, 10, 14, 18
Bucket B: 21, 27, 31
~~~

Trong thiết kế ngẫu nhiên tiêu biểu, mỗi khóa được chọn làm đại diện với xác suất xấp xỉ 1/w. Khoảng cách giữa các đại diện có phân phối hình học, nên kích thước bucket kỳ vọng là O(w).

Bucket thường dùng balanced BST để hỗ trợ tìm kiếm, chèn và xóa. X-fast trie chỉ giữ các đại diện, giúp tìm bucket có thể chứa khóa truy vấn.

Cần phân biệt mô hình minh họa và triển khai động: việc chọn mẫu ngẫu nhiên, xử lý khóa đại diện và tái cân bằng bucket phải được thiết kế nhất quán. Không thể chỉ bỏ bớt khóa khỏi x-fast trie mà không có cấu trúc bucket thay thế.

## 13. Truy vấn predecessor và successor trong y-fast trie

Với khóa truy vấn x:

1. Dùng x-fast trie trên các đại diện để tìm đại diện đầu tiên không nhỏ hơn x, hoặc đại diện gần x ở phía trước.
2. Xác định bucket chứa khoảng khóa tương ứng.
3. Tìm vị trí của x trong balanced BST của bucket.
4. Nếu bucket có predecessor/successor cục bộ, trả kết quả đó.
5. Nếu truy vấn nằm ngoài biên bucket, lấy phần tử lớn nhất của bucket trước hoặc nhỏ nhất của bucket sau.

x-fast trie dùng O(log w) kỳ vọng để tìm đại diện. Bucket có O(w) khóa kỳ vọng nên balanced BST tìm trong O(log w). Tổng thời gian predecessor/successor vẫn là:

\[
O(\log w)=O(\log\log U)
\]

kỳ vọng, với U = 2^w.

Nếu dùng mảng đã sắp xếp cho bucket tĩnh, binary search cũng mất O(log w), nhưng chèn/xóa giữa mảng có thể tốn O(w) do dịch phần tử. y-fast trie động thường dùng cây tìm kiếm cân bằng để giữ chi phí cập nhật logarithmic.

## 14. Chèn, xóa và tái cân bằng bucket trong y-fast trie

Khi chèn khóa x:

1. Dùng x-fast trie của đại diện để tìm bucket liên quan.
2. Chèn x vào balanced BST của bucket.
3. Theo quy tắc lấy mẫu, quyết định x có trở thành đại diện hay không.
4. Nếu bucket bị chia, tạo bucket mới và cập nhật các đại diện tương ứng trong x-fast trie.

Khi xóa:

1. Tìm bucket chứa x và xóa x khỏi cây cục bộ.
2. Nếu x là đại diện, cập nhật hoặc chọn đại diện thay thế.
3. Nếu bucket quá nhỏ theo quy tắc tái cân bằng, gộp với bucket lân cận hoặc điều chỉnh ranh giới.
4. Cập nhật x-fast trie nếu tập đại diện thay đổi.

Bất biến cần duy trì:

- Các bucket phân hoạch tập khóa theo thứ tự; một khóa thuộc đúng một bucket.
- Các khóa trong mỗi bucket được lưu theo thứ tự.
- Đại diện trong x-fast trie khớp với ranh giới bucket theo quy ước đã chọn.
- Kích thước bucket có kỳ vọng O(w) theo cơ chế lấy mẫu.
- Mọi thay đổi đại diện đều được phản ánh trong x-fast trie.

Các chi tiết split/merge và cách xử lý đại diện phụ thuộc biến thể y-fast trie. Bảo đảm O(log w) kỳ vọng dựa trên quy tắc lấy mẫu và phân phối kích thước bucket, không phải do mọi bucket luôn có đúng w khóa.

## 15. Độ phức tạp của y-fast trie

| Thao tác | Thời gian kỳ vọng |
| --- | --- |
| Membership | O(log w) qua đại diện và bucket |
| Predecessor | O(log w) |
| Successor | O(log w) |
| Insert | O(log w) |
| Delete | O(log w) |
| Bộ nhớ | O(n) |

Vì chỉ khoảng n/w khóa được lưu trong x-fast trie, số tiền tố là O(n). Các bucket giữ n khóa và cần O(n) bộ nhớ. Do đó tổng bộ nhớ kỳ vọng O(n).

So sánh:

| Tiêu chí | x-fast trie | y-fast trie |
| --- | --- | --- |
| Khóa lưu trong x-fast trie | Tất cả n khóa | Khoảng n/w đại diện |
| Số entry tiền tố | O(nw) | O(n) kỳ vọng |
| Cấu trúc bucket | Không cần | Balanced BST cỡ O(w) kỳ vọng |
| Predecessor/successor | O(log w) kỳ vọng | O(log w) kỳ vọng |
| Insert/delete | O(w) kỳ vọng | O(log w) kỳ vọng |
| Bộ nhớ | O(nw) | O(n) kỳ vọng |

## 16. Ví dụ Python: chỉ mục tiền tố x-fast tĩnh

Đoạn mã sau minh họa các thành phần cốt lõi của một chỉ mục tiền tố tĩnh:

- Một dict cho mỗi độ sâu.
- Mỗi tiền tố lưu khóa nhỏ nhất/lớn nhất trong nhóm và khóa lân cận bên ngoài nhóm.
- Binary search trên độ sâu để tìm tiền tố dài nhất.
- Khi nhánh tiếp theo bị thiếu, dùng biên của nhóm tiền tố để trả predecessor/successor.

Đây là mô hình tĩnh để học cách tổ chức tiền tố và truy vấn. Nó không triển khai insert/delete động, node trie có con trỏ min/max cập nhật tăng dần hay danh sách liên kết mutable của một thư viện x-fast trie hoàn chỉnh.

~~~python
class StaticXFastIndex:
    def __init__(self, keys, width):
        if type(width) is not int or width < 1:
            raise ValueError("width phải là số nguyên >= 1")

        raw = list(keys)
        if any(type(key) is not int for key in raw):
            raise TypeError("Khóa phải là số nguyên")

        self.width = width
        self.universe_size = 1 << width
        self.keys = sorted(set(raw))

        if any(not 0 <= key < self.universe_size for key in self.keys):
            raise ValueError("Khóa nằm ngoài miền biểu diễn")

        # levels[d][prefix] = (min_key, max_key, before, after)
        self.levels = [{} for _ in range(width + 1)]
        count_keys = len(self.keys)

        for depth in range(width + 1):
            groups = {}

            for index, key in enumerate(self.keys):
                prefix = 0 if depth == 0 else key >> (width - depth)
                if prefix not in groups:
                    groups[prefix] = [index, index]
                else:
                    groups[prefix][1] = index

            for prefix, (first, last) in groups.items():
                self.levels[depth][prefix] = (
                    self.keys[first],
                    self.keys[last],
                    self.keys[first - 1] if first > 0 else None,
                    self.keys[last + 1]
                    if last + 1 < count_keys else None,
                )

    def contains(self, key):
        if type(key) is not int or not 0 <= key < self.universe_size:
            return False
        return key in self.levels[self.width]

    def _longest_prefix_depth(self, key):
        low = 0
        high = self.width

        while low < high:
            depth = (low + high + 1) // 2
            prefix = key >> (self.width - depth)
            if prefix in self.levels[depth]:
                low = depth
            else:
                high = depth - 1

        return low

    def predecessor_successor(self, key):
        if type(key) is not int:
            raise TypeError("Khóa truy vấn phải là số nguyên")
        if not self.keys:
            return None, None
        if key < 0:
            return None, self.keys[0]
        if key >= self.universe_size:
            return self.keys[-1], None

        depth = self._longest_prefix_depth(key)
        prefix = 0 if depth == 0 else key >> (self.width - depth)
        minimum, maximum, before, after = self.levels[depth][prefix]

        # Tiền tố đủ w bit nghĩa là khóa đã tồn tại.
        if depth == self.width:
            return before, after

        next_bit = (key >> (self.width - depth - 1)) & 1

        if next_bit == 0:
            # Nhánh 0 bị thiếu: nhóm hiện tại nằm hoàn toàn bên phải key.
            return before, minimum

        # Nhánh 1 bị thiếu: nhóm hiện tại nằm hoàn toàn bên trái key.
        return maximum, after


xfast = StaticXFastIndex([3, 5, 10, 14], width=4)
assert xfast.contains(5)
assert not xfast.contains(6)
assert xfast.predecessor_successor(6) == (5, 10)
assert xfast.predecessor_successor(10) == (5, 14)
assert xfast.predecessor_successor(0) == (None, 3)
assert xfast.predecessor_successor(15) == (14, None)
~~~

Với n khóa, việc tạo các bảng tiền tố cần tối đa O(nw) bản ghi và O(nw) thời gian sau khi sắp xếp khóa. Mỗi truy vấn predecessor/successor thực hiện O(log w) lần tra dict kỳ vọng. Bản tĩnh dùng thông tin biên nhóm đã dựng trước để minh họa jump tới lá lân cận.

## 17. Ví dụ Python: mô hình y-fast tĩnh với bucket

Ta có thể minh họa cách y-fast giảm số tiền tố bằng cách chia khóa đã sắp xếp thành bucket kích thước tối đa w, lấy khóa cuối mỗi bucket làm đại diện, rồi xây chỉ mục x-fast trên các đại diện.

Khi truy vấn:
- Tìm đại diện đầu tiên không nhỏ hơn khóa cần tìm.
- Chọn bucket tương ứng.
- Binary search bên trong bucket.
- Nếu vị trí nằm ngoài bucket, lấy phần tử ở bucket liền trước hoặc liền sau.

~~~python
from bisect import bisect_left


class StaticYFastIndex:
    def __init__(self, keys, width):
        if type(width) is not int or width < 1:
            raise ValueError("width phải là số nguyên >= 1")

        raw = list(keys)
        if any(type(key) is not int for key in raw):
            raise TypeError("Khóa phải là số nguyên")

        universe_size = 1 << width
        self.keys = sorted(set(raw))
        if any(not 0 <= key < universe_size for key in self.keys):
            raise ValueError("Khóa nằm ngoài miền biểu diễn")

        self.width = width
        self.universe_size = universe_size
        self.bucket_size = max(1, width)

        self.buckets = [
            self.keys[i:i + self.bucket_size]
            for i in range(0, len(self.keys), self.bucket_size)
        ]
        self.representatives = [bucket[-1] for bucket in self.buckets]
        self.rep_to_bucket = {
            representative: index
            for index, representative in enumerate(self.representatives)
        }
        self.directory = StaticXFastIndex(self.representatives, width)

    def _bucket_index(self, key):
        if not self.buckets:
            return None

        if key in self.rep_to_bucket:
            return self.rep_to_bucket[key]

        _, next_representative = self.directory.predecessor_successor(key)

        if next_representative is None:
            return len(self.buckets) - 1

        return self.rep_to_bucket[next_representative]

    def contains(self, key):
        if type(key) is not int or not 0 <= key < self.universe_size:
            return False
        if not self.buckets:
            return False
        bucket_index = self._bucket_index(key)
        bucket = self.buckets[bucket_index]
        position = bisect_left(bucket, key)
        return position < len(bucket) and bucket[position] == key

    def predecessor_successor(self, key):
        if type(key) is not int:
            raise TypeError("Khóa truy vấn phải là số nguyên")
        if not self.keys:
            return None, None
        if key < 0:
            return None, self.keys[0]
        if key >= self.universe_size:
            return self.keys[-1], None

        bucket_index = self._bucket_index(key)
        bucket = self.buckets[bucket_index]
        position = bisect_left(bucket, key)

        if position > 0:
            predecessor = bucket[position - 1]
        elif bucket_index > 0:
            predecessor = self.buckets[bucket_index - 1][-1]
        else:
            predecessor = None

        if position < len(bucket):
            successor = bucket[position]
        elif bucket_index + 1 < len(self.buckets):
            successor = self.buckets[bucket_index + 1][0]
        else:
            successor = None

        # Nếu key đúng bằng một phần tử, trả láng giềng nghiêm ngặt.
        if position < len(bucket) and bucket[position] == key:
            position += 1
            if position < len(bucket):
                successor = bucket[position]
            elif bucket_index + 1 < len(self.buckets):
                successor = self.buckets[bucket_index + 1][0]
            else:
                successor = None

        return predecessor, successor


yfast = StaticYFastIndex(
    [3, 5, 10, 14, 18, 21, 27, 31],
    width=5,
)
assert yfast.contains(10)
assert not yfast.contains(11)
assert yfast.predecessor_successor(17) == (14, 18)
assert yfast.predecessor_successor(19) == (18, 21)
assert yfast.predecessor_successor(18) == (14, 21)
assert yfast.predecessor_successor(0) == (None, 3)
assert yfast.predecessor_successor(31) == (27, None)

empty_yfast = StaticYFastIndex([], width=4)
assert not empty_yfast.contains(0)
assert empty_yfast.predecessor_successor(0) == (None, None)
~~~

Đây là mô hình tĩnh dùng mảng đã sắp xếp trong bucket để dễ quan sát việc giảm số đại diện. Nó không cài đặt random sampling hoặc insert/delete động; một y-fast trie động dùng balanced BST cho bucket và cập nhật đại diện khi bucket split/merge. Trong mô hình tĩnh này, bucket có tối đa w khóa, số đại diện O(n/w), và chỉ mục tiền tố trên đại diện dùng O(n) bản ghi.

## 18. So sánh với balanced BST, van Emde Boas và giả định word-RAM

| Cấu trúc | Predecessor/successor | Insert/delete | Bộ nhớ | Ghi chú |
| --- | --- | --- | --- | --- |
| Sorted array | O(log n) | O(n) | O(n) | Tốt cho tập tĩnh |
| Balanced BST | O(log n) | O(log n) | O(n) | Tổng quát, dễ dùng |
| x-fast trie | O(log w) kỳ vọng | O(w) kỳ vọng | O(nw) | Truy vấn nhanh, tốn tiền tố |
| y-fast trie | O(log w) kỳ vọng | O(log w) kỳ vọng | O(n) kỳ vọng | Giảm bộ nhớ bằng bucket |
| van Emde Boas | O(log w) | O(log w) | O(U) bản chuẩn | Có thể quá tốn miền |

vEB tree cũng khai thác miền khóa nguyên và đạt O(log w) cho các thao tác có thứ tự, nhưng bản chuẩn dùng O(U) bộ nhớ. x-fast/y-fast thay đổi trade-off bằng cách dùng bảng băm tiền tố và bucket để phụ thuộc nhiều hơn vào n.

Các cận O(1) kỳ vọng của hash table và O(log w) của x-fast/y-fast thường dựa trên mô hình word-RAM: khóa w-bit vừa trong một từ máy hoặc một số từ cố định, phép dịch bit/mask được xem là O(1), và hash table có thời gian tra cứu O(1) kỳ vọng. Nếu w lớn hơn word size W, tạo hoặc hash một tiền tố có thể cần O(ceil(w/W)) thời gian. Khi đó cần cộng chi phí xử lý khóa nhiều từ thay vì áp dụng nguyên xi cận word-RAM.

## 19. Lỗi thường gặp và cách kiểm tra

| Sai lầm | Hậu quả | Cách tránh |
| --- | --- | --- |
| Nhầm w với U | Phân tích sai số mức và bộ nhớ | U = 2^w; w là số bit |
| Chỉ tạo một hash table nhưng không phân biệt độ sâu | Hai tiền tố khác độ dài có thể bị coi là một | Dùng T[d] hoặc khóa ghép (d,prefix) |
| Quên tính đơn điệu của tiền tố | Không biết vì sao binary search hợp lệ | Chứng minh tiền tố dài kéo theo tiền tố ngắn |
| Tìm tiền tố xong nhưng không lưu min/max leaf | Không nhảy nhanh tới predecessor/successor | Duy trì jump pointers và danh sách lá |
| Không cập nhật prefix khi insert/delete | Bảng băm phản ánh sai tập khóa | Cập nhật tối đa w mức |
| Xóa prefix còn được khóa khác dùng | Khóa còn lại không tìm thấy | Chỉ prune node khi subtree rỗng |
| Dùng x-fast cho n lớn mà bỏ qua O(nw) space | Bộ nhớ tăng mạnh | Ước lượng n*w entry trước khi chọn |
| Đưa mọi khóa vào x-fast trong y-fast | Mất lợi ích giảm bộ nhớ | Chỉ lưu mẫu đại diện |
| Bucket tăng không giới hạn | Truy vấn cục bộ không còn O(log w) | Duy trì bucket cỡ O(w) kỳ vọng |
| Không xử lý biên bucket | Predecessor/successor bị thiếu | Kiểm tra bucket trước/sau |
| Coi ví dụ bucket tĩnh là y-fast động hoàn chỉnh | Hiểu nhầm bảo đảm cập nhật | Phân biệt demo tĩnh với sampling/split/merge động |
| Bỏ qua word size | Đánh giá thấp chi phí big integer | Tính số từ cần cho khóa và tiền tố |

Kiểm thử nên bao gồm tập rỗng, tập một khóa, truy vấn ngoài min/max, truy vấn đúng khóa, truy vấn nằm giữa hai khóa, các khóa chia sẻ tiền tố dài, xóa làm một tiền tố biến mất, và split/merge bucket. Với tập nhỏ, hãy dùng sorted list làm oracle để so sánh kết quả predecessor/successor sau mỗi thao tác.

## 20. Quy trình lựa chọn và câu hỏi tự kiểm tra

Khi chọn cấu trúc predecessor cho khóa số nguyên:

1. **Xác định miền:** khóa nằm trong [0,2^w) hay cần offset từ [L,H]?
2. **Đo n và w:** tính cả số khóa thực tế và số bit của miền.
3. **Xác định truy vấn:** chỉ membership hay cần predecessor/successor thường xuyên?
4. **Đánh giá x-fast:** O(log w) query, O(w) update và O(nw) bộ nhớ kỳ vọng.
5. **Đánh giá y-fast:** O(log w) query/update và O(n) bộ nhớ kỳ vọng nhờ bucket cỡ O(w).
6. **Duy trì tiền tố:** mọi khóa phải có các prefix cần thiết ở từng độ sâu.
7. **Duy trì lá:** cập nhật min/max leaf và danh sách liên kết khi thay đổi tập.
8. **Duy trì bucket:** mỗi khóa thuộc đúng một bucket; đại diện trong x-fast trie phải khớp với ranh giới bucket.
9. **Kiểm tra word size:** nếu khóa lớn hơn một từ máy, cộng chi phí tạo và hash tiền tố.
10. **Đối chiếu baseline:** so sánh với balanced BST hoặc sorted array trên workload thật.

### Câu hỏi tự kiểm tra

1. Predecessor và successor được định nghĩa thế nào?
2. Vì sao x-fast trie cần biểu diễn khóa bằng w bit cố định?
3. T[d] lưu loại thông tin gì?
4. Vì sao sự tồn tại của tiền tố có tính đơn điệu theo độ sâu?
5. Binary search trên độ sâu giúp giảm số lần tra bảng từ O(w) xuống O(log w) thế nào?
6. Jump pointer và danh sách lá giải quyết vấn đề gì?
7. Vì sao x-fast trie dùng O(nw) bộ nhớ?
8. Insert/delete trong x-fast trie phải cập nhật những thành phần nào?
9. y-fast trie giảm số tiền tố phải lưu bằng cách nào?
10. Vì sao bucket của y-fast trie cần kích thước O(w) kỳ vọng?
11. Truy vấn predecessor trong y-fast trie kết hợp x-fast trie và bucket ra sao?
12. Vì sao y-fast trie đạt O(n) bộ nhớ kỳ vọng?
13. Khi nào balanced BST phù hợp hơn x-fast/y-fast trie?
14. Word-RAM giả định điều gì về kích thước khóa và hash?
15. Nếu w lớn hơn word size, chi phí hash tiền tố thay đổi thế nào?

**Ghi nhớ:** x-fast trie hash các tiền tố ở từng độ sâu và dùng binary search để tìm tiền tố dài nhất, từ đó hỗ trợ predecessor/successor O(log w) kỳ vọng với bộ nhớ O(nw). y-fast trie chỉ đưa khoảng n/w đại diện vào x-fast trie, còn giữ khóa thật trong các bucket balanced BST cỡ O(w) kỳ vọng; nhờ vậy bộ nhớ giảm còn O(n) kỳ vọng trong khi truy vấn và cập nhật vẫn O(log w) kỳ vọng. Với U = 2^w, O(log w) tương đương O(log log U). Các cận này dựa trên giả định word-RAM và hiệu năng kỳ vọng của bảng băm, đồng thời y-fast trie cần duy trì quy tắc lấy mẫu và tái cân bằng bucket.

