# Cách đọc sơ đồ hệ thống, luồng dữ liệu và đường đi của lỗi

## 1. Vì sao kỹ sư cần đọc được sơ đồ hệ thống?

Một hệ thống máy tính thường gồm nhiều thành phần: ứng dụng, tiến trình, máy chủ, cơ sở dữ liệu, hàng đợi, mạng, bộ nhớ đệm và dịch vụ bên ngoài. Khi mọi thứ hoạt động bình thường, người dùng chỉ nhìn thấy một chức năng. Khi chức năng đó chậm hoặc lỗi, kỹ sư phải xác định yêu cầu đã đi qua những thành phần nào, dữ liệu đã thay đổi ở đâu và thành phần nào không hoàn thành trách nhiệm của nó.

Sơ đồ hệ thống giúp biến một cấu trúc phức tạp thành mô hình có thể trao đổi. Nó cho biết:

- Thành phần nào tồn tại và trách nhiệm chính của từng thành phần.
- Dữ liệu đi từ đâu tới đâu, qua giao thức hoặc cơ chế nào.
- Thành phần nào gọi thành phần khác và theo thứ tự nào.
- Ranh giới nào phân chia quyền sở hữu, mạng, tiến trình hoặc vùng tin cậy.
- Khi một bước thất bại, lỗi có thể lan sang các bước tiếp theo như thế nào.

Một sơ đồ tốt không cần vẽ mọi chi tiết. Nó cần trả lời đúng câu hỏi đang được đặt ra. Sơ đồ kiến trúc tổng quan hữu ích khi cần hiểu các khối lớn; sơ đồ trình tự phù hợp khi cần hiểu thứ tự lời gọi; sơ đồ triển khai giúp tìm vị trí chạy của thành phần; sơ đồ luồng dữ liệu làm rõ dữ liệu được đọc, biến đổi và lưu ở đâu.

Trong môn **Computer Science System Foundations**, kỹ năng này kết nối kiến trúc máy tính, hệ điều hành, mạng, lưu trữ, tiến trình, hệ phân tán và vận hành. Khi biết đọc sơ đồ, người học có thể giải thích một request đi qua hệ thống và truy vết lỗi dựa trên bằng chứng.

## 2. Bắt đầu bằng câu hỏi, không bắt đầu bằng hình vẽ

Trước khi đọc hoặc vẽ sơ đồ, hãy xác định câu hỏi cần trả lời.

| Câu hỏi | Loại sơ đồ thường phù hợp |
|---|---|
| Hệ thống gồm những hệ thống con nào và ai sử dụng chúng? | System context / context diagram |
| Ứng dụng có những dịch vụ, tiến trình và kho dữ liệu nào? | Container / component diagram |
| Một request đi qua các thành phần theo thứ tự nào? | Sequence diagram |
| Dữ liệu được tạo, biến đổi, lưu và truyền ở đâu? | Data flow diagram |
| Thành phần chạy trên máy, node, vùng mạng nào? | Deployment diagram |
| Thành phần thay đổi trạng thái ra sao? | State machine diagram |
| Lỗi có thể lan truyền theo phụ thuộc nào? | Dependency graph / failure propagation diagram |

Tên gọi và quy ước có thể khác nhau giữa nhóm hoặc công cụ. Vì vậy, hãy đọc chú giải và phạm vi của sơ đồ trước khi suy luận từ hình dạng.

Một sơ đồ không ghi phạm vi có thể gây hiểu nhầm. Ví dụ, mũi tên từ API tới database có thể chỉ một lời gọi đọc, một thao tác ghi, một kết nối lâu dài hoặc một phụ thuộc logic. Cần tìm nhãn hoặc tài liệu đi kèm để biết ý nghĩa chính xác.

## 3. Phân biệt sơ đồ ngữ cảnh, thành phần và triển khai

Có thể nhìn kiến trúc ở nhiều mức phóng đại.

### 3.1. Sơ đồ ngữ cảnh (system context)

Sơ đồ ngữ cảnh đặt hệ thống vào môi trường xung quanh: người dùng, tổ chức, hệ thống bên ngoài và các tương tác chính.

Ví dụ:

~~~mermaid
flowchart LR
    U["Người dùng"]
    S["Hệ thống đặt hàng"]
    P["Cổng thanh toán"]
    W["Đơn vị vận chuyển"]
    N["Dịch vụ thông báo"]
    U -->|"Tạo và theo dõi đơn"| S
    S -->|"Yêu cầu thanh toán"| P
    S -->|"Tạo yêu cầu giao hàng"| W
    S -->|"Gửi thông báo"| N
~~~

Sơ đồ này trả lời hệ thống giao tiếp với ai. Nó chưa mô tả database nào được truy cập, HTTP endpoint nào được gọi hoặc request đi qua những tiến trình nào.

### 3.2. Sơ đồ thành phần (component)

Sơ đồ thành phần đi sâu vào một hệ thống hoặc ứng dụng. Nó có thể thể hiện API, module nghiệp vụ, bộ lập lịch, cache, database adapter và các dịch vụ nội bộ.

~~~mermaid
flowchart TD
    A["API Gateway"]
    B["Order Service"]
    C["Inventory Service"]
    D[("Order Database")]
    E[("Inventory Database")]
    A --> B
    B --> C
    B --> D
    C --> E
~~~

Sơ đồ thành phần giúp nhận diện trách nhiệm và phụ thuộc logic. Nó không nhất thiết cho biết mỗi thành phần chạy trên máy nào.

### 3.3. Sơ đồ triển khai (deployment)

Sơ đồ triển khai đặt phần mềm lên hạ tầng: máy ảo, node, container runtime, subnet, load balancer, storage và vùng sẵn sàng.

~~~mermaid
flowchart TB
    Internet["Internet"]
    LB["Load Balancer"]
    subgraph AppZone["Vùng ứng dụng"]
        A1["App instance 1"]
        A2["App instance 2"]
    end
    subgraph DataZone["Vùng dữ liệu"]
        DB[("Database primary")]
        R[("Read replica")]
    end
    Internet --> LB
    LB --> A1
    LB --> A2
    A1 --> DB
    A2 --> DB
    DB --> R
~~~

Cần tránh trộn ba mức này vào một hình duy nhất nếu nó khiến sơ đồ khó đọc. Một ứng dụng có thể được triển khai thành nhiều instance; một instance có thể chứa nhiều module; và một hệ thống có thể gọi nhiều hệ thống bên ngoài.

## 4. Lưu ý về từ container trong sơ đồ kiến trúc

Trong C4 Model, từ **container** có nghĩa là một đơn vị có thể chạy hoặc lưu trữ dữ liệu, ví dụ ứng dụng web, API service hoặc database. Nó không nhất thiết là Docker container hay một container của Kubernetes.

Trong sơ đồ triển khai hoặc sơ đồ hạ tầng, container có thể mang nghĩa công nghệ cụ thể như OCI container. Khi đọc sơ đồ, cần xem ngữ cảnh và chú giải để tránh nhầm đơn vị kiến trúc với cách đóng gói tiến trình.

Cũng cần phân biệt:

- **Component:** một phần có trách nhiệm rõ trong ứng dụng.
- **Process:** một tiến trình đang chạy với không gian địa chỉ và tài nguyên riêng.
- **Container runtime unit:** một môi trường đóng gói tiến trình theo công nghệ triển khai.
- **Host / node:** máy vật lý hoặc máy ảo cung cấp tài nguyên thực thi.

Một component không nhất thiết tương ứng một process; một process cũng có thể chứa nhiều component.

## 5. Đọc ranh giới trước khi đọc mũi tên

Ranh giới cho biết nơi trách nhiệm, quyền sở hữu hoặc mô hình tin cậy thay đổi. Các loại ranh giới thường gặp:

- **Process boundary:** hai phía chạy trong các tiến trình khác nhau.
- **Host boundary:** dữ liệu đi từ máy này sang máy khác.
- **Network boundary:** dữ liệu đi qua mạng hoặc vùng mạng có chính sách khác.
- **Trust boundary:** dữ liệu đi từ vùng tin cậy này sang vùng có mức tin cậy khác.
- **Storage boundary:** dữ liệu được chuyển từ bộ nhớ tạm sang nơi lưu trữ bền vững.
- **Administrative boundary:** hai hệ thống thuộc nhóm hoặc tổ chức vận hành khác nhau.

Ví dụ, một lời gọi hàm giữa hai module trong cùng tiến trình khác căn bản với một HTTP request qua mạng. Lời gọi hàm thường dùng chung không gian địa chỉ và không cần serialization; HTTP request cần định dạng dữ liệu, truyền tải, timeout và xử lý lỗi mạng.

~~~mermaid
flowchart LR
    subgraph Client["Thiết bị người dùng"]
        B["Browser"]
    end
    subgraph Public["Vùng biên công khai"]
        W["Web Gateway"]
    end
    subgraph Private["Vùng dịch vụ nội bộ"]
        A["Application Service"]
    end
    subgraph Data["Vùng dữ liệu"]
        DB[("Database")]
    end
    B -->|"HTTPS"| W
    W -->|"RPC nội bộ"| A
    A -->|"SQL qua kết nối riêng"| DB
~~~

Mỗi ranh giới là một điểm cần xem xét về xác thực, phân quyền, mã hóa, giới hạn tải và cách xử lý lỗi.

## 6. Cách đọc mũi tên và nhãn luồng dữ liệu

Mũi tên thường biểu diễn hướng truyền thông tin hoặc hướng phụ thuộc. Nhưng ý nghĩa chính xác phải được xác định từ nhãn.

Một nhãn luồng tốt nên cho biết một số thông tin:

- Nguồn và đích.
- Loại dữ liệu hoặc sự kiện.
- Giao thức hoặc cơ chế truyền.
- Đồng bộ hay bất đồng bộ.
- Có xác thực, mã hóa hoặc kiểm tra quyền ở ranh giới hay không.
- Thời điểm hoặc điều kiện truyền dữ liệu.

Ví dụ, nhãn **POST /orders, HTTPS, synchronous** hữu ích hơn một mũi tên không tên. Nhãn **OrderCreated event, queue, asynchronous** giúp người đọc hiểu đây là thông điệp được gửi vào hàng đợi, không phải lời gọi đợi consumer xử lý xong.

Không suy luận rằng mọi mũi tên đều có cùng chiều với luồng phản hồi. Một request-response thường có ít nhất hai hướng logic: request đi tới server và response quay lại client. Có thể vẽ hai mũi tên riêng hoặc dùng sequence diagram để thể hiện rõ.

## 7. Phân biệt luồng dữ liệu và luồng điều khiển

**Data flow (luồng dữ liệu)** mô tả dữ liệu di chuyển, được biến đổi hoặc lưu trữ như thế nào.

**Control flow (luồng điều khiển)** mô tả bước nào được thực hiện tiếp theo, điều kiện nào quyết định nhánh và thành phần nào điều phối hoạt động.

Ví dụ, trong quy trình thanh toán:

- Dữ liệu: mã đơn hàng, số tiền, token thanh toán và kết quả giao dịch.
- Điều khiển: kiểm tra giỏ hàng, giữ tồn kho, gọi cổng thanh toán, xác nhận đơn hoặc hoàn tác.

Một sơ đồ chỉ có mũi tên dữ liệu có thể chưa thể hiện nhánh lỗi. Một sơ đồ chỉ có bước điều khiển có thể không cho biết dữ liệu nhạy cảm nào đi qua từng thành phần.

Khi điều tra sự cố, cần hỏi cả hai: dữ liệu nào đã đi qua và điều khiển đã rẽ sang nhánh nào?

### 7.1. Ký hiệu trong Data Flow Diagram cổ điển

Trong một DFD cổ điển, bốn loại ký hiệu thường gặp là:

- **External entity:** tác nhân hoặc hệ thống nằm ngoài phạm vi đang mô tả, ví dụ người dùng hay cổng thanh toán.
- **Process:** bước nhận dữ liệu, biến đổi dữ liệu và tạo đầu ra.
- **Data store:** nơi dữ liệu được giữ, ví dụ database hoặc kho tệp.
- **Data flow:** mũi tên có tên mô tả dữ liệu đi giữa entity, process và data store.

Các trường phái ký hiệu có thể vẽ process bằng hình tròn, hình chữ nhật bo góc hoặc ký hiệu khác; data store cũng có nhiều cách vẽ. Hãy dùng legend của sơ đồ thay vì chỉ dựa vào hình dạng. Một DFD tập trung vào dữ liệu được biến đổi và lưu trữ; nó thường không mô tả thứ tự thời gian chính xác như sequence diagram.

DFD có thể được phân rã theo mức: sơ đồ ngữ cảnh cho thấy hệ thống như một process lớn cùng các entity bên ngoài; các mức chi tiết tiếp theo tách process đó thành các process nhỏ hơn. Khi phân rã, cần giữ cân bằng các luồng vào/ra giữa sơ đồ cha và sơ đồ con để không làm mất hoặc tự tạo dữ liệu.

## 8. Đọc luồng đồng bộ và bất đồng bộ

### 8.1. Luồng đồng bộ (synchronous)

Trong giao tiếp đồng bộ, bên gọi thường chờ kết quả của thao tác trước khi tiếp tục bước phụ thuộc.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as API
    participant D as Database
    C->>A: Gửi request
    A->>D: Query
    D-->>A: Kết quả
    A-->>C: Response
~~~

Đường đi này dễ theo dõi vì request và response nằm trong cùng chuỗi xử lý. Nhưng thời gian phản hồi phụ thuộc vào các bước chờ nhau. Nếu database chậm, API có thể giữ connection và tài nguyên lâu hơn.

### 8.2. Luồng bất đồng bộ (asynchronous)

Trong giao tiếp bất đồng bộ, producer gửi công việc hoặc sự kiện rồi có thể tiếp tục trước khi consumer xử lý xong.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as Order API
    participant Q as Message Queue
    participant W as Worker
    participant D as Database
    C->>A: Tạo đơn
    A->>D: Lưu trạng thái Pending
    A->>Q: Publish OrderCreated
    Q-->>A: Broker xác nhận nhận message
    A-->>C: Trả mã đơn
    Q->>W: Deliver message
    W->>D: Xử lý và cập nhật đơn
~~~

Response từ broker chỉ có thể xác nhận message được broker nhận theo mức bảo đảm đã cấu hình. Nó không tự chứng minh worker đã xử lý thành công nghiệp vụ.

Bất đồng bộ giúp tách tốc độ producer và consumer, nhưng tạo thêm trạng thái trung gian, retry, duplicate delivery, dead-letter queue và độ trễ hội tụ.

## 9. Đọc sequence diagram theo thời gian

Sequence diagram mô tả tương tác theo trục thời gian. Mỗi participant là một thành phần; đường thẳng đứng là lifeline; mũi tên là thông điệp hoặc lời gọi.

Các ký hiệu thường gặp:

- Mũi tên liền: lời gọi hoặc thông điệp được gửi.
- Mũi tên nét đứt: phản hồi hoặc thông điệp trả về trong nhiều quy ước.
- Activation bar: khoảng thời gian participant đang thực hiện công việc.
- alt: các nhánh điều kiện.
- opt: một nhánh tùy chọn.
- loop: phần lặp.
- par: các nhánh song song.
- Note: chú thích về điều kiện hoặc hành vi.

Ví dụ nhánh thành công và thất bại:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as API
    participant P as Payment Service
    C->>A: POST /checkout
    A->>P: Authorize payment
    alt Thanh toán thành công
        P-->>A: Approved
        A-->>C: 201 Created
    else Thanh toán bị từ chối
        P-->>A: Declined
        A-->>C: 402 Payment Required
    else Timeout
        P--xA: Không có phản hồi đúng hạn
        A-->>C: 504 Gateway Timeout
    end
~~~

Khi đọc, hãy kiểm tra nhánh timeout riêng. Timeout không đồng nghĩa thao tác ở phía server chắc chắn chưa xảy ra. Server có thể đã xử lý và commit nhưng response bị mất trên đường về.

## 10. Theo dõi dữ liệu qua các dạng biểu diễn

Dữ liệu thường thay đổi dạng khi đi qua hệ thống:

1. Người dùng nhập dữ liệu trong giao diện.
2. Client chuyển thành JSON hoặc định dạng request.
3. API giải mã và xác thực dữ liệu.
4. Service chuyển thành đối tượng nghiệp vụ.
5. Repository chuyển thành câu lệnh database.
6. Database lưu thành record hoặc page.
7. Event được serialize để gửi qua broker.
8. Consumer giải mã và cập nhật một hệ thống khác.

Mỗi lần biến đổi có thể tạo lỗi:

- Mất trường hoặc dùng sai tên trường.
- Sai đơn vị, ví dụ mili giây bị hiểu thành giây.
- Sai encoding hoặc timezone.
- Mất độ chính xác số.
- Dùng schema phiên bản không tương thích.
- Mapping enum hoặc trạng thái không đầy đủ.
- Ghi dữ liệu nhưng không phát sự kiện, hoặc ngược lại.

Sơ đồ luồng dữ liệu nên thể hiện nơi dữ liệu được validate, serialize, transform, persist và publish nếu các bước đó quan trọng với câu hỏi đang xét.

## 11. Phân loại dữ liệu theo mức độ nhạy cảm

Không phải dữ liệu nào đi qua hệ thống cũng có thể ghi vào log hoặc truyền tới mọi thành phần.

Các nhóm thường gặp:

- Dữ liệu công khai.
- Dữ liệu nội bộ.
- Dữ liệu cá nhân.
- Bí mật xác thực như password, API token hoặc private key.
- Dữ liệu tài chính hoặc dữ liệu có yêu cầu bảo vệ đặc biệt.

Khi vẽ data flow diagram, hãy đánh dấu những luồng mang dữ liệu nhạy cảm và các ranh giới mà dữ liệu đi qua. Từ đó có thể kiểm tra TLS, mã hóa lưu trữ, quyền truy cập, masking, retention và audit log.

Không ghi nguyên token, mật khẩu hoặc khóa riêng vào log chỉ để thuận tiện debug. Nếu cần tương quan request, dùng request ID hoặc trace ID thay vì dùng bí mật làm định danh.

## 12. Đọc dependency graph để hiểu đường đi của lỗi

Dependency graph mô tả thành phần nào cần thành phần nào để hoàn thành công việc.

~~~mermaid
flowchart LR
    U["Client"]
    G["API Gateway"]
    O["Order Service"]
    I["Inventory Service"]
    P["Payment Service"]
    D[("Order DB")]
    Q[["Event Queue"]]
    W["Notification Worker"]
    U --> G
    G --> O
    O --> D
    O --> I
    O --> P
    O --> Q
    Q --> W
~~~

Nếu Payment Service lỗi, request tạo đơn có thể thất bại nếu thanh toán là bước bắt buộc đồng bộ. Nếu Notification Worker lỗi, đơn hàng có thể vẫn được tạo nhưng thông báo bị trễ. Hai lỗi có mức ảnh hưởng khác nhau vì vị trí của chúng trong dependency graph khác nhau.

Một thành phần nằm trên đường đi bắt buộc của request thường ảnh hưởng trực tiếp đến khả năng hoàn thành request. Một thành phần phục vụ công việc nền có thể chỉ làm chậm hoặc thiếu một tác vụ phụ.

## 13. Failure domain: lỗi thường bị giới hạn trong một phạm vi

**Failure domain (miền lỗi)** là phạm vi thành phần có thể cùng bị ảnh hưởng bởi một sự cố chung.

Ví dụ:

- Một process bị crash nhưng host vẫn hoạt động.
- Một host mất điện ảnh hưởng mọi process trên host đó.
- Một rack hoặc availability zone gặp sự cố ảnh hưởng nhiều host.
- Một subnet bị lỗi định tuyến ảnh hưởng các dịch vụ đi qua subnet đó.
- Một credential bị lộ có thể ảnh hưởng mọi dịch vụ dùng chung credential.
- Một database cluster lỗi có thể ảnh hưởng nhiều ứng dụng phụ thuộc vào nó.

Dự phòng chỉ hiệu quả nếu các bản dự phòng không cùng chịu một lỗi chung. Hai instance trên cùng host không bảo vệ được khi host mất điện. Hai replica trong cùng một vùng mạng không bảo vệ được khi vùng mạng đó bị cô lập.

Khi đọc deployment diagram, hãy xem các bản sao nằm ở failure domain nào, có dùng chung nguồn điện, mạng, storage, credential hoặc control plane không.

## 14. Phân biệt lỗi cục bộ, lỗi phụ thuộc và lỗi lan truyền

- **Lỗi cục bộ:** một thành phần gặp lỗi nhưng các thành phần khác vẫn hoạt động.
- **Lỗi phụ thuộc:** một thành phần không thể hoàn thành công việc vì dịch vụ nó cần đang lỗi.
- **Lỗi lan truyền (cascading failure):** lỗi ở một thành phần khiến thành phần khác quá tải hoặc lỗi theo, tạo thành chuỗi sự cố rộng hơn.

Ví dụ, database chậm khiến API giữ nhiều request đang chờ. Connection pool bị chiếm hết; request mới không lấy được connection. Gateway bắt đầu timeout và retry; retry tạo thêm tải lên API và database. Một sự cố chậm ở database có thể biến thành lỗi diện rộng.

~~~mermaid
flowchart TD
    D["Database chậm"]
    P["API giữ connection lâu"]
    C["Connection pool cạn"]
    T["Request timeout"]
    R["Client retry"]
    L["Tải tăng thêm"]
    D --> P --> C --> T --> R --> L
    L --> D
~~~

Đường đi lỗi có vòng phản hồi. Nếu chỉ nhìn log của Gateway, có thể thấy timeout và retry nhưng không thấy nguyên nhân gốc là database hoặc pool.

## 15. Đọc đường đi của lỗi theo chuỗi nguyên nhân

Một cách hữu ích là tách sự cố thành các lớp:

1. **Trigger:** sự kiện khởi phát, ví dụ một node mất kết nối.
2. **Fault:** lỗi bên trong thành phần, ví dụ socket không thể kết nối.
3. **Error state:** trạng thái sai hoặc thiếu dữ liệu được tạo ra.
4. **Propagation:** lỗi truyền sang thành phần phụ thuộc.
5. **Symptom:** biểu hiện người dùng thấy, ví dụ request trả 503.
6. **Impact:** ảnh hưởng cuối cùng, ví dụ người dùng không thể tạo đơn.

Không phải lúc nào các lớp cũng xuất hiện theo thứ tự rõ ràng. Một lỗi có thể bị che bởi retry hoặc fallback, và triệu chứng xuất hiện muộn hơn nguyên nhân.

Ví dụ:

~~~text
Trigger: network packet loss tăng
Fault: kết nối tới database bị timeout
Error: transaction không hoàn tất trong deadline
Propagation: API giữ request và pool slot
Symptom: p99 tăng, sau đó 503
Impact: người dùng không thể thanh toán
~~~

Phân biệt nguyên nhân với triệu chứng giúp tránh chỉ tăng timeout hoặc restart service mà không xử lý lỗi nền.

## 16. Timeout, retry và lỗi không xác định kết quả

Timeout chỉ nói rằng caller không nhận được kết quả trong thời gian cho phép. Nó không chứng minh thao tác phía server đã thất bại.

Ví dụ:

1. Client gửi yêu cầu thanh toán.
2. Payment Service nhận và gửi lệnh tới nhà cung cấp.
3. Nhà cung cấp xử lý thành công.
4. Response bị mất hoặc đến sau deadline.
5. Client nhận timeout.

Nếu client retry một yêu cầu không idempotent, có thể phát sinh hai giao dịch. Vì vậy, sơ đồ phải thể hiện nơi tạo idempotency key, nơi lưu kết quả và nơi quyết định retry.

Một chính sách retry cần xác định:

- Lỗi nào có thể retry.
- Số lần thử tối đa.
- Deadline tổng và timeout từng lần.
- Backoff và jitter.
- Idempotency hoặc cơ chế chống xử lý trùng.
- Điều kiện dừng và cách trả lỗi cuối.

Không retry vô hạn. Retry có thể làm dịch vụ đang suy giảm quá tải thêm.

## 17. Đọc luồng giao dịch và ranh giới commit

Một request có thể gồm nhiều bước nhưng chỉ một số bước là commit bền vững.

Ví dụ tạo đơn:

1. Kiểm tra dữ liệu.
2. Giữ tồn kho.
3. Tạo giao dịch thanh toán.
4. Ghi đơn hàng.
5. Phát sự kiện.
6. Gửi thông báo.

Nếu mỗi bước dùng một hệ thống riêng, toàn bộ quy trình có thể không nằm trong một transaction ACID duy nhất. Một lỗi sau bước 3 có thể để lại trạng thái trung gian.

Khi đọc sơ đồ, hãy đánh dấu:

- Điểm dữ liệu được commit bền vững.
- Điểm phát sinh tác dụng phụ bên ngoài.
- Điểm có thể retry an toàn.
- Điểm cần bù trừ hoặc rollback.
- Điểm mà trạng thái có thể chưa nhất quán tạm thời.

Transactional outbox là một mẫu thường dùng để ghi dữ liệu nghiệp vụ và sự kiện cần phát vào cùng transaction database; một tiến trình riêng sau đó gửi sự kiện tới broker. Mẫu này giảm nguy cơ ghi đơn thành công nhưng event bị mất giữa hai thao tác độc lập. Consumer vẫn cần xử lý duplicate một cách an toàn.

## 18. Hàng đợi, giao nhận ít nhất một lần và duplicate

Một message broker có thể giao lại message nếu consumer không xác nhận đúng hạn, consumer bị crash hoặc broker không biết chắc xử lý đã hoàn tất hay chưa.

Với semantics **at-least-once**, một message có thể được giao nhiều lần. Consumer phải thiết kế idempotent hoặc dùng khóa chống trùng.

Sơ đồ:

~~~mermaid
sequenceDiagram
    participant Q as Queue
    participant W as Worker
    participant D as Database
    Q->>W: Deliver message M
    W->>D: Ghi kết quả
    D-->>W: Commit thành công
    Note over W: Worker crash trước ACK
    Q->>W: Redeliver message M
    W->>D: Kiểm tra idempotency key
    D-->>W: Đã xử lý trước đó
    W-->>Q: ACK
~~~

Nếu worker ghi kết quả xong nhưng crash trước ACK, broker có thể gửi lại. Nếu consumer không có cơ chế idempotency, tác dụng phụ có thể xảy ra hai lần.

Khi đọc sơ đồ queue, hãy tìm vị trí ACK, retry, visibility timeout, dead-letter queue, thứ tự message và nơi lưu trạng thái đã xử lý.

## 19. Backpressure và hàng đợi tăng không giới hạn

Nếu producer tạo công việc nhanh hơn consumer xử lý, queue depth tăng. Điều này có thể làm tăng bộ nhớ, thời gian chờ và tuổi của message.

Backpressure là cơ chế làm chậm hoặc giới hạn producer khi consumer không theo kịp. Các cách phổ biến:

- Giới hạn số message đang chờ.
- Giới hạn concurrency của consumer.
- Từ chối hoặc trả mã quá tải khi queue đầy.
- Điều chỉnh tốc độ nhận dữ liệu.
- Dùng bounded queue và chính sách drop có chủ đích cho dữ liệu có thể bỏ.
- Scale consumer khi có đủ tài nguyên và không bị bottleneck ở dependency khác.

Một queue không giới hạn có thể che giấu quá tải trong một thời gian, sau đó tạo ra độ trễ rất lớn hoặc hết bộ nhớ. Khi vẽ luồng dữ liệu, hãy thể hiện giới hạn queue và hành vi khi queue đầy.

## 20. Observability: dùng logs, metrics và traces cùng nhau

Ba nhóm dữ liệu quan sát trả lời các câu hỏi khác nhau:

| Tín hiệu | Trả lời câu hỏi | Ví dụ |
|---|---|---|
| Logs | Điều gì đã xảy ra tại một thời điểm? | Timeout tới database, lỗi xác thực |
| Metrics | Hiện tượng xảy ra thường xuyên hoặc nghiêm trọng đến đâu? | Error rate, p99, queue depth |
| Traces | Một request đi qua những thành phần nào và mất thời gian ở đâu? | Gateway 5 ms, API 40 ms, DB 800 ms |

Không có tín hiệu nào thay thế hoàn toàn hai tín hiệu còn lại. Metric phát hiện bất thường; trace chỉ ra đường đi của request; log cung cấp chi tiết sự kiện bên trong span.

Telemetry phải có timestamp, service name, environment và các trường tương quan phù hợp. Đồng hồ các máy cần được đồng bộ đủ tốt để sắp xếp sự kiện; trong một process, thời lượng nên đo bằng monotonic clock để tránh sai lệch do đồng hồ hệ thống thay đổi.

## 21. Trace ID, span và context propagation

Distributed tracing mô tả một request qua nhiều dịch vụ bằng một trace gồm các span.

- **Trace:** toàn bộ hành trình của một request hoặc một công việc logic.
- **Span:** một thao tác có thời gian bắt đầu, kết thúc, thuộc tính và quan hệ cha-con.
- **Trace ID:** định danh chung cho trace.
- **Span ID:** định danh một span.
- **Parent span:** span gọi hoặc tạo ra span hiện tại.
- **Context propagation:** truyền trace context qua HTTP header, message metadata hoặc cơ chế tương đương.

~~~mermaid
flowchart LR
    A["Gateway<br/>Span A"]
    B["Order API<br/>Span B"]
    C["Inventory<br/>Span C"]
    D["Database<br/>Span D"]
    A --> B
    B --> C
    B --> D
~~~

Nếu service gọi tiếp service khác nhưng không truyền trace context, trace có thể bị đứt. Với message queue, context cần được đưa vào metadata của message để consumer tạo span liên quan.

Không đưa dữ liệu bí mật hoặc dữ liệu cá nhân vào baggage/trace attributes nếu không có lý do và chính sách phù hợp.

## 22. Đọc waterfall trace để tìm đoạn chậm

Waterfall trace hiển thị span theo thời gian. Một request có thể gồm:

- DNS lookup.
- TCP connect.
- TLS handshake.
- Chờ connection pool.
- Gọi service phụ thuộc.
- Query database.
- Đọc/ghi object storage.
- Serialize response.

Nếu tổng thời gian là 1.2 giây và span database chiếm 900 ms, database hoặc đường truy cập database đáng được điều tra. Nếu span chờ connection pool chiếm 700 ms nhưng query chỉ 20 ms, vấn đề có thể nằm ở giới hạn pool hoặc connection bị giữ quá lâu.

Một số lưu ý:

- Span cha thường bao trùm thời gian của span con; không cộng mọi span một cách máy móc.
- Các span song song có thể chồng thời gian.
- Trace sampling có thể bỏ qua một số request.
- Span không xuất hiện có thể do instrumentation thiếu, context bị mất hoặc sampling.
- Thời gian mạng đo ở caller có thể gồm cả queueing và thời gian chờ server.

Đừng kết luận nguyên nhân chỉ từ một trace. So sánh nhiều trace, metric và log trong cùng cửa sổ thời gian.

## 23. Thiết kế log để truy vết

Log có cấu trúc giúp lọc và tương quan sự kiện. Một bản ghi có thể gồm:

~~~json
{
  "timestamp": "2026-11-29T10:15:30.120Z",
  "level": "ERROR",
  "service": "order-api",
  "environment": "production",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "request_id": "req-8f31",
  "operation": "create_order",
  "dependency": "payment-service",
  "error_code": "UPSTREAM_TIMEOUT",
  "duration_ms": 1500
}
~~~

Các trường giúp tìm tất cả log của một request, lọc theo service hoặc nhóm lỗi. Không nên ghi một đoạn text dài không có cấu trúc rồi kỳ vọng có thể truy vấn chính xác.

Tránh ghi secret, authorization header, cookie, private key hoặc dữ liệu cá nhân không cần thiết. Cần có retention, phân quyền truy cập và masking phù hợp.

## 24. Metrics và cardinality

Metrics giúp nhìn xu hướng và mức độ ảnh hưởng. Các metric thường dùng:

- Request rate.
- Error rate.
- Latency histogram và p50/p95/p99.
- CPU, memory, file descriptor và connection pool usage.
- Queue depth và message age.
- Retry count.
- Database connection wait.
- Saturation của thread pool hoặc worker pool.

Không nên đưa giá trị có cardinality rất cao như request ID, user ID hoặc trace ID làm label của metric. Điều đó có thể tạo hàng triệu time series, tăng chi phí và làm hệ thống monitoring quá tải. Những định danh này phù hợp hơn với log hoặc trace.

Metrics nên có nhãn ổn định như service, route template, status class, region hoặc dependency name. Dùng route template thay vì URL chứa ID động để tránh cardinality bùng nổ.

## 25. Phân loại lỗi để chọn hành động đúng

Không phải lỗi nào cũng nên retry hoặc trả cùng một mã.

| Nhóm lỗi | Ví dụ | Hành động thường cân nhắc |
|---|---|---|
| Validation | Thiếu trường, sai định dạng | Trả lỗi client; không retry |
| Authentication | Token hết hạn hoặc không hợp lệ | Yêu cầu xác thực lại theo chính sách |
| Authorization | Không đủ quyền | Từ chối; không retry |
| Not found | Tài nguyên không tồn tại | Kiểm tra định danh hoặc trạng thái |
| Conflict | Version không khớp, idempotency conflict | Đọc trạng thái và xử lý nghiệp vụ |
| Rate limit | Vượt quota | Backoff theo hướng dẫn hoặc giảm tải |
| Dependency timeout | Dịch vụ phụ thuộc không phản hồi | Retry có giới hạn nếu thao tác an toàn |
| Resource exhaustion | Hết connection, RAM hoặc disk | Giảm tải, khôi phục tài nguyên |
| Internal bug | Null dereference, invariant sai | Ghi nhận, điều tra và sửa lỗi |

Mã HTTP hoặc error code chỉ là một phần ngữ nghĩa. Ví dụ 503 có thể do quá tải hoặc dependency không sẵn sàng; cần xem log và trace để xác định nguyên nhân.

## 26. Quy trình truy vết sự cố từ triệu chứng tới nguyên nhân

Khi người dùng báo một chức năng bị lỗi, có thể làm theo trình tự:

1. Xác định thao tác, thời điểm, phạm vi người dùng và môi trường bị ảnh hưởng.
2. Tìm metric để xác nhận error rate, latency và tài nguyên thay đổi khi nào.
3. Lấy request ID hoặc trace ID từ một request lỗi.
4. Đọc trace theo thứ tự thời gian, tìm span chậm hoặc thất bại đầu tiên.
5. Mở log của service và span liên quan để xem error code, dependency và trạng thái.
6. Kiểm tra deployment, cấu hình, thay đổi schema hoặc thay đổi traffic gần thời điểm xảy ra lỗi.
7. Đối chiếu dependency graph và failure domain để xác định phạm vi ảnh hưởng.
8. Xác định lỗi gốc, lỗi lan truyền và triệu chứng thứ cấp.
9. Áp dụng biện pháp giảm tác động có thể đảo ngược, ví dụ rollback, giảm concurrency hoặc tạm ngắt dependency không thiết yếu.
10. Sau khi ổn định, tái hiện lỗi và bổ sung kiểm thử, cảnh báo hoặc giới hạn bảo vệ.

Không nên bắt đầu bằng cách restart mọi service. Restart có thể xóa dấu vết tạm thời, làm mất request đang xử lý hoặc che đi lỗi cấu hình.

## 27. Ví dụ tổng hợp: request tạo đơn hàng bị timeout

Giả sử người dùng nhấn nút tạo đơn và nhận thông báo timeout. Đường đi có thể là:

~~~mermaid
sequenceDiagram
    participant U as Browser
    participant G as API Gateway
    participant O as Order Service
    participant I as Inventory
    participant P as Payment
    participant D as Order DB
    U->>G: POST /orders
    G->>O: Forward request
    O->>I: Reserve stock
    I-->>O: Reserved
    O->>P: Authorize payment
    Note over P: Xử lý lâu
    P--xO: Response đến sau deadline
    O-->>G: Timeout / unknown outcome
    G-->>U: 504 Gateway Timeout
~~~

Câu hỏi cần trả lời:

- Inventory đã giữ hàng chưa?
- Payment đã thu tiền hay chỉ đang xử lý?
- Order DB đã ghi đơn chưa?
- Gateway timeout do deadline của chính nó hay do Order Service?
- Payment response bị mất hay nhà cung cấp chưa xử lý xong?
- Retry có thể tạo giao dịch trùng không?

Cách điều tra:

1. Tìm trace ID của request.
2. Xem span Inventory có thành công không.
3. Xem span Payment có timeout, retry hoặc response muộn không.
4. Kiểm tra log Payment Service theo idempotency key.
5. Kiểm tra trạng thái giao dịch ở nhà cung cấp thanh toán.
6. Kiểm tra Order DB để biết đơn đang Pending, Confirmed hay Failed.
7. Đối chiếu thời điểm commit và thời điểm Gateway trả 504.

Có thể người dùng thấy timeout nhưng thanh toán đã thành công. Hệ thống cần có API truy vấn trạng thái hoặc quy trình reconciliation thay vì yêu cầu người dùng gửi lại một thao tác không an toàn.

## 28. Vẽ sơ đồ phục vụ điều tra: nguyên tắc thực tế

Khi tạo sơ đồ để nhóm cùng điều tra:

- Đặt tên thành phần theo tên service hoặc trách nhiệm ổn định.
- Ghi rõ ranh giới tiến trình, host, network, trust và ownership nếu có ý nghĩa.
- Gắn nhãn mũi tên bằng loại dữ liệu, giao thức và kiểu đồng bộ.
- Đánh dấu điểm lưu bền vững, queue, cache và nơi có side effect.
- Vẽ nhánh thành công, timeout, retry và fallback nếu chúng ảnh hưởng hành vi.
- Thể hiện failure domain và bản sao dự phòng.
- Ghi phiên bản hoặc ngày cập nhật để người đọc biết sơ đồ còn phù hợp không.
- Tách sơ đồ tổng quan khỏi sơ đồ trình tự chi tiết.
- Dùng cùng một quy ước màu hoặc ký hiệu và có legend.
- Không vẽ mọi implementation detail nếu chúng không giúp trả lời câu hỏi.

Một sơ đồ vận hành cần khớp với hệ thống thực tế. Nếu service đã được tách, database đã đổi hoặc queue không còn tồn tại, sơ đồ cũ có thể dẫn điều tra đi sai hướng.

## 29. Những lỗi thường gặp khi đọc sơ đồ

- **Coi mọi mũi tên là lời gọi đồng bộ:** message queue và event bus có semantics khác request-response.
- **Bỏ qua response path:** request đi tới server nhưng lỗi có thể xảy ra trên đường trả response.
- **Nhầm sơ đồ logic với sơ đồ triển khai:** hai service trên hình có thể cùng chạy một process hoặc một host.
- **Không đánh dấu trust boundary:** dữ liệu nhạy cảm có thể đi qua vùng không tin cậy mà không có kiểm soát.
- **Coi ACK của broker là xử lý nghiệp vụ hoàn tất:** ACK có thể chỉ xác nhận nhận message.
- **Không đánh dấu commit point:** không biết thao tác đã có tác dụng bền vững hay chưa.
- **Nhầm timeout với thất bại:** kết quả có thể chưa xác định.
- **Không tính retry và duplicate:** một lỗi có thể tạo tác dụng phụ lặp.
- **Không nhìn failure domain:** các bản sao có thể cùng bị ảnh hưởng bởi một sự cố.
- **Chỉ đọc log của service trả lỗi:** nguyên nhân có thể nằm ở dependency phía trước.
- **Cộng mọi span duration:** span song song và span cha-con có thể chồng lấp.
- **Dùng request ID làm metric label:** cardinality có thể tăng quá lớn.
- **Dùng sơ đồ cũ:** thành phần và đường đi đã thay đổi nhưng tài liệu chưa cập nhật.

## 30. Checklist đọc một sơ đồ hệ thống

Khi nhận một sơ đồ mới, hãy tự hỏi:

1. Sơ đồ trả lời câu hỏi nào và phạm vi của nó là gì?
2. Mỗi hộp biểu diễn hệ thống, service, process, component hay node triển khai?
3. Ranh giới nào là process, host, network, trust hoặc storage boundary?
4. Mũi tên biểu diễn data flow, control flow, dependency hay message?
5. Giao thức và kiểu đồng bộ là gì?
6. Request và response đi theo đường nào?
7. Dữ liệu được validate, biến đổi, cache và commit ở đâu?
8. Thành phần nào là dependency bắt buộc, thành phần nào là công việc phụ?
9. Timeout, retry, queue và duplicate được xử lý ở đâu?
10. Failure domain nào có thể làm nhiều thành phần cùng lỗi?
11. Trace ID, request ID, log và metric có thể nối các bước ra sao?
12. Sơ đồ được cập nhật lần cuối khi nào và có khớp triển khai hiện tại không?

## 31. Ghi nhớ

- Chọn loại sơ đồ theo câu hỏi: context, component, deployment, data flow, sequence hoặc state machine.
- Đọc phạm vi, legend và ranh giới trước khi diễn giải mũi tên.
- Phân biệt system, component, process, container và host.
- Data flow mô tả dữ liệu di chuyển; control flow mô tả thứ tự và nhánh thực thi.
- Luồng đồng bộ khiến caller chờ; luồng bất đồng bộ tạo trạng thái trung gian và cần xử lý duplicate/retry.
- Sequence diagram giúp đọc thứ tự request, response, timeout và nhánh lỗi.
- Dependency graph giúp nhận diện thành phần bắt buộc và đường lan truyền lỗi.
- Failure domain cho biết các thành phần nào có thể cùng bị ảnh hưởng bởi một sự cố.
- Timeout không chứng minh thao tác phía server chưa commit.
- Queue có thể giao message nhiều lần; consumer cần idempotency.
- Logs, metrics và traces bổ sung cho nhau; trace context phải được truyền qua ranh giới dịch vụ.
- Đọc waterfall trace để tìm đoạn chậm, nhưng không cộng span cha-con một cách máy móc.
- Phân loại lỗi trước khi quyết định retry, fallback hoặc từ chối.
- Truy vết từ triệu chứng tới nguyên nhân bằng metric, trace, log và trạng thái dữ liệu.
- Sơ đồ phải được cập nhật theo kiến trúc và triển khai thực tế.

