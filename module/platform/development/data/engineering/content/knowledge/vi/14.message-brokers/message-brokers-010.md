# Bảo vệ topic bằng xác thực, phân quyền và mã hóa

Một topic có thể chứa dữ liệu giao dịch, thông tin khách hàng hoặc sự kiện điều khiển các bảng phân tích phía sau. Bên không được phép đọc có thể làm lộ dữ liệu; bên không được phép ghi có thể đưa dữ liệu giả vào pipeline; bên có quyền quản trị quá rộng có thể thay thời hạn lưu hoặc xóa nguồn cần để khôi phục.

Bảo vệ topic cần phối hợp ba nhóm kiểm soát: xác thực định danh bên kết nối, phân quyền cho thao tác trên tài nguyên và mã hóa dữ liệu qua các ranh giới cần bảo vệ. Mỗi nhóm giải quyết một câu hỏi khác nhau. Cần bổ sung quản lý bí mật, quản lý khóa, audit và kiểm chứng trên cả đường dữ liệu.

Bài học dùng một broker/log có topic và consumer group làm mô hình. Tên thao tác, cú pháp policy, cơ chế định danh và khả năng mã hóa của sản phẩm cụ thể có thể khác nhau. Các bảng quyền và cấu trúc minh họa dưới đây là hợp đồng thiết kế, không phải cấu hình có thể sao chép trực tiếp vào một broker bất kỳ.

## 1. Ba câu hỏi nền tảng

| Kiểm soát | Câu hỏi | Ví dụ |
|---|---|---|
| Xác thực, authentication | Bên đang kết nối là định danh nào? | Một workload được nhận diện là `svc-order-transform` |
| Phân quyền, authorization | Định danh đó được làm gì trên tài nguyên nào? | Được đọc `orders.raw`, không được xóa topic |
| Mã hóa | Ai có thể đọc dữ liệu khi nó đi qua hoặc được lưu ở đâu? | Kênh TLS và khóa mã hóa dữ liệu lưu trữ |

Một client kết nối qua kênh mã hóa chưa chắc đã được xác thực như một workload được phép đọc. Một client có chứng thư hợp lệ chưa chắc được phép ghi mọi topic. Dữ liệu được mã hóa trên đĩa cũng chưa tự ngăn một tài khoản có quyền đọc broker lấy dữ liệu qua API hợp lệ.

### 1.1. Tách các lớp bảo vệ

```mermaid
flowchart LR
    A[Workload có định danh riêng] --> B[Kênh truyền được xác minh]
    B --> C[Xác thực tại điểm tiếp nhận]
    C --> D[Kiểm tra quyền theo tài nguyên và thao tác]
    D --> E[Broker và dữ liệu lưu trữ]
    E --> F[Consumer được phép]
    F --> G[Kho dữ liệu, state, retry và DLQ]
    H[Quản lý bí mật và khóa] --> A
    H --> E
    I[Audit và giám sát] --> C
    I --> D
    I --> G
```

Sơ đồ là các trách nhiệm logic, không yêu cầu chúng chạy trong các dịch vụ riêng. Điều cần xác định là nơi nào giải mã, nơi nào kiểm tra quyền và dữ liệu còn được sao chép tới đâu.

### 1.2. Bảo vệ tính toàn vẹn cũng là bảo vệ chất lượng dữ liệu

Quyền ghi quá rộng có thể cho một dịch vụ không đúng trách nhiệm đưa sự kiện vào nguồn chuẩn. Khi đó, bảng lakehouse hoặc chỉ số kinh doanh phía sau có thể sai dù mọi bước biến đổi đều chạy thành công.

Xác thực và phân quyền giúp kiểm soát nguồn phát, nhưng không thay thế kiểm tra schema và bất biến nghiệp vụ. Một producer được cấp quyền vẫn có thể có lỗi logic hoặc bị xâm nhập. Pipeline cần kiểm tra nội dung, danh tính sự kiện và nguồn gốc theo hợp đồng.

Một header tự khai `tenant_id = T1` không phải bằng chứng client thuộc tenant T1. Nếu cần ràng buộc định danh với nội dung, phải có cơ chế kiểm tra tương ứng tại ranh giới đáng tin cậy.

## 2. Lập bản đồ dữ liệu và ranh giới tin cậy

Trước khi cấp quyền, cần biết tài nguyên nào chứa gì và bên nào thực sự cần truy cập.

Một luồng đơn hàng có thể đi qua:

```text
Ứng dụng nguồn
    -> orders.raw
    -> dịch vụ biến đổi
    -> orders.clean
    -> consumer ghi lakehouse
    -> bảng phân tích
```

Các nhánh thường bị bỏ sót gồm `orders.retry`, `orders.dlq`, checkpoint, changelog của state, log ứng dụng, bản sao lưu và vùng lưu trữ từ xa của broker.

Nếu một thông điệp gốc chứa dữ liệu nhạy cảm, bản sao của nó trong DLQ vẫn cần mức bảo vệ phù hợp. Đổi tên topic hoặc gắn nhãn “debug” không làm dữ liệu trở nên ít nhạy cảm hơn.

### 2.1. Phân loại thao tác và tác động

| Nhóm thao tác | Rủi ro cần xem xét |
|---|---|
| Đọc payload | Lộ dữ liệu, sao chép ra một đích không được phép |
| Ghi thông điệp | Giả nguồn, làm nhiễm dữ liệu, tạo tải ngoài dự kiến |
| Tham gia hoặc thao tác consumer group | Can thiệp tiến độ hoặc phân công của workload khác, tùy khả năng hệ thống |
| Xem metadata | Lộ tên chủ đề, cấu trúc nghiệp vụ hoặc thông tin vận hành |
| Tạo/xóa/thay cấu hình topic | Mất dữ liệu, đổi thời hạn lưu, thay hành vi phục hồi |
| Dùng khóa giải mã | Đọc dữ liệu lưu hoặc payload đã được mã hóa theo phạm vi khóa |
| Quản trị broker/hệ thống | Tác động rộng tới khả năng phục vụ và dữ liệu |

Không mặc định rằng quyền “read” duy nhất bao phủ chính xác mọi thao tác trên. Cần ánh xạ từng nhu cầu sang permission thực tế của hệ thống.

### 2.2. Xác định bên cần được ngăn cách

Các ranh giới có thể gồm môi trường phát triển và sản xuất, dịch vụ khác nhau, tenant khác nhau, người vận hành và workload, hoặc ứng dụng với quản trị viên hạ tầng.

Mỗi ranh giới cần một cách cưỡng chế. Nếu hai workload dùng cùng một tài khoản broker và cùng một bí mật, broker thường chỉ thấy một định danh; không thể audit hoặc thu hồi riêng chúng bằng policy dựa trên danh tính đó.

Nếu cần ngăn người có quyền quản trị broker đọc payload, mã hóa ổ đĩa do chính hạ tầng broker quản lý có thể chưa đạt yêu cầu đó. Cần xem mô hình khóa và điểm giải mã, thay vì chỉ kiểm tra ô “encryption enabled”.

## 3. Thiết kế định danh cho workload

### 3.1. Một định danh gắn với một trách nhiệm và môi trường

Nên xác định định danh theo workload và môi trường, chẳng hạn consumer biến đổi ở sản xuất khác consumer thử nghiệm. Có thể có nhiều instance cùng thực hiện một trách nhiệm theo mô hình định danh mà nền tảng hỗ trợ, nhưng quyền và audit phải phản ánh đúng workload.

Không dùng chung tài khoản quản trị cho producer, consumer, job replay và người xem metric. Khi một bí mật bị lộ hoặc một job cần dừng, việc dùng chung làm phạm vi thu hồi lớn và khó biết ai đã thực hiện thao tác.

Định danh workload cũng không nên phụ thuộc lâu dài vào tài khoản cá nhân của người triển khai. Vòng đời nhân sự và vòng đời dịch vụ là hai việc khác nhau.

### 3.2. Các cơ chế xác thực và phần cần kiểm tra

Một broker có thể hỗ trợ chứng thư client, token, cơ chế challenge-response hoặc tích hợp một hệ thống định danh khác. Lựa chọn phụ thuộc khả năng và nền tảng đang dùng.

| Cơ chế minh họa | Phần phải xác định |
|---|---|
| Chứng thư client | CA được tin cậy, danh tính được ánh xạ từ chứng thư, hạn dùng và cách thu hồi |
| Token | Bên phát được tin cậy, đối tượng nhận dự kiến, thời hạn và phạm vi sử dụng |
| Tên đăng nhập/bí mật hoặc cơ chế tương ứng | Kênh truyền bảo vệ, nơi lưu bí mật, luân chuyển và thu hồi |
| Danh tính do nền tảng cấp | Ràng buộc workload, môi trường và cách broker kiểm tra danh tính |

Không tự xây một giao thức mật mã hoặc tự suy ra định danh chỉ từ một trường do client gửi mà không kiểm chứng.

Với token, kiểm tra chữ ký hoặc trạng thái token theo cơ chế đúng chưa phải toàn bộ: cần xác nhận token dành cho dịch vụ/đối tượng nhận phù hợp và còn hiệu lực. Một token hợp lệ cho hệ thống khác không tự trở thành quyền vào broker này.

### 3.3. Ánh xạ định danh là một bước bảo mật

Chứng thư do CA tin cậy cấp không có nghĩa mọi chủ thể có chứng thư đó được làm cùng việc. Broker cần ánh xạ thuộc tính định danh theo quy tắc rõ, rồi áp policy cho đúng principal.

Nếu quy tắc ánh xạ bỏ mất môi trường hoặc tên dịch vụ, nhiều workload khác nhau có thể bị gộp thành một principal rộng quyền. Cần kiểm chứng kết quả định danh thực tế xuất hiện trong audit, không chỉ nhìn tên file chứng thư.

Một chuỗi chứng thư hợp lệ và một policy đúng nhưng áp lên nhầm principal vẫn có thể tạo quyền vượt nhu cầu.

## 4. Phân quyền theo tài nguyên và thao tác

### 4.1. Quyền tối thiểu theo công việc

Producer chỉ ghi `orders.raw` không mặc định cần đọc topic đó, thay cấu hình hoặc xóa dữ liệu. Consumer ghi lakehouse cần đọc nguồn được giao và dùng group phù hợp, nhưng không mặc định cần quyền quản trị broker.

Một job replay có thể cần quyền đọc lịch sử rộng theo thời gian, nhưng đích ghi nên giới hạn theo mục tiêu. Không cấp quyền ghi topic chuẩn chỉ vì job đó có thể đọc raw.

Tách quyền xử lý dữ liệu với quyền tạo/xóa/thay cấu hình tài nguyên giúp giảm phạm vi tác động của một lỗi ứng dụng.

### 4.2. Tài nguyên cần bao gồm cả group và định danh điều phối

Nhiều hệ thống kiểm tra quyền trên topic và quyền liên quan tới consumer group riêng. Một client được đọc topic chưa chắc đủ quyền tham gia group mong muốn. Ngược lại, cấp quyền group không tự thay quyền đọc topic.

Cần ánh xạ cả các tài nguyên phục vụ giao dịch hoặc điều phối nếu workload sử dụng chúng. Không cấp wildcard rộng để chữa một lỗi quyền chưa được hiểu; trước hết xác định thao tác bị từ chối và principal thực tế.

Những permission cụ thể, cách match prefix, wildcard và thứ tự ưu tiên allow/deny phải theo hệ thống. Bài sử dụng tư duy mặc định từ chối khi chưa có quyền cần thiết, nhưng không giả định một cú pháp hay quy tắc ưu tiên dùng chung.

### 4.3. Policy theo prefix cần biên rõ

Một policy cho `orders.*` có thể vô tình bao gồm raw, DLQ, staging và topic mới chưa được phân loại. Prefix theo chuỗi cũng có thể match rộng hơn ý định nếu sản phẩm không hiểu ranh giới như người viết policy tưởng.

Cần kiểm tra tập tài nguyên thực sự được match, quy tắc đặt tên và trách nhiệm cấp quyền khi topic mới xuất hiện. Tên gần giống không có nghĩa cùng mức nhạy cảm.

Quyền tạo topic cũng cần xét. Nếu ứng dụng có thể tạo tài nguyên mới theo một tên match policy rộng, nó có thể làm thay đổi phạm vi dữ liệu được tiếp nhận ngoài kế hoạch.

### 4.4. Mạng là một lớp bổ sung

Giới hạn đường mạng tới broker giúp giảm bề mặt tiếp cận và phân tách môi trường. Tuy nhiên, địa chỉ mạng không thay thế danh tính workload, nhất là khi nhiều dịch vụ dùng chung một vùng mạng hoặc hạ tầng chuyển tiếp.

Kết nối từ một mạng được tin cậy vẫn cần kiểm tra xác thực và quyền theo thiết kế. Ngược lại, không nên coi việc đã có credential là lý do phải mở mọi endpoint quản trị ra mọi nơi.
## 5. Ma trận quyền thực hành

Giả sử môi trường sản xuất có các topic:

```text
orders.raw
orders.clean
orders.retry
orders.dlq
orders.replay-staging
```

Dữ liệu raw, retry và DLQ có thể chứa thông tin gốc. `orders.clean` chỉ chứa dữ liệu theo schema đã được phê duyệt cho consumer ghi lakehouse. Topic staging phục vụ một lần tính lại có phạm vi; tên staging không làm quyền truy cập tự trở nên ít nhạy cảm.

Các định danh sau là tên minh họa, không phải tài khoản thật. Bảng ghi quyền logic mong muốn; khi hiện thực phải ánh xạ sang các permission cụ thể, gồm quyền metadata tối thiểu mà client cần.

| Principal | Đọc payload | Ghi thông điệp | Group được dùng | Quản trị topic |
|---|---|---|---|---|
| `svc-order-ingest` | Không | `orders.raw` | Không | Không |
| `svc-order-transform` | `orders.raw`, `orders.retry` | `orders.clean`, `orders.retry`, `orders.dlq` | `cg-order-transform` | Không |
| `svc-lake-sink` | `orders.clean` | Không | `cg-lake-sink` | Không |
| `svc-replay` | `orders.raw` | `orders.replay-staging` | `cg-replay-run01` | Không |
| `svc-monitor` | Không | Không | Chỉ xem thông tin vận hành được cấp, không tham gia xử lý | Không |
| `human-dlq-review` | `orders.dlq` | Không | `cg-dlq-review` nếu cách đọc yêu cầu | Không |

Người hoặc dịch vụ quản trị có chính sách riêng cho thao tác tài nguyên. Không dùng quyền đó làm quyền chạy bình thường của các workload trong bảng.

### 5.1. Đối chiếu yêu cầu truy cập

| Yêu cầu | Kết quả mong đợi | Lý do |
|---|---|---|
| Ingest ghi `orders.raw` | Cho phép | Đúng trách nhiệm producer |
| Ingest đọc payload `orders.raw` | Từ chối | Không có nhu cầu đọc đã cấp |
| Transform đọc retry và dùng group của mình | Cho phép | Đúng đường phục hồi công việc |
| Lake sink đọc `orders.raw` | Từ chối | Chỉ được đọc dữ liệu clean |
| Replay ghi `orders.clean` | Từ chối | Candidate chưa có quyền công bố vào đường chuẩn |
| Replay ghi `orders.replay-staging` | Cho phép | Đúng đích được giao |
| Monitor đọc payload clean | Từ chối | Quan sát vận hành không yêu cầu đọc payload |
| Transform xóa `orders.raw` | Từ chối | Quyền xử lý không gồm quyền quản trị |
| DLQ reviewer tự ghi lại vào raw | Từ chối | Quyền điều tra không tự gồm quyền redrive |

Nếu replay cần công bố kết quả sau kiểm chứng, có thể dùng một bước công bố với quyền được giới hạn và kiểm soát riêng. Không phải vì job đã tính đúng một lần mà nó cần quyền ghi rộng vĩnh viễn.

### 5.2. Quyền đọc topic chưa giới hạn được khoảng offset

Một kế hoạch replay có thể chỉ được giao đọc một khoảng offset hoặc một ngày dữ liệu. Quyền đọc topic thông thường trong mô hình này không tự cưỡng chế giới hạn đó.

Cần biết ranh giới nào do broker kiểm soát và ranh giới nào do kế hoạch job, dịch vụ trung gian hoặc kho dữ liệu có policy chi tiết hơn kiểm soát. Không gọi một bộ lọc trong code là ACL broker.

Tương tự, group riêng giúp tách tiến độ, nhưng không tự tách quyền đọc payload nếu hai group cùng có quyền vào một topic.

### 5.3. Quyền broker không thay quyền kho đích

`svc-lake-sink` đọc được clean chưa có nghĩa nó được ghi mọi bảng hoặc mọi đường dẫn lưu trữ. Quyền trên object storage, catalog, database và checkpoint cần được cấp riêng theo đúng trách nhiệm.

Nếu cùng credential lưu trữ được dùng cho mọi job, việc tách topic ACL vẫn chưa tạo đủ ranh giới ở đích. Cần theo dõi định danh qua toàn tuyến dữ liệu.

## 6. Bảo vệ dữ liệu trên đường truyền

### 6.1. TLS cần xác minh đúng bên nhận

Kênh TLS bảo vệ đường truyền trong phạm vi hai đầu kết nối đã thiết lập. Client cần kiểm tra chuỗi tin cậy, thời hạn và định danh endpoint theo mô hình chứng thư đang dùng.

Không tắt kiểm tra chứng thư hoặc hostname để chữa một lỗi kết nối. Một kênh mã hóa tới một endpoint giả vẫn có thể đưa dữ liệu và credential cho bên không mong muốn.

Cần xác định trust store/CA nào được tin cậy và ai có quyền thay chúng. Tin cậy một tập CA quá rộng hoặc một chứng thư không đúng danh tính có thể làm yếu ranh giới đã dự định.

Lựa chọn phiên bản giao thức và tham số mật mã cần theo khả năng nền tảng cùng chính sách bảo mật áp dụng. Không dùng một cấu hình minh họa chung thay cho kiểm tra đúng phiên bản broker và client khi triển khai.

### 6.2. Xác thực server và xác thực client là hai phần

TLS với xác thực server giúp client biết mình đang kết nối tới endpoint phù hợp. Nếu cần xác thực client bằng chứng thư, hệ thống phải có phần kiểm tra chứng thư client và ánh xạ sang principal tương ứng.

mTLS có thể cung cấp xác thực hai phía trong phạm vi kết nối đó. Nó vẫn cần policy quyền theo principal; không cấp toàn quyền chỉ vì client vượt qua kiểm tra chứng thư.

Nếu dùng token hoặc cơ chế xác thực khác trên kênh TLS, cần bảo vệ cả token, quá trình kiểm tra và nơi cấp danh tính. Mã hóa kênh không làm một token bị sao chép mất khả năng sử dụng nếu nó vẫn còn hiệu lực theo cơ chế bên nhận.

### 6.3. Kiểm tra mọi đoạn truyền, không chỉ điểm đầu

Một client có thể kết nối tới điểm bootstrap rồi nhận địa chỉ các broker khác. Cần xác nhận những endpoint thực sự được dùng tiếp theo cũng có cấu hình, danh tính và khả năng kiểm tra phù hợp.

Các đoạn khác cần xem xét gồm:

- Producer tới broker và broker tới consumer.
- Liên lạc giữa các broker hoặc thành phần điều phối theo kiến trúc.
- Broker tới lưu trữ từ xa hoặc dịch vụ quản lý khóa.
- Consumer tới database, object storage hoặc API đích.
- Công cụ quản trị, quan sát và hệ thống cấp credential.

Nếu TLS kết thúc ở một proxy rồi đoạn từ proxy tới broker đi plaintext, chỉ đoạn client–proxy được bảo vệ bằng phiên TLS đó. Cần đánh giá ranh giới mạng và chính sách cho đoạn sau, không gọi toàn tuyến là mã hóa đầu cuối mà không kiểm chứng.

### 6.4. Credential không nên lộ qua cấu hình hoặc log

Bí mật có thể được nạp từ một cơ chế quản lý phù hợp, với quyền truy cập của workload và thời hạn rõ. Không ghi mật khẩu, token hoặc private key vào repository, payload retry, báo cáo lỗi hay câu lệnh hiển thị trong log.

Cấu hình mẫu nên dùng tên tham chiếu hoặc placeholder rõ ràng. Một file cấu hình “chỉ để thử” chứa credential sản xuất vẫn là một bản sao có thể bị lộ.

## 7. Mã hóa dữ liệu được lưu

### 7.1. Xác định những nơi có bản sao

Dữ liệu có thể tồn tại trong log chính, replica, vùng lưu trữ từ xa, snapshot, bản sao lưu và các file tạm của pipeline. State hoặc checkpoint có thể chứa payload gốc, khóa nghiệp vụ hoặc dữ liệu suy ra vẫn nhạy cảm.

Mã hóa lưu trữ cần xét toàn bộ vòng đời đó cùng quyền truy cập khóa. Bảo vệ volume chính nhưng để bản sao lưu không được bảo vệ có thể làm mất ranh giới mong muốn.

Cũng cần xét metadata: tên topic, key, header và thông tin partition có thể tiết lộ cấu trúc hoặc danh tính dù value được mã hóa.

### 7.2. Mã hóa hạ tầng bảo vệ một phạm vi cụ thể

Mã hóa ở tầng đĩa hoặc dịch vụ lưu trữ giúp bảo vệ dữ liệu theo mô hình của tầng đó. Khi broker hoặc dịch vụ có quyền giải mã đọc dữ liệu, payload có thể được trả lại cho client đã được phân quyền.

Vì vậy, lớp mã hóa này không thay ACL. Nó cũng không mặc định che payload khỏi mọi người quản trị hạ tầng có thể điều khiển thành phần giải mã hoặc quyền khóa.

Cần viết rõ đối tượng muốn ngăn: người có bản sao ổ đĩa, bên truy cập storage không đúng quyền, một workload khác hay quản trị viên của broker. Mỗi đối tượng có khả năng khác nhau.

### 7.3. Mã hóa payload tại ứng dụng

Nếu yêu cầu là broker không được nhìn thấy phần nội dung, ứng dụng có thể mã hóa value trước khi gửi và chỉ các consumer được cấp khóa phù hợp mới giải mã.

Điều kiện quan trọng là quyền khóa và điểm giải mã thực sự nằm trong ranh giới mong muốn. Nếu broker và mọi consumer đều có cùng quyền lấy khóa giải mã, mã hóa payload chưa tạo sự tách biệt đã định.

Cần dùng thư viện và giao thức mật mã đã được thiết kế cho bảo mật nội dung, bao gồm kiểm tra toàn vẹn/xác thực ciphertext theo mô hình sử dụng. Không tự ghép các phép biến đổi hoặc coi encoding là mã hóa.

Mã hóa payload còn ảnh hưởng:

| Khía cạnh | Điều phải thiết kế |
|---|---|
| Routing | Key nào còn nhìn thấy và có ổn định không? |
| Schema validation | Thành phần nào có thể kiểm tra nội dung sau giải mã? |
| Phân tích/tra cứu | Trường nào còn truy vấn được ở từng tầng? |
| Nén và kích thước | Chi phí truyền/lưu và giới hạn thông điệp |
| Retry/DLQ | Giữ ciphertext, tham chiếu raw và quyền giải mã thế nào? |
| Replay | Khóa cũ còn dùng được cho dữ liệu lịch sử không? |

Không mã hóa toàn bộ khóa routing theo một cách tạo giá trị ngẫu nhiên mới mỗi lần gửi rồi vẫn mặc định cùng thực thể về cùng partition. Nếu giữ một routing ID ổn định, cần đánh giá thông tin mà ID đó tiết lộ và ràng buộc nó với dữ liệu theo hợp đồng.

### 7.4. Mã hóa không thay kiểm soát dữ liệu sau giải mã

Consumer hợp lệ có thể cần dữ liệu plaintext để biến đổi. Từ thời điểm đó, bộ nhớ, log, file tạm và đích ghi của consumer nằm trong phạm vi cần bảo vệ.

Không ghi toàn bộ payload đã giải mã vào log mỗi khi có lỗi. Các bảng clean cũng cần xác định trường nào thực sự được phép mang tiếp, thay vì sao chép raw chỉ vì consumer có quyền đọc raw.

## 8. Ngăn cách tenant và mức nhạy cảm

Một consumer được đọc toàn bộ topic rồi tự lọc `tenant_id = T1` vẫn có khả năng nhận dữ liệu của tenant khác nếu broker đã giao payload đó. Bộ lọc ứng dụng không phải ranh giới bảo mật đối với chính consumer đó.

Nếu cần cưỡng chế tách tenant, có thể cần tài nguyên tách biệt, dịch vụ truy cập có kiểm tra phía tin cậy hoặc cơ chế được nền tảng hỗ trợ có khả năng cưỡng chế tương ứng. Cần đánh giá chi phí vận hành, số tài nguyên và khả năng kiểm chứng.

Tương tự, tách dữ liệu raw với dữ liệu đã giảm trường nhạy cảm vào các topic có quyền riêng giúp mô tả ranh giới rõ hơn. Bước tạo clean phải được tin cậy và có kiểm tra schema; chỉ đặt tên `clean` không chứng minh dữ liệu đã được xử lý đúng.

Nếu dùng khóa mã hóa riêng theo tenant hoặc miền dữ liệu, ACL topic và quyền dùng khóa cần phối hợp. Quyền đọc ciphertext của một topic không nhất thiết được phép giải mã mọi miền, nhưng thiết kế phải tránh lộ plaintext qua metadata hoặc các nhánh phụ.
## 9. Quản lý vòng đời credential và khóa

### 9.1. Credential, trust và khóa dữ liệu có vai trò khác nhau

| Thành phần | Vai trò | Khi thay đổi cần xem |
|---|---|---|
| Credential workload | Chứng minh danh tính bên kết nối | Client nào đang dùng, phiên nào còn sống, cách thu hồi |
| Trust store/CA hoặc cấu hình bên phát token | Xác định nguồn danh tính được tin cậy | Endpoint/principal nào còn được chấp nhận |
| Policy quyền | Giới hạn thao tác sau xác thực | Tài nguyên, group, môi trường và quyền phát sinh |
| Khóa mã hóa dữ liệu | Bảo vệ nội dung được lưu hoặc payload | Dữ liệu nào cần khóa cũ để đọc/replay |

Thay credential không tự đổi quyền, đổi quyền không tự làm mất mọi phiên xác thực cũ, và đổi khóa dữ liệu không tự xóa ciphertext cũ. Mỗi thay đổi cần cơ chế triển khai và xác nhận riêng.

### 9.2. Luân chuyển credential có thể triển khai được

Một quy trình luân chuyển bình thường có thể gồm:

1. Cấp credential mới cho đúng workload và principal mong muốn.
2. Kiểm chứng nó xác thực thành đúng định danh, có đúng quyền cần và không có quyền ngoài nhu cầu.
3. Cập nhật các instance theo cơ chế nạp/reload được hỗ trợ, theo dõi lỗi và phiên sử dụng credential cũ.
4. Thu hồi credential cũ theo kế hoạch.
5. Xác nhận credential cũ không còn tạo phiên/tác động được phép theo chính sách.

Cần biết client nạp bí mật lúc khởi động hay có thể reload; kết nối lâu dài có cần tái xác thực không; kiểm tra thu hồi được thực hiện ở thời điểm nào. Một lần cập nhật secret trong kho quản lý chưa chứng minh mọi tiến trình đã dùng bản mới.

### 9.3. Thu hồi lúc 10:05 chưa chắc mọi phiên đã dừng lúc 10:05

Xét một tình huống học tập, toàn bộ thời điểm thuộc **2026-05-01 UTC**:

```text
10:00: phát hiện credential V1 có khả năng bị lộ
10:02: đã cấp V2 và bắt đầu cập nhật workload
10:05: thao tác thu hồi V1 được hệ thống cấp danh tính chấp nhận
```

Chỉ từ ba mốc này chưa thể kết luận tất cả kết nối dùng V1 đã bị chặn ngay lúc 10:05. Cần kiểm tra cách broker và client xử lý phiên đang sống, cache xác thực, thời điểm tái xác thực và cơ chế thu hồi của loại credential đó.

Trong ứng phó sự cố, có thể cần ngăn đường truy cập, đóng phiên hoặc thu hẹp quyền theo cơ chế hỗ trợ để đạt mục tiêu chặn tác động. Không chỉ dựa vào việc một màn hình quản trị đã hiển thị credential là “revoked”.

Trình tự ưu tiên có thể khác luân chuyển bình thường: nếu nguy cơ đang bị khai thác, cần cân đối việc chặn ngay với khả năng gián đoạn workload. Quyết định dựa trên phạm vi sự cố và quyền thực tế của credential, không coi thời gian rollout bình thường là lý do để giữ một đường truy cập đang bị lạm dụng.

### 9.4. Luân chuyển khóa phải giữ khả năng đọc lịch sử cần thiết

Giả sử payload mới chuyển từ key version K1 sang K2. Dữ liệu lịch sử còn mã hóa bằng K1 không tự được chuyển sang K2 chỉ vì cấu hình producer đổi.

Để replay dữ liệu cũ, consumer cần khả năng xác định key version và lấy quyền giải mã phù hợp. Nếu xóa K1 trước khi hoàn tất chính sách lưu/tái mã hóa, có thể mất khả năng đọc lịch sử, checkpoint hoặc bản sao lưu vẫn dùng K1.

Một kế hoạch khóa cần xác định:

- Dữ liệu mới dùng phiên bản nào và metadata nhận diện khóa ở đâu.
- Dữ liệu cũ được giữ với khóa cũ hay tái mã hóa theo một quá trình có kiểm chứng.
- Bản sao, backup và snapshot nào còn phụ thuộc khóa cũ.
- Ai được quản lý khóa, ai được dùng khóa và ai có quyền thay policy.
- Cách phục hồi nếu dịch vụ khóa không hoạt động hoặc quyền khóa bị thay sai.

Không lưu khóa plaintext cùng ciphertext chỉ để replay tiện hơn. Bản sao lưu khóa và khả năng phục hồi cần được bảo vệ trong một ranh giới phù hợp.

Nếu mục tiêu là làm dữ liệu không còn đọc được bằng cách hủy khóa, phải đánh giá mọi bản sao khóa, cache và plaintext đã phát sinh. Không tuyên bố toàn bộ dữ liệu đã biến mất chỉ vì một bản ghi khóa được xóa ở một nơi.

## 10. Bảo vệ các đường xử lý phụ

### 10.1. Retry và DLQ

Thông điệp lỗi thường được sao chép cùng payload, header và stack trace. Vì vậy, DLQ có thể chứa dữ liệu nhạy cảm hơn một topic clean và tồn tại lâu hơn thời gian người thiết kế ban đầu nghĩ tới.

Cần cấp quyền riêng cho dịch vụ ghi lỗi, người đọc để điều tra và job redrive. Quyền đọc DLQ không tự cần quyền ghi lại vào raw; quyền redrive cũng cần phạm vi nguồn/đích cùng danh tính thao tác có thể audit.

Nếu redrive hoặc replay dùng dữ liệu được mã hóa payload, quyền giải mã phải phù hợp. Không giải quyết lỗi quyền khóa bằng cách tạo thêm một bản plaintext vào topic ít được bảo vệ.

Khi xác thực hoặc phân quyền tới DLQ bị lỗi, consumer không được coi thông điệp gốc đã được lưu an toàn. Tiến độ nguồn và nhánh lỗi vẫn cần giao thức bảo vệ dữ liệu; lỗi bảo mật không phải lý do để bỏ qua bản ghi rồi báo thành công.

### 10.2. Log, metric và tracing

Audit cần biết principal, hành động, tài nguyên, kết quả, thời điểm và thông tin liên kết phù hợp. Nó thường không cần chứa toàn bộ payload hoặc giá trị credential.

Trace và lỗi kết nối có thể vô tình ghi connection string, token hoặc header. Cần kiểm tra cơ chế redaction và quyền đọc nơi lưu log. Xóa bí mật khỏi một dòng log mới không tự xóa bản sao trong lịch sử hoặc hệ thống thu thập khác.

Metric về quyền bị từ chối nên có cardinality được kiểm soát. Không dùng token, Event ID không giới hạn hoặc payload làm nhãn metric.

### 10.3. Checkpoint và state

State có thể chứa dữ liệu join từ nhiều nguồn, nên mức nhạy cảm không nhất thiết thấp hơn từng nguồn riêng lẻ. Quyền đọc checkpoint có thể tạo đường truy cập dữ liệu ngoài API broker.

Kho checkpoint cần định danh và policy phù hợp, mã hóa theo mô hình đã chọn, cùng chính sách lưu và phục hồi. Workload chỉ cần checkpoint của mình không mặc định cần đọc mọi prefix state của nền tảng.

Nếu người vận hành có quyền lấy snapshot để điều tra, cần xác định phạm vi và nơi xử lý bản sao. Không sao chép checkpoint chứa dữ liệu sản xuất vào môi trường thử nghiệm ít bảo vệ mà chỉ thay tên file.

### 10.4. Schema, catalog và dữ liệu tham chiếu

Một dịch vụ có thể đọc topic nhưng vẫn cần quyền vào nơi lấy schema hoặc khóa. Các quyền phụ này nên được mô tả rõ thay vì cấp quyền quản trị toàn bộ catalog để xử lý một lỗi lookup.

Thay schema hoặc dữ liệu tham chiếu cũng có thể tác động tính toàn vẹn pipeline. Cần kiểm soát bên được thay đổi và lưu dấu phiên bản được sử dụng khi biến đổi dữ liệu.

## 11. Quản lý policy và kiểm chứng

### 11.1. Policy phải có chủ sở hữu và lý do

Một bản ghi cấp quyền nên cho biết workload, môi trường, tài nguyên, thao tác, mục đích, thời hạn nếu có và bên chịu trách nhiệm. Quyền tạm cho điều tra hoặc công bố replay cần có cách kết thúc, không tự trở thành quyền vĩnh viễn sau sự cố.

Có thể quản lý policy như cấu hình có phiên bản để xem chênh lệch, review và phát hiện lệch so với trạng thái đang chạy. Việc kiểm tra cần dựa trên quyền hiệu lực thực tế, kể cả các role kế thừa hoặc policy ở tầng khác.

Quyền quản trị rộng có thể cho phép thay policy để tự cấp quyền đọc; vì vậy, tách role ở cùng hệ thống chưa chắc ngăn được mọi quản trị viên mạnh. Nếu mô hình đe dọa yêu cầu ranh giới đó, cần cơ chế khóa, kiểm soát quyền quản trị và audit tương ứng.

### 11.2. Kiểm chứng cả trường hợp cho phép và từ chối

Một workload đọc được topic cần thiết chỉ chứng minh đường thành công. Cần thử những hành vi ngoài nhu cầu với dữ liệu thử trong môi trường được thiết kế cho kiểm chứng.

Các kết quả mong đợi có thể gồm:

| Tình huống | Kết quả cần đối chiếu |
|---|---|
| Credential đúng, principal đúng, topic/group đúng | Workload thực hiện được công việc tối thiểu |
| Credential hết hạn hoặc không được tin cậy | Xác thực bị từ chối theo cơ chế áp dụng |
| Credential hợp lệ nhưng sai môi trường/quyền | Không truy cập được tài nguyên ngoài phạm vi |
| Producer thử đọc topic chỉ được ghi | Bị từ chối |
| Consumer thử dùng group không được cấp | Bị từ chối theo mô hình quyền của hệ thống |
| Workload thử tạo/xóa/thay cấu hình topic | Bị từ chối nếu không có quyền quản trị |
| Chứng thư endpoint không khớp | Client không bỏ qua bước kiểm tra để tiếp tục |
| Key version cũ cần cho replay hợp lệ | Đọc được theo quyền và chính sách lưu đã công bố |
| Workload không có quyền khóa | Không được giải mã dù lấy được ciphertext |
| Credential cũ sau thu hồi | Không còn truy cập/tác động ngoài phạm vi được chấp nhận |

Đây là tiêu chí kiểm chứng, không phải báo cáo các thử nghiệm đã thực hiện. Khi triển khai cần dùng công cụ đúng phiên bản và tránh thao tác quản trị phá hủy trên dữ liệu thật chỉ để thử quyền.

### 11.3. Quan sát theo từng lớp

Lỗi kết nối có thể do endpoint, trust, credential hoặc policy. Cần phân biệt lỗi xác minh server, lỗi xác thực client, lỗi thiếu quyền topic/group và lỗi quyền kho đích.

Một bảng điều khiển nên giúp xác định principal thực tế và tài nguyên bị từ chối, đồng thời không lộ bí mật. Nếu chỉ có thông báo chung “connection failed”, người vận hành dễ chữa nhầm bằng cách mở rộng quyền không cần thiết.

Ngoài quyền, cần quan sát quota/tốc độ và tải. Một producer có quyền hợp lệ vẫn có thể tạo lưu lượng quá mức do lỗi hoặc bị lạm dụng. Phân quyền không tự là cơ chế giới hạn tài nguyên.

## 12. Xử lý một sự cố quyền hoặc credential

Một runbook có thể đi qua các bước:

1. **Xác định phạm vi.** Principal nào, môi trường nào, topic/group/khóa nào và quyền hiệu lực thực tế ra sao?
2. **Ngăn tác động tiếp diễn.** Thu hồi hoặc thu hẹp quyền, chặn phiên/đường truy cập theo cơ chế hỗ trợ và mức khẩn cấp.
3. **Giữ bằng chứng.** Lưu audit, mốc thời gian, credential version và các thao tác nghi vấn mà không sao chép bí mật không cần thiết.
4. **Khôi phục workload hợp lệ.** Cấp danh tính/credential đúng, xác minh principal và quyền, triển khai theo năng lực phục hồi của pipeline.
5. **Đối soát dữ liệu.** Xem dữ liệu đã bị đọc/ghi/thay cấu hình trong phạm vi có thể xác định, kiểm tra nguồn gốc và kết quả phân tích bị ảnh hưởng.
6. **Kiểm chứng đóng sự cố.** Đường cũ không còn khả năng tạo tác động ngoài chính sách; workload hợp lệ hoạt động; policy và kiểm tra được cập nhật.

Nếu có khả năng dữ liệu giả đã được ghi, việc thay credential chỉ dừng một đường tiếp cận. Cần xử lý tính toàn vẹn của dữ liệu đã vào raw, state và các bảng phía sau bằng quy trình đối soát/sửa phù hợp.

Nếu một job dừng vì không còn quyền, không mặc định cấp lại quyền rộng nhất. Hãy xác định đó là thu hồi có chủ đích, cấu hình sai hay thay đổi định danh rồi sửa đúng phạm vi.
## 13. Bài tập tự thực hành

Dùng ma trận quyền ở mục 5. Các tình huống là độc lập; không tự thêm quyền hoặc giả định mọi broker có cùng cú pháp policy.

### Bài 1: Xác thực và phân quyền

`svc-lake-sink` xác thực thành công nhưng bị từ chối khi đọc `orders.raw`. Theo ma trận, đây có phải dấu hiệu xác thực hỏng không? Cần kiểm tra gì trước khi thay credential hoặc mở rộng quyền?

### Bài 2: Quyền producer

`svc-order-ingest` cần phát dữ liệu mới vào `orders.raw`. Một cấu hình cấp thêm quyền đọc raw, xóa topic và thay thời hạn lưu có phù hợp trách nhiệm đã nêu không? Hãy mô tả phạm vi tối thiểu mong muốn ở mức logic.

### Bài 3: mTLS và principal

Mọi client đều có chứng thư do cùng CA tin cậy cấp. Một người đề xuất cho tất cả chúng quyền đọc mọi topic vì đã vượt qua mTLS. Lập luận này bỏ qua hai bước nào?

### Bài 4: Điểm kết thúc TLS

Client dùng TLS tới proxy, nhưng proxy kết nối plaintext tới broker. Có thể kết luận dữ liệu được mã hóa trên toàn tuyến client–broker không? Cần vẽ thêm ranh giới nào trong bản đồ dữ liệu?

### Bài 5: Tenant trong cùng topic

Một consumer được phép đọc topic chứa T1 và T2, rồi tự bỏ các bản ghi T2. Nếu consumer đó bị kiểm soát bởi bên chỉ được xem T1, bộ lọc có tạo ranh giới bảo mật đủ không? Nêu hướng thiết kế cần xem xét.

### Bài 6: Khóa dữ liệu cũ

Payload lịch sử được mã hóa bằng K1; producer đã chuyển sang K2. Một kế hoạch xóa K1 ngay lập tức có ảnh hưởng gì tới replay và backup? Cần kiểm tra những phụ thuộc nào trước khi ngừng khả năng sử dụng K1?

### Bài 7: Đường phụ ít được chú ý

Topic raw được bảo vệ, nhưng DLQ có payload gốc và mọi người trong nhóm vận hành đều đọc được. Vì sao bảo vệ raw chưa đủ? Hãy nêu tối thiểu ba nơi khác cần xem cùng chính sách dữ liệu.

### Bài 8: Thu hồi credential

Theo tình huống V1, thao tác thu hồi được chấp nhận lúc 10:05. Vì sao chưa thể chỉ từ mốc đó khẳng định không còn request nào dùng quyền cũ? Những bằng chứng nào giúp xác nhận đã ngăn được tác động tiếp diễn?

### Bài 9: Phạm vi replay

`svc-replay` được đọc raw và chỉ ghi staging. Job có bộ lọc ngày và khoảng offset trong cấu hình. Hai điều nào được ma trận broker cưỡng chế, và điều nào trong bộ lọc chưa tự trở thành ACL topic? Job có nên tự ghi clean sau khi chạy xong không?

### Bài 10: Kiểm chứng đường bị từ chối

Chọn ba hành động ngoài nhu cầu trong ma trận và mô tả kết quả mong đợi. Hãy giải thích vì sao chỉ kiểm tra đường truy cập thành công chưa đủ để chứng minh quyền tối thiểu.

## 14. Tự đối chiếu

**Bài 1.** Theo ma trận, việc bị từ chối raw là kết quả phân quyền mong muốn. Cần xác nhận principal thực tế là `svc-lake-sink`, tài nguyên yêu cầu là raw và policy hiệu lực đúng phạm vi. Không chữa một lần từ chối đúng bằng cách cấp thêm quyền.

**Bài 2.** Không phù hợp. Quyền logic của ingest là ghi `orders.raw` và các quyền hỗ trợ tối thiểu thực sự cần cho client. Đọc payload, xóa và thay cấu hình topic là những quyền khác, không được suy ra từ nhiệm vụ producer.

**Bài 3.** Bỏ qua ánh xạ chứng thư sang định danh workload và kiểm tra quyền của định danh đó trên tài nguyên/thao tác. CA tin cậy chứng thực một quan hệ danh tính theo mô hình chứng thư, không tự cấp quyền chung cho mọi chủ thể.

**Bài 4.** Không. Phiên TLS đã nêu kết thúc ở proxy; đoạn proxy–broker là một ranh giới riêng cần đánh giá và bảo vệ theo chính sách. Cần xác định endpoint được kiểm tra, bên có thể thấy plaintext và cách bảo vệ từng đoạn.

**Bài 5.** Không, vì broker đã cho consumer cơ hội nhận dữ liệu T2. Có thể cần tài nguyên tách biệt hoặc cơ chế truy cập có cưỡng chế ở phía tin cậy, với quyền và kiểm chứng tương ứng. Tách tiến độ group hoặc thêm bộ lọc trong code không tự tách quyền payload.

**Bài 6.** Có thể mất khả năng đọc dữ liệu còn phụ thuộc K1. Cần kiểm tra log, replica, lưu trữ từ xa, checkpoint, backup, snapshot và các lần replay còn phải hỗ trợ; xác định có tái mã hóa hay vẫn giữ quyền dùng K1 theo chính sách. Chuyển producer sang K2 chỉ tác động dữ liệu mới theo cấu hình đó.

**Bài 7.** DLQ là một đường đọc payload gốc ngoài raw. Cần xem retry, log/tracing, checkpoint/state, bản sao lưu và kho raw/lakehouse đích. Mức nhạy cảm đi theo dữ liệu và dữ liệu suy ra, không chỉ theo tên topic ban đầu.

**Bài 8.** Có thể còn phiên đang sống, cache hoặc cơ chế kiểm tra lại chưa chạy; hành vi phụ thuộc loại credential và runtime. Cần audit phiên/thao tác, kiểm chứng credential cũ không tạo kết nối hoặc tác động ngoài chính sách và xác nhận các biện pháp chặn/đóng phiên có hiệu lực theo cơ chế sử dụng.

**Bài 9.** Ma trận giới hạn topic đọc và topic ghi cùng group được phép. Bộ lọc ngày/offset của job chưa tự thành giới hạn do ACL topic cưỡng chế. Job không tự có quyền ghi clean sau khi tính xong; bước công bố cần quyền và quy trình riêng phù hợp với hợp đồng.

**Bài 10.** Ví dụ ingest đọc raw, lake sink đọc raw và transform xóa raw đều cần bị từ chối. Đường thành công chỉ chứng minh quyền cần có tồn tại; nó không phát hiện quyền thừa. Kết quả cần được kiểm tra với principal và tài nguyên thực tế trong môi trường kiểm chứng phù hợp.

## 15. Đưa bảo vệ topic vào thiết kế nền tảng dữ liệu

Một thiết kế có thể xem xét theo chuỗi: workload được nhận diện đúng, được cấp đúng thao tác trên đúng tài nguyên, truyền dữ liệu qua endpoint đã kiểm tra, lưu dữ liệu trong phạm vi mã hóa phù hợp và giữ khả năng thu hồi/khôi phục có bằng chứng.

Các ranh giới tiếp tục tồn tại khi dữ liệu sang retry, DLQ, state và lakehouse. Quyền broker, quyền storage, quyền khóa và quyền công bố kết quả cần phối hợp, đồng thời vẫn phân biệt trách nhiệm của từng lớp.

Ma trận thực hành cho thấy một consumer clean không cần đọc raw, một người điều tra DLQ không tự có quyền redrive và một job replay có thể tính vào staging mà chưa có quyền ghi đường chuẩn. Khi các phạm vi này rõ và được kiểm chứng bằng cả đường cho phép lẫn đường từ chối, nền tảng có thể giảm quyền thừa mà vẫn duy trì luồng dữ liệu và khả năng phục hồi.