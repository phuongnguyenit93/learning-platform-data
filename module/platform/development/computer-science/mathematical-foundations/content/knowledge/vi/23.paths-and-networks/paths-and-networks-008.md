# Định lý Menger và quan hệ giữa đường đi với lát cắt

## 1. Bài toán kết nối giữa hai đỉnh

Trong một mạng, ta thường muốn biết có bao nhiêu tuyến độc lập nối hai điểm \(s\) và \(t\). Chẳng hạn, trong mạng truyền thông, nhiều tuyến độc lập giúp hệ thống tiếp tục hoạt động khi một liên kết bị hỏng. Trong đồ thị, câu hỏi này được mô tả bằng các đường đi và các lát cắt.

Cho đồ thị vô hướng hữu hạn \(G=(V,E)\), cùng hai đỉnh phân biệt \(s,t\).

- Một **đường đi \(s-t\)** là một dãy đỉnh bắt đầu ở \(s\), kết thúc ở \(t\), trong đó hai đỉnh liên tiếp được nối bởi một cạnh. Ta có thể giả sử đường đi không lặp đỉnh.
- Hai đường đi **không chung cạnh** nếu không có cạnh nào xuất hiện trong cả hai đường đi.
- Hai đường đi **không chung đỉnh trong** (internally vertex-disjoint) nếu chúng không có đỉnh chung nào ngoài hai đầu mút \(s,t\). Các đường đi được phép cùng bắt đầu ở \(s\) và cùng kết thúc ở \(t\).
- Một **lát cắt cạnh \(s-t\)** là tập cạnh mà khi xóa chúng, không còn đường đi nào nối \(s\) với \(t\).
- Một **tập phân cách đỉnh \(s-t\)** là tập đỉnh khác \(s,t\) mà khi xóa các đỉnh đó cùng các cạnh kề chúng, \(s\) và \(t\) không còn được nối với nhau.

Hai cách phá vỡ kết nối có ý nghĩa khác nhau. Xóa cạnh làm mất các liên kết cụ thể; xóa một đỉnh trung gian làm mất tất cả các liên kết đi qua điểm đó.

## 2. Hai phiên bản của định lý Menger

Định lý Menger liên hệ số đường đi độc lập lớn nhất với kích thước lát cắt nhỏ nhất. Có hai phiên bản quan trọng tùy theo ta muốn các đường đi không chung cạnh hay không chung đỉnh trong.

### 2.1. Phiên bản cạnh

**Định lý Menger (phiên bản cạnh).** Với hai đỉnh phân biệt \(s,t\) trong một đồ thị vô hướng hữu hạn, số đường đi \(s-t\) đôi một không chung cạnh lớn nhất bằng số cạnh ít nhất cần xóa để làm \(s,t\) mất liên thông.

Ký hiệu:

\[
\boxed{
\max\{\text{số đường đi }s-t\text{ đôi một không chung cạnh}\}
=
\min\{|C|: C\text{ là lát cắt cạnh }s-t\}.
}
\]

Ở đây, các đường đi có thể đi qua cùng một đỉnh trung gian, miễn là chúng không dùng chung cạnh.

Phiên bản này phù hợp khi mỗi liên kết là một thành phần có thể hỏng độc lập. Nếu cần ít nhất \(k\) tuyến không chung cạnh giữa \(s\) và \(t\), thì phải xóa ít nhất \(k\) cạnh mới có thể phá vỡ kết nối giữa hai đỉnh đó.

### 2.2. Phiên bản đỉnh

**Định lý Menger (phiên bản đỉnh).** Với hai đỉnh không kề nhau \(s,t\) trong một đồ thị vô hướng hữu hạn, số đường đi \(s-t\) đôi một không chung đỉnh trong lớn nhất bằng số đỉnh trung gian ít nhất cần xóa để làm \(s,t\) mất liên thông.

Ký hiệu:

\[
\boxed{
\max\{\text{số đường đi }s-t\text{ đôi một không chung đỉnh trong}\}
=
\min\{|S|: S\subseteq V\setminus\{s,t\},\
G-S\text{ không còn đường }s-t\}.
}
\]

Điều kiện \(s,t\) không kề nhau giúp tồn tại một tập phân cách chỉ gồm các đỉnh trung gian. Nếu có cạnh trực tiếp \(st\), xóa các đỉnh khác \(s,t\) không thể phá vỡ kết nối qua cạnh đó; vì vậy phát biểu dạng này cần được giới hạn như trên.

Phiên bản đỉnh phù hợp khi các nút trung gian là thành phần có thể hỏng. Nó đo số tuyến có thể duy trì ngay cả khi một số nút trung gian bị loại bỏ.

## 3. Hiểu quan hệ giữa đường đi và lát cắt

Hai phía của định lý trả lời hai câu hỏi đối ngẫu:

- **Phía đường đi:** ta có thể tìm được bao nhiêu tuyến độc lập nối \(s\) với \(t\)?
- **Phía lát cắt:** cần loại bỏ ít nhất bao nhiêu thành phần để không còn tuyến nào nối \(s\) với \(t\)?

Vì một lát cắt phải chặn mọi đường đi, số tuyến không chung thành phần không thể lớn hơn kích thước lát cắt. Định lý Menger cho biết giới hạn này luôn đạt được: một họ có số đường đi lớn nhất có số phần tử bằng một lát cắt có số cạnh hoặc số đỉnh nhỏ nhất.

Cần phân biệt “tối đại/tối tiểu” theo quan hệ bao hàm với “lớn nhất/nhỏ nhất” theo số lượng. Một tập đường đi **tối đại theo bao hàm** nếu không thể thêm đường đi độc lập nào nữa, nhưng tập đó chưa chắc có số đường đi lớn nhất. Tương tự, một lát cắt **tối tiểu theo bao hàm** nếu không thể bỏ bớt thành phần nào mà vẫn là lát cắt, nhưng nó chưa chắc có kích thước nhỏ nhất.

Định lý Menger khẳng định số đường đi lớn nhất bằng kích thước lát cắt nhỏ nhất. Định lý không nói mọi họ đường đi tối đại theo bao hàm hay mọi lát cắt tối tiểu theo bao hàm đều có cùng kích thước.

## 4. Ví dụ 1: ba tuyến độc lập

Xét mạng gồm các đỉnh \(s,t,a,b,c\) và sáu cạnh:

\[
\{sa,at,sb,bt,sc,ct\}.
\]

Mạng có ba đường đi:

\[
s-a-t,\qquad s-b-t,\qquad s-c-t.
\]

Ba đường đi này đôi một không chung cạnh và cũng không chung đỉnh trong. Muốn phá vỡ mọi kết nối từ \(s\) đến \(t\), ta có thể xóa ba cạnh \(sa,sb,sc\). Không thể chỉ xóa một hoặc hai cạnh vì vẫn còn ít nhất một nhánh nguyên vẹn.

Tương tự, phải xóa cả ba đỉnh trung gian \(a,b,c\) mới loại bỏ được mọi đường đi \(s-t\). Do đó:

- Số đường đi không chung cạnh lớn nhất là 3; lát cắt cạnh nhỏ nhất có 3 cạnh.
- Số đường đi không chung đỉnh trong lớn nhất là 3; tập phân cách đỉnh nhỏ nhất có 3 đỉnh.

Hai phiên bản Menger đều được thể hiện trong ví dụ này.

## 5. Ví dụ 2: không chung cạnh khác với không chung đỉnh

Xét đồ thị có các đỉnh

\[
\{s,x,z,a,y,w,t\}
\]

và các cạnh tạo thành hai đường đi:

\[
s-x-a-y-t,\qquad s-z-a-w-t.
\]

Hai đường đi không dùng chung cạnh, nhưng cùng đi qua đỉnh \(a\). Vì vậy:

- Có thể tìm được 2 đường đi không chung cạnh.
- Không thể tìm được 2 đường đi không chung đỉnh trong, vì mọi đường đi từ \(s\) đến \(t\) đều phải đi qua \(a\).

Lát cắt cạnh nhỏ nhất có 2 cạnh, chẳng hạn xóa \(sx\) và \(sz\). Tập phân cách đỉnh nhỏ nhất chỉ có một đỉnh là \(\{a\}\).

Do đó, hai giá trị khác nhau:

\[
\lambda(s,t)=2,\qquad \kappa(s,t)=1,
\]

trong đó \(\lambda(s,t)\) là liên thông cạnh cục bộ và \(\kappa(s,t)\) là liên thông đỉnh cục bộ.

Ví dụ này cho thấy một mạng có thể chịu được việc mất một liên kết nhưng vẫn dễ bị gián đoạn nếu một nút trung gian quan trọng bị hỏng.

## 6. Chứng minh ý tưởng bằng định lý luồng cực đại – lát cắt cực tiểu

Định lý Menger có thể được suy ra từ định lý max-flow min-cut. Ý tưởng là chuyển bài toán đường đi thành bài toán luồng trong mạng có dung lượng nguyên.

### 6.1. Phiên bản cạnh

Với mỗi cạnh vô hướng, ta tạo hai cung có hướng ngược chiều nhau, mỗi cung có dung lượng 1. Chọn \(s\) làm nguồn và \(t\) làm đích.

Theo định lý max-flow min-cut, giá trị luồng cực đại bằng dung lượng lát cắt nhỏ nhất. Do các dung lượng đều là số nguyên, tồn tại một luồng cực đại nguyên. Luồng nguyên có thể được phân rã thành các đường đi \(s-t\) đơn vị cùng một số chu trình; loại các chu trình không làm thay đổi giá trị luồng.

Nếu luồng dùng hai cung ngược chiều trên cùng một cạnh vô hướng, ta triệt tiêu phần luồng đối nghịch. Sau khi chuẩn hóa, mỗi cạnh được dùng nhiều nhất một lần. Ta thu được các đường đi không chung cạnh.

Một lát cắt của mạng luồng tương ứng với tập cạnh của đồ thị đi từ phía chứa \(s\) sang phía chứa \(t\). Vì mỗi cạnh có dung lượng 1, dung lượng lát cắt chính là số cạnh bị cắt. Do đó, luồng cực đại bằng lát cắt cạnh nhỏ nhất, chính là phát biểu Menger phiên bản cạnh.

### 6.2. Phiên bản đỉnh

Để giới hạn việc dùng một đỉnh trung gian, ta **tách mỗi đỉnh** \(v\ne s,t\) thành hai đỉnh \(v_{\mathrm{in}}\) và \(v_{\mathrm{out}}\), nối bởi một cung

\[
v_{\mathrm{in}}\to v_{\mathrm{out}}
\]

có dung lượng 1.

Mỗi cạnh ban đầu được thay bằng các cung nối phần ra của đầu này với phần vào của đầu kia theo cả hai hướng. Chọn dung lượng của các cung biểu diễn cạnh đủ lớn, chẳng hạn \(M>|V|\). Hai đầu mút \(s,t\) không bị tách. Vì \(s,t\) không kề nhau, việc xóa tất cả đỉnh trung gian luôn tạo được một tập phân cách có kích thước nhỏ hơn \(M\).

Trong mạng mới, mọi đường đi đơn vị từ \(s\) đến \(t\) phải đi qua cung tách của từng đỉnh trung gian mà nó sử dụng. Dung lượng 1 của cung này bảo đảm mỗi đỉnh trung gian chỉ được dùng bởi tối đa một đường đi trong một luồng nguyên. Vì vậy, luồng nguyên cực đại tương ứng với các đường đi không chung đỉnh trong.

Ở phía lát cắt, một lát cắt cực tiểu không cần cắt cung biểu diễn cạnh có dung lượng \(M\), vì đã có lát cắt hữu hạn nhỏ hơn \(M\) bằng cách tách tất cả đỉnh trung gian. Do đó, lát cắt cực tiểu chỉ gồm các cung \(v_{\mathrm{in}}\to v_{\mathrm{out}}\) dung lượng 1. Các cung này tương ứng với một tập đỉnh trung gian mà khi xóa sẽ ngắt mọi đường đi \(s-t\).

Áp dụng max-flow min-cut, số đường đi không chung đỉnh trong lớn nhất bằng số đỉnh phân cách ít nhất. Đây là phiên bản đỉnh của định lý Menger.

## 7. Liên thông cục bộ và độ bền của mạng

Hai đại lượng cục bộ thường dùng là:

- \(\lambda(s,t)\): số đường đi \(s-t\) không chung cạnh lớn nhất, cũng là kích thước lát cắt cạnh nhỏ nhất.
- \(\kappa(s,t)\): số đường đi \(s-t\) không chung đỉnh trong lớn nhất, cũng là kích thước tập phân cách đỉnh nhỏ nhất khi \(s,t\) không kề nhau.

Đối với một mạng, hai đại lượng này diễn tả hai dạng dự phòng khác nhau. \(\lambda(s,t)\) đo khả năng duy trì kết nối khi các liên kết bị loại bỏ; \(\kappa(s,t)\) đo khả năng duy trì kết nối khi các nút trung gian bị loại bỏ.

Ví dụ, nếu \(\lambda(s,t)=4\), ta cần ít nhất bốn cạnh để phá vỡ mọi kết nối giữa hai đầu mút. Nếu \(\kappa(s,t)=2\), chỉ cần xóa hai đỉnh trung gian thích hợp là có thể ngắt kết nối. Mạng có nhiều đường đi theo cạnh vẫn có thể phụ thuộc vào một vài nút chung.

Trong đồ thị liên thông có ít nhất ba đỉnh, liên thông cạnh toàn cục được xác định bằng giá trị nhỏ nhất của \(\lambda(s,t)\) trên các cặp đỉnh phân biệt. Với đồ thị không đầy đủ, liên thông đỉnh toàn cục tương ứng với giá trị nhỏ nhất của \(\kappa(s,t)\) trên các cặp đỉnh không kề nhau; với đồ thị đầy đủ \(K_n\), giá trị này được quy ước là \(n-1\). Các phiên bản toàn cục của định lý Menger diễn đạt rằng mức liên thông tối thiểu của mạng bằng số tuyến độc lập tối thiểu cần có giữa các cặp đỉnh theo tiêu chí cạnh hoặc đỉnh.

## 8. Quy trình áp dụng định lý Menger

Khi giải một bài toán đường đi và lát cắt, hãy thực hiện theo trình tự:

1. Xác định hai đầu mút \(s,t\) cần kết nối.
2. Xác định yêu cầu độc lập là không chung cạnh hay không chung đỉnh trong.
3. Nếu xét phiên bản đỉnh, kiểm tra \(s,t\) không kề nhau hoặc xử lý riêng trường hợp có cạnh trực tiếp.
4. Tìm một họ đường đi độc lập để có cận dưới cho số đường đi.
5. Tìm một lát cắt cạnh hoặc tập phân cách đỉnh để có cận trên.
6. Nếu hai giá trị bằng nhau, định lý Menger xác nhận cả hai đều tối ưu.
7. Nếu dùng thuật toán, có thể chuyển sang bài toán luồng cực đại với dung lượng phù hợp.

Một cách chứng minh ngắn gọn thường gồm hai phần: chỉ ra \(k\) đường đi độc lập, sau đó chỉ ra một lát cắt có đúng \(k\) thành phần. Hai phần này kết hợp với định lý Menger chứng minh giá trị tối ưu bằng \(k\).

## 9. Bài tập tự kiểm tra

**Bài 1.** Phát biểu sự khác nhau giữa hai phiên bản cạnh và đỉnh của định lý Menger. Vì sao hai đường đi có thể không chung cạnh nhưng vẫn chung đỉnh trong?

**Bài 2.** Một mạng có ba đường đi \(s-a-t\), \(s-b-t\), \(s-c-t\), không có cạnh nào khác. Tính số đường đi không chung cạnh lớn nhất và số đỉnh phân cách nhỏ nhất.

**Bài 3.** Xét mạng gồm hai đường đi \(s-x-a-y-t\) và \(s-z-a-w-t\), không có cạnh khác. Tìm \(\lambda(s,t)\) và \(\kappa(s,t)\).

**Bài 4.** Giải thích vai trò của cung dung lượng 1 từ \(v_{\mathrm{in}}\) đến \(v_{\mathrm{out}}\) trong phép biến đổi tách đỉnh.

**Bài 5.** Một đồ thị có 4 đường đi \(s-t\) đôi một không chung cạnh. Có thể kết luận rằng cần ít nhất 4 đỉnh trung gian để ngắt kết nối \(s,t\) không? Giải thích.

**Đáp án kiểm tra:**

- Bài 1: Phiên bản cạnh so sánh số đường đi không chung cạnh với lát cắt cạnh nhỏ nhất. Phiên bản đỉnh so sánh số đường đi không chung đỉnh trong với tập phân cách đỉnh nhỏ nhất. Các đường đi có thể dùng các cạnh khác nhau nhưng gặp nhau tại một nút trung gian.
- Bài 2: Có 3 đường đi không chung cạnh; xóa ba cạnh nối từ \(s\) đến \(a,b,c\) là một lát cắt nhỏ nhất. Tập phân cách đỉnh nhỏ nhất là \(\{a,b,c\}\), có kích thước 3.
- Bài 3: \(\lambda(s,t)=2\), vì hai đường đi không chung cạnh và cần ít nhất hai cạnh để ngắt các nhánh từ \(s\). \(\kappa(s,t)=1\), vì mọi đường đi đều qua \(a\).
- Bài 4: Cung tách đỉnh có dung lượng 1 giới hạn mỗi đơn vị luồng đi qua đỉnh trung gian đó tối đa một lần, từ đó bảo đảm các đường đi thu được không chung đỉnh trong.
- Bài 5: Không. Định lý Menger phiên bản cạnh chỉ cho biết lát cắt cạnh nhỏ nhất có ít nhất 4 cạnh. Các đường đi vẫn có thể cùng đi qua một đỉnh trung gian; muốn kết luận về số đỉnh phân cách cần áp dụng phiên bản đỉnh và kiểm tra điều kiện của nó.

Định lý Menger cung cấp cầu nối chính xác giữa dự phòng đường đi và khả năng bị ngắt kết nối. Việc xác định đúng đơn vị độc lập — cạnh hay đỉnh — giúp mô hình hóa đúng độ bền của mạng và chuyển bài toán sang lát cắt hoặc luồng cực đại để giải.
