# Đường đi, hành trình, vết đi và chu trình

Trong lý thuyết đồ thị, ta thường cần mô tả cách di chuyển từ đỉnh này sang đỉnh khác. Một tuyến đường có thể đi qua một đỉnh nhiều lần, dùng lại một cạnh, hoặc quay về điểm xuất phát. Những khả năng này dẫn đến các khái niệm gần nhau nhưng khác nhau: **hành trình** (walk), **vết đi** (trail), **đường đi đơn** (path) và **chu trình** (cycle).

Phân biệt các khái niệm này rất quan trọng khi mô hình hóa mạng lưới, kiểm tra khả năng kết nối, tìm tuyến đi qua mọi cạnh hoặc mọi đỉnh, và chứng minh tính chất của đồ thị. Bài học dùng quy ước phổ biến trong đồ thị vô hướng đơn: hành trình được phép lặp đỉnh và cạnh; vết đi không lặp cạnh; đường đi đơn không lặp đỉnh; chu trình là đường đi khép kín, chỉ lặp lại đỉnh đầu ở cuối. Với đồ thị có hướng hoặc đa đồ thị, ta sẽ nêu rõ cách điều chỉnh.

## 1. Đồ thị và dãy đỉnh kề nhau

Một đồ thị vô hướng \(G=(V,E)\) gồm:

- \(V\) là tập đỉnh.
- \(E\) là tập cạnh, mỗi cạnh nối hai đỉnh.

Một hành trình có thể được viết dưới dạng:

\[
v_0,e_1,v_1,e_2,\ldots,e_k,v_k
\]

Trong đó cạnh \(e_i\) nối \(v_{i-1}\) với \(v_i\). Nếu đồ thị đơn và vô hướng, ta thường viết ngắn gọn dãy đỉnh:

\[
v_0,v_1,\ldots,v_k
\]

với điều kiện mỗi cặp đỉnh liên tiếp đều kề nhau.

**Độ dài** của hành trình là số cạnh được đi qua, tức \(k\), không phải số đỉnh xuất hiện trong dãy. Một hành trình chỉ gồm một đỉnh \(v_0\), không đi qua cạnh nào, có độ dài 0.

### Một đồ thị dùng xuyên suốt bài học

Xét đồ thị vô hướng đơn:

\[
V=\{A,B,C,D,E\}
\]

và:

\[
E=\{AB,BC,CA,AD,DE,EA\}
\]

Đồ thị gồm hai tam giác \(A-B-C-A\) và \(A-D-E-A\), chung đỉnh \(A\).

~~~text
       B
      / \
     A---C
    / \
   E---D
~~~

Mỗi cạnh được xem là không có hướng: đi từ \(A\) đến \(B\) hay từ \(B\) đến \(A\) đều dùng cùng cạnh \(AB\).

## 2. Hành trình (walk)

**Hành trình** là một dãy đỉnh liên tiếp kề nhau. Trong một hành trình, cả đỉnh lẫn cạnh đều có thể xuất hiện nhiều lần.

Với đồ thị vô hướng, dãy:

\[
A,B,C,B,A
\]

là một hành trình vì:

- \(A\) kề \(B\) qua cạnh \(AB\).
- \(B\) kề \(C\) qua cạnh \(BC\).
- \(C\) kề \(B\) qua chính cạnh \(BC\).
- \(B\) kề \(A\) qua chính cạnh \(AB\).

Hành trình này có độ dài 4. Nó đi qua các đỉnh \(A,B,C\), trong đó \(B\) xuất hiện hai lần và các cạnh \(AB,BC\) đều được dùng lại.

### Hành trình đóng và hành trình mở

Hành trình \(v_0,\ldots,v_k\) là **đóng** nếu:

\[
v_0=v_k
\]

Nếu \(v_0\ne v_k\), đó là hành trình **mở**.

Ví dụ:

- \(A,B,C,B,A\) là hành trình đóng.
- \(A,B,C,D\) là hành trình mở nếu các cạnh liên tiếp tồn tại.

Mọi vết đi, đường đi hoặc chu trình đều có thể xem là một hành trình với những điều kiện bổ sung.

## 3. Vết đi (trail)

**Vết đi** là một hành trình không lặp cạnh. Vết đi vẫn có thể đi qua cùng một đỉnh nhiều lần, miễn là mỗi cạnh chỉ được sử dụng tối đa một lần.

Trong đồ thị đang xét, dãy:

\[
A,B,C,A,D,E
\]

là một vết đi:

- Các cạnh được sử dụng lần lượt là \(AB,BC,CA,AD,DE\).
- Không có cạnh nào bị lặp.
- Đỉnh \(A\) xuất hiện hai lần.

Vết đi này có độ dài 5 và là vết đi mở vì bắt đầu ở \(A\), kết thúc ở \(E\).

### Vết đi đóng

Một vết đi là **vết đi đóng** nếu đỉnh đầu trùng đỉnh cuối. Trong nhiều tài liệu, vết đi đóng còn được gọi là **mạch** (circuit), tùy quy ước thuật ngữ. Thuật ngữ “chu trình Euler” thường dành cho mạch sử dụng mọi cạnh của đồ thị đúng một lần.

Ví dụ:

\[
A,B,C,A,D,E,A
\]

là vết đi đóng có độ dài 6. Các cạnh \(AB,BC,CA,AD,DE,EA\) đều khác nhau, nhưng đỉnh \(A\) xuất hiện ở đầu, giữa và cuối dãy.

Vết đi đóng này không phải chu trình đơn vì đỉnh \(A\) lặp lại ở vị trí giữa ngoài lần xuất hiện đầu và cuối.

## 4. Đường đi đơn (path)

Trong bài học này, **đường đi** được hiểu theo nghĩa đường đi đơn: một hành trình không lặp đỉnh. Vì các đỉnh không lặp nên các cạnh của đường đi cũng không lặp.

Ví dụ:

\[
B,A,D,E
\]

là một đường đi đơn có độ dài 3. Các đỉnh \(B,A,D,E\) đều khác nhau và các cạnh lần lượt là \(BA,AD,DE\).

Ngược lại:

\[
A,B,C,A,D
\]

không phải đường đi đơn vì đỉnh \(A\) xuất hiện hai lần. Dãy này vẫn là một hành trình và cũng là một vết đi nếu các cạnh liên tiếp hợp lệ và không lặp.

### Đường đi tầm thường

Một đỉnh đơn lẻ \(v\) được xem là đường đi tầm thường có độ dài 0. Không có cạnh nào được đi qua và tập đỉnh của đường đi chỉ có \(v\).

### Đường đi giữa hai đỉnh

Một đường đi từ \(u\) đến \(v\) là dãy bắt đầu ở \(u\), kết thúc ở \(v\) và thỏa điều kiện đường đi đơn. Nếu có ít nhất một đường đi từ \(u\) đến \(v\), hai đỉnh được gọi là liên thông với nhau trong đồ thị vô hướng.

Nếu chỉ cần chứng minh có thể đi từ \(u\) đến \(v\), một hành trình bất kỳ cũng đủ. Nếu hành trình có lặp đỉnh, ta có thể loại bỏ đoạn vòng lặp để thu được một đường đi đơn có cùng hai đầu mút.

## 5. Chu trình (cycle)

**Chu trình** là một đường đi đóng: bắt đầu và kết thúc tại cùng một đỉnh, đồng thời không lặp đỉnh nào khác ngoài sự trùng nhau giữa đỉnh đầu và đỉnh cuối.

Trong đồ thị vô hướng đơn, chu trình thường có độ dài ít nhất 3:

\[
v_0,v_1,\ldots,v_{k-1},v_k
\]

với:

- \(v_k=v_0\).
- Các đỉnh \(v_0,v_1,\ldots,v_{k-1}\) đôi một khác nhau.
- Các đỉnh liên tiếp được nối bởi cạnh.

Ví dụ:

\[
A,B,C,A
\]

là chu trình độ dài 3. Tương tự:

\[
A,D,E,A
\]

cũng là chu trình độ dài 3.

### Chu trình khác vết đi đóng như thế nào?

Chu trình không lặp đỉnh bên trong. Vết đi đóng chỉ yêu cầu không lặp cạnh và quay về đỉnh xuất phát; nó có thể lặp đỉnh khác.

Vì vậy:

- Mọi chu trình đều là vết đi đóng.
- Không phải mọi vết đi đóng đều là chu trình.

Ví dụ:

\[
A,B,C,A,D,E,A
\]

là vết đi đóng nhưng không phải chu trình vì đỉnh \(A\) xuất hiện ở giữa dãy.

## 6. Bảng so sánh các khái niệm

| Khái niệm | Lặp đỉnh? | Lặp cạnh? | Đầu và cuối |
|---|---|---|---|
| Hành trình (walk) | Được phép | Được phép | Có thể khác hoặc trùng |
| Vết đi (trail) | Được phép | Không | Có thể khác hoặc trùng |
| Đường đi đơn (path) | Không | Không | Có thể khác; đường đi đóng không tầm thường được xét là chu trình |
| Vết đi đóng (circuit) | Được phép lặp đỉnh bên trong | Không | Trùng nhau |
| Chu trình (cycle) | Chỉ đỉnh đầu lặp lại ở cuối | Không | Trùng nhau |

Có thể ghi nhớ quan hệ bao hàm:

\[
\text{Chu trình}\subseteq
\text{Vết đi đóng}\subseteq
\text{Hành trình đóng}
\]

và:

\[
\text{Đường đi đơn}\subseteq
\text{Vết đi}\subseteq
\text{Hành trình}
\]

Các quan hệ này dùng quy ước thuật ngữ đã nêu ở đầu bài. Một số tài liệu dùng từ “đường đi” theo nghĩa rộng hơn, vì vậy khi đọc tài liệu khác cần kiểm tra định nghĩa được sử dụng.

## 7. Cách kiểm tra một dãy có thuộc loại nào

Giả sử đã có dãy đỉnh \(v_0,v_1,\ldots,v_k\). Ta có thể kiểm tra theo thứ tự:

1. **Kiểm tra tính kề:** mọi cặp liên tiếp có được nối bằng cạnh hợp lệ không? Nếu không, dãy không phải hành trình.
2. **Kiểm tra cạnh lặp:** nếu không có cạnh nào lặp, dãy là vết đi.
3. **Kiểm tra đỉnh lặp:** nếu không có đỉnh nào lặp, dãy là đường đi đơn.
4. **Kiểm tra đóng:** nếu đỉnh đầu bằng đỉnh cuối, hành trình là đóng; nếu đồng thời không lặp cạnh, đó là vết đi đóng.
5. **Kiểm tra chu trình:** nếu đóng và các đỉnh bên trong đôi một khác nhau, ta có chu trình theo quy ước đồ thị đơn.

Lưu ý: kiểm tra cạnh phải dựa trên cạnh thực tế của đồ thị. Trong đồ thị vô hướng, đi \(u\to v\) rồi \(v\to u\) là dùng lại cùng một cạnh. Trong đồ thị có hướng, hai cung ngược chiều là hai cung khác nhau nếu cả hai đều tồn tại.

## 8. Ví dụ phân loại trên cùng một đồ thị

Với đồ thị có các cạnh \(AB,BC,CA,AD,DE,EA\):

| Dãy đỉnh | Độ dài | Phân loại | Lý do |
|---|---:|---|---|
| \(A,B,C,B,A\) | 4 | Hành trình đóng | Lặp cạnh \(AB,BC\) |
| \(A,B,C,A,D,E\) | 5 | Vết đi mở | Không lặp cạnh, nhưng lặp đỉnh \(A\) |
| \(B,A,D,E\) | 3 | Đường đi đơn | Không lặp đỉnh |
| \(A,B,C,A\) | 3 | Chu trình | Đóng và không lặp đỉnh bên trong |
| \(A,B,C,A,D,E,A\) | 6 | Vết đi đóng | Không lặp cạnh, nhưng lặp đỉnh \(A\) bên trong |

Ví dụ giúp thấy rằng độ dài không quyết định loại dãy. Một dãy dài có thể là hành trình, vết đi hoặc đường đi; cần kiểm tra việc lặp đỉnh, lặp cạnh và điều kiện đóng.

## 9. Đồ thị có hướng

Trong đồ thị có hướng, cạnh được gọi là **cung** và có hướng từ đỉnh đầu đến đỉnh cuối. Một dãy:

\[
v_0,v_1,\ldots,v_k
\]

chỉ hợp lệ nếu với mỗi \(i\), cung \(v_{i-1}\to v_i\) tồn tại.

Các định nghĩa vẫn dựa trên việc lặp đỉnh và lặp cung:

- Hành trình có hướng (directed walk): được lặp đỉnh và cung.
- Vết đi có hướng (directed trail): không lặp cung.
- Đường đi đơn có hướng (directed path): không lặp đỉnh.
- Chu trình có hướng (directed cycle): khép kín và không lặp đỉnh ngoài đỉnh đầu ở cuối.

Không thể tự ý đảo chiều một cung. Nếu có cung \(A\to B\) nhưng không có cung \(B\to A\), dãy \(A,B\) hợp lệ còn \(B,A\) thì không.

### Ví dụ

Cho các cung:

\[
A\to B,\quad B\to C,\quad C\to A,\quad A\to D
\]

Dãy \(A,B,C,A\) là chu trình có hướng. Dãy \(A,D\) là đường đi có hướng độ dài 1. Dãy \(D,A\) không phải hành trình có hướng nếu không có cung \(D\to A\).

## 10. Đường đi và tính liên thông

Trong đồ thị vô hướng, hai đỉnh \(u,v\) liên thông nếu tồn tại một đường đi từ \(u\) đến \(v\). Một đồ thị được gọi là **liên thông** nếu mọi cặp đỉnh đều liên thông.

Một số tính chất:

- Nếu có hành trình từ \(u\) đến \(v\), thì có một đường đi đơn từ \(u\) đến \(v\).
- Quan hệ “có đường đi giữa hai đỉnh” là quan hệ tương đương trên tập đỉnh của đồ thị vô hướng.
- Các lớp tương đương của quan hệ này tạo thành các thành phần liên thông.
- Đồ thị liên thông có đúng một thành phần liên thông.

Trong đồ thị có hướng, có hai khái niệm thường dùng:

- **Liên thông mạnh:** với mọi cặp đỉnh \(u,v\), có đường đi có hướng từ \(u\) đến \(v\) và từ \(v\) đến \(u\).
- **Liên thông yếu:** nếu bỏ hướng các cung, đồ thị vô hướng thu được là liên thông.

Đường đi là công cụ mô tả khả năng tiếp cận; hành trình chỉ cần tồn tại cũng đủ để chứng minh khả năng tiếp cận, nhưng đường đi đơn giúp loại bỏ các vòng lặp không cần thiết.

## 11. Liên hệ với đường đi Euler và Hamilton

Hai bài toán nổi tiếng trong lý thuyết đồ thị tập trung vào hai đối tượng khác nhau.

### Đường đi Euler

Một **đường đi Euler** là vết đi sử dụng mỗi cạnh đúng một lần. Nếu vết đi Euler bắt đầu và kết thúc ở cùng một đỉnh, nó là **chu trình Euler**.

Đặc điểm quan trọng là điều kiện trên cạnh:

- Không được bỏ sót cạnh.
- Không được dùng lại cạnh.
- Đỉnh có thể xuất hiện nhiều lần.

Với đồ thị vô hướng hữu hạn, bỏ qua các đỉnh cô lập, đồ thị có chu trình Euler khi và chỉ khi đồ thị liên thông và mọi đỉnh có bậc chẵn. Đồ thị có vết đi Euler mở khi và chỉ khi đồ thị liên thông và có đúng hai đỉnh bậc lẻ. Nếu không có đỉnh bậc lẻ, tồn tại chu trình Euler; nếu có đúng hai đỉnh bậc lẻ, vết đi Euler mở bắt đầu ở một đỉnh bậc lẻ và kết thúc ở đỉnh kia.

### Đường đi Hamilton

Một **đường đi Hamilton** là đường đi đơn đi qua mọi đỉnh đúng một lần. Một **chu trình Hamilton** là chu trình đi qua mọi đỉnh của đồ thị.

Đặc điểm quan trọng là điều kiện trên đỉnh:

- Mọi đỉnh phải được thăm.
- Không lặp đỉnh trong đường đi.
- Không yêu cầu phải sử dụng mọi cạnh.

Định lý Euler có tiêu chuẩn bậc đơn giản như trên, còn bài toán Hamilton tổng quát khó hơn nhiều; không có tiêu chuẩn đơn giản chỉ dựa vào bậc đỉnh áp dụng cho mọi đồ thị.

### So sánh Euler và Hamilton

| Bài toán | Đối tượng phải dùng/thăm | Cho phép lặp |
|---|---|---|
| Euler | Mỗi cạnh đúng một lần | Có thể lặp đỉnh |
| Hamilton | Mỗi đỉnh đúng một lần | Không lặp đỉnh trong chu trình ngoài điểm đầu/cuối |

Nhầm lẫn giữa hai bài toán thường dẫn đến áp dụng sai định nghĩa: Euler tập trung vào cạnh, Hamilton tập trung vào đỉnh.

## 12. Cây và đường đi duy nhất

Một cây là đồ thị vô hướng liên thông và không có chu trình. Một tính chất cơ bản:

> Giữa hai đỉnh bất kỳ của một cây có đúng một đường đi đơn.

Nếu tồn tại hai đường đi đơn khác nhau giữa cùng hai đỉnh, phần khác nhau giữa chúng sẽ tạo thành một chu trình. Điều đó mâu thuẫn với giả thiết cây không có chu trình.

Ngược lại, nếu đồ thị liên thông nhưng không có chu trình, nó là cây. Tính chất đường đi duy nhất hữu ích trong cây thư mục, cấu trúc phân cấp, mạng kết nối tối giản và cây tìm kiếm.

Ví dụ, trong cây:

~~~text
      A
     / \
    B   C
   /     \
  D       E
~~~

đường đi đơn từ \(D\) đến \(E\) là duy nhất:

\[
D,B,A,C,E
\]

## 13. Ứng dụng trong khoa học máy tính

### Định tuyến mạng

Router và thiết bị mạng được mô hình hóa bằng đỉnh, liên kết bằng cạnh. Một tuyến truyền dữ liệu có thể được mô tả bằng đường đi đơn để tránh vòng lặp. Nếu hệ thống cho phép một gói tin đi qua một nút nhiều lần, lịch sử chuyển tiếp có thể là một hành trình.

### Duyệt đồ thị

Các thuật toán BFS và DFS xây dựng hoặc khám phá những đường đi qua đồ thị. Trong quá trình duyệt, thuật toán thường dùng trạng thái đã thăm để tránh xử lý lặp vô hạn khi đồ thị có chu trình.

### Kiểm tra vòng phụ thuộc

Trong đồ thị phụ thuộc, chu trình biểu thị một chuỗi phụ thuộc quay lại thành phần ban đầu. Ví dụ, nếu tác vụ \(A\) phụ thuộc \(B\), \(B\) phụ thuộc \(C\), và \(C\) phụ thuộc \(A\), đồ thị có chu trình:

\[
A\to B\to C\to A
\]

Chu trình có thể báo hiệu phụ thuộc vòng khiến việc sắp xếp thực hiện không thể hoàn tất theo thứ tự topo.

### Lập lịch và thứ tự topo

Một đồ thị có hướng không chu trình (DAG) không có chu trình có hướng. Trong DAG, thứ tự topo sắp xếp các đỉnh sao cho mọi cung đi từ đỉnh đứng trước đến đỉnh đứng sau. Nếu đồ thị có chu trình, không tồn tại thứ tự topo.

### Kiểm thử và duyệt trạng thái

Trong đồ thị trạng thái, mỗi đỉnh biểu diễn một trạng thái và mỗi cạnh biểu diễn một bước chuyển. Hành trình mô tả một chuỗi thực thi; đường đi đơn mô tả chuỗi trạng thái không lặp; chu trình chỉ ra khả năng hệ thống quay lại trạng thái cũ.

## 14. Quy trình giải bài toán về đường đi

Khi gặp bài toán yêu cầu xác định một dãy đỉnh có hợp lệ hay không, hãy:

1. **Xác định loại đồ thị:** vô hướng hay có hướng, đơn đồ thị hay đa đồ thị, có khuyên hay không.
2. **Viết rõ dãy đỉnh và cạnh/cung:** không chỉ dựa vào hình vẽ; liệt kê các cạnh được dùng theo thứ tự.
3. **Kiểm tra tính kề:** từng bước chuyển phải là cạnh hoặc cung tồn tại.
4. **Tính độ dài:** đếm số cạnh/cung được đi qua.
5. **Đánh dấu các đỉnh đã thăm:** phát hiện đỉnh lặp.
6. **Đánh dấu các cạnh đã dùng:** phát hiện cạnh lặp; với đồ thị có hướng phải phân biệt hai cung ngược chiều.
7. **Kiểm tra điểm đầu và cuối:** xác định dãy mở hay đóng.
8. **Áp dụng định nghĩa chặt nhất:** phân loại là hành trình, vết đi, đường đi đơn, vết đi đóng hay chu trình.
9. **Nếu bài toán có đối tượng đặc biệt:** kiểm tra riêng yêu cầu Euler (mọi cạnh) hoặc Hamilton (mọi đỉnh).

## 15. Những lỗi thường gặp

- **Nhầm độ dài với số đỉnh:** độ dài là số cạnh/cung đã đi qua; dãy \(k+1\) đỉnh liên tiếp có độ dài \(k\).
- **Cho rằng vết đi không được lặp đỉnh:** vết đi chỉ cấm lặp cạnh; đỉnh vẫn có thể xuất hiện nhiều lần.
- **Cho rằng hành trình không được lặp cạnh:** hành trình cho phép lặp cả đỉnh lẫn cạnh.
- **Gọi mọi vết đi đóng là chu trình:** chu trình còn yêu cầu không lặp đỉnh bên trong.
- **Nhầm đường đi đơn với hành trình:** đường đi đơn không lặp đỉnh; hành trình không có điều kiện này.
- **Trong đồ thị vô hướng, xem \(u,v\) và \(v,u\) là hai cạnh khác nhau:** chúng là cùng một cạnh.
- **Trong đồ thị có hướng, đảo chiều cung:** chỉ được đi theo hướng cung tồn tại.
- **Nhầm Euler với Hamilton:** Euler dùng mỗi cạnh đúng một lần; Hamilton thăm mỗi đỉnh đúng một lần.
- **Suy ra đồ thị liên thông chỉ từ một vài đường đi:** phải xét mọi cặp đỉnh hoặc chứng minh tất cả đỉnh thuộc cùng thành phần.
- **Bỏ qua quy ước thuật ngữ:** một số tài liệu dùng “đường đi” theo nghĩa rộng; cần nêu định nghĩa trước khi chứng minh.

## 16. Tự kiểm tra

**Bài 1.** Một hành trình có thể lặp lại cạnh không?

Có. Hành trình chỉ yêu cầu hai đỉnh liên tiếp được nối bởi cạnh; nó cho phép lặp đỉnh và cạnh.

**Bài 2.** Một vết đi có thể đi qua cùng một đỉnh hai lần không?

Có. Vết đi cấm lặp cạnh nhưng không cấm lặp đỉnh.

**Bài 3.** Dãy \(A,B,C,A\) trong đồ thị đang xét thuộc loại nào?

Đây là chu trình độ dài 3: các đỉnh liên tiếp kề nhau, đỉnh đầu bằng đỉnh cuối và không có đỉnh lặp bên trong.

**Bài 4.** Dãy \(A,B,C,A,D,E,A\) là chu trình hay vết đi đóng?

Đây là vết đi đóng vì không lặp cạnh và bắt đầu/kết thúc ở \(A\). Nó không phải chu trình vì \(A\) xuất hiện thêm ở vị trí giữa.

**Bài 5.** Đường đi Euler và đường đi Hamilton khác nhau ở điểm nào?

Euler yêu cầu dùng mỗi cạnh đúng một lần và có thể lặp đỉnh. Hamilton yêu cầu thăm mỗi đỉnh đúng một lần và không cần dùng mọi cạnh.

**Bài 6.** Nếu có hành trình từ \(u\) đến \(v\), có thể kết luận có đường đi đơn từ \(u\) đến \(v\) trong đồ thị vô hướng không?

Có. Ta loại bỏ các đoạn vòng lặp do đỉnh xuất hiện nhiều lần; quá trình này giữ nguyên hai đầu mút và cuối cùng thu được một đường đi không lặp đỉnh.

**Bài 7.** Vì sao không thể đảo một cung trong đồ thị có hướng khi kiểm tra hành trình?

Vì cung có hướng chỉ cho phép đi từ đỉnh đầu đến đỉnh cuối. Chiều ngược lại chỉ hợp lệ nếu có một cung ngược riêng.

Hành trình, vết đi, đường đi đơn và chu trình khác nhau ở điều kiện lặp đỉnh, lặp cạnh và việc quay về đỉnh xuất phát. Khi xác định đúng những điều kiện này, ta có thể kiểm tra kết nối, phát hiện vòng phụ thuộc, phân tích đường đi Euler và Hamilton, cũng như mô tả chính xác các chuỗi chuyển trạng thái trong hệ thống tính toán.
