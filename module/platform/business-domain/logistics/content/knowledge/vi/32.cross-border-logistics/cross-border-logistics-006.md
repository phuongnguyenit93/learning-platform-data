# Xử lý chênh lệch số kiện hoặc nội dung khai báo khi kiểm tra

> **Trọng tâm bài học:** Phân tích chênh lệch bằng cách đối chiếu đúng tập kiện, nội dung hàng và phiên bản hồ sơ tại cùng một mốc kiểm tra. **Nguyên tắc cốt lõi:** Giữ tách biệt dữ liệu đã khai, quan sát có bằng chứng và quyết định có thẩm quyền; chỉ chuyển trạng thái hoặc bàn giao đúng phần đã đủ điều kiện, không sửa dữ liệu để làm biến mất chênh lệch.

## Mục tiêu học tập

- Phân biệt đơn hàng, kiện hàng, vận đơn, dòng khai và lần giao khi xác định phạm vi một chênh lệch.
- Tính tập kiện thiếu, kiện ngoài bảng kê và chênh lệch nội dung theo đúng loại hàng, đơn vị và mốc nhận.
- Thiết kế hồ sơ chênh lệch nối được chứng từ gốc, bằng chứng kiểm tra, trách nhiệm giữ hàng và quyết định xử lý.
- Xác định điều kiện bàn giao một phần khi có quét trùng, dữ liệu đến muộn, phiên bản cũ hoặc mất kết nối.
- Viết tiêu chí nghiệm thu nối kết quả kiểm tra với bàn giao, POD và đối soát COD mà không nhân đôi hàng hoặc tiền.

Trong luồng logistics xuyên biên giới, một lô hàng có thể đến điểm kiểm tra với số kiện thực tế khác bảng kê, hoặc nội dung trong một kiện không khớp hồ sơ khai báo. Việc cần làm không phải là sửa dữ liệu cho các màn hình cùng hiện một con số. Cần xác định điều gì đã được khai, điều gì thực sự được quan sát, ai đang giữ hàng, ai có quyền quyết định và điều kiện nào cho phép tiếp tục từng phần của luồng hàng.

Bài học tập trung vào phân tích nghiệp vụ khi phát hiện và xử lý chênh lệch: đối chiếu chứng từ với hàng thực tế, ghi nhận bằng chứng, kiểm soát trạng thái, phân định trách nhiệm và xác định tiêu chí nghiệm thu. Không trình bày lại kỹ thuật BA nền tảng hay hướng dẫn thực hiện thủ tục pháp lý của một quốc gia.

> Các mã, mức tiền, quy tắc tạm giữ và thẩm quyền trong bài đều là giả định học tập. Hàng ví dụ chỉ gồm đồ dùng thông thường, không nguy hiểm. Với hồ sơ khai báo chính thức, quyết định sửa đổi, tiếp tục giữ hoặc cho hàng đi phải do bên có thẩm quyền trong quy trình áp dụng xem xét. Nhân viên vận hành không được tự coi một chỉnh sửa nội bộ là chấp thuận của cơ quan chức năng.

## 1. Đối chiếu đúng đối tượng, đúng điểm và đúng phiên bản

### 1.1. Không dùng thay thế các khái niệm

| Đối tượng | Ý nghĩa trong xử lý chênh lệch | Nhầm lẫn cần tránh |
|---|---|---|
| Đơn hàng | Cam kết thương mại về hàng hóa, số lượng và nghĩa vụ với khách | Một đơn hàng không nhất thiết bằng một kiện hoặc một vận đơn |
| Kiện hàng | Đơn vị đóng gói vật lý có định danh để nhận, lưu và bàn giao | Số lần quét không phải số kiện; số kiện không phải số sản phẩm trong kiện |
| Vận đơn | Đối tượng quản lý vận chuyển; liên kết đến một hoặc nhiều kiện theo mô hình của doanh nghiệp | Một kiện được thông quan hoặc được cho đi không có nghĩa cả vận đơn đã hoàn tất |
| Lô/bảng kê | Tập hợp kiện dự kiến đi qua một mốc hoặc được bàn giao cùng một đợt | Một bảng kê khác phiên bản có thể có danh sách kiện khác |
| Lần giao | Một lần thực hiện giao đến người nhận, có kết quả riêng | Kiểm tra, tạm giữ hay giải phóng hàng tại cửa khẩu không phải một lần giao khách |
| Dòng khai báo | Nội dung hàng hóa được khai theo cấu trúc hồ sơ đang áp dụng | Mã kiện không tự chứng minh loại hàng, số lượng hàng hay tính đúng của dòng khai báo |
| Hồ sơ chênh lệch | Bản ghi vấn đề, phạm vi ảnh hưởng, bằng chứng và quyết định xử lý | Đóng một vấn đề không đồng nghĩa toàn bộ lô đã được phép rời điểm kiểm tra |

Ví dụ, vận đơn `VD-8802` có hai kiện `K-C`, `K-D`. Kiện `K-C` có chênh lệch nội dung, còn `K-D` chưa phát hiện chênh lệch. Hệ thống cần giữ quan hệ này để mô tả chính xác: vận đơn có một kiện đang chờ xử lý, không phải “hai đơn hàng lỗi” hoặc “giao thất bại hai lần”.

### 1.2. Một phép so sánh phải có cùng phạm vi

Trước khi kết luận thiếu hoặc thừa, BA cần làm rõ:

- **Mốc kiểm soát:** đang đếm lúc nhận tại điểm kiểm tra, sau khi mở kiện, hay khi bàn giao rời điểm kiểm tra?
- **Đơn vị đếm:** kiện vận chuyển, bao gom, pallet hay sản phẩm? Một bao gom chứa năm kiện không làm năm kiện biến thành một kiện.
- **Tập đối chiếu:** bảng kê nào, phiên bản nào, danh sách định danh nào được chốt cho mốc đó?
- **Thời điểm chốt:** kiểm đếm đã kết thúc hay vẫn đang tiếp nhận? Một xe chưa dỡ xong không được đối xử như một đợt nhận đã đóng.
- **Phạm vi quan sát:** toàn lô, một kiện, hay chỉ phần được mở kiểm tra có thẩm quyền? Không suy rộng kết quả một kiện ra tất cả kiện chưa kiểm tra.

Nếu chưa xác định được phạm vi, ghi nhận “chưa đủ cơ sở đối chiếu”, không tùy chọn số liệu thuận tiện nhất. Nếu dữ liệu thuộc hai phiên bản bảng kê khác nhau, phải làm rõ quan hệ giữa hai phiên bản trước khi tính chênh lệch.

## 2. Phân loại chênh lệch để chọn luồng xử lý

| Loại vấn đề | Dấu hiệu | Việc phải xác minh | Điều không được tự suy diễn |
|---|---|---|---|
| Thiếu kiện theo bảng kê | Kiện nằm trong tập dự kiến nhưng chưa thấy tại mốc đang nhận | Vị trí cuối có bằng chứng, đợt dỡ hàng, bàn giao liên quan, khả năng quét thiếu | Chưa quan sát tại điểm này chưa đồng nghĩa đã mất hàng |
| Thừa kiện tại điểm nhận | Có kiện thực tế không thuộc tập dự kiến | Định danh, chủ sở hữu, bảng kê liên quan và bên giao | Không tự thêm vào lô để làm số đếm khớp |
| Trùng ghi nhận | Một mã xuất hiện nhiều lần trong nhật ký | Quét lại cùng kiện hay hai vật thể cùng mang một mã | Không phải mọi lần quét lặp đều là một bản ghi lỗi có thể bỏ qua |
| Sai định danh | Mã trên kiện không khớp hồ sơ hoặc không đọc được | Nhãn, quan hệ kiện với vận đơn và bằng chứng xác nhận | Không tự gán sang kiện đang bị thiếu chỉ vì số lượng vừa đủ |
| Chênh số lượng hàng trong kiện | Dòng khai nêu một số lượng, kiểm tra được phép cho thấy số khác | Đơn vị tính, quy cách đóng gói, phạm vi và kết quả kiểm tra | Tổng số đơn vị bằng nhau không chứng minh đúng từng loại hàng |
| Chênh nội dung khai báo | Loại hàng quan sát được khác nội dung hồ sơ | Dòng khai, nguồn khai, kết quả kiểm tra, phiên bản chứng từ | Không sửa mô tả thành tên chung để che chênh lệch |
| Chưa đủ bằng chứng | Chỉ có ảnh thiếu góc, cân chưa xác nhận hoặc báo cáo gián tiếp | Cần kiểm tra bổ sung nào và ai có quyền thực hiện | Dữ liệu chưa chắc chắn không phải kết quả đã xác nhận |

Một hồ sơ có thể có nhiều vấn đề độc lập. Chênh số kiện và chênh nội dung không triệt tiêu nhau. Tìm thấy kiện bị thiếu cũng không giải quyết được nội dung sai trong một kiện khác.

Chênh khối lượng hoặc tình trạng bao gói có thể là tín hiệu cần xác minh, nhưng không thay thế kết quả xác định số kiện và nội dung được phép kiểm tra. Không suy ra chính xác số sản phẩm chỉ bằng việc chia khối lượng nếu quy trình không có căn cứ được chấp thuận.

## 3. Bộ dữ liệu tối thiểu để xử lý có thể truy vết

### 3.1. Tách số khai, số quan sát và số được xác nhận

Một bản ghi chênh lệch nên giữ ít nhất các nhóm dữ liệu sau:

| Nhóm | Trường nghiệp vụ tiêu biểu | Mục đích |
|---|---|---|
| Phạm vi | Mã hồ sơ chênh lệch, lô, điểm kiểm tra, mốc đối chiếu | Không ghép nhầm hai đợt nhận hoặc hai địa điểm |
| Đối tượng | Danh sách kiện, vận đơn, đơn hàng liên quan; dòng khai liên quan | Biết chính xác đối tượng chịu tác động |
| Cơ sở khai | Mã bảng kê/hồ sơ, phiên bản, thời điểm chốt, số và nội dung đã khai | Giữ nguyên căn cứ ban đầu |
| Quan sát thực tế | Số kiện nhìn thấy, tập mã, kết quả kiểm tra nội dung, đơn vị tính, phạm vi kiểm tra | Phân biệt dữ kiện thực tế với kỳ vọng |
| Độ tin cậy | Người ghi nhận, người xác nhận, phương thức kiểm tra, trạng thái sơ bộ/xác nhận | Không dùng báo cáo sơ bộ làm kết luận cuối |
| Bằng chứng | Nhật ký quét, biên bản kiểm đếm, ảnh phù hợp, bảng kê giao nhận và tham chiếu kiểm tra chính thức | Cho phép đối chiếu lại mà không phải dựa vào lời kể |
| Thời gian | Thời điểm phát sinh, thời điểm hệ thống nhận dữ liệu, múi giờ/độ lệch giờ nếu có | Xử lý cập nhật muộn và tránh đảo lịch sử |
| Trách nhiệm | Bên đang giữ hàng, bên cần cung cấp thông tin, người được xử lý hồ sơ | Phân công việc mà không vội quy lỗi |
| Quyết định | Ai quyết định, nội dung, phạm vi kiện/dòng khai, điều kiện, phiên bản hồ sơ áp dụng | Kiểm soát đúng quyền và đúng đối tượng |
| Kết thúc | Kết quả đối chiếu, vấn đề còn mở, biên bản bàn giao tiếp theo | Chứng minh điều kiện đóng hồ sơ |

“Số thực nhận” phải đi kèm mốc nhận. Nếu bên giao khai năm kiện nhưng bên nhận xác nhận chỉ có bốn kiện, biên bản cần thể hiện cả hai phía và phần chưa thống nhất. Không sửa chữ ký nhận trước đó hoặc biến số khai của bên giao thành số thực nhận của bên nhận.

### 3.2. Kiểm đếm bằng tập định danh

Giả sử `E` là tập mã kiện dự kiến theo bảng kê đã chốt và `A` là tập mã kiện được xác nhận có mặt tại điểm nhận:

- Kiện dự kiến chưa quan sát: `E \ A`.
- Kiện quan sát ngoài bảng kê: `A \ E`.
- Kiện có mặt và thuộc bảng kê: `E ∩ A`.
- Chênh số lượng tổng: `|A| - |E|`.

Phải xem cả hiệu tập hợp, không chỉ con số tổng. Ví dụ dự kiến `K-A, K-B, K-C`, thực tế `K-A, K-B, K-X` thì tổng đều bằng ba nhưng vẫn thiếu `K-C` và thừa `K-X`.

Tập `A` không đơn giản là tất cả mã từng được quét trong ngày. Một lượt quét ở kho trước, một mã trùng hoặc một sự kiện đã được xác định là nhầm mốc không chứng minh kiện đang hiện diện tại điểm kiểm tra này. Với kiện chưa xác định được mã, phải ghi riêng số vật thể chưa định danh, không bỏ khỏi kiểm đếm và cũng không gán tùy tiện vào tập mã còn thiếu.

## 4. Luồng nghiệp vụ từ phát hiện đến bàn giao tiếp

```mermaid
flowchart TD
    A["Chốt phạm vi nhận và phiên bản bảng kê"] --> B["Đối chiếu tập kiện và nội dung được phép kiểm tra"]
    B --> C{"Có chênh lệch hoặc chưa đủ bằng chứng?"}
    C -->|Có| D["Mở vấn đề và lưu bằng chứng gốc"]
    D --> E["Áp dụng chặn đúng phạm vi và xác minh"]
    E --> F["Bên có thẩm quyền xem xét hồ sơ"]
    F --> G{"Có quyết định cho tiếp tục đúng phần?"}
    G -->|Chưa có| E
    G -->|Có| H["Kiểm tra hiện diện, phiên bản và mọi lý do chặn"]
    C -->|Không| H
    H --> I{"Đủ mọi điều kiện bàn giao?"}
    I -->|Chưa đủ| E
    I -->|Đủ| J["Lập bảng kê đi tiếp và xác nhận thực giao"]
    J --> K["Cập nhật bên giữ hàng và theo dõi vấn đề còn mở"]
```

Nhánh không phát hiện chênh lệch vẫn phải qua kiểm tra điều kiện bàn giao; sơ đồ không thay thế quyết định của bên có thẩm quyền. Vòng chờ thể hiện công việc xác minh còn mở, không phải cơ chế tự chấp thuận khi hết thời gian.

### Bước 1: Ghi nhận phát hiện, giữ nguyên dấu vết ban đầu

Nhân viên nhận hàng mở hồ sơ chênh lệch gắn với đợt nhận và phiên bản bảng kê. Lưu dữ liệu khai cùng bằng chứng quan sát, đánh dấu đây là phát hiện sơ bộ hay đã được kiểm đếm xác nhận. Không xóa lượt quét để số liệu đẹp hơn và không sửa bảng kê gốc thành số vừa đếm được.

Nếu phát hiện hai vật thể cùng mã, ghi nhận cả hai vật thể và chặn quyết định dựa trên mã đó cho đến khi định danh được xác minh. Việc khử trùng bản tin kỹ thuật không được làm biến mất vấn đề nhãn trùng ngoài thực địa.

### Bước 2: Tạm dừng đúng phạm vi được quy định

Gắn lý do chặn tương ứng lên kiện, vận đơn hoặc lô theo quy trình. Nếu chưa xác định phạm vi có thể tách xử lý, mặc định không tự cho phần còn lại đi. Chuyển yêu cầu xác định phạm vi sang bên có thẩm quyền.

Phân biệt rõ:

- **Chặn nghiệp vụ trong hệ thống:** ngăn phân tuyến hoặc xuất bàn giao khi thiếu điều kiện.
- **Hàng đang nằm trong quyền giữ thực tế của điểm kiểm tra:** cần vị trí, số lượng và người chịu trách nhiệm bảo quản.
- **Quyết định giữ/cho tiếp tục của bên có thẩm quyền:** có nội dung và phạm vi riêng, không được suy ra từ một nút bấm nội bộ.

Kiện dự kiến nhưng chưa có mặt vẫn có thể mang cờ “chưa đối chiếu xong”, nhưng không được báo cáo là đang được giữ vật lý tại kho này.

### Bước 3: Đối chiếu lại tại cùng mốc

Kiểm tra đợt nhận đã chốt chưa, số bao gom/pallet có quy đổi đúng không, mã có đọc sai không và có sự kiện từ địa điểm khác bị gộp vào không. Kiểm đếm lại theo quy trình, có xác nhận độc lập khi quy định yêu cầu. Việc mở kiểm tra nội dung chỉ do người được phép thực hiện và chỉ trong phạm vi được phép.

Kết quả đối chiếu có thể là:

- Sai lệch do dữ liệu, nhưng hàng thực tế khớp; vẫn lưu nguyên nhân và dấu vết sửa dữ liệu.
- Chênh lệch vật lý được xác nhận; giữ hồ sơ mở để xác minh và quyết định.
- Chưa đủ bằng chứng; tiếp tục chờ, nêu rõ dữ liệu còn thiếu và người phụ trách.

### Bước 4: Thu thập giải trình và đề xuất xử lý

Bên phụ trách chứng từ đối chiếu hồ sơ nguồn; bên giao cung cấp bằng chứng bàn giao; điểm đang giữ hàng xác nhận hiện trạng. Hồ sơ ghi rõ thông tin nào là giải trình của một bên, thông tin nào đã được kiểm chứng.

Các đề xuất có thể gồm xác nhận lại định danh, tìm kiếm trong phạm vi được giao, cập nhật dữ liệu nội bộ có truy vết, chuẩn bị hồ sơ điều chỉnh để bên có thẩm quyền xem xét, hoặc tiếp tục giữ chờ thông tin. Một đề xuất không phải quyết định cho hàng đi.

### Bước 5: Ghi nhận quyết định có phạm vi rõ ràng

Quyết định phải tham chiếu đúng kiện hoặc dòng khai, đúng phiên bản hồ sơ và các điều kiện đi kèm. Nếu cho phép xử lý tách phần, cần danh sách phần được phép, phần còn giữ và trách nhiệm bàn giao mỗi phần. Nếu không có chấp thuận tách phần, hệ thống không tự tách chỉ vì vài kiện không phát hiện vấn đề.

Không được coi “đã cập nhật hệ thống”, “đã gửi hồ sơ” hoặc “đã có người xem” là “đã được chấp thuận”. Cũng không gán quyền sửa khai báo chính thức cho mọi nhân viên kho chỉ vì họ được ghi nhận kết quả kiểm đếm.

### Bước 6: Kiểm tra điều kiện xuất và thực hiện bàn giao

Trước khi cho kiện rời điểm kiểm tra, đối chiếu hiện diện vật lý, quyết định hợp lệ, hồ sơ đang có hiệu lực, lý do chặn còn mở và quyền thực hiện của người thao tác. Tạo bảng kê bàn giao mới từ đúng danh sách được phép. Bên giao và bên nhận xác nhận số kiện thực tế của lần bàn giao mới.

Nếu quyết định cho đi đã có nhưng kiện không tìm thấy tại vị trí dự kiến, dừng thao tác xuất và mở xác minh hiện diện. Quyền được đi không chứng minh hàng đã đi, cũng không chứng minh hàng còn ở đó.

### Bước 7: Đóng vấn đề và theo dõi phần còn lại

Chỉ đóng từng vấn đề khi có kết quả và bằng chứng đáp ứng điều kiện của vấn đề đó. Hồ sơ tổng vẫn mở nếu còn kiện chưa đối chiếu hoặc còn dòng khai chưa được xử lý. Ghi riêng thời điểm có quyết định, thời điểm thực sự bàn giao và thời điểm hồ sơ được đóng.

Phân công một đầu mối xử lý không có nghĩa đã xác định bên đó phải bồi thường. Trách nhiệm tổn thất hoặc nghĩa vụ tài chính cần dựa trên kết quả xác minh và cơ chế đã được doanh nghiệp chấp thuận, không chỉ dựa vào ai quét mã cuối cùng.

## 5. Thiết kế trạng thái không làm mất ý nghĩa vận hành

### 5.1. Không dồn tất cả vào một trường trạng thái

Một kiện có thể đồng thời đang có mặt tại điểm kiểm tra, đã kiểm đếm xong, đang chờ duyệt điều chỉnh chứng từ và chưa được phép bàn giao. Một trường `status = lỗi` không cho vận hành biết bước tiếp theo.

Nên phân biệt các chiều trạng thái:

| Chiều | Ví dụ giá trị | Câu hỏi được trả lời |
|---|---|---|
| Hiện diện/bàn giao | Dự kiến đến, đã nhận có bảo lưu, đã xác nhận nhận, đã bàn giao đi | Kiện ở đâu và ai đang giữ? |
| Đối chiếu số kiện | Chưa chốt, khớp, thiếu, thừa, chưa xác định mã | Kết quả so với bảng kê là gì? |
| Kiểm tra nội dung | Chưa kiểm tra, đang kiểm tra, khớp trong phạm vi kiểm tra, có chênh lệch | Đã biết gì về nội dung và phạm vi đã kiểm tra? |
| Hồ sơ chênh lệch | Mở, chờ bằng chứng, chờ xem xét, đã có kết quả, đã đóng | Vấn đề đang ở bước nào? |
| Điều kiện tiếp tục | Bị chặn, chờ quyết định, được phép trong phạm vi xác định | Có thể làm bước vận hành nào tiếp theo? |
| Giao đến khách | Chưa giao, có lần giao chưa thành công, giao một phần, giao đủ | Kết quả giao hàng cuối chặng ra sao? |

Trạng thái “khớp trong phạm vi kiểm tra” không được hiển thị như “mọi nội dung của lô đã được kiểm tra”. Đối tượng chưa mở kiểm tra không tự chuyển sang “đã kiểm tra khớp” khi một kiện khác đạt.

### 5.2. Quy tắc chuyển trạng thái tiêu biểu

| Sự kiện/yêu cầu | Điều kiện cần | Kết quả hợp lệ | Kết quả không hợp lệ |
|---|---|---|---|
| Chốt kiểm đếm thiếu kiện | Đợt nhận đã chốt, có tập dự kiến và tập thực nhận xác nhận | Mở vấn đề thiếu, giữ nguyên số dự kiến và số thực nhận | Sửa số dự kiến giảm đi để hết cảnh báo |
| Phát hiện lệch nội dung | Có kết quả kiểm tra được phép, gắn đúng kiện và dòng khai | Mở vấn đề nội dung, áp dụng chặn theo phạm vi quy định | Đổi tên hàng không lưu lịch sử |
| Gửi đề xuất sửa hồ sơ | Đã có căn cứ và người có quyền chuẩn bị | Chuyển chờ xem xét, lưu phiên bản đề xuất | Tự đánh dấu đã được cho đi |
| Nhận chấp thuận điều chỉnh | Đúng người/bên có quyền, đúng đối tượng và phiên bản | Ghi hiệu lực của điều chỉnh theo quyết định | Ghi đè hồ sơ cũ hoặc áp dụng sang lô khác |
| Yêu cầu bàn giao một phần | Có cho phép tách phần và mọi điều kiện của từng kiện đều đạt | Chỉ tạo bảng kê cho danh sách được phép | Giải phóng toàn vận đơn do một kiện đạt |
| Phát hiện bằng chứng mới sau khi xử lý | Bằng chứng có nguồn, được kiểm tra theo quy trình | Mở vấn đề bổ sung hoặc mở lại, đánh giá các bước tiếp theo | Xóa lịch sử chấp thuận hay tự viết lại việc đã xảy ra |

Một kiện có thể có nhiều lý do chặn. Gỡ lý do “sai nội dung đã được xử lý” không được đồng thời gỡ lý do “chưa xác minh định danh”. Quy tắc được phép bàn giao phải xét toàn bộ lý do còn hiệu lực.

## 6. Sản phẩm mẫu: đúng số lượt quét nhưng vẫn thiếu kiện

### 6.1. Dữ kiện tại điểm kiểm tra

Doanh nghiệp giả định nhận lô `LO-024` tại điểm `KT-01`. Bảng kê `BK-024/v3` đã chốt trước đợt nhận này gồm năm kiện:

| Đơn hàng | Vận đơn | Kiện dự kiến | Nội dung liên quan |
|---|---|---|---|
| `DH-701` | `VD-8801` | `K-A`, `K-B` | Đồ dùng văn phòng thông thường |
| `DH-702` | `VD-8802` | `K-C`, `K-D` | Riêng `K-C` được khai là 8 quyển sổ giấy |
| `DH-703` | `VD-8803` | `K-E` | Đồ dùng văn phòng thông thường |

Bên giao trình bảng kê năm kiện. Bên nhận chưa ký xác nhận đủ năm kiện. Sau khi hoàn tất dỡ hàng và kiểm đếm có xác nhận, tại `KT-01` chỉ có `K-A, K-B, K-C, K-D`, không có vật thể chưa định danh. Nhật ký quét tại điểm nhận có năm dòng: `K-A, K-B, K-C, K-D, K-D`. Dòng thứ năm là lần quét lại cùng một kiện `K-D`, không phải kiện vật lý thứ năm.

Một bản tin về `K-E` đến hệ thống muộn. Bản tin đó là lượt quét tại điểm trung chuyển `TC-02` trước đợt nhận này, không phải bằng chứng `K-E` đã đến `KT-01`.

Trong phạm vi kiểm tra được phép, nhân sự phụ trách mở kiểm tra riêng `K-C`: thực tế có 6 quyển sổ giấy và 2 bìa đựng giấy thông thường. Các kiện còn lại mới được xác nhận hiện diện, chưa có kết quả kiểm tra nội dung trong tình huống này.

### 6.2. Kết quả cần ghi

**Đối chiếu số kiện:**

- Dự kiến: 5 kiện; thực nhận xác nhận tại `KT-01`: 4 kiện.
- Chênh tổng: `4 - 5 = -1 kiện`.
- Thiếu tại mốc đối chiếu: `K-E`; chưa có kết luận mất hàng.
- Không có kiện thừa theo dữ kiện đã xác nhận.
- Lượt quét lặp `K-D` vẫn được lưu trong nhật ký nhưng không tăng số kiện thực nhận.

**Đối chiếu nội dung `K-C`:**

| Loại hàng | Số khai | Số kiểm tra | Chênh lệch thực tế trừ khai |
|---|---:|---:|---:|
| Sổ giấy, đơn vị quyển | 8 | 6 | -2 |
| Bìa đựng giấy, đơn vị cái | 0 | 2 | +2 |

Có hai chênh lệch theo loại hàng, dù tổng số vật phẩm đều bằng tám. Không cộng “quyển” và “cái” rồi kết luận nội dung khớp. Hồ sơ cần mô tả thực tế được kiểm tra, không thay hai bìa giấy bằng hai quyển sổ trên màn hình.

**Hai vấn đề độc lập:**

- `CL-024-01`: thiếu `K-E` tại đợt nhận `KT-01`.
- `CL-024-02`: nội dung `K-C` không khớp dòng khai.

Cả hai cùng liên kết `LO-024`, nhưng có bằng chứng, người phụ trách và điều kiện kết thúc riêng.

### 6.3. Quy tắc giả định về giữ và tách phần

Quy trình học tập của doanh nghiệp quy định: khi phát hiện chênh lệch tại mốc này, chưa bàn giao tiếp bất kỳ kiện nào của lô cho đến khi bên có thẩm quyền xác định phạm vi được đi. Đây là quy tắc giả định cho tình huống, không phải quy định chung của mọi tuyến xuyên biên giới.

Sau xem xét, giả sử có quyết định hợp lệ `QD-12` cho phép tiếp tục với đúng `K-A, K-B, K-D`, còn `K-C` chờ xử lý hồ sơ nội dung. `K-E` tiếp tục ở trạng thái chưa xác định hiện diện tại `KT-01`. Khi đó:

| Kiện | Kết quả hiện diện tại `KT-01` | Điều kiện tiếp tục |
|---|---|---|
| `K-A`, `K-B`, `K-D` | Có mặt, đã nhận có xác nhận | Được phép theo `QD-12`, vẫn kiểm tra các điều kiện xuất khác trước bàn giao |
| `K-C` | Có mặt | Chưa được phép, vấn đề nội dung còn mở |
| `K-E` | Chưa có bằng chứng có mặt | Không thể xuất bàn giao từ `KT-01`; tiếp tục xác minh |

Bảng kê đi tiếp chỉ được chứa ba kiện được phép. Số thực nhận của đợt trước vẫn là bốn. Không đổi bảng kê nhận thành ba kiện để trùng bảng kê xuất và không ghi lô “hoàn tất” khi hai vấn đề còn mở.

Nếu sau đó tìm thấy `K-E` tại `TC-02`, chỉ cập nhật bằng chứng vị trí và trách nhiệm xử lý tiếp. Chỉ khi kiện được vận chuyển, đến `KT-01` và được tiếp nhận theo quy trình mới có thể xác nhận hiện diện tại đây. Sự kiện tìm thấy ở nơi khác không được biến thành một lần nhận hàng tại `KT-01`.

### 6.4. Bộ kết quả đầu-cuối cho đợt nhận và bàn giao được phép

Để hoàn tất nhánh được đi của ví dụ, giả sử người phụ trách đã xác minh `QD-12` còn hiệu lực tại lúc xác nhận xuất, ba kiện `K-A, K-B, K-D` có mặt và không còn lý do chặn nào áp dụng cho chúng. Bên nhận tại chặng kế tiếp `TC-03` xác nhận nhận đúng ba kiện theo bảng kê mới `BK-X024/v1`. Đây là dữ kiện tiếp nối giả định của sản phẩm mẫu, không phải suy luận từ việc có quyết định.

| Sản phẩm đầu ra | Nội dung phải thể hiện sau bước bàn giao |
|---|---|
| Biên bản nhận tại `KT-01` | Căn cứ `BK-024/v3`; dự kiến 5, thực nhận 4, không có vật thể chưa định danh; lưu 5 lượt quét và lý do quét lại `K-D` |
| Vấn đề `CL-024-01` | Thiếu `K-E` tại mốc nhận; còn mở, điều phối tiếp tục xác minh từ bằng chứng `TC-02`; không ghi `K-E` đang được giữ tại `KT-01` |
| Vấn đề `CL-024-02` | `K-C` khai 8 sổ, kiểm tra được phép thấy 6 sổ và 2 bìa; còn mở, chờ xử lý hồ sơ; `K-C` vẫn do `KT-01` giữ thực tế |
| Quyết định `QD-12` | Phạm vi đúng `K-A, K-B, K-D`, tham chiếu căn cứ đã xem xét; không tự có hiệu lực đối với `K-C` hoặc `K-E` |
| Bảng kê `BK-X024/v1` | Danh sách đúng 3 kiện `K-A, K-B, K-D`; bên giao `KT-01`, bên nhận `TC-03`; liên kết `QD-12` và xác nhận thực giao/nhận 3 kiện |
| Trạng thái sau bàn giao | Ba kiện đã bàn giao cho `TC-03`; `K-C` vẫn ở `KT-01`; `K-E` chưa xác nhận đến `KT-01`; lô còn vấn đề mở, chưa hoàn tất toàn bộ |

Bộ quy tắc nghiệm thu cho bộ kết quả trên:

| Mã | Given — Bối cảnh | When — Sự kiện | Then — Kết quả bắt buộc |
|---|---|---|---|
| AC-01 | Đợt nhận đã chốt với 4 vật thể xác nhận và 5 dòng quét nêu trên | Người nhận xác nhận số thực nhận | Ghi 4 kiện, mở thiếu `K-E`; không dùng lượt quét lại `K-D` để xác nhận đủ 5 |
| AC-02 | Hai vấn đề còn mở, `QD-12` chỉ cho đi `K-A, K-B, K-D` | Lập bảng kê đi tiếp | Chỉ chọn 3 kiện được phép sau khi kiểm tra đủ điều kiện; giữ hai vấn đề và hồ sơ gốc |
| AC-03 | Màn hình đang dùng phạm vi `QD-12` nhưng trước xác nhận có quyết định mới thu hẹp phạm vi | Người dùng xác nhận xuất theo dữ liệu cũ | Từ chối xác nhận cũ, nạp và kiểm tra quyết định hiện hành; không tạo bàn giao thành công |
| AC-04 | Bảng kê mới có xác nhận thực giao/nhận 3 kiện | Cập nhật kết quả bàn giao | Đổi bên giữ hàng của đúng 3 kiện; số thực nhận đợt trước vẫn là 4 và lô chưa đóng toàn bộ |

Ba lựa chọn thiết kế quan trọng:

1. **Tách biên bản nhận khỏi bảng kê xuất:** hai tài liệu mô tả hai lần bàn giao với tập kiện khác nhau. Giữ số 4 và số 3 đúng ngữ cảnh giúp kiểm tra tồn thực tế `K-C`, thay vì sửa một số cho khớp số kia.
2. **Tách vấn đề khỏi trạng thái toàn lô:** có thể hoàn tất bàn giao phần được phép mà không làm mất việc thiếu `K-E` hoặc lệch nội dung `K-C`. Người xử lý nhìn thấy công việc còn chờ và bên đang giữ hàng.
3. **Kiểm tra quyết định ngay lúc xác nhận:** tránh xuất nhầm do hai người mở màn hình ở hai phiên bản khác nhau. Một quyết định đã tải về hoặc một đề xuất sửa hồ sơ chưa đủ làm bằng chứng cho bước xuất.

Nhánh ngoại lệ AC-03 phải để lại yêu cầu bị từ chối và căn cứ phiên bản, không được ghi một lần bàn giao rồi xóa đi. Tương tự, nếu mất kết nối trước xác nhận thì lưu quan sát chưa đồng bộ, giữ nhánh xuất ở trạng thái chưa thực hiện theo quy trình giả định; khi kết nối lại phải kiểm tra lại quyền và phạm vi trước khi thao tác tiếp.

## 7. Phiên bản hồ sơ và ranh giới thẩm quyền

### 7.1. Lưu ba lớp thông tin

Đối với `K-C`, cần phân biệt:

1. **Hồ sơ gốc:** `BK-024/v3` và tham chiếu khai báo ban đầu ghi 8 quyển sổ.
2. **Kết quả kiểm tra:** 6 quyển sổ, 2 bìa giấy trong phạm vi kiểm tra được xác nhận.
3. **Đề xuất và quyết định:** đề xuất điều chỉnh mô tả/số lượng, kết quả xem xét của bên có thẩm quyền, phiên bản có hiệu lực và điều kiện áp dụng.

Không ghi đè lớp thứ nhất bằng lớp thứ hai. Nếu có `v4`, cần biết nó thay thế phần nào của `v3`, được lập từ phát hiện nào và đã được chấp thuận ở bước nào. Một phiên bản chỉ mới soạn không được trở thành căn cứ xuất hàng.

Phiên bản bảng kê nội bộ và phiên bản hồ sơ khai báo chính thức là hai đối tượng có thể khác nhau. Cập nhật một bảng kê nội bộ không tự sửa hồ sơ bên ngoài. BA phải làm rõ có bước phối hợp nào giữa hai hệ thống, trạng thái phản hồi nào là hợp lệ và ai có trách nhiệm đối chiếu kết quả.

### 7.2. Ma trận trách nhiệm theo quyền nghiệp vụ

| Vai trò giả định | Được thực hiện | Không tự thực hiện |
|---|---|---|
| Nhân viên nhận hàng | Ghi số thực nhận, quét mã, vị trí lưu và phát hiện chênh lệch | Sửa kết quả khai chính thức, xác nhận nhận đủ khi chưa đủ |
| Người xác nhận kiểm đếm/kiểm tra được phép | Xác nhận kết quả trong phạm vi được giao, đính kèm bằng chứng | Kết luận ngoài phạm vi đã kiểm tra |
| Điều phối xử lý chênh lệch | Phân việc, theo dõi bằng chứng, đề xuất luồng xử lý | Tự gỡ chặn thuộc thẩm quyền khác |
| Bộ phận phụ trách chứng từ/người được ủy quyền | Chuẩn bị và thực hiện bước hồ sơ theo quyền được giao | Sửa âm thầm lịch sử hoặc coi đề xuất đã được duyệt |
| Bên/cơ quan có thẩm quyền theo quy trình áp dụng | Ra quyết định trong phạm vi của mình | Không được hệ thống giả lập bằng một tài khoản vận hành thông thường |
| Người phụ trách bàn giao | Đối chiếu điều kiện xuất, xác nhận kiện và bảng kê thực giao | Dùng quyết định cho một kiện để cho cả lô đi |

Doanh nghiệp cần quy định đường xử lý khi người có quyền chưa sẵn sàng. Hết thời gian chờ chỉ tạo cảnh báo hoặc chuyển cấp, không tự chấp thuận. Thời hạn phản hồi trong hệ thống là cam kết vận hành nội bộ nếu được định nghĩa như vậy, không được trình bày như thời hạn pháp lý.

## 8. Nhật ký quét, cập nhật sai thứ tự và mất kết nối

### 8.1. Bản tin trùng khác với vật thể trùng mã

Có ba trường hợp cần tách:

- **Gửi lại cùng bản tin:** cùng nguồn, cùng định danh sự kiện. Hệ thống lưu nhận trùng nhưng chỉ áp dụng tác động nghiệp vụ một lần.
- **Quét lại cùng kiện:** sự kiện mới, có lý do vận hành hợp lệ. Lưu lượt quét để truy vết, không tăng số kiện duy nhất.
- **Hai kiện vật lý cùng mã:** là vấn đề định danh. Không tự gộp thành một kiện vì khóa mã giống nhau.

Không dùng riêng cặp “mã kiện + loại quét” để loại mọi sự kiện lặp mã. Cùng kiện có thể quay lại điểm kiểm tra hoặc được nhận trong một đợt khác. Ngược lại, một sự kiện gửi lại nhiều lần không được mở thêm nhiều hồ sơ cùng phát hiện.

### 8.2. Không lấy sự kiện đến cuối làm sự thật cuối cùng

Mỗi sự kiện cần có mã nguồn, mã sự kiện, đối tượng, địa điểm, đợt nghiệp vụ, thời điểm phát sinh và thời điểm nhận vào hệ thống. Với sự kiện `K-E` từ `TC-02`, hệ thống có thể bổ sung lịch sử vị trí nhưng không tăng số thực nhận tại `KT-01`.

Nếu một lượt quét cũ đến sau quyết định đã xử lý, cần xét nó có làm thay đổi căn cứ của quyết định không. Trường hợp mâu thuẫn phải tạo yêu cầu xem xét, không tự đảo hàng loạt trạng thái. Thời điểm trên thiết bị cũng có thể sai; nhật ký cần giữ thông tin hiệu chỉnh hoặc độ tin cậy theo quy trình, thay vì mặc định mọi dấu giờ đều tuyệt đối chính xác.

### 8.3. Ghi nhận ngoại tuyến không tự tạo quyền xuất hàng

Khi mất kết nối, thiết bị có thể lưu quan sát cục bộ với mã sự kiện duy nhất và dấu hiệu “chưa đồng bộ”. Người nhận vẫn phải tuân theo quy trình thực địa được phê duyệt. Trong tình huống học tập này, không có quy trình cho xuất ngoại tuyến nên không được xuất chỉ vì thiết bị đang giữ một quyết định đã tải từ trước.

Khi kết nối lại:

1. Đồng bộ nguyên vẹn các quan sát và phân biệt thời điểm phát sinh với thời điểm gửi lên.
2. Khử tác động của bản tin gửi lại, nhưng giữ thông tin quét lại có ý nghĩa.
3. Đối chiếu phiên bản hồ sơ và các quyết định hiện hành.
4. Đưa xung đột về người có thẩm quyền xử lý; không dùng dữ liệu đồng bộ muộn để ghi đè kết quả đã xác nhận.
5. Chỉ cho bước xuất khi trạng thái đã được kiểm tra lại và đủ điều kiện.

Nếu người dùng đã mở màn hình theo `v3` nhưng trước khi xác nhận bàn giao đã có quyết định mới thay đổi phạm vi, hệ thống phải phát hiện dữ liệu đã cũ và buộc nạp lại. Kiểm tra quyền từ lúc mở màn hình là chưa đủ; cần kiểm tra tại thời điểm xác nhận bàn giao để tránh hai người xử lý trên hai kết quả khác nhau.

## 9. Tác động xuống giao hàng, bằng chứng giao và COD

Cho tiếp tục qua điểm kiểm tra không đồng nghĩa giao thành công cho khách. Sau khi tách phần được phép, quan hệ đơn hàng, vận đơn và kiện phải được giữ xuyên suốt. Các trạng thái phía khách chỉ thay đổi khi có sự kiện giao phù hợp.

Giả sử `DH-702` gồm hai kiện `K-C`, `K-D` thuộc `VD-8802`. Theo thỏa thuận giả định đã được xác nhận:

- COD toàn đơn là 300.000 đồng.
- Phân bổ được phép: `K-C` là 180.000 đồng, `K-D` là 120.000 đồng.
- Được phép giao và thu theo phần; không có khoản phí bổ sung trong ví dụ.

Việc `K-C` bị giữ không làm nghĩa vụ 180.000 đồng tự mất đi. Việc `K-D` được cho đi cũng không cho phép thu toàn bộ 300.000 đồng nếu quy tắc thu theo phần chỉ cho thu 120.000 đồng. Nếu chưa có quy tắc phân bổ hoặc chưa có quyền giao một phần, cần chặn luồng tương ứng để làm rõ, không chia đều số tiền theo số kiện.

### 9.1. Ba bộ bằng chứng cần nối được với nhau

| Bằng chứng | Cần chứng minh | Không chứng minh thay |
|---|---|---|
| Nhật ký quét và bảng kê bàn giao | Kiện nào đã được nhận/chuyển giữa các bên tại từng mốc | Không thay bằng chứng khách đã nhận |
| Bằng chứng giao hàng, POD | Kết quả một lần giao, người nhận theo quy trình, kiện/số lượng đã giao, phần từ chối hoặc chưa giao | Không tự chứng minh tiền đã được nộp về |
| Bảng kê COD và đối soát tiền | Khoản phải thu, đã thu, đã bàn giao tiền và chênh lệch gắn với giao dịch | Không thay biên bản kiểm tra nội dung kiện |

Nếu `K-D` được giao thành công trong lần giao `LG-01`, POD chỉ xác nhận `K-D`. Vận đơn và đơn hàng hiển thị giao một phần, `K-C` vẫn chờ xử lý trước giao. Không tạo “lần giao thất bại của K-C” chỉ vì kiện này đang ở điểm kiểm tra và chưa hề được đưa đi giao.

### 9.2. Lệch tiền phải là một vấn đề riêng

Với `LG-01`, số phải thu được phép là 120.000 đồng. Nếu bằng chứng thu xác nhận đã thu 120.000 đồng nhưng bảng kê nộp tiền chỉ có 110.000 đồng thì:

- Chênh giữa phải thu và thực thu: `120.000 - 120.000 = 0 đồng`.
- Chênh giữa thực thu và đã nộp: `120.000 - 110.000 = 10.000 đồng` chưa đối soát xong.
- Phần 180.000 đồng của `K-C` vẫn thuộc phần chưa giao, không phải khoản thiếu của người giao `K-D`.

Không sửa POD hoặc đánh dấu giao thất bại để khớp số nộp. Mở vấn đề đối soát COD với tham chiếu `LG-01`, người thu, bảng kê và bằng chứng liên quan. Nếu thực tế chỉ thu 110.000 đồng thì đó là tình huống khác: chênh phải thu với thực thu là 10.000 đồng. Hệ thống phải phân biệt hai điểm lệch thay vì dồn chung thành “thiếu COD”.

Nhật ký quét trùng hoặc POD gửi lại không được nhân đôi số đã giao, khoản phải thu hay khoản đã thu. Điều chỉnh tiền cần giao dịch có tham chiếu và quyền phê duyệt phù hợp, không xóa giao dịch gốc.

## 10. Tiêu chí nghiệm thu theo rủi ro vận hành

Các tiêu chí dưới đây mô tả hành vi nghiệp vụ có thể kiểm tra. Chúng dùng quy tắc giả định của bài, không khẳng định một hệ thống cụ thể đã triển khai.

| Tình huống | Kết quả cần nghiệm thu |
|---|---|
| Năm dòng quét, bốn mã duy nhất và bốn kiện vật lý | Hiển thị năm lượt quét, bốn kiện thực nhận, thiếu đúng `K-E`; không tự nhận đủ năm |
| Số lượng tổng bằng nhau nhưng có mã ngoài bảng kê | Đồng thời nêu kiện thiếu và kiện thừa; không kết luận khớp chỉ theo tổng |
| Hai vật thể cùng mang một mã | Có hồ sơ xác minh định danh; không tự gộp hai vật thể hoặc gán một vật thể sang mã thiếu |
| `K-C` có 6 sổ và 2 bìa thay vì 8 sổ | Giữ nội dung khai gốc, lưu kết quả theo từng loại và đơn vị; mở vấn đề nội dung |
| Chỉ kiểm tra nội dung `K-C` | Không gắn kết luận “đã kiểm tra khớp nội dung” cho `K-A`, `K-B`, `K-D` |
| Bản tin cũ của `K-E` từ `TC-02` đến sau | Bổ sung lịch sử đúng địa điểm; số thực nhận tại `KT-01` vẫn là bốn |
| Bản tin phát hiện được gửi lại cùng mã sự kiện | Không tạo thêm vấn đề hay áp dụng tác động lần hai; vẫn có dấu vết tiếp nhận trùng |
| Nhân viên nhận hàng gửi đề xuất sửa | Hồ sơ ở trạng thái chờ xem xét, không tự gỡ chặn hoặc ghi đã được chấp thuận |
| Có `QD-12` cho đúng ba kiện | Chỉ ba kiện trong phạm vi được xem xét xuất; `K-C` và `K-E` không bị chuyển theo |
| Người dùng xác nhận theo phiên bản cũ | Dừng xác nhận, yêu cầu nạp và kiểm tra lại; không ghi xuất dựa trên dữ liệu đã mất hiệu lực |
| Mất kết nối sau khi ghi kiểm đếm | Quan sát được lưu là chưa đồng bộ; không xuất ngoại tuyến trong tình huống này; đồng bộ lại không mất hoặc nhân đôi tác động |
| Đã xử lý xong chênh nội dung nhưng còn lý do chặn khác | Không cho xuất đến khi mọi điều kiện bắt buộc của kiện được đáp ứng |
| `K-D` giao thành công, `K-C` vẫn bị giữ | POD gắn đúng `LG-01` và `K-D`; đơn/vận đơn giao một phần, không tạo lần giao giả cho `K-C` |
| Thu 120.000 đồng, nộp 110.000 đồng | Mở lệch nộp COD 10.000 đồng; không gộp 180.000 đồng chưa đến hạn thu của `K-C` vào lệch này |
| POD hoặc bảng kê tiền được gửi lại | Không nhân đôi số giao hoặc số tiền; liên kết bản gốc và dấu vết nhận lại |
| Chỉ một trong hai vấn đề `CL-024-01`, `CL-024-02` được xử lý | Chỉ đóng vấn đề đủ điều kiện; lô không tự chuyển thành đã hoàn tất toàn bộ |

Để nghiệm thu được, dữ liệu kiểm thử cần có cả phiên bản hồ sơ, danh sách định danh, địa điểm và nguồn sự kiện. Một ca chỉ nói “quét năm lần” mà không nói có bao nhiêu vật thể hoặc mã duy nhất chưa đủ kết luận đúng sai.

## 11. Theo dõi công việc tồn và chất lượng xử lý

Bảng điều hành nên cho biết việc nào đang bị chặn và người nào cần hành động, không chỉ đếm tổng số lỗi:

- Số hồ sơ thiếu kiện, thừa kiện, sai định danh và lệch nội dung đang mở, có thể lọc theo điểm và đợt nhận.
- Tuổi hồ sơ từ lúc phát hiện, thời gian chờ bằng chứng và thời gian chờ quyết định, theo cam kết nội bộ.
- Số kiện thực sự đang giữ tại điểm so với số kiện chỉ mới được kỳ vọng đến.
- Số kiện đã có quyết định được đi nhưng chưa bàn giao, kèm nguyên nhân.
- Số lần phải mở lại do bằng chứng muộn, sai phiên bản hoặc phạm vi quyết định không rõ.
- Số giao một phần phát sinh từ lô chênh lệch và các khoản COD chưa đối soát liên quan.

Cần nêu mẫu số khi dùng tỷ lệ. “Tỷ lệ lô có chênh lệch” lấy lô làm đơn vị; “tỷ lệ kiện có vấn đề” lấy kiện làm đơn vị; hai tỷ lệ không so sánh trực tiếp. Một kiện có hai vấn đề không được đếm thành hai kiện lỗi.

Không khuyến khích đóng hồ sơ sớm chỉ để giảm tuổi tồn. Một chỉ báo hữu ích phải đi kèm điều kiện đóng có bằng chứng, tỷ lệ mở lại và số việc còn chờ ở bên khác. Cảnh báo quá hạn phải chuyển đến người có quyền giải quyết bước chờ, không tự động gỡ chặn.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Lấy 5 dòng quét làm bằng chứng đã nhận 5 kiện | Nhầm sự kiện với vật thể; xác nhận nhận đủ dù chỉ có 4 kiện thực tế, làm mất cảnh báo thiếu | Đối chiếu vật thể, mã duy nhất và đợt nhận. Sai: đếm mọi dòng; đúng: giữ 5 lượt quét nhưng ghi nhận 4 kiện khi một lượt là quét lại |
| Tổng kiện bằng nhau thì kết luận bảng kê khớp | Bỏ qua định danh; một kiện ngoài bảng kê có thể che một kiện chưa đến | Tính cả hai hiệu tập hợp. Với `{P-1, P-2, P-X}` so với `{P-1, P-2, P-3}`, ghi thiếu `P-3`, thừa `P-X`, không ghi khớp |
| Sửa mô tả gốc thành “đồ giấy” để khớp 6 sổ và 2 bìa | Trộn quan sát với khai báo, mất căn cứ và che nội dung chênh lệch | Giữ nguyên dòng khai 8 sổ, ghi quan sát theo từng loại và đơn vị; mọi đề xuất điều chỉnh phải có phiên bản, lý do và luồng xem xét đúng quyền |
| Gửi đề xuất sửa xong là gỡ chặn cả vận đơn | Nhầm đề xuất với chấp thuận và nhầm phạm vi kiện với vận đơn; có thể bàn giao cả kiện vẫn bị giữ | Chỉ xét quyết định hợp lệ gắn đúng kiện, phiên bản và các lý do chặn còn hiệu lực. `QD-12` không cho phép xuất `K-C` |
| Sự kiện `K-E` ở `TC-02` đến muộn làm `KT-01` tự nhận đủ | Dùng thứ tự nhận bản tin thay cho địa điểm và thời điểm nghiệp vụ; báo tồn sai, chuyển trách nhiệm giữ sai bên | Lưu cả hai thời điểm và mốc của sự kiện; bổ sung lịch sử `TC-02`, chỉ tăng thực nhận `KT-01` khi có xác nhận tiếp nhận tại đó |
| Dùng quyết định đã tải về để xuất trong lúc ngoại tuyến | Không kiểm tra được thay đổi quyền/phạm vi; sau đồng bộ có thể phát hiện kiện đã bị chặn | Theo giả định bài này, không xuất ngoại tuyến; đánh dấu quan sát chưa đồng bộ, kiểm tra lại quyết định và phiên bản tại lúc xác nhận sau kết nối |
| Đánh dấu giao thất bại hoặc giảm COD phải thu để khớp số nộp | Trộn kết quả giao, tiền đã thu và tiền đã nộp; sai POD, sai công nợ và quy trách nhiệm nhầm | Giữ POD của phần thực giao; tách phải thu–thực thu và thực thu–đã nộp. Thu 120.000, nộp 110.000 là lệch nộp 10.000, không phải chưa giao |

## Bài thực hành

Bốn bài sau độc lập với nhau và với `LO-024`; không cộng dồn số kiện hoặc COD giữa các bài. Các quyền và quy tắc nêu trong đề chỉ áp dụng cho tình huống giả định tương ứng.

### Bài 1 — Chốt số thực nhận đúng mốc

Tại `KT-A`, bảng kê đã chốt `BK-A/v2` dự kiến `A-1, A-2, A-3, A-4`. Kết thúc dỡ hàng, nhân sự được giao xác nhận đúng ba vật thể mang mã `A-1, A-2, A-4`, không có vật thể chưa định danh. Nhật ký tại đúng mốc nhận có bốn lượt `A-1, A-2, A-2, A-4`; hai lượt `A-2` là quét lại cùng vật thể. Chưa có quyết định xử lý phần thiếu.

**Đầu ra:** Lập một dòng kết quả nhận gồm phiên bản căn cứ, số lượt quét, số kiện thực nhận, tập thiếu, tập thừa và chênh tổng. Viết một thông báo cho vận hành phân biệt “chưa quan sát tại mốc” với “mất hàng”.

### Bài 2 — Đồng bộ muộn và quyết định đã thay đổi

Đợt nhận `KT-C` theo `BK-C/v1` dự kiến hai kiện `Q-1, Q-2`. Kiểm đếm xác nhận đủ hai vật thể đúng mã. Khi mất kết nối, thiết bị lưu `EV-C1` cho `Q-1` và `EV-C2` cho `Q-2`. Lúc kết nối lại, gửi `EV-C1` một lần và `EV-C2` hai lần cùng nguồn, cùng định danh; không có lượt quét vật lý mới. Quyết định được lưu trên thiết bị `QD-C/v1` từng cho đi cả hai kiện. Trên hệ thống đã có `QD-C/v2` thay thế, có hiệu lực trước lúc người dùng định xác nhận xuất, chỉ cho đi `Q-1` và chặn `Q-2`. Giả định các điều kiện khác của `Q-1` đã đạt; không có quy trình xuất ngoại tuyến được phê duyệt.

**Đầu ra:** Nêu số lần truyền, số sự kiện nghiệp vụ duy nhất, số kiện thực nhận; lập kết quả cho yêu cầu xuất ngoại tuyến và yêu cầu xuất cả hai kiện sau đồng bộ. Chỉ ra phần có thể được lập bảng kê mới sau khi nạp lại quyết định, và dấu vết nào phải được giữ.

### Bài 3 — Giao theo phần và lệch nộp COD

Đơn `DH-R`, vận đơn `VD-R` có `R-1, R-2`, COD 240.000 đồng. Thỏa thuận đã xác nhận cho phép giao và thu theo phần: `R-1` là 90.000 đồng, `R-2` là 150.000 đồng, không có phí bổ sung. Sau kiểm tra, quyết định hợp lệ chỉ cho `R-1` đi; `R-2` vẫn do điểm kiểm tra giữ và chưa đi giao. Sau bàn giao được phép, lần giao `LG-R1` giao thành công đúng `R-1`; POD được gửi lại cùng định danh một lần. Bằng chứng thu tiền xác nhận 90.000 đồng, bảng kê nộp xác nhận 85.000 đồng.

**Đầu ra:** Lập bảng trạng thái cho từng kiện, vận đơn và đơn hàng; xác định khoản phải thu của lần giao, chênh phải thu–thực thu, chênh thực thu–đã nộp và phần COD chưa đến lượt thu. Viết hai tiêu chí Given–When–Then cho POD gửi lại và việc đóng đối soát.

### Bài 4 — Tổng hợp hồ sơ chênh lệch và điều kiện tách phần

Một đợt nhận độc lập tại điểm `KT-B` dùng bảng kê `BK-B/v1`, dự kiến đúng ba kiện `P-1`, `P-2`, `P-3`. Đây không phải đợt nhận của `LO-024` và không cộng dồn số liệu với ví dụ trước.

Sau khi chốt nhận, nhân sự xác nhận có đúng ba vật thể, mang mã `P-1`, `P-2`, `P-X`; không có vật thể chưa định danh. Nhật ký tại `KT-B` có bốn sự kiện: `P-1`, `P-2`, `P-2`, `P-X`; hai lượt `P-2` là quét lại cùng một kiện. Một sự kiện `P-3` đến muộn nhưng ghi nhận ở điểm trước đó, chưa có bằng chứng nhận tại `KT-B`.

Trong phạm vi được phép, `P-2` được mở kiểm tra: hồ sơ ghi 10 phong bì giấy, thực tế có 8 phong bì giấy và 2 tấm ngăn bìa. Chưa có quyết định cho đi hoặc điều chỉnh hồ sơ. Quy trình giả định áp dụng ở đây yêu cầu chờ quyết định xác định phạm vi trước khi bàn giao tiếp.

Hãy trả lời:

1. Số lượt quét, số vật thể thực nhận, kiện thiếu và kiện thừa là gì? Vì sao không thể ghi “đủ ba kiện theo bảng kê”?
2. Cần mở những vấn đề nào và gắn chúng với đối tượng nào?
3. Một nhân viên sửa bảng kê thành `P-1`, `P-2`, `P-X` và sửa dòng `P-2` thành “10 món đồ giấy” để hết cảnh báo. Quy tắc nào phải ngăn hành động này?
4. Nếu có người tìm thấy `P-3` ở điểm trước, có thể xác nhận đã nhận `P-3` tại `KT-B` không?
5. Trước khi bàn giao `P-1` riêng, cần những điều kiện nghiệp vụ nào?

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

### Bài 1

| Căn cứ | Lượt quét | Thực nhận | Thiếu tại mốc | Thừa | Chênh tổng |
|---|---:|---:|---|---|---:|
| `BK-A/v2` tại `KT-A` | 4 | 3 | `A-3` | Không có | `3 - 4 = -1 kiện` |

Thông báo phù hợp: “Đợt nhận `KT-A` đã chốt, chưa quan sát `A-3` so với `BK-A/v2`; tiếp tục xác minh vị trí và bàn giao liên quan, chưa kết luận mất hàng.” Lượt quét lại `A-2` không thêm vật thể nên không thể dùng để xóa thiếu `A-3`.

### Bài 2

Có 3 lần truyền, 2 sự kiện nghiệp vụ duy nhất và 2 kiện thực nhận. Lần gửi lại `EV-C2` có dấu vết nhận lại nhưng chỉ tác động một lần, vì không có quan sát mới.

| Yêu cầu | Kết quả và lý do |
|---|---|
| Xuất lúc mất kết nối dựa vào `QD-C/v1` | Không cho xác nhận xuất, vì tình huống không cho phép xuất ngoại tuyến và chưa kiểm chứng quyết định còn hiệu lực |
| Xuất cả `Q-1, Q-2` sau đồng bộ theo màn hình cũ | Từ chối xác nhận cũ, nạp `QD-C/v2`; việc đã nhận đủ hai kiện không chứng minh cả hai được đi |
| Lập lại yêu cầu sau nạp quyết định hiện hành | Chỉ chọn `Q-1` do đã được cho đi và các điều kiện khác đã đạt; `Q-2` vẫn bị chặn; chưa ghi đã bàn giao cho đến khi thực giao/nhận được xác nhận |

Giữ quan sát ngoại tuyến, nguồn/mã sự kiện, thời điểm phát sinh và nhận, dấu vết gửi lại, cả phiên bản quyết định và yêu cầu bị từ chối. Không sửa thực nhận từ 2 xuống 1 để khớp phạm vi được đi, vì nhận và xuất là hai mốc khác nhau.

### Bài 3

| Đối tượng/khoản tiền | Kết quả |
|---|---|
| `R-1` | Đã giao thành công theo `LG-R1`, chỉ ghi một kết quả POD |
| `R-2` | Đang giữ trước giao, chưa có lần giao đến khách |
| `VD-R` và `DH-R` | Giao một phần, không phải giao đủ hoặc thất bại toàn bộ |
| Phải thu của `LG-R1` | 90.000 đồng theo phân bổ được phép |
| Phải thu trừ thực thu | `90.000 - 90.000 = 0 đồng` |
| Thực thu trừ đã nộp | `90.000 - 85.000 = 5.000 đồng` chưa đối soát xong |
| COD của phần chưa giao `R-2` | 150.000 đồng, không gộp vào lệch nộp của `LG-R1` |

- **Given** POD của `LG-R1` đã được áp dụng, **When** nhận lại đúng định danh POD đó, **Then** giữ dấu vết nhận lại nhưng không tăng số kiện giao hoặc khoản phải thu/đã thu. Cùng bằng chứng không tạo thêm lần giao.
- **Given** đã thu 90.000 nhưng chỉ xác nhận nộp 85.000, **When** yêu cầu đóng đối soát, **Then** không đóng như đã khớp; giữ lệch 5.000 và chuyển xử lý theo quyền, chỉ đóng khi có bằng chứng hoặc điều chỉnh được phê duyệt đáp ứng quy tắc. POD thành công không chứng minh tiền đã được nộp đủ.

### Bài 4

1. Có bốn lượt quét và ba vật thể thực nhận. Tập thực nhận là `{P-1, P-2, P-X}`; thiếu `P-3`, thừa `P-X` so với bảng kê. Chênh tổng bằng không không có nghĩa đúng danh sách. Sự kiện của `P-3` ở điểm trước không bổ sung hiện diện tại `KT-B`.
2. Mở vấn đề thiếu `P-3`, vấn đề kiện ngoài bảng kê `P-X` và vấn đề nội dung `P-2`. Có thể gom trong cùng hồ sơ tổng nhưng mỗi vấn đề cần phạm vi, bằng chứng và điều kiện kết thúc riêng. Không kết luận mất `P-3` hay kết luận chủ sở hữu `P-X` khi chưa xác minh.
3. Phải giữ bảng kê và dòng khai gốc, lưu kết quả quan sát trung thực, áp dụng phân quyền và quản lý phiên bản. Không cho chỉnh sửa nhằm che chênh lệch. Nếu cần điều chỉnh có căn cứ, phải qua luồng đề xuất, xem xét và ghi hiệu lực đúng thẩm quyền; nội dung mới không được mơ hồ hóa sự khác biệt đã phát hiện.
4. Không. Bằng chứng tìm thấy ở điểm trước chỉ cập nhật vị trí tại điểm đó. Nhận tại `KT-B` cần sự kiện tiếp nhận thực tế và xác nhận theo quy trình tại `KT-B`.
5. Cần quyết định hợp lệ cho phép tách phần có `P-1` trong phạm vi, xác nhận kiện đang có mặt, hồ sơ phù hợp, không còn lý do chặn áp dụng và bảng kê bàn giao đúng đối tượng. Chưa có quyết định thì chưa được tự cho đi chỉ vì `P-1` chưa phát hiện vấn đề.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một kiện chưa có mặt không thể được báo cáo là đang được giữ vật lý tại điểm kiểm tra, dù hệ thống đang chặn nó?
2. Hai vật thể mang cùng mã khác gì một kiện được quét lại và khác gì một bản tin gửi lại?
3. Nếu kết quả kiểm tra một kiện đã khớp với hồ sơ điều chỉnh được chấp thuận, có thể kết luận nội dung các kiện còn lại cũng đã được kiểm tra không? Vì sao?
4. Vì sao phải giữ cả thời điểm phát sinh và thời điểm hệ thống nhận một sự kiện, thay vì chỉ lưu một dấu giờ?
5. Quyết định cho đi, xác nhận bàn giao và POD trả lời ba câu hỏi nghiệp vụ khác nhau như thế nào?
6. Một kiện hết lý do chặn về nội dung nhưng còn vấn đề định danh đang mở thì điều gì phải xảy ra khi người dùng yêu cầu xuất?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Chặn là điều kiện nghiệp vụ, còn giữ vật lý cần bằng chứng hiện diện và bên bảo quản. Gộp hai nghĩa sẽ làm sai tồn kho và trách nhiệm bàn giao đối với một kiện có thể còn ở điểm trước.
2. Hai vật thể cùng mã là xung đột định danh cần xác minh riêng; quét lại cùng kiện là một quan sát mới không tăng số kiện; bản tin gửi lại là truyền lại cùng quan sát, chỉ được áp dụng tác động một lần. Khử trùng bản tin không giải quyết được nhãn trùng thực địa.
3. Không. Chấp thuận và kết quả kiểm tra chỉ có phạm vi được ghi nhận; các kiện chưa được kiểm tra vẫn phải giữ trạng thái tương ứng, tránh biến kết quả cục bộ thành xác nhận toàn lô.
4. Hai dấu giờ giúp phân biệt trình tự thực địa với độ trễ đồng bộ, phát hiện bản tin cũ và đánh giá căn cứ của quyết định. Vẫn phải xét địa điểm, đợt nhận và độ tin cậy đồng hồ, vì dấu giờ đơn lẻ không chứng minh hiện diện.
5. Quyết định trả lời phần nào được phép đi theo điều kiện nào; xác nhận bàn giao trả lời kiện nào thực sự đã chuyển cho bên nào; POD trả lời kết quả một lần giao đến khách. Không bằng chứng nào tự thay thế hai bằng chứng còn lại hoặc chứng minh đã nộp đủ COD.
6. Vẫn chặn xuất và chỉ rõ vấn đề định danh cần xử lý, vì điều kiện cho đi phải thỏa mọi lý do chặn còn hiệu lực. Gỡ một lý do không đồng nghĩa gỡ toàn bộ ràng buộc của kiện.

</details>

## Checklist nghiệm thu

- [ ] Chốt rõ địa điểm, đợt nhận, đơn vị đếm và phiên bản bảng kê trước khi tính chênh lệch.
- [ ] Hiển thị riêng số lượt quét, mã duy nhất, số vật thể xác nhận và vật thể chưa định danh nếu có.
- [ ] Tính được cả kiện thiếu và kiện ngoài bảng kê khi tổng số lượng hai phía bằng nhau.
- [ ] Giữ nguyên khai báo gốc; lưu quan sát theo loại hàng, đơn vị và phạm vi kiểm tra cùng bằng chứng xác nhận.
- [ ] Mỗi vấn đề có đối tượng, bên đang giữ hàng, người xử lý bước tiếp theo và điều kiện kết thúc riêng; không báo giữ vật lý kiện chưa đến.
- [ ] Phân quyền tách ghi nhận, đề xuất, chấp thuận và thực hiện bàn giao; kiểm tra phạm vi quyết định tại lúc xác nhận.
- [ ] Bảng kê xuất chỉ gồm kiện được phép và đã đạt mọi điều kiện; số xuất không ghi đè số nhận trước đó.
- [ ] Kiểm thử riêng bản tin gửi lại, quét lại cùng kiện và hai vật thể trùng mã; không nhân đôi tác động hoặc che xung đột định danh.
- [ ] Kiểm thử sự kiện đến muộn, khác điểm, phiên bản cũ và mất kết nối; không tự cho xuất khi chưa kiểm chứng lại điều kiện hiện hành.
- [ ] POD gắn đúng lần giao và kiện thực giao; đơn/vận đơn phản ánh giao một phần mà không tạo lần giao giả cho phần đang giữ.
- [ ] Đối soát tách phải thu, thực thu và đã nộp theo phân bổ COD được phép; bản tin gửi lại không làm tăng hàng hoặc tiền.
- [ ] Chỉ đóng vấn đề đã đủ bằng chứng; phần còn chờ vẫn có đầu mối theo dõi và không bị đóng theo phần đã bàn giao.

## Kết luận

Xử lý chênh lệch tại điểm kiểm tra là kiểm soát sự khác nhau giữa kỳ vọng, quan sát và quyết định có thẩm quyền. Một luồng nghiệp vụ tốt giữ được cả dữ liệu khai lẫn thực tế, xác định đúng kiện và dòng khai bị ảnh hưởng, không đánh đồng quét mã với hiện diện hoặc giao thành công, và không cho thao tác sửa dữ liệu âm thầm thay thế quyết định xử lý.

Khi phần được phép tiếp tục đi, trách nhiệm vẫn phải nối được từ kiểm đếm đến bảng kê bàn giao, POD và COD. Kết quả cần đạt không chỉ là hết cảnh báo, mà là biết rõ hàng nào ở đâu, nội dung nào đã được xác nhận, việc gì còn chờ, ai có quyền quyết định và bằng chứng nào cho phép chuyển sang bước tiếp theo.

## Tài liệu tham khảo

- [World Customs Organization — Revised Kyoto Convention](https://www.wcoomd.org/): Tra cứu Phụ lục tổng quát, Chương 3 về khai báo, sửa đổi khai báo và kiểm tra hàng để phân biệt bước xử lý hồ sơ với quyết định của bên có thẩm quyền; không dùng quy tắc giả định của bài thay quy trình áp dụng thực tế.
- [World Customs Organization — WCO Data Model](https://www.wcoomd.org/): Tra cứu cấu trúc dữ liệu phục vụ trao đổi thông tin xuyên biên giới, định danh chứng từ và quan hệ dữ liệu khi thiết kế hồ sơ chênh lệch có truy vết.
- [GS1 — EPCIS Standard](https://www.gs1.org/standards/epcis): Tra cứu mô hình sự kiện về đối tượng, thời gian, địa điểm và bối cảnh nghiệp vụ để thiết kế nhật ký nhận/bàn giao, phân biệt dữ liệu sự kiện với trạng thái suy ra.
- [UNECE — UN/EDIFACT, thông điệp IFTSTA](https://unece.org/): Tra cứu thông điệp báo cáo trạng thái vận chuyển để phân tích thông tin sự kiện và tham chiếu lô/chứng từ khi các bên trao đổi kết quả xử lý; không mặc định một thông điệp trạng thái là quyết định cho hàng đi.
