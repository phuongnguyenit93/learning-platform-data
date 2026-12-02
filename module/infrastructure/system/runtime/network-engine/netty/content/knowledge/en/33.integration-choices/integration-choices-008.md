# Dùng chung hay tách EventLoop giữa các thành phần

Khi một ứng dụng Netty có nhiều thành phần mạng, chẳng hạn API công khai, API quản trị, client gọi dịch vụ bên ngoài và các kết nối nội bộ, kiến trúc cần quyết định những thành phần nào dùng chung **EventLoopGroup** và những thành phần nào có nhóm I/O riêng. Quyết định này ảnh hưởng trực tiếp đến độ trễ, khả năng chịu tải, mức độ cô lập sự cố và cách quản lý vòng đời tài nguyên.

Nguyên tắc quan trọng là: một **EventLoop** có thể phục vụ nhiều **Channel**, còn một **EventLoopGroup** quản lý nhiều **EventLoop**. Chia sẻ nhóm giúp tiết kiệm thread và đơn giản hóa vận hành. Tách nhóm tạo ranh giới tài nguyên rõ hơn khi các luồng công việc có tải, yêu cầu độ trễ hoặc vòng đời khác nhau. Cần chọn dựa trên đặc tính tải và số liệu quan sát được, không dựa trên số lượng thành phần trong sơ đồ kiến trúc.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt **EventLoop**, **EventLoopGroup** và **Channel**, đồng thời mô tả quan hệ giữa chúng.
- Giải thích điều gì xảy ra khi nhiều server, client hoặc thành phần ứng dụng dùng chung một **EventLoopGroup**.
- Chọn giữa chia sẻ và tách nhóm I/O dựa trên tải, độ trễ, mức độ tin cậy và vòng đời.
- Nhận diện rủi ro khi một handler chặn event loop hoặc đưa quá nhiều công việc vào hàng đợi.
- Tổ chức việc khởi tạo, giám sát và đóng các nhóm event loop đúng cách.

## 1. Hiểu đúng EventLoop và EventLoopGroup

**Channel** đại diện cho một kết nối hoặc một kênh I/O. Với TCP, mỗi kết nối đã được chấp nhận thường có một channel riêng; socket lắng nghe cũng có channel riêng. Với UDP, channel thường đại diện cho socket datagram và có thể trao đổi dữ liệu với nhiều địa chỉ từ xa.

**EventLoop** là vòng lặp xử lý I/O và các tác vụ được lên lịch. Trong transport NIO, nó thường gắn với một thread xử lý việc chọn sự kiện I/O, gọi các callback tương ứng và chạy các tác vụ nằm trong hàng đợi. Mô hình này giúp Netty tránh tạo một thread cho mỗi kết nối.

**EventLoopGroup** quản lý một tập hợp các event loop. Khi channel được đăng ký vào group, group chọn một event loop để phục vụ channel đó. Sau khi đăng ký, channel gắn với event loop đã chọn trong vòng đời đăng ký của nó. Một event loop có thể phục vụ nhiều channel.

~~~mermaid
flowchart TB
    G["EventLoopGroup"]
    G --> L1["EventLoop A · thread A"]
    G --> L2["EventLoop B · thread B"]
    G --> L3["EventLoop C · thread C"]
    L1 --> C1["Channel 1"]
    L1 --> C2["Channel 2"]
    L2 --> C3["Channel 3"]
    L2 --> C4["Channel 4"]
    L3 --> C5["Channel 5"]
~~~

Sơ đồ minh họa một group có ba event loop. Mỗi channel được gắn với một loop; nhiều channel có thể cùng dùng một loop. Việc group chọn loop nào do cơ chế chọn của group quyết định. Không nên xây dựng giả định rằng mỗi thành phần ứng dụng luôn nhận một thread riêng, hoặc số channel sẽ được chia đều tuyệt đối giữa các loop.

Với pipeline thông thường, các handler được gọi trên event loop của channel. Vì vậy, những handler của nhiều channel cùng gắn với một event loop có thể lần lượt chạy trên cùng một thread. Đây là cơ sở để Netty giảm chi phí đồng bộ hóa và chuyển đổi thread. Một handler được cấu hình dùng executor riêng là trường hợp khác; phần đó được trình bày ở mục 6.

### EventLoopGroup không phải là một EventLoop duy nhất

Trong trao đổi kiến trúc, cụm từ “dùng chung EventLoop” đôi khi được dùng để nói về hai quyết định khác nhau:

1. **Dùng chung EventLoopGroup:** nhiều thành phần đăng ký channel vào cùng một nhóm. Group có thể có nhiều event loop và phân công các channel vào các loop đó.
2. **Cùng chạy trên một EventLoop cụ thể:** các channel được gắn vào cùng một loop và vì thế dùng chung thread xử lý I/O của loop đó.

Thông thường, ứng dụng chia sẻ ở cấp **EventLoopGroup**, để Netty chọn loop phù hợp cho từng channel. Khi nhiều channel được gắn vào cùng một loop, chúng vẫn chia sẻ năng lực xử lý của thread đó. Nếu cần một ranh giới phân bổ tài nguyên có thể dự đoán giữa hai nhóm thành phần, hãy cân nhắc tạo các group riêng.

## 2. Chia sẻ nhóm I/O có ý nghĩa gì?

Giả sử một ứng dụng có ba thành phần:

- API công khai nhận kết nối từ người dùng.
- API nội bộ trao đổi dữ liệu với các dịch vụ trong cùng hệ thống.
- Client Netty tạo kết nối đi tới một dịch vụ thanh toán.

Nếu cả ba dùng chung một **EventLoopGroup**, các channel của chúng được đăng ký vào cùng một tập event loop. Một số channel của API công khai có thể ở loop A, một số channel nội bộ ở loop B, và channel client đi ra cũng có thể được phân vào một trong các loop của group. Thành phần ứng dụng không sở hữu một thread riêng chỉ vì nó có một **Bootstrap** hoặc **ServerBootstrap** riêng.

~~~mermaid
flowchart TB
    G["Shared I/O EventLoopGroup"]
    API["Public API channels"] --> G
    INT["Internal API channels"] --> G
    OUT["Outbound client channels"] --> G
    G --> A["EventLoop A"]
    G --> B["EventLoop B"]
    G --> C["EventLoop C"]
~~~

Chia sẻ như vậy thường phù hợp khi các thành phần có những đặc điểm tương đồng:

- Handler chủ yếu thực hiện I/O bất đồng bộ và xử lý nhanh.
- Tải của các thành phần không tạo ra sự cạnh tranh đáng kể cho cùng một thread.
- Chúng có yêu cầu độ trễ và mức độ ưu tiên tương tự.
- Chúng có thể dùng chung chính sách cấu hình, giám sát và thời điểm đóng tài nguyên.

Chia sẻ không có nghĩa là mọi channel chạy trên cùng một thread. Ngược lại, nó cũng không bảo đảm mỗi thành phần sẽ được cấp một phần cố định của group. Nếu API công khai có một đợt tăng tải lớn, các channel của nó có thể chiếm nhiều năng lực xử lý trong group và làm tăng độ trễ của thành phần khác.

## 3. Khi nào nên dùng chung?

Dùng chung group là lựa chọn khởi đầu hợp lý cho các thành phần I/O có cùng đặc tính vận hành. Nó giúp giảm số thread, giảm số cấu hình cần theo dõi và tránh tạo nhiều pool nhỏ khó sử dụng hết năng lực.

Ví dụ, một ứng dụng có nhiều server nội bộ cùng phục vụ các kết nối TCP ngắn, handler không chặn và cùng yêu cầu độ trễ. Các server này có thể dùng chung worker group. Một **Bootstrap** client gọi dịch vụ nội bộ cũng có thể dùng group đó nếu tải và yêu cầu vận hành tương đồng.

~~~java
EventLoopGroup bossGroup = new NioEventLoopGroup(1);
EventLoopGroup sharedIoGroup = new NioEventLoopGroup();

ServerBootstrap publicApi = new ServerBootstrap()
    .group(bossGroup, sharedIoGroup)
    .channel(NioServerSocketChannel.class)
    .childHandler(new PublicApiInitializer());

ServerBootstrap internalApi = new ServerBootstrap()
    .group(bossGroup, sharedIoGroup)
    .channel(NioServerSocketChannel.class)
    .childHandler(new InternalApiInitializer());

Bootstrap upstreamClient = new Bootstrap()
    .group(sharedIoGroup)
    .channel(NioSocketChannel.class)
    .handler(new UpstreamClientInitializer());

// Khởi động các bootstrap tại đây.
// Chủ sở hữu vòng đời ứng dụng đóng các channel trước,
// sau đó shutdown mỗi group đúng một lần.
~~~

Các lớp **PublicApiInitializer**, **InternalApiInitializer** và **UpstreamClientInitializer** là lớp cấu hình pipeline do ứng dụng định nghĩa. Ví dụ tập trung vào việc truyền cùng một **sharedIoGroup** cho nhiều bootstrap. **bossGroup** nhận kết nối mới cho server; **sharedIoGroup** phục vụ các channel con đã được chấp nhận và channel client đi ra.

Lợi ích chính:

- Ít thread hơn so với việc tạo một group riêng cho từng thành phần.
- Cấu hình số event loop và giám sát tập trung.
- Tận dụng tốt hơn năng lực xử lý khi tải giữa các thành phần thay đổi theo thời gian.
- Dễ dùng chung cơ chế khởi tạo và đóng tài nguyên ở cấp ứng dụng.

Chỉ nên chia sẻ khi các handler không chặn event loop. Một handler gọi truy vấn cơ sở dữ liệu đồng bộ, chờ khóa lâu, đọc file đồng bộ hoặc thực hiện tính toán kéo dài có thể làm thread xử lý I/O ngừng phục vụ mọi channel đang gắn với loop đó. Khi group được chia sẻ, tác động có thể lan sang nhiều thành phần.

## 4. Khi nào nên tách EventLoopGroup?

Tách group tạo ra các tập event loop và thread riêng. Điều này hữu ích khi cần giới hạn ảnh hưởng qua lại giữa các thành phần.

~~~mermaid
flowchart TB
    API["Public API"] --> PG["Public I/O group"]
    ADMIN["Admin API"] --> AG["Admin I/O group"]
    UP["Upstream client"] --> UG["Outbound I/O group"]
    PG --> P1["Public loop A"]
    PG --> P2["Public loop B"]
    AG --> A1["Admin loop A"]
    UG --> U1["Outbound loop A"]
    UG --> U2["Outbound loop B"]
~~~

Các dấu hiệu nên cân nhắc tách:

- **Yêu cầu độ trễ khác nhau:** API giao dịch cần độ trễ ổn định, trong khi kết nối đồng bộ dữ liệu có thể tạo tải theo đợt.
- **Mức độ tin cậy khác nhau:** một thành phần tích hợp bên ngoài hoặc thành phần có handler chưa được kiểm soát tốt không nên dễ dàng làm chậm luồng quan trọng.
- **Mẫu tải khác nhau:** một nhóm có nhiều kết nối dài hạn, lưu lượng liên tục; nhóm khác có nhiều kết nối ngắn và tăng giảm đột ngột.
- **Cần điều chỉnh độc lập:** mỗi nhóm cần số event loop, cấu hình transport hoặc chính sách giám sát khác nhau.
- **Vòng đời khác nhau:** một thành phần được triển khai, khởi động lại hoặc dừng độc lập và cần đóng tài nguyên mạng riêng.
- **Cần giới hạn miền ảnh hưởng:** sự cố hoặc tải tăng bất thường của một thành phần không nên làm các thành phần khác cùng chia sẻ event loop bị chậm theo.

Ví dụ, API thanh toán có mục tiêu độ trễ nghiêm ngặt, còn client đồng bộ báo cáo chạy theo đợt. Tách group có thể giúp tải đồng bộ báo cáo ít cạnh tranh thread I/O với API thanh toán. Tuy vậy, group riêng không tự động bảo đảm chất lượng dịch vụ: hai nhóm vẫn dùng chung CPU, bộ nhớ, garbage collector, card mạng và các tài nguyên của tiến trình. Cần kết hợp giới hạn tải, backpressure, timeout và đo đạc.

Không nên tạo một **EventLoopGroup** cho từng channel hoặc từng kết nối. Mỗi group có thread và chi phí quản lý riêng. Quá nhiều group nhỏ làm tăng số thread, chuyển đổi ngữ cảnh, chi phí bộ nhớ và độ phức tạp khi shutdown; chúng cũng có thể tranh chấp CPU mà không tăng thông lượng.

## 5. So sánh các lựa chọn

| Tiêu chí | Dùng chung một EventLoopGroup | Tách thành nhiều EventLoopGroup |
|---|---|---|
| Số thread | Thường ít hơn | Thường nhiều hơn |
| Sử dụng tài nguyên | Dễ chia sẻ năng lực giữa các thành phần | Có ranh giới pool rõ hơn, nhưng có thể dư hoặc thiếu thread giữa các pool |
| Cô lập tải | Thấp hơn; các channel có thể cùng cạnh tranh loop | Tốt hơn ở cấp thread pool |
| Điều chỉnh cấu hình | Tập trung, đơn giản | Có thể điều chỉnh từng thành phần |
| Vận hành và shutdown | Cần một chủ sở hữu chung rõ ràng | Cần quản lý vòng đời từng group |
| Độ phức tạp | Thấp hơn | Cao hơn |
| Trường hợp phù hợp | Thành phần có tải và yêu cầu tương tự, handler ngắn | Thành phần có tải, độ ưu tiên hoặc vòng đời khác nhau |

| Tình huống | Hướng lựa chọn ban đầu |
|---|---|
| Nhiều server nội bộ, handler nhanh, cùng mục tiêu độ trễ | Dùng chung worker group |
| Client đi ra và server nội bộ có tải ổn định, tương đồng | Có thể dùng chung group |
| API giao dịch và tác vụ đồng bộ theo đợt | Cân nhắc tách group |
| Thành phần tích hợp bên ngoài có lưu lượng khó dự đoán | Cân nhắc group riêng và giới hạn tải |
| Handler cần gọi thư viện blocking | Offload sang executor chuyên dụng; đánh giá tách group nếu vẫn có cạnh tranh I/O |
| Mỗi kết nối cần một group | Không chọn; dùng group dùng chung cho nhiều channel |

## 6. Tách công việc blocking khỏi event loop

Tách **EventLoopGroup** giữa các thành phần không phải cách duy nhất để xử lý công việc chậm. Nếu vấn đề nằm ở một handler cụ thể, có thể cấu hình handler chạy trên **EventExecutorGroup** riêng trong pipeline. Đây là executor xử lý callback của handler, không phải nhóm event loop I/O của channel.

~~~java
EventExecutorGroup blockingHandlers = new DefaultEventExecutorGroup(8);

pipeline.addLast("decoder", new RequestDecoder());
pipeline.addLast(
    blockingHandlers,
    "legacyStore",
    new LegacyStoreHandler()
);
pipeline.addLast("encoder", new ResponseEncoder());
~~~

Trong ví dụ, **LegacyStoreHandler** được thực thi trên executor group riêng. Cách này có thể bảo vệ event loop khỏi một đoạn xử lý blocking. Cần thiết kế cẩn thận vì callback của handler không còn chạy trên thread event loop của channel. Hãy kiểm tra tính thread-safe của trạng thái handler, thứ tự xử lý, cách chuyển tiếp sự kiện và giới hạn hàng đợi của executor.

Nếu handler nhận một **ByteBuf** rồi chuyển việc xử lý sang tác vụ bất đồng bộ tự quản lý, phải bảo đảm buffer còn hiệu lực trong suốt thời gian tác vụ sử dụng nó. Có thể cần **retain()** trước khi chuyển quyền sử dụng và **release()** đúng một lần khi hoàn tất. Nếu không quản lý reference count, việc offload có thể gây lỗi truy cập buffer đã giải phóng hoặc rò rỉ bộ nhớ.

Đối với công việc CPU nặng, hãy dùng pool có giới hạn và đo thời gian xử lý. Đối với công việc blocking, dùng executor chuyên dụng hoặc API bất đồng bộ của thư viện bên dưới. Không đưa công việc vào một hàng đợi không giới hạn: khi tốc độ nhận lớn hơn tốc độ xử lý, hàng đợi sẽ tăng, làm bộ nhớ tiêu thụ tăng và độ trễ kéo dài.

Một số nguyên tắc thực hành:

- Không gọi **Future.get()**, **join()** hoặc thao tác chờ đồng bộ trên event loop nếu kết quả phụ thuộc vào công việc khác.
- Không thực hiện truy cập file, truy vấn cơ sở dữ liệu hoặc gọi HTTP đồng bộ trong handler I/O.
- Giữ callback trên event loop ngắn; chỉ cập nhật trạng thái nhỏ và lên lịch công việc cần thiết.
- Khi chuyển về xử lý trên channel, dùng executor/event loop phù hợp và kiểm tra channel vẫn còn mở.
- Nếu handler được dùng chung giữa nhiều channel, chỉ chia sẻ instance khi handler an toàn luồng và được thiết kế phù hợp, ví dụ có đánh dấu **@Sharable** khi đáp ứng điều kiện của Netty.

## 7. Kết hợp lựa chọn group với backpressure

Chia sẻ group làm tăng khả năng các thành phần cùng cạnh tranh năng lực xử lý. Tách group có thể giới hạn phạm vi cạnh tranh thread, nhưng không thay thế backpressure. Mỗi thành phần vẫn phải kiểm soát tốc độ nhận, tốc độ xử lý và lượng dữ liệu đang chờ.

Với inbound, ứng dụng có thể tạm dừng đọc khi hàng đợi xử lý đã đạt ngưỡng, chẳng hạn điều chỉnh **ChannelConfig.setAutoRead(false)** và bật đọc lại khi backlog giảm. Với outbound, cần theo dõi **Channel.isWritable()** và các ngưỡng write buffer watermark để hạn chế ghi thêm khi channel đang quá tải.

~~~mermaid
flowchart TD
    IN["Dữ liệu đến"] --> Q{"Backlog dưới ngưỡng?"}
    Q -->|Có| READ["Tiếp tục nhận và xử lý"]
    Q -->|Không| PAUSE["Tạm dừng đọc hoặc giảm tốc"]
    READ --> DONE["Xử lý xong, giải phóng tài nguyên"]
    PAUSE --> DRAIN["Worker xử lý backlog"]
    DRAIN --> LOW{"Backlog đã giảm?"}
    LOW -->|Có| RESUME["Bật đọc lại"]
    LOW -->|Chưa| DRAIN
    RESUME --> IN
~~~

Khi dùng chung group, hãy xem xét tải tổng hợp và độ trễ của từng thành phần. Một thành phần có thể không làm event loop bị block nhưng vẫn tạo ra quá nhiều tác vụ nhỏ, khiến hàng đợi event loop tăng. Khi đó, việc chia sẻ vẫn có thể gây chậm chéo. Tách group, giới hạn tốc độ, giới hạn số kết nối và giới hạn hàng đợi là các biện pháp có thể kết hợp.

## 8. Quản lý vòng đời của group dùng chung

Một **EventLoopGroup** có thể được truyền cho nhiều **Bootstrap** hoặc **ServerBootstrap**. Khi làm vậy, cần có một chủ sở hữu vòng đời duy nhất chịu trách nhiệm đóng group. Không để từng thành phần tự gọi **shutdownGracefully()** trên group dùng chung, vì thành phần dừng trước có thể làm các thành phần còn lại mất khả năng đăng ký channel hoặc xử lý I/O.

Trình tự dừng ứng dụng thường gồm:

1. Ngừng nhận công việc mới và ngừng chấp nhận kết nối mới ở các server.
2. Đóng hoặc chờ hoàn tất các channel theo chính sách shutdown của ứng dụng.
3. Đóng các client channel và giải phóng tài nguyên phụ thuộc.
4. Gọi **shutdownGracefully()** một lần cho mỗi group do ứng dụng sở hữu và chờ hoàn tất ở thread quản lý vòng đời.

Không chờ shutdown đồng bộ từ chính event loop đang cần thực hiện việc đóng. Tránh gọi **sync()** hoặc thao tác chặn tương tự trong callback I/O. Nếu framework quản lý group thay cho ứng dụng, tuân theo hợp đồng vòng đời của framework và không tự đóng tài nguyên do framework sở hữu.

Khi tách group, mỗi group cần có chủ sở hữu và chính sách shutdown rõ ràng. Nếu một thành phần được phép dừng độc lập, chỉ group riêng của thành phần đó mới nên được đóng tại thời điểm ấy. Các group chia sẻ vẫn do chủ sở hữu chung quản lý.

## 9. Quan sát trước khi thay đổi kiến trúc

Không nên quyết định tách group chỉ vì thấy số lượng channel tăng. Hãy đo hành vi thực tế và tìm nguyên nhân gây trễ.

Các chỉ số nên theo dõi:

- Độ trễ xử lý và thời gian phản hồi theo từng thành phần, đặc biệt là p95 và p99.
- Thông lượng, số channel hoạt động, số kết nối mới và tỷ lệ đóng kết nối.
- Thời gian chạy của handler, thời gian tác vụ nằm trong hàng đợi và độ trễ lập lịch trên event loop.
- Số tác vụ pending, backlog của executor và tỷ lệ từ chối tác vụ nếu có giới hạn.
- Mức sử dụng CPU, thời gian garbage collection và mức tiêu thụ bộ nhớ.
- Số lần channel không writable, thời gian bị backpressure và lượng dữ liệu chờ ghi.

Một quy trình đánh giá thực tế:

1. Ghi nhận đường cơ sở khi các thành phần đang dùng cấu hình hiện tại.
2. Xác định thành phần nào có tải tăng đồng thời với độ trễ của thành phần khác.
3. Kiểm tra handler có blocking, vòng lặp CPU dài hoặc hàng đợi tăng không.
4. Sửa công việc blocking và giới hạn hàng đợi trước; đo lại.
5. Nếu vẫn có cạnh tranh I/O đáng kể và yêu cầu cô lập rõ ràng, tách group cho thành phần phù hợp.
6. Chạy lại tải đại diện, so sánh độ trễ, thông lượng, CPU, số thread và hành vi shutdown.

Việc tách group có hiệu quả khi giảm được ảnh hưởng chéo mà không tạo thêm chi phí thread quá lớn. Nếu độ trễ không cải thiện hoặc CPU tăng mạnh, cần xem lại kích thước group, số lượng group và bản chất nút thắt.

## 10. Một số lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Tạo group mới cho mỗi kết nối | Số thread và chi phí quản lý tăng nhanh | Dùng một số group có vòng đời rõ ràng cho nhiều channel |
| Chia sẻ group giữa các thành phần có handler blocking | Một loop bị chặn có thể làm chậm nhiều channel và thành phần | Loại bỏ blocking hoặc offload; cân nhắc tách group |
| Nghĩ rằng mỗi bootstrap có thread riêng | Đánh giá sai mức độ cô lập | Theo dõi group thực tế được truyền vào bootstrap |
| Mỗi thành phần tự shutdown group dùng chung | Thành phần khác bị ngắt I/O ngoài ý muốn | Giao quyền sở hữu group cho tầng ứng dụng |
| Tách quá nhiều group nhưng không đo tải | Dư thread, tăng chuyển đổi ngữ cảnh và khó vận hành | Chỉ tách theo ranh giới tải hoặc vòng đời có căn cứ |
| Offload vào executor có hàng đợi không giới hạn | Backlog và bộ nhớ có thể tăng không kiểm soát | Đặt giới hạn, timeout, backpressure và chính sách từ chối |
| Chỉ nhìn CPU tổng thể | Bỏ sót một event loop riêng lẻ đang quá tải | Theo dõi độ trễ và hàng đợi theo group/loop/thành phần |

## 11. Bài tập thiết kế

Một dịch vụ Netty có ba luồng:

- **public-api**: nhận nhiều kết nối TCP, handler giải mã và kiểm tra dữ liệu nhanh.
- **report-sync**: kết nối tới hệ thống đối tác, thường tăng lưu lượng mạnh vào cuối mỗi giờ.
- **admin-api**: ít kết nối, cần hoạt động được khi **report-sync** đang quá tải.

Hãy đề xuất cách bố trí group và giải thích lựa chọn.

Một phương án khởi đầu có thể là:

- Dùng **publicIoGroup** cho API công khai.
- Dùng **reportIoGroup** cho client đồng bộ báo cáo, kết hợp giới hạn số kết nối, timeout và backpressure.
- Dùng **adminIoGroup** riêng nếu yêu cầu quản trị cần tiếp tục đáp ứng trong lúc các luồng khác tăng tải.
- Dùng **bossGroup** riêng để nhận kết nối cho các server; worker group của từng server được chọn theo ranh giới tải đã xác định.
- Chuyển các thao tác blocking của báo cáo sang executor chuyên dụng có giới hạn, kể cả khi đã tách **reportIoGroup**.

Đây là phương án ưu tiên cô lập. Nếu đo tải cho thấy **public-api** và **admin-api** có lưu lượng nhỏ, handler nhanh và không có yêu cầu cô lập nghiêm ngặt, hai thành phần có thể dùng chung group để giảm số thread. Hãy ghi rõ giả định, ngưỡng tải, cách theo dõi và điều kiện khiến bạn sẽ tách hoặc gộp lại group.

## 12. Tự kiểm tra

1. Một **EventLoopGroup** có ba event loop và phục vụ ba mươi channel. Có phải mỗi channel có một thread riêng không? Vì sao?
2. Hai **Bootstrap** dùng chung một **EventLoopGroup**. Điều đó có bảo đảm channel của chúng chạy trên cùng một event loop không?
3. Một handler của client gọi API cơ sở dữ liệu đồng bộ. Những channel nào có thể bị ảnh hưởng nếu client và server dùng chung group?
4. Khi nào nên dùng **DefaultEventExecutorGroup** cho một handler, và điều gì cần kiểm tra khi handler chuyển sang executor khác?
5. Vì sao tách **EventLoopGroup** không thay thế backpressure hoặc giới hạn hàng đợi?
6. Ai nên gọi **shutdownGracefully()** khi nhiều thành phần dùng chung một group?

### Gợi ý đáp án

1. Không. Một event loop có thể phục vụ nhiều channel; thread gắn với loop xử lý các sự kiện của những channel đó.
2. Không. Group chọn event loop cho từng channel. Các channel có thể được phân vào những loop khác nhau trong cùng group.
3. Các channel đang gắn với cùng event loop bị chặn trực tiếp; khi nhiều thành phần chia sẻ group, độ trễ của thành phần khác cũng có thể tăng do cạnh tranh thread hoặc hàng đợi.
4. Dùng khi một handler cần xử lý blocking hoặc công việc riêng khỏi event loop. Cần kiểm tra thread safety, thứ tự callback, cách chuyển tiếp sự kiện, reference count của **ByteBuf** và giới hạn hàng đợi.
5. Các group vẫn dùng chung CPU, bộ nhớ và tài nguyên tiến trình. Nếu đầu vào vượt tốc độ xử lý, backlog vẫn tăng trong từng group.
6. Chủ sở hữu vòng đời ở cấp ứng dụng hoặc thành phần quản lý group. Mỗi group dùng chung chỉ được shutdown theo một chính sách thống nhất.

## Kết luận vận hành

Hãy bắt đầu bằng một số ít **EventLoopGroup** có vòng đời rõ ràng. Cho các thành phần có tải tương đồng và handler ngắn dùng chung group. Tách group khi có nhu cầu cô lập độ trễ, tải, mức độ tin cậy hoặc vòng đời được xác nhận bằng yêu cầu và số liệu. Giữ event loop không bị chặn, giới hạn backlog, triển khai backpressure và theo dõi từng thành phần để quyết định có căn cứ.
