# Xác định đối tượng cần đếm và điều kiện hợp lệ

Trước khi chọn một công thức đếm, cần trả lời một câu hỏi cơ bản: **một kết quả được tính là một đối tượng trong bài toán này là gì?** Hai lựa chọn có cùng người nhưng khác vai trò có thể là hai kết quả; hai cách viết khác nhau cũng có thể biểu diễn cùng một kết quả.

Ví dụ, “chọn hai người” và “chọn một người viết mã cùng một người kiểm tra” không mô tả cùng tập đối tượng. Tương tự, mã `007` có thể hợp lệ dù nó không phải cách viết thông thường của một số nguyên có ba chữ số.

Trong toán rời rạc và khoa học máy tính, mô hình đếm chính xác là nền tảng để phân tích không gian tìm kiếm, thiết kế ca kiểm thử, xây dựng cấu hình, đếm cấu trúc dữ liệu và suy luận về thuật toán. Một công thức được áp dụng đúng về mặt tính toán vẫn cho đáp án sai nếu tập đối tượng ban đầu được xác định sai.

Sau bài học này, bạn có thể:

- Mô tả một đối tượng bằng tập hợp, bộ có thứ tự, chuỗi hoặc cấu hình có tên trường.
- Xác định khi nào hai kết quả được xem là khác nhau.
- Tách tập ứng viên khỏi tập đối tượng hợp lệ.
- Viết các ràng buộc bằng mệnh đề logic rõ ràng.
- Phát hiện đếm thừa, bỏ sót, mất thông tin và những trường hợp biên.

## 1. Từ mô tả bằng lời đến một tập hữu hạn

Gọi \(U\) là tập tất cả các ứng viên theo cách biểu diễn đã chọn. Gọi \(P(x)\) là mệnh đề “\(x\) thỏa mọi điều kiện của bài”. Tập cần đếm là:

$$
S=\{x\in U\mid P(x)\}.
$$

Đáp án là lực lượng của tập đó:

$$
|S|.
$$

Ba thành phần cần được phân biệt:

| Thành phần | Câu hỏi cần trả lời |
| --- | --- |
| Tập ứng viên \(U\) | Ta cho phép tạo ra những cấu trúc nào trước khi kiểm tra ràng buộc? |
| Điều kiện \(P\) | Một ứng viên phải thỏa những yêu cầu nào để hợp lệ? |
| Quy tắc phân biệt kết quả | Khi nào hai biểu diễn là cùng một đối tượng, khi nào là hai đối tượng? |

Ví dụ, với chuỗi nhị phân dài 3:

$$
U=\{0,1\}^3.
$$

Nếu chỉ đếm chuỗi có ít nhất một ký tự 1:

$$
P(b_1,b_2,b_3)\equiv
(b_1=1)\lor(b_2=1)\lor(b_3=1).
$$

Chuỗi `000` thuộc \(U\) nhưng không thuộc \(S\). Việc phân biệt hai tập giúp tránh lấy số ứng viên làm số kết quả hợp lệ.

## 2. Chọn kiểu đối tượng giữ đúng thông tin

### 2.1. Tập hợp: chỉ quan tâm thành viên

Nếu chọn một nhóm gồm An và Bình, không phân vai trò, thì:

$$
\{\text{An},\text{Bình}\}
=\{\text{Bình},\text{An}\}.
$$

Thứ tự viết tên không tạo một nhóm mới. Tập hợp cũng không giữ số lần xuất hiện: viết cùng một phần tử hai lần không làm nó thành hai thành viên khác nhau.

### 2.2. Bộ có thứ tự: vị trí hoặc vai trò có ý nghĩa

Nếu chọn người viết mã và người kiểm tra, ta có thể biểu diễn:

$$
(\text{người viết mã},\text{người kiểm tra}).
$$

Khi đó:

$$
(\text{An},\text{Bình})\ne(\text{Bình},\text{An}).
$$

Hai bộ khác nhau vì người thực hiện từng vai trò đã thay đổi.

### 2.3. Chuỗi: các vị trí được đánh số

Một mã gồm ba ký tự là bộ có thứ tự độ dài 3. `012` và `021` khác nhau vì ký tự ở các vị trí khác nhau.

Nếu được phép lặp ký tự, `001` vẫn là một đối tượng độ dài 3. Chuyển nó thành tập \(\{0,1\}\) sẽ làm mất cả thứ tự lẫn số lần xuất hiện.

### 2.4. Cấu hình có tên trường

Một cấu hình có thể được biểu diễn bằng:

```text
(mode, debug, cache)
```

hoặc một ánh xạ từ tên trường sang giá trị. Điều quan trọng là phân biệt các trường, không phải thứ tự trình bày văn bản của chúng.

Hai đoạn cấu hình chỉ đổi vị trí các dòng nhưng giữ nguyên giá trị theo tên trường thường biểu diễn cùng một cấu hình. Nếu bài toán đếm cấu hình, không nên đếm các cách sắp xếp dòng như những kết quả mới.

## 3. Thứ tự có tạo kết quả mới không?

Có ba người An, Bình, Chi. Cần chọn hai người khác nhau.

### 3.1. Chọn nhóm hai người, không phân vai trò

Các nhóm là:

$$
\{\text{An},\text{Bình}\},
\quad
\{\text{An},\text{Chi}\},
\quad
\{\text{Bình},\text{Chi}\}.
$$

Có 3 nhóm.

### 3.2. Chọn hai người cho hai vai trò khác nhau

Nếu một người viết mã và một người kiểm tra, biểu diễn bằng bộ có thứ tự. Các kết quả là:

| Người viết mã | Người kiểm tra |
| --- | --- |
| An | Bình |
| Bình | An |
| An | Chi |
| Chi | An |
| Bình | Chi |
| Chi | Bình |

Có 6 cách phân công.

Hai bài cùng sử dụng ba người và chọn hai người, nhưng quy tắc phân biệt kết quả khác nhau nên đáp án khác nhau.

### 3.3. Một người có được giữ cả hai vai trò không?

Nếu được, các bộ \((\text{An},\text{An})\), \((\text{Bình},\text{Bình})\), \((\text{Chi},\text{Chi})\) cũng hợp lệ, nâng số kết quả lên 9.

Điều kiện “hai người khác nhau” chính là:

$$
x\ne y.
$$

Nó phải được nêu trong tập đối tượng, không được ngầm suy ra chỉ từ việc có hai vị trí trong một bộ.

## 4. Lặp lại, danh tính và tính phân biệt của đối tượng

### 4.1. Có được dùng lại cùng lựa chọn?

Khi tạo mã từ các chữ số, “được phép lặp” cho phép cùng chữ số xuất hiện tại nhiều vị trí. Khi chọn người vào một nhóm, một người thường không thể xuất hiện thành hai thành viên, trừ khi bài toán đang đếm một cấu trúc khác.

Cần nói rõ:

- Một giá trị có thể được dùng bao nhiêu lần?
- Điều kiện cấm lặp áp dụng trên toàn bộ đối tượng hay chỉ tại các vị trí gần nhau?
- Các vật có cùng giá trị có được xem là những vật phân biệt không?

### 4.2. Cùng giá trị chưa chắc là cùng danh tính

Giả sử có hai thẻ đều ghi chữ A, nhưng một thẻ mang mã định danh `A1`, thẻ kia mang mã `A2`.

- Nếu đếm các cách chọn thẻ vật lý, chọn `A1` và chọn `A2` là hai kết quả.
- Nếu chỉ đếm chữ xuất hiện sau khi chọn, cả hai cùng cho kết quả A.

Không có một đáp án duy nhất nếu chưa xác định điều gì được quan sát và được tính là khác nhau.

### 4.3. Có lặp nhưng không xét thứ tự: cần giữ số lượng

Chọn hai viên kẹo, mỗi viên có vị A hoặc B, được chọn hai viên cùng vị, và không quan tâm thứ tự. Các kết quả về số lượng từng vị là:

```text
AA, AB, BB
```

Có 3 kết quả. Nếu dùng cặp có thứ tự, ta có `AA`, `AB`, `BA`, `BB`, tức 4 biểu diễn.

Không thể chia ngay 4 cho 2: `AB` và `BA` biểu diễn cùng một kết quả, nhưng `AA` chỉ có một biểu diễn theo thứ tự giá trị. Số lần biểu diễn không đồng đều.

Một cách giữ đúng thông tin là biểu diễn mỗi kết quả bằng cặp đã sắp theo thứ tự cố định:

$$
(A,A),\quad(A,B),\quad(B,B).
$$

Đây là ví dụ cho thấy cần xử lý quy tắc tương đương trước khi áp dụng phép chia để bỏ đếm trùng.

## 5. Mã ký tự và số nguyên có thể có điều kiện khác nhau

Xét bảng chữ số \(D=\{0,1,\ldots,9\}\).

### Mã gồm đúng ba chữ số

Nếu mọi vị trí đều có thể là 0 và được phép lặp, tập ứng viên là:

$$
U_{\text{mã}}=D^3.
$$

Các mã `000`, `007`, `700` đều là những chuỗi độ dài 3. Có \(10\cdot10\cdot10=1000\) mã.

### Số nguyên dương có đúng ba chữ số trong cách viết thập phân thông thường

Chữ số đầu không thể là 0:

$$
U_{\text{số}}=
\{(d_1,d_2,d_3)\in D^3\mid d_1\ne0\}.
$$

Có \(9\cdot10\cdot10=900\) số, từ 100 đến 999.

### Vì sao việc chuyển mã thành số có thể làm sai phép đếm?

Nếu chuyển `007` thành số nguyên 7, ta đã thay đổi cách biểu diễn. Một mã độ dài 3 bị biến thành giá trị không giữ độ dài ban đầu.

Nếu bài còn cho phép độ dài khác nhau, `7`, `07`, `007` có thể là ba mã khác nhau nhưng cùng được chuyển thành số 7. Việc chuẩn hóa như vậy chỉ đúng khi bài toán chủ động xem chúng là cùng một đối tượng.

## 6. Viết điều kiện hợp lệ bằng logic

Với đối tượng dạng chuỗi \(x=(x_1,\ldots,x_n)\), nhiều ràng buộc có thể viết bằng mệnh đề hoặc lượng từ.

| Mô tả | Cách viết rõ ràng |
| --- | --- |
| Mọi ký tự thuộc bảng chữ cái \(A\) | \(\forall i\in\{1,\ldots,n\},\ x_i\in A\) |
| Không có hai ký tự kề nhau bằng nhau | \(\forall i\in\{1,\ldots,n-1\},\ x_i\ne x_{i+1}\) |
| Mọi ký tự đôi một khác nhau | \(\forall i<j,\ x_i\ne x_j\) |
| Có ít nhất một ký tự bằng 2 | \(\exists i,\ x_i=2\) |
| Có đúng một ký tự bằng 2 | \(\left|\{i\mid x_i=2\}\right|=1\) |
| Có nhiều nhất một ký tự bằng 2 | \(\left|\{i\mid x_i=2\}\right|\le1\) |

### 6.1. “Kề nhau khác nhau” không có nghĩa là “không lặp”

Chuỗi `020` không có hai ký tự kề nhau bằng nhau, nhưng ký tự 0 xuất hiện hai lần.

Điều kiện kề nhau chỉ kiểm tra các cặp vị trí \((1,2),(2,3),\ldots\). Điều kiện đôi một khác nhau kiểm tra mọi cặp vị trí phân biệt, kể cả các vị trí cách xa nhau.

### 6.2. “Ít nhất”, “đúng” và “nhiều nhất” không thay thế nhau

Chuỗi `202` có ít nhất một ký tự 2, nhưng không có đúng một ký tự 2. Chuỗi `010` có nhiều nhất một ký tự 2, vì thực tế không có ký tự 2 nào.

Nếu đếm theo điều kiện “nhiều nhất một”, không được tự loại trường hợp không có lần xuất hiện nào.

### 6.3. Kết hợp bằng “và”, “hoặc”, “nếu ... thì”

- “Thỏa \(P\) **và** \(Q\)” nghĩa là \(P\land Q\).
- “Thỏa ít nhất một trong \(P,Q\)” nghĩa là \(P\lor Q\); đối tượng thỏa cả hai vẫn hợp lệ.
- “Thỏa đúng một trong \(P,Q\)” loại trường hợp thỏa cả hai.
- “Nếu \(P\) thì \(Q\)” nghĩa là \(P\Rightarrow Q\); khi \(P\) sai, điều kiện không bắt buộc \(Q\) phải đúng.

Nếu ngôn ngữ đề bài dùng từ “hoặc” mà chưa rõ có chấp nhận cả hai hay không, sự khác biệt này phải được giải quyết trước khi đếm.

## 7. Ví dụ đầy đủ: mã ba ký tự với hai ràng buộc

Cần đếm mã dài đúng 3 từ bảng chữ cái:

$$
A=\{0,1,2\},
$$

với các yêu cầu:

- Cho phép ký tự đầu bằng 0.
- Không có hai ký tự kề nhau bằng nhau.
- Có ít nhất một ký tự 2.

### 7.1. Xác định một đối tượng

Một đối tượng là bộ có thứ tự \((a,b,c)\), với \(a,b,c\in A\). Các bộ khác nhau tại bất kỳ vị trí nào là các mã khác nhau.

Tập ứng viên:

$$
U=A^3.
$$

Tập cần đếm:

$$
S=\{(a,b,c)\in A^3\mid
 a\ne b\land b\ne c\land(a=2\lor b=2\lor c=2)\}.
$$

Không thêm điều kiện \(a\ne c\), vì đề bài chỉ cấm bằng nhau tại các vị trí kề nhau.

### 7.2. Liệt kê trên không gian nhỏ

Các mã hợp lệ là:

```text
012, 020, 021,
102, 120, 121,
201, 202, 210, 212
```

Vậy \(|S|=10\).

Trong danh sách này:

- `020` hợp lệ dù lặp ký tự 0 ở hai đầu.
- `202` hợp lệ dù có hai ký tự 2.
- `012` và `021` là hai mã khác nhau.
- `010` không hợp lệ vì không có ký tự 2.
- `022` không hợp lệ vì hai ký tự cuối bằng nhau.

### 7.3. Đếm bằng tập lớn hơn rồi loại phần không hợp lệ

Trước hết, đếm mã chỉ thỏa điều kiện kề nhau khác nhau:

- Ký tự đầu có 3 lựa chọn.
- Ký tự thứ hai có 2 lựa chọn khác ký tự đầu.
- Ký tự thứ ba có 2 lựa chọn khác ký tự thứ hai.

Có \(3\cdot2\cdot2=12\) mã như vậy.

Trong số đó, các mã không có ký tự 2 chỉ dùng 0 và 1, đồng thời phải luân phiên. Có đúng hai mã: `010`, `101`.

Do đó số cần tìm là:

$$
12-2=10.
$$

Phép trừ hợp lệ vì hai mã bị loại đều thuộc tập 12 mã đang xét. Ta không trừ tùy ý mọi chuỗi không có ký tự 2, vì nhiều chuỗi trong số đó đã không thỏa điều kiện kề nhau từ đầu.

### 7.4. Một thay đổi nhỏ của đề làm đổi tập cần đếm

Nếu thay “có ít nhất một ký tự 2” bằng “có đúng một ký tự 2”, phải loại thêm `202`, `212`, còn 8 mã.

Nếu thay điều kiện kề nhau bằng “mọi ký tự đôi một khác nhau”, mã phải dùng cả 0, 1, 2 đúng một lần, còn 6 mã.

Không có công thức nào tự phát hiện sự thay đổi này nếu mô hình tập đối tượng chưa được cập nhật.

## 8. Ví dụ cấu hình: ràng buộc kéo theo

Một cấu hình có ba trường:

$$
\text{mode}\in\{\text{test},\text{prod}\},
$$

$$
\text{debug}\in\{\text{false},\text{true}\},
\qquad
\text{cache}\in\{\text{false},\text{true}\}.
$$

Quy tắc hợp lệ là: nếu `mode = prod` thì `debug = false`.

Tập ứng viên có \(2\cdot2\cdot2=8\) cấu hình. Điều kiện logic là:

$$
(\text{mode}=\text{prod})\Rightarrow(\text{debug}=\text{false}).
$$

Ta xét các cặp giá trị của hai trường đầu:

| `mode` | `debug` | Hợp lệ? | Số lựa chọn `cache` |
| --- | --- | --- | --- |
| test | false | Có | 2 |
| test | true | Có | 2 |
| prod | false | Có | 2 |
| prod | true | Không | 0 |

Tổng số cấu hình hợp lệ là 6.

Quy tắc không nói rằng `debug = false` chỉ xuất hiện khi `mode = prod`. Cấu hình `mode = test, debug = false` vẫn hợp lệ. Đảo chiều kéo theo sẽ đếm một tập khác.

Nếu muốn bổ sung ràng buộc giữa `cache` và `mode`, cần đưa nó vào cùng điều kiện \(P\); không thể giữ nguyên số lựa chọn của mọi hàng mà không kiểm tra lại.

## 9. Kiểm soát đếm trùng và bỏ sót

Một cách đếm đúng cần bảo đảm ba tính chất:

### 9.1. Mọi kết quả được tạo ra đều hợp lệ

Nếu thủ tục tạo kết quả sinh ra mã `022` trong ví dụ trước, nó đã bỏ qua ràng buộc kề nhau.

Khi chia trường hợp, mỗi trường hợp phải có điều kiện đủ rõ để các đối tượng trong đó thực sự thuộc tập cần đếm.

### 9.2. Mọi đối tượng hợp lệ đều được bao phủ

Nếu chỉ đếm mã có ký tự 2 ở đầu, ta sẽ bỏ sót `012`, `020`, `102` và nhiều mã khác.

Muốn đếm toàn bộ, cần chứng minh rằng bất kỳ đối tượng hợp lệ nào cũng thuộc một trường hợp hoặc được tạo ra bởi ít nhất một lựa chọn của quá trình sinh.

### 9.3. Mỗi đối tượng được tính đúng một lần

Nếu chia thành các trường hợp “có 2 ở vị trí thứ nhất”, “có 2 ở vị trí thứ hai”, “có 2 ở vị trí thứ ba”, rồi cộng thẳng, mã `202` sẽ được tính hai lần.

Một cách tránh chồng lấn là phân theo **vị trí xuất hiện đầu tiên của ký tự 2**. Mỗi mã có ít nhất một ký tự 2 có đúng một vị trí đầu tiên, nên các trường hợp này không giao nhau và bao phủ toàn bộ tập.

Việc dùng từ “hoặc” trong đề không tự bảo đảm rằng các trường hợp tương ứng không giao nhau.

### Liệt kê bằng mã giả

Trên không gian nhỏ, có thể đối chiếu mô hình bằng liệt kê:

```text
validCodes = empty set

for a in {0, 1, 2}:
    for b in {0, 1, 2}:
        for c in {0, 1, 2}:
            hasTwo = (a == 2 or b == 2 or c == 2)
            adjacentDifferent = (a != b and b != c)
            if hasTwo and adjacentDifferent:
                validCodes.add((a, b, c))

answer = size(validCodes)
```

Mỗi bộ được duyệt đúng một lần trong cấu trúc vòng lặp này. Dùng tập hợp giúp biểu thị rõ ta đang đếm các bộ khác nhau. Tuy nhiên, một cấu trúc tập hợp không sửa được mô hình sai: nếu ngay từ đầu đã coi hai biểu diễn tương đương không đúng cách, kết quả vẫn sai.

Liệt kê toàn bộ một tập ứng viên hữu hạn có thể cho đáp án chính xác khi thủ tục và điều kiện được chứng minh đúng. Chạy một vài mẫu riêng lẻ chỉ kiểm tra những mẫu đã chạy.

## 10. Các trường hợp biên phải được quyết định trong mô hình

### 10.1. Độ dài bằng 0

Với một bảng chữ cái bất kỳ, có đúng một chuỗi độ dài 0: chuỗi rỗng.

$$
A^0=\{\varepsilon\},\qquad |A^0|=1.
$$

Tuy nhiên, nếu điều kiện hợp lệ yêu cầu “có ít nhất một ký tự 2”, chuỗi rỗng không thỏa, nên số đối tượng hợp lệ ở độ dài 0 bằng 0.

Tập ứng viên có một đối tượng không có nghĩa là tập hợp lệ cũng có một đối tượng.

### 10.2. Không thể thỏa điều kiện

Nếu chọn 4 người khác nhau từ một tập chỉ có 3 người, không có kết quả hợp lệ. Đáp án là 0, không phải một số âm hay một biểu thức được ép áp dụng ngoài miền.

Tương tự, một chuỗi dài 4 từ bảng chữ cái có 3 ký tự không thể có mọi ký tự đôi một khác nhau.

### 10.3. Những điều kiện trên tập vị trí rỗng

Chuỗi độ dài 1 không có cặp vị trí kề nhau. Vì không có cặp nào vi phạm, điều kiện “không có hai ký tự kề nhau bằng nhau” được thỏa tự động.

Trong ví dụ dùng \(\{0,1,2\}\), nếu độ dài là 1 và vẫn yêu cầu có ít nhất một ký tự 2, chỉ có mã `2` hợp lệ.

### 10.4. Biên có được tính không?

Các số nguyên từ \(a\) đến \(b\), kể cả hai đầu, có \(b-a+1\) phần tử khi \(a\le b\). Nếu loại một đầu hoặc cả hai đầu, tập đã thay đổi.

Các từ “ít hơn”, “không quá”, “từ ... đến ...”, “đúng” và “tối đa” cần được chuyển thành dấu bất đẳng thức cụ thể trước khi đếm.

## 11. Kiểm tra tính hợp lý trước khi chốt kết quả

Các kiểm tra sau không thay thế chứng minh, nhưng giúp phát hiện lỗi mô hình hoặc tính toán:

- Với tập hữu hạn, số lượng phải là số nguyên không âm.
- Vì \(S\subseteq U\), luôn có \(0\le|S|\le|U|\).
- Trên cùng tập ứng viên, thêm một điều kiện bắt buộc chỉ có thể giữ nguyên hoặc giảm số kết quả.
- Nếu đã liệt kê được một đối tượng hợp lệ, đáp án không thể bằng 0.
- Nếu điều kiện rõ ràng không thể thỏa, đáp án phải bằng 0.
- Một cách đếm qua biểu diễn phải giải thích được vì sao không có đối tượng nào bị bỏ sót hoặc bị tính nhiều lần.

Chẳng hạn, số mã dài 3 trên bảng chữ cái 3 ký tự không thể vượt quá 27. Số mã thỏa “mọi ký tự khác nhau” không thể lớn hơn số mã chỉ thỏa “các ký tự kề nhau khác nhau”, vì điều kiện thứ nhất mạnh hơn.

Nếu một phép chia để bỏ đếm trùng cho ra một số không nguyên, đó là tín hiệu cần kiểm tra lại số lần biểu diễn của từng đối tượng. Một kết quả nguyên vẫn có thể sai, nên tính nguyên chỉ là điều kiện kiểm tra ban đầu.

## 12. Bài tập tự kiểm tra

### Bài 1 — Mô hình hóa một mã

Mã dài đúng 4 dùng các ký tự \(\{a,b,c\}\), cho phép lặp, ký tự đầu không được là `a`, và có đúng một ký tự `b`.

Hãy viết tập ứng viên, điều kiện hợp lệ và đếm số mã.

### Bài 2 — Mã và số

So sánh số mã gồm đúng ba chữ số thập phân, cho phép chữ số đầu bằng 0, với số nguyên dương có đúng ba chữ số trong cách viết thông thường. Vì sao hai đáp án khác nhau?

### Bài 3 — Có lặp, không xét thứ tự

Chọn hai giá trị từ \(\{A,B\}\), được phép chọn cùng giá trị hai lần, không xét thứ tự. Liệt kê kết quả và giải thích vì sao không thể lấy số cặp có thứ tự chia cho 2.

### Bài 4 — Hai điều kiện cùng lúc

Đếm chuỗi nhị phân dài 3 có ký tự đầu bằng ký tự cuối và có ít nhất một ký tự 1.

### Bài 5 — Điều kiện mạnh hơn

Trong ví dụ mã dài 3 trên \(\{0,1,2\}\), thay yêu cầu kề nhau khác nhau bằng yêu cầu mọi ký tự đôi một khác nhau, vẫn có ít nhất một ký tự 2. Hãy liệt kê toàn bộ kết quả.

### Bài 6 — Tránh trường hợp giao nhau

Vì sao chia mã hợp lệ thành ba trường hợp “có ký tự 2 ở vị trí 1, 2 hoặc 3” rồi cộng thẳng có thể đếm trùng? Hãy nêu một cách chia không giao nhau.

### Bài 7 — Chuỗi rỗng

Có bao nhiêu chuỗi độ dài 0 trên \(\{0,1,2\}\)? Có bao nhiêu chuỗi trong số đó chứa ít nhất một ký tự 2?

### Bài 8 — Điều kiện kéo theo

Với quy tắc `mode = prod` kéo theo `debug = false`, cấu hình `mode = test, debug = false` có hợp lệ không? Vì sao?

### Gợi ý và đáp án

**Bài 1.** Tập ứng viên là \(U=\{a,b,c\}^4\). Điều kiện là \(x_1\ne a\) và có đúng một vị trí chứa `b`.

Nếu `b` ở vị trí đầu, ba vị trí còn lại chọn từ \(\{a,c\}\), có 8 mã. Nếu `b` ở một trong ba vị trí sau, vị trí đầu phải là `c`, hai vị trí còn lại không chứa `b` có 4 lựa chọn cho mỗi vị trí của `b`, tổng 12 mã. Hai trường hợp không giao nhau, nên có \(8+12=20\) mã.

**Bài 2.** Có 1000 mã và 900 số nguyên có ba chữ số. Các mã bắt đầu bằng 0 vẫn là chuỗi hợp lệ, trong khi chữ số đầu của số nguyên có ba chữ số phải thuộc \(\{1,\ldots,9\}\).

**Bài 3.** Các kết quả là `AA`, `AB`, `BB`, tổng cộng 3. Các cặp có thứ tự là `AA`, `AB`, `BA`, `BB`; chỉ kết quả hỗn hợp có hai biểu diễn, còn hai kết quả đồng nhất có một biểu diễn. Không có hệ số đếm trùng chung bằng 2.

**Bài 4.** Các chuỗi có hai đầu bằng nhau là `000`, `010`, `101`, `111`. Loại `000` vì không có ký tự 1, còn 3 chuỗi: `010`, `101`, `111`.

**Bài 5.** Ba ký tự phải là 0, 1, 2, mỗi ký tự đúng một lần. Có 6 mã:

```text
012, 021, 102, 120, 201, 210
```

**Bài 6.** Mã `202` thuộc cả trường hợp có 2 ở vị trí 1 và trường hợp có 2 ở vị trí 3. Có thể chia theo vị trí xuất hiện đầu tiên của ký tự 2; vị trí này là duy nhất với mỗi mã hợp lệ.

**Bài 7.** Có một chuỗi độ dài 0 là chuỗi rỗng. Có 0 chuỗi độ dài 0 chứa ký tự 2.

**Bài 8.** Có. Điều kiện chỉ ràng buộc `debug` khi `mode = prod`; nó không cấm tắt debug trong chế độ test. Đảo chiều kéo theo sẽ tạo một điều kiện khác.

## 13. Những ý chính cần nhớ

- Hãy xác định một đối tượng là gì và khi nào hai kết quả khác nhau trước khi chọn công thức.
- Tập hợp, bộ có thứ tự, chuỗi và cấu hình giữ những loại thông tin khác nhau về vị trí, vai trò và số lần xuất hiện.
- Mô hình \(S=\{x\in U\mid P(x)\}\) tách rõ tập ứng viên khỏi điều kiện hợp lệ.
- Các từ “đúng”, “ít nhất”, “nhiều nhất”, “kề nhau”, “đôi một”, “và”, “hoặc” và “nếu ... thì” quyết định tập cần đếm.
- Một cách đếm đúng phải tạo toàn bộ đối tượng hợp lệ và tính mỗi đối tượng đúng một lần.
- Độ dài 0, đầu mút, trường hợp không thể thỏa và cách chuẩn hóa biểu diễn đều cần được quyết định trong mô hình.