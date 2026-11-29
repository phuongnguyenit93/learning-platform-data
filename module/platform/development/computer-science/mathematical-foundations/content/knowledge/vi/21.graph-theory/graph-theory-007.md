# Đường đi, hành trình, vết đi và chu trình

Một dãy di chuyển qua các cạnh của đồ thị có thể quay lại đỉnh cũ, dùng lại cạnh cũ hoặc trở về điểm xuất phát. Những giới hạn khác nhau tạo ra các khái niệm khác nhau: **hành trình**, **vết đi**, **đường đi** và **chu trình**.

Trong chương **Lý thuyết đồ thị**, phân biệt các khái niệm này giúp phát biểu đúng một bài toán, xây dựng điều kiện kiểm tra và chứng minh tính đúng đắn của thuật toán. Chẳng hạn, một tuyến cho phép quay lại đỉnh không phải cùng loại đối tượng với một tuyến cấm đi lại cạnh.

## 1. Quy ước thuật ngữ và mô hình

Thuật ngữ tiếng Việt có thể được dùng khác nhau giữa các tài liệu. Bài này sử dụng nhất quán bảng sau:

| Thuật ngữ | Tiếng Anh | Điều kiện chính |
|---|---|---|
| Hành trình | Walk | Được lặp đỉnh và lặp cạnh |
| Vết đi | Trail | Không lặp cạnh |
| Đường đi | Path | Không lặp đỉnh |
| Hành trình đóng | Closed walk | Đỉnh đầu bằng đỉnh cuối |
| Vết đi đóng | Closed trail, circuit | Không lặp cạnh, đỉnh đầu bằng đỉnh cuối |
| Chu trình | Cycle | Khép kín và không lặp đỉnh, trừ lần trở lại đỉnh đầu ở cuối |

Đồ thị chính trong bài là hữu hạn, đơn, vô hướng: không có khuyên và không có cạnh song song. Với mô hình này, một chu trình có ít nhất 3 cạnh.

Khi đọc tài liệu khác hoặc một đề bài, hãy kiểm tra định nghĩa của tác giả, đặc biệt với các từ “đường đi đơn”, “chu trình” và “circuit”. Một tên gọi không thay thế được điều kiện về lặp đỉnh và lặp cạnh.

## 2. Độ dài và cách viết một hành trình

Cho đồ thị \(G=(V,E)\). Một hành trình có dạng:

\[
W=(v_0,e_1,v_1,e_2,v_2,\ldots,e_\ell,v_\ell),
\]

trong đó cạnh \(e_i\) nối \(v_{i-1}\) với \(v_i\).

Trong đồ thị đơn, dãy đỉnh đã xác định các cạnh giữa những đỉnh liên tiếp, nên thường viết gọn:

\[
W=(v_0,v_1,\ldots,v_\ell).
\]

Điều kiện hợp lệ là:

\[
\{v_{i-1},v_i\}\in E\quad\text{với mọi }1\le i\le\ell.
\]

**Độ dài** của hành trình là số lần đi qua cạnh:

\[
|W|=\ell.
\]

Dãy có \(\ell+1\) vị trí đỉnh nhưng chỉ có \(\ell\) bước. Các vị trí có thể chứa cùng một đỉnh nhiều lần.

Ví dụ, dãy \((A,B,C)\) có độ dài 2, không phải 3, nếu AB và BC đều là cạnh.

### 2.1. Hành trình độ dài 0

Dãy chỉ gồm một đỉnh \((v)\) là hành trình độ dài 0 từ v đến chính v. Theo quy ước của bài, nó cũng là vết đi và đường đi tầm thường, vì không có cạnh hoặc đỉnh nào bị lặp trong dãy.

Nó không phải một chu trình. Khi nói về chu trình hoặc vết đi đóng không tầm thường, ta yêu cầu độ dài dương và các điều kiện bổ sung tương ứng.

Một danh sách không có đỉnh nào không được dùng làm hành trình ở đây, vì chưa xác định được đỉnh xuất phát.

## 3. Đồ thị ví dụ

Dùng tập đỉnh:

\[
V=\{A,B,C,D,E\},
\]

và tập cạnh:

\[
E=\{AB,BC,CA,AD,DE,EA\}.
\]

```mermaid
graph LR
    A --- B
    B --- C
    C --- A
    A --- D
    D --- E
    E --- A
```

Đồ thị gồm hai tam giác A–B–C–A và A–D–E–A cùng chung đỉnh A. Các ví dụ dưới đây đều sử dụng đồ thị này.

Vì đồ thị vô hướng, cạnh AB và cạnh BA là cùng một cạnh. Đi A đến B rồi B đến A đã dùng lại cạnh AB, dù chiều di chuyển khác nhau.

## 4. Hành trình: được phép lặp

Dãy:

\[
W=(A,B,A,C)
\]

là một hành trình hợp lệ:

- AB là cạnh.
- BA đi qua chính cạnh AB theo chiều ngược lại.
- AC là cạnh.

Hành trình này lặp đỉnh A và lặp cạnh AB. Cả hai đều được phép trong định nghĩa walk.

Trong một bài toán thực tế, hành trình phù hợp khi mô hình cho phép quay lại địa điểm và dùng lại tuyến đường. Tuy nhiên, các giới hạn về chi phí, thời gian hoặc số lần sử dụng có thể tạo thêm ràng buộc ngoài định nghĩa cơ bản.

Điều kiện “là hành trình” chỉ kiểm tra các bước có tồn tại trong đồ thị, không tự bảo đảm chúng đáp ứng mọi yêu cầu của một bài toán ứng dụng.

## 5. Vết đi: không được dùng lại cạnh

Một vết đi là hành trình trong đó:

\[
e_i\ne e_j\quad\text{nếu }i\ne j.
\]

Đỉnh vẫn được phép lặp.

Ví dụ:

\[
T=(B,C,A,D,E,A)
\]

đi qua các cạnh:

\[
BC,CA,AD,DE,EA.
\]

Năm cạnh đều khác nhau, nên T là một vết đi. Đỉnh A xuất hiện hai lần, nên T không phải đường đi theo định nghĩa không lặp đỉnh.

Ngược lại, hành trình \((A,B,A,C)\) không phải vết đi vì cạnh AB bị dùng hai lần.

### 5.1. Kiểm tra cạnh trong đồ thị vô hướng

Khi lưu cạnh đã dùng, cần chuẩn hóa hai đầu mút, chẳng hạn với chỉ số đỉnh:

\[
\operatorname{key}(u,v)=(\min(u,v),\max(u,v)).
\]

Như vậy, hai bước \(u\to v\) và \(v\to u\) có cùng khóa cạnh.

Nếu chỉ lưu cặp có thứ tự trong một đồ thị vô hướng, chương trình có thể nhầm rằng đi và quay lại là hai cạnh khác nhau.

## 6. Đường đi: không lặp đỉnh

Một đường đi là hành trình trong đó:

\[
v_i\ne v_j\quad\text{với mọi }i\ne j.
\]

Ví dụ:

\[
P=(B,C,A,D,E)
\]

là một đường đi dài 4: năm đỉnh B, C, A, D, E đều khác nhau.

Trong đồ thị có n đỉnh, mọi đường đi có độ dài tối đa:

\[
n-1.
\]

Lý do là một đường đi dài \(\ell\) cần \(\ell+1\) đỉnh khác nhau.

### 6.1. Quan hệ giữa ba khái niệm

Trong mô hình đang xét:

\[
\boxed{\text{Đường đi}\Longrightarrow\text{Vết đi}\Longrightarrow\text{Hành trình}.}
\]

Nếu không lặp đỉnh thì không thể dùng lại một cạnh, nên mọi đường đi là vết đi. Mọi vết đi vốn đã là hành trình.

Chiều đảo đều sai:

- \((A,B,A,C)\) là hành trình nhưng không là vết đi.
- \((B,C,A,D,E,A)\) là vết đi nhưng không là đường đi.

Phải nêu rõ đang cấm lặp đối tượng nào: đỉnh và cạnh là hai mức thông tin khác nhau.

## 7. Hành trình đóng, vết đi đóng và chu trình

### 7.1. Hành trình đóng

Một hành trình là đóng nếu:

\[
v_0=v_\ell.
\]

Dãy:

\[
(A,B,A)
\]

là một hành trình đóng dài 2. Nó không phải vết đi vì đã dùng cạnh AB hai lần.

Vì vậy, “trở về điểm xuất phát” chưa đủ để kết luận có chu trình theo định nghĩa của bài.

### 7.2. Vết đi đóng

Dãy:

\[
(A,B,C,A,D,E,A)
\]

là một vết đi đóng dài 6. Các cạnh:

\[
AB,BC,CA,AD,DE,EA
\]

đều được dùng đúng một lần.

Tuy nhiên, đỉnh A xuất hiện ở đầu, ở giữa và ở cuối. Do đó toàn bộ vết đi đóng này không phải một chu trình đơn. Nó gồm hai chu trình cùng chung đỉnh A.

### 7.3. Chu trình

Trong đồ thị đơn vô hướng, một chu trình được viết:

\[
(v_0,v_1,\ldots,v_{\ell-1},v_0),
\qquad\ell\ge3,
\]

trong đó:

\[
v_0,v_1,\ldots,v_{\ell-1}
\]

đôi một khác nhau, và mọi cặp liên tiếp cùng cặp cuối–đầu đều là cạnh.

Ví dụ:

\[
(A,B,C,A)
\]

là một chu trình dài 3.

Mọi chu trình là vết đi đóng. Nhưng một vết đi đóng có thể lặp đỉnh ở giữa nên không nhất thiết là chu trình.

Theo định nghĩa đường đi không lặp bất kỳ đỉnh nào của bài, dãy biểu diễn chu trình không phải đường đi vì nó lặp đỉnh đầu ở cuối. Khi tài liệu nói “đường đi đơn khép kín”, cần hiểu đó là quy ước mở rộng cho phép đúng lần lặp khép kín này.

### 7.4. Cùng một chu trình có nhiều cách viết

Trong đồ thị vô hướng:

\[
(A,B,C,A),\quad(B,C,A,B),\quad(A,C,B,A)
\]

mô tả cùng chu trình tam giác nếu ta đang xét cấu trúc chu trình mà không cố định điểm bắt đầu hay chiều đi.

Nếu một bài toán đếm các dãy có điểm bắt đầu hoặc chiều được đánh dấu, cách phân biệt kết quả có thể khác. Phải xác định đối tượng cần đếm trước khi chia để loại các cách viết tương đương.

## 8. Bảng phân loại ví dụ

| Dãy đỉnh | Hành trình | Vết đi | Đường đi | Đóng | Chu trình |
|---|---|---|---|---|---|
| \((A)\) | Có | Có | Có | Có, tầm thường | Không |
| \((A,B,A)\) | Có | Không | Không | Có | Không |
| \((A,B,A,C)\) | Có | Không | Không | Không | Không |
| \((B,C,A,D,E)\) | Có | Có | Có | Không | Không |
| \((B,C,A,D,E,A)\) | Có | Có | Không | Không | Không |
| \((A,B,C,A)\) | Có | Có | Không | Có | Có |
| \((A,B,C,A,D,E,A)\) | Có | Có | Không | Có | Không |

Nếu một dãy chứa một bước không có cạnh tương ứng, nó không phải hành trình hợp lệ và không thuộc các loại hẹp hơn. Không được chỉ kiểm tra tính khác nhau của đỉnh rồi gọi một dãy bất kỳ là đường đi.

## 9. Từ hành trình đến đường đi

### 9.1. Mệnh đề về khả năng đi tới

Nếu có một hành trình từ s đến t thì có một đường đi từ s đến t. Trường hợp \(s=t\), đường đi tầm thường độ dài 0 được chấp nhận.

### 9.2. Chứng minh bằng loại đoạn lặp

Giả sử hành trình:

\[
(v_0,v_1,\ldots,v_\ell)
\]

có \(v_i=v_j\) với \(i<j\). Ta bỏ đoạn từ sau vị trí i đến hết vị trí j. Vì \(v_i=v_j\), nếu còn bước tiếp theo từ \(v_j\) đến \(v_{j+1}\), ta có thể đi trực tiếp từ chính đỉnh \(v_i\) đến \(v_{j+1}\).

Kết quả vẫn là một hành trình cùng điểm đầu và điểm cuối nhưng ngắn hơn. Lặp lại thao tác cho đến khi không còn đỉnh bị lặp. Do độ dài là số nguyên không âm và giảm sau mỗi bước, quá trình kết thúc.

Hành trình cuối cùng là đường đi cần tìm.

Ví dụ:

\[
(B,C,A,D,E,A)
\]

có thể bỏ đoạn A–D–E–A để còn:

\[
(B,C,A).
\]

### 9.3. Hệ quả cho đường ít cạnh nhất

Một hành trình có số cạnh ít nhất từ s đến t không thể chứa một đoạn lặp đỉnh: nếu có, bỏ đoạn đó sẽ tạo hành trình ngắn hơn.

Do đó, với mục tiêu tối thiểu số cạnh, luôn có nghiệm là một đường đi. Đây là cơ sở toán học cho việc chỉ cần tìm một đường đi khi xét khả năng tới được hoặc khoảng cách không trọng số.

Phép loại đoạn lặp giữ nguyên hai đầu, nhưng không giữ nguyên số cạnh hay tổng trọng số. Với trọng số âm, bỏ một đoạn có tổng âm còn có thể làm tổng chi phí tăng. Vì vậy, không được dùng lập luận về số cạnh để kết luận tùy ý về mọi bài toán trọng số.

## 10. Khi nào một hành trình đóng cho biết có chu trình?

### 10.1. Hành trình đóng chưa đủ

Trong đồ thị chỉ có hai đỉnh A, B và một cạnh AB, dãy A–B–A là hành trình đóng không tầm thường. Đồ thị này không có chu trình đơn vô hướng.

Vì thế, phát biểu “có một hành trình đóng dài dương thì có chu trình” là sai trong mô hình vô hướng đang dùng.

### 10.2. Vết đi đóng dài dương chứa một chu trình

Nếu một vết đi đóng không có đỉnh lặp ngoài lần khép kín, nó đã là chu trình.

Nếu còn đỉnh lặp ở giữa, chọn một đoạn đóng có độ dài dương ngắn nhất bên trong vết đi. Đoạn đó không thể có đỉnh lặp ở giữa, vì khi đó ta có thể lấy một đoạn đóng ngắn hơn.

Vì vết đi không lặp cạnh và đồ thị đơn vô hướng không có khuyên, đoạn đóng này không thể dài 1 hoặc 2. Do đó nó có ít nhất 3 cạnh và là một chu trình.

### 10.3. Liên hệ với nguyên lý chuồng bồ câu

Trong đồ thị n đỉnh, một hành trình dài ít nhất n có ít nhất \(n+1\) vị trí đỉnh, nên phải lặp đỉnh.

Nhưng lặp đỉnh không tự bảo đảm có chu trình đơn vô hướng: có thể chỉ đi qua lại một cạnh.

Nếu hành trình còn là vết đi, đoạn giữa hai lần gặp một đỉnh tạo một vết đi đóng dài dương, từ đó suy ra có chu trình. Giả thiết không lặp cạnh chính là phần làm kết luận mạnh hơn.

## 11. Đồ thị có hướng thay đổi điều gì?

Trong đồ thị có hướng, một hành trình phải thỏa:

\[
(v_{i-1},v_i)\in E
\]

ở đúng chiều di chuyển. Có cạnh \(u\to v\) không cho phép tự đi từ v về u.

Các giới hạn về lặp đỉnh và lặp cạnh vẫn được định nghĩa tương tự, nhưng cạnh có thứ tự:

\[
(u,v)\ne(v,u).
\]

Vì vậy, nếu cả hai cạnh đều tồn tại:

\[
u\to v\to u
\]

là một vết đi đóng dùng hai cạnh khác nhau và là một chu trình có hướng dài 2, theo quy ước không có khuyên của bài.

Điều này khác đồ thị vô hướng: u–v–u chỉ dùng lại một cạnh.

Khi kiểm tra cạnh đã dùng trong đồ thị có hướng, phải giữ nguyên cặp có thứ tự \((u,v)\), không chuẩn hóa thành \((\min(u,v),\max(u,v))\).

Một chu trình có hướng thường không thể đi ngược chiều nếu các cạnh ngược không có trong đồ thị. Không được đồng nhất hai chiều như trong một chu trình vô hướng mà chưa kiểm tra mô hình.

## 12. Kiểm tra một dãy đỉnh trong chương trình

Một quy trình rõ ràng gồm các bước:

1. Kiểm tra dãy không rỗng và mọi chỉ số đỉnh hợp lệ.
2. Kiểm tra từng cặp liên tiếp có cạnh đúng quy tắc của đồ thị.
3. Nếu cần vết đi, lưu các cạnh đã dùng và từ chối cạnh lặp.
4. Nếu cần đường đi, lưu các đỉnh đã gặp và từ chối đỉnh lặp.
5. Nếu cần chu trình, kiểm tra khép kín, độ dài tối thiểu và tính duy nhất của các đỉnh trước lần khép kín cuối.

Việc kiểm tra điều kiện hẹp hơn không thay thế bước kiểm tra cạnh tồn tại.

### 12.1. Java: kiểm tra chu trình đơn vô hướng

Mã sau giả định ma trận kề là ma trận vuông, đối xứng và không có khuyên.

```java
public final class CycleCheck {
    public static boolean isCycle(boolean[][] adjacent, int[] route) {
        // Chu trình ít nhất 3 cạnh cần ít nhất 4 vị trí đỉnh.
        if (route.length < 4 || route[0] != route[route.length - 1]) {
            return false;
        }

        int n = adjacent.length;
        boolean[] seen = new boolean[n];

        for (int i = 0; i < route.length - 1; i++) {
            int from = route[i];
            int to = route[i + 1];
            if (from < 0 || from >= n || to < 0 || to >= n) {
                return false;
            }
            if (!adjacent[from][to] || seen[from]) {
                return false;
            }
            seen[from] = true;
        }
        return true;
    }
}
```

Vòng lặp kiểm tra các đỉnh trước vị trí cuối, nên cho phép đúng lần xuất hiện cuối của đỉnh đầu. Nếu đỉnh đầu xuất hiện thêm ở giữa hoặc một đỉnh khác bị lặp, `seen[from]` phát hiện điều đó.

Với n đỉnh và dãy có độ dài hành trình \(\ell\), việc khởi tạo mảng và duyệt dãy dùng \(O(n+\ell)\) thời gian, \(O(n)\) bộ nhớ phụ, ngoài ma trận đầu vào.

Đoạn mã kiểm tra **một dãy được cung cấp**, không tìm mọi chu trình trong đồ thị. Hai nhiệm vụ này có đầu vào và chi phí khác nhau.

### 12.2. Cẩn thận với đa đồ thị

Nếu có nhiều cạnh khác nhau cùng nối hai đỉnh, dãy đỉnh không còn đủ để xác định cạnh đã dùng. Khi kiểm tra vết đi, phải lưu thêm danh tính từng cạnh.

Hai bước có cùng đầu mút có thể dùng hai cạnh song song khác nhau. Ngược lại, dùng hai lần cùng một cạnh vẫn là lặp cạnh. Điều này không xuất hiện trong đồ thị đơn của các ví dụ chính.

## 13. Ý nghĩa trong thuật toán và mô hình ứng dụng

### 13.1. Tìm khả năng đi tới

Với mục tiêu chỉ hỏi có thể từ s đến t hay không, có hành trình tương đương với có đường đi. Thuật toán duyệt có thể đánh dấu các đỉnh đã thăm để tránh mở rộng vô hạn vì đi lặp.

Một mảng đánh dấu trong quá trình duyệt là cách kiểm soát thuật toán. Nó không có nghĩa mọi hành trình hợp lệ trong bài toán đều bị cấm lặp đỉnh.

### 13.2. Dùng mọi cạnh và dùng mọi đỉnh

Hai yêu cầu thường gặp là:

- Đi qua mọi cạnh đúng một lần: gắn với vết đi Euler.
- Đi qua mọi đỉnh đúng một lần: gắn với đường đi Hamilton.

Yêu cầu Euler theo dõi cạnh và có thể quay lại đỉnh. Yêu cầu Hamilton theo dõi đỉnh và không cần dùng mọi cạnh của đồ thị.

Cụm từ “chu trình Euler” trong nhiều tài liệu chỉ một vết đi Euler đóng; nó có thể lặp đỉnh ở giữa, nên không nhất thiết là chu trình đơn theo định nghĩa cycle của bài này. Cần đọc cả định nghĩa của tên gọi chuyên biệt, thay vì suy ra chỉ từ một từ “chu trình”.

### 13.3. Cấm lặp cạnh khác với cấm lặp đỉnh

Nếu một nhiệm vụ yêu cầu kiểm tra mỗi liên kết không quá một lần nhưng cho phép quay lại một trạm, mô hình phù hợp là vết đi.

Nếu yêu cầu mỗi địa điểm chỉ được ghé một lần, cần điều kiện đường đi. Hai điều kiện dẫn đến các không gian nghiệm khác nhau và không thể thay thế cho nhau trong chứng minh.

## 14. Những nhầm lẫn thường gặp

| Nhầm lẫn | Điều cần kiểm tra lại |
|---|---|
| Gọi mọi dãy đỉnh là đường đi | Các cặp liên tiếp phải có cạnh và đỉnh không được lặp theo quy ước của bài |
| Đếm số đỉnh trong dãy làm độ dài | Độ dài không trọng số là số lần đi qua cạnh |
| Coi A–B và B–A là hai cạnh vô hướng | Chúng là cùng một cạnh |
| Coi hành trình đóng nào cũng là chu trình | Hành trình có thể lặp cạnh hoặc lặp đỉnh ở giữa |
| Coi vết đi không được lặp đỉnh | Vết đi chỉ cấm lặp cạnh |
| Coi mọi chu trình có tối thiểu 3 cạnh trong mọi mô hình | Đồ thị có hướng có thể có chu trình 2 cạnh; khuyên tạo thêm trường hợp nếu được cho phép |
| Dùng dãy đỉnh để kiểm tra lặp cạnh trong đa đồ thị | Cần danh tính cạnh khi có cạnh song song |
| Loại đoạn lặp rồi cho rằng tổng trọng số luôn giảm | Điều đó cần giả thiết về trọng số, không chỉ định nghĩa hành trình |

## 15. Bài tập tự luyện có lời giải

### Bài 1. Phân loại vết đi

Trong đồ thị mẫu, phân loại dãy \((B,C,A,D,E,A)\).

**Lời giải:** là hành trình và vết đi vì các cạnh BC, CA, AD, DE, EA đều tồn tại và khác nhau. Nó không là đường đi vì lặp A. Nó không đóng vì đầu là B, cuối là A, nên không là chu trình.

### Bài 2. Hành trình đóng có chu trình không?

Đồ thị có hai đỉnh u, v và một cạnh uv. Dãy \((u,v,u)\) có chứng minh đồ thị chứa chu trình không?

**Lời giải:** không. Đây là hành trình đóng nhưng dùng cạnh uv hai lần. Đồ thị đơn vô hướng này không có chu trình.

### Bài 3. So sánh độ dài tối đa

Trong đồ thị có 8 đỉnh và 12 cạnh, một đường đi và một vết đi có độ dài tối đa bị chặn bởi những giá trị nào?

**Lời giải:** một đường đi dài không quá \(8-1=7\), vì không lặp đỉnh. Một vết đi dài không quá 12, vì không lặp cạnh. Các cận này không có nghĩa đồ thị cụ thể nhất thiết đạt được chúng.

### Bài 4. Kiểm tra hướng

Đồ thị có hướng chỉ có các cạnh \(A\to B\), \(B\to C\), \(C\to A\). Dãy \((A,C,B,A)\) có phải một chu trình có hướng không?

**Lời giải:** không. Ngay bước đầu A đến C đã không có cạnh đúng chiều. Dãy \((A,B,C,A)\) mới là chu trình có hướng theo các cạnh đã cho.

### Bài 5. Vết đi đóng có lặp đỉnh

Dãy \((A,B,C,A,D,E,A)\) trong đồ thị mẫu có lặp cạnh không? Có phải chu trình đơn không?

**Lời giải:** không lặp cạnh, nên là vết đi đóng. Nhưng A xuất hiện ở giữa ngoài lần khép kín cuối, nên toàn bộ dãy không phải chu trình đơn. Nó chứa hai chu trình tam giác.

### Bài 6. Tạo đường đi từ hành trình

Cho hành trình \((s,a,b,a,c,t)\). Có thể loại đoạn nào để tạo hành trình ngắn hơn cùng hai đầu?

**Lời giải:** bỏ đoạn sau lần a đầu đến lần a thứ hai, tức phần đi a–b–a. Còn:

\[
(s,a,c,t).
\]

Bước a đến c hợp lệ vì chính hành trình ban đầu đã có bước đó sau lần a thứ hai. Nếu các đỉnh s, a, c, t khác nhau, kết quả là một đường đi.

## 16. Các ý cần ghi nhớ

- Hành trình cho phép lặp đỉnh và cạnh; vết đi cấm lặp cạnh; đường đi cấm lặp đỉnh.
- Độ dài không trọng số là số bước qua cạnh, không phải số vị trí đỉnh.
- Đóng chỉ có nghĩa đỉnh đầu bằng đỉnh cuối; điều đó chưa đủ để là chu trình đơn.
- Chu trình đơn vô hướng có ít nhất 3 cạnh và chỉ lặp đỉnh đầu ở vị trí cuối.
- Mọi đường đi là vết đi, mọi vết đi là hành trình; các chiều đảo không đúng.
- Có hành trình từ s đến t thì có đường đi từ s đến t sau khi loại các đoạn lặp.
- Hướng cạnh, cạnh song song và quy ước thuật ngữ có thể thay đổi cách kiểm tra; phải xác định chúng trước khi viết thuật toán hoặc chứng minh.