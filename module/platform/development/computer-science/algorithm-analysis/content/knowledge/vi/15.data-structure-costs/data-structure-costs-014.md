# Không coi thao tác thư viện là hằng số chỉ vì có một lời gọi

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Giải thích vì sao số lời gọi hàm không đồng nghĩa với số phép toán mà thuật toán thực hiện.
- Đọc hợp đồng API để xác định cấu trúc dữ liệu, kích thước đầu vào và điều kiện ảnh hưởng đến chi phí.
- Phân tích các thao tác quen thuộc trên mảng động, danh sách liên kết, bảng băm, cây tìm kiếm, heap và chuỗi.
- Phân biệt thời gian xấu nhất, thời gian trung bình, thời gian kỳ vọng và thời gian khấu hao.
- Nhận biết chi phí ẩn do tìm kiếm, dịch chuyển phần tử, sao chép, so sánh, băm, cấp phát và giải phóng bộ nhớ.
- Tính tổng chi phí khi các thao tác thư viện được gọi trong vòng lặp hoặc lồng nhau.
- Ước lượng bộ nhớ và chi phí I/O bên cạnh số phép toán CPU.
- Xây dựng mô hình chi phí phù hợp trước khi kết luận một lời gọi API là \(O(1)\), \(O(\log n)\) hay \(O(n)\).

## 1. Một lời gọi hàm không phải lúc nào cũng là một phép toán

Trong mã nguồn, một thao tác thư viện thường chỉ xuất hiện dưới dạng một lời gọi ngắn:

~~~text
items.contains(x)
items.remove(x)
items.sort()
text = text + suffix
queue.enqueue(job)
~~~

Mỗi dòng có vẻ chỉ thực hiện một hành động. Tuy nhiên, bên trong thư viện có thể có vòng lặp, tìm kiếm, so sánh, băm, dịch chuyển dữ liệu, cấp phát vùng nhớ hoặc gọi hệ điều hành.

Vì vậy, không thể phân tích thuật toán bằng cách chỉ đếm số dòng lệnh hoặc số lần gọi API. Cần xác định lượng công việc mà mỗi lời gọi thực hiện theo kích thước dữ liệu.

Ví dụ:

- **array[i]** thường truy cập một ô theo chỉ số và có thời gian \(O(1)\).
- **array.contains(x)** thường phải kiểm tra tối đa \(n\) phần tử và có thời gian \(O(n)\).
- **sortedArray.binarySearch(x)** có thể cần \(O(\log n)\) lần so sánh nếu dữ liệu đã được sắp xếp và cấu trúc hỗ trợ truy cập ngẫu nhiên.
- **list.remove(x)** trên danh sách liên kết thường phải tìm phần tử trước khi xóa, nên tổng thời gian là \(O(n)\), dù thao tác tháo một nút đã biết khỏi danh sách có thể là \(O(1)\).
- **vector.push_back(x)** thường có chi phí khấu hao \(O(1)\), nhưng một lần mở rộng riêng lẻ có thể sao chép \(O(n)\) phần tử.

Một API tốt che giấu chi tiết cài đặt để người dùng làm việc thuận tiện. Khi phân tích độ phức tạp, ta phải mở rộng mô hình tư duy để tính phần việc bị che giấu đó.

## 2. Bắt đầu bằng hợp đồng API và mô hình đầu vào

Trước khi gán độ phức tạp cho một thao tác thư viện, hãy xác định:

1. **Cấu trúc dữ liệu bên dưới:** mảng liên tục, danh sách liên kết, bảng băm, cây cân bằng, heap hay cấu trúc khác.
2. **Kích thước liên quan:** số phần tử \(n\), số byte \(B\), độ dài khóa \(k\), số nút \(V\), số cạnh \(E\), hoặc số phần tử được sao chép.
3. **Điều kiện trước:** dữ liệu có được sắp xếp không, bảng băm có đủ dung lượng không, iterator có hợp lệ không, khóa có độ dài cố định không?
4. **Kết quả cần tạo:** thao tác chỉ đọc một giá trị, thay đổi một liên kết, dịch chuyển nhiều phần tử hay tạo một bản sao?
5. **Trường hợp phân tích:** worst-case, average-case, expected hay amortized?
6. **Chi phí phụ:** comparator, hàm băm, cấp phát, destructor, sao chép đối tượng, I/O hoặc đồng bộ luồng.

Một hợp đồng API thường mô tả ngữ nghĩa, điều kiện sử dụng và đôi khi nêu độ phức tạp. Nếu tài liệu không nêu cận chi phí, cần xem loại cấu trúc dữ liệu và hành vi được bảo đảm. Không nên suy ra cận từ tên hàm.

### Ví dụ: cùng tên contains, chi phí khác nhau

Giả sử cần kiểm tra phần tử \(x\) có thuộc tập dữ liệu hay không:

| Cấu trúc | Cách tìm điển hình | Chi phí tìm kiếm |
|---|---|---:|
| Mảng chưa sắp xếp | Duyệt tuần tự | \(O(n)\) |
| Mảng đã sắp xếp | Tìm kiếm nhị phân | \(O(\log n)\) |
| Danh sách liên kết | Duyệt nút | \(O(n)\) |
| Cây tìm kiếm cân bằng | Đi theo nhánh so sánh | \(O(\log n)\) |
| Bảng băm | Tính hash và tìm trong bucket | Kỳ vọng \(O(1)\), worst-case \(O(n)\) |

Tên thao tác giống nhau, nhưng cấu trúc dữ liệu và giả định quyết định chi phí.

## 3. Phân biệt số lần gọi, số phần tử xử lý và kích thước dữ liệu

Một cách phân tích hữu ích là tách ba đại lượng:

- \(q\): số lần gọi API.
- \(c(n)\): chi phí của một lần gọi khi cấu trúc có kích thước \(n\).
- \(T(n)\): tổng chi phí của toàn bộ thuật toán.

Nếu mỗi lần gọi có cùng cận \(c(n)\), ta có thể viết:

\[
T(n)=O(q\cdot c(n)).
\]

Nếu kích thước cấu trúc thay đổi theo từng lần gọi, phải cộng chi phí thực tế:

\[
T=\sum_{i=1}^{q}c(n_i).
\]

Ví dụ, một vòng lặp gọi **removeAt(0)** trên mảng có \(n\) phần tử. Kích thước giảm sau mỗi lần gọi, nên tổng chi phí là:

\[
(n-1)+(n-2)+\cdots+1
=\Theta(n^2).
\]

Không thể lấy chi phí ban đầu \(O(n)\) rồi nhân máy móc với \(n\) nếu muốn có tổng chính xác hơn; tuy nhiên, cách nhân \(n\cdot O(n)\) vẫn cho cận trên \(O(n^2)\).

Nếu mỗi lần gọi xử lý một phần dữ liệu khác nhau, cần mô tả rõ tổng kích thước được duyệt hoặc sao chép. Chẳng hạn, nối các chuỗi có độ dài lần lượt \(l_1,l_2,\ldots,l_q\) có thể tốn tổng thời gian tỷ lệ với tổng kích thước trung gian, không chỉ số lần nối.

## 4. Mảng động: truy cập, thêm, chèn và xóa

Mảng động lưu các phần tử liên tiếp và có hai đại lượng:

- **size:** số phần tử đang có.
- **capacity:** số ô đã cấp phát.

Các thao tác trên cùng một cấu trúc có chi phí khác nhau:

| Thao tác | Công việc ẩn | Chi phí điển hình |
|---|---|---:|
| Truy cập a[i] | Tính địa chỉ và đọc ô | \(O(1)\) |
| Gán a[i] = x | Ghi một ô | \(O(1)\) |
| Tìm contains(x) | So sánh lần lượt | \(O(n)\) |
| Thêm cuối | Ghi ô trống; đôi khi mở rộng | \(O(1)\) khấu hao |
| Chèn tại vị trí i | Dịch các phần tử phía sau | \(O(n)\) |
| Xóa tại vị trí i | Dịch phần tử phía sau về trước | \(O(n)\) |
| Sao chép toàn mảng | Đọc và ghi mọi phần tử | \(O(n)\) |
| Sắp xếp | So sánh và di chuyển phần tử | Thường \(O(n\log n)\) |

### Chèn vào giữa mảng

Giả sử mảng có \(n\) phần tử và chèn \(x\) tại vị trí \(i\). Các phần tử từ \(i\) đến \(n-1\) phải dịch sang phải một ô để tạo chỗ.

Số phần tử dịch chuyển là:

\[
n-i.
\]

Do đó:

\[
T(n,i)=\Theta(n-i+1)=O(n).
\]

Chèn ở cuối khi còn capacity không cần dịch chuyển phần tử nào, nên có chi phí \(O(1)\). Chèn ở đầu cần dịch gần như toàn bộ mảng, nên có chi phí \(\Theta(n)\).

### Xóa khỏi mảng

Khi xóa phần tử ở vị trí \(i\), các phần tử phía sau phải dịch sang trái:

\[
n-i-1
\]

phần tử cần di chuyển. Xóa cuối thường chỉ giảm size, còn xóa đầu hoặc giữa có chi phí tuyến tính.

Vì vậy, hai thao tác **removeLast()** và **removeAt(0)** không thể được coi là tương đương chỉ vì đều có một tên hàm ngắn.

## 5. Thêm cuối mảng động và chi phí khấu hao

Mảng động thường tăng capacity theo cấp số nhân khi đầy. Nếu capacity ban đầu là 1 và mỗi lần đầy tăng gấp đôi, dãy capacity là:

\[
1,2,4,8,\ldots,2^k.
\]

Một lần thêm khi còn chỗ chỉ ghi một phần tử, tốn \(O(1)\). Một lần thêm khi đầy có thể phải:

1. Cấp phát mảng mới.
2. Sao chép \(n\) phần tử cũ.
3. Ghi phần tử mới.
4. Thay tham chiếu từ vùng cũ sang vùng mới.

Chi phí của lần thêm đó là \(O(n)\).

Tuy nhiên, qua \(n\) lần thêm, tổng số phần tử được sao chép bị chặn bởi cấp số nhân:

\[
1+2+4+\cdots+2^{k-1}=2^k-1=O(n).
\]

Cộng thêm \(n\) lần ghi phần tử, tổng chi phí là \(O(n)\). Do đó, chi phí khấu hao của mỗi lần thêm cuối là:

\[
O(n)/n=O(1).
\]

Điều này không có nghĩa mọi lần gọi append đều worst-case \(O(1)\). Nó có nghĩa tổng chi phí của một chuỗi thao tác thêm được phân bổ thành \(O(1)\) cho mỗi thao tác.

### Dùng reserve có phải miễn phí?

Một lời gọi như **reserve(m)** có thể yêu cầu cấp phát vùng nhớ đủ chứa \(m\) phần tử. Nếu cần chuyển dữ liệu sang vùng mới, thao tác đó có thể tốn \(O(n)\). Sau khi reserve thành công, một số lần thêm tiếp theo có thể tránh mở rộng cho đến khi capacity bị dùng hết.

Reserve thay đổi thời điểm trả chi phí cấp phát và sao chép; nó không làm chi phí đó biến mất.

## 6. Danh sách liên kết: xóa nút đã biết và tìm nút cần xóa

Danh sách liên kết đơn gồm các nút nối bằng con trỏ next. Danh sách kép còn có con trỏ prev.

Nếu đã có tham chiếu đến nút cần tháo khỏi danh sách kép, cập nhật hai liên kết lân cận chỉ cần số thao tác hằng số:

~~~text
remove(node):
    node.prev.next = node.next
    node.next.prev = node.prev
~~~

Bỏ qua xử lý nút đầu/cuối và thu hồi bộ nhớ, phần cập nhật liên kết là \(O(1)\).

Nhưng API **remove(value)** thường phải tìm nút chứa giá trị trước:

~~~text
remove(value):
    node = find(value)
    if node exists:
        unlink(node)
~~~

**find** có thể duyệt tối đa \(n\) nút, nên tổng thời gian là \(O(n)+O(1)=O(n)\).

Đây là ví dụ quan trọng về chi phí ẩn: xóa một nút đã biết có thể là \(O(1)\), nhưng tìm rồi xóa theo giá trị thường là \(O(n)\).

### Iterator và vị trí đã biết

Một API nhận iterator hoặc con trỏ đến nút có thể tránh bước tìm kiếm. Tuy nhiên, cần kiểm tra:

- Iterator có hợp lệ và thuộc đúng container không?
- Việc xóa có làm mất hiệu lực iterator khác không?
- Cấu trúc có cần cập nhật thêm metadata hoặc kích thước không?
- Có phải tìm predecessor trong danh sách đơn không?

Đừng chuyển cận \(O(1)\) của thao tác unlink sang API tìm kiếm và xóa theo giá trị nếu hợp đồng không bảo đảm đã có vị trí.

## 7. Bảng băm: kỳ vọng hằng số không phải bảo đảm tuyệt đối

Bảng băm ánh xạ khóa vào bucket thông qua hàm băm. Khi phân bố hash tốt và hệ số tải được kiểm soát, các thao tác tìm, thêm và xóa thường có thời gian kỳ vọng \(O(1)\).

Tuy nhiên, nếu nhiều khóa rơi vào cùng bucket, thao tác có thể phải kiểm tra nhiều phần tử. Trong trường hợp xấu nhất, tìm kiếm có thể là \(O(n)\).

| Thao tác trên bảng băm | Chi phí kỳ vọng điển hình | Worst-case điển hình |
|---|---:|---:|
| find(key) | \(O(1)\) | \(O(n)\) |
| insert(key, value) | \(O(1)\) khấu hao/kỳ vọng | \(O(n)\) |
| erase(key) | \(O(1)\) kỳ vọng | \(O(n)\) |
| rehash() | Tỷ lệ với số phần tử | \(O(n)\) hoặc cao hơn tùy mô hình |

Cần phân biệt hai nguồn bảo đảm:

- **Expected time:** dựa trên giả định về phân bố khóa, hàm băm hoặc ngẫu nhiên hóa.
- **Amortized time:** trung bình trên một chuỗi thao tác, nhờ các lần tái cấu trúc tốn kém xảy ra không thường xuyên.

Một bảng băm có thể có thao tác chèn \(O(1)\) kỳ vọng và khấu hao khi tính cả resize, nhưng vẫn có lần chèn riêng lẻ \(O(n)\) do rehash hoặc va chạm.

### Chi phí của hash và phép so sánh khóa

Nếu khóa là chuỗi độ dài \(k\), tính hash có thể tốn \(O(k)\), và so sánh hai khóa trong trường hợp cần xét nhiều ký tự cũng có thể tốn \(O(k)\).

Do đó, nói **map.find(key)** là \(O(1)\) chỉ hợp lý khi xem chi phí hash và equality là hằng số hoặc khi độ dài khóa bị chặn. Nếu tính theo độ dài khóa, chi phí có thể là \(O(k)\) kỳ vọng, cộng chi phí xử lý bucket.

## 8. Cây tìm kiếm cân bằng và container có thứ tự

Các cấu trúc như cây đỏ-đen hoặc AVL duy trì chiều cao \(O(\log n)\). Vì vậy, tìm, chèn và xóa một khóa thường cần đi qua \(O(\log n)\) nút và có chi phí \(O(\log n)\).

| Thao tác | Cây tìm kiếm cân bằng |
|---|---:|
| find(key) | \(O(\log n)\) |
| insert(key, value) | \(O(\log n)\) |
| erase(key) | \(O(\log n)\) |
| minimum() hoặc maximum() | \(O(\log n)\), hoặc \(O(1)\) nếu lưu con trỏ cực trị |
| Duyệt toàn bộ cây | \(O(n)\) |

Cấu trúc có thứ tự thường hỗ trợ truy vấn theo khoảng, predecessor, successor hoặc duyệt khóa tăng dần. Những khả năng này có giá trị nhưng đi kèm chi phí khác bảng băm.

Nếu comparator thực hiện một phép so sánh phức tạp, chi phí mỗi bước không còn là hằng số. Chẳng hạn so sánh hai chuỗi có thể cần đọc nhiều ký tự. Khi đó, có thể mô tả chi phí là \(O(k\log n)\) nếu mỗi phép so sánh tốn \(O(k)\) trong mô hình độ dài khóa tối đa \(k\).

## 9. Heap và hàng đợi ưu tiên

Heap nhị phân thường được cài đặt bằng mảng. Phần tử lớn nhất hoặc nhỏ nhất nằm ở gốc tùy loại heap.

Các thao tác:

- **peek()** đọc gốc, tốn \(O(1)\).
- **push(x)** thêm phần tử rồi đẩy lên theo quan hệ cha-con, tốn \(O(\log n)\).
- **pop()** lấy gốc, đưa phần tử cuối lên và đẩy xuống, tốn \(O(\log n)\).
- **buildHeap(array)** có thể xây heap từ \(n\) phần tử trong \(O(n)\).

Không nên kết luận xây heap là \(O(n\log n)\) chỉ vì mỗi lần thêm một phần tử tốn \(O(\log n)\). Xây heap bottom-up có thể nhanh hơn việc chèn từng phần tử.

### Chèn từng phần tử so với build heap

Nếu chèn \(n\) phần tử riêng lẻ:

\[
T(n)=\sum_{i=1}^{n}O(\log i)=O(n\log n).
\]

Nếu dùng thuật toán build heap bottom-up, tổng số bước đẩy xuống ở các tầng tạo thành tổng hình học và có cận \(O(n)\).

Vì vậy, hai API cùng tạo ra một heap nhưng có thể có độ phức tạp khác nhau tùy cách dùng.

## 10. Sắp xếp: một lời gọi có thể xử lý toàn bộ tập dữ liệu

API **sort()** thường không phải \(O(1)\). Với thuật toán sắp xếp so sánh tổng quát, cận thời gian điển hình là \(O(n\log n)\), nhưng cận cụ thể phụ thuộc thuật toán, dữ liệu đầu vào, yêu cầu ổn định và hợp đồng thư viện.

Một số điểm cần kiểm tra:

- Thuật toán có bảo đảm worst-case \(O(n\log n)\) không?
- Có thể tận dụng dữ liệu gần như đã sắp xếp không?
- Có ổn định (stable) không?
- Có sắp xếp tại chỗ hay cần bộ nhớ phụ \(O(n)\)?
- Comparator có tốn hằng số hay phụ thuộc độ dài đối tượng?
- API có sao chép dữ liệu trước khi sắp xếp không?

Ví dụ, nếu comparator so sánh hai bản ghi bằng cách đọc một chuỗi dài \(k\), số lần so sánh \(O(n\log n)\) có thể tạo chi phí \(O(kn\log n)\) trong trường hợp mỗi so sánh cần đọc \(O(k)\) ký tự.

### Sắp xếp lặp lại trong vòng lặp

Đoạn mã sau có thể tốn nhiều hơn một lần sort:

~~~text
for each query:
    data.sort()
    answer query
~~~

Nếu có \(q\) truy vấn và mỗi lần sort \(n\) phần tử, chi phí sắp xếp là:

\[
O(qn\log n).
\]

Nếu dữ liệu không thay đổi giữa các truy vấn, có thể sắp xếp một lần rồi tái sử dụng. Phân tích cần xét cả vòng đời dữ liệu và số lần lời gọi API được thực hiện.

## 11. Chuỗi: nối, cắt, định dạng và tìm kiếm

Chuỗi bất biến (immutable string) thường tạo một đối tượng mới khi nối. Nếu mỗi lần nối phải sao chép toàn bộ nội dung cũ và phần mới, chi phí phụ thuộc tổng độ dài trung gian.

Giả sử nối lần lượt \(n\) ký tự vào chuỗi:

~~~text
s = ""
for ch in characters:
    s = s + ch
~~~

Ở lần nối thứ \(i\), có thể phải sao chép \(i\) ký tự. Tổng công việc là:

\[
1+2+\cdots+n=\Theta(n^2).
\]

Nếu dùng string builder hoặc bộ đệm động rồi chuyển thành chuỗi một lần, tổng công việc thường tỷ lệ với tổng độ dài đầu ra, tức \(O(n)\) hoặc \(O(B)\) với \(B\) byte ký tự được mã hóa.

### Các thao tác chuỗi không đồng nhất

| Thao tác | Chi phí điển hình | Điều cần xem |
|---|---:|---|
| Lấy ký tự theo chỉ số | \(O(1)\) với biểu diễn truy cập ngẫu nhiên | Encoding có dùng byte cố định hay ký tự biến độ dài? |
| Tính độ dài | \(O(1)\) nếu lưu sẵn | Có phải đếm code point hoặc grapheme không? |
| Sao chép chuỗi | \(O(k)\) | \(k\) là số byte hoặc đơn vị ký tự được sao chép |
| Nối chuỗi mới | \(O(k_1+k_2)\) | Có thể cấp phát và sao chép hai phần |
| Tìm chuỗi con | Phụ thuộc thuật toán | Thường ít nhất phải đọc dữ liệu liên quan |
| Chuyển mã | \(O(B)\) | Phải đọc và ghi các byte đầu vào/đầu ra |
| Định dạng văn bản | Phụ thuộc kích thước kết quả | Có thể chuyển đổi số, cấp phát và sao chép |

Không nên khẳng định mọi ngôn ngữ đều có cùng chi phí substring, length hoặc nối chuỗi. Có runtime lưu chuỗi kèm độ dài; có API tạo bản sao; có API trả về view hoặc slice tham chiếu dữ liệu cũ. Cần đọc đúng hợp đồng của môi trường đang dùng.

## 12. Sao chép đối tượng, truyền tham số và trả kết quả

Một lời gọi hàm có thể sao chép dữ liệu ngay cả khi phần thân hàm rất ngắn.

Ví dụ:

~~~text
process(collection):
    inspect(collection)
~~~

Nếu tham số được truyền theo giá trị và collection là container lớn, lời gọi có thể sao chép \(n\) phần tử, tốn \(O(n)\) thời gian và bộ nhớ phụ \(O(n)\). Nếu truyền tham chiếu hoặc view, chi phí truyền tham số có thể là \(O(1)\), nhưng hàm vẫn có thể duyệt dữ liệu bên trong.

Cần phân biệt:

- **Sao chép nông (shallow copy):** sao chép cấu trúc tham chiếu, có thể \(O(n)\) để sao chép các tham chiếu.
- **Sao chép sâu (deep copy):** sao chép cả đối tượng con, chi phí phụ thuộc tổng kích thước đồ thị đối tượng.
- **Move hoặc chuyển quyền sở hữu:** có thể tránh sao chép payload, nhưng vẫn cần cập nhật metadata.
- **View hoặc slice:** thường tạo đối tượng mô tả vùng dữ liệu với chi phí \(O(1)\), nhưng dữ liệu nền phải còn sống và không bị thay đổi theo cách làm view mất hiệu lực.

Tên clone, copy, toList, toArray hoặc truyền tham số không cho biết đầy đủ chi phí. Cần xác định có bao nhiêu phần tử hoặc byte được sao chép.

## 13. Iterator và các pipeline xử lý dữ liệu

Một iterator thường cung cấp thao tác lấy phần tử kế tiếp. Nhưng chi phí phụ thuộc loại iterator:

- Iterator mảng có thể tăng chỉ số trong \(O(1)\).
- Iterator danh sách liên kết đi sang nút kế tiếp trong \(O(1)\).
- Iterator trên cây có thể phải dùng stack nội bộ hoặc đi qua con trỏ tổ tiên.
- Iterator đọc tệp hoặc luồng mạng có thể kích hoạt I/O.

Ngay cả khi **next()** là \(O(1)\), duyệt toàn bộ \(n\) phần tử vẫn là \(O(n)\):

~~~text
for item in collection:
    process(item)
~~~

Nếu process(item) là \(O(g(n))\), tổng có thể là \(O(ng(n))\).

### Pipeline lười và nhiều lượt duyệt

Một pipeline như filter rồi map có thể không tạo danh sách trung gian; nó xử lý từng phần tử khi tiêu thụ. Điều đó tiết kiệm bộ nhớ, nhưng không biến toàn bộ pipeline thành \(O(1)\).

Nếu hai pipeline độc lập cùng duyệt toàn bộ dữ liệu, tổng công việc vẫn có thể là \(O(n)+O(n)=O(n)\), nhưng hệ số công việc tăng. Nếu pipeline lồng nhau hoặc mỗi phần tử kích hoạt một lần tìm kiếm tuyến tính khác, tổng có thể thành \(O(n^2)\).

Cũng cần kiểm tra một iterable có thể duyệt nhiều lần hay chỉ là luồng một lượt. Gọi **count()** rồi gọi **sum()** trên một nguồn dữ liệu có thể khiến nguồn bị đọc hai lần hoặc không thể đọc lại.

## 14. Các hàm tiện ích thường có chi phí tuyến tính

Một số API tên ngắn thường thực hiện công việc trên toàn bộ dữ liệu:

- **copy()** hoặc **clone()** của container: thường \(O(n)\).
- **toArray()** hoặc **toList()**: thường \(O(n)\) để tạo container mới.
- **reverse()** tại chỗ: thường \(O(n)\) phép đổi chỗ.
- **containsAll(other):** có thể lặp qua mọi phần tử của other và tìm trong container hiện tại.
- **removeAll(other):** có thể kết hợp duyệt, tra cứu và dịch chuyển.
- **equals(other):** có thể so sánh đến \(n\) phần tử, hoặc dừng sớm khi gặp khác biệt.
- **hashCode()** của container: có thể duyệt mọi phần tử nếu hash không được lưu đệm.
- **toString()** hoặc định dạng: thường tỷ lệ với tổng số ký tự đầu ra.

### Ví dụ: containsAll

Giả sử A và B là hai mảng chưa sắp xếp có lần lượt \(n\) và \(m\) phần tử. Cách cài đặt đơn giản có thể làm:

~~~text
containsAll(A, B):
    for x in B:
        if not A.contains(x):
            return false
    return true
~~~

Mỗi lần A.contains(x) tốn \(O(n)\). Trong trường hợp mọi phần tử của B đều được tìm thấy, tổng thời gian là:

\[
O(mn).
\]

Nếu chuyển A thành bảng băm trước, chi phí kỳ vọng có thể là \(O(n+m)\), cộng chi phí xây bảng. Nhưng cách đó tiêu thụ thêm \(O(n)\) bộ nhớ và phụ thuộc giả định hash.

## 15. Chi phí phụ thuộc vào comparator, hash và kích thước phần tử

Nhiều bảng độ phức tạp giả định các thao tác cơ bản như so sánh hai khóa hoặc tính hash có chi phí \(O(1)\). Giả định này phù hợp với số nguyên kích thước máy cố định, nhưng có thể không phù hợp với chuỗi dài hoặc số nguyên lớn tùy ý.

Nếu mỗi phép so sánh tốn \(C_{\mathrm{cmp}}\) và một thuật toán thực hiện \(r\) phép so sánh, tổng chi phí là:

\[
T=O(rC_{\mathrm{cmp}}).
\]

Tương tự, nếu hash một khóa tốn \(C_{\mathrm{hash}}\), thao tác tra cứu bảng băm có chi phí kỳ vọng tỷ lệ với \(C_{\mathrm{hash}}\), cộng công việc xử lý bucket.

Ví dụ:

- So sánh hai số nguyên 32-bit thường được mô hình hóa \(O(1)\).
- So sánh hai chuỗi tối đa \(k\) ký tự có thể tốn \(O(k)\).
- Hash một chuỗi có thể phải đọc toàn bộ \(k\) ký tự, tức \(O(k)\), trừ khi hash đã được lưu đệm.
- So sánh số nguyên lớn có chi phí phụ thuộc số limb hoặc số bit.

Khi kiểu dữ liệu đầu vào có kích thước biến đổi, nên nêu cả \(n\) và \(k\), thay vì gộp mọi chi phí vào một biến.

## 16. Lồng các lời gọi API: chi phí nhân lên

Một lời gọi tuyến tính đặt trong vòng lặp tuyến tính thường tạo thuật toán bậc hai.

~~~text
for x in items:
    if items.contains(targetFor(x)):
        count = count + 1
~~~

Nếu items có \(n\) phần tử và contains là tìm tuyến tính, vòng ngoài chạy \(n\) lần, mỗi lần có thể duyệt \(n\) phần tử:

\[
T(n)=n\cdot O(n)=O(n^2).
\]

Nếu đổi cấu trúc sang bảng băm và chi phí tra cứu là \(O(1)\) kỳ vọng, tổng có thể giảm còn \(O(n)\) kỳ vọng, chưa kể chi phí xây bảng nếu phải tạo bảng trước.

Một mẫu khác:

~~~text
for i = 0 .. n - 1:
    items.removeAt(0)
~~~

Mỗi lần xóa đầu dịch số phần tử còn lại. Tổng số phần tử dịch là:

\[
(n-1)+(n-2)+\cdots+1=\Theta(n^2).
\]

Một dòng gọi API có thể nằm trong vòng lặp; độ phức tạp phải tính cả hai tầng.

## 17. Dữ liệu được biến đổi giữa các lời gọi

Không phải mọi lời gọi đều xử lý kích thước cố định. Ví dụ, một vòng lặp liên tục xóa phần tử khỏi container:

~~~text
while not items.isEmpty():
    items.removeLast()
~~~

Nếu removeLast() là \(O(1)\), tổng thời gian để xóa \(n\) phần tử là \(O(n)\).

Nếu thay bằng removeAt(0) trên mảng, tổng thời gian là \(O(n^2)\).

Ngược lại, nếu mỗi lần thêm làm container tăng kích thước, chi phí của lần gọi sau có thể lớn hơn lần trước khi xảy ra mở rộng. Đó là lý do cần mô hình hóa \(n_i\), kích thước tại lần gọi thứ \(i\), thay vì giả sử mọi lời gọi có cùng chi phí.

Một API có thể thay đổi capacity, thứ tự, iterator hoặc tính hợp lệ của tham chiếu. Những thay đổi này ảnh hưởng cả tính đúng đắn lẫn hiệu năng của các thao tác tiếp theo.

## 18. Chi phí I/O: một lời gọi đọc không chỉ là một phép toán

Các hàm như read, write, readLine, serialize hoặc send có thể chỉ xuất hiện một lần trong mã, nhưng lượng dữ liệu cần xử lý có thể lớn.

Nếu đọc \(B\) byte, mô hình đơn giản có thể tính chi phí truyền dữ liệu là \(O(B)\). Với mô hình I/O theo block, nếu mỗi block chứa \(M\) byte và có chi phí chuyển block đáng kể, số lần I/O có thể xấp xỉ:

\[
O\left(\left\lceil\frac{B}{M}\right\rceil\right).
\]

Một lời gọi đọc có thể:

- Chỉ lấy dữ liệu đã có trong buffer.
- Kích hoạt đọc từ thiết bị hoặc mạng.
- Chuyển mã byte thành ký tự.
- Phân tích cú pháp và tạo đối tượng.
- Cấp phát buffer lớn hơn khi dữ liệu tăng.

Do đó, cần phân biệt số lần gọi hệ thống với tổng byte, số block và chi phí phân tích dữ liệu. Đối với thuật toán xử lý tệp lớn, chi phí I/O có thể chi phối thời gian CPU.

## 19. Bộ nhớ phụ và bản sao tạm

Một thao tác có thể có thời gian chấp nhận được nhưng tiêu thụ bộ nhớ đáng kể.

Ví dụ:

- **toArray()** tạo mảng mới chứa \(n\) phần tử: bộ nhớ phụ \(O(n)\).
- **sort()** có thể cần vùng phụ \(O(n)\), tùy thuật toán.
- **split()** tạo nhiều chuỗi hoặc view; bộ nhớ phụ phụ thuộc tổng kích thước các phần.
- **map()** tạo container kết quả có \(n\) phần tử: bộ nhớ \(O(n)\).
- **filter()** tạo container mới có tối đa \(n\) phần tử: bộ nhớ \(O(n)\).
- **join()** tạo chuỗi đầu ra có tổng độ dài \(B\): bộ nhớ \(O(B)\).

Nếu API trả về một view, bộ nhớ cấu trúc view có thể \(O(1)\), nhưng dữ liệu nền vẫn chiếm bộ nhớ và phải tồn tại trong suốt thời gian view được sử dụng.

Khi đánh giá một lời gọi, nên ghi cả thời gian lẫn bộ nhớ phụ:

| API | Thời gian điển hình | Bộ nhớ phụ điển hình |
|---|---:|---:|
| Truy cập phần tử mảng | \(O(1)\) | \(O(1)\) |
| Sao chép container | \(O(n)\) | \(O(n)\) |
| Sắp xếp tại chỗ | Thường \(O(n\log n)\) | Phụ thuộc thuật toán |
| Tạo danh sách lọc | \(O(n)\) | \(O(n)\) |
| Tạo view trên vùng liên tục | \(O(1)\) | \(O(1)\) metadata |
| Nối chuỗi thành kết quả mới | \(O(B)\) cho tổng byte đầu ra trong cách xây dựng hiệu quả | \(O(B)\) |

## 20. Worst-case, average-case, expected và amortized

Khi tài liệu nói một thao tác có thời gian \(O(1)\), phải hỏi đó là loại cận nào.

- **Worst-case:** giới hạn cho trường hợp đầu vào bất lợi nhất trong mô hình.
- **Average-case:** trung bình theo một phân bố đầu vào được xác định.
- **Expected:** kỳ vọng theo ngẫu nhiên hóa hoặc phân bố giả định của thuật toán và dữ liệu.
- **Amortized:** cận trung bình trên một chuỗi thao tác, không cần giả định xác suất.

Ví dụ:

| Thao tác | Cận thường gặp | Loại cận cần lưu ý |
|---|---:|---|
| Thêm cuối mảng động | \(O(1)\) | Khấu hao; một lần grow là \(O(n)\) |
| Tra cứu bảng băm | \(O(1)\) | Kỳ vọng; worst-case có thể \(O(n)\) |
| Tìm trong cây cân bằng | \(O(\log n)\) | Worst-case nếu cây duy trì cân bằng |
| Tìm tuyến tính trong mảng | \(O(n)\) | Worst-case; có thể dừng sớm |
| Sắp xếp | Phụ thuộc thuật toán | Cần đọc bảo đảm worst-case và average-case |

Không được đổi từ “expected \(O(1)\)” thành “worst-case \(O(1)\)” khi diễn giải. Cũng không được gọi chi phí khấu hao là xác suất trung bình: hai khái niệm dựa trên lập luận khác nhau.

## 21. Đọc tài liệu thư viện để tìm chi phí ẩn

Khi sử dụng một API, hãy tìm các thông tin sau trong tài liệu:

1. Cấu trúc dữ liệu được sử dụng hoặc các bảo đảm hành vi.
2. Complexity guarantees cho từng thao tác.
3. Điều kiện khiến iterator hoặc tham chiếu mất hiệu lực.
4. API có tạo bản sao hay trả về view.
5. Có cấp phát hoặc mở rộng bộ nhớ không.
6. Chi phí comparator, hash, equality hoặc callback có được tính riêng không.
7. Cận là worst-case, average, expected hay amortized.
8. API có phụ thuộc kích thước dữ liệu hoặc trạng thái hiện tại của container không.

Nếu tài liệu chỉ nêu ngữ nghĩa mà không nêu độ phức tạp, hãy xem triển khai hoặc dùng mô hình cấu trúc dữ liệu phù hợp. Không nên giả định một triển khai cụ thể là bảo đảm của mọi phiên bản thư viện.

### Ví dụ về hợp đồng cần phân biệt

- Một API **remove(iterator)** có thể xóa phần tử đã định vị mà không cần tìm kiếm.
- Một API **remove(value)** có thể phải tìm giá trị trước.
- Một API **reserve(capacity)** có thể cấp phát và chuyển dữ liệu.
- Một API **clear()** có thể hủy \(n\) đối tượng nhưng giữ lại vùng capacity.
- Một API **size()** có thể trả về bộ đếm đã lưu, hoặc phải duyệt nếu cấu trúc không lưu kích thước.

Tên hàm không thay thế được hợp đồng độ phức tạp.

## 22. Đo thực nghiệm để phát hiện chi phí bị che giấu

Phân tích tiệm cận giúp dự đoán xu hướng khi \(n\) tăng. Đo thực nghiệm giúp phát hiện khác biệt giữa các cách cài đặt và các chi phí thực tế.

Một phép đo hữu ích nên:

- Dùng nhiều kích thước đầu vào, chẳng hạn \(n,2n,4n,8n\).
- Tách thời gian khởi tạo dữ liệu khỏi thời gian thao tác nếu mục tiêu chỉ là đo API.
- Đo cả chuỗi thao tác, không chỉ một lần gọi thuận lợi.
- Chạy đủ nhiều lần và dùng thống kê phù hợp như median hoặc percentile.
- Giữ cùng kiểu dữ liệu, cùng phân bố khóa và cùng điều kiện cache khi so sánh.
- Đo bộ nhớ đỉnh và số lần cấp phát nếu có thể.
- Tránh để compiler loại bỏ công việc không dùng đến.
- Ghi rõ phiên bản thư viện, runtime, phần cứng và cấu hình.

Nếu thời gian tăng gần gấp đôi khi kích thước đầu vào gấp đôi, thao tác có thể gần tuyến tính. Nếu tăng gần bốn lần, có thể có thành phần bậc hai. Đây là dấu hiệu thực nghiệm, không phải chứng minh độ phức tạp.

Đặc biệt, bảng băm có thể chạy nhanh với dữ liệu thử nghiệm nhưng chậm hơn nhiều khi phân bố hash xấu. Mảng động có thể có một lần tăng thời gian đột biến khi capacity vừa đầy. Cần đo đủ chuỗi thao tác để thấy cả hành vi khấu hao.

## 23. Quy trình phân tích một đoạn mã dùng thư viện

Khi đọc một đoạn mã, hãy thực hiện:

1. **Liệt kê lời gọi API:** tìm mọi thao tác container, chuỗi, tìm kiếm, sắp xếp, sao chép và I/O.
2. **Xác định cấu trúc dữ liệu:** mảng, vector, list, hash map, tree map, heap, string builder hoặc luồng.
3. **Ghi tham số kích thước:** \(n\), \(m\), độ dài khóa \(k\), tổng byte \(B\), capacity hoặc số block.
4. **Tra cận của từng API:** worst-case, average, expected hay amortized.
5. **Tính chi phí bên trong:** tìm kiếm, dịch chuyển, so sánh, băm, sao chép, cấp phát và giải phóng.
6. **Xét vị trí lời gọi:** nằm ngoài vòng lặp, trong vòng lặp hay trong vòng lặp lồng nhau.
7. **Cộng theo kích thước thay đổi:** container có tăng hoặc giảm sau mỗi lần gọi không?
8. **Tính bộ nhớ phụ:** bản sao, buffer, iterator, object tạm và vùng mở rộng.
9. **Tính I/O:** tổng byte, block, lần đọc/ghi và chi phí phân tích dữ liệu.
10. **Nêu giả định:** cấu trúc, phân bố khóa, độ dài đối tượng, capacity và phiên bản API.
11. **Đối chiếu bằng đo thực nghiệm:** kiểm tra xu hướng tăng trưởng trên các kích thước đầu vào phù hợp.

Kết quả nên giải thích thao tác nào chi phối tổng thời gian, thay vì chỉ liệt kê số lần gọi hàm.

## 24. Những lỗi thường gặp

- **Đếm một lời gọi hàm thành một phép toán.** Một API có thể duyệt, sao chép hoặc sắp xếp toàn bộ dữ liệu.
- **Dựa vào tên hàm để gán độ phức tạp.** contains khác nhau giữa mảng, cây và bảng băm.
- **Bỏ qua cấu trúc dữ liệu nền.** remove trên mảng và danh sách liên kết có chi phí khác nhau.
- **Nhầm xóa theo iterator với xóa theo giá trị.** Một thao tác có thể đã biết vị trí, thao tác kia cần tìm kiếm.
- **Gọi expected \(O(1)\) là worst-case \(O(1)\).** Bảng băm có thể gặp va chạm.
- **Nhầm amortized với expected.** Mở rộng mảng được phân tích trên chuỗi thao tác, không dựa vào xác suất.
- **Quên chi phí comparator và hash.** Khóa dài hoặc đối tượng lớn làm phép so sánh/băm không còn hằng số.
- **Nối chuỗi bất biến trong vòng lặp.** Tổng sao chép trung gian có thể thành \(O(n^2)\).
- **Sắp xếp lặp lại cùng dữ liệu.** Một lời gọi sort là \(O(n\log n)\), gọi \(q\) lần có thể thành \(O(qn\log n)\).
- **Bỏ qua bản sao tạm.** toArray, clone, filter và map có thể tạo bộ nhớ \(O(n)\).
- **Coi iterator là miễn phí.** Duyệt \(n\) phần tử vẫn cần \(O(n)\) bước, và nguồn dữ liệu có thể kích hoạt I/O.
- **Bỏ qua kích thước byte.** Xử lý \(B\) byte không nhất thiết là \(O(1)\) chỉ vì có một lời gọi read.
- **Khái quát từ một lần benchmark.** Đo một kích thước không đủ để xác định xu hướng tiệm cận.
- **Không nêu giả định của API.** Cận có thể phụ thuộc capacity, thứ tự dữ liệu, phân bố hash và phiên bản thư viện.

## 25. Tự kiểm tra

### Câu 1

Vì sao contains(x) trên mảng chưa sắp xếp thường là \(O(n)\), dù chỉ có một lời gọi?

**Đáp án:** Thư viện có thể phải so sánh x với từng phần tử cho đến khi tìm thấy hoặc hết mảng. Trường hợp xấu nhất cần n phép so sánh.

### Câu 2

Một vòng lặp chạy n lần và mỗi lần gọi removeAt(0) trên mảng. Tổng thời gian là bao nhiêu?

**Đáp án:** \(\Theta(n^2)\), vì số phần tử phải dịch giảm dần từ n-1 đến 0.

### Câu 3

Vì sao tra cứu bảng băm thường được mô tả là expected \(O(1)\), không phải luôn luôn worst-case \(O(1)\)?

**Đáp án:** Nhiều khóa có thể va chạm vào cùng bucket. Khi đó thao tác phải kiểm tra nhiều phần tử và worst-case có thể là \(O(n)\). Cận hằng số dựa trên giả định về phân bố hash và quản lý hệ số tải.

### Câu 4

Nối từng ký tự vào chuỗi bất biến trong vòng lặp có thể tạo chi phí nào?

**Đáp án:** Nếu mỗi lần nối sao chép toàn bộ chuỗi cũ, tổng số ký tự sao chép là \(1+2+\cdots+n=\Theta(n^2)\). Dùng builder hoặc buffer có thể giảm tổng công việc xuống tuyến tính theo độ dài kết quả.

### Câu 5

Phân biệt chi phí khấu hao của append trên mảng động với chi phí kỳ vọng của find trên bảng băm.

**Đáp án:** Khấu hao \(O(1)\) của append được chứng minh trên một chuỗi thao tác nhờ các lần mở rộng thưa và tổng số phần tử sao chép tuyến tính. Expected \(O(1)\) của find dựa trên giả định về phân bố khóa hoặc hàm băm; một đầu vào bất lợi vẫn có thể khiến thời gian tìm kiếm tăng lên \(O(n)\).

## Kết luận

Một lời gọi API không cho biết trực tiếp lượng công việc mà thư viện thực hiện. Để phân tích đúng, cần biết cấu trúc dữ liệu nền, kích thước và trạng thái của dữ liệu, số phần tử phải tìm hoặc di chuyển, chi phí so sánh và băm, cấp phát, sao chép và I/O. Cũng cần phân biệt worst-case, expected và amortized; chúng mô tả những loại bảo đảm khác nhau. Khi API nằm trong vòng lặp, phải cộng chi phí của mọi lần gọi theo kích thước thay đổi. Đọc hợp đồng thư viện và xây dựng mô hình chi phí rõ ràng giúp tránh đánh giá thấp độ phức tạp chỉ vì mã nguồn có ít dòng hoặc ít lời gọi hàm.
