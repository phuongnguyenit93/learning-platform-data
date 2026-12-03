# Vai trò của bộ nạp và bộ liên kết trong chuỗi thực thi

Một chương trình có thể đã được biên dịch thành mã máy nhưng vẫn chưa sẵn sàng chạy. Những phần mã cần thiết có thể đang nằm trong nhiều tệp khác nhau; các tham chiếu giữa hàm và dữ liệu cần được nối đúng; chương trình cần được đặt vào không gian địa chỉ phù hợp; thư viện phụ thuộc phải được tìm thấy và những địa chỉ cần điều chỉnh phải được xử lý. **Bộ liên kết** và **bộ nạp** đảm nhận các phần việc khác nhau trong chuỗi đó.

Bài học thuộc chương **Nạp mã và liên kết** của **RUNTIME_FUNDAMENTALS**: tìm hiểu runtime của chương trình và phần mềm nói chung, độc lập với một ngôn ngữ lập trình cụ thể. Ta xét cả giai đoạn tạo tạo tác, chuẩn bị trước khi chạy và nạp các thành phần lúc chạy. Các cơ chế cụ thể thay đổi theo hệ điều hành, định dạng nhị phân, kiến trúc và kiểu môi trường thực thi.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt vai trò của bộ liên kết tĩnh, bộ nạp và bộ liên kết động.
2. Giải thích vì sao các tệp mã và dữ liệu cần được sắp xếp, giải quyết tham chiếu và tái định vị.
3. Mô tả chuỗi từ tệp đối tượng đến ảnh chương trình được nạp và bắt đầu thực thi.
4. Phân biệt liên kết tĩnh, liên kết động, nạp theo nhu cầu và liên kết trễ.
5. Nhận diện trách nhiệm của hệ điều hành, host, runtime, bộ nạp và các công cụ xây dựng.
6. Chẩn đoán lỗi theo đúng giai đoạn: tạo mã, liên kết, nạp, liên kết động, khởi tạo hoặc xử lý lúc chạy.

## 1. Vì sao cần nạp mã và liên kết?

Một chương trình thường không được tạo ra như một khối mã duy nhất. Mã có thể được chia thành nhiều đơn vị; mỗi đơn vị tham chiếu tới hàm hoặc dữ liệu được định nghĩa ở đơn vị khác. Ngoài mã do dự án tạo ra, chương trình có thể sử dụng thư viện của nền tảng hoặc thành phần dùng chung.

Ví dụ, một ứng dụng xử lý tệp có thể phụ thuộc vào:

- Mô-đun chứa logic đọc và kiểm tra dữ liệu.
- Thư viện dùng chung để xử lý định dạng.
- Thư viện hệ thống để mở tệp, cấp phát bộ nhớ hoặc ghi log.
- Cơ chế runtime hoặc host để khởi tạo và quản lý vòng đời.
- Những thành phần bổ sung chỉ được nạp khi một tính năng cụ thể được gọi.

Nếu các tham chiếu này chưa được giải quyết, chương trình có thể chứa những vị trí chưa biết địa chỉ đích cuối cùng. Nếu các vùng mã và dữ liệu chưa được đặt vào bộ nhớ, CPU chưa có trạng thái phù hợp để thực thi chúng.

**Liên kết** (*linking*) giải quyết quan hệ giữa các đơn vị mã và dữ liệu, có thể ở giai đoạn xây dựng hoặc khi chạy. **Nạp** (*loading*) chuẩn bị một ảnh chương trình hoặc mô-đun trong môi trường thực thi để có thể sử dụng. Hai công việc liên quan chặt chẽ nhưng không đồng nghĩa.

### 1.1. Chuỗi tổng quát

```mermaid
flowchart TD
    A["Mã nguồn / mô tả chương trình"] --> B["Biên dịch hoặc tạo mã"]
    B --> C["Các tệp đối tượng / mô-đun"]
    C --> D["Bộ liên kết tĩnh"]
    D --> E["Tạo tác thực thi hoặc thư viện"]
    E --> F["Bộ nạp của môi trường"]
    F --> G["Ánh xạ mã và dữ liệu vào ngữ cảnh chạy"]
    G --> H["Bộ liên kết động nếu cần"]
    H --> I["Khởi tạo runtime và thành phần"]
    I --> J["Chuyển điều khiển tới logic chương trình"]
    J --> K["Thực thi và có thể nạp thêm thành phần"]
```

Sơ đồ là mô hình tham chiếu cho chương trình có giai đoạn tạo mã và nạp. Một số môi trường thay đổi thứ tự, gộp vai trò hoặc bỏ qua một số bước. Ví dụ, firmware có thể đặt ảnh vào địa chỉ cố định; máy ảo có thể nạp mô-đun bytecode; một ứng dụng có thể tải plugin muộn trong lúc đang chạy.

### 1.2. Các thuật ngữ cần tách biệt

| Thuật ngữ | Vai trò chính | Thời điểm thường gặp |
| --- | --- | --- |
| **Compiler / code generator** | Chuyển biểu diễn chương trình thành mã đối tượng, mã máy hoặc mã trung gian. | Giai đoạn xây dựng hoặc lúc chạy với JIT. |
| **Object file / mô-đun đầu vào** | Chứa mã, dữ liệu và thông tin cần thiết để liên kết hoặc nạp tiếp. | Sau khi tạo mã, trước khi tạo ảnh cuối. |
| **Static linker** | Kết hợp các đơn vị đầu vào, giải quyết ký hiệu và tạo ảnh liên kết. | Thường ở giai đoạn xây dựng. |
| **Loader** | Đưa ảnh chương trình/mô-đun vào môi trường thực thi và thiết lập ngữ cảnh cần thiết. | Khi khởi chạy hoặc khi nạp mô-đun. |
| **Dynamic linker** | Nạp thư viện dùng chung, giải quyết tham chiếu động và áp dụng các điều chỉnh cần thiết. | Khi khởi chạy hoặc trong lúc chạy. |
| **Runtime / host** | Cung cấp dịch vụ và quản lý trạng thái thực thi theo mô hình của nền tảng. | Trước và trong lúc chạy. |

Một hệ thống có thể tích hợp bộ nạp và bộ liên kết động trong cùng một thành phần. Tên gọi của công cụ cũng có thể khác nhau. Điều quan trọng là phân biệt **công việc được thực hiện**, không chỉ dựa vào tên tiến trình hoặc tệp.

## 2. Bộ liên kết tĩnh làm gì?

Bộ liên kết tĩnh (*static linker*) thường nhận các tệp đối tượng và thư viện đầu vào, kết hợp chúng thành một tệp thực thi hoặc một thư viện khác. Nó xử lý các tham chiếu mà có thể xác định trong giai đoạn liên kết, sắp xếp các vùng mã/dữ liệu và tạo thông tin để môi trường nạp có thể sử dụng.

### 2.1. Tệp đối tượng và tham chiếu chưa giải quyết

Một tệp đối tượng có thể chứa:

- Các byte mã máy và dữ liệu.
- Bảng ký hiệu (*symbol table*) mô tả những hàm, biến hoặc thực thể có tên.
- Thông tin tái định vị (*relocation records*) chỉ ra những vị trí cần điều chỉnh.
- Thông tin về kiến trúc, định dạng và thuộc tính liên kết.
- Metadata bổ sung phục vụ debug hoặc công cụ.

Giả sử mô-đun A gọi hàm `parse_record`, còn phần định nghĩa hàm nằm trong mô-đun B. Khi tạo mã cho A, công cụ có thể chưa biết địa chỉ cuối cùng của hàm đó. Nó ghi một tham chiếu và metadata để bộ liên kết có thể tìm định nghĩa phù hợp sau này.

```text
Mô-đun A                         Mô-đun B
+----------------------+         +----------------------+
| hàm process()        |         | hàm parse_record()   |
|   gọi parse_record   | ------> |   phần định nghĩa    |
| tham chiếu chưa biết |         | ký hiệu được cung cấp|
+----------------------+         +----------------------+
             \                       /
              \                     /
               v                   v
                  Bộ liên kết
                       |
                       v
          Ảnh đã liên kết với tham chiếu
          được giải quyết theo quy tắc
```

Ví dụ trên chỉ minh họa quan hệ giữa hai mô-đun. Trong thực tế, một ký hiệu có thể được cung cấp bởi nhiều thư viện; bộ liên kết phải áp dụng quy tắc phạm vi, ưu tiên, phiên bản và khả năng tương thích.

### 2.2. Ký hiệu và giải quyết ký hiệu

**Ký hiệu** (*symbol*) là tên hoặc định danh đại diện cho một thực thể như hàm, biến, dữ liệu hoặc một vị trí trong ảnh. Ký hiệu có thể có những thuộc tính như:

- Tên hoặc định danh.
- Loại thực thể, chẳng hạn hàm hay đối tượng dữ liệu.
- Phạm vi liên kết: cục bộ, công khai hoặc theo quy ước riêng.
- Mô-đun định nghĩa hoặc mô-đun tham chiếu.
- Giá trị/vị trí tương đối và kích thước nếu có.
- Thông tin phiên bản hoặc thuộc tính nền tảng khi định dạng hỗ trợ.

Khi giải quyết một tham chiếu, bộ liên kết tìm định nghĩa phù hợp theo quy tắc của hệ thống. Nếu không có định nghĩa hợp lệ, liên kết có thể thất bại. Nếu có nhiều định nghĩa không tương thích hoặc xung đột, kết quả phụ thuộc quy tắc của công cụ và định dạng.

**Tên hàm trong mã nguồn không phải địa chỉ CPU trực tiếp sử dụng.** Trong giai đoạn liên kết, tên có thể được ánh xạ thành địa chỉ hoặc một cơ chế tham chiếu khác. Khi thực thi, CPU làm việc với chỉ thị và trạng thái địa chỉ, không tra cứu tên hàm như một người đọc mã nguồn.

### 2.3. Tái định vị

**Tái định vị** (*relocation*) là quá trình điều chỉnh những tham chiếu địa chỉ khi vị trí cuối cùng của mã hoặc dữ liệu đã được xác định.

Ví dụ, một chỉ thị trong mô-đun A cần gọi hàm ở mô-đun B. Nếu địa chỉ của B chỉ được biết sau khi các mô-đun được sắp xếp, bộ liên kết sẽ cập nhật phần tham chiếu phù hợp. Với liên kết động, một số điều chỉnh có thể được để lại cho bộ liên kết động lúc nạp hoặc khi chạy.

Mô hình số học minh họa:

```text
Địa chỉ cơ sở của mô-đun đích: 0x500000
Độ lệch của hàm đích:          0x001240
Địa chỉ đích giả định:         0x501240
```

Các giá trị trên chỉ minh họa phép tính. Công thức thực tế phụ thuộc loại relocation, ISA, định dạng, kiểu tham chiếu (tuyệt đối hay tương đối) và quy tắc địa chỉ. Không phải mọi bản ghi tái định vị đều chỉ đơn giản là cộng địa chỉ cơ sở.

### 2.4. Tạo ảnh thực thi

Sau khi kết hợp đầu vào và giải quyết những tham chiếu có thể giải quyết, bộ liên kết có thể tạo:

- Tệp thực thi có điểm vào và metadata nạp.
- Thư viện tĩnh để được kết hợp vào một ảnh khác.
- Thư viện dùng chung với bảng ký hiệu và thông tin liên kết động.
- Ảnh có thể tái định vị hoặc ảnh độc lập vị trí theo đặc tính nền tảng.

Bộ liên kết còn có thể loại bỏ mã không được tham chiếu, sắp xếp phần, tối ưu hoặc áp dụng quy tắc xuất/ẩn ký hiệu. Các lựa chọn này ảnh hưởng kích thước, khả năng tương thích và cách thành phần khác sử dụng ảnh.

## 3. Bộ nạp làm gì?

**Bộ nạp** (*loader*) chuẩn bị một tạo tác đã được chấp nhận để nó có thể thực thi trong môi trường đích. Trên hệ điều hành, việc này có thể bao gồm tạo tiến trình, thiết lập không gian địa chỉ và ánh xạ các vùng cần thiết. Trong hệ thống nhúng, firmware có thể sao chép hoặc ánh xạ ảnh vào vị trí bộ nhớ đã định. Trong máy ảo, loader có thể phân tích mô-đun và chuẩn bị cấu trúc dữ liệu mà máy ảo cần.

### 3.1. Các nhiệm vụ điển hình

Tùy nền tảng, bộ nạp có thể:

1. Nhận tạo tác và xác định định dạng/phiên bản.
2. Kiểm tra kiến trúc, quyền, chính sách và các giới hạn cấu trúc.
3. Xác định vùng mã, dữ liệu, vùng chưa khởi tạo và thuộc tính của chúng.
4. Cấp phát hoặc ánh xạ các vùng vào không gian địa chỉ thích hợp.
5. Thiết lập quyền đọc/ghi/thực thi cho từng vùng.
6. Chuẩn bị stack, tham số, biến môi trường và trạng thái ban đầu theo ABI hoặc quy ước host.
7. Chuyển thông tin tới bộ liên kết động nếu có phụ thuộc dùng chung.
8. Thiết lập điểm vào hoặc gọi cơ chế khởi tạo tiếp theo.

Không phải loader nào cũng làm tất cả những việc này. Trong hệ thống có kernel, một phần công việc có thể nằm trong kernel, một phần nằm trong dynamic linker ở không gian người dùng. Trong môi trường bare-metal, bootloader và mã khởi động có thể thực hiện nhiều nhiệm vụ cùng nhau.

### 3.2. Ánh xạ bộ nhớ

Một tệp thực thi thường không được đưa vào bộ nhớ như một dãy byte không phân biệt. Các vùng có thể có vai trò và quyền khác nhau:

| Vùng | Nội dung điển hình | Quyền thường cần |
| --- | --- | --- |
| Mã (*text/code*) | Chỉ thị máy. | Đọc và thực thi; thường không cần ghi khi chạy. |
| Dữ liệu khởi tạo | Biến toàn cục hoặc dữ liệu có giá trị ban đầu. | Đọc/ghi tùy thuộc nội dung. |
| Dữ liệu chưa khởi tạo | Vùng cần được cấp phát và khởi tạo theo quy ước. | Thường đọc/ghi. |
| Stack | Tham số, biến cục bộ, trạng thái gọi hàm của luồng. | Đọc/ghi; quyền thực thi phụ thuộc chính sách. |
| Heap | Vùng cấp phát động khi chương trình chạy. | Đọc/ghi; quyền thực thi thường bị hạn chế. |
| Vùng thư viện | Mã và dữ liệu của thành phần dùng chung. | Theo thuộc tính từng vùng. |

Các vùng này là mô hình khái niệm. Một nền tảng có thể bố trí khác, chia nhiều đoạn hoặc dùng ánh xạ theo nhu cầu (*demand paging*). Việc ánh xạ một vùng không có nghĩa tất cả trang dữ liệu đã được đọc từ lưu trữ vào RAM vật lý ngay lập tức.

### 3.3. Địa chỉ tệp, địa chỉ ảo và địa chỉ vật lý

Bộ nạp phải diễn giải địa chỉ theo quy tắc của định dạng:

- **File offset:** vị trí byte trong tệp.
- **RVA hoặc độ lệch tương đối:** vị trí tương đối với cơ sở ảnh hoặc một vùng theo định dạng.
- **Virtual address:** địa chỉ trong không gian địa chỉ của tiến trình/ngữ cảnh.
- **Physical address:** vị trí trong bộ nhớ vật lý, thường được quản lý qua cơ chế dịch địa chỉ.

Các loại địa chỉ này không thể thay thế cho nhau. Bảng mô tả ánh xạ cho biết byte nào trong tệp sẽ được đặt ở vùng địa chỉ nào. Khi ảnh được nạp tại cơ sở khác, relocation hoặc mã độc lập vị trí có thể cần thiết.

### 3.4. Quyền truy cập và kiểm tra tạo tác

Bộ nạp không nên tin mọi trường metadata một cách mù quáng. Nó cần kiểm tra các kích thước, offset, vùng tham chiếu, căn chỉnh và quyền sao cho không vượt phạm vi hoặc tạo ánh xạ không hợp lệ. Các chính sách như NX/DEP hoặc W^X giúp phân tách dữ liệu với mã thực thi khi nền tảng hỗ trợ.

Một tệp có dấu nhận dạng đúng chưa đủ để chứng minh cấu trúc hợp lệ hoặc đáng tin cậy. Xác minh chữ ký, nguồn gốc và chính sách thực thi là trách nhiệm của hệ thống tin cậy khi có triển khai; chỉ có một trường metadata về chữ ký không đồng nghĩa chữ ký đã được kiểm chứng.

## 4. Bộ liên kết động và thư viện dùng chung

Khi chương trình sử dụng thư viện dùng chung, một phần tham chiếu có thể chưa được giải quyết trong giai đoạn liên kết tĩnh. **Bộ liên kết động** (*dynamic linker*) hoặc thành phần tương đương tiếp tục công việc ở thời điểm nạp hoặc lúc chạy.

### 4.1. Luồng liên kết động

```mermaid
flowchart TD
    A["Bộ nạp chuẩn bị ảnh chính"] --> B["Xác định phụ thuộc dùng chung"]
    B --> C{"Tìm được thành phần phù hợp?"}
    C -->|Không| X["Lỗi nạp / liên kết"]
    C -->|Có| D["Nạp hoặc ánh xạ thư viện"]
    D --> E["Giải quyết ký hiệu và phiên bản"]
    E --> F["Áp dụng relocation cần thiết"]
    F --> G["Khởi tạo mô-đun theo quy tắc"]
    G --> H["Chuyển tới mã khởi động ứng dụng"]
    X --> Z["Không hoàn tất khởi chạy"]
```

Thứ tự chính xác phụ thuộc nền tảng. Có hệ thống khởi chạy một dynamic linker như một ảnh thực thi riêng để nó chuẩn bị các thư viện trước khi chuyển tới chương trình. Hệ thống khác tích hợp phần việc đó vào loader hoặc host.

### 4.2. Tìm kiếm phụ thuộc

Bộ liên kết động cần tìm thành phần được tham chiếu. Quy tắc tìm kiếm có thể xét:

- Đường dẫn hoặc định danh được ghi trong tạo tác.
- Các thư mục hệ thống hoặc vị trí cài đặt đã cấu hình.
- Danh sách đường dẫn của ứng dụng/host.
- Phiên bản và kiến trúc thư viện.
- Chính sách cô lập, sandbox hoặc môi trường triển khai.
- Các quy tắc tìm kiếm riêng của nền tảng.

Một phụ thuộc có cùng tên nhưng sai kiến trúc, ABI hoặc phiên bản có thể không tương thích. Việc tìm được tệp chưa đồng nghĩa đã nạp thành công.

Đường dẫn tìm kiếm động cũng là một phần của bề mặt an toàn. Nếu kẻ khác có thể đặt một thư viện giả vào vị trí được ưu tiên, ứng dụng có thể nạp nhầm thành phần. Hệ thống triển khai nên quản lý đường dẫn, quyền ghi và nguồn gốc thư viện theo chính sách tin cậy.

### 4.3. Giải quyết ký hiệu và phiên bản

Khi một ảnh tham chiếu tới ký hiệu do thư viện cung cấp, bộ liên kết động tìm định nghĩa theo quy tắc của nền tảng. Một số hệ thống hỗ trợ phiên bản ký hiệu để nhiều phiên bản giao diện cùng tồn tại. Nếu thư viện có tên đúng nhưng không cung cấp ký hiệu/phiên bản cần thiết, liên kết có thể thất bại.

Các dạng tham chiếu có thể gồm:

- Tham chiếu tới hàm được gọi từ mã.
- Tham chiếu tới dữ liệu dùng chung.
- Bảng nhập hoặc bảng nhảy trung gian.
- Tham chiếu tới dữ liệu cục bộ theo luồng (TLS) hoặc cấu trúc đặc thù.

Không nên khẳng định mọi tham chiếu đều được giải quyết theo cùng một cách; ABI và định dạng quy định các chi tiết này.

### 4.4. Liên kết trễ (*lazy binding*)

Một số môi trường có thể trì hoãn việc giải quyết một số tham chiếu hàm cho tới lần đầu chúng được sử dụng. Lần gọi đầu có thể đi qua một cơ chế trung gian để tìm địa chỉ đích rồi lưu kết quả cho những lần sau.

Lợi ích có thể là không phải giải quyết ngay những hàm không bao giờ được gọi. Đổi lại, lỗi thiếu ký hiệu có thể chỉ xuất hiện khi đường mã tương ứng được thực thi, thay vì ngay lúc khởi chạy. Không phải nền tảng nào cũng dùng lazy binding, và nó có thể bị tắt hoặc thay đổi bởi cấu hình bảo mật.

### 4.5. Nạp theo nhu cầu (*on-demand loading*)

Nạp theo nhu cầu là khái niệm rộng hơn liên kết trễ. Ứng dụng có thể chỉ nạp plugin hoặc thư viện khi người dùng kích hoạt một chức năng. Việc nạp đó có thể kéo theo ánh xạ mã, giải quyết ký hiệu, khởi tạo mô-đun và đăng ký callback.

Do đó, cần phân biệt:

- **Lazy binding:** trì hoãn giải quyết một số tham chiếu đã thuộc ảnh/thư viện.
- **Dynamic loading:** nạp thêm mô-đun trong lúc chạy theo yêu cầu.
- **Demand paging:** đưa trang bộ nhớ vào RAM khi được truy cập.

Ba cơ chế có thể cùng tồn tại nhưng giải quyết các vấn đề khác nhau.

## 5. Liên kết tĩnh và liên kết động

Liên kết tĩnh và động là hai lựa chọn về thời điểm và cách phân phối thành phần phụ thuộc. Chúng không đồng nghĩa với việc có hay không có loader.

| Tiêu chí | Liên kết tĩnh | Liên kết động |
| --- | --- | --- |
| Thành phần phụ thuộc | Mã cần thiết thường được đưa vào ảnh ở giai đoạn xây dựng. | Một phần phụ thuộc được tham chiếu để môi trường tìm và nạp riêng. |
| Thời điểm giải quyết | Chủ yếu trong lúc liên kết bản dựng. | Một phần lúc nạp hoặc lúc chạy. |
| Tệp triển khai | Có thể lớn hơn do chứa mã thư viện được kết hợp. | Có thể nhỏ hơn, cần thư viện dùng chung tương thích. |
| Cập nhật thư viện | Thường cần tạo lại ảnh chứa mã liên kết tĩnh. | Có thể cập nhật thư viện dùng chung theo chính sách tương thích và triển khai. |
| Tái sử dụng bộ nhớ | Mỗi ảnh có thể chứa bản sao mã thư viện. | Nhiều tiến trình có thể chia sẻ trang mã thư viện nếu hệ thống hỗ trợ. |
| Rủi ro tương thích | Tạo tác chứa phiên bản mã đã liên kết, nhưng vẫn phụ thuộc nền tảng/ABI. | Cần tìm đúng thư viện, ký hiệu, phiên bản và ABI khi nạp. |
| Lỗi thường gặp | Thiếu định nghĩa ở giai đoạn liên kết, sai kiến trúc hoặc cấu hình. | Thiếu thư viện, sai phiên bản, sai ký hiệu, lỗi relocation hoặc tìm nhầm thành phần. |

**Liên kết tĩnh không loại bỏ việc nạp.** Ảnh thực thi được liên kết tĩnh vẫn cần được đưa vào bộ nhớ, thiết lập stack và trạng thái ban đầu. **Liên kết động cũng không có nghĩa không có bộ liên kết tĩnh:** phần mã của ứng dụng có thể đã được liên kết từ các object file, trong khi một số thư viện được giải quyết khi chạy.

## 6. Chuỗi thời gian: build time, link time, load time và run time

Một cách dễ nhầm là gọi mọi công việc liên quan tới mã là “lúc chạy”. Hãy tách theo thời điểm:

| Giai đoạn | Hoạt động | Thành phần thường tham gia |
| --- | --- | --- |
| **Build/compile time** | Tạo object file hoặc mã trung gian; phát sinh tham chiếu và metadata. | Compiler, assembler, code generator, công cụ đóng gói. |
| **Static link time** | Kết hợp object file, giải quyết ký hiệu đã biết, tạo ảnh và bảng nạp. | Static linker. |
| **Load time** | Kiểm tra ảnh, ánh xạ vùng, thiết lập ngữ cảnh và phụ thuộc cần thiết. | OS loader, firmware, host, dynamic linker. |
| **Startup time** | Chạy mã khởi động và khởi tạo runtime/thành phần. | Startup code, runtime, ứng dụng, thư viện. |
| **Run time** | Xử lý công việc; có thể nạp mô-đun hoặc liên kết thêm khi cần. | Ứng dụng, runtime, host, dynamic loader. |

Ranh giới không phải lúc nào cũng tuyệt đối. JIT có thể tạo mã máy trong lúc chạy; plugin có thể được nạp sau startup; dynamic linker có thể giải quyết một số tham chiếu trễ. Vì vậy, khi nói “link time”, cần nói rõ đó là liên kết tĩnh trước khi triển khai hay liên kết động khi nạp/chạy.

## 7. Chuỗi thực thi từ góc nhìn các bên tham gia

Không có một thành phần duy nhất kiểm soát toàn bộ quá trình. Bảng sau tách trách nhiệm theo công việc.

| Thành phần | Việc thường đảm nhận | Điều nó không tự bảo đảm |
| --- | --- | --- |
| Công cụ biên dịch/tạo mã | Tạo mã và metadata đầu vào phù hợp mục tiêu. | Không bảo đảm thư viện triển khai luôn tồn tại. |
| Bộ liên kết tĩnh | Kết hợp mô-đun, giải quyết tham chiếu tĩnh, tạo ảnh. | Không tự tạo tiến trình hoặc cấp phát không gian địa chỉ lúc chạy. |
| Bộ nạp của OS/host/firmware | Kiểm tra và chuẩn bị ảnh trong môi trường, thiết lập ngữ cảnh. | Không sửa lỗi logic của chương trình hoặc bảo đảm mọi phụ thuộc nghiệp vụ hoạt động. |
| Bộ liên kết động | Nạp thư viện dùng chung, giải quyết tham chiếu động và relocation. | Không bảo đảm giao diện thư viện tương thích về ý nghĩa nghiệp vụ. |
| Runtime hỗ trợ | Thiết lập và cung cấp cơ chế quản lý khi chạy. | Không thay thế trách nhiệm của loader hoặc OS trong mọi nền tảng. |
| Ứng dụng | Khởi tạo và thực hiện logic nghiệp vụ. | Không kiểm soát tuyệt đối quyền, tài nguyên hoặc thời điểm hệ thống cấp CPU. |
| Hệ thống triển khai/điều phối | Cung cấp cấu hình, phiên bản, quyền và môi trường. | Không bảo đảm ứng dụng tuân thủ hợp đồng nếu không kiểm tra/quan sát. |

Một thành phần có thể kiêm nhiều vai trò. Ví dụ, firmware trong hệ thống nhỏ có thể vừa nạp ảnh, vừa giải quyết một số tham chiếu, vừa chuyển điều khiển. Trong hệ điều hành phổ biến, kernel loader và dynamic linker thường tách nhau theo ranh giới quyền và trách nhiệm.

### 7.1. Sơ đồ sequence minh họa

```mermaid
sequenceDiagram
    participant B as Công cụ xây dựng
    participant S as Bộ liên kết tĩnh
    participant O as Hệ điều hành / host
    participant L as Bộ nạp / liên kết động
    participant R as Runtime hỗ trợ
    participant A as Ứng dụng
    B->>S: Object file và thư viện đầu vào
    S->>S: Giải quyết ký hiệu tĩnh, relocation
    S-->>B: Ảnh thực thi / thư viện
    B-->>O: Triển khai tạo tác
    O->>L: Yêu cầu nạp ảnh
    L->>L: Kiểm tra, ánh xạ và tìm phụ thuộc
    L->>L: Giải quyết tham chiếu động nếu cần
    L->>R: Chuyển tới mã startup
    R->>A: Khởi tạo và gọi logic ứng dụng
    A-->>O: Trạng thái hoặc kết quả theo giao diện
```

Đây là sơ đồ logic, không nói rằng ứng dụng trực tiếp gửi kết quả tới kernel hoặc mọi hệ thống đều có đúng các tiến trình riêng như vậy. Nó cho thấy công việc được phân chia giữa giai đoạn tạo bản dựng, môi trường nạp và thành phần thực thi.

## 8. Các mô hình thực thi không phải lúc nào cũng dùng linker/loader native

Khái niệm nạp và liên kết rộng hơn một định dạng tệp máy. Tuy nhiên, tên gọi và đối tượng được nạp khác nhau.

### 8.1. Mô-đun máy ảo hoặc bytecode

Một host hoặc máy ảo có thể nạp mô-đun mã trung gian, kiểm tra cấu trúc/kiểu, giải quyết import, cấp phát bộ nhớ hoặc bảng hàm rồi thực thi. Máy ảo có thể thông dịch hoặc biên dịch mô-đun thành mã máy. Bộ nạp trong trường hợp này không nhất thiết ánh xạ một tệp native trực tiếp vào không gian địa chỉ CPU.

### 8.2. Mô phỏng kiến trúc

Một môi trường mô phỏng có thể nạp tệp được tạo cho kiến trúc khác, phân tích chỉ thị và mô phỏng trạng thái CPU khách. Khi đó, CPU vật lý thực thi mã của bộ mô phỏng; bộ mô phỏng diễn giải hoặc dịch mã máy khách. Không được suy ra rằng ảnh khách được thực thi trực tiếp chỉ vì nó có định dạng thực thi.

### 8.3. Firmware và bare-metal

Trong hệ thống không có hệ điều hành đa nhiệm, bootloader có thể đọc ảnh từ thiết bị, kiểm tra và sao chép vào vùng nhớ cố định, thiết lập stack hoặc vector rồi nhảy tới điểm bắt đầu. Một số ảnh được liên kết với địa chỉ cố định nên không cần dynamic linker. Nhưng điều kiện về vị trí, bản đồ bộ nhớ và khởi tạo thiết bị vẫn là một phần hợp đồng nạp.

### 8.4. Container

Container thường cô lập tiến trình dùng chung kernel của máy chủ. Bộ quản lý container xác định lệnh, đối số, biến môi trường và cấu hình; sau đó hệ điều hành xử lý tệp thực thi theo cơ chế loader của nó. Container không tự động thay thế bộ nạp nhị phân và cũng không nhất thiết thông dịch mã máy của ứng dụng.

## 9. Ví dụ xuyên suốt: liên kết và nạp một ứng dụng

Giả sử ứng dụng `reporter` dùng hai thành phần: `formatlib` để xử lý định dạng và thư viện hệ thống để ghi tệp. Mã ứng dụng được chia thành hai object file. Hãy theo dõi các bước:

### 9.1. Giai đoạn tạo và liên kết

1. Công cụ tạo mã cho `reporter_main` và `reporter_format`.
2. Object file của phần chính chứa tham chiếu tới hàm xử lý định dạng.
3. Bộ liên kết tĩnh kết hợp hai object file của ứng dụng, giải quyết tham chiếu nội bộ.
4. Nếu `formatlib` được liên kết động, ảnh cuối giữ thông tin phụ thuộc và tham chiếu cần thiết.
5. Ảnh được đóng gói theo định dạng và ABI của môi trường mục tiêu.

Nếu `reporter_format` không cung cấp hàm được tham chiếu hoặc ký hiệu bị ẩn ngoài phạm vi, lỗi có thể xuất hiện ở giai đoạn liên kết tĩnh. Nếu phụ thuộc động bị thiếu, lỗi có thể chỉ xuất hiện lúc nạp.

### 9.2. Giai đoạn nạp và khởi tạo

1. Người dùng hoặc bộ điều phối yêu cầu chạy `reporter`.
2. Loader kiểm tra định dạng, kiến trúc, quyền và cấu trúc ảnh.
3. Các vùng mã/dữ liệu được ánh xạ; bộ liên kết động tìm `formatlib`.
4. Bộ liên kết động kiểm tra kiến trúc/ABI và giải quyết tham chiếu.
5. Mã khởi động và runtime thiết lập trạng thái ban đầu.
6. Ứng dụng bắt đầu xử lý tệp.

### 9.3. Các biến thể lỗi

| Thay đổi | Giai đoạn lỗi có khả năng | Trách nhiệm cần kiểm tra |
| --- | --- | --- |
| Object file tham chiếu tới hàm không có định nghĩa trong các đầu vào liên kết. | Static link time. | Mô-đun, bảng ký hiệu, phạm vi và cấu hình linker. |
| Ảnh chính đúng nhưng thư viện động không được triển khai. | Load/dynamic link time. | Danh sách phụ thuộc và môi trường tìm kiếm. |
| Thư viện có tên đúng nhưng sai ABI hoặc thiếu ký hiệu phiên bản. | Dynamic link time. | Phiên bản, kiến trúc, ABI và symbol version. |
| Địa chỉ cần tái định vị nhưng ảnh hoặc loader không đáp ứng quy tắc. | Link/load time. | Loại relocation, cơ sở ảnh và metadata. |
| Nạp thành công nhưng không mở được tệp đầu vào. | Runtime, sau khi ứng dụng đã nhận điều khiển. | Quyền truy cập và logic xử lý I/O. |

Bảng giúp phân biệt **lỗi tạo ảnh**, **lỗi nạp** và **lỗi nghiệp vụ**. Thông báo lỗi có thể được phát ra bởi công cụ, loader, dynamic linker hoặc ứng dụng; cần xác định nguồn để chọn bằng chứng thích hợp.

## 10. Chẩn đoán sự cố theo giai đoạn

Khi một chương trình không chạy, đừng bắt đầu bằng giả định “mã nguồn có lỗi”. Hãy xác định giai đoạn sớm nhất mà chuỗi thực thi không thể tiến tiếp.

| Triệu chứng | Nguyên nhân có thể | Bằng chứng nên xem |
| --- | --- | --- |
| Không tạo được tệp thực thi | Lỗi biên dịch hoặc cấu hình công cụ. | Kết quả compiler/code generator. |
| Lỗi undefined/unresolved symbol khi tạo bản dựng | Thiếu định nghĩa hoặc sai cấu hình liên kết. | Danh sách object file/thư viện, bảng ký hiệu, tùy chọn linker. |
| Tệp không được chấp nhận để khởi chạy | Sai định dạng, kiến trúc, quyền hoặc chính sách. | Header/metadata, lỗi từ hệ điều hành hoặc host. |
| Không tìm thấy thư viện dùng chung | Phụ thuộc thiếu hoặc đường dẫn tìm kiếm không phù hợp. | Metadata phụ thuộc và cấu hình môi trường. |
| Tìm thấy thư viện nhưng thiếu ký hiệu | Sai phiên bản hoặc giao diện không tương thích. | Symbol table, symbol version, ABI. |
| Lỗi relocation hoặc địa chỉ không hợp lệ | Tham chiếu không thể điều chỉnh hoặc bố trí ảnh sai. | Bản ghi relocation, địa chỉ cơ sở, thuộc tính ảnh. |
| Lỗi trong mã khởi động | Khởi tạo runtime, TLS, constructor hoặc cấu hình gặp lỗi. | Sự kiện startup và stack trace nếu có. |
| Lỗi sau khi ứng dụng đã hoạt động | Logic nghiệp vụ, dữ liệu, quyền hoặc phụ thuộc lúc chạy. | Log, trace, trạng thái công việc và dữ liệu đầu vào. |

### 10.1. Quy trình chẩn đoán

```mermaid
flowchart TD
    A["Chương trình không chạy như mong đợi"] --> B{"Tạo được ảnh thực thi?"}
    B -->|Không| C["Kiểm tra compiler và static linker"]
    B -->|Có| D{"Loader chấp nhận và ánh xạ được ảnh?"}
    D -->|Không| E["Kiểm tra định dạng, ISA, quyền, metadata"]
    D -->|Có| F{"Phụ thuộc động được giải quyết?"}
    F -->|Không| G["Kiểm tra thư viện, ký hiệu, phiên bản, relocation"]
    F -->|Có| H{"Khởi tạo runtime thành công?"}
    H -->|Không| I["Kiểm tra startup và khởi tạo mô-đun"]
    H -->|Có| J["Kiểm tra hành vi ứng dụng và phụ thuộc khi chạy"]
```

Không phải hệ thống nào cũng cung cấp log ở từng bước. Có thể cần kết hợp thông báo của công cụ, mã lỗi hệ thống, metadata của tạo tác, trace và quan sát tiến trình. Việc thiếu log ứng dụng không chứng minh ứng dụng đã chạy rồi thất bại; nó có thể chưa nhận được quyền điều khiển.

### 10.2. Những câu hỏi cần trả lời trước khi thay đổi

- Lỗi xuất hiện khi tạo bản dựng, khi triển khai, khi khởi chạy hay sau khi xử lý đã bắt đầu?
- Tạo tác là executable, shared library, plugin, mô-đun bytecode hay ảnh firmware?
- Kiến trúc, ABI, định dạng và phiên bản phụ thuộc có phù hợp không?
- Ký hiệu nào chưa giải quyết được? Tham chiếu đó được giải quyết ở giai đoạn nào?
- Loader đã ánh xạ ảnh và thiết lập quyền chưa?
- Dynamic linker có đang tìm đúng thư viện và đúng phiên bản không?
- Có thể tái hiện bằng một ảnh tối thiểu và một môi trường xác định không?

Tránh sửa ngẫu nhiên đường dẫn thư viện hoặc chép một thư viện bất kỳ vào thư mục hệ thống. Phải xác định thành phần nào được yêu cầu, nguồn cung cấp đáng tin cậy và quy tắc tương thích trước khi thay đổi môi trường.

## 11. Các vấn đề an toàn và độ tin cậy

Bộ nạp và bộ liên kết nằm ở ranh giới giữa tạo tác và môi trường thực thi, vì vậy lỗi ở đây có thể ảnh hưởng tới toàn bộ tiến trình.

### 11.1. Kiểm tra metadata không tin cậy

Tệp có thể chứa kích thước, offset, số lượng phần tử và tham chiếu không hợp lệ. Công cụ nạp cần kiểm tra phạm vi, tràn số, căn chỉnh và quan hệ giữa các bảng. Không được truy cập vùng vượt kích thước tệp chỉ vì metadata khai báo như vậy.

### 11.2. Quản lý đường dẫn thư viện

Nếu người không đáng tin có thể ghi vào thư mục được ưu tiên tìm kiếm, chương trình có thể nạp thư viện giả. Môi trường triển khai nên kiểm soát quyền ghi, nguồn gốc và cấu hình tìm kiếm. Đối với ứng dụng nhạy cảm, chính sách nạp thư viện có thể cần hạn chế đường dẫn hoặc xác thực thành phần.

### 11.3. Quyền bộ nhớ

Tách vùng mã và dữ liệu theo quyền phù hợp giúp giảm một số kiểu khai thác lỗi. Vùng mã thường chỉ cần đọc/thực thi; dữ liệu thường cần đọc/ghi nhưng không cần thực thi. Một số runtime có thể tạo mã động; khi đó việc cấp quyền phải tuân thủ cơ chế an toàn của nền tảng.

### 11.4. Phiên bản và tính tái lập

Một ảnh liên kết động có thể chạy khác nhau nếu môi trường tìm được thư viện khác phiên bản. Muốn triển khai có thể lặp lại, cần quản lý phiên bản, nguồn cung cấp, ABI và cấu hình tìm kiếm. Chỉ ghi tên thư viện trong tài liệu thường chưa đủ để xác định chính xác môi trường.

## 12. Bảng quyết định: thành phần nào xử lý việc gì?

| Công việc | Static linker | Loader | Dynamic linker | Runtime/host |
| --- | --- | --- | --- | --- |
| Kết hợp object file | Chính | Không | Không | Có thể điều phối công cụ |
| Giải quyết tham chiếu giữa object file ở build time | Chính | Không | Không | Không |
| Tạo ảnh thực thi và metadata liên kết | Chính | Không | Không | Không |
| Kiểm tra ảnh khi khởi chạy | Không thường xuyên | Chính hoặc phối hợp | Có thể kiểm tra thư viện | Host có thể kiểm tra trước |
| Ánh xạ vùng mã/dữ liệu vào ngữ cảnh | Không | Chính | Có thể yêu cầu/điều phối ánh xạ thư viện | Có thể cung cấp API hoặc quản lý mô-đun |
| Nạp thư viện dùng chung | Không thường xuyên | Có thể phối hợp | Chính trong nhiều hệ thống | Host có thể quản lý plugin |
| Giải quyết ký hiệu động | Không | Không hoặc tích hợp | Chính | Máy ảo/host có quy tắc riêng |
| Thiết lập trạng thái khởi đầu | Không | Chính hoặc phối hợp | Có thể chuẩn bị một phần | Runtime/host hoàn tất phần của mình |
| Cấp phát đối tượng và quản lý tác vụ lúc chạy | Không | Không | Không phải vai trò chính | Runtime/ứng dụng |
| Nạp plugin khi ứng dụng đang chạy | Không | Có thể cung cấp cơ chế | Có thể tham gia | Ứng dụng/host quyết định khi nào |

Bảng mô tả trách nhiệm điển hình; trên một nền tảng cụ thể, nhiều vai trò có thể được tích hợp hoặc phân chia khác nhau. Khi phân tích một hệ thống thật, hãy xác định **thành phần thực hiện hành động** thay vì suy từ bảng này thành kiến trúc bắt buộc.

## 13. Ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu chính xác hơn |
| --- | --- |
| “Bộ liên kết và bộ nạp là cùng một công cụ.” | Chúng có thể tích hợp nhưng công việc khác nhau: liên kết tham chiếu; nạp chuẩn bị ảnh trong môi trường. |
| “Đã liên kết xong thì không cần loader.” | Ảnh đã liên kết vẫn phải được nạp, ánh xạ và thiết lập ngữ cảnh trước khi thực thi. |
| “Loader luôn giải quyết mọi symbol.” | Một số tham chiếu đã được static linker xử lý; dynamic linker chỉ giải quyết phần còn lại theo quy tắc. |
| “Liên kết động nghĩa là mọi thư viện được nạp ngay khi khởi chạy.” | Có thể có lazy binding hoặc dynamic loading theo yêu cầu. |
| “Có thư viện cùng tên là tương thích.” | Cần đúng kiến trúc, ABI, phiên bản, ký hiệu và quy tắc nền tảng. |
| “Relocation luôn là cộng địa chỉ cơ sở.” | Công thức phụ thuộc loại relocation và ISA. |
| “Liên kết tĩnh khiến chương trình độc lập hoàn toàn.” | Vẫn cần môi trường, loader hoặc cơ chế khởi động, quyền và dịch vụ hệ thống. |
| “CPU đọc bảng ký hiệu để tìm hàm.” | Công cụ liên kết/nạp xử lý ký hiệu; CPU thực thi chỉ thị tại địa chỉ đã thiết lập. |
| “Nạp thành công đồng nghĩa ứng dụng sẵn sàng.” | Mã khởi động và khởi tạo runtime/ứng dụng vẫn có thể chưa hoàn tất. |
| “Lỗi thiếu thư viện là lỗi logic trong hàm chính.” | Nó thường xảy ra trước khi logic đó nhận điều khiển. |

## 14. Bài tập tự kiểm tra

### Bài 1. Phân biệt static linker và loader

Một nhóm đã tạo được tệp thực thi nhưng hệ thống báo không thể nạp do sai kiến trúc.

- Bộ liên kết đã hoàn thành phần việc nào?
- Vì sao tạo được tệp không đảm bảo chạy được?
- Thành phần nào cần kiểm tra tương thích kiến trúc?

**Gợi ý:** static linker có thể tạo ảnh dựa trên mục tiêu đã chọn, nhưng loader/môi trường chạy kiểm tra khả năng thực thi trên nền tảng đích. Cần đối chiếu ISA, định dạng và các điều kiện tương thích.

### Bài 2. Thiếu ký hiệu

Ứng dụng khởi chạy nhưng báo thiếu ký hiệu trong một thư viện dùng chung.

- Lỗi có thể xuất hiện ở giai đoạn nào?
- Cần kiểm tra tên, phiên bản và ABI ra sao?
- Nếu tham chiếu dùng lazy binding, thời điểm thấy lỗi có thể thay đổi thế nào?

**Gợi ý:** lỗi thường liên quan dynamic linking. Tùy cơ chế, nó có thể xuất hiện lúc khởi chạy hoặc lần đầu đường mã gọi ký hiệu được thực thi.

### Bài 3. Địa chỉ cần relocation

Một ảnh được tạo để có thể nạp ở nhiều cơ sở địa chỉ. Hãy giải thích vì sao cần relocation hoặc mã độc lập vị trí, và điều gì có thể xảy ra nếu metadata relocation sai.

**Gợi ý:** tham chiếu địa chỉ trong mã/dữ liệu cần phù hợp vị trí thực tế. Metadata sai có thể khiến tham chiếu trỏ nhầm, lỗi khởi chạy hoặc lỗi khi truy cập sau đó.

### Bài 4. Plugin được nạp muộn

Một ứng dụng chạy bình thường cho tới khi người dùng bật tính năng xuất báo cáo; lúc đó plugin được nạp và phát sinh lỗi thiếu thư viện.

- Vì sao lỗi không xuất hiện lúc ứng dụng khởi chạy?
- Ai quyết định thời điểm nạp plugin?
- Nên quan sát những sự kiện nào?

**Gợi ý:** ứng dụng/host có thể chỉ gọi dynamic loading khi tính năng được dùng. Theo dõi yêu cầu nạp, tên plugin, phụ thuộc, kết quả giải quyết ký hiệu và khởi tạo.

### Bài 5. Tách nguồn lỗi

Một ứng dụng đã nạp thành công, nhưng mở tệp dữ liệu bị từ chối quyền.

- Loader và linker có nhất thiết có lỗi không?
- Đây là lỗi ở giai đoạn nào?
- Thành phần nào cần xử lý và thông báo?

**Gợi ý:** nếu ảnh và phụ thuộc đã nạp thành công, lỗi thuộc thao tác lúc chạy. Ứng dụng cần xử lý lỗi I/O theo hợp đồng; hệ điều hành thực thi kiểm tra quyền.

## Ghi nhớ

- **Bộ liên kết** kết hợp các đơn vị mã/dữ liệu và giải quyết tham chiếu; **bộ nạp** chuẩn bị ảnh chương trình trong môi trường thực thi.
- **Bộ liên kết tĩnh** thường làm việc ở giai đoạn xây dựng; **bộ liên kết động** giải quyết phụ thuộc dùng chung lúc nạp hoặc lúc chạy.
- **Ký hiệu** là định danh cho hàm/dữ liệu; **relocation** điều chỉnh tham chiếu theo vị trí thực tế và quy tắc của kiến trúc.
- Loader có thể kiểm tra tạo tác, ánh xạ vùng nhớ, thiết lập quyền, stack, tham số và điểm vào; trách nhiệm cụ thể tùy nền tảng.
- **Liên kết tĩnh không loại bỏ loader**; **liên kết động không có nghĩa mọi tham chiếu đều được giải quyết ngay**.
- Khi chẩn đoán, hãy xác định lỗi thuộc tạo mã, liên kết tĩnh, nạp, liên kết động, khởi tạo hay xử lý lúc chạy.
- Các khái niệm này thuộc **runtime của chương trình và phần mềm nói chung**, không gắn riêng với một ngôn ngữ lập trình.
