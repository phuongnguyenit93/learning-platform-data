# Cây đỏ–đen: màu nút, lá rỗng và chiều cao đen

Một cây tìm kiếm nhị phân (BST) có thể trở nên rất cao nếu chèn khóa theo thứ tự bất lợi. **Cây đỏ–đen (Red-Black Tree)** giải quyết vấn đề này bằng cách gắn cho mỗi nút một màu **đỏ** hoặc **đen**, đồng thời duy trì các bất biến về màu và số nút đen trên những đường đi tới lá rỗng. Các quy tắc này giới hạn chiều cao cây ở mức logarithmic, nhờ đó tìm kiếm, chèn và xóa có cận **O(log n)** trong trường hợp xấu nhất.

Hai khái niệm quan trọng nhất là **NIL leaf** và **black-height**. NIL là nút lá giả biểu diễn một liên kết con không tồn tại; mọi NIL đều được xem là đen. Black-height đếm số nút đen trên đường đi từ một nút tới NIL. Mỗi đường đi từ cùng một nút tới các NIL bên dưới phải có cùng số nút đen. Kết hợp với quy tắc không có hai nút đỏ liên tiếp, điều này ngăn cây lệch quá dài.

Bài thuộc chương **Cây tìm kiếm cân bằng** của mô-đun **COMPUTER_SCIENCE_DATA_STRUCTURES**. Mô-đun xây dựng nền tảng qua **mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị**, tập trung vào bất biến, thao tác và độ phức tạp thời gian/bộ nhớ để lựa chọn cấu trúc phù hợp. Bài này tập trung giải thích **màu nút, lá NIL và chiều cao đen**, cách chúng phối hợp để bảo đảm chiều cao, cùng vai trò của đổi màu và phép quay khi cập nhật.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Mô tả cây đỏ–đen như một BST có thêm thuộc tính màu ở mỗi nút.
2. Phát biểu năm tính chất đỏ–đen và phân biệt nút dữ liệu với nút lá NIL.
3. Giải thích vì sao mọi liên kết con rỗng được xem như dẫn tới một NIL màu đen.
4. Định nghĩa **black-height** và đếm đúng số nút đen trên một đường đi.
5. Giải thích vì sao không thể có hai nút đỏ liên tiếp trên một đường đi.
6. Dùng bất biến black-height để hiểu giới hạn chiều cao \(h \le 2\log_2(n+1)\).
7. Mô tả ở mức khái niệm cách chèn/xóa sửa vi phạm bằng recoloring và rotation.
8. Kiểm tra các tính chất màu, black-height và thứ tự BST trên một cây minh họa.
9. Phân tích chi phí tìm kiếm, chèn, xóa và bộ nhớ của cây đỏ–đen.
10. Phân biệt cây đỏ–đen với BST thường, AVL tree và cách biểu diễn NIL bằng None.

## 2. Từ BST thường tới cây đỏ–đen

### 2.1. BST chỉ giữ bất biến thứ tự

BST có khóa phân biệt duy trì:

- Mọi khóa ở cây con trái nhỏ hơn khóa nút.
- Mọi khóa ở cây con phải lớn hơn khóa nút.
- Hai cây con cũng là BST.

~~~text
                 20
               /    \
             10      30
            /  \    /  \
           5   15  25   35
~~~

Bất biến thứ tự giúp tìm kiếm chỉ đi một nhánh. Nhưng nó không giới hạn chiều cao. Nếu chèn lần lượt 5, 10, 15, 20, 25, 30, 35 vào BST không tự cân bằng, cây có thể trở thành một chuỗi phải.

### 2.2. Thêm màu để ràng buộc hình dạng

Cây đỏ–đen vẫn là BST theo thứ tự khóa, nhưng mỗi nút thật còn có thuộc tính:

~~~text
color ∈ {RED, BLACK}
~~~

Màu không thay đổi thứ tự khóa. Nó bổ sung các quy tắc giúp những nhánh khác nhau không chênh lệch độ dài quá lớn.

Ví dụ một cây đỏ–đen hợp lệ:

~~~text
                 10(B)
                /     \
              5(R)    15(R)
             /  \     /  \
          NIL  NIL  NIL  NIL
           (B)  (B)  (B)  (B)
~~~

- Gốc 10 màu đen.
- Hai nút 5 và 15 màu đỏ.
- Mọi liên kết con rỗng đều kết thúc tại một NIL màu đen.
- Trên mỗi đường từ gốc tới NIL, ta gặp đúng hai nút đen: gốc 10 và NIL cuối đường.

Đây là một cây đỏ–đen hợp lệ. Nút 5 và 15 màu đỏ không vi phạm quy tắc, vì cha của chúng là đen và các con NIL của chúng cũng đen.

### 2.3. Màu không phải dữ liệu nghiệp vụ

Màu đỏ/đen là **metadata phục vụ cân bằng**, không phải giá trị khóa, mức ưu tiên hay trạng thái nghiệp vụ. Không dùng màu để quyết định thứ tự tìm kiếm. Việc so sánh khóa vẫn tuân theo bất biến BST; màu chỉ tham gia quy tắc phục hồi sau chèn/xóa.

## 3. Năm tính chất của cây đỏ–đen

Một cây đỏ–đen phải thỏa đồng thời các tính chất sau:

1. **Mỗi nút thật có màu đỏ hoặc đen.**
2. **Gốc là màu đen.**
3. **Mọi lá NIL đều màu đen.**
4. **Nếu một nút thật màu đỏ thì các con của nó phải màu đen.** Nói cách khác, không có hai nút đỏ liên tiếp trên một đường từ gốc xuống lá.
5. **Từ một nút bất kỳ, mọi đường đi xuống các lá NIL bên dưới có cùng số nút đen.** Đây là tính chất black-height.

Ngoài năm quy tắc màu, cây vẫn phải giữ **bất biến thứ tự BST**. Một cây thỏa quy tắc màu nhưng khóa đặt sai nhánh không phải BST đỏ–đen hợp lệ.

### 3.1. Quy tắc gốc đen

Gốc được quy định màu đen. Trong quá trình sửa cây sau chèn hoặc xóa, gốc có thể tạm thời bị tô đỏ; bước kết thúc thường tô gốc về đen. Quy tắc này giúp lập luận chiều cao đơn giản hơn và bảo đảm các đường đi bắt đầu với cùng một đóng góp màu.

### 3.2. Không có hai nút đỏ liên tiếp

Một nút đỏ không được có con đỏ. Vì vậy trên đường đi xuống cây, giữa hai nút đỏ luôn phải có ít nhất một nút đen.

Quy tắc này không cấm nút đỏ đứng cạnh NIL đen; NIL được xem là nút đen. Nó chỉ cấm **cha đỏ – con đỏ**.

### 3.3. Số nút đen trên các đường phải bằng nhau

~~~text
                 10(B)
                /     \
              5(B)    15(B)
             /  \     /   \
           2(R) 7(R) 12(R) 18(R)
           / \   / \  / \   / \
         NIL NIL ... tất cả NIL đều đen
~~~

Mỗi đường từ gốc tới một NIL đi qua 10 màu đen, một nút tầng tiếp theo màu đen, một nút đỏ và NIL màu đen. Do đó mọi đường có cùng số nút đen. Các nút đỏ có thể xuất hiện ở những vị trí khác nhau, nhưng tổng số nút đen trên mỗi đường vẫn bằng nhau.

## 4. Lá NIL: vì sao con rỗng vẫn là một nút?

### 4.1. Nút thật và lá NIL

Trong cây nhị phân thông thường, một nút có thể thiếu con trái, con phải hoặc cả hai. Trong mô hình đỏ–đen, mỗi liên kết thiếu được xem như trỏ tới một **nút NIL giả**:

~~~text
          10(B)
         /     \
       5(R)    NIL(B)
      /   \
   NIL(B) NIL(B)
~~~

NIL không chứa khóa nghiệp vụ và không được tính vào số nút dữ liệu n. Nó tồn tại để biểu diễn **điểm kết thúc của một đường đi** và tham gia tính black-height.

Một nút thật không có con thật sẽ có hai con NIL. Nếu chỉ có con trái thật, con phải là NIL; nếu chỉ có con phải thật, con trái là NIL.

### 4.2. Có bao nhiêu NIL?

Với cây nhị phân có n nút thật, số vị trí con rỗng là n+1:

- Mỗi nút thật có hai vị trí con, tổng cộng 2n vị trí.
- Cây có n nút thật và không có chu trình nên có n−1 cạnh nối giữa các nút thật.
- Số liên kết con rỗng là \(2n-(n-1)=n+1\).

Vì vậy, mô hình cây đỏ–đen có **n+1 lá NIL** theo nghĩa logic, dù một chương trình có thể dùng chung một đối tượng sentinel NIL để đại diện cho tất cả vị trí rỗng.

### 4.3. NIL luôn đen

Tất cả NIL đều màu đen theo quy ước. Điều này giúp:

- Nút đỏ không thể có con đỏ khi con của nó là NIL.
- Mọi đường đi kết thúc bằng một đóng góp màu đen giống nhau.
- Thuật toán xóa có thể xử lý cả trường hợp nút thay thế là NIL.
- Các trường hợp nút lá thật và nút có một con được biểu diễn thống nhất.

**Không được bỏ qua NIL khi đếm black-height.** Một đường đi tới liên kết rỗng vẫn kết thúc ở một lá đen trong mô hình đỏ–đen.

### 4.4. Sentinel dùng chung và biểu diễn bằng None

Có hai cách triển khai phổ biến:

- **Sentinel NIL riêng:** tạo một đối tượng đặc biệt màu đen; nhiều liên kết rỗng trỏ tới sentinel này. Một số triển khai có trường parent trên sentinel để thuật toán xóa truy ngược cha của vị trí thay thế.
- **Dùng None:** coi mọi con trỏ None như một NIL màu đen. Khi cần biết cha của vị trí rỗng, thuật toán có thể truyền thêm biến cha hoặc giữ thông tin ngữ cảnh.

Đây là khác biệt biểu diễn. Về mặt bất biến, None trong code mẫu vẫn được hiểu là **NIL màu đen**, không phải “không tham gia cây”.

## 5. Chiều cao đen (black-height)

### 5.1. Định nghĩa dùng trong bài

Có một số quy ước đếm black-height trong sách và thư viện. Để thống nhất với ví dụ và mã kiểm tra bên dưới, bài này định nghĩa:

> **bh(x)** là số nút màu đen trên bất kỳ đường đi nào từ nút x (tính cả x nếu x đen) xuống một lá NIL (tính cả NIL cuối đường).

Theo quy ước này:

- **bh(NIL) = 1**, vì NIL là đen và đường kết thúc tại chính nó.
- Nếu x là nút đỏ, bh(x) bằng black-height của một con.
- Nếu x là nút đen, bh(x) bằng black-height của một con cộng 1.
- Hai con của cùng một nút phải cho cùng black-height.

Một số tài liệu định nghĩa black-height loại trừ chính nút x hoặc dùng bh(NIL)=0. Giá trị số có thể lệch một đơn vị theo quy ước, nhưng bất biến “hai đường từ cùng nút có số nút đen bằng nhau” không đổi.

### 5.2. Tính black-height của cây ví dụ

~~~text
                 10(B)
                /     \
              5(R)    15(R)
             /  \     /  \
          NIL  NIL  NIL  NIL
           (B)  (B)  (B)  (B)
~~~

Tính từ các lá:

- Mỗi NIL có bh = 1.
- Nút đỏ 5 có bh(5) = 1, vì bản thân 5 không cộng màu đen và con NIL có bh=1.
- Nút đỏ 15 cũng có bh(15) = 1.
- Gốc đen 10 có bh(10) = 2.

Mọi đường từ 10 tới NIL đều có hai nút đen: 10 và NIL cuối đường.

### 5.3. Đếm đường đi theo bảng

| Đường đi | Các nút thật trên đường | NIL cuối đường | Số nút đen |
| --- | --- | --- | ---: |
| 10 → 5 → NIL | 10(B), 5(R) | NIL(B) | 2 |
| 10 → 15 → NIL | 10(B), 15(R) | NIL(B) | 2 |

Số nút thật trên các đường có thể khác nhau trong những cây khác, nhưng số nút đen phải bằng nhau. Đây chính là lý do tên **black-height** được dùng thay vì “độ sâu bằng nhau”.

### 5.4. Bất biến đệ quy

Với một nút x và hai con trái/phải:

\[
bh(x)=bh(left)+[x\text{ là đen}]
\]

và:

\[
bh(left)=bh(right).
\]

Ký hiệu trong ngoặc vuông có giá trị 1 nếu điều kiện đúng, 0 nếu sai. Đây là công thức theo quy ước **tính x và NIL** ở bài này. Nếu dùng quy ước loại trừ x, công thức sẽ được viết khác một chút.

## 6. Vì sao black-height giúp cây không quá cao?

Black-height bảo đảm số nút đen trên các đường đi bằng nhau; quy tắc đỏ không liền nhau bảo đảm số nút đỏ không thể tăng tùy ý giữa các nút đen. Hai điều này cùng giới hạn chiều dài đường đi.

### 6.1. Ít nhất một nửa nút trên đường đi là đen

Trên một đường từ gốc đen tới NIL:

- Không có hai nút đỏ liên tiếp.
- Gốc là đen.
- NIL cuối đường là đen.

Vì giữa hai nút đỏ phải có nút đen, số nút đỏ trên đường không vượt quá số nút đen thật. Do đó, số nút thật trên một đường đi không vượt quá hai lần số nút đen thật trên đường ấy.

### 6.2. Black-height lớn đòi hỏi nhiều nút

Một cây con có black-height b phải có ít nhất:

\[
N(b)\ge 2^{b-1}-1
\]

nút thật theo quy ước đếm của bài này. Có thể chứng minh bằng quy nạp:

- **Cơ sở:** cây con chỉ là NIL có b=1 và có 0 nút thật, đúng bằng \(2^{0}-1\).
- **Nếu gốc x màu đen:** hai cây con của x có black-height b−1. Theo giả thiết quy nạp, mỗi cây con có ít nhất \(2^{b-2}-1\) nút thật. Cộng thêm x, tổng ít nhất là \(1+2(2^{b-2}-1)=2^{b-1}-1\).
- **Nếu gốc x màu đỏ:** hai con của x bắt buộc màu đen. Vì x không cộng vào black-height, mỗi cây con có black-height b; theo giả thiết quy nạp, mỗi bên có ít nhất \(2^{b-1}-1\) nút. Cộng thêm x, tổng ít nhất là \(1+2(2^{b-1}-1)=2^b-1\), lớn hơn hoặc bằng \(2^{b-1}-1\).

Vì vậy, để có black-height lớn, cây bắt buộc phải có số nút tăng theo cấp số nhân.

Do đó, với n nút thật:

\[
bh(root)\le \log_2(n+1)+1.
\]

### 6.3. Cận chiều cao đỏ–đen

Gọi b là black-height của gốc theo quy ước bài này. Mỗi đường từ gốc tới NIL có b nút đen, trong đó một nút là NIL cuối đường; do gốc đen, số nút đen thật là b−1. Vì không có hai nút đỏ liên tiếp và đường bắt đầu bằng gốc đen, số nút đỏ thật không vượt quá số nút đen thật. Do đó số nút thật trên đường không vượt quá \(2(b-1)\). Kết hợp với cận số nút theo black-height:

\[
h \le 2\log_2(n+1)
\]

với h là chiều cao theo số cạnh từ gốc tới nút thật sâu nhất; đây là một cận trên đủ dùng, không nhất thiết đạt dấu bằng.

Vì vậy:

- Tìm kiếm: O(log n) worst-case.
- Chèn: O(log n) worst-case.
- Xóa: O(log n) worst-case.

Khác với BST thường, bảo đảm này **không phụ thuộc thứ tự chèn tăng dần hay giảm dần**.

## 7. Màu sắc và hình dạng: những điều được phép và bị cấm

### 7.1. Nút đỏ có thể có hai con NIL

~~~text
        10(B)
       /     \
     5(R)    15(R)
    /  \     /  \
  NIL NIL  NIL NIL
   B   B    B   B
~~~

Hợp lệ: cha của nút đỏ là đen, các con NIL là đen, black-height hai phía bằng nhau.

### 7.2. Nút đỏ không thể có con đỏ

~~~text
        10(B)
       /
     5(R)
    /
  2(R)    <- vi phạm: đỏ nối đỏ
~~~

Cây này vi phạm tính chất 4. Một phép quay hoặc đổi màu phù hợp trong thao tác fix-up phải sửa vi phạm trước khi cây được xem là đỏ–đen hợp lệ.

### 7.3. Hai nhánh không được lệch black-height

~~~text
        10(B)
       /     \
     5(B)    NIL(B)
    /  \
 NIL  NIL
  B    B
~~~

Đường trái từ 10 tới NIL đi qua 10, 5 và NIL — ba nút đen. Đường phải từ 10 tới NIL chỉ đi qua 10 và NIL — hai nút đen. Vì vậy, cây vi phạm tính chất black-height, dù không có hai nút đỏ liền nhau.

### 7.4. Không bắt buộc hai nhánh có cùng số nút

Cây đỏ–đen **không phải cây hoàn hảo** và cũng không yêu cầu mọi lá thật cùng độ sâu. Một đường có thể có nút đỏ nhiều hơn đường khác, miễn không có hai nút đỏ liền nhau và số nút đen trên các đường từ cùng nút tới NIL bằng nhau.

Không nên kiểm tra “hai cây con phải có chiều cao bằng nhau”. Điều kiện đúng là **black-height bằng nhau**, một ràng buộc yếu hơn nhưng đủ để giới hạn chiều cao.

## 8. Chèn vào cây đỏ–đen: tại sao nút mới thường màu đỏ?

### 8.1. Chèn như BST trước

Đầu tiên, tìm vị trí chèn theo bất biến BST. Nút mới thường được tô **đỏ**, với hai con NIL màu đen.

Lý do chọn đỏ: thêm một nút đỏ không làm tăng số nút đen trên đường từ tổ tiên tới NIL, nên **không phá vỡ black-height** ở các đường đi. Nếu thêm nút đen, các đường qua vị trí mới sẽ tăng thêm một nút đen so với những đường khác và có thể phá tính chất 5.

Nút mới màu đỏ có thể tạo ra một vi phạm khác: nếu cha của nó cũng đỏ, sẽ có hai nút đỏ liên tiếp. Thuật toán chèn phải sửa trường hợp này.

### 8.2. Trường hợp cha màu đen

~~~text
        10(B)
       /     \
     5(B)    15(B)
    /
  2(R)
~~~

- Nút mới là đỏ.
- Cha đen nên không có cặp đỏ–đỏ.
- Số nút đen trên các đường không đổi.
- Gốc vẫn đen.

Trong trường hợp này không cần sửa màu hay quay thêm.

### 8.3. Cha đỏ, chú đỏ

Nếu cha P và chú U đều đỏ, ông G là đen theo tính chất không có hai đỏ liền nhau trước khi chèn:

~~~text
             G(B)
            /    \
          P(R)   U(R)
          /
        X(R)
~~~

Cách sửa cơ bản:

1. Tô P thành đen.
2. Tô U thành đen.
3. Tô G thành đỏ.
4. Tiếp tục kiểm tra từ G lên phía gốc vì G vừa có thể tạo vi phạm với cha của nó.
5. Cuối cùng bảo đảm gốc màu đen.

Đây là **recoloring**; không cần rotation trong trường hợp cha và chú cùng đỏ.

### 8.4. Cha đỏ, chú đen: dùng rotation

Nếu chú đen (NIL cũng là đen), ta có thể cần quay để đưa nút mới và cha về cấu hình thẳng hàng, rồi đổi màu.

Có bốn hình dạng đối xứng:

- **LL:** X là con trái của P, P là con trái của G.
- **RR:** X là con phải của P, P là con phải của G.
- **LR:** X là con phải của P, P là con trái của G.
- **RL:** X là con trái của P, P là con phải của G.

Ví dụ trường hợp LL:

~~~text
Trước:                   Sau quay phải tại G:

       G(B)                      P(B)
      /                         /   \
    P(R)          ->           X(R)  G(R)
   /
 X(R)
~~~

Trong cài đặt chuẩn, việc đổi màu và quay phải được phối hợp: P thành đen, G thành đỏ. Với RR, làm đối xứng bằng quay trái. Với LR/RL, quay tại P trước để chuyển thành LL/RR, rồi quay tại G và đổi màu.

**Rotation một mình không đủ**: nó bảo toàn thứ tự BST nhưng thuật toán còn phải recolor để khôi phục tính chất màu và black-height.

### 8.5. Tóm tắt sửa sau chèn

| Quan hệ | Cách sửa khái quát |
| --- | --- |
| Nút mới là gốc | Tô gốc đen |
| Cha đen | Không cần sửa |
| Cha đỏ, chú đỏ | Đổi màu cha/chú đen, ông đỏ; tiếp tục lên trên |
| Cha đỏ, chú đen, cấu hình tam giác | Quay tại cha để thành đường thẳng |
| Cha đỏ, chú đen, cấu hình thẳng | Đổi màu cha/ông rồi quay tại ông |

Các trường hợp trái/phải đối xứng nhau. Bảng là bản đồ khái niệm; cài đặt chính xác cần xử lý sentinel, cha, ông, chú và cập nhật liên kết cẩn thận.

## 9. Xóa khỏi cây đỏ–đen: vì sao NIL rất quan trọng?

### 9.1. Xóa nút đỏ

Nếu nút bị xóa là đỏ và được thay bằng NIL hoặc con phù hợp theo thuật toán, việc bỏ nút đỏ không làm mất một nút đen trên đường đi. Trong trường hợp lá đỏ đơn giản, có thể xóa trực tiếp mà không phá black-height.

### 9.2. Xóa nút đen có một con đỏ

Một trường hợp thường gặp: nút đen bị xóa được thay bằng con đỏ. Tô con thay thế thành đen để bù lại đóng góp đen đã mất trên đường đi.

### 9.3. Xóa nút đen có thể tạo thiếu black-height

Nếu nút đen bị loại bỏ và nút thay thế cũng đen (hoặc NIL), một nhánh có thể tạm thời thiếu một đơn vị black-height so với nhánh bên kia. Thuật toán xóa thường mô hình hóa trạng thái này bằng khái niệm **double black** (thiếu một đơn vị đen), không nhất thiết là một màu thứ ba được lưu trong node.

Các trường hợp fix-up xét:

- Màu của sibling.
- Màu hai con của sibling.
- Màu của parent.
- Nút thay thế nằm bên trái hay bên phải.

Thuật toán dùng recoloring và rotation để chuyển phần thiếu black-height lên cha, triệt tiêu nó hoặc tái phân phối màu cho các nhánh.

### 9.4. NIL có thể là nút thay thế

Khi xóa một nút lá thật, vị trí của nó trở thành NIL. Thuật toán vẫn cần biết **NIL nằm ở bên nào và cha của vị trí ấy là ai** để xử lý sibling. Đó là lý do một số triển khai dùng sentinel NIL có trường parent, hoặc truyền thêm parent khi dùng None.

Không được xem NIL chỉ là “không có gì” trong thuật toán xóa; nó là một phần của mô hình black-height và quá trình fix-up.

## 10. Rotation bảo toàn thứ tự BST, recoloring bảo toàn quy tắc màu

Một phép quay thay đổi hình dạng cây nhưng giữ nguyên thứ tự inorder.

~~~text
Quay trái tại x:

       x                         y
      / \                       / \
     A   y        ->           x   C
        / \                   / \
       B   C                 A   B
~~~

Trước và sau quay, thứ tự inorder vẫn là:

~~~text
A, x, B, y, C
~~~

Vì vậy rotation giữ bất biến thứ tự BST. Tuy nhiên, một phép quay bất kỳ có thể làm thay đổi số nút đen trên các đường đi. Cây đỏ–đen phải phối hợp **rotation + recoloring** theo đúng trường hợp để bảo toàn black-height và quy tắc đỏ–đen.

Một cách nhớ:

- **BST order** được bảo toàn nhờ cách nối lại các cây con trong rotation.
- **Color constraints** được khôi phục nhờ quy tắc tô màu trong fix-up.
- **Black-height** là điều kiện cần kiểm tra trên mọi đường tới NIL, không chỉ tại nút vừa quay.

## 11. Kiểm tra các tính chất đỏ–đen bằng Python

Đoạn mã dưới đây dùng None để biểu diễn NIL. Mỗi None được xem là **NIL màu đen**. Bộ kiểm tra đồng thời xác minh thứ tự BST, màu hợp lệ, gốc đen, không có hai nút đỏ liền nhau và black-height bằng nhau.

### 11.1. Cấu trúc nút

~~~python
from dataclasses import dataclass


RED = "R"
BLACK = "B"


@dataclass(eq=False, slots=True)
class RBNode:
    key: int
    color: str
    left: "RBNode | None" = None
    right: "RBNode | None" = None
~~~

### 11.2. Validator

~~~python
def assert_valid_red_black_bst(root):
    """
    Kiểm tra BST đỏ–đen với khóa phân biệt.
    None được xem là NIL đen.
    Trả black-height theo quy ước:
    đếm node hiện tại nếu đen và đếm NIL cuối đường.
    """
    if root is None:
        return 1  # Đường rỗng kết thúc ở NIL đen.

    if root.color != BLACK:
        raise ValueError("Gốc phải màu đen")

    def check(node, lower, upper):
        if node is None:
            return 1  # NIL luôn đen.

        if node.color not in (RED, BLACK):
            raise ValueError("Màu nút phải là R hoặc B")

        if lower is not None and not lower < node.key:
            raise ValueError("Vi phạm thứ tự BST ở cận dưới")

        if upper is not None and not node.key < upper:
            raise ValueError("Vi phạm thứ tự BST ở cận trên")

        left_bh = check(node.left, lower, node.key)
        right_bh = check(node.right, node.key, upper)

        if left_bh != right_bh:
            raise ValueError("Black-height hai nhánh không bằng nhau")

        if node.color == RED:
            if node.left is not None and node.left.color == RED:
                raise ValueError("Nút đỏ có con trái đỏ")
            if node.right is not None and node.right.color == RED:
                raise ValueError("Nút đỏ có con phải đỏ")

        return left_bh + (1 if node.color == BLACK else 0)

    return check(root, None, None)
~~~

Hàm trả về black-height của gốc theo quy ước đã nêu. Với cây rỗng, kết quả là 1 vì đường kết thúc ngay tại NIL đen. Trong một API sản xuất, có thể tách kết quả kiểm tra thành cấu trúc dữ liệu rõ hơn hoặc dùng exception type riêng.

### 11.3. Kiểm tra cây hợp lệ

~~~python
valid = RBNode(
    10,
    BLACK,
    left=RBNode(5, RED),
    right=RBNode(15, RED),
)

assert assert_valid_red_black_bst(valid) == 2
~~~

Hai đường từ gốc tới NIL đều có hai nút đen: 10 và NIL.

### 11.4. Kiểm tra cây vi phạm black-height

~~~python
invalid_black_height = RBNode(
    10,
    BLACK,
    left=RBNode(5, BLACK),
    right=None,
)

try:
    assert_valid_red_black_bst(invalid_black_height)
except ValueError:
    pass
else:
    raise AssertionError("Phải phát hiện black-height không bằng nhau")
~~~

Nhánh trái đi qua 10, 5 và NIL (ba nút đen); nhánh phải đi qua 10 và NIL (hai nút đen). Validator phải báo lỗi.

### 11.5. Kiểm tra hai nút đỏ liền nhau

~~~python
invalid_red_chain = RBNode(
    10,
    BLACK,
    left=RBNode(
        5,
        RED,
        left=RBNode(2, RED),
    ),
)

try:
    assert_valid_red_black_bst(invalid_red_chain)
except ValueError:
    pass
else:
    raise AssertionError("Phải phát hiện hai nút đỏ liền nhau")
~~~

Trong ví dụ này, black-height cũng có thể không cân bằng; validator có thể báo lỗi black-height trước khi tới kiểm tra màu đỏ–đỏ. Điều quan trọng là cây không vượt qua toàn bộ các bất biến.

**Giới hạn:** validator dùng đệ quy nên call stack O(h). Với cây đỏ–đen hợp lệ, h=O(log n); nhưng nếu kiểm tra dữ liệu tùy ý có thể rất sâu hoặc hỏng, nên dùng validator lặp/giới hạn kích thước đầu vào để tránh recursion overflow. Hàm cũng giả định khóa là số nguyên và không trùng; comparator của kiểu khóa khác cần được xác định rõ.

## 12. Chi phí của cây đỏ–đen

Vì chiều cao h được giới hạn bởi O(log n), các thao tác đi theo đường từ gốc tới nút có cận logarithmic trong worst-case.

| Thao tác | Độ phức tạp worst-case | Giải thích |
| --- | --- | --- |
| Search | O(log n) | Đi theo một đường BST |
| Insert | O(log n) | Tìm vị trí và fix-up |
| Delete | O(log n) | Tìm nút, thay thế và fix-up |
| Minimum/Maximum | O(log n) | Đi trái/phải tới cực trị |
| Predecessor/Successor | O(log n) | Tìm cận theo thứ tự |
| Inorder traversal | O(n) | Phải thăm tất cả n nút |
| Rotation đơn lẻ | O(1) | Chỉ đổi một số liên kết |
| Bộ nhớ lưu cây | O(n) | Mỗi nút thật có metadata màu và liên kết |
| Đường đi/stack phụ | O(log n) | Chiều cao cây bị giới hạn |

Các thuật toán chèn/xóa có thể đi qua O(log n) mức để sửa màu; mỗi rotation chỉ tốn O(1). Cận tổng thể vẫn O(log n).

### 12.1. So với BST thường

| Thuộc tính | BST thường | Red-Black Tree |
| --- | --- | --- |
| Bất biến thứ tự BST | Có | Có |
| Mỗi nút có màu | Không | Có |
| NIL đen trong mô hình | Không bắt buộc | Có |
| Black-height bằng nhau | Không | Có |
| Chiều cao worst-case | O(n) | O(log n) |
| Search/insert/delete worst-case | O(n) | O(log n) |
| Cập nhật cần rotation/recolor | Không | Có |
| Độ phức tạp triển khai | Thấp hơn | Cao hơn |

BST thường dễ học và cài đặt, nhưng hiệu năng phụ thuộc thứ tự chèn. Cây đỏ–đen thêm quy tắc và chi phí duy trì để cung cấp giới hạn chiều cao có thể dự đoán.

### 12.2. So với AVL tree

Cả AVL và Red-Black đều là BST tự cân bằng và bảo đảm O(log n) worst-case cho tìm kiếm/chèn/xóa.

- **AVL** giữ cân bằng chiều cao chặt hơn; đường tìm kiếm thường ngắn, có thể phù hợp workload đọc nhiều.
- **Red-Black** cho phép chênh lệch chiều cao linh hoạt hơn nhưng vẫn bị chặn logarithmic; cập nhật thường dùng số rotation nhỏ và quy tắc màu.
- Lựa chọn phụ thuộc workload, thư viện, độ phức tạp bảo trì và hiệu năng đo được.

Không nên kết luận một cấu trúc luôn nhanh hơn cấu trúc kia chỉ từ tên. Cần xét tỷ lệ đọc/ghi, cache locality, chi phí cấp phát, triển khai và kiểu dữ liệu.

## 13. Những lỗi tư duy thường gặp

**Lỗi 1 — “NIL không phải nút nên không cần đếm.”** NIL là lá giả màu đen và được tính trong black-height theo quy ước của bài.

**Lỗi 2 — “Chỉ nút có giá trị mới có màu.”** Mọi vị trí con rỗng được mô hình hóa bằng NIL đen.

**Lỗi 3 — “Mọi nút đỏ đều sai.”** Nút đỏ hợp lệ nếu cha và các con của nó màu đen.

**Lỗi 4 — “Không có hai nút đỏ liên tiếp là đủ.”** Còn phải bảo đảm black-height bằng nhau trên mọi đường đi và gốc đen.

**Lỗi 5 — “Hai nhánh phải có cùng chiều cao.”** Không. Chúng phải có cùng số nút đen trên đường tới NIL; số nút đỏ và độ sâu tổng thể có thể khác.

**Lỗi 6 — “Black-height chỉ đếm nút thật.”** Theo quy ước bài này, NIL cuối đường cũng là nút đen và được tính.

**Lỗi 7 — “Thêm nút đen luôn an toàn hơn thêm nút đỏ.”** Thêm nút đen có thể làm tăng black-height của một nhánh; nút mới thường được tô đỏ để giữ số nút đen không đổi.

**Lỗi 8 — “Rotation tự nó sửa mọi bất biến màu.”** Rotation bảo toàn thứ tự BST; cần recoloring đúng trường hợp để khôi phục tính chất đỏ–đen.

**Lỗi 9 — “Xóa NIL không ảnh hưởng.”** NIL là vị trí thay thế quan trọng trong fix-up xóa và có thể mang thông tin cha/vị trí.

**Lỗi 10 — “Double black là màu thứ ba của nút.”** Đây thường là cách mô tả một thiếu hụt black-height tạm thời trong thuật toán xóa, không phải màu cuối cùng của cây.

**Lỗi 11 — “Cây đỏ–đen là cây hoàn hảo.”** Không; nó chỉ bảo đảm chiều cao logarithmic, không yêu cầu mọi lá thật cùng độ sâu.

**Lỗi 12 — “Có thể bỏ qua bất biến BST nếu màu đã đúng.”** Red-Black Tree là BST có màu; thứ tự khóa vẫn bắt buộc.

**Lỗi 13 — “Dùng None nghĩa là NIL không màu.”** Trong mô hình code, mọi None phải được xem như NIL đen.

**Lỗi 14 — “Cứ có màu đỏ/đen là đã là Red-Black Tree.”** Cần đồng thời thỏa tất cả tính chất và bất biến thứ tự.

## 14. Bài tập vận dụng có đáp án

### Bài 1 — Đếm black-height

Cho cây:

~~~text
        10(B)
       /     \
     5(R)    15(R)
    /  \     /  \
  NIL NIL  NIL NIL
   B   B    B   B
~~~

Theo quy ước của bài, bh(10) bằng bao nhiêu?

**Đáp án:** 2. Mỗi đường tính nút 10 đen và NIL cuối đường đen; nút 5/15 đỏ không cộng.

### Bài 2 — Phát hiện vi phạm đỏ–đỏ

Một nút 8 màu đỏ có con trái 4 màu đỏ. Tính chất nào bị vi phạm?

**Đáp án:** Tính chất 4: nút đỏ không được có con đỏ. Cần fix-up bằng đổi màu và/hoặc rotation tùy màu chú và hình dạng LL/LR/RL/RR.

### Bài 3 — Phát hiện vi phạm black-height

Gốc đen có con trái là nút đen, con phải là NIL đen; cả hai nút con của nút trái là NIL. Hai đường tới NIL có cùng số nút đen không?

**Đáp án:** Không. Nhánh trái có gốc, nút trái và NIL (3 nút đen); nhánh phải có gốc và NIL (2 nút đen).

### Bài 4 — Vai trò của NIL

Một nút thật không có con trái và con phải. Trong mô hình Red-Black, nó có bao nhiêu con NIL?

**Đáp án:** Hai. Mỗi liên kết con rỗng kết thúc ở một NIL đen.

### Bài 5 — Vì sao chèn nút mới màu đỏ?

Nếu chèn một nút đen vào một vị trí NIL, điều gì có thể xảy ra với black-height?

**Đáp án:** Các đường qua vị trí mới có thêm một nút đen so với các đường khác, có thể phá tính chất 5. Chèn đỏ không làm tăng số nút đen, rồi fix-up nếu cha cũng đỏ.

### Bài 6 — Cha đen khi chèn

Một nút mới màu đỏ được chèn dưới cha màu đen; hai con của nút mới là NIL đen. Có cần sửa màu không?

**Đáp án:** Không. Không có cặp đỏ–đỏ, black-height không đổi và gốc vẫn đen.

### Bài 7 — Cha và chú đỏ

Khi nút mới có cha đỏ và chú đỏ, thao tác recoloring cơ bản là gì?

**Đáp án:** Tô cha và chú thành đen, tô ông thành đỏ, rồi tiếp tục kiểm tra vi phạm từ ông lên trên. Nếu ông là gốc, cuối cùng phải tô gốc đen.

### Bài 8 — Cha đỏ, chú đen

Trong trường hợp LL, phép quay nào được dùng ở mức khái niệm?

**Đáp án:** Quay phải tại ông; phối hợp đổi màu cha thành đen và ông thành đỏ. Các trường hợp RR đối xứng bằng quay trái; LR/RL cần chuyển tam giác thành đường thẳng trước.

### Bài 9 — Cận chiều cao

Vì sao cây đỏ–đen không thể có đường đi dài gấp tùy ý so với số nút đen trên đường?

**Đáp án:** Không có hai nút đỏ liên tiếp, nên số nút đỏ trên đường bị chặn bởi số nút đen; black-height lại bị chặn logarithmic theo số nút vì mỗi mức đen cần đủ nút ở hai nhánh. Kết hợp cho h ≤ 2 log2(n+1).

### Bài 10 — BST thường và Red-Black

Chèn các khóa tăng dần vào BST thường có thể tạo chiều cao bao nhiêu? Red-Black tree bảo đảm gì?

**Đáp án:** BST thường có thể có h=n−1; Red-Black tree dùng recoloring/rotation để giữ h=O(log n) worst-case.

### Bài 11 — Xóa nút đen

Vì sao xóa một nút đen có thể cần fix-up, còn xóa một nút đỏ lá thường đơn giản hơn?

**Đáp án:** Xóa đen có thể làm một đường mất một đơn vị black-height so với đường khác. Xóa đỏ không làm mất nút đen nên không gây thiếu black-height trong trường hợp lá đỏ đơn giản.

### Bài 12 — Validator

Một validator chỉ kiểm tra “không có cha đỏ – con đỏ” nhưng không đếm black-height có đủ xác nhận cây đỏ–đen không?

**Đáp án:** Không. Nó còn phải kiểm tra gốc đen, mọi NIL đen, màu hợp lệ, thứ tự BST và black-height bằng nhau trên mọi đường.

## 15. Quy trình kiểm tra một cây đỏ–đen

Khi nhận một cấu trúc cây cần xác minh, hãy kiểm tra theo thứ tự:

1. **BST order:** khóa trái nhỏ hơn, khóa phải lớn hơn theo comparator; mọi ràng buộc từ tổ tiên phải được giữ.
2. **Màu hợp lệ:** mỗi nút thật chỉ là đỏ hoặc đen.
3. **Gốc:** nếu cây không rỗng, gốc phải đen.
4. **NIL:** mọi liên kết con rỗng được diễn giải là NIL đen.
5. **Red rule:** không có nút đỏ nào có con đỏ.
6. **Black-height:** từ mỗi nút, hai nhánh phải có cùng số nút đen tới NIL.
7. **Chiều cao:** nếu tất cả bất biến đúng, chiều cao phải nằm trong cận logarithmic đã chứng minh.

Nếu chỉ kiểm tra một phần, cây có thể trông cân đối nhưng vẫn vi phạm một bất biến quan trọng. Trong môi trường phát triển, validator và kiểm thử sau mỗi thao tác chèn/xóa giúp phát hiện lỗi rotation, đổi màu hoặc cập nhật liên kết cha/con.

## 16. Tổng kết

Cây đỏ–đen là một **BST có thêm quy tắc màu** để duy trì chiều cao logarithmic. Ba ý cần nắm vững:

- **Màu nút:** nút thật có màu đỏ hoặc đen; gốc phải đen; nút đỏ không được có con đỏ.
- **Lá NIL:** mọi liên kết con rỗng được xem như dẫn tới một lá giả màu đen. NIL tham gia vào mọi đường đi dùng để kiểm tra black-height.
- **Chiều cao đen:** từ một nút, mọi đường tới NIL bên dưới phải chứa cùng số nút đen. Kết hợp với quy tắc không có hai đỏ liên tiếp, điều này giới hạn chiều cao \(h \le 2\log_2(n+1)\).

Khi chèn, nút mới thường được tô đỏ để không làm tăng black-height; khi phát sinh đỏ–đỏ, thuật toán dùng **recoloring và rotation**. Khi xóa nút đen, có thể xuất hiện thiếu black-height tạm thời và cần fix-up dựa trên sibling, parent và các nút con.

Nhờ các bất biến này, tìm kiếm, chèn và xóa trên Red-Black Tree có cận **O(log n) worst-case**, kể cả khi dữ liệu đầu vào đã có thứ tự. Hãy nhớ rằng cây đỏ–đen không yêu cầu mọi nhánh có cùng chiều cao; nó kiểm soát **số nút đen trên đường đi**, và chính sự kết hợp giữa black-height với giới hạn các nút đỏ mới tạo nên bảo đảm cân bằng.
