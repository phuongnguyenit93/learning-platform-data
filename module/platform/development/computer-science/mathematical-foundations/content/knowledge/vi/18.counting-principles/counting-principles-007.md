# Phân biệt thứ tự có ý nghĩa với thứ tự không có ý nghĩa

Hai cách chọn cùng những phần tử có thể là hai kết quả khác nhau, hoặc chỉ là hai cách mô tả cùng một kết quả. Sự khác biệt phụ thuộc điều mà bài toán muốn ghi nhận.

Ví dụ, chọn An và Bình vào một nhóm không phân vai trò tạo cùng một nhóm dù gọi tên ai trước. Nhưng phân công An làm trưởng nhóm và Bình làm phó nhóm khác với phân công ngược lại. Trước khi dùng công thức đếm, ta phải xác định hai kết quả đó được xem là giống hay khác nhau.

Trong khoa học máy tính, điều này xuất hiện ở chuỗi ký tự, lịch thực hiện công việc, nhóm đối tượng, cạnh của đồ thị, cấu hình có tên trường và biểu diễn dữ liệu chuẩn hóa. Bài học này tập trung vào quy tắc phân biệt kết quả, rồi mới lựa chọn công cụ đếm phù hợp.

Sau bài học này, bạn có thể:

- Dùng phép đổi chỗ để kiểm tra ý nghĩa của thứ tự hoặc vai trò.
- Phân biệt thứ tự thao tác chọn với thứ tự được giữ trong kết quả cuối.
- Giải thích quan hệ giữa chỉnh hợp và tổ hợp khi không lặp.
- Nhận ra vì sao có lặp không cho phép chia tùy ý cho giai thừa.
- Xử lý những tình huống chỉ có một phần vai trò hoặc vị trí có ý nghĩa.

## 1. Một phép thử: đổi chỗ có tạo kết quả mới không?

Giả sử một kết quả được viết là \((a,b)\). Hãy xét \((b,a)\).

- Nếu đổi chỗ làm thay đổi thông tin mà bài toán quan tâm, hai kết quả khác nhau.
- Nếu đổi chỗ chỉ làm thay đổi cách viết, còn kết quả theo yêu cầu vẫn như cũ, hai biểu diễn cần được tính là một.

### Ví dụ có thứ tự

- Mã `AB` và `BA`: ký tự ở từng vị trí khác nhau.
- Công việc A trước B và B trước A: lịch thực hiện khác nhau.
- Cạnh đi từ A đến B và cạnh đi từ B đến A: nguồn và đích khác nhau.
- Trưởng nhóm A, phó nhóm B và trưởng nhóm B, phó nhóm A: vai trò khác nhau.

### Ví dụ không xét thứ tự

- Nhóm gồm A và B, không phân vai trò.
- Cạnh vô hướng nối A với B.
- Một tập tính năng được bật, nếu chỉ quan tâm thành viên của tập đó.

Phép thử phải dựa trên nghĩa của đầu ra, không chỉ dựa trên cách câu văn liệt kê tên các phần tử.

## 2. Thứ tự thao tác khác với thứ tự của kết quả

Cùng một quá trình “rút hai thẻ liên tiếp” có thể dẫn tới hai bài đếm khác nhau.

### 2.1. Ghi lại thẻ thứ nhất và thẻ thứ hai

Nếu kết quả là:

$$
(\text{thẻ thứ nhất},\text{thẻ thứ hai}),
$$

thì rút A rồi B khác với rút B rồi A. Kết quả là một bộ có thứ tự.

### 2.2. Chỉ giữ tập hai thẻ sau khi rút

Nếu chỉ quan tâm hai thẻ nào đã được lấy, không giữ thông tin ai được rút trước, thì hai quá trình trên tạo cùng tập \(\{A,B\}\).

Quá trình vật lý vẫn diễn ra theo thời gian, nhưng thứ tự đó không còn là một phần của đầu ra cần đếm.

### 2.3. Không tự chọn cách hiểu chỉ để hợp công thức

Ta không được quyết định bỏ thứ tự chỉ vì công thức không xét thứ tự dễ dùng hơn. Quy tắc phân biệt kết quả phải được xác định từ yêu cầu bài toán trước khi tính.

Một mô tả đầy đủ nên nói rõ:

- Có những phần tử hoặc giá trị nào để chọn?
- Mỗi kết quả gồm bao nhiêu phần tử hoặc vị trí?
- Có cho phép lặp lại không?
- Vị trí, vai trò hoặc thứ tự chọn có được lưu trong đầu ra không?

## 3. Không lặp: bộ có thứ tự và tập con

Có \(n\) đối tượng phân biệt, chọn \(k\) đối tượng khác nhau, với \(0\le k\le n\).

### 3.1. Nếu thứ tự có ý nghĩa

Kết quả là bộ:

$$
(x_1,x_2,\ldots,x_k),
$$

với các thành phần đôi một khác nhau.

Vị trí đầu có \(n\) lựa chọn, vị trí thứ hai còn \(n-1\), và tiếp tục như vậy. Số bộ là:

$$
P(n,k)=n(n-1)\cdots(n-k+1)
=\frac{n!}{(n-k)!}.
$$

Đây thường được gọi là số chỉnh hợp không lặp. Ký hiệu có thể khác nhau giữa các tài liệu; ý nghĩa của đối tượng được đếm mới là điều cần giữ nhất quán.

### 3.2. Nếu thứ tự không có ý nghĩa

Kết quả là tập con \(k\) phần tử. Mỗi tập con gồm \(k\) đối tượng phân biệt có đúng \(k!\) cách sắp vào \(k\) vị trí.

Do đó:

$$
\binom nk=\frac{P(n,k)}{k!}
=\frac{n!}{k!(n-k)!}.
$$

Đây là số tổ hợp, tức số tập con \(k\) phần tử của tập \(n\) phần tử.

### 3.3. Vì sao phép chia cho k! hợp lệ?

Gọi \(X\) là tập các bộ có thứ tự gồm \(k\) phần tử phân biệt. Gọi \(S\) là tập các nhóm \(k\) phần tử không xét thứ tự.

Ánh xạ bỏ thứ tự là:

$$
\pi(x_1,\ldots,x_k)=\{x_1,\ldots,x_k\}.
$$

Mọi nhóm trong \(S\) đều có biểu diễn trong \(X\). Quan trọng hơn, **mỗi nhóm đều có đúng cùng một số biểu diễn là \(k!\)**. Vì vậy:

$$
|X|=k!\,|S|.
$$

Đó là chứng minh của phép chia. Không phải cứ nhìn thấy “không xét thứ tự” là được chia một số đếm bất kỳ cho \(k!\).

### Ví dụ với ba tên

Từ \(\{A,B,C\}\), chọn hai phần tử khác nhau:

| Có thứ tự | Nhóm không thứ tự tương ứng |
| --- | --- |
| AB, BA | \(\{A,B\}\) |
| AC, CA | \(\{A,C\}\) |
| BC, CB | \(\{B,C\}\) |

Có 6 bộ và 3 nhóm. Mỗi nhóm có đúng \(2!=2\) bộ đại diện.

## 4. Có lặp: không thể luôn chia cho k!

Giả sử bảng lựa chọn chỉ có hai giá trị A, B và cần chọn ba lần, cho phép lặp.

### 4.1. Thứ tự có ý nghĩa

Các chuỗi độ dài 3 là:

```text
AAA, AAB, ABA, ABB, BAA, BAB, BBA, BBB
```

Có \(2^3=8\) chuỗi.

### 4.2. Thứ tự không có ý nghĩa nhưng số lần xuất hiện vẫn có ý nghĩa

Các kết quả là:

```text
AAA, AAB, ABB, BBB
```

Ở đây `AAB` đại diện cho kết quả có hai A và một B, không phải một chuỗi có thứ tự bắt buộc. Ta có thể viết bằng vector số lượng:

$$
(3,0),\quad(2,1),\quad(1,2),\quad(0,3).
$$

Có 4 kết quả.

### 4.3. Số biểu diễn của từng kết quả không bằng nhau

| Kết quả bỏ thứ tự | Các chuỗi có thứ tự biểu diễn nó | Số biểu diễn |
| --- | --- | --- |
| Ba A | AAA | 1 |
| Hai A, một B | AAB, ABA, BAA | 3 |
| Một A, hai B | ABB, BAB, BBA | 3 |
| Ba B | BBB | 1 |

Không có một hệ số đếm trùng chung bằng \(3!\). Thực tế \(8/6\) còn không phải số nguyên.

Với một kết quả có tổng cộng \(k\) vị trí, trong đó các loại xuất hiện lần lượt \(m_1,\ldots,m_r\) lần, số cách sắp xếp phân biệt của **riêng kết quả đó** là:

$$
\frac{k!}{m_1!m_2!\cdots m_r!},
\qquad m_1+\cdots+m_r=k.
$$

Số này thay đổi theo các \(m_i\). Ví dụ, `AAB` có \(3!/2!=3\) cách, còn `AAA` có \(3!/3!=1\) cách.

### 4.4. Bốn mô hình cơ bản

Với \(n\ge1\), \(k\ge0\):

| Thứ tự | Có cho phép lặp? | Cấu trúc kết quả | Số lượng |
| --- | --- | --- | --- |
| Có ý nghĩa | Không | Bộ \(k\) phần tử khác nhau | \(n!/(n-k)!\), nếu \(k\le n\) |
| Không có ý nghĩa | Không | Tập con \(k\) phần tử | \(\binom nk\) |
| Có ý nghĩa | Có | Chuỗi độ dài \(k\) trên \(n\) giá trị | \(n^k\) |
| Không có ý nghĩa | Có | Số lượng của từng loại, tổng bằng \(k\) | \(\binom{n+k-1}{k}\) |

Ở hai dòng không lặp, nếu \(k>n\), số kết quả là 0.

Công thức dòng cuối có thể hiểu qua các số nguyên không âm \(m_1+\cdots+m_n=k\). Viết \(k\) dấu sao và \(n-1\) vạch ngăn để chia sao cho từng loại; số vị trí để đặt \(k\) sao trong tổng \(n+k-1\) vị trí là \(\binom{n+k-1}{k}\). Đây là cách đếm theo số lượng từng loại, không phải lấy \(n^k\) chia cho \(k!\).

## 5. Danh tính và giá trị phải được phân biệt

Có ba thẻ vật lý mang định danh `A1`, `A2`, `B1`. Hai thẻ đầu đều in chữ A, thẻ cuối in chữ B. Chọn hai thẻ, không xét thứ tự.

### Nếu đếm theo danh tính thẻ

Có ba nhóm:

$$
\{A1,A2\},\quad\{A1,B1\},\quad\{A2,B1\}.
$$

### Nếu chỉ quan sát các chữ in trên thẻ

Các kết quả nhìn thấy là:

```text
AA, AB
```

Hai nhóm vật lý khác nhau có thể cùng tạo kết quả `AB`. Nhưng `AA` chỉ được tạo bởi một nhóm vật lý. Không có một hệ số chung để chuyển 3 nhóm vật lý thành số loại chữ quan sát được bằng phép chia đơn giản.

Câu hỏi “thứ tự có ý nghĩa không?” cần đi cùng câu hỏi “các đối tượng được phân biệt bằng danh tính nào?”. Hai vật trông giống nhau không tự động là cùng một đối tượng trong mô hình.

## 6. Vai trò chỉ có ý nghĩa một phần

Không phải bài toán nào cũng thuộc hai cực “mọi vị trí đều khác vai trò” hoặc “không có vị trí nào khác vai trò”.

Có 5 người phân biệt, cần chọn 3 người.

### 6.1. Chỉ chọn nhóm

Không phân vai trò:

$$
\binom53=10.
$$

### 6.2. Chọn nhóm và một trưởng nhóm

Ba thành viên không có thứ tự, nhưng một người có vai trò trưởng nhóm.

Cách thứ nhất: chọn nhóm rồi chọn trưởng nhóm trong nhóm đó:

$$
\binom53\cdot3=30.
$$

Cách thứ hai: chọn trưởng nhóm trước, rồi chọn hai thành viên từ bốn người còn lại:

$$
5\binom42=30.
$$

Hai cách cùng đếm một đối tượng: một nhóm ba người kèm một thành viên được đánh dấu là trưởng nhóm.

### 6.3. Ba vai trò đều khác nhau

Nếu cần trưởng nhóm, người viết mã và người kiểm tra là ba người khác nhau, mỗi vị trí mang ý nghĩa riêng:

$$
P(5,3)=5\cdot4\cdot3=60.
$$

| Yêu cầu | Số kết quả |
| --- | --- |
| Nhóm 3 người | 10 |
| Nhóm 3 người, có một trưởng nhóm | 30 |
| Ba người giữ ba vai trò phân biệt | 60 |

Trong trường hợp có một trưởng nhóm, đổi chỗ hai thành viên thường không tạo kết quả mới, nhưng đổi trưởng nhóm với một thành viên thường có tạo kết quả mới.

Đẳng thức tổng quát:

$$
\binom nk k=n\binom{n-1}{k-1}
\qquad(1\le k\le n)
$$

được giải thích bằng hai cách chọn một nhóm \(k\) người có một trưởng nhóm. Đây cũng là một ví dụ về chứng minh bằng cách đếm cùng một tập theo hai quy trình.

## 7. Có vị trí nhưng không có điểm bắt đầu cố định

Xét bốn người phân biệt ngồi quanh một bàn tròn.

### 7.1. Ghế có nhãn cố định

Nếu ghế mang các nhãn 1, 2, 3, 4, mỗi người gắn với một vị trí cụ thể. Có:

$$
4!=24
$$

cách xếp.

### 7.2. Chỉ quan tâm thứ tự quanh vòng, phép quay được xem là giống nhau

Nếu các ghế không có nhãn và quay toàn bộ cách xếp không tạo kết quả mới, mỗi cách xếp theo vòng có 4 biểu diễn khi gắn một điểm bắt đầu.

Có thể cố định An làm mốc, rồi xếp ba người còn lại theo chiều kim đồng hồ:

$$
3!=6
$$

cách. Tổng quát, với \(n\ge1\) người phân biệt và chỉ đồng nhất qua phép quay, số cách là \((n-1)!\).

### 7.3. Ảnh phản chiếu có được xem là giống nhau không?

Nếu đi theo chiều kim đồng hồ và ngược chiều kim đồng hồ vẫn là hai cách khác nhau, giữ kết quả 6 cho bốn người.

Nếu bài toán còn xem hai cách phản chiếu là cùng nhau, với bốn người phân biệt các cách được ghép thành từng cặp, còn 3 kết quả.

Không được tự loại ảnh phản chiếu chỉ vì hình dạng là hình tròn. Việc đồng nhất phép quay và việc đồng nhất phản chiếu là hai quy tắc khác nhau phải được nêu rõ.

Ví dụ này cho thấy thứ tự có thể có ý nghĩa nhưng điểm bắt đầu không có ý nghĩa. Khi ấy, không thể xem kết quả đơn giản là một nhóm không thứ tự.

## 8. Ví dụ trong khoa học máy tính

### 8.1. Cạnh có hướng và cạnh vô hướng

Giả sử có \(n\) đỉnh phân biệt, không cho phép khuyên nối một đỉnh với chính nó.

- Cạnh có hướng là cặp \((u,v)\), với \(u\ne v\). Nguồn và đích có vai trò khác nhau, nên có \(n(n-1)\) cạnh có thể có.
- Cạnh vô hướng là tập \(\{u,v\}\), với hai đỉnh khác nhau, nên có \(\binom n2\) cạnh có thể có.

Với 4 đỉnh, hai số lượng lần lượt là 12 và 6.

Đối tượng cạnh có hướng giữ thứ tự hai đầu mút. Nhưng nếu đếm một đồ thị bằng tập các cạnh của nó, thứ tự liệt kê các cạnh thường không tạo đồ thị mới. Ý nghĩa thứ tự có thể khác nhau ở các tầng cấu trúc.

### 8.2. Chuỗi nhị phân có đúng k ký tự 1

Một chuỗi nhị phân độ dài \(n\) là đối tượng có vị trí. Chẳng hạn `1100` và `0011` là hai chuỗi khác nhau.

Tuy nhiên, số chuỗi có đúng \(k\) ký tự 1 là:

$$
\binom nk.
$$

Lý do: chọn **tập \(k\) vị trí** đặt số 1, rồi mọi vị trí còn lại đặt số 0. Một tập vị trí xác định duy nhất một chuỗi và ngược lại.

Dùng công thức tổ hợp không có nghĩa là thứ tự của chuỗi ban đầu không quan trọng. Công thức đang đếm một cấu trúc trung gian có liên hệ một-một với chuỗi.

### 8.3. Đường đi trên lưới

Một đường đi gồm hai bước phải R và hai bước lên U có thể là `RRUU`, `RURU`, `UURR`, … Những thứ tự này tạo đường đi khác nhau.

Ta có thể đếm bằng cách chọn hai trong bốn vị trí để đặt U:

$$
\binom42=6.
$$

Nếu chỉ giữ “hai R và hai U” như một bộ số lượng không có thứ tự, ta chỉ có một kết quả và đã mất thông tin đường đi.

### 8.4. Cấu hình có tên trường

Hai cách viết:

```text
mode = test
cache = true
```

và:

```text
cache = true
mode = test
```

có thể biểu diễn cùng một cấu hình nếu định dạng và ứng dụng xác định ý nghĩa bằng tên trường, không phụ thuộc thứ tự dòng.

Ngược lại, một danh sách lệnh được thực hiện theo thứ tự thường thay đổi hành vi khi đổi vị trí. Không nên áp dụng việc sắp xếp để bỏ trùng cho mọi dữ liệu chỉ vì cách biểu diễn đều là các dòng văn bản.

## 9. Biểu diễn chuẩn để tránh sinh trùng

Khi các đối tượng không xét thứ tự và có định danh cố định, có thể chọn một cách biểu diễn chuẩn: luôn viết các định danh theo thứ tự tăng dần.

Ví dụ, các bộ `BA`, `AB` cùng được chuẩn hóa thành `AB` nếu đang đếm nhóm. Các bộ `CAB`, `ABC`, `BCA` cùng được chuẩn hóa thành `ABC`.

Nhưng nếu đang đếm mật khẩu, phép sắp xếp ký tự sẽ làm mất thông tin và gộp những mật khẩu khác nhau. Biểu diễn chuẩn chỉ hợp lệ khi nó giữ nguyên quy tắc tương đương của bài toán.

### Sinh trực tiếp nhóm không lặp

Giả sử `items` gồm \(n\) đối tượng phân biệt theo một thứ tự cố định. Có thể sinh nhóm \(k\) phần tử bằng cách chỉ chọn các chỉ số tăng dần:

```text
function enumerateGroups(start, chosen):
    if length(chosen) == k:
        emit chosen
        return

    for i = start to n - 1:
        chosen.append(items[i])
        enumerateGroups(i + 1, chosen)
        chosen.removeLast()
```

Lời gọi đầu là `enumerateGroups(0, emptyList)`.

Mỗi nhóm có đúng một cách viết với chỉ số tăng dần, nên không cần sinh mọi hoán vị rồi bỏ trùng. Nếu \(k=0\), thủ tục xuất đúng một nhóm rỗng.

Quy tắc `i + 1` cấm dùng lại một đối tượng và tránh quay về các chỉ số nhỏ hơn. Nó là một phần của mô hình không lặp, không phải chi tiết có thể tùy ý thay đổi.

## 10. Cách suy luận qua các lớp biểu diễn

Ta có thể mô tả việc bỏ thứ tự bằng quan hệ tương đương:

$$
x\sim y
\quad\Longleftrightarrow\quad
x,y\text{ biểu diễn cùng kết quả theo yêu cầu bài toán}.
$$

Ví dụ, với bộ ba phần tử phân biệt và bỏ toàn bộ thứ tự, các hoán vị `ABC`, `ACB`, `BAC`, `BCA`, `CAB`, `CBA` thuộc một lớp.

Đếm kết quả cuối nghĩa là đếm số lớp, không nhất thiết là đếm số biểu diễn. Nếu mỗi lớp có cùng kích thước \(r\), ta được:

$$
\text{số lớp}=\frac{\text{số biểu diễn}}r.
$$

Nếu các lớp có kích thước khác nhau, phép chia bằng một hệ số chung không còn được bảo đảm. Tình huống có giá trị lặp ở phần trước chính là một ví dụ.

Đây là một cách kiểm tra tổng quát cho mọi ý tưởng “đếm có thứ tự trước rồi chia”: phải chỉ ra được mỗi kết quả cuối có bao nhiêu biểu diễn và số đó có thực sự giống nhau cho mọi kết quả hay không.

## 11. Trường hợp biên và những nhầm lẫn thường gặp

### 11.1. Chọn 0 phần tử

Có đúng một bộ rỗng, một tập rỗng và một vector số lượng toàn 0. Với các miền phù hợp:

$$
P(n,0)=1,\qquad\binom n0=1.
$$

Đây không phải “không có cách nào”; có một cách là không chọn phần tử nào.

Nếu không có giá trị nào để chọn và \(k>0\), số kết quả là 0. Các công thức trong bảng bốn mô hình đã giả sử \(n\ge1\); không nên thay \(n=0\) vào mọi biểu thức mà không kiểm tra miền.

### 11.2. Chọn quá nhiều khi cấm lặp

Nếu \(k>n\), không thể chọn \(k\) đối tượng phân biệt từ \(n\) đối tượng, nên có 0 kết quả. Công thức giai thừa \(n!/(n-k)!\) cần miền \(k\le n\); không định nghĩa giai thừa âm để ép dùng công thức.

### 11.3. “Chọn” không tự động nghĩa là bỏ thứ tự

“Chọn mật khẩu”, “chọn lịch”, “chọn người cho các vai trò” đều có thể giữ thông tin vị trí hoặc vai trò. Động từ trong câu chưa đủ để quyết định công thức.

### 11.4. Có tổ hợp trong lời giải không tự động nghĩa là đối tượng không có thứ tự

Chuỗi nhị phân và đường đi trên lưới có thứ tự, nhưng có thể đếm bằng việc chọn tập vị trí. Cần hiểu ánh xạ giữa cấu trúc được đếm và đối tượng cuối thay vì chỉ nhận diện ký hiệu.

### 11.5. Có vòng tròn không tự động nghĩa là chia thêm cho 2

Phép quay và phản chiếu là hai loại đồng nhất khác nhau. Muốn chia cho số phép đối xứng, còn phải kiểm tra chúng tạo bao nhiêu biểu diễn của mỗi kết quả, đặc biệt khi các giá trị có thể lặp.

## 12. Bài tập tự kiểm tra

### Bài 1 — Nhóm và vai trò

Từ 6 người phân biệt, có bao nhiêu cách chọn một nhóm 2 người không phân vai trò? Có bao nhiêu cách chọn trưởng nhóm và phó nhóm là hai người khác nhau?

### Bài 2 — Bốn mô hình

Có 4 giá trị phân biệt, cần chọn tổng cộng 3 lần. Tính số kết quả trong bốn trường hợp: có thứ tự/không thứ tự, cho lặp/không lặp.

### Bài 3 — Nhóm có một trưởng nhóm

Từ 6 người, chọn 3 người và chỉ định một trưởng nhóm. Đếm bằng hai cách và giải thích đối tượng của mỗi cách.

### Bài 4 — Chuỗi nhưng dùng tổ hợp

Có bao nhiêu chuỗi nhị phân độ dài 5 có đúng hai ký tự 1? Vì sao việc dùng \(\binom52\) không có nghĩa là gộp mọi thứ tự của chuỗi thành một kết quả?

### Bài 5 — Ba kiểu xếp quanh bàn

Có 4 người phân biệt. So sánh số cách xếp khi ghế có nhãn, khi chỉ đồng nhất phép quay, và khi đồng nhất cả phép quay lẫn phản chiếu.

### Bài 6 — Chữ lặp

Có bao nhiêu cách sắp xếp phân biệt của ba chữ A, A, B? Hãy liệt kê và giải thích vì sao không có \(3!\) chuỗi khác nhau.

### Bài 7 — Danh tính và giá trị

Chọn hai trong ba thẻ `A1`, `A2`, `B1`, không xét thứ tự. Có bao nhiêu nhóm theo định danh? Có bao nhiêu kết quả nếu chỉ quan sát chữ A hoặc B in trên thẻ?

### Bài 8 — Kiểm tra phép chia

Một người đếm mọi chuỗi độ dài 3 trên \(\{A,B\}\), rồi chia cho \(3!\) để lấy số kết quả không xét thứ tự. Hãy nêu điều kiện của phép chia bị vi phạm và cho đáp án đúng.

### Gợi ý và đáp án

**Bài 1.** Nhóm không vai trò có \(\binom62=15\) cách. Hai vai trò phân biệt có \(6\cdot5=30\) cách. Mỗi nhóm hai người tạo hai cách gán vai trò.

**Bài 2.**

| Trường hợp | Số kết quả |
| --- | --- |
| Có thứ tự, không lặp | \(4\cdot3\cdot2=24\) |
| Không thứ tự, không lặp | \(\binom43=4\) |
| Có thứ tự, có lặp | \(4^3=64\) |
| Không thứ tự, có lặp | \(\binom63=20\) |

Hai lựa chọn “có thứ tự?” và “có lặp?” là hai chiều độc lập của mô hình.

**Bài 3.** Chọn nhóm trước rồi trưởng nhóm: \(\binom63\cdot3=20\cdot3=60\). Chọn trưởng nhóm trước rồi hai thành viên còn lại: \(6\binom52=6\cdot10=60\). Đối tượng cuối đều là nhóm ba người với đúng một người được đánh dấu làm trưởng nhóm.

**Bài 4.** Có \(\binom52=10\) chuỗi. Ta chọn tập hai vị trí của số 1. Các tập vị trí khác nhau tạo chuỗi khác nhau, nên thông tin vị trí vẫn được giữ đầy đủ.

**Bài 5.** Ghế có nhãn: 24. Chỉ đồng nhất phép quay: 6. Đồng nhất thêm phản chiếu: 3. Mỗi kết luận dựa trên một quy tắc phân biệt kết quả khác nhau.

**Bài 6.** Các chuỗi là `AAB`, `ABA`, `BAA`, tổng cộng 3. Đổi chỗ hai bản sao A không tạo chuỗi ký tự mới, nên \(3!/2!=3\).

**Bài 7.** Có 3 nhóm định danh: \(\{A1,A2\}\), \(\{A1,B1\}\), \(\{A2,B1\}\). Chỉ quan sát chữ thì có 2 kết quả: `AA`, `AB`.

**Bài 8.** Các lớp biểu diễn không cùng kích thước: `AAA` có một chuỗi đại diện, còn kết quả hai A và một B có ba chuỗi đại diện. Không thể chia chung cho \(3!\). Có 4 kết quả không xét thứ tự: ba A; hai A một B; một A hai B; ba B.

## 13. Những ý chính cần nhớ

- Thứ tự có ý nghĩa khi đổi vị trí hoặc đổi vai trò làm thay đổi kết quả mà bài toán quan tâm.
- Thứ tự của thao tác chọn không nhất thiết được giữ trong đầu ra. Hãy mô tả kết quả cuối trước khi dùng công thức.
- Khi không lặp, mỗi nhóm \(k\) phần tử phân biệt có đúng \(k!\) bộ có thứ tự đại diện, nên có thể chuyển từ chỉnh hợp sang tổ hợp bằng phép chia đó.
- Khi có giá trị lặp hoặc có quy tắc đồng nhất khác, số biểu diễn có thể thay đổi theo kết quả; cần kiểm tra trước khi chia.
- Một số vai trò có thể phân biệt trong khi những thành viên khác không có thứ tự. Cần giữ đúng phần thông tin mà mô hình yêu cầu.
- Công thức tổ hợp cũng có thể đếm những đối tượng có thứ tự thông qua một mã hóa bằng tập vị trí; ký hiệu công thức không thay thế việc hiểu đối tượng.