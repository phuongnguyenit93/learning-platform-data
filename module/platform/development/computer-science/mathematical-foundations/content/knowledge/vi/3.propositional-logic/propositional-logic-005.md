# Bảng chân trị và cách đánh giá công thức

Logic mệnh đề cung cấp một ngôn ngữ để mô tả các phát biểu có giá trị đúng hoặc sai và cách kết hợp chúng thành điều kiện phức tạp. Bảng chân trị là công cụ liệt kê kết quả của một công thức trong mọi cách gán giá trị cho các mệnh đề thành phần. Nhờ đó, ta có thể đánh giá một biểu thức logic, kiểm tra hai công thức có tương đương hay không, xác định công thức luôn đúng hoặc luôn sai, và phân tích điều kiện trong chương trình.

Trong module COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS, logic là một nền tảng để mô hình hóa ràng buộc, lập luận về tính đúng đắn và hiểu các điều kiện mà thuật toán cần thỏa mãn. Bài học này trình bày cách lập bảng chân trị và đánh giá công thức từ các phép nối logic cơ bản đến công thức nhiều biến.

## 1. Mệnh đề và công thức logic

**Mệnh đề** là một phát biểu có giá trị chân lý xác định: đúng (True, ký hiệu T) hoặc sai (False, ký hiệu F). Ví dụ:

- “Số 8 là số chẵn” là mệnh đề đúng.
- “Số 9 chia hết cho 2” là mệnh đề sai.
- “Hãy nhập mật khẩu” là câu mệnh lệnh, không phải mệnh đề.
- “x lớn hơn 5” chưa phải mệnh đề khi chưa biết giá trị của x hoặc chưa lượng hóa biến.

Ta thường dùng các chữ cái như \(p,q,r\) để đại diện cho mệnh đề đơn. Một **công thức mệnh đề** được tạo bằng cách kết hợp các mệnh đề đơn với phép phủ định và các phép nối logic. Chẳng hạn:

\[
(p \land q) \rightarrow r
\]

là công thức nói rằng nếu cả \(p\) và \(q\) đều đúng thì \(r\) đúng.

Một phép gán chân trị xác định giá trị T hoặc F cho từng mệnh đề đơn. Khi đã có phép gán, toàn bộ công thức có một giá trị chân lý xác định theo quy tắc của các phép nối logic.

## 2. Các phép nối logic cơ bản

### 2.1. Phủ định

Phủ định của \(p\), ký hiệu \(\neg p\), có giá trị ngược với \(p\):

| \(p\) | \(\neg p\) |
|---|---|
| T | F |
| F | T |

Ví dụ, nếu \(p\) là “dịch vụ đang hoạt động”, thì \(\neg p\) là “dịch vụ không hoạt động”.

### 2.2. Hội - phép AND

Mệnh đề \(p \land q\) (đọc là “p và q”) chỉ đúng khi cả hai thành phần đều đúng:

| \(p\) | \(q\) | \(p \land q\) |
|---|---|---|
| T | T | T |
| T | F | F |
| F | T | F |
| F | F | F |

Ví dụ, một yêu cầu chỉ được chấp nhận khi người dùng đã đăng nhập và tài khoản chưa bị khóa. Gọi \(p\) là “đã đăng nhập”, \(q\) là “tài khoản chưa bị khóa”; điều kiện là \(p \land q\).

### 2.3. Tuyển - phép OR bao hàm

Mệnh đề \(p \lor q\) (đọc là “p hoặc q”) đúng khi ít nhất một trong hai thành phần đúng. Đây là phép OR bao hàm: nếu cả hai cùng đúng thì kết quả vẫn đúng.

| \(p\) | \(q\) | \(p \lor q\) |
|---|---|---|
| T | T | T |
| T | F | T |
| F | T | T |
| F | F | F |

Ví dụ, một thao tác quản trị được cho phép nếu người dùng là chủ tài nguyên hoặc có vai trò quản trị. Nếu người dùng đồng thời thỏa mãn cả hai điều kiện, biểu thức vẫn đúng.

### 2.4. Kéo theo

Mệnh đề \(p \rightarrow q\) (đọc là “nếu p thì q”) chỉ sai trong trường hợp \(p\) đúng nhưng \(q\) sai:

| \(p\) | \(q\) | \(p \rightarrow q\) |
|---|---|---|
| T | T | T |
| T | F | F |
| F | T | T |
| F | F | T |

Đây là phép nối thường gây nhầm lẫn. Khi \(p\) sai, mệnh đề kéo theo được xem là đúng theo định nghĩa logic cổ điển. Điều này không khẳng định rằng \(p\) gây ra \(q\), hay có quan hệ nhân quả giữa hai sự kiện. Nó chỉ nói rằng không có trường hợp nào \(p\) đúng mà \(q\) sai.

Ví dụ, phát biểu “nếu một số nguyên chia hết cho 4 thì nó chia hết cho 2” là đúng. Với một số không chia hết cho 4, điều kiện kéo theo vẫn đúng vì trường hợp vi phạm (chia hết cho 4 nhưng không chia hết cho 2) không xảy ra.

Có thể chuyển phép kéo theo thành OR và NOT:

\[
p \rightarrow q \equiv \neg p \lor q
\]

Công thức này giải thích trực tiếp vì sao phép kéo theo chỉ sai khi \(p=T\) và \(q=F\): khi đó cả \(\neg p\) và \(q\) đều sai.

### 2.5. Tương đương hai chiều

Mệnh đề \(p \leftrightarrow q\) (đọc là “p khi và chỉ khi q”) đúng khi hai thành phần có cùng giá trị chân lý:

| \(p\) | \(q\) | \(p \leftrightarrow q\) |
|---|---|---|
| T | T | T |
| T | F | F |
| F | T | F |
| F | F | T |

Tương đương hai chiều có thể viết thành hai phép kéo theo cùng đúng:

\[
p \leftrightarrow q \equiv (p \rightarrow q)\land(q \rightarrow p)
\]

Ví dụ, với số nguyên \(n\), phát biểu “n chẵn khi và chỉ khi n chia hết cho 2” diễn tả hai điều kiện tương đương.

### 2.6. XOR - hoặc loại trừ

Phép tuyển loại trừ, thường ký hiệu \(p \oplus q\), đúng khi chính xác một trong hai mệnh đề đúng:

| \(p\) | \(q\) | \(p \oplus q\) |
|---|---|---|
| T | T | F |
| T | F | T |
| F | T | T |
| F | F | F |

XOR khác OR bao hàm ở hàng đầu tiên: \(p \lor q\) đúng khi cả hai cùng đúng, còn \(p \oplus q\) sai khi cả hai cùng đúng. XOR có thể biểu diễn bằng:

\[
p \oplus q \equiv (p \lor q)\land\neg(p\land q)
\]

## 3. Bảng chân trị của công thức nhiều phép nối

Khi công thức có nhiều phép nối, ta đánh giá theo từng thành phần. Mỗi cột trung gian biểu diễn giá trị của một phần công thức; cột cuối cùng là giá trị của toàn bộ công thức.

Ví dụ, xét:

\[
F=(p\land q)\rightarrow\neg r
\]

Ta tạo các cột cho \(p\land q\), \(\neg r\), rồi kết hợp chúng bằng phép kéo theo.

| \(p\) | \(q\) | \(r\) | \(p\land q\) | \(\neg r\) | \(F\) |
|---|---|---|---|---|---|
| T | T | T | T | F | F |
| T | T | F | T | T | T |
| T | F | T | F | F | T |
| T | F | F | F | T | T |
| F | T | T | F | F | T |
| F | T | F | F | T | T |
| F | F | T | F | F | T |
| F | F | F | F | T | T |

Cách đọc hàng đầu tiên:

1. \(p=T, q=T, r=T\).
2. \(p\land q=T\).
3. \(\neg r=F\).
4. \(T\rightarrow F=F\).

Ở các hàng còn lại, \(p\land q\) sai hoặc \(\neg r\) đúng, nên phép kéo theo đúng. Vì vậy, công thức chỉ sai khi cả \(p,q,r\) đều đúng.

### 3.1. Quy trình lập bảng

Với công thức có \(n\) mệnh đề đơn khác nhau:

1. Liệt kê tất cả mệnh đề đơn và xác định số biến.
2. Tạo \(2^n\) hàng, tương ứng với mọi phép gán T/F.
3. Ghi các phép gán cho từng mệnh đề đơn.
4. Phân rã công thức thành các thành phần nhỏ theo cấu trúc dấu ngoặc.
5. Tính các cột trung gian từ thành phần bên trong đến thành phần bên ngoài.
6. Đọc cột kết quả để kết luận tính chất của công thức.

Số hàng là \(2^n\) vì mỗi trong \(n\) mệnh đề đơn có hai lựa chọn T hoặc F. Ví dụ:

| Số mệnh đề đơn \(n\) | Số hàng \(2^n\) |
|---:|---:|
| 1 | 2 |
| 2 | 4 |
| 3 | 8 |
| 4 | 16 |
| 5 | 32 |
| 10 | 1.024 |

Khi số biến tăng, bảng chân trị tăng theo hàm mũ. Vì thế, bảng chân trị rất hữu ích với công thức nhỏ và để kiểm chứng các quy tắc logic, nhưng có thể trở nên tốn kém với công thức có nhiều biến.

### 3.2. Thứ tự đánh giá và dấu ngoặc

Khi một công thức không có đủ dấu ngoặc, cần có quy ước ưu tiên phép toán. Một quy ước thường dùng là:

1. Phủ định \(\neg\).
2. Hội \(\land\).
3. Tuyển \(\lor\) và XOR.
4. Kéo theo \(\rightarrow\).
5. Tương đương \(\leftrightarrow\).

Quy ước ưu tiên có thể khác nhau giữa tài liệu hoặc ngôn ngữ đặc tả. Đặc biệt, phép kéo theo không nên được tự ý kết hợp theo một chiều khi thiếu ngoặc. Khi viết công thức cần đọc bởi người khác hoặc chuyển thành mã, nên thêm ngoặc để biểu thị rõ cấu trúc.

Ví dụ:

\[
\neg p \lor q \land r
\]

theo quy ước trên được hiểu là:

\[
(\neg p)\lor(q\land r)
\]

Nếu muốn phủ định toàn bộ phép tuyển, phải viết:

\[
\neg(p\lor q)
\]

Hai biểu thức này không tương đương nói chung. Dấu ngoặc xác định chính xác phần công thức mà một phép toán tác động lên.

## 4. Đánh giá công thức theo một phép gán cụ thể

Không phải lúc nào ta cũng cần lập toàn bộ bảng chân trị. Nếu đã biết giá trị của các mệnh đề đơn, có thể thay các giá trị đó vào công thức rồi tính từng bước.

Xét:

\[
G=(p\lor q)\land\neg r
\]

Với phép gán \(p=F, q=T, r=F\):

1. \(p\lor q=F\lor T=T\).
2. \(\neg r=\neg F=T\).
3. \(G=T\land T=T\).

Vậy công thức \(G\) đúng với phép gán đã cho.

Nếu thay \(p=F, q=F, r=F\):

1. \(p\lor q=F\).
2. \(\neg r=T\).
3. \(G=F\land T=F\).

Vậy công thức sai với phép gán thứ hai.

Có thể mô tả việc đánh giá như một cây cú pháp: các mệnh đề đơn là lá, phép nối là nút bên trong, và giá trị được tính từ lá lên nút gốc. Cách làm này phù hợp với trình phân tích biểu thức trong trình biên dịch, máy tính biểu thức và hệ thống kiểm tra điều kiện.

## 5. Phân loại công thức bằng cột kết quả

Sau khi lập bảng chân trị, ta có thể phân loại công thức dựa trên toàn bộ giá trị trong cột cuối.

### 5.1. Hằng đúng - tautology

Một công thức là **hằng đúng** nếu nó đúng với mọi phép gán chân trị.

Ví dụ:

\[
p\lor\neg p
\]

| \(p\) | \(\neg p\) | \(p\lor\neg p\) |
|---|---|---|
| T | F | T |
| F | T | T |

Cột cuối toàn T, nên công thức là hằng đúng. Đây là nguyên lý loại trừ trung gian trong logic mệnh đề cổ điển.

### 5.2. Mâu thuẫn - contradiction

Một công thức là **mâu thuẫn** nếu nó sai với mọi phép gán chân trị.

Ví dụ:

\[
p\land\neg p
\]

| \(p\) | \(\neg p\) | \(p\land\neg p\) |
|---|---|---|
| T | F | F |
| F | T | F |

Cột cuối toàn F, nên công thức là mâu thuẫn. Một điều kiện như “tài khoản vừa đang hoạt động vừa không đang hoạt động” được mô hình hóa theo dạng mâu thuẫn nếu hai trạng thái là phủ định chính xác của nhau.

### 5.3. Khả biến - contingency

Một công thức là **khả biến** nếu có ít nhất một phép gán làm nó đúng và ít nhất một phép gán làm nó sai.

Ví dụ, \(p\land q\) là khả biến: nó đúng khi cả \(p,q\) đúng và sai ở ba phép gán còn lại.

Ba loại trên phân hoạch mọi công thức mệnh đề cổ điển: một công thức hoặc luôn đúng, hoặc luôn sai, hoặc có cả hàng đúng lẫn hàng sai.

## 6. So sánh hai công thức bằng bảng chân trị

Hai công thức \(A\) và \(B\) **tương đương logic** nếu chúng có cùng giá trị chân lý trong mọi phép gán. Ký hiệu:

\[
A \equiv B
\]

Để kiểm tra, lập chung một bảng với các cột \(A\) và \(B\). Nếu hai cột giống nhau ở mọi hàng, hai công thức tương đương.

Ví dụ, kiểm tra:

\[
p\rightarrow q \equiv \neg p\lor q
\]

| \(p\) | \(q\) | \(p\rightarrow q\) | \(\neg p\lor q\) |
|---|---|---|---|
| T | T | T | T |
| T | F | F | F |
| F | T | T | T |
| F | F | T | T |

Hai cột cuối giống nhau, nên hai công thức tương đương.

### 6.1. Các luật De Morgan

Hai luật De Morgan là những tương đương quan trọng:

\[
\neg(p\land q)\equiv \neg p\lor\neg q
\]

\[
\neg(p\lor q)\equiv \neg p\land\neg q
\]

Luật thứ nhất nói rằng phủ định của “cả p và q” tương đương với “không p hoặc không q”. Luật thứ hai nói rằng phủ định của “p hoặc q” tương đương với “không p và không q”.

Ví dụ, phủ định của điều kiện “người dùng đã đăng nhập và tài khoản chưa bị khóa” là “người dùng chưa đăng nhập hoặc tài khoản đã bị khóa”. Việc áp dụng đúng luật De Morgan giúp chuyển đổi điều kiện phức tạp mà vẫn giữ nguyên ý nghĩa logic.

### 6.2. Tương đương và kéo theo logic

Một công thức \(A\) kéo theo logic \(B\), ký hiệu:

\[
A \models B
\]

nếu mọi phép gán làm \(A\) đúng cũng làm \(B\) đúng. Có thể kiểm tra bằng cách lập bảng cho \(A\rightarrow B\): nếu cột kết quả toàn T thì \(A\models B\).

Cần phân biệt:

- \(A\rightarrow B\) là một công thức, có giá trị T/F theo từng phép gán.
- \(A\models B\) là phát biểu về quan hệ suy ra giữa hai công thức: không có phép gán nào làm \(A\) đúng và \(B\) sai.
- \(A\equiv B\) nghĩa là cả \(A\models B\) và \(B\models A\).

Sự phân biệt này quan trọng khi đọc chứng minh, đặc tả và tài liệu về suy luận logic.

## 7. Ứng dụng của bảng chân trị trong khoa học máy tính

### 7.1. Phân tích điều kiện trong chương trình

Một biểu thức điều kiện trong chương trình thường kết hợp nhiều mệnh đề Boolean. Ví dụ, thao tác được phép khi người dùng đã xác thực và là chủ tài nguyên hoặc có vai trò quản trị:

\[
Allowed = Authenticated \land (Owner\lor Admin)
\]

Bảng chân trị cho thấy rõ các trường hợp được phép:

| Authenticated | Owner | Admin | Allowed |
|---|---|---|---|
| F | F | F | F |
| F | F | T | F |
| F | T | F | F |
| F | T | T | F |
| T | F | F | F |
| T | F | T | T |
| T | T | F | T |
| T | T | T | T |

Bảng này là đặc tả logic cho điều kiện. Nó giúp nhóm phát triển nhận ra rằng quyền sở hữu hoặc quyền quản trị chỉ có tác dụng khi người dùng đã xác thực.

### 7.2. Kiểm thử các nhánh điều kiện

Bảng chân trị có thể giúp tạo ca kiểm thử cho biểu thức Boolean. Với điều kiện có ít biến, ta có thể liệt kê mọi tổ hợp T/F và kiểm tra chương trình cho kết quả đúng ở từng trường hợp.

Tuy nhiên, kiểm thử bảng chân trị cho một biểu thức không tự động chứng minh toàn bộ chương trình đúng. Chương trình còn có trạng thái, dữ liệu, lỗi, tác dụng phụ và đường đi thực thi khác. Bảng chân trị tập trung vào ngữ nghĩa logic của điều kiện được mô hình hóa.

Một chiến lược thực tế là chọn ca kiểm thử sao cho từng điều kiện thành phần có thể được quan sát là đúng và sai, đồng thời kiểm tra các kết hợp quan trọng. Với nhiều điều kiện, cần cân nhắc độ phủ mong muốn và số lượng tổ hợp tăng theo hàm mũ.

### 7.3. Mạch số và cổng logic

Các phép nối logic tương ứng với những cổng cơ bản trong mạch số:

- NOT tương ứng với cổng đảo.
- AND tương ứng với cổng hội.
- OR tương ứng với cổng tuyển.
- XOR tương ứng với cổng tuyển loại trừ.

Bảng chân trị của một mạch cho biết đầu ra với mọi tổ hợp đầu vào. Ví dụ, một mạch thực hiện \(Y=(A\land B)\lor C\) có thể được phân tích bằng cách tạo cột trung gian \(A\land B\), rồi kết hợp với \(C\). Đây là cách liên hệ trực tiếp giữa logic mệnh đề và thiết kế mạch tổ hợp.

### 7.4. Ràng buộc và kiểm tra tính thỏa mãn

Một tập điều kiện có thể được kết hợp thành một công thức. Nếu tồn tại ít nhất một phép gán làm công thức đúng, công thức đó **thỏa mãn được** (satisfiable). Nếu không có phép gán nào làm nó đúng, công thức là mâu thuẫn và không thỏa mãn được.

Bài toán SAT hỏi liệu một công thức Boolean có phép gán làm nó đúng hay không. Đây là bài toán nền tảng trong kiểm chứng phần cứng, lập lịch, giải ràng buộc và nhiều công cụ phân tích phần mềm. Với công thức lớn, công cụ SAT sử dụng các thuật toán chuyên biệt thay vì nhất thiết liệt kê toàn bộ bảng chân trị.

## 8. Cách đánh giá công thức một cách có hệ thống

Khi cần đánh giá một công thức, hãy làm theo các bước:

1. **Xác định biến mệnh đề:** liệt kê từng mệnh đề đơn và ý nghĩa của chúng.
2. **Đọc cấu trúc:** xác định các phép nối và dấu ngoặc; nếu cần, viết lại công thức với ngoặc đầy đủ.
3. **Xác định yêu cầu:** cần đánh giá theo một phép gán, lập toàn bộ bảng, kiểm tra hằng đúng hay so sánh tương đương.
4. **Tạo các cột trung gian:** bắt đầu từ các thành phần nhỏ nhất, đánh giá phủ định trước rồi đến các phép nối bên ngoài theo cấu trúc.
5. **Kiểm tra cột kết quả:** đọc T/F ở từng hàng và đối chiếu với yêu cầu.
6. **Diễn giải lại bằng lời:** xác nhận công thức phản ánh đúng điều kiện thực tế đã mô hình hóa.

Một ví dụ ngắn: với \(H=\neg p\lor(q\land r)\), giả sử \(p=T,q=T,r=F\):

- \(\neg p=F\).
- \(q\land r=F\).
- \(H=F\lor F=F\).

Nếu không tách cột trung gian, rất dễ nhầm thứ tự phép toán hoặc áp dụng phủ định sai phạm vi.

## 9. Giới hạn và lưu ý khi sử dụng bảng chân trị

Bảng chân trị mô tả ngữ nghĩa của logic mệnh đề cổ điển, trong đó mỗi mệnh đề có đúng một trong hai giá trị T hoặc F. Một số hệ thống thực tế có thể dùng thêm trạng thái chưa biết, thiếu dữ liệu hoặc giá trị NULL. Khi đó, không thể áp dụng trực tiếp bảng hai giá trị mà không xác định quy tắc logic bổ sung.

Ngoài ra, biểu thức logic và cách chương trình thực thi biểu thức có thể khác nhau. Chẳng hạn, toán tử AND trong một ngôn ngữ có thể đánh giá ngắn mạch: nếu vế trái sai, chương trình không cần đánh giá vế phải. Bảng chân trị vẫn cho biết kết quả logic của biểu thức, nhưng không mô tả thứ tự thực thi hay tác dụng phụ của từng vế. Vì vậy, không nên đặt lời gọi hàm có tác dụng phụ vào biểu thức Boolean rồi suy ra hành vi chỉ từ bảng chân trị.

Cuối cùng, số hàng \(2^n\) tăng nhanh theo số biến. Với nhiều biến, ta có thể dùng luật tương đương, biến đổi đại số Boolean, cây cú pháp hoặc bộ giải SAT để phân tích thay vì tạo bảng đầy đủ.

## Kết luận

Bảng chân trị liệt kê kết quả của công thức logic trong mọi phép gán cho các mệnh đề thành phần. Bằng cách nắm quy tắc của phủ định, hội, tuyển, kéo theo, tương đương và XOR, người học có thể tính các cột trung gian rồi xác định giá trị của công thức.

Cột kết quả còn cho biết công thức là hằng đúng, mâu thuẫn hay khả biến; việc so sánh hai cột giúp kiểm tra tương đương logic và các luật biến đổi. Trong khoa học máy tính, kỹ năng này hỗ trợ đọc điều kiện chương trình, thiết kế kiểm thử, phân tích mạch số và mô hình hóa ràng buộc.
