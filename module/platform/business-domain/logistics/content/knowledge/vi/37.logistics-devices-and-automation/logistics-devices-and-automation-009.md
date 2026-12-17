# Vận hành thủ công có kiểm soát khi thiết bị hoặc dây chuyền dừng

> **Trọng tâm bài học:** Đặc tả luồng logistics dự phòng đã được phê duyệt để vẫn truy được từng kiện, người chịu trách nhiệm, bằng chứng bàn giao và COD khi ghi nhận tự động bị gián đoạn. **Nguyên tắc cốt lõi:** Chỉ tiếp tục nghiệp vụ đủ điều kiện trong luồng thủ công riêng, tách khỏi thiết bị đã dừng; dữ liệu gửi lại hoặc đến muộn không được tạo thêm bàn giao, làm lùi trạng thái hay che mất chênh lệch tiền.

## Mục tiêu học tập

- Phân biệt phạm vi phê duyệt luồng dự phòng, điều kiện cho phép giao dịch logistics và điều kiện chấp nhận dữ liệu nhập bù.
- Thiết kế hồ sơ phiên và sự kiện thủ công đủ liên kết đơn hàng, kiện hàng, vận đơn, lần giao, người giữ hàng và chứng từ.
- Kiểm chứng quy tắc xử lý quét trùng, gửi lại khi mất kết nối, sự kiện sai thứ tự và sửa sai có dấu vết.
- Tính cân bằng hàng theo danh tính kiện và chênh lệch COD khi giao một phần, giao không thành công hoặc nộp thiếu tiền.
- Viết tiêu chí nghiệm thu cho chuyển chế độ, đối soát và bàn giao ngoại lệ mà không vượt phạm vi luồng riêng đã được duyệt.

Một dây chuyền chia chọn ngừng hoạt động có thể làm gián đoạn việc đọc mã, cập nhật vị trí kiện và lập bảng kê bàn giao. Áp lực thường gặp là tiếp tục xuất hàng bằng bảng tính hoặc giấy, rồi nhập bù sau. Nếu không có ranh giới rõ ràng, doanh nghiệp có thể giao đúng hàng nhưng mất dấu người đang giữ kiện, ghi nhận xuất kho hai lần hoặc thu hộ không khớp với kết quả giao.

Vận hành thủ công có kiểm soát là **một chế độ nghiệp vụ dự phòng được phê duyệt**, không phải quyền tự bỏ qua bước kiểm soát khi hệ thống chậm. Chế độ này phải bảo toàn bốn điều: định danh kiện, trách nhiệm giữ hàng, bằng chứng chuyển trạng thái và số tiền cần đối soát. Năng suất có thể thấp hơn, nhưng không được lấy việc thiếu dữ liệu làm lý do để xác nhận một kết quả chưa xảy ra.

Bài học chỉ xét hàng thông thường, không nguy hiểm và một luồng thủ công riêng đã được phê duyệt, tách khỏi thiết bị hoặc dây chuyền đã dừng. Việc xác nhận điều kiện an toàn và cho phép sử dụng khu vực thuộc người có thẩm quyền của đơn vị. Bài học không hướng dẫn dừng máy, sửa chữa, lấy hàng trong máy, can thiệp cơ cấu, vô hiệu hóa bảo vệ hay thực hiện thao tác bốc xếp. Nếu không có luồng thủ công đáp ứng điều kiện đã phê duyệt, quyết định nghiệp vụ là giữ hàng và thông báo ảnh hưởng, không tự tạo một cách làm thay thế.

## 1. Xác định đúng vấn đề cần duy trì

Trong phân tích nghiệp vụ logistics, câu hỏi không chỉ là “thiết bị nào hỏng?” mà là “bằng chứng nghiệp vụ nào đang mất và giao dịch nào còn được phép thực hiện?”. Cùng một sự cố thiết bị có thể ảnh hưởng rất khác nhau đến trách nhiệm hàng hóa và tiền thu hộ.

| Điểm bị gián đoạn | Ảnh hưởng cần phân tích | Nguyên tắc của luồng dự phòng |
|---|---|---|
| Máy đọc mã không gửi được sự kiện | Chưa biết kiện đã được nhận vào bước nào | Chỉ ghi nhận bằng phương thức định danh và xác nhận thay thế đã được duyệt; không suy ra từ việc kiện nằm gần khu vực |
| Mất kết nối với hệ thống kho | Chưa xác nhận được giao dịch đã ghi nhận hay chưa | Phân biệt sự kiện chưa gửi, đã gửi nhưng chưa nhận phản hồi và đã được chấp nhận; không thực hiện lại một bàn giao chỉ vì màn hình chưa cập nhật |
| Không in được nhãn | Có nguy cơ tách kiện khỏi định danh | Chỉ tiếp tục nếu có cách duy trì định danh hợp lệ đã phê duyệt; không tự cấp lại mã để “cho chạy được” |
| Không có số đo cần thiết để tính dịch vụ | Không đủ cơ sở áp dụng giá hoặc tuyến | Giữ bước phụ thuộc số đo, hoặc dùng nguồn đo thay thế được chấp nhận; không ước lượng thành số liệu đã xác nhận |
| Dây chuyền không thực hiện được bước chia chọn | Luồng kiện và bảng kê giao nhận không còn cập nhật đồng bộ | Chỉ chuyển sang phạm vi công việc thủ công riêng được duyệt, với năng lực tiếp nhận và trách nhiệm rõ ràng |
| Ứng dụng giao hàng không đồng bộ | Bằng chứng giao hàng và tiền thu có thể đến muộn | Lưu bằng chứng tại nguồn theo chính sách, theo dõi chờ đồng bộ và không tự coi là đã thất bại hay đã thành công |

“Có thể ghi bằng giấy” không đồng nghĩa “có thể tiếp tục xuất hàng”. Ví dụ, nếu định danh kiện chưa xác minh hoặc chưa có người nhận trách nhiệm, bảng giấy cũng không đủ điều kiện cho bàn giao. Ngược lại, một sự kiện đã xảy ra và có đủ bằng chứng nhưng chưa vào hệ thống cần được quản lý như giao dịch chờ ghi nhận, không phải yêu cầu nhân viên làm lại sự kiện vật lý.

### Phạm vi cần chốt trước khi kích hoạt

Quyết định phải nêu rõ kho hoặc điểm khai thác, khu vực thủ công được phép dùng, loại hàng, công đoạn được tiếp tục, thời hạn áp dụng, người có quyền duyệt và các điều kiện phải giữ hàng. Những yêu cầu đặc thù như hàng nguy hiểm, chuỗi lạnh hoặc hàng có điều kiện bảo quản riêng nằm ngoài ví dụ này; không tự áp dụng quy trình cho các nhóm đó.

Cần phân biệt ba quyết định:

- **Cho phép vận hành khu vực:** do đầu mối có thẩm quyền xác nhận theo quy trình của đơn vị.
- **Cho phép một giao dịch logistics:** kiện có đúng mã, đúng phạm vi, đủ chứng từ và có người nhận trách nhiệm hay không.
- **Cho phép ghi nhận vào hệ thống:** dữ liệu có hợp lệ, có bị trùng và có phù hợp với chuỗi sự kiện đã biết hay không.

Một quyết định không thay thế hai quyết định còn lại.

## 2. Giữ riêng đơn hàng, kiện hàng, vận đơn và lần giao

Khi thiết bị dừng, nhân viên thường dùng một mã quen thuộc cho mọi việc. Đây là nguồn gốc của nhiều lỗi nhập bù: quét một kiện nhưng hệ thống đóng cả đơn, hoặc nhập một lần giao không thành công rồi coi vận đơn đã hoàn tất hoàn hàng.

| Đối tượng | Ý nghĩa trong luồng dự phòng | Ví dụ điều cần tránh |
|---|---|---|
| Đơn hàng | Yêu cầu thương mại, có thể được thực hiện bằng nhiều kiện | Đánh dấu toàn bộ đơn hoàn thành khi mới giao một kiện |
| Kiện hàng | Đơn vị vật lý cần định danh, theo dõi vị trí và trách nhiệm | Nhân bản kiện khi in lại nhãn hoặc ghi lại một mã đã có |
| Vận đơn | Hồ sơ vận chuyển liên kết hàng, dịch vụ và các bên theo mô hình doanh nghiệp | Cho rằng mỗi doanh nghiệp đều có quan hệ một vận đơn bằng một kiện |
| Lần giao | Một lần thực hiện giao nhận với thời điểm, kết quả, lý do và bằng chứng riêng | Ghi đè lần giao thất bại bằng lần giao sau và làm mất lịch sử |
| Sự kiện bàn giao | Một thay đổi trách nhiệm giữ một hoặc nhiều kiện | Tạo hai lần xuất kho từ một bàn giao được cả giấy và máy quét ghi nhận |
| Giao dịch thu hoặc nộp COD | Sự kiện tiền liên quan đến hàng đã giao theo điều kiện dịch vụ | Coi tiền đã nộp về quỹ là toàn bộ tiền khách đã trả |

Quan hệ giữa đơn, kiện và vận đơn phải lấy theo mô hình thực tế. Trong ví dụ của bài học, một vận đơn có thể liên kết nhiều kiện. Đây là giả định của ví dụ, không phải quy tắc chung của ngành.

Đối với từng kiện, cần trả lời được:

1. Định danh chính xác của kiện là gì, thuộc vận đơn và đơn hàng nào?
2. Trạng thái nghiệp vụ cuối đã xác nhận là gì?
3. Ai đang chịu trách nhiệm giữ kiện, tại địa điểm hoặc chặng nào?
4. Sự kiện và chứng từ nào chứng minh thay đổi gần nhất?
5. Có giao dịch nào đã xảy ra nhưng đang chờ gửi, chờ xác nhận hoặc đang tranh chấp không?

Trạng thái đơn là kết quả tổng hợp theo chính sách thực hiện đơn; không nên được cập nhật trực tiếp chỉ vì một dòng thủ công nói “đã giao”.

## 3. Thiết kế chế độ dự phòng như một phiên có điểm bắt đầu và kết thúc

Mỗi đợt vận hành thủ công cần có mã phiên, chẳng hạn `DP-KHO-A-001`. Mã này giúp gắn các bảng kê, sự kiện và chênh lệch với đúng phạm vi sự cố. Không nên gom nhiều đợt dừng độc lập vào một bảng “hàng nhập bù” không có ranh giới.

### Hồ sơ kích hoạt tối thiểu

- Người phê duyệt và thời điểm hiệu lực.
- Phạm vi được tiếp tục, các bước phải giữ lại và điều kiện ngừng tiếp nhận thêm.
- Tham chiếu xác nhận đủ điều kiện dùng luồng thủ công riêng.
- Mốc chốt dữ liệu: giao dịch cuối đã xác nhận, các kiện đang nằm giữa hai bước và các thông điệp chưa rõ kết quả.
- Danh sách hàng trong phạm vi cùng nơi đang giữ, người chịu trách nhiệm và chứng từ đang có.
- Phương thức ghi nhận, người cấp và quản lý số chứng từ, nơi giữ bằng chứng.
- Khả năng tiếp nhận của công đoạn sau và cách thông báo cho các bên bị ảnh hưởng.
- Người đối soát, người duyệt ngoại lệ và điều kiện kết thúc phiên.

Mốc chốt không chỉ là một giờ trên đồng hồ. Nếu hệ thống ghi nhận theo số thứ tự giao dịch hoặc mã sự kiện, cần lưu tham chiếu đó để phân biệt dữ liệu trước và sau khi chuyển chế độ. Những kiện chưa xác định được ở phía nào của mốc chốt phải vào danh sách cần xác minh, không tự đưa vào cả hai phía.

### Phân công trách nhiệm

| Vai trò nghiệp vụ | Trách nhiệm chính | Không được mặc nhiên làm thay |
|---|---|---|
| Điều phối phiên dự phòng | Giữ phạm vi, điều tiết tiếp nhận, thông báo và trình phê duyệt | Tự hợp thức hóa mọi chênh lệch để đóng phiên |
| Người giao và người nhận hàng | Xác nhận danh sách kiện và thời điểm chuyển trách nhiệm | Xác nhận thay người chưa nhận được hàng |
| Người ghi nhận | Lập sự kiện và liên kết bằng chứng theo mã được quản lý | Sửa âm thầm số lượng hoặc mã kiện sau khi hai bên đã xác nhận |
| Người đối soát dữ liệu | Kiểm tra trùng, thiếu, sai trình tự và dữ liệu chờ đồng bộ | Coi mọi dòng nhập thành công là mọi giao dịch đều đúng |
| Đầu mối COD | Đối chiếu tiền phải thu, đã thu, đã nộp và chứng từ | Dùng khoản chênh để điều chỉnh kết quả giao hàng |
| Người duyệt ngoại lệ | Quyết định cách xử lý theo thẩm quyền và giữ dấu vết | Xóa lịch sử cũ để làm số liệu hết lệch |

Với đơn vị nhỏ, một người có thể kiêm một số vai trò theo chính sách. Tuy nhiên, không được làm mất xác nhận hai phía của bàn giao hoặc bước duyệt độc lập mà chính sách tài chính yêu cầu.

## 4. Bằng chứng tối thiểu để một giao dịch thủ công có thể đối soát

Dữ liệu dự phòng cần đủ để tái dựng việc đã xảy ra, không phải sao chép toàn bộ màn hình nghiệp vụ. Một sổ ghi dài nhưng không có mã sự kiện hoặc người nhận trách nhiệm vẫn có thể không đối soát được.

### Cấu trúc sự kiện đề xuất

| Nhóm dữ liệu | Trường điển hình | Mục đích |
|---|---|---|
| Định danh | Mã phiên, mã sự kiện ổn định, mã kiện, mã vận đơn, mã đơn liên quan | Liên kết đúng đối tượng và phát hiện gửi lại |
| Loại nghiệp vụ | Nhận hàng, bàn giao, giao thành công, giao không thành công, nhận hoàn | Phân biệt quan sát mã với thay đổi trách nhiệm hoặc kết quả giao |
| Trách nhiệm | Bên giao, bên nhận, người ghi, địa điểm hoặc chặng có ý nghĩa nghiệp vụ | Xác định ai giữ hàng sau sự kiện |
| Thời gian | Thời điểm xảy ra, thời điểm ghi, thời điểm hệ thống nhận, múi giờ | Phân biệt đến muộn với thực hiện sai thứ tự |
| Trạng thái và lý do | Kết quả đề nghị ghi nhận, mã lý do, liên kết lần giao | Không dùng một ghi chú tự do để đóng mọi ngoại lệ |
| Chứng từ | Mã bảng kê, số dòng, tham chiếu xác nhận bàn giao hoặc bằng chứng giao hàng | Có thể kiểm tra nguồn khi phát sinh tranh chấp |
| COD | Số tiền phải thu áp dụng cho lần giao, số thực thu, phương thức và chứng từ | Không suy ra số tiền từ một trạng thái “thành công” chung |
| Kiểm soát đồng bộ | Chưa gửi, đã gửi, được chấp nhận, bị từ chối hoặc cần xác minh | Theo dõi công việc nhập bù mà không đổi sự thật vật lý |
| Sửa sai | Tham chiếu sự kiện gốc, lý do, người đề nghị và người duyệt | Bảo toàn lịch sử sửa đổi |

Mã sự kiện phải được tạo và giữ ổn định từ nguồn ghi nhận theo cơ chế đã thống nhất. Gửi lại cùng sự kiện phải giữ nguyên mã. Nếu mỗi lần gửi lại lại cấp mã mới, hệ thống không còn phân biệt được một giao dịch truyền nhiều lần với nhiều giao dịch thực sự khác nhau.

Bảng kê có thể chứa nhiều kiện, nhưng phải có danh sách mã kiện cụ thể. Hai dòng cùng một mã không phải hai kiện. Một bảng kê ghi “10 kiện” mà chỉ có 9 mã duy nhất không đủ điều kiện xác nhận bàn giao đủ 10 kiện.

### Kiểm soát giấy, bảng tính và nhãn thay thế

- Chứng từ phải có số quản lý, người lập, phiên áp dụng và cách nhận biết bản đang có hiệu lực.
- Dòng hủy hoặc sửa phải để lại dấu vết và lý do; không xóa dòng rồi tái sử dụng số cũ cho kiện khác.
- Nếu nhập lại từ giấy, cần giữ liên kết giữa dòng nhập và chứng từ gốc. Người kiểm tra phải tìm được đúng nguồn.
- In lại nhãn không tạo thêm một kiện. Nếu có mã tạm được phê duyệt, phải quản lý ánh xạ một cách rõ ràng và kiểm tra xung đột trước khi dùng.
- Trường hợp chưa xác định được mã không được “ghép gần đúng” vào đơn có tên người nhận giống nhau. Giữ ở diện chờ xác minh với hồ sơ riêng theo quy trình.
- Chỉ ghi và cho truy cập thông tin cá nhân cần thiết. Bằng chứng giao hàng, chữ ký và thông tin thu hộ cần được lưu, phân quyền và giữ trong thời hạn theo chính sách; không phát tán qua bảng tính công khai hoặc nhóm trao đổi rộng.

Một ảnh chụp màn hình “đã gửi” chỉ chứng minh thao tác gửi, không mặc nhiên chứng minh hệ thống đã chấp nhận. Tương tự, nhật ký quét mã chứng minh việc đọc được mã tại một nguồn; nó chỉ được dùng làm bằng chứng bàn giao nếu quy tắc nghiệp vụ yêu cầu và ghi nhận đủ bên nhận trách nhiệm.

## 5. Luồng nghiệp vụ từ tiếp nhận đến kết thúc bàn giao

Luồng sau là trình tự kiểm soát dữ liệu và trách nhiệm, không phải hướng dẫn thao tác với thiết bị hoặc xử lý hàng trong dây chuyền.

### Bước 1: Xác lập danh sách nền

Chốt danh sách kiện dự kiến trong phạm vi, trạng thái đã xác nhận và người đang giữ. Phân riêng các giao dịch có kết quả chưa rõ, chẳng hạn yêu cầu xuất kho đã gửi nhưng chưa có phản hồi.

Danh sách nền không tự chứng minh số hàng thực có. Kết quả xác nhận hàng theo quy trình đã duyệt phải được đối chiếu với danh sách này. Mọi chênh lệch có chủ trì xác minh và không bị giấu bằng cách sửa danh sách dự kiến cho bằng số thực tế.

### Bước 2: Kiểm tra điều kiện đưa kiện vào luồng thủ công

Kiện chỉ được đưa vào phạm vi khi định danh xác thực, thuộc loại và công đoạn được cho phép, không có xung đột giữ hàng, và công đoạn sau đã có khả năng tiếp nhận. Trường hợp thiếu chứng từ hoặc còn trạng thái nghi vấn cần đi vào danh sách ngoại lệ.

Không lấy thời gian chờ lâu làm điều kiện tự bỏ kiểm tra. Nếu sắp hết năng lực ghi nhận hoặc tiếp nhận của công đoạn sau, điều phối phải hạn chế hoặc ngừng tiếp nhận thêm theo ngưỡng đã phê duyệt.

### Bước 3: Lập giao dịch và xác nhận trách nhiệm

Lập bảng kê hoặc sự kiện có danh sách kiện duy nhất. Người giao và người nhận xác nhận phần thực tế được bàn giao, không xác nhận cả danh sách dự kiến khi mới nhận một phần.

Nếu dự kiến bàn giao 20 kiện nhưng chỉ 18 kiện đủ điều kiện và được bên nhận xác nhận, giao dịch hoàn tất chỉ gồm 18 kiện đó. Hai kiện còn lại phải có người giữ và lý do riêng; không được dùng ghi chú “thiếu 2” trên bảng kê 20 kiện để hệ thống tự xuất cả 20.

### Bước 4: Ghi nhận giao nhận bên ngoài khi thuộc phạm vi được phép

Nếu phiên dự phòng cho phép tiếp tục chặng giao khách, từng lần giao phải có kết quả và bằng chứng tương ứng. Giao không thành công không đồng nghĩa hàng đã về kho. Sau lần giao đó, người đang giữ kiện vẫn phải được xác định cho đến một bàn giao tiếp theo.

Giao một phần chỉ hợp lệ khi dịch vụ và thỏa thuận cho phép, người nhận chấp nhận phần được giao và có quy tắc xác định COD của phần đó. Nếu chưa có quy tắc này, không tự chia tiền theo tỷ lệ số kiện hoặc khối lượng để cho phép giao.

### Bước 5: Ghi nhận chờ đồng bộ và đối chiếu trong phiên

Mỗi sự kiện phải có trạng thái ghi nhận. Người điều phối cần thấy số kiện đang chờ bàn giao, đã bàn giao, đang có tranh chấp và số sự kiện chưa vào hệ thống. Việc này cho phép phát hiện thiếu bằng chứng ngay trong phiên thay vì chờ đến cuối ca.

Các đối tác nhận bảng kê cần được biết đâu là dữ liệu đã xác nhận và đâu là dữ liệu dự kiến. Một thông báo trạng thái cho khách không được biến “đã lập bảng kê” thành “đã giao cho đơn vị vận chuyển”.

## 6. Đồng bộ lại mà không tạo thêm hàng hoặc làm lùi trạng thái

Khôi phục kết nối hoặc nhận được tín hiệu thiết bị sẵn sàng không đủ để kết thúc chế độ thủ công. Cần chuyển giao cả dữ liệu, chứng từ và trách nhiệm đang mở. Việc đưa thiết bị hoặc dây chuyền hoạt động trở lại thuộc quy trình của đầu mối có thẩm quyền, không nằm trong logic nhập bù.

Một cách tổ chức kiểm soát là:

```mermaid
flowchart TD
    A["Nguồn ghi nhận thủ công"] --> B["Tiếp nhận và kiểm tra cấu trúc dữ liệu"]
    B --> C{"Đúng mã kiện, chứng từ và phạm vi phiên?"}
    C -->|Không| H["Lập ngoại lệ và giao người xác minh"]
    C -->|Có| D{"Kết quả đối chiếu mã sự kiện?"}
    D -->|Cùng mã và cùng nội dung| E["Trả kết quả cũ, không tạo giao dịch mới"]
    D -->|Cùng mã nhưng khác nội dung| H
    D -->|Sự kiện mới| F{"Đủ bằng chứng và chuỗi trách nhiệm?"}
    F -->|Chưa đủ hoặc nghi trùng nghiệp vụ| H
    F -->|Đủ| G["Chấp nhận sự kiện hợp lệ"]
    G --> I["Tính lại trạng thái, người giữ và COD"]
    I --> J["Đối soát hàng, tiền và hồ sơ còn mở"]
    E --> J
    H --> J
```

Nhánh ngoại lệ là kết quả kiểm soát dữ liệu, không phải chỉ dẫn thực hiện lại bàn giao. Khi bổ sung đủ bằng chứng, người đối soát đưa hồ sơ về bước đối chiếu theo quy tắc được duyệt; không tự chấp nhận chỉ vì đã chờ lâu.

### Chống trùng ở hai tầng

**Tầng sự kiện:** cùng một mã sự kiện được gửi lại không được tạo thêm kết quả. Hệ thống trả lại kết quả xử lý trước đó hoặc kết quả tương đương, đồng thời vẫn có thể lưu nhật ký những lần truyền.

**Tầng nghiệp vụ:** hai mã sự kiện khác nhau có thể cùng mô tả một bàn giao do một bên nhập giấy, một bên tải nhật ký máy quét. Cần đối chiếu mã bảng kê, dòng kiện, loại nghiệp vụ, bên giao, bên nhận và tham chiếu nguồn. Trường hợp nghi trùng phải được phân loại để kiểm tra, không tự coi là hai bàn giao hoặc tự xóa một dòng chỉ vì gần thời gian nhau.

Quét cùng một mã hai lần cũng không phải luôn trùng nghiệp vụ. Một kiện có thể được quét tại bước xuất kho rồi tại bước nhận ở điểm trung chuyển; đó là hai sự kiện hợp lệ khi khác công đoạn và có chuỗi trách nhiệm phù hợp.

### Phân biệt thứ tự xảy ra và thứ tự nhận dữ liệu

Sự kiện giao thành công có thể tới máy chủ trước sự kiện bàn giao cho nhân viên giao hàng. Khi bản bàn giao đến muộn, không được ghi đè trạng thái cuối thành “đang giao”. Tuy nhiên, cũng không được chấp nhận mọi sự kiện đến muộn chỉ dựa trên thời gian do thiết bị tự ghi.

Quy tắc cần xét:

- Mã kiện và mã lần giao có khớp không?
- Quan hệ trước sau có chứng từ hoặc tham chiếu sự kiện đủ tin cậy không?
- Có mâu thuẫn người giữ hàng trong cùng giai đoạn không?
- Đồng hồ nguồn có sai lệch hoặc thiếu múi giờ không?
- Có trạng thái giữ hàng, hủy hoặc đổi định danh làm sự kiện không còn hợp lệ không?

Sự kiện chưa đủ điều kiện có thể được giữ ở diện chờ đối chiếu. Khi bổ sung được bằng chứng, hệ thống đánh giá lại chuỗi. Không cần ép mọi dữ liệu vào trạng thái cuối ngay trong lần nhập đầu tiên.

### Sửa sai không phải xóa lịch sử

Nếu ghi nhầm giao thành công cho kiện B thay vì kiện A, phải có yêu cầu sửa liên kết với sự kiện sai, bằng chứng đúng và người duyệt theo thẩm quyền. Kết quả sửa phải cập nhật đúng từng kiện và các đối tượng phụ thuộc, kể cả tổng hợp đơn, đối soát COD và thông tin đã gửi ra ngoài.

Không chỉ đổi chữ “B” thành “A” trong dòng cũ rồi bỏ qua việc trạng thái B đã tác động tới khách hàng hoặc sổ tiền. Các sự kiện hủy hiệu lực, thay thế hoặc điều chỉnh được thiết kế theo mô hình của hệ thống, nhưng phải giữ được ai sửa, sửa gì và vì sao.

## 7. Ví dụ hoàn chỉnh: giao một phần, dữ liệu đến muộn và lệch COD

Dưới đây là tình huống giả định để phân tích nghiệp vụ, không phải bộ dữ liệu vận hành thực. Mọi số tiền dùng đơn vị đồng Việt Nam.

### Dữ kiện ban đầu

Một kho có luồng thủ công riêng đã được phê duyệt cho hàng thông thường. Thiết bị và dây chuyền liên quan đang dừng; đầu mối có thẩm quyền đã xác nhận điều kiện dùng luồng dự phòng. Phiên `DP-KHO-A-001` bắt đầu lúc 09:00, và các giờ trong ví dụ cùng ngày, cùng múi giờ.

Tại mốc chốt, danh sách và trách nhiệm giữ hàng đã xác nhận như sau:

| Đơn | Vận đơn | Kiện | COD được phân bổ theo quy tắc đã duyệt | Tình trạng đầu phiên |
|---|---|---|---:|---|
| DH-4101 | VD-4101 | K-4101-A | 400.000 | Chờ xuất, kho đang giữ |
| DH-4101 | VD-4101 | K-4101-B | 200.000 | Chờ xuất, kho đang giữ |
| DH-4102 | VD-4102 | K-4102-C | 150.000 | Chờ xuất, kho đang giữ |

Trong riêng ví dụ này, `VD-4101` cho phép giao theo từng kiện và COD của A, B đã được xác định trước. Tổng COD của `DH-4101` là 600.000, nhưng không được thu toàn bộ khi mới giao A. Kiện C còn cần xác minh nhãn với hồ sơ vận chuyển nên được giữ ngoài danh sách bàn giao; không tự gán lại mã để tiếp tục.

### Nhật ký phát sinh

| Mã sự kiện | Xảy ra | Hệ thống nhận | Nội dung và bằng chứng |
|---|---|---|---|
| E-101 | 09:08 | 10:30 | Kho bàn giao A và B cho nhân viên giao nhận theo bảng kê BK-17; đủ xác nhận hai phía |
| E-102 | 10:05 | 10:15 | Lần giao LG-01: A giao thành công, có bằng chứng giao hàng và ghi nhận thực thu COD 400.000 |
| E-103 | 10:07 | 10:16 | Cũng đợt giao này, B không giao được vì người nhận chưa nhận phần B; kết quả của B ghi riêng, thực thu 0 |
| E-102 gửi lại | 10:05 | 10:18 | Cùng mã E-102, cùng nội dung, do nguồn chưa nhận được phản hồi lần trước |
| E-104 | 11:00 | 11:02 | B được bàn giao lại cho kho, có bảng kê nhận hoàn và xác nhận hai phía |
| E-105 | 11:15 | 11:16 | Nhân viên nộp tiền; chứng từ và kiểm đếm xác nhận kho/quỹ thực nhận 390.000 |

Trong ví dụ, “lần giao LG-01” là đợt giao có kết quả theo từng kiện, không phải một trạng thái duy nhất áp cho cả vận đơn. Doanh nghiệp có mô hình mỗi kiện có mã lần giao riêng có thể biểu diễn khác, nhưng vẫn phải giữ được hai kết quả tách biệt.

### Cách đọc đúng chuỗi sự kiện

Khi E-102 đến trước E-101, hệ thống tiếp nhận bằng chứng giao A nhưng chưa đủ chuỗi bàn giao để tự chốt toàn bộ trách nhiệm. Bản ghi được đánh dấu chờ liên kết chuỗi theo quy tắc của ví dụ. E-103 được xử lý tương tự đối với B. Người vận hành không yêu cầu giao lại A vì chưa thấy xuất kho trên màn hình.

Khi E-101 tới lúc 10:30, người đối soát xác nhận cùng bảng kê và đúng hai mã kiện. Chuỗi được hoàn thiện theo thời điểm xảy ra. Trạng thái A sau đó là giao thành công, không lùi về đang giao vì sự kiện bàn giao được nhận sau.

Lần gửi E-102 lúc 10:18 không tạo thêm lần giao, không thêm một kiện thành công và không cộng thêm 400.000 COD. Nếu lần gửi lại mang cùng mã nhưng số tiền hoặc mã kiện khác, đó là xung đột cần xử lý, không phải cập nhật tùy ý theo bản đến sau.

E-103 không làm B tự xuất hiện lại trong tồn kho. Trước E-104, B vẫn do nhân viên giao nhận giữ. Chỉ sau bàn giao E-104, trách nhiệm mới quay lại kho. “Đã nhận lại B” cũng không tự đồng nghĩa đơn hàng đã bị hủy hoặc đã hoàn tất hoàn cho người gửi.

### Đối soát hàng tại 11:20

Trong phạm vi ba kiện của phiên, không có nghiệp vụ nhận thêm hoặc xuất thêm nào khác:

- A: một kiện đã giao khách, có bằng chứng.
- B: một kiện kho đã nhận lại, chờ quyết định xử lý tiếp theo.
- C: một kiện vẫn do kho giữ, chờ xác minh định danh.
- Không có kiện nào còn do nhân viên giao nhận giữ trong phạm vi này.

Có thể kiểm tra cân bằng:

```text
3 kiện đầu phiên
= 1 kiện đã giao khách
+ 2 kiện kho đang giữ
+ 0 kiện còn trên chặng giao nhận
```

Đây là kiểm tra số lượng có đối chiếu danh tính, không chỉ là phép cộng. Nếu danh sách kho có B hai lần và thiếu C, tổng vẫn là 2 nhưng kiểm soát đã thất bại.

`DH-4101` được thể hiện là giao một phần theo chính sách ví dụ: A đã giao, B chưa giao và đã được kho nhận lại. Không đặt đơn ở trạng thái hoàn tất toàn bộ. `DH-4102` vẫn chờ xử lý C, không bị tác động bởi kết quả của đơn khác trong cùng phiên.

### Đối soát COD tại 11:20

| Chỉ tiêu | Số tiền | Diễn giải |
|---|---:|---|
| COD gắn với phần A đã giao | 400.000 | Nghĩa vụ thu của kết quả giao đã chấp nhận |
| Thực thu đã có bằng chứng | 400.000 | Theo E-102, chỉ tính một lần |
| Tiền đã nộp được xác nhận | 390.000 | Theo E-105 |
| Chênh lệch cần xác minh | 10.000 | Thực thu ghi nhận trừ tiền đã nộp |
| COD của B chưa giao | 200.000 | Không trở thành tiền đã thu |

Chênh 10.000 là hồ sơ đối soát tiền đang mở, chưa phải kết luận cá nhân nào làm mất tiền. Không tự giảm COD của A xuống 390.000, không biến chênh lệch thành phí vận chuyển và không đổi A thành giao thất bại để hai bảng bằng nhau. Nghĩa vụ với người gửi và cách xử lý chênh lệch phải theo hợp đồng, chính sách tài chính và thẩm quyền duyệt.

Phần 200.000 của B vẫn gắn với hàng chưa giao theo chính sách của ví dụ. Việc giao lại, hủy phần còn lại hoặc hoàn hàng sẽ tạo quyết định và sự kiện sau; không tự suy ra từ E-103.

### Sản phẩm mẫu bàn giao cho vận hành và đội hệ thống

Bảng dưới là kết quả đối soát tại 11:20, đi cùng các chứng từ đã nêu, không thay thế chứng từ gốc. Trong ví dụ, điều phối giao đầu mối kho phụ trách hồ sơ C và đầu mối COD phụ trách hồ sơ chênh tiền; hạn xử lý lấy theo chính sách của đơn vị.

| Đối tượng/hồ sơ | Kết quả được công bố | Căn cứ và việc còn mở |
|---|---|---|
| K-4101-A / LG-01 | Giao thành công; thực thu 400.000; chỉ một kết quả nghiệp vụ | E-101 nối chuỗi với E-102 và POD; lần gửi lại không tăng số thu |
| K-4101-B / LG-01 | Không giao được; hiện kho giữ; chưa hoàn tất hoàn cho người gửi | E-103 là kết quả giao; E-104 mới chuyển trách nhiệm về kho; chờ quyết định xử lý tiếp |
| K-4102-C | Kho giữ; không xuất theo BK-17 | Hồ sơ định danh chưa đạt; đầu mối kho xác minh, không đổi mã để vượt kiểm soát |
| DH-4101 / VD-4101 | Giao một phần, chưa hoàn tất toàn bộ | Một kiện giao, một kiện chưa giao; COD của phần B chưa trở thành tiền đã thu |
| Hồ sơ COD của phần A | Thực thu 400.000; đã nộp 390.000; chênh 10.000 đang xác minh | E-102 và E-105; đầu mối COD xử lý, không sửa POD hoặc số thu gốc |
| Phiên DP-KHO-A-001 | Dữ liệu hàng đã đối chiếu theo danh tính; hồ sơ chưa khớp hoàn toàn | Còn hồ sơ C và chênh tiền; chỉ chuyển chế độ/đóng từng phần khi đủ quyết định theo thẩm quyền |

Bốn lựa chọn thiết kế quyết định kết quả trên:

1. **Tách sự kiện khỏi lần truyền:** giữ E-102 ổn định qua các lần gửi để một POD chỉ tạo một kết quả và một khoản thu. Nếu cùng mã khác nội dung, giữ bản đã chấp nhận và mở xung đột, không chọn bản mới nhất.
2. **Tách thời điểm xảy ra khỏi thời điểm tiếp nhận:** nối E-101 trước E-102 về mặt nghiệp vụ dù đến sau; kiểm tra chứng từ trước khi nối chuỗi để tránh dùng đồng hồ nguồn làm bằng chứng duy nhất.
3. **Tổng hợp từ từng kiện:** A thành công không đóng toàn bộ DH-4101; B không giao được không đồng nghĩa kho đã nhận lại. Nhờ vậy tồn kho, trách nhiệm và thông tin cho khách không mâu thuẫn.
4. **Tách thực thu khỏi tiền nộp và việc đóng phiên:** giữ nguyên hai số tiền đã chứng minh, đưa chênh lệch vào hồ sơ có người xử lý. Kết nối hồi phục không làm hồ sơ C hoặc chênh tiền tự hoàn tất.

## 8. Các quy tắc nghiệp vụ phải đặc tả rõ

Một đặc tả hữu ích cần ghi điều kiện, kết quả được phép, bằng chứng bắt buộc và cách xử lý khi không đạt. Chỉ viết “nhập bù đầy đủ” không đủ để đội vận hành và đội phát triển cùng hiểu.

### Các bất biến nên kiểm tra

**Một kiện không có hai người giữ đang có hiệu lực trong cùng một chuỗi trách nhiệm.** Khi có hai nguồn cùng nhận giữ, cần mở ngoại lệ để xác minh, không chọn tùy ý nguồn đến sau.

**Một bàn giao thực tế không tạo hai lần giảm tồn.** Số lần truyền dữ liệu không quyết định số lượng hàng.

**Một kiện giao thành công cần bằng chứng đúng kiện và đúng lần giao.** Có quét mã mà thiếu bằng chứng bắt buộc không tự đủ điều kiện đóng giao.

**Thành công của một phần không kéo theo hoàn tất toàn bộ.** Việc tổng hợp trạng thái đơn phải dựa trên phạm vi kiện, quyết định thương mại và điều kiện dịch vụ.

**Trách nhiệm hàng và trách nhiệm tiền có liên quan nhưng không đồng nhất.** Kiện đã giao có thể còn tranh chấp tiền nộp; kiện chưa giao không tạo tiền đã thu chỉ vì nằm cùng vận đơn.

**Mọi dữ liệu nhập bù phải truy được nguồn.** Một dòng không tìm được chứng từ gốc là ngoại lệ, không phải dữ liệu hợp lệ chỉ vì đủ cột.

### Ma trận xử lý ngoại lệ

| Trường hợp | Xử lý nghiệp vụ mong đợi | Điều không được làm |
|---|---|---|
| Cùng mã sự kiện, cùng nội dung được gửi nhiều lần | Giữ một kết quả nghiệp vụ, trả lại kết quả ghi nhận và lưu dấu truyền nếu cần | Cộng thêm kiện hoặc COD |
| Cùng mã sự kiện nhưng khác nội dung | Đánh dấu xung đột, giữ bản đã ghi nhận và chuyển xác minh theo chính sách | Dùng bản mới nhất để âm thầm ghi đè |
| Hai mã sự kiện nghi cùng một bàn giao | Đối chiếu bảng kê, kiện, hai bên và nguồn | Mặc định là hai giao dịch độc lập |
| Sự kiện hợp lệ đến muộn | Bổ sung vào lịch sử, đánh giá lại chuỗi và giữ trạng thái cuối đúng | Lùi trạng thái theo thứ tự nhận thông điệp |
| Không xác định được kiện hoặc ánh xạ nhãn xung đột | Giữ ở diện chờ xác minh, không bàn giao ngoài phạm vi cho phép | Ghép theo tên, địa chỉ gần giống |
| Thiếu xác nhận bên nhận | Giữ giao dịch ở diện chưa đủ bằng chứng chuyển trách nhiệm | Chốt xuất chỉ vì bên giao đã ký |
| Giao một phần nhưng chưa có quy tắc COD | Giữ quyết định giao phần đó để xin xử lý đúng thẩm quyền | Chia đều tiền theo số kiện |
| Sai mã kiện trong kết quả giao | Sửa có tham chiếu, bằng chứng, phê duyệt và xử lý tác động liên quan | Sửa dòng nguồn mà không lưu lịch sử |
| Chênh tiền đã thu và đã nộp | Mở hồ sơ đối soát và giữ các số gốc đã chứng minh | Sửa số thu để ép khớp số nộp |
| Không đủ điều kiện dùng luồng riêng hoặc vượt phạm vi duyệt | Giữ nghiệp vụ bị ảnh hưởng và báo điều phối | Tự mở rộng phạm vi do tồn đọng tăng |

Ngưỡng thời gian chờ, giới hạn kiện mỗi phiên và cấp duyệt là tham số của doanh nghiệp. BA phải làm rõ chúng với chủ quy trình; không đưa một con số tùy ý trong ví dụ thành quy định vận hành chung.

## 9. Tiêu chí nghiệm thu cần kiểm được bằng dữ liệu

Tiêu chí nghiệm thu nên kiểm cả kết quả trên hàng, trạng thái và tiền, không chỉ thông báo “tải tệp thành công”. Các tình huống sau có thể dùng cho phiên minh họa hoặc chuyển thành bộ kiểm thử theo dữ liệu doanh nghiệp.

### Gửi lại khi mất kết nối

**Cho trước:** E-102 đã được chấp nhận với A giao thành công và COD 400.000.

**Khi:** nguồn gửi lại E-102 vì chưa nhận phản hồi.

**Thì:** vẫn chỉ có một kết quả giao A, một số tiền thực thu 400.000 và một liên kết bằng chứng nghiệp vụ; phản hồi cho biết kết quả đã ghi nhận. Người đối soát thấy được đây là gửi lại, không thấy một khoản cần thu mới.

### Cùng mã nhưng khác dữ liệu

**Cho trước:** E-102 đã ghi nhận A và 400.000.

**Khi:** một bản E-102 khác chứa B hoặc 390.000.

**Thì:** hệ thống không ghi đè kết quả cũ; có ngoại lệ xung đột, dữ liệu hai bản được giữ để người có thẩm quyền xác minh. Các số tổng hợp không đổi trước khi có quyết định hợp lệ.

### Sự kiện đến sai thứ tự

**Cho trước:** bằng chứng giao A lúc 10:05 đến trước bàn giao A lúc 09:08.

**Khi:** sự kiện bàn giao được bổ sung và đủ bằng chứng nối chuỗi.

**Thì:** lịch sử thể hiện đúng thứ tự nghiệp vụ; trạng thái cuối A không lùi về đang giao. Có thể truy được cả thời điểm xảy ra lẫn thời điểm hệ thống nhận từng sự kiện.

### Giao một phần

**Cho trước:** VD-4101 gồm A và B, được phép giao theo kiện, COD phân bổ đã duyệt.

**Khi:** A giao thành công, B không giao được.

**Thì:** A và B có kết quả riêng, DH-4101 chưa hoàn tất toàn bộ, COD đã thu chỉ là 400.000 và không tạo POD thành công cho B. Quyết định tiếp theo cho B được theo dõi riêng.

### Trách nhiệm sau giao không thành công

**Cho trước:** B không giao được nhưng chưa có sự kiện kho nhận lại.

**Khi:** xem tồn và người giữ hàng.

**Thì:** B vẫn thuộc trách nhiệm của bên giao nhận; không nằm trong tồn kho đã nhận. Sau E-104 hợp lệ, B mới được tính là kho đang giữ.

### Bảng kê có dòng trùng hoặc thiếu xác nhận

**Cho trước:** bảng kê dự kiến A và B.

**Khi:** dữ liệu chứa A hai lần hoặc thiếu xác nhận người nhận B.

**Thì:** không được coi là bàn giao đủ hai kiện hợp lệ. Phần chưa đủ điều kiện có ngoại lệ và không được tự chuyển trách nhiệm. Chỉ phần đủ điều kiện mới được xử lý theo chính sách bàn giao từng phần đã duyệt.

### Kiện ngoài phạm vi và nhãn chưa xác minh

**Cho trước:** C chưa được xác minh định danh và không có trong BK-17.

**Khi:** có dòng đề nghị xuất C trong phiên.

**Thì:** dòng đó không được chấp nhận để chuyển trách nhiệm; kho vẫn chịu trách nhiệm giữ C và danh sách ngoại lệ chỉ ra lý do. Không tạo mã kiện mới để thay thế việc xác minh.

### Lệch COD

**Cho trước:** thực thu A là 400.000, chứng từ nộp ghi 390.000.

**Khi:** đối soát tiền.

**Thì:** hiển thị chênh 10.000, có người phụ trách và trạng thái giải quyết; không thay đổi kết quả giao A hoặc số tiền thực thu gốc. Dòng gửi lại E-102 không làm chênh lệch tăng thành 410.000.

### Sửa sai có tác động liên quan

**Cho trước:** một sự kiện đã được xác nhận là ghi sai mã kiện.

**Khi:** yêu cầu sửa được duyệt theo thẩm quyền.

**Thì:** truy được sự kiện sai, quyết định sửa, dữ liệu thay thế và những thay đổi phát sinh ở trạng thái kiện, tổng hợp đơn và COD. Không mất dấu người đã ghi nhận ban đầu.

### Chuyển chế độ và kết thúc phiên

**Cho trước:** kết nối đã hồi phục nhưng còn thông điệp chưa rõ kết quả và hai ngoại lệ chưa có người nhận xử lý.

**Khi:** đề nghị đóng phiên thủ công.

**Thì:** không báo phiên đã hoàn tất đối soát. Hệ thống hoặc hồ sơ phiên phải chỉ ra các mục còn mở. Việc cho phép vận hành thông thường và việc hoàn tất hồ sơ đối soát được quyết định, ghi nhận riêng theo thẩm quyền.

## 10. Kết thúc phiên mà không bỏ quên phần việc đang mở

Có thể phân biệt “ngừng tiếp nhận giao dịch thủ công mới” với “đã đối soát xong phiên”. Khi điều kiện vận hành thông thường đã được đầu mối có thẩm quyền chấp thuận, công việc mới có thể chuyển về luồng thường theo mốc đã thống nhất. Các giao dịch cũ vẫn phải tiếp tục đối soát; không được vì luồng thường đã chạy mà coi dữ liệu dự phòng tự biến mất.

Điều kiện chuyển giao tối thiểu gồm:

- Có mốc chốt kết thúc luồng thủ công và danh sách giao dịch còn đang xử lý ở hai phía.
- Mỗi kiện trong phạm vi có định danh và người chịu trách nhiệm hiện tại, hoặc có hồ sơ ngoại lệ được giao rõ người xử lý.
- Không có thao tác tự động nào thực hiện lại bàn giao đã hoàn tất chỉ vì dữ liệu được tải muộn.
- Giao dịch được chấp nhận, bị từ chối, nghi trùng và chờ bằng chứng được phân loại rõ; không chỉ có một danh sách “đã import”.
- Số lượng được đối chiếu theo mã kiện và điểm chuyển trách nhiệm; số COD được đối chiếu theo kết quả giao, thực thu và tiền nộp.
- Bằng chứng gốc được lưu và truy cập đúng quyền; phiên có người duyệt kết quả đối soát.
- Ngoại lệ còn mở có chủ trì, hạn xử lý theo chính sách và được bàn giao giữa ca, không nằm trong sổ cá nhân của người sắp nghỉ.

Trong ví dụ, có thể đã hoàn thành nhập dữ liệu hàng của phiên nhưng vẫn còn xác minh nhãn C và chênh COD 10.000. Không gọi đó là “mọi giao dịch đã khớp”. Nếu chính sách cho phép đóng phần tiếp nhận của phiên trong khi hồ sơ ngoại lệ tiếp tục mở, trạng thái và báo cáo phải thể hiện đúng hai việc này.

### Chỉ số giúp điều phối thay vì khuyến khích bỏ kiểm soát

Theo dõi số kiện có trách nhiệm chưa xác định, số bàn giao thiếu bằng chứng, số sự kiện chưa rõ kết quả ghi nhận, tuổi ngoại lệ, số tiền chưa đối soát và lượng hàng chờ so với năng lực của luồng đã duyệt. Số lần truyền trùng nên được phân biệt với số giao dịch nghiệp vụ trùng thực sự.

Không dùng riêng chỉ số “kiện xử lý mỗi giờ” để đánh giá thành công của chế độ thủ công. Một phiên đạt năng suất cao nhưng còn nhiều kiện không xác định người giữ là phiên kiểm soát kém. Ngược lại, giữ lại các kiện chưa đủ điều kiện có thể là kết quả đúng dù lượng xử lý thấp hơn kế hoạch.

## 11. Những đầu ra BA cần bàn giao

Bộ phân tích cho chủ đề này nên giúp người điều phối, kho, giao nhận, tài chính và đội hệ thống ra cùng một quyết định ở cùng dữ kiện. Các đầu ra có giá trị gồm:

1. **Ma trận phạm vi dự phòng:** điều kiện kích hoạt, loại hàng và công đoạn được phép, điều kiện phải giữ hàng, cấp phê duyệt và điều kiện ngừng tiếp nhận.
2. **Bản đồ trách nhiệm và chứng từ:** mỗi lần thay đổi người giữ kiện có bên giao, bên nhận và bằng chứng nào.
3. **Mô hình dữ liệu sự kiện:** mã ổn định, liên kết đơn–kiện–vận đơn–lần giao, thời điểm xảy ra và thời điểm ghi nhận, dữ liệu COD và tham chiếu sửa sai.
4. **Quy tắc chuyển trạng thái và tổng hợp:** xử lý giao một phần, giao không thành công, nhận lại hàng, sự kiện đến muộn, trùng và xung đột.
5. **Mẫu đối soát:** hàng theo mã kiện, tiền theo nghĩa vụ thu–thực thu–đã nộp, danh sách ngoại lệ và người xử lý.
6. **Bộ tiêu chí nghiệm thu:** dùng dữ liệu có đủ gửi lại, mất kết nối, sai thứ tự, thiếu chứng từ và lệch COD, không chỉ một luồng thành công.

Trọng tâm không phải biến mọi thao tác máy thành một thao tác giấy tương ứng. Trọng tâm là giữ được sự thật nghiệp vụ khi khả năng ghi nhận tự động tạm thời mất đi: kiện nào ở đâu, ai chịu trách nhiệm, điều gì thực sự đã xảy ra và số tiền nào còn phải giải trình. Nếu không giữ được những điều đó trong phạm vi đã phê duyệt, dừng giao dịch bị ảnh hưởng là một quyết định kiểm soát đúng, không phải thất bại của quy trình dự phòng.

## Lỗi thường gặp và cách sửa

| Biểu hiện/cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Có bảng tính dự phòng là tự cho phép tiếp tục mọi công đoạn | Nhầm khả năng ghi dữ liệu với phê duyệt phạm vi; hàng có thể đi vào bước chưa được phép hoặc chưa có bên nhận | Sai: “Ghi giấy được thì cứ xuất”. Đúng: đối chiếu mã phiên, phạm vi, xác nhận luồng riêng và khả năng tiếp nhận; thiếu điều kiện thì giữ nghiệp vụ bị ảnh hưởng, trình điều phối |
| Mỗi lần mất phản hồi lại tạo mã sự kiện mới rồi cộng số dòng | Không phân biệt truyền thông điệp với bàn giao thực; một kiện bị xuất hoặc thu COD hai lần | Giữ mã sự kiện nguồn ổn định khi gửi lại; đối chiếu thêm bảng kê, mã kiện và hai bên để phát hiện hai mã cùng một nghiệp vụ; chỉ chấp nhận một kết quả sau xác minh |
| Bản đến sau luôn ghi đè trạng thái hiện tại | Dùng thứ tự máy chủ nhận thay cho quan hệ nghiệp vụ; kiện đã giao bị lùi về đang giao | Lưu cả hai thời điểm, tham chiếu nguồn và chuỗi bàn giao; đưa bản thiếu chuỗi vào chờ đối chiếu, chỉ tính lại trạng thái khi bằng chứng hợp lệ |
| Một kiện giao thành công thì đóng cả đơn, hoặc giao thất bại thì tăng tồn kho | Gộp đơn, kiện, vận đơn và lần giao thành một trạng thái; báo sai hoàn tất và sai người giữ hàng | Ghi kết quả từng kiện/từng lần giao; tổng hợp đơn theo chính sách giao phần; chỉ tăng hàng kho đang giữ khi có xác nhận kho nhận lại |
| Lấy tổng tiền đơn chia đều cho số kiện để thu khi giao một phần | Không có quy tắc phân bổ được duyệt; phần được giao có thể bị thu sai tiền | Chỉ cho giao phần khi đủ điều kiện dịch vụ và số phải thu của phần đó đã xác định; nếu chưa có, giữ quyết định giao phần để xin xử lý theo thẩm quyền |
| Sửa thực thu bằng tiền nộp để báo hết lệch COD | Nhầm hai giao dịch tiền, làm mất khoản cần giải trình và ảnh hưởng nghĩa vụ với người gửi | Giữ riêng phải thu, thực thu và đã nộp; mở hồ sơ chênh có chứng từ, người phụ trách, quyết định xử lý; không đổi kết quả giao để ép khớp tiền |
| Tệp tải lên thành công hoặc kết nối hồi phục là đóng phiên đã khớp | Nhầm tiếp nhận kỹ thuật với hoàn tất nghiệp vụ; ngoại lệ thiếu người giữ, chứng từ hoặc tiền bị bỏ quên | Lập báo cáo theo mã kiện, kết quả từng sự kiện và tiền; kiểm điều kiện chuyển chế độ riêng với đối soát; bàn giao ngoại lệ có chủ trì, hạn xử lý và không báo đã khớp toàn bộ khi còn tranh chấp |

## Bài thực hành

Các bài dưới đây độc lập, dùng dữ liệu giả định, không cộng dồn với nhau hoặc với ví dụ ở mục 7. Mọi số tiền là đồng Việt Nam; hàng đều thông thường, không nguy hiểm. Luồng thủ công riêng đã được phê duyệt, thiết bị liên quan đang dừng; chỉ phân tích dữ liệu và quyết định nghiệp vụ, không đề xuất thao tác với thiết bị hay cách bốc xếp.

### Bài 1. Kiểm danh sách được phép bàn giao

**Đầu vào:** Phiên DP-BT-51 cho phép bàn giao từng phần từ kho cho người giao nhận. Bốn kiện P1, P2, P3, P4 ban đầu do kho giữ. Bảng kê BK-51 có ba dòng: P1, P1, P2. P1 đã được bàn giao thực tế, đủ xác nhận hai phía. P2 chưa bàn giao, chưa có xác nhận bên nhận. P3 chưa xác minh được ánh xạ mã nhãn; P4 đúng định danh nhưng công đoạn đề nghị nằm ngoài phạm vi phiên. Không có giao dịch nào khác.

**Yêu cầu đầu ra:** Lập bảng bốn dòng P1–P4 gồm quyết định được ghi nhận bàn giao hay giữ, người chịu trách nhiệm và lý do. Nêu số kiện duy nhất đã bàn giao, số kho còn giữ và ba trường bằng chứng cần có để truy ngược dòng P1. Không dùng ba dòng bảng kê làm ba kiện.

### Bài 2. Xử lý gửi lại, đến muộn và xung đột

**Đầu vào:** Kiện Q1 thuộc một vận đơn chỉ có Q1, ban đầu do kho giữ. E-700 là bàn giao kho cho người giao nhận lúc 08:10, đủ hai phía nhưng hệ thống nhận lúc 10:00. E-701 là Q1 giao thành công lúc 09:00, có POD và thực thu COD 120.000 đúng nghĩa vụ, hệ thống nhận lúc 09:05. Nguồn gửi lại E-701 cùng nội dung lúc 09:07; lúc 09:09 có một bản cũng mã E-701 nhưng ghi thực thu 110.000. Mọi giờ cùng ngày, cùng múi giờ; chứng từ E-700 và POD khớp Q1, không có sự kiện khác.

**Yêu cầu đầu ra:** Phân loại bốn lần tiếp nhận theo thứ tự đến, nêu trạng thái dữ liệu khi E-701 chưa đủ chuỗi và trạng thái cuối sau 10:00. Cho biết số kết quả giao thành công, số thực thu được tính và hồ sơ ngoại lệ phải giữ; viết một tiêu chí nghiệm thu Cho trước–Khi–Thì cho bản cùng mã khác tiền.

### Bài 3. Đối soát giao một phần và tiền nộp

**Đầu vào:** Đơn DH-5201 và vận đơn VD-5201 gồm R1, R2, được phép giao từng kiện. COD đã được phân bổ hợp lệ: R1 là 270.000, R2 là 80.000. Hai kiện đã được bàn giao đủ chứng từ cho người giao nhận. Lần giao LG-52: R1 thành công, có POD và thực thu 270.000; R2 không giao được, thực thu 0, người giao nhận vẫn giữ R2 và kho chưa nhận lại. Chứng từ nộp tiền xác nhận 250.000, không có phí, khoản khấu trừ hoặc giao dịch tiền nào khác.

**Yêu cầu đầu ra:** Lập bảng kết quả/người giữ của từng kiện và trạng thái tổng hợp đơn. Tính nghĩa vụ COD của phần đã giao, thực thu, đã nộp, chênh lệch cần xác minh và COD còn gắn với phần chưa giao. Nêu hai điều không được điều chỉnh để ép khớp và bằng chứng cần có trước khi chuyển R2 thành kho đang giữ.

### Bài 4. Thiết kế điều kiện chuyển chế độ và đóng hồ sơ

**Đầu vào:** Phiên DP-BT-44 có năm kiện S1–S5 ban đầu do kho giữ. Tại mốc rà soát: S1 đã giao, đủ chuỗi và POD, không COD; S2 giao không thành công, đủ chứng từ chứng minh người giao nhận vẫn giữ; S3, S4 vẫn ở kho có xác nhận. S5 có hai bản bàn giao mâu thuẫn bên nhận, chưa xác minh được người giữ hiện tại. Không có kiện thêm hoặc rời phạm vi ngoài S1. Tệp đã được tiếp nhận kỹ thuật, còn một thông điệp chưa rõ hệ thống có chấp nhận không. Kết nối đã hồi phục nhưng chưa có quyết định của đầu mối có thẩm quyền cho chuyển sang luồng thường. Đề nghị hiện tại là báo “năm kiện đã khớp, phiên hoàn tất”.

**Yêu cầu đầu ra:** Bác bỏ hoặc chấp nhận đề nghị bằng báo cáo phân loại đủ năm mã; chỉ rõ giới hạn của phép cộng số lượng. Lập danh sách việc mở gồm ít nhất loại hồ sơ, bằng chứng cần bổ sung, vai trò chủ trì và điều kiện đóng; không tự bịa hạn hoặc cấp duyệt. Viết bốn tiêu chí Cho trước–Khi–Thì phủ xung đột người giữ, thông điệp chưa rõ kết quả, chuyển chế độ và đóng đối soát.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

### Bài 1

| Kiện | Quyết định ghi nhận | Người chịu trách nhiệm sau rà soát | Lý do |
|---|---|---|---|
| P1 | Một bàn giao hợp lệ, không tính lại dòng trùng | Người giao nhận | Đã nhận thực tế và đủ hai xác nhận |
| P2 | Chưa ghi nhận bàn giao | Kho | Chưa bàn giao và thiếu xác nhận bên nhận |
| P3 | Giữ chờ xác minh định danh | Kho | Chưa chứng minh được mã kiện; không ghép gần đúng |
| P4 | Không bàn giao theo công đoạn đề nghị trong phiên | Kho | Đúng mã không thay thế điều kiện đúng phạm vi |

Đã bàn giao **1 kiện duy nhất**, kho còn giữ **3 kiện**. Ba nhóm trường bằng chứng tối thiểu để truy P1 là: mã phiên cùng mã sự kiện ổn định; mã BK-51 và dòng chứa P1; bên giao/bên nhận cùng tham chiếu xác nhận và thời điểm chuyển trách nhiệm. Dòng P1 lặp không tạo thêm một kiện hoặc lần xuất.

### Bài 2

1. **09:05, E-701 lần đầu:** tiếp nhận bằng chứng, chờ đối chiếu chuỗi bàn giao; không ép kết luận mất hàng hay yêu cầu giao Q1 lần nữa.
2. **09:07, E-701 cùng nội dung:** nhận diện gửi lại, giữ một hồ sơ sự kiện đang chờ và trả tình trạng hiện có, không tạo kết quả giao mới.
3. **09:09, E-701 khác số tiền:** mở xung đột, giữ cả bản nguồn để xác minh; không thay 120.000 bằng 110.000 theo nguyên tắc bản mới nhất.
4. **10:00, E-700:** đối chiếu chứng từ nối chuỗi hợp lệ, lịch sử nghiệp vụ là bàn giao 08:10 rồi giao khách 09:00. Q1 ở trạng thái giao thành công, không lùi về đang giao.

Theo dữ kiện đủ bằng chứng, có **1 kết quả thành công**, **thực thu 120.000 tính một lần**; hồ sơ bản E-701 ghi 110.000 vẫn chờ xác minh và không tự điều chỉnh số đã có chứng cứ. Tiêu chí mẫu: **Cho trước** E-701 đã được tiếp nhận với Q1, POD và 120.000; **Khi** nhận cùng mã ghi 110.000; **Thì** hệ thống tạo ngoại lệ xung đột, không ghi đè số gốc, không cộng khoản thu mới và lưu được hai bản cùng nguồn để đối soát. Việc E-700 đủ chuỗi không tự giải quyết xung đột tiền.

### Bài 3

R1 giao thành công cho khách, có POD; R2 chưa giao và vẫn do người giao nhận giữ. DH-5201/VD-5201 là giao một phần theo chính sách đề bài, không hoàn tất toàn bộ.

| Chỉ tiêu | Kết quả |
|---|---:|
| Nghĩa vụ COD của phần R1 đã giao | 270.000 |
| Thực thu có bằng chứng | 270.000 |
| Đã nộp được xác nhận | 250.000 |
| Chênh thực thu trừ đã nộp | 20.000 |
| COD gắn với R2 chưa giao | 80.000 |

Không sửa thực thu thành 250.000; không đổi R1 thành thất bại hoặc giảm COD đã duyệt để ép khớp. Chênh 20.000 cần hồ sơ có người phụ trách, chưa là kết luận mất tiền. R2 chỉ trở thành kho đang giữ khi có bàn giao nhận lại đúng mã kiện, người giao, người nhận, thời điểm và bằng chứng hai phía; kết quả thất bại LG-52 không thay thế bàn giao đó.

### Bài 4

**Không chấp nhận đề nghị.** Báo cáo phải nêu: S1 đã giao; S2 người giao nhận giữ; S3 và S4 kho giữ; S5 chưa xác định trách nhiệm do chứng từ mâu thuẫn. Phép phân loại `5 = 1 đã giao + 1 bên giao nhận giữ + 2 kho giữ + 1 chờ xác minh` chỉ chứng minh đã liệt kê đủ năm mã trong hồ sơ, chưa chứng minh cân bằng thực tế hoặc biết chắc người giữ S5. Không đưa S5 đồng thời vào hai nơi để báo đủ hàng.

| Hồ sơ mở | Bằng chứng/quyết định còn cần | Vai trò chủ trì đề xuất | Điều kiện đóng |
|---|---|---|---|
| Trách nhiệm S5 | Hai bản gốc, bảng kê liên quan, xác nhận hai phía và chuỗi trước/sau | Điều phối phối hợp người đối soát hàng | Có kết luận được duyệt theo thẩm quyền, xác định người giữ và lưu dấu sửa nếu có |
| Thông điệp chưa rõ kết quả | Mã sự kiện nguồn, phản hồi/nhật ký tiếp nhận, nội dung và chứng từ | Người đối soát dữ liệu | Xác định đã chấp nhận, từ chối hoặc cần sửa; xử lý gửi lại không tạo giao dịch trùng |
| Quyết định chuyển chế độ | Phạm vi, mốc chốt và chấp thuận của đầu mối có thẩm quyền | Điều phối phiên | Có quyết định và bàn giao việc cũ/mới rõ ràng; không suy ra từ kết nối hồi phục |
| Đối soát cuối phiên | Danh sách theo mã kiện, kết quả từng sự kiện và các hồ sơ còn mở | Chủ phiên cùng người duyệt kết quả đối soát | Thỏa điều kiện đóng theo chính sách; nếu chỉ đóng phần tiếp nhận thì báo đúng phần còn mở |

Hạn xử lý và tên cá nhân phải được điền theo chính sách, không tự chọn một con số làm quy định. Bốn tiêu chí mẫu:

1. **Cho trước** S5 có hai bên nhận mâu thuẫn; **Khi** tính báo cáo trách nhiệm; **Thì** S5 nằm trong ngoại lệ có chủ trì, không xuất hiện là hai kiện hoặc hai người giữ đã xác nhận.
2. **Cho trước** một thông điệp chưa rõ kết quả; **Khi** có yêu cầu gửi lại; **Thì** giữ mã nguồn, đối chiếu kết quả và không phát sinh thêm bàn giao chỉ từ số lần truyền.
3. **Cho trước** kết nối hồi phục nhưng chưa có quyết định chuyển chế độ; **Khi** đề nghị chuyển công việc mới; **Thì** không ghi đã được phép chuyển chỉ dựa trên tín hiệu kết nối, và trình đầu mối có thẩm quyền theo quy trình.
4. **Cho trước** S5 và thông điệp còn mở; **Khi** đề nghị báo đối soát hoàn tất; **Thì** không báo đã khớp cả năm kiện; hiển thị hồ sơ, người xử lý, điều kiện còn thiếu và phân biệt với việc ngừng tiếp nhận mới nếu sau đó được duyệt.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao có bảng kê giấy đủ cột vẫn chưa chứng minh được quyền tiếp tục xuất hàng?
2. Nhật ký quét mã và bằng chứng chuyển trách nhiệm khác nhau ở điểm nào?
3. Khi nào hai lần quét cùng mã kiện là hai sự kiện hợp lệ thay vì một lần quét trùng?
4. Vì sao chỉ sắp xếp theo thời điểm xảy ra do nguồn gửi lên chưa đủ để xử lý dữ liệu đến muộn?
5. Giao không thành công khác gì với kho đã nhận lại hàng và hoàn tất hoàn cho người gửi?
6. Có thể ngừng tiếp nhận thủ công mới mà vẫn còn việc đối soát không? Cần thể hiện điều gì để không gây hiểu nhầm?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. **Bảng kê không thay thế phê duyệt.** Cần phạm vi phiên hợp lệ, luồng riêng đủ điều kiện được xác nhận, định danh kiện và bên tiếp nhận; đủ cột chỉ là yêu cầu dữ liệu, không tự tạo quyền vận hành hoặc bàn giao.
2. **Quét mã là quan sát định danh tại nguồn; chuyển trách nhiệm là sự kiện nghiệp vụ.** Muốn dùng quét làm bằng chứng bàn giao phải đáp ứng quy tắc về kiện, hai phía, địa điểm/chặng và xác nhận; không suy người giữ chỉ từ vị trí đầu đọc.
3. **Khi khác công đoạn và chuỗi trách nhiệm hợp lệ.** Ví dụ, xuất kho và nhận ở điểm trung chuyển có thể đều quét một kiện nhưng là hai bước khác nhau; cần xét loại sự kiện, chứng từ, hai bên và nguồn, không chỉ so mã kiện.
4. **Đồng hồ nguồn có thể sai và sự kiện có thể thiếu bằng chứng.** Cần đối chiếu múi giờ, tham chiếu bàn giao, đúng kiện/lần giao và người giữ; nếu chuỗi mâu thuẫn thì chờ xác minh thay vì ép trạng thái theo một cột thời gian.
5. **Đây là ba kết quả khác nhau.** Thất bại nói về lần giao; kho nhận lại cần bàn giao tiếp theo; hoàn tất hoàn cho người gửi còn cần quyết định và bằng chứng của chặng hoàn tương ứng. Gộp chúng làm tăng tồn hoặc kết thúc nghĩa vụ sai.
6. **Có, nếu chính sách cho phép và có quyết định đúng thẩm quyền.** Phải tách mốc ngừng tiếp nhận mới với trạng thái hoàn tất đối soát, ghi rõ từng hồ sơ còn mở, người chủ trì, hạn theo chính sách và điều kiện đóng; không dùng một nhãn “đã xong” cho cả hai.

</details>

## Checklist nghiệm thu

- [ ] Hồ sơ phiên nêu mã, người phê duyệt, thời hạn/phạm vi và tham chiếu xác nhận đủ điều kiện dùng luồng thủ công riêng; thiếu điều kiện thì giữ nghiệp vụ bị ảnh hưởng.
- [ ] Từng công đoạn được phép, loại hàng và điều kiện ngừng tiếp nhận đã ghi rõ; không mở rộng sang thiết bị đã dừng hoặc hướng dẫn can thiệp thiết bị.
- [ ] Mốc chốt và danh sách nền phân riêng kiện đã xác nhận, giao dịch chưa rõ kết quả và người đang giữ; đối chiếu theo mã duy nhất, không theo số dòng.
- [ ] Mỗi bàn giao truy được mã phiên, sự kiện, kiện, bảng kê, thời điểm và xác nhận hai phía; phần thiếu không bị xuất theo cả danh sách dự kiến.
- [ ] Mô hình liên kết riêng đơn hàng, kiện hàng, vận đơn, lần giao; giao một phần không tự hoàn tất toàn bộ và giao thất bại không tự tăng tồn kho.
- [ ] Kiểm thử cùng mã/cùng nội dung không tăng kiện hoặc COD; cùng mã/khác nội dung có ngoại lệ và không ghi đè âm thầm.
- [ ] Kiểm thử hai mã nghi cùng một bàn giao được đối chiếu chứng từ; hai quét hợp lệ ở hai công đoạn không bị xóa chỉ vì cùng mã kiện.
- [ ] Sự kiện đến muộn được kiểm tra chuỗi và lưu cả thời điểm xảy ra/tiếp nhận; sau khi nối chuỗi hợp lệ, trạng thái cuối không lùi theo thứ tự nhận.
- [ ] POD và COD gắn đúng kiện/lần giao; tiền phải thu, thực thu, đã nộp và chênh lệch có chứng từ riêng, không chia COD tùy ý hoặc ép khớp bằng sửa số gốc.
- [ ] Sửa sai có tham chiếu sự kiện gốc, lý do, thẩm quyền và đánh giá tác động đến trạng thái, thông tin đã gửi, tồn và tiền; bằng chứng được truy cập đúng quyền.
- [ ] Quyết định chuyển chế độ có mốc và thẩm quyền riêng; tiếp nhận kỹ thuật thành công hoặc kết nối hồi phục không tự đóng hồ sơ nghiệp vụ.
- [ ] Báo cáo cuối phiên liệt kê đủ danh tính kiện và việc còn mở; mỗi ngoại lệ có chủ trì, hạn theo chính sách và điều kiện đóng; không báo khớp hoàn toàn khi trách nhiệm hàng hoặc tiền còn chưa rõ.

## Tài liệu tham khảo

Các nguồn dưới đây là nền tảng để tra cứu thiết kế kiểm soát và dữ liệu, không phải quy trình thao tác thiết bị hay quy tắc COD áp dụng sẵn cho mọi doanh nghiệp. Liên kết dẫn trang chính thức để tra theo đúng tên tài liệu; quyền vận hành, phạm vi luồng riêng và chính sách tài chính phải lấy từ hồ sơ đã được đơn vị phê duyệt.

1. [GS1 — EPCIS và Core Business Vocabulary](https://www.gs1.org/)
   Tra cứu EPCIS/CBV để phân biệt sự kiện quan sát, bước nghiệp vụ, định danh, thời gian và dữ liệu bối cảnh khi tái dựng luồng kiện từ các nguồn ghi nhận khác nhau.
2. [ISO — ISO 22301:2019, Security and resilience — Business continuity management systems — Requirements](https://www.iso.org/)
   Tra cứu yêu cầu duy trì hoạt động, vai trò, phạm vi giải pháp dự phòng và khôi phục có kiểm soát; dùng để rà hồ sơ phê duyệt và điều kiện chuyển chế độ, không suy ra điều kiện an toàn thiết bị.
3. [NIST CSRC — SP 800-34 Rev. 1, Contingency Planning Guide for Federal Information Systems](https://csrc.nist.gov/)
   Tra cứu lập kế hoạch dự phòng hệ thống thông tin, phục hồi và tái lập hoạt động để đặc tả kiểm tra dữ liệu nhập bù, xác nhận kết quả khôi phục và trách nhiệm đối soát trước khi báo hoàn tất.
