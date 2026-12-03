# Đường dẫn tuyệt đối, tương đối và thư mục làm việc

## 1. Vì sao chương trình cần hiểu cách phân giải đường dẫn?

Chương trình thường phải mở tệp cấu hình, đọc dữ liệu, ghi log, nạp tài nguyên hoặc tạo thư mục tạm. Để tìm đúng đối tượng trong hệ thống tệp, chương trình dùng **đường dẫn (path)**. Nhưng cùng một chuỗi đường dẫn có thể trỏ tới những vị trí khác nhau tùy hệ điều hành, namespace và thư mục làm việc hiện tại.

Hai loại đường dẫn cơ bản là:

- **Đường dẫn tuyệt đối (absolute path):** xác định vị trí bắt đầu từ gốc của một hệ thống phân cấp hoặc một namespace được chỉ định.
- **Đường dẫn tương đối (relative path):** xác định vị trí dựa trên một thư mục cơ sở, thường là thư mục làm việc hiện tại của tiến trình.

**Thư mục làm việc hiện tại (current working directory — CWD)** là thư mục mà tiến trình dùng làm điểm bắt đầu khi phân giải các đường dẫn tương đối theo cơ chế mặc định. CWD ảnh hưởng đến việc mở tệp, tạo thư mục, nạp cấu hình và nhiều thao tác hệ thống tệp khác.

Bài thuộc chương **Hệ thống tệp** của module **RUNTIME_FUNDAMENTALS — Tìm hiểu runtime độc lập với ngôn ngữ lập trình**. Runtime trong module là runtime của chương trình và phần mềm nói chung, không thuộc riêng một ngôn ngữ lập trình. Các nguyên tắc áp dụng cho ứng dụng, dịch vụ, tiến trình hệ điều hành, runtime, container, firmware và công cụ dòng lệnh; cú pháp đường dẫn cụ thể phụ thuộc nền tảng.

Sau bài này, người học có thể:

- Phân biệt đường dẫn tuyệt đối, tương đối và thư mục làm việc.
- Giải thích cách hệ thống phân giải đường dẫn thành đối tượng hệ thống tệp.
- Hiểu ảnh hưởng của CWD tới tiến trình con và các luồng trong cùng tiến trình.
- Nhận diện khác biệt đường dẫn giữa POSIX và Windows.
- Phân biệt chuẩn hóa cú pháp với phân giải đường dẫn thực tế.
- Hiểu vai trò của dấu chấm, dấu chấm kép, symbolic link và mount point.
- Tránh lỗi bảo mật do path traversal và kiểm tra đường dẫn không an toàn.
- Thiết kế ứng dụng không phụ thuộc vào một CWD tình cờ.

## 2. Đường dẫn mô tả vị trí như thế nào?

Hệ thống tệp thường tổ chức tên tệp và thư mục thành một cây hoặc một cấu trúc phân cấp tương tự. Một đường dẫn mô tả chuỗi thành phần cần đi qua để tới một mục tiêu.

Ví dụ trên hệ thống kiểu POSIX:

~~~text
/srv/app/config/runtime.yml
~~~

Đường dẫn gồm các thành phần:

- Dấu gạch chéo đầu tiên biểu thị gốc.
- srv là thư mục con của gốc.
- app là thư mục con của srv.
- config là thư mục con của app.
- runtime.yml là mục tiêu cuối cùng.

Ví dụ trên Windows:

~~~text
C:\Apps\Example\config\runtime.yml
~~~

Đường dẫn có thể gồm ký hiệu ổ đĩa, dấu phân cách và các thành phần thư mục. Một đường dẫn chỉ là cách định danh để hệ thống phân giải; nó không phải chính tệp, cũng không bảo đảm tệp luôn tồn tại.

### 2.1. Tên đường dẫn và đối tượng tệp

Đường dẫn là tên dùng để tìm một đối tượng tại thời điểm phân giải. Nhiều đường dẫn có thể cùng dẫn tới một đối tượng, ví dụ qua symbolic link hoặc hard link. Ngược lại, cùng một đường dẫn có thể dẫn tới đối tượng khác ở thời điểm khác nếu tệp bị thay thế, đổi tên hoặc mount namespace thay đổi.

Khi chương trình mở tệp thành công, hệ điều hành thường trả về handle hoặc file descriptor đại diện cho đối tượng đang mở. Handle đó có thể tiếp tục tham chiếu đối tượng ngay cả khi tên đường dẫn bị đổi hoặc bị xóa, tùy semantics của hệ thống.

## 3. Đường dẫn tuyệt đối (absolute path)

Đường dẫn tuyệt đối bắt đầu từ gốc của hệ phân cấp hoặc từ một định danh gốc được nền tảng quy định. Nó không cần biết CWD của tiến trình để xác định điểm bắt đầu.

Ví dụ:

| Nền tảng | Ví dụ | Điểm bắt đầu |
| --- | --- | --- |
| POSIX/Linux/macOS | /var/log/service/app.log | Gốc / của namespace hiện tại. |
| Windows | C:\Program Files\App\settings.ini | Gốc của ổ C:. |
| Windows UNC | \\server\share\folder\file.txt | Chia sẻ mạng được định danh bởi server và share. |

Đường dẫn tuyệt đối hữu ích khi:

- Cần truy cập một vị trí cấu hình hệ thống đã biết.
- Một dịch vụ cần dùng thư mục dữ liệu cố định.
- Cần ghi log hoặc lưu dữ liệu vào vùng đã cấu hình rõ.
- Muốn tránh phụ thuộc vào CWD thay đổi theo cách khởi chạy.

Tuy nhiên, absolute path không đồng nghĩa đường dẫn có thể dùng trên mọi máy. Đường dẫn tuyệt đối vẫn phụ thuộc hệ điều hành, ổ đĩa, mount, namespace, quyền truy cập và cấu trúc cài đặt.

### 3.1. Absolute path trong namespace khác nhau

Hai tiến trình có thể dùng cùng chuỗi /data/input.csv nhưng nhìn thấy hai đối tượng khác nhau nếu chạy trong container, chroot, mount namespace hoặc môi trường sandbox khác nhau. Vì vậy, tuyệt đối chỉ có nghĩa là bắt đầu từ root của namespace đang được tiến trình sử dụng.

Trong container, /app/config.yml có thể là đường dẫn tuyệt đối hợp lệ bên trong container nhưng không tương ứng cùng vị trí trên host. Không nên nhầm đường dẫn tuyệt đối trong container với đường dẫn tuyệt đối của máy chủ.

## 4. Đường dẫn tương đối (relative path)

Đường dẫn tương đối không chỉ định root đầy đủ. Hệ thống cần một thư mục cơ sở để phân giải nó. Với thao tác tệp thông thường của tiến trình, thư mục cơ sở mặc định thường là CWD.

Giả sử CWD là:

~~~text
/srv/app
~~~

Đường dẫn tương đối:

~~~text
config/runtime.yml
~~~

sẽ được phân giải thành vị trí tương đương:

~~~text
/srv/app/config/runtime.yml
~~~

Đường dẫn tương đối hữu ích khi:

- Tệp nằm bên trong một thư mục dự án.
- Một tập dữ liệu được bố trí theo cấu trúc thư mục tương đối.
- Công cụ dòng lệnh hoạt động trên thư mục mà người dùng đang chọn.
- Một cấu hình xác định đường dẫn tương đối theo vị trí của chính cấu hình đó.

Điểm quan trọng là phải biết **relative to what** — đường dẫn tương đối so với đâu. Không phải mọi thư viện hoặc định dạng cấu hình đều lấy CWD làm cơ sở; một số lấy thư mục chứa tệp cấu hình, thư mục executable hoặc một base directory do ứng dụng truyền vào.

## 5. CWD: thư mục làm việc hiện tại

CWD là trạng thái của tiến trình, dùng làm cơ sở mặc định cho các đường dẫn tương đối trong nhiều API hệ thống tệp.

~~~mermaid
flowchart TD
    A["Tiến trình bắt đầu"]
    B["CWD được thiết lập"]
    C["Ứng dụng mở config.yml"]
    D["Phân giải đường dẫn tương đối từ CWD"]
    E["Đối tượng tệp được tìm thấy"]
    A --> B --> C --> D --> E
~~~

Ví dụ, cùng một thao tác mở data/input.csv:

- Nếu CWD là /srv/app, hệ thống tìm /srv/app/data/input.csv.
- Nếu CWD là /srv/worker, hệ thống tìm /srv/worker/data/input.csv.

Chuỗi đường dẫn không thay đổi, nhưng mục tiêu có thể khác. Đây là nguyên nhân phổ biến khiến chương trình chạy được khi mở từ terminal ở thư mục dự án nhưng thất bại khi được khởi chạy từ service manager, scheduler hoặc IDE.

### 5.1. CWD không nhất thiết là thư mục chứa executable

Một chương trình được cài ở /opt/tool/bin/tool có thể được khởi chạy khi CWD là /home/user. Nếu chương trình mở config/default.yml bằng đường dẫn tương đối, nó thường tìm từ /home/user chứ không tự động tìm cạnh executable.

Tương tự, thư mục chứa script, thư mục cài đặt ứng dụng và CWD là ba khái niệm riêng. Ứng dụng cần chọn base directory rõ ràng cho từng loại tài nguyên.

## 6. Đường dẫn tương đối được phân giải ra sao?

Ở mức khái niệm, khi API nhận đường dẫn tương đối, hệ thống kết hợp nó với base directory rồi đi qua từng thành phần để tìm mục tiêu.

~~~mermaid
flowchart TD
    A["Nhận path"]
    B{"Absolute hay relative?"}
    C["Bắt đầu từ root/volume"]
    D["Bắt đầu từ base directory hoặc CWD"]
    E["Đi qua từng path component"]
    F["Xét . và .., link, mount, quyền"]
    G{"Mục tiêu hợp lệ?"}
    H["Trả handle / file descriptor"]
    I["Trả lỗi"]
    A --> B
    B -->|"Absolute"| C
    B -->|"Relative"| D
    C --> E
    D --> E
    E --> F --> G
    G -->|"Có"| H
    G -->|"Không"| I
~~~

Chi tiết chính xác phụ thuộc API và hệ điều hành. Hệ thống có thể kiểm tra quyền ở từng thành phần, theo symbolic link, áp dụng mount, xử lý tên đặc biệt hoặc trả lỗi khi một thành phần không tồn tại.

### 6.1. Base directory có thể được truyền tường minh

Một số API cho phép phân giải đường dẫn tương đối từ một directory handle thay vì CWD. Ví dụ, một thao tác kiểu open-at có thể nhận directory descriptor và đường dẫn con. Cách này giúp code xác định rõ base directory, tránh phụ thuộc trạng thái CWD toàn tiến trình.

Đây là kỹ thuật hữu ích cho thư viện và dịch vụ cần làm việc trong một cây thư mục cụ thể, đồng thời có thể hỗ trợ kiểm soát truy cập tốt hơn.

## 7. Thành phần . và ..

Trong nhiều hệ thống tệp, hai thành phần đường dẫn có ý nghĩa đặc biệt:

- . đại diện thư mục hiện tại trong quá trình đi qua đường dẫn.
- .. đại diện thư mục cha.

Ví dụ, nếu CWD là /srv/app/logs:

| Đường dẫn | Vị trí tương đương theo phân giải thông thường |
| --- | --- |
| ./app.log | /srv/app/logs/app.log |
| ../config/app.yml | /srv/app/config/app.yml |
| ../../shared/data.csv | /srv/shared/data.csv |

Một số hệ thống có quy tắc đặc biệt ở root hoặc với symlink. Không nên tự suy diễn rằng mọi chuỗi có dấu chấm kép đều có thể chuẩn hóa an toàn chỉ bằng thao tác chuỗi.

### 7.1. Dấu chấm kép và symbolic link

Giả sử /srv/app/link là symbolic link tới /mnt/storage/project. Đường dẫn /srv/app/link/../config có thể được phân giải theo quy tắc thành phần và symbolic link của hệ điều hành; kết quả thực tế có thể không giống việc xóa chuỗi link/.. theo cách thuần văn bản.

Do đó, lexical normalization và filesystem resolution là hai việc khác nhau. Nếu tính đúng vị trí thực tế hoặc ranh giới bảo mật quan trọng, cần dùng API của hệ thống tệp thay vì chỉ xóa các đoạn ./ và ../ bằng xử lý chuỗi.

## 8. Khác biệt đường dẫn giữa POSIX và Windows

Hai họ nền tảng có quy tắc cú pháp và định danh root khác nhau.

| Thuộc tính | POSIX điển hình | Windows điển hình |
| --- | --- | --- |
| Dấu phân cách | / | \, nhiều API cũng chấp nhận / trong một số ngữ cảnh |
| Root | / | Có thể là root của ổ đĩa hoặc UNC share |
| Ổ đĩa | Thường không nằm trong cú pháp path | Có ký hiệu như C: |
| UNC | Không phải cú pháp POSIX chuẩn | \\server\share\... |
| Chữ hoa/thường | Thường phân biệt trên filesystem phổ biến | Thường không phân biệt trên filesystem mặc định phổ biến, nhưng có ngoại lệ |
| Tên thiết bị | Phụ thuộc filesystem | Có tên thiết bị/reserved name đặc biệt |

Không nên giả định mọi POSIX filesystem đều phân biệt hoa/thường hoặc mọi Windows volume đều không phân biệt. Một số filesystem và cấu hình có thể thay đổi hành vi.

### 8.1. Windows drive-relative path

Windows có một dạng dễ gây nhầm:

~~~text
C:folder\file.txt
~~~

Đây không nhất thiết là đường dẫn tuyệt đối từ C:\. Nó là đường dẫn tương đối theo thư mục hiện tại được ghi nhớ cho ổ C: trong môi trường tiến trình/hệ thống tương thích.

Trong khi đó:

~~~text
C:\folder\file.txt
~~~

là đường dẫn bắt đầu từ root của ổ C:.

Hai dạng khác nhau dù chỉ thiếu một dấu gạch chéo sau dấu hai chấm. Khi cần đường dẫn tuyệt đối, phải bảo đảm có cả root của volume.

### 8.2. Windows root-relative path

Một đường dẫn bắt đầu bằng dấu gạch chéo ngược nhưng không có ký hiệu ổ đĩa, chẳng hạn \folder\file.txt, có thể mang nghĩa bắt đầu từ root của ổ đĩa hiện hành. Nó không tương đương một đường dẫn tuyệt đối đầy đủ vì volume vẫn phụ thuộc ngữ cảnh.

### 8.3. UNC và đường dẫn mạng

Đường dẫn UNC có dạng:

~~~text
\\server\share\folder\file.txt
~~~

Nó định danh một tài nguyên chia sẻ qua mạng. Khả năng truy cập còn phụ thuộc mạng, xác thực, quyền trên share và trạng thái máy chủ. Đường dẫn đúng cú pháp không bảo đảm máy chủ đang hoạt động hoặc người dùng có quyền truy cập.

## 9. Phân biệt path với URI/URL

Path của hệ thống tệp và URI/URL có thể cùng chứa dấu gạch chéo nhưng là các loại định danh khác nhau:

- Filesystem path được hệ điều hành hoặc filesystem API phân giải trong namespace tệp.
- URI/URL định danh tài nguyên theo scheme và cú pháp URI, ví dụ https hoặc file.
- URL mạng có thể cần DNS, giao thức, xác thực và server; không thể tự đưa vào API mở tệp như một path thông thường.

Ví dụ https://example.test/data.csv là URL, không phải đường dẫn tệp cục bộ. Chuỗi file:///var/data/input.csv là URI theo scheme file; cách chuyển URI thành path phụ thuộc nền tảng và API.

Không nên tự nối chuỗi URL và filesystem path như thể hai định dạng có cùng quy tắc escaping, separator hoặc encoding.

## 10. Chuẩn hóa cú pháp và canonicalization

**Lexical normalization** là chuẩn hóa biểu diễn đường dẫn mà không nhất thiết truy cập filesystem. Một số thao tác thường gặp:

- Loại bỏ thành phần . dư thừa.
- Gộp separator lặp nếu quy tắc nền tảng cho phép.
- Rút gọn cặp tên/thư mục theo quy tắc cú pháp trong phạm vi an toàn.
- Chuyển separator sang dạng chuẩn nội bộ của ứng dụng.

Ví dụ một đường dẫn có thể được biểu diễn ngắn hơn:

~~~text
/srv/app/./config//runtime.yml
~~~

thành:

~~~text
/srv/app/config/runtime.yml
~~~

Nhưng việc rút gọn .. có thể không tương đương khi đi qua symbolic link, mount hoặc thành phần đặc biệt. Không nên tự viết bộ canonicalization bảo mật bằng vài phép thay thế chuỗi.

### 10.1. Canonical path thực tế

Canonicalization theo filesystem có thể phân giải symbolic link, xác định tên thực hoặc loại bỏ thành phần dư thừa theo semantics hệ thống. API như realpath hoặc cơ chế tương đương thường yêu cầu mục tiêu tồn tại và có thể thất bại nếu một thành phần không truy cập được.

Canonical path cũng phụ thuộc namespace và trạng thái filesystem tại thời điểm gọi. Nó không phải định danh vĩnh viễn của đối tượng: đường dẫn có thể thay đổi khi tệp bị rename hoặc symlink được thay thế.

### 10.2. Chuẩn hóa không thay thế kiểm soát quyền

Một đường dẫn nhìn có vẻ nằm dưới thư mục gốc sau khi chuẩn hóa chuỗi vẫn có thể đi ra ngoài qua symbolic link. Nếu đường dẫn đến từ người dùng hoặc dữ liệu không tin cậy, cần kiểm soát cách mở đối tượng theo ranh giới thư mục và quyền truy cập thực tế.

## 11. Symbolic link và hard link

**Symbolic link (symlink)** là một mục hệ thống tệp chứa tham chiếu đường dẫn tới mục tiêu khác. Khi phân giải, hệ thống có thể đi theo symlink để tiếp tục tìm mục tiêu.

**Hard link** là một tên bổ sung trỏ tới cùng đối tượng tệp theo mô hình filesystem hỗ trợ. Xóa một tên hard link không nhất thiết xóa dữ liệu nếu vẫn còn tên khác hoặc handle đang mở.

| Thuộc tính | Symbolic link | Hard link |
| --- | --- | --- |
| Nội dung liên kết | Lưu một đường dẫn tới mục tiêu. | Là tên khác cho cùng đối tượng filesystem. |
| Có thể trỏ qua filesystem khác | Thường có thể nếu target path truy cập được. | Thường bị giới hạn trong cùng filesystem/volume. |
| Mục tiêu mất | Symlink có thể trở thành dangling. | Tên hard link vẫn tham chiếu đối tượng nếu còn tồn tại. |
| Khi phân giải | Hệ thống đi theo đường dẫn target theo quy tắc. | Không cần bước đi theo target path riêng. |

Symlink làm cho việc kiểm tra containment phức tạp hơn: một đường dẫn có thể nằm về mặt văn bản trong thư mục cho phép nhưng khi đi theo link lại tới vị trí bên ngoài.

## 12. CWD và vòng đời tiến trình

Khi một tiến trình được tạo, nó thường nhận CWD từ tiến trình cha hoặc từ cấu hình khởi chạy. Tiến trình có thể thay đổi CWD bằng API hệ thống.

~~~mermaid
flowchart TD
    A["Shell / service manager"]
    B["Khởi chạy tiến trình"]
    C["CWD ban đầu được kế thừa hoặc cấu hình"]
    D["Ứng dụng dùng relative path"]
    E["Ứng dụng có thể đổi CWD"]
    F["Các relative path sau đó dùng CWD mới"]
    A --> B --> C --> D
    D --> E --> F
~~~

Ví dụ, shell đang ở /home/user/project rồi khởi chạy chương trình. Nếu không có cấu hình khác, chương trình thường bắt đầu với CWD được kế thừa từ shell. Nếu service manager đặt WorkingDirectory riêng, chương trình có thể bắt đầu tại vị trí khác.

### 12.1. CWD không phải thuộc tính riêng của từng file

CWD thuộc ngữ cảnh tiến trình. Các thao tác tương đối mặc định của tiến trình dựa trên cùng trạng thái CWD. Mở một file không tự thay đổi CWD.

### 12.2. Đổi CWD trong ứng dụng đa luồng

Trên các hệ thống phổ biến, CWD là trạng thái dùng chung ở cấp process. Nếu một thread đổi CWD trong khi thread khác đang mở relative path, kết quả có thể phụ thuộc thời điểm. Đây là nguồn race khó phát hiện.

Với ứng dụng đa luồng, nên đặt CWD một lần khi khởi động nếu cần, sau đó tránh thay đổi. Tốt hơn nữa, thư viện nên nhận base directory tường minh hoặc dùng directory handle để không phụ thuộc CWD toàn tiến trình.

## 13. CWD của tiến trình con

Tiến trình con thường kế thừa CWD của tiến trình cha tại thời điểm tạo, trừ khi API tạo tiến trình cho phép chỉ định working directory khác.

Điều này ảnh hưởng các lệnh con:

~~~text
parent CWD = /srv/app
spawn child:
    command = "worker"
    working_directory = /srv/app/jobs
~~~

Trong ví dụ, tiến trình con bắt đầu ở /srv/app/jobs nếu API và cấu hình khởi chạy áp dụng thư mục đó. Một relative path data/input.csv trong child được phân giải theo CWD của child.

Khi khởi chạy công cụ ngoài, nên chỉ định working directory tường minh nếu chương trình con dựa vào relative path. Không nên dựa vào CWD tình cờ của shell hoặc IDE.

## 14. CWD, thư mục executable và thư mục cấu hình

Ứng dụng thường có nhiều base directory với mục đích khác nhau:

| Base directory | Dùng cho | Đặc điểm |
| --- | --- | --- |
| Current working directory | Tệp do người vận hành chọn hoặc thao tác tương đối theo phiên chạy. | Có thể thay đổi theo cách khởi chạy. |
| Executable/application directory | Tài nguyên đi kèm bản cài đặt. | Có thể khác CWD; quyền ghi có thể bị hạn chế. |
| Configuration directory | Cấu hình theo người dùng hoặc hệ thống. | Vị trí phụ thuộc OS và chính sách cài đặt. |
| Data directory | Dữ liệu cần lưu bền vững. | Cần quyền ghi và backup phù hợp. |
| Temporary directory | Dữ liệu tạm. | Có thể bị dọn tự động; không dùng làm nơi lưu bền vững. |
| User home directory | Dữ liệu hoặc cấu hình riêng người dùng. | Vị trí và cách xác định phụ thuộc OS/account. |

Không nên gom tất cả thành một khái niệm “thư mục ứng dụng”. Tệp cấu hình, dữ liệu người dùng, log và tệp tạm có vòng đời, quyền truy cập và chính sách backup khác nhau.

### 14.1. Dấu ~ và biến môi trường

Trong shell, ký hiệu ~ thường được shell mở rộng thành home directory; biến môi trường như $HOME hoặc %USERPROFILE% cũng có thể được shell hoặc ứng dụng xử lý theo cách riêng. Đây không phải quy tắc chung của filesystem path API.

Nếu ứng dụng truyền chuỗi chứa ~ tới API mở tệp, API có thể coi đó là tên thư mục thực sự có ký tự ~. Tương tự, biến môi trường chỉ được mở rộng nếu shell hoặc ứng dụng chủ động thực hiện.

## 15. Quyền truy cập và lỗi phân giải đường dẫn

Một path đúng cú pháp vẫn có thể không mở được. Những nguyên nhân thường gặp:

- Thành phần thư mục hoặc tệp không tồn tại.
- Tiến trình không có quyền traverse thư mục hoặc đọc/ghi mục tiêu.
- Một thành phần trên đường dẫn không phải thư mục khi cần đi sâu hơn.
- Đường dẫn trỏ tới symbolic link bị hỏng.
- Thiết bị hoặc filesystem chưa được mount.
- Tài nguyên mạng không khả dụng.
- Tên hoặc độ dài đường dẫn vượt giới hạn nền tảng/API.
- File đang bị khóa hoặc chia sẻ theo chế độ không tương thích.

Lỗi cần được phân biệt để xử lý đúng. Ví dụ, không nên tự tạo lại thư mục khi lỗi thực sự là permission denied; cũng không nên retry vô hạn khi mục tiêu không tồn tại do cấu hình sai.

## 16. Path traversal và đường dẫn không tin cậy

**Path traversal** là lỗi bảo mật khi dữ liệu đường dẫn do người dùng hoặc nguồn không tin cậy cung cấp khiến chương trình truy cập ra ngoài thư mục được phép.

Ví dụ, ứng dụng cho phép tải tệp trong /srv/app/uploads nhưng nối trực tiếp tên người dùng cung cấp:

~~~text
base = /srv/app/uploads
user_name = ../../private/secret.txt
target = base + "/" + user_name
~~~

Nếu không kiểm soát, target có thể đi lên các thư mục cha và truy cập vị trí ngoài uploads.

### 16.1. Không chỉ chặn chuỗi ../

Chỉ tìm và xóa chuỗi ../ là không đủ:

- Separator có thể khác nhau giữa nền tảng.
- Có thể có encoding hoặc dạng tên tương đương theo API.
- Symbolic link có thể dẫn ra ngoài.
- Thành phần đường dẫn có thể bị thay đổi giữa lúc kiểm tra và lúc mở.
- Kiểm tra prefix chuỗi có thể nhầm /safe-root-evil là con của /safe-root.

### 16.2. Kiểm soát theo directory handle

Một thiết kế an toàn hơn là mở thư mục gốc được phép, sau đó phân giải các thành phần con tương đối từ directory handle đó bằng API hệ thống hỗ trợ ràng buộc traversal. Trên một số nền tảng có thể dùng các API kiểu open-at với cờ/ngữ nghĩa ngăn đi theo symlink hoặc đi ra ngoài root; nền tảng khác có API tương đương.

Khi cần kiểm tra containment, phải xét đối tượng filesystem thực sau khi giải quyết link và mount theo chính sách, không chỉ so sánh chuỗi. Cần xử lý cả race giữa bước kiểm tra và bước mở.

## 17. TOCTOU: đường dẫn thay đổi giữa kiểm tra và sử dụng

**Time-of-check to time-of-use (TOCTOU)** xảy ra khi chương trình kiểm tra một đường dẫn rồi sau đó mở nó, nhưng trạng thái filesystem thay đổi giữa hai thời điểm.

Ví dụ:

1. Ứng dụng kiểm tra /srv/app/uploads/report.txt là tệp thường.
2. Kẻ tấn công hoặc tiến trình khác thay report.txt bằng symbolic link.
3. Ứng dụng mở đường dẫn sau khi thay đổi.
4. Thao tác có thể đi tới mục tiêu khác với mục tiêu đã kiểm tra.

Không nên xem check-then-open bằng hai thao tác riêng là bảo đảm an toàn. Khi có thể, hãy dùng API mở đối tượng trực tiếp với các ràng buộc cần thiết, rồi kiểm tra metadata trên handle đã mở.

## 18. Đường dẫn và file descriptor/handle

Sau khi mở tệp, chương trình thường làm việc qua file descriptor hoặc handle. Đây là tham chiếu tới đối tượng đã mở, có thể tồn tại độc lập với tên đường dẫn ban đầu.

Điều này có một số hệ quả:

- Rename tệp không nhất thiết làm handle đang mở mất hiệu lực.
- Xóa tên tệp không nhất thiết giải phóng ngay nội dung nếu handle còn mở hoặc còn hard link.
- Mở lại cùng chuỗi path sau đó có thể nhận một đối tượng khác.
- Handle thường giúp thao tác tiếp theo không phải phân giải lại tên từ CWD.

Đối với các thao tác nhạy cảm, mở một lần rồi sử dụng handle đã xác minh có thể an toàn hơn việc kiểm tra path rồi mở lại nhiều lần.

## 19. Path trong container, sandbox và môi trường triển khai

Đường dẫn tuyệt đối phụ thuộc filesystem namespace của tiến trình. Container có thể mount thư mục host vào một vị trí khác bên trong; sandbox có thể chỉ hiển thị một phần cây thư mục; service manager có thể thiết lập CWD riêng.

Ví dụ:

~~~text
Host:      /var/lib/my-service/data
Container: /app/data
~~~

Ứng dụng trong container chỉ cần biết /app/data nếu đó là mount point đã được cấu hình. Không nên hardcode đường dẫn host vào ứng dụng bên trong container trừ khi có hợp đồng triển khai cụ thể.

### 19.1. Cấu hình đường dẫn theo môi trường

Một ứng dụng triển khai tốt thường lấy các base directory từ cấu hình, biến môi trường hoặc API nền tảng:

- Config directory.
- Persistent data directory.
- Log directory.
- Temporary directory.
- Working directory của job.

Các giá trị cần được kiểm tra lúc khởi động và báo lỗi rõ nếu không tồn tại hoặc không có quyền phù hợp. Không nên âm thầm fallback sang CWD nếu điều đó có thể ghi dữ liệu vào vị trí sai.

## 20. Thiết kế ứng dụng ít phụ thuộc CWD

Một số nguyên tắc thực hành:

1. Chọn base directory rõ ràng cho từng nhóm tài nguyên.
2. Truyền base directory vào module/thư viện thay vì để thư viện tự đoán từ CWD.
3. Dùng absolute path đã được cấu hình khi cần vị trí ổn định trong môi trường triển khai.
4. Dùng relative path khi base directory được xác định rõ và thuộc hợp đồng của thao tác.
5. Tránh đổi CWD sau khi ứng dụng đa luồng bắt đầu hoạt động.
6. Khi spawn tiến trình con, chỉ định working directory nếu chương trình con cần.
7. Không giả định CWD là thư mục executable hoặc thư mục chứa source.
8. Phân biệt filesystem path với URI/URL.
9. Dùng API path của nền tảng thay vì tự nối separator bằng chuỗi.
10. Với dữ liệu không tin cậy, dùng API phân giải có ràng buộc root và chống symlink/TOCTOU.

### 20.1. Ví dụ nhận base directory tường minh

~~~text
function load_settings(config_directory):
    settings_path = join(config_directory, "runtime.yml")
    return open_and_parse(settings_path)

application_start:
    config_directory = read_config_directory_from_platform()
    settings = load_settings(config_directory)
~~~

Module load_settings không cần biết CWD của tiến trình. Caller quyết định base directory và có thể kiểm thử module với thư mục tạm riêng.

## 21. Chẩn đoán lỗi đường dẫn

Khi chương trình mở nhầm tệp hoặc báo không tìm thấy tệp, hãy kiểm tra theo thứ tự:

| Câu hỏi | Điều cần xác minh |
| --- | --- |
| Path là absolute hay relative? | Xác định điểm bắt đầu thực tế. |
| Base directory là gì? | CWD, thư mục cấu hình, executable hay directory handle? |
| CWD tại thời điểm gọi là gì? | Không suy ra từ thư mục source hoặc executable. |
| Tiến trình chạy trong namespace nào? | Host, container, chroot hoặc sandbox. |
| Các thành phần có tồn tại không? | Kiểm tra từng thư mục và mục tiêu. |
| Có symlink hoặc mount point không? | Xác định đường phân giải thực tế. |
| Có quyền traverse/read/write không? | Kiểm tra user, group, ACL và policy. |
| Tên có khác biệt theo nền tảng không? | Separator, case, reserved name và encoding. |
| Path có bị thay đổi giữa check và open không? | Xem xét TOCTOU. |
| API có dùng đúng loại định danh không? | Phân biệt path, URI, URL và handle. |

### 21.1. Ghi log hữu ích

Khi báo lỗi, nên ghi:

- Path đầu vào (đã loại bỏ thông tin nhạy cảm nếu cần).
- Path đã được ghép với base directory hoặc dạng đã chuẩn hóa.
- CWD tại thời điểm gọi nếu thao tác dựa vào CWD.
- Loại thao tác: open/read/write/create/rename.
- Mã lỗi hệ thống và ngữ cảnh namespace.

Không nên log thông tin bí mật trong đường dẫn, token hoặc tên người dùng nhạy cảm. Cũng không nên chỉ ghi “file not found” nếu lỗi thực tế là permission denied hoặc mount unavailable.

## 22. Những nhầm lẫn thường gặp

**“Đường dẫn tương đối luôn tương đối với thư mục chứa source.”** Không. Nó thường tương đối với CWD hoặc base directory mà API quy định.

**“Đường dẫn tuyệt đối luôn giống nhau trên mọi máy.”** Không. Nó phụ thuộc volume, mount, namespace, container và cấu hình triển khai.

**“CWD là thư mục chứa executable.”** Không. CWD được kế thừa hoặc cấu hình khi khởi chạy và có thể khác thư mục executable.

**“Mở một tệp bằng relative path sẽ đổi CWD.”** Không. Thao tác mở tệp không tự thay đổi thư mục làm việc.

**“C:folder trên Windows là C:\folder.”** Không. Dạng drive-relative có thể phụ thuộc thư mục hiện tại được ghi nhớ cho ổ C:.

**“Xóa mọi ../ là đủ chống path traversal.”** Không. Còn symlink, separator, encoding, mount và TOCTOU.

**“Chuẩn hóa chuỗi là biết chắc đối tượng thực.”** Không. Lexical normalization không nhất thiết đi theo symbolic link hoặc phản ánh trạng thái filesystem.

**“Hai path giống nhau luôn là cùng một file.”** Không. Namespace, link, thay thế tệp và thời điểm phân giải có thể làm kết quả khác.

**“Timeout hoặc lỗi mở tệp có thể sửa bằng cách đổi CWD tùy ý.”** Không. Cần xác định base directory đúng và sửa cấu hình hoặc quyền truy cập.

## 23. Tình huống tự kiểm tra

**Tình huống A — Relative path.** CWD là /srv/app, ứng dụng mở data/input.csv. Hệ thống tìm vị trí nào theo quy tắc mặc định? **/srv/app/data/input.csv.**

**Tình huống B — CWD khác executable.** Executable nằm trong /opt/tool/bin nhưng tiến trình khởi chạy với CWD là /home/user. Relative path config/app.yml thường được tìm ở đâu? **/home/user/config/app.yml**, trừ khi API dùng base directory khác.

**Tình huống C — Child process.** Parent có CWD /srv/app và spawn child không chỉ định working directory. Child thường bắt đầu ở đâu? **Kế thừa CWD của parent tại thời điểm tạo**, theo semantics nền tảng.

**Tình huống D — Windows path.** C:\data\a.txt và C:data\a.txt có giống nhau không? **Không.** Dạng đầu bắt đầu từ root ổ C:, dạng sau là drive-relative.

**Tình huống E — Symlink.** Một đường dẫn nằm dưới /safe theo chuỗi nhưng một thư mục con là symlink tới /private. Kiểm tra prefix chuỗi có đủ an toàn không? **Không.** Cần kiểm soát phân giải filesystem thực tế.

**Tình huống F — CWD race.** Thread A mở file tương đối trong lúc thread B đổi CWD. Có thể mở nhầm tệp không? **Có**, vì CWD thường là trạng thái chung ở cấp tiến trình.

**Tình huống G — Container.** Ứng dụng thấy /app/data nhưng host lưu dữ liệu ở /var/lib/service. Có mâu thuẫn không? **Không.** Mount namespace có thể ánh xạ hai vị trí đó với nhau.

**Tình huống H — File descriptor.** Tệp được rename sau khi đã mở. Handle đang mở có nhất thiết mất hiệu lực không? **Không.** Handle thường tiếp tục tham chiếu đối tượng đã mở theo semantics hệ thống.

**Tình huống I — Path traversal.** Người dùng gửi ../../secret.txt. Vì sao không nên chỉ xóa chuỗi ../? **Vì còn các dạng separator, symlink, encoding và race giữa kiểm tra với mở.**

**Tình huống J — Timeout/mount.** Một đường dẫn tuyệt đối không mở được trong container dù tệp tồn tại trên host. Cần kiểm tra gì? **Mount và filesystem namespace của container, cùng quyền truy cập bên trong namespace.**

## 24. Ghi nhớ

Đường dẫn tuyệt đối bắt đầu từ root/volume của namespace đang sử dụng; đường dẫn tương đối cần một base directory. Với API hệ thống tệp thông thường, base mặc định thường là **CWD của tiến trình**, không phải thư mục chứa source hoặc executable. CWD thường được kế thừa khi tạo tiến trình con và là trạng thái dùng chung giữa các luồng trong tiến trình.

Hãy xác định base directory rõ ràng, phân biệt CWD với thư mục cấu hình/dữ liệu/executable, và dùng API path phù hợp nền tảng. Chuẩn hóa cú pháp không đồng nghĩa phân giải filesystem thực tế; symbolic link, mount và namespace có thể thay đổi kết quả. Với đường dẫn không tin cậy, phải kiểm soát path traversal và TOCTOU bằng API phân giải an toàn, không chỉ kiểm tra chuỗi. Các nguyên tắc này áp dụng cho runtime của chương trình và phần mềm nói chung, độc lập với ngôn ngữ lập trình.
