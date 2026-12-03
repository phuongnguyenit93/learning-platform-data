# Kiểm tra hoặc xác minh mã trước khi thực thi nếu môi trường hỗ trợ

Một môi trường thực thi có thể kiểm tra tạo tác chương trình **trước khi chuyển quyền điều khiển cho mã đó**. Việc kiểm tra có thể xác nhận tệp đúng định dạng, cấu trúc lệnh hợp lệ, tham chiếu không vượt giới hạn, kiểu dữ liệu phù hợp, thư viện cần thiết có thể liên kết hoặc chương trình đáp ứng chính sách bảo mật của nền tảng.

Tuy nhiên, không phải mọi hệ thống đều có cùng một bộ xác minh. Một số máy ảo có thể kiểm tra bytecode và luồng điều khiển trước khi chạy; bộ nạp của hệ điều hành thường kiểm tra định dạng, kiến trúc và các điều kiện nạp; công cụ phân tích tĩnh có thể kiểm tra mã trong giai đoạn phát triển. Một tệp mã máy native thông thường không nhất thiết được CPU hay hệ điều hành chứng minh trước rằng mọi đường thực thi đều an toàn.

Trong module **RUNTIME_FUNDAMENTALS**, nội dung này nói về runtime của chương trình và phần mềm nói chung, **độc lập với một ngôn ngữ lập trình cụ thể**. Mục tiêu là hiểu các lớp kiểm tra có thể xuất hiện trước khi chạy, điều chúng xác nhận được và những rủi ro vẫn cần được xử lý trong thời gian chạy.

## 1. “Kiểm tra trước khi thực thi” có nghĩa là gì?

Trước khi chương trình bắt đầu thực hiện chức năng chính, hệ thống có thể thực hiện một hoặc nhiều bước kiểm tra. Các bước đó không nhất thiết diễn ra cùng lúc hoặc trong cùng một thành phần.

~~~text
Nhận tạo tác chương trình
          │
          ▼
Kiểm tra tệp và tính toàn vẹn
          │
          ▼
Đọc / phân tích cấu trúc và lệnh
          │
          ▼
Kiểm tra quy tắc, kiểu và luồng điều khiển
          │
          ▼
Nạp mã, liên kết thư viện, kiểm tra quyền
          │
          ▼
Áp dụng chính sách thực thi / sandbox
          │
          ▼
Chuyển quyền đến mã chương trình
          │
          ▼
Các kiểm tra động tiếp tục khi chương trình hoạt động
~~~

Đây là **chuỗi khái niệm**, không phải thứ tự bắt buộc cho mọi nền tảng. Chẳng hạn, một số bước kiểm tra định dạng xảy ra trong loader; kiểm tra bytecode có thể xảy ra trước khi tạo đối tượng thực thi; phân tích tĩnh có thể đã được thực hiện từ lúc xây dựng sản phẩm; kiểm tra chữ ký có thể diễn ra khi cài đặt hoặc khi khởi chạy.

### 1.1. Phân biệt các thời điểm

| Thời điểm | Hoạt động có thể diễn ra | Mục đích |
|---|---|---|
| **Khi phát triển / xây dựng** | Parse, biên dịch, kiểm tra kiểu, phân tích tĩnh, kiểm tra quy tắc | Phát hiện lỗi trước khi phân phối sản phẩm. |
| **Khi nhận hoặc cài đặt tạo tác** | Kiểm tra hash, chữ ký, nguồn phát hành, chính sách gói | Xác định tạo tác có toàn vẹn và được phép tiếp nhận hay không. |
| **Khi nạp / khởi chạy** | Kiểm tra định dạng, kiến trúc, metadata, bytecode, thư viện, relocation, quyền | Xác định tạo tác có thể được nạp và bắt đầu trong môi trường hiện tại không. |
| **Khi chạy** | Kiểm tra chỉ số, quyền, trạng thái, kiểu động, giới hạn tài nguyên | Phát hiện các điều kiện chỉ xuất hiện khi thực hiện thao tác cụ thể. |

Vì vậy, cụm từ **“xác minh trước khi thực thi”** có thể chỉ việc xác minh trước lần thực hiện đầu tiên của chương trình hoặc trước một module/lệnh cụ thể được nạp muộn. Cần xem tài liệu của môi trường để biết chính xác nó kiểm tra ở thời điểm nào.

### 1.2. Kiểm tra không đồng nghĩa với chứng minh chương trình hoàn toàn đúng

Một bước kiểm tra chỉ đưa ra kết luận trong **phạm vi thuộc tính mà nó được thiết kế để kiểm tra**. Ví dụ:

- Chữ ký hợp lệ có thể cho biết tạo tác khớp với nội dung được ký bởi một khóa được tin cậy, nhưng không chứng minh thuật toán của nó đúng.
- Tệp đúng định dạng có thể được loader đọc, nhưng chương trình vẫn có thể chứa lỗi logic.
- Bytecode qua verifier có thể đáp ứng các quy tắc cấu trúc và kiểu của máy ảo, nhưng vẫn có thể tính sai kết quả.
- Phân tích tĩnh có thể tìm ra đường dữ liệu đáng ngờ, nhưng không nhất thiết dự đoán được mọi đầu vào hoặc trạng thái bên ngoài.

**Qua kiểm tra** có nghĩa là không phát hiện vi phạm thuộc phạm vi kiểm tra đó, theo giả định và quy tắc của công cụ. Nó không phải giấy bảo đảm rằng chương trình không có lỗi hoặc không thể gây hại.

## 2. Kiểm tra định dạng, cấu trúc và tính toàn vẹn của tạo tác

### 2.1. Kiểm tra định dạng và kiến trúc

Bộ nạp hoặc công cụ tiếp nhận có thể đọc phần đầu và metadata của tệp để xác định:

- Tệp có đúng định dạng được hỗ trợ không.
- Kiến trúc đích và loại tạo tác có phù hợp không.
- Các vùng hoặc phân đoạn được mô tả có nằm trong giới hạn tệp không.
- Offset, kích thước, căn chỉnh và điểm vào có hợp lệ theo định dạng không.
- Các cờ quyền và thuộc tính nạp có nằm trong tập giá trị được chấp nhận không.

Ví dụ, nếu metadata khai báo một phân đoạn dài hơn phần dữ liệu còn lại trong tệp, loader có thể từ chối tạo tác thay vì cố đọc ngoài giới hạn. Nếu tạo tác dành cho ISA không được nền tảng hỗ trợ, nó có thể bị từ chối trước khi mã ứng dụng chạy.

Kiểm tra cấu trúc đặc biệt quan trọng với dữ liệu đầu vào không đáng tin cậy. Parser và loader phải xử lý cẩn thận các kích thước, offset và bảng tham chiếu; một tệp sai định dạng không nên được tin tưởng chỉ vì phần mở rộng hoặc tên của nó có vẻ hợp lệ.

### 2.2. Kiểm tra tính toàn vẹn bằng hash

Một **hash mật mã** tạo ra dấu kiểm tra từ nội dung dữ liệu. Nếu có một giá trị hash tham chiếu đáng tin cậy, hệ thống có thể tính lại hash của tạo tác và so sánh để phát hiện nội dung bị thay đổi.

~~~text
Tạo tác nhận được
       │
       ▼
Tính hash nội dung ───── so sánh ───── Hash tham chiếu tin cậy
       │                                   │
       └──────────────┬────────────────────┘
                      ▼
              Trùng khớp hay không?
~~~

Hash giúp phát hiện thay đổi ngoài dự kiến khi giá trị tham chiếu được bảo vệ. Nhưng nếu kẻ tấn công có thể thay cả tệp lẫn hash tham chiếu, phép so sánh không xác thực được nguồn gốc. **Hash đơn thuần không chứng minh ai đã phát hành tạo tác.**

### 2.3. Chữ ký số và nguồn gốc

Chữ ký số có thể giúp xác minh rằng nội dung được ký bởi chủ thể giữ khóa riêng tương ứng và không bị thay đổi sau khi ký, theo thuật toán và quy trình xác minh được sử dụng. Để quyết định có tin người ký hay không, hệ thống còn phải có **chuỗi tin cậy**, chính sách khóa, trạng thái chứng thư và quy tắc phát hành phù hợp.

Chữ ký hợp lệ không có nghĩa chương trình không chứa lỗ hổng hoặc hành vi không mong muốn. Nó chỉ hỗ trợ xác minh **nguồn gốc và tính toàn vẹn theo danh tính/khóa được tin cậy**. Phần mềm độc hại vẫn có thể được ký bởi một khóa bị lạm dụng hoặc một nhà phát hành không đáng tin.

## 3. Phân tích cú pháp và kiểm tra cấu trúc lệnh

### 3.1. Parser kiểm tra điều gì?

Với mã ở dạng văn bản, bytecode hoặc một định dạng lệnh có cấu trúc, parser có thể kiểm tra:

- Các thành phần cú pháp có đúng quy tắc không.
- Lệnh có đủ toán hạng và tham số không.
- Mã hóa lệnh có hợp lệ không.
- Các chỉ mục, nhãn, bảng hoặc tham chiếu có nằm trong giới hạn không.
- Cấu trúc lồng nhau và ranh giới khối có hợp lệ không.

Ví dụ, một lệnh yêu cầu ba trường nhưng tệp chỉ chứa hai trường có thể bị từ chối trong lúc phân tích. Một lệnh nhảy trỏ đến offset nằm ngoài vùng mã cũng có thể được phát hiện trước khi chạy.

Parser thường chỉ xác nhận **cấu trúc biểu diễn**. Cú pháp đúng không chứng minh ý nghĩa chương trình đúng; một biểu thức hợp lệ vẫn có thể chia cho zero, truy cập dữ liệu không tồn tại hoặc tạo ra kết quả nghiệp vụ sai.

### 3.2. Kiểm tra ranh giới và mục tiêu điều khiển

Với một máy ảo hoặc định dạng bytecode, verifier có thể xác nhận các mục tiêu nhảy trỏ đến vị trí bắt đầu lệnh hợp lệ, không nhảy vào giữa phần mã hóa toán hạng hoặc dữ liệu. Nó cũng có thể kiểm tra lệnh gọi có tham chiếu đến hàm hoặc chỉ mục hợp lệ theo định dạng hay không.

~~~text
Vùng mã bytecode (minh họa)

Offset 0:  LOAD_CONST 0
Offset 2:  JUMP_IF_FALSE 8
Offset 4:  CALL 1
Offset 6:  RETURN
Offset 8:  LOAD_CONST 2
Offset 10: RETURN

Verifier có thể kiểm tra:
- offset 8 là đầu một lệnh;
- offset nhảy nằm trong vùng mã;
- các toán hạng/chỉ mục được tham chiếu tồn tại.
~~~

Offset và lệnh trong ví dụ chỉ để minh họa. Định dạng thực tế có thể dùng chỉ số lệnh, nhãn, bảng nhảy hoặc cách mã hóa khác.

## 4. Kiểm tra kiểu và tính nhất quán của trạng thái thực thi

### 4.1. Type checking và bytecode verification

Một bộ xác minh có thể theo dõi kiểu hoặc dạng giá trị mà mỗi lệnh tiêu thụ và tạo ra. Mục tiêu là bảo đảm lệnh được dùng trong ngữ cảnh mà máy thực thi hỗ trợ.

Ví dụ khái niệm:

| Lệnh | Điều kiện kiểu minh họa |
|---|---|
| Cộng số | Hai toán hạng phải là giá trị số phù hợp với phép cộng đó. |
| Đọc trường của đối tượng | Toán hạng phải có dạng tham chiếu đối tượng tương thích. |
| Gọi hàm | Đối số và kiểu trả về phải phù hợp với chữ ký hàm. |
| Truy cập phần tử | Giá trị cơ sở phải có dạng vùng/đối tượng có thể truy cập phần tử. |

Các hệ thống có kiểu tĩnh hoặc bytecode được xác minh có thể kiểm tra nhiều quy tắc trước khi chạy. Hệ thống khác có thể chỉ kiểm tra một phần hoặc dựa vào kiểm tra động khi lệnh được thực hiện.

**Type checking không nhất thiết chứng minh mọi giá trị dữ liệu đều hợp lệ.** Một biến kiểu số vẫn có thể mang giá trị ngoài miền nghiệp vụ mong muốn; một chuỗi có thể đúng kiểu nhưng sai định dạng; một đối tượng hợp lệ về kiểu vẫn có thể ở trạng thái không phù hợp để gọi thao tác.

### 4.2. Theo dõi ngăn xếp trong máy ngăn xếp

Với stack machine, verifier có thể mô phỏng **trạng thái trừu tượng** của operand stack tại mỗi lệnh: độ sâu, kiểu hoặc loại giá trị ở từng vị trí. Nó kiểm tra các lệnh có đủ toán hạng, phép toán có nhận kiểu phù hợp và các nhánh hội tụ có trạng thái tương thích hay không.

Ví dụ:

~~~text
PUSH_NUMBER 8
PUSH_NUMBER 2
DIVIDE
RETURN
~~~

Verifier có thể suy ra:

~~~text
Sau PUSH_NUMBER 8 : [Number]
Sau PUSH_NUMBER 2 : [Number, Number]
Sau DIVIDE        : [Number]
Sau RETURN        : [] hoặc trạng thái kết thúc theo quy tắc máy
~~~

Ngược lại:

~~~text
PUSH_NUMBER 8
ADD
RETURN
~~~

Nếu ADD yêu cầu hai toán hạng, chương trình có thể bị từ chối do **stack underflow**. Một verifier có kiểm tra kiểu cũng có thể từ chối phép cộng nếu stack chứa hai giá trị không phù hợp.

Đây là ví dụ về **kiểm tra trạng thái trừu tượng**, không phải thực thi chương trình với các giá trị đầu vào thực tế.

### 4.3. Theo dõi thanh ghi trong máy thanh ghi

Với register machine, verifier có thể theo dõi thanh ghi nào đã được gán giá trị, giá trị thuộc loại nào và có thể được dùng ở vị trí nào. Nó có thể phát hiện:

- Đọc thanh ghi trước khi được định nghĩa.
- Dùng thanh ghi sai loại cho một lệnh.
- Tham chiếu chỉ số thanh ghi nằm ngoài giới hạn.
- Gọi hàm với số hoặc kiểu đối số không phù hợp với mô tả.
- Nhánh điều khiển đi đến vị trí không hợp lệ.

~~~text
LOAD_CONST R1, 10
ADD R2, R1, R3
RETURN R2
~~~

Nếu R3 chưa được khởi tạo trên bất kỳ đường đi hợp lệ nào, một verifier có quy tắc definite-assignment có thể từ chối đoạn mã. Nếu R3 có thể được khởi tạo trên một nhánh nhưng không phải nhánh khác, verifier phải phân tích trạng thái tại điểm hội tụ.

Các quy tắc cụ thể tùy máy ảo. Máy thanh ghi có thể cho phép một số dạng giá trị chưa xác định hoặc có cách khởi tạo mặc định; không nên áp đặt quy tắc của một VM lên mọi register machine.

### 4.4. Phân tích luồng điều khiển và điểm hội tụ

Verifier thường cần xét nhiều đường đi thay vì chỉ đọc từng lệnh từ trên xuống. Tại điểm hai nhánh nhập lại, trạng thái phải phù hợp với các lệnh tiếp theo.

~~~text
                 Điều kiện
                /        \
             Nhánh A    Nhánh B
                \        /
                 Điểm hội tụ
                      │
                 Lệnh tiếp theo
~~~

Với stack VM, độ sâu và kiểu trên stack tại điểm hội tụ có thể phải tương thích. Với register VM, verifier cần biết các giá trị được dùng sau điểm hội tụ có được xác định trên tất cả các đường đi cần xét hay không.

Phân tích này thường dùng **control-flow graph (CFG)** và một dạng lan truyền trạng thái trừu tượng. Nó có thể phát hiện lỗi cấu trúc mà một lần chạy thử với một bộ đầu vào không gặp phải.

## 5. Phân tích tĩnh và các kiểm tra chuyên biệt

### 5.1. Static analysis

**Phân tích tĩnh** xem xét mã hoặc biểu diễn chương trình mà không cần thực hiện đầy đủ chương trình với dữ liệu đầu vào thật. Công cụ có thể tìm:

- Biến hoặc vùng dữ liệu có khả năng chưa được khởi tạo.
- Nhánh không thể tới hoặc mã không được sử dụng.
- Truy cập chỉ số có khả năng vượt giới hạn.
- Luồng dữ liệu từ đầu vào không tin cậy đến thao tác nhạy cảm.
- Tài nguyên có thể không được giải phóng.
- Cách xử lý lỗi hoặc trạng thái có thể thiếu.

Một số công cụ dùng quy tắc đơn giản; công cụ khác dùng phân tích luồng dữ liệu, taint analysis, abstract interpretation hoặc mô hình hóa API.

Phân tích tĩnh có thể đưa ra **false positive** (cảnh báo nhưng đường chạy thực tế không vi phạm) hoặc **false negative** (không cảnh báo dù vẫn có lỗi). Kết quả phụ thuộc mô hình, giả định, cấu hình và mức độ hiểu chương trình của công cụ.

### 5.2. Kiểm tra an toàn bộ nhớ

Một số nền tảng hoặc verifier có thể kiểm tra một phần thao tác truy cập bộ nhớ, ví dụ:

- Chỉ số vùng nhớ nằm trong giới hạn đã mô tả.
- Tham chiếu có kiểu hoặc quyền phù hợp.
- Lệnh không thể tùy ý chuyển đổi một giá trị số thành tham chiếu hợp lệ.
- Đối tượng được truy cập trong thời gian sống hợp lệ theo mô hình bộ nhớ.

Nhưng khả năng này không phổ quát. Mã native có thể chứa thao tác con trỏ trực tiếp mà hệ điều hành chỉ kiểm tra ở mức trang/quyền khi truy cập. Việc một tệp native được nạp thành công không đồng nghĩa loader đã chứng minh mọi lần đọc/ghi bộ nhớ đều hợp lệ.

### 5.3. Kiểm tra tài nguyên và giới hạn

Môi trường có thể xác minh một số giới hạn khai báo trước khi chạy, ví dụ kích thước module, số lượng tài nguyên, quyền bộ nhớ, dung lượng stack tối đa được yêu cầu hoặc khả năng cấp phát theo cấu hình.

Tuy nhiên, nhu cầu thực tế có thể phụ thuộc đầu vào và đường thực thi. Một chương trình hợp lệ về cấu trúc vẫn có thể dùng quá nhiều bộ nhớ, mở quá nhiều tệp hoặc tạo quá nhiều tác vụ khi chạy. Giới hạn tài nguyên thường cần **cơ chế cưỡng chế động** trong OS, runtime hoặc sandbox.

## 6. Kiểm tra của loader và linker trước khi chuyển quyền điều khiển

Ngay cả khi tạo tác đã qua parser hoặc verifier, loader và linker vẫn có những điều kiện riêng cần kiểm tra.

| Hạng mục | Nội dung có thể kiểm tra | Lỗi có thể bị phát hiện |
|---|---|---|
| Định dạng và kiến trúc | Header, loại tệp, ISA, phiên bản định dạng | Sai định dạng, sai kiến trúc, tệp hỏng |
| Vùng nạp | Offset, kích thước, alignment, địa chỉ, quyền | Phân đoạn vượt giới hạn, ánh xạ không hợp lệ |
| Entry point | Điểm vào thuộc vùng mã hợp lệ theo định dạng | Điểm vào không hợp lệ hoặc không thể thực thi |
| Thư viện | Có tìm được phụ thuộc và phiên bản phù hợp không | Thiếu thư viện, sai ABI hoặc kiến trúc |
| Symbol | Tham chiếu có thể được giải quyết không | Undefined symbol, xung đột hoặc sai phiên bản |
| Relocation | Loại relocation có hỗ trợ và giá trị có thể biểu diễn không | Relocation không hợp lệ hoặc vượt giới hạn |
| Quyền trang | Có thể thiết lập quyền đọc/ghi/thực thi theo chính sách không | Vi phạm chính sách hoặc vùng không thể ánh xạ như yêu cầu |

Những kiểm tra này xác nhận rằng tạo tác **có thể được chuẩn bị để bắt đầu chạy trong môi trường hiện tại**. Chúng không nhất thiết phân tích ý nghĩa của mọi phép tính trong mã ứng dụng.

### 6.1. Nạp thành công không phải xác minh ngữ nghĩa toàn chương trình

Ví dụ, loader có thể:

- Đọc đúng tệp thực thi.
- Ánh xạ các segment.
- Nạp thư viện cần thiết.
- Giải quyết symbol và relocation.
- Thiết lập quyền trang và entry point.

Nhưng sau khi bắt đầu, chương trình vẫn có thể:

- Tính sai do lỗi thuật toán.
- Gặp đầu vào ngoài dự kiến.
- Chia cho zero.
- Truy cập tài nguyên không còn tồn tại.
- Gọi dịch vụ từ xa bị lỗi.
- Đi vào vòng lặp không kết thúc.

Do đó, **loader validation** và **program verification** là hai phạm vi khác nhau.

## 7. Chính sách thực thi, chữ ký và sandbox

### 7.1. Chính sách cho phép chạy

Ngoài tính hợp lệ kỹ thuật, nền tảng có thể quyết định một tạo tác có được phép chạy không. Chính sách có thể dựa vào:

- Nguồn phát hành hoặc chữ ký.
- Danh sách phần mềm được cho phép (*allowlist*).
- Danh tính người dùng và quyền của tiến trình.
- Quy tắc tổ chức, thiết bị hoặc môi trường triển khai.
- Loại tài nguyên và API mà chương trình muốn sử dụng.

Một chương trình đúng định dạng và có thể thực thi vẫn có thể bị chặn bởi chính sách. Đây là **quyết định kiểm soát**, không nhất thiết là lỗi cấu trúc của mã.

### 7.2. Sandbox và giới hạn năng lực

**Sandbox** là môi trường giới hạn khả năng của chương trình nhằm giảm ảnh hưởng đến phần còn lại của hệ thống. Nó có thể giới hạn:

- Những tệp hoặc thư mục được truy cập.
- Kết nối mạng hoặc địa chỉ dịch vụ được phép.
- Thiết bị và API có thể sử dụng.
- Dung lượng bộ nhớ, CPU hoặc thời gian thực thi.
- Khả năng tạo tiến trình, nạp module hoặc thay đổi cấu hình.

Một số sandbox kiểm tra khai báo quyền trước khi chạy; những quyền thực tế thường được **cưỡng chế trong lúc chạy**. Vì vậy, việc được chấp nhận vào sandbox không có nghĩa mọi thao tác sau đó đều thành công.

Sandbox cũng không thay thế xác minh cấu trúc. Một tạo tác sai định dạng cần bị từ chối khi phân tích; một tạo tác hợp lệ nhưng có hành vi vượt quyền cần bị chính sách hoặc cơ chế cách ly ngăn chặn.

## 8. Điều gì có thể xác minh trước và điều gì cần kiểm tra động?

| Thuộc tính | Có thể kiểm tra trước? | Vì sao vẫn có thể cần kiểm tra lúc chạy? |
|---|---|---|
| Định dạng tệp, kích thước vùng, offset | Thường có | Tệp hoặc thiết bị có thể thay đổi; lỗi I/O có thể xuất hiện khi đọc trang sau đó. |
| Kiến trúc và một số yêu cầu ISA | Có thể kiểm tra metadata/tính năng đã khai báo | Mã có thể đi đến lệnh mở rộng chỉ trên một nhánh; môi trường có thể khác giả định. |
| Cú pháp và cấu trúc bytecode | Có, nếu có parser/verifier | Dữ liệu đầu vào hoặc mã được nạp muộn có thể cần phân tích thêm. |
| Kiểu và tính nhất quán stack/register | Có thể, với mô hình và quy tắc phù hợp | Giá trị động, trạng thái đối tượng và lỗi dữ liệu vẫn có thể xảy ra. |
| Tham chiếu symbol và relocation | Thường kiểm tra lúc liên kết/nạp | Module nạp muộn hoặc symbol chỉ được dùng khi gọi lần đầu có thể phát sinh lỗi sau đó. |
| Chữ ký và tính toàn vẹn | Có thể kiểm tra tại thời điểm nhận/cài/khởi chạy | Tạo tác khác có thể được nạp sau; khóa/chứng thư/chính sách có thể thay đổi. |
| Quyền truy cập tài nguyên | Có thể kiểm tra chính sách ban đầu | Quyền có thể đổi, tệp có thể biến mất, kết nối hoặc tài nguyên có thể thất bại. |
| Kết quả nghiệp vụ đúng | Chỉ chứng minh được trong các trường hợp có đặc tả và phương pháp đủ mạnh | Đầu vào và trạng thái thực tế rất đa dạng; cần kiểm thử và kiểm tra điều kiện khi chạy. |
| Mức sử dụng CPU/RAM thực tế | Chỉ ước lượng hoặc kiểm tra giới hạn khai báo | Nhu cầu phụ thuộc dữ liệu, luồng điều khiển và tải thực tế. |

Một số thuộc tính có thể được chứng minh mạnh trong mô hình giới hạn, nhưng không nên suy rộng kết luận ra ngoài giả định. Ví dụ, verifier chứng minh bytecode không thể tạo một dạng tham chiếu sai theo quy tắc VM; điều đó không tự chứng minh thư viện native mà VM gọi đến cũng an toàn.

### 8.1. Vì sao không thể xác minh mọi hành vi một cách tổng quát?

Chương trình có thể phụ thuộc dữ liệu bên ngoài, trạng thái mạng, thời gian, quyền người dùng, thiết bị và các module chỉ được nạp trong tương lai. Một số câu hỏi về hành vi tổng quát của chương trình cũng có giới hạn lý thuyết về khả năng quyết định.

Vì vậy, hệ thống thực tế kết hợp nhiều biện pháp:

- Kiểm tra cấu trúc và kiểu trước khi chạy.
- Phân tích tĩnh và kiểm thử trong giai đoạn phát triển.
- Xác thực nguồn gốc và chính sách tiếp nhận tạo tác.
- Cách ly và giới hạn quyền khi thực thi.
- Kiểm tra động, ghi log và giám sát khi chương trình hoạt động.

Không một bước đơn lẻ nào thay thế được toàn bộ các lớp còn lại.

## 9. Ví dụ: một module bytecode không hợp lệ

Giả sử một bộ thực thi dùng stack machine với quy tắc lệnh ADD lấy hai số từ operand stack và đẩy một kết quả. Một module được gửi đến hệ thống:

~~~text
MODULE:
  PUSH_NUMBER 12
  ADD
  RETURN
~~~

Parser có thể chấp nhận cấu trúc vì mọi lệnh đều được mã hóa đúng. Nhưng verifier theo dõi stack:

| Lệnh | Trạng thái trừu tượng sau lệnh |
|---|---|
| Bắt đầu | [] |
| PUSH_NUMBER 12 | [Number] |
| ADD | Không hợp lệ: cần hai Number nhưng chỉ có một |

Verifier từ chối module trước khi chạy vì **stack underflow có thể chứng minh được từ cấu trúc lệnh**. Nhờ đó, bộ thực thi không cần thực sự chạy đến lệnh ADD để phát hiện lỗi này.

Nếu module được sửa:

~~~text
PUSH_NUMBER 12
PUSH_NUMBER 3
ADD
RETURN
~~~

Verifier có thể xác nhận stack nhất quán theo quy tắc đã nêu. Khi thực thi, kết quả số học là 15. Nhưng module vẫn có thể chứa lỗi khác: ví dụ gọi một dịch vụ ngoài bị từ chối, chờ mãi một phản hồi hoặc tính sai một kết quả nghiệp vụ. Xác minh stack chỉ giải quyết **một lớp thuộc tính**.

## 10. Ví dụ: tạo tác native được loader chấp nhận nhưng vẫn lỗi

Giả sử một tệp native có:

- Header và phân đoạn đúng định dạng.
- ISA phù hợp CPU.
- Các vùng mã và dữ liệu có kích thước hợp lệ.
- Thư viện bắt buộc có thể nạp và symbol được giải quyết.
- Entry point thuộc vùng mã có quyền thực thi.

Loader có thể chấp nhận tệp, thiết lập ánh xạ và chuyển quyền điều khiển. Tuy nhiên, chương trình có thể thực hiện:

~~~text
đọc_số_lượng_từ_đầu_vào()
chia_tổng_cho_số_lượng()
~~~

Nếu số lượng bằng zero, phép chia có thể gây ngoại lệ hoặc tạo hành vi không mong muốn theo nền tảng. Loader không thể suy ra mọi giá trị đầu vào sẽ khác zero chỉ từ việc tệp hợp lệ về cấu trúc. Chương trình cần kiểm tra điều kiện đó khi chạy hoặc có một chứng minh/kiểm tra tĩnh phù hợp với mô hình của nó.

Ví dụ này cho thấy:

- **Nạp được**: tạo tác có thể được chuẩn bị và chuyển quyền điều khiển.
- **Xác minh được một số thuộc tính**: công cụ đã kiểm tra các quy tắc được chỉ định.
- **Chạy đúng trong mọi tình huống**: kết luận mạnh hơn nhiều, không thể suy ra từ hai điều trên.

## 11. Cách thiết kế một quy trình kiểm tra phù hợp

Khi xây dựng môi trường thực thi hoặc quy trình tiếp nhận phần mềm, có thể tổ chức kiểm tra theo các câu hỏi:

| Câu hỏi | Biện pháp phù hợp | Thời điểm thường dùng |
|---|---|---|
| Tạo tác có bị hỏng hoặc thay đổi không? | Hash, chữ ký số, kiểm tra nguồn phát hành | Nhận, cài đặt hoặc khởi chạy |
| Tệp có đúng định dạng và kiến trúc không? | Parser/loader validation | Nạp |
| Mã trung gian có tuân thủ tập lệnh không? | Bytecode verifier hoặc validator | Trước khi thực thi module |
| Trạng thái stack/register có nhất quán không? | Kiểm tra luồng điều khiển, kiểu và định nghĩa-sử dụng | Xác minh mã |
| Thành phần phụ thuộc có thể kết nối không? | Linker, symbol resolution, ABI/version checks | Xây dựng, nạp hoặc nạp module |
| Chương trình có được phép dùng tài nguyên không? | Policy, capability, sandbox, OS permissions | Trước và trong lúc chạy |
| Điều kiện đầu vào và trạng thái thực tế có hợp lệ không? | Runtime checks, validation dữ liệu, xử lý lỗi | Trong lúc chạy |
| Hành vi có đúng với yêu cầu không? | Kiểm thử, phân tích, giám sát, kiểm chứng theo phạm vi | Phát triển và vận hành |

Không phải hệ thống nào cũng cần tất cả biện pháp ở cùng mức độ. Một thiết bị nhúng có thể dùng firmware cố định và quy trình xác minh ảnh firmware khi cập nhật; một máy ảo có thể kiểm tra bytecode mỗi lần nạp; một hệ điều hành desktop có thể tập trung vào loader, chữ ký, quyền và sandbox.

### 11.1. Nguyên tắc lựa chọn

1. **Kiểm tra càng sớm càng tốt khi thông tin đã sẵn có.** Định dạng và cấu trúc có thể kiểm tra trước khi cấp tài nguyên thực thi.
2. **Kiểm tra ở đúng lớp chịu trách nhiệm.** Loader kiểm tra điều kiện nạp; verifier kiểm tra quy tắc máy ảo; policy engine kiểm soát quyền; ứng dụng kiểm tra điều kiện nghiệp vụ.
3. **Không biến kết quả kiểm tra thành bảo đảm quá mức.** Nêu rõ thuộc tính, giả định và phạm vi mà công cụ đã xác minh.
4. **Giữ kiểm tra động cho điều kiện phụ thuộc trạng thái thực tế.** Đầu vào, I/O, tài nguyên và dịch vụ có thể thay đổi sau khi chương trình bắt đầu.
5. **Xử lý thất bại an toàn.** Nếu một kiểm tra bắt buộc không đạt, hệ thống nên từ chối hoặc cô lập tạo tác theo chính sách, đồng thời ghi lại nguyên nhân đủ để chẩn đoán.

## 12. Câu hỏi tự kiểm tra

**Câu 1.** Tệp thực thi có chữ ký hợp lệ có chắc chắn không chứa mã độc không?

**Trả lời:** Không. Chữ ký hỗ trợ xác minh nguồn gốc và tính toàn vẹn theo khóa được tin cậy; nó không chứng minh nội dung an toàn hoặc đúng chức năng.

**Câu 2.** Parser chấp nhận bytecode có nghĩa bytecode chắc chắn chạy đúng không?

**Trả lời:** Không. Parser thường kiểm tra cú pháp và cấu trúc. Cần thêm các bước như type checking, bytecode verification, liên kết và kiểm tra điều kiện runtime tùy nền tảng.

**Câu 3.** Vì sao stack verifier có thể từ chối mã trước khi chạy?

**Trả lời:** Nó có thể theo dõi độ sâu và kiểu trừu tượng của operand stack qua các lệnh và nhánh. Nếu một lệnh cần hai toán hạng nhưng mọi đường đi chỉ cung cấp một, vi phạm có thể được phát hiện trước thực thi.

**Câu 4.** Loader nạp thành công một tệp native có chứng minh thuật toán đúng không?

**Trả lời:** Không. Loader chủ yếu kiểm tra điều kiện định dạng, ánh xạ, thư viện, symbol, relocation và quyền nạp; nó không chứng minh mọi kết quả tính toán đúng.

**Câu 5.** Một chương trình được verifier chấp nhận có còn cần kiểm tra lúc chạy không?

**Trả lời:** Có. Các điều kiện như đầu vào, I/O, quyền, kết nối, tài nguyên và trạng thái đối tượng có thể chỉ được biết khi chương trình hoạt động.

**Câu 6.** Static analysis có thể báo cảnh báo sai hoặc bỏ sót lỗi không?

**Trả lời:** Có. Kết quả phụ thuộc mô hình, quy tắc, giả định và khả năng phân tích của công cụ; cần đánh giá cảnh báo và kết hợp với các phương pháp khác.

## 13. Tóm lược tư duy

Môi trường có thể kiểm tra chương trình trước khi thực thi ở nhiều lớp: **tính toàn vẹn và nguồn gốc**, **định dạng và cấu trúc**, **cú pháp và tập lệnh**, **kiểu và luồng điều khiển**, **liên kết thư viện**, cùng **chính sách và quyền thực thi**. Máy ảo hoặc runtime có verifier chuyên biệt có thể xác minh những thuộc tính cấu trúc và an toàn của mã trung gian; loader của hệ điều hành thường tập trung vào điều kiện nạp và liên kết của tạo tác native.

Không phải mọi môi trường đều có verifier, và không phải mọi loại mã đều có thể được xác minh theo cùng cách. Một chương trình qua kiểm tra vẫn cần xử lý dữ liệu, tài nguyên, lỗi I/O và các trạng thái thực tế khi chạy. Cách hiểu đúng là: **kiểm tra trước thực thi giảm những rủi ro có thể phát hiện sớm, còn runtime tiếp tục bảo vệ và xử lý các điều kiện phát sinh trong quá trình hoạt động**.
