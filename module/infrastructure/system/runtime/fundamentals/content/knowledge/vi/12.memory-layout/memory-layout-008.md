# Ánh xạ tệp vào bộ nhớ và mối liên hệ với bộ đệm hệ điều hành

## Mục tiêu học tập

Trong chương **Bố trí bộ nhớ** thuộc **RUNTIME_FUNDAMENTALS — Tìm hiểu runtime độc lập với ngôn ngữ lập trình**, bài này giúp bạn:

1. Giải thích cách một tệp được ánh xạ vào không gian địa chỉ của chương trình và cách các trang dữ liệu được đưa vào bộ nhớ khi cần.
2. Phân biệt **file mapping**, **page cache của hệ điều hành**, bộ đệm do ứng dụng/thư viện quản lý và bộ nhớ vật lý đang cư trú.
3. So sánh truy cập tệp bằng API đọc/ghi thông thường với truy cập qua vùng nhớ được ánh xạ.
4. Hiểu page fault, read-ahead, trang bẩn (dirty page), writeback và vai trò của bộ nhớ đệm trong hiệu năng I/O.
5. Phân biệt ánh xạ dùng chung và riêng tư, khả năng nhìn thấy thay đổi giữa các tiến trình và cơ chế bảo đảm dữ liệu được lưu bền vững.
6. Chọn phép đo và cơ chế đồng bộ/flush phù hợp khi xây dựng hoặc điều tra chương trình sử dụng file mapping.

> **Phạm vi:** Runtime trong module này là môi trường thực thi của **chương trình và phần mềm nói chung**, không gắn với một ngôn ngữ lập trình riêng. Bài dùng mô hình hệ điều hành có bộ nhớ ảo và page cache làm ví dụ phổ biến. Hệ nhúng, hệ thống tệp, thiết bị lưu trữ, hệ điều hành và API cụ thể có thể triển khai khác nhau.

## 1. Ánh xạ tệp vào bộ nhớ là gì?

**Ánh xạ tệp vào bộ nhớ (memory-mapped file)** là cơ chế thiết lập một vùng địa chỉ ảo mà nội dung của nó gắn với một phần của tệp. Sau khi ánh xạ, chương trình có thể truy cập dữ liệu qua địa chỉ trong vùng đó, thay vì phải yêu cầu một thao tác đọc riêng cho từng đoạn dữ liệu.

Ví dụ khái niệm:

~~~text
Tệp trên hệ thống lưu trữ
    |
    | yêu cầu ánh xạ một vùng hoặc một đoạn tệp
    v
Vùng địa chỉ ảo của tiến trình
    |
    | đọc/ghi tại địa chỉ tương ứng
    v
Các trang được đưa vào bộ nhớ theo cơ chế của OS
~~~

Điểm quan trọng: **ánh xạ không có nghĩa toàn bộ tệp lập tức được đọc vào RAM**. Hệ điều hành thường thiết lập mô tả ánh xạ trước; các trang dữ liệu có thể chỉ được nạp khi chương trình truy cập. Trang có thể đã nằm trong page cache do một thao tác trước đó, hoặc phải đọc từ thiết bị lưu trữ khi có page fault phù hợp.

File mapping thường hữu ích khi:

- Truy cập ngẫu nhiên vào các vùng khác nhau của một tệp lớn.
- Nhiều tiến trình cần nhìn thấy cùng một vùng dữ liệu dùng chung.
- Muốn làm việc với cấu trúc dữ liệu dạng tệp qua địa chỉ và offset.
- Cần để hệ điều hành quản lý việc nạp trang, chia sẻ trang và thu hồi bộ nhớ.
- Muốn tận dụng page cache thay vì tự xây một lớp đệm dữ liệu riêng.

File mapping không tự động làm mọi thao tác nhanh hơn. Nó thay đổi cách chương trình truy cập và cách lỗi I/O xuất hiện; hiệu quả còn phụ thuộc mẫu truy cập, kích thước dữ liệu, page cache, dung lượng RAM, thiết bị lưu trữ và cách đồng bộ.

## 2. Không gian địa chỉ ảo và trang bộ nhớ

Trong hệ thống có bộ nhớ ảo, chương trình nhìn thấy các **địa chỉ ảo**. Hệ điều hành và phần cứng quản lý việc ánh xạ các địa chỉ đó tới trang vật lý, trang trong cache hoặc nguồn dữ liệu khác.

Các thuật ngữ cần phân biệt:

| Khái niệm | Ý nghĩa | Điều không nên suy ra |
| --- | --- | --- |
| **Virtual address range** | Dải địa chỉ được dành hoặc ánh xạ cho tiến trình | Không đồng nghĩa toàn bộ dải đó đã chiếm RAM vật lý |
| **Page** | Đơn vị quản lý/ánh xạ/bảo vệ bộ nhớ theo cơ chế phân trang | Không nhất thiết trùng kích thước block của tệp hoặc thiết bị |
| **Page table** | Cấu trúc giúp phần cứng/OS dịch địa chỉ ảo sang trạng thái ánh xạ | Không phải bản sao dữ liệu của tệp |
| **Page cache** | Bộ nhớ đệm của kernel lưu nội dung trang tệp để giảm đọc từ thiết bị | Không phải buffer riêng của từng ứng dụng |
| **Resident page** | Trang hiện đang có mặt trong bộ nhớ vật lý theo trạng thái hệ thống | Không bảo đảm trang sẽ luôn được giữ trong RAM |
| **Page fault** | Sự kiện truy cập trang chưa có ánh xạ hiện hành hoặc cần xử lý quyền/trạng thái | Không phải mọi page fault đều phải đọc đĩa |

Kích thước trang thường do kiến trúc và hệ điều hành quyết định; có thể có trang thường và trang lớn. Offset hoặc độ dài ánh xạ đôi khi phải tuân thủ căn chỉnh theo granularity của nền tảng. Chương trình cần dùng API để lấy kích thước/trang hoặc granularity thực tế thay vì tự giả định.

### Mô hình ánh xạ khái niệm

~~~mermaid
flowchart TB
    A["Tệp trên thiết bị lưu trữ"] --> B["Page cache / cơ chế nạp trang của OS"]
    B --> C["Ánh xạ trang vào không gian địa chỉ tiến trình A"]
    B --> D["Ánh xạ trang vào không gian địa chỉ tiến trình B"]
    C --> E["CPU truy cập địa chỉ ảo của A"]
    D --> F["CPU truy cập địa chỉ ảo của B"]
~~~

Sơ đồ thể hiện ý tưởng chia sẻ nội dung trang file-backed. Quy tắc cụ thể về page cache, trang vật lý, ánh xạ và chia sẻ phụ thuộc OS; không nên xem mỗi mũi tên là một lần sao chép dữ liệu.

## 3. Page cache của hệ điều hành là gì?

**Page cache** là cơ chế bộ nhớ đệm do hệ điều hành quản lý cho nội dung tệp. Khi đọc tệp qua API I/O thông thường hoặc qua memory mapping, hệ điều hành có thể sử dụng các trang đã có trong cache để tránh đọc lại dữ liệu từ thiết bị.

Mục tiêu của page cache:

- Giảm số lần truy cập thiết bị lưu trữ.
- Tận dụng RAM đang sẵn có để giữ dữ liệu được dùng gần đây hoặc có khả năng sớm được dùng lại.
- Hỗ trợ đọc trước (read-ahead) khi hệ điều hành dự đoán chương trình sẽ tiếp tục truy cập tuần tự.
- Gom các lần ghi nhỏ thành hoạt động ghi xuống hệ thống tệp/thiết bị hiệu quả hơn.
- Chia sẻ nội dung file-backed giữa các tiến trình trong những trường hợp phù hợp.

Page cache là **bộ đệm của OS**, không phải cache logic do ứng dụng tạo. Nó có thể bị thu hồi khi hệ thống cần RAM; nội dung chưa được ghi bền vững có thể phải được writeback trước khi trang được giải phóng.

### Ba loại bộ nhớ đệm dễ nhầm

| Loại đệm | Ai quản lý? | Ví dụ | Có thể trùng dữ liệu với lớp khác? |
| --- | --- | --- | --- |
| **Application buffer** | Ứng dụng | Mảng byte đọc vào trước khi phân tích | Có thể chứa bản sao của dữ liệu đang ở page cache |
| **Library/runtime buffer** | Thư viện hoặc runtime | Buffer của API I/O, stream, parser | Có thể giữ dữ liệu đã được OS cache |
| **OS page cache** | Kernel/hệ điều hành | Trang nội dung tệp được cache | Có thể phục vụ cả read/write thông thường và file mapping |

Ví dụ, một ứng dụng gọi hàm đọc có buffering có thể tạo ra nhiều tầng: thư viện đọc vào buffer của nó, kernel lấy dữ liệu từ page cache hoặc thiết bị, rồi ứng dụng xử lý buffer đó. Với file mapping, chương trình truy cập vùng địa chỉ và hệ điều hành xử lý trang tương ứng; ứng dụng không nhất thiết cần thêm một buffer sao chép riêng.

Tuy nhiên, **không thể khẳng định mọi API đọc đều tạo đúng một bản sao** hoặc mọi file mapping đều không có sao chép. Điều đó phụ thuộc API, kernel, thiết bị, quyền truy cập, kiến trúc và đường đi dữ liệu cụ thể.

## 4. File mapping và buffered I/O: khác nhau ở đâu?

Hai cách truy cập phổ biến:

### Đọc/ghi qua API thông thường

Chương trình yêu cầu một thao tác đọc hoặc ghi; API chuyển dữ liệu giữa vùng đệm của chương trình/thư viện và hệ thống tệp. Hệ điều hành vẫn có thể dùng page cache.

~~~text
Ứng dụng buffer
    <--- copy dữ liệu / kết quả I/O --->
Kernel I/O + page cache
    <--- đọc/ghi khi cần --->
Thiết bị lưu trữ
~~~

### Truy cập qua memory mapping

Chương trình truy cập vùng địa chỉ đã ánh xạ. Khi cần, CPU phát sinh page fault; OS thiết lập trạng thái trang và có thể lấy nội dung từ page cache hoặc thiết bị.

~~~text
CPU truy cập địa chỉ trong vùng mapping
    -> page table / kiểm tra quyền
    -> trang đã có trong RAM hoặc phát sinh page fault
    -> OS lấy/ánh xạ trang phù hợp
    -> chương trình tiếp tục truy cập
~~~

### Bảng so sánh

| Tiêu chí | Buffered I/O | Memory-mapped file |
| --- | --- | --- |
| Giao diện truy cập | Gọi API đọc/ghi, nhận dữ liệu vào buffer | Truy cập địa chỉ và offset trong vùng mapping |
| Cách lấy dữ liệu | Kernel thực hiện I/O và có thể dùng page cache; dữ liệu được trả cho buffer | Trang được ánh xạ/nạp theo cơ chế bộ nhớ ảo khi truy cập |
| Chi phí có thể gặp | System call, copy giữa kernel và user buffer, quản lý buffer | Page fault, thiết lập mapping, quản lý vùng địa chỉ, đồng bộ trang |
| Truy cập ngẫu nhiên | Cần seek/read hoặc cơ chế I/O phù hợp | Có thể truy cập trực tiếp các offset qua địa chỉ |
| Truy cập tuần tự | Có thể tận dụng buffering và read-ahead | Cũng có thể tận dụng page cache/read-ahead; hành vi tùy OS |
| Kiểm soát kích thước dữ liệu | Ứng dụng chủ động chọn buffer và lượng đọc | Mapping có độ dài; trang thực tế có thể nạp theo nhu cầu |
| Chia sẻ giữa tiến trình | Phải đọc/ghi, IPC hoặc dùng cơ chế chia sẻ khác | Shared mapping có thể cho các tiến trình cùng nhìn thấy vùng dữ liệu |
| Xử lý lỗi | Nhiều lỗi được trả qua mã trạng thái của API I/O | Một số lỗi truy cập trang có thể xuất hiện dưới dạng signal/exception hoặc lỗi hệ thống |
| Độ bền dữ liệu | Phải dùng cơ chế flush/sync phù hợp | Cũng cần đồng bộ mapping và đảm bảo lưu trữ theo hợp đồng nền tảng |

Không có kết luận “mapping luôn nhanh hơn buffered I/O”. Nếu chương trình chỉ đọc một đoạn nhỏ của tệp, mapping lớn có thể làm phức tạp quản lý vùng địa chỉ; nếu xử lý tuần tự, buffered I/O có thể hoạt động rất tốt nhờ read-ahead. Cần benchmark trên workload thật.

## 5. Page fault: khi truy cập trang chưa sẵn sàng

Khi chương trình đọc/ghi một địa chỉ thuộc vùng mapping, phần cứng kiểm tra bảng trang và quyền truy cập. Nếu trang chưa có ánh xạ phù hợp, hệ thống phát sinh **page fault** để kernel xử lý.

Một số trường hợp:

- Trang file-backed đã có trong page cache nhưng chưa được ánh xạ vào tiến trình: kernel có thể thiết lập mapping mà không cần đọc thiết bị.
- Trang chưa có trong page cache: kernel có thể cần đọc dữ liệu từ hệ thống tệp/thiết bị, gây I/O và độ trễ lớn hơn.
- Truy cập ghi vào trang copy-on-write: kernel có thể tạo bản trang riêng trước khi cho phép ghi.
- Truy cập vi phạm quyền hoặc vùng địa chỉ không hợp lệ: có thể dẫn đến lỗi truy cập thay vì nạp dữ liệu.

Vì vậy, không phải page fault nào cũng là “đọc đĩa”. Một số lỗi trang được xử lý hoàn toàn trong RAM; một số khác cần I/O; một số là lỗi không thể khôi phục theo hợp đồng của chương trình.

### Minor và major fault

Trên một số hệ điều hành, số liệu thống kê phân biệt:

- **Minor/soft fault:** có thể xử lý mà không cần đọc dữ liệu từ thiết bị lưu trữ, ví dụ trang đã ở page cache hoặc cần cập nhật mapping.
- **Major/hard fault:** cần I/O để lấy trang từ nguồn lưu trữ.

Tên gọi và cách đếm phụ thuộc hệ điều hành. Không nên so sánh trực tiếp số page fault giữa các nền tảng nếu chưa hiểu định nghĩa metric.

### Dòng thời gian truy cập trang

~~~mermaid
sequenceDiagram
    participant A as Ứng dụng
    participant CPU as CPU/MMU
    participant K as Kernel
    participant C as Page cache
    participant D as Thiết bị
    A->>CPU: Đọc địa chỉ trong mapping
    CPU->>CPU: Kiểm tra page table
    CPU-->>K: Page fault nếu trang chưa sẵn sàng
    K->>C: Tìm trang trong cache
    alt Trang đã có trong cache
        C-->>K: Nội dung trang
    else Cache miss
        K->>D: Yêu cầu đọc dữ liệu
        D-->>C: Trang được đọc vào cache
        C-->>K: Nội dung trang
    end
    K->>CPU: Thiết lập mapping/quyền
    CPU-->>A: Tiếp tục lệnh truy cập
~~~

Sơ đồ chỉ mô tả một đường đi phổ biến. Kernel có thể dùng readahead, I/O bất đồng bộ, cache nhiều tầng hoặc cơ chế khác; không phải mọi lần truy cập đều diễn ra tuần tự như sơ đồ.

## 6. Read-ahead và mẫu truy cập

Khi nhận thấy chương trình đọc các trang liên tiếp, hệ điều hành có thể dự đoán các trang kế tiếp sẽ được dùng và nạp trước. Đây là **read-ahead**.

| Mẫu truy cập | Cơ hội tận dụng read-ahead | Rủi ro |
| --- | --- | --- |
| Tuần tự từ đầu đến cuối | Cao, vì các trang kế tiếp dễ dự đoán | Nạp trước dữ liệu không còn được dùng nếu chương trình dừng sớm |
| Ngẫu nhiên trên vùng lớn | Khó dự đoán hơn | Cache churn và nhiều lần chờ page fault |
| Lặp lại trên vùng nhỏ | Trang có thể được giữ trong cache | Tải khác có thể đẩy trang ra khỏi cache |
| Nhiều tiến trình cùng đọc | Có thể chia sẻ trang file-backed trong cache | Tranh chấp bộ nhớ, quyền và trạng thái cache |

Ứng dụng có thể cung cấp gợi ý mẫu truy cập trên một số nền tảng, nhưng gợi ý không phải bảo đảm. Hệ điều hành vẫn quyết định cách thực hiện theo trạng thái hệ thống.

## 7. Shared mapping và private mapping

File mapping thường có chế độ chia sẻ hoặc riêng tư. Tên và ngữ nghĩa API cụ thể khác nhau giữa các OS, nhưng phân biệt khái niệm rất quan trọng:

| Kiểu ánh xạ | Ý nghĩa thường gặp | Thay đổi có thể thấy ở tiến trình khác? | Thay đổi có ghi về tệp gốc? |
| --- | --- | --- | --- |
| **Shared mapping** | Các mapping cùng vùng file-backed có thể chia sẻ thay đổi theo cơ chế OS | Có thể thấy, nếu mapping và đồng bộ được thiết lập đúng | Có thể được ghi về tệp, theo quyền và API |
| **Private / copy-on-write mapping** | Tiến trình có vùng riêng; ghi vào trang tạo bản sao riêng khi cần | Thông thường không thấy thay đổi riêng tư đó | Thông thường không ghi thay đổi riêng về tệp gốc |

### Ví dụ hai tiến trình

~~~mermaid
flowchart TB
    F["Tệp dữ liệu"]
    F --> C["Page cache / file-backed pages"]
    C --> A["Shared mapping của Process A"]
    C --> B["Shared mapping của Process B"]
    A --> X["A ghi vào vùng shared"]
    X -. "thay đổi có thể được B quan sát" .-> B
~~~

Sơ đồ minh họa một vùng shared mapping. Để truy cập đồng thời an toàn, hai tiến trình vẫn cần giao thức đồng bộ phù hợp. Chia sẻ trang không tự tạo khóa, giao dịch hay tính nhất quán của cấu trúc dữ liệu.

### Private mapping không phải một bản sao đầy đủ ngay từ đầu

Với copy-on-write, nhiều trang ban đầu có thể cùng tham chiếu nội dung file-backed hoặc trang được chia sẻ. Khi một tiến trình ghi vào trang, hệ điều hành tạo bản riêng cho tiến trình đó. Vì vậy, private mapping có thể tiết kiệm bộ nhớ lúc chỉ đọc, nhưng chi phí tăng khi ghi.

Không nên suy ra private mapping là “không dùng page cache”. Nó vẫn có thể lấy nội dung ban đầu từ page cache; điều khác biệt chính là cách xử lý thay đổi ghi và khả năng chia sẻ.

## 8. Trang bẩn (dirty page) và writeback

Khi chương trình sửa dữ liệu trong một shared mapping, trang tương ứng có thể trở thành **dirty page**. Điều đó có nghĩa nội dung trong bộ nhớ đã thay đổi so với phiên bản đang lưu trên thiết bị; hệ điều hành cần ghi lại theo cơ chế writeback.

Một số hệ thống ghi các trang bẩn bất đồng bộ theo chu kỳ hoặc khi có áp lực bộ nhớ. Do đó:

- Một thao tác ghi qua mapping có thể hoàn tất trước khi dữ liệu được ghi xuống thiết bị.
- Một tiến trình khác có thể nhìn thấy dữ liệu mới trong cache trước khi dữ liệu bền vững.
- Nếu hệ thống gặp sự cố trước writeback, dữ liệu chưa đồng bộ có thể mất.
- Đóng mapping không nhất thiết là cam kết dữ liệu đã được lưu bền vững.

### Vòng đời trang bẩn

~~~mermaid
flowchart TD
    A["Trang file-backed được nạp/ánh xạ"] --> B["Ứng dụng ghi vào shared mapping"]
    B --> C["Trang trở thành dirty"]
    C --> D{"OS quyết định writeback"}
    D -->|Chưa| C
    D -->|Có| E["Ghi dữ liệu qua hệ thống tệp"]
    E --> F["Thiết bị / cache thiết bị"]
    F --> G["Trang được đánh dấu sạch theo cơ chế OS"]
~~~

Đây là mô hình khái niệm. Hệ thống tệp, journal, writeback, cache thiết bị và phần cứng có thể làm trình tự chi tiết phức tạp hơn.

### Đồng bộ và độ bền dữ liệu

Phải phân biệt ba mức:

1. **Thay đổi trong vùng nhớ của tiến trình:** lệnh ghi đã cập nhật dữ liệu mà chương trình nhìn thấy.
2. **Thay đổi được chia sẻ/đẩy tới hệ thống tệp:** dữ liệu đã được đồng bộ theo cơ chế mapping hoặc file API; tiến trình khác có thể nhìn thấy nội dung.
3. **Dữ liệu bền vững qua sự cố nguồn điện/hệ thống:** cần đáp ứng hợp đồng đồng bộ của hệ thống tệp, kernel, thiết bị và phần cứng.

Một API flush mapping có thể yêu cầu OS đẩy thay đổi xuống hệ thống tệp, nhưng **không phải mọi API flush đều bảo đảm toàn bộ chuỗi lưu trữ đã ghi bền vững**. Ví dụ:

- Trên POSIX, **msync** với cờ **MS_SYNC** yêu cầu đồng bộ các thay đổi của vùng mapping theo quy tắc của hệ thống; nếu cần bảo đảm dữ liệu/metadata tệp bền vững, có thể còn cần **fsync** hoặc cơ chế phù hợp với filesystem và thiết bị.
- Trên Windows, **FlushViewOfFile** đẩy các thay đổi của view theo hợp đồng API; để tăng bảo đảm về dữ liệu tệp, thường cần phối hợp **FlushFileBuffers** trên handle tệp.
- Hệ thống tệp và thiết bị có cache riêng; tính bền vững cuối cùng phụ thuộc việc chúng tuân thủ lệnh flush/barrier và hợp đồng của nền tảng.

Không nên dùng từ **“đã ghi xong”** nếu chưa xác định đang nói tới mức nào. Hãy ghi rõ yêu cầu là dữ liệu nhìn thấy giữa tiến trình, được hệ thống tệp nhận, hay phải sống sót sau mất điện.

## 9. Bộ đệm của OS và bộ đệm của ứng dụng phối hợp ra sao?

Ví dụ cùng một tệp được đọc theo hai cách:

~~~text
Đường buffered I/O:
  ứng dụng gọi read
      -> kernel kiểm tra page cache
      -> nếu cache miss thì đọc thiết bị
      -> copy dữ liệu vào buffer ứng dụng

Đường memory mapping:
  ứng dụng truy cập địa chỉ đã map
      -> page fault nếu trang chưa sẵn sàng
      -> kernel kiểm tra page cache
      -> nếu cache miss thì đọc thiết bị
      -> ánh xạ trang để CPU tiếp tục truy cập
~~~

Trong cả hai trường hợp, **page cache có thể là nơi trung gian dùng chung**. Vì vậy đọc qua API thông thường không đồng nghĩa bỏ qua cache; memory mapping cũng không có nghĩa dữ liệu được đọc trực tiếp từ thiết bị vào thanh ghi CPU.

### Có nên dùng thêm application cache?

Một application cache có thể hữu ích nếu:

- Cần giữ kết quả đã giải mã hoặc đã phân tích thay vì đọc/parse lại.
- Dữ liệu được biến đổi theo logic nghiệp vụ.
- Muốn kiểm soát chính sách hết hạn, phiên bản hoặc đồng bộ.
- Cần một cấu trúc truy cập nhanh hơn cấu trúc trên đĩa.

Nhưng cache thêm có thể tạo bản sao dữ liệu, tăng RAM, làm phức tạp invalidation và tạo trạng thái cũ. Nếu page cache đã giữ dữ liệu và chương trình chỉ cần đọc lại byte, application cache có thể không mang thêm lợi ích tương xứng.

## 10. File mapping có chia sẻ dữ liệu giữa tiến trình không?

Shared mapping có thể là một cơ chế chia sẻ bộ nhớ giữa các tiến trình, nhưng cần hiểu rõ phạm vi:

- Các tiến trình cần ánh xạ cùng vùng tệp/đối tượng chia sẻ theo quy tắc tương thích.
- Quyền truy cập phải cho phép đọc/ghi như dự kiến.
- Layout dữ liệu cần ổn định giữa các tiến trình: kích thước, alignment, byte order, phiên bản cấu trúc và cách xử lý thay đổi.
- Cần đồng bộ khi nhiều bên đọc/ghi cùng lúc.
- Phải có quy tắc xử lý tiến trình chết giữa lúc cập nhật dữ liệu.

Không nên lưu trực tiếp con trỏ ảo của tiến trình A vào tệp rồi kỳ vọng tiến trình B dùng được: cùng một file mapping có thể xuất hiện ở **địa chỉ ảo khác nhau** trong mỗi tiến trình. Dữ liệu chia sẻ nên dùng offset tương đối hoặc định danh phù hợp thay vì con trỏ tuyệt đối, trừ khi nền tảng và thiết kế đảm bảo cùng địa chỉ.

### Ví dụ cấu trúc dùng offset

~~~text
Header:
  version
  total_size
  offset_to_records
  record_count

Records:
  ...
~~~

Tiến trình B tính địa chỉ bản ghi từ **base address của mapping B + offset**, không lấy địa chỉ ảo mà tiến trình A từng dùng. Cách này giúp cấu trúc có thể được ánh xạ ở các địa chỉ khác nhau.

## 11. Các lỗi và giới hạn cần lưu ý

### Truy cập vượt kích thước tệp

Nếu chương trình ánh xạ vùng lớn hơn dữ liệu tệp hiện có hoặc tệp bị thu nhỏ sau khi mapping, việc truy cập một số offset có thể gây lỗi trang hoặc exception phụ thuộc nền tảng. Trên một số hệ thống POSIX, truy cập trang tương ứng sau EOF có thể tạo **SIGBUS**. Không được giả định vùng địa chỉ đã map luôn có dữ liệu hợp lệ ở mọi offset.

### Tệp bị thay đổi từ nơi khác

Một tiến trình khác có thể ghi hoặc truncate tệp trong khi mapping vẫn đang được sử dụng. Kết quả quan sát và tính nhất quán phụ thuộc hệ thống tệp, loại mapping và API. Ứng dụng cần giao thức khóa/versioning hoặc snapshot phù hợp nếu dữ liệu thay đổi đồng thời.

### Lỗi I/O xuất hiện trong lúc truy cập bộ nhớ

Với buffered I/O, lỗi thường được trả về qua kết quả của lời gọi đọc/ghi. Với file mapping, một số lỗi nạp trang hoặc truy cập tệp có thể được báo qua signal/exception khi chương trình chạm địa chỉ. Điều này làm cho xử lý lỗi mapping khác với vòng lặp đọc tệp thông thường.

### Không phải mọi tệp đều phù hợp để map

- Tệp rất nhỏ, đọc một lần: buffered I/O có thể đơn giản hơn.
- Tệp có kích thước thay đổi thường xuyên: mapping cần xử lý thay đổi độ dài và trạng thái.
- Tệp không đáng tin cậy hoặc dữ liệu có cấu trúc phức tạp: cần kiểm tra offset, độ dài và phiên bản trước khi truy cập.
- Tệp rất lớn: cần quản lý vùng mapping theo cửa sổ nếu không gian địa chỉ hoặc giới hạn hệ thống không đủ.
- Tệp trên mạng hoặc filesystem đặc biệt: semantics, lỗi và hiệu năng có thể khác local filesystem.

## 12. Khi nào nên dùng memory mapping?

| Nhu cầu | Memory mapping có thể phù hợp khi | Cần cân nhắc buffered I/O khi |
| --- | --- | --- |
| Đọc dữ liệu lớn, truy cập ngẫu nhiên | Muốn truy cập theo offset và tận dụng page cache | Chỉ đọc một số đoạn nhỏ, có thể dùng pread/seek-read |
| Nhiều tiến trình chia sẻ dữ liệu | Cần vùng shared mapping và có giao thức đồng bộ rõ | Có thể dùng IPC/message passing hoặc dịch vụ dữ liệu |
| Dữ liệu chỉ đọc, truy cập lặp | Muốn ánh xạ nội dung và tránh buffer sao chép riêng | Muốn giới hạn rõ lượng dữ liệu đọc hoặc streaming |
| Ghi dữ liệu và yêu cầu durability | Có thể thiết kế flush/sync cẩn thận theo OS | Muốn xử lý lỗi ghi qua API rõ ràng và kiểm soát từng đoạn |
| Tệp biến đổi liên tục | Có thể quản lý mapping, version và đồng bộ phức tạp | Buffered I/O có thể đơn giản và dễ xử lý kích thước thay đổi hơn |

Không có câu trả lời chung cho mọi tải. Cần thử nghiệm với mẫu truy cập thật, đo page fault, cache hit, I/O, CPU, memory footprint và độ trễ.

## 13. Đo lường và chẩn đoán

Khi ứng dụng đọc tệp chậm hoặc dùng RAM tăng, hãy tách các đại lượng:

| Chỉ số | Cho biết điều gì? | Không đủ để kết luận |
| --- | --- | --- |
| **Mapped virtual size** | Kích thước vùng địa chỉ đã ánh xạ | Không phải lượng RAM vật lý đã dùng |
| **RSS / resident memory** | Số trang hiện đang cư trú theo cách OS thống kê | Không chỉ bao gồm dữ liệu file mapping; có thể gồm heap, stack, thư viện |
| **Page faults** | Số lần truy cập cần OS xử lý trạng thái trang | Không phải tất cả đều là đọc đĩa |
| **Major faults / storage reads** | Có thể phản ánh các lần cần I/O lấy trang | Không phải toàn bộ I/O của ứng dụng |
| **Dirty pages / writeback** | Dữ liệu đã thay đổi và quá trình ghi lại | Không tự chứng minh dữ liệu đã bền vững |
| **Page cache hit/miss** | Khả năng lấy nội dung từ cache | Phải hiểu metric của OS và phạm vi đo |
| **Application buffer size** | RAM do ứng dụng/thư viện giữ | Không bao quát page cache hoặc memory mapping |
| **Latency p95/p99** | Độ trễ đuôi của thao tác/đường xử lý | Cần đặt mốc đo đúng để tách fault, I/O và xử lý |

### Quy trình điều tra

1. Xác định đường đọc/ghi: buffered I/O, mapping, direct I/O hay hỗn hợp.
2. Ghi rõ kích thước tệp, vùng offset, mẫu truy cập tuần tự/ngẫu nhiên và số tiến trình.
3. Đo thời gian trước/sau thao tác map, lần truy cập trang đầu và các lần truy cập lặp.
4. Đối chiếu minor/major faults, page cache, thiết bị đọc/ghi và mức dùng RAM.
5. Kiểm tra ứng dụng có giữ thêm bản sao trong heap/buffer không.
6. Nếu có ghi, theo dõi dirty pages, flush/sync, writeback và điều kiện durability.
7. Thử cùng workload ở trạng thái cache nóng và cache lạnh nếu môi trường cho phép; không xóa cache trên máy production chỉ để benchmark.
8. So sánh buffered I/O với mapping bằng cùng dữ liệu, cùng điều kiện và cùng yêu cầu đồng bộ.

## 14. Ví dụ phân tích

### Ví dụ A — Tệp chỉ đọc lớn, truy cập theo offset

Một ứng dụng tra cứu bảng dữ liệu lớn. Dữ liệu không đổi trong thời gian chạy và mỗi yêu cầu cần một số bản ghi ở vị trí khác nhau.

File mapping có thể phù hợp vì ứng dụng tính offset và truy cập trực tiếp vùng dữ liệu. Các trang được dùng thường xuyên có thể ở page cache; trang ít dùng có thể được nạp khi cần.

**Cần đo:** số major/minor faults, latency của lần truy cập đầu, hit rate sau warm-up và RSS. Nếu mỗi bản ghi phải giải mã thành một đối tượng lớn, application cache đã giải mã có thể vẫn cần thiết.

### Ví dụ B — Đọc tuần tự một tệp log

Ứng dụng đọc log từ đầu đến cuối một lần. Buffered I/O có thể tận dụng buffer và read-ahead hiệu quả; mapping cũng có thể hoạt động tốt nhưng cần quản lý lỗi trang và độ dài vùng.

**Không nên chọn mapping chỉ vì tránh gọi read nhiều lần.** Kích thước buffer, read-ahead và API streaming có thể cho kết quả tốt hơn với ít phức tạp hơn.

### Ví dụ C — Hai tiến trình cập nhật một chỉ mục chung

Process A và B cùng map một tệp index bằng shared mapping. A cập nhật một record trong khi B đọc.

Nếu không có khóa, sequence number, version hoặc cơ chế atomic phù hợp, B có thể quan sát trạng thái cập nhật dở dang. Page cache chia sẻ nội dung không bảo đảm tính nguyên tử của record hay transaction.

**Cần thiết kế:** định dạng record, quy tắc khóa, commit marker/version, phục hồi sau crash và cơ chế flush theo yêu cầu durability.

### Ví dụ D — Mapping nhanh nhưng bộ nhớ cư trú tăng

Ứng dụng map tệp 20 GB nhưng chỉ truy cập một phần. Virtual address range có thể gần 20 GB trong khi RSS thấp hơn nhiều. Khi workload truy cập ngày càng nhiều vùng, số trang cư trú có thể tăng; OS có thể reclaim trang khi cần.

**Không được kết luận mapping đã chiếm 20 GB RAM ngay từ đầu.** Hãy phân biệt virtual size, RSS, page cache và dữ liệu được ứng dụng giữ riêng.

## 15. Phân biệt file mapping với memory-mapped I/O của thiết bị

Hai thuật ngữ gần tên nhưng khác mục đích:

- **Memory-mapped file:** vùng địa chỉ được gắn với nội dung tệp trong hệ thống tệp; page cache và writeback thường liên quan.
- **Memory-mapped I/O (MMIO):** địa chỉ CPU được dùng để truy cập thanh ghi hoặc vùng thiết bị; đọc/ghi có thể tạo tác động phần cứng, có quy tắc về volatile, ordering và memory barrier riêng.

Không áp dụng giải thích page cache của tệp cho MMIO. Truy cập vùng thanh ghi thiết bị không phải là đọc một tệp thông thường và có thể có side effect ngay khi lệnh load/store xảy ra.

## 16. Nguyên tắc thực hành

1. **Phân biệt ba lớp bộ nhớ:** application buffer, page cache của OS và RAM vật lý cư trú.
2. **Không coi map là load toàn bộ:** vùng địa chỉ có thể được thiết lập trước khi mọi trang dữ liệu được nạp.
3. **Đo cả lần truy cập đầu và truy cập lặp:** page fault/cache state làm thay đổi độ trễ.
4. **Chọn shared/private đúng mục đích:** private copy-on-write không phải cách ghi thay đổi về tệp gốc.
5. **Đồng bộ dữ liệu chia sẻ:** mapping không tự cung cấp khóa hoặc transaction.
6. **Xác định mức durability:** dữ liệu đã sửa trong RAM, đã đồng bộ với filesystem hay đã được thiết bị xác nhận bền vững là các trạng thái khác nhau.
7. **Kiểm tra giới hạn và thay đổi tệp:** xử lý EOF, truncate, file size và lỗi I/O khi truy cập mapping.
8. **Benchmark công bằng:** so sánh buffered I/O và mapping trên cùng workload, cache state và yêu cầu đồng bộ.

## 17. Bài tập tự kiểm tra

**Câu 1.** Sau khi map một tệp 10 GB, có thể kết luận tiến trình đã dùng 10 GB RAM vật lý không?

**Gợi ý trả lời:** Không. Mapping tạo vùng địa chỉ ảo; các trang vật lý có thể chỉ được nạp khi truy cập. Cần xem RSS, page cache và trạng thái trang.

**Câu 2.** Buffered I/O có sử dụng page cache của hệ điều hành không?

**Gợi ý trả lời:** Thông thường có trên hệ thống dùng page cache; read/write thông thường và file mapping có thể cùng tận dụng cache đó. API buffering của thư viện là một lớp đệm khác.

**Câu 3.** Mọi page fault đều đọc dữ liệu từ đĩa phải không?

**Gợi ý trả lời:** Không. Trang có thể đã ở page cache, chỉ cần thiết lập mapping hoặc xử lý copy-on-write. Chỉ một số fault cần I/O lưu trữ.

**Câu 4.** Ghi vào private mapping có bảo đảm thay đổi được lưu vào tệp gốc không?

**Gợi ý trả lời:** Không. Private mapping thường dùng copy-on-write; thay đổi thuộc vùng riêng của tiến trình và không được ghi về tệp gốc theo ngữ nghĩa thông thường.

**Câu 5.** Hai tiến trình cùng dùng shared mapping có tự động tránh race condition không?

**Gợi ý trả lời:** Không. Chia sẻ trang không cung cấp khóa, transaction hoặc bảo đảm nguyên tử cho cấu trúc dữ liệu. Cần giao thức đồng bộ.

**Câu 6.** Một trang dirty đã được tiến trình khác nhìn thấy có nghĩa dữ liệu chắc chắn sống sót sau mất điện không?

**Gợi ý trả lời:** Không. Tính nhìn thấy trong cache khác với writeback và durability. Cần dùng cơ chế sync/flush đúng với OS, filesystem và thiết bị.

**Câu 7.** Vì sao truy cập một offset sau khi tệp bị truncate có thể gây lỗi dù vùng mapping vẫn tồn tại?

**Gợi ý trả lời:** Mapping không bảo đảm nội dung tệp còn tồn tại ở mọi offset. Khi trang tương ứng không còn dữ liệu hợp lệ, OS có thể báo lỗi trang hoặc exception theo nền tảng.

**Câu 8.** Khi nào buffered I/O có thể phù hợp hơn memory mapping?

**Gợi ý trả lời:** Khi chỉ đọc một đoạn nhỏ, streaming tuần tự, cần kiểm soát lượng dữ liệu và xử lý lỗi qua API rõ ràng, hoặc khi mapping làm tăng độ phức tạp không cần thiết.

## 18. Ghi nhớ

**Memory-mapped file** gắn một vùng địa chỉ ảo với nội dung tệp; các trang có thể được nạp theo nhu cầu và tận dụng **page cache** của hệ điều hành. Buffered I/O cũng thường dùng page cache, nhưng có thể chuyển dữ liệu qua buffer của kernel, thư viện hoặc ứng dụng. Vì vậy, mapping không đồng nghĩa đọc toàn bộ tệp vào RAM, và buffered I/O không đồng nghĩa bỏ qua cache.

Với mapping ghi, cần phân biệt shared và private, dirty page và writeback, khả năng nhìn thấy thay đổi và độ bền dữ liệu. Muốn chọn đúng cơ chế, hãy xét mẫu truy cập, page faults, memory footprint, đồng bộ giữa tiến trình và hợp đồng durability. **Trang đã nằm trong bộ nhớ hoặc đã được tiến trình khác nhìn thấy chưa có nghĩa dữ liệu đã bền vững trên thiết bị lưu trữ.**
