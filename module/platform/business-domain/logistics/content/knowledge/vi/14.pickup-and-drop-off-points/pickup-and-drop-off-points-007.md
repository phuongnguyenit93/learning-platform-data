# Xử lý mã nhận hết hạn, tủ lỗi và ngăn không mở được

> **Trọng tâm bài học:** Phân tích cách khôi phục việc nhận kiện khi mã hết hạn, tủ lỗi hoặc ngăn không mở được bằng xác minh, đối soát và phương án được phê duyệt. **Nguyên tắc cốt lõi:** Chỉ cấp lại quyền nhận khi đã làm rõ người nhận, vị trí và trách nhiệm giữ kiện, kết quả phiên trước và COD; không coi xác thực mã, cửa mở hay thanh toán là bằng chứng đã bàn giao hàng.

## Mục tiêu học tập

- Phân biệt hết hạn mã, hết hạn lưu và bàn giao thu hồi để chọn đúng nhánh xử lý cho từng kiện.
- Lập bảng điều kiện cấp lại quyền nhận, bao gồm xác minh người nhận, phiên nhận trước, khả năng phục vụ và nghĩa vụ COD.
- Đối soát nhật ký quét, POD và giao dịch khi dữ liệu trùng, đến sai thứ tự hoặc gián đoạn kết nối mà không tạo bàn giao hay khoản thu trùng.
- Thiết kế phương án chuyển điểm có chủ sở hữu, phê duyệt và bằng chứng bàn giao qua từng bên giữ kiện.
- Viết tiêu chí nghiệm thu cho giao một phần và lệch COD, tách kết quả từng kiện khỏi trạng thái tổng hợp của đơn/vận đơn.

## Bối cảnh nghiệp vụ

Tại điểm nhận có tủ tự phục vụ, khách hàng có thể đã đến đúng nơi nhưng không lấy được kiện vì mã nhận hết hạn, tủ không phục vụ hoặc ngăn không mở được. Đây không chỉ là lỗi trải nghiệm. Nếu xử lý sai, doanh nghiệp có thể giao nhầm người, thất lạc kiện, thu COD hai lần, hứa gia hạn khi hàng đang hoàn hoặc ghi nhận giao thành công dù khách chưa nhận hàng.

Phân tích nghiệp vụ cần trả lời đồng thời bốn câu hỏi:

- **Kiện đang ở đâu và ai chịu trách nhiệm giữ kiện?**
- **Người yêu cầu có quyền nhận kiện này không?**
- **Mã nhận và thiết bị đang cho phép hành động nào?**
- **Bằng chứng giao hàng (POD), thu tiền hoặc bàn giao chuyển phương án nào đủ để xác nhận kết quả?**

Mục tiêu là khôi phục khả năng nhận hàng bằng quy trình được ủy quyền, có xác minh danh tính và truy vết đầy đủ. Bài học không hướng dẫn vượt kiểm soát truy cập, can thiệp khóa hoặc tự mở ngăn. Việc tiếp cận thiết bị và thu hồi hàng chỉ do đơn vị được phân quyền thực hiện theo quy trình vận hành đã phê duyệt.

Các mốc thời gian, số tiền và mã tham chiếu dưới đây là dữ liệu giả định để phân tích, không phải quy định chung của một hãng vận chuyển.

## 1. Phân biệt đối tượng trước khi định nghĩa ngoại lệ

| Đối tượng | Ý nghĩa trong luồng nhận tại tủ | Điều không được suy diễn |
|---|---|---|
| Đơn hàng | Cam kết thương mại giữa người mua và bên bán, có thể gồm nhiều mặt hàng, nhiều kiện | Một kiện chưa lấy không có nghĩa toàn bộ đơn chưa giao |
| Kiện hàng | Đơn vị vật lý được lưu giữ, quét và bàn giao tại điểm nhận | Có mã nhận không chứng minh kiện đã thực sự nằm trong ngăn |
| Vận đơn | Hồ sơ vận chuyển và mã tham chiếu dùng theo dõi trách nhiệm, tuyến, dịch vụ | Một lần quét vận đơn không tự chứng minh đủ mọi kiện thuộc vận đơn đã đến |
| Lần giao hoặc lần nhận tại điểm | Một lần thực hiện nghiệp vụ giao nhận cụ thể, có thời điểm, kết quả và lý do | Khách thử nhập mã ba lần không nhất thiết là ba lần giao hàng thất bại |
| Mã nhận | Thông tin cấp quyền nhận theo phạm vi và thời hạn đã xác định | Mã hợp lệ không thay thế bằng chứng giao hàng |
| Ngăn tủ | Vị trí lưu giữ có định danh tại một tủ cụ thể | Trạng thái cửa không đồng nhất với trạng thái hàng bên trong |
| Hồ sơ sự cố | Đơn vị theo dõi điều tra, quyết định khôi phục và trách nhiệm xử lý | Đóng yêu cầu hỗ trợ không đồng nghĩa đã giao xong kiện |

Phạm vi của một mã nhận phải được đặc tả rõ. Ví dụ trong bài này, mỗi mã nhận chỉ áp dụng cho **một kiện, một người nhận được xác minh, một tủ/ngăn và một mục đích nhận hàng**. Nếu doanh nghiệp dùng một mã cho nhiều kiện, BA phải bổ sung danh sách kiện được phép nhận và kết quả cho từng kiện; không dùng một cờ “đã lấy” cho cả nhóm.

Một vận đơn có nhiều kiện cần định danh kiện riêng hoặc cách ánh xạ không mơ hồ. Nếu nhật ký chỉ ghi mã vận đơn nhưng không xác định được kiện nào đang ở ngăn nào, quy trình cấp lại mã phải dừng ở bước đối soát thay vì đoán theo đơn hàng.

## 2. Ba loại ngoại lệ có vẻ giống nhau nhưng khác quyết định

### 2.1. Mã nhận hết hạn

Hết hạn mã là hết hiệu lực của thông tin cấp quyền truy cập, không mặc nhiên là hết quyền sở hữu hàng, hủy đơn, giao thất bại hay bắt đầu hoàn hàng.

Cần tách ít nhất ba mốc:

- **Hạn hiệu lực mã:** sau mốc này, mã cũ không được tạo một yêu cầu nhận mới.
- **Hạn lưu tại điểm:** sau mốc này, kiện đủ điều kiện đi vào quy trình xem xét thu hồi hoặc chuyển tuyến theo chính sách.
- **Mốc chốt thu hồi:** sau khi có quyết định và bàn giao hợp lệ cho luồng thu hồi, điểm nhận không được tiếp tục hứa khách lấy kiện ở ngăn cũ.

Gia hạn lưu kiện không nhất thiết gia hạn mã cũ. Cấp mã mới không tự kéo dài thời gian lưu. Hai thay đổi này phải được kiểm tra và ghi nhận riêng.

### 2.2. Tủ lỗi hoặc không phục vụ

Tủ có thể không tiếp nhận yêu cầu mới, mất liên lạc với hệ thống hoặc đang được đơn vị vận hành xác nhận có sự cố. Chỉ từ việc hệ thống không liên lạc được, không được kết luận tủ hỏng, kiện mất hoặc khách chưa nhận hàng.

BA cần phân biệt **không có dữ liệu mới** với **có dữ liệu xác nhận lỗi**. Trạng thái thông tin cũ phải được hiển thị kèm thời điểm cập nhật gần nhất. Không nên để nhân viên thấy “kiện còn trong tủ” như một sự thật hiện tại nếu đó chỉ là ảnh chụp dữ liệu trước khi mất kết nối.

### 2.3. Ngăn không mở được

Khách báo không mở được ngăn có thể xảy ra trước hoặc sau bước xác thực mã, trong khi thiết bị có thể chưa gửi đủ kết quả. Báo cáo của khách là đầu vào quan trọng để mở hồ sơ hỗ trợ, nhưng không đủ để tự kết luận vị trí kiện hoặc cấp quyền nhận lần hai.

Cần tách các sự kiện: yêu cầu nhận được chấp nhận; thiết bị báo kết quả; có bằng chứng cửa thay đổi trạng thái; có bằng chứng bàn giao kiện. Không suy diễn chuỗi sự kiện còn thiếu. Hệ thống hỗ trợ không được dùng việc cấp lại mã như một cách “thử xem có mở được không” khi kết quả phiên nhận trước chưa rõ.

## 3. Mô hình trạng thái nhiều chiều

Một trường trạng thái duy nhất thường gây lỗi vì trộn lẫn hành trình kiện, hiệu lực mã, tình trạng tủ và kết quả thanh toán.

| Chiều trạng thái | Giá trị nghiệp vụ minh họa | Vai trò trong quyết định |
|---|---|---|
| Kiện và quyền quản lý | Đang đến điểm; đã xác nhận lưu tại điểm; đang đối soát vị trí; đã bàn giao khách; đã bàn giao thu hồi | Xác định kiện có còn thuộc trách nhiệm điểm nhận và có thể giao tại đó không |
| Khả năng phục vụ | Phục vụ được; hạn chế phục vụ; không phục vụ; chưa biết tình trạng hiện tại | Quyết định có thể tiếp tục phương án nhận tại tủ hay phải chuyển hướng |
| Hiệu lực mã | Chưa phát hành; còn hiệu lực; hết hạn; đã thu hồi; đã sử dụng | Xác định quyền của mã, không xác định việc giao hàng |
| Phiên nhận | Chưa bắt đầu; đang xử lý; kết quả chưa xác định; hoàn tất; kết thúc không bàn giao | Ngăn hai luồng cùng xử lý một quyền nhận |
| COD | Không áp dụng; chờ thanh toán; thanh toán đang xác nhận; đã xác nhận; đang đối soát; đã hoàn/điều chỉnh | Kiểm soát đủ điều kiện tài chính và tránh thu trùng |
| Hồ sơ sự cố | Mới ghi nhận; đang xác minh; chờ đơn vị vận hành; có phương án được duyệt; chờ bằng chứng; đã đóng | Thể hiện ai đang xử lý, bước tiếp theo và căn cứ đóng hồ sơ |

### Các bất biến cần giữ

1. Một kiện không thể đồng thời được xác nhận “đã giao khách” và “đã bàn giao thu hồi” cho cùng một đoạn trách nhiệm.
2. Mã hết hạn không làm thay đổi trạng thái vật lý của kiện.
3. Một kiện không được có hai quyền nhận đang có hiệu lực chồng lấn trái với chính sách. Bản thay thế phải liên kết và vô hiệu hóa quyền cũ một cách nhất quán.
4. Khi phiên nhận trước chưa xác định kết quả, không cấp thêm một quyền có thể làm phát sinh bàn giao trùng.
5. Giao thành công cần bằng chứng giao hàng được chính sách chấp nhận, không chỉ một lần xác thực mã hay thông báo cửa mở.
6. Kiện đã rời trách nhiệm điểm nhận phải có lần bàn giao, bên nhận và bằng chứng tương ứng; không chỉ sửa vị trí trên màn hình.
7. Tiền COD chỉ được tính một lần vào nghĩa vụ phải thu của kiện. Cấp lại mã không tạo lại khoản phải thu.

Các bất biến này là cơ sở xác định quyền chuyển trạng thái, thiết kế thông báo lỗi và xây dựng tiêu chí nghiệm thu.

## 4. Luồng xử lý chung: xác minh trước, khôi phục sau

```mermaid
flowchart TD
    A["Ghi nhận sự cố theo kiện và điểm"] --> B["Xác minh người nhận theo quy trình"]
    B --> C{"Đủ quyền yêu cầu nhận?"}
    C -->|Chưa| D["Chuyển khôi phục danh tính hoặc ủy quyền"]
    C -->|Đủ| E["Đối soát vị trí, phiên nhận, POD và COD"]
    E --> F{"Kết quả trước đã rõ?"}
    F -->|Chưa| G["Giao chủ sở hữu đối soát và hẹn cập nhật"]
    G --> E
    F -->|Rồi| H{"Đã có bàn giao hợp lệ?"}
    H -->|Có| I["Ghi nhận bên đang giữ hoặc đã nhận; không cấp trùng"]
    H -->|Chưa| J{"Đủ điều kiện nhận tại tủ?"}
    J -->|Có| K["Cấp quyền thay thế sau khi chấm dứt quyền cũ"]
    J -->|Không| L["Duyệt phương án chờ, chuyển điểm hoặc thu hồi"]
    K --> M["Theo dõi POD hoặc bằng chứng bàn giao tiếp theo"]
    L --> M
    I --> N["Kết luận hồ sơ theo bằng chứng và xử lý tranh chấp nếu có"]
    M --> N
```

Nhánh đối soát phải có người chịu trách nhiệm và hạn cập nhật; vòng quay lại không có nghĩa được chờ vô hạn. Sơ đồ thể hiện quyết định nghiệp vụ, không phải hướng dẫn thao tác thiết bị.

### Bước 1: Ghi nhận sự cố tại đúng kiện và đúng điểm

Thông tin tối thiểu gồm mã tham chiếu kiện/vận đơn, điểm nhận, tủ/ngăn theo hồ sơ hiện có, loại sự cố, thời điểm khách gặp vấn đề và kênh tiếp nhận. Nếu khách không biết mã ngăn, hệ thống tra theo quyền đã xác minh; không yêu cầu khách đoán hoặc thử nhiều ngăn.

Một mã sự cố dùng xuyên suốt giữa chăm sóc khách hàng, điểm nhận, đơn vị vận hành tủ và đối soát. Nhiều phản ánh cho cùng một sự cố đang mở nên được liên kết, tránh giao nhiều nhóm xử lý độc lập cho cùng kiện.

### Bước 2: Xác minh người yêu cầu

Dùng cơ chế được doanh nghiệp phê duyệt để xác minh người nhận hoặc người được ủy quyền nhận. Biết mã vận đơn, tên hoặc số điện thoại hiển thị trên kiện không tự động chứng minh quyền nhận hàng.

Nếu khách mất quyền truy cập kênh nhận mã, chuyển sang quy trình khôi phục danh tính đã được phê duyệt. Không chỉ đổi số điện thoại rồi gửi mã mới theo yêu cầu của người gọi. Thay đổi người nhận hoặc người được ủy quyền là một quyết định riêng, phải kiểm tra phạm vi ủy quyền và ghi lịch sử.

Nhật ký chỉ cần lưu kết quả xác minh, phương thức, thời điểm, người/hệ thống xác minh và tham chiếu bằng chứng theo quyền truy cập. Không đưa mã nhận còn hiệu lực hay bản chụp giấy tờ đầy đủ vào ghi chú hỗ trợ thông thường.

### Bước 3: Đối soát quyền giữ kiện và kết quả gần nhất

Kiểm tra chuỗi quét nhập điểm, xác nhận lưu vào vị trí, các phiên nhận gần nhất, bằng chứng giao hàng, quyết định thu hồi và bàn giao sau cùng. Nếu dữ liệu xung đột, chuyển sang “đang đối soát”, chỉ rõ bên chịu trách nhiệm xác minh.

Quét nhập điểm nhưng chưa có xác nhận lưu vào ngăn không đủ điều kiện cấp mã nhận tại ngăn. Tương tự, mã cũ đã được dùng nhưng thiếu bằng chứng giao hàng cần điều tra; không được coi như một yêu cầu cấp lại mã thông thường.

### Bước 4: Kiểm tra khả năng phục vụ và điều kiện tài chính

Xác định tủ/ngăn có được phép phục vụ theo thông tin đã xác nhận hay không; trạng thái có đủ mới để ra quyết định hay không. Kiểm tra hạn lưu, quyết định thu hồi, khoản COD phải thu và giao dịch đang chờ xác nhận.

Nếu việc thanh toán hoặc phiên nhận chưa rõ kết quả, giữ quyền nhận ở trạng thái kiểm soát và giao việc đối soát. Không yêu cầu khách thanh toán lại chỉ vì màn hình chưa cập nhật.

### Bước 5: Chọn phương án được phép

Có thể cấp lại mã, gia hạn lưu, hẹn xử lý thiết bị, chuyển sang điểm nhận có người phục vụ, chuyển địa điểm nhận, giao lại theo tuyến hoặc tiến hành hoàn theo điều kiện dịch vụ. Mỗi phương án cần điều kiện áp dụng, người phê duyệt, trách nhiệm giữ kiện trong lúc chờ, chi phí nếu có và thông tin khách cần xác nhận.

Không hứa phương án chuyển điểm khi chưa có năng lực tiếp nhận và chưa xác định được kiện. Không kết thúc hồ sơ chỉ vì đã chuyển yêu cầu cho một bộ phận khác.

### Bước 6: Xác nhận kết quả và đóng vòng trách nhiệm

Kết quả cần là một trong những kết luận kiểm chứng được: khách đã nhận; kiện được bàn giao cho phương án thay thế; khách đồng ý chờ với thời hạn cập nhật; kiện đi vào quy trình hoàn; hoặc đang điều tra với chủ sở hữu và bước tiếp theo rõ ràng.

“Đã hướng dẫn khách” hoặc “đã cấp mã mới” chỉ là bước xử lý, không phải bằng chứng khách đã nhận hàng.

## 5. Bảng quyết định khôi phục

| Tình huống đã xác minh | Quyết định nghiệp vụ | Điều không được làm |
|---|---|---|
| Mã hết hạn; kiện còn được xác nhận tại điểm; chưa có phiên nhận chưa rõ kết quả; còn hạn lưu; thiết bị phục vụ được | Kiểm tra danh tính và COD, sau đó cấp quyền thay thế theo chính sách | Bật lại mã cũ mà không có lịch sử thay thế |
| Mã hết hạn nhưng kiện đã có quyết định thu hồi, chưa rõ đã rời điểm hay chưa | Xác minh trạng thái bàn giao và quyền dừng thu hồi trước khi hứa tiếp tục nhận tại điểm | Cho rằng “chưa thấy quét xe” nghĩa là còn được giao khách |
| Kiện đã có bằng chứng bàn giao thu hồi | Chuyển yêu cầu sang hành trình đang giữ kiện; xem xét đổi phương án theo chính sách | Cấp mã tại ngăn cũ |
| Tủ không phục vụ nhưng kiện được xác nhận còn ở điểm | Mở sự cố vận hành, xác định thời hạn xử lý và phương án nhận thay thế được duyệt | Tạo nhiều mã mới để xử lý một lỗi thiết bị |
| Ngăn không mở; phiên nhận đang có kết quả chưa xác định | Đối soát kết quả và hiện trạng qua đơn vị có thẩm quyền; giữ nguyên kiểm soát quyền nhận | Tự đánh dấu chưa giao hoặc đã giao dựa trên một tín hiệu |
| Mã có vẻ hợp lệ nhưng không ánh xạ chắc chắn tới kiện/ngăn | Cách ly quyết định cấp quyền, điều tra sai ánh xạ và xác nhận vị trí | Đổi ngăn trong hồ sơ chỉ để khớp lời khách |
| Danh tính chưa xác minh hoặc có yêu cầu đổi người nhận | Chuyển quy trình xác minh/ủy quyền; chưa phát hành mã mới | Dùng thông tin bưu kiện làm bằng chứng duy nhất |
| COD đang chờ xác nhận hoặc có lệch tiền | Đối soát giao dịch với nghĩa vụ COD của kiện; thông báo rõ đang chờ xác nhận | Tạo khoản thu mới hoặc xác nhận đã thu đủ theo ảnh khách gửi đơn lẻ |

Bảng này cần được chuyển thành quy tắc nghiệp vụ có mã tham chiếu và người sở hữu chính sách. Các nhánh “chưa rõ” phải có nơi nhận việc; không được biến thành trạng thái chờ vô thời hạn mà không ai chịu trách nhiệm.

## 6. Cấp lại mã có kiểm soát

Một yêu cầu cấp lại mã gồm nhiều kiểm tra chứ không chỉ là gửi lại thông báo.

### Điều kiện trước khi cấp

- Xác minh đúng người nhận hoặc người được ủy quyền trong phạm vi được phép.
- Xác định chắc chắn kiện vẫn đủ điều kiện nhận tại điểm đó.
- Không có bằng chứng bàn giao thành công hoặc thu hồi đã hoàn tất.
- Không có phiên nhận hoặc thanh toán đang treo mà kết quả ảnh hưởng đến quyền nhận.
- Hạn lưu còn hiệu lực hoặc đã có quyết định gia hạn được phép.
- Trạng thái phục vụ và COD đáp ứng chính sách áp dụng.
- Mã cũ và quyền cũ có thể được chấm dứt nhất quán trước khi quyền mới được sử dụng.

Nếu không thể xác nhận mã cũ đã mất hiệu lực ở nơi kiểm tra quyền nhận, không công bố quyền mới là sẵn sàng sử dụng. Khi thiết bị mất kết nối, phải theo cơ chế kiểm soát được phê duyệt; không giả định việc sửa trạng thái ở hệ thống trung tâm đã lập tức có hiệu lực tại tủ.

### Kết quả phải lưu được

Mỗi lần cấp lại cần định danh yêu cầu, phiên bản quyền cũ/mới, lý do, kết quả xác minh, người quyết định, thời hạn mới, phạm vi kiện và tham chiếu thông báo. Nhật ký lưu định danh quyền thay vì nội dung mã nhận có thể sử dụng.

Yêu cầu bị gửi lại do khách bấm nhiều lần hoặc kênh thông báo phản hồi chậm phải trả về kết quả của cùng một quyết định hợp lệ, không tạo các mã còn hiệu lực song song. Nếu hai nhân viên cùng xử lý, hệ thống chỉ chấp nhận một phương án cấp quyền; người còn lại thấy kết quả đã được quyết định và căn cứ của nó.

Thông báo nên nêu mã cũ không còn dùng được, thời hạn và địa điểm của quyền mới, điều kiện nhận/COD còn phải thực hiện, mã hỗ trợ sự cố và lúc có thể liên hệ tiếp. Không thông báo “đã giao” khi mới phát hành mã.

Nếu gửi thông báo thất bại, trạng thái gửi phải tách khỏi trạng thái phát hành quyền. Gửi lại cùng thông báo không đồng nghĩa phát hành thêm quyền. Nếu cần đổi kênh, phải xác minh kênh mới theo quy trình trước khi gửi.

## 7. Phối hợp khi lỗi thiết bị không thể khắc phục ngay

BA cần mô tả luồng phối hợp nghiệp vụ, không mô tả cách can thiệp khóa.

| Vai trò | Trách nhiệm chính | Giới hạn cần thể hiện |
|---|---|---|
| Chăm sóc khách hàng | Ghi nhận, xác minh theo thẩm quyền, theo dõi cam kết cập nhật | Không tự kết luận kiện đã nhận hoặc cho phép bỏ qua xác minh |
| Đơn vị vận hành điểm nhận | Xác nhận trách nhiệm giữ kiện, khả năng phục vụ và bàn giao | Chỉ thao tác theo quyền được cấp; không tự xóa lịch sử |
| Đơn vị hỗ trợ thiết bị được ủy quyền | Xác nhận tình trạng sự cố và kết quả xử lý theo quy trình nội bộ | Không được tự quyết định quyền nhận hoặc số tiền COD |
| Điều phối vận chuyển | Sắp xếp tuyến nhận thay thế/thu hồi sau khi có quyết định | Không chuyển trạng thái hàng chỉ vì đã lập lịch xe |
| Đối soát tài chính | Xác minh thu tiền, phân bổ và điều chỉnh COD có bằng chứng | Không dùng trạng thái cửa hoặc mã nhận thay cho giao dịch thu tiền |
| Người phê duyệt ngoại lệ | Quyết định gia hạn, đổi phương án hoặc chi phí trong hạn mức | Không được làm mất chuỗi chứng từ và bằng chứng bàn giao |

Một sự cố ảnh hưởng nhiều ngăn cần hồ sơ sự cố chung liên kết từng kiện bị ảnh hưởng. Tuy nhiên, kết quả vẫn phải được ghi cho từng kiện: có kiện đã nhận trước sự cố, có kiện còn lưu, có kiện chưa xác minh được. Không cập nhật đồng loạt mọi kiện thành “giao thất bại”.

Khi chọn phương án chuyển điểm hoặc giao lại, cần các mốc nghiệp vụ: phê duyệt phương án; bên cũ xác nhận bàn giao; bên mới xác nhận nhận; cập nhật địa điểm và thời hạn mới; cấp quyền nhận phù hợp sau khi điều kiện mới đã đủ. Bên đang giữ kiện vẫn chịu trách nhiệm cho đến khi bên kế tiếp xác nhận theo quy tắc bàn giao.

Nếu chỉ mới có kế hoạch chuyển nhưng chưa có bằng chứng bàn giao, vị trí hiện tại không được chuyển sang điểm đích. Khách phải được biết đó là dự kiến hay đã hoàn tất.

## 8. Nhật ký sự kiện và bằng chứng cần thu thập

### 8.1. Dữ liệu tối thiểu

| Nhóm | Trường cần có | Mục đích |
|---|---|---|
| Định danh hàng | Mã đơn, mã vận đơn, mã kiện và quan hệ giữa chúng | Không chuyển trạng thái nhầm cấp |
| Điểm và trách nhiệm | Mã điểm, tủ/ngăn, bên giữ kiện trước/sau | Truy vết vị trí và bàn giao |
| Sự kiện | Mã sự kiện, loại sự kiện, nguồn phát, thời điểm xảy ra, thời điểm hệ thống nhận | Xử lý trùng, chậm và sai thứ tự |
| Quyền nhận | Định danh quyền, phiên bản, thời hạn, quyền bị thay thế, lý do thu hồi | Kiểm tra lịch sử cấp lại mà không lộ mã dùng được |
| Phiên xử lý | Mã phiên nhận, mã yêu cầu cấp lại, mã hồ sơ sự cố | Liên kết kết quả giữa các bên |
| Xác minh | Trạng thái, phương thức được duyệt, người thực hiện và tham chiếu bằng chứng | Chứng minh quyết định có căn cứ |
| Giao hàng | Tham chiếu POD, kiện được bàn giao, người/bên nhận, thời điểm và kết quả | Chứng minh bàn giao thực tế |
| COD | Nghĩa vụ phải thu, giao dịch, số tiền đã xác nhận, bảng kê và điều chỉnh | Không bỏ sót hoặc thu trùng tiền |
| Quyết định | Quy tắc áp dụng, người duyệt, phương án, hạn phản hồi, lý do | Truy cứu trách nhiệm và giải thích cho khách |

Thời điểm phải có múi giờ hoặc cách quy đổi thống nhất. Hệ thống cần quy định cách tin cậy thời gian từ từng nguồn; không dùng giờ do khách tự nhập để tự động lật trạng thái giao hàng. Trạng thái được tính lại phải vẫn giữ dấu vết quyết định trước đó, thay vì sửa mất sự kiện cũ.

### 8.2. Quét trùng

Một quét lưu kiện được gửi lại sau khi mạng phục hồi không tạo thêm một kiện trong ngăn. Một sự kiện nhận hàng gửi lại không tạo thêm một lần giao thành công hoặc ghi thu COD lần hai.

BA cần quy định cách nhận diện cùng sự kiện, ví dụ dùng định danh sự kiện do nguồn cấp kết hợp tham chiếu nghiệp vụ. Hai sự kiện khác mã nhưng giống nội dung chưa chắc là hai hành động khác nhau; trường hợp nghi trùng cần đối soát, không cộng dồn máy móc.

### 8.3. Cập nhật sai thứ tự

Thông báo “mã hết hạn” có thể đến trước bằng chứng nhận đã diễn ra hợp lệ. Không dùng nguyên tắc “bản tin đến sau luôn thắng”. Quyết định dựa trên thứ tự nghiệp vụ, mức tin cậy của bằng chứng và thời điểm xảy ra đã kiểm chứng.

Ví dụ, hạn mã là 18:00, bằng chứng nhận hợp lệ ghi 17:58 nhưng hệ thống trung tâm nhận lúc 18:07. Nếu nguồn và thời điểm được xác thực theo chính sách, sự kiện này có thể xác nhận đã giao trước hạn; thông báo hết hạn lúc 18:00 không được làm kiện quay về trạng thái chờ nhận. Nếu chưa đủ tin cậy, giữ hồ sơ đối soát và ngăn hành động giao/thu hồi mâu thuẫn cho đến khi làm rõ.

### 8.4. Mất kết nối

Hệ thống phải nói rõ trạng thái nào đang được biết chắc và trạng thái nào chưa cập nhật. Không tự tạo mã thay thế, ghi giao thành công hoặc hoàn hàng chỉ vì hết thời gian chờ phản hồi.

Sau khi có lại dữ liệu, đối soát các phiên đang treo trước khi cho phép phương án khôi phục tiếp theo. Nếu có bằng chứng nhận xuất hiện trong thời gian mất kết nối, phải kiểm tra nó với quyền có hiệu lực khi sự kiện xảy ra và các quyết định thu hồi/cấp lại liên quan. Không bỏ qua bằng chứng chỉ vì phiên hỗ trợ đã được tạo sau đó.

## 9. COD và giao một phần tại điểm nhận

### 9.1. Tách thanh toán khỏi bằng chứng lấy hàng

Đã thanh toán COD không chứng minh đã lấy kiện. Chưa thấy xác nhận thanh toán cũng không chứng minh khách chưa trả tiền. Các giao dịch chờ xác nhận phải được đối soát qua nguồn tài chính được chấp nhận.

Nếu mô hình tủ yêu cầu trả đủ trước khi nhận, điều kiện đó phải được kiểm tra trên khoản phải thu của đúng kiện. Nếu điểm có người phục vụ được phép thu khi bàn giao, phải có phân quyền, biên nhận và bảng kê tương ứng. Không đưa ra ngoại lệ “mở trước rồi tính tiền sau” khi mô hình dịch vụ không cho phép.

Cấp lại mã cho kiện đã thanh toán không được tạo thêm khoản COD. Chuyển điểm nhận phải chuyển được tham chiếu nghĩa vụ/giao dịch, không sao chép số tiền thành một khoản thu độc lập.

### 9.2. Ví dụ hai kiện, chỉ một kiện gặp lỗi

Giả định đơn DH-701 có vận đơn VD-701, gồm hai kiện K-701A và K-701B. Doanh nghiệp đã phân bổ COD được phê duyệt như sau:

| Kiện | COD phải thu | Tình trạng |
|---|---:|---|
| K-701A | 300.000 đồng | Đã nhận, có POD và giao dịch thu 300.000 đồng được xác nhận |
| K-701B | 200.000 đồng | Ngăn lỗi, chưa có POD; thanh toán 200.000 đồng đang chờ xác nhận |
| Toàn bộ | 500.000 đồng | Chỉ được kết luận mức hoàn tất theo dữ liệu từng kiện |

Kết luận đúng: K-701A đã hoàn tất theo bằng chứng; K-701B đang xử lý ngoại lệ. Đơn hàng hoặc vận đơn có thể hiển thị đã giao một phần nếu mô hình trạng thái của doanh nghiệp hỗ trợ. Không quay K-701A về chờ nhận và không đánh dấu toàn bộ VD-701 là đã giao.

Với K-701B, nếu giao dịch 200.000 đồng sau đó được xác nhận, tổng tiền đã thu là 500.000 đồng nhưng vẫn còn một kiện chưa được bàn giao. Nếu giao dịch không thành công, số phải thu còn lại là 200.000 đồng, không phải 500.000 đồng. Nếu bảng kê lại ghi tổng đã thu 520.000 đồng, khoản lệch 20.000 đồng phải được gắn hồ sơ đối soát; không tự sửa COD phải thu thành 520.000 đồng để làm khớp.

Nếu doanh nghiệp không có quy tắc phân bổ COD theo kiện, BA phải nêu đây là khoảng trống cần quyết định trước khi cho phép nhận một phần. Không tự chia đều theo số kiện hoặc theo giá trị hàng khi chưa có chính sách.

## 10. Sản phẩm mẫu: hết mã nhưng chưa được cấp lại ngay

Giả định kiện K-812 đã được xác nhận lưu tại tủ T-08, ngăn N-24. Hạn mã là 18:00 ngày D, hạn lưu tại điểm là 18:00 ngày D+1. COD phải thu 400.000 đồng. Lúc 18:05 ngày D, người nhận liên hệ hỗ trợ và yêu cầu cấp lại mã.

| Dữ kiện thu được | Cách diễn giải |
|---|---|
| Mã đã hết hạn lúc 18:00 | Mã cũ không được tạo yêu cầu nhận mới; chưa đủ căn cứ hoàn kiện |
| Có phiên nhận từ 17:59 chưa có kết quả cuối | Chưa biết kiện đã được nhận hay chưa; không được cấp thêm quyền ngay |
| Tủ mất kết nối từ 18:01 | Dữ liệu trung tâm có thể chưa đầy đủ; chưa kết luận tủ hỏng |
| Giao dịch 400.000 đồng đang chờ xác nhận | Chưa được yêu cầu trả thêm 400.000 đồng |
| Khách đã xác minh danh tính theo quy trình | Chỉ hoàn tất điều kiện người nhận, chưa hoàn tất điều kiện kiện/phiên nhận/COD |

**Quyết định ban đầu:** mở hồ sơ sự cố liên kết K-812, giữ kiểm soát quyền nhận, giao đơn vị vận hành xác minh phiên nhận và tài chính xác minh giao dịch. Thông báo cho khách rằng kết quả nhận và thanh toán đang được kiểm tra; đưa thời điểm cập nhật theo mức dịch vụ đã cam kết. Không nói “hàng chắc chắn còn trong ngăn”.

Có hai nhánh độc lập để thấy cách thay đổi quyết định:

- **Nhánh A:** dữ liệu phục hồi có POD hợp lệ của đúng kiện, đúng quyền nhận và đúng người nhận lúc 17:59; giao dịch 400.000 đồng được xác nhận. Kết luận đã giao, không phát hành mã mới, hủy nhu cầu thu hồi đang chờ nếu có và đóng sự cố sau khi xử lý khiếu nại liên quan. Nếu khách phủ nhận POD, chuyển sang quy trình tranh chấp có chủ sở hữu, không cấp quyền nhận lần nữa.
- **Nhánh B:** xác minh phiên cũ kết thúc không bàn giao, kiện còn thuộc điểm nhận, tủ đã được đơn vị có thẩm quyền xác nhận phục vụ được; COD được xác nhận đã trả. Cấp quyền thay thế trong thời hạn lưu còn lại sau khi chấm dứt quyền cũ, không thu lại COD. Sự cố vẫn chưa có kết quả giao hàng cho đến khi có POD của lần nhận tiếp theo.

Không cộng tiền hoặc kết quả của hai nhánh vì chúng là hai kết quả giả định khác nhau của cùng sự cố.

### Hồ sơ đầu ra hoàn chỉnh cho nhánh B

Để khép kín nhánh B, giả định thêm các mốc đã được xác minh dưới đây trong ngày D, cùng múi giờ với hạn mã. Mã hồ sơ là SC-812; Q-812-01 và Q-812-02 là **định danh quyền**, không phải nội dung mã nhận dùng được. Quyền mới hết hạn lúc 20:00 ngày D, vẫn nằm trong hạn lưu 18:00 ngày D+1 đã nêu.

| Mốc và bước | Đầu ra phải lưu trong SC-812 | Trách nhiệm và căn cứ |
|---|---|---|
| 18:05 tiếp nhận | K-812 đang đối soát; Q-812-01 hết hạn; phiên 17:59 chưa rõ kết quả; COD 400.000 đồng chờ xác nhận; chưa phát hành quyền mới | Chăm sóc khách hàng sở hữu hồ sơ, giao vận hành xác minh phiên/vị trí và tài chính xác minh giao dịch; lưu hạn cập nhật theo cam kết dịch vụ |
| 18:20 đủ dữ kiện | Phiên cũ kết thúc không bàn giao; K-812 còn tại T-08/N-24; vận hành xác nhận tủ phục vụ được; COD đã thu 400.000 đồng, còn phải thu 0 đồng | Liên kết xác nhận vận hành, kết quả phiên và giao dịch; chưa ghi giao thành công vì chưa có POD |
| 18:25 quyết định cấp lại | Q-812-02 thay Q-812-01, chỉ cho K-812 và người nhận đã xác minh, hiệu lực tới 20:00 ngày D; không có quyền cũ còn dùng được | Người có thẩm quyền duyệt; lưu lý do, phạm vi, quan hệ thay thế và xác nhận hiệu lực tại nơi kiểm tra quyền; gửi thông báo qua kênh đã xác minh |
| 18:35 nhận hoàn tất | POD hợp lệ xác nhận bàn giao K-812 cho đúng người nhận theo Q-812-02; quyền mới chuyển đã sử dụng; kiện chuyển đã giao | Liên kết POD và phiên nhận; chỉ có một lần bàn giao thành công, không phát sinh thêm khoản COD |
| Kết thúc đối soát | Đã giao, đã thu 400.000 đồng, còn phải thu 0 đồng; không còn quyết định thu hồi xung đột hay khiếu nại chưa xử lý trong giả định này; SC-812 đóng có căn cứ | Chăm sóc khách hàng thông báo kết quả; lưu lịch sử mã cũ, quyền mới và bằng chứng, không xóa dấu vết chờ xử lý trước đó |

Thông báo kết quả mẫu: “Kiện K-812 đã được xác nhận bàn giao theo hồ sơ SC-812. Khoản COD 400.000 đồng đã được xác nhận và không phát sinh khoản thu lại. Nếu cần phản ánh về lần nhận này, vui lòng dùng mã hồ sơ SC-812.” Không đưa mã nhận vào thông báo kết thúc hoặc nhật ký hỗ trợ.

### Vì sao chọn thiết kế này?

1. **Tách trạng thái kiện khỏi trạng thái quyền và tiền:** tại 18:20, tiền đã đủ nhưng chưa có POD, nên chưa được ghi đã giao. Tách ba kết quả giúp chống đóng sự cố sớm và thu COD hai lần.
2. **Liên kết thay thế thay vì phát hành song song:** Q-812-02 trỏ về Q-812-01 và chỉ được công bố sẵn sàng khi quyền cũ không còn dùng được. Hai nhân viên xử lý đồng thời phải cùng thấy một quyết định, phù hợp BR-02.
3. **Giữ cả thời điểm sự kiện và thời điểm nhận tin:** phiên cũ phải được kết luận trước khi cấp quyền mới; POD đến muộn thuộc nhánh A sẽ dẫn tới không cấp lại, thay vì bị bản tin hết hạn ghi đè, phù hợp BR-06.
4. **Đóng hồ sơ theo kết quả có chứng cứ:** phát hành quyền ở 18:25 chưa đủ để đóng; cần POD ở 18:35 và kết quả COD. Nếu tới 20:00 vẫn chưa có POD, quyền mới hết hạn nhưng kiện không tự hoàn; hồ sơ tiếp tục theo hạn lưu và quyết định được duyệt.

**Nhánh biên cần giữ:** nếu ở 18:20 chưa thể xác nhận hiệu lực chấm dứt của quyền cũ tại nơi kiểm tra quyền do mất kết nối, không thực hiện bước 18:25. Giữ SC-812 đang đối soát, chỉ định đơn vị vận hành và thời điểm cập nhật; không hướng dẫn khách tự can thiệp ngăn hoặc bỏ qua kiểm soát.

## 11. Yêu cầu nghiệp vụ và tiêu chí nghiệm thu tiêu biểu

### BR-01: Hết hạn mã không tự hoàn kiện

**Cho trước:** mã hết hạn nhưng hạn lưu chưa hết, chưa có bàn giao thu hồi.

**Khi:** tiến trình kiểm tra hạn chạy.

**Thì:** mã chuyển hết hiệu lực, kiện vẫn giữ trạng thái lưu/đối soát phù hợp; hệ thống không tự ghi “đã hoàn”, “đã giao thất bại” hoặc xóa vị trí. Nếu chính sách tạo yêu cầu nhắc nhận, yêu cầu này phải tách khỏi quyết định thu hồi.

### BR-02: Cấp quyền thay thế không tạo quyền nhận song song

**Cho trước:** danh tính và mọi điều kiện nhận đã được xác nhận; hai nhân viên đồng thời gửi yêu cầu cấp lại cho cùng kiện.

**Khi:** hệ thống xử lý hai yêu cầu.

**Thì:** chỉ một kết quả cấp quyền được chấp nhận; quyền cũ không còn sử dụng được theo cơ chế đã kiểm chứng; yêu cầu còn lại tham chiếu kết quả đã có hoặc bị từ chối rõ lý do. Nhật ký lưu đủ người thao tác và quyết định, không lộ nội dung mã.

### BR-03: Kết quả nhận chưa rõ phải chặn khôi phục mâu thuẫn

**Cho trước:** một phiên nhận chưa có kết quả cuối và khách báo ngăn không mở.

**Khi:** nhân viên yêu cầu mã mới hoặc lập phương án thu hồi.

**Thì:** hệ thống yêu cầu đối soát kết quả trước khi cho thực thi hành động có thể gây bàn giao trùng; hồ sơ có người chịu trách nhiệm và hạn cập nhật. Không đánh dấu đã giao chỉ từ sự kiện xác thực thành công.

### BR-04: Thiết bị không liên lạc không đồng nghĩa kiện mất

**Cho trước:** lần cập nhật cuối xác nhận kiện tại điểm, sau đó tủ mất kết nối.

**Khi:** nhân viên xem hồ sơ hoặc khách yêu cầu nhận.

**Thì:** giao diện thể hiện rõ thời điểm cập nhật và tình trạng chưa có xác nhận mới; không tự xác nhận giao, mất hàng hay hoàn hàng. Quyền mới chưa được công bố sẵn sàng nếu hiệu lực thu hồi quyền cũ chưa được kiểm chứng.

### BR-05: Xử lý sự kiện trùng không nhân đôi nghiệp vụ

**Cho trước:** sự kiện POD đã được ghi nhận và giao dịch COD đã đối soát.

**Khi:** nguồn gửi lại cùng sự kiện vì mạng gián đoạn.

**Thì:** chỉ có một lần bàn giao có hiệu lực, một khoản thu tương ứng; nhật ký có thể ghi lần tiếp nhận lại nhưng không tạo thêm kết quả giao hoặc bút toán thu.

### BR-06: Sự kiện đến muộn được đối soát theo bằng chứng

**Cho trước:** mã hết hạn lúc 18:00, POD đáng tin cậy xác nhận nhận lúc 17:58 nhưng đến hệ thống lúc 18:07.

**Khi:** tiếp nhận POD.

**Thì:** kiểm tra quyền và chuỗi trách nhiệm tại thời điểm xảy ra; nếu hợp lệ, ghi nhận giao trước hạn và không để bản tin hết hạn làm lùi trạng thái. Nếu bằng chứng mâu thuẫn, chuyển đối soát có kiểm soát thay vì ghi đè theo thứ tự nhận tin.

### BR-07: Chỉ cập nhật những kiện đã được bàn giao

**Cho trước:** một đơn có hai kiện, kiện A có POD, kiện B đang lỗi ngăn.

**Khi:** cập nhật kết quả nhận A.

**Thì:** A hoàn tất, B giữ trạng thái ngoại lệ; tổng hợp đơn/vận đơn phản ánh giao một phần theo mô hình đã duyệt. COD được phân bổ và đối soát theo quy tắc đã xác định, không nhân tổng phải thu sang cả hai kiện.

### BR-08: Lệch COD không được che bằng thay đổi nghĩa vụ

**Cho trước:** phải thu 200.000 đồng cho kiện, bảng kê ghi thu 220.000 đồng.

**Khi:** đối soát bảng kê.

**Thì:** ghi nhận lệch 20.000 đồng và trách nhiệm xử lý; không sửa nghĩa vụ thành 220.000 đồng, không tự thu thêm hoặc hoàn tiền khi chưa có quyết định hợp lệ. Trạng thái giao hàng và trạng thái xử lý lệch tiền được thể hiện riêng.

### BR-09: Chuyển phương án nhận phải giữ chuỗi bàn giao

**Cho trước:** tủ không phục vụ và phương án chuyển kiện sang điểm có người phục vụ đã được phê duyệt.

**Khi:** điều phối lập kế hoạch di chuyển.

**Thì:** chưa đổi vị trí thực tế sang điểm đích. Chỉ các xác nhận bàn giao/nhận hợp lệ mới chuyển trách nhiệm; quyền nhận mới gắn đúng vị trí và chỉ được sử dụng khi đủ điều kiện. Lịch sử quyền cũ vẫn truy vết được.

### BR-10: Mất kênh nhận mã cần khôi phục danh tính riêng

**Cho trước:** người gọi cung cấp mã vận đơn nhưng không còn sử dụng kênh nhận mã đã đăng ký.

**Khi:** yêu cầu gửi mã sang một số liên hệ mới.

**Thì:** chưa gửi mã dùng được cho đến khi hoàn tất quy trình xác minh/thay đổi kênh được phê duyệt; hồ sơ ghi lý do và kết quả. Không dùng việc biết thông tin trên nhãn kiện làm điều kiện duy nhất.

## 12. Thời hạn phục vụ và số đo cần quan sát

Các thời hạn phản hồi, khắc phục và lưu kiện cần được xác định theo hợp đồng và năng lực vận hành thực tế, không do BA tự đặt. Với mỗi thời hạn, phải rõ sự kiện bắt đầu, sự kiện kết thúc, thời gian nào được tạm dừng và ai được phê duyệt thay đổi.

Ví dụ, thời gian xử lý sự cố tính từ lúc tiếp nhận đến lúc có kết quả kiểm chứng; thời gian chờ đơn vị thiết bị vẫn cần được nhìn thấy. Đóng rồi mở lại hồ sơ không được dùng để xóa thời gian khách đã chờ. Nếu gia hạn lưu do sự cố, cần ghi riêng hạn cũ, hạn mới, lý do, bên chịu chi phí và thời điểm thông báo khách.

Một số chỉ số hữu ích:

- Tỷ lệ sự cố theo từng nhóm: hết mã, không liên lạc, thiết bị xác nhận lỗi, ngăn không phục vụ và sai ánh xạ.
- Tỷ lệ khôi phục dẫn đến nhận thành công có POD, không chỉ tỷ lệ đã gửi lại mã.
- Số phiên nhận chưa xác định kết quả và tuổi của hồ sơ lâu nhất.
- Số yêu cầu cấp lại bị chặn vì quyền cũ/phiên cũ chưa được đối soát.
- Tỷ lệ sự cố tái diễn theo tủ và điểm nhận, có xét số lượt nhận thực tế làm mẫu số.
- Số kiện chuyển phương án còn thiếu bằng chứng bàn giao.
- Số tiền COD chờ xác nhận, lệch thừa/thiếu và thời gian xử lý lệch.

Phân tách số sự cố với số kiện bị ảnh hưởng: một tủ lỗi có thể tạo một sự cố chung nhưng ảnh hưởng nhiều kiện. Cũng phải phân tách số lần khách thử nhận với số lần giao thất bại theo định nghĩa dịch vụ, tránh làm sai chỉ số chất lượng của tuyến.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Mã hết hạn thì tự ghi kiện đã hoàn | Trộn hiệu lực mã với hành trình kiện; khách bị từ chối dù kiện còn đủ điều kiện nhận, trách nhiệm giữ hàng bị mất dấu | Sai: “hết mã → đã hoàn”. Đúng: cập nhật hết hiệu lực mã; kiểm tra hạn lưu, quyết định thu hồi và chứng từ bàn giao trước khi đổi trạng thái kiện |
| Dùng sự kiện xác thực thành công hoặc cửa mở làm POD | Một tín hiệu truy cập không chứng minh đúng kiện đã được bàn giao; có thể đóng nhầm giao hàng và khiếu nại | Định nghĩa tập bằng chứng POD theo chính sách; khi còn thiếu, giữ phiên chưa xác định hoặc chờ bằng chứng, không ghi đã giao |
| Khách báo ngăn lỗi thì gửi ngay mã mới | Chưa đối soát phiên cũ và quyền cũ; có nguy cơ hai quyền nhận hoặc hai luồng xử lý cùng kiện | Chặn cấp lại khi kết quả còn treo; xác minh danh tính, phiên, kiện, COD và khả năng phục vụ; yêu cầu lặp lại tham chiếu cùng quyết định đã có |
| Trung tâm báo đã thu hồi quyền nên khẳng định mã cũ không còn dùng được tại tủ mất kết nối | Nhầm trạng thái mong muốn với hiệu lực được xác nhận ở nơi kiểm tra quyền; quyền mới có thể chồng lấn quyền cũ | Tách “yêu cầu chấm dứt” với “đã xác nhận hiệu lực”; chưa công bố quyền mới sẵn sàng cho tới khi có căn cứ theo cơ chế được phê duyệt |
| Thu COD lại vì mã mới hoặc giao diện chưa thấy thanh toán | Nhầm lần cấp quyền với nghĩa vụ thu; khách có thể trả hai lần, bảng kê không khớp | Giữ nguyên định danh khoản phải thu theo kiện; đối soát giao dịch treo, số đã thu và số còn phải thu trước khi yêu cầu thanh toán tiếp |
| Mỗi bản tin gửi lại được tính là một lần giao hay khoản thu | Đếm bản tin thay vì sự kiện nghiệp vụ; làm sai chất lượng dịch vụ và doanh thu | Nhận diện cùng sự kiện theo nguồn/định danh và tham chiếu nghiệp vụ; lưu lần nhận lại nhưng chỉ tác động nghiệp vụ một lần; nghi trùng thì đối soát |
| Bản tin đến sau luôn ghi đè trạng thái trước | Không xét thời điểm xảy ra và độ tin cậy; bản tin hết hạn có thể làm lùi một lần giao hợp lệ | Kiểm tra chuỗi quyền, POD và thứ tự nghiệp vụ; giữ dấu vết quyết định, chuyển đối soát khi bằng chứng mâu thuẫn thay vì tự ghi đè |
| Lập kế hoạch chuyển điểm rồi sửa vị trí sang điểm đích | Nhầm kế hoạch với bàn giao thực; không biết bên nào đang giữ kiện, khách đến nhầm điểm | Hiển thị “chờ chuyển” riêng; cập nhật trách nhiệm theo xác nhận bàn giao từng chặng và chỉ xác nhận tại điểm đích sau bằng chứng nhận hợp lệ |

## Bài thực hành

Bốn bài độc lập, dùng dữ liệu giả định riêng; không cộng tiền, sự kiện hoặc kết quả giữa các bài. Mọi thời điểm trong cùng bài dùng cùng múi giờ. Chỉ thiết kế quy tắc và hồ sơ vận hành được ủy quyền, không mô tả thao tác can thiệp thiết bị.

### Bài 1. Cấp lại có đủ điều kiện

Kiện K-101 không có COD, được xác nhận lưu tại điểm P-01. Mã hết hạn lúc 17:00 ngày D, hạn lưu là 17:00 ngày D+1. Lúc 17:10 ngày D, người nhận đã xác minh đề nghị mã thay thế. Không có phiên nhận đang treo, không có POD hay quyết định thu hồi; vận hành xác nhận tủ phục vụ được và quyền cũ đã hết hiệu lực tại nơi kiểm tra quyền. Chính sách cho phép quyền thay thế có hạn đến 19:00 ngày D.

**Yêu cầu đầu ra:** Lập quyết định được cấp hay chưa, liệt kê trường phải lưu cho lần thay thế và xác định bằng chứng còn cần để ghi giao thành công. Nêu rõ có thay đổi hạn lưu hay không.

### Bài 2. Mã hết hạn nhưng kiện đã chuyển trách nhiệm

Kiện K-202 có mã hết hạn lúc 12:00 ngày D và hạn lưu kết thúc lúc 18:00 ngày D. Lúc 18:30, có chứng từ hợp lệ bàn giao từ điểm P-02 cho đơn vị thu hồi H-02. Lúc 18:45, người nhận đã xác minh đề nghị gia hạn lưu và cấp lại mã tại P-02. Không có POD giao khách, COD không áp dụng. Chưa có quyết định dừng thu hồi hoặc đổi tuyến được phê duyệt.

**Yêu cầu đầu ra:** Viết quyết định về mã tại P-02, xác định bên đang giữ kiện và bên cần tiếp nhận xử lý phương án mới. Viết hai câu trả lời khách, không hứa khả năng nhận tại điểm cũ khi chưa có căn cứ.

### Bài 3. POD muộn, bản gửi trùng và bảng kê lệch

Kiện K-303 có COD phải thu 180.000 đồng; mã hết hạn lúc 18:00 ngày D. POD hợp lệ từ nguồn được chấp nhận xác nhận giao đúng kiện, đúng người và đúng quyền lúc 17:56; trung tâm nhận hai bản gửi cùng mã sự kiện E-303 lúc 18:07 và 18:08. Bản tin hết hạn được xử lý lúc 18:00. Giao dịch G-303 xác nhận thu 180.000 đồng, nhưng bảng kê BK-303 ghi 200.000 đồng cho cùng kiện. Không có giao dịch bổ sung được xác minh.

**Yêu cầu đầu ra:** Lập bảng kết quả gồm trạng thái kiện, số bàn giao thành công, tiền thu đã được giao dịch xác nhận, số còn phải thu theo nghĩa vụ và khoản lệch bảng kê. Đề xuất hai tiêu chí nghiệm thu cho bản gửi trùng và bản tin hết hạn đến trước POD; nêu chủ sở hữu xử lý lệch.

### Bài 4. Tổng hợp giao một phần, mất kết nối và chuyển điểm

Đơn DH-930 có hai kiện cùng vận đơn VD-930. Chính sách giả định cho phép theo dõi giao một phần và đã phân bổ COD theo kiện:

- K-930A: COD 150.000 đồng, có POD hợp lệ và khoản thu 150.000 đồng đã xác nhận.
- K-930B: COD 250.000 đồng, lưu tại tủ T-12; hạn mã 19:00 ngày D; hạn lưu 19:00 ngày D+1.
- Nhật ký trung tâm: phiên nhận K-930B bắt đầu lúc 18:58; mất liên lạc lúc 18:59; bản tin hết mã được tạo lúc 19:00.
- Lúc 19:04, khách đã được xác minh báo ngăn không mở được và yêu cầu nhận mã mới. Giao dịch 250.000 đồng đang chờ xác nhận.
- Lúc 19:12, dữ liệu phục hồi có hai bản gửi của cùng sự kiện lúc 18:58:30 với kết quả phiên nhận kết thúc không bàn giao. Không có POD. Đơn vị được ủy quyền xác nhận K-930B vẫn tại điểm và tủ tạm không phục vụ.
- Lúc 19:15, giao dịch 250.000 đồng được xác nhận thành công. Phương án chuyển K-930B sang điểm có người phục vụ đã được khách chấp thuận và được phê duyệt, nhưng chưa có bằng chứng bàn giao di chuyển.

**Yêu cầu đầu ra:** Lập kết luận có căn cứ cho từng yêu cầu 4.1–4.5:

4.1. Có được cấp mã mới lúc 19:04 không? Vì sao?

4.2. Trạng thái từng kiện, quyền nhận và khoản COD sau 19:15 nên thể hiện thế nào?

4.3. Hai bản gửi sự kiện lúc 18:58:30 phải ảnh hưởng đến số lần giao và tiền thu ra sao?

4.4. Bằng chứng nào còn thiếu để thay vị trí và trách nhiệm giữ K-930B?

4.5. Cần báo khách điều gì để không nhầm “đã thu tiền” với “đã giao hàng”?

<details>
<summary>Đáp án gợi ý bài thực hành 1–4</summary>

1. **Bài 1:** Được cấp quyền thay thế theo chính sách vì danh tính, kiện, phiên cũ, thiết bị và điều kiện tài chính đều đã rõ; việc mã hết hạn không tự ngăn một quyết định thay thế hợp lệ. Lưu mã yêu cầu, định danh quyền cũ/mới, K-101/P-01 và vị trí đã xác nhận, người nhận đã xác minh, căn cứ xác minh, lý do, người quyết định, hạn 19:00 ngày D, quan hệ thay thế và kết quả thông báo. Không lưu nội dung mã dùng được trong ghi chú. Hạn lưu vẫn là 17:00 ngày D+1 vì cấp lại quyền không phải gia hạn lưu. Kiện chưa được ghi đã giao cho đến khi có POD hợp lệ; đã gửi mã không đủ chứng minh bàn giao.

2. **Bài 2:** Không cấp mã tại P-02 và không tự gia hạn lưu ở đó. Chứng từ 18:30 chứng minh H-02 đã tiếp nhận trách nhiệm, nên phải chuyển hồ sơ tới đầu mối điều phối thu hồi để xem xét dừng/đổi phương án theo thẩm quyền và xác minh vị trí hiện tại. Không ghi đã hoàn về người gửi chỉ từ việc bàn giao cho đơn vị thu hồi vì đó mới là một chặng. Trả lời mẫu: “Kiện K-202 đã được bàn giao cho đơn vị thu hồi H-02 nên hiện chưa thể cấp lại mã tại P-02. Bộ phận phụ trách đang kiểm tra phương án được phép và sẽ cập nhật theo thời hạn ghi trong hồ sơ; chưa có xác nhận đổi điểm hoặc dừng thu hồi.” Cách trả lời tách điều đã biết khỏi phương án chưa được duyệt.

3. **Bài 3:** Bảng kết quả đối soát:

   | Nội dung | Kết quả | Căn cứ |
   |---|---|---|
   | Trạng thái K-303 | Đã giao lúc 17:56 | POD hợp lệ theo quyền tại thời điểm nhận |
   | Bàn giao thành công | 1 | Hai bản gửi cùng E-303 là một sự kiện |
   | Tiền thu được giao dịch xác nhận | 180.000 đồng | G-303, không dựa vào POD |
   | Còn phải thu theo nghĩa vụ | 0 đồng | 180.000 đồng phải thu trừ 180.000 đồng đã xác nhận |
   | Lệch bảng kê | Thừa 20.000 đồng so với giao dịch và nghĩa vụ | BK-303 ghi 200.000 đồng, chưa có giao dịch bổ sung xác minh |

   Chưa đủ căn cứ kết luận thực thu thêm 20.000 đồng. Đối soát tài chính sở hữu hồ sơ lệch, liên kết BK-303/G-303 và quyết định điều chỉnh hợp lệ; không sửa COD thành 200.000 đồng hoặc tự hoàn tiền. Hai tiêu chí mẫu: (a) Cho trước E-303 đã ghi nhận, khi nhận lại E-303, thì giữ một bàn giao, chỉ bổ sung dấu vết tiếp nhận lại và không tạo bút toán thu từ POD. (b) Cho trước bản tin hết hạn đã được xử lý, khi nhận POD đáng tin cậy xảy ra lúc 17:56 theo quyền hợp lệ, thì xác nhận giao trước hạn, không quay kiện về chờ nhận và không phát hành quyền mới. Lý do là hiệu lực dựa trên chuỗi bằng chứng nghiệp vụ, không dựa riêng thứ tự nhận tin.

4. **Bài 4:**

   - **4.1:** Chưa cấp lúc 19:04: dù danh tính đã xác minh và hạn lưu còn, kết quả phiên trước, trạng thái tủ và giao dịch chưa rõ. Mã hết hạn không giải quyết được các điều kiện này.
   - **4.2:** K-930A đã giao; K-930B chưa giao và đang chờ chuyển phương án nhận do tủ không phục vụ. Quyền cũ đã hết hạn, không cấp một quyền tại tủ không phục vụ. Tổng đã thu là 400.000 đồng, nghĩa vụ còn phải thu bằng 0 đồng, nhưng vẫn thiếu bàn giao K-930B. Đơn/vận đơn thể hiện giao một phần, tài chính đã thu đủ trong phạm vi các dữ kiện đã cho; không quay A về chưa giao.
   - **4.3:** Đó là một sự kiện được gửi lại, không phải hai lần bàn giao hay hai lần thu. Việc có tính là một lần nhận không thành công trong chỉ số dịch vụ phải theo định nghĩa đã duyệt, không theo số bản tin. Không tạo thêm khoản COD từ sự kiện này.
   - **4.4:** Còn cần chứng từ/xác nhận bàn giao từ bên giữ hiện tại sang bên vận chuyển theo phương án đã duyệt và xác nhận nhận ở điểm đích. Chỉ lập kế hoạch chưa đủ để chuyển vị trí thực tế. Khi có từng xác nhận hợp lệ, cập nhật trách nhiệm tương ứng từng chặng; không bỏ qua bên vận chuyển trung gian. Việc tiếp cận kiện do đơn vị có thẩm quyền thực hiện theo quy trình nội bộ, không phải khách hoặc nhân viên hỗ trợ tự can thiệp ngăn.
   - **4.5:** Nêu rõ đã xác nhận khoản thu cho K-930B nên không yêu cầu thanh toán lại; kiện chưa được bàn giao, phương án chuyển điểm đã được duyệt nhưng đang chờ thực hiện, kèm thời điểm cập nhật tiếp theo và đầu mối hỗ trợ. Không khẳng định hàng đã tới điểm mới, vì chưa có bằng chứng nhận tại đích.

</details>

## Câu hỏi tự kiểm tra

1. Tại sao gia hạn thời gian lưu và cấp quyền nhận thay thế phải là hai quyết định riêng?
2. Khi người gọi biết mã vận đơn nhưng không còn kênh nhận mã đã đăng ký, điều kiện nào còn thiếu trước khi gửi mã sang kênh mới?
3. Một tủ có nhiều ngăn bị lỗi có nên dùng một trạng thái giao hàng chung cho mọi kiện liên quan không? Vì sao?
4. Phân biệt thời điểm sự kiện xảy ra với thời điểm hệ thống nhận tin; mốc nào cần kiểm tra khi đánh giá quyền có hiệu lực?
5. Hai sự kiện khác định danh nhưng cùng nội dung có chắc là hai hành động giao nhận độc lập không?
6. Đã có phương án xử lý được duyệt có đồng nghĩa đã đủ điều kiện đóng hồ sơ sự cố không? Nêu căn cứ cần bổ sung.

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra 1–6</summary>

1. **Gia hạn lưu và thay thế quyền khác phạm vi:** một quyết định thay đổi thời gian được giữ hàng, quyết định kia thay đổi quyền nhận. Gộp chúng có thể vô tình hứa giữ hàng lâu hơn hoặc cấp quyền sau khi kiện đã bàn giao thu hồi.
2. **Còn thiếu khôi phục danh tính và xác minh/thay đổi kênh được phê duyệt:** biết dữ liệu trên nhãn không chứng minh quyền nhận. Chưa gửi mã dùng được cho tới khi hoàn tất quy trình và có dấu vết quyết định.
3. **Không:** có thể dùng một hồ sơ sự cố thiết bị chung nhưng phải liên kết kết quả từng kiện. Một số kiện có thể đã giao trước sự cố, một số còn lưu hoặc chưa xác định; cập nhật chung sẽ tạo giao thiếu hoặc giao nhầm trạng thái.
4. **Phải lưu cả hai:** thời điểm xảy ra mô tả lúc hành động nghiệp vụ diễn ra; thời điểm nhận tin giải thích độ trễ. Kiểm tra hiệu lực quyền tại thời điểm xảy ra đã được xác minh, đối chiếu độ tin cậy nguồn và chuỗi bàn giao, không dùng riêng giờ nhận tin để kết luận.
5. **Không chắc:** nguồn có thể tạo định danh mới cho cùng hành động, hoặc thật sự có hai hành động riêng. Cần đối chiếu kiện, phiên, nguồn và bằng chứng, chuyển nghi trùng sang đối soát thay vì tự cộng thêm lần giao hay tiền.
6. **Không:** phê duyệt chỉ chứng minh đã chọn hướng xử lý. Cần bằng chứng kết quả tương ứng như POD hoặc bàn giao phương án thay thế, xử lý các điểm đối soát còn mở và xác nhận trách nhiệm tiếp theo; nếu chỉ chờ với khách thì ghi rõ người sở hữu và hạn cập nhật, không ghi đã giao.

</details>

## Checklist nghiệm thu

- [ ] Mỗi ngoại lệ gắn đúng mã kiện, điểm/tủ/ngăn và ánh xạ tới đơn/vận đơn; không chỉ có một cờ trạng thái cho cả đơn nhiều kiện.
- [ ] Quy tắc tách riêng hạn mã, hạn lưu và mốc bàn giao thu hồi; kiểm thử hết mã không tự sinh trạng thái đã hoàn.
- [ ] Người nhận hoặc người được ủy quyền được xác minh theo quy trình; yêu cầu đổi kênh không chỉ dựa vào thông tin trên nhãn.
- [ ] Điều kiện cấp lại kiểm tra cả phiên cũ, POD, vị trí/trách nhiệm, khả năng phục vụ và COD; có nhánh chặn khi kết quả chưa rõ.
- [ ] Quyền thay thế liên kết quyền cũ, có phạm vi và hạn rõ; kiểm thử yêu cầu đồng thời/lặp lại không tạo quyền song song.
- [ ] Khi mất kết nối, màn hình hiển thị thời điểm dữ liệu gần nhất; chưa xác nhận hiệu lực tại nơi kiểm tra quyền thì không hứa quyền mới sẵn sàng.
- [ ] Nhật ký lưu nguồn, định danh, thời điểm xảy ra và nhận tin; kiểm thử bản gửi trùng không nhân lần giao/khoản thu và bản tin muộn không làm lùi giao hợp lệ.
- [ ] POD đáp ứng chính sách cho đúng kiện/người nhận; xác thực mã, tín hiệu cửa và thanh toán không tự thay thế POD.
- [ ] COD có nghĩa vụ, giao dịch, bảng kê và số chênh lệch riêng theo kiện; giao một phần không thu lại phần đã xác nhận hoặc che lệch bằng sửa số phải thu.
- [ ] Chuyển điểm chỉ thay trách nhiệm/vị trí theo bằng chứng bàn giao từng chặng; có kiểm thử kế hoạch chưa thực hiện không thành “đã tới điểm mới”.
- [ ] Mọi nhánh chờ hoặc tranh chấp có chủ sở hữu, hạn cập nhật và căn cứ đóng; thông báo phân biệt dự kiến, đã duyệt và đã hoàn tất.
- [ ] Nhật ký hỗ trợ không chứa mã nhận còn dùng được hoặc giấy tờ không cần thiết; tiếp cận thiết bị chỉ giao đơn vị được ủy quyền theo quy trình đã duyệt.

## Kết luận

Quy trình tốt không cố giải quyết mọi sự cố bằng một mã nhận mới. Nó xác định đúng người, đúng kiện, đúng quyền, đúng tiền và đúng bên đang chịu trách nhiệm. Hết hạn mã, lỗi tủ và ngăn không mở được phải được xử lý bằng các quyết định khác nhau, nhưng cùng dựa trên nhật ký quét, bằng chứng giao hàng và đối soát COD. Chỉ khôi phục quyền nhận khi các điều kiện đã rõ; mọi phương án thay thế phải để lại chuỗi xác minh, phê duyệt và bàn giao có thể kiểm tra lại.

## Tài liệu tham khảo

1. [DHL Đức – Cổng thông tin chính thức](https://www.dhl.de/)
   - Tra mục trợ giúp Packstation về nhận bưu kiện, mã nhận và sự cố khi nhận; dùng để đối chiếu nhánh hỗ trợ của nhà vận hành, không coi thời hạn của một dịch vụ là quy tắc chung cho mọi tủ.
2. [InPost UK – Cổng thông tin chính thức](https://inpost.co.uk/)
   - Tra mục Help về nhận kiện tại locker, mã nhận và liên hệ hỗ trợ khi không nhận được; tham chiếu cách tách yêu cầu khách khỏi kết quả xử lý được xác nhận.
3. [GS1 – Cổng tiêu chuẩn chính thức](https://www.gs1.org/)
   - Tra tiêu chuẩn EPCIS và Core Business Vocabulary để mô tả sự kiện nhận, lưu, chuyển giao và dữ liệu truy xuất theo kiện/địa điểm/thời gian; đây không phải chính sách cấp lại mã hay quy định COD của một hãng.

Các liên kết dùng trang gốc chính thức để tránh phụ thuộc đường dẫn trợ giúp thay đổi. Khi đặc tả cho một doanh nghiệp cụ thể, phải gắn phiên bản điều kiện dịch vụ, quy trình xác minh và đối soát đang được doanh nghiệp đó phê duyệt; dữ kiện giả định trong bài không thay thế các tài liệu này.
