# Một dịch vụ có nhiều phiên bản cùng tồn tại như thế nào

Trong một hệ thống đang vận hành, “phiên bản mới” hiếm khi thay thế phiên bản cũ trong cùng một thời điểm. Khi phát hành bản cập nhật, hệ thống thường giữ nhiều bản của cùng một dịch vụ hoạt động song song trong một khoảng thời gian. Một phần yêu cầu vẫn được xử lý bởi bản đang ổn định, phần còn lại được chuyển dần sang bản mới. Cách tổ chức này giúp giảm gián đoạn, giới hạn phạm vi ảnh hưởng khi có lỗi và tạo điều kiện quay lại bản trước.

Đây là một phần quan trọng của vòng đời triển khai trong **DEVOPS_DEPLOYMENT_FUNDAMENTALS**. Việc đưa artifact đến môi trường đích chỉ là một bước. Đội vận hành còn phải quản lý cấu hình, kiểm tra sức khỏe, điều phối lưu lượng, quan sát hành vi của từng bản và xác minh kết quả sau phát hành. Mô hình nhiều phiên bản cùng tồn tại kết nối các công việc đó thành một quy trình có kiểm soát.

## 1. “Nhiều phiên bản” có nghĩa là gì?

Một dịch vụ là một năng lực logic mà hệ thống cung cấp, chẳng hạn dịch vụ quản lý đơn hàng. Phiên bản dịch vụ là một bản phát hành cụ thể của phần mềm thực hiện năng lực đó, ví dụ `orders-service:1.8.2` và `orders-service:1.9.0`.

Khi cả hai bản cùng chạy, chúng vẫn có thể phục vụ cùng một tên dịch vụ, cùng một miền nghiệp vụ và thậm chí cùng một địa chỉ API. Thành phần định tuyến quyết định yêu cầu nào được gửi đến nhóm tiến trình của phiên bản nào.

Cần phân biệt bốn khái niệm thường bị gọi chung là “version”:

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Phiên bản ứng dụng | Bản phát hành của mã nguồn và thư viện | `1.9.0` |
| Instance/replica | Một tiến trình hoặc container đang chạy một artifact | 3 replica của bản `1.9.0` |
| Phiên bản API | Hợp đồng mà client sử dụng để giao tiếp | `/api/v1/orders`, `/api/v2/orders` |
| Phiên bản dữ liệu | Cấu trúc hoặc quy ước dữ liệu được lưu trữ/truyền đi | schema sự kiện `OrderCreated v2` |

Một phiên bản ứng dụng có thể có nhiều replica. Ngược lại, một dịch vụ có thể chạy đồng thời nhiều phiên bản ứng dụng, và mỗi phiên bản có nhiều replica. Phiên bản API và phiên bản schema dữ liệu lại có vòng đời riêng; chúng không nhất thiết tăng số cùng lúc với phiên bản ứng dụng.

Ví dụ, trong lúc phát hành `1.9.0`, môi trường production có thể giữ 8 replica của `1.8.2` và khởi chạy 2 replica của `1.9.0`. Gateway tiếp tục cung cấp một địa chỉ dịch vụ chung, nhưng chỉ gửi một tỷ lệ nhỏ lưu lượng đến bản mới. Sau khi kiểm tra đạt yêu cầu, tỷ lệ này được tăng dần cho đến khi bản mới nhận toàn bộ lưu lượng.

```mermaid
flowchart LR
    C[Client] --> G[Gateway / Load Balancer]
    G -->|90% lưu lượng| V1[Nhóm instance v1.8.2]
    G -->|10% lưu lượng| V2[Nhóm instance v1.9.0]
    V1 --> D[(Database)]
    V2 --> D
```

Sơ đồ thể hiện hai nhóm phiên bản cùng phục vụ một dịch vụ. Tỷ lệ 90/10 chỉ là ví dụ; hệ thống thực tế có thể định tuyến theo phần trăm, tenant, vùng địa lý, header, cookie hoặc một quy tắc nghiệp vụ khác.

## 2. Vì sao cần để các phiên bản cùng tồn tại?

**Duy trì tính sẵn sàng.** Nếu dừng toàn bộ bản cũ rồi mới khởi động bản mới, người dùng có thể gặp khoảng thời gian không có instance phục vụ. Cho hai bản chồng lấn trong quá trình chuyển đổi giúp hệ thống tiếp tục nhận yêu cầu.

**Giới hạn rủi ro phát hành.** Một thay đổi mới có thể chứa lỗi chỉ xuất hiện dưới tải thật hoặc với một nhóm dữ liệu nhất định. Chuyển một tỷ lệ nhỏ lưu lượng trước giúp phát hiện vấn đề với phạm vi ảnh hưởng nhỏ hơn.

**Có đường quay lui.** Khi bản mới gặp lỗi, bộ định tuyến có thể chuyển lưu lượng về bản trước nếu bản đó vẫn chạy và còn tương thích với dữ liệu hiện tại. Thời gian giữ bản cũ vì thế tạo ra một cửa sổ rollback hữu ích.

**Hỗ trợ nhiều nhóm client.** Ứng dụng di động, đối tác tích hợp và các dịch vụ nội bộ không phải lúc nào cũng nâng cấp cùng thời điểm. Một dịch vụ có thể cần duy trì API cũ trong khi client mới bắt đầu sử dụng API mới.

**Triển khai theo phạm vi.** Có thể phát hành trước cho môi trường thử nghiệm, một vùng địa lý, một nhóm tenant hoặc một nhóm người dùng nội bộ. Khi có đủ bằng chứng, phạm vi mới được mở rộng.

## 3. Các thành phần giúp nhiều phiên bản hoạt động đồng thời

Một mô hình triển khai nhiều phiên bản thường có các thành phần sau:

1. **Artifact bất biến:** mỗi bản phát hành được đóng gói thành image, package hoặc artifact có định danh rõ ràng. Nên ghi nhận cả tag dễ đọc và digest/checksum để biết chính xác mã nào đang chạy. Không nên thay nội dung của một tag đã phát hành.
2. **Môi trường chạy:** mỗi phiên bản có thể chạy trong một Deployment, process group, task set hoặc nhóm máy riêng. Cấu hình môi trường phải được cấp đúng cho phiên bản đó.
3. **Service discovery:** cung cấp danh sách instance có thể nhận yêu cầu. Instance chưa sẵn sàng hoặc đã bị loại khỏi phục vụ không được coi là đích định tuyến hợp lệ.
4. **Bộ điều phối lưu lượng:** load balancer, ingress, API gateway hoặc service mesh chọn nhóm phiên bản nhận từng yêu cầu.
5. **Cơ chế quan sát:** log, metric và trace phải cho biết yêu cầu được xử lý bởi phiên bản nào. Nếu chỉ nhìn số liệu tổng hợp của toàn dịch vụ, lỗi riêng ở bản mới có thể bị che khuất.
6. **Quy trình phát hành:** pipeline CI/CD triển khai artifact, kiểm tra sức khỏe, thay đổi chính sách định tuyến, theo dõi ngưỡng và quyết định tiếp tục hay rollback.

Luồng tổng quát:

```mermaid
flowchart TD
    A[Build và kiểm tra artifact] --> B[Triển khai nhóm phiên bản mới]
    B --> C[Readiness và smoke test]
    C --> D{Kiểm tra đạt?}
    D -->|Không| E[Giữ hoặc loại bản mới, điều tra]
    D -->|Đạt| F[Chuyển một phần lưu lượng]
    F --> G[Theo dõi metric, log, trace]
    G --> H{Ngưỡng phát hành đạt?}
    H -->|Không| I[Rollback lưu lượng về bản ổn định]
    H -->|Đạt| J[Tăng dần tỷ lệ lưu lượng]
    J --> K[Chuyển hết lưu lượng và drain bản cũ]
    K --> L[Xác minh sau phát hành]
```

Việc triển khai instance mới và việc đưa instance đó vào nhận lưu lượng nên là hai thao tác có thể kiểm soát riêng. Một instance có thể đã chạy nhưng chưa được phép nhận traffic cho đến khi vượt qua readiness check và smoke test.

## 4. Những chiến lược triển khai thường gặp

| Chiến lược | Cách hai phiên bản cùng tồn tại | Điểm mạnh | Điều cần chú ý |
|---|---|---|---|
| Rolling update | Thay instance cũ từng phần; trong lúc chuyển đổi có cả instance cũ và mới | Dễ tự động hóa, ít cần nhân đôi toàn bộ tài nguyên | Phải bảo đảm hai phiên bản tương thích khi cùng nhận yêu cầu |
| Blue-green | Duy trì hai môi trường gần như đầy đủ; một môi trường đang phục vụ, môi trường kia chuẩn bị bản mới | Chuyển đổi nhanh, dễ chuyển traffic về môi trường cũ | Tốn tài nguyên hơn; dữ liệu và tác vụ nền vẫn cần tương thích |
| Canary release | Chuyển một tỷ lệ nhỏ traffic đến bản mới rồi tăng dần | Giới hạn phạm vi ảnh hưởng, kiểm chứng bằng traffic thật | Cần metric theo phiên bản và quy tắc dừng rõ ràng |
| Traffic splitting theo điều kiện | Chọn phiên bản theo tenant, header, cookie, vùng hoặc nhóm người dùng | Phù hợp thử nghiệm có mục tiêu và hỗ trợ nhiều nhóm client | Quy tắc định tuyến phức tạp có thể gây hành vi khó dự đoán |
| Shadow traffic | Sao chép yêu cầu đến bản mới để quan sát, nhưng phản hồi của bản mới không trả về client | Kiểm tra tải và hành vi với dữ liệu gần thực tế | Phải ngăn tác dụng phụ như ghi dữ liệu, gửi email hoặc tính phí hai lần |

### Rolling update

Trong rolling update, hệ thống thay thế một số instance cũ bằng instance mới theo từng đợt. Nếu mỗi đợt chỉ thay một phần, tại một thời điểm sẽ có hai phiên bản cùng chạy. Bộ điều phối cần giữ đủ số instance sẵn sàng để phục vụ tải hiện tại.

Ví dụ: một dịch vụ có 6 replica. Bộ điều phối khởi động 2 replica mới, đợi chúng sẵn sàng, sau đó mới loại 2 replica cũ. Quá trình lặp lại cho đến khi toàn bộ replica chạy bản mới. Trong thời gian chuyển đổi, client có thể lần lượt gặp phản hồi từ hai phiên bản; do đó hai phiên bản phải hiểu được cùng hợp đồng API và dữ liệu.

### Blue-green deployment

Blue là môi trường đang phục vụ; green là môi trường đã triển khai bản mới. Sau khi kiểm tra green, bộ điều phối chuyển traffic từ blue sang green. Blue thường được giữ lại trong một khoảng thời gian để có thể chuyển ngược nếu phát hiện lỗi.

Chuyển traffic có thể nhanh, nhưng không tự động làm cho rollback an toàn. Nếu green đã ghi dữ liệu theo cấu trúc mà blue không đọc được, chuyển traffic về blue có thể khiến lỗi nghiêm trọng hơn. Tương thích dữ liệu phải được chuẩn bị trước khi đổi môi trường phục vụ.

### Canary release

Canary đưa bản mới vào phục vụ một phần nhỏ lưu lượng. Có thể bắt đầu ở 1%, 5% hoặc 10%, tùy quy mô và mức độ rủi ro. Sau mỗi khoảng quan sát, hệ thống so sánh tỷ lệ lỗi, độ trễ và các chỉ số nghiệp vụ giữa bản mới với bản ổn định. Nếu đạt ngưỡng, tỷ lệ được tăng lên; nếu không, traffic được đưa về bản ổn định.

Tỷ lệ phần trăm chỉ có ý nghĩa khi mẫu đủ đại diện. Nếu 5% traffic chỉ đến từ một loại client hoặc một tenant đặc biệt, kết quả chưa chắc phản ánh hành vi của toàn bộ người dùng.

### Shadow traffic

Với shadow traffic, yêu cầu thật được nhân bản sang bản mới. Bản mới xử lý yêu cầu để đo hiệu năng hoặc so sánh kết quả, nhưng phản hồi của nó bị bỏ đi. Cần kiểm soát các tác dụng phụ: bản shadow không được gửi thông báo thật, tạo giao dịch thật hoặc ghi đè dữ liệu sản xuất. Khi không thể vô hiệu hóa tác dụng phụ, nên dùng dữ liệu đã ẩn danh hoặc môi trường thử nghiệm tương ứng.

## 5. Điều kiện quan trọng nhất: các phiên bản phải tương thích

Hai phiên bản cùng chạy có nghĩa là chúng có thể đọc và ghi những dữ liệu giống nhau, nhận cùng loại yêu cầu hoặc xử lý cùng một thông điệp trong một khoảng thời gian. Vì vậy, tương thích là yêu cầu thiết kế của quá trình phát hành.

### Tương thích API

Trong một đợt rollout, cùng một client có thể được định tuyến đến bản cũ ở yêu cầu này và bản mới ở yêu cầu kế tiếp. Vì thế, các thay đổi API nên ưu tiên cách mở rộng tương thích:

- Thêm trường phản hồi mới mà client cũ có thể bỏ qua.
- Thêm trường yêu cầu tùy chọn với giá trị mặc định hợp lý.
- Giữ nguyên ý nghĩa của trường và mã trạng thái hiện có.
- Không đổi tên hoặc xóa trường ngay khi bản mới được phát hành.
- Không thay đổi đơn vị, múi giờ, quy tắc làm tròn hoặc cách diễn giải dữ liệu mà không có kế hoạch chuyển đổi.

Nếu cần thay đổi phá vỡ tương thích, hãy tạo hợp đồng API mới, chẳng hạn `/api/v2`, hoặc dùng cơ chế version negotiation rõ ràng. Duy trì API cũ trong thời gian client chuyển đổi, theo dõi mức sử dụng rồi mới lên lịch ngừng hỗ trợ.

### Tương thích cơ sở dữ liệu: Expand–Migrate–Contract

Cơ sở dữ liệu thường là điểm khó nhất khi rollback. Mã ứng dụng có thể được đổi nhanh, nhưng dữ liệu đã ghi thì không dễ khôi phục về trạng thái trước.

Một quy trình an toàn thường chia thành ba giai đoạn:

1. **Expand:** mở rộng schema theo cách bản cũ vẫn hoạt động. Ví dụ, thêm một cột mới cho phép NULL hoặc thêm bảng mới mà chưa xóa cột cũ.
2. **Migrate:** triển khai mã có thể đọc cả cấu trúc cũ và mới; ghi dữ liệu theo cách tương thích; backfill dữ liệu cũ nếu cần; chuyển dần logic đọc sang cấu trúc mới.
3. **Contract:** chỉ sau khi mọi instance cũ đã ngừng hoạt động và không còn consumer cũ, mới xóa cột hoặc cấu trúc không còn sử dụng.

Ví dụ, bảng `orders` đang có cột `delivery_date`. Bản mới muốn dùng `delivery_window`. Không nên xóa `delivery_date` ngay trong cùng lần phát hành. Có thể thêm `delivery_window`, cập nhật ứng dụng để đọc dữ liệu mới và fallback sang trường cũ, đồng bộ dữ liệu trong giai đoạn chuyển tiếp, rồi chỉ xóa trường cũ sau khi xác nhận không còn phiên bản nào phụ thuộc.

### Tương thích message và event

Với hệ thống bất đồng bộ, phiên bản producer và consumer có thể được triển khai ở thời điểm khác nhau. Producer mới có thể gửi thông điệp mà consumer cũ chưa hiểu; consumer mới có thể nhận thông điệp cũ còn tồn tại trong hàng đợi.

Nên ưu tiên schema có thể mở rộng, giữ khả năng đọc thông điệp cũ, quy định rõ cách xử lý trường chưa biết và kiểm tra tương thích schema trước khi phát hành. Consumer cũng cần idempotency: nếu một thông điệp được giao lại hoặc được xử lý bởi nhiều instance trong giai đoạn chuyển tiếp, tác dụng nghiệp vụ không được lặp ngoài ý muốn.

### Tương thích cấu hình, session và cache

Bản cũ và bản mới có thể cùng đọc cấu hình trong lúc rollout. Cấu hình mới nên có mặc định an toàn để bản cũ không bị lỗi khi gặp khóa không tồn tại. Secret cần có thời gian luân chuyển phù hợp nếu hai phiên bản cùng sử dụng credential.

Nếu session được lưu trong bộ nhớ cục bộ của instance, yêu cầu tiếp theo có thể được định tuyến sang phiên bản khác và làm mất trạng thái. Nên lưu session ở nơi dùng chung hoặc thiết kế dịch vụ stateless. Sticky session có thể giúp trong một số trường hợp, nhưng không nên là cách che giấu một giao thức session không tương thích.

Cache cũng cần có quy tắc về key và định dạng value. Hai phiên bản ghi các định dạng khác nhau vào cùng một key có thể làm hỏng dữ liệu mà phiên bản kia đọc. Có thể dùng namespace theo schema/version hoặc triển khai chuyển đổi tương thích.

## 6. Điều phối lưu lượng và vòng đời instance

Bộ định tuyến chỉ nên gửi yêu cầu đến instance đã sẵn sàng. Các trạng thái phổ biến gồm:

- **Starting:** tiến trình đang khởi động, chưa nhận traffic.
- **Ready:** đã khởi tạo xong, vượt qua kiểm tra sẵn sàng và có thể nhận traffic.
- **Draining:** không nhận yêu cầu mới nhưng đang hoàn tất yêu cầu đang xử lý.
- **Stopped/Unhealthy:** không còn được chọn làm đích phục vụ.

Readiness check trả lời câu hỏi “instance có thể phục vụ yêu cầu ngay bây giờ không?”. Liveness check trả lời “tiến trình còn hoạt động hay đã bị kẹt?”. Hai kiểm tra này có mục đích khác nhau. Một tiến trình có thể còn sống nhưng chưa sẵn sàng vì đang tải dữ liệu hoặc kết nối dependency.

Khi loại bản cũ, cần drain kết nối: ngừng gửi yêu cầu mới, cho request đang chạy hoàn tất, xử lý kết nối dài như WebSocket theo chính sách, rồi mới dừng tiến trình. Nếu tắt ngay, client có thể gặp lỗi giữa chừng.

Một ví dụ cấu hình định tuyến mang tính minh họa:

```yaml
service: orders
routes:
  - release: "1.8.2"
    weight: 90
  - release: "1.9.0"
    weight: 10
policy:
  require_ready: true
  preserve_existing_connections: true
```

Đây là YAML giả lập để minh họa ý tưởng phân phối traffic; tên trường và cú pháp thực tế phụ thuộc vào gateway, ingress hoặc service mesh đang sử dụng. Điều quan trọng là chính sách phải có thể đọc, kiểm tra, thay đổi và khôi phục được.

Không phải lúc nào cũng nên chia traffic ngẫu nhiên. Nếu một phiên làm việc gồm nhiều request phụ thuộc trạng thái, hệ thống cần bảo đảm các request liên quan được xử lý nhất quán hoặc dữ liệu dùng chung đủ tương thích. Có thể định tuyến theo tenant hoặc phiên, nhưng cần ghi nhận rõ quy tắc đó để tránh một người dùng liên tục đổi phiên bản ngoài dự kiến.

## 7. Quan sát từng phiên bản và quyết định tiếp tục hay rollback

Khi nhiều phiên bản cùng chạy, số liệu tổng của dịch vụ không đủ để đánh giá bản mới. Bản cũ có thể vẫn xử lý tốt phần lớn traffic và làm tỷ lệ lỗi tổng trông bình thường, trong khi bản mới đang lỗi với mọi yêu cầu nó nhận.

Mỗi log, metric và trace nên mang các nhãn như service, release/version, environment, region và instance. Tối thiểu cần theo dõi:

- Tỷ lệ request thành công và lỗi theo phiên bản.
- Độ trễ p50, p95, p99 theo phiên bản.
- CPU, bộ nhớ, số kết nối và hàng đợi.
- Lỗi kết nối đến database hoặc dịch vụ phụ thuộc.
- Tỷ lệ timeout, retry và circuit breaker.
- Chỉ số nghiệp vụ như đơn hàng tạo thành công, thanh toán hoàn tất hoặc tác vụ xử lý đúng hạn.

Nên xác định trước ngưỡng dừng rollout. Ví dụ: nếu tỷ lệ lỗi của bản mới vượt ngưỡng đã thống nhất trong một cửa sổ quan sát, hoặc p95 tăng vượt mức cho phép so với bản ổn định, pipeline dừng tăng traffic và chuyển sang quy trình rollback. Giá trị ngưỡng phải dựa trên SLO, mức nền và đặc điểm tải của hệ thống; không có một con số phù hợp cho mọi dịch vụ.

Rollback cần được xem là một thao tác có kiểm chứng:

1. Ngừng tăng traffic đến phiên bản mới.
2. Chuyển traffic về phiên bản ổn định nếu phiên bản đó vẫn tương thích với dữ liệu.
3. Xác nhận readiness và các chỉ số phục vụ đã hồi phục.
4. Lưu log, trace, cấu hình định tuyến và artifact của lần phát hành để điều tra.
5. Quyết định giữ bản mới ở trạng thái cách ly hay gỡ bỏ sau khi đã bảo toàn bằng chứng.

Rollback mã nguồn không đồng nghĩa rollback dữ liệu. Nếu bản mới đã thực hiện migration phá vỡ tương thích hoặc tạo tác dụng phụ không thể đảo ngược, việc chỉ đổi traffic có thể không khôi phục được hệ thống. Vì vậy, kế hoạch rollback phải bao gồm cả schema, dữ liệu, message, cấu hình và tác vụ nền.

## 8. Ví dụ: phát hành phiên bản mới cho dịch vụ đơn hàng

Giả sử dịch vụ `orders-service` đang chạy bản `1.8.2`. Nhóm phát triển chuẩn bị bản `1.9.0` bổ sung trường `deliveryWindow` trong phản hồi đơn hàng.

Một quy trình phát hành có thể diễn ra như sau:

**Bước 1 — Đóng gói và nhận diện artifact.** CI build image `orders-service:1.9.0`, chạy unit test, integration test, kiểm tra bảo mật và lưu digest. Môi trường triển khai tham chiếu đúng digest để tránh trường hợp tag trỏ đến nội dung khác.

**Bước 2 — Kiểm tra tương thích.** Bản mới vẫn trả các trường cũ. Trường `deliveryWindow` được bổ sung theo cách client cũ có thể bỏ qua. Nếu dữ liệu lấy từ schema mới, migration được triển khai theo hướng expand trước để bản `1.8.2` vẫn đọc và ghi được.

**Bước 3 — Triển khai mà chưa mở traffic.** Tạo nhóm instance `1.9.0`, cấp cấu hình và secret, chạy startup/readiness check, smoke test với dữ liệu an toàn. Nếu instance chưa Ready, gateway không đưa nó vào pool.

**Bước 4 — Canary.** Định tuyến 5% traffic phù hợp đến `1.9.0`, giữ 95% ở `1.8.2`. Theo dõi lỗi, latency, tài nguyên và tỷ lệ tạo đơn thành công theo từng release. Kiểm tra cả log và trace của request lỗi.

**Bước 5 — Mở rộng.** Nếu các ngưỡng đều đạt, tăng tỷ lệ theo từng nấc, chẳng hạn 10%, 25%, 50%, rồi 100%. Giữ bản cũ sẵn sàng trong cửa sổ quan sát đã định.

**Bước 6 — Drain và kết thúc.** Khi bản mới nhận toàn bộ traffic, ngừng nhận request mới ở bản cũ, chờ request đang chạy hoàn tất rồi dừng instance cũ. Chỉ xóa cấu trúc dữ liệu cũ sau khi xác nhận không còn ứng dụng, consumer hoặc tác vụ nền nào cần nó.

**Bước 7 — Xác minh sau phát hành.** Chạy smoke test từ góc nhìn client, kiểm tra dashboard, log, trace, hàng đợi và các chỉ số nghiệp vụ. Ghi nhận release đang hoạt động, kết quả kiểm tra và quyết định đóng cửa sổ rollback.

Nếu ở bước canary phát hiện tỷ lệ lỗi tăng cao, hệ thống dừng rollout và chuyển traffic về `1.8.2`. Vì bản mới chưa xóa trường cũ hoặc thay đổi dữ liệu theo cách không tương thích, bản ổn định vẫn có thể tiếp tục phục vụ. Đây là lợi ích thực tế của việc chuẩn bị tương thích trước khi triển khai.

## 9. Tự động hóa quy trình trong CI/CD

Một pipeline tốt nên biểu diễn việc triển khai và chuyển traffic thành các bước có thể quan sát, lặp lại và kiểm toán:

| Giai đoạn | Công việc | Điều kiện để đi tiếp |
|---|---|---|
| Build | Tạo artifact bất biến, gắn release ID/digest | Build và kiểm tra chất lượng đạt |
| Pre-deploy | Kiểm tra cấu hình, secret, schema, dependency | Không có cấu hình bắt buộc bị thiếu |
| Deploy | Khởi chạy phiên bản mới | Instance được tạo thành công |
| Verify | Readiness, smoke test, kiểm tra kết nối | Phiên bản mới sẵn sàng |
| Shift traffic | Chuyển một phần lưu lượng | Chính sách định tuyến được đọc lại đúng |
| Observe | So sánh metric và chỉ số nghiệp vụ | Không vi phạm ngưỡng dừng |
| Promote | Tăng dần hoặc chuyển hết traffic | Mỗi nấc đều vượt qua cửa sổ quan sát |
| Drain | Loại phiên bản cũ khỏi phục vụ | Request đang chạy đã hoàn tất |
| Post-release | Smoke test, kiểm tra dashboard và lưu bằng chứng | Kết quả sau phát hành đạt yêu cầu |

Pipeline nên lưu lại artifact ID, cấu hình trước/sau, tỷ lệ traffic từng giai đoạn, kết quả health check, người hoặc hệ thống phê duyệt và quyết định cuối cùng. Điều này giúp nhóm vận hành trả lời được: phiên bản nào đang chạy, ở đâu, nhận bao nhiêu traffic và vì sao rollout được tiếp tục hoặc dừng lại.

Các thay đổi định tuyến nên có khả năng khôi phục. Trước khi áp dụng chính sách mới, lưu lại cấu hình đang hoạt động; sau khi ghi, đọc lại trạng thái thực tế từ gateway hoặc control plane. Không nên xem một lệnh cập nhật thành công là bằng chứng duy nhất rằng traffic đã được chuyển đúng.

## 10. Những lỗi thiết kế thường gặp

- **Phát hành hai phiên bản không tương thích:** bản mới xóa trường hoặc đổi schema trong khi bản cũ vẫn đọc dữ liệu đó. Kết quả có thể là lỗi ngẫu nhiên tùy instance nhận request.
- **Chỉ theo dõi số liệu tổng:** lỗi của canary bị che bởi lượng request lớn đang đi đến bản ổn định.
- **Rollback sau migration phá vỡ:** mã cũ được khởi động lại nhưng không hiểu dữ liệu mới đã ghi.
- **Dùng tag artifact có thể thay đổi:** cùng một tag nhưng các môi trường chạy nội dung khác nhau, làm việc điều tra và tái triển khai thiếu tin cậy.
- **Không drain instance cũ:** request đang chạy bị ngắt, đặc biệt với kết nối dài hoặc tác vụ kéo dài.
- **Không kiểm soát tác dụng phụ của shadow traffic:** một request bị nhân bản có thể tạo hai giao dịch hoặc gửi hai thông báo.
- **Giữ nhiều phiên bản vô thời hạn:** làm tăng bề mặt tấn công, chi phí tài nguyên, số cấu hình phải quản lý và độ phức tạp khi trực vận hành.
- **Không có tiêu chí kết thúc hỗ trợ API cũ:** client cũ tiếp tục phụ thuộc vào hợp đồng cũ mà đội dịch vụ không biết.

Để tránh các vấn đề này, mỗi lần phát hành cần có danh sách phiên bản đang hoạt động, chính sách tương thích, ngưỡng rollout, điều kiện rollback và thời điểm loại bỏ bản cũ. Thời gian cùng tồn tại nên đủ để xác minh và chuyển đổi client, nhưng phải có kế hoạch kết thúc rõ ràng.

## 11. Checklist trước, trong và sau rollout

**Trước phát hành**

- [ ] Artifact có release ID và digest bất biến.
- [ ] Cấu hình, secret và quyền truy cập đã được kiểm tra.
- [ ] API, database schema và message tương thích với phiên bản đang chạy.
- [ ] Migration có thứ tự expand–migrate–contract và phương án phục hồi.
- [ ] Health check, smoke test và dashboard theo phiên bản đã sẵn sàng.
- [ ] Ngưỡng dừng, tỷ lệ canary và cách rollback đã được xác định.

**Trong phát hành**

- [ ] Instance mới chỉ nhận traffic sau khi Ready.
- [ ] Tỷ lệ traffic được tăng theo từng nấc có kiểm soát.
- [ ] Metric, log, trace và chỉ số nghiệp vụ được kiểm tra theo release.
- [ ] Khi vượt ngưỡng, pipeline dừng tăng traffic và thực hiện rollback đã định.
- [ ] Instance cũ được drain trước khi dừng.

**Sau phát hành**

- [ ] Smoke test từ góc nhìn client đạt yêu cầu.
- [ ] Không còn lỗi bất thường về latency, error rate, dependency hoặc nghiệp vụ.
- [ ] Traffic thực tế đi đến đúng phiên bản theo chính sách.
- [ ] Các consumer, job nền và client còn dùng hợp đồng cũ đã được kiểm kê.
- [ ] Có bằng chứng readback về phiên bản, cấu hình và kết quả phát hành.
- [ ] Chỉ xóa schema/API cũ khi đã xác nhận hết phụ thuộc.

## Kết luận

Nhiều phiên bản cùng tồn tại là trạng thái bình thường trong một quy trình triển khai có kiểm soát. Nó cho phép hệ thống chuyển đổi dần giữa các bản phát hành, kiểm chứng bản mới bằng lưu lượng thực, hỗ trợ client nâng cấp không đồng thời và giữ đường rollback trong thời gian cần thiết. Để mô hình này an toàn, các phiên bản phải tương thích về API, dữ liệu, message và cấu hình; bộ định tuyến phải chỉ chọn instance khỏe; hệ thống quan sát phải phân biệt được từng release; pipeline phải có tiêu chí rõ ràng để tiếp tục, dừng hoặc quay lui.

Một lần phát hành chỉ thực sự hoàn tất khi phiên bản mới đã phục vụ đúng lưu lượng, kết quả sau phát hành được xác minh và phiên bản cũ được loại bỏ theo kế hoạch mà không làm gián đoạn các phụ thuộc còn lại.

