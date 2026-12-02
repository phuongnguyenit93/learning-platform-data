# Thuật toán, chương trình và thiết bị tính toán không phải là một khái niệm

> **Chương:** Mô hình tính toán  
> **Học phần:** COMPUTER_SCIENCE_FUNDAMENTALS — xây dựng nền tảng khoa học máy tính qua tư duy tính toán, biểu diễn thông tin, logic, thuật toán, cấu trúc dữ liệu và độ phức tạp; kết nối các khái niệm với chương trình chạy trên hệ điều hành, mạng, cơ sở dữ liệu và các bài toán thực tế.

Khi dùng điện thoại để tìm đường, ta thường nói “máy tính toán đường đi”. Nhưng ở đây có ít nhất ba câu hỏi khác nhau: **phương pháp nào được dùng để tìm đường?**, **phần mềm nào hiện thực phương pháp đó?**, và **thiết bị nào thực thi phần mềm?**. Trả lời mỗi câu hỏi cần một khái niệm riêng.

Một **thuật toán** mô tả cách giải quyết vấn đề bằng các bước có quy tắc; một **chương trình** biểu diễn các chỉ dẫn có thể được thực thi trong môi trường phần mềm xác định; còn một **thiết bị tính toán** là hệ thống vật lý thực hiện những phép biến đổi thông tin theo cơ chế của nó. Ba thứ liên quan chặt chẽ nhưng **không đồng nhất**. Việc phân biệt chúng giúp học đúng bản chất của thuật toán, hiểu tại sao cùng mã nguồn có thể chạy khác nhau trên những máy khác nhau, và xác định nguyên nhân khi hệ thống cho kết quả sai hoặc chạy chậm.

Sau bài này, bạn có thể:

1. Phân biệt **bài toán, đặc tả, thuật toán, chương trình, quá trình thực thi, thiết bị tính toán** và **mô hình tính toán**.
2. Dùng một bài toán cụ thể để tách các bước thuật toán khỏi mã nguồn, ngôn ngữ lập trình và CPU.
3. Giải thích được quan hệ “một bài toán – nhiều thuật toán”, “một thuật toán – nhiều cách cài đặt”, “một chương trình – nhiều lần chạy/môi trường”.
4. Phân tích ba tầng **tính đúng đắn của phương pháp**, **tính đúng đắn của triển khai** và **điều kiện vận hành thực tế**.
5. Phân biệt phép đếm bước trừu tượng, thời gian thực thi, bộ nhớ, năng lượng và chi phí I/O.
6. Liên hệ với hệ điều hành, mạng, cơ sở dữ liệu, máy ảo, trình thông dịch và các loại thiết bị tính toán.

## 1. Bắt đầu từ bài toán, trước khi có thuật toán

Xét yêu cầu: “Tìm **ước chung lớn nhất** của hai số nguyên không âm \(a,b\), với điều kiện không đồng thời bằng 0”.

Đó là một **bài toán**. Để làm rõ, ta viết **đặc tả** (*specification*):

| Thành phần | Quy định |
|---|---|
| Đầu vào | Hai số nguyên không âm \(a,b\) |
| Tiền điều kiện | \(a\ge0,\ b\ge0,\ a+b>0\) |
| Đầu ra | Số nguyên dương \(d=\gcd(a,b)\) |
| Tính đúng đắn | \(d\) chia hết cả \(a\) và \(b\); mọi ước chung dương của \(a,b\) đều không lớn hơn \(d\) |
| Trường hợp biên | \(\gcd(a,0)=a\) khi \(a>0\), và \(\gcd(0,b)=b\) khi \(b>0\) |
| Ngoài miền | Cặp \((0,0)\) và số âm không thuộc phạm vi đặc tả này |

Một đặc tả nói **cần tính cái gì và thế nào mới được xem là đúng**. Nó không quyết định cách tính. Ta có thể liệt kê các ước của từng số rồi tìm ước chung lớn nhất, hoặc dùng **thuật toán Euclid** nhanh gọn hơn. Cả hai đều có thể đáp ứng cùng đặc tả.

Điều này cho thấy **bài toán không phải thuật toán**. Tương tự, “sắp xếp một dãy số theo thứ tự tăng dần” là bài toán; sắp xếp chèn, sắp xếp trộn và sắp xếp nhanh là những phương pháp giải khác nhau, mỗi phương pháp có yêu cầu và chi phí riêng.

## 2. Phân biệt sáu khái niệm thường bị trộn lẫn

| Khái niệm | Câu hỏi chính | Ví dụ về ƯCLN |
|---|---|---|
| **Bài toán** (*problem*) | Muốn đạt kết quả gì? | Tìm ƯCLN của \(a,b\) |
| **Đặc tả** (*specification*) | Đầu vào hợp lệ, đầu ra đúng là gì? | \(\gcd(a,b)\) theo các điều kiện ở mục 1 |
| **Thuật toán** (*algorithm*) | Những bước trừu tượng nào biến đầu vào thành đầu ra? | Lặp phép chia lấy dư theo Euclid |
| **Chương trình** (*program*) | Các bước ấy được diễn đạt để môi trường phần mềm thực thi như thế nào? | Hàm Python dùng `while` và `%` |
| **Lần thực thi** (*execution*) | Chỉ dẫn đã thực sự chạy với đầu vào/trạng thái nào? | Gọi hàm với `a=48, b=18` |
| **Thiết bị tính toán** (*computing device*) | Hệ thống vật lý nào thực hiện công việc? | Laptop, điện thoại, vi điều khiển |

Thêm một khái niệm quan trọng:

**Mô hình tính toán** (*model of computation*) là tập hợp các giả định và quy tắc trừu tượng về **trạng thái**, **phép toán cho phép**, **cách biến đổi trạng thái** và đôi khi **chi phí của mỗi phép toán**. Máy Turing, máy thanh ghi (RAM model), ôtômát hữu hạn và mạch Boolean là các ví dụ, mỗi mô hình thích hợp với những câu hỏi khác nhau.

Ví dụ với thuật toán Euclid:

- Thuật toán nói “thay cặp \((a,b)\) bằng \((b,a\bmod b)\) cho đến khi \(b=0\)”.
- Chương trình Python quyết định cách viết vòng lặp, kiểm tra kiểu dữ liệu và trả kết quả.
- Trình thông dịch/runtime, hệ điều hành và phần cứng phối hợp để các thao tác thực sự diễn ra.
- Mô hình chi phí có thể coi một phép lấy dư là **một bước**, hoặc tính chi phí theo số bit của các số nguyên.

Đổi **mô hình chi phí** có thể làm phân tích thời gian khác đi; điều đó không có nghĩa thuật toán toán học đã đổi.

## 3. Thuật toán là phương pháp, chưa phải một tệp mã nguồn

Trong cách hiểu nhập môn, thuật toán là một **quy trình có các bước xác định rõ**, nhận dữ liệu thuộc miền đầu vào và tạo kết quả theo đặc tả. Với thuật toán giải bài toán trên mọi đầu vào hợp lệ, ta còn yêu cầu **kết thúc sau hữu hạn bước**.

Những thuộc tính cần xem xét:

1. **Đầu vào, đầu ra:** mỗi bước xử lý loại thông tin nào, trả về cái gì?
2. **Tính xác định của quy tắc:** từ trạng thái hiện tại có thể biết bước tiếp theo hợp lệ là gì.
3. **Tính hữu hạn của mô tả:** quy tắc phải được mô tả đủ ngắn gọn, rõ ràng để áp dụng.
4. **Tính đúng đắn:** kết quả thỏa đặc tả trên mọi đầu vào hợp lệ.
5. **Tính dừng:** quy trình hoàn tất, nếu bài toán và đặc tả yêu cầu một kết quả cuối cùng.
6. **Chi phí:** quy trình có thể dùng bao nhiêu phép toán, bộ nhớ hoặc tài nguyên.

**Lưu ý về tính dừng:** một *chương trình* có thể chủ ý chạy mãi, chẳng hạn máy chủ phục vụ yêu cầu liên tục. Không nên kết luận “chương trình không dừng là không phải chương trình”; tính dừng cần đánh giá cho **tác vụ có đặc tả kết thúc**, hoặc cho từng yêu cầu cụ thể.

Thuật toán có thể được diễn đạt bằng lời tự nhiên chính xác, **mã giả**, sơ đồ luồng, hệ phương trình hoặc một ngôn ngữ hình thức. Không phải thuật toán nào cũng gắn với Python, Java, C++ hay một dòng CPU cụ thể.

### 3.1. Mã giả của thuật toán Euclid

~~~text
EUCLID(a, b)
  Điều kiện: a >= 0, b >= 0, a + b > 0
  Trong khi b != 0:
      r <- a mod b
      a <- b
      b <- r
  Trả về a
~~~

Đây là **mô tả thuật toán**, chưa phải chương trình hoàn chỉnh trong một ngôn ngữ cụ thể. Nó cố ý bỏ các chi tiết như cú pháp ngoại lệ, cách phân bổ biến, kiểu số nguyên của runtime và cách in kết quả.

### 3.2. Truy vết trên một đầu vào

Tìm \(\gcd(48,18)\). Mỗi vòng lặp tính \(r=a\bmod b\), rồi cập nhật \((a,b)\leftarrow(b,r)\):

| Trạng thái trước bước | \(a\) | \(b\) | \(r=a\bmod b\) | Trạng thái sau bước |
|---|---:|---:|---:|---|
| 1 | 48 | 18 | 12 | (18, 12) |
| 2 | 18 | 12 | 6 | (12, 6) |
| 3 | 12 | 6 | 0 | (6, 0) |

Khi \(b=0\), kết quả là **6**. Chương trình chưa cần chạy để ta kiểm tra bằng tay rằng 6 chia hết cả 48 và 18, còn ước chung dương lớn hơn 6 không tồn tại.

### 3.3. Vì sao thuật toán đúng?

Với \(b>0\), phép chia có dư cho:

\[
a=qb+r,\qquad 0\le r<b.
\]

Một số \(d\) chia hết cả \(a,b\) khi và chỉ khi nó chia hết cả \(b,r=a-qb\). Do đó:

\[
\gcd(a,b)=\gcd(b,a\bmod b).
\]

Đây là **bất biến quan trọng**: thay cặp \((a,b)\) bằng \((b,a\bmod b)\) **không đổi ƯCLN**.

Mỗi khi \(b>0\), số dư mới \(r\) thỏa \(0\le r<b\). Vì \(b\) là số nguyên không âm giảm nghiêm ngặt qua những vòng liên tiếp có lấy dư, không thể giảm vô hạn mà vẫn dương. Cuối cùng \(b=0\); lúc đó \(\gcd(a,0)=a\) với \(a>0\). Thuật toán vừa **duy trì điều đúng**, vừa **có lý do để dừng**.

Đây là lập luận về **thuật toán trừu tượng**, chưa nói một chương trình cụ thể có sai kiểu, tràn số, lỗi dữ liệu hay lỗi hệ thống hay không.

## 4. Chương trình là cách hiện thực quy tắc để có thể chạy

Một chương trình biểu diễn các chỉ dẫn, dữ liệu và quy ước sử dụng một **ngôn ngữ/môi trường thực thi**. Chương trình có thể triển khai một hay nhiều thuật toán, đồng thời còn chứa:

- Kiểm tra và chuyển đổi đầu vào.
- Giao diện người dùng, đọc/ghi tệp, gọi dịch vụ mạng.
- Xử lý lỗi, ghi log, cấu hình và quản lý tài nguyên.
- Đóng gói thành thư viện, ứng dụng, dịch vụ hoặc chương trình nhúng.

Các phần này rất quan trọng trong sản phẩm, nhưng không phải mọi bước trong đó đều thuộc **thuật toán cốt lõi** đang được phân tích.

### 4.1. Một cài đặt Python của thuật toán Euclid

~~~python
def gcd_euclid(a: int, b: int) -> int:
    """ƯCLN của hai số nguyên không âm, không đồng thời bằng 0."""
    if type(a) is not int or type(b) is not int:
        raise TypeError("a and b must be integers")
    if a < 0 or b < 0 or (a == 0 and b == 0):
        raise ValueError("expected nonnegative a, b, not both zero")

    while b != 0:
        a, b = b, a % b
    return a


assert gcd_euclid(48, 18) == 6
assert gcd_euclid(18, 48) == 6
assert gcd_euclid(7, 0) == 7
assert gcd_euclid(0, 7) == 7
~~~

Trong Python, biểu thức `a, b = b, a % b` tính các biểu thức ở vế phải trước khi gán lại hai biến; nhờ đó, phép chia lấy dư sử dụng đúng `a,b` **của vòng lặp hiện tại**. Nếu tự thay thành hai lệnh gán riêng theo thứ tự sai, chương trình có thể không còn hiện thực thuật toán Euclid.

Các kiểm tra đầu vào và loại ngoại lệ trong ví dụ là **quyết định thiết kế của hàm Python này**. Đặc tả ở mục 1 chỉ quy định **miền hợp lệ**; khi xây dựng một API thực tế, ta cần bổ sung hợp đồng lỗi rõ ràng và thống nhất với lớp gọi hàm.

### 4.2. Cùng thuật toán, một hình thức triển khai khác

~~~python
def gcd_euclid_recursive(a: int, b: int) -> int:
    """Chỉ nhận a, b nguyên không âm, không đồng thời bằng 0."""
    if b == 0:
        return a
    return gcd_euclid_recursive(b, a % b)
~~~

Hai đoạn mã áp dụng **cùng quy tắc Euclid**. Khác biệt là cách điều khiển:

- Bản **lặp** dùng `while` và cập nhật biến.
- Bản **đệ quy** gọi lại hàm và dựa vào ngăn xếp lời gọi.

Với cùng đầu vào hợp lệ, chúng nhằm tính cùng một ƯCLN, nhưng cách dùng bộ nhớ và cách xử lý giới hạn độ sâu lời gọi có thể khác nhau. Bản đệ quy ở đây cố ý **không lặp lại** lớp kiểm tra đầu vào; người gọi phải tuân thủ tiền điều kiện ghi trong docstring.

**Hai chương trình khác nhau không nhất thiết là hai thuật toán khác nhau.** Còn nếu thay Euclid bằng phương pháp thử từng ước, đó là thay **phương pháp** giải bài toán.

### 4.3. Chương trình, tệp mã và tiến trình

Cần phân biệt thêm:

| Tên gọi | Vai trò |
|---|---|
| **Mã nguồn** | Văn bản và cấu trúc chương trình do lập trình viên viết |
| **Mã máy / bytecode** | Biểu diễn phù hợp với CPU hoặc một máy ảo/runtime cụ thể |
| **Chương trình** | Các chỉ dẫn và dữ liệu được tổ chức để thực hiện công việc |
| **Tiến trình** (*process*) | Một thực thể đang được hệ điều hành quản lý trong quá trình chạy, có trạng thái và tài nguyên |
| **Luồng** (*thread*) | Dòng thực thi trong một tiến trình, có thể chia sẻ bộ nhớ tiến trình |

Một tệp chương trình có thể được chạy **nhiều lần** và tạo **nhiều tiến trình khác nhau**; các tiến trình có thể nhận đầu vào, trạng thái bộ nhớ và điều kiện môi trường khác nhau. **Chương trình tĩnh không đồng nghĩa với lần thực thi cụ thể**.

## 5. Thiết bị tính toán là hệ thống vật lý thực hiện phép biến đổi thông tin

Một **thiết bị tính toán** là hệ thống vật lý có khả năng thực hiện những phép toán và thay đổi trạng thái theo thiết kế của nó. Trong máy tính đa dụng, những thành phần thường gặp gồm:

| Thành phần | Vai trò thường gặp |
|---|---|
| **CPU** | Thực thi các chỉ lệnh máy, tính toán và điều khiển |
| **RAM** | Lưu dữ liệu và trạng thái chương trình cần truy cập trong khi chạy |
| **Bộ nhớ lưu trữ** | Giữ dữ liệu, tệp, chương trình lâu dài theo khả năng của thiết bị |
| **Thiết bị I/O** | Nhận dữ liệu và đưa kết quả ra ngoài: bàn phím, màn hình, cảm biến, thiết bị mạng... |
| **Bus, bộ điều khiển, bộ nhớ đệm** | Hỗ trợ truyền, lưu tạm và phối hợp truy cập thông tin |

Một smartphone, máy chủ và vi điều khiển đều có thể là thiết bị tính toán, nhưng khác về tập lệnh, dung lượng bộ nhớ, năng lượng, ngoại vi và hệ điều hành/runtime. GPU, FPGA và mạch số chuyên dụng cũng thực hiện tính toán, dù **cách lập trình** và khả năng linh hoạt không giống CPU đa dụng.

Một thiết bị tính toán **không bắt buộc phải chạy chương trình được lưu trữ như laptop**. Mạch số tổ hợp cố định có thể tính đầu ra từ tín hiệu vào; một thiết bị chuyên dụng có thể hiện thực một chức năng bằng phần cứng. Ngược lại, cùng một CPU có thể thực thi nhiều chương trình khác nhau theo yêu cầu.

### 5.1. Từ mã nguồn đến chuyển trạng thái vật lý

Luồng khái niệm thường gặp đối với một ứng dụng là:

~~~text
BÀI TOÁN + ĐẶC TẢ
        │
        ▼
     THUẬT TOÁN
        │   chọn cấu trúc dữ liệu, mô tả bước xử lý
        ▼
  CHƯƠNG TRÌNH / MÃ NGUỒN
        │   biên dịch, thông dịch, JIT... tùy môi trường
        ▼
  CHỈ DẪN ĐƯỢC THỰC THI
        │   runtime, hệ điều hành, thư viện, thiết bị
        ▼
  TRẠNG THÁI THẬT CỦA MÁY
        │   thanh ghi, bộ nhớ, I/O, thời gian
        ▼
       KẾT QUẢ
        │
        └── so sánh với ĐẶC TẢ
~~~

Sơ đồ mô tả **các tầng khái niệm**, không phải đường đi bắt buộc theo đúng số bước của mọi hệ thống. Có chương trình được biên dịch trước, có chương trình được thông dịch, có máy ảo, có hệ thống nhúng không dùng hệ điều hành đa dụng và có phần cứng chuyên dụng thực hiện trực tiếp một phần thuật toán.

### 5.2. Một dòng mã nguồn không đồng nghĩa một lệnh CPU

Ví dụ `a % b` có thể trông là một phép toán trong mã nguồn. Khi chạy thực tế, môi trường có thể phải kiểm tra kiểu dữ liệu, chọn cách xử lý số nguyên, thực hiện nhiều chỉ lệnh máy và xử lý các trường hợp ngoại lệ.

Ngược lại, một chỉ lệnh máy có thể thực hiện nhiều thao tác ở mức bit. Vì thế **đếm dòng mã không phải cách đáng tin cậy để suy ra thời gian hoặc số lệnh CPU**.

Ở mức trừu tượng của thuật toán Euclid, ta có thể tính “một phép chia lấy dư” là một bước. Ở mức thực thi, chi phí của phép ấy còn tùy kích thước số, tập lệnh, runtime, bộ nhớ và điều kiện thiết bị.

## 6. Mô hình tính toán khác thiết bị thật ở đâu?

Mô hình tính toán cho phép ta **đặt giả định rõ ràng** để suy luận về điều một quy trình có thể làm và chi phí phải bỏ ra.

### 6.1. Một số mô hình tiêu biểu

| Mô hình | Đặc điểm khái quát | Phù hợp khi học |
|---|---|---|
| **Ôtômát hữu hạn** (*finite automaton*) | Có số trạng thái hữu hạn; nhận ký hiệu và chuyển trạng thái | Bộ nhận dạng chuỗi, giao thức đơn giản, trạng thái |
| **Máy Turing** | Có bộ điều khiển hữu hạn và băng nhớ lý tưởng có thể mở rộng không giới hạn | Khả năng tính toán, bài toán quyết định, giới hạn tính được |
| **Máy RAM / máy thanh ghi trừu tượng** | Truy cập các ô nhớ đánh địa chỉ và thực hiện phép toán cơ bản theo mô hình | Phân tích thuật toán và cấu trúc dữ liệu |
| **Mạch Boolean** | Các cổng logic kết nối thành mạch biến đổi bit | Phần cứng số, phép toán logic, độ sâu mạch |

Các mô hình **không chỉ khác tên gọi**; chúng khác về dạng trạng thái, phép toán và tài nguyên lý tưởng hóa. Ví dụ, máy Turing lý thuyết có bộ nhớ tiềm năng không bị giới hạn bởi một dung lượng RAM vật lý cố định. Thiết bị thật luôn chịu giới hạn vật lý về bộ nhớ, thời gian và năng lượng.

### 6.2. Hai câu hỏi khác nhau: “có tính được không?” và “tốn bao nhiêu?”

**Khả năng tính được** (*computability*) hỏi liệu tồn tại một thủ tục tính kết quả theo quy tắc cho trước hay không, dưới một mô hình tính toán. **Độ phức tạp tính toán** hỏi thủ tục cần bao nhiêu tài nguyên khi kích thước đầu vào tăng.

Ví dụ:

- Bài toán ƯCLN của hai số nguyên không âm trong miền đã nêu **tính được** bằng Euclid.
- Một thuật toán có thể tính đúng nhưng **rất chậm** trên đầu vào lớn.
- Có những câu hỏi tổng quát về hành vi của chương trình mà **không tồn tại thuật toán giải đúng cho mọi chương trình và mọi đầu vào**, tiêu biểu là **bài toán dừng** (*halting problem*) trong mô hình máy Turing.

Sự tồn tại của giới hạn tính được không có nghĩa một máy cụ thể bị “hỏng”. Đó là giới hạn lý thuyết đối với **một lớp bài toán và một mô hình**.

### 6.3. Giả định chi phí một đơn vị và chi phí theo bit

Trong mô hình phân tích đơn giản, phép cộng, so sánh hoặc lấy dư có thể được xem là **một phép toán cơ bản**. Điều này hữu ích khi các giá trị nằm trong kiểu nguyên có độ rộng cố định và thao tác được coi là hằng số.

Nhưng số nguyên tùy ý lớn có thể chứa hàng triệu bit. Phép cộng hay chia lấy dư trên các số ấy không nhất thiết tốn cùng thời gian với số 8 bit. Khi phân tích nghiêm ngặt, có thể phải tính **độ dài bit của toán hạng** và thuật toán số học dùng để thực hiện phép toán.

Do đó, với \(a,b>0\), ta có thể phát biểu cận \(O(1+\log\min(a,b))\) cho **số lần lấy dư** trong Euclid; cách viết này vẫn có nghĩa khi số nhỏ hơn bằng 1. Đây là cận về **số vòng lặp**, chưa phải công thức thời gian thực thi tính đến chi phí từng phép chia số lớn. Trường hợp một số đầu vào bằng 0 cần xét riêng; không viết \(\log 0\).

## 7. Một bài toán có thể có nhiều thuật toán

Xét bài toán sắp xếp \(n\) phần tử theo thứ tự tăng dần.

| Thuật toán | Ý tưởng cốt lõi | Độ phức tạp thời gian thường nêu |
|---|---|---|
| **Sắp xếp chèn** (*insertion sort*) | Lần lượt chèn phần tử vào đoạn đầu đã sắp xếp | Tệ nhất \(\Theta(n^2)\); gần tuyến tính trên dữ liệu đã có thứ tự phù hợp |
| **Sắp xếp trộn** (*merge sort*) | Chia đôi, sắp xếp từng nửa và trộn | \(\Theta(n\log n)\) với cách cài đặt chuẩn |
| **Sắp xếp nhanh** (*quicksort*) | Chọn chốt, phân hoạch và đệ quy | Kỳ vọng thường \(O(n\log n)\) với giả định phù hợp; trường hợp xấu \(\Theta(n^2)\) |

Ba cách có thể tạo **cùng một dãy kết quả** nhưng khác cách tổ chức phép so sánh và di chuyển phần tử. Đó là **ba thuật toán** khác nhau, ngay cả khi viết bằng cùng một ngôn ngữ và chạy trên cùng một CPU.

Một chương trình sắp xếp thực tế có thể chọn **nhiều thuật toán con** tùy kích thước, dạng dữ liệu hoặc tình trạng bộ nhớ. Do vậy, cũng không có ánh xạ một–một bắt buộc giữa “chương trình” và “thuật toán”.

### 7.1. Cùng thuật toán, nhiều chương trình

Một thuật toán tìm kiếm nhị phân có thể được hiện thực bằng Python, Java, C++ hoặc một mạch số chuyên dụng. Cả những chi tiết sau cũng tạo ra các cách cài đặt khác nhau:

- Dùng vòng lặp hay đệ quy.
- Dùng mảng liên tiếp hay một giao diện truy cập dữ liệu khác.
- Xử lý chỉ số bằng số nguyên 32 bit, 64 bit hoặc số nguyên lớn.
- Trả về vị trí đầu tiên, một vị trí bất kỳ hoặc vị trí chèn, **nếu đặc tả khác nhau**.

Điểm cuối quan trọng: thay đổi **hợp đồng kết quả** có thể làm bài toán hoặc yêu cầu khác đi; không nên tuyên bố hai chương trình “cài đặt cùng thuật toán” chỉ vì đều có tên `binary_search`.

### 7.2. Cùng chương trình, nhiều thiết bị

Một chương trình có thể chạy trên laptop hoặc máy chủ nếu runtime, hệ điều hành, kiến trúc và các thư viện tương thích. Trên hai môi trường:

- Kết quả logic trên đầu vào hợp lệ có thể được kỳ vọng giống nhau.
- Thời gian chạy, mức tiêu thụ năng lượng và bộ nhớ có thể khác nhau.
- Hành vi phụ thuộc cấu hình, số thực, phiên bản thư viện, tài nguyên hoặc thiết bị I/O có thể khác nếu chưa được cố định bằng hợp đồng.

Không nên đồng nhất “chạy được ở hai nơi” với “có hiệu năng, độ tin cậy và mọi hành vi quan sát giống hệt”.

## 8. Phân biệt tính đúng đắn ở ba tầng

Khi kết quả sai, cần biết **tầng nào đang sai** thay vì gọi chung là “thuật toán hỏng”.

| Tầng | Câu hỏi kiểm tra | Ví dụ lỗi |
|---|---|---|
| **Đặc tả/thuật toán** | Phương pháp có giải đúng vấn đề đã nêu cho mọi đầu vào hợp lệ không? | Dùng tìm kiếm nhị phân trên dãy chưa sắp xếp nhưng bỏ qua tiền điều kiện |
| **Triển khai/chương trình** | Mã có hiện thực đúng phương pháp và xử lý đúng kiểu dữ liệu không? | Gán biến theo thứ tự sai trong Euclid |
| **Thực thi/môi trường** | Hệ thống có đủ tài nguyên, nhận đúng dữ liệu, vận hành ổn định không? | Hết bộ nhớ, mất kết nối CSDL, đứt mạng |

Ngoài ra, **đặc tả có thể sai hoặc thiếu**: chương trình xử lý hoàn toàn đúng theo yêu cầu cũ nhưng không đáp ứng nhu cầu người dùng mới. Đó là vấn đề xác định yêu cầu, không thể sửa chỉ bằng tăng tốc thuật toán.

### 8.1. Một ví dụ lỗi triển khai thuật toán Euclid

~~~python
def wrong_gcd(a, b):
    while b != 0:
        a = b
        b = a % b    # Sai: a đã bị gán thành b.
    return a
~~~

Với `a=48, b=18`, sau lệnh `a=b` thì `a` đã là 18, do đó `a % b` bằng **0** và hàm trả 18. **Quy tắc Euclid đúng**, nhưng **chương trình này sai** vì phá vỡ yêu cầu tính số dư từ cặp \((a,b)\) cũ.

Một phiên bản đúng có thể giữ biến trung gian:

~~~python
def gcd_with_temp(a, b):
    while b != 0:
        remainder = a % b
        a = b
        b = remainder
    return a
~~~

Ví dụ này cho thấy tại sao kiểm thử chương trình bằng đầu vào cụ thể và chứng minh bất biến cho thuật toán **bổ sung cho nhau**: một bên phát hiện lỗi triển khai, bên kia cho biết quy tắc nào cần được giữ.

### 8.2. Kiểm thử chưa thay thế chứng minh, chứng minh chưa thay thế kiểm thử

- **Chứng minh thuật toán** giúp khẳng định quy tắc trừu tượng đúng trên cả miền đã xác định, nếu chứng minh hợp lệ.
- **Kiểm thử chương trình** giúp phát hiện lỗi cài đặt, xử lý đầu vào và tương tác thực tế; vài ca thử không bảo đảm mọi đầu vào đều đúng.
- **Đánh giá hệ thống** xem xét độ trễ, tải, tài nguyên, lỗi mạng, khôi phục và tính nhất quán theo điều kiện vận hành.

Một thuật toán đã được chứng minh đúng vẫn có thể bị cài đặt sai. Ngược lại, chương trình chạy đúng trên 10 ví dụ không chứng minh phương pháp giải đúng cho mọi đầu vào.

## 9. Chạy một chương trình gồm những gì?

Để hiểu một lần gọi `gcd_euclid(48, 18)`, ta phải phân biệt các tầng:

1. **Mã nguồn:** hàm Python ghi quy tắc và hợp đồng đầu vào.
2. **Môi trường thực thi:** Python runtime đánh giá câu lệnh, quản lý đối tượng và thực hiện các phép toán.
3. **Hệ điều hành:** thông thường tạo/quản lý tiến trình, cấp quyền truy cập tài nguyên và điều phối CPU, bộ nhớ và I/O.
4. **Phần cứng:** CPU, RAM và các thành phần khác thực hiện các thao tác vật lý cần thiết.
5. **Đầu ra quan sát:** giá trị 6 được trả về cho nơi gọi; có thể tiếp tục được lưu, hiển thị hoặc truyền đi.

Đây là hình dung thông dụng cho một ứng dụng Python trên máy đa dụng. Trong một thiết bị nhúng nhỏ, chương trình có thể chạy trực tiếp trên phần cứng mà không có hệ điều hành phổ biến; trong một dịch vụ đám mây, chương trình có thể chạy trong máy ảo hoặc container, thêm các lớp quản lý tài nguyên.

### 9.1. Biên dịch, thông dịch, máy ảo

| Cơ chế | Ý nghĩa khái quát |
|---|---|
| **Biên dịch trước** | Chuyển mã nguồn thành một biểu diễn có thể thực thi trong môi trường đích trước khi chạy |
| **Thông dịch** | Môi trường đọc/đánh giá chỉ dẫn trong quá trình chạy |
| **Bytecode + máy ảo** | Chuyển chương trình sang tập chỉ dẫn trung gian rồi cho runtime thực thi |
| **JIT** (*just-in-time compilation*) | Biên dịch một phần mã trong lúc chương trình chạy |

Đây là **các chiến lược triển khai và thực thi**, không phải sự phân loại cứng thành bốn loại ngôn ngữ tách biệt. Một hệ sinh thái có thể dùng nhiều cơ chế cùng lúc. Chẳng hạn, việc một chương trình được biên dịch không cho biết nó dùng thuật toán sắp xếp nào; còn việc một chương trình được thông dịch không có nghĩa thuật toán của nó kém chính xác.

### 9.2. Tiến trình và luồng có thể thay đổi kết quả quan sát

Nếu chương trình tính một hàm thuần từ một đầu vào cố định, ta mong đợi cùng đầu vào cho cùng kết quả theo hợp đồng. Nhưng một ứng dụng thực có thể đọc **đồng hồ, dữ liệu mạng, tệp thay đổi theo thời gian, trạng thái cơ sở dữ liệu hoặc biến dùng chung của nhiều luồng**.

Ví dụ, hai luồng cùng đọc bộ đếm rồi tăng lên một mà không đồng bộ có thể gây **mất cập nhật**. Điều đó không chứng minh phép cộng số học sai; nó cho thấy **lịch thực thi và việc chia sẻ trạng thái** là một phần của bài toán hệ thống, nằm ngoài mô hình thuật toán cộng hai số độc lập.

## 10. Chi phí thuật toán không đồng nghĩa với thời gian đồng hồ

Khi nói thuật toán có độ phức tạp \(O(n)\) hay \(O(\log n)\), ta đang mô tả **tốc độ tăng của một đại lượng chi phí đã được định nghĩa**, theo kích thước đầu vào \(n\).

Ví dụ:

| Mục tiêu đánh giá | Thước đo | Điều không tự suy ra |
|---|---|---|
| Số bước thuật toán | Số so sánh, phép lấy dư, lượt lặp | Thời gian mili giây trên một máy |
| Thời gian thực thi | Độ trễ hoặc thời gian CPU đo được | Chứng minh thuật toán đúng |
| Dung lượng bộ nhớ | Số ô nhớ/byte sử dụng thêm | Tốc độ chạy chắc chắn nhanh hơn |
| Tương tác I/O | Số lần đọc đĩa, gọi API, truyền gói | Tổng thời gian nếu không biết độ trễ và kích thước |
| Năng lượng | Năng lượng tiêu thụ theo tải và thiết bị | Một thứ tự thuật toán tốt hơn trên mọi phần cứng |

**Lớp tăng trưởng** là công cụ so sánh rất mạnh vì tách các hằng số và chi tiết máy khỏi xu hướng khi đầu vào tăng. Nhưng nó không thay thế đo thực nghiệm khi phải chọn cấu hình sản xuất.

### 10.1. Ví dụ cùng thuật toán trên hai thiết bị

Giả sử cả điện thoại A và máy chủ B đều xử lý một dãy \(n\) phần tử bằng cùng thuật toán quét tuyến tính, đúng **n lượt kiểm tra** trong trường hợp giá trị không xuất hiện. Số lượt kiểm tra giống nhau theo mô hình thuật toán. Nhưng thời gian có thể khác vì:

- Tốc độ và đặc tính CPU khác nhau.
- Dữ liệu có sẵn trong bộ nhớ đệm hay phải lấy từ RAM/đĩa.
- Hệ điều hành xếp lịch, quản lý năng lượng và tài nguyên khác.
- Chương trình được biên dịch, tối ưu hóa hoặc cài đặt khác.
- Tác vụ đo có bao gồm nạp dữ liệu hoặc truyền mạng hay không.

Vì vậy, “thuật toán A cần ít bước hơn” là một nhận định cần chỉ rõ **mô hình bước**, còn “chương trình X nhanh hơn trên thiết bị Y” cần **thử nghiệm có điều kiện và phép đo đáng tin cậy**.

### 10.2. Ví dụ khi giới hạn vật lý thay đổi lời giải khả thi

Một thuật toán tạo ra bảng \(2^n\) phần tử có thể được mô tả bằng mã rất ngắn, nhưng dung lượng lưu kết quả tăng theo hàm mũ. Với \(n\) lớn, thiết bị không có đủ bộ nhớ để chứa bảng. Ta có thể phải đổi thuật toán để xử lý theo luồng, cắt tỉa trường hợp hoặc chỉ tính phần cần thiết.

**Khả năng mô tả một phương pháp trên giấy không bảo đảm khả năng chạy phương pháp ấy với mọi đầu vào trên một thiết bị hữu hạn**.

## 11. Ví dụ hệ thống thực: tính phí và tạo đơn hàng

Giả sử một dịch vụ thương mại điện tử nhận yêu cầu:

> “Với giỏ hàng gồm các món và số lượng, tính tổng tiền; áp dụng giảm giá hợp lệ; lưu đơn hàng và gửi xác nhận”.

Ta có thể phân tách như sau:

| Lớp | Câu hỏi / ví dụ |
|---|---|
| **Đặc tả** | Số lượng có âm không? Giá làm tròn ở bước nào? Mã giảm giá có điều kiện gì? |
| **Thuật toán** | Duyệt từng dòng hàng, cộng `price × quantity`, áp dụng quy tắc giảm giá |
| **Chương trình** | Hàm tính tiền; API HTTP; mã kiểm tra dữ liệu; mã truy cập CSDL; xử lý lỗi |
| **Lần thực thi** | Yêu cầu cụ thể lúc 10:00 có giỏ hàng, dữ liệu khuyến mại và trạng thái tồn kho xác định |
| **Thiết bị** | Máy chủ CPU/RAM/đĩa chạy dịch vụ, thiết bị người dùng, hệ thống mạng |
| **Mô hình tính toán** | Đếm phép cộng/nhân, mô hình truy cập bộ nhớ hoặc mô hình giao dịch phân tán |

Ngay cả khi thuật toán cộng tiền đúng, đơn hàng vẫn có thể sai vì:

- **Lỗi đặc tả:** yêu cầu không nói rõ cách làm tròn tiền.
- **Lỗi triển khai:** mã cộng nhầm số lượng hoặc dùng kiểu số không phù hợp.
- **Lỗi dữ liệu:** bảng giá bị cập nhật giữa các bước và chương trình không có ảnh chụp dữ liệu nhất quán.
- **Lỗi hệ thống:** CSDL mất kết nối, ghi đơn thành công nhưng phản hồi mạng bị mất.
- **Lỗi tích hợp:** yêu cầu được gửi lại sau timeout nhưng không có cơ chế chống tạo trùng theo hợp đồng.

Những lỗi này có cách xử lý khác nhau. Dùng thuật toán tính tổng nhanh hơn **không sửa được lỗi giao dịch tạo trùng**; tăng CPU **không giải quyết được quy tắc làm tròn thiếu rõ ràng**.

### 11.1. Kết nối với cơ sở dữ liệu

Nếu hàm quét \(n\) món hàng, phần tính tổng đơn giản thường đếm được \(O(n)\) lần xử lý dòng. Nhưng truy vấn cơ sở dữ liệu để lấy giá và lưu đơn có thể chịu chi phí I/O, chỉ mục, khóa, giao dịch và độ trễ mạng.

Một hệ quản trị có thể thay kế hoạch thực thi truy vấn mà **không làm thay đổi đặc tả nghiệp vụ**. Khi phân tích hiệu năng, cần phân biệt **chi phí thuật toán ở lớp ứng dụng** và **chi phí truy vấn ở lớp CSDL**.

### 11.2. Kết nối với mạng

Nếu kết quả tính toán được trả qua HTTP, thời gian phản hồi bao gồm cả truyền mạng và xử lý máy chủ. Hai chương trình chạy cùng thuật toán có thể cho **kết quả số học giống nhau** nhưng độ trễ khác do vị trí máy chủ, tải và kết nối.

Để so sánh có cơ sở, hãy cố định đầu vào và mô tả ranh giới phép đo: chỉ thời gian trong hàm tính tiền, toàn bộ xử lý API hay thời gian từ lúc thiết bị gửi yêu cầu đến khi nhận được trả lời.

## 12. Có thể học và sử dụng thuật toán mà không có máy tính?

**Có.** Một người dùng giấy bút để thực hiện thuật toán Euclid là đang **thi hành các bước của thuật toán**, dù không có CPU điện tử. Quy trình chia lấy dư là độc lập về mặt toán học với phương tiện thực hiện.

Ngược lại, một mạch cộng số nhị phân thực hiện phép cộng bằng cổng logic, dù người dùng không thấy chương trình Python hay một tệp thực thi. Điều đó chứng tỏ **tính toán không đồng nghĩa tuyệt đối với “chạy chương trình trên máy đa dụng”**.

Tuy vậy, việc hai cách làm cùng cho kết quả trên một vài ví dụ **chưa chứng minh** chúng cùng thuật toán hoặc cùng mô hình tính toán. Cần xem các bước xử lý, miền đầu vào, tính đúng đắn và tài nguyên yêu cầu.

### 12.1. Một vấn đề có thể dùng nhiều mức trừu tượng

Với thao tác **cộng hai số**:

- Ở mức toán học: phép cộng được xác định bằng các quy tắc số học.
- Ở mức thuật toán: có thể dùng phép cộng theo cột với nhớ khi làm bằng tay.
- Ở mức chương trình: biểu thức `x + y` hoặc một hàm cộng các mảng chữ số.
- Ở mức CPU: các chỉ lệnh và mạch số hỗ trợ xử lý giá trị.
- Ở mức vật lý: chuyển trạng thái điện của transistor và các thành phần điện tử.

Không mức nào có thể tự thay thế tất cả mức còn lại. Giải thích phép cộng ở mức transistor thường quá chi tiết nếu câu hỏi chỉ là **tính đúng của thuật toán cộng theo cột**; còn chỉ dùng công thức toán học là chưa đủ nếu câu hỏi là **tràn số trên vi điều khiển 8 bit**.

## 13. Những nhầm lẫn thường gặp

| Nhầm lẫn | Điều cần sửa |
|---|---|
| “Thuật toán chính là mã nguồn.” | Thuật toán là quy tắc trừu tượng; mã nguồn là một cách hiện thực quy tắc |
| “Mỗi bài toán chỉ có một thuật toán.” | Nhiều thuật toán khác nhau có thể thỏa cùng đặc tả |
| “Hai chương trình khác nhau luôn là hai thuật toán.” | Chúng có thể viết khác nhau nhưng dùng cùng phương pháp |
| “Một chương trình chỉ có một thuật toán.” | Ứng dụng thường kết hợp nhiều thuật toán và phần xử lý hệ thống |
| “Máy tính nhanh hơn nghĩa là thuật toán tốt hơn.” | Phải tách độ phức tạp của phương pháp khỏi đặc tính thiết bị |
| “Chạy đúng vài ca là thuật toán đã được chứng minh đúng.” | Kiểm thử hữu hạn có thể bỏ sót đầu vào khác |
| “Chứng minh thuật toán đúng thì chương trình chắc chắn không lỗi.” | Mã có thể triển khai sai, dữ liệu hoặc môi trường có thể bất thường |
| “Mỗi dòng mã là một lệnh CPU.” | Có nhiều tầng biên dịch, runtime và thực thi |
| “Mọi chương trình đều phải kết thúc.” | Dịch vụ và tác vụ tương tác có thể chủ ý chạy lâu dài |
| “Có thể chạy trên máy thật nên mọi kích thước đầu vào đều giải được.” | Thiết bị có bộ nhớ, thời gian và năng lượng hữu hạn |
| “Ký hiệu O tự nó là thời gian chạy thực tế.” | O chặn một hàm chi phí theo mô hình đã chọn |
| “Máy Turing là một thiết bị phần cứng thông thường.” | Máy Turing là mô hình toán học lý tưởng hóa |

## 14. Quy trình phân tích một hệ thống từ ý tưởng đến thực thi

Khi được giao xây dựng một chức năng, có thể đi theo thứ tự:

1. **Phát biểu bài toán:** cần giải quyết nhu cầu nào?
2. **Đặc tả rõ ràng:** đầu vào/đầu ra, trường hợp biên, điều kiện lỗi và tính chất cần bảo đảm.
3. **Chọn thuật toán:** xem tính đúng đắn, tính dừng, dữ liệu phù hợp, độ phức tạp và đánh đổi.
4. **Thiết kế cấu trúc dữ liệu:** cách biểu diễn thông tin ảnh hưởng khả năng truy cập và chi phí.
5. **Cài đặt chương trình:** dùng ngôn ngữ, thư viện và môi trường phù hợp với thiết bị đích.
6. **Kiểm thử và kiểm chứng:** so sánh kết quả với đặc tả; kiểm tra cả ca biên và lỗi cài đặt.
7. **Đo trên môi trường thật:** thời gian, RAM, I/O, năng lượng và khả năng chịu lỗi khi cần.
8. **Điều chỉnh ở đúng tầng:** thay thuật toán nếu bậc tăng trưởng là nút thắt; tối ưu mã hoặc môi trường nếu chi phí triển khai mới là nguyên nhân; sửa đặc tả nếu yêu cầu chưa đúng.

Quy trình này không phải một đường thẳng cố định: kết quả đo hoặc kiểm thử có thể buộc ta quay lại điều chỉnh đặc tả, thuật toán hay lựa chọn cấu trúc dữ liệu.

## 15. Bài tập vận dụng

**Bài 1 — Phân loại.** Với tác vụ tìm số lớn nhất trong một danh sách: “tìm số lớn nhất”, “duyệt và giữ giá trị lớn nhất hiện có”, “hàm Python dùng `for`”, “laptop đang chạy hàm” tương ứng với những khái niệm nào?

**Bài 2 — Cùng thuật toán.** Hai hàm tính ƯCLN, một hàm dùng vòng lặp và một hàm dùng đệ quy, đều lặp quy tắc \((a,b)\mapsto(b,a\bmod b)\). Chúng có nhất thiết là hai thuật toán khác nhau không? Nêu hai khác biệt thực thi có thể xảy ra.

**Bài 3 — Lỗi thuật toán hay triển khai?** Trong ví dụ `wrong_gcd`, vì sao `wrong_gcd(48,18)` trả 18? Lỗi này thuộc tầng nào? Hãy sửa bằng một biến tạm.

**Bài 4 — Đặc tả còn thiếu.** Chương trình tìm kiếm trả vị trí 3 khi một giá trị xuất hiện ở các vị trí 1, 3 và 5. Có phải chương trình sai không? Cần biết thêm điều gì từ đặc tả?

**Bài 5 — Đếm bước khác đo thời gian.** Một thuật toán thực hiện 100 phép so sánh trên máy A và máy B; máy A chạy nhanh hơn B. Có mâu thuẫn với việc “số bước thuật toán bằng nhau” không? Hãy nêu ba yếu tố có thể ảnh hưởng thời gian.

**Bài 6 — Tính đúng và tài nguyên.** Một chương trình liệt kê toàn bộ \(2^n\) tập con của tập \(n\) phần tử. Nó tạo ra đúng kết quả cho \(n=5\), nhưng hết bộ nhớ ở \(n=30\). Điều này khẳng định hoặc bác bỏ điều gì về thuật toán và thiết bị?

**Bài 7 — Mô hình tính toán.** Hãy giải thích vì sao máy Turing lý thuyết không thể được đồng nhất với laptop của bạn, dù cả hai đều dùng để diễn đạt ý tưởng tính toán.

**Bài 8 — CSDL và mạng.** API tạo đơn hàng tính tổng tiền đúng nhưng nhận phản hồi timeout và người dùng gửi lại, dẫn đến hai đơn giống nhau. Đây có nhất thiết là lỗi thuật toán cộng tiền không? Bạn cần kiểm tra những tầng nào?

**Bài 9 — Nhiều thuật toán cho một bài toán.** Hãy nêu hai thuật toán sắp xếp và so sánh ngắn trường hợp nào có độ phức tạp \(n^2\), trường hợp nào thường \(n\log n\). Điều gì vẫn phải kiểm tra trước khi chọn thuật toán trong hệ thống thật?

**Bài 10 — Viết mô hình phân tích.** Với đoạn mã duyệt một mảng để tìm giá trị lớn nhất, hãy nêu: miền đầu vào, tiền điều kiện, một bất biến có thể dùng để chứng minh đúng, số lần xét phần tử và lý do không suy ra thời gian mili giây chỉ từ số lần ấy.

### Gợi ý và lời giải

1. “Tìm số lớn nhất” là **bài toán**; “duyệt và giữ giá trị lớn nhất” là **thuật toán**; hàm Python là **chương trình**; laptop là **thiết bị tính toán**. Lần chạy cụ thể còn có đầu vào và trạng thái thực thi.
2. Không nhất thiết: đó có thể là **hai cài đặt của cùng thuật toán**. Bản đệ quy dùng ngăn xếp lời gọi và chịu giới hạn độ sâu của runtime; bản lặp dùng biến cập nhật trong vòng lặp. Chi phí bộ nhớ và overhead lời gọi có thể khác.
3. Sau `a=b`, biến `a` thành 18, rồi `b=a%b=18%18=0`. Hàm trả 18. Đây là **lỗi triển khai**. Sửa bằng `r=a%b; a=b; b=r`.
4. Chưa đủ để kết luận sai. Nếu đặc tả yêu cầu **một vị trí bất kỳ** chứa giá trị thì 3 có thể hợp lệ; nếu yêu cầu **vị trí đầu tiên** thì sai. Phải đọc hợp đồng đầu ra.
5. Không mâu thuẫn. Các yếu tố gồm tập lệnh/CPU, runtime, bộ nhớ đệm, tải hệ điều hành, cách nạp dữ liệu và I/O. Số phép so sánh là **một thước đo trừu tượng**.
6. Với \(n=5\), kết quả đúng trong trường hợp đã thử; \(2^{30}\) tập con rất lớn nên thiết bị hữu hạn có thể hết bộ nhớ. Chưa đủ bằng chứng để kết luận thuật toán sai về toán học; cần xem yêu cầu, mức tiêu thụ bộ nhớ và thiết kế khả thi.
7. Máy Turing là **mô hình toán học** có băng nhớ lý tưởng có thể mở rộng không giới hạn khi cần; laptop có bộ nhớ và các giới hạn phần cứng hữu hạn, thực thi thông qua CPU, RAM, hệ điều hành/runtime.
8. Không nhất thiết. Cần kiểm tra **đặc tả tạo đơn**, hợp đồng thử lại/idempotency, **chương trình và giao dịch CSDL**, xử lý timeout và truyền mạng.
9. Ví dụ sắp xếp chèn có trường hợp xấu nhất \(\Theta(n^2)\); sắp xếp trộn chuẩn có \(\Theta(n\log n)\). Còn phải xét dữ liệu, bộ nhớ, tính ổn định nếu cần, chi phí truy cập, ràng buộc môi trường và việc triển khai.
10. Miền ví dụ: danh sách **không rỗng** gồm các số có thể so sánh; bất biến: sau khi duyệt \(k\) phần tử, biến `best` là giá trị lớn nhất trong \(k\) phần tử ấy; số phần tử được xem là \(n\), số so sánh giá trị có thể là \(n-1\) nếu khởi tạo bằng phần tử đầu. Thời gian thực tế còn phụ thuộc phép so sánh, bộ nhớ và thiết bị.

## 16. Checklist tự đánh giá

- [ ] Tôi có thể tách **bài toán** khỏi **đặc tả** và **thuật toán**.
- [ ] Tôi hiểu một **chương trình** là cài đặt trong môi trường thực thi, còn **tiến trình** là một lần chạy được hệ thống quản lý.
- [ ] Tôi diễn đạt được cùng một thuật toán bằng mã giả và mã nguồn cụ thể.
- [ ] Tôi phân biệt **thiết bị vật lý** với **mô hình tính toán** trừu tượng.
- [ ] Tôi biết một bài toán có thể có nhiều thuật toán và một thuật toán có nhiều cách cài đặt.
- [ ] Tôi giải thích được tính đúng đắn của thuật toán Euclid bằng bất biến và điều kiện dừng.
- [ ] Tôi phân biệt lỗi **yêu cầu**, **thuật toán**, **triển khai**, **dữ liệu** và **vận hành**.
- [ ] Tôi không dùng số dòng mã để suy ra chính xác số lệnh máy hoặc thời gian chạy.
- [ ] Tôi biết ký hiệu độ phức tạp phụ thuộc **mô hình chi phí**, còn hiệu năng thật cần phép đo.
- [ ] Tôi thấy được giới hạn thiết bị hữu hạn và lý do phải tính cả bộ nhớ, năng lượng và I/O.
- [ ] Tôi liên hệ được các tầng với ứng dụng có hệ điều hành, mạng và cơ sở dữ liệu.

**Điểm cốt lõi:** **thuật toán** trả lời *giải như thế nào*; **chương trình** trả lời *diễn đạt các bước ấy để môi trường thực thi ra sao*; **thiết bị tính toán** trả lời *hệ thống vật lý nào thực hiện công việc*. Cần thêm **đặc tả** để biết kết quả đúng, **mô hình tính toán** để suy luận về các bước và tài nguyên, và **đánh giá thực tế** để biết giải pháp vận hành thế nào trong thế giới hữu hạn.
