# Cây nhị phân đầy đủ (full), hoàn chỉnh (complete), hoàn hảo (perfect) và suy biến

## 1. Bốn hình dạng cây, bốn đặc tính khác nhau

Một ứng dụng cần lưu dữ liệu theo thứ tự ưu tiên hoặc biểu diễn các phép tính thường sử dụng **cây nhị phân**. Tuy nhiên, không phải cây nhị phân nào cũng có hình dạng giống nhau. Một cây có thể yêu cầu mỗi nút trong có đúng hai con; cây khác có thể cần lấp các vị trí từ trái sang phải; cây khác nữa có mọi lá ở cùng độ sâu. Những điều kiện hình dạng này ảnh hưởng trực tiếp tới **chiều cao, số nút, cách lưu bằng mảng và hiệu năng thuật toán**.

Bốn khái niệm thường gặp:

- **Full binary tree — cây nhị phân đầy đủ/nghiêm ngặt:** mỗi nút có **0 hoặc 2 con**.
- **Complete binary tree — cây nhị phân hoàn chỉnh:** mọi mức trước mức cuối được lấp đầy; mức cuối được lấp **liên tục từ trái sang phải**.
- **Perfect binary tree — cây nhị phân hoàn hảo:** mọi nút trong có đúng 2 con và mọi lá ở **cùng một độ sâu**; tương đương mọi mức đều đầy.
- **Degenerate binary tree — cây nhị phân suy biến:** mỗi nút trong chỉ có **đúng 1 con**, nên cây có dạng một chuỗi.

Các từ tiếng Việt “đầy đủ”, “hoàn chỉnh”, “hoàn hảo” có thể được dịch khác nhau trong tài liệu. Bài này luôn ghi kèm tên tiếng Anh **full, complete, perfect** để tránh nhầm lẫn. Một số tài liệu dùng từ “full” theo nghĩa khác; khi làm bài, hãy dựa trên **định nghĩa**, không chỉ dựa vào bản dịch.

Trong module **COMPUTER_SCIENCE_DATA_STRUCTURES**, người học xây dựng nền tảng qua mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị; đồng thời học bất biến, thao tác và độ phức tạp thời gian/bộ nhớ để chọn cấu trúc phù hợp. Bài thuộc chương **Cây cơ bản** này tập trung vào hình dạng cây nhị phân và những hệ quả định lượng của chúng.

Sau bài học, bạn có thể:

1. Nhận diện và phân biệt full, complete, perfect và degenerate.
2. Nêu điều kiện về số con, độ sâu lá và thứ tự lấp các vị trí.
3. Tính số nút trong, số lá, tổng số nút và chiều cao theo từng loại.
4. Kiểm tra hình dạng cây bằng thuật toán và Python.
5. Giải thích vì sao complete tree phù hợp với biểu diễn mảng của binary heap.
6. Phân tích bộ nhớ, độ sâu đệ quy và chi phí duyệt theo số nút/chiều cao.
7. Chọn loại cây phù hợp với bài toán, không suy luận từ hình vẽ thiếu quy tắc.

## 2. Nhắc lại mô hình cây nhị phân

Một **cây nhị phân có gốc** là cây có thứ tự mà mỗi nút có tối đa hai vị trí con:

- **left:** con trái.
- **right:** con phải.

Mỗi vị trí có thể rỗng. Vì hai vị trí có nhãn trái/phải, đổi con trái thành con phải thường tạo ra một cây nhị phân khác về cấu trúc có thứ tự.

~~~text
          A
         / \
        B   C
       /     \
      D       E
~~~

Ở hình trên, A có hai con B và C; B chỉ có con trái D; C chỉ có con phải E. Cây này là **cây nhị phân**, nhưng chưa chắc là full, complete hay perfect.

### 2.1. Số con của một nút

Trong cây nhị phân, số con của một nút thuộc tập:

\[
\operatorname{childCount}(v)\in\{0,1,2\}.
\]

- 0 con: nút lá.
- 1 con: nút có đúng một nhánh.
- 2 con: nút có đủ con trái và con phải.

**Không được suy rằng “cây nhị phân” đồng nghĩa với “mọi nút có hai con”.** Cây nhị phân chỉ đặt giới hạn tối đa hai vị trí con.

### 2.2. Quy ước chiều cao

Trong bài này, **chiều cao h được đếm theo số cạnh** từ gốc tới lá sâu nhất:

- Cây chỉ có một nút: h = 0.
- Cây có gốc và một con: h = 1.
- Một đường gồm h cạnh có h+1 nút.

Nếu tài liệu khác đếm chiều cao theo **số nút**, kết quả sẽ lớn hơn 1. Khi dùng công thức, luôn kiểm tra quy ước trước.

### 2.3. Các thuật ngữ liên quan

- **Nút trong (internal node):** nút có ít nhất một con.
- **Lá (leaf):** nút không có con.
- **Mức/depth:** số cạnh từ gốc tới nút theo quy ước depth(root)=0.
- **Mức cuối:** mức có độ sâu h, chứa các lá sâu nhất; với complete tree, vị trí nút ở mức này được lấp từ trái sang phải.

## 3. Full binary tree — cây nhị phân đầy đủ/nghiêm ngặt

Một cây nhị phân là **full** nếu mỗi nút có:

\[
\boxed{\text{0 con hoặc đúng 2 con}.}
\]

Không có nút nào có đúng **một con**. Cây có thể có nhiều mức và không bắt buộc các lá ở cùng độ sâu.

### 3.1. Ví dụ full

~~~text
            A
           / \
          B   C
         / \
        D   E
~~~

- A có hai con B, C.
- B có hai con D, E.
- C, D, E không có con.
- Không có nút nào có đúng một con.

Đây là **full**. Nhưng chưa phải perfect vì C là lá ở độ sâu 1 còn D, E ở độ sâu 2.

### 3.2. Ví dụ không full

~~~text
            A
           / \
          B   C
         /
        D
~~~

B có đúng một con D, nên cây **không full**. Dù gốc có hai con và phần lớn nút là lá, chỉ cần **một nút trong có một con** là điều kiện full bị vi phạm.

### 3.3. Full không yêu cầu lấp từ trái sang phải

~~~text
            A
           / \
          B   C
             / \
            D   E
~~~

Mọi nút trong A, C đều có đúng hai con; B, D, E là lá. Vì vậy cây **full**. Nhưng cây **không complete**: ở mức cuối, hai vị trí con của C được lấp trong khi các vị trí con của B còn trống. Cây cũng không perfect vì B là lá ở độ sâu 1, D và E ở độ sâu 2.

### 3.4. Full không có nghĩa mỗi nút đều có hai con

Lá là ngoại lệ hợp lệ: lá có **0 con**. Nếu hiểu “full” là mọi nút phải có đúng hai con, ta sẽ loại nhầm mọi cây hữu hạn, vì một cây hữu hạn không rỗng phải có ít nhất một lá.

Điều kiện chính xác là **mỗi nút có 0 hoặc 2 con**.

## 4. Complete binary tree — cây nhị phân hoàn chỉnh

Một cây nhị phân là **complete** khi:

1. Mọi mức **trước mức cuối** đều được lấp đầy.
2. Ở **mức cuối**, các nút được đặt liên tục từ **trái sang phải**, không có khoảng trống trước một nút khác.

Nút cuối có thể không đủ cả hai con. Điều kiện complete không bắt buộc mỗi nút trong có 2 con.

### 4.1. Ví dụ complete

~~~text
            A
           / \
          B   C
         / \  /
        D  E F
~~~

Mức 0 có A; mức 1 có đủ B, C; mức cuối có D, E, F nằm liên tục từ trái qua phải. Đây là **complete**.

Nút C chỉ có con trái F, không có con phải; do đó cây **không full**. Ví dụ này cho thấy complete **không suy ra full**.

### 4.2. Ví dụ không complete

~~~text
            A
           / \
          B   C
         /     \
        D       E
~~~

Ở mức cuối, D nằm tại vị trí con trái của B, nhưng E nằm ở vị trí con phải của C trong khi các vị trí giữa chưa được lấp. Có **khoảng trống bên trái trước một nút bên phải**, nên cây không complete.

### 4.3. Cách nhận diện bằng thứ tự level-order

Hãy duyệt BFS từ trái sang phải. Sau khi gặp **vị trí con rỗng đầu tiên**, tất cả vị trí con xuất hiện sau đó đều phải rỗng. Nếu một nút xuất hiện sau khoảng trống đầu tiên, cây không complete.

~~~text
Complete:
    A B C D E F None None None None None ...

Không complete:
    A B C D None None E ...
                      ^
          Có nút sau vị trí rỗng.
~~~

Đây cũng là lý do complete tree có thể được lưu gọn trong **mảng liên tiếp** mà không cần lưu các con trỏ null giữa những nút thực.

## 5. Perfect binary tree — cây nhị phân hoàn hảo

Một cây nhị phân là **perfect** khi:

- Mọi nút trong có **đúng hai con**.
- Tất cả các lá nằm ở **cùng một độ sâu**.

Tương đương, **mọi mức từ 0 tới h đều có đủ \(2^d\) nút ở mức d**.

### 5.1. Ví dụ perfect

~~~text
                A
              /   \
             B     C
            / \   / \
           D   E F   G
~~~

Ở đây:

- Mức 0 có \(1=2^0\) nút.
- Mức 1 có \(2=2^1\) nút.
- Mức 2 có \(4=2^2\) nút.
- Mọi nút trong có hai con.
- Bốn lá D, E, F, G đều ở độ sâu 2.

### 5.2. Perfect đồng thời full và complete

Nếu cây perfect:

- Mọi nút trong có 2 con ⇒ **full**.
- Mọi mức trước mức cuối đầy, mức cuối cũng đầy ⇒ **complete**.

Do đó:

\[
\boxed{\text{Perfect}\Rightarrow\text{Full}\land\text{Complete}.}
\]

Chiều ngược lại không luôn đúng: ngay cả khi cây vừa full vừa complete, các lá vẫn có thể nằm ở nhiều độ sâu. Muốn là perfect, cây còn phải có **mọi lá cùng độ sâu**.

### 5.3. Perfect là trường hợp cân đối tuyệt đối

Perfect có cấu trúc đối xứng về số lượng nút theo từng mức. Điều đó làm các công thức số nút đặc biệt đơn giản. Tuy nhiên, trong ứng dụng thực tế, ta không phải lúc nào cũng cần cây perfect; cây complete thường đã đủ để lưu heap hiệu quả, còn cây tìm kiếm có thể cần cân bằng theo một tiêu chí khác.

## 6. Degenerate binary tree — cây nhị phân suy biến

Một cây nhị phân được gọi là **degenerate** nếu mọi nút trong có **đúng một con**. Cây có dạng một đường đi:

~~~text
    A
     \
      B
     /
    C
     \
      D
~~~

Mỗi nút A, B, C chỉ có một con; D là lá. Cây có thể nghiêng chủ yếu về trái (**left-skewed**) hoặc về phải (**right-skewed**) hoặc đổi hướng trái/phải qua các mức. Điều quan trọng là mỗi nút trong chỉ có một nhánh tiếp tục.

### 6.1. Cây suy biến không full

Với cây suy biến có hơn một nút, mỗi nút trong có một con, vi phạm điều kiện full. Vì vậy nó **không full** và cũng **không perfect**.

Một cây suy biến một phía liên tục vẫn là cây nhị phân hợp lệ: mỗi nút không có quá hai con. Nhưng chiều cao của nó tăng tuyến tính theo số nút.

### 6.2. Degenerate khác với complete

~~~text
Degenerate:
    A
   /
  B
 /
C

Complete nhưng không degenerate:
      A
     / \
    B   C
   /
  D
~~~

Cây complete ở hình thứ hai có nút A với hai con, nên không phải degenerate. Ngược lại, một cây suy biến có **n>2** không lấp đầy các mức trước mức cuối theo quy tắc complete. Trường hợp biên n=2 với con duy nhất nằm bên trái vẫn complete.

### 6.3. Một nút là trường hợp biên

Một cây chỉ có gốc R không có nút trong. Mệnh đề “mọi nút trong có đúng một con” đúng theo kiểu **vacuous truth** vì không có nút trong nào để vi phạm. Tuy vậy, trong bài này ta chỉ gọi cây là **suy biến không tầm thường** khi có ít nhất hai nút và mọi nút trong có đúng một con; trường hợp một nút sẽ được xem là cây đơn nút, có thể thỏa nhiều phân loại khác.

## 7. So sánh trực tiếp bốn loại cây

| Đặc điểm | Full | Complete | Perfect | Degenerate (không tầm thường) |
| --- | --- | --- | --- | --- |
| Mỗi nút trong có đúng 2 con | Có | Không bắt buộc | Có | Không |
| Có nút trong chỉ 1 con | Không | Có thể | Không | Có, đúng 1 con |
| Các mức trước mức cuối đầy | Không bắt buộc | Có | Có | Không với n>2 |
| Mức cuối lấp trái sang phải | Không bắt buộc | Có | Có và đầy hoàn toàn | Có thể, tùy hướng nhánh |
| Tất cả lá cùng độ sâu | Không bắt buộc | Không bắt buộc | Có | Có (chỉ một lá) |
| Dạng chuỗi một nhánh | Không với n>1 | Có nếu n=2 và con trái | Không với n>1 | Có |

Các quan hệ bao hàm đúng:

\[
\boxed{\text{Perfect}\Rightarrow\text{Full}\land\text{Complete}}
\]

Với cây nhị phân không rỗng, perfect luôn là full và complete. Tuy nhiên, **full đồng thời complete vẫn chưa đủ để kết luận perfect**.

Nhưng:

- Full **không suy ra** complete.
- Complete **không suy ra** full.
- Degenerate với n>1 không full và không perfect; nó chỉ complete trong trường hợp biên n=2 với con duy nhất ở bên trái.
- Full **và** complete vẫn có thể không perfect: các nút ở một mức áp chót có thể có hai con, trong khi các nút khác cùng mức là lá.

### 7.1. Bộ ví dụ tối thiểu để phân biệt

~~~text
FULL nhưng không COMPLETE:

        A
       / \
      B   C
         / \
        D   E

COMPLETE nhưng không FULL:

        A
       / \
      B   C
     / \  /
    D  E F

PERFECT (đồng thời full và complete):

        A
       / \
      B   C
     / \ / \
    D  E F  G

FULL VÀ COMPLETE NHƯNG KHÔNG PERFECT:

        A
       / \
      B   C
     / \ / \
    D  E F  G
   / \
  H   I

DEGENERATE:

    A
     \
      B
     /
    C
     \
      D
~~~

## 8. Công thức số nút của full binary tree

Gọi:

- \(I\): số nút trong.
- \(L\): số lá.
- \(n=I+L\): tổng số nút.

Trong cây full, mỗi nút trong có **đúng 2 con**, nên tổng số cạnh đếm từ các nút cha là:

\[
E=2I.
\]

Mọi cây không rỗng có gốc đều có:

\[
E=n-1=I+L-1.
\]

Đặt hai biểu thức bằng nhau:

\[
2I=I+L-1
\]

suy ra:

\[
\boxed{L=I+1.}
\]

Thay vào n:

\[
\boxed{n=2I+1=2L-1.}
\]

### 8.1. Hệ quả

- Số lá luôn **nhiều hơn số nút trong đúng 1**.
- Tổng số nút của một cây full không rỗng luôn là **số lẻ**.
- \(I=(n-1)/2\), \(L=(n+1)/2\).
- Nếu biết L thì \(I=L-1\), \(n=2L-1\).

Ví dụ một cây full có I = 7 nút trong:

\[
L=8,\qquad n=7+8=15.
\]

### 8.2. Cẩn thận khi áp dụng

Công thức **L = I + 1** chỉ áp dụng cho **full binary tree**, không phải mọi cây nhị phân.

~~~text
      A
     / \
    B   C
   /
  D
~~~

Đây không full vì B chỉ có một con. Nó có I = 2 (A, B) và L = 2 (C, D), không thỏa L = I+1.

## 9. Công thức số nút của perfect binary tree

Gọi **h** là chiều cao theo số cạnh, gốc có độ sâu 0 và mọi lá ở độ sâu h.

Vì mọi mức đều đầy, số nút ở độ sâu d là:

\[
N_d=2^d,\qquad 0\le d\le h.
\]

Tổng số nút:

\[
n=\sum_{d=0}^{h}2^d
=1+2+4+\cdots+2^h.
\]

Đây là cấp số nhân:

\[
\boxed{n=2^{h+1}-1.}
\]

Ở mức cuối, mọi nút đều là lá:

\[
\boxed{L=2^h.}
\]

Số nút trong ở các mức 0 đến h−1:

\[
\boxed{I=1+2+\cdots+2^{h-1}=2^h-1.}
\]

Với h = 0, tổng là một nút gốc và một lá; công thức cho \(n=1\), \(L=1\), \(I=0\).

### 9.1. Ví dụ perfect cao 3 cạnh

~~~text
Độ sâu 0:                1 nút
                          A

Độ sâu 1:                2 nút
                        B   C

Độ sâu 2:                4 nút
                       D E F G

Độ sâu 3:                8 nút (các lá)

Tổng số nút = 1 + 2 + 4 + 8 = 15
Chiều cao h = 3
Số lá = 8
Số nút trong = 7
~~~

### 9.2. Suy ra chiều cao từ số nút

Nếu biết n và cây chắc chắn perfect:

\[
h=\log_2(n+1)-1.
\]

Vì h là số nguyên không âm, n+1 phải là lũy thừa của 2. Nếu n = 12, ta không thể có một perfect binary tree có đúng 12 nút.

## 10. Công thức và giới hạn của complete binary tree

Complete tree lấp mọi mức trước mức cuối. Nếu chiều cao theo cạnh là h:

- Các mức 0 đến h−1 có đủ \(2^h-1\) nút.
- Mức cuối có ít nhất 1 và nhiều nhất \(2^h\) nút.

Với cây không rỗng:

\[
\boxed{2^h\le n\le2^{h+1}-1.}
\]

Do đó:

\[
\boxed{h=\lfloor\log_2 n\rfloor.}
\]

### 10.1. Số lá của complete tree

Với cách đánh chỉ số mảng 0-based ở mục 12, các nút trong nằm tại các chỉ số từ 0 đến \(\lfloor n/2\rfloor-1\), còn các lá từ \(\lfloor n/2\rfloor\) đến n−1. Vì vậy:

\[
\boxed{I=\lfloor n/2\rfloor,\qquad
L=\lceil n/2\rceil.}
\]

Đây là hệ quả của **hình dạng complete**, không phải công thức chung cho mọi cây nhị phân.

### 10.2. Ví dụ n = 10

Với n = 10:

- \(h=\lfloor\log_2 10\rfloor=3\).
- Các mức 0, 1, 2 đầy, chứa \(1+2+4=7\) nút.
- Mức cuối có \(10-7=3\) nút, ở ba vị trí trái nhất.
- \(I=\lfloor10/2\rfloor=5\).
- \(L=\lceil10/2\rceil=5\).

~~~text
            A
          /   \
         B     C
        / \   / \
       D   E F   G
      / \ /
     H  I J
~~~

Đây là complete vì các mức 0, 1 và 2 đầy đủ; mức cuối có ba nút H, I, J ở ba vị trí trái nhất. Cây **không full** vì E chỉ có một con J. Các lá F, G, H, I, J nằm ở độ sâu 2 hoặc 3, nên cây cũng **không perfect**.

Nếu chỉ có H và I dưới D (bỏ J), ta có cây 9 nút **vừa full vừa complete nhưng không perfect**: E, F, G là lá ở độ sâu 2, còn H, I ở độ sâu 3. Đây là phản ví dụ cho suy luận sai rằng full cộng complete sẽ luôn cho perfect.


### 10.3. Tại sao complete có thể có lá ở nhiều độ sâu?

Trong hình n = 10, F và G là lá ở độ sâu 2, còn H, I, J ở độ sâu 3. E là nút trong vì có con J. Điều này hợp lệ vì complete chỉ quy định **vị trí lấp mức cuối từ trái qua phải**, không yêu cầu mọi lá ở cùng độ sâu.

Vì thế, complete **không tự động perfect**. Full cũng không tự động complete. Perfect phải thỏa cả điều kiện **mọi nút trong có 2 con** và **mọi lá cùng độ sâu**.

## 11. Chiều cao và số nút: so sánh bốn hình dạng

Ký hiệu n là tổng số nút, h là chiều cao tính theo cạnh, I là số nút trong, L là số lá. Với cây không rỗng:

| Loại cây | Quan hệ về nút | Chiều cao |
| --- | --- | --- |
| **Full** | \(L=I+1\), \(n=2I+1=2L-1\) | Phụ thuộc hình dạng; không suy ra chỉ từ n |
| **Complete** | \(I=\lfloor n/2\rfloor\), \(L=\lceil n/2\rceil\) | \(h=\lfloor\log_2 n\rfloor\) |
| **Perfect** | \(n=2^{h+1}-1\), \(I=2^h-1\), \(L=2^h\) | \(h=\log_2(n+1)-1\) |
| **Degenerate, n>1** | \(I=n-1\), \(L=1\) | \(h=n-1\) |

### 11.1. Bảng ví dụ

| Ví dụ | n | I | L | h (cạnh) | Phân loại |
| --- | ---: | ---: | ---: | ---: | --- |
| Một nút R | 1 | 0 | 1 | 0 | Full, complete, perfect |
| Perfect cao 2 | 7 | 3 | 4 | 2 | Full, complete, perfect |
| Complete n=6 | 6 | 3 | 3 | 2 | Complete, không full, không perfect |
| Full và complete n=9 | 9 | 4 | 5 | 3 | Full, complete, không perfect |
| Degenerate n=5 | 5 | 4 | 1 | 4 | Suy biến |

**Chú ý:** Ví dụ complete n=6 có các mức: gốc; hai con; mức cuối có ba vị trí trái nhất. Nút ở mức áp chót có đúng một con, nên không full. Ví dụ n=9 có mọi nút trong hai con, nhưng có lá ở độ sâu 2 và 3, nên không perfect.

### 11.2. So sánh chiều cao theo cùng n

Với n nút:

- Cây degenerate có chiều cao **n−1**, là trường hợp xấu nhất.
- Cây complete có chiều cao **floor(log₂ n)**.
- Cây perfect là một trường hợp đặc biệt của complete, với n đúng bằng \(2^{h+1}-1\).
- Cây full có thể rất lệch hoặc tương đối cân bằng; chỉ điều kiện 0 hoặc 2 con không đảm bảo h nhỏ.

Ví dụ cây full có thể có một nhánh tiếp tục dài trong khi các nhánh khác kết thúc sớm. Do đó, **full không đồng nghĩa với cân bằng**.

## 12. Biểu diễn cây nhị phân bằng mảng

Với cây complete, ta có thể lưu các nút theo **level-order** trong một mảng liên tục mà không cần chèn khoảng trống.

### 12.1. Công thức chỉ số 0-based

Nếu nút ở chỉ số i:

\[
\boxed{
\begin{aligned}
left(i)&=2i+1,\\
right(i)&=2i+2,\\
parent(i)&=\left\lfloor\frac{i-1}{2}\right\rfloor
\quad(i>0).
\end{aligned}}
\]

Với mảng có n phần tử:

- Con trái tồn tại nếu \(2i+1<n\).
- Con phải tồn tại nếu \(2i+2<n\).
- Nút ở i = 0 là gốc, không có cha.

### 12.2. Ví dụ complete n = 10

~~~text
Chỉ số:  0  1  2  3  4  5  6  7  8  9
Giá trị: A  B  C  D  E  F  G  H  I  J

             A(0)
           /      \
        B(1)      C(2)
       /   \      /   \
    D(3)  E(4) F(5)  G(6)
    / \   /
 H(7) I(8) J(9)
~~~

Các chỉ số con của B(1) là 3 và 4; của C(2) là 5 và 6; của D(3) là 7 và 8; của E(4) là 9 và 10, nhưng chỉ số 10 **không nhỏ hơn n**, nên E chỉ có con trái J.

Đây là lý do **complete không có nghĩa full**: phần tử cuối cùng có thể nằm ở con trái mà không có con phải.

### 12.3. Công thức 1-based

Một số sách dùng mảng bắt đầu tại chỉ số 1:

\[
left(i)=2i,\qquad right(i)=2i+1,\qquad
parent(i)=\lfloor i/2\rfloor.
\]

Đừng trộn hai hệ chỉ số. Khi giải bài hoặc đọc code, xác định **root nằm ở index 0 hay index 1** trước khi dùng công thức.

## 13. Vì sao complete phù hợp với binary heap?

**Binary heap** thường được biểu diễn bằng mảng và có hai bất biến chính:

1. **Bất biến hình dạng:** cây là complete binary tree.
2. **Bất biến thứ tự heap:** với max-heap, khóa cha không nhỏ hơn khóa con; với min-heap, khóa cha không lớn hơn khóa con.

Heap **không cần perfect**. Nó chỉ cần complete để các nút được lưu liên tiếp trong mảng, không có khoảng trống gây lãng phí lớn.

Ví dụ một max-heap:

~~~text
          90
        /    \
       70     80
      / \    /
     30 50  60

Mảng level-order:
[90, 70, 80, 30, 50, 60]
~~~

- Hình dạng complete: các vị trí được lấp từ trái qua phải.
- Thứ tự max-heap: 90 lớn hơn 70 và 80; 70 lớn hơn 30 và 50; 80 lớn hơn 60.
- Cây không perfect vì mức cuối chưa đầy.

Một cây complete có thể **không full**, như nút 80 chỉ có một con trái 60. Điều đó không ngăn nó trở thành heap hợp lệ.

### 13.1. Chiều cao và thao tác heap

Với n phần tử, complete tree có:

\[
h=\lfloor\log_2 n\rfloor.
\]

Vì thế, đi từ một nút lên gốc hoặc từ gốc xuống một lá mất tối đa **O(log n)** bước. Điều này hỗ trợ:

- **Sift up** sau khi thêm phần tử: O(log n).
- **Sift down** sau khi lấy phần tử cực trị: O(log n).
- Xem phần tử gốc: O(1).
- Xây heap bằng phương pháp bottom-up: O(n), không phải O(n log n) khi dùng thuật toán chuẩn.

Nếu heap bị biến dạng thành một chuỗi, độ cao có thể thành O(n) và lợi thế này mất đi. **Complete là điều kiện hình dạng giúp giới hạn chiều cao**, còn heap-order là điều kiện giá trị.

## 14. Vì sao degenerate gây vấn đề cho cây tìm kiếm?

Một **binary search tree (BST)** có quy tắc sắp thứ tự: các khóa bên trái nhỏ hơn nút, các khóa bên phải lớn hơn nút theo comparator đã chọn. Nếu lần lượt chèn dữ liệu đã sắp tăng mà không cân bằng, BST có thể trở thành:

~~~text
1
 \
  2
   \
    3
     \
      4
       \
        5
~~~

Đây là cây suy biến nghiêng phải. Với n nút:

- Chiều cao h = n−1.
- Tìm khóa có thể phải đi qua O(n) nút.
- Chèn hoặc xóa cũng có thể O(n).
- Đệ quy theo đường cây có thể sâu O(n).

Trong khi đó, một BST cân bằng giữ chiều cao O(log n), giúp tìm/chèn/xóa O(log n) theo các điều kiện của cấu trúc cân bằng.

**Lưu ý:** BST không bắt buộc là complete, full hay perfect. Các cấu trúc như AVL hoặc Red-Black tree dùng quy tắc cân bằng riêng; chúng có thể có nút một con và không có hình dạng perfect.

## 15. Cây full và cách xây dựng từ biểu thức

Một **cây biểu thức nhị phân** thường có:

- Nút trong biểu diễn toán tử hai ngôi, ví dụ cộng, trừ, nhân, chia.
- Lá biểu diễn toán hạng hoặc hằng số.

Nếu mọi toán tử đều có đúng hai toán hạng con, các nút trong có đúng hai con; cây biểu thức là **full**. Nhưng cây đó không nhất thiết complete hay perfect.

~~~text
            +
           / \
          *   -
         / \ / \
        a  b c  d
~~~

Tất cả nút trong có hai con; các lá ở cùng độ sâu 2 nên cây này đồng thời **full, complete và perfect**.

Nếu biểu thức có toán tử một ngôi, chẳng hạn phép đổi dấu của x, cây cú pháp có thể có nút trong một con và không còn full theo định nghĩa nhị phân đầy đủ nghiêm ngặt. Cấu trúc vẫn là cây nhị phân hợp lệ.

## 16. Cài đặt nút nhị phân trong Python

Ta dùng một lớp nút nhỏ có hai trường **left** và **right**. Lớp không tự ép cây phải full hay complete; các điều kiện đó được kiểm tra bằng những hàm riêng.

~~~python
from dataclasses import dataclass


@dataclass(eq=False)
class BinaryNode:
    value: object
    left: "BinaryNode | None" = None
    right: "BinaryNode | None" = None


# Full nhưng không complete.
full_not_complete = BinaryNode(
    "A",
    left=BinaryNode("B"),
    right=BinaryNode(
        "C",
        left=BinaryNode("D"),
        right=BinaryNode("E"),
    ),
)

# Complete nhưng không full (6 nút).
complete_not_full = BinaryNode(
    "A",
    left=BinaryNode(
        "B", BinaryNode("D"), BinaryNode("E")
    ),
    right=BinaryNode("C", BinaryNode("F"), None),
)

# Perfect cao 2.
perfect = BinaryNode(
    "A",
    left=BinaryNode("B", BinaryNode("D"), BinaryNode("E")),
    right=BinaryNode("C", BinaryNode("F"), BinaryNode("G")),
)

# Degenerate nghiêng phải.
degenerate = BinaryNode(
    1,
    right=BinaryNode(
        2,
        right=BinaryNode(3, right=BinaryNode(4)),
    ),
)
~~~

**Lưu ý:** eq=False giữ so sánh identity của đối tượng. Nếu hai nút có cùng giá trị value, chúng vẫn là hai nút riêng trong cây. Điều này hữu ích khi kiểm tra một đối tượng có xuất hiện nhiều lần hay không.

## 17. Viết các hàm nhận diện bốn hình dạng

Các hàm dưới đây giả định đầu vào đã là **một cây nhị phân hợp lệ**, nghĩa là không có chu trình và không có cùng một đối tượng nút được gắn vào hai vị trí. Mục 18 sẽ trình bày cách kiểm tra điều kiện này.

### 17.1. Kiểm tra full

Một cây không full nếu tìm thấy bất kỳ nút nào có **đúng một con**:

~~~python
def is_full(root: "BinaryNode | None") -> bool:
    if root is None:
        return False  # Quy ước API: cây rỗng không phân loại.

    stack = [root]
    while stack:
        node = stack.pop()
        has_left = node.left is not None
        has_right = node.right is not None

        if has_left != has_right:
            return False
        if has_left:
            stack.append(node.left)
            stack.append(node.right)
    return True
~~~

Điều kiện **has_left != has_right** phát hiện trường hợp chỉ có một con. Nếu có cả hai con thì tiếp tục kiểm tra; nếu không có con nào thì nút là lá hợp lệ.

### 17.2. Kiểm tra complete bằng BFS

~~~python
from collections import deque


def is_complete(root: "BinaryNode | None") -> bool:
    if root is None:
        return False  # Quy ước API của bài.

    queue = deque([root])
    gap_seen = False

    while queue:
        node = queue.popleft()
        for child in (node.left, node.right):
            if child is None:
                gap_seen = True
            else:
                if gap_seen:
                    return False
                queue.append(child)
    return True
~~~

Khi đã thấy một vị trí con rỗng, bất kỳ nút con nào xuất hiện sau đó theo thứ tự BFS trái sang phải đều chứng minh có **khoảng trống trước một nút**. Nếu không gặp tình huống ấy, cây complete.

### 17.3. Kiểm tra perfect

~~~python
def is_perfect(root: "BinaryNode | None") -> bool:
    if root is None:
        return False  # Quy ước API của bài.

    stack = [(root, 0)]
    leaf_depth = None

    while stack:
        node, depth = stack.pop()
        left_exists = node.left is not None
        right_exists = node.right is not None

        if left_exists != right_exists:
            return False  # Nút trong chỉ có một con.

        if not left_exists:
            if leaf_depth is None:
                leaf_depth = depth
            elif depth != leaf_depth:
                return False
        else:
            stack.append((node.left, depth + 1))
            stack.append((node.right, depth + 1))

    return True
~~~

Hàm kiểm tra đồng thời hai điều kiện: **mọi nút trong có hai con** và **mọi lá có cùng độ sâu**. Đây là cách trực tiếp để kiểm tra perfect, không cần suy luận sai rằng full và complete riêng rẽ đã đủ.

### 17.4. Kiểm tra degenerate

~~~python
def is_degenerate(root: "BinaryNode | None") -> bool:
    if root is None:
        return False

    stack = [root]
    has_internal = False

    while stack:
        node = stack.pop()
        children = [
            child for child in (node.left, node.right)
            if child is not None
        ]
        if len(children) == 2:
            return False
        if len(children) == 1:
            has_internal = True
            stack.append(children[0])

    # Chỉ gọi suy biến không tầm thường nếu có ít nhất một cạnh.
    return has_internal
~~~

Hàm này trả False cho cây rỗng và cây một nút theo **quy ước bài học**. Với cây có ít nhất hai nút, nó trả True khi mọi nút trong có đúng một con.

### 17.5. Kiểm thử các mẫu

~~~python
full_complete_not_perfect = BinaryNode(
    "A",
    left=BinaryNode(
        "B",
        left=BinaryNode("D", BinaryNode("H"), BinaryNode("I")),
        right=BinaryNode("E"),
    ),
    right=BinaryNode(
        "C", BinaryNode("F"), BinaryNode("G")
    ),
)

single = BinaryNode("R")

assert is_full(full_not_complete)
assert not is_complete(full_not_complete)
assert not is_perfect(full_not_complete)

assert not is_full(complete_not_full)
assert is_complete(complete_not_full)
assert not is_perfect(complete_not_full)

assert is_full(perfect)
assert is_complete(perfect)
assert is_perfect(perfect)

assert is_full(full_complete_not_perfect)
assert is_complete(full_complete_not_perfect)
assert not is_perfect(full_complete_not_perfect)

assert is_degenerate(degenerate)
assert not is_full(degenerate)
assert not is_complete(degenerate)

assert is_full(single)
assert is_complete(single)
assert is_perfect(single)
assert not is_degenerate(single)
~~~

Đặc biệt, test **full_complete_not_perfect** là một phản ví dụ quan trọng: một cây có thể full và complete nhưng các lá vẫn ở nhiều độ sâu, nên không perfect.

## 18. Xác thực cây nhị phân trước khi phân loại

Các hàm phân loại ở mục 17 giả định dữ liệu là cây. Nhưng trong Python, chương trình có thể vô tình gắn cùng một nút vào hai vị trí hoặc tạo chu trình:

~~~text
Không phải cây:

        A
       / \
      B   C
       \ /
        X

X được chia sẻ bởi hai cha.

Chu trình:
    A -> B -> C -> A
~~~

Nếu không xác thực, DFS/BFS có thể đếm lặp hoặc chạy vô hạn. Ta dùng identity để phát hiện một đối tượng đã xuất hiện:

~~~python
def validate_binary_tree(root: "BinaryNode | None") -> int:
    """Trả số nút; báo lỗi nếu có chu trình hoặc nút dùng hai lần."""
    if root is None:
        return 0
    if not isinstance(root, BinaryNode):
        raise TypeError("root phải là BinaryNode hoặc None")

    stack = [root]
    seen = set()

    while stack:
        node = stack.pop()
        identity = id(node)
        if identity in seen:
            raise ValueError("chu trình hoặc nút được chia sẻ")
        seen.add(identity)

        if node.left is not None:
            if not isinstance(node.left, BinaryNode):
                raise TypeError("left phải là BinaryNode hoặc None")
            stack.append(node.left)
        if node.right is not None:
            if not isinstance(node.right, BinaryNode):
                raise TypeError("right phải là BinaryNode hoặc None")
            stack.append(node.right)

    return len(seen)


assert validate_binary_tree(perfect) == 7
assert validate_binary_tree(degenerate) == 4
assert validate_binary_tree(None) == 0
~~~

### 18.1. Vì sao dùng id(node)?

Trong lớp BinaryNode, **eq=False** khiến equality mặc định là identity, nhưng dùng **id(node)** làm dấu đã thăm cũng làm rõ ý định: ta muốn phát hiện **cùng một đối tượng** xuất hiện lại, không phải hai nút có cùng value.

Một cây có thể chứa hai nút khác nhau cùng giá trị 10. Điều đó không phải chu trình hoặc nút chia sẻ:

~~~python
two_equal_values = BinaryNode(
    0, BinaryNode(10), BinaryNode(10)
)
assert validate_binary_tree(two_equal_values) == 3
~~~

### 18.2. Chi phí xác thực

Với n nút, hàm duyệt mỗi đối tượng và mỗi liên kết tối đa một lần:

- **Thời gian:** O(n).
- **Bộ nhớ phụ:** O(n) cho set và stack trong trường hợp xấu nhất.

Nếu cấu trúc chỉ được tạo qua API đã bảo vệ bất biến, có thể chạy validate trong **test/debug** hoặc lúc nạp dữ liệu thay vì mỗi lần phân loại. Nếu cây được nhận từ JSON, file hoặc dịch vụ bên ngoài, xác thực trước khi chạy thuật toán thường là lựa chọn an toàn.

## 19. Vì sao mảng tiết kiệm cho complete nhưng lãng phí cho cây suy biến?

Với cây complete, các nút ở level-order chiếm các chỉ số **0 đến n−1 liên tục**. Mảng có n ô là đủ; không cần lưu con trỏ cha/con và không có khoảng trống ở giữa.

Với cây bất kỳ, nếu vẫn dùng công thức chỉ số nhị phân, có thể xuất hiện **rất nhiều ô rỗng**.

### 19.1. Cây nghiêng phải

~~~text
    A
     \
      B
       \
        C
         \
          D
~~~

Theo công thức 0-based:

- A ở index 0.
- B ở index 2.
- C ở index 6.
- D ở index 14.

Chỉ có 4 nút nhưng muốn đặt D ở index 14, mảng phải có ít nhất **15 ô**. Với đường nghiêng phải dài h cạnh, chỉ số nút cuối là:

\[
i_h=2^{h+1}-2.
\]

Mảng cần khoảng \(2^{h+1}-1\) ô, trong khi cây chỉ có h+1 nút. Đây là mức lãng phí theo hàm mũ.

### 19.2. Cây nghiêng trái

~~~text
        A
       /
      B
     /
    C
   /
  D
~~~

Các chỉ số là 0, 1, 3, 7, ...; nút ở độ sâu d có index \(2^d-1\). Mảng cũng cần số ô tăng theo hàm mũ của độ sâu, dù chỉ lưu một nút ở mỗi mức.

### 19.3. Chọn cách biểu diễn

| Hình dạng/nhu cầu | Biểu diễn thường phù hợp |
| --- | --- |
| Complete tree, đặc biệt binary heap | Mảng liên tiếp |
| Cây nhị phân có nhiều vị trí rỗng, chiều cao lớn | Node và con trỏ left/right |
| Cây tổng quát có số con tùy ý | Danh sách children hoặc first-child/next-sibling |
| Cần đi lên parent thường xuyên | Thêm liên kết parent |
| Cần tra cứu nút theo ID | Hash map ID → Node kết hợp cấu trúc cây |

**Không nên chọn mảng chỉ vì cây là nhị phân.** Ưu thế mảng phụ thuộc mạnh vào hình dạng complete hoặc gần complete.

## 20. Phân tích độ phức tạp theo hình dạng

Ký hiệu n là số nút, h là chiều cao theo cạnh, w là số nút lớn nhất ở một mức. Nếu thuật toán phải thăm toàn bộ cây, thời gian thường là **O(n)** bất kể cây full, complete, perfect hay degenerate. Khác biệt lớn nằm ở **độ sâu và bộ nhớ phụ**.

| Hình dạng | Chiều cao h | DFS đệ quy: stack | BFS: queue cực đại |
| --- | --- | --- | --- |
| Perfect | \(\log_2(n+1)-1\) | O(log n) | O(n) ở mức rộng nhất |
| Complete | \(\lfloor\log_2 n\rfloor\) | O(log n) | O(n) ở mức rộng nhất |
| Degenerate, n>1 | n−1 | O(n) | O(1) nếu chỉ có một nút mỗi mức |
| Full bất kỳ | Có thể tuyến tính theo n | O(h), có thể O(n) | Phụ thuộc độ rộng |

**BFS có thể cần O(n) queue** trên perfect/complete tree vì mức cuối có thể chứa gần một nửa tổng số nút. Ngược lại, cây degenerate có queue rất nhỏ nhưng DFS đệ quy sâu.

### 20.1. Duyệt toàn cây

Với cây hợp lệ, DFS và BFS đều thăm mỗi nút một lần, mỗi cạnh một lần:

\[
T(n)=O(n).
\]

Nếu giữ toàn bộ thứ tự duyệt trong một danh sách, kết quả cần thêm **O(n)** bộ nhớ. Nếu xử lý tại chỗ và không lưu kết quả, bộ nhớ phụ của DFS đệ quy là O(h), còn BFS là O(w).

### 20.2. Tìm kiếm theo giá trị

Trong một cây nhị phân **không có quy tắc sắp thứ tự**, tìm một giá trị bất kỳ có thể phải duyệt toàn bộ O(n) nút. Hình dạng perfect hoặc complete **không tự biến cây thành BST**.

Nếu cây là BST, chi phí tìm phụ thuộc chiều cao h:

- Cân bằng: O(log n).
- Suy biến: O(n).

Đừng nhầm bất biến hình dạng **complete** với bất biến giá trị **BST** hay **heap-order**; chúng giải quyết những bài toán khác nhau.

## 21. Kiểm thử ca biên và tính chất hình dạng

Khi cài đặt bộ phân loại, nên thử ít nhất các trường hợp sau:

| Trường hợp | Full | Complete | Perfect | Degenerate (không tầm thường) |
| --- | --- | --- | --- | --- |
| Cây rỗng | Không theo API bài này | Không theo API bài này | Không theo API bài này | Không |
| Một nút | Có | Có | Có | Không |
| Cây chỉ có gốc và một con trái | Không | Có | Không | Có |
| Gốc có hai lá | Có | Có | Có | Không |
| Full nhưng lấp sai phía trái | Có thể | Không | Không | Không |
| Complete với một con trái ở mức cuối | Không | Có | Không | Không nhất thiết |
| Full + complete nhưng lá nhiều độ sâu | Có | Có | Không | Không |
| Chuỗi một nhánh n>1 | Không | Không | Không | Có |

### 21.1. Kiểm tra kết quả trên các mẫu

~~~python
def shape_report(root):
    validate_binary_tree(root)
    return {
        "full": is_full(root),
        "complete": is_complete(root),
        "perfect": is_perfect(root),
        "degenerate": is_degenerate(root),
    }


assert shape_report(full_not_complete) == {
    "full": True,
    "complete": False,
    "perfect": False,
    "degenerate": False,
}

assert shape_report(complete_not_full) == {
    "full": False,
    "complete": True,
    "perfect": False,
    "degenerate": False,
}

assert shape_report(perfect) == {
    "full": True,
    "complete": True,
    "perfect": True,
    "degenerate": False,
}

assert shape_report(full_complete_not_perfect) == {
    "full": True,
    "complete": True,
    "perfect": False,
    "degenerate": False,
}

assert shape_report(degenerate) == {
    "full": False,
    "complete": False,
    "perfect": False,
    "degenerate": True,
}
~~~

### 21.2. Một cây có thể thuộc nhiều loại

Các nhãn phân loại không loại trừ nhau:

- Một cây perfect cũng là full và complete.
- Một cây một nút theo quy ước của bài là full, complete và perfect.
- Một cây 9 nút ở ví dụ trước là full và complete nhưng không perfect.
- Một cây complete có thể không full.

Vì vậy, API phân loại nên trả về **nhiều thuộc tính boolean**, không nên buộc một cây chỉ có đúng một nhãn loại trừ nhau.

### 21.3. Property test cho công thức số nút

Với một cây full hợp lệ, sau khi đếm I và L phải có:

\[
L=I+1,\qquad n=2I+1.
\]

Với complete, kiểm:

\[
I=\lfloor n/2\rfloor,\qquad L=\lceil n/2\rceil.
\]

Với perfect, kiểm:

\[
n=2^{h+1}-1,\qquad L=2^h.
\]

Các công thức này là **điều kiện cần** cho loại cây tương ứng, nhưng một vài con số đúng chưa tự chứng minh hình dạng đúng. Hãy kết hợp với kiểm tra cấu trúc hoặc chứng minh từ bất biến.

## 22. Mini project: bộ phân loại hình dạng cây nhị phân

**Bối cảnh:** Một thư viện học tập nhận cây nhị phân từ người dùng và muốn hiển thị các thuộc tính: full, complete, perfect, degenerate; số nút, số lá, số nút trong, chiều cao và cách lưu phù hợp.

### 22.1. Yêu cầu

Xây dựng hàm phân tích:

~~~text
analyze(root)
    -> valid
    -> node_count
    -> leaf_count
    -> internal_count
    -> height
    -> full
    -> complete
    -> perfect
    -> degenerate
    -> recommended_representation
~~~

### 22.2. Hợp đồng đầu vào

- Mỗi nút là BinaryNode hoặc None.
- Không có chu trình hoặc cùng một đối tượng nút ở hai vị trí.
- Gốc của cây không có parent (mô hình này không lưu trường parent).
- Giá trị value có thể trùng nhau; phân biệt nút bằng identity.
- Cây rỗng được báo valid nhưng các nhãn phân loại theo API bài học đều False, số nút bằng 0 và chiều cao bằng −1.

### 22.3. Các quy tắc phân loại

1. **Full:** không có nút chỉ một con.
2. **Complete:** level-order không có nút nào sau vị trí con rỗng đầu tiên.
3. **Perfect:** mọi nút trong có hai con và mọi lá cùng độ sâu.
4. **Degenerate:** cây không rỗng, có ít nhất một cạnh và mọi nút trong có đúng một con.
5. **Representation:** complete có thể dùng mảng; cây lệch hoặc nhiều lỗ nên dùng liên kết node.

### 22.4. Bộ ca đầu vào tối thiểu

| Tên ca | Cấu trúc | Kết quả cần đạt |
| --- | --- | --- |
| Empty | None | valid, n=0, height=-1 |
| Singleton | Chỉ có R | full, complete, perfect |
| Full-only | A có hai con; nhánh phải sâu hơn | full=True, complete=False |
| Complete-only | A,B,C,D,E,F với F là con trái của C | complete=True, full=False |
| Perfect | 7 nút, ba mức đầy | full=True, complete=True, perfect=True |
| Full + complete, not perfect | 9 nút theo ví dụ mục 7 | full=True, complete=True, perfect=False |
| Degenerate | 5 nút thành chuỗi | degenerate=True |
| Shared child | Một node được gắn ở hai vị trí | invalid |
| Cycle | Một node trỏ ngược về tổ tiên | invalid |

### 22.5. Đánh giá cách lưu

Với mỗi cây hợp lệ, hãy đề xuất:

- Mảng level-order nếu complete.
- Node với left/right nếu có nhiều vị trí rỗng hoặc chiều cao lớn.
- Một bảng ID → Node nếu cần tìm nút theo ID.

Giải thích chi phí bộ nhớ: mảng complete cần O(n) ô; cây liên kết cần O(n) nút và các tham chiếu; biểu diễn mảng cho cây suy biến có thể cần O(2^h) ô do khoảng trống.

### 22.6. Tiêu chí hoàn thành

Một lời giải đạt yêu cầu khi:

- Xác thực được chu trình và nút chia sẻ trước khi phân loại.
- Các hàm full/complete/perfect/degenerate cho kết quả đúng trên toàn bộ ca mẫu.
- Không nhầm full + complete với perfect.
- Công thức I,L,n,h được đối chiếu với kết quả đếm thực tế.
- Báo rõ quy ước cây rỗng và chiều cao đếm cạnh.
- Giải thích được lựa chọn mảng hay node theo hình dạng.

## 23. Bài tập tự luyện và gợi ý

### Bài 1 — Phân loại một cây

~~~text
        A
       / \
      B   C
     / \  /
    D  E F
~~~

Hãy xác định cây có full, complete, perfect hay degenerate không.

**Gợi ý:** Complete vì mức cuối D,E,F được lấp từ trái sang phải; không full vì C chỉ có một con; không perfect vì C là nút trong một con và các lá không cùng độ sâu; không degenerate vì A có hai con.

### Bài 2 — Full nhưng không complete

~~~text
        A
       / \
      B   C
         / \
        D   E
~~~

Vì sao cây full nhưng không complete?

**Gợi ý:** Mọi nút trong có hai con; nhưng mức cuối có D,E ở dưới C trong khi các vị trí dưới B còn trống, nên có khoảng trống trước nút.

### Bài 3 — Full và complete nhưng không perfect

~~~text
        A
       / \
      B   C
     / \ / \
    D  E F  G
   / \
  H   I
~~~

Hãy đếm n, I, L, chiều cao và phân loại.

**Gợi ý:** n=9, I=4 (A,B,C,D), L=5 (E,F,G,H,I), h=3. Cây full và complete, nhưng không perfect vì lá ở độ sâu 2 và 3.

### Bài 4 — Complete n = 6

Một complete tree có n=6. Hãy tính h, I, L. Nút cuối cùng có thể chỉ có con trái không?

**Gợi ý:** h=floor(log₂6)=2, I=3, L=3. Có; nút cuối cùng ở mức áp chót có thể có một con trái ở vị trí đầu tiên còn trống.

### Bài 5 — Perfect cao 4

Một perfect binary tree có chiều cao 4 cạnh. Hãy tính tổng số nút, số nút trong và số lá.

**Gợi ý:** n=2⁵−1=31, I=2⁴−1=15, L=2⁴=16.

### Bài 6 — Full có 20 lá?

Một cây full có L=20 lá. Tính I và n. n có chẵn hay lẻ?

**Gợi ý:** I=L−1=19, n=39; n luôn lẻ với cây full không rỗng.

### Bài 7 — Cây suy biến 12 nút

Một cây nhị phân suy biến không tầm thường có 12 nút. Hãy tính số lá, số nút trong và chiều cao.

**Gợi ý:** L=1, I=11, h=11 cạnh.

### Bài 8 — Perfect hay complete?

Một cây complete có các nút ở mức cuối chỉ lấp hai vị trí trái nhất, còn tất cả mức trước đầy. Cây có chắc chắn perfect không?

**Gợi ý:** Không. Nếu mức cuối chưa đầy thì còn lá ở mức áp chót, nên không phải perfect.

### Bài 9 — Full có cân bằng không?

Một cây có mọi nút trong đều có đúng hai con, nhưng một nhánh sâu 20 cạnh trong khi các nhánh khác kết thúc sớm. Cây có full không? Có thể kết luận nó cân bằng không?

**Gợi ý:** Có thể full; không thể kết luận cân bằng. Full chỉ kiểm số con, không ràng buộc các lá cùng độ sâu.

### Bài 10 — Công thức chỉ số mảng

Với cây complete được lưu 0-based, nút ở index 5 có con trái/phải tại đâu? Nếu n=10, những con nào tồn tại?

**Gợi ý:** left=11, right=12; cả hai đều không nhỏ hơn 10, nên nút 5 không có con trong mảng.

### Bài 11 — Mảng cho cây nghiêng phải

Một cây nghiêng phải có 8 nút. Chỉ số của nút cuối theo công thức 0-based là bao nhiêu? Mảng tối thiểu cần bao nhiêu ô?

**Gợi ý:** Độ sâu h=7; index cuối = 2⁸−2=254; cần 255 ô để lưu 8 nút.

### Bài 12 — Kiểm tra complete

Vì sao thuật toán BFS dùng cờ gap_seen có thể phát hiện cây không complete? Hãy giải thích bằng một cây có nút con phải nhưng thiếu con trái.

**Gợi ý:** Vị trí con trái rỗng tạo gap; nếu con phải hoặc một nút ở vị trí sau đó tồn tại, nó xuất hiện sau gap và vi phạm thứ tự lấp trái sang phải.

### Bài 13 — Phân biệt full với perfect

Một cây full có I=5. Tính n và L. Có thể biết chiều cao hoặc xác định cây perfect chỉ từ I không?

**Gợi ý:** n=11, L=6. Không đủ dữ liệu để biết chiều cao hoặc lá cùng độ sâu; cần hình dạng cụ thể.

### Bài 14 — Degenerate có thể complete không?

Một cây suy biến không tầm thường chỉ có con trái ở mọi nút trong. Nó có thể complete không?

**Gợi ý:** Có trong trường hợp biên n=2 nếu gốc có con trái. Với đường dài hơn 2 nút, dù mọi cạnh đều rẽ trái, mức áp chót không đầy đủ nên cây không complete. Ví dụ A-left-B-left-C có B là nút duy nhất ở mức 1, trong khi mức 1 phải có đủ hai vị trí trước khi bước sang mức cuối.

### Bài 15 — Chọn cấu trúc cho heap

Một ứng dụng cần liên tục thêm phần tử và lấy phần tử lớn nhất. Vì sao complete binary tree phù hợp với max-heap? Full hoặc perfect có bắt buộc không?

**Gợi ý:** Complete giới hạn chiều cao O(log n) và cho phép lưu mảng không lỗ; heap cần bất biến hình dạng complete và thứ tự max-heap. Không cần full hoặc perfect.

### Bài 16 — Phân biệt BST và heap

Một cây complete thỏa thứ tự max-heap. Có thể dùng binary search để tìm khóa tùy ý O(log n) không?

**Gợi ý:** Không. Heap chỉ bảo đảm cha không nhỏ hơn con, không bảo đảm mọi khóa trái nhỏ hơn và mọi khóa phải lớn hơn. Tìm khóa bất kỳ có thể O(n).

### Bài 17 — Kiểm tra full và complete độc lập

Vì sao không nên viết hàm phân loại complete bằng cách chỉ kiểm tra số nút lẻ hoặc công thức lá?

**Gợi ý:** Số lượng nút không chứng minh vị trí lấp từ trái sang phải. Phải xét cấu trúc theo BFS hoặc bất biến mảng.

### Bài 18 — Cây rỗng và một nút

Nêu quy ước API trong bài đối với cây rỗng và cây một nút. Vì sao phải công bố rõ?

**Gợi ý:** Cây rỗng được xem không thuộc các nhãn phân loại; một nút là full, complete, perfect nhưng không degenerate theo quy ước không tầm thường. Tài liệu khác có thể dùng quy ước khác.

### Bài 19 — Kiểm tra shared child

Một BinaryNode X được gắn vừa làm con trái vừa làm con phải của A. Tại sao cấu trúc không còn là cây nhị phân hợp lệ theo mô hình mỗi nút có một cha?

**Gợi ý:** X có hai đường/quan hệ cha từ gốc và được chia sẻ ở hai vị trí; phải sao chép nút hoặc chọn một liên kết duy nhất tùy nghiệp vụ.

### Bài 20 — Viết bộ phân loại

Triển khai shape_report cho cây bất kỳ, trả về bốn cờ full/complete/perfect/degenerate, rồi kiểm thử ít nhất 8 ca từ bảng ở mục 22.

**Gợi ý:** Validate trước; sau đó chạy các bộ kiểm tra độc lập. Không suy perfect chỉ từ full và complete.

## 24. Checklist và tổng kết

Khi đọc một đề bài về cây nhị phân, hãy hỏi:

1. **Full:** Mỗi nút có đúng 0 hoặc 2 con không?
2. **Complete:** Mọi mức trước mức cuối có đầy đủ không? Mức cuối có lấp liên tục từ trái sang phải không?
3. **Perfect:** Mọi nút trong có 2 con và mọi lá cùng độ sâu không?
4. **Degenerate:** Mọi nút trong có đúng một con, tạo thành một chuỗi không?
5. **Rỗng/đơn nút:** API đang dùng quy ước nào?
6. **Chiều cao:** Đếm cạnh hay số nút?
7. **Công thức:** Đã chọn đúng công thức theo loại cây chưa?
8. **Biểu diễn:** Mảng có được lợi từ complete hay sẽ chứa nhiều ô trống?
9. **Thuật toán:** DFS cần stack theo h; BFS cần queue theo w?
10. **Ứng dụng:** Có đang nói về hình dạng cây, BST-order hay heap-order?
11. **Xác thực:** Có chu trình hoặc nút được chia sẻ ở hai vị trí không?
12. **Kiểm thử:** Có ví dụ phản chứng full + complete nhưng không perfect không?

### Những điểm cần nhớ

- **Full:** mọi nút có 0 hoặc 2 con; \(L=I+1\), \(n=2I+1\).
- **Complete:** các mức trước mức cuối đầy; mức cuối lấp trái sang phải; \(h=\lfloor\log_2 n\rfloor\).
- **Perfect:** mọi nút trong có 2 con và mọi lá cùng độ sâu; \(n=2^{h+1}-1\), \(L=2^h\).
- **Degenerate:** mọi nút trong có đúng một con; với n>1, h=n−1.
- Perfect kéo theo full và complete, nhưng **full cộng complete không nhất thiết perfect**.
- Complete hỗ trợ lưu mảng gọn và là bất biến hình dạng của binary heap.
- Hình dạng cây quyết định chiều cao, từ đó ảnh hưởng bộ nhớ stack và chi phí thuật toán.

**Kết luận:** Bốn thuật ngữ mô tả **những bất biến hình dạng khác nhau**. Full kiểm soát số con của từng nút; complete kiểm soát thứ tự lấp các vị trí theo mức; perfect đòi mọi lá cùng độ sâu và mọi mức đầy; degenerate mô tả một đường đi dài với đúng một con tại mỗi nút trong. Phân biệt chính xác chúng giúp tính số nút/chiều cao, chọn biểu diễn mảng hay liên kết và hiểu vì sao binary heap cần complete còn BST cần kiểm soát chiều cao. Khi phân loại, hãy kiểm tra trực tiếp **số con, độ sâu lá và vị trí trống**, thay vì suy luận từ tên gọi hoặc hình vẽ có vẻ cân đối.



