# Chi phí cấu trúc dữ liệu

## Trie theo độ dài khóa và cách lưu tập nhánh

Trie là cấu trúc cây lưu các khóa theo từng ký hiệu, thường dùng cho chuỗi. Mỗi đường đi từ nút gốc biểu diễn một tiền tố; một nút được đánh dấu kết thúc khóa nếu tiền tố tương ứng cũng là một khóa hoàn chỉnh. Nhờ tổ chức dữ liệu theo tiền tố chung, trie hỗ trợ tìm kiếm chính xác, kiểm tra tiền tố, gợi ý từ và tìm khóa có tiền tố dài nhất.

Chi phí của trie phụ thuộc chủ yếu vào độ dài khóa cần xử lý và cách lưu các nhánh con ở mỗi nút. Nếu mỗi nút có một mảng con cố định cho mọi ký hiệu trong bảng chữ cái, việc đi theo một nhánh có thể rất nhanh nhưng mỗi nút phải dành chỗ cho nhiều nhánh không tồn tại. Nếu chỉ lưu những nhánh thực sự xuất hiện bằng bảng băm, cây tiết kiệm nhiều ô trống nhưng mỗi lần chuyển trạng thái cần tra cứu trong một cấu trúc con có chi phí và bộ nhớ riêng.

Bài học thuộc chương **Chi phí cấu trúc dữ liệu** của module COMPUTER_SCIENCE_ALGORITHM_ANALYSIS. Module học cách phân tích tính đúng đắn, thời gian và bộ nhớ bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời xem xét cận dưới, độ khó tính toán, thuật toán song song, chi phí I/O và đo thực nghiệm. Khi phân tích trie, ta sẽ gắn số phép chuyển theo độ dài khóa với số nút thực tế, kích thước bảng chữ cái và cách biểu diễn tập nhánh.

Sau bài học, người học có thể:

- Mô tả trie bằng nút, cạnh, tiền tố và dấu kết thúc khóa.
- Phân biệt số lượng khóa, tổng độ dài khóa, độ dài khóa lớn nhất và số nút trie.
- Phân tích thời gian tìm kiếm, chèn, xóa và truy vấn tiền tố theo độ dài khóa.
- Tính chi phí bộ nhớ của mảng con đặc, bảng băm thưa, cây tìm kiếm con và danh sách con.
- Giải thích ảnh hưởng của bậc nút đến thời gian tra cứu và cấp phát bộ nhớ.
- So sánh trie thông thường với radix trie có nén đường đi.
- Xử lý khóa trùng, khóa rỗng, khóa là tiền tố của khóa khác và xóa khóa.
- Chọn cách lưu tập nhánh dựa trên kích thước bảng chữ cái, phân bố bậc nút và yêu cầu ứng dụng.
- Phân biệt độ dài ký tự, mã điểm Unicode và số byte khi phân tích khóa văn bản.

## 1. Trie biểu diễn tập khóa như thế nào?

Trie (đọc gần như “try”) là một cây có gốc. Mỗi cạnh mang một ký hiệu. Đường đi từ gốc đến một nút tạo thành một chuỗi tiền tố. Một nút có thể được đánh dấu là kết thúc một khóa đã lưu.

Ví dụ, tập khóa gồm:

- "an"
- "anh"
- "at"
- "ba"

Có thể biểu diễn bằng cây sau:

    (root)
       / \
      a   b
     / \   \
    n*  t*  a*
    |
    h*

Dấu * biểu thị một khóa kết thúc tại nút đó. Cách vẽ rút gọn trên cho thấy:

- "an" là khóa vì nút sau ký hiệu n được đánh dấu kết thúc.
- "anh" là khóa dài hơn bắt đầu bằng "an".
- "at" dùng chung nút đầu a nhưng rẽ sang nhánh t.
- "ba" đi qua nhánh b rồi a.

Trong cấu trúc thật, mỗi nút có thể chứa một tập các liên kết đến nút con, cùng cờ kết thúc khóa và dữ liệu gắn với khóa nếu cần.

### 1.1. Tiền tố và nút kết thúc

Một chuỗi p là tiền tố của khóa k nếu k bắt đầu bằng toàn bộ p. Ví dụ, với khóa "algorithm":

- Chuỗi rỗng là tiền tố.
- "a", "al", "algo" và "algorithm" đều là tiền tố.
- "algorithms" không phải tiền tố của "algorithm".

Mọi nút trên đường đi biểu diễn một tiền tố, nhưng không phải tiền tố nào cũng là một khóa đã lưu. Cờ terminal phân biệt hai trường hợp:

- Nút có terminal = true: tiền tố tại nút là một khóa hoàn chỉnh.
- Nút có terminal = false: tiền tố chỉ là một phần của khóa dài hơn, hoặc là nút trung gian chưa được đánh dấu là khóa.

Nếu lưu một từ điển ánh xạ khóa sang giá trị, nút kết thúc còn có thể giữ payload như định nghĩa, mã định danh hoặc điểm số.

### 1.2. Nút gốc và khóa rỗng

Trie luôn có một nút gốc, kể cả khi chưa lưu khóa nào. Nút gốc biểu diễn tiền tố rỗng.

Nếu ứng dụng cho phép khóa rỗng, chỉ cần đánh dấu nút gốc là kết thúc khóa. Không cần tạo cạnh nào.

### 1.3. Trie không lưu một bản sao đầy đủ của mọi tiền tố

Trong trie thông thường, mỗi ký hiệu được lưu trên một cạnh. Một nút không nhất thiết phải lưu toàn bộ chuỗi từ gốc đến nó; đường đi đã xác định tiền tố.

Cách lưu này cho phép các khóa có chung tiền tố chia sẻ các nút đầu. Ví dụ "computer", "compact" và "company" cùng chia sẻ phần tiền tố "comp" trước khi tách nhánh.

Nếu mỗi nút lại lưu một bản sao của toàn bộ tiền tố, bộ nhớ có thể tăng thêm theo tổng độ dài các tiền tố. Cách phân tích chuẩn của trie giả định mỗi cạnh lưu ký hiệu hoặc tham chiếu đến đoạn khóa, còn tiền tố được xác định bởi đường đi.

## 2. Các đại lượng cần dùng khi phân tích

Để phân tích chi phí trie, không nên chỉ dùng một biến n. Ta cần phân biệt số khóa, độ dài khóa và số nút thực tế.

Gọi:

- n: số khóa được lưu.
- \(L_i\): độ dài khóa thứ i theo đơn vị ký hiệu đang chọn.
- \(L_{\max}=\max_i L_i\): độ dài khóa lớn nhất.
- \(S=\sum_{i=1}^{n}L_i\): tổng độ dài của tất cả khóa.
- \(\sigma\): kích thước bảng chữ cái, tức số ký hiệu có thể xuất hiện.
- \(d(u)\): số nhánh con thực sự có tại nút u.
- V: số nút của trie, tính cả gốc.
- E: số cạnh của trie.

Với một cây có gốc liên thông, mỗi nút khác gốc có đúng một cạnh cha, nên:

\[
E=V-1
\]

Số nút không vượt quá số tiền tố phân biệt cộng một nút gốc:

\[
V\le 1+S
\]

Bất đẳng thức này có thể khá lỏng. Nếu nhiều khóa chia sẻ tiền tố, V nhỏ hơn tổng độ dài S đáng kể.

### 2.1. Ví dụ về chia sẻ tiền tố

Xét hai tập khóa có cùng số khóa:

- Tập A: "mango", "maple", "market".
- Tập B: "abcde", "fghij", "klmno".

Mỗi tập có ba khóa, mỗi khóa dài năm ký hiệu, nên n = 3 và S = 15.

Trong tập A, nhiều khóa cùng bắt đầu bằng "ma", nên các đường đi chia sẻ một số nút. Trong tập B, các khóa tách ngay từ ký hiệu đầu, nên ít chia sẻ tiền tố hơn.

Hai trie có cùng n và S nhưng số nút V có thể khác nhau. Vì vậy, bộ nhớ chính xác phụ thuộc cấu trúc tiền tố của dữ liệu, không chỉ số khóa.

### 2.2. Bậc nút

Bậc con của nút u là \(d(u)\), số ký hiệu khác nhau có cạnh đi ra từ u.

Ta luôn có:

\[
0\le d(u)\le\sigma
\]

Nút có bậc 0 là nút lá. Nút có bậc 1 chỉ có một nhánh con. Nút có bậc lớn có nhiều lựa chọn tiếp theo.

Bậc nút ảnh hưởng trực tiếp đến cách tra cứu con:

- Mảng chỉ số trực tiếp: không cần tìm kiếm theo bậc, nhưng dành chỗ cho cả \(\sigma\) ký hiệu.
- Bảng băm: kỳ vọng tra cứu gần O(1), nhưng cần bộ nhớ cho bảng và xử lý va chạm.
- Cây tìm kiếm: tra cứu thường O(log d(u)).
- Danh sách liên kết: tìm một nhánh có thể O(d(u)).
- Mảng con đã sắp xếp: tìm bằng tìm kiếm nhị phân O(log d(u)), nhưng chèn có thể O(d(u)) do dịch chuyển phần tử.

## 3. Các thao tác cơ bản trên trie

Một trie thường hỗ trợ các thao tác:

- Chèn khóa.
- Tìm kiếm khóa chính xác.
- Kiểm tra có khóa nào bắt đầu bằng tiền tố p hay không.
- Liệt kê các khóa có tiền tố p.
- Xóa một khóa.
- Tìm khóa dài nhất là tiền tố của một chuỗi truy vấn.

Tất cả các thao tác này đi theo ký hiệu của khóa hoặc tiền tố. Nếu khóa truy vấn có độ dài L, một đường đi đầy đủ có tối đa L bước.

### 3.1. Tìm kiếm chính xác

Để tìm khóa k:

1. Bắt đầu tại gốc.
2. Đọc từng ký hiệu của k.
3. Ở mỗi nút, tìm cạnh mang ký hiệu tiếp theo.
4. Nếu không có cạnh, khóa không tồn tại.
5. Nếu đi hết khóa, chỉ trả về có khi nút cuối được đánh dấu kết thúc.

    contains(root, key):
        node = root

        for symbol in key:
            node = child(node, symbol)
            if node does not exist:
                return false

        return node.terminal

Điểm cuối cùng rất quan trọng. Nếu trie chứa "computer", truy vấn "comp" đi đến một nút hợp lệ nhưng chưa chắc "comp" là khóa. Kiểm tra tồn tại khóa phải xem cờ kết thúc.

### 3.2. Chèn khóa

Để chèn khóa k:

1. Bắt đầu từ gốc.
2. Với mỗi ký hiệu, tìm nhánh tương ứng.
3. Nếu nhánh chưa tồn tại, tạo nút con và cạnh mới.
4. Đi tiếp đến cuối khóa.
5. Đánh dấu nút cuối là kết thúc khóa và lưu payload nếu có.

    insert(root, key, value):
        node = root

        for symbol in key:
            next = child(node, symbol)

            if next does not exist:
                next = create_node()
                set_child(node, symbol, next)

            node = next

        node.terminal = true
        node.value = value

Nếu khóa đã tồn tại, thao tác có thể cập nhật payload thay vì tạo đường đi mới. Nếu chỉ lưu tập khóa, thao tác chèn trùng có thể không làm thay đổi cấu trúc.

### 3.3. Kiểm tra tiền tố

Để kiểm tra có khóa nào bắt đầu bằng p hay không, chỉ cần đi theo các ký hiệu của p. Nếu đi hết p mà không mất nhánh, ít nhất một đường khóa đi qua nút đó.

Trong trie được tạo chỉ từ các khóa hợp lệ, một nút không kết thúc nhưng có con vẫn đại diện cho một tiền tố của khóa đã lưu. Vì vậy, kiểm tra tồn tại tiền tố không cần cờ terminal ở nút cuối.

### 3.4. Liệt kê khóa theo tiền tố

Sau khi đi đến nút p, duyệt cây con của nút đó để liệt kê các khóa có tiền tố p.

Chi phí gồm hai phần:

- Đi đến nút tiền tố: phụ thuộc độ dài p.
- Duyệt cây con và tạo kết quả: phụ thuộc số nút hoặc số ký hiệu trong phần kết quả.

Nếu cây con có \(V_p\) nút và tổng số ký hiệu được xuất ra là R, một cận thường dùng là:

\[
O(|p|+V_p+R)
\]

Nếu chỉ cần biết có tồn tại khóa theo tiền tố, không cần duyệt cả cây con; chỉ cần đi đến nút p, nên thời gian theo số ký hiệu là O(|p|) với cách tra cứu con có chi phí hằng số.

## 4. Lưu tập nhánh bằng mảng con đặc

Một cách cài đặt đơn giản là mỗi nút có một mảng gồm \(\sigma\) ô. Ô thứ j chứa con tương ứng với ký hiệu j, hoặc giá trị rỗng nếu nhánh đó không tồn tại.

Ví dụ với bảng chữ cái chữ thường tiếng Anh, ta có thể dùng 26 ô:

    Node:
        terminal: boolean
        value: optional payload
        children[0..25]: Node reference

Ánh xạ ký hiệu sang chỉ số:

\[
index(c)=c-'a'
\]

Khi đó, để đi theo ký hiệu c, ta truy cập trực tiếp:

    next = node.children[index(c)]

Không cần tìm kiếm tuyến tính hay băm trong tập nhánh.

### 4.1. Chi phí thời gian

Nếu phép truy cập mảng là O(1), một lần chuyển cạnh tốn O(1). Với khóa dài L:

- Tìm kiếm: O(L).
- Kiểm tra tiền tố: O(L).
- Chèn: O(L) bước chuyển, cộng chi phí tạo các nút mới.
- Xóa: O(L) bước tìm đường, cộng chi phí gỡ các cạnh cần thiết.

Nếu \(\sigma\) được xem là hằng số, việc khởi tạo mảng con ở mỗi nút cũng có chi phí hằng số. Khi đó chèn và tìm kiếm thường được mô tả là O(L).

Nếu \(\sigma\) là tham số tăng theo đầu vào, cần tính chi phí khởi tạo mảng. Một nút mới cần tạo và khởi tạo \(\sigma\) ô; chèn một khóa có thể tạo tối đa L nút, nên chi phí khởi tạo trong trường hợp xấu có thể là O(L\sigma). Tìm kiếm khóa đã có vẫn cần O(L) lần truy cập.

### 4.2. Chi phí bộ nhớ

Mỗi nút dành \(\sigma\) ô tham chiếu, kể cả các ô không có nhánh. Vì vậy:

\[
S_{\mathrm{dense}}=O(V\sigma)
\]

Nếu mỗi ô tham chiếu chiếm một lượng bộ nhớ cố định, số byte tăng tỷ lệ với V nhân \(\sigma\).

Ví dụ, nếu \(\sigma=26\), mỗi nút có 26 vị trí con. Một nút chỉ có một nhánh vẫn dành chỗ cho 25 nhánh không tồn tại.

Đối với bảng chữ cái nhỏ và cố định, cách này có thể chấp nhận được. Đối với bảng chữ cái lớn, chi phí ô trống có thể áp đảo bộ nhớ thật sự cần cho các cạnh.

### 4.3. Khi nào mảng con đặc phù hợp?

- Bảng chữ cái nhỏ, cố định, chẳng hạn hai ký hiệu nhị phân hoặc 26 chữ cái.
- Trie có nhiều nút bậc cao, nên tỷ lệ ô được dùng tương đối lớn.
- Tra cứu cần ít nhánh điều khiển và truy cập trực tiếp.
- Bộ nhớ đủ lớn và yêu cầu tốc độ tra cứu quan trọng.

Mảng đặc có bố cục dễ dự đoán và truy cập chỉ số trực tiếp. Nhưng không nên chọn nó chỉ vì thao tác tra cứu có O(1); phải tính cả số ô trống trên tất cả nút.

## 5. Lưu tập nhánh bằng cấu trúc thưa

Thay vì dành \(\sigma\) ô ở mọi nút, ta chỉ lưu các cạnh thực sự tồn tại. Một nút có d nhánh sẽ giữ d cặp:

\[
(\text{ký hiệu},\text{tham chiếu nút con})
\]

Trong đó d = \(d(u)\), thường nhỏ hơn nhiều so với \(\sigma\).

Các cách cài đặt phổ biến:

- Bảng băm ánh xạ ký hiệu sang nút con.
- Cây tìm kiếm cân bằng theo ký hiệu.
- Mảng hoặc vector các cặp ký hiệu và nút con.
- Danh sách liên kết các cạnh.

### 5.1. Bảng băm thưa

Mỗi nút có một bảng băm nhỏ chứa những ký hiệu có nhánh. Tra cứu một ký hiệu thường có thời gian kỳ vọng O(1), nếu hàm băm và chính sách xử lý va chạm phù hợp.

Với khóa dài L, tìm kiếm có thời gian kỳ vọng:

\[
O(L)
\]

Chèn cũng có thời gian kỳ vọng O(L), cộng chi phí tạo nút mới và cập nhật bảng băm. Xóa đường đi có thời gian kỳ vọng O(L), không tính phần duyệt để xác định nút nào cần giữ hoặc loại bỏ ngoài đường đã lưu.

Bộ nhớ cho các mục cạnh là O(E). Nếu mỗi nút có một đối tượng bảng băm riêng, còn có chi phí metadata, dung lượng dự phòng và vùng trống của từng bảng. Ở mức tiệm cận với hệ số tải được giới hạn, bộ nhớ thường được mô tả là O(V + E), tức O(V) vì E = V - 1; nhưng hệ số thực tế có thể đáng kể.

#### Va chạm và cận xấu nhất

O(1) của bảng băm thường là kỳ vọng hoặc trung bình theo giả định về hàm băm và phân phối khóa. Nếu nhiều ký hiệu rơi vào cùng cụm va chạm, tra cứu có thể chậm hơn.

Trong mô hình bảng băm chuỗi đơn giản, một lần tra cứu tại nút bậc d có thể xấu đến O(d). Trên một đường đi gồm L nút, cận bảo thủ có thể là tổng các bậc tại những nút được thăm:

\[
O\left(\sum_{u\text{ trên đường đi}}d(u)\right)
\]

Không nên phát biểu O(L) như một cận xấu nhất vô điều kiện nếu cấu trúc băm không có bảo đảm tương ứng.

### 5.2. Cây tìm kiếm cân bằng cho các nhánh

Một nút có thể lưu các nhánh con trong cây tìm kiếm cân bằng, sắp xếp theo ký hiệu.

Nếu nút có d nhánh, tìm một ký hiệu mất:

\[
O(\log(d+1))
\]

Với khóa dài L, thời gian tìm kiếm có cận:

\[
O\left(\sum_{j=1}^{L}\log(d_j+1)\right)
\]

trong đó \(d_j\) là bậc của nút ở bước j. Vì \(d_j\le\sigma\), ta có cận trên đơn giản:

\[
O(L\log(\sigma+1))
\]

Cách này có cận xấu nhất xác định tốt hơn bảng băm thông thường, nhưng mỗi nút phải lưu cấu trúc cây tìm kiếm và các liên kết cân bằng, làm tăng hệ số bộ nhớ và chi phí cấp phát.

### 5.3. Mảng con đã sắp xếp

Một nút có thể giữ vector các cặp ký hiệu-con theo thứ tự ký hiệu. Tìm nhánh bằng tìm kiếm nhị phân:

\[
O(\log(d+1))
\]

Chèn một cạnh mới vào vector đã sắp xếp có thể phải dịch chuyển O(d) phần tử. Vì vậy:

- Tìm kiếm: O(log(d + 1)) cho một bước.
- Chèn nhánh mới: O(d) ở nút đó do dịch chuyển.
- Xóa nhánh: có thể cần O(d) để dịch chuyển các phần tử còn lại.

Vector thường có bố cục liên tục, ít overhead và tận dụng cache tốt. Với bậc nhỏ, tìm tuyến tính thậm chí có thể nhanh hơn tìm kiếm nhị phân do chi phí điều khiển thấp.

### 5.4. Danh sách liên kết

Danh sách liên kết chỉ lưu những cạnh tồn tại và dễ thêm một cạnh ở đầu danh sách. Nhưng để tìm ký hiệu c, cần duyệt các cạnh cho đến khi thấy c hoặc hết danh sách.

Một lần chuyển tại nút u tốn O(d(u)). Trên khóa dài L:

\[
O\left(\sum_{j=1}^{L}d_j\right)
\]

Cách này phù hợp khi bậc mỗi nút rất nhỏ hoặc thao tác chủ yếu là thêm cạnh, nhưng có thể chậm khi nút có nhiều nhánh.

## 6. So sánh các cách lưu tập nhánh

Bảng sau tóm tắt chi phí cho một nút có d nhánh thực sự, trong bảng chữ cái kích thước \(\sigma\).

| Cách lưu con | Tra cứu một nhánh | Thêm/xóa nhánh | Bộ nhớ tại nút | Đặc điểm |
|---|---:|---:|---:|---|
| Mảng đặc | O(1) | O(1) sau khi có mảng | O(\(\sigma\)) | Nhanh, nhiều ô trống nếu d nhỏ |
| Hash map | O(1) kỳ vọng | O(1) kỳ vọng | O(d) mục, có overhead | Linh hoạt, phụ thuộc chất lượng băm |
| Cây cân bằng | O(log(d + 1)) | O(log(d + 1)) | O(d) | Có cận xấu nhất rõ ràng |
| Vector đã sắp xếp | O(log(d + 1)) | O(d) | O(d) | Gọn, truy cập liên tục, chèn phải dịch |
| Danh sách liên kết | O(d) | O(1) nếu thêm đầu | O(d) | Dễ cài đặt, tra cứu tuần tự |

Với trie có V nút và E cạnh:

- Mảng đặc: O(V\sigma) ô con.
- Cấu trúc thưa: O(V + E) phần tử cấu trúc, cộng overhead theo cách cài đặt.
- Vì E = V - 1, số mục cạnh của cấu trúc thưa là O(V).

### 6.1. Ví dụ về chi phí ô trống

Giả sử bảng chữ cái có \(\sigma=256\) giá trị byte. Trie có V = 100.000 nút, nhưng trung bình mỗi nút chỉ có 1,4 nhánh con.

Mảng đặc dành:

\[
100.000\times256=25.600.000
\]

ô tham chiếu.

Số cạnh thực tế chỉ là:

\[
E=99.999
\]

Một cấu trúc thưa lưu xấp xỉ một mục cho mỗi cạnh, cộng metadata và overhead. Chênh lệch số vị trí con là rất lớn.

Tuy nhiên, một bảng băm riêng cho từng nút cũng có overhead đáng kể. Nếu phần lớn nút chỉ có một hoặc hai con, một vector nhỏ hoặc biểu diễn cạnh gọn có thể tiết kiệm bộ nhớ hơn hash map.

### 6.2. Trung bình bậc không quyết định toàn bộ chi phí

Hai trie có cùng V và cùng số cạnh nhưng phân bố bậc khác nhau. Một trie có vài nút bậc cao, nhiều nút bậc 1; trie khác có nhiều nút bậc vừa.

- Mảng đặc phụ thuộc V và \(\sigma\), không phụ thuộc trực tiếp phân bố d.
- Cấu trúc thưa lưu theo tổng số cạnh, nhưng overhead có thể phụ thuộc số nút có bảng con.
- Cây cân bằng và vector chịu chi phí tra cứu/chèn theo từng d(u).
- Danh sách liên kết chịu chi phí tìm kiếm theo d(u).

Vì vậy, khi chọn cấu trúc con, nên xem phân bố bậc nút chứ không chỉ bậc trung bình.

## 7. Phân tích thời gian theo độ dài khóa

Giả sử khóa truy vấn có độ dài L.

Mỗi ký hiệu được xử lý tối đa một lần trên đường đi từ gốc. Nếu tra cứu nhánh ở mỗi nút có chi phí hằng số, số bước chuyển là O(L).

### 7.1. Mảng đặc

Mỗi ký hiệu chọn trực tiếp một ô con:

\[
T_{\mathrm{search}}(L)=O(L)
\]

Với thao tác chèn, nếu \(\sigma\) là hằng số, khởi tạo nút mới là O(1), nên:

\[
T_{\mathrm{insert}}(L)=O(L)
\]

Nếu \(\sigma\) là tham số không cố định và mỗi nút mới phải khởi tạo \(\sigma\) ô, chi phí chèn có thể là O(L\sigma).

### 7.2. Hash map thưa

Tra cứu mỗi ký hiệu có thời gian kỳ vọng O(1), nên:

\[
\mathbb{E}[T_{\mathrm{search}}(L)]=O(L)
\]

Đây là kỳ vọng theo giả định về bảng băm. Cận xấu nhất phụ thuộc số va chạm và cách xử lý chúng.

### 7.3. Cây cân bằng hoặc vector đã sắp xếp

Với cây cân bằng, mỗi bước tra cứu O(log(d_j + 1)). Do đó:

\[
T_{\mathrm{search}}(L)=
O\left(\sum_{j=1}^{L}\log(d_j+1)\right)
\]

Một cận đơn giản là O(L log(\(\sigma+1\))).

Vector đã sắp xếp có cùng cận tìm kiếm theo bậc, nhưng thao tác chèn hoặc xóa một nhánh mới có thể cần dịch chuyển O(d_j) phần tử tại nút tương ứng.

### 7.4. Thời gian theo số khóa n

Với trie, tìm một khóa không nhất thiết cần O(log n) hoặc O(n) lần so sánh toàn bộ khóa. Số bước chủ yếu phụ thuộc độ dài khóa L.

Tuy nhiên, n ảnh hưởng gián tiếp đến:

- Số nút V và cạnh E.
- Bậc nút d(u).
- Bộ nhớ của cấu trúc con.
- Chi phí xây dựng trie từ toàn bộ tập khóa.
- Chi phí liệt kê kết quả theo tiền tố.

Do đó, phát biểu “tìm kiếm trie O(L)” chỉ đầy đủ khi nêu cách tra cứu nhánh có chi phí O(1) (hoặc kỳ vọng O(1)).

## 8. Chi phí xây dựng trie từ nhiều khóa

Giả sử chèn n khóa với tổng độ dài:

\[
S=\sum_{i=1}^{n}L_i
\]

Mỗi ký hiệu của mỗi khóa được xét một lần. Nếu tra cứu và tạo cạnh có chi phí kỳ vọng hoặc khấu hao O(1), thời gian xây dựng là:

\[
O(S)
\]

Với mảng đặc và bảng chữ cái cố định, thời gian chèn theo tổng độ dài cũng là O(S). Nếu \(\sigma\) tăng và khởi tạo mảng con tốn O(\sigma) cho mỗi nút mới, tổng chi phí khởi tạo có thể lên đến O(V\sigma), cộng O(S) bước duyệt ký hiệu.

### 8.1. Vì sao tổng độ dài là đại lượng phù hợp?

Một tập có 10.000 khóa dài 5 ký hiệu cần xử lý khoảng 50.000 ký hiệu khi chèn từng khóa. Một tập có 10 khóa dài 10.000 ký hiệu cần xử lý khoảng 100.000 ký hiệu.

Số khóa n riêng lẻ không phản ánh hết công việc. Tổng độ dài S mô tả số ký hiệu đầu vào cần đi qua.

### 8.2. Chia sẻ tiền tố giúp giảm số nút

Khi nhiều khóa có tiền tố chung, trie tái sử dụng đường đi đã có. Một ký hiệu của khóa mới có thể chỉ cần tra cứu một cạnh hiện có, không phải cấp phát nút mới.

Số thao tác duyệt vẫn tỷ lệ với S nếu từng khóa được chèn đầy đủ, nhưng số nút được tạo chỉ bằng số tiền tố mới phát sinh.

### 8.3. Khóa trùng

Nếu chèn cùng một khóa nhiều lần:

- Trie không cần tạo thêm nút.
- Cờ terminal vẫn là true.
- Nếu lưu giá trị, cần xác định chính sách: ghi đè, giữ giá trị cũ, cộng dồn hoặc lưu danh sách bản ghi.

Chính sách dữ liệu trùng ảnh hưởng ngữ nghĩa và bộ nhớ payload, nhưng không làm tăng số nút đường đi nếu khóa giống hệt nhau.

## 9. Xóa khóa và thu hồi nhánh không còn cần thiết

Xóa khóa k không đơn giản là xóa nút cuối ngay lập tức. Nút đó có thể đồng thời là tiền tố của một khóa khác.

Ví dụ, trie lưu "an" và "anh". Nếu xóa "an", nút kết thúc "an" phải bỏ cờ terminal, nhưng nhánh "h" vẫn cần để giữ khóa "anh".

Quy trình xóa:

1. Đi theo khóa k từ gốc và lưu lại đường đi.
2. Nếu thiếu cạnh hoặc nút cuối không được đánh dấu terminal, khóa không tồn tại.
3. Bỏ cờ terminal và payload tại nút cuối.
4. Đi ngược đường đi; xóa một nút nếu nó không còn là kết thúc khóa và không còn con.
5. Dừng khi gặp nút còn terminal, còn con hoặc đến gốc.

    delete(root, key):
        node = root
        path = danh sách rỗng

        for symbol in key:
            nếu không có child(node, symbol):
                return false

            next = child(node, symbol)
            thêm (node, symbol, next) vào path
            node = next

        if node.terminal == false:
            return false

        node.terminal = false
        xóa payload của node

        for entry in path đi ngược:
            parent, symbol, child_node = entry

            if child_node.terminal or child_node has children:
                break

            remove_child(parent, symbol)

        return true

### 9.1. Độ phức tạp xóa

Tìm đường đi cần L bước. Duyệt ngược tối đa L nút.

Nếu thao tác xóa một cạnh có chi phí O(1) kỳ vọng trong bảng băm hoặc O(log d) trong cây cân bằng, tổng chi phí tương ứng là O(L) kỳ vọng hoặc O(L log \(\sigma\)) theo cận đơn giản.

Nếu danh sách liên kết phải tìm lại cạnh để gỡ, mỗi thao tác xóa có thể tốn O(d(u)); vector có thể phải dịch chuyển O(d(u)) phần tử.

Lưu đường đi cần O(L) tham chiếu phụ. Nếu dùng đệ quy để đi xuống rồi xóa khi quay lui, ngăn xếp lời gọi cũng có thể dùng O(L) bộ nhớ.

### 9.2. Không xóa nút còn đại diện cho tiền tố cần thiết

Một nút chỉ được thu hồi khi đồng thời:

- Không đánh dấu kết thúc khóa.
- Không có nút con.

Điều kiện này bảo đảm mọi khóa còn lại vẫn có đường đi đầy đủ từ gốc.

## 10. Truy vấn tiền tố, gợi ý và tiền tố dài nhất

Trie đặc biệt hữu ích khi ứng dụng cần thao tác trên tiền tố thay vì chỉ so sánh khóa hoàn chỉnh.

### 10.1. Kiểm tra tiền tố tồn tại

Với tiền tố p dài P, đi qua P cạnh. Nếu mọi cạnh đều tồn tại, có ít nhất một khóa đi qua nút cuối trong trie được xây dựng từ các khóa.

Thời gian là O(P) nếu tra cứu mỗi nhánh O(1), hoặc O(P) kỳ vọng với hash map.

### 10.2. Liệt kê tất cả khóa có tiền tố

Sau khi tìm được nút p, duyệt tất cả nút trong cây con và phát ra những nút terminal.

Nếu cây con có \(V_p\) nút, chi phí duyệt là O(\(V_p\)) trước khi tính việc tạo chuỗi kết quả. Nếu xuất toàn bộ khóa, cần cộng số ký hiệu được ghi ra.

Có thể dùng một bộ đệm đường đi:

- Bắt đầu bằng tiền tố p.
- Khi đi xuống cạnh c, thêm c vào bộ đệm.
- Khi gặp nút terminal, xuất bộ đệm.
- Khi quay lui, bỏ ký hiệu cuối.

Cách này tránh tạo một chuỗi tiền tố mới ở mọi nút, nhưng bộ đệm vẫn cần tối đa độ sâu của trie.

### 10.3. Tự động hoàn thành

Autocomplete thường thực hiện hai bước:

1. Đi đến nút biểu diễn tiền tố người dùng đã nhập.
2. Liệt kê hoặc xếp hạng các khóa trong cây con.

Nếu cần trả về k gợi ý đầu tiên theo tần suất, trie có thể lưu thông tin phụ tại mỗi nút, chẳng hạn điểm cao nhất trong cây con hoặc một danh sách ngắn các gợi ý tốt nhất. Thông tin phụ giúp truy vấn nhanh hơn nhưng tăng bộ nhớ và chi phí cập nhật khi chèn, xóa hoặc thay đổi điểm.

Không có một độ phức tạp duy nhất cho autocomplete; nó phụ thuộc số kết quả được duyệt, cách xếp hạng và metadata được lưu.

### 10.4. Tìm tiền tố dài nhất khớp

Cho chuỗi truy vấn q, ta đi theo trie cho đến khi không còn cạnh phù hợp. Trong lúc đi, ghi nhớ vị trí sâu nhất có nút terminal.

Vị trí terminal sâu nhất là khóa dài nhất trong trie cũng là tiền tố của q.

Ví dụ, nếu trie lưu "a", "app" và "apple", truy vấn "application" có thể trả về "app" nếu đường đi tiếp tục đến ký hiệu không tồn tại trước khi hoàn thành "apple".

Thời gian là O(L) với L là độ dài chuỗi truy vấn và tra cứu nhánh O(1).

## 11. Nén đường đi: Radix trie và Patricia trie

Trie thông thường tạo một nút cho mỗi tiền tố mới. Nếu có nhiều đoạn đường chỉ gồm các nút bậc 1 và không kết thúc khóa, ta có thể gộp chúng thành một cạnh mang nhiều ký hiệu.

Cấu trúc này thường được gọi là radix trie hoặc compact trie. Một số biến thể nhị phân được gọi là Patricia trie.

Ví dụ, thay vì chuỗi nút cho "c" → "o" → "m" → "p" → "u" → "t" → "e" → "r", một cạnh có thể lưu đoạn "computer" nếu giữa hai điểm phân nhánh không có khóa kết thúc.

### 11.1. Lợi ích về bộ nhớ

Nén đường đi làm giảm số nút và số đối tượng cạnh. Điều này hữu ích khi:

- Khóa dài.
- Nhiều đường đi có bậc 1.
- Nút và bảng con có overhead lớn.
- Dữ liệu có ít điểm phân nhánh.

Nếu lưu nhãn cạnh bằng chuỗi con hoặc đoạn tham chiếu đến dữ liệu gốc, có thể tránh sao chép mọi ký hiệu. Nếu sao chép nhãn, phải tính thêm tổng độ dài các nhãn.

### 11.2. Chi phí so sánh nhãn cạnh

Khi đi theo một cạnh có nhãn dài r, thuật toán phải so sánh tối đa r ký hiệu của nhãn với phần tương ứng của khóa truy vấn.

Trên toàn bộ đường đi, các đoạn nhãn không chồng lặp về vị trí khóa. Tổng số ký hiệu được so sánh vẫn bị chặn bởi O(L), nếu việc chọn cạnh đầu tiên có chi phí hằng số hoặc kỳ vọng hằng số.

Nén đường đi giảm số lần truy cập nút, nhưng không loại bỏ chi phí đọc các ký hiệu của khóa.

### 11.3. Khi chèn khóa mới

Nếu khóa mới chỉ khớp một phần nhãn cạnh, cần tách cạnh thành các đoạn:

- Tiền tố chung giữ ở cạnh hiện tại.
- Phần còn lại của nhãn cũ trở thành một nhánh.
- Phần còn lại của khóa mới trở thành nhánh khác.
- Nếu khóa mới kết thúc ngay tại điểm tách, nút phân nhánh được đánh dấu terminal.

Việc tách cạnh làm cấu trúc phức tạp hơn nhưng vẫn bảo toàn quan hệ tiền tố.

### 11.4. Khi nào dùng trie nén?

Trie nén phù hợp khi cần giảm số nút và overhead bộ nhớ, đặc biệt với các khóa dài có ít điểm phân nhánh. Trie thông thường dễ cài đặt và có cấu trúc trực tiếp hơn. Việc lựa chọn phụ thuộc vào mật độ tiền tố, yêu cầu cập nhật và chi phí quản lý nhãn cạnh.

## 12. Bảng chữ cái và mã hóa ký tự

Độ dài khóa L chỉ có ý nghĩa sau khi xác định đơn vị ký hiệu.

Với dữ liệu văn bản, một “ký tự” có thể được hiểu là:

- Byte.
- Mã điểm Unicode (code point).
- Cụm tự vị mà người dùng nhìn thấy (grapheme cluster).
- Ký hiệu đã chuẩn hóa theo quy tắc của ứng dụng.

Các cách đếm này không luôn giống nhau.

### 12.1. Trie theo byte

Nếu lưu chuỗi UTF-8 theo byte, bảng chữ cái có tối đa 256 giá trị. Mỗi bước đi theo một byte.

Ưu điểm:

- Bảng chữ cái cố định.
- Có thể dùng mảng 256 nhánh hoặc cấu trúc thưa.
- So sánh và lưu trữ trực tiếp theo biểu diễn byte.

Nhược điểm:

- Một mã điểm Unicode có thể gồm nhiều byte.
- Trie có thể có các nút trung gian nằm giữa các byte của cùng một mã điểm.
- Độ dài đường đi đo bằng số byte, không phải số ký tự hiển thị.

Nếu khóa có L mã điểm và được mã hóa UTF-8 với B byte, thời gian theo byte là O(B), với B phụ thuộc nội dung và có thể lớn hơn L.

### 12.2. Trie theo mã điểm Unicode

Nếu mỗi cạnh mang một mã điểm Unicode, độ dài khóa tính theo số mã điểm. Không thể dùng một mảng con đặc có kích thước toàn bộ không gian Unicode ở mọi nút một cách thực tế.

Cấu trúc thưa thường phù hợp hơn vì mỗi nút chỉ có một số ít mã điểm xuất hiện làm ký hiệu tiếp theo.

Cần quyết định rõ việc chuẩn hóa Unicode, phân biệt hoa thường và xử lý dấu. Hai chuỗi có hình thức hiển thị giống nhau đôi khi có biểu diễn mã khác nhau. Nếu ứng dụng muốn xem chúng là cùng khóa, phải chuẩn hóa trước khi chèn và tìm kiếm theo cùng một quy tắc.

### 12.3. Chuẩn hóa là một phần chi phí xử lý khóa

Nếu mỗi khóa phải được chuẩn hóa hoặc chuyển chữ hoa thành chữ thường trước khi thao tác trie, chi phí tiền xử lý phải được tính riêng.

Gọi B là số byte đầu vào. Một bước quét và chuẩn hóa tuyến tính thường tốn O(B) thời gian, nhưng một số phép chuẩn hóa có thể cần xử lý nhiều ký hiệu cùng nhau hoặc tạo chuỗi mới.

Phân tích tổng thể nên ghi:

\[
T_{\mathrm{total}}=
T_{\mathrm{normalize}}+
T_{\mathrm{trie}}
\]

Không nên chỉ báo O(L) cho trie nếu ứng dụng thực tế còn phải giải mã, chuẩn hóa hoặc chuyển đổi bảng chữ cái.

## 13. Cách chọn biểu diễn con theo bậc nút

Không nhất thiết mọi nút phải dùng cùng một cấu trúc lưu con. Có thể chọn cách lưu dựa trên bậc d(u).

Một chiến lược lai thường gặp:

- Nút có 0 hoặc 1 con: lưu trực tiếp một tham chiếu hoặc một cặp ký hiệu-con.
- Nút có vài con: dùng vector nhỏ hoặc mảng tuyến tính.
- Nút có nhiều con: chuyển sang hash map hoặc cây tìm kiếm.

Mục tiêu là giảm overhead ở các nút bậc thấp mà vẫn tra cứu nhanh ở nút bậc cao.

### 13.1. Chi phí chuyển đổi cấu trúc

Nếu một nút bắt đầu bằng vector nhỏ rồi được chuyển sang hash map khi số con vượt ngưỡng t, quá trình chuyển đổi phải sao chép t mục hiện tại vào cấu trúc mới.

Chi phí chuyển đổi tại một nút là O(t) kỳ vọng với hash map. Nếu chỉ chuyển một lần và sau đó dùng hash map, chi phí này có thể được phân bổ cho những lần thêm cạnh làm tăng bậc nút. Tuy nhiên, muốn gọi đó là phân tích khấu hao cần nêu rõ chính sách chuyển đổi và số lần chuyển đổi.

Một cách đơn giản hơn là xem chi phí chuyển đổi là chi phí một lần tại nút đó, rồi cộng vào chi phí xây dựng trie.

### 13.2. Ngưỡng phụ thuộc môi trường

Không có một ngưỡng t tối ưu cho mọi hệ thống. Nó phụ thuộc:

- Kích thước tham chiếu.
- Overhead của đối tượng và bảng băm.
- Chi phí cấp phát.
- Cache CPU.
- Phân bố bậc nút thực tế.
- Tần suất tìm kiếm, chèn và xóa.

Phân tích tiệm cận cho biết xu hướng; đo thực nghiệm giúp chọn ngưỡng phù hợp trong triển khai.

## 14. Bộ nhớ tổng thể của trie

Gọi V là số nút, E = V - 1 là số cạnh, n là số khóa và S là tổng độ dài khóa.

Một nút thường chứa:

- Cờ terminal.
- Payload hoặc tham chiếu đến payload nếu nút kết thúc khóa.
- Cấu trúc lưu các cạnh con.
- Có thể có metadata như số khóa trong cây con hoặc điểm xếp hạng.

Bộ nhớ tổng có thể phân thành:

\[
S_{\mathrm{total}}=
S_{\mathrm{nodes}}+
S_{\mathrm{edges}}+
S_{\mathrm{payload}}+
S_{\mathrm{key\ storage}}+
S_{\mathrm{metadata}}
\]

### 14.1. Mảng đặc

Mỗi nút dành \(\sigma\) vị trí con:

\[
S_{\mathrm{children}}=O(V\sigma)
\]

Cộng metadata và payload:

\[
S_{\mathrm{total}}=
O(V\sigma+S_{\mathrm{payload}})
\]

nếu không lưu thêm bản sao khóa đầy đủ.

### 14.2. Cấu trúc thưa

Mỗi cạnh được lưu một lần:

\[
S_{\mathrm{edges}}=O(E)=O(V)
\]

Cộng nút và metadata:

\[
S_{\mathrm{total}}=
O(V+E+S_{\mathrm{payload}})
=O(V+S_{\mathrm{payload}})
\]

theo mô hình đếm mục cấu trúc, chưa tính hệ số overhead cụ thể của từng bảng băm, vector hoặc đối tượng.

### 14.3. Lưu bản sao khóa tại nút terminal

Một số triển khai lưu toàn bộ khóa tại nút kết thúc để dễ trả kết quả. Khi đó, ngoài cạnh trie, bộ nhớ chuỗi có thể là O(S) nếu lưu một bản sao cho mỗi khóa.

Nếu mỗi khóa chỉ được lưu một lần trong vùng dữ liệu gốc và nút terminal giữ tham chiếu hoặc đoạn chỉ số, phần bộ nhớ bổ sung có thể nhỏ hơn. Cần xem cách cài đặt thực tế thay vì mặc định trie luôn hoặc không bao giờ lưu chuỗi đầy đủ.

### 14.4. Payload có thể chi phối bộ nhớ

Nếu mỗi khóa gắn với một đối tượng lớn, payload có thể chiếm nhiều bộ nhớ hơn cấu trúc trie. Khi đó, tối ưu số ô con không chắc đem lại mức tiết kiệm lớn nhất.

Phân tích cần phân biệt bộ nhớ chỉ dành cho chỉ mục với bộ nhớ của dữ liệu mà chỉ mục trỏ đến.

## 15. So sánh trie với bảng băm và cây tìm kiếm

Trie không phải lựa chọn tốt nhất cho mọi kiểu tra cứu.

| Cấu trúc | Tìm khóa chính xác | Truy vấn tiền tố | Bộ nhớ và đặc điểm |
|---|---|---|---|
| Trie | O(L) với nhánh O(1) | Tự nhiên, theo tiền tố | Có thể nhiều nút; phụ thuộc cách lưu nhánh |
| Hash table | O(L) kỳ vọng để băm và xác minh khóa | Không hỗ trợ tự nhiên | Thường gọn hơn nếu chỉ cần tra cứu chính xác |
| Cây tìm kiếm cân bằng theo khóa | O(L log n) trong mô hình so sánh chuỗi có chi phí O(L) mỗi lần so sánh ở cận đơn giản | Có thể duyệt theo khoảng và tiền tố | Lưu n khóa; giữ thứ tự khóa |
| Mảng khóa đã sắp xếp | O(L log n) cho tìm kiếm nhị phân theo so sánh chuỗi | Có thể tìm cận đầu rồi duyệt đoạn | Tìm kiếm tốt, chèn/xóa thường tốn O(n) dịch chuyển tham chiếu |

### 15.1. Khi hash table phù hợp hơn

Nếu ứng dụng chỉ cần kiểm tra một khóa đầy đủ có tồn tại hay không, bảng băm thường là lựa chọn đơn giản. Nó không cần tạo một nút cho từng tiền tố.

Tuy nhiên, để liệt kê tất cả khóa bắt đầu bằng một tiền tố, bảng băm không có cấu trúc trực tiếp. Có thể phải quét toàn bộ khóa hoặc xây dựng thêm chỉ mục.

### 15.2. Khi trie phù hợp hơn

Trie hữu ích khi ứng dụng cần:

- Gợi ý từ theo tiền tố.
- Tự động hoàn thành.
- Tìm tiền tố dài nhất.
- Tra cứu đường dẫn hoặc tên miền theo thành phần.
- Tìm kiếm chuỗi nhị phân theo bit.
- Duyệt khóa theo thứ tự từ điển.

Đổi lại, trie cần bộ nhớ cho các tiền tố và cạnh, nên cách biểu diễn con có ảnh hưởng lớn đến hiệu quả.

## 16. Ví dụ lựa chọn cấu trúc

### 16.1. Tập khóa nhị phân

Nếu mọi khóa chỉ gồm "0" và "1", \(\sigma=2\). Mỗi nút có hai ô con là một biểu diễn đặc rất gọn.

Tìm kiếm khóa dài L cần O(L) lần truy cập. Bộ nhớ con là O(2V) = O(V).

Trong trường hợp này, cấu trúc thưa có thể thêm overhead bảng băm không cần thiết.

### 16.2. Từ điển chữ thường

Với 26 chữ cái, mảng 26 con có thể là lựa chọn hợp lý khi trie có mật độ nhánh đủ cao hoặc tốc độ truy cập quan trọng.

Nếu phần lớn nút chỉ có một con, cấu trúc thưa hoặc trie nén có thể giảm đáng kể bộ nhớ.

### 16.3. Chỉ mục URL hoặc chuỗi byte

Bảng chữ cái byte có tối đa 256 giá trị. Một mảng 256 tham chiếu tại mọi nút có thể rất tốn kém nếu trie có hàng triệu nút và mỗi nút chỉ có vài nhánh.

Hash map, vector nhỏ hoặc biểu diễn cạnh thưa thường đáng cân nhắc hơn. Nếu URL được phân tách theo dấu "/" hoặc thành phần tên miền, một trie theo thành phần có thể phù hợp hơn trie theo từng byte, tùy truy vấn cần hỗ trợ.

### 16.4. Bảng chữ cái Unicode

Không gian mã điểm lớn và dữ liệu thường thưa. Mảng con đặc toàn bộ miền Unicode tại mỗi nút gần như không phù hợp. Cấu trúc thưa theo mã điểm, kết hợp chuẩn hóa nhất quán, là lựa chọn tự nhiên hơn.

## 17. Cận thời gian và bộ nhớ trong các trường hợp khác nhau

Bảng dưới đây dùng L cho độ dài khóa truy vấn, V cho số nút và d_j cho bậc các nút trên đường đi.

| Thao tác | Mảng đặc | Hash map thưa | Cây cân bằng theo nút |
|---|---:|---:|---:|
| Tìm khóa dài L | O(L) | O(L) kỳ vọng | \(O(\sum_j\log(d_j+1))\) |
| Kiểm tra tiền tố dài P | O(P) | O(P) kỳ vọng | \(O(\sum_{j=1}^{P}\log(d_j+1))\) |
| Chèn khóa | O(L) nếu \(\sigma\) cố định; có thể O(L\sigma) khi khởi tạo nút | O(L) kỳ vọng | \(O(\sum_j\log(d_j+1))\), cộng tạo nút |
| Xóa khóa | O(L) với thao tác cạnh O(1) | O(L) kỳ vọng | \(O(\sum_j\log(d_j+1))\), cộng thu hồi nút |
| Bộ nhớ cạnh | O(V\(\sigma\)) | O(E) mục cộng overhead | O(E) mục cộng metadata cân bằng |

Các cận là cho mô hình cấu trúc tương ứng. Với hash map, O(L) là kỳ vọng dưới giả định băm phù hợp; không phải cận xấu nhất vô điều kiện. Với mảng đặc, thời gian truy cập trực tiếp O(1) nhưng chi phí khởi tạo và bộ nhớ phụ thuộc \(\sigma\).

### 17.1. Cận theo tổng dữ liệu

Nếu xây dựng trie bằng cách chèn toàn bộ khóa, tổng độ dài là S. Với cấu trúc nhánh có chi phí O(1) kỳ vọng hoặc hằng số:

\[
T_{\mathrm{build}}=O(S)
\]

Với mảng đặc có chi phí khởi tạo \(\sigma\) ô cho mỗi nút mới:

\[
T_{\mathrm{build}}=O(S+V\sigma)
\]

Bộ nhớ:

- Mảng đặc: O(V\(\sigma\)).
- Cấu trúc thưa: O(V + E) = O(V) mục cấu trúc, cộng payload và dữ liệu khóa nếu lưu bản sao.

### 17.2. Cận xấu nhất khác cận kỳ vọng

Nếu dùng hash map, cần ghi rõ giả định về hàm băm. Một triển khai có thể có thời gian kỳ vọng O(L), nhưng khi va chạm nghiêm trọng, một bước tra cứu có thể tốn theo bậc nút.

Nếu yêu cầu cận xấu nhất xác định, có thể dùng cây cân bằng cho các nhánh hoặc cấu trúc có bảo đảm thời gian phù hợp.

## 18. Đo thực nghiệm và quyết định triển khai

Phân tích tiệm cận cho biết cách chi phí tăng theo kích thước đầu vào, nhưng không mô tả đầy đủ overhead cấp phát, cache và bố cục bộ nhớ.

Khi so sánh hai cách lưu nhánh, hãy đo trên cùng một tập khóa và cùng tập truy vấn.

Các đại lượng nên ghi:

- Số khóa n.
- Tổng độ dài S và độ dài lớn nhất \(L_{\max}\).
- Số nút V và số cạnh E.
- Phân bố bậc nút, chẳng hạn tỷ lệ nút có 0, 1, 2 hoặc nhiều con.
- Dung lượng bộ nhớ thực tế.
- Thời gian xây dựng.
- Thời gian tìm kiếm thành công và thất bại.
- Thời gian truy vấn tiền tố và liệt kê kết quả.
- Thời gian chèn và xóa nếu ứng dụng cập nhật thường xuyên.

### 18.1. Thiết kế dữ liệu thử

Nên có nhiều nhóm dữ liệu:

1. Khóa ngẫu nhiên, ít chia sẻ tiền tố.
2. Khóa có tiền tố chung dài.
3. Khóa rất ngắn và số lượng lớn.
4. Khóa dài với nhiều nút bậc 1.
5. Bảng chữ cái nhỏ như nhị phân hoặc chữ thường.
6. Dữ liệu byte hoặc Unicode với phân bố ký hiệu thưa.
7. Truy vấn thành công, truy vấn thất bại sớm và thất bại ở ký hiệu cuối.
8. Truy vấn tiền tố trả về rất ít hoặc rất nhiều khóa.

### 18.2. Đọc kết quả benchmark

Nếu mảng đặc nhanh hơn nhưng dùng nhiều bộ nhớ, đó có thể là đánh đổi hợp lý khi RAM đủ lớn. Nếu vector nhỏ nhanh hơn hash map ở nút bậc thấp, nguyên nhân có thể là overhead bảng băm và cache.

Không nên suy ra cấu trúc nào luôn tốt hơn từ một bộ dữ liệu. Trie nhạy với phân bố tiền tố và bậc nút, vì vậy benchmark cần phản ánh dữ liệu thực tế của ứng dụng.

## 19. Những lỗi thường gặp

1. **Chỉ dùng n để phân tích.** Thời gian thao tác trie phụ thuộc độ dài khóa L và tổng độ dài S khi xây dựng.
2. **Quên nút gốc.** Trie có ít nhất một nút, kể cả khi tập khóa rỗng.
3. **Nhầm mọi nút đều là khóa.** Cần cờ terminal để phân biệt tiền tố với khóa hoàn chỉnh.
4. **Dùng mảng đặc nhưng không tính ô trống.** Mỗi nút dành \(\sigma\) vị trí dù chỉ có d nhánh.
5. **Phát biểu O(L) cho hash map như cận xấu nhất.** Đây thường là kỳ vọng theo giả định băm.
6. **Bỏ qua chi phí khởi tạo mảng con.** Khi \(\sigma\) không cố định, tạo một nút mới có thể tốn O(\(\sigma\)).
7. **Cho rằng trie có bộ nhớ O(n).** Số nút có thể tỷ lệ với tổng độ dài khóa S, không chỉ số khóa.
8. **Xóa nút kết thúc dù còn con.** Nút có thể là tiền tố cần thiết cho khóa dài hơn.
9. **Dùng sai cờ terminal khi kiểm tra tiền tố.** Kiểm tra tiền tố tồn tại khác kiểm tra khóa hoàn chỉnh.
10. **Không tính chi phí liệt kê kết quả.** Tìm nút tiền tố nhanh không có nghĩa xuất hàng nghìn khóa cũng nhanh.
11. **Đồng nhất byte với ký tự.** UTF-8, mã điểm Unicode và cụm tự vị có độ dài khác nhau.
12. **Không chuẩn hóa khóa nhất quán.** Hai biểu diễn văn bản tương đương có thể đi theo hai đường khác nhau.
13. **Cho rằng nén radix làm mọi thao tác O(1).** Vẫn phải so sánh các ký hiệu trong nhãn cạnh.
14. **Bỏ qua payload và bản sao khóa.** Dữ liệu gắn với terminal có thể chi phối bộ nhớ.
15. **Chọn cấu trúc chỉ theo độ phức tạp tiệm cận.** Overhead, cache và phân bố bậc nút ảnh hưởng đáng kể đến hiệu năng thực tế.

## 20. Bài tập tự kiểm tra

### Bài 1: Số nút tối đa

Một trie được xây dựng từ n khóa, tổng độ dài S. Vì sao số nút V không vượt quá 1 + S?

**Đáp án:**

Mỗi ký hiệu khi chèn có thể tạo tối đa một nút mới. Tổng cộng có S ký hiệu được xử lý, cộng một nút gốc. Do đó \(V\le1+S\). Nếu có tiền tố chung, số nút thực tế nhỏ hơn.

### Bài 2: Mảng con đặc

Một trie có V nút và bảng chữ cái kích thước \(\sigma=64\). Mỗi nút có mảng 64 tham chiếu con. Bộ nhớ cho các ô con có bậc nào?

**Đáp án:**

Mỗi nút dành 64 ô, nên tổng số ô là 64V. Vì 64 là hằng số, bộ nhớ là Θ(V) trong trường hợp này; nếu xem \(\sigma\) là tham số thì là Θ(V\(\sigma\)).

### Bài 3: Cấu trúc thưa

Một trie có V nút. Mỗi nút khác gốc có đúng một cạnh cha. Số cạnh là bao nhiêu và cấu trúc thưa lưu bao nhiêu mục cạnh?

**Đáp án:**

Vì đây là cây có gốc, E = V - 1. Cấu trúc thưa lưu một mục cho mỗi cạnh, nên số mục cạnh là Θ(V).

### Bài 4: Tìm kiếm khóa

Một khóa có L ký hiệu. Mỗi bước tra cứu nhánh có chi phí O(1). Cận thời gian tìm kiếm là gì?

**Đáp án:**

Thuật toán đi tối đa một cạnh cho mỗi ký hiệu. Vì vậy thời gian là O(L). Nếu khóa tồn tại và phải duyệt hết L ký hiệu, thời gian là Θ(L).

### Bài 5: Hash map

Vì sao cần ghi “O(L) kỳ vọng” khi trie dùng hash map ở mỗi nút?

**Đáp án:**

Tra cứu bảng băm thường O(1) kỳ vọng theo giả định về hàm băm và va chạm. Trong trường hợp va chạm xấu, tra cứu tại một nút có thể phụ thuộc bậc d của nút. Vì vậy O(L) không phải cận xấu nhất vô điều kiện.

### Bài 6: Xóa tiền tố

Trie lưu hai khóa "car" và "cart". Nếu xóa "car", có được xóa nút cuối của "car" và toàn bộ đường đi không?

**Đáp án:**

Không. Nút biểu diễn "car" phải bỏ cờ terminal, nhưng vẫn giữ đường đi và nhánh "t" để bảo toàn khóa "cart". Chỉ được thu hồi các nút không terminal và không còn con.

### Bài 7: Chi phí xây dựng

Có n khóa với tổng độ dài S. Nếu mỗi lần tra cứu hoặc thêm cạnh có chi phí O(1) kỳ vọng, thời gian xây dựng trie là bao nhiêu?

**Đáp án:**

Mỗi ký hiệu được xử lý một lần khi chèn khóa. Tổng số ký hiệu là S, nên thời gian xây dựng kỳ vọng là O(S).

### Bài 8: Bảng chữ cái lớn

Một trie lưu byte với \(\sigma=256\), phần lớn nút chỉ có một hoặc hai con. Vì sao hash map hoặc vector nhỏ có thể tiết kiệm bộ nhớ hơn mảng 256 ô?

**Đáp án:**

Mảng đặc dành 256 vị trí cho mọi nút, kể cả những nhánh không tồn tại. Cấu trúc thưa chỉ lưu một hoặc hai mục cạnh thực tế tại các nút đó, dù vẫn có overhead riêng. Với bậc thấp, tổng bộ nhớ thưa thường nhỏ hơn nhiều.

### Bài 9: Trie nén

Trie nén gộp một chuỗi các nút bậc 1 thành một cạnh mang nhiều ký hiệu. Việc này có làm thời gian tìm kiếm phụ thuộc vào độ dài khóa biến mất không?

**Đáp án:**

Không. Thuật toán vẫn phải so sánh các ký hiệu của nhãn cạnh với khóa truy vấn. Nén làm giảm số nút và lần truy cập cấu trúc, nhưng tổng ký hiệu cần kiểm tra vẫn bị chặn bởi O(L).

### Bài 10: Unicode

Một khóa có L mã điểm Unicode và B byte UTF-8. Nếu trie lưu theo byte, thời gian tìm kiếm được mô tả theo đại lượng nào?

**Đáp án:**

Thời gian được mô tả theo B, số byte phải duyệt, nên là O(B) với tra cứu nhánh O(1). Nếu trie lưu theo mã điểm thì có thể mô tả theo L. Phải xác định đơn vị ký hiệu trước khi phát biểu độ phức tạp.

## 21. Quy trình phân tích và chọn trie

Khi thiết kế hoặc đánh giá trie, hãy thực hiện lần lượt:

1. Xác định đơn vị ký hiệu của khóa: byte, mã điểm Unicode hay ký hiệu đã chuẩn hóa.
2. Ghi n, tổng độ dài S, độ dài lớn nhất \(L_{\max}\) và bảng chữ cái \(\sigma\).
3. Xác định có cần lưu khóa rỗng, khóa trùng, payload và cờ terminal hay không.
4. Ước lượng số nút V từ số tiền tố phân biệt, không chỉ từ số khóa.
5. Đo hoặc ước lượng phân bố bậc d(u).
6. Chọn mảng đặc nếu \(\sigma\) nhỏ và mật độ nhánh đủ cao.
7. Chọn cấu trúc thưa nếu phần lớn nhánh không tồn tại; cân nhắc hash map, cây cân bằng hoặc vector theo yêu cầu cận thời gian.
8. Tính riêng chi phí khởi tạo cấu trúc con, đặc biệt khi \(\sigma\) không cố định.
9. Phân tích thời gian tìm kiếm, chèn, xóa và truy vấn tiền tố theo L.
10. Cộng chi phí duyệt cây con và tạo đầu ra khi liệt kê kết quả.
11. Nếu có nhiều nút bậc 1, cân nhắc radix trie để giảm overhead nút.
12. Tính payload, metadata và bản sao khóa trong tổng bộ nhớ.
13. Nếu có chuẩn hóa hoặc chuyển mã, cộng chi phí tiền xử lý.
14. Benchmark bằng dữ liệu có phân bố tiền tố và bậc nút gần với ứng dụng thật.

## 22. Kết luận về trie và cách lưu tập nhánh

Trie tổ chức khóa theo các tiền tố chung. Với một khóa dài L, đường tìm kiếm có tối đa L bước; nếu tra cứu một nhánh có chi phí O(1), tìm kiếm và kiểm tra tiền tố có thời gian O(L). Khi xây dựng từ nhiều khóa, tổng độ dài S là đại lượng tự nhiên để mô tả công việc duyệt ký hiệu.

Cách lưu nhánh quyết định đánh đổi thời gian và bộ nhớ. Mảng con đặc cho truy cập trực tiếp nhưng dùng O(V\(\sigma\)) ô và có thể khởi tạo nhiều vị trí trống. Cấu trúc thưa chỉ lưu E cạnh thực tế, thường có bộ nhớ cấu trúc O(V), nhưng chi phí tra cứu phụ thuộc vào hash map, cây cân bằng, vector hoặc danh sách được chọn. Hash map cho O(L) kỳ vọng; cây cân bằng có cận theo tổng log bậc; vector và danh sách có thể phù hợp khi bậc nhỏ.

Khi chọn triển khai, cần xem cả độ dài khóa, bảng chữ cái, số tiền tố phân biệt, phân bố bậc nút, payload và đơn vị mã hóa văn bản. Trie nén giảm số nút ở các đường ít phân nhánh, còn benchmark giúp đánh giá overhead và cache. Phân tích đầy đủ những đại lượng này cho phép chọn cấu trúc phù hợp với cả yêu cầu thời gian lẫn giới hạn bộ nhớ.

                                                                                                         