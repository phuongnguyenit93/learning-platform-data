# Lệnh, dữ liệu, ký hiệu và siêu dữ liệu trong tạo tác chương trình

## 1. Tạo tác chương trình chứa những gì?

Trong module **RUNTIME_FUNDAMENTALS**, chúng ta tìm hiểu runtime của **chương trình và phần mềm nói chung**, độc lập với một ngôn ngữ lập trình cụ thể. Để hiểu chương trình được nạp và thực thi như thế nào, trước hết cần hiểu thứ mà môi trường thực thi nhận được: **tạo tác chương trình** (*program artifact*).

Tạo tác chương trình là sản phẩm được tạo ra hoặc đóng gói trong quá trình xây dựng, phân phối hay triển khai phần mềm. Nó có thể là tệp đối tượng chưa liên kết, tệp thực thi, thư viện, mã trung gian, tập lệnh, một gói chứa nhiều tệp hoặc một ảnh triển khai. Các loại tạo tác khác nhau có cấu trúc và mức độ hoàn thiện khác nhau; **không phải tạo tác nào cũng có thể chạy trực tiếp**.

Ví dụ:

- Một **tệp đối tượng** chứa mã và các tham chiếu còn chờ được giải quyết khi liên kết.
- Một **tệp thực thi native** chứa thông tin để bộ nạp phù hợp chuẩn bị tiến trình và chuyển điều khiển đến điểm bắt đầu.
- Một **module mã trung gian** chứa những chỉ thị mà máy ảo hoặc bộ máy thực thi tương ứng phải hiểu.
- Một **tập lệnh** chứa mã nguồn để trình thông dịch hoặc môi trường thực thi xử lý.
- Một **gói phần mềm** có thể chứa mã, thư viện, tài nguyên và tệp mô tả; bản thân gói thường cần bước cài đặt hoặc giải nén trước khi chạy.

Dù được lưu bằng định dạng nào, ta thường có thể phân tích nội dung tạo tác theo bốn nhóm thông tin:

1. **Lệnh (instructions):** mô tả các thao tác cần thực hiện.
2. **Dữ liệu (data):** các giá trị, hằng số, vùng lưu trữ hoặc tài nguyên chương trình sử dụng.
3. **Ký hiệu (symbols):** tên hoặc định danh dùng để tham chiếu tới các thực thể như hàm, biến và điểm vào.
4. **Siêu dữ liệu (metadata):** thông tin mô tả cách diễn giải, liên kết, nạp, kiểm tra hoặc tổ chức tạo tác.

Bốn nhóm này có quan hệ chặt chẽ nhưng **không đồng nhất**. Một tên hàm có thể xuất hiện trong bảng ký hiệu, trong khi mã lệnh của hàm nằm ở vùng khác; một bảng nhập thư viện có thể là siêu dữ liệu chỉ đường cho việc giải quyết ký hiệu; dữ liệu được mô tả trong tệp không nhất thiết giữ nguyên địa chỉ khi chương trình chạy.

### Mục tiêu học tập

Sau bài này, người học có thể:

- Phân biệt lệnh, dữ liệu, ký hiệu và siêu dữ liệu theo **vai trò** của chúng trong tạo tác.
- Giải thích cách các nhóm thông tin được dùng ở các bước **liên kết, nạp và thực thi**.
- Nhận biết điểm khác biệt giữa **nội dung trên đĩa** và **trạng thái trong bộ nhớ lúc chạy**.
- Phân tích một tạo tác giả định mà không gắn kết luận với một ngôn ngữ, hệ điều hành hoặc định dạng tệp nhất định.

## 2. Bốn nhóm thông tin nhìn từ một ví dụ chung

Giả sử có một chương trình nhận số lượng sản phẩm, nhân với đơn giá cố định, rồi in kết quả. Ở mức khái niệm, một tạo tác tương ứng có thể chứa:

| Nhóm | Nội dung minh họa | Tác dụng |
| --- | --- | --- |
| **Lệnh** | Đọc số lượng; nạp đơn giá; nhân; gọi hàm xuất kết quả | Xác định các bước xử lý. |
| **Dữ liệu** | Đơn giá mặc định, thông báo lỗi, bảng hệ số | Cung cấp các giá trị hoặc tài nguyên cần dùng. |
| **Ký hiệu** | Tên điểm vào, tên hàm xuất kết quả, tên vùng đơn giá | Giúp các công cụ và thành phần tham chiếu tới thực thể. |
| **Siêu dữ liệu** | Loại tạo tác, kiến trúc đích, thông tin vùng, danh sách phụ thuộc | Giúp công cụ hoặc môi trường biết cách đọc và chuẩn bị tạo tác. |

Sơ đồ sau là **mô hình logic**, không phải bố cục bắt buộc của một định dạng tệp:

~~~text
                  TẠO TÁC CHƯƠNG TRÌNH
       +--------------------------------------+
       | LỆNH              | DỮ LIỆU          |
       | thao tác xử lý    | giá trị, vùng    |
       +-------------------+------------------+
       | KÝ HIỆU           | SIÊU DỮ LIỆU     |
       | tên/tham chiếu    | mô tả, chỉ dẫn   |
       +-------------------+------------------+
                         |
                Công cụ / bộ nạp /
                môi trường thực thi
                         |
                         v
              CHƯƠNG TRÌNH ĐANG CHẠY
~~~

Có định dạng tách các nhóm này thành vùng rõ ràng; có định dạng đặt nhiều loại nội dung chung trong một vùng; có định dạng dùng cấu trúc phân cấp hoặc nhiều tệp. Một tạo tác đã loại bỏ bảng ký hiệu phục vụ gỡ lỗi vẫn có thể chạy nếu thông tin cần thiết cho việc nạp và liên kết còn đủ.

## 3. Lệnh: phần mô tả việc phải làm

**Lệnh** là đơn vị mô tả hành động thực thi ở một mức biểu diễn xác định. Tuy nhiên, không nên đồng nhất mọi dạng lệnh với lệnh máy của CPU.

### 3.1. Lệnh có thể ở nhiều mức biểu diễn

| Dạng biểu diễn | Ai hoặc thành phần nào hiểu được? | Ví dụ khái niệm |
| --- | --- | --- |
| **Mã nguồn** | Trình thông dịch hoặc công cụ phân tích/biên dịch | Biểu thức tính tổng, câu lệnh lặp, gọi hàm. |
| **Biểu diễn trung gian** | Trình biên dịch, bộ tối ưu hoặc máy thực thi chuyên biệt | Phép cộng, nhánh có điều kiện, thao tác với giá trị ảo. |
| **Bytecode/mã cho máy ảo** | Máy ảo hoặc bộ máy thực thi hỗ trợ định dạng đó | Nạp giá trị, nhân, gọi một hàm trừu tượng. |
| **Lệnh máy native** | CPU có tập lệnh phù hợp | Đọc thanh ghi/bộ nhớ, thực hiện phép toán, nhảy đến địa chỉ. |

Một trình thông dịch có thể đọc mã nguồn trực tiếp hoặc chuyển nó thành dạng khác trước khi chạy. Một máy ảo có thể thông dịch mã trung gian, biên dịch nó thành mã máy lúc chạy hoặc kết hợp nhiều kỹ thuật. **Cách thực thi phụ thuộc môi trường, không suy ra chỉ từ phần mở rộng tệp**.

### 3.2. Bản thân lệnh cần ngữ cảnh để có ý nghĩa

Một chuỗi byte chỉ có thể được diễn giải thành lệnh máy khi biết **kiến trúc và chế độ thực thi** tương ứng. Với bytecode, cần biết **đặc tả bộ lệnh của máy ảo**. Cùng một chuỗi byte có thể có nghĩa khác hoặc hoàn toàn không hợp lệ trong ngữ cảnh khác.

Trong một luồng lệnh, thông tin thường có thể bao gồm:

- **Mã thao tác (opcode):** thực hiện phép cộng, sao chép, so sánh, nhánh, gọi thủ tục…
- **Toán hạng:** thanh ghi, giá trị tức thời, chỉ số, vị trí hoặc tham chiếu.
- **Thông tin điều khiển luồng:** chuyển đến nhánh khác, gọi và quay về, kết thúc.

Mã giả thể hiện ý nghĩa, không mô phỏng cú pháp của một CPU cụ thể:

~~~text
LOAD quantity
LOAD unitPrice
MULTIPLY
CALL printNumber
RETURN
~~~

Muốn chạy được, hệ thống phải biết các tên hay toán hạng này được ánh xạ thành dữ liệu và đích gọi cụ thể ra sao. Đây là điểm giao nhau giữa **lệnh, dữ liệu và ký hiệu**.

### 3.3. Vị trí lệnh trong tệp khác địa chỉ lệnh khi chạy

Lệnh có thể được lưu ở một **offset trong tệp**, sau đó được ánh xạ hoặc sao chép tới một **địa chỉ trong không gian địa chỉ của tiến trình**. Địa chỉ thực tế có thể chịu ảnh hưởng của bố cục bộ nhớ, tái định vị, cơ chế bảo vệ hoặc ngẫu nhiên hóa vị trí nạp.

Không nên coi số byte thứ N trong tệp tự động tương ứng với địa chỉ N trong RAM. Một số chỉ thị còn dùng địa chỉ tương đối, chỉ số bảng hoặc tham chiếu cần được giải quyết sau.

## 4. Dữ liệu: phần chương trình sử dụng hoặc tạo ra

**Dữ liệu trong tạo tác** là những giá trị hoặc mô tả vùng lưu trữ cần thiết để chương trình hoạt động. Dữ liệu có thể được dùng trực tiếp khi chạy, được khởi tạo vào bộ nhớ, được nạp theo yêu cầu hoặc được đọc như tài nguyên.

### 4.1. Các loại dữ liệu thường gặp

| Loại | Ví dụ | Cách sử dụng điển hình |
| --- | --- | --- |
| **Hằng số/literal** | Đơn giá, chuỗi thông báo, bảng tra cứu | Nằm trong mã lệnh hoặc trong vùng dữ liệu riêng, tùy cách xây dựng. |
| **Dữ liệu đã có giá trị ban đầu** | Bộ đếm khởi tạo bằng 0 hoặc cấu hình mặc định | Được sao chép/ánh xạ vào bộ nhớ và có thể thay đổi lúc chạy. |
| **Mô tả vùng chưa cần lưu sẵn từng byte** | Vùng làm việc kích thước xác định | Bộ nạp/runtime có thể tạo vùng đã khởi tạo theo quy ước mà không cần lưu toàn bộ byte trong tệp. |
| **Tài nguyên đóng gói** | Ảnh, mẫu báo cáo, văn bản, bảng mã hóa | Có thể được truy cập qua API tài nguyên hoặc nạp theo nhu cầu. |
| **Bảng phục vụ thực thi** | Bảng tra cứu, bảng dispatch, bảng mô tả kiểu | Hỗ trợ mã hoặc runtime thực hiện thao tác. |

Ở một số định dạng native, người ta thường thấy các khái niệm như **vùng mã**, **dữ liệu chỉ đọc**, **dữ liệu có khởi tạo** và **vùng cấp phát bộ nhớ khi nạp nhưng không chứa đầy đủ byte tương ứng trong tệp**. Những tên và ranh giới này **không phải quy tắc áp dụng cho mọi định dạng**.

### 4.2. Dữ liệu trên đĩa và trạng thái khi chạy khác nhau

Xét một biến được khởi tạo bằng 5 và được tăng lên trong quá trình chạy:

~~~text
Trong tạo tác:
    initialCounter = 5

Khi tiến trình bắt đầu:
    counter = 5

Sau ba lần tăng:
    counter = 8
~~~

Giá trị 8 là **trạng thái runtime**, không tự động ghi ngược vào tạo tác. Nếu chương trình cần giữ giá trị này qua các lần chạy, nó phải dùng cơ chế lưu bền vững hoặc một nguồn trạng thái bên ngoài thích hợp.

Trong một chương trình thông thường, **stack**, **heap**, bộ đệm I/O và đối tượng mới được tạo lúc chạy thường nằm trong vùng nhớ của quá trình thực thi; chúng không cần tồn tại nguyên vẹn dưới dạng dữ liệu trong tệp đầu vào. Một tạo tác có thể chứa quy tắc khởi tạo những vùng này mà không chứa trạng thái của từng lần chạy.

### 4.3. Cách biểu diễn dữ liệu có thể phụ thuộc nền tảng

Khi diễn giải dữ liệu nhị phân, có thể phải biết:

- Kích thước và kiểu giá trị: số nguyên, số thực, con trỏ, chuỗi…
- **Thứ tự byte (endianness)** cho những giá trị có nhiều byte.
- Quy tắc **căn chỉnh (alignment)** và bố cục cấu trúc dữ liệu.
- Mã hóa văn bản, cách kết thúc chuỗi hoặc cách ghi chiều dài.
- Phiên bản định dạng, quy ước đường dẫn và tham chiếu đến tài nguyên.

Ví dụ, dãy byte sau chỉ là **hai byte dữ liệu** nếu thiếu ngữ cảnh:

~~~text
12 34
~~~

Nếu nó biểu diễn một số nguyên 16 bit, cách diễn giải theo thứ tự byte lớn trước có thể khác cách diễn giải theo thứ tự byte nhỏ trước. Không nên suy ra giá trị chỉ từ cách hiển thị byte. Nếu đó là văn bản hoặc mã lệnh, cách diễn giải lại hoàn toàn khác.

## 5. Ký hiệu: tên để liên kết các thực thể

**Ký hiệu (symbol)** là tên hoặc định danh gắn với một thực thể trong quá trình biên dịch, liên kết, nạp, gỡ lỗi hoặc thực thi. Thực thể đó có thể là hàm, biến, đối tượng dữ liệu, module, loại dữ liệu hoặc một điểm đặc biệt tùy hệ thống.

Điều quan trọng: **ký hiệu thường là cách gọi tới một thực thể, không phải bản thân mã lệnh hay dữ liệu của thực thể đó**.

### 5.1. Khai báo/định nghĩa và tham chiếu

Giả sử có hai thành phần:

~~~text
Thành phần A:
    FUNCTION calculateTotal
        CALL formatResult

Thành phần B:
    FUNCTION formatResult
        ...
~~~

Thành phần A **tham chiếu** ký hiệu formatResult; thành phần B **định nghĩa** nó. Nếu công cụ hoặc môi trường hỗ trợ liên kết giữa hai thành phần, nó phải xác định tham chiếu của A trỏ đến định nghĩa nào của B.

Một bản ghi ký hiệu có thể mô tả:

| Thuộc tính | Ý nghĩa |
| --- | --- |
| **Tên/định danh** | Tên để công cụ hoặc thành phần khác tham chiếu. |
| **Loại** | Ví dụ: hàm, đối tượng dữ liệu, vùng hoặc loại biểu tượng khác. |
| **Phạm vi/khả năng hiển thị** | Ký hiệu có thể chỉ dùng nội bộ hoặc được phép dùng từ thành phần khác. |
| **Trạng thái định nghĩa** | Đã định nghĩa trong tạo tác hay còn là tham chiếu cần giải quyết. |
| **Vị trí/giá trị tương đối** | Offset, chỉ số, vị trí tương đối hoặc thông tin phục vụ xác định địa chỉ. |
| **Kích thước hoặc phiên bản** | Một số định dạng có thể ghi thêm để kiểm tra hoặc liên kết. |

Những thuộc tính trên là **khả năng có thể xuất hiện**, không phải sơ đồ bắt buộc của mọi bảng ký hiệu. Một số tên còn có thể được biến đổi hoặc mã hóa theo quy tắc của công cụ xây dựng.

### 5.2. Ký hiệu phục vụ liên kết khác ký hiệu phục vụ gỡ lỗi

Không phải tất cả tên trong mã nguồn đều tồn tại trong tạo tác cuối:

- Tên cần cho **liên kết tĩnh hoặc liên kết động** có thể phải được giữ ở cấu trúc phù hợp để giải quyết tham chiếu.
- Tên biến cục bộ, tên hàm ở mức nguồn và thông tin dòng mã có thể được lưu trong **thông tin gỡ lỗi**, hoặc bị loại bỏ ở bản phát hành.
- Công cụ tối ưu có thể gộp, nội tuyến, đổi vị trí hoặc loại bỏ một số thực thể; một tên mức nguồn không nhất thiết tương ứng với một khối lệnh riêng lúc chạy.

**Loại bỏ tên gỡ lỗi** không nhất thiết làm hỏng khả năng chạy của chương trình. Ngược lại, loại bỏ dữ liệu mà bộ nạp hoặc cơ chế liên kết động thực sự cần có thể khiến tạo tác không chạy được. Phải phân biệt loại ký hiệu và vai trò của nó.

### 5.3. Ký hiệu và tái định vị

Một tạo tác trung gian có thể chứa lệnh gọi đến một hàm chưa biết địa chỉ cuối cùng:

~~~text
Tạo tác A:
    CALL <địa_chỉ_chưa_xác_định>
    Tham chiếu ký hiệu: formatResult
    Vị trí cần hiệu chỉnh: ô địa chỉ của CALL

Tạo tác B:
    Định nghĩa ký hiệu: formatResult
    Vị trí tương đối: offset 0x120
~~~

Quá trình **liên kết hoặc nạp** có thể giải quyết tham chiếu và cập nhật vị trí cần hiệu chỉnh. Thông tin mô tả **chỗ cần sửa, loại phép tính địa chỉ và ký hiệu đích** thường được gọi là **thông tin tái định vị (relocation information)**.

Không phải mọi liên kết đều phải sửa trực tiếp các byte lệnh; có hệ thống dùng bảng địa chỉ, mục nhập trung gian, chỉ số hoặc cơ chế giải quyết muộn. Điều cốt lõi là **biến tham chiếu trừu tượng thành một đích có thể sử dụng trong môi trường thực thi**.

## 6. Siêu dữ liệu: cách đọc, kiểm tra và chuẩn bị tạo tác

**Siêu dữ liệu (metadata)** là thông tin mô tả bản thân tạo tác, các thành phần của nó hoặc các điều kiện để sử dụng nó. Metadata không nhất thiết là một tệp riêng; nó có thể nằm trong header, bảng, manifest, chú giải, mô tả module hoặc cơ sở dữ liệu đi kèm.

Một số nhóm metadata thường gặp:

| Nhóm | Ví dụ nội dung | Ai thường sử dụng? |
| --- | --- | --- |
| **Định dạng và phiên bản** | Mã nhận diện, phiên bản, kích thước trường, bảng mục lục | Bộ đọc định dạng, công cụ kiểm tra. |
| **Nền tảng đích** | Kiến trúc, kiểu lệnh, môi trường hệ điều hành hoặc máy ảo, quy ước gọi | Công cụ liên kết, bộ nạp, runtime. |
| **Bố cục** | Vùng/tệp con, offset, kích thước, căn chỉnh, quyền dự kiến | Bộ nạp hoặc bộ máy thực thi. |
| **Điểm bắt đầu** | Điểm vào, mục khởi tạo, danh sách module cần nạp | Bộ nạp và cơ chế khởi tạo. |
| **Phụ thuộc** | Thư viện cần có, module nhập, phiên bản, tên dịch vụ | Bộ liên kết/nạp hoặc hệ thống đóng gói. |
| **Liên kết** | Bảng ký hiệu, bảng nhập/xuất, thông tin tái định vị | Bộ liên kết, bộ nạp, bộ phân giải module. |
| **Hỗ trợ thực thi** | Bảng xử lý ngoại lệ, mô tả đối tượng, thông tin giúp quản lý bộ nhớ | Một số runtime hoặc bộ máy thực thi. |
| **Chẩn đoán** | Dòng mã nguồn, vị trí hàm, thông tin ánh xạ tối ưu | Trình gỡ lỗi, bộ phân tích sự cố. |
| **Toàn vẹn và nguồn gốc** | Băm, chữ ký số, thông tin xây dựng | Công cụ xác minh, chính sách phân phối và nạp. |

### 6.1. Metadata có thể quyết định khả năng nạp

Một bộ nạp có thể dùng metadata để xác nhận rằng tạo tác có định dạng được hỗ trợ, xác định vùng nào cần ánh xạ vào bộ nhớ, chuẩn bị quyền truy cập và tìm điểm bắt đầu. Một máy ảo có thể cần thông tin về module, kiểu dữ liệu, nhập/xuất hoặc phiên bản bộ lệnh.

Nếu metadata sai, thiếu hoặc không tương thích, **các byte lệnh vẫn có thể còn nguyên nhưng tạo tác không thể được sử dụng đúng**.

Tuy nhiên, không được mặc định mọi thông tin có ghi trong metadata đều được mọi bộ nạp kiểm tra. Mức kiểm tra phụ thuộc đặc tả, hiện thực, cấu hình và chính sách nền tảng.

### 6.2. Metadata không tự tạo ra khả năng môi trường

Manifest ghi rằng chương trình cần một thư viện, quyền truy cập thiết bị hoặc phiên bản runtime nhất định **chỉ mô tả một yêu cầu**. Môi trường thực thi vẫn cần đáp ứng yêu cầu đó.

Ví dụ: gói phần mềm khai báo cần bộ thu log. Điều này không làm bộ thu log tự tồn tại hoặc luôn sẵn sàng. Tương tự, một trường “quyền thực thi” trong định dạng không thể vượt qua quyền hạn và chính sách thực tế của hệ điều hành.

### 6.3. Hash, checksum và chữ ký số khác nhau

- **Checksum** thường dùng để phát hiện hư hỏng dữ liệu theo cơ chế đã chọn.
- **Giá trị băm mật mã** có thể giúp đối chiếu toàn vẹn khi biết trước giá trị đáng tin cậy.
- **Chữ ký số** có thể hỗ trợ xác thực nguồn ký và tính toàn vẹn khi có khóa tin cậy và một quy trình xác minh phù hợp.

Không thể kết luận “tạo tác an toàn” chỉ vì trong metadata có một chuỗi checksum hoặc trường chữ ký. Khả năng chống sửa đổi và độ tin cậy phụ thuộc cách kiểm tra, quản lý khóa và chính sách chấp nhận.

## 7. Cấu trúc logic khác bố cục vật lý

Nhiều định dạng tệp thực thi dùng **vùng mô tả cho công cụ** và **vùng cần chuẩn bị khi nạp**. Người học cần phân biệt các khái niệm này thay vì áp dụng máy móc một sơ đồ file cho mọi hệ thống.

| Khái niệm | Mục đích | Điểm cần lưu ý |
| --- | --- | --- |
| **Phần/vùng logic (section)** | Nhóm thông tin cùng vai trò như lệnh, dữ liệu, ký hiệu, tái định vị, debug. | Chủ yếu phục vụ tổ chức và công cụ; một số phần không cần nạp vào bộ nhớ khi chạy. |
| **Vùng nạp (segment/loadable region)** | Mô tả phần nào của tệp hoặc vùng bộ nhớ sẽ được đưa vào không gian thực thi. | Có thể gộp nhiều phần logic và gắn với quyền truy cập. |
| **Offset tệp** | Vị trí của byte trong tạo tác lưu trữ. | Không phải địa chỉ bộ nhớ của tiến trình. |
| **Địa chỉ hoặc vị trí runtime** | Nơi nội dung xuất hiện khi chương trình chạy. | Có thể phụ thuộc vị trí nạp, tái định vị và nền tảng. |
| **Vùng chỉ tồn tại trong bộ nhớ** | Bộ nhớ bổ sung cho chương trình, ví dụ vùng chưa cần lưu đủ byte trong tệp. | Không suy ra dung lượng tệp bằng toàn bộ lượng bộ nhớ chương trình dùng. |

Sơ đồ minh họa:

~~~text
          TỆP TẠO TÁC                     KHI ĐƯỢC NẠP
  +---------------------------+       +--------------------------+
  | Header / bảng mô tả       | ----> | Bộ nạp đọc, kiểm tra     |
  +---------------------------+       | và chuẩn bị môi trường   |
  | Byte lệnh                  | ----> +--------------------------+
  | Dữ liệu ban đầu            | ----> | Vùng mã / dữ liệu        |
  +---------------------------+       | trong bộ nhớ tiến trình  |
  | Ký hiệu / tái định vị      | - - > | Tham chiếu được giải     |
  | Metadata hỗ trợ           |       | quyết nếu cần            |
  +---------------------------+       +--------------------------+
  | Debug / dữ liệu bổ sung    |       | Heap / stack / vùng      |
  | (có thể không nạp)        |       | được tạo lúc chạy        |
  +---------------------------+       +--------------------------+
~~~

Đường nét đứt ở sơ đồ chỉ quan hệ tham khảo: có metadata được dùng khi liên kết trước khi chạy, có metadata được dùng ngay khi nạp, và có metadata hoàn toàn không cần cho quá trình thực thi. **Bố cục thật phụ thuộc định dạng tạo tác và hệ thống cụ thể.**

## 8. Bốn nhóm thông tin tham gia vào quá trình tạo và chạy ra sao?

Một đường đi phổ biến của chương trình biên dịch trước có thể như sau:

~~~text
Mã nguồn và tài nguyên
          |
          v
Biên dịch / lắp ráp / chuyển đổi
          |
          v
Tạo tác trung gian
  - lệnh hoặc mã trung gian
  - dữ liệu / thông tin ký hiệu
  - tham chiếu và metadata
          |
          v
Liên kết / đóng gói (nếu cần)
          |
          v
Tạo tác để phân phối / thực thi
          |
          v
Bộ nạp hoặc bộ máy thực thi
  - kiểm tra định dạng và phụ thuộc
  - bố trí mã và dữ liệu
  - giải quyết tham chiếu cần thiết
          |
          v
Khởi tạo runtime và thực thi chương trình
~~~

Không phải phần mềm nào cũng đi qua mọi bước. Tập lệnh có thể được bộ máy thực thi đọc trực tiếp; một module mã trung gian có thể được biên dịch lúc chạy; một chương trình native có thể liên kết tĩnh phần lớn phụ thuộc nhưng vẫn cần dịch vụ hệ điều hành khi chạy.

### 8.1. Ai dùng thông tin nào, ở thời điểm nào?

| Giai đoạn/thành phần | Lệnh | Dữ liệu | Ký hiệu | Siêu dữ liệu |
| --- | --- | --- | --- | --- |
| **Công cụ xây dựng** | Tạo, tối ưu, mã hóa | Bố trí giá trị khởi tạo hoặc tài nguyên | Tạo định nghĩa/tham chiếu | Ghi định dạng, thông tin đích, bố cục |
| **Bộ liên kết** | Sắp xếp hoặc chỉnh tham chiếu khi cần | Gộp/bố trí vùng | Giải quyết định nghĩa và tham chiếu | Dùng thông tin tái định vị, xuất/nhập và định dạng |
| **Bộ nạp** | Đưa nội dung cần thiết vào môi trường thực thi | Chuẩn bị dữ liệu ban đầu và vùng nhớ | Giải quyết các tham chiếu còn lại nếu cơ chế yêu cầu | Kiểm tra kiểu tạo tác, vùng nạp, phụ thuộc, điểm vào |
| **Runtime/bộ máy thực thi** | Chạy hoặc chuyển đổi lệnh phù hợp | Đọc, tạo và thay đổi trạng thái | Có thể dùng ký hiệu để gọi, tra cứu, phản chiếu | Có thể dùng mô tả kiểu, bảng ngoại lệ, thông tin quản lý bộ nhớ |
| **Công cụ gỡ lỗi** | Giải mã và theo dõi vị trí mã | Xem trạng thái tại thời điểm chạy | Ánh xạ tên thực thể | Đọc ánh xạ dòng mã, thông tin kiểu và dấu vết xây dựng |

Từ **bộ nạp** ở đây chỉ thành phần có trách nhiệm đưa tạo tác vào trạng thái có thể thực thi. Trong hệ thống cụ thể, nó có thể thuộc hệ điều hành, máy ảo, trình thông dịch hoặc một cơ chế nạp module của ứng dụng.

### 8.2. Khi nào ký hiệu có thể được giải quyết?

- **Trước khi chạy:** bộ liên kết có thể giải quyết phần lớn tham chiếu trong quá trình tạo tệp thực thi.
- **Khi nạp:** một bộ nạp hoặc bộ liên kết động có thể tìm thư viện và giải quyết tên hàm/dữ liệu.
- **Trong lúc chạy:** một số hệ thống nạp module theo nhu cầu, liên kết muộn hoặc tra cứu thực thể theo tên.

Ba lựa chọn này có chi phí và quy tắc lỗi khác nhau. Ví dụ, thiếu thư viện có thể làm chương trình không khởi động được, hoặc chỉ làm một chức năng cụ thể thất bại khi cố sử dụng; điều đó phụ thuộc cơ chế nạp và thời điểm giải quyết phụ thuộc.

## 9. Ví dụ xuyên suốt: một chương trình tính tổng tiền

Giả sử chương trình cần tính **thành tiền = số lượng × đơn giá** và gọi một chức năng in số. Chương trình có thể được chia thành hai thành phần:

~~~text
THÀNH PHẦN total:
    DATA unitPrice = 100

    FUNCTION main(quantity):
        price = READ unitPrice
        result = MULTIPLY quantity, price
        CALL outputNumber(result)
        RETURN

THÀNH PHẦN output:
    FUNCTION outputNumber(number):
        ... cách gửi kết quả ra thiết bị hoặc dịch vụ I/O ...
~~~

*Toàn bộ đoạn trên là mã giả trung lập ngôn ngữ; tên, cú pháp và bảng bên dưới chỉ để minh họa.*

### 9.1. Nội dung có thể có trong tạo tác trung gian

| Trường | Ví dụ | Giải thích |
| --- | --- | --- |
| Vùng mã | LOAD, MULTIPLY, CALL, RETURN | Những thao tác đã được biểu diễn thành lệnh theo bộ lệnh đích. |
| Vùng dữ liệu | unitPrice = 100 | Giá trị được dùng khi khởi tạo chương trình. |
| Ký hiệu được định nghĩa | main, unitPrice | Thực thể nằm trong thành phần hiện tại. |
| Ký hiệu chưa được định nghĩa tại đây | outputNumber | Tham chiếu sang thành phần khác. |
| Thông tin tái định vị | Vị trí toán hạng của CALL cần giải quyết | Chỉ dẫn để tạo đích gọi hợp lệ. |
| Metadata | Định dạng tạo tác, phiên bản, nền tảng đích, bảng vùng | Giúp công cụ đọc và xử lý đúng nội dung. |

Không nên hiểu rằng tên **main** bắt buộc là điểm vào của mọi chương trình. Tên điểm vào do mô hình khởi động và định dạng hệ thống quy định; trong nhiều môi trường còn có mã khởi tạo chạy trước khi gọi logic ứng dụng.

### 9.2. Liên kết và nạp

Một luồng xử lý khả dĩ:

1. Bộ liên kết tìm định nghĩa **outputNumber** hoặc giữ lại một tham chiếu để giải quyết khi nạp.
2. Nó kết hợp hoặc sắp xếp các vùng mã, dữ liệu cần thiết và metadata liên quan.
3. Một tạo tác có thể thực thi được được tạo ra với thông tin nạp và điểm bắt đầu phù hợp.
4. Khi chương trình được mở, bộ nạp kiểm tra định dạng, kiến trúc đích và những phụ thuộc cần có.
5. Bộ nạp hoặc runtime chuẩn bị các vùng nhớ, áp dụng các điều chỉnh địa chỉ nếu cần rồi chuyển điều khiển vào trình tự khởi động.
6. Chương trình đọc đơn giá, tính toán và sử dụng chức năng xuất kết quả.

Trong quá trình này:

- **Lệnh** quyết định phép tính và lời gọi.
- **Dữ liệu** cung cấp giá trị đơn giá khởi tạo.
- **Ký hiệu** giúp xác định hàm và vị trí dữ liệu khi còn phải liên kết.
- **Siêu dữ liệu** cho biết cách diễn giải và chuẩn bị các thành phần.

Nếu thư viện xuất kết quả không tương thích, phép nhân trong mã có thể hoàn toàn đúng nhưng chương trình vẫn không thể nạp hoặc không thể xuất kết quả. Đây là ví dụ cho thấy **có lệnh hợp lệ chưa đủ để tạo ra một chương trình chạy được**.

## 10. Các loại tạo tác có thể tổ chức bốn nhóm theo cách khác nhau

| Loại tạo tác | Lệnh/mã | Dữ liệu | Ký hiệu | Siêu dữ liệu và điều kiện chạy |
| --- | --- | --- | --- | --- |
| **Tệp đối tượng chưa liên kết** | Mã đã sinh hoặc mã trung gian | Hằng số, vùng dữ liệu | Thường chứa định nghĩa và tham chiếu chưa được giải quyết | Có thể có thông tin tái định vị; thường chưa chạy trực tiếp được. |
| **Tệp thực thi native** | Lệnh máy theo kiến trúc đích | Giá trị khởi tạo, tài nguyên | Có thể giữ một phần thông tin ký hiệu, đặc biệt với liên kết động | Có thông tin nạp, điểm vào và phụ thuộc theo định dạng. |
| **Thư viện** | Mã cung cấp cho thành phần khác hoặc cho bộ nạp sử dụng | Có thể có trạng thái/hằng số | Thường có cơ chế xuất/nhập phù hợp | Thường không hoạt động như một chương trình độc lập. |
| **Module bytecode/máy ảo** | Chỉ thị của môi trường thực thi ảo | Hằng số, mô tả đối tượng | Có thể dùng tên, chỉ số hoặc bảng nhập/xuất | Cần bộ máy hiểu đúng bộ lệnh và phiên bản module. |
| **Tập lệnh/mã nguồn phân phối** | Biểu thức và câu lệnh ở mức nguồn | Literal, tệp tài nguyên | Tên hàm, biến, module ở dạng văn bản/cấu trúc | Có thể cần manifest, phụ thuộc và trình thông dịch phù hợp. |
| **Gói phân phối** | Có thể chứa nhiều loại mã/tạo tác | Cấu hình, ảnh, dữ liệu | Có thể được lưu trong tạo tác con | Manifest, phiên bản, phụ thuộc, thông tin cài đặt hoặc chữ ký. |

Đây là những **mẫu hình thường gặp**, không phải danh sách quy định mỗi loại bắt buộc phải có những trường nào. Ví dụ, một gói có thể chỉ chứa tài nguyên; một module có thể mang mã máy đã biên dịch sẵn và mã trung gian trong cùng hệ thống.

### Ví dụ về khả năng tương thích

- Một tạo tác **native** dành cho kiến trúc A không được bảo đảm chạy trên kiến trúc B chỉ vì hai hệ thống đều có RAM và bộ xử lý.
- Một tạo tác **bytecode** có thể mang tính di động hơn giữa các kiến trúc CPU khi có bộ máy thực thi tương thích, nhưng vẫn phụ thuộc phiên bản, API và dịch vụ môi trường.
- Một **tập lệnh** có thể đọc được dưới dạng văn bản nhưng vẫn không thể chạy nếu thiếu trình thông dịch hoặc thư viện.
- Một **gói** có thể giải nén được nhưng không bảo đảm tạo tác bên trong có thể thực thi với quyền và phụ thuộc hiện tại.

**Tính di động là thuộc tính của cả hợp đồng thực thi**, không chỉ là tính chất của định dạng byte.

## 11. Các giới hạn và điều kiện mà tạo tác không tự giải quyết

### 11.1. Kiến trúc, ABI và giao diện nền tảng

Một tạo tác có thể cần tương thích ở nhiều mức:

1. **Kiến trúc/bộ lệnh:** lệnh máy hoặc bộ lệnh ảo được môi trường hiểu đúng.
2. **Quy ước nhị phân (ABI), nếu áp dụng:** cách truyền tham số, trả kết quả, sử dụng thanh ghi, bố cục dữ liệu và gọi chức năng qua ranh giới thành phần.
3. **Định dạng nạp:** bộ nạp hiểu cấu trúc và vùng dữ liệu của tạo tác.
4. **API/dịch vụ runtime:** các lời gọi và phụ thuộc có phiên bản, hành vi và quyền phù hợp.
5. **Chính sách môi trường:** quyền truy cập tệp, mạng, thiết bị và cơ chế bảo vệ cho phép thao tác cần thiết.

Thiếu một trong các điều kiện bắt buộc có thể làm việc nạp hoặc thực thi thất bại. Hai tạo tác cùng dùng một bộ lệnh CPU không nhất thiết sử dụng cùng ABI hay API hệ điều hành.

### 11.2. Quyền truy cập và an toàn

Một vùng được đánh dấu “dành cho mã” trong metadata không tự đảm bảo nội dung an toàn. Một vùng được mong muốn có quyền đọc/ghi/thực thi vẫn chịu sự áp đặt của chính sách bộ nhớ và hệ điều hành. Định dạng có thể cung cấp thông tin để **yêu cầu** bảo vệ, nhưng kết quả phụ thuộc bên thực thi.

Tương tự, ký hiệu và metadata có thể tiết lộ tên hàm, phụ thuộc hoặc cấu trúc nội bộ. Việc loại bỏ thông tin gỡ lỗi đôi khi giúp giảm thông tin công khai, nhưng **không phải một cơ chế bảo mật đủ để thay thế kiểm soát quyền, xác minh nguồn gốc hoặc kiểm tra mã**.

### 11.3. Phiên bản và thay đổi phụ thuộc

Nếu tạo tác gọi một thư viện bên ngoài, tính tương thích phụ thuộc vào hợp đồng giữa hai phía. Một tên hàm xuất hiện ở cả hai nơi chưa bảo đảm định dạng tham số, kiểu dữ liệu hoặc hành vi nghiệp vụ giống nhau.

Vì vậy, metadata phiên bản, quy ước ABI và cơ chế giải quyết phụ thuộc có vai trò bổ trợ nhau. Cần kiểm tra mức tương thích thực tế thay vì dựa vào việc “tìm thấy tên” là đủ.

## 12. Cách đọc một tạo tác trong thực tế

Khi cần tìm hiểu một tạo tác lạ, có thể lần lượt đặt những câu hỏi sau:

| Câu hỏi | Điều muốn xác định |
| --- | --- |
| **Đây là loại tạo tác nào?** | Tệp thực thi, thư viện, object, bytecode, tập lệnh hay gói? |
| **Ai sẽ đọc/nạp nó?** | Bộ nạp hệ điều hành, máy ảo, trình thông dịch, chương trình khác hay công cụ triển khai? |
| **Lệnh ở dạng nào?** | Lệnh máy, mã trung gian, mã nguồn hay kết hợp nhiều dạng? |
| **Dữ liệu nào nằm sẵn trong tệp?** | Hằng số, giá trị khởi tạo, tài nguyên, mô tả vùng cấp phát? |
| **Có tham chiếu chưa giải quyết?** | Hàm/biến nhập, module, thư viện, bảng tái định vị hoặc tên cần tra cứu? |
| **Metadata yêu cầu những gì?** | Định dạng, phiên bản, kiến trúc, điểm vào, layout, phụ thuộc, quyền? |
| **Điều gì chỉ xuất hiện khi chạy?** | Stack, heap, trạng thái thực thi, kết nối, bộ đệm hoặc mã sinh động? |

Ví dụ dưới đây là **bản tóm tắt giả định của một công cụ phân tích**, không phải đầu ra chuẩn của một định dạng cụ thể:

~~~text
Artifact type: Executable
Target: Architecture-X / Runtime-Environment-Y
Entry: start

Regions:
    code          8192 bytes
    constants      512 bytes
    initialized    256 bytes
    runtime-memory 1024 bytes  (không chiếm đủ dung lượng trên đĩa)

Imports:
    outputNumber  from library-Z

Exports:
    start

Debug information: absent
~~~

Những điều **có thể** rút ra:

- Tạo tác mô tả mã cùng dữ liệu và một vùng bộ nhớ cần chuẩn bị.
- Nó yêu cầu môi trường phù hợp với thông tin đích.
- Có một tham chiếu ngoài tới **outputNumber** cần được giải quyết theo cơ chế của hệ thống.
- Không thấy thông tin gỡ lỗi trong bản tóm tắt này.

Những điều **chưa thể** kết luận:

- Chương trình chắc chắn chạy được trên máy hiện tại.
- Thư viện phụ thuộc đã tồn tại và tương thích.
- Vùng nhớ runtime luôn ở địa chỉ cố định.
- Chương trình sẽ an toàn, đúng nghiệp vụ hoặc không phát sinh lỗi.
- Không có thông tin gỡ lỗi nghĩa là không thể thực thi.

Để phân tích thật, công cụ phù hợp phải hiểu định dạng tạo tác và phải đọc thông tin trong đúng ngữ cảnh nền tảng. Việc in chuỗi ký tự từ một tệp nhị phân không thay thế được việc giải mã header, bảng vùng hay lệnh theo đặc tả.

## 13. Những nhầm lẫn phổ biến

**Nhầm lẫn 1 — “Tạo tác chỉ là một chuỗi lệnh CPU.”**  
Nhiều tạo tác còn chứa dữ liệu, cấu trúc liên kết và metadata; một số thậm chí chỉ chứa mã trung gian hoặc mã nguồn.

**Nhầm lẫn 2 — “Mọi byte trong tệp đều được nạp và thực thi.”**  
Có byte là dữ liệu, có byte là mô tả hoặc thông tin gỡ lỗi; có vùng không cần nạp. Trong tệp cũng có thể có cấu trúc nén hoặc đóng gói.

**Nhầm lẫn 3 — “Tên hàm luôn nằm trong tệp thực thi và CPU dùng tên đó để gọi hàm.”**  
Tên có thể bị loại bỏ hoặc được giải quyết trước khi chạy. CPU thường thực thi theo mã lệnh và toán hạng phù hợp, không phải theo tên hàm mức nguồn.

**Nhầm lẫn 4 — “Offset trong tệp bằng địa chỉ RAM.”**  
Offset lưu trữ, vị trí tương đối và địa chỉ trong tiến trình là các khái niệm khác nhau; một số hệ thống còn ngẫu nhiên hóa nơi nạp.

**Nhầm lẫn 5 — “Dữ liệu biến đổi khi chạy sẽ tự cập nhật vào tệp chương trình.”**  
Trạng thái của tiến trình thường tách biệt với byte của tạo tác. Muốn dữ liệu tồn tại qua lần chạy phải có cơ chế lưu phù hợp.

**Nhầm lẫn 6 — “Có đủ ký hiệu là không cần liên kết nữa.”**  
Tham chiếu cần được giải quyết đúng đích, đúng quy ước và đúng thời điểm. Một tên trong bảng chưa bảo đảm đã có định nghĩa tương thích.

**Nhầm lẫn 7 — “Có trường chữ ký hoặc checksum thì tạo tác đáng tin.”**  
Thông tin này chỉ có giá trị theo cơ chế xác minh, nguồn tin cậy và chính sách tương ứng.

**Nhầm lẫn 8 — “Định dạng tệp quyết định toàn bộ hành vi của runtime.”**  
Định dạng cung cấp thông tin để đọc và chuẩn bị mã; hành vi thực tế còn phụ thuộc bộ máy thực thi, hệ điều hành, thư viện, tài nguyên và trạng thái khi chạy.

## 14. Tự kiểm tra

**Tình huống A.** Một tệp đối tượng có lời gọi đến chức năng nằm ở tệp khác. Tên chức năng và một bản ghi mô tả vị trí cần chỉnh sửa nằm trong tệp này. Bốn nhóm thông tin liên quan ra sao?

**Gợi ý trả lời:** lệnh chứa thao tác gọi, ký hiệu định danh đích gọi, thông tin tái định vị mô tả chỗ và cách hiệu chỉnh, còn thành phần đích cần được xác định khi liên kết hoặc nạp.

**Tình huống B.** Chương trình khởi động với bộ đếm bằng 0, sau đó tăng lên 1. Khi mở lại tệp thực thi, bộ đếm có nhất thiết bằng 1 không?

**Gợi ý trả lời:** không. Bộ đếm 1 có thể chỉ tồn tại trong trạng thái bộ nhớ của lần chạy. Tệp chương trình thường giữ giá trị khởi tạo, trừ khi ứng dụng chủ động ghi vào một nơi lưu trữ bền vững.

**Tình huống C.** Hai máy có cùng kiến trúc CPU nhưng một máy báo không nạp được tạo tác. Có thể tìm nguyên nhân ở đâu?

**Gợi ý trả lời:** kiểm tra định dạng nạp, ABI, hệ điều hành/API, phiên bản runtime, thư viện phụ thuộc và quyền thực thi. Cùng kiến trúc CPU chưa đủ để bảo đảm tính tương thích.

**Tình huống D.** Một bản phát hành không có tên biến cục bộ trong thông tin gỡ lỗi nhưng vẫn chạy bình thường. Điều này có mâu thuẫn không?

**Gợi ý trả lời:** không. Nhiều ký hiệu phục vụ công cụ và gỡ lỗi có thể bị loại bỏ mà không ảnh hưởng đến những thông tin thực sự cần cho liên kết, nạp và thực thi.

## 15. Ghi nhớ cốt lõi

Trong một tạo tác chương trình:

- **Lệnh** mô tả thao tác cần thực hiện.
- **Dữ liệu** cung cấp giá trị, nội dung ban đầu hoặc tài nguyên để thao tác.
- **Ký hiệu** đặt tên và nối các tham chiếu đến thực thể.
- **Siêu dữ liệu** mô tả cách tổ chức, diễn giải, liên kết, nạp, kiểm tra và sử dụng tạo tác.

Chúng là **bốn vai trò thông tin**, không phải bốn vùng tệp luôn có mặt hoặc luôn tách biệt. Mã, dữ liệu và metadata được xử lý ở nhiều thời điểm; ký hiệu có thể được giải quyết trước khi chạy, lúc nạp hoặc khi đang chạy. Cấu trúc tạo tác là đầu vào cho các công cụ và môi trường thực thi, trong khi **trạng thái runtime** còn bao gồm bộ nhớ, tài nguyên và các điều kiện phát sinh trong quá trình chạy.

Phân biệt rõ bốn nhóm này giúp giải thích vì sao một tệp chứa mã hợp lệ vẫn có thể không chạy được, vì sao liên kết khác nạp, vì sao địa chỉ trong tệp khác địa chỉ bộ nhớ và vì sao hành vi runtime không thể suy ra đầy đủ từ tạo tác. Các nguyên tắc ấy áp dụng cho phần mềm nói chung, **độc lập với ngôn ngữ lập trình**.
