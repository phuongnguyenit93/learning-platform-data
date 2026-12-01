# Classification và retention

Trong chương **Mối liên hệ** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, hai quyết định cần đi cùng nhau là **phân loại dữ liệu (classification)** và **xác định thời hạn lưu giữ (retention)**. Phân loại trả lời *“Dữ liệu này có thể gây tác động gì nếu bị lộ, sửa sai hoặc không dùng được?”*; retention trả lời *“Dữ liệu còn phải hoặc còn được giữ để phục vụ mục đích nào, đến khi nào và phải xử lý ra sao khi hết thời hạn?”*

Hai quyết định có quan hệ chặt chẽ nhưng không thay thế nhau. Dữ liệu có mức tác động cao thường cần kiểm soát chặt hơn trong thời gian lưu và khi xóa, **không mặc nhiên có thời hạn lưu ngắn hơn**. Ngược lại, dữ liệu công khai không được phép tồn tại vô thời hạn nếu mục đích xử lý đã kết thúc hoặc chính sách yêu cầu dọn dẹp.

Đây là điểm nối giữa các hoạt động của module: kiểm kê tài sản dữ liệu, gắn nhãn nhạy cảm, xác định mục đích sử dụng và phạm vi chia sẻ, giảm trường thu thập, masking, hạn chế truy cập, xây dựng retention, xóa dữ liệu, bảo vệ log, bản sao, dữ liệu kiểm thử trong toàn bộ vòng đời.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt nhãn classification với quy tắc retention, thời điểm bắt đầu tính hạn giữ và lịch xóa.
2. Giải thích tại sao một nhãn nhạy cảm không tự xác định số ngày/tháng/năm phải lưu.
3. Thiết kế chính sách lưu giữ dựa trên **mục đích, nghĩa vụ áp dụng, mức tác động và loại bản sao**.
4. Ánh xạ nhãn phân loại thành biện pháp kiểm soát trong trạng thái lưu trữ chủ động, lưu trữ hạn chế và tiêu hủy.
5. Tổ chức xóa hoặc chuyển đổi dữ liệu hết mục đích tại kho chính, log, cache, export, backup, môi trường test và bên nhận dữ liệu.
6. Mô tả chứng cứ kiểm tra chính sách đã được thực thi, cùng cách xử lý ngoại lệ giữ lại có căn cứ.

## 2. Hai trục quản trị khác nhau

**Classification** là việc đánh giá dữ liệu trong bối cảnh sử dụng: ai có quyền tiếp cận, hậu quả khi mất tính bí mật (**C**), toàn vẹn (**I**), sẵn sàng (**A**) nghiêm trọng tới đâu, và biện pháp bảo vệ nào cần áp dụng. Tổ chức có thể dùng mức “Công khai”, “Nội bộ”, “Mật”, “Hạn chế nghiêm ngặt” hoặc một bộ nhãn khác được định nghĩa trong chính sách.

**Retention** là khoảng thời gian và điều kiện dữ liệu được duy trì dưới một hình thức nhất định. Chính sách retention phải chỉ rõ thời điểm bắt đầu tính, sự kiện kết thúc mục đích, khoảng thời gian lưu, giới hạn quyền sử dụng, hành động khi hết hạn, ngoại lệ và cách kiểm chứng kết quả.

| Câu hỏi quản trị | Classification | Retention |
|---|---|---|
| Điều gì quyết định? | Hậu quả sự cố và nghĩa vụ bảo vệ | Mục đích còn hiệu lực, nghĩa vụ giữ lại và thời điểm kết thúc |
| Đơn vị xem xét | Trường, hồ sơ, tập dữ liệu, báo cáo, luồng hoặc bản sao | Loại hồ sơ, phiên bản, bản ghi, sự kiện hoặc bộ dữ liệu theo mục đích |
| Kết quả | Nhãn, điểm tác động C/I/A, yêu cầu xử lý | Mốc bắt đầu, điều kiện hết hạn, thời hạn và hành động xử lý |
| Cần kiểm tra khi nào? | Khi nội dung, quy mô, liên kết hoặc người nhận thay đổi | Khi mục đích, căn cứ giữ lại, quy trình nghiệp vụ hoặc thời hạn thay đổi |
| Ví dụ | Danh sách số điện thoại khách hàng cần quyền truy cập giới hạn | Giữ số điện thoại đủ thời gian hoàn tất giao hàng và xử lý yêu cầu hợp lệ |

Hai trục liên kết ở **quyết định kiểm soát**: nếu một bản sao chứa dữ liệu nhạy cảm được lưu sáu tháng, bản sao đó vẫn cần bảo vệ tương xứng suốt sáu tháng, kể cả khi ít được truy cập. Khi kết thúc mục đích, nhãn giúp xác định cách xử lý an toàn và mức độ nghiêm ngặt của bằng chứng xóa.

### 2.1. Ba nhầm lẫn thường gặp

- **“Dữ liệu nhạy cảm thì luôn xóa sau 30 ngày.”** Không có thời hạn chung như vậy. Một số hồ sơ phải được giữ vì nghĩa vụ áp dụng, trong khi nhiều trường nhạy cảm có thể được xóa sớm hơn.
- **“Dữ liệu công khai nên lưu mãi cũng được.”** Quyền xem công khai không giải quyết câu hỏi dữ liệu còn cần tồn tại bao lâu, ai được sửa và có nghĩa vụ phải gỡ bỏ hay không.
- **“Có mã hóa nên không cần retention.”** Mã hóa hạn chế truy cập trái phép, nhưng dữ liệu và khóa vẫn tồn tại. Thời gian giữ càng dài thì phạm vi bản sao và các lần truy cập có thể tăng; cần lịch xóa hoặc hết hạn rõ ràng.

## 3. Mối quan hệ giữa mức tác động, mục đích và thời hạn lưu

Trong thực hành, có thể hình dung quyết định xử lý dữ liệu bằng ba nhóm đầu vào:

1. **Impact:** mức hậu quả nếu dữ liệu bị lộ, sửa sai, mất hoặc không dùng được; xét C, I, A riêng biệt.
2. **Purpose and obligation:** mục đích xử lý có căn cứ, nghĩa vụ hợp đồng/pháp lý, nhu cầu duy trì bằng chứng và các giới hạn sử dụng.
3. **Lifecycle:** dữ liệu đang được sử dụng, đang lưu trữ hạn chế, được khử định danh, đã đến hạn xóa hay nằm trong backup chờ hết chu kỳ.

Chính sách **giữ bao lâu** xuất phát trước hết từ nhóm thứ hai và sự kiện nghiệp vụ thuộc nhóm thứ ba. Kết quả classification từ nhóm thứ nhất quyết định mức bảo vệ thích hợp cho khoảng thời gian lưu giữ đã được chấp thuận.

Một cách ghi nhớ hữu ích:

> **Nhãn phân loại xác định “bảo vệ thế nào”; retention xác định “giữ vì sao, trong bao lâu và kết thúc ra sao”.** Cả hai phải áp dụng lên đúng tài sản và đúng mục đích.

Không nên áp dụng một nhãn hoặc một thời hạn cho toàn bộ hệ thống khi các trường dữ liệu có mục đích và tác động khác nhau. Cùng một bản ghi đơn hàng có thể chứa mã giao dịch cần đối soát lâu hơn, địa chỉ giao hàng chỉ cần trong một khoảng ngắn, và ghi chú giao hàng cần xóa sớm vì không còn giá trị sau khi hoàn thành đơn.

### 3.1. Retention không phải quyền tiếp tục dùng cho mọi mục đích

Một dữ liệu có thể phải giữ để đáp ứng nghĩa vụ lưu hồ sơ nhưng **không còn được phép dùng cho quảng cáo, phân tích hành vi hay hỗ trợ thường ngày**. Trong trường hợp đó:

- Kết thúc quyền truy cập và luồng xử lý của mục đích ban đầu.
- Giữ phần dữ liệu tối thiểu cần cho nghĩa vụ còn hiệu lực.
- Chuyển sang phạm vi lưu trữ hạn chế hoặc trạng thái “chỉ được truy xuất theo căn cứ”.
- Xóa khi căn cứ cuối cùng kết thúc, trừ ngoại lệ mới được phê duyệt hợp lệ.

Điều này gắn retention với **purpose limitation**: lý do giữ lại không tự động mở rộng quyền sử dụng.

### 3.2. Retention dài hay ngắn có thể thay đổi mức phơi nhiễm

Thời gian lưu dài hơn làm tăng khoảng thời gian dữ liệu có thể bị truy cập hoặc sao chép, và có thể làm tăng lượng dữ liệu tích lũy. Vì vậy, quá trình đánh giá classification cần xem xét **quy mô và thời gian bao phủ**. Tuy nhiên, retention dài không đồng nghĩa phải đổi nhãn lên mức cao nhất; cần đánh giá hậu quả trong ngữ cảnh mới.

Ví dụ: giữ hồ sơ mua hàng của 10 năm có thể tạo khả năng suy ra hành vi chi tiết hơn so với hồ sơ của một tuần. Mức tác động của **tập tích lũy** có thể cao hơn một giao dịch lẻ. Chính sách retention và classification vì vậy cần được rà soát khi số lượng dữ liệu tăng hoặc các kho được ghép lại.

## 4. Cách xây dựng chính sách retention có căn cứ

Một chính sách tốt không chỉ là con số “90 ngày”. Với từng nhóm dữ liệu, cần xác định ít nhất:

| Thuộc tính | Câu hỏi phải trả lời |
|---|---|
| **Đối tượng** | Dữ liệu nào: trường, hồ sơ, file, tập backup hay log? |
| **Chủ sở hữu** | Ai chịu trách nhiệm quyết định mục đích và phê duyệt thời hạn? |
| **Classification** | Mức C/I/A và nhãn tổng hợp đang áp dụng là gì? |
| **Mục đích** | Dữ liệu được giữ để hoàn tất hoạt động nào? |
| **Căn cứ giữ lại** | Nhu cầu nghiệp vụ hợp lệ, nghĩa vụ pháp lý, hợp đồng hoặc yêu cầu bảo tồn nào? |
| **Mốc bắt đầu (trigger)** | Tính từ lúc thu thập, hoàn thành giao dịch, đóng yêu cầu hay kết thúc hợp đồng? |
| **Thời lượng / điều kiện** | Giữ đến mốc nào, hoặc đến khi sự kiện nào xảy ra? |
| **Trạng thái sau mục đích chính** | Xóa, ẩn khỏi luồng vận hành, lưu trữ hạn chế, tổng hợp hay ẩn danh được kiểm chứng? |
| **Bản sao và bên nhận** | Chính sách có được áp dụng cho log, export, backup, cache, test và đối tác không? |
| **Ngoại lệ** | Ai được tạm hoãn xóa, vì lý do gì, phạm vi nào và khi nào rà soát? |
| **Bằng chứng** | Hệ thống chứng minh đã chuyển trạng thái/xóa đúng hạn bằng cách nào? |

**Không tự đặt ra thời hạn pháp lý** từ tên loại dữ liệu. Nếu cần lưu theo luật hoặc hợp đồng, phải tra cứu và ghi nhận quy định thực sự áp dụng cho phạm vi, khu vực pháp lý và thời điểm tương ứng. Ví dụ về “30 ngày”, “90 ngày” hoặc “24 tháng” dưới đây chỉ dùng để minh họa cơ chế thiết kế, không phải yêu cầu bắt buộc tại Việt Nam hay bất kỳ nơi nào.

### 4.1. Xác định đúng thời điểm bắt đầu tính hạn giữ

Một nguồn lỗi lớn là dùng thời điểm kỹ thuật không tương ứng với nghiệp vụ. Ví dụ:

| Dữ liệu | Mốc bắt đầu có thể phù hợp | Mốc dễ gây sai |
|---|---|---|
| Phiên đăng nhập | Thời điểm kết thúc phiên hoặc thời điểm sự kiện phát sinh | Ngày người dùng lần cuối mở trang bất kỳ |
| Ticket hỗ trợ | Thời điểm ticket được đóng và hết điều kiện xử lý tiếp | Thời điểm ticket được tạo nếu thời gian giải quyết biến thiên |
| Hồ sơ giao hàng | Thời điểm đơn hoàn tất/hết giai đoạn cần hỗ trợ có căn cứ | Mỗi lần nhân viên sửa chú thích làm mốc giữ tự kéo dài |
| Dữ liệu thử nghiệm | Ngày tạo tập dữ liệu và kết thúc đợt kiểm thử | Ngày máy chủ cuối cùng được khởi động lại |
| Log chẩn đoán | Thời điểm sinh sự kiện | Thời điểm công cụ thu thập lại log sau khi chuyển vùng |

Nếu dùng cột **updated_at** làm mốc hết hạn cho mọi loại hồ sơ, một cập nhật không liên quan có thể kéo dài thời gian giữ vô hạn. Thay vào đó, lưu **retention_start_at** hoặc **expire_at** được xác lập theo đúng sự kiện nghiệp vụ.

### 4.2. Nhiều mục đích, nhiều hạn giữ

Một dữ liệu có thể phục vụ đồng thời xử lý giao dịch, hỗ trợ khách hàng và lưu chứng từ. Không nên áp dụng máy móc hạn dài nhất của một mục đích cho **tất cả** trường và **tất cả** quyền sử dụng.

Cách xử lý:

1. Ghi mỗi mục đích cùng nhóm trường thật sự cần và căn cứ tương ứng.
2. Khi một mục đích kết thúc, thu hồi quyền sử dụng theo mục đích đó ngay cả khi dữ liệu còn phải được giữ cho mục đích khác.
3. Tách hoặc giảm trường ở phần lưu lâu; không giữ nguyên payload đầy đủ chỉ vì cần một vài giá trị đối soát.
4. Xóa hoặc ẩn danh phần không còn mục đích và không thuộc nghĩa vụ giữ lại.
5. Khi căn cứ cuối cùng kết thúc, thực hiện xử lý cuối vòng đời theo chính sách.

Ví dụ, cùng một đơn hàng: hệ thống đối soát có thể cần mã giao dịch, tổng tiền và chứng từ trong một thời hạn đã xác minh, nhưng không cần lưu ghi chú giao hàng chứa chỉ dẫn liên hệ cá nhân suốt thời hạn đó.

## 5. Ánh xạ classification sang kiểm soát trong thời gian lưu giữ

Bảng dưới đây minh họa cách **mức tác động** tác động lên biện pháp xử lý. Các mức T0–T3 là nhãn giả định để luyện tập, **không phải chuẩn phân loại phổ quát**. Tổ chức cần thay bằng bộ nhãn đã phê duyệt và giữ lại đánh giá riêng C/I/A.

| Nhãn minh họa | Trong thời gian sử dụng | Khi chuyển lưu trữ hạn chế | Khi đến hạn xóa / hủy |
|---|---|---|---|
| **T0 — Công khai** | Được xem theo phạm vi công bố; quyền sửa vẫn được kiểm soát | Giữ bản xuất có nguồn gốc và phiên bản rõ | Gỡ hoặc xóa các bản không còn mục đích theo lịch |
| **T1 — Nội bộ** | Chỉ chia sẻ trong nhóm nghiệp vụ có nhu cầu | Giới hạn tài khoản truy cập, đóng quyền sửa không cần thiết | Xóa và ghi trạng thái hoàn tất phù hợp mức kiểm soát |
| **T2 — Mật** | Phân quyền theo vai trò, giảm trường hiển thị, masking phù hợp, mã hóa | Tách khỏi môi trường truy cập hằng ngày, ghi nhận truy xuất | Xóa theo lịch có giám sát; xử lý cả bản sao và thông báo hệ thống nhận |
| **T3 — Hạn chế nghiêm ngặt** | Quyền tối thiểu, hạn chế xuất hàng loạt, bảo vệ khóa và audit | Truy cập theo phê duyệt, theo dõi ngoại lệ, giới hạn nơi lưu/bên nhận | Thực thi có kiểm soát, xác minh phạm vi và bằng chứng xóa; chú ý khóa, snapshot và restore |

Bảng này chỉ quyết định **mức độ chặt của kiểm soát**. Không có cột “T3 = 7 ngày” vì một công thức như vậy sẽ vô tình biến nhãn an ninh thành quy tắc pháp lý hoặc nghiệp vụ.

### 5.1. Tác động của C, I và A có thể dẫn đến kiểm soát khác nhau

- Nếu **C cao**, cần hạn chế số người đọc, trường được xuất, nơi lưu và đường dẫn sao chép; giảm dữ liệu sống càng sớm càng tốt khi mục đích kết thúc.
- Nếu **I cao**, cần bảo vệ tính chính xác trong suốt hạn giữ: bản ghi đối soát, chữ ký, phiên bản, lịch sử thay đổi cần thiết và cơ chế phát hiện sửa trái phép.
- Nếu **A cao**, có thể phải thiết kế backup, khả năng phục hồi hoặc bản sao có kiểm soát để đáp ứng nghiệp vụ. Nhưng **backup phục hồi hệ thống** và **lưu hồ sơ lâu dài** là hai mục đích khác nhau, cần quy tắc riêng.

Ví dụ: bảng tỷ giá đã công khai có C thấp nhưng I cao; dữ liệu có thể được đọc rộng rãi trong suốt thời gian công bố, trong khi chỉ nhóm có thẩm quyền mới được sửa. Ngược lại, mã xác thực nhạy cảm có C rất cao nhưng thường chỉ cần tồn tại ngắn theo mục đích phiên/giao dịch.

## 6. Vòng đời tích hợp classification và retention

~~~mermaid
flowchart TD
  A["Kiểm kê dữ liệu, mục đích và bản sao"] --> B["Đánh giá tác động C / I / A và gắn nhãn"]
  B --> C["Xác định thời hạn theo mục đích / nghĩa vụ"]
  C --> D["Thu thập tối thiểu và sử dụng có kiểm soát"]
  D --> E{"Mục đích sử dụng hiện tại còn hiệu lực?"}
  E -->|Có| D
  E -->|Không| F{"Có căn cứ giữ lại khác hoặc yêu cầu bảo tồn hợp lệ?"}
  F -->|Có| G["Giảm trường, thu hồi quyền, lưu trữ hạn chế"]
  G --> H["Rà soát căn cứ và ngày hết hạn"]
  H --> F
  F -->|Không| I["Xóa / ẩn danh được kiểm chứng / hết hạn bản sao"]
  I --> J["Lưu bằng chứng tối thiểu và xác minh kết quả"]
  J --> K["Rà soát nhãn và chính sách khi thay đổi"]
  K --> A
~~~

Vòng đời có thể chia thành năm trạng thái nghiệp vụ:

**1. Khởi tạo hoặc thu thập.** Kiểm tra mục đích, loại trường và nhãn dự kiến trước khi nhận dữ liệu. Hạn chế thu thập là biện pháp hiệu quả nhất để tránh có dữ liệu không cần xóa về sau.

**2. Sử dụng chủ động (active).** Dữ liệu phục vụ mục đích hợp lệ. Phạm vi truy cập theo vai trò và tác vụ; nếu UI chỉ cần bốn số cuối điện thoại, đừng gửi toàn bộ số từ API. Chặn thông tin không cần thiết vào log và hệ thống phân tích.

**3. Kết thúc mục đích chính.** Khi đơn hàng hoàn thành, ticket đóng hoặc hợp đồng kết thúc, đánh giá các mục đích còn lại. Có thể tắt luồng quảng cáo, xóa dữ liệu giao hàng chi tiết nhưng giữ phần chứng từ tối thiểu được yêu cầu.

**4. Lưu trữ hạn chế (restricted/archive).** Nếu có nghĩa vụ hoặc mục đích còn hiệu lực, dữ liệu được đưa vào vùng chỉ truy cập theo căn cứ còn lại, thường giảm trường, giảm người dùng và ghi nhận truy xuất. Việc chuyển từ active sang archive **không tự làm dữ liệu trở thành ít nhạy cảm hơn**.

**5. Kết thúc vòng đời.** Khi không còn căn cứ hợp lệ, xóa khỏi các kho còn nằm trong phạm vi quản lý hoặc chuyển đổi để loại bỏ khả năng nhận diện theo tiêu chí đã kiểm chứng. Theo dõi việc hết hạn của bản sao và kiểm tra dữ liệu đã xóa không xuất hiện trở lại sau restore.

Trong mọi trạng thái, nếu phạm vi người nhận, dung lượng dữ liệu hoặc khả năng liên kết thay đổi, classification cần được xem xét lại. Nếu mục đích xử lý hoặc nghĩa vụ thay đổi, retention cần được xem xét lại.

## 7. Ví dụ xuyên suốt: nền tảng bán hàng

Giả sử một hệ thống bán hàng thu thập thông tin đơn hàng, địa chỉ giao, tương tác hỗ trợ, sự kiện chẩn đoán và có bản sao lưu. Nhãn T0–T3 và thời hạn bên dưới **hoàn toàn là giả định để minh họa thiết kế**, không phải đề xuất thời hạn pháp lý.

| Tài sản | Nhãn giả định | Mục đích và trigger | Thời hạn ví dụ | Khi hết hạn |
|---|---|---|---|---|
| Địa chỉ giao hàng của đơn đã hoàn thành | T2 | Giao hàng, xử lý vấn đề phát sinh; tính từ khi hoàn thành và kết thúc khoảng hỗ trợ | 30 ngày sau mốc nghiệp vụ được phê duyệt | Xóa chi tiết địa chỉ khi không còn căn cứ khác; giữ chứng từ tối thiểu nếu có căn cứ |
| Ghi chú người nhận dùng một lần | T2 | Hướng dẫn giao đơn hiện tại; tính từ khi xác nhận giao thành công | 7 ngày | Xóa trường ghi chú và cache/bản xuất liên quan |
| Hồ sơ ticket hỗ trợ | T2 | Xử lý và kiểm tra yêu cầu; tính từ lúc đóng ticket | 90 ngày | Xóa hoặc tách dữ liệu không còn cần, xử lý tệp đính kèm |
| Hồ sơ chứng từ, đối soát giao dịch | T2–T3 tùy quy mô và tác động | Bằng chứng tài chính; tính từ mốc theo quy tắc đã xác minh | 24 tháng trong bài tập minh họa | Chỉ giữ trường bắt buộc; xóa khi nghĩa vụ đã kết thúc |
| Log chẩn đoán đã loại bỏ payload nhạy cảm | T1–T2 tùy nội dung | Điều tra lỗi; tính từ thời điểm sinh sự kiện | 14 ngày | Hết hạn trên hệ thống lưu log và bản sao theo chính sách |
| Backup định kỳ của cơ sở dữ liệu | Theo tác động của dữ liệu nguồn, ví dụ T3 | Phục hồi sau sự cố; tính từ thời điểm tạo backup | Chu kỳ quay vòng 21 ngày | Hủy bản backup hết chu kỳ, bảo vệ khóa và khả năng restore |

Các thời hạn trong bảng không phải “mức phù hợp sẵn có” để đưa vào sản phẩm. Một tổ chức thực tế phải phê duyệt từng thời hạn dựa trên mục đích, nghĩa vụ và hệ thống có liên quan. Cùng một bản sao lưu chứa dữ liệu đã gần hết hạn, quy tắc restore và chu kỳ backup phải được thiết kế để **không kích hoạt lại dữ liệu đã xóa**.

### 7.1. Phân tích một bản ghi đơn hàng

Giả sử một dòng đơn hàng chứa:

~~~text
order_id:          ORD-58231
customer_ref:      CUS-30812
recipient_name:    Nguyễn A
recipient_phone:   09xxxxxxxx
shipping_address:  [địa chỉ giao hàng]
delivery_note:     [hướng dẫn liên hệ người nhận]
total_amount:      850000
delivered_at:      2026-10-01T10:00:00Z
~~~

Hệ thống không nên giữ nguyên toàn bộ bản ghi chỉ vì mã đơn và tổng tiền còn cần đối soát. Sau khi giai đoạn giao hàng kết thúc:

1. Xác minh phần dữ liệu nào còn cần cho hỗ trợ hoặc giải quyết yêu cầu hợp lệ.
2. Xóa sớm trường **delivery_note** nếu không còn mục đích.
3. Đến thời hạn đã duyệt, xóa hoặc tách thông tin nhận hàng và liên hệ.
4. Lưu riêng thông tin đối soát tối thiểu còn có căn cứ; áp dụng nhãn theo tác động của phần giữ lại.
5. Kiểm tra index tìm kiếm, cache, dữ liệu xuất, log và kho phân tích có còn lưu các trường bị xóa không.

**Sai lầm phổ biến:** dùng một giá trị **retain_until** duy nhất cho cả hàng trong khi các cột có mục đích và thời hạn khác nhau. Có thể dùng thiết kế tách bảng, tách dữ liệu chi tiết hoặc tách chính sách theo nhóm trường để thực thi xóa đúng phạm vi.

### 7.2. Retention và masking trên màn hình hỗ trợ

Một nhân viên có thể được quyền tìm đơn đang giao nhưng chỉ cần thấy số điện thoại che bớt và địa chỉ phục vụ tác vụ hiện tại. Khi đơn kết thúc, giao diện không nên tiếp tục trả dữ liệu liên hệ đầy đủ chỉ vì hồ sơ được giữ cho đối soát.

Các quyết định tương ứng:

- **Classification:** chỉ định ai được đọc thông tin nào.
- **Minimization:** giới hạn các trường API trả về, tránh thu thập payload dư thừa.
- **Masking:** che giá trị trên màn hình trong giai đoạn được phép sử dụng.
- **Retention:** tắt mục đích sử dụng, rút quyền truy cập, giảm trường lưu và xóa đúng hạn.

Masking **không phải xóa**, và mã hóa **không phải kết thúc thời hạn lưu**. Nếu cơ sở dữ liệu vẫn giữ giá trị gốc, vẫn phải có chính sách áp dụng cho giá trị đó.

## 8. Phân loại và retention đối với log, bản sao, backup, test

Phạm vi retention thường thất bại vì chỉ được triển khai trong bảng dữ liệu sản xuất. Trên thực tế, cùng một thông tin có thể tồn tại ở những nơi khác nhau với mục đích khác nhau.

### 8.1. Log và telemetry

Log phục vụ quan sát, xử lý lỗi hoặc điều tra cần thời hạn riêng. Nguyên tắc đầu tiên là **không ghi bí mật và dữ liệu cá nhân không cần thiết ngay từ nguồn**. Những thông tin thường phải lọc gồm token, mật khẩu, cookie phiên, payload chứa địa chỉ hoặc thông tin thanh toán.

Ví dụ:

~~~text
Không phù hợp:
ERROR deliver failed request={"customer":"...","phone":"...","token":"..."}

Tốt hơn:
ERROR deliver failed order_ref=ORD-58231 error_code=ADDRESS_VALIDATION
~~~

Log trong ví dụ tốt hơn vẫn có thể liên kết với đơn hàng qua **order_ref**, vì vậy cần phân loại theo ngữ cảnh và giới hạn người có quyền tra cứu. Nếu log chứa giá trị T3 do lỗi ứng dụng, không thể coi đó là log T1 chỉ vì tên thư mục là *logs*. Cần xử lý sự cố ghi nhầm, kiểm soát bản tồn tại và sửa nguồn phát sinh.

Log được xóa theo **thời điểm sinh sự kiện** hoặc trigger phù hợp, không phải khi hệ thống index lại dữ liệu. Chính sách cần áp dụng cho mọi tier của log: thu thập, tìm kiếm nóng, lưu trữ lạnh và bản sao.

### 8.2. Cache, export và báo cáo

- **Cache:** đặt TTL theo mục đích cache và yêu cầu bảo mật. Khi dữ liệu nguồn đến hạn xóa hoặc bị thu hồi quyền truy cập, cần có cơ chế invalidation phù hợp, không mặc định chờ toàn bộ TTL.
- **File export:** file CSV, PDF, bảng tính trích từ dữ liệu mật phải có nhãn và lịch hết hạn độc lập. Quyền tải xuống, nơi lưu và việc chia sẻ file đều nằm trong phạm vi quản trị.
- **Báo cáo tổng hợp:** chỉ hạ nhãn hoặc kéo dài retention nếu đã xác minh không còn khả năng nhận diện hoặc suy ngược đáng kể trong bối cảnh. Một bảng nhóm nhỏ vẫn có thể tiết lộ cá nhân.
- **Dữ liệu bên thứ ba:** chính sách cần ghi nhận bên nhận, mục đích chia sẻ, hạn lưu và cách yêu cầu xử lý khi hết hạn trong phạm vi thỏa thuận và nghĩa vụ áp dụng.

### 8.3. Backup và snapshot

Backup thường chứa nhiều loại dữ liệu và số lượng bản ghi lớn, do đó có thể có tác động cao dù được mã hóa. **Mục đích của backup là phục hồi**, không phải tạo kho dữ liệu mới để phân tích hay test.

Để liên kết retention của bản ghi với chu kỳ backup:

1. Xác định thời gian backup tồn tại, chính sách quay vòng và quyền truy cập.
2. Bảo vệ backup tương xứng với dữ liệu nguồn; mã hóa, quản lý khóa, giới hạn tải xuống và restore.
3. Nếu không thể xóa một bản ghi khỏi bản backup bất biến, ghi rõ biện pháp giới hạn sử dụng và thời điểm bản backup tự hết hạn. Đánh giá tính phù hợp với nghĩa vụ xóa áp dụng trong từng ngữ cảnh.
4. Giữ dấu vết hoặc tập sự kiện xóa cần thiết ở mức tối thiểu để sau khi **restore**, hệ thống tái áp dụng những lệnh xóa, thu hồi hoặc masking đã có.
5. Kiểm tra định kỳ kịch bản khôi phục: bản ghi đã hết hạn có tái xuất hiện trong ứng dụng, tìm kiếm, cache hoặc export không?

**Không mặc định rằng backup được miễn mọi nghĩa vụ xóa.** Cách xử lý phụ thuộc loại backup, tính bất biến, căn cứ lưu, khả năng tách bản ghi và quy định áp dụng. Xóa khóa mã hóa cũng chỉ tạo thành biện pháp tiêu hủy phù hợp khi đã đánh giá đầy đủ về bản sao khóa, thuật toán, khả năng khôi phục và yêu cầu liên quan.

### 8.4. Dữ liệu kiểm thử và phát triển

Không nên chuyển bản production T2/T3 nguyên vẹn sang test chỉ vì “giữ vài ngày”. Dù retention ngắn, một môi trường yếu bảo vệ vẫn tạo ra tác động lớn khi lộ dữ liệu. Ưu tiên dữ liệu giả lập hoặc tổng hợp, và chỉ dùng dữ liệu thực nếu có mục đích, phê duyệt và kiểm soát tương xứng.

Với mỗi bộ dữ liệu test cần ghi ngày tạo, chủ sở hữu, phạm vi hệ thống sử dụng, nhãn, ngày tự hết hạn và người chịu trách nhiệm xóa. Khi hoàn tất thử nghiệm, xóa các snapshot, tệp tải về, log và ảnh chụp môi trường liên quan.

### 8.5. Ẩn danh và giả danh

- **Giả danh (pseudonymization)** thay định danh trực tiếp bằng mã, nhưng có thể còn bảng ánh xạ hoặc khả năng liên kết. Dữ liệu vẫn cần classification và retention phù hợp.
- **Ẩn danh thực chất (anonymization)** đòi hỏi kiểm chứng khả năng tái nhận diện trong ngữ cảnh, kể cả liên kết với nguồn ngoài. Sau chuyển đổi, tập dữ liệu đầu ra cần được **đánh giá lại**, không chỉ tự động đổi nhãn.
- **Tổng hợp** có thể giảm độ nhạy cảm nhưng nếu ô dữ liệu quá nhỏ vẫn có thể tiết lộ một người. Retention của báo cáo đầu ra cần được quyết định theo mục đích riêng.

Không coi việc thay tên bằng hash là bằng chứng dữ liệu đã vô danh.

## 9. Xử lý ngoại lệ giữ lại: legal hold và nhu cầu điều tra

Đôi khi dữ liệu đã đến hạn xóa theo lịch nhưng phải bảo tồn vì một yêu cầu pháp lý, hợp đồng hoặc cuộc điều tra có căn cứ. Cần có **quy trình ngoại lệ** rõ ràng, không thêm một cờ giữ vô thời hạn mà không biết người sở hữu.

Một ngoại lệ lưu giữ nên có:

- Mã yêu cầu và người phê duyệt được ủy quyền.
- Căn cứ, phạm vi dữ liệu, chủ thể và bản sao cần bảo tồn.
- Thời điểm bắt đầu, lịch rà soát và điều kiện giải tỏa.
- Giới hạn mục đích và người truy cập; bảo vệ theo nhãn classification vẫn duy trì.
- Cơ chế thực thi để tác vụ xóa không làm mất dữ liệu thuộc phạm vi bảo tồn.
- Quy trình tiếp tục xóa theo hạn sau khi ngoại lệ chấm dứt.

Quan trọng: **hold phải có phạm vi chính xác**. Một yêu cầu bảo tồn chứng từ của một giao dịch không đương nhiên cho phép giữ toàn bộ dữ liệu tiếp thị hoặc các trường của mọi khách hàng. Khi yêu cầu kết thúc, cần tính lại trạng thái retention và xử lý hồ sơ đã quá hạn.

### 9.1. Bài toán nhiều căn cứ giữ lại

Giả sử dữ liệu có:

- Mục đích vận hành kết thúc ngày 01/12.
- Căn cứ đối soát cần giữ một số trường đến 01/03.
- Hold được áp dụng cho một giao dịch đến khi có quyết định giải tỏa.

Đến 01/12, quyền dùng dữ liệu cho vận hành kết thúc, còn các trường bắt buộc cho đối soát được chuyển sang kho giới hạn. Hold chỉ giữ đúng phạm vi chỉ định. Đến 01/03, nếu hold chưa được giải tỏa, các thành phần thuộc phạm vi hold vẫn phải được bảo tồn; **những trường khác không có căn cứ thì xóa đúng lịch**. Khi hold được giải tỏa, không được mặc định tạo một hạn giữ mới; cần đối chiếu mọi căn cứ còn hiệu lực và xử lý ngay dữ liệu đã hết hạn.

## 10. Thiết kế cơ chế thực thi retention

Chính sách retention chỉ có giá trị khi chuyển được thành thao tác kiểm tra được. Một hệ thống điển hình cần:

- **Data catalog:** tài sản dữ liệu, chủ sở hữu, mục đích, nhãn classification, nơi chứa và luồng chia sẻ.
- **Policy registry:** phiên bản chính sách, sự kiện bắt đầu, thời hạn, điều kiện giữ lại, hành động khi hết hạn.
- **Lifecycle engine:** xác định bản ghi/hồ sơ đến hạn và chuyển trạng thái hoặc yêu cầu xóa.
- **Access control:** kiểm soát quyền theo nhãn, mục đích và trạng thái active/archive.
- **Deletion propagation:** chuyển lệnh xử lý tới cache, search index, export, kho phân tích và bên xử lý liên quan.
- **Evidence and review:** ghi nhận kết quả, lỗi, ngoại lệ và thời điểm rà soát.

Không phải mọi tổ chức cần xây “engine” riêng. Có thể kết hợp chức năng TTL/lifecycle của nền tảng lưu trữ với job, API xóa, danh mục dữ liệu và quy trình phê duyệt. Điều quan trọng là cách thực thi bao phủ đúng phạm vi dữ liệu và có thể xác minh được.

### 10.1. Chính sách minh họa dưới dạng YAML

Đoạn dưới đây là **ví dụ học tập về chính sách quản trị**, không phải cấu trúc của file metadata bài học:

~~~yaml
policy_id: delivery-contact-retention-v1
asset: orders.delivery_contact
owner: delivery_operations
purpose:
  - complete_delivery
  - handle_approved_delivery_support
classification:
  confidentiality: T2
  integrity: T2
  availability: T1
  label: T2
data_fields:
  - recipient_name
  - recipient_phone
  - shipping_address
  - delivery_note
retention:
  start_event: delivery_support_window_closed
  duration: P30D
  duration_note: illustrative_only_not_a_legal_requirement
  expires_at_source: approved_business_event
  on_expire: delete_or_minimize
handling:
  production_read: approved_roles_only
  display: task_based_masking
  export: restrict_and_expire
  logging: omit_contact_values
  test_data: synthetic
  access_after_purpose: revoked
copies:
  - operational_database
  - search_index
  - cache
  - managed_exports
  - downstream_processors
  - backups_under_rotation_policy
exception:
  allowed: documented_hold_only
  require_approver: true
  require_review_date: true
verification:
  deletion_evidence: required
  restore_revalidation: required
review_when:
  - purpose_changes
  - classification_changes
  - sharing_changes
  - retention_basis_changes
~~~

Giá trị **P30D** là khoảng thời gian 30 ngày theo ký hiệu duration ISO 8601, chỉ để minh họa cách biểu diễn. Khi triển khai phải định nghĩa chính xác ngày hết hạn, timezone, ngoại lệ và các sự kiện có thể làm trạng thái chính sách thay đổi.

Chính sách ví dụ chỉ áp dụng cho phần dữ liệu liên hệ để giao hàng. Nếu chứng từ giao dịch còn phải giữ theo căn cứ khác, nên có một chính sách hoặc thành phần dữ liệu riêng thay vì sửa tùy tiện thời hạn của toàn bộ bản ghi.

### 10.2. Pseudocode xử lý đến hạn

Luồng dưới đây mô tả ý tưởng, chưa phải mã chạy trực tiếp trong production:

~~~text
for each asset_record selected_for_retention_review:
    policy = resolve_effective_policy(asset_record)
    classification = resolve_classification(asset_record)

    if data_purpose_still_active(asset_record, policy):
        enforce_active_access_rules(classification, policy)
        continue

    revoke_access_for_completed_purposes(asset_record)

    retained_fields = fields_needed_for_other_valid_bases(asset_record)
    minimize_fields_not_needed(asset_record, retained_fields)

    if has_approved_hold_covering(asset_record):
        restrict_access_for_hold_scope(asset_record)
        schedule_hold_review(asset_record)
        continue

    if now_utc >= policy.expire_at:
        create_idempotent_deletion_task(asset_record, policy.version)
        propagate_to_covered_stores_and_processors(asset_record)
        record_minimal_deletion_result(asset_record, policy.version)
        verify_access_and_replica_state(asset_record)
~~~

Một luồng thực tế cần xử lý giao dịch cạnh tranh, retry, phân trang, lỗi tạm thời, backup rotation, sự kiện đến muộn, thời gian hệ thống và việc phục hồi; không xóa theo truy vấn rộng trước khi xác minh phạm vi. **Idempotent** nghĩa là chạy lại một lệnh không tạo hậu quả sai hoặc xóa thêm dữ liệu khác ngoài phạm vi đã phê duyệt.

### 10.3. Các bảo đảm vận hành quan trọng

**Tính mốc thời gian nhất quán.** Dùng UTC cho so sánh kỹ thuật, đồng thời làm rõ cách tính theo ngày nghiệp vụ và timezone nếu chính sách nói “sau 30 ngày” hay “đến cuối tháng”. Kiểm thử trường hợp sát ranh giới ngày.

**Có phiên bản chính sách.** Khi đổi hạn giữ, cần biết hồ sơ nào chịu chính sách nào, khi nào thay đổi có hiệu lực và có cần xử lý dữ liệu lịch sử không. Không âm thầm kéo dài retention mà thiếu căn cứ phê duyệt.

**Chặn bản sao sống lại.** Restore, replay sự kiện hoặc đồng bộ chậm có thể tái tạo dữ liệu đã xóa. Thiết kế cơ chế đối chiếu trạng thái xóa với sự kiện phục hồi, chỉ giữ bằng chứng kỹ thuật tối thiểu cần thiết.

**Không ghi dữ liệu nhạy cảm vào bằng chứng xóa.** Audit log có thể lưu mã thao tác, số lượng, policy version, hệ thống đã xác nhận và mã tham chiếu hạn chế. Nếu ghi nguyên payload đã xóa vào audit, chính audit trở thành bản sao trái mục đích.

**Có xử lý lỗi và giám sát.** Hệ thống phải phát hiện các bản ghi quá hạn, lệnh xóa lỗi, processor chưa xác nhận, backup quá chu kỳ và ngoại lệ hold không được rà soát.

## 11. Kiểm tra việc gắn nhãn và thời hạn khi hệ thống thay đổi

Classification và retention cần được rà soát đồng thời khi xuất hiện thay đổi:

| Sự kiện | Cần đánh giá lại classification | Cần đánh giá lại retention |
|---|---|---|
| Thu thập thêm trường địa chỉ hoặc định danh | Có: hậu quả lộ dữ liệu tăng? | Có: trường mới có thực sự cần và giữ bao lâu? |
| Mở API xuất dữ liệu cho đối tác | Có: phạm vi người nhận và tác động? | Có: bên nhận giữ bao lâu, xóa khi nào? |
| Ghép nhiều tập dữ liệu thành hồ sơ hành vi | Có: khả năng tái nhận diện và quy mô? | Có: mục đích ghép có căn cứ và hạn giữ riêng? |
| Đưa cơ sở dữ liệu vào môi trường test | Có: nhãn giữ tương xứng với nội dung | Có: ngày hết hạn và xóa môi trường, snapshot, log? |
| Chuyển hồ sơ active sang archive | Có: kiểm soát truy cập có đúng nhãn? | Có: giới hạn mục đích và thời gian archive? |
| Có nghĩa vụ bảo tồn dữ liệu | Có: kiểm soát với dữ liệu lưu lâu hơn? | Có: phạm vi hold, người duyệt, ngày rà soát? |
| Ẩn danh hoặc tổng hợp dữ liệu | Có: kiểm chứng và đánh giá lại đầu ra | Có: dữ liệu gốc xóa khi nào; dữ liệu đầu ra giữ theo mục đích nào? |
| Thay nhà cung cấp backup | Có: bảo mật nơi lưu, khóa, quyền restore | Có: retention, lịch rotation, xóa và kiểm tra sau restore? |

Ở mỗi sự kiện, cập nhật cả **tài sản gốc** và **danh sách bản sao liên quan**. Không chỉ đổi nhãn trong data catalog nhưng để các job xóa và quyền truy cập tiếp tục dùng chính sách cũ.

## 12. Đo lường và kiểm chứng

Các tiêu chí sau giúp đánh giá mức độ thực thi, thay vì chỉ kiểm tra rằng tài liệu chính sách đã được viết:

| Chỉ số / bằng chứng | Ý nghĩa | Cách dùng |
|---|---|---|
| Tỷ lệ tài sản có nhãn và retention đã duyệt | Biết phạm vi được quản trị | Liệt kê tài sản thiếu owner, nhãn, thời hạn hoặc trigger |
| Số hồ sơ quá hạn chưa xử lý | Phát hiện dữ liệu tồn tại quá mục đích | Phân tích nguyên nhân theo hệ thống và mức tác động |
| Tỷ lệ lệnh xóa thành công, chờ retry, lỗi | Xác minh engine hoạt động | Có cảnh báo và quy trình khắc phục |
| Phạm vi bản sao được bao phủ | Tránh quên log, export, cache, test, backup | So sánh data lineage với nơi thực thi chính sách |
| Số hold đến hạn rà soát | Tránh ngoại lệ kéo dài vô hạn | Kiểm tra người chịu trách nhiệm và quyết định mới |
| Kết quả kiểm thử restore | Phát hiện dữ liệu đã xóa quay lại | Kiểm tra trạng thái sau restore và replay |
| Quyền truy cập archive | Bảo vệ dữ liệu đang giữ vì nghĩa vụ | Rà soát ai đọc, vì sao, trong khoảng nào |

Tránh đặt KPI máy móc như “100% dữ liệu nhạy cảm phải xóa trong 30 ngày” vì có thể mâu thuẫn với mục đích và nghĩa vụ giữ lại hợp lệ. KPI tốt hơn là **100% tài sản trong phạm vi có chính sách có căn cứ và thực thi đúng hạn đã phê duyệt**.

### 12.1. Bộ tình huống kiểm thử nên có

1. Bản ghi đến hạn đúng lúc nửa đêm theo timezone nghiệp vụ.
2. Bản ghi bị sửa ghi chú sau khi mục đích kết thúc: thời hạn không tự kéo dài.
3. Ticket được mở lại hợp lệ: áp quy tắc mốc thời gian được phê duyệt, có lịch sử lý do.
4. Một trường đã hết hạn nhưng trường chứng từ còn căn cứ giữ: chỉ phần không cần được xóa.
5. Có hold chỉ cho một giao dịch: job xóa không giữ nhầm dữ liệu của tất cả khách hàng.
6. Bộ dữ liệu test đã hết hạn: xác minh cả snapshot, log và file export.
7. Bản backup được phục hồi sau khi có lệnh xóa: dữ liệu hết hạn không trở lại trạng thái active.
8. Processor bên thứ ba lỗi xác nhận xóa: job được theo dõi và retry trong quy trình kiểm soát.

## 13. Những anti-pattern cần tránh

| Cách làm sai | Vì sao có vấn đề | Cách cải thiện |
|---|---|---|
| Mỗi nhãn phân loại gắn cố định một số ngày retention | Không xét mục đích và nghĩa vụ đặc thù | Tách chính sách thời hạn khỏi nhãn, liên kết qua asset/purpose |
| Một thời hạn áp cho cả hàng dữ liệu nhiều trường | Giữ dư thông tin hoặc xóa thiếu chứng từ | Tách trường, hồ sơ và mục đích; xử lý từng phần |
| Dùng ngày cập nhật cuối để tính hạn | Tự kéo dài retention vì thay đổi kỹ thuật | Dùng trigger nghiệp vụ được định nghĩa |
| Xóa bảng chính nhưng giữ CSV/log/test vô hạn | Dữ liệu vẫn tồn tại và có thể bị lộ | Kiểm kê bản sao và lan truyền yêu cầu xử lý |
| Đổi nhãn thấp sau khi masking | Giá trị gốc và đường truy cập vẫn tồn tại | Phân loại theo dữ liệu thực và kiểm chứng biến đổi |
| Cho tất cả archive quyền đọc rộng | Dữ liệu hết mục đích chính vẫn phơi nhiễm | Thu hồi mục đích, giới hạn quyền theo căn cứ còn lại |
| Backup dùng như kho lưu hồ sơ lâu dài | Mục đích phục hồi bị lẫn với archive, khó xóa | Thiết kế retention và quyền cho backup riêng |
| Hold không có ngày rà soát hoặc phạm vi | Dữ liệu bị giữ vô thời hạn | Phê duyệt, giới hạn phạm vi, lịch rà soát và giải tỏa |
| Không kiểm tra sau restore | Dữ liệu đã xóa có thể xuất hiện lại | Đối chiếu trạng thái xóa và chạy kiểm thử restore |
| Audit xóa ghi lại toàn bộ payload | Tạo kho dữ liệu nhạy cảm mới | Giữ bằng chứng tối thiểu, không lặp dữ liệu gốc |

## 14. Bài tập áp dụng

### Bài tập 1 — Phân loại cao có nhất thiết xóa sớm?

Một hồ sơ đối soát có thông tin khách hàng nhạy cảm và có nghĩa vụ lưu đã được xác minh lâu hơn thời gian xử lý đơn hàng.

**Yêu cầu:** đề xuất cách vừa giữ hồ sơ vừa giảm rủi ro.

**Hướng giải:** giữ các trường tối thiểu thuộc nghĩa vụ; kết thúc mục đích giao hàng và các quyền tương ứng; chuyển hồ sơ sang lưu trữ hạn chế; bảo vệ theo mức classification thực tế; xóa khi nghĩa vụ kết thúc. Không suy ra thời hạn từ nhãn “Mật”.

### Bài tập 2 — Dữ liệu tổng hợp dùng để phân tích dài hạn

Nhóm phân tích muốn giữ nhiều năm một báo cáo chỉ gồm doanh thu theo nhóm sản phẩm, nhưng một số nhóm chỉ có một khách hàng.

**Yêu cầu:** dữ liệu đã được phép coi là công khai hay lưu dài hạn chưa?

**Hướng giải:** chưa thể kết luận. Cần đánh giá khả năng suy ra người mua từ nhóm nhỏ hoặc nguồn dữ liệu phụ. Có thể gộp nhóm, bỏ thuộc tính, áp ngưỡng hiển thị hoặc biện pháp giảm rủi ro khác. Đánh giá lại classification của **báo cáo đầu ra** rồi xác định mục đích và hạn giữ riêng; dữ liệu gốc vẫn chịu quy tắc xóa riêng.

### Bài tập 3 — Restore làm sống lại dữ liệu hết hạn

Một khách hàng có yêu cầu xóa hợp lệ, hệ thống chính đã xử lý. Hai tuần sau, đội vận hành restore backup cũ và hồ sơ xuất hiện lại.

**Yêu cầu:** chỉ ra các điểm thiết kế cần cải thiện.

**Hướng giải:** định nghĩa chính sách của backup; giới hạn truy cập bản restore; có dấu vết xóa kỹ thuật tối thiểu và cơ chế tái áp dụng lệnh xóa sau restore; kiểm tra index, cache, export và các processor bị đồng bộ lại; thêm bài kiểm thử phục hồi vào vận hành.

### Bài tập 4 — Áp một thời hạn cho toàn bộ ticket

Ticket hỗ trợ chứa mã yêu cầu, mô tả lỗi, số điện thoại, tệp ảnh và token phiên bị dán nhầm vào nội dung. Hệ thống định giữ toàn bộ ticket 180 ngày.

**Yêu cầu:** cần làm gì trước khi phê duyệt?

**Hướng giải:** loại bỏ token ngay theo quy trình xử lý phù hợp, đánh giá phạm vi đã lộ; phân loại lại ticket và file đính kèm; xác định các trường thực sự cần hỗ trợ/đối soát; chọn trigger và thời hạn có căn cứ theo từng nhóm; masking và hạn chế truy cập; bảo đảm log và dữ liệu test không nhận bản sao dư thừa.

### Bài tập 5 — Một bên thứ ba giữ dữ liệu lâu hơn

Đối tác giao hàng nhận tên, số điện thoại và địa chỉ để giao đơn. Đơn đã hoàn tất nhưng đối tác tiếp tục giữ toàn bộ payload “cho tiện tra cứu”.

**Yêu cầu:** các quyết định classification và retention nào liên quan?

**Hướng giải:** làm rõ mục đích và thời hạn được phép giữ tại bên nhận, quyền truy cập và bảo vệ tương xứng với dữ liệu nguồn; giảm trường khi mục đích kết thúc; theo dõi yêu cầu xóa và xác nhận thực thi theo thỏa thuận và nghĩa vụ áp dụng. Không mặc nhiên cho phép giữ vô thời hạn vì dữ liệu đã được chia sẻ.

## 15. Checklist triển khai

Trước khi đưa một nhóm dữ liệu vào vận hành, người thiết kế và người duyệt cần xác nhận:

- [ ] Đã kiểm kê trường, tài sản, nơi lưu, bản sao và bên nhận có liên quan.
- [ ] Có mục đích xử lý rõ và chỉ thu thập những trường thật sự cần.
- [ ] Có đánh giá tác động C/I/A, nhãn và lý do theo ngữ cảnh.
- [ ] Có căn cứ và thời hạn retention riêng cho mỗi nhóm dữ liệu/mục đích phù hợp.
- [ ] Đã định nghĩa chính xác trigger, timezone, điều kiện hết hạn và hành động sau hạn.
- [ ] Truy cập active và archive được giới hạn theo nhãn và mục đích còn hiệu lực.
- [ ] Đã xử lý các trường hợp masking, ẩn danh, giả danh và giữ chứng từ tối thiểu.
- [ ] Có chính sách riêng cho log, cache, export, backup, snapshot, test và bên nhận dữ liệu.
- [ ] Có quy trình ngoại lệ giữ lại với phạm vi, người phê duyệt và lịch rà soát.
- [ ] Có cơ chế phát hiện quá hạn, xử lý lỗi, bằng chứng xóa tối thiểu và kiểm thử restore.
- [ ] Có lịch rà soát khi thay đổi mục đích, lượng dữ liệu, cấu trúc hoặc phạm vi chia sẻ.

---

**Ghi nhớ:** Classification và retention phải được thiết kế như **hai trục phối hợp trong một vòng đời dữ liệu**. Classification giúp lựa chọn mức bảo vệ trong từng trạng thái; retention giới hạn thời gian và mục đích dữ liệu được tồn tại. Chính sách có hiệu lực khi dữ liệu được thu thập tối thiểu, dùng đúng người đúng mục đích, giữ theo căn cứ được phê duyệt, và được xóa hoặc chuyển đổi có kiểm chứng trên cả dữ liệu gốc lẫn các bản sao liên quan.
