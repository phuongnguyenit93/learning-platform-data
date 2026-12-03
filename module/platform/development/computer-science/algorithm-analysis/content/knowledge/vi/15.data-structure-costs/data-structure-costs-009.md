# Trie theo độ dài khóa và cách lưu tập nhánh

Trie lưu khóa theo từng ký hiệu. Mỗi nút biểu diễn một tiền tố; cạnh mang ký hiệu tiếp theo và nút kết thúc đánh dấu một khóa hoàn chỉnh. Thời gian thao tác phụ thuộc vào độ dài khóa cần đi qua và chi phí chọn nhánh tại từng nút.

Trong module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, phân tích Trie cần tách riêng số khóa, tổng độ dài khóa, độ dài truy vấn, kích thước bảng chữ cái và bậc nhánh. Cách lưu tập nhánh quyết định sự đánh đổi giữa thời gian tra cứu, cập nhật và bộ nhớ. Bài này so sánh mảng con trỏ dày, hash map thưa, danh sách/vector và cây cân bằng, đồng thời phân tích tìm kiếm, chèn, xóa và truy vấn tiền tố.

## 1. Trie lưu khóa theo tiền tố

Mỗi nút Trie biểu diễn một tiền tố. Cạnh từ nút cha đến nút con mang một ký hiệu; đường đi từ gốc đến một nút tạo thành tiền tố tương ứng. Một nút cần có dấu hiệu cho biết nó có kết thúc một khóa hợp lệ hay không, vì một khóa có thể đồng thời là tiền tố của khóa dài hơn.

Ví dụ lưu các từ `an`, `ant`, `all` và `bee`:

```text
(root)
├── a
│   ├── n*
│   │   └── t*
│   └── l
│       └── l*
└── b
    └── e
        └── e*
```

Dấu `*` đánh dấu nút kết thúc một khóa. Nút `a-n` là kết thúc của `an` nhưng vẫn có con `t` để biểu diễn `ant`. Nếu chỉ dựa vào việc nút có con hay không để nhận biết khóa, ta sẽ không phân biệt được hai trường hợp này.

Trie phù hợp với từ điển, gợi ý khi nhập, tìm tiền tố, định tuyến theo bit và các bài toán cần chia sẻ những đoạn đầu giống nhau giữa nhiều khóa.

## 2. Các đại lượng dùng trong phân tích

Gọi:

- `N`: số khóa phân biệt được lưu trong Trie.
- `L_i`: độ dài khóa thứ `i` theo đơn vị ký hiệu đã chọn.
- `S = Σ L_i`: tổng độ dài của tất cả khóa.
- `L`: độ dài khóa hoặc truy vấn đang được xét; khi cần cận tổng quát, dùng `L_max` là độ dài lớn nhất.
- `σ`: kích thước bảng chữ cái hoặc tập ký hiệu có thể xuất hiện.
- `V`: số nút trong Trie, kể cả gốc.
- `d(v)`: số nhánh con thực sự có tại nút `v`; đây là bậc nhánh của nút.

Mỗi ký hiệu của mỗi khóa tạo ra nhiều nhất một bước đi trên Trie. Do đó:

\[
V \le 1+S.
\]

Bất đẳng thức có thể khá lỏng nếu nhiều khóa chia sẻ tiền tố. Chẳng hạn, các khóa `computer`, `compute`, `computing` dùng chung phần lớn đường đi. Ngược lại, nếu các khóa ít chia sẻ tiền tố, Trie có thể có số nút gần với tổng số ký hiệu được chèn.

Khi phân tích một thao tác trên một khóa, nên giữ `L` riêng. Khi phân tích toàn bộ cấu trúc, nên giữ cả `N`, `S`, `V` và `σ`. Không thể suy ra `S` chỉ từ `N` nếu độ dài khóa không bị chặn.

## 3. Cấu trúc của một nút và chi phí chọn nhánh

Một nút Trie thường chứa hai nhóm thông tin:

1. Dấu kết thúc khóa, có thể kèm giá trị hoặc số lần xuất hiện.
2. Tập các nhánh con ánh xạ ký hiệu tiếp theo sang nút con tương ứng.

Phần thứ hai có thể được lưu theo nhiều cách. Nếu `d=d(v)` là số con thực tế của nút và `σ` là số ký hiệu có thể có, ta có các lựa chọn phổ biến:

| Cách lưu nhánh | Tìm con theo ký hiệu | Chèn nhánh mới | Bộ nhớ nhánh tại một nút |
|---|---:|---:|---:|
| Mảng `σ` ô | `O(1)` | `O(1)` sau khi cấp phát | `Θ(σ)` |
| Hash map | `O(1)` kỳ vọng | `O(1)` kỳ vọng/khấu hao | `Θ(d)` kỳ vọng, cộng dung lượng dự phòng |
| Danh sách liên kết không thứ tự | `O(d)` | `O(1)` nếu đã có vị trí chèn | `Θ(d)` |
| Vector đã sắp xếp | `O(log d)` tìm bằng nhị phân | `O(d)` do dịch phần tử | `Θ(d)` |
| Cây tìm kiếm cân bằng | `O(log d)` | `O(log d)` | `Θ(d)` |

Các cận trên giả sử thao tác so sánh một ký hiệu và truy cập một con trỏ có chi phí hằng số. Với hash map, `O(1)` là kỳ vọng hoặc khấu hao theo giả định băm phù hợp; trường hợp xấu nhất có thể cao hơn nếu nhiều khóa băm va chạm.

### Mảng con trỏ dày

Mỗi nút có một mảng gồm `σ` vị trí; ký hiệu được ánh xạ trực tiếp thành chỉ số. Ví dụ với bảng chữ cái chữ thường tiếng Anh, có thể dùng 26 ô. Tra cứu một nhánh là truy cập mảng theo chỉ số, nên có chi phí `O(1)`.

Nhược điểm là mọi nút đều phải dành chỗ cho `σ` con trỏ, kể cả khi chỉ có một hoặc hai nhánh thực sự. Nếu `σ` lớn hoặc phân bố nhánh thưa, phần lớn ô mảng bị bỏ trống. Việc tạo một nút mới cũng cần khởi tạo các ô, thường tốn `Θ(σ)` thời gian nếu phải đặt tất cả về rỗng.

### Hash map thưa

Mỗi nút chỉ lưu các ký hiệu thực sự có nhánh, ví dụ bảng băm từ ký hiệu sang nút con. Khi hệ số tải được kiểm soát và hàm băm phân bố tốt, tìm kiếm và chèn có thời gian kỳ vọng `O(1)`. Bộ nhớ tỷ lệ với số nhánh thực tế hơn là toàn bộ bảng chữ cái.

Hash map có chi phí phụ cho bảng băm, hệ số tải, tính toán hash và cấp phát. Khi bảng phải mở rộng, một lần chèn riêng lẻ có thể tốn nhiều hơn `O(1)`, nhưng chi phí mở rộng thường được phân tích khấu hao trên chuỗi thao tác. Bảo đảm thời gian xấu nhất còn phụ thuộc cách xử lý va chạm.

### Danh sách hoặc vector nhánh

Danh sách không thứ tự phải quét tối đa `d` phần tử để tìm ký hiệu, nên tra cứu là `O(d)`. Vector đã sắp xếp cho phép tìm bằng nhị phân trong `O(log d)`, nhưng chèn một nhánh mới có thể phải dịch `Θ(d)` phần tử. Cách lưu này có thể phù hợp khi nút ít nhánh và tập nhánh ít thay đổi.

### Cây tìm kiếm cân bằng

Nếu các nhánh được lưu trong cây tìm kiếm cân bằng theo ký hiệu, tìm, chèn và xóa một nhánh tốn `O(log(d+1))`. Cách này tránh dành `σ` ô ở mọi nút và cho cận xấu nhất ổn định hơn hash map, đổi lại mỗi nhánh cần thông tin cân bằng và nhiều thao tác con trỏ hơn.

## 4. Thời gian tìm kiếm một khóa

Giả sử khóa truy vấn có độ dài `L`. Để tìm chính xác khóa, Trie bắt đầu ở gốc và lần lượt chọn nhánh theo từng ký hiệu. Nếu tại một vị trí không có nhánh tương ứng, phép tìm thất bại ngay. Nếu đi hết khóa, cần kiểm tra dấu kết thúc để phân biệt khóa hoàn chỉnh với một tiền tố chưa được lưu như khóa.

Gọi `c(d)` là chi phí chọn một nhánh tại nút có `d` con. Thời gian tìm kiếm có thể biểu diễn:

\[
T_{search}=O\left(\sum_{i=1}^{L}c(d_i)+L\right),
\]

trong đó `d_i` là bậc nhánh tại nút được đi qua ở bước `i`; số hạng `L` bao gồm việc đọc ký hiệu và di chuyển qua các mức.

Các trường hợp thường gặp:

| Cách lưu nhánh | Thời gian tìm khóa dài `L` |
|---|---:|
| Mảng `σ` ô | `O(L)` |
| Hash map | `O(L)` kỳ vọng |
| Danh sách không thứ tự | `O(Σ d_i)`, tối đa `O(Lσ)` |
| Vector đã sắp xếp | `O(Σ log(d_i+1))`, tối đa `O(L log σ)` |
| Cây cân bằng | `O(Σ log(d_i+1))`, tối đa `O(L log σ)` |

Nếu `σ` là hằng số nhỏ, cả cách lưu bằng mảng đều có cận `O(L)`. Nếu bảng chữ cái lớn, khác biệt giữa `O(L)`, `O(L log σ)` và `O(Lσ)` có thể đáng kể.

Độ dài khóa là yếu tố trực tiếp: với Trie chưa nén, tìm một khóa dài `L` cần đi qua tối đa `L` cạnh. Không nên mô tả thao tác tìm chỉ là `O(log N)` như một số cây tìm kiếm theo khóa, vì Trie không chia không gian khóa theo phép so sánh tổng quát ở mỗi mức.

## 5. Thời gian chèn và xây dựng Trie

Chèn một khóa gồm hai giai đoạn: đi theo tiền tố đã tồn tại và tạo các nút còn thiếu. Gọi `ΔV` là số nút mới được tạo; luôn có `0 ≤ ΔV ≤ L`.

- Với mảng `σ` ô, mỗi nút mới cần khởi tạo mảng con, nên cận là `O(L + ΔV·σ)` nếu khởi tạo mỗi mảng tốn `Θ(σ)`; trong trường hợp xấu `ΔV=L`, cận là `O(Lσ)`.
- Với hash map, nếu thao tác kỳ vọng/khấu hao `O(1)`, chèn khóa tốn `O(L)` kỳ vọng.
- Với danh sách không thứ tự, thời gian chọn nhánh có thể là `O(Σ d_i)` trên đường đi, cộng chi phí thêm các nút mới.
- Với vector đã sắp xếp hoặc cây cân bằng, chi phí chọn nhánh phụ thuộc `log d_i`; vector còn có chi phí dịch phần tử khi thêm nhánh.

Nếu chèn `N` khóa có tổng độ dài `S`, xây dựng Trie bằng mảng dày có chi phí khởi tạo các nút và đi qua ký hiệu, thường được chặn bởi `O(S+Vσ)`. Với hash map thưa, thời gian kỳ vọng thường là `O(S)` dưới giả định thao tác băm kỳ vọng/khấu hao hằng số. Với cây cân bằng ở mỗi nút, một cận tổng quát là `O(S log(σ+1))` cho việc chọn nhánh, cộng chi phí tạo nút.

Nếu đầu vào đã được sắp xếp theo thứ tự từ điển, một số cách xây dựng Trie hoặc nén đường đi có thể khai thác tiền tố chung để giảm cấp phát và thao tác lặp. Dù vậy, tổng độ dài dữ liệu cần đọc vẫn là một cận dưới tự nhiên `Ω(S)` nếu mọi ký hiệu đầu vào phải được xem xét.

## 6. Bộ nhớ: mảng dày và cấu trúc thưa

Trie có `V` nút và `V-1` cạnh nếu chỉ tính cấu trúc cây. Khác biệt bộ nhớ chủ yếu đến từ cách lưu các cạnh con:

- **Mảng dày:** mỗi nút dành `σ` ô con trỏ, nên bộ nhớ là `Θ(Vσ)` ngoài phần dữ liệu nút và nhãn. Khi `σ` lớn và `d(v)` nhỏ, nhiều ô rỗng.
- **Hash map thưa:** chỉ lưu các cạnh hiện hữu, nên phần ánh xạ nhánh thường là `Θ(V+E)=Θ(V)` mục, cộng dung lượng dự phòng và overhead của mỗi map; vì `E=V-1`, tổng số mục liên kết là tuyến tính theo số nút.
- **Danh sách/vector/cây cân bằng:** lưu một mục cho mỗi cạnh cùng con trỏ hoặc metadata cấu trúc, nên bộ nhớ nhánh là `Θ(E)=Θ(V)`; mỗi mục có thể có overhead khác nhau.

Nếu lưu ký hiệu trên từng cạnh, tổng độ dài nhãn trong Trie thường là `Θ(V)` với Trie ký tự đơn, vì mỗi cạnh mang một ký hiệu. Nếu lưu bản sao toàn bộ khóa ở các nút kết thúc, bộ nhớ bổ sung có thể lên đến `Θ(S)`. Cần nêu rõ khóa có được lưu lại hay chỉ đánh dấu kết thúc.

Ví dụ, nếu `V=100.000`, `σ=256` và mỗi ô mảng dùng một con trỏ 8 byte, riêng mảng con của tất cả nút có thể cần xấp xỉ `100.000 × 256 × 8` byte, chưa tính đối tượng nút. Một cấu trúc thưa chỉ giữ số cạnh thực tế có thể tiết kiệm đáng kể khi bậc trung bình thấp.

## 7. Xóa khóa và thu hồi các nhánh không còn cần

Để xóa một khóa, Trie đi theo đường ký hiệu như khi tìm kiếm, rồi bỏ dấu kết thúc khóa. Nếu một nút sau đó không còn kết thúc khóa nào và không còn con, có thể xóa nút đó. Quá trình thu hồi tiếp tục ngược lên cha cho đến khi gặp nút còn được dùng.

Nếu đường đi có độ dài `L`, việc tìm khóa và đi ngược đường dẫn cần `O(L)` bước cộng chi phí chọn nhánh. Kiểm tra nút có con hay không có thể là `O(1)` nếu mỗi nút duy trì `child_count`; nếu phải quét mảng `σ` ô thì mỗi lần kiểm tra có thể tốn `O(σ)`. Với hash map hoặc danh sách, số con thường có thể lấy từ kích thước container.

Nếu khóa không tồn tại, thao tác dừng tại nhánh thiếu và không thay đổi cấu trúc. Nếu khóa là tiền tố của khóa khác, chỉ xóa dấu kết thúc; không được xóa các nút còn cần cho khóa dài hơn. Nếu nhiều bản ghi có cùng khóa, cần xác định xóa một bản ghi hay xóa toàn bộ khóa, có thể dùng bộ đếm hoặc danh sách giá trị tại nút kết thúc.

## 8. Truy vấn tiền tố và liệt kê kết quả

Truy vấn kiểm tra một tiền tố `P` có đường đi trong Trie hay không cần thời gian theo độ dài tiền tố và cách chọn nhánh. Với mảng hoặc hash map kỳ vọng, thời gian là `O(|P|)` hoặc dừng sớm khi thiếu nhánh.

Nếu cần liệt kê tất cả khóa bắt đầu bằng `P`, trước tiên ta đi đến nút biểu diễn tiền tố, sau đó duyệt cây con. Gọi `V_sub` là số nút trong cây con được duyệt và `S_out` là tổng số ký hiệu phải ghi ra trong các khóa kết quả. Thời gian có dạng:

\[
O\left(|P|+V_{sub}+S_{out}\right),
\]

với giả định mỗi cạnh được chọn trong thời gian hằng số hoặc đã tính chi phí chọn nhánh riêng. Không nên chỉ viết `O(|P|+z)` nếu việc duyệt cây con có thể đi qua nhiều nút không kết thúc khóa; `z` là số khóa kết quả, còn `V_sub` đo lượng cấu trúc phải thăm.

Nếu các nhánh con được lưu theo thứ tự ký hiệu, có thể liệt kê khóa theo thứ tự từ điển bằng DFS. Với hash map không bảo đảm thứ tự, cần sắp xếp các nhánh khi liệt kê nếu đầu ra yêu cầu có thứ tự; chi phí sắp xếp tại mỗi nút phải được tính thêm.

## 9. Nén đường đi: Radix Trie và Patricia Trie

Trie ký tự đơn có thể tạo nhiều nút chỉ có một con, đặc biệt khi khóa dài và ít chia sẻ tiền tố. Có thể nén một chuỗi các cạnh liên tiếp mà các nút trung gian không kết thúc khóa thành một cạnh mang cả chuỗi ký hiệu. Cấu trúc này thường được gọi là radix tree hoặc compressed trie; Patricia trie là một họ cấu trúc nén liên quan, thường dùng trong tìm kiếm bit.

Nén đường đi làm giảm số nút và overhead con trỏ. Tổng số ký hiệu lưu trên nhãn cạnh vẫn phụ thuộc tổng độ dài khóa; khi đi qua cạnh nén, thuật toán phải so sánh các ký hiệu của nhãn. Vì vậy, tìm kiếm vẫn có thể là `O(L)` theo tổng số ký hiệu được kiểm tra, nhưng số lần truy cập nút có thể giảm.

Nén đường đi cần xử lý trường hợp một khóa kết thúc giữa nhãn cạnh hoặc một khóa mới chỉ chia sẻ một phần nhãn. Khi đó, cạnh phải được tách và tạo nút phân nhánh mới. Chi phí cập nhật phụ thuộc cách lưu nhãn (chuỗi con, khoảng chỉ số vào bộ đệm hay bản sao) và thao tác tách nhãn.

## 10. Bảng tổng hợp lựa chọn lưu tập nhánh

| Tiêu chí | Mảng dày | Hash map thưa | Vector/danh sách | Cây cân bằng |
|---|---|---|---|---|
| Tra cứu một nhánh | `O(1)` worst-case | `O(1)` kỳ vọng | `O(d)` với list; `O(log d)` với vector có thứ tự | `O(log d)` worst-case |
| Chèn nhánh | `O(1)` sau khởi tạo | `O(1)` kỳ vọng/khấu hao | `O(1)` thêm cuối nếu không cần thứ tự; `O(d)` với vector có thứ tự | `O(log d)` worst-case |
| Bộ nhớ mỗi nút | `Θ(σ)` | Theo `d`, cộng overhead | Theo `d` | Theo `d`, cộng metadata |
| Tính thứ tự nhánh | Theo chỉ số ký hiệu | Không mặc định có thứ tự | Có thể duy trì thứ tự | Có thứ tự |
| Phù hợp khi | `σ` nhỏ, cố định, tra cứu dày | `σ` lớn, nhánh thưa, cần cập nhật | Bậc nhỏ hoặc cấu trúc ít thay đổi | Cần cận xấu nhất ổn định |

Không có cách lưu tốt nhất cho mọi Trie. Quyết định phụ thuộc kích thước bảng chữ cái, phân bố bậc nhánh, tần suất tra cứu/chèn/xóa, yêu cầu thứ tự và giới hạn bộ nhớ.

## 11. Độ dài khóa và cách mã hóa ký hiệu

Phân tích `O(L)` cần định nghĩa một đơn vị trong `L`. Với văn bản, một “ký tự” có thể là byte UTF-8, code point Unicode hoặc grapheme cluster mà người dùng nhìn thấy. Một ký tự hiển thị có thể gồm nhiều code point; cùng một văn bản cũng có thể có nhiều dạng mã hóa tương đương nếu chưa chuẩn hóa Unicode.

Nếu Trie dùng byte, độ dài `L` là số byte và nhánh có thể lấy theo giá trị byte từ `0` đến `255`. Nếu dùng code point, `L` là số code point và việc ánh xạ ký hiệu sang chỉ số hoặc khóa băm cần được tính trong mô hình. Nếu yêu cầu so khớp không phân biệt hoa thường hoặc chuẩn hóa dấu, bước chuẩn hóa đầu vào có thể thêm chi phí tuyến tính theo độ dài chuỗi.

Đối với khóa có độ dài biến thiên, cận theo số khóa `N` không đủ. Ví dụ một Trie lưu `N` khóa, mỗi khóa dài `L`, có thể có `Θ(NL)` nút nếu các khóa ít chia sẻ tiền tố. Tổng độ dài `S` là đại lượng thích hợp hơn để mô tả công việc xây dựng và lưu dữ liệu.

## 12. Ví dụ định lượng về hai cách lưu nhánh

Giả sử lưu 50.000 khóa gồm chữ thường tiếng Anh, tổng độ dài `S=400.000`, và Trie có `V=250.000` nút. Bảng chữ cái có `σ=26`, nhưng mỗi nút trung bình chỉ có khoảng một nhánh con thực tế.

- Với mảng 26 con trỏ, số ô con trỏ là `250.000 × 26 = 6.500.000` ô. Nếu một con trỏ chiếm 8 byte, phần này khoảng 52 MB, chưa tính nút và allocator.
- Với hash map thưa, số mục ánh xạ nhánh bằng số cạnh, tức `V-1=249.999` mục. Bộ nhớ thực tế còn có bucket, metadata và hệ số tải, nhưng số mục được lưu gần với số cạnh có thật.

Mảng dày có thể nhanh và đơn giản vì bảng chữ cái chỉ có 26 ký hiệu. Hash map thưa có thể giảm bộ nhớ nếu bậc nhánh thấp, nhưng truy cập có chi phí hash và phân bổ động. Để lựa chọn, cần đo trên workload thực tế: số lần tra cứu, số lần cập nhật, phân bố độ dài và phân bố bậc nhánh.

## 13. Những nhầm lẫn thường gặp

**Cho rằng mọi thao tác Trie đều `O(L)` bất kể cách lưu nhánh.** Điều này cần chi phí chọn con `O(1)`. Với danh sách không thứ tự, một bước có thể tốn `O(d)`.

**Chỉ dùng `N` để mô tả kích thước.** Nếu độ dài khóa không cố định, tổng độ dài `S` và độ dài truy vấn `L` mới phản ánh số ký hiệu phải xử lý.

**Nói bộ nhớ Trie luôn là `O(S)`.** Mảng con trỏ dày có thể cần `O(Vσ)`; chỉ cấu trúc nhánh thưa mới có số mục tuyến tính theo số cạnh, cộng overhead.

**Bỏ qua thời gian khởi tạo mảng con.** Tạo một nút với `σ` ô phải khởi tạo các ô rỗng nếu dùng mảng dày; chi phí này có thể chi phối khi `σ` lớn.

**Cho rằng hash map có `O(1)` trong mọi trường hợp.** Đây thường là kỳ vọng hoặc khấu hao dưới giả định băm; không phải bảo đảm xấu nhất vô điều kiện.

**Xóa nút tiền tố khi xóa một khóa.** Nút đó có thể còn là tiền tố của khóa khác hoặc bản thân nó có thể đánh dấu một khóa khác.

**Đếm số khóa đầu ra thay cho toàn bộ công việc duyệt.** Liệt kê tiền tố có thể thăm các nút trung gian không phải nút kết thúc khóa; cần tính kích thước cây con được duyệt.

**Không định nghĩa đơn vị ký hiệu.** Byte, code point và ký tự hiển thị có thể có độ dài khác nhau; cận theo `L` chỉ có nghĩa khi đơn vị được xác định.

## 14. Quy trình phân tích chi phí một Trie

Khi đánh giá một Trie hoặc chọn cách lưu tập nhánh, hãy thực hiện lần lượt:

1. **Xác định khóa:** số lượng `N`, tổng độ dài `S`, độ dài lớn nhất `L_max`, bảng chữ cái `σ` và đơn vị ký hiệu.
2. **Ước lượng cấu trúc:** số nút `V`, số cạnh `V-1` và phân bố bậc `d(v)`; không chỉ dùng bậc trung bình nếu có một số nút rất lớn.
3. **Chọn biểu diễn nhánh:** mảng dày, hash map, vector/danh sách hay cây cân bằng; nêu rõ bảo đảm worst-case, expected hoặc amortized.
4. **Phân tích thao tác:** tìm kiếm, chèn, xóa, kiểm tra tiền tố và liệt kê; cộng chi phí chọn nhánh ở từng mức.
5. **Tính bộ nhớ:** tính số nút, số cạnh, dung lượng container, nhãn cạnh, dấu kết thúc và dữ liệu giá trị được lưu.
6. **Xét cập nhật:** tính chi phí tạo nút, mở rộng hash map, dịch vector, cân bằng cây và thu hồi nhánh rỗng.
7. **Xét yêu cầu đầu ra:** nếu liệt kê theo thứ tự, tính thêm chi phí sắp xếp nhánh; nếu trả nhiều khóa, tính cả số ký hiệu đầu ra.
8. **Kiểm tra đặc điểm dữ liệu:** mức chia sẻ tiền tố, độ dài khóa, bậc nhánh, phân bố truy vấn và tỷ lệ cập nhật.
9. **Đối chiếu thực nghiệm:** đo thời gian và bộ nhớ trên workload đại diện, rồi so sánh với mô hình đã xây dựng.

Trie biến việc so sánh toàn bộ khóa thành quá trình đi theo từng ký hiệu của tiền tố. Độ dài khóa quyết định số mức cần đi qua; cách lưu tập nhánh quyết định chi phí ở mỗi mức và bộ nhớ dành cho các con. Khi tách rõ `N`, `S`, `L`, `V`, `σ` và `d(v)`, ta có thể giải thích chính xác vì sao mảng dày, hash map, danh sách hoặc cây cân bằng phù hợp với những loại dữ liệu và workload khác nhau.
