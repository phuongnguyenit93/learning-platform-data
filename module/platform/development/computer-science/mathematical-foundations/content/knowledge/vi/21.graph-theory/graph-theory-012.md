# Đồ thị phẳng và công thức Euler

## 1. Đồ thị phẳng và cách vẽ trên mặt phẳng

Một đồ thị \(G=(V,E)\) được gọi là **đồ thị phẳng** nếu có thể vẽ các đỉnh thành những điểm trên mặt phẳng và các cạnh thành những đường cong nối hai đầu mút sao cho hai cạnh không gặp nhau tại điểm bên trong của chúng. Các cạnh chỉ được phép gặp nhau tại đỉnh chung.

Một cách vẽ thỏa mãn điều kiện này được gọi là **biểu diễn phẳng** hay **embedding phẳng** của đồ thị. Khi đã chọn một biểu diễn phẳng cụ thể, ta gọi đồ thị cùng cách biểu diễn đó là **đồ thị phẳng đã nhúng** (plane graph).

Cần phân biệt hai khái niệm:

- Đồ thị phẳng là một đồ thị có ít nhất một cách vẽ không có giao cắt.
- Đồ thị phẳng đã nhúng là một cách vẽ cụ thể của đồ thị ấy. Cùng một đồ thị có thể có nhiều biểu diễn phẳng khác nhau.

Ví dụ, vẽ một hình vuông cùng cả hai đường chéo khiến hai đường chéo cắt nhau tại một điểm không phải đỉnh; cách vẽ đó không phải biểu diễn phẳng của đồ thị tương ứng. Tuy nhiên, giao cắt trong một cách vẽ chưa đủ để kết luận đồ thị không phẳng. Đồ thị $K_4$ gồm bốn đỉnh và sáu cạnh có thể được vẽ phẳng bằng cách đặt ba đỉnh thành một tam giác, đặt đỉnh thứ tư bên trong và nối nó với cả ba đỉnh ngoài. Điều quan trọng là cách vẽ mới phải bảo toàn tất cả các đỉnh và quan hệ kề.

## 2. Miền mặt và bậc của mặt

Trong một biểu diễn phẳng, các cạnh chia mặt phẳng thành những miền liên thông. Mỗi miền như vậy được gọi là một **mặt** (face). Miền không bị chặn ở phía ngoài được gọi là **mặt ngoài**. Các miền còn lại là những mặt trong.

Ký hiệu:

- \(V\): số đỉnh.
- \(E\): số cạnh.
- \(F\): số mặt, bao gồm cả mặt ngoài.

Ví dụ, khi vẽ một chu trình gồm \(n\ge3\) đỉnh thành một đa giác đơn:

- Có \(n\) đỉnh.
- Có \(n\) cạnh.
- Có 2 mặt: miền bên trong đa giác và mặt ngoài.

Vì thế \(V-E+F=n-n+2=2\).

**Bậc của một mặt** là độ dài của đường biên mặt, tính theo số lần các cạnh xuất hiện trong đường đi biên. Nếu một cạnh là cầu (bridge), cạnh đó có thể xuất hiện hai lần trên cùng một đường biên mặt, một lần theo mỗi chiều. Do đó, khi cộng bậc của tất cả các mặt, mỗi cạnh luôn được tính đúng hai lần:

\[
\boxed{\sum_{f\in F}\deg(f)=2E}.
\]

Công thức này đúng cả khi đồ thị có cầu. Ta phải đếm theo số lần cạnh xuất hiện trên biên, không chỉ đếm số cạnh phân biệt nằm cạnh mặt đó.

## 3. Công thức Euler cho đồ thị phẳng liên thông

**Định lý Euler.** Với một đồ thị phẳng liên thông được biểu diễn trên mặt phẳng, số đỉnh \(V\), số cạnh \(E\) và số mặt \(F\) thỏa mãn

\[
\boxed{V-E+F=2}.
\]

Công thức này không phụ thuộc vào cách vẽ phẳng cụ thể của đồ thị.

### 3.1. Chứng minh bằng cây khung

Ta chứng minh bằng cách bắt đầu từ một cây khung của đồ thị.

Một cây có \(V\) đỉnh luôn có đúng \(V-1\) cạnh. Khi biểu diễn một cây trên mặt phẳng, phần bù của cây chỉ có một mặt, tức \(F=1\). Vì vậy,

\[
V-(V-1)+1=2.
\]

Bây giờ xét đồ thị phẳng liên thông ban đầu. Lấy một cây khung \(T\) của nó và lần lượt thêm lại các cạnh chưa có trong \(T\), theo đúng vị trí của chúng trong biểu diễn phẳng.

Mỗi cạnh được thêm có hai đầu mút đã nối với nhau bằng một đường đi trong phần đồ thị hiện tại. Cạnh mới cùng đường đi đó tạo thành một chu trình. Vì biểu diễn không có giao cắt, cạnh mới chia một mặt đang có thành hai mặt. Do đó, mỗi lần thêm cạnh:

- \(V\) không đổi.
- \(E\) tăng 1.
- \(F\) tăng 1.

Vì thế đại lượng \(V-E+F\) không thay đổi. Từ giá trị 2 của cây khung, ta suy ra giá trị của đồ thị ban đầu cũng bằng 2.

### 3.2. Kiểm tra bằng một số ví dụ

| Đồ thị | \(V\) | \(E\) | \(F\) | \(V-E+F\) |
|---|---:|---:|---:|---:|
| Cây có 5 đỉnh | 5 | 4 | 1 | 2 |
| Tam giác | 3 | 3 | 2 | 2 |
| Hình vuông có một đường chéo | 4 | 5 | 3 | 2 |
| Đồ thị đầy đủ \(K_4\) vẽ phẳng | 4 | 6 | 4 | 2 |

Với hình vuông có một đường chéo, đường chéo chia phần bên trong thành hai tam giác. Cùng với mặt ngoài, ta có ba mặt.

Với \(K_4\), có thể đặt ba đỉnh thành một tam giác và đỉnh còn lại bên trong, nối đỉnh trong với cả ba đỉnh ngoài. Cách vẽ này có 4 mặt tam giác, nên \(4-6+4=2\).

## 4. Hệ quả: giới hạn số cạnh của đồ thị phẳng đơn

Một đồ thị được gọi là **đơn** nếu không có khuyên (cạnh nối một đỉnh với chính nó) và không có cạnh song song nối cùng một cặp đỉnh.

Xét một đồ thị phẳng đơn, liên thông, có \(V\ge3\). Vì đồ thị đơn không có khuyên hay cạnh song song, đường biên của mỗi mặt có độ dài ít nhất 3. Kết hợp với tổng bậc các mặt:

\[
3F\le \sum_{f\in F}\deg(f)=2E.
\]

Từ công thức Euler:

\[
F=2-V+E.
\]

Thay vào bất đẳng thức:

\[
\begin{aligned}
3(2-V+E)&\le2E,\\
6-3V+3E&\le2E,\\
E&\le3V-6.
\end{aligned}
\]

Ta thu được **bất đẳng thức Euler cho số cạnh**:

\[
\boxed{E\le3V-6\qquad(V\ge3)}.
\]

Đây là điều kiện cần để một đồ thị đơn có ít nhất 3 đỉnh là phẳng. Nếu một đồ thị đơn có \(E>3V-6\), nó chắc chắn không phẳng.

Lưu ý: điều kiện này không phải điều kiện đủ. Một đồ thị có số cạnh nhỏ hơn giới hạn vẫn có thể không phẳng; ta cần thêm lập luận hoặc định lý khác để kết luận.

### 4.1. Ví dụ: đồ thị đầy đủ \(K_5\)

Đồ thị đầy đủ \(K_5\) có 5 đỉnh và mọi cặp đỉnh đều được nối bởi một cạnh. Vì vậy,

\[
V=5,\qquad E=\binom52=10.
\]

Nếu \(K_5\) phẳng, bất đẳng thức trên yêu cầu

\[
E\le3\cdot5-6=9.
\]

Nhưng \(10>9\), mâu thuẫn. Do đó \(K_5\) không phẳng.

## 5. Đồ thị phẳng hai phía và giới hạn chặt hơn

Đồ thị hai phía (bipartite graph) là đồ thị mà tập đỉnh có thể chia thành hai phần \(A\) và \(B\), sao cho mọi cạnh đều nối một đỉnh thuộc \(A\) với một đỉnh thuộc \(B\). Vì vậy, đồ thị hai phía không chứa chu trình lẻ.

Xét đồ thị phẳng đơn, liên thông, hai phía với \(V\ge3\). Mỗi đường đi biên mặt là một đường đi đóng. Trong đồ thị hai phía, mọi chu trình đều có độ dài chẵn; khi đường biên đi qua cầu, cạnh cầu được tính hai lần. Vì vậy, bậc của mỗi mặt ít nhất là 4. Ta có

\[
4F\le\sum_{f\in F}\deg(f)=2E.
\]

Kết hợp với \(F=2-V+E\):

\[
\begin{aligned}
4(2-V+E)&\le2E,\\
8-4V+4E&\le2E,\\
E&\le2V-4.
\end{aligned}
\]

Do đó, với đồ thị phẳng đơn, liên thông, hai phía có ít nhất 3 đỉnh:

\[
\boxed{E\le2V-4}.
\]

Giới hạn này chặt hơn giới hạn \(3V-6\), vì đồ thị hai phía không thể có mặt tam giác.

### 5.1. Ví dụ: đồ thị hai phía đầy đủ \(K_{3,3}\)

Đồ thị \(K_{3,3}\) có hai tập đỉnh, mỗi tập gồm 3 đỉnh; mọi đỉnh ở tập thứ nhất nối với mọi đỉnh ở tập thứ hai. Do đó,

\[
V=3+3=6,\qquad E=3\cdot3=9.
\]

Nếu \(K_{3,3}\) phẳng, bất đẳng thức dành cho đồ thị hai phía yêu cầu

\[
E\le2\cdot6-4=8.
\]

Nhưng \(9>8\), nên \(K_{3,3}\) không phẳng.

Hai ví dụ \(K_5\) và \(K_{3,3}\) là những đồ thị không phẳng cơ bản. Chúng thường xuất hiện khi phân tích mạng kết nối, bố trí mạch và các bài toán vẽ đồ thị.

## 6. Cách sử dụng công thức Euler để kiểm tra tính phẳng

Khi được hỏi một đồ thị có phẳng hay không, có thể bắt đầu bằng các bước sau:

1. Đếm số đỉnh \(V\) và số cạnh \(E\).
2. Kiểm tra đồ thị có đơn hay không, có liên thông hay không.
3. Nếu đồ thị đơn, liên thông và \(V\ge3\), kiểm tra \(E\le3V-6\).
4. Nếu đồ thị còn là hai phía, kiểm tra giới hạn mạnh hơn \(E\le2V-4\).
5. Nếu vi phạm một trong các giới hạn cần thiết, kết luận đồ thị không phẳng.
6. Nếu thỏa mãn các giới hạn, chưa thể kết luận phẳng. Cần tìm một biểu diễn không giao cắt hoặc sử dụng một tiêu chuẩn phẳng thích hợp.

Một phép tính Euler cũng có thể giúp suy ra số mặt. Với đồ thị phẳng liên thông đã biết \(V\) và \(E\),

\[
\boxed{F=2-V+E}.
\]

Ví dụ, một đồ thị phẳng liên thông có 8 đỉnh và 12 cạnh phải có

\[
F=2-8+12=6
\]

mặt trong bất kỳ biểu diễn phẳng nào của nó.

## 7. Một số lưu ý khi áp dụng

**Công thức Euler áp dụng cho biểu diễn phẳng của đồ thị liên thông.** Nếu đồ thị có nhiều thành phần liên thông, công thức cần điều chỉnh. Với đồ thị phẳng không rỗng có \(c\) thành phần liên thông, ta có

\[
V-E+F=1+c.
\]

Khi \(c=1\), công thức trở về dạng \(V-E+F=2\).

**Các giới hạn số cạnh yêu cầu giả thiết đơn.** Nếu có khuyên hoặc cạnh song song, lập luận rằng mỗi mặt có biên độ dài ít nhất 3 không còn đúng theo cùng cách. Không được áp dụng \(E\le3V-6\) một cách máy móc cho đa đồ thị.

**Cần kiểm tra số đỉnh nhỏ.** Bất đẳng thức \(E\le3V-6\) được phát biểu ở đây cho \(V\ge3\). Các đồ thị có một hoặc hai đỉnh phải xét trực tiếp.

**Euler cho điều kiện cần, không phải điều kiện đủ.** Một đồ thị thỏa mãn giới hạn số cạnh vẫn có thể không phẳng. Chẳng hạn, chỉ đếm \(V\) và \(E\) không đủ để chứng minh mọi cấu trúc kết nối đều có thể vẽ trên mặt phẳng.

## 8. Bài tập tự kiểm tra

**Bài 1.** Một đồ thị phẳng liên thông có 9 đỉnh và 14 cạnh. Hỏi đồ thị có bao nhiêu mặt?

**Bài 2.** Chứng minh \(K_5\) không phẳng bằng bất đẳng thức Euler về số cạnh.

**Bài 3.** Một đồ thị hai phía đơn, liên thông có 7 đỉnh và 11 cạnh. Đồ thị đó có thể phẳng không? Giải thích.

**Bài 4.** Vì sao khi cộng bậc của tất cả các mặt, mỗi cạnh được tính hai lần, kể cả khi cạnh đó là cầu?

**Bài 5.** Một đồ thị phẳng không rỗng có 3 thành phần liên thông, 10 đỉnh và 8 cạnh. Tính số mặt.

**Đáp án kiểm tra:**

- Bài 1: \(F=2-9+14=7\).
- Bài 2: \(K_5\) có \(V=5\), \(E=10\), trong khi đồ thị phẳng đơn phải có \(E\le3\cdot5-6=9\). Mâu thuẫn, nên \(K_5\) không phẳng.
- Bài 3: Không thể phẳng. Giới hạn cho đồ thị phẳng đơn hai phía là \(E\le2V-4=10\), nhưng \(E=11\).
- Bài 4: Mỗi cạnh có hai phía. Khi đi dọc theo biên các mặt, cạnh được ghi nhận theo hai phía đó; nếu hai phía thuộc cùng một mặt (như cạnh cầu), cạnh xuất hiện hai lần trên đường biên của mặt ấy.
- Bài 5: Dùng \(V-E+F=1+c\), suy ra \(F=1+3-10+8=2\).

Công thức Euler liên kết cấu trúc đỉnh, cạnh và miền mặt trong một biểu diễn phẳng. Từ đẳng thức này, ta suy ra các giới hạn số cạnh để nhận diện nhanh nhiều đồ thị không phẳng, đồng thời hiểu được vì sao cấu trúc hai phía chịu một giới hạn chặt hơn.
