# Lát cắt, khả năng liên thông và các đường đi rời nhau

Một mạng có thể vẫn hoạt động sau khi một liên kết bị đứt, nhưng lại ngừng hoạt động nếu một nút trung gian bị hỏng. Muốn diễn đạt chính xác sự khác biệt đó, ta cần phân biệt **lát cắt cạnh**, **lát cắt đỉnh**, **đường đi rời cạnh** và **đường đi rời đỉnh bên trong**.

Các khái niệm này nối hai cách nhìn về độ bền của mạng:

- Cách nhìn phá vỡ: phải loại bỏ ít nhất bao nhiêu thành phần để làm mất kết nối?
- Cách nhìn dự phòng: tồn tại nhiều nhất bao nhiêu đường đi có thể thay thế cho nhau?

Định lý Menger cho biết hai con số này bằng nhau khi chọn đúng loại thành phần và đúng điều kiện áp dụng. Đây là một ví dụ quan trọng về lập luận toán học trong khoa học máy tính: thay vì chỉ thử nhiều tình huống lỗi, ta xây dựng một mô hình và chứng minh giới hạn của mọi phương án.

## 1. Mô hình và ký hiệu

Trước hết, xét một **đồ thị hữu hạn, đơn, vô hướng** \(G=(V,E)\), với ít nhất hai đỉnh. Đồ thị đơn không có khuyên và không có cạnh song song. Mỗi cạnh biểu diễn một liên kết hai chiều; mỗi đỉnh biểu diễn một thực thể như bộ định tuyến, máy chủ hoặc địa điểm.

Một đường đi từ \(s\) đến \(t\) trong bài này là đường đi đơn: không lặp đỉnh. Hai đỉnh \(s,t\) luôn phân biệt. Khi nói mạng còn kết nối giữa \(s\) và \(t\), ta chỉ yêu cầu tồn tại ít nhất một đường đi giữa chúng.

Ta dùng các ký hiệu:

| Ký hiệu | Ý nghĩa |
|---|---|
| \(G-F\), với \(F\subseteq E\) | Xóa các cạnh thuộc \(F\), giữ mọi đỉnh |
| \(G-X\), với \(X\subseteq V\) | Xóa các đỉnh thuộc \(X\) và mọi cạnh kề chúng |
| \(\deg(v)\) | Số cạnh kề đỉnh \(v\) |
| \(\delta(G)\) | Bậc nhỏ nhất của đồ thị |
| \(V\setminus S\) | Các đỉnh không thuộc \(S\) |

**Liên thông** là một tính chất có hoặc không. **Độ liên thông** đo mức độ khó để phá vỡ tính chất đó. Một đồ thị liên thông chưa chắc có nhiều khả năng chịu lỗi: một cây có thể rất lớn nhưng chỉ cần mất một cạnh là bị chia tách.

## 2. Lát cắt cạnh: ranh giới giữa hai phía

Với \(\varnothing\ne S\subsetneq V\), đặt

\[
\delta(S)=\{\{u,v\}\in E: u\in S,\ v\in V\setminus S\}.
\]

Tập \(\delta(S)\) chứa mọi cạnh có hai đầu nằm ở hai phía của phân hoạch \((S,V\setminus S)\). Ta gọi đây là một **lát cắt cạnh**.

Khi xóa toàn bộ \(\delta(S)\), không còn cạnh nào nối hai phía. Nếu \(s\in S\) và \(t\notin S\), mọi đường đi từ \(s\) tới \(t\) đều phải sử dụng ít nhất một cạnh của \(\delta(S)\).

Có hai cách diễn đạt gần nhau cần phân biệt:

- Một lát cắt dạng \(\delta(S)\) được xác định bởi một phân hoạch đỉnh.
- Một tập cạnh tách \(s,t\) là bất kỳ \(F\subseteq E\) nào khiến \(s,t\) không còn đường đi trong \(G-F\).

Một tập tách có thể chứa cạnh thừa. Tuy nhiên, khi tìm **số cạnh ít nhất**, hai cách nhìn cho cùng đáp án. Thật vậy, nếu \(F\) tách \(s,t\), lấy \(S\) là tập đỉnh còn tới được từ \(s\) trong \(G-F\). Khi đó \(t\notin S\) và \(\delta(S)\subseteq F\).

### 2.1. Độ liên thông cạnh giữa hai đỉnh

Định nghĩa

\[
\lambda(s,t)=\min_{\substack{S\subseteq V\\s\in S,\ t\notin S}}|\delta(S)|.
\]

Đây cũng là số cạnh ít nhất cần xóa để ngắt mọi đường đi từ \(s\) đến \(t\). Nếu ban đầu không có đường đi, giá trị bằng \(0\).

Ví dụ, nếu mọi đường đi từ khu A sang khu B đều phải qua một liên kết duy nhất, liên kết đó tạo thành một lát cắt kích thước \(1\), nên khả năng liên thông cạnh giữa hai phía chỉ bằng \(1\).

### 2.2. Độ liên thông cạnh của toàn đồ thị

Ta đặt

\[
\lambda(G)=\min_{\varnothing\ne S\subsetneq V}|\delta(S)|
          =\min_{s\ne t}\lambda(s,t).
\]

Với đồ thị liên thông, đây là số cạnh ít nhất cần xóa để đồ thị mất liên thông. Với đồ thị vốn đã không liên thông, \(\lambda(G)=0\).

Một cạnh là **cầu** nếu xóa cạnh đó làm tăng số thành phần liên thông. Trong đồ thị liên thông có ít nhất hai đỉnh:

\[
\lambda(G)=1\quad\Longleftrightarrow\quad G\text{ có cầu}.
\]

Một cầu là một điểm yếu cụ thể. Một lát cắt nhỏ có thể gồm nhiều cạnh, dù không cạnh nào riêng lẻ là cầu.

## 3. Lát cắt đỉnh: khi nút trung gian bị loại bỏ

Để đánh giá lỗi ở nút, việc chỉ xét cạnh là chưa đủ. Một nút có thể là điểm trung chuyển bắt buộc của nhiều tuyến đường, dù các tuyến dùng những cạnh khác nhau.

Với hai đỉnh \(s,t\), một **tập đỉnh tách \(s,t\)** là tập

\[
X\subseteq V\setminus\{s,t\}
\]

sao cho trong \(G-X\) không còn đường đi từ \(s\) đến \(t\). Ta không cho phép xóa chính \(s\) hoặc \(t\), vì điều cần đo là sự phụ thuộc vào các nút trung gian.

Khi \(s,t\) không kề nhau, đặt

\[
\kappa(s,t)=\min\{|X|:X\text{ tách }s,t\}.
\]

Nếu chúng đã không kết nối thì tập rỗng tách được chúng, nên giá trị bằng \(0\).

**Điều kiện không kề nhau rất quan trọng.** Nếu có cạnh trực tiếp \(\{s,t\}\), xóa mọi đỉnh khác vẫn không loại bỏ được đường đi chỉ gồm cạnh đó. Khi ấy không tồn tại tập tách thuộc \(V\setminus\{s,t\}\). Vì thế, không được áp dụng tùy tiện công thức này cho hai đỉnh kề nhau.

### 3.1. Đỉnh khớp và độ liên thông đỉnh toàn cục

Một đỉnh là **đỉnh khớp** nếu xóa nó làm tăng số thành phần liên thông.

Với đồ thị liên thông không đầy đủ, \(\kappa(G)\) là số đỉnh ít nhất cần xóa để phần còn lại mất liên thông. Để định nghĩa thống nhất cho các đồ thị đang xét, ta dùng quy ước:

- Nếu \(G\) không liên thông, \(\kappa(G)=0\).
- Nếu \(G=K_n\) là đồ thị đầy đủ, \(\kappa(G)=n-1\).
- Nếu \(G\) liên thông và không đầy đủ, lấy số đỉnh ít nhất khiến phần còn lại mất liên thông.

Quy ước cho \(K_n\) là cần thiết: sau khi xóa bất kỳ số đỉnh nào mà vẫn còn ít nhất hai đỉnh, phần còn lại vẫn là đồ thị đầy đủ và vẫn liên thông.

Trong đồ thị liên thông có ít nhất ba đỉnh:

\[
\kappa(G)=1\quad\Longleftrightarrow\quad G\text{ có đỉnh khớp}.
\]

Trường hợp \(K_2\) được xử lý riêng bằng quy ước \(\kappa(K_2)=1\); nó không có đỉnh khớp.

## 4. Hai loại đường đi rời nhau

Giả sử có nhiều đường đi cùng nối \(s\) với \(t\). Việc chúng khác nhau chưa đủ để kết luận có khả năng chịu lỗi tốt.

### 4.1. Rời cạnh

Các đường đi **rời cạnh** nếu không có cạnh nào xuất hiện trong hai đường đi khác nhau. Chúng vẫn có thể đi qua cùng một đỉnh trung gian.

Nếu có \(k\) đường đi đôi một rời cạnh, mỗi cạnh bị hỏng chỉ có thể phá hủy nhiều nhất một đường trong tập đó. Vì vậy, sau bất kỳ \(k-1\) lỗi cạnh nào, vẫn còn ít nhất một đường nguyên vẹn.

### 4.2. Rời đỉnh bên trong

Các đường đi **rời đỉnh bên trong** nếu chúng không chia sẻ đỉnh nào ngoài hai đầu mút \(s,t\).

Nếu có \(k\) đường đi đôi một rời đỉnh bên trong, sau bất kỳ \(k-1\) lỗi đỉnh trung gian nào, vẫn còn ít nhất một đường nguyên vẹn.

Hai đầu mút được phép chung vì mọi đường đều phải bắt đầu tại \(s\) và kết thúc tại \(t\). Nhận xét chịu lỗi này không bao gồm lỗi ở chính \(s\) hoặc \(t\).

| Tiêu chí | Đường đi rời cạnh | Đường đi rời đỉnh bên trong |
|---|---|---|
| Có thể chung cạnh? | Không | Không, với các đường đi phân biệt trong đồ thị đơn |
| Có thể chung đỉnh trung gian? | Có | Không |
| Mô hình lỗi phù hợp | Liên kết bị hỏng | Nút trung gian bị hỏng |
| Hai đầu mút chung? | Có | Có |

Trong mô hình đồ thị đơn đang xét, các đường đi phân biệt rời đỉnh bên trong cũng rời cạnh. Chiều ngược lại không đúng.

## 5. Ví dụ xuyên suốt: hai tam giác chung một nút

Xét đồ thị có tập đỉnh

\[
V=\{s,a,x,b,t\}
\]

và tập cạnh

\[
E=\{\{s,a\},\{a,x\},\{x,s\},\{x,b\},\{b,t\},\{t,x\}\}.
\]

Đồ thị gồm tam giác \(s,a,x\) và tam giác \(x,b,t\), chung duy nhất đỉnh \(x\).

```mermaid
graph LR
    s((s)) --- a((a))
    a --- x((x))
    s --- x
    x --- b((b))
    b --- t((t))
    x --- t
```

### 5.1. Xét lỗi cạnh

Có hai đường đi rời cạnh:

\[
P_1:s\to x\to t,
\qquad
P_2:s\to a\to x\to b\to t.
\]

Hai đường cùng qua \(x\), nhưng không dùng chung cạnh nào. Một lỗi cạnh không thể phá cả hai đường.

Mặt khác, chọn \(S=\{s,a\}\). Khi đó

\[
\delta(S)=\{\{s,x\},\{a,x\}\}
\]

có kích thước \(2\). Xóa hai cạnh này tách \(s\) khỏi \(t\). Ta có cả hai phía của kết luận:

- Hai đường rời cạnh chứng minh phải xóa ít nhất \(2\) cạnh.
- Một lát cắt gồm \(2\) cạnh chứng minh xóa \(2\) cạnh là đủ.

Do đó \(\lambda(s,t)=2\).

### 5.2. Xét lỗi đỉnh

Mọi đường đi từ \(s\) đến \(t\) phải qua \(x\), vì đó là đỉnh duy nhất chung giữa hai nửa của đồ thị. Xóa \(x\) là đủ để tách chúng.

Ban đầu chúng có kết nối, nên không thể dùng tập tách kích thước \(0\). Vì thế

\[
\kappa(s,t)=1.
\]

Không thể có hai đường đi rời đỉnh bên trong: cả hai sẽ buộc phải sử dụng \(x\).

### 5.3. Kết luận cho toàn mạng

Mỗi cạnh nằm trên một tam giác nên không có cầu. Đồ thị liên thông, do đó xóa một cạnh bất kỳ vẫn giữ liên thông. Lát cắt \(\delta(\{s,a\})\) có kích thước \(2\), nên \(\lambda(G)=2\).

Đỉnh \(x\) là đỉnh khớp, nên \(\kappa(G)=1\). Mạng này chịu được một lỗi liên kết bất kỳ, nhưng không chịu được một lỗi nút bất kỳ.

## 6. Định lý Menger: phá vỡ và dự phòng có cùng giá trị tối ưu

### 6.1. Phiên bản cạnh

Với hai đỉnh phân biệt \(s,t\) trong đồ thị hữu hạn vô hướng:

\[
\boxed{
\text{Số đường đi }s\text{–}t\text{ rời cạnh lớn nhất}
=
\lambda(s,t)
}
\]

Định lý áp dụng cả khi \(s,t\) kề nhau. Nếu không có đường đi thì cả hai vế đều bằng \(0\).

### 6.2. Phiên bản đỉnh

Với hai đỉnh phân biệt **không kề nhau** \(s,t\):

\[
\boxed{
\text{Số đường đi }s\text{–}t\text{ rời đỉnh bên trong lớn nhất}
=
\kappa(s,t)
}
\]

Điều kiện không kề nhau bảo đảm tập tách đỉnh đang dùng có ý nghĩa và tồn tại: nếu cần, có thể xóa tất cả đỉnh ngoài \(s,t\).

### 6.3. Vì sao một chiều bất đẳng thức dễ chứng minh?

Giả sử có \(k\) đường đi rời cạnh và \(F\) là một tập cạnh tách \(s,t\). Mỗi đường phải chứa ít nhất một cạnh thuộc \(F\). Vì các đường không dùng chung cạnh, các cạnh được chọn từ những đường khác nhau phải khác nhau. Do đó

\[
k\le |F|.
\]

Điều này đúng với mọi tập tách, nên

\[
\text{số đường rời cạnh lớn nhất}\le\lambda(s,t).
\]

Lập luận tương tự áp dụng cho đỉnh: mỗi đường phải đi qua một đỉnh thuộc tập tách, và các đường rời đỉnh bên trong phải gặp những đỉnh tách khác nhau.

Đây là một dạng lập luận đếm: gán cho mỗi đường một thành phần bắt buộc phải bị xóa để phá đường đó. Tính rời nhau bảo đảm phép gán có thể chọn thành đơn ánh.

Phần sâu hơn của định lý là chiều ngược lại: nếu mọi tập tách đều có ít nhất \(k\) thành phần, ta luôn xây dựng được \(k\) đường đi rời nhau tương ứng. Không chỉ có một giới hạn trên; giới hạn đó đạt được.

## 7. Chứng nhận tối ưu bằng một cặp đối tượng

Muốn chứng minh một con số tối ưu, thường cần cả cận dưới và cận trên.

Để chứng minh \(\lambda(s,t)=k\), có thể đưa ra:

1. \(k\) đường đi đôi một rời cạnh.
2. Một lát cắt \(s\)–\(t\) gồm đúng \(k\) cạnh.

Để chứng minh \(\kappa(s,t)=k\) khi \(s,t\) không kề nhau, có thể đưa ra:

1. \(k\) đường đi đôi một rời đỉnh bên trong.
2. Một tập gồm đúng \(k\) đỉnh trung gian tách \(s,t\).

Ví dụ, tìm thấy ba đường rời cạnh chỉ chứng minh giá trị ít nhất bằng \(3\); vẫn có thể tồn tại đường thứ tư. Tìm thấy một lát cắt bốn cạnh chỉ chứng minh giá trị không vượt quá \(4\); có thể vẫn còn lát cắt nhỏ hơn.

Khi số đường và kích thước tập tách bằng nhau, hai đối tượng xác nhận tối ưu cho nhau. Cách trình bày này hữu ích khi kiểm tra một thuật toán: người đọc có thể kiểm tra các đường và lát cắt mà không phải tin vào mọi bước tính toán bên trong.

## 8. Liên hệ với bài toán luồng cực đại và lát cắt cực tiểu

### 8.1. Dung lượng đơn vị mô hình hóa giới hạn dùng cạnh

Muốn tìm số đường đi rời cạnh trong một đồ thị vô hướng, có thể dựng mạng luồng có hướng như sau:

1. Với mỗi cạnh \(\{u,v\}\), tạo hai cung \(u\to v\) và \(v\to u\).
2. Cho mỗi cung dung lượng \(1\).
3. Tính luồng cực đại từ \(s\) đến \(t\).

Vì dung lượng là số nguyên, tồn tại một luồng cực đại nguyên. Nếu một lời giải gửi luồng theo cả hai chiều trên cùng một cạnh vô hướng, ta có thể triệt tiêu lượng bằng nhau ở hai chiều. Việc này giữ nguyên giá trị luồng và cân bằng luồng ở mỗi đỉnh.

Sau khi triệt tiêu và bỏ các chu trình luồng, ta phân rã phần còn lại thành các đường đi \(s\)–\(t\). Dung lượng \(1\) bảo đảm không cạnh vô hướng nào được dùng bởi hai đường. Vì thế giá trị luồng tương ứng với số đường rời cạnh.

Ở một lát cắt \((S,V\setminus S)\), mỗi cạnh vô hướng băng qua ranh giới đóng góp đúng một cung đi từ \(S\) ra ngoài. Tổng dung lượng lát cắt có hướng vì vậy bằng \(|\delta(S)|\). Định lý luồng cực đại–lát cắt cực tiểu cho phiên bản cạnh của Menger.

### 8.2. Tách đỉnh để mô hình hóa giới hạn dùng nút

Để tìm các đường rời đỉnh bên trong giữa \(s,t\) không kề nhau, ta biến giới hạn trên đỉnh thành giới hạn trên cung:

- Với mỗi đỉnh trung gian \(v\), tạo \(v_{in}\) và \(v_{out}\).
- Thêm cung \(v_{in}\to v_{out}\) có dung lượng \(1\).
- Thay mỗi liên kết ban đầu bằng các cung nối phần ra của đầu này tới phần vào của đầu kia.
- Giữ \(s,t\) làm nguồn, đích; không áp dụng giới hạn \(1\) cho hai đầu mút.
- Cho các cung mô tả liên kết ban đầu dung lượng đủ lớn, chẳng hạn \(M=|V|\).

Mọi đường sử dụng đỉnh trung gian \(v\) đều phải qua cung dung lượng \(1\) của nó. Hai đơn vị luồng không thể cùng sử dụng đỉnh đó.

Do \(s,t\) không kề nhau, xóa toàn bộ \(|V|-2\) đỉnh trung gian là một cách tách chúng. Vì \(M>|V|-2\), một lát cắt cực tiểu không cần chọn cung liên kết có dung lượng \(M\). Nó có thể được biểu diễn bằng các cung dung lượng \(1\) bên trong những đỉnh cần xóa. Vì vậy giá trị luồng cực đại bằng số đường rời đỉnh bên trong lớn nhất và cũng bằng kích thước tập tách đỉnh nhỏ nhất.

Phép biến đổi này minh họa một kỹ thuật mô hình hóa rộng hơn: chuyển một ràng buộc lên đối tượng thành ràng buộc lên cạnh để sử dụng thuật toán đã có.

### 8.3. Tránh nhầm số đường với tổng lưu lượng

Nếu mỗi cạnh có dung lượng \(c(e)\), giá trị lát cắt là

\[
c(\delta(S))=\sum_{e\in\delta(S)}c(e).
\]

Định lý luồng cực đại–lát cắt cực tiểu vẫn nói về **tổng dung lượng truyền tải**. Giá trị luồng khi ấy không mặc nhiên là số đường rời cạnh trong đồ thị gốc.

Ví dụ, một đường duy nhất \(s\to u\to t\), mỗi liên kết có dung lượng \(100\), có thể truyền \(100\) đơn vị luồng. Nhưng nó chỉ cung cấp một đường đi rời cạnh. Nếu một liên kết bị đứt hoàn toàn thì cả kết nối biến mất.

Cũng cần phân biệt dung lượng với chi phí phá hủy. Một liên kết băng thông lớn không nhất thiết cần nhiều lỗi hơn để bị hỏng; nếu mô hình coi mỗi lỗi làm mất một cạnh, phải đếm cạnh chứ không cộng băng thông.

## 9. Từ liên thông cục bộ đến liên thông toàn mạng

\(\lambda(s,t)\) và \(\kappa(s,t)\) mô tả một cặp đầu mút. \(\lambda(G)\) và \(\kappa(G)\) mô tả trường hợp yếu nhất trong toàn đồ thị.

Với đồ thị đơn hữu hạn đang xét, bất đẳng thức cơ bản là

\[
\boxed{\kappa(G)\le\lambda(G)\le\delta(G).}
\]

Vế \(\lambda(G)\le\delta(G)\) có thể thấy trực tiếp: chọn một đỉnh có bậc nhỏ nhất rồi xóa mọi cạnh kề nó. Đỉnh đó bị cô lập, nên ta đã tạo được một lát cắt kích thước \(\delta(G)\).

Bất đẳng thức này cho biết bậc nhỏ nhất đặt một giới hạn trên cho khả năng chịu lỗi. Tuy nhiên, bậc nhỏ nhất lớn không bảo đảm mọi lát cắt đều lớn. Hai nhóm đỉnh dày đặc vẫn có thể được nối với nhau bằng một cầu duy nhất.

Một số họ đồ thị giúp kiểm tra trực giác:

| Đồ thị | \(\kappa(G)\) | \(\lambda(G)\) | Giải thích |
|---|---:|---:|---|
| Đường đi \(P_n\), \(n\ge3\) | 1 | 1 | Một đỉnh trong hoặc một cạnh đủ để chia tách |
| Chu trình \(C_n\), \(n\ge3\) | 2 | 2 | Có hai hướng đi quanh chu trình; cần hai lỗi phù hợp |
| Hai tam giác chung một đỉnh | 1 | 2 | Có đỉnh khớp nhưng không có cầu |
| Đồ thị đầy đủ \(K_n\), \(n\ge2\) | \(n-1\) | \(n-1\) | Bậc mọi đỉnh bằng \(n-1\); dùng quy ước cho độ liên thông đỉnh |

Một đồ thị được gọi là **\(k\)-liên thông cạnh** nếu \(\lambda(G)\ge k\). Điều này tương đương với việc xóa bất kỳ tập ít hơn \(k\) cạnh nào vẫn giữ đồ thị liên thông.

Một đồ thị được gọi là **\(k\)-liên thông đỉnh** nếu nó có ít nhất \(k+1\) đỉnh và vẫn liên thông sau khi xóa bất kỳ tập ít hơn \(k\) đỉnh nào. Với các quy ước trên, điều này tương đương \(\kappa(G)\ge k\).

Cụm từ “bất kỳ tập” là phần cốt lõi. Một mạng chịu được một số tình huống mất hai liên kết chưa chắc là \(3\)-liên thông cạnh; phải chịu được mọi cách chọn hai liên kết bị xóa.

## 10. Cách phân tích một mạng theo từng bước

Giả sử cần đánh giá kết nối từ trung tâm dữ liệu \(s\) đến chi nhánh \(t\).

### Bước 1: xác định loại lỗi

- Nếu lỗi là đứt cáp hoặc mất một liên kết, xét cạnh và đường rời cạnh.
- Nếu lỗi là hỏng bộ định tuyến, xét đỉnh trung gian và đường rời đỉnh bên trong.
- Nếu một sự cố có thể làm hỏng đồng thời cả một nhóm thiết bị, đồ thị với lỗi đơn lẻ chưa mô tả đầy đủ tình huống đó.

Ví dụ, hai tuyến dùng cạnh khác nhau nhưng cùng đi trong một đường ống có thể cùng mất khi đường ống bị phá hỏng. Cần mô hình hóa sự phụ thuộc chung đó trước khi suy ra mức chịu lỗi thực tế.

### Bước 2: xác định phạm vi kết luận

Cần bảo đảm kết nối riêng giữa \(s,t\), hay mọi cặp nút? Một kết quả tốt cho một cặp không tự động chứng minh toàn mạng bền vững.

### Bước 3: tìm một tập tách nhỏ

Quan sát các ranh giới giữa các cụm, các cầu và các đỉnh khớp. Một tập tách nhỏ cung cấp ngay giới hạn trên cho khả năng dự phòng.

### Bước 4: tìm những đường đi rời nhau

Cố gắng xây dựng số đường bằng kích thước tập tách. Nếu làm được, ta có chứng nhận tối ưu. Với mạng lớn, dùng thuật toán luồng và phép tách đỉnh khi phù hợp.

### Bước 5: phát biểu kết luận với đúng lượng từ

Nếu \(\lambda(s,t)=3\), phát biểu chính xác là:

> Sau khi xóa bất kỳ tập nhiều nhất hai cạnh nào, \(s\) vẫn kết nối với \(t\); tồn tại một tập ba cạnh khiến chúng mất kết nối.

Điều này không có nghĩa mọi tập ba cạnh đều gây mất kết nối.

Nếu \(\kappa(s,t)=2\), với \(s,t\) không kề nhau, ta kết luận mọi lỗi một nút trung gian đều được chịu đựng, và có một cặp nút trung gian mà việc xóa đồng thời sẽ ngắt kết nối.

## 11. Độ phức tạp và lựa chọn thuật toán

Không nên liệt kê tất cả đường đi để tìm các đường rời nhau: số đường đi đơn trong một đồ thị có thể tăng rất nhanh theo số đỉnh.

Một số hướng xử lý phù hợp:

| Mục tiêu | Hướng xử lý |
|---|---|
| Kiểm tra \(s,t\) còn kết nối sau một lỗi cụ thể | BFS hoặc DFS trên đồ thị sau khi loại thành phần lỗi |
| Tìm mọi cầu hoặc đỉnh khớp | DFS với thời điểm khám phá và giá trị truy ngược, thời gian \(O(|V|+|E|)\) |
| Tìm \(\lambda(s,t)\) | Luồng cực đại với dung lượng đơn vị |
| Tìm \(\kappa(s,t)\) cho hai đỉnh không kề nhau | Tách đỉnh rồi chạy luồng cực đại |

BFS/DFS sau một tình huống lỗi chỉ xác minh tình huống đó. Để kết luận chịu được mọi tập \(r\) lỗi bằng cách thử trực tiếp, có thể phải kiểm tra tới \(\binom{|E|}{r}\) tập cạnh hoặc \(\binom{|V|-2}{r}\) tập đỉnh trung gian cho một cặp đầu mút. Số lượng tổ hợp này nhanh chóng trở thành trở ngại.

Chẳng hạn, thuật toán Edmonds–Karp tính luồng cực đại trong thời gian \(O(N A^2)\), với \(N\) là số đỉnh và \(A\) là số cung của mạng luồng. Sau phép tách đỉnh, cả số đỉnh và số cung chỉ tăng tuyến tính theo kích thước đồ thị gốc. Có nhiều thuật toán luồng khác; điểm quan trọng ở đây là phép quy đổi tránh phải liệt kê toàn bộ đường đi hoặc mọi tập lỗi.

## 12. Nếu mạng có hướng

Trong mạng có hướng, khả năng đi từ \(s\) đến \(t\) có thể khác khả năng đi ngược lại. Với \(s\in S\), \(t\notin S\), lát cắt phục vụ chiều \(s\to t\) sử dụng các cung **đi ra** khỏi \(S\):

\[
\delta^+(S)=\{(u,v)\in E:u\in S,\ v\notin S\}.
\]

Các cung đi vào \(S\) không được cộng vào dung lượng lát cắt \(s\to t\). Mọi đường đi có hướng từ \(s\) đến \(t\) phải đi qua ít nhất một cung thuộc \(\delta^+(S)\).

Các phiên bản có hướng của Menger liên hệ tập cung hoặc đỉnh tách với các đường đi có hướng rời nhau. Tuy nhiên, khi xét độ bền toàn mạng, cần xác định yêu cầu là liên thông mạnh hay một yêu cầu kết nối theo chiều cụ thể. Không thể áp dụng nguyên xi mọi công thức toàn cục đã trình bày cho đồ thị vô hướng.

## 13. Các nhầm lẫn thường gặp

### “Có nhiều đường khác nhau thì có nhiều dự phòng”

Hai đường có thể khác một đoạn ngắn nhưng cùng dùng một cạnh bắt buộc. Nếu cạnh đó hỏng, cả hai đều mất. Cần kiểm tra tính rời cạnh hoặc rời đỉnh theo loại lỗi.

### “Không có cầu thì không có điểm yếu ở nút”

Hai tam giác chung một đỉnh không có cầu, nhưng đỉnh chung là đỉnh khớp. Khả năng chịu lỗi liên kết và khả năng chịu lỗi nút là hai đại lượng khác nhau.

### “Tìm được một lát cắt là tìm được lát cắt nhỏ nhất”

Một lát cắt cụ thể chỉ cho cận trên. Để chứng minh nó nhỏ nhất, có thể đưa ra số đường rời nhau bằng kích thước lát cắt.

### “Lát cắt tối thiểu” và “lát cắt cực tiểu” luôn giống nhau

Một tập tách **nhỏ nhất theo số phần tử** có kích thước không vượt quá bất kỳ tập tách nào khác. Một tập tách **tối tiểu theo bao hàm** chỉ bảo đảm không thể bỏ bớt phần tử mà vẫn tách được. Hai khái niệm không đồng nhất; các định lý trong bài dùng giá trị nhỏ nhất về kích thước hoặc tổng dung lượng.

### “Hai đầu mút cũng có thể nằm trong tập tách đỉnh”

Nếu cho phép xóa \(s\), một phần lớn bài toán trở nên tầm thường vì xóa một đỉnh đã loại luôn nguồn. Tập tách cục bộ trong bài luôn loại trừ \(s,t\).

### “Giá trị bằng \(k\) nghĩa là mọi \(k\) lỗi đều phá mạng”

Giá trị bằng \(k\) nghĩa là có một tập \(k\) lỗi đủ phá kết nối, còn mọi tập ít hơn \(k\) lỗi đều chưa đủ. Không có khẳng định rằng mọi tập \(k\) thành phần đều gây sự cố.

## 14. Bài tập tự kiểm tra

### Bài 1: mạng hình thoi

Cho các cạnh \(\{s,a\},\{a,t\},\{s,b\},\{b,t\}\), không có cạnh nào khác. Tìm \(\lambda(s,t)\) và \(\kappa(s,t)\).

**Gợi ý lời giải:** Hai đường \(s\to a\to t\) và \(s\to b\to t\) rời cạnh và rời đỉnh bên trong. Tập hai cạnh kề \(s\) là một lát cắt; tập \(\{a,b\}\) tách hai đầu mút. Cả hai giá trị đều bằng \(2\).

### Bài 2: thêm một liên kết trực tiếp

Thêm cạnh \(\{s,t\}\) vào mạng hình thoi. Số đường \(s\)–\(t\) rời cạnh lớn nhất là bao nhiêu? Có thể tiếp tục định nghĩa \(\kappa(s,t)\) bằng cách xóa đỉnh trung gian như trước không?

**Gợi ý lời giải:** Có ba đường rời cạnh: đường trực tiếp và hai đường qua \(a,b\). Xóa ba cạnh kề \(s\) cho một lát cắt cùng kích thước, nên \(\lambda(s,t)=3\). Không có tập đỉnh trung gian nào xóa được cạnh trực tiếp \(\{s,t\}\); công thức cục bộ cho tập tách đỉnh ở trên không áp dụng cho cặp này.

### Bài 3: hai cụm dày đặc nối bằng một cạnh

Cho hai đồ thị đầy đủ \(K_5\) không chung đỉnh, rồi thêm duy nhất một cạnh nối chúng. Bậc nhỏ nhất của mạng là \(4\). Liệu mạng có chịu được mọi lỗi một cạnh không?

**Gợi ý lời giải:** Không. Cạnh nối hai cụm là cầu, nên \(\lambda(G)=1\). Bậc nhỏ nhất chỉ là một cận trên cho độ liên thông cạnh, không phải một cận dưới.

### Bài 4: diễn đạt mức chịu lỗi

Nếu một cặp đầu mút có \(\lambda(s,t)=4\), hãy viết hai khẳng định: một khẳng định về mọi tập lỗi nhỏ và một khẳng định về sự tồn tại của tập lỗi làm mất kết nối.

**Gợi ý lời giải:** Mọi tập gồm nhiều nhất ba cạnh bị xóa đều giữ kết nối giữa \(s,t\). Tồn tại một tập gồm bốn cạnh mà việc xóa toàn bộ chúng sẽ làm mất kết nối.

## 15. Những điều cần nắm vững

Lát cắt đo số thành phần ít nhất phải loại bỏ để phá kết nối. Các đường đi rời nhau đo số tuyến có thể cùng tồn tại mà không phụ thuộc vào cùng một loại thành phần. Định lý Menger chứng minh hai cách đo này trùng nhau cho bài toán cạnh, và cho bài toán đỉnh với hai đầu mút không kề nhau.

Khi lập luận về một mạng, hãy xác định rõ loại lỗi, phạm vi cục bộ hay toàn cục, rồi ghép một họ đường đi rời nhau với một tập tách có cùng kích thước. Cặp đối tượng đó vừa giải thích mức dự phòng, vừa cung cấp bằng chứng kiểm tra được cho kết luận tối ưu.
