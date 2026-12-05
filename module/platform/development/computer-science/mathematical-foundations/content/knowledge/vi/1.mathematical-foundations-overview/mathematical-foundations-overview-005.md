# Vai trò của logic, tập hợp, đếm và đồ thị

Khoa học máy tính nghiên cứu cách biểu diễn thông tin, mô tả hành vi và giải quyết vấn đề bằng các quy trình có thể thực thi. Để làm được điều đó một cách chính xác, ta cần một ngôn ngữ đủ chặt chẽ để nói điều gì đúng, những đối tượng nào đang được xét, có bao nhiêu khả năng và các đối tượng liên hệ với nhau ra sao. Logic, lý thuyết tập hợp, phép đếm và lý thuyết đồ thị cung cấp bốn công cụ nền tảng cho những câu hỏi ấy.

Bốn công cụ này thường xuất hiện cùng nhau. Logic diễn đạt điều kiện và tính đúng đắn. Tập hợp xác định miền đối tượng và nhóm các phần tử theo thuộc tính. Phép đếm đo kích thước không gian khả năng, từ đó hỗ trợ phân tích thuật toán và rủi ro tổ hợp. Đồ thị mô hình hóa các quan hệ giữa đối tượng, chẳng hạn đường đi, phụ thuộc, kết nối và luồng công việc. Khi phối hợp chúng, ta có thể chuyển một tình huống thực tế thành mô hình toán học, phân tích mô hình và giải thích vì sao một lời giải đáp ứng yêu cầu.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích được loại câu hỏi mà logic, tập hợp, phép đếm và đồ thị giúp trả lời trong khoa học máy tính.
- Biểu diễn điều kiện bằng mệnh đề, phép nối logic và lượng từ; đọc đúng ý nghĩa của kéo theo và phủ định lượng từ.
- Mô tả miền dữ liệu bằng tập hợp, sử dụng các phép toán tập hợp và phân biệt phần tử với tập con.
- Chọn quy tắc đếm phù hợp để tính số lựa chọn, số cấu hình hoặc kích thước của một không gian tìm kiếm.
- Mô hình hóa quan hệ bằng đồ thị, nhận diện đường đi, chu trình, tính liên thông và đồ thị có hướng không chu trình.
- Kết hợp bốn công cụ để phân tích một bài toán phần mềm, đặc biệt là bài toán điều kiện hợp lệ và phụ thuộc giữa các tác vụ.

## 1. Bốn câu hỏi nền tảng khi mô hình hóa vấn đề

Khi nhận một vấn đề, trước khi nghĩ đến cấu trúc dữ liệu hay thuật toán, hãy xác định bốn câu hỏi:

| Câu hỏi | Công cụ toán học | Kết quả mong muốn |
|---|---|---|
| Điều kiện nào đúng, khi nào một kết luận được suy ra? | Logic | Đặc tả rõ ràng, điều kiện và lập luận đúng đắn |
| Những đối tượng nào thuộc phạm vi đang xét? | Tập hợp | Miền dữ liệu, nhóm đối tượng và phép phân loại |
| Có bao nhiêu trường hợp hoặc cấu hình cần xét? | Phép đếm | Kích thước không gian tìm kiếm và ước lượng tăng trưởng |
| Các đối tượng phụ thuộc hoặc kết nối với nhau thế nào? | Đồ thị | Mô hình quan hệ, đường đi, thứ tự và cấu trúc mạng |

Ví dụ, một hệ thống xây dựng phần mềm có nhiều thành phần. Ta cần biết thành phần nào tồn tại trong dự án (tập hợp), điều kiện nào khiến một lần triển khai được xem là hợp lệ (logic), thành phần nào phải được xây dựng trước thành phần nào (đồ thị), và có bao nhiêu thứ tự xây dựng hợp lệ (phép đếm). Mỗi công cụ trả lời một phần của vấn đề; không công cụ nào thay thế hoàn toàn các công cụ còn lại.

## 2. Logic: diễn đạt điều kiện và suy luận

Logic hình thức nghiên cứu cách xác định giá trị đúng sai của phát biểu và cách suy ra kết luận từ các giả thiết. Trong lập trình, logic hiện diện trong biểu thức điều kiện, vòng lặp, kiểm tra đầu vào, đặc tả yêu cầu, bất biến và chứng minh thuật toán.

### 2.1. Mệnh đề và giá trị chân lý

Một **mệnh đề** là một phát biểu có thể xác định là đúng hoặc sai. Ví dụ:

- “Số 8 là số chẵn” là mệnh đề đúng.
- “Số 9 chia hết cho 2” là mệnh đề sai.
- “Hãy nhập mật khẩu” là câu yêu cầu, không phải mệnh đề.
- “Biến `x` lớn hơn 5” chỉ trở thành mệnh đề cụ thể sau khi giá trị của `x` được xác định; trước đó có thể xem đây là một vị từ chứa biến.

Trong logic mệnh đề cơ bản, ta ký hiệu các mệnh đề bằng \(P, Q, R\) và xét hai giá trị chân lý: đúng (True) và sai (False). Các phép nối logic cho phép tạo mệnh đề phức hợp.

| Phép nối | Ký hiệu | Ý nghĩa |
|---|---|---|
| Phủ định | \(\neg P\) | “Không phải P”; đảo giá trị chân lý của P |
| Hội | \(P \land Q\) | P và Q đều đúng |
| Tuyển | \(P \lor Q\) | Ít nhất một trong P, Q đúng; đây là phép “hoặc” bao hàm |
| Kéo theo | \(P \rightarrow Q\) | Nếu P đúng thì Q phải đúng |
| Tương đương | \(P \leftrightarrow Q\) | P và Q có cùng giá trị chân lý |

Với phép kéo theo, trường hợp duy nhất làm mệnh đề sai là P đúng nhưng Q sai. Nếu P sai, mệnh đề \(P \rightarrow Q\) được xem là đúng trong logic cổ điển. Điều này có thể lạ khi đọc ngôn ngữ tự nhiên, nhưng rất quan trọng khi viết điều kiện và chứng minh.

Bảng chân trị của phép kéo theo:

| P | Q | \(P \rightarrow Q\) |
|---|---|---|
| Sai | Sai | Đúng |
| Sai | Đúng | Đúng |
| Đúng | Sai | Sai |
| Đúng | Đúng | Đúng |

Ví dụ, phát biểu “Nếu người dùng đã xác thực thì yêu cầu được phép đi tiếp” có thể viết \(Authenticated \rightarrow Allowed\). Phát biểu này yêu cầu rằng mọi trường hợp đã xác thực đều phải được phép đi tiếp; nó không khẳng định rằng chỉ người đã xác thực mới có thể được phép đi tiếp. Muốn diễn đạt ý “được phép khi và chỉ khi đã xác thực”, ta cần quan hệ tương đương hoặc thêm điều kiện chiều ngược lại.

### 2.2. Thứ tự ưu tiên và các luật tương đương

Khi biểu thức có nhiều phép nối, dấu ngoặc giúp thể hiện ý định và tránh phụ thuộc vào quy ước ưu tiên. Chẳng hạn, hãy viết rõ `P AND (Q OR R)` nếu yêu cầu là P phải đúng cùng với ít nhất một trong Q hoặc R.

Một số luật thường dùng:

- **Luật phủ định kép:** \(\neg(\neg P) \equiv P\).
- **Luật De Morgan:** \(\neg(P \land Q) \equiv (\neg P \lor \neg Q)\), và \(\neg(P \lor Q) \equiv (\neg P \land \neg Q)\).
- **Luật giao hoán:** \(P \land Q \equiv Q \land P\); tương tự với phép tuyển.
- **Luật phân phối:** \(P \land (Q \lor R) \equiv (P \land Q) \lor (P \land R)\).

Luật De Morgan đặc biệt hữu ích khi chuyển đổi điều kiện phủ định. Ví dụ, phủ định của “tài khoản đang hoạt động và đã xác minh” là “tài khoản không hoạt động hoặc chưa xác minh”. Việc biến đổi chính xác giúp tránh lỗi khi viết nhánh `if`, bộ lọc dữ liệu hoặc điều kiện truy vấn.

### 2.3. Vị từ và lượng từ

Mệnh đề có thể chứa biến. Một biểu thức như \(Active(u)\) nói rằng người dùng \(u\) đang hoạt động. Nó là một **vị từ**; khi thay \(u\) bằng một đối tượng cụ thể trong miền xét, ta nhận được mệnh đề.

Hai lượng từ cơ bản là:

- \(\forall x\, P(x)\): với mọi x trong miền đang xét, P(x) đúng.
- \(\exists x\, P(x)\): tồn tại ít nhất một x trong miền đang xét sao cho P(x) đúng.

Ví dụ, nếu \(U\) là tập người dùng:

\[
\forall u \in U,\quad Admin(u) \rightarrow HasMFA(u)
\]

nghĩa là mọi người dùng có quyền quản trị đều phải bật xác thực đa yếu tố. Còn:

\[
\exists u \in U,\quad Locked(u)
\]

nghĩa là có ít nhất một người dùng đang bị khóa.

Phủ định lượng từ cần đổi lượng từ và phủ định vị từ:

\[
\neg(\forall x\,P(x)) \equiv \exists x\,\neg P(x)
\]

\[
\neg(\exists x\,P(x)) \equiv \forall x\,\neg P(x)
\]

Vì vậy, phủ định của “mọi quản trị viên đều bật MFA” là “có ít nhất một quản trị viên chưa bật MFA”, chứ không phải “mọi quản trị viên đều chưa bật MFA”. Đây là khác biệt quan trọng trong kiểm tra tuân thủ và truy vấn dữ liệu.

### 2.4. Logic trong đặc tả và chương trình

Một yêu cầu phần mềm thường có thể tách thành điều kiện trước, hành động và điều kiện sau. Ví dụ, thao tác chuyển tiền có thể được mô tả như sau:

- Điều kiện trước: người gửi đã xác thực, tài khoản đang hoạt động và số dư đủ lớn.
- Hành động: trừ tiền ở tài khoản gửi và cộng tiền ở tài khoản nhận.
- Điều kiện sau: số dư mới của người gửi giảm đúng số tiền chuyển; số dư người nhận tăng tương ứng; tổng tiền được bảo toàn nếu bỏ qua phí.

Biểu thức điều kiện trước có thể viết:

```text
authenticated AND accountActive AND (balance >= amount) AND (amount > 0)
```

Logic cũng giúp diễn đạt **bất biến**: thuộc tính phải luôn đúng ở những trạng thái được quy định. Ví dụ, với một hàng đợi FIFO, các phần tử phải được lấy ra theo thứ tự chúng được đưa vào. Với cấu trúc tập hợp biểu diễn các mã định danh duy nhất, không có hai phần tử trùng nhau theo quan hệ bằng đã chọn.

Khi kiểm chứng thuật toán, ta có thể dùng lập luận dạng “nếu đầu vào thỏa điều kiện A thì sau khi chạy thuật toán, kết quả thỏa điều kiện B”. Đây là nền tảng của đặc tả hình thức và chứng minh tính đúng đắn. Logic cho biết ta đang khẳng định điều gì; các phương pháp chứng minh cung cấp cách bảo vệ khẳng định ấy.

## 3. Tập hợp: xác định miền đối tượng và thao tác trên nhóm dữ liệu

Tập hợp là một nhóm các phần tử được xác định rõ. Trong toán học, một phần tử chỉ xuất hiện một lần trong tập hợp, không có khái niệm thứ tự mặc định. Ta viết \(x \in A\) để nói x thuộc A và \(x \notin A\) để nói x không thuộc A.

Ví dụ:

\[
A = \{1, 2, 3, 5\},\qquad 2 \in A,\qquad 4 \notin A
\]

Tập hợp có thể được liệt kê phần tử hoặc mô tả bằng tính chất:

\[
E = \{n \in \mathbb{Z} \mid n \text{ chia hết cho } 2\}
\]

Ở đây, E là tập các số nguyên chẵn. Ký hiệu phía sau dấu gạch đứng là điều kiện để một đối tượng được đưa vào tập.

### 3.1. Phần tử, tập con và tập rỗng

Ba khái niệm cần phân biệt:

- \(x \in A\): x là một phần tử của A.
- \(B \subseteq A\): mọi phần tử của B đều thuộc A; B là tập con của A.
- \(\varnothing\): tập rỗng, không chứa phần tử nào.

Ví dụ, nếu \(A = \{red, green, blue\}\), thì \(red \in A\), còn \(\{red, blue\} \subseteq A\). Tập \(\{red, blue\}\) là một tập con, không phải một phần tử của A trừ khi A được định nghĩa có chứa chính tập đó như một phần tử.

Hai tập bằng nhau khi chúng chứa đúng cùng các phần tử. Thứ tự liệt kê không làm thay đổi tập hợp: \(\{1,2,3\} = \{3,2,1\}\). Số phần tử của một tập hữu hạn A được gọi là lực lượng và ký hiệu \(|A|\).

### 3.2. Các phép toán tập hợp

Cho hai tập A và B:

- **Hợp** \(A \cup B\): phần tử thuộc A hoặc B hoặc cả hai.
- **Giao** \(A \cap B\): phần tử đồng thời thuộc A và B.
- **Hiệu** \(A \setminus B\): phần tử thuộc A nhưng không thuộc B.
- **Phần bù** \(A^c\): phần tử trong miền vũ trụ U nhưng không thuộc A.

Giả sử A là tập người dùng có quyền đọc tài liệu và B là tập người dùng có quyền sửa tài liệu. Khi đó:

- \(A \cap B\) là nhóm vừa đọc vừa sửa được.
- \(A \cup B\) là nhóm có ít nhất một trong hai quyền.
- \(A \setminus B\) là nhóm chỉ có quyền đọc trong hai quyền đang xét.

Phần bù chỉ có ý nghĩa khi miền vũ trụ U đã được xác định. “Không thuộc A” phải được hiểu là không thuộc A trong một phạm vi cụ thể, chẳng hạn tất cả người dùng đang hoạt động của hệ thống.

### 3.3. Tích Descartes và tập lũy thừa

Tích Descartes của A và B là tập các cặp có thứ tự:

\[
A \times B = \{(a,b) \mid a \in A, b \in B\}
\]

Nếu A có m phần tử và B có n phần tử thì:

\[
|A \times B| = |A|\,|B|
\]

Tích Descartes là nền tảng để định nghĩa quan hệ. Một quan hệ hai ngôi từ A đến B là một tập con của \(A \times B\). Chẳng hạn, quan hệ “người dùng được cấp vai trò” là tập các cặp (người dùng, vai trò) hợp lệ.

Tập lũy thừa \(\mathcal{P}(A)\) là tập gồm tất cả các tập con của A. Nếu A có n phần tử thì:

\[
|\mathcal{P}(A)| = 2^n
\]

Mỗi phần tử của A có hai lựa chọn độc lập: được chọn vào tập con hoặc không được chọn. Kết quả này nối trực tiếp lý thuyết tập hợp với phép đếm và giải thích vì sao số cấu hình có thể tăng rất nhanh.

### 3.4. Tập hợp trong khoa học máy tính

Tập hợp xuất hiện trong nhiều mô hình quen thuộc:

- **Miền giá trị:** kiểu dữ liệu có thể được hiểu là tập các giá trị hợp lệ. Ví dụ, kiểu trạng thái đơn hàng có thể chỉ gồm `PENDING`, `PAID`, `CANCELLED` và `SHIPPED`.
- **Lọc và phân loại:** tập người dùng hoạt động, tập đơn hàng quá hạn hoặc tập tệp được chia sẻ.
- **Loại bỏ trùng lặp:** cấu trúc dữ liệu set biểu diễn các giá trị duy nhất theo quy tắc so sánh đã chọn.
- **Quan hệ:** quan hệ giữa hai miền được biểu diễn bằng tập các cặp thuộc tích Descartes.
- **Đồ thị:** tập đỉnh V và tập cạnh E xác định những đối tượng nào tồn tại và chúng được nối với nhau ra sao.

Trong lập trình, cấu trúc `Set` thường hỗ trợ kiểm tra thành viên và phép hợp, giao, hiệu. Với bảng băm, kiểm tra thành viên thường có thời gian kỳ vọng gần \(O(1)\), nhưng trường hợp xấu có thể lớn hơn; với cấu trúc cây cân bằng, thao tác tìm kiếm thường có độ phức tạp \(O(\log n)\). Cấu trúc dữ liệu cụ thể là cách triển khai, còn tập hợp toán học là mô hình trừu tượng đứng phía sau.

Không nên đồng nhất tập hợp toán học với mọi cấu trúc dữ liệu mang tên “set”. Một số thư viện duy trì thứ tự chèn, một số dùng thứ tự so sánh, và một số dùng quy tắc bằng riêng. Khi mô hình hóa, cần xác định điều gì khiến hai phần tử được xem là giống nhau.

## 4. Phép đếm: đo số khả năng và quy mô tìm kiếm

Phép đếm tổ hợp trả lời câu hỏi có bao nhiêu cách tạo ra một cấu hình khi biết các lựa chọn và ràng buộc. Trong khoa học máy tính, số lượng trường hợp có thể quyết định thuật toán nào khả thi, kích thước dữ liệu cần lưu, số ca kiểm thử cần cân nhắc và mức độ khó của một bài toán.

### 4.1. Quy tắc cộng và quy tắc nhân

**Quy tắc cộng:** nếu một lựa chọn được thực hiện theo một trong các trường hợp loại trừ nhau, số cách là tổng số cách của từng trường hợp.

Nếu có 4 cách đăng nhập bằng phương thức A và 3 cách đăng nhập bằng phương thức B, đồng thời mỗi lần chỉ chọn một phương thức, thì có \(4 + 3 = 7\) lựa chọn.

**Quy tắc nhân:** nếu một cấu hình được tạo qua nhiều bước liên tiếp và mỗi bước có số lựa chọn tương ứng, số cấu hình là tích các số lựa chọn.

Ví dụ, một mã gồm 3 chữ số thập phân, mỗi vị trí có thể nhận từ 0 đến 9 và được phép lặp, có:

\[
10 \times 10 \times 10 = 10^3 = 1000
\]

khả năng. Nếu mã bắt buộc không lặp chữ số thì số khả năng là:

\[
10 \times 9 \times 8 = 720
\]

Điều kiện cho phép lặp hay không lặp làm thay đổi đáng kể kết quả.

### 4.2. Hoán vị và tổ hợp

Khi chọn r phần tử từ n phần tử, cần xác định thứ tự có quan trọng hay không.

**Hoán vị có thứ tự** (chọn r phần tử khác nhau và quan tâm thứ tự):

\[
P(n,r) = \frac{n!}{(n-r)!}
\]

**Tổ hợp không xét thứ tự**:

\[
\binom{n}{r} = \frac{n!}{r!(n-r)!}
\]

Ví dụ, chọn trưởng nhóm và phó nhóm từ 5 người là bài toán có thứ tự vì hai vai trò khác nhau: có \(5 \times 4 = 20\) cách. Chọn một nhóm gồm 2 người từ 5 người không phân vai là tổ hợp: có \(\binom{5}{2}=10\) cách.

Sai lầm phổ biến là dùng tổ hợp khi thứ tự thực sự quan trọng hoặc dùng hoán vị khi các thứ tự khác nhau không tạo ra cấu hình mới. Hãy hỏi: nếu đổi vị trí hai phần tử được chọn, kết quả có được xem là khác không?

### 4.3. Nguyên lý bao hàm – loại trừ

Khi hai nhóm có phần tử chung, cộng riêng kích thước từng nhóm sẽ đếm phần giao hai lần. Với hai tập hữu hạn A và B:

\[
|A \cup B| = |A| + |B| - |A \cap B|
\]

Ví dụ, có 40 người dùng bật thông báo email, 25 người dùng bật thông báo SMS và 10 người bật cả hai. Số người bật ít nhất một loại là \(40 + 25 - 10 = 55\), không phải 65.

Nguyên lý này hữu ích khi thống kê dữ liệu thỏa ít nhất một trong nhiều điều kiện, đếm chuỗi có chứa mẫu, hoặc tính số cấu hình sau khi loại các trường hợp không hợp lệ.

### 4.4. Nguyên lý Dirichlet (nguyên lý cái hộp)

Nếu phân n+1 đối tượng vào n ngăn, ít nhất một ngăn chứa từ hai đối tượng trở lên. Nguyên lý đơn giản này tạo ra các lập luận mạnh về trùng lặp.

Ví dụ, nếu có 13 tệp được gán vào 12 thư mục theo một quy tắc chỉ chọn một thư mục cho mỗi tệp, thì phải có ít nhất một thư mục chứa từ hai tệp. Trong lập trình, nguyên lý này giúp chứng minh rằng va chạm là không thể tránh khỏi khi số giá trị đầu vào lớn hơn số mã định danh có thể cấp phát.

### 4.5. Đếm và độ phức tạp thuật toán

Phân tích thuật toán thường bắt đầu bằng việc xác định kích thước đầu vào n và số thao tác tăng theo n như thế nào. Một vài tốc độ tăng trưởng thường gặp:

| Dạng tăng trưởng | Ví dụ về số trường hợp | Hệ quả khi n tăng |
|---|---|---|
| \(O(1)\) | Một số thao tác cố định | Không tăng theo n |
| \(O(\log n)\) | Tìm kiếm nhị phân trên dữ liệu đã sắp xếp | Tăng chậm |
| \(O(n)\) | Duyệt từng phần tử | Tăng tuyến tính |
| \(O(n\log n)\) | Nhiều thuật toán sắp xếp hiệu quả | Thường khả thi với dữ liệu lớn hơn |
| \(O(n^2)\) | Xét mọi cặp phần tử | Tăng nhanh khi n lớn |
| \(O(2^n)\) | Xét mọi tập con của n phần tử | Tăng theo hàm mũ |
| \(O(n!)\) | Xét mọi thứ tự của n phần tử | Tăng cực nhanh |

Bảng này mô tả tốc độ tăng trưởng tiệm cận, không phải thời gian chạy chính xác trên một máy cụ thể. Hằng số, chi phí bộ nhớ, phân bố dữ liệu và cách cài đặt vẫn ảnh hưởng đến hiệu năng thực tế.

Ví dụ, tập có n phần tử có \(2^n\) tập con. Một thuật toán thử mọi tập con có thể hợp lý với n nhỏ nhưng nhanh chóng trở nên không khả thi khi n tăng. Tương tự, có \(n!\) cách sắp thứ tự n công việc; thử tất cả thứ tự thường không phải chiến lược phù hợp khi n lớn.

Phép đếm vì thế giúp trả lời một câu hỏi thiết kế quan trọng: có thể duyệt trực tiếp mọi trường hợp, hay cần tìm cấu trúc để giảm số trường hợp phải xét? Nó cũng giúp nhận diện khi nào một không gian tìm kiếm tăng theo cấp số nhân hoặc giai thừa.

## 5. Đồ thị: mô hình hóa quan hệ, kết nối và phụ thuộc

Đồ thị là cấu trúc toán học biểu diễn các đối tượng và quan hệ giữa chúng. Một đồ thị thường được ký hiệu:

\[
G = (V,E)
\]

Trong đó V là tập đỉnh (vertices), còn E là tập cạnh (edges). Đỉnh đại diện cho đối tượng; cạnh đại diện cho quan hệ được quan tâm.

Ví dụ, trong mạng máy tính, đỉnh có thể là máy chủ và cạnh là kết nối mạng. Trong hệ thống quản lý học tập, đỉnh có thể là môn học và cạnh có hướng biểu diễn môn tiên quyết. Trong mạng xã hội, đỉnh là người dùng và cạnh biểu diễn quan hệ theo dõi hoặc kết bạn.

### 5.1. Đồ thị vô hướng và có hướng

Trong **đồ thị vô hướng**, cạnh \(\{u,v\}\) biểu diễn quan hệ hai chiều giữa u và v. Nếu hai máy tính có kết nối hai chiều như nhau, mô hình vô hướng có thể phù hợp.

Trong **đồ thị có hướng**, cạnh \((u,v)\) biểu diễn quan hệ từ u đến v. Quan hệ phụ thuộc “A phải hoàn thành trước B” là có hướng: cạnh \(A \rightarrow B\) không đồng nghĩa với \(B \rightarrow A\).

Đồ thị có thể có trọng số. Trọng số trên cạnh có thể biểu diễn khoảng cách, chi phí, thời gian hoặc dung lượng. Cần xác định ý nghĩa và đơn vị của trọng số trước khi chọn thuật toán.

### 5.2. Bậc, đường đi và chu trình

Trong đồ thị vô hướng, **bậc** của đỉnh là số cạnh nối với đỉnh đó. Trong đồ thị có hướng, ta phân biệt bậc vào (số cạnh đi vào) và bậc ra (số cạnh đi ra).

**Đường đi** là một dãy đỉnh mà mỗi cặp đỉnh liên tiếp được nối bởi cạnh phù hợp với hướng của đồ thị. **Chu trình** là đường đi bắt đầu và kết thúc tại cùng một đỉnh, có ít nhất một cạnh.

Đồ thị vô hướng được gọi là liên thông nếu mọi cặp đỉnh đều có đường đi nối chúng. Với đồ thị có hướng, cần phân biệt liên thông yếu (liên thông nếu bỏ hướng cạnh) và liên thông mạnh (mỗi đỉnh có thể đi tới mọi đỉnh khác theo hướng cạnh).

Các khái niệm này trả lời những câu hỏi thực tế: một máy chủ có thể liên lạc với máy chủ khác không, một người dùng có thể truy cập đến tài nguyên nào, hoặc một quy trình có bị mắc kẹt trong vòng phụ thuộc hay không.

### 5.3. Cây và đồ thị có hướng không chu trình

**Cây** là đồ thị vô hướng liên thông và không có chu trình. Với cây có n đỉnh, số cạnh luôn bằng \(n-1\). Cây thường dùng để mô hình hóa cấu trúc phân cấp như thư mục, cú pháp biểu thức và cây tìm kiếm.

**Đồ thị có hướng không chu trình** (DAG – Directed Acyclic Graph) là đồ thị có hướng không chứa chu trình có hướng. DAG phù hợp để mô hình hóa công việc phụ thuộc, lịch sử phiên bản, luồng xử lý và các bước trong pipeline. Nếu một công việc phụ thuộc trực tiếp hoặc gián tiếp vào chính nó, mô hình có chu trình và không thể có thứ tự thực hiện thỏa mọi quan hệ phụ thuộc.

Một thứ tự tuyến tính của các đỉnh sao cho mọi cạnh \(u \rightarrow v\) đều đặt u trước v được gọi là **thứ tự topo**. DAG luôn có ít nhất một thứ tự topo; đồ thị có chu trình có hướng thì không có thứ tự topo.

### 5.4. Cách biểu diễn đồ thị trong chương trình

Hai cách biểu diễn phổ biến là danh sách kề và ma trận kề.

| Cách biểu diễn | Bộ nhớ | Kiểm tra có cạnh u–v | Phù hợp khi |
|---|---:|---:|---|
| Danh sách kề | \(O(|V|+|E|)\) | Phải tìm trong danh sách kề của u | Đồ thị thưa, cần duyệt các láng giềng |
| Ma trận kề | \(O(|V|^2)\) | \(O(1)\) | Đồ thị dày hoặc cần kiểm tra cạnh thường xuyên |

Với đồ thị có hướng, danh sách kề của u lưu các đỉnh v sao cho có cạnh \(u \rightarrow v\). Với đồ thị vô hướng, mỗi cạnh thường xuất hiện trong danh sách của cả hai đầu mút.

Duyệt theo chiều rộng (BFS) và duyệt theo chiều sâu (DFS) là hai kỹ thuật cơ bản để khám phá đồ thị. Khi dùng danh sách kề, mỗi thuật toán có thể chạy trong thời gian \(O(|V|+|E|)\), vì mỗi đỉnh và mỗi cạnh được xử lý số lần hữu hạn bị chặn bởi hằng số. BFS thường dùng để tìm số cạnh ít nhất trên đường đi trong đồ thị không trọng số; DFS hữu ích để phát hiện thành phần liên thông, chu trình và thứ tự xử lý.

### 5.5. Đồ thị và quan hệ

Một quan hệ hai ngôi R trên tập V là tập con của \(V \times V\). Ta có thể tạo đồ thị có hướng bằng cách xem mỗi phần tử của V là một đỉnh và mỗi cặp \((u,v) \in R\) là một cạnh \(u \rightarrow v\).

Nhờ đó, các thuộc tính của quan hệ có thể được diễn giải bằng đồ thị:

- Quan hệ phản xạ: mỗi đỉnh có cạnh tự nối với chính nó.
- Quan hệ đối xứng: nếu có cạnh \(u \rightarrow v\) thì cũng có cạnh \(v \rightarrow u\).
- Quan hệ bắc cầu: nếu có \(u \rightarrow v\) và \(v \rightarrow w\), thì có \(u \rightarrow w\).
- Quan hệ tương đương: phản xạ, đối xứng và bắc cầu; nó chia tập thành các lớp tương đương.

Không phải mọi bài toán đồ thị đều cần xét các tính chất này, nhưng kết nối giữa quan hệ và đồ thị cho phép chuyển đổi linh hoạt giữa cách mô tả bằng cặp phần tử và cách mô tả bằng mạng lưới.

## 6. Kết hợp bốn công cụ: phân tích đồ thị phụ thuộc khi xây dựng phần mềm

Xét một dự án gồm bốn thành phần:

\[
V = \{Core, API, Web, Test\}
\]

Trong đó API và Web cần Core; Test cần cả API lẫn Web. Các quan hệ phụ thuộc là:

\[
E = \{(Core,API), (Core,Web), (API,Test), (Web,Test)\}
\]

Ta có thể biểu diễn đồ thị như sau:

```mermaid
flowchart TD
    Core --> API
    Core --> Web
    API --> Test
    Web --> Test
```

Mô hình này cho thấy Core phải được xây dựng trước API và Web; Test chỉ có thể chạy sau khi cả hai thành phần đó sẵn sàng.

### 6.1. Tập hợp xác định đối tượng

Tập V xác định đầy đủ các thành phần của dự án. Tập E xác định các quan hệ phụ thuộc. Nếu thêm một thành phần mới, ta mở rộng V và bổ sung các cạnh liên quan. Cách biểu diễn này tránh việc mô tả phụ thuộc rải rác bằng những câu văn khó kiểm tra.

### 6.2. Logic xác định thứ tự hợp lệ

Gọi \(position(x)\) là vị trí của thành phần x trong một thứ tự xây dựng. Một thứ tự hợp lệ phải thỏa:

\[
\forall (u,v) \in E,\quad position(u) < position(v)
\]

Đây là điều kiện logic diễn đạt chính xác quy tắc “mọi thành phần phụ thuộc phải đứng sau thành phần mà nó phụ thuộc”. Nếu tồn tại cạnh vi phạm điều kiện, thứ tự đó không hợp lệ.

### 6.3. Đồ thị phát hiện quan hệ và chu trình

Đồ thị trên là DAG vì không có đường đi có hướng nào quay lại đỉnh ban đầu. Do đó, tồn tại thứ tự topo để xây dựng các thành phần. Nếu thêm cạnh \(Test \rightarrow Core\), ta tạo ra chu trình:

\[
Core \rightarrow API \rightarrow Test \rightarrow Core
\]

Khi đó, Core phải chờ Test, trong khi Test lại chờ Core. Không có thứ tự xây dựng nào thỏa tất cả phụ thuộc. Phát hiện chu trình giúp tìm lỗi trong cấu hình trước khi chạy pipeline.

### 6.4. Phép đếm xác định số thứ tự hợp lệ

Core bắt buộc đứng đầu và Test bắt buộc đứng cuối. API và Web có thể đổi chỗ cho nhau, nên có đúng hai thứ tự hợp lệ:

1. Core, API, Web, Test.
2. Core, Web, API, Test.

Phép đếm cho biết có hai cách sắp xếp, còn đồ thị và logic chứng minh rằng không có cách nào khác. Nếu số thành phần độc lập ở giữa tăng lên, số thứ tự hợp lệ có thể tăng nhanh; việc đếm số thứ tự topo nói chung là một bài toán tổ hợp khó hơn nhiều so với việc chỉ tìm một thứ tự topo.

Ví dụ này cho thấy cách phối hợp bốn công cụ:

- Tập hợp trả lời “có những thành phần nào?”.
- Đồ thị trả lời “chúng phụ thuộc nhau ra sao?”.
- Logic trả lời “một thứ tự có thỏa mọi ràng buộc không?”.
- Phép đếm trả lời “có bao nhiêu thứ tự thỏa các ràng buộc?”.

## 7. Chọn công cụ theo bản chất câu hỏi

| Dấu hiệu trong bài toán | Nên bắt đầu bằng | Câu hỏi cần làm rõ |
|---|---|---|
| “và”, “hoặc”, “không”, “nếu… thì”, “mọi”, “tồn tại” | Logic | Điều kiện đúng sai là gì? Miền lượng từ là gì? |
| “thuộc nhóm”, “phần tử”, “duy nhất”, “giao nhau”, “phần còn lại” | Tập hợp | Miền đối tượng gồm những gì? Hai phần tử được xem là bằng nhau khi nào? |
| “bao nhiêu cách”, “có thể chọn”, “số trường hợp”, “mọi thứ tự” | Phép đếm | Thứ tự có quan trọng không? Có cho phép lặp không? Các trường hợp có loại trừ nhau không? |
| “kết nối”, “đường đi”, “phụ thuộc”, “trước sau”, “chu trình” | Đồ thị | Đỉnh và cạnh đại diện cho gì? Cạnh có hướng hay trọng số không? |

Trong một bài toán thực tế, hãy dùng công cụ phù hợp với từng phần thay vì cố ép toàn bộ vấn đề vào một mô hình duy nhất. Chẳng hạn, một hệ thống phân quyền có thể cần tập hợp để mô tả người dùng và vai trò, quan hệ để mô tả việc cấp quyền, logic để kiểm tra yêu cầu truy cập, và đồ thị nếu vai trò kế thừa hoặc phụ thuộc lẫn nhau.

## 8. Những nhầm lẫn thường gặp

**Nhầm “hoặc” bao hàm với “hoặc” loại trừ.** Trong logic mệnh đề chuẩn, \(P \lor Q\) đúng khi P, Q hoặc cả hai cùng đúng. Nếu yêu cầu chỉ cho phép đúng một trong hai, cần biểu diễn điều kiện loại trừ, chẳng hạn \((P \lor Q) \land \neg(P \land Q)\).

**Đọc kéo theo như quan hệ nhân quả.** \(P \rightarrow Q\) chỉ mô tả ràng buộc logic giữa hai mệnh đề, không tự khẳng định P gây ra Q. Từ “nếu đăng nhập thành công thì có thể xem trang” không thể suy ra đăng nhập là nguyên nhân duy nhất tạo ra mọi quyền xem trang.

**Nhầm phần tử với tập con.** \(x \in A\) và \(\{x\} \subseteq A\) là hai phát biểu khác nhau. Cần đọc đúng kiểu đối tượng ở mỗi vế.

**Bỏ qua miền vũ trụ.** Phần bù, lượng từ và các khẳng định “mọi đối tượng” chỉ rõ nghĩa khi biết phạm vi đối tượng đang xét.

**Đếm mà không xác định thứ tự và việc lặp.** Trước khi áp dụng công thức, hãy xác định hai cấu hình được xem là khác nhau khi nào và một phần tử có thể được chọn nhiều lần hay không.

**Cho rằng đồ thị luôn vô hướng.** Quan hệ phụ thuộc, luồng điều khiển và liên kết một chiều cần đồ thị có hướng. Bỏ hướng cạnh có thể làm mất thông tin quan trọng.

**Nhầm có đường đi với có đường đi ngắn nhất.** BFS tìm đường đi ít cạnh nhất trong đồ thị không trọng số. Với trọng số khác nhau, cần thuật toán phù hợp với giả thiết trọng số; không thể mặc định BFS cho kết quả đường đi có tổng chi phí nhỏ nhất.

**Xem mô hình là toàn bộ thực tế.** Một mô hình chỉ giữ lại các thuộc tính liên quan đến câu hỏi. Nếu bỏ qua giới hạn tài nguyên, độ trễ, quyền truy cập hoặc trường hợp lỗi, kết luận toán học có thể đúng trong mô hình nhưng chưa đủ cho hệ thống thật.

## 9. Quy trình thực hành mô hình hóa

Khi áp dụng các công cụ trong bài học vào một vấn đề mới, có thể đi theo trình tự sau:

1. **Xác định câu hỏi cần trả lời.** Viết kết quả mong muốn bằng một câu cụ thể, chẳng hạn “tìm thứ tự triển khai thỏa tất cả phụ thuộc”.
2. **Xác định miền đối tượng.** Liệt kê hoặc mô tả tập các đối tượng liên quan; nói rõ điều gì nằm ngoài phạm vi.
3. **Định nghĩa quan hệ và điều kiện.** Dùng cặp phần tử để mô tả quan hệ; dùng logic để viết các ràng buộc phải thỏa.
4. **Đếm khi cần đánh giá quy mô.** Xác định số lựa chọn, khả năng lặp, vai trò của thứ tự và các trường hợp giao nhau.
5. **Chọn cấu trúc hoặc thuật toán.** Nếu quan hệ là mạng lưới, dùng đồ thị; nếu cần kiểm tra thuộc nhóm, dùng tập hợp; nếu cần quyết định hợp lệ, kiểm tra điều kiện logic.
6. **Kiểm tra mô hình bằng ví dụ và phản ví dụ.** Thử trường hợp biên, trường hợp không hợp lệ và một tình huống nhỏ có thể kiểm tra thủ công.
7. **Giải thích giới hạn.** Nêu rõ giả định nào được dùng và kết luận nào chưa thể suy ra từ mô hình.

Quy trình này tạo cầu nối từ mô tả ngôn ngữ tự nhiên sang mô hình toán học và từ mô hình sang cách giải quyết bằng máy tính. Nó cũng giúp phát hiện sớm các yêu cầu mơ hồ, chẳng hạn “người dùng hợp lệ”, “đường đi tốt nhất” hoặc “số lượng lớn”, vốn cần được định nghĩa trước khi triển khai.

## 10. Kết nối với các chủ đề toán học khác

Logic là nền tảng của suy luận và chứng minh. Tập hợp cung cấp ngôn ngữ để định nghĩa miền, hàm và quan hệ. Phép đếm kết nối với xác suất, phân tích thuật toán và độ phức tạp tổ hợp. Đồ thị kết nối với cấu trúc dữ liệu, thuật toán tìm kiếm, tối ưu hóa và mô hình mạng.

Các chủ đề này cũng bổ trợ cho nhau trong những lĩnh vực rộng hơn:

- Khi chứng minh một thuật toán đúng, ta dùng logic để phát biểu điều kiện và tập hợp để xác định miền đầu vào, đầu ra.
- Khi phân tích thời gian chạy, ta dùng phép đếm để ước lượng số thao tác và đồ thị để hiểu cấu trúc dữ liệu hoặc không gian trạng thái.
- Khi thiết kế cơ sở dữ liệu, ta dùng tập hợp và quan hệ để mô tả dữ liệu; logic để diễn đạt truy vấn và ràng buộc.
- Khi phân tích mạng hoặc luồng công việc, ta dùng đồ thị để biểu diễn kết nối, logic để kiểm tra điều kiện và phép đếm để ước lượng số đường đi hoặc cấu hình.

Vì vậy, học các công cụ này không chỉ nhằm ghi nhớ ký hiệu hay công thức. Mục tiêu là nhận ra cấu trúc toán học ẩn trong một vấn đề, chọn cách biểu diễn phù hợp và sử dụng biểu diễn đó để lập luận có căn cứ.

## Kết luận

Logic giúp nói chính xác điều gì phải đúng; tập hợp xác định những đối tượng đang được xét; phép đếm cho biết có bao nhiêu khả năng; đồ thị mô tả quan hệ và phụ thuộc giữa các đối tượng. Đây là những công cụ nền tảng để đặc tả phần mềm, tổ chức dữ liệu, phân tích thuật toán và mô hình hóa hệ thống. Khi biết phối hợp chúng, người học có thể chuyển từ một mô tả mơ hồ sang một mô hình có cấu trúc, kiểm tra được và đủ rõ để xây dựng lời giải.
