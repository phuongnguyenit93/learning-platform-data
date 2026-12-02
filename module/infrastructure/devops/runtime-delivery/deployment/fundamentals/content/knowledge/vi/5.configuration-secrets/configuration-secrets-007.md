# Thay đổi cấu hình cần khởi động lại hay có thể nạp động

Cấu hình quyết định cách ứng dụng hoạt động trong một môi trường cụ thể: kết nối tới cơ sở dữ liệu nào, gọi dịch vụ ngoài ở endpoint nào, dùng giới hạn timeout bao nhiêu, bật tính năng nào và ghi log ở mức nào. Khi cấu hình thay đổi, nhóm triển khai cần quyết định ứng dụng có thể tiếp nhận giá trị mới ngay trong lúc chạy hay phải khởi động lại tiến trình.

Không có một câu trả lời chung cho mọi loại cấu hình. Một số giá trị chỉ được đọc một lần lúc khởi động; một số có thể được nạp lại khi ứng dụng đang chạy; một số khác có thể được cập nhật ở lớp điều phối lưu lượng mà không cần thay đổi tiến trình. Quyết định đúng phụ thuộc vào cách ứng dụng đọc cấu hình, cách thành phần sử dụng giá trị đó và yêu cầu nhất quán của hệ thống.

Trong module **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, hiểu rõ ranh giới này giúp nhóm lập kế hoạch triển khai, chọn rolling restart hay hot reload, quản lý secret rotation, xác minh sau thay đổi và khôi phục an toàn khi cấu hình mới gây lỗi.

## 1. Cấu hình là đầu vào điều khiển hành vi ứng dụng

Cấu hình là tập giá trị được ứng dụng hoặc nền tảng sử dụng để điều chỉnh hành vi mà không nhất thiết phải sửa mã nguồn. Ví dụ:

- Địa chỉ và cổng của database, broker hoặc dịch vụ nội bộ.
- Endpoint của nhà cung cấp bên ngoài.
- Tên database, queue, bucket hoặc schema.
- Timeout, retry, connection pool và giới hạn lưu lượng.
- Mức log, sampling và thời gian lưu dữ liệu quan sát.
- Tính năng được bật hoặc tắt.
- Quy tắc định tuyến, giới hạn kích thước request hoặc chính sách cache.

Một cấu hình có thể được cung cấp qua file, biến môi trường, command-line argument, tham số của nền tảng, configuration service hoặc secret manager. Dù đến từ nguồn nào, ứng dụng vẫn phải có cơ chế đọc, xác thực và áp dụng giá trị đó.

Cấu hình thường được tách khỏi artifact để cùng một artifact có thể chạy ở nhiều môi trường. Image ứng dụng có thể giống nhau ở staging và production, trong khi endpoint database, credential, số replica và chính sách timeout khác nhau. Việc tách cấu hình giúp promotion artifact nhất quán, đồng thời đặt ra yêu cầu quản lý phiên bản và kiểm soát thay đổi cấu hình riêng.

## 2. Phân loại cấu hình theo cách ứng dụng sử dụng

Cách hữu ích nhất để quyết định có cần restart là phân loại giá trị theo thời điểm và cơ chế ứng dụng đọc nó.

### 2.1. Cấu hình chỉ đọc lúc khởi động

Một số giá trị được đọc khi tiến trình khởi tạo rồi chuyển thành đối tượng hoặc tài nguyên tồn tại suốt vòng đời tiến trình. Ví dụ:

- Cấu hình tạo connection pool tới database.
- Địa chỉ listener và cổng mà server bind khi khởi động.
- Provider hoặc module được nạp vào bộ nhớ.
- Kích thước một số cấu trúc dữ liệu được cấp phát ban đầu.
- Chứng thư hoặc khóa được nạp vào thư viện TLS tại thời điểm khởi tạo.
- Số worker được tạo cố định khi tiến trình bắt đầu.

Nếu ứng dụng không có cơ chế cập nhật các đối tượng này, thay đổi file hoặc biến môi trường bên ngoài không tự làm tiến trình thay đổi hành vi. Cần khởi động lại tiến trình hoặc thay thế instance để nó đọc giá trị mới.

### 2.2. Cấu hình có thể nạp lại khi đang chạy

Một số giá trị được thiết kế để đọc lại hoặc thay thế an toàn trong lúc ứng dụng hoạt động. Ví dụ:

- Mức log có thể thay đổi.
- Danh sách quy tắc định tuyến có thể được cập nhật.
- Feature flag có thể được phân phối từ hệ thống quản lý tính năng.
- Một số ngưỡng nghiệp vụ hoặc giới hạn có thể được cập nhật.
- Danh sách IP hoặc chính sách truy cập có thể được nạp lại.
- Bộ quy tắc lọc hoặc cấu hình xử lý có thể được thay mới.

Cơ chế này thường được gọi là **dynamic configuration**, **hot reload** hoặc **runtime configuration update**. Ứng dụng phải chủ động hỗ trợ nó: theo dõi thay đổi, lấy cấu hình mới, xác thực, tạo trạng thái mới và chuyển sang sử dụng giá trị mới.

Chỉ thay đổi file trên đĩa không đồng nghĩa ứng dụng đã nạp giá trị mới. Nếu chương trình chỉ đọc file một lần khi khởi động, file có thay đổi nhưng cấu hình trong bộ nhớ vẫn giữ giá trị cũ.

### 2.3. Cấu hình có thể áp dụng ở lớp nền tảng

Một số thay đổi được thực hiện bởi proxy, load balancer, service mesh, ingress controller hoặc nền tảng điều phối. Ví dụ:

- Thay đổi tỷ lệ lưu lượng tới các phiên bản.
- Cập nhật rule định tuyến ở ingress.
- Thay đổi số replica của workload.
- Điều chỉnh giới hạn tài nguyên của container.
- Thay đổi chính sách mạng ở lớp nền tảng.

Những thay đổi này có thể không yêu cầu restart ứng dụng, nhưng vẫn có thể khiến một số thành phần nền tảng phải reload hoặc thay thế cấu hình nội bộ. Cần xác định đúng thành phần chịu trách nhiệm áp dụng thay đổi.

### Bảng quyết định sơ bộ

| Loại cấu hình | Cách thường được sử dụng | Hành động thường cần |
|---|---|---|
| Cổng listener, số worker khởi tạo cố định | Đọc lúc khởi động | Restart hoặc thay instance |
| Database endpoint và tham số tạo pool | Dùng để tạo kết nối/pool | Restart hoặc cơ chế thay pool có kiểm soát |
| Log level | Có thể đọc từ trạng thái runtime | Hot reload nếu ứng dụng hỗ trợ |
| Feature flag | Lấy từ hệ thống flag hoặc cache | Dynamic update theo thiết kế |
| Rule định tuyến ở ingress | Do controller hoặc proxy quản lý | Reload/reconcile ở lớp nền tảng |
| Secret dùng tạo client hoặc TLS context | Được nạp vào đối tượng đang tồn tại | Reload client/context hoặc restart |
| Biến môi trường của process | Thường được đọc khi process khởi tạo | Thay process để nhận giá trị mới |

Bảng này là định hướng. Hành vi chính xác phụ thuộc implementation, runtime, thư viện và nền tảng đang sử dụng.

## 3. Vì sao có thay đổi cần restart?

Restart tạo ra một tiến trình mới và cho phép ứng dụng đọc lại toàn bộ cấu hình trong quá trình khởi tạo. Đây là cách đơn giản và dễ dự đoán khi cấu hình tác động tới tài nguyên hoặc trạng thái được tạo một lần.

Ví dụ, ứng dụng tạo connection pool với database endpoint và số lượng kết nối tối đa khi khởi động. Nếu endpoint thay đổi, các kết nối hiện tại vẫn hướng tới database cũ. Cập nhật file cấu hình không tự chuyển các connection đang mở sang endpoint mới. Ứng dụng cần đóng pool cũ và tạo pool mới, hoặc restart để khởi tạo lại toàn bộ.

Restart thường phù hợp khi:

- Giá trị chỉ được đọc lúc startup.
- Thay đổi tác động tới socket, listener, worker hoặc tài nguyên khởi tạo cố định.
- Thư viện không hỗ trợ cập nhật trạng thái an toàn.
- Cần thay đổi runtime option hoặc tham số khởi chạy.
- Không có cơ chế reload đã được kiểm thử.
- Muốn áp dụng một cấu hình nhất quán ngay từ đầu vòng đời instance mới.

Restart cũng có rủi ro: instance đang phục vụ có thể ngừng nhận request, request đang xử lý có thể bị gián đoạn, kết nối dài hạn bị đóng và các tác vụ nền có thể bị dừng giữa chừng. Vì vậy, trong production thường ưu tiên thay instance theo từng đợt, có readiness check và kiểm soát lưu lượng.

## 4. Hot reload hoạt động như thế nào?

Hot reload là quá trình ứng dụng tiếp nhận cấu hình mới trong khi tiến trình vẫn chạy. Để làm được điều này, ứng dụng cần một luồng cập nhật có kiểm soát.

Một quy trình thường gồm:

1. Nhận biết cấu hình đã thay đổi, qua file watcher, event, polling hoặc API.
2. Đọc toàn bộ phiên bản cấu hình mới.
3. Parse và kiểm tra kiểu dữ liệu, giá trị bắt buộc, giới hạn và quan hệ giữa các trường.
4. Tạo đối tượng hoặc tài nguyên mới dựa trên cấu hình mới.
5. Kiểm tra tài nguyên mới có thể sử dụng được không.
6. Chuyển ứng dụng sang cấu hình mới tại một điểm đồng bộ an toàn.
7. Giải phóng tài nguyên cũ sau khi các request đang sử dụng nó hoàn tất.
8. Ghi nhận phiên bản cấu hình và kết quả áp dụng.

Sơ đồ:

~~~mermaid
flowchart TD
    A["Nguồn cấu hình có phiên bản mới"] --> B["Ứng dụng phát hiện thay đổi"]
    B --> C["Đọc và parse cấu hình"]
    C --> D{"Cấu hình hợp lệ?"}
    D -->|Không| E["Từ chối cấu hình mới"]
    E --> F["Tiếp tục dùng cấu hình hiện tại và phát cảnh báo"]
    D -->|Có| G["Chuẩn bị tài nguyên mới"]
    G --> H{"Tài nguyên sẵn sàng?"}
    H -->|Không| E
    H -->|Có| I["Chuyển sang cấu hình mới"]
    I --> J["Theo dõi hành vi sau cập nhật"]
    J --> K{"Kết quả ổn định?"}
    K -->|Không| L["Khôi phục phiên bản cấu hình trước"]
    K -->|Có| M["Ghi nhận áp dụng thành công"]
~~~

Điểm quan trọng là ứng dụng nên áp dụng cấu hình theo cách nguyên tử ở mức trạng thái mà nó quản lý. Không nên để một request đọc nửa giá trị cũ và nửa giá trị mới nếu các trường có quan hệ phụ thuộc. Một cách thường dùng là tạo một đối tượng cấu hình bất biến mới, kiểm tra đầy đủ rồi thay tham chiếu hiện tại trong một thao tác đồng bộ.

### Ví dụ: thay đổi log level

Giả sử ứng dụng đang ghi log ở mức INFO và cần tăng lên DEBUG để điều tra sự cố. Nếu logging framework hỗ trợ cập nhật level runtime, ứng dụng có thể nạp giá trị mới và áp dụng mà không cần restart.

Tuy nhiên, sau khi điều tra xong cần trả log level về mức phù hợp. Nếu để DEBUG quá lâu, log có thể tăng mạnh, làm tăng chi phí lưu trữ hoặc vô tình ghi thêm dữ liệu không nên xuất hiện trong log. Dynamic update vẫn cần quyền truy cập, audit và thời hạn áp dụng rõ ràng.

## 5. Biến môi trường không tự thay đổi trong tiến trình đang chạy

Biến môi trường thường được dùng để truyền cấu hình vào process khi khởi chạy. Trên nhiều hệ điều hành và runtime, tiến trình nhận môi trường từ tiến trình cha tại thời điểm tạo. Nếu người vận hành thay biến môi trường trong cấu hình triển khai, process đang chạy không tự nhận giá trị mới.

Ví dụ, một workload được cấu hình:

~~~yaml
env:
  - name: PAYMENT_API_URL
    value: "https://sandbox.payment.example"
  - name: LOG_LEVEL
    value: "INFO"
~~~

Khi cập nhật LOG_LEVEL thành DEBUG trong định nghĩa workload, controller có thể tạo Pod mới hoặc thay container để process mới nhận giá trị. Container đang chạy không tự đổi môi trường của nó.

Nếu ứng dụng cần thay đổi động, nó phải đọc từ một nguồn hỗ trợ cập nhật runtime, ví dụ configuration service, file được mount và có cơ chế reread, hoặc một API quản lý cấu hình. Không nên giả định việc thay biến môi trường ở cấu hình triển khai sẽ tự sửa môi trường của process hiện hữu.

## 6. File cấu hình và cơ chế theo dõi thay đổi

File cấu hình có thể được đọc một lần lúc startup hoặc được đọc lại khi có thay đổi. Nếu dùng hot reload, cần xử lý một số tình huống:

- File có thể được ghi dở dang trong lúc ứng dụng đọc.
- Một lần cập nhật có thể thay nhiều file có quan hệ với nhau.
- File watcher có thể phát nhiều event cho cùng một lần thay đổi.
- Sự kiện có thể bị bỏ lỡ hoặc bị gộp khi hệ thống tải cao.
- Đường dẫn có thể được thay bằng thao tác rename hoặc symlink switch.
- Cấu hình mới có thể hợp lệ về cú pháp nhưng không kết nối được tới dịch vụ đích.

Một cách an toàn là ghi cấu hình vào file tạm, xác minh nội dung, sau đó thay file đích bằng thao tác atomic rename trên cùng filesystem nếu nền tảng hỗ trợ. Ứng dụng chỉ đọc file hoàn chỉnh. Với nhiều file liên quan, có thể đóng gói chúng thành một thư mục hoặc phiên bản cấu hình bất biến rồi chuyển một tham chiếu tới phiên bản mới.

File watcher nên được xem là tín hiệu báo có thay đổi, không phải nguồn đảm bảo duy nhất. Ứng dụng có thể đọc lại cấu hình định kỳ hoặc so sánh version/hash để phát hiện thay đổi bị bỏ lỡ.

## 7. Cấu hình trong Kubernetes: ConfigMap, Secret và rollout

Trong Kubernetes, ConfigMap thường lưu cấu hình không nhạy cảm; Secret lưu dữ liệu nhạy cảm. Pod có thể nhận chúng theo nhiều cách:

- Đưa giá trị vào environment variables.
- Mount thành file trong container.
- Ứng dụng gọi một dịch vụ cấu hình riêng để lấy giá trị.

Các cách này có hành vi cập nhật khác nhau.

### Environment variables

Nếu ConfigMap hoặc Secret được dùng để tạo environment variables cho container, thay đổi đối tượng nguồn không cập nhật environment của container đang chạy. Cần tạo Pod mới để process nhận giá trị mới. Thông thường nhóm sẽ thay đổi Pod template hoặc dùng một cơ chế checksum/version để kích hoạt rollout.

### Mounted volume

ConfigMap và Secret được mount như volume có thể được cập nhật vào filesystem của Pod sau một khoảng trễ do cơ chế đồng bộ của kubelet. Ứng dụng chỉ tiếp nhận giá trị mới nếu nó đọc lại file hoặc có watcher phù hợp. Nếu ứng dụng chỉ đọc một lần lúc khởi động, Pod vẫn cần restart.

Volume mount dùng **subPath** không nhận cập nhật tự động từ ConfigMap hoặc Secret theo cách thông thường. Khi sử dụng subPath, cần chủ động thay Pod hoặc chọn cơ chế phân phối khác nếu muốn nhận thay đổi.

### Thay đổi Pod template

Nếu cấu hình được gắn với phiên bản Pod template, thay đổi template có thể kích hoạt Deployment rollout. Một cách phổ biến là đưa checksum của file cấu hình vào annotation của Pod template. Khi nội dung cấu hình đổi, checksum đổi và Kubernetes tạo ReplicaSet mới.

Ví dụ minh họa:

~~~yaml
spec:
  template:
    metadata:
      annotations:
        config-revision: "sha256:example-revision"
~~~

Giá trị revision ở trên chỉ là minh họa. Cơ chế này giúp thay đổi cấu hình trở thành thay đổi có thể theo dõi trong lịch sử rollout. Cần xác minh cách công cụ triển khai tính checksum và cập nhật annotation.

Không nên mặc định mọi thay đổi ConfigMap hoặc Secret đều tự động khởi động lại Pod. Cần xác định cách ứng dụng nhận cấu hình và cách controller được kích hoạt.

## 8. Secret rotation và tài nguyên đang sử dụng secret

Secret thường được dùng để tạo kết nối hoặc client, ví dụ database pool, HTTP client, TLS context hoặc token cache. Khi secret thay đổi, giá trị mới có thể đã xuất hiện trong secret store nhưng ứng dụng vẫn tiếp tục sử dụng tài nguyên được tạo bằng secret cũ.

Ví dụ, một database password được xoay vòng. Nếu ứng dụng chỉ đọc password lúc khởi động và tạo connection pool, việc cập nhật Secret không làm các connection hiện tại đổi thông tin xác thực. Cần có quy trình tạo pool mới bằng credential mới, chuyển traffic sang pool mới, rồi đóng pool cũ sau khi request đang chạy hoàn tất.

Một quy trình rotation có thể gồm:

1. Tạo credential mới trong hệ thống đích, đồng thời duy trì credential cũ trong khoảng chuyển tiếp nếu chính sách cho phép.
2. Cập nhật secret store hoặc nguồn cấu hình.
3. Làm cho ứng dụng nhận credential mới bằng hot reload hoặc rollout.
4. Kiểm tra kết nối mới và xác nhận thao tác nghiệp vụ.
5. Theo dõi lỗi xác thực và số kết nối đang dùng credential cũ.
6. Thu hồi credential cũ sau khi các consumer đã chuyển đổi.
7. Ghi nhận thời điểm, người thực hiện và kết quả rotation.

Không nên thu hồi credential cũ trước khi biết các instance, job nền và worker đã chuyển sang credential mới. Ngược lại, cũng không nên duy trì credential cũ vô thời hạn. Thời gian chồng lấn cần được giới hạn và quản lý theo chính sách bảo mật.

## 9. Tính nhất quán khi nhiều instance cùng nhận cấu hình

Trong một hệ thống có nhiều replica, cập nhật cấu hình không nhất thiết xảy ra cùng một thời điểm. Trong vài giây hoặc vài phút, một số instance có thể dùng cấu hình cũ trong khi instance khác đã dùng cấu hình mới.

Điều này có thể chấp nhận với một số giá trị như log level, nhưng nguy hiểm với các giá trị phải thống nhất, ví dụ:

- Phiên bản schema hoặc giao thức mà các thành phần cùng sử dụng.
- Quy tắc tính giá hoặc hạn mức giao dịch.
- Khóa mã hóa hoặc credential đã thay đổi.
- Cấu hình định tuyến ảnh hưởng tới thứ tự xử lý.
- Một cặp giá trị có quan hệ chặt chẽ và phải được cập nhật cùng nhau.

Trước khi triển khai dynamic config, cần xác định mức nhất quán mong muốn:

- **Eventual consistency:** các instance có thể cập nhật lệch thời điểm nhưng cuối cùng sẽ hội tụ. Phù hợp với cấu hình không yêu cầu đồng bộ tức thời.
- **Coordinated rollout:** cập nhật theo đợt, theo dõi phiên bản trên từng instance và chỉ chuyển bước tiếp theo khi đạt điều kiện.
- **Atomic switch:** một phiên bản cấu hình mới được công bố và các instance chuyển sang dùng nó tại một điểm đồng bộ được kiểm soát.
- **Version compatibility:** ứng dụng hỗ trợ đồng thời phiên bản cấu hình cũ và mới trong khoảng chuyển tiếp.

Mỗi instance nên ghi nhận configuration revision đang sử dụng. Thông tin này giúp quan sát trạng thái rollout và phát hiện instance bị kẹt ở phiên bản cũ.

## 10. Khi nào chọn hot reload, restart hoặc rolling restart?

Quyết định nên dựa trên khả năng của ứng dụng, mức độ ảnh hưởng và yêu cầu vận hành.

| Tiêu chí | Hot reload | Restart instance | Rolling restart |
|---|---|---|---|
| Tiến trình | Giữ nguyên | Tạo lại | Thay lần lượt nhiều instance |
| Thời gian áp dụng | Có thể nhanh | Sau khi process mới khởi động | Tăng dần theo từng đợt |
| Gián đoạn request | Thường thấp nếu thiết kế tốt | Có thể có nếu chỉ một instance | Có thể duy trì nếu đủ capacity |
| Tính nhất quán | Có thể lệch giữa instance | Instance mới nhận cấu hình mới | Lệch có kiểm soát trong rollout |
| Độ phức tạp | Cao hơn ở logic reload | Thường đơn giản | Cần orchestration và readiness |
| Phù hợp | Giá trị runtime có thể thay an toàn | Cấu hình startup hoặc tài nguyên cố định | Production nhiều replica cần giảm gián đoạn |

### Chọn hot reload khi

- Ứng dụng đã hỗ trợ reload và có kiểm thử.
- Cấu hình không yêu cầu tái tạo process hoặc tài nguyên không thể thay thế tại runtime.
- Có thể xác thực cấu hình mới trước khi áp dụng.
- Có cách theo dõi phiên bản và rollback cấu hình.
- Chấp nhận được mức lệch thời gian cập nhật giữa các instance.

### Chọn restart khi

- Giá trị chỉ được đọc lúc startup.
- Cần tạo lại listener, pool hoặc tài nguyên gắn với vòng đời process.
- Cơ chế reload chưa tồn tại hoặc chưa đủ tin cậy.
- Thay đổi liên quan tới runtime option hoặc cấu trúc khởi tạo.

### Chọn rolling restart khi

- Ứng dụng có nhiều replica.
- Cần áp dụng cấu hình mới mà vẫn duy trì khả năng phục vụ.
- Mỗi instance mới có thể được kiểm tra trước khi thay instance tiếp theo.
- Hệ thống có đủ capacity để chịu tải trong thời gian rollout.

Rolling restart không tự bảo đảm không gián đoạn. Nếu tất cả instance cùng phụ thuộc vào một database vừa đổi password, hoặc các phiên bản không tương thích với cùng schema, rollout có thể làm lỗi toàn bộ luồng. Cần đánh giá quan hệ phụ thuộc trước khi thay instance.

## 11. Ví dụ: đổi database endpoint trong production

Giả sử dịch vụ đơn hàng đang kết nối tới database cluster A và cần chuyển sang cluster B. Cấu hình endpoint được cung cấp qua file hoặc biến môi trường. Ứng dụng tạo connection pool khi khởi động và không hỗ trợ thay pool động.

Một quy trình có kiểm soát có thể là:

1. Chuẩn bị cluster B, đồng bộ dữ liệu và xác minh schema.
2. Kiểm tra quyền truy cập, network, TLS và khả năng đọc/ghi từ môi trường ứng dụng.
3. Triển khai cấu hình mới cho một nhóm instance canary.
4. Tạo instance mới với endpoint B; giữ instance cũ kết nối A trong giai đoạn chuyển tiếp.
5. Kiểm tra readiness, truy vấn đại diện và các thao tác ghi có kiểm soát.
6. Chuyển một phần lưu lượng sang instance mới và theo dõi lỗi, độ trễ, replication lag hoặc sai lệch dữ liệu.
7. Tăng dần số instance dùng B khi các chỉ số đạt ngưỡng.
8. Chỉ ngừng cluster A khi đã xác nhận không còn consumer sử dụng nó và kế hoạch khôi phục đã được chấp thuận.

Trong ví dụ này, đổi một giá trị cấu hình không chỉ là thay URL. Nhóm cần quản lý cả dữ liệu, kết nối đang mở, quyền truy cập, lưu lượng và khả năng quay lại. Nếu cả hai cluster cùng nhận ghi trong thời gian chuyển tiếp, phải có thiết kế đồng bộ và quy tắc xác định nguồn dữ liệu chuẩn; không nên tự ý bật dual-write nếu chưa kiểm soát tính nhất quán.

## 12. Kiểm tra và xác thực cấu hình trước khi áp dụng

Cấu hình sai có thể làm ứng dụng khởi động thất bại hoặc hoạt động sai mà không báo lỗi ngay. Vì vậy, trước khi áp dụng cấu hình mới, nên kiểm tra:

- Cú pháp file và định dạng dữ liệu.
- Kiểu dữ liệu và giá trị bắt buộc.
- Miền giá trị hợp lệ, ví dụ timeout dương và giới hạn không vượt ngưỡng.
- Quan hệ giữa các trường, ví dụ min pool không lớn hơn max pool.
- Endpoint, hostname, cổng và giao thức.
- Khả năng xác thực credential và quyền truy cập.
- Tính tương thích giữa cấu hình mới và phiên bản ứng dụng.
- Quyền file, quyền đọc secret và thời hạn certificate.

Kiểm tra cú pháp không đủ để xác nhận cấu hình hoạt động. Ví dụ, URL có thể đúng định dạng nhưng hostname không phân giải được; credential có thể tồn tại nhưng đã bị thu hồi; certificate có thể hợp lệ về cú pháp nhưng không được tin cậy từ môi trường đích.

Nên có chế độ **validate-only** hoặc bước kiểm tra cấu hình trước khi công bố. Với thay đổi có rủi ro cao, có thể tạo một instance canary hoặc môi trường kiểm thử dùng cấu hình mới để xác nhận khả năng kết nối trước khi áp dụng rộng.

## 13. Theo dõi kết quả và rollback cấu hình

Mỗi lần thay đổi cấu hình nên có revision, thời điểm áp dụng, phạm vi instance và kết quả xác minh. Khi cấu hình mới gây lỗi, nhóm cần biết instance nào đã nhận revision đó và có thể quay về revision trước hay không.

Các tín hiệu cần theo dõi tùy loại cấu hình:

- Tỷ lệ lỗi request và lỗi nghiệp vụ.
- Độ trễ tổng thể và độ trễ của từng phụ thuộc.
- Số kết nối database, lỗi xác thực và connection pool exhaustion.
- Tỷ lệ retry, timeout và circuit breaker mở.
- Tỷ lệ request đi tới endpoint hoặc phiên bản mới.
- Trạng thái readiness và số instance dùng từng config revision.
- Các thay đổi feature flag và phạm vi người dùng được bật.

Một quy trình rollback cấu hình có thể là:

1. Dừng mở rộng rollout hoặc ngừng phân phối revision mới.
2. Xác định thành phần và instance đang chịu ảnh hưởng.
3. Khôi phục revision cấu hình trước đó nếu nó còn tương thích.
4. Nếu cần, restart hoặc reload lại các instance để áp dụng giá trị cũ.
5. Xác minh kết nối, readiness và luồng nghiệp vụ.
6. Theo dõi để bảo đảm lỗi giảm và các instance hội tụ về revision mong muốn.
7. Ghi lại nguyên nhân và điều kiện ngăn tái diễn.

Không phải cấu hình cũ luôn an toàn để khôi phục. Nếu credential cũ đã bị thu hồi hoặc endpoint cũ đã ngừng hoạt động, rollback về giá trị đó sẽ làm lỗi nặng hơn. Kế hoạch rollback cần xét cả trạng thái của hệ thống phụ thuộc.

## 14. Kiểm soát thay đổi cấu hình như một lần phát hành

Cấu hình có thể thay đổi hành vi production dù artifact và mã nguồn không thay đổi. Vì vậy, thay đổi cấu hình quan trọng cần được quản lý như một lần phát hành riêng.

Một quy trình phù hợp thường có:

- **Versioning:** lưu cấu hình dưới dạng revision có thể truy vết.
- **Review:** có người kiểm tra các giá trị và tác động dự kiến.
- **Access control:** giới hạn ai có quyền đọc, sửa và công bố cấu hình.
- **Audit log:** ghi nhận ai thay đổi, thay đổi gì, lúc nào và qua kênh nào.
- **Validation:** kiểm tra cú pháp, giá trị, quan hệ và kết nối cần thiết.
- **Staged rollout:** áp dụng cho canary hoặc một nhóm instance trước.
- **Monitoring:** theo dõi chỉ số sau khi áp dụng.
- **Rollback:** giữ revision trước và xác định cách áp dụng lại.

Không nên đưa secret nguyên văn vào log audit hoặc hệ thống quản lý phiên bản không được bảo vệ. Có thể ghi nhận tên secret, phiên bản secret hoặc fingerprint phù hợp mà không tiết lộ giá trị.

### Phân biệt cấu hình và feature flag

Feature flag là một dạng điều khiển hành vi runtime, nhưng không phải mọi cấu hình đều nên được quản lý như flag. Flag thường điều khiển việc bật/tắt một tính năng hoặc phạm vi người dùng. Cấu hình hạ tầng như database endpoint, credential, pool size hoặc TLS trust thường có vòng đời, rủi ro và yêu cầu kiểm tra khác.

Flag có thể được bật cho một nhóm người dùng mà không restart ứng dụng nếu client hỗ trợ cập nhật động. Cấu hình connection pool có thể cần thay tài nguyên hoặc restart. Nhóm cần biết rõ loại giá trị nào đang thay đổi và cơ chế áp dụng tương ứng.

## 15. Checklist ra quyết định

Trước khi thay đổi một cấu hình, nhóm triển khai nên trả lời:

- Ứng dụng đọc giá trị này lúc startup hay trong lúc chạy?
- Nếu thay đổi nguồn cấu hình, process hiện tại có nhận được giá trị mới không?
- Ứng dụng có hỗ trợ hot reload và xác thực trước khi áp dụng không?
- Giá trị mới có yêu cầu tạo lại pool, client, listener hoặc TLS context không?
- Nhiều instance có thể tạm thời dùng hai revision khác nhau không?
- Sự khác biệt đó có ảnh hưởng tới schema, giao thức hoặc tính đúng đắn nghiệp vụ không?
- Nếu dùng Kubernetes, cấu hình được truyền qua environment, volume hay subPath?
- Có cần rollout Pod để process nhận cấu hình mới không?
- Có thể thử trên canary và xác minh bằng health check hoặc thao tác nghiệp vụ không?
- Cấu hình trước còn dùng được nếu cần rollback không?
- Secret rotation có kế hoạch chuyển đổi và thu hồi credential cũ không?
- Ai có quyền công bố thay đổi và hệ thống ghi nhận audit ở đâu?

Một thay đổi chỉ nên được coi là hoàn tất khi nhóm xác minh ứng dụng thực sự đang sử dụng revision mới, các chỉ số vận hành nằm trong ngưỡng và phạm vi instance đã đạt trạng thái mong muốn.

## 16. Những nhầm lẫn thường gặp

**“Sửa file cấu hình là ứng dụng tự thay đổi.”** File chỉ là nguồn dữ liệu. Ứng dụng phải đọc lại và áp dụng giá trị mới; nếu chỉ đọc lúc startup thì cần restart.

**“Biến môi trường của container có thể đổi ngay khi cập nhật Deployment.”** Process hiện hữu thường giữ môi trường nhận lúc khởi chạy. Cần tạo process hoặc Pod mới để nhận giá trị mới.

**“Hot reload luôn an toàn hơn restart.”** Reload có thể tạo trạng thái nửa cũ nửa mới, thay tài nguyên không đúng thứ tự hoặc áp dụng cấu hình chưa hợp lệ. Nó cần được thiết kế và kiểm thử.

**“Restart tất cả instance cùng lúc là cách nhanh nhất.”** Cách này có thể làm mất capacity và gây gián đoạn. Với nhiều replica, rolling restart có kiểm soát thường phù hợp hơn.

**“ConfigMap hoặc Secret thay đổi thì Pod tự restart.”** Kubernetes có thể cập nhật file được mount theo cơ chế của volume, nhưng không tự động bảo đảm ứng dụng đọc lại; environment variables không đổi trong process hiện hữu. Cần cơ chế rollout hoặc reload tương ứng.

**“Rollback cấu hình chỉ cần khôi phục file cũ.”** Ứng dụng có thể cần reload hoặc restart, và hệ thống phụ thuộc có thể đã thay đổi. Phải xác minh toàn bộ trạng thái sau khi khôi phục.

## 17. Kết nối thay đổi cấu hình với vòng đời triển khai

Quyết định hot reload hay restart là một phần của kế hoạch triển khai. Nó ảnh hưởng tới thứ tự rollout, readiness, điều phối lưu lượng, khả năng tương thích giữa các phiên bản và cách khôi phục.

Với cấu hình runtime đơn giản, hot reload có thể giúp thay đổi nhanh mà không thay artifact. Với cấu hình tạo tài nguyên hoặc chỉ đọc lúc khởi động, restart có kiểm soát giúp tiến trình mới nhận đầy đủ giá trị. Với production nhiều replica, rolling restart hoặc staged rollout giúp giới hạn tác động và cho phép kiểm tra từng đợt.

Dù dùng cơ chế nào, nhóm cần quản lý cấu hình như một đầu vào có phiên bản: xác thực trước khi áp dụng, ghi nhận revision, theo dõi instance đã cập nhật, kiểm tra hành vi sau thay đổi và giữ phương án rollback phù hợp. Điều đó giúp thay đổi cấu hình và bí mật trở thành một phần có thể kiểm soát của quy trình CI/CD và vận hành sau phát hành.

