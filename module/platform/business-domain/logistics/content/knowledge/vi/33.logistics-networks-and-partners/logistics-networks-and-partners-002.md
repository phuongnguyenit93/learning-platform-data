# Bàn giao giữa đối tác lấy hàng, vận tải đường dài và giao chặng cuối

> **Trọng tâm bài học:** Thiết kế việc bàn giao giữa đối tác lấy hàng, vận tải đường dài và giao chặng cuối theo từng kiện, với bảng kê, bằng chứng và người xác nhận rõ ràng. **Nguyên tắc cốt lõi:** Chỉ chuyển bên quản lý khi đủ điều kiện nhận hợp lệ; kết quả bàn giao hàng, kết quả giao người nhận và đối soát COD phải được liên kết nhưng kiểm chứng độc lập.

## Mục tiêu học tập

- Mô tả điểm chuyển giao giữa đối tác lấy hàng, vận tải đường dài và giao chặng cuối mà không đánh đồng chuyến xe với từng kiện hàng.
- Phân biệt đơn hàng, kiện hàng, vận đơn và lần giao khi tổng hợp kết quả nhận hoặc giao một phần.
- Xác định dữ liệu và bằng chứng cần có trước khi hệ thống đổi bên giữ hàng.
- Viết quy tắc cho nhận thiếu, nhận một phần, hư hỏng, quét trùng, cập nhật sai thứ tự và làm việc khi mất kết nối.
- Tách đối soát hiện vật, kết quả giao hàng và tiền thu hộ thành những luồng liên quan nhưng không thay thế nhau.
- Tính chênh lệch phải thu, thực thu và đã nộp để viết tiêu chí nghiệm thu cho ngoại lệ COD.

## 1. Đọc mạng lưới dưới góc nhìn các điểm bàn giao

Một kiện hàng có thể đi qua ba doanh nghiệp nhưng khách hàng chỉ thấy một hành trình. Điểm dễ đứt gãy nhất không nhất thiết là lúc xe chạy, mà là lúc hai bên cho rằng bên kia đã nhận hàng, đã nhận đủ dữ liệu hoặc phải chịu trách nhiệm xử lý ngoại lệ.

Bài học này tập trung vào cách phân tích nghiệp vụ bàn giao trong mạng lưới logistics: xác định đúng đối tượng bàn giao, ghi nhận chứng cứ, chuyển trạng thái theo từng kiện, đối soát chênh lệch và nối kết quả giao hàng với thu hộ. Phạm vi là hàng thương mại thông thường, không nguy hại; việc theo dõi chỉ phục vụ vận hành đã được các bên có thẩm quyền cho phép.

Một luồng minh họa:

```mermaid
flowchart LR
    S["Người gửi"] --> A["A lấy hàng và gom đầu đi"]
    A --> H1["H1: A bàn giao cho B"]
    H1 --> B["B nhận và vận tải đường dài"]
    B --> H2["H2: B bàn giao cho C"]
    H2 --> C["C nhận tại điểm đến và phân tuyến"]
    C --> D["Lần giao chặng cuối"]
    D -->|Giao hợp lệ| R["Người nhận và bằng chứng giao"]
    D -->|Giao không thành| T["Giữ hàng chờ giao lại hoặc hoàn có lệnh"]
    H1 -->|Thiếu hoặc từ chối| E["Ngoại lệ có bên giữ và người xử lý"]
    H2 -->|Thiếu hoặc từ chối| E
    R --> M["Đối soát COD nếu có"]
```

A, B và C là vai trò trong ví dụ, không phải cấu trúc bắt buộc. Một doanh nghiệp có thể đảm nhiệm nhiều vai trò; một chặng cũng có thể có nhà thầu phụ. Nếu hàng đổi người quản lý tại một điểm trung chuyển nội bộ, vẫn cần sự kiện và quy tắc kiểm soát, dù chưa đổi doanh nghiệp ký hợp đồng.

| Điểm nghiệp vụ | Bên giao cần chứng minh | Bên nhận cần xác nhận | Rủi ro nếu chỉ cập nhật trạng thái chung |
|---|---|---|---|
| Lấy từ người gửi | Đã lấy những kiện nào, tình trạng nhận ban đầu | Số kiện thực nhận, mã và điều kiện tiếp nhận | Có đơn trên hệ thống nhưng chưa hề lấy đủ hàng |
| A bàn giao cho B | Các kiện đưa tới điểm giao, bảng kê và bằng chứng giao | Các kiện chấp nhận quản lý, ngoại lệ và thời điểm nhận | Xe rời điểm gom bị hiểu thành toàn bộ kiện đã được B nhận |
| B bàn giao cho C | Hàng đến, bảng kê đầu đi, niêm phong và sai lệch đã biết | Kiện hoặc đơn vị chứa thực nhận theo phạm vi kiểm đếm | Một bao nguyên niêm phong bị hiểu thành đã kiểm từng kiện bên trong |
| C giao người nhận | Đúng kiện, đúng lần giao và bằng chứng giao hàng | Người nhận hợp lệ, phần hàng được nhận, tiền thực thu | Một kiện thành công làm cả đơn nhiều kiện thành công |
| C bàn giao tiền thu hộ | Giao dịch thu, chứng từ và tiền nộp | Khoản tiền được nhận hoặc ghi có, khoản còn chênh | Chốt đủ hàng bị hiểu thành đã chốt đủ tiền |

Không dùng một cờ “đã bàn giao” cho tất cả các dòng trên. Mỗi điểm có đối tượng, điều kiện hoàn tất và người có quyền xác nhận riêng.

## 2. Phân biệt các đối tượng trước khi thiết kế bàn giao

### 2.1. Đơn hàng, kiện hàng, vận đơn và lần giao

| Đối tượng | Ý nghĩa trong bài học | Quan hệ cần thể hiện |
|---|---|---|
| Đơn hàng | Yêu cầu kinh doanh của người mua hoặc người gửi | Có thể được đóng thành nhiều kiện; nhận một kiện chưa chắc hoàn tất đơn |
| Kiện hàng | Đơn vị vật lý có mã theo dõi riêng | Là đơn vị cơ sở để xác nhận có mặt, tình trạng và chuỗi giữ hàng |
| Vận đơn | Hồ sơ thực hiện dịch vụ vận chuyển theo mô hình đã thỏa thuận | Có thể liên kết một hoặc nhiều kiện; không tự giả định luôn bằng một kiện |
| Lần giao | Một lần thực hiện việc giao tới người nhận | Có mã riêng, thời điểm, danh sách kiện được mang đi và kết quả từng kiện |
| Bảng kê bàn giao | Danh sách dự kiến chuyển giữa hai bên tại một điểm, theo phiên bản | Chứa các dòng kiện hoặc đơn vị chứa; không tự chứng minh thực nhận |
| Chuyến vận tải | Một lượt vận hành phương tiện hoặc năng lực chặng | Liên kết nhiều kiện; trạng thái chuyến không thay thế trạng thái kiện |

Ví dụ: đơn O-01 có hai kiện P-01 và P-02, cùng liên kết vận đơn W-01. C nhận P-01 và P-02 từ B là một nghiệp vụ bàn giao đối tác. Sau đó lần giao D-01 chỉ giao được P-01 là nghiệp vụ giao một phần cho khách. Hai loại “một phần” này không được dùng chung quy tắc tổng hợp.

Nếu mô hình vận đơn của doanh nghiệp khác ví dụ trên, BA phải ghi rõ quan hệ thực tế và khóa liên kết, không ép dữ liệu theo tên gọi quen thuộc.

### 2.2. Đơn vị chứa và việc chia, đóng lại kiện

Bao, lồng, pallet hoặc container có thể chứa nhiều kiện. Cần lưu quan hệ cha–con theo thời gian và phiên bản đóng chứa. Khi mở bao, tách hoặc chuyển kiện sang bao khác, lịch sử cũ phải còn truy ra được.

Phải phân biệt:

- **Nhận đơn vị chứa theo niêm phong:** xác nhận mã bao, số niêm phong và tình trạng ngoài; số kiện bên trong có thể mới là số khai báo.
- **Nhận theo kiểm đếm từng kiện:** xác nhận tập mã kiện đã đối chiếu thực tế.
- **Nhận có điều kiện:** hai bên thỏa thuận phạm vi được nhận và phần còn phải kiểm tra.

Không biến số lượng khai báo trong bao thành số lượng kiện đã quét thực nhận. Báo cáo cần hiển thị rõ “đã nhận bao, chưa kiểm đếm kiện” nếu đó là tình huống thực tế.

Nếu thay bao bì làm đổi mã kiện, phải có nghiệp vụ liên kết mã cũ–mới, lý do, người thực hiện và quy tắc ngừng dùng mã cũ. Không tạo hai kiện đang hoạt động cho cùng một hiện vật chỉ vì in lại nhãn.

## 3. Hợp đồng nghiệp vụ tại mỗi điểm bàn giao

Trước khi thiết kế biểu mẫu hoặc tích hợp đối tác, cần thống nhất một bộ quy tắc cho từng điểm giao. Đây là nội dung phải làm rõ với vận hành và các bên phụ trách hợp đồng, không phải các mặc định pháp lý chung.

### 3.1. Phạm vi bàn giao

Bộ quy tắc tối thiểu cần trả lời:

1. Ai là bên giao, bên nhận và đơn vị điều phối? Người thao tác có được đại diện bên nhận không?
2. Bàn giao tại đâu, cho chặng nào, theo bảng kê và phiên bản nào?
3. Xác nhận ở cấp kiện hay đơn vị chứa? Phạm vi kiểm tra tình trạng là gì?
4. Được nhận một phần không? Có được nhận kiện ngoài bảng kê không, theo thủ tục nào?
5. Sự kiện nào làm chuyển quyền quản lý vận hành: quét của bên nhận, xác nhận hai bên hay biên bản được chấp thuận?
6. Từ thời điểm nào bắt đầu tính thời gian xử lý của bên nhận? Đồng hồ có tạm dừng khi chờ đối soát không?
7. Ai xử lý thiếu, thừa, sai mã, hư hỏng, thiếu dữ liệu hoặc lệch niêm phong? Bao lâu phải phản hồi và khi nào chuyển cấp?
8. Khi không có mạng, bằng chứng nào được chấp nhận và ai được xác thực sau đồng bộ?

Các khoảng thời gian và ngưỡng phải là cấu hình có nguồn phê duyệt; không tự đặt một ngưỡng dùng cho mọi đối tác.

### 3.2. Ba loại trách nhiệm cần tách

- **Bên đang giữ hàng theo hồ sơ được chấp nhận:** dùng để điều phối, yêu cầu kiểm tra và định vị điểm chịu trách nhiệm xử lý tiếp.
- **Bên có nghĩa vụ giải quyết ngoại lệ:** có thể là đầu mối điều phối hoặc một nhóm phối hợp, không nhất thiết chỉ là bên giữ hàng.
- **Bên chịu trách nhiệm bồi thường:** phải được xác định theo hợp đồng, phạm vi kiểm tra và kết quả điều tra.

Một kiện không xuất hiện ở điểm đến không tự động đủ để kết luận bên vận tải phải bồi thường. Nhưng hệ thống vẫn phải chỉ được mốc nhận hợp lệ gần nhất, mốc giao chưa được xác nhận và người đang phụ trách điều tra.

Một lệnh phân công “đổi sang C” cũng chưa chứng minh C đã nhận hiện vật. Kế hoạch chặng và chuỗi giữ hàng phải tồn tại riêng.

## 4. Quy trình bàn giao có đối soát

### Bước 1: Lập tập dự kiến

Bên giao lập bảng kê gồm mã bảng kê, phiên bản, bên giao–nhận, điểm giao, chặng, danh sách mã và tình trạng đã biết. Chốt phiên bản khi bắt đầu đối chiếu. Nếu cần thêm hoặc bớt kiện sau đó, tạo thay đổi có dấu vết hoặc bảng kê bổ sung, không âm thầm sửa tập dự kiến để khớp số thực nhận.

### Bước 2: Kiểm tra điều kiện trước khi xuất

Xác định kiện có được phép đưa vào chặng đó không: mã hợp lệ, chưa nằm trong bàn giao khác xung đột, có nhãn đọc được, đủ dữ liệu bắt buộc và không có lệnh giữ đang hiệu lực. Việc quét ở cửa xuất là bằng chứng bên giao xử lý hàng, chưa phải xác nhận bên nhận đã tiếp quản.

### Bước 3: Ghi nhận hiện vật tới điểm giao

Bên nhận đối chiếu từng mã hoặc đơn vị chứa theo phạm vi đã thống nhất. Ghi riêng tình trạng, bao bì, niêm phong và bằng chứng nếu có sai khác. Quét thành công chỉ chứng minh đã đọc một mã; ý nghĩa “đã nhận” phải do loại thao tác và quyền người quét quyết định.

### Bước 4: Phân loại kết quả theo từng dòng

Mỗi mã được phân loại thành: có mặt chờ quyết định, được chấp nhận, bị từ chối hoặc chưa thấy tại lúc chốt. Mã ngoài bảng kê được đưa vào danh sách ngoại lệ riêng. Không tự gán mã lạ vào một đơn hàng gần giống để làm đủ số.

### Bước 5: Xác nhận phần được nhận

Bên có quyền xác nhận chấp nhận từng dòng hoặc một tập dòng rõ ràng. Lưu điều kiện nhận và bằng chứng hai bên theo quy tắc của điểm giao. Chỉ những kiện được chấp nhận mới có sự kiện chuyển bên quản lý hợp lệ.

Nếu một lô có 100 kiện mà chỉ chấp nhận 97 kiện, hệ thống chuyển 97 kiện, không chuyển cả lô rồi tạo ba ghi chú tự do.

### Bước 6: Mở ngoại lệ cho phần chưa khớp

Tạo hồ sơ thiếu, thừa, hư hỏng, sai mã hoặc thiếu dữ liệu với người xử lý, hạn phản hồi và hành động tiếp theo. Hàng bị từ chối phải có thông tin vị trí thực tế và bên đang giữ; không để “bị từ chối” đồng nghĩa với không ai quản lý.

### Bước 7: Chốt phiên bàn giao

Bảng kê có thể được đóng khớp hoặc đóng kèm ngoại lệ nếu quy tắc cho phép. “Đóng kèm ngoại lệ” nghĩa là kết quả đối chiếu đã được ghi nhận, không nghĩa là mọi kiện đã được nhận hoặc vụ việc đã giải quyết.

### Bước 8: Chuyển tiếp thông tin cần thiết

Bên nhận nhận được dữ liệu phục vụ chặng của mình: mã kiện, điểm đến, dịch vụ cần thực hiện, ràng buộc giao, số tiền thu hộ nếu có và ngoại lệ cần xử lý. Chỉ cấp dữ liệu cần cho nhiệm vụ; nhà vận tải đường dài không mặc nhiên cần toàn bộ thông tin liên hệ người nhận.

### Bước 9: Theo dõi đến khi ngoại lệ có kết luận

Nếu tìm thấy kiện sau khi bảng kê đã đóng, ghi bổ sung hoặc bàn giao bù với liên kết về hồ sơ gốc. Nếu xác nhận trước đó sai, dùng nghiệp vụ đính chính được phê duyệt. Giữ cả sự kiện gốc, lý do sửa và trạng thái hiệu lực, không xóa chứng cứ để làm đẹp lịch sử.

## 5. Dữ liệu tối thiểu để nối được chuỗi bàn giao

### 5.1. Bảng kê và dòng bàn giao

| Nhóm dữ liệu | Trường cần cân nhắc | Mục đích nghiệp vụ |
|---|---|---|
| Định danh phiên | `handover_id`, `manifest_id`, `manifest_version` | Không đối chiếu nhầm danh sách đã thay đổi |
| Các bên và vị trí | Bên giao, bên nhận, người xác nhận, điểm giao, chặng | Xác định đúng phạm vi và quyền xác nhận |
| Đối tượng | `package_id`, mã vận đơn liên kết, mã đơn vị chứa, phiên bản đóng chứa | Truy về hiện vật và hồ sơ dịch vụ |
| Dự kiến và thực tế | Thuộc bảng kê hay ngoài bảng kê, kết quả dòng, phạm vi kiểm đếm | Tách số khai báo khỏi số đã xác nhận |
| Tình trạng | Tình trạng khi giao, khi nhận, mã ngoại lệ | Không làm mất dấu một hư hỏng đã có từ trước |
| Bằng chứng | Tham chiếu ảnh, biên bản, xác nhận, niêm phong nếu áp dụng | Chứng minh nội dung và phạm vi đã được chấp nhận |
| Liên kết xử lý | Hồ sơ ngoại lệ, người xử lý, quyết định và bàn giao bù | Không để sai lệch chỉ nằm trong ghi chú |

Ảnh hoặc chữ ký chỉ có giá trị đối chiếu khi biết chúng gắn với phiên nào, tập kiện nào và nội dung xác nhận gì. Một ảnh xe hoặc một chữ ký chung không tự chứng minh mọi kiện trong bảng kê đã có mặt.

### 5.2. Nhật ký sự kiện

Một sự kiện quét hoặc xác nhận nên có đủ ngữ cảnh để phân biệt nguồn và ý nghĩa:

```text
source_partner_id + source_event_id
handover_id / delivery_attempt_id, tùy loại sự kiện
package_id hoặc handling_unit_id và phạm vi đối tượng
loại sự kiện, kết quả và mã lý do
người hoặc thiết bị thực hiện, điểm nghiệp vụ
occurred_at: lúc nghiệp vụ thực sự xảy ra
received_at: lúc hệ thống trung tâm nhận được
tham chiếu bằng chứng
sự kiện tiền nhiệm hoặc phiên bàn giao liên quan, nếu có
trạng thái kiểm tra và lý do giữ chờ / từ chối
```

Không dùng `received_at` để suy ra thứ tự hiện vật đã đi qua các bên. Đồng thời, `occurred_at` từ thiết bị cũng không tuyệt đối đáng tin: cần phát hiện lệch giờ, dữ liệu thiếu múi giờ hoặc thời điểm mâu thuẫn. Khi thời gian không đủ tin cậy, dùng bằng chứng liên kết và chuyển ngoại lệ để xác minh, không tự dựng một chuỗi có vẻ hợp lý.

Với sự kiện áp dụng muộn, cần phân biệt “thời điểm bàn giao có hiệu lực được xác minh” và “thời điểm hệ thống ghi nhận”. Báo cáo vận hành cần biết cả hai để giải thích vì sao trạng thái được bổ sung sau.

## 6. Mô hình trạng thái không làm mất trách nhiệm

### 6.1. Tách các chiều trạng thái

Tối thiểu cần phân biệt các câu hỏi sau:

| Chiều theo dõi | Câu hỏi được trả lời |
|---|---|
| Kế hoạch chặng | Kiện dự kiến do đối tác nào thực hiện tiếp? |
| Chuỗi giữ hàng | Bên nào đã xác nhận nhận kiện gần nhất theo chuỗi hợp lệ? |
| Tiến độ vận chuyển | Kiện đang được gom, trung chuyển, tới điểm đến hay đi giao? |
| Kết quả bàn giao | Tại phiên này kiện đã được nhận, từ chối hay chưa thấy? |
| Ngoại lệ | Có vấn đề nào chưa được giải quyết, ai phụ trách? |
| Kết quả giao người nhận | Kiện nào đã giao, giao không thành hoặc được nhận một phần? |
| COD | Phải thu bao nhiêu, thực thu bao nhiêu, đã nộp và đối soát bao nhiêu? |

Không nên tạo một trạng thái khổng lồ để chứa mọi tổ hợp. Có thể hiển thị nhãn tổng hợp dễ hiểu, nhưng dữ liệu gốc phải giữ được các chiều này. Ví dụ “C đã nhận, bao bì rách, chờ xử lý ngoại lệ” chính xác hơn việc chỉ chọn một trong hai nhãn “đã nhận” hoặc “hư hỏng”.

### 6.2. Trạng thái một phiên bàn giao

Một mô hình minh họa:

```text
Nháp → Sẵn sàng đối chiếu → Đang đối chiếu
                                  ├→ Đóng khớp
                                  └→ Đóng kèm ngoại lệ
```

- Hủy một phiên chưa phát sinh chấp nhận có thể được cho phép theo quyền.
- Khi đã có dòng được nhận, không dùng thao tác hủy chung để xóa việc chuyển quản lý đã xảy ra. Cần hoàn tác có kiểm soát hoặc một giao dịch bàn giao ngược tùy tình huống thực tế.
- Một hồ sơ ngoại lệ có vòng đời riêng. Đóng bảng kê không tự đóng hồ sơ thiếu hàng.

Với một phiên bản bảng kê cố định, mỗi kiện dự kiến chỉ được thuộc một nhóm kết quả hiện tại:

```text
Số kiện dự kiến
= Đã chấp nhận thuộc bảng kê
+ Bị từ chối thuộc bảng kê
+ Chưa thấy khi chốt thuộc bảng kê
+ Chưa có kết luận thuộc bảng kê
```

Hàng ngoài bảng kê thống kê riêng. Số lần quét không xuất hiện trong công thức vì một kiện có thể được quét nhiều lần. Khi bảng kê đã đóng, nhóm “chưa có kết luận” phải bằng không hoặc được xử lý theo điều kiện đóng có phê duyệt đã định nghĩa rõ; không tự coi dòng chưa xử lý là đã nhận.

### 6.3. Điều kiện chuyển bên quản lý theo kiện

| Sự kiện | Điều kiện cần kiểm tra | Tác động hợp lệ |
|---|---|---|
| Bên giao quét xuất | Đúng kiện, đúng phiên, quyền thao tác hợp lệ | Ghi bằng chứng xuất; chưa đủ để chuyển sang bên nhận |
| Bên nhận ghi nhận có mặt | Mã đọc được, đúng điểm hoặc có ngoại lệ được ghi nhận | Đánh dấu có mặt, chờ chấp nhận nếu quy trình yêu cầu |
| Bên nhận chấp nhận | Đúng bên, đúng phạm vi, đủ chứng cứ, không xung đột chuỗi giữ hàng | Chuyển quản lý cho đúng các kiện được chấp nhận |
| Bên nhận từ chối | Có lý do, chứng cứ theo loại lỗi, ghi rõ nơi và bên giữ thực tế | Không chuyển quản lý như một lần nhận thành công |
| Không tìm thấy lúc chốt | Đã đối chiếu tập dự kiến và kết thúc kiểm tra theo quy tắc | Mở thiếu hàng; không tạo sự kiện bên nhận đã nhận |
| Đính chính nhận nhầm | Người có quyền, liên kết sự kiện sai, lý do và kết luận có chứng cứ | Tạo dấu vết đính chính; không sửa trực tiếp lịch sử cũ |

Nếu một đối tác báo đã nhận trong khi chuỗi hợp lệ đang ghi nhận hàng ở một bên khác, không tự chọn thông tin đến sau. Cần đưa vào đối soát xung đột. Hiển thị cả bên giữ theo hồ sơ đã xác nhận gần nhất và vị trí được báo cáo nhưng chưa xác minh.

## 7. Xử lý quét trùng, sai thứ tự và mất kết nối

### 7.1. Quét trùng không đồng nghĩa với hai lần bàn giao

Có hai tình huống khác nhau:

- **Gửi lại cùng sự kiện:** cùng đối tác và cùng mã sự kiện nguồn do thiết bị gửi lại sau lỗi kết nối. Hệ thống phải trả kết quả tương đương, không tăng số kiện hoặc tạo thêm một lần nhận.
- **Hai lần quét có mã sự kiện khác nhau:** có thể là quét lại cùng nghiệp vụ, nhưng cũng có thể là lần nhận mới sau hoàn hàng. Phải kiểm tra kiện, loại thao tác, phiên bàn giao và chuỗi nghiệp vụ; không loại bỏ chỉ vì thời gian gần nhau.

Nếu cùng mã sự kiện nguồn nhưng nội dung khác, đó là xung đột dữ liệu cần xử lý, không phải lý do để ghi đè bản đã nhận. Chống trùng cho sự kiện bàn giao cũng không tự chống trùng cho giao dịch COD; tiền phải có mã giao dịch và quy tắc riêng.

### 7.2. Sự kiện đến sai thứ tự

Ví dụ trung tâm nhận thông báo giao thành công lúc 12:41, nhưng xác nhận C nhận hàng lúc 12:10 chỉ được đồng bộ lúc 12:50. Không thể chỉ dựa trên thứ tự nhận dữ liệu để kết luận giao hàng xảy ra trước khi C nhận.

Quy tắc phân tích nên yêu cầu:

1. Lưu được sự kiện đến sớm nhưng đánh dấu chưa đủ điều kiện áp dụng nếu thiếu mốc tiền nhiệm.
2. Tìm đúng phiên bàn giao, quyền xác nhận và bằng chứng liên quan khi dữ liệu bổ sung đến.
3. Chỉ áp dụng chuỗi sau khi quan hệ nhân quả được kiểm tra; không chỉ sắp xếp thời gian rồi mặc nhiên chấp nhận.
4. Một sự kiện cũ hợp lệ đến muộn được bổ sung vào lịch sử, không kéo tiến độ hiện tại lùi từ “đã giao” về “đang vận chuyển”.
5. Nếu quá thời hạn chờ mà thiếu bằng chứng, chuyển ngoại lệ cho người xử lý. Trạng thái chờ phải nhìn thấy được, không bị bỏ qua như thể dữ liệu đã hoàn tất.

Một lần trả hàng thật sự về kho là diễn biến mới, không phải “lùi trạng thái” do sự kiện cũ. Phải có nghiệp vụ và bằng chứng riêng cho luồng ngược.

### 7.3. Mất kết nối tại điểm nhận

Quy trình ngoại tuyến cần quy định trước:

- Thiết bị được giữ phiên bản bảng kê nào, quyền thao tác có hiệu lực trong phạm vi nào và thông tin nào đủ để quyết định nhận.
- Cách nhận biết dòng chỉ lưu tại thiết bị, đã gửi, đã được trung tâm chấp nhận hoặc đang xung đột.
- Mã sự kiện bền vững qua các lần gửi lại; có mốc thời gian nguồn và bằng chứng gắn với phiên.
- Khi không xác minh được điều kiện bắt buộc, hàng có được tiếp tục đi hay phải giữ tại khu vực chờ? Ai được cho phép ngoại lệ?
- Sau khi có mạng, ai đối soát những dòng chưa được xác nhận trung tâm và xử lý sự kiện trùng hoặc xung đột?

Thông báo “đã lưu ngoại tuyến” không được hiển thị như “đã đối soát thành công”. Nếu vận hành cho phép hàng đi tiếp theo biên bản ngoại tuyến, cần ghi rõ cơ sở đó, không giả vờ rằng trung tâm đã xác nhận ở thời điểm chưa có dữ liệu.

## 8. Ma trận ngoại lệ ở giao điểm đối tác

| Tình huống | Cần giữ lại | Quy tắc xử lý trọng tâm | Không được làm |
|---|---|---|---|
| Nhận thiếu | Tập dự kiến, tập đã kiểm, mốc xuất và nhận gần nhất | Chuyển phần thực nhận; mở thiếu cho từng mã còn lại | Chấp nhận đủ chỉ vì tổng trên bảng kê |
| Hàng ngoài bảng kê | Mã đọc được, vị trí thực tế, người giao, bằng chứng | Cách ly hoặc nhận theo bảng kê bổ sung đã được phép | Gán tạm vào vận đơn khác để đủ số |
| Hư hỏng bên ngoài | Tình trạng trước/sau, phạm vi kiểm tra, quyết định nhận có điều kiện | Tách việc nhận giữ hàng khỏi kết luận nguyên nhân hư hỏng | Đổi toàn bộ sang “bình thường” khi bên nhận đồng ý giữ |
| Lệch hoặc mất niêm phong | Mã niêm phong dự kiến/thực tế, ảnh, người chứng kiến theo quy định | Kiểm đếm và xử lý theo thỏa thuận của đơn vị chứa | Mặc định số kiện khai báo đều có mặt |
| Mã không đọc được | Nhãn, bằng chứng nhận dạng thay thế và thẩm quyền sửa | Xác minh rồi liên kết mã thay thế, tránh trùng hiện vật | Tạo kiện mới không có quan hệ với kiện gốc |
| Bên nhận từ chối cả lô | Lý do, hàng đang ở đâu và bên đang giữ | Ghi rõ phương án giữ, đưa về hoặc chuyển điểm khác được duyệt | Để hàng không có người phụ trách vì phiên đã đóng |
| Đối tác giao chặng cuối thay đổi | Chỉ định mới và bàn giao thực tế từ bên đang giữ | Cập nhật kế hoạch riêng, chuyển quản lý sau xác nhận | Dùng thao tác đổi đối tác để coi như đã chuyển hiện vật |
| Kiện được tìm thấy sau chốt | Hồ sơ thiếu gốc, nơi tìm thấy, lần bàn giao bù | Liên kết sự kiện bổ sung và kết luận ngoại lệ | Sửa bảng kê cũ rồi xóa dấu vết thiếu hàng |

Ngoại lệ không chỉ cần một mã lý do. Mỗi loại phải có người chịu trách nhiệm tiếp theo, hạn xử lý, điều kiện được tiếp tục luồng hàng và bằng chứng cần bổ sung.

## 9. Nối bàn giao với giao một phần và COD

### 9.1. Giao một phần phải chỉ rõ “một phần của cái gì”

- **Một phần bảng kê:** bên nhận mới chấp nhận một tập kiện của phiên bàn giao.
- **Một phần đơn hàng nhiều kiện:** người nhận nhận một số kiện, các kiện khác chưa giao.
- **Một phần hàng bên trong một kiện:** chỉ được xử lý nếu dịch vụ cho phép mở kiểm và nhận theo dòng hàng; phải có phạm vi kiểm tra, đóng gói lại và chứng từ tương ứng.

Không suy ra loại thứ ba từ hai loại đầu. Nếu dịch vụ không cho phép mở kiện nhận một phần, hệ thống không được tự phân bổ hàng bên trong chỉ để đóng kết quả lần giao.

Trước lần giao, cần xác định đơn có được giao một phần không; nếu có, tiền COD của phần được nhận được tính theo quy tắc nào và ai đã phê duyệt. Không chia đều COD cho số kiện khi giá trị thực tế không bằng nhau, cũng không tự giảm tiền thu khi khách nhận thiếu.

### 9.2. Ba tầng đối soát tiền

| Tầng | Đối chiếu | Ví dụ nguyên nhân lệch |
|---|---|---|
| Nghĩa vụ thu | COD phải thu cho phần hàng được giao hợp lệ với tiền thực thu | Thu thiếu, thu thừa, áp sai số tiền hoặc thiếu phê duyệt giảm thu |
| Nộp tiền | Tiền thực thu thuộc kỳ đối soát với tiền đã nộp/ghi có | Chưa nộp, nộp thiếu, giao dịch nộp chưa xác định được |
| Phân bổ và quyết toán | Tiền đã ghi có với khoản được phân bổ và chuyển cho bên hưởng theo thỏa thuận | Phân bổ nhầm vận đơn, khấu trừ phí không đúng hoặc thiếu chứng từ |

Một bảng kê hàng đã chốt không làm tiền COD tự “đã đối soát”. Một phiếu nộp tiền cũng chưa chứng minh đã thu đủ theo các lần giao. Cần liên kết `package_id`, `order_id`, `delivery_attempt_id`, mã giao dịch thu và mã kỳ/bảng kê COD, với quy tắc phân bổ không đếm lặp.

Nếu kết quả giao có bằng chứng hợp lệ nhưng COD sai, giữ được cả hai sự thật: hàng đã tới người nhận và đang có ngoại lệ tiền. Quy trình có thể không cho đóng giao thông thường khi sai COD, nhưng phải có nhánh ngoại lệ có thẩm quyền để ghi số thực tế; không sửa số thực thu cho bằng số phải thu, cũng không giả thành giao thất bại để giấu lệch.

Các khoản hoàn tiền, điều chỉnh hoặc thu bổ sung phải có giao dịch liên kết và quyền phê duyệt. Không xóa khoản thu gốc hoặc cộng một lần nộp tiền như thể đó là lần thu mới từ khách.

## 10. Sản phẩm mẫu: hai điểm bàn giao và một lần giao một phần

Dữ kiện dưới đây được tạo riêng để minh họa bài học. Đơn vị tiền là đồng Việt Nam; các mốc giờ cùng một ngày và cùng múi giờ. Không có phí hoặc khấu trừ trong bài toán.

### 10.1. Kế hoạch và điều kiện đã thống nhất

A lấy hàng, B vận tải đường dài, C giao chặng cuối. H1 là phiên A → B tại đầu đi; H2 là phiên B → C tại điểm đến. Hai phiên kiểm đếm theo từng kiện, không nhận theo bao niêm phong.

| Đơn | Vận đơn | Kiện | Điều kiện giao và COD |
|---|---|---|---|
| O-801 | W-801 | P-01, P-02 | Được giao một phần theo kiện, đã phê duyệt trước: P-01 thu 350.000, P-02 thu 250.000 |
| O-802 | W-802 | P-03 | Phải thu 400.000 khi giao P-03, không có phê duyệt giảm thu |
| O-803 | W-803 | P-04 | Đã thanh toán, COD bằng 0 |

H1 và H2 đều có danh sách dự kiến P-01 đến P-04. Quy tắc điểm giao cho phép H2 đóng kèm ngoại lệ; C được nhận kiện có bao bì hư hỏng nếu ghi rõ điều kiện nhận và mở hồ sơ kiểm tra. Không có quyền tự nhận hàng ngoài bảng kê.

### 10.2. Các sự kiện quan sát được

| Lúc xảy ra | Lúc trung tâm nhận | Sự kiện |
|---|---|---|
| 07:00 | 07:02 | B chấp nhận đủ bốn kiện tại H1, có xác nhận đúng quyền và bằng chứng |
| 07:30 | 13:00 | B ghi nhận xuất chặng đường dài; sự kiện bị gửi chậm |
| 12:10 | 12:50 | C xác nhận tại H2 bằng thiết bị ngoại tuyến: nhận P-01, P-02, P-03; chưa thấy P-04 |
| 12:10 | 12:50 | P-03 được nhận có điều kiện do bao bì rách; hồ sơ ngoại lệ có ảnh và người xử lý |
| 12:11 | 12:51 | Thiết bị gửi lại đúng mã sự kiện nhận P-02, nội dung không đổi |
| 12:40 | 12:41 | Lần giao D-01 của O-801: P-01 giao thành công, thu 350.000; P-02 giao không thành, chưa thu tiền, sẽ xử lý giao lại |
| 13:10 | 13:11 | P-03 được giao, có bằng chứng giao hợp lệ; nhật ký ghi thực thu 390.000 và yêu cầu xử lý ngoại lệ COD |
| 17:00 | 17:05 | C nộp 740.000; ngân hàng đã ghi có và đã xác định được đúng kỳ đối soát |

Giả định khi đồng bộ lúc 12:50, chứng cứ của H2 được kiểm tra và xác nhận hợp lệ, mốc nhận có hiệu lực là 12:10. Bằng chứng giao P-03 được kiểm tra riêng; việc bao bì rách không tự chứng minh hoặc phủ định nội dung giao hàng.

### 10.3. Diễn giải đúng

**Đối với bàn giao H2:**

- Số dự kiến là 4; chấp nhận 3; chưa thấy khi chốt 1; không có kiện ngoài bảng kê hoặc bị từ chối.
- P-03 vẫn thuộc tập được C chấp nhận, đồng thời có ngoại lệ tình trạng. Không trừ P-03 khỏi số đã nhận chỉ vì bao bì rách.
- Sự kiện gửi lại của P-02 không làm số đã nhận tăng từ 3 thành 4.
- P-04 chưa có mốc C chấp nhận. Mốc nhận hợp lệ gần nhất của P-04 là B nhận tại H1. B là đầu mối giữ hàng theo hồ sơ gần nhất để phối hợp điều tra; đây chưa phải kết luận bồi thường.

**Đối với sự kiện sai thứ tự:**

- Lúc 12:41, kết quả D-01 được lưu nhưng chờ kiểm tra chuỗi nhận của C. Không bỏ mất bằng chứng giao và không tự tạo một lần bàn giao giả.
- Sau khi H2 được xác minh, hệ thống áp dụng kết quả giao theo chuỗi hợp lệ. Lịch sử thể hiện rõ thời điểm phát sinh và thời điểm bổ sung dữ liệu.
- Sự kiện xuất chặng 07:30 đến lúc 13:00 chỉ bổ sung lịch sử của B. Nó không kéo P-01 trở lại “đang vận tải đường dài”.

**Đối với kết quả đơn:**

- O-801 mới giao một phần: P-01 đã giao, P-02 chưa giao. D-01 có kết quả theo từng kiện; lần giao lại sau đó sẽ có mã lần giao mới.
- Không đóng toàn bộ O-801 là thành công. COD 250.000 của P-02 chưa trở thành khoản phải thu của phần đã giao trong kỳ này.
- O-802 có bằng chứng hàng đã giao nhưng đang có ngoại lệ COD. Không hợp thức hóa 390.000 thành số phải thu mới.

**Đối với COD của phần đã giao:**

```text
COD phải thu của phần đã giao = 350.000 + 400.000 = 750.000
Tiền thực thu đã ghi nhận      = 350.000 + 390.000 = 740.000
Chênh phải thu so với thực thu = 750.000 - 740.000 = 10.000 thiếu
Tiền đã nộp, đã ghi có         = 740.000
Chênh thực thu so với đã nộp   = 740.000 - 740.000 = 0
```

Kết luận: khớp tiền đã thu với tiền đã nộp, nhưng còn thiếu thu 10.000 ở P-03. Không được báo “COD đã khớp toàn bộ”. P-04 bị thiếu tại bàn giao không tạo thêm tiền COD vì đơn đó đã thanh toán; ngoại lệ hàng vẫn phải xử lý độc lập.

### 10.4. Sản phẩm đầu ra để bàn giao cho nhóm triển khai

Bảng kết quả sau khi xác minh các sự kiện đến 17:05 là mẫu đối chiếu nghiệp vụ. Các bằng chứng nhận, giao hàng và ghi có nêu trong đầu vào phải được liên kết vào đúng dòng, không thay bằng một xác nhận chung cho cả lô.

| Phạm vi | Kết quả phải lưu và hiển thị | Việc chưa được đóng |
|---|---|---|
| H2 | Đóng kèm ngoại lệ; dự kiến 4 = nhận 3 + chưa thấy 1; từ chối 0; chưa kết luận 0 | Hồ sơ thiếu P-04 và hồ sơ tình trạng P-03 không tự đóng theo bảng kê |
| P-01 / O-801 / W-801 / D-01 | C đã nhận tại H2; giao người nhận hợp lệ; phải thu và thực thu 350.000 | O-801 vẫn giao một phần vì P-02 chưa giao |
| P-02 / O-801 / W-801 / D-01 | C đã nhận đúng một lần; D-01 giao không thành; thực thu 0 | C tiếp tục quản lý để xử lý giao lại theo lệnh; lần sau dùng mã lần giao mới |
| P-03 / O-802 / W-802 | C nhận có điều kiện; có bằng chứng giao hợp lệ; phải thu 400.000, thực thu 390.000 | Ngoại lệ thiếu thu 10.000 và ngoại lệ tình trạng còn theo dõi riêng |
| P-04 / O-803 / W-803 | Chưa được C nhận; B là bên nhận hợp lệ gần nhất; COD 0 | Hồ sơ thiếu tại H2 có đầu mối điều tra; chưa kết luận trách nhiệm bồi thường |
| Kỳ COD | Phải thu của phần đã giao 750.000; thực thu 740.000; đã ghi có 740.000 | Còn thiếu thu 10.000; chênh nộp 0 chưa đủ điều kiện kết luận khớp toàn bộ |

Ba lựa chọn thiết kế cần bảo vệ khi nghiệm thu:

1. **Dòng bàn giao theo kiện và phiên bản bảng kê:** giữ P-04 trong tập dự kiến gốc nên hệ thống phát hiện được thiếu; không sửa danh sách xuống còn ba kiện để tạo kết quả khớp giả.
2. **Sự kiện có hai mốc thời gian và kết quả kiểm tra chuỗi:** D-01 có thể chờ H2 rồi được áp dụng một lần sau xác minh; sự kiện B xuất chặng đến muộn chỉ bổ sung lịch sử, không làm lùi kết quả giao.
3. **Ba sổ kết quả liên kết nhưng riêng biệt:** bàn giao theo kiện, bằng chứng giao theo lần giao và giao dịch thu/nộp COD cho phép giữ đồng thời sự thật “đã giao P-03” và “còn thiếu thu 10.000”. Không dùng lệch tiền để xóa bằng chứng giao hoặc dùng nhận hàng để tự chốt tiền.

**Nhánh biên sau chốt:** nếu sau đó tìm thấy P-04 tại B, lập bàn giao bù có liên kết H2 và hồ sơ thiếu, xác nhận C thực nhận rồi mới chuyển bên quản lý. Lịch sử H2 vẫn thể hiện lúc chốt chưa thấy P-04; chỉ đóng ngoại lệ khi đủ bằng chứng và quyết định được phê duyệt, không viết lại H2 thành nhận đủ từ 12:10.

## 11. Chuyển quy tắc thành tiêu chí nghiệm thu

Tiêu chí cần kiểm tra cả trạng thái, bằng chứng, trách nhiệm và số liệu đối soát, không chỉ một thông báo thao tác thành công.

| Ca kiểm tra | Dữ kiện đầu vào | Kết quả cần nghiệm thu |
|---|---|---|
| Nhận đủ | Bảng kê bốn kiện, C xác nhận hợp lệ bốn mã | Bốn dòng được nhận; chuyển quản lý đúng một lần mỗi kiện; lưu phiên bản bảng kê và người xác nhận |
| Nhận một phần | C chỉ chấp nhận ba trong bốn kiện | Chỉ ba kiện chuyển quản lý; kiện còn lại có hồ sơ thiếu và đầu mối; trạng thái bảng kê không che giấu sai lệch |
| Nhận có hư hỏng | C chấp nhận P-03 có điều kiện | P-03 vừa được nhận vừa có ngoại lệ tình trạng; bằng chứng không bị mất khi tiếp tục luồng |
| Gửi lại cùng sự kiện | C gửi hai lần cùng mã sự kiện và nội dung | Một tác động nghiệp vụ, một kiện được tính; có thể truy ra lần nhận lại mà không nhân đôi kết quả |
| Cùng mã sự kiện, khác nội dung | Lần sau đổi mã kiện hoặc kết quả | Không ghi đè; tạo xung đột để xác minh và bảo toàn bản đã nhận |
| Sự kiện giao đến trước bàn giao | Đủ bằng chứng giao, thiếu mốc C nhận tại trung tâm | Lưu sự kiện với trạng thái chờ rõ ràng; sau bằng chứng nhận hợp lệ, áp dụng đúng chuỗi; không mất hoặc nhân đôi COD |
| Sự kiện cũ đến sau | Kiện đã giao, sự kiện B xuất chặng mới được nhận | Lịch sử bổ sung; trạng thái hiện tại không bị lùi về chặng cũ |
| Làm việc ngoại tuyến | Thiết bị lưu nhận hàng khi mất mạng | Thể hiện chờ đồng bộ; khi gửi lại không nhân đôi; các dòng bị trung tâm từ chối hoặc giữ chờ có danh sách xử lý |
| Giao một phần đơn | O-801 chỉ giao P-01 trong D-01 | O-801 thể hiện giao một phần; P-02 chưa giao; COD phải thu của phần giao là 350.000 theo phê duyệt |
| Thu thiếu nhưng nộp đủ số thực thu | P-03 phải thu 400.000, thực thu và nộp 390.000 | Ngoại lệ thiếu thu 10.000 còn mở; không đánh dấu khớp chỉ vì tiền thực thu bằng tiền nộp |
| Đổi đối tác trên kế hoạch | Chỉ định C2 thay C, chưa có bàn giao thực tế | Kế hoạch đổi, chuỗi giữ hàng không tự chuyển sang C2 |
| Người không có quyền xác nhận | Tài khoản theo dõi gửi sự kiện nhận | Không chuyển quản lý; ghi kết quả kiểm tra quyền và không tiết lộ dữ liệu ngoài phạm vi được phép |

Cần kiểm thử thêm tình huống âm: thiếu mã kiện, bảng kê sai phiên bản, chấp nhận đồng thời ở hai phiên và đính chính sau chốt. Với mỗi trường hợp, BA phải mô tả phần dữ liệu được lưu, phần bị chặn và người có thể giải quyết, tránh một thông báo lỗi chung khiến vận hành không biết phải làm gì với hàng đang ở điểm giao.

## 12. Theo dõi chất lượng bàn giao, không chỉ theo dõi số chuyến

Các chỉ số nên được tính theo điểm giao, cặp đối tác và khoảng thời gian đã định nghĩa. Ví dụ:

- **Tỷ lệ kiện được nhận khớp ngay lần đối chiếu đầu:** số kiện dự kiến được chấp nhận không có sai lệch ngay lần đầu chia cho số kiện dự kiến thuộc các phiên đủ điều kiện đo. Phải định nghĩa rõ ngoại lệ tình trạng có loại kiện khỏi tử số không.
- **Thời gian chờ bàn giao:** từ lúc hàng thực tế sẵn sàng tại điểm giao đến lúc bên nhận chấp nhận. Không thay bằng thời gian từ lúc hệ thống nhận tin nếu có vận hành ngoại tuyến.
- **Độ trễ đồng bộ:** khoảng cách giữa thời điểm phát sinh và thời điểm trung tâm nhận đối với sự kiện có thời gian nguồn đủ tin cậy. Tách lỗi đồng hồ khỏi độ trễ mạng.
- **Ngoại lệ tồn quá hạn:** số vụ thiếu, thừa hoặc hư hỏng chưa giải quyết sau hạn đã thống nhất; kèm người phụ trách và tuổi ngoại lệ.
- **Chênh lệch COD theo nguyên nhân:** tách thiếu thu, thiếu nộp, chưa phân bổ và sai điều chỉnh. Không gộp tất cả thành một số “COD đang treo”.

Đếm theo mã kiện duy nhất trong phạm vi phiên, không theo số dòng quét thô. Mẫu số phải rõ có bao gồm phiên chưa chốt, phiên bị hủy hay bảng kê bổ sung không. So sánh đối tác mà mỗi bên dùng một phạm vi kiểm đếm khác nhau sẽ tạo kết luận sai, dù công thức tính đúng.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Xe B đến điểm giao là tự chuyển mọi kiện sang C | Dùng trạng thái chuyến thay cho sự kiện nhận; kiện còn trên xe hoặc thiếu vẫn bị ghi là C giữ | Sai: chuyến đến → cả bảng kê đã nhận. Đúng: C xác nhận từng kiện hoặc phạm vi đơn vị chứa theo thỏa thuận; phần chưa nhận có kết quả riêng |
| Nhận một bao nguyên niêm phong là đánh dấu mọi kiện bên trong đã kiểm đếm | Nhầm phạm vi chứng cứ; khi mở bao thiếu hàng không biết sai lệch phát sinh lúc nào | Lưu nhận bao, mã niêm phong và phạm vi kiểm tra; hiển thị “chưa kiểm đếm kiện” cho tới khi có sự kiện kiểm đếm hợp lệ |
| Đếm bốn dòng quét thành bốn kiện dù một mã bị gửi lại | Nhầm thông điệp kỹ thuật với hiện vật; tỷ lệ nhận khớp tăng giả và có thể chuyển quản lý hai lần | Chống gửi lại bằng đối tác + mã sự kiện nguồn; tổng hợp mã kiện duy nhất trong phiên; cùng mã nguồn khác nội dung phải giữ xung đột |
| Lấy bản tin đến sau làm trạng thái đúng nhất | Mạng chậm và đồng hồ thiết bị có thể làm đảo thứ tự; kiện đã giao bị kéo về đang trung chuyển | Lưu hai mốc thời gian, kiểm tra quan hệ bàn giao và lần giao; bản tin cũ hợp lệ chỉ bổ sung lịch sử, bản tin thiếu tiền nhiệm chờ xác minh |
| Có chữ ký nhận một kiện là đóng thành công cả đơn và thu đủ COD đơn | Không liên kết bằng chứng với tập kiện và quy tắc giao một phần; phần chưa giao bị mất dấu hoặc thu sai tiền | Gắn bằng chứng với lần giao và từng kiện; tổng hợp kết quả đơn từ các dòng; dùng phân bổ COD được phê duyệt cho phần giao thực tế |
| Tiền thực thu bằng tiền nộp là kết luận đã thu đủ khách | Chỉ đối soát khâu nộp, bỏ qua nghĩa vụ phải thu; thiếu thu bị che giấu | Hiển thị riêng phải thu − thực thu và thực thu − đã nộp; mở ngoại lệ đúng tầng, không sửa tiền thu gốc hoặc lấy phí chưa duyệt để bù |

## Bài thực hành

Bốn bài dưới đây là các ca độc lập, không cộng dồn mã kiện, sự kiện hoặc tiền giữa các bài. Mọi số tiền là đồng Việt Nam; hàng đều là hàng thương mại thông thường và các thao tác theo dõi đã được cho phép.

### Bài 1 — Đối chiếu tập kiện ở một điểm bàn giao

**Đầu vào:** A là bên nhận hợp lệ gần nhất của K-11, K-12, K-13. H-11 phiên bản 1 dự kiến chuyển ba kiện này từ A sang B. B xác nhận đúng quyền K-11 và K-12; thiết bị gửi lại nguyên sự kiện nhận K-12 với cùng mã nguồn. Không thấy K-13 khi chốt. X-99 ngoài bảng kê xuất hiện tại khu chờ do B phụ trách, chưa rõ nguồn và chưa có phê duyệt nhận vận chuyển. Điểm giao cho phép đóng kèm ngoại lệ, không cho tự nhận hàng ngoài bảng kê.

**Yêu cầu đầu ra:** Lập bảng bốn mã gồm kết quả đối chiếu, bên giữ theo hồ sơ hợp lệ hoặc vị trí thực tế đã biết và việc tiếp theo; viết phương trình kiểm đếm H-11 cùng trạng thái đóng phiên. Nêu cách ghi X-99 mà không làm tăng số kiện dự kiến hoặc số kiện được nhận theo tuyến.

### Bài 2 — Xác minh chuỗi khi đồng bộ muộn và xung đột

**Đầu vào:** J-01 có mốc B nhận hợp lệ lúc 08:00; đơn đã thanh toán, COD 0. Các sự kiện cùng ngày và múi giờ:

| Lúc trung tâm nhận | Lúc xảy ra và nội dung |
|---|---|
| 10:16 | D-12 lúc 10:15: C giao J-01, có bằng chứng giao hợp lệ, nhưng trung tâm chưa có H-12 B → C |
| 10:30 | H-12 lúc 10:00: C chấp nhận J-01 ngoại tuyến; khóa nguồn C/E-12; phiên bản bảng kê, quyền và chứng cứ được xác minh hợp lệ lúc 10:30 |
| 10:31 | Gửi lại C/E-12, cùng toàn bộ nội dung |
| 10:32 | Lại gửi C/E-12 nhưng thay mã kiện thành J-02 |
| 10:40 | B xuất J-01 lúc 09:00, đúng chặng, sự kiện hợp lệ đến muộn |

**Yêu cầu đầu ra:** Viết quyết định xử lý cho cả năm lần nhận dữ liệu, chỉ rõ kết quả nào chờ, được áp dụng, bỏ tác động trùng hoặc giữ xung đột. Nêu trạng thái giao J-01 cuối cùng và bằng chứng/lịch sử cần giữ, không chỉ sắp xếp lại các mốc giờ.

### Bài 3 — Tách giao một phần khỏi thiếu thu và thiếu nộp

**Đầu vào:** O-31 gồm Z-01 và Z-02, cùng W-31, được giao một phần; COD được duyệt lần lượt 120.000 và 280.000. D-31 giao Z-01 hợp lệ, thực thu 120.000; Z-02 giao không thành, thực thu 0. O-32/W-32 có Z-03, phải thu 300.000; D-32 giao Z-03 hợp lệ nhưng chỉ thu 290.000, không có phê duyệt giảm. Cả hai lần thu thuộc kỳ S-31; chỉ có một khoản nộp 400.000 đã ghi có đúng S-31. Không có phí, hoàn tiền hay giao dịch khác.

**Yêu cầu đầu ra:** Tính phải thu của phần đã giao, thực thu, chênh thiếu thu và chênh thiếu nộp. Xác định kết quả O-31, O-32 và hai hồ sơ ngoại lệ cần mở; chỉ ra khoản nào chưa thể quy cho riêng một vận đơn từ dữ kiện hiện có.

### Bài 4 — Thiết kế nghiệm thu khi đổi đối tác sau chốt

**Đầu vào:** H-41 B → C, phiên bản 1 dự kiến R-01 và R-02. C đã nhận hợp lệ R-01; R-02 chưa thấy, H-41 đóng kèm ngoại lệ. Sau đó điều phối đổi kế hoạch giao chặng cuối sang C2; R-01 vẫn nằm ở C, R-02 được tìm thấy tại B. Quy tắc đã phê duyệt yêu cầu bàn giao mới khi đổi bên giữ; cho phép lập phiên bổ sung từ B sang C2 và từ C sang C2. Chỉ người được ủy quyền của C2 được xác nhận nhận. Không có giao người nhận hoặc thu tiền trong ca này.

**Yêu cầu đầu ra:** Đề xuất các phiên bàn giao cần có cùng liên kết lịch sử; viết tối thiểu bốn tiêu chí Given–When–Then kiểm tra đổi kế hoạch, bổ sung kiện thiếu, xác nhận sai quyền và gửi lại sự kiện. Chỉ rõ điều kiện đóng hồ sơ thiếu R-02, dữ liệu chia sẻ cho C2 và nội dung không được sửa ngược ở H-41.

<details>
<summary>Đáp án gợi ý cho bốn bài thực hành</summary>

**Bài 1.**

| Mã | Kết quả | Hồ sơ giữ hàng hoặc vị trí | Việc tiếp theo |
|---|---|---|---|
| K-11 | Chấp nhận tại H-11 | B đã nhận hợp lệ | Chuyển sang công việc chặng của B |
| K-12 | Chấp nhận một lần tại H-11 | B đã nhận hợp lệ | Lưu việc gửi lại, không tạo lần nhận thứ hai |
| K-13 | Chưa thấy khi chốt | A là bên nhận hợp lệ gần nhất; vị trí hiện vật chưa xác minh | Mở hồ sơ thiếu, giao đầu mối truy tìm theo quy tắc điểm giao |
| X-99 | Ngoài bảng kê, chưa chấp nhận vận chuyển | Khu chờ do B phụ trách; nguồn chưa xác minh | Ghi bằng chứng và đầu mối xử lý, chờ quyết định nhận bổ sung hoặc xử lý khác được duyệt |

H-11: **3 dự kiến = 2 nhận + 0 từ chối + 1 chưa thấy + 0 chưa kết luận**; đóng kèm ngoại lệ. X-99 nằm ở danh sách ngoài bảng kê riêng, không vào các nhóm của tập dự kiến. Cách này ghi được vị trí thực tế và trách nhiệm trông giữ tại khu chờ mà không tạo một bàn giao theo tuyến chưa được phép.

**Bài 2.**

| Lúc nhận | Quyết định | Giải thích |
|---|---|---|
| 10:16 | Lưu D-12 chờ kiểm tra chuỗi nhận; giữ bằng chứng giao | Bằng chứng giao không thay thế mốc C nhận từ B còn thiếu tại trung tâm |
| 10:30 | Áp dụng H-12 có hiệu lực 10:00 sau xác minh; đánh giá và áp dụng D-12 đúng một lần | Quan hệ B → C → người nhận đã có đủ chứng cứ; không cần tạo một bàn giao giả vào 10:16 |
| 10:31 | Trả kết quả tương đương C/E-12, không tạo tác động mới | Khóa nguồn và nội dung đều trùng, không có thêm kiện hoặc lần nhận |
| 10:32 | Giữ xung đột, không ghi đè C/E-12 hoặc tự chuyển J-02 | Cùng khóa nguồn nhưng nội dung khác; phải xác minh và đính chính có thẩm quyền nếu cần |
| 10:40 | Bổ sung mốc xuất 09:00 vào lịch sử | Đây là mốc chặng cũ, không phủ định việc C nhận và giao hợp lệ |

Cuối ca J-01 vẫn có kết quả giao hợp lệ trong D-12; xung đột 10:32 là hồ sơ riêng chờ giải quyết, chưa đủ căn cứ hủy sự kiện gốc. Giữ thời điểm xảy ra/tiếp nhận, kết quả kiểm tra H-12, lần áp dụng D-12 và các lần gửi lại để giải thích chuỗi trạng thái.

**Bài 3.** Phải thu phần đã giao = 120.000 + 300.000 = **420.000**; thực thu = 120.000 + 290.000 = **410.000**. Thiếu thu = 420.000 − 410.000 = **10.000** tại Z-03/D-32; thiếu nộp = 410.000 − 400.000 = **10.000** của kỳ S-31. Hai chênh lệch khác tầng, không bù nhau và cũng không ghi cả hai thành một khoản khách còn nợ 20.000.

O-31 giao một phần vì Z-02 chưa giao; 280.000 của Z-02 chưa thuộc nghĩa vụ thu của phần đã giao trong ca này. O-32 có bằng chứng giao hợp lệ nhưng còn ngoại lệ thiếu thu, không được sửa phải thu thành 290.000. Mở hồ sơ thiếu thu gắn D-32 và hồ sơ thiếu nộp gắn S-31; khoản thiếu nộp chưa thể quy riêng W-31 hay W-32 nếu chưa có chứng cứ phân bổ tiền nộp. Không tự chọn một vận đơn để gánh khoản lệch kỳ.

**Bài 4.** Lập H-42 C → C2 cho R-01, liên kết dòng C đã nhận ở H-41; lập H-43 B → C2 cho R-02, liên kết H-41, hồ sơ thiếu và biên bản tìm thấy. Đây là hai tập kiện khác nguồn giữ, không dùng một lần xác nhận chung để che mất điểm xuất phát.

1. **Given** mới đổi kế hoạch sang C2, **When** chưa có xác nhận nhận hợp lệ, **Then** kế hoạch chỉ định C2 nhưng R-01 vẫn do C giữ theo hồ sơ, R-02 vẫn có mốc B nhận gần nhất. Phân công không phải chứng cứ hiện vật.
2. **Given** R-02 đã tìm thấy tại B, **When** C2 nhận đúng quyền, đủ chứng cứ tại H-43, **Then** chuyển quản lý R-02 sang C2; hồ sơ thiếu chỉ đóng khi có biên bản kết luận, liên kết bàn giao bù và phê duyệt theo quy tắc. H-41 vẫn ghi nhận chưa thấy lúc chốt để không viết lại lịch sử.
3. **Given** tài khoản chỉ có quyền theo dõi, **When** tài khoản xác nhận H-42, **Then** không chuyển quản lý R-01; lưu lý do bị từ chối và đầu mối xử lý hàng chờ. Người thao tác sai quyền không được tạo hiệu lực nhận.
4. **Given** C2 đã nhận R-01 tại H-42, **When** gửi lại cùng khóa nguồn và nội dung, **Then** giữ một lần chuyển quản lý và trả kết quả đã có; không tăng số nhận hoặc đóng thêm một phiên khác. Gửi lại không phải bàn giao mới.

Chỉ chia sẻ cho C2 danh sách kiện được phân công, địa điểm nhận, dữ liệu dịch vụ/điểm giao cần thiết và ngoại lệ đang ảnh hưởng nhiệm vụ; giới hạn truy cập theo vai trò. Không chia sẻ cả lịch sử liên hệ hoặc bảng tiền của các đơn không liên quan chỉ vì C2 trở thành đối tác mới.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một vận đơn có hai kiện không đồng nghĩa hai kiện phải có cùng kết quả bàn giao?
2. Nhận hàng có điều kiện do bao bì rách có tự xác định bên phải bồi thường không? Vì sao?
3. Quét cùng mã kiện trong một bàn giao mới sau hoàn hàng có luôn là sự kiện trùng không?
4. Vì sao chỉ sắp xếp theo thời điểm trên thiết bị vẫn chưa đủ để khẳng định chuỗi giữ hàng hợp lệ?
5. “Đóng bảng kê kèm ngoại lệ” khác gì “đã giải quyết xong hồ sơ thiếu hàng”?
6. Một ảnh bằng chứng giao hàng chỉ có mã đơn nhưng thiếu tập kiện và mã lần giao gây khó khăn gì khi giao một phần?

<details>
<summary>Đáp án gợi ý cho sáu câu hỏi tự kiểm tra</summary>

1. **Vận đơn là hồ sơ dịch vụ, kiện là hiện vật được xác nhận.** Một kiện có thể đã được nhận, kiện khác còn thiếu; phải giữ kết quả từng dòng rồi tổng hợp theo quan hệ vận đơn thực tế để không chuyển trách nhiệm cho hàng chưa nhận.
2. **Không.** Nhận giữ hàng và kết luận nguyên nhân hư hỏng là hai quyết định khác nhau. Cần lưu tình trạng, phạm vi kiểm tra, chứng cứ trước/sau và điều tra theo thỏa thuận trước khi kết luận bồi thường.
3. **Không.** Kiện có thể thực sự được nhận lại ở một chu kỳ mới. Cần đối chiếu khóa sự kiện nguồn, phiên bàn giao, loại thao tác và chuỗi hoàn/nhận lại; bỏ mọi lần quét cùng mã sẽ làm mất một lần chuyển giữ hàng có thật.
4. **Đồng hồ có thể sai và dấu thời gian không chứng minh quyền nhận.** Còn phải kiểm tra đúng đối tác, phiên, tập kiện, bằng chứng và tiền nhiệm; nếu không đủ thì giữ chờ, không dựng chuỗi bằng cách sửa giờ cho đẹp.
5. **Đóng bảng kê chốt kết quả đối chiếu của phiên; đóng hồ sơ thiếu cần kết luận xử lý.** Một phiên có thể đóng với dòng chưa thấy trong khi vụ tìm hàng vẫn mở, có người phụ trách và hạn phản hồi riêng.
6. **Không biết ảnh xác nhận những kiện nào và thuộc lần giao nào.** Với đơn nhiều kiện hoặc giao lại, một ảnh chung không đủ để gán giao thành công cho toàn bộ đơn hoặc tính COD phần đã nhận; cần liên kết bằng chứng đúng phạm vi và bổ sung xác minh nếu thiếu.

</details>

## Checklist nghiệm thu

- [ ] Đã mô tả riêng đơn hàng, kiện, vận đơn, lần giao, chuyến và phiên bàn giao; có khóa nối truy ngược được từng đối tượng.
- [ ] Mỗi điểm giao có bên giao/nhận, phạm vi kiểm đếm, người được xác nhận và điều kiện chuyển bên quản lý được phê duyệt.
- [ ] Phiên bản bảng kê đã chốt còn nguyên; các nhóm kết quả của tập dự kiến loại trừ nhau và cộng khớp tổng, hàng ngoài bảng kê thống kê riêng.
- [ ] Ca nhận thiếu chỉ chuyển các kiện được chấp nhận; phần còn lại có hồ sơ, bên giữ theo mốc hợp lệ gần nhất và đầu mối điều tra.
- [ ] Nhận bao niêm phong và kiểm từng kiện hiển thị khác nhau; nhận có điều kiện không xóa ngoại lệ tình trạng hoặc tự kết luận bồi thường.
- [ ] Gửi lại cùng khóa nguồn và nội dung không tăng số kiện/lần chuyển; cùng khóa khác nội dung được giữ xung đột, không ghi đè.
- [ ] Ca giao đến trước mốc nhận được lưu chờ rồi đánh giá lại khi đủ chứng cứ; sự kiện chặng cũ đến muộn không làm lùi kết quả giao hiện tại.
- [ ] Trạng thái lưu ngoại tuyến, gửi lên và được trung tâm chấp nhận được phân biệt; danh sách dòng bị chặn có người xử lý hàng thực tế.
- [ ] Bằng chứng giao gắn đúng kiện và lần giao; giao một phần dùng quy tắc cho phép và phân bổ COD đã duyệt, không chia đều tùy ý.
- [ ] Báo cáo COD tách phải thu, thực thu, đã ghi có và phân bổ; phép thử thiếu thu nhưng nộp đủ số thực thu vẫn giữ ngoại lệ thiếu thu.
- [ ] Đổi kế hoạch đối tác không tự đổi bên giữ; bàn giao bù hoặc đính chính sau chốt liên kết hồ sơ cũ và bảo toàn bằng chứng gốc.
- [ ] Dữ liệu chia sẻ cho từng đối tác giới hạn theo nhiệm vụ và quyền; ca xác nhận sai quyền không chuyển hàng hoặc lộ hồ sơ không liên quan.

## Kết luận

Bàn giao tốt tạo được một chuỗi có thể đối chiếu: dự kiến chuyển gì, hiện vật nào đã có mặt, bên nào chấp nhận, chấp nhận trong điều kiện nào, bằng chứng ở đâu và phần sai lệch đang do ai xử lý.

Trong phân tích nghiệp vụ logistics, cần giữ bốn nguyên tắc: quyết định theo từng đối tượng vật lý; tách kế hoạch khỏi bàn giao thực tế; xử lý sự kiện theo chứng cứ và quan hệ nghiệp vụ thay vì thứ tự bản tin đến; đối soát hàng và tiền bằng hai chuỗi liên kết nhưng độc lập. Khi những nguyên tắc này rõ, hệ thống mới không biến một lần quét thành lời khẳng định sai về cả lô hàng, cả đơn hàng hoặc toàn bộ COD.

## Tài liệu tham khảo

1. [GS1 — EPCIS](https://www.gs1.org/standards/epcis): Tra mô hình chia sẻ sự kiện giữa doanh nghiệp, ngữ cảnh thời gian, địa điểm và bước nghiệp vụ để mô tả bằng chứng xuyên các điểm bàn giao. Chuẩn sự kiện không tự quyết định bên chịu bồi thường hoặc chính sách COD.
2. [GS1 — Serial Shipping Container Code (SSCC)](https://www.gs1.org/standards/id-keys/sscc): Tra cách định danh đơn vị logistics phục vụ vận chuyển và phân phối; dùng để phân biệt mã bao/pallet với mã kiện và phạm vi kiểm đếm thực tế.
3. [UNECE — UN/CEFACT](https://unece.org/trade/uncefact): Từ cổng chính thức, tra thư mục thông điệp UN/EDIFACT **RECADV — Receiving advice message** để tham khảo cấu trúc thông báo nhận hàng và sai lệch. Việc ánh xạ thông điệp vào điều kiện nhận, ngoại lệ và đóng phiên phải được các đối tác thống nhất.
