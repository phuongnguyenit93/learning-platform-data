# Dữ liệu vị trí và thói quen của trẻ em: nhận diện rủi ro và thiết kế bảo vệ quyền riêng tư

> **Chương:** Trẻ em và dữ liệu nhạy cảm  
> **Học phần:** SECURITY_DATA_PROTECTION_PRIVACY — bảo vệ quyền riêng tư trong suốt vòng đời dữ liệu cá nhân: xác định mục đích, giảm thu thập, thông báo minh bạch, thực hiện quyền của chủ thể dữ liệu, Privacy by Design, quản lý chia sẻ, lưu giữ, xóa dữ liệu và đánh giá tác động quyền riêng tư.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **dữ liệu vị trí trực tiếp** với **dữ liệu thói quen hoặc vị trí suy luận** của trẻ em.
2. Giải thích vì sao lịch sử vị trí, giờ giấc và tổ hợp các sự kiện thường có thể tiết lộ trường học, nơi ở, người chăm sóc, tình trạng sức khỏe hoặc các mối quan hệ dù không chứa tên trẻ.
3. Nhận diện các nguy cơ từ **theo dõi liên tục, lập hồ sơ hành vi, tái nhận diện, truy cập sai người, tiết lộ cho bên thứ ba** và lạm dụng chức năng giám sát trẻ.
4. Lựa chọn cách thiết kế ít xâm phạm hơn cho ứng dụng giáo dục, thiết bị đeo, vận chuyển học sinh, trò chơi và tính năng an toàn.
5. Tổ chức quyền truy cập, thông báo, thời hạn lưu, xóa và xử lý yêu cầu của trẻ hoặc người đại diện hợp lệ theo bối cảnh pháp lý.
6. Xây dựng các kịch bản kiểm thử, ma trận rủi ro và tiêu chí chấp nhận trước khi đưa sản phẩm vào sử dụng.

## 2. “Vị trí và thói quen” gồm những dữ liệu nào?

**Dữ liệu vị trí** mô tả nơi thiết bị, tài khoản hoặc người dùng ở một thời điểm; **dữ liệu thói quen** phản ánh hành vi lặp lại, nhịp sinh hoạt, lựa chọn và hoạt động theo thời gian. Dữ liệu vị trí có thể tạo ra dữ liệu thói quen, và ngược lại: lịch đăng nhập hoặc thời gian lên xe buýt có thể giúp suy đoán trẻ đang ở đâu dù ứng dụng không sử dụng GPS.

| Nhóm dữ liệu | Ví dụ | Điều có thể suy ra |
|---|---|---|
| **Tọa độ và định vị trực tiếp** | GPS, vị trí qua Wi-Fi/mạng di động, dấu thời gian, độ chính xác | Hành trình, nơi xuất phát, điểm đến, vị trí hiện tại |
| **Vùng địa lý** | Quận, vùng lân cận, điểm đón xe, vùng geofence | Khu vực sống/học tập; nơi trẻ thường xuất hiện |
| **Thời gian và sự kiện** | Giờ đến trường, giờ lên xe, thời điểm mở ứng dụng | Lịch học, khoảng thời gian ở nhà một mình, nhịp sinh hoạt |
| **Dữ liệu vận động** | Số bước, quãng đường, thời gian tập luyện, dữ liệu thiết bị đeo | Giờ ngủ, tập luyện, hoạt động thể chất; đôi khi suy luận tình trạng sức khỏe |
| **Tương tác trên ứng dụng** | Video đã xem, trò chơi đã chơi, bài học, lượt chạm, tìm kiếm | Sở thích, khó khăn học tập, thói quen sử dụng và các chủ đề nhạy cảm |
| **Quan hệ và tiếp xúc** | Lịch hẹn, bạn đồng hành, địa điểm gặp, nhóm sinh hoạt | Quan hệ xã hội, người chăm sóc, lớp học, nhóm bạn |
| **Đặc trưng thiết bị và mạng** | IP, Wi-Fi/Bluetooth gần đó, ID thiết bị, thông tin kết nối | Vùng địa lý gần đúng, tần suất đến một nơi, liên kết nhiều phiên hoạt động |

**Ví dụ:** Một ứng dụng xe đưa đón chỉ lưu giờ lên/xuống xe tại điểm đón cố định. Khi ghép với lịch học và danh sách lớp, dữ liệu có thể cho thấy trẻ thường vắng nhà vào khung giờ nào. Không có cột “GPS” vẫn có rủi ro vị trí.

### 2.1. Dữ liệu gốc và dữ liệu suy luận

Một số sản phẩm giữ dữ liệu thô; sản phẩm khác biến dữ liệu thô thành nhãn “ở nhà”, “đã tới trường”, “thường rời trường muộn”, “ít vận động” hoặc “có dấu hiệu quan tâm chủ đề X”.

**Dữ liệu suy luận cũng cần được đánh giá** vì có thể ảnh hưởng đến trẻ và có thể sai. Không nên đối xử với nhãn dự đoán như sự thật chắc chắn về trẻ, nhất là khi dùng để đánh giá, xếp loại, khuyến nghị hoặc thông báo cho người khác.

### 2.2. Không đồng nhất dữ liệu “không có tên” với dữ liệu vô danh

Một chuỗi các điểm thường xuyên xuất hiện ở nhà, trường học và câu lạc bộ có thể rất đặc trưng. Dù mã tài khoản đã thay bằng token, người có dữ liệu bên ngoài có thể đối chiếu lịch và địa điểm để nhận ra trẻ. Khi đã nối được một phần chuỗi, những điểm đến khác trong chuỗi cũng có thể bị tiết lộ.

## 3. Vì sao trẻ em cần sự bảo vệ thận trọng hơn?

Trẻ có thể chưa có đủ khả năng hiểu toàn bộ hệ quả dài hạn của việc chia sẻ dữ liệu; quyền quyết định và điều kiện sử dụng còn chịu ảnh hưởng của người lớn, trường học hoặc nền tảng. Dữ liệu tích lũy từ thời thơ ấu có thể tồn tại lâu, cho phép xây dựng hồ sơ khi trẻ lớn lên.

Các tác động cần cân nhắc:

- **An toàn thể chất:** Rò rỉ vị trí hiện tại, tuyến đi học hoặc điểm đón thường lệ có thể giúp người không được phép tìm đến trẻ.
- **Theo dõi và kiểm soát quá mức:** Lịch sử hoạt động quá chi tiết có thể được dùng để giám sát, gây áp lực hoặc hạn chế quyền tự chủ phù hợp với lứa tuổi.
- **Phân biệt đối xử hoặc định kiến:** Nhãn “hay đi muộn”, “ít vận động”, “học yếu” có thể thiếu bối cảnh và bị dùng sai mục đích.
- **Tiết lộ thông tin đặc biệt riêng tư:** Địa điểm khám bệnh, tư vấn tâm lý, hoạt động tôn giáo hoặc cộng đồng có thể bộc lộ các khía cạnh mà trẻ không muốn chia sẻ.
- **Ảnh hưởng lâu dài:** Hồ sơ hành vi có thể được giữ lại, kết hợp với quảng cáo, đánh giá học tập hoặc hồ sơ tài khoản về sau.
- **Dữ liệu của người khác:** Lịch di chuyển của trẻ cũng có thể tiết lộ nơi ở và hoạt động của người chăm sóc, anh chị em hoặc bạn bè.

**Không phải mọi hoạt động sử dụng vị trí cho trẻ đều không phù hợp.** Theo dõi chuyến xe học sinh hoặc cung cấp cảnh báo khẩn cấp có thể có ích. Câu hỏi là hệ thống có **mục đích thực sự cần thiết, phạm vi tương xứng, quyền truy cập phù hợp và giới hạn rõ ràng** hay không.

## 4. Các rủi ro điển hình khi thu thập vị trí và thói quen

| Rủi ro | Cơ chế | Tác động có thể xảy ra |
|---|---|---|
| **Lộ vị trí trực tiếp** | Chia sẻ bản đồ theo thời gian thực hoặc đường dẫn có thể đoán/truyền tiếp | Người lạ hoặc người không được phép biết trẻ đang ở đâu |
| **Suy ra địa chỉ nhà/trường** | Phân tích các điểm dừng lặp lại qua nhiều ngày | Xác định nhà ở, trường, tuyến đi học dù không có địa chỉ trong hồ sơ |
| **Tái nhận diện** | Ghép thời gian, vị trí, trường/lớp, ảnh hoặc dữ liệu công khai | Nối bản ghi giả danh với một trẻ cụ thể |
| **Lập hồ sơ hành vi** | Gom lịch sử di chuyển, thời lượng ứng dụng, thời gian ngủ/học | Suy diễn quá mức, gắn nhãn không chính xác, hạn chế cơ hội |
| **Lạm dụng quyền người giám hộ** | Vai trò có quyền xem mọi vị trí mọi lúc, tài khoản chia sẻ hoặc bị chiếm quyền | Giám sát trái mong muốn, xung đột gia đình hoặc nguy cơ từ người có hành vi gây hại |
| **Lộ qua thông báo** | Push notification hiển thị địa điểm chi tiết trên màn hình khóa | Người cầm hoặc nhìn thấy thiết bị có thể biết lịch trình của trẻ |
| **Bên thứ ba tiếp cận** | SDK analytics/quảng cáo, dịch vụ bản đồ, đối tác nhận log đầy đủ | Dùng dữ liệu cho mục đích ngoài tính năng đã giải thích |
| **Lưu giữ quá lâu** | Giữ lịch sử tọa độ vô hạn cho “debug” hoặc “cải tiến sản phẩm” | Rủi ro gia tăng theo thời gian, khó đáp ứng yêu cầu xóa |
| **Suy luận sai** | Cảm biến báo sai vị trí, thiết bị cho mượn, tài khoản dùng chung | Cảnh báo nhầm, đánh giá nhầm hành vi của trẻ |

Một hệ thống có thể gặp **nhiều rủi ro cùng lúc**. Ví dụ, báo cáo “đi học muộn” gửi qua thông báo cho người lớn vừa có thể dựa trên vị trí không chính xác, vừa tiết lộ thời điểm trẻ chưa đến trường nếu điện thoại của người nhận bị lộ.

## 5. Mức độ chi tiết, tần suất và thời gian lưu quyết định nhiều đến rủi ro

Không chỉ nội dung dữ liệu mà **mật độ thu thập** cũng quan trọng.

| Thiết kế | Ví dụ | Rủi ro cần xem xét |
|---|---|---|
| **Không dùng vị trí thiết bị** | Người dùng tự chọn trường hoặc địa điểm trên bản đồ | Có thể đủ cho nhiều chức năng tìm kiếm; tránh truy cập cảm biến |
| **Lấy một lần, gần đúng** | Xác định khu vực để xem cơ sở giáo dục lân cận | Rủi ro thấp hơn việc theo dõi dài hạn, nhưng vẫn cần quản lý việc chia sẻ |
| **Sự kiện trạng thái** | “Xe đã đến điểm đón” hoặc “Đã hoàn thành chuyến đi” | Ít chi tiết hơn quỹ đạo GPS, song thời điểm/sự kiện vẫn có thể nhạy cảm |
| **Vị trí theo khoảng thời gian** | Cập nhật theo chuyến xe đã được kích hoạt | Cần giới hạn theo phiên, người xem, độ chính xác và tự động kết thúc |
| **Vị trí liên tục trong nền** | Ghi tọa độ cả ngày, kể cả ngoài giờ học | Có thể tạo hồ sơ hành trình sâu, cần đánh giá tính thực sự cần thiết |
| **Lưu toàn bộ lịch sử nhiều năm** | Dữ liệu đi lại được giữ cho phân tích tương lai | Dễ bị liên kết, lạm dụng mục đích, rò rỉ và khó xóa |

**Minh họa:** Giả sử ứng dụng chỉ cần báo “xe đã đến điểm đón”. Một sự kiện trạng thái từ hệ thống xe được xác minh có thể đủ; thu GPS chính xác của điện thoại từng học sinh mỗi 5 giây trong cả ngày là phạm vi hoàn toàn khác. Số giây chỉ là ví dụ, không phải ngưỡng kỹ thuật hoặc pháp lý.

### 5.1. Giảm độ chính xác không tự động tạo ẩn danh

Làm tròn tọa độ, đổi thành ô lưới hay khu vực rộng có thể giảm lộ vị trí nhưng vẫn có thể xác định trẻ trong nhóm ít người, đặc biệt nếu kèm **thời gian chính xác, lớp học hoặc tài khoản ổn định**. Cần đánh giá cả tổ hợp dữ liệu, nguồn phụ trợ và phạm vi truy cập.

### 5.2. Sự kiện lặp lại có thể là dữ liệu lịch trình

Một cờ `arrived_at_school=true` theo từng ngày tưởng như rất gọn. Nếu lưu kèm thời gian chi tiết và định danh ổn định trong nhiều tháng, nó tạo thành lịch sử đi học. Cần cân nhắc thời gian lưu sự kiện và cách tổng hợp cho từng mục đích khác nhau.

## 6. Xác định mục đích trước khi quyết định thu thập

Privacy by Design bắt đầu bằng câu hỏi: **Tính năng đang giải quyết nhu cầu gì của trẻ, gia đình hoặc nhà trường?**

| Chức năng | Nhu cầu thực tế | Thiết kế ít dữ liệu hơn có thể cân nhắc |
|---|---|---|
| Tìm hoạt động ngoại khóa gần nhà | Hiển thị kết quả trong khu vực | Nhập khu vực bằng tay; không lưu tọa độ thô |
| Thông báo xe đưa đón | Biết xe đã tới/đang đến điểm đón | Theo dõi vị trí **xe**, hiển thị trạng thái điểm đón, không thu hành trình điện thoại trẻ |
| Điểm danh học sinh | Xác nhận có mặt trong buổi học | Điểm danh theo sự kiện hợp lệ; tránh lưu hành trình trước/sau giờ học |
| Chia sẻ vị trí khi gặp sự cố | Hỗ trợ trong khoảng thời gian khẩn cấp | Chia sẻ tạm thời, người nhận được xác thực, tự động hết hạn |
| Thống kê thời gian học | Cung cấp số phút học trong app | Chỉ ghi số lượng tổng hợp theo phiên; không cần vị trí |
| Thiết bị đeo sức khỏe/thể thao | Theo dõi hoạt động được chọn | Tính chỉ số tại thiết bị, giữ kết quả cần thiết, hạn chế raw sensor stream |
| Gợi ý nội dung học tập | Dùng lịch sử bài đã làm | Thu tín hiệu liên quan mục tiêu học tập, không dùng dấu vết định vị |

Nếu một chức năng có thể chạy bằng dữ liệu có độ chi tiết thấp hơn, cần có **lý do rõ ràng** trước khi chọn dữ liệu chính xác hoặc giữ lịch sử dài hạn.

## 7. Thu thập đúng lúc, có giới hạn và xử lý khi bị từ chối

### 7.1. Quyền hệ điều hành và lựa chọn xử lý

Android/iOS có thể cung cấp các trạng thái quyền vị trí như **chính xác/gần đúng, trong khi dùng ứng dụng, một lần hoặc cho phép truy cập nền**, tùy nền tảng và phiên bản. Đây là quyền kỹ thuật để gọi API, **không tự động cho phép mọi mục đích dùng và chia sẻ dữ liệu**.

Ngoài kiểm tra quyền từ hệ điều hành, sản phẩm phải xem xét:

- Căn cứ xử lý phù hợp quy định áp dụng và mức độ trưởng thành của trẻ.
- Vai trò của trẻ, cha mẹ/người giám hộ hợp lệ và tổ chức giáo dục trong quyết định.
- Thông báo riêng tư dễ hiểu và cách thay đổi lựa chọn theo ngữ cảnh.
- Giới hạn dữ liệu mà ứng dụng thực sự xử lý sau khi đã có quyền kỹ thuật.

Không áp dụng một **ngưỡng tuổi hoặc mô hình đồng ý duy nhất** cho mọi quốc gia. Độ tuổi, quyền của người đại diện, điều kiện cung cấp dịch vụ và trường hợp ngoại lệ có thể khác nhau theo pháp luật và mục đích.

### 7.2. Luồng thiết kế đề xuất

~~~mermaid
flowchart TD
    A["Người dùng chọn chức năng cần vị trí"] --> B{"Có cách ít xâm phạm hơn?"}
    B -->|Có| C["Nhập khu vực / dùng trạng thái chuyến xe / xử lý tại thiết bị"]
    B -->|Không| D["Giải thích rõ mục đích, phạm vi và thời gian"]
    D --> E["Kiểm tra quyền, lựa chọn và căn cứ xử lý phù hợp"]
    E --> F{"Được phép thực hiện?"}
    F -->|Không| G["Từ chối truy cập, cho phương án thay thế hoặc hỗ trợ"]
    F -->|Có| H["Lấy dữ liệu tối thiểu, chỉ trong phiên cần thiết"]
    H --> I["Giảm độ chi tiết và giới hạn bên nhận"]
    I --> J["Dừng thu thập khi hoàn thành"]
    J --> K["Lưu/xóa theo thời hạn, kiểm tra quyền truy cập"]
    C --> K
~~~

Sơ đồ nêu nguyên tắc, chưa phải quy trình pháp lý đầy đủ. Phải xử lý cả khi quyền bị thu hồi giữa phiên, người dùng đổi tài khoản, thiết bị mất mạng hoặc hệ điều hành tự giới hạn quyền.

### 7.3. Không trừng phạt việc từ chối một quyền không cần thiết

Nếu trẻ chỉ muốn xem bài tập hoặc xem thời khóa biểu, chức năng đó không nên bị khóa vì trẻ/đại diện không chấp nhận theo dõi vị trí nền mà chức năng không cần. Với chức năng bắt buộc có dữ liệu vị trí, giải thích cụ thể lý do và cung cấp phương án ít xâm phạm nếu có.

## 8. Thiết kế kiểm soát truy cập phù hợp với trẻ và người giám hộ

Một ứng dụng có thể có **trẻ, cha mẹ, người giám hộ, giáo viên, nhân viên vận chuyển, quản trị hệ thống và đối tác hỗ trợ**. Mỗi vai trò cần được cấp quyền theo **đúng nhiệm vụ và thời gian**.

| Vai trò ví dụ | Dữ liệu có thể cần | Điều cần hạn chế |
|---|---|---|
| **Trẻ** | Biết mình đang chia sẻ dữ liệu gì và với ai, theo mức nhận thức phù hợp | Không giấu hoàn toàn các hoạt động giám sát thông thường mà trẻ có thể cần được biết |
| **Người giám hộ hợp lệ** | Trạng thái chuyến xe, cảnh báo an toàn liên quan trẻ | Không mặc định cần quỹ đạo GPS 24/7 hoặc lịch sử không giới hạn |
| **Giáo viên** | Điểm danh, trạng thái cần cho hoạt động học | Không mở lịch sử đi lại ngoài trường nếu không liên quan nhiệm vụ |
| **Nhân viên vận chuyển** | Danh sách điểm đón và trạng thái cần cho chuyến xe đang phụ trách | Không xem bản đồ tất cả học sinh hoặc dữ liệu ngoài ca |
| **Nhân viên hỗ trợ** | Mã sự cố, trạng thái giao dịch, dữ liệu chẩn đoán đã giảm chi tiết | Không xem vị trí hoặc hồ sơ cá nhân mặc định để xử lý ticket |
| **Quản trị/bảo mật** | Dữ liệu vận hành hoặc điều tra trong phạm vi được phê duyệt | Không dùng quyền kỹ thuật rộng để truy vấn cá nhân hàng loạt ngoài mục đích |

### 8.1. Xác minh quan hệ và phân quyền từng bản ghi

Không được chỉ kiểm tra vai trò `guardian` rồi cho xem bất kỳ trẻ nào. Máy chủ cần xác minh **mối quan hệ còn hiệu lực với đúng trẻ**, quyền được cấp, ngữ cảnh hiện tại và điều kiện hạn chế đặc biệt nếu có.

Ví dụ, nếu quyền nuôi dưỡng, giám hộ hoặc mối quan hệ người chăm sóc thay đổi, quyền xem vị trí cần được cập nhật kịp thời theo quy trình phù hợp. Một liên kết chia sẻ cũ hoặc tài khoản từng được ủy quyền không được mặc định còn hiệu lực mãi.

### 8.2. Trường hợp bảo vệ trẻ trước nguy cơ từ người có quyền

Không nên coi mọi người lớn mang danh nghĩa “phụ huynh” là người nhận an toàn trong mọi hoàn cảnh. Dữ liệu vị trí có thể bị lợi dụng để theo dõi hoặc kiểm soát trẻ trong bối cảnh gia đình có xung đột hay nguy cơ gây hại.

Thiết kế cần cơ chế **phân quyền, thu hồi, xem xét quyền giám hộ hợp lệ, hỗ trợ xử lý trường hợp bảo vệ trẻ**; không tự động cấp vị trí trực tiếp cho tất cả người được thêm vào nhóm gia đình. Quy trình khẩn cấp có thể cần xử lý riêng nhưng vẫn phải có giới hạn, ghi nhận và kiểm tra.

### 8.3. Tôn trọng quyền tự chủ đang phát triển của trẻ

Khả năng tham gia quyết định của trẻ thay đổi theo độ tuổi và hoàn cảnh. Giao diện nên giải thích bằng ngôn ngữ phù hợp và cho trẻ hiểu **khi nào đang chia sẻ vị trí, ai được xem và vì sao** khi khả thi và an toàn. Việc có người đại diện đồng ý không đồng nghĩa mọi hình thức theo dõi bí mật, kéo dài là hợp lý.

## 9. Hạn chế hiển thị và chia sẻ vị trí theo thời gian thực

Một tính năng bản đồ trực tiếp dễ tạo cảm giác an toàn, nhưng cũng tạo rủi ro lớn nếu dùng ngoài thời gian cần thiết.

Biện pháp có thể áp dụng:

1. **Giới hạn phiên:** Chỉ bật trong chuyến xe hoặc tình huống do người dùng kích hoạt; tự tắt theo sự kiện kết thúc hoặc thời hạn hợp lý.
2. **Giới hạn người xem:** Người giám hộ hoặc nhân viên được ủy quyền chỉ thấy dữ liệu thuộc trách nhiệm của mình.
3. **Giới hạn độ chính xác:** Hiển thị trạng thái hoặc vùng rộng khi không cần tọa độ chính xác.
4. **Giới hạn tần suất:** Chỉ cập nhật theo nhu cầu của tác vụ, không đồng bộ nền liên tục vô thời hạn.
5. **Giới hạn đường dẫn:** Nếu có chia sẻ qua liên kết, tránh public URL; dùng token ngắn hạn, khó đoán, có thể thu hồi và ràng buộc quyền truy cập khi phù hợp.
6. **Giới hạn thông báo:** Thông báo trên màn hình khóa nên nói “Chuyến xe đã đến” thay vì công khai tên trẻ, địa chỉ nhà và tọa độ.
7. **Giới hạn lịch sử:** Người được xem trạng thái trực tiếp không tự động có quyền tải lịch sử vị trí nhiều tháng.
8. **Ghi nhận truy cập nhạy cảm:** Có kiểm toán việc xem, xuất và chia sẻ theo mục đích, tránh log tọa độ thô không cần thiết.

**Lưu ý về “chia sẻ khẩn cấp”:** Quy trình khẩn cấp cần được xác định trước: ai được kích hoạt, tiêu chí xác minh, thông tin tối thiểu, thời hạn, kiểm toán và cách kết thúc. Không dùng nhãn “an toàn” để bỏ qua mọi kiểm soát.

## 10. Kiến trúc Privacy by Design cho vị trí và thói quen

Thiết kế có thể chia thành ba loại thông tin:

- **Dữ liệu thô ngắn hạn:** Tọa độ, thời điểm hoặc tín hiệu cảm biến để thực hiện một thao tác.
- **Kết quả nghiệp vụ tối thiểu:** “Đã tới điểm đón”, “Đang trên chuyến xe”, “Số phút vận động hôm nay”.
- **Dữ liệu lưu lâu hơn khi có lý do:** Tổng hợp phù hợp mục đích, nhật ký sự kiện bắt buộc hoặc hồ sơ được lưu theo chính sách.

Tách các loại này giúp giảm khả năng dữ liệu nhạy cảm được truyền đi vì mục đích khác.

~~~mermaid
flowchart LR
    A["Thiết bị của trẻ hoặc thiết bị chuyến xe"] --> B["Thu tín hiệu đúng phiên được phép"]
    B --> C["Xử lý/giảm chi tiết tại nguồn khi khả thi"]
    C --> D["API kiểm tra danh tính, mục đích và quyền"]
    D --> E["Trạng thái cần cho nghiệp vụ"]
    E --> F["Giao diện theo vai trò"]
    D --> G["Kho lưu giữ có giới hạn và chính sách xóa"]
    E --> H["Sự kiện telemetry tối thiểu, không có vị trí gốc"]
    G --> I["Xóa/ẩn theo thời hạn và quyền được áp dụng"]
~~~

### 10.1. Định danh và liên kết dữ liệu

Ngay cả khi thay tên trẻ bằng `student_42`, dữ liệu vẫn có thể liên kết với trẻ qua bảng ánh xạ, lịch học hoặc điểm đón. Các mã định danh giả danh cần được quản lý riêng, phân quyền và chỉ ổn định trong phạm vi cần thiết. Không coi token hóa hoặc băm mã học sinh là ẩn danh hóa.

### 10.2. Tránh để analytics trở thành kho theo dõi khác

Sự kiện ví dụ:

~~~json
{
  "event_name": "route_viewed",
  "screen": "trip_status",
  "result": "success",
  "duration_ms": 120
}
~~~

Có thể đủ để đánh giá hiệu năng màn hình. Không nên tự động gắn `child_name`, `home_lat`, `home_lon`, `school_address` hoặc lịch sử đi lại vào mọi event. Nếu có nhu cầu phân tích theo vùng, cần đánh giá liệu dữ liệu tổng hợp hoặc dữ liệu giảm độ chính xác có đạt mục đích không và nguy cơ tái nhận diện còn lại là gì.

## 11. Mẫu triển khai: dùng trạng thái chuyến xe thay lịch sử GPS của trẻ

**Bài toán:** Phụ huynh cần biết xe đưa đón đang tới và trẻ đã đến trường hay chưa.

**Cách triển khai dữ liệu tối thiểu:** Theo dõi trạng thái chuyến xe từ hệ thống vận chuyển; cập nhật sự kiện đón/trả được xác minh; trả về trạng thái cần thiết cho **người giám hộ được cấp quyền**, thay vì yêu cầu mỗi trẻ bật định vị 24/7.

Ví dụ mã giả TypeScript cho API trả trạng thái:

~~~ts
type Viewer = {
  id: string;
  roles: string[];
};

type TripStatus = "scheduled" | "approaching" | "boarded" | "arrived" | "ended";

type TripAccess = {
  guardianId: string;
  childId: string;
  tripId: string;
  isActive: boolean;
};

type TripRecord = {
  childId: string;
  tripId: string;
  status: TripStatus;
  updatedAt: string;
};

type VisibleTrip = {
  tripId: string;
  status: TripStatus;
  updatedAt: string;
};

// Chỉ minh họa luồng kiểm soát; dữ liệu bản ghi đã được lấy từ
// hệ thống đáng tin cậy sau xác thực, không nhận childId tùy ý.
function visibleTripForGuardian(
  viewer: Viewer,
  access: TripAccess,
  record: TripRecord
): VisibleTrip {
  const allowed =
    viewer.roles.includes("guardian") &&
    access.isActive &&
    access.guardianId === viewer.id &&
    access.childId === record.childId &&
    access.tripId === record.tripId;

  if (!allowed) {
    throw new Error("ACCESS_DENIED");
  }

  return {
    tripId: record.tripId,
    status: record.status,
    updatedAt: record.updatedAt
  };
}

// DTO này cố ý không có childHomeAddress, GPS hoặc route history.
~~~

**Giới hạn của ví dụ:** Mã không phải triển khai production hoàn chỉnh. Cần có xác thực phiên, kiểm tra quan hệ giám hộ từ nguồn tin cậy, quản lý tenant, điều kiện hết hiệu lực của chuyến xe, mã lỗi an toàn, bảo vệ API chống truy vấn hàng loạt và quản lý dữ liệu sau khi chuyến đi kết thúc. Nếu hiển thị `updatedAt` quá chi tiết có thể bộc lộ thời điểm lên/xuống xe, hãy cân nhắc mức thời gian thực sự cần.

### 11.1. Nếu cần bản đồ trực tiếp thì sao?

Một số tuyến đường có thể cần vị trí xe theo thời gian thực. Khi đó cân nhắc **vị trí của phương tiện** thay cho tọa độ thiết bị của từng trẻ; xác định ai được xem, trong chuyến nào, thời gian hiển thị và cách kết thúc. Vị trí xe vẫn có thể tiết lộ lịch trình trẻ khi gắn với chuyến cụ thể, do đó vẫn phải bảo vệ quyền truy cập.

## 12. Dữ liệu thói quen: nguy cơ suy luận và quyết định tự động

Dữ liệu hành vi thường được tạo từ những hành động có vẻ vô hại:

- Thời gian mở ứng dụng học tập.
- Khoảng thời gian không tương tác.
- Tần suất xem một chủ đề bài học.
- Số buổi tập thể thao.
- Giờ đi ngủ suy đoán từ thiết bị đeo.
- Sự kiện “đến muộn” tại trường hoặc xe đưa đón.

### 12.1. Một nhãn hành vi có thể sai hoặc thiếu bối cảnh

Nếu ứng dụng không thấy hoạt động từ 20:00 đến 06:00, việc gắn nhãn **“ngủ 10 giờ”** là suy luận, không phải đo trực tiếp giấc ngủ. Tương tự, dữ liệu “đến trường muộn” có thể do hỏng thiết bị, mất mạng, lịch học thay đổi hoặc phương tiện trễ, không phản ánh lỗi của trẻ.

Khi tạo điểm số, nhãn hoặc thông báo tự động, cần:

- Nêu rõ đâu là **dữ liệu quan sát** và đâu là **suy luận**.
- Không đưa ra quyết định bất lợi chỉ dựa trên tín hiệu yếu hoặc thiếu bối cảnh.
- Cung cấp cơ chế xem xét, sửa dữ liệu và phản hồi phù hợp với độ tuổi và quy định áp dụng.
- Tránh dùng dữ liệu được thu cho an toàn vận chuyển để chấm điểm hành vi/học tập nếu không có căn cứ và đánh giá mục đích riêng.
- Kiểm tra tác động không công bằng với nhóm trẻ có hoàn cảnh hoặc khả năng tiếp cận công nghệ khác nhau.

### 12.2. Không dùng theo dõi hành vi trẻ làm mặc định cho quảng cáo

Kết hợp vị trí, lịch sinh hoạt và sở thích để suy ra hồ sơ quảng cáo có thể làm tăng nguy cơ thao túng và xâm phạm riêng tư. Nếu sản phẩm có chức năng phân tích hoặc thương mại, cần kiểm kê mục đích riêng và áp dụng các hạn chế pháp luật, chính sách nền tảng hoặc quy định ngành liên quan đến trẻ. Không tự động chuyển dữ liệu vận hành sang mục đích tiếp thị.

## 13. Dữ liệu rò rỉ qua SDK, log và bên thứ ba

Một ứng dụng có giao diện giới hạn quyền tốt vẫn có thể gửi dữ liệu ngoài dự kiến qua thư viện tích hợp.

| Bề mặt | Ví dụ rủi ro | Kiểm soát |
|---|---|---|
| **SDK analytics** | Tự thu ID thiết bị, tọa độ hoặc sự kiện hoạt động của trẻ | Kiểm kê SDK, cấu hình hạn chế, chỉ gửi sự kiện tối thiểu, kiểm tra payload |
| **SDK bản đồ** | Gửi tọa độ chính xác tới nhà cung cấp ngay khi mở màn hình | Chỉ tải bản đồ khi cần, giảm mức chi tiết và hiểu điều kiện chia sẻ |
| **Crash reporting** | Đính kèm local variables có vị trí hoặc tên trẻ vào lỗi | Lọc dữ liệu nhạy cảm từ nguồn, không dump đối tượng hoặc request |
| **Access log** | Ghi tọa độ trong query string hoặc URI ảnh có vị trí | Dùng route template, tránh PII trong URL, giới hạn truy vấn |
| **Thông báo đẩy** | Gửi tên trường, địa chỉ hoặc vị trí trẻ tới thiết bị sai/người nhận cũ | Kiểm tra quan hệ, quản lý token thiết bị, tối thiểu hóa nội dung |
| **Email/tin nhắn** | Chi tiết lộ trên thiết bị có thể được chuyển tiếp | Gửi trạng thái ngắn, dùng liên kết yêu cầu đăng nhập đúng quyền |
| **Xuất CSV/PDF** | Giáo viên xuất toàn bộ lịch sử chuyến xe của học sinh | Phân quyền theo mục đích, giới hạn cột và thời gian, audit bản xuất |
| **Đối tác vận chuyển** | Giữ danh sách học sinh sau khi hết hợp đồng/chuyến | Điều khoản xử lý, giới hạn dữ liệu, xóa theo lịch và kiểm tra |
| **Tài khoản bị chiếm quyền** | Kẻ tấn công xem lịch trình của trẻ qua tài khoản phụ huynh | Xác thực phù hợp, phát hiện bất thường, thu hồi phiên, cảnh báo truy cập nhạy cảm |

### 13.1. Không dùng tọa độ chính xác làm khóa correlation

Trace ID hoặc request ID ngẫu nhiên thường phù hợp hơn việc đưa `student_id + latitude + longitude` vào nhật ký để tìm lỗi. Khi cần điều tra một sự kiện nhạy cảm, dùng quy trình phân quyền riêng và giới hạn dữ liệu xem.

### 13.2. Khi chia sẻ dữ liệu cho bên thứ ba

Cần xác định bên nhận nào thật sự cần dữ liệu, quyền họ được sử dụng, thời hạn lưu, khả năng chuyển tiếp cho bên khác, nơi xử lý, bảo mật và cơ chế đáp ứng yêu cầu dữ liệu. Không mặc định một đơn vị “chỉ cung cấp SDK” không có quyền tiếp cận thông tin cá nhân; cần kiểm tra lưu lượng và hợp đồng thực tế.

## 14. Lưu giữ, xóa và thực hiện quyền của chủ thể dữ liệu

### 14.1. Phân biệt dữ liệu cần cho phiên và dữ liệu cần giữ lại

Một ví dụ ma trận thiết kế (thời hạn cụ thể cần quyết định theo mục đích và pháp luật áp dụng):

| Dữ liệu | Nhu cầu vận hành | Hướng xử lý sau khi kết thúc |
|---|---|---|
| Vị trí trực tiếp trong chuyến xe | Điều hành, hiển thị trạng thái chuyến xe đang diễn ra | Ngừng cập nhật; xóa hoặc giảm chi tiết dữ liệu thô theo chính sách |
| Sự kiện lên/xuống xe | Xác nhận đưa đón, xử lý tình huống liên quan | Giữ trong khoảng thời gian có lý do; giới hạn người xem |
| Lịch sử GPS nhiều ngày | Chỉ có nếu chứng minh được mục đích riêng thực sự cần | Tránh mặc định thu; đánh giá mức lưu, quyền và tác động |
| Số phút hoạt động học | Báo cáo tiến độ theo mục đích giáo dục | Cân nhắc số liệu tổng hợp, không giữ mọi timestamp hành vi |
| Nhật ký vận hành | Phát hiện lỗi hệ thống | Không chứa vị trí thô, định danh trực tiếp nếu không cần |
| Bản xuất/chia sẻ cho đối tác | Thực hiện chức năng cụ thể | Ràng buộc mục đích, thời hạn, kiểm soát sao chép và xóa |

**Không có thời hạn giữ dữ liệu phổ quát** áp dụng cho mọi ứng dụng trẻ em. Cần ghi rõ chủ sở hữu dữ liệu, mục đích, lý do thời hạn, xử lý bản sao, lưu trữ dự phòng và ngoại lệ bắt buộc.

### 14.2. Thu hồi quyền vị trí không tự xóa dữ liệu đã thu thập

Khi người dùng tắt quyền định vị của hệ điều hành, ứng dụng phải xử lý đúng phạm vi truy cập được cấp; điều đó **khác với** yêu cầu xóa lịch sử đã lưu. Cần có quy trình riêng cho dữ liệu trước đây, bao gồm dữ liệu tại nhà cung cấp nếu có, quyền truy cập và xóa theo quy định, cùng các ngoại lệ hợp lệ.

### 14.3. Người yêu cầu thực hiện quyền có đúng thẩm quyền không?

Với dữ liệu trẻ em, yêu cầu truy cập/xóa/chia sẻ có thể đến từ trẻ, người giám hộ hoặc tổ chức được ủy quyền. Hệ thống cần **kiểm tra danh tính và thẩm quyền theo quy định áp dụng**, đồng thời cân nhắc an toàn, quyền lợi và khả năng tự quyết phù hợp với lứa tuổi của trẻ. Không tự động trao toàn bộ lịch sử nhạy cảm cho người gửi yêu cầu chỉ vì họ biết một số thông tin của trẻ.

## 15. Đánh giá tác động quyền riêng tư (DPIA/PIA)

Những chức năng thu vị trí hoặc lập hồ sơ thói quen của trẻ ở **quy mô lớn, thời gian dài, độ chính xác cao hoặc liên quan quyết định quan trọng** có thể tạo rủi ro cao. Phải xem xét có cần đánh giá tác động theo luật và chính sách tổ chức, đồng thời chủ động đánh giá rủi ro ngay trong thiết kế.

### 15.1. Bộ câu hỏi tối thiểu

1. **Mục đích:** Vì sao chức năng cần vị trí/thói quen và lợi ích thực tế cho trẻ là gì?
2. **Nhóm trẻ:** Độ tuổi, khả năng nhận thức, các hoàn cảnh dễ bị tổn thương và vai trò người đại diện là gì?
3. **Dữ liệu:** Có tọa độ chính xác, thời gian thực, lịch sử, các nhãn suy luận hoặc dữ liệu về bạn bè/người chăm sóc không?
4. **Phạm vi:** Số lượng trẻ, tần suất lấy mẫu, chế độ nền, thời gian vận hành và thời hạn lưu là bao nhiêu?
5. **Người nhận:** Ai xem bản đồ, ai tải dữ liệu, nhà cung cấp nào nhận telemetry và có chuyển tiếp dữ liệu không?
6. **Nguy cơ:** Có thể suy ra nhà/trường, tuyến đi học, người ở cùng hoặc trạng thái dễ bị tổn thương không?
7. **Lạm dụng:** Tài khoản bị chiếm, liên kết chia sẻ bị truyền tiếp, quyền giám hộ cũ, nhân viên dùng sai mục đích sẽ gây hậu quả gì?
8. **Biện pháp:** Có thể dùng trạng thái sự kiện, xử lý tại thiết bị, tổng hợp, tách dữ liệu, giới hạn quyền và TTL không?
9. **Quyền và minh bạch:** Trẻ/người đại diện hiểu gì, có thể thay đổi lựa chọn, yêu cầu truy cập hoặc xóa theo quy định như thế nào?
10. **Rủi ro còn lại:** Sau biện pháp kiểm soát, tác động và khả năng xảy ra đã ở mức được phê duyệt chưa? Ai chịu trách nhiệm?

Một bảng đánh giá định tính có thể dùng:

| Kịch bản | Khả năng | Tác động | Biện pháp ưu tiên |
|---|---|---|---|
| Người ngoài truy cập liên kết vị trí công khai | Tùy cơ chế chia sẻ | Có thể rất nghiêm trọng | Không công khai, xác thực từng lượt, hết hạn nhanh |
| SDK nhận lịch sử vị trí chính xác | Tùy tích hợp | Cao khi dữ liệu tích lũy | Loại dữ liệu ở nguồn, kiểm tra request và hợp đồng |
| Giáo viên xem nhầm lịch trình ngoài lớp | Phụ thuộc phân quyền | Có thể nghiêm trọng | Kiểm tra quyền từng bản ghi, giới hạn trường, audit |
| Nhãn “đi muộn” sai do GPS | Có thể xảy ra | Ảnh hưởng đến đánh giá trẻ | Không dùng làm kết luận tự động, cơ chế sửa/xem xét |

Những mức này chỉ là **ví dụ định tính**, không phải số đo rủi ro đã được kiểm chứng cho một hệ thống cụ thể.

## 16. Tình huống thực tế: ứng dụng đưa đón học sinh

**Bối cảnh giả định:** Một trường triển khai ứng dụng có bản đồ chuyến xe, thông báo đón/trả và báo cáo đến trường. Đề xuất ban đầu là mỗi học sinh cài app, cấp vị trí chính xác 24/7, dữ liệu lưu ba năm; phụ huynh có link xem hành trình, giáo viên được xuất tất cả file CSV.

### 16.1. Vấn đề với đề xuất ban đầu

- Theo dõi trẻ **ngoài thời gian chuyến xe**, không tương xứng với mục đích đưa đón.
- GPS của điện thoại không chứng minh chắc trẻ đang ở cùng xe: thiết bị có thể được để ở nhà hoặc cho mượn.
- Link xem hành trình có thể bị chuyển tiếp, lưu trong lịch sử trình duyệt hoặc bị người khác dùng.
- CSV chứa danh sách nhiều trẻ tạo điều kiện chia sẻ vượt phạm vi.
- Thời hạn ba năm chưa có giải trình theo nhu cầu nghiệp vụ hay quy định.
- Thông tin “đến muộn” có thể bị dùng để đánh giá trẻ dù nguyên nhân thuộc về phương tiện.

### 16.2. Thiết kế cải tiến

1. Sử dụng **vị trí xe** trong phiên đưa đón, không mặc định lấy GPS của trẻ.
2. Hiển thị cho người giám hộ **thời gian dự kiến và trạng thái chuyến xe**; chỉ hiển thị vị trí xe trong khoảng thời gian thực sự cần.
3. Tạo sự kiện đón/trả được xác nhận bằng quy trình phù hợp; không coi tọa độ điện thoại là chứng cứ duy nhất trẻ đã lên xe.
4. Chỉ người giám hộ có quan hệ còn hiệu lực mới xem được chuyến liên quan; nhân viên vận chuyển chỉ thấy danh sách trong ca.
5. Đường dẫn truy cập phải yêu cầu xác thực phù hợp, có thời hạn và có cơ chế thu hồi.
6. Phần nhật ký kỹ thuật ghi mã sự kiện/trạng thái lỗi thay vì tên trẻ, tọa độ hoặc địa chỉ.
7. Thiết kế thời hạn lưu riêng cho vị trí xe tạm thời, sự kiện đón/trả, log vận hành; xem xét nghĩa vụ lưu giữ trước khi xóa.
8. Cho gia đình và trẻ hiểu rõ dữ liệu được dùng thế nào; cung cấp đầu mối thực hiện quyền và xử lý tình huống bảo vệ trẻ.
9. Đánh giá tình huống thất lạc thiết bị, xe đổi tuyến, phụ huynh mất quyền giám hộ và trường hợp khẩn cấp.

### 16.3. Tiêu chí thành công

Hệ thống vẫn giúp người giám hộ biết **chuyến xe đã đến đâu và trẻ đã được đón/trả hay chưa**, nhưng giảm số người được truy cập hành trình, giảm dữ liệu thu từ thiết bị trẻ và giảm thời gian tồn tại của tọa độ chi tiết. Các phép đo thành công nên gồm cả **tỷ lệ cảnh báo đúng, rủi ro rò rỉ và khả năng xử lý lỗi**; không chỉ số lần lấy được GPS.

## 17. Kiểm thử bảo mật và quyền riêng tư

### 17.1. Ma trận kiểm thử chấp nhận

| Kịch bản | Kết quả mong đợi |
|---|---|
| Trẻ/người dùng mở tính năng không cần vị trí | Không có lời nhắc vị trí và không phát sinh thu thập vị trí ngoài mục đích |
| Người dùng từ chối vị trí | Có phương án ít dữ liệu hơn khi khả thi; app không crash hoặc thu thập ngầm |
| Chỉ cấp vị trí gần đúng | Chức năng thích nghi hoặc giải thích rõ tác vụ nào thật sự cần độ chính xác cao |
| Quyền bị thu hồi khi đang chạy | Ngừng truy cập không còn được phép; không tiếp tục hàng đợi gửi vị trí sau thu hồi |
| Tính năng theo chuyến kết thúc | Ngừng lấy vị trí, thu hồi quyền xem trực tiếp, kích hoạt vòng đời xóa phù hợp |
| Người giám hộ mở dữ liệu của trẻ không thuộc quyền | API từ chối ở máy chủ, dù biết `childId` hoặc `tripId` |
| Người giám hộ hết hiệu lực quyền | Không xem được vị trí/lịch sử mới, token và phiên được xử lý theo chính sách |
| Nhân viên hỗ trợ truy vấn hàng loạt | Chỉ xem dữ liệu thuộc nhiệm vụ được phân quyền; hoạt động bị giới hạn và audit |
| SDK analytics/log/crash report | Không ghi tọa độ thô, tên trẻ, trường/lớp hoặc lịch sử ngoài danh sách được duyệt |
| File CSV, thông báo, ảnh chụp, link chia sẻ | Không lộ nhiều dữ liệu hơn quyền trên giao diện chính |
| Dữ liệu đã đến thời hạn xóa | Bản gốc, bản sao, chỉ mục và đối tác được xử lý theo quy trình áp dụng |
| Sự kiện vị trí bị sai hoặc trễ | Cảnh báo và nhãn suy luận có nêu độ không chắc chắn; không tự dùng làm kết luận bất lợi |

### 17.2. Kiểm tra dữ liệu rò rỉ bằng dữ liệu giả

Trong môi trường staging, tạo tài khoản **hư cấu** và tuyến đường mô phỏng; dùng các chuỗi đánh dấu giả như:

~~~text
CHILD_TEST_ALIAS_NO_REAL_PERSON
SIMULATED_SCHOOL_LOCATION_ONLY
SIMULATED_TRIP_EVENT_001
~~~

Quan sát API payload, thông báo, bản xuất, log, telemetry, cache, request bên thứ ba và hệ thống hàng đợi. Với vị trí, kiểm tra cả các biến thể biểu diễn (tọa độ số, geohash, mã vùng, URL bản đồ), vì tìm một chuỗi văn bản duy nhất có thể bỏ sót đường truyền.

### 17.3. Chứng minh cả chức năng lẫn riêng tư

Một bài kiểm thử đạt khi **sự kiện vận chuyển/giáo dục cần thiết vẫn được xử lý đúng** và không mở thêm quyền hay dữ liệu ngoài mục đích. Chỉ kiểm tra rằng “không thấy GPS trong log” là chưa đủ nếu API vẫn trả lịch sử vị trí cho người không có quyền.

## 18. Bài tập thực hành

### Bài tập A — Chọn dữ liệu tối thiểu

Một ứng dụng thư viện dành cho học sinh đề xuất thu vị trí GPS mỗi phút để gợi ý sách gần sở thích của trẻ.

**Yêu cầu:** Hãy nêu mối liên quan giữa vị trí với chức năng và đề xuất một cách không cần GPS.

**Gợi ý:** Gợi ý sách có thể dựa trên chủ đề do trẻ chọn hoặc loại sách đã đọc theo mục đích rõ ràng; nếu cần gợi ý thư viện gần đó, người dùng có thể nhập khu vực. Lịch sử GPS chính xác không cần thiết cho đề xuất sách.

### Bài tập B — Quyền của người giám hộ

Một trường cho phép mọi tài khoản trong nhóm chat lớp xem bản đồ trực tiếp của xe có danh sách học sinh trên xe.

**Yêu cầu:** Tìm ít nhất bốn rủi ro, đề xuất phạm vi quyền phù hợp.

**Gợi ý:** Thành viên nhóm chat không đồng nghĩa có quan hệ giám hộ với mọi trẻ; link có thể bị chuyển tiếp; lộ danh sách và lịch trình; thiếu giới hạn phiên. Có thể chỉ cung cấp trạng thái điểm đón phù hợp, yêu cầu xác thực và cấp quyền theo chuyến/trẻ.

### Bài tập C — Hồ sơ thói quen và suy luận

Ứng dụng học tập ghi số phút không hoạt động và tự động gửi thông báo “Con bạn lười học hôm nay” cho phụ huynh.

**Yêu cầu:** Phân biệt quan sát và suy luận, nêu lý do kết luận có thể sai, thiết kế lại thông báo.

**Gợi ý:** “Không tương tác với ứng dụng trong khoảng thời gian X” không đồng nghĩa trẻ không học ở nơi khác. Thông báo có thể giới hạn vào tiến độ bài được hoàn thành, kèm bối cảnh và khả năng đính chính, không đánh giá con người.

### Bài tập D — Xóa dữ liệu và đối tác

Một ứng dụng thiết bị đeo đã thu lịch sử vị trí và gửi tới nền tảng phân tích bên thứ ba. Người giám hộ thu hồi quyền trong hệ điều hành.

**Yêu cầu:** Những bước nào còn cần thực hiện ngoài việc ngừng GPS? Ai phải được tham gia xử lý?

**Gợi ý:** Kiểm tra hàng đợi gửi, dữ liệu phía server, đối tác, bản xuất, thời hạn giữ, quyền yêu cầu của chủ thể và quy trình xóa. Cần phối hợp chủ sản phẩm, vận hành, bảo mật/quyền riêng tư và nhà cung cấp theo quy định.

## 19. Checklist trước khi phát hành

- [ ] Có mục đích cụ thể cho từng trường vị trí và dữ liệu thói quen.
- [ ] Đã cân nhắc phương án **không dùng GPS, nhập tay, dữ liệu sự kiện, vị trí gần đúng hoặc xử lý tại thiết bị**.
- [ ] Đã xác định phạm vi độ chính xác, tần suất, chế độ nền, thời gian hoạt động và thời hạn lưu.
- [ ] Quyền từ hệ điều hành được xin đúng lúc; có xử lý quyền giới hạn, một lần và thu hồi.
- [ ] Đã kiểm tra căn cứ xử lý, quy tắc theo độ tuổi và vai trò người đại diện theo luật áp dụng.
- [ ] Trẻ/người đại diện nhận được thông tin rõ ràng về mục đích, ai xem dữ liệu và cách thay đổi lựa chọn.
- [ ] Người giám hộ, giáo viên, tài xế, hỗ trợ và đối tác có quyền khác nhau theo bản ghi, nhiệm vụ và thời gian.
- [ ] Có cơ chế xử lý quan hệ giám hộ hết hiệu lực và trường hợp bảo vệ trẻ khỏi giám sát có hại.
- [ ] Không có bản đồ hoặc đường dẫn vị trí công khai ngoài phạm vi được cho phép.
- [ ] Log, analytics, crash report, thông báo và CSV không chứa dữ liệu vị trí/thói quen vượt nhu cầu.
- [ ] Đã kiểm kê SDK, nhà cung cấp, dữ liệu chuyển đi và giới hạn chia sẻ.
- [ ] Đã đánh giá khả năng tái nhận diện từ tọa độ, thời điểm, lịch sử và các thông tin đi kèm.
- [ ] Dữ liệu suy luận có nêu độ không chắc chắn, không dùng thiếu căn cứ để đánh giá bất lợi về trẻ.
- [ ] Có chính sách lưu giữ, xóa, xử lý dữ liệu đã chia sẻ và đáp ứng quyền của chủ thể dữ liệu.
- [ ] Có đánh giá tác động quyền riêng tư tương xứng với rủi ro và trách nhiệm phê duyệt.
- [ ] Đã kiểm thử đúng quyền từng bản ghi, sự kiện khẩn cấp, hết phiên, thu hồi, dữ liệu giả và luồng nền.
- [ ] Có kế hoạch đánh giá lại khi thêm tính năng theo dõi liên tục, suy luận hành vi hoặc đối tác mới.

## 20. Ghi nhớ

**Dữ liệu vị trí và thói quen của trẻ có thể tiết lộ nhiều hơn những gì ứng dụng trực tiếp hỏi.** Những điểm thường đến, thời gian lên xe và nhịp sử dụng ứng dụng có thể tạo thành một hồ sơ rất chi tiết, ngay cả khi tên đã được thay bằng mã.

Thiết kế bảo vệ quyền riêng tư cần bắt đầu từ lợi ích và mục đích của trẻ: thu ít dữ liệu nhất có thể, ưu tiên sự kiện hoặc khu vực thay cho tọa độ liên tục khi đủ mục đích, giới hạn người xem và thời gian, phòng ngừa lạm dụng quyền giám sát, kiểm tra các nhãn suy luận, và quản lý dữ liệu đã thu thập đến lúc xóa. Đây là phần thực hành trực tiếp của **Privacy by Design**, minh bạch xử lý, bảo vệ quyền của chủ thể dữ liệu và đánh giá tác động trong học phần SECURITY_DATA_PROTECTION_PRIVACY.

### Tài liệu tham khảo định hướng

- **UN Committee on the Rights of the Child — General Comment No. 25 (2021), Children’s rights in relation to the digital environment:** quyền và lợi ích của trẻ trong môi trường số; xem tài liệu của Ủy ban Quyền trẻ em Liên Hợp Quốc. https://www.ohchr.org/en/documents/general-comments-and-recommendations/general-comment-no-25-2021-childrens-rights-relation
- **ICO — Age appropriate design code (Children’s code):** hướng dẫn thiết kế dịch vụ trực tuyến trẻ em, giảm dữ liệu, quyền mặc định, vị trí và lập hồ sơ trong phạm vi áp dụng. https://ico.org.uk/for-organisations/uk-gdpr-guidance-and-resources/childrens-information/childrens-code-guidance-and-resources/
- **NIST Privacy Framework:** phương pháp nhận diện và quản trị rủi ro quyền riêng tư theo vòng đời dữ liệu. https://www.nist.gov/privacy-framework
- **GDPR (EU) 2016/679:** Điều 5 (nguyên tắc xử lý), 8 (điều kiện đặc thù liên quan đồng ý của trẻ trong các dịch vụ thuộc phạm vi điều luật), 25 (bảo vệ dữ liệu theo thiết kế), 35 (đánh giá tác động). https://eur-lex.europa.eu/eli/reg/2016/679/oj
- **Android Developers — Location permissions:** mô hình quyền vị trí và trạng thái cấp quyền trên Android. https://developer.android.com/develop/sensors-and-location/location/permissions
- **Apple Developer — Core Location:** quyền và API vị trí trên nền tảng Apple. https://developer.apple.com/documentation/corelocation

Tài liệu tham khảo phục vụ học tập về nguyên tắc và kỹ thuật. Quy định pháp lý áp dụng cho dữ liệu trẻ em, độ tuổi, quyền người đại diện và thời hạn lưu phải được kiểm tra theo quốc gia, loại dịch vụ và thời điểm triển khai; không suy ra nghĩa vụ phổ quát từ một ví dụ.
