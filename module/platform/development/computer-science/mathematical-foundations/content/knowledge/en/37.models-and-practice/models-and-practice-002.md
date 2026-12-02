# Chọn mô hình tập hợp, quan hệ, hàm hoặc đồ thị

Một bài toán phần mềm có thể được mô tả bằng nhiều cấu trúc toán học. Danh sách người dùng có thể được nhìn như một tập hợp; việc người dùng đăng ký khóa học là một quan hệ; việc gán mỗi khóa học cho một người phụ trách có thể là một hàm; các điều kiện tiên quyết giữa khóa học tạo thành một đồ thị có hướng.

Các cách nhìn này liên hệ với nhau, nhưng làm nổi bật những câu hỏi khác nhau. Chọn mô hình phù hợp giúp biểu diễn đúng yêu cầu, viết điều kiện kiểm tra được và chọn thuật toán có căn cứ. Trong chương **Mô hình và thực hành**, mục tiêu là đi từ mô tả nghiệp vụ đến cấu trúc toán học mà vẫn giữ những thông tin cần thiết.

## 1. Bắt đầu từ câu hỏi và loại đối tượng

Xét một nền tảng học tập có người dùng, khóa học, đăng ký, người phụ trách và điều kiện tiên quyết. Trước khi chọn cấu trúc dữ liệu, hãy xác định:

1. Những loại đối tượng nào tồn tại?
2. Hai đối tượng có thể liên hệ với nhau theo bao nhiêu cách?
3. Với mỗi đầu vào, có bắt buộc tồn tại một đầu ra duy nhất không?
4. Thứ tự, số lần xuất hiện hoặc thời điểm có quan trọng không?
5. Cần hỏi về thành viên, kết nối trực tiếp hay cả chuỗi kết nối?

Ví dụ, câu “người học đang có khóa nào” và câu “người học từng đăng ký khóa nào vào những học kỳ nào” không cần cùng một mức thông tin. Nếu mô hình đầu chỉ lưu một tập khóa học, nó sẽ không trả lời được lịch sử nhiều lần đăng ký.

Một mô hình cần đủ để trả lời câu hỏi đã đặt ra. Thêm cấu trúc có thể giúp giải quyết câu hỏi mới, nhưng cũng tạo thêm giả thiết và chi phí.

## 2. Tập hợp: khi trọng tâm là thành viên và phép chọn

Một tập hợp mô tả những phần tử thuộc một loại hoặc thỏa một điều kiện. Ví dụ:

\[
U=\{\text{Lan},\text{Minh},\text{An}\},
\qquad
C=\{A,B,C_1,D\},
\]

trong đó `U` là tập người dùng, còn tập khóa học dùng các định danh `A`, `B`, `C1`, `D`. Tên tập `C` và định danh khóa `C1` được phân biệt để tránh nhập nhằng.

Có thể định nghĩa:

\[
T\subseteq U
\]

là tập người dùng được phép phụ trách khóa học. Các câu hỏi tự nhiên là:

- `Lan` có thuộc `U` không?
- Những người dùng nào vừa thuộc nhóm đã xác minh vừa thuộc nhóm đang hoạt động?
- Những khóa học nào có trong danh mục nhưng chưa được mở?

Nếu `V` là nhóm đã xác minh và `H` là nhóm đang hoạt động, thì:

\[
V\cap H
\]

là nhóm thỏa cả hai điều kiện. Nếu `O` là các khóa đã mở, thì \(C\setminus O\) là các khóa trong danh mục chưa mở.

### Những thông tin tập hợp không giữ

Tập hợp không có thứ tự và không ghi số lần xuất hiện:

\[
\{A,B,A\}=\{A,B\}.
\]

Vì vậy:

- Nếu cần thứ tự học, có thể cần một dãy hoặc một quan hệ thứ tự.
- Nếu cần đếm số lần truy cập từng khóa, có thể cần đa tập hoặc hàm đếm.
- Nếu cần lịch sử từng lần đăng ký, có thể cần các bản ghi có định danh và thời gian.

Không nên dùng tập hợp rồi kỳ vọng khôi phục thông tin đã bị loại bỏ.

### Tập hợp hữu hạn và cách biểu diễn trong chương trình

Một tập hợp có thể được lưu bằng bảng băm, cây cân bằng, mảng đã sắp xếp hoặc vector bit. Cấu trúc toán học xác định ý nghĩa; cấu trúc dữ liệu quyết định các thao tác có chi phí ra sao.

Ví dụ, với miền định danh nhỏ và cố định, vector bit thuận tiện cho kiểm tra thành viên và phép giao. Với miền thưa và lớn, lưu riêng các phần tử đang có có thể tiết kiệm hơn. Không thể suy ra “tra cứu luôn là `O(1)`” chỉ từ việc mô hình dùng tập hợp.

## 3. Quan hệ: khi một đối tượng có thể gắn với nhiều đối tượng

Tích Descartes:

\[
U\times C=\{(u,c):u\in U,\;c\in C\}
\]

chứa mọi cặp người dùng–khóa học. Quan hệ đăng ký là một tập con:

\[
E\subseteq U\times C.
\]

Cặp \((u,c)\in E\) nghĩa là người dùng `u` đăng ký khóa `c` trong phạm vi thời gian mà mô hình đang xét.

Ví dụ:

\[
E=\{(\text{Lan},A),(\text{Lan},B),(\text{Minh},A)\}.
\]

Quan hệ này cho phép:

- Một người dùng đăng ký nhiều khóa.
- Một khóa có nhiều người dùng đăng ký.
- Một người dùng chưa đăng ký khóa nào.
- Một khóa chưa có ai đăng ký.

Đó là lý do không thể tự coi đăng ký là một hàm từ người dùng sang khóa học duy nhất.

### Truy vấn quan hệ bằng tập hợp

Các khóa của người dùng `u` là:

\[
E[u]=\{c\in C:(u,c)\in E\}.
\]

Những người học khóa `c` là:

\[
E^{-1}[c]=\{u\in U:(u,c)\in E\}.
\]

Quan hệ nghịch đảo:

\[
E^{-1}=\{(c,u):(u,c)\in E\}\subseteq C\times U
\]

đổi hướng nhìn nhưng không mất thông tin. Tuy nhiên, nó không nhất thiết là một hàm.

Nếu `K ⊆ U × C` là quan hệ đã hoàn thành, có thể tìm người học đã đăng ký nhưng chưa hoàn thành khóa `c`:

\[
\{u\in U:(u,c)\in E\land(u,c)\notin K\}.
\]

Mô hình dùng tập hợp và quan hệ cùng lúc: quan hệ là một tập các cặp có cấu trúc.

## 4. Hàm: khi mỗi đầu vào có đúng một đầu ra

Một hàm toàn phần:

\[
f:C\to T
\]

gán cho **mỗi khóa học** đúng một người phụ trách đủ điều kiện.

Điều kiện tương ứng nếu biểu diễn bằng quan hệ \(P\subseteq C\times T\) là:

\[
\forall c\in C,\;\exists!t\in T:\;(c,t)\in P.
\]

Ký hiệu \(\exists!\) nghĩa là “tồn tại duy nhất”, gồm hai yêu cầu:

1. **Tồn tại:** khóa học nào cũng có người phụ trách.
2. **Duy nhất:** một khóa không có hai người phụ trách khác nhau trong mô hình này.

Một người vẫn có thể phụ trách nhiều khóa. Hàm không tự yêu cầu các đầu vào khác nhau có đầu ra khác nhau.

### Hàm toàn phần hay hàm riêng phần?

Nếu khóa nháp chưa cần người phụ trách, có thể dùng:

- Một hàm riêng phần \(f:C\rightharpoonup T\), chỉ xác định trên các khóa đã được gán.
- Một hàm toàn phần trên miền nhỏ hơn, chẳng hạn \(f:C_{\mathrm{published}}\to T\).
- Một hàm sang kiểu giá trị tùy chọn, trong đó trạng thái chưa gán được biểu diễn tường minh.

Ba cách có thể phục vụ những thiết kế khác nhau. Cần phân biệt “chưa gán”, “không tồn tại người phù hợp” và “dữ liệu bị thiếu” nếu nghiệp vụ xem chúng là các trạng thái khác nhau.

### Hàm đơn ánh, toàn ánh, song ánh

- **Đơn ánh:** \(f(c_1)=f(c_2)\Rightarrow c_1=c_2\). Trong ví dụ, không người nào phụ trách hai khóa khác nhau.
- **Toàn ánh:** mọi người trong `T` đều là người phụ trách của ít nhất một khóa.
- **Song ánh:** vừa đơn ánh vừa toàn ánh.

Không thêm các tính chất này nếu yêu cầu không có. Chẳng hạn, một hàm băm không được mặc nhiên xem là đơn ánh; nếu miền đầu vào hữu hạn lớn hơn miền đầu ra, nguyên lý Dirichlet còn bảo đảm có va chạm.

### Hàm trả về tập hợp

Quan hệ đăng ký có thể được biểu diễn tương đương bằng một hàm:

\[
e:U\to\mathcal P(C),
\qquad e(u)=\{c:(u,c)\in E\},
\]

trong đó \(\mathcal P(C)\) là tập lũy thừa của `C`. Lúc này, mỗi người dùng có đúng **một tập khóa học**, tập đó có thể rỗng hoặc chứa nhiều phần tử.

Điều này khác với \(U\to C\). Ghi rõ đối miền tránh nhầm “mỗi người dùng có một kết quả” với “mỗi người dùng có một khóa học”.

## 5. Đồ thị: khi cần đường đi, phụ thuộc hoặc kết nối

Một đồ thị có hướng đơn giản có dạng:

\[
G=(V,R),\qquad R\subseteq V\times V.
\]

Như vậy, một quan hệ nhị phân trên cùng một tập có thể được nhìn thành đồ thị có hướng. Sự khác biệt nằm ở cách khai thác: cách nhìn đồ thị làm nổi bật đường đi, chu trình, thành phần liên thông và các thuật toán duyệt.

Với điều kiện tiên quyết giữa khóa học, đặt:

\[
V=C,
\qquad
R=\{(A,B),(A,C_1),(B,D),(C_1,D)\}.
\]

Quy ước cạnh \(p\to c\) nghĩa là phải hoàn thành `p` trước khi học `c`.

```text
      A
     / \
    v   v
    B   C1
     \ /
      v
      D
```

Cần ghi rõ hướng cạnh. Nếu một phần chương trình hiểu `p → c` là “p là tiên quyết của c”, phần khác hiểu là “p phụ thuộc c”, các thuật toán có thể đúng về mặt kỹ thuật nhưng trả lời ngược câu hỏi.

### Cạnh trực tiếp và đường đi là hai khái niệm

Trong ví dụ:

\[
(A,D)\notin R,
\]

nhưng có đường đi từ `A` đến `D`. Gọi \(R^+\) là bao đóng bắc cầu, gồm các cặp có đường đi độ dài ít nhất 1. Khi đó:

\[
(A,D)\in R^+.
\]

Bao đóng phản xạ bắc cầu \(R^*\) cho phép đường đi độ dài 0, nên luôn chứa \((c,c)\). Nếu đang hỏi “những khóa tiên quyết thực sự của c”, cần tránh tự thêm chính `c` chỉ vì dùng nhầm \(R^*\) thay cho \(R^+\).

### Chu trình và tính khả thi

Nếu mỗi cạnh yêu cầu hoàn thành trước một cách nghiêm ngặt, một chu trình:

\[
c_1\to c_2\to\cdots\to c_k\to c_1
\]

đòi hỏi:

\[
t(c_1)<t(c_2)<\cdots<t(c_k)<t(c_1),
\]

mâu thuẫn. Vì vậy, mô hình tiên quyết nghiêm ngặt cần đồ thị có hướng không chu trình, hay DAG.

Với DAG, một thứ tự topo sắp các khóa sao cho mọi cạnh đi từ trước ra sau. Đồ thị có thể có nhiều thứ tự topo; không nên biến một thứ tự cụ thể thành quy tắc bắt buộc nếu mô hình chỉ yêu cầu quan hệ trước–sau.

## 6. Một mô hình kết hợp hoàn chỉnh

Giả sử cần xác định người học nào đủ điều kiện học khóa `D`. Ta dùng:

| Thành phần | Mô hình | Ý nghĩa |
| --- | --- | --- |
| Người dùng | Tập `U` | Các đối tượng được xét |
| Khóa học | Tập `C` | Danh mục hợp lệ |
| Người được phụ trách | Tập `T ⊆ U` | Nhóm có vai trò thích hợp |
| Đăng ký | Quan hệ `E ⊆ U × C` | Người nào đăng ký khóa nào |
| Hoàn thành | Quan hệ `K ⊆ U × C` | Người nào hoàn thành khóa nào |
| Người phụ trách | Hàm `f: C → T` nếu mọi khóa đều phải được gán | Mỗi khóa có một người phụ trách |
| Tiên quyết | Đồ thị `G = (C, R)` | Phụ thuộc giữa các khóa |

Định nghĩa tập mọi tiên quyết theo đường đi:

\[
Anc(c)=\{p\in C:(p,c)\in R^+\}.
\]

Một chính sách đủ điều kiện có thể là:

\[
Eligible(u,c)
\iff u\in U\land c\in C
\land\forall p\in Anc(c):\;(u,p)\in K.
\]

Nếu chính sách còn yêu cầu đã đăng ký hoặc chưa hoàn thành chính khóa đó, thêm các điều kiện tương ứng. Không nên âm thầm đưa chúng vào định nghĩa chỉ vì thấy hợp lý.

Với đồ thị hình thoi ở trên:

\[
Anc(D)=\{A,B,C_1\}.
\]

- Lan đã hoàn thành `{A, B}`: chưa đủ điều kiện học `D`.
- Minh đã hoàn thành `{A, B, C1}`: đủ điều kiện học `D`.
- Một người chưa hoàn thành khóa nào vẫn có thể đủ điều kiện học `A`, vì tập tiên quyết của `A` rỗng.

Mệnh đề với mọi phần tử của tập rỗng là đúng. Đây là lý do hình thức khiến khóa không có tiên quyết không đòi thêm một trường hợp giả tạo trong công thức.

### Khi nào chỉ kiểm tra tiên quyết trực tiếp là đủ?

Nếu dữ liệu hoàn thành luôn có tính chất: hoàn thành một khóa kéo theo đã hoàn thành mọi tiên quyết của nó, việc kiểm tra các cạnh trực tiếp có thể đủ để suy ra các tiên quyết xa hơn.

Nếu dữ liệu có thể được nhập thủ công hoặc chuyển đổi từ hệ thống khác, tính chất đó có thể không được bảo đảm. Khi đó, kiểm tra chỉ `B` và `C1` không tự chứng minh người học đã hoàn thành `A`. Cần chọn chính sách rõ ràng và kiểm tra bất biến dữ liệu phù hợp.

## 7. Quan hệ nhiều ngôi: đừng ép mọi dữ liệu thành một cặp

Đăng ký theo học kỳ cần ba thành phần:

\[
E_{\mathrm{term}}\subseteq U\times C\times S,
\]

với `S` là tập học kỳ. Một bộ \((u,c,s)\) cho biết ai đăng ký khóa nào trong kỳ nào.

Giả sử dữ liệu chỉ có:

\[
(\text{Lan},A,S_1),
\qquad
(\text{Minh},A,S_2).
\]

Nếu tách thành hai quan hệ chiếu:

\[
E_{UC}=\{(\text{Lan},A),(\text{Minh},A)\},
\]

\[
E_{CS}=\{(A,S_1),(A,S_2)\},
\]

rồi nối lại theo khóa học, ta tạo ra cả:

\[
(\text{Lan},A,S_2),
\qquad
(\text{Minh},A,S_1),
\]

vốn không có trong dữ liệu gốc. Phép chiếu đã mất thông tin về bộ ba nào đi cùng nhau.

Do đó, chuyển một quan hệ nhiều ngôi thành các quan hệ hai ngôi cần điều kiện để phép ghép không sinh dữ liệu giả. Không thể coi việc “vẽ mọi thứ bằng cạnh” luôn bảo toàn đủ ngữ nghĩa.

Một cách biểu diễn đồ thị khác là tạo một đỉnh riêng cho **lần đăng ký**, rồi nối đỉnh đó tới người học, khóa học và học kỳ. Định danh lần đăng ký giữ được liên kết chung giữa các thuộc tính.

## 8. Đồ thị đơn giản có thể chưa đủ

### Nhiều cạnh và thuộc tính cạnh

Nếu hai thành phố có nhiều chuyến xe, một tập cạnh đơn giản giữa các cặp thành phố không phân biệt được từng chuyến. Có thể cần đa đồ thị hoặc coi mỗi chuyến là một đối tượng có định danh.

Tương tự, nếu điều kiện tiên quyết có mức điểm tối thiểu khác nhau, chỉ cặp `(p, c)` là chưa đủ. Cần thuộc tính cạnh hoặc một quan hệ có thêm thành phần điểm yêu cầu.

### Điều kiện “và” và “hoặc”

Hai cạnh `A → D`, `B → D` chưa tự nói rõ `D` cần cả `A` và `B` hay chỉ cần một trong hai. Đồ thị biểu diễn sự kết nối; quy tắc đọc các cạnh phải được xác định riêng.

Có thể dùng các nhóm điều kiện:

- Một nhóm `{A, B}` nghĩa là phải hoàn thành cả hai.
- Hai nhóm `{A}` và `{B}` cùng được chấp nhận nghĩa là hoàn thành một trong hai nhóm là đủ.

Mô hình này cần một cấu trúc biểu thức logic, nhóm tiên quyết hoặc siêu cạnh có ngữ nghĩa phù hợp. Chỉ giữ hợp của các phần tử trong các nhóm sẽ làm mất khác biệt giữa “A và B” với “A hoặc B”.

### Quan hệ vô hướng

Nếu quan hệ đối xứng, chẳng hạn hai đỉnh có kết nối không phân biệt chiều trong một mô hình cụ thể, đồ thị vô hướng có thể tự nhiên hơn. Nhưng “theo dõi”, “phụ thuộc”, “gửi dữ liệu đến” hoặc “tiên quyết” thường có hướng. Không nên bỏ hướng chỉ để sơ đồ đơn giản hơn.

## 9. Chọn mô hình theo thao tác quan trọng nhất

| Câu hỏi chính | Cấu trúc nên làm nổi bật | Kiểm tra ngữ nghĩa |
| --- | --- | --- |
| Đối tượng nào thỏa điều kiện? | Tập hợp | Thứ tự và số lần xuất hiện có cần giữ không? |
| Ai gắn với ai, có thể nhiều–nhiều? | Quan hệ | Miền, đối miền, bội số và thời gian là gì? |
| Mỗi đầu vào được gán kết quả nào? | Hàm | Có đúng một kết quả không? Có được thiếu không? |
| Từ một đối tượng có đi đến đối tượng khác qua nhiều bước không? | Đồ thị | Có hướng, chu trình, trọng số hoặc nhiều cạnh không? |
| Những thuộc tính nào cùng thuộc một sự kiện? | Quan hệ nhiều ngôi hoặc đối tượng sự kiện | Phép tách có làm mất liên kết giữa các thuộc tính không? |
| Quy tắc kết hợp dùng “và”, “hoặc”, “không” thế nào? | Biểu thức logic cùng các cấu trúc trên | Các nhánh logic đã được giữ nguyên chưa? |

Đây là các cách nhìn bổ sung. Một hệ thống thường cần nhiều cấu trúc cùng lúc, thay vì chọn đúng một cấu trúc cho toàn bộ bài toán.

### Cùng dữ liệu, khác cách biểu diễn

Quan hệ đăng ký `E` có thể lưu bằng:

- Tập các cặp để kiểm tra một đăng ký cụ thể.
- Ánh xạ từ người dùng sang tập khóa để truy vấn theo người.
- Ánh xạ từ khóa sang tập người để truy vấn theo khóa.
- Ma trận Boolean khi hai miền nhỏ và tương đối dày.

Nếu lưu đồng thời hai ánh xạ, cần bất biến nhất quán:

\[
c\in coursesOf(u)
\iff u\in learnersOf(c).
\]

Lựa chọn nhiều chỉ mục giúp đọc nhanh hơn nhưng tăng công việc cập nhật và nghĩa vụ giữ nhất quán.

## 10. Từ mô hình đến thuật toán và chi phí

Với đồ thị có `n` khóa và `m` cạnh tiên quyết:

- Danh sách kề cần bộ nhớ \(O(n+m)\).
- Ma trận kề cần bộ nhớ \(O(n^2)\), đổi lại kiểm tra một cạnh cụ thể thuận tiện.
- DFS hoặc BFS có thể tìm các đỉnh đi tới được trong \(O(n+m)\) thời gian với danh sách kề.
- Sắp xếp topo hoặc phát hiện chu trình trong đồ thị có hướng cũng có thể thực hiện trong \(O(n+m)\).

Để tìm tiên quyết của một khóa với quy ước `p → c`, có thể duyệt từ `c` trên đồ thị đảo chiều. Duyệt theo chiều gốc từ `c` lại tìm các khóa phụ thuộc vào `c`; hai truy vấn khác nhau.

Nếu có rất nhiều truy vấn mọi cặp, có thể cân nhắc tiền xử lý khả đạt. Điều này đánh đổi thời gian xây dựng và bộ nhớ với tốc độ trả lời; khi đồ thị thay đổi, kết quả đã tiền xử lý còn cần được cập nhật hoặc tính lại.

Mô hình toán học cho biết câu hỏi là gì. Phân tích thuật toán cho biết cách trả lời có phù hợp với kích thước và kiểu cập nhật dữ liệu hay không.

## 11. Các ràng buộc nên viết thành mệnh đề rõ ràng

Một số ví dụ cho nền tảng học tập:

**Đăng ký không tham chiếu đối tượng ngoài miền:**

\[
E\subseteq U\times C.
\]

**Mỗi khóa công bố có đúng một người phụ trách hợp lệ:**

\[
\forall c\in C_{\mathrm{published}},\;\exists!t\in T:\;(c,t)\in P.
\]

**Không có chu trình tiên quyết:**

\[
\forall c\in C:\;(c,c)\notin R^+.
\]

**Hoàn thành được đóng theo tiên quyết, nếu đó là chính sách:**

\[
(u,c)\in K\land(p,c)\in R^+
\Rightarrow(u,p)\in K.
\]

Các mệnh đề có thể trở thành ràng buộc dữ liệu, điều kiện trước, kiểm tra sau cập nhật hoặc đối tượng cần chứng minh. Chúng cũng làm rõ những điều **không** được mặc nhiên giả sử. Chẳng hạn, `K ⊆ E` chỉ đúng nếu chính sách yêu cầu mọi bản ghi hoàn thành phải có đăng ký tương ứng trong cùng phạm vi thời gian; khóa được công nhận từ bên ngoài có thể đòi mô hình khác.

## 12. Những lỗi mô hình hóa thường gặp

- **Dùng hàm khi quan hệ thực tế là nhiều–nhiều:** gán đăng ký vào một giá trị duy nhất có thể ghi đè khóa đã có.
- **Nhầm ánh xạ trong chương trình với hàm toàn phần:** một `Map` thiếu khóa chưa thỏa yêu cầu mỗi đầu vào đều có đầu ra.
- **Đồng nhất cạnh trực tiếp với phụ thuộc gián tiếp:** bỏ sót các đường đi dài hơn một cạnh.
- **Bỏ thời gian:** quan hệ hiện tại và lịch sử không còn được phân biệt.
- **Bỏ định danh sự kiện:** các lần đăng ký hoặc giao dịch giống thuộc tính bị gộp ngoài ý muốn.
- **Giả sử quan hệ bất kỳ là bắc cầu hoặc đối xứng:** những tính chất đó cần được định nghĩa hoặc chứng minh.
- **Dùng một thứ tự toàn phần thay cho phụ thuộc từng phần:** áp đặt thứ tự giữa các đối tượng vốn có thể độc lập.
- **Chiếu và ghép lại mà không xét mất thông tin:** tạo các bộ dữ liệu chưa từng tồn tại.

Ví dụ, đặt người phụ trách bằng `map.put(course, teacher)` có thể che mất một xung đột: giá trị mới ghi đè giá trị cũ. Cấu trúc chỉ giữ một giá trị không tự chứng minh yêu cầu nghiệp vụ “không được có hai quyết định gán mâu thuẫn”; việc cập nhật vẫn cần được kiểm soát.

## 13. Bài tập tự kiểm tra

1. Với hệ thống thư viện, hãy chọn cấu trúc cho tập đầu sách, quan hệ tác giả–đầu sách, người đang mượn một bản sách cụ thể và lịch sử các lần mượn. Vì sao cần phân biệt đầu sách với bản sách?
2. Hãy chuyển quan hệ đăng ký `E ⊆ U × C` thành hàm `U → P(C)` và mô tả cách khôi phục lại `E` mà không mất thông tin.
3. Trong đồ thị hình thoi, liệt kê `R` và `R+`. Những cặp nào có trong `R+` nhưng không có trong `R`?
4. Nếu mỗi khóa bắt buộc có hai người đồng phụ trách, nên dùng hàm `C → T` hay một cấu trúc khác? Hãy viết điều kiện về số lượng người phụ trách.
5. Tạo hai tập dữ liệu bộ ba khác nhau nhưng có cùng các phép chiếu lên `U × C` và `C × S`. Điều đó cho thấy điều gì về khả năng khôi phục?
6. Mô tả rõ một cấu trúc giữ được khác biệt giữa “cần A và B” với “cần A hoặc B”. Tại sao một tập tiên quyết không kèm quy tắc kết hợp là chưa đủ?
7. Nếu đồ thị tiên quyết thay đổi sau khi người học hoàn thành khóa, bất biến đóng theo tiên quyết có thể còn đúng không? Cần xác định phiên bản chính sách hoặc thời điểm như thế nào?

Một mô hình tốt giữ được những khác biệt có ý nghĩa với câu hỏi cần giải. Tập hợp làm rõ thành viên; quan hệ làm rõ các liên kết; hàm làm rõ sự gán duy nhất; đồ thị làm rõ cấu trúc nhiều bước. Chọn và kết hợp chúng có chủ đích giúp chuyển yêu cầu tự nhiên thành các phát biểu có thể tính toán, kiểm tra và chứng minh.