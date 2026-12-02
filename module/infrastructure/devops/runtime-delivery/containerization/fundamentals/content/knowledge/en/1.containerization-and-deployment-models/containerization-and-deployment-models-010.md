# Ranh giới kiến thức giữa container cơ bản và hệ thống orchestration

Trong chương **Nền tảng container hóa và lựa chọn mô hình triển khai**, bài học này xác định phần kiến thức cần nắm về container trước khi chuyển sang các hệ thống điều phối workload. Đây là ranh giới quan trọng trong module `DEVOPS_CONTAINERIZATION_FUNDAMENTALS`: người học cần hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups; phân biệt container với máy ảo; đồng thời biết xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai.

Container cơ bản trả lời câu hỏi: **làm thế nào để đóng gói và chạy một tiến trình ứng dụng nhất quán trên một máy chủ?** Orchestration trả lời một câu hỏi ở quy mô lớn hơn: **làm thế nào để triển khai và duy trì nhiều workload container trên một hoặc nhiều máy chủ theo trạng thái mong muốn?** Hai lớp kiến thức liên quan chặt chẽ nhưng giải quyết những trách nhiệm khác nhau.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích image, container và container runtime phối hợp để chạy ứng dụng như thế nào.
- Nhận diện những việc có thể giải quyết ở cấp một máy chủ bằng container runtime và công cụ ghép ứng dụng.
- Mô tả trách nhiệm mà hệ thống orchestration bổ sung khi cần triển khai nhiều bản sao trên nhiều máy chủ.
- Phân biệt Docker Compose với một nền tảng điều phối cluster như Kubernetes hoặc Docker Swarm.
- Xác định thời điểm nên học và áp dụng orchestration dựa trên yêu cầu vận hành thực tế.

## 1. Container cơ bản tập trung vào một workload trên máy chủ

Container là một cách đóng gói và thực thi tiến trình ứng dụng trong môi trường được cô lập. Image cung cấp hệ thống tệp và metadata cần thiết để khởi chạy tiến trình; container là một thực thể đang hoặc đã được tạo từ image; runtime chịu trách nhiệm tạo và quản lý môi trường thực thi trên máy chủ.

Một image thường được tạo từ nhiều lớp filesystem. Các lớp dùng chung có thể được lưu trữ và tái sử dụng, giúp giảm dữ liệu phải tải và hỗ trợ xây dựng image theo từng bước. Image được phát hành dưới một tên và tag, sau đó đẩy lên registry để các môi trường khác có thể tải về. Tag thuận tiện cho con người, còn digest định danh nội dung image cụ thể và hữu ích khi cần triển khai có thể tái lập.

Khi khởi chạy container, runtime chuẩn bị filesystem, cấu hình mạng, các giới hạn tài nguyên và tiến trình ban đầu theo metadata của image. Trên Linux, container sử dụng kernel của máy chủ. Các cơ chế như namespaces tạo góc nhìn cô lập về PID, network, mount, IPC, UTS và user; cgroups theo dõi hoặc giới hạn việc sử dụng CPU, bộ nhớ và một số tài nguyên khác. Vì vậy container thường nhẹ và khởi động nhanh hơn máy ảo, nhưng không phải một máy tính có kernel riêng như một virtual machine.

Ranh giới này giúp xác định phạm vi của runtime: runtime tạo và quản lý container trên một node. Bản thân runtime không tự quyết định toàn bộ ứng dụng nên chạy ở node nào trong một cụm máy, cần bao nhiêu bản sao trên toàn cụm, hay phải phân phối lưu lượng giữa các node ra sao.

Ở cấp container cơ bản, người vận hành cần làm chủ các thao tác và khái niệm sau:

| Năng lực | Câu hỏi cần trả lời |
|---|---|
| Image và build | Image được tạo từ đâu, gồm những lớp nào, tag và digest khác nhau ra sao? |
| Phân phối | Image được lưu ở registry nào, xác thực và tải về như thế nào? |
| Vòng đời | Làm thế nào để tạo, khởi chạy, xem log, kiểm tra, dừng và xóa container? |
| Mạng | Container lắng nghe trên cổng nào, cổng được công bố ra host ra sao, các container liên lạc thế nào? |
| Lưu trữ | Dữ liệu nào nằm trong filesystem có vòng đời theo container, dữ liệu nào cần volume hoặc bind mount? |
| Tài nguyên | Làm thế nào để đặt giới hạn CPU và bộ nhớ, quan sát mức sử dụng và phát hiện thiếu tài nguyên? |
| Bảo mật | Có thể chạy bằng user không đặc quyền, giảm capabilities, giới hạn filesystem và quản lý secret như thế nào? |
| Chẩn đoán | Làm thế nào để xem trạng thái, log, tiến trình, cấu hình và nguyên nhân container thoát? |

Đây là nền tảng cần có dù ứng dụng sau này được chạy độc lập, bằng Compose hay thông qua một nền tảng orchestration.

## 2. Điều gì thay đổi khi số lượng container và máy chủ tăng lên?

Trên một máy chủ, người vận hành có thể chủ động chạy một container, mở cổng, gắn volume và đặt giới hạn tài nguyên. Nếu có vài dịch vụ, họ có thể dùng một công cụ như Docker Compose để khai báo các container cùng mạng, volume và cấu hình rồi khởi chạy chúng như một ứng dụng.

Khi hệ thống cần chạy trên nhiều máy chủ, những câu hỏi mới xuất hiện:

- Máy chủ nào còn đủ CPU và bộ nhớ để nhận workload mới?
- Nếu một máy chủ mất kết nối, các workload cần được khởi chạy lại ở đâu?
- Làm thế nào để duy trì ba bản sao của API khi một bản sao bị lỗi?
- Làm thế nào để cập nhật phiên bản mới theo từng đợt mà vẫn giữ dịch vụ sẵn sàng?
- Client tìm địa chỉ của dịch vụ bằng cách nào khi container có thể được tạo lại và đổi địa chỉ?
- Cấu hình, secret, volume và chính sách mạng được quản lý nhất quán trên nhiều node ra sao?

Các câu hỏi này vượt ra ngoài trách nhiệm của một runtime đơn lẻ. Chúng đòi hỏi một lớp quản lý có cái nhìn về nhiều workload và nhiều node. Lớp đó là hệ thống orchestration.

## 3. Orchestration quản lý trạng thái mong muốn của workload

Orchestration là việc tự động sắp xếp, triển khai và duy trì workload container theo các quy tắc hoặc trạng thái mong muốn đã khai báo. Người vận hành mô tả ứng dụng cần chạy như thế nào; hệ thống điều phối theo dõi trạng thái thực tế và thực hiện hành động để đưa hệ thống về gần trạng thái mong muốn.

Một nền tảng orchestration thường cung cấp các nhóm chức năng sau:

1. **Lập lịch (scheduling):** chọn node phù hợp dựa trên tài nguyên còn trống, nhãn node, ràng buộc vị trí và các chính sách triển khai.
2. **Duy trì số bản sao:** bảo đảm số instance đang hoạt động tiến gần số replica đã khai báo; tạo instance thay thế khi phát hiện thiếu.
3. **Phục hồi và đối soát trạng thái:** theo dõi workload, phát hiện sai lệch và thực hiện hành động khôi phục trong phạm vi chính sách.
4. **Mở rộng quy mô:** tăng hoặc giảm số replica theo cấu hình hoặc tín hiệu giám sát, tùy năng lực của nền tảng.
5. **Triển khai và quay lui:** cập nhật phiên bản theo chiến lược rollout, theo dõi kết quả và hỗ trợ quay về phiên bản trước khi cần.
6. **Khám phá dịch vụ và cân bằng tải:** cung cấp cách truy cập dịch vụ ổn định dù các container phía sau được tạo lại hoặc di chuyển.
7. **Quản lý cấu hình và tài nguyên:** phân phối cấu hình, secret, volume, chính sách mạng và giới hạn tài nguyên đến workload.

Một khái niệm cốt lõi là **desired state** (trạng thái mong muốn). Ví dụ, người vận hành khai báo API cần có ba replica. Bộ điều khiển định kỳ so sánh số replica mong muốn với số replica thực tế. Nếu chỉ còn hai replica, hệ thống có thể tạo thêm một replica. Quá trình liên tục quan sát và điều chỉnh này thường được gọi là reconciliation (đối soát hoặc hội tụ trạng thái).

Orchestration không bảo đảm ứng dụng không có lỗi. Nó có thể khởi động lại hoặc thay thế workload theo chính sách, nhưng không tự sửa lỗi logic, dữ liệu sai, truy vấn chậm hay một dependency đang hỏng. Khả năng phục hồi của dịch vụ vẫn phụ thuộc vào thiết kế ứng dụng, lưu trữ, mạng, health check và quy trình vận hành.

## 4. So sánh trách nhiệm giữa container cơ bản và orchestration

| Khía cạnh | Container cơ bản và runtime | Hệ thống orchestration |
|---|---|---|
| Đơn vị quản lý chính | Container và tiến trình trên một host | Workload, replica, dịch vụ và node trong một cụm |
| Chạy image | Tải image và tạo container trên host | Điều phối node cần chạy workload và yêu cầu runtime tạo container |
| Vị trí thực thi | Người vận hành chọn host hoặc công cụ cục bộ thực hiện | Scheduler chọn node theo tài nguyên và ràng buộc |
| Số bản sao | Người vận hành tự tạo và theo dõi | Bộ điều khiển duy trì số replica mong muốn |
| Khi tiến trình dừng | Runtime có thể áp dụng restart policy trên host | Bộ điều khiển có thể tạo lại workload và, tùy tình huống, bố trí trên node khác |
| Mạng dịch vụ | Cấu hình bridge, port mapping hoặc network trên host | Có thể cung cấp service discovery, địa chỉ dịch vụ ổn định và cân bằng tải trong cluster |
| Lưu trữ | Gắn volume hoặc bind mount vào container | Có thể điều phối việc cấp phát và gắn persistent volume theo chính sách cluster |
| Cập nhật phiên bản | Người vận hành dừng và tạo container mới theo quy trình | Có thể rollout theo từng đợt, theo dõi trạng thái và hỗ trợ rollback |
| Phạm vi vận hành | Một host hoặc một nhóm host được quản lý thủ công | Nhiều node với trạng thái và chính sách được quản lý tập trung |

Ranh giới không nằm ở số lượng container đơn thuần. Một host có thể chạy hàng chục container mà vẫn chưa cần một cluster orchestrator. Dấu hiệu quan trọng là hệ thống có cần tự động lập lịch, duy trì trạng thái, phục hồi và cập nhật workload xuyên nhiều node hay không.

## 5. Docker Compose nằm ở đâu?

Docker Compose cho phép mô tả một ứng dụng nhiều container trong một tệp cấu hình. Người phát triển có thể khai báo service, image hoặc build context, port, environment, network, volume và một số điều kiện khởi động. Điều này giúp dựng môi trường phát triển, kiểm thử hoặc một triển khai đơn giản trên một máy chủ dễ lặp lại.

Ví dụ, một ứng dụng nội bộ có API và cơ sở dữ liệu có thể được khai báo như sau:

```yaml
services:
  api:
    image: registry.example.com/orders-api:1.4.2
    ports:
      - "8080:8080"
    environment:
      DB_HOST: db
      DB_NAME: orders
      DB_PASSWORD: ${DB_PASSWORD}
    depends_on:
      - db

  db:
    image: postgres:16
    environment:
      POSTGRES_DB: orders
      POSTGRES_USER: app
      POSTGRES_PASSWORD: ${DB_PASSWORD}
    volumes:
      - db_data:/var/lib/postgresql/data

volumes:
  db_data:
```

Có thể khởi chạy ứng dụng bằng `docker compose up -d`, xem trạng thái bằng `docker compose ps` và theo dõi log bằng `docker compose logs`. Compose giúp quản lý quan hệ giữa các container và tài nguyên đi kèm trên môi trường được hỗ trợ.

Tuy nhiên, `depends_on` ở dạng ngắn chủ yếu thể hiện thứ tự khởi động. Nó không tự chứng minh rằng cơ sở dữ liệu đã sẵn sàng nhận truy vấn. Ứng dụng vẫn cần cơ chế retry hoặc kiểm tra readiness phù hợp. Biến môi trường cũng chỉ là cách truyền cấu hình; trong môi trường sản xuất, secret cần được bảo vệ và phân phối bằng cơ chế phù hợp với nền tảng triển khai.

Compose thường được dùng cho phát triển cục bộ và triển khai gọn trên một host. Nó không cung cấp đầy đủ mô hình lập lịch workload xuyên cluster, đối soát trạng thái trên nhiều node và khả năng tự phục hồi ở cấp cluster như Kubernetes hoặc Docker Swarm. Vì vậy, có thể xem Compose là công cụ định nghĩa và vận hành ứng dụng nhiều container, còn Kubernetes và Docker Swarm là các ví dụ về nền tảng orchestration cho cluster.

## 6. Hai lớp phối hợp trong một quy trình triển khai

Orchestration không thay thế image hoặc runtime. Nó sử dụng các thành phần đó để thực thi trạng thái mong muốn. Một quy trình triển khai điển hình có thể diễn ra như sau:

1. Nhà phát triển thay đổi mã nguồn và kiểm tra ứng dụng.
2. Hệ thống CI xây dựng image, gắn tag hoặc digest, chạy kiểm tra và đẩy image lên registry.
3. Người vận hành hoặc pipeline cập nhật cấu hình triển khai để tham chiếu image mới.
4. Control plane của nền tảng orchestration tiếp nhận trạng thái mong muốn và xác định workload cần được đặt ở node nào.
5. Thành phần quản lý node yêu cầu container runtime tải image cần thiết và tạo container với cấu hình tương ứng.
6. Nền tảng thu thập trạng thái, kiểm tra health và tiếp tục điều chỉnh workload theo chính sách.

```mermaid
flowchart TD
    A[Ma nguon ung dung] --> B[CI: build va kiem tra image]
    B --> C[Container registry]
    C --> D[Orchestration control plane]
    D --> E[Scheduler va bo dieu khien]
    E --> F[Node agent]
    F --> G[Container runtime]
    G --> H[Container va tien trinh ung dung]
    H --> I[Trang thai va health]
    I --> D
```

Sơ đồ thể hiện quan hệ trách nhiệm: pipeline tạo và phân phối image; orchestration quyết định workload cần được duy trì ở đâu và với cấu hình nào; runtime thực thi container trên từng node. Trạng thái từ node và workload quay lại hệ thống điều phối để nó tiếp tục đối soát.

Trong Kubernetes, chẳng hạn, control plane quản lý trạng thái cluster, scheduler chọn node cho Pod chưa được gán node, kubelet trên node phối hợp với container runtime thông qua giao diện CRI để chạy workload. Người học chưa cần nắm toàn bộ API Kubernetes để hiểu bài học này; điều cần nhớ là runtime vẫn thực hiện công việc chạy container, còn orchestration quản lý vòng đời workload trên phạm vi cluster.

## 7. Ví dụ: từ môi trường phát triển đến môi trường nhiều node

Giả sử nhóm phát triển một dịch vụ đặt hàng gồm API và cơ sở dữ liệu.

**Ở môi trường phát triển**, một máy tính có thể chạy API và PostgreSQL bằng Compose. Nhà phát triển xây image API, gắn volume cho dữ liệu cơ sở dữ liệu, khai báo mạng nội bộ và công bố cổng API để kiểm thử. Khi cần kiểm tra thay đổi, họ có thể dựng lại service mà không phải cài đặt từng dependency trực tiếp lên máy cá nhân.

**Ở môi trường sản xuất nhỏ**, nếu toàn bộ hệ thống vẫn chạy trên một máy chủ, Compose hoặc công cụ runtime phù hợp có thể đáp ứng yêu cầu. Người vận hành cần chủ động lập kế hoạch sao lưu, giám sát, cập nhật image, giới hạn tài nguyên và khôi phục máy chủ. Việc có nhiều container trên máy không tự động tạo ra tính sẵn sàng cao: nếu host gặp sự cố, tất cả workload trên host có thể cùng bị ảnh hưởng.

**Ở môi trường nhiều node**, nhóm có thể cần ba replica API, phân bố chúng trên các node, duy trì endpoint dịch vụ ổn định, cập nhật lần lượt và thay thế workload khi node gặp sự cố. Lúc này orchestration giải quyết các công việc mà việc chạy container thủ công trên từng host trở nên khó kiểm soát. Cơ sở dữ liệu cần được thiết kế lưu trữ và sao lưu riêng; việc đặt nó trong cluster không tự động làm dữ liệu an toàn hoặc có khả năng phục hồi.

Điểm chuyển tiếp không phải là “có database” hay “có bao nhiêu container”. Điểm chuyển tiếp xuất hiện khi yêu cầu về lịch chạy, tính sẵn sàng, mở rộng, cập nhật và quản lý nhiều node vượt quá khả năng vận hành thủ công một cách tin cậy.

## 8. Khi nào nên dùng orchestration?

Không phải ứng dụng nào cũng cần Kubernetes hoặc một cluster orchestrator. Một nền tảng điều phối mang lại tự động hóa, nhưng cũng bổ sung thành phần cần cài đặt, cấu hình, giám sát, bảo mật và nâng cấp. Lựa chọn nên dựa trên nhu cầu vận hành.

| Tình huống | Hướng tiếp cận phù hợp để cân nhắc |
|---|---|
| Một ứng dụng đơn giản chạy trên máy cá nhân | Chạy container trực tiếp bằng runtime |
| Nhiều service cần phối hợp trong môi trường phát triển | Docker Compose hoặc công cụ tương đương |
| Ứng dụng nhỏ triển khai trên một host, có quy trình vận hành rõ ràng | Runtime và Compose có thể đủ; cần đánh giá backup, monitoring và khôi phục host |
| Cần duy trì nhiều replica trên nhiều node | Nền tảng orchestration có scheduler và controller |
| Cần rollout, rollback, service discovery và chính sách tài nguyên tập trung | Orchestration thường phù hợp hơn quản lý thủ công |
| Tổ chức đã có nền tảng container dùng chung và đội ngũ vận hành cluster | Tích hợp workload vào nền tảng hiện có theo tiêu chuẩn của tổ chức |

Trước khi chọn orchestration, hãy trả lời các câu hỏi: hệ thống có cần chạy qua nhiều node không; thời gian khôi phục mong muốn là bao lâu; ai chịu trách nhiệm vận hành cluster; workload có thể chạy nhiều replica không; dữ liệu trạng thái được lưu ở đâu; và lợi ích tự động hóa có bù được chi phí vận hành nền tảng hay không?

## 9. Những nhầm lẫn thường gặp

### Image, container và orchestration là cùng một thứ

Image là mẫu đóng gói; container là thực thể chạy từ image; runtime tạo và quản lý thực thể đó trên host; orchestration quản lý workload và trạng thái triển khai ở phạm vi lớn hơn. Hiểu đúng từng lớp giúp xác định nơi cần kiểm tra khi có lỗi.

### Có restart policy nghĩa là đã có self-healing ở cấp cluster

Restart policy của runtime có thể khởi động lại container trên cùng host theo điều kiện cấu hình. Nó không tự tìm node khác khi host mất hoàn toàn, không lập lịch lại workload xuyên cluster và không duy trì số replica trên nhiều máy chủ.

### Chạy nhiều container đồng nghĩa với orchestration

Một máy chủ có thể chạy nhiều container bằng các lệnh runtime hoặc Compose. Orchestration cluster bổ sung quản lý trạng thái và phân phối workload giữa các node. Số container không phải tiêu chí duy nhất để phân biệt hai cách tiếp cận.

### Health check bảo đảm ứng dụng luôn hoạt động tốt

Health check chỉ cung cấp tín hiệu về trạng thái theo tiêu chí đã cấu hình. Nếu tiêu chí sai, nó có thể báo khỏe cho một ứng dụng không phục vụ được yêu cầu thực tế hoặc báo lỗi cho một ứng dụng vẫn hoạt động. Nền tảng có thể dùng tín hiệu này để khởi động lại, thay thế hoặc ngừng gửi lưu lượng, nhưng không thể tự sửa nguyên nhân gốc.

### Volume bảo đảm dữ liệu không thể mất

Volume tách dữ liệu khỏi vòng đời của container trong phạm vi cấu hình lưu trữ. Nó không mặc nhiên bảo đảm sao lưu, sao chép liên node, khôi phục sau thảm họa hoặc tính nhất quán của dữ liệu. Các yêu cầu đó cần thiết kế và kiểm chứng riêng.

### Orchestration tự xây dựng và kiểm tra image

Thông thường, quá trình build, kiểm tra và phát hành image thuộc pipeline phát triển/phân phối. Orchestrator nhận tham chiếu image và triển khai workload theo cấu hình. Hai quy trình cần tích hợp nhưng có mục đích khác nhau.

## 10. Năng lực cần đạt trước khi chuyển sang orchestration

Người học đã nắm vững nền tảng container khi có thể tự thực hiện và giải thích được các việc sau:

- Viết Dockerfile hoặc cấu hình build tương đương để tạo image có thể tái lập; hiểu layers, tag và digest.
- Đẩy image lên registry và tải image về một môi trường khác.
- Khởi chạy, kiểm tra, xem log, dừng và thay thế container bằng runtime.
- Cấu hình port, network, environment, volume và bind mount theo đúng nhu cầu ứng dụng.
- Thiết lập giới hạn CPU và bộ nhớ, nhận biết tác động khi container vượt giới hạn.
- Chạy tiến trình bằng user phù hợp, giảm quyền không cần thiết và bảo vệ thông tin nhạy cảm.
- Phân biệt dữ liệu tạm trong container với dữ liệu cần tồn tại qua lần tạo container mới.
- Chẩn đoán được các lỗi thường gặp như image không tải được, sai cấu hình cổng, thiếu biến môi trường, quyền volume không phù hợp hoặc tiến trình thoát.

Khi chuyển sang orchestration, các năng lực này được dùng lại ở cấp workload và cluster. Người học sẽ mở rộng cách suy nghĩ từ “tạo một container đúng cấu hình” sang “khai báo trạng thái mong muốn cho ứng dụng và để nền tảng duy trì trạng thái đó”. Những khái niệm như image, port, volume, resource limit, health check và secret vẫn còn nguyên ý nghĩa; orchestration cung cấp cách quản lý chúng trên nhiều workload và node.

## Tự kiểm tra

1. Một container bị dừng và được runtime khởi động lại trên cùng host. Việc này khác gì với trường hợp một node bị mất và orchestration bố trí workload trên node khác?
2. Vì sao một ứng dụng có bốn container chạy trên một máy chủ chưa chắc cần Kubernetes?
3. Trong quy trình CI/CD, thành phần nào tạo image, thành phần nào quyết định workload được chạy trên node nào, và thành phần nào trực tiếp tạo container?
4. Compose giúp ích gì khi phát triển ứng dụng nhiều service, và yêu cầu nào khiến nhóm cần cân nhắc một cluster orchestrator?
5. Nếu API có ba replica nhưng cả ba cùng phụ thuộc vào một cơ sở dữ liệu duy nhất, việc tăng replica API có tự động loại bỏ điểm lỗi đơn của cơ sở dữ liệu không? Vì sao?

Khi trả lời được các câu hỏi này bằng cách liên hệ với image, runtime, host, node và trạng thái mong muốn, người học đã xác định được ranh giới giữa kiến thức container cơ bản và trách nhiệm của hệ thống orchestration.
