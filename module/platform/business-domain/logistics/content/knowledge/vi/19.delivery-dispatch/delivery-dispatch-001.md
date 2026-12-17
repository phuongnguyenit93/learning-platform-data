# Tạo danh sách hàng sẵn sàng giao theo địa bàn và cam kết

> **Trọng tâm bài học:** Lập tập kiện sẵn sàng giao theo bằng chứng kho nhận hàng, địa bàn có hiệu lực và cam kết dịch vụ, không chỉ theo nhãn “đang ở kho”. **Nguyên tắc cốt lõi:** Tách điều kiện chặn khỏi cảnh báo trễ, đánh giá lại khi chốt và chỉ chuyển trách nhiệm vật lý hoặc tiền thu hộ trên đúng phần đã được xác nhận.

## Mục tiêu học tập

- Phân biệt đơn hàng, kiện hàng, vận đơn và lần giao để xác định đúng đơn vị chọn, đếm và bàn giao.
- Xây dựng bộ điều kiện sẵn sàng cùng mã chặn, bằng chứng nguồn và quy tắc giao đủ bộ hoặc giao phần.
- Tính mốc xuất giao mục tiêu, dư địa từng đợt và tổng COD theo phần kiện được chọn.
- Thiết kế việc giữ chỗ, chốt và bàn giao để không phát sinh hai quyền sở hữu một kiện.
- Viết tiêu chí nghiệm thu cho quét trùng, bản tin sai thứ tự, mất kết nối, giao một phần và lệch COD.

Một kiện đang ở kho đích chưa chắc đã sẵn sàng đi giao. Kiện có thể chưa được bàn giao cho kho, chưa xác định được địa bàn, đang bị giữ do sai tiền thu hộ hoặc thuộc đơn chỉ được giao khi đủ bộ. Ngược lại, một kiện đã sát hạn giao không được biến mất khỏi màn hình chỉ vì điều phối viên đang lọc các lô “còn kịp cam kết”.

Danh sách hàng sẵn sàng giao phải trả lời được bốn câu hỏi: **kiện nào có thể đưa vào kế hoạch, thuộc địa bàn nào, phải giao theo cam kết nào và căn cứ nào cho phép đưa kiện vào danh sách?** Trong phân tích nghiệp vụ logistics, đây là điểm nối giữa xử lý tại kho và điều phối chặng giao cuối. Sai ở điểm nối này dễ dẫn đến nhận hàng không có thật, giao trùng, bỏ sót hàng sát hạn hoặc giao sai số tiền phải thu.

## 1. Hiểu đúng đối tượng được lập danh sách

### 1.1. Phân biệt bốn đối tượng

| Đối tượng | Ý nghĩa trong bài | Ví dụ | Tác động khi lập danh sách |
|---|---|---|---|
| Đơn hàng | Yêu cầu thương mại của người gửi hoặc người mua; có thể gồm nhiều mặt hàng | Đơn `DH101` mua hai sản phẩm | Chứa yêu cầu giao đủ bộ hay cho phép giao từng phần; không mặc nhiên là một dòng giao nhận |
| Kiện hàng | Đơn vị vật lý được đóng gói, nhận diện và bàn giao bằng mã riêng | `K101A`, `K101B` | Là đơn vị kiểm tra hiện diện tại kho và chống đưa trùng vào các kế hoạch đang hoạt động |
| Vận đơn | Hồ sơ vận chuyển gắn với dịch vụ, địa chỉ, cam kết và nghĩa vụ thu hộ | `VD101` gồm hai kiện của `DH101` | Là nguồn tham chiếu cam kết vận chuyển; phải biết quan hệ giữa vận đơn và kiện |
| Lần giao | Một lần thực hiện việc giao có mã riêng, kết quả và bằng chứng riêng | `LG101-01` giao không thành công; `LG101-02` được lên kế hoạch sau đó | Không tạo thêm lần giao chỉ vì làm mới danh sách; lần giao trước ảnh hưởng điều kiện đưa vào kế hoạch tiếp theo |

Một hệ thống có thể dùng quan hệ đơn hàng, vận đơn và kiện khác với ví dụ trên. BA phải xác nhận quan hệ thật, không dùng mã vận đơn thay cho mã kiện khi một vận đơn có nhiều kiện. Trong bài này, mỗi kiện có một mã duy nhất và thuộc một vận đơn; một vận đơn có thể có nhiều kiện. Một lần giao có thể mang một hoặc nhiều kiện, nhưng kết quả cần truy được đến từng kiện.

**Đơn vị dòng của danh sách nền là kiện.** Điều phối viên có thể xem gộp theo vận đơn, nhóm giao cùng hoặc điểm nhận, nhưng các tổng số và thao tác chọn vẫn phải truy xuống các kiện thành viên. Hiển thị “1 vận đơn” không được che việc vận đơn đó có hai kiện, trong đó mới có một kiện tại kho.

### 1.2. Ba lớp dữ liệu không được trộn lẫn

1. **Tập hàng đang quản lý tại kho:** gồm hàng chờ kiểm đếm, hàng lỗi, hàng chờ chuyển tiếp, hàng sẵn sàng giao và các ngoại lệ khác.
2. **Tập hàng đủ điều kiện điều phối giao:** các kiện vượt qua bộ quy tắc sẵn sàng tại thời điểm đánh giá.
3. **Danh sách đã chọn cho một đợt giao:** tập con được giữ chỗ hoặc chốt từ lớp thứ hai, chờ bàn giao thực tế.

Có mặt trong lớp thứ hai không có nghĩa là đã giao cho nhân viên giao nhận. Việc in bảng kê cũng không chứng minh đã bàn giao. Trách nhiệm giữ hàng chỉ chuyển theo bước bàn giao được chấp nhận và bằng chứng tương ứng.

Danh sách sẵn sàng giao không thay thế bài toán xếp tuyến. Nó cung cấp đầu vào đáng tin cho bước phân tuyến, kiểm tra năng lực, chọn người giao và xác nhận khả năng đáp ứng khung giờ. Năng lực một tuyến có thể không đủ dù tất cả kiện đều sẵn sàng về mặt nghiệp vụ.

## 2. Xác lập điều kiện “sẵn sàng giao” có thể kiểm chứng

### 2.1. Tách các trục trạng thái

Một nhãn duy nhất như `AT_DESTINATION` thường không đủ. Cần xác định tối thiểu các trục sau:

| Trục | Ví dụ giá trị | Câu hỏi cần trả lời |
|---|---|---|
| Vị trí và bên chịu trách nhiệm | Tại khu chia chọn H01, kho H01 đã nhận trách nhiệm | Hàng có thực sự ở đúng kho và đã được bên này nhận chưa? |
| Xử lý vật lý | Chờ kiểm đếm, đã chia địa bàn, hư hỏng đang xử lý | Có thể lấy hàng ra để bàn giao không? |
| Khả năng thực hiện yêu cầu giao | Địa chỉ hợp lệ, chờ xác minh, đang bị yêu cầu giữ | Có đủ thông tin và quyền để đi giao không? |
| Điều kiện tài chính/chứng từ | COD đã xác nhận, COD đang tranh chấp, chứng từ bắt buộc còn thiếu | Người giao biết đúng số phải thu và có đủ chứng từ chưa? |
| Kế hoạch đang hoạt động | Chưa gán, đang giữ chỗ, đã chốt đợt khác | Kiện còn khả dụng cho một lựa chọn mới không? |
| Kết quả giao | Chưa giao, giao thất bại, đã giao, đang hoàn | Có được phép phát sinh lượt điều phối giao tiếp theo không? |

Không cần biến mọi tổ hợp thành một mã trạng thái mới. Điều cần thiết là quy tắc đánh giá dùng đúng dữ liệu, giải thích được kết quả và giữ được lịch sử thay đổi.

### 2.2. Bộ điều kiện nền

Tại thời điểm đánh giá `T`, kiện đủ điều kiện điều phối mới khi đồng thời thỏa các điều kiện sau, theo chính sách của đơn vị vận hành:

- Kho xuất giao đã nhận kiện bằng sự kiện bàn giao hoặc nhập kho hợp lệ, chưa có sự kiện chuyển trách nhiệm ra ngoài được chấp nhận sau đó.
- Kiện đã qua các bước xử lý bắt buộc tại kho; có vị trí lấy hàng đủ rõ để thực hiện bàn giao.
- Địa chỉ đích được ánh xạ duy nhất vào địa bàn đang có hiệu lực và do kho này phục vụ trong đợt dự kiến.
- Yêu cầu giao còn hiệu lực; không có lệnh hủy, giữ hàng, hoàn hàng hoặc ngoại lệ vật lý đang chặn giao.
- Có cam kết hoặc lịch giao hợp lệ để điều phối. Nếu thiếu cam kết, đi theo luồng xử lý ngoại lệ đã quy định, không tự bịa hạn giao.
- Đã đến mốc được phép đưa ra giao nếu dịch vụ có quy định mốc này. Với giao lại, lịch hẹn lại và điều kiện mở lại lượt giao phải được đáp ứng.
- Thông tin thu hộ, phương thức thu và phân bổ cho phần giao được xác nhận; chứng từ bắt buộc đã có.
- Không thuộc một giữ chỗ hoặc danh sách đã chốt khác còn hiệu lực; không có lần giao đang thực hiện chưa được xử lý xong.
- Đáp ứng chính sách giao đủ bộ hoặc giao từng phần của nhóm liên quan.

Quy tắc này mô tả **khả dụng cho lựa chọn mới**. Khi xem lại danh sách đang sở hữu kiện, hệ thống vẫn phải hiện kiện đó và quyền sở hữu hiện tại; không nên làm kiện biến mất chỉ vì nó đã được giữ chỗ bởi chính danh sách đang mở.

### 2.3. Điều kiện chặn khác với cảnh báo ưu tiên

| Tình huống | Xử lý đề xuất | Lý do |
|---|---|---|
| Chưa có bằng chứng kho nhận kiện | Chặn, mã `NO_ACCEPTED_RECEIPT` | Trạng thái dự kiến đến kho không thay thế bàn giao thực tế |
| Không xác định được địa bàn hoặc có hai địa bàn cùng khớp | Chặn, mã `AREA_UNRESOLVED` | Không chọn ngẫu nhiên một địa bàn để đẩy hàng đi |
| COD chưa xác nhận hoặc chưa phân bổ được cho phần giao | Chặn, mã `COD_UNCONFIRMED` | Tránh người giao tự suy ra tiền phải thu |
| Có giữ hàng đang hiệu lực | Chặn, mã `ACTIVE_HOLD` | Việc hàng nằm trên kệ không xóa lệnh giữ |
| Chưa đủ kiện của nhóm bắt buộc giao cùng | Chặn cả nhóm, mã `GROUP_INCOMPLETE` | Không phá vỡ điều kiện giao đủ bộ |
| Đã sát mốc phải xuất giao | Vẫn đủ điều kiện nếu các cổng khác đạt; gắn cờ khẩn | Sát hạn là lý do ưu tiên, không phải lý do giấu hàng |
| Đã quá hạn cam kết giao nhưng chưa hoàn/hủy | Hiện ở nhóm quá hạn nếu vẫn có thể giao, cảnh báo và đưa vào luồng cứu vãn | Không tự gia hạn hoặc loại khỏi số liệu chậm |
| Tổng khối lượng địa bàn lớn hơn năng lực đợt dự kiến | Cảnh báo thiếu năng lực ở cấp kế hoạch | Năng lực thiếu không làm thay đổi sự thật kiện đã sẵn sàng |

Đơn vị có thể đặt quy định chặn bổ sung cho dịch vụ cụ thể. BA cần ghi rõ phạm vi áp dụng và vai trò được xử lý ngoại lệ. Quyền tăng mức ưu tiên không đồng nghĩa với quyền bỏ qua điều kiện giữ hàng hoặc sửa COD.

### 2.4. Xác định độ mới của bằng chứng

“Đã từng quét đến kho” không đủ nếu sau đó kiện đã chuyển kho. Tương tự, một lần kiểm đếm cũ có thể không còn đáng tin sau điều chỉnh vị trí chưa được xác nhận.

Mỗi quyết định sẵn sàng nên truy được đến:

- Sự kiện kho nhận trách nhiệm gần nhất còn hiệu lực, vị trí lưu và phiên bản trạng thái kiện.
- Phiên bản địa chỉ, địa bàn và cam kết dùng để đánh giá.
- Kết quả xác nhận COD và phiên bản phân bổ số tiền.
- Nhóm phải giao cùng, chính sách giao phần và tập thành viên áp dụng.
- Thời điểm đánh giá, mã phiên bản bộ quy tắc và các lý do chặn/cảnh báo.

Nếu kho đang kiểm kê lại hoặc có nghi vấn sai vị trí, cách xử lý phù hợp có thể là yêu cầu kiểm tra thực tế. Không dùng một ngưỡng “số phút từ lần quét cuối” chung cho mọi kho nếu chưa có chính sách vận hành được thống nhất.

## 3. Nhóm theo địa bàn mà không làm mất nghĩa cam kết

### 3.1. Địa bàn là dữ liệu quản lý có thời hạn hiệu lực

Địa bàn giao có thể được xác định bởi mã khu vực nội bộ, địa giới, cụm đường hoặc vùng phục vụ do đơn vị cấu hình. Tên quận/huyện dạng chữ tự do chỉ là dữ liệu đầu vào; chưa đủ để khẳng định kiện thuộc địa bàn nào.

Một ánh xạ hữu ích cần có:

- Mã địa bàn, kho phụ trách và phạm vi phục vụ.
- Căn cứ khớp địa chỉ và thứ tự ưu tiên khi nhiều lớp địa lý cùng khớp.
- Ngày giờ bắt đầu, kết thúc hiệu lực hoặc phiên bản bản đồ địa bàn.
- Ràng buộc dịch vụ, ngày phục vụ và các trường hợp phải xác minh thủ công.
- Người hoặc bộ phận chịu trách nhiệm duyệt thay đổi.

Ví dụ, khu A trước đây thuộc kho H01 nhưng từ một thời điểm nhất định chuyển sang H02. Một danh sách lập trước thay đổi có thể còn dùng ảnh chụp phiên bản cũ; khi chốt sau thời điểm hiệu lực, hệ thống phải đánh giá lại theo chính sách đã chốt. Không được âm thầm đổi kho trên bản in cũ rồi coi trách nhiệm bàn giao vẫn rõ ràng.

Nếu nhân viên sửa địa chỉ, địa bàn dẫn xuất phải được tính lại. Lịch sử vẫn giữ địa chỉ và địa bàn đã dùng cho lần lập danh sách trước đó. Hàng ngoài vùng được chuyển sang luồng xác minh hoặc trung chuyển phù hợp, không gán vào địa bàn gần nhất chỉ để danh sách hết lỗi.

### 3.2. Cam kết cần đủ cả mốc thời gian và nguồn

“Giao hôm nay” phải được chuyển thành dữ liệu có thể so sánh, theo quy định dịch vụ: ngày, khung giờ hoặc hạn kết thúc rõ ràng, múi giờ, nguồn xác nhận và phiên bản. Không tự biến thành 23:59 nếu hợp đồng dịch vụ không quy định như vậy.

Phân biệt:

- **Hạn giao cam kết:** mốc kết thúc dịch vụ hứa với khách hàng.
- **Khung giờ được nhận hàng:** khoảng người nhận cho phép giao, nếu có.
- **Mốc được phép xuất giao:** điều kiện vận hành hoặc yêu cầu cụ thể, không mặc nhiên bằng giờ mở cửa nhận hàng.
- **Mốc xuất giao mục tiêu:** mốc kế hoạch tính ngược để còn cơ hội đạt cam kết.
- **Giờ xuất giao dự kiến:** giờ đợt giao đang được điều phối xem xét.

Xuất giao sớm hơn giờ người nhận mở cửa có thể hợp lệ nếu kế hoạch chờ và phục vụ phù hợp. Ngược lại, có dịch vụ cấm đưa ra giao trước ngày hẹn. Hai trường hợp phải được biểu diễn khác nhau.

Đối với giao lại, lưu riêng lịch hẹn mới và cam kết gốc. Chỉ đổi cam kết tính SLA khi có căn cứ và thẩm quyền theo chính sách; không đặt lại đồng hồ chậm chỉ vì tạo một lần giao mới.

### 3.3. Tính mốc ưu tiên minh bạch

Một cách tính minh họa cho mục đích điều phối:

```text
Mốc xuất giao mục tiêu
  = Hạn giao cam kết
  - Ngân sách thời gian từ xuất giao đến hoàn tất
  - Khoảng đệm vận hành

Dư địa so với đợt dự kiến
  = Mốc xuất giao mục tiêu - Giờ xuất giao dự kiến
```

Ngân sách thời gian phải gắn với địa bàn, dịch vụ và điều kiện vận hành đã được chấp thuận. Đây là công cụ sàng lọc rủi ro, không phải bằng chứng tuyến cụ thể chắc chắn giao kịp. Khi có nhiều điểm giao, giờ nhận giới hạn hoặc điều kiện hàng đặc biệt, bước lập tuyến phải kiểm tra thêm.

Có thể phân nhóm ưu tiên:

1. Hạn giao đã qua nhưng yêu cầu giao còn hiệu lực.
2. Chưa quá hạn giao nhưng đã qua mốc xuất giao mục tiêu.
3. Sắp chạm mốc xuất giao mục tiêu trong khoảng cảnh báo.
4. Còn dư địa bình thường.

Trong mỗi địa bàn, sắp theo nhóm rủi ro, mốc xuất giao mục tiêu tăng dần, rồi thời điểm sẵn sàng tăng dần; dùng mã kiện để phá hòa một cách ổn định. Trường hợp đẩy ưu tiên bằng quyết định thủ công phải có lý do và người duyệt. Không để mọi kiện mới nhập liên tục đẩy hàng cũ xuống cuối mà không có cơ chế quan sát tồn lâu.

Màn hình cần cho phép nhìn các địa bàn song song. Nếu chỉ mở địa bàn gần nhất, điều phối viên có thể bỏ sót địa bàn xa có thời gian cần thiết dài hơn và mốc xuất giao sớm hơn.

## 4. Quy trình từ dữ liệu kho đến danh sách được chốt

### 4.1. Luồng nghiệp vụ đề xuất

```mermaid
flowchart TD
    A["Chọn kho, ngày dịch vụ, đợt dự kiến và thời điểm đánh giá"] --> B["Lấy tập kiện thuộc phạm vi quản lý"]
    B --> C["Kiểm tra hiện diện, quyền giữ hàng và trạng thái giao"]
    C --> D["Xác định địa bàn, cam kết và nhóm giao cùng"]
    D --> E["Kiểm tra COD, chứng từ và các cổng sẵn sàng"]
    E --> F{"Tất cả điều kiện đều đạt?"}
    F -->|Không| G["Hiện kiện bị chặn, mã lý do và bộ phận xử lý"]
    F -->|Có| H["Nhóm theo địa bàn, gắn rủi ro cam kết và tổng số"]
    H --> I["Chọn kiện hoặc nhóm và giữ chỗ có thời hạn"]
    I --> J{"Đánh giá lại khi chốt còn hợp lệ?"}
    J -->|Không| K["Trả xung đột hoặc thay đổi để điều phối xem lại"]
    J -->|Có| L["Phát hành phiên bản danh sách đã chốt"]
    L --> M["Quét lấy hàng và đối chiếu tập kiện thực tế"]
    M --> N["Xác nhận bàn giao từng phần thực nhận và ghi chênh lệch"]
```

Tập bị chặn là một phần cần quản lý, không phải “không có dữ liệu”. Mỗi dòng cần nêu vấn đề và bộ phận xử lý: kho xác minh thiếu kiện, bộ phận dữ liệu xác minh địa chỉ, bộ phận thu hộ xác minh COD hoặc điều phối xử lý trùng kế hoạch.

### 4.2. Ba thời điểm phải phân biệt

- **Lúc xem:** phản ánh ảnh chụp dữ liệu tại một thời điểm. Màn hình phải ghi rõ “Dữ liệu lúc 08:00 UTC+07:00 ngày 15/10/2025” và thời điểm làm mới.
- **Lúc giữ chỗ/chốt:** kiểm tra lại khả dụng trên dữ liệu hiện hành. Không dùng kết quả xem cách đó nhiều phút để ghi đè người khác.
- **Lúc bàn giao:** đối chiếu danh sách đã chốt với kiện thực tế. Kiện được chọn nhưng không quét thấy không được ghi nhận đã giao cho nhân viên.

Một danh sách có mã, phiên bản, kho xuất giao, địa bàn, đợt dự kiến, người lập, thời điểm lập, trạng thái và tập kiện thành viên. Ví dụ vòng đời:

```text
Nháp -> Đang giữ chỗ -> Đã chốt -> Đang bàn giao -> Đã hoàn tất bàn giao
                     \-> Hủy trước bàn giao
```

Giữ chỗ hết hạn có thể trả kiện về khả dụng sau khi kiểm tra không có bàn giao đã được chấp nhận. Danh sách đã chốt không được trả kiện tự động chỉ vì màn hình của điều phối viên bị đóng.

Nếu đã bàn giao một phần, không hủy toàn bộ để làm như chưa từng chuyển hàng. Cần kết thúc phần đã bàn giao, ghi phần thiếu/thừa và thực hiện sửa đổi có dấu vết cho phần chưa bàn giao. Tên trạng thái cụ thể có thể khác giữa hệ thống, nhưng lịch sử trách nhiệm không được mất.

### 4.3. Chống hai danh sách cùng lấy một kiện

Hai điều phối viên có thể cùng nhìn thấy kiện `K105` lúc 08:00. Khi người thứ nhất giữ chỗ thành công, lựa chọn của người thứ hai phải được đánh giá lại và nhận lý do xung đột, không tạo hai quyền sở hữu song song.

Quy tắc bất biến nên được mô tả theo nghiệp vụ:

> Một kiện không đồng thời thuộc hai giữ chỗ hoặc kế hoạch xuất giao còn hiệu lực, và không được lập kế hoạch mới trong khi có lần giao đang thực hiện chưa được đóng hoặc xử lý theo quy định.

Nếu nhóm hai kiện bắt buộc giao cùng, thao tác giữ chỗ/chốt phải thành công cho cả nhóm hoặc không thành công cho nhóm. Chính sách với các nhóm độc lập trong cùng yêu cầu lớn có thể cho phép thành công từng nhóm, nhưng giao diện phải trả rõ nhóm nào đã được giữ và nhóm nào thất bại. Không thông báo “thành công” chung rồi giấu những kiện bị bỏ lại.

### 4.4. Chốt và sửa danh sách

Khi chốt, cần kiểm tra lại phiên bản địa chỉ, lệnh giữ, COD, tập nhóm giao cùng, khả dụng và cam kết. Nếu dữ liệu thay đổi đáng kể, trả lại điều phối viên để xem lại. Ví dụ COD tăng từ 200.000 đồng lên 260.000 đồng phải tạo phiên bản cần xác nhận, không chỉ cập nhật một con số trên máy người giao mà bỏ nguyên bảng kê cũ.

Sau khi chốt, thay đổi danh sách cần có bản sửa đổi hoặc thao tác bổ sung/rút kiện được ghi nhận. Bảng kê và dữ liệu trên thiết bị giao nhận phải chỉ rõ phiên bản đang có hiệu lực. Bản in cũ phải nhận biết được là đã bị thay thế, thay vì dùng chung một mã danh sách mà nội dung không còn khớp.

## 5. Dữ liệu tối thiểu và các phép đối chiếu

### 5.1. Dữ liệu ở cấp kiện và cấp danh sách

| Nhóm dữ liệu | Trường cần làm rõ | Mục đích vận hành |
|---|---|---|
| Nhận diện | Mã kiện, mã vận đơn, mã đơn hàng, nhóm giao cùng | Không gộp nhầm đơn vị; biết nhóm phải chọn nguyên bộ |
| Kho và vị trí | Kho chịu trách nhiệm, ô/khu lấy hàng, sự kiện nhận hợp lệ | Lấy đúng hàng và truy trách nhiệm |
| Địa chỉ/địa bàn | Phiên bản địa chỉ, mã địa bàn, phiên bản ánh xạ | Giải thích vì sao kiện nằm trong địa bàn này |
| Dịch vụ/cam kết | Dịch vụ, hạn giao, khung giờ nhận, múi giờ, nguồn và phiên bản | Sắp ưu tiên và đo đúng cam kết |
| Tính sẵn sàng | Kết quả đánh giá, thời điểm, mã chặn, cờ cảnh báo | Người vận hành biết chọn hay xử lý việc gì trước |
| Giao lại | Mã lần giao trước, kết quả, lịch hẹn lại, điều kiện mở lượt mới | Không tạo lượt giao chồng và không xóa lịch sử thất bại |
| COD | Số phải thu cho phần giao, tiền tệ, phiên bản phân bổ, phương thức | Tránh thu lặp hoặc thu thiếu khi giao nhiều kiện |
| Chiếm dụng | Mã danh sách sở hữu, thời hạn giữ chỗ, phiên bản kiện | Ngăn hai đợt cùng lấy hàng |
| Khối lượng phục vụ | Số kiện, khối lượng, thể tích khi có dữ liệu đáng tin | Hỗ trợ kiểm tra năng lực ở bước lập kế hoạch |
| Dấu vết | Người lập/chốt/sửa, lý do, mã sự kiện nguồn | Tái dựng quyết định khi có tranh chấp |

Số tiền COD của vận đơn không được lặp nguyên số ở mọi kiện rồi cộng tổng. Nếu dịch vụ cho phép giao phần, phải có quy tắc phân bổ hoặc một đơn vị thu tiền xác định rõ. Nếu thu một lần khi đủ bộ, nhóm giao cùng phải được biểu diễn và số tiền chỉ được tổng hợp một lần theo quy tắc đó.

### 5.2. Các tổng số phải có định nghĩa

Màn hình có thể hiện đồng thời `số kiện`, `số vận đơn phân biệt`, `số nhóm giao cùng` và `COD dự kiến của phần được chọn`. Các con số này khác nhau và không thay thế nhau.

Tại một ảnh chụp dữ liệu, đặt:

- `N_scope`: số kiện trong phạm vi đã công bố.
- `N_ready`: số kiện đủ điều kiện cho lựa chọn mới.
- `N_occupied`: số kiện đang bị một kế hoạch còn hiệu lực chiếm dụng, không đủ điều kiện chọn mới.
- `N_blocked_other`: số kiện bị chặn vì nguyên nhân khác, không đếm lại kiện đã xếp vào nhóm chiếm dụng.

Khi ba tập cuối được định nghĩa loại trừ nhau và bao phủ phạm vi:

```text
N_scope = N_ready + N_occupied + N_blocked_other
```

Một kiện có thể có nhiều lý do chặn. Tổng số theo từng mã lỗi có thể lớn hơn số kiện bị chặn. Muốn có một biểu đồ cộng đúng bằng tổng, cần chọn một lý do chính theo thứ tự ưu tiên đã quy định, đồng thời vẫn giữ toàn bộ lý do chi tiết.

Không lấy số đơn hàng để đối chiếu trực tiếp với số kiện đã quét bàn giao. Với nhóm giao cùng, kiểm tra cả số kiện và tập mã kiện; hai tập đều có hai kiện nhưng sai một mã vẫn là sai bàn giao.

## 6. Sản phẩm mẫu: lập danh sách cho kho H01

### 6.1. Dữ kiện và chính sách giả định

Đây là dữ liệu học tập do bài học đặt ra, không phải quy định chung của ngành.

- Thời điểm xem: **08:00 ngày 15/10/2025, múi giờ UTC+07:00**. Đợt đang xem xét dự kiến xuất kho lúc **08:30 cùng ngày**.
- H01 phục vụ hai địa bàn A và B trong ngày này. Ánh xạ địa bàn phiên bản `DB-7` đã có hiệu lực; các kiện ghi A/B trong bảng đã được ánh xạ duy nhất, trừ `K106`.
- A có ngân sách từ xuất giao đến hoàn tất là 90 phút; B là 120 phút. Cả hai dùng khoảng đệm 30 phút.
- Cửa sổ cảnh báo “sắp chạm mốc xuất giao” là 60 phút kể từ thời điểm xem. Đây là ngưỡng cảnh báo, không phải điều kiện tự động loại hàng.
- Mọi hạn trong bảng là ngày 15/10/2025 và đều dùng UTC+07:00. Không có khung giờ nhận riêng trừ lịch hẹn lại được ghi rõ.
- Các kiện đã chia xong địa bàn, không hư hỏng, không bị hủy/hoàn/giữ và chưa có lần giao đang thực hiện, trừ các ngoại lệ trong bảng.
- COD ghi trong bảng là phần thu hộ đã phân bổ cho từng kiện nếu kiện được giao; 0 nghĩa là không thu hộ. Mọi khoản đều là VND. `K107` có số đề nghị nhưng chưa được xác nhận.
- `VD101` thuộc đơn `DH101`, gồm `K101A` và `K101B`, cho phép giao từng kiện; phân bổ COD đã được xác nhận. `VD102` thuộc đơn `DH102`, gồm `K102A` và `K102B`, bắt buộc giao đủ bộ. Các vận đơn còn lại mỗi vận đơn có một kiện.

| Kiện | Vận đơn | Địa bàn | Tình trạng tại 08:00 | Hạn giao | COD phần kiện |
|---|---|---|---|---|---:|
| K101A | VD101 | A | H01 đã nhận, vị trí A-01 | 10:30 | 300.000 |
| K101B | VD101 | A | Đang trung chuyển tới H01, chưa có nhận kho hợp lệ | 10:30 | 200.000 |
| K102A | VD102 | A | H01 đã nhận, vị trí A-02; cần giao cùng K102B | 12:00 | 150.000 |
| K102B | VD102 | A | Chưa tới H01 | 12:00 | 250.000 |
| K103 | VD103 | B | H01 đã nhận, vị trí B-01 | 10:00 | 0 |
| K104 | VD104 | B | Đang ở H01 sau lần giao LG104-01 thất bại; chỉ được xuất giao lại từ 13:00 theo lịch hẹn đã xác nhận | 16:00 | 100.000 |
| K105 | VD105 | A | H01 đã nhận, vị trí A-03 | 14:00 | 400.000 |
| K106 | VD106 | Chưa rõ | H01 đã nhận, vị trí X-01; địa chỉ khớp đồng thời hai vùng cần xác minh | 12:00 | 0 |
| K107 | VD107 | A | H01 đã nhận, vị trí A-04; số COD chưa được xác nhận | 11:30 | 250.000 đề nghị |

Chín kiện trên là toàn bộ phạm vi kiểm tra của ví dụ, gồm cả hai kiện dự kiến đến nhưng chưa nhận. Chính sách thực tế có thể chỉ lấy hàng đã nhận làm phạm vi; nếu vậy phải đổi định nghĩa tổng, không thay đổi tùy lúc để làm đẹp tỷ lệ.

### 6.2. Kết quả đủ điều kiện và lý do bị chặn

| Kiện | Kết quả ở 08:00 | Giải thích |
|---|---|---|
| K101A | Sẵn sàng | Cho phép giao phần; đã có hàng và COD phần này đã xác nhận |
| K101B | Bị chặn | Chưa có bằng chứng H01 nhận kiện |
| K102A | Bị chặn | Bản thân đã ở kho nhưng nhóm bắt buộc giao cùng chưa đủ |
| K102B | Bị chặn | Chưa nhận kho; đồng thời làm nhóm VD102 chưa đủ |
| K103 | Sẵn sàng, khẩn | Các cổng sẵn sàng đạt; mốc xuất giao mục tiêu đã qua |
| K104 | Bị chặn tại thời điểm xem | Chưa đến 13:00, là mốc cho phép xuất giao lại |
| K105 | Sẵn sàng | Đủ dữ liệu và chưa bị kế hoạch khác chiếm dụng |
| K106 | Bị chặn | Chưa xác định duy nhất địa bàn phục vụ |
| K107 | Bị chặn | Chưa có số COD được phép giao cho người thực hiện |

Kết quả: **3 kiện sẵn sàng, 6 kiện bị chặn, 0 kiện bị kế hoạch khác chiếm dụng**. Ba kiện sẵn sàng thuộc ba vận đơn phân biệt. Tổng COD dự kiến của phần sẵn sàng là:

```text
K101A: 300.000 + K103: 0 + K105: 400.000 = 700.000 VND
```

Không cộng thêm 200.000 đồng của `K101B`. Không lấy tổng 500.000 đồng của `VD101` gán cho `K101A`. Cũng không cộng số 250.000 đồng chưa xác nhận của `K107` vào số tiền giao cho nhân viên thu hộ.

### 6.3. Nhóm theo địa bàn và xét cam kết

| Địa bàn | Kiện | Tính mốc xuất giao mục tiêu | Mốc mục tiêu | So với 08:00 | Dư địa so với đợt 08:30 |
|---|---|---|---|---|---|
| A | K101A | 10:30 − 90 phút − 30 phút | 08:30 | Sắp chạm, còn 30 phút | 0 phút |
| A | K105 | 14:00 − 90 phút − 30 phút | 12:00 | Bình thường | +210 phút |
| B | K103 | 10:00 − 120 phút − 30 phút | 07:30 | Đã quá mốc xuất giao 30 phút | −60 phút |

Bản tổng theo địa bàn:

| Địa bàn | Số kiện sẵn sàng | Số vận đơn phân biệt | COD dự kiến | Việc điều phối cần thấy |
|---|---:|---:|---:|---|
| A | 2 | 2 | 700.000 VND | K101A cần được ưu tiên trước K105; đợt 08:30 không còn dư địa theo ngân sách giả định |
| B | 1 | 1 | 0 VND | K103 đã vượt mốc xuất giao mục tiêu; cần kiểm tra phương án cứu vãn hoặc báo nguy cơ |
| Tổng | 3 | 3 | 700.000 VND | Số này chưa phải xác nhận đã bàn giao hoặc chắc chắn giao đúng hạn |

`K103` chưa quá hạn giao 10:00 tại thời điểm 08:00. Cờ đỏ ở đây nói rằng đợt 08:30 không đáp ứng ngân sách thời gian kế hoạch, không chứng minh kiện đã vi phạm cam kết giao. Điều phối có thể xem xét phương án khác đã được vận hành cho phép, nhưng không sửa hạn 10:00 thành muộn hơn để xóa cảnh báo.

### 6.4. Từ danh sách đến lần giao và thu hộ

Giả sử điều phối chọn cả ba kiện, chốt danh sách `DS-H01-1510-01`, phiên bản 1. Chỉ khi quét đối chiếu và người nhận bàn giao xác nhận đủ bộ ba kiện mới ghi trách nhiệm đã chuyển cho bên đi giao, theo quy trình của đơn vị.

Nếu chỉ quét thấy `K101A` và `K103`, hệ thống ghi hai kiện đã bàn giao, một kiện `K105` chưa bàn giao và tổng COD gắn với phần đã bàn giao là **300.000 VND**. Phần 400.000 VND của `K105` vẫn ở trách nhiệm kho cho tới khi có bàn giao hợp lệ. Không gán toàn bộ 700.000 VND cho người giao chỉ vì tổng đó nằm trên bản chốt ban đầu.

Khi `K101A` được giao thành công trong một lần giao mới, bằng chứng giao hàng phải chỉ ra đúng kiện và phần đã giao, thời điểm, người thực hiện cùng các nội dung bắt buộc của chính sách. Đơn `DH101` và vận đơn `VD101` chưa được coi là giao toàn bộ vì `K101B` chưa giao. COD dự kiến cần thu của phần này là 300.000 VND; số thực thu và số đã nộp lại là các giá trị khác, phải được đối chiếu với bảng kê thu hộ.

Nếu người giao ghi thực thu 280.000 VND, xuất hiện chênh lệch **thiếu 20.000 VND** so với phần phải thu đã xác nhận. Theo chính sách minh họa này, hệ thống ghi nhận kết quả giao vật lý kèm ngoại lệ COD, chuyển xử lý đối soát và không kết luận tài chính đã hoàn tất. Không tự sửa số phải thu thành 280.000 VND. Với chính sách bắt buộc thu đủ mới công nhận giao thành công, trạng thái kết quả phải đi theo quy tắc khác đã được phê duyệt; BA cần chốt rõ lựa chọn đó trước khi viết tiêu chí nghiệm thu.

Đối với danh sách tiếp theo, một kiện đã có bằng chứng giao hợp lệ không được xuất hiện lại chỉ vì bảng kê COD chưa khép. Tranh chấp tiền được xử lý trên hồ sơ thu hộ và trách nhiệm liên quan; không biến nó thành quyền giao lại cùng một kiện vật lý.

### 6.5. Bộ đầu ra và lý do thiết kế

Bộ sản phẩm dùng để duyệt nghiệp vụ gồm bảng phân loại toàn bộ 9 kiện ở mục 6.2, bảng ưu tiên ở mục 6.3, bản danh sách dưới đây và các tiêu chí AC01–AC14 ở mục 8.2. Các mã sự kiện và lần giao dưới đây là mã minh họa bổ sung cho cùng tình huống, không phải dữ liệu phát sinh ngoài phạm vi 9 kiện.

| Thành phần bản chốt | Giá trị của sản phẩm mẫu |
|---|---|
| Nhận diện | DS-H01-1510-01, phiên bản 1; kho H01; đánh giá 08:00 ngày 15/10/2025 UTC+07:00; đợt 08:30 |
| Tập kiện đã chọn | K101A, K103, K105; 3 kiện, 3 vận đơn; COD phần chọn 700.000 VND |
| Căn cứ | Địa bàn DB-7, hạn giao và phân bổ COD ở mục 6.1; sự kiện nhận kho hợp lệ từng kiện; phiên bản bộ quy tắc và người chốt được lưu cùng bản chốt |
| Bàn giao thiếu một kiện | Xác nhận nhận K101A và K103; K105 chưa bàn giao, còn trách nhiệm kho; COD phần đã bàn giao 300.000 VND |
| Kết quả giao một phần | Lần giao LG101-02 gắn K101A và bằng chứng POD101; K101A đã giao, K101B chưa giao; VD101 và DH101 chỉ hoàn thành một phần |
| Bảng kê thu hộ của LG101-02 | Phải thu 300.000 VND; thực thu 280.000 VND; thiếu 20.000 VND; số đã nộp chưa có xác nhận, không suy ra bằng thực thu |
| Kết thúc nhánh ngoại lệ | Mở đối soát chênh lệch COD, giữ nghĩa vụ phải thu gốc; K101A không được chọn giao mới, K105 chỉ được chọn lại sau khi xử lý quyền sở hữu trên danh sách cũ |

Ba quyết định thiết kế cần giải thích được khi nghiệm thu:

1. **Dòng nền là kiện, tổng hợp mới lên vận đơn:** cho phép K101A đi trước mà vẫn giữ K101B chưa giao; tránh nhân đôi COD 500.000 VND của VD101.
2. **Đánh giá điều kiện và tính rủi ro là hai phép riêng:** K103 vẫn được nhìn thấy để cứu vãn dù dư địa −60 phút; cờ nguy cơ không biến thành lệnh cấm giao hay quyền sửa SLA.
3. **Tách bản chốt, biên bản bàn giao và bằng chứng giao/COD:** bản chốt 700.000 VND không chuyển ngay nghĩa vụ thu toàn bộ sang người giao; trách nhiệm chỉ gắn với phần thực nhận và thực giao có bằng chứng.

Nhánh ngoại lệ thiếu K105 và thiếu 20.000 VND phải được giải quyết trên hai hồ sơ khác nhau: chênh lệch bàn giao và chênh lệch thu hộ. Không hủy toàn bộ danh sách để xóa lịch sử hai kiện đã nhận, cũng không dùng tiền thiếu làm lý do tái giao K101A.

## 7. Các ngoại lệ dễ làm danh sách sai

### 7.1. Quét trùng không phải hai kiện hoặc hai lần bàn giao

Thiết bị gửi lại cùng một sự kiện do chưa nhận phản hồi là tình huống thường phải dự kiến. Cần phân biệt:

- Cùng mã sự kiện được gửi lại: chỉ xử lý tác động nghiệp vụ một lần, trả lại kết quả đã ghi nhận.
- Cùng kiện được quét nhiều lần bằng các sự kiện khác nhau: lưu dấu vết cần thiết, nhưng không tăng số kiện đã nhận hoặc số kiện bàn giao nếu chưa có một chuyển giao hợp lệ mới.
- Quét cùng kiện vào danh sách khác khi danh sách đầu còn hiệu lực: báo xung đột quyền sở hữu, không coi đây là lần giao thứ hai hợp lệ.

Khóa chống trùng không nên chỉ là mã kiện cho mọi thời điểm, vì cùng kiện có thể nhập lại kho sau một lần giao thất bại. Cần nhận diện sự kiện, nghiệp vụ bàn giao và vòng đời liên quan.

### 7.2. Cập nhật sai thứ tự

Giả sử H01 đã nhận kiện lúc 07:40 nhưng đến 08:05 hệ thống mới nhận một sự kiện trung chuyển cũ xảy ra lúc 07:10. Nếu chỉ dùng “bản tin đến cuối cùng”, kiện sẽ bị đẩy ngược về trạng thái đang trung chuyển.

Nhật ký cần phân biệt thời điểm nghiệp vụ xảy ra và thời điểm hệ thống nhận dữ liệu, đồng thời kiểm tra chuỗi chuyển trách nhiệm. Sự kiện đến muộn được ghi lịch sử; nó không tự động phủ một trạng thái hiện hành có căn cứ mới hơn. Nếu hai nguồn mâu thuẫn mà không đủ bằng chứng chọn bên đúng, đánh dấu cần xác minh và áp dụng chính sách chặn thích hợp.

Không chỉ sắp theo đồng hồ thiết bị rồi tin tuyệt đối. Đồng hồ có thể lệch; cần mã bàn giao, số thứ tự trong phạm vi nghiệp vụ, nguồn xác nhận và quy tắc chuyển trạng thái. BA mô tả ý nghĩa vận hành cần bảo toàn, không cần biến bài học thành thiết kế hạ tầng xử lý sự kiện.

### 7.3. Mất kết nối

Thiết bị ngoại tuyến có thể giữ bản danh sách đã tải, nhưng phải cho người dùng biết phiên bản, thời điểm dữ liệu và những bước chưa được máy chủ xác nhận.

Một chính sách minh họa an toàn là: không chốt kế hoạch mới và không cấp quyền sở hữu mới khi ngoại tuyến; chỉ ghi nhận tạm các thao tác trên danh sách đã được cấp trước đó. Khi đồng bộ, từng sự kiện được kiểm tra chống trùng, quyền sở hữu và tính hợp lệ của chuỗi bàn giao. Đơn vị muốn cho phép bàn giao ngoại tuyến phải quy định thêm bằng chứng tại chỗ, người chịu trách nhiệm và cách xử lý xung đột.

Trong lúc chưa đồng bộ, màn hình trung tâm không được ghi “đã xác nhận hoàn tất” cho sự kiện chưa nhận. Cũng không tự giải phóng kiện cho đợt khác chỉ vì không thấy tín hiệu mới từ thiết bị. Nếu cần thu hồi quyền hoặc xử lý khẩn, phải qua quy trình có kiểm tra trách nhiệm thực tế.

### 7.4. Thay đổi sau lúc xem

| Thay đổi | Hệ quả cần kiểm tra |
|---|---|
| Xuất hiện lệnh giữ hàng | Chặn chốt/bàn giao chưa thực hiện; báo cho người đang giữ chỗ |
| Sửa địa chỉ sang địa bàn khác | Tính lại địa bàn và ngân sách thời gian; yêu cầu xem lại lựa chọn |
| Thay đổi COD | Khóa phiên bản cũ khỏi bàn giao mới theo chính sách; tạo yêu cầu xác nhận/bản sửa đổi |
| Một kiện trong nhóm giao đủ bộ không tìm thấy | Chặn bàn giao nhóm hoặc xử lý ngoại lệ được duyệt; không tự đổi sang giao phần |
| Đợt dự kiến bị lùi giờ xuất kho | Tính lại dư địa, giữ nguyên hạn giao gốc, làm nổi bật kiện chuyển sang nguy cơ |
| Kho báo đã giao nhưng có bản tin cũ “sẵn sàng” đến sau | Giữ trạng thái có căn cứ; không đưa kiện quay lại danh sách chọn mới |

## 8. Chuyển quy tắc thành yêu cầu và tiêu chí nghiệm thu

### 8.1. Các yêu cầu cần phát biểu rõ

**Yêu cầu lựa chọn:** Người điều phối xem được hàng đủ điều kiện theo kho, địa bàn, ngày dịch vụ và mức rủi ro cam kết; đồng thời xem được số hàng bị chặn và lý do. Bộ lọc không làm thay đổi kết luận đủ điều kiện của kiện, chỉ thay đổi phạm vi hiển thị.

**Yêu cầu giải thích:** Với mỗi kiện, người dùng có thể biết căn cứ sẵn sàng hoặc các cổng chưa đạt, thời điểm đánh giá và danh sách đang sở hữu nếu có. Thông báo “không hợp lệ” đơn thuần không đủ để vận hành xử lý.

**Yêu cầu nhất quán:** Chốt danh sách phải đánh giá lại dữ liệu hiện hành; không tạo hai quyền sở hữu còn hiệu lực cho một kiện. Nhóm bắt buộc giao cùng được xử lý như một đơn vị lựa chọn không được tách tùy ý.

**Yêu cầu trách nhiệm:** Chọn, chốt, quét lấy hàng và nhận bàn giao là các mốc riêng. Hệ thống lưu được ai giữ hàng trước/sau và kiện nào chưa bàn giao khi số thực tế khác số kế hoạch.

**Yêu cầu tài chính:** Tổng COD phần được chọn, phần đã bàn giao, phần đã giao và phần đã nộp được phân biệt; mỗi tổng truy được đến phần phải thu và phiên bản phân bổ, không nhân lặp theo số kiện.

**Yêu cầu truy vết:** Có thể tái dựng vì sao một kiện được đưa vào hoặc loại khỏi danh sách tại thời điểm đã chốt, kể cả khi địa chỉ, cam kết hay địa bàn được sửa về sau.

### 8.2. Tiêu chí nghiệm thu bằng dữ kiện cụ thể

| Mã | Điều kiện và thao tác | Kết quả mong đợi |
|---|---|---|
| AC01 | Dùng toàn bộ dữ kiện mục 6 tại 08:00, chưa có giữ chỗ; mở danh sách mới | Chỉ K101A, K103, K105 có thể chọn; 3 sẵn sàng, 6 bị chặn; COD dự kiến 700.000 VND |
| AC02 | Xem VD101 khi K101B chưa nhận kho | K101A được chọn do cho giao phần; K101B bị chặn; tổng COD phần chọn 300.000 VND, không phải 500.000 VND |
| AC03 | Chọn K102A dù đã có vị trí kho | Không chốt riêng; hiển thị nhóm thiếu K102B và giữ nguyên chính sách giao đủ bộ |
| AC04 | Xem địa bàn B và đợt xuất 08:30 | K103 vẫn hiện là sẵn sàng, có mốc mục tiêu 07:30 và dư địa −60 phút; không tự đánh dấu đã quá hạn giao lúc 08:00 |
| AC05 | Hai người đồng thời giữ K105 cho hai danh sách | Chỉ một quyền giữ chỗ thành công; bên còn lại nhận thông tin xung đột và không có dòng chốt trùng |
| AC06 | COD K107 chưa xác nhận; người dùng đặt ưu tiên cao nhất | Vẫn bị chặn do COD; thao tác ưu tiên không bỏ qua cổng tài chính |
| AC07 | K104 vẫn thỏa các cổng khác, mở lại lúc 12:59 rồi 13:00 cùng ngày | 12:59 còn bị chặn; từ 13:00 được đánh giá lại và có thể chọn nếu các cổng hiện hành đều đạt; không đổi hạn gốc chỉ vì giao lại |
| AC08 | Gửi lại cùng sự kiện nhận kho của một kiện hai lần | Chỉ một tác động nhận kho; không tăng số kiện sẵn sàng lên hai; có thể truy kết quả xử lý sự kiện |
| AC09 | Sau nhận kho hợp lệ 07:40, đến bản tin trung chuyển cũ 07:10 | Lưu lịch sử nhưng không kéo lùi kiện khỏi kho chỉ vì bản tin đến sau; trường hợp mâu thuẫn phải có luồng xác minh |
| AC10 | Giữ K101A rồi phát sinh lệnh giữ hàng trước khi chốt | Chốt bị chặn cho kiện/nhóm liên quan, giải thích lệnh giữ mới; không dựa vào kết quả sẵn sàng cũ |
| AC11 | Chốt 3 kiện theo mục 6 nhưng chỉ bàn giao K101A và K103 | Ghi rõ 2 đã bàn giao, K105 chưa bàn giao; COD phần đã bàn giao 300.000 VND; chưa chuyển trách nhiệm K105 |
| AC12 | Thiết bị gửi lặp bằng chứng giao K101A, sau đó gửi số thực thu 280.000 VND | Không tạo lần giao thành công thứ hai; không đưa kiện lại danh sách mới; ghi chênh lệch thiếu 20.000 VND và chưa đóng tài chính theo chính sách ví dụ |
| AC13 | Thiết bị mất kết nối khi người dùng muốn chốt danh sách mới | Theo chính sách mục 7.3, không tạo quyền chốt ngoại tuyến; hiển thị chưa được xác nhận, không báo thành công giả |
| AC14 | Tại lúc xem COD K105 là 400.000 VND; trước lúc chốt có bản cập nhật đã duyệt thành 450.000 VND | Yêu cầu xem/xác nhận dữ liệu mới; không phát hành bảng kê chốt 400.000 VND trong khi thiết bị nhận 450.000 VND mà không có dấu vết phiên bản |

Các ca dùng cùng mã kiện không có nghĩa là phải chạy tuần tự trên một trạng thái đã bị thay đổi. Mỗi ca độc lập bắt đầu từ dữ kiện được mô tả, trừ ca ghi rõ bước kế tiếp. Điều này tránh cộng dồn sai COD hoặc dùng lại kiện đã được bàn giao ở một ca khác.

### 8.3. Những câu hỏi cần chốt với vận hành trước khi triển khai

- Kho nào có quyền xác nhận kiện sẵn sàng? Quét vật lý, nhận trên bảng kê và xác nhận chênh lệch liên hệ thế nào?
- Đối tượng phải giao cùng được xác định bởi đơn hàng, vận đơn hay một nhóm riêng? Ai có quyền thay đổi chính sách và khi nào được áp dụng?
- Với giao phần, số tiền phải thu được phân bổ ở đâu, ai xác nhận và làm sao bảo đảm tổng các phần bằng nghĩa vụ thu hộ còn lại?
- Hạn giao nào dùng cho ưu tiên và hạn nào dùng cho báo cáo SLA? Lịch hẹn mới có căn cứ thay hạn hay chỉ bổ sung lịch thực hiện?
- Một địa chỉ mơ hồ được xử lý ở bộ phận nào? Trong lúc chờ có giữ nguyên kho và trách nhiệm không?
- Giữ chỗ kéo dài bao lâu, tự hết hạn ở trạng thái nào và điều kiện nào cấm trả kiện tự động?
- Ngoại tuyến được phép làm đến đâu? Dấu hiệu nào chứng minh bàn giao thật và ai giải quyết xung đột khi đồng bộ?
- Cách xử lý hàng quá hạn nhưng vẫn giao được là gì? Ai cần thấy cảnh báo và khi nào phải có quyết định điều phối khác?

## 9. Theo dõi chất lượng danh sách

### 9.1. Chỉ số gắn với vấn đề vận hành

Không chỉ theo dõi số danh sách đã lập. Cần quan sát liệu danh sách có giúp đưa đúng hàng ra giao hay không:

- **Tỷ lệ kiện chốt nhưng không bàn giao được:** số kiện chưa bàn giao do không tìm thấy, sai vị trí hoặc thiếu nhóm trên số kiện đã chốt trong cùng phạm vi. Tách nguyên nhân để không đánh đồng điều phối chủ động rút kiện với thất lạc.
- **Thời gian từ đủ điều kiện đến được chọn/bàn giao:** đo riêng từng đoạn. Nêu rõ đo từ lần đủ điều kiện đầu tiên hay lần gần nhất; nếu có thời gian bị giữ phải công bố có loại trừ hay không.
- **Tồn sẵn sàng theo mức rủi ro cam kết:** số kiện đang sẵn sàng nhưng chưa được kế hoạch nào nhận, chia theo địa bàn và mốc mục tiêu. Giữ riêng nhóm đã quá hạn giao.
- **Tồn bị chặn theo lý do và tuổi chặn:** giúp phân công xử lý địa chỉ, thiếu kiện hoặc COD. Khi một kiện có nhiều lỗi, không cộng tổng lý do rồi coi đó là số kiện duy nhất.
- **Số xung đột chọn trùng đã được ngăn và số giao trùng thực tế:** phân biệt một kiểm soát hoạt động tốt với một lỗi vận hành đã xảy ra.
- **Chênh lệch COD theo phần giao:** so số phải thu đã xác nhận với thực thu, rồi thực thu với số đã nộp; không chỉ so một tổng tiền cuối ngày.

Cần thống nhất mẫu số, mốc thời gian và đơn vị kiện/vận đơn cho từng chỉ số. Chỉ số giao đúng hạn được xác định từ kết quả giao và bằng chứng phù hợp, không từ thời điểm tạo danh sách sẵn sàng.

## Lỗi thường gặp và cách sửa

| Lỗi / biểu hiện sai | Nguyên nhân và hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Dùng “đã tới kho đích” để cho chọn mọi kiện | Trộn trạng thái dự kiến với nhận trách nhiệm; người giao nhận danh sách có kiện chưa tới | Chỉ cho qua cổng hiện diện khi có nhận kho hợp lệ và không có chuyển trách nhiệm ra sau đó; K101B vẫn bị chặn ở 08:00 |
| Chọn K102A vì thấy vị trí A-02 | Kiểm tra từng kiện nhưng bỏ chính sách giao cùng; phá vỡ yêu cầu đủ bộ VD102 | Kiểm tra tập thành viên và giữ/chốt nguyên nhóm; báo thiếu K102B thay vì cho chọn lẻ |
| Chỉ lọc hàng còn dư địa dương | Nhầm cảnh báo cam kết với điều kiện sẵn sàng; K103 biến mất và không được cứu vãn | Giữ K103 trong tập sẵn sàng, hiện mốc 07:30 và dư địa −60 phút; tách bộ lọc nguy cơ khỏi cổng chặn |
| Gán COD toàn VD101 cho K101A hoặc cộng cả phần chưa giao | Không quản lý phân bổ; bảng kê thu lặp hoặc giao sai tiền cho người nhận trách nhiệm | Tổng phần chọn chỉ lấy K101A 300.000 VND; đối chiếu riêng các tổng đã chốt, đã bàn giao, thực thu và đã nộp |
| Bản tin cuối đến luôn ghi đè trạng thái, quét lại luôn tăng số lượng | Bỏ nhận diện sự kiện và chuỗi bàn giao; kiện quay ngược về trung chuyển hoặc được đếm hai lần | Giữ nhật ký thời điểm xảy ra/nhận, xử lý lại cùng mã sự kiện không lặp tác động và xác minh khi bằng chứng mâu thuẫn |
| In bảng kê hoặc thao tác ngoại tuyến được coi là bàn giao xong | Trộn ý định với chuyển trách nhiệm; có thể trả nhầm kiện cho đợt khác khi chưa đồng bộ | Chỉ xác nhận trên tập kiện thực nhận có bằng chứng; hiện thao tác tạm chưa xác nhận và không cấp quyền giữ/chốt mới ngoại tuyến theo chính sách mục 7.3 |

## Bài thực hành

Mỗi bài là **một nhánh độc lập** từ bảng 9 kiện tại 08:00 ở mục 6.1. Chỉ áp dụng thay đổi được ghi trong chính bài đó; không kế thừa nhận kho, giữ chỗ hay bàn giao của bài trước. Tiền tệ là VND, mọi mốc trong ngày 15/10/2025 theo UTC+07:00.

1. **Cơ bản, nhận thêm kiện giao phần.** Tại 08:10, K101B được H01 nhận hợp lệ, vị trí A-05; các điều kiện khác giữ nguyên, chưa kiện nào bị giữ chỗ. Lập tập mã kiện sẵn sàng, số sẵn sàng/bị chặn và tổng COD dự kiến. Giải thích tại sao không cộng lại 500.000 VND cho K101B.
2. **Nhóm giao đủ bộ.** Trong nhánh này, K101B được nhận lúc 08:10 và K102B được nhận hợp lệ lúc 08:20; phân bổ COD vẫn như bảng, chưa có giữ chỗ. Lập lại tập sẵn sàng, tổng COD và phép đối chiếu phạm vi 9 kiện. Giải thích vì sao riêng việc nhận K102B làm tăng hai kiện sẵn sàng và quy tắc giữ chỗ của nhóm VD102.
3. **Rủi ro đợt giao lùi giờ.** Trong nhánh này chỉ có K101B được nhận hợp lệ lúc 08:10; đến 08:20, đợt dự kiến lùi từ 08:30 sang 09:00. Tính mốc mục tiêu và dư địa của K101A, K101B, K103. Kết luận mỗi kiện có bị loại khỏi tập sẵn sàng không và đề xuất hành động điều phối, không tự sửa hạn giao.
4. **Nhật ký quét và mất kết nối.** K105 có sự kiện nhận kho E105 xảy ra 07:40, được hệ thống nhận 07:41 rồi gửi lại cùng mã lúc 07:42. Bản tin trung chuyển cũ xảy ra 07:10 đến hệ thống lúc 08:05. Tại 08:06, thiết bị mất kết nối và người dùng muốn giữ K105 cho một danh sách mới. Các bằng chứng không mâu thuẫn về chuỗi trách nhiệm. Nêu trạng thái/vị trí trách nhiệm cần giữ, số tác động nhận kho, kết quả yêu cầu giữ chỗ và viết ba tiêu chí nghiệm thu tương ứng.
5. **Thiết kế dấu vết quyết định.** Tại 08:00, K101A được chốt, K101B chưa nhận kho; đến 08:10 K101B mới nhận hợp lệ. Bản đồ địa bàn DB-8 có hiệu lực từ 09:00, thay DB-7. Đề xuất bộ bằng chứng để giải thích quyết định lúc 08:00 và hai tiêu chí nghiệm thu bảo vệ lịch sử, đồng thời nêu điều kiện kiểm tra lại cho quyết định mới sau 09:00.
6. **Tổng hợp bàn giao, POD và COD.** Danh sách DS-H01-1510-01 chốt K101A, K103, K105 với 700.000 VND. Thực tế chỉ K101A và K103 được bàn giao có xác nhận; sau đó POD101 xác nhận giao K101A trong LG101-02 và được thiết bị gửi lại cùng mã. Thực thu K101A là 280.000 VND, chưa có dữ liệu nộp tiền. Theo chính sách ghi nhận giao vật lý kèm ngoại lệ COD ở mục 6.4, lập bảng kết quả gồm trách nhiệm K105, trạng thái VD101, COD phần bàn giao, chênh lệch tiền, số đã nộp và khả năng chọn lại K101A. Viết ba tiêu chí nghiệm thu bao quát bàn giao thiếu, POD trùng và lệch COD.

<details>
<summary>Đáp án gợi ý bài thực hành 1–6</summary>

1. **K101A, K101B, K103, K105:** 4 sẵn sàng, 5 bị chặn, 0 chiếm dụng; COD **900.000 VND** = 300.000 + 200.000 + 0 + 400.000. K101B chỉ thêm phần 200.000 VND đã phân bổ; dùng cả 500.000 VND sẽ tính lại nghĩa vụ K101A.
2. **K101A, K101B, K102A, K102B, K103, K105:** 6 sẵn sàng, 3 bị chặn, 0 chiếm dụng; **1.300.000 VND** = 900.000 + 150.000 + 250.000. Đối chiếu 9 = 6 + 0 + 3; K104, K106, K107 còn bị chặn. Nhận K102B làm cả nó và K102A qua điều kiện đủ nhóm, nên tăng hai. Giữ/chốt VD102 phải thành công cả hai hoặc không kiện nào, vì chính sách không cho giao lẻ.
3. Mốc mục tiêu K101A và K101B là **08:30**, dư địa mỗi kiện **−30 phút**; K103 là **07:30**, dư địa **−90 phút**. Không kiện nào tự mất tính sẵn sàng vì đổi giờ đợt; phải giữ cảnh báo, kiểm tra phương án đợt khác hoặc xử lý nguy cơ theo thẩm quyền. Hạn 10:30 của VD101 và 10:00 của VD103 không đổi vì mốc kế hoạch nội bộ không phải cam kết khách hàng.
4. H01 vẫn giữ trách nhiệm K105 tại A-03; sự kiện nhận kho chỉ có **một tác động**. Bản tin cũ được lưu lịch sử, không kéo lùi trạng thái; ngoại tuyến không được cấp giữ chỗ mới theo chính sách đang áp dụng. Ba tiêu chí: **AC4.1:** Given E105 đã nhận, When nhận lại cùng mã, Then số kiện và số lần nhận trách nhiệm không tăng; **AC4.2:** Given nhận kho 07:40 hợp lệ, When bản tin 07:10 đến 08:05, Then lưu lịch sử và giữ trách nhiệm H01; **AC4.3:** Given chưa có quyền giữ chỗ, When mất mạng và yêu cầu giữ mới, Then báo chưa được xác nhận, không tạo quyền sở hữu. Các kết quả này bảo vệ sự thật vật lý thay vì thứ tự bản tin tới.
5. Lưu ảnh chụp đánh giá/chốt 08:00; quan hệ VD101–K101A/K101B; chính sách cho giao phần; sự kiện nhận K101A và bằng chứng K101B chưa được nhận tại lúc đó; phiên bản địa chỉ, DB-7, cam kết, phân bổ COD 300.000/200.000 VND; người chốt, phiên bản bộ quy tắc và danh sách. **AC5.1:** Given nhận K101B lúc 08:10, When xem lại quyết định 08:00, Then K101B vẫn là chưa sẵn sàng trong ảnh lịch sử. **AC5.2:** Given DB-8 có hiệu lực 09:00, When tra quyết định 08:00, Then còn thấy DB-7 và căn cứ cũ; quyết định chốt mới sau 09:00 phải kiểm tra bản đồ có hiệu lực và đánh giá lại địa bàn/cam kết. Không sửa ngược lịch sử vì dữ liệu mới không chứng minh kiện đã có ở kho trước đó.
6. **K105 còn trách nhiệm kho, chưa bàn giao**; VD101/DH101 **giao một phần** vì K101B chưa giao; COD phần bàn giao **300.000 VND**; K101A phải thu 300.000, thực thu 280.000 nên **thiếu 20.000 VND**; số đã nộp **chưa xác nhận**, không điền 280.000 hoặc 0 như một sự thật; K101A **không được chọn giao lại**. **AC6.1:** Given bản chốt 3 kiện, When chỉ xác nhận nhận K101A/K103, Then ghi 2 đã bàn giao, K105 chưa bàn giao và COD phần nhận 300.000. **AC6.2:** Given POD101 đã được chấp nhận, When gửi lại cùng mã, Then không tạo kết quả/lần giao thành công thứ hai. **AC6.3:** Given phải thu 300.000, When ghi 280.000 thực thu, Then mở chênh lệch thiếu 20.000, giữ nguyên nghĩa vụ gốc và chưa đóng tài chính. Tách các hồ sơ này tránh biến tiền chưa đối soát thành quyền giao lại kiện đã giao.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao đơn vị dòng nền nên là kiện thay vì đơn hàng hoặc vận đơn? Mã lần giao bổ sung điều gì?
2. Dư địa âm có chứng minh đã vi phạm hạn giao không? Nó khác lệnh giữ hàng ở điểm nào?
3. Vì sao số kiện sẵn sàng cộng tổng số lý do chặn có thể không bằng số kiện trong phạm vi?
4. In danh sách đã chốt có đủ để chuyển trách nhiệm giữ hàng sang người giao không? Cần căn cứ gì?
5. Tạo một lần giao lại có tự đặt lại hạn SLA không? Cần giữ hai thông tin thời gian nào riêng?
6. Vì sao COD còn tranh chấp không làm kiện đã có bằng chứng giao hợp lệ trở thành sẵn sàng giao mới?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra 1–6</summary>

1. Một đơn/vận đơn có thể nhiều kiện và mỗi kiện có hiện diện, phần giao, COD khác nhau. Lần giao phân biệt từng lần thực hiện và bằng chứng/kết quả của lần đó; làm mới danh sách không tạo thêm lần giao.
2. Không. Dư địa âm là vượt mốc kế hoạch tính ngược, có thể vẫn chưa tới hạn cam kết; cần cảnh báo nguy cơ. Lệnh giữ đang hiệu lực là cổng chặn, nên ưu tiên khẩn không được vượt qua lệnh giữ.
3. Một kiện có thể mang nhiều mã chặn nên tổng theo lý do có thể đếm lặp; còn kiện đang chiếm dụng phải có nhóm riêng. Muốn cộng khớp phạm vi phải dùng các tập loại trừ nhau hoặc chọn một lý do chính mà vẫn giữ chi tiết.
4. Không. Bản chốt chỉ xác lập kế hoạch; cần tập mã kiện quét đối chiếu và xác nhận nhận bàn giao hợp lệ, có người nhận/người giao cùng dấu vết thời điểm. Chỉ phần thực nhận được chuyển trách nhiệm.
5. Không. Giữ hạn cam kết gốc và lịch hẹn thực hiện mới riêng; chỉ thay hạn tính SLA khi có căn cứ/thẩm quyền theo chính sách. Nếu không, việc giao lại sẽ che chậm của lượt trước.
6. Bằng chứng giao xác định phần vật lý đã hoàn tất, còn tranh chấp COD thuộc hồ sơ nghĩa vụ tiền. Đưa lại kiện vào danh sách sẽ tạo nguy cơ giao trùng mà không giải quyết được chênh lệch tiền; cần luồng đối soát riêng.

</details>

## Checklist nghiệm thu

- [ ] Kiểm tra từng dòng truy được mã kiện, vận đơn, đơn hàng và lần giao liên quan; tổng không gộp nhầm các đơn vị.
- [ ] Với từng kiện sẵn sàng, mở được sự kiện nhận kho hợp lệ, vị trí và bên đang chịu trách nhiệm; dữ liệu dự kiến đến không đủ qua cổng này.
- [ ] Địa bàn khớp duy nhất và đúng phiên bản có hiệu lực; địa chỉ mơ hồ được chặn kèm bộ phận xử lý.
- [ ] Hạn giao có ngày, múi giờ, nguồn; mốc xuất mục tiêu và dư địa tính đúng, không tự thay hạn khi giao lại hoặc lùi đợt.
- [ ] Kiện sát/quá mốc mục tiêu vẫn nhìn thấy khi các cổng khác đạt; lệnh giữ, thiếu nhóm và COD chưa xác nhận vẫn chặn được.
- [ ] Thử hai người chọn đồng thời: không tạo hai quyền giữ/chốt cho một kiện; nhóm đủ bộ không bị giữ thành công một nửa.
- [ ] Chốt kiểm tra lại dữ liệu hiện hành; bản in, thiết bị và lịch sử phân biệt phiên bản thay đổi địa chỉ, cam kết, COD và danh sách.
- [ ] Thử quét trùng, bản tin cũ đến muộn và ngoại tuyến: không đếm lặp, không lùi trách nhiệm sai, không báo đã chốt mới khi chưa được xác nhận.
- [ ] Bàn giao thiếu chỉ chuyển trách nhiệm phần đã xác nhận; POD giao phần không làm đơn/vận đơn hoàn thành toàn bộ hoặc tái xuất hiện kiện đã giao.
- [ ] Đối chiếu riêng COD phần chọn, phần bàn giao, phải thu, thực thu và đã nộp; thiếu 20.000 VND mở ngoại lệ mà không sửa nghĩa vụ gốc; bằng chứng chỉ cấp cho vai trò được phân quyền.

## Ghi nhớ

**Điểm cần giữ:** Danh sách tốt không chỉ là một bộ lọc “đang ở kho”. Nó là kết quả có căn cứ của việc kiểm tra từng kiện, giữ đúng nhóm giao cùng, gắn địa bàn có hiệu lực, phơi bày rủi ro cam kết và bảo toàn trách nhiệm vật lý lẫn tiền thu hộ qua từng lần bàn giao.

## Tài liệu tham khảo

- [GS1 — EPCIS và Core Business Vocabulary](https://www.gs1.org/): từ trang chính thức, tra bộ chuẩn EPCIS/CBV để tham khảo cách mô tả sự kiện nhận/giao, thời điểm, vị trí và ngữ cảnh nghiệp vụ phục vụ truy vết kiện.
- [Universal Postal Union — Chuẩn địa chỉ S42](https://www.upu.int/): tra tài liệu S42 về thành phần và mẫu địa chỉ để làm rõ dữ liệu đầu vào trước ánh xạ địa bàn; không dùng tên địa bàn tự do thay quy tắc vùng phục vụ nội bộ.
- [UNECE / UN/CEFACT — Buy-Ship-Pay Reference Data Model](https://unece.org/): tra mô hình dữ liệu tham chiếu Buy-Ship-Pay để đối chiếu quan hệ lô hàng, vận chuyển, chứng từ và các bên khi xây bản danh sách/bàn giao.

Các liên kết dẫn trang gốc chính thức để tra đúng tên chuẩn. Các nguồn hỗ trợ mô hình sự kiện, địa chỉ và chứng từ, không quy định thay hợp đồng SLA, chính sách COD hay địa bàn có hiệu lực của đơn vị. Các ngưỡng và chính sách số trong bài là giả định học tập ở mục 6.1.
