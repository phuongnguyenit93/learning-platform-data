# Phân biệt mô hình toán học với cách biểu diễn trên máy tính

Trong khoa học máy tính, một bài toán thường được mô tả bằng các đối tượng toán học như số, tập hợp, quan hệ, hàm hoặc đồ thị. Khi triển khai chương trình, những đối tượng trừu tượng ấy phải được mã hóa thành bit, kiểu dữ liệu và cấu trúc dữ liệu hữu hạn. Hai lớp này có liên hệ chặt chẽ nhưng không đồng nhất: **mô hình toán học mô tả ý nghĩa và các quy tắc của bài toán; cách biểu diễn trên máy tính quy định chương trình lưu trữ và thao tác với mô hình đó như thế nào**.

Phân biệt được hai lớp giúp ta chọn cấu trúc dữ liệu phù hợp, nhận ra giới hạn của kiểu dữ liệu, chứng minh thuật toán đúng và tránh nhầm một đặc điểm của cách cài đặt với bản chất của đối tượng toán học. Đây là kỹ năng nền tảng của module `COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS`: ta dùng logic, tập hợp, quan hệ, hàm, chứng minh, quy nạp và toán rời rạc để mô hình hóa vấn đề bằng ký hiệu và cấu trúc toán học, lập luận về tính đúng đắn, đồng thời phân tích sự tăng trưởng của thuật toán.

## 1. Mô hình toán học mô tả điều gì?

Mô hình toán học là một mô tả trừu tượng của miền bài toán. Nó xác định:

- **Đối tượng:** những thực thể cần xét, chẳng hạn số nguyên, người dùng, đỉnh của đồ thị hoặc trạng thái của một hệ thống.
- **Tập hợp và miền giá trị:** đối tượng nào được phép xuất hiện, ví dụ tập đỉnh `V`, tập cạnh `E` hoặc miền xác định của một hàm.
- **Quan hệ và phép toán:** cách các đối tượng liên hệ hoặc biến đổi, ví dụ quan hệ thứ tự `≤`, phép hợp tập hợp hoặc phép cộng số nguyên.
- **Ràng buộc và tính chất:** điều kiện mà mô hình phải thỏa mãn, ví dụ đồ thị vô hướng có cạnh đối xứng, hoặc một hàm phải gán đúng một giá trị cho mỗi phần tử trong miền xác định.

Mô hình tập trung vào ý nghĩa logic của bài toán. Nó không cần quyết định dữ liệu nằm ở vùng nhớ nào, được sắp xếp ra sao hay sử dụng bao nhiêu byte.

Ví dụ, tập hợp `{2, 4, 6}` được xác định bởi các phần tử của nó. Theo định nghĩa toán học, thứ tự viết các phần tử không làm thay đổi tập hợp và một phần tử không xuất hiện nhiều lần. Ta có:

\[
\{2,4,6\}=\{6,2,4\}, \qquad 4\in\{2,4,6\}.
\]

Đây là các phát biểu về ý nghĩa của tập hợp, không phải mô tả một vùng nhớ cụ thể.

## 2. Cách biểu diễn trên máy tính quyết định điều gì?

Cách biểu diễn là quy ước ánh xạ một đối tượng toán học sang dữ liệu mà máy tính có thể lưu và xử lý. Một biểu diễn cụ thể thường phụ thuộc vào:

- Kiểu dữ liệu và miền giá trị mà ngôn ngữ hoặc phần cứng hỗ trợ.
- Cấu trúc lưu trữ như mảng, danh sách liên kết, bảng băm, cây hoặc ma trận.
- Quy tắc mã hóa, giải mã, so sánh và cập nhật dữ liệu.
- Giới hạn bộ nhớ, độ chính xác số học và chi phí thời gian của các thao tác.

Chẳng hạn, có thể biểu diễn tập hợp `{2, 4, 6}` bằng một mảng `[2, 4, 6]`, một danh sách, một cây tìm kiếm hoặc một bảng băm. Mảng có thứ tự vị trí và có thể chứa phần tử trùng lặp; tập hợp toán học thì không. Vì vậy, nếu dùng mảng để cài đặt tập hợp, chương trình phải duy trì quy ước rằng không thêm một phần tử đã tồn tại và không xem thứ tự mảng là ý nghĩa của tập hợp.

| Khía cạnh | Mô hình toán học | Biểu diễn trên máy tính |
|---|---|---|
| Mục tiêu | Xác định ý nghĩa, đối tượng và quy tắc | Lưu trữ và thực thi các thao tác |
| Phạm vi | Có thể trừu tượng hoặc vô hạn | Bị giới hạn bởi kiểu dữ liệu và tài nguyên |
| Thứ tự | Chỉ có ý nghĩa khi mô hình quy định | Thường xuất hiện do cấu trúc lưu trữ |
| Tính duy nhất | Theo định nghĩa của đối tượng | Phải được bảo đảm bằng cấu trúc hoặc mã lệnh |
| Chi phí | Không tự quy định thời gian hay bộ nhớ | Có chi phí thời gian và không gian cụ thể |
| Đúng đắn | Được xác định bằng định nghĩa và định lý | Cần bảo đảm dữ liệu và thao tác cài đặt phù hợp mô hình |

## 3. Quan hệ giữa mô hình và biểu diễn

Có thể hình dung quá trình giải quyết bài toán theo chuỗi:

```text
Miền bài toán thực tế
        |
        v
Mô hình toán học
(đối tượng, quan hệ, ràng buộc)
        |
        v
Biểu diễn dữ liệu
(kiểu dữ liệu, cấu trúc, mã hóa)
        |
        v
Thuật toán và chương trình
        |
        v
Kết quả được diễn giải theo miền bài toán
```

Mô hình giúp xác định chương trình cần tính điều gì. Biểu diễn giúp quyết định cách tính điều đó trong môi trường hữu hạn. Một mô hình có thể có nhiều biểu diễn; lựa chọn khác nhau có thể làm thay đổi hiệu năng và mức độ phức tạp của mã nguồn, nhưng không được làm thay đổi ý nghĩa mà chương trình cần bảo toàn.

Để diễn đạt yêu cầu này, gọi `M` là tập các đối tượng hợp lệ của mô hình và `D` là tập các trạng thái dữ liệu hợp lệ trong chương trình. Một hàm giải mã hoặc hàm trừu tượng hóa có thể được ký hiệu:

\[
\alpha: D\rightarrow M.
\]

`α(d)` cho biết trạng thái dữ liệu `d` biểu diễn đối tượng toán học nào. Nếu `enc` là hàm mã hóa một đối tượng toán học thành dữ liệu, một yêu cầu cơ bản là:

\[
\alpha(enc(m))=m.
\]

Nói cách khác, mã hóa rồi giải mã phải khôi phục đúng đối tượng ban đầu trong phạm vi biểu diễn hỗ trợ. Với một phép toán toán học `f` và thao tác cài đặt tương ứng `f_D`, tính đúng đắn còn đòi hỏi kết quả sau khi thực thi phải mang cùng ý nghĩa:

\[
\alpha(f_D(d))=f(\alpha(d)),
\]

với những đầu vào hợp lệ mà phép toán được định nghĩa. Công thức này là cách nhìn tổng quát về việc cài đặt phải bảo toàn ngữ nghĩa của mô hình.

## 4. Ví dụ: một đồ thị có nhiều cách biểu diễn

Đồ thị vô hướng có thể được mô hình hóa bằng cặp:

\[
G=(V,E),
\]

trong đó `V` là tập đỉnh và `E` là tập các cạnh. Với đồ thị đơn vô hướng, mỗi cạnh là một cặp không thứ tự gồm hai đỉnh khác nhau. Nếu `{A,B}` thuộc `E`, thì cạnh nối `A` với `B` tồn tại; việc viết `{B,A}` không tạo ra một cạnh khác.

Xét mô hình:

\[
V=\{A,B,C,D\},\qquad E=\{\{A,B\},\{A,C\},\{B,D\}\}.
\]

Đây là cấu trúc toán học. Ta có thể biểu diễn nó theo nhiều cách:

**Danh sách kề** lưu các đỉnh láng giềng của từng đỉnh:

```text
A: B, C
B: A, D
C: A
D: B
```

**Ma trận kề** dùng một ma trận `A` với `A[i][j] = 1` khi có cạnh giữa hai đỉnh tương ứng:

|   | A | B | C | D |
|---|---:|---:|---:|---:|
| A | 0 | 1 | 1 | 0 |
| B | 1 | 0 | 0 | 1 |
| C | 1 | 0 | 0 | 0 |
| D | 0 | 1 | 0 | 0 |

Hai cấu trúc trên khác nhau về hình thức và chi phí, nhưng cùng biểu diễn một đồ thị. Với danh sách kề, việc duyệt các đỉnh kề `v` tốn thời gian tỷ lệ với bậc của `v`; bộ nhớ thường tỷ lệ với `|V| + |E|`. Với ma trận kề, kiểm tra một cạnh cụ thể có thể thực hiện trong thời gian hằng số, nhưng bộ nhớ tỷ lệ với `|V|²`. Vì thế, danh sách kề thường phù hợp với đồ thị thưa, còn ma trận kề có thể thuận tiện khi đồ thị dày hoặc cần kiểm tra cạnh thường xuyên.

Khi đổi từ danh sách kề sang ma trận kề, mô hình `G=(V,E)` không đổi. Nếu chương trình vô tình bỏ sót cạnh, thêm cạnh sai hoặc chỉ ghi một chiều cho đồ thị vô hướng, biểu diễn đã không còn phản ánh đúng mô hình.

## 5. Ví dụ: số nguyên toán học và kiểu số nguyên hữu hạn

Trong toán học, tập số nguyên `ℤ` không bị giới hạn trên hoặc dưới. Một kiểu số nguyên máy tính thông thường chỉ biểu diễn được một miền hữu hạn.

Ví dụ, số nguyên có dấu 32 bit theo biểu diễn bù hai thường có miền:

\[
-2^{31}\leq n\leq 2^{31}-1.
\]

Giá trị toán học `2^{31}` vẫn là một số nguyên hợp lệ trong `ℤ`, nhưng không thể biểu diễn chính xác bằng kiểu số nguyên có dấu 32 bit. Nếu phép cộng vượt giới hạn kiểu dữ liệu, kết quả phụ thuộc quy tắc của ngôn ngữ và môi trường thực thi. Trong Java, phép cộng hai giá trị `int` có thể tràn số và quay vòng theo biểu diễn 32 bit:

```java
int max = Integer.MAX_VALUE;
int next = max + 1;

System.out.println(next); // -2147483648
```

Kết quả này không mâu thuẫn với số học trên `ℤ`; nó cho thấy phép toán của kiểu `int` có ngữ nghĩa hữu hạn riêng. Nếu bài toán yêu cầu số nguyên lớn tùy ý, có thể dùng `BigInteger`. Nếu miền đầu vào được giới hạn, cần chứng minh mọi giá trị trung gian đều nằm trong miền kiểu dữ liệu đã chọn.

Số thực dấu phẩy động cũng là biểu diễn hữu hạn. Nhiều giá trị thập phân, chẳng hạn `0.1`, không có biểu diễn nhị phân hữu hạn chính xác. Do đó, phép tính dấu phẩy động có thể tạo sai số làm tròn. Khi mô hình yêu cầu số học chính xác, chẳng hạn tiền tệ hoặc phân số hữu tỉ, cần cân nhắc biểu diễn bằng số nguyên theo đơn vị nhỏ nhất, phân số hoặc kiểu thập phân phù hợp thay vì mặc định dùng `float` hay `double`.

## 6. Ví dụ: hàm toán học và cấu trúc `Map`

Một hàm toán học `f: A → B` gán **chính xác một** phần tử của `B` cho mỗi phần tử trong miền `A`. Tính chất này là một phần định nghĩa của hàm.

Một cấu trúc `Map<K,V>` thường lưu các cặp khóa–giá trị. Tuy nhiên, nó chỉ có giá trị cho những khóa đã được thêm vào. Vì vậy, một `Map` không tự động biểu diễn hàm toàn phần trên mọi phần tử của `A`.

Giả sử mô hình yêu cầu hàm:

\[
f:\{1,2,3\}\rightarrow\{\text{đỏ},\text{xanh},\text{vàng}\}
\]

với `f(1) = đỏ`, `f(2) = xanh`, `f(3) = vàng`. Một bản đồ khóa–giá trị chỉ chứa khóa `1` và `2` là biểu diễn chưa đầy đủ hàm này. Nếu chương trình gọi `get(3)` và nhận `null`, đó là trạng thái thiếu dữ liệu so với mô hình, không phải một giá trị thứ tư của hàm.

Khi dùng `Map` để biểu diễn hàm, cần xác định rõ:

- Miền xác định của hàm gồm những khóa nào.
- Có bắt buộc mọi khóa trong miền đều phải tồn tại hay không.
- Giá trị `null` có được phép hay được dùng để báo thiếu dữ liệu.
- Khóa có được phép trùng theo tiêu chuẩn bằng nhau của cấu trúc hay không.

Nếu mô hình là hàm từng phần, việc một số đầu vào không có giá trị có thể là hợp lệ. Nếu mô hình là hàm toàn phần, chương trình cần kiểm tra tính đầy đủ của miền khóa hoặc dùng một biểu diễn bảo đảm mọi đầu vào hợp lệ đều có kết quả.

## 7. Ví dụ: quan hệ toán học và dữ liệu lưu trữ

Quan hệ hai ngôi `R` trên tập `A` là một tập con của tích Descartes `A × A`:

\[
R\subseteq A\times A.
\]

Ví dụ, quan hệ `≤` trên các số nguyên chứa cặp `(a,b)` khi và chỉ khi `a ≤ b`. Quan hệ này có các tính chất như phản xạ, phản đối xứng và bắc cầu.

Trong chương trình, ta có thể cài đặt phép kiểm tra quan hệ bằng một hàm Boolean:

```java
boolean lessThanOrEqual(int a, int b) {
    return a <= b;
}
```

Hàm trên là một cách tính giá trị của quan hệ trong miền mà `int` hỗ trợ. Nếu mô hình yêu cầu quan hệ trên toàn bộ `ℤ`, miền kiểu `int` khiến phạm vi cài đặt hẹp hơn mô hình. Khi kiểm tra các tính chất của quan hệ, phải xét đúng miền và kiểu giá trị đang được dùng; không thể kết luận một cài đặt hữu hạn đã bao phủ mọi số nguyên chỉ từ vài trường hợp thử nghiệm.

Một quan hệ cũng có thể được lưu dưới dạng danh sách các cặp, ma trận Boolean hoặc hàm kiểm tra. Cấu trúc lưu trữ không làm thay đổi định nghĩa quan hệ, nhưng chương trình phải bảo đảm các cặp được lưu đúng với quy tắc của quan hệ.

## 8. Biểu diễn ảnh hưởng đến hiệu năng

Các biểu diễn khác nhau có thể cùng đúng về ngữ nghĩa nhưng có chi phí rất khác nhau. Khi lựa chọn, hãy xét những thao tác mà thuật toán thực hiện thường xuyên.

| Đối tượng toán học | Biểu diễn có thể dùng | Đặc điểm cần cân nhắc |
|---|---|---|
| Tập hợp hữu hạn | Mảng hoặc danh sách | Dễ duyệt; tìm kiếm tuyến tính nếu không có cấu trúc bổ trợ; phải xử lý phần tử trùng |
| Tập hợp hữu hạn | Hash set | Kiểm tra thành viên thường có thời gian kỳ vọng `O(1)`; không dựa vào thứ tự duyệt |
| Tập hợp có thứ tự | Cây tìm kiếm cân bằng | Duy trì thứ tự; tìm kiếm, thêm và xóa thường `O(log n)` |
| Đồ thị | Danh sách kề | Tiết kiệm bộ nhớ với đồ thị thưa; thuận tiện duyệt láng giềng |
| Đồ thị | Ma trận kề | Kiểm tra cạnh `O(1)`; cần `O(|V|²)` bộ nhớ |
| Số nguyên lớn | Kiểu số nguyên máy | Nhanh và gọn trong miền giới hạn; có nguy cơ tràn số |
| Số nguyên lớn | Số nguyên độ dài tùy ý | Hỗ trợ miền rộng; tốn bộ nhớ và thời gian hơn tùy kích thước số |

Độ phức tạp của biểu diễn là một phần của phân tích thuật toán và phân tích tăng trưởng. Khi kích thước đầu vào tăng, các hàm như `O(1)`, `O(log n)`, `O(n)` và `O(n²)` mô tả mức tăng chi phí theo những giả định cụ thể. Mô hình cho biết cần thực hiện phép toán nào; cấu trúc dữ liệu quyết định chi phí thực tế của phép toán ấy. Khi phân tích, cần nêu rõ giả định về biểu diễn, chẳng hạn chi phí tra cứu bảng băm là kỳ vọng hay chi phí xấu nhất.

## 9. Bảo toàn ngữ nghĩa khi cài đặt

Một biểu diễn tốt phải cho phép chương trình thực hiện các thao tác mà mô hình yêu cầu mà không làm sai ý nghĩa. Có thể kiểm tra điều đó theo ba lớp.

**Tính hợp lệ của trạng thái:** mọi trạng thái dữ liệu được coi là hợp lệ phải tuân thủ quy ước biểu diễn. Ví dụ, danh sách dùng để biểu diễn tập hợp không được chứa hai bản sao của cùng một phần tử nếu thuật toán dựa vào tính duy nhất.

**Tính đúng của thao tác:** mỗi thao tác cài đặt phải tương ứng với phép toán trong mô hình. Nếu `add(x)` được hiểu là phép thêm phần tử vào tập hợp, gọi thao tác hai lần với cùng `x` không được làm thay đổi ý nghĩa của tập hợp sau lần đầu.

**Tính đúng của kết quả:** khi chuyển kết quả chương trình trở lại ngôn ngữ của mô hình, kết quả phải thỏa mãn đặc tả toán học. Với một thuật toán sắp xếp, chẳng hạn, kết quả phải chứa đúng các phần tử đầu vào và thỏa mãn quan hệ thứ tự đã chọn. Một mảng tăng dần nhưng bị mất hoặc nhân đôi phần tử không phải là kết quả đúng của bài toán sắp xếp.

Trong các bài toán phức tạp hơn, ta thường nêu **bất biến biểu diễn**: một điều kiện luôn phải đúng đối với trạng thái dữ liệu hợp lệ. Bất biến giúp nối định nghĩa toán học với mã nguồn và là cơ sở để chứng minh từng thao tác bảo toàn tính đúng đắn.

## 10. Chứng minh toán học, kiểm thử và giới hạn của chương trình

Chứng minh toán học và kiểm thử chương trình trả lời những câu hỏi khác nhau.

- Chứng minh dựa trên định nghĩa, giả thiết và lập luận logic để xác lập một tính chất cho mọi trường hợp thuộc phạm vi đã nêu.
- Kiểm thử chạy chương trình trên một số đầu vào cụ thể để phát hiện lỗi trong cài đặt.
- Phân tích biểu diễn xác định phạm vi đầu vào mà chương trình có thể xử lý đúng, cùng giới hạn về số học, bộ nhớ và tài nguyên.

Quy nạp toán học là một công cụ để chứng minh mệnh đề theo kích thước cấu trúc hoặc số bước: chứng minh trường hợp cơ sở, giả sử mệnh đề đúng tại `n`, rồi chứng minh nó đúng tại `n + 1`. Khi phân tích một thuật toán xử lý dãy có `n` phần tử, quy nạp có thể giúp xác lập tính chất cho mọi `n` thuộc phạm vi mô hình. Sau đó vẫn cần kiểm tra cài đặt có giới hạn về độ dài mảng, chỉ số và kiểu dữ liệu hay không.

Ví dụ, có thể chứng minh thuật toán tìm phần tử lớn nhất trong một mảng không rỗng bằng cách dùng bất biến: sau khi duyệt `i` phần tử đầu tiên, biến `max` lưu giá trị lớn nhất trong đoạn đã duyệt. Tuy nhiên, nếu dữ liệu đầu vào được đọc vào kiểu số có miền quá hẹp, giá trị có thể đã bị sai trước khi thuật toán bắt đầu. Chứng minh thuật toán trên mô hình số nguyên không tự động chứng minh bước đọc và biểu diễn dữ liệu là chính xác.

Vì vậy, một lập luận đúng đắn cho chương trình cần nêu rõ tiền điều kiện, miền dữ liệu, quy ước biểu diễn, tính chất của thuật toán và hậu điều kiện. Với các kiểu số hữu hạn, cần xét cả tràn số, làm tròn và giá trị đặc biệt. Với cấu trúc dữ liệu, cần xét dữ liệu thiếu, trùng lặp, thứ tự và tính nhất quán của các liên kết.

## 11. Quy trình chuyển từ mô hình sang biểu diễn

Khi giải một bài toán, có thể thực hiện lần lượt các bước sau:

1. **Xác định ý nghĩa bài toán:** mô tả thực thể, dữ liệu đầu vào, kết quả và các quy tắc trong ngôn ngữ miền bài toán.
2. **Xây dựng mô hình:** chọn tập hợp, hàm, quan hệ, đồ thị hoặc cấu trúc toán học phù hợp; ghi rõ miền xác định và các ràng buộc.
3. **Liệt kê thao tác cần hỗ trợ:** cần tìm kiếm, thêm, xóa, duyệt, so sánh, tính toán hay truy vấn quan hệ nào?
4. **Chọn biểu diễn:** cân nhắc kiểu dữ liệu và cấu trúc lưu trữ theo miền giá trị, thao tác chủ yếu, thời gian và bộ nhớ.
5. **Định nghĩa bất biến:** nêu điều kiện để một trạng thái dữ liệu đại diện đúng cho một đối tượng trong mô hình.
6. **Kiểm tra giới hạn:** xem xét miền số, độ chính xác, kích thước đầu vào, dữ liệu thiếu và trường hợp biên.
7. **Đối chiếu thao tác với mô hình:** chứng minh hoặc lập luận rằng các thao tác cài đặt bảo toàn ngữ nghĩa; bổ sung kiểm thử cho những trường hợp quan trọng.

Không nên chọn cấu trúc dữ liệu chỉ vì nó quen thuộc. Cấu trúc cần phù hợp với mô hình và các thao tác mà bài toán thực sự yêu cầu.

## 12. Những nhầm lẫn thường gặp

**Cho rằng thứ tự lưu trữ luôn là thứ tự toán học.** Một mảng có vị trí từ `0` đến `n-1`, nhưng tập hợp toán học không có thứ tự mặc định. Nếu thứ tự quan trọng, mô hình phải thể hiện đó là dãy, bộ có thứ tự hoặc một cấu trúc tương ứng.

**Cho rằng kiểu dữ liệu có cùng tên với đối tượng toán học thì có cùng miền giá trị.** `int` không đồng nhất với `ℤ`; `double` không đồng nhất với tập số thực `ℝ`. Tên gọi gợi liên tưởng nhưng miền biểu diễn và quy tắc phép toán có giới hạn cụ thể.

**Cho rằng cấu trúc lưu trữ tự bảo đảm mọi tính chất của mô hình.** Một danh sách không tự trở thành tập hợp; một `Map` không tự trở thành hàm toàn phần; một ma trận không tự bảo đảm tính đối xứng của đồ thị vô hướng. Chương trình phải duy trì các bất biến tương ứng.

**Cho rằng kiểm thử một số ví dụ là chứng minh tính đúng đắn.** Kiểm thử hữu ích để phát hiện lỗi, nhưng không thay thế chứng minh cho mọi đầu vào trong miền. Ngược lại, chứng minh trên mô hình cũng cần được nối với mã nguồn và giới hạn của biểu diễn.

**Bỏ qua chi phí của biểu diễn.** Hai cách cài đặt có thể cho kết quả giống nhau nhưng có thời gian và bộ nhớ khác nhau đáng kể. Phân tích thuật toán phải gắn với cấu trúc dữ liệu thực tế.

## 13. Tự kiểm tra

1. Tập hợp toán học `{a,b,c}` được lưu bằng mảng `[c,a,b]`. Việc đổi thứ tự mảng có làm thay đổi tập hợp được biểu diễn không? Vì sao?
2. Một bài toán yêu cầu tính toán trên mọi số nguyên, nhưng chương trình dùng `int`. Cần nêu những giới hạn nào trước khi xem cài đặt là phù hợp?
3. Khi dùng `Map` để biểu diễn hàm toàn phần `f: A → B`, điều kiện nào cần được bảo đảm đối với các khóa trong `A`?
4. Với một đồ thị thưa, vì sao danh sách kề thường tiết kiệm bộ nhớ hơn ma trận kề?
5. Một thuật toán đã được chứng minh đúng trên số nguyên toán học. Vì sao vẫn cần kiểm tra kiểu số và phép toán trong chương trình?

**Gợi ý trả lời:**

1. Không. Tập hợp không phụ thuộc thứ tự liệt kê; mảng chỉ là một cách lưu trữ. Cần bảo đảm không có phần tử trùng nếu mảng được dùng như tập hợp.
2. Cần xác định miền đầu vào và giá trị trung gian, kiểm tra nguy cơ tràn số, rồi chọn kiểu đủ rộng hoặc kiểu số nguyên độ dài tùy ý.
3. Mỗi khóa thuộc `A` phải có đúng một giá trị tương ứng trong `B`; chương trình cần phân biệt rõ khóa bị thiếu với một giá trị hợp lệ.
4. Danh sách kề lưu các cạnh hiện có, thường cần bộ nhớ `O(|V|+|E|)`, trong khi ma trận kề cần `O(|V|²)` ô.
5. Vì kiểu dữ liệu máy tính có miền hữu hạn và quy tắc số học riêng. Tràn số hoặc sai số làm tròn có thể khiến chương trình không còn thực hiện đúng phép toán của mô hình.

## Kết luận

Mô hình toán học xác định bài toán có ý nghĩa gì; biểu diễn trên máy tính biến mô hình thành dữ liệu và thao tác hữu hạn. Một chương trình đúng cần duy trì mối liên hệ giữa hai lớp: dữ liệu phải đại diện đúng đối tượng, thao tác phải bảo toàn các quy tắc của mô hình và kết quả phải được diễn giải chính xác. Khi luôn làm rõ mối liên hệ này, ta có cơ sở vững chắc để chọn cấu trúc dữ liệu, phân tích độ phức tạp và chứng minh tính đúng đắn của thuật toán.
