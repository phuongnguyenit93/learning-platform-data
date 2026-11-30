# Các lớp trừu tượng: phần cứng, hệ điều hành, nền tảng thực thi và ứng dụng

## 1. Vì sao máy tính cần nhiều lớp trừu tượng?

Khi dùng ứng dụng nhắn tin, người dùng chỉ thấy thao tác nhập nội dung và nhấn **Gửi**. Phía sau thao tác đó là một chuỗi công việc: ứng dụng kiểm tra dữ liệu, nền tảng thực thi chạy mã chương trình, hệ điều hành cấp phát bộ nhớ và gửi dữ liệu qua mạng, còn bộ xử lý cùng thiết bị phần cứng thực hiện những thao tác điện tử cụ thể. Người viết ứng dụng thường không cần biết từng tín hiệu điện của card mạng; người thiết kế card mạng cũng không cần biết nội dung tin nhắn.

**Trừu tượng hóa (abstraction)** là cách giữ lại những đặc điểm cần thiết của một hệ thống và che bớt chi tiết triển khai để người sử dụng có thể làm việc với một giao diện ổn định. **Phân lớp (layering)** tổ chức các trừu tượng thành các tầng trách nhiệm có thể phối hợp với nhau.

Trong khoa học máy tính, ý tưởng này xuất hiện ở nhiều cấp độ: bit biểu diễn thông tin; lệnh máy hiện thực phép tính; hệ điều hành cung cấp tiến trình và tệp; ngôn ngữ lập trình cung cấp biến, hàm và cấu trúc dữ liệu; ứng dụng hiện thực quy tắc nghiệp vụ. Hiểu các lớp giúp trả lời ba câu hỏi nền tảng:

1. **Chương trình vận hành thế nào?** Một lệnh trong mã nguồn trở thành thao tác trên CPU, bộ nhớ và thiết bị bằng con đường nào?
2. **Trách nhiệm nằm ở đâu?** Khi chương trình chậm, lỗi truy cập tệp hoặc không kết nối được mạng, lớp nào có thể liên quan?
3. **Thiết kế phần mềm ra sao?** Làm thế nào để thay đổi phần cứng, hệ điều hành hoặc cách thực thi mà không phải viết lại toàn bộ ứng dụng?

Một mô hình khởi đầu hữu ích là:

~~~text
        Người dùng / hệ thống bên ngoài
                       |
             +-------------------+
             |     ỨNG DỤNG      |  Chức năng, giao diện, quy tắc
             +-------------------+
                       |
             +-------------------+
             | NỀN TẢNG THỰC THI |  Chạy mã, thư viện, quản lý đối tượng
             +-------------------+
                       |
             +-------------------+
             |    HỆ ĐIỀU HÀNH   |  Tiến trình, bộ nhớ, tệp, mạng, bảo vệ
             +-------------------+
                       |
             +-------------------+
             |     PHẦN CỨNG     |  CPU, RAM, lưu trữ, thiết bị mạng
             +-------------------+
~~~

**Cách đọc sơ đồ:** lớp phía trên yêu cầu một khả năng thông qua giao diện do lớp phía dưới cung cấp. Đây là **mô hình tư duy**, không phải quy luật rằng mọi chương trình bắt buộc đi qua đúng bốn hộp theo thứ tự. Một ứng dụng viết bằng mã máy có thể chạy trực tiếp với các thư viện hệ thống; hệ điều hành có nhiều thành phần ở không gian người dùng; firmware, hypervisor, dịch vụ mạng và cơ sở dữ liệu tạo thêm các lớp khác.

## 2. Giao diện và hợp đồng: điều gì nối các lớp?

Một lớp có ích khi lớp dùng nó biết **được phép yêu cầu gì** và **có thể trông đợi kết quả nào**. Thỏa thuận này thường được gọi là **hợp đồng giao diện (interface contract)**. Ví dụ, thao tác mở tệp cần đường dẫn và chế độ mở; khi thành công, ứng dụng nhận được một đối tượng hoặc định danh để đọc, ghi; khi thất bại, nó nhận thông tin lỗi. Chi tiết cách hệ điều hành tìm các khối dữ liệu trên thiết bị lưu trữ được ẩn sau giao diện.

Có ba dạng giao diện rất dễ nhầm:

| Khái niệm | Hợp đồng chủ yếu quy định | Ví dụ |
| --- | --- | --- |
| **API** (Application Programming Interface) | Hàm, kiểu dữ liệu, tham số, kết quả và hành vi mà chương trình gọi được | Hàm đọc tệp, thư viện HTTP, API của cơ sở dữ liệu |
| **ABI** (Application Binary Interface) | Cách mã đã biên dịch tương tác ở mức nhị phân: quy ước gọi hàm, bố trí dữ liệu, liên kết thư viện... | Quy ước truyền tham số khi chương trình gọi một thư viện native |
| **ISA** (Instruction Set Architecture) | Tập lệnh và những đặc tính máy mà phần mềm mức thấp nhìn thấy | x86-64, AArch64 |

API không đồng nghĩa với ABI: hai nền tảng có thể cung cấp API tương tự nhưng dùng ABI khác nhau. ISA cũng không phải tên của một con chip cụ thể: nhiều bộ xử lý có thể triển khai cùng một ISA, nhưng khác cách tổ chức nội bộ và hiệu năng.

Ví dụ, mã ứng dụng gọi một hàm tính tổng. Giao diện của hàm cho biết nó nhận hai số và trả một kết quả. Người gọi không cần biết hàm được hiện thực bằng một lệnh máy, nhiều lệnh máy hay một phương pháp tính khác, miễn hành vi quan sát được vẫn đáp ứng hợp đồng.

**Lợi ích:** giảm độ phức tạp nhận thức, tái sử dụng thành phần và thay đổi triển khai bên trong. **Chi phí:** giao diện đôi khi che giấu chi phí thực tế. Một lời gọi hàm đọc dữ liệu trông rất đơn giản có thể khiến ứng dụng chờ thiết bị lưu trữ hoặc một máy chủ ở xa hàng chục mili giây.

## 3. Lớp phần cứng: nơi các thao tác được thực hiện

### 3.1. CPU, lệnh máy và chu kỳ thực thi

**CPU (Central Processing Unit)** thực thi các lệnh theo một ISA. Về mặt khái niệm, CPU lấy lệnh, giải mã và thực hiện thao tác như tính toán số học, so sánh, nạp dữ liệu từ bộ nhớ hoặc chuyển hướng luồng điều khiển. Bộ xử lý hiện đại có pipeline, nhiều lõi, bộ nhớ đệm và khả năng thực thi phức tạp hơn sơ đồ đơn giản này.

Các thành phần quan trọng:

- **Thanh ghi (register):** vùng chứa dữ liệu rất nhỏ, truy cập nhanh, phục vụ các lệnh đang thực thi.
- **Bộ nhớ đệm CPU (cache):** giữ bản sao của dữ liệu hoặc lệnh thường được sử dụng để giảm số lần truy cập RAM.
- **RAM:** lưu mã và dữ liệu của các chương trình đang chạy; phần lớn RAM thông thường mất nội dung khi ngừng cấp điện.
- **Thiết bị lưu trữ:** SSD, HDD và các phương tiện khác giữ dữ liệu lâu dài hơn, với đặc tính độ trễ và độ bền khác RAM.
- **Thiết bị vào/ra:** card mạng, màn hình, bàn phím, thiết bị lưu trữ... giao tiếp với hệ thống thông qua bộ điều khiển và trình điều khiển.

Một chương trình cộng hai số có thể cần rất ít lệnh máy. Nhưng nếu dữ liệu chưa có trong cache, việc lấy dữ liệu có thể tốn thời gian hơn nhiều so với phép cộng. Vì vậy, **thời gian chạy không được quyết định chỉ bởi số phép toán**; cách truy cập bộ nhớ, mức song song, giao tiếp thiết bị và cách lập lịch cũng có ảnh hưởng.

### 3.2. Dữ liệu cuối cùng được biểu diễn bằng bit

Máy tính lưu trữ và trao đổi thông tin dưới dạng các mẫu bit. Cùng một dãy bit có thể được diễn giải khác nhau tùy kiểu dữ liệu và quy ước mã hóa:

| Cách diễn giải | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| Số nguyên | 01000001 trong biểu diễn nhị phân không dấu 8 bit | Giá trị thập phân 65 |
| Ký tự theo ASCII/UTF-8 | Byte 0x41 | Ký tự A |
| Mã lệnh | Một chuỗi byte trong mã máy | Có thể là lệnh, tùy ISA và vị trí giải mã |
| Dữ liệu ứng dụng | Chuỗi byte trong tệp | Có thể là văn bản, ảnh, bản ghi hay dữ liệu nén |

Ví dụ, ký tự **A** có điểm mã Unicode U+0041 và được mã hóa thành byte 0x41 trong UTF-8, còn ký tự **á** có điểm mã U+00E1 và được mã hóa thành hai byte 0xC3 0xA1 trong UTF-8. Ứng dụng muốn hiển thị đúng nội dung phải thống nhất cách mã hóa và giải mã; phần cứng không tự biết một dãy byte là văn bản tiếng Việt.

### 3.3. Phần cứng cung cấp khả năng, không tự cung cấp quy tắc ứng dụng

CPU có thể tính toán, RAM có thể giữ dữ liệu, thiết bị mạng có thể truyền khung dữ liệu. Nhưng phần cứng không tự quy định ai được xem hồ sơ người dùng, thông tin nào là một giao dịch hợp lệ hay nút nào phải xuất hiện trên giao diện. Những quy tắc ấy thuộc về các lớp phần mềm phía trên.

## 4. Lớp hệ điều hành: quản lý và chia sẻ tài nguyên

**Hệ điều hành (Operating System, OS)** là tập hợp thành phần phần mềm tạo ra môi trường để chương trình chạy, quản lý tài nguyên và điều phối việc dùng phần cứng. Các hệ điều hành như Linux, Windows và macOS có cách tổ chức khác nhau, nhưng thường cung cấp những nhóm khả năng tương tự.

### 4.1. Tiến trình, luồng và lập lịch

- **Chương trình (program):** mã lệnh và dữ liệu được lưu để có thể thực thi.
- **Tiến trình (process):** một thực thể đang chạy với không gian địa chỉ và tài nguyên do hệ điều hành quản lý.
- **Luồng (thread):** một luồng thực thi bên trong tiến trình; các luồng cùng tiến trình thường chia sẻ không gian địa chỉ nhưng có trạng thái thực thi riêng.
- **Bộ lập lịch (scheduler):** quyết định khi nào các luồng đủ điều kiện được chạy trên các lõi CPU.

Nếu hai ứng dụng cùng mở, hệ điều hành phối hợp sử dụng CPU, bộ nhớ và thiết bị. Các tiến trình được cách ly ở một mức độ nhất định để lỗi trong một chương trình không mặc nhiên cho phép nó đọc toàn bộ bộ nhớ của chương trình khác. Việc chia sẻ dữ liệu giữa tiến trình cần cơ chế có chủ đích như tệp, socket hoặc vùng nhớ chia sẻ.

**Đa nhiệm** làm nhiều công việc có thể cùng tiến triển; **song song** nghĩa là các công việc thực sự thực hiện đồng thời trên nhiều đơn vị xử lý. Một chương trình có nhiều luồng không nhất thiết chạy nhanh hơn vì có thể bị giới hạn bởi khóa, truy cập bộ nhớ, lượng việc hoặc số lõi CPU.

### 4.2. Bộ nhớ ảo và cách ly

Ứng dụng thường nhìn thấy một **không gian địa chỉ ảo**, thay vì thao tác trực tiếp với vị trí RAM vật lý. Hệ điều hành cùng phần cứng quản lý bộ nhớ thiết lập ánh xạ và quyền truy cập. Nhờ đó:

1. Tiến trình có thể tổ chức bộ nhớ của mình mà không cần biết chính xác từng ô RAM vật lý.
2. Hệ thống có thể hạn chế một tiến trình truy cập vùng nhớ không được phép.
3. Bộ nhớ có thể được ánh xạ linh hoạt và có thể sử dụng các kỹ thuật như nạp trang theo nhu cầu.

Bộ nhớ ảo **không đồng nghĩa** với việc lúc nào cũng có một phần dung lượng trên ổ đĩa làm RAM. Việc dùng swap hoặc pagefile chỉ là một khả năng của hệ thống quản lý bộ nhớ.

### 4.3. Hệ thống tệp và thiết bị

Thay vì gửi lệnh vật lý tới SSD, ứng dụng thường làm việc với **tệp, thư mục và đường dẫn**. Hệ điều hành, hệ thống tệp và trình điều khiển phối hợp ánh xạ thao tác này thành các hoạt động lưu trữ.

Ứng dụng có thể yêu cầu đọc 100 byte từ một tệp nhưng việc thực thi thực tế phụ thuộc vào cache, quyền truy cập, thiết bị, cơ chế đồng bộ và trạng thái hệ thống. Lời gọi ghi tệp trả về thành công chưa luôn có nghĩa dữ liệu đã an toàn trước mọi sự cố mất điện: hệ điều hành có thể tạm lưu dữ liệu trong bộ đệm. Khi yêu cầu độ bền cao hơn, chương trình cần cơ chế đồng bộ xuống thiết bị thích hợp và hiểu giới hạn của phần cứng, hệ thống tệp.

### 4.4. Mạng và bảo vệ

Hệ điều hành thường cung cấp **socket** và ngăn xếp giao thức mạng để ứng dụng gửi, nhận dữ liệu qua các kết nối. Ứng dụng không phải tự điều khiển từng gói điện hoặc sóng vô tuyến. Hệ điều hành cũng quản lý các quyền như truy cập tệp, mở cổng mạng hoặc sử dụng thiết bị, với chính sách cụ thể tùy nền tảng.

Đối với ứng dụng, **system call (lời gọi hệ thống)** là cơ chế cơ bản để yêu cầu các dịch vụ mà nhân hệ điều hành cung cấp. Những thư viện cấp cao thường đóng gói lời gọi này. Không phải phép cộng, truy cập biến hay lời gọi hàm nào cũng tạo ra system call.

## 5. Lớp nền tảng thực thi: biến mã chương trình thành hành vi

**Nền tảng thực thi (runtime / execution platform)** bao gồm những thành phần cần thiết để mã của một ngôn ngữ hoặc một dạng chương trình hoạt động: trình thông dịch, máy ảo, trình biên dịch khi chạy, thư viện chuẩn, bộ nạp mã, bộ quản lý bộ nhớ và các dịch vụ hỗ trợ khác. Thành phần nào có mặt phụ thuộc ngôn ngữ và cách triển khai.

### 5.1. Ba con đường thực thi thường gặp

| Con đường | Ví dụ điển hình | Hình dung quá trình |
| --- | --- | --- |
| Biên dịch thành mã máy native | Chương trình C/C++ biên dịch cho một hệ điều hành và kiến trúc CPU cụ thể | Mã nguồn → trình biên dịch/liên kết → mã máy → hệ điều hành nạp và chạy |
| Thông dịch hoặc thực thi qua máy ảo | Python chạy bằng CPython | Mã nguồn → biên dịch thành bytecode nội bộ → máy ảo của trình thông dịch thực thi |
| Biên dịch trung gian, có thể kết hợp JIT | Java trên JVM, ứng dụng .NET trên CLR | Mã nguồn → mã trung gian → runtime thực thi, có thể biên dịch thành mã máy lúc chạy |

Bảng trên mô tả **cách triển khai thường gặp**, không phải ranh giới tuyệt đối: Python có nhiều cách hiện thực; Java cũng có thể được biên dịch sẵn thành mã native; C/C++ thường cần thư viện và môi trường khởi tạo khi chạy. “Ngôn ngữ biên dịch” và “ngôn ngữ thông dịch” là cách nói tắt dễ gây hiểu nhầm nếu không chỉ rõ hệ thống thực thi.

### 5.2. Runtime thường làm gì?

Tùy môi trường, runtime có thể:

- Nạp mã và kết nối các thư viện cần thiết.
- Cung cấp đối tượng, kiểu dữ liệu, ngoại lệ, thu gom rác hoặc các cơ chế quản lý bộ nhớ khác.
- Thực thi bytecode, kiểm tra một số điều kiện khi chạy hoặc biên dịch JIT (Just-In-Time).
- Cung cấp thư viện để xử lý chuỗi, tệp, thời gian, mạng và dữ liệu có cấu trúc.
- Chuyển các yêu cầu cấp cao thành thao tác trên hệ điều hành hoặc mã máy thích hợp.

Ví dụ, khi mã Python gọi một phương thức đọc tệp, thư viện chuẩn và trình thông dịch phối hợp với hệ điều hành. Trong khi đó, nhiều thao tác trên danh sách Python được thực hiện trong runtime và bộ nhớ tiến trình, không phải một system call riêng cho từng phần tử.

### 5.3. Runtime hỗ trợ tính di động, nhưng không xóa hết khác biệt

Mã Java bytecode có thể chạy trên các nền tảng có JVM tương thích; mã Python có thể chạy trên nhiều hệ điều hành có trình thông dịch và thư viện phù hợp. Tuy nhiên, chương trình vẫn có thể phụ thuộc vào đường dẫn, quyền tệp, định dạng dữ liệu, thư viện native, CPU hoặc dịch vụ chỉ có ở một môi trường. **Tính di động là mức độ thỏa mãn các điều kiện tương thích**, không phải bảo đảm rằng bất cứ mã nào cũng chạy y hệt ở mọi nơi.

## 6. Lớp ứng dụng: tạo chức năng có ý nghĩa với người dùng

**Ứng dụng (application)** hiện thực một mục tiêu như quản lý bài học, bán hàng, gọi video hoặc phân tích dữ liệu. Người phát triển thường thao tác với:

- **Giao diện:** trang web, ứng dụng di động, giao diện dòng lệnh hoặc API cho chương trình khác.
- **Quy tắc và thuật toán:** xác minh đầu vào, kiểm tra điều kiện, tính toán, sắp xếp, tìm kiếm.
- **Cấu trúc dữ liệu:** mảng, danh sách, bảng băm, cây, đồ thị và cách biểu diễn trạng thái.
- **Dữ liệu bền vững và tích hợp:** tệp, cơ sở dữ liệu, bộ nhớ đệm, hàng đợi, các dịch vụ mạng.

Một ứng dụng có thể chứa nhiều thành phần độc lập, chẳng hạn trình duyệt ở phía người dùng, dịch vụ API phía máy chủ và hệ quản trị cơ sở dữ liệu. Mỗi thành phần **lại có ngăn xếp phần cứng – hệ điều hành – runtime – ứng dụng riêng**. Do đó, không nên coi “cơ sở dữ liệu” hoặc “mạng” luôn nằm tại một hộp cố định dưới ứng dụng: chúng là những dịch vụ và hạ tầng có thể trải rộng qua nhiều máy.

Trong một hệ thống học tập, thuật toán chọn bài tiếp theo thuộc logic ứng dụng; runtime thực thi thuật toán; hệ điều hành cấp tài nguyên và kết nối mạng; phần cứng thực hiện phép tính và truyền dữ liệu. Mỗi lớp góp phần khác nhau vào cùng một kết quả.

## 7. Truy vết một chương trình nhỏ từ mã nguồn đến phần cứng

Xét đoạn mã Python:

~~~python
diem = [7, 8, 9]
diem_trung_binh = sum(diem) / len(diem)
print(f"Diem trung binh: {diem_trung_binh:.1f}")
~~~

Kết quả mong đợi:

~~~text
Diem trung binh: 8.0
~~~

Diễn biến ở mức khái niệm:

1. **Ứng dụng:** mã chỉ ra dữ liệu cần tính, sử dụng thao tác tổng và số phần tử, sau đó yêu cầu in kết quả.
2. **Runtime Python:** phân tích và thực thi mã; tạo, quản lý các đối tượng; chạy các phép toán và chuẩn bị chuỗi đầu ra.
3. **Hệ điều hành:** tạo hoặc quản lý tiến trình chứa trình thông dịch, phân bổ thời gian CPU và bộ nhớ; khi chương trình xuất văn bản, runtime sử dụng khả năng xuất ra thiết bị hoặc luồng đầu ra của hệ thống.
4. **Phần cứng:** CPU thực hiện mã máy của trình thông dịch và thư viện; bộ nhớ lưu đối tượng và lệnh; dữ liệu cuối cùng có thể được đưa đến thiết bị hiển thị qua các lớp phần mềm và thiết bị liên quan.

Điểm cần nhớ: dòng tính trung bình không “đi xuống hệ điều hành” cho từng phép cộng. Runtime thực hiện phần lớn logic đó trên CPU trong không gian tiến trình. Các ranh giới giữa lớp được vượt qua **khi cần dịch vụ của lớp khác**, chứ không phải mỗi lệnh nguồn luôn đi qua đủ bốn lớp.

### Một ví dụ có tương tác rõ với hệ điều hành

~~~python
with open("ket_qua.txt", "w", encoding="utf-8") as tep:
    tep.write("Kết quả học tập: đạt\n")
~~~

Ở mức ứng dụng, đoạn mã yêu cầu ghi một chuỗi vào tệp. Thư viện Python mã hóa chuỗi thành byte UTF-8 và sử dụng dịch vụ tệp của hệ điều hành. Hệ điều hành kiểm tra đường dẫn và quyền, quản lý bộ đệm và giao tiếp với hệ thống lưu trữ. Số lời gọi hệ thống thực tế phụ thuộc cách runtime triển khai và trạng thái bộ đệm; không nên suy diễn rằng mỗi dòng mã tương ứng đúng một thao tác đĩa.

Chương trình có thể thất bại do không có quyền ghi, thiếu dung lượng, đường dẫn không hợp lệ hoặc lỗi thiết bị. **Thông báo lỗi phát ra trong ứng dụng không chứng minh lỗi bắt nguồn từ logic ứng dụng**: cần lần theo giao diện đã gọi và nguyên nhân do các lớp trả về.

## 8. Ví dụ xuyên suốt: tải thông tin một bài học qua web

Giả sử người học mở trang thông tin bài học. Một mô hình đơn giản của hệ thống là:

~~~text
Trình duyệt trên máy người dùng
    |
    |  Yêu cầu HTTPS: GET /api/lessons/42
    v
Mạng và các thành phần trung gian (nếu có)
    |
    v
Ứng dụng máy chủ / API
    |
    +--> Runtime máy chủ
    |        |
    |        +--> OS máy chủ --> CPU / RAM / card mạng
    |
    +--> Hệ quản trị cơ sở dữ liệu
             |
             +--> Runtime / OS / lưu trữ của máy chạy CSDL
    |
    v
Phản hồi HTTP chứa dữ liệu bài học
    |
    v
Trình duyệt hiển thị cho người học
~~~

Có thể phân rã thành các bước:

1. **Người dùng và trình duyệt:** người học chọn một bài; trình duyệt quyết định yêu cầu tài nguyên phù hợp và chuẩn bị yêu cầu HTTP.
2. **Kết nối mạng:** hệ thống có thể cần phân giải tên miền qua DNS, thiết lập đường truyền và bảo mật bằng TLS cho HTTPS. Các bước cụ thể phụ thuộc kết nối sẵn có và phiên bản giao thức.
3. **Hệ điều hành ở hai đầu:** cung cấp các khả năng truyền dữ liệu qua mạng. Card mạng, bộ xử lý, RAM và thiết bị mạng trung gian đảm nhiệm phần truyền thực tế.
4. **Ứng dụng máy chủ:** nhận yêu cầu, xác định bài học được hỏi, kiểm tra quyền nếu cần, áp dụng quy tắc nghiệp vụ và chuẩn bị truy vấn dữ liệu.
5. **Cơ sở dữ liệu:** hệ quản trị cơ sở dữ liệu xử lý truy vấn, sử dụng chỉ mục hoặc chiến lược truy cập dữ liệu phù hợp, có thể tìm dữ liệu từ RAM/cache hay thiết bị lưu trữ.
6. **Phản hồi và hiển thị:** ứng dụng máy chủ trả dữ liệu; trình duyệt nhận, phân tích và dựng giao diện.

Các bước có thể diễn ra song song, được lưu đệm hoặc bỏ qua nhờ dữ liệu đã có sẵn. Sơ đồ là **luồng giải thích**, không khẳng định đường đi thực tế của mọi yêu cầu.

### Một yêu cầu, nhiều kiểu trừu tượng

| Ở đâu? | Đối tượng mà lập trình viên thường thấy | Chi tiết được che giấu |
| --- | --- | --- |
| Giao diện người dùng | Sự kiện nhấn nút, trạng thái trang | Cách màn hình tạo ra điểm ảnh |
| Ứng dụng web | URL, HTTP request/response, JSON | Các gói dữ liệu và đường truyền cụ thể |
| Thư viện hoặc runtime | Hàm gửi yêu cầu, đối tượng chuỗi, promise/task | Cách lập lịch và biểu diễn đối tượng bên trong |
| Hệ điều hành | Socket, tệp, tiến trình | Điều khiển phần cứng và ánh xạ bộ nhớ |
| Cơ sở dữ liệu | Bảng, hàng, truy vấn SQL | Bố trí trang dữ liệu, chỉ mục, kế hoạch truy vấn |
| Phần cứng | Lệnh, bộ nhớ, thiết bị | Hoạt động ở mức transistor và tín hiệu điện |

Mỗi lớp cho phép giải quyết vấn đề ở một ngôn ngữ phù hợp. Người viết chức năng “tìm bài học theo tên” nghĩ về mô hình dữ liệu và thuật toán tìm kiếm; người tối ưu cơ sở dữ liệu nghĩ về chỉ mục và đường đi đọc dữ liệu; người thiết kế CPU nghĩ về lệnh và luồng dữ liệu.

## 9. Trừu tượng hóa gắn với tư duy thuật toán và độ phức tạp

Nền tảng khoa học máy tính không dừng ở việc gọi đúng API. Chọn thuật toán và cấu trúc dữ liệu quyết định **lượng công việc** mà các lớp phía dưới phải thực hiện.

Giả sử ứng dụng cần tìm một mã bài học trong tập hợp dữ liệu:

- Nếu dữ liệu là danh sách chưa sắp xếp và kiểm tra từng phần tử, tìm kiếm tuyến tính có độ phức tạp thời gian **O(n)** trong trường hợp xấu nhất.
- Nếu dữ liệu được sắp xếp và có thể truy cập phần tử ở vị trí bất kỳ hiệu quả, tìm kiếm nhị phân cần **O(log n)** phép so sánh trong trường hợp xấu nhất.
- Nếu dùng bảng băm được thiết kế phù hợp, tra cứu có thể đạt thời gian kỳ vọng trung bình **O(1)**, nhưng vẫn có chi phí bộ nhớ, băm, xử lý va chạm và trường hợp xấu hơn.

Ký hiệu Big-O mô tả cách chi phí tăng theo kích thước đầu vào trong một mô hình tính toán. Nó **không trực tiếp đo thời gian bằng mili giây**, cũng không thay thế việc đo đạc trên hệ thống thật. Độ trễ mạng, bộ nhớ đệm, truy vấn cơ sở dữ liệu, khóa đồng bộ và cách dữ liệu được bố trí đều có thể chi phối hiệu năng quan sát.

Ví dụ, ứng dụng truy vấn một triệu bản ghi. Tối ưu mã Python nhưng vẫn yêu cầu cơ sở dữ liệu quét toàn bộ bảng có thể không đạt hiệu quả bằng việc thiết kế chỉ mục đúng và chỉ lấy những cột cần thiết. Ngược lại, nếu mạng đang nghẽn thì đổi thuật toán sắp xếp ở phía máy chủ có thể ít ảnh hưởng đến thời gian phản hồi.

**Nguyên tắc thực hành:** dùng phân tích thuật toán để đánh giá khả năng mở rộng, sau đó đo thời gian và tài nguyên theo từng lớp để tìm điểm nghẽn thực tế.

## 10. Lớp trừu tượng không đồng nghĩa với vị trí triển khai

Nhiều thuật ngữ mô tả những cách đóng gói, cô lập hoặc phân phối hệ thống; chúng không thay thế mô hình bốn lớp:

| Khái niệm | Bản chất | Quan hệ với các lớp |
| --- | --- | --- |
| **Thư viện** | Mã được một chương trình sử dụng lại | Có thể cung cấp API cho ứng dụng hoặc hỗ trợ runtime |
| **Framework** | Bộ cấu trúc và quy ước tổ chức ứng dụng | Hoạt động ở mức phần mềm, dựa vào runtime và OS |
| **Container** | Cách đóng gói, cô lập ứng dụng và phụ thuộc bằng các cơ chế hệ điều hành | Trong mô hình container phổ biến trên Linux, các container dùng chung nhân hệ điều hành của máy chủ |
| **Máy ảo hệ thống (VM)** | Môi trường mô phỏng/ảo hóa phần cứng đủ để chạy một hệ điều hành khách | OS khách, runtime và ứng dụng chạy trên tài nguyên được ảo hóa |
| **Dịch vụ đám mây** | Khả năng tính toán, lưu trữ, mạng được cung cấp qua hạ tầng dịch vụ | Vẫn có phần cứng và phần mềm ở phía nhà cung cấp; người dùng được che bớt chi tiết vận hành |
| **Hệ quản trị CSDL** | Phần mềm lưu trữ, truy vấn, quản lý dữ liệu | Là ứng dụng/hệ thống dịch vụ riêng, sử dụng OS, runtime và phần cứng |

Với container, mức cô lập và cơ chế thực thi phụ thuộc nền tảng; không thể suy ra rằng container có một nhân hệ điều hành riêng như VM. Với VM, việc “có hệ điều hành khách” là khác biệt quan trọng. Cả hai đều hữu ích cho triển khai nhưng không làm mất đi các ranh giới giao diện cơ bản.

## 11. Khi hệ thống lỗi hoặc chậm: lần theo lớp nào?

Các lớp giúp **đặt giả thuyết và thu thập bằng chứng**, nhưng chúng không bảo đảm lỗi chỉ thuộc đúng một lớp.

| Triệu chứng | Lớp hoặc thành phần đáng kiểm tra | Bằng chứng có ích |
| --- | --- | --- |
| Kết quả tính toán sai | Logic ứng dụng, kiểu dữ liệu, thuật toán | Dữ liệu đầu vào, kiểm thử, giá trị trung gian |
| Chương trình không khởi động | Gói ứng dụng, runtime, thư viện, ABI/ISA, OS | Thông báo nạp thư viện, phiên bản runtime, kiến trúc máy |
| Không ghi được tệp | Đường dẫn ứng dụng, quyền OS, hệ thống tệp, thiết bị | Mã lỗi, quyền, dung lượng, tình trạng thiết bị |
| Ứng dụng dùng quá nhiều RAM | Dữ liệu ứng dụng, runtime, cache, bộ nhớ OS | Biểu đồ cấp phát, heap profile, mức dùng bộ nhớ |
| Trang web phản hồi chậm | Trình duyệt, mạng, API, CSDL, CPU, lưu trữ | Thời gian từng chặng, trace, log, CPU/I/O metrics |
| Không kết nối được dịch vụ | Cấu hình ứng dụng, DNS, TLS, mạng, cổng và tường lửa | Lỗi kết nối, tên miền đã phân giải, trạng thái dịch vụ |

### Ví dụ phân tích độ trễ

Một trang mất khoảng 1.200 ms để phản hồi. Phân tích trace có thể cho thấy trong một yêu cầu cụ thể:

~~~text
Chặng mạng và thiết lập kết nối:      180 ms
Xử lý và kiểm tra ở ứng dụng:          70 ms
Đợi truy vấn cơ sở dữ liệu:           900 ms
Chuẩn bị và truyền phần còn lại:       50 ms
--------------------------------------------
Tổng trên đường găng quan sát:      1.200 ms
~~~

Đây là **số liệu giả định** và coi các chặng nối tiếp để minh họa. Hệ thống thực có những công việc chồng lấn nên không nên cộng tất cả span một cách máy móc. Trong ví dụ, 900 ms chờ CSDL là nơi hợp lý để điều tra trước: kiểm tra truy vấn, chỉ mục, số bản ghi đọc và việc chờ khóa. Tăng tốc một phép cộng CPU trong ứng dụng khó làm thay đổi đáng kể kết quả.

Một quy trình chẩn đoán có thể áp dụng:

1. **Đo hiện tượng** với đầu vào và môi trường đủ xác định.
2. **Chia đường đi của yêu cầu** thành các chặng quan sát được.
3. **Tìm chặng chi phối** độ trễ, mức dùng tài nguyên hoặc tỉ lệ lỗi.
4. **Đặt giả thuyết về nguyên nhân** ở giao diện hay thành phần liên quan.
5. **Thay đổi một yếu tố có kiểm soát, đo lại và kiểm tra tác dụng phụ.**

Đây cũng là cách áp dụng tư duy phân rã vấn đề và kiểm chứng giả thuyết, hai kỹ năng quan trọng của tư duy tính toán.

## 12. Bảo mật và độ tin cậy là trách nhiệm xuyên lớp

Không có một lớp đơn lẻ nào có thể tự bảo đảm toàn bộ hệ thống an toàn.

- **Ứng dụng** kiểm tra đầu vào, phân quyền theo nghiệp vụ, tránh xử lý dữ liệu người dùng không an toàn và bảo vệ thông tin nhạy cảm.
- **Runtime và thư viện** cần được cập nhật, xử lý đúng đối tượng và bộ nhớ; một số runtime có cơ chế bảo vệ như kiểm tra giới hạn hoặc quản lý bộ nhớ tự động, nhưng không loại bỏ mọi lỗi.
- **Hệ điều hành** cách ly tiến trình, áp dụng quyền truy cập, quản lý tài nguyên và cung cấp cơ chế kiểm toán hoặc bảo vệ khác.
- **Phần cứng** có thể cung cấp các cơ chế hỗ trợ bảo vệ bộ nhớ và thực thi; lỗi phần cứng hoặc kênh rò rỉ vẫn có thể ảnh hưởng lớp trên.
- **Mạng và cơ sở dữ liệu** đòi hỏi bảo vệ truyền thông, xác thực, quyền truy cập và cách lưu trữ phù hợp.

Ví dụ, hệ điều hành có thể ngăn một tiến trình đọc tệp mà nó không có quyền, nhưng nếu ứng dụng đã cấp quyền xem dữ liệu cho nhầm tài khoản thì lỗi nằm ở quy tắc nghiệp vụ. Ngược lại, kiểm tra quyền đúng trong ứng dụng không cứu được hệ thống khi thông tin đăng nhập bị lộ hoặc một thư viện nền có lỗ hổng nghiêm trọng.

**Độ tin cậy** cũng xuyên lớp: chương trình nên xử lý lỗi truy cập tệp, mất kết nối, cạn tài nguyên và dữ liệu không hợp lệ. Khi thao tác lưu dữ liệu quan trọng, cần phân biệt **thành công của lời gọi**, **dữ liệu đã được lưu bền vững** và **trạng thái nghiệp vụ đã nhất quán** — đây là ba yêu cầu không mặc nhiên tương đương.

## 13. Những ngộ nhận thường gặp

**“Ứng dụng chạy trên CPU nên hệ điều hành chỉ là lớp trang trí.”** Sai. CPU thực thi lệnh, còn hệ điều hành cung cấp và kiểm soát nhiều tài nguyên dùng chung như tiến trình, không gian địa chỉ, tệp, mạng và thiết bị. Có môi trường nhúng chạy không có hệ điều hành đầy đủ, nhưng đó là một kiểu thiết kế khác.

**“Mọi dòng mã nguồn đều trở thành một lệnh CPU.”** Sai. Một biểu thức có thể tạo nhiều lệnh; trình biên dịch có thể tối ưu hoặc loại bỏ thao tác; trình thông dịch còn thực thi mã của chính runtime. Mối quan hệ mã nguồn – bytecode – lệnh máy tùy cách triển khai.

**“Ngôn ngữ thông dịch không được biên dịch.”** Không chính xác. Nhiều trình thông dịch có bước biên dịch mã nguồn thành dạng trung gian trước khi thực thi. “Biên dịch” mô tả một quá trình biến đổi mã; “thông dịch” mô tả một cách thực thi.

**“Bộ nhớ ảo là RAM nằm trên ổ cứng.”** Sai. Bộ nhớ ảo trước hết là mô hình địa chỉ và ánh xạ; swap/pagefile chỉ là một cơ chế có thể sử dụng cùng mô hình đó.

**“Chạy trên cloud thì không cần phần cứng.”** Sai. Cloud cung cấp mức trừu tượng cao hơn cho việc thuê và vận hành tài nguyên, trong khi CPU, RAM, mạng và lưu trữ vật lý vẫn tồn tại ở trung tâm dữ liệu.

**“API đã che chi tiết thì không cần hiểu lớp dưới.”** Sai trong thực hành kỹ thuật. Khi xử lý hiệu năng, tính đúng đắn, bảo mật hoặc tính di động, hiểu giới hạn và chi phí bị ẩn sau API giúp đưa ra lựa chọn đúng.

## 14. Cách tự dựng mô hình lớp cho một chức năng mới

Giả sử cần xây chức năng **lưu tiến độ học**. Hãy phân tích lần lượt:

1. **Hành vi ứng dụng:** một tiến độ hợp lệ cần những trường nào? Ai được sửa? Nếu lưu hai lần thì kết quả mong muốn là gì?
2. **Thuật toán và cấu trúc dữ liệu:** biểu diễn tiến độ dưới dạng nào? Tìm hoặc cập nhật theo mã người học và mã bài học có hiệu quả không?
3. **Nền tảng thực thi:** mã chạy ở trình duyệt, trên máy chủ với runtime nào, hay cả hai? Cần những thư viện và phiên bản tương thích nào?
4. **Hệ điều hành và dịch vụ:** tiến trình có quyền truy cập tài nguyên không? Cần socket, tệp hay kết nối tới CSDL? Có giới hạn CPU, RAM hoặc kết nối không?
5. **Phần cứng và mạng:** dữ liệu có đi qua mạng không? Tải đọc/ghi và dung lượng tăng đến mức nào? Điểm nghẽn có thể nằm ở CPU, RAM hay lưu trữ?
6. **Kiểm tra xuyên lớp:** nếu một yêu cầu bị gửi lại, kết nối gián đoạn hoặc tiến trình khởi động lại giữa chừng, dữ liệu cuối cùng có còn đúng không?

Bài tập tư duy: với thao tác **tìm bài học theo từ khóa**, hãy vẽ đường đi từ ô tìm kiếm đến nơi lưu dữ liệu và đánh dấu từng lần vượt qua một giao diện. Sau đó so sánh hai phương án: lọc một danh sách nhỏ đã có trong RAM của trình duyệt và gửi truy vấn tới một dịch vụ tìm kiếm trên máy chủ. Cùng một mục tiêu nhưng chi phí CPU, độ trễ mạng, độ mới dữ liệu và khả năng mở rộng khác nhau rõ rệt.

## 15. Kết nối kiến thức

Các lớp trừu tượng là chiếc cầu giữa nhiều chủ đề nền tảng của khoa học máy tính:

- **Biểu diễn thông tin:** bit, byte, mã hóa ký tự, số nguyên và cấu trúc dữ liệu quyết định máy hiểu và lưu thông tin thế nào.
- **Logic và thuật toán:** biểu thức điều kiện, vòng lặp, tìm kiếm, sắp xếp, tính đúng đắn và độ phức tạp quyết định chương trình làm công việc gì và tốn bao nhiêu bước.
- **Kiến trúc máy tính:** ISA, CPU, cache và bộ nhớ giải thích cách phép toán được thực hiện và vì sao chi phí truy cập dữ liệu quan trọng.
- **Hệ điều hành:** tiến trình, luồng, bộ nhớ ảo, hệ thống tệp và system call giải thích cách nhiều chương trình cùng dùng tài nguyên.
- **Ngôn ngữ và runtime:** trình biên dịch, thông dịch, máy ảo, thư viện và quản lý bộ nhớ nối ý tưởng trong mã nguồn với khả năng của OS và phần cứng.
- **Mạng và cơ sở dữ liệu:** giao thức, dịch vụ, truy vấn, chỉ mục và lưu trữ mở rộng một chương trình thành hệ thống trao đổi dữ liệu với nhiều thành phần.

Khi đọc một đoạn mã hoặc chẩn đoán một hệ thống, hãy tự hỏi: **Đang làm việc với trừu tượng nào? Giao diện nào đang được gọi? Chi phí, điều kiện lỗi và bảo đảm nào bị ẩn bên dưới?** Trả lời được ba câu hỏi ấy giúp chuyển từ việc chỉ biết dùng công cụ sang hiểu cơ chế vận hành của chương trình.
