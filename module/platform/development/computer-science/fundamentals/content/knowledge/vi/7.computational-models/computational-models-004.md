# Bộ nhớ có ngăn xếp và khả năng xử lý cấu trúc lồng nhau

Tại sao một chương trình có thể kiểm tra chuỗi **( [ { } ] )** là hợp lệ, nhưng phải từ chối **( [ ) ]**? Vì sao bộ phân tích cú pháp hiểu được một biểu thức có nhiều lớp dấu ngoặc, hay một tệp dữ liệu chứa danh sách bên trong danh sách? Những bài toán này đòi hỏi hệ thống ghi nhớ **những cấu trúc đã mở nhưng chưa đóng**, rồi kiểm tra chúng theo **thứ tự ngược với lúc mở**.

Một mô hình rất phù hợp cho nhiệm vụ đó là **ngăn xếp (stack)**. Trong lý thuyết tính toán, khi kết hợp máy trạng thái hữu hạn với một ngăn xếp, ta có **ô-tô-mát đẩy xuống (pushdown automaton, PDA)**. Nó có thể nhận diện những cấu trúc lồng nhau mà một ô-tô-mát hữu hạn thông thường không nhận diện được ở độ sâu không bị chặn.

Bài học thuộc chương **Mô hình tính toán** trong **COMPUTER_SCIENCE_FUNDAMENTALS**, giúp xây dựng nền tảng khoa học máy tính qua biểu diễn thông tin, logic, thuật toán, cấu trúc dữ liệu và độ phức tạp. Ta sẽ nối mô hình toán học với mã xử lý chuỗi, bộ phân tích cú pháp, bộ nhớ khi gọi hàm, hệ điều hành, mạng và dữ liệu có cấu trúc.

## 1. Mục tiêu học tập

Sau bài học, người đọc có thể:

1. Mô tả cơ chế **vào sau, ra trước (LIFO)** của ngăn xếp và các thao tác push, pop, peek.
2. Giải thích vì sao cấu trúc lồng nhau cần nhớ **thứ tự mở** chứ không chỉ đếm số phần tử.
3. Phân biệt khả năng nhận diện của **máy trạng thái hữu hạn** và **máy có ngăn xếp**, cùng ý nghĩa của giới hạn bộ nhớ trong mô hình lý thuyết.
4. Theo dõi từng bước một PDA nhận diện chuỗi ngoặc cân bằng và liên hệ với văn phạm phi ngữ cảnh.
5. Viết thuật toán kiểm tra các loại ngoặc đúng cặp; đánh giá thời gian và bộ nhớ theo độ dài và độ sâu đầu vào.
6. Giải thích cách **call stack** giữ trạng thái lời gọi hàm, cách đệ quy xử lý cấu trúc lồng nhau và giới hạn của đệ quy trong hệ thống thật.
7. Nhận diện trường hợp chỉ kiểm tra dấu ngoặc là chưa đủ để xác minh một chương trình, tài liệu JSON, XML hoặc dữ liệu gửi qua mạng.

## 2. Vấn đề cốt lõi: nhớ điều gì khi cấu trúc lồng nhau?

Xét hai chuỗi:

~~~text
Hợp lệ:       ( [ { } ] )
Không hợp lệ: ( [ ) ]
~~~

Cả hai đều có hai dấu mở và hai dấu đóng tương ứng về **số lượng** trong từng loại. Tuy nhiên, chuỗi thứ hai sai vì dấu ngoặc tròn đóng ngay khi dấu ngoặc vuông còn đang mở. Quy tắc đúng là:

> Dấu đóng phải khớp với **dấu mở gần nhất chưa được đóng**.

Đây là quy tắc mang tính **lồng nhau (nesting)**. Ta không chỉ cần biết tổng số dấu ngoặc, mà còn phải nhớ **loại và thứ tự** của những dấu đang mở.

Một ví dụ khác là biểu thức:

~~~text
2 * (3 + (4 * 5))
~~~

Khi đọc đến dấu đóng đầu tiên, ta cần biết nó thuộc dấu mở gần nhất ngay trước biểu thức **4 * 5**. Dấu đóng kế tiếp thuộc dấu mở bao quanh **3 + (...)**.

Các cấu trúc tương tự xuất hiện trong:

- Khối lệnh, biểu thức, lời gọi hàm và cây cú pháp của ngôn ngữ lập trình.
- Danh sách lồng nhau trong JSON, dữ liệu cấu trúc dạng cây.
- Phần tử lồng nhau trong XML, HTML và các định dạng đánh dấu (với quy tắc cú pháp riêng).
- Lời gọi hàm lồng nhau và đệ quy khi chương trình đang chạy.
- Duyệt cây theo chiều sâu, phân tích cú pháp và thực hiện thao tác quay lui.

## 3. Ngăn xếp là gì?

### 3.1. Nguyên tắc LIFO

Ngăn xếp là một cấu trúc dữ liệu cho phép thêm và lấy phần tử ở **một đầu**, gọi là **đỉnh (top)**. Phần tử được thêm cuối cùng sẽ là phần tử được lấy ra đầu tiên: **Last In, First Out — LIFO**.

Ba thao tác cơ bản:

| Thao tác | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **push(x)** | Đưa x lên đỉnh | Đã có A, B; push(C) → A, B, C |
| **pop()** | Lấy và bỏ phần tử đỉnh | A, B, C → trả C, còn A, B |
| **peek()/top()** | Xem phần tử đỉnh mà không lấy ra | A, B → trả B, vẫn còn A, B |
| **is_empty()** | Kiểm tra ngăn xếp rỗng | Không có phần tử → True |

Quy ước trong minh họa: **đỉnh ở phía bên phải**.

~~~text
Ban đầu:      []
push("("):    ["("]
push("["):    ["(", "["]
push("{"):    ["(", "[", "{"]
pop():        ["(", "["]       lấy ra "{"
peek():       "["              không thay đổi stack
pop():        ["("]            lấy ra "["
pop():        []               lấy ra "("
~~~

Có thể xây dựng stack bằng mảng động, danh sách liên kết hoặc vùng nhớ được thiết kế riêng. Với **mảng động** như danh sách của Python, thao tác thêm/xóa ở cuối thường có chi phí **O(1) khấu hao** cho push và **O(1)** cho pop; một lần tăng dung lượng mảng có thể tốn hơn O(1). Không nên nói mọi thao tác trên mọi kiểu hiện thực luôn có cùng chi phí tuyệt đối.

### 3.2. Stack khác queue thế nào?

| Cấu trúc | Cách lấy phần tử | Trường hợp phù hợp |
| --- | --- | --- |
| **Stack (ngăn xếp)** | Vào sau, ra trước (LIFO) | Dấu ngoặc lồng nhau, quay lui, lời gọi hàm |
| **Queue (hàng đợi)** | Vào trước, ra trước (FIFO) | Xử lý tác vụ theo thứ tự đến, duyệt theo chiều rộng |
| **Counter (bộ đếm)** | Chỉ lưu một số lượng | Đếm bao nhiêu dấu mở chưa đóng nếu chỉ có một loại ngoặc |
| **Set/Hash map** | Lưu thành viên hoặc ánh xạ khóa–giá trị | Kiểm tra đã thăm, tra cứu, đếm theo từng loại |

Bộ đếm có thể đủ để kiểm tra đúng **một loại dấu ngoặc** nếu luôn đảm bảo không âm và kết thúc ở 0. Nhưng với nhiều loại dấu ngoặc, các bộ đếm riêng vẫn không lưu được **thứ tự lồng nhau**.

Ví dụ **([)]** có đúng một dấu mở và một dấu đóng của mỗi loại, nhưng vẫn sai. Một stack nhớ được rằng dấu mở **[** nằm trên **(**, nên khi gặp **)**, nó phát hiện không khớp.

### 3.3. Bất biến của stack trong bài toán dấu ngoặc

Một **bất biến** là tính chất phải luôn đúng tại những thời điểm được xác định trong khi thuật toán chạy.

Sau khi xử lý một tiền tố hợp lệ của chuỗi:

> Stack lưu chính xác các dấu mở **chưa được đóng**, theo thứ tự chúng đã xuất hiện, từ đáy đến đỉnh.

Nếu gặp một dấu mở, đưa nó lên đỉnh. Nếu gặp dấu đóng, chỉ được pop khi đỉnh là **dấu mở cùng loại**. Một dấu đóng không có dấu mở tương ứng hoặc không khớp đỉnh là bằng chứng tiền tố đã sai, không thể sửa bằng những ký tự xuất hiện phía sau.

## 4. Từ máy trạng thái hữu hạn tới máy có ngăn xếp

### 4.1. Máy trạng thái hữu hạn nhớ được gì?

Một **ô-tô-mát hữu hạn (finite automaton, FA)** có một số lượng hữu hạn trạng thái. Khi đọc từng ký hiệu của đầu vào, nó chuyển sang trạng thái tiếp theo theo quy tắc đã định.

Ví dụ máy đơn giản có thể nhận ra chuỗi kết thúc bằng **01**: nó chỉ cần ghi nhớ một lượng thông tin hữu hạn về một vài ký hiệu cuối.

Tuy nhiên, nếu muốn kiểm tra dấu ngoặc tròn cân bằng với **độ sâu không có giới hạn cố định**, máy phải phân biệt một lượng độ sâu chưa giới hạn:

~~~text
()
(())
((()))
(((())))
...
~~~

Một máy có **hữu hạn trạng thái và không có bộ nhớ bổ sung** không thể ghi nhớ chính xác mọi độ sâu tùy ý.

### 4.2. Ngôn ngữ cân bằng ngoặc không chính quy

Gọi \(D_1\) là tập tất cả các chuỗi chỉ gồm ký tự **(** và **)** có ngoặc cân bằng hợp lệ, bao gồm cả chuỗi rỗng.

Ví dụ:

~~~text
Thuộc D1:    ""    ()    (())    ()()    (()())
Không thuộc: (     )(    ())     (() 
~~~

Đây là một ngôn ngữ **không chính quy (non-regular)**. Vì thế, không có ô-tô-mát hữu hạn thông thường nào nhận diện đúng **toàn bộ** ngôn ngữ này với độ sâu không giới hạn.

Trực giác: máy hữu hạn không thể phân biệt mãi mãi giữa 1, 2, 3, ... dấu mở đang chờ đóng. Nếu gộp hai độ sâu khác nhau vào một trạng thái, về sau một chuỗi dấu đóng có thể hợp lệ cho độ sâu này nhưng không hợp lệ cho độ sâu kia.

Một cách chứng minh hình thức sử dụng bổ đề bơm:

1. Giả sử \(D_1\) là ngôn ngữ chính quy.
2. Giao \(D_1\) với ngôn ngữ chính quy **mọi dấu mở đứng trước mọi dấu đóng** vẫn phải chính quy.
3. Kết quả của giao là tập **L** gồm các chuỗi có đúng n dấu **(** liên tiếp rồi đúng n dấu **)** liên tiếp, với \(n\ge0\).
4. Với độ dài bơm p, chọn chuỗi gồm p dấu mở rồi p dấu đóng. Đoạn được phép bơm ở đầu chuỗi chỉ gồm dấu mở. Bơm thêm đoạn ấy sẽ tạo nhiều dấu mở hơn dấu đóng, nên không còn thuộc L.
5. Điều này mâu thuẫn với bổ đề bơm cho ngôn ngữ chính quy. Suy ra L, và vì vậy \(D_1\), không chính quy.

Đây là lập luận về **độ sâu không giới hạn trong mô hình lý thuyết**. Trong sản phẩm thực tế nếu độ sâu được giới hạn, chẳng hạn tối đa 10, ta **có thể** xây dựng máy hữu hạn có đủ trạng thái để theo dõi những trường hợp trong giới hạn đó.

### 4.3. Thêm stack tạo ra năng lực gì?

Một **pushdown automaton (PDA)** bổ sung vào máy hữu hạn một stack để lưu chuỗi ký hiệu có độ dài thay đổi. Khi đọc ký tự đầu vào, máy có thể quyết định:

- Thay đổi trạng thái hiện tại.
- Đọc/kiểm tra phần tử đỉnh stack.
- Đẩy một hoặc nhiều ký hiệu, hoặc lấy phần tử ra khỏi stack.
- Trong một số mô hình, thực hiện chuyển tiếp không tiêu thụ đầu vào, gọi là bước \(\varepsilon\).

Nhờ stack, máy có thể ghi nhớ độ sâu và loại những cấu trúc đang mở, rồi khớp chúng theo thứ tự ngược lúc đóng.

## 5. Mô hình hình thức của pushdown automaton

Một PDA không đơn thuần là “một chương trình dùng danh sách”. Nó là **mô hình toán học** với thành phần và quy tắc chuyển trạng thái rõ ràng.

Một cách định nghĩa phổ biến là bộ:

\[
M=(Q,\Sigma,\Gamma,\delta,q_0,Z_0,F).
\]

Trong đó:

| Thành phần | Ý nghĩa |
| --- | --- |
| \(Q\) | Tập hữu hạn các trạng thái điều khiển |
| \(\Sigma\) | Bảng chữ cái đầu vào |
| \(\Gamma\) | Bảng chữ cái của stack |
| \(\delta\) | Quan hệ/hàm chuyển trạng thái |
| \(q_0\) | Trạng thái bắt đầu |
| \(Z_0\) | Ký hiệu đáy stack ban đầu |
| \(F\) | Tập trạng thái chấp nhận |

Trong một định nghĩa PDA **không tất định**, chuyển trạng thái có dạng:

\[
\delta: Q\times(\Sigma\cup\{\varepsilon\})\times\Gamma
\longrightarrow\mathcal{P}(Q\times\Gamma^*).
\]

\(\mathcal{P}\) là tập lũy thừa: từ một tình huống, có thể có **nhiều lựa chọn chuyển tiếp**. Mỗi bước có thể thay ký hiệu đỉnh bằng một chuỗi ký hiệu của stack. Các tài liệu có thể dùng quy ước đỉnh và cách chấp nhận khác nhau; khi mô phỏng cần thống nhất quy ước.

**Cấu hình tức thời** của máy có thể mô tả bằng bộ:

\[
(\text{trạng thái hiện tại},\text{phần đầu vào chưa đọc},\text{nội dung stack}).
\]

Một cách chấp nhận thông dụng: **đọc hết đầu vào rồi ở trạng thái chấp nhận**. Cách khác chấp nhận bằng **stack rỗng** (với các quy ước tương ứng). Trong thiết kế cụ thể, phải nêu rõ cách chấp nhận vì việc mới khớp được một tiền tố chưa đủ để xác nhận toàn bộ chuỗi hợp lệ.

### 5.1. Tất định và không tất định

- **DPDA (deterministic pushdown automaton):** Với cùng tình huống theo mô hình đã định, không có các lựa chọn chuyển tiếp cạnh tranh.
- **NPDA (nondeterministic pushdown automaton):** Có thể có nhiều đường chuyển tiếp; một chuỗi được chấp nhận khi tồn tại đường xử lý chấp nhận theo quy tắc của mô hình.

Các PDA không tất định nhận diện chính xác **các ngôn ngữ phi ngữ cảnh (context-free languages)**. PDA tất định nhận diện một lớp **hẹp hơn** gọi là ngôn ngữ phi ngữ cảnh tất định. Máy kiểm tra ngoặc cân bằng thông thường có thể được xây dựng **tất định**, vì ở mỗi ký tự ta biết phải push, pop hoặc từ chối.

**Không tất định trong lý thuyết** là một cách định nghĩa khả năng tính toán; nó không nhất thiết có nghĩa chương trình thật tự động thử mọi đường trong cùng một bước mà không phải trả chi phí.

## 6. Thiết kế máy nhận diện ngoặc lồng nhau

Xét bảng chữ cái:

\[
\Sigma=\{(,),[,],\{,\}\}.
\]

Ta muốn nhận diện tất cả những chuỗi ngoặc được đóng đúng loại và đúng thứ tự.

### 6.1. Quy tắc của máy

Ở trạng thái đang đọc:

1. Khởi đầu với ký hiệu đáy \(Z_0\) trong stack.
2. Gặp dấu mở **(**, **[**, **{** thì **push** chính dấu mở đó.
3. Gặp dấu đóng **)**, **]**, **}** thì chỉ **pop** khi đỉnh stack là dấu mở tương ứng.
4. Nếu không khớp hoặc chỉ còn ký hiệu đáy mà gặp dấu đóng, **từ chối**.
5. Khi đọc hết đầu vào, chỉ **chấp nhận** nếu stack không còn dấu mở nào, tức chỉ còn ký hiệu đáy.

Dùng một trạng thái đang xử lý là đủ cho phần điều khiển chính; **stack ghi nhớ các dấu mở**, còn máy chuyển tới trạng thái lỗi khi không khớp.

### 6.2. Theo dõi chuỗi hợp lệ

Ví dụ **([]){}**. Bảng dưới hiển thị nội dung stack sau khi xử lý từng ký tự, bỏ qua ký hiệu đáy để dễ nhìn.

| Bước | Ký tự | Thao tác | Stack sau bước |
| ---: | :---: | --- | --- |
| 0 | — | Khởi tạo | [] |
| 1 | **(** | push "(" | ["("] |
| 2 | **[** | push "[" | ["(", "["] |
| 3 | **]** | pop "[" vì khớp | ["("] |
| 4 | **)** | pop "(" vì khớp | [] |
| 5 | **{** | push "{" | ["{"] |
| 6 | **}** | pop "{" vì khớp | [] |

Đọc hết chuỗi và stack rỗng: **chấp nhận**.

### 6.3. Theo dõi chuỗi sai

Ví dụ **([)]**:

| Bước | Ký tự | Stack trước bước | Kết quả |
| ---: | :---: | --- | --- |
| 1 | **(** | [] | push "(" |
| 2 | **[** | ["("] | push "[" |
| 3 | **)** | ["(", "["] | Đỉnh "[" không khớp ")" → **từ chối** |

Không thể chữa lỗi này bằng dấu đóng **]** xuất hiện phía sau. Tại thời điểm gặp **)**, thứ tự lồng nhau đã bị vi phạm.

### 6.4. Điều kiện tiền tố và điều kiện kết thúc

Có **hai loại lỗi** cần phân biệt:

- **Đóng quá sớm:** Chuỗi **)()** bắt đầu bằng dấu đóng khi stack rỗng.
- **Mở chưa được đóng:** Chuỗi **(([]** kết thúc khi stack còn dấu mở.

Nếu chỉ kiểm tra “không pop khi stack rỗng”, chuỗi mở chưa đóng vẫn có thể bị chấp nhận nhầm. Vì thế điều kiện **stack rỗng sau khi đọc hết đầu vào** là bắt buộc.

## 7. Mô tả cùng bài toán bằng văn phạm phi ngữ cảnh

**Văn phạm phi ngữ cảnh (context-free grammar, CFG)** mô tả cách xây dựng chuỗi hợp lệ bằng những quy tắc thay thế ký hiệu. Nó cung cấp góc nhìn “cấu trúc được sinh ra như thế nào”, bổ sung cho góc nhìn “máy đọc và kiểm tra thế nào”.

Với một loại dấu ngoặc, có thể dùng:

\[
S\rightarrow\varepsilon\mid(S)S.
\]

Ở đây:

- \(S\) là ký hiệu không kết thúc.
- \(\varepsilon\) là chuỗi rỗng.
- \((S)\) tạo một cặp ngoặc bọc một chuỗi hợp lệ ở bên trong.
- Phần \(S\) ở cuối cho phép **nối tiếp** nhiều nhóm ngoặc hợp lệ.

Ví dụ, biểu thức **(())()** được tạo bằng cách áp dụng quy tắc mở bọc, có thể lặp lại cho phần bên trong và cho phần nối tiếp.

Với ba loại ngoặc:

\[
S\rightarrow\varepsilon
\mid(S)S
\mid[S]S
\mid\{S\}S.
\]

Quy tắc này sinh những chuỗi như **()**, **[{}]**, **([]){}**, nhưng không sinh **([)]**.

### 7.1. Vì sao gọi là “phi ngữ cảnh”?

Một quy tắc của CFG có **một ký hiệu không kết thúc ở vế trái**, ví dụ \(S\rightarrow(S)S\). Việc thay S không phụ thuộc trực tiếp vào các ký hiệu xung quanh trong quy tắc sinh. Tuy nhiên, cấu trúc sinh có thể lồng nhau sâu bao nhiêu tùy ý.

Điều đó không có nghĩa mọi ngôn ngữ lập trình hoàn toàn được kiểm tra chỉ bằng CFG. Kiểm tra **tên biến đã khai báo, kiểu dữ liệu phù hợp, tham chiếu đến định danh đang tồn tại và nhiều ràng buộc ngữ nghĩa** thường cần thêm bảng ký hiệu và xử lý ngữ nghĩa vượt quá việc nhận ra hình dạng cú pháp.

### 7.2. Cây phân tích cú pháp

Một chuỗi ngoặc hợp lệ có thể được mô tả thành cây: mỗi nhóm bọc ngoặc chứa một hoặc nhiều nhóm con.

~~~mermaid
flowchart TD
    R["Nhóm gốc: ( ... )"] --> A["Nhóm con: [ ... ]"]
    A --> B["Nhóm con: { }"]
    R --> C["Phần tiếp sau: ( )"]
~~~

Cấu trúc cây là đầu ra hữu ích của quá trình **parsing**. Stack hoặc đệ quy có thể hỗ trợ xây dựng cây, rồi những giai đoạn sau diễn giải ý nghĩa của từng nút.

## 8. Thuật toán kiểm tra ngoặc bằng stack

Mục tiêu là kiểm tra một chuỗi **chỉ chứa sáu ký tự ngoặc**. Quy tắc: ký tự khác sáu ký tự trên bị từ chối; chuỗi rỗng được xem là hợp lệ theo định nghĩa ngôn ngữ ngoặc cân bằng.

### 8.1. Mã Python

~~~python
def kiem_tra_ngoac(chuoi: str):
    mo_sang_dong = {"(": ")", "[": "]", "{": "}"}
    dong_sang_mo = {dong: mo for mo, dong in mo_sang_dong.items()}
    stack = []  # Mỗi phần tử là (dấu mở, vị trí).
    do_sau_lon_nhat = 0

    for vi_tri, ky_tu in enumerate(chuoi):
        if ky_tu in mo_sang_dong:
            stack.append((ky_tu, vi_tri))
            do_sau_lon_nhat = max(do_sau_lon_nhat, len(stack))
        elif ky_tu in dong_sang_mo:
            if not stack:
                return False, do_sau_lon_nhat, f"Dong thua tai {vi_tri}"

            dau_mo, vi_tri_mo = stack.pop()
            if dau_mo != dong_sang_mo[ky_tu]:
                return (
                    False,
                    do_sau_lon_nhat,
                    f"Sai cap: mo {dau_mo} tai {vi_tri_mo}, "
                    f"dong {ky_tu} tai {vi_tri}",
                )
        else:
            return False, do_sau_lon_nhat, f"Ky tu khong hop le tai {vi_tri}"

    if stack:
        dau_mo, vi_tri_mo = stack[-1]
        return False, do_sau_lon_nhat, f"Mo {dau_mo} chua dong tai {vi_tri_mo}"

    return True, do_sau_lon_nhat, "Hop le"


for chuoi in ["", "()", "([]){}", "([)]", "(((", ")(", "(a)"]:
    hop_le, do_sau, thong_bao = kiem_tra_ngoac(chuoi)
    print(repr(chuoi), hop_le, do_sau, thong_bao)
~~~

Kết quả dự kiến:

| Chuỗi | Hợp lệ? | Độ sâu lớn nhất | Lý do nếu sai |
| --- | --- | ---: | --- |
| Chuỗi rỗng | Có | 0 | — |
| **()** | Có | 1 | — |
| **([]){}** | Có | 2 | — |
| **([)]** | Không | 2 | Đóng sai loại |
| **(((** | Không | 3 | Còn dấu mở |
| **)(** | Không | 0 | Đóng khi stack rỗng |
| **(a)** | Không | 1 | Ký tự a nằm ngoài bảng chữ cái |

Hàm trả về **ba thông tin**: kết luận hợp lệ, độ sâu lớn nhất quan sát được và lời giải thích. Trong hệ thống thật có thể trả thêm loại lỗi hoặc vị trí ký tự theo hợp đồng API được định nghĩa rõ.

### 8.2. Chứng minh tính đúng theo bất biến

Ta có thể lập luận bằng quy nạp theo số ký tự đã đọc:

- **Ban đầu:** Chưa đọc gì, không có dấu mở nào chưa đóng, stack rỗng. Bất biến đúng.
- **Gặp dấu mở:** Đưa lên đỉnh; dấu này mới nhất và chưa đóng. Bất biến tiếp tục đúng.
- **Gặp dấu đóng khớp:** Lấy dấu mở ở đỉnh; cặp gần nhất được đóng, các dấu mở còn lại không thay đổi thứ tự. Bất biến tiếp tục đúng.
- **Gặp dấu đóng không khớp:** Không tồn tại cách đóng đúng cấu trúc theo thứ tự đang mở, nên từ chối là chính xác.
- **Đọc hết:** Nếu stack rỗng thì mọi dấu mở đã có dấu đóng đúng thứ tự. Nếu stack không rỗng, vẫn có dấu mở chưa được đóng nên phải từ chối.

Đó là một **lập luận đúng đắn cho quy tắc ngoặc đã đặc tả**, chứ chưa chứng minh thuật toán đủ để kiểm tra mọi dạng cú pháp của ngôn ngữ lập trình.

### 8.3. Độ phức tạp

Gọi:

- \(n\): số ký tự đầu vào;
- \(d\): **độ sâu lồng nhau lớn nhất** (số dấu mở chưa đóng đồng thời).

Thuật toán đọc tối đa n ký tự một lần. Với phép tra cứu bảng băm và thao tác stack ở cuối danh sách thường có chi phí hằng số trung bình:

\[
T(n)=O(n).
\]

Stack lưu nhiều nhất d phần tử:

\[
S(n)=O(d)\subseteq O(n).
\]

Nếu mọi ký tự đều là dấu mở thì \(d=n\), nên dùng tới O(n) bộ nhớ. Nếu độ sâu luôn bị chặn bởi một hằng số nhỏ, bộ nhớ phụ dùng cho stack là O(1) theo n; nhưng thời gian vẫn O(n) để đọc hết chuỗi hợp lệ.

Chi phí trả về thông điệp lỗi được xem là nhỏ trong ví dụ; ở hệ thống có chuỗi dài hoặc tạo nhiều thông điệp, cần tính thêm chi phí xử lý dữ liệu tương ứng.

## 9. Từ ngoặc đến dữ liệu lồng nhau: chỉ đếm dấu là chưa đủ

Nhiều dữ liệu có cấu trúc cây. Ví dụ:

~~~json
{
  "user": {
    "id": 17,
    "roles": ["reader", "editor"]
  },
  "active": true
}
~~~

Ngoặc nhọn đóng đúng và ngoặc vuông đóng đúng là **điều kiện cần về cấu trúc bao bọc**, nhưng **chưa đủ** để chứng minh toàn bộ văn bản JSON hợp lệ.

### 9.1. Vì sao bộ kiểm tra ngoặc đơn giản không phải JSON parser?

Xét:

~~~json
{"text": "]", "items": [1, 2]}
~~~

Ký tự **]** ở trong chuỗi văn bản **"]"** chỉ là dữ liệu, không phải dấu đóng mảng. Nếu chương trình kiểm tra ngoặc mà không nhận diện chuỗi, nó có thể xử lý sai.

Một JSON parser còn phải hiểu:

- Dấu nháy, ký tự thoát như \\" và các quy tắc mã hóa chuỗi.
- Dấu hai chấm giữa tên thuộc tính và giá trị.
- Dấu phẩy giữa các phần tử hoặc cặp khóa–giá trị.
- Cú pháp số, các giá trị true, false, null.
- Kết thúc cấu trúc, trường hợp thiếu hoặc thừa ký tự.

Các bước thường được chia thành **phân tích từ vựng (lexing/tokenization)** và **phân tích cú pháp (parsing)**. Lexer nhận diện token theo ngữ cảnh như chuỗi ký tự; parser kiểm tra token có sắp xếp theo văn phạm hay không.

Một chuỗi **đóng mở đúng cặp** có thể vẫn sai cú pháp:

~~~text
{ , }      ngoặc cân bằng nhưng không phải đối tượng JSON hợp lệ
[ 1 2 ]    thiếu dấu phẩy theo cú pháp JSON
~~~

### 9.2. Stack lưu ngữ cảnh cấu trúc

Khi phân tích JSON, parser có thể cần nhớ đang ở:

- Một **object** chờ khóa, dấu hai chấm, giá trị hoặc dấu đóng.
- Một **array** chờ phần tử, dấu phẩy hoặc dấu đóng.
- Một cấu trúc con nằm trong object hoặc array cha.

Stack giữ các khung ngữ cảnh lồng nhau. Mỗi khung có thể lưu **loại cấu trúc** và **trạng thái đang chờ**, phức tạp hơn việc chỉ ghi một ký tự ngoặc.

### 9.3. XML và tên thẻ

Ví dụ:

~~~xml
<course>
  <lesson>
    <title>Logic</title>
  </lesson>
</course>
~~~

Với cú pháp XML, thẻ đóng phải tương ứng với thẻ mở ở mức hiện tại. Có thể dùng stack để ghi nhớ tên các thẻ chưa đóng. Cũng cần một bộ phân tích xử lý thuộc tính, chuỗi ký tự và các quy tắc XML khác.

**Một stack giúp quản lý việc lồng nhau, nhưng không tự động thực thi toàn bộ chuẩn định dạng.** Trong ứng dụng thật, nên dùng parser đã được kiểm chứng cho JSON, XML và các định dạng đầu vào không tin cậy.

## 10. Đệ quy: cấu trúc lồng nhau trong chương trình

**Đệ quy (recursion)** xảy ra khi một hàm gọi lại chính nó trực tiếp hoặc gián tiếp. Nó rất tự nhiên với cấu trúc cây: xử lý một nút, rồi tiếp tục xử lý các nút con có cùng dạng.

Ví dụ tổng các số trong một danh sách lồng nhau:

~~~text
[1, [2, 3], [4, [5]], 6]
~~~

Kết quả mong muốn là \(1+2+3+4+5+6=21\).

### 10.1. Mã đệ quy

~~~python
def tong_so_long_nhau(du_lieu):
    if type(du_lieu) is int:
        return du_lieu

    if type(du_lieu) is not list:
        raise ValueError("Chi cho phep int hoac list")

    tong = 0
    for phan_tu in du_lieu:
        tong += tong_so_long_nhau(phan_tu)
    return tong


print(tong_so_long_nhau([1, [2, 3], [4, [5]], 6]))  # 21
~~~

Hàm có hai tình huống:

1. **Trường hợp cơ sở:** Nếu đầu vào là một số nguyên, trả về số đó.
2. **Trường hợp đệ quy:** Nếu đầu vào là danh sách, gọi lại hàm cho từng phần tử rồi cộng kết quả.

Mỗi lần gọi phải có tiến triển tới trường hợp cơ sở. Với đầu vào hữu hạn là các danh sách thuần túy không chứa chu trình tham chiếu, quá trình trên có thể kết thúc. Nếu cấu trúc là đồ thị có chu trình hoặc quá sâu, ta cần cơ chế khác.

### 10.2. Call stack giữ điều gì?

Giả sử gọi:

~~~text
tong_so_long_nhau([1, [2, 3]])
~~~

Khi chương trình đến danh sách con **[2, 3]**, lời gọi ngoài vẫn chưa hoàn tất. Hệ thống cần giữ thông tin để **quay lại đúng nơi đang dừng** sau khi xử lý danh sách con. Trong nhiều mô hình chạy chương trình, đó là vai trò của **call stack**.

Một **stack frame (khung ngăn xếp)** có thể biểu diễn:

- Thông tin để quay về vị trí gọi.
- Tham số hoặc tham chiếu tới tham số.
- Một số biến cục bộ và trạng thái tính toán trung gian.
- Thông tin cần thiết do trình biên dịch hoặc bộ thông dịch quyết định.

~~~mermaid
flowchart TD
    A["Frame ngoài: xử lý [1, [2, 3]]"] --> B["Frame con: xử lý [2, 3]"]
    B --> C["Frame lá: xử lý số 2"]
    C --> D["Trả về 2, quay lại frame con"]
    D --> E["Xử lý số 3, trả tổng 5"]
    E --> F["Quay lại frame ngoài, trả tổng 6"]
~~~

Chương trình có thể hiện thực call stack theo các cách khác nhau. Không nên hiểu rằng **mọi đối tượng Python nằm trực tiếp trên vùng nhớ stack của CPU**; đối tượng Python thường được cấp phát và quản lý bởi runtime. Khái niệm **khung lời gọi** hữu ích để hiểu thứ tự thực thi, dù chi tiết cấp phát vật lý tùy ngôn ngữ và runtime.

### 10.3. Vì sao đệ quy dùng bộ nhớ?

Đặt \(N\) là tổng số phần tử/nút cần thăm và \(d\) là độ sâu lồng nhau lớn nhất.

- Một lần đi qua từng nút, nếu mỗi nút được xử lý số lần hằng số, có thời gian **O(N)**.
- Độ sâu tối đa của chuỗi lời gọi là **O(d)**; phần bộ nhớ cho các khung lời gọi có thể là **O(d)** khi mỗi khung dùng lượng bộ nhớ phụ bị chặn.
- Ngoài call stack, cấu trúc dữ liệu ban đầu vẫn chiếm bộ nhớ của riêng nó.

Trong Python, **giới hạn đệ quy** có thể khiến chương trình ném **RecursionError** khi danh sách lồng nhau quá sâu. Điều đó không phải là bằng chứng cấu trúc không hợp lệ về mặt toán học, mà là giới hạn của cách thực hiện và môi trường chạy.

## 11. Call stack và cấu trúc dữ liệu stack: giống và khác

Cả hai tuân theo nguyên tắc vào sau ra trước, nhưng nên phân biệt:

| Khái niệm | Mục đích | Ai sử dụng/quản lý? |
| --- | --- | --- |
| **Stack như ADT** | Lưu phần tử theo quy tắc push/pop | Thuật toán hoặc chương trình |
| **Call stack** | Lưu trạng thái các lời gọi hàm đang hoạt động | Ngôn ngữ, trình biên dịch, runtime và môi trường thực thi |
| **Stack memory của luồng** | Vùng bộ nhớ dành cho ngăn xếp thực thi theo thiết kế hệ thống | Hệ điều hành/runtime và cơ chế thực thi |
| **Heap memory** | Cấp phát dữ liệu có vòng đời linh hoạt | Bộ quản lý bộ nhớ và runtime |

**ADT (abstract data type)** mô tả hành vi của cấu trúc dữ liệu, không bắt buộc một cách cấp phát cụ thể. Còn vùng stack của luồng là chi tiết thực thi thường đi cùng quy ước gọi hàm, thanh ghi và quản lý bộ nhớ.

Trong nhiều hệ thống, mỗi **thread** có ngăn xếp lời gọi riêng; nhiều thread có thể chia sẻ các đối tượng trên heap. Chi tiết này tùy hệ điều hành và runtime.

### 11.1. Stack pointer và stack frame

Ở cấp máy, một kiến trúc có thể dùng **stack pointer** để chỉ vị trí liên quan đến đỉnh vùng ngăn xếp thực thi. Lệnh gọi và trở về có thể quản lý địa chỉ trở về và trạng thái theo **quy ước gọi hàm (calling convention)**.

Không phải ngôn ngữ hay kiến trúc nào cũng dùng cùng cách tổ chức. Trình biên dịch có thể tối ưu một lời gọi, giữ biến trong thanh ghi hoặc loại bỏ khung trung gian. Vì vậy **mô hình call stack** là cách hiểu hành vi chung, còn chi tiết phần cứng phải dựa trên kiến trúc và runtime cụ thể.

### 11.2. Tràn stack và giới hạn thực tế

Nếu đệ quy vô hạn hoặc quá sâu, chương trình có thể cạn vùng nhớ dành cho khung lời gọi hoặc vượt giới hạn do runtime đặt ra.

Ví dụ:

~~~python
def dem_ma_khong_dung(n):
    return dem_ma_khong_dung(n + 1)
~~~

Hàm không có trường hợp cơ sở, nên sẽ tiếp tục gọi cho đến khi gặp giới hạn của môi trường thực thi, thay vì tự tạo ra một kết quả.

Để tránh rủi ro trong ứng dụng:

- Phải có **điều kiện dừng đúng** và chứng minh đầu vào tiến dần đến điều kiện đó.
- Đặt **giới hạn độ sâu** cho dữ liệu người dùng có thể điều khiển.
- Với cấu trúc rất sâu, cân nhắc **stack tường minh** thay cho đệ quy.
- Kiểm thử trường hợp sâu nhất, trường hợp rỗng và đầu vào sai.
- Không giả định một runtime tự tối ưu **đệ quy đuôi**: Python không bảo đảm tối ưu hóa lời gọi đuôi theo cách loại bỏ khung.

## 12. Chuyển xử lý đệ quy thành stack tường minh

Ta có thể dùng danh sách làm stack để duyệt dữ liệu lồng nhau mà không dùng lời gọi đệ quy cho từng mức.

### 12.1. Phiên bản lặp của bài toán tổng số

~~~python
def tong_so_bang_stack(du_lieu):
    stack = [du_lieu]
    tong = 0

    while stack:
        hien_tai = stack.pop()

        if type(hien_tai) is int:
            tong += hien_tai
        elif type(hien_tai) is list:
            for phan_tu in hien_tai:
                stack.append(phan_tu)
        else:
            raise ValueError("Chi cho phep int hoac list")

    return tong


print(tong_so_bang_stack([1, [2, 3], [4, [5]], 6]))  # 21
~~~

Thuật toán xử lý mỗi số hoặc danh sách một lần đối với cấu trúc hữu hạn không có tham chiếu vòng, nên thời gian là **O(N)** theo số phần tử/nút. Stack tường minh có thể chứa nhiều phần tử cùng chờ xử lý; giới hạn bộ nhớ không nhất thiết chỉ bằng **độ sâu d**. Với một danh sách phẳng gồm N phần tử, khi đẩy tất cả phần tử lên stack, bộ nhớ phụ có thể là **O(N)**.

Đây là một khác biệt quan trọng giữa:

- Thuật toán kiểm tra ngoặc: stack lưu **độ sâu mở chưa đóng**, tối đa O(d).
- Duyệt danh sách ở đoạn mã trên: stack lưu **các tác vụ còn chờ**, có thể nhiều hơn d.

Nếu cần giữ thứ tự duyệt trái sang phải, đoạn mã có thể đẩy các phần tử theo thứ tự ngược khi lấy bằng pop. Đối với phép **cộng số nguyên**, thứ tự không làm đổi kết quả toán học; với các thao tác có tác dụng phụ hoặc kiểu số có vấn đề làm tròn, thứ tự có thể quan trọng.

### 12.2. Duyệt cây theo chiều sâu

Ngăn xếp còn hỗ trợ **DFS (depth-first search)**:

~~~text
push(root)
while stack không rỗng:
    node = pop()
    xử lý node
    push các node con cần thăm
~~~

Trong cây, mỗi nút có một đường đi tới gốc, nên DFS rất phù hợp. Với **đồ thị có chu trình**, cần theo dõi tập đỉnh đã thăm hoặc cơ chế tương đương để tránh lặp vô hạn.

So với BFS dùng **queue**, DFS dùng **stack** nhấn mạnh khám phá sâu một nhánh trước, rồi quay lại các nhánh còn chờ. Hai chiến lược có thứ tự và chi phí bộ nhớ khác nhau tùy cấu trúc dữ liệu.

## 13. Parsing: từ chuỗi phẳng sang cây cú pháp

Một chương trình nguồn thường là chuỗi ký tự. Để hiểu cấu trúc, compiler hoặc interpreter có thể biến nó thành **cây cú pháp trừu tượng (AST)**.

Ví dụ:

~~~text
2 * (3 + 4)
~~~

Một AST có thể được mô tả:

~~~mermaid
flowchart TD
    M["Nhân (*)"] --> N2["Số 2"]
    M --> P["Cộng (+)"]
    P --> N3["Số 3"]
    P --> N4["Số 4"]
~~~

Dấu ngoặc trong chuỗi đầu vào giúp xác định nhóm **3 + 4** được xử lý cùng nhau. Trong AST, **quan hệ cha–con** đã ghi lại cấu trúc ưu tiên, nên có thể không cần giữ các dấu ngoặc như những nút riêng.

### 13.1. Recursive descent parser

Một **bộ phân tích cú pháp đệ quy từ trên xuống** có thể có một hàm cho mỗi thành phần của văn phạm. Khi gặp cấu trúc con, nó gọi hàm xử lý cấu trúc con; khi thành phần con kết thúc, nó trở lại thành phần cha.

Ví dụ văn phạm đơn giản cho danh sách lồng nhau:

~~~text
value    := integer | list
list     := "[" elements? "]"
elements := value ("," value)*
~~~

Các chuỗi token có thể được phân tích:

~~~text
[1, 2]
[1, [2, 3]]
[[1], [], [2, [3]]]
~~~

Trong khi phân tích **[1, [2, 3]]**:

1. Parser thấy dấu mở danh sách ngoài.
2. Đọc giá trị 1.
3. Đọc dấu phẩy và thấy danh sách con bắt đầu.
4. Bắt đầu lời gọi xử lý danh sách con, rồi đọc 2 và 3.
5. Đóng danh sách con, trở lại vị trí của danh sách ngoài.
6. Đóng danh sách ngoài, hoàn tất.

### 13.2. Ví dụ parser mini với token đã tách

Ví dụ dưới đây **không phải parser JSON**. Nó giả định đầu vào đã được tách thành token là số nguyên không âm, dấu ngoặc vuông và dấu phẩy.

~~~python
def parse_value(tokens, vi_tri):
    if vi_tri >= len(tokens):
        raise ValueError("Thieu gia tri")

    token = tokens[vi_tri]

    if token != "[":
        if not token.isdecimal():
            raise ValueError(f"Can so nguyen tai {vi_tri}")
        return int(token), vi_tri + 1

    ket_qua = []
    vi_tri += 1

    if vi_tri < len(tokens) and tokens[vi_tri] == "]":
        return ket_qua, vi_tri + 1

    while True:
        gia_tri, vi_tri = parse_value(tokens, vi_tri)
        ket_qua.append(gia_tri)

        if vi_tri >= len(tokens):
            raise ValueError("Thieu dau dong ]")

        if tokens[vi_tri] == "]":
            return ket_qua, vi_tri + 1

        if tokens[vi_tri] != ",":
            raise ValueError("Can dau phay giua cac gia tri")

        vi_tri += 1


def parse_document(tokens):
    gia_tri, vi_tri = parse_value(tokens, 0)
    if vi_tri != len(tokens):
        raise ValueError("Con token du")
    return gia_tri


tokens = ["[", "1", ",", "[", "2", ",", "3", "]", "]"]
print(parse_document(tokens))  # [1, [2, 3]]
~~~

Trường hợp thiếu dấu đóng, thừa dấu phẩy hoặc còn token sau khi kết thúc đều cần được nhận diện. Mỗi lời gọi đệ quy xử lý một mức danh sách con, nên số mức lồng nhau làm tăng độ sâu call stack.

Ví dụ cố ý giới hạn phạm vi để trình bày ý tưởng. Trong phần mềm thực, parser phải xử lý **tokenizer, giới hạn tài nguyên, báo lỗi, kiểu dữ liệu và cú pháp đầy đủ** của định dạng được hỗ trợ.

## 14. Không phải cấu trúc lồng nhau nào cũng là toàn bộ bài toán

Một PDA rất mạnh khi nhận diện **dạng lồng nhau**, nhưng các ứng dụng còn nhiều yêu cầu ngoài kiểm tra ngoặc.

| Nhiệm vụ | Stack giúp gì? | Điều còn cần |
| --- | --- | --- |
| Kiểm tra ngoặc nhiều loại | Nhớ loại ngoặc mở gần nhất | Quy tắc cho ký tự khác và cách báo lỗi |
| Phân tích biểu thức | Nhớ cấu trúc nhóm và ngữ cảnh đang xử lý | Độ ưu tiên toán tử, cú pháp toán hạng |
| Phân tích JSON | Nhớ object/array đang mở | Lexer, quy tắc chuỗi, số, dấu phẩy, dấu hai chấm |
| Phân tích XML | Ghi nhớ thẻ mở chưa đóng | Tên thẻ, thuộc tính, entity và quy tắc XML |
| Phân tích mã nguồn | Theo dõi khối và lời gọi lồng nhau | Kiểm tra kiểu, phạm vi biến, bảng ký hiệu, ngữ nghĩa |
| Duyệt thư mục/cây | Nhớ nút và tác vụ còn chờ | Quyền truy cập, chu trình liên kết, lỗi I/O |
| Lời gọi hàm | Nhớ điểm trở về và khung thực thi | Bộ nhớ, ngoại lệ, lập lịch, tương tác trạng thái |

**Cân bằng ngoặc là một bài toán hẹp.** Chuỗi có ngoặc đúng cặp vẫn có thể không phải JSON hợp lệ, câu lệnh hợp lệ về mặt cú pháp vẫn có thể sai kiểu hoặc vi phạm quy tắc nghiệp vụ.

Một bộ phân tích cần nhận diện những lớp vấn đề khác nhau:

~~~mermaid
flowchart TD
    C["Chuỗi đầu vào"] --> L["Lexing: nhận diện token"]
    L --> P["Parsing: xây dựng cấu trúc lồng nhau"]
    P --> S["Kiểm tra ngữ nghĩa: tên, kiểu, phạm vi"]
    S --> E["Thực thi hoặc chuyển đổi"]
    L --> X["Lỗi từ vựng"]
    P --> Y["Lỗi cú pháp"]
    S --> Z["Lỗi ngữ nghĩa"]
~~~

Những bước thực tế có thể được kết hợp hoặc thiết kế theo nhiều cách; sơ đồ minh họa **vai trò**, không bắt buộc một kiến trúc duy nhất.

## 15. Khi stack gặp giới hạn bộ nhớ thật

Trong lý thuyết, PDA thường được giả định có thể sử dụng stack dài **không bị chặn trước**. Nhưng máy tính vật lý có RAM hữu hạn, hệ điều hành đặt hạn mức bộ nhớ và mỗi tiến trình hoặc luồng có giới hạn thực thi.

### 15.1. Giới hạn độ sâu là quyết định kỹ thuật

Một parser dùng đệ quy để xử lý dữ liệu do người ngoài cung cấp có thể gặp đầu vào rất sâu:

~~~text
[[[[[[[[ ... rất nhiều dấu mở ... ]]]]]]]]
~~~

Dù chuỗi cân bằng về mặt hình thức, việc đọc nó vẫn tiêu thụ thời gian và bộ nhớ; đệ quy sâu có thể chạm giới hạn của runtime. Vì vậy cần xem xét:

- Giới hạn **độ dài đầu vào**.
- Giới hạn **độ sâu cấu trúc**.
- Giới hạn **số phần tử hoặc số nút**.
- Thời gian tối đa và hành vi khi hủy tác vụ.
- Cách trả lỗi rõ ràng khi vượt giới hạn.

Từ góc nhìn an toàn vận hành, việc từ chối cấu trúc quá sâu **không làm thay đổi sự thật toán học** rằng nó có thể thuộc ngôn ngữ lồng nhau; đó là giới hạn hợp đồng mà dịch vụ chủ động đặt ra.

### 15.2. Áp dụng giới hạn vào bộ kiểm tra ngoặc

Ta có thể bổ sung giới hạn độ sâu cho thuật toán:

~~~python
def ngoac_hop_le_co_gioi_han(chuoi, gioi_han):
    if type(gioi_han) is not int or gioi_han < 0:
        raise ValueError("Gioi han phai la so nguyen khong am")

    cap = {"(": ")", "[": "]", "{": "}"}
    dong = {v: k for k, v in cap.items()}
    stack = []

    for ky_tu in chuoi:
        if ky_tu in cap:
            if len(stack) >= gioi_han:
                return False
            stack.append(ky_tu)
        elif ky_tu in dong:
            if not stack or stack.pop() != dong[ky_tu]:
                return False
        else:
            return False

    return not stack


print(ngoac_hop_le_co_gioi_han("([{}])", 3))  # True
print(ngoac_hop_le_co_gioi_han("([{}])", 2))  # False
~~~

Ở bản giới hạn, kết quả False có thể do **chuỗi sai cú pháp** hoặc **vượt ngưỡng chính sách**. Nếu API cần thông báo chính xác, thay vì chỉ Boolean, hãy trả kết quả có mã lỗi phân biệt hai lý do.

### 15.3. Rủi ro về dữ liệu và tài nguyên

Dữ liệu JSON hoặc XML gửi qua mạng có thể xuất hiện từ nguồn không tin cậy. Không nên tin rằng chỉ cần thông báo **“ngoặc hợp lệ”** là đủ để phân tích an toàn. Phải xem xét thêm kích thước dữ liệu, mã hóa ký tự, số lượng phần tử, giới hạn xử lý, kiểu dữ liệu và các tính năng parser có thể gây tiêu tốn tài nguyên.

Đây là nơi mô hình tính toán kết nối với **quản lý bộ nhớ**, **thông lượng** và **độ trễ** của hệ thống thực tế.

## 16. So sánh các mô hình tính toán theo khả năng ghi nhớ

| Mô hình | Bộ nhớ trừu tượng | Loại khả năng tiêu biểu | Giới hạn cần nhớ |
| --- | --- | --- | --- |
| **Ô-tô-mát hữu hạn (FA)** | Số trạng thái hữu hạn | Nhận diện mẫu chính quy, điều kiện hữu hạn | Không nhận được ngoặc cân bằng với độ sâu tùy ý |
| **PDA** | Trạng thái hữu hạn + một stack không bị chặn trong mô hình | Nhận diện cấu trúc lồng nhau phi ngữ cảnh | Không nhận diện được mọi ngôn ngữ có thể tính toán |
| **Máy Turing** | Băng nhớ đọc/ghi không bị chặn trong mô hình | Mô tả lớp bài toán tính toán tổng quát | Không đồng nghĩa mọi bài toán có thuật toán hay chạy hữu hạn |

Tính năng lực biểu đạt của mô hình có thể hình dung:

~~~mermaid
flowchart TD
    R["Ngôn ngữ chính quy"] --> C["Ngôn ngữ phi ngữ cảnh"]
    C --> T["Ngôn ngữ được máy Turing nhận diện"]
~~~

Các mũi tên ở sơ đồ biểu thị **quan hệ bao hàm**, không phải một thuật toán chuyển đổi bất kỳ chương trình nào thành chương trình khác. Quan hệ này là bao hàm **thực sự**: có ngôn ngữ phi ngữ cảnh không chính quy, và có ngôn ngữ được máy Turing nhận diện nhưng không phi ngữ cảnh.

Để phân biệt tinh hơn, **PDA không tất định** nhận mọi ngôn ngữ phi ngữ cảnh, trong khi **PDA tất định** không nhận được toàn bộ lớp ấy.

### 16.1. Khi nào stack không đủ?

Ngôn ngữ:

\[
L=\{a^n b^n c^n\mid n\ge0\}
\]

yêu cầu ba khối ký tự có **cùng số lượng**. Đây là ví dụ kinh điển về ngôn ngữ **không phi ngữ cảnh**, nên một PDA thông thường không nhận diện được toàn bộ L.

Trực giác: dùng một stack để đếm và đối chiếu khối a với b có thể làm mất thông tin cần để đồng thời kiểm tra thêm khối c. Đó là minh họa; việc chứng minh hình thức cần công cụ như bổ đề bơm cho ngôn ngữ phi ngữ cảnh hoặc lập luận tương đương.

Không nên từ ví dụ này suy ra “máy tính thật chỉ có một stack”. Máy tính đa dụng có nhiều loại bộ nhớ, có thể mô phỏng các cấu trúc khác nhau; **PDA là mô hình trừu tượng** dùng để phân loại năng lực tính toán.

## 17. Quy trình thiết kế bộ kiểm tra cấu trúc lồng nhau

Khi gặp một bài toán mới, có thể làm theo trình tự:

1. **Xác định ngôn ngữ đầu vào:** Chỉ dấu ngoặc, hay còn chữ, số, chuỗi, chú thích, dấu thoát?
2. **Xác định quy tắc lồng nhau:** Những ký hiệu nào mở, ký hiệu nào đóng và cặp tương ứng là gì?
3. **Định nghĩa điều kiện đúng:** Có chấp nhận chuỗi rỗng không? Có cho phép nối tiếp nhiều nhóm không?
4. **Chọn thông tin cần lưu:** Chỉ loại dấu mở, hay thêm trạng thái, vị trí, tên thẻ, loại cấu trúc?
5. **Chọn mô hình:** Stack, parser đệ quy hoặc bộ phân tích theo văn phạm phù hợp.
6. **Nêu bất biến:** Sau mỗi tiền tố hợp lệ, stack biểu diễn chính xác những cấu trúc đang chờ đóng.
7. **Thiết kế tình huống lỗi:** Đóng thừa, đóng sai cặp, mở chưa đóng, ký tự lạ, vượt giới hạn.
8. **Đánh giá độ phức tạp:** Xác định n, độ sâu d và chi phí của mỗi thao tác.
9. **Kiểm tra mức độ đúng:** Phân biệt nhận diện lồng nhau với kiểm tra cú pháp và ngữ nghĩa đầy đủ.
10. **Đặt giới hạn vận hành:** Quy định độ sâu, kích thước, timeout và chính sách báo lỗi cho dữ liệu không tin cậy.

### 17.1. Bảng ca kiểm thử cơ bản

| Đầu vào | Kỳ vọng | Điều được kiểm tra |
| --- | --- | --- |
| Chuỗi rỗng | Hợp lệ | Quy tắc cho phép \(\varepsilon\) |
| **()** | Hợp lệ | Một cặp đơn |
| **()[]{}** | Hợp lệ | Nhiều nhóm nối tiếp |
| **([{}])** | Hợp lệ | Nhiều loại ngoặc lồng nhau |
| **([)]** | Không hợp lệ | Đếm đúng số lượng vẫn không đủ |
| **())** | Không hợp lệ | Dấu đóng thừa |
| **((** | Không hợp lệ | Dấu mở chưa đóng |
| **][** | Không hợp lệ | Sai ngay ở tiền tố đầu |
| **(x)** | Không hợp lệ theo bộ kiểm tra ở Mục 8 | Ký tự ngoài bảng chữ cái |
| Chuỗi hợp lệ nhưng sâu hơn giới hạn | Từ chối theo chính sách | Kiểm tra giới hạn tài nguyên |

Bảng này làm rõ **ngôn ngữ mà chương trình chấp nhận**. Một bộ kiểm tra khác có thể bỏ qua các ký tự không phải ngoặc, nhưng đó là **một đặc tả khác** và phải được nêu rõ.

## 18. Bài tập tự luyện

### Bài 1 — Theo dõi stack

Với chuỗi **{[()]}**, hãy ghi nội dung stack sau mỗi ký tự, từ trái sang phải. Độ sâu lớn nhất bằng bao nhiêu?

### Bài 2 — Phát hiện lỗi sớm

Với **{[(])}**, hãy xác định ký tự đầu tiên khiến thuật toán kiểm tra ngoặc phải từ chối. Giải thích lý do dựa trên phần tử đỉnh stack.

### Bài 3 — Stack và bộ đếm

Giải thích tại sao một bộ đếm tăng khi gặp dấu mở và giảm khi gặp dấu đóng có thể kiểm tra một loại dấu ngoặc, nhưng không đủ khi có nhiều loại dấu ngoặc. Hãy đưa ra phản ví dụ.

### Bài 4 — FA hay PDA?

Xét các yêu cầu:

1. Nhận diện chuỗi nhị phân kết thúc bằng **101**.
2. Nhận diện tất cả chuỗi ngoặc tròn cân bằng với độ sâu không giới hạn.
3. Nhận diện chuỗi ngoặc tròn cân bằng nhưng chỉ cho độ sâu tối đa **3**.

Với mỗi yêu cầu, cho biết máy trạng thái hữu hạn có thể làm được hay không, và stack có giúp ích gì.

### Bài 5 — Văn phạm

Cho văn phạm:

\[
S\rightarrow\varepsilon\mid(S)S.
\]

Hãy cho biết **()()**, **(())**, **(()** và **)(** có thuộc ngôn ngữ được sinh bởi văn phạm này không.

### Bài 6 — Phân biệt kiểm tra ngoặc và parser

Tại sao một chương trình chỉ đếm dấu **{, }, [, ]** không đủ để xác nhận văn bản sau là JSON hợp lệ?

~~~json
{"message": "]", "list": [1, 2]}
~~~

Hãy nêu ít nhất ba điều mà JSON parser phải xử lý thêm ngoài việc đếm dấu.

### Bài 7 — Độ phức tạp

Một chuỗi ngoặc có n ký tự, độ sâu lồng nhau lớn nhất d.

1. Độ phức tạp thời gian của thuật toán ở Mục 8 là bao nhiêu?
2. Bộ nhớ phụ của stack là bao nhiêu?
3. Nếu n rất lớn nhưng d luôn không vượt 4, kết luận gì về bộ nhớ phụ theo n?
4. Nếu n ký tự đều là dấu mở, độ sâu d bằng bao nhiêu?

### Bài 8 — Đệ quy

Với hàm tổng số lồng nhau ở Mục 10, hãy giải thích:

1. Trường hợp cơ sở là gì?
2. Khi gặp danh sách con, chương trình cần nhớ gì để trở lại danh sách cha?
3. Tại sao dữ liệu lồng nhau quá sâu có thể gây lỗi dù cấu trúc hợp lệ về mặt toán học?

### Bài 9 — Stack tường minh

Đoạn mã lặp ở Mục 12 có sử dụng **O(d)** bộ nhớ trong mọi trường hợp không? Xét một danh sách phẳng chứa 10.000 số và mô tả số phần tử có thể đang chờ trong stack.

### Bài 10 — Khả năng của mô hình

Giải thích sự khác biệt giữa các ngôn ngữ:

\[
L_1=\{a^n b^n\mid n\ge0\}
\]

và:

\[
L_2=\{a^n b^n c^n\mid n\ge0\}.
\]

Vì sao một PDA nhận được L1, nhưng không có PDA thông thường nào nhận diện toàn bộ L2?

### Bài 11 — Thiết kế parser nhỏ

Thiết kế bước xử lý cho các token của danh sách lồng nhau:

~~~text
[ 1 , [ 2 , 3 ] , [ ] ]
~~~

Hãy nêu những thông tin cần ghi nhớ tại mỗi mức danh sách, và khi nào kết quả danh sách con được đưa vào danh sách cha.

### Bài 12 — Tình huống hệ thống thực tế

Một API nhận JSON do người dùng gửi. Dữ liệu có thể chứa mảng lồng nhau rất sâu. Hãy đề xuất:

1. Hai giới hạn tài nguyên.
2. Một cách phân biệt “sai cú pháp” và “vượt giới hạn”.
3. Vì sao không nên tự viết bộ kiểm tra ngoặc rồi coi đó là parser JSON hoàn chỉnh?
4. Khi chuyển parser đệ quy thành parser sử dụng stack tường minh, vấn đề nào được giải quyết và vấn đề nào vẫn còn?

## 19. Gợi ý lời giải

**Bài 1.** Stack lần lượt: **{**, **{[**, **{[(**, **{[**, **{**, **rỗng**. Độ sâu lớn nhất bằng **3**.

**Bài 2.** Sau ba dấu mở **{[(**, đỉnh là **(**. Ký tự tiếp theo **]** yêu cầu dấu mở **[**, nên bị từ chối ngay tại đó.

**Bài 3.** Với chỉ một loại ngoặc, bộ đếm phải không âm ở mọi tiền tố và bằng 0 khi kết thúc. Với nhiều loại, chuỗi **([)]** có số lượng đóng/mở cân bằng cho từng loại nhưng thứ tự sai; chỉ bộ đếm không giữ được dấu mở gần nhất.

**Bài 4.** (1) FA đủ vì chỉ cần nhớ hữu hạn ký tự cuối. (2) Không FA nào nhận được mọi độ sâu; PDA có stack xử lý được. (3) FA vẫn làm được vì độ sâu chỉ có số trường hợp hữu hạn; stack cũng làm được nhưng không bắt buộc theo lý thuyết.

**Bài 5.** **()()** và **(())** thuộc ngôn ngữ. **(()** thiếu dấu đóng, **)(** bắt đầu bằng dấu đóng nên không thuộc.

**Bài 6.** Dấu **]** trong chuỗi **"]"** không phải dấu đóng mảng. Parser phải hiểu ít nhất chuỗi và dấu nháy/thoát, dấu phẩy và dấu hai chấm, kiểu giá trị và vị trí kết thúc cấu trúc.

**Bài 7.** (1) O(n). (2) O(d). (3) Nếu d ≤ 4 và kiểu thông tin mỗi mức có kích thước bị chặn, bộ nhớ phụ O(1) theo n. (4) d = n, stack có thể dùng O(n).

**Bài 8.** (1) Đầu vào là số nguyên, trả về chính số đó. (2) Khung lời gọi giữ thông tin tiếp tục tính tổng và duyệt các phần tử còn lại. (3) Giới hạn call stack hoặc giới hạn đệ quy của runtime có thể bị vượt, dù dữ liệu hợp lệ.

**Bài 9.** **Không**. Với danh sách phẳng 10.000 số, thuật toán đẩy 10.000 phần tử lên stack để chờ xử lý nên bộ nhớ phụ có thể O(N), trong khi độ sâu lồng nhau chỉ nhỏ.

**Bài 10.** L1 cần đối chiếu số a với số b: stack có thể push cho từng a rồi pop cho từng b. L2 yêu cầu thêm khối c bằng đúng cùng số lượng; L2 không phi ngữ cảnh, nên PDA một stack theo mô hình thông thường không nhận diện được toàn bộ.

**Bài 11.** Mỗi mức có thể giữ danh sách đang được xây dựng, trạng thái chờ phần tử/dấu phẩy/dấu đóng và vị trí đầu vào. Khi gặp dấu **]** hợp lệ, hoàn tất danh sách hiện tại và trả kết quả để phần tử ấy được thêm vào danh sách cha.

**Bài 12.** Có thể giới hạn độ dài byte đầu vào và độ sâu lồng nhau; trả mã lỗi khác nhau cho dữ liệu sai cú pháp và quá giới hạn. Bộ kiểm tra ngoặc bỏ sót chuỗi, dấu thoát, dấu phẩy, cú pháp số và nhiều quy tắc khác. Chuyển sang stack tường minh có thể tránh phụ thuộc vào độ sâu call stack của hàm đệ quy, nhưng **không xóa giới hạn bộ nhớ tổng, thời gian xử lý hoặc yêu cầu parser đúng cú pháp**.

## 20. Danh sách tự kiểm tra

Trước khi xây dựng một bộ kiểm tra cấu trúc lồng nhau, hãy tự hỏi:

- [ ] Đã định nghĩa chính xác bảng chữ cái, token và phạm vi cú pháp chưa?
- [ ] Đã xác định **mỗi dấu mở khớp với dấu đóng nào**?
- [ ] Stack cần lưu loại dấu, vị trí hay trạng thái parser nào?
- [ ] Đã kiểm tra lỗi **đóng quá sớm**, **đóng sai loại** và **mở chưa đóng**?
- [ ] Có điều kiện **đọc hết đầu vào** trước khi chấp nhận không?
- [ ] Đã phân biệt **kiểm tra ngoặc** với **kiểm tra cú pháp đầy đủ**?
- [ ] Khi dùng đệ quy, có trường hợp cơ sở và giới hạn độ sâu không?
- [ ] Khi dùng stack tường minh, đã ước lượng đúng số phần tử có thể đang chờ chưa?
- [ ] Đã đánh giá thời gian O(n) và bộ nhớ theo độ sâu hoặc số tác vụ còn chờ chưa?
- [ ] Đã đặt giới hạn kích thước và độ sâu cho dữ liệu không tin cậy chưa?
- [ ] Đã kiểm tra lỗi kiểu dữ liệu, chuỗi, dấu thoát và timeout khi tích hợp parser trong hệ thống thực tế chưa?
- [ ] Đã xác định rõ mô hình lý thuyết có stack không giới hạn khác với tài nguyên hữu hạn của máy tính thật như thế nào?

## 21. Tổng kết

**Stack** cung cấp cơ chế **vào sau, ra trước**, thích hợp để nhớ cấu trúc nào được mở gần nhất và cần được đóng trước. Máy trạng thái hữu hạn không đủ để nhận diện dấu ngoặc cân bằng ở độ sâu không bị chặn, nhưng **pushdown automaton** có thể làm việc này bằng cách phối hợp trạng thái điều khiển với stack.

Hệ thống có stack liên kết chặt với **văn phạm phi ngữ cảnh**, **phân tích cú pháp**, **cây cấu trúc**, **đệ quy** và **call stack**. Trong thuật toán kiểm tra ngoặc, n ký tự được xử lý trong O(n) thời gian và dùng O(d) bộ nhớ phụ với d là độ sâu lớn nhất. Khi xử lý dữ liệu tổng quát, chi phí còn tùy số phần tử chờ và cách quản lý trạng thái.

Trong ứng dụng thực, **cú pháp lồng nhau đúng** mới là một phần của yêu cầu. Hệ điều hành và runtime giới hạn bộ nhớ, mạng có thể cung cấp dữ liệu lỗi hoặc quá lớn, cơ sở dữ liệu và chương trình có thêm ràng buộc ngữ nghĩa. Hiểu mô hình tính toán giúp người học biết **stack giải quyết được loại vấn đề nào**, đồng thời biết lúc nào phải bổ sung parser, kiểm tra kiểu, giới hạn tài nguyên và kiểm thử hệ thống để chương trình vận hành đúng.

