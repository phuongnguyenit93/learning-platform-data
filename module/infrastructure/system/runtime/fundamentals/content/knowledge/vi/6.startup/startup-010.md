# Phân biệt khởi động lạnh, khởi động ấm và thời gian làm nóng

Một dịch vụ vừa được khởi chạy có thể mất vài giây để nhận yêu cầu đầu tiên, trong khi những yêu cầu tiếp theo phản hồi nhanh hơn nhiều. Một ứng dụng khác có thể khởi động lại rất nhanh vì tái sử dụng dữ liệu đã lưu, nhưng vẫn cần một khoảng thời gian để bộ nhớ đệm, kết nối và các cấu trúc nội bộ đạt trạng thái ổn định. Những hiện tượng đó thường được mô tả bằng ba khái niệm: **khởi động lạnh** (*cold start*), **khởi động ấm** (*warm start*) và **thời gian làm nóng** (*warm-up time*).

Bài thuộc chương **Khởi động** của module **RUNTIME_FUNDAMENTALS — Tìm hiểu runtime độc lập với ngôn ngữ lập trình**. Trong phạm vi này, *runtime* là các cơ chế hỗ trợ **chương trình và phần mềm nói chung trong lúc thực thi**, không thuộc riêng một ngôn ngữ. Vì vậy, bài xem xét khởi động ở nhiều tầng: máy tính/hệ điều hành, máy ảo/container, tiến trình ứng dụng và dịch vụ. Các tên gọi *cold start* và *warm start* có thể được dùng hơi khác nhau giữa các lĩnh vực; điều quan trọng là xác định **trạng thái nào được giữ lại và công việc khởi tạo nào phải thực hiện lại**.

Sau bài học, bạn có thể:

- Phân biệt khởi động lạnh, khởi động ấm và giai đoạn làm nóng sau khi tiến trình đã bắt đầu.
- Xác định khởi động đang được nói đến ở tầng máy, hệ điều hành, VM/container, ứng dụng hay một yêu cầu xử lý.
- Phân tích các nguồn gây chậm như nạp thư viện, khởi tạo cấu trúc, kết nối dịch vụ, cache lạnh và biên dịch/tối ưu trong lúc chạy.
- Thiết kế cách đo thời gian khởi động, thời điểm sẵn sàng và thời gian đạt hiệu năng ổn định.
- Lựa chọn chiến lược làm nóng phù hợp mà vẫn bảo đảm an toàn dữ liệu và chất lượng dịch vụ.

## 1. Ba khái niệm và ranh giới cần phân biệt

### 1.1. Khởi động lạnh

**Khởi động lạnh** là lần khởi động mà môi trường phải thực hiện phần lớn công việc khởi tạo cần thiết vì không có hoặc không thể dùng lại trạng thái đã chuẩn bị ở lần trước theo hợp đồng đang xét. Ví dụ:

- Một máy vừa được cấp nguồn và phải khởi tạo phần cứng, firmware rồi nạp hệ điều hành.
- Một tiến trình ứng dụng mới được tạo, phải nạp mã, thư viện và khởi tạo cấu trúc runtime.
- Một VM/container instance mới được tạo, cần chuẩn bị môi trường và chạy tiến trình ứng dụng.
- Một hàm dịch vụ theo mô hình thực thi ngắn hạn được khởi tạo trên một môi trường chưa có instance sẵn sàng để phục vụ.

“Lạnh” **không có nghĩa mọi thứ đều trống hoàn toàn**. Dữ liệu có thể còn trong ổ đĩa, image container có thể đã được tải, hệ điều hành có thể còn cache trang, hoặc một dịch vụ bên ngoài vẫn hoạt động. Từ này mô tả mức độ phải khởi tạo lại **so với trạng thái có thể tái sử dụng**, không phải khẳng định toàn bộ máy bắt đầu từ số không.

### 1.2. Khởi động ấm

**Khởi động ấm** là lần khởi động có thể tận dụng một phần trạng thái, dữ liệu hoặc tài nguyên đã được chuẩn bị trước đó. Tùy hệ thống, phần được giữ lại có thể là:

- Cache trên đĩa hoặc trong hệ điều hành.
- Image, lớp filesystem hoặc thư viện đã có sẵn trên host.
- Dữ liệu cấu hình, chỉ mục hoặc checkpoint được lưu bền vững.
- Một môi trường thực thi hoặc tiến trình còn sống có thể tiếp tục xử lý yêu cầu mới.
- Một phần trạng thái VM được giữ hoặc khôi phục theo tính năng hạ tầng.

Khởi động ấm thường giảm lượng công việc phải làm trước khi sẵn sàng. Tuy nhiên, **ấm không đồng nghĩa không cần khởi tạo**. Tiến trình mới vẫn phải tạo bộ nhớ và cấu trúc riêng của nó; kết nối có thể đã hết hạn; cache cũ có thể cần xác thực hoặc làm mới.

### 1.3. Thời gian làm nóng

**Thời gian làm nóng** (*warm-up time*) là khoảng thời gian sau khi một môi trường hoặc tiến trình bắt đầu hoạt động, trong đó nó thực hiện các công việc để đạt trạng thái phục vụ hoặc hiệu năng mục tiêu. Ví dụ:

- Nạp dữ liệu thường dùng vào cache.
- Tạo kết nối tới cơ sở dữ liệu hoặc các dịch vụ phụ thuộc.
- Khởi tạo pool kết nối, pool luồng hoặc cấu trúc nội bộ.
- Biên dịch hoặc tối ưu một số đường mã khi chạy, nếu runtime có cơ chế đó.
- Nạp plugin, mô hình hoặc tài nguyên lớn theo nhu cầu.
- Chạy kiểm tra và yêu cầu chuẩn bị để phát hiện lỗi trước khi nhận tải thật.

Warm-up không nhất thiết là một giai đoạn tách biệt có một nút bấm. Nó có thể diễn ra **trước khi công bố sẵn sàng**, diễn ra **song song với phục vụ tải**, hoặc được kích hoạt dần theo những yêu cầu đầu tiên.

### 1.4. So sánh nhanh

| Khái niệm | Câu hỏi chính | Trạng thái thường có | Kết quả mong đợi |
|---|---|---|---|
| **Cold start** | Cần tạo mới những gì vì trạng thái cũ không dùng được? | Ít trạng thái có thể tái sử dụng ở tầng đang xét | Khởi tạo môi trường và đạt điều kiện bắt đầu |
| **Warm start** | Có thể tận dụng những gì đã được chuẩn bị? | Có cache, image, checkpoint, instance hoặc tài nguyên còn dùng được | Giảm công việc khởi tạo so với trường hợp lạnh |
| **Warm-up time** | Sau khi bắt đầu, cần bao lâu để đạt mức phục vụ mục tiêu? | Môi trường đã chạy nhưng một số cấu trúc/cache/tác vụ chưa ổn định | Đạt trạng thái sẵn sàng hoặc hiệu năng mục tiêu |

**Cold start/warm start mô tả điều kiện khởi đầu; warm-up time mô tả một khoảng thời gian và công việc sau khi khởi đầu.** Một cold start có thể cần warm-up dài. Một warm start vẫn có thể cần warm-up ngắn hoặc đáng kể.

## 2. Không nhầm khởi động máy với khởi động ứng dụng

Từ *cold boot* và *warm boot* đôi khi được dùng trong ngữ cảnh máy tính. Trong bài này, cần tách tầng để tránh áp dụng nhầm nghĩa.

| Tầng | Khởi động lạnh có thể có nghĩa | Khởi động ấm có thể có nghĩa |
|---|---|---|
| **Máy vật lý** | Bắt đầu từ trạng thái tắt nguồn, firmware và hệ thống được khởi tạo lại | Khởi động lại bằng quy trình reset/reboot trong khi nguồn không bị ngắt hoàn toàn; chi tiết phụ thuộc phần cứng và hệ điều hành |
| **Hệ điều hành** | Khởi động kernel và các dịch vụ từ đầu theo quy trình boot | Reboot hoặc resume theo cơ chế được hỗ trợ; không phải mọi trạng thái của phiên trước đều được giữ |
| **VM** | Tạo/boot VM mới hoặc khởi động từ trạng thái không còn được giữ | Resume VM đang suspend hoặc khôi phục trạng thái đã lưu theo cơ chế hạ tầng |
| **Container** | Tạo instance mới, thiết lập phạm vi cô lập và chạy tiến trình | Khởi chạy lại với image/lớp dữ liệu/cache đã có sẵn, hoặc tiếp tục instance còn sống nếu nền tảng hỗ trợ |
| **Ứng dụng/tiến trình** | Tạo tiến trình mới, khởi tạo cấu trúc và phụ thuộc | Tái sử dụng instance còn sống, trạng thái lưu bền hoặc dữ liệu cache phù hợp |
| **Một yêu cầu xử lý** | Yêu cầu đầu tiên làm phát sinh việc nạp/khởi tạo tài nguyên | Yêu cầu sau tận dụng cấu trúc đã khởi tạo hoặc cache hiện có |

Ví dụ: một máy chủ vẫn bật nhưng dịch vụ bị dừng rồi chạy lại. Đây có thể là **cold start ở tầng tiến trình ứng dụng**, trong khi máy vật lý và hệ điều hành vẫn đang hoạt động, thậm chí cache trang của hệ điều hành còn nóng. Không nên gọi toàn bộ hệ thống là cold boot chỉ vì ứng dụng vừa khởi động lại.

Tương tự, khởi động lại hệ điều hành không bảo đảm một ứng dụng sẽ có warm start. Nếu tiến trình cũ đã kết thúc và dữ liệu cần thiết chỉ tồn tại trong RAM của nó, trạng thái đó không tự được giữ qua reboot.

## 3. Những việc thường xảy ra trong một cold start

Không phải hệ thống nào cũng có đủ mọi bước dưới đây. Danh sách giúp nhận diện các nguồn công việc có thể đóng góp vào thời gian khởi động.

### 3.1. Khởi tạo ở tầng máy và môi trường

Khi một máy hoặc VM bắt đầu từ trạng thái chưa chạy, hạ tầng có thể phải:

1. Khởi tạo phần cứng hoặc thiết bị ảo.
2. Chọn và nạp firmware/bootloader hoặc thành phần khởi động tương ứng.
3. Nạp kernel hệ điều hành và thiết lập các cấu trúc quản lý cơ bản.
4. Khởi động dịch vụ nền, mạng, hệ thống tệp và các thành phần cần thiết.
5. Đưa môi trường vào trạng thái có thể chạy workload.

Nếu ứng dụng chạy trên máy vật lý đã bật hoặc một hệ điều hành đang hoạt động, các bước boot máy/OS không nằm trong thời gian cold start của ứng dụng đó.

### 3.2. Tạo tiến trình và nạp chương trình

Với ứng dụng native, hệ điều hành có thể phải:

- Tạo tiến trình và không gian địa chỉ.
- Nạp/ánh xạ tệp thực thi và các vùng mã, dữ liệu cần thiết.
- Tìm và nạp thư viện chia sẻ phụ thuộc.
- Thiết lập stack, tham số ban đầu, môi trường và thông tin khởi động.
- Chuyển quyền điều khiển đến mã khởi động/runtime rồi đến logic ứng dụng.

Việc ánh xạ tệp không nhất thiết đọc mọi byte vào RAM ngay lập tức. Một số trang chỉ được đưa vào bộ nhớ khi chương trình thực sự truy cập.

### 3.3. Khởi tạo runtime và ứng dụng

Sau khi tiến trình được tạo, các thành phần runtime/ứng dụng có thể:

- Tạo bộ cấp phát, bảng kiểu, metadata, bộ lập lịch tác vụ hoặc vòng lặp sự kiện.
- Đọc cấu hình và kiểm tra biến môi trường, quyền, chứng thư, đường dẫn.
- Nạp mô-đun hoặc plugin.
- Khởi tạo các cấu trúc dữ liệu, cache, chỉ mục, bộ đệm và bộ định tuyến.
- Thiết lập log, tracing, metrics và cơ chế xử lý lỗi.
- Đăng ký dịch vụ, mở cổng mạng hoặc kết nối đến các dịch vụ phụ thuộc.

Một số thành phần được khởi tạo **lười** (*lazy initialization*) khi tính năng tương ứng được gọi lần đầu. Vì vậy, tiến trình có thể báo sẵn sàng nhưng một tính năng hiếm dùng vẫn còn chi phí khởi tạo ở yêu cầu đầu tiên.

### 3.4. Sẵn sàng không đồng nghĩa đã làm nóng hoàn toàn

Một dịch vụ có thể đã:

- Nạp xong cấu hình bắt buộc.
- Mở được cổng và trả lời health check.
- Kết nối được tới cơ sở dữ liệu.

Nhưng cache dữ liệu thường dùng có thể còn rỗng, pool kết nối chưa đạt kích thước dự kiến, và đường mã quan trọng chưa được tối ưu. Dịch vụ **đã sẵn sàng phục vụ** theo một định nghĩa, nhưng hiệu năng có thể chưa đạt trạng thái ổn định.

## 4. Những gì có thể được tái sử dụng trong warm start

Khởi động ấm phụ thuộc **trạng thái nào còn tồn tại**, **ai sở hữu trạng thái đó** và **nó có còn hợp lệ không**.

| Trạng thái/tài nguyên | Có thể tái sử dụng? | Điều kiện hoặc giới hạn |
|---|---|---|
| Image container và các lớp filesystem trên host | Thường có | Phải còn trên host và tương thích; vẫn cần tạo cấu hình instance/tiến trình |
| Trang tệp đã có trong cache hệ điều hành | Có thể | Có thể bị thu hồi, thay đổi hoặc không tồn tại trên host khác |
| Dữ liệu cache lưu trên đĩa | Có thể | Phải xác thực phiên bản, quyền, tính toàn vẹn và thời hạn |
| Heap của một tiến trình còn sống | Có | Chỉ khi vẫn là tiến trình đó và trạng thái chưa bị mất/hỏng |
| Heap của tiến trình đã kết thúc | Không tự giữ lại | Cần cơ chế checkpoint/khôi phục riêng nếu muốn tái tạo trạng thái |
| Kết nối mạng/cơ sở dữ liệu | Có thể còn hoặc cần tạo lại | Đối tác, timeout, firewall và chính sách pool có thể đã thay đổi |
| VM đang suspend | Có thể resume | Phụ thuộc hypervisor, storage, thiết bị và tính nhất quán bên ngoài |
| Checkpoint ứng dụng | Có thể dùng để phục hồi | Phải tương thích phiên bản, dữ liệu và hợp đồng trạng thái |
| Cache của dịch vụ bên ngoài | Có thể còn | Ứng dụng không sở hữu trực tiếp; cần kiểm tra tính hợp lệ và độ mới |

Điểm quan trọng là **cache còn tồn tại không đồng nghĩa cache còn đúng**. Ví dụ, cache chứa thông tin cấu hình cũ có thể giúp khởi động nhanh hơn nhưng khiến ứng dụng hoạt động sai. Warm start cần cả cơ chế **kiểm tra và làm mới** trạng thái được tái sử dụng.

### 4.1. Cùng một máy, khác lần chạy

Giả sử một dịch vụ chạy trên một máy Linux:

- Lần đầu, hệ điều hành đọc nhiều thư viện từ thiết bị lưu trữ; một số trang tệp chưa nằm trong cache.
- Dịch vụ được dừng nhưng máy và OS vẫn chạy.
- Lần thứ hai, dịch vụ tạo tiến trình mới. Dù heap cũ đã mất, các trang tệp có thể vẫn còn trong cache của OS, giúp giảm một phần chi phí đọc.

Lần chạy thứ hai có thể được xem là **ấm hơn ở tầng cache hệ điều hành**, nhưng vẫn là **cold start ở tầng tiến trình** vì một tiến trình mới phải được tạo và khởi tạo lại. Cách mô tả này chính xác hơn việc gắn nhãn chung “warm start”.

## 5. Thời gian làm nóng gồm những gì?

Warm-up thường gồm nhiều hoạt động có thể diễn ra tuần tự hoặc song song:

| Hoạt động | Mục đích | Dấu hiệu đã hoàn tất |
|---|---|---|
| **Nạp dữ liệu/cache** | Chuẩn bị dữ liệu có khả năng được dùng sớm | Cache hit ratio hoặc dữ liệu sẵn có đạt mức mục tiêu |
| **Tạo pool** | Chuẩn bị kết nối, luồng hoặc tài nguyên dùng lặp lại | Pool đạt số lượng/tình trạng sẵn sàng được cấu hình |
| **Nạp mô-đun/plugin** | Tránh chi phí nạp và kiểm tra ở lần gọi đầu | Mô-đun cần thiết đã được nạp và xác thực |
| **Biên dịch/tối ưu lúc chạy** | Tăng tốc những đường thực thi được dùng thường xuyên trong runtime có hỗ trợ | Các đường quan trọng đạt trạng thái tối ưu theo chính sách runtime |
| **Khởi tạo mô hình/tài nguyên lớn** | Chuẩn bị dữ liệu hoặc mô hình cần cho xử lý | Tài nguyên đã được nạp và kiểm tra |
| **Kiểm tra phụ thuộc** | Xác nhận dịch vụ có thể giao tiếp với hệ thống liên quan | Các kiểm tra bắt buộc thành công |
| **Yêu cầu làm nóng** | Kích hoạt đường mã hoặc cache thường dùng | Thời gian phản hồi và lỗi đạt tiêu chí đã định |

### 5.1. Làm nóng cache

Một cache lạnh có thể gây độ trễ vì yêu cầu đầu tiên phải đọc dữ liệu từ nguồn chậm hơn, tính toán lại hoặc lấy dữ liệu qua mạng. Khi dữ liệu được lưu vào cache, yêu cầu sau có thể phản hồi nhanh hơn.

Ví dụ:

```text
Yêu cầu đầu tiên:
    hỏi cache → không có dữ liệu
    đọc từ nguồn chính → xử lý → lưu cache → trả kết quả

Yêu cầu sau:
    hỏi cache → có dữ liệu hợp lệ → trả kết quả
```

Cache không nên được làm nóng bằng cách tải tùy tiện mọi dữ liệu. Dữ liệu quá lớn có thể chiếm RAM, đẩy dữ liệu hữu ích khác ra ngoài, gây tranh chấp I/O hoặc làm tăng thời gian sẵn sàng. Cần ưu tiên dữ liệu theo tần suất, chi phí tạo lại, kích thước và tính hợp lệ.

### 5.2. Làm nóng kết nối và pool

Một dịch vụ có thể tạo kết nối đến cơ sở dữ liệu, dịch vụ xác thực, kho lưu trữ hoặc API bên ngoài. Kết nối đầu tiên có thể cần phân giải tên, thiết lập mạng, thương lượng giao thức, xác thực và khởi tạo phiên.

Pool kết nối giúp tái sử dụng kết nối, nhưng khởi tạo toàn bộ pool ngay lập tức có thể gây một đợt tải lớn lên hệ thống phụ thuộc. Nên cân nhắc:

- Tạo tối thiểu số kết nối đủ cho readiness.
- Tăng dần theo tải và giới hạn tổng số.
- Kiểm tra kết nối cũ trước khi đưa lại vào pool.
- Đặt timeout và chính sách retry có giới hạn.
- Đóng hoặc giảm pool khi instance dừng.

### 5.3. Biên dịch và tối ưu trong lúc chạy

Một số môi trường thực thi có thể diễn giải mã trước, sau đó biên dịch các đường mã được dùng thường xuyên sang dạng hiệu quả hơn; hoặc thực hiện tối ưu sau khi thu thập thông tin chạy. Những hoạt động đó có thể làm yêu cầu đầu tiên chậm hơn và các yêu cầu sau nhanh hơn.

Không phải runtime nào cũng có **JIT** (*Just-in-Time compilation*) hay tối ưu động. Một chương trình native được biên dịch trước có thể không có giai đoạn JIT, nhưng vẫn có thể cần làm nóng cache, nạp dữ liệu, tạo kết nối hoặc khởi tạo thư viện.

### 5.4. Làm nóng theo nhu cầu

Không nhất thiết phải làm nóng mọi chức năng trước khi phục vụ. Nếu ứng dụng có hàng trăm tính năng nhưng chỉ một số đường quan trọng được sử dụng thường xuyên, có thể ưu tiên:

1. Các đường xử lý bắt buộc để phục vụ yêu cầu chính.
2. Dữ liệu/cache có xác suất sử dụng cao và chi phí nạp lớn.
3. Những tài nguyên cần có để đáp ứng mức tải tối thiểu.
4. Chức năng ít dùng chỉ khởi tạo khi có yêu cầu thực tế.

Chiến lược này giúp cân bằng giữa thời gian sẵn sàng và độ trễ của yêu cầu đầu tiên.

## 6. Trạng thái khởi động và sẵn sàng phục vụ

Một tiến trình có thể đã tồn tại nhưng chưa nên nhận tải thật. Vì vậy, nhiều hệ thống dùng các trạng thái riêng để mô tả vòng đời khởi động.

| Trạng thái | Ý nghĩa |
|---|---|
| **CREATED** | Môi trường/tiến trình đã được tạo |
| **INITIALIZING** | Đang nạp cấu hình, runtime, thư viện và cấu trúc bắt buộc |
| **WARMING_UP** | Đang chuẩn bị cache, pool, dữ liệu hoặc đường xử lý |
| **READY** | Đạt điều kiện để nhận loại tải đã cam kết |
| **DEGRADED** | Có thể phục vụ một phần nhưng một số phụ thuộc/tính năng không đạt mục tiêu |
| **STOPPING** | Đang ngừng nhận tải và dọn dẹp |
| **STOPPED/FAILED** | Đã dừng hoặc không thể hoàn tất khởi động |

Đây là mô hình ứng dụng tham khảo, không phải tập trạng thái chuẩn của mọi hệ điều hành hay runtime.

```mermaid
stateDiagram-v2
    [*] --> CREATED
    CREATED --> INITIALIZING
    INITIALIZING --> WARMING_UP
    INITIALIZING --> FAILED
    WARMING_UP --> READY
    WARMING_UP --> DEGRADED
    WARMING_UP --> FAILED
    READY --> DEGRADED: Dependency degraded
    DEGRADED --> READY: Recovered
    READY --> STOPPING
    DEGRADED --> STOPPING
    STOPPING --> STOPPED
    FAILED --> STOPPED
```

### 6.1. Readiness khác liveness

Hai loại kiểm tra thường có mục đích khác nhau:

- **Liveness:** thành phần có còn sống/đáp ứng điều kiện để tiếp tục chạy không? Nếu thất bại, nền tảng có thể cần khởi động lại tùy chính sách.
- **Readiness:** thành phần đã sẵn sàng nhận loại yêu cầu được giao chưa? Nếu chưa, hệ thống điều phối có thể tạm thời không gửi tải mới tới nó.

Một ứng dụng đang WARMING_UP có thể **liveness thành công nhưng readiness chưa thành công**. Điều này bình thường nếu thời gian làm nóng được dự kiến và có giới hạn. Nếu dùng readiness như liveness hoặc ngược lại, hệ thống có thể gửi tải quá sớm hoặc liên tục khởi động lại một ứng dụng đang làm nóng hợp lệ.

### 6.2. “Ready” phải được định nghĩa theo hợp đồng dịch vụ

Readiness không nhất thiết có nghĩa mọi cache đều đầy, mọi plugin đều nạp hoặc mọi pool đạt kích thước tối đa. Nó cần trả lời câu hỏi: **dịch vụ có thể nhận loại yêu cầu nào với mức chất lượng đã cam kết?**

Ví dụ, một dịch vụ báo cáo có thể sẵn sàng nhận yêu cầu tạo báo cáo cơ bản, dù chức năng xuất định dạng hiếm dùng chỉ được nạp khi cần. Nếu phụ thuộc bắt buộc như kho dữ liệu chính không sẵn sàng, dịch vụ có thể chưa nên công bố READY.

Tránh kiểm tra readiness bằng một thao tác gây tác dụng phụ như tạo đơn hàng thật, gửi email thật hoặc ghi dữ liệu nghiệp vụ không thể hoàn tác. Health check và warm-up nên có tính an toàn, lặp lại được và có phạm vi rõ ràng.

## 7. Đo thời gian khởi động và thời gian làm nóng

Một con số “startup = 4 giây” chưa đủ nếu không biết đồng hồ bắt đầu và kết thúc ở đâu. Cần tách các mốc:

| Mốc | Ý nghĩa |
|---|---|
| **T0 – yêu cầu tạo môi trường** | Nền tảng bắt đầu cấp VM/container/process hoặc nhận lệnh khởi chạy |
| **T1 – tiến trình được tạo** | Process/instance đã tồn tại |
| **T2 – runtime và cấu hình bắt buộc xong** | Mã đã qua phần khởi tạo thiết yếu |
| **T3 – readiness thành công** | Có thể nhận loại tải đã định |
| **T4 – đạt trạng thái hiệu năng mục tiêu** | Độ trễ, thông lượng, lỗi và tài nguyên ổn định theo tiêu chí |

```mermaid
flowchart LR
    T0["T0: tạo môi trường"] --> T1["T1: process tồn tại"]
    T1 --> T2["T2: init bắt buộc xong"]
    T2 --> T3["T3: READY"]
    T3 --> T4["T4: hiệu năng mục tiêu"]
    T0 -. "Startup latency" .-> T3
    T3 -. "Warm-up time sau readiness" .-> T4
```

Tùy hệ thống, thời gian warm-up có thể bắt đầu từ T1 hoặc T2, không nhất thiết từ T3. Vì vậy, khi báo cáo số đo cần nêu rõ **định nghĩa mốc**.

### 7.1. Những số đo nên theo dõi

- **Environment provisioning time:** thời gian tạo máy/VM/container và chuẩn bị hạ tầng.
- **Process startup time:** từ lúc yêu cầu khởi chạy tiến trình đến lúc tiến trình được tạo hoặc bắt đầu thực thi theo định nghĩa.
- **Initialization time:** thời gian hoàn tất các bước khởi tạo bắt buộc.
- **Time to readiness:** từ mốc bắt đầu đã chọn đến khi readiness thành công.
- **Warm-up duration:** từ mốc warm-up đã định đến khi đạt tiêu chí hiệu năng.
- **Time to first successful request:** thời gian đến yêu cầu đầu tiên hoàn tất thành công.
- **First-request latency:** độ trễ của yêu cầu đầu tiên; nên so với độ trễ của yêu cầu sau.
- **Steady-state latency/throughput:** độ trễ và thông lượng khi hệ thống đã ổn định.

Không nên chỉ đo thời gian trung bình. Cần quan sát phân vị như **p50, p95, p99** vì một số cold start có thể kéo dài đáng kể so với phần lớn lần chạy.

### 7.2. Định nghĩa “hiệu năng ổn định”

Không có một ngưỡng chung cho mọi dịch vụ. Một nhóm tiêu chí có thể gồm:

- Độ trễ p95/p99 nằm trong mục tiêu.
- Thông lượng đạt mức yêu cầu.
- Tỷ lệ lỗi và timeout thấp hơn ngưỡng.
- Cache hit ratio đạt mức phù hợp với workload.
- Pool tài nguyên có đủ năng lực nhưng không tạo áp lực vượt mức.
- CPU/RAM/I/O không còn biến động bất thường do giai đoạn khởi tạo.

Nên dùng một **khoảng quan sát liên tục** thay vì kết luận từ một mẫu đo đơn lẻ. Nếu tải thay đổi lớn, trạng thái “ổn định” cần được đánh giá trong điều kiện tải đại diện.

## 8. Ví dụ tính thời gian và đọc số liệu

Giả sử một dịch vụ có các mốc đo:

| Giai đoạn | Thời gian |
|---|---:|
| Tạo instance và khởi chạy process | 1,2 giây |
| Nạp cấu hình, thư viện và khởi tạo bắt buộc | 0,8 giây |
| Kiểm tra phụ thuộc và đạt readiness | 0,5 giây |
| Làm nóng cache và pool sau readiness | 2,5 giây |

Theo định nghĩa ở ví dụ:

- **Time to readiness** = 1,2 + 0,8 + 0,5 = **2,5 giây**.
- **Warm-up sau readiness** = **2,5 giây**.
- **Time to target performance** = 2,5 + 2,5 = **5,0 giây** tính từ T0.

Đây là số liệu giả định để minh họa cách cộng mốc. Nếu cache/pool được làm nóng song song với kiểm tra readiness, thời gian thực tế không nhất thiết bằng tổng các thời lượng riêng lẻ; phải đo theo timestamp thực tế.

### 8.1. So sánh lần chạy lạnh và lần chạy ấm

Giả sử cùng một workload có số đo:

| Chỉ số | Cold start | Warm start |
|---|---:|---:|
| Time to readiness | 3,8 giây | 1,4 giây |
| Độ trễ yêu cầu đầu tiên | 620 ms | 180 ms |
| Warm-up đến hiệu năng mục tiêu | 4,0 giây | 1,2 giây |
| Độ trễ p95 sau ổn định | 90 ms | 92 ms |

Có thể thấy warm start cải thiện thời gian sẵn sàng và yêu cầu đầu tiên, trong khi p95 sau ổn định gần như tương đương. Điều này cho thấy lợi ích nằm chủ yếu ở **thời gian trước và trong giai đoạn đầu**, không nhất thiết ở năng lực xử lý lâu dài.

Đây chỉ là ví dụ. Trong một workload khác, warm start có thể không cải thiện nếu phụ thuộc bên ngoài vẫn phải kết nối lại, hoặc cache cũ bị loại bỏ.

## 9. Các chiến lược giảm cold-start và warm-up time

Mục tiêu không đơn giản là làm cho số đo startup nhỏ nhất. Cần cân bằng **thời gian sẵn sàng**, **độ trễ yêu cầu đầu tiên**, **tài nguyên tiêu thụ**, **độ tin cậy** và **chi phí duy trì trạng thái nóng**.

### 9.1. Chuẩn bị trước môi trường

- Tải sẵn image, thư viện hoặc gói cần thiết lên host phù hợp.
- Dùng image gọn, loại bỏ tệp và thành phần không cần trong môi trường chạy.
- Tạo trước một số instance hoặc giữ mức capacity tối thiểu nếu yêu cầu độ trễ khởi động thấp.
- Chuẩn bị cấu hình, chứng thư và thông tin cần thiết qua kênh quản lý an toàn.

Chuẩn bị trước có thể chuyển chi phí từ thời điểm nhận yêu cầu sang thời gian triển khai, nhưng vẫn cần kiểm tra phiên bản và tính hợp lệ của tài nguyên.

### 9.2. Tối ưu trình tự khởi tạo

- Khởi tạo trước những phụ thuộc **bắt buộc** để phục vụ.
- Hoãn tính năng ít dùng đến khi có nhu cầu.
- Thực hiện độc lập những bước có thể chạy song song an toàn.
- Tránh quét dữ liệu hoặc tạo hàng loạt kết nối không cần thiết.
- Dùng timeout hợp lý để một phụ thuộc chậm không làm toàn bộ khởi động treo vô hạn.

Chạy song song có thể rút ngắn thời gian nhưng cũng làm tăng tải đột ngột lên CPU, I/O hoặc dịch vụ phụ thuộc. Cần giới hạn đồng thời và xử lý lỗi từng bước.

### 9.3. Tạo warm-up có kiểm soát

Một kế hoạch warm-up có thể:

1. Xác định những đường xử lý quan trọng nhất.
2. Gửi yêu cầu làm nóng an toàn với dữ liệu đại diện.
3. Đo cache, pool, độ trễ và tỷ lệ lỗi.
4. Xác nhận readiness hoặc trạng thái hiệu năng theo tiêu chí.
5. Dừng warm-up khi đạt mục tiêu hoặc khi hết ngân sách thời gian/tài nguyên.

Warm-up cần tránh tạo tác dụng phụ nghiệp vụ. Ví dụ, không nên gửi yêu cầu “tạo đơn hàng” thật chỉ để làm nóng mã xử lý. Hãy dùng dữ liệu thử nghiệm, chế độ mô phỏng hoặc endpoint chuẩn bị được thiết kế rõ ràng.

### 9.4. Giữ instance hoạt động

Một số hệ thống có thể giữ tiến trình/instance hoạt động để các yêu cầu tiếp theo dùng lại trạng thái trong bộ nhớ. Cách này giảm cold start nhưng có chi phí:

- Dùng RAM và CPU ngay cả khi tải thấp.
- Cache và dữ liệu có thể lỗi thời.
- Instance có thể bị thu hồi hoặc thay thế bất ngờ.
- Cần bảo đảm không phụ thuộc vào trạng thái trong RAM như nguồn dữ liệu bền vững duy nhất.
- Nếu có nhiều instance, trạng thái nóng của một instance không tự chia sẻ cho instance khác.

Không nên coi việc giữ nóng là bảo đảm tuyệt đối. Hệ thống phải xử lý được trường hợp instance mới được tạo ở bất kỳ thời điểm nào.

## 10. Làm nóng trong hệ thống mở rộng ngang và serverless

### 10.1. Nhiều instance được tạo theo tải

Một dịch vụ có thể tăng số instance khi tải tăng. Instance mới thường cần khởi tạo và warm-up; trong khi instance cũ đã phục vụ một thời gian. Nếu bộ cân bằng tải gửi yêu cầu ngay khi instance mới được tạo, người dùng có thể gặp độ trễ cao hoặc lỗi tạm thời.

Một quy trình triển khai có thể là:

1. Tạo instance mới.
2. Chờ tiến trình khởi động và đạt readiness.
3. Gửi warm-up hoặc để một phần tải kiểm soát đi qua.
4. Chỉ đưa instance vào nhóm phục vụ đầy đủ khi đáp ứng điều kiện.
5. Theo dõi lỗi/độ trễ sau khi nhận tải thật.

Trong rolling deployment, cần phối hợp readiness với việc rút instance cũ khỏi tải để tránh vừa thiếu capacity vừa gửi tải tới instance chưa sẵn sàng.

### 10.2. Hàm hoặc dịch vụ serverless

Trong một số nền tảng serverless, **cold start** có thể bao gồm việc cấp môi trường thực thi mới, khởi tạo runtime, nạp mã/phụ thuộc và chạy phần khởi tạo của ứng dụng trước khi xử lý yêu cầu. Những lần gọi tiếp theo có thể tái sử dụng môi trường còn sống; cách này thường được gọi là **warm invocation** hoặc lần gọi ấm.

Tuy nhiên:

- Nền tảng có thể tái sử dụng hoặc thu hồi môi trường theo chính sách riêng.
- Không nên dựa vào biến trong bộ nhớ như trạng thái bền vững.
- Một lần gọi ấm vẫn có thể chậm nếu cache hết hạn, kết nối cần tạo lại hoặc mã thực hiện khởi tạo lười.
- Khi có nhiều instance đồng thời, mỗi instance có trạng thái nóng riêng.

Tên và chi tiết cold/warm invocation phụ thuộc nền tảng. Cần dùng tài liệu và số đo của môi trường thực tế, không suy ra quy tắc chung chỉ từ thuật ngữ.

## 11. Những rủi ro khi làm nóng hoặc tái sử dụng trạng thái

### 11.1. Dữ liệu cũ

Cache có thể làm dịch vụ khởi động nhanh nhưng chứa cấu hình hoặc dữ liệu không còn đúng. Cần có version, TTL, cơ chế invalidation hoặc bước xác thực trước khi sử dụng. Nếu không xác định được tính hợp lệ, việc tải lại từ nguồn chính có thể an toàn hơn.

### 11.2. Đợt tải dồn lên hệ thống phụ thuộc

Nếu 100 instance cùng khởi động và mỗi instance lập tức mở 50 kết nối, hệ thống phụ thuộc có thể nhận 5.000 yêu cầu kết nối trong một khoảng ngắn. Con số chỉ là ví dụ minh họa, nhưng vấn đề là có thật: **làm nóng đồng loạt** có thể tạo đỉnh tải lớn hơn tải phục vụ bình thường.

Có thể dùng giới hạn đồng thời, jitter, backoff, pool khởi tạo dần và ngân sách warm-up.

### 11.3. Readiness giả

Nếu health check chỉ xác nhận tiến trình đang sống, instance có thể nhận tải khi cache, kết nối hoặc mô-đun bắt buộc chưa sẵn sàng. Ngược lại, nếu readiness đòi mọi cache đều đầy, instance có thể mất quá lâu mới được nhận tải dù đã phục vụ được chức năng chính.

Cần xác định điều kiện readiness theo **cam kết của dịch vụ** và có thể tách readiness tổng thể với readiness của một số tính năng tùy chọn.

### 11.4. Tái sử dụng trạng thái không an toàn

Một kết nối có thể đã bị đóng ở phía máy chủ; token xác thực có thể hết hạn; một file tạm có thể đã bị xóa; dữ liệu cache có thể thuộc phiên bản cũ. Mỗi lần tái sử dụng cần kiểm tra điều kiện phù hợp.

Đặc biệt, không nên lưu bí mật trong cache hoặc snapshot mà không có chính sách bảo vệ, vòng đời và thu hồi thích hợp.

### 11.5. Warm-up tranh chấp tài nguyên với tải thật

Warm-up chạy quá nặng có thể chiếm CPU, RAM, I/O và kết nối, khiến những yêu cầu thật chậm hơn. Cần giới hạn mức ưu tiên, số tác vụ đồng thời và lượng dữ liệu được nạp. Mục tiêu là **chuẩn bị khả năng phục vụ**, không làm hệ thống quá tải trước khi bắt đầu phục vụ.

## 12. Phân tích tình huống thực tế

### Tình huống A: lần gọi đầu chậm, lần sau nhanh

Một dịch vụ xử lý yêu cầu đầu tiên trong 900 ms, các yêu cầu sau khoảng 100 ms.

Những giả thuyết có thể kiểm tra:

- Cold start đã xảy ra và lần đầu phải nạp runtime/thư viện.
- Cache dữ liệu lạnh khiến yêu cầu đầu phải đọc từ nguồn chậm.
- Kết nối hoặc pool được tạo lười.
- Runtime thực hiện biên dịch/tối ưu động khi đường mã được gọi lần đầu.

Không nên kết luận ngay nguyên nhân chỉ từ hai mẫu đo. Cần ghi timestamp theo giai đoạn, log nạp thư viện, chỉ số cache/pool và độ trễ theo phân vị.

### Tình huống B: process báo READY nhưng p95 vẫn cao

Readiness thành công sau 1 giây, nhưng p95 trong 20 giây đầu vẫn cao rồi mới giảm.

Điều này có thể cho thấy **readiness và trạng thái hiệu năng mục tiêu được định nghĩa khác nhau**. Hãy xem cache, pool, lazy initialization và mức tải warm-up; cân nhắc readiness theo năng lực tối thiểu và cơ chế tăng dần lưu lượng.

### Tình huống C: khởi động lại dịch vụ nhưng lần thứ hai vẫn chậm

Một process mới được tạo nhưng thời gian khởi động không giảm. Có thể vì:

- Cache hệ điều hành đã bị thu hồi hoặc host đã thay đổi.
- Dịch vụ phụ thuộc vẫn cần xác thực/kết nối lại.
- Ứng dụng phải tạo lại heap, cấu trúc và pool riêng.
- Mỗi lần chạy đều phải thực hiện cùng một phép tính khởi tạo.
- Tải hoặc cấu hình khác nhau khiến so sánh không công bằng.

Warm start không phải kết quả tự động của việc khởi động lần thứ hai. Cần xác định **trạng thái cụ thể nào được giữ**.

### Tình huống D: instance mới được tạo trong lúc tải cao

Instance cũ đang phục vụ tốt, instance mới vừa được tạo nhưng cache rỗng và pool chưa đủ. Nếu bộ cân bằng tải phân phối đều ngay lập tức, một phần yêu cầu có thể chậm.

Giải pháp có thể gồm readiness, warm-up có kiểm soát, slow start trong điều phối tải hoặc duy trì capacity dự phòng. Cần tránh khởi tạo tất cả instance đồng thời nếu hệ thống phụ thuộc không chịu được đỉnh tải.

### Tình huống E: cache nóng nhưng kết quả sai sau triển khai

Ứng dụng mới tái sử dụng cache được tạo bởi phiên bản cũ. Cấu trúc dữ liệu hoặc ý nghĩa trường đã thay đổi, khiến cache cũ không còn tương thích.

Giải pháp: gắn version/schema vào cache, kiểm tra khi khởi động, có chiến lược migrate hoặc invalidate, và có phương án quay lui khi dữ liệu không thể đọc đúng.

## 13. Quy trình thiết kế và kiểm thử khởi động

Một quy trình thực tế có thể đi theo các bước sau:

1. **Chọn tầng đo:** máy, VM, container, process, ứng dụng hay request. Ghi rõ tầng không thuộc phạm vi.
2. **Định nghĩa cold/warm:** nêu trạng thái nào được giữ, cache nào còn, instance có tái sử dụng không và điều kiện môi trường.
3. **Xác định mốc thời gian:** bắt đầu khi nào, readiness là gì, hiệu năng mục tiêu là gì.
4. **Phân rã các bước khởi tạo:** nạp mã, thư viện, cấu hình, cache, pool, plugin và phụ thuộc.
5. **Đo nhiều lần:** thử cold thật, warm theo trạng thái đã định và trường hợp mất một số cache/tài nguyên.
6. **Thử tải đại diện:** đo first-request latency, p95/p99, throughput, lỗi, CPU/RAM và tải lên dịch vụ phụ thuộc.
7. **Kiểm tra tình huống lỗi:** cache cũ, kết nối thất bại, timeout, thiếu thư viện, khởi tạo dở, instance bị thu hồi.
8. **Chọn chiến lược:** tối ưu khởi tạo, làm nóng có giới hạn, giữ capacity, cache bền vững hoặc chấp nhận một khoảng warm-up theo SLA.
9. **Theo dõi sau triển khai:** cảnh báo khi startup hoặc warm-up vượt ngân sách và khi readiness báo sai.

### 13.1. Ma trận kiểm thử gợi ý

| Trường hợp | Điều kiện cần mô phỏng | Điều muốn biết |
|---|---|---|
| Cold start đầy đủ | Instance mới, cache liên quan chưa có | Thời gian khởi tạo trong điều kiện lạnh |
| Warm start cùng host | Image/trang tệp/cache host có thể còn | Phần nào thực sự được tái sử dụng |
| Process restart | Tiến trình cũ kết thúc, OS còn hoạt động | Trạng thái process mất và cache OS có thể còn |
| Instance mới trên host khác | Không giả định cache cục bộ còn | Mức phụ thuộc vào cache riêng từng host |
| Cache hết hạn | Dữ liệu cache tồn tại nhưng không còn hợp lệ | Khả năng xác thực và làm mới |
| Phụ thuộc chậm/không sẵn sàng | Cơ sở dữ liệu hoặc dịch vụ ngoài phản hồi chậm | Timeout, retry và readiness |
| Tải đồng thời sau deploy | Nhiều instance cùng warm-up | Nguy cơ tạo đỉnh tải |
| Tính năng ít dùng được gọi lần đầu | Mô-đun hoặc dữ liệu khởi tạo lười | Độ trễ phát sinh sau khi readiness |

Không nên chỉ thử trường hợp warm trên máy phát triển rồi suy ra hiệu năng cold ở môi trường triển khai. Hạ tầng, cache, quyền, mạng và mức tải đều có thể khác.

## 14. Chọn chiến lược theo yêu cầu vận hành

| Ưu tiên | Hướng thiết kế có thể cân nhắc | Đánh đổi |
|---|---|---|
| Phản hồi yêu cầu đầu tiên nhanh | Pre-warm đường quan trọng, giữ instance tối thiểu, tạo trước pool cần thiết | Tăng tài nguyên nhàn rỗi và chi phí |
| Khởi động nhanh, tiết kiệm tài nguyên | Lazy initialization, cache theo nhu cầu, image gọn | Yêu cầu đầu tiên của từng tính năng có thể chậm |
| Phục hồi sau lỗi đáng tin cậy | Checkpoint/restore có version và kiểm tra nhất quán | Tăng độ phức tạp lưu trữ và khôi phục |
| Chịu được instance bị thu hồi | Không phụ thuộc vào RAM của instance như nguồn trạng thái duy nhất | Cần externalize state và tái tạo tài nguyên |
| Tránh quá tải dịch vụ phụ thuộc | Warm-up theo đợt, giới hạn đồng thời, retry có backoff | Có thể kéo dài thời gian đạt capacity |
| Triển khai nhiều phiên bản an toàn | Readiness, slow rollout, theo dõi warm-up và khả năng rollback | Quy trình phát hành phức tạp hơn |

Không có một thời gian warm-up tối ưu cho mọi hệ thống. Dịch vụ tương tác cần phản hồi nhanh có thể ưu tiên thời gian tới yêu cầu đầu tiên; một tác vụ batch chạy dài có thể chấp nhận khởi động lâu hơn để đạt thông lượng ổn định. Quyết định cần dựa trên **SLA, workload, chi phí và hành vi người dùng**.

## 15. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu chính xác |
|---|---|
| “Cold start nghĩa là máy hoàn toàn không còn cache.” | Chỉ nói rằng trạng thái tái sử dụng ở tầng đang xét không có hoặc không dùng được; tầng khác vẫn có cache. |
| “Warm start nghĩa là không phải khởi tạo gì.” | Vẫn phải tạo lại những cấu trúc không được giữ và kiểm tra tính hợp lệ của trạng thái tái sử dụng. |
| “Warm-up time chính là startup time.” | Startup có thể kết thúc ở readiness; warm-up có thể tiếp tục đến khi đạt hiệu năng mục tiêu. |
| “Process khởi động lại thì heap cũ vẫn còn.” | Heap của process đã kết thúc không tự tồn tại; cần cơ chế khôi phục riêng. |
| “Lần gọi thứ hai luôn nhanh hơn lần đầu.” | Cache có thể bị xóa/hết hạn, host khác nhau, phụ thuộc chậm hoặc đường xử lý khác. |
| “Readiness thành công chứng minh hiệu năng đã ổn định.” | Readiness chỉ chứng minh điều kiện đã định; hiệu năng mục tiêu cần tiêu chí và đo riêng. |
| “JIT là nguyên nhân của mọi cold start.” | Nạp thư viện, cấu hình, cache, kết nối, VM/container và nhiều bước khác cũng có thể chi phối. |
| “Giữ instance nóng bảo đảm không có cold start.” | Instance có thể bị thu hồi, thay thế hoặc mở rộng thêm instance mới. |
| “Warm-up càng nhiều càng tốt.” | Warm-up quá mức tiêu thụ tài nguyên và có thể gây quá tải dịch vụ phụ thuộc. |
| “Cache cũ luôn giúp khởi động nhanh và đúng.” | Cache cần xác thực version, TTL, schema, quyền và tính nhất quán trước khi sử dụng. |

## 16. Ghi nhớ và áp dụng

Khi đánh giá thời gian khởi động, hãy đặt ba câu hỏi:

- **Cold hay warm ở tầng nào?** Máy, OS, VM/container, process, runtime ứng dụng hay yêu cầu xử lý?
- **Trạng thái nào được tái sử dụng?** Image, trang tệp, cache, checkpoint, kết nối, instance còn sống hay không có gì ngoài cấu hình?
- **Khi nào được xem là hoàn tất?** Process đã tồn tại, ứng dụng đã READY, yêu cầu đầu tiên thành công hay hiệu năng đã đạt mục tiêu?

**Khởi động lạnh** thường phải thực hiện nhiều công việc khởi tạo hơn vì thiếu trạng thái tái sử dụng. **Khởi động ấm** có thể tận dụng một phần trạng thái đã chuẩn bị nhưng vẫn phải xác thực và khởi tạo phần còn thiếu. **Thời gian làm nóng** là khoảng cần thiết để cache, pool, dữ liệu và các đường xử lý đạt trạng thái mục tiêu sau khi bắt đầu.

Trong **RUNTIME_FUNDAMENTALS**, cần nhìn khởi động như một chuỗi hoạt động của chương trình và môi trường thực thi nói chung. Xác định đúng tầng, đo đúng mốc và hiểu rõ trạng thái được giữ sẽ giúp giải thích vì sao hai lần khởi chạy cùng một phần mềm có thời gian khác nhau, đồng thời giúp thiết kế dịch vụ sẵn sàng nhanh mà vẫn ổn định và đáng tin cậy.
