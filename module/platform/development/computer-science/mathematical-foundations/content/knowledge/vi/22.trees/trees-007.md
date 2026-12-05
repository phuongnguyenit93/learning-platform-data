# Cây nhị phân, cây m nhánh và các cận số nút

Cây là cấu trúc dữ liệu và mô hình toán học dùng để biểu diễn quan hệ phân cấp. Một thư mục có thư mục con, một biểu thức có các toán hạng và phép toán con, hay một quyết định có nhiều nhánh đều có thể được mô hình hóa bằng cây. Khi phân tích cây, ta thường cần biết một cây có thể chứa tối đa bao nhiêu nút ở một độ sâu, tổng số nút bị giới hạn thế nào theo chiều cao, hoặc số lá liên hệ ra sao với số nút trong.

**Cây nhị phân** giới hạn mỗi nút có nhiều nhất hai con; **cây \(m\) nhánh** giới hạn mỗi nút có nhiều nhất \(m\) con. Các giới hạn này giúp suy ra cận số nút và chiều cao. Chúng cũng giải thích vì sao cây cân bằng thường cho thao tác tìm kiếm theo thời gian logarithm, trong khi cây lệch có thể khiến thao tác tăng lên tuyến tính.

## 1. Cây có gốc và thuật ngữ cơ bản

Trong bài này, ta xét cây hữu hạn, không rỗng và có gốc. Cây có gốc là một đồ thị vô hướng liên thông, không có chu trình, trong đó một đỉnh được chọn làm **gốc** (root). Từ gốc, ta định hướng quan hệ phân cấp để xác định cha và con.

Các thuật ngữ:

- **Nút** (node): một đỉnh của cây.
- **Gốc**: nút bắt đầu, không có cha.
- **Cha** (parent): nút ngay phía trên một nút khác.
- **Con** (child): nút ngay phía dưới cha.
- **Anh em** (siblings): các nút có cùng cha.
- **Tổ tiên** (ancestor): các nút nằm trên đường từ gốc đến một nút.
- **Hậu duệ** (descendant): các nút nằm bên dưới một nút.
- **Nút trong** (internal node): nút có ít nhất một con.
- **Nút lá** (leaf): nút không có con.

Một nút có thể có 0, 1 hoặc nhiều con tùy loại cây. Mỗi nút khác gốc có đúng một cha.

### 1.1. Mức, độ sâu và chiều cao

Ta dùng quy ước:

- Gốc ở mức 0.
- Độ sâu của nút là số cạnh trên đường đi từ gốc đến nút đó.
- Chiều cao của cây \(h\) là độ sâu lớn nhất của một nút, tức số cạnh trên đường đi dài nhất từ gốc đến một lá.

Với quy ước này, cây chỉ có gốc có chiều cao 0. Một đường đi gồm \(h+1\) nút có chiều cao \(h\).

Một số tài liệu đánh số mức từ 1 hoặc định nghĩa chiều cao theo số nút trên đường đi. Khi dùng công thức, cần xác định quy ước trước. Các công thức trong bài này dùng gốc ở mức 0 và chiều cao đo bằng số cạnh.

## 2. Cây nhị phân

Một **cây nhị phân** là cây có gốc mà mỗi nút có nhiều nhất hai con. Hai vị trí con được phân biệt:

- Con trái (left child).
- Con phải (right child).

Một nút có thể chỉ có con trái, chỉ có con phải, có cả hai hoặc không có con.

Ví dụ:

~~~text
          A
         / \
        B   C
       /     \
      D       E
~~~

Trong cây này:

- \(A\) là gốc.
- \(B,C\) là con của \(A\).
- \(D\) là con trái của \(B\).
- \(E\) là con phải của \(C\).
- \(D,E\) là lá; \(A,B,C\) là nút trong.
- Chiều cao của cây là 2.

### 2.1. Vị trí trái và phải có ý nghĩa

Trong cây nhị phân có thứ tự, cây có con trái \(B\) và con phải \(C\) khác với cây có con trái \(C\) và con phải \(B\), dù cấu trúc vô hướng có thể giống nhau. Sự phân biệt này quan trọng trong cây biểu thức và cây tìm kiếm nhị phân.

### 2.2. Cây nhị phân nghiêm ngặt (full/strict)

Một cây nhị phân **nghiêm ngặt** (strict binary tree, đôi khi gọi là full binary tree) là cây mà mỗi nút trong có đúng hai con. Mỗi nút vì vậy có 0 hoặc 2 con.

Ví dụ:

~~~text
          A
         / \
        B   C
       / \
      D   E
~~~

Nút \(A\) và \(B\) có đúng hai con; \(C,D,E\) là lá.

### 2.3. Cây nhị phân hoàn hảo (perfect)

Một cây nhị phân **hoàn hảo** là cây mà:

1. Mọi nút trong có đúng hai con.
2. Tất cả lá nằm ở cùng một mức.

Ví dụ cây hoàn hảo chiều cao 2:

~~~text
              A
           /     \
          B       C
         / \     / \
        D   E   F   G
~~~

Mọi mức từ 0 đến 2 đều được lấp đầy.

### 2.4. Cây nhị phân hoàn chỉnh (complete)

Một cây nhị phân **hoàn chỉnh** thường được định nghĩa là cây mà mọi mức, ngoại trừ có thể là mức cuối, đều đầy đủ; các nút ở mức cuối được điền từ trái sang phải, không có khoảng trống ở giữa.

Ví dụ:

~~~text
              A
           /     \
          B       C
         / \     /
        D   E   F
~~~

Cây này hoàn chỉnh nhưng không hoàn hảo vì mức cuối chỉ có ba nút. Cây hoàn hảo luôn hoàn chỉnh, nhưng cây hoàn chỉnh không nhất thiết hoàn hảo.

Các thuật ngữ “full”, “complete” và “perfect” đôi khi được dịch không thống nhất trong tài liệu. Vì vậy, khi chứng minh hoặc cài đặt, hãy nêu điều kiện cấu trúc cụ thể thay vì chỉ dựa vào tên gọi.

## 3. Cây \(m\) nhánh

Với số nguyên \(m\ge2\), một **cây \(m\) nhánh** (m-ary tree) là cây có gốc mà mỗi nút có nhiều nhất \(m\) con.

Các vị trí con có thể được đánh số từ 1 đến \(m\). Nếu thứ tự các vị trí được phân biệt, cây là cây \(m\) nhánh có thứ tự.

- Cây nhị phân là trường hợp \(m=2\).
- Cây tam phân là trường hợp \(m=3\).
- Cây tứ phân là trường hợp \(m=4\).

Ví dụ cây tam phân:

~~~text
             A
          /  |  \
         B   C   D
        / \      |
       E   F     G
~~~

Mỗi nút có không quá ba con. Nút \(A\) có ba con; \(B\) có hai con; \(D\) có một con.

### 3.1. Cây \(m\) nhánh đầy (full m-ary)

Một cây \(m\) nhánh **đầy** (full m-ary tree) là cây mà mỗi nút trong có đúng \(m\) con. Nút lá có 0 con. Do đó, số con của mỗi nút chỉ có thể là 0 hoặc \(m\).

Với \(m=2\), đây chính là cây nhị phân nghiêm ngặt.

### 3.2. Cây \(m\) nhánh hoàn hảo

Một cây \(m\) nhánh hoàn hảo có mọi nút trong đúng \(m\) con và mọi lá ở cùng một mức. Khi đó tất cả các mức từ 0 đến chiều cao \(h\) đều đầy đủ.

Ta có thể phân biệt:

- Cây \(m\) nhánh: mỗi nút có nhiều nhất \(m\) con.
- Cây \(m\) nhánh đầy: mỗi nút trong có đúng \(m\) con.
- Cây \(m\) nhánh hoàn hảo: cây đầy và tất cả lá cùng độ sâu.

## 4. Cận số nút ở từng mức

Xét cây \(m\) nhánh có gốc ở mức 0. Gọi \(N_i\) là số nút ở mức \(i\).

Ở mức 0 chỉ có gốc:

\[
N_0=1.
\]

Mỗi nút có nhiều nhất \(m\) con. Vì vậy:

\[
N_1\le m,\qquad
N_2\le m^2,\qquad
\ldots
\]

Tổng quát:

\[
\boxed{N_i\le m^i}.
\]

Chứng minh bằng quy nạp:

- Cơ sở \(i=0\): \(N_0=1=m^0\).
- Bước quy nạp: nếu \(N_i\le m^i\), mỗi nút ở mức \(i\) có nhiều nhất \(m\) con nên \(N_{i+1}\le mN_i\le m^{i+1}\).

Với cây nhị phân, cận này trở thành:

\[
\boxed{N_i\le2^i}.
\]

## 5. Cận tổng số nút theo chiều cao

Nếu cây \(m\) nhánh có chiều cao \(h\), các mức có chỉ số \(0,1,\ldots,h\). Tổng số nút là:

\[
N=\sum_{i=0}^{h}N_i.
\]

Dùng cận \(N_i\le m^i\):

\[
N\le1+m+m^2+\cdots+m^h.
\]

Đây là tổng cấp số nhân hữu hạn. Với \(m\ne1\):

\[
\boxed{
N\le\frac{m^{h+1}-1}{m-1}.
}
\]

Đây là số nút tối đa của cây \(m\) nhánh có chiều cao \(h\). Dấu bằng xảy ra khi mọi mức từ 0 đến \(h\) đều có đủ \(m^i\) nút, tức cây hoàn hảo.

### 5.1. Trường hợp cây nhị phân

Thay \(m=2\):

\[
\boxed{N\le2^{h+1}-1}.
\]

Ví dụ:

| Chiều cao \(h\) | Số nút tối đa \(2^{h+1}-1\) |
|---:|---:|
| 0 | 1 |
| 1 | 3 |
| 2 | 7 |
| 3 | 15 |
| 4 | 31 |
| 5 | 63 |

Một cây nhị phân chiều cao 3 có nhiều nhất 15 nút.

### 5.2. Trường hợp cây tam phân

Với \(m=3\):

\[
N\le1+3+9+\cdots+3^h
=\frac{3^{h+1}-1}{2}.
\]

Nếu \(h=2\), số nút tối đa là:

\[
1+3+9=13.
\]

## 6. Cận dưới số nút theo chiều cao

Một cây có chiều cao \(h\) phải có ít nhất một đường đi từ gốc đến lá gồm \(h\) cạnh. Đường đi đó chứa \(h+1\) nút phân biệt. Vì vậy:

\[
\boxed{N\ge h+1}.
\]

Dấu bằng xảy ra khi cây chỉ là một đường đi có \(h+1\) nút, tức mỗi nút không phải lá chỉ có một con trên đường đi đó.

Do đó, với một cây \(m\) nhánh có chiều cao \(h\):

\[
\boxed{
h+1\le N\le\frac{m^{h+1}-1}{m-1}.
}
\]

Với cây nhị phân:

\[
h+1\le N\le2^{h+1}-1.
\]

Chiều cao cho biết độ dài đường đi dài nhất; số nút có thể thay đổi rất lớn giữa cây dạng đường đi và cây đầy đủ.

## 7. Cận chiều cao theo số nút

Từ cận trên:

\[
N\le\frac{m^{h+1}-1}{m-1}.
\]

Nhân hai vế với \(m-1\) rồi chuyển vế:

\[
(m-1)N+1\le m^{h+1}.
\]

Lấy logarit cơ số \(m\):

\[
\log_m((m-1)N+1)\le h+1.
\]

Vì \(h\) là số nguyên:

\[
\boxed{
h\ge
\left\lceil\log_m((m-1)N+1)\right\rceil-1.
}
\]

Đây là cận dưới của chiều cao đối với cây có \(N\) nút và mỗi nút có nhiều nhất \(m\) con. Cận đạt được bởi cây được lấp đầy theo từng mức từ trên xuống; ở mức cuối, các vị trí được điền liên tiếp.

Với cây nhị phân:

\[
\boxed{h\ge\lceil\log_2(N+1)\rceil-1}.
\]

Mặt khác, chiều cao lớn nhất của cây có \(N\) nút là:

\[
\boxed{h\le N-1},
\]

vì đường đi dài nhất không thể chứa nhiều hơn \(N\) nút phân biệt.

### 7.1. Ví dụ

Một cây nhị phân có \(N=15\) nút. Cận dưới chiều cao:

\[
h\ge\lceil\log_2(16)\rceil-1=4-1=3.
\]

Cây hoàn hảo chiều cao 3 có đúng 15 nút, nên cận đạt được.

Nếu \(N=10\):

\[
h\ge\lceil\log_2(11)\rceil-1=4-1=3.
\]

Một cây nhị phân có 10 nút không thể có chiều cao nhỏ hơn 3. Tuy nhiên, cây vẫn có thể cao hơn nếu các nút tập trung lệch về một phía.

## 8. Số lá trong cây đầy \(m\) nhánh

Gọi:

- \(I\): số nút trong.
- \(L\): số nút lá.
- \(N=I+L\): tổng số nút.

Trong cây đầy \(m\) nhánh, mỗi nút trong có đúng \(m\) con. Tổng số cạnh bằng tổng số con được đếm từ các nút trong:

\[
|E|=mI.
\]

Mặt khác, một cây có \(N\) nút luôn có \(N-1\) cạnh. Vì vậy:

\[
mI=N-1=I+L-1.
\]

Suy ra:

\[
(m-1)I=L-1.
\]

Do đó:

\[
\boxed{L=(m-1)I+1}.
\]

Vì \(N=I+L\), ta cũng có:

\[
\boxed{N=mI+1}.
\]

### 8.1. Trường hợp cây nhị phân đầy

Với \(m=2\):

\[
\boxed{L=I+1},\qquad
\boxed{N=2I+1}.
\]

Ví dụ, một cây nhị phân đầy có 6 nút trong sẽ có:

\[
L=6+1=7
\]

nút lá và tổng cộng:

\[
N=6+7=13
\]

nút.

### 8.2. Ví dụ cây tam phân đầy

Nếu cây tam phân đầy có \(I=4\) nút trong:

\[
L=(3-1)\cdot4+1=9,
\]

\[
N=4+9=13.
\]

Kết quả cũng đúng với công thức \(N=3I+1=13\).

### 8.3. Cận khi cây không đầy

Với cây \(m\) nhánh bất kỳ, mỗi nút trong có ít nhất một và nhiều nhất \(m\) con. Tổng số cạnh thỏa:

\[
I+L-1\le mI.
\]

Do đó:

\[
\boxed{L\le(m-1)I+1}.
\]

Dấu bằng chỉ xảy ra khi mọi nút trong đều có đủ \(m\) con, tức cây đầy. Không được dùng đẳng thức \(L=(m-1)I+1\) cho cây \(m\) nhánh bất kỳ nếu chưa biết cây đầy.

## 9. Số nút của cây \(m\) nhánh hoàn hảo

Trong cây \(m\) nhánh hoàn hảo có chiều cao \(h\), mỗi mức \(i\) có đúng \(m^i\) nút. Vì vậy:

\[
N=1+m+m^2+\cdots+m^h
=\boxed{\frac{m^{h+1}-1}{m-1}}.
\]

Số lá là số nút ở mức cuối:

\[
\boxed{L=m^h}.
\]

Số nút trong là:

\[
I=1+m+\cdots+m^{h-1}
=\frac{m^h-1}{m-1}.
\]

Thay vào công thức cây đầy:

\[
(m-1)I+1
=(m-1)\frac{m^h-1}{m-1}+1
=m^h=L.
\]

Như vậy, các công thức về mức, tổng số nút và số lá hoàn toàn nhất quán.

## 10. Biểu diễn cây nhị phân bằng mảng

Với cây nhị phân hoàn chỉnh, có thể lưu các nút theo thứ tự từng mức trong một mảng. Nếu đánh chỉ số từ 0:

- Nút ở vị trí \(i\) có con trái ở vị trí \(2i+1\).
- Con phải ở vị trí \(2i+2\).
- Cha của nút ở vị trí \(i>0\) là \(\lfloor(i-1)/2\rfloor\).

Ví dụ mảng:

~~~text
Index:  0  1  2  3  4  5
Value:  A  B  C  D  E  F
~~~

Tương ứng cây:

~~~text
          A
        /   \
       B     C
      / \   /
     D   E F
~~~

Nếu đánh chỉ số từ 1, công thức đổi thành con trái \(2i\), con phải \(2i+1\), cha \(\lfloor i/2\rfloor\). Không nên trộn hai quy ước chỉ số.

Biểu diễn mảng đặc biệt hiệu quả với cây hoàn chỉnh vì các vị trí được lấp gần như liên tục. Với cây thưa hoặc lệch, mảng có thể lãng phí nhiều ô; khi đó cấu trúc nút và con trỏ thường phù hợp hơn.

## 11. Chiều cao và độ phức tạp thuật toán

Nhiều thao tác trên cây phụ thuộc vào chiều cao \(h\):

- Đi từ gốc đến một lá mất tối đa \(O(h)\) bước.
- Tìm kiếm trên cây tìm kiếm nhị phân có thời gian \(O(h)\).
- Chèn hoặc xóa trong cây tìm kiếm nhị phân cũng thường phụ thuộc vào \(h\), chưa tính chi phí cân bằng.
- Duyệt toàn bộ cây cần \(O(N)\) thời gian vì mỗi nút được thăm một số lần hằng.

Nếu cây nhị phân được cân bằng tốt, chiều cao thường là \(O(\log N)\). Khi đó tìm kiếm, chèn hoặc xóa có thể đạt \(O(\log N)\) trong các cấu trúc cân bằng phù hợp.

Nếu cây bị lệch thành một đường đi, chiều cao là \(N-1\), nên thao tác phụ thuộc đường đi có thể tốn \(O(N)\).

Với cây \(m\) nhánh cân bằng, số nút tăng theo cấp số nhân theo chiều cao, nên chiều cao tăng theo logarithm cơ số \(m\) của số nút. Tuy nhiên, chỉ biết mỗi nút có tối đa \(m\) con không đảm bảo cây cân bằng.

## 12. Ví dụ tổng hợp

### Ví dụ 1: Cận số nút tối đa

Một cây nhị phân có chiều cao \(h=4\). Số nút tối đa:

\[
N_{\max}=2^{4+1}-1=31.
\]

Số nút tối đa ở mức 4:

\[
2^4=16.
\]

### Ví dụ 2: Cận chiều cao

Một cây tam phân có \(N=40\) nút. Ta có:

\[
h\ge
\left\lceil\log_3((3-1)\cdot40+1)\right\rceil-1
=\lceil\log_3 81\rceil-1
=4-1=3.
\]

Vậy chiều cao ít nhất là 3. Cây tam phân hoàn hảo chiều cao 3 có tối đa:

\[
1+3+9+27=40
\]

nút, nên trong trường hợp này cận đạt được.

### Ví dụ 3: Số lá của cây đầy

Một cây nhị phân đầy có 12 nút trong. Số lá:

\[
L=I+1=13.
\]

Tổng số nút:

\[
N=I+L=25.
\]

### Ví dụ 4: Phân biệt cây đầy và cây hoàn hảo

Một cây nhị phân có các nút trong đều có đúng hai con nhưng các lá nằm ở độ sâu 2 và 3. Cây đó là cây nhị phân đầy, nhưng không hoàn hảo. Công thức \(L=I+1\) vẫn đúng, còn công thức số nút theo chiều cao \(2^{h+1}-1\) chỉ là cận trên, không nhất thiết đạt dấu bằng.

## 13. Những lỗi thường gặp

| Lỗi | Vì sao sai | Cách khắc phục |
|---|---|---|
| Đánh số gốc ở mức 1 rồi dùng công thức mức 0 | Mọi số mũ bị lệch một đơn vị | Ghi rõ gốc ở mức 0 hay 1 |
| Cho rằng cây nhị phân phải có đúng hai con ở mọi nút | Định nghĩa cây nhị phân chỉ yêu cầu nhiều nhất hai con | Phân biệt cây nhị phân thường và cây nhị phân đầy |
| Nhầm cây đầy với cây hoàn hảo | Cây đầy không yêu cầu mọi lá cùng mức | Kiểm tra riêng số con và độ sâu lá |
| Dùng công thức \(2^{h+1}-1\) như số nút chính xác cho mọi cây nhị phân | Đây chỉ là cận trên | Dùng dấu \(\le\), chỉ dùng dấu bằng khi cây hoàn hảo |
| Dùng \(L=I+1\) cho mọi cây nhị phân | Công thức này yêu cầu cây nhị phân đầy | Kiểm tra mọi nút trong có đúng hai con |
| Nhầm chiều cao là số nút trên đường đi | Bài này đo chiều cao bằng số cạnh | Đường đi có \(h+1\) nút |
| Cho rằng giới hạn số con bảo đảm cây cân bằng | Cây vẫn có thể lệch thành đường đi | Cần thêm điều kiện hoặc thuật toán cân bằng |
| Dùng công thức m-ary khi \(m=1\) | Công thức cấp số nhân có mẫu \(m-1=0\) | Xét riêng cây một nhánh, là một đường đi |
| Dùng công thức mảng của cây hoàn chỉnh cho cây tùy ý | Có thể xuất hiện nhiều vị trí trống | Chọn biểu diễn con trỏ hoặc cấu trúc phù hợp |

## 14. Bài tập tự kiểm tra

**Câu 1.** Định nghĩa cây nhị phân. Một nút có thể có bao nhiêu con?

**Câu 2.** Một cây nhị phân có chiều cao 5. Tính số nút tối đa ở mức 5 và tổng số nút tối đa.

**Câu 3.** Một cây 4 nhánh có chiều cao 2. Tính cận trên số nút.

**Câu 4.** Một cây nhị phân có 20 nút. Dùng cận logarithm để tìm chiều cao nhỏ nhất có thể.

**Câu 5.** Một cây tam phân đầy có 7 nút trong. Tính số lá và tổng số nút.

**Câu 6.** Một cây nhị phân đầy có 9 lá. Tính số nút trong và tổng số nút.

**Câu 7.** Giải thích vì sao cây nhị phân hoàn hảo chiều cao \(h\) có \(2^h\) lá.

**Câu 8.** Vì sao tìm kiếm trên cây nhị phân không cân bằng có thể mất \(O(N)\) thời gian?

### Gợi ý đáp án

1. Mỗi nút có nhiều nhất hai con, được phân biệt là con trái và con phải; một nút có thể có 0, 1 hoặc 2 con.
2. Mức 5 có tối đa \(2^5=32\) nút; tổng số nút tối đa là \(2^6-1=63\).
3. \(N\le1+4+16=21\), cũng bằng \((4^3-1)/(4-1)=21\).
4. \(h\ge\lceil\log_2(21)\rceil-1=5-1=4\). Cây hoàn chỉnh có thể đạt chiều cao 4.
5. \(L=(3-1)\cdot7+1=15\); \(N=7+15=22\).
6. \(I=L-1=8\); \(N=I+L=17\).
7. Mức cuối là mức \(h\), mỗi nút có đúng hai con ở các mức trước, nên số nút mức \(h\) là \(2^h\); tất cả các nút mức đó là lá.
8. Cây có thể lệch thành một đường đi dài gần \(N\), nên thao tác tìm kiếm có thể phải đi qua gần như mọi nút.

## Kết luận

Cây nhị phân có nhiều nhất hai con mỗi nút; cây \(m\) nhánh có nhiều nhất \(m\) con. Với gốc ở mức 0 và chiều cao đo bằng số cạnh, số nút ở mức \(i\) không vượt quá \(m^i\), tổng số nút không vượt quá \((m^{h+1}-1)/(m-1)\), còn một cây cao \(h\) phải có ít nhất \(h+1\) nút. Trong cây đầy \(m\) nhánh, số lá và số nút trong thỏa \(L=(m-1)I+1\); trong cây hoàn hảo, mọi mức đều đạt cận tối đa. Các cận này là nền tảng để phân tích chiều cao, bộ nhớ và thời gian thao tác trên cây trong khoa học máy tính.
