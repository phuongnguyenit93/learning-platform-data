# Location data: phân loại và tối thiểu hóa dữ liệu vị trí

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Nhận diện **location data** (dữ liệu vị trí) ở nhiều dạng: địa chỉ, tọa độ, ô lưới/khu vực, dấu hiệu mạng, vị trí suy ra và lịch sử di chuyển.
2. Phân biệt **vị trí chính xác**, **vị trí gần đúng**, **vị trí ngữ nghĩa**, **dữ liệu vị trí theo thời gian** và **tập vị trí dẫn xuất**, thay vì coi mọi trường có tên latitude/longitude là như nhau.
3. Giải thích tác động bảo mật và quyền riêng tư của dữ liệu vị trí, nhất là khả năng suy luận nơi ở, nơi làm việc, thói quen và tái nhận diện khi kết hợp nguồn.
4. Xác định dữ liệu vị trí **thực sự cần thiết cho từng mục đích**, giới hạn độ chính xác, tần suất thu, khoảng thời gian, số bản ghi và bên nhận.
5. Thiết kế **classification, labeling, quyền truy cập, masking/coarsening, sharing, retention, xóa** cho vị trí trong API, database, event, log, backup và môi trường kiểm thử.
6. Kiểm thử các yêu cầu bảo vệ bằng tình huống giao hàng, tìm điểm nhận, báo cáo theo vùng và ứng dụng sử dụng vị trí trên thiết bị.

> **Nguyên tắc:** Hệ thống không nên thu tọa độ GPS chính xác và lịch sử liên tục chỉ vì chức năng nào đó “cần biết vị trí”. Trước tiên phải xác định **đầu ra cần mức vị trí nào, vào thời điểm nào và cho ai**.

Trong module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, Location data thuộc nhóm **Nhóm dữ liệu**. Đây là loại dữ liệu cần đặc biệt chú ý khi kiểm kê, gắn nhãn nhạy cảm, xác định mục đích sử dụng, chia sẻ, masking, giới hạn thu thập, retention, xóa và bảo vệ log, bản sao, dữ liệu kiểm thử trong toàn bộ vòng đời.

## 1. Location data là gì?

**Location data** là thông tin mô tả hoặc cho phép suy ra **vị trí của người, thiết bị, phương tiện, đơn hàng, tài sản hoặc một sự kiện** trong không gian, thường đi kèm thời điểm và mức độ chính xác.

Dữ liệu vị trí không chỉ có kinh độ/vĩ độ. Địa chỉ giao hàng, mã vùng, kết quả tra cứu điểm nhận gần nhất, tín hiệu mạng hoặc chuỗi điểm theo thời gian đều có thể chứa hoặc cho phép suy ra vị trí.

### 1.1. Các dạng dữ liệu thường gặp

| Dạng | Ví dụ | Độ chi tiết và rủi ro cần xem |
|---|---|---|
| **Địa chỉ dạng văn bản** | Số nhà, đường, phường, thành phố | Có thể chỉ ra nơi ở hoặc nơi cần giao hàng |
| **Tọa độ địa lý** | Latitude, longitude | Độ nhạy phụ thuộc độ chính xác, thời điểm và khả năng gắn với người |
| **Khu vực hành chính** | Tỉnh, thành phố, quận/huyện | Ít chi tiết hơn, nhưng vùng hiếm vẫn có thể gợi ý người |
| **Ô lưới/địa chỉ không gian** | Grid cell, geohash, mã vùng | Không mặc nhiên vô danh; độ phân giải và dữ liệu khác ảnh hưởng rủi ro |
| **Vị trí dựa trên mạng** | IP, Wi-Fi, cell tower, tín hiệu Bluetooth | Vị trí suy ra có độ tin cậy khác nhau; có thể theo dõi thiết bị |
| **Vị trí ngữ nghĩa** | “Nhà”, “nơi làm việc”, “điểm đón” | Có thể nhạy cảm dù không chứa tọa độ chính xác |
| **Dấu vết di chuyển** | Các vị trí theo từng phút | Có thể hé lộ lịch trình, thói quen, mối liên hệ hoặc địa điểm nhạy cảm |
| **Vị trí suy luận** | “Thường ở khu vực X vào ban đêm” | Là dữ liệu dẫn xuất, có thể rất nhạy cảm |
| **Vị trí của tài sản/đơn** | Địa điểm giao kiện, xe đang ở đâu | Nếu liên kết với người nhận/nhân viên vẫn có tác động cá nhân |
| **Báo cáo theo vùng** | Số đơn mỗi quận và tuần | Có thể ít rủi ro hơn, cần xem nhóm nhỏ và khả năng nối nguồn |

Tên kỹ thuật không đủ để kết luận một dữ liệu có phải **dữ liệu cá nhân** theo quy định áp dụng hay không. Cần xét khả năng xác định hoặc liên kết tới cá nhân, bối cảnh và định nghĩa của khuôn khổ áp dụng.

### 1.2. Một điểm vị trí không phải toàn bộ bối cảnh

Một bản ghi có thể gồm:

| Thành phần | Ví dụ kỹ thuật | Vai trò và lưu ý |
|---|---|---|
| Vị trí | latitude, longitude hoặc administrative_area | Mô tả không gian, có thể chính xác hoặc gần đúng |
| Thời gian | observed_at | Gắn vị trí với một thời điểm, giúp suy ra di chuyển |
| Độ chính xác | accuracy_meters | Sai số ước lượng của nguồn; không đồng nghĩa cam kết vị trí thực trong bán kính tuyệt đối |
| Nguồn | GPS, network, user-entered, derived | Quyết định cách diễn giải và độ tin cậy |
| Định danh liên kết | device_id, account_id, order_id | Có thể biến điểm vị trí thành lịch sử gắn với người |
| Mục đích | delivery, nearby_search, analytics | Cơ sở để đánh giá tính cần thiết |
| Thời hạn | expires_at, retention_policy_id | Kiểm soát dữ liệu còn tồn tại khi nào |
| Quyền truy cập | purpose/recipient/operation | Hạn chế ai thấy và dùng đến mức nào |

**Độ chính xác kỹ thuật** và **độ nhạy riêng tư** không giống nhau. Một vị trí gần đúng có thể trở nên nhạy cảm nếu được thu hàng trăm lần mỗi ngày và liên kết với cùng một người.

## 2. Tại sao dữ liệu vị trí cần được đánh giá riêng?

Dữ liệu vị trí có thể tiết lộ nhiều hơn câu trả lời “ở đâu?”. Khi có thời điểm, chuỗi sự kiện và khả năng liên kết, nó có thể dẫn tới các suy luận ngoài mục đích đã đề xuất.

### 2.1. Rủi ro từ vị trí đơn lẻ

Một tọa độ hoặc địa chỉ có thể gắn với nơi ở, điểm nhận hàng hoặc vị trí hiện tại. Nếu được đưa cho người không có nhiệm vụ, người nhận có thể:

- Xác định nơi cư trú hoặc nơi đang có mặt.
- Liên hệ thông tin đó với bản ghi khác để nhận diện người.
- Tiếp cận dữ liệu về một địa điểm riêng tư mà người liên quan không dự kiến chia sẻ.
- Sử dụng dữ liệu ngoài mục đích: quảng cáo, theo dõi, quấy rối hoặc hành động khác.

Không phải mọi tọa độ đều nhạy cảm như nhau: vị trí của một kho công khai có thể ít ảnh hưởng cá nhân hơn vị trí một người đang cần được bảo vệ. **Ngữ cảnh quyết định mức độ.**

### 2.2. Rủi ro từ nhiều điểm theo thời gian

Một chuỗi vị trí có thể cho thấy:

1. Khu vực thường xuất hiện vào buổi tối, có thể gợi ý nơi ở.
2. Địa điểm thường tới trong giờ làm việc, có thể gợi ý nơi làm.
3. Lịch di chuyển, thói quen, khoảng thời gian vắng nhà.
4. Các địa điểm ghé thăm và mối liên hệ có thể suy ra từ chúng.
5. Khả năng đối chiếu với dữ liệu công khai hoặc dữ liệu của nhà cung cấp khác.

Điều này không có nghĩa mọi suy luận đều chính xác. **Sai lệch suy luận** cũng gây tác động: một hệ thống có thể đưa ra kết luận không đúng về một người và dùng kết luận đó để quyết định hoặc phân loại họ.

### 2.3. Kết hợp nguồn làm tăng khả năng tái nhận diện

Giả sử tập dữ liệu A chỉ chứa vị trí theo thời gian và một mã giả danh, trong khi tập B chứa sự kiện đơn hàng và thời gian giao. Khi ghép hai tập, tổ chức có thể liên kết mã giả danh với khách hàng cụ thể.

Vì vậy:

- Bỏ tên và email **không tự khiến quỹ đạo di chuyển trở nên vô danh**.
- Dùng mã thiết bị hoặc mã giả danh vẫn cần đánh giá khả năng liên kết.
- Tọa độ đã làm tròn vẫn có thể tiết lộ khu vực riêng tư qua nhiều mẫu.
- Thống kê nhóm nhỏ hoặc nhóm có mẫu di chuyển hiếm có thể làm lộ cá nhân.

Các biện pháp giảm nhận diện phải được đánh giá trên **cả tập dữ liệu và bối cảnh người nhận**, không chỉ trên từng cột riêng lẻ.

## 3. Phân loại Location data theo bối cảnh

**Location data** là một **data category**. Nó không phải một mức phân loại thống nhất áp dụng cho mọi hệ thống.

Một tổ chức có thể dùng taxonomy minh họa như PUBLIC, INTERNAL, CONFIDENTIAL và HIGHLY_SENSITIVE/RESTRICTED. Tên và số mức do chính sách của tổ chức xác định; không phải chuẩn pháp lý bắt buộc.

### 3.1. Ví dụ đánh giá mức độ

| Tài sản dữ liệu | Phân loại cần cân nhắc | Căn cứ đánh giá |
|---|---|---|
| Tọa độ một địa điểm bán hàng đã công bố | Có thể PUBLIC sau phê duyệt | Địa điểm kinh doanh, không chứa dữ liệu cá nhân ngoài dự kiến |
| Báo cáo số lượt giao theo thành phố | Có thể INTERNAL hoặc mức phù hợp | Có thể chứa thông tin kinh doanh; xem nhóm nhỏ |
| Địa chỉ giao hàng gắn mã đơn và người nhận | Thường CONFIDENTIAL hoặc cao hơn theo bối cảnh | Có khả năng nhận diện nơi ở và kênh giao nhận |
| Vị trí hiện tại của nhân viên đang làm nhiệm vụ | Cần đánh giá mức bảo vệ cao theo tác động | Có thể tạo khả năng theo dõi cá nhân, nhất là khi chia sẻ rộng |
| Lịch sử GPS chi tiết của một người qua nhiều tháng | Có thể HIGHLY_SENSITIVE theo taxonomy và rủi ro | Cho phép suy luận thói quen và địa điểm riêng tư |
| Vị trí người thuộc chương trình bảo vệ đặc thù | Có thể yêu cầu mức bảo vệ rất cao | Tiết lộ có thể dẫn tới hậu quả an toàn nghiêm trọng |
| Mã vùng đơn hàng không có định danh trong một tập tổng hợp đủ lớn | Đánh giá lại theo dữ liệu dẫn xuất | Xem rủi ro liên kết với các nguồn khác |
| Địa chỉ IP đơn lẻ trong log | Tùy bối cảnh, dữ liệu đi kèm và quy định áp dụng | Vị trí suy ra có thể không chính xác, nhưng có khả năng liên kết |

Không dùng quy tắc **“GPS = RESTRICTED, thành phố = PUBLIC”** cho mọi trường hợp. Một cột thành phố vẫn có thể nhạy cảm nếu thuộc hồ sơ cá nhân đặc thù hoặc kết hợp với nhóm rất nhỏ.

### 3.2. Classification khác data necessity

Giả sử báo cáo chỉ cần số đơn theo quận. Địa chỉ chính xác vẫn có thể được bảo vệ ở mức CONFIDENTIAL trong hệ thống giao hàng, nhưng đối với báo cáo:

- Địa chỉ bản rõ: **NOT_NECESSARY** tại đầu ra.
- Mã quận hoặc vùng suy ra: **REQUIRED/CONDITIONAL** tùy câu hỏi báo cáo.
- Tập tổng hợp đã đánh giá: có thể có **classification riêng**, phụ thuộc rủi ro và nội dung.

Mức nhạy cảm cho biết **bảo vệ như thế nào**; necessity cho biết **có cần xử lý không**. Một trường ít nhạy cảm vẫn phải bị loại khỏi luồng nếu không cần.

### 3.3. Classification khi dữ liệu biến đổi

Ví dụ pipeline: địa chỉ giao → mã vùng → số đơn theo vùng/tuần.

- **Địa chỉ nguồn:** giữ classification theo rủi ro định danh và mục đích giao.
- **Mã vùng gắn từng order_id:** vẫn có khả năng nối về cá nhân, không tự trở thành PUBLIC.
- **Số liệu tổng hợp theo vùng:** có thể giảm rủi ro nhưng cần xem kích thước nhóm, dữ liệu hiếm, khả năng ghép nguồn và điều kiện công bố.

Nhãn của dữ liệu dẫn xuất phải có **review**, không tự động hạ vì đã chạy một hàm geohash, rounding hoặc aggregation.

## 4. Mục đích xử lý quyết định loại vị trí thực sự cần

Câu hỏi quan trọng nhất khi đề xuất thu vị trí là:

> **Tính năng cần trả lời câu hỏi “ở đâu” ở mức nào, cho ai, trong khoảng thời gian nào?**

### 4.1. Ma trận necessity theo mục đích

| Mục đích | Đầu ra cần đạt | Dữ liệu vị trí có thể cần | Dữ liệu thường không cần |
|---|---|---|---|
| **Giao đơn vật lý** | Chuyển hàng tới địa điểm nhận được chọn | Địa chỉ nhận đủ chi tiết; có thể cần vị trí điểm giao theo lựa chọn | GPS liên tục của thiết bị khách, lịch sử di chuyển |
| **Tìm điểm nhận hàng gần nhất** | Danh sách điểm nhận trong bán kính phù hợp | Vị trí hiện tại hoặc địa điểm do khách nhập, chỉ trong phiên tìm kiếm | Lưu lịch sử vị trí dài hạn, theo dõi nền |
| **Tra cứu thời tiết khu vực** | Dự báo cho vùng người dùng chọn | Thành phố/khu vực hoặc vị trí gần đúng | Địa chỉ nhà và định danh người dùng nếu không cần |
| **Đề xuất tuyến giao** | Tuyến hợp lý cho điểm giao của đơn đang xử lý | Các điểm giao và dữ liệu giao thông cần thiết | Theo dõi GPS khách hàng ngoài đơn |
| **Theo dõi phương tiện đang giao** | Trạng thái di chuyển trong ca đã xác định | Vị trí xe/tác vụ trong khoảng thời gian giao | Vị trí cá nhân ngoài ca hoặc lịch sử vô thời hạn |
| **Báo cáo số đơn theo vùng** | Số lượng theo vùng và kỳ | Mã vùng, kỳ, số đơn đã tổng hợp | Địa chỉ và quỹ đạo gắn từng người ở đầu ra |
| **Chống gian lận** | Phát hiện dấu hiệu bất thường được xác định | Có thể cần chỉ báo vị trí/địa bàn trong một phạm vi và điều kiện cụ thể | Thu vị trí chính xác liên tục của mọi người theo mặc định |
| **Tiếp thị dựa trên vị trí** | Tiếp cận đối tượng theo tiêu chí được xác định | Cần đánh giá mục đích, điều kiện xử lý và dữ liệu tối thiểu | Tự dùng dữ liệu giao hàng cho chiến dịch mà chưa đánh giá |
| **Điều phối hỗ trợ khẩn cấp** | Tìm trường hợp cần hỗ trợ thuộc phạm vi nhiệm vụ | Có thể cần vị trí chính xác theo điều kiện được phép | Chia sẻ danh sách mọi vị trí với mọi người nhận |

Bảng trình bày **hướng đánh giá**, không mặc định cho phép xử lý theo bất cứ khuôn khổ pháp lý nào. Một mục đích hợp lý về nghiệp vụ vẫn cần kiểm tra điều kiện được xử lý và bảo vệ tương ứng.

### 4.2. Vị trí chính xác là một yêu cầu cần chứng minh

Nếu một ứng dụng chỉ cần hiển thị thời tiết của thành phố, việc yêu cầu tọa độ chính xác tới từng mét và duy trì theo dõi nền thường vượt nhu cầu đã nêu.

Giải pháp có thể là:

- Cho người dùng **nhập tên thành phố**.
- Chỉ xin **vị trí gần đúng** trong phiên, nếu cần hỗ trợ tìm nhanh.
- Chuyển đổi tọa độ sang khu vực ở vùng xử lý được kiểm soát rồi giảm dữ liệu gốc.
- Không lưu lịch sử nếu chức năng không cần.

Nếu một tính năng thực sự cần vị trí chính xác, vẫn phải giới hạn **khi nào được thu**, **ai được thấy**, **được truyền tới đâu** và **giữ đến khi nào**.

## 5. Thu thập vị trí: chủ động, ngữ cảnh và chỉ khi cần

### 5.1. Thu trực tiếp từ người dùng

Địa chỉ do người dùng nhập có thể là nguồn phù hợp cho giao hàng. Nhưng cần:

- Chỉ yêu cầu địa chỉ khi **fulfillment_method** cần địa điểm giao.
- Cho chọn điểm nhận hoặc cách thức khác khi nghiệp vụ cho phép.
- Tránh tự gợi ý hoặc ghi giữ địa chỉ chi tiết ngoài mục đích đã nêu.
- Hạn chế trường ghi chú tự do vì có thể chứa thông tin nhạy cảm không dự kiến.
- Xem có cần lưu địa chỉ mặc định cho lần sau hay chỉ dùng trong đơn hiện tại.

Một người dùng chọn địa chỉ giao hàng **không mặc nhiên đồng ý** cho hệ thống thu vị trí thiết bị liên tục.

### 5.2. Thu từ cảm biến hoặc hệ điều hành

Một ứng dụng di động có thể lấy vị trí từ API của hệ điều hành theo quyền và cấu hình người dùng. Cần phân biệt:

- **Permission của hệ điều hành/trình duyệt:** khả năng kỹ thuật để ứng dụng truy cập vị trí.
- **Purpose/điều kiện xử lý:** cơ sở và phạm vi sử dụng dữ liệu sau khi ứng dụng có được nó.
- **Policy của tổ chức:** ai được nhận, dùng, lưu, xuất và xóa dữ liệu.

**Cấp quyền location ở hệ điều hành không tự đồng nghĩa mọi mục đích xử lý đều được phép.** Ngược lại, có một căn cứ xử lý phù hợp cũng không có nghĩa ứng dụng có thể bỏ qua các quyền và cài đặt kỹ thuật của nền tảng.

### 5.3. Vị trí khi dùng ứng dụng và vị trí nền

| Cách thu | Tình huống có thể phù hợp | Cần kiểm tra |
|---|---|---|
| Một lần khi người dùng bấm “Tìm gần tôi” | Tìm điểm nhận gần nhất | Có cần lưu không, mức chính xác, xử lý khi từ chối |
| Khi một tác vụ vận chuyển đang diễn ra | Theo dõi phương tiện phục vụ giao nhận | Phạm vi ca/nhiệm vụ, quyền người xem, ngừng khi kết thúc |
| Định kỳ trong thời gian tính năng bật | Tính năng cần cập nhật liên tục thực sự | Tần suất, hạn lưu, mục đích, bên nhận |
| Thu nền dù người dùng không dùng tính năng | Hoạt động có tính giám sát rộng hơn | Yêu cầu đánh giá chặt tính cần thiết, quyền và tác động |
| Nhập địa chỉ/khu vực thủ công | Người dùng không muốn cấp quyền vị trí | Tính năng có hoạt động với lựa chọn thay thế không? |

Không mặc định rằng nếu thiết bị cho phép chính xác cao thì backend phải lấy độ chính xác cao nhất.

### 5.4. Xử lý từ chối hoặc thu hồi quyền

Luồng chức năng nên được thiết kế rõ:

1. Khi không có quyền, ứng dụng đưa ra **phương án ít dữ liệu hơn** nếu khả thi, ví dụ chọn khu vực thủ công.
2. Không tạo vòng lặp yêu cầu quyền gây khó chịu hoặc không liên quan tới tính năng.
3. Khi người dùng tắt quyền, dừng những lần **thu tiếp theo** theo cách phù hợp.
4. Dữ liệu đã thu trước đó có thể cần xử lý theo các yêu cầu, căn cứ và chính sách retention/xóa riêng; **thu hồi permission không tự bảo đảm mọi bản sao đã bị xóa**.
5. Đồng bộ trạng thái thay đổi với các pipeline có quyền thu vị trí, tránh job nền tiếp tục thu ngoài thiết kế.

## 6. Accuracy, precision và dữ liệu vị trí dẫn xuất

### 6.1. Các khái niệm dễ nhầm

- **Accuracy (độ chính xác so với thực tế):** kết quả ước lượng gần vị trí thực tới mức nào.
- **Precision/độ phân giải biểu diễn:** dữ liệu được biểu diễn chi tiết đến đâu.
- **Uncertainty:** khoảng sai số hoặc độ không chắc chắn của phép đo/suy luận.
- **Granularity:** đơn vị không gian/thời gian ở mức nào, ví dụ quận, ô lưới, điểm GPS hoặc từng phút.
- **Freshness:** điểm vị trí được đo khi nào; vị trí cũ có thể không phản ánh nơi hiện tại.

Nhiều chữ số thập phân trong tọa độ **không bảo đảm phép đo thực sự chính xác cao**. Cũng không nên coi **accuracy_meters** là bán kính mà vị trí thực luôn nằm trong đó; cách diễn giải phụ thuộc API và phương pháp đo.

### 6.2. Giảm độ chính xác/coarsening

Các cách tiếp cận có thể gồm:

1. Chỉ dùng **tỉnh/thành** thay vì tọa độ.
2. Chuyển sang **mã vùng** hoặc **ô lưới** với độ phân giải phù hợp.
3. Làm tròn tọa độ theo chính sách; xem hệ quả tại vùng biên.
4. Thay điểm vị trí bằng kết quả **có/không thuộc vùng dịch vụ**.
5. Thay quỹ đạo chi tiết bằng **chỉ số tổng hợp**.
6. Chỉ giữ **điểm cuối** phục vụ tác vụ nếu không cần lịch sử từng bước.

**Cảnh báo:** rounding, geohash và ô lưới không tự bảo đảm ẩn danh. Với vùng ít người, lịch sử dày hoặc bên nhận có dữ liệu phụ trợ, một chuỗi ô lưới vẫn có thể tái nhận diện.

### 6.3. Không làm giảm độ chi tiết đến mức sai mục đích

Nếu giao hàng cần cửa/số nhà cụ thể, chỉ lưu thành phố không đủ. Tối thiểu hóa không có nghĩa luôn làm thô dữ liệu nhiều nhất, mà là **chọn mức tối thiểu vẫn đáp ứng kết quả đúng, an toàn và phù hợp**.

Nên có cơ chế đo:

- Tỷ lệ tác vụ thất bại khi giảm độ chi tiết.
- Mức sai lệch vị trí chấp nhận được cho từng chức năng.
- Rủi ro tác động riêng tư giảm được.
- Khả năng người nhận suy ra vị trí chi tiết từ dữ liệu được cung cấp.

## 7. Kiến trúc mẫu: từ thiết bị tới dịch vụ và bên nhận

Giả sử ứng dụng thương mại điện tử cho phép **tìm điểm nhận gần nhất** và **giao hàng tận nhà**. Hai tính năng có mục đích khác nhau và không nhất thiết cần chung dữ liệu vị trí.

~~~mermaid
flowchart LR
    U["Người dùng"] -->|"Chọn địa bàn hoặc cấp vị trí khi tìm"| APP["Web/Mobile App"]
    subgraph PROD["Vùng ứng dụng được kiểm soát"]
        APP --> API["API Gateway"]
        API --> NEAR["Nearby Pickup Service"]
        API --> ORDER["Order Service"]
        ORDER --> DB[("Orders Database")]
        ORDER --> FUL["Fulfillment Integration"]
        API --> LOG[("Log/Trace đã lọc")]
        ORDER --> AGG["Reporting Aggregator"]
    end
    NEAR -->|"Chỉ kết quả điểm nhận phù hợp"| APP
    FUL -->|"Địa chỉ đơn được giao"| SHIP["Đối tác giao hàng"]
    AGG -->|"Báo cáo theo vùng được review"| BI[("Analytics/BI")]
    DB -->|"Backup theo chính sách"| BACK[("Backup Storage")]
    GEN["Synthetic Test Generator"] --> TEST[("Non-production Test")]
~~~

Sơ đồ là ví dụ kiến trúc, **không phải bằng chứng các kiểm soát đã được triển khai**. Khi xây system map thật, cần kiểm chứng API contract, schema event, truy cập database, chính sách log/backup và luồng bên nhận.

### 7.1. Luồng tìm điểm nhận gần nhất

Mục đích: người dùng muốn xem địa điểm nhận hàng gần khu vực đã chọn.

- Có thể gửi **vị trí gần đúng trong một request** hoặc khu vực nhập thủ công.
- Dịch vụ trả **danh sách điểm nhận** và kết quả cần hiển thị.
- Không mặc định ghi GPS vào tài khoản người dùng hoặc gửi tới analytics.
- Nếu cần log để chẩn đoán, tránh log tọa độ đầy đủ và định danh gắn kèm nếu không có lý do cụ thể.
- Xem khả năng cache và thời gian sống của dữ liệu vị trí tạm.

### 7.2. Luồng giao hàng

Mục đích: giao một đơn tới nơi nhận được người mua xác nhận.

- Dữ liệu có thể cần: mã đơn, địa điểm nhận, hướng dẫn giao phù hợp, kênh liên hệ khi cần.
- Chỉ đối tác được giao đúng đơn mới nhận payload cần thiết.
- Không chuyển lịch sử GPS thiết bị hoặc hồ sơ mua hàng đầy đủ vì tiện tái sử dụng DTO.
- Giới hạn thời gian giữ và phạm vi bên nhận theo chính sách, hợp đồng và nghĩa vụ áp dụng.
- Sau khi hoàn thành, đánh giá dữ liệu còn cần giữ cho mục đích khác đã được xác định hay không.

### 7.3. Luồng báo cáo theo khu vực

Mục đích: đếm số đơn theo quận/tuần.

- Có thể suy ra **delivery_zone** trong vùng xử lý có quyền.
- Dịch vụ BI chỉ cần vùng, kỳ và số lượng đã tổng hợp.
- Không đưa địa chỉ nguyên văn và định danh khách vào dataset chỉ để đếm.
- Kiểm tra nhóm nhỏ và khả năng nối với nguồn khác trước khi chia sẻ.

## 8. Dùng data map và lineage để tìm dữ liệu vị trí ở mọi nơi

Khi kiểm kê Location data, đừng chỉ tìm tên cột **latitude** hoặc **longitude**. Vị trí có thể nằm trong:

- Address JSON của đơn hàng.
- Trường hướng dẫn giao có mô tả nhà/cửa.
- URL hoặc query parameter của API tìm địa điểm.
- Event chứa điểm đón/trả.
- Cell/network identifiers hoặc thông tin IP.
- Payload bên thứ ba và webhook trả về.
- Debug log, trace, exception và APM.
- Bản xuất CSV, data warehouse, BI, notebook phân tích.
- Cache, queue, dead-letter queue, retry storage.
- Backup/snapshot, staging và dữ liệu kiểm thử.
- Prompt/embedding/dataset trong pipeline phân tích hoặc AI.

### 8.1. Bảng luồng dữ liệu vị trí

| Flow ID | Nguồn → đích | Vị trí thực tế đi qua | Purpose | Kiểm soát chính |
|---|---|---|---|---|
| LOC-01 | App → Nearby Service | Khu vực nhập hoặc vị trí gần đúng | FIND_PICKUP_POINT | Không gắn lịch sử tài khoản khi không cần; TTL phù hợp |
| LOC-02 | Checkout → Order DB | Địa chỉ nhận đủ cho đơn vật lý | PHYSICAL_DELIVERY | Thu theo điều kiện, nhãn cột, phân quyền |
| LOC-03 | Order → Delivery Partner | Địa chỉ đúng đơn + liên hệ khi cần | DELIVER_ASSIGNED_ORDER | Field allowlist, recipient/record scope |
| LOC-04 | Order DB → Aggregator | Nguồn địa chỉ hoặc vùng dẫn xuất trong boundary có quyền | DELIVERY_OPERATIONS_REPORT | Projection, không xuất bản rõ sang BI |
| LOC-05 | Aggregator → BI | Vùng và số liệu tổng hợp | DELIVERY_OPERATIONS_REPORT | Review tái nhận diện và quyền xuất |
| LOC-06 | Service → Log | Metadata kỹ thuật | INCIDENT_DIAGNOSTICS | Không ghi tọa độ/địa chỉ đầy đủ theo mặc định |
| LOC-07 | DB → Backup | Bản sao dữ liệu vị trí theo nguồn | DISASTER_RECOVERY | Mã hóa, quyền restore, retention và reconcile |
| LOC-08 | Synthetic Generator → Test | Vị trí giả phục vụ kịch bản | TEST_AUTOMATION | Không copy production mặc định |

**Data lineage** cần nối được từ địa chỉ nguồn tới mã vùng và báo cáo, để biết dữ liệu dẫn xuất nào phải được kiểm tra khi mục đích hoặc chính sách xóa thay đổi.

### 8.2. Cần đánh dấu ranh giới tin cậy

Các ranh giới quan trọng là:

- Thiết bị người dùng → backend.
- Hệ thống nghiệp vụ → hệ thống logging/observability.
- Production → analytics hoặc test.
- Tổ chức → đối tác giao nhận hoặc SaaS.
- Database có địa chỉ bản rõ → dataset đã giảm độ chi tiết.
- Online store → backup hoặc archive.

Một đường đi có mã hóa TLS vẫn có thể **gửi dữ liệu thừa** tới bên nhận. Mã hóa bảo vệ kênh truyền, không thay thế đánh giá necessity và phạm vi chia sẻ.

## 9. Gắn nhãn Location data

Metadata nên lưu **loại dữ liệu**, **mức bảo vệ**, **mục đích**, **độ chi tiết**, **nguồn**, **chính sách chia sẻ và lưu giữ** bằng các thuộc tính tách biệt.

Ví dụ YAML minh họa:

~~~yaml
asset_id: sales.orders.shipping_location
asset_type: COLUMN_GROUP
data_category: LOCATION_DATA
location_subtype: DELIVERY_DESTINATION
precision_class: ADDRESS_LEVEL
source: USER_ENTERED
classification: CONFIDENTIAL
data_owner: order_data_owner
collection_purpose: PHYSICAL_DELIVERY
purpose_rules:
  - purpose_id: PHYSICAL_DELIVERY
    necessity: CONDITIONAL
    required_when: "fulfillment_method == HOME_DELIVERY"
    operations: [READ_FOR_ASSIGNED_ORDER, UPDATE_BEFORE_DISPATCH]
    recipients: [order_service, assigned_delivery_partner]
  - purpose_id: DELIVERY_OPERATIONS_REPORT
    necessity: DERIVED_AGGREGATE_ONLY
    operations: [DERIVE_ZONE_IN_CONTROLLED_BOUNDARY]
    recipients: [approved_aggregation_pipeline]
    prohibited_outputs: [RAW_ADDRESS, PRECISE_COORDINATE]
retention_policy_id: RET_ORDER_DELIVERY_LOCATION_V1
sharing_policy_id: SHARE_DELIVERY_LOCATION_V1
label_state: NEEDS_REVIEW
review_triggers:
  - NEW_PURPOSE
  - NEW_RECIPIENT
  - MORE_PRECISE_LOCATION
  - NEW_LOCATION_HISTORY
  - RETENTION_CHANGE
~~~

Đây là **schema giả định cho bài học**, không phải chuẩn YAML bắt buộc. Các ID phải trỏ tới quyết định và chính sách có thật. Trạng thái **NEEDS_REVIEW** có nghĩa là không được tự xem các quy tắc này là đã phê duyệt hoặc đã triển khai.

### 9.1. Các thuộc tính riêng cho vị trí

| Thuộc tính | Ý nghĩa |
|---|---|
| location_subtype | Địa chỉ giao, điểm nhận, vị trí thiết bị, khu vực được suy ra, quỹ đạo... |
| precision_class | ADDRESS_LEVEL, POINT_APPROXIMATE, ADMIN_AREA, GRID_CELL... |
| temporal_granularity | Một điểm theo yêu cầu, theo phút, theo ca, theo ngày... |
| source | Người dùng nhập, GPS, network, đối tác, suy luận |
| linked_identifier | Có liên kết account, order, device hoặc người không? |
| history_enabled | Có lưu nhiều điểm theo thời gian không? |
| derived_from | Asset nguồn của vùng hoặc chỉ số |
| purpose_id | Tại sao dữ liệu được thu và sử dụng? |
| recipient_scope | Ai được nhận dữ liệu, ở độ chi tiết nào? |
| retention_policy_id | Dữ liệu sẽ được giữ/xóa theo quy tắc nào? |
| assessment_reference | Hồ sơ đánh giá classification/privacy impact nào hỗ trợ quyết định? |

Một nhãn như **LOCATION_DATA** chưa đủ để tự động chặn nhân viên xem địa chỉ hoặc ngăn pipeline tạo lịch sử di chuyển. Cần nối metadata với **policy enforcement** và kiểm thử thực tế.

### 9.2. Không đưa giá trị vị trí thật vào nhãn

Nên ghi:

- asset_id = orders.shipping_location
- data_category = LOCATION_DATA
- precision_class = ADDRESS_LEVEL

Không nên đặt tên nhãn bằng một số nhà, tọa độ nhà ở hoặc mã định danh thiết bị của người dùng cụ thể. Hệ thống quản lý nhãn cũng cần giới hạn người sửa và ghi audit.

## 10. API và data contract cho Location data

Một API nên mô tả rõ khi nào nhận vị trí, mức chi tiết và bên nhận. Có thể tách endpoint tìm điểm nhận với endpoint tạo đơn thay vì truyền một object chứa toàn bộ dữ liệu thiết bị.

### 10.1. Ví dụ request ở mức gần đúng

Ví dụ JSON giả, không dùng vị trí thực của một người:

~~~json
{
  "purpose": "FIND_PICKUP_POINT",
  "search_area": {
    "type": "ADMINISTRATIVE_AREA",
    "area_code": "DEMO_DISTRICT_A"
  },
  "max_results": 10
}
~~~

Dịch vụ không cần tọa độ chính xác nếu có thể tìm theo khu vực người dùng chọn. Trường **purpose** trong request chỉ mô tả ý định ở tầng contract; **không được tin nó là bằng chứng phê duyệt**. Backend phải kiểm tra workflow, danh tính và quyền truy cập.

### 10.2. Ví dụ khi cần tọa độ theo phiên

~~~json
{
  "search_mode": "NEAR_CURRENT_LOCATION",
  "location": {
    "latitude": 10.0000,
    "longitude": 106.0000,
    "accuracy_meters": 1000,
    "observed_at": "2026-01-01T08:00:00Z"
  },
  "purpose": "FIND_PICKUP_POINT"
}
~~~

Các giá trị trên **chỉ là dữ liệu thử minh họa**; không đại diện vị trí hiện tại của ai. API cần validation nguồn và thời điểm. Nó có thể xử lý một lần và loại vị trí nguồn sau khi tạo kết quả; **không tự động lưu vào hồ sơ tài khoản**.

### 10.3. Ví dụ sai: chuyển nguyên hồ sơ người dùng

~~~json
{
  "customer": {
    "customer_id": "DEMO_USER",
    "email": "demo@example.invalid",
    "home_address": "DEMO_ADDRESS",
    "precise_location_history": ["DEMO_POINT_1", "DEMO_POINT_2"],
    "support_notes": "DEMO_PRIVATE_NOTES"
  },
  "request": "FIND_PICKUP_POINT"
}
~~~

Đây là ví dụ **anti-pattern** vì hệ thống tìm điểm nhận thường không cần email, địa chỉ nhà, lịch sử vị trí hoặc ghi chú hỗ trợ. Dù endpoint có xác thực và mã hóa, payload vẫn vi phạm nguyên tắc tối thiểu hóa nếu những trường đó không cần.

### 10.4. Hợp đồng kỹ thuật nên quy định gì?

- Purpose ID và kết quả nghiệp vụ.
- Input field allowlist, schema và điều kiện required.
- Chế độ vị trí được chấp nhận: khu vực, điểm gần đúng, địa chỉ.
- Giới hạn độ chính xác/tần suất theo chức năng.
- Thời điểm hết hạn của một vị trí ngắn hạn.
- Đầu ra và trường có thể gửi cho từng consumer.
- Yêu cầu không lưu/log bản rõ khi không cần.
- Xử lý thiếu quyền, dữ liệu cũ hoặc dữ liệu không chắc chắn.
- Chính sách versioning và đánh giá lại khi thêm field/recipient.

## 11. Kiểm soát truy cập và chia sẻ Location data

### 11.1. Quyền theo mục đích, người nhận và bản ghi

Một nhân viên hỗ trợ đơn có thể cần xem địa chỉ của **đơn được phân công**, nhưng không nên tải lịch sử địa chỉ của toàn bộ khách hàng.

Cần kết hợp:

1. Danh tính người dùng/workload được xác thực.
2. Purpose đã được phê duyệt.
3. Bản ghi hoặc khu vực thuộc phạm vi nhiệm vụ.
4. Thao tác: xem phần thông tin, sửa, xuất, định tuyến, tổng hợp.
5. Độ chi tiết được phép trả về.
6. Thời điểm và trạng thái của đơn/tác vụ.
7. Phê duyệt riêng cho export hoặc truy cập mở rộng khi phù hợp.

Giả mã minh họa:

~~~text
function authorizeLocationUse(actor, asset, purpose, operation, context):
    decision = purposeRegistry.lookup(asset.id, purpose)

    if decision is missing or decision.state != APPROVED:
        return DENY_AND_REVIEW

    if not actor.isAuthenticated:
        return DENY

    if not actor.isAssignedTo(context.orderOrTaskId):
        return DENY

    if not decision.permits(actor, operation, context):
        return DENY

    allowedPrecision = decision.precisionFor(actor, operation, context)
    allowedFields = decision.allowedFieldsFor(actor, operation)

    return ALLOW_WITH_PROJECTION(
        fields = allowedFields,
        precision = allowedPrecision,
        audit = true
    )
~~~

Đây là pseudocode về **nguyên tắc kiểm soát**, không thể dùng nguyên văn như một hệ thống phân quyền hoàn chỉnh. Purpose, assignment và role phải được xác minh từ **nguồn đáng tin cậy phía server**, không chỉ lấy chuỗi tự khai từ client.

### 11.2. Bên thứ ba

Với đối tác giao hàng, nhà cung cấp bản đồ hoặc SaaS analytics, phải xác định:

- Dữ liệu vị trí nào được gửi và lý do cần.
- Bên nhận có được dùng lại dữ liệu cho mục đích riêng không.
- Có cần định danh khách hàng hay chỉ cần mã tham chiếu.
- Có cần vị trí chính xác, lịch sử hay chỉ một điểm.
- Địa bàn và phạm vi bản ghi được nhận.
- Dữ liệu được lưu, sao chép, log, xóa hoặc trả lại thế nào.
- Điều kiện pháp lý, hợp đồng và bảo vệ áp dụng cho hoạt động chia sẻ.

Không giả định **nằm trong cùng tổ chức** thì mọi bên đều có quyền truy cập như nhau; tương tự, dùng TLS không chứng minh bên nhận được phép dùng dữ liệu.

### 11.3. Export và truy vấn hàng loạt

Một API chỉ hiển thị địa chỉ của một đơn chưa chắc an toàn nếu BI hoặc admin SQL cho phép xuất **hàng triệu tọa độ**. Cần kiểm soát cả:

- Query database và object storage.
- Event, queue, DLQ, ETL.
- BI, notebook, file CSV và dashboard.
- Backoffice, báo cáo theo nhóm và batch export.
- Tài khoản dịch vụ và khóa API của đối tác.

Với dữ liệu vị trí chi tiết, export hàng loạt có thể cần quy trình đánh giá riêng, giới hạn số lượng/thời gian và audit phù hợp.

## 12. Masking và các phép biến đổi làm giảm rủi ro

### 12.1. Khác biệt giữa masking và minimization

**Masking** giới hạn những gì một người hoặc hệ thống thấy. **Minimization** xác định phần dữ liệu nào nên được thu, xử lý hoặc giữ ngay từ đầu.

Nếu báo cáo chỉ cần số đơn theo tỉnh, thay vì xuất địa chỉ đã che một phần, nên cân nhắc **không chuyển địa chỉ vào báo cáo** và chỉ xuất mã tỉnh cùng số liệu tổng hợp.

### 12.2. Các kỹ thuật và giới hạn

| Kỹ thuật | Mục đích sử dụng | Giới hạn |
|---|---|---|
| Loại trường | Không chuyển vị trí nếu không cần | Tính năng phải còn đạt đầu ra cần thiết |
| Làm thô vị trí | Điểm → vùng; địa chỉ → quận | Ô lưới/vùng vẫn có thể nhận diện khi dữ liệu hiếm |
| Làm thô thời gian | Từng phút → theo ngày/tuần | Kết hợp nhiều kỳ vẫn có thể suy luận |
| Aggregation | Số lượng theo vùng và thời gian | Nhóm nhỏ, truy vấn lặp có thể làm lộ giá trị |
| Redaction | Bỏ địa chỉ/tọa độ khỏi log và export | Phải bao phủ tất cả đường tạo đầu ra |
| Tokenization | Thay ID gắn người bằng mã tham chiếu | Kho ánh xạ vẫn nhạy cảm |
| Encryption | Bảo vệ dữ liệu khi lưu/truyền | Không giải quyết thu thập quá mức hay purpose creep |
| Giới hạn TTL | Tự kết thúc dữ liệu vị trí tạm | Cần xử lý cả cache, queue, bản sao và lỗi job |
| Biện pháp thống kê tăng cường | Giảm lộ dữ liệu cá nhân qua tổng hợp khi thiết kế đúng | Cần đánh giá tham số, quy mô, truy vấn và độ chính xác |

### 12.3. Vì sao chỉ làm tròn tọa độ là chưa đủ?

Giả sử vị trí được làm tròn tới một ô lưới. Nếu người dùng thường xuyên di chuyển giữa ba ô cố định, tập ô lưới và thời điểm có thể vẫn tiết lộ lịch sinh hoạt.

Cần xem đồng thời:

- Độ phân giải không gian.
- Độ phân giải thời gian.
- Mật độ người trong vùng.
- Số lần quan sát và thời hạn lưu.
- Định danh ổn định đi kèm.
- Những dữ liệu khác mà bên nhận có thể dùng để đối chiếu.

Nếu cần bảo vệ thống kê trước các truy vấn lặp hoặc dữ liệu rất nhạy cảm, có thể xem phương pháp phù hợp như giới hạn truy vấn, kiểm soát ngưỡng nhóm, hoặc kỹ thuật bảo vệ riêng tư thống kê **được thiết kế và kiểm định đúng**. Không coi một phép làm tròn đơn giản là bảo đảm ẩn danh.

## 13. Retention và xóa dữ liệu vị trí

Đối với location data, **lịch sử theo thời gian** làm tác động tăng nhanh khi không có giới hạn mục đích và thời hạn lưu. Cần phân biệt dữ liệu phục vụ tác vụ tức thời với bản ghi lịch sử được giữ để làm mục đích khác.

### 13.1. Vòng đời theo mục đích

| Dữ liệu | Mục đích | Hướng retention cần đánh giá |
|---|---|---|
| Vị trí được gửi một lần để tìm điểm nhận | Trả danh sách gần vị trí | Chỉ trong phiên/request nếu không cần lưu |
| Địa chỉ của đơn đang giao | Giao đơn vật lý | Trong thời gian cần xử lý và các mục đích/nghĩa vụ lưu có căn cứ |
| Điểm vị trí của phương tiện trong ca | Điều phối ca đang chạy | Thời gian và độ chi tiết đúng nhu cầu ca |
| Lịch sử GPS phục vụ phân tích mới | Phân tích hành vi hoặc tuyến đường | Đánh giá riêng purpose, necessity, độ chi tiết và thời hạn |
| Báo cáo số đơn theo quận | Báo cáo vận hành | Retention riêng cho dataset tổng hợp sau khi đánh giá |
| Dữ liệu vị trí trong log lỗi | Chẩn đoán sự cố | Tránh lưu bản rõ; nếu thật cần phải có giới hạn và quyền rõ |

Không tự ấn định “7 ngày” hay “1 năm” cho mọi tình huống. Thời hạn chính xác phụ thuộc mục đích, nghĩa vụ áp dụng, tính cần thiết và quyết định được phê duyệt.

### 13.2. Hết mục đích không có nghĩa mọi hệ thống tự xóa

Một địa chỉ có thể xuất hiện ở:

- Orders DB và bảng phụ.
- Cache của API.
- Event bus, queue hoặc dead-letter queue.
- Kho log, APM, trace và file lỗi.
- Data warehouse, report, export CSV.
- Bản sao của đối tác vận chuyển.
- Snapshot, backup, archive.
- Staging/test hoặc dữ liệu AI nếu có.

Khi mục đích kết thúc, cần **dừng luồng sử dụng**, rà soát các lý do giữ hạn chế còn hiệu lực và xử lý dữ liệu/bản sao theo chính sách. Không kết luận “đã xóa toàn bộ” chỉ vì DELETE ở database nguồn thành công.

### 13.3. Backup và phục hồi

Bản sao lưu có thể chứa địa chỉ và lịch sử vị trí. Cần:

1. Bảo vệ tương xứng dữ liệu nguồn bằng quyền, mã hóa và quản lý khóa.
2. Ghi chu kỳ tạo và thời hạn của backup.
3. Kiểm soát ai được restore và môi trường restore.
4. Có cơ chế **reconcile quyết định xóa/hạn chế** sau restore, tránh tái sử dụng dữ liệu hết căn cứ.
5. Đảm bảo dữ liệu phục hồi không tự mở lại quyền chia sẻ đã bị thu hồi.

Cách xử lý xóa trong backup phải theo chính sách và khả năng kỹ thuật; không hứa xóa tức thì từng byte của mọi bản snapshot nếu không có khả năng xác minh.

## 14. Location data trong log, telemetry, test và AI

### 14.1. Log và trace

Vị trí có thể lọt vào log qua query string, request body, exception, debug dump hoặc payload của bên thứ ba. Đặc biệt tránh lưu **tọa độ chính xác + timestamp + account ID** như một chuỗi nhật ký mặc định.

Với API tìm điểm nhận, log có thể chỉ cần:

- Route chuẩn hóa.
- Loại yêu cầu (tìm theo khu vực hay theo vị trí).
- Trạng thái và mã lỗi.
- Latency, trace ID được kiểm soát.
- Kết quả kỹ thuật cần để chẩn đoán.

Nếu phải ghi thông tin không gian cho mục đích chẩn đoán đã được duyệt, cần đánh giá xem **mã khu vực hoặc mã lỗi** có đủ không, trước khi ghi điểm chính xác.

### 14.2. Staging và test

Không nên sao chép mặc định toàn bộ lịch sử GPS hoặc địa chỉ khách hàng thật sang môi trường phát triển. Các bài kiểm thử định tuyến có thể sử dụng:

- Bộ địa chỉ và tọa độ **giả**.
- Các trường hợp biên của vùng dịch vụ.
- Vị trí ngoài phạm vi hoặc thiếu thông tin.
- Tọa độ không hợp lệ/không chắc chắn.
- Dữ liệu chuyển vùng, thay đổi khu vực hành chính.
- Tập đường giả định hoặc mạng địa điểm mẫu.

Nếu một ngoại lệ thực sự cần dữ liệu production, phải có quyết định về mục đích, lượng dữ liệu, quyền, môi trường, thời hạn và cơ chế xóa.

### 14.3. Analytics và AI

Location data có thể đi vào feature store, prompt, embedding, tập huấn luyện, log đánh giá hoặc checkpoint. Cần hỏi:

- Có cần tọa độ chính xác hay chỉ vùng, khoảng cách hoặc cờ thuộc khu vực?
- Mục đích phân tích/huấn luyện mới đã được đánh giá chưa?
- Có thể dùng synthetic hoặc dữ liệu tổng hợp không?
- Đối tác/model provider nhận dữ liệu gì và có giữ/dùng lại không?
- Tập dữ liệu dẫn xuất có suy ra nơi ở, công việc hoặc mẫu hành vi không?
- Retention và xóa ở dữ liệu gốc, feature, embedding và log được quản lý thế nào?

**Embedding hoặc dữ liệu đã bỏ tên không tự động là dữ liệu vô danh.** Cần đánh giá khả năng suy luận, liên kết, tái nhận diện và phạm vi bên nhận.

## 15. Tình huống thực hành: ứng dụng giao hàng và bản đồ nhu cầu

Giả định một nền tảng bán hàng có các chức năng:

- Người mua đặt sản phẩm vật lý và cung cấp địa chỉ giao.
- Đối tác vận chuyển nhận danh sách đơn được phân công.
- Ứng dụng có nút “Tìm điểm nhận gần tôi”.
- Bộ phận báo cáo muốn biết số đơn theo quận/tuần.
- Nhóm sản phẩm đề xuất bật GPS nền của khách hàng “để tăng độ chính xác địa bàn”.
- Nhóm kỹ thuật muốn lưu mọi request location vào log và sao chép production database vào staging.

### 15.1. Bước 1 — Chia mục đích

| Purpose ID | Kết quả | Dữ liệu cần đánh giá |
|---|---|---|
| PHYSICAL_DELIVERY | Giao đúng đơn tới địa điểm đã chọn | Địa chỉ giao và liên hệ khi cần |
| FIND_PICKUP_POINT | Trả danh sách điểm nhận gần một khu vực | Khu vực nhập hoặc vị trí gần đúng trong phiên |
| OPERATIONS_REPORTING | Đếm đơn theo quận và tuần | Mã quận, kỳ và số lượng tổng hợp |
| INCIDENT_DIAGNOSTICS | Xác định lỗi API và thời gian phản hồi | Metadata kỹ thuật, không mặc định cần tọa độ bản rõ |
| TEST_AUTOMATION | Kiểm tra tính đúng của chức năng định tuyến | Bộ dữ liệu giả với tình huống biên |

“Thu GPS nền để tăng độ chính xác” chưa nêu đầu ra nào không thể đạt bằng dữ liệu ít xâm phạm hơn. Phải **đánh giá lại đề xuất** trước khi kích hoạt.

### 15.2. Bước 2 — Bảng dữ liệu tối thiểu

| Trường | Giao đơn | Tìm điểm nhận | Báo cáo theo quận/tuần |
|---|---|---|---|
| order_id | Cần theo nhiệm vụ | Không cần nếu chỉ tìm địa điểm | Không cần trong kết quả tổng |
| full_shipping_address | Có thể cần cho giao tận nhà | Không cần khi chỉ cần khu vực đang tìm | Không cần ở đầu ra |
| device_gps_current | Không mặc định cần nếu có địa chỉ giao | Có điều kiện nếu người dùng chọn tìm gần vị trí | Không cần |
| device_gps_history | Không cần theo yêu cầu đã nêu | Không cần | Không cần |
| delivery_zone | Có thể dùng hỗ trợ phân tuyến | Có thể dùng vùng tìm | Cần cho thống kê |
| delivery_timestamp | Cần cho trạng thái vận hành theo mục đích | Không cần | Chỉ cần độ chi tiết tuần |
| customer_email | Có thể cần liên hệ theo kênh phù hợp | Không cần | Không cần |
| status | Cần | Không cần | Cần để phân loại kết quả giao |

Bảng là quyết định minh họa. Khi một tác vụ khác phát sinh, phải ghi rõ purpose và đánh giá lại, không âm thầm chuyển dữ liệu từ luồng này sang luồng kia.

### 15.3. Bước 3 — Rủi ro và kiểm soát

| Rủi ro | Tác động | Cách giảm thiểu |
|---|---|---|
| GPS nền liên tục | Theo dõi hành vi không cần cho mục đích đã nêu | Không thu; chỉ một lần khi người dùng chọn tìm |
| Đối tác nhận toàn bộ lịch sử địa chỉ | Lộ nơi ở và thông tin ngoài đơn được giao | Theo assignment, field allowlist, quyền và hợp đồng |
| Báo cáo chứa tọa độ từng đơn | Có thể suy luận danh tính/khu vực cư trú | Tạo vùng và tổng hợp trong boundary được phép |
| Log giữ vị trí và account ID | Tạo kho dữ liệu vị trí thứ cấp | Redact hoặc không log bản rõ, hạn lưu rõ |
| Snapshot production sang staging | Nhân dữ liệu thật tới môi trường khác | Synthetic data; ngoại lệ có kiểm soát |
| Backup phục hồi dữ liệu hết hạn | Tái sử dụng dữ liệu đã hết căn cứ | Reconcile trạng thái xóa sau restore |
| Mã vùng được công bố theo nhóm hiếm | Có nguy cơ tái nhận diện | Review nhóm nhỏ, độ chi tiết và khả năng kết hợp |

### 15.4. Bước 4 — Kết quả thiết kế mong muốn

- API tìm điểm nhận hoạt động với khu vực do người dùng chọn, không bắt buộc GPS.
- Nếu người dùng chọn GPS, chỉ dùng dữ liệu cần trong phiên, tránh tạo lịch sử gắn tài khoản.
- Dịch vụ giao hàng chỉ nhận đơn đã được giao cùng địa điểm cần thiết.
- BI nhận vùng/tuần và số liệu tổng hợp đã được review.
- Log không chứa tọa độ hoặc địa chỉ bản rõ nếu không có nhu cầu đã duyệt.
- Test dùng dữ liệu giả; snapshot và backup có chính sách riêng.
- Data map và policy registry liên kết được các luồng với owner, purpose, classification, retention và bằng chứng kiểm thử.

## 16. Kiểm thử Location data trong hệ thống

### 16.1. Kiểm thử điều kiện thu

~~~text
GIVEN user chooses pickup at a selected store
WHEN  checkout is submitted
THEN  home_delivery_address is not required
AND   no device GPS collection is triggered for delivery

GIVEN user does not grant location permission
WHEN  user opens nearby pickup search
THEN  user can choose an area manually when supported
AND   no background tracking is started
~~~

### 16.2. Kiểm thử necessity và phân quyền

~~~text
GIVEN purpose = OPERATIONS_REPORTING
WHEN  reporting_service requests raw location history
THEN  access is denied
AND   only approved aggregate fields are available

GIVEN delivery_partner is assigned to order A only
WHEN  partner requests shipping_location of order B
THEN  access is denied
AND   a safe audit event is recorded
~~~

### 16.3. Kiểm thử không để rò vào log và test

~~~text
GIVEN a request contains controlled fake coordinates and address markers
WHEN  the application handles success and error paths
THEN  raw markers do not appear in approved log sinks
AND   error responses contain no raw location payload

GIVEN non_production_location_dataset is generated
WHEN  provenance checks are executed
THEN  records are synthetic or have a documented approved exception
~~~

Dùng dữ liệu giả có thể nhận diện trong môi trường thử được kiểm soát. Không đưa tọa độ nhà riêng hoặc thông tin khách production thật vào kiểm thử nhằm tìm dấu rò.

### 16.4. Kiểm thử retention và thay đổi mục đích

~~~text
GIVEN an ephemeral nearby_search location has completed its purpose
WHEN  cleanup executes
THEN  temporary records are deleted or expired by approved policy
AND   no unapproved long-term history is created

GIVEN a new analytics consumer requests exact coordinates
WHEN  data contract is updated
THEN  purpose, necessity, classification and sharing decisions
      must be reviewed before the consumer is enabled

GIVEN a database backup is restored
WHEN  the application resumes processing
THEN  current access restrictions and deletion decisions are reconciled
~~~

Các ví dụ mô tả yêu cầu kiểm thử; **không suy ra quyền và chính sách đã tồn tại trong hệ thống thật** chỉ vì bài kiểm thử được viết ra.

### 16.5. Chỉ số theo dõi

| Chỉ số | Ý nghĩa |
|---|---|
| Tỷ lệ location field có purpose/necessity và owner | Có giải trình được vì sao thu dữ liệu? |
| Số tính năng thu vị trí nền | Có chức năng theo dõi ngoài phiên cần đánh giá? |
| Tỷ lệ luồng có precision phù hợp mục đích | Có gửi điểm chính xác khi chỉ cần vùng? |
| Số location field xuất ngoài allowlist | Có over-sharing trong API/event/export? |
| Số dấu hiệu vị trí chính xác trong log/test | Có tạo bản sao vị trí ngoài thiết kế? |
| Số bên nhận có quyền đọc lịch sử chi tiết | Bề mặt khai thác và người nhận |
| Tỷ lệ retention/xóa hoàn thành theo purpose | Có kết thúc vòng đời đúng chính sách? |
| Số dataset dẫn xuất thiếu lineage/review | Có khả năng tái nhận diện chưa được đánh giá? |
| Số lần thay đổi mục đích/recipient không có review | Chính sách có bị vượt qua khi tích hợp mới? |

## 17. Sai lầm phổ biến

| Sai lầm | Vì sao gây rủi ro | Hướng xử lý |
|---|---|---|
| “Location chỉ là latitude/longitude” | Bỏ sót địa chỉ, dấu hiệu mạng, vùng và vị trí suy luận | Kiểm kê nhiều dạng nguồn/vị trí |
| “Cấp permission là đủ căn cứ dùng dữ liệu” | Nhầm quyền kỹ thuật với điều kiện xử lý | Tách OS permission, purpose, legal review và policy |
| “GPS chính xác hơn thì luôn tốt hơn” | Thu quá chi tiết, khó quản trị bản sao | Chọn độ chính xác đủ cho đầu ra |
| “Đã làm tròn tọa độ thì vô danh” | Chuỗi vị trí vẫn có thể liên kết/tái nhận diện | Đánh giá không gian, thời gian và nguồn phụ |
| “Chỉ lấy vị trí hiện tại thì không nhạy cảm” | Một điểm gắn người và thời điểm vẫn có thể gây hại | Phân loại theo bối cảnh |
| “Chỉ giữ device ID, không giữ tên” | Device ID vẫn tạo liên kết nhiều bản ghi | Kiểm tra khả năng nhận diện và thời hạn |
| “Địa chỉ giao cần cho tất cả bộ phận” | Mở quyền và bên nhận ngoài purpose | Assignment, view theo tác vụ, projection |
| “Báo cáo theo vùng cần toàn bộ GPS” | Thường không cần dữ liệu thô ở đầu ra | Tổng hợp trong môi trường được kiểm soát |
| “Ẩn địa chỉ trên UI là đã masking” | API, SQL và export vẫn có bản rõ | Kiểm soát tại server và data layer |
| “TLS làm việc chia sẻ trở nên hợp lệ” | TLS không kiểm tra purpose/recipient | Xác minh phạm vi chia sẻ và field allowlist |
| “Log chỉ là metadata kỹ thuật” | Log có thể chứa tọa độ, IP và ID | Redaction, TTL, hạn chế export |
| “Staging không ảnh hưởng privacy” | Dữ liệu production có thể lan sang nơi quyền rộng | Synthetic data và ngoại lệ có kiểm soát |
| “Xóa DB là xóa toàn bộ” | Còn cache, queue, BI, backup, đối tác | Data map và quy trình xóa nhiều nơi |
| “Vị trí suy ra luôn ít nhạy cảm hơn tọa độ” | Nhãn nhà/nơi làm việc có thể rất nhạy cảm | Đánh giá cả dữ liệu dẫn xuất |
| “Location data luôn có cùng classification” | Rủi ro khác theo nội dung, bối cảnh và tác động | Phân loại theo asset và luồng |
| “Có thể giữ lịch sử để dùng sau” | Tăng nguy cơ purpose creep và tái nhận diện | Retention theo mục đích và minh chứng nhu cầu |

## 18. Bài tập thực hành

Một ứng dụng cung cấp tính năng **tìm cửa hàng gần nhất**, **giao đơn** và **báo cáo nhu cầu theo khu vực**. Nhóm sản phẩm đề xuất thu vị trí thiết bị mỗi 30 giây khi ứng dụng mở, lưu 12 tháng và đưa toàn bộ tọa độ vào kho BI. Nhóm phát triển muốn dùng snapshot production để kiểm thử tìm đường. Đối tác giao hàng đề nghị nhận danh sách mọi địa chỉ từng dùng của khách để “xử lý nhanh”.

### Yêu cầu

1. Viết **ba purpose statement** cụ thể cho ba chức năng; phân biệt đầu ra và bên nhận.
2. Với từng mục đích, chọn dữ liệu vị trí tối thiểu cần thiết: khu vực người dùng chọn, điểm vị trí theo phiên, địa chỉ giao, mã vùng hay lịch sử GPS.
3. Đánh giá **rủi ro privacy/security** nếu thu vị trí mỗi 30 giây và giữ 12 tháng; không mặc định thời hạn này phù hợp.
4. Xây ma trận classification cho địa chỉ giao, vị trí theo phiên, lịch sử thiết bị và số liệu tổng hợp.
5. Đề xuất data map có ít nhất các nút: app, API, đơn hàng, đối tác, warehouse, log, backup và test.
6. Thiết kế kiểm soát để đối tác chỉ xem đơn được phân công và BI không lấy bản rõ không cần.
7. Viết ba kiểm thử cho permission, export, log và retention.
8. Đề xuất bằng chứng để xác nhận hiệu quả giảm rủi ro sau triển khai.

### Gợi ý lời giải

| Chức năng | Mục đích | Thiết kế ít dữ liệu hơn |
|---|---|---|
| Tìm cửa hàng | Trả danh sách cửa hàng gần địa bàn người dùng yêu cầu | Cho nhập khu vực; GPS theo phiên là lựa chọn có điều kiện, không tạo lịch sử |
| Giao đơn | Đưa đúng kiện tới địa chỉ được chỉ định | Lưu địa chỉ cần cho đơn; đối tác chỉ đọc đúng đơn với quyền hạn chế |
| Báo cáo nhu cầu | Tổng hợp số đơn theo vùng/kỳ | Mã vùng và số liệu tổng; không xuất tọa độ từng người sang BI |

**Vị trí mỗi 30 giây trong 12 tháng** tạo lượng lớn lịch sử có khả năng suy luận thói quen và liên kết cá nhân. Yêu cầu phải được đánh giá dựa trên nhu cầu cụ thể và điều kiện xử lý; phương án ít dữ liệu hơn có thể là chỉ thu một lần theo thao tác hoặc không thu GPS.

**Đối tác** không được mặc nhiên nhận mọi địa chỉ lịch sử. Chỉ dữ liệu cần cho những đơn được giao và trong thời hạn được xác định mới có cơ sở để xem xét. Hệ thống phải thực thi kiểm tra assignment, purpose và field allowlist.

**Test** nên dùng địa chỉ/tọa độ giả có nhiều trường hợp biên. Nếu xuất production theo ngoại lệ, cần phạm vi, quyền, thời hạn, kiểm soát và phê duyệt riêng.

**Bằng chứng kiểm chứng** gồm schema API/event, kết quả kiểm thử quyền, dữ liệu mẫu đã giả, kiểm tra log, lineage dataset BI, cấu hình retention và kết quả tác vụ xóa.

## 19. Checklist cho Location data

- [ ] Đã nhận diện các dạng vị trí: địa chỉ, tọa độ, vùng, network-derived, vị trí suy luận và lịch sử.
- [ ] Có mục đích xử lý cụ thể, owner và điều kiện được phép xử lý theo bối cảnh áp dụng.
- [ ] Từng trường có necessity theo purpose, operation, recipient và thời điểm.
- [ ] Đã xem phương án khu vực/người dùng nhập thay GPS chính xác khi đủ cho mục tiêu.
- [ ] Độ chính xác, tần suất, thời gian và tính liên tục được giới hạn theo chức năng.
- [ ] Có kiểm soát permission của nền tảng và phương án khi người dùng từ chối/thu hồi quyền phù hợp.
- [ ] Classification được quyết định theo rủi ro dữ liệu và khả năng liên kết, không chỉ dựa tên cột.
- [ ] Dữ liệu dẫn xuất sau ghép nguồn/coarsening/tổng hợp có đánh giá rủi ro riêng.
- [ ] Metadata lưu data category, precision, source, purpose, owner, recipients, retention và review state.
- [ ] Quyền truy cập theo bản ghi/nhiệm vụ; có masking/field projection và hạn chế export.
- [ ] Đối tác chỉ nhận dữ liệu vị trí cần thiết trong phạm vi đã đánh giá.
- [ ] API, event, BI, log, cache, queue, backup, test và dữ liệu AI được đưa vào data map.
- [ ] Log và error response không lộ vị trí chính xác/định danh không cần thiết.
- [ ] Có retention policy, xử lý xóa và kiểm soát phục hồi bản sao.
- [ ] Có kiểm thử từ chối truy cập, over-sharing, dữ liệu thừa, bản sao và thay đổi mục đích.
- [ ] Có cơ chế review khi tăng độ chính xác, thêm lịch sử, bên nhận, mục đích hoặc thời hạn.

**Ghi nhớ:** **Location data** không chỉ là một cặp tọa độ; **vị trí + thời gian + định danh + lịch sử** có thể tạo thông tin rất nhạy cảm. Phân loại đúng phải xét tác động và khả năng tái nhận diện; tối thiểu hóa đúng phải lựa chọn **mức vị trí, tần suất, phạm vi và thời hạn thực sự cần cho mục đích**. Chính sách chỉ hiệu quả khi được thực thi tại API, database, event, đối tác, log, backup, test và các tập dữ liệu dẫn xuất, rồi được xác minh bằng kiểm thử và bằng chứng vận hành.
