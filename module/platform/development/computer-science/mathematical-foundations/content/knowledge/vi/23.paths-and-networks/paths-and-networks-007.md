# Lát cắt, khả năng liên thông và các đường đi rời nhau

Một mạng có thể vẫn kết nối khi một vài liên kết hoặc nút bị hỏng. Để định lượng khả năng chịu lỗi đó, lý thuyết đồ thị nghiên cứu **lát cắt**, **tính liên thông** và số lượng **đường đi rời nhau** giữa các đỉnh. Lát cắt mô tả những cạnh hoặc đỉnh cần loại bỏ để phá vỡ kết nối; tính liên thông đo số lượng tối thiểu cần loại bỏ; còn đường đi rời nhau mô tả những tuyến truyền độc lập.

Định lý Menger kết nối hai góc nhìn này: số đường đi rời nhau lớn nhất giữa hai đỉnh bằng kích thước lát cắt nhỏ nhất tương ứng. Với lát cắt cạnh, ta đếm các cạnh; với lát cắt đỉnh, ta đếm các đỉnh trung gian. Kết quả này không chỉ là một đặc trưng toán học mà còn cho phép dùng thuật toán luồng cực đại–lát cắt cực tiểu để tìm đường đi độc lập trong mạng.

Trong module COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS, các khái niệm này giúp mô hình hóa độ tin cậy của mạng, phân tích điểm nghẽn, chứng minh khả năng kết nối và lựa chọn thuật toán. Bài học tập trung vào đồ thị hữu hạn, vô hướng; các quy ước về đầu mút và trường hợp đặc biệt được nêu rõ khi phát biểu định lý. Đồ thị có hướng cũng có các khái niệm lát cắt và đường đi tương ứng, nhưng phải giữ hướng của cung khi xét khả năng đi tới.

## 1. Đường đi và tính liên thông

Xét đồ thị vô hướng hữu hạn \(G=(V,E)\). Một **đường đi** từ \(s\) đến \(t\) là một dãy đỉnh:

\[
s=v_0,v_1,\ldots,v_k=t
\]

sao cho mỗi cặp liên tiếp \(v_{i-1},v_i\) được nối bởi một cạnh. Độ dài đường đi là số cạnh \(k\). Khi không có đỉnh lặp, đường đi còn được gọi là đường đi đơn.

Hai đỉnh \(s,t\) được gọi là **liên thông** nếu tồn tại ít nhất một đường đi từ \(s\) đến \(t\). Đồ thị là **liên thông** nếu mọi cặp đỉnh đều liên thông. Nếu không, đồ thị có nhiều thành phần liên thông.

Kết nối của đồ thị có thể bị phá vỡ khi xóa cạnh hoặc đỉnh. Ta phân biệt:

- Xóa cạnh giữ lại mọi đỉnh, nhưng có thể làm mất các tuyến nối.
- Xóa đỉnh loại bỏ đỉnh đó cùng tất cả cạnh kề với nó.
- Xóa một tập cạnh hoặc tập đỉnh có thể chia đồ thị thành nhiều thành phần liên thông.

Một mạng có nhiều tuyến thay thế thường chịu lỗi tốt hơn mạng mà mọi đường đi đều phải qua một cạnh hoặc đỉnh duy nhất.

## 2. Lát cắt cạnh

### 2.1. Lát cắt theo một phân hoạch đỉnh

Với tập đỉnh không rỗng và khác toàn bộ \(V\), tức \(\varnothing\ne S\subsetneq V\), ký hiệu:

\[
\delta(S)=
\{\{u,v\}\in E\mid u\in S,\ v\in V\setminus S\}
\]

Tập \(\delta(S)\) gồm tất cả cạnh có một đầu trong \(S\), đầu còn lại ngoài \(S\). Đây là **lát cắt cạnh** do phân hoạch \((S,V\setminus S)\) tạo ra.

Khi xóa mọi cạnh thuộc \(\delta(S)\), không còn cạnh nào nối từ \(S\) sang \(V\setminus S\). Vì thế không còn đường đi nào nối một đỉnh bên trong \(S\) với một đỉnh bên ngoài.

Kích thước lát cắt là:

\[
|\delta(S)|
\]

Ví dụ, nếu \(S=\{s,a\}\) và các cạnh đi từ \(S\) sang phần còn lại là \(\{s,b\}\), \(\{a,c\}\), thì lát cắt có hai cạnh.

### 2.2. Lát cắt tách hai đỉnh

Với hai đỉnh phân biệt \(s,t\), một tập cạnh \(F\subseteq E\) là **lát cắt cạnh s-t** nếu sau khi xóa \(F\), không còn đường đi từ \(s\) đến \(t\).

Mỗi lát cắt phân hoạch \(\delta(S)\) với \(s\in S\), \(t\notin S\) là một lát cắt s-t. Ngược lại, nếu xóa một tập cạnh \(F\) làm mất mọi đường đi s-t, lấy \(S\) là tập đỉnh còn có thể đi tới từ \(s\) sau khi xóa \(F\); mọi cạnh từ \(S\) ra ngoài đều phải thuộc \(F\). Do đó có thể tìm được một lát cắt dạng \(\delta(S)\) nằm trong \(F\).

**Lát cắt s-t nhỏ nhất** là lát cắt có số cạnh ít nhất:

\[
\lambda(s,t)=
\min\{|F|\mid F\text{ là lát cắt cạnh s-t}\}
\]

Trong đồ thị liên thông, giá trị này ít nhất bằng 1.

### 2.3. Cầu

Một cạnh \(e\) là **cầu** (bridge) nếu xóa \(e\) làm tăng số thành phần liên thông của đồ thị.

Trong đồ thị liên thông có ít nhất hai đỉnh, một cạnh là cầu khi và chỉ khi nó tạo thành một lát cắt cạnh có kích thước 1. Cầu là liên kết đơn lẻ mà mọi đường đi giữa một số cặp đỉnh đều phải sử dụng.

Ví dụ, trong mạng có hai cụm được nối với nhau chỉ bằng một cạnh, cạnh nối hai cụm là cầu. Nếu cạnh đó hỏng, mạng bị tách thành hai phần.

Không phải mọi cạnh đều là cầu. Một cạnh nằm trên chu trình không thể là cầu, vì khi xóa cạnh đó, ta vẫn có thể đi vòng theo các cạnh còn lại của chu trình.

## 3. Lát cắt đỉnh

Một **tập đỉnh phân cách s-t** là tập:

\[
X\subseteq V\setminus\{s,t\}
\]

sao cho sau khi xóa các đỉnh trong \(X\) cùng các cạnh kề với chúng, không còn đường đi từ \(s\) đến \(t\).

Ta loại \(s,t\) khỏi tập \(X\) để không thể giải bài toán bằng cách xóa luôn đầu nguồn hoặc đầu đích.

Kích thước nhỏ nhất của tập phân cách là:

\[
\kappa(s,t)=
\min\{|X|\mid
X\subseteq V\setminus\{s,t\},
\ s,t\text{ bị tách trong }G-X\}
\]

Định nghĩa này được dùng trực tiếp khi \(s,t\) không kề nhau. Nếu \(s,t\) có cạnh nối trực tiếp, không thể tách chúng bằng cách chỉ xóa các đỉnh trung gian; khi phát biểu định lý Menger về đỉnh, ta sẽ yêu cầu hai đầu mút không kề nhau.

### 3.1. Đỉnh khớp

Một đỉnh \(v\) là **đỉnh khớp** (articulation point hoặc cut vertex) nếu xóa \(v\) làm tăng số thành phần liên thông.

Đỉnh khớp là một điểm nút mà nhiều tuyến kết nối phải đi qua. Ví dụ, nếu hai nhóm máy chỉ liên lạc với nhau thông qua một bộ định tuyến duy nhất, bộ định tuyến đó là đỉnh khớp trong mô hình mạng tương ứng.

Một đỉnh có bậc 1 trong đồ thị liên thông không phải đỉnh khớp nếu đồ thị còn ít nhất hai đỉnh sau khi xóa nó, bởi việc loại bỏ một lá không làm tách phần còn lại. Trong đồ thị liên thông có ít nhất ba đỉnh, đỉnh khớp chính là một tập phân cách gồm một đỉnh.

## 4. Liên thông cạnh và liên thông đỉnh

### 4.1. Độ liên thông cạnh

Với đồ thị liên thông \(G\) có ít nhất hai đỉnh, **độ liên thông cạnh** ký hiệu \(\lambda(G)\) là số cạnh ít nhất cần xóa để làm đồ thị mất tính liên thông:

\[
\boxed{
\lambda(G)=
\min_{\varnothing\ne S\subsetneq V}|\delta(S)|
}
\]

Đồ thị được gọi là \(k\)-liên thông cạnh nếu xóa ít hơn \(k\) cạnh bất kỳ vẫn giữ đồ thị liên thông.

Ví dụ:

- \(\lambda(G)=1\) khi đồ thị liên thông có cầu.
- \(\lambda(G)\ge2\) nghĩa là không có cạnh đơn lẻ nào mà xóa nó làm đồ thị mất liên thông.
- \(\lambda(G)\ge k\) nghĩa là phải xóa ít nhất \(k\) cạnh mới có thể tách đồ thị.

### 4.2. Độ liên thông đỉnh

Với đồ thị liên thông \(G\) có ít nhất hai đỉnh, **độ liên thông đỉnh** ký hiệu \(\kappa(G)\) là số đỉnh ít nhất cần xóa để đồ thị mất tính liên thông hoặc còn không quá một đỉnh.

Quy ước này xử lý trường hợp đồ thị đầy đủ: với \(K_n\), cần xóa \(n-1\) đỉnh để chỉ còn một đỉnh, nên:

\[
\kappa(K_n)=n-1
\]

Đồ thị được gọi là \(k\)-liên thông đỉnh nếu nó có ít nhất \(k+1\) đỉnh và vẫn liên thông sau khi xóa bất kỳ tập gồm ít hơn \(k\) đỉnh.

Ví dụ:

- Một đồ thị liên thông có đỉnh khớp thường có \(\kappa(G)=1\), nếu đồ thị có ít nhất ba đỉnh.
- Nếu \(\kappa(G)\ge2\), không có đỉnh đơn lẻ nào là điểm phân cách.
- Nếu \(\kappa(G)\ge k\), cần xóa ít nhất \(k\) đỉnh để phá tính liên thông theo quy ước trên.

### 4.3. So sánh hai đại lượng

Độ liên thông cạnh đo khả năng chịu lỗi của liên kết; độ liên thông đỉnh đo khả năng chịu lỗi của nút. Trong đồ thị liên thông, đơn, vô hướng có ít nhất hai đỉnh, ta có bất đẳng thức:

\[
\boxed{
\kappa(G)\le\lambda(G)\le\delta(G)
}
\]

Trong đó \(\delta(G)\) là bậc nhỏ nhất của một đỉnh.

Giải thích trực quan:

- Muốn cô lập một đỉnh có bậc nhỏ nhất, ta chỉ cần xóa tất cả cạnh kề với nó. Vì vậy \(\lambda(G)\le\delta(G)\).
- Bất đẳng thức \(\kappa(G)\le\lambda(G)\) là một kết quả chuẩn về liên thông của đồ thị. Trực giác là một điểm nút có thể làm tắc nghẽn nhiều liên kết và nhiều tuyến kết nối cùng lúc.

Ví dụ, một chu trình \(C_n\) với \(n\ge3\) có mọi đỉnh bậc 2, không có cầu và không có đỉnh khớp. Ta có:

\[
\kappa(C_n)=\lambda(C_n)=2
\]

Trong khi một cây có ít nhất hai đỉnh có:

\[
\lambda(G)=1
\]

vì mọi cạnh của cây đều là cầu. Nếu cây có ít nhất ba đỉnh, nó có ít nhất một đỉnh khớp và \(\kappa(G)=1\).

## 5. Đường đi rời nhau

Hai đường đi được gọi là **rời nhau theo cạnh** (edge-disjoint) nếu chúng không dùng chung cạnh. Chúng có thể đi qua cùng một đỉnh.

Hai đường đi từ \(s\) đến \(t\) được gọi là **rời nhau theo đỉnh bên trong** (internally vertex-disjoint) nếu chúng không có đỉnh chung nào ngoài hai đầu mút \(s,t\). Chúng được phép cùng bắt đầu ở \(s\) và cùng kết thúc ở \(t\).

Hai khái niệm này khác nhau:

- Rời nhau theo cạnh tập trung vào tính độc lập của liên kết.
- Rời nhau theo đỉnh bên trong tập trung vào tính độc lập của các nút trung gian.

Trong đồ thị đơn, với hai đầu mút không kề nhau, hai đường đi rời nhau theo đỉnh bên trong cũng rời nhau theo cạnh. Chiều ngược lại không đúng.

### 5.1. Ví dụ hai đường đi rời cạnh nhưng không rời đỉnh

Xét đồ thị có các cạnh:

\[
\{s,a\},\{a,x\},\{s,b\},\{b,x\},
\{x,c\},\{c,t\},\{x,d\},\{d,t\}
\]

Hai đường đi:

\[
P_1:s-a-x-c-t
\]

\[
P_2:s-b-x-d-t
\]

không dùng chung cạnh, nên rời nhau theo cạnh. Tuy nhiên, chúng cùng đi qua đỉnh trung gian \(x\), nên không rời nhau theo đỉnh bên trong.

Mọi đường đi từ \(s\) đến \(t\) đều phải qua \(x\). Vì vậy tập đỉnh \(\{x\}\) là một tập phân cách s-t có kích thước 1, và không thể có hai đường đi rời nhau theo đỉnh bên trong.

Trong khi đó, hai đường đi trên cho thấy có ít nhất hai đường đi rời nhau theo cạnh. Ví dụ này nhấn mạnh rằng số đường đi độc lập phụ thuộc vào loại tài nguyên ta muốn tránh dùng chung.

## 6. Định lý Menger

Định lý Menger là kết quả trung tâm liên hệ lát cắt nhỏ nhất với số đường đi rời nhau lớn nhất.

### 6.1. Phiên bản cạnh

Với hai đỉnh phân biệt \(s,t\) trong đồ thị vô hướng hữu hạn:

\[
\boxed{
\begin{aligned}
&\text{Số đường đi s-t đôi một rời nhau theo cạnh lớn nhất}\\
&=\text{Số cạnh ít nhất trong một lát cắt cạnh s-t}
\end{aligned}
}
\]

Ký hiệu:

\[
\max\{\text{số đường đi s-t rời cạnh}\}
=\lambda(s,t)
\]

Ý nghĩa: nếu cần xóa ít nhất \(k\) cạnh mới có thể tách \(s\) khỏi \(t\), thì tồn tại \(k\) đường đi s-t đôi một không dùng chung cạnh; đồng thời không thể có nhiều hơn \(k\) đường đi như vậy.

### 6.2. Phiên bản đỉnh

Với hai đỉnh không kề nhau \(s,t\):

\[
\boxed{
\begin{aligned}
&\text{Số đường đi s-t đôi một rời nhau theo đỉnh bên trong lớn nhất}\\
&=\text{Số đỉnh ít nhất cần xóa để tách s khỏi t}
\end{aligned}
}
\]

Ký hiệu:

\[
\max\{\text{số đường đi s-t rời đỉnh bên trong}\}
=\kappa(s,t)
\]

Điều kiện \(s,t\) không kề nhau rất quan trọng: nếu có cạnh trực tiếp \(st\), đường đi chỉ gồm cạnh đó không có đỉnh trung gian, nên không thể loại bỏ nó bằng cách xóa các đỉnh thuộc \(V\setminus\{s,t\}\).

### 6.3. Vì sao hai phía của định lý phải bằng nhau?

Ta có thể thấy một bất đẳng thức dễ dàng:

- Nếu có \(k\) đường đi s-t rời nhau theo cạnh, mọi lát cắt cạnh s-t phải xóa ít nhất một cạnh trên mỗi đường đi. Vì các đường đi không chung cạnh, lát cắt phải có ít nhất \(k\) cạnh.
- Nếu có \(k\) đường đi s-t rời nhau theo đỉnh bên trong, mọi tập phân cách đỉnh phải chạm vào mỗi đường đi ở một đỉnh trung gian khác nhau. Vì các đường đi không chung đỉnh bên trong, tập phân cách phải có ít nhất \(k\) đỉnh.

Do đó:

\[
\text{số đường đi rời nhau}\le
\text{kích thước lát cắt nhỏ nhất}
\]

Điều sâu sắc của định lý Menger là chiều ngược lại: luôn tồn tại đủ số đường đi rời nhau để đạt đúng kích thước lát cắt nhỏ nhất. Ta không chỉ có một giới hạn trên mà còn có một cấu hình đường đi đạt giới hạn đó.

## 7. Liên hệ với định lý luồng cực đại – lát cắt cực tiểu

Một cách tính số đường đi rời nhau là chuyển đồ thị thành mạng luồng.

Mạng luồng gồm:

- Một đồ thị có hướng.
- Nguồn \(s\) và đích \(t\).
- Dung lượng không âm trên mỗi cung.
- Luồng không vượt quá dung lượng và bảo toàn tại các đỉnh trung gian.

Định lý **luồng cực đại – lát cắt cực tiểu** khẳng định:

\[
\boxed{
\text{Giá trị luồng cực đại}
=
\text{Dung lượng lát cắt s-t nhỏ nhất}
}
\]

Nếu mọi cạnh có dung lượng 1, giá trị luồng nguyên cực đại có thể được phân rã thành các đường đi s-t đơn vị cùng một số chu trình. Bỏ các chu trình không làm thay đổi giá trị luồng, ta thu được các đường đi rời nhau theo cạnh.

Đây là cầu nối thuật toán giữa định lý Menger và bài toán tìm đường đi độc lập.

### 7.1. Tìm đường đi rời nhau theo cạnh

Để tìm số đường đi s-t rời nhau theo cạnh trong đồ thị vô hướng:

1. Xem mỗi cạnh là một tài nguyên có dung lượng 1.
2. Xây dựng mạng luồng tương ứng.
3. Tính luồng cực đại từ \(s\) đến \(t\).
4. Phân rã luồng nguyên thành các đường đi s-t.
5. Giá trị luồng cực đại chính là số đường đi rời nhau theo cạnh lớn nhất.

Với đồ thị vô hướng, một cạnh có thể được đi theo hai hướng. Khi mô hình hóa thành mạng có hướng, ta dùng biểu diễn chuẩn cho cạnh vô hướng với dung lượng 1 và xử lý luồng ngược trong mạng dư. Có thể chọn nghiệm luồng cực đại không mang luồng dương đồng thời theo hai chiều ngược nhau trên cùng một cạnh, bằng cách triệt tiêu phần luồng đối nghịch.

### 7.2. Ví dụ luồng đơn vị

Trong đồ thị có hai tuyến độc lập:

\[
P_1:s-a-t,\qquad P_2:s-b-t
\]

nếu bốn cạnh đều khác nhau, ta có thể gửi một đơn vị luồng theo mỗi tuyến. Giá trị luồng là 2.

Mọi lát cắt s-t phải loại bỏ ít nhất một cạnh thuộc \(P_1\) và một cạnh thuộc \(P_2\), nên cần ít nhất hai cạnh. Nếu xóa hai cạnh đi ra khỏi \(s\), ta tách được \(s\) khỏi \(t\). Vậy lát cắt nhỏ nhất có kích thước 2, bằng số đường đi rời cạnh lớn nhất.

## 8. Tìm đường đi rời nhau theo đỉnh bằng tách đỉnh

Để tìm các đường đi không dùng chung đỉnh trung gian, ta chuyển giới hạn trên đỉnh thành giới hạn dung lượng cạnh.

Với mỗi đỉnh \(v\) khác nguồn \(s\) và đích \(t\), tạo hai đỉnh mới:

\[
v_{\mathrm{in}},\qquad v_{\mathrm{out}}
\]

và thêm cung:

\[
v_{\mathrm{in}}\to v_{\mathrm{out}}
\]

có dung lượng 1. Cung này biểu diễn việc sử dụng đỉnh \(v\); dung lượng 1 bảo đảm nhiều nhất một đường đi được đi qua \(v\). Giữ nguyên nguồn và đích, tức quy ước \(s_{\mathrm{in}}=s_{\mathrm{out}}=s\) và \(t_{\mathrm{in}}=t_{\mathrm{out}}=t\).

Với mỗi cạnh vô hướng \(\{u,v\}\) của đồ thị ban đầu, thêm các cung nối đầu ra của một đỉnh đến đầu vào của đỉnh kia theo cả hai chiều, với dung lượng đủ lớn \(M\), chẳng hạn lớn hơn số đỉnh. Nguồn và đích không bị giới hạn dung lượng 1 vì mọi đường đi đều được phép cùng đi qua chúng.

Sau đó:

1. Chạy luồng cực đại từ \(s\) đến \(t\) trên mạng đã tách đỉnh.
2. Dùng các cung dung lượng 1 \(v_{\mathrm{in}}\to v_{\mathrm{out}}\) để giới hạn việc sử dụng đỉnh trung gian.
3. Phân rã luồng nguyên thành các đường đi.
4. Giá trị luồng cực đại bằng số đường đi s-t rời nhau theo đỉnh bên trong lớn nhất, khi \(s,t\) không kề nhau.

Dung lượng \(M\) phải đủ lớn để lát cắt cực tiểu không có lợi khi cắt một cung mô phỏng cạnh thay vì một cung tách đỉnh. Chọn \(M>|V|\) là đủ trong bài toán có tối đa \(|V|-2\) đỉnh trung gian.

### 8.1. Vì sao tách đỉnh hoạt động?

Mọi đường đi ban đầu đi qua đỉnh \(v\) đều phải đi qua cung:

\[
v_{\mathrm{in}}\to v_{\mathrm{out}}
\]

Cung này chỉ có dung lượng 1, nên tổng luồng đi qua nó không vượt quá 1. Khi phân rã luồng thành các đường đi, nhiều nhất một đường đi sử dụng \(v\).

Ngược lại, nếu các đường đi ban đầu rời nhau theo đỉnh bên trong, chúng có thể được chuyển thành các đường đi trong mạng tách đỉnh mà không vi phạm dung lượng 1 trên bất kỳ cung tách đỉnh nào.

Vì thế phép biến đổi bảo toàn chính xác số lượng đường đi cần tìm.

## 9. Phát hiện cầu và đỉnh khớp bằng DFS

Bên cạnh luồng cực đại, DFS có thể tìm các điểm kết nối mong manh trong thời gian tuyến tính.

Trong DFS trên đồ thị vô hướng, mỗi đỉnh \(v\) có thời điểm được thăm:

\[
tin[v]
\]

Định nghĩa:

\[
low[v]=
\min
\begin{cases}
tin[v],\\
tin[a]\text{ với cạnh ngược từ cây con của }v\text{ đến tổ tiên }a,\\
low[u]\text{ với các con DFS }u\text{ của }v
\end{cases}
\]

Nói trực quan, \(low[v]\) là thời điểm thăm sớm nhất mà từ cây con gốc \(v\) có thể chạm tới bằng các cạnh cây và tối đa một cạnh ngược.

### 9.1. Điều kiện nhận biết cầu

Với cạnh cây DFS \((v,u)\), trong đó \(u\) là con của \(v\):

\[
\boxed{low[u]>tin[v]}
\]

khi và chỉ khi cạnh \((v,u)\) là cầu.

Lý do: nếu \(low[u]\le tin[v]\), cây con của \(u\) có đường quay về \(v\) hoặc một tổ tiên của \(v\) mà không cần cạnh \((v,u)\); xóa cạnh đó vẫn còn đường thay thế. Nếu \(low[u]>tin[v]\), không có đường quay lên phía trên, nên cạnh \((v,u)\) là lối nối duy nhất giữa cây con và phần còn lại.

### 9.2. Điều kiện nhận biết đỉnh khớp

Một đỉnh \(v\) không phải gốc DFS là đỉnh khớp nếu tồn tại một con DFS \(u\) sao cho:

\[
\boxed{low[u]\ge tin[v]}
\]

Khi xóa \(v\), cây con gốc \(u\) không thể đi vòng lên một tổ tiên thực sự của \(v\), nên nó bị tách khỏi phần còn lại.

Riêng gốc DFS là đỉnh khớp khi và chỉ khi nó có ít nhất hai con DFS. Nếu gốc chỉ có một con, xóa gốc không làm tách các cây con khác nhau vì chỉ có một cây con.

### 9.3. Độ phức tạp

DFS chỉ thăm mỗi đỉnh một lần và xét mỗi cạnh một số lần hằng. Vì vậy việc tìm tất cả cầu và đỉnh khớp có thời gian:

\[
\boxed{O(|V|+|E|)}
\]

Bộ nhớ phụ cho thời điểm thăm, giá trị low, cha DFS và trạng thái thăm là \(O(|V|)\).

## 10. Ví dụ tổng hợp: phân tích độ bền của mạng

Xét mạng:

\[
V=\{s,a,b,c,t\}
\]

và:

\[
E=\{sa,at,sb,bt,ab,bc,ct\}
\]

Ta có hai đường đi:

\[
P_1:s-a-t,\qquad P_2:s-b-t
\]

Chúng rời nhau theo cạnh và theo đỉnh bên trong. Vì vậy có ít nhất hai đường đi độc lập từ \(s\) đến \(t\).

Mặt khác, hai cạnh \(sa,sb\) là tất cả các cạnh đi ra khỏi \(s\). Xóa chúng sẽ tách \(s\) khỏi \(t\), nên có một lát cắt cạnh kích thước 2. Theo định lý Menger:

\[
\lambda(s,t)=2
\]

Không có một đỉnh đơn lẻ nào mà xóa nó làm mất mọi đường đi s-t: xóa \(a\) vẫn còn \(s-b-t\), xóa \(b\) vẫn còn \(s-a-t\), còn xóa \(c\) không ảnh hưởng hai tuyến đó. Xóa cả \(a\) và \(b\) thì cô lập \(s\), nên tập phân cách đỉnh nhỏ nhất có kích thước đúng bằng 2. Vậy:

\[
\kappa(s,t)=2
\]

Ví dụ cho thấy có thể phân tích cùng một cặp đầu mút bằng hai loại tài nguyên: cạnh và đỉnh trung gian. Số đường đi rời nhau tương ứng bằng kích thước lát cắt nhỏ nhất cùng loại.

## 11. Ứng dụng trong thiết kế mạng và độ tin cậy

### 11.1. Mạng truyền thông

- Đỉnh biểu diễn bộ định tuyến hoặc trạm.
- Cạnh biểu diễn đường truyền giữa hai nút.
- Cầu biểu thị một liên kết đơn lẻ mà khi hỏng sẽ chia mạng.
- Độ liên thông cạnh cho biết số liên kết tối thiểu cần hỏng để mạng mất kết nối.
- Đường đi rời cạnh biểu diễn các tuyến truyền có thể dự phòng liên kết.

Nếu cần chống lỗi nút, phải quan tâm đến đường đi rời đỉnh bên trong và độ liên thông đỉnh. Hai tuyến dùng các liên kết khác nhau nhưng chung một bộ định tuyến trung gian vẫn có thể cùng thất bại khi bộ định tuyến đó hỏng.

### 11.2. Hạ tầng dịch vụ

Trong mô hình phụ thuộc dịch vụ:

- Đỉnh có thể là máy chủ, dịch vụ hoặc trung tâm dữ liệu.
- Cạnh là kết nối hoặc quan hệ phụ thuộc.
- Đỉnh khớp có thể đại diện cho điểm lỗi đơn.
- Lát cắt nhỏ cho thấy nhóm thành phần cần bảo vệ hoặc nhân bản.

Phân tích lát cắt giúp ưu tiên đầu tư dự phòng: tăng số liên kết song song, bổ sung tuyến thay thế hoặc loại bỏ một điểm phụ thuộc đơn.

### 11.3. Hệ thống phân phối

Trong mạng giao thông, đường đi rời nhau có thể mô tả các tuyến thay thế giữa hai khu vực. Nếu mọi tuyến đều phải qua một cây cầu, cạnh tương ứng là cầu trong mô hình đơn giản. Nếu mọi tuyến phải qua một nút giao, nút đó là đỉnh khớp.

Mô hình đồ thị đơn giản hóa thực tế; trong hệ thống có dung lượng hoặc chi phí khác nhau, ta cần mạng luồng có trọng số dung lượng thay vì chỉ đếm số cạnh.

## 12. Phân biệt các khái niệm

| Khái niệm | Đối tượng bị loại bỏ hoặc tránh dùng chung | Đại lượng |
|---|---|---|
| Lát cắt cạnh s-t | Cạnh | Số cạnh cần xóa để tách s và t |
| Lát cắt đỉnh s-t | Đỉnh trung gian | Số đỉnh cần xóa để tách s và t |
| Cầu | Một cạnh | Cạnh mà xóa nó làm tăng số thành phần |
| Đỉnh khớp | Một đỉnh | Đỉnh mà xóa nó làm tăng số thành phần |
| Liên thông cạnh \(\lambda(G)\) | Cạnh trên toàn đồ thị | Số cạnh ít nhất cần xóa để mất liên thông |
| Liên thông đỉnh \(\kappa(G)\) | Đỉnh trên toàn đồ thị | Số đỉnh ít nhất cần xóa để mất liên thông hoặc còn không quá một đỉnh |
| Đường đi rời cạnh | Cạnh | Các đường đi không dùng chung cạnh |
| Đường đi rời đỉnh bên trong | Đỉnh trung gian | Các đường đi chỉ chung hai đầu mút |

Không nên dùng từ “đường đi rời nhau” mà không nói rõ rời theo cạnh hay theo đỉnh. Hai yêu cầu có thể cho kết quả khác nhau.

## 13. Quy trình phân tích một mạng

Khi cần đánh giá khả năng kết nối giữa hai đỉnh hoặc độ bền của toàn mạng, có thể làm theo trình tự:

1. **Mô hình hóa:** xác định đỉnh, cạnh và giả thiết đồ thị vô hướng hay có hướng.
2. **Chọn loại lỗi:** liên kết có thể hỏng, nút có thể hỏng, hay cả hai?
3. **Xác định cặp đầu mút:** cần bảo vệ kết nối giữa \(s,t\) hay cần giữ liên thông toàn mạng?
4. **Tìm điểm lỗi đơn:** dùng DFS để tìm cầu và đỉnh khớp.
5. **Đo liên thông:** tìm lát cắt cạnh hoặc đỉnh nhỏ nhất nếu cần số lượng lỗi tối thiểu.
6. **Đếm tuyến độc lập:** dùng định lý Menger để liên hệ với số đường đi rời nhau.
7. **Chọn thuật toán:** luồng cực đại cho lát cắt cạnh; tách đỉnh rồi chạy luồng cho lát cắt đỉnh; DFS low-link cho cầu và đỉnh khớp.
8. **Kiểm tra chứng cứ:** xác minh các đường đi không dùng chung tài nguyên hoặc lát cắt thực sự tách hai đầu mút.
9. **Diễn giải giới hạn:** kết quả phụ thuộc mô hình, chẳng hạn cạnh có dung lượng như nhau hay mỗi nút có cùng mức độ quan trọng.

## 14. Những lỗi thường gặp

1. **Nhầm lát cắt cạnh với lát cắt đỉnh:** một loại loại bỏ liên kết, loại kia loại bỏ nút trung gian.
2. **Không loại hai đầu mút khỏi tập phân cách đỉnh:** nếu cho phép xóa \(s\) hoặc \(t\), bài toán trở nên vô nghĩa.
3. **Nhầm đường đi rời cạnh với rời đỉnh:** các đường đi có thể không chung cạnh nhưng vẫn dùng chung một đỉnh trung gian.
4. **Quên điều kiện hai đầu mút không kề nhau trong phiên bản đỉnh của Menger:** cạnh trực tiếp \(st\) không thể bị phá bằng cách xóa đỉnh trung gian.
5. **Cho rằng có nhiều đường đi là đủ để mạng chịu mọi lỗi:** phải xét số đường đi rời theo đúng loại tài nguyên có thể hỏng.
6. **Nhầm cầu với cạnh có bậc đầu mút nhỏ:** cầu được xác định bằng việc xóa cạnh có làm tăng số thành phần hay không.
7. **Nhầm đỉnh khớp với đỉnh bậc cao:** một đỉnh bậc lớn vẫn có thể là đỉnh khớp nếu các nhánh phụ thuộc vào nó.
8. **Bỏ qua đồ thị không liên thông:** các định nghĩa liên thông toàn cục cần xét số thành phần ban đầu và quy ước trường hợp đặc biệt.
9. **Dùng dung lượng vô hạn khi tách đỉnh mà không chọn giá trị đủ lớn:** cung mô phỏng cạnh có thể bị cắt thay vì cung giới hạn đỉnh.
10. **Kết luận từ luồng bất kỳ thay vì luồng cực đại:** chỉ luồng cực đại mới bằng lát cắt cực tiểu theo định lý tương ứng.
11. **Bỏ qua chu trình trong luồng:** khi phân rã luồng nguyên, cần loại các chu trình để thu được các đường đi nguồn–đích.
12. **Xem mô hình đơn giản là bản sao hoàn toàn của mạng thực:** dung lượng, xác suất lỗi và chi phí có thể cần được đưa vào mô hình riêng.

## 15. Bài tập tự kiểm tra

**Bài 1.** Một đồ thị liên thông có một cạnh mà khi xóa cạnh đó đồ thị bị tách thành hai thành phần. Cạnh đó được gọi là gì?

**Đáp án:** Cầu (bridge). Đồ thị có độ liên thông cạnh bằng 1.

**Bài 2.** Hai đường đi s-t có thể rời nhau theo cạnh nhưng không rời nhau theo đỉnh bên trong không?

**Đáp án:** Có. Chúng có thể đi qua cùng một đỉnh trung gian nhưng sử dụng các cạnh khác nhau trước và sau đỉnh đó.

**Bài 3.** Phát biểu phiên bản cạnh của định lý Menger.

**Đáp án:** Số đường đi s-t đôi một rời nhau theo cạnh lớn nhất bằng số cạnh ít nhất cần xóa để tách s khỏi t.

**Bài 4.** Vì sao phiên bản đỉnh của định lý Menger thường yêu cầu \(s,t\) không kề nhau?

**Đáp án:** Nếu \(s,t\) có cạnh trực tiếp, đường đi chỉ gồm cạnh đó không có đỉnh trung gian. Không thể loại bỏ đường đi này bằng cách xóa các đỉnh khác \(s,t\), nên tập phân cách đỉnh không tồn tại theo định nghĩa thông thường.

**Bài 5.** Trong thuật toán tách đỉnh, vì sao cung \(v_{\mathrm{in}}\to v_{\mathrm{out}}\) có dung lượng 1?

**Đáp án:** Mọi đường đi qua \(v\) phải đi qua cung đó. Dung lượng 1 bảo đảm nhiều nhất một đường đi được sử dụng đỉnh trung gian \(v\).

**Bài 6.** Điều kiện low-link nào nhận biết cạnh cây DFS \((v,u)\) là cầu?

**Đáp án:**

\[
low[u]>tin[v]
\]

Không có đường từ cây con của \(u\) quay về \(v\) hoặc tổ tiên của \(v\) mà không dùng cạnh cây đó.

**Bài 7.** Một đồ thị liên thông có ít nhất ba đỉnh và có đỉnh khớp thì độ liên thông đỉnh bằng bao nhiêu?

**Đáp án:** Bằng 1, vì chỉ cần xóa một đỉnh khớp là đồ thị mất liên thông, trong khi đồ thị ban đầu đang liên thông.

## Kết luận

Lát cắt mô tả tập cạnh hoặc đỉnh cần loại bỏ để phá kết nối. Độ liên thông cạnh và độ liên thông đỉnh đo số lượng tối thiểu của từng loại tài nguyên cần loại bỏ. Cầu và đỉnh khớp là các trường hợp điểm lỗi đơn. Đường đi rời cạnh và đường đi rời đỉnh bên trong đo số tuyến thay thế độc lập theo hai tiêu chí khác nhau.

Định lý Menger phát biểu sự bằng nhau giữa số đường đi rời nhau lớn nhất và kích thước lát cắt nhỏ nhất tương ứng. Định lý luồng cực đại–lát cắt cực tiểu biến kết quả này thành phương pháp tính toán: dùng dung lượng đơn vị cho bài toán rời cạnh và tách đỉnh để xử lý bài toán rời đỉnh. DFS low-link bổ sung cách tìm cầu và đỉnh khớp trong thời gian tuyến tính.

Khi phân tích một mạng, hãy xác định rõ loại thành phần có thể hỏng, cặp đầu mút cần bảo vệ và tiêu chí rời nhau cần đạt. Việc phân biệt lát cắt cạnh, lát cắt đỉnh, đường đi rời cạnh và đường đi rời đỉnh giúp đánh giá chính xác điểm nghẽn và mức độ dự phòng của mạng.
