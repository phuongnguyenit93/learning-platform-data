# Tiếp nhận tham số dòng lệnh, biến môi trường và thư mục làm việc

Khi một chương trình được khởi chạy, nó nhận được một **ngữ cảnh ban đầu** do bên gọi và môi trường thực thi cung cấp. Ngữ cảnh đó có thể gồm tham số dòng lệnh, biến môi trường, thư mục làm việc hiện tại, luồng đầu vào/đầu ra, quyền truy cập và những tài nguyên khác. Ba thành phần thường ảnh hưởng trực tiếp đến cách ứng dụng hiểu yêu cầu khởi chạy là **command-line arguments**, **environment variables** và **current working directory**.

Ví dụ, cùng một tệp thực thi có thể xử lý các tệp đầu vào khác nhau tùy tham số; chọn máy chủ kết nối theo biến môi trường; và tìm tệp cấu hình theo thư mục làm việc. Vì vậy, hai lần khởi chạy cùng một chương trình có thể tạo ra hành vi khác nhau dù mã chương trình và tệp thực thi không thay đổi.

Bài học thuộc chương **Khởi động** của module **RUNTIME_FUNDAMENTALS**. Runtime trong phạm vi này là runtime của **chương trình và phần mềm nói chung**, không gắn với một ngôn ngữ lập trình riêng. Các ví dụ sử dụng mã giả và mô hình hệ điều hành phổ biến; cách truyền tham số chi tiết có thể khác theo nền tảng và cơ chế khởi chạy.

## 1. Ngữ cảnh khởi chạy là gì?

**Launch context (ngữ cảnh khởi chạy)** là tập thông tin và điều kiện mà bên khởi chạy thiết lập để chương trình bắt đầu hoạt động. Trên hệ điều hành đa dụng, ba kênh phổ biến là:

| Kênh | Nội dung | Câu hỏi mà chương trình có thể trả lời |
| --- | --- | --- |
| **Tham số dòng lệnh** | Danh sách đối số được truyền khi yêu cầu khởi chạy. | Chương trình cần thực hiện tác vụ nào, trên dữ liệu nào, với tùy chọn nào? |
| **Biến môi trường** | Các cặp tên và giá trị được gắn vào môi trường của tiến trình. | Chương trình chạy ở môi trường nào, dùng chế độ/cấu hình nào, tìm dịch vụ hoặc thư viện ở đâu? |
| **Thư mục làm việc hiện tại** | Thư mục mặc định dùng để phân giải các đường dẫn tương đối. | Đường dẫn tương đối được hiểu bắt đầu từ đâu? |

Ba kênh có quan hệ nhưng **không thể thay thế hoàn toàn cho nhau**:

- Tham số dòng lệnh thường thể hiện yêu cầu cụ thể của một lần chạy.
- Biến môi trường thường truyền cấu hình hoặc thông tin theo môi trường triển khai.
- Thư mục làm việc xác định ngữ cảnh phân giải đường dẫn tương đối; bản thân nó không phải một chuỗi cấu hình tùy ý.

Ngoài ra, chương trình còn có thể nhận dữ liệu qua stdin, tệp cấu hình, API của host, tham số do bộ quản lý dịch vụ cấp hoặc giao thức mạng. Không có quy định phổ quát rằng mọi ứng dụng phải dùng đủ ba kênh trên.

## 2. Bên gọi thiết lập ngữ cảnh trước khi chương trình bắt đầu

Một chương trình có thể được khởi chạy từ terminal, trình quản lý dịch vụ, tác vụ theo lịch, giao diện đồ họa, container, công cụ tự động hóa hoặc một chương trình khác. Bên gọi quyết định những thông tin nào được truyền và trong nhiều trường hợp có thể chọn thư mục làm việc.

```mermaid
flowchart TD
    A["Bên gọi / launcher"] --> B["Chọn chương trình và đối số"]
    A --> C["Chuẩn bị môi trường tiến trình"]
    A --> D["Chọn thư mục làm việc"]
    B --> E["Yêu cầu tạo / khởi chạy tiến trình"]
    C --> E
    D --> E
    E --> F["OS / loader / môi trường chủ thiết lập ngữ cảnh"]
    F --> G["Mã khởi tạo và logic ứng dụng bắt đầu"]
    G --> H["Đọc, kiểm tra và sử dụng launch context"]
```

Sơ đồ mô tả trách nhiệm logic. Với một mô-đun chạy trong host, host có thể cung cấp các giá trị tương đương mà không tạo tiến trình riêng. Với firmware bare-metal, tham số và cấu hình ban đầu có thể đến từ vùng nhớ, thiết bị hoặc bootloader.

Điều quan trọng là phân biệt **ai thiết lập giá trị** và **ai diễn giải giá trị**. Bên gọi có thể đặt APP_MODE bằng production, nhưng chính chương trình quyết định APP_MODE có ý nghĩa gì. Hệ điều hành cung cấp cơ chế truyền dữ liệu; nó không tự biết tùy chọn đó làm thay đổi nghiệp vụ ra sao.

## 3. Tham số dòng lệnh (command-line arguments)

### 3.1. Tham số là dữ liệu đầu vào của một lần chạy

Tham số dòng lệnh là các đối số mà bên gọi truyền cho chương trình khi yêu cầu thực thi. Chúng thường được dùng để chỉ định:

- Tác vụ cần thực hiện, ví dụ report, convert, serve.
- Tệp hoặc tài nguyên đầu vào.
- Đường dẫn đầu ra.
- Chế độ hoạt động như verbose, dry-run hoặc help.
- Giá trị tùy chọn như giới hạn số bản ghi, cổng mạng hoặc định dạng.

Một lệnh minh họa:

```text
data-tool report --input "monthly data.csv" --format json --limit 500
```

Ở cấp khái niệm, chương trình có thể nhận danh sách:

```text
[
  "report",
  "--input",
  "monthly data.csv",
  "--format",
  "json",
  "--limit",
  "500"
]
```

Đây là **danh sách đối số sau khi đã được phân tách**, không phải chuỗi nguyên văn mà người dùng gõ vào terminal. Dấu nháy trong lệnh ví dụ có tác dụng nhóm các từ thành một đối số trong những shell hỗ trợ quy tắc đó; dấu nháy thường không được truyền như ký tự của giá trị.

### 3.2. Shell và chương trình là hai lớp khác nhau

Khi nhập lệnh trong terminal, thường có ít nhất hai bước:

1. **Shell hoặc launcher xử lý biểu thức lệnh:** phân tách từ, áp dụng quy tắc quoting/escaping, có thể mở rộng biến, wildcard, chuyển hướng hoặc pipeline.
2. **Chương trình nhận đối số:** cơ chế khởi chạy chuyển các giá trị đối số đến tiến trình hoặc môi trường chủ; chương trình phân tích chúng theo quy ước riêng.

Ví dụ, dấu nháy giúp truyền một đường dẫn có dấu cách thành một đối số:

```text
--output "monthly report.csv"
```

Nếu bỏ dấu nháy trong một shell coi dấu cách là ranh giới từ, chương trình có thể nhận hai đối số ngoài ý muốn (monthly và report.csv) thay vì một đường dẫn. Cú pháp quoting, escape, mở rộng wildcard và biến **khác nhau giữa các shell và nền tảng**. Vì vậy cần xem tài liệu của shell thực tế khi chẩn đoán lỗi nhập lệnh.

Một khác biệt nền tảng đáng lưu ý:

- Trên các hệ kiểu Unix, giao diện tạo tiến trình thường chuyển một mảng chuỗi đối số riêng biệt cho tiến trình.
- Trên Windows, giao diện tạo tiến trình phổ biến truyền một chuỗi command line; cách chuyển chuỗi đó thành danh sách đối số phụ thuộc quy tắc phân tích của runtime hoặc chính ứng dụng.

Do đó, không nên giả định mọi chương trình trên mọi hệ thống nhận cùng một dạng biểu diễn ban đầu. Khi sử dụng API tạo tiến trình, ưu tiên cơ chế truyền **danh sách đối số có cấu trúc** nếu nền tảng cung cấp, thay vì tự nối chuỗi lệnh rồi yêu cầu shell phân tích lại.

### 3.3. Những quy ước đối số thường gặp

Hệ điều hành không bắt buộc một định dạng tùy chọn duy nhất. Ứng dụng thường chọn một quy ước và tài liệu hóa nó.

| Dạng | Ví dụ | Ý nghĩa thường gặp |
| --- | --- | --- |
| Đối số vị trí (positional) | report input.csv | Giá trị được diễn giải theo vị trí hoặc thứ tự. |
| Tùy chọn dạng cờ | --verbose | Bật/tắt một hành vi. |
| Tùy chọn kèm giá trị tách rời | --limit 500 | Tùy chọn tiếp theo nhận một giá trị. |
| Tùy chọn gắn giá trị | --limit=500 | Tên và giá trị nằm trong cùng một đối số. |
| Tùy chọn rút gọn | -v | Bí danh ngắn, nếu ứng dụng định nghĩa. |
| Dấu kết thúc tùy chọn | -- | Trong nhiều quy ước CLI, các đối số sau nó được xem là giá trị vị trí, kể cả khi bắt đầu bằng dấu gạch ngang. |

Các dạng trên là **quy ước phổ biến**, không phải cú pháp được mọi chương trình tự động hiểu. Ví dụ dấu kết thúc tùy chọn chỉ có ý nghĩa nếu bộ phân tích đối số của ứng dụng hỗ trợ nó.

### 3.4. Phân tích và kiểm tra tham số

Chương trình nên phân tích đối số thành một cấu trúc dữ liệu có ý nghĩa, rồi kiểm tra trước khi bắt đầu công việc chính:

```text
function parse_startup_arguments(arguments):
    options = parse_options(arguments)

    if options.help_requested:
        show_usage()
        return HELP_ONLY

    if options.input_path is missing:
        report_error("Thiếu đường dẫn đầu vào")
        return INVALID_ARGUMENTS

    if options.limit is present:
        limit = parse_integer(options.limit)
        if limit is invalid or limit <= 0:
            report_error("Giới hạn phải là số nguyên dương")
            return INVALID_ARGUMENTS

    return VALIDATED_OPTIONS(options)
```

Ví dụ này mô tả các bước ở mức logic, không phụ thuộc thư viện phân tích CLI cụ thể. Một bộ phân tích tốt thường xử lý:

- Tùy chọn bắt buộc bị thiếu.
- Tùy chọn không được hỗ trợ hoặc gõ sai.
- Tùy chọn lặp lại và quy tắc chọn giá trị.
- Giá trị không đúng kiểu, vượt phạm vi hoặc sai định dạng.
- Xung đột giữa các lựa chọn.
- Trợ giúp và thông tin phiên bản.
- Đường dẫn có dấu cách hoặc ký tự đặc biệt.

Lỗi tham số nên được phát hiện sớm, thông báo rõ tùy chọn nào có vấn đề và cách sử dụng đúng. Không nên để chương trình đi sâu vào xử lý rồi mới phát hiện một giá trị cấu hình không hợp lệ có thể kiểm tra ngay từ đầu.

### 3.5. Đối số không phải biến cấu hình toàn cục

Tham số dòng lệnh thường thuộc về một lần gọi cụ thể. Khi một tiến trình tạo tiến trình con, nó có thể xây dựng danh sách đối số mới cho tiến trình con; các đối số của cha không tự động trở thành một bộ cấu hình chung cho mọi tiến trình khác.

Đối số cũng không nhất thiết là bí mật. Chúng có thể xuất hiện trong lịch sử shell, log launcher, thông tin tiến trình hoặc hệ thống giám sát. Vì thế **không nên đưa mật khẩu, token hoặc khóa bí mật vào command line** nếu môi trường có thể quan sát chúng. Hãy dùng cơ chế cấp bí mật phù hợp của nền tảng.

## 4. Biến môi trường (environment variables)

### 4.1. Biến môi trường là các cặp tên và giá trị

Biến môi trường là dữ liệu dạng tên–giá trị được gắn với môi trường của tiến trình. Một số tên minh họa:

```text
APP_MODE=production
APP_LOG_LEVEL=info
APP_CONFIG_PATH=/srv/app/config/settings.json
HTTP_PROXY=http://proxy.example:8080
```

Các ví dụ chỉ minh họa hình thức; ý nghĩa và việc hỗ trợ từng tên phụ thuộc ứng dụng, thư viện, hệ điều hành và môi trường triển khai.

Biến môi trường thường được dùng để:

- Chọn môi trường vận hành như development, test, staging hoặc production.
- Điều chỉnh log, timeout, số worker hoặc giới hạn tài nguyên.
- Chỉ định endpoint, proxy, locale hoặc đường dẫn tìm kiếm.
- Truyền thông tin cấu hình cho chương trình con.
- Kết nối với cơ chế cấu hình và bí mật của nền tảng triển khai.

Phần lớn giao diện môi trường tiến trình thể hiện giá trị dưới dạng chuỗi. Nếu ứng dụng cần số nguyên, boolean, danh sách hoặc thời lượng, nó phải **tự phân tích và xác thực** chuỗi đó.

### 4.2. Biến môi trường được kế thừa khi tạo tiến trình

Trong mô hình phổ biến, tiến trình con nhận một môi trường được bên gọi chuẩn bị, thường bắt đầu từ môi trường của tiến trình cha. Bên gọi có thể bổ sung, ghi đè hoặc loại bỏ biến trước khi khởi chạy.

```mermaid
flowchart TD
    A["Môi trường tiến trình cha"]
    A --> B["Launcher chọn biến cần giữ"]
    B --> C["Bổ sung / ghi đè / loại bỏ biến"]
    D["Đối số và thư mục làm việc"] --> E["Yêu cầu khởi chạy tiến trình con"]
    C --> E
    E --> F["Tiến trình con nhận môi trường tại thời điểm tạo"]
    F --> G["Ứng dụng đọc các biến cần thiết"]
    F --> H["Tiến trình con có thể truyền môi trường riêng cho tiến trình tiếp theo"]
```

Môi trường tiến trình con thường là **bản môi trường được thiết lập tại thời điểm khởi chạy**, không phải một kênh đồng bộ tự động với tiến trình cha. Nếu chương trình con thay đổi một biến trong môi trường riêng của nó, điều đó không tự thay đổi môi trường của cha hoặc các tiến trình ngang hàng đã chạy.

Ví dụ:

1. Một launcher đặt APP_MODE=test.
2. Launcher tạo tiến trình kiểm thử với môi trường đã chuẩn bị.
3. Tiến trình đọc APP_MODE và chọn cấu hình test.
4. Nếu tiến trình tạo một tiến trình con khác, nó có thể truyền tiếp biến này, ghi đè hoặc loại bỏ nó.

Việc kế thừa là hành vi phổ biến của mô hình tiến trình, nhưng bên gọi có thể **cố ý tạo môi trường sạch** hoặc chỉ truyền một tập biến cho phép.

### 4.3. Tên biến, phạm vi và giá trị

Một số khác biệt cần lưu ý:

- Trên nhiều hệ kiểu Unix, tên biến môi trường phân biệt chữ hoa/chữ thường; APP_MODE và app_mode là hai tên khác nhau.
- Trên Windows, tên biến môi trường thường được xử lý không phân biệt chữ hoa/chữ thường theo quy tắc nền tảng.
- Quy ước viết tên in hoa có dấu gạch dưới là phổ biến, nhưng không phải điều kiện bắt buộc của mọi hệ thống.
- Giá trị môi trường thường là chuỗi; chuỗi rỗng, biến không tồn tại và giá trị như false là các trường hợp cần được ứng dụng định nghĩa rõ.
- Có giới hạn về kích thước môi trường và cách biểu diễn tùy nền tảng; không nên truyền khối dữ liệu lớn qua biến môi trường.

Ứng dụng nên xác định rõ khi nào một biến **không tồn tại** khác với khi biến **tồn tại nhưng rỗng**. Ví dụ, không có APP_PORT có thể dùng cổng mặc định; còn APP_PORT rỗng có thể được xem là cấu hình sai hoặc có ý nghĩa riêng nếu tài liệu quy định.

### 4.4. Đọc và xác thực biến môi trường

Mã giả:

```text
function load_environment_settings(environment):
    mode = environment.get("APP_MODE", default="development")
    log_level = environment.get("APP_LOG_LEVEL", default="info")
    timeout_text = environment.get("APP_TIMEOUT_SECONDS", default="30")

    if mode not in supported_modes:
        report_error("APP_MODE không hợp lệ")
        return INVALID_CONFIGURATION

    timeout = parse_positive_number(timeout_text)
    if timeout is invalid:
        report_error("APP_TIMEOUT_SECONDS không hợp lệ")
        return INVALID_CONFIGURATION

    return Settings(mode, log_level, timeout)
```

Không nên coi một biến tồn tại là bằng chứng giá trị hợp lệ. Ví dụ false không phải chuỗi rỗng; nếu chương trình kiểm tra đơn giản “có giá trị hay không” để bật tính năng, nó có thể hiểu sai. Quy tắc chuyển đổi boolean, số, danh sách và thời lượng cần được định nghĩa thống nhất.

### 4.5. Môi trường và bí mật

Biến môi trường đôi khi được dùng để cung cấp token, mật khẩu hoặc khóa truy cập vì tiện tích hợp với hệ thống triển khai. Nhưng môi trường tiến trình không mặc định là kho bí mật an toàn:

- Giá trị có thể bị lộ qua log debug, trang chẩn đoán, crash dump hoặc công cụ kiểm tra tiến trình tùy nền tảng/quyền.
- Tiến trình con có thể kế thừa biến chứa bí mật nếu launcher truyền toàn bộ môi trường.
- Người có quyền quản trị hoặc quyền quan sát tiến trình có thể có khả năng xem một phần dữ liệu môi trường.
- Bí mật có thể tồn tại lâu hơn mong muốn trong tiến trình hoặc bản ghi chẩn đoán.

Vì vậy, chỉ truyền các biến cần thiết, tránh ghi toàn bộ môi trường vào log và dùng secret manager hoặc cơ chế cấp bí mật chuyên dụng khi nền tảng hỗ trợ. Cũng cần xác định ai có quyền tạo tiến trình với môi trường chứa bí mật.

## 5. Thư mục làm việc hiện tại (current working directory)

### 5.1. Thư mục làm việc quyết định gốc của đường dẫn tương đối

**Current working directory (CWD)** là thư mục làm việc hiện tại của tiến trình trong các hệ thống hỗ trợ khái niệm này. Khi chương trình sử dụng một đường dẫn tương đối, hệ thống hoặc thư viện thường phân giải đường dẫn đó dựa trên CWD.

Ví dụ:

```text
Current working directory:
  /srv/jobs/daily

Relative path:
  input/orders.csv

Resolved path (khái niệm):
  /srv/jobs/daily/input/orders.csv
```

Đường dẫn tuyệt đối đã chỉ rõ vị trí theo quy tắc của hệ thống tệp; đường dẫn tương đối cần một điểm bắt đầu. CWD là điểm bắt đầu thông dụng cho nhiều API thao tác tệp.

**CWD không mặc định là thư mục chứa tệp thực thi.** Chương trình có thể được khởi chạy từ terminal ở thư mục khác, từ trình quản lý dịch vụ có WorkingDirectory riêng, hoặc từ một launcher đặt CWD theo cấu hình.

### 5.2. CWD thường được kế thừa hoặc do launcher chỉ định

Khi tạo tiến trình con, bên gọi thường có thể chọn thư mục làm việc cho tiến trình mới; nếu không chỉ định, nhiều môi trường dùng thư mục hiện tại của bên gọi làm cơ sở kế thừa. Các launcher và service manager cũng có thể thiết lập CWD riêng.

Ví dụ:

| Cách khởi chạy | CWD có thể là |
| --- | --- |
| Người dùng mở terminal tại /home/user/project rồi chạy chương trình | /home/user/project |
| Tác vụ theo lịch cấu hình thư mục chạy là /srv/worker | /srv/worker |
| Service manager đặt working directory là /opt/service | /opt/service |
| Một chương trình cha tạo tiến trình con và chọn thư mục khác | Thư mục do cha chỉ định |

Đây là ví dụ về cách thiết lập, không phải giá trị mặc định bắt buộc. Cần kiểm tra cấu hình launcher thực tế khi chương trình tìm sai tệp.

### 5.3. CWD khác với vị trí của chương trình

Một ứng dụng có thể cần xác định nhiều gốc đường dẫn:

- **CWD:** nơi phân giải các đường dẫn tương đối do người dùng hoặc cấu hình cung cấp.
- **Thư mục cài đặt hoặc vị trí executable:** nơi đặt binary và một số tài nguyên phân phối cùng nó.
- **Thư mục cấu hình người dùng/hệ thống:** nơi lưu cấu hình theo chính sách nền tảng.
- **Thư mục dữ liệu:** nơi lưu tệp đầu vào, đầu ra hoặc trạng thái nghiệp vụ.
- **Thư mục tạm:** nơi lưu dữ liệu tạm theo quy tắc của hệ thống.

Không nên dùng CWD như một cách suy ra tất cả các vị trí trên. Ví dụ, nếu người dùng chạy /opt/app/bin/tool từ /tmp, CWD có thể là /tmp trong khi executable nằm ở /opt/app/bin.

Nếu chương trình cần tệp đi kèm bản cài đặt, hãy dùng cơ chế xác định vị trí ứng dụng phù hợp nền tảng hoặc cấu hình rõ ràng. Nếu người dùng truyền input.csv, thông thường họ có thể kỳ vọng đường dẫn đó được hiểu từ CWD mà họ đã chọn.

### 5.4. Đổi CWD khi chương trình đang chạy

Một số môi trường cho phép chương trình thay đổi thư mục làm việc hiện tại. Trong tiến trình đa luồng, CWD thường là trạng thái ở phạm vi tiến trình và có thể ảnh hưởng đến các luồng khác khi họ mở đường dẫn tương đối.

Điều này tạo ra rủi ro:

- Một luồng thay đổi CWD trong khi luồng khác đang mở tệp tương đối.
- Một thư viện bên thứ ba giả định CWD ổn định.
- Một tác vụ chạy song song vô tình dùng đường dẫn dựa trên CWD đã bị thay đổi.

Với ứng dụng đa luồng, thường nên **thiết lập CWD trước khi bắt đầu công việc đồng thời và giữ ổn định**, hoặc sử dụng đường dẫn tuyệt đối/handle thư mục và API thao tác tương đối với một thư mục gốc được chỉ định rõ. Cách cụ thể tùy hệ điều hành.

## 6. Ba kênh phối hợp với nhau như thế nào?

Giả sử một công cụ xuất báo cáo cần nhận tệp đầu vào, chọn định dạng và kết nối tới dịch vụ lưu trữ. Bên gọi có thể thiết lập:

```text
Arguments:
  report
  --input
  data/today.csv
  --format
  json

Environment:
  APP_MODE=production
  APP_STORAGE_ENDPOINT=https://storage.example
  APP_LOG_LEVEL=info

Working directory:
  /srv/report-jobs
```

Chương trình có thể diễn giải:

- report chọn tác vụ.
- data/today.csv là đường dẫn tương đối, được phân giải từ /srv/report-jobs.
- json chọn định dạng báo cáo.
- APP_MODE chọn bộ cấu hình môi trường production.
- APP_STORAGE_ENDPOINT chỉ định dịch vụ đích.
- APP_LOG_LEVEL điều chỉnh mức log.

Nếu launcher đổi CWD sang /tmp, cùng đối số data/today.csv có thể trỏ tới một tệp khác hoặc không tồn tại. Nếu launcher bỏ APP_STORAGE_ENDPOINT, ứng dụng có thể dùng mặc định hoặc báo lỗi tùy hợp đồng cấu hình. Nếu thay đối số format, đầu ra có thể đổi dù môi trường và CWD không đổi.

Sơ đồ:

```mermaid
flowchart TB
    A["Command-line arguments"] --> D["Phân tích yêu cầu và tùy chọn"]
    B["Environment variables"] --> E["Nạp cấu hình theo môi trường"]
    C["Current working directory"] --> F["Phân giải đường dẫn tương đối"]
    D --> G["Cấu hình hiệu lực của lần chạy"]
    E --> G
    F --> G
    G --> H["Kiểm tra đầu vào và phụ thuộc"]
    H --> I["Bắt đầu công việc ứng dụng"]
```

Không phải ứng dụng nào cũng gộp ba kênh thành một cấu hình duy nhất. Sơ đồ biểu diễn một cách thiết kế phổ biến: đọc từng nguồn, xác thực và tạo ra **cấu hình hiệu lực** trước khi bắt đầu công việc chính.

## 7. Quy tắc ưu tiên cấu hình phải do ứng dụng định nghĩa

Khi cùng một giá trị xuất hiện ở nhiều nơi, ứng dụng cần quy định nguồn nào được ưu tiên. Một quy ước thường gặp là:

```text
Giá trị mặc định
    < Tệp cấu hình
    < Biến môi trường
    < Tham số dòng lệnh
```

Trong quy ước này, tham số cụ thể của lần chạy ghi đè cấu hình chung; biến môi trường ghi đè giá trị trong tệp cấu hình; giá trị mặc định được dùng khi không có nguồn nào cung cấp.

Đây **không phải thứ tự do hệ điều hành bắt buộc**. Ứng dụng có thể chọn thứ tự khác, hoặc một số giá trị chỉ được phép khai báo qua một kênh. Cần công bố quy tắc để tránh trường hợp người vận hành thay đổi một biến nhưng chương trình vẫn dùng giá trị từ nguồn ưu tiên cao hơn.

Ví dụ mã giả:

```text
function resolve_setting(name, defaults, file_config, environment, cli):
    if cli contains name:
        return cli[name]
    if environment contains mapped_environment_name(name):
        return environment[mapped_environment_name(name)]
    if file_config contains name:
        return file_config[name]
    return defaults[name]
```

Khi ghép cấu hình từ nhiều nguồn, cần phân biệt:

- Không khai báo giá trị.
- Khai báo giá trị rỗng.
- Khai báo giá trị sai định dạng.
- Giá trị hợp lệ nhưng bị nguồn có ưu tiên cao hơn ghi đè.
- Giá trị được đặt có chủ ý để vô hiệu hóa một chức năng.

Không nên âm thầm dùng mặc định khi một biến quan trọng đã được khai báo nhưng sai định dạng; điều đó có thể che giấu lỗi cấu hình production.

## 8. Đường dẫn và thư mục làm việc: các lỗi thường gặp

### 8.1. Chạy từ terminal thành công nhưng chạy qua service manager thất bại

Khi chạy thủ công, terminal có thể đang ở thư mục dự án, nơi tồn tại tệp config/app.json. Khi chạy như dịch vụ, CWD có thể là một thư mục hệ thống khác. Nếu chương trình mở config/app.json bằng đường dẫn tương đối, nó sẽ tìm ở vị trí khác.

Hướng xử lý:

1. Ghi nhận CWD thực tế lúc khởi động.
2. Kiểm tra launcher có đặt working directory không.
3. Xác định tệp cấu hình được mong đợi theo CWD hay theo thư mục cài đặt.
4. Nếu đường dẫn phải ổn định, cấu hình rõ ràng hoặc xây dựng từ một gốc được xác định.

### 8.2. Đường dẫn có dấu cách hoặc ký tự đặc biệt

Một đường dẫn có dấu cách cần được truyền như **một đối số duy nhất**. Cách quoting phụ thuộc shell; nếu tạo tiến trình từ một chương trình khác, nên dùng API truyền đối số có cấu trúc thay vì tự ghép chuỗi shell.

Không nên tự giải mã hoặc cắt chuỗi đường dẫn bằng dấu cách. Giá trị đường dẫn là một đối số dữ liệu, không phải một đoạn văn bản để tách tùy ý.

### 8.3. Đường dẫn tương đối và đường dẫn không tin cậy

Đường dẫn tương đối có thể thoát khỏi thư mục dự kiến bằng thành phần như ../ trong những hệ thống hỗ trợ cú pháp đó. Nếu ứng dụng chỉ được phép đọc/ghi trong một thư mục gốc, kiểm tra chuỗi có bắt đầu bằng tên thư mục gốc hay không là chưa đủ: cần cân nhắc chuẩn hóa đường dẫn, liên kết tượng trưng, mount và các điều kiện race theo nền tảng.

Khi xử lý tệp do người dùng chỉ định, hãy:

- Quy định rõ đường dẫn tương đối dựa trên CWD hay thư mục gốc của ứng dụng.
- Xác thực quyền và phạm vi truy cập ở thao tác thực tế.
- Tránh giả định rằng nối chuỗi thư mục gốc và tên tệp luôn tạo ra đường dẫn an toàn.
- Dùng API tệp phù hợp nền tảng nếu cần ràng buộc truy cập trong một thư mục.

## 9. Thiết kế giao diện khởi chạy rõ ràng

Một chương trình dễ vận hành nên quy định ba kênh theo nguyên tắc:

**Tham số dòng lệnh cho ý định của lần chạy.** Những lựa chọn như tác vụ, tệp đầu vào, định dạng hoặc chế độ dry-run thường phù hợp ở đây. Trợ giúp nên nêu rõ tên, kiểu, giá trị mặc định và ví dụ.

**Biến môi trường cho cấu hình theo môi trường triển khai.** Ví dụ endpoint, mức log, giới hạn worker hoặc chế độ vận hành. Nên có danh sách tên biến được hỗ trợ và quy tắc chuyển kiểu.

**CWD cho ngữ cảnh đường dẫn tương đối.** Tài liệu cần nói rõ đường dẫn đầu vào/đầu ra được hiểu từ CWD, từ thư mục cài đặt hay từ một thư mục gốc được cấu hình.

Ngoài ra, nên xác định:

- Trường hợp giá trị bị thiếu hoặc rỗng.
- Quy tắc ưu tiên khi trùng cấu hình.
- Cách báo lỗi và exit status khi khởi chạy thất bại.
- Giá trị nào được truyền tiếp cho tiến trình con.
- Biến nhạy cảm nào không được ghi log hoặc truyền thừa.
- Cách hành vi thay đổi giữa terminal, service manager, container và môi trường chủ.

## 10. Bảo mật và độ tin cậy của launch context

Ngữ cảnh khởi chạy có thể đến từ người dùng, pipeline triển khai, tác vụ theo lịch hoặc một tiến trình cha. Không nên coi mọi giá trị nhận được đều đáng tin cậy.

### 10.1. Kiểm tra đầu vào trước khi dùng

Đối số và biến môi trường cần được xác thực kiểu, phạm vi và quan hệ giữa các giá trị. Một cổng mạng phải nằm trong miền hợp lệ; một timeout phải dương và có giới hạn; một tên chế độ phải thuộc danh sách được hỗ trợ. CWD và đường dẫn đầu vào cũng cần phù hợp quyền và phạm vi tài nguyên.

### 10.2. Tránh đưa dữ liệu vào shell command theo cách nối chuỗi

Nếu chương trình cần khởi chạy chương trình con, việc nối trực tiếp dữ liệu chưa tin cậy vào chuỗi lệnh shell có thể làm dữ liệu bị diễn giải thành cú pháp điều khiển. Ưu tiên API tạo tiến trình nhận đường dẫn chương trình và danh sách đối số riêng biệt, đồng thời kiểm soát môi trường và CWD được truyền.

### 10.3. Giới hạn môi trường được kế thừa

Không phải mọi biến của tiến trình cha đều cần truyền cho tiến trình con. Môi trường tối thiểu giúp giảm phụ thuộc vô tình và hạn chế lộ bí mật. Khi tạo tiến trình con, hãy quyết định rõ biến nào được kế thừa, biến nào được ghi đè và biến nào phải loại bỏ.

### 10.4. Không log toàn bộ cấu hình một cách máy móc

Log giá trị cấu hình hữu ích để chẩn đoán, nhưng có thể làm lộ token, mật khẩu, thông tin người dùng hoặc dữ liệu nội bộ. Nên log tên nguồn và trạng thái đã nạp; che hoặc loại bỏ giá trị nhạy cảm.

## 11. Ví dụ: khởi chạy cùng chương trình trong ba môi trường

Giả sử có một worker xử lý hàng đợi. Cùng một artifact có thể được khởi chạy theo ba cách:

| Môi trường | Đối số | Biến môi trường | CWD |
| --- | --- | --- | --- |
| Terminal của nhà phát triển | worker --queue local | APP_MODE=development | Thư mục dự án |
| Service manager | worker --queue orders | APP_MODE=production, endpoint do quản trị cấu hình | Thư mục triển khai |
| Container | worker --queue orders | Biến được khai báo trong cấu hình container | Working directory trong image hoặc do runtime container đặt |

Sự khác biệt có thể làm thay đổi:

- Nguồn hàng đợi mà worker kết nối.
- Tệp cấu hình và đường dẫn log được tìm thấy.
- Mức độ log, timeout hoặc số worker.
- Quyền đọc/ghi và những tài nguyên mà tiến trình nhìn thấy.

Nếu chương trình chỉ chạy đúng ở terminal của nhà phát triển, đừng vội kết luận binary khác nhau. Hãy so sánh **đối số thực nhận, tập biến môi trường, CWD, quyền và các tài nguyên nhìn thấy** giữa hai lần khởi chạy.

### 11.1. Bảng ghi nhận để tái hiện sự cố

Khi cần tái hiện một lần chạy, có thể ghi lại thông tin không nhạy cảm:

| Thông tin | Ví dụ ghi nhận |
| --- | --- |
| Phiên bản artifact | worker 2.4.1 |
| Nguồn khởi chạy | Service manager |
| Đối số đã chuẩn hóa | --queue orders, --max-items 200 |
| CWD | /srv/worker |
| Tên biến môi trường liên quan | APP_MODE, APP_LOG_LEVEL, APP_ENDPOINT |
| Giá trị cấu hình hiệu lực | mode=production, log_level=info |
| Trạng thái xác thực | Hợp lệ / thiếu / sai định dạng |
| Thời điểm và kết quả khởi động | Ready sau một khoảng thời gian; hoặc lỗi ở bước cụ thể |

Không đưa giá trị bí mật vào bản ghi. Nếu cần đối chiếu một bí mật, chỉ ghi mã định danh phiên bản hoặc nguồn cấp bí mật theo cách an toàn của hệ thống.

## 12. Quy trình chẩn đoán khi chương trình khởi chạy sai

Khi một chương trình không nhận đúng cấu hình hoặc không tìm thấy dữ liệu, kiểm tra theo thứ tự:

1. **Xác nhận artifact và lệnh được khởi chạy.** Đúng chương trình, phiên bản, tham số và launcher chưa?
2. **Xác nhận đối số sau phân tách.** Chương trình thực sự nhận bao nhiêu đối số, giá trị từng đối số là gì? Có vấn đề quoting hoặc shell expansion không?
3. **Xác nhận môi trường tiến trình.** Những biến cần thiết có tồn tại, đúng tên, đúng giá trị và đúng quy tắc chữ hoa/chữ thường không?
4. **Xác nhận CWD.** Thư mục làm việc thực tế là gì? Đường dẫn tương đối được phân giải ra đâu?
5. **Xác nhận quy tắc ưu tiên.** Giá trị có bị ghi đè bởi CLI, environment, tệp cấu hình hoặc mặc định không?
6. **Xác nhận quyền và phụ thuộc.** Tiến trình có quyền đọc/ghi và truy cập tài nguyên cần thiết không?
7. **Xác nhận trạng thái sau khởi tạo.** Chương trình có báo ready không? Lỗi xảy ra trước hay sau khi bắt đầu xử lý?

| Triệu chứng | Khả năng cần kiểm tra |
| --- | --- |
| Tùy chọn bị xem là thiếu dù đã gõ | Shell quoting, cách phân tách đối số, launcher truyền thiếu giá trị. |
| Đường dẫn có dấu cách bị tách đôi | Cách quoting/escaping hoặc API tạo tiến trình. |
| Chạy tay được nhưng chạy dịch vụ không được | CWD, environment, quyền, user chạy tiến trình, cấu hình launcher. |
| Ứng dụng dùng sai endpoint | Biến môi trường thiếu/sai tên, giá trị bị nguồn ưu tiên khác ghi đè. |
| Tệp cấu hình không tìm thấy | CWD khác dự kiến, nhầm CWD với thư mục executable/config. |
| Tiến trình con thiếu cấu hình | Launcher tạo môi trường sạch hoặc không truyền biến cần thiết. |
| Lỗi chỉ xuất hiện trên một hệ điều hành | Khác biệt quy tắc shell, cách phân tích command line, tên biến, đường dẫn hoặc quyền. |

Trong log chẩn đoán, nên ghi **giá trị đã chuẩn hóa và đã che dữ liệu nhạy cảm**, thay vì dump nguyên môi trường tiến trình hoặc toàn bộ command line nếu chúng có thể chứa bí mật.

## 13. Những ngộ nhận thường gặp

**“Tham số dòng lệnh là một chuỗi duy nhất mà chương trình luôn nhận nguyên vẹn.”** Không. Cách truyền và phân tách khác theo hệ điều hành, runtime, shell và launcher. Ứng dụng thường làm việc với các đối số đã được phân tách.

**“Dấu nháy được truyền nguyên vào giá trị.”** Thông thường shell dùng dấu nháy để nhóm/giữ nguyên một đối số rồi loại bỏ dấu nháy khi truyền; chi tiết phụ thuộc shell và cách khởi chạy.

**“Biến môi trường là cấu hình toàn hệ thống tự đồng bộ.”** Không. Nó thuộc môi trường của tiến trình và thường được chuẩn bị/kế thừa khi tạo tiến trình. Thay đổi ở tiến trình con không tự cập nhật cha.

**“Mọi hệ điều hành đều phân biệt hoa thường ở tên biến môi trường.”** Không. Quy tắc khác nhau theo nền tảng.

**“CWD luôn là thư mục chứa executable.”** Không. CWD thường do terminal, launcher hoặc bên gọi chọn và có thể hoàn toàn khác vị trí tệp thực thi.

**“Đường dẫn tương đối luôn dựa trên thư mục dự án.”** Không. Nó dựa trên quy tắc của API và ngữ cảnh hiện tại; nhiều hệ thống sử dụng CWD.

**“Đổi CWD chỉ ảnh hưởng hàm đang chạy.”** Không. Trên nhiều hệ thống, CWD thuộc phạm vi tiến trình; đổi nó có thể ảnh hưởng các luồng khác sử dụng đường dẫn tương đối.

**“Có thể log toàn bộ launch context để dễ debug.”** Không nên. Đối số và biến môi trường có thể chứa bí mật hoặc thông tin nhạy cảm.

## 14. Câu hỏi tự kiểm tra

**Tình huống 1.** Một chương trình được chạy từ terminal trong /home/user/project, nhưng tệp thực thi nằm ở /opt/tools/bin. Đường dẫn data/input.csv được hiểu từ đâu?

Thông thường, nó được phân giải từ **CWD** /home/user/project, nếu chương trình dùng API tệp thông thường với đường dẫn tương đối. Vị trí executable không tự quyết định gốc của đường dẫn đó.

**Tình huống 2.** Tiến trình cha đặt APP_MODE=test, sau đó tạo tiến trình con. Tiến trình con đổi APP_MODE=production. Môi trường cha có tự đổi theo không?

Không. Tiến trình con thường làm việc với môi trường riêng được chuẩn bị khi khởi chạy. Thay đổi trong con không tự truyền ngược về cha.

**Tình huống 3.** Một chương trình nhận --timeout 30 và biến APP_TIMEOUT=10. Giá trị nào được dùng?

Không thể kết luận nếu chưa biết **quy tắc ưu tiên cấu hình của ứng dụng**. Nếu CLI được ưu tiên hơn environment, giá trị là 30; nếu quy tắc khác, kết quả sẽ khác.

**Tình huống 4.** Chạy trong terminal thành công, chạy bằng service manager lại báo không tìm thấy tệp tương đối. Cần so sánh điều gì?

Trước hết so sánh **CWD thực tế**, sau đó kiểm tra quyền, biến môi trường và cấu hình launcher. Service manager có thể chạy với thư mục làm việc khác terminal.

**Tình huống 5.** Một chương trình tạo tiến trình con bằng cách nối chuỗi lệnh chứa dữ liệu người dùng rồi gọi shell. Rủi ro nào cần xem xét?

Dữ liệu có thể bị diễn giải như cú pháp shell thay vì giá trị đối số. Nên dùng API tạo tiến trình nhận danh sách đối số riêng biệt và kiểm soát environment/CWD.

## Tổng kết

Tham số dòng lệnh, biến môi trường và thư mục làm việc là ba phần quan trọng của **ngữ cảnh khởi chạy**. Tham số truyền ý định của lần chạy; biến môi trường cung cấp dữ liệu cấu hình theo tiến trình; CWD xác định điểm bắt đầu cho đường dẫn tương đối. Bên gọi thường thiết lập chúng trước khi mã ứng dụng bắt đầu, còn chương trình phải phân tích, xác thực và diễn giải theo hợp đồng của chính nó.

Để khởi động đáng tin cậy, cần hiểu **shell/launcher truyền đối số ra sao, môi trường được kế thừa và ghi đè thế nào, đường dẫn tương đối được phân giải từ đâu, nguồn cấu hình nào được ưu tiên và dữ liệu nào cần bảo vệ**. Khi một chương trình chạy khác nhau giữa terminal, service manager, container hoặc máy khác, so sánh ba thành phần này cùng quyền và phụ thuộc thường giúp khoanh vùng nguyên nhân nhanh chóng.
