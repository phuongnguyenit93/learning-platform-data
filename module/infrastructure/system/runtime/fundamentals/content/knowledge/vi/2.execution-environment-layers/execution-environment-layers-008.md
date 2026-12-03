# Máy cục bộ, môi trường nhúng và môi trường thực thi từ xa

## 1. Môi trường thực thi nằm ở đâu?

Một chương trình chỉ tạo ra kết quả khi có nơi thực sự **thực thi lệnh và cấp tài nguyên cho nó**. Nơi đó có thể là máy tính của người dùng, bộ điều khiển gắn trong thiết bị, hoặc máy chủ ở một địa điểm khác. Những nơi này có cách khởi động, giới hạn tài nguyên, khả năng giao tiếp và cách quản lý khác nhau; vì thế cùng một chức năng phần mềm có thể cần cách triển khai khác nhau.

Trong module **RUNTIME_FUNDAMENTALS — Tìm hiểu runtime độc lập với ngôn ngữ lập trình**, *runtime* chỉ **các cơ chế và môi trường phục vụ việc thực thi chương trình, phần mềm nói chung**. Nó không mặc định là bộ thực thi của một ngôn ngữ cụ thể. Một môi trường thực thi có thể chứa phần cứng, firmware, hệ điều hành, thư viện thực thi, bộ nạp, bộ thực thi mã, cấu hình, tài nguyên và các dịch vụ phụ thuộc; không phải hệ thống nào cũng có đủ mọi thành phần ấy.

Chủ đề **Các lớp môi trường** trong bài này tập trung vào ba hoàn cảnh phổ biến:

- **Máy cục bộ (local machine):** chương trình chạy trên máy tính hoặc thiết bị đang được xét tại chỗ, thường do người dùng hay người vận hành trực tiếp quản lý.
- **Môi trường nhúng (embedded environment):** chương trình chạy trong thiết bị chuyên dụng và tương tác với phần cứng hoặc chức năng điều khiển của thiết bị đó.
- **Môi trường thực thi từ xa (remote execution environment):** chương trình chạy trên máy hoặc nền tảng khác với nơi người dùng/thiết bị điều khiển gửi yêu cầu hay thao tác quản trị, thường truy cập qua mạng.

Đây là **ba góc nhìn về vị trí và đặc tính vận hành**, không phải ba loại runtime hoàn toàn tách biệt. Thiết bị nhúng có thể đặt ngay cạnh người dùng hoặc được quản lý từ xa; một máy tính cục bộ cũng có thể chạy container hoặc máy ảo; máy chủ từ xa cũng có thể là phần cứng chuyên dụng.

### Phân biệt nơi điều khiển với nơi thực sự chạy

Hãy hỏi: **CPU nào đang xử lý mã của chương trình? Bộ nhớ và tài nguyên nào đang chứa trạng thái chạy?** Trả lời hai câu hỏi này thường chính xác hơn việc nhìn vào vị trí màn hình hoặc nơi chứa mã nguồn.

Ví dụ, khi dùng máy tính cá nhân mở ứng dụng web:

- Giao diện và phần logic phía trình duyệt thực thi **cục bộ** trong máy người dùng.
- Máy chủ xử lý yêu cầu và truy vấn cơ sở dữ liệu có thể thực thi **từ xa**.
- Mã được tải từ một máy chủ không khiến mọi mã tải về trở thành “chạy từ xa”.

Ngược lại, khi người vận hành gõ lệnh từ laptop để điều khiển chương trình đang chạy trên một máy chủ, phần xử lý chính vẫn diễn ra **ở máy chủ**. **Nơi gửi lệnh, nơi lưu tệp mã và nơi thực thi** là ba vị trí cần phân biệt.

## 2. Các lớp thường gặp trong mỗi môi trường

Ở mức khái quát, một chương trình có logic ứng dụng và những cơ chế hỗ trợ thực thi; bên dưới có thể là hệ điều hành, firmware và cuối cùng là phần cứng. Một tác vụ có thể yêu cầu dịch vụ của thành phần khác thay vì tự thực hiện mọi thao tác.

~~~mermaid
flowchart TB
    subgraph L["Máy cục bộ"]
        LA["Ứng dụng cục bộ"] --> LR["Runtime / thư viện nếu cần"]
        LR --> LO["Hệ điều hành"]
        LO --> LH["CPU, RAM, thiết bị"]
    end
    subgraph E["Thiết bị nhúng"]
        EA["Logic điều khiển / ứng dụng"] --> ER["Mã khởi tạo, thư viện, runtime nếu có"]
        ER --> EO["Firmware / RTOS / OS nếu có"]
        EO --> EH["Vi điều khiển, bộ nhớ, cảm biến, cơ cấu chấp hành"]
    end
    subgraph R["Máy hoặc nền tảng từ xa"]
        RA["Dịch vụ / tác vụ được triển khai"] --> RR["Runtime / thư viện nếu cần"]
        RR --> RO["Hệ điều hành và cơ chế quản lý tài nguyên"]
        RO --> RH["CPU, RAM, lưu trữ, mạng"]
    end
~~~

Sơ đồ là **mô hình trách nhiệm**, không phải chuỗi lời gọi bắt buộc. CPU có thể trực tiếp thực thi lệnh của ứng dụng và runtime; ứng dụng có thể gọi API hệ điều hành mà không đi qua một bộ thực thi trung gian; thiết bị nhúng có thể chạy *bare-metal* và không có hệ điều hành. Trên nền tảng từ xa, còn có thể xuất hiện máy ảo, container, bộ điều phối và dịch vụ quản lý do nhà cung cấp vận hành.

Để xác định đúng môi trường, nên xem ít nhất năm thuộc tính:

| Thuộc tính | Câu hỏi cần trả lời |
| --- | --- |
| **Vị trí thực thi** | Lệnh ứng dụng chạy trên thiết bị nào và do ai sở hữu/quản lý? |
| **Lớp nền** | Có hệ điều hành đầy đủ, hệ điều hành thời gian thực (RTOS), firmware, máy ảo hay cơ chế cách ly nào? |
| **Tài nguyên** | CPU, RAM, lưu trữ, nguồn điện và thiết bị I/O được cấp như thế nào? |
| **Liên lạc** | Có cần mạng để thực hiện chức năng chính không? Mất kết nối thì điều gì xảy ra? |
| **Vòng đời** | Ai khởi động, cập nhật, giám sát, phục hồi và kết thúc chương trình? |

## 3. Chạy chương trình trên máy cục bộ

**Máy cục bộ** thường là laptop, máy tính để bàn hoặc máy trạm đang được người dùng sử dụng hay vận hành trực tiếp. Chương trình có thể chạy như một tiến trình do hệ điều hành tạo, một ứng dụng bên trong trình duyệt, hoặc mã nằm trong máy ảo/container chạy trên chính máy ấy.

### 3.1. Đường đi từ khởi động đến hoạt động

Một trình tự điển hình trên hệ điều hành đa nhiệm:

1. Người dùng hoặc công cụ tự động yêu cầu mở chương trình.
2. Hệ điều hành tạo tiến trình, thiết lập không gian địa chỉ và các quyền cần thiết.
3. Bộ nạp, thư viện khởi động hoặc runtime (nếu kiến trúc yêu cầu) chuẩn bị mã và trạng thái thực thi.
4. Ứng dụng xử lý dữ liệu, giao tiếp giao diện người dùng hoặc gọi các dịch vụ hệ thống.
5. Khi chương trình kết thúc, phần tài nguyên do hệ điều hành quản lý được thu hồi; các cơ chế dọn dẹp ở cấp ứng dụng/runtime có thể được gọi tùy cách kết thúc.

Ứng dụng có thể truy cập tệp và thiết bị ngoại vi thông qua API được phép, nhưng việc chạy “trên máy của mình” không có nghĩa nó tự động được toàn quyền với thiết bị. Hệ điều hành vẫn áp dụng quyền truy cập, cách ly và giới hạn tài nguyên.

### 3.2. Điểm thuận lợi và giới hạn

Máy cục bộ thường thuận tiện cho thao tác trực tiếp, thử nghiệm, gỡ lỗi và xử lý dữ liệu không muốn gửi qua mạng. Nhiều tác vụ vẫn chạy được khi mất Internet. Tuy nhiên, khả năng xử lý phụ thuộc cấu hình máy, trạng thái các ứng dụng khác, quyền của tài khoản và việc thiết bị có đang bật hay không. **Cục bộ** không đồng nghĩa với **nhẹ**, **an toàn tuyệt đối** hoặc **không cần mạng**.

**Ví dụ:** một chương trình xử lý ảnh chạy trên laptop. CPU hoặc GPU của laptop thực hiện thuật toán; thư viện/runtime giúp nạp ảnh, cấp phát vùng nhớ và điều phối tác vụ; hệ điều hành cấp quyền truy cập tệp và thiết bị. Nếu chương trình gửi ảnh lên dịch vụ nhận dạng ở máy chủ, phần nhận dạng đó mới là phần thực thi từ xa.

## 4. Chạy chương trình trong môi trường nhúng

**Môi trường nhúng** là bối cảnh trong đó phần mềm phục vụ một chức năng xác định của thiết bị: đo nhiệt độ, điều khiển động cơ, xử lý tín hiệu, vận hành bộ định tuyến, hệ thống hiển thị trên xe hoặc thiết bị y tế. Phần mềm có thể phải hoạt động nhiều năm, sử dụng ít tài nguyên, khởi động nhanh hoặc đáp ứng trong giới hạn thời gian chặt chẽ.

### 4.1. Ba cấu trúc thường gặp

| Cấu trúc | Cách tổ chức thực thi | Điều cần chú ý |
| --- | --- | --- |
| **Bare-metal** | Chương trình chạy trên vi điều khiển với mã khởi động, thư viện và trình xử lý ngắt; có thể truy cập thiết bị trực tiếp. | Phần mềm tự đảm nhận nhiều trách nhiệm thường do OS hỗ trợ; giới hạn RAM, bộ nhớ chương trình và thiết bị rất rõ. |
| **Có RTOS** | Hệ điều hành thời gian thực hỗ trợ tác vụ, đồng bộ, lịch chạy và giao tiếp phần cứng. | Cần phân tích ưu tiên, độ trễ ngắt và thời hạn đáp ứng; chỉ có RTOS chưa đủ đảm bảo mọi thời hạn đều được đáp ứng. |
| **Có OS đa dụng/embedded Linux hoặc tương đương** | Tiến trình, bộ nhớ ảo, thư viện và dịch vụ hệ thống phong phú hơn, tùy thiết bị. | Dễ tích hợp mạng và nhiều dịch vụ, nhưng phải cân đối thời gian khởi động, bộ nhớ, năng lượng và độ biến thiên độ trễ. |

Không nên suy ra rằng **mọi hệ nhúng đều không có hệ điều hành**, hoặc rằng **mọi hệ nhúng đều là hệ thống thời gian thực**. “Nhúng” chủ yếu chỉ vai trò của phần mềm trong thiết bị chuyên dụng; “thời gian thực” chỉ yêu cầu đáp ứng theo thời hạn xác định. Hai đặc tính có thể đi cùng nhau nhưng không tương đương.

### 4.2. Quan hệ gần với phần cứng

Một thiết bị giám sát nhiệt độ có thể vận hành theo chu kỳ:

1. Bộ hẹn giờ hoặc ngoại vi cảm biến phát tín hiệu đến CPU.
2. Trình xử lý ngắt hoặc tác vụ lấy dữ liệu đo.
3. Logic ứng dụng lọc giá trị, so ngưỡng và quyết định bật cảnh báo.
4. Driver/thư viện điều khiển chân tín hiệu, màn hình hoặc giao tiếp mạng nếu thiết bị hỗ trợ.

Ở hệ bare-metal, việc chờ hoặc xử lý ngắt có thể do chính firmware quản lý. Ở hệ có RTOS, các tác vụ chia sẻ CPU theo chính sách lập lịch của RTOS. Dù cách tổ chức khác nhau, **runtime của chương trình** vẫn là những cơ chế thực sự tham gia đưa mã ứng dụng vào hoạt động; không bắt buộc tồn tại một máy ảo hay bộ thu gom rác.

### 4.3. Điều kiện vận hành khác máy cục bộ

- **Tài nguyên giới hạn:** RAM, bộ nhớ lưu trữ, xung nhịp, khả năng tản nhiệt và điện năng có thể bị ràng buộc.
- **Tương tác vật lý:** một lỗi điều khiển có thể ảnh hưởng cảm biến, động cơ hoặc quy trình bên ngoài chương trình.
- **Thời hạn đáp ứng:** một số tác vụ cần hoàn thành trước thời điểm cụ thể; tối ưu tốc độ trung bình chưa đủ.
- **Mất mạng:** thiết bị thường cần tiếp tục chức năng cốt lõi, lưu tạm dữ liệu hoặc chuyển sang trạng thái an toàn.
- **Cập nhật và phục hồi:** việc cập nhật firmware phải tính đến mất điện, mất kết nối và khả năng quay về phiên bản ổn định.

Đây là các yêu cầu thường gặp, không phải điều kiện bắt buộc của mọi thiết bị nhúng. Một bộ điều khiển nhỏ và một máy tính công nghiệp có thể có ngân sách tài nguyên rất khác nhau.

## 5. Chạy chương trình trong môi trường từ xa

**Thực thi từ xa** xảy ra khi phần mã được xét chạy trên một máy hoặc hạ tầng khác với thiết bị dùng để khởi lệnh, gửi yêu cầu hay quan sát kết quả. Máy thực thi từ xa có thể là máy chủ vật lý, máy ảo, container đặt trên máy khác hoặc môi trường chạy tác vụ được quản lý.

### 5.1. Những mô hình triển khai thường gặp

| Mô hình | Ai/chủ thể nào vận hành | Chương trình thực sự chạy ở đâu? |
| --- | --- | --- |
| **Máy chủ vật lý** | Đội vận hành hoặc đơn vị cung cấp máy. | Trên CPU và OS của máy chủ đó. |
| **Máy ảo (VM)** | Nền tảng ảo hóa cấp máy ảo; người vận hành thường quản lý OS bên trong. | Trong môi trường guest được cấp tài nguyên từ host vật lý. |
| **Container** | Công cụ/container orchestration quản lý tiến trình và tài nguyên cô lập. | Trên các CPU của host; container thông thường dùng chung kernel của host, không tự tạo kernel mới. |
| **Tác vụ/hàm được quản lý** | Nền tảng lo khởi tạo môi trường, phân bổ tài nguyên và một phần vòng đời. | Trên hạ tầng mà nền tảng chọn; mức độ nhìn thấy máy cụ thể thường bị trừu tượng hóa. |

**Máy ảo và container không tự định nghĩa “từ xa”.** Chúng cũng có thể chạy trên laptop. Chỉ khi khối công việc nằm trên thiết bị khác với điểm quan sát/điều khiển đang xét mới gọi là thực thi từ xa theo quan hệ ấy.

### 5.2. Chuỗi yêu cầu điển hình

~~~mermaid
sequenceDiagram
    participant C as Máy người dùng / client
    participant N as Mạng
    participant S as Dịch vụ ở máy từ xa
    participant D as Kho dữ liệu / dịch vụ phụ thuộc
    C->>N: Gửi yêu cầu
    N->>S: Chuyển yêu cầu
    S->>S: Runtime và mã ứng dụng xử lý
    opt Cần dữ liệu phụ thuộc
        S->>D: Đọc / ghi / gọi dịch vụ
        D-->>S: Kết quả hoặc lỗi
    end
    S-->>N: Phản hồi
    N-->>C: Trả kết quả
~~~

Điều quan trọng là **hai bên đều có hoạt động thực thi riêng**. Client có thể kiểm tra dữ liệu và hiển thị giao diện cục bộ; server xử lý nghiệp vụ phía máy chủ; cơ sở dữ liệu có thể lại nằm trên hệ thống thứ ba. Thời gian người dùng chờ phụ thuộc vào phần xử lý ở từng bên, đường truyền và các hệ thống phụ thuộc.

### 5.3. Điểm mạnh và thách thức

Chạy từ xa cho phép tập trung hạ tầng, dùng tài nguyên lớn hơn thiết bị người dùng hoặc phục vụ nhiều khách cùng lúc. Có thể tăng số bản chạy, giám sát tập trung và triển khai phiên bản mới theo quy trình vận hành. Tuy nhiên, khả năng hoàn thành yêu cầu có thể phụ thuộc vào kết nối mạng, DNS, xác thực, giới hạn dịch vụ, độ trễ và tình trạng những thành phần khác.

Nếu một lệnh từ xa hết thời gian chờ, **không thể mặc nhiên kết luận chương trình chưa thực thi**: yêu cầu có thể đã được máy chủ nhận và xử lý nhưng phản hồi không quay về. Vì vậy, các thao tác có tác dụng phụ như tạo giao dịch hoặc ghi dữ liệu cần cân nhắc cơ chế chống xử lý trùng khi thử lại, tùy thiết kế hệ thống.

## 6. So sánh ba môi trường theo nhu cầu vận hành

| Tiêu chí | Máy cục bộ | Môi trường nhúng | Môi trường từ xa |
| --- | --- | --- | --- |
| **Vị trí chạy** | Máy đang được sử dụng/quản lý tại chỗ. | Trên bộ xử lý tích hợp trong thiết bị chuyên dụng. | Máy/hạ tầng khác điểm gửi lệnh hoặc yêu cầu. |
| **Hệ nền** | Thường là OS đa dụng, có thể kèm VM/container/runtime. | Bare-metal, RTOS hoặc OS nhúng tùy thiết bị. | OS trên server/VM/container hoặc môi trường được quản lý. |
| **Tài nguyên** | Phụ thuộc máy cá nhân và tác vụ khác. | Có thể bị giới hạn chặt bởi phần cứng, điện năng và thời hạn đáp ứng. | Theo cấu hình, hạn mức hạ tầng, khả năng mở rộng và tải hệ thống. |
| **Cần mạng để xử lý chính?** | Không nhất thiết. | Không nhất thiết; nhiều chức năng điều khiển cần chạy offline. | Cần đường truyền để điều khiển/nhận kết quả từ vị trí khác; tác vụ đã nhận có thể tiếp tục chạy khi client ngắt mạng. |
| **I/O điển hình** | Tệp, màn hình, bàn phím, USB, mạng. | Cảm biến, bus thiết bị, ngắt, cơ cấu chấp hành, mạng nếu có. | Yêu cầu mạng, lưu trữ, hàng đợi, cơ sở dữ liệu, dịch vụ phụ thuộc. |
| **Vận hành/cập nhật** | Người dùng hoặc quản trị viên cập nhật máy và ứng dụng. | Firmware, bản cập nhật có kiểm soát, khả năng phục hồi tại thiết bị. | Triển khai máy chủ/dịch vụ, giám sát, cân bằng tải và phục hồi. |
| **Lỗi đáng chú ý** | Thiếu quyền/tài nguyên, phiên bản phụ thuộc, trạng thái máy. | Mất điện, ngoại vi, quá hạn tác vụ, giới hạn bộ nhớ. | Mạng, xác thực, gián đoạn dịch vụ, chờ quá hạn, phụ thuộc phân tán. |

Bảng mô tả xu hướng, không phải các quy tắc loại trừ. Máy cục bộ cũng có thể cần độ tin cậy cao; thiết bị nhúng có thể gửi dữ liệu lên máy chủ; hệ thống từ xa cũng gặp lỗi phần cứng. Một sản phẩm thực tế thường kết hợp nhiều loại môi trường.

## 7. Một ví dụ xuyên suốt: hệ thống giám sát phòng máy

Giả sử một hệ thống cần đo nhiệt độ, cảnh báo tại chỗ và cho phép kỹ thuật viên xem biểu đồ từ nhiều địa điểm:

~~~mermaid
flowchart LR
    E["Thiết bị nhúng<br/>Đo nhiệt độ, cảnh báo tại chỗ"]
    L["Máy cục bộ<br/>Hiển thị, cấu hình, bảo trì"]
    R["Dịch vụ từ xa<br/>Lưu dữ liệu, tổng hợp, thông báo"]
    E <-->|"Kết nối tại chỗ nếu có"| L
    E -->|"Gửi bản ghi đo qua mạng"| R
    L <-->|"Truy vấn lịch sử, quản lý"| R
~~~

**Trên thiết bị nhúng:** vòng đo và quy tắc bật cảnh báo vận hành cạnh cảm biến. Nếu mạng bị ngắt, cảnh báo tại chỗ vẫn cần hoạt động theo yêu cầu thiết kế. Các cơ chế timer, ngắt, driver và bộ lập lịch, nếu có, phục vụ phần runtime ở thiết bị.

**Trên máy cục bộ:** công cụ kỹ thuật viên đọc trạng thái, sửa cấu hình và kiểm tra kết nối. Các thao tác giao diện và xử lý dữ liệu cục bộ dùng CPU/RAM của laptop; việc gửi cấu hình xuống thiết bị cần giao thức và quyền phù hợp.

**Trên hệ thống từ xa:** dịch vụ nhận các bản ghi, lưu lịch sử, tổng hợp theo giờ và phục vụ biểu đồ cho nhiều người. Runtime và tiến trình của dịch vụ chạy trên hạ tầng máy chủ, dù kỹ thuật viên xem kết quả từ trình duyệt tại chỗ.

Khi đứt mạng giữa thiết bị và máy chủ, cảm biến vẫn có thể đo, còn biểu đồ lịch sử trên server không nhận được dữ liệu mới. Khi máy chủ gặp sự cố, chức năng cảnh báo độc lập trên thiết bị không nhất thiết dừng. **Vị trí đặt chức năng quyết định phạm vi ảnh hưởng của sự cố**; không chỉ riêng loại runtime.

## 8. Mang chương trình từ môi trường này sang môi trường khác

Chuyển nơi chạy **không chỉ là sao chép tệp chương trình**. Cần kiểm tra những thứ mà chương trình giả định sẽ có ở nơi đích.

### 8.1. Các phụ thuộc vào môi trường

1. **Kiến trúc CPU và định dạng mã:** mã máy cho một tập lệnh/kiến trúc có thể không chạy trên CPU khác; mã trung gian hoặc script cũng cần bộ thực thi tương thích tại đích.
2. **Hệ điều hành, giao diện hệ thống và thư viện:** chương trình có thể yêu cầu API, quyền, driver, phiên bản thư viện hoặc giao diện nhị phân (ABI) nhất định.
3. **Tài nguyên thực tế:** RAM, dung lượng, số lõi, GPU, thời gian CPU, thiết bị và hạn mức cấp phát phải đáp ứng nhu cầu.
4. **Cấu hình và dữ liệu:** đường dẫn, bí mật truy cập, biến môi trường, múi giờ, bộ ký tự, địa chỉ dịch vụ và dữ liệu đầu vào có thể khác.
5. **Kết nối và chính sách:** cổng mạng, firewall, chứng chỉ, quyền truy cập tệp/thiết bị và cơ chế cách ly có thể thay đổi cách chương trình hoạt động.
6. **Vòng đời:** phương pháp khởi chạy, cập nhật, ghi log, phát hiện lỗi và phục hồi cần phù hợp môi trường mới.

Ví dụ, ứng dụng chạy được trên máy lập trình viên nhưng lỗi khi triển khai từ xa vì máy chủ thiếu thư viện yêu cầu hoặc không có quyền đọc thư mục cấu hình. Nếu chuyển từ máy tính sang vi điều khiển, vấn đề có thể sâu hơn: khác tập lệnh CPU, giới hạn bộ nhớ và thậm chí không tồn tại những API hệ điều hành mà chương trình đã dùng.

### 8.2. Build ở một nơi, chạy ở nơi khác

Vị trí *biên dịch/đóng gói* và vị trí *thực thi* có thể khác nhau. Máy phát triển có thể tạo bản chương trình dành cho thiết bị nhúng hoặc máy chủ từ xa. Tính tương thích được quyết định bởi **môi trường đích**: kiến trúc, OS/firmware, thư viện và runtime thực sự có mặt ở đó.

Một gói container có thể giúp đưa ứng dụng và nhiều phụ thuộc đi cùng nhau, nhưng vẫn cần host cung cấp kernel và các khả năng phần cứng thích hợp. Nó không xóa mọi khác biệt giữa các hạ tầng.

## 9. Chọn nơi thực thi theo yêu cầu

Không có môi trường nào phù hợp nhất cho mọi chương trình. Cần chọn **vị trí chạy của từng chức năng** theo yêu cầu thật:

| Yêu cầu | Hướng triển khai cần cân nhắc | Vì sao? |
| --- | --- | --- |
| Điều khiển phải phản ứng ngay cả khi mất Internet | Đặt logic điều khiển thiết yếu trên thiết bị nhúng hoặc máy tại chỗ. | Không phụ thuộc vào độ trễ và độ sẵn có của kết nối ra ngoài. |
| Người dùng cần thao tác tương tác nhanh với dữ liệu đã có | Đưa phần phản hồi phù hợp về máy cục bộ. | Tránh phải gửi mọi thao tác qua mạng. |
| Xử lý khối lượng dữ liệu lớn, nhiều người dùng chung kết quả | Dùng hạ tầng từ xa phù hợp và đo tải thực tế. | Tập trung tài nguyên, lưu trữ, mở rộng và quản trị. |
| Thiết bị có pin hoặc giới hạn nhiệt | Chọn thuật toán, lịch hoạt động và phần cứng tiết kiệm năng lượng. | Chi phí điện năng và thời gian hoạt động là ràng buộc vật lý. |
| Dữ liệu có yêu cầu kiểm soát vị trí lưu và xử lý | Xác định nơi tính toán, truyền và lưu dữ liệu; áp dụng quyền và chính sách tương ứng. | Dữ liệu có thể đi qua nhiều thiết bị/dịch vụ ngoài nơi đặt giao diện. |
| Công việc phải hoàn thành trước thời hạn cố định | Phân tích đường đi cực đại, cơ chế lập lịch, ngắt, thiết bị và phụ thuộc. | Tốc độ trung bình hoặc CPU mạnh không tự chứng minh đáp ứng thời hạn. |

Một kiến trúc có thể dùng **xử lý tại thiết bị/cạnh mạng (edge)** cho phần nhạy độ trễ và **xử lý tập trung từ xa** cho lưu trữ hoặc phân tích. Khi thiết kế, cần quyết định thông tin nào được gửi, chuyện gì xảy ra khi mạng đứt, và phần nào có thể hoạt động độc lập.

## 10. Nhận diện lỗi theo đúng nơi thực thi

Khi chức năng không hoạt động, hãy lần theo nơi mã thật sự đang chạy:

| Triệu chứng | Nơi cần kiểm tra | Câu hỏi chẩn đoán |
| --- | --- | --- |
| Ứng dụng cục bộ không mở được | Máy người dùng, OS, runtime/thư viện, cấu hình | Sai kiến trúc hoặc thiếu phụ thuộc? Thiếu quyền? |
| Thiết bị đôi khi không phản hồi kịp | Firmware/RTOS, ngắt, bộ lập lịch, ngoại vi | Có tác vụ giữ CPU quá lâu, chặn ngắt hay chờ I/O không? |
| Trình duyệt hiển thị nhưng không lấy được dữ liệu | Logic client, mạng, dịch vụ từ xa | Yêu cầu có gửi đi? Máy chủ nhận chưa? Phản hồi có quay về không? |
| Dịch vụ từ xa vẫn chạy nhưng client báo hết giờ | Client, mạng, hàng đợi, máy chủ, phụ thuộc | Xử lý đã hoàn tất nhưng phản hồi bị chậm/mất? Có nguy cơ thử lại trùng? |
| Chạy trên laptop được, lên máy chủ thì lỗi | Môi trường đích, cấu hình, quyền, tài nguyên | Phụ thuộc hoặc giả định nào khác giữa hai máy? |

Để kiểm chứng, quan sát theo từng nơi: log của ứng dụng, trạng thái tiến trình/tác vụ, mức dùng CPU/RAM, thời gian I/O, tình trạng ngoại vi, thời gian truyền mạng và mã lỗi trả về. Một thông báo được hiển thị **ở máy cục bộ** chưa chứng minh nguyên nhân nằm trên máy cục bộ; nó có thể phản ánh lỗi đã xảy ra ở thiết bị nhúng hoặc máy từ xa.

## 11. Các nhầm lẫn phổ biến và câu hỏi tự kiểm tra

**“Ứng dụng mở trong trình duyệt thì mọi xử lý đều ở server?”** Không. Trình duyệt thực thi một phần mã tại máy người dùng; server chỉ xử lý những phần được triển khai và thực thi ở phía server.

**“Một container là môi trường từ xa?”** Không nhất thiết. Container là cơ chế đóng gói/cách ly khối công việc; nó có thể chạy trên máy cá nhân hoặc trên máy chủ khác. Tính “từ xa” phụ thuộc nơi đặt container so với điểm điều khiển đang xét.

**“Nhúng nghĩa là không có runtime?”** Không. Dù không có OS hay máy ảo, chương trình vẫn có quá trình khởi động, cơ chế ngắt, hàm thư viện, quản lý bộ nhớ hoặc lịch tác vụ tùy thiết kế. Chỉ không nên giả định mọi cơ chế đều tồn tại.

**“Điều khiển một máy từ xa có nghĩa mọi lệnh vẫn chạy trên laptop?”** Không. Laptop có thể chỉ nhận nhập liệu và hiển thị đầu ra; câu lệnh gửi đến máy đích được máy đích thực thi bằng tài nguyên của nó.

**“Ứng dụng chuyển lên server mạnh hơn sẽ luôn chạy nhanh hơn?”** Không. Phần tính toán có thể nhanh hơn khi có thêm tài nguyên, nhưng truyền mạng, hàng đợi, dữ liệu phụ thuộc hoặc giới hạn dịch vụ có thể khiến tổng thời gian phản hồi dài hơn.

**Ba tình huống để tự phân tích:**

1. Một laptop kết nối đến thiết bị đo qua USB. Laptop gửi lệnh “bắt đầu đo”, thiết bị tự lấy mẫu và lưu vào bộ nhớ của nó. **Nơi nào thực thi thuật toán lấy mẫu?** Trên thiết bị nhúng; laptop chỉ gửi lệnh và có thể đọc kết quả.
2. Một chương trình được đóng gói trong container và chạy trên máy của chính người dùng, không kết nối mạng. **Đây có phải xử lý từ xa?** Không; tính toán vẫn ở máy cục bộ.
3. Một dịch vụ từ xa đã ghi thành công đơn hàng, nhưng phản hồi mạng bị mất. Client thử gửi lại. **Điều gì phải được kiểm tra?** Trạng thái đơn hàng trên máy chủ và cơ chế tránh tạo bản ghi trùng, vì mất phản hồi không chứng tỏ thao tác đầu tiên chưa xảy ra.

## 12. Ghi nhớ

**Máy cục bộ**, **môi trường nhúng** và **môi trường thực thi từ xa** mô tả **địa điểm thực thi và điều kiện vận hành**. Runtime mô tả những cơ chế giúp chương trình thực thi **trong địa điểm đó**. Hai cách phân loại trả lời những câu hỏi khác nhau và có thể kết hợp với nhau.

Khi phân tích bất kỳ phần mềm nào, hãy xác định **mã chạy trên CPU nào, trạng thái nằm ở đâu, lớp nền cung cấp dịch vụ nào, ai quản lý vòng đời và sự cố mạng/phần cứng ảnh hưởng ra sao**. Những câu hỏi này giúp hiểu chính xác cách chương trình hoạt động trên máy cá nhân, thiết bị nhúng và hạ tầng từ xa mà không phụ thuộc vào một ngôn ngữ lập trình cụ thể.
