# Đỉnh, cạnh và mô hình quan hệ bằng đồ thị

## 1. Đồ thị mô tả đối tượng và sự liên hệ

Nhiều bài toán trong khoa học máy tính không chỉ quan tâm đến từng đối tượng riêng lẻ mà còn quan tâm chúng liên hệ với nhau như thế nào:

- Người dùng nào theo dõi người dùng nào?
- Công việc nào phải hoàn thành trước công việc khác?
- Máy tính nào có kết nối trực tiếp với máy tính nào?
- Hai môn học nào dùng chung một nhóm kiến thức?

**Đồ thị** là một mô hình gồm các đối tượng gọi là **đỉnh** và các liên hệ gọi là **cạnh**. Khi xây dựng mô hình, ta quyết định đỉnh đại diện cho điều gì và một cạnh tồn tại theo điều kiện nào.

Trong chương **Lý thuyết đồ thị**, bài học này đặt nền tảng về ký hiệu và ý nghĩa của mô hình. Nó kết nối trực tiếp với tập hợp và quan hệ, giúp diễn đạt vấn đề bằng cấu trúc toán học trước khi lựa chọn thuật toán xử lý.

Một đồ thị đúng về mặt ký hiệu chưa chắc đã là mô hình phù hợp. Chất lượng của mô hình còn phụ thuộc vào việc các cạnh có phản ánh đúng quan hệ mà bài toán cần hay không.

## 2. Định nghĩa đồ thị vô hướng đơn

Một đồ thị vô hướng đơn hữu hạn được viết:

\[
\boxed{G=(V,E).}
\]

Trong đó:

- \(V\) là tập hữu hạn các đỉnh.
- \(E\) là tập các cạnh, mỗi cạnh là một tập con gồm đúng hai đỉnh khác nhau của \(V\).

Viết chính xác:

\[
E\subseteq\{\{u,v\}:u,v\in V,\ u\ne v\}.
\]

Một cạnh \(\{u,v\}\) nối \(u\) với \(v\). Vì là một tập không có thứ tự:

\[
\{u,v\}=\{v,u\}.
\]

Do đó cạnh vô hướng không phân biệt chiều đi từ \(u\) đến \(v\) hay ngược lại.

Từ **đơn** trong định nghĩa này có hai ý nghĩa:

1. Không có cạnh nối một đỉnh với chính nó.
2. Giữa một cặp đỉnh chỉ có tối đa một cạnh.

Các mô hình cho phép khuyên hoặc nhiều cạnh giữa cùng hai đỉnh sẽ được phân biệt ở phần sau.

### Kích thước đồ thị

Thường đặt:

\[
n=|V|,\qquad m=|E|.
\]

Khi nói một thuật toán trên đồ thị có chi phí phụ thuộc vào \(n\) và \(m\), đây thường là số đỉnh và số cạnh. Ký hiệu cụ thể vẫn phải được xác nhận trong từng tài liệu.

## 3. Một ví dụ có đầy đủ tập đỉnh và tập cạnh

Xét:

\[
V=\{A,B,C,D,E\},
\]

\[
E=\{\{A,B\},\{A,C\},\{B,C\},\{C,D\}\}.
\]

Đồ thị có năm đỉnh và bốn cạnh. Một cách vẽ là:

```mermaid
graph LR
    A --- B
    A --- C
    B --- C
    C --- D
    E
```

Đỉnh \(E\) không nằm trên cạnh nào nhưng vẫn thuộc đồ thị. Nó được gọi là **đỉnh cô lập**.

Điều này cho thấy phải biết cả \(V\) lẫn \(E\). Nếu chỉ lấy các đầu mút xuất hiện trong danh sách cạnh để suy ra tập đỉnh, ta sẽ bỏ sót các đỉnh cô lập.

Trong một hệ thống theo dõi người dùng, một tài khoản chưa có liên hệ nào vẫn là một đối tượng tồn tại. Tương tự, một máy chủ chưa được nối mạng vẫn có thể là một đỉnh trong mô hình hạ tầng.

## 4. Kề nhau, liên thuộc và láng giềng

### Hai đỉnh kề nhau

Trong đồ thị vô hướng, \(u,v\) **kề nhau** nếu:

\[
\{u,v\}\in E.
\]

Ở ví dụ trên, \(A\) kề \(B\), còn \(A\) không kề \(D\). Việc có thể đi từ \(A\) qua \(C\) đến \(D\) không tạo ra cạnh trực tiếp \(\{A,D\}\).

### Đỉnh và cạnh liên thuộc

Nếu cạnh \(e=\{u,v\}\), ta nói cạnh \(e\) liên thuộc với hai đỉnh \(u,v\), hoặc \(u,v\) là hai đầu mút của \(e\).

“Kề nhau” thường nói về hai đỉnh; “liên thuộc” nói về quan hệ giữa đỉnh và cạnh.

### Tập láng giềng

Tập các đỉnh kề \(v\) được ký hiệu:

\[
N(v)=\{u\in V:\{u,v\}\in E\}.
\]

Với đồ thị ví dụ:

| Đỉnh | Tập láng giềng |
|---|---|
| \(A\) | \(\{B,C\}\) |
| \(B\) | \(\{A,C\}\) |
| \(C\) | \(\{A,B,D\}\) |
| \(D\) | \(\{C\}\) |
| \(E\) | \(\varnothing\) |

Đỉnh cô lập có tập láng giềng rỗng.

## 5. Bậc của đỉnh: đếm số liên hệ trực tiếp

Trong đồ thị vô hướng đơn, **bậc** của đỉnh \(v\) là số cạnh liên thuộc với nó:

\[
\boxed{\deg(v)=|N(v)|.}
\]

Các bậc trong ví dụ là:

\[
\deg(A)=2,\quad\deg(B)=2,\quad\deg(C)=3,
\]

\[
\deg(D)=1,\quad\deg(E)=0.
\]

Mỗi cạnh có hai đầu mút, nên khi cộng bậc của mọi đỉnh, mỗi cạnh được đếm hai lần:

\[
\boxed{\sum_{v\in V}\deg(v)=2|E|.}
\]

Ở đây:

\[
2+2+3+1+0=8=2\cdot4.
\]

Đây là một ví dụ đếm hai cách: đếm các cặp “đỉnh, cạnh liên thuộc” theo phía đỉnh hoặc theo phía cạnh.

Bậc là thông tin về liên hệ trực tiếp. Một đỉnh có bậc lớn không tự động chứng minh nó ở gần mọi đỉnh khác, và hai đồ thị có cùng dãy bậc chưa chắc có cùng cấu trúc.

## 6. Đồ thị có hướng: thứ tự hai đầu mút có ý nghĩa

Một số quan hệ có chiều. Nếu người dùng \(A\) theo dõi \(B\), không suy ra \(B\) theo dõi \(A\). Nếu công việc \(P\) là điều kiện trước của \(Q\), chiều phụ thuộc cũng có ý nghĩa.

Đồ thị có hướng được viết \(G=(V,E)\), nhưng cạnh là một cặp có thứ tự:

\[
(u,v),
\]

thường vẽ thành:

\[
u\longrightarrow v.
\]

Đối với đồ thị có hướng đơn không có khuyên:

\[
E\subseteq\{(u,v):u,v\in V,\ u\ne v\}.
\]

Hai cạnh \((u,v)\) và \((v,u)\) là hai cạnh khác nhau. Một đồ thị có thể có một cạnh, cả hai cạnh hoặc không có cạnh nào giữa hai đỉnh đó.

### Bậc vào và bậc ra

- \(\deg^+(v)\): số cạnh đi ra từ \(v\).
- \(\deg^-(v)\): số cạnh đi vào \(v\).

Mỗi cạnh có một đầu đi ra và một đầu đi vào, nên:

\[
\boxed{\sum_{v\in V}\deg^+(v)=|E|
=\sum_{v\in V}\deg^-(v).}
\]

Cần nêu rõ bậc vào hay bậc ra khi diễn giải một đại lượng trong đồ thị có hướng.

## 7. Ví dụ mô hình kiến thức tiên quyết

Giả sử có các chủ đề:

\[
V=\{L,S,R,G,I\},
\]

trong đó \(L\) là logic, \(S\) là tập hợp, \(R\) là quan hệ, \(G\) là đồ thị và \(I\) là phần giới thiệu độc lập.

Quy ước cạnh:

> \(u\to v\) nghĩa là cần học \(u\) trước khi học \(v\).

Nếu các điều kiện trực tiếp là logic và tập hợp trước quan hệ, quan hệ trước đồ thị, ta có:

\[
E=\{(L,R),(S,R),(R,G)\}.
\]

```mermaid
graph LR
    L[Logic] --> R[Quan hệ]
    S[Tập hợp] --> R
    R --> G[Đồ thị]
    I[Giới thiệu]
```

Các nhận xét:

- \(R\) có hai cạnh vào và một cạnh ra.
- \(I\) là đỉnh cô lập.
- Có thể suy ra logic cần được học trước đồ thị theo chuỗi \(L\to R\to G\).
- Cạnh trực tiếp \((L,G)\) không nằm trong \(E\) đã định nghĩa.

Cần phân biệt **quan hệ trực tiếp được lưu bằng cạnh** và **quan hệ suy ra bằng cách đi qua nhiều cạnh đúng chiều**. Nếu đề yêu cầu lưu cả mọi điều kiện tiên quyết gián tiếp, tập cạnh sẽ là một mô hình khác.

Chiều mũi tên cũng có thể được chọn ngược trong một hệ thống khác, chẳng hạn từ công việc đến điều kiện mà nó phụ thuộc. Cả hai quy ước đều có thể dùng, nhưng một mô hình phải dùng nhất quán một quy ước đã công bố.

## 8. Đồ thị và quan hệ trên tập hợp

### Quan hệ có hướng

Một quan hệ hai ngôi trên \(V\) là tập con của \(V\times V\). Vì vậy một đồ thị có hướng có thể biểu diễn quan hệ bằng:

\[
uRv\quad\Longleftrightarrow\quad(u,v)\in E.
\]

Nếu cho phép \((v,v)\in E\), quan hệ có thể chứa những cặp một phần tử liên hệ với chính nó. Trong mô hình đồ thị không khuyên, các cặp đó bị loại.

### Quan hệ vô hướng

Một đồ thị vô hướng đơn có thể tương ứng với quan hệ đối xứng không phản xạ:

\[
uRv\quad\Longleftrightarrow\quad\{u,v\}\in E.
\]

Mỗi cạnh \(\{u,v\}\) tương ứng với hai cặp có thứ tự \((u,v)\) và \((v,u)\) trong quan hệ. Do đó cần phân biệt tập cạnh vô hướng với tập cặp có thứ tự biểu diễn quan hệ đó.

### Không tự giả sử tính bắc cầu

Nếu \(A\) là bạn của \(B\), và \(B\) là bạn của \(C\), không bắt buộc \(A\) là bạn của \(C\). Tương tự, hai cạnh \(\{A,B\}\), \(\{B,C\}\) không buộc cạnh \(\{A,C\}\) tồn tại.

Đồ thị lưu những quan hệ đã được định nghĩa. Các tính chất như đối xứng, bắc cầu hoặc phản xạ phải xuất phát từ ý nghĩa của quan hệ hay điều kiện bổ sung, không thể tự suy ra từ việc dùng đồ thị.

## 9. Những biến thể cần phân biệt

### 9.1. Khuyên

Khuyên là cạnh nối một đỉnh với chính nó. Trong đồ thị có hướng, nó có dạng \((v,v)\).

Một mô hình quan hệ có thể cần khuyên, nhưng đồ thị đơn theo định nghĩa vô hướng ở đầu bài không có khuyên. Nếu dùng mô hình vô hướng cho phép khuyên, mỗi khuyên được quy ước đóng góp 2 vào bậc vì có hai đầu mút tại cùng đỉnh.

### 9.2. Cạnh song song và đa đồ thị

Có thể có nhiều liên hệ riêng biệt giữa cùng một cặp đối tượng, chẳng hạn hai tuyến đường khác nhau nối cùng hai giao lộ.

Nếu cần giữ riêng từng liên hệ, ta dùng mô hình có cạnh song song. Khi ấy cạnh phải có danh tính riêng, ví dụ \(e_1,e_2\), cùng với thông tin đầu mút. Không thể chỉ dùng một tập các cặp đầu mút và mong lưu hai bản sao của cùng một cạnh, vì tập hợp không chứa phần tử trùng nhau.

Một số tài liệu có quy ước khác nhau về việc đa đồ thị có được chứa khuyên hay không. Khi xây dựng mô hình, nên nêu trực tiếp “cho phép cạnh song song” và “cho phép khuyên” thay vì chỉ dựa vào tên gọi.

### 9.3. Trọng số

Đồ thị có trọng số gán cho mỗi cạnh một giá trị, chẳng hạn:

\[
w:E\to\mathbb R.
\]

Giá trị có thể biểu diễn thời gian, khoảng cách, chi phí hoặc một đại lượng khác. Cần nêu đơn vị và ý nghĩa.

Trọng số là thuộc tính bổ sung. Một đồ thị có trọng số vẫn có thể vô hướng hoặc có hướng, đơn hoặc có cạnh song song, tùy bài toán.

### 9.4. Thuộc tính không chỉ là trọng số

Đỉnh và cạnh có thể mang các thuộc tính như tên hiển thị, loại kết nối, thời điểm tạo hoặc trạng thái hoạt động. Nhãn nhận diện một đỉnh cần được phân biệt với tên hiển thị: hai người trùng tên vẫn có thể là hai đỉnh khác nhau.

## 10. Hình vẽ không phải toàn bộ đồ thị

Một đồ thị là cấu trúc \((V,E)\), không phải tọa độ của các chấm trên giấy. Di chuyển vị trí vẽ của một đỉnh mà giữ nguyên các cạnh không làm thay đổi đồ thị có nhãn đó.

Những điểm cần chú ý khi đọc hình:

- Hai nét cạnh cắt nhau trên hình không tự tạo thành một đỉnh mới.
- Độ dài nét vẽ không mặc nhiên là trọng số của cạnh.
- Hai đỉnh được vẽ gần nhau không có nghĩa chúng kề nhau.
- Chiều mũi tên có ý nghĩa trong đồ thị có hướng.
- Một đỉnh nằm riêng vẫn thuộc đồ thị nếu được khai báo trong \(V\).

Nếu bài toán thật sự phụ thuộc vào vị trí hình học, chẳng hạn giao cắt đường trên bản đồ hoặc khoảng cách tọa độ, cần đưa thông tin đó vào mô hình. Đồ thị trừu tượng chỉ lưu quan hệ cạnh không tự chứa toàn bộ hình học của hình vẽ.

## 11. Chọn ý nghĩa cho đỉnh và cạnh

Cùng một hệ thống thực tế có thể tạo ra nhiều đồ thị khác nhau, tùy câu hỏi cần trả lời.

| Câu hỏi | Đỉnh đại diện cho | Cạnh đại diện cho | Mô hình tự nhiên |
|---|---|---|---|
| Ai theo dõi ai? | Tài khoản | Một tài khoản theo dõi tài khoản khác | Có hướng |
| Ai có quan hệ bạn bè hai chiều đã xác nhận? | Người dùng | Một cặp bạn bè | Vô hướng |
| Công việc nào cần làm trước? | Công việc | Điều kiện trước trực tiếp | Có hướng |
| Những máy nào có kết nối trực tiếp hai chiều? | Máy hoặc thiết bị | Liên kết hai chiều | Vô hướng |
| Hai tệp nào có nội dung giống nhau theo tiêu chí cho trước? | Tệp | Quan hệ giống nhau đã được xác định | Tùy tính đối xứng của tiêu chí |

Ví dụ trong một mạng giao thông:

- Nếu đỉnh là giao lộ, cạnh có thể là đoạn đường nối trực tiếp hai giao lộ.
- Nếu đỉnh là tuyến xe buýt, cạnh có thể là việc hai tuyến có điểm chuyển chung.

Đây là hai tập đỉnh và hai ý nghĩa cạnh khác nhau. Một đường đi trong mô hình thứ hai nói về các lần chuyển tuyến, không phải một danh sách các đoạn đường trong mô hình thứ nhất.

## 12. Quan hệ nhiều đối tượng và giới hạn của cạnh hai đầu mút

Cạnh thông thường mô tả liên hệ giữa hai đỉnh. Nếu dữ liệu tự nhiên là một sự kiện có nhiều thành viên, việc chuyển thành nhiều cạnh đôi có thể làm mất thông tin.

Ví dụ, một buổi họp có ba người \(A,B,C\). Nếu chỉ nối mọi cặp cùng dự họp, ta có ba cạnh của một tam giác. Nhưng cùng tam giác đó cũng có thể xuất hiện từ ba buổi họp riêng biệt: \(A,B\); \(A,C\); \(B,C\).

Đồ thị cặp không phân biệt được hai tình huống nếu không lưu thêm dữ liệu. Có thể chọn mô hình khác:

- Thêm các đỉnh đại diện cho buổi họp và nối người với buổi họp họ tham gia.
- Dùng cấu trúc cho phép một liên hệ nối nhiều phần tử, như siêu đồ thị.

Điểm cần học là đặt câu hỏi thông tin nào phải được bảo toàn. Việc chuyển dữ liệu sang đồ thị là một quyết định mô hình hóa và có thể làm mất thông tin nếu ý nghĩa cạnh quá đơn giản.

## 13. Biểu diễn đồ thị trong dữ liệu

Một đồ thị có thể được lưu theo nhiều cách mà vẫn giữ cùng cấu trúc toán học.

### Danh sách cạnh

Lưu từng cạnh, ví dụ với đồ thị vô hướng ở đầu bài:

```text
Vertices: A, B, C, D, E
Edges: (A, B), (A, C), (B, C), (C, D)
```

Trong cách viết dữ liệu này, cặp `(A, B)` được quy ước là cạnh vô hướng. Thứ tự hai đầu mút không tạo cạnh mới. Cần lưu tập đỉnh riêng để không bỏ sót \(E\).

### Danh sách kề

Lưu các láng giềng của từng đỉnh, như bảng ở phần 4. Với đồ thị vô hướng đơn, mỗi cạnh xuất hiện ở hai danh sách: \(B\) trong danh sách của \(A\), và \(A\) trong danh sách của \(B\).

Với đồ thị có hướng, danh sách cạnh đi ra của \(u\) chỉ chứa các đỉnh \(v\) có \((u,v)\in E\). Không tự thêm chiều ngược lại.

### Ma trận kề

Chọn một thứ tự các đỉnh \(v_1,\ldots,v_n\), rồi đặt:

\[
A_{ij}=\begin{cases}
1,&\text{có cạnh từ }v_i\text{ đến }v_j,\\
0,&\text{không có cạnh đó}.
\end{cases}
\]

Trong đồ thị vô hướng, “từ” chỉ là cách ghi đầu mút và ma trận đối xứng: \(A_{ij}=A_{ji}\). Nếu không có khuyên, các phần tử đường chéo bằng 0.

Đây là những biểu diễn của cùng mô hình; lựa chọn cách lưu ảnh hưởng đến bộ nhớ và tốc độ thao tác, nhưng không thay đổi định nghĩa đỉnh hay cạnh.

## 14. Một liên hệ với nguyên lý đếm

Trên một tập \(n\) đỉnh cố định, có:

\[
\binom n2=\frac{n(n-1)}2
\]

cặp đỉnh khác nhau không xét thứ tự. Vì vậy một đồ thị vô hướng đơn có tối đa \(\binom n2\) cạnh.

Nếu đồ thị có hướng đơn và không khuyên, mỗi cặp có thứ tự \((u,v)\), \(u\ne v\), là một vị trí cạnh có thể có. Số vị trí là:

\[
n(n-1).
\]

Đối với đồ thị vô hướng đơn trên một tập đỉnh có nhãn đã cố định, mỗi vị trí cạnh có hai lựa chọn độc lập: có hoặc không. Số đồ thị là:

\[
\boxed{2^{\binom n2}.}
\]

Ví dụ, trên ba đỉnh có nhãn cố định, có \(2^3=8\) tập cạnh khác nhau. Nếu đổi sang đếm các đồ thị được xem là giống nhau sau khi đổi nhãn đỉnh, đó là một bài toán khác.

## 15. Quy trình mô hình hóa một quan hệ bằng đồ thị

Trước khi vẽ hoặc lập trình, hãy viết các quyết định sau:

1. **Tập đỉnh:** đối tượng nào được đưa vào và nhận diện bằng khóa nào?
2. **Điều kiện có cạnh:** một cạnh tồn tại chính xác khi nào?
3. **Chiều:** quan hệ có đối xứng không, mũi tên được đọc như thế nào?
4. **Loại cạnh:** có khuyên, cạnh song song hoặc trọng số không?
5. **Phạm vi dữ liệu:** đồ thị biểu diễn một thời điểm hay một khoảng thời gian nào?
6. **Ý nghĩa của cạnh vắng mặt:** xác nhận không có quan hệ, hay chỉ chưa có dữ liệu ghi nhận?
7. **Câu hỏi cần giải:** mô hình có giữ đủ thông tin cho câu hỏi ấy không?

Ví dụ, trong đồ thị kết nối thiết bị, “không có cạnh” có thể nghĩa là chưa phát hiện kết nối, thay vì chắc chắn không có khả năng kết nối. Thuật toán chỉ xử lý dữ liệu trong mô hình; nó không tự khắc phục được sự thiếu hụt về ý nghĩa dữ liệu.

## 16. Bài tập tự kiểm tra

### Bài 1 — Đọc tập cạnh

Cho \(V=\{1,2,3,4\}\), \(E=\{\{1,2\},\{2,3\}\}\). Đồ thị có bao nhiêu đỉnh, bao nhiêu cạnh và đỉnh cô lập nào?

**Lời giải.** Có bốn đỉnh, hai cạnh. Đỉnh 4 cô lập. Không được suy ra tập đỉnh chỉ là \(\{1,2,3\}\) từ các đầu mút cạnh.

### Bài 2 — Kiểm tra tổng bậc

Với đồ thị ở bài 1, tìm bậc từng đỉnh và kiểm tra công thức tổng bậc.

**Lời giải.** Các bậc lần lượt là \(1,2,1,0\). Tổng bằng 4, đúng bằng hai lần số cạnh.

### Bài 3 — Chọn hướng cho quan hệ

Nếu \(A\) theo dõi \(B\) nhưng \(B\) không theo dõi \(A\), nên dùng đồ thị có hướng hay vô hướng?

**Lời giải.** Dùng đồ thị có hướng, với quy ước \(u\to v\) khi \(u\) theo dõi \(v\). Có cạnh \((A,B)\), không có cạnh \((B,A)\).

### Bài 4 — Cạnh trực tiếp và suy ra nhiều bước

Trong đồ thị tiên quyết có \(A\to B\) và \(B\to C\), có bắt buộc phải lưu cạnh \(A\to C\) không?

**Lời giải.** Không, nếu cạnh chỉ biểu diễn điều kiện trực tiếp. Quan hệ học trước gián tiếp có thể suy ra qua chuỗi cạnh. Nếu mô hình yêu cầu lưu mọi điều kiện tiên quyết, cả trực tiếp lẫn gián tiếp, cần một tập cạnh khác.

### Bài 5 — Nhận diện mất thông tin

Hai thành phố được nối bằng ba chuyến vận chuyển riêng biệt trong cùng ngày. Một đồ thị vô hướng đơn chỉ có một cạnh giữa hai thành phố có lưu được danh tính ba chuyến không?

**Lời giải.** Không. Nếu cần phân biệt các chuyến, phải lưu cạnh có danh tính riêng hoặc một cấu trúc dữ liệu bổ sung. Nếu chỉ hỏi hai thành phố có ít nhất một chuyến nối hay không, một cạnh đơn có thể đã đủ.

Đỉnh xác định những đối tượng đang được xét, còn cạnh xác định quan hệ mà ta muốn giữ lại. Việc công bố rõ hai ý nghĩa ấy, cùng chiều và loại cạnh, là bước đầu để mọi lập luận và thuật toán trên đồ thị phản ánh đúng bài toán thực tế.