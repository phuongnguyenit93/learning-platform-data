# Quan hệ phụ thuộc giữa ứng dụng, dữ liệu và dịch vụ ngoài

Một ứng dụng khi chạy trong môi trường production hiếm khi hoạt động độc lập. Nó cần dữ liệu được lưu trữ đúng cấu trúc, cần các dịch vụ nội bộ để xác thực hoặc xử lý nghiệp vụ, và có thể cần kết nối tới nhà cung cấp bên ngoài như cổng thanh toán, dịch vụ gửi email, hệ thống vận chuyển hay nền tảng định danh. Những thành phần này tạo thành một mạng lưới phụ thuộc. Một lần triển khai chỉ thành công khi các mối quan hệ đó được chuẩn bị và vận hành phù hợp.

Trong module **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, việc hiểu quan hệ phụ thuộc giúp nhóm xác định điều kiện của môi trường đích, chọn thứ tự triển khai, kiểm soát thay đổi dữ liệu, điều phối lưu lượng và xác minh sau phát hành. Một container khởi động thành công chưa có nghĩa toàn bộ ứng dụng đã sẵn sàng: cơ sở dữ liệu có thể chưa có schema phù hợp, dịch vụ xác thực có thể không truy cập được hoặc nhà cung cấp thanh toán có thể đang từ chối yêu cầu.

Bài học này tập trung vào ba nhóm thành phần thường gặp:

- **Ứng dụng:** các tiến trình, dịch vụ và thành phần thực thi logic nghiệp vụ.
- **Dữ liệu:** cơ sở dữ liệu, kho đối tượng, bộ nhớ đệm, hàng đợi và các cấu trúc dữ liệu mà ứng dụng đọc hoặc ghi.
- **Dịch vụ ngoài:** hệ thống nằm ngoài ranh giới triển khai của ứng dụng, có thể do nhóm khác hoặc nhà cung cấp khác vận hành.

Các nhóm này liên kết với nhau qua giao diện, hợp đồng dữ liệu, mạng, thông tin xác thực và yêu cầu về khả năng sẵn sàng.

## 1. Phụ thuộc là gì?

Một thành phần A phụ thuộc vào thành phần B khi A cần một khả năng, dữ liệu hoặc cam kết do B cung cấp để hoàn thành một công việc. Ví dụ:

- Dịch vụ đơn hàng cần cơ sở dữ liệu đơn hàng để lưu trạng thái giao dịch.
- Dịch vụ thanh toán cần API của nhà cung cấp thanh toán để tạo yêu cầu thu tiền.
- Ứng dụng web cần dịch vụ định danh để xác thực người dùng.
- Một worker cần hàng đợi để nhận công việc bất đồng bộ.
- Dịch vụ báo cáo cần dữ liệu được đồng bộ từ các hệ thống nghiệp vụ.

Có thể biểu diễn phụ thuộc bằng một đồ thị có hướng. Mũi tên từ A tới B có nghĩa A gọi, đọc, ghi hoặc cần B cung cấp một điều kiện nào đó. Đồ thị này giúp nhóm nhìn thấy đường đi của một yêu cầu và các thành phần có thể làm gián đoạn đường đi đó.

Ví dụ đơn giản:

~~~mermaid
flowchart TD
    U["Người dùng"] --> W["Ứng dụng web"]
    W --> O["Dịch vụ đơn hàng"]
    O --> D[("Cơ sở dữ liệu đơn hàng")]
    O --> P["Cổng thanh toán bên ngoài"]
    O --> I["Dịch vụ tồn kho"]
    I --> S[("Cơ sở dữ liệu kho")]
    O --> Q[["Hàng đợi sự kiện"]]
    Q --> N["Dịch vụ thông báo"]
    N --> E["Nhà cung cấp email"]
~~~

Đồ thị trên thể hiện nhiều loại quan hệ. Ứng dụng web gọi dịch vụ đơn hàng theo yêu cầu; dịch vụ đơn hàng lưu dữ liệu, gọi thanh toán và tồn kho; sau khi xử lý, nó có thể phát sự kiện để dịch vụ thông báo gửi email. Nếu nhà cung cấp email gặp sự cố, việc gửi thông báo có thể bị chậm mà không nhất thiết phải làm hỏng thao tác đặt hàng. Nếu cơ sở dữ liệu đơn hàng không truy cập được, chức năng tạo đơn hàng có thể không hoạt động.

Không phải mọi phụ thuộc đều có mức độ quan trọng giống nhau. Một phụ thuộc có thể là:

- **Bắt buộc (critical):** thiếu nó thì một luồng nghiệp vụ chính không thể hoàn thành.
- **Tùy chọn (optional):** thiếu nó thì một số chức năng phụ bị hạn chế, nhưng luồng chính vẫn hoạt động.
- **Có thể trì hoãn (deferred):** công việc có thể được ghi nhận trước và xử lý sau qua hàng đợi hoặc cơ chế đồng bộ.
- **Gián tiếp (transitive):** ứng dụng phụ thuộc vào một dịch vụ, còn dịch vụ đó lại phụ thuộc vào thành phần khác.

Phân loại này quan trọng khi xác định điều kiện sẵn sàng và cách ứng dụng phản ứng khi một thành phần gặp sự cố.

## 2. Ba nhóm phụ thuộc chính

### 2.1. Phụ thuộc giữa các thành phần ứng dụng

Trong kiến trúc nhiều dịch vụ, một ứng dụng thường gọi các dịch vụ nội bộ qua HTTP/gRPC hoặc trao đổi thông điệp qua broker. Các dịch vụ có thể được triển khai độc lập, nhưng vẫn cần thống nhất về giao diện và cách xử lý lỗi.

Ví dụ, dịch vụ đơn hàng có thể gọi dịch vụ tồn kho để giữ hàng. Nếu lời gọi là đồng bộ, thời gian phản hồi và khả năng sẵn sàng của dịch vụ tồn kho ảnh hưởng trực tiếp tới thời gian xử lý đơn hàng. Nếu yêu cầu được gửi qua hàng đợi, hai dịch vụ có thể tạm thời hoạt động độc lập hơn, nhưng phải xử lý độ trễ, thông điệp lặp và trạng thái xử lý chưa hoàn tất.

Khi triển khai một phiên bản mới của dịch vụ, nhóm cần biết:

- Những dịch vụ nào gọi nó và những dịch vụ nào nó gọi.
- Giao thức, endpoint, cổng mạng và cơ chế xác thực đang sử dụng.
- Phiên bản API hoặc schema thông điệp mà hai bên cùng hỗ trợ.
- Giới hạn timeout, số lần retry và mức tải dự kiến.
- Cách xử lý khi dịch vụ phụ thuộc chậm, lỗi hoặc không thể kết nối.

Một dịch vụ có thể khởi động trước khi tất cả dịch vụ khác sẵn sàng, miễn là nó có thể chờ, thử kết nối lại hoặc từ chối tạm thời những yêu cầu chưa thể xử lý. Tuy nhiên, trước khi nhận lưu lượng nghiệp vụ, các phụ thuộc bắt buộc của luồng đó phải đáp ứng điều kiện cần thiết.

### 2.2. Phụ thuộc vào dữ liệu

Dữ liệu là một phần của hợp đồng vận hành. Ứng dụng không chỉ cần máy chủ cơ sở dữ liệu hoạt động; nó còn cần database, schema, bảng, chỉ mục, quyền truy cập và dữ liệu tham chiếu ở trạng thái phù hợp.

Các phụ thuộc dữ liệu thường gồm:

- **Cơ sở dữ liệu quan hệ:** schema, bảng, khóa, constraint, index và tài khoản truy cập.
- **Cơ sở dữ liệu NoSQL:** collection, partition key, index và quy tắc phân vùng.
- **Kho đối tượng:** bucket/container, đường dẫn, quyền đọc ghi và chính sách lưu trữ.
- **Cache:** địa chỉ kết nối, chính sách TTL và cách xử lý cache miss.
- **Hàng đợi hoặc stream:** topic, queue, partition, consumer group và quyền publish/consume.
- **Dữ liệu tham chiếu:** danh mục, mã trạng thái, cấu hình nghiệp vụ hoặc dữ liệu khởi tạo.

Một ứng dụng có thể kết nối được tới database nhưng vẫn lỗi nếu schema chưa được nâng cấp hoặc tài khoản runtime thiếu quyền trên bảng mới. Vì vậy, kiểm tra kết nối TCP hay lệnh ping database chỉ xác nhận một phần rất nhỏ của điều kiện sẵn sàng.

Cần phân biệt **dữ liệu và schema**. Schema mô tả cấu trúc và quy tắc lưu trữ; dữ liệu là nội dung thực tế được ghi theo cấu trúc đó. Một thay đổi schema có thể ảnh hưởng tới phiên bản ứng dụng đang chạy, báo cáo, job nền và các dịch vụ khác cùng truy cập database.

### 2.3. Phụ thuộc vào dịch vụ ngoài

Dịch vụ ngoài là hệ thống mà nhóm triển khai không trực tiếp kiểm soát toàn bộ vòng đời vận hành. Ví dụ gồm:

- Cổng thanh toán và ngân hàng.
- Nhà cung cấp định danh hoặc đăng nhập một lần (SSO).
- Dịch vụ gửi email, SMS hoặc thông báo đẩy.
- API vận chuyển, bản đồ, định giá hoặc xác minh địa chỉ.
- Dịch vụ lưu trữ, phân tích hoặc chống gian lận do bên thứ ba cung cấp.

Nhóm cần quản lý các thông tin sau:

- Endpoint theo từng môi trường, chẳng hạn sandbox và production.
- API key, client secret, chứng thư và cơ chế xoay vòng thông tin xác thực.
- Phiên bản API, giới hạn tốc độ, hạn mức sử dụng và chính sách timeout.
- Điều khoản tương thích, lịch bảo trì và thông báo ngừng hỗ trợ.
- Cách nhận biết lỗi do mạng, lỗi xác thực, lỗi giới hạn tốc độ hay lỗi nghiệp vụ từ nhà cung cấp.

Một nhà cung cấp có thể thay đổi chính sách hoặc gặp gián đoạn ngoài lịch triển khai của nhóm. Vì vậy, dịch vụ ngoài cần được xem là phụ thuộc có rủi ro vận hành riêng, ngay cả khi ứng dụng không thay đổi mã nguồn.

## 3. Đọc đồ thị phụ thuộc trước khi triển khai

Đồ thị phụ thuộc không chỉ là sơ đồ kiến trúc. Nó cần trả lời được câu hỏi thực tế: thành phần nào phải có trước, thành phần nào có thể cập nhật độc lập, và sự cố ở một nút sẽ ảnh hưởng tới luồng nào?

Một cách phân tích hữu ích là đi từ luồng nghiệp vụ tới các thành phần cần thiết:

1. Chọn một thao tác quan trọng, ví dụ người dùng đặt hàng.
2. Theo dấu các lời gọi đồng bộ và thông điệp bất đồng bộ của thao tác đó.
3. Ghi nhận dữ liệu được đọc hoặc ghi ở mỗi bước.
4. Xác định hệ thống ngoài nào được gọi và điều kiện truy cập của chúng.
5. Đánh dấu phụ thuộc bắt buộc, tùy chọn và có thể trì hoãn.
6. Ghi nhận chủ sở hữu, endpoint, phiên bản hợp đồng và cách kiểm tra sức khỏe của từng phụ thuộc.

Bảng ví dụ cho luồng đặt hàng:

| Thành phần | Quan hệ với ứng dụng | Mức độ quan trọng | Điều kiện cần xác minh |
|---|---|---|---|
| Database đơn hàng | Lưu đơn hàng và trạng thái | Bắt buộc | Schema, quyền ghi, kết nối, backup |
| Dịch vụ tồn kho | Giữ hoặc xác nhận số lượng | Bắt buộc với luồng giữ hàng | API tương thích, timeout, trạng thái dịch vụ |
| Cổng thanh toán | Tạo giao dịch thu tiền | Bắt buộc với bước thanh toán trực tuyến | Endpoint production, credential, webhook |
| Hàng đợi sự kiện | Ghi nhận công việc hậu xử lý | Có thể trì hoãn tùy thiết kế | Topic, quyền publish, khả năng lưu thông điệp |
| Dịch vụ email | Gửi xác nhận đơn | Tùy chọn hoặc có thể trì hoãn | Hạn mức, credential, cơ chế retry |

Mức độ quan trọng phải được xác định theo nghiệp vụ thực tế. Ví dụ, nếu hệ thống cho phép đặt hàng và thanh toán sau, cổng thanh toán có thể không phải phụ thuộc bắt buộc tại thời điểm tạo đơn. Nếu chính sách yêu cầu thu tiền ngay, cổng thanh toán trở thành phụ thuộc bắt buộc của luồng đó.

### Tác động lan truyền

Một phụ thuộc dùng chung có thể ảnh hưởng tới nhiều dịch vụ. Nếu nhiều ứng dụng cùng gọi một dịch vụ định danh, sự cố tại dịch vụ định danh có thể làm gián đoạn đăng nhập trên toàn hệ thống. Nếu nhiều worker cùng tiêu thụ một broker, broker chậm có thể làm tăng hàng đợi và kéo dài thời gian hoàn thành công việc.

Khi đánh giá tác động, cần xem xét:

- Số lượng dịch vụ và luồng nghiệp vụ phụ thuộc vào thành phần đó.
- Mức độ đồng bộ: lỗi có làm yêu cầu hiện tại thất bại ngay không?
- Khả năng đệm: có thể lưu công việc để xử lý sau không?
- Phạm vi dữ liệu: lỗi chỉ ảnh hưởng một tenant, một vùng hay toàn hệ thống?
- Khả năng thay thế: có endpoint dự phòng hoặc quy trình thủ công không?

Từ đó nhóm có thể ưu tiên kiểm tra các phụ thuộc có phạm vi ảnh hưởng lớn trước khi mở lưu lượng production.

## 4. Thứ tự triển khai và điều kiện sẵn sàng

Thứ tự triển khai nên dựa trên quan hệ phụ thuộc và khả năng tương thích giữa các phiên bản. Không có một thứ tự cố định phù hợp cho mọi hệ thống, nhưng một quy trình thường xem xét các nhóm việc sau:

1. Chuẩn bị tài nguyên nền tảng: mạng, DNS, secret store, quyền truy cập, database, broker và storage.
2. Chuẩn bị hoặc nâng cấp schema và dữ liệu tham chiếu theo kế hoạch tương thích.
3. Triển khai các dịch vụ nền mà ứng dụng cần gọi.
4. Triển khai ứng dụng hoặc worker sử dụng các dịch vụ đó.
5. Chạy kiểm tra sức khỏe, kiểm thử tích hợp và kiểm tra luồng nghiệp vụ.
6. Chuyển lưu lượng hoặc mở tính năng theo chiến lược phát hành.

Nếu các dịch vụ được thiết kế để chịu được phụ thuộc chưa sẵn sàng, một số bước có thể diễn ra song song. Nếu một dịch vụ cần schema mới trước khi khởi động, thay đổi schema phải được chuẩn bị trước khi phiên bản mới nhận lưu lượng.

### Startup, readiness và health check

Ba khái niệm này cần được phân biệt:

- **Startup check:** xác nhận tiến trình đã hoàn thành khởi tạo. Nó hữu ích với ứng dụng khởi động lâu hoặc cần nạp dữ liệu.
- **Liveness check:** xác nhận tiến trình còn hoạt động và không bị kẹt tới mức cần khởi động lại.
- **Readiness check:** xác nhận instance có thể nhận lưu lượng nghiệp vụ tại thời điểm hiện tại.

Readiness có thể kiểm tra những điều kiện cần thiết như cấu hình hợp lệ, kết nối tới database và khả năng phục vụ luồng chính. Tuy nhiên, nếu readiness phụ thuộc vào mọi dịch vụ tùy chọn, một lỗi email có thể khiến toàn bộ ứng dụng ngừng nhận lưu lượng dù chức năng đặt hàng vẫn hoạt động.

Vì vậy, mỗi kiểm tra cần phản ánh đúng mức độ quan trọng của phụ thuộc. Health check cũng không nên tạo tải lớn hoặc thực hiện thao tác gây thay đổi dữ liệu mỗi lần được gọi.

Một lệnh triển khai báo thành công chỉ cho biết công cụ triển khai đã hoàn tất các bước mà nó quản lý. Nhóm vẫn cần xác minh readiness, truy cập dữ liệu và một số thao tác nghiệp vụ đại diện.

## 5. Quản lý tương thích khi thay đổi dữ liệu

Thay đổi schema là một trong những nguồn rủi ro lớn nhất khi nhiều phiên bản ứng dụng cùng chạy trong một đợt rollout. Trong quá trình rolling deployment, phiên bản cũ và phiên bản mới có thể cùng truy cập một database. Nếu schema mới phá vỡ giả định của phiên bản cũ, rollout có thể gây lỗi ngay cả khi phiên bản mới hoạt động đúng khi chạy độc lập.

Một phương pháp phổ biến là **expand-and-contract** (mở rộng rồi thu hẹp):

### Giai đoạn 1: Expand

Thêm cấu trúc mới theo cách vẫn tương thích với phiên bản cũ. Ví dụ, thêm một cột mới có thể nullable hoặc có giá trị mặc định. Chưa xóa hoặc đổi tên cột mà phiên bản cũ đang sử dụng.

### Giai đoạn 2: Migrate

Triển khai ứng dụng có khả năng đọc/ghi theo cấu trúc mới. Nếu cần chuyển dữ liệu cũ sang cột mới, thực hiện bằng batch hoặc tiến trình nền có thể theo dõi và tiếp tục an toàn. Kiểm tra số lượng bản ghi, dữ liệu thiếu và tính nhất quán.

### Giai đoạn 3: Switch

Chuyển ứng dụng sang sử dụng cấu trúc mới sau khi dữ liệu đã sẵn sàng. Trong giai đoạn chuyển tiếp, có thể cần dual-read hoặc dual-write, nhưng phải kiểm soát nguồn dữ liệu chuẩn và cách giải quyết khi hai bản ghi khác nhau.

### Giai đoạn 4: Contract

Chỉ sau khi tất cả phiên bản cũ và tác vụ cũ không còn dùng cấu trúc trước đây mới xóa cột hoặc constraint cũ. Việc thu hẹp thường được thực hiện ở một lần phát hành riêng.

Ví dụ: phiên bản 1 dùng cột **full_name**. Phiên bản 2 cần tách thành **first_name** và **last_name**.

- Thêm hai cột mới, giữ **full_name**.
- Cập nhật ứng dụng để ghi các trường mới và vẫn đọc được dữ liệu cũ.
- Chuyển đổi các bản ghi hiện tại và xác minh kết quả.
- Triển khai phiên bản chỉ còn phụ thuộc vào hai cột mới.
- Sau khi xác nhận không còn phiên bản hoặc job nào cần **full_name**, mới cân nhắc xóa cột cũ.

Không phải migration nào cũng có thể hoàn tác bằng một lệnh rollback. Việc xóa dữ liệu, đổi kiểu dữ liệu gây mất thông tin hoặc ghi dữ liệu theo quy tắc mới có thể không đảo ngược được. Kế hoạch khôi phục cần xác định rõ điều kiện dừng, backup, khả năng phục hồi và cách xử lý dữ liệu đã phát sinh sau khi triển khai.

## 6. Quản lý hợp đồng với dịch vụ ngoài

Ứng dụng và dịch vụ ngoài giao tiếp qua một hợp đồng: endpoint, phương thức, cấu trúc request/response, mã lỗi, xác thực, giới hạn và ngữ nghĩa nghiệp vụ. Hợp đồng có thể thay đổi theo phiên bản API hoặc chính sách của nhà cung cấp.

Trước khi triển khai, cần kiểm tra:

- Phiên bản API mà ứng dụng sử dụng còn được hỗ trợ không?
- Trường bắt buộc, kiểu dữ liệu và quy tắc xác thực có thay đổi không?
- Nhà cung cấp có giới hạn tốc độ, kích thước payload hoặc thời gian xử lý không?
- Webhook có thể được gửi lặp, gửi trễ hoặc gửi sai thứ tự không?
- Credential có đúng môi trường và còn hiệu lực không?
- Chứng thư TLS, hostname và DNS có hợp lệ từ môi trường đích không?

### Tương thích ngược và chuyển phiên bản

Khi có thể, nên ưu tiên thay đổi hợp đồng theo hướng tương thích ngược: thêm trường tùy chọn, giữ hành vi cũ trong giai đoạn chuyển tiếp và chỉ loại bỏ trường cũ sau khi bên tiêu thụ đã di chuyển. Nếu nhà cung cấp phát hành API phiên bản mới, nhóm nên kiểm thử với sandbox hoặc môi trường thử nghiệm, sau đó lên kế hoạch chuyển đổi trước thời điểm phiên bản cũ ngừng hỗ trợ.

Không nên kiểm tra tích hợp bằng cách gửi giao dịch thật tới hệ thống production nếu chưa có quy trình kiểm soát. Với cổng thanh toán, cần dùng sandbox hoặc cơ chế giao dịch thử do nhà cung cấp hỗ trợ; nếu phải xác minh production, cần giới hạn tác động và có quy trình đối soát.

### Webhook và xử lý thông điệp lặp

Webhook thường được gửi lại khi bên nhận không phản hồi đúng hạn. Do đó, endpoint nhận webhook cần xác minh chữ ký, kiểm tra nguồn gửi và xử lý idempotent: cùng một sự kiện được gửi nhiều lần không được tạo ra nhiều giao dịch nghiệp vụ giống nhau.

Một mô hình thường dùng là lưu mã sự kiện đã xử lý trong kho dữ liệu, kiểm tra mã này trước khi áp dụng thay đổi, sau đó trả phản hồi phù hợp. Nếu việc xử lý nghiệp vụ kéo dài, endpoint có thể ghi sự kiện vào hàng đợi bền vững rồi trả lời nhà cung cấp, trong khi worker xử lý sau.

## 7. Thiết kế ứng dụng khi phụ thuộc gặp lỗi

Dịch vụ ngoài và dịch vụ nội bộ đều có thể chậm, mất kết nối hoặc trả lỗi. Một ứng dụng bền vững cần giới hạn mức độ sự cố lan truyền.

### Timeout

Mỗi lời gọi mạng nên có thời hạn chờ phù hợp. Không đặt timeout quá dài khiến request chiếm worker hoặc connection trong thời gian lớn. Timeout cần dựa trên ngân sách thời gian của toàn bộ luồng nghiệp vụ, có tính tới các bước gọi nối tiếp.

### Retry có kiểm soát

Retry có thể giúp vượt qua lỗi tạm thời, nhưng retry vô hạn hoặc đồng loạt có thể làm dịch vụ đang quá tải nặng hơn. Cần giới hạn số lần thử, dùng exponential backoff và jitter, đồng thời chỉ retry các lỗi có khả năng hồi phục. Với thao tác tạo thanh toán hoặc tạo đơn, phải có idempotency key hoặc cơ chế chống tạo bản ghi trùng trước khi retry.

### Circuit breaker

Circuit breaker tạm ngừng gọi một phụ thuộc khi tỷ lệ lỗi vượt ngưỡng, cho phép hệ thống có thời gian phục hồi. Sau một khoảng chờ, cơ chế có thể thử một số request giới hạn trước khi đóng lại. Điều này giảm việc liên tục gửi yêu cầu tới dịch vụ đang lỗi.

### Bulkhead

Bulkhead giới hạn tài nguyên dành cho từng nhóm phụ thuộc. Nếu API email chậm, pool xử lý email không nên chiếm hết worker hoặc connection cần cho thao tác đặt hàng. Việc cô lập tài nguyên giúp sự cố ở một nhánh không làm sụp đổ toàn bộ ứng dụng.

### Graceful degradation

Khi một phụ thuộc tùy chọn gặp lỗi, ứng dụng có thể giảm một phần chức năng nhưng tiếp tục phục vụ luồng chính. Ví dụ, đơn hàng vẫn được tạo và sự kiện xác nhận được đưa vào hàng đợi; email sẽ gửi khi nhà cung cấp phục hồi. Cách này cần thông báo trạng thái rõ ràng và cơ chế theo dõi công việc tồn đọng.

Không phải phụ thuộc nào cũng có thể được bỏ qua. Nếu không thể xác nhận tồn kho hoặc thanh toán theo quy tắc nghiệp vụ, ứng dụng không nên giả vờ rằng giao dịch đã hoàn tất. Hành vi fallback phải giữ đúng tính toàn vẹn nghiệp vụ.

## 8. Cấu hình, secret và kết nối giữa các môi trường

Cùng một artifact có thể được triển khai ở nhiều môi trường, nhưng mỗi môi trường có endpoint, credential và chính sách truy cập khác nhau. Vì vậy, cấu hình môi trường cần được quản lý tách biệt khỏi artifact.

Một cấu hình triển khai có thể tham chiếu tới:

- Hostname và cổng của database, broker và dịch vụ nội bộ.
- Base URL của nhà cung cấp ngoài.
- Tên database, schema, queue hoặc bucket.
- Timeout, retry, connection pool và giới hạn lưu lượng.
- Tên secret hoặc đường dẫn tới secret store.

Secret gồm mật khẩu, API key, private key, token và chứng thư riêng tư. Chúng cần được lưu trong secret manager hoặc cơ chế bảo vệ tương đương, cấp quyền theo nguyên tắc tối thiểu và có quy trình xoay vòng. Không đưa secret vào mã nguồn, image, log hoặc file cấu hình công khai.

Khi triển khai sang production, cần xác minh ứng dụng đang dùng đúng endpoint và credential production. Việc vô tình dùng credential sandbox có thể khiến giao dịch không có hiệu lực; dùng credential production trong staging có thể tạo tác động thật ngoài dự kiến.

Kết nối mạng cũng cần được kiểm tra từ chính môi trường chạy: DNS có phân giải đúng không, route và firewall có cho phép kết nối không, TLS có xác minh được chứng thư không, và chính sách egress có cho phép gọi nhà cung cấp không. Một endpoint truy cập được từ máy phát triển không chứng minh endpoint đó truy cập được từ cluster production.

## 9. Tổ chức triển khai theo đồ thị phụ thuộc

Một quy trình triển khai có thể chuyển đồ thị phụ thuộc thành danh sách điều kiện và thứ tự thực thi.

Ví dụ với dịch vụ đơn hàng:

| Thứ tự | Thành phần/công việc | Điều kiện để đi tiếp |
|---|---|---|
| 1 | Chuẩn bị network, DNS và secret | Tên miền phân giải được; quyền và credential hợp lệ |
| 2 | Kiểm tra database và schema | Database truy cập được; migration tương thích |
| 3 | Kiểm tra broker và topic | Ứng dụng có thể publish/consume theo quyền đã cấp |
| 4 | Triển khai dịch vụ tồn kho và xác thực | Readiness đạt; hợp đồng API tương thích |
| 5 | Triển khai dịch vụ đơn hàng | Kết nối tới các phụ thuộc bắt buộc hoạt động |
| 6 | Chạy kiểm thử tích hợp | Luồng tạo đơn, giữ hàng và ghi dữ liệu đạt |
| 7 | Mở lưu lượng theo từng bước | Số liệu lỗi, độ trễ và backlog trong ngưỡng |

Trong thực tế, một số bước có thể song song nếu không có quan hệ phụ thuộc trực tiếp. Chẳng hạn chuẩn bị secret và tạo topic có thể chạy đồng thời. Nhưng không nên triển khai ứng dụng trước khi biết các dịch vụ bắt buộc có tương thích với phiên bản ứng dụng đó hay không.

Pipeline nên lưu lại phiên bản artifact, cấu hình đã áp dụng, migration đã chạy, kết quả health check và thời điểm chuyển lưu lượng. Khi có sự cố, các bằng chứng này giúp xác định thay đổi nào tạo ra lỗi.

## 10. Ví dụ thực tế: triển khai dịch vụ thanh toán

Giả sử một nền tảng thương mại điện tử triển khai phiên bản mới của dịch vụ thanh toán. Phiên bản này cần:

- Database thanh toán để lưu giao dịch.
- Dịch vụ đơn hàng để cập nhật trạng thái.
- Cổng thanh toán bên ngoài để tạo giao dịch.
- Broker để nhận webhook hoặc phát sự kiện.
- Dịch vụ thông báo để gửi xác nhận.

Trước khi triển khai, nhóm kiểm tra schema database, quyền của tài khoản runtime, phiên bản API nội bộ và credential của cổng thanh toán. Sau đó triển khai phiên bản mới ở staging, sử dụng sandbox của nhà cung cấp và chạy các trường hợp thành công, từ chối, timeout, webhook lặp và webhook đến trễ.

Khi lên production, nhóm có thể rollout một phần instance mới nhưng chưa mở chức năng cho toàn bộ người dùng. Readiness xác nhận instance có thể truy cập database và các phụ thuộc bắt buộc. Kiểm thử sau triển khai xác minh một giao dịch thử có kiểm soát, việc ghi nhận trạng thái và xử lý webhook. Nếu số liệu ổn định, nhóm tăng dần lưu lượng.

Nếu cổng thanh toán chậm, circuit breaker và timeout ngăn request chiếm tài nguyên vô hạn. Nếu dịch vụ thông báo lỗi, sự kiện vẫn có thể nằm trong broker để gửi lại sau. Nếu database không đáp ứng, readiness của luồng thanh toán cần phản ánh đúng tình trạng và nhóm dừng rollout trước khi mở rộng tác động.

~~~mermaid
flowchart TD
    A["Chuẩn bị môi trường và secret"] --> B["Kiểm tra database và migration"]
    B --> C["Kiểm tra broker và dịch vụ nội bộ"]
    C --> D["Triển khai phiên bản mới"]
    D --> E{"Readiness đạt?"}
    E -->|Không| X["Dừng rollout và điều tra"]
    E -->|Đạt| F["Kiểm thử tích hợp với sandbox"]
    F --> G{"Luồng nghiệp vụ đạt?"}
    G -->|Không| X
    G -->|Đạt| H["Mở một phần lưu lượng production"]
    H --> I["Theo dõi lỗi, độ trễ và backlog"]
    I --> J{"Các chỉ số ổn định?"}
    J -->|Không| K["Giảm lưu lượng hoặc khôi phục phiên bản"]
    J -->|Đạt| L["Mở rộng phát hành"]
~~~

Ví dụ này cho thấy việc triển khai dịch vụ thanh toán không chỉ là cập nhật image. Nhóm phải xác minh đồng thời dữ liệu, API nội bộ, nhà cung cấp ngoài, quyền truy cập và hành vi xử lý lỗi.

## 11. Theo dõi sức khỏe của toàn bộ chuỗi phụ thuộc

Sau khi triển khai, cần quan sát cả ứng dụng lẫn các phụ thuộc. Một ứng dụng có thể báo trạng thái healthy nhưng phần lớn request bị chậm vì database hoặc nhà cung cấp ngoài.

Các tín hiệu nên theo dõi gồm:

- **Tỷ lệ lỗi:** lỗi kết nối, timeout, mã phản hồi HTTP, lỗi truy vấn và lỗi nghiệp vụ.
- **Độ trễ:** thời gian xử lý tổng thể và thời gian ở từng lời gọi phụ thuộc.
- **Tải:** số request, số kết nối, CPU, bộ nhớ và mức sử dụng connection pool.
- **Hàng đợi:** độ dài backlog, tuổi của thông điệp cũ nhất, tốc độ publish/consume và số lần retry.
- **Dữ liệu:** lỗi migration, số bản ghi chưa đồng bộ, sai lệch dữ liệu và thời gian truy vấn.
- **Nhà cung cấp:** hạn mức, tỷ lệ lỗi, thời gian phản hồi và thông báo gián đoạn.

Log nên có correlation ID hoặc trace ID để nối các lời gọi qua nhiều dịch vụ. Tracing phân tán giúp xác định request chậm ở ứng dụng, database hay API bên ngoài. Không ghi token, mật khẩu hoặc dữ liệu nhạy cảm vào log; thông tin nhận diện giao dịch cần được giới hạn và bảo vệ phù hợp.

Cảnh báo nên gắn với tác động nghiệp vụ. Ví dụ, backlog email tăng có thể là cảnh báo cần xử lý nhưng không nhất thiết phải dừng luồng đặt hàng. Ngược lại, tỷ lệ lỗi ghi đơn hàng tăng có thể yêu cầu dừng rollout ngay.

## 12. Checklist trước và sau triển khai

Trước khi triển khai, nhóm có thể dùng các câu hỏi sau để xác nhận phụ thuộc:

- Đã lập danh sách dịch vụ, database, broker, storage và API ngoài mà phiên bản mới sử dụng chưa?
- Đã xác định phụ thuộc bắt buộc, tùy chọn và có thể trì hoãn chưa?
- Endpoint, DNS, route, firewall và TLS có hoạt động từ môi trường đích không?
- Credential và secret có đúng môi trường, còn hiệu lực và được cấp quyền tối thiểu không?
- Schema và dữ liệu có tương thích với phiên bản cũ đang chạy không?
- API hoặc schema thông điệp có tương thích với các bên tiêu thụ không?
- Timeout, retry, circuit breaker và giới hạn tài nguyên đã được cấu hình chưa?
- Có kế hoạch kiểm thử sandbox, kiểm thử tích hợp và kiểm tra nghiệp vụ sau deploy không?
- Có ngưỡng dừng rollout, cách giảm lưu lượng và kế hoạch khôi phục dữ liệu không?

Sau khi triển khai, cần xác minh:

- Instance mới đạt readiness và nhận lưu lượng đúng theo kế hoạch.
- Các truy vấn và thao tác dữ liệu quan trọng hoạt động.
- Dịch vụ nội bộ và dịch vụ ngoài trả kết quả phù hợp.
- Hàng đợi không tăng bất thường; webhook được xác thực và xử lý idempotent.
- Tỷ lệ lỗi, độ trễ và chỉ số nghiệp vụ nằm trong ngưỡng.
- Cấu hình, phiên bản artifact và migration đã thực hiện được ghi nhận để truy vết.

## 13. Những nhầm lẫn thường gặp

**“Ứng dụng đã chạy nên mọi phụ thuộc đều tốt.”** Một tiến trình có thể chạy nhưng chưa sẵn sàng phục vụ. Cần kiểm tra những phụ thuộc thực sự cần cho luồng nghiệp vụ.

**“Database truy cập được nghĩa là ứng dụng tương thích.”** Kết nối thành công không xác nhận schema, quyền, constraint hoặc dữ liệu đã ở đúng trạng thái.

**“Dịch vụ ngoài lỗi thì phải dừng toàn bộ ứng dụng.”** Điều này phụ thuộc vai trò nghiệp vụ của dịch vụ. Một phụ thuộc tùy chọn có thể được cô lập hoặc xử lý bất đồng bộ; phụ thuộc bắt buộc cần hành vi từ chối an toàn.

**“Rollback image sẽ đưa hệ thống về trạng thái trước triển khai.”** Image cũ không tự hoàn tác dữ liệu đã ghi, migration hoặc giao dịch đã thực hiện. Khôi phục ứng dụng và khôi phục dữ liệu là hai kế hoạch cần phối hợp.

**“Thứ tự triển khai luôn là database rồi service rồi ứng dụng.”** Thứ tự phải dựa trên đồ thị phụ thuộc và khả năng tương thích. Có thể triển khai song song những thành phần độc lập; cũng có thành phần cần duy trì tương thích với cả phiên bản trước và sau trong giai đoạn chuyển tiếp.

## 14. Kết nối phụ thuộc với quyết định triển khai

Khi hiểu rõ quan hệ giữa ứng dụng, dữ liệu và dịch vụ ngoài, nhóm có thể biến sơ đồ kiến trúc thành quyết định triển khai cụ thể. Đồ thị phụ thuộc cho biết thành phần nào ảnh hưởng tới luồng nghiệp vụ; hợp đồng dữ liệu và API cho biết phiên bản nào có thể cùng tồn tại; readiness và kiểm thử tích hợp cho biết thời điểm có thể nhận lưu lượng; quan sát sau phát hành cho biết có nên tiếp tục rollout hay cần dừng lại.

Điều quan trọng là đánh giá ứng dụng như một chuỗi khả năng phối hợp. Một lần triển khai đáng tin cậy cần artifact đúng, cấu hình đúng, dữ liệu tương thích, dịch vụ phụ thuộc có thể truy cập và cơ chế xử lý lỗi phù hợp. Khi một mắt xích thay đổi, nhóm cần hiểu tác động tới những thành phần còn lại trước khi mở rộng phát hành.

Nhờ đó, nhóm có thể lập thứ tự triển khai dựa trên phụ thuộc thực tế, giảm lỗi do thay đổi schema hoặc API, giới hạn tác động khi nhà cung cấp gặp sự cố và khôi phục có kiểm soát khi một thành phần không đáp ứng điều kiện vận hành.

