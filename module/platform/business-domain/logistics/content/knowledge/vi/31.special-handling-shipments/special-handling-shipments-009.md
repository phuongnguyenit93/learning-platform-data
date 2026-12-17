# Thu hồi bao bì luân chuyển, thùng giữ nhiệt và thiết bị đi kèm

> **Trọng tâm bài học:** Phân tích chu kỳ cấp phát, bàn giao và thu hồi của từng tài sản luân chuyển, kể cả khi hàng đã giao xong hoặc tài sản chỉ được trả một phần. **Nguyên tắc cốt lõi:** Chỉ chuyển trách nhiệm và đóng nghĩa vụ theo các dòng tài sản có bằng chứng được chấp nhận; nhận về kho không đồng nghĩa với sẵn sàng cấp phát, và thu hồi tài sản không thay thế đối soát COD.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Tách vòng đời đơn hàng, kiện hàng, vận đơn, lần giao và chu kỳ sử dụng tài sản.
- Mô tả một chuỗi bàn giao có người giao, người nhận, bằng chứng và thời điểm chịu trách nhiệm.
- Thiết lập quy tắc khi thu hồi một phần, quét trùng, cập nhật sai thứ tự hoặc làm việc ngoại tuyến.
- Đối chiếu sổ tài sản với tồn thực tế, nghĩa vụ còn mở và tiền COD mà không trộn chúng thành một số dư.
- Viết tiêu chí nghiệm thu dựa trên nhật ký quét mã, bằng chứng giao nhận và bảng kê thu hộ.


## 1. Vì sao giao xong hàng chưa có nghĩa là xong trách nhiệm

Trong logistics, giao hàng cho người nhận và thu hồi tài sản đi kèm là hai nghĩa vụ khác nhau. Một đơn có thể đã giao đủ hàng nhưng vẫn còn thùng luân chuyển tại điểm nhận. Ngược lại, thùng đã về kho nhưng kiện hàng bên trong chưa hoàn tất xử lý hoàn hàng. Nếu hệ thống dùng chung một trạng thái “hoàn tất”, bộ phận vận hành có thể ngừng theo dõi quá sớm hoặc cấp phát một thùng vẫn đang chứa hàng cho chuyến mới.

Bài học này tập trung vào cách phân tích nghiệp vụ luân chuyển tài sản: cấp phát, bàn giao, tạo nghĩa vụ thu hồi, nhận lại, đối chiếu thiếu thừa, xác định trách nhiệm và cho phép tái sử dụng. Đối tượng gồm bao bì dùng nhiều lần, thùng giữ nhiệt như một tài sản chứa hàng, phụ kiện và thiết bị tháo rời đi kèm. Các ví dụ chỉ dùng hàng bán lẻ thông thường, trơ, không nguy hiểm như phụ kiện và đồ gia dụng.

Không đề cập hàng sinh học, lâm sàng, hóa chất hoặc hàng nguy hiểm; không xây dựng quy trình khử nhiễm, bảo quản hay thông số duy trì nhiệt độ. Với thùng giữ nhiệt, phạm vi ở đây là nhận diện, quyền sở hữu, bàn giao, tình trạng tài sản và quyền cho phép xuất dùng. Kiểm tra kỹ thuật, nếu có, chỉ được dẫn chiếu đến bước và vai trò chuyên trách, không thay bằng một kết luận từ quét mã.

## 2. Những đối tượng không được gộp chung

### 2.1. Phân biệt hàng được bán với tài sản được cho sử dụng

| Đối tượng | Câu hỏi nghiệp vụ mà đối tượng trả lời | Ví dụ |
|---|---|---|
| Đơn hàng | Người mua đặt những gì, số lượng và giá trị nào? | Đơn `DH-481` gồm hai phần hàng |
| Kiện hàng | Đơn vị vật lý nào đang được xử lý tại kho và giao nhận? | `K-481-01`, `K-481-02` |
| Vận đơn | Cam kết vận chuyển và chứng từ theo dõi nào áp dụng cho các kiện? | `VD-481` quản lý hai kiện trong ví dụ |
| Lần giao | Lần thực hiện giao cụ thể có kết quả gì cho từng kiện? | `LG-481-01`: giao được một kiện, một kiện bị từ chối |
| Tài sản luân chuyển | Vật chứa hoặc thiết bị nào vẫn thuộc sở hữu của một bên và phải theo dõi việc trả lại? | Thùng `T-01`, khóa điện tử tháo rời `KH-01` |
| Chu kỳ sử dụng tài sản | Một lần tài sản được cấp phát để phục vụ công việc nào, từ khi xuất đến khi được giải phóng? | `CK-901` của `T-01` phục vụ kiện `K-481-01` |
| Nghĩa vụ thu hồi | Ai phải trả tài sản nào, về đâu, trước thời hạn nào? | Thu `T-01` và `KH-01` tại điểm nhận theo lịch đã chấp thuận |
| Lần lấy lại tài sản | Đã đến thu hồi lúc nào và thu được những tài sản nào? | `TH-551`: nhận thùng nhưng chưa nhận được khóa |
| Lần bàn giao | Trách nhiệm với tài sản được chuyển từ bên nào sang bên nào? | Lái xe bàn giao `T-01` cho kho, kho xác nhận nhận |

Một vận đơn có thể có nhiều kiện; một đơn có thể phát sinh nhiều vận đơn. Một lần giao cũng không đồng nghĩa với một lần thu hồi. Người đi thu có thể nhận tài sản rỗng thuộc nhiều đơn trước đó trong cùng một chuyến. Vì vậy cần liên kết bằng mã rõ ràng, không suy ra từ việc “cùng khách hàng” hoặc “cùng tuyến”.

Bao bì dùng một lần đã bán cho khách không tự trở thành tài sản phải thu hồi. BA cần xác định ngay từ danh mục hoặc cấu hình dịch vụ: vật chứa có được quản lý như tài sản không, chủ sở hữu là ai và bên nào có nghĩa vụ hoàn trả. Không tạo công nợ tài sản chỉ vì nhân viên quét nhầm mã bao bì thông thường.

### 2.2. Định danh riêng và quản lý theo số lượng

Có hai cách quản lý thường gặp:

- **Theo từng tài sản:** mỗi thùng hoặc thiết bị có mã riêng; truy được lịch sử sử dụng, người giữ và bằng chứng nhận lại. Đây là cách dùng trong các ví dụ của bài.
- **Theo số lượng trong một nhóm tương đương:** quản lý số lượng khay hoặc sọt cùng loại, cùng chủ sở hữu tại từng điểm. Phải có quy tắc đổi trả, kiểm đếm và chấp nhận nhóm tương đương. Không thể khẳng định một chiếc cụ thể đã quay về nếu không định danh nó.

Không dùng phương thức theo số lượng để đóng nghĩa vụ của thiết bị có số sê-ri riêng. Nếu dịch vụ cho phép đổi một thùng tương đương thay vì trả đúng chiếc, đó phải là chính sách được phê duyệt. Giao dịch cần ghi cả tài sản nhận thực tế và nghĩa vụ được cấn trừ, không đổi mã lịch sử để làm như khách đã trả đúng chiếc ban đầu.

### 2.3. Bộ tài sản và phụ kiện

Một thùng có thể đi cùng nắp tháo rời, vách ngăn hoặc khóa. Thiết bị có thể thuộc một bộ dùng chung nhưng vẫn có mã và chủ sở hữu riêng.

Cần phân biệt:

1. **Thành phần không tách rời:** được kiểm theo danh mục tình trạng của tài sản chính, không đếm thành hai tài sản độc lập.
2. **Thành phần tách rời có mã:** có dòng cấp phát và nhận lại riêng.
3. **Vật tư tiêu hao:** không tạo nghĩa vụ trả nếu chính sách dịch vụ không yêu cầu.

Quét thùng cha không chứng minh khóa con đã được trả. Chức năng “quét một mã nhận cả bộ” chỉ được dùng khi quy trình cho phép, nhân viên đã kiểm đủ bộ và hệ thống ghi rõ danh sách thành phần được xác nhận. Nếu thiếu một thành phần, phải nhận được phần có thật và mở chênh lệch cho phần thiếu, thay vì từ chối ghi nhận mọi thứ hoặc nhận đủ theo mặc định.

## 3. Hợp đồng nghiệp vụ và dữ liệu tối thiểu

### 3.1. Những điều phải chốt trước khi thiết kế trạng thái

Với mỗi loại tài sản và dịch vụ, BA cần lấy câu trả lời từ đơn vị sở hữu quy trình:

| Nội dung cần chốt | Tác động đến kho và giao nhận |
|---|---|
| Chủ sở hữu, đơn vị quản lý và bên được dùng | Phân biệt tồn vật lý với tài sản thuộc quyền cấp phát của kho |
| Điểm bắt đầu nghĩa vụ trả | Không nhầm lúc tạo đơn với lúc thực tế giao tài sản cho bên nhận |
| Hạn trả và cách gia hạn | Xác định tài sản quá hạn theo cam kết đang có hiệu lực |
| Trả đúng chiếc hay đổi tương đương | Quyết định mức định danh và cách đóng nghĩa vụ |
| Nơi được nhận lại | Không tự từ chối tài sản hợp lệ hoặc đóng nghĩa vụ tại điểm không có thẩm quyền |
| Bằng chứng được chấp nhận | Xác định quét mã, ký nhận, ảnh và xác nhận đại diện nào đủ để chuyển trách nhiệm |
| Điều kiện giải phóng để dùng tiếp | Tách nhận về khỏi kiểm tra và phê duyệt xuất dùng |
| Thẩm quyền xử lý thiếu, hỏng, thất lạc | Ai xác nhận chênh lệch, ai quyết định xử lý và ai phê duyệt điều chỉnh |
| Phí sử dụng, đặt cọc hoặc bồi hoàn nếu có | Tách sổ tài sản với các khoản tiền và chứng từ tương ứng |
| Nghĩa vụ của đơn vị vận chuyển thuê ngoài | Ai cập nhật sự kiện, đối chiếu và cung cấp chứng từ bàn giao |

Không có một hạn trả mặc định đúng cho mọi mạng lưới. Các mốc trong ví dụ bên dưới là quy ước học tập, không phải tiêu chuẩn ngành. Nếu khách gia hạn, cần lưu hạn cũ, hạn mới, người phê duyệt và thời điểm có hiệu lực. Gia hạn không được xóa việc trước đó đã quá hạn.

### 3.2. Nhóm dữ liệu tối thiểu

**Hồ sơ tài sản** nên có mã tài sản, loại, chủ sở hữu, đơn vị quản lý, các mã thay thế hợp lệ, bộ thành phần đang hiệu lực và điều kiện được phép cấp phát. Không ghi đè chủ sở hữu chỉ vì tài sản xuất hiện tại kho khác.

**Dòng cấp phát theo chu kỳ** cần mã tài sản hoặc nhóm tài sản, mã chu kỳ, kiện/vận đơn hoặc công việc được phục vụ, điểm đi, điểm dự kiến nhận lại, bên giữ ban đầu, thời điểm cấp phát và người xác nhận. Một tài sản không được đồng thời có hai chu kỳ sử dụng chưa giải phóng, trừ mô hình dùng chung đã được định nghĩa rõ; không dùng ngoại lệ mơ hồ để bỏ qua xung đột.

**Nghĩa vụ thu hồi** cần bên phải trả, danh sách tài sản và số lượng, mốc tạo nghĩa vụ, hạn trả, điểm trả hợp lệ, điều kiện hoàn thành và liên kết đến thay đổi đã phê duyệt. Thông tin liên hệ chỉ thu thập ở mức cần thiết cho việc lấy lại tài sản.

**Biên bản bàn giao** cần bên giao, bên nhận, địa điểm, danh sách xác nhận thực tế, phần từ chối hoặc chưa kiểm, tình trạng quan sát, thời điểm và bằng chứng. Cần lưu danh tính cá nhân thao tác cùng đơn vị họ đại diện; tên đơn vị không thay thế được người xác nhận.

**Bản ghi chênh lệch** cần tài sản liên quan, kỳ đối chiếu hoặc lần bàn giao, chênh lệch dự kiến/thực tế, bên đang chờ xác minh, bằng chứng, người xử lý và quyết định cuối. “Chưa thấy mã” và “đã xác nhận mất” là hai kết luận khác nhau.

## 4. Mô hình trạng thái: nhiều chiều thay cho một nhãn duy nhất

### 4.1. Bốn chiều cần theo dõi riêng

| Chiều theo dõi | Ví dụ giá trị | Ý nghĩa |
|---|---|---|
| Nơi có mặt và bên giữ chịu trách nhiệm | Kho A, lái xe B, khách C; hoặc chưa xác nhận | Hỗ trợ truy tìm và xác định bên phải giải trình |
| Giai đoạn chu kỳ | Đang cấp phát, đang phục vụ giao hàng, chờ thu, đang thu về, đã nhận lại | Tài sản đang ở đoạn nào của một lần sử dụng |
| Điều kiện xuất dùng | Chờ kiểm, sẵn sàng, đang chứa hàng, giữ để xử lý chênh lệch, cần xử lý hư hỏng | Có được phép cấp phát tiếp hay chưa |
| Tình trạng nghĩa vụ | Chưa đến hạn, đến hạn, quá hạn, trả một phần, hoàn tất, đóng theo quyết định | Bên phải trả còn nghĩa vụ gì |

“Quá hạn” là kết quả so hạn cam kết với nghĩa vụ còn mở tại thời điểm đánh giá, không phải một vị trí. “Hỏng” không cho biết tài sản đang ở kho nào. Một tài sản đã nhận lại có thể còn chờ kiểm; một tài sản tại kho vẫn có thể đang giữ kiện hàng chưa được phép tháo dỡ. Mô hình dữ liệu phải biểu diễn được những tổ hợp này.

Trách nhiệm và vị trí cũng có thể tạm thời khác nhau: có bằng chứng tài sản ở cổng kho nhưng kho chưa xác nhận nhận đủ. Hệ thống nên thể hiện vị trí quan sát mới nhất và bên giữ chịu trách nhiệm đã được xác nhận, kèm chênh lệch đang mở. Không lặng lẽ chuyển trách nhiệm chỉ dựa vào vị trí thiết bị quét.

### 4.2. Luồng bình thường của một chu kỳ

```mermaid
flowchart TD
    A["Sẵn sàng tại kho"] --> B["Cấp phát có xác nhận, mở chu kỳ"]
    B --> C["Bàn giao qua các điểm trung chuyển"]
    C --> D{"Bên nhận chấp nhận tài sản?"}
    D -->|Có| E["Giao tài sản và kích hoạt nghĩa vụ trả"]
    E --> F["Lập yêu cầu thu hồi"]
    F --> G["Nhận phần thực tế từ bên trả"]
    G --> H["Vận chuyển về điểm nhận được phép"]
    D -->|Không| H
    H --> I["Kho xác nhận nhận và đối chiếu từng dòng"]
    I --> J{"Đủ điều kiện cấp phát tiếp?"}
    J -->|Chưa| K["Chờ xử lý hàng còn trong thùng, kiểm hoặc xác minh"]
    K --> J
    J -->|Đủ và được duyệt| L["Cho phép tái sử dụng và giải phóng chu kỳ"]
```

Đây là luồng tham chiếu, không buộc mọi tài sản phải đi qua khách. Tài sản đi cùng kiện bị từ chối có thể theo luồng quay lại kho mà không tạo nghĩa vụ trả cho người nhận. Thiết bị cấp cho nhân viên giao nhận có nghĩa vụ trả của nhân viên hoặc đơn vị sử dụng, không phải của khách mua hàng.

Cần định nghĩa hai mốc đóng riêng:

- **Hoàn thành nghĩa vụ của bên trả:** bên nhận có thẩm quyền đã chấp nhận đúng phần tài sản được trả hoặc đã có quyết định xử lý thay thế hợp lệ.
- **Tài sản sẵn sàng cho lần cấp phát mới:** đã về vị trí được cấp phát, qua bước kiểm cần thiết, không còn giữ hàng và không bị khóa bởi chênh lệch.

Trả xong chưa chắc dùng ngay được. Ngược lại, đóng hồ sơ theo quyết định xử lý thất lạc không có nghĩa là tài sản xuất hiện trong tồn sẵn sàng.

### 4.3. Ma trận chuyển trạng thái trọng yếu

| Sự kiện được xác nhận | Điều kiện trước | Kết quả được phép | Điều không được suy ra |
|---|---|---|---|
| Kho cấp tài sản | Tài sản sẵn sàng, đúng quyền cấp, chưa bị gán chu kỳ khác | Mở chu kỳ, chuyển bên giữ sang bên nhận đã xác nhận | Hàng đã giao cho khách |
| Người nhận chấp nhận tài sản đi kèm | Có dòng tài sản, bên nhận hợp lệ và bằng chứng | Chuyển bên giữ; kích hoạt nghĩa vụ trả theo dịch vụ | Mọi kiện trên vận đơn đều giao thành công |
| Tạo lệnh thu hồi | Nghĩa vụ còn mở | Ghi lịch và người phụ trách thu | Tài sản đã rời khách |
| Nhân viên thu nhận được một phần | Liệt kê chính xác phần đã nhận và phần chưa nhận | Chuyển trách nhiệm phần có thật, giữ mở phần thiếu | Đã thu đủ bộ hoặc đủ lệnh |
| Kho nhận tài sản từ tuyến | Có bàn giao hợp lệ và danh sách thực nhận | Ghi nhận tại kho, chuyển chờ kiểm hoặc đang giữ hàng | Tài sản sẵn sàng, tiền đã đối soát |
| Kiểm đạt, cho phép dùng tiếp | Đã nhận, kiểm đủ điều kiện và được phân quyền | Đưa vào tồn có thể cấp phát, giải phóng chu kỳ cũ theo quy tắc | Xóa lịch sử thiếu hoặc hư hỏng trước đó |
| Phê duyệt đóng ngoại lệ | Có hồ sơ và người duyệt đúng thẩm quyền | Đóng nghĩa vụ theo lý do, xử lý sổ tương ứng | Ghi giả một lần nhận lại vật lý |

## 5. Thiết kế các điểm bàn giao trong kho và trên tuyến

### 5.1. Cấp phát, đóng kiện và chia kiện

Khi xuất tài sản, phải ghi rõ tài sản phục vụ kiện nào hoặc công việc nào. Việc gắn liên kết nên xảy ra tại điểm vận hành có thể kiểm chứng, chẳng hạn khi nhân viên đóng kiện xác nhận đặt hàng vào thùng. Quét vận đơn rồi quét hàng loạt tài sản không kiểm soát có thể tạo liên kết sai giữa các kiện của cùng một đơn.

Khi chia kiện hoặc thay vật chứa:

- Ghi nhận việc tháo liên kết tài sản cũ và gắn liên kết mới bằng sự kiện có người thực hiện, thời điểm và lý do.
- Giữ lịch sử tài sản từng chứa kiện; không sửa ngược một dòng hiện tại làm mất dấu trung chuyển.
- Chỉ giải phóng tài sản cũ khi đã xác nhận lấy hết hàng, nhận đủ thành phần và kiểm điều kiện cấp phát.
- Không tự tạo thêm nghĩa vụ trả cho khách chỉ vì kiện được chia thành hai trên hệ thống.

Ví dụ một kiện được tách thành hai tại trung tâm trung chuyển và cần thêm thùng. Số kiện tăng từ một lên hai không đủ để quyết định tài sản tăng tương ứng. Phải có dòng cấp phát thùng bổ sung và bằng chứng bên nhận thùng đó. Nếu dùng lại thùng của một chu kỳ khác chưa đóng, hệ thống cần cảnh báo xung đột thay vì âm thầm đổi vận đơn của thùng.

### 5.2. Trung chuyển và thuê ngoài

Bảng kê xuất cần phân biệt “dự kiến giao” với “bên nhận đã chấp nhận”. Mỗi lần chuyển tuyến hoặc chuyển đơn vị vận chuyển phải xác nhận theo tài sản hoặc số lượng trong nhóm đã thống nhất. Người nhận có thể chấp nhận một phần và nêu rõ phần chưa nhận.

Đối với đối tác chỉ gửi số tổng, BA phải làm rõ mức chứng minh có thể đạt được. Nếu yêu cầu truy từng số sê-ri nhưng đầu vào chỉ có “10 thùng”, đó là khoảng trống nghiệp vụ và dữ liệu. Không được lấp khoảng trống bằng cách tự chọn 10 mã trong hệ thống. Có thể cần bước đối chiếu tại điểm giao hoặc giữ trạng thái chờ xác nhận chi tiết, theo chính sách đã duyệt.

### 5.3. Giao hàng và tạo nghĩa vụ thu hồi

Bằng chứng giao hàng cần tách kết quả hàng hóa và kết quả tài sản. Một xác nhận có thể chứa:

- Kiện được nhận, kiện bị từ chối và lý do theo từng kiện.
- Tài sản được giao tạm cho người nhận và tài sản được lấy lại ngay.
- Người hoặc đơn vị nhận tài sản, tư cách đại diện theo quy trình.
- Hạn trả, điểm trả và danh sách tài sản phải trả.
- Số tiền COD thực thu cùng căn cứ thu, nếu dịch vụ có thu hộ.

Nếu tài sản được lấy lại ngay tại cửa sau khi giao hàng, phải có sự kiện nhận lại. Không coi “không còn ở khách” là một suy luận từ loại dịch vụ. Nếu một kiện bị từ chối, tài sản vẫn đi cùng kiện đó chưa chuyển trách nhiệm cho người nhận chỉ vì các kiện khác được nhận thành công.

### 5.4. Lấy lại và nhận tại kho

Trước khi đi thu, nhân viên cần thấy nghĩa vụ còn mở, danh sách dự kiến, địa chỉ đã xác minh và thông tin lần thu trước. Sau khi đến điểm, ghi kết quả có cấu trúc: thu đủ, thu một phần, không có tài sản để nhận, không gặp bên trả hoặc tài sản không khớp. Một lý do không thành công không được làm tài sản biến mất khỏi danh sách còn phải theo dõi.

Tại kho, thao tác nhận lại nên tách ba việc:

1. **Nhận thực tế:** mã nào và số lượng nào có mặt, ai đã bàn giao.
2. **Đối chiếu:** đúng nghĩa vụ không, đúng chủ sở hữu không, có đủ thành phần không, có đang chứa hàng không.
3. **Quyết định khả dụng:** ai có quyền xác nhận đủ điều kiện cấp phát hoặc chuyển xử lý.

Một tài sản có thể được nhận vào khu vực chờ xác minh dù mã chưa xác định. Cần tạo tham chiếu tạm theo quy trình, lưu bằng chứng và không tính là tài sản sẵn sàng. Khi nhận diện được, liên kết hồ sơ tạm với mã chính và kiểm soát việc gộp để không đếm hai lần.

## 6. Nhật ký quét mã và các sự kiện đến không đúng kỳ vọng

### 6.1. Quét mã là quan sát, không phải toàn bộ giao dịch

Một lần quét giúp nhận diện tài sản tại một điểm thao tác. Để chuyển trách nhiệm, còn cần ngữ cảnh bàn giao: bên giao, bên nhận, quyền của người xác nhận và chứng từ liên quan. Cùng mã thùng được quét tại kho có thể là kiểm kê, tiếp nhận, kiểm lại hoặc xuất kho; hệ thống không được đoán mục đích chỉ từ vị trí quét.

Một sự kiện tối thiểu nên lưu:

| Nhóm trường | Dữ liệu cần cho điều tra nghiệp vụ |
|---|---|
| Nhận diện | Mã sự kiện duy nhất, loại sự kiện, mã tài sản, mã chu kỳ |
| Ngữ cảnh | Lệnh cấp phát/thu hồi, lần bàn giao, kiện/vận đơn nếu liên quan |
| Người và nơi | Người thao tác, đơn vị đại diện, bên giao, bên nhận, địa điểm |
| Thời gian | Thời điểm thực tế được báo cáo, thời điểm hệ thống nhận, múi giờ hoặc quy ước giờ |
| Nguồn | Thiết bị/ứng dụng gửi, số thứ tự cục bộ nếu có, cờ ngoại tuyến |
| Kiểm chứng | Liên kết bằng chứng, kết quả xác thực, trạng thái chờ duyệt hoặc đã chấp nhận |
| Thay đổi | Tài sản và thành phần được chấp nhận, phần bị từ chối, lý do |
| Kiểm soát | Mã sự kiện tiền nhiệm hoặc tham chiếu bàn giao, hồ sơ điều chỉnh/phê duyệt |

Không dùng riêng thời gian điện thoại để chọn sự kiện “đúng nhất”: đồng hồ có thể sai và sự kiện có thể nhập muộn. Cần đối chiếu chu kỳ, quan hệ trước-sau, bên đang chịu trách nhiệm và bằng chứng.

### 6.2. Quét trùng và gửi lại

Phân biệt hai tình huống:

- **Cùng một sự kiện được gửi lại:** thiết bị mất phản hồi nên gửi lại cùng mã. Hệ thống trả lại kết quả đã xử lý, không chuyển trách nhiệm, tăng số lượng hoặc đóng nghĩa vụ lần thứ hai.
- **Hai sự kiện khác mã nhưng cùng nghiệp vụ nhận lại:** nhân viên quét lần nữa hoặc hai thiết bị cùng nhận. Hệ thống kiểm tra cùng tài sản, chu kỳ và lần bàn giao để cảnh báo hoặc ghi quan sát bổ sung. Không mặc định hai mã sự kiện khác nhau là hai chiếc đã trả.

Chỉ nhìn “mã tài sản + trong vòng vài phút” là chưa đủ để xóa một sự kiện, vì cùng tài sản có thể hợp lệ đi qua nhận hàng rồi kiểm kê. Cần dùng loại nghiệp vụ và tham chiếu bàn giao. Nhật ký giữ dấu sự kiện bị coi là trùng và lý do, nhưng chỉ có một tác động được chấp nhận lên sổ tài sản.

### 6.3. Cập nhật sai thứ tự

Giả sử kho đã nhận lại thùng lúc 12:00. Đến 12:06, thiết bị tuyến mới đồng bộ sự kiện rời điểm giao được ghi nhận lúc 10:10. Không được dùng thời điểm đến hệ thống để đưa thùng từ kho trở lại trên xe.

Cách xử lý cần quy định:

1. Ghi nhận sự kiện đến muộn và kiểm tra nó thuộc chu kỳ nào.
2. Nếu sự kiện hợp lệ bổ sung lịch sử, gắn vào chuỗi tương ứng nhưng không làm lùi trạng thái hiện tại đã được chứng minh.
3. Nếu thiếu sự kiện tiền nhiệm hoặc xung đột bên giữ, đưa vào hàng chờ xác minh, không tự ép chuỗi theo đồng hồ.
4. Chỉ điều chỉnh kết quả đang có qua giao dịch sửa sai được phân quyền, giữ liên kết đến chứng cứ và sự kiện bị thay thế.

Sự kiện của chu kỳ cũ đến sau khi tài sản đã được cấp phát lần mới không được cập nhật chu kỳ mới. Đây là lý do mã tài sản đơn lẻ không đủ làm khóa của mọi nghiệp vụ.

### 6.4. Mất kết nối và thao tác ngoại tuyến

Khi ngoại tuyến, ứng dụng có thể lưu danh sách nhận thực tế và bằng chứng tại thiết bị theo quy trình được cho phép. Nhân viên cần nhìn thấy “đã ghi tại thiết bị, chờ xác nhận hệ thống”, không nhìn thấy một trạng thái hoàn tất giống hệt giao dịch đã được chấp nhận.

Sau khi kết nối lại:

- Gửi lại cùng mã sự kiện, không tạo mã mới mỗi lần thử.
- Kiểm tra quyền thao tác, chu kỳ còn hiệu lực và xung đột cấp phát/nhận lại.
- Báo kết quả từng dòng, vì một lệnh có thể có dòng được chấp nhận và dòng cần đối chiếu.
- Giữ các dòng chưa đồng bộ trong danh sách xử lý; không tự xóa bằng chứng chỉ vì giao dịch bị từ chối.
- Không dùng một xác nhận ngoại tuyến chưa kiểm chứng để cho kho khác cấp phát ngay cùng tài sản. Việc sử dụng trước khi đồng bộ, nếu vận hành thực sự cần, phải là một ngoại lệ có người chịu trách nhiệm và được phê duyệt riêng.

Nếu không có bằng chứng đủ để xác định bên nhận, BA cần thiết kế trạng thái chờ xác minh cùng người xử lý. “Cho dữ liệu chạy tiếp rồi sửa sau” mà không có người chịu trách nhiệm sẽ làm đứt chuỗi bàn giao.

### 6.5. Sửa sai sau khi đã chốt bàn giao

Không cho phép sửa trực tiếp mã tài sản trên biên bản đã xác nhận mà mất lịch sử. Ví dụ nhập nhầm `T-01` thành `T-10` cần giao dịch điều chỉnh: nêu bản ghi gốc, mã đúng, lý do, bằng chứng, người đề nghị và người duyệt theo thẩm quyền. Việc sửa phải kiểm tra ảnh hưởng đến cả hai tài sản và các chu kỳ tiếp theo, không chỉ dòng đang hiển thị.

Nếu kỳ đối chiếu đã khóa, giao dịch điều chỉnh phải xuất hiện trong báo cáo điều chỉnh của kỳ theo quy tắc nội bộ. Không tạo một lần nhận giả có thời gian lùi để làm báo cáo cũ trông khớp.

## 7. Thu hồi một phần, chênh lệch và tiền thu hộ

### 7.1. Hoàn thành ở cấp dòng trước khi hoàn thành ở cấp lệnh

Với tài sản định danh riêng, mỗi dòng có kết quả của riêng nó. Lệnh thu hồi chỉ được đóng khi mọi dòng bắt buộc đã được chấp nhận hoặc đã có quyết định xử lý thay thế đủ thẩm quyền. Nhãn “thu đủ” chỉ áp dụng khi đã nhận đủ vật lý; nếu có dòng giải trừ bằng quyết định, kết quả đóng phải thể hiện ngoại lệ đó. Một dòng đóng theo quyết định thất lạc cần giữ nhãn kết quả đó, không ghi “đã nhận lại”.

Với tài sản quản lý theo số lượng, đối chiếu phải cùng loại, cùng chủ sở hữu và cùng điều kiện quy đổi được phê duyệt:

```text
Số lượng còn phải trả
= Số lượng phát sinh nghĩa vụ
+ Số lượng bổ sung đã được chấp thuận
- Số lượng trả đã được chấp nhận
- Số lượng được giải trừ bằng quyết định hợp lệ
```

Số giải trừ cần báo cáo riêng với số nhận lại vật lý. Không gộp thùng và khóa thành “hai món” để coi trả hai thùng là bù được một thùng và một khóa.

### 7.2. Phân loại chênh lệch để giao đúng người xử lý

| Tình huống | Cách ghi nhận ban đầu | Điều kiện xử lý tiếp |
|---|---|---|
| Thiếu thành phần trong bộ | Nhận phần có thật, mở dòng thiếu | Xác minh bên giữ thành phần và lịch sử bàn giao |
| Nhận thừa tài sản không có trong lệnh | Ghi nhận ngoại lệ và chủ sở hữu nếu xác định được | Tìm đúng nghĩa vụ hoặc xin chấp thuận nhận ngoài lệnh |
| Mã đọc không được | Giữ tham chiếu tạm và bằng chứng | Nhận diện có kiểm soát trước khi hợp nhất hồ sơ |
| Tài sản khác chủ sở hữu | Tách khỏi tồn có thể cấp phát | Xác minh quyền nhận và phương án chuyển trả |
| Thùng còn hàng | Nhận cả liên kết với kiện thực tế | Chờ xử lý hàng hóa và xác nhận tháo liên kết |
| Có dấu hiệu hư hỏng ảnh hưởng sử dụng | Nhận với mô tả và bằng chứng, khóa xuất dùng | Vai trò chuyên trách đánh giá, người có quyền phê duyệt hướng xử lý |
| Không tìm thấy tài sản ở điểm dự kiến | Mở hồ sơ xác minh, không kết luận mất ngay | Đối chiếu lần bàn giao được chấp nhận gần nhất, kiểm kê và bằng chứng liên quan |

Bên giữ được xác nhận gần nhất là điểm bắt đầu truy xét, không phải kết luận tự động về bồi hoàn. Muốn quy trách nhiệm phải xem cả phần nhận bị từ chối, đại diện nhận, thời điểm hiệu lực, lỗi ghi nhận và kết quả xác minh. BA cần thể hiện quyền phê duyệt quyết định, không đưa một quy tắc thu tiền suy đoán vào luồng quét mã.

### 7.3. COD, tiền đặt cọc và phí tài sản là ba luồng khác nhau

COD là tiền thu hộ hàng hóa theo chỉ dẫn thu đã được chấp thuận. Đặt cọc tài sản hoặc phí liên quan, nếu dịch vụ có, cần có mã khoản thu, bên thụ hưởng, chứng từ và quy tắc đối soát riêng. Thu được tiền không chứng minh đã nhận tài sản, còn nhận lại tài sản không chứng minh đã hoàn cọc.

Các kiểm soát quan trọng:

- Không tự trừ giá trị thùng thiếu vào COD phải nộp.
- Không tự cộng phí tài sản vào COD của kiện khi chưa có căn cứ và phê duyệt thích hợp.
- Không dùng tiền đặt cọc đã thu để tự đóng nghĩa vụ vật lý; nếu có quyết định chuyển đổi nghĩa vụ, phải lưu quyết định và giao dịch tiền riêng.
- Nếu dịch vụ cho giao một phần, cần chỉ dẫn rõ số COD được thu cho phần giao thành công. Không tự chia theo số kiện hoặc chia đều giá trị vận đơn.
- Lệch tiền phải mở hồ sơ đối soát tiền; thiếu tài sản phải mở hồ sơ tài sản. Có thể liên kết hai hồ sơ nhưng không dùng việc đóng hồ sơ này để đóng hồ sơ kia.

Ví dụ một lệnh thu về có đủ hai thùng nhưng nhân viên nộp tiền thiếu. Kho vẫn ghi nhận hai thùng đã nhận nếu bằng chứng đủ; bộ phận đối soát theo dõi khoản tiền lệch riêng. Giữ giả trạng thái “chưa thu thùng” để ép nộp tiền sẽ làm sai tồn kho và truy vết trách nhiệm.

## 8. Sản phẩm mẫu: giao một phần, đồng bộ muộn, trả thiếu phụ kiện

### 8.1. Dữ kiện và quy ước của tình huống

Đây là tình huống giả lập độc lập dùng để phân tích quy tắc, không đại diện cho chính sách dịch vụ thực tế.

- Đơn `DH-481`, vận đơn `VD-481` gồm hai kiện hàng gia dụng thông thường, không nguy hiểm: `K-481-01` và `K-481-02`.
- Kiện 01 dùng thùng `T-01` và khóa tháo rời `KH-01`; kiện 02 dùng `T-02` và `KH-02`. Bốn mã đều quản lý riêng, thuộc cùng đơn vị sở hữu.
- Chính sách giả lập cho phép giao từng kiện. Chỉ dẫn COD đã duyệt là 350.000 đồng cho kiện 01 và 250.000 đồng cho kiện 02; tổng nếu giao cả hai là 600.000 đồng. Không có khoản đặt cọc hoặc phí tài sản trong ví dụ.
- Bên nhận chỉ có nghĩa vụ trả tài sản mà họ đã chấp nhận giữ. Với kiện 01, hai tài sản phải được bên thu có thẩm quyền nhận lại trước hoặc đúng 16:00 ngày 15/08. Kho vẫn phải kiểm trước khi cho dùng tiếp.
- Mọi mốc giờ trong tình huống dùng cùng giờ địa phương. Mỗi lần nhận dưới đây đều có xác nhận đúng thẩm quyền cho những dòng được nêu; dòng không nêu là chưa xác nhận.

| Thời điểm | Sự kiện đã có bằng chứng |
|---|---|
| 14/08, 08:00 | Kho cấp đủ bốn tài sản cho nhân viên tuyến, gắn đúng từng kiện |
| 14/08, 10:00 | Lần giao `LG-481-01`: khách nhận kiện 01 và chấp nhận giữ `T-01`, `KH-01`; từ chối kiện 02. Nhân viên thu đúng 350.000 đồng |
| 14/08, 10:10 | Nhân viên ghi ngoại tuyến việc rời điểm giao cùng kiện 02, `T-02`, `KH-02` |
| 14/08, 12:00 | Kho nhận kiện 02 còn trong `T-02` và xác nhận nhận `T-02`; chưa xác nhận `KH-02` vì chưa tìm thấy khóa trong kiểm đếm |
| 14/08, 12:06 | Sự kiện ngoại tuyến 10:10 mới đến hệ thống |
| 14/08, 12:10 | Thiết bị gửi lại đúng mã sự kiện nhận `T-02` lúc 12:00 |
| 14/08, 13:00 | Kho tìm được `KH-02`, lập xác nhận nhận bổ sung với bằng chứng; sau bước kiểm và phê duyệt, khóa được tách khỏi bộ và đưa vào tồn sẵn sàng |
| 15/08, 15:00 | Nhân viên thu nhận `T-01` từ khách; khách chưa trả `KH-01` |
| 15/08, 16:00 | Kho nhận `T-01`, hoàn tất kiểm và cho phép dùng tiếp. `T-02` vẫn chứa kiện 02 đang chờ xử lý hàng hoàn |
| 15/08, 16:30 | Chưa có xác nhận nhận `KH-01`. Bảng kê thu hộ cho thấy phải nộp 350.000 đồng nhưng đã nộp 330.000 đồng, không có điều chỉnh được duyệt |

### 8.2. Câu hỏi phân tích

1. Ở cuối tình huống, trạng thái hàng hóa, tài sản và tiền có cùng kết quả hoàn tất không?
2. Sự kiện đến lúc 12:06 có được chuyển `T-02` trở lại trên tuyến không?
3. Bản gửi lại lúc 12:10 có được tăng số lượng thùng đã nhận không?
4. Vì kho nhận `T-02`, có thể đóng ngay dòng `KH-02` lúc 12:00 không?
5. Lệnh thu `T-01`, `KH-01` có hoàn tất sau khi kho cho dùng lại `T-01` không?
6. Có thể lấy chênh lệch COD làm căn cứ coi khách chưa trả thùng hoặc thu thêm phí khóa không?
7. Tồn sẵn sàng tại 16:30 là bao nhiêu theo từng loại tài sản?

### 8.3. Kết quả phân tích đầu-cuối

**Hàng hóa:** lần giao có kết quả một phần. Kiện 01 đã giao; kiện 02 bị từ chối và đã được kho nhận lại nhưng vẫn chờ xử lý hàng hoàn. Không ghi toàn bộ vận đơn “giao thành công”, cũng không ghi nhận thu hồi tài sản như một lần khách trả hàng của kiện 01.

**Chuỗi `T-02`:** sự kiện 10:10 bổ sung lịch sử đã rời điểm giao, không làm lùi kết quả kho nhận lúc 12:00. Bản gửi lại cùng mã lúc 12:10 không tạo lần nhập kho thứ hai. Tài sản đang ở kho nhưng chưa sẵn sàng vì vẫn chứa kiện 02.

**Chuỗi `KH-02`:** lúc 12:00 phải còn một chênh lệch chưa xác nhận. Việc nhận thùng không đủ để nhận khóa. Xác nhận bổ sung 13:00 đóng phần thiếu tương ứng và giữ lịch sử chênh lệch; không sửa biên bản 12:00 thành nhận đủ từ đầu. Sau kiểm và phê duyệt đã nêu, khóa có thể thuộc tồn sẵn sàng.

**Chuỗi `T-01`, `KH-01`:** thu hồi mới hoàn thành một phần. `T-01` đã được nhận và cho dùng tiếp; `KH-01` vẫn ở nghĩa vụ của khách theo bằng chứng cuối. Đến 16:30, hạn 16:00 đã qua nên dòng khóa quá hạn 30 phút trong tình huống này. Chưa có đủ căn cứ gọi khóa là mất hoặc tự lập khoản bồi hoàn.

**Tiền:** số COD phải nộp cho phần giao được là 350.000 đồng, không phải 600.000 đồng. Chênh lệch chưa nộp là:

```text
350.000 - 330.000 = 20.000 đồng
```

Mở hồ sơ lệch COD 20.000 đồng, gắn bảng kê và chứng từ. Không trừ khoản đó vào tài sản hoặc lấy lý do thiếu khóa để làm biến mất khoản COD còn phải nộp.

**Tồn theo loại tại 16:30:**

| Loại | Tổng tài sản theo dõi trong ví dụ | Sẵn sàng | Đang giữ hàng tại kho | Chưa thu hồi |
|---|---:|---:|---:|---:|
| Thùng | 2 | 1 (`T-01`) | 1 (`T-02`) | 0 |
| Khóa | 2 | 1 (`KH-02`) | 0 | 1 (`KH-01`) |

Kho có hai tài sản sẵn sàng nhưng không có “hai bộ thùng và khóa”. Nếu danh mục cho phép lắp `T-01` với `KH-02`, có thể lập một bộ mới sau khi xác nhận tương thích và ghi nhận thay đổi thành phần. Nếu chưa có quy tắc đó, không tự suy ra đã có bộ hợp lệ để xuất.

### 8.4. Sổ kết quả bàn giao và xử lý còn mở

Đây là sản phẩm đầu ra tại mốc 16:30 ngày 15/08 của đúng tình huống trên. Mỗi dòng giữ mã tài sản riêng; các tiêu chí AC-03 đến AC-15 ở mục 9 là bộ kiểm chứng cho sổ kết quả này.

| Dòng tài sản | Bên giữ đã xác nhận và căn cứ cuối | Kết quả nghĩa vụ / chu kỳ | Khả dụng và việc còn phải làm |
|---|---|---|---|
| `T-01` | Kho, xác nhận nhận 16:00 ngày 15/08 | Nghĩa vụ của khách đã hoàn thành từ lúc bên thu có thẩm quyền nhận 15:00; chu kỳ được giải phóng sau kiểm, phê duyệt tại kho | Sẵn sàng; không giữ mở dòng này vì khóa hoặc tiền còn thiếu |
| `KH-01` | Khách, bằng chứng chấp nhận giữ lúc giao kiện 01 | Nghĩa vụ còn mở, quá hạn 30 phút; chưa được xác nhận thất lạc | Không sẵn sàng; tiếp tục thu hồi hoặc xác minh theo thẩm quyền |
| `T-02` | Kho, xác nhận nhận 12:00 ngày 14/08 | Không phát sinh nghĩa vụ trả của khách vì kiện 02 bị từ chối; chu kỳ chưa giải phóng | Còn giữ kiện 02; chờ xử lý hàng hoàn, xác nhận tháo liên kết và điều kiện xuất dùng |
| `KH-02` | Kho, xác nhận bổ sung 13:00 ngày 14/08 | Đã đóng chênh lệch thiếu tại lần bàn giao 12:00 bằng bản ghi bổ sung; lịch sử thiếu vẫn còn | Sẵn sàng sau khi tách bộ, kiểm và phê duyệt như dữ kiện đã nêu |

Hồ sơ tiền độc lập: bảng kê phải nộp **350.000 đồng**, chứng từ đã nộp **330.000 đồng**, mở lệch COD **20.000 đồng**. Hồ sơ hàng hóa độc lập: kiện 01 giao thành công, kiện 02 chờ xử lý hoàn. Người xử lý hồ sơ tài sản theo dõi khóa còn thiếu; bộ phận đối soát theo dõi tiền; kho theo dõi thùng đang giữ hàng. Không bên nào được dùng việc đóng hồ sơ của mình để đóng thay hồ sơ khác.

### 8.5. Ba lựa chọn thiết kế và lý do

1. **Đóng nghĩa vụ theo dòng, không theo cả bộ:** `T-01` được nhận đúng hạn nhưng `KH-01` còn mở. Thiết kế này bảo toàn việc đã làm được và chỉ ra đúng phần cần thu tiếp, thay vì giữ sai trách nhiệm đối với thùng hoặc báo thu đủ bộ.
2. **Dùng chu kỳ và quan hệ bàn giao để xử lý nhật ký:** sự kiện 10:10 đến muộn chỉ bổ sung lịch sử; gửi lại sự kiện nhận 12:00 không thêm một lần nhập. Nhờ đó tồn và bên giữ tại kho không bị đảo ngược bởi thứ tự đồng bộ hoặc đếm trùng bởi thiết bị.
3. **Tách khả dụng, nghĩa vụ và tiền:** `T-02` có mặt nhưng chưa cấp được, `KH-01` quá hạn nhưng chưa thể kết luận mất, và COD vẫn lệch 20.000 đồng. Các chiều độc lập giúp kho, giao nhận và đối soát xử lý đúng công việc, không bù trừ giả để làm một trạng thái chung “hoàn tất”.

Ngoại lệ trả thiếu phụ kiện được xử lý bằng xác nhận từng phần và giữ nghĩa vụ khóa; ngoại lệ sự kiện đến muộn được xử lý bằng lịch sử có kiểm chứng, không sửa lùi bên giữ. Nếu sau mốc cắt có thêm bằng chứng hoặc quyết định, phải ghi giao dịch tiếp theo, không sửa kết quả tại mốc cắt như thể đã biết trước.

## 9. Từ quy tắc nghiệp vụ đến tiêu chí nghiệm thu

Các tiêu chí sau dùng mô hình quản lý từng tài sản và chính sách giả lập của bài. Khi áp dụng thực tế, cần thay hạn trả, thẩm quyền và điều kiện chấp nhận bằng quy tắc đã thống nhất với vận hành.

| Mã | Cho trước | Khi | Kết quả phải quan sát được |
|---|---|---|---|
| AC-01 | `T-01` sẵn sàng, chưa có chu kỳ hoạt động | Kho cấp và bên nhận xác nhận | Mở đúng một chu kỳ; ghi bên giữ, vị trí, bằng chứng và người thao tác |
| AC-02 | `T-01` đang thuộc một chu kỳ chưa giải phóng | Có lệnh cấp cho kiện khác | Không cấp âm thầm; báo xung đột và giữ nguyên nghĩa vụ cũ |
| AC-03 | Vận đơn có hai kiện và chỉ dẫn COD theo kiện đã duyệt | Chỉ giao được kiện 01 | Chỉ đánh dấu kiện 01 giao thành công; chỉ tạo nghĩa vụ với tài sản khách nhận; chỉ dẫn thu của phần giao là 350.000 đồng |
| AC-04 | Lệnh thu có thùng và khóa định danh riêng | Nhân viên chỉ nhận thùng | Ghi nhận phần thùng; lệnh trả một phần; khóa còn mở, không mất khỏi danh sách cần thu |
| AC-05 | Một sự kiện nhận đã xử lý thành công | Thiết bị gửi lại cùng mã sự kiện | Trả kết quả cũ; không tăng số lượng, không tạo biên bản hoặc tác động tiền thứ hai |
| AC-06 | Tài sản đã được nhận trong lần bàn giao | Thiết bị khác gửi mã sự kiện mới cho cùng thao tác nhận | Phát hiện trùng nghiệp vụ để xử lý theo quy tắc; không nhận cùng tài sản lần hai |
| AC-07 | Kho đã xác nhận nhận tài sản | Sự kiện rời điểm giao cũ mới đồng bộ | Lưu lịch sử đến muộn nếu hợp lệ; không đổi bên giữ về nhân viên tuyến |
| AC-08 | Sự kiện thuộc chu kỳ cũ, tài sản đã có chu kỳ mới | Sự kiện đó đến muộn | Không tác động chu kỳ mới; hiển thị kết quả xử lý và tham chiếu chu kỳ cũ |
| AC-09 | Thiết bị không có kết nối | Nhân viên ghi nhận thu hồi | Hiển thị chờ đồng bộ; lưu mã sự kiện và bằng chứng; không hiển thị như đã được hệ thống trung tâm chấp nhận |
| AC-10 | Một lô đồng bộ có một dòng hợp lệ, một dòng xung đột | Hệ thống xử lý lô | Có kết quả từng dòng và hàng chờ xử lý; dòng lỗi không bị mất hoặc được tính thu đủ |
| AC-11 | Thùng còn chứa kiện đang chờ xử lý hoàn | Kho nhận thùng | Có tồn vật lý nhưng không tăng tồn sẵn sàng; giữ liên kết với kiện |
| AC-12 | Mã thùng cha được quét, khóa con chưa được xác nhận | Kho hoàn tất bước nhận thực tế | Không tự đóng dòng khóa; có thể xác nhận phần thùng và mở chênh lệch |
| AC-13 | `KH-01` chưa trả, hạn trả đã qua | Chạy danh sách nghĩa vụ đến thời điểm kiểm tra | Dòng khóa xuất hiện quá hạn với đúng hạn và bên đang có nghĩa vụ; không kết luận mất |
| AC-14 | Tài sản chưa qua kiểm hoặc đang khóa chênh lệch | Nhân viên yêu cầu cấp phát | Không đưa vào tồn được cấp; chỉ người có quyền mới giải phóng theo điều kiện quy định |
| AC-15 | Đã nhận đủ tài sản, tiền nộp thiếu 20.000 đồng | Đối soát tài sản và COD | Tài sản giữ kết quả nhận đúng; mở lệch tiền 20.000 đồng riêng, không tự bù trừ |
| AC-16 | Biên bản đã chốt nhưng phát hiện sai mã | Người có quyền thực hiện điều chỉnh | Giữ bản gốc, lý do, bằng chứng, người duyệt và ảnh hưởng đến các chu kỳ; không sửa mất dấu |
| AC-17 | Có quyết định đóng nghĩa vụ do thất lạc | Áp dụng quyết định | Ghi đóng theo lý do và thẩm quyền; không tạo sự kiện nhận vật lý hoặc tăng tồn sẵn sàng |

Để nghiệm thu, không chỉ kiểm màn hình cuối. Cần đọc lại chuỗi sự kiện, danh sách dòng bàn giao, tồn theo loại và bên giữ, nghĩa vụ chưa đóng, cùng bảng kê COD. Ví dụ AC-05 có thể cho giao diện đúng số lượng nhưng sổ nhập kho bị ghi hai giao dịch; vì vậy phải kiểm cả tác động nghiệp vụ phía sau.

## 10. Đối chiếu vận hành và chỉ số theo dõi

### 10.1. Các tập đối chiếu nên tách riêng

**Sổ luân chuyển so với kiểm kê:** so theo tài sản/nhóm, chủ sở hữu, địa điểm và điều kiện sử dụng. Tài sản tại kho thuê ngoài không được cộng thành tồn cấp phát của kho hiện tại nếu chưa có quyền điều chuyển.

**Bảng kê bàn giao so với xác nhận nhận:** tìm dòng đã xuất nhưng chưa được phía nhận chấp nhận, dòng nhận thừa và các xác nhận đang thiếu bằng chứng. Đối chiếu số tổng chỉ là bước cảnh báo; hồ sơ chi tiết mới chỉ ra tài sản nào cần tìm.

**Nghĩa vụ thu hồi so với kết quả lấy lại:** bao gồm cả chưa đến hạn, quá hạn, trả một phần và đóng bằng quyết định. Không trộn số đã giải trừ với số đã thu vật lý để làm tỷ lệ thu hồi đẹp hơn.

**Tài sản so với hàng hoàn:** tìm thùng đã về kho nhưng chưa tháo liên kết với kiện, hoặc kiện đã chuyển xử lý nhưng tài sản vẫn bị treo ở trạng thái giữ hàng. Đây là nguồn thiếu tài sản sẵn sàng dù kho nhìn thấy nhiều thùng.

**COD so với bảng kê và tiền nộp:** đối chiếu theo chỉ dẫn thu được duyệt, lần giao có thực thu và chứng từ nộp. Sổ tài sản chỉ cung cấp tham chiếu, không thay thế sổ thu hộ.

### 10.2. Chỉ số phải có mẫu số và mốc cắt rõ ràng

| Chỉ số | Cách diễn giải nên thống nhất | Cảnh báo khi đọc |
|---|---|---|
| Tỷ lệ thu hồi đúng hạn | Số nghĩa vụ hoặc dòng tài sản đến hạn trong kỳ được nhận đúng hạn / tổng số tương ứng đến hạn trong kỳ | Chọn một đơn vị đếm, không trộn lệnh với tài sản; báo riêng thay đổi hạn |
| Tài sản quá hạn đang mở | Số tài sản còn nghĩa vụ trả và đã quá hạn tại mốc kiểm tra | Không đếm các nghĩa vụ chưa đến hạn như quá hạn |
| Thời gian chờ tại kho | Từ lúc kho chấp nhận nhận đến lúc được phép cấp phát lại | Thời gian chờ xử lý hàng còn trong thùng cần thấy riêng |
| Tỷ lệ nhận thiếu bộ | Số lần nhận có thành phần bắt buộc thiếu / số lần nhận bộ thuộc phạm vi đo | Một lần thu một phần có thể có nhiều tài sản thiếu; cần ghi đơn vị đếm |
| Chênh lệch chưa xác minh | Số dòng chênh lệch còn mở, theo tuổi hồ sơ và bên xử lý | Không gộp với số tài sản đã được phê duyệt thất lạc |
| Sự kiện chờ đồng bộ/xác minh | Số sự kiện chưa có kết quả chấp nhận cuối cùng và thời gian chờ | Tăng đột biến có thể phản ánh mạng hoặc thao tác, chưa chắc thất lạc vật lý |

Nếu cần đo thời gian một vòng quay, phải quy định rõ bắt đầu tại cấp phát hay rời kho, kết thúc tại nhận lại hay cho phép dùng tiếp. Cùng một số “ba ngày” nhưng khác mốc sẽ dẫn đến quyết định năng lực kho khác nhau.

Không cộng thùng, khay và thiết bị thành một tỷ lệ sử dụng duy nhất nếu chúng không thay thế được nhau. Nên xem nhu cầu tài sản theo loại, điểm cấp phát và số tài sản thực sự sẵn sàng, thay vì mua thêm chỉ từ tổng số đang ở ngoài kho.

## 11. Những câu hỏi BA cần mang ra hiện trường

Khi quan sát một vòng luân chuyển thực tế, chọn một tài sản và đi theo bằng chứng của nó qua từng điểm, thay vì chỉ hỏi “quy trình tổng thể thế nào”. Các câu hỏi hữu ích gồm:

- Ai đang sở hữu tài sản, ai giữ và ai có nghĩa vụ trả? Ba vai trò này có bị lưu chung trong một trường không?
- Khi giao một phần, nhân viên đánh dấu đến cấp kiện và tài sản hay chỉ đến cấp vận đơn?
- Lúc tài sản được nhận tại cửa kho, ai chịu trách nhiệm nếu bộ phận kiểm đếm chưa kiểm xong?
- Một ảnh chụp hoặc chữ ký đang chứng minh nhận hàng, nhận thùng, nhận đủ bộ hay tất cả? Danh sách tài sản có gắn được với bằng chứng không?
- Nếu thiết bị đồng bộ muộn sau khi tài sản đã về kho, người vận hành nhìn thấy sự kiện đó ở đâu và ai xử lý xung đột?
- Quét lại là để kiểm đếm hay để nhận lần nữa? Giao diện có buộc người dùng chọn đúng nghiệp vụ không?
- Kho khác nhận giúp có được đóng nghĩa vụ của khách không? Nếu được thì khi nào tài sản mới trở thành nguồn cấp cho kho đó?
- Ai được gia hạn, đổi tương đương, sửa mã hoặc đóng ngoại lệ? Có tách người đề nghị và người duyệt theo mức rủi ro không?
- Có khoản thu nào bị trộn vào COD không? Có thể truy từ một khoản thu về đúng nghĩa vụ, chỉ dẫn và chứng từ không?
- Một thùng đang ở kho mà chưa dùng được đang chờ điều gì: hàng bên trong, xác minh thiếu bộ, kiểm hay phê duyệt?

Đầu ra phân tích cần đủ để vận hành trả lời ba câu hỏi ở bất kỳ thời điểm nào: **tài sản nào đang ở đâu và do ai giữ; còn nghĩa vụ gì chưa hoàn thành; điều kiện nào còn thiếu để có thể cấp phát tiếp**. Đơn hàng, kiện hàng, vận đơn, lần giao, chu kỳ tài sản và tiền thu hộ phải liên kết được để truy vết, nhưng không được gộp trạng thái để thay thế cho nhau.

## Lỗi thường gặp và cách sửa

| Lỗi / biểu hiện sai | Nguyên nhân hoặc hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Giao xong kiện thì đánh dấu tài sản “hoàn tất” | Dùng trạng thái hàng thay trạng thái tài sản; mất danh sách thùng khách còn giữ | Ghi kết quả lần giao đến cấp kiện, tạo nghĩa vụ riêng cho tài sản khách chấp nhận. Sai: giao thành công = hết nghĩa vụ; đúng: hàng đã giao, thùng còn chờ thu |
| Quét mã thùng cha để đóng cả khóa có mã riêng | Coi bộ là một mã duy nhất; khóa thiếu biến mất khỏi công nợ tài sản | Chỉ chấp nhận thành phần có xác nhận thực tế; cho nhận thùng và giữ dòng khóa còn mở. Nếu có thao tác nhận cả bộ, phải kiểm đủ và lưu danh sách thành phần |
| Mỗi lần gửi lại tạo một lần nhận mới | Nhầm số thông điệp với số giao dịch; tồn kho tăng dù chỉ có một tài sản | Giữ mã sự kiện khi thử lại và trả kết quả cũ; với hai mã khác nhau cùng nghiệp vụ, đối chiếu tài sản, chu kỳ và lần bàn giao trước khi tạo tác động |
| Lấy sự kiện đến hệ thống sau cùng làm trạng thái hiện tại | Bỏ qua thời điểm thực tế và quan hệ bàn giao; thùng đã ở kho lại bị ghi trên tuyến | Lưu cả hai thời điểm, kiểm tra chu kỳ và bằng chứng tiền nhiệm. Sự kiện rời điểm giao đến muộn chỉ bổ sung lịch sử nếu hợp lệ; xung đột phải chờ xác minh |
| Nhận về kho là đưa ngay vào tồn sẵn sàng | Không kiểm hàng còn bên trong, thiếu phụ kiện hoặc quyền xuất dùng; tài sản có thể bị cấp hai lần | Tách nhận thực tế, đối chiếu và phê duyệt khả dụng; chặn cấp phát thùng còn giữ hàng hoặc chu kỳ chưa giải phóng |
| Trừ tiền thiếu khóa vào COD hoặc giữ giả trạng thái chưa nhận thùng vì COD lệch | Trộn trách nhiệm vật lý với nghĩa vụ tiền; làm sai cả tồn và bảng kê thu hộ | Giữ đúng kết quả nhận tài sản, mở hồ sơ thiếu khóa và hồ sơ lệch COD riêng. Khoản thu/phí mới chỉ phát sinh theo căn cứ, thẩm quyền và chứng từ được duyệt |

## Bài thực hành

Các bài dưới đây là **bốn tình huống giả lập độc lập**, không cộng số liệu hoặc nối chu kỳ với sản phẩm mẫu. Chỉ dùng bao bì chứa phụ kiện gia dụng trơ, không nguy hiểm; mỗi tài sản nêu mã riêng đều quản lý theo từng chiếc.

### Bài 1. Tách kết quả hàng và nghĩa vụ tài sản

Đơn `DH-610`, vận đơn `VD-610` có kiện `K-610-A` dùng thùng `T-610-A` và kiện `K-610-B` dùng thùng `T-610-B`. Kho đã cấp hai thùng cho nhân viên tuyến, chưa có chu kỳ nào khác. Trong lần giao `LG-610-1`, khách nhận kiện A, ký chấp nhận giữ thùng A; từ chối kiện B và không nhận thùng B. Nhân viên mang kiện B cùng thùng B quay về, kho chưa xác nhận nhận. Chỉ dẫn đã duyệt cho phép giao một phần, COD của kiện A là 120.000 đồng, kiện B là 80.000 đồng; nhân viên đã thu 120.000 đồng. Chính sách tạo nghĩa vụ trả khi khách chấp nhận giữ tài sản.

**Đầu ra:** lập bảng hai dòng theo kiện, gồm kết quả giao, bên giữ thùng đã xác nhận, có/không nghĩa vụ trả của khách; kết luận số COD phải thu cho lần giao và việc có thể đóng toàn bộ vận đơn “giao thành công” hay không. Nêu một bằng chứng cần đọc để kiểm chứng từng kết quả.

### Bài 2. Đọc nhật ký gửi lại và sai thứ tự

Thùng `T-32`, chu kỳ `CK-32`, lần bàn giao về kho `BG-32` có các dữ kiện đã kiểm chứng:

| Mã | Thời điểm thực tế | Thời điểm hệ thống nhận | Nội dung |
|---|---|---|---|
| `E-320` | 10:00 | 11:08 | Nhân viên rời điểm trả cùng thùng, ghi ngoại tuyến; thuộc chuỗi trước lần kho nhận |
| `E-321` | 11:00 | 11:01 | Kho xác nhận nhận thùng, bằng chứng hợp lệ, chuyển chờ kiểm |
| `E-321` gửi lại | 11:00 | 11:09 | Cùng mã và cùng nội dung với bản đã chấp nhận |
| `E-322` | 11:00 | 11:10 | Thiết bị thứ hai quét nhận lại đúng thùng, chu kỳ và `BG-32`; được xác minh là cùng thao tác nhận, không có lần xuất xen giữa |

**Đầu ra:** sắp chuỗi nghiệp vụ, lập bảng quyết định xử lý cả bốn dòng theo thứ tự hệ thống nhận, chỉ rõ dòng nào tác động sổ, dòng nào chỉ lưu dấu; kết luận bên giữ, số lần nhận vật lý được tính và điều kiện cấp phát tại 11:10.

### Bài 3. Đối chiếu trả thiếu bộ, hạn trả và COD

Nghĩa vụ `NV-41` gồm thùng `T-41` và khóa tháo rời `KH-41`, cùng chủ sở hữu; phải được nhân viên thu có thẩm quyền nhận trước hoặc đúng 09:00 ngày 06/09, cùng giờ địa phương. Nhân viên nhận và xác nhận đúng `T-41` lúc 08:55, khách chưa trả `KH-41`. Kho nhận thùng rỗng lúc 09:40 và đang chờ kiểm, chưa phê duyệt cấp phát. Tại mốc 10:00 không có sự kiện khác. Bảng kê COD độc lập phải nộp 800.000 đồng, chứng từ đã nộp 780.000 đồng, không có khoản đặt cọc, phí hay điều chỉnh được duyệt.

**Đầu ra:** lập bảng nghĩa vụ và khả dụng của từng tài sản tại 10:00, tính thời gian quá hạn nếu có và chênh lệch COD. Viết hai tiêu chí nghiệm thu Cho trước–Khi–Thì: một cho trả một phần, một cho tiền lệch nhưng tài sản đã được nhận đúng.

### Bài 4. Thiết kế nhận ở kho khác và xử lý tài sản ngoài lệnh

Lệnh `TH-51` yêu cầu thu thùng `X-51`, chu kỳ `CK-51`, thuộc chủ sở hữu O. Chính sách đã duyệt cho phép kho B nhận giúp kho A và đóng nghĩa vụ của khách khi có xác nhận thực nhận hợp lệ. Tuy nhiên tài sản chỉ được cấp phát từ kho A, trừ khi có điều chuyển quyền cấp phát được phê duyệt; nhận ở B chưa tự tạo quyền đó. Sau kiểm tại B lúc 10:00, `X-51` đạt điều kiện tình trạng nhưng chưa có phê duyệt điều chuyển. Khách còn đưa thêm `X-52` của chủ sở hữu P, không có trong lệnh; B chỉ được giữ tạm có chứng từ, chưa có quyền dùng hay cấn trừ. Không có chính sách đổi tương đương.

Sự kiện nhận `X-51` có mã `E-51`, ghi 08:00, ngoại tuyến rồi được trung tâm chấp nhận 09:00 với đầy đủ bằng chứng. Cùng mã được gửi lại 09:01. Đến 09:05 có một sự kiện xuất từ chu kỳ cũ `CK-50` đã đóng được gửi đến; sự kiện này hợp lệ để bổ sung lịch sử của `CK-50`, không phải điều chỉnh `CK-51`.

**Đầu ra:** thiết kế bảng quyết định ít nhất bốn dòng, phủ nhận giúp, gửi lại, sự kiện chu kỳ cũ và tài sản khác chủ; nêu bên giữ, kết quả nghĩa vụ, quyền cấp phát của hai thùng tại 10:00. Viết bốn tiêu chí nghiệm thu tương ứng và nêu chứng từ còn cần để cấp `X-51` tại B.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.**

| Kiện / thùng | Kết quả giao | Bên giữ thùng đã xác nhận | Nghĩa vụ trả của khách | Bằng chứng kiểm tra |
|---|---|---|---|---|
| `K-610-A` / `T-610-A` | Giao thành công | Khách | Có, chỉ với thùng A | Bằng chứng nhận kiện A kèm dòng chấp nhận giữ thùng A và người nhận |
| `K-610-B` / `T-610-B` | Bị từ chối, đang quay về | Nhân viên tuyến | Không | Kết quả từ chối theo kiện và dòng tài sản còn do tuyến giữ; chưa có xác nhận nhận của kho |

COD phải thu là **120.000 đồng**, đã thu đủ cho phần giao; 80.000 đồng của kiện B không được thu trong lần này theo chỉ dẫn đã duyệt. Không ghi toàn bộ vận đơn giao thành công vì chỉ một trong hai kiện được nhận. Bảng kê cấp phát giúp truy nguyên hai thùng, còn bằng chứng giao quyết định phần nào đã chuyển cho khách; một chữ ký không liệt kê dòng tài sản chưa đủ để tự coi cả hai thùng ở khách.

**Bài 2.** Chuỗi thực tế là rời điểm trả 10:00 rồi kho nhận 11:00; thứ tự thông điệp đến không thay được chuỗi này.

| Thứ tự đến | Quyết định | Tác động được chấp nhận |
|---|---|---|
| 11:01, `E-321` | Chấp nhận nhận tại kho vì đủ bằng chứng | Một lần nhận vào kho, bên giữ là kho, chờ kiểm |
| 11:08, `E-320` | Lưu sự kiện đến muộn vào đúng `CK-32` | Bổ sung lịch sử; không đổi bên giữ hiện tại về tuyến |
| 11:09, `E-321` gửi lại | Trả kết quả đã xử lý | Không thêm lần nhận hoặc tăng tồn |
| 11:10, `E-322` | Gắn dấu trùng nghiệp vụ với `BG-32`, giữ tham chiếu và lý do | Không có tác động nhập lần hai dù mã sự kiện khác |

Tại 11:10, kho là bên giữ, **một lần nhận vật lý** được tính. Chưa được cấp phát vì tài sản còn chờ kiểm và chưa có xác nhận khả dụng; nhật ký đủ không thay thế bước đó.

**Bài 3.**

| Tài sản | Nghĩa vụ khách tại 10:00 | Bên giữ đã xác nhận / khả dụng |
|---|---|---|
| `T-41` | Đã trả đúng hạn lúc 08:55, không quá hạn | Kho nhận 09:40; chờ kiểm, chưa sẵn sàng |
| `KH-41` | Còn mở, quá hạn **60 phút** | Khách là bên giữ theo bằng chứng cuối; không sẵn sàng |

`NV-41` trả một phần; tồn sẵn sàng của hai tài sản trong bài là **0**. Không tính thùng trả muộn theo giờ kho nhận vì chính sách lấy mốc bên thu có thẩm quyền chấp nhận. COD còn thiếu **800.000 − 780.000 = 20.000 đồng**, phải mở đối soát riêng, không tự coi đó là phí khóa.

- **AC thực hành 3a:** Cho trước `NV-41` có thùng và khóa định danh riêng; khi bên thu nhận đúng thùng lúc 08:55 nhưng chưa nhận khóa; thì đóng nghĩa vụ dòng thùng đúng hạn, giữ dòng khóa còn mở và lệnh trả một phần, lưu danh sách và bằng chứng thực nhận.
- **AC thực hành 3b:** Cho trước thùng đã nhận hợp lệ và COD phải nộp 800.000 đồng; khi ghi chứng từ 780.000 đồng; thì giữ nguyên kết quả nhận thùng và mở chênh tiền 20.000 đồng, không tự bù trừ hay đổi thùng thành chưa trả.

**Bài 4.**

| Quyết định | Điều kiện | Kết quả và lý do |
|---|---|---|
| Nhận giúp `X-51` | B được quyền nhận, dòng `E-51` đã chấp nhận và có bằng chứng | Đóng nghĩa vụ khách; ghi B giữ tài sản. Quyền nhận và quyền cấp phát là hai quyền khác nhau |
| Gửi lại `E-51` | Mã và nội dung không đổi | Trả kết quả cũ, không tăng tồn vì đây không phải tài sản thứ hai |
| Sự kiện `CK-50` đến muộn | Chu kỳ cũ đã đóng, sự kiện hợp lệ bổ sung lịch sử | Gắn vào `CK-50`, không đổi kết quả nhận hoặc bên giữ trong `CK-51` |
| Giữ tạm `X-52` | Thuộc P, ngoài lệnh, chưa có quyền cấn trừ | Lập dòng giữ tạm và hồ sơ xác minh chủ; không đóng thay nghĩa vụ và không nhập vào tồn được phép dùng của O |

Tại 10:00, B giữ `X-51`, nghĩa vụ khách đã hoàn thành nhưng **chưa được cấp ở B**, dù đã kiểm đạt. Cần chứng từ phê duyệt điều chuyển quyền cấp phát từ A sang B theo chính sách và bước giải phóng chu kỳ/cho phép cấp đã phân quyền. Nếu không được duyệt thì xử lý chuyển về A theo lệnh hợp lệ. B chỉ giữ tạm `X-52`; nghĩa vụ liên quan đến P chưa xác định, không tự tạo hoặc đóng một nghĩa vụ của O. Cả hai chưa làm tăng tồn sẵn sàng được cấp tại B.

Bốn tiêu chí có thể viết:

1. Cho trước B có quyền nhận giúp và `X-51` còn nghĩa vụ; khi `E-51` được chấp nhận; thì đóng đúng dòng nghĩa vụ khách, ghi B giữ nhưng chặn cấp tại B khi chưa được điều chuyển quyền.
2. Cho trước `E-51` đã xử lý; khi gửi lại đúng mã và nội dung; thì trả kết quả cũ và giữ nguyên số giao dịch nhận.
3. Cho trước `CK-51` đã nhận tại B; khi sự kiện hợp lệ của `CK-50` đến muộn; thì bổ sung lịch sử chu kỳ cũ và không đổi bên giữ hay khả dụng của chu kỳ hiện tại.
4. Cho trước `X-52` thuộc P, ngoài lệnh và không có đổi tương đương; khi B nhận giữ tạm; thì có chứng từ riêng, không cấn trừ `TH-51`, không cấp dùng và giao hồ sơ xác minh cho người có thẩm quyền.

Mỗi tiêu chí cần kiểm cả nhật ký, dòng nghĩa vụ và tồn được cấp; chỉ kiểm màn hình “đã nhận” sẽ bỏ sót nguy cơ cấp sai chủ hoặc đếm hai lần.

</details>

## Câu hỏi tự kiểm tra

1. Mã vận đơn có thể thay mã chu kỳ tài sản trong mọi giao dịch thu hồi không? Vì sao?
2. Một ảnh chụp thùng tại cổng kho có tự chứng minh kho đã nhận trách nhiệm đủ bộ không?
3. Khác nhau giữa “chưa thấy mã”, “quá hạn” và “đã xác nhận thất lạc” là gì?
4. Vì sao phải giữ cả thời điểm thực tế được báo cáo và thời điểm hệ thống nhận sự kiện?
5. Khi nào có thể dùng trả một thùng tương đương để giải trừ nghĩa vụ, và phải giữ dấu gì?
6. Vì sao chỉ số thu hồi đúng hạn phải chọn thống nhất đơn vị đếm là lệnh hoặc dòng tài sản?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. **Không.** Một vận đơn có nhiều tài sản, còn một tài sản có thể phục vụ nhiều vận đơn qua các chu kỳ khác nhau. Mã tài sản, chu kỳ và lần bàn giao giúp sự kiện cũ không tác động lần sử dụng mới; vận đơn chỉ là liên kết công việc liên quan.
2. **Không.** Ảnh là bằng chứng quan sát vị trí; chuyển trách nhiệm còn cần bên nhận có quyền chấp nhận danh sách tài sản thực tế. Thùng cha xuất hiện không chứng minh khóa có mã riêng đã được nhận.
3. **Chưa thấy mã** là dấu hiệu cần xác minh; **quá hạn** là nghĩa vụ còn mở vượt hạn hiệu lực; **thất lạc đã xác nhận** là kết luận theo hồ sơ và thẩm quyền. Không tự nhảy từ thiếu quét sang kết luận mất vì có thể tài sản đang ở kho nhưng chưa ghi nhận.
4. Thời điểm thực tế hỗ trợ dựng diễn biến vận hành; thời điểm hệ thống nhận cho biết độ trễ và thứ tự tiếp nhận. Giữ cả hai mới phân biệt được bàn giao đến muộn với thao tác phát sinh sau; vẫn phải kiểm quan hệ chu kỳ và bằng chứng vì đồng hồ thiết bị có thể sai.
5. Chỉ khi chính sách đổi tương đương đã được duyệt và tài sản thực nhận đáp ứng điều kiện loại, chủ sở hữu, quyền chấp nhận/quy đổi. Phải lưu mã thực nhận, nghĩa vụ được cấn trừ, căn cứ và người xác nhận; không đổi lịch sử thành trả đúng chiếc gốc.
6. Một lệnh có thể gồm nhiều tài sản và chỉ trả một phần. Đếm tử số bằng tài sản nhưng mẫu số bằng lệnh sẽ làm sai tỷ lệ; cần cùng đơn vị đếm, cùng tập đến hạn và cùng mốc cắt, đồng thời báo riêng thay đổi hạn hoặc đóng theo quyết định.

</details>

## Checklist nghiệm thu

- [ ] Định danh và liên kết riêng đơn hàng, kiện, vận đơn, lần giao, tài sản, chu kỳ và lần bàn giao; một tài sản không được cấp hai chu kỳ đang hoạt động trái quy tắc.
- [ ] Quy định rõ chủ sở hữu, bên giữ chịu trách nhiệm, bên có nghĩa vụ trả, quyền nhận giúp và quyền cấp phát; thử tình huống kho khác nhận nhưng chưa được quyền dùng.
- [ ] Mỗi chuyển trách nhiệm có người xác nhận đúng quyền, bên giao/nhận, danh sách thực nhận, thời điểm và bằng chứng truy được; quét kiểm kê không tự thành tiếp nhận.
- [ ] Giao một phần chỉ cập nhật đúng kiện và tài sản khách nhận; chỉ dẫn COD theo phần được duyệt, không tự chia đều tổng vận đơn.
- [ ] Thu một phần giữ mở đúng tài sản hoặc phụ kiện thiếu; thời hạn so theo mốc được quy định, không đóng cả bộ bằng quét mã cha.
- [ ] Gửi lại cùng mã sự kiện không thêm tác động; hai mã khác nhau cùng thao tác bàn giao được nhận diện và không làm tăng tồn lần hai.
- [ ] Sự kiện sai thứ tự hoặc thuộc chu kỳ cũ chỉ bổ sung lịch sử khi hợp lệ; xung đột có người xử lý và không âm thầm ghi lùi bên giữ hiện tại.
- [ ] Giao dịch ngoại tuyến hiển thị chờ đồng bộ; khi nối lại có kết quả từng dòng, giữ bằng chứng và danh sách chưa xử lý, không báo thu đủ cho dòng lỗi.
- [ ] Nhận tại kho chưa tăng tồn sẵn sàng nếu còn hàng, chờ kiểm, thiếu quyền cấp hoặc đang khóa chênh lệch; thử lệnh cấp phát để xác nhận bị chặn.
- [ ] Thay mã, nhận bổ sung, gia hạn và đóng theo quyết định giữ bản ghi gốc, lý do, người duyệt; đóng do thất lạc không tạo nhận vật lý giả.
- [ ] Đối soát COD, đặt cọc/phí nếu có và nghĩa vụ tài sản có sổ, chứng từ và kết quả độc lập; lệch tiền không làm đổi kết quả nhận tài sản.
- [ ] Kiểm báo cáo theo đúng loại, chủ sở hữu, vị trí, đơn vị đếm và mốc cắt; đối chiếu được số tổng về từng dòng và bằng chứng, không cộng thùng với khóa thành số bộ hợp lệ.

## Tài liệu tham khảo

Các chuẩn dưới đây hỗ trợ thiết kế định danh và truy vết, không tự quy định hạn trả, mức bồi hoàn hay quyền chuyển trách nhiệm của dịch vụ. Tra theo đúng tên tài liệu trên cổng chính thức và chốt phiên bản áp dụng trong hồ sơ dự án.

1. [GS1 — Global Returnable Asset Identifier (GRAI), cổng tiêu chuẩn GS1](https://www.gs1.org/standards) — Tra cứu khóa định danh tài sản có thể hoàn trả; dùng để phân biệt nhận diện tài sản luân chuyển với mã kiện và liên kết công việc vận chuyển.
2. [GS1 — EPCIS và Core Business Vocabulary (CBV), kho tài liệu tiêu chuẩn chính thức](https://ref.gs1.org/) — Tra cứu mô hình sự kiện truy vết, thời điểm sự kiện/ghi nhận, địa điểm và ngữ cảnh nghiệp vụ; hỗ trợ mô tả dữ liệu bàn giao và nhật ký đến muộn.
3. [GS1 — General Specifications, cổng GS1 chính thức](https://www.gs1.org/) — Tra cứu nguyên tắc khóa định danh, vật mang dữ liệu và cách dùng mã trong chuỗi cung ứng; kiểm tra phương án mã tài sản, mã thay thế và đọc quét, không coi đọc được mã là đã nhận trách nhiệm.
