# Cây có thứ tự và cây không có thứ tự

## 1. Một cây có cần phân biệt con thứ nhất với con thứ hai không?

Khi một cây đã có gốc, mỗi đỉnh ngoài gốc có một cha và mỗi đỉnh có một tập các con. Tuy nhiên, có những mô hình chỉ quan tâm đỉnh nào là con của đỉnh nào, còn những mô hình khác còn quan tâm thứ tự của các con.

Ví dụ, một nút biểu diễn phép trừ với hai con `x` và `y` thường phải phân biệt `x - y` với `y - x`. Trong khi đó, nếu một nút chỉ mô tả một nhóm các nhánh không có vị trí ưu tiên, đổi cách sắp các nhánh trên hình có thể không tạo cấu trúc mới.

Hai tình huống dẫn đến **cây có thứ tự** và **cây không có thứ tự**. Bài học thuộc chương **Cây**, tập trung vào thông tin nào được giữ trong cấu trúc, cách so sánh hai cây và tác động của lựa chọn đó lên phép đếm.

Đây là một ví dụ trong nền tảng toán học cho khoa học máy tính về việc định nghĩa đối tượng trước khi xây dựng hàm, chứng minh đẳng cấu hoặc lựa chọn cách biểu diễn dữ liệu.

## 2. Trước hết phải có gốc

Trong bài này, “có thứ tự” hay “không có thứ tự” được dùng cho **cây có gốc**.

Một cây có gốc gồm cây vô hướng \(T=(V,E)\) và một đỉnh được chọn là gốc \(r\). Nhờ đường đi duy nhất từ gốc đến mỗi đỉnh, ta xác định:

- Cha của đỉnh \(v\ne r\): đỉnh đứng ngay trước \(v\) trên đường từ gốc.
- Các con của \(v\): những đỉnh có cha là \(v\).
- Cây con gốc \(v\): gồm \(v\) và toàn bộ hậu duệ của nó.

Một cây vô hướng chưa chọn gốc không tự có quan hệ cha–con. Việc đặt một đỉnh trên cùng trong hình chỉ có ý nghĩa chọn gốc nếu mô hình công bố điều đó.

Trong cây có gốc, lá là đỉnh không có con. Theo quy ước này, cây một đỉnh có gốc cũng có một lá, là chính gốc.

## 3. Cây có thứ tự

Một **cây có gốc có thứ tự** là cây có gốc trong đó các con của mỗi đỉnh được sắp theo một thứ tự tuyến tính.

Nếu \(v\) có \(d\) con, ta có một danh sách:

\[
\boxed{children(v)=(v_1,v_2,\ldots,v_d).}
\]

Ta phân biệt con thứ nhất, con thứ hai và tiếp tục đến con thứ \(d\).

Ví dụ, gốc \(r\) có hai con \(a,b\):

\[
children(r)=(a,b)
\]

khác với:

\[
children(r)=(b,a)
\]

nếu các đỉnh được phân biệt hoặc các cây con tương ứng khác nhau về cấu trúc.

Thứ tự được chỉ định **ở từng đỉnh**, không chỉ ở gốc. Một cây có thể giữ nguyên danh sách con của gốc nhưng khác thứ tự con ở sâu bên dưới.

Thứ tự không nhất thiết dựa vào giá trị khóa. Nó có thể là thứ tự xuất hiện trong biểu thức, vị trí trong tài liệu hoặc một quy tắc do bài toán quy định.

## 4. Cây không có thứ tự

Một **cây có gốc không có thứ tự** chỉ xác định tập các con của mỗi đỉnh, không gán vị trí thứ nhất hay thứ hai cho chúng.

Ta viết:

\[
\boxed{children(v)=\{v_1,v_2,\ldots,v_d\}.}
\]

Đổi cách liệt kê hoặc cách vẽ các con không tạo cấu trúc mới nếu mọi quan hệ cha–con vẫn giữ nguyên.

Tuy nhiên, khi xét **hình dạng các cây con**, phải giữ số lần xuất hiện của mỗi dạng. Hai cây con cùng hình dạng vẫn là hai nhánh riêng. Vì vậy việc so sánh một nút không thứ tự thường sử dụng một **đa tập các dạng cây con**, không phải tập bỏ mọi phần tử trùng.

Ví dụ, gốc có hai con đều là lá khác với gốc chỉ có một con là lá. Dù hai nhánh có cùng dạng, số lượng nhánh vẫn quan trọng.

“Không có thứ tự” không có nghĩa các đỉnh mất nhãn, không có gốc hoặc có thể thay đổi quan hệ cha–con.

## 5. Nhãn, gốc và thứ tự là các thông tin khác nhau

Ba lựa chọn sau cần được xác định riêng:

| Thông tin | Câu hỏi cần trả lời |
|---|---|
| Gốc | Có một đỉnh nào được chỉ định làm điểm xuất phát của quan hệ cha–con không? |
| Nhãn | Tên, khóa hoặc loại của các đỉnh có phải được giữ khi so sánh không? |
| Thứ tự | Vị trí tương đối của các con cùng cha có phải được giữ không? |

Một cây không có thứ tự vẫn có thể có mọi đỉnh mang tên riêng. Ngược lại, một cây không nhãn vẫn có thể có thứ tự các nhánh và phải giữ thứ tự ấy khi so sánh hình dạng.

### Ví dụ với hai lá

Gốc \(r\) có hai con mang nhãn \(A,B\):

- Nếu giữ nhãn và giữ thứ tự, danh sách \((A,B)\) khác \((B,A)\).
- Nếu giữ nhãn nhưng bỏ thứ tự, cả hai danh sách biểu diễn cùng cây có tập con \(\{A,B\}\).
- Nếu bỏ cả nhãn, hai lá có cùng hình dạng. Đổi chỗ chúng không tạo một hình dạng cây có thứ tự mới, vì vị trí thứ nhất và thứ hai vẫn đều chứa một lá giống hệt về cấu trúc.

Điểm cuối rất quan trọng khi đếm các hình dạng không nhãn: không phải mọi phép hoán đổi trên hình đều tạo một đối tượng khác.

## 6. Một ví dụ mà thứ tự thực sự thay đổi hình dạng

Xét gốc \(r\) có hai cây con:

- Một cây con chỉ là một lá.
- Một cây con là chuỗi hai đỉnh.

Nếu có thứ tự, có hai hình dạng:

```text
Dạng 1:                     Dạng 2:
       r                           r
      / \                         / \
   lá    a                       a   lá
         |                       |
        lá                      lá
```

Trong dạng 1, con thứ nhất là lá, con thứ hai là chuỗi hai đỉnh. Trong dạng 2, hai vai trò đổi chỗ.

Nếu không có thứ tự, hai hình trên biểu diễn cùng một hình dạng cây có gốc. Tập các kiểu cây con của gốc vẫn gồm một lá và một chuỗi hai đỉnh.

Ngược lại, nếu hai cây con đều chỉ là lá, việc đảo chúng không tạo hai hình dạng có thứ tự khác nhau khi đã bỏ nhãn.

## 7. Đẳng cấu phải giữ những thông tin nào?

### Cây có gốc không thứ tự

Hai cây có gốc không thứ tự đẳng cấu nếu có một song ánh trên đỉnh:

- Đưa gốc này đến gốc kia.
- Bảo toàn quan hệ cha–con.
- Giữ các nhãn hoặc loại đỉnh nếu chúng là một phần của cấu trúc cần so sánh.

Các con của một đỉnh có thể được ghép với các con của đỉnh tương ứng theo một hoán vị phù hợp.

### Cây có gốc có thứ tự

Ngoài các điều kiện trên, phải giữ vị trí con. Nếu \(v_i\) là con thứ \(i\) của \(v\), thì ảnh của \(v_i\) phải là con thứ \(i\) của ảnh \(v\).

Không được ghép tùy ý con thứ nhất với con thứ ba chỉ vì hai cây con có cùng kích thước.

### Hệ quả

Một đẳng cấu có thứ tự luôn cho một đẳng cấu sau khi bỏ thứ tự. Nhưng hai cây đẳng cấu khi bỏ thứ tự chưa chắc đẳng cấu có thứ tự.

Hai dạng ở phần trước là một ví dụ: chúng giống nhau khi bỏ thứ tự, nhưng khác nhau khi giữ thứ tự của hai kiểu cây con.

## 8. Đổi thứ tự con giữ nguyên những đại lượng nào?

Nếu chỉ sắp lại các con và không thay đổi các cạnh hay gốc, các đại lượng sau giữ nguyên:

- Số đỉnh và số cạnh.
- Quan hệ cha–con dưới dạng không có vị trí.
- Độ sâu của từng đỉnh có nhãn.
- Chiều cao cây, tính theo số cạnh trên đường dài nhất từ gốc đến một lá.
- Số con của từng đỉnh và số lá.
- Đường đi vô hướng giữa các đỉnh.

Nhưng thứ tự duyệt có thể thay đổi.

Ví dụ, gốc \(r\) có con \(a,b\), còn \(b\) có một con \(c\):

- Với danh sách con \((a,b)\), duyệt trước cho \(r,a,b,c\).
- Với danh sách con \((b,a)\), duyệt trước cho \(r,b,c,a\).

Nếu đầu ra của chương trình phụ thuộc thứ tự duyệt, cần biết thứ tự ấy thuộc dữ liệu đầu vào hay chỉ là một lựa chọn triển khai.

## 9. Đếm các cách đặt thứ tự khi đỉnh đã có nhãn cố định

Cho một cây có gốc với các đỉnh mang nhãn phân biệt và quan hệ cha–con đã cố định. Nếu đỉnh \(v\) có \(c_v\) con, có \(c_v!\) cách sắp các con của nó.

Các lựa chọn ở những đỉnh khác nhau độc lập, nên tổng số cách bổ sung thứ tự là:

\[
\boxed{\prod_{v\in V}c_v!.}
\]

Dùng quy ước \(0!=1\): lá không tạo thêm lựa chọn sắp thứ tự.

### Ví dụ

Gốc \(r\) có ba con phân biệt \(A,B,C\); đỉnh \(A\) có hai con phân biệt \(D,E\); các đỉnh khác là lá. Số cách đặt thứ tự:

\[
3!\cdot2!=12.
\]

Công thức đúng vì các nhãn làm mọi đứa con của một đỉnh trở thành đối tượng phân biệt. Nó không tự là công thức đếm số hình dạng có thứ tự khi nhãn đã bị bỏ qua.

## 10. Khi đếm hình dạng không nhãn, phải xét đối xứng

Giả sử chỉ xét hình dạng. Một gốc có ba con đều là lá chỉ tạo một hình dạng có thứ tự: ba vị trí đều chứa một lá.

Nếu gốc có hai con là lá và một con là chuỗi hai đỉnh, có ba hình dạng có thứ tự: đặt chuỗi ở vị trí 1, 2 hoặc 3. Không phải \(3!=6\), vì hoán đổi hai cây con dạng lá không làm thay đổi hình dạng.

Ở một đỉnh có \(d\) cây con với các dạng đã cố định, nếu mỗi dạng xuất hiện \(m_1,\ldots,m_t\) lần, số cách sắp các dạng đó là:

\[
\frac{d!}{m_1!\cdots m_t!}.
\]

Đây là số sắp xếp một đa tập. Nếu các cây con còn có nhiều cách đặt thứ tự bên trong, phải tính cả những lựa chọn nội bộ ấy; không thể chỉ xử lý gốc rồi dừng.

### Ví dụ với bốn đỉnh

Chỉ xét cây có gốc không nhãn:

| Dạng không thứ tự | Số hình dạng có thứ tự tương ứng |
|---|---:|
| Chuỗi bốn đỉnh | 1 |
| Gốc có một con; con đó có hai lá | 1 |
| Gốc có một lá và một chuỗi hai đỉnh | 2 |
| Gốc có ba lá | 1 |
| Tổng | 5 |

Có bốn dạng không thứ tự và năm dạng có thứ tự. Sự khác nhau xuất hiện khi các cây con khác dạng có thể đổi vị trí.

Bảng này chỉ đếm **cây có gốc không nhãn**. Nếu giữ tên các đỉnh, số lượng sẽ khác.

## 11. Cây có thứ tự không tự là cây tìm kiếm

Từ “có thứ tự” trong bài nghĩa là các con có vị trí, không khẳng định giá trị khóa tăng dần hay thỏa một bất đẳng thức nào.

Một nút có danh sách con mang các khóa \((9,2,7)\) vẫn có thể là một nút hợp lệ của cây có thứ tự. Thứ tự của nó chính là 9 trước 2 trước 7.

Cây tìm kiếm cần thêm quy tắc về giá trị, chẳng hạn điều kiện giữa các khóa ở cây con trái, nút hiện tại và cây con phải. Đó là ràng buộc bổ sung, không xuất phát từ định nghĩa thứ tự các con.

Sắp con theo nhãn có thể là một cách chọn biểu diễn chuẩn cho một cây không thứ tự. Nhưng thao tác đó không chứng minh rằng mô hình ban đầu đã coi thứ tự nhãn là thông tin có ý nghĩa.

## 12. Cũng cần phân biệt với vị trí trái–phải của cây nhị phân

Trong một cây có thứ tự tổng quát, một nút có đúng một con chỉ có danh sách một phần tử. Không có hai lựa chọn “vị trí thứ nhất” hay “vị trí thứ hai” trong danh sách dài 1.

Trong mô hình cây nhị phân với hai ô con trái và con phải được phân biệt, một nút có thể:

- Chỉ có con trái.
- Chỉ có con phải.

Hai trường hợp có thể là hai cấu trúc khác nhau. Vì thế “cây có thứ tự, mỗi nút có tối đa hai con” chưa tự ghi lại thông tin ô trái hay ô phải bị trống.

Nếu cần bảo toàn ô trống, mô hình phải nêu rõ các vị trí con hoặc dùng giá trị rỗng tương ứng. Không nên dùng chung một công thức đếm cho các lớp cây khi thông tin vị trí khác nhau.

## 13. Mã hóa đệ quy hình dạng cây có thứ tự

Một cách biểu diễn hình dạng không nhãn là dùng cặp ngoặc cho mỗi đỉnh:

```text
code(v):
    result = "("
    for each child u of v, in the specified order:
        append code(u) to result
    append ")" to result
    return result
```

Lá có mã `()`. Một nút có một con là lá có mã `(())`. Một nút có hai con đều là lá có mã `(()())`.

Vì các mã con được ghép theo thứ tự, đảo hai cây con khác mã sẽ thay đổi mã của nút cha.

Với ví dụ một lá và một chuỗi hai đỉnh:

- Lá trước, chuỗi sau: `(()(()))`.
- Chuỗi trước, lá sau: `((())())`.

Mỗi đỉnh tạo một cặp ngoặc, nên cây \(n\) đỉnh có mã dài \(2n\) ký tự trong cách mã hóa này.

Cách mã chỉ mô tả hình dạng có gốc không nhãn. Nếu nhãn cũng quan trọng, cần mã hóa thêm nhãn theo một quy ước không gây nhập nhằng.

## 14. Mã hóa chuẩn cho cây không có thứ tự

Với cây không thứ tự, không thể dùng thứ tự ngẫu nhiên của các con trong bộ nhớ để tạo mã so sánh, vì hai biểu diễn của cùng cây có thể liệt kê con khác nhau.

Ta có thể chuẩn hóa đệ quy:

```text
canonicalCode(v):
    childCodes = list of canonicalCode(u) for every child u
    sort childCodes using one fixed comparison rule
    return "(" + concatenation of childCodes + ")"
```

Danh sách vẫn giữ các mã trùng nhau. Không được chuyển thành tập làm mất số lượng nhánh.

Sau khi mọi mã cây con đã được chuẩn hóa, việc sắp xếp loại bỏ ảnh hưởng của thứ tự liệt kê con. Hai cây có gốc không nhãn có cùng mã chuẩn khi và chỉ khi chúng đẳng cấu theo nghĩa không có thứ tự.

Có thể giải thích bằng quy nạp:

- Hai lá cùng có mã `()`.
- Hai nút tương ứng có cùng mã khi danh sách mã cây con đã sắp giống nhau, tức cùng đa tập các dạng cây con với đúng số lần xuất hiện.
- Ghép các đẳng cấu của những cây con tương ứng rồi ghép hai gốc tạo đẳng cấu của toàn cây.

Mã chuẩn này là công cụ minh họa rõ ràng. Nếu cần xử lý cây lớn, cách ghép chuỗi, sắp xếp và độ sâu đệ quy đều ảnh hưởng đến chi phí; không nên mặc định việc xây mã bằng chuỗi có thời gian tuyến tính.

## 15. Ứng dụng và cách chọn mô hình

### Cây biểu thức

Với phép trừ, phép chia hoặc lời gọi hàm có tham số theo vị trí, thứ tự con ảnh hưởng trực tiếp ý nghĩa. Chẳng hạn, `5 - 2` và `2 - 5` có kết quả khác nhau.

Ngay cả khi phép toán cụ thể có tính giao hoán, việc coi hai cây biểu thức là giống nhau sau khi đổi toán hạng là một quy tắc tương đương bổ sung. Cấu trúc cú pháp có thứ tự không tự bỏ qua thứ tự chỉ vì phép toán có tính chất đại số đó.

### Phân cấp các mục không có vị trí ưu tiên

Trong một mô hình nhóm các mục, nếu quan hệ cha–con quan trọng nhưng thứ tự hiển thị anh em không ảnh hưởng ý nghĩa, có thể dùng cây không có thứ tự. Tên các mục vẫn có thể là nhãn quan trọng.

### Biểu diễn trong chương trình

Cả hai loại cây đều có thể được lưu bằng mảng hoặc danh sách con. Việc có một danh sách trong bộ nhớ không tự quyết định rằng thứ tự là một phần của dữ liệu có ý nghĩa.

Khi so sánh hai cây:

- Nếu thứ tự quan trọng, so sánh lần lượt cây con ở cùng vị trí.
- Nếu thứ tự không quan trọng, so sánh các cây con theo một phép ghép phù hợp, thường thông qua đa tập mã chuẩn hoặc một biểu diễn tương đương.

## 16. Những nhầm lẫn thường gặp

| Nhầm lẫn | Phân biệt đúng |
|---|---|
| Không thứ tự nghĩa là không có gốc | Gốc và thứ tự là hai thông tin độc lập |
| Không thứ tự nghĩa là không nhãn | Nhãn vẫn có thể phải được giữ nguyên |
| Đổi vị trí vẽ luôn tạo cây có thứ tự mới | Chỉ thứ tự con thuộc mô hình mới có ý nghĩa; đổi chỗ cây con giống hệt có thể giữ nguyên hình dạng |
| Có thứ tự nghĩa là khóa đã sắp tăng dần | Thứ tự vị trí khác ràng buộc tìm kiếm theo giá trị |
| Đếm mọi hình dạng bằng tích các giai thừa số con | Công thức đó dành cho các đỉnh đã có nhãn phân biệt cố định |
| Bỏ thứ tự bằng cách bỏ các cây con trùng dạng | Phải giữ số lần xuất hiện; dùng đa tập |
| Mọi cây đều phẳng nên mọi cây đều có thứ tự | Khả năng vẽ không giao cắt không tự chỉ định thứ tự các con |

## 17. Bài tập tự kiểm tra

### Bài 1 — Phân biệt nhãn với thứ tự

Gốc có ba con mang nhãn \(A,B,C\), không có thứ tự. Đổi cách ghi từ \(\{A,B,C\}\) thành \(\{C,A,B\}\) có tạo cây mới không?

**Lời giải.** Không. Tập con và quan hệ cha–con không đổi. Các nhãn vẫn được giữ; chỉ thứ tự liệt kê không có ý nghĩa.

### Bài 2 — Đếm thứ tự với nhãn cố định

Gốc có bốn con phân biệt. Một trong các con có ba con phân biệt; mọi đỉnh còn lại là lá. Có bao nhiêu cách đặt thứ tự con tại mọi đỉnh?

**Lời giải.** Các lựa chọn độc lập, nên có:

\[
4!\cdot3!=144.
\]

### Bài 3 — Đếm khi có cây con trùng dạng

Chỉ xét hình dạng không nhãn. Gốc có ba con: hai lá và một chuỗi hai đỉnh. Có bao nhiêu thứ tự khác nhau của các dạng cây con ở gốc?

**Lời giải.** Có \(3!/2!=3\) cách, tương ứng ba vị trí đặt chuỗi. Đổi hai lá không tạo hình dạng mới.

### Bài 4 — Mã chuẩn

Vì sao khi chuẩn hóa cây không thứ tự phải sắp các mã cây con nhưng vẫn giữ các mã trùng?

**Lời giải.** Sắp mã loại bỏ ảnh hưởng của thứ tự liệt kê. Giữ mã trùng bảo toàn số lượng cây con từng dạng. Nếu bỏ trùng, gốc có hai lá sẽ bị nhầm với gốc có một lá.

### Bài 5 — Ô con trái và phải

Một nút nhị phân chỉ có con trái và một nút khác chỉ có con phải có nhất thiết là cùng một cấu trúc không?

**Lời giải.** Không, nếu mô hình phân biệt ô trái và ô phải. Một danh sách có thứ tự chỉ chứa một con không đủ ghi lại ô trống nằm ở phía nào; cần giữ thông tin vị trí nhị phân riêng.

Thứ tự là một phần của định nghĩa đối tượng khi vị trí các con cần được bảo toàn. Xác định rõ gốc, nhãn và thứ tự trước khi so sánh hay đếm cây giúp tránh gộp những cấu trúc khác nhau hoặc đếm nhiều lần những cấu trúc vốn được xem là giống nhau.