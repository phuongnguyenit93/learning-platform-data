# Lực lượng của tập hữu hạn và phép đếm phần tử

Trong **Computer Science Mathematical Foundations**, lực lượng của một tập hợp cho biết có bao nhiêu phần tử phân biệt trong tập đó. Khả năng đếm chính xác là nền tảng để phân tích số đầu vào, số cấu hình, số trạng thái, số khóa, số đường đi và độ lớn của không gian tìm kiếm. Thay vì liệt kê mọi trường hợp, ta có thể dùng các nguyên lý đếm để tính số lượng một cách có hệ thống.

Bài học tập trung vào tập hữu hạn và cách xác định lực lượng của chúng. Ta bắt đầu từ định nghĩa bằng song ánh, sau đó học quy tắc cộng, quy tắc nhân, phép đếm phần bù, nguyên lý bao hàm và loại trừ, hoán vị, chỉnh hợp, tổ hợp và số tập con. Các ví dụ gắn với chuỗi ký tự, cấu hình phần mềm và lựa chọn dữ liệu giúp thấy cách những công thức này được dùng trong khoa học máy tính.

## 1. Lực lượng của tập hữu hạn

Một tập hợp là **hữu hạn** nếu nó có thể được ghép một-một với tập các số tự nhiên đầu tiên gồm một số hữu hạn phần tử. Nếu tập \(A\) có đúng \(n\) phần tử phân biệt, ta nói lực lượng của \(A\) là \(n\), ký hiệu:

\[
|A|=n.
\]

Một cách định nghĩa chính xác là: \(A\) có lực lượng \(n\) khi tồn tại một song ánh từ \(A\) đến \(\{1,2,\ldots,n\}\). Song ánh bảo đảm mỗi phần tử của \(A\) được ghép với đúng một số và mỗi số trong tập đích được ghép với đúng một phần tử.

Với tập rỗng:

\[
|\varnothing|=0.
\]

Với tập chỉ có một phần tử, chẳng hạn \(A=\{x\}\), ta có \(|A|=1\).

Ví dụ:

\[
A=\{red,green,blue\}\quad\Rightarrow\quad |A|=3.
\]

Thứ tự liệt kê không ảnh hưởng đến lực lượng. Các cách viết \(\{red,green,blue\}\) và \(\{blue,red,green\}\) biểu diễn cùng một tập, nên có cùng lực lượng.

### Phần tử lặp không làm tăng lực lượng

Tập hợp chỉ ghi nhận các phần tử phân biệt. Vì vậy:

\[
|\{2,2,3,3,3,5\}|=3.
\]

Tập trên chỉ có ba phần tử là 2, 3 và 5. Điều này khác với danh sách hoặc dãy, nơi mỗi lần xuất hiện có thể chiếm một vị trí riêng. Khi đếm dữ liệu, cần xác định đối tượng đang được mô hình hóa là tập hợp hay danh sách trước khi chọn cách tính.

## 2. Đếm bằng cách ghép một-một

Đôi khi ta không cần liệt kê trực tiếp tất cả phần tử. Nếu có thể ghép các phần tử của hai tập hữu hạn theo quan hệ một-một và không bỏ sót phần tử nào, hai tập có cùng lực lượng.

Hai tập \(A\) và \(B\) có cùng lực lượng khi tồn tại song ánh:

\[
f:A\rightarrow B.
\]

Khi đó:

\[
|A|=|B|.
\]

Ví dụ, xét tập các số nguyên dương chẵn không vượt quá 10:

\[
E=\{2,4,6,8,10\}
\]

và tập:

\[
N=\{1,2,3,4,5\}.
\]

Hàm \(f(k)=2k\) ghép 1 với 2, 2 với 4, 3 với 6, 4 với 8 và 5 với 10. Mỗi phần tử của \(N\) được ghép với đúng một phần tử của \(E\), và mọi phần tử của \(E\) đều được ghép. Do đó:

\[
|E|=|N|=5.
\]

Cách chứng minh bằng song ánh hữu ích khi các phần tử khó đếm trực tiếp nhưng có thể ghép với một tập quen thuộc. Với bài học này, ta xét các tập hữu hạn; ý tưởng song ánh còn là công cụ quan trọng khi nghiên cứu kích thước của tập vô hạn ở chủ đề tiếp theo.

## 3. Đếm trực tiếp và phân hoạch tập hợp

Với tập nhỏ, ta có thể liệt kê từng phần tử. Với tập lớn hơn, nên chia thành các nhóm rõ ràng để không bỏ sót hoặc đếm trùng.

Một **phân hoạch** của tập \(A\) là một họ các tập con đôi một rời nhau, hợp của chúng bằng \(A\). Nếu:

\[
A=A_1\cup A_2\cup\cdots\cup A_k
\]

và các tập \(A_i\) đôi một không giao nhau, thì:

\[
|A|=|A_1|+|A_2|+\cdots+|A_k|.
\]

Ví dụ, một lớp có 30 sinh viên, trong đó 18 người học Java, 12 người học Python và không ai học cả hai khóa. Hai nhóm tạo thành một phân hoạch của lớp, nên tổng số sinh viên là:

\[
18+12=30.
\]

Nếu có người học cả hai khóa, hai nhóm không còn rời nhau và không thể cộng trực tiếp như vậy. Ta cần điều chỉnh bằng nguyên lý bao hàm và loại trừ ở phần sau.

Khi đếm bằng phân nhóm, hãy kiểm tra hai điều: mọi đối tượng đều thuộc ít nhất một nhóm và không đối tượng nào thuộc nhiều nhóm nếu ta định dùng phép cộng trực tiếp.

## 4. Quy tắc cộng

**Quy tắc cộng** áp dụng khi một lựa chọn được thực hiện từ một trong nhiều nhóm phương án rời nhau.

Nếu \(A\) và \(B\) là hai tập hữu hạn không giao nhau, tức \(A\cap B=\varnothing\), thì:

\[
|A\cup B|=|A|+|B|.
\]

Tổng quát, nếu \(A_1,\ldots,A_k\) đôi một rời nhau:

\[
\left|\bigcup_{i=1}^{k}A_i\right|
=\sum_{i=1}^{k}|A_i|.
\]

### Ví dụ: chọn một loại tài khoản

Một ứng dụng cho phép tạo tài khoản cá nhân theo một trong hai nhóm mã không trùng nhau:

- 120 mã thuộc nhóm nội bộ.
- 80 mã thuộc nhóm khách hàng.

Nếu hai nhóm mã rời nhau, tổng số mã có thể cấp là:

\[
120+80=200.
\]

Quy tắc cộng cũng áp dụng cho lựa chọn “hoặc”: chọn một phương án từ nhóm thứ nhất hoặc một phương án từ nhóm thứ hai. Điều kiện quan trọng là các phương án phải được phân loại sao cho không đếm cùng một trường hợp nhiều lần.

### Nhiều nhóm có thể giao nhau

Nếu các nhóm không rời nhau, cộng các lực lượng sẽ đếm những phần tử giao nhau nhiều lần. Khi đó phải loại phần đếm lặp. Với hai tập, công thức chính xác được trình bày ở phần nguyên lý bao hàm và loại trừ.

## 5. Quy tắc nhân

**Quy tắc nhân** áp dụng khi một lựa chọn gồm nhiều bước liên tiếp. Nếu bước thứ nhất có \(m\) cách và với mỗi cách đó bước thứ hai có \(n\) cách, tổng số cặp lựa chọn là:

\[
m\cdot n.
\]

Theo ngôn ngữ tập hợp, số phần tử của tích Descartes hai tập hữu hạn là:

\[
|A\times B|=|A|\cdot|B|.
\]

Với nhiều bước độc lập về số phương án:

\[
|A_1\times A_2\times\cdots\times A_k|
=\prod_{i=1}^{k}|A_i|.
\]

### Ví dụ: mã truy cập gồm chữ và số

Giả sử mã có dạng một chữ cái tiếng Anh viết hoa theo sau bởi ba chữ số. Có 26 lựa chọn cho chữ cái và 10 lựa chọn cho mỗi vị trí số. Nếu chữ số được phép lặp, số mã là:

\[
26\cdot10\cdot10\cdot10=26\cdot10^3=26\,000.
\]

Nếu không cho phép lặp chữ số, số cách chọn lần lượt là 10, 9 và 8, nên:

\[
26\cdot10\cdot9\cdot8=18\,720.
\]

Hai kết quả khác nhau vì điều kiện lặp làm thay đổi số lựa chọn ở các bước sau.

### Cây lựa chọn

Khi một bài toán có nhiều bước, cây lựa chọn giúp kiểm tra quy tắc nhân. Mỗi nhánh biểu diễn một lựa chọn; số đường từ gốc đến lá là số kết quả hoàn chỉnh.

Ví dụ, nếu chọn một trong 2 môi trường (test, production), rồi chọn một trong 3 vùng triển khai, có \(2\cdot3=6\) cấu hình:

```mermaid
flowchart TD
    A[Cấu hình triển khai] --> B[Test]
    A --> C[Production]
    B --> D[Test - vùng 1]
    B --> E[Test - vùng 2]
    B --> F[Test - vùng 3]
    C --> G[Production - vùng 1]
    C --> H[Production - vùng 2]
    C --> I[Production - vùng 3]
```

Quy tắc nhân vẫn dùng được khi số lựa chọn ở bước sau phụ thuộc vào lựa chọn trước, miễn là ta nhân đúng số phương án có điều kiện tại từng nhánh. Nếu số phương án ở các nhánh khác nhau, hãy cộng số lá của từng nhánh thay vì nhân một con số chung.

## 6. Đếm bằng phần bù

Khi tập cần đếm khó mô tả trực tiếp nhưng phần bù của nó dễ đếm, ta có thể đếm toàn bộ miền rồi trừ đi số trường hợp không mong muốn.

Nếu \(A\subseteq U\) và \(U\) hữu hạn:

\[
|A|=|U|-|U\setminus A|.
\]

### Ví dụ: chuỗi nhị phân có ít nhất một bit 1

Có \(2^n\) chuỗi nhị phân độ dài \(n\), vì mỗi vị trí có hai lựa chọn 0 hoặc 1.

Để đếm chuỗi có ít nhất một bit 1, ta lấy tất cả chuỗi trừ chuỗi không có bit 1. Chỉ có một chuỗi toàn số 0, do đó:

\[
2^n-1.
\]

Với \(n=5\), có:

\[
2^5-1=31
\]

chuỗi nhị phân có ít nhất một bit 1.

Đếm bằng phần bù đặc biệt hữu ích với điều kiện “ít nhất một”, “không phải tất cả” hoặc “có ít nhất một vị trí vi phạm”, khi số trường hợp đối lập đơn giản hơn.

## 7. Nguyên lý bao hàm và loại trừ

Khi hai tập có phần tử chung, cộng lực lượng của chúng sẽ đếm phần giao hai lần. Ta phải trừ phần giao một lần:

\[
|A\cup B|=|A|+|B|-|A\cap B|.
\]

Đây là **nguyên lý bao hàm và loại trừ** (inclusion-exclusion principle) cho hai tập hữu hạn.

### Ví dụ: người dùng đăng ký hai dịch vụ

Trong 100 người dùng:

- 60 người đăng ký dịch vụ email, tập \(E\).
- 45 người đăng ký dịch vụ SMS, tập \(S\).
- 20 người đăng ký cả hai.

Số người đăng ký ít nhất một dịch vụ là:

\[
|E\cup S|=60+45-20=85.
\]

Nếu cộng 60 và 45 mà không trừ 20, những người đăng ký cả hai bị đếm hai lần.

Số người chỉ đăng ký email là:

\[
|E\setminus S|=|E|-|E\cap S|=60-20=40.
\]

Số người không đăng ký dịch vụ nào trong miền 100 người là:

\[
100-|E\cup S|=100-85=15.
\]

### Ba tập hợp

Với ba tập \(A,B,C\), ta cộng lực lượng từng tập, trừ các giao đôi và cộng lại giao ba:

\[
\begin{aligned}
|A\cup B\cup C|
={}&|A|+|B|+|C|\\
&-|A\cap B|-|A\cap C|-|B\cap C|\\
&+|A\cap B\cap C|.
\end{aligned}
\]

Công thức này sửa số lần đếm trùng theo từng mức giao nhau. Với nhiều tập hơn, nguyên lý tiếp tục theo quy luật dấu cộng trừ luân phiên trên các giao của những tập con không rỗng.

## 8. Giai thừa và thứ tự sắp xếp

Với số nguyên dương \(n\), **giai thừa** của \(n\) là tích các số nguyên dương từ 1 đến \(n\):

\[
n!=n(n-1)\cdots2\cdot1.
\]

Quy ước:

\[
0!=1.
\]

Giai thừa xuất hiện khi sắp xếp các đối tượng phân biệt. Với \(n\) đối tượng khác nhau, số cách xếp tất cả chúng vào \(n\) vị trí là:

\[
n!.
\]

Lý do: vị trí đầu có \(n\) lựa chọn, vị trí thứ hai còn \(n-1\), tiếp tục cho đến vị trí cuối còn 1 lựa chọn. Theo quy tắc nhân, số cách là \(n(n-1)\cdots1\).

Ví dụ, sắp xếp 4 tác vụ phân biệt trong một hàng có:

\[
4!=4\cdot3\cdot2\cdot1=24
\]

thứ tự khác nhau.

Nếu có các đối tượng giống nhau không phân biệt được, công thức \(n!\) đếm trùng các cách hoán đổi đối tượng giống nhau. Với \(n\) vị trí gồm các nhóm lặp có kích thước \(n_1,n_2,\ldots,n_k\), trong đó tổng bằng \(n\), số cách sắp xếp phân biệt là:

\[
\frac{n!}{n_1!n_2!\cdots n_k!}.
\]

## 9. Chỉnh hợp: chọn có xét thứ tự

Khi chọn \(k\) đối tượng khác nhau từ \(n\) đối tượng và thứ tự lựa chọn có ý nghĩa, ta dùng **chỉnh hợp chập \(k\) của \(n\)**:

\[
P(n,k)=\frac{n!}{(n-k)!},\qquad 0\leq k\leq n.
\]

Có \(n\) cách chọn vị trí đầu, \(n-1\) cách chọn vị trí thứ hai và tiếp tục cho đến khi đã chọn \(k\) đối tượng.

Ví dụ, từ 5 dịch vụ khác nhau, chọn 3 dịch vụ để xếp vào ba vị trí ưu tiên (thứ nhất, thứ hai, thứ ba). Vì thứ tự có ý nghĩa:

\[
P(5,3)=5\cdot4\cdot3=60.
\]

Nếu cho phép chọn lặp và mỗi vị trí có thể nhận bất kỳ một trong \(n\) giá trị, số dãy độ dài \(k\) là:

\[
n^k.
\]

Ví dụ, mã PIN gồm 4 chữ số có \(10^4=10\,000\) khả năng nếu cho phép chữ số lặp và cho phép chữ số 0 ở đầu.

## 10. Tổ hợp: chọn không xét thứ tự

Khi chọn \(k\) đối tượng khác nhau từ \(n\) đối tượng mà thứ tự không quan trọng, ta dùng **tổ hợp chập \(k\) của \(n\)**:

\[
\binom{n}{k}=\frac{n!}{k!(n-k)!},\qquad 0\leq k\leq n.
\]

Công thức xuất phát từ chỉnh hợp: mỗi nhóm gồm \(k\) đối tượng được sắp xếp thành \(k!\) thứ tự khác nhau. Vì ta chỉ quan tâm nhóm được chọn, cần chia \(P(n,k)\) cho \(k!\):

\[
\binom{n}{k}=\frac{P(n,k)}{k!}.
\]

### Ví dụ: chọn nhóm kiểm thử

Một nhóm có 8 kỹ sư và cần chọn 3 người vào nhóm kiểm thử. Nếu các thành viên có vai trò như nhau và thứ tự chọn không quan trọng, số nhóm là:

\[
\binom{8}{3}
=\frac{8!}{3!\,5!}
=56.
\]

Nếu cần chọn trưởng nhóm, phó nhóm và thành viên thứ ba, các vai trò khác nhau nên thứ tự gán vai trò có ý nghĩa; khi đó dùng chỉnh hợp:

\[
P(8,3)=8\cdot7\cdot6=336.
\]

### Đối xứng của tổ hợp

Chọn \(k\) phần tử để đưa vào nhóm tương đương với chọn \(n-k\) phần tử để ở ngoài nhóm. Vì vậy:

\[
\binom{n}{k}=\binom{n}{n-k}.
\]

Một số giá trị biên:

\[
\binom{n}{0}=1,\qquad
\binom{n}{n}=1,\qquad
\binom{n}{1}=n.
\]

## 11. Đếm các tập con

Mỗi tập con của tập \(A\) được tạo bằng cách quyết định riêng cho từng phần tử: lấy vào hoặc không lấy vào tập con. Nếu \(|A|=n\), mỗi phần tử có hai lựa chọn, nên:

\[
|\mathcal{P}(A)|=2^n.
\]

Ví dụ, một sản phẩm có 4 tùy chọn độc lập bật/tắt. Mỗi cấu hình là một tập con của tập tùy chọn và có:

\[
2^4=16
\]

cấu hình.

Số tập con có đúng \(k\) phần tử là:

\[
\binom{n}{k}.
\]

Do đó, tổng số tập con cũng có thể được tính bằng cách cộng số tập con theo kích thước:

\[
\sum_{k=0}^{n}\binom{n}{k}=2^n.
\]

Công thức này nói rằng mọi tập con có một kích thước từ 0 đến \(n\), và các nhóm theo kích thước tạo thành một phân hoạch của tập lũy thừa.

## 12. Nguyên lý Dirichlet (nguyên lý cái hộp)

**Nguyên lý Dirichlet**, còn gọi là nguyên lý cái hộp (pigeonhole principle), phát biểu rằng nếu đặt nhiều hơn \(n\) đối tượng vào \(n\) ngăn, thì ít nhất một ngăn chứa từ hai đối tượng trở lên.

Dạng cơ bản:

Nếu \(|A|>|B|\) và có một hàm gán mỗi phần tử của \(A\) vào một phần tử của \(B\), thì không thể gán một-một; ít nhất hai phần tử của \(A\) phải được gán vào cùng một phần tử của \(B\).

### Ví dụ: tháng sinh

Trong một nhóm có 13 người, mỗi người có tháng sinh thuộc tập 12 tháng. Vì 13 người được phân vào 12 nhóm tháng, ít nhất hai người có cùng tháng sinh.

### Dạng tổng quát

Nếu phân \(N\) đối tượng vào \(k\) ngăn, tồn tại ít nhất một ngăn chứa tối thiểu:

\[
\left\lceil\frac{N}{k}\right\rceil
\]

đối tượng.

Ví dụ, phân 25 tác vụ vào 4 máy xử lý. Ít nhất một máy nhận:

\[
\left\lceil\frac{25}{4}\right\rceil=7
\]

tác vụ. Nguyên lý này thường được dùng để chứng minh sự tồn tại của va chạm, phần tử lặp hoặc một nhóm có kích thước đủ lớn mà không cần xác định cụ thể nhóm đó.

## 13. Chọn công thức đếm phù hợp

Trước khi áp dụng công thức, hãy trả lời ba câu hỏi:

1. **Có bao nhiêu bước hoặc nhóm lựa chọn?** Nếu chọn một trường hợp từ các nhóm rời nhau, cân nhắc quy tắc cộng. Nếu tạo một kết quả qua nhiều bước, cân nhắc quy tắc nhân.
2. **Có được chọn lặp không?** Nếu không, số lựa chọn ở bước sau thường giảm. Nếu có, số lựa chọn có thể giữ nguyên ở mỗi vị trí.
3. **Thứ tự có quan trọng không?** Nếu có, dùng hoán vị hoặc chỉnh hợp. Nếu không, dùng tổ hợp hoặc đếm tập con.

Bảng dưới đây tóm tắt các tình huống phổ biến:

| Bài toán | Công thức | Điều kiện |
|---|---|---|
| Hợp của hai tập rời nhau | \(|A|+|B|\) | \(A\cap B=\varnothing\) |
| Hợp của hai tập bất kỳ | \(|A|+|B|-|A\cap B|\) | Trừ phần giao bị đếm hai lần |
| Tạo một cặp từ hai tập | \(|A|\cdot|B|\) | Mỗi kết quả là một cặp có thứ tự |
| Sắp xếp \(n\) đối tượng phân biệt | \(n!\) | Dùng tất cả đối tượng, thứ tự quan trọng |
| Chọn và xếp \(k\) từ \(n\) | \(P(n,k)\) | Không lặp, thứ tự quan trọng |
| Chọn \(k\) từ \(n\) | \(\binom{n}{k}\) | Không lặp, thứ tự không quan trọng |
| Dãy dài \(k\) từ \(n\) giá trị | \(n^k\) | Được lặp, thứ tự quan trọng |
| Tất cả tập con của \(n\) phần tử | \(2^n\) | Mỗi phần tử được chọn hoặc không |
| Đếm bằng phần bù | \(|U|-|A|\) | \(A\subseteq U\), \(U\) hữu hạn |

## 14. Ứng dụng trong khoa học máy tính

Nguyên lý đếm giúp định lượng kích thước dữ liệu và không gian tìm kiếm trước khi triển khai thuật toán.

### Đếm chuỗi và mật khẩu

Nếu bảng ký tự có \(m\) ký tự và chuỗi có độ dài \(k\), cho phép lặp, số chuỗi là \(m^k\). Nếu không cho phép lặp và \(k\leq m\), số chuỗi là:

\[
P(m,k)=\frac{m!}{(m-k)!}.
\]

Kết quả này cho biết số trường hợp cần xét trong một phép duyệt vét cạn. Khi độ dài tăng, không gian ứng viên có thể tăng rất nhanh.

### Đếm cấu hình tính năng

Nếu có \(n\) cờ Boolean độc lập, mỗi cờ bật hoặc tắt, số cấu hình là \(2^n\). Nếu có 10 cờ, có 1.024 cấu hình. Nếu các cờ có ràng buộc phụ thuộc, số cấu hình hợp lệ là số tập con thỏa ràng buộc và không vượt quá \(2^n\).

### Đếm đường đi và lựa chọn

Nếu một quy trình có các bước với số phương án lần lượt là \(a_1,a_2,\ldots,a_k\), và mọi kết hợp đều được phép, tổng số quy trình là:

\[
a_1a_2\cdots a_k.
\]

Nếu các nhánh có điều kiện hoặc loại trừ lẫn nhau, cần chia trường hợp và cộng số kết quả hợp lệ của từng nhánh. Mô hình hóa đúng điều kiện thường quan trọng hơn việc nhớ công thức.

### Liên hệ với độ phức tạp thuật toán

Một thuật toán vét cạn trên \(2^n\) tập con có số ứng viên tăng theo hàm mũ. Một thuật toán xét mọi cặp phần tử có thể có số cặp tăng theo bậc hai. Lực lượng tập và nguyên lý đếm giúp xác định số ứng viên mà thuật toán có thể phải xử lý, từ đó hỗ trợ phân tích thời gian và bộ nhớ.

## 15. Những lỗi thường gặp khi đếm

| Lỗi | Cách khắc phục |
|---|---|
| Đếm phần tử lặp như những phần tử khác nhau trong một tập | Chỉ đếm các giá trị phân biệt. Nếu cần đếm số lần xuất hiện, hãy mô hình hóa bằng danh sách hoặc đa tập. |
| Cộng hai nhóm có giao nhau | Dùng công thức bao hàm và loại trừ hoặc phân hoạch thành các nhóm rời nhau. |
| Nhân số phương án mà không xét điều kiện ở bước sau | Tính số lựa chọn thực tế tại từng bước hoặc cộng theo từng nhánh. |
| Nhầm chỉnh hợp với tổ hợp | Hỏi xem đổi thứ tự có tạo ra kết quả khác hay không. |
| Quên trường hợp rỗng khi đếm tập con | Tập rỗng luôn là một tập con; vì vậy có \(2^n\), không phải \(2^n-1\), tập con. |
| Không xét việc cho phép lặp | Nêu rõ một phần tử có thể xuất hiện nhiều lần hay không trước khi chọn công thức. |
| Đếm kết quả không thỏa ràng buộc | Xác định miền và điều kiện hợp lệ trước khi đếm; dùng phần bù hoặc bao hàm và loại trừ khi phù hợp. |

## 16. Tự kiểm tra

**Câu 1.** Tập \(A=\{1,1,2,3,3,3\}\) có lực lượng bằng bao nhiêu?

**Gợi ý:** Tập chỉ có ba phần tử phân biệt là 1, 2 và 3, nên \(|A|=3\).

**Câu 2.** Một cấu hình gồm một trong 4 hệ điều hành và một trong 3 vùng triển khai. Có bao nhiêu cấu hình nếu mọi kết hợp đều hợp lệ?

**Gợi ý:** Dùng quy tắc nhân: \(4\cdot3=12\).

**Câu 3.** Có 30 người dùng, 18 người bật email, 12 người bật SMS và 5 người bật cả hai. Có bao nhiêu người bật ít nhất một kênh?

**Gợi ý:** \(18+12-5=25\) người.

**Câu 4.** Có bao nhiêu cách chọn 2 người từ 6 người nếu thứ tự không quan trọng?

**Gợi ý:** Dùng tổ hợp: \(\binom{6}{2}=15\).

**Câu 5.** Có bao nhiêu mã gồm 3 chữ số nếu cho phép lặp và chữ số đầu có thể là 0?

**Gợi ý:** Mỗi vị trí có 10 lựa chọn, nên có \(10^3=1.000\) mã.

**Câu 6.** Một tập có 5 phần tử có bao nhiêu tập con gồm đúng 2 phần tử?

**Gợi ý:** Có \(\binom{5}{2}=10\) tập con.

**Câu 7.** Nếu 19 tác vụ được phân vào 6 máy xử lý, ít nhất một máy phải nhận bao nhiêu tác vụ?

**Gợi ý:** Theo nguyên lý Dirichlet, ít nhất một máy nhận \(\lceil19/6\rceil=4\) tác vụ.

## 17. Kết nối với các chủ đề tiếp theo

Lực lượng của tập hữu hạn là nền tảng để nghiên cứu các tập vô hạn và so sánh kích thước của chúng. Song ánh cho ta cách nhận biết hai tập có cùng lực lượng; quy tắc cộng và nhân biến một bài toán đếm phức tạp thành những phần nhỏ; chỉnh hợp và tổ hợp mô tả các lựa chọn có hoặc không xét thứ tự.

Trong khoa học máy tính, những công cụ này giúp ước lượng số bản ghi, cấu hình, trạng thái, chuỗi và ứng viên mà thuật toán phải xử lý. Khi giải một bài toán đếm, hãy xác định rõ tập cần đếm, kiểm tra phần tử có phân biệt hay không, xem các nhóm có giao nhau không, xác định thứ tự và khả năng lặp, rồi mới chọn công thức. Cách làm đó giúp kết quả đếm có cơ sở và có thể kiểm chứng.