# Mệnh đề, giá trị chân lý và phát biểu không phải mệnh đề

Logic mệnh đề là nền tảng để diễn đạt điều kiện, kiểm tra tính đúng sai và lập luận về hành vi của chương trình. Trước khi kết hợp các phát biểu bằng những phép nối logic, cần xác định phát biểu nào thực sự là **mệnh đề**, mệnh đề nhận giá trị chân lý nào và những câu nào không thuộc phạm vi mệnh đề.

Trong khoa học máy tính, một điều kiện như “người dùng đã đăng nhập”, một khẳng định như “mọi phần tử trong mảng đều không âm” hay một thuộc tính như “chương trình kết thúc với đầu vào đã cho” đều có thể được phân tích bằng tư duy mệnh đề. Ngược lại, câu hỏi, lệnh thực thi, biểu thức còn phụ thuộc biến chưa xác định hoặc phát biểu mơ hồ chưa chắc đã là mệnh đề.

Bài học thuộc module **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS**, xây nền tảng toán học cho khoa học máy tính qua logic, tập hợp, quan hệ, hàm, chứng minh, quy nạp và toán rời rạc. Sau bài học, người học có thể:

- Định nghĩa mệnh đề và giải thích hai giá trị chân lý trong logic cổ điển.
- Phân biệt mệnh đề đúng, mệnh đề sai và phát biểu chưa xác định được ngữ cảnh.
- Nhận diện câu hỏi, mệnh lệnh, biểu thức chứa biến tự do và phát biểu mơ hồ không phải mệnh đề.
- Phân biệt việc một mệnh đề có giá trị chân lý với việc con người đã biết hoặc chứng minh được giá trị đó.
- Phân loại các phát biểu thường gặp trong đặc tả, kiểm thử và chương trình máy tính.

## 1. Mệnh đề là gì?

**Mệnh đề** là một phát biểu có nội dung xác định và có thể gán đúng một trong hai giá trị chân lý: **đúng** hoặc **sai** theo logic cổ điển.

Một câu thường được xem là mệnh đề khi thỏa mãn các điều kiện sau:

1. Câu đó đưa ra một khẳng định có thể đánh giá đúng hoặc sai.
2. Nội dung và ngữ cảnh đủ rõ để xác định đang nói về đối tượng, thời điểm và điều kiện nào.
3. Trong cách diễn giải cổ điển, câu đó nhận một giá trị chân lý duy nhất: đúng hoặc sai.

Ví dụ:

- “2 là số chẵn.” là mệnh đề đúng.
- “9 là số nguyên tố.” là mệnh đề sai.
- “Mọi số nguyên đều lớn hơn 0.” là mệnh đề sai, vì tồn tại số nguyên bằng 0 và các số nguyên âm.

Điểm quan trọng là **mệnh đề không bắt buộc phải đúng**. Một phát biểu sai vẫn là mệnh đề, miễn là nó có thể được đánh giá là sai. Nếu chỉ chấp nhận những câu đúng, ta sẽ không thể dùng logic để phát hiện mâu thuẫn, bác bỏ giả thuyết hoặc chứng minh một khẳng định không đúng.

Mệnh đề cũng không nhất thiết phải là một câu trong ngôn ngữ tự nhiên. Ký hiệu toán học như \(2+3=5\), \(n\in\mathbb{N}\) khi \(n\) đã được xác định, hoặc biểu thức logic được diễn giải rõ ràng đều có thể biểu đạt mệnh đề.

## 2. Giá trị chân lý

Trong logic mệnh đề cổ điển, mỗi mệnh đề có một trong hai giá trị:

| Ký hiệu | Tên | Ý nghĩa |
|---|---|---|
| \(T\) hoặc \(1\) | Đúng (True) | Phát biểu phù hợp với sự thật hoặc mô hình đang xét |
| \(F\) hoặc \(0\) | Sai (False) | Phát biểu không phù hợp với sự thật hoặc mô hình đang xét |

Ví dụ, xét hai mệnh đề:

- \(p\): “5 lớn hơn 3.”
- \(q\): “5 là số chẵn.”

Khi đó:

\[
p=T,\qquad q=F.
\]

Ta có thể đặt tên cho một mệnh đề bằng chữ cái như \(p\), \(q\), \(r\). Tên ký hiệu giúp lập luận ngắn gọn hơn mà không cần lặp lại câu chữ. Khi dùng ký hiệu, cần xác định rõ mỗi chữ đại diện cho phát biểu nào.

### 2.1. Giá trị chân lý không phụ thuộc vào cảm nhận

Một phát biểu không trở thành đúng chỉ vì nhiều người tin nó, cũng không trở thành sai chỉ vì chưa có ai kiểm tra. Giá trị chân lý phụ thuộc vào nội dung phát biểu và cách diễn giải, không phụ thuộc vào mức độ tự tin của người nói.

Chẳng hạn:

- “Một tuần có 7 ngày” là mệnh đề đúng theo quy ước lịch thông dụng.
- “Một tuần có 8 ngày” là mệnh đề sai theo cùng quy ước.

Nếu người học chưa biết một phát biểu đúng hay sai, điều đó chỉ phản ánh giới hạn hiểu biết hiện tại. Nó không tự động tạo ra giá trị thứ ba trong logic cổ điển.

### 2.2. Chưa biết giá trị không đồng nghĩa không có giá trị

Cần phân biệt ba trạng thái:

- **Đã xác định đúng:** có bằng chứng hoặc lập luận xác nhận mệnh đề đúng.
- **Đã xác định sai:** có bằng chứng hoặc lập luận bác bỏ mệnh đề.
- **Chưa biết:** hiện chưa đủ thông tin hoặc chưa tìm được cách xác định giá trị.

“Chưa biết” là trạng thái tri thức của người quan sát. Trong logic cổ điển, một mệnh đề đã được xác định nội dung vẫn là đúng hoặc sai, dù người quan sát chưa biết giá trị nào.

Ví dụ, câu “Chương trình P kết thúc khi chạy với đầu vào I” có thể là một mệnh đề nếu chương trình, đầu vào và cách thực thi đã được xác định. Việc ta chưa chạy chương trình hoặc chưa chứng minh được nó kết thúc không làm câu này trở thành câu hỏi hay mệnh lệnh. Nó vẫn là một khẳng định có giá trị chân lý trong mô hình thực thi đã chọn.

## 3. Mệnh đề đơn và ký hiệu hóa phát biểu

Một mệnh đề đơn diễn đạt một khẳng định mà ta đang xem như một đơn vị trong phép phân tích logic. Ta có thể đặt ký hiệu để thuận tiện cho việc tham chiếu.

Ví dụ, trong một hệ thống xác thực:

- \(p\): “Thông tin đăng nhập hợp lệ.”
- \(q\): “Tài khoản chưa bị khóa.”
- \(r\): “Người dùng được cấp quyền truy cập.”

Mỗi ký hiệu đại diện cho một phát biểu cụ thể. Trong một tình huống và thời điểm đã xác định, mỗi phát biểu nhận giá trị đúng hoặc sai.

Ký hiệu hóa giúp tách nội dung phát biểu khỏi cách viết tự nhiên. Sau khi có các mệnh đề thành phần, logic mệnh đề có thể kết hợp chúng bằng các phép nối như phủ định, hội, tuyển và kéo theo. Các phép nối này sẽ được nghiên cứu ở những nội dung tiếp theo.

Cần tránh nhầm ký hiệu mệnh đề với tên biến chương trình. Chữ \(p\) trong một bài toán logic đại diện cho nội dung một phát biểu; biến Boolean trong chương trình có thể lưu giá trị đúng hoặc sai của điều kiện đó tại một trạng thái chạy cụ thể. Hai khái niệm có liên hệ nhưng không hoàn toàn đồng nhất: mệnh đề là nội dung được diễn đạt, còn biến chương trình là một vị trí lưu trữ giá trị.

## 4. Những phát biểu không phải mệnh đề

Không phải câu nào cũng có giá trị chân lý. Một số câu không khẳng định điều gì, một số câu còn thiếu thông tin để xác định nội dung, và một số biểu thức phụ thuộc vào biến chưa được gán giá trị.

### 4.1. Câu hỏi

Câu hỏi dùng để yêu cầu thông tin, không khẳng định một nội dung đúng hoặc sai.

Ví dụ:

- “Máy chủ có đang hoạt động không?”
- “Bạn đã chạy kiểm thử chưa?”
- “Thuật toán này có độ phức tạp bao nhiêu?”

Các câu trên không phải mệnh đề. Chúng có thể được chuyển thành mệnh đề bằng cách đưa ra câu trả lời hoặc viết lại thành khẳng định:

- “Máy chủ đang hoạt động tại thời điểm 10:00 UTC.”
- “Bộ kiểm thử đã chạy thành công.”
- “Thuật toán có thời gian chạy \(O(n\log n)\) trong mô hình đang xét.”

Các câu khẳng định mới có thể được đánh giá đúng hoặc sai khi ngữ cảnh đủ rõ.

### 4.2. Mệnh lệnh và yêu cầu

Mệnh lệnh yêu cầu người khác thực hiện hành động, không mô tả một sự việc để đánh giá đúng sai.

Ví dụ:

- “Khởi động lại máy chủ.”
- “Nhập một số nguyên dương.”
- “Hãy kiểm tra giá trị trả về.”

Đây là chỉ dẫn, không phải mệnh đề. Có thể chuyển chúng thành phát biểu về hành động hoặc trạng thái:

- “Máy chủ đã được khởi động lại.”
- “Giá trị đầu vào là số nguyên dương.”
- “Giá trị trả về đã được kiểm tra.”

Những phát biểu sau có thể nhận giá trị chân lý nếu đối tượng và điều kiện được xác định.

### 4.3. Câu cảm thán, mong muốn hoặc lời chúc

Các câu như “Thật tuyệt!”, “Ước gì chương trình chạy nhanh hơn!” hoặc “Chúc bạn thành công!” thể hiện cảm xúc, mong muốn hay lời chúc. Chúng không trực tiếp khẳng định một sự kiện có thể đánh giá đúng hoặc sai nên không phải mệnh đề trong cách phân tích thông thường.

Một câu cảm thán vẫn có thể chứa một mệnh đề nếu bên trong nó có khẳng định xác định. Khi phân loại, cần xem nội dung được khẳng định, thay vì chỉ nhìn dấu chấm than hoặc hình thức câu.

### 4.4. Biểu thức chứa biến chưa xác định

Xét phát biểu:

\[
x>10.
\]

Nếu chưa biết \(x\) là gì, biểu thức này chưa xác định một mệnh đề cụ thể. Nó là **mệnh đề chứa biến** hay **vị từ** (predicate), có giá trị phụ thuộc vào giá trị được gán cho biến.

Khi gán \(x=15\), ta được:

\[
15>10,
\]

đây là mệnh đề đúng. Khi gán \(x=4\), ta được:

\[
4>10,
\]

đây là mệnh đề sai.

Một vị từ có thể trở thành mệnh đề theo hai cách phổ biến:

- **Gán giá trị cho biến:** thay biến bằng một giá trị cụ thể.
- **Dùng lượng từ:** khẳng định vị từ đúng với mọi phần tử hoặc tồn tại ít nhất một phần tử trong miền xác định.

Ví dụ:

\[
\forall x\in\mathbb{R},\;x^2\geq0
\]

là mệnh đề đúng, vì bình phương của mọi số thực đều không âm.

\[
\exists x\in\mathbb{Z},\;x^2=2
\]

là mệnh đề sai, vì không có số nguyên nào có bình phương bằng 2.

Lượng từ và vị từ sẽ được nghiên cứu sâu hơn trong logic vị từ. Ở đây, điều cần nhớ là một biểu thức còn biến tự do chưa được xác định không tự động là một mệnh đề.

### 4.5. Phát biểu mơ hồ hoặc thiếu ngữ cảnh

Một câu có thể có hình thức khẳng định nhưng chưa biểu đạt một nội dung đủ rõ để đánh giá.

Ví dụ:

- “Hệ thống này rất nhanh.”
- “Dữ liệu gần đây đã được cập nhật.”
- “Máy chủ đang hoạt động.”
- “Thuật toán này tốt hơn.”

Các câu này thiếu một hoặc nhiều yếu tố: nhanh theo tiêu chí nào, gần đây là khoảng thời gian nào, máy chủ nào và tại thời điểm nào, tốt hơn theo độ chính xác hay thời gian chạy.

Ta có thể làm rõ bằng cách quy định tiêu chí và phạm vi:

- “API trả về phản hồi trong không quá 200 ms ở phân vị 95 trên bộ tải kiểm thử T.”
- “Bảng dữ liệu D được cập nhật sau 08:00 UTC ngày 05-12-2026.”
- “Máy chủ S có trạng thái health-check là healthy tại 10:00 UTC.”
- “Thuật toán A thực hiện không quá \(3n^2+2n\) phép so sánh với đầu vào kích thước \(n\).”

Khi nội dung và điều kiện được xác định, các câu này có thể được đánh giá đúng hoặc sai.

Không phải mọi câu phụ thuộc ngữ cảnh đều vĩnh viễn không phải mệnh đề. “Hôm nay trời mưa” có thể biểu đạt một mệnh đề trong một cuộc trò chuyện khi người nói và địa điểm đã rõ. Khi tách câu ra khỏi ngữ cảnh, ta có thể không còn biết nó đang đề cập ngày nào và nơi nào. Vì vậy, cần xem xét ngữ cảnh sử dụng trước khi kết luận.

### 4.6. Phát biểu tự mâu thuẫn hoặc nghịch lý

Một số câu có dạng khẳng định nhưng tạo ra vấn đề khi tự tham chiếu, ví dụ:

“Phát biểu này là sai.”

Nếu giả sử câu đó đúng thì nội dung của nó yêu cầu nó sai; nếu giả sử nó sai thì nội dung lại khiến nó đúng. Đây là một dạng nghịch lý nói dối.

Logic mệnh đề cổ điển giả định mỗi mệnh đề có một giá trị chân lý xác định. Câu tự tham chiếu kiểu trên không được xem như một mệnh đề thông thường có thể gán nhất quán một trong hai giá trị. Khi gặp loại câu này, cần xem xét cách xây dựng ngôn ngữ và quy tắc diễn giải, thay vì tùy tiện gán đúng hoặc sai.

## 5. Bảng phân loại ví dụ

Bảng sau tổng hợp những dạng phát biểu thường gặp:

| Phát biểu | Có phải mệnh đề? | Giải thích |
|---|---|---|
| “12 chia hết cho 3.” | Có | Khẳng định xác định, đúng |
| “15 là số chẵn.” | Có | Khẳng định xác định, sai |
| “Mọi số nguyên tố lớn hơn 2 đều là số lẻ.” | Có | Khẳng định có thể đánh giá, đúng |
| “Máy chủ S phản hồi HTTP 200 tại thời điểm T.” | Có | Đối tượng và thời điểm đã xác định |
| “Chương trình P kết thúc với đầu vào I.” | Có | Là khẳng định có giá trị chân lý, dù có thể khó xác định |
| “Hãy chạy chương trình P.” | Không | Mệnh lệnh |
| “Chương trình P có kết thúc không?” | Không | Câu hỏi |
| \(x+1=5\) khi chưa biết \(x\) | Chưa phải mệnh đề cụ thể | Vị từ còn biến tự do |
| \(\exists x\in\mathbb{Z}:x+1=5\) | Có | Mệnh đề đúng |
| “Ứng dụng này rất tốt.” | Chưa đủ rõ | Thiếu tiêu chí đánh giá |
| “Chúc hệ thống triển khai thành công!” | Không | Lời chúc |
| “Phát biểu này là sai.” | Không phải mệnh đề cổ điển thông thường | Tạo nghịch lý tự tham chiếu |

Một cách kiểm tra nhanh là hỏi: “Câu này đang khẳng định điều gì cụ thể, và có thể đánh giá nó đúng hoặc sai theo cùng một cách diễn giải hay không?” Nếu câu là yêu cầu, câu hỏi hoặc biểu thức còn biến tự do thì nó chưa phải mệnh đề. Nếu câu khẳng định nhưng thiếu tiêu chí hay ngữ cảnh, cần làm rõ trước khi phân loại.

## 6. Mệnh đề trong khoa học máy tính

Logic mệnh đề có mặt trong đặc tả phần mềm, điều kiện điều khiển, kiểm thử, xác minh chương trình và thiết kế mạch số. Việc phân biệt mệnh đề với biểu thức chưa xác định giúp tránh sai sót khi mô hình hóa hành vi.

### 6.1. Điều kiện Boolean và trạng thái chương trình

Một biểu thức điều kiện có thể được đánh giá thành đúng hoặc sai khi các biến và trạng thái thực thi đã được xác định.

Ví dụ, xét điều kiện:

~~~java
int age = 20;
boolean eligible = age >= 18;
~~~

Trong trạng thái đang xét, biểu thức *age >= 18* có giá trị đúng vì *age* bằng 20. Nếu chỉ viết biểu thức *age >= 18* mà chưa xác định *age*, đây là điều kiện phụ thuộc biến. Khi giá trị biến đã được gán, biểu thức được đánh giá thành một giá trị Boolean cụ thể.

Cần phân biệt **biểu thức Boolean** với **mệnh đề toán học**. Trong chương trình, biểu thức Boolean là cấu trúc tính toán tạo ra *true* hoặc *false* khi thực thi. Trong logic, mệnh đề là nội dung khẳng định có giá trị chân lý. Một biểu thức Boolean có thể hiện thực hóa việc đánh giá một mệnh đề trong trạng thái cụ thể.

### 6.2. Đặc tả yêu cầu và kiểm thử

Giả sử một API có yêu cầu:

“Với mọi yêu cầu hợp lệ trong bộ kiểm thử T, máy chủ trả về mã HTTP 200.”

Đây là mệnh đề vì phạm vi yêu cầu và điều kiện kiểm tra đã được quy định. Ta có thể kiểm tra nó bằng cách chạy bộ kiểm thử và quan sát kết quả.

Tuy nhiên, việc một bộ kiểm thử không phát hiện lỗi không tự động chứng minh mệnh đề đúng với mọi yêu cầu trong mọi môi trường. Cần phân biệt:

- Mệnh đề được phát biểu trong đặc tả.
- Bằng chứng thực nghiệm từ các lần kiểm thử.
- Chứng minh hình thức, nếu có, cho thấy thuộc tính được bảo đảm theo mô hình và giả định đã chọn.

Logic giúp diễn đạt thuộc tính rõ ràng, còn kiểm thử và chứng minh cung cấp những cách khác nhau để đánh giá thuộc tính đó.

### 6.3. Tính đúng đắn và tính kết thúc của chương trình

Các câu sau có thể là mệnh đề khi chương trình và miền đầu vào được xác định:

- “Hàm sắp xếp trả về một hoán vị của đầu vào.”
- “Mảng kết quả được sắp xếp theo thứ tự không giảm.”
- “Chương trình kết thúc với mọi đầu vào thuộc miền D.”
- “Nếu đầu vào không hợp lệ thì hàm trả về lỗi E.”

Mỗi câu là một khẳng định có thể đúng hoặc sai. Độ khó trong việc chứng minh không ảnh hưởng đến việc nó có phải mệnh đề hay không.

Đây là điểm quan trọng trong khoa học máy tính lý thuyết: một thuộc tính có thể có giá trị chân lý xác định nhưng không có thuật toán tổng quát để quyết định thuộc tính đó cho mọi chương trình và đầu vào. “Chưa biết cách quyết định” khác với “không phải mệnh đề”.

### 6.4. Giá trị UNKNOWN trong hệ thống dữ liệu

Logic mệnh đề cổ điển sử dụng hai giá trị đúng và sai. Tuy nhiên, một số hệ thống thực tế có trạng thái chưa biết hoặc thiếu dữ liệu. Chẳng hạn, trong SQL, phép so sánh với *NULL* thường tạo ra kết quả *UNKNOWN* theo logic ba giá trị của SQL.

Ví dụ:

~~~sql
SELECT *
FROM users
WHERE age > 18;
~~~

Nếu *age* là *NULL*, điều kiện *age > 18* không được đánh giá thành *TRUE* hay *FALSE*, mà thành *UNKNOWN* theo quy tắc của SQL. Hàng đó không được chọn bởi mệnh đề *WHERE* chỉ giữ những hàng có điều kiện là *TRUE*.

Điều này không có nghĩa logic cổ điển tự nhiên có ba giá trị. SQL chọn một hệ thống đánh giá mở rộng để xử lý dữ liệu thiếu. Khi phân tích một hệ thống phần mềm, cần biết đang dùng logic hai giá trị hay một quy tắc nhiều giá trị cụ thể. Không nên đồng nhất *UNKNOWN* do thiếu thông tin với giá trị sai.

## 7. Quy trình nhận diện một mệnh đề

Khi đọc một câu trong bài toán toán học hoặc tài liệu kỹ thuật, có thể dùng quy trình sau:

1. **Xác định loại câu:** câu đang khẳng định, hỏi, ra lệnh, bày tỏ cảm xúc hay mong muốn?
2. **Tìm nội dung khẳng định:** nếu là câu khẳng định, hãy diễn đạt rõ sự kiện hoặc quan hệ mà câu muốn nói.
3. **Kiểm tra biến:** có biến nào chưa được gán giá trị hoặc chưa bị ràng buộc bởi lượng từ không?
4. **Kiểm tra ngữ cảnh:** đối tượng, thời điểm, phạm vi và thuật ngữ đánh giá đã rõ chưa?
5. **Xác định khả năng đánh giá:** theo một cách diễn giải nhất quán, câu có thể được gán đúng hoặc sai không?
6. **Ghi lại giả định:** nếu câu phụ thuộc mô hình, dữ liệu hoặc quy ước, hãy nêu rõ những điều kiện đó.

Ví dụ, câu “Dịch vụ hoạt động tốt” chưa đủ rõ. Ta có thể sửa thành “Trong 10.000 yêu cầu của bộ tải kiểm thử T, ít nhất 99,9% yêu cầu hoàn thành trong 300 ms”. Sau khi xác định bộ tải, cách đo và điều kiện chạy, câu sửa đổi trở thành mệnh đề có thể đánh giá bằng dữ liệu.

Quy trình này đặc biệt hữu ích khi chuyển yêu cầu ngôn ngữ tự nhiên thành điều kiện trong chương trình hoặc thuộc tính cần kiểm thử. Một đặc tả rõ ràng giúp người phát triển, người kiểm thử và người đánh giá hiểu cùng một nội dung.

## 8. Những nhầm lẫn thường gặp

**Cho rằng chỉ mệnh đề đúng mới là mệnh đề.** Mệnh đề sai vẫn là mệnh đề. Giá trị chân lý là kết quả đánh giá, không phải điều kiện để một phát biểu được gọi là mệnh đề.

**Cho rằng chưa biết thì không có giá trị chân lý.** Trong logic cổ điển, chưa biết là trạng thái tri thức. Một khẳng định vẫn có thể đúng hoặc sai dù ta chưa biết kết quả.

**Đồng nhất câu khẳng định với mệnh đề.** Câu có dạng khẳng định nhưng mơ hồ, thiếu ngữ cảnh hoặc tự mâu thuẫn có thể không biểu đạt một mệnh đề cổ điển xác định.

**Coi biểu thức chứa biến tự do là mệnh đề.** Biểu thức \(x>0\) phụ thuộc vào giá trị của \(x\). Cần gán giá trị hoặc dùng lượng từ để tạo thành mệnh đề.

**Đồng nhất câu hỏi với câu khẳng định.** “Máy chủ có hoạt động không?” là câu hỏi; “Máy chủ đang hoạt động tại thời điểm T” là khẳng định có thể đánh giá.

**Cho rằng không thể kiểm tra được thì không phải mệnh đề.** Một phát biểu có thể rất khó kiểm tra hoặc không có thuật toán quyết định tổng quát, nhưng vẫn có thể là mệnh đề nếu nội dung và cách diễn giải xác định.

**Đồng nhất UNKNOWN trong SQL với FALSE.** SQL có quy tắc ba giá trị để xử lý *NULL*. Trạng thái *UNKNOWN* cần được xử lý theo ngữ nghĩa của hệ quản trị cơ sở dữ liệu.

## 9. Bài tập tự kiểm tra

Với mỗi phát biểu dưới đây, hãy xác định có phải mệnh đề theo logic cổ điển hay không. Nếu là mệnh đề, hãy xác định giá trị chân lý khi có đủ thông tin. Nếu chưa phải mệnh đề, hãy nêu lý do.

**Bài 1.** “17 là số nguyên tố.”

**Bài 2.** “21 là số nguyên tố.”

**Bài 3.** “Hãy nhập một số nguyên.”

**Bài 4.** “\(n\) là số chẵn” khi chưa biết giá trị của \(n\).

**Bài 5.** “Mọi số nguyên chia hết cho 2 đều là số chẵn.”

**Bài 6.** “API A trả về mã HTTP 200 cho yêu cầu R tại thời điểm T trong môi trường E.”

**Bài 7.** “Ứng dụng này rất thân thiện.”

**Bài 8.** “Chương trình P kết thúc với đầu vào I theo mô hình thực thi M”, trong trường hợp hiện tại chưa có ai xác định được chương trình có kết thúc hay không.

**Đáp án gợi ý:**

1. Là mệnh đề đúng.
2. Là mệnh đề sai.
3. Không phải mệnh đề vì đây là mệnh lệnh.
4. Chưa phải mệnh đề cụ thể vì biến \(n\) chưa được xác định và chưa có lượng từ.
5. Là mệnh đề đúng theo định nghĩa số chẵn.
6. Là mệnh đề nếu các đối tượng và điều kiện đã được xác định; giá trị đúng hay sai phụ thuộc kết quả thực tế.
7. Chưa đủ rõ để đánh giá vì “thân thiện” chưa có tiêu chí cụ thể.
8. Là mệnh đề. Việc chưa biết hoặc chưa chứng minh được tính kết thúc không làm mất giá trị chân lý của phát biểu.

**Bài 9 — Tự chuyển đổi.** Hãy viết lại ba câu sau thành mệnh đề có thể kiểm tra:

- “Máy chủ phản hồi nhanh.”
- “Dữ liệu mới đã được nhập.”
- “Thuật toán sắp xếp hoạt động chính xác.”

*Gợi ý:* thêm đối tượng, tiêu chí đo, thời điểm, tập đầu vào và điều kiện thực thi. Chẳng hạn, có thể thay “phản hồi nhanh” bằng một ngưỡng thời gian cụ thể trong một bộ tải xác định.

## 10. Kết luận học tập

Mệnh đề là đơn vị cơ bản của logic mệnh đề: một phát biểu xác định có thể nhận giá trị đúng hoặc sai. Mệnh đề sai vẫn là mệnh đề; việc con người chưa biết giá trị cũng không làm phát biểu mất đi giá trị chân lý trong logic cổ điển.

Câu hỏi, mệnh lệnh, lời chúc, biểu thức còn biến tự do và phát biểu mơ hồ không phải là mệnh đề xác định theo cách phân tích thông thường. Khi gặp chúng, cần chuyển thành khẳng định rõ ràng, xác định biến và bổ sung ngữ cảnh trước khi lập luận.

Trong khoa học máy tính, kỹ năng nhận diện mệnh đề giúp viết đặc tả chính xác, xây dựng điều kiện Boolean, thiết kế kiểm thử và phát biểu thuộc tính cần chứng minh. Khi mỗi khẳng định đều có phạm vi và ý nghĩa rõ ràng, các phép lập luận logic ở những bài học tiếp theo mới có nền tảng vững chắc.
