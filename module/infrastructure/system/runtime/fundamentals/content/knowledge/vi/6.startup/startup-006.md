# Khởi tạo dữ liệu toàn cục, thư viện và thành phần phụ thuộc

## 1. Vì sao chương trình cần một giai đoạn khởi tạo?

Khi một chương trình bắt đầu chạy, việc nạp tệp thực thi và đưa luồng đầu tiên lên CPU **chưa có nghĩa mọi thành phần đã sẵn sàng làm việc**. Dữ liệu toàn cục có thể cần giá trị ban đầu; thư viện cần chuẩn bị trạng thái nội bộ; bộ cấp phát bộ nhớ, bộ ghi log, cấu hình, kết nối và các dịch vụ nền cần được thiết lập. Một thành phần có thể chỉ hoạt động đúng sau khi những thành phần mà nó sử dụng đã được khởi tạo.

Bài học thuộc chương **Khởi động** của mô-đun **RUNTIME_FUNDAMENTALS**, tập trung vào **runtime của chương trình và phần mềm nói chung, độc lập với ngôn ngữ lập trình**. Vì vậy, ta xem khởi tạo như một cơ chế chung của phần mềm: chuẩn bị dữ liệu và dịch vụ, tổ chức quan hệ phụ thuộc, xác định thứ tự sẵn sàng, xử lý lỗi và quản lý vòng đời. Các ngôn ngữ và hệ điều hành có thể cung cấp cú pháp hoặc hook khác nhau, nhưng những vấn đề nền tảng vẫn xuất hiện.

Một chương trình có thể trải qua các mốc:

1. Hệ điều hành tạo tiến trình hoặc môi trường thực thi tương ứng.
2. Loader ánh xạ image và nạp những thư viện cần thiết.
3. Runtime thiết lập những dịch vụ nền tảng.
4. Dữ liệu toàn cục và các thành phần phụ thuộc được khởi tạo.
5. Ứng dụng hoàn tất khởi động và chuyển sang trạng thái sẵn sàng phục vụ công việc.

Đây là **mô hình khái niệm**. Một số bước có thể diễn ra xen kẽ, được thực hiện bởi loader, runtime, thư viện hoặc mã ứng dụng; không có một thứ tự cố định áp dụng cho mọi nền tảng.

| Thuật ngữ | Ý nghĩa trong bài |
|---|---|
| **Khởi tạo (initialization)** | Đưa dữ liệu hoặc thành phần từ trạng thái ban đầu sang trạng thái hợp lệ để sử dụng |
| **Dữ liệu toàn cục (global data)** | Dữ liệu có phạm vi truy cập rộng hoặc thời gian sống gắn với tiến trình/module, không chỉ một lần gọi hàm |
| **Thư viện (library)** | Tập mã và dữ liệu được ứng dụng hoặc thành phần khác tái sử dụng |
| **Phụ thuộc (dependency)** | Thành phần cần có hoặc cần sẵn sàng trước khi một thành phần khác hoạt động đúng |
| **Eager initialization** | Khởi tạo sớm, thường trong quá trình khởi động hoặc nạp thành phần |
| **Lazy initialization** | Chỉ khởi tạo khi thành phần được sử dụng lần đầu hoặc khi điều kiện cụ thể xảy ra |
| **Shutdown/finalization** | Giải phóng hoặc đóng các tài nguyên, thực hiện công việc kết thúc vòng đời |

## 2. Dữ liệu toàn cục được chuẩn bị như thế nào?

### 2.1. Dữ liệu có thời gian sống dài

Trong chương trình, không phải mọi dữ liệu đều được tạo mới mỗi lần gọi hàm. Một số dữ liệu cần tồn tại trong phần lớn hoặc toàn bộ vòng đời tiến trình/module, ví dụ:

- Cấu hình mặc định hoặc cấu hình đã được nạp.
- Bảng tra cứu, hằng số, metadata và danh sách định tuyến.
- Bộ đếm, cache ứng dụng hoặc trạng thái dùng chung.
- Đối tượng quản lý thư viện, registry plugin hoặc bộ ghi log.
- Các cấu trúc runtime như bảng quản lý kiểu, bộ cấp phát hoặc trạng thái garbage collector nếu hệ thống sử dụng.

**Global** thường mô tả phạm vi truy cập hoặc cách khai báo; **static storage duration** mô tả thời gian sống của vùng dữ liệu trong một số mô hình lập trình. Hai thuật ngữ có liên quan nhưng không đồng nhất trong mọi hệ thống. Một dữ liệu có thể được quản lý bởi một module hoặc singleton mà không thật sự là biến toàn cục có thể truy cập ở mọi nơi.

### 2.2. Các dạng giá trị ban đầu

Một cách phân loại khái niệm:

| Dạng dữ liệu | Cách chuẩn bị thường gặp | Ví dụ |
|---|---|---|
| **Hằng số/giá trị đã biết khi build** | Giá trị có thể được ghi sẵn trong image hoặc vùng dữ liệu chỉ đọc | Bảng hằng, chuỗi thông báo mặc định |
| **Dữ liệu cần khởi tạo về 0/giá trị mặc định** | Loader hoặc runtime bảo đảm vùng nhớ có giá trị ban đầu theo quy ước | Bộ đếm bằng 0, cờ trạng thái ban đầu |
| **Dữ liệu cần tính toán khi chạy** | Mã khởi tạo đọc cấu hình, tính giá trị hoặc tạo cấu trúc | Bảng chỉ mục được xây dựng từ dữ liệu, đối tượng quản lý |
| **Dữ liệu phụ thuộc môi trường** | Đọc biến môi trường, file cấu hình, hệ thống hoặc tham số khởi chạy | Đường dẫn dữ liệu, chế độ triển khai, endpoint |
| **Dữ liệu theo từng luồng (thread-local)** | Tạo một bản trạng thái riêng cho mỗi thread theo cơ chế của runtime/OS | Bộ đệm lỗi, trạng thái xử lý riêng của luồng |

Trong executable bản địa, định dạng image có thể phân biệt vùng mã, dữ liệu đã khởi tạo và dữ liệu cần được đặt về 0. Loader hoặc cơ chế khởi động chịu trách nhiệm thiết lập những vùng đó theo định dạng. Tuy nhiên, **không phải mọi dữ liệu toàn cục đều chỉ là byte đã có sẵn trong tệp**: nhiều giá trị cần chạy mã khởi tạo hoặc chờ môi trường cung cấp.

### 2.3. Ví dụ một bộ cấu hình dùng chung

Giả sử ứng dụng xử lý yêu cầu cần một đối tượng cấu hình dùng chung:

~~~text
GlobalConfig:
    service_name = "report-service"
    max_connections = 100
    output_directory = chưa xác định
    endpoints = chưa nạp
~~~

Một phần giá trị có thể biết ngay khi build; phần khác chỉ xác định được khi ứng dụng đọc file cấu hình hoặc environment. Sau khi nạp, chương trình cần xác thực dữ liệu, áp dụng mặc định và tạo cấu trúc tra cứu trước khi những thành phần dùng cấu hình được phép hoạt động.

Điều cần chú ý là **tồn tại vùng nhớ cho một biến không đồng nghĩa biến đã ở trạng thái hợp lệ về mặt nghiệp vụ**. Một con trỏ có thể đã được đặt về null, nhưng đối tượng mà nó cần trỏ tới chưa được tạo; một chuỗi có thể rỗng nhưng ứng dụng chưa biết đó là cấu hình hợp lệ hay lỗi thiếu dữ liệu.

## 3. Thư viện được nạp và được khởi tạo là hai việc khác nhau

### 3.1. Nạp thư viện (loading)

Một chương trình có thể dùng mã nằm trong các thư viện. Với **liên kết tĩnh**, một phần mã thư viện được kết hợp vào tạo tác trong giai đoạn build. Với **liên kết động**, executable tham chiếu đến shared library và loader/dynamic linker cần tìm, ánh xạ hoặc chuẩn bị thư viện theo quy tắc của nền tảng.

Việc nạp thư viện có thể bao gồm:

- Tìm đúng file thư viện và xác định phiên bản hoặc biến thể phù hợp.
- Kiểm tra định dạng, kiến trúc và ABI.
- Ánh xạ vùng mã và dữ liệu vào không gian địa chỉ.
- Xử lý relocation và tham chiếu đến symbol theo cơ chế liên kết.
- Thiết lập các thông tin cần thiết để mã thư viện có thể được gọi.

**Loading không tự động đồng nghĩa toàn bộ trạng thái logic của thư viện đã sẵn sàng**. Một thư viện có thể đã được ánh xạ vào bộ nhớ nhưng còn cần chạy initializer, đọc cấu hình, tạo cache hoặc kết nối với dịch vụ khác.

### 3.2. Khởi tạo thư viện (initialization)

Sau khi mã và dữ liệu của thư viện có thể được truy cập, thư viện có thể cần một hoặc nhiều bước khởi tạo:

- Thiết lập cấu trúc dữ liệu nội bộ.
- Đăng ký kiểu, bộ xử lý, plugin hoặc callback.
- Tạo bộ cấp phát, pool, cache hoặc thread-local state.
- Nạp cấu hình và xác thực phiên bản.
- Khởi tạo các thư viện phụ thuộc.
- Chuẩn bị tài nguyên bên ngoài như file, socket hoặc worker thread.

Một thư viện nhỏ có thể không cần initializer riêng; một thư viện lớn có thể có nhiều giai đoạn hoặc chỉ khởi tạo khi API đầu tiên được gọi. **Không nên giả định mọi thư viện đều có một hàm init duy nhất hoặc tự động khởi tạo theo cùng một cách.**

### 3.3. Liên kết tĩnh, liên kết động và nạp lúc chạy

| Cơ chế | Khi nào mã thư viện được kết hợp/nạp? | Điều cần lưu ý |
|---|---|---|
| **Static linking** | Mã được kết hợp vào tạo tác trong quá trình build/link | Trạng thái dữ liệu của thư viện vẫn cần được thiết lập lúc chạy nếu có initializer |
| **Dynamic linking lúc khởi chạy** | Loader/dynamic linker xử lý các thư viện phụ thuộc trước hoặc trong khi ứng dụng bắt đầu | Có thể lỗi nếu thiếu thư viện hoặc không tương thích ABI |
| **Dynamic loading lúc chạy** | Ứng dụng yêu cầu nạp thư viện/plugin sau khi đã chạy | Phải quản lý thứ tự init, lỗi, symbol và vòng đời khi unload |

Liên kết tĩnh **không loại bỏ khái niệm khởi tạo**; nó chỉ thay đổi cách mã được đưa vào sản phẩm. Ngược lại, một thư viện được nạp động không nhất thiết phải tạo trạng thái ngay lập tức nếu thiết kế dùng lazy initialization.

## 4. Thành phần phụ thuộc và đồ thị khởi tạo

### 4.1. Vì sao phải có thứ tự?

Giả sử một thành phần `ReportService` cần `Config`, `Logger` và `DatabaseClient`. Nếu `ReportService` chạy initializer trước khi `Config` sẵn sàng, nó có thể đọc cấu hình rỗng. Nếu `DatabaseClient` cần `Logger` để ghi lỗi kết nối, logger phải sẵn sàng trước khi database khởi tạo.

Một quan hệ phụ thuộc có hướng:

~~~text
ReportService cần Config
ReportService cần Logger
ReportService cần DatabaseClient
DatabaseClient cần Config
DatabaseClient cần Logger
~~~

Có thể biểu diễn bằng đồ thị:

~~~mermaid
flowchart TD
    C["Config"] --> D["DatabaseClient"]
    L["Logger"] --> D
    C --> R["ReportService"]
    L --> R
    D --> R
~~~

Mũi tên trong sơ đồ có nghĩa **thành phần ở đầu mũi tên cần sẵn sàng trước thành phần ở cuối mũi tên**. Với đồ thị không có chu trình, hệ thống có thể chọn một thứ tự topo hợp lệ: khởi tạo Config và Logger trước, tiếp đến DatabaseClient, rồi ReportService.

### 4.2. Dependency graph và thứ tự topo

**Đồ thị phụ thuộc (dependency graph)** mô tả thành phần nào cần thành phần nào. Nếu đồ thị là DAG (directed acyclic graph), có thể tìm thứ tự topo để đảm bảo mọi dependency đã được chuẩn bị trước khi khởi tạo consumer.

Một thứ tự hợp lệ cho ví dụ trên:

1. Khởi tạo `Config`.
2. Khởi tạo `Logger`.
3. Khởi tạo `DatabaseClient` sau khi hai dependency đã sẵn sàng.
4. Khởi tạo `ReportService` sau khi cả ba dependency đã sẵn sàng.

Thứ tự giữa `Config` và `Logger` có thể đổi nếu chúng không phụ thuộc lẫn nhau. **Một dependency graph có thể có nhiều thứ tự hợp lệ**; không nên dựa vào thứ tự tình cờ của file, module hoặc thứ tự linker nếu hệ thống không cam kết điều đó.

### 4.3. Chu trình phụ thuộc

Nếu `A` cần `B`, `B` cần `C`, nhưng `C` lại cần `A`, đồ thị có chu trình:

~~~mermaid
flowchart LR
    A["A"] --> B["B"]
    B --> C["C"]
    C --> A
~~~

Không có thứ tự khởi tạo tuyến tính nào thỏa mãn đồng thời cả ba quan hệ. Đây thường là dấu hiệu thiết kế cần xem lại. Một số cách xử lý:

- Tách phần dùng chung thành thành phần nhỏ hơn không phụ thuộc ngược.
- Dùng interface hoặc callback để trì hoãn liên kết cụ thể.
- Chia khởi tạo thành nhiều pha: tạo cấu trúc trước, kết nối sau.
- Dùng dependency injection để đưa dependency vào từ bên ngoài.
- Dùng lazy initialization có kiểm soát nếu chu trình chỉ xuất hiện ở thời điểm sử dụng và có thể xử lý an toàn.

**Lazy initialization không tự động chữa mọi chu trình**. Nếu A truy cập B trong lúc B đang khởi tạo rồi B quay lại A, hệ thống có thể gặp trạng thái khởi tạo dở dang, deadlock hoặc vòng gọi vô hạn.

## 5. Thứ tự khởi tạo: eager, lazy và theo nhu cầu

### 5.1. Eager initialization

**Eager initialization** chuẩn bị thành phần sớm trong startup, thường trước khi ứng dụng nhận công việc chính. Ưu điểm là lỗi dependency có thể được phát hiện sớm và trạng thái cần thiết đã sẵn sàng khi consumer bắt đầu dùng.

Đổi lại, startup có thể chậm hơn, bộ nhớ được dùng sớm hơn và một số thành phần có thể được khởi tạo dù không bao giờ được sử dụng. Nếu initializer thực hiện I/O mạng hoặc truy cập hệ thống bên ngoài, quá trình khởi động còn phụ thuộc vào thời gian phản hồi của những dịch vụ đó.

### 5.2. Lazy initialization

**Lazy initialization** chỉ tạo thành phần khi có lần sử dụng đầu tiên hoặc khi một điều kiện xảy ra:

~~~text
get_shared_catalog():
    if catalog chưa được tạo:
        tạo catalog
        nạp dữ liệu
        xác thực dữ liệu
    return catalog
~~~

Đây là **giả mã**, minh họa ý tưởng. Lazy initialization có thể giảm thời gian khởi động và tránh công việc không cần thiết. Nhưng nó chuyển một phần chi phí và khả năng lỗi sang lần sử dụng đầu tiên; nếu nhiều luồng cùng gọi lần đầu, cần bảo vệ quá trình tạo để không có hai bản khởi tạo cạnh tranh hoặc trạng thái dở dang bị quan sát.

### 5.3. So sánh

| Khía cạnh | Eager | Lazy |
|---|---|---|
| Thời điểm | Sớm, thường trong startup | Khi cần hoặc lần sử dụng đầu |
| Startup | Có thể lâu hơn | Có thể nhanh hơn |
| Phát hiện lỗi | Có thể phát hiện sớm khi khởi động | Có thể chỉ xuất hiện khi chức năng được gọi |
| Bộ nhớ/tài nguyên | Có thể cấp phát cả thành phần không dùng đến | Chỉ cấp phát nếu có nhu cầu |
| Đồng thời | Vẫn cần đồng bộ nếu init song song | Đặc biệt cần bảo vệ lần khởi tạo đầu |
| Độ phức tạp | Quản lý thứ tự startup | Quản lý trạng thái chưa tạo/đang tạo/đã tạo/thất bại |

Không có chiến lược tốt nhất cho mọi thành phần. Cấu hình thiết yếu, kiểm tra bảo mật hoặc thành phần bắt buộc để phục vụ thường cần chuẩn bị sớm; cache lớn, plugin tùy chọn hoặc chức năng hiếm khi dùng có thể phù hợp với khởi tạo theo nhu cầu.

## 6. Khởi tạo dữ liệu toàn cục theo nhiều lớp

Một mô hình khái niệm có thể chia việc chuẩn bị dữ liệu thành ba lớp:

1. **Thiết lập vùng lưu trữ:** bảo đảm vùng nhớ tồn tại, được ánh xạ và có giá trị ban đầu theo quy ước.
2. **Khởi tạo cấu trúc nội bộ:** tạo object, bảng, cache, registry hoặc cấu trúc quản lý.
3. **Nạp trạng thái nghiệp vụ:** đọc cấu hình, dữ liệu bên ngoài, xác thực và chuyển thành trạng thái mà ứng dụng có thể sử dụng.

Ví dụ:

~~~text
GlobalState:
    # Lớp 1: giá trị mặc định
    initialized = false
    config = null
    logger = null
    routes = empty_table

    # Lớp 2: tạo thành phần nền
    logger = create_logger()
    config = load_and_validate_config()

    # Lớp 3: xây dựng trạng thái ứng dụng
    routes = build_routes(config)
    initialized = true
~~~

Giả mã trên mô tả **một thứ tự mong muốn**, không phải cách khai báo hay cú pháp của ngôn ngữ cụ thể. Trong thiết kế thực tế, nên đặt từng bước trong initializer có kết quả rõ ràng và không đánh dấu thành công trước khi mọi bước cần thiết hoàn tất.

### 6.1. Dữ liệu toàn cục không nhất thiết là một bản duy nhất cho mọi luồng

Một số trạng thái cần dùng chung toàn tiến trình; một số khác cần riêng cho từng thread. **Thread-local storage (TLS)** cung cấp vùng trạng thái gắn với từng luồng. Khi một thread mới được tạo, runtime/OS có thể thiết lập vùng TLS và thực hiện initializer liên quan theo quy tắc nền tảng.

Ví dụ:

| Trạng thái | Phạm vi phù hợp |
|---|---|
| Cấu hình bất biến đã xác thực | Có thể dùng chung trong process |
| Bộ đếm tổng hợp cần cập nhật đồng thời | Dùng chung nhưng cần atomic/lock hoặc cơ chế đồng bộ |
| Bộ đệm xử lý riêng cho mỗi thread | Thread-local |
| Cache kết quả có chính sách chia sẻ | Tùy nhu cầu; cần quản lý đồng bộ và vòng đời |

Không nên đặt tất cả dữ liệu vào global chỉ vì nhiều thành phần cần truy cập. Cần chọn phạm vi sống và quyền sở hữu phù hợp, để tránh chia sẻ trạng thái quá rộng và khó kiểm soát.

## 7. An toàn đa luồng trong giai đoạn khởi tạo

### 7.1. Trạng thái khởi tạo dở dang

Một initializer có thể gồm nhiều thao tác: cấp phát bộ nhớ, gán trường, nạp dữ liệu, kiểm tra hợp lệ và đăng ký callback. Nếu một thread khác quan sát đối tượng giữa chừng, nó có thể đọc thấy trạng thái **một phần đã được thiết lập**.

Một mô hình trạng thái rõ ràng:

~~~mermaid
stateDiagram-v2
    [*] --> Uninitialized
    Uninitialized --> Initializing: Bắt đầu init
    Initializing --> Ready: Hoàn tất thành công
    Initializing --> Failed: Có lỗi
    Failed --> Initializing: Thử lại nếu chính sách cho phép
    Ready --> [*]: Dùng trong vòng đời
~~~

Consumer chỉ nên dùng thành phần ở trạng thái **Ready**. Nếu initializer thất bại, hệ thống cần quyết định có thử lại, báo lỗi vĩnh viễn hay chuyển sang chế độ giảm chức năng; không nên trả về một đối tượng nửa hợp lệ mà không có hợp đồng rõ ràng.

### 7.2. Bảo vệ khởi tạo một lần

Nếu nhiều luồng có thể gọi một initializer cùng lúc, cần cơ chế bảo đảm **one-time initialization** hoặc khóa tương đương:

~~~text
get_component():
    lock(initialization_lock)
    if state == UNINITIALIZED:
        state = INITIALIZING
        result = initialize_component()
        if result thành công:
            state = READY
        else:
            state = FAILED
    unlock(initialization_lock)

    if state != READY:
        báo lỗi theo chính sách
    return component
~~~

Đây là giả mã giải thích ý tưởng, **chưa đủ làm một triển khai thread-safe hoàn chỉnh**: cần xử lý thread chờ, công bố trạng thái và dữ liệu theo memory ordering đúng, tránh giữ khóa trong các thao tác I/O dài và xác định rõ hành vi khi lỗi. Nhiều runtime cung cấp primitive chuyên dụng để khởi tạo một lần; nên dùng cơ chế đã được nền tảng hỗ trợ thay vì tự tạo một giao thức thiếu đồng bộ.

### 7.3. Race condition và deadlock

- **Race condition:** hai thread cùng kiểm tra “chưa khởi tạo”, rồi cả hai tạo tài nguyên và ghi trạng thái không nhất quán.
- **Double initialization:** một tài nguyên như worker pool hoặc kết nối bị tạo nhiều lần trong khi thiết kế yêu cầu chỉ một instance.
- **Partially published state:** thread khác thấy cờ “đã khởi tạo” trước khi các trường dữ liệu thực sự được công bố an toàn.
- **Deadlock:** initializer giữ khóa A rồi chờ khóa B, trong khi initializer khác giữ B và chờ A; hoặc một initializer gọi vòng lại chính nó.

Việc đặt một biến boolean `initialized` không tự làm chương trình an toàn đa luồng. Cần đồng bộ cả **quyền tạo**, **trạng thái trung gian**, **cách công bố kết quả** và **hành vi khi thất bại**.

## 8. Thứ tự khởi tạo thư viện và những bẫy phụ thuộc

### 8.1. Dependency injection và quản lý vòng đời

Thay vì để một thành phần tự tìm mọi global hoặc tự tạo dependency, hệ thống có thể dùng **dependency injection (DI)**: một bộ khởi tạo hoặc container chịu trách nhiệm tạo các thành phần theo dependency graph rồi truyền tham chiếu cần thiết vào consumer.

~~~text
ApplicationBootstrap:
    config = create(Config)
    logger = create(Logger, config)
    database = create(DatabaseClient, config, logger)
    report_service = create(ReportService, database, logger)
    start(report_service)
~~~

Ưu điểm là quan hệ phụ thuộc trở nên rõ ràng, dễ kiểm thử và có thể quản lý vòng đời. Tuy nhiên DI container không tự giải quyết mọi vấn đề: cấu hình sai, chu trình dependency, initializer có side effect hoặc tài nguyên không đóng đúng vẫn cần được thiết kế.

### 8.2. Khởi tạo toàn cục ẩn

Một thư viện có thể thực hiện công việc ngay khi được nạp, chẳng hạn đăng ký loại dữ liệu hoặc tạo singleton. Cơ chế này tiện nhưng có thể tạo **side effect khó nhìn thấy**:

- Thứ tự khởi tạo phụ thuộc vào linker, loader, module hoặc quy tắc runtime.
- Việc nạp một thư viện tưởng như chỉ để gọi một hàm có thể kích hoạt I/O hoặc cấp phát tài nguyên.
- Chu trình giữa các initializer có thể khó phát hiện.
- Test có thể phụ thuộc trạng thái toàn cục còn sót lại từ test trước.
- Việc unload hoặc shutdown có thể xảy ra khi một thành phần khác vẫn còn giữ tham chiếu.

Vì vậy, initializer nên **ít side effect, có thứ tự rõ ràng và có cách báo lỗi**. Những công việc nặng hoặc phụ thuộc môi trường bên ngoài thường phù hợp hơn với một bước bootstrap tường minh.

### 8.3. Không dựa vào thứ tự tình cờ

Trong một số hệ thống, thứ tự initializer giữa module hoặc shared library có thể phụ thuộc vào nền tảng, cách liên kết hoặc thứ tự nạp. **Không nên dựa vào thứ tự tình cờ của tên file, thứ tự link hoặc vị trí khai báo** nếu không có bảo đảm chính thức.

Nếu B cần A, hãy thể hiện dependency trong cơ chế quản lý khởi tạo hoặc gọi A trước B theo một bootstrap rõ ràng. Nếu các initializer không phụ thuộc nhau, hệ thống có thể thực hiện song song khi thiết kế và cơ chế runtime cho phép.

## 9. Khởi tạo thất bại: báo lỗi và khôi phục thế nào?

Một bước khởi tạo có thể thất bại do:

- Cấu hình thiếu hoặc không hợp lệ.
- Không tìm thấy thư viện, symbol hoặc phiên bản tương thích.
- Không đủ bộ nhớ, file descriptor, handle hoặc quota.
- Không mở được file, socket, thiết bị hay kết nối dịch vụ.
- Không đủ quyền truy cập hoặc bị chính sách bảo mật từ chối.
- Thành phần phụ thuộc trả lỗi hoặc hết thời gian chờ.
- Phát hiện dữ liệu hỏng hoặc trạng thái không nhất quán.

### 9.1. Khởi tạo nên có kết quả rõ ràng

Thay vì giả định initializer luôn thành công, nên coi nó là thao tác có thể trả về **thành công hoặc lỗi**:

~~~text
result = initialize_database(config)

if result.success:
    database = result.value
else:
    report_startup_error(result.error)
    stop_startup()
~~~

Đây là giả mã. Lỗi có thể được biểu diễn bằng mã trả về, exception, error object, trạng thái của runtime hoặc cơ chế khác. Điều quan trọng là **bên gọi phải biết thành phần đã sẵn sàng hay chưa và vì sao không sẵn sàng**.

### 9.2. Dọn dẹp phần đã tạo

Giả sử startup đã tạo logger, mở file và cấp phát pool, nhưng bước kết nối database thất bại. Nếu dừng ngay mà không giải phóng tài nguyên đã mở, hệ thống có thể để lại handle, thread hoặc vùng nhớ không còn cần thiết.

Một cách tổ chức:

1. Mỗi initializer ghi nhận tài nguyên đã tạo thành công.
2. Nếu bước tiếp theo thất bại, thực hiện cleanup cho những bước đã hoàn tất.
3. Giải phóng theo quan hệ sở hữu và phụ thuộc: consumer dừng trước khi provider mà nó cần bị hủy.
4. Trả lỗi về bootstrap để quyết định thoát, thử lại hoặc chạy ở chế độ hạn chế.

**Không thể luôn rollback mọi side effect**. Ví dụ, một yêu cầu gửi tới dịch vụ bên ngoài có thể đã được xử lý dù startup phía client thất bại. Vì vậy initializer nên tránh side effect không cần thiết, hoặc thiết kế thao tác có thể lặp an toàn và có cơ chế bù trừ khi cần.

## 10. Từ khởi tạo đến sẵn sàng phục vụ

Trong ứng dụng nhỏ, khởi tạo có thể hoàn tất trước khi hàm xử lý chính bắt đầu. Trong dịch vụ lớn, startup thường có nhiều giai đoạn:

~~~mermaid
flowchart TD
    A["Process / runtime bắt đầu"] --> B["Nạp cấu hình nền và logger"]
    B --> C["Khởi tạo thư viện và thành phần nội bộ"]
    C --> D["Kết nối dịch vụ phụ thuộc"]
    D --> E["Nạp cache / dữ liệu / plugin cần thiết"]
    E --> F["Đăng ký handler và mở endpoint"]
    F --> G["Readiness check thành công"]
    G --> H["READY: nhận công việc"]
    D --> X["Lỗi dependency"]
    E --> X
    F --> X
    X --> Y["Retry / degraded mode / shutdown"]
~~~

Đây là ví dụ cho một service, không phải mọi chương trình đều cần database, cache hay endpoint. Một ứng dụng desktop có thể coi là ready sau khi giao diện chính được dựng; một tác vụ dòng lệnh có thể sẵn sàng ngay sau khi đọc tham số và mở được đầu vào.

### 10.1. Liveness và readiness khác nhau

Với dịch vụ dài hạn, hai khái niệm quan sát hữu ích:

- **Liveness:** tiến trình hoặc thành phần còn sống, không bị treo theo tiêu chí kiểm tra.
- **Readiness:** ứng dụng đã chuẩn bị đủ dependency và có thể nhận loại công việc được công bố.

Một service có thể **live nhưng chưa ready**: process đang chạy, nhưng vẫn nạp cấu hình hoặc chờ database. Nếu hệ thống điều phối gửi request quá sớm, người dùng có thể gặp lỗi dù process không bị crash.

Không nên dùng một kiểm tra duy nhất để khẳng định mọi chức năng đều sẵn sàng. Một thành phần tùy chọn có thể chưa được lazy-init; readiness cần được định nghĩa theo **hợp đồng phục vụ thực tế**.

## 11. Shutdown và vòng đời ngược của thành phần

Khởi tạo thành công là một nửa vòng đời. Khi ứng dụng thoát, reload hoặc unload plugin, những thành phần đã tạo có thể cần:

- Ngừng nhận công việc mới.
- Chờ hoặc hủy công việc đang chạy theo chính sách.
- Đóng kết nối, flush log và ghi dữ liệu cần lưu.
- Dừng worker thread và giải phóng tài nguyên.
- Hủy consumer trước provider mà consumer phụ thuộc.
- Giải phóng bộ nhớ và trạng thái module khi không còn tham chiếu hợp lệ.

Nếu B cần A, khi shutdown thường phải **dừng B trước khi hủy A**. Điều này có thể được hiểu như đi ngược quan hệ phụ thuộc: thành phần được khởi tạo sau có thể cần kết thúc trước. Tuy nhiên, thứ tự shutdown thực tế cần xét thread đang chạy, callback, handle và side effect; không nên giả định chỉ đảo ngược danh sách initializer là đủ.

Một số runtime gọi finalizer/destructor tự động; một số hệ thống cần ứng dụng gọi API đóng rõ ràng. Khi tiến trình bị kết thúc đột ngột, bị kill hoặc máy mất điện, không có bảo đảm mọi bước cleanup sẽ được chạy. Vì vậy dữ liệu quan trọng phải có cơ chế lưu bền vững và phục hồi phù hợp, không chỉ dựa vào shutdown hook.

## 12. Ví dụ tổng hợp: bootstrap một ứng dụng xử lý báo cáo

Giả sử một ứng dụng có các thành phần:

- `Config`: đọc và xác thực cấu hình.
- `Logger`: ghi log.
- `Storage`: truy cập nơi lưu dữ liệu.
- `Catalog`: nạp danh mục dùng chung.
- `ReportService`: tạo báo cáo từ dữ liệu.

Đồ thị phụ thuộc:

~~~mermaid
flowchart TD
    C["Config"] --> L["Logger"]
    C --> S["Storage"]
    C --> K["Catalog"]
    L --> S
    S --> K
    L --> R["ReportService"]
    K --> R
    S --> R
~~~

Một bootstrap có thể thực hiện:

| Thứ tự | Thành phần | Việc làm | Điều kiện để tiếp tục |
|---|---|---|---|
| 1 | Config | Đọc, hợp nhất và xác thực cấu hình | Cấu hình hợp lệ |
| 2 | Logger | Thiết lập output, mức log, định dạng | Có thể ghi thông báo startup |
| 3 | Storage | Khởi tạo client và xác minh khả năng truy cập | Storage đáp ứng hợp đồng cần thiết |
| 4 | Catalog | Nạp và kiểm tra danh mục | Dữ liệu hợp lệ, có thể tra cứu |
| 5 | ReportService | Kết hợp dependency và đăng ký xử lý | Các provider đã ready |
| 6 | Application | Mở giao diện/endpoint hoặc bắt đầu nhận tác vụ | Readiness check đạt |

Nếu Storage lỗi ở bước 3, ứng dụng có thể ghi lỗi bằng Logger, đóng tài nguyên đã tạo và dừng startup. Nếu Catalog chỉ được dùng bởi một chức năng hiếm, nhóm thiết kế có thể chọn lazy-init Catalog; khi đó readiness phải xác định rõ chức năng đó có phải điều kiện bắt buộc để phục vụ hay không.

Ví dụ cho thấy **khởi tạo không đơn giản là chạy lần lượt các constructor**. Đó là một quy trình quản lý dependency, trạng thái, lỗi, tài nguyên và thời điểm ứng dụng được phép nhận công việc.

## 13. Quan sát và chẩn đoán vấn đề khởi tạo

| Triệu chứng | Nguyên nhân có thể | Hướng điều tra |
|---|---|---|
| Startup chậm bất thường | Eager-init nhiều thành phần, I/O chậm, dependency timeout | Đo thời gian từng initializer và phân biệt CPU với thời gian chờ |
| Giá trị global rỗng hoặc sai | Chưa chạy initializer, thứ tự không được bảo đảm, cấu hình thiếu | Xác định owner, trạng thái init và nguồn cấu hình |
| Thư viện nạp được nhưng gọi API thất bại | Library chưa init, thiếu dependency nội bộ, phiên bản không tương thích | Kiểm tra log load/init, ABI và trạng thái thư viện |
| Chỉ lỗi khi nhiều thread bắt đầu cùng lúc | Race condition, double init, publication không an toàn | Kiểm tra one-time init, lock/atomic và memory ordering |
| Deadlock lúc startup | Chu trình dependency hoặc initializer gọi vòng lại | Vẽ dependency graph, kiểm tra thứ tự lấy khóa và callback |
| Process live nhưng chưa nhận request | Chưa hoàn tất init hoặc readiness bị công bố quá sớm | Kiểm tra readiness contract và trạng thái dependency |
| Lỗi khi shutdown/unload | Consumer còn chạy, tài nguyên đóng sai thứ tự | Kiểm tra ownership, worker, callback và thứ tự teardown |
| Tài nguyên tăng sau mỗi lần reload | Cleanup thiếu hoặc tham chiếu cũ còn tồn tại | Theo dõi handle, thread, memory và vòng đời module |

Một cách đo hữu ích là ghi **mốc thời gian và trạng thái** cho từng bước bootstrap: bắt đầu, hoàn tất, thời gian chờ, dependency, kết quả và lỗi. Tránh ghi dữ liệu nhạy cảm từ cấu hình vào log; chỉ ghi thông tin cần thiết để chẩn đoán.

## 14. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| “Loader nạp thư viện xong là thư viện đã sẵn sàng.” | Nạp mã/dữ liệu và khởi tạo trạng thái logic là hai bước khác nhau. |
| “Biến global đã có vùng nhớ thì giá trị đã hợp lệ.” | Có thể cần initializer, cấu hình hoặc dữ liệu môi trường mới đạt trạng thái sử dụng được. |
| “Liên kết tĩnh không cần khởi tạo thư viện.” | Mã đã được link vào executable vẫn có thể cần initializer lúc chạy. |
| “Thứ tự initializer luôn theo thứ tự khai báo.” | Thứ tự phụ thuộc nền tảng và cơ chế runtime; dependency phải được thể hiện rõ. |
| “Lazy init tự an toàn trong đa luồng.” | Lần khởi tạo đầu cần cơ chế đồng bộ và công bố trạng thái an toàn. |
| “Chỉ cần một biến `initialized` là đủ.” | Phải xử lý trạng thái đang init, lỗi, thread chờ và publication. |
| “Dependency cycle có thể giải quyết bằng cách đổi thứ tự.” | Chu trình không có thứ tự topo; cần điều chỉnh thiết kế hoặc chia pha. |
| “Khởi tạo thất bại thì process luôn biến mất ngay.” | Process có thể vẫn tồn tại trong lúc báo lỗi hoặc dọn dẹp rồi mới thoát. |
| “Shutdown hook luôn chạy.” | Crash, kill hoặc mất điện có thể bỏ qua cleanup; dữ liệu quan trọng cần cơ chế bền vững. |
| “Mọi global đều dùng chung giữa tất cả thread.” | Thread-local và trạng thái riêng của runtime có thể tách biệt theo từng thread. |

## 15. Cách tư duy về khởi tạo trong runtime

~~~text
            IMAGE ĐƯỢC NẠP
                   |
        Runtime và vùng dữ liệu nền
                   |
       Global data / TLS / thư viện
                   |
       Xác định dependency graph
                   |
      Khởi tạo theo thứ tự hợp lệ
                   |
       Xác thực và công bố trạng thái
                   |
        Ứng dụng đạt trạng thái READY
                   |
           Nhận và xử lý công việc
                   |
       Dừng consumer, giải phóng provider
~~~

Mỗi thành phần cần có **owner**, **điều kiện sẵn sàng**, **dependency**, **cách báo lỗi** và **quy tắc kết thúc vòng đời**. Dữ liệu toàn cục cần giá trị ban đầu đúng; thư viện cần được nạp và khởi tạo đúng; thành phần phụ thuộc cần sẵn sàng theo thứ tự có thể kiểm soát. Với khởi tạo lazy hoặc đa luồng, phải quản lý cả trạng thái trung gian và đồng bộ.

Hiểu những nguyên tắc này giúp giải thích tại sao một process đã chạy vẫn có thể chưa ready, tại sao thư viện có thể nạp thành công nhưng khởi tạo thất bại, và vì sao startup/shutdown cần quản lý dependency như một phần quan trọng của **runtime phần mềm nói chung**, không phụ thuộc vào một ngôn ngữ lập trình cụ thể.
