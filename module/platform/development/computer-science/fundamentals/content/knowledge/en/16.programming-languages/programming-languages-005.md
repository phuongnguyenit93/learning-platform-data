# Suy luận kiểu, chuyển kiểu tường minh và chuyển kiểu ngầm định

Một người viết chương trình có thể gặp ba đoạn lệnh đều trông như “làm việc với số”:

~~~typescript
const quantity = 3;
const exactPrice = Number("125");
const label = "Số lượng: " + quantity;
~~~

Trong đoạn thứ nhất, công cụ kiểm tra kiểu có thể **suy ra** quantity là kiểu number dựa trên biểu thức khởi tạo. Trong đoạn thứ hai, chương trình **chủ động yêu cầu chuyển đổi** chuỗi "125" sang số bằng Number. Trong đoạn thứ ba, phép cộng với chuỗi của JavaScript có thể **ngầm chuyển số sang chuỗi** để nối văn bản.

Ba hành vi có mục đích và hệ quả khác nhau. **Suy luận kiểu (type inference)** là xác định kiểu của biểu thức hoặc biến từ thông tin đã có mà không nhất thiết cần người viết ghi đầy đủ chú giải kiểu. **Chuyển kiểu tường minh (explicit conversion/cast)** là yêu cầu chuyển một giá trị sang một kiểu khác bằng cú pháp rõ ràng. **Chuyển kiểu ngầm định (implicit conversion/coercion)** là khi quy tắc của ngôn ngữ tự áp dụng phép chuyển đổi ở một ngữ cảnh cụ thể.

Trong chương **Ngôn ngữ lập trình**, thuộc mô-đun **COMPUTER_SCIENCE_FUNDAMENTALS**, ta sẽ nghiên cứu các khái niệm này bằng hệ kiểu, biểu diễn thông tin, ngữ nghĩa đánh giá và ví dụ Python, JavaScript, TypeScript, Java, C++, Go, Rust, SQL. Mục tiêu không phải học thuộc một bảng quy tắc chung cho mọi ngôn ngữ, mà là biết **kiểu được xác định bằng cách nào, giá trị có thật sự đổi không, có mất thông tin không và khi nào phép chuyển xảy ra**.

## 1. Ba cơ chế giải quyết ba vấn đề khác nhau

| Cơ chế | Câu hỏi chính | Ví dụ khái niệm | Điều cần lưu ý |
| --- | --- | --- | --- |
| **Suy luận kiểu** | “Biểu thức hoặc tên này có kiểu gì?” | Từ giá trị khởi tạo 42, suy ra kiểu số nguyên theo quy tắc ngôn ngữ | Không tự tạo phép đổi giá trị chỉ vì thiếu chú giải |
| **Chuyển kiểu tường minh** | “Hãy chuyển/diễn giải giá trị theo kiểu được yêu cầu” | Chuyển chuỗi "42" thành số 42 bằng hàm parse | Có thể lỗi, tràn, mất phần thập phân hoặc mất độ chính xác |
| **Chuyển kiểu ngầm định** | “Ngữ cảnh này đòi phép chuyển nào theo quy tắc ngôn ngữ?” | Tự đổi một số nguyên sang số thực khi trộn toán hạng trong một số ngôn ngữ | Dễ che khuất phép chuyển và tác động tới kết quả |
| **Chú giải kiểu** | “Người lập trình khai báo yêu cầu kiểu gì?” | Khai báo một tên có kiểu int | Có thể ràng buộc phép gán và giúp kiểm tra sai kiểu |
| **Kiểm tra kiểu** | “Phép toán này có hợp lệ với những kiểu đang biết không?” | Cấm cộng số với đối tượng không hỗ trợ phép cộng | Có thể diễn ra trước hoặc trong thời gian chạy tùy ngôn ngữ |
| **Kiểm tra miền giá trị** | “Giá trị có thỏa yêu cầu nghiệp vụ không?” | Tuổi trong khoảng 0 đến 130 | Đúng kiểu vẫn có thể sai miền |

Ví dụ, chuyển chuỗi "42" sang số nguyên không đồng nghĩa với **suy luận** rằng chuỗi vốn đã là số. Chuỗi vẫn mang kiểu chuỗi ở đầu vào; quá trình parse tạo một giá trị số mới hoặc báo lỗi.

### 1.1. Suy luận kiểu không phải là tự chuyển kiểu

Xét một ngôn ngữ với kiểu tĩnh và biến được gán từ một literal số:

~~~text
let count = 12
~~~

Nếu trình biên dịch suy ra count có kiểu số nguyên, nó đang điền thông tin kiểu còn thiếu theo quy tắc ngôn ngữ. Không nhất thiết có một phép đổi giá trị từ “không kiểu” sang “số nguyên” ở thời gian chạy.

Ngược lại:

~~~text
let count = convert_integer("12")
~~~

có một **phép chuyển đổi dữ liệu**: đầu vào là văn bản gồm hai ký tự '1', '2'; đầu ra là số nguyên 12 hoặc lỗi. Tính toán có thể phải xem từng ký tự, xử lý dấu, kiểm tra cơ số và miền biểu diễn.

### 1.2. Tường minh không đồng nghĩa an toàn

Một phép chuyển kiểu được viết rõ trong mã vẫn có thể mất thông tin:

\[
3{,}9 \longrightarrow 3
\]

khi chuyển một số thực sang số nguyên theo chính sách cắt phần thập phân. Ngay cả một phép chuyển số nguyên lớn sang kiểu dấu phẩy động có thể bị làm tròn. Việc người lập trình chủ động viết phép chuyển chỉ cho thấy **ý định**, không chứng minh kết quả còn nguyên vẹn.

### 1.3. Ngầm định không đồng nghĩa sai

Một ngôn ngữ có thể tự mở rộng số nguyên 8-bit sang kiểu số nguyên 32-bit mà giữ chính xác giá trị trong miền cho phép. Phép chuyển ấy thuận tiện và có thể an toàn về giá trị. Nhưng một số phép chuyển ngầm định khác, đặc biệt khi trộn số nguyên lớn và số dấu phẩy động, có thể làm thay đổi độ chính xác.

Vì thế không thể kết luận “mọi chuyển kiểu ngầm định đều nguy hiểm” hoặc “mọi chuyển kiểu tường minh đều chính xác”. Cần xét **quy tắc cụ thể và miền giá trị**.

## 2. Kiểu dữ liệu: tập giá trị, phép toán và ngữ nghĩa

Ở mức trừu tượng, **kiểu (type)** giúp quy định những giá trị và phép toán nào được chấp nhận, đồng thời tạo cơ sở cho việc kiểm tra chương trình trước hoặc trong lúc chạy. Ví dụ:

- Kiểu boolean: những giá trị logic như true và false; có các phép AND/OR/NOT.
- Kiểu số nguyên: có các phép toán cộng, trừ, nhân, so sánh; miền giá trị tùy biểu diễn.
- Kiểu số dấu phẩy động: mô hình hóa số gần đúng hữu hạn, vô cực, NaN theo quy tắc định dạng.
- Kiểu chuỗi: dữ liệu văn bản và các thao tác nối, cắt, so sánh theo ngữ nghĩa ngôn ngữ.
- Kiểu danh sách/mảng: tập hợp phần tử có thứ tự; phép truy cập, duyệt, cập nhật theo điều kiện.
- Kiểu bản ghi/đối tượng: nhiều trường với tên và kiểu riêng.
- Kiểu hàm: ràng buộc kiểu tham số và kiểu kết quả.

Một kiểu không chỉ là **kích thước ô nhớ**. Hai giá trị có cùng biểu diễn bit có thể có kiểu khác, với phép toán khác; một kiểu danh nghĩa (nominal type) có thể ngăn ghép nhầm những đại lượng biểu diễn cùng một số.

### 2.1. Kiểu tĩnh và kiểu động

Trong ngôn ngữ có **kiểm tra kiểu tĩnh**, một phần quan trọng của việc kiểm tra kiểu diễn ra **trước khi chạy chương trình**, dựa trên mã nguồn và các khai báo/chú giải. Trình biên dịch hoặc bộ kiểm tra có thể phát hiện việc dùng biến ở phép toán không tương thích.

Trong ngôn ngữ có **kiểm tra kiểu động**, kiểu của đối tượng/giá trị và nhiều phép toán được xác định hoặc kiểm tra **khi thực thi**. Ví dụ Python thường cho phép một tên biến lần lượt gắn với đối tượng int và str, nhưng phép cộng không phù hợp sẽ báo lỗi lúc chạy.

Hai hướng này không phải hai hạng mục tách biệt tuyệt đối cho mọi ngôn ngữ. Nhiều hệ thống có kết hợp kiểm tra tĩnh, cast runtime, reflection, kiểu động hoặc đường thoát khỏi kiểm tra như any/unsafe.

**Có suy luận kiểu không quyết định ngôn ngữ là tĩnh hay động.** Ngôn ngữ kiểu tĩnh có thể suy luận nhiều kiểu; ngôn ngữ kiểu động cũng có công cụ phân tích suy luận kiểu gần đúng để gợi ý trong IDE, nhưng điều đó không biến chương trình thành được kiểm tra tĩnh hoàn toàn.

### 2.2. Biến có kiểu hay giá trị có kiểu?

Trong một ngôn ngữ kiểu tĩnh, có thể nói biến x **được gắn một kiểu theo môi trường kiểm tra**. Trong Python, tên x là một liên kết có thể trỏ tới các đối tượng thuộc kiểu khác nhau:

~~~python
x = 12
assert isinstance(x, int)

x = "mười hai"
assert isinstance(x, str)
~~~

Hai phép gán đều hợp lệ trong Python thông thường. Dùng kiểu chú giải và công cụ kiểm tra tĩnh bên ngoài có thể tạo thêm ràng buộc, nhưng bản thân cú pháp chú giải trong Python thường **không buộc runtime thực thi kiểm tra tự động**.

### 2.3. Kiểu và miền nghiệp vụ

Giả sử tuổi được lưu bằng số nguyên. Giá trị -100 có thể là một số nguyên hợp lệ về mặt kiểu, nhưng không hợp lệ theo hợp đồng tuổi người dùng. Trường age có thể yêu cầu:

\[
age\in\mathbb Z,\qquad 0\le age\le130.
\]

**Kiểu int chưa đủ để chứng minh giá trị hợp lệ.** Tương tự, một ID người dùng và một số lượng sản phẩm đều có thể là số nguyên, nhưng không vì vậy mà phép cộng ID + quantity có ý nghĩa.

Việc chọn kiểu giàu thông tin, ràng buộc miền và kiểm tra dữ liệu là những lớp khác nhau của tính đúng chương trình.

## 3. Hệ kiểu và quy tắc suy luận

Một cách mô tả hình thức trong lý thuyết ngôn ngữ lập trình là **phán đoán kiểu**:

\[
\Gamma\vdash e:\tau.
\]

Ý nghĩa: dưới môi trường kiểu \(\Gamma\), biểu thức \(e\) được gán kiểu \(\tau\) theo các quy tắc của hệ kiểu. Môi trường \(\Gamma\) ánh xạ các tên biến đã biết sang kiểu, ví dụ:

\[
\Gamma=\{x:\mathrm{Int},\ y:\mathrm{Bool}\}.
\]

Khi đó, một biểu thức như \(x+1\) có thể được suy ra là Int, còn \(y+1\) có thể bị từ chối trong hệ không cho cộng boolean với số nguyên.

### 3.1. Quy tắc cho hằng số và biến

Trong một hệ kiểu minh họa với Int và Bool:

\[
\frac{}{\,\Gamma\vdash 42:\mathrm{Int}\,},
\qquad
\frac{x:\tau\in\Gamma}{\,\Gamma\vdash x:\tau\,}.
\]

Với hằng số số nguyên, quy tắc xác nhận kiểu Int. Với biến, dùng thông tin đã có trong môi trường kiểu.

### 3.2. Quy tắc cho phép cộng số nguyên

\[
\frac{
\Gamma\vdash e_1:\mathrm{Int}
\qquad
\Gamma\vdash e_2:\mathrm{Int}
}{
\Gamma\vdash e_1+e_2:\mathrm{Int}
}.
\]

Nếu biểu thức e1 và e2 đều có kiểu Int, phép cộng tạo biểu thức Int. Quy tắc này là **một hệ kiểu minh họa**, không có nghĩa mọi ngôn ngữ thực tế đều áp dụng duy nhất phép cộng Int+Int. JavaScript chẳng hạn còn dùng dấu cộng cho nối chuỗi; Java và C++ có các quy tắc promotion hoặc overload khác nhau.

### 3.3. Suy luận từ biểu thức khởi tạo

Giả sử trong ngôn ngữ minh họa có cú pháp:

~~~text
let answer = 40 + 2
~~~

Dựa trên quy tắc cho hai literal và phép cộng, suy ra biểu thức bên phải có kiểu Int; môi trường được mở rộng với answer:Int. Việc suy luận ấy không cần người viết viết:

~~~text
let answer: Int = 40 + 2
~~~

Chú giải Int có thể cung cấp **ràng buộc** và tài liệu hóa ý định, nhưng trình biên dịch có thể tự có đủ thông tin để gán kiểu.

### 3.4. Suy luận kiểu của phép gọi hàm

Giả sử đã biết:

\[
\Gamma\vdash f:\tau_1\to\tau_2,
\qquad
\Gamma\vdash x:\tau_1.
\]

Một quy tắc áp dụng hàm:

\[
\frac{
\Gamma\vdash f:\tau_1\to\tau_2
\qquad
\Gamma\vdash x:\tau_1
}{
\Gamma\vdash f(x):\tau_2
}.
\]

Ví dụ nếu f có kiểu Int→Bool và x:Int, kết quả f(x) là Bool. Nếu x:String, một hệ không cho chuyển đổi ngầm từ String sang Int có thể từ chối lời gọi. Một hệ khác có thể chèn phép chuyển tương thích, nhưng khi đó cần **quy tắc chuyển đổi riêng**, không phải chỉ “suy luận” String thành Int.

### 3.5. Kiểu bị ràng buộc từ nhiều phía

Một bộ suy luận kiểu có thể dùng cả **biểu thức khởi tạo**, **kiểu tham số**, **kiểu trả về dự kiến** và **ngữ cảnh**. Ví dụ có ngôn ngữ cho phép viết một bộ sưu tập rỗng mà không nêu kiểu phần tử, rồi suy ra kiểu từ phép dùng sau đó. Ngôn ngữ khác bắt buộc chú giải khi chưa đủ thông tin, hoặc chọn một kiểu mặc định.

Vì vậy, **suy luận kiểu không có nghĩa mọi khai báo đều bỏ được chú giải**. Cần nêu rõ những vị trí bộ kiểm tra có thể suy luận và những vị trí cần dữ kiện bổ sung.

## 4. Suy luận kiểu không đồng nghĩa suy luận giá trị

Suy luận kiểu trả lời “giá trị thuộc loại gì?”, còn **đánh giá biểu thức** trả lời “giá trị cụ thể là gì?”. Hai bước có thể liên quan nhưng không phải cùng một phép tính.

~~~text
let n = 5
let m = n * 100
~~~

Trình kiểm tra kiểu có thể kết luận n và m thuộc kiểu Int mà không cần tính 5*100 thành 500 ngay lúc kiểm tra. Trình tối ưu hóa có thể **fold hằng số** và tính trước 500, nhưng đây là một phép tối ưu, không phải định nghĩa của suy luận kiểu.

### 4.1. Chú giải kiểu và suy luận kiểu có thể cùng tồn tại

~~~typescript
const a = 12;           // Suy ra kiểu ở mức TypeScript.
const b: number = 12;   // Chú giải kiểu tường minh.
~~~

Hai khai báo khác về lượng thông tin kiểu do người viết cung cấp, nhưng **không phải ví dụ chuyển kiểu**. Cả hai đều khởi tạo bằng giá trị số 12.

Một câu lệnh như:

~~~typescript
const c = Number("12"); // Có chuyển dữ liệu từ string sang number.
~~~

mới thực sự yêu cầu xử lý chuỗi thành số, và kết quả có thể không phải số hợp lệ nếu đầu vào khác.

### 4.2. Tên biến và giá trị không thể thay thế nhau

Một bộ suy luận có thể biết một tên có kiểu number nhưng không biết giá trị hiện tại. Ngược lại, một chương trình kiểu động có thể biết đối tượng lúc runtime là int mà không hề có kiểm tra kiểu tĩnh trước khi chạy. Phân biệt hai mức giúp đọc đúng thông báo lỗi từ trình biên dịch, IDE và runtime.

### 4.3. Độ an toàn của kiểu khác độ chính xác dữ liệu

Nếu suy ra x là float, không có nghĩa x là một số thực toán học chính xác. Khi chuyển số nguyên lớn sang float, có thể mất chữ số. Kiểu cho biết **loại biểu diễn và phép toán**, còn tính đúng kết quả đòi phân tích **ngữ nghĩa số học và giới hạn biểu diễn**.

## 5. Chuyển kiểu tường minh: chủ động yêu cầu một phép đổi

**Chuyển kiểu tường minh** xảy ra khi mã nguồn chỉ rõ kiểu đích hoặc gọi hàm chuyển đổi theo hợp đồng của ngôn ngữ/thư viện. Có thể gặp các hình thức:

- Hàm tạo/chuyển đổi như int(text), float(value), str(number) trong Python.
- Hàm Number(value), String(value), BigInt(value) trong JavaScript.
- Cast hoặc hàm chuyển kiểu như static_cast<double>(n) trong C++.
- Cú pháp kiểu đích như float64(n) trong Go.
- Phương thức chuyển đổi như parse và try_from trong Rust.
- CAST(expression AS type) trong SQL.

Không phải mọi cú pháp trên có cùng ý nghĩa: **cast**, **parse**, **conversion**, **coercion** và **type assertion** có các quy tắc riêng. Một biểu thức trông giống ép kiểu có thể chỉ yêu cầu bộ kiểm tra kiểu tin một phát biểu, chứ không chuyển đổi giá trị runtime.

### 5.1. Parse chuỗi khác phép biến đổi số học

~~~python
raw = "125"

quantity = int(raw)
assert quantity == 125
assert type(quantity) is int
assert type(raw) is str
~~~

Chuỗi raw gồm ba ký tự, không phải một số nguyên. Hàm int kiểm tra cú pháp theo quy tắc của nó và tạo giá trị int. Nếu chuỗi không thể được hiểu là số nguyên theo cơ số đang dùng, phép chuyển có thể ném ngoại lệ:

~~~python
try:
    int("một trăm")
except ValueError:
    pass
else:
    raise AssertionError("Chuỗi không hợp lệ phải bị từ chối")
~~~

Điều này nhắc rằng **hàm chuyển kiểu có thể là phép toán không toàn phần trên mọi đầu vào**. Một chương trình đáng tin cậy cần định nghĩa cách xử lý giá trị không chuyển được.

### 5.2. Chuyển số thực sang số nguyên: quy tắc làm tròn

Trong Python:

~~~python
assert int(3.9) == 3
assert int(-3.9) == -3
~~~

int(float) bỏ phần lẻ bằng cách **cắt về 0**, không phải tự làm tròn tới số nguyên gần nhất. Do đó:

\[
truncate(3{,}9)=3,\qquad
truncate(-3{,}9)=-3.
\]

Khác với hàm floor:

\[
\lfloor-3{,}9\rfloor=-4.
\]

Nếu ứng dụng tính số lượng sản phẩm, giá tiền hoặc giới hạn truy cập, sự khác nhau giữa **cắt phần lẻ**, **làm tròn gần nhất**, **floor** và **ceil** có thể thay đổi kết quả nghiệp vụ. Đừng chọn cast chỉ vì nó có vẻ ngắn hơn thao tác làm tròn mà đặc tả yêu cầu.

### 5.3. Tường minh nhưng chưa kiểm tra miền giá trị

~~~python
age = int("200")
assert age == 200
~~~

Kết quả đã đúng kiểu int nhưng có thể **không hợp lệ theo schema** tuổi cần từ 0 đến 130. Cần kiểm tra thêm:

~~~python
def parse_age(text: str) -> int:
    value = int(text)
    if not 0 <= value <= 130:
        raise ValueError("Tuổi nằm ngoài miền cho phép")
    return value


assert parse_age("20") == 20
~~~

Phần chuyển chuỗi sang số và phần xác thực quy tắc nghiệp vụ là **hai bước khác nhau**.

## 6. Chuyển kiểu ngầm định và quy tắc chuyển đổi số

Một số ngôn ngữ cho phép tự chuyển toán hạng để thực hiện phép toán hoặc truyền tham số. Ví dụ, ở một số hệ kiểu với số nguyên và số thực:

~~~text
integer n = 3
real x = n + 0.5
~~~

Ngôn ngữ có thể chuyển n thành real trước khi cộng. Nhưng không phải ngôn ngữ nào cũng cho phép mọi dạng chuyển số ngầm định; ví dụ Go và Rust nói chung yêu cầu chuyển kiểu tường minh giữa các kiểu số khác nhau trong nhiều ngữ cảnh.

### 6.1. Mở rộng miền biểu diễn và thu hẹp miền biểu diễn

Hai từ thường dùng:

- **Widening conversion:** Chuyển sang kiểu có phạm vi hoặc khả năng biểu diễn rộng hơn theo quy tắc ngôn ngữ, ví dụ từ kiểu số nguyên nhỏ sang kiểu số nguyên lớn.
- **Narrowing conversion:** Chuyển sang kiểu có phạm vi hoặc độ chính xác hẹp hơn, ví dụ từ số thực sang số nguyên hoặc từ số nguyên rộng sang số nguyên nhỏ.

Nhưng từ widening **không bảo đảm chính xác tuyệt đối** cho mọi kiểu số. Một số nguyên có nhiều bit có thể được chuyển sang số dấu phẩy động với **độ chính xác chữ số hữu hạn**, làm mất một số bit thấp.

Ví dụ trong hệ số dấu phẩy động nhị phân double theo quy tắc IEEE 754, tất cả số nguyên có độ lớn không vượt \(2^{53}\) đều có thể biểu diễn chính xác, nhưng không phải mọi số nguyên lớn hơn đều có thể. Chuyển số nguyên \(2^{53}+1\) sang double có thể làm tròn thành \(2^{53}\).

### 6.2. Phép toán số nguyên có thể diễn ra trước phép gán sang số thực

Một lỗi phổ biến:

~~~java
int a = 7;
int b = 2;

double x = a / b;       // a/b là phép chia int => 3, rồi chuyển thành 3.0
double y = (double) a / b; // 7.0/2 => 3.5
~~~

**Kiểu của biến nhận không tự thay đổi phép toán đã thực hiện trước đó.** Trong biểu thức a / b, hai toán hạng đều int nên phép chia số nguyên được thực hiện; việc gán 3 sang double chỉ tạo 3.0. Muốn phép chia số thực, cần bảo đảm **toán hạng được chuyển trước phép chia**.

Đây là một lỗi thiết kế thuật toán có thể xảy ra dù chương trình hoàn toàn hợp lệ về kiểu.

### 6.3. Quá tải toán tử và chuyển kiểu

Phép cộng không nhất thiết chỉ là cộng số. Một ngôn ngữ có thể dùng cùng ký hiệu + cho nhiều kiểu hoặc chấp nhận phép chuyển kiểu để chọn một phép toán phù hợp. Vì vậy cần phân biệt:

1. Xác định kiểu của từng toán hạng.
2. Chọn toán tử/hàm phù hợp hoặc một phiên bản overload.
3. Áp dụng phép chuyển được ngôn ngữ cho phép, nếu có.
4. Thực hiện phép toán với những giá trị đã được diễn giải theo kiểu tương ứng.

Thứ tự chính xác trong trình biên dịch có thể phức tạp hơn và phụ thuộc ngôn ngữ; không được tự giả định rằng “trước tiên chương trình cộng, rồi cuối cùng mới kiểm tra kiểu”.

## 7. JavaScript: coercion trong phép cộng và phép so sánh

JavaScript là ví dụ điển hình vì một số phép toán tự chuyển kiểu rất linh hoạt. Các kết quả dưới đây được mô tả theo ngữ nghĩa JavaScript chuẩn trong những biểu thức minh họa.

### 7.1. Dấu cộng phụ thuộc kiểu toán hạng

~~~javascript
console.assert(2 + 3 === 5);
console.assert("2" + 3 === "23");
console.assert(2 + "3" === "23");
console.assert("x" + true === "xtrue");
~~~

Khi dấu cộng được áp dụng sau những quy tắc chuyển đổi nguyên thủy liên quan, nếu một toán hạng là chuỗi theo điều kiện ngôn ngữ, phép toán thực hiện **nối chuỗi**. Do đó "2"+3 cho "23", không phải 5.

Không nên gọi đây là “suy luận kiểu” của "2" thành number. Ngược lại, ở phép nối, giá trị số 3 được chuyển thành dạng văn bản.

### 7.2. Một toán tử khác cho kết quả khác

~~~javascript
console.assert("7" - 2 === 5);
console.assert("7" * 2 === 14);
console.assert("7" / 2 === 3.5);
~~~

Những toán tử số học này thường ép các toán hạng thích hợp sang số theo quy tắc của JavaScript. Vì vậy "7" - 2 cho 5, trong khi "7" + 2 cho "72". **Cùng một chuỗi "7" không có nghĩa nó luôn được xử lý như số**; chính toán tử và các quy tắc coercion quyết định.

### 7.3. Sự thật khó thấy về truthiness

~~~javascript
console.assert(Boolean("") === false);
console.assert(Boolean("0") === true);
console.assert(Boolean(0) === false);
console.assert(Boolean([]) === true);
console.assert(Boolean(null) === false);
console.assert(Boolean(undefined) === false);
~~~

Trong JavaScript, mảng rỗng [] là một object và là **truthy**, trái với một số trực giác từ ngôn ngữ khác. Một chuỗi "0" là truthy dù ký tự biểu diễn con số 0. Khi viết kiểm tra điều kiện, cần hỏi đang muốn kiểm tra **sự có mặt**, **kiểu**, hay **giá trị boolean nghiệp vụ**.

### 7.4. So sánh lỏng và so sánh nghiêm

~~~javascript
console.assert(1 == "1");
console.assert(!(1 === "1"));
console.assert(false == 0);
console.assert(!(false === 0));
console.assert(null == undefined);
console.assert(!(null === undefined));
~~~

**==** sử dụng các quy tắc so sánh có thể chuyển đổi ngầm; **===** không thực hiện cùng hệ chuyển kiểu ấy để coi những giá trị khác kiểu là bằng nhau. Quy tắc của == khá nhiều nhánh và có trường hợp không trực quan; ví dụ null và undefined bằng nhau theo == nhưng không bằng nhau theo ===.

Với dữ liệu nhận từ API, dùng === thường giúp tránh các lỗi so sánh do coercion khi cần phân biệt kiểu, nhưng không thay thế việc **kiểm tra schema và miền giá trị**.

### 7.5. Chuyển đổi tường minh bằng Number, String và Boolean

~~~javascript
console.assert(Number("42") === 42);
console.assert(String(42) === "42");
console.assert(Boolean(0) === false);
console.assert(Number("") === 0);
console.assert(Number(null) === 0);
console.assert(Number(true) === 1);
console.assert(Number("không phải số") !== Number("không phải số"));
~~~

Kết quả cuối minh họa NaN khác chính nó theo ===. Để kiểm tra một chuyển đổi có cho ra một số hợp lệ cho nghiệp vụ hay không, cần kiểm tra rõ:

~~~javascript
const n = Number("12.5");
console.assert(Number.isFinite(n));
~~~

**Number.isFinite** từ chối NaN và các giá trị vô cực. Nó chưa chứng minh n là số nguyên, nằm trong miền tiền tệ hoặc được biểu diễn chính xác.

Đặc biệt, Number("") cho 0 và Number(null) cho 0; nếu đầu vào API thiếu thông tin nhưng code cứ gọi Number, dữ liệu thiếu có thể bị hiểu là **giá trị số bằng 0**. Nên kiểm tra presence, null và dạng chuỗi trước khi parse khi đặc tả cần phân biệt chúng.

### 7.6. parseInt không giống Number

~~~javascript
console.assert(parseInt("12kg", 10) === 12);
console.assert(Number.isNaN(Number("12kg")));
~~~

parseInt có thể đọc **tiền tố hợp lệ** của chuỗi rồi dừng; Number trên toàn chuỗi "12kg" cho NaN. Vì vậy dùng parseInt để kiểm tra một trường “phải là số nguyên thuần” có thể **chấp nhận sai dữ liệu** nếu không thêm bước xác thực định dạng.

Trong hệ thống nhập liệu, nên xác định có cho phép khoảng trắng, dấu, dấu thập phân, hậu tố đơn vị và cơ số trước khi chọn API chuyển đổi.

### 7.7. BigInt và Number không thể trộn tùy ý

~~~javascript
const large = 9007199254740993n;
console.assert(large + 1n === 9007199254740994n);
console.assert(typeof large === "bigint");
~~~

Trong JavaScript, số BigInt là kiểu riêng. Nhiều phép toán số học giữa BigInt và Number không tự chuyển một kiểu sang kiểu kia:

~~~javascript
try {
  const invalid = 1n + 1;
  void invalid;
} catch (error) {
  console.assert(error instanceof TypeError);
}
~~~

Muốn chuyển, cần chọn rõ ngữ nghĩa và kiểm tra miền:

~~~javascript
const x = BigInt("9007199254740993");
console.assert(x === 9007199254740993n);
~~~

Nếu đổi BigInt rất lớn sang Number, kết quả có thể bị làm tròn. Việc dùng BigInt giúp biểu diễn số nguyên lớn, nhưng không đồng nghĩa có thể chuyển qua Number mà không mất dữ liệu.

## 8. TypeScript: suy luận kiểu tĩnh và hành vi JavaScript

TypeScript bổ sung hệ kiểu tĩnh cho JavaScript, nhưng phần lớn chú giải kiểu **không tồn tại như kiểm tra runtime khi mã JavaScript chạy**. Đây là điểm rất quan trọng khi phân biệt **suy luận kiểu** với **chuyển kiểu**.

### 8.1. Bộ kiểm tra suy ra kiểu từ phép khởi tạo

~~~typescript
let count = 10;           // count được suy ra là number.
count = 11;               // Hợp lệ.
// count = "mười";        // Bộ kiểm tra kiểu sẽ báo lỗi.

const status = "ready";    // Có thể suy ra literal type "ready".
~~~

Trong TypeScript, kiểu suy ra cho let và const có thể khác nhau vì **khả năng gán lại** và các quy tắc **widening/literal inference**. Đừng áp một công thức “mọi chuỗi suy ra string” cho mọi biểu thức và ngữ cảnh.

### 8.2. Type assertion không phải chuyển đổi runtime

~~~typescript
const raw: unknown = "42";
const assumed = raw as string;
~~~

Cú pháp **as string** là **type assertion**: nó nói với bộ kiểm tra kiểu cách xem biểu thức theo những ràng buộc TypeScript, nhưng **không biến chuỗi thành giá trị khác tại runtime**.

Cũng như vậy, cú pháp:

~~~typescript
const input = "42" as unknown as number;
~~~

không làm cho chuỗi "42" trở thành số 42; khi chạy JavaScript, giá trị vẫn là chuỗi. Dạng hai assertion này có thể làm bộ kiểm tra chấp nhận một phát biểu không phản ánh runtime, nên không nên dùng như cách parse dữ liệu.

Chuyển đổi thực sự:

~~~typescript
const parsed = Number("42");
console.assert(parsed === 42);
~~~

TypeScript có thể suy luận parsed là number, nhưng **phép Number mới là hành động chuyển dữ liệu**.

### 8.3. Kiểu any có thể bỏ qua nhiều kiểm tra

~~~typescript
const source: any = "42";
const result: number = source;
~~~

Bộ kiểm tra TypeScript có thể chấp nhận phép gán qua any; nhưng điều đó không khiến runtime đổi chuỗi thành số. Vì vậy any có thể làm mất hiệu lực của những bảo đảm kiểu mà người đọc mong đợi.

Với dữ liệu ngoài, thường nên nhận là **unknown**, xác thực kiểu runtime và sau đó mới sử dụng:

~~~typescript
function parsePositiveInteger(value: unknown): number {
  if (
    typeof value !== "number" ||
    !Number.isSafeInteger(value) ||
    value <= 0
  ) {
    throw new Error("Phải là số nguyên an toàn dương");
  }

  return value;
}
~~~

Number.isSafeInteger xác nhận số nguyên nằm trong miền biểu diễn chính xác an toàn cho Number ở thời điểm kiểm tra. Nếu đầu vào là chuỗi số, cần **chính sách parse riêng** thay vì dựa vào assertion.

### 8.4. Thu hẹp kiểu theo luồng điều khiển (narrowing)

~~~typescript
function lengthOf(value: string | null): number {
  if (value === null) {
    return 0;
  }

  return value.length;
}
~~~

Bộ kiểm tra biết rằng trong nhánh sau khi đã loại trừ null, value được xem là string. Đây là **suy luận/thu hẹp kiểu dựa trên điều kiện**, không phải phép chuyển null thành chuỗi.

Các kỹ thuật tương tự dùng typeof, instanceof, discriminated unions và type guards. Tuy nhiên, nếu có tác dụng phụ, aliasing hoặc dữ liệu ngoài thay đổi ở những điểm ngôn ngữ có thể quan sát, việc suy luận theo luồng phải tuân theo quy tắc cụ thể của bộ kiểm tra; không được suy rằng kiểu tĩnh chứng minh mọi dữ liệu runtime luôn hợp lệ.

## 9. Java, C++, Go và Rust: những chính sách chuyển kiểu khác nhau

Để hiểu một chương trình liên ngôn ngữ, không nên suy từ một ngôn ngữ sang ngôn ngữ khác. Cùng phép tính nhìn tương tự có thể có quy tắc promotion, phép cast, phạm vi giá trị hoặc hành vi lỗi khác nhau.

### 9.1. Java: numeric promotion và widening/narrowing

Trong Java, phép toán số học với các kiểu số nguyên nhỏ như byte, short và char có các quy tắc **binary numeric promotion**. Ví dụ:

~~~java
byte b = 10;

int c = b + 1;       // Kết quả b + 1 là int.
// byte d = b + 1;  // Lỗi biên dịch: không gán int sang byte tùy ý.

byte d = (byte) (b + 1);  // Cast tường minh.
System.out.println(d);   // 11
~~~

Dù b có kiểu byte, biểu thức b + 1 thường được tính theo kiểu int do quy tắc promotion, rồi mới có thể cast kết quả thành byte. Nếu giá trị nằm ngoài miền biểu diễn, cast thu hẹp từ int sang byte có thể cắt bỏ bit cao theo quy tắc Java và đổi giá trị.

~~~java
int value = 130;
byte result = (byte) value;
System.out.println(result); // -126 theo biểu diễn byte 8-bit có dấu.
~~~

Đây là một ví dụ mất thông tin do thu hẹp, không phải cách làm tròn thông thường. **Cast được viết rõ** không bảo đảm giá trị được bảo toàn.

Một phép chuyển **widening** như int sang long giữ chính xác giá trị int, nhưng một phép int sang float có thể mất độ chính xác:

~~~java
int n = 16777217;
float f = n;
System.out.println(f); // 1.6777216E7, tương đương 16777216.
~~~

Lý do: float nhị phân thông dụng chỉ có khoảng 24 bit độ chính xác significand, không biểu diễn chính xác mọi số nguyên lớn.

### 9.2. Java: hợp đồng khai báo khác dữ liệu parse

~~~java
String raw = "42";
int parsed = Integer.parseInt(raw);
double fraction = 3.0 / 2;
~~~

Integer.parseInt có thể ném NumberFormatException nếu chuỗi không hợp lệ hoặc ngoài miền int; việc khai báo biến int không tự động biến mọi chuỗi thành số. Java không mặc định chấp nhận cộng trực tiếp chuỗi chứa số với số để làm phép cộng số học; toán tử + kết hợp String có thể tạo phép nối chuỗi theo quy tắc của Java.

Một điểm quan trọng: **widening primitive conversion** có thể diễn ra ngầm khi phù hợp, nhưng **narrowing primitive conversion** trong nhiều ngữ cảnh đòi cast hoặc tuân theo ngoại lệ của ngôn ngữ. Ví dụ gán một **hằng số int có thể biểu diễn trong byte** có thể được chấp nhận mà không cần cast trong một số ngữ cảnh khai báo:

~~~java
byte small = 100;   // Hợp lệ: literal hằng nằm trong miền byte.
// byte huge = 200; // Không hợp lệ.
~~~

Không nên biến quy tắc “narrowing cần cast” thành mệnh đề tuyệt đối cho mọi biểu thức Java.

### 9.3. C++: auto suy luận kiểu nhưng không chuyển dữ liệu

~~~cpp
#include <iostream>

int main() {
    int a = 7;
    int b = 2;

    auto x = a / b;                       // x là int, giá trị 3.
    auto y = static_cast<double>(a) / b; // y là double, giá trị 3.5.

    std::cout << x << " " << y << "\n";
}
~~~

Từ khóa auto yêu cầu trình biên dịch **suy ra kiểu** từ biểu thức khởi tạo; nó không có nghĩa x là biến kiểu động. Trong ví dụ, phép chia a/b thực hiện phép chia nguyên, x có kiểu int. Phép static_cast<double>(a) là **chuyển kiểu tường minh**, khiến phép chia sau đó có toán hạng double.

### 9.4. C++: narrowing và khởi tạo bằng dấu ngoặc nhọn

C++ có cú pháp khởi tạo với dấu ngoặc nhọn giúp chặn một số phép thu hẹp:

~~~cpp
double value = 3.9;

// int a{value};         // Lỗi: narrowing conversion trong list-initialization.
int b = static_cast<int>(value); // Chủ động cắt phần thập phân.

static_assert(sizeof(char) >= 1);
~~~

Ở đây, static_cast<int> từ giá trị double hữu hạn 3.9 cho 3. Nhưng **không được mặc định** việc cast float/double sang số nguyên luôn hợp lệ: nếu giá trị nằm ngoài miền kiểu đích, phép chuyển floating-to-integer trong C++ có thể dẫn tới **hành vi không xác định (undefined behavior)** theo chuẩn tương ứng. Cần kiểm tra miền trước khi cast nếu đầu vào không đáng tin.

Đối với hệ C++, còn phải phân biệt static_cast, dynamic_cast, const_cast, reinterpret_cast. Chúng không cùng mục đích; một reinterpret_cast có thể chỉ thay cách diễn giải hoặc kiểu con trỏ mà **không chuyển đổi nội dung giá trị** theo nghĩa số học. Không nên dùng cast kiểu thấp để “sửa” cảnh báo kiểu nếu chưa hiểu mô hình bộ nhớ và quyền truy cập.

### 9.5. Go: suy luận kiểu từ khai báo ngắn nhưng chuyển số thường tường minh

~~~go
package main

import "fmt"

func main() {
    count := 7       // count được suy ra là int.
    fraction := 2.0  // fraction được suy ra là float64.

    result := float64(count) / fraction
    fmt.Println(result) // 3.5
}
~~~

Trong Go, count := 7 là cú pháp khai báo ngắn với kiểu được suy ra từ biểu thức. Nó **không** khiến count tự biến thành float64 khi tham gia một phép toán cần float64. Người viết phải nêu rõ float64(count) ở ví dụ này.

~~~go
var n int = 3
var f float64 = 2.0

// result := n + f // Lỗi kiểu với hai biến thuộc kiểu khác nhau.
result := float64(n) + f
_ = result
~~~

Go có các quy tắc riêng về **hằng số không định kiểu (untyped constants)**; một literal số có thể dùng ở một số ngữ cảnh mà không cần cast như biến đã mang kiểu cụ thể. Do đó đừng diễn giải “Go không chuyển ngầm giữa các kiểu số” thành “Go bắt buộc ghi kiểu cho mọi literal”.

### 9.6. Rust: suy luận kiểu đi cùng quy tắc chuyển đổi chặt

~~~rust
fn main() {
    let count = 7;          // Kiểu số có thể được suy ra theo ngữ cảnh.
    let count_f = count as f64;
    let result = count_f / 2.0;
    assert_eq!(result, 3.5);
}
~~~

Rust dùng **as** cho nhiều phép chuyển kiểu được phép ở mức ngôn ngữ, nhưng **as không có nghĩa chuyển đổi luôn kiểm tra không mất dữ liệu**.

~~~rust
fn main() {
    let large: i32 = 300;
    let narrowed = large as u8;
    assert_eq!(narrowed, 44);

    let checked = u8::try_from(large);
    assert!(checked.is_err());
}
~~~

Trong ví dụ, cast int sang u8 cắt bớt bit theo quy tắc của Rust, nên 300 trở thành 44; còn try_from biểu diễn chuyển đổi có kiểm tra miền, trả lỗi vì 300 không nằm trong [0,255].

Rust có quy tắc **suy luận và mặc định kiểu literal số**. Khi chưa có thêm ràng buộc, literal số nguyên thông thường thường mặc định i32 và literal số thực thường mặc định f64; nhưng các phép dùng sau đó có thể buộc một kiểu phù hợp khác trong các ngữ cảnh cho phép.

### 9.7. So sánh nhanh bốn ngôn ngữ

| Ngôn ngữ | Suy luận kiểu | Chuyển kiểu giữa kiểu số | Ví dụ cần cảnh giác |
| --- | --- | --- | --- |
| Java | var cho biến cục bộ ở ngữ cảnh hỗ trợ, generic inference | Có promotion/widening ngầm và cast thu hẹp | int/int rồi gán double vẫn là phép chia nguyên |
| C++ | auto, template argument deduction | Có implicit conversions và các loại cast | Narrowing, overload, tràn, UB khi chuyển vượt miền |
| Go | :=, suy luận từ biểu thức | Biến số kiểu khác thường đòi conversion rõ | Literal hằng không định kiểu khác biến mang kiểu |
| Rust | let, generic/type inference | Nhiều conversion cần as hoặc TryFrom/From | as thu hẹp có thể mất dữ liệu |

Bảng chỉ nêu **một số quy tắc cốt lõi**, không thay thế tài liệu phiên bản ngôn ngữ hoặc hợp đồng của chương trình. Một số cú pháp phụ thuộc phiên bản compiler/runtime; ví dụ Java var được hỗ trợ từ các phiên bản Java hiện đại phù hợp.

## 10. Python: kiểu động, chú giải kiểu và chuyển đổi dữ liệu

Trong Python, một đối tượng có kiểu lúc runtime, và một tên có thể được gán sang đối tượng kiểu khác. Việc dùng cú pháp chú giải không tự chạy phép chuyển kiểu.

### 10.1. Chú giải không tự đổi giá trị runtime

~~~python
count: int = "42"  # Python runtime thông thường vẫn cho gán.
assert count == "42"
assert isinstance(count, str)
~~~

Một công cụ kiểm tra kiểu tĩnh như mypy hoặc Pyright có thể báo lỗi cho gán này. Nhưng chỉ viết **: int** không làm runtime Python tự chuyển "42" thành 42, cũng không tự chèn một lệnh gọi int.

Muốn chuyển đổi:

~~~python
count: int = int("42")
assert count == 42
~~~

Đây là hai hành vi riêng: chú giải cho bộ kiểm tra kiểu và gọi int để parse.

### 10.2. Không có chuyển ngầm từ chuỗi số trong phép cộng

~~~python
try:
    result = "12" + 3
except TypeError:
    pass
else:
    raise AssertionError("Python phải báo lỗi cho string + int")
~~~

Khác JavaScript, Python không tự chọn nối chuỗi bằng cách đổi int thành str trong phép cộng giữa str và int. Muốn nối, người lập trình có thể gọi str(3); muốn tính tổng, phải parse int("12") hoặc một phương thức phù hợp.

~~~python
assert "12" + str(3) == "123"
assert int("12") + 3 == 15
~~~

Một dấu + duy nhất biểu diễn hai phép toán **với đầu vào và kết quả khác nhau**. Việc chuyển kiểu phải theo ý nghĩa nghiệp vụ, không chỉ để tránh lỗi.

### 10.3. Truthiness không phải cast an toàn từ chuỗi

~~~python
assert bool("") is False
assert bool("False") is True
assert bool("0") is True
assert bool(0) is False
assert bool([]) is False
~~~

bool("False") trả True vì một chuỗi không rỗng là truthy, **không phải** vì Python parse từ “False” thành boolean false. Nếu nhận từ cấu hình các chuỗi "true" hoặc "false", cần viết bộ parse rõ ràng:

~~~python
def parse_bool(text: str) -> bool:
    normalized = text.strip().lower()
    if normalized == "true":
        return True
    if normalized == "false":
        return False
    raise ValueError("Cần chuỗi true hoặc false")


assert parse_bool(" TRUE ") is True
assert parse_bool("False") is False
~~~

Nếu không xác định chính sách viết hoa, khoảng trắng và từ đồng nghĩa, có thể tạo ra các tình huống khó đoán giữa những thành phần khác nhau của hệ thống.

### 10.4. Bool là lớp con của int

~~~python
assert isinstance(True, int)
assert type(True) is bool
assert True + 1 == 2
~~~

Điều này là đặc điểm của mô hình kiểu Python. Nếu schema API yêu cầu kiểu int và **không chấp nhận boolean**, phép kiểm tra isinstance(x,int) một mình chưa đủ:

~~~python
def require_integer(value: object) -> int:
    if type(value) is not int:
        raise TypeError("Yêu cầu số nguyên, không chấp nhận bool")
    return value


assert require_integer(5) == 5
~~~

Sự tương thích kiểu theo kế thừa trong một ngôn ngữ có thể khác với các loại giá trị của định dạng trao đổi như JSON; không tự dựa vào quan hệ kế thừa Python để kết luận true là một số nguyên hợp lệ trong nghiệp vụ.

## 11. Suy luận kiểu tổng quát: ràng buộc, hợp nhất và kiểu đa hình

Một trình kiểm tra kiểu cho ngôn ngữ thực tế không chỉ suy luận literal. Nó có thể giải những **ràng buộc kiểu** do nhiều biểu thức tạo ra, từ đó suy ra kiểu của hàm và các biến.

### 11.1. Suy luận từ các ràng buộc đơn giản

Giả sử có hàm minh họa:

~~~text
fun double(x) = x + x
~~~

Nếu hệ kiểu chỉ có phép cộng Int+Int→Int, biểu thức tạo ràng buộc:

\[
type(x)=\mathrm{Int},
\qquad type(x+x)=\mathrm{Int}.
\]

Ta suy ra kiểu của hàm:

\[
double:\mathrm{Int}\to\mathrm{Int}.
\]

Trong một ngôn ngữ có kiểu số đa dạng và overload toán tử +, bộ kiểm tra có thể chưa suy ra một kiểu duy nhất hoặc cần ghi thêm ràng buộc “x hỗ trợ phép cộng”. Đây là điểm quan trọng: **kết quả suy luận phụ thuộc các quy tắc loại phép toán và mô hình kiểu của ngôn ngữ**.

### 11.2. Biến kiểu và phép hợp nhất (unification)

Một bộ suy luận có thể gán các biến kiểu tạm thời \(\alpha,\beta\). Giả sử:

\[
id(x)=x,
\]

hệ kiểu đa hình có thể suy ra:

\[
id:\alpha\to\alpha.
\]

Khi gọi id(3), đối số 3 đặt ràng buộc \(\alpha=\mathrm{Int}\), và kiểu kết quả là Int. Khi gọi id("a"), \(\alpha\) có thể được chọn là String cho lần sử dụng đó.

Một hệ suy luận kiểu theo phong cách Hindley–Milner thường xây dựng các ràng buộc và **hợp nhất** những cấu trúc kiểu tương ứng. Nó có thể khái quát hóa kiểu của một số định nghĩa let theo quy tắc của hệ, tạo **đa hình tham số** (*parametric polymorphism*). Tuy nhiên, đây không phải mô hình mô tả toàn bộ đặc điểm của C++, TypeScript, Java hoặc Rust; các ngôn ngữ đó bổ sung nhiều quy tắc về traits, overload, subtype, variance, constraint và giới hạn suy luận khác.

### 11.3. Kiểu tổng quát không cho phép mọi phép toán

Một hàm kiểu \(\alpha\to\alpha\) không tự có quyền cộng, so sánh hoặc in mọi \(\alpha\). Những phép toán cần khả năng nhất định phải được ghi thành **ràng buộc**. Ví dụ, một hàm tìm phần tử lớn nhất cần một quan hệ so sánh phù hợp với kiểu phần tử; trong Java/Rust/TypeScript/C++ cách thể hiện ràng buộc là khác nhau.

Đây là lý do “generic” không có nghĩa “bỏ qua kiểm tra kiểu”. Một hệ generic an toàn biểu diễn **những thao tác hợp lệ** cho những kiểu được chọn.

### 11.4. Occurs check và kiểu tự tham chiếu

Trong unification của kiểu hữu hạn thông thường, không thể giải ràng buộc:

\[
\alpha=\alpha\to\beta
\]

bằng một kiểu hữu hạn đơn giản, vì \(\alpha\) sẽ chứa chính nó như một phần cấu trúc kiểu. Bộ hợp nhất cần một kiểm tra tương tự **occurs check** để tránh xây dựng kiểu vô hạn ngoài mô hình cho phép.

Chi tiết này cho thấy suy luận kiểu không chỉ là nhìn một literal rồi gán nhãn; nó có thể là quá trình **giải bài toán ràng buộc** có quy tắc và giới hạn.

### 11.5. Khi nào vẫn cần chú giải?

Một bộ suy luận không thể luôn xác định duy nhất kiểu phù hợp. Ví dụ, danh sách rỗng có thể chứa phần tử thuộc nhiều kiểu khác nhau:

~~~text
let items = []
~~~

Từ chính danh sách rỗng, có thể thiếu thông tin về **kiểu phần tử**. Một ngôn ngữ có thể cho phép suy luận từ ngữ cảnh dùng sau, yêu cầu chú giải, mặc định một kiểu hoặc áp dụng quy tắc đặc biệt. Không được khẳng định “suy luận kiểu luôn đoán ra ý định của lập trình viên”.

**Chú giải kiểu vẫn hữu ích** cho hợp đồng API công khai, tài liệu hóa miền dữ liệu và kiểm soát thay đổi khi code lớn lên, kể cả khi trình biên dịch có thể suy luận tại một vị trí.

## 12. Null, optional type và suy luận theo nhánh

Dữ liệu có thể **vắng mặt**, mang giá trị null hoặc nằm ngoài miền hợp lệ. Việc hệ kiểu cho phép một kiểu nullable không có nghĩa null được tự chuyển thành giá trị mặc định.

### 12.1. Kiểu nullable là ràng buộc rõ ràng

Trong TypeScript khi bật strictNullChecks:

~~~typescript
function greet(name: string | null): string {
  if (name === null) {
    return "Xin chào khách";
  }
  return "Xin chào " + name;
}
~~~

Trong nhánh name === null, biến được xác định là null; ở nhánh sau, bộ kiểm tra có thể **thu hẹp (narrow)** kiểu sang string. Không có phép chuyển null thành chuỗi xảy ra trong nhánh thứ hai: chỉ có việc **loại trừ khả năng null** dựa trên điều kiện.

Nếu tắt một số chế độ kiểm tra kiểu, bảo đảm có thể yếu hơn. Một ngôn ngữ hỗ trợ null safety không tự làm dữ liệu biên API đáng tin: vẫn cần parse và xác thực giá trị JSON thật.

### 12.2. Optional không giống chuyển đổi sang null

Trong JSON, hai thông điệp:

~~~json
{}
~~~

~~~json
{"name": null}
~~~

có cấu trúc khác nhau: ở cái đầu, field name **thiếu**; ở cái sau, field có mặt với giá trị null. Trong TypeScript, một thuộc tính tùy chọn như name?: string có ngữ nghĩa kiểu phụ thuộc cấu hình kiểm tra và quy tắc optional properties; ở runtime JavaScript, một object không có thuộc tính và một object có thuộc tính mang giá trị undefined cũng không hoàn toàn giống nhau khi kiểm tra sự có mặt.

Không được dùng cast kiểu để che khác biệt này. Nếu nghiệp vụ cần phân biệt **không gửi**, **yêu cầu xóa** và **đã biết rỗng**, cần mô hình dữ liệu rõ ở tầng tiếp nhận.

### 12.3. Nullable với dữ liệu sai kiểu

Một trường score có thể được định nghĩa:

\[
score:\ Option(\mathrm{Integer}),
\qquad 0\le score\le100\text{ khi có giá trị}.
\]

Khi score bị thiếu hoặc null, ứng dụng có thể dùng None hoặc nhánh vắng mặt theo hợp đồng. Nhưng chuỗi "abc" không phải điểm hợp lệ chỉ vì trường “có thể không có giá trị”. Nếu dữ liệu ngoài chứa chuỗi, việc chuyển sang số phải có **nhánh lỗi tường minh**, không được mặc định parse không được thì trả 0.

### 12.4. Type assertion không phải null check

Trong TypeScript, cú pháp non-null assertion như value! có thể yêu cầu bộ kiểm tra bỏ khả năng null/undefined tại vị trí dùng. Nó **không thực hiện kiểm tra runtime hoặc tạo giá trị mới**.

~~~typescript
declare const maybeName: string | null;

// Nếu maybeName là null, gọi thuộc tính sẽ lỗi runtime:
// const length = maybeName!.length;
~~~

Muốn xử lý đáng tin cậy, dùng điều kiện hoặc một kiểu kết quả lỗi rõ ràng, chứ không chỉ yêu cầu bộ kiểm tra tin rằng giá trị không null.

### 12.5. Giá trị mặc định cũng có ngữ nghĩa khác nhau

~~~javascript
const a = null ?? "unknown";
const b = 0 ?? 100;
const c = "" ?? "fallback";

console.assert(a === "unknown");
console.assert(b === 0);
console.assert(c === "");
~~~

Toán tử nullish coalescing của JavaScript xử lý **null và undefined** ở phía trái; nó không thay thế mọi giá trị falsy. Do đó khác với dùng toán tử OR theo cách có thể thay cả 0, false và chuỗi rỗng.

Khi chuẩn hóa dữ liệu, phải ghi rõ **trường nào được thay bằng default** và liệu việc điền default có làm mất sự khác nhau giữa “chưa biết” và “đã biết bằng 0” không.

## 13. Type inference, casting và quyền sở hữu dữ liệu

Ở một số hệ thống kiểu, không phải phép chuyển nào cũng liên quan đến số học. Cần phân biệt **chuyển cách nhìn kiểu**, **thay đổi giá trị**, **thay đổi biểu diễn**, **kiểm tra kiểu động** và **cấp phát bản sao mới**.

### 13.1. Upcast và downcast trong hệ kiểu đối tượng

Nếu Dog là subtype của Animal, một upcast từ Dog sang Animal có thể được chấp nhận mà không cần đổi bản thân đối tượng:

~~~text
Dog is-a Animal

Dog object -> Animal reference
~~~

Giá trị runtime vẫn có thể là cùng một Dog object, nhưng **kiểu nhìn qua tham chiếu** cho phép ít phép toán hơn. Đây không phải chuyển đổi byte của Dog thành byte của Animal theo cùng nghĩa với chuyển chuỗi sang số.

Ngược lại, **downcast** từ Animal sang Dog có thể cần kiểm tra runtime hoặc một cast được cho phép bởi ngôn ngữ. Nếu đối tượng thật không thuộc kiểu Dog phù hợp, phép kiểm tra có thể thất bại.

### 13.2. Java instanceof và cast tham chiếu

~~~java
Object value = "hello";

if (value instanceof String) {
    String text = (String) value;
    System.out.println(text.length());
}
~~~

Phép instanceof kiểm tra động đối tượng thuộc kiểu tương thích, sau đó cast cho phép dùng tham chiếu như String. **Đối tượng chuỗi không phải được tạo lại** chỉ do cast tham chiếu. Nếu value không phải String, cast không phù hợp có thể ném ClassCastException.

### 13.3. Type guard kiểm tra runtime trong TypeScript

~~~typescript
const raw: unknown = { id: 7 };

function hasNumericId(x: unknown): x is { id: number } {
  return (
    typeof x === "object" &&
    x !== null &&
    "id" in x &&
    typeof x.id === "number"
  );
}

if (hasNumericId(raw)) {
  console.assert(raw.id === 7);
}
~~~

Ở ví dụ, type guard dựa vào **kiểm tra runtime** và được khai báo để bộ kiểm tra TypeScript thu hẹp kiểu. Ngay cả vậy, nó chỉ kiểm tra id là number, **chưa kiểm tra** id là số nguyên, hữu hạn, dương hoặc đã xác minh trong DB.

Một type assertion thuần túy không thực hiện các phép kiểm tra này, vì vậy không nên dùng assertion thay validator ở biên dữ liệu.

### 13.4. Đổi biểu diễn bit không đồng nghĩa chuyển giá trị

Một số ngôn ngữ có cơ chế “reinterpret bit pattern” hoặc “bitcast”. Ví dụ các bit 0x3F800000 khi được xem là float32 theo IEEE 754 có thể biểu diễn 1.0. Nhưng một phép cast số nguyên 0x3F800000 sang float theo **chuyển đổi số học** sẽ tạo số thực mang giá trị của số nguyên đó, không phải 1.0.

**Bitcast** và **numeric conversion** là hai phép toán khác:

- Numeric conversion nhằm diễn giải **giá trị toán học** theo kiểu đích, có thể làm tròn/thu hẹp.
- Bitcast nhằm giữ một bố trí bit và thay cách diễn giải, cần các điều kiện về độ dài và hợp lệ của biểu diễn.

Việc đọc dữ liệu nhị phân trên mạng hoặc tệp còn liên quan đến **byte order, alignment, padding và chuẩn định dạng**. Không được cho rằng chuyển con trỏ hoặc cast số đơn giản sẽ tạo dữ liệu có định dạng chuẩn trên mọi nền tảng.

## 14. Kiểu dữ liệu và đại lượng có đơn vị

Một số lỗi nguy hiểm không phải do parse thất bại mà do **hai giá trị cùng kiểu số nhưng khác ý nghĩa** được trộn với nhau.

### 14.1. Mét và giây đều có thể là number

~~~typescript
function travelDistance(speed: number, seconds: number): number {
  return speed * seconds;
}
~~~

Hàm có thể tính quãng đường nếu speed là mét/giây và seconds là giây. Nhưng nếu speed được truyền với đơn vị km/giờ, kết quả số có thể hợp lệ về kiểu và sai rất xa về vật lý.

**Suy luận kiểu number không thể tự suy ra đơn vị đo** nếu hệ kiểu không mô hình hóa đơn vị.

### 14.2. Dùng kiểu mang ngữ nghĩa

Ở mức khái niệm, có thể khai báo:

~~~text
type Meters
type Seconds
type MetersPerSecond

multiply(MetersPerSecond, Seconds) -> Meters
~~~

Khi đó, gọi hàm bằng KilometerPerHour có thể cần **phép chuyển đơn vị tường minh**. Phép chuyển này khác chuyển kiểu máy: từ km/giờ sang m/giây có công thức:

\[
v_{\mathrm{m/s}}=\frac{v_{\mathrm{km/h}}}{3{,}6}.
\]

Chuyển đơn vị có thể kèm làm tròn, chọn độ chính xác và kiểm tra miền. Trong hệ thống tài chính, điều tương tự xảy ra với **các loại tiền tệ**; 100 USD và 100 VND cùng là con số nhưng không thể cộng trực tiếp theo nghĩa tiền tệ mà không có quy tắc quy đổi.

### 14.3. Các kiểu nominal và structural

Trong **hệ kiểu nominal**, danh tính kiểu có thể được xác định theo tên khai báo hoặc quan hệ kế thừa được công bố. Trong **hệ kiểu structural**, khả năng tương thích có thể được xác định bởi **cấu trúc những trường/phép toán** cần có.

Hai kiểu cấu trúc giống nhau như:

~~~text
type UserId = integer
type ProductId = integer
~~~

nếu chỉ là alias thông thường có thể không tạo khác biệt kiểm tra. Một số ngôn ngữ hỗ trợ **newtype/branded type** để ngăn truyền ProductId vào nơi cần UserId dù cả hai dùng số nguyên bên dưới.

Không nên coi suy luận kiểu có thể tự bảo vệ mọi khái niệm nghiệp vụ; điều đó phụ thuộc **độ biểu đạt của kiểu và cách khai báo**.

## 15. SQL: CAST, chuyển đổi ngầm và câu truy vấn

SQL cũng có kiểu dữ liệu và các phép chuyển. Hệ quản trị có thể cho phép **CAST(expression AS type)** hoặc một hàm chuyển kiểu riêng. Các quy tắc coercion giữa text, integer, decimal, timestamp khác nhau đáng kể giữa DBMS và phiên bản.

### 15.1. Chuyển chuỗi sang số trong SQL

~~~sql
SELECT CAST('42' AS INTEGER) AS quantity;
~~~

Đây là yêu cầu tường minh chuyển chuỗi sang kiểu INTEGER theo quy tắc DBMS. Nếu chuỗi không hợp lệ hoặc nằm ngoài miền biểu diễn, DBMS có thể báo lỗi, trả kết quả theo chính sách riêng hoặc cung cấp biến thể TRY_CAST/SAFE_CAST tùy hệ thống.

Không được viết truy vấn giả định **mọi** hệ SQL đều xử lý text không hợp lệ như nhau.

### 15.2. Decimal và float có ý nghĩa khác

Với dữ liệu tiền, DECIMAL/NUMERIC thường được chọn để biểu diễn số thập phân cố định/độ chính xác theo ràng buộc của DBMS, trong khi FLOAT/DOUBLE có thể là số dấu phẩy động xấp xỉ. Ví dụ số thập phân 0.1 không có biểu diễn nhị phân hữu hạn chính xác trong nhiều kiểu float.

~~~sql
CREATE TABLE order_lines (
    quantity INTEGER NOT NULL,
    unit_price DECIMAL(12, 2) NOT NULL
);
~~~

Dùng DECIMAL không tự bảo đảm tất cả quy tắc tài chính: còn phải xác định **đơn vị tiền, quy tắc làm tròn, thuế, mức tối đa và thao tác tổng hợp**. Việc cast từ một kiểu sang kiểu khác có thể làm tròn theo quy tắc của DBMS.

### 15.3. Chuyển kiểu ngầm có thể làm đổi hiệu năng truy vấn

Một số hệ quản trị có thể tự chuyển toán hạng khi so sánh cột số với tham số dạng chuỗi; hệ khác từ chối hoặc có quy tắc ưu tiên kiểu riêng. Nếu quy tắc khiến DBMS áp dụng hàm chuyển đổi **trên từng giá trị cột**, việc tận dụng chỉ mục có thể bị ảnh hưởng, tùy kế hoạch thực thi và công nghệ.

Ví dụ khái niệm:

~~~sql
-- Cột user_id có kiểu INTEGER.
SELECT *
FROM users
WHERE user_id = CAST('42' AS INTEGER);
~~~

Đảm bảo tham số được cung cấp đúng kiểu giúp hợp đồng API/DB rõ hơn. Không nên khẳng định mọi biểu thức có CAST đều vô hiệu hóa chỉ mục; điều đó phụ thuộc **vị trí phép chuyển, kiểu cột, DBMS, thống kê và optimizer**.

### 15.4. NULL là trường hợp riêng, không phải số 0

Trong SQL, NULL không phải một số hoặc chuỗi giá trị bình thường. Phép so sánh với NULL thường cho UNKNOWN theo logic ba giá trị; chuyển chuỗi rỗng thành số hoặc lấy COALESCE(value,0) là **quy tắc biến đổi dữ liệu** cần được phép bởi nghiệp vụ.

Đặc biệt, đừng tự biến điểm số thiếu thành 0 trước khi tính AVG nếu 0 chỉ biểu thị điểm được xác nhận là 0. Type inference và CAST không quyết định quy tắc cho **dữ liệu không có giá trị**.

## 16. Những nguy cơ về độ chính xác, giới hạn và an toàn

### 16.1. 2 mũ 53 và số nguyên lớn

JavaScript Number thường dựa trên số dấu phẩy động nhị phân 64-bit. Một số nguyên lớn có thể không được giữ chính xác:

~~~javascript
console.assert(Number.MAX_SAFE_INTEGER === 9007199254740991);

const accurate = BigInt("9007199254740993");
const rounded = Number(accurate);

console.assert(rounded === 9007199254740992);
~~~

Đây không phải lỗi cú pháp hay lỗi suy luận kiểu. Number vẫn là kiểu number hợp lệ; chính **giới hạn độ chính xác biểu diễn** làm kết quả khác giá trị nguyên ban đầu. Với ID hoặc số tiền lớn, cần dùng kiểu và định dạng phù hợp, tránh chuyển vòng qua Number nếu yêu cầu chính xác tuyệt đối.

### 16.2. 0.1 + 0.2 trong dấu phẩy động

~~~javascript
console.assert(0.1 + 0.2 !== 0.3);
console.assert(Math.abs((0.1 + 0.2) - 0.3) < 1e-12);
~~~

Kết quả không bằng chính xác do cách biểu diễn nhị phân và làm tròn, không phải do “JavaScript suy luận sai kiểu”. Java, Python, C++ và các ngôn ngữ khác dùng phép số học dấu phẩy động tương tự cũng có vấn đề xấp xỉ theo định dạng/hệ số học được chọn.

Một phép chuyển ngầm từ số nguyên sang float trong phép toán hỗn hợp có thể làm các giả định về chính xác thay đổi. Đối với số tiền, có thể dùng số nguyên theo đơn vị nhỏ nhất hoặc kiểu decimal phù hợp và quy tắc làm tròn rõ ràng.

### 16.3. Tràn số nguyên và khác biệt ngôn ngữ

Với kiểu số nguyên **có độ dài bit cố định**, phép toán có thể vượt miền biểu diễn. Các ngôn ngữ khác nhau có thể:

- Báo lỗi hoặc ném ngoại lệ theo một số phép toán/chế độ kiểm tra.
- Quay vòng theo modulo đối với kiểu/phép toán cụ thể.
- Có hành vi không xác định trong một số điều kiện.
- Cung cấp hàm checked/saturating/wrapping riêng.
- Dùng số nguyên tùy ý như int của Python, nhưng chịu giới hạn RAM và thời gian.

Không được áp dụng một quy tắc “int tràn thì quay về 0” chung cho mọi ngôn ngữ. **Trước khi cast thu hẹp hoặc cộng số lớn**, phải biết kiểu máy, miền biểu diễn và quy tắc khi vượt miền.

### 16.4. Cast có thể che lỗi dữ liệu bên ngoài

Một API nhận:

~~~json
{"quantity": "2kg"}
~~~

Nếu dùng parseInt trong JavaScript, kết quả có thể thành số 2 và phần "kg" bị bỏ. Nếu schema quy định quantity là **số nguyên thuần**, phép chuyển ấy có thể tạo **sự chấp nhận sai**. Hệ thống cần:

1. Xác thực trường có mặt và đúng dạng cho phép.
2. Parse theo chính sách cú pháp được công bố.
3. Kiểm tra miền số, tính hữu hạn và tính nguyên.
4. Kiểm tra giới hạn nghiệp vụ.
5. Lưu giá trị theo kiểu không mất độ chính xác ngoài ý định.

**Trình kiểm tra kiểu không thay thế validator ở biên dữ liệu.** Chuỗi có thể ép thành số nhưng chưa chắc phù hợp với ý nghĩa của thông tin nguồn.

### 16.5. Chuyển kiểu không tự chống injection

Khi nhận dữ liệu từ người dùng để tạo câu truy vấn SQL, gọi int hoặc Number đôi khi giúp giới hạn một loại dữ liệu, nhưng không phải phương án tổng quát chống SQL injection. Cần dùng **truy vấn có tham số**, binding theo kiểu do DB driver hỗ trợ và kiểm soát quyền. Giá trị text không nên được ghép trực tiếp thành câu SQL chỉ vì đã được “ép kiểu” ở một tầng.

Với HTML, URL hoặc shell cũng cần phương pháp an toàn phù hợp **ngữ cảnh đầu ra**, không phải chỉ cast kiểu rồi xem là sạch. Kiểu dữ liệu tĩnh và chuyển đổi số học giải quyết vấn đề **khác** với escaping, parameterization và phân quyền.

## 17. Quy trình phân tích một biểu thức có suy luận hoặc chuyển kiểu

Khi gặp một biểu thức khó hiểu, đừng chỉ hỏi “nó có chạy được không?”. Có thể lần lượt phân tích:

**Bước 1 — Xác định ngôn ngữ và phiên bản.** Cùng dấu + hoặc cùng cú pháp cast có thể khác ngữ nghĩa giữa Python, JavaScript, Java, C++, Go và Rust; một phiên bản ngôn ngữ mới cũng có thể thay đổi một số quy tắc.

**Bước 2 — Viết rõ kiểu nguồn.** Ví dụ biến input là string, number, int32, bigint, decimal hay một union type? Nếu dữ liệu đến từ JSON hoặc database, đừng giả định chú giải kiểu đã xác thực runtime.

**Bước 3 — Xác định ngữ cảnh cần kiểu gì.** Đó là phép gán, lời gọi hàm, toán tử, điều kiện, phép so sánh, một biểu thức generic hay kiểu kết quả dự kiến?

**Bước 4 — Phân biệt suy luận kiểu với chuyển đổi.** Nếu chỉ cần xác định kiểu từ literal hoặc ràng buộc, đó là inference. Nếu giá trị cần đổi biểu diễn hoặc ý nghĩa trước khi dùng, xác định phép conversion/coercion nào được phép.

**Bước 5 — Tìm điểm chuyển thực sự.** Phép chia số nguyên có thể diễn ra **trước** khi gán sang float. Ngược lại, nếu một toán hạng được đổi sang float trước khi chia, kết quả sẽ khác. Hãy xác định kiểu của **từng biểu thức con**, không chỉ kiểu biến đích.

**Bước 6 — Kiểm tra mất thông tin.** Trước khi cast, hỏi: có giảm số bit không, có làm tròn không, có cắt phần lẻ không, có tràn không, có mất số 0 đầu, có chuyển từ null sang 0, có mất đơn vị đo không?

**Bước 7 — Xác định cách xử lý thất bại.** Parse có thể ném ngoại lệ, trả lỗi, tạo NaN, trả Option/Result hoặc thực hiện conversion theo quy tắc cụ thể. Đừng gộp lỗi dữ liệu thành giá trị 0 nếu hợp đồng không cho phép.

**Bước 8 — Kiểm tra tính hợp lệ nghiệp vụ.** Dù đã có kiểu int, lượng đặt hàng vẫn có thể âm; dù đã có number, giá tiền vẫn có thể NaN, vô cực hoặc không đúng đơn vị.

**Bước 9 — Xem xét tối ưu và triển khai.** Trong hệ CSDL, cast và quy tắc ưu tiên kiểu có thể ảnh hưởng cách tận dụng chỉ mục; trong phần mềm hệ thống, cast sai có thể ảnh hưởng an toàn bộ nhớ; trong API, kiểu JSON được quyết định khi serialize.

**Bước 10 — Thiết kế ca kiểm thử biên.** Kiểm thử chuỗi rỗng, dấu âm, số rất lớn, giá trị ngoài miền, null, undefined, boolean, Unicode, NaN, vô cực và dữ liệu sai cú pháp theo từng ngôn ngữ và hợp đồng cụ thể.

### 17.1. Mẫu phân tích bằng tay

~~~text
Biểu thức: ...........................
Ngôn ngữ và phiên bản: ..............
Kiểu toán hạng trái/phải: ...........
Kiểu ngữ cảnh yêu cầu: ..............

Bộ kiểm tra có suy luận gì?
  - Kiểu biến / biểu thức con:
  - Ràng buộc suy ra từ toán tử / lời gọi:

Phép chuyển có xảy ra không?
  - Tường minh hay ngầm định:
  - Nguồn -> đích:
  - Thời điểm / vị trí biểu thức:

Kết quả:
  - Kiểu kết quả:
  - Giá trị trong ví dụ:
  - Có làm tròn/cắt/tràn/mất dữ liệu không?

Thất bại:
  - Lỗi kiểu / lỗi parse / lỗi runtime?
  - Cách xử lý đã xác định:

Kiểm tra nghiệp vụ và thử nghiệm:
  - Trường hợp bình thường:
  - Trường hợp biên:
~~~

### 17.2. Ví dụ điền mẫu: tính trung bình hai số nguyên

~~~java
int a = 5;
int b = 2;

double wrong = a / b;
double correct = ((double) a) / b;
~~~

- Kiểu a,b: int; kiểu biến nhận wrong/correct: double.
- Trong a/b: phép chia nguyên, kết quả int bằng 2; sau đó có chuyển ngầm int→double thành 2.0.
- Trong ((double)a)/b: có cast tường minh a sang double; b được chuyển phù hợp cho phép chia double, kết quả 2.5.
- Nếu mục tiêu tính trung bình số thực, phải **chuyển trước phép chia**, không chỉ chọn biến đích double.
- Với số nguyên rất lớn, còn cần kiểm tra tổng/phép chia có tràn hoặc mất độ chính xác không; một công thức khác hoặc kiểu dữ liệu phù hợp có thể cần thiết.

## 18. Bảng tổng hợp: suy luận, chuyển đổi và kiểm tra

| Tình huống | Cơ chế chính | Giá trị runtime có thể thay đổi? | Nhận xét |
| --- | --- | --- | --- |
| TypeScript: const x = 10 | Suy luận kiểu | Không do inference | Có thể suy ra literal type theo ngữ cảnh |
| TypeScript: const x: number = 10 | Chú giải kiểu | Không do annotation | Ghi ràng buộc kiểu rõ ràng |
| TypeScript: raw as string | Type assertion | Không do assertion | Không phải validator hay parser |
| TypeScript: Number("10") | Chuyển đổi tường minh | Có | Tạo number từ chuỗi theo quy tắc JS |
| JavaScript: "10" + 1 | Coercion/ngữ nghĩa + | Có | Kết quả "101", không phải 11 |
| JavaScript: "10" - 1 | Coercion số học | Có | Kết quả 9 |
| JavaScript: 10 == "10" | So sánh lỏng | Có thể có coercion | True theo quy tắc == |
| JavaScript: 10 === "10" | So sánh nghiêm | Không dùng cùng coercion của == | False |
| Python: x: int = "10" | Chú giải không kiểm tra runtime | Không do annotation | Runtime có thể vẫn là str |
| Python: int("10") | Parse tường minh | Có | Có thể phát sinh ValueError |
| Python: bool("false") | Truthiness | Có | True, không parse từ false |
| Java: double x = 5 / 2 | Phép chia int rồi widening | Có ở phép gán | x là 2.0 |
| Java: double x = (double)5 / 2 | Cast và numeric promotion | Có | x là 2.5 |
| C++: auto x = 5 / 2 | Suy luận kiểu từ phép chia int | Không do auto | x là int, giá trị 2 |
| Go: x := 5 | Suy luận kiểu từ khai báo | Không do inference | x thường là int trong ngữ cảnh này |
| Rust: 300_i32 as u8 | Cast thu hẹp | Có, mất thông tin | Kết quả 44 |
| SQL: CAST('10' AS INTEGER) | CAST tường minh | Có | Hành vi lỗi theo DBMS |
| SQL: COUNT(column) với NULL | Quy tắc tổng hợp | Không phải inference | Bỏ qua giá trị NULL theo ngữ nghĩa thông dụng |

Bảng không thể diễn tả mọi quy tắc về các toán tử, overload và đặc điểm phiên bản. Giá trị lớn nhất của bảng là **biết nên tìm hiểu điều gì**, tránh gộp khái niệm chỉ vì các biểu thức trông tương tự.

## 19. Những ngộ nhận cần tránh

| Ngộ nhận | Vấn đề | Cách hiểu đúng |
| --- | --- | --- |
| “Suy luận kiểu có nghĩa chương trình tự đổi giá trị sang kiểu đúng” | Lẫn type inference với conversion | Inference xác định kiểu; chuyển đổi cần quy tắc riêng |
| “Có chú giải kiểu thì Python runtime sẽ từ chối mọi gán sai kiểu” | Chú giải thường không được enforce tự động | Cần bộ kiểm tra tĩnh hoặc xác thực runtime |
| “Dùng TypeScript as number sẽ biến chuỗi thành số” | Type assertion bị xóa khi biên dịch JS | Dùng Number/parse có kiểm tra |
| “Suy luận kiểu là dấu hiệu của ngôn ngữ kiểu động” | Nhiều ngôn ngữ kiểu tĩnh suy luận kiểu | Phân biệt thời điểm kiểm tra với cách cung cấp thông tin kiểu |
| “Tường minh nghĩa là không mất dữ liệu” | Cast có thể cắt/tràn/làm tròn | Kiểm tra miền và độ chính xác |
| “Widening luôn giữ chính xác giá trị” | int lớn sang float có thể mất bit | Xem miền biểu diễn chính xác |
| “Biến double nhận kết quả chia int thì phép chia sẽ có phần thập phân” | Phép toán có thể đã xong dưới kiểu int | Đổi toán hạng trước khi chia |
| “Trong mọi ngôn ngữ, số + chuỗi đều giống nhau” | JavaScript, Python, Java khác quy tắc | Theo ngữ nghĩa ngôn ngữ thực tế |
| “Giá trị truthy/falsy là boolean đã được parse” | bool("false") trong Python là True | Phân biệt truthiness và parse |
| “parseInt xác thực toàn chuỗi là số nguyên” | Có thể chấp nhận tiền tố hợp lệ | Xác thực định dạng toàn bộ dữ liệu |
| “NaN thuộc kiểu number nghĩa là số hợp lệ” | NaN không phải số hữu hạn bình thường | Kiểm tra Number.isFinite và miền |
| “0, null, undefined, missing là cùng một trạng thái” | Mất thông tin quan trọng | Dùng hợp đồng dữ liệu và kiểm tra presence |
| “Có kiểu number nghĩa là đơn vị đo đúng” | Hệ kiểu cơ bản không biết mét/giây | Thiết kế kiểu miền và chuyển đơn vị rõ |
| “Một bitcast là một numeric cast” | Một bên thay cách đọc bit, một bên chuyển giá trị | Không dùng lẫn |
| “Một generic có thể dùng mọi phép toán trên mọi kiểu” | Cần ràng buộc về phép toán | Thể hiện constraint phù hợp |
| “Mọi kiểu đều có thể suy luận không cần annotation” | Có ngữ cảnh thiếu thông tin hoặc mơ hồ | Dùng chú giải khi cần |
| “Cast trong SQL luôn phá chỉ mục” | Phụ thuộc vị trí cast và optimizer | Xem kế hoạch thực thi và DBMS |
| “Ép kiểu loại bỏ nguy cơ injection” | Injection là vấn đề ngữ cảnh truy vấn/đầu ra | Dùng parameterized queries và an toàn theo ngữ cảnh |
| “Có kiểu đúng là dữ liệu nghiệp vụ đúng” | Có thể sai range, format hoặc quan hệ | Kiểm tra schema và bất biến |

## 20. Bài tập thực hành và hướng giải

### Bài tập 1 — Phân biệt ba cơ chế

Hãy phân loại các hành động:

~~~text
A. Trình kiểm tra suy ra x có kiểu int từ 42.
B. Người viết gọi int("42") trong Python.
C. Java chuyển byte thành int trong phép toán số.
D. Người viết TypeScript gắn as number cho một expression.
E. SQL nhận CAST('42' AS INTEGER).
~~~

**Đáp án:** A là suy luận kiểu; B và E là chuyển đổi tường minh; C là chuyển kiểu/promotion ngầm định theo quy tắc Java; D là type assertion (chú giải cách kiểm tra kiểu), **không phải** chuyển dữ liệu runtime.

### Bài tập 2 — Phép cộng JavaScript

Dự đoán kết quả và lý do:

~~~javascript
const a = "4" + 2;
const b = "4" - 2;
const c = Number("4") + 2;
const d = String(4) + 2;
~~~

**Đáp án:** a là "42"; b là 2; c là 6; d là "42". Trong a và d, phép cộng nối chuỗi; trong b, phép trừ ép toán hạng sang số; trong c, Number chuyển chuỗi sang number trước khi cộng. Không có một “kiểu cố định mới” được suy ra cho chuỗi nguồn chỉ vì một phép toán dùng nó.

### Bài tập 3 — Python và truthiness

Giải thích giá trị của:

~~~python
x = bool("false")
y = bool("")
z = int("08")
~~~

**Đáp án:** x=True vì chuỗi "false" không rỗng, y=False vì chuỗi rỗng falsy, z=8 vì int parse chuỗi thập phân "08". Đây là ba quy tắc khác nhau; bool không parse ngữ nghĩa từ "false". Nếu ứng dụng cần boolean từ text, nên dùng hàm parse có danh sách giá trị chấp nhận rõ ràng.

### Bài tập 4 — Chia nguyên trong Java

~~~java
int a = 9;
int b = 4;
double x = a / b;
double y = (double) a / b;
~~~

Tính x và y, giải thích thứ tự chuyển kiểu.

**Đáp án:** x=2.0 vì a/b chia nguyên bằng 2 rồi được chuyển sang double; y=2.25 vì a được cast sang double trước, phép chia diễn ra theo số thực. Kiểu của biến đích không retroactively đổi phép chia đã thực hiện.

### Bài tập 5 — Rust narrowing

Cho:

~~~rust
let n: i32 = 258;
let value = n as u8;
~~~

Giá trị value là gì? Nếu mục tiêu là chỉ chấp nhận số nằm trong miền u8, nên dùng gì?

**Đáp án:** value=2, vì cast số nguyên sang u8 giữ các bit thấp tương ứng modulo \(2^8=256\) cho trường hợp này. Nếu cần thất bại khi vượt miền, dùng u8::try_from(n) rồi xử lý Result.

### Bài tập 6 — C++ auto và phép toán

~~~cpp
int x = 5;
int y = 2;
auto first = x / y;
auto second = static_cast<double>(x) / y;
~~~

Kiểu và giá trị của first, second là gì?

**Đáp án:** first là int giá trị 2; second là double giá trị 2.5. auto suy ra kiểu từ biểu thức đã có ngữ nghĩa; nó không làm phép toán tự chuyển thành số thực.

### Bài tập 7 — TypeScript assertion

Vì sao đoạn sau không bảo đảm an toàn runtime?

~~~typescript
const raw: unknown = "123";
const id = raw as number;
~~~

**Đáp án:** as number chỉ là lời khẳng định ở tầng kiểm tra kiểu, không gọi parser. Runtime vẫn giữ chuỗi "123". Cần kiểm tra typeof và/hoặc gọi Number với các ràng buộc như Number.isSafeInteger, miền ID, và quy tắc xử lý chuỗi đầu vào.

### Bài tập 8 — Chuyển số nguyên lớn sang float

Một hệ xử lý ID nguyên \(2^{53}+1\). Tại sao không nên đưa ID qua JavaScript Number rồi so sánh bằng một số khác?

**Đáp án:** Number có độ chính xác nhị phân hữu hạn; \(2^{53}+1\) không được biểu diễn chính xác và có thể bị làm tròn thành \(2^{53}\). Hai ID nguyên khác nhau có thể trở nên không phân biệt khi chuyển sang Number. Có thể dùng chuỗi định danh hoặc BigInt trong các chặng hỗ trợ; luôn quy định cách serialize.

### Bài tập 9 — Nullable và empty

Một API nhận hai payload:

~~~json
{"tags": null}
~~~

~~~json
{"tags": []}
~~~

Có thể tự xem chúng như nhau vì cả hai “không có tag” không?

**Đáp án:** Không tự động. null có thể nghĩa chưa biết hoặc chưa xác định; [] là một mảng rỗng được cung cấp rõ. Chỉ hợp nhất chúng khi **hợp đồng nghiệp vụ nói rõ tương đương**, đồng thời chấp nhận mất thông tin phân biệt.

### Bài tập 10 — Generic và ràng buộc

Tại sao hàm generic identity có thể nhận nhiều kiểu, nhưng một hàm generic dùng toán tử + lại cần các ràng buộc bổ sung?

**Đáp án:** Identity chỉ trả chính tham số đầu vào, không cần biết các phép toán của kiểu ấy. Toán tử + yêu cầu kiểu hỗ trợ một dạng phép cộng/ghép phù hợp; hệ kiểu cần constraint hoặc overload hợp lệ để suy luận và kiểm tra. Generic không nghĩa là miễn kiểm tra.

### Bài tập 11 — SQL CAST và NULL

Một cột score có thể là NULL. Người viết viết AVG(COALESCE(score,0)) để không phải nghĩ đến NULL. Việc đó có luôn bảo toàn ý nghĩa thống kê không?

**Đáp án:** Không. COALESCE(score,0) biến điểm chưa có thành 0, có thể thay đổi cả tử số và mẫu số của trung bình. AVG(score) trong SQL thông dụng bỏ qua các giá trị NULL. Phải xem chính sách tính điểm, phân biệt **chưa có điểm** với **điểm bằng 0**.

### Bài tập 12 — Chuyển dữ liệu có đơn vị

Một dịch vụ gửi tốc độ 72 km/h; hàm tính quãng đường nhận tốc độ m/s và thời gian giây. Có thể đưa số 72 vào hàm chỉ vì cả hai đều là number không?

**Đáp án:** Không nếu yêu cầu đúng đơn vị m/s. Cần đổi \(72/3{,}6=20\) m/s rồi mới nhân với số giây; nên gắn đơn vị trong hợp đồng hoặc dùng kiểu miền để tránh nhầm lẫn.

### Bài tập 13 — Kiểm tra input nghiêm

Người dùng nhập quantity bằng chuỗi. Hệ yêu cầu số nguyên dương không có hậu tố. Có nên dùng parseInt(raw,10) và chấp nhận nếu kết quả dương?

**Đáp án:** Chưa đủ, vì parseInt("12kg",10) có thể trả 12. Cần xác thực **toàn bộ chuỗi** theo cú pháp được phép, chuyển sang số, kiểm tra số nguyên an toàn và giá trị lớn nhất. Nếu đầu vào phải là JSON number, nên kiểm tra kiểu number thay vì tự nhận chuỗi khi hợp đồng không cho phép.

### Bài tập 14 — Phép chuyển trong phép toán

So sánh:

~~~text
A: real result = integer_a / integer_b
B: real result = to_real(integer_a) / integer_b
~~~

Giả sử ngôn ngữ dùng phép chia nguyên cho hai toán hạng integer và tự chuyển integer sang real khi toán hạng còn lại là real. Khi integer_a=7, integer_b=2, giá trị hai kết quả?

**Đáp án:** A trả 3.0, do phép chia nguyên 7/2=3 xảy ra trước rồi chuyển sang real. B trả 3.5, do toán hạng đầu đã là real trước khi chia. Ví dụ này mô tả **một hệ quy tắc cho trước**, không phải khẳng định mọi ngôn ngữ thực tế đều áp dụng đúng hai dạng chuyển ấy.

### Bài tập 15 — Truyền nhầm ID

Một API nhận product_id và user_id, cả hai là số nguyên 64-bit. Tại sao chỉ kiểm tra kiểu int64 chưa đủ để chặn việc truyền nhầm hai ID?

**Đáp án:** Vì cả hai giá trị thuộc cùng kiểu biểu diễn nhưng khác **ngữ nghĩa miền dữ liệu**. Có thể thiết kế các wrapper/newtype riêng, tên tham số rõ ràng, validation về đối tượng được tham chiếu và phân quyền; không thể mong bộ suy luận kiểu số nguyên tự biết một số là ID sản phẩm hay ID người dùng.

## 21. Tóm tắt và nguyên tắc ghi nhớ

Ba khái niệm cần được giữ riêng:

\[
\boxed{
\begin{aligned}
\text{Suy luận kiểu} &:\ \text{xác định kiểu từ ràng buộc và ngữ cảnh},\\
\text{Chuyển tường minh} &:\ \text{người viết chỉ định phép chuyển},\\
\text{Chuyển ngầm định} &:\ \text{ngôn ngữ áp dụng phép chuyển theo quy tắc}.
\end{aligned}
}
\]

**Suy luận kiểu** có thể giúp giảm chú giải thừa nhưng không phải một trình parse dữ liệu. **Chuyển kiểu tường minh** cho biết ý định, nhưng có thể làm mất thông tin hoặc thất bại. **Chuyển kiểu ngầm định** giúp biểu thức ngắn gọn nhưng đòi hiểu chính xác quy tắc của ngôn ngữ và toán tử.

Những ví dụ so sánh JavaScript, TypeScript, Python, Java, C++, Go và Rust cho thấy một biểu thức trông gần giống nhau có thể cho **kiểu, giá trị và hành vi lỗi khác nhau**. Những vấn đề như chia nguyên, số float xấp xỉ, BigInt, boolean, null, generics, type assertion và cast tham chiếu phải được giải thích theo từng hệ kiểu và mô hình thực thi.

Khi chương trình làm việc với **hệ điều hành, tệp, mạng, cơ sở dữ liệu và dữ liệu người dùng**, một phép chuyển sai có thể trở thành lỗi số liệu, lỗi miền nghiệp vụ, mất chính xác định danh hoặc lỗ hổng kiểm tra đầu vào. Vì vậy, hãy giữ các câu hỏi độc lập: **“Kiểu này được biết từ đâu?”, “Có phép chuyển giá trị thật không?”, “Có mất dữ liệu không?”, “Điều gì xảy ra nếu không chuyển được?”** và **“Giá trị sau chuyển có đúng hợp đồng nghiệp vụ không?”**

Sự phân biệt ấy là nền tảng để đọc hiểu thông báo lỗi kiểu, kiểm tra chương trình, lựa chọn cấu trúc dữ liệu và viết mã đáng tin cậy trên nhiều ngôn ngữ lập trình.