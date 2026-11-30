# Mạng máy tính, nút mạng, liên kết, giao diện và đường truyền

Trong module **Computer Science System Foundations**, kiến thức về mạng máy tính giúp người học hiểu cách các hệ thống trao đổi dữ liệu và phối hợp qua những khoảng cách khác nhau. Nội dung này kết nối nền tảng phần cứng, hệ điều hành và lưu trữ với các chủ đề về giao thức, lập trình mạng, ảo hóa, container và hệ phân tán. Muốn giải thích được một gói dữ liệu đi từ chương trình trên máy này đến dịch vụ trên máy khác, trước hết cần hiểu những thành phần vật lý và logic tạo nên mạng.

Một mạng máy tính không chỉ là tập hợp các thiết bị được nối bằng dây cáp. Mạng gồm các **nút mạng** có khả năng gửi, nhận hoặc chuyển tiếp dữ liệu; các **giao diện mạng** cho phép nút tham gia mạng; các **liên kết** kết nối những giao diện; và **đường truyền** mang tín hiệu giữa chúng. Những thành phần này phối hợp theo các quy tắc chung để dữ liệu có thể đi qua một hoặc nhiều chặng đến đích.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích mạng máy tính là gì và mạng hỗ trợ trao đổi tài nguyên như thế nào.
- Phân biệt nút đầu cuối với nút trung gian trong mạng.
- Phân biệt thiết bị mạng, giao diện mạng, liên kết và môi trường truyền dẫn.
- Mô tả cách dữ liệu đi qua nhiều liên kết và nút trung gian để đến đích.
- Nhận biết các loại đường truyền có dây, không dây và một số đặc điểm ảnh hưởng đến truyền dữ liệu.
- Phân biệt băng thông, thông lượng, độ trễ, jitter và mất gói ở mức khái niệm.
- Đọc một sơ đồ mạng đơn giản và xác định các thành phần trong đường đi dữ liệu.

## 1. Mạng máy tính là gì?

**Mạng máy tính** (*computer network*) là tập hợp các thiết bị và hệ thống được kết nối để trao đổi dữ liệu theo những quy tắc chung, thường được gọi là giao thức (*protocol*). Các thiết bị có thể nằm trong cùng một phòng, một tòa nhà, nhiều thành phố hoặc ở những quốc gia khác nhau. Phạm vi địa lý thay đổi, nhưng mục tiêu cơ bản vẫn là cho phép các thành phần giao tiếp.

Mạng hỗ trợ nhiều hoạt động quen thuộc:

- Người dùng truy cập trang web hoặc sử dụng ứng dụng trực tuyến.
- Máy tính gửi tài liệu đến máy in dùng chung.
- Máy chủ đọc dữ liệu từ hệ thống lưu trữ qua mạng.
- Các dịch vụ trao đổi thông tin để hoàn thành một yêu cầu của người dùng.
- Các máy trong một cụm phối hợp xử lý công việc hoặc sao chép dữ liệu.

Một mạng cần có đường để tín hiệu truyền đi, các điểm tham gia gửi hoặc nhận tín hiệu, và quy tắc để các bên hiểu dữ liệu. Chỉ có dây cáp nối hai máy chưa đủ để bảo đảm chúng giao tiếp được: hai đầu còn cần giao diện tương thích, cấu hình phù hợp và giao thức chung.

Mạng máy tính là nền tảng của hệ phân tán. Trong hệ phân tán, nhiều máy tính độc lập phối hợp để cung cấp một dịch vụ hoặc xử lý một công việc. Các máy đó không chia sẻ một bộ nhớ chính duy nhất; chúng trao đổi thông điệp qua mạng. Vì vậy, độ trễ, mất kết nối và lỗi của từng nút đều có thể ảnh hưởng đến hoạt động tổng thể.

## 2. Nút mạng: thiết bị tham gia trao đổi dữ liệu

**Nút mạng** (*network node*) là một thiết bị hoặc điểm kết nối có vai trò tham gia vào việc gửi, nhận hoặc chuyển tiếp dữ liệu trên mạng. Tùy kiến trúc, nút có thể là máy tính cá nhân, máy chủ, điện thoại, máy in, bộ chuyển mạch, bộ định tuyến, điểm truy cập không dây hoặc thiết bị nhúng.

Có thể chia nút mạng thành hai nhóm chức năng chính:

| Nhóm nút | Vai trò | Ví dụ |
|---|---|---|
| Nút đầu cuối (*end host*) | Tạo dữ liệu gửi đi hoặc tiếp nhận dữ liệu dành cho ứng dụng trên thiết bị | Máy tính xách tay, điện thoại, máy chủ, máy in mạng |
| Nút trung gian (*intermediary node*) | Kết nối các đoạn mạng và chuyển tiếp dữ liệu đến chặng tiếp theo | Switch, router, một số thiết bị tường lửa hoặc gateway |

Một máy chủ web là nút đầu cuối vì nó chạy ứng dụng tạo phản hồi cho yêu cầu. Bộ định tuyến là nút trung gian vì nó nhận gói dữ liệu trên một giao diện rồi quyết định chuyển gói qua giao diện khác. Một thiết bị có thể đảm nhiệm nhiều chức năng tùy phần mềm và cách cấu hình.

Nút mạng không nhất thiết chỉ có một kết nối. Một máy tính có thể có cổng Ethernet, giao diện Wi-Fi và giao diện mạng ảo. Bộ định tuyến thường có nhiều giao diện để kết nối các mạng khác nhau. Mỗi giao diện là một điểm tham gia mạng riêng, dù chúng cùng thuộc một thiết bị vật lý.

Điều này giúp phân biệt **thiết bị** với **nút hoặc điểm kết nối logic**. Khi đọc sơ đồ, hãy xác định thiết bị nào đang tham gia, thiết bị đó có những giao diện nào và dữ liệu được chuyển tiếp qua giao diện nào.

## 3. Giao diện mạng: điểm kết nối của một nút

**Giao diện mạng** (*network interface*) là thành phần phần cứng hoặc logic cho phép một thiết bị gửi và nhận dữ liệu qua một mạng. Trên máy tính, giao diện mạng có thể gắn với bộ điều khiển Ethernet, bộ điều hợp Wi-Fi hoặc một thiết bị mạng ảo do hệ điều hành hay phần mềm ảo hóa tạo ra.

Giao diện mạng thường có các chức năng sau:

- Kết nối thiết bị với môi trường truyền dẫn, chẳng hạn cáp đồng, cáp quang hoặc sóng vô tuyến.
- Chuyển dữ liệu giữa hệ thống máy tính và mạng theo định dạng mà công nghệ liên kết sử dụng.
- Cung cấp thông tin nhận diện hoặc cấu hình cần thiết để giao tiếp trên mạng.
- Báo trạng thái hoạt động của liên kết, chẳng hạn đã kết nối, mất tín hiệu hoặc chưa được cấu hình.

Một giao diện Ethernet vật lý thường gắn với bộ điều khiển mạng (*network interface controller*, NIC) và một cổng kết nối. Giao diện Wi-Fi sử dụng bộ thu phát vô tuyến để trao đổi dữ liệu với điểm truy cập hoặc thiết bị ngang hàng. Giao diện ảo có thể kết nối máy ảo hoặc container với một mạng logic mà không cần một cổng vật lý riêng cho từng máy ảo hay container.

### Địa chỉ và cấu hình giao diện

Để dữ liệu được chuyển đến đúng nơi, giao diện và thiết bị cần các thông tin nhận diện hoặc định tuyến phù hợp. Ở các chủ đề tiếp theo, người học sẽ tìm hiểu sâu hơn về địa chỉ lớp liên kết, địa chỉ IP, mặt nạ mạng và cổng mặc định. Ở mức nền tảng, cần nhớ rằng một thiết bị có thể có nhiều giao diện, và mỗi giao diện có thể có cấu hình mạng riêng.

Ví dụ, một máy tính xách tay có thể đồng thời có:

- Giao diện Ethernet kết nối mạng nội bộ qua dây cáp.
- Giao diện Wi-Fi kết nối cùng mạng nội bộ qua sóng vô tuyến.
- Giao diện loopback để các chương trình trên máy giao tiếp với chính máy đó.
- Giao diện ảo phục vụ máy ảo, VPN hoặc container.

Tên giao diện trong hệ điều hành là cách hệ điều hành quản lý và cấu hình điểm kết nối. Tên như `eth0`, `enp3s0`, `wlan0` hoặc `lo` phụ thuộc hệ điều hành và quy tắc đặt tên; không nên giả định mọi máy đều dùng cùng một tên.

**Giao diện mạng không đồng nghĩa với ứng dụng.** Ứng dụng tạo hoặc tiêu thụ dữ liệu; hệ điều hành đưa dữ liệu qua ngăn xếp mạng; giao diện mạng là điểm mà dữ liệu được chuyển đến hoặc nhận về từ mạng.

## 4. Liên kết mạng: kết nối giữa các giao diện

**Liên kết mạng** (*network link*) là kết nối cho phép hai hoặc nhiều giao diện trao đổi dữ liệu trên một đoạn mạng. Liên kết có thể được tạo bằng cáp đồng, cáp quang, sóng vô tuyến hoặc một cơ chế kết nối logic. Trong nhiều trường hợp, liên kết kết nối hai giao diện lân cận; trong môi trường dùng chung, nhiều thiết bị có thể cùng tham gia một môi trường truyền.

Hãy phân biệt ba khái niệm gần nhau:

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Giao diện mạng | Điểm mà một nút gửi và nhận dữ liệu | Cổng Ethernet trên máy tính |
| Liên kết | Quan hệ kết nối giữa các giao diện hoặc các điểm tham gia trên một đoạn mạng | Kết nối Ethernet từ máy tính đến switch |
| Môi trường truyền dẫn | Vật chất hoặc không gian mà tín hiệu đi qua | Cáp đồng, sợi quang, không khí |

Liên kết thường có những đặc tính cần quan tâm như tốc độ danh định, chế độ truyền, khoảng cách hỗ trợ, mức lỗi và cách các thiết bị chia sẻ quyền sử dụng môi trường. Hai giao diện có thể được nối trực tiếp bằng liên kết điểm-điểm hoặc cùng tham gia một môi trường đa điểm.

### Liên kết điểm-điểm và môi trường dùng chung

Với liên kết **điểm-điểm** (*point-to-point*), đường truyền kết nối trực tiếp hai đầu. Ví dụ là một tuyến cáp quang dành riêng giữa hai thiết bị mạng.

Với môi trường **đa điểm hoặc dùng chung** (*multipoint/shared medium*), nhiều thiết bị cùng có khả năng truyền trên một môi trường. Wi-Fi là ví dụ quen thuộc: nhiều thiết bị trong vùng phủ sóng cùng sử dụng một kênh vô tuyến và cần phối hợp quyền truyền. Mạng Ethernet đời cũ dùng cáp đồng trục cũng có thể chia sẻ một đoạn môi trường vật lý.

Liên kết chỉ mô tả một chặng kết nối. Đường đi từ máy nguồn đến máy đích ở xa có thể gồm nhiều liên kết nối tiếp nhau qua các nút trung gian. Vì thế, một liên kết không nhất thiết là toàn bộ đường đi đầu-cuối.

## 5. Đường truyền và môi trường truyền dẫn

**Môi trường truyền dẫn** (*transmission medium*) là môi trường vật lý mà tín hiệu mang dữ liệu đi qua. Tín hiệu có thể là biến đổi điện áp trên dây đồng, xung ánh sáng trong sợi quang hoặc sóng điện từ truyền trong không gian.

Hai nhóm môi trường chính là có dây và không dây.

### Môi trường có dây

**Cáp xoắn đôi bằng đồng** (*twisted-pair copper*) thường dùng trong mạng Ethernet ở văn phòng và gia đình. Hai dây dẫn được xoắn với nhau để giảm ảnh hưởng của nhiễu điện từ. Cáp đồng thuận tiện, dễ triển khai và thường dùng để nối máy tính với switch hoặc bộ định tuyến.

**Cáp đồng trục** (*coaxial cable*) có lõi dẫn điện, lớp cách điện và lớp chắn. Loại cáp này từng phổ biến trong một số kiểu mạng cục bộ và hiện vẫn được dùng trong các hệ thống như truyền hình cáp.

**Cáp quang** (*fiber-optic cable*) truyền dữ liệu bằng ánh sáng qua sợi thủy tinh hoặc vật liệu quang học. Cáp quang hỗ trợ khoảng cách xa và tốc độ cao, ít chịu ảnh hưởng của nhiễu điện từ. Nó thường được dùng làm đường trục giữa các phòng máy, tòa nhà, trung tâm dữ liệu và các khu vực địa lý.

### Môi trường không dây

Mạng không dây truyền tín hiệu bằng sóng điện từ qua không gian. Wi-Fi, mạng di động và các công nghệ vô tuyến tầm ngắn là những ví dụ phổ biến. Ưu điểm là thiết bị có thể di chuyển và không cần kéo cáp đến từng điểm sử dụng. Tuy nhiên, chất lượng liên kết có thể thay đổi theo khoảng cách, vật cản, nhiễu từ thiết bị khác, số lượng người dùng và điều kiện vô tuyến.

Không dây không có nghĩa là không cần hạ tầng có dây. Một điểm truy cập Wi-Fi thường kết nối về switch hoặc router bằng Ethernet hay cáp quang; dữ liệu có thể đi qua nhiều đoạn có dây trước khi đến một thiết bị đầu cuối không dây.

### Những yếu tố ảnh hưởng đến tín hiệu

Tín hiệu suy giảm khi truyền qua môi trường. Một số yếu tố thường gặp gồm:

- **Suy hao:** cường độ tín hiệu giảm theo khoảng cách và đặc tính môi trường.
- **Nhiễu:** tín hiệu không mong muốn làm khó việc phân biệt dữ liệu thật.
- **Biến dạng:** dạng tín hiệu thay đổi trong quá trình truyền, có thể gây khó khăn cho việc khôi phục dữ liệu.
- **Vật cản và phản xạ:** đặc biệt quan trọng với truyền dẫn vô tuyến, nơi tường, kim loại và địa hình có thể làm thay đổi đường truyền.
- **Lỗi bit:** một hoặc nhiều bit nhận được khác với bit đã gửi; cơ chế phát hiện lỗi có thể giúp nhận biết khung dữ liệu bị hỏng.

Thiết kế mạng cần chọn loại cáp, thiết bị thu phát và khoảng cách phù hợp với môi trường triển khai. Không có một loại đường truyền tối ưu cho mọi tình huống: chi phí, tốc độ, độ ổn định, khoảng cách, khả năng di chuyển và điều kiện lắp đặt đều ảnh hưởng đến lựa chọn.

## 6. Cách dữ liệu đi qua mạng

Khi một ứng dụng gửi dữ liệu, dữ liệu được chuyển qua nhiều thành phần của hệ thống trước khi ra đường truyền. Ở mức khái quát, quá trình diễn ra như sau:

1. Ứng dụng tạo dữ liệu cần gửi, ví dụ nội dung một yêu cầu đến máy chủ.
2. Ngăn xếp mạng của hệ điều hành xử lý dữ liệu theo các giao thức tương ứng và đóng gói dữ liệu thành các đơn vị phù hợp.
3. Dữ liệu được chuyển đến giao diện mạng thích hợp.
4. Giao diện và phần cứng mạng phát tín hiệu lên liên kết.
5. Nút trung gian nhận dữ liệu, xử lý thông tin cần thiết và chuyển tiếp qua liên kết kế tiếp.
6. Nút đích nhận dữ liệu, đưa dữ liệu qua ngăn xếp mạng đến ứng dụng đích.

Sơ đồ dưới đây mô tả một đường đi đơn giản qua switch và router:

```mermaid
flowchart LR
    A[Máy nguồn<br/>Nút đầu cuối] --> AI[Giao diện mạng A]
    AI -->|Liên kết 1| S[Switch<br/>Nút trung gian]
    S -->|Liên kết 2| R[Router<br/>Nút trung gian]
    R -->|Liên kết 3| BI[Giao diện mạng B]
    BI --> B[Máy đích<br/>Nút đầu cuối]
```

Trong thực tế, một đường đi có thể có nhiều switch, router, điểm truy cập và các đoạn truyền dẫn khác nhau. Máy nguồn và máy đích không cần có một liên kết vật lý trực tiếp với nhau. Các nút trung gian chuyển tiếp dữ liệu theo thông tin điều khiển và quy tắc của mạng.

### Khung, gói và thông điệp

Các lớp mạng có thể chia dữ liệu thành những đơn vị khác nhau. Ở mức nhập môn, có thể gặp các thuật ngữ sau:

- **Thông điệp** (*message*): dữ liệu mà ứng dụng muốn trao đổi.
- **Gói** (*packet*): đơn vị dữ liệu được xử lý ở lớp mạng, thường mang thông tin địa chỉ để chuyển qua các mạng.
- **Khung** (*frame*): đơn vị dữ liệu được truyền trên một liên kết ở lớp liên kết dữ liệu.
- **Bit:** đơn vị nhị phân được mã hóa thành tín hiệu để truyền qua môi trường.

Các thuật ngữ này thuộc những lớp hoặc ngữ cảnh khác nhau. Một gói mạng có thể được đặt bên trong một khung khi truyền qua một liên kết. Khi đi qua router sang liên kết khác, gói có thể được đóng trong một khung mới phù hợp với liên kết tiếp theo. Vì vậy, thông tin bao quanh dữ liệu có thể thay đổi theo từng chặng, trong khi dữ liệu đầu-cuối tiếp tục được chuyển đến đích.

## 7. Mạng chuyển mạch và đường đi qua nhiều chặng

Trong mạng hiện đại, dữ liệu thường được chia thành các gói và chuyển tiếp qua những nút mạng. Mô hình này được gọi là **chuyển mạch gói** (*packet switching*). Mỗi gói mang thông tin cần thiết để mạng xử lý và chuyển đến chặng tiếp theo. Các gói của cùng một cuộc trao đổi có thể đi qua cùng một đường hoặc những đường khác nhau, tùy thiết kế và trạng thái mạng.

Hai loại thiết bị trung gian phổ biến có vai trò khác nhau:

- **Switch** thường chuyển tiếp khung dữ liệu trong một mạng cục bộ dựa trên thông tin của lớp liên kết. Nó kết nối nhiều thiết bị hoặc đoạn mạng trong cùng miền liên kết.
- **Router** chuyển tiếp gói dữ liệu giữa các mạng dựa trên thông tin địa chỉ và bảng định tuyến. Nó giúp kết nối các mạng có phạm vi hoặc cấu hình khác nhau.

Một switch không đơn giản là một bộ chia tín hiệu thụ động; nó nhận dữ liệu và quyết định cổng cần chuyển tiếp. Router cũng không chỉ khuếch đại tín hiệu; nó xử lý thông tin mạng để chọn chặng tiếp theo. Chi tiết về Ethernet, IP và giao thức định tuyến sẽ được học ở các phần chuyên sâu hơn.

**Đường đi mạng** (*network path*) là chuỗi liên kết và nút trung gian mà dữ liệu đi qua từ nguồn đến đích. Một đường đi có thể thay đổi khi liên kết hỏng, thiết bị ngừng hoạt động hoặc mạng cập nhật thông tin định tuyến. Điều này giải thích vì sao hai lần truy cập cùng một máy chủ có thể đi qua các tuyến khác nhau.

## 8. Tốc độ truyền và chất lượng kết nối

Để đánh giá một liên kết hoặc đường đi mạng, cần phân biệt một số đại lượng thường được nhắc đến.

| Đại lượng | Ý nghĩa | Đơn vị thường gặp |
|---|---|---|
| Băng thông hoặc tốc độ liên kết | Mức dữ liệu tối đa mà liên kết được thiết kế hoặc cấu hình để truyền trong một đơn vị thời gian | bit/s, Mbps, Gbps |
| Thông lượng (*throughput*) | Lượng dữ liệu thực tế đi qua trong một đơn vị thời gian | bit/s hoặc byte/s |
| Thông lượng hữu ích (*goodput*) | Tốc độ dữ liệu ứng dụng thực nhận, sau khi loại phần tiêu đề, truyền lại và chi phí giao thức | bit/s hoặc byte/s |
| Độ trễ (*latency*) | Thời gian để dữ liệu đi từ điểm gửi đến điểm nhận theo cách đo xác định | ms, µs |
| Jitter | Mức biến thiên của độ trễ giữa các lần truyền hoặc gói liên tiếp | ms, µs |
| Tỷ lệ mất gói | Tỷ lệ gói gửi đi không đến được đích trong khoảng đo | phần trăm hoặc số gói |

Các đại lượng này mô tả những khía cạnh khác nhau. Liên kết có tốc độ danh định cao vẫn có thể cho thông lượng thấp nếu nhiều thiết bị cùng chia sẻ tài nguyên, tín hiệu lỗi hoặc thiết bị trung gian bị quá tải. Một ứng dụng tương tác thời gian thực có thể nhạy với độ trễ và jitter hơn là chỉ quan tâm đến tốc độ tối đa.

### Các thành phần của độ trễ

Độ trễ đầu-cuối có thể gồm nhiều thành phần:

- **Độ trễ xử lý:** thời gian thiết bị kiểm tra tiêu đề, thực hiện quyết định và xử lý dữ liệu.
- **Độ trễ xếp hàng:** thời gian dữ liệu chờ được gửi hoặc chờ thiết bị trung gian xử lý.
- **Độ trễ truyền:** thời gian đưa toàn bộ số bit của dữ liệu lên đường truyền. Với kích thước dữ liệu cố định, tốc độ liên kết cao hơn thường làm giảm thành phần này.
- **Độ trễ lan truyền:** thời gian tín hiệu di chuyển qua môi trường. Nó phụ thuộc vào khoảng cách và tốc độ lan truyền của tín hiệu trong môi trường đó.

Ví dụ, truyền một tệp có kích thước 1 MB qua liên kết 100 Mbps có thời gian truyền lý tưởng xấp xỉ:

\[
\frac{1\ \text{MB} \times 8\ \text{Mbit/MB}}{100\ \text{Mbit/s}} = 0{,}08\ \text{s}
\]

Phép tính giả định 1 MB bằng 1.000.000 byte và chưa tính tiêu đề giao thức, thời gian thiết lập, tắc nghẽn, truyền lại hay các giới hạn khác. Thời gian tải thực tế thường dài hơn. Tăng tốc độ liên kết giúp giảm thời gian đưa bit lên đường truyền, nhưng không loại bỏ độ trễ lan truyền hoặc thời gian xử lý tại các nút.

## 9. Cấu trúc và phạm vi của mạng

Mạng có thể được phân loại theo phạm vi, mục đích và cách kết nối. Một số tên gọi thường gặp:

- **PAN (Personal Area Network):** mạng cá nhân trong phạm vi ngắn, ví dụ kết nối điện thoại với tai nghe.
- **LAN (Local Area Network):** mạng cục bộ trong nhà, văn phòng, phòng máy hoặc một khu vực giới hạn.
- **WLAN (Wireless LAN):** mạng cục bộ sử dụng kết nối không dây, thường dựa trên Wi-Fi.
- **WAN (Wide Area Network):** mạng diện rộng kết nối các mạng hoặc địa điểm ở khoảng cách lớn.
- **Internet:** hệ thống liên mạng toàn cầu, kết nối nhiều mạng độc lập bằng các giao thức chung.

Ranh giới giữa các loại mạng không phải lúc nào cũng được xác định bằng một khoảng cách cố định. Cách phân loại còn phụ thuộc quyền quản lý, công nghệ và mục tiêu triển khai. Chẳng hạn, một doanh nghiệp có thể vận hành nhiều LAN ở các văn phòng rồi kết nối chúng qua hạ tầng WAN.

### Cấu trúc liên kết (topology)

**Topology** mô tả cách các nút và liên kết được sắp xếp. Một số dạng cơ bản gồm:

| Dạng topology | Đặc điểm | Nhận xét |
|---|---|---|
| Điểm-điểm | Hai nút nối trực tiếp với nhau | Dễ hình dung và quản lý cho một kết nối riêng |
| Hình sao (*star*) | Các nút đầu cuối nối về một nút trung tâm | Phổ biến trong LAN dùng switch; nút trung tâm có vai trò quan trọng |
| Dạng bus | Nhiều nút chia sẻ một đường truyền chính | Dễ phát sinh tranh chấp trên môi trường dùng chung; thường gặp trong công nghệ cũ hoặc hệ thống chuyên dụng |
| Dạng vòng (*ring*) | Mỗi nút nối với các nút lân cận tạo thành vòng | Cách chuyển tiếp và xử lý lỗi phụ thuộc công nghệ cụ thể |
| Dạng lưới (*mesh*) | Nhiều nút có nhiều đường kết nối dự phòng | Tăng khả năng có tuyến thay thế nhưng tốn liên kết và chi phí quản lý |

Topology vật lý mô tả cách dây cáp và thiết bị được bố trí. Topology logic mô tả cách dữ liệu thực sự di chuyển hoặc cách các thiết bị nhìn thấy quan hệ kết nối. Hai dạng topology này có thể khác nhau. Ví dụ, mạng có cấu trúc vật lý hình sao nhưng có thể tổ chức nhiều mạng logic riêng trên cùng hạ tầng switch.

## 10. Ví dụ: dữ liệu từ máy tính ở nhà đến máy chủ trên Internet

Giả sử người dùng mở trình duyệt trên máy tính xách tay và truy cập một trang web. Một đường đi khái quát có thể gồm:

1. Trình duyệt tạo yêu cầu và chuyển dữ liệu cho ngăn xếp mạng của hệ điều hành.
2. Hệ điều hành chọn giao diện Wi-Fi đang kết nối với mạng gia đình.
3. Giao diện Wi-Fi phát tín hiệu đến điểm truy cập không dây, thường được tích hợp trong router gia đình.
4. Router chuyển tiếp dữ liệu từ mạng gia đình đến thiết bị của nhà cung cấp dịch vụ Internet (ISP).
5. Dữ liệu đi qua nhiều router và liên kết của ISP hoặc các mạng trung gian.
6. Router ở phía mạng đích chuyển dữ liệu đến mạng của máy chủ.
7. Giao diện mạng của máy chủ nhận dữ liệu và chuyển dữ liệu lên hệ điều hành, sau đó đến ứng dụng web.

Đường về của phản hồi cũng đi qua các giao diện và liên kết. Tuyến chiều về có thể khác tuyến chiều đi. Trong mô hình thực tế, DNS có thể được dùng để tìm địa chỉ của máy chủ, còn TCP hoặc QUIC và IP tham gia vào việc vận chuyển dữ liệu; các cơ chế này sẽ được trình bày sâu hơn trong các bài về giao thức mạng.

Ví dụ này cho thấy nhiều lớp thành phần phối hợp: ứng dụng tạo dữ liệu, hệ điều hành xử lý giao thức, giao diện kết nối máy với liên kết, môi trường truyền dẫn mang tín hiệu và các nút trung gian đưa dữ liệu qua nhiều chặng.

## 11. Cách đọc và phân tích một sơ đồ mạng

Khi đọc sơ đồ mạng, hãy thực hiện theo trình tự:

1. **Xác định các nút:** tìm máy đầu cuối, máy chủ, switch, router, điểm truy cập và các thiết bị khác.
2. **Xác định giao diện:** tìm các điểm kết nối trên từng thiết bị; chú ý một thiết bị có thể có nhiều giao diện.
3. **Theo dõi liên kết:** nối các giao diện theo từng đoạn mạng và xác định môi trường truyền dẫn nếu sơ đồ có thể hiện.
4. **Tìm đường đi:** lần theo các liên kết và nút trung gian từ nguồn đến đích.
5. **Xác định điểm có thể gây gián đoạn:** một liên kết hỏng, giao diện tắt hoặc nút trung gian ngừng hoạt động có thể làm đứt một hoặc nhiều đường đi.
6. **Đánh giá đặc tính:** xem xét tốc độ, độ trễ, môi trường dùng chung, nhiễu và khả năng có đường dự phòng.

Khi chẩn đoán lỗi kết nối, cần xác định phạm vi lỗi trước khi thay đổi cấu hình. Ví dụ, nếu máy tính không truy cập được máy chủ, hãy kiểm tra trạng thái giao diện cục bộ, kết nối đến điểm truy cập hoặc switch, khả năng đi đến router và trạng thái các chặng tiếp theo. Một liên kết đang hoạt động chỉ chứng minh được một phần đường đi; nó không bảo đảm toàn bộ kết nối đầu-cuối hoạt động.

## 12. Những nhầm lẫn thường gặp

**Coi thiết bị và giao diện là một.** Thiết bị là hệ thống vật lý hoặc logic; giao diện là điểm mà thiết bị tham gia vào một mạng. Một máy có thể có nhiều giao diện.

**Coi liên kết là toàn bộ đường đi.** Liên kết chỉ mô tả kết nối trên một chặng. Đường đi đầu-cuối thường gồm nhiều liên kết và nút trung gian.

**Coi đường truyền và liên kết là cùng một khái niệm.** Đường truyền hoặc môi trường truyền dẫn mang tín hiệu; liên kết mô tả kết nối giữa các điểm tham gia và có thể bao gồm những quy tắc hoạt động của kết nối đó.

**Cho rằng tốc độ danh định chính là tốc độ ứng dụng nhận được.** Thông lượng và thông lượng hữu ích còn bị ảnh hưởng bởi tiêu đề giao thức, tranh chấp tài nguyên, lỗi, truyền lại và thời gian xử lý.

**Cho rằng Wi-Fi kết nối trực tiếp mọi thiết bị với Internet.** Wi-Fi thường chỉ là chặng không dây giữa thiết bị và điểm truy cập. Dữ liệu vẫn có thể đi qua switch, router và nhiều liên kết có dây trước khi đến máy chủ.

**Cho rằng một kết nối đang hoạt động đồng nghĩa ứng dụng sẽ truy cập được.** Kết nối vật lý hoặc liên kết có thể hoạt động trong khi cấu hình địa chỉ, định tuyến, phân giải tên hoặc dịch vụ ứng dụng vẫn gặp lỗi.

## Ghi nhớ

Mạng máy tính cho phép các thiết bị trao đổi dữ liệu theo giao thức chung. Nút mạng là thành phần tham gia gửi, nhận hoặc chuyển tiếp dữ liệu; giao diện mạng là điểm kết nối của nút; liên kết nối các giao diện; môi trường truyền dẫn mang tín hiệu qua từng chặng. Một đường đi đầu-cuối thường kết hợp nhiều liên kết và nút trung gian. Khi phân tích mạng, cần xem xét đồng thời cấu trúc kết nối, loại đường truyền và các đặc tính như tốc độ, thông lượng, độ trễ, jitter và mất gói. Đây là nền tảng để học tiếp về Ethernet, IP, TCP, UDP và lập trình mạng.
