# Liên kết phương tiện, tài xế, chuyến và danh sách hàng

> **Trọng tâm bài học:** Liên kết đúng xe, tài xế, chuyến và tập kiện theo từng thời điểm để truy vết được kế hoạch, thao tác xếp dỡ và trách nhiệm giữ hàng. **Nguyên tắc cốt lõi:** Chỉ chuyển trạng thái theo sự kiện được chấp nhận và bằng chứng bàn giao tương ứng; thay phân công, quét lại hoặc nhận dữ liệu muộn không tự tạo thêm hàng, lần giao hay khoản thu COD.

## Mục tiêu học tập

- Phân biệt đơn hàng, vận đơn, kiện hàng, chuyến và lần giao khi tổng hợp kết quả vận chuyển một phần.
- Thiết kế liên kết phân công có hiệu lực và phiên bản danh sách hàng để tái dựng đúng xe, người nhận và tập kiện đã bàn giao.
- Tính toán tập kiện thực xuất, tải thực tế và chênh lệch thực nhận từ các sự kiện xếp, dỡ và nhận hợp lệ.
- Xác định cách xử lý quét trùng, sự kiện sai thứ tự, thiết bị mất kết nối và thay xe hoặc tài xế mà không làm sai trách nhiệm.
- Viết tiêu chí nghiệm thu phân biệt bàn giao chặng, bằng chứng giao người nhận và đối soát tiền COD.

Một danh sách hàng có tên tài xế và biển số xe chưa đủ để chứng minh hàng đã được bàn giao cho đúng người, đúng xe. Trong vận hành logistics, cần trả lời được cả bốn câu hỏi: **dự kiến ai chở, thực tế ai nhận, hàng nào đã lên xe và bằng chứng nào xác nhận lần bàn giao đó**.

Bài học này xem chuyến là điểm nối giữa kế hoạch điều vận, nguồn lực vận chuyển và các kiện hàng thực tế. Trọng tâm không phải thiết kế thuật toán tối ưu tuyến, mà là xác định quan hệ dữ liệu, quy tắc thay đổi và điều kiện kiểm soát để kho, điều vận, tài xế và bộ phận đối soát cùng hiểu một sự kiện theo một cách.

## 1. Phân biệt những đối tượng đang được liên kết

| Đối tượng | Ý nghĩa nghiệp vụ | Không được suy diễn thành |
|---|---|---|
| Đơn hàng | Yêu cầu thương mại hoặc yêu cầu phục vụ của khách hàng | Một đơn luôn tương ứng một kiện hoặc một chuyến |
| Vận đơn | Đối tượng quản lý dịch vụ vận chuyển, người gửi, người nhận và các nghĩa vụ liên quan | Bằng chứng rằng tất cả kiện của vận đơn đã lên cùng một xe |
| Kiện hàng | Đơn vị vật lý có mã nhận diện để quét, xếp dỡ và bàn giao | Toàn bộ vận đơn, nếu vận đơn còn các kiện khác |
| Lần giao | Một lần thực hiện giao tới người nhận, có kết quả và bằng chứng riêng | Một chuyến xe hoặc một lần chuyển kho |
| Phương tiện | Xe hoặc tổ hợp vận chuyển được nhận diện và quản lý năng lực | Chính chuyến; cùng một xe có thể chạy nhiều chuyến theo thời gian |
| Tài xế | Người được phân công điều khiển hoặc chịu trách nhiệm vận chuyển theo vai trò | Chủ sở hữu hàng hay người đương nhiên đã thu COD |
| Chuyến | Một lần thực hiện vận chuyển có phạm vi chặng, điểm đi, điểm đến và thời gian xác định | Một vận đơn; một chuyến thường chứa nhiều vận đơn |
| Danh sách hàng của chuyến | Tập các dòng hàng dự kiến hoặc được xác nhận đi trên chuyến, có phiên bản | Bằng chứng vật lý duy nhất thay thế mọi quét mã và ký nhận |

Một vận đơn có thể có nhiều kiện, đi qua nhiều chuyến. Một đơn hàng cũng có thể được phục vụ bằng nhiều vận đơn. Một chuyến giao cuối có thể thực hiện nhiều lần giao cho nhiều người nhận. Vì vậy, không nối trực tiếp “đơn hàng → xe” rồi dùng quan hệ đó để suy ra tất cả các trạng thái còn lại.

Trong bài này, **dòng hàng vật lý của danh sách chuyến dùng cấp kiện**. Nếu doanh nghiệp quét theo bao, lồng hoặc pallet, phải biết rõ tập kiện thành viên tại thời điểm niêm phong hoặc bàn giao. Việc quét một vật chứa không tự chứng minh mọi kiện từng nằm trong vật chứa đó vẫn còn bên trong.

### Quy ước về chuyến và chặng

Để tránh mơ hồ, ví dụ trong bài sử dụng quy ước:

- Một chuyến thực thi phục vụ một chặng vận chuyển, từ điểm nhận đến điểm bàn giao đã xác định.
- Trước xuất bến, có thể đổi xe trong cùng mã chuyến nếu giữ lịch sử phân công và kiểm tra lại điều kiện xuất bến.
- Nếu đã xuất bến và phải chuyển hàng sang xe khác để tiếp tục, tạo chuyến tiếp nối, liên kết chuyến cũ và thực hiện bàn giao hàng thực tế.

Doanh nghiệp có thể dùng một mã hành trình lớn cho nhiều chặng. Khi đó phải có mã chặng hoặc mã lượt thực thi riêng để biết xe, tài xế và danh sách hàng nào có hiệu lực ở từng đoạn. Không dùng một trường biển số duy nhất cho cả hành trình rồi ghi đè mỗi khi đổi xe.

## 2. Dùng chuyến làm điểm neo, nhưng không gộp tất cả trạng thái vào chuyến

Mối liên kết tối thiểu có thể mô tả như sau:

```mermaid
flowchart LR
    DH["Đơn hàng"] -->|Có vận đơn| VD["Vận đơn"]
    VD -->|Gồm các kiện| K["Kiện hàng"]
    K -->|Được tham chiếu| D["Dòng danh sách hàng có phiên bản"]
    D -->|Thuộc| C["Chuyến thực thi một chặng"]
    X["Phương tiện"] --> PX["Phân công xe có hiệu lực"]
    PX --> C
    TX["Tài xế"] --> PT["Phân công tài xế có hiệu lực"]
    PT --> C
    K --> S["Sự kiện quét và bàn giao"]
    C --> S
    VD --> LG["Lần giao người nhận"]
    LG --> B["Kết quả và bằng chứng giao hàng"]
    LG --> T["Khoản thu COD nếu có"]
```

Đây là mô hình khái niệm của tình huống trong bài, không phải quy định rằng mọi hệ thống phải có đúng cấu trúc cơ sở dữ liệu này.

### Ba lớp cần giữ riêng

**Lớp kế hoạch:** kiện được dự kiến đi chuyến nào, vào giờ nào, trên xe nào. Kế hoạch có thể thay đổi trước khi bàn giao.

**Lớp thực hiện:** kiện được quét tại vị trí xếp tải nào, đã được chấp nhận lên xe nào, đã dỡ xuống chưa và ai thực hiện. Một quét không hợp lệ không làm thay đổi lớp này.

**Lớp trách nhiệm:** ai giao, ai nhận, danh sách và số lượng nào đã được xác nhận, có chênh lệch gì chưa xử lý. Lớp này là căn cứ khi thiếu hàng, tranh chấp hoặc đối soát.

Ví dụ, một kiện xuất hiện trong bản kế hoạch buổi sáng nhưng chưa được quét lên xe thì không được hiển thị như đã rời kho. Ngược lại, kiện được phát hiện trên xe nhưng không có trong kế hoạch phải đi vào luồng ngoại lệ; không tự thêm vào bản đã khóa chỉ để làm cho số liệu khớp.

### Trạng thái độc lập theo từng đối tượng

| Đối tượng | Ví dụ trạng thái | Điều phải tránh |
|---|---|---|
| Chuyến | Nháp, sẵn sàng, đã xuất bến, đang vận chuyển, đã đến, đã đóng, đã hủy | Chuyến đã đến làm mọi kiện tự chuyển thành đã nhận |
| Phân công xe hoặc tài xế | Dự kiến, đã xác nhận, đã kết thúc, đã hủy | Phân công dự kiến được coi là người đã nhận trách nhiệm |
| Dòng kế hoạch hàng | Dự kiến đi, tạm giữ, đã loại khỏi chuyến | Loại khỏi kế hoạch đồng nghĩa kiện đã được dỡ vật lý |
| Sự thực hiện của kiện trên chặng | Chưa lên xe, đã lên xe, đã dỡ khỏi xe, đã bàn giao tại đích | Đã lên xe đồng nghĩa đã giao thành công cho người nhận |
| Chênh lệch bàn giao | Chờ xác minh, đã giải quyết | Đóng chuyến bằng cách xóa các kiện còn thiếu |

“Sẵn sàng” cần có định nghĩa rõ trong quy trình. Chẳng hạn, nó có thể chỉ nghĩa là đã có kế hoạch và phân công được xác nhận, chưa có nghĩa được phép qua cổng. Quyền xuất bến phải dựa trên một tập kiểm tra riêng, có kết quả lưu lại.

## 3. Thông tin tối thiểu để truy vết đúng mối liên kết

### 3.1. Hồ sơ chuyến

Một chuyến cần ít nhất:

- Mã chuyến nội bộ ổn định; không dùng biển số làm mã chuyến.
- Điểm đi, điểm đến, phạm vi chặng và đơn vị vận hành.
- Giờ dự kiến và giờ thực tế của các mốc quan trọng.
- Trạng thái hiện tại và lịch sử chuyển trạng thái.
- Phân công xe, tài xế đang hiệu lực.
- Phiên bản danh sách hàng đã chốt khi xuất bến.
- Tham chiếu chuyến trước, chuyến tiếp nối hoặc chuyến thay thế khi có.
- Các chênh lệch chưa xử lý và người phụ trách xử lý.

Mã biển số được dùng để người vận hành nhận diện xe, nhưng liên kết hệ thống nên dựa trên mã phương tiện ổn định. Khi thông tin hiển thị thay đổi, bản bàn giao cũ vẫn phải thể hiện được thông tin đã dùng lúc ký nhận.

### 3.2. Phân công phương tiện và tài xế

Không chỉ lưu `trip.vehicle_id` và `trip.driver_id`. Cần biểu diễn được lịch sử:

| Trường nghiệp vụ | Mục đích |
|---|---|
| Mã phân công | Phân biệt các lần giao hoặc đổi nguồn lực của cùng chuyến |
| Mã chuyến, mã xe hoặc mã tài xế | Xác định đối tượng được liên kết |
| Vai trò | Tài xế chính, tài xế phụ hoặc vai trò khác đã được định nghĩa |
| Hiệu lực từ, hiệu lực đến | Trả lời ai hoặc xe nào được phân công tại một thời điểm |
| Trạng thái xác nhận | Tách dự kiến với phân công đã được chấp nhận |
| Người phân công, người chấp nhận | Xác định trách nhiệm của quyết định và việc nhận việc |
| Lý do thay đổi | Giải thích vì sao kết thúc phân công cũ hoặc tạo phân công mới |
| Bằng chứng liên quan | Biên bản đổi xe, xác nhận nhận chuyến, bàn giao liên quan |

Phải phân biệt **hiệu lực của phân công** với **trách nhiệm giữ hàng**. Đổi tài xế trên lịch không tự hoàn thành bàn giao hàng giữa hai người. Nếu người cũ vẫn đang giữ xe và hàng, thời điểm chuyển trách nhiệm phải có sự kiện bàn giao tương ứng.

Nếu sử dụng đầu kéo và rơ-moóc, hoặc cấu hình nhiều bộ phận phương tiện, quy tắc kiểm tra phải áp dụng cho cấu hình thực tế được điều vận. Không lấy năng lực của đầu kéo thay cho năng lực chuyên chở của cả cấu hình. Chi tiết điều kiện kỹ thuật hoặc hồ sơ phải theo danh mục kiểm soát do bộ phận có thẩm quyền cung cấp, không suy ra từ tên loại xe.

### 3.3. Dòng danh sách hàng

Mỗi dòng cần nhận diện được:

- Kiện, vận đơn và đơn hàng liên quan, nếu hệ thống quản lý các đối tượng đó.
- Chuyến và chặng mà dòng hàng phục vụ.
- Điểm xếp, điểm dỡ dự kiến.
- Khối lượng, thể tích, số lượng đơn vị vật lý và nguồn của các số đo.
- Trạng thái kế hoạch cùng lý do giữ hoặc loại khỏi chuyến.
- Tham chiếu lần xác nhận lên xe, dỡ xuống và bàn giao tại đích.
- Phiên bản danh sách hàng mà dòng thuộc về.

Thông tin người nhận chỉ nên xuất hiện ở mức cần thiết cho công việc. Một bảng kê trung chuyển không mặc nhiên cần toàn bộ dữ liệu cá nhân hoặc thông tin thanh toán của khách hàng.

### 3.4. Nhật ký quét và sự kiện bàn giao

Một sự kiện nên chứa mã sự kiện duy nhất, loại nghiệp vụ, mã kiện hoặc vật chứa, mã chuyến, điểm thao tác, người thao tác, thiết bị và tham chiếu phân công hoặc phiên bản danh sách hàng liên quan.

Cần giữ riêng:

- `occurred_at`: thời điểm thao tác thực sự xảy ra theo nguồn đã ghi nhận.
- `recorded_at`: thời điểm hệ thống trung tâm nhận được sự kiện.
- Kết quả xử lý: được chấp nhận, trùng lặp, từ chối hoặc cần xác minh.
- Lý do và sự kiện được hiệu chỉnh hoặc thay thế, nếu có.

Các địa điểm phải thống nhất quy ước múi giờ và độ chính xác thời gian. Khi thiết bị mất kết nối hoặc sai đồng hồ, không chỉ dựa vào dấu thời gian do thiết bị gửi để kết luận sự kiện nào có quyền ghi đè sự kiện nào.

## 4. Quy trình từ lập chuyến đến đóng chuyến

### Bước 1: Xác định phạm vi chuyến

Điều vận xác định chặng, lịch dự kiến, điểm nhận và điểm trả hàng. Nếu tuyến có nhiều điểm dừng, mỗi dòng hàng phải có điểm lên và điểm xuống rõ ràng để tính hàng còn trên xe theo từng đoạn.

Không cộng toàn bộ hàng của mọi đoạn rồi mặc định xe phải chở cùng lúc. Ngược lại, cũng không chỉ kiểm tra tổng hàng tại điểm đầu nếu các điểm sau còn nhận thêm hàng.

### Bước 2: Gán nguồn lực và kiểm tra xung đột

Hệ thống đối chiếu lịch sử dụng xe và tài xế với chuyến mới. Khoảng thời gian kiểm tra phải bao gồm các khoảng chuẩn bị, quay đầu hoặc nghỉ theo chính sách vận hành áp dụng, không chỉ giờ chạy dự kiến.

Một xe hoặc một tài xế bị gán cho hai chuyến có thời gian chồng lấn phải bị chặn hoặc đưa vào luồng điều phối có thẩm quyền. Chuyến đi chung thực sự phải được biểu diễn bằng một cấu trúc chuyến phù hợp, không giải quyết bằng cách cho cùng một xe tồn tại độc lập trên hai chuyến vật lý cùng lúc.

### Bước 3: Lập danh sách hàng dự kiến

Kho và điều vận chọn các kiện đủ điều kiện đi chặng đó. Các kiện đang bị giữ xử lý, chưa có dữ liệu bắt buộc hoặc đang thuộc trách nhiệm vận chuyển của chuyến khác không được âm thầm đưa vào tải thực tế.

Kiểm tra năng lực phải sử dụng định mức vận hành được phê duyệt cho đúng xe, tuyến và loại hàng. Khối lượng, thể tích, số vị trí chứa hàng hoặc điều kiện xếp dỡ là các ràng buộc riêng. Đạt ràng buộc khối lượng không có nghĩa mọi ràng buộc khác đều đạt.

### Bước 4: Quét xếp hàng và đối chiếu

Tại khu vực xếp tải, người vận hành xác nhận mã chuyến hoặc cửa xếp trước khi quét kiện. Mỗi quét phải được kiểm tra với đúng chuyến, điểm xếp, trạng thái kiện và phân công đang hiệu lực.

Màn hình nên phân biệt ít nhất:

- Dự kiến nhưng chưa lên xe.
- Đã lên xe hợp lệ.
- Đã dỡ lại khỏi xe.
- Có quét nhưng bị từ chối hoặc đang chờ xác minh.
- Có trên xe nhưng chưa được phê duyệt trong danh sách.

Không chỉ hiển thị “đã quét 100%” nếu mẫu số vẫn chứa hàng đã tạm giữ hoặc nếu số quét bao gồm các bản ghi trùng.

### Bước 5: Chốt bàn giao và cho phép xuất bến

Trước xuất bến, kho và tài xế đối chiếu tập kiện thực tế. Mỗi chênh lệch cần được giải quyết bằng một hành động rõ: bổ sung hàng, dỡ hàng, tạm giữ, chuyển chuyến hoặc ghi nhận ngoại lệ theo thẩm quyền.

Tại thời điểm cho phép xuất bến, hệ thống lưu một ảnh chụp nghiệp vụ gồm:

- Phương tiện và tài xế đã xác nhận.
- Phiên bản danh sách hàng, tập mã kiện và tổng số kiện.
- Tổng tải đã kiểm tra, cùng các điều kiện kiểm soát liên quan.
- Người giao, người nhận, thời điểm và địa điểm bàn giao.
- Các ngoại lệ đã được phê duyệt, nếu chính sách cho phép.

Nếu bất kỳ dữ liệu quyết định nào thay đổi sau kiểm tra, phải đánh giá lại hiệu lực của kết quả kiểm tra. Không để một dấu “đã kiểm tra” của xe cũ áp dụng cho xe mới.

### Bước 6: Ghi nhận đến nơi và bàn giao tại đích

“Xe đã đến” và “kho đã nhận đủ” là hai sự kiện khác nhau. Kho đích đối chiếu danh sách xuất bến với tập kiện thực nhận, ghi rõ thiếu, thừa, sai điểm đến, mã không đọc được hoặc tình trạng cần kiểm tra.

Bàn giao thiếu phải giữ được tập kiện đã nhận và tập kiện chưa nhận. Không chuyển cả vận đơn thành “đã nhập kho” chỉ vì đã nhận một trong nhiều kiện của vận đơn.

### Bước 7: Đóng chuyến theo tiêu chí rõ ràng

Cần thống nhất “đóng chuyến” có nghĩa là kết thúc vận hành hay đã giải quyết toàn bộ đối soát. Nếu cho phép kết thúc vận hành khi còn chênh lệch, hệ thống vẫn phải hiển thị chênh lệch đang mở, người xử lý và hạn xử lý. Không dùng trạng thái đóng để làm biến mất trách nhiệm đối với kiện còn thiếu.

## 5. Các quy tắc liên kết cần viết thành điều kiện kiểm tra

### 5.1. Quy tắc về nguồn lực

1. Mỗi chuyến thực thi có đúng một cấu hình phương tiện chính đang hiệu lực tại thời điểm xuất bến theo mô hình của bài.
2. Phải có tài xế chính đã được xác nhận; tài xế phụ không thay thế tài xế chính bằng cách ghi đè tên.
3. Xe và người được phân công phải đáp ứng các điều kiện vận hành được áp dụng cho chuyến. Các ngưỡng, hồ sơ và ngoại lệ cần có nguồn cấu hình cùng người quản lý.
4. Không cho xuất bến khi còn xung đột lịch chưa được xử lý.
5. Thay xe hoặc thay người sau khi đã kiểm tra làm phát sinh kiểm tra lại các điều kiện bị tác động. Không phải thay tên hiển thị là xong.

### 5.2. Quy tắc về kiện và danh sách hàng

6. Một kiện có thể có nhiều liên kết kế hoạch cho các chặng nối tiếp, nhưng không được đồng thời được xác nhận đang nằm trên hai chuyến vật lý khác nhau trong cùng phạm vi vận chuyển.
7. Khi đổi chuyến trước xuất bến, cần chấm dứt liên kết kế hoạch cũ phù hợp và ghi nhận các thao tác vật lý nếu kiện đã lên xe cũ. Chỉ sửa mã chuyến là không đủ.
8. Một mã kiện xuất hiện nhiều lần do quét lại không làm tăng số kiện, khối lượng hoặc số tiền tham chiếu.
9. Tập kiện xuất bến phải khớp tập kiện đã được chấp nhận lên xe và chưa dỡ xuống. Ngoại lệ phải được mô tả rõ, không được biến một quét bị từ chối thành quét hợp lệ chỉ để khớp tổng.
10. Không tự phân bổ khối lượng thiếu bằng không. Kiện thiếu số đo phải bị giữ hoặc đi qua cơ chế ước tính đã được cho phép, có nhãn và ngưỡng kiểm soát rõ ràng.
11. Khả năng xếp được hàng không chỉ là tổng khối lượng và thể tích. Còn phải kiểm tra các ràng buộc vận hành thực sự được áp dụng, như vị trí xếp và khả năng dỡ tại các điểm.

### 5.3. Quy tắc về thay đổi và chứng cứ

12. Bản danh sách đã dùng để bàn giao hoặc xuất bến phải truy xuất lại được. Sửa thông tin hiện hành không được làm thay đổi nội dung mà hai bên đã xác nhận trong quá khứ.
13. Ghi nhận sai được sửa bằng sự kiện hiệu chỉnh có lý do, người thực hiện và tham chiếu bản gốc; không xóa dấu vết cần cho đối soát.
14. Sự kiện đến muộn phải được kiểm tra theo ngữ cảnh lịch sử. Không tự đưa trạng thái hiện tại lùi từ đã bàn giao về đã lên xe.
15. Chuyển trách nhiệm cần nêu rõ bên giao, bên nhận và tập hàng. Không suy ra trách nhiệm chỉ từ người dùng đang đăng nhập hoặc tài xế được gán mới nhất.

### Công thức đối chiếu tối thiểu

Với một chặng không có nhận hoặc trả hàng dọc đường:

```text
Tập hàng rời kho = tập kiện lên xe hợp lệ trước xuất bến
                  trừ tập kiện đã dỡ lại hợp lệ trước xuất bến

Tập hàng còn phải giải trình tại đích = tập hàng rời kho
                                      trừ tập hàng đã được kho đích chấp nhận
                                      trừ tập hàng đã được bàn giao hợp lệ ở nơi khác
```

Đây là phép toán trên **tập mã kiện**, không phải lấy số dòng quét trừ nhau. Các trường hợp phát hiện thêm hàng ngoài danh sách phải được quản lý riêng để tránh bù trừ một kiện thừa cho một kiện thiếu khác.

## 6. Phiên bản danh sách hàng và xử lý thay đổi

Một danh sách cần có mã, phiên bản và thời điểm có hiệu lực. Bản nháp có thể chỉnh trong phạm vi cho phép. Bản đã xác nhận cần được bảo toàn và có bản mới hoặc phụ lục thay đổi để giải thích sự khác biệt.

| Tình huống | Hành động nghiệp vụ | Dấu vết phải giữ |
|---|---|---|
| Thêm kiện trước khi chốt | Kiểm tra điều kiện, thêm vào kế hoạch, quét lên xe và kiểm tra lại tải | Người thêm, lý do, phiên bản và quét hợp lệ |
| Bỏ kiện chưa lên xe | Đánh dấu giữ hoặc loại khỏi chuyến, chỉ rõ nơi và luồng xử lý tiếp | Lý do, người quyết định, kế hoạch thay thế nếu đã có |
| Bỏ kiện đã lên xe | Dỡ vật lý, xác nhận kho nhận lại, cập nhật danh sách | Quét dỡ, người nhận lại, vị trí lưu và phiên bản mới |
| Đổi xe trước xuất bến | Kết thúc phân công cũ, phân công xe mới, kiểm tra lại và xác nhận chuyển hàng nếu đã xếp | Xe cũ, xe mới, tập kiện chuyển, kiểm tra tải mới |
| Đổi tài xế | Kết thúc phân công cũ theo hiệu lực, xác nhận người mới và bàn giao trách nhiệm | Hai người, thời điểm, tập hàng và chênh lệch |
| Chuyển xe sau xuất bến | Theo quy ước bài: tạo chuyến tiếp nối và bàn giao thực tế | Quan hệ giữa hai chuyến và tập kiện từng bên nhận |
| Sửa biển số hiển thị bị nhập sai | Phân biệt sửa dữ liệu với việc thực sự đổi xe | Dữ liệu trước và sau, lý do, người duyệt khi cần |
| Hủy chuyến sau khi đã xếp hàng | Dỡ và nhận lại hàng hoặc chuyển sang chuyến khác có chứng cứ | Nơi nhận lại, các kiện đã xử lý, liên kết chuyển tiếp |

Một thao tác cập nhật có thể tác động nhiều đối tượng. Ví dụ, chuyển kiện từ chuyến A sang chuyến B cần kiểm soát để không có trạng thái trung gian bị hiểu là đang ở cả hai xe. Nếu phải thực hiện nhiều bước ngoài hiện trường, dùng trạng thái “chờ chuyển giao” và ngăn xuất bến liên quan cho đến khi xác nhận xong; không giả vờ mọi bước đã hoàn thành cùng lúc.

## 7. Quét trùng, cập nhật sai thứ tự và mất kết nối

### Quét trùng không phải lúc nào cũng là cùng một lỗi

Có hai tình huống khác nhau:

- **Gửi lại cùng sự kiện:** thiết bị thử gửi lại sau khi chưa nhận được phản hồi. Mã sự kiện không đổi; hệ thống trả lại kết quả đã xử lý và không cộng lại tải.
- **Quét lại thật sự:** người vận hành quét cùng kiện lần thứ hai, tạo mã sự kiện khác. Hệ thống vẫn phải kiểm tra trạng thái nghiệp vụ để không xác nhận lên cùng xe hai lần.

Không chặn mọi quét cùng mã kiện trong ngày. Một kiện có thể được lên xe, dỡ lại rồi lên xe khác theo những sự kiện hợp lệ khác nhau.

### Sự kiện đến muộn cần được hiểu theo hành động

Một quét lên xe được tạo trước khi kiện đã dỡ xuống nhưng được gửi lên muộn không được tự làm kiện quay lại xe. Kết quả xử lý có thể là ghi nhận sự kiện lịch sử hoặc chuyển sang xác minh, tùy mức độ đủ tin cậy của chuỗi sự kiện. Điều quan trọng là giữ nguyên sự thật hiện tại đã được xác nhận và không làm biến mất mâu thuẫn.

Trường hợp hai thiết bị đồng thời quét cùng kiện vào hai chuyến khác nhau phải có cơ chế kiểm soát xung đột ở mức kiện. Ít nhất một bên cần bị từ chối hoặc chờ xác minh; không hiển thị cả hai như đã thành công rồi hy vọng bước đối soát cuối ngày tự sửa.

### Khi mất kết nối

Cần thống nhất trước:

- Thiết bị có được ghi nhận tạm thời việc xếp hàng không?
- Thiết bị đã tải phiên bản danh sách nào và phân công nào?
- Có được xuất bến khi còn sự kiện chưa đồng bộ không?
- Ai có quyền phê duyệt quy trình dự phòng và dùng bằng chứng gì?
- Khi có mâu thuẫn sau đồng bộ, ai đang chịu trách nhiệm giữ hàng trong lúc xử lý?

Trạng thái “đã lưu trên thiết bị” không đồng nghĩa “đã được hệ thống chấp nhận”. Nếu chính sách không cho xuất bến khi chưa đồng bộ, phải chặn ở cổng. Nếu có quy trình dự phòng, phải lưu được danh sách, chữ ký hoặc hình thức xác nhận được phê duyệt và đưa các bản ghi chờ đối soát vào diện theo dõi, không đánh dấu đã khớp hoàn toàn.

## 8. Sản phẩm mẫu: đổi xe và xuất bến một phần

Các mã và số liệu dưới đây là **tình huống giả lập**, chỉ dùng cho bài học. Định mức xe đã được giả định là giới hạn được phép sử dụng trong tình huống, không phải ngưỡng chung cho mọi phương tiện.

### 8.1. Kế hoạch ban đầu

Chuyến `C-240` vận chuyển từ kho A đến kho B. Tài xế chính là `TX-07`. Phương tiện dự kiến `XE-01` có giới hạn vận hành 1.200 kg và 9,0 m³.

| Đơn hàng | Vận đơn | Kiện | Khối lượng | Thể tích | COD của cả vận đơn |
|---|---|---|---:|---:|---:|
| DH-501 | VD-A | A1 | 280 kg | 2,0 m³ | 1.800.000 đồng |
| DH-501 | VD-A | A2 | 220 kg | 1,6 m³ | Không cộng lại |
| DH-501 | VD-A | A3 | 100 kg | 0,8 m³ | Không cộng lại |
| DH-502 | VD-B1 | B1 | 180 kg | 1,4 m³ | 900.000 đồng |
| DH-502 | VD-B1 | B2 | 120 kg | 0,9 m³ | Không cộng lại |
| DH-502 | VD-B2 | C1 | 200 kg | 1,3 m³ | 0 đồng |
| **Tổng** | **3 vận đơn** | **6 kiện** | **1.100 kg** | **8,0 m³** | **2.700.000 đồng tham chiếu** |

`DH-502` có hai vận đơn; `VD-A` có ba kiện. Các quan hệ này không thay đổi chỉ vì hàng được chia sang những chuyến khác nhau.

Danh sách phiên bản 1 dự kiến đủ sáu kiện. Tất cả COD là nghĩa vụ ở bước giao người nhận sau này; chặng A → B trong tình huống không có nghiệp vụ thu tiền COD.

### 8.2. Diễn biến xếp tải

1. Kho phát hiện `A3` chưa đủ điều kiện xuất kho và giữ lại tại vị trí chờ xử lý. `A3` chưa lên xe.
2. Năm kiện `A1`, `A2`, `B1`, `B2`, `C1` được xác nhận lên `XE-01`. Danh sách phiên bản 2 thể hiện 5 kiện, tổng 1.000 kg và 7,2 m³; `A3` vẫn có dấu vết giữ lại.
3. `B1` bị quét lại. Hệ thống ghi nhận quét trùng nghiệp vụ nhưng số kiện vẫn là 5, không thành 6.
4. Trước xuất bến, `XE-01` không tiếp tục được phân công. Điều vận thay bằng `XE-02`, giới hạn 900 kg và 7,0 m³.
5. Tập 5 kiện vượt giới hạn xe mới cả về khối lượng lẫn thể tích. Hệ thống không cho dùng kết quả kiểm tra tải của xe cũ để xuất bến.
6. Điều vận quyết định giữ lại `C1`. Kho xác nhận dỡ `C1` khỏi xe cũ và nhận lại vào vị trí chờ; bốn kiện còn lại được chuyển sang xe mới có kiểm đếm và xác nhận tương ứng. Phân công xe cũ kết thúc, xe mới được xác nhận. Danh sách phiên bản 3 được chốt cho xuất bến.

Tập hàng cuối cùng đi `C-240` là `{A1, A2, B1, B2}`:

```text
Số kiện    = 4
Khối lượng = 280 + 220 + 180 + 120 = 800 kg
Thể tích   = 2,0 + 1,6 + 1,4 + 0,9 = 5,9 m³

So với XE-02:
800 kg <= 900 kg
5,9 m³ <= 7,0 m³
```

Hai kiểm tra tổng này đạt. Việc xuất bến vẫn phụ thuộc các điều kiện khác đã được quy định, không thể chỉ nhìn hai phép so sánh để kết luận mọi điều kiện xếp tải đều an toàn.

Sau xuất bến:

- `VD-A`: có 2/3 kiện đi `C-240`; không gắn toàn bộ vận đơn thành đã rời kho A.
- `VD-B1`: có 2/2 kiện đi `C-240`.
- `VD-B2`: có 0/1 kiện đi `C-240`; không được coi là đang trên xe chỉ vì cùng đơn `DH-502` với `VD-B1`.
- `A3` và `C1`: còn tại kho A theo các trạng thái và trách nhiệm đã xác nhận, chờ xử lý tiếp; không tự bịa mã chuyến kế tiếp.

### 8.3. Sự kiện đến muộn tại kho và tại đích

Tất cả thời điểm trong bảng dùng cùng múi giờ của tình huống.

| Thời điểm phát sinh | Thời điểm hệ thống nhận | Sự kiện | Kết quả cần có |
|---|---|---|---|
| 08:15 | 08:40 | Quét cũ xác nhận `C1` lên `XE-01` được gửi muộn | Không đưa `C1` trở lại tập hàng xuất bến vì đã có xác nhận dỡ và nhận lại lúc 08:22; giữ chuỗi chứng cứ để đối chiếu |
| 08:30 | 08:30 | `C-240` xuất bến với `XE-02`, danh sách phiên bản 3 | Khóa ảnh chụp 4 kiện, 800 kg, 5,9 m³ và người nhận trách nhiệm |
| 11:10 | 11:10 | Xe đến kho B | Ghi nhận đến nơi, chưa tự xác nhận đủ 4 kiện |
| 11:12 | 11:12 | Kho B nhận `A1`, `B1`, `B2` | Đã nhận 3/4 kiện; `A2` còn chờ xác nhận |
| 11:13 | 11:25 | Kho B quét nhận `A2` khi thiết bị mất kết nối | Trước đồng bộ vẫn còn một kiện chưa khớp; sau khi kiểm tra hợp lệ thì nhận đủ 4/4 |

Không chọn “bản ghi được gửi lên sau cùng thắng”. Quét cũ của `C1` và quét nhận muộn của `A2` cần cách xử lý khác nhau vì ý nghĩa nghiệp vụ và chuỗi bàn giao khác nhau.

### 8.4. COD không thay đổi chỉ vì đổi xe hoặc chia chuyến

Tổng COD tham chiếu của ba vận đơn trong kế hoạch là 2.700.000 đồng. Không được nhân số tiền của `VD-A` với ba kiện hoặc chia đều 1.800.000 đồng cho ba kiện nếu chưa có quy tắc được phê duyệt.

Trong tình huống:

- Tài xế tuyến A → B chưa thu COD, nên số tiền COD thực thu trên chặng này là 0.
- Giao đủ bốn kiện tại kho B không phải giao hàng thành công cho người nhận.
- Đổi tài xế hoặc đổi xe không tạo ra khoản thu hoặc khoản nộp tiền.
- Việc giao một phần `VD-A` cho người nhận ở bước sau phải xét chính sách chấp nhận giao một phần, số tiền cần thu cho lần giao đó và bằng chứng giao hàng. Không lấy tỷ lệ 2/3 kiện để tự tính COD.

Nếu doanh nghiệp còn giao nhận tiền mặt giữa các điểm, tiền cần một biên bản bàn giao riêng, tham chiếu bảng kê COD và các khoản thu thực tế. Không trộn “tiền phải thu trong tương lai” với “tiền đang được tài xế giữ”.

### 8.5. Bộ đầu ra nghiệp vụ hoàn chỉnh và lý do thiết kế

Đầu ra dưới đây là mẫu hồ sơ chốt cho chính kịch bản `C-240`, không phải dữ liệu thật. Các mã hồ sơ bổ sung chỉ dùng để liên kết chứng cứ trong mẫu. Kho A giao và `TX-07` nhận lúc xuất bến; người dùng thực tế của từng bên phải được lưu bằng tài khoản xác nhận, không chỉ bằng nhãn vai trò.

| Hồ sơ | Nội dung chốt cần lưu |
|---|---|
| Phân công xe | Phân công `PC-X1` của `XE-01` đã kết thúc trước xuất bến; `PC-X2` của `XE-02` đã xác nhận và có hiệu lực tại 08:30; liên kết lý do đổi và chứng cứ chuyển bốn kiện |
| Phân công tài xế | `PC-T1`, chuyến `C-240`, tài xế chính `TX-07`, đã xác nhận; không thay người chỉ vì thay xe |
| Danh sách xuất bến | `DS-C240`, phiên bản 3, kho A → kho B, `{A1, A2, B1, B2}`, 4 kiện, 800 kg, 5,9 m³; giữ bản 1 và 2 để tra cứu |
| Bàn giao xuất | `BG-C240-X`, lúc 08:30, tại kho A, bên giao kho A và bên nhận `TX-07` cùng xác nhận đúng `DS-C240` phiên bản 3 và `PC-X2`/`PC-T1`; lưu định danh người thao tác và tham chiếu chứng cứ |
| Hàng không xuất | `A3`: kho A giữ, chưa lên xe; `C1`: đã dỡ và kho A nhận lại lúc 08:22; mỗi kiện có vị trí chờ, người nhận giữ và lý do, không nằm trong 4 kiện xuất |
| Kiểm tra trước cổng | Tải 800/900 kg và 5,9/7,0 m³ đạt; chỉ cho xuất khi các điều kiện bắt buộc khác, phân công và xác nhận bàn giao cũng đạt trên cùng phiên bản |
| Đối chiếu kho B | 11:12: nhận `{A1, B1, B2}`, chờ `{A2}`; 11:25: chấp nhận quét phát sinh 11:13 của `A2`, khớp 4/4, lưu người giao/nhận và chứng cứ nhận từng kiện |
| Kết quả chặng | Bàn giao đủ 4 kiện thực xuất tại kho B; `VD-A` chỉ có 2/3 kiện tại B, `VD-B1` có 2/2, `VD-B2` có 0/1; không kết luận giao khách thành công |
| Đối soát tiền | COD tham chiếu kế hoạch 2.700.000 đồng; COD thực thu trên chặng 0 đồng, tiền phải nộp từ khoản thu chặng này 0 đồng; không tạo dòng thu tiền từ bảng kê hàng |
| Kết thúc chuyến | Chỉ đóng theo tiêu chí đã thống nhất sau khi đối chiếu nhận đủ, phân công kết thúc phù hợp và không còn chênh lệch chặng chưa được giải trình; hàng giữ ở A tiếp tục có hồ sơ xử lý riêng |

**Ba quyết định thiết kế cần bảo vệ khi rà soát:**

1. **Neo theo tập kiện và phiên bản, không theo tổng số.** Hai tập có cùng 4 kiện chưa chắc là cùng hàng. Lưu mã kiện của bản 3 giúp phát hiện thiếu `A2` dù có kiện khác xuất hiện thừa.
2. **Phân công và bàn giao là hai bằng chứng khác nhau.** `PC-X2` cho biết xe nào được phép chạy; `BG-C240-X` cùng chứng cứ chuyển xe cho biết bốn kiện thực sự đã được giao cho ai trên xe nào. Nhờ vậy đổi xe không xóa trách nhiệm ở bước chuyển hàng.
3. **Tách kết quả chặng khỏi lần giao và tiền.** Bản nhận 4/4 ở kho B kết thúc đối chiếu hàng của chặng này, không phải bằng chứng giao khách hoặc thu COD. Cách tách này ngăn nhân hoặc chia tiền theo số kiện của vận đơn.

**Nhánh ngoại lệ cần kiểm chứng:** Khi quét cũ của `C1` tới lúc 08:40, hồ sơ xuất bến vẫn là bản 3 với bốn kiện. Nhật ký giữ quét cũ, liên kết xác nhận dỡ 08:22 và ghi kết quả không thay đổi tập xuất; nếu không đủ chứng cứ nhận lại thì mở chênh lệch để xác minh, không âm thầm sửa ảnh chụp. Quét nhận `A2` đến muộn lại được xét nhận vì phù hợp tập xuất, đúng kho đích và không mâu thuẫn sự kiện đã chấp nhận.

## 9. Ranh giới trách nhiệm và quyền thao tác

| Vai trò | Trách nhiệm chính | Không được mặc định có quyền |
|---|---|---|
| Điều vận | Lập chuyến, phân công, điều chỉnh lịch và nguồn lực | Xác nhận kho đã xếp hàng thay người thực hiện mà không có bằng chứng |
| Nhân viên kho đi | Quét xếp dỡ, đối chiếu danh sách, bàn giao xuất | Tự xóa lịch sử giữ hàng hoặc thay đổi tiền phải thu |
| Tài xế | Xác nhận nhận chuyến, nhận tập hàng và bàn giao tiếp | Tự thay biển số hoặc thay tập kiện đã khóa mà không theo quy trình |
| Nhân viên kho đến | Xác nhận thực nhận và chênh lệch tại đích | Xác nhận đã giao đến khách hàng khi mới nhập kho |
| Người xử lý ngoại lệ | Xác minh, phê duyệt hiệu chỉnh theo thẩm quyền | Sửa lịch sử không lưu lý do và người chịu trách nhiệm |
| Bộ phận đối soát | Đối chiếu bàn giao hàng, chứng từ và tiền theo phạm vi | Suy ra khoản thu COD từ trạng thái chuyến |

Phân quyền cần bám vào hành động và giai đoạn. Chẳng hạn, điều vận có thể sửa bản nháp nhưng sau khi xuất bến chỉ được mở yêu cầu điều chỉnh, không trực tiếp sửa tập kiện đã ký nhận. Mọi lần xem hoặc xuất thông tin nhạy cảm cũng cần theo phạm vi công việc thực tế.

Khi có tranh chấp, bằng chứng cần đủ để tái dựng: ai xác nhận, xác nhận cho tập kiện nào, theo phiên bản nào, tại đâu, khi nào và dưới phân công nào. Một tên tài xế hiện tại trên màn hình không thay thế được chuỗi chứng cứ này.

## 10. Chuyển quy tắc thành tiêu chí nghiệm thu

Các tiêu chí dưới đây minh họa cho mô hình trong bài. Khi áp dụng, phải thay các điều kiện còn phụ thuộc chính sách bằng quy định đã thống nhất với kho, điều vận và bộ phận đối soát.

### Tình huống 1: Xuất bến bình thường

- **Cho trước:** xe và tài xế chính đã xác nhận, không có xung đột lịch, tập kiện thực tế khớp bản chốt và mọi kiểm tra bắt buộc đều đạt.
- **Khi:** người có quyền xác nhận xuất bến.
- **Thì:** hệ thống ghi mốc xuất bến, lưu phiên bản danh sách cùng phân công và bàn giao tương ứng; không đánh dấu đã giao khách hàng hay đã thu COD.

### Tình huống 2: Có kiện dự kiến nhưng chưa xếp

- **Cho trước:** danh sách dự kiến có 6 kiện, mới xác nhận lên xe 5 kiện.
- **Khi:** yêu cầu xuất bến.
- **Thì:** hệ thống báo chênh lệch bằng đúng mã kiện; chỉ cho tiếp tục sau khi đã bổ sung hàng hoặc xử lý giữ, loại hay ngoại lệ theo chính sách. Không tự nhận đủ 6 kiện.

### Tình huống 3: Quét trùng

- **Cho trước:** `B1` đã được xác nhận lên chuyến.
- **Khi:** nhận lại cùng mã sự kiện, hoặc nhận quét lên xe lần hai có mã sự kiện khác.
- **Thì:** cả hai trường hợp đều không tăng tải lần nữa; nhật ký phân biệt được gửi lại sự kiện với quét lặp nghiệp vụ.

### Tình huống 4: Đổi xe làm vượt tải

- **Cho trước:** tập hàng 1.000 kg và 7,2 m³ từng đạt kiểm tra trên xe cũ; xe mới chỉ được phân công với giới hạn 900 kg và 7,0 m³.
- **Khi:** lưu phân công xe mới và yêu cầu xuất bến.
- **Thì:** kết quả kiểm tra cũ không còn đủ hiệu lực; hiển thị cả hai phần vượt và không cho xuất bến cho đến khi xử lý hợp lệ.

### Tình huống 5: Quét cũ đến sau sự kiện dỡ

- **Cho trước:** `C1` đã được xác nhận dỡ và kho đã nhận lại.
- **Khi:** một sự kiện lên xe trước đó đến muộn.
- **Thì:** không tự đưa `C1` vào danh sách đã xuất bến; lưu sự kiện và kết quả xử lý, đưa xác minh nếu chuỗi chứng cứ không đủ rõ.

### Tình huống 6: Mất kết nối ở kho đích

- **Cho trước:** chuyến có 4 kiện đã xuất bến, trung tâm mới nhận xác nhận nhập của 3 kiện.
- **Khi:** thiết bị còn một xác nhận chưa đồng bộ.
- **Thì:** màn hình trung tâm vẫn thể hiện 3/4 đã khớp và trạng thái chờ; chỉ chuyển thành đủ 4/4 sau khi sự kiện cuối được kiểm tra và chấp nhận. Nếu có quy trình dự phòng, trạng thái phải cho biết nguồn xác nhận thay thế.

### Tình huống 7: Chuyển xe sau xuất bến

- **Cho trước:** chuyến đang vận chuyển, xe khác đến nhận hàng để tiếp tục.
- **Khi:** điều vận xử lý chuyển xe.
- **Thì:** theo quy ước bài, tạo chuyến tiếp nối và liên kết bàn giao từng kiện; bản xuất bến cũ vẫn phản ánh xe, người và hàng tại thời điểm trước đó. Các kiện chưa có xác nhận nhận tiếp vẫn nằm trong danh sách chênh lệch của lần chuyển giao.

### Tình huống 8: Giao một phần và COD

- **Cho trước:** vận đơn có ba kiện và một nghĩa vụ COD ở cấp vận đơn; chỉ hai kiện đã đến kho đích.
- **Khi:** hiển thị kết quả chuyến trung chuyển hoặc khởi tạo công việc giao cuối.
- **Thì:** không coi vận đơn đã giao đủ, không tạo khoản thu COD và không chia tiền theo số kiện. Công việc giao cuối phải dùng chính sách giao một phần và dữ liệu thu tiền tương ứng, nếu được phép.

### Tình huống 9: Tải chưa biết hoặc dữ liệu thay đổi

- **Cho trước:** một kiện thiếu số đo bắt buộc, hoặc số đo vừa được cập nhật sau lần kiểm tra tải gần nhất.
- **Khi:** chốt danh sách.
- **Thì:** không lấy giá trị thiếu bằng 0; yêu cầu bổ sung hoặc áp dụng đúng cơ chế ước tính được cho phép. Kiểm tra tải phải dùng dữ liệu có hiệu lực mới và lưu nguồn số đo.

## Lỗi thường gặp và cách sửa

| # | Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|---|
| 1 | Chỉ lưu tên tài xế và biển số hiện tại, ghi đè khi thay đổi | Đồng nhất dữ liệu hiển thị với lịch sử phân công nên không biết ai giữ hàng trong khoảng chuyển giao | Dùng mã xe, mã tài xế ổn định; tạo phân công có hiệu lực và bàn giao riêng. Sai: thay tên cũ → Đúng: kết thúc phân công cũ, xác nhận người mới và tập kiện thực nhận |
| 2 | Gán chuyến ở cấp vận đơn rồi coi mọi kiện đều đi | Không quản lý tập kiện nên ghi sai giao một phần và bỏ sót thiếu hàng | Tổng hợp từ dòng kiện hợp lệ. Sai: `VD-A` đã đi đủ → Đúng: `VD-A` có 2/3 kiện đi `C-240`, `A3` còn ở A |
| 3 | Xóa kiện khỏi bảng kê để số lượng khớp | Nhầm loại kế hoạch với dỡ vật lý, che mất vị trí và trách nhiệm giữ hàng | Giữ lịch sử loại, lý do và vị trí; nếu đã lên xe phải có dỡ và kho nhận lại. Sai: xóa `C1` → Đúng: lưu dỡ `C1`, người nhận lại, bản danh sách mới |
| 4 | Lấy số lượt quét làm số kiện | Gửi lại sự kiện hoặc quét lặp làm tăng tải giả và có thể cộng lặp COD | Chống xử lý lại cùng mã sự kiện, sau đó kiểm tra nghiệp vụ theo kiện. Sai: quét `B1` hai lần là hai kiện → Đúng: một kiện, hai dấu vết với kết quả rõ ràng |
| 5 | Chọn cập nhật được nhận cuối cùng làm trạng thái đúng | Thiết bị ngoại tuyến gửi sự kiện cũ sau sự kiện mới, khiến hàng bị đưa trở lại xe sai | Kiểm tra chuỗi xếp/dỡ, phân công và phiên bản; giữ lịch sử hoặc mở xác minh. Sai: quét muộn `C1` làm tăng tập xuất → Đúng: bản 3 vẫn giữ bốn kiện |
| 6 | Gộp trạng thái hàng, chuyến, giao khách và tiền | Xe đến bị hiểu thành nhận đủ, nhận kho thành giao khách, giao khách thành đã nộp tiền | Tách kết quả theo đối tượng và chứng cứ. Sai: nhận đủ tại B sinh thu COD → Đúng: bàn giao kho đã đủ; lần giao dùng bằng chứng giao hàng, khoản thu dùng bảng kê COD và chứng từ tiền riêng |

## Bài thực hành

Các bài dưới đây độc lập với nhau và với `C-240`. Mã, tải và chính sách đều giả lập; không cộng dữ kiện giữa các bài. Mỗi bài yêu cầu một đầu ra có thể dùng để thảo luận với kho và điều vận, không yêu cầu thiết kế thuật toán hay cơ sở dữ liệu vật lý.

### Bài 1. Lập bảng kê và tổng hợp đúng cấp kiện

**Đầu vào:** Chuyến `T-11`, xe `V-11`, tài xế `D-11`, kho M → N. `O-11` gồm vận đơn `W-11` có hai kiện `P11` 120 kg/0,8 m³ và `P12` 80 kg/0,5 m³; COD cả `W-11` là 500.000 đồng. `O-12` gồm `W-12` có kiện `P13` 100 kg/0,7 m³, COD 0 đồng. Cả ba đủ điều kiện kế hoạch, nhưng tại thời điểm chốt `P11`, `P13` đã lên xe hợp lệ; `P12` chưa lên và đã được duyệt giữ ở M, người nhận giữ được ghi nhận. Một quét lặp `P11` có mã sự kiện mới bị đánh dấu trùng nghiệp vụ. Xe đủ năng lực và các điều kiện khác đã đạt; chặng này không thu COD.

**Yêu cầu đầu ra:** Lập bảng kê thực xuất gồm mã kiện, vận đơn và đơn hàng; tính số kiện, kg, m³. Ghi tỷ lệ thực xuất theo từng vận đơn, COD tham chiếu cấp vận đơn và COD thực thu chặng. Viết một điều kiện nghiệm thu để quét lặp không làm đổi kết quả.

### Bài 2. Đổi xe trước cổng và kiểm tra lại

**Đầu vào:** `T-22` còn trong kho, cùng tài xế `D-22`. Ba kiện `Q1` 250 kg/1,5 m³, `Q2` 200 kg/1,2 m³ và `Q3` 150 kg/1,0 m³ đã lên `V-21`. Xe này giới hạn 700 kg/4,0 m³ nhưng phải thay bằng `V-22` giới hạn 500 kg/3,0 m³. Điều vận đã duyệt giữ `Q3` ở kho; `Q1` và `Q2` phải đi cùng chuyến. Chưa có xác nhận dỡ hoặc chuyển hàng. Không có chênh lệch khác.

**Yêu cầu đầu ra:** Tính phần vượt trên xe mới nếu giữ cả ba kiện và tải cuối sau khi giữ `Q3`. Liệt kê thứ tự thao tác, bằng chứng và thay đổi phân công/danh sách cần có để được yêu cầu xuất bến lại. Giải thích vì sao chỉ sửa trường xe và xóa dòng `Q3` là chưa đạt.

### Bài 3. Phân xử nhật ký đến muộn

**Đầu vào:** Trước xuất bến `T-33`, trung tâm đã chấp nhận sự kiện `E1` xếp kiện `R1` lên `V-33` lúc 09:00; `E2` dỡ và kho nhận lại `R1` lúc 09:10; `E3` xếp lại `R1` lên đúng xe đó lúc 09:20. Các sự kiện có đủ người xác nhận và quan hệ trước/sau đáng tin cậy. Lúc 09:25 nhận lại chính `E1`; 09:26 nhận quét `E4` phát sinh 09:05, cũng là xếp `R1` lên `V-33`; 09:27 nhận quét `E5` xếp `R1` vào chuyến khác `T-34`. Không có xác nhận dỡ hay chuyển giao nào sau `E3`. Tất cả thời điểm cùng múi giờ.

**Yêu cầu đầu ra:** Lập bảng kết quả xử lý ba lần nhận 09:25–09:27, nêu tác động lên trạng thái hiện tại và tập hàng. Phân biệt gửi lại cùng sự kiện với quét lặp có mã khác. Nêu bằng chứng còn thiếu nếu người vận hành khẳng định `R1` đã chuyển sang `T-34`.

### Bài 4. Thiết kế bàn giao tiếp nối và đối soát tiền

**Đầu vào:** `T-44` đã xuất từ A đi B với xe `V-44`, tài xế `D-44`, ba kiện `{S1, S2, S3}` thuộc `W-44` của `O-44`. Giữa chặng xe không tiếp tục; theo quy ước bài phải mở chuyến tiếp nối `T-45`, xe `V-45`, tài xế `D-45`. Tại điểm chuyển H chỉ xác nhận `D-45` nhận `{S1, S2}`; chưa xác định vị trí `S3`, chưa có bên khác xác nhận nhận kiện này. Kho B sau đó nhận đủ `{S1, S2}` từ `T-45`. Ở bước giao cuối độc lập, chính sách đã duyệt cho khách nhận hai kiện này, COD cần thu cho lần giao `L-44-1` là 600.000 đồng. Bằng chứng giao hàng xác nhận hai kiện và khách trả 600.000 đồng; bảng kê COD ghi thu 600.000 đồng, nhưng chứng từ nộp tiền được xác nhận chỉ có 580.000 đồng, không có bù trừ hay khoản nộp nào khác.

**Yêu cầu đầu ra:** Thiết kế bảng liên kết hai chuyến, hai tài xế và tập kiện đã nhận/chưa giải trình; nêu bằng chứng cần giữ khi chuyển xe. Viết bốn tiêu chí Cho trước–Khi–Thì cho chuyển tiếp, nhận tại B, giao một phần và đối soát tiền. Tính lệch tiền, nêu cách giữ chênh lệch mở mà không sửa ngược kết quả bàn giao hoặc bằng chứng giao hàng.

<details>
<summary>Đáp án gợi ý cho Bài thực hành 1–4</summary>

1. **Bài 1:** Bảng kê thực xuất có `P11` → `W-11` → `O-11` và `P13` → `W-12` → `O-12`, tổng 2 kiện, 220 kg, 1,5 m³. `W-11` thực xuất 1/2 kiện, `W-12` 1/1; `P12` vẫn có hồ sơ giữ tại M. COD tham chiếu của `W-11` là 500.000 đồng một lần, của `W-12` là 0; không nhân theo số kiện và không tự tính số cần thu khi giao một phần. COD thực thu chặng là 0 vì không có nghiệp vụ thu. Tiêu chí: **Cho trước** `P11` đã lên hợp lệ, **Khi** nhận quét xếp lặp, **Thì** lưu kết quả trùng nhưng tập xuất vẫn `{P11, P13}`, không tăng tải hay tiền. Đây là tổng hợp theo kiện được chấp nhận, không theo số dòng quét.

2. **Bài 2:** Cả ba kiện là 600 kg/3,7 m³, vượt xe mới 100 kg và 0,7 m³. Giữ `Q3` làm tải đi còn 450 kg/2,7 m³, đạt hai giới hạn tổng. Trình tự cần có: chặn sử dụng kiểm tra xe cũ; lưu quyết định đổi xe và giữ hàng; dỡ ba kiện khỏi xe cũ với đối chiếu; kho xác nhận giữ `Q3` ở vị trí cụ thể; chuyển và xác nhận `{Q1, Q2}` lên `V-22`; kết thúc phân công xe cũ, xác nhận xe mới theo thời điểm thực tế; chốt phiên bản danh sách mới; kiểm tra lại điều kiện bị ảnh hưởng và bàn giao với `D-22` trước khi qua cổng. Các bước hiện trường có thể được tổ chức gộp theo quy trình được duyệt nhưng phải truy vết đủ hai tập chuyển và giữ, không ghi thành công khi chưa có bằng chứng. Chỉ sửa xe/xóa dòng không chứng minh kiện đã rời xe cũ, cũng không xác lập ai giữ `Q3`.

3. **Bài 3:** Kết quả tại 09:25 là gửi lại `E1`, trả kết quả cũ và không thực hiện xếp lần nữa. Tại 09:26, `E4` khác mã nhưng là quét xếp lặp trong giai đoạn trước `E2`; lưu như sự kiện lịch sử không tạo chuyển trạng thái mới, liên kết với chuỗi đã xác minh. Tại 09:27, `E5` xung đột với trạng thái `R1` đang trên `T-33` sau `E3`; từ chối/chờ xác minh chứ không nhận đồng thời ở `T-34`. Sau cả ba lần, `R1` vẫn được tính một lần trên `T-33`. Muốn xác nhận chuyển cần có dỡ/giao ra từ chuyến cũ, người nhận ở chuyến mới, thời điểm, địa điểm và tập kiện bàn giao; một lời khẳng định hoặc quét đơn lẻ không thay thế chuỗi này. Sự kiện `E3` vẫn hợp lệ dù cùng kiện và xe vì có lần dỡ `E2` ngăn cách, nên không được chặn mọi quét lặp trong ngày.

4. **Bài 4:** Bảng liên kết cần thể hiện `T-44`/`V-44`/`D-44` xuất `{S1, S2, S3}` và giao tiếp được `{S1, S2}`; `S3` chưa giải trình. `T-45`/`V-45`/`D-45` tham chiếu chuyến trước, nhận tại H và bàn giao B `{S1, S2}`, khớp 2/2 của chuyến tiếp nối. Giữ bản xuất cũ, bản tiếp nhận mới, định danh hai bên, mốc H, quét từng kiện và biên bản chênh lệch; không ghi `D-45` đã nhận `S3`. Trách nhiệm giải trình `S3` vẫn theo lần giữ hàng được xác nhận gần nhất của `T-44`, chưa được miễn chỉ vì đã mở chuyến khác. Bốn tiêu chí có thể viết:
   - **Cho trước** ba kiện thuộc bản xuất `T-44`, **Khi** `D-45` chỉ xác nhận hai kiện ở H, **Thì** `T-45` nhận hai kiện và mở chênh lệch `S3`, không ghi chuyển đủ ba.
   - **Cho trước** `T-45` xuất H với `{S1, S2}`, **Khi** kho B xác nhận hai kiện đó, **Thì** chặng tiếp nối khớp 2/2 nhưng vận đơn vẫn chỉ nhận 2/3 tại B và chênh lệch `S3` của bước trước còn mở.
   - **Cho trước** lần giao `L-44-1` được phép giao hai kiện và thu 600.000 đồng, **Khi** bằng chứng giao hàng xác nhận khách nhận/trả đúng, **Thì** ghi giao một phần cùng khoản thu 600.000 đồng, không đánh dấu `S3` đã giao hay chia COD theo tỷ lệ kiện.
   - **Cho trước** thu thực tế 600.000 đồng, nộp được xác nhận 580.000 đồng và không có bù trừ, **Khi** đối soát, **Thì** mở thiếu nộp 20.000 đồng, giao người xử lý/hạn xử lý, giữ liên kết bảng kê và chứng từ. Không hạ khoản thu còn 580.000 đồng để làm khớp vì việc nộp thiếu không thay đổi số khách đã trả.

</details>

## Câu hỏi tự kiểm tra

Dùng tình huống `C-240` ở mục 8 để trả lời trước khi mở đáp án:

1. Vì sao `VD-B2` không được đánh dấu đang đi `C-240` dù `DH-502` có hàng trên chuyến?
2. Sau khi bỏ `A3` nhưng trước khi giữ lại `C1`, tập hàng vượt giới hạn `XE-02` bao nhiêu?
3. Bản danh sách nào là căn cứ xác nhận hàng xuất bến? Có nên xóa hai bản trước không?
4. Tại 11:20, hệ thống trung tâm đã có bằng chứng nhận đủ hàng ở kho B chưa?
5. Có thể yêu cầu `TX-07` nộp 2.700.000 đồng chỉ dựa trên bảng kê chuyến không?
6. Nếu `A2` về sau có một lần giao thất bại, có được đổi kết quả chuyến A → B từ đã bàn giao sang giao thất bại không?

<details>
<summary>Đáp án gợi ý cho Câu hỏi tự kiểm tra 1–6</summary>

1. `VD-B2` chỉ có kiện `C1`, đã được nhận lại tại kho A. Quan hệ chung đơn hàng không thay thế quan hệ kiện thực tế của từng vận đơn.
2. Tập 5 kiện là 1.000 kg và 7,2 m³, vượt 100 kg và 0,2 m³. Bỏ `C1` làm tải còn 800 kg và 5,9 m³, đạt hai giới hạn tổng đã nêu.
3. Phiên bản 3 gắn với xác nhận xuất bến. Giữ các phiên bản trước cùng lịch sử thay đổi để giải thích `A3`, `C1` và việc đổi xe.
4. Chưa. Theo dữ kiện, quét `A2` chỉ đến trung tâm lúc 11:25. Tại 11:20 trung tâm có 3/4 kiện được khớp; không được coi giờ quét chưa nhận được là bằng chứng sẵn có.
5. Không. Đó là COD tham chiếu, chưa phải tiền thực thu hay tiền tài xế đang giữ. Cần khoản thu và chứng cứ bàn giao tiền thực tế nếu có.
6. Không. Kết quả lần giao cuối và kết quả bàn giao chặng trung chuyển là hai nghiệp vụ khác nhau. Giữ kết quả chặng đã được xác nhận, ghi lần giao thất bại cùng lý do và bằng chứng riêng.

</details>

## Checklist nghiệm thu

- [ ] Kiểm tra trạng thái tổng hợp truy xuống được đúng đơn hàng, vận đơn và tập mã kiện; một kiện đi không làm cả vận đơn thành đã đi đủ.
- [ ] Truy xuất được xe, tài xế, vai trò và khoảng hiệu lực tại thời điểm xuất bến, không chỉ phân công hiện tại.
- [ ] Chặn xung đột lịch xe/tài xế chưa xử lý; thay nguồn lực làm chạy lại đúng kiểm tra bị tác động.
- [ ] Đối chiếu bản xuất bến với tập kiện lên xe hợp lệ trừ kiện đã dỡ, không dùng tổng lượt quét.
- [ ] Lưu được phiên bản bảng kê đã bàn giao, bên giao/nhận, địa điểm, thời điểm và tham chiếu chứng cứ; sửa dữ liệu hiện hành không sửa bản cũ.
- [ ] Kiểm tra đổi xe hoặc loại kiện đã xếp có xác nhận chuyển/dỡ và nơi nhận giữ, không chỉ thay trường liên kết.
- [ ] Chạy ca gửi lại cùng mã sự kiện và quét mới trùng nghiệp vụ; cả hai không tăng số kiện, tải hoặc COD.
- [ ] Chạy ca quét cũ đến muộn sau dỡ và ca hai chuyến cùng nhận một kiện; kết quả không tạo hai nơi giữ hàng đồng thời.
- [ ] Kiểm tra trạng thái chưa đồng bộ được phân biệt với đã chấp nhận; quyền xuất bến ngoại tuyến có chính sách, người duyệt và chứng cứ dự phòng nếu được phép.
- [ ] Đối chiếu thiếu/thừa bằng từng mã kiện tại đích, không bù một kiện thừa cho một kiện thiếu; đóng vận hành không xóa chênh lệch còn mở.
- [ ] Kiểm tra giao một phần dùng chính sách và bằng chứng giao hàng riêng; số phải thu không tự chia theo số kiện của chuyến.
- [ ] Đối chiếu bảng kê COD với khoản thu và chứng từ nộp tiền; lệch tiền có số chênh, người xử lý và hạn xử lý, không sửa trạng thái hàng để che lệch.

## Kết luận

Liên kết phương tiện, tài xế, chuyến và danh sách hàng là bài toán quản lý sự thật theo thời gian, không phải chỉ thêm vài trường tham chiếu. Một thiết kế nghiệp vụ tốt luôn phân biệt được kế hoạch, thao tác vật lý và chuyển trách nhiệm; giữ đúng tập kiện ở mỗi chặng; bảo toàn bản bàn giao đã xác nhận; đồng thời không để quét trùng, sự kiện đến muộn hay thay đổi phân công tạo ra hàng hoặc tiền không có thật.

## Tài liệu tham khảo

1. [GS1 — EPCIS Standard](https://www.gs1.org/standards/epcis)
   Tra cứu mô hình sự kiện truy xuất hàng hóa, thời gian sự kiện, nơi ghi nhận và ngữ cảnh nghiệp vụ để mô tả quét, xếp dỡ và bàn giao qua các bên. Đây là nguồn chuẩn hóa trao đổi sự kiện, không phải quy tắc tự động chuyển trách nhiệm hay thu COD.
2. [GS1 — GS1 Logistic Label Guideline và SSCC](https://www.gs1.org/)
   Tìm theo đúng tên tài liệu trên cổng GS1 để tra cứu nhận diện đơn vị logistics bằng SSCC và liên kết nhãn với dữ liệu hàng; dùng khi phân biệt mã kiện với bao, lồng hoặc pallet. Mã nhận diện không tự chứng minh tập kiện thành viên thực tế tại mọi thời điểm.
3. [UNECE/UN-CEFACT — Multimodal Transport Reference Data Model](https://unece.org/trade/uncefact)
   Tra cứu mô hình dữ liệu tham chiếu vận tải đa phương thức, các khái niệm lô hàng, chặng vận chuyển, phương tiện và bên tham gia để đối chiếu thuật ngữ khi thiết kế liên kết chuyến và bảng kê. Không xem mô hình tham chiếu là bắt buộc phải sao chép nguyên cấu trúc hệ thống.

Các quy tắc đổi xe, xuất bến ngoại tuyến, giao một phần và COD trong bài là quy tắc nghiệp vụ của tình huống; khi triển khai phải được doanh nghiệp phê duyệt. Các liên kết cổng chính thức được dùng khi cần tìm đúng tên tài liệu, tránh suy đoán đường dẫn tải hoặc phiên bản tài liệu.
