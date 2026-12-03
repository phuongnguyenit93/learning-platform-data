# Nạp mã, khởi tạo dịch vụ và chuyển quyền cho mã ứng dụng

> **Chương:** Vòng đời chương trình  
> **Phạm vi:** Runtime của chương trình và phần mềm nói chung, độc lập với ngôn ngữ lập trình. Bài học theo dõi quá trình từ lúc môi trường nhận yêu cầu chạy, nạp mã và các thành phần phụ thuộc, thiết lập cơ chế runtime, khởi tạo những dịch vụ cần thiết đến khi **mã ứng dụng bắt đầu nhận quyền điều khiển**.

## 1. Vì sao chương trình cần một giai đoạn trước khi làm công việc chính?

Một chương trình không thể lập tức xử lý yêu cầu nghiệp vụ chỉ vì tệp thực thi đã tồn tại. Trước khi logic ứng dụng hoạt động, môi trường phải chuẩn bị mã và dữ liệu, thiết lập ngữ cảnh thực thi, cung cấp tài nguyên, kết nối các thành phần phụ thuộc và khởi tạo những dịch vụ mà ứng dụng cần.

Ví dụ, khi một dịch vụ xử lý yêu cầu mạng được khởi chạy, hệ thống có thể cần:

- Tạo tiến trình hoặc phiên thực thi.
- Nạp ảnh chương trình, thư viện và các module cần thiết.
- Thiết lập bộ nhớ, luồng, bộ cấp phát và những cơ chế runtime.
- Đọc cấu hình, chuẩn bị log, kết nối lưu trữ hoặc các dịch vụ bên ngoài.
- Đăng ký bộ xử lý yêu cầu, mở cổng tiếp nhận và xác định thời điểm đã sẵn sàng.

Các bước này có thể do hệ điều hành, bộ nạp mã, runtime system, framework, bộ điều phối hoặc chính mã ứng dụng đảm nhiệm. **Không có một thành phần duy nhất bắt buộc làm tất cả.**

Sau bài học, bạn cần có khả năng:

1. Phân biệt **nạp mã**, **khởi tạo runtime**, **khởi tạo dịch vụ ứng dụng** và **chuyển quyền điều khiển**.
2. Giải thích vai trò của loader, module, thư viện, cấu hình, bộ nhớ và ngữ cảnh thực thi.
3. Theo dõi thứ tự phụ thuộc giữa các bước khởi tạo và nhận diện lỗi xảy ra trước khi ứng dụng sẵn sàng.
4. Phân biệt điểm vào của hệ điều hành, điểm vào của runtime và điểm bắt đầu logic ứng dụng.
5. Đánh giá trạng thái khởi động, readiness, khả năng phục hồi và kết thúc có kiểm soát trên nhiều loại phần mềm.

## 2. Thống nhất thuật ngữ và ranh giới trách nhiệm

| Thuật ngữ | Ý nghĩa | Câu hỏi cần trả lời |
|---|---|---|
| **Khởi chạy (launch/start)** | Yêu cầu môi trường tạo hoặc kích hoạt một phiên thực thi | Ai yêu cầu chạy, với tham số và quyền nào? |
| **Nạp mã (loading)** | Đưa mã, module hoặc biểu diễn chương trình vào môi trường có thể thực thi | Mã nằm ở đâu, phụ thuộc nào cần có? |
| **Liên kết (linking/binding)** | Kết nối tham chiếu giữa các thành phần, chẳng hạn hàm hoặc dữ liệu được module khác cung cấp | Một tham chiếu được gắn với thành phần nào và khi nào? |
| **Khởi tạo runtime (runtime initialization)** | Thiết lập các cơ chế nền mà việc thực thi cần đến | Bộ nhớ, luồng, xử lý lỗi và dịch vụ runtime đã sẵn sàng chưa? |
| **Khởi tạo ứng dụng (application initialization)** | Chuẩn bị cấu hình, tài nguyên và dịch vụ thuộc chức năng ứng dụng | Ứng dụng đã có đủ điều kiện để nhận công việc chưa? |
| **Điểm vào (entry point)** | Điểm mà một lớp thực thi bắt đầu gọi hoặc chuyển quyền cho lớp tiếp theo | Đây là điểm vào của loader, runtime hay ứng dụng? |
| **Chuyển quyền điều khiển (handoff)** | Một thành phần hoàn tất trách nhiệm chuẩn bị và để thành phần tiếp theo tiếp tục điều phối | Ai sẽ quyết định công việc tiếp theo? |
| **Sẵn sàng (readiness)** | Trạng thái mà ứng dụng có thể nhận một loại công việc đã xác định | Điều kiện nào phải đúng trước khi nhận lưu lượng/yêu cầu? |

Các khái niệm trên liên quan nhưng không đồng nghĩa. Một module được nạp thành công chưa chứng minh mọi dịch vụ ứng dụng đã khởi tạo. Một hàm điểm vào đã được gọi cũng chưa chứng minh ứng dụng có thể phục vụ yêu cầu. Một tiến trình đang tồn tại chưa chắc đã sẵn sàng.

Trong bài này, từ **dịch vụ** được dùng theo nghĩa rộng: một thành phần cung cấp chức năng cho phần khác, ví dụ bộ ghi log, bộ cấu hình, kết nối dữ liệu, bộ lập lịch tác vụ, máy chủ mạng hoặc dịch vụ nền. Không mặc định tất cả ứng dụng đều là dịch vụ mạng chạy lâu dài.

## 3. Bức tranh tổng thể của quá trình khởi động

~~~mermaid
flowchart TD
    A["Yêu cầu khởi chạy"] --> B["Tạo ngữ cảnh thực thi"]
    B --> C["Nạp ảnh chương trình / mã / module"]
    C --> D["Giải quyết phụ thuộc và liên kết"]
    D --> E["Thiết lập runtime system"]
    E --> F["Chạy mã khởi tạo nền"]
    F --> G["Khởi tạo dịch vụ ứng dụng"]
    G --> H{"Điều kiện sẵn sàng đạt?"}
    H -->|Chưa| I["Báo lỗi, thử lại hoặc tiếp tục chuẩn bị"]
    I --> H
    H -->|Đạt| J["Chuyển quyền cho logic ứng dụng"]
    J --> K["Nhận và xử lý công việc"]
~~~

Đây là **mô hình khái niệm**, không phải một thứ tự tuyệt đối. Một số môi trường gộp các bước, thực hiện chúng lười (*lazy*), khởi tạo song song hoặc chỉ nạp module khi lần đầu cần. Một ứng dụng nhúng có thể bắt đầu từ mã khởi động phần cứng; một interpreter có thể phân tích nguồn ngay trong quá trình khởi chạy; một môi trường máy chủ có thể giữ runtime sống và tạo nhiều phiên ứng dụng.

Để đọc một quy trình cụ thể, hãy xác định **thành phần nào chịu trách nhiệm**, **điều kiện đầu vào**, **đầu ra của bước**, và **ai được phép tiếp tục** sau bước đó.

## 4. Tiếp nhận yêu cầu chạy và tạo ngữ cảnh thực thi

Trước khi nạp mã, môi trường cần xác định chương trình nào sẽ chạy và phiên chạy có những điều kiện gì.

### 4.1. Nguồn yêu cầu khởi chạy

Yêu cầu có thể đến từ:

- Người dùng mở một ứng dụng hoặc chạy một công cụ.
- Một tiến trình khác tạo tiến trình con.
- Bộ quản lý dịch vụ khởi động một dịch vụ theo chính sách.
- Bộ lập lịch kích hoạt một công việc theo thời gian.
- Nền tảng điều phối tạo một phiên container, tác vụ hoặc hàm theo yêu cầu.
- Thiết bị khởi động và gọi mã khởi tạo của firmware.

Nguồn yêu cầu quyết định nhiều yếu tố như tham số, thư mục làm việc, quyền, giới hạn tài nguyên, môi trường cấu hình và cách báo kết quả khởi chạy.

### 4.2. Ngữ cảnh khởi chạy

Một ngữ cảnh có thể gồm:

| Thành phần | Ví dụ | Ảnh hưởng |
|---|---|---|
| **Định danh chương trình** | Tệp thực thi, module, ảnh triển khai hoặc mã cần chạy | Xác định tạo tác và cách nạp |
| **Tham số** | Đối số dòng lệnh, payload khởi tạo, tham số tác vụ | Chọn chế độ hoạt động và dữ liệu ban đầu |
| **Cấu hình/môi trường** | Biến môi trường, cấu hình runtime, tham số nền tảng | Ảnh hưởng hành vi và các phụ thuộc |
| **Thư mục hoặc namespace** | Thư mục làm việc, mount, namespace tài nguyên | Quyết định cách phân giải đường dẫn và tài nguyên |
| **Danh tính và quyền** | Người dùng dịch vụ, quyền truy cập, capability | Quyết định thao tác nào được phép |
| **Giới hạn** | CPU, bộ nhớ, số luồng, thời gian, số tác vụ | Giới hạn phạm vi tiêu thụ tài nguyên |
| **Kênh giao tiếp** | Standard input/output, socket, handle, cổng thông báo | Cho phép tương tác với bên gọi và môi trường |

Hai lần chạy cùng một tạo tác có thể có hành vi khác nhau nếu ngữ cảnh khác nhau. Vì vậy, khi điều tra lỗi khởi động, chỉ ghi tên chương trình và phiên bản là chưa đủ; cần hiểu các tham số và điều kiện môi trường liên quan.

### 4.3. Tạo tiến trình hay kích hoạt một phiên?

Trên hệ điều hành có mô hình tiến trình, yêu cầu có thể tạo một tiến trình với không gian địa chỉ và tài nguyên riêng. Nhưng không phải mọi môi trường đều tạo tiến trình mới:

- Một runtime máy chủ có thể nhận nhiều yêu cầu trong cùng một tiến trình.
- Một VM có thể tạo một phiên thực thi hoặc một tác vụ logic mới.
- Một trình duyệt có thể nạp một module vào ngữ cảnh đã tồn tại.
- Một hệ thống nhúng có thể chuyển từ mã khởi động sang chương trình chính trong cùng không gian thực thi.

Do đó, cần phân biệt **vòng đời tiến trình**, **vòng đời runtime** và **vòng đời một phiên/tác vụ ứng dụng**.

## 5. Nạp ảnh chương trình, module và các phụ thuộc

### 5.1. Nạp mã là gì?

Nạp mã là quá trình làm cho biểu diễn chương trình sẵn có trong một môi trường có thể được thực thi. Tùy loại phần mềm, mã cần nạp có thể là:

- Ảnh thực thi chứa mã máy và dữ liệu.
- Thư viện hoặc module có thể liên kết với chương trình.
- Bytecode cho một máy ảo.
- Tệp hoặc gói mã được interpreter phân tích.
- Module được tải động sau khi ứng dụng đã chạy.
- Firmware hoặc vùng mã được nạp vào bộ nhớ của thiết bị.

Không nên đồng nhất **nạp mã** với **đọc toàn bộ tệp vào RAM**. Một số môi trường ánh xạ vùng tệp vào không gian địa chỉ và chỉ đưa trang cần dùng vào bộ nhớ khi truy cập; một số runtime chỉ phân tích/nạp module khi có yêu cầu.

### 5.2. Nạp ảnh thực thi trong môi trường có hệ điều hành

Ở mức khái niệm, một loader có thể:

1. Kiểm tra định dạng và kiến trúc mà môi trường hỗ trợ.
2. Tạo hoặc chuẩn bị không gian địa chỉ cho phiên thực thi.
3. Ánh xạ các vùng mã, dữ liệu và vùng cần thiết khác.
4. Thiết lập dữ liệu ban đầu, vùng nhớ không khởi tạo bằng dữ liệu tệp theo quy tắc định dạng.
5. Chuẩn bị stack ban đầu, tham số và môi trường.
6. Chuyển đến điểm vào theo giao ước của ảnh thực thi.

Chi tiết phụ thuộc hệ điều hành, định dạng tạo tác và kiến trúc. Loader có thể không tự thực hiện mọi bước; một số việc thuộc kernel, dynamic loader hoặc runtime khởi động.

### 5.3. Module và thư viện phụ thuộc

Chương trình thường sử dụng thành phần được cung cấp ở nơi khác. Khi liên kết, hệ thống phải xác định tham chiếu đến hàm hoặc dữ liệu được giải quyết ra sao.

~~~mermaid
flowchart TD
    APP["Chương trình chính"] --> DEP1["Module A"]
    APP --> DEP2["Module B"]
    DEP1 --> DEP3["Module dùng chung C"]
    DEP2 --> DEP3
    DEP3 --> DEP4["Dịch vụ / thư viện nền"]
~~~

Các phụ thuộc tạo thành đồ thị, không nhất thiết là một danh sách tuyến tính. Một số điểm cần xác định:

- Phụ thuộc được đóng gói cùng chương trình hay tìm trong môi trường?
- Phiên bản nào được chọn nếu có nhiều bản cùng tên?
- Một tham chiếu được liên kết trước khi chạy hay khi lần đầu sử dụng?
- Module có phụ thuộc vòng hay khởi tạo lẫn nhau không?
- Thành phần có tương thích về giao ước nhị phân, dữ liệu và phiên bản không?

**Liên kết sớm** (*eager binding*) có thể phát hiện thiếu phụ thuộc trước khi ứng dụng bắt đầu. **Liên kết lười** (*lazy binding*) có thể trì hoãn công việc đến lần gọi đầu tiên; khi đó lỗi có thể xuất hiện muộn hơn, ngay giữa một yêu cầu.

### 5.4. Liên kết không chỉ là tìm tệp

Một module tìm thấy trên đĩa chưa chắc dùng được. Môi trường còn có thể phải:

- Xác định symbol hoặc tên thành phần cần liên kết.
- Điều chỉnh tham chiếu theo vị trí nạp (*relocation*).
- Kiểm tra kiến trúc, giao ước gọi, cấu trúc dữ liệu và phiên bản.
- Thiết lập quyền truy cập và chính sách nạp.
- Đăng ký vùng mã, metadata hoặc bộ xử lý cần thiết.

Lỗi liên kết thường biểu hiện thành thiếu symbol, sai phiên bản, không tương thích định dạng hoặc không thể nạp thành phần. Đây là nhóm lỗi khác với lỗi logic xảy ra sau khi mã ứng dụng đã chạy.

## 6. Thiết lập runtime system

Sau khi có biểu diễn chương trình và các thành phần nền cần thiết, môi trường có thể cần khởi tạo runtime system. Đây là tập hợp cơ chế giúp chương trình hoạt động theo mô hình thực thi của nó.

### 6.1. Những cơ chế có thể được chuẩn bị

| Cơ chế | Việc chuẩn bị có thể gồm | Không phải mọi chương trình đều cần |
|---|---|---|
| **Bộ nhớ** | Bộ cấp phát, heap, vùng nhớ theo phiên, metadata đối tượng | Một heap động lớn hoặc một kiểu quản lý cố định |
| **Stack và lời gọi** | Stack ban đầu, quy ước khung gọi, vùng lưu trạng thái | Một stack riêng cho từng tác vụ trong mọi mô hình |
| **Luồng/tác vụ** | Luồng nền, scheduler, executor hoặc hàng đợi công việc | Nhiều luồng hệ điều hành |
| **Quản lý bộ nhớ tự động** | Cấu trúc theo dõi đối tượng, bộ thu gom hoặc bộ đếm tham chiếu | Garbage collector |
| **Xử lý lỗi** | Bộ xử lý ngoại lệ, cơ chế báo lỗi, chính sách hủy | Ngoại lệ theo một cú pháp cụ thể |
| **I/O và sự kiện** | Bộ điều phối I/O, event loop, handle hoặc callback | Event loop hoặc mô hình bất đồng bộ |
| **Tải module** | Bảng module, cache, bộ phân giải symbol | Tải động sau khởi động |
| **Quan sát** | Log, trace, profiler hook, bộ đếm và định danh phiên | Ghi trace chi tiết trong mọi môi trường |

Đừng biến danh sách này thành checklist bắt buộc. Một công cụ chạy một lần có thể chỉ cần một stack và một ít bộ nhớ; một máy chủ lâu dài có thể cần scheduler, connection pool và cơ chế giám sát; một bộ điều khiển nhúng có thể dùng vùng nhớ tĩnh và không có hệ điều hành đầy đủ.

### 6.2. Runtime bootstrap

**Bootstrap** là phần khởi tạo đủ sớm để các dịch vụ runtime khác có thể hoạt động. Một trình tự khái niệm:

~~~mermaid
flowchart TD
    A["Điểm vào của môi trường/loader"] --> B["Thiết lập trạng thái nền"]
    B --> C["Khởi tạo bộ nhớ và dữ liệu runtime"]
    C --> D["Thiết lập luồng/tác vụ cần thiết"]
    D --> E["Đăng ký xử lý lỗi và cơ chế hệ thống"]
    E --> F["Nạp hoặc khởi tạo thành phần runtime còn lại"]
    F --> G["Cho phép gọi mã khởi tạo ứng dụng"]
~~~

Thứ tự thực tế phụ thuộc vào các phụ thuộc. Ví dụ, nếu bộ ghi log cần bộ cấp phát, bộ cấp phát phải sẵn sàng trước khi log được khởi tạo. Nếu runtime hỗ trợ nhiều luồng, trạng thái dùng chung phải được thiết lập an toàn trước khi các luồng nền bắt đầu truy cập.

### 6.3. Mã khởi động không phải logic nghiệp vụ

Mã bootstrap có thể là mã do loader, thư viện nền, runtime hoặc nền tảng cung cấp. Nó chuẩn bị điều kiện để ứng dụng chạy, nhưng không nhất thiết xử lý công việc người dùng yêu cầu.

Vì vậy, khi stack trace dừng trong một hàm khởi động hoặc module nền, không thể vội kết luận logic nghiệp vụ đã bắt đầu. Hãy xác định thành phần sở hữu khung gọi và bước khởi động đang diễn ra.

## 7. Khởi tạo dịch vụ và tài nguyên ứng dụng

Sau bootstrap, ứng dụng cần chuẩn bị các thành phần thuộc chức năng của nó. Ví dụ: đọc cấu hình, tạo cache, mở kết nối lưu trữ, đăng ký bộ xử lý, nạp mô hình dữ liệu, kiểm tra khả năng truy cập hệ thống ngoài.

### 7.1. Khởi tạo theo đồ thị phụ thuộc

Giả sử một dịch vụ báo cáo có các thành phần:

~~~mermaid
flowchart TD
    CFG["Cấu hình"] --> LOG["Log"]
    CFG --> DB["Kết nối dữ liệu"]
    LOG --> JOB["Bộ xử lý công việc"]
    DB --> JOB
    CFG --> HTTP["Bộ tiếp nhận yêu cầu"]
    JOB --> HTTP
    HTTP --> READY["Sẵn sàng nhận yêu cầu"]
~~~

Mô hình này cho thấy một số quan hệ thứ tự:

- Thành phần cần cấu hình phải chờ cấu hình được đọc và kiểm tra.
- Bộ xử lý công việc phải chờ những dịch vụ dữ liệu mà nó dùng.
- Bộ tiếp nhận yêu cầu chỉ nên mở trạng thái phục vụ khi các phụ thuộc bắt buộc đã sẵn sàng.

Không nhất thiết phải khởi tạo mọi thứ tuần tự. Các nhánh độc lập có thể khởi tạo song song nếu việc đó an toàn và có cơ chế tổng hợp kết quả.

### 7.2. Phân loại phụ thuộc

| Loại phụ thuộc | Câu hỏi | Cách xử lý thường gặp |
|---|---|---|
| **Bắt buộc** | Thiếu thành phần thì chức năng chính có hoạt động đúng không? | Chặn readiness hoặc thất bại khởi động |
| **Tùy chọn** | Có thể tắt chức năng liên quan khi thành phần không có không? | Khởi tạo có điều kiện, ghi nhận tính năng bị giảm |
| **Có thể trì hoãn** | Có thể chỉ tạo khi lần đầu dùng không? | Khởi tạo lười, quản lý lỗi ở thời điểm sử dụng |
| **Có thể thử lại** | Lỗi có thể tạm thời do mạng hoặc tài nguyên không? | Retry có giới hạn, backoff và deadline |
| **Nội bộ** | Thành phần nào chịu trách nhiệm và ai sở hữu vòng đời? | Khởi tạo/đóng theo quan hệ phụ thuộc |

Retry không phải giải pháp chung cho mọi lỗi. Sai cấu hình, thiếu quyền hoặc không tương thích phiên bản thường không tự biến mất nếu lặp lại liên tục. Cần phân biệt lỗi tạm thời với lỗi không thể phục hồi trong điều kiện hiện tại.

### 7.3. Thứ tự, tính an toàn và khả năng lặp

Khởi tạo có thể tạo tác dụng phụ: mở tệp, cấp cổng, đăng ký handler, tạo bảng dữ liệu hoặc gửi thông điệp. Vì thế, một thiết kế tốt cần xác định:

- Thành phần nào sở hữu tài nguyên và có trách nhiệm đóng?
- Nếu bước thứ ba thất bại sau khi hai bước đầu thành công, hai bước đầu được hoàn tác hay giữ lại?
- Khởi tạo có thể được gọi lại không? Nếu có, có tạo trùng kết nối hoặc đăng ký handler không?
- Các nhánh song song có chia sẻ trạng thái đang khởi tạo không?
- Có timeout/deadline để tránh chờ vô hạn không?

**Idempotent initialization** là khả năng lặp thao tác khởi tạo mà không tạo ra tác dụng phụ trùng lặp ngoài dự kiến. Không phải mọi thao tác khởi tạo đều có thể idempotent; nếu không thể, cần quản lý trạng thái và quyền sở hữu rõ ràng.

### 7.4. Cấu hình và xác thực điều kiện môi trường

Đọc được một tệp cấu hình chưa có nghĩa cấu hình hợp lệ. Ứng dụng có thể cần kiểm tra:

- Giá trị bắt buộc có tồn tại và đúng kiểu không?
- Các giá trị có mâu thuẫn hoặc nằm ngoài giới hạn cho phép không?
- Tài nguyên được tham chiếu có truy cập được bằng quyền hiện tại không?
- Dịch vụ ngoài có tương thích với giao thức/phiên bản không?
- Các thông tin nhạy cảm được lấy từ nguồn phù hợp và không bị ghi vào log không?

Nên phát hiện lỗi cấu hình sớm, báo rõ tên mục và điều kiện sai, đồng thời tránh in giá trị bí mật ra thông báo lỗi.

## 8. Điểm vào và chuyển quyền cho mã ứng dụng

Đây là phần trọng tâm của bài: **loader, runtime và ứng dụng có thể có những điểm vào khác nhau**.

### 8.1. Ba lớp điểm vào

| Lớp | Ai gọi? | Mục tiêu |
|---|---|---|
| **Điểm vào loader/nền tảng** | Hệ điều hành, firmware, host hoặc bộ điều phối | Bắt đầu nạp và thiết lập phiên thực thi |
| **Điểm vào runtime** | Loader hoặc host chuyển quyền cho runtime | Bootstrap và chuẩn bị mô hình thực thi |
| **Điểm vào ứng dụng** | Runtime/framework chuyển quyền cho ứng dụng | Bắt đầu logic ứng dụng hoặc đăng ký vòng xử lý công việc |

Trong một chương trình mã máy, điểm vào của ảnh thực thi có thể là một thủ tục khởi động nền trước khi gọi hàm logic chính. Trong một môi trường thông dịch, host có thể tạo interpreter rồi yêu cầu nó chạy module. Trong một ứng dụng chạy trong framework, framework có thể gọi một hàm khởi tạo hoặc callback thay vì chuyển quyền đến một hàm tên main.

Do đó, **điểm vào không nhất thiết là hàm main**. Tên và hình thức điểm vào là quy ước của nền tảng; điều quan trọng là ai gọi nó và các điều kiện đã được đảm bảo tại thời điểm đó.

### 8.2. Chuyển quyền không có nghĩa runtime biến mất

Khi runtime chuyển quyền cho mã ứng dụng, runtime vẫn có thể:

- Quản lý bộ nhớ và trạng thái đối tượng.
- Cung cấp dịch vụ I/O, lập lịch, xử lý lỗi hoặc đồng bộ.
- Tham gia mỗi lần ứng dụng gọi thư viện hay thực hiện thao tác hệ thống.
- Lấy lại quyền điều khiển khi ứng dụng trả về, phát sinh lỗi hoặc yêu cầu kết thúc.

Handoff là **chuyển trách nhiệm điều phối bước tiếp theo**, không phải runtime bị loại khỏi quá trình thực thi.

~~~mermaid
sequenceDiagram
    participant H as Host / hệ điều hành
    participant L as Loader
    participant R as Runtime
    participant A as Mã ứng dụng
    participant S as Dịch vụ nền
    H->>L: Yêu cầu nạp chương trình
    L->>L: Nạp mã và giải quyết phụ thuộc
    L->>R: Chuyển đến điểm vào runtime
    R->>R: Bootstrap
    R->>S: Khởi tạo dịch vụ cần thiết
    S-->>R: Dịch vụ sẵn sàng
    R->>A: Gọi điểm vào ứng dụng
    A->>R: Yêu cầu dịch vụ runtime
    R-->>A: Kết quả
    A-->>R: Trả kết quả / đăng ký vòng xử lý
    R-->>H: Trả trạng thái hoặc tiếp tục giữ phiên
~~~

Đường đi có thể khác tùy môi trường. Ví dụ, với một dịch vụ lâu dài, mã ứng dụng có thể đăng ký handler rồi trả quyền điều phối cho event loop; runtime tiếp tục hoạt động để gọi handler mỗi khi có sự kiện.

### 8.3. Handoff và hợp đồng khởi tạo

Trước khi gọi mã ứng dụng, runtime hoặc framework thường phải xác định hợp đồng:

- Tham số nào được truyền vào?
- Cấu hình và tài nguyên nào đã sẵn sàng?
- Lỗi khởi tạo được trả về bằng cách nào?
- Mã ứng dụng được phép tạo tác vụ nền hay đăng ký callback ở thời điểm nào?
- Thành phần nào chịu trách nhiệm dọn dẹp nếu điểm vào thất bại?

Một hợp đồng rõ ràng tránh trường hợp ứng dụng giả định một dịch vụ đã sẵn sàng trong khi runtime mới chỉ tạo đối tượng đại diện hoặc đang kết nối ở nền.

## 9. Sẵn sàng phục vụ khác với khởi tạo xong

Đối với phần mềm chạy lâu dài, khởi động thường có nhiều trạng thái hơn “đã chạy/chưa chạy”.

~~~mermaid
stateDiagram-v2
    [*] --> Created
    Created --> Loading
    Loading --> Initializing
    Initializing --> Ready
    Initializing --> Failed
    Loading --> Failed
    Ready --> Degraded
    Degraded --> Ready
    Ready --> Stopping
    Degraded --> Stopping
    Failed --> Stopping
    Stopping --> Stopped
    Stopped --> [*]
~~~

| Trạng thái | Ý nghĩa | Hành vi có thể phù hợp |
|---|---|---|
| **Created** | Phiên/tiến trình đã được tạo | Chưa nhận công việc |
| **Loading** | Đang nạp mã hoặc phụ thuộc | Báo tiến độ, chưa quảng bá readiness |
| **Initializing** | Đang chuẩn bị runtime và dịch vụ ứng dụng | Chỉ chạy các bước khởi tạo đã xác định |
| **Ready** | Đạt điều kiện nhận loại công việc đã công bố | Cho phép bộ điều phối gửi yêu cầu |
| **Degraded** | Một chức năng tùy chọn hoặc năng lực phụ bị suy giảm | Có thể tiếp tục phục vụ một phần theo chính sách |
| **Failed** | Không thể tiếp tục khởi tạo hoặc phục vụ an toàn | Báo lỗi và thực hiện chính sách phục hồi |
| **Stopping** | Đang ngừng nhận việc và thu dọn | Hoàn tất/hủy công việc đang chạy |
| **Stopped** | Phiên đã kết thúc | Không còn nhận công việc |

**Readiness** trả lời “có thể nhận công việc chưa?”, trong khi **liveness** thường trả lời “thành phần còn hoạt động hay không?”. Một dịch vụ có thể còn sống nhưng chưa sẵn sàng vì đang nạp dữ liệu; cũng có thể đang sẵn sàng nhưng một năng lực tùy chọn đã suy giảm.

Điều kiện readiness cần gắn với loại công việc. Ví dụ, một máy chủ có thể sẵn sàng nhận yêu cầu đọc nhưng chưa sẵn sàng xử lý yêu cầu ghi nếu kho dữ liệu chưa hoàn tất khởi tạo.

## 10. Những biến thể của quá trình nạp và chuyển quyền

Không nên dùng quy trình của một chương trình mã máy trên máy tính để áp cho mọi runtime.

| Mô hình môi trường | Mã được nạp | Điểm chuyển quyền tiêu biểu | Đặc điểm đáng chú ý |
|---|---|---|---|
| **Ứng dụng mã máy độc lập** | Ảnh thực thi và thư viện phụ thuộc | Loader → thủ tục khởi động → điểm vào ứng dụng | Có thể thiết lập không gian địa chỉ, relocation và tham số ban đầu |
| **Interpreter** | Interpreter trước, sau đó là nguồn/module cần chạy | Host → interpreter → module/đoạn mã ứng dụng | Phân tích có thể xảy ra trước hoặc trong khi chạy |
| **VM bytecode** | VM và bytecode/module | Host → VM bootstrap → entry của module | Có thể kiểm tra bytecode, tạo khung gọi ảo và nạp module lười |
| **Ứng dụng framework** | Host/runtime/framework và cấu hình | Framework → hàm khởi tạo hoặc callback ứng dụng | Framework có thể giữ vòng lặp điều phối sau khi hàm khởi tạo trả về |
| **Dịch vụ được điều phối** | Image/container hoặc gói triển khai | Bộ điều phối → runtime của container/tác vụ → entry process | Còn phụ thuộc mount, secret/config, health check và mạng |
| **Hàm theo yêu cầu (serverless)** | Runtime nền và gói handler | Nền tảng → runtime → handler | Một runtime có thể được tái sử dụng cho nhiều lần gọi |
| **Firmware/nhúng** | Vùng mã trong bộ nhớ hoặc mã được nạp từ thiết bị lưu trữ | Mã khởi động → khởi tạo phần cứng → chương trình chính | Có thể không có tiến trình, dynamic loader hay hệ điều hành đầy đủ |

### 10.1. Runtime được tái sử dụng

Một số nền tảng không tạo runtime mới cho từng yêu cầu. Runtime có thể khởi tạo một lần, sau đó nạp nhiều module, gọi nhiều handler hoặc phục vụ nhiều phiên. Khi đó cần phân biệt:

- **Cold start:** phải tạo và chuẩn bị runtime mới.
- **Warm start/warm invocation:** dùng lại runtime hoặc tài nguyên đã chuẩn bị.
- **Per-request initialization:** phần khởi tạo lặp cho từng yêu cầu.
- **One-time initialization:** phần khởi tạo chỉ thực hiện một lần trong vòng đời runtime.

Không được giả định trạng thái toàn cục hoặc cache được làm mới giữa các yêu cầu nếu runtime được tái sử dụng. Tương tự, cũng không nên giả định runtime sẽ tồn tại đủ lâu để dựa vào dữ liệu trong bộ nhớ.

### 10.2. Khởi tạo lười và tải động

Một module có thể chỉ được nạp khi tính năng tương ứng được gọi. Điều này giảm công việc lúc khởi động nhưng chuyển một phần lỗi và độ trễ sang thời điểm sử dụng. Với đường đi này, cần ghi nhận module nào đã được nạp, ai yêu cầu nạp và phiên bản được chọn.

## 11. Lỗi khởi động và cách khoanh vùng

Lỗi xuất hiện trước khi ứng dụng sẵn sàng có thể đến từ nhiều tầng. Hãy tìm **ranh giới cuối cùng đã hoàn tất thành công**.

| Tầng | Ví dụ lỗi | Dấu hiệu cần tìm |
|---|---|---|
| Yêu cầu khởi chạy | Sai tham số, thiếu quyền tạo phiên | Lỗi từ bộ gọi hoặc bộ điều phối |
| Nạp ảnh/mã | Sai định dạng, sai kiến trúc, thiếu tệp mã | Loader không thể nhận dạng hoặc ánh xạ tạo tác |
| Phụ thuộc/liên kết | Thiếu module, sai phiên bản, symbol không tồn tại | Lỗi resolve/link/bind |
| Bootstrap runtime | Không đủ bộ nhớ, lỗi khởi tạo luồng hoặc bộ cấp phát | Runtime chưa chuyển đến bước khởi tạo ứng dụng |
| Cấu hình | Thiếu giá trị bắt buộc, sai kiểu hoặc mâu thuẫn | Lỗi xác thực cấu hình |
| Dịch vụ ứng dụng | Không kết nối được kho dữ liệu hoặc tài nguyên bắt buộc | Log từ thành phần đang khởi tạo |
| Handoff/entry | Sai hợp đồng gọi, lỗi trong callback/entry | Stack trace bắt đầu từ điểm vào ứng dụng |
| Readiness | Health check thất bại hoặc chưa đạt điều kiện | Phiên tồn tại nhưng chưa được quảng bá sẵn sàng |

### Quy trình điều tra

1. Ghi **thời điểm bắt đầu**, định danh phiên, tạo tác/phiên bản, tham số và môi trường.
2. Xác định trạng thái cuối cùng đã đạt: loading, linking, runtime bootstrap, application initialization hay readiness.
3. Tìm log/trace đầu tiên báo lỗi; lỗi cuối cùng đôi khi chỉ là hậu quả của một lỗi trước đó.
4. Kiểm tra phụ thuộc bắt buộc và phiên bản thực sự được nạp.
5. Phân biệt lỗi tạm thời với lỗi cấu hình/quyền/không tương thích.
6. Nếu thử lại, ghi rõ số lần, thời gian chờ và điều kiện thay đổi.
7. Sau khi sửa, xác nhận ứng dụng thật sự đạt readiness và xử lý được một công việc kiểm tra.

Không nên chỉ dựa vào mã thoát cuối cùng. Một bộ giám sát có thể ghi nhận tiến trình kết thúc do loader, runtime hoặc ứng dụng; ý nghĩa của mã thoát và log cần được đối chiếu với tầng phát sinh.

## 12. Kết thúc và thu hồi tài nguyên

Vòng đời không dừng ở handoff. Khi ứng dụng hoàn tất hoặc nhận yêu cầu dừng, runtime và ứng dụng có thể cần phối hợp:

1. Ngừng nhận công việc mới.
2. Cho công việc đang chạy hoàn tất trong thời hạn cho phép.
3. Hủy hoặc đánh dấu công việc còn lại theo chính sách.
4. Đóng kết nối, flush dữ liệu, lưu trạng thái cần thiết.
5. Giải phóng tài nguyên và dừng luồng/tác vụ nền.
6. Trả trạng thái kết thúc cho host hoặc hệ điều phối.

~~~mermaid
flowchart TD
    A["Đang phục vụ"] --> B["Nhận yêu cầu dừng"]
    B --> C["Ngừng nhận việc mới"]
    C --> D["Drain / hoàn tất công việc đang chạy"]
    D --> E{"Còn việc hoặc hết deadline?"}
    E -->|Còn thời gian| D
    E -->|Hoàn tất / hết hạn| F["Đóng dịch vụ và tài nguyên"]
    F --> G["Trả trạng thái kết thúc"]
~~~

Nếu bị dừng cưỡng bức, các bước thu dọn có thể không chạy. Vì vậy, tài nguyên và dữ liệu quan trọng cần có cơ chế bảo vệ phù hợp với khả năng mất tiến trình đột ngột; không dựa hoàn toàn vào một hàm cleanup cuối cùng.

## 13. Tình huống phân tích: dịch vụ khởi động nhưng chưa nhận được yêu cầu

Giả sử một dịch vụ báo rằng tiến trình đã tồn tại, log có dòng “runtime started”, nhưng bộ cân bằng tải chưa gửi yêu cầu đến.

Đừng kết luận ngay rằng dịch vụ bị lỗi mạng. Hãy đặt các giả thuyết theo từng tầng:

| Giả thuyết | Dữ liệu cần kiểm tra | Điều có thể kết luận |
|---|---|---|
| Mã và runtime đã nạp nhưng cấu hình ứng dụng chưa hợp lệ | Log xác thực cấu hình, trạng thái khởi tạo | Tiến trình sống nhưng chưa hoàn thành application initialization |
| Dịch vụ dữ liệu bắt buộc chưa sẵn sàng | Trạng thái kết nối, retry, deadline | Một phụ thuộc bắt buộc đang chặn readiness |
| Ứng dụng đã khởi tạo nhưng chưa đăng ký handler/cổng | Log entry, trạng thái listener/route | Handoff hoặc bước đăng ký phục vụ chưa hoàn tất |
| Health check dùng sai điều kiện | Định nghĩa readiness/liveness và phản hồi probe | Cơ chế điều phối có thể đánh giá sai trạng thái |
| Chỉ một chức năng tùy chọn bị lỗi | Phân loại phụ thuộc và năng lực phục vụ | Có thể là trạng thái degraded thay vì không sẵn sàng hoàn toàn |

Một trình tự log minh họa:

~~~text
10:00:00 launch requested
10:00:01 executable and modules loaded
10:00:02 runtime bootstrap complete
10:00:03 configuration validated
10:00:04 data service connection pending
10:00:09 data service connection failed: timeout
10:00:09 readiness = false
~~~

Từ dấu vết này, có thể nói runtime bootstrap đã hoàn tất, nhưng dịch vụ dữ liệu bắt buộc chưa sẵn sàng và readiness vẫn false. Chưa có bằng chứng rằng mã xử lý yêu cầu đã được gọi. Bước tiếp theo là kiểm tra địa chỉ dịch vụ, khả năng kết nối, quyền và deadline; sau đó xác nhận quy tắc retry có giới hạn.

## 14. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu chính xác hơn |
|---|---|
| “Nạp xong tệp là chương trình chạy được.” | Còn có thể cần liên kết, thiết lập runtime, cấu hình và khởi tạo dịch vụ. |
| “Loader luôn là một thành phần của hệ điều hành.” | Có loader của hệ điều hành, VM, framework, host hoặc ứng dụng. |
| “Điểm vào luôn là main.” | Tên và lớp điểm vào tùy môi trường; main chỉ là một quy ước thường gặp. |
| “Runtime bootstrap và application initialization là một.” | Một bên chuẩn bị cơ chế thực thi; bên kia chuẩn bị chức năng và tài nguyên ứng dụng, dù ranh giới triển khai có thể đan xen. |
| “Runtime chuyển quyền thì không còn tham gia.” | Runtime vẫn cung cấp dịch vụ, lập lịch, quản lý trạng thái và nhận quyền lại khi cần. |
| “Tiến trình đang chạy nghĩa là dịch vụ đã sẵn sàng.” | Tiến trình có thể còn đang nạp, khởi tạo hoặc chờ phụ thuộc. |
| “Cứ retry mọi lỗi khởi động.” | Lỗi cấu hình, quyền và không tương thích thường cần sửa điều kiện; retry vô hạn có thể làm tình hình xấu hơn. |
| “Khởi tạo song song luôn nhanh và an toàn.” | Cần kiểm tra phụ thuộc, trạng thái dùng chung, thứ tự và cleanup khi một nhánh thất bại. |
| “Mỗi yêu cầu đều có runtime mới.” | Một số nền tảng tái sử dụng runtime hoặc tiến trình cho nhiều yêu cầu. |
| “Hàm cleanup luôn được gọi khi chương trình dừng.” | Dừng cưỡng bức hoặc sự cố có thể bỏ qua cleanup; dữ liệu quan trọng cần cơ chế bền vững hơn. |

## 15. Bài tập vận dụng

### Bài 1 — Phân loại các giai đoạn

Với các sự kiện sau, hãy xếp chúng vào nhóm **launch, loading/linking, runtime bootstrap, application initialization, handoff, readiness**:

- A. Loader tìm và nạp module phụ thuộc.
- B. Runtime tạo bộ cấp phát và thiết lập scheduler.
- C. Ứng dụng đọc cấu hình và xác minh kết nối dữ liệu.
- D. Host yêu cầu tạo phiên thực thi.
- E. Framework gọi hàm khởi tạo ứng dụng.
- F. Bộ điều phối bắt đầu gửi yêu cầu vì readiness đã đạt.

**Đáp án định hướng:** D → A → B → C → E → F. Thứ tự có thể thay đổi ở hệ thống cụ thể; mục tiêu là nhận diện trách nhiệm của từng sự kiện.

### Bài 2 — Vẽ đồ thị phụ thuộc

Một ứng dụng có các thành phần: cấu hình, log, kho dữ liệu, bộ xử lý tác vụ và HTTP listener. Hãy:

1. Vẽ đồ thị phụ thuộc.
2. Chỉ ra thành phần nào có thể khởi tạo song song.
3. Xác định điều kiện tối thiểu để mở listener.
4. Mô tả cách thu dọn nếu kho dữ liệu khởi tạo thành công nhưng listener thất bại.

### Bài 3 — Phân biệt entry point và handoff

Một runtime gọi hàm khởi tạo ứng dụng. Hàm này đăng ký ba handler, sau đó trả về ngay; runtime tiếp tục chạy event loop để gọi các handler khi có sự kiện.

- Handoff xảy ra ở thời điểm nào?
- Việc hàm khởi tạo trả về có đồng nghĩa chương trình kết thúc không?
- Ai điều phối công việc tiếp theo?
- Runtime có thể lấy lại quyền điều khiển trong những tình huống nào?

**Đáp án định hướng:** Handoff có thể được xem là hoàn tất khi ứng dụng đăng ký xong các handler theo hợp đồng và trả quyền điều phối cho runtime. Hàm khởi tạo trả về không đồng nghĩa runtime kết thúc; event loop tiếp tục điều phối.

### Bài 4 — Điều tra readiness thất bại

Một tiến trình được tạo thành công, module đã nạp, runtime bootstrap hoàn tất nhưng health check vẫn thất bại. Hãy viết một trình tự điều tra tối thiểu gồm log khởi tạo ứng dụng, phụ thuộc bắt buộc, listener/handler, điều kiện readiness và lỗi đầu tiên theo thời gian.

Không kết luận lỗi nằm ở mạng chỉ từ việc health check thất bại; hãy nêu bằng chứng cần có để phân biệt lỗi mạng với lỗi cấu hình hoặc lỗi ứng dụng.

### Bài 5 — Cold start và runtime tái sử dụng

Một nền tảng có hai chế độ:

- Chế độ A: mỗi yêu cầu tạo runtime mới.
- Chế độ B: runtime được khởi tạo một lần và xử lý nhiều yêu cầu.

Hãy so sánh chi phí khởi động, cách lưu cache, trạng thái dùng chung, khả năng rò rỉ tài nguyên giữa các yêu cầu và cách cô lập lỗi. Nêu những dữ liệu cần đo trước khi kết luận chế độ nào phù hợp hơn.

## 16. Checklist khảo sát vòng đời khởi động

Khi gặp một chương trình hoặc phần mềm mới, hãy lần theo các câu hỏi:

1. **Ai yêu cầu khởi chạy?** Tham số, quyền, giới hạn và môi trường ban đầu là gì?
2. **Có tạo tiến trình/phiên mới không?** Vòng đời nào đang được quản lý?
3. **Mã nào được nạp?** Ảnh thực thi, module, bytecode, AST hay mã được tạo động?
4. **Phụ thuộc được giải quyết khi nào?** Eager hay lazy, phiên bản và symbol được chọn ra sao?
5. **Runtime bootstrap thiết lập gì?** Bộ nhớ, luồng, scheduler, xử lý lỗi, I/O và quan sát?
6. **Dịch vụ ứng dụng phụ thuộc nhau thế nào?** Cái nào bắt buộc, tùy chọn, có thể retry hoặc trì hoãn?
7. **Điểm vào thuộc lớp nào?** Loader, runtime hay ứng dụng?
8. **Handoff có hợp đồng gì?** Tham số, tài nguyên, lỗi và quyền điều phối được chuyển ra sao?
9. **Readiness được xác định bằng gì?** Tiến trình sống và ứng dụng sẵn sàng có được phân biệt không?
10. **Khi lỗi hoặc dừng, ai thu dọn?** Có deadline, rollback, retry và xử lý dừng cưỡng bức không?

Quá trình **nạp mã → thiết lập runtime → khởi tạo dịch vụ → chuyển quyền cho ứng dụng** là một chuỗi trách nhiệm, có thể được phân tán qua nhiều lớp và nhiều thành phần. Khi nhận diện được đầu vào, đầu ra, phụ thuộc và điều kiện bàn giao của từng lớp, bạn có thể giải thích vòng đời khởi động của phần mềm mà không cần dựa vào một ngôn ngữ lập trình cụ thể.
