# Quan hệ giữa nội dung tạo tác, kiến trúc đích và môi trường chạy

Một tệp chương trình có thể được tạo thành công, sao chép nguyên vẹn sang một máy khác nhưng vẫn **không thể chạy trên máy đó**. Lý do không nhất thiết nằm ở lỗi của thuật toán. Nội dung tệp có thể mô tả chỉ thị dành cho bộ xử lý khác, dùng định dạng mà hệ điều hành không nhận biết, yêu cầu một bộ thực thi chưa được cài hoặc phụ thuộc vào các dịch vụ không tồn tại trong môi trường mới.

Để phân tích những trường hợp này, cần phân biệt ba yếu tố liên hệ chặt chẽ:

1. **Nội dung tạo tác** (*artifact*): những byte, cấu trúc, mã lệnh, dữ liệu và metadata thực sự được tạo ra hoặc phân phối.
2. **Kiến trúc đích** (*target architecture/platform*): tập khả năng và quy ước mà tạo tác được thiết kế để sử dụng, đặc biệt là tập lệnh máy, giao diện nhị phân và định dạng sản phẩm.
3. **Môi trường chạy** (*runtime environment*): phần cứng, hệ điều hành hoặc firmware, trình nạp, bộ thực thi, thư viện, cấu hình và quyền thực tế tại nơi chương trình hoạt động.

Trong phạm vi **RUNTIME_FUNDAMENTALS**, đây là quan hệ của **chương trình và phần mềm nói chung**, **không gắn với một ngôn ngữ lập trình cụ thể**. Chúng ta cần hiểu **tạo tác yêu cầu điều gì** và **môi trường có thể đáp ứng những yêu cầu đó hay không**, thay vì chỉ dựa vào tên hoặc phần mở rộng của tệp.

## 1. Tạo tác phần mềm chứa những gì?

### 1.1. Tạo tác là sản phẩm được lưu trữ hoặc phân phối

**Tạo tác phần mềm** là một sản phẩm cụ thể của quá trình phát triển, xây dựng, đóng gói hoặc phân phối: tệp thực thi, thư viện, bytecode, mã nguồn được phân phối để thực thi, gói cài đặt, ảnh container, dữ liệu hoặc cấu hình. Không phải mọi tạo tác đều có thể được thực thi trực tiếp.

| Loại tạo tác | Nội dung điển hình | Điều cần có để sử dụng |
|---|---|---|
| **Tệp thực thi mã máy** | Chỉ thị máy, dữ liệu, bảng ký hiệu hoặc thông tin liên kết, metadata về định dạng và kiến trúc | Bộ nạp tương thích, khả năng thực thi tập lệnh liên quan và các phụ thuộc cần thiết |
| **Thư viện biên dịch sẵn** | Mã máy hoặc mã trung gian cùng giao diện sử dụng | Chương trình gọi, cơ chế liên kết/nạp, quy ước nhị phân phù hợp |
| **Bytecode / mã trung gian** | Các lệnh của một máy ảo hoặc mô hình thực thi đã định nghĩa | Bộ thực thi, trình thông dịch hoặc trình biên dịch tương ứng |
| **Kịch bản / tệp mã dạng văn bản** | Văn bản biểu diễn chỉ thị hoặc cấu trúc chương trình | Trình thông dịch, trình biên dịch hay công cụ xử lý có hỗ trợ định dạng và ngữ nghĩa |
| **Gói ứng dụng / bộ cài** | Một hoặc nhiều thành phần thực thi, thư viện, tài nguyên và metadata | Cơ chế cài đặt, giải nén, nạp hoặc khởi chạy; đôi khi cần chọn biến thể theo nền tảng |
| **Ảnh container** | Hệ thống tệp phân lớp, metadata, chương trình và phụ thuộc được đóng gói | Nền tảng container phù hợp, nhân hệ điều hành và kiến trúc có khả năng thực thi các thành phần bên trong |
| **Tài nguyên dữ liệu / cấu hình** | Ảnh, mẫu, bảng dữ liệu, cấu hình kết nối, tham số | Chương trình hoặc công cụ có khả năng đọc và diễn giải đúng định dạng |

Một tệp có tên **program**, **app** hay **main** chưa nói đủ nó là loại tạo tác nào. Đổi đuôi tệp cũng không tự biến bytecode thành mã máy hay biến một tệp thực thi dành cho nền tảng này thành tệp thực thi dành cho nền tảng khác.

### 1.2. Cần tách ba lớp thông tin trong tạo tác

Với một tạo tác có thể thực thi, có thể hình dung:

~~~text
┌──────────────────────────────────────────────────────────────┐
│ TẠO TÁC                                                      │
├──────────────────────────────────────────────────────────────┤
│ 1. Nội dung chương trình                                     │
│    Mã máy / bytecode / văn bản mã, dữ liệu và hằng số         │
├──────────────────────────────────────────────────────────────┤
│ 2. Cấu trúc và thông tin mô tả                                │
│    Định dạng, điểm vào, phân đoạn, bảng phụ thuộc, metadata   │
├──────────────────────────────────────────────────────────────┤
│ 3. Thành phần đi kèm (nếu có)                                │
│    Thư viện, tài nguyên, cấu hình mặc định, tệp hỗ trợ        │
└──────────────────────────────────────────────────────────────┘
           │
           ▼
Môi trường phải nhận biết, nạp và thực hiện đúng nội dung,
đồng thời cung cấp các khả năng tạo tác yêu cầu.
~~~

Không phải mọi định dạng đều tổ chức thành ba vùng vật lý theo sơ đồ. Sơ đồ chỉ nêu ba **loại thông tin** cần tìm. Một tệp nhị phân có thể nhúng đường dẫn trình nạp động và danh sách thư viện; một tệp mã văn bản có thể không chứa thông tin kiến trúc CPU; một gói ứng dụng có thể đặt thư viện ở tệp riêng.

Điểm quan trọng: **mã lệnh chỉ là một phần của khả năng chạy**. Thông tin về cách nạp, giao diện mà mã gọi, dữ liệu cần mở và quyền thực hiện đều có thể ảnh hưởng đến kết quả.

## 2. Kiến trúc đích gồm nhiều lớp yêu cầu

Từ **kiến trúc đích** thường gợi đến CPU, nhưng khi tạo hoặc phân phối chương trình, *target* có thể bao gồm một tổ hợp rộng hơn. Cần chỉ rõ đang nói đến tầng nào.

### 2.1. ISA: tập lệnh máy của bộ xử lý

**Instruction Set Architecture (ISA)** xác định các chỉ thị máy mà một bộ xử lý thực hiện được, cùng những quy tắc về thanh ghi, mã hóa lệnh và hành vi của chúng. Ví dụ về những họ ISA phổ biến là **x86-64**, **AArch64 (ARM64)**, **RISC-V**. Một tệp chứa chỉ thị máy cho ISA này nhìn chung **không thể được CPU dùng ISA khác thực thi trực tiếp như thể các chỉ thị đó là tương đương**.

Điểm cần phân biệt:

- **ISA** là giao diện chỉ thị được phần mềm quan sát.
- **Vi kiến trúc** (*microarchitecture*) là cách một bộ xử lý cụ thể hiện thực ISA; hai CPU có thể triển khai cùng ISA nhưng khác pipeline, cache và hiệu năng.
- **Tập mở rộng/tính năng CPU** là các khả năng bổ sung ngoài phần nền của họ ISA. Một chương trình yêu cầu lệnh mở rộng mà CPU đang chạy không hỗ trợ vẫn có thể gặp lỗi, ngay cả khi cả hai cùng được gọi là “x86-64”.

Một số chỉ thị có thể chỉ dùng được ở mức đặc quyền cao. Vì vậy, **tương thích ISA chưa đồng nghĩa ứng dụng được phép thực hiện mọi lệnh**; còn có cơ chế đặc quyền và bảo vệ của nền tảng.

### 2.2. ABI: quy ước tương tác ở mức nhị phân

**Application Binary Interface (ABI)** mô tả những quy tắc để các thành phần đã biên dịch tương tác đúng, ví dụ:

- Tham số và giá trị trả về được truyền qua thanh ghi hay vùng nhớ như thế nào.
- Những thanh ghi nào phải được giữ nguyên qua lời gọi hàm.
- Cách bố trí dữ liệu, căn chỉnh bộ nhớ và biểu diễn một số kiểu giá trị.
- Quy tắc đặt tên ký hiệu và liên kết nhị phân.
- Giao diện gọi vào hệ điều hành hoặc thư viện nền tảng, tùy phạm vi ABI.

Hai tệp có thể dùng **cùng ISA** nhưng vẫn **không tương thích ABI**. Khi đó, việc ghép chúng lại hoặc chạy trong nền tảng không phù hợp có thể thất bại ở bước nạp/liên kết, hoặc gây hành vi sai khi truyền dữ liệu và gọi hàm.

Không có **một ABI duy nhất** cho mọi chương trình dùng một họ CPU. ABI phụ thuộc hệ điều hành, công cụ xây dựng, kiến trúc và quy ước của các thành phần tham gia.

### 2.3. Định dạng tệp và cơ chế nạp

Để thực thi mã máy, môi trường thường cần đọc một định dạng mà **bộ nạp** (*loader*) hiểu được, chẳng hạn:

| Định dạng thường gặp | Bối cảnh sử dụng điển hình | Lưu ý |
|---|---|---|
| **ELF** | Nhiều hệ thống Unix-like, Linux và môi trường nhúng | Một tệp ELF vẫn có thể dành cho ISA, ABI hoặc môi trường khác nhau. |
| **PE** | Nền tảng Windows | Cùng phần mở rộng tệp không bảo đảm mọi bản PE chạy trên cùng CPU hay phiên bản hệ thống. |
| **Mach-O** | Các hệ thống của Apple | Có thể chứa mã cho kiến trúc cụ thể hoặc tham gia một gói có nhiều lát kiến trúc. |
| **Raw binary / firmware image** | Một số hệ thống nhúng hoặc công đoạn nạp đặc thù | Thường cần cơ chế biết rõ vị trí và cách nạp; không nhất thiết có metadata đủ để OS tự chạy. |

Đây là **ví dụ về họ định dạng**, không phải ánh xạ một-một giữa định dạng và hệ điều hành. Một nền tảng có thể hỗ trợ nhiều định dạng hoặc cơ chế tương thích, và cùng một định dạng có thể được sử dụng trong nhiều môi trường.

Chỉ thị máy có thể đúng ISA nhưng tệp vẫn không nạp được vì **định dạng**, **điểm vào**, **cách bố trí phân đoạn**, **trình nạp được yêu cầu** hoặc **quy tắc liên kết** không phù hợp.

### 2.4. Khái niệm “target” khi xây dựng

Trong quy trình tạo sản phẩm, cần phân biệt:

| Thuật ngữ | Nghĩa |
|---|---|
| **Build machine / build host** | Máy đang chạy công cụ tạo ra sản phẩm. |
| **Target architecture / target platform** | Kiến trúc và nền tảng mà sản phẩm được tạo ra để sử dụng. |
| **Runtime host** | Máy hoặc môi trường thực tế nơi tạo tác được chạy. |

Một máy xây dựng x86-64 có thể tạo ra mã máy dành cho ARM64 bằng **cross-compilation**. Điều đó không có nghĩa CPU x86-64 tự chạy được tệp ARM64 vừa tạo. Nó chỉ nói rằng **công cụ xây dựng tạo mã cho một đích khác máy xây dựng**.

Ngược lại, một tệp bytecode độc lập với ISA CPU có thể được tạo trên nhiều loại máy rồi chạy bằng **bộ thực thi phù hợp** ở các nền tảng khác nhau. Sự độc lập đó vẫn có điều kiện: phiên bản bộ thực thi, tính năng hỗ trợ và dịch vụ bên ngoài phải đáp ứng nhu cầu chương trình.

## 3. Môi trường chạy phải cung cấp những gì?

Một cách hình dung hữu ích là xem môi trường chạy như tập hợp các lớp có nhiệm vụ riêng:

~~~text
                         CHƯƠNG TRÌNH / TẠO TÁC
                                   │
                 ┌─────────────────┴─────────────────┐
                 │                                   │
         Mã máy native                  Bytecode / mã văn bản
                 │                                   │
       Bộ nạp và liên kết                 Bộ thực thi hỗ trợ
       phù hợp định dạng                  (VM / interpreter /
                 │                        compiler nếu cần)
                 └─────────────────┬─────────────────┘
                                   │
                     Thư viện, API, cấu hình,
                     dữ liệu và quyền truy cập
                                   │
                          Hệ điều hành /
                         firmware (nếu có)
                                   │
                     Phần cứng hoặc nền tảng
                         ảo hóa được cung cấp
~~~

Các lớp được vẽ theo **chức năng**, không phải sơ đồ bắt buộc cho mọi hệ thống. Mã máy native cũng có thể được sinh từ bytecode trong lúc chạy. Một hệ thống bare-metal có thể bỏ qua hệ điều hành; bộ thực thi có thể tích hợp sẵn vào ứng dụng; hệ thống ảo hóa có thể đặt thêm lớp bên dưới OS.

Những điều kiện thường phải được thỏa mãn gồm:

1. **Nhận diện:** môi trường biết tạo tác thuộc định dạng nào và dùng bộ nạp hoặc bộ thực thi nào.
2. **Thực thi chỉ thị:** phần cứng hoặc công cụ mô phỏng/biên dịch có thể thực hiện tập lệnh cần thiết.
3. **Tương thích giao diện:** ABI, API và các quy ước liên kết hay dữ liệu đáp ứng yêu cầu.
4. **Có phụ thuộc:** thư viện, dịch vụ, bộ thực thi, tệp dữ liệu và phiên bản phù hợp sẵn có.
5. **Có khả năng vận hành:** quyền truy cập, cấu hình, thiết bị, bộ nhớ và tài nguyên đáp ứng công việc.

Đây là **các điều kiện phối hợp**, không phải danh sách gồm năm bước luôn diễn ra tuần tự. Một số điều kiện được kiểm tra trước khi khởi động; một số chỉ bộc lộ sau khi chương trình chạy và gặp đường xử lý liên quan.

## 4. Ba con đường từ tạo tác đến lúc chạy

### 4.1. Con đường A: mã máy dành cho một đích cụ thể

~~~text
Mã nguồn / biểu diễn chương trình
             │
       Công cụ biên dịch
       hoặc tạo mã máy
             │
             ▼
    Tạo tác mã máy với:
    ISA + ABI + định dạng + phụ thuộc
             │
             ▼
    Nền tảng đích nhận và nạp
             │
             ▼
    CPU thực hiện chỉ thị máy
~~~

Ví dụ: một công cụ được tạo thành tệp thực thi cho **Linux trên x86-64**. Khi được chuyển sang máy **Windows trên x86-64**, họ CPU vẫn có thể phù hợp nhưng định dạng tệp, ABI và giao diện hệ thống lại không nhất thiết tương thích. Khi chuyển sang máy **Linux trên ARM64**, còn có thêm khác biệt về ISA.

Đây là lý do nói “máy mới cũng có CPU 64-bit” **không đủ** để khẳng định có thể chạy tệp. Kích thước địa chỉ 64-bit không thay thế thông tin về **họ ISA**, định dạng và ABI.

### 4.2. Con đường B: bytecode và bộ thực thi trung gian

~~~text
Mã nguồn / biểu diễn chương trình
             │
      Sinh bytecode hoặc IR
             │
             ▼
  Tạo tác theo tập lệnh ảo
             │
             ▼
      Bộ thực thi phù hợp
        ├─ diễn giải lệnh
        ├─ biên dịch thành mã máy trước khi chạy
        └─ tạo hoặc tối ưu mã máy trong lúc chạy
             │
             ▼
     Chương trình hoạt động
     trên môi trường hiện tại
~~~

**Bytecode không nhất thiết là mã máy của CPU**. Bộ thực thi hiểu ý nghĩa của nó và triển khai ý nghĩa đó bằng các cơ chế trên máy đang chạy. Nhờ vậy, một định dạng bytecode có thể hỗ trợ nhiều kiến trúc CPU **nếu có bộ thực thi phù hợp trên từng nền tảng**.

Tuy nhiên, cùng bytecode vẫn có thể không chạy ở nơi khác do **không tương thích phiên bản máy ảo**, yêu cầu **API đặc thù**, thiếu **thư viện**, hoặc giả định về **đường dẫn, thiết bị, quyền, cấu hình**. Không thể suy ra “bytecode” đồng nghĩa với “chạy ở mọi nơi”.

### 4.3. Con đường C: mã dạng văn bản được công cụ xử lý

Một tạo tác ở dạng văn bản có thể được đọc bởi trình thông dịch hoặc bộ biên dịch trong lúc khởi chạy:

~~~text
Tệp văn bản chứa mô tả chương trình
             │
             ▼
      Trình xử lý phù hợp
    (parser, interpreter hoặc compiler)
             │
             ▼
    Thực hiện các thao tác chương trình
             │
             ▼
    Dùng thư viện, API, tài nguyên hệ thống
~~~

Tệp văn bản thường **không nhúng trực tiếp chỉ thị CPU phải dùng**, nhưng **trình xử lý tệp** lại là phần mềm phải tương thích với môi trường chạy. Bản thân chương trình cũng có thể gọi các thành phần native phụ thuộc kiến trúc hoặc API riêng của hệ điều hành.

Nếu hệ thống không tìm thấy trình xử lý cần thiết, chương trình có thể không khởi động dù nội dung văn bản hoàn toàn hợp lệ. Ngược lại, có trình xử lý đúng phiên bản cũng chưa bảo đảm các phụ thuộc và tài nguyên lúc chạy đã đầy đủ.

## 5. Ma trận ví dụ: cùng tạo tác, kết quả khác nhau

| Tạo tác hoặc giả định | Môi trường chạy | Kết quả có thể xảy ra và lý do |
|---|---|---|
| Tệp native dành cho Linux x86-64 | Linux x86-64, hỗ trợ đúng ABI và phụ thuộc | **Có thể chạy**, nếu định dạng, thư viện, quyền và tài nguyên phù hợp. |
| Cùng tệp native Linux x86-64 | Windows x86-64 thông thường, không có lớp tương thích | **Thường không chạy trực tiếp**: CPU cùng họ nhưng giao diện và cơ chế nạp khác. |
| Cùng tệp native Linux x86-64 | Linux ARM64 không có mô phỏng hay chuyển dịch | **Không chạy trực tiếp** vì khác ISA. |
| Tệp native ARM64 yêu cầu tính năng CPU mở rộng | Máy ARM64 thiếu tính năng đó | Có thể **không thực thi được một số lệnh**, dù cùng họ ISA. |
| Bytecode cho máy ảo phiên bản yêu cầu | Máy có bộ thực thi hỗ trợ và phụ thuộc tương ứng | **Có thể chạy** dù ISA CPU của máy khác máy xây dựng. |
| Cùng bytecode | Máy chỉ có bộ thực thi phiên bản không hỗ trợ lệnh/tính năng yêu cầu | **Có thể bị từ chối hoặc lỗi** khi xác minh, nạp hay thực thi. |
| Tệp mã dạng văn bản | Máy không có trình xử lý thích hợp | **Không thể thực thi theo cách dự định** nếu không cài/cung cấp công cụ tương ứng. |
| Ảnh container chứa tệp native x86-64 | Host ARM64 chỉ có cơ chế container, không có emulation phù hợp | **Không tự động chạy được** mã máy x86-64 chỉ nhờ đặt nó trong container. |

Mỗi kết quả nêu **khả năng theo điều kiện đã ghi**, không phải dự đoán chắc chắn về một máy cụ thể. Các lớp tương thích, mô phỏng, chuyển dịch nhị phân, máy ảo hoặc gói phân phối đa kiến trúc có thể làm thay đổi trường hợp thực tế. Khi tồn tại, cần nêu rõ **thành phần nào đảm nhiệm việc tương thích**.

## 6. Tạo tác và phụ thuộc: đóng gói được đến đâu?

### 6.1. Liên kết tĩnh và liên kết động

Một chương trình native có thể sử dụng chức năng từ thư viện. Trong mô hình đơn giản:

- **Liên kết tĩnh:** mã thư viện cần thiết được kết hợp vào sản phẩm thực thi tại một công đoạn xây dựng.
- **Liên kết động:** tạo tác giữ thông tin để nạp hoặc liên kết thư viện tương ứng khi chương trình khởi chạy hoặc trong lúc hoạt động.

Liên kết tĩnh có thể giảm số phụ thuộc thư viện phải cài riêng, nhưng **không tự biến tệp thành sản phẩm độc lập với ISA, ABI, hệ điều hành, thiết bị hay cấu hình**. Nó cũng không nhất thiết nhúng mọi phụ thuộc; một ứng dụng vẫn có thể cần tệp dữ liệu, dịch vụ mạng, quyền hệ thống hoặc thành phần được nạp động sau đó.

Liên kết động tạo cơ hội chia sẻ thư viện và cập nhật chúng độc lập, đồng thời mang theo điều kiện về **phiên bản**, **ABI**, vị trí nạp và tính tương thích. Ngay cả khi tên thư viện giống nhau, việc thay đổi giao diện nhị phân hoặc hành vi API có thể gây lỗi.

### 6.2. Phụ thuộc không chỉ là thư viện

Hãy xét một chương trình có nhiệm vụ tạo báo cáo. Nó có thể cần:

| Phụ thuộc | Ví dụ | Lỗi có thể gặp |
|---|---|---|
| Bộ thực thi | Trình thông dịch hoặc máy ảo phù hợp | Không tìm được runtime, bytecode không được hỗ trợ |
| Thành phần mã | Thư viện, module, plugin | Thiếu thư viện, sai ABI, không nạp được module |
| Dữ liệu | Mẫu báo cáo, bảng quy đổi, cấu hình | Không mở được tệp, định dạng dữ liệu khác mong đợi |
| Dịch vụ | Cơ sở dữ liệu, API, hệ thống tên miền | Kết nối thất bại, giao thức không tương thích |
| Quyền | Quyền đọc thư mục, ghi đầu ra, dùng thiết bị | Bị từ chối truy cập |
| Tài nguyên | RAM, dung lượng đĩa, kết nối mạng | Hết bộ nhớ, đầy đĩa, vượt hạn mức |
| Môi trường | Biến cấu hình, múi giờ, locale, đường dẫn | Đọc sai dữ liệu hoặc tạo kết quả không nhất quán |

Vì thế, “đã chép đủ tệp thực thi” và “đã triển khai đầy đủ một chương trình có thể hoạt động” là hai nhận định khác nhau.

### 6.3. Ảnh đa kiến trúc, container và máy ảo

**Gói đa kiến trúc** có thể chứa nhiều biến thể mã máy, chẳng hạn một biến thể x86-64 và một biến thể ARM64. Cơ chế cài đặt hoặc nạp sẽ chọn phiên bản phù hợp với đích. Khả năng hỗ trợ nhiều kiến trúc đến từ **việc cung cấp đủ biến thể hoặc có lớp chuyển dịch**, không phải vì các byte mã máy tự đổi ý nghĩa.

**Container** thường đóng gói chương trình cùng phần phụ thuộc trong một hệ thống tệp, nhưng vẫn phụ thuộc vào cơ chế của hệ điều hành host hoặc lớp ảo hóa và vào kiến trúc thực thi của các chương trình nằm trong ảnh. Nó giải quyết một phần vấn đề phân phối/môi trường, không tự loại bỏ mọi yêu cầu nền tảng.

**Máy ảo hệ thống** có thể mang theo hệ điều hành khách và mô phỏng hoặc ảo hóa phần cứng. Nếu hệ thống thật cần chạy tạo tác dành cho một ISA khác, thường phải có cơ chế mô phỏng/chuyển dịch phù hợp; chỉ nói “máy ảo” là chưa đủ để kết luận có hỗ trợ xuyên kiến trúc.

## 7. Từ build host đến runtime host: ví dụ xuyên kiến trúc

Giả sử nhóm phát triển dùng **máy xây dựng x86-64** để tạo ứng dụng thu thập dữ liệu cho thiết bị **ARM64 chạy Linux**.

~~~text
MÁY XÂY DỰNG                                  THIẾT BỊ ĐÍCH
CPU x86-64 / OS của máy build                CPU ARM64 / Linux
         │                                             ▲
         ▼                                             │
Công cụ cross-compile                                │
Target: ARM64 + Linux + ABI phù hợp                   │
         │                                             │
         ▼                                             │
Tạo tác native ARM64 ───── phân phối/cài đặt ──────────┘
                                                  │
                                       Loader đọc tạo tác
                                                  │
                                       CPU ARM64 chạy mã
                                                  │
                                       Ứng dụng dùng API,
                                       thư viện, dữ liệu
~~~

Để sản phẩm chạy thành công, cần đồng thời:

1. Công cụ sinh mã đúng **ISA ARM64** và các tính năng CPU thiết bị hỗ trợ.
2. Định dạng thực thi và **ABI** tương thích với nền tảng Linux đích.
3. Các thư viện và thành phần được liên kết tương thích; nếu liên kết động, môi trường phải cung cấp phiên bản cần thiết.
4. Hệ điều hành và thiết bị cung cấp quyền, giao diện và tài nguyên mà chương trình sử dụng.
5. Tạo tác được phân phối đúng và khởi chạy bằng cơ chế phù hợp.

Nếu đồng nghiệp chạy thử **tệp ARM64 đó trên máy xây dựng x86-64**, không thể mặc nhiên kỳ vọng nó hoạt động. Cần một thiết bị đích, môi trường giả lập/chuyển dịch hoặc một bản xây dựng riêng cho x86-64.

Nếu sản phẩm thay vì mã máy native là **bytecode cho một máy ảo**, bước tạo tác sẽ nhắm đến **tập lệnh/phiên bản của máy ảo**. Khi đó cả máy x86-64 và thiết bị ARM64 cần có **bộ thực thi tương thích**, và bản thân những API/phụ thuộc ứng dụng sử dụng vẫn phải có trên từng môi trường.

### Đổi tệp mà không đổi mã nguồn vẫn có thể thay yêu cầu runtime

Giả sử cùng một mã nguồn và cùng một thuật toán được xây dựng thành ba sản phẩm:

~~~text
                          CÙNG LOGIC CHƯƠNG TRÌNH
                                    │
                 ┌──────────────────┼──────────────────┐
                 │                  │                  │
              Build A            Build B            Build C
                 │                  │                  │
                 ▼                  ▼                  ▼
           Native x86-64      Native ARM64       Bytecode VM
             Linux              Linux           phiên bản N
                 │                  │                  │
                 ▼                  ▼                  ▼
          Loader/ABI và      Loader/ABI và     Bộ thực thi VM,
          CPU x86-64         CPU ARM64         thư viện/API
~~~

**Tính tương thích gắn với sản phẩm thực tế**, không chỉ gắn với mã nguồn hoặc tên dự án. Một thay đổi tùy chọn biên dịch, phiên bản công cụ hoặc bộ thư viện liên kết có thể khiến tạo tác mới yêu cầu các tính năng mà môi trường cũ chưa hỗ trợ.

## 8. Chẩn đoán lỗi theo đúng tầng

### 8.1. Dấu hiệu và câu hỏi kiểm tra

| Dấu hiệu | Tầng cần kiểm tra trước | Câu hỏi định hướng |
|---|---|---|
| Hệ thống báo không nhận diện được tệp để thực thi | Định dạng/loader/ISA | Đây là loại tạo tác gì? Bộ nạp có hỗ trợ định dạng và ISA của nó không? |
| Không tìm thấy chương trình hoặc trình xử lý để khởi chạy | Cơ chế gọi và bộ thực thi | Đường dẫn đúng chưa? Có cần interpreter/VM? Trình nạp được chỉ định có tồn tại không? |
| Thiếu thư viện hoặc không giải quyết được ký hiệu | Liên kết và phụ thuộc | Thư viện có đúng kiến trúc, ABI, phiên bản và vị trí nạp không? |
| Chạy đến một phép toán rồi gặp chỉ thị không hợp lệ | Khả năng ISA/CPU hoặc mã bị lỗi | CPU có hỗ trợ lệnh/tập mở rộng không? Có nhảy sai vào dữ liệu hoặc mã hỏng không? |
| Bị từ chối truy cập | Quyền và chính sách môi trường | Người chạy có quyền với tệp, thiết bị, tài nguyên cần dùng không? |
| Khởi động được nhưng không kết nối dịch vụ | Phụ thuộc vận hành | Địa chỉ, cấu hình, mạng, chứng thực và giao thức có phù hợp không? |
| Cùng tệp chạy được ở máy A nhưng lỗi ở máy B | Khác biệt môi trường thực tế | Có khác kiến trúc, OS, ABI, thư viện, CPU feature, cấu hình hoặc tài nguyên không? |

Đây là **gợi ý chẩn đoán**, không phải bảng khẳng định nguyên nhân duy nhất. Chẳng hạn, lỗi “illegal instruction” có thể do tập lệnh không hỗ trợ **hoặc** do lỗi bộ nhớ khiến chương trình nhảy đến vùng không chứa chỉ thị hợp lệ.

### 8.2. Quy trình kiểm tra có thứ tự

Khi nhận một tạo tác không chạy được, hãy tiến hành:

**Bước 1 — Xác định tạo tác thực sự là gì.** Quan sát định dạng và metadata bằng công cụ thích hợp với nền tảng; xác định đó là mã máy, bytecode, văn bản, thư viện, gói cài đặt hay dữ liệu. Không kết luận dựa riêng vào tên tệp.

**Bước 2 — Xác định yêu cầu của tạo tác.** Với native: kiểm tra ISA, phiên bản tính năng CPU, ABI, định dạng và phụ thuộc. Với bytecode hoặc mã văn bản: xác định bộ thực thi, phiên bản, API và thư viện cần thiết.

**Bước 3 — Xác định môi trường đang có.** Ghi nhận CPU/ISA và khả năng mở rộng, OS/firmware, bộ nạp, bộ thực thi, thư viện, quyền, cấu hình, tài nguyên và dịch vụ liên quan.

**Bước 4 — So sánh từng tầng.** Nếu khác ISA, cần bản xây dựng đúng kiến trúc hoặc lớp chuyển dịch. Nếu khác ABI/định dạng, cần sản phẩm đúng nền tảng hoặc lớp tương thích. Nếu thiếu runtime/thư viện, cần phiên bản tương thích. Nếu thiếu quyền hoặc dữ liệu, phải xử lý điều kiện vận hành tương ứng.

**Bước 5 — Xác minh bằng một lần chạy có kiểm soát.** Ghi nhận lỗi và log thực tế. Khi thay đổi môi trường hoặc bản tạo tác, kiểm tra lại chức năng có liên quan; việc chương trình vừa khởi động thành công chưa chứng minh mọi nhánh xử lý đều tương thích.

~~~text
       TẠO TÁC KHÔNG CHẠY ĐƯỢC
                  │
                  ▼
       Đúng loại/định dạng?
             │           │
           Không        Có
             │           ▼
         Kiểm tra     Có loader hoặc
         đầu vào      runtime phù hợp?
                         │        │
                       Không     Có
                         │        ▼
                   Cung cấp    Đúng ISA/ABI/
                   bộ xử lý    phiên bản/API?
                                  │       │
                                Không    Có
                                  │       ▼
                             Chọn đúng  Kiểm tra thư viện,
                             target /   cấu hình, quyền,
                             chuyển dịch tài nguyên, dữ liệu
                                             │
                                             ▼
                                    Chạy và quan sát lỗi
~~~

**Lưu ý:** Các nhánh là thứ tự kiểm tra thực tế, không phải những điều kiện loại trừ nhau. Một sản phẩm có thể đồng thời sai ISA và thiếu thư viện; sửa một điều kiện chưa chắc đã đủ.

## 9. Câu hỏi tự kiểm tra

### Câu 1. Cùng một CPU 64-bit có bảo đảm dùng chung tệp thực thi không?

**Trả lời:** Không. Phải xét họ ISA, tính năng CPU, định dạng tệp, ABI, hệ điều hành, bộ nạp và các phụ thuộc. “64-bit” chỉ mô tả một phần đặc tính của nền tảng.

### Câu 2. Vì sao máy xây dựng x86-64 vẫn tạo được ứng dụng cho ARM64?

**Trả lời:** Công cụ cross-compile có thể **sinh mã dành cho kiến trúc đích** khác kiến trúc mà công cụ đang chạy. Máy xây dựng không bắt buộc phải thực thi trực tiếp tạo tác ARM64 đã tạo.

### Câu 3. Bytecode được tạo trên máy A có chắc chạy được trên máy B không?

**Trả lời:** Chưa chắc. Máy B cần có bộ thực thi hỗ trợ định dạng/phiên bản bytecode, cùng API, thư viện và các điều kiện vận hành mà chương trình yêu cầu.

### Câu 4. Liên kết tĩnh có làm tệp native chạy được trên mọi hệ điều hành?

**Trả lời:** Không. Liên kết tĩnh có thể đưa một phần mã thư viện vào tệp thực thi, nhưng không loại bỏ yêu cầu tương thích ISA, ABI, định dạng nạp, quyền truy cập hoặc những phụ thuộc còn lại.

### Câu 5. Tệp native x86-64 được đóng trong một ảnh container rồi chuyển đến host ARM64. Container có tự chuyển đổi chỉ thị không?

**Trả lời:** Không. Cần chọn biến thể ARM64 phù hợp hoặc cung cấp cơ chế chuyển dịch/mô phỏng tương ứng. Container không tự thay đổi ý nghĩa của mã máy bên trong.

### Câu 6. Một ứng dụng mở được nhưng lỗi khi dùng tính năng xuất báo cáo. Điều đó nói gì?

**Trả lời:** Những điều kiện cần cho **khởi động** có thể đã đủ, nhưng một nhánh xử lý khác vẫn thiếu tệp dữ liệu, quyền, thư viện, dịch vụ hoặc tính năng runtime. Cần kiểm tra phụ thuộc của đường thực thi bị lỗi.

## 10. Tóm lược tư duy

Mối quan hệ có thể ghi nhớ bằng một công thức về **điều kiện**, không phải phép tính số học:

~~~text
Chương trình có thể hoạt động
          ⇐
Tạo tác được nhận diện và có cơ chế thực thi phù hợp
          +
Kiến trúc/tập lệnh và giao diện được hỗ trợ
          +
Thư viện, API, dữ liệu, quyền và tài nguyên đáp ứng nhu cầu
~~~

Ký hiệu trên chỉ có nghĩa **cần thỏa mãn các điều kiện liên quan**, không khẳng định rằng đủ điều kiện thì chương trình chắc chắn không có lỗi logic. Kiến trúc đích cho biết tạo tác hướng đến khả năng nào; môi trường chạy cho biết những khả năng nào **thực sự tồn tại**. Bản thân tạo tác lưu các chỉ thị, cấu trúc và yêu cầu để nối hai phía ấy lại với nhau.

Khi gặp câu “tệp này chạy trên máy nào?”, hãy tách thành ba câu hỏi cụ thể: **Tệp thực sự chứa gì? Nó được tạo cho đích nào? Máy đang xét cung cấp được những điều kiện nào?** Cách phân tích này dùng được với mã máy, bytecode, mã văn bản, thư viện, ảnh container và nhiều dạng phần mềm khác mà không phụ thuộc một ngôn ngữ lập trình riêng.
