# Ứng phó xe hỏng, tai nạn và tuyến đường bị gián đoạn

> **Trọng tâm bài học:** Phân tích cách khoanh phạm vi hàng bị gián đoạn, lựa chọn phương án phục hồi và duy trì trách nhiệm qua từng lần bàn giao. **Nguyên tắc cốt lõi:** Sự cố của xe hoặc tuyến không tự biến thành mất kiện, giao thất bại hay đã thu COD; mọi chuyển trạng thái phải dựa trên bằng chứng đúng đối tượng. An toàn con người và điều kiện được phép tiếp tục vận hành luôn đứng trước mục tiêu thời gian giao hàng.

## Mục tiêu học tập

- Phân biệt tác động của một sự cố lên chuyến, chặng, kiện, vận đơn, đơn hàng và lần giao.
- Xác lập tập kiện bị ảnh hưởng từ bảng kê thực xuất và các bằng chứng bàn giao đã được chấp nhận.
- Thiết kế điều kiện phê duyệt đổi tuyến, đổi xe hoặc tách hàng mà không tạo khoảng trống trách nhiệm.
- Đặc tả quy tắc xử lý quét trùng, mất kết nối và cập nhật sai thứ tự bằng các kết quả kiểm thử quan sát được.
- Đối soát hàng, bằng chứng giao hàng và bảng kê COD để quyết định hồ sơ đã được kiểm soát hay đủ điều kiện đóng.

Một xe trung chuyển dừng giữa hành trình không đồng nghĩa toàn bộ kiện trên xe đã mất, chuyến đã bị hủy hoặc người nhận đã được giao thất bại. Sự cố làm thay đổi khả năng thực hiện chặng vận chuyển; trạng thái hàng hóa, vị trí, người chịu trách nhiệm và cam kết giao phải được xác định riêng bằng bằng chứng.

Trong phân tích nghiệp vụ logistics, mục tiêu là biến một tình huống bất thường thành quy trình có thể kiểm soát: xác định đúng phạm vi ảnh hưởng, giữ liên tục trách nhiệm trông giữ hàng, lựa chọn phương án tiếp tục vận chuyển, đối soát hàng và tiền, rồi phục hồi luồng vận hành mà không tạo trạng thái giả.

Bài học tập trung vào hàng hóa thông thường trong vận tải liên kho và trung chuyển. Nội dung không thay thế quy trình cứu hộ, chỉ dẫn xử lý tai nạn tại hiện trường hay quyết định của cơ quan có thẩm quyền. Khi có nguy cơ đối với con người, việc bảo đảm an toàn và xử lý theo quy trình khẩn cấp được ưu tiên; hệ thống không được thúc đẩy lái xe tiếp tục chạy, mở hàng hoặc sang tải chỉ để đạt chỉ tiêu thời gian.

## 1. Xác định đối tượng bị ảnh hưởng trước khi đổi trạng thái

### 1.1. Sự cố gắn với chặng, không tự động là kết quả của từng kiện

| Đối tượng | Ý nghĩa trong tình huống gián đoạn | Không được suy diễn |
|---|---|---|
| Đơn hàng | Nhu cầu thương mại của khách, có thể được thực hiện qua nhiều kiện và nhiều luồng vận chuyển | Một kiện chậm không có nghĩa toàn bộ đơn đã hủy |
| Kiện hàng | Đơn vị vật lý có mã nhận diện để quét, kiểm đếm và bàn giao | Không quét thấy chưa đủ kết luận mất hàng |
| Vận đơn | Hồ sơ vận chuyển liên kết người gửi, người nhận, dịch vụ và các kiện thuộc phạm vi vận đơn | Đổi xe không mặc nhiên phải phát hành vận đơn khách hàng mới |
| Lần giao | Một lượt thực hiện giao đến người nhận theo quy tắc của dịch vụ | Chậm xe đường trục không tự tạo một lần giao thất bại |
| Chặng vận chuyển | Đoạn di chuyển giữa hai điểm nghiệp vụ, có điểm đi, điểm đến và phạm vi hàng dự kiến | Hoàn tất một chặng không đồng nghĩa giao thành công cho người nhận |
| Chuyến xe | Lần điều hành phương tiện, lái xe, thời gian và tập hàng thực chở | Trạng thái xe không đại diện cho tình trạng vật lý của mọi kiện |
| Bàn giao | Sự chuyển trách nhiệm đối với tập kiện cụ thể giữa bên giao và bên nhận | Đã lập lệnh chuyển xe chưa phải đã chuyển trách nhiệm |
| Hồ sơ sự cố | Hồ sơ điều phối việc gián đoạn, bằng chứng, quyết định và các việc còn mở | Tạo hồ sơ không được tự ghi nhận thiếu hàng hay hư hỏng |

Ví dụ, vận đơn có hai kiện trên hai chuyến khác nhau phải được đánh giá theo từng kiện. Một chuyến bị chặn đường chỉ ảnh hưởng trực tiếp đến tập kiện thực tế đang thuộc chặng đó. Với dịch vụ không cho giao một phần, vận đơn có thể bị chậm toàn bộ về mặt cam kết giao dù chỉ một kiện bị ảnh hưởng. Đây là quy tắc tổng hợp ở cấp vận đơn, không phải lý do sửa trạng thái kiện còn lại thành “gặp sự cố”.

### 1.2. Duy trì các chiều trạng thái độc lập

Nên tách tối thiểu các thông tin sau thay vì dồn vào một nhãn “sự cố”:

- **Thực hiện vận chuyển:** chưa xuất phát, đang vận chuyển, tạm dừng, đã đến, kết thúc có ngoại lệ hoặc hủy phần chưa thực hiện.
- **Trách nhiệm trông giữ:** bên đang chịu trách nhiệm theo bằng chứng bàn giao hợp lệ gần nhất.
- **Vị trí:** vị trí nghiệp vụ đã xác nhận và vị trí báo cáo gần nhất; tọa độ xe chỉ hỗ trợ, không chứng minh từng kiện còn trên xe.
- **Tình trạng kiện:** bình thường, nghi hư hỏng, đã xác nhận hư hỏng, chờ xác minh thiếu hoặc kết luận mất theo thẩm quyền.
- **Tiến độ dịch vụ:** đúng hẹn, có nguy cơ trễ, dự báo trễ hoặc đã vi phạm mốc cam kết.
- **Xử lý sự cố:** mới ghi nhận, đã xác minh, đang ứng phó, đã kiểm soát, chờ đối soát, đã đóng.

Một kiện có thể đồng thời “đang do đội xe gốc trông giữ”, “tạm dừng vận chuyển”, “chưa phát hiện hư hỏng” và “có nguy cơ trễ”. Mô hình này chính xác hơn việc đổi toàn bộ thành “giao thất bại”.

## 2. Phát hiện, xác minh và khoanh vùng ảnh hưởng

### 2.1. Phân biệt tín hiệu với sự kiện đã xác nhận

Thông tin ban đầu có thể đến từ lái xe, điều hành, thiết bị hành trình, kho đích hoặc cảnh báo tuyến. Một xe mất tín hiệu không đủ để kết luận tai nạn; một bản tin đường bị gián đoạn cũng chưa chứng minh chuyến đang chạy qua đoạn đó.

Quy trình cần có hai bước rõ ràng:

1. **Ghi nhận tín hiệu:** lưu nguồn, thời điểm phát sinh nếu biết, thời điểm tiếp nhận, chuyến hoặc tuyến nghi bị ảnh hưởng và mức độ tin cậy.
2. **Xác minh phạm vi nghiệp vụ:** người được phân công xác nhận loại sự cố, chặng đang thực hiện, tình trạng liên lạc, khả năng tiếp tục, tập hàng và các giới hạn vận hành đã biết.

Không yêu cầu người tại hiện trường nhập đầy đủ dữ liệu khi điều kiện chưa cho phép. Hồ sơ được phép ở trạng thái “chưa đủ thông tin”, nhưng phải có người phụ trách và mốc kiểm tra tiếp theo. Dữ liệu chưa xác minh cần được thể hiện như dữ liệu chưa xác minh, không biến thành thông báo chắc chắn cho khách.

### 2.2. Bộ thông tin tối thiểu của hồ sơ sự cố

| Nhóm | Nội dung cần lưu | Tác dụng kiểm soát |
|---|---|---|
| Nhận diện | Mã sự cố, chuyến, chặng, xe, đơn vị vận tải, người phụ trách | Tránh mở nhiều hồ sơ xử lý cùng một việc |
| Thời gian | Thời điểm phát sinh, tiếp nhận, xác minh, cập nhật gần nhất | Phân biệt chậm báo tin với chậm xử lý |
| Hiện trạng | Loại gián đoạn, mức xác minh, điểm dừng hoặc khu vực được phép ghi nhận | Hỗ trợ điều phối mà không khẳng định quá mức |
| Hàng hóa | Bảng kê lúc xuất phát, tập kiện có thể bị ảnh hưởng, số lượng đã xác nhận | Giữ được phạm vi gốc khi sau đó tách chuyến |
| Bằng chứng | Nhật ký quét mã, biên bản, ảnh tình trạng nếu được phép, thông tin niêm phong | Truy nguyên trạng thái và chênh lệch |
| Quyết định | Phương án, người đề xuất, người duyệt, điều kiện hiệu lực, lý do | Kiểm soát đổi tuyến, đổi xe và chi phí |
| Tiến độ | Mốc dịch vụ bị ảnh hưởng, dự báo đến mới, mức chắc chắn | Điều phối kho và thông tin khách hàng |
| Công việc mở | Việc tiếp theo, người chịu trách nhiệm, hạn xử lý, điều kiện leo thang | Tránh hồ sơ chỉ ghi nhận nhưng không có người tiếp tục |

Khi tình trạng hoặc thời điểm phát sinh chưa biết, lưu “chưa xác định”, không điền một giá trị giả để vượt qua trường bắt buộc. Mọi lần thay đổi phạm vi sự cố phải lưu phiên bản hoặc lịch sử bổ sung.

### 2.3. Khoanh phạm vi bằng bảng kê và chứng cứ hiện có

Tập kiện nghi bị ảnh hưởng ban đầu được xác lập từ bảng kê xuất phát đã chốt, cộng hoặc trừ các bàn giao hợp lệ sau đó. Không lấy nguyên kế hoạch chất tải nếu kế hoạch chưa được xác nhận thực chất.

Có thể chia thành ba nhóm:

- **Đã xác nhận thuộc xe/chặng:** có bằng chứng nạp hàng hoặc bàn giao hợp lệ, chưa có bằng chứng chuyển đi sau đó.
- **Dự kiến thuộc xe nhưng chưa xác nhận:** có trong kế hoạch, thiếu chứng cứ nạp hàng; cần kiểm tra tại điểm xuất phát.
- **Có bằng chứng mâu thuẫn:** ví dụ bảng kê ghi trên xe nhưng sự kiện nhận tại kho khác đã được chấp nhận; cần đối chiếu lịch sử trước khi ra quyết định.

Điều hành phải nhìn thấy độ bao phủ xác minh. “Đã xác minh 80/100 kiện” khác với “100 kiện đều nguyên vẹn”. Không để phần chưa kiểm tra bị hiểu thành đã kiểm tra đạt.

### 2.4. Luồng kiểm soát nghiệp vụ từ tín hiệu đến đóng hồ sơ

```mermaid
flowchart TD
    A["Tiếp nhận tín hiệu gián đoạn"] --> B["Ghi nguồn tin và đầu mối phụ trách"]
    B --> C{"Đã xác nhận đủ điều kiện an toàn và được phép xử lý hàng?"}
    C -->|Chưa| D["Giữ trạng thái chưa kiểm tra và đầu mối khẩn cấp theo quy trình"]
    D --> E["Chờ cập nhật điều kiện và bằng chứng"]
    E --> C
    C -->|Rồi| F["Chốt phạm vi theo bảng kê thực xuất và bàn giao"]
    F --> G["So sánh phương án cùng năng lực kho nhận"]
    G --> H["Phê duyệt phiên bản phương án"]
    H --> I["Thực hiện và xác nhận bàn giao từng kiện"]
    I --> J{"Bằng chứng và số lượng khớp?"}
    J -->|Không| K["Mở ngoại lệ có người xử lý và mốc cập nhật"]
    K --> I
    J -->|Có| L["Xác nhận chặng tiếp và cập nhật dự báo dịch vụ"]
    L --> M["Đối soát công việc mở cùng POD và COD nếu có"]
    M --> N{"Đủ điều kiện đóng theo phạm vi?"}
    N -->|Chưa| K
    N -->|Đủ| O["Đóng có bằng chứng và liên kết hồ sơ tiếp tục"]
```

POD là bằng chứng giao cho người nhận cuối; xác nhận nhận tại kho không phải POD. Sơ đồ biểu diễn các điểm kiểm soát thông tin, không hướng dẫn cứu hộ hay thao tác tại hiện trường. Nhánh chờ không buộc người tại hiện trường kiểm đếm; đầu mối điều hành chịu trách nhiệm theo dõi và cập nhật khi có điều kiện.

## 3. Chọn phương án ứng phó theo điều kiện vận hành

### 3.1. Ma trận quyết định

| Tình huống đã được xác minh | Phương án nghiệp vụ có thể xem xét | Điều kiện phải rõ trước khi thực hiện |
|---|---|---|
| Xe hỏng, hàng được bảo quản an toàn, thời gian khôi phục phù hợp | Chờ khôi phục và tiếp tục chặng | Người xác nhận khả năng tiếp tục, mốc đánh giá lại, tác động đến kho đích |
| Xe không thể tiếp tục trong thời gian chấp nhận được | Điều xe thay thế và chuyển giao hàng có kiểm soát | Phương tiện phù hợp, điểm bàn giao được phép, nhân sự và bảng kê chuyển giao |
| Tai nạn làm hàng chưa thể tiếp cận hoặc chưa được phép di chuyển | Ghi nhận phạm vi chưa kiểm tra, giữ đầu mối theo dõi và chuẩn bị phương án nhận lại hàng khi đủ điều kiện | Chỉ kiểm đếm hoặc di chuyển khi được phép theo quy trình và yêu cầu của cơ quan có thẩm quyền; không tự coi toàn bộ hàng là mất |
| Tuyến bị gián đoạn nhưng có tuyến thay thế phù hợp | Đổi tuyến cho chặng chưa hoàn tất | Tuyến được phê duyệt, khả năng tiếp nhận của điểm đến, thời gian và chi phí mới |
| Không thể đi tiếp hoặc đổi tuyến phù hợp | Đưa hàng về điểm lưu giữ được phê duyệt, tái lập kế hoạch | Điểm nhận, người giữ hàng, khả năng kho và điều kiện bảo quản |
| Chỉ một phần hàng có thể tiếp tục | Tách phạm vi vận chuyển, ưu tiên theo chính sách dịch vụ | Danh sách kiện chính xác, quy tắc hàng phải đi cùng, cách tổng hợp vận đơn |
| Có dấu hiệu hư hỏng hoặc thiếu | Tách luồng xác minh, cách ly nghiệp vụ phần liên quan | Người đánh giá, bằng chứng, vị trí lưu giữ, giới hạn thao tác theo quy trình |

Bảng này là khung phân tích, không phải chỉ dẫn tự động điều xe hay xử lý hiện trường. Việc tiếp tục chạy hoặc tổ chức sang tải chỉ được ghi nhận là khả thi sau khi đáp ứng các điều kiện an toàn và thẩm quyền của doanh nghiệp.

Với tai nạn, cần tách thời điểm được phép tiếp cận hàng, thời điểm kiểm đếm và thời điểm nhận lại trách nhiệm vận hành. Hồ sơ có thể tham chiếu biên bản, đơn vị đang lưu giữ và bằng chứng tình trạng theo quyền truy cập phù hợp. Trạng thái “chưa thể kiểm tra” khác với “đã xác nhận hư hỏng”. Việc đối chiếu phạm vi hàng sau khi tiếp cận được phải nối về bảng kê trước sự cố, không lập một danh sách mới rồi bỏ phần chưa tìm thấy. Hồ sơ bồi thường hoặc bảo hiểm, nếu có, là luồng liên kết riêng; chưa có kết luận thì không ghi thành khoản đã được bồi hoàn.

### 3.2. So sánh phương án không chỉ bằng giờ đến dự kiến

Một tuyến thay thế ngắn hơn chưa chắc tốt hơn nếu kho trung gian không có ca nhận hàng hoặc phương tiện không phù hợp. BA cần làm rõ các đầu vào để điều hành so sánh:

- Tổng thời gian đến điểm nhận tiếp theo, gồm chờ phương tiện, xử lý bàn giao và thời gian kho tiếp nhận.
- Khả năng kịp chuyến nối, ca phân loại và năng lực xử lý tại kho đích.
- Ràng buộc khối lượng, thể tích, loại phương tiện và điều kiện bảo quản của hàng thực chở.
- Số lần bàn giao tăng thêm và nguy cơ chênh lệch kiểm đếm.
- Chi phí tăng thêm, hạn mức duyệt và bên tạm chịu chi phí; chưa tự kết luận trách nhiệm bồi hoàn.
- Dịch vụ ưu tiên, quy tắc các kiện phải đi cùng và chính sách giao một phần.
- Mức chắc chắn của dự báo và thời điểm phải đánh giá lại.

Không dùng thời gian khôi phục chưa xác nhận như một cam kết chắc chắn. Nếu dữ liệu còn thiếu, có thể công bố khoảng dự kiến hoặc “chờ xác nhận”, kèm mốc cập nhật theo chính sách dịch vụ.

### 3.3. Phê duyệt và thay đổi kế hoạch

Cần xác định ai được đề xuất, ai được duyệt và trường hợp nào được xử lý theo quyền khẩn cấp đã ban hành. Phân quyền tối thiểu nên phân biệt:

- Điều hành lập phương án và thay đổi kế hoạch vận chuyển trong hạn mức được giao.
- Người phụ trách vận tải phê duyệt phương án vượt hạn mức hoặc có thay đổi quan trọng về điểm đến, đơn vị vận tải hay chi phí.
- Người giao và người nhận xác nhận phạm vi hàng thực bàn giao, không chỉ ký vào kế hoạch.
- Bộ phận xử lý khiếu nại hoặc đối soát kết luận tổn thất và nghĩa vụ liên quan theo thẩm quyền.

Một lần duyệt phải gắn với phiên bản phương án. Nếu số kiện, điểm bàn giao hoặc đơn vị tiếp nhận thay đổi ngoài phạm vi đã duyệt, hệ thống yêu cầu duyệt lại theo chính sách, không tận dụng chữ ký cũ cho phương án mới.

## 4. Bàn giao khi đổi xe, đổi chặng hoặc tách một phần hàng

### 4.1. Giữ nguyên danh tính kiện và liên kết lịch sử

Đổi xe thường tạo nhiệm vụ vận chuyển hoặc chặng thay thế, không tạo thêm một kiện vật lý. Mã kiện và liên kết vận đơn gốc được giữ nguyên. Nếu phải thay nhãn do nhãn hỏng, phải có quan hệ mã cũ–mã mới và kiểm soát chống đếm hai lần; không xóa lịch sử cũ.

Hồ sơ cần nối được:

`Sự cố → chặng gốc → phương án được duyệt → bàn giao → chặng thay thế → kết quả nhận tại điểm đến`.

Chặng gốc phải ghi phần đã thực hiện và phần chuyển tiếp. Không đánh dấu “đã đến kho đích” cho chặng gốc chỉ vì xe thay thế đã nhận hàng ở một điểm khác. Trường hợp tách chuyến, từng kiện phải chỉ ra chặng nào đang chịu trách nhiệm vận chuyển nó.

### 4.2. Bảng kê chuyển giao theo từng kiện

Bảng kê cần phân biệt kế hoạch và thực tế:

| Trường | Yêu cầu nghiệp vụ |
|---|---|
| Mã bàn giao và mã sự cố | Một giao dịch có thể truy nguyên, không nhập lại như một chuyến độc lập không liên quan |
| Nguồn và đích trách nhiệm | Bên giao, bên nhận, chuyến/chặng liên quan và điểm bàn giao |
| Danh sách dự kiến | Tập kiện được phép chuyển theo phương án đang có hiệu lực |
| Danh sách thực giao, thực nhận | Theo từng mã kiện; không chỉ nhập tổng số bao hoặc tổng số kiện |
| Tình trạng ngoại lệ | Kiện thiếu, dư, nhãn không đọc được, bao bì có dấu hiệu bất thường |
| Bằng chứng | Quét mã, xác nhận của các bên, thông tin niêm phong và biên bản liên quan |
| Thời gian | Thời điểm thao tác thực tế và thời điểm dữ liệu được hệ thống tiếp nhận |
| Kết quả | Hoàn tất toàn phần, hoàn tất một phần có ngoại lệ hoặc chờ xác minh |

Nếu quét theo bao hoặc đơn vị gom hàng, cần có quan hệ bao–kiện đã chốt. Khi mở bao, chia lại hoặc thay đổi niêm phong, phải ghi thay đổi thành phần và phạm vi kiểm đếm. Quét một mã bao không chứng minh từng kiện còn nguyên vẹn nếu quan hệ thành phần hoặc tình trạng niêm phong đang có tranh chấp.

### 4.3. Điều kiện chuyển trách nhiệm

Lệnh “điều xe thay thế” chỉ tạo kế hoạch. Sự kiện chuyển trách nhiệm cần có bên giao, bên nhận, địa điểm, thời điểm và phạm vi kiện được chấp nhận theo quy trình.

Nếu một bên xác nhận giao sáu kiện nhưng bên nhận chỉ xác nhận bốn:

- Bốn kiện khớp có thể được chuyển trách nhiệm khi đáp ứng đủ điều kiện bàn giao.
- Hai kiện còn lại ở trạng thái chênh lệch/chờ xác minh theo hồ sơ, không tự ghi nhận bên nhận đã nhận.
- Phần chưa chuyển vẫn thể hiện trách nhiệm theo bằng chứng hợp lệ gần nhất, đồng thời mở ngoại lệ cho tuyên bố không khớp. Đây là ghi nhận trách nhiệm vận hành tạm thời, không phải kết luận pháp lý về lỗi.
- Nếu quy trình yêu cầu bàn giao toàn bộ một đơn vị niêm phong, không tự cho hoàn tất một phần; cần luồng xử lý ngoại lệ được phê duyệt.

Đối soát số lượng phải theo mã kiện và phạm vi bàn giao. Một kiện quét hai lần không bù cho một kiện bị thiếu.

Với phạm vi gốc đã được xác nhận, sau khi xử lý các mã dư hoặc chưa thuộc phạm vi, cần giải trình được:

> Số kiện phạm vi gốc = số kiện đã chuyển tiếp + số kiện còn do bên gốc giữ + số kiện đã chuyển sang lưu giữ/cách ly + số kiện chưa xác định.

Các nhóm phải loại trừ nhau tại cùng thời điểm chốt. “Chưa xác định” không được bị ẩn đi để làm tổng số đẹp hơn.

## 5. Nhật ký sự kiện khi mất kết nối, quét trùng và cập nhật sai thứ tự

### 5.1. Nhật ký tối thiểu cho một sự kiện hàng hóa

Một sự kiện nên giữ các thuộc tính phục vụ đối soát:

- Mã sự kiện ổn định, loại sự kiện, mã kiện hoặc đơn vị gom hàng.
- Mã sự cố, chặng, chuyến, bàn giao và phiên bản bảng kê liên quan khi có.
- Người thao tác, vai trò, thiết bị hoặc nguồn dữ liệu.
- Thời điểm phát sinh tại nghiệp vụ và thời điểm máy chủ tiếp nhận; chỉ báo đồng bộ muộn.
- Bên giao, bên nhận, địa điểm nghiệp vụ, tình trạng quan sát được và bằng chứng tham chiếu.
- Kết quả kiểm tra: đã chấp nhận, chờ bổ sung, trùng hoặc bị từ chối, cùng lý do.

Lịch sử được bổ sung chứ không bị ghi đè âm thầm. Sửa một xác nhận sai phải để lại sự kiện điều chỉnh hoặc hủy hiệu lực có liên kết tới sự kiện gốc, người duyệt và lý do.

### 5.2. Quy tắc xử lý các tình huống thường gặp

| Tình huống | Cách xử lý nghiệp vụ cần đặc tả | Sai lầm cần tránh |
|---|---|---|
| Gửi lại cùng mã sự kiện sau khi mất mạng | Trả lại kết quả đã xử lý, không tạo thêm số kiện hay thêm bàn giao | Đếm mỗi lần gửi như một lần nhận |
| Hai lần quét cùng kiện, cùng bước, khác mã sự kiện | Kiểm tra ngữ cảnh; đánh dấu nghi trùng hoặc yêu cầu xác nhận ngoại lệ | Cho rằng khác mã sự kiện thì luôn là hai giao dịch hợp lệ |
| Sự kiện cũ đến sau sự kiện mới | Đối chiếu chuỗi chặng, thời gian nghiệp vụ và bằng chứng; không lấy thứ tự nhận làm thứ tự vận hành | Cho sự kiện nhận muộn kéo kiện lùi về xe cũ |
| Nhận hàng chưa thấy sự kiện bàn giao nguồn | Đặt chờ đối chiếu tiền đề hoặc dùng cơ chế xác nhận ngoại lệ được phép | Bịa sự kiện bàn giao còn thiếu |
| Quét nhận tại nơi không phù hợp với bảng kê | Mở ngoại lệ sai tuyến/sai phạm vi, xác minh trước khi cập nhật trách nhiệm | Tự chuyển kiện sang đúng kế hoạch rồi bỏ dấu vết sai lệch |
| Đồng hồ thiết bị sai hoặc bằng chứng thời gian mâu thuẫn | Giữ cả các mốc gốc, ghi mức không chắc chắn và chuyển người có quyền xử lý | Tin tuyệt đối vào giờ trên thiết bị để sắp chuỗi |
| Hủy phương án trong lúc thiết bị đang ngoại tuyến | Khi đồng bộ, kiểm tra phiên bản và hiệu lực; giữ lại thao tác đã xảy ra để đối soát | Xóa thao tác thực tế vì không còn nằm trong kế hoạch mới |

Chấp nhận thao tác ngoại tuyến cần gắn với phạm vi đã được cấp quyền, cách lưu bằng chứng và hạn đồng bộ theo chính sách. “Đã lưu trên thiết bị” không được hiển thị như “máy chủ đã xác nhận”. Hai trạng thái này phải phân biệt để điều hành biết điều gì đã chắc chắn.

### 5.3. Không tự suy ra trạng thái cuối từ một sự kiện trung gian

Một xác nhận nhận tại kho đích là bằng chứng hoàn thành bàn giao vào kho, không phải bằng chứng giao cho người nhận cuối. Tương tự, thông tin xe đã di chuyển trở lại không đủ kết luận toàn bộ hàng đã khôi phục đúng tuyến.

Khi một kiện đã có giao dịch downstream hợp lệ nhưng sự kiện nguồn đến muộn, hệ thống kiểm tra và bổ sung lịch sử nếu khớp, thay vì hạ trạng thái hiện tại. Nếu mâu thuẫn không thể tự giải, giữ trạng thái đã xác minh gần nhất và mở ngoại lệ theo phạm vi bị ảnh hưởng; không lan lệnh khóa sang mọi kiện không liên quan.

## 6. Cam kết giao hàng, bằng chứng giao hàng và tiền COD

### 6.1. Tính lại ảnh hưởng đến dịch vụ

Đối với mỗi vận đơn bị ảnh hưởng, cần xác định mốc tiếp theo có nguy cơ lỡ: thời gian nhận tại kho đích, ca phân loại, chuyến nối hoặc cam kết giao cuối. Chỉ đổi ETA mà bỏ qua ca tiếp nhận có thể tạo dự báo không thực hiện được.

Thông báo nghiệp vụ cần thống nhất giữa điều hành, kho, chăm sóc khách hàng và kênh tra cứu: việc gì đã xác nhận, phạm vi ảnh hưởng, dự kiến mới và mốc cập nhật. Việc gửi thông tin tuân theo chính sách truyền thông của dịch vụ; không công khai thông tin cá nhân, chi tiết nhạy cảm của hiện trường hay quy trách nhiệm khi chưa có kết luận.

Giữ lại cam kết gốc để đo vi phạm dịch vụ. Thay dự kiến đến mới không được xóa lịch sử trễ. Với hàng không cho giao một phần, phải xác định liệu kiện không bị giữ có tiếp tục tới kho đích để chờ ghép hay dừng theo phương án khác; không để hệ thống tự phát sinh lần giao không thể hoàn thành.

### 6.2. Không biến gián đoạn đường trục thành lần giao thất bại

Lần giao chỉ được tạo và kết luận theo quy trình giao nhận cuối. Xe đường trục không đến kịp không chứng minh người nhận vắng mặt hoặc từ chối nhận. Không chọn những lý do này để đóng công việc vận tải.

Nếu sau đó thực hiện giao một phần, cần kiểm tra:

- Dịch vụ và thỏa thuận của vận đơn có cho phép không.
- Những kiện nào thực giao, những kiện nào còn chờ và bằng chứng giao hàng ghi rõ phạm vi nào.
- Bằng chứng người nhận xác nhận nhận hàng có khớp mã kiện và lần giao hay không.
- Trạng thái vận đơn được tổng hợp như thế nào khi chưa giao đủ; không ghi “giao thành công toàn bộ” từ một bằng chứng chỉ bao phủ một phần.

### 6.3. COD là luồng đối soát riêng

Tiền COD được xác nhận từ nghiệp vụ thu tiền có thẩm quyền, không từ sự kiện xe đến kho, sang tải hoặc kiện đổi tuyến. Cần tách:

1. Số tiền phải thu theo vận đơn và chính sách giao một phần.
2. Số tiền đã thu thực tế gắn với lần giao và chứng từ thu.
3. Số tiền đã bàn giao hoặc nộp theo bảng kê tiền, độc lập với bảng kê hàng.
4. Chênh lệch chưa giải quyết và người phụ trách.

Không tự chia COD đều theo số kiện. Nếu một vận đơn có hai kiện, COD 900.000 đồng, việc giao một kiện không mặc nhiên cho phép thu 450.000 đồng. Chỉ dùng mức thu một phần khi đã có quy tắc hoặc phân bổ được phê duyệt; nếu chưa có thì dừng quyết định thu một phần và chuyển xác minh theo quy trình.

Nếu chuyến gặp sự cố còn vận chuyển túi tiền đã thu từ nghiệp vụ trước, túi tiền phải có hồ sơ, niêm phong và bảng kê riêng theo quy định nội bộ. Bàn giao hàng không tự xác nhận bàn giao tiền. Chênh lệch giữa số tiền kỳ vọng và số tiền nhận thực tế được mở thành ngoại lệ đối soát, không bù bằng cách sửa COD của các kiện đang đi trên xe.

## 7. Sản phẩm mẫu: xe thay thế chỉ nhận một phần hàng

### 7.1. Dữ kiện và giả định của ví dụ

Đây là dữ liệu giả định để phân tích, không phải một tình huống thực tế cần điều phối. Chuyến `C-071`, chặng `A-B`, đã rời kho A với sáu kiện được xác nhận trên bảng kê. Chưa kiện nào được giao cho người nhận và chưa phát sinh thu COD.

| Đơn hàng | Vận đơn | Kiện | COD phải thu của cả vận đơn | Quy tắc trong ví dụ |
|---|---|---|---:|---|
| O-301 | V-501 | K01, K02 | 900.000 đồng | Cho giao một phần; phân bổ đã duyệt: K01 400.000, K02 500.000 đồng |
| O-302 | V-502 | K03, K04 | 0 đồng | Có thể xử lý từng kiện độc lập |
| O-303 | V-503 | K05, K06 | 600.000 đồng | Chỉ giao khi đủ hai kiện, không thu một phần |

Xe hỏng trong chặng. Sau bước xác minh an toàn theo quy trình của đơn vị, điều hành phê duyệt chuyển K01–K04 sang chuyến thay thế `C-072` tại điểm trung chuyển Q được phép sử dụng. K05 có dấu hiệu hư hỏng bao bì nên chuyển sang luồng cách ly tại Q; K06 được điểm Q nhận lưu giữ chờ phương án tiếp. Cả hai bàn giao vào Q đều phải có chứng cứ riêng, không dựa vào việc C-072 đã nhận bốn kiện.

Chặng thay thế mang mã `Q-B`; chặng gốc giữ lịch sử từ A đến điểm chuyển tiếp Q và kết quả phân bổ từng kiện. Vận đơn gốc không bị nhân đôi.

### 7.2. Dòng sự kiện và cách diễn giải

Các mốc dưới đây cùng một ngày, dùng để minh họa phân biệt thời gian nghiệp vụ và thời gian tiếp nhận dữ liệu.

| Sự kiện | Thời điểm nghiệp vụ | Máy chủ nhận | Xử lý mong đợi |
|---|---:|---:|---|
| Xác nhận C-072 nhận K01–K04 tại Q | 10:00 | 10:02 | Chấp nhận đúng bốn mã thuộc phương án; chuyển trách nhiệm theo xác nhận bàn giao |
| Gửi lại sự kiện nhận K02 với cùng mã sự kiện | 10:00 | 10:03 | Nhận diện gửi lại; không tăng số kiện nhận lên năm |
| Q nhận cách ly K05, nhận lưu giữ K06 | 10:05 | 10:06 | Hai kiện thuộc trách nhiệm của điểm Q; tình trạng của K05 và K06 khác nhau |
| Kho B nhận K01–K03 từ C-072 | 10:35 | 10:36 | Ba kiện vào luồng kho B sau xác nhận hợp lệ |
| Kho B quét nhận K04 trên thiết bị ngoại tuyến | 10:35 | 11:00 | Khi đồng bộ, kiểm tra quan hệ chặng và bàn giao, chấp nhận nếu bằng chứng khớp |
| Sự kiện nạp K04 cho chặng tiếp theo từ B | 10:50 | 10:51 | Tạm chờ tiền đề nhận kho B trong dữ liệu trung tâm; chưa xác nhận hoàn tất xuất tiếp chỉ từ bản tin này |
| Một sự kiện báo nhận K06 tại B | 10:40 | 10:41 | Mâu thuẫn với bàn giao tại Q và phạm vi C-072; mở ngoại lệ xác minh, không tự chuyển trách nhiệm |

Khi sự kiện nhận K04 đến lúc 11:00, hệ thống không coi K04 vừa quay về B lúc 11:00. Sau khi chuỗi bằng chứng được đối chiếu hợp lệ, sự kiện nhận được đặt đúng quan hệ nghiệp vụ với sự kiện nạp tiếp theo. Nếu còn thiếu xác nhận xuất chặng tiếp theo thì kiện chỉ ở trạng thái đã nạp/chờ xuất, không tự coi đang chạy.

Sự kiện K06 tại B có thể do quét nhầm mã hoặc một diễn biến khác chưa được ghi nhận. Không kết luận nguyên nhân khi chưa xác minh, cũng không tự xóa bản tin. K06 chỉ được chuyển trách nhiệm khi có bằng chứng điều chỉnh hoặc bàn giao hợp lệ được chấp nhận theo quy trình.

### 7.3. Đối soát tại điểm chốt

Giả sử việc xác minh xác nhận K06 vẫn ở Q và sự kiện nhận tại B là sai; sự kiện sai được hủy hiệu lực có lưu vết. Sự kiện nhận K04 tại B được chấp nhận. Tại thời điểm chốt phạm vi sự cố:

- Bốn kiện K01–K04 đã được kho B nhận hợp lệ và có thể đi tiếp theo kế hoạch mới.
- Một kiện K05 nằm trong khu cách ly Q, mới ở mức nghi hư hỏng, chưa có kết luận mất hoặc bồi thường.
- Một kiện K06 do Q lưu giữ; V-503 vẫn chờ đủ hai kiện theo quy tắc dịch vụ.
- Kiểm đếm: `6 = 4 chuyển tiếp + 1 cách ly + 1 lưu giữ + 0 chưa xác định`.
- COD đã thu của cả ba vận đơn vẫn bằng 0 đồng. Không dùng việc bốn kiện đã tới B để tăng “đã thu COD”.
- V-501 chưa giao cho người nhận; nếu sau này chỉ giao K01 hợp lệ thì số phải thu của lần giao đó là 400.000 đồng theo phân bổ đã duyệt, không phải toàn bộ 900.000 đồng.
- Chuyến xe gốc không được ghi nhận đã vận chuyển đủ sáu kiện đến B. Mỗi kiện đã có nơi trông giữ xác định, nhưng xử lý K05 và vận chuyển tiếp K06 vẫn là công việc mở.

Hồ sơ có thể đạt mốc “đã kiểm soát trách nhiệm hàng hóa”, chưa đủ điều kiện đóng toàn bộ. Người phụ trách K05, K06 và mốc cập nhật phải còn hiển thị, kể cả khi xe gốc đã kết thúc nhiệm vụ điều hành.

### 7.4. Đầu ra đặc tả và lý do thiết kế

Bộ đầu ra dưới đây nối dữ kiện, quyết định, kết quả và việc còn mở; đây là mẫu hồ sơ nghiệp vụ có thể dùng làm cơ sở nghiệm thu:

| Thành phần | Giá trị chốt trong ví dụ | Bằng chứng hoặc điều kiện đi kèm |
|---|---|---|
| Phạm vi sự cố | C-071, chặng A-B, sáu kiện K01–K06 | Bảng kê thực xuất sáu mã; không dùng kế hoạch chưa xác nhận |
| Phương án có hiệu lực | C-072 nhận K01–K04 tại Q; Q nhận riêng K05, K06 | Phiên bản duyệt phải chứa đúng điểm Q và từng tập kiện |
| Kết quả bàn giao | K01–K04 đã nhận tại B; K05 cách ly tại Q; K06 lưu giữ tại Q | Nhật ký hợp lệ của các bên; K02 gửi lại không tăng số lượng |
| Ngoại lệ dữ liệu | K04 đồng bộ muộn đã đối chiếu; nhận K06 tại B bị hủy hiệu lực | Còn mã sự kiện gốc, lý do và người có quyền chấp nhận điều chỉnh |
| Trạng thái dịch vụ | V-501, V-502 tiếp tục kế hoạch; V-503 chờ đủ hai kiện | Không có lần giao cuối hoặc POD chỉ từ xác nhận nhận kho |
| Đối soát tiền tại mốc chốt | Chưa phát sinh thu COD, tổng đã thu 0 đồng | Sự kiện nhận kho không sinh chứng từ thu tiền |
| Việc còn mở | Phụ trách xử lý chất lượng tại Q nhận việc K05; điều hành chặng nhận việc K06 | Mỗi việc có hạn cập nhật theo chính sách; chưa cho đóng toàn bộ |

Các tiêu chí Given–When–Then gắn với bộ đầu ra:

1. **Cho trước** C-072 đã nhận K02 hợp lệ, **khi** bản tin cùng mã sự kiện được gửi lại, **thì** trả kết quả cũ, tổng kiện duy nhất của bàn giao vẫn là bốn và không tạo lần chuyển trách nhiệm thứ hai.
2. **Cho trước** sự kiện nạp K04 tại B đang chờ tiền đề, **khi** bản tin nhận K04 đồng bộ với thời gian nghiệp vụ 10:35 và được xác minh hợp lệ, **thì** nối lại chuỗi nhận–nạp theo bằng chứng, giữ thời gian máy chủ nhận 11:00 và không tự tạo xác nhận xe đã xuất phát.
3. **Cho trước** K06 có bàn giao hợp lệ vào Q và không nằm trong phạm vi C-072, **khi** nhận bản tin K06 tại B, **thì** tạo ngoại lệ, không đổi trách nhiệm ngay; sau xác minh bản tin sai thì hủy hiệu lực có lưu vết, không xóa bản gốc.
4. **Cho trước** V-501 cho giao một phần và đã duyệt mức thu K01 là 400.000 đồng, **khi** lần giao chỉ có POD hợp lệ cho K01 và chứng từ thu tương ứng, **thì** ghi giao một phần, đã thu 400.000 đồng; K02 vẫn chưa giao và không thu thay 500.000 đồng còn lại.

Ba lựa chọn thiết kế quan trọng:

- **Giữ nguyên mã kiện và vận đơn:** đổi xe chỉ đổi nhiệm vụ/chặng liên quan. Nhờ vậy, quét lại K02 không tạo hàng mới và khách không thấy hai vận đơn cho một nhu cầu vận chuyển.
- **Tách trạng thái trông giữ khỏi tình trạng hàng:** K05 đã có nơi nhận trách nhiệm nhưng vẫn chờ đánh giá; nếu gộp hai chiều thì dễ coi đã tìm được nơi giữ là hàng đã đạt chất lượng.
- **Tách bằng chứng vận tải, POD và thu tiền:** nhận tại B chỉ hoàn thành một mắt xích. Thiết kế này ngăn việc đến kho tự tạo giao thành công hoặc thu COD, đồng thời giữ được đối soát cho giao một phần.

### 7.5. Nhánh hoàn tất đầu-cuối sau mốc kiểm soát

Để minh họa đủ vòng đời, bổ sung giả định cho giai đoạn sau: người có thẩm quyền xác nhận K05 đủ điều kiện tiếp tục theo quy trình chất lượng; Q bàn giao K05 và K06 trên chặng thay thế đã được duyệt, B nhận đủ hai mã bằng chứng hợp lệ. Không suy kết luận này chỉ từ việc bao bì được quan sát lại. Bản ghi đánh giá và bàn giao mới phải nối với công việc mở cũ.

Các lần giao cuối sau đó có kết quả giả định như sau; tất cả số tiền là của ví dụ, không phải định mức thu chung:

| Phạm vi lần giao | POD hợp lệ bao phủ | COD đã thu thực tế | Tiền đã nộp theo bảng kê tương ứng | Kết quả tổng hợp |
|---|---|---:|---:|---|
| V-501, lần 1 | K01 | 400.000 đồng | 400.000 đồng | Giao một phần, K02 còn mở |
| V-501, lần 2 | K02 | 500.000 đồng | 500.000 đồng | Đủ hai kiện, tổng thu/nộp 900.000 đồng |
| V-502, một lần giao đủ | K03, K04 | 0 đồng | Không phát sinh | Đủ hai kiện, không có nghĩa vụ COD |
| V-503, một lần giao đủ | K05, K06 | 600.000 đồng | 600.000 đồng | Đủ hai kiện; không vi phạm quy tắc cấm giao một phần |

Tổng COD đã thu và đã nộp đều là `400.000 + 500.000 + 600.000 = 1.500.000 đồng`. Từng khoản nộp phải liên kết chứng từ thu và bảng kê tiền; tổng bằng nhau nhưng sai liên kết vẫn chưa đạt đối soát. Các mốc cam kết gốc vẫn giữ nguyên để đánh giá trễ, không sửa theo ngày giao thực tế.

Khi người phụ trách xác nhận xong công việc K05, K06, các sự kiện muộn và điều chỉnh đã được giải quyết, cùng chi phí phát sinh trong ví dụ đã được duyệt và đối soát xong, hồ sơ mới đủ điều kiện đóng toàn bộ theo chính sách giả định này. Nếu còn khoản chênh lệch hoặc khiếu nại, chỉ được đóng phần vận hành khi có quy tắc cho phép và hồ sơ tiếp tục đã có người nhận việc; không dùng bảng tổng COD bằng nhau để bỏ qua công việc đó.

## 8. Quy tắc nghiệp vụ và tiêu chí nghiệm thu trọng yếu

Những quy tắc dưới đây là mẫu đặc tả để chuyển thành yêu cầu của hệ thống. Các hạn mức, thời hạn và vai trò phê duyệt phải lấy từ chính sách được doanh nghiệp chấp thuận, không tự gán một con số chung cho mọi mạng lưới.

| Mã | Quy tắc | Tiêu chí nghiệm thu có thể quan sát |
|---|---|---|
| SC-01 | Tạo sự cố không đồng thời kết luận kết quả giao hàng | Khi ghi nhận xe hỏng, các kiện liên quan được gắn phạm vi ảnh hưởng; không phát sinh lần giao thất bại, bằng chứng giao hay tiền đã thu |
| SC-02 | Phạm vi tác động dựa trên hàng thực xác nhận | Kiện chỉ có trong kế hoạch nhưng chưa nạp được hiển thị riêng, không bị cộng vào số hàng thực trên xe |
| SC-03 | Duyệt phương án khác với thực hiện bàn giao | Sau khi duyệt đổi xe nhưng chưa nhận hàng, trách nhiệm của kiện chưa đổi sang xe thay thế |
| SC-04 | Bàn giao một phần phải nhận diện từng kiện | Dự kiến sáu, thực nhận bốn thì hệ thống liệt kê bốn mã đã nhận và hai mã chưa nhận; không chỉ lưu “thiếu hai” |
| SC-05 | Gửi lại không gây tác động lặp | Gửi cùng sự kiện nhiều lần chỉ tạo một tác động hợp lệ đến trách nhiệm, số lượng và kết quả đối soát |
| SC-06 | Quét trùng khác mã sự kiện phải được phát hiện theo ngữ cảnh | Quét nhận lại cùng kiện trong cùng bàn giao không tăng tổng số kiện duy nhất; có kết quả kiểm tra hoặc ngoại lệ rõ ràng |
| SC-07 | Sự kiện muộn không tự làm lùi trạng thái | Một bản tin của chặng cũ đến sau khi kiện đã được nhận ở chặng mới không chuyển kiện về xe cũ chỉ vì máy chủ nhận muộn |
| SC-08 | Dữ liệu ngoại tuyến phải phân biệt mức xác nhận | Thiết bị báo đã lưu nhưng trung tâm chưa nhận thì màn hình điều hành không hiển thị như giao dịch đã xác nhận tập trung |
| SC-09 | Bằng chứng mâu thuẫn không bị tự hợp thức hóa | Quét K06 tại B trái với bàn giao tại Q tạo ngoại lệ có người xử lý, không tự sinh chặng Q-B cho K06 |
| SC-10 | Đổi dự báo không đổi cam kết gốc | Sau khi cập nhật ETA, vẫn truy xuất được mốc cam kết ban đầu và tác động trễ tương ứng |
| SC-11 | Thu COD và giao kiện là các chứng cứ khác nhau | Đến kho B không tăng tiền đã thu; thu một phần chỉ dùng phân bổ được duyệt và bằng chứng giao/thu khớp phạm vi |
| SC-12 | Điều chỉnh luôn để lại lịch sử | Khi hủy hiệu lực sự kiện sai, còn thấy mã gốc, lý do, người xử lý, thời điểm và các trạng thái đã tính lại |
| SC-13 | Hoàn tất chuyến không làm mất công việc sự cố | Kết thúc nhiệm vụ của xe gốc không tự đóng ngoại lệ thiếu/hỏng hay khoản chênh lệch COD còn mở |

Đối với yêu cầu tích hợp, cần nghiệm thu cả hai mặt: dữ liệu được chấp nhận đúng một lần và dữ liệu chưa được chấp nhận vẫn có thể tìm thấy để điều tra. Chỉ kiểm tra màn hình trạng thái cuối sẽ bỏ sót bản tin bị rơi, quét trùng hoặc thao tác bị từ chối không có người biết.

## 9. Đóng sự cố và đo hiệu quả phục hồi

### 9.1. Điều kiện đóng phải bao phủ cả hàng hóa lẫn công việc còn lại

Không dùng “xe đã sửa xong” làm điều kiện đóng duy nhất. Một hồ sơ chỉ được đóng theo tiêu chí đã thống nhất, tối thiểu phải kiểm tra:

- Tập kiện bị ảnh hưởng đã được đối soát; mọi chênh lệch có kết luận hoặc hồ sơ xử lý tiếp được liên kết đúng phạm vi.
- Trách nhiệm hiện tại và vị trí nghiệp vụ của từng kiện đã xác định đủ theo mức chứng cứ yêu cầu.
- Chặng thay thế, hàng cách ly, hàng lưu giữ và hàng chuyển hoàn có kế hoạch hoặc kết quả rõ ràng.
- Các bản tin ngoại tuyến, mâu thuẫn trạng thái và điều chỉnh cần thiết đã được xử lý; không còn thao tác chưa đồng bộ bị bỏ quên trong phạm vi đóng.
- Chi phí phát sinh, tranh chấp, khiếu nại và đối soát COD nếu có đã kết thúc hoặc được chuyển sang hồ sơ riêng với người nhận việc xác nhận.
- Các bên vận hành liên quan có thông tin kết quả và các cam kết dịch vụ còn ảnh hưởng.

Có thể tách “đã kiểm soát vận hành” khỏi “đã đóng tài chính/khiếu nại”. Nếu cho phép đóng vận hành trước, hệ thống phải giữ liên kết và người chịu trách nhiệm cho hồ sơ tiếp tục, không thể hiện với người dùng rằng mọi hậu quả đã giải quyết.

### 9.2. Chỉ số phải có mốc và mẫu số rõ ràng

| Chỉ số | Cách hiểu cần thống nhất | Giá trị sử dụng |
|---|---|---|
| Độ trễ ghi nhận | Thời điểm tiếp nhận trừ thời điểm phát sinh đã xác minh; tách trường hợp chưa biết giờ phát sinh | Nhận biết điểm mù thông tin |
| Thời gian chốt phương án | Thời điểm phương án có hiệu lực trừ thời điểm đủ điều kiện ra quyết định; theo dõi thêm tổng thời gian từ lúc tiếp nhận | Phân biệt thiếu thông tin với chậm duyệt |
| Thời gian khôi phục luồng hàng | Từ mốc sự cố đã chọn đến khi từng kiện tiếp tục luồng hợp lệ | Không để một xe chạy lại che khuất hai kiện vẫn bị giữ |
| Tỷ lệ kiện đã xác định trách nhiệm | Số kiện có trách nhiệm hợp lệ tại thời điểm đo chia tổng kiện thuộc phạm vi đã chốt | Theo dõi khoảng trống bàn giao |
| Tỷ lệ trễ trong phạm vi sự cố | Số kiện hoặc vận đơn vi phạm mốc cam kết chia tổng đối tượng bị ảnh hưởng cùng loại | Đánh giá tác động dịch vụ, tránh trộn mẫu số kiện với vận đơn |
| Ngoại lệ sau chuyển giao | Số bàn giao có chênh lệch hoặc bằng chứng mâu thuẫn trên tổng bàn giao ứng phó | Đánh giá chất lượng phục hồi, không chỉ tốc độ |
| Chênh lệch COD còn mở | Số tiền và số hồ sơ chênh lệch theo bảng kê tiền liên quan | Không bù trừ chênh lệch giữa các hồ sơ để làm số tổng bằng không |

Từ dữ liệu này, phân tích nguyên nhân cần tách gián đoạn ban đầu với vấn đề do ứng phó tạo thêm: chậm xác minh bảng kê, thiếu điểm bàn giao được phép, chờ kho nhận, thiếu quyền duyệt hoặc đồng bộ muộn. Mục tiêu không phải thúc ép đóng sự cố nhanh mà là giảm thời gian hàng mất khả năng đi tiếp và giảm khoảng trống trách nhiệm.

## 10. Những điểm BA cần chốt với vận hành

Trước khi triển khai, cần có câu trả lời cụ thể cho các câu hỏi sau trong quy trình của doanh nghiệp:

- Ai xác minh sự cố và ai chịu trách nhiệm trong khoảng thời gian chưa đủ dữ kiện?
- Bảng kê nào xác định hàng thực trên xe, và cách giải quyết kiện dự kiến nhưng chưa xác nhận là gì?
- Khi nào được đổi tuyến, đổi xe, đổi điểm lưu giữ hoặc tách một phần hàng; quyền duyệt gắn với phiên bản nào?
- Một bàn giao hợp lệ cần những chứng cứ gì khi trực tuyến và ngoại tuyến? Ai xử lý khi hai bên xác nhận khác nhau?
- Dịch vụ nào buộc các kiện đi cùng, dịch vụ nào cho giao một phần và ai duyệt cách thu COD tương ứng?
- Sự kiện sai thứ tự, gửi lại hoặc mâu thuẫn được giữ ở đâu, ai nhận việc và khi nào phải leo thang?
- Mốc nào chỉ là đã kiểm soát, mốc nào đủ để kết thúc chuyến và mốc nào đủ để đóng hồ sơ sự cố?

Một thiết kế tốt không cố làm cho mọi kiện có cùng trạng thái. Nó giúp người điều hành trả lời được với từng kiện: đang ở đâu theo bằng chứng nào, ai đang chịu trách nhiệm, bước tiếp theo là gì và điều gì vẫn chưa được xác minh.

## Lỗi thường gặp và cách sửa

| Lỗi: biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả vận hành | Cách sửa cụ thể: Sai → Đúng |
|---|---|---|
| Xe mất liên lạc thì đổi toàn bộ kiện thành mất hàng hoặc giao thất bại | Gộp tín hiệu xe với kết quả kiện; kích hoạt sai khiếu nại, hoàn hàng và thông tin khách | “Không có GPS = mất kiện” → ghi tín hiệu chưa xác minh, giao đầu mối theo dõi; chỉ đổi tình trạng kiện bằng bằng chứng đúng phạm vi |
| Duyệt sang tải xong là đổi trách nhiệm sang xe mới | Nhầm kế hoạch với thực nhận; không còn thấy ai phải giải trình kiện chưa được nhận | “Đã điều xe = đã bàn giao” → giữ trách nhiệm theo bằng chứng gần nhất; chỉ chuyển những mã được hai bên xác nhận theo quy trình |
| Bốn lần quét được coi là bốn kiện dù trùng một mã | Đếm bản tin thay vì mã kiện duy nhất; tổng số đẹp nhưng che mất kiện thiếu | “P01, P01, P02 = ba kiện” → chỉ hai kiện duy nhất, giữ kết quả xử lý trùng và danh sách mã còn thiếu |
| Bản tin đến cuối cùng luôn thắng trạng thái hiện tại | Không tách thời gian nghiệp vụ với thời gian nhận; kiện có thể bị kéo về chặng cũ sau khi đã tới kho mới | “Nhận muộn = xảy ra muộn” → kiểm tra chuỗi tiền đề, phiên bản phương án và bằng chứng; bổ sung lịch sử hoặc mở ngoại lệ, không ghi đè mù |
| Xe đến kho thì đánh dấu vận đơn đã giao, thu đủ COD | Nhầm nhận kho với POD và nhầm hàng với tiền; phát sinh công nợ không có chứng từ thu | “Đến B = đã thu 900.000 đồng” → chỉ cập nhật nhận kho; giao một phần cần POD đúng kiện và mức thu đã duyệt, nộp tiền cần bảng kê riêng |
| Đổi ETA để xóa trễ rồi đóng hồ sơ khi xe chạy lại | Chỉ đo xe thay vì từng kiện và việc mở; hàng cách ly, kiện chưa rõ nơi giữ hoặc tiền lệch bị bỏ quên | “Xe chạy = đóng hết” → giữ cam kết gốc, kiểm tra từng nhóm hàng, sự kiện chờ và đối soát; chuyển việc còn mở có người nhận nếu chính sách cho phép |

## Bài thực hành

Các bài dưới đây là các ca giả định độc lập, không cộng dồn dữ liệu với sản phẩm mẫu hoặc với nhau. Mọi quyết định tiếp cận và vận chuyển đều giả định đã đáp ứng điều kiện an toàn, trừ khi đề nói chưa xác nhận; không yêu cầu đề xuất kỹ thuật xử lý xe hoặc hiện trường.

### Bài 1. Xác lập phạm vi trước khi đổi trạng thái

**Đầu vào:** Kế hoạch chuyến T11 có M01–M05. Bảng kê thực xuất được xác nhận chỉ có M01–M04. Trước thời điểm tuyến bị gián đoạn, có bàn giao hợp lệ M02 cho kho R; chưa có bằng chứng bàn giao tiếp cho M01, M03, M04. M05 chưa có quét nạp hoặc xác nhận thực xuất, đang được kho đi kiểm tra. Không kiện nào có POD hoặc chứng từ thu COD.

**Yêu cầu đầu ra:** (a) Lập bảng ba nhóm: thuộc phạm vi hàng thực trên T11 tại thời điểm sự cố, đã ra khỏi trách nhiệm T11 và chưa xác nhận từng ở trên xe; (b) ghi một người/nhóm cần nhận việc cho phần chưa xác nhận; (c) nêu hai trạng thái cuối không được tự tạo. Giải thích vì sao không dùng tổng năm kiện của kế hoạch.

### Bài 2. Đối soát bàn giao khi gửi lại và mất mạng

**Đầu vào:** Bàn giao H22 tại Q được duyệt chuyển P01–P03 từ xe G sang xe S. P01 có sự kiện nhận hợp lệ E01, được gửi hai lần cùng mã; E02 là lần quét khác mã cho P01 trong đúng H22, không có thao tác trả lại hoặc nhận mới. P02 có xác nhận nhận tại Q hợp lệ E03 lưu ngoại tuyến. Sự kiện E04 nhận P02 tại B đến máy chủ trước E03; E04 có đủ bằng chứng nhận của B, đúng chặng S, nhưng đang chờ tiền đề H22. Sau đó E03 đồng bộ và khớp đủ điều kiện. P03 không có xác nhận nhận tại Q hoặc tại B; bằng chứng trông giữ gần nhất vẫn là xe G.

**Yêu cầu đầu ra:** Lập bảng kết quả cho E01 gửi lại, E02, E03 và E04; tính số kiện duy nhất đã được S nhận tại Q khi đối chiếu xong. Nêu trách nhiệm hiện được ghi cho P02 và P03, danh sách ngoại lệ còn mở. Không được tạo thêm sự kiện nhận P03 để làm đủ kế hoạch.

### Bài 3. Nối POD với COD khi chỉ giao được một kiện

**Đầu vào:** Vận đơn V33 gồm X01, X02; COD cả vận đơn 700.000 đồng. Quy tắc đã duyệt cho giao một phần: X01 thu 250.000 đồng, X02 thu 450.000 đồng. Sau gián đoạn, chỉ X01 có POD hợp lệ và chứng từ đã thu 250.000 đồng. X02 còn trên chặng trung chuyển, chưa có lần giao cuối. Bảng kê nộp tiền gắn đúng chứng từ của X01 ghi nhận thực nộp 240.000 đồng, không có điều chỉnh được duyệt.

**Yêu cầu đầu ra:** Ghi trạng thái V33 và từng kiện, số đã thu, số đã nộp, số còn phải thu cho X02 và số chênh lệch cần đối soát. Viết hai tiêu chí Given–When–Then: một cho tổng hợp giao một phần và một cho thiếu tiền nộp. Chỉ rõ người/nhóm nhận việc chênh lệch, không bù tiền thiếu vào khoản phải thu X02.

### Bài 4. Thiết kế phương án đổi tuyến có điểm nhận khả thi

**Đầu vào:** Sáu kiện J01–J06 đã xác nhận trên xe T44 khi tuyến cũ bị gián đoạn. V44 gồm J01, J02 và yêu cầu hai kiện đi cùng; J03–J06 có thể xử lý riêng, tất cả không thu COD. Cùng điều kiện an toàn đã được xác nhận, phương án A dự báo đến B lúc 19:10 nhưng B chỉ nhận đến 18:00, mở lại 07:00 hôm sau; chưa có điểm lưu giữ hoặc ca nhận ngoại lệ được duyệt cho A. Phương án B đưa đủ sáu kiện vào kho Q có ca nhận, sức chứa và trách nhiệm lưu giữ đã xác nhận; chuyến nối được dự báo tới B lúc 07:20 hôm sau, trong ca nhận. Hai phương án đều mới là đề xuất, chưa duyệt và chưa thực hiện bàn giao. Cam kết dịch vụ ban đầu của cả sáu kiện là 09:00 hôm sau; chưa đủ dữ kiện để khẳng định chặng giao cuối sẽ kịp cam kết.

**Yêu cầu đầu ra:** Đề xuất phương án đủ điều kiện đưa ra duyệt và giải thích vì sao không chọn chỉ theo giờ xe đến. Viết tối thiểu bốn quy tắc nghiệm thu bao phủ phê duyệt, bàn giao vào Q, giữ cặp J01–J02 và ETA/cam kết gốc. Kèm hai điều kiện đóng hồ sơ và một việc cần giao tiếp để xác nhận khả năng giao cuối, không cam kết chắc chắn đúng hẹn.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Phạm vi hàng thực còn trên T11 là M01, M03, M04: ba kiện có thực xuất và chưa có chuyển giao sau đó. M02 đã ra khỏi trách nhiệm T11 theo bàn giao cho R; tác động dịch vụ chung vẫn có thể cần kiểm tra nhưng không tính M02 như còn trên xe. M05 thuộc nhóm chưa xác nhận từng ở trên xe, giao nhóm kho xuất phát đối chiếu vị trí và chứng cứ nạp, có người phụ trách và mốc cập nhật. Không tự tạo “mất hàng” hoặc “giao thất bại”; cũng không sinh POD hay thu COD. Tổng kế hoạch năm là ý định vận hành, không chứng minh năm kiện thực chở tại thời điểm gián đoạn.

**Bài 2.** E01 được chấp nhận một lần; bản gửi lại trả kết quả cũ, không tạo tác động thêm. E02 được nhận diện trùng theo kiện và ngữ cảnh H22, không tăng số lượng; vẫn có bản ghi kết quả xử lý để truy vết. E03 được lưu là dữ liệu đến muộn, kiểm tra rồi chấp nhận ở vị trí nghiệp vụ đúng trước nhận tại B. E04 ban đầu chờ tiền đề; khi E03 hợp lệ, đánh giá lại E04 và chấp nhận theo bằng chứng đã cho. S đã nhận tại Q đúng hai kiện duy nhất P01, P02, không phải số lượt quét. Trách nhiệm P02 hiện ở B sau E04 hợp lệ; P03 vẫn ghi theo bằng chứng gần nhất là xe G, kèm ngoại lệ chưa bàn giao và đầu mối điều hành/đối soát H22. Không kết luận P03 mất. Ngoại lệ dữ liệu E03/E04 có thể đóng sau đối chiếu; phần chưa nhận P03 vẫn mở vì kế hoạch ba kiện chưa khớp thực nhận hai.

**Bài 3.** X01 đã giao, X02 chưa giao cuối; V33 là giao một phần, không phải giao đủ và không phát sinh lần giao thất bại cho X02 chỉ vì còn trung chuyển. Đã thu 250.000 đồng, đã nộp 240.000 đồng, thiếu nộp `250.000 - 240.000 = 10.000 đồng`. Còn phải thu cho X02 là 450.000 đồng theo phân bổ, không phải 460.000 đồng. Giao nhóm đối soát COD xác minh 10.000 đồng cùng bên nộp tiền, với chứng từ và mốc xử lý theo chính sách; chưa tự quy kết nguyên nhân.

- **Cho trước** chỉ X01 có POD hợp lệ, **khi** tổng hợp V33, **thì** hiển thị giao một phần và X02 chưa giao, bởi bằng chứng X01 không bao phủ X02.
- **Cho trước** chứng từ đã thu X01 là 250.000 đồng, **khi** ghi nộp 240.000 đồng, **thì** mở chênh lệch thiếu nộp 10.000 đồng, giữ nguyên nghĩa vụ X02 450.000 đồng và không đóng đối soát, vì thu của khách và nộp lại là hai nghiệp vụ khác nhau.

**Bài 4.** B đủ cơ sở đưa ra duyệt hơn A: Q có ca nhận, sức chứa và trách nhiệm xác định; B nhận được chuyến nối trong ca làm việc. A đến sớm hơn nhưng chưa chứng minh được nhận hoặc lưu giữ hợp lệ sau giờ đóng. Điều hành có thể yêu cầu bổ sung điều kiện cho A, không tự cho lái xe chờ tại điểm chưa duyệt. B cũng chưa được thực hiện chỉ nhờ đề xuất này.

Các quy tắc nghiệm thu mẫu:

1. Khi duyệt B phải lưu đúng phiên bản gồm tập J01–J06, điểm Q, chuyến nối, người duyệt và điều kiện hiệu lực; thay phạm vi ngoài quyền đã duyệt phải đánh giá/duyệt lại.
2. Sau duyệt nhưng trước xác nhận Q thực nhận, trách nhiệm chưa tự đổi; khi nhận Q phải liệt kê từng mã và chênh lệch, không chỉ ghi tổng sáu.
3. Khi phân chuyến nối, hệ thống giữ J01–J02 cùng phạm vi theo quy tắc V44; nếu không đủ điều kiện phải mở ngoại lệ, không tự cho giao một kiện.
4. Khi cập nhật dự báo nhận B 07:20 hôm sau, hệ thống vẫn giữ cam kết gốc 09:00 và trạng thái dự báo giao cuối chưa chắc chắn; nhận B không tự coi là giao cuối thành công.

Hai điều kiện đóng: (i) đủ sáu kiện đã đối soát trách nhiệm/vị trí với bằng chứng hợp lệ và các bàn giao chặng thay thế có kết quả; (ii) mọi chênh lệch, dữ liệu muộn và công việc dịch vụ còn lại đã hoàn tất hoặc có hồ sơ tiếp tục cùng người nhận nếu chính sách cho đóng phần vận hành. Giao điều hành kho B và đội giao cuối xác nhận ca phân loại, năng lực giao và dự báo giao sau 07:20, có mốc cập nhật. Không thể kết luận kịp 09:00 chỉ từ giờ đến B vì còn công đoạn kho và giao cuối.

</details>

## Câu hỏi tự kiểm tra

1. Tại sao xe đã được sửa xong chưa đủ để đóng sự cố hàng hóa?
2. Điểm khác nhau giữa đơn hàng, vận đơn, kiện và lần giao nào ngăn việc tự tạo “giao thất bại” khi chặng đường trục bị gián đoạn?
3. Nếu máy chủ nhận bản tin nhận kho sau bản tin nạp chặng tiếp, có luôn phải từ chối bản tin nhận kho không? Vì sao?
4. Tại sao một kiện có thể đã xác định được người trông giữ nhưng vẫn đang ở trạng thái nghi hư hỏng?
5. Trong một vận đơn nhiều kiện, POD của một kiện chứng minh điều gì và chưa chứng minh điều gì về COD?
6. Vì sao báo cáo “chênh lệch tổng bằng 0” chưa đủ chứng minh mọi bàn giao hàng và tiền đã khớp?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Xe phục hồi chỉ giải quyết khả năng di chuyển. Có thể còn kiện cách ly, kiện chưa rõ nơi giữ, bản tin ngoại tuyến hoặc khoản tiền chưa đối soát; đóng phải kiểm tra đúng phạm vi hàng và các việc liên quan.
2. Đơn hàng là nhu cầu thương mại; vận đơn là hồ sơ vận chuyển có tập kiện; kiện là vật thể cần theo dõi; lần giao là một lượt đưa hàng tới người nhận cuối. Sự cố chặng tác động tập kiện và tiến độ, không chứng minh đã thực hiện một lần giao hay người nhận từ chối.
3. Không. Bản tin có thể đến muộn do mất mạng; phải xét thời gian nghiệp vụ, chuỗi chặng, phiên bản và bằng chứng. Nếu khớp thì bổ sung lịch sử và đánh giá lại bản tin chờ; nếu mâu thuẫn thì mở ngoại lệ, không tin mù vào một trong hai thứ tự thời gian.
4. Bàn giao hợp lệ xác định ai đang trông giữ, còn đánh giá hư hỏng trả lời tình trạng vật lý. Hai chiều độc lập nên kho Q có thể đã nhận trách nhiệm với kiện chưa đủ bằng chứng kết luận chất lượng.
5. POD hợp lệ chứng minh nhận đúng phạm vi kiện và lần giao ghi trên đó, không chứng minh đã giao đủ các kiện còn lại. POD cũng không tự chứng minh đã thu hoặc đã nộp COD; cần mức phải thu được duyệt, chứng từ thu và bảng kê tiền tương ứng.
6. Một kiện dư có thể che một kiện thiếu, hoặc khoản nộp thừa ở hồ sơ này bù thiếu ở hồ sơ khác trên tổng báo cáo. Phải khớp mã kiện theo bàn giao và tiền theo chứng từ/bảng kê, giữ từng ngoại lệ đến khi có kết luận hoặc chuyển tiếp hợp lệ.

</details>

## Checklist nghiệm thu

- [ ] Khi tạo hồ sơ xe/tuyến gián đoạn, thử nghiệm xác nhận không tự phát sinh giao thất bại, POD, mất hàng hoặc thu COD.
- [ ] Phạm vi hàng đối chiếu được với bảng kê thực xuất và mọi bàn giao hợp lệ sau đó; kiện chỉ có trong kế hoạch được tách riêng.
- [ ] Hồ sơ thiếu dữ kiện vẫn lưu được mức chưa xác minh, người phụ trách và mốc cập nhật; không buộc nhập thông tin giả hoặc thao tác khi chưa bảo đảm an toàn.
- [ ] Phương án đổi tuyến/xe có phiên bản, người duyệt và điều kiện hiệu lực; ca nhận cùng năng lực điểm nhận đã được xác nhận.
- [ ] Chạy ca bàn giao một phần để kiểm tra mã thực giao, thực nhận, phần chưa khớp và trách nhiệm của từng nhóm kiện.
- [ ] Gửi lại cùng sự kiện và quét khác mã cho cùng kiện/cùng bàn giao không làm tăng số kiện duy nhất hoặc chuyển trách nhiệm hai lần.
- [ ] Ca ngoại tuyến và sai thứ tự giữ được cả thời gian nghiệp vụ lẫn thời gian tiếp nhận; bản tin chờ có kết quả đánh giá lại và không kéo lùi trạng thái hợp lệ.
- [ ] Quét trái phạm vi phương án tạo ngoại lệ có người xử lý; hủy hiệu lực bản tin sai vẫn truy được mã gốc, lý do và người duyệt.
- [ ] Ca giao một phần chỉ tổng hợp theo POD đúng kiện, giữ kiện chưa giao và áp dụng mức COD đã được duyệt, không chia đều tự động.
- [ ] Đối chiếu số đã thu với đã nộp theo từng chứng từ/bảng kê; thiếu tiền mở ngoại lệ và không sửa nghĩa vụ kiện khác để bù.
- [ ] Cập nhật ETA không thay cam kết gốc; kết thúc xe không tự đóng hàng cách ly, việc thiếu/hỏng hoặc đối soát còn mở.
- [ ] Quyết định đóng có bằng chứng đạt tiêu chí; mọi hồ sơ tiếp tục được liên kết và có người xác nhận nhận việc theo phạm vi cho phép.

## Tài liệu tham khảo

- [GS1 — EPCIS và Core Business Vocabulary](https://www.gs1.org/standards/epcis): Tra cứu cách biểu diễn sự kiện truy xuất, thời gian sự kiện, địa điểm, bước nghiệp vụ và dữ liệu liên quan để mô hình hóa bàn giao, nhận kho và bản tin đến muộn. Đây là chuẩn dữ liệu, không tự quy định đầy đủ quyền duyệt hoặc quy trình ứng phó của doanh nghiệp.
- [Universal Postal Union — Postal Transport Guide](https://www.upu.int/): Trên cổng chính thức UPU, tra tài liệu theo tên để đối chiếu luồng vận chuyển bưu gửi, chứng từ trao đổi và xử lý bất thường trong vận tải; chọn nội dung áp dụng cho mạng lưới đang phân tích, không coi quy tắc bưu chính là mặc định cho mọi dịch vụ logistics.
- [ISO — ISO 22301, Business continuity management systems](https://www.iso.org/): Tra tiêu chuẩn theo mã ISO 22301 để tham khảo cách xác định hoạt động ưu tiên, trách nhiệm, phương án phục hồi và đánh giá sau gián đoạn. Dùng làm khung liên tục kinh doanh, không phải hướng dẫn cứu hộ, thao tác xe hay chỉ dẫn xử lý tai nạn tại hiện trường.
