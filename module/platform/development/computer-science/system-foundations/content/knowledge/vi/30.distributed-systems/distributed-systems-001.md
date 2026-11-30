# Hệ thống phân tán là gì và khác gì với một tiến trình đa luồng

Một **hệ thống phân tán (distributed system)** gồm nhiều máy tính hoặc nút xử lý độc lập phối hợp với nhau qua mạng để cung cấp một dịch vụ hay hoàn thành một công việc chung. Mỗi nút có bộ xử lý, bộ nhớ và trạng thái thực thi riêng. Các nút trao đổi thông tin bằng thông điệp, chẳng hạn yêu cầu HTTP, lời gọi thủ tục từ xa (RPC) hoặc bản tin qua hàng đợi.

Một **tiến trình đa luồng (multithreaded process)** cũng có nhiều dòng thực thi cùng làm việc, nhưng các luồng thuộc cùng một tiến trình và chia sẻ không gian địa chỉ của tiến trình. Chúng có thể trao đổi dữ liệu bằng cách đọc và ghi trực tiếp bộ nhớ chung, với điều kiện phải đồng bộ khi truy cập xung đột.

Khác biệt cốt lõi nằm ở ranh giới phối hợp: các luồng trong một tiến trình thường dựa vào bộ nhớ chung và cơ chế đồng bộ của hệ điều hành; các nút trong hệ thống phân tán dựa vào mạng và giao thức thông điệp. Sự khác biệt này làm thay đổi cách thiết kế, cách xử lý lỗi, hiệu năng và độ tin cậy của chương trình.

## 1. Nhận diện một hệ thống phân tán

Một hệ thống được xem là phân tán khi nhiều thành phần thực thi độc lập phối hợp để người dùng hoặc ứng dụng nhìn thấy một dịch vụ thống nhất. Các thành phần có thể nằm trên nhiều máy vật lý, máy ảo hoặc container; điều quan trọng là chúng có ranh giới thực thi và giao tiếp với nhau qua một cơ chế truyền thông điệp.

Ví dụ, một cửa hàng trực tuyến có thể gồm:

- Dịch vụ giao diện nhận yêu cầu từ trình duyệt.
- Dịch vụ danh mục cung cấp thông tin sản phẩm.
- Dịch vụ đơn hàng ghi nhận đơn mua.
- Dịch vụ thanh toán trao đổi với cổng thanh toán.
- Cơ sở dữ liệu và hàng đợi thông điệp lưu trữ hoặc chuyển giao công việc.

Các dịch vụ này có thể chạy trên các máy khác nhau và được triển khai, khởi động hoặc mở rộng độc lập. Khi người dùng đặt hàng, chúng phối hợp qua mạng để hoàn tất một quy trình chung.

```mermaid
flowchart LR
    U[Trình duyệt] -->|HTTP| G[Cổng API]
    G -->|Yêu cầu| O[Dịch vụ đơn hàng]
    O -->|Kiểm tra sản phẩm| C[Dịch vụ danh mục]
    O -->|Yêu cầu thanh toán| P[Dịch vụ thanh toán]
    O -->|Ghi đơn| D[(Cơ sở dữ liệu đơn hàng)]
    O -->|Phát sự kiện| Q[Hàng đợi thông điệp]
    Q --> N[Dịch vụ thông báo]
```

Hình này mô tả các thành phần logic. Trong triển khai thực tế, một thành phần có thể có nhiều bản sao, nhiều thành phần có thể nằm chung một máy, và đường đi của thông điệp có thể qua bộ cân bằng tải hoặc các lớp trung gian.

Hệ thống phân tán không nhất thiết phải trải rộng qua nhiều quốc gia. Một cụm máy chủ trong cùng trung tâm dữ liệu cũng là hệ thống phân tán nếu các nút độc lập phối hợp qua mạng. Ngược lại, một máy tính có nhiều lõi CPU hoặc một tiến trình có nhiều luồng chưa tự động trở thành hệ thống phân tán.

## 2. Tiến trình đa luồng hoạt động như thế nào?

Một tiến trình là môi trường thực thi do hệ điều hành quản lý. Nó có không gian địa chỉ ảo và các tài nguyên như mã chương trình, dữ liệu, heap và tệp đang mở. Các luồng bên trong tiến trình có trạng thái CPU và ngăn xếp riêng, nhưng cùng truy cập những vùng nhớ chung của tiến trình.

Ví dụ, một ứng dụng có hai luồng xử lý hai phần công việc. Cả hai có thể cùng đọc một cấu trúc dữ liệu trong heap, cập nhật bộ đếm dùng chung hoặc đưa công việc vào một hàng đợi trong bộ nhớ. Việc trao đổi này nhanh vì không cần gửi dữ liệu qua mạng hay chuyển dữ liệu sang một tiến trình độc lập.

Tuy nhiên, bộ nhớ chung cũng tạo ra tranh chấp. Nếu hai luồng cùng cập nhật một biến mà không có đồng bộ phù hợp, chương trình có thể gặp data race hoặc lỗi thứ tự thực thi. Mutex, semaphore, biến nguyên tử và condition variable là các công cụ thường dùng để phối hợp.

```mermaid
flowchart TB
    P[Tiến trình ứng dụng<br/>Một không gian địa chỉ]
    P --> M[Mã và dữ liệu dùng chung]
    P --> H[Heap dùng chung]
    P --> T1[Luồng A<br/>Thanh ghi và stack riêng]
    P --> T2[Luồng B<br/>Thanh ghi và stack riêng]
    T1 -->|Đọc / ghi| H
    T2 -->|Đọc / ghi| H
    T1 -.-> L[Mutex hoặc atomic]
    T2 -.-> L
```

Hệ điều hành lập lịch các luồng lên CPU. Trên một lõi, các luồng có thể luân phiên chạy; trên nhiều lõi, chúng có thể thực thi song song. Dù chạy trên một hay nhiều lõi, các luồng vẫn thuộc cùng tiến trình và có thể truy cập bộ nhớ chung theo quyền của tiến trình.

## 3. Các nút trong hệ thống phân tán giao tiếp bằng thông điệp

Trong hệ thống phân tán, mỗi nút có không gian địa chỉ riêng. Một nút không thể lấy con trỏ trong bộ nhớ của nút khác rồi truy cập trực tiếp như hai luồng trong cùng tiến trình. Muốn trao đổi dữ liệu, các nút phải gửi thông điệp qua một phương tiện giao tiếp như Ethernet, Wi-Fi hoặc mạng nội bộ của trung tâm dữ liệu.

Một thông điệp thường đi qua các bước:

1. **Tạo yêu cầu:** ứng dụng đóng gói dữ liệu cần gửi, ví dụ mã khách hàng và mã sản phẩm.
2. **Tuần tự hóa (serialization):** dữ liệu được chuyển thành dạng có thể truyền, chẳng hạn JSON, Protocol Buffers hoặc định dạng nhị phân riêng.
3. **Truyền qua mạng:** socket, HTTP, RPC hoặc hệ thống hàng đợi chuyển dữ liệu tới nút đích.
4. **Giải mã và xử lý:** nút nhận kiểm tra, giải mã thông điệp rồi thực hiện công việc.
5. **Trả kết quả hoặc phát sự kiện:** nút đích gửi phản hồi hoặc phát một thông điệp mới để thành phần khác tiếp tục xử lý.

Hai kiểu giao tiếp thường gặp là:

- **Yêu cầu – phản hồi (request–response):** bên gọi gửi yêu cầu và chờ kết quả. HTTP và nhiều kiểu RPC hoạt động theo mô hình này.
- **Giao tiếp bất đồng bộ:** bên gửi đưa thông điệp vào hàng đợi hoặc luồng sự kiện rồi tiếp tục công việc; bên nhận xử lý khi sẵn sàng. Cách này giảm phụ thuộc thời gian trực tiếp giữa hai thành phần, nhưng cần quản lý việc giao nhận, thứ tự và xử lý lặp.

```mermaid
sequenceDiagram
    participant A as Dịch vụ A
    participant N as Mạng
    participant B as Dịch vụ B
    A->>N: Gửi yêu cầu đã tuần tự hóa
    N->>B: Chuyển thông điệp
    B->>B: Giải mã và xử lý
    B-->>N: Gửi phản hồi
    N-->>A: Chuyển phản hồi
```

Thông điệp phải có định dạng và ý nghĩa mà hai bên cùng hiểu. Vì các dịch vụ có thể được phát triển hoặc triển khai độc lập, giao thức cần quy định trường dữ liệu, kiểu dữ liệu, phiên bản, cách báo lỗi và giới hạn tương thích.

## 4. So sánh hệ thống phân tán và tiến trình đa luồng

| Khía cạnh | Tiến trình đa luồng | Hệ thống phân tán |
| --- | --- | --- |
| Thành phần | Nhiều luồng trong cùng tiến trình | Nhiều nút hoặc tiến trình độc lập phối hợp |
| Bộ nhớ | Chia sẻ không gian địa chỉ của tiến trình | Mỗi nút có bộ nhớ và không gian địa chỉ riêng |
| Giao tiếp | Đọc/ghi bộ nhớ chung, hàng đợi nội bộ, primitive đồng bộ | Gửi thông điệp qua mạng, RPC, HTTP hoặc hàng đợi |
| Đồng bộ | Mutex, semaphore, atomic, condition variable | Giao thức, khóa phân tán, quorum, điều phối thông điệp hoặc giao dịch phân tán |
| Độ trễ | Thường thấp hơn vì không cần truyền qua mạng | Thường cao và biến động hơn do mạng và xử lý ở nút khác |
| Lỗi | Lỗi luồng hoặc tiến trình; lỗi bộ nhớ có thể ảnh hưởng toàn tiến trình | Một nút hoặc đường mạng có thể lỗi trong khi các nút khác vẫn chạy |
| Mở rộng | Thường mở rộng trong giới hạn máy, CPU và bộ nhớ | Có thể thêm máy hoặc bản sao dịch vụ để tăng năng lực |
| Quản lý dữ liệu | Có thể dùng cấu trúc dữ liệu chung | Cần xác định nơi lưu, sao chép, đồng bộ và quy tắc nhất quán |
| Vận hành | Chủ yếu trong phạm vi một máy và hệ điều hành | Cần giám sát mạng, nhiều nút, triển khai, cấu hình và phục hồi lỗi |

Ranh giới không phải lúc nào cũng trùng với ranh giới phần cứng. Nhiều tiến trình độc lập trên cùng một máy có thể giao tiếp qua socket; nhiều container có thể chạy trên cùng máy chủ nhưng vẫn giao tiếp bằng mạng ảo. Ngược lại, một tiến trình đa luồng có thể tận dụng nhiều lõi CPU mà vẫn là chương trình chạy trong một môi trường tiến trình.

## 5. Vì sao mạng làm thay đổi cách xử lý lỗi?

Trong một tiến trình đa luồng, nếu một luồng cần dữ liệu từ luồng khác, nó thường đọc vùng nhớ chung hoặc chờ một điều kiện đồng bộ. Khi hai luồng cùng nằm trong một máy, hệ điều hành có thể quản lý việc lập lịch và đồng bộ trong cùng môi trường.

Trong hệ thống phân tán, khi một nút gửi yêu cầu nhưng không nhận được phản hồi, bên gửi khó biết chính xác điều gì đã xảy ra. Có thể nút nhận đã tắt; mạng bị gián đoạn; thông điệp bị mất; nút nhận đã xử lý xong nhưng phản hồi bị mất; hoặc nút nhận vẫn đang xử lý chậm.

Đây là **lỗi từng phần (partial failure)**: một phần hệ thống có thể ngừng hoạt động trong khi phần còn lại vẫn hoạt động. Hệ thống phân tán phải thiết kế để nhận diện và xử lý trạng thái không chắc chắn này.

Một số nguyên tắc quan trọng:

- **Timeout:** không chờ phản hồi vô hạn. Mỗi thao tác mạng cần giới hạn thời gian phù hợp với mục tiêu dịch vụ.
- **Retry có kiểm soát:** có thể thử lại khi lỗi tạm thời, thường dùng backoff và giới hạn số lần thử để tránh tạo thêm tải khi hệ thống đang quá tải.
- **Idempotency:** thiết kế thao tác sao cho gửi lại cùng một yêu cầu không làm phát sinh tác dụng phụ lặp ngoài dự kiến. Ví dụ, yêu cầu tạo đơn có khóa idempotency để nhận diện lần gửi lại.
- **Circuit breaker:** tạm ngừng gọi một dịch vụ liên tục thất bại để tránh làm cạn tài nguyên và cho dịch vụ đó thời gian phục hồi.
- **Giám sát và ghi vết:** dùng log, metric và distributed tracing để lần theo yêu cầu đi qua nhiều dịch vụ.

Retry không tự bảo đảm một thao tác chỉ được thực hiện một lần. Nếu bên nhận đã hoàn tất công việc nhưng phản hồi bị mất, lần gửi lại có thể chạy công việc lần nữa. Muốn tránh tạo đơn hàng hoặc trừ tiền hai lần, ứng dụng cần định danh yêu cầu và lưu trạng thái xử lý một cách nhất quán.

## 6. Độ trễ, băng thông và giới hạn giao tiếp

Giao tiếp qua mạng có chi phí khác với truy cập bộ nhớ trong cùng tiến trình. Một lần gọi dịch vụ có thể gồm thời gian mã hóa dữ liệu, truyền qua nhiều thiết bị mạng, xếp hàng ở nút nhận, xử lý nghiệp vụ và truyền phản hồi. Vì vậy, tổng thời gian phản hồi không chỉ là thời gian CPU thực hiện hàm.

Hai khái niệm cần phân biệt:

- **Độ trễ (latency):** thời gian từ khi gửi yêu cầu đến khi nhận được phản hồi hoặc hoàn tất một thao tác.
- **Băng thông (bandwidth):** lượng dữ liệu có thể truyền trong một đơn vị thời gian.

Một liên kết có băng thông cao vẫn có thể có độ trễ lớn. Ngược lại, một thông điệp nhỏ có thể được truyền nhanh nhưng hệ thống vẫn bị chậm nếu phải gọi tuần tự quá nhiều dịch vụ.

Ví dụ, trang chi tiết sản phẩm có thể gọi dịch vụ danh mục, giá và tồn kho. Nếu ba yêu cầu độc lập được gửi tuần tự, thời gian chờ có thể gần bằng tổng thời gian của ba lời gọi. Nếu gửi song song và kết hợp kết quả, thời gian chờ có thể gần với lời gọi chậm nhất, nhưng cần cân nhắc tải tăng và cách xử lý khi chỉ một dịch vụ thất bại.

Các kỹ thuật thường dùng để kiểm soát chi phí gồm giảm số lần gọi mạng, gom nhóm yêu cầu, cache dữ liệu phù hợp, xử lý bất đồng bộ, giới hạn kích thước thông điệp và đặt các dịch vụ trao đổi thường xuyên gần nhau về mặt mạng.

## 7. Nhất quán dữ liệu và sao chép

Để tăng khả năng phục vụ hoặc chịu lỗi, hệ thống phân tán thường giữ nhiều bản sao dữ liệu trên các nút khác nhau. Ví dụ, một cơ sở dữ liệu có thể có nút chính nhận ghi và các nút bản sao phục vụ đọc. Khi dữ liệu thay đổi ở nút chính, thay đổi cần được truyền tới các bản sao.

Việc sao chép đặt ra câu hỏi: khi một nút vừa ghi dữ liệu, các nút khác sẽ nhìn thấy thay đổi vào thời điểm nào?

- **Nhất quán mạnh (strong consistency):** hệ thống đặt ra quy tắc để thao tác đọc quan sát được kết quả ghi theo thứ tự được bảo đảm, trong phạm vi mô hình nhất quán đã chọn.
- **Nhất quán cuối cùng (eventual consistency):** nếu không có cập nhật mới và việc truyền dữ liệu tiếp tục thành công, các bản sao cuối cùng sẽ hội tụ về cùng giá trị. Trong khoảng thời gian hội tụ, một lần đọc có thể nhận dữ liệu cũ.

Nhất quán cuối cùng không có nghĩa là dữ liệu được phép sai vĩnh viễn. Hệ thống vẫn cần quy tắc giải quyết xung đột, phát hiện cập nhật bị mất và phục hồi bản sao. Ngược lại, nhất quán mạnh thường cần phối hợp nhiều hơn giữa các nút, có thể làm tăng độ trễ hoặc giảm khả năng phục vụ khi mạng bị phân vùng.

Một hệ thống cần chọn mô hình nhất quán theo yêu cầu nghiệp vụ. Bảng xếp hạng hoặc số lượt xem có thể chấp nhận cập nhật chậm trong thời gian ngắn; số dư tài khoản hay trạng thái thanh toán thường cần quy tắc chặt chẽ hơn để tránh kết quả không hợp lệ.

## 8. Phối hợp khi không có đồng hồ và bộ nhớ chung

Các máy trong hệ thống phân tán có đồng hồ riêng. Đồng hồ có thể lệch nhau và tốc độ chạy có thể thay đổi. Vì vậy, dấu thời gian từ hai máy không luôn đủ để xác định chính xác sự kiện nào xảy ra trước. Đồng bộ thời gian qua NTP hoặc các cơ chế khác giúp giảm sai lệch, nhưng không tạo ra một đồng hồ toàn cục hoàn hảo.

Khi cần xác định thứ tự logic, hệ thống có thể dùng số thứ tự tăng dần, phiên bản dữ liệu, log có thứ tự hoặc đồng hồ logic. Trong các hệ thống cần đồng thuận về một giá trị, các thuật toán consensus như Raft hoặc Paxos cho phép một nhóm nút đi đến quyết định chung theo những giả định về lỗi và mạng cụ thể.

Các thuật toán đồng thuận có chi phí truyền thông điệp và cần đủ nút hoạt động để đạt quorum. Chúng không làm cho mạng hết lỗi; chúng cung cấp quy tắc để các nút tiếp tục đưa ra quyết định an toàn trong điều kiện lỗi được mô hình hóa.

## 9. Khả năng mở rộng và độ tin cậy

Hệ thống phân tán thường được xây dựng để tăng năng lực xử lý hoặc duy trì dịch vụ khi một thành phần gặp lỗi.

- **Mở rộng theo chiều dọc (scale up):** tăng CPU, RAM hoặc năng lực lưu trữ của một máy.
- **Mở rộng theo chiều ngang (scale out):** thêm máy hoặc bản sao dịch vụ để chia tải.
- **Cân bằng tải (load balancing):** phân phối yêu cầu tới nhiều bản sao đang hoạt động.
- **Dự phòng và chuyển đổi dự phòng (redundancy/failover):** giữ thành phần thay thế để tiếp tục phục vụ khi thành phần chính gặp lỗi.
- **Phân vùng dữ liệu (sharding):** chia dữ liệu thành các phần và đặt trên nhiều nút để tăng năng lực lưu trữ hoặc xử lý.

Những kỹ thuật này tạo ra chi phí phối hợp. Ví dụ, thêm bản sao đọc có thể tăng thông lượng đọc, nhưng cần đồng bộ dữ liệu. Thêm máy chủ ứng dụng có thể tăng khả năng xử lý yêu cầu, nhưng dịch vụ phía sau như cơ sở dữ liệu có thể trở thành nút thắt. Một hệ thống chỉ có nhiều máy chưa chắc có độ tin cậy cao nếu tất cả phụ thuộc vào một cơ sở dữ liệu hoặc một đường mạng duy nhất.

## 10. Container và máy ảo trong hệ thống phân tán

Máy ảo và container giúp đóng gói, triển khai và cô lập các thành phần của hệ thống. Một dịch vụ có thể chạy trong container, được điều phối trên nhiều máy chủ và giao tiếp với dịch vụ khác qua mạng. Máy ảo cung cấp môi trường hệ điều hành khách riêng; container thường chia sẻ kernel của hệ điều hành máy chủ nhưng có namespace và cgroup để cô lập, giới hạn tài nguyên.

Việc đặt hai container trên cùng một máy không biến chúng thành hai máy vật lý độc lập. Tuy vậy, nếu chúng được thiết kế như hai dịch vụ riêng và giao tiếp qua giao thức mạng, chúng vẫn có ranh giới giao tiếp tương tự một hệ thống nhiều dịch vụ. Khi đánh giá độ tin cậy, cần phân biệt lỗi container, lỗi tiến trình, lỗi máy chủ và lỗi vùng mạng: nhiều container trên cùng máy vẫn có thể cùng ngừng hoạt động khi máy chủ gặp sự cố.

Các nền tảng điều phối như Kubernetes hỗ trợ triển khai nhiều bản sao, khám phá dịch vụ, cân bằng tải nội bộ và khởi động lại workload. Chúng hỗ trợ vận hành hệ thống phân tán nhưng không tự giải quyết mọi vấn đề về nhất quán dữ liệu, giao dịch nghiệp vụ hoặc xử lý thông điệp lặp.

## 11. Khi nào dùng đa luồng, khi nào cần phân tán?

Tiến trình đa luồng phù hợp khi các công việc cần chia sẻ dữ liệu thường xuyên, chạy trong một ứng dụng và có thể khai thác CPU hoặc I/O của một máy. Nó thường đơn giản và ít tốn chi phí giao tiếp hơn, nhưng cần quản lý tranh chấp bộ nhớ và giới hạn tài nguyên của máy đó.

Kiến trúc phân tán phù hợp khi cần triển khai nhiều dịch vụ độc lập, mở rộng vượt giới hạn một máy, phục vụ người dùng ở nhiều khu vực hoặc tăng khả năng chịu lỗi bằng nhiều nút. Đổi lại, thiết kế phải tính đến độ trễ mạng, lỗi từng phần, sao chép dữ liệu, bảo mật giao tiếp và vận hành nhiều thành phần.

Hai cách tiếp cận có thể cùng xuất hiện. Một dịch vụ phân tán có thể chạy trên nhiều máy; trên mỗi máy, mỗi tiến trình lại dùng nhiều luồng để tận dụng các lõi CPU. Khi đó, ứng dụng vừa phải đồng bộ bộ nhớ trong từng tiến trình, vừa phải thiết kế giao thức và xử lý lỗi giữa các nút.

## 12. Tình huống minh họa: xử lý đơn hàng

Giả sử một ứng dụng nhận yêu cầu đặt hàng. Bên trong dịch vụ đơn hàng, một nhóm luồng có thể xử lý nhiều yêu cầu đồng thời. Các luồng dùng chung pool kết nối và cache trong tiến trình; những cấu trúc này cần đồng bộ phù hợp.

Khi cần kiểm tra tồn kho và thanh toán, dịch vụ đơn hàng gửi yêu cầu qua mạng tới dịch vụ tồn kho và dịch vụ thanh toán. Các dịch vụ này có thể nằm trên máy khác, có cơ sở dữ liệu riêng và được triển khai độc lập. Nếu yêu cầu thanh toán hết thời gian chờ, dịch vụ đơn hàng không thể chỉ dựa vào timeout để kết luận giao dịch đã thất bại: bên thanh toán có thể đã trừ tiền nhưng phản hồi bị mất. Một mã giao dịch duy nhất, thao tác idempotent và quy trình đối soát giúp xử lý tình huống đó an toàn hơn.

Ví dụ này cho thấy hai lớp phối hợp cùng tồn tại:

1. **Bên trong một tiến trình:** các luồng chia sẻ bộ nhớ và đồng bộ bằng primitive của hệ điều hành hoặc ngôn ngữ.
2. **Giữa các dịch vụ:** các tiến trình trao đổi thông điệp qua mạng, quản lý timeout, retry, trạng thái giao dịch và lỗi từng phần.

## Ghi nhớ

- Hệ thống phân tán gồm nhiều nút hoặc tiến trình độc lập phối hợp qua mạng để cung cấp một dịch vụ chung.
- Các luồng trong cùng tiến trình chia sẻ không gian địa chỉ; các nút phân tán có bộ nhớ riêng và trao đổi qua thông điệp.
- Mạng tạo ra độ trễ, mất thông điệp và lỗi từng phần; timeout và retry cần đi cùng thiết kế idempotency và giám sát.
- Sao chép dữ liệu giúp tăng năng lực hoặc khả năng chịu lỗi, nhưng đặt ra bài toán nhất quán và giải quyết xung đột.
- Hệ thống phân tán có thể dùng container, máy ảo và nhiều luồng bên trong từng dịch vụ; các kỹ thuật này giải quyết những lớp vấn đề khác nhau.
- Chọn đa luồng hay phân tán dựa trên yêu cầu chia sẻ dữ liệu, mở rộng, độ tin cậy và chi phí vận hành.
