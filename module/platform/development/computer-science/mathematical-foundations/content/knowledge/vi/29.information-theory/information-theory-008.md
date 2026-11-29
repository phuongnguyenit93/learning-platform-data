# Mã tiền tố và bất đẳng thức Kraft

Nếu mọi ký hiệu đều được biểu diễn bằng cùng số bit, ta biết ngay ranh giới giữa các từ mã. Khi dùng từ mã ngắn cho ký hiệu thường gặp và từ mã dài cho ký hiệu hiếm, độ dài thông điệp trung bình có thể giảm. Nhưng lúc này phải giải quyết một vấn đề: **bộ giải mã biết một từ mã đã kết thúc ở đâu mà không cần thêm dấu phân cách?**

Mã tiền tố giải quyết vấn đề bằng cấu trúc của các từ mã. Bất đẳng thức Kraft trả lời một câu hỏi liên quan: với những độ dài đã cho, có tồn tại một mã tiền tố hay không? Liên hệ giữa mã, cây và bất đẳng thức cho phép chứng minh tính giải mã đúng đắn trước khi xét mức hiệu quả nén.

## 1. Từ ký hiệu nguồn đến chuỗi bit

Cho bảng ký hiệu nguồn hữu hạn:

\[
\mathcal A=\{a_1,\ldots,a_m\}.
\]

Một mã nhị phân gán cho mỗi ký hiệu một chuỗi bit hữu hạn:

\[
C:\mathcal A\longrightarrow\{0,1\}^*.
\]

Chuỗi \(C(a_i)\) được gọi là từ mã; độ dài của nó là \(\ell_i\). Trong bài, các từ mã không rỗng, nên \(\ell_i\) là số nguyên dương.

Mã hóa một chuỗi ký hiệu bằng cách nối các từ mã theo thứ tự. Ví dụ:

| Ký hiệu | Từ mã | Độ dài |
|---|---|---:|
| A | `0` | 1 |
| B | `10` | 2 |
| C | `110` | 3 |
| D | `111` | 3 |

Thông điệp `ABCAD` trở thành:

```text
0 | 10 | 110 | 0 | 111
```

Khi bỏ các vạch chỉ dẫn, chuỗi truyền đi là:

```text
0101100111
```

Các vạch không phải bit thật của mã. Câu hỏi là liệu chỉ từ chuỗi bit và bảng mã, người nhận có khôi phục đúng các ranh giới hay không.

## 2. Phân biệt ba tính chất giải mã

### 2.1. Từ mã khác nhau cho từng ký hiệu

Nếu hai ký hiệu có cùng từ mã, ngay một từ mã riêng lẻ đã không phân biệt được chúng. Vì vậy điều kiện tối thiểu là C một-một.

Nhưng các từ mã đôi một khác nhau chưa đủ bảo đảm giải mã một chuỗi ký hiệu duy nhất.

Ví dụ:

\[
C(A)=0,\qquad C(B)=01,\qquad C(C)=10.
\]

Chuỗi bit `010` có hai cách phân tích:

```text
0 | 10  -> A, C
01 | 0  -> B, A
```

Mỗi ký hiệu có mã riêng nhưng phép nối vẫn tạo nhập nhằng.

### 2.2. Mã giải được duy nhất

Một mã giải được duy nhất nếu không có hai chuỗi ký hiệu nguồn hữu hạn khác nhau tạo thành cùng một chuỗi bit sau phép nối.

Tính chất này nói về toàn bộ thông điệp, không chỉ từng từ mã riêng lẻ. Nó bảo đảm một chuỗi bit hợp lệ có nhiều nhất một cách khôi phục thành chuỗi ký hiệu.

### 2.3. Mã tiền tố

Một từ u là tiền tố của v nếu tồn tại chuỗi w sao cho \(v=uw\). Ví dụ `10` là tiền tố của `1011`.

Một **mã tiền tố** là mã trong đó không từ mã nào là tiền tố của một từ mã khác. Với bảng ví dụ đầu bài:

- Không từ nào khác bắt đầu bằng `0`.
- Không từ nào khác bắt đầu bằng `10`.
- `110` và `111` có cùng độ dài, khác nhau nên không là tiền tố của nhau.

Do đó đây là mã tiền tố.

Mã tiền tố cho phép nhận ra từ mã ngay khi đọc hết nó mà không cần xem các bit tiếp theo. Vì vậy nó còn được gọi là mã giải mã tức thời. “Tức thời” ở đây nói về việc không phải chờ thêm bit để phân biệt ranh giới, không nói mọi thao tác tính toán đều tốn thời gian bằng 0.

## 3. Vì sao mã tiền tố giải được duy nhất?

Bắt đầu tại đầu chuỗi bit, đọc dần đến khi gặp một từ mã. Vì không từ mã nào là tiền tố của từ khác, từ mã vừa gặp không thể là phần đầu chưa hoàn chỉnh của một từ mã dài hơn. Ta có thể xuất ký hiệu và bắt đầu lại ở bit tiếp theo.

Có thể chứng minh tính duy nhất bằng cách xét hai cách phân tích giả sử cùng tạo một chuỗi bit:

1. Hai từ mã đầu tiên đều là tiền tố của cùng chuỗi bit.
2. Nếu chúng có độ dài khác nhau, từ ngắn phải là tiền tố của từ dài, trái với tính chất mã.
3. Vì vậy chúng có cùng độ dài và phải bằng nhau.
4. Do các ký hiệu có từ mã khác nhau, hai ký hiệu đầu tiên giống nhau.
5. Bỏ phần chung rồi lặp lại cho phần còn lại.

Hai chuỗi ký hiệu phải giống nhau hoàn toàn. Đây cũng là một lập luận quy nạp theo số ký hiệu đã giải mã.

### 3.1. Chiều ngược lại không bắt buộc đúng

Mã:

\[
C(A)=0,\qquad C(B)=01
\]

không tiền tố vì `0` là tiền tố của `01`, nhưng vẫn giải được duy nhất đối với các thông điệp hữu hạn hợp lệ. Mọi bit 1 phải ghép với bit 0 đứng ngay trước nó để tạo B; các bit 0 còn lại tạo A. Vì từ mã không bắt đầu bằng 1, cách ghép đó không thể được thay bằng một phân tích khác.

Tuy nhiên, vừa đọc bit `0` chưa biết đó là A hoàn chỉnh hay phần đầu của B. Cần thêm bit hoặc biết thông điệp đã kết thúc.

Do đó:

\[
\boxed{\text{mã tiền tố}\Longrightarrow\text{giải được duy nhất},}
\]

nhưng không phải mọi mã giải được duy nhất đều tiền tố.

## 4. Biểu diễn mã bằng cây nhị phân

Một cây mã nhị phân có:

- Gốc biểu diễn chuỗi rỗng.
- Cạnh trái hoặc cạnh mang nhãn 0.
- Cạnh phải hoặc cạnh mang nhãn 1.
- Đường từ gốc đến một nút biểu diễn chuỗi nhãn cạnh đã đi qua.

Trong mã tiền tố, chỉ gắn ký hiệu vào các lá. Nếu một nút mang ký hiệu còn có hậu duệ mang ký hiệu, từ mã của nó là tiền tố của từ mã hậu duệ, trái điều kiện.

Bảng mã đầu bài có cây:

```mermaid
flowchart TD
    R["Gốc"] -->|0| A["A: 0"]
    R -->|1| N1["1"]
    N1 -->|0| B["B: 10"]
    N1 -->|1| N11["11"]
    N11 -->|0| C["C: 110"]
    N11 -->|1| D["D: 111"]
```

Độ dài từ mã bằng độ sâu của lá. Từ mã ngắn chiếm một nhánh lớn gần gốc; mọi chuỗi dài hơn bắt đầu bằng từ đó không còn được dùng làm từ mã khác.

Đây là cơ sở của bất đẳng thức Kraft: các từ mã tiền tố cùng chia sẻ một lượng không gian nhánh hữu hạn.

## 5. Bất đẳng thức Kraft cho mã nhị phân

Với một mã tiền tố nhị phân hữu hạn có các độ dài \(\ell_1,\ldots,\ell_m\):

\[
\boxed{\sum_{i=1}^{m}2^{-\ell_i}\le1.}
\]

Tổng bên trái được gọi là tổng Kraft. Một từ mã dài \(\ell\) chiếm phần \(2^{-\ell}\) không gian các chuỗi bit dài hơn bắt đầu bằng nó.

### 5.1. Chứng minh tính cần thiết bằng đếm lá

Đặt:

\[
L=\max_i\ell_i.
\]

Cây nhị phân đầy đủ ở độ sâu L có \(2^L\) nút. Một từ mã dài \(\ell_i\) có:

\[
2^{L-\ell_i}
\]

chuỗi độ dài L mở rộng từ nó.

Các nhóm mở rộng của hai từ mã khác nhau không giao nhau. Nếu có một chuỗi bắt đầu bằng cả hai từ mã, từ ngắn hơn phải là tiền tố của từ dài hơn, trái giả thiết.

Do đó:

\[
\sum_i2^{L-\ell_i}\le2^L.
\]

Chia cho \(2^L\) thu được:

\[
\sum_i2^{-\ell_i}\le1.
\]

Chứng minh chỉ dùng phép đếm hữu hạn trên cây, không cần giả định về xác suất xuất hiện của các ký hiệu nguồn.

### 5.2. Ví dụ kiểm tra độ dài

| Bộ độ dài | Tổng Kraft | Kết luận về khả năng tồn tại mã tiền tố |
|---|---:|---|
| \(1,2,3,3\) | \(1/2+1/4+1/8+1/8=1\) | Có thể tồn tại |
| \(1,2,2\) | \(1\) | Có thể tồn tại |
| \(2,2,3,3\) | \(3/4\) | Có thể tồn tại, còn chỗ |
| \(1,1,2\) | \(5/4\) | Không thể tồn tại |
| \(2,2,2,2,2\) | \(5/4\) | Không thể tồn tại |

Hai từ dài 1 là `0` và `1`; chúng đã chiếm hết mọi nhánh. Không thể thêm một từ dài 2 mà không bắt đầu bằng một trong hai từ ấy. Đó là cách nhìn trực tiếp cho bộ \(1,1,2\).

## 6. Chiều đủ: tổng Kraft hợp lệ cho phép xây mã

Một kết quả quan trọng là chiều ngược của điều kiện tồn tại:

> Với các số nguyên dương \(\ell_1,\ldots,\ell_m\), tồn tại một mã tiền tố nhị phân có đúng các độ dài đó khi và chỉ khi tổng Kraft không vượt 1.

Ta đã chứng minh chiều cần. Để chứng minh chiều đủ, sắp xếp:

\[
\ell_1\le\ell_2\le\cdots\le\ell_m.
\]

Xây từ mã theo thứ tự độ dài tăng dần. Giả sử đã chọn các từ trước i. Ở độ sâu \(\ell_i\):

- Có \(2^{\ell_i}\) nút có thể dùng.
- Từ mã trước đó dài \(\ell_j\) chặn \(2^{\ell_i-\ell_j}\) nút hậu duệ.
- Các vùng bị chặn không giao nhau vì các từ trước đã tạo thành mã tiền tố.

Số nút chưa bị chặn là:

\[
2^{\ell_i}-\sum_{j<i}2^{\ell_i-\ell_j}.
\]

Do:

\[
\sum_{j<i}2^{-\ell_j}+2^{-\ell_i}
\le\sum_{j=1}^{m}2^{-\ell_j}\le1,
\]

nhân với \(2^{\ell_i}\) cho số nút còn trống ít nhất bằng 1. Chọn một nút trống làm từ mã thứ i.

Từ mới không mở rộng một từ đã chọn. Vì độ dài của nó không ngắn hơn các từ trước, nó cũng không thể là tiền tố thực sự của một từ trước. Bước xây tiếp tục giữ được tính chất tiền tố.

Lặp đến i bằng m hoàn tất chứng minh tồn tại. Đây là một chứng minh mang tính xây dựng, không chỉ kiểm tra một cận số học.

## 7. Điều kiện về độ dài khác việc kiểm tra từ mã cụ thể

Kraft nói rằng **có thể tìm được** một mã tiền tố với những độ dài đã cho. Nó không nói mọi cách chọn từ mã có các độ dài đó đều tiền tố.

Ví dụ, bộ độ dài \(1,2,2\) có tổng Kraft bằng 1. Cách chọn:

```text
0, 10, 11
```

là tiền tố. Nhưng cách chọn:

```text
0, 00, 01
```

không tiền tố vì `0` là tiền tố của cả hai từ còn lại. Hơn nữa, chuỗi `00` có thể là hai lần ký hiệu mã `0` hoặc một lần ký hiệu mã `00`, nên cách chọn thứ hai không giải được duy nhất.

Vì vậy có hai câu hỏi riêng:

| Đầu vào | Câu hỏi | Công cụ |
|---|---|---|
| Chỉ các độ dài | Có tồn tại mã tiền tố không? | Bất đẳng thức Kraft và chiều đủ |
| Danh sách từ mã cụ thể | Danh sách này có tiền tố không? | Kiểm tra quan hệ tiền tố hoặc cây mã |

Một danh sách vi phạm tính tiền tố không thể được sửa chỉ bằng cách khẳng định tổng độ dài đã thỏa Kraft. Cần thay các chuỗi mã được gán hoặc dùng một thiết kế khác.

## 8. Tổng Kraft bằng 1 và nhỏ hơn 1

Trong một mã tiền tố hữu hạn, tổng bằng 1 nghĩa là toàn bộ không gian nhánh đã được phủ ở một độ sâu đủ lớn. Không thể thêm một từ mã mới mà vẫn giữ nguyên mọi từ cũ và tính tiền tố.

Tổng nhỏ hơn 1 nghĩa là còn nhánh chưa dùng. Có thể chọn một từ mã ở phần trống để thêm một ký hiệu mới nếu có nhu cầu.

Ví dụ:

```text
00, 01, 100, 101
```

có độ dài \(2,2,3,3\) và tổng Kraft bằng \(3/4\). Toàn bộ nhánh bắt đầu bằng `11` chưa dùng; có thể thêm `11` để tổng thành 1.

Không cần tổng phải bằng 1 để mã hợp lệ. Một mã còn nhánh trống vẫn có thể giải mã đúng và có thể phù hợp khi muốn chừa một số chuỗi làm dấu báo đặc biệt hoặc mở rộng bảng.

Ngược lại, tổng bằng 1 không chứng minh mã tối ưu theo độ dài trung bình. Kraft không dùng xác suất nguồn và không quyết định ký hiệu nào nên được gán từ ngắn.

## 9. Xây một mã theo thứ tự độ dài

Một cách xây có quy tắc là sắp xếp các ký hiệu theo độ dài tăng dần, rồi gán các chuỗi nhị phân nhỏ nhất còn phù hợp theo thứ tự đó. Với một thứ tự cố định giữa các ký hiệu có cùng độ dài, ta thu một dạng mã thường gọi là mã chuẩn tắc.

Có thể dùng bộ đếm nguyên c:

```text
sắp xếp các ký hiệu theo độ dài tăng dần
kiểm tra mọi độ dài là số nguyên dương

c = 0
previousLength = độ dài đầu tiên

với mỗi ký hiệu theo thứ tự:
    nếu đây không phải ký hiệu đầu tiên:
        c = (c + 1) * 2^(length - previousLength)

    nếu c >= 2^length:
        báo bộ độ dài không hợp lệ

    gán biểu diễn nhị phân của c, thêm 0 đầu cho đủ length bit
    previousLength = length
```

Với độ dài \(1,2,3,3\):

| Bước | Độ dài | Giá trị nguyên c | Từ mã |
|---|---:|---:|---|
| 1 | 1 | 0 | `0` |
| 2 | 2 | 2 | `10` |
| 3 | 3 | 6 | `110` |
| 4 | 3 | 7 | `111` |

Phép nhân lũy thừa 2 tương ứng dịch trái khi tăng độ dài. Các từ mới tiếp tục sau vùng đã bị các từ trước chiếm.

Mã giả diễn tả phép tính toán học trên số nguyên. Khi triển khai với độ dài lớn, cần loại số đủ rộng hoặc một cách biểu diễn thích hợp; tràn số không phải bằng chứng bộ độ dài vi phạm Kraft.

Với bảng hữu hạn, cũng có thể kiểm tra Kraft bằng phép so sánh số nguyên:

\[
\sum_i2^{L-\ell_i}\le2^L.
\]

Cách này tránh làm tròn các số thập phân trong tổng Kraft, nhưng vẫn cần xử lý kích thước số nguyên. Không cần thật sự dựng toàn bộ \(2^L\) lá để sử dụng chứng minh đếm.

## 10. Giải mã bằng cây và bất biến đúng đắn

Bộ giải mã duy trì một nút hiện tại, ban đầu là gốc:

```text
node = gốc

với mỗi bit b của thông điệp:
    nếu không có cạnh b từ node:
        báo chuỗi bit không hợp lệ

    node = nút theo cạnh b

    nếu node là lá mang ký hiệu:
        xuất ký hiệu đó
        node = gốc

khi hết thông điệp:
    nếu node khác gốc:
        báo thông điệp kết thúc giữa một từ mã
```

Bất biến là: sau khi xuất các ký hiệu đã hoàn tất, đường từ gốc tới nút hiện tại chính là phần bit đã đọc của từ mã kế tiếp.

- Đi thêm một cạnh cập nhật đúng phần bit đang tích lũy.
- Gặp lá cho một từ mã hoàn chỉnh; không có từ mã dài hơn mở rộng nó.
- Xuất ký hiệu và quay về gốc bắt đầu từ mã kế tiếp.

Với thông điệp `0101100111`, quá trình nhận lần lượt `0`, `10`, `110`, `0`, `111` và khôi phục `ABCAD`.

Nếu số bit đầu vào là B và các bước đi trên cây tốn thời gian hằng, giải mã mất \(O(B)\) thời gian. Kích thước cây được tạo từ các tiền tố khác nhau của từ mã và không vượt \(1+\sum_i\ell_i\) nút khi xây trực tiếp từ bảng hữu hạn.

### 10.1. Ranh giới thông điệp vẫn cần được xác định

Tính tiền tố cho biết ranh giới giữa các từ mã, không tự cho biết khi nào thông điệp đã kết thúc. Nếu một tệp được đệm thêm các bit 0 cho đủ byte, các bit đệm có thể bị đọc thành ký hiệu thật, chẳng hạn A có mã `0`.

Cần một cách xác định độ dài phần bit hữu ích, số ký hiệu hoặc một ký hiệu kết thúc nằm trong thiết kế. Mã tiền tố không tự thay thế thông tin đóng khung của toàn thông điệp.

Nó cũng không tự phát hiện hoặc sửa mọi bit lỗi. Một bit bị thay đổi có thể biến thành những từ mã khác vẫn hợp lệ; giải mã đúng trên đầu vào hợp lệ là yêu cầu khác với bảo vệ khỏi lỗi truyền.

## 11. Tổng quát sang bảng mã D nhánh

Nếu bảng chữ cái mã có D ký tự, với \(D\ge2\), mỗi nút của cây có nhiều nhất D nhánh. Bất đẳng thức Kraft trở thành:

\[
\boxed{\sum_iD^{-\ell_i}\le1.}
\]

Với bộ độ dài nguyên dương hữu hạn, điều kiện vẫn vừa cần vừa đủ để tồn tại một mã tiền tố D nhánh.

Chứng minh đếm thay \(2^L\) bằng \(D^L\). Một từ dài \(\ell_i\) có \(D^{L-\ell_i}\) mở rộng ở độ sâu L; các tập mở rộng rời nhau vì tính tiền tố. Chứng minh xây dựng theo độ dài tăng dần cũng áp dụng tương tự.

Độ dài lúc này đo bằng số ký tự của bảng mã, không nhất thiết bằng bit. Một ký tự mã từ bảng D phần tử có quy mô thông tin tương ứng \(\log_2D\) bit khi xét các khả năng đồng đều. Cần nêu rõ bảng chữ cái mã trước khi đọc độ dài.

Trong phạm vi rộng hơn, các độ dài của mã giải được duy nhất cũng phải thỏa cùng bất đẳng thức; kết quả này thường được gọi là bất đẳng thức Kraft–McMillan. Chứng minh bằng các tập lá ở trên trực tiếp dành cho mã tiền tố, còn tính cần thiết cho mọi mã giải được duy nhất cần một lập luận bổ sung.

Sự phân biệt đó không thay đổi cách dùng ở bài: một bộ độ dài thỏa Kraft luôn có thể được thực hiện bằng mã tiền tố, ngay cả khi một bảng mã cụ thể ban đầu không tiền tố.

## 12. Liên hệ xác suất nguồn và entropy

Nếu ký hiệu \(a_i\) xuất hiện với xác suất \(p_i\), độ dài mã trung bình là:

\[
\overline L=\sum_ip_i\ell_i.
\]

Kraft giới hạn những bộ độ dài được phép. Phân phối nguồn xác định bộ độ dài nào có lợi về trung bình.

Với ví dụ:

\[
(p_A,p_B,p_C,p_D)=\left(\frac12,\frac14,\frac18,\frac18\right),
\]

bảng `0`, `10`, `110`, `111` cho:

\[
\overline L=\frac12\cdot1+\frac14\cdot2
+\frac18\cdot3+\frac18\cdot3=1.75\text{ bit/ký hiệu}.
\]

Nếu vẫn dùng cùng bốn từ mã nhưng gán A dài 3, B dài 3, C dài 1, D dài 2, tổng Kraft vẫn bằng 1, nhưng:

\[
\overline L=\frac12\cdot3+\frac14\cdot3
+\frac18\cdot1+\frac18\cdot2=2.625.
\]

Tính hợp lệ không đồng nghĩa tính tối ưu. Gán từ ngắn cho ký hiệu thường gặp là điều mà xác suất nguồn bổ sung vào bài toán cây mã.

### 12.1. Cận dưới entropy từ Kraft

Giả sử các \(p_i>0\), \(\sum_ip_i=1\), và đặt:

\[
K=\sum_i2^{-\ell_i}\le1,
\qquad q_i=\frac{2^{-\ell_i}}K.
\]

K dương và các \(q_i\) tạo một phân phối. Từ \(-\log_2q_i=\ell_i+\log_2K\), entropy chéo cho:

\[
\overline L=H(P)+D_{\mathrm{KL}}(P\Vert Q)-\log_2K.
\]

Vì KL không âm và \(-\log_2K\ge0\):

\[
\boxed{\overline L\ge H(P).}
\]

Trong ví dụ phân phối lũy thừa của 2, độ dài đúng bằng \(-\log_2p_i\), tổng Kraft bằng 1 và \(\overline L=H(P)=1.75\) bit.

Ngược lại, chọn:

\[
\ell_i=\left\lceil-\log_2p_i\right\rceil
\]

cho nguồn có ít nhất hai ký hiệu xác suất dương thì các độ dài là nguyên dương và:

\[
\sum_i2^{-\ell_i}\le\sum_ip_i=1.
\]

Chiều đủ của Kraft bảo đảm có mã tiền tố với các độ dài ấy. Do mỗi lần làm tròn tăng ít hơn 1:

\[
\boxed{H(P)\le\overline L<H(P)+1.}
\]

Đây là một liên hệ giữa bất định xác suất và độ dài biểu diễn. Nó nói về trung bình; không bắt buộc mỗi từ mã đều bằng một số bit không nguyên của tự thông tin.

## 13. Những giới hạn cần nêu trong mô hình

Bài dùng bảng nguồn hữu hạn, bảng mã cố định đã được cả hai bên biết và các từ mã không rỗng. Nếu cần truyền cả bảng mã, chi phí mô tả bảng cũng là một phần của định dạng thực tế.

Với nguồn chỉ có một ký hiệu, có thể dùng một từ mã dương như `0` để tránh vấn đề đếm số lần xuất hiện. Gán chuỗi rỗng cho ký hiệu duy nhất đòi hỏi thêm thông tin về số ký hiệu hoặc đóng khung; mọi thông điệp lặp đều cho cùng chuỗi bit nếu không có thông tin đó. Không được lặng lẽ đưa từ rỗng vào định nghĩa giải được duy nhất cho các chuỗi ký hiệu tùy độ dài.

Với bảng nguồn vô hạn, có những phiên bản Kraft dùng tổng vô hạn và điều kiện xây dựng tương ứng. Chứng minh bằng độ sâu cực đại L ở trên không áp dụng nguyên dạng vì có thể không có L hữu hạn. Cần chọn đúng phiên bản định lý theo phạm vi bảng nguồn.

Một bộ mã tiền tố là thành phần biểu diễn ký hiệu. Nén một nguồn có cấu trúc còn có thể gồm mô hình hóa ngữ cảnh, mã hóa khối hoặc những bước biến đổi dữ liệu khác. Không nên chỉ nhìn độ dài một bảng mã để kết luận hiệu quả của toàn quy trình.

## 14. Các lỗi thường gặp

| Lỗi | Vấn đề | Cách sửa |
|---|---|---|
| Coi từ mã khác nhau là đủ | Phép nối có thể nhập nhằng | Kiểm tra giải được duy nhất hoặc dùng mã tiền tố |
| Coi mọi mã giải được duy nhất đều tiền tố | Có thể cần nhìn thêm bit để phân biệt | Tách hai tính chất |
| Thỏa Kraft rồi cho mọi từ mã cùng độ dài đó đều hợp lệ | Kraft là điều kiện tồn tại theo độ dài | Kiểm tra danh sách từ mã cụ thể |
| Đòi tổng Kraft phải bằng 1 | Mã có nhánh trống vẫn hợp lệ | Dùng điều kiện không vượt 1 |
| Coi tổng Kraft bằng 1 là tối ưu | Chưa dùng xác suất và cách gán ký hiệu | Tính độ dài trung bình theo nguồn |
| Cộng độ dài thay vì cộng \(2^{-\ell_i}\) | Không đo đúng không gian nhánh | Dùng tổng Kraft hoặc đếm mở rộng |
| Lẫn độ dài bit với số ký tự mã D nhánh | Thay đổi bảng chữ cái mã | Ghi rõ D và đơn vị độ dài |
| Đọc bit đệm như dữ liệu | Tính tiền tố chưa xác định điểm kết thúc thông điệp | Truyền độ dài hoặc quy tắc kết thúc phù hợp |
| Coi mã tiền tố tự sửa lỗi | Chuỗi bị lỗi vẫn có thể hợp lệ | Phân biệt giải mã với bảo vệ lỗi |
| Cho từ rỗng mà bỏ thông tin số ký hiệu | Các chuỗi nguồn khác độ dài có thể cùng mã hóa | Giữ giả định từ không rỗng hoặc mô hình đóng khung rõ ràng |

## 15. Bài tập tự kiểm tra

### Bài 1: Kiểm tra bộ độ dài

Có thể tồn tại một mã tiền tố nhị phân với độ dài \(1,3,3,3,3\) không? Nếu có, hãy cho một bảng từ mã.

**Lời giải:** Tổng Kraft bằng \(1/2+4/8=1\). Một lựa chọn là `0`, `100`, `101`, `110`, `111`.

### Bài 2: Bộ độ dài không thể thực hiện

Ba từ mã có độ dài \(1,1,3\) có thể tạo mã tiền tố không?

**Lời giải:** Không. Tổng Kraft bằng \(1/2+1/2+1/8=9/8>1\). Hai từ dài 1 đã chiếm cả hai nhánh gốc.

### Bài 3: Kiểm tra từ mã cụ thể

Bộ từ `0`, `01`, `11` có tổng Kraft bằng bao nhiêu? Nó có tiền tố không?

**Lời giải:** Tổng bằng \(1/2+1/4+1/4=1\), nhưng không tiền tố vì `0` là tiền tố của `01`. Một bộ tiền tố khác có cùng độ dài là `0`, `10`, `11`.

### Bài 4: Giải mã

Với A mã `0`, B mã `10`, C mã `110`, D mã `111`, giải mã `1100100`.

**Lời giải:** Tách thành `110 | 0 | 10 | 0`, thu được `CABA`.

### Bài 5: Còn nhánh trống

Mã gồm `00`, `01`, `10` có tổng Kraft bao nhiêu? Có thể thêm từ nào dài 2?

**Lời giải:** Tổng bằng \(3/4\). Có thể thêm `11`, làm tổng bằng 1 và vẫn giữ tính tiền tố.

### Bài 6: Mã ba nhánh

Một mã dùng bảng chữ cái \(\{0,1,2\}\) có bốn từ độ dài \(1,1,2,2\). Kiểm tra điều kiện Kraft và cho ví dụ.

**Lời giải:** Tổng bằng \(1/3+1/3+1/9+1/9=8/9\le1\). Có thể chọn `0`, `1`, `20`, `21`.

## 16. Các điểm cần ghi nhớ

Mã tiền tố không có từ mã nào là phần đầu của từ mã khác. Cấu trúc đó cho giải mã tức thời và duy nhất bằng cách đi trên cây tới lá rồi quay về gốc.

Bất đẳng thức Kraft \(\sum_i2^{-\ell_i}\le1\) vừa cần vừa đủ cho sự tồn tại một mã tiền tố nhị phân với các độ dài nguyên dương hữu hạn đã cho. Nó kiểm tra khả năng của bộ độ dài, không tự xác nhận một danh sách chuỗi cụ thể là tiền tố.

Kraft kết nối độ sâu lá với không gian nhánh và tạo cơ sở cho cận độ dài mã theo entropy. Để đánh giá một mã hoàn chỉnh, cần thêm xác suất nguồn, cách gán từ mã và quy tắc xác định phần bit hữu ích của thông điệp.