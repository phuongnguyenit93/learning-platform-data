# Hạ tầng bất biến và hạ tầng thay đổi tại chỗ

Khi một máy chủ hoặc thành phần hạ tầng cần được cập nhật, nhóm vận hành có thể sửa trực tiếp tài nguyên đang chạy hoặc tạo một tài nguyên mới đã mang phiên bản cấu hình cần thiết rồi chuyển hệ thống sang sử dụng tài nguyên đó. Hai cách tiếp cận này thường được gọi là **mutable infrastructure** (hạ tầng thay đổi tại chỗ) và **immutable infrastructure** (hạ tầng bất biến).

Đây là hai cách quản lý vòng đời tài nguyên có ảnh hưởng trực tiếp đến cách tổ chức mã Infrastructure as Code (IaC), cách lập kế hoạch thay đổi, xử lý dữ liệu, kiểm soát sai lệch cấu hình và phục hồi khi triển khai gặp lỗi. Không có mô hình nào phù hợp với mọi thành phần. Điều quan trọng là xác định rõ tài nguyên nào có thể thay thế, dữ liệu nào phải tồn tại lâu dài và cách chuyển đổi an toàn giữa các phiên bản.

## 1. Hạ tầng thay đổi tại chỗ (mutable infrastructure)

Mutable infrastructure là cách vận hành trong đó một tài nguyên hiện có được sửa đổi để đạt cấu hình hoặc phiên bản mới. Tài nguyên thường giữ nguyên định danh và vòng đời tổng thể, trong khi hệ điều hành, phần mềm, gói phụ thuộc hoặc tệp cấu hình bên trong nó được cập nhật.

Ví dụ, một máy chủ ứng dụng đang chạy phiên bản 1.4. Nhóm vận hành kết nối tới máy chủ, nâng cấp runtime, cài phiên bản ứng dụng 1.5, thay đổi tệp cấu hình rồi khởi động lại dịch vụ. Máy chủ vẫn là cùng một máy ảo trước và sau quá trình cập nhật.

Một số cách thay đổi tại chỗ thường gặp:

- Cập nhật gói hệ điều hành hoặc bản vá bảo mật trên máy chủ hiện có.
- Thay đổi cấu hình dịch vụ, biến môi trường hoặc giới hạn tài nguyên.
- Nâng cấp runtime, thư viện hoặc phần mềm đang chạy.
- Điều chỉnh thuộc tính của tài nguyên cloud nếu nền tảng cho phép cập nhật trực tiếp.
- Chạy công cụ quản lý cấu hình để đưa máy chủ hiện tại về cấu hình được khai báo.

### Cách hoạt động

Một quy trình mutable thường có các bước:

1. Xác định máy hoặc tài nguyên cần cập nhật.
2. Kết nối tới tài nguyên hoặc gọi API để thay đổi thuộc tính.
3. Cài đặt phiên bản mới và cập nhật cấu hình.
4. Khởi động lại hoặc tải lại dịch vụ khi cần.
5. Kiểm tra sức khỏe và chức năng sau cập nhật.
6. Ghi nhận phiên bản, thay đổi và kết quả để phục vụ vận hành.

Các thao tác này có thể được tự động hóa bằng tập lệnh, công cụ quản lý cấu hình hoặc pipeline. Tuy nhiên, nếu mỗi máy được sửa theo lịch sử riêng và không có quy trình đồng bộ, hai máy cùng vai trò có thể dần khác nhau.

### Ưu điểm

- **Tận dụng tài nguyên đang có:** không cần tạo toàn bộ máy hoặc môi trường mới cho mỗi thay đổi.
- **Phù hợp với hệ thống khó thay thế:** một số máy chủ lâu đời, thiết bị chuyên dụng hoặc hệ thống phụ thuộc trạng thái cục bộ có thể cần cập nhật tại chỗ.
- **Có thể tiết kiệm chi phí chuyển đổi:** không phải lúc nào cũng cần duy trì đồng thời hai nhóm tài nguyên.
- **Hữu ích cho thay đổi nhỏ:** cập nhật một tham số hoặc bản vá có thể đơn giản hơn việc dựng lại cả môi trường, nếu quy trình được kiểm soát tốt.

### Hạn chế và rủi ro

**Sai lệch cấu hình tích lũy (configuration drift).** Mỗi máy có thể trải qua một chuỗi thao tác khác nhau. Một máy được cập nhật đầy đủ, máy khác bị bỏ sót một gói hoặc giữ lại một tệp cấu hình cũ. Khi đó, các máy cùng vai trò không còn đồng nhất.

**Khó tái tạo lịch sử chính xác.** Nếu thay đổi được thực hiện trực tiếp mà không được ghi lại trong mã hoặc nhật ký, nhóm khó biết một máy đã trải qua những thao tác nào và làm sao dựng lại máy tương tự.

**Rollback phức tạp.** Hạ cấp một gói phần mềm không phải lúc nào cũng đảo ngược được thay đổi. Phiên bản mới có thể đã thay đổi cấu trúc dữ liệu, định dạng tệp hoặc schema cơ sở dữ liệu.

**Gián đoạn dịch vụ.** Cập nhật có thể yêu cầu khởi động lại, dừng tiến trình hoặc thay đổi thư viện đang được sử dụng. Nếu cập nhật trực tiếp máy duy nhất đang phục vụ lưu lượng, người dùng có thể bị ảnh hưởng.

**Tác dụng phụ khó dự đoán.** Một lệnh cài đặt có thể kéo theo thay đổi gói phụ thuộc, dịch vụ nền hoặc cấu hình khác. Nếu thiếu kiểm thử, thay đổi nhỏ có thể tạo ra lỗi ngoài dự kiến.

Mutable infrastructure vẫn có thể được quản lý bằng IaC. Điểm quan trọng là mô tả rõ thuộc tính do IaC sở hữu, tự động hóa thao tác cập nhật và kiểm tra sai lệch. Việc sửa trực tiếp một tài nguyên mà không cập nhật cấu hình quản lý sẽ khiến mã và hạ tầng có nguy cơ không còn thống nhất.

## 2. Hạ tầng bất biến (immutable infrastructure)

Immutable infrastructure là cách tiếp cận trong đó tài nguyên đã được triển khai được xem như một phiên bản hoàn chỉnh. Khi cần thay đổi phần mềm hoặc cấu hình thuộc phạm vi tài nguyên đó, nhóm tạo một phiên bản tài nguyên mới, kiểm tra nó rồi chuyển hệ thống sang sử dụng phiên bản mới. Tài nguyên cũ được giữ lại trong thời gian chuyển đổi và chỉ loại bỏ khi đã đáp ứng điều kiện an toàn.

Ví dụ, thay vì đăng nhập vào máy chủ đang chạy phiên bản 1.4 để nâng cấp lên 1.5, pipeline tạo một image máy chủ mới đã cài ứng dụng 1.5. IaC cấp phát một nhóm máy chủ từ image mới, kiểm tra health check, chuyển lưu lượng qua bộ cân bằng tải rồi thu hồi nhóm máy chủ cũ.

Đơn vị được xem là bất biến có thể là image máy ảo, container image, nhóm máy chủ, một bản triển khai hoặc một cụm tài nguyên. Điều đó phụ thuộc kiến trúc và ranh giới quản lý. Bất biến không nhất thiết có nghĩa toàn bộ hệ thống phải được dựng lại khi một thuộc tính nhỏ thay đổi.

### Cách hoạt động

Một vòng đời immutable điển hình gồm:

1. **Tạo phiên bản:** đóng gói hệ điều hành, runtime, ứng dụng và cấu hình không bí mật thành một image hoặc artifact có phiên bản.
2. **Kiểm tra artifact:** quét lỗ hổng, kiểm thử chức năng, xác minh phụ thuộc và lưu dấu phiên bản.
3. **Lập kế hoạch IaC:** cập nhật cấu hình để tham chiếu phiên bản mới; xem xét tài nguyên sẽ được tạo, thay thế hoặc xóa.
4. **Tạo tài nguyên mới:** cấp phát máy chủ hoặc nhóm dịch vụ từ artifact mới.
5. **Xác minh:** kiểm tra health check, readiness, kết nối phụ thuộc, log và chỉ số vận hành.
6. **Chuyển đổi:** chuyển lưu lượng hoặc vai trò sang tài nguyên mới theo chiến lược triển khai.
7. **Thu hồi:** ngừng nhận yêu cầu trên tài nguyên cũ, chờ xử lý hết kết nối còn lại rồi loại bỏ theo chính sách lưu giữ.

Sơ đồ dưới đây thể hiện một lần thay thế nhóm máy chủ ứng dụng:

~~~mermaid
flowchart TD
    A["Mã nguồn và cấu hình phiên bản mới"] --> B["Build image / artifact có phiên bản"]
    B --> C["Kiểm thử và kiểm tra bảo mật"]
    C --> D["Cập nhật cấu hình IaC"]
    D --> E["Tạo nhóm tài nguyên mới"]
    E --> F["Health check và xác minh"]
    F --> G{"Đạt điều kiện?"}
    G -- "Không" --> H["Dừng chuyển đổi, điều tra lỗi"]
    G -- "Có" --> I["Chuyển lưu lượng sang phiên bản mới"]
    I --> J["Drain kết nối cũ"]
    J --> K["Thu hồi tài nguyên phiên bản cũ"]
~~~

### Ưu điểm

- **Tính nhất quán cao:** các tài nguyên trong cùng một phiên bản được tạo từ một artifact đã xác định.
- **Dễ kiểm tra trước khi phát hành:** image hoặc artifact có thể được kiểm thử trước khi đưa vào môi trường thật.
- **Giảm thay đổi thủ công:** máy đang chạy ít bị chỉnh sửa tùy tiện, nhờ đó hạn chế sai lệch tích lũy.
- **Dễ truy vết phiên bản:** nhóm có thể xác định tài nguyên được tạo từ image, commit hoặc bản phát hành nào.
- **Hỗ trợ chuyển đổi và quay lui:** nếu phiên bản mới chưa được chuyển hoàn toàn hoặc còn phiên bản cũ tương thích, nhóm có thể chuyển lưu lượng trở lại tài nguyên cũ.
- **Phù hợp với tự động hóa:** việc tạo và thay thế tài nguyên có thể tích hợp vào pipeline CI/CD và quy trình IaC.

### Hạn chế và rủi ro

**Cần năng lực tạo tài nguyên mới nhanh chóng.** Nếu image lớn, quá trình khởi tạo chậm hoặc phụ thuộc bên ngoài chưa sẵn sàng, thời gian triển khai có thể tăng.

**Có thể cần thêm tài nguyên tạm thời.** Trong thời gian chuyển đổi, phiên bản cũ và mới cùng tồn tại. Nhóm cần dung lượng dự phòng và có thể chịu chi phí cao hơn trong khoảng thời gian đó.

**Dữ liệu phải được tách khỏi vòng đời máy.** Nếu dữ liệu quan trọng chỉ nằm trên ổ đĩa cục bộ của máy chủ, xóa máy cũ có thể làm mất dữ liệu. Cần lưu dữ liệu ở dịch vụ lưu trữ bền vững hoặc thiết kế cơ chế di chuyển và sao lưu phù hợp.

**Không tự động bảo đảm không downtime.** Nếu ứng dụng không hỗ trợ chạy song song, health check không đầy đủ hoặc cơ sở dữ liệu không tương thích, chuyển đổi tài nguyên vẫn có thể làm gián đoạn dịch vụ.

**Cần quản lý tương thích giữa các phiên bản.** Phiên bản ứng dụng mới có thể yêu cầu schema hoặc API khác. Việc quay lui binary không khôi phục được dữ liệu đã bị biến đổi theo cách không tương thích.

**Quản lý artifact và cấu hình cần kỷ luật.** Nếu pipeline luôn tham chiếu một image tag có thể thay đổi, nhóm có thể không xác định chính xác tài nguyên được tạo từ phiên bản nào. Nên dùng phiên bản bất biến hoặc digest, kiểm soát nguồn gốc và lưu giữ artifact cần thiết cho phục hồi.

## 3. So sánh mutable và immutable

| Tiêu chí | Mutable infrastructure | Immutable infrastructure |
|---|---|---|
| Cách cập nhật | Sửa tài nguyên đang tồn tại | Tạo tài nguyên phiên bản mới rồi thay thế |
| Định danh tài nguyên | Thường được giữ lại | Thường có định danh mới |
| Lịch sử cấu hình | Tích lũy qua các lần chỉnh sửa | Gắn với phiên bản artifact và cấu hình triển khai |
| Nguy cơ drift | Dễ tăng nếu thao tác không đồng nhất | Giảm ở lớp tài nguyên được thay thế theo phiên bản |
| Tài nguyên tạm thời | Thường ít hơn | Có thể cần tài nguyên cũ và mới cùng tồn tại |
| Rollback | Có thể cần đảo ngược từng thay đổi | Có thể chuyển về phiên bản cũ nếu dữ liệu và phụ thuộc tương thích |
| Yêu cầu tự động hóa | Cần kiểm soát thao tác cập nhật | Cần pipeline tạo, kiểm tra và thay thế |
| Dữ liệu bền vững | Có thể nằm trên tài nguyên lâu dài, cần bảo vệ | Phải tách khỏi vòng đời tài nguyên có thể bị thay thế |
| Trường hợp thường gặp | Hệ thống cũ, tài nguyên khó thay thế, thay đổi nhỏ có kiểm soát | Máy chủ ứng dụng, container, nhóm dịch vụ có thể dựng lại |

Sự khác biệt cốt lõi nằm ở cách xử lý thay đổi. Mutable cập nhật một đối tượng đang tồn tại; immutable tạo đối tượng phiên bản mới rồi chuyển hệ thống sang đối tượng đó. Cả hai đều cần mã cấu hình, kiểm soát quyền, kiểm thử và theo dõi vận hành.

## 4. Mối quan hệ giữa immutable infrastructure và Infrastructure as Code

IaC mô tả tài nguyên mong muốn và cách quản lý vòng đời của chúng. Với mutable infrastructure, mã có thể mô tả cấu hình cần áp dụng lên tài nguyên hiện có. Với immutable infrastructure, mã thường tham chiếu một phiên bản image hoặc artifact cụ thể, số lượng bản sao, cấu hình mạng, nhóm đích và điều kiện thay thế.

Ví dụ cấu hình khái quát:

~~~yaml
application:
  release: "2.3.1"
  image: "registry.example.invalid/web@sha256:9f86d081884c7d659a2feaa0c55ad015a3bf4f1b2b0b822cd15d6c15b0f00a08"
  replicas: 3
  health_check:
    path: "/health"
    interval_seconds: 10

deployment:
  strategy: rolling
  max_unavailable: 1
  max_surge: 1
~~~

Đây là ví dụ minh họa về ý định triển khai, không phải cú pháp dùng trực tiếp cho một công cụ cụ thể. Phiên bản image được cố định để mỗi lần tạo tài nguyên có thể xác định rõ artifact sẽ chạy. Các tham số rollout biểu thị mức độ thay thế song song mà nền tảng cần hỗ trợ.

Khi mã thay đổi từ phiên bản 2.3.0 sang 2.3.1, công cụ IaC hoặc hệ thống triển khai sẽ tính toán tài nguyên nào cần cập nhật hay thay thế. Người vận hành cần đọc plan để xác định:

- Tài nguyên nào sẽ được tạo mới?
- Tài nguyên nào sẽ bị thay thế hoặc xóa?
- Có tài nguyên phụ thuộc nào cũng bị ảnh hưởng không?
- Có đủ dung lượng để chạy đồng thời phiên bản cũ và mới không?
- Lưu lượng sẽ được chuyển vào thời điểm nào?
- Có nguy cơ xóa nhầm volume, database hoặc tài nguyên chứa dữ liệu không?

### State trong quá trình thay thế

State giúp công cụ theo dõi tài nguyên logic và tài nguyên thực tế. Khi một máy chủ được thay thế, định danh tài nguyên có thể thay đổi dù địa chỉ logic trong cấu hình vẫn giữ nguyên. Công cụ cần cập nhật state để phản ánh quan hệ mới.

Với một nhóm tài nguyên, quá trình thay thế có thể gồm nhiều bước: tạo máy mới, gắn vào nhóm đích, kiểm tra, chuyển lưu lượng, rồi xóa máy cũ. Trong khoảng thời gian đó, state và hạ tầng cần được quản lý nhất quán. Nếu một bước thất bại, nhóm phải biết tài nguyên nào đã được tạo, tài nguyên nào vẫn phục vụ và có thể tiếp tục hoặc quay lui từ trạng thái nào.

Không chỉnh sửa state thủ công chỉ để làm cho một kế hoạch trông có vẻ sạch hơn. Khi tài nguyên được tạo hoặc thay thế ngoài quy trình, cần dùng cơ chế import, reconcile hoặc thao tác state được công cụ hỗ trợ, sau khi đã xác định chính xác tài nguyên và phạm vi sở hữu.

### Dependency và thứ tự thay thế

Một tài nguyên mới chỉ có thể sẵn sàng khi các phụ thuộc cần thiết đã tồn tại. Ví dụ, máy chủ mới cần subnet, quyền truy cập, secret và kết nối tới cơ sở dữ liệu. Bộ cân bằng tải chỉ nên gửi lưu lượng tới máy chủ đã vượt qua health check.

Khi thay thế, thứ tự xóa cũng quan trọng. Nếu xóa máy chủ cũ trước khi máy mới sẵn sàng, dịch vụ có thể mất năng lực phục vụ. Nếu xóa volume hoặc database quá sớm, dữ liệu có thể mất. Do đó, quan hệ phụ thuộc cần thể hiện cả điều kiện tạo và điều kiện thu hồi tài nguyên.

Một số công cụ có tùy chọn tạo tài nguyên mới trước khi xóa tài nguyên cũ. Cơ chế này hữu ích khi nền tảng cho phép hai tài nguyên cùng tồn tại, nhưng không tự giải quyết việc chuyển dữ liệu, địa chỉ cố định, tên duy nhất hoặc giới hạn quota. Cần kiểm tra kế hoạch và ràng buộc thực tế của từng loại tài nguyên.

## 5. Các chiến lược triển khai khi thay thế tài nguyên

Immutable infrastructure thường kết hợp với một chiến lược rollout. Chiến lược rollout xác định cách chuyển từ phiên bản cũ sang phiên bản mới; nó không đồng nghĩa với khái niệm immutable.

### Recreate

Nhóm dừng hoặc xóa phiên bản cũ rồi tạo phiên bản mới. Cách này đơn giản và có thể phù hợp với môi trường thử nghiệm hoặc dịch vụ chấp nhận được thời gian gián đoạn. Với dịch vụ production, cần đánh giá kỹ khả năng downtime và phục hồi.

### Rolling replacement

Nhóm thay thế từng phần tài nguyên. Ví dụ, một nhóm có bốn máy chủ thì lần lượt loại một máy khỏi nhóm nhận lưu lượng, tạo hoặc kích hoạt máy phiên bản mới, kiểm tra sức khỏe rồi tiếp tục với máy tiếp theo.

Ưu điểm là không cần nhân đôi toàn bộ môi trường trong suốt quá trình. Tuy nhiên, phải duy trì đủ số bản sao sẵn sàng và kiểm soát giới hạn số máy có thể ngừng cùng lúc.

### Blue-green deployment

Nhóm duy trì hai môi trường tương đương: blue đang phục vụ phiên bản cũ và green chạy phiên bản mới. Sau khi kiểm tra green, hệ thống chuyển lưu lượng sang green. Nếu có lỗi và điều kiện dữ liệu cho phép, nhóm có thể chuyển lưu lượng trở lại blue.

Blue-green cần thêm tài nguyên trong thời gian hai môi trường cùng tồn tại. Cũng cần chú ý các thành phần dùng chung như database, queue và storage: đổi hướng lưu lượng dễ hơn nhiều so với đảo ngược một thay đổi dữ liệu không tương thích.

### Canary deployment

Nhóm đưa phiên bản mới tới một phần nhỏ lưu lượng hoặc một nhóm người dùng trước. Nếu chỉ số lỗi, độ trễ và các tín hiệu sức khỏe nằm trong ngưỡng chấp nhận, tỷ lệ lưu lượng được tăng dần. Nếu có dấu hiệu bất thường, nhóm dừng rollout hoặc chuyển về phiên bản cũ.

Canary giảm phạm vi ảnh hưởng của lỗi nhưng đòi hỏi quan sát tốt và khả năng định tuyến lưu lượng. Nó phù hợp khi cần xác minh hành vi phiên bản mới dưới tải thực tế trước khi phát hành rộng.

| Chiến lược | Cách chuyển đổi | Điểm cần chú ý |
|---|---|---|
| Recreate | Dừng phiên bản cũ, sau đó tạo phiên bản mới | Có thể gây downtime |
| Rolling | Thay từng phần tài nguyên | Phải duy trì đủ năng lực phục vụ |
| Blue-green | Chạy song song hai môi trường rồi đổi hướng | Cần dung lượng dự phòng và tương thích dữ liệu |
| Canary | Chuyển dần một phần lưu lượng | Cần metrics, health check và điều kiện dừng rõ ràng |

## 6. Dữ liệu bền vững và tài nguyên có trạng thái

Một nguyên tắc quan trọng khi áp dụng immutable infrastructure là tách vòng đời của compute khỏi vòng đời của dữ liệu.

Máy chủ ứng dụng thường có thể tạo lại từ image. Dữ liệu người dùng, giao dịch, tệp tải lên và trạng thái nghiệp vụ thường cần tồn tại qua nhiều lần thay thế máy chủ. Nếu dữ liệu chỉ nằm trên ổ đĩa cục bộ của máy ứng dụng, việc xóa máy cũ có thể gây mất dữ liệu.

Có thể phân loại sơ bộ:

| Thành phần | Khả năng thay thế | Cách xử lý |
|---|---|---|
| Máy chủ web không lưu dữ liệu cục bộ | Thường cao | Tạo máy mới từ image rồi chuyển lưu lượng |
| Container chạy ứng dụng stateless | Thường cao | Thay container bằng image phiên bản mới |
| Database | Thấp hơn, cần kế hoạch riêng | Sao lưu, replication, migration và chuyển đổi có kiểm soát |
| Volume chứa dữ liệu ứng dụng | Phụ thuộc nền tảng và thiết kế | Tách khỏi vòng đời máy, sao lưu và quản lý attachment |
| Queue hoặc cache | Phụ thuộc yêu cầu lưu giữ | Xác định dữ liệu có thể tái tạo hay cần bảo toàn |

### Database migration và khả năng quay lui

Thay thế máy chủ ứng dụng thường đơn giản hơn thay đổi schema database. Nếu phiên bản mới thêm cột hoặc bảng, phiên bản cũ có thể vẫn hoạt động. Nhưng nếu phiên bản mới xóa cột mà phiên bản cũ cần, việc quay lui ứng dụng có thể thất bại.

Một cách giảm rủi ro là dùng chiến lược **expand and contract**:

1. **Expand:** thêm cấu trúc mới theo cách vẫn tương thích với phiên bản ứng dụng đang chạy.
2. **Migrate:** chuyển dữ liệu hoặc cập nhật ứng dụng để sử dụng cấu trúc mới.
3. **Verify:** xác minh dữ liệu, truy vấn và hành vi của các phiên bản.
4. **Contract:** chỉ loại bỏ cấu trúc cũ sau khi không còn phiên bản nào phụ thuộc vào nó.

Quy trình này cho phép hai phiên bản ứng dụng cùng tồn tại trong giai đoạn chuyển đổi. Tuy nhiên, vẫn cần backup, kiểm thử migration và kế hoạch phục hồi dữ liệu riêng. Việc quay lui ứng dụng không thể thay thế khôi phục database nếu migration đã gây mất hoặc biến đổi dữ liệu không thể đảo ngược.

### Bí mật và cấu hình runtime

Không nên đóng gói mật khẩu, token hoặc khóa riêng vào image. Artifact có thể được lưu trong registry, chia sẻ giữa môi trường hoặc giữ lại để phục hồi; nếu chứa bí mật, phạm vi lộ lọt sẽ mở rộng.

Bí mật nên được cấp lúc runtime từ secret manager hoặc cơ chế quản lý bí mật phù hợp. Các tham số thay đổi theo môi trường như endpoint, tên miền và giới hạn tài nguyên cũng nên được truyền qua cấu hình có kiểm soát. Điều này giúp cùng một artifact được triển khai ở nhiều môi trường mà không phải tạo image chứa thông tin riêng của từng môi trường.

## 7. Lựa chọn mô hình phù hợp

Quyết định nên dựa trên đặc tính tài nguyên, cách ứng dụng lưu trạng thái, yêu cầu sẵn sàng và khả năng tự động hóa.

**Mutable có thể phù hợp khi:**

- Tài nguyên khó thay thế hoặc có trạng thái cục bộ cần giữ nguyên.
- Nền tảng không hỗ trợ tạo bản sao mới dễ dàng.
- Thay đổi nhỏ, có quy trình kiểm thử và ghi nhận rõ ràng.
- Hệ thống cũ có ràng buộc về giấy phép, phần cứng hoặc tích hợp.
- Chi phí hoặc giới hạn quota khiến việc chạy song song phiên bản cũ và mới không khả thi.

**Immutable có thể phù hợp khi:**

- Ứng dụng có thể khởi động từ image hoặc artifact đã đóng gói.
- Dữ liệu được lưu ở hệ thống bền vững độc lập với máy chạy ứng dụng.
- Nhóm cần triển khai thường xuyên và muốn truy vết chính xác phiên bản.
- Có pipeline build, test, scan và phát hành tự động.
- Hệ thống hỗ trợ health check, chuyển lưu lượng và tạo tài nguyên thay thế.

Nhiều kiến trúc thực tế kết hợp cả hai. Nhóm có thể dùng máy chủ ứng dụng immutable, nhưng database được nâng cấp theo quy trình riêng và một số tài nguyên nền tảng được điều chỉnh tại chỗ. Điều quan trọng là ranh giới sở hữu và quy trình thay đổi của từng loại tài nguyên phải rõ ràng.

## 8. Thực hành triển khai immutable an toàn với IaC

Khi tổ chức quy trình thay thế tài nguyên bằng IaC, có thể áp dụng các bước sau:

1. **Xác định ranh giới thay thế.** Quyết định thành phần nào được dựng lại, thành phần nào giữ trạng thái và dữ liệu nào phải tồn tại sau khi thay thế.
2. **Đóng gói phiên bản rõ ràng.** Dùng image hoặc artifact có version/digest cố định; ghi nhận commit, nguồn build và phụ thuộc.
3. **Kiểm thử trước khi triển khai.** Chạy kiểm thử chức năng, tương thích, bảo mật và kiểm tra cấu hình trước khi artifact được dùng trong production.
4. **Quản lý cấu hình bằng mã.** Cập nhật phiên bản mong muốn trong IaC, rà soát diff và plan, đặc biệt là hành động replace hoặc delete.
5. **Kiểm tra phụ thuộc và dung lượng.** Xác minh subnet, quyền, secret, database, quota và năng lực chạy song song phiên bản cũ với mới.
6. **Triển khai theo giai đoạn.** Dùng rolling, blue-green hoặc canary theo khả năng của hệ thống; chỉ chuyển tiếp khi điều kiện sức khỏe đạt yêu cầu.
7. **Theo dõi sau chuyển đổi.** Quan sát tỷ lệ lỗi, độ trễ, throughput, log và tín hiệu nghiệp vụ. Health check thành công ở mức tiến trình chưa đủ chứng minh toàn bộ chức năng hoạt động đúng.
8. **Giữ phương án phục hồi.** Xác định thời gian giữ tài nguyên cũ, cách quay lui lưu lượng và điều kiện khôi phục dữ liệu.
9. **Thu hồi có kiểm soát.** Chỉ xóa tài nguyên cũ sau khi xác nhận không còn lưu lượng, kết nối, dữ liệu hoặc phụ thuộc cần thiết.
10. **Đồng bộ state và tài liệu.** Xác minh state phản ánh tài nguyên mới, ghi nhận phiên bản phát hành và xử lý drift phát sinh trong quá trình triển khai.

### Những điểm cần rà soát trong plan

Trước khi apply một thay đổi có thể thay thế tài nguyên, hãy kiểm tra:

- Có hành động destroy nào nằm ngoài phạm vi dự kiến không?
- Resource nào có định danh mới sau thay thế?
- Có tên, địa chỉ IP hoặc endpoint cần giữ ổn định không?
- Tài nguyên mới có thể cùng tồn tại với tài nguyên cũ không?
- Có nguy cơ xóa volume, snapshot, database hoặc secret không?
- Phụ thuộc nào phải sẵn sàng trước khi chuyển lưu lượng?
- Nếu bước health check thất bại, trạng thái hệ thống sẽ ra sao?
- Nếu pipeline dừng giữa chừng, có thể xác định và tiếp tục từ những tài nguyên đã tạo không?

Plan là cơ sở để dự đoán tác động, nhưng vẫn cần theo dõi kết quả thực tế sau apply. Nếu hạ tầng thay đổi ngoài quy trình trong lúc triển khai, cần quan sát lại và tính toán kế hoạch mới trước khi tiếp tục.

## 9. Ví dụ: thay phiên bản ứng dụng web

Giả sử một ứng dụng web đang chạy trên ba máy chủ phiên bản 2.3.0. Nhóm muốn phát hành phiên bản 2.3.1. Dữ liệu người dùng được lưu trong database dùng chung, còn máy chủ ứng dụng không lưu dữ liệu bền vững cục bộ.

### Cách mutable

1. Chọn từng máy chủ đang chạy phiên bản 2.3.0.
2. Đưa máy ra khỏi nhóm nhận lưu lượng hoặc đánh dấu không nhận kết nối mới.
3. Cập nhật gói ứng dụng lên 2.3.1, thay đổi cấu hình cần thiết và khởi động lại dịch vụ.
4. Chạy health check và kiểm tra log.
5. Đưa máy trở lại nhóm phục vụ rồi tiếp tục với máy tiếp theo.

Cách này có thể giữ nguyên máy chủ và giảm nhu cầu cấp phát thêm tài nguyên. Nhưng nếu các máy được cập nhật không đồng nhất, nhóm có thể kết thúc với một cụm chứa nhiều cấu hình khác nhau. Nếu cập nhật thất bại giữa chừng, phải xác định máy nào đã ở phiên bản mới và máy nào còn ở phiên bản cũ.

### Cách immutable

1. Pipeline tạo image ứng dụng 2.3.1 và kiểm tra artifact.
2. Mã IaC được cập nhật để tham chiếu image mới.
3. Công cụ lập plan cho nhóm máy chủ phiên bản mới và các phụ thuộc liên quan.
4. Nhóm tạo ba máy chủ mới, kết nối chúng tới database và bộ cân bằng tải.
5. Health check, kiểm thử smoke và chỉ số vận hành được xác minh.
6. Bộ cân bằng tải chuyển lưu lượng sang nhóm mới theo chiến lược rolling hoặc blue-green.
7. Nhóm cũ được drain kết nối và giữ trong khoảng thời gian phục hồi đã định.
8. Sau khi xác nhận ổn định, nhóm thu hồi máy chủ cũ và xác minh state.

Cách immutable cần thêm dung lượng tạm thời nhưng cung cấp một phiên bản máy chủ đồng nhất có thể truy vết. Vì database dùng chung, nhóm vẫn phải xác minh ứng dụng 2.3.1 tương thích với schema hiện tại và có thể chạy cùng phiên bản 2.3.0 trong giai đoạn chuyển đổi.

### So sánh tình huống lỗi

| Tình huống | Mutable | Immutable |
|---|---|---|
| Một máy cập nhật thất bại | Máy đó có thể ở trạng thái nửa cũ nửa mới; cần sửa hoặc phục hồi tại chỗ | Nhóm mới có thể không vượt health check; dừng chuyển lưu lượng và giữ nhóm cũ |
| Cần quay lui ứng dụng | Phải cài lại phiên bản cũ hoặc đảo ngược thay đổi | Có thể chuyển lưu lượng về tài nguyên cũ nếu còn tương thích |
| Một máy bị sai cấu hình | Cần phát hiện và đồng bộ lại máy đó | Có thể tạo lại từ artifact và cấu hình đã kiểm chứng |
| Database migration không tương thích | Phiên bản cũ có thể không chạy được sau migration | Chuyển về image cũ cũng có thể thất bại; cần kế hoạch tương thích và phục hồi dữ liệu |

Ví dụ cho thấy immutable giúp kiểm soát phiên bản máy chạy ứng dụng, nhưng không thay thế việc thiết kế tương thích dữ liệu, kiểm thử và quan sát hệ thống.

## 10. Những hiểu lầm thường gặp

**“Immutable nghĩa là không bao giờ thay đổi.”** Hạ tầng vẫn thay đổi khi phát hành phiên bản mới. Điểm khác biệt là thay đổi được thực hiện bằng cách tạo và thay thế đơn vị tài nguyên đã định nghĩa, thay vì tùy tiện chỉnh sửa đơn vị đang chạy.

**“Dùng immutable thì chắc chắn không downtime.”** Khả năng sẵn sàng còn phụ thuộc chiến lược rollout, health check, năng lực dự phòng, định tuyến và tương thích dữ liệu.

**“Có thể xóa máy cũ ngay khi máy mới được tạo.”** Máy mới cần vượt qua điều kiện sẵn sàng, lưu lượng cần được chuyển và kết nối cũ cần được drain. Tài nguyên dữ liệu phải được xử lý riêng.

**“Immutable chỉ áp dụng cho container.”** Cách tiếp cận này có thể áp dụng cho image máy ảo, nhóm máy chủ, cụm ứng dụng hoặc các đơn vị triển khai khác có thể tạo lại.

**“Dùng IaC tự động khiến hạ tầng trở thành immutable.”** IaC có thể cập nhật tại chỗ hoặc thay thế tài nguyên tùy cấu hình, loại resource và hành vi của nền tảng. Người viết phải hiểu vòng đời thực tế thể hiện trong plan.

**“Rollback ứng dụng sẽ hoàn tác mọi thay đổi.”** Việc quay về binary cũ không tự đảo ngược database migration, dữ liệu đã ghi hoặc thay đổi ở hệ thống phụ thuộc.

## 11. Câu hỏi tự kiểm tra

Khi xem xét một hệ thống hoặc một plan IaC có thay thế tài nguyên, hãy thử trả lời:

- Thành phần nào đang được cập nhật tại chỗ và thành phần nào được tạo mới?
- Ranh giới của một đơn vị immutable là máy ảo, image, container, nhóm máy chủ hay toàn bộ môi trường?
- Dữ liệu nào tồn tại lâu hơn máy chủ và được lưu ở đâu?
- Image hoặc artifact có phiên bản cố định và có thể truy vết về nguồn build không?
- Có thể chạy phiên bản cũ và mới đồng thời không? Những API hoặc schema nào phải tương thích?
- Plan sẽ tạo, thay thế và xóa những resource nào?
- Phụ thuộc nào cần sẵn sàng trước khi chuyển lưu lượng?
- Health check và chỉ số nào quyết định có tiếp tục rollout không?
- Nếu phiên bản mới lỗi, nhóm có thể chuyển lưu lượng về phiên bản cũ không?
- Khi nào tài nguyên cũ được thu hồi và ai xác minh dữ liệu đã an toàn?

Nếu trả lời được các câu hỏi này, người học có thể đánh giá cách một công cụ IaC quản lý thay đổi tại chỗ và thay thế tài nguyên. Đây là nền tảng để thiết kế quy trình triển khai nhất quán, kiểm soát state và giảm rủi ro khi thay đổi hạ tầng.

