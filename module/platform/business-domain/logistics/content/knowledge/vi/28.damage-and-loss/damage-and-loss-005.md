# Xử lý kiện rơi khỏi bao, rách nhãn hoặc không xác định được chủ hàng

> **Trọng tâm bài học:** Một kiện nằm ngoài bao chưa đủ để kết luận thất lạc; nhãn rách cũng chưa đủ để kết luận mất danh tính. Quét được mã vận đơn trên vật tìm thấy chưa chứng minh đó là đúng kiện cần giao, nhất là vận đơn nhiều kiện. **Nguyên tắc cốt lõi:** Bảo toàn vật và dấu vết, xác minh quan hệ với hồ sơ trước khi nối mã, rồi kiểm tra thẩm quyền và điều kiện giải phóng. Luôn tách ba câu hỏi: **đang giữ vật gì, vật đó thuộc hồ sơ nào và ai có quyền quyết định bước xử lý tiếp theo**.

## Mục tiêu học tập

- Phân biệt kiện, bao, vận đơn, đơn hàng và lần giao khi ghi nhận một vật rơi khỏi bao hoặc mất nhãn.
- Lập hồ sơ giữ ngoại lệ có mã tạm, vị trí, người giữ và bằng chứng để truy vết qua từng lần bàn giao.
- Thiết kế quy tắc xác minh danh tính, xử lý ứng viên xung đột và kiểm soát quyền in lại nhãn, giải phóng kiện.
- Kiểm chứng nhật ký quét trùng, bản tin đến muộn và đồng bộ ngoại tuyến mà không tăng số vật hay làm lùi trạng thái sai.
- Đối chiếu kết quả giao từng kiện, bằng chứng giao hàng và bảng kê COD để tách tiền chưa thu với tiền đã thu nhưng chưa nộp.
- Viết tiêu chí nghiệm thu cho luồng nhận vật, xác minh, in lại nhãn và bàn giao có xác nhận đầu nhận.

Bài học tập trung vào hàng hóa thông thường trong mạng lưới kho, chia chọn, trung chuyển và giao nhận được phép. Các quy tắc bên dưới là mô hình nghiệp vụ tham khảo để đặc tả hệ thống logistics, không phải chính sách mặc định của mọi doanh nghiệp. Thời hạn xử lý, điều kiện mở kiện, giao một phần và thẩm quyền phê duyệt phải được doanh nghiệp xác nhận trong quy trình áp dụng.

## 1. Xác định đúng đối tượng bị sự cố

| Đối tượng | Ý nghĩa trong xử lý sự cố | Điều không được suy diễn |
|---|---|---|
| Đơn hàng | Thỏa thuận thương mại, có thể gồm nhiều dòng hàng và nhiều kiện | Một kiện bị giữ không làm mọi dòng hàng tự động bị mất |
| Kiện hàng | Đơn vị vật lý được nhận, lưu giữ, quét và bàn giao | Bao ngoài bị hỏng không chứng minh tất cả kiện bên trong hỏng |
| Vận đơn | Hồ sơ dịch vụ vận chuyển; quan hệ với kiện theo mô hình đã thống nhất | Không mặc định một mã vận đơn chỉ có một kiện |
| Bao chứa | Đơn vị gom nhiều kiện để vận chuyển hoặc chia chọn | Quét bao đến không thay thế việc kiểm nhận đủ kiện khi mở bao |
| Lần giao | Một lần thực hiện giao với kết quả và bằng chứng riêng | Kiện đã trở lại kho không tự tạo ra một lần giao mới |
| Hồ sơ sự cố | Nơi tập hợp phát hiện, bằng chứng, việc xác minh và quyết định | Đóng hồ sơ nhận dạng không đồng nghĩa đã đóng khiếu nại hay bồi thường |

Ba tình huống thường gặp có thể chồng lấn nhưng cần được phân biệt:

- **Rơi khỏi bao:** phát hiện kiện bên ngoài bao dự kiến chứa nó. Danh tính có thể vẫn rõ, nhưng chuỗi bàn giao và số lượng trong bao cần đối chiếu.
- **Rách hoặc mất khả năng đọc nhãn:** mã vạch không đọc được, thông tin bị khuyết hoặc nhãn có dấu hiệu gắn nhầm. Có thể đã biết vận đơn nhưng chưa xác định được số thứ tự kiện.
- **Chưa xác định được chủ hàng:** chưa ánh xạ đáng tin cậy vật đang giữ với kiện trong hệ thống và bên có quyền đưa ra chỉ dẫn. Đây là tình trạng chờ xác minh, không phải kết luận hàng vô chủ để tự xử lý.

Ngay cả khi cả ba cùng xuất hiện, hệ thống vẫn cần một đầu mối sự cố liên kết các phát hiện, thay vì tạo nhiều hồ sơ khiến cùng một vật bị đếm thành nhiều kiện.

## 2. Từ phát hiện đến khu vực giữ ngoại lệ

### 2.1. Ghi nhận vật trước, kết luận danh tính sau

Nhân viên phát hiện dừng việc đưa kiện vào luồng chia chọn tự động hoặc chất lên chuyến tiếp theo. Kiện được chuyển vào khu vực giữ ngoại lệ có kiểm soát theo quy trình tại điểm khai thác. Mục tiêu là tránh giao nhầm, tránh bị đưa đi tiếp và giữ nguyên bằng chứng đủ để tra soát.

Thông tin tối thiểu lúc tiếp nhận:

| Nhóm | Dữ liệu cần lưu | Mục đích |
|---|---|---|
| Sự kiện phát hiện | Mã sự cố, người phát hiện, thời điểm phát hiện, thời điểm ghi lên hệ thống | Truy vết kể cả khi thiết bị gửi dữ liệu muộn |
| Vị trí | Điểm khai thác, khu vực cụ thể, vị trí lưu giữ hiện tại | Tìm lại đúng vật và phân biệt nơi phát hiện với nơi đang giữ |
| Vật lý | Số vật thực nhận, bao bì, tình trạng nhãn, dấu hiệu hỏng bên ngoài | Không nhầm hỏng nhãn với hỏng hàng bên trong |
| Liên hệ nghi vấn | Mã bao, chuyến, vận đơn hoặc mảnh mã đọc được, kèm nguồn | Tạo hướng tra cứu, chưa khẳng định ánh xạ |
| Bằng chứng | Ảnh tổng thể, ảnh phần nhãn còn lại, niêm phong và vị trí phát hiện nếu có | Đối chiếu mà không phụ thuộc vào trí nhớ |
| Tiếp nhận | Người giao, người nhận, thời điểm, vị trí đưa vào giữ | Bắt đầu hoặc nối tiếp chuỗi trách nhiệm giữ vật |

Nếu đã nhận dạng chắc chắn kiện, dùng mã kiện hiện hữu và gắn cờ giữ ngoại lệ. Nếu chưa chắc, cấp **mã vật tạm giữ** duy nhất, có thể in nhãn tạm để quản lý nội bộ. Mã này không phải vận đơn mới, không được dùng làm mã giao cho khách và chưa được cộng vào sản lượng nhận hàng thương mại.

Ví dụ, `TG-H02-0917` đại diện cho một vật đang ở ô `NL-04`. Khi xác minh được đó là `K482-02`, hệ thống liên kết hai mã, giữ lịch sử của mã tạm và chấm dứt khả năng sử dụng mã tạm như một vật độc lập. Không xóa lịch sử rồi tạo lại như thể kiện vừa mới được nhận từ người gửi.

### 2.2. Giữ nguyên bằng chứng và giới hạn thao tác

- Chụp thông tin cần thiết trước khi dán nhãn tạm hoặc gia cố bao bì. Nhãn tạm không che mất phần nhãn gốc còn sử dụng được.
- Không bóc bỏ chứng cứ nhận dạng chỉ để máy quét hoạt động thuận tiện hơn. Khi phải che mã gây chia chọn nhầm, lưu ảnh và ghi lại việc che mã theo quy trình.
- Không tự mở kiện để tìm hóa đơn, thông tin khách hoặc hàng hóa bên trong. Nếu quy trình cho phép kiểm tra bên trong trong trường hợp cụ thể, phải có người đủ thẩm quyền, lý do, người chứng kiến và biên bản tương ứng.
- Không công khai ảnh nhãn có thông tin cá nhân lên nhóm mở để hỏi chủ hàng. Chỉ người có nhiệm vụ được truy cập thông tin cần cho tra soát.
- Không giao vật cho người chỉ đọc đúng một cái tên, số điện thoại hoặc mô tả hàng hóa. Những dữ liệu đó có thể đã lộ trên nhãn.

Phát hiện tại một khu vực không tự chứng minh nhân viên hoặc đơn vị tại đó gây ra sự cố. **Trách nhiệm giữ vật hiện tại** phải rõ ngay; **trách nhiệm gây hư hỏng hoặc mất mát** chỉ kết luận khi có căn cứ và thẩm quyền.

## 3. Đối chiếu bao, kiện và chuỗi bàn giao

### 3.1. Chọn đúng bảng kê tại thời điểm đóng bao

Đối chiếu phải dựa vào phiên bản danh sách kiện đã được xác nhận khi đóng bao hoặc điều chỉnh bao hợp lệ. Dùng một danh sách đã bị sửa sau sự cố có thể làm biến mất chênh lệch ban đầu.

Với từng bao, cần phân biệt:

1. Kiện được ghi nhận thuộc bao khi chốt.
2. Kiện thực tế được kiểm nhận tại điểm mở.
3. Kiện còn thiếu, thừa, chưa rõ mã hoặc có tình trạng bất thường.
4. Lần điều chỉnh danh sách, ai thực hiện và ai xác nhận.

Nếu bảng kê ghi 20 kiện nhưng mở bao chỉ đọc được mã của 19 kiện và có một vật chưa rõ danh tính bên cạnh, kết quả chưa phải là “đủ 20 kiện”. Đó là 19 kiện đã nhận dạng, một kiện theo bảng kê chưa được xác nhận và một vật cần xác minh. Sau khi có liên kết hợp lệ mới điều chỉnh kết quả đối chiếu.

Không được bù trừ cơ học “thiếu một, thừa một” giữa hai bao hoặc hai chuyến. Hai vật khác nhau có thể có khối lượng, màu bao bì và kích thước gần giống nhau.

### 3.2. Chuỗi sự kiện giúp khoanh vùng, không tự chứng minh nguyên nhân

Nguồn cần đối chiếu trong phạm vi quyền truy cập gồm:

- Nhật ký nhận kiện, đóng bao, bàn giao, đến điểm và mở bao.
- Bảng kê chuyến, danh sách bao, số niêm phong được ghi nhận khi giao nhận.
- Ảnh kiện hoặc nhãn từ lần nhận trước, biên bản thiếu thừa và ảnh tình trạng bao.
- Nhật ký kiểm đếm thực tế, người giữ kiện qua từng lần giao nhận.
- Bằng chứng giao hàng nếu có nghi vấn kiện đã giao nhưng lại xuất hiện tại kho.

Một bản quét ghi “đã xếp bao” chỉ cho biết hệ thống đã nhận sự kiện đó. Cần biết đây là quét trực tiếp kiện, quét thay theo bao hay cập nhật thủ công. Nếu quét bao mà tự suy ra mọi kiện đã ở trong bao, hệ thống có thể che lấp một kiện chưa từng được chất lên chuyến.

Khoảng trống giữa hai lần bàn giao là hướng điều tra. Nó không đủ để tự động gán lỗi hoặc tự động khấu trừ tiền của một cá nhân. Hồ sơ phải lưu rõ điều đã quan sát, điều suy luận và điều chưa được xác nhận.

## 4. Xác minh danh tính và bên có quyền chỉ dẫn

### 4.1. Tách bằng chứng nhận dạng khỏi dấu hiệu gợi ý

| Dữ kiện | Vai trò hợp lý | Giới hạn |
|---|---|---|
| Mã kiện còn đọc được, khớp hồ sơ gốc và không có mâu thuẫn | Căn cứ nhận dạng mạnh | Vẫn phải kiểm tra dấu hiệu nhãn gắn nhầm hoặc hai vật dùng cùng mã |
| Mã vận đơn và chỉ số kiện còn rõ, khớp ảnh nhận hàng | Có thể xác định một kiện trong vận đơn nhiều kiện | Chỉ có mã vận đơn chưa chắc xác định được từng kiện |
| Ảnh trước đó có đặc điểm bao bì hoặc số niêm phong riêng trùng khớp | Căn cứ đối chứng | Phải truy được nguồn ảnh và thời điểm liên quan |
| Lịch sử bao, tuyến và vị trí phát hiện | Khoanh vùng ứng viên | Vật có thể bị chuyển sai luồng |
| Khối lượng, kích thước, màu bao bì | Hỗ trợ loại trừ hoặc đối chiếu | Không duy nhất; không đủ để tự động gắn vận đơn |
| Tên, địa chỉ hoặc số điện thoại còn một phần | Hướng tra cứu hạn chế | Có thể trùng nhiều hồ sơ và không chứng minh quyền nhận |

BA cần cùng vận hành quy định tổ hợp bằng chứng nào được phép xác minh tự động, tổ hợp nào cần duyệt và mâu thuẫn nào bắt buộc dừng. Không thay quy tắc bằng câu “khớp gần đúng thì nhận”. Nếu dùng điểm tin cậy để xếp thứ tự ứng viên, điểm đó chỉ hỗ trợ tìm kiếm; quyền xác nhận danh tính vẫn phải theo quy tắc đã phê duyệt.

Một quy tắc tham khảo cho ca rách nhãn là: có một tổ hợp định danh duy nhất còn đọc được, có bằng chứng độc lập đối chiếu từ hồ sơ trước đó và không có dấu hiệu xung đột. Với ca chỉ còn màu bao và cân nặng, tiếp tục giữ để xác minh dù hệ thống chỉ tìm thấy một ứng viên.

### 4.2. Xác nhận danh tính không đồng nghĩa chuyển quyền sở hữu

Sau khi ánh xạ đúng kiện, hệ thống tra bên gửi, khách hàng ký hợp đồng hoặc bên được ủy quyền chỉ dẫn theo hồ sơ dịch vụ. Người nhận cuối không mặc nhiên là người được quyền thay địa chỉ, nhận lại kiện tại kho hay chấp thuận tiêu hủy.

Nếu cần liên hệ để bổ sung thông tin, chuyển cho bộ phận được phân quyền, dùng kênh đã xác minh trong hồ sơ. Cần lưu nội dung yêu cầu, người trả lời, căn cứ quyền đại diện và quyết định được phép thực hiện. Không gọi một số điện thoại mới xuất hiện trong lời nhận chủ rồi coi đó là bằng chứng duy nhất.

Các trường hợp phải tiếp tục giữ hoặc chuyển cấp:

- Có từ hai ứng viên hợp lý mà chưa phân biệt được.
- Hai vật cùng mang một mã kiện.
- Mã trên nhãn chỉ tới một vận đơn nhưng ảnh gốc và bao bì cho thấy mâu thuẫn.
- Hồ sơ đã có bằng chứng giao thành công cho chính kiện đó nhưng vật lại được tìm thấy.
- Hai bên đưa ra chỉ dẫn trái nhau hoặc người yêu cầu không chứng minh được thẩm quyền.

Chỉ dẫn thương mại, phê duyệt tài chính và kết luận trách nhiệm là các quyết định khác nhau. Nhân viên xác minh nhãn không nên vì vậy có quyền sửa COD hay duyệt bồi thường.

## 5. Quy tắc trạng thái, dán lại nhãn và đưa kiện về luồng

### 5.1. Không gom mọi ý nghĩa vào một trạng thái duy nhất

Có thể mô hình hóa các chiều trạng thái riêng:

| Chiều quản lý | Ví dụ giá trị | Ý nghĩa |
|---|---|---|
| Nhận dạng | Chưa xác minh, đã xác minh, có xung đột | Mức chắc chắn về quan hệ vật và hồ sơ kiện |
| Giữ ngoại lệ | Đang giữ, đủ điều kiện giải phóng, đã giải phóng | Có được tiếp tục xử lý vận chuyển hay không |
| Tình trạng bên ngoài | Bình thường, rách nhãn, hỏng bao bì, chờ kiểm tra | Không tự kết luận chất lượng hàng bên trong |
| Vị trí và người giữ | Kho, ô lưu, đơn vị hoặc nhân viên đang nhận giữ | Ai phải bàn giao vật tiếp theo |
| Hồ sơ sự cố | Mở, đang tra soát, chờ quyết định, đã giải quyết | Tiến độ xử lý sự cố |

Trạng thái “đã xác minh” không tự bỏ giữ ngoại lệ. Có thể đã biết kiện của ai nhưng bao bì chưa đủ điều kiện vận chuyển hoặc còn chờ xác nhận phương án tiếp tục giao.

Luồng tham khảo:

```mermaid
flowchart TD
    A["Phát hiện vật ngoài bao hoặc nhãn rách"] --> B["Tiếp nhận, cấp mã tạm nếu cần và giữ ngoại lệ"]
    B --> C["Tra soát bảng kê chốt và bằng chứng bàn giao"]
    C --> D{"Đủ căn cứ nhận dạng duy nhất?"}
    D -->|Chưa đủ| E["Giữ nguyên và bổ sung căn cứ"]
    E --> C
    D -->|Có xung đột| F["Giữ nguyên và chuyển cấp xác minh"]
    F --> C
    D -->|Đã xác minh| G["Duyệt ánh xạ và chọn phương án được phép"]
    G --> H["Khôi phục nhãn hoặc gia cố, quét kiểm tra"]
    H --> I{"Đủ điều kiện giải phóng?"}
    I -->|Chưa đủ| J["Tiếp tục giữ, chỉ rõ điều kiện còn thiếu"]
    J --> I
    I -->|Đủ| K["Bàn giao về luồng đã phê duyệt"]
    K --> L["Đầu nhận xác nhận vật và tình trạng"]
    L --> M["Hoàn tất công việc xử lý tương ứng"]
```

Nếu không nhận dạng được sau thời hạn tra soát nội bộ, chuyển sang chờ quyết định theo chính sách được duyệt. Không tự phát sinh địa chỉ hoàn, không tự coi là hàng cho phép bán, tặng hoặc loại bỏ. Quyết định cuối phải có căn cứ áp dụng, người phê duyệt và chứng từ thực hiện.

### 5.2. Điều kiện giải phóng giữ ngoại lệ

Trước khi trả kiện về luồng vận hành, phải xác nhận:

- Vật đang giữ đã được ánh xạ duy nhất tới đúng kiện, hoặc có phương án xử lý riêng được phê duyệt cho vật chưa nhận dạng.
- Mọi xung đột định danh liên quan đã được giải quyết; bằng chứng và người duyệt có thể tra lại.
- Bao bì và nhãn đáp ứng điều kiện vận chuyển theo quy trình; tình trạng hư hỏng còn lại được chuyển thành hồ sơ cần xử lý tiếp, không bị che mất.
- Tuyến tiếp theo, điểm nhận và người có quyền nhận bàn giao được xác định.
- Chỉ dẫn giao, hoàn và số COD sử dụng phiên bản có hiệu lực, không lấy từ mảnh nhãn cũ nếu hồ sơ đã có thay đổi được duyệt.
- Người nhận giữ tiếp theo xác nhận đúng vật và tình trạng. Không đóng công việc chỉ dựa vào thao tác “đã rời ô lưu” của bên giao.

Dán lại nhãn cho cùng một kiện thông thường phải giữ mã kiện và mã vận đơn hiện hữu. Nhật ký in lại cần có lý do, người thực hiện, phiên bản thông tin và kết quả quét kiểm tra. Nếu nghiệp vụ thực sự tách hoặc đóng gói lại thành các kiện mới, phải có quan hệ chuyển đổi từ kiện cũ sang kiện mới, số lượng và lý do; không dùng việc in lại nhãn để âm thầm đổi danh tính.

Quét kiểm tra nhãn mới phải hiển thị đúng hồ sơ và chỉ dẫn có hiệu lực. Mã cũ có khả năng kéo kiện sang một tuyến khác cần được xử lý theo quy trình nhãn của đơn vị, đồng thời bảo toàn ảnh và lịch sử trước khi xử lý. Một sự cố rách nhãn không được làm mất dấu lần nhận hàng, người giữ trước đó hoặc nghĩa vụ đang chờ giải quyết.

## 6. Nhật ký quét mã, cập nhật trùng và làm việc mất kết nối

### 6.1. Dữ liệu sự kiện cần cho đối soát

Một sự kiện tối thiểu cần phân biệt mã sự kiện, loại thao tác, mã vật tạm hoặc mã kiện, mã bao nếu liên quan, điểm và vị trí thao tác, người thao tác, thời điểm thực hiện, thời điểm máy chủ tiếp nhận và tham chiếu bằng chứng. Sự kiện sửa sai cần tham chiếu sự kiện gốc và lý do thay vì ghi đè lịch sử.

Không dùng duy nhất mã kiện làm khóa loại trùng. Cùng một kiện được quét ở đầu nhận, đầu giao và lúc kiểm tra nhãn là các thao tác khác nhau, đều cần giữ lại.

| Tình huống | Quy tắc nghiệp vụ cần đặc tả |
|---|---|
| Thiết bị gửi lại cùng mã sự kiện do không nhận được phản hồi | Tiếp nhận theo nguyên tắc một sự kiện chỉ có một tác động; không tăng số lượng hay sinh thêm sự cố |
| Hai nhân viên cùng ghi nhận một vật chưa có mã | Kiểm tra khả năng trùng theo vị trí và bằng chứng; chỉ hợp nhất khi đã xác minh cùng vật, giữ cả lịch sử |
| Cùng mã kiện nhưng hai vật vật lý khác nhau | Tạo xung đột định danh, không tự gộp hai vật |
| Quét lặp tại cùng điểm nhưng là lần bàn giao thật khác | Giữ lần giao nhận riêng, không xóa vì trùng mã kiện |
| Sự kiện cũ đến sau khi kiện đã được giữ hoặc giải phóng | Ghi thêm lịch sử, kiểm tra tính hợp lệ; không tự hồi quy trạng thái chỉ vì nhận sau |
| Đồng bộ kết quả in nhãn nhưng chưa xác minh danh tính | Không tự bỏ giữ và không cho phép đi tiếp chỉ vì đã in được nhãn |

Hai bản ghi cùng vật có thể phát sinh khi hai thiết bị làm việc ngoại tuyến. Sau đồng bộ, tổng số vật vật lý không được tăng lên. Khi xác minh là cùng một vật, chọn hồ sơ chính, gắn hồ sơ trùng làm tham chiếu và ghi người hợp nhất; không xóa bằng chứng để làm số liệu đẹp hơn.

### 6.2. Ngoại tuyến không có nghĩa được bỏ kiểm soát

Trong lúc mất kết nối, quy trình có thể cho phép lập phiếu tạm và dùng dải mã tạm được cấp trước hoặc cơ chế bảo đảm mã không trùng. Thiết bị phải thể hiện rõ dữ liệu chưa đồng bộ. Số vật trên phiếu phải khớp với số vật thực tế và vị trí đang giữ.

Các quyết định cần đối chiếu hồ sơ trung tâm như xác nhận chủ hàng, thay đổi chỉ dẫn hoặc giải phóng giữ phải chờ xác nhận đủ điều kiện. Nếu doanh nghiệp cho phép quyết định ngoại tuyến trong phạm vi cụ thể, phạm vi và người phê duyệt phải được xác định trước, kèm bước đối soát khi kết nối lại. Không mặc định rằng một bản sao dữ liệu cũ vẫn đủ hiệu lực để giao hàng.

Hệ thống phải giữ cả thời điểm thực hiện và thời điểm nhận bản tin. Đồng hồ thiết bị lệch, sự kiện thiếu bước hoặc hai quyết định đồng thời cần được đưa vào hàng đợi xử lý xung đột. “Bản tin đến sau cùng thắng” không phải quy tắc an toàn cho chuỗi bàn giao kiện.

## 7. Sản phẩm mẫu: thiếu một kiện khi mở bao, tìm thấy vật rách nhãn

### 7.1. Dữ kiện giả định

Đây là dữ liệu học tập, không phải dữ liệu vận hành thực tế. Mạng lưới trong ví dụ cho phép một vận đơn có nhiều kiện và cho phép giao một phần nếu ghi nhận kết quả từng kiện.

- Đơn hàng `DH482`, vận đơn `VD482`, gồm `K482-01`, `K482-02`, `K482-03`.
- Bảng kê đóng bao `B317`, phiên bản chốt số 1, chứa `K482-01` và `K482-02`. `K482-03` đi một luồng khác.
- Lúc 10:10, điểm H02 mở `B317`, kiểm nhận được `K482-01`, chưa thấy `K482-02`. Bao có dấu hiệu hỏng bên ngoài, được chụp ảnh và lập biên bản chênh lệch.
- Lúc 10:14, nhân viên tại khu chia chọn H02 tìm thấy một vật rời có nhãn rách. Mã vạch không quét được, nhưng còn đọc được `VD482`, chỉ số `02/03` và số niêm phong riêng `SL3921`.
- Vật được nhận vào ô `NL-04` với mã `TG-H02-0917`. Ảnh nhận hàng trước đó của `K482-02` trong hồ sơ được phép truy cập thể hiện cùng số niêm phong `SL3921` và đặc điểm bao bì tương ứng.
- Quy trình giả định yêu cầu người tra soát đề xuất và trưởng ca xác nhận ánh xạ khi phải phục hồi nhãn bằng thông tin còn lại.

### 7.2. Cách xử lý có thể kiểm chứng

| Bước | Kết quả phải có | Chưa được kết luận |
|---|---|---|
| Mở bao | Chênh lệch `B317`: một kiện đã kiểm nhận, một kiện chưa xác nhận | Không ghi “đã mất” ngay tại thời điểm 10:10 |
| Nhận vật tạm | Một vật `TG-H02-0917` tại `NL-04`, có người giữ và ảnh | Không cộng thêm một kiện thương mại mới vào `VD482` |
| Tra soát | Tổ hợp `VD482` + `02/03` xác định ứng viên `K482-02`; ảnh niêm phong là đối chứng độc lập | Vị trí gần bao chỉ hỗ trợ, không chứng minh điểm xảy ra lỗi |
| Phê duyệt | Trưởng ca xác nhận ánh xạ, lưu căn cứ và người đề xuất | Không coi việc nhận dạng là kết luận trách nhiệm bồi thường |
| Khôi phục | Liên kết mã tạm với `K482-02`, in lại nhãn và quét kiểm tra đúng hồ sơ | Không xóa sự kiện thiếu kiện tại thời điểm mở bao |
| Bàn giao | Kiện đủ điều kiện được giao sang vị trí vận hành tiếp theo, bên nhận xác nhận | Không tự cập nhật giao thành công cho người nhận cuối |

Sau xác minh, bảng đối chiếu `B317` ghi được rằng kiện thiếu đã được tìm thấy và nhận lại tại H02. Chênh lệch số kiện đang chưa tìm thấy có thể về 0, nhưng lịch sử bao hỏng và sự kiện phát hiện ngoài bao vẫn tồn tại. Công việc xác định nguyên nhân hoặc trách nhiệm, nếu còn mở, có trạng thái riêng.

Nếu vật chỉ còn chữ `VD482` mà không còn chỉ số kiện và không có ảnh hay đặc điểm đối chứng đủ mạnh, chưa được gắn vào `K482-02` chỉ vì đây là kiện duy nhất đang báo thiếu. “Đang thiếu” là một lý do để tìm kiếm, không phải bằng chứng vật được tìm thấy chắc chắn là vật đang thiếu.

### 7.3. Giao một phần và COD không bị thay đổi theo nhãn

Giả định dịch vụ đã phê duyệt giao một phần và phân bổ COD cố định như sau:

| Kiện | COD theo chỉ dẫn | Kết quả tại thời điểm đối soát | Tiền đã thu có chứng từ |
|---|---:|---|---:|
| `K482-01` | 400.000 đồng | Đã giao, có bằng chứng theo kiện | 400.000 đồng |
| `K482-02` | 500.000 đồng | Đang giữ ngoại lệ, chưa giao | 0 đồng |
| `K482-03` | 300.000 đồng | Đã giao trên luồng khác, có bằng chứng theo kiện | 300.000 đồng |
| Tổng | 1.200.000 đồng | Đã giao 2/3 kiện | 700.000 đồng |

Ở thời điểm này, 500.000 đồng là COD dự kiến của kiện chưa giao, không phải tiền mà nhân viên đã thu nhưng chưa nộp. Đơn hàng và vận đơn phải thể hiện giao một phần hoặc kết quả tổng hợp tương ứng, không đánh dấu giao đủ chỉ vì có hai bằng chứng giao hàng.

Nếu bảng kê thu hộ xác nhận đã thu 700.000 đồng nhưng biên nhận nộp tiền mới có 650.000 đồng, chênh lệch chưa đối soát là **50.000 đồng**. Chênh lệch này phải được tra soát theo dòng thu, nộp và chứng từ; không tự quy vào kiện rách nhãn đang giữ, không tự sửa COD của `K482-02` thành 550.000 đồng để bù.

In lại nhãn không làm phát sinh lần thu COD mới. Khi `K482-02` được giải phóng, chỉ dẫn thu có hiệu lực vẫn là 500.000 đồng nếu chưa có thay đổi được phê duyệt. Lần giao tiếp theo chỉ được ghi nhận khi thực sự được tổ chức và có mã lần giao riêng.

### 7.4. Bản tin đến muộn sau khi tìm thấy kiện

Giả sử lúc 10:42, máy chủ mới nhận được bản tin ngoại tuyến của một thao tác lúc 09:58, ghi nhận kiện đang trên chuyến đến H02. Kiện đã được xác minh tại H02 và bàn giao nội bộ lúc 10:36.

Kết quả đúng là giữ sự kiện 09:58 trong lịch sử với thời điểm nhận 10:42, kiểm tra quan hệ với chuyến và không kéo vị trí hiện tại trở lại “đang trên chuyến”. Nếu sự kiện mâu thuẫn với bằng chứng hiện tại, mở việc xử lý xung đột. Nếu cùng bản tin được gửi lại lần nữa, hệ thống không phát sinh thêm một lần bàn giao hay tăng số kiện.

### 7.5. Bộ quy tắc và đầu ra bàn giao hoàn chỉnh

Bộ đầu ra dưới đây chốt ca nhận dạng và trả về luồng ở H02; không giả định đã giao xong `K482-02` cho người nhận cuối hoặc đã đóng việc tìm nguyên nhân.

| Thành phần đầu ra | Giá trị/kết quả của ca mẫu |
|---|---|
| Vật và vị trí trước xử lý | Một vật `TG-H02-0917` ở `NL-04`; phiếu tiếp nhận có người nhận giữ và ảnh nhãn rách |
| Quan hệ được xác minh | `TG-H02-0917` liên kết duy nhất tới `K482-02` thuộc `VD482`, không tạo kiện mới |
| Căn cứ và phê duyệt | `VD482` + `02/03`, đối chứng ảnh niêm phong `SL3921`; lưu người đề xuất và trưởng ca xác nhận |
| Đối chiếu bao | Giữ phiên bản chốt số 1 của `B317` và chênh lệch lúc 10:10; bổ sung kết quả tìm thấy, số kiện chưa tìm thấy về 0 |
| Nhãn và điều kiện đi tiếp | In lại đúng mã `K482-02`, quét ra hồ sơ có hiệu lực; bao bì đạt quy trình, không còn xung đột mở chặn giải phóng |
| Bàn giao tiếp theo | Lần bàn giao nội bộ lúc 10:36 có đầu nhận, vị trí tiếp nhận và xác nhận đúng vật/tình trạng; không phải bằng chứng giao khách |
| Kết quả giao và tiền | `DH482`/`VD482` giao 2/3; COD đã thu 700.000 đồng, đã nộp 650.000 đồng, lệch 50.000 đồng cần đối soát riêng; COD chưa thu của `K482-02` là 500.000 đồng |
| Phần còn mở | Theo dõi nguyên nhân bao hỏng và trách nhiệm nếu chưa kết luận; không ép đóng cùng công việc nhận dạng |

**Ba quyết định thiết kế và lý do:**

1. **Liên kết mã tạm thay vì tạo lại kiện:** giữ được lịch sử tiếp nhận trước khi biết danh tính và không làm tăng sản lượng thương mại hoặc tồn vật lý.
2. **Tách xác minh, giải phóng và bàn giao:** một người đã xác minh nhãn chưa đủ quyền hoặc điều kiện cho kiện đi tiếp; xác nhận đầu nhận mới chứng minh việc chuyển trách nhiệm giữ vật.
3. **Tách kết quả vận chuyển và đối soát tiền:** bằng chứng giao phải theo kiện/lần giao; việc tìm lại kiện không thay đổi khoản đã thu hoặc tự xử lý khoản nộp thiếu.

Các tiêu chí nghiệm thu của bộ quy tắc mẫu:

| Mã | Given: điều kiện đầu | When: thao tác | Then: kết quả phải kiểm chứng |
|---|---|---|---|
| AC-01 | Mã tạm có đủ ba căn cứ nêu trên, không có ứng viên xung đột | Trưởng ca xác nhận đề xuất | Có một quan hệ với `K482-02`, lưu căn cứ/người duyệt; vẫn giữ ngoại lệ đến khi kiểm tra đủ điều kiện |
| AC-02 | Kiện đã xác minh nhưng chưa có xác nhận đầu nhận | Nhân viên in lại nhãn hoặc ghi rời ô | Không tự ghi đã bàn giao xong; yêu cầu tiếp nhận thực tế và trạng thái giữ vẫn theo điều kiện phê duyệt |
| AC-03 | Đã đủ điều kiện và đầu nhận xác nhận lúc 10:36 | Hoàn tất bàn giao nội bộ | Cập nhật vị trí/người giữ mới; giữ nguyên lịch sử tìm thấy ngoài bao và không đánh dấu giao khách |
| AC-04 | Bản tin thao tác 09:58 đến lúc 10:42 rồi được gửi lại cùng mã sự kiện | Đồng bộ hai lần | Lưu một tác động với đủ hai thời điểm; không hồi quy vị trí hiện tại hoặc tăng số lần bàn giao |
| AC-05 | Chỉ còn `VD482`, thiếu chỉ số kiện và đối chứng | Nhân viên chọn `K482-02` vì đang báo thiếu | Chặn xác minh/giải phóng theo quy tắc mẫu, lưu lý do chờ và người tiếp tục tra soát |

## 8. Tiêu chí nghiệm thu theo rủi ro vận hành

Các tiêu chí dưới đây tập trung vào tác động tại kho, giao nhận và đối soát, không phụ thuộc nền tảng kỹ thuật triển khai.

| Tình huống kiểm thử | Điều kiện và thao tác | Kết quả chấp nhận |
|---|---|---|
| Nhận vật chưa rõ mã | Nhận một vật, cấp mã tạm, đưa vào ô giữ | Có đúng một vật, một vị trí hiện tại, người nhận giữ và hồ sơ phát hiện; chưa có vận đơn thương mại mới |
| Rách nhãn nhưng xác minh được | Có tổ hợp định danh và bằng chứng đối chứng hợp lệ | Ánh xạ duy nhất, giữ dấu vết phê duyệt; nhãn in lại quét ra đúng kiện cũ |
| Chỉ có một ứng viên yếu | Chỉ giống màu bao, khối lượng và tuyến | Không tự xác nhận; còn giữ ngoại lệ và có lý do chờ |
| Hai vật dùng cùng mã | Quét cùng mã trên hai vật tại hai ô giữ | Cảnh báo xung đột; không hợp nhất số lượng, không tự giải phóng một trong hai |
| Hai hồ sơ cho cùng vật | Sau đồng bộ xác minh là cùng một vật | Liên kết hồ sơ trùng, bảo toàn bằng chứng; số vật thực tế là một |
| Gửi lại bản tin | Gửi hai lần cùng mã sự kiện nhận giữ | Có một tác động nghiệp vụ; không tăng tồn ngoại lệ hay số sự cố |
| Quét đúng mã ở lần bàn giao khác | Cùng kiện, thao tác và chứng từ giao nhận mới | Ghi nhận lần bàn giao thật, không xóa vì trùng mã kiện |
| Cập nhật sai thứ tự | Bản tin quá khứ đến sau xác nhận hiện tại | Lưu đủ hai thời điểm, không hồi quy mù quáng; có đường xử lý mâu thuẫn |
| Mất kết nối | Lập phiếu nhận tạm rồi đồng bộ lại | Mã không trùng; vật, vị trí và bằng chứng khớp; không lách phê duyệt giải phóng |
| Dán nhãn khi còn xung đột | Người dùng yêu cầu in và đưa đi tiếp | In nhãn nếu được phép không đồng nghĩa được giải phóng; điều kiện chuyển trạng thái vẫn bị kiểm soát |
| Một phần đơn đã giao | Hai trong ba kiện có bằng chứng giao hợp lệ | Chỉ hai kiện được đánh dấu đã giao; kiện giữ không bị giao thành công theo vận đơn tổng |
| Lệch tiền thu hộ | Đã thu 700.000 đồng, chứng từ nộp 650.000 đồng | Theo dõi lệch 50.000 đồng riêng; không cộng khoản này vào COD kiện chưa giao |
| Người không có quyền nhận chủ | Chỉ cung cấp tên hoặc số điện thoại trên nhãn | Không được nhận vật hay đổi chỉ dẫn; chuyển xác minh đúng kênh |
| Hết mốc tra soát | Không tìm đủ căn cứ nhận dạng | Chuyển người có thẩm quyền quyết định; không tự hoàn, giao hoặc xử lý tài sản |

Quyền xem bằng chứng, xác minh danh tính, in lại nhãn, sửa chỉ dẫn, giải phóng giữ và duyệt khoản tiền cần tách rõ. Với thay đổi quan trọng, lưu giá trị trước và sau, lý do, người đề nghị và người duyệt nếu quy trình yêu cầu. Cần kiểm thử cả việc người không có quyền bị chặn, không chỉ đường xử lý thành công.

## 9. Đầu ra nghiệp vụ

Một hồ sơ xử lý có thể bàn giao được phải trả lời được: vật đang ở đâu, ai đang giữ, liên kết tới kiện nào, căn cứ liên kết là gì, có điều gì chưa kết luận và ai phải làm bước tiếp theo. Những đầu ra thường cần đặc tả gồm:

- Phiếu phát hiện và tiếp nhận ngoại lệ, kèm mã vật tạm nếu có.
- Bảng đối chiếu bao theo phiên bản chốt và các chênh lệch có lịch sử.
- Hồ sơ xác minh danh tính, danh sách ứng viên đã loại và lý do quyết định.
- Nhật ký in lại nhãn hoặc chuyển đổi đóng gói, kết quả quét kiểm tra.
- Phiếu bàn giao ra khỏi khu giữ, xác nhận đầu nhận và phương án tiếp tục.
- Liên kết sang công việc khiếu nại, điều tra trách nhiệm hoặc đối soát tiền nếu còn tồn tại, không ép các công việc này đóng cùng lúc.

Báo cáo vận hành nên theo dõi số vật đang giữ theo tuổi tồn, số hồ sơ quá mốc xử lý nội bộ, số ca nhận dạng xung đột và thời gian từ phát hiện đến bàn giao hợp lệ. “Đã in lại nhãn” không phải thước đo thay thế cho “đã đưa đúng kiện về đúng luồng”. Tỷ lệ tìm lại kiện chỉ có ý nghĩa khi quy định rõ tính theo vật, theo sự cố hay theo kiện đã xác minh, tránh một vật có nhiều phiếu làm tăng thành tích.

## Lỗi thường gặp và cách sửa

| # | Biểu hiện/cách làm sai | Nguyên nhân hoặc hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|---|
| 1 | Thấy 11 mã và một vật cạnh bao 12 kiện rồi ghi nhận đủ | Bù trừ số vật với số kiện định danh làm che mất kiện thiếu và có thể nhận nhầm vật của chuyến khác | Giữ 11 kiện xác nhận, một kiện chưa xác nhận và một vật mã tạm; chỉ giảm chênh lệch sau ánh xạ có căn cứ |
| 2 | Chọn ứng viên duy nhất đang báo thiếu từ màu bao/cân nặng | Nhầm dấu hiệu khoanh vùng với bằng chứng nhận dạng, dẫn tới dán nhãn và giao nhầm | Đặt ngưỡng bằng chứng duy nhất + đối chứng độc lập + không mâu thuẫn theo quy trình; thiếu căn cứ thì tiếp tục giữ |
| 3 | In lại nhãn bằng cách tạo vận đơn hoặc kiện mới | Làm đứt chuỗi bàn giao và tăng số lượng, có thể tạo nghĩa vụ COD trùng | In lại mã hiện hữu sau xác minh, lưu lý do/phiên bản; nếu thực sự chia kiện thì ghi quan hệ chuyển đổi được duyệt |
| 4 | Cùng mã kiện thì xóa mọi bản quét sau, hoặc gửi lại bản tin thì tăng tồn | Nhầm định danh vật với định danh sự kiện; mất lần bàn giao thật hoặc đếm đôi vật | Cùng mã sự kiện chỉ có một tác động; mã sự kiện mới cho lần bàn giao thật được lưu riêng và đối chiếu chứng từ |
| 5 | Bản tin nhận giữ đến muộn ghi đè vị trí đã bàn giao | Dùng thứ tự tiếp nhận bản tin như thứ tự nghiệp vụ, khiến kho tìm vật sai ô | Lưu thời điểm thực hiện và tiếp nhận, kiểm tra chuỗi bàn giao; giữ vị trí có căn cứ hiện tại và mở xung đột khi không khớp |
| 6 | Đã xác minh hoặc in nhãn là tự bỏ giữ, kể cả lúc ngoại tuyến | Bỏ qua bao bì, chỉ dẫn hiệu lực và xác nhận đầu nhận, dễ đưa kiện sai luồng | Tách quyền/trạng thái nhận dạng, giữ và bàn giao; thiếu kiểm tra trung tâm thì chờ, trừ ngoại lệ đã được duyệt trước |
| 7 | Cộng 50.000 đồng tiền đã thu chưa nộp vào COD của kiện chưa giao | Gộp hai nghĩa vụ khác nhau làm sai số thu khách và che khoản cần đối soát | Giữ COD kiện chưa giao theo chỉ dẫn; mở dòng lệch thu–nộp gắn chứng từ, không sửa nhãn để bù tiền |

## Bài thực hành

Các bài độc lập, không cộng dồn số liệu hoặc mang kết luận từ bài này sang bài khác. Mọi mốc và quy tắc dưới đây là giả định để luyện đặc tả.

1. **Kiểm đếm và nhận vật:** Bao `B120` chốt 12 kiện; mở bao quét được 11 mã, thiếu `K120-12`. Có một vật nhãn trắng cạnh khu chia chọn, chưa có bằng chứng thuộc bao. Hãy lập bảng số lượng theo ba nhóm (đã xác nhận, kiện chưa xác nhận, vật chưa rõ mã), nêu có được xác nhận đủ bao không và liệt kê tối thiểu sáu dữ liệu phải ghi khi nhận vật.
2. **Hai ứng viên:** Vật `TG-22` giống khối lượng/tuyến của `K220-A` và `K220-B`; A đang báo thiếu, B chưa kiểm nhận. Quy tắc nội bộ đòi hỏi định danh duy nhất, một đối chứng độc lập và không mâu thuẫn. Hãy viết quyết định hiện tại và hai nhánh tiếp theo: chỉ tìm thêm dữ liệu màu bao; hoặc tìm được chỉ số kiện còn đọc được cùng ảnh niêm phong gốc khớp một ứng viên. Đầu ra là bảng điều kiện–quyết định–bằng chứng cần lưu, nêu ai duyệt theo giả định của mình.
3. **Quét trùng và đến muộn:** `K330-01` đã bàn giao từ ô giữ sang khu chia chọn H02 lúc 14:20, đầu nhận xác nhận. Lúc 14:30 máy chủ nhận hai lần cùng mã `EV-330` của thao tác nhận giữ lúc 13:50. Lúc 14:35 có bản tin mới `EV-331` cho lần nhận lại thực tế vào ô `NL-07` lúc 14:33, kèm đầu giao/nhận và phiếu hợp lệ. Hãy lập lịch sử theo thời điểm thực hiện, số tác động của từng mã, vị trí hiện tại sau mỗi đợt nhận và ba tiêu chí nghiệm thu chống xóa nhầm lần nhận thật.
4. **Giao một phần và đối soát:** Vận đơn `VD482` có ba kiện COD lần lượt 400.000, 500.000 và 300.000 đồng, được phê duyệt giao một phần. Kiện 01 và 03 đã giao có bằng chứng theo kiện, thu đủ 700.000 đồng có chứng từ; kiện 02 đang giữ, chưa giao, chưa thu. Biên nhận nộp là 650.000 đồng. Hãy tính kết quả tổng hợp, tiền chưa thu và chênh thu–nộp; viết hai tiêu chí nghiệm thu cho việc in lại nhãn kiện 02 và kết luận có được cộng khoản lệch vào COD kiện này không.
5. **Thiết kế luồng khi chưa tìm ra chủ:** Vật `TG-55` chưa có ứng viên đáng tin sau mốc tra soát nội bộ đã quy định. Kho đang mất kết nối; không có ủy quyền quyết định ngoại tuyến. Một người đưa tên trên nhãn và yêu cầu nhận vật, nhưng chưa chứng minh quyền đại diện. Hãy lập bảng tối thiểu năm bước từ giữ vật đến đồng bộ/chuyển cấp, nêu người giữ, quyền bị chặn và bằng chứng từng bước; viết ba tiêu chí Given–When–Then để ngăn giao nhầm hoặc tự xử lý tài sản.

<details>
<summary>Đáp án gợi ý bài thực hành 1–5</summary>

1. **Bài 1:** Chưa xác nhận đủ: có 11 kiện đã kiểm nhận, một kiện `K120-12` chưa được xác nhận và một vật chưa rõ danh tính. Không cộng vật nhãn trắng vào số kiện khớp bảng kê khi chưa xác minh. Phiếu nhận vật cần ít nhất mã tạm duy nhất, thời điểm/vị trí phát hiện, số vật và tình trạng bao bì/nhãn, ảnh, vị trí giữ hiện tại, người giao/nhận; thêm thời điểm nhập hệ thống nếu ghi muộn. Các nhóm này bảo toàn chênh lệch mà vẫn biết ai giữ vật.
2. **Bài 2:** Hiện tại tiếp tục giữ cả trạng thái chưa xác minh và danh sách hai ứng viên. Có thêm màu bao vẫn chưa đạt quy tắc, vì đó không phải định danh duy nhất. Nếu chỉ số kiện còn lại xác định duy nhất một ứng viên và ảnh niêm phong gốc khớp, có thể đề xuất xác minh khi kiểm tra hết mâu thuẫn. Giả định trưởng ca duyệt sau đề xuất của nhân viên tra soát; lưu dữ liệu gốc, nguồn ảnh, ứng viên đã loại và lý do. A đang thiếu chỉ giúp ưu tiên tìm kiếm, không thay bằng chứng phân biệt A/B.
3. **Bài 3:** Lịch sử là nhận giữ 13:50 → bàn giao sang khu chia chọn H02 đã xác nhận 14:20 → nhận lại tại `NL-07` lúc 14:33 theo `EV-331`. Hai bản `EV-330` chỉ có một tác động, với thời điểm thực hiện 13:50 và nhận máy chủ 14:30; nếu sự kiện đã có trước thì tác động bổ sung bằng 0. Sau 14:30, vị trí vẫn là nơi đầu nhận 14:20 đang giữ, không tự quay về ô cũ. `EV-331` có một tác động riêng vì là lần nhận lại thật; sau khi nhận bản tin 14:35, vị trí là `NL-07`, người giữ theo phiếu mới. Ba tiêu chí: gửi lại EV-330 không tăng tồn; bản tin quá khứ không hồi quy vị trí đã bàn giao; EV-331 hợp lệ không bị loại chỉ vì cùng mã kiện. Nếu thiếu giờ thực hiện hoặc chuỗi chứng từ không khớp thì mở xung đột, không đoán vị trí theo giờ máy chủ.
4. **Bài 4:** Tổng COD chỉ dẫn 1.200.000 đồng; đã giao 2/3, thu 700.000 đồng; COD chưa thu là 500.000 đồng của kiện 02. Thu–nộp lệch 700.000 − 650.000 = 50.000 đồng. Đây là khoản tiền đã thu cần tra soát chứng từ nộp, không phải nghĩa vụ thu mới từ người nhận kiện 02. Tiêu chí thứ nhất: khi in lại nhãn đúng kiện 02, mã kiện và COD còn hiệu lực vẫn là 500.000 đồng nếu không có thay đổi được duyệt, không sinh lần thu mới. Tiêu chí thứ hai: khi chỉ in nhãn hoặc giải phóng nội bộ, hệ thống không tự thêm bằng chứng giao khách, không ghi đã thu 500.000 đồng và vẫn giữ trạng thái giao một phần. Không được cộng khoản lệch vào COD kiện 02 vì sẽ thu sai người và che khoản đối soát cũ.
5. **Bài 5:** Một bảng hợp lệ gồm: (i) kiểm lại một vật tại ô giữ, xác nhận người giữ và phiếu hiện hành; (ii) ghi nhận yêu cầu nhận chủ với dữ liệu cần thiết, không giao vật hay đổi chỉ dẫn vì tên trên nhãn không chứng minh quyền; (iii) ghi hồ sơ đã qua mốc và lý do chưa đủ căn cứ, tiếp tục giữ, không tự hoàn/bán/loại bỏ; (iv) lập phiếu chờ đồng bộ có mã sự kiện không trùng, giờ thực hiện và người chịu trách nhiệm; (v) khi có mạng, đối chiếu hồ sơ trung tâm và chuyển cấp có thẩm quyền theo chính sách, lưu quyết định; chỉ bàn giao nếu quyết định hợp lệ và đầu nhận được xác minh. Ba tiêu chí: Given người yêu cầu chỉ có tên trên nhãn, When yêu cầu nhận, Then chặn bàn giao và giữ dấu vết yêu cầu; Given không có ủy quyền ngoại tuyến, When hết mốc tra soát, Then giữ và tạo việc chuyển cấp chứ không tự xử lý tài sản; Given bản tin phiếu tạm gửi lại, When đồng bộ, Then một tác động, không tăng vật và không tự bỏ giữ. Cách này tách việc hết thời hạn khỏi quyền định đoạt vật.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao “chưa xác định được chủ hàng” không đồng nghĩa với “hàng vô chủ được phép xử lý”?
2. Mã vật tạm giữ khác mã vận đơn và mã kiện đã xác minh ở điểm nào?
3. Tại sao quét bao đến và thiếu một kiện trên bảng kê không đủ chứng minh ai gây mất kiện?
4. Điều gì xảy ra nếu hai vật vật lý cùng mang một mã kiện? Có được dùng quy tắc loại trùng sự kiện để gộp vật không?
5. Vì sao “đã xác minh danh tính”, “đã in nhãn” và “đã giải phóng giữ” phải được phân biệt?
6. Khi một vật tìm thấy mâu thuẫn với bằng chứng đã giao thành công của chính mã kiện đó, có nên xóa bằng chứng giao để khớp tồn kho không? Vì sao?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra 1–6</summary>

1. Đây là tình trạng thiếu căn cứ ánh xạ và xác nhận bên có quyền chỉ dẫn, chưa phải kết luận về quyền sở hữu. Cần tiếp tục giữ hoặc chuyển cấp theo chính sách; hết mốc tra soát không tự trao quyền bán, tặng, hoàn hay loại bỏ.
2. Mã tạm quản lý một vật chưa rõ danh tính trong khu giữ, không tạo dịch vụ vận chuyển hay nghĩa vụ COD. Mã vận đơn là hồ sơ dịch vụ, mã kiện là đơn vị vật lý đã định danh; khi xác minh cần liên kết và giữ lịch sử mã tạm thay vì coi là hai vật.
3. Quét bao có thể là cập nhật đại diện, không phải kiểm từng kiện; bảng kê chỉ xác định chênh lệch so với phiên bản chốt. Kết luận trách nhiệm cần chuỗi giao nhận và bằng chứng liên quan, không chỉ vị trí phát hiện hay khoảng trống nhật ký.
4. Đó là xung đột định danh của hai vật, cần giữ riêng vị trí, người giữ và bằng chứng rồi chuyển xác minh. Loại trùng theo mã sự kiện chỉ ngăn một thao tác có hai tác động; nó không chứng minh hai vật là một.
5. Xác minh trả lời vật thuộc hồ sơ nào, in nhãn phục hồi khả năng đọc, giải phóng cho phép đi tiếp khi đủ điều kiện. Bao bì, chỉ dẫn hoặc quyền duyệt còn thiếu vẫn có thể chặn kiện dù hai bước trước đã xong; bàn giao tiếp còn cần đầu nhận xác nhận.
6. Không. Phải bảo toàn cả bằng chứng giao và vật đang giữ, tạo xung đột để kiểm tra nhãn gắn nhầm, bằng chứng hoặc quan hệ kiện/lần giao. Xóa lịch sử sẽ làm mất căn cứ điều tra và có thể che sai lệch giao hàng/COD; sửa sai cần quyết định hợp lệ liên kết bản ghi gốc.

</details>

## Checklist nghiệm thu

- [ ] Phiếu phát hiện phân biệt đơn hàng, vận đơn, kiện, bao và lần giao; không dùng một mã vận đơn để tự xác nhận mọi kiện.
- [ ] Mỗi vật chưa rõ danh tính có mã tạm duy nhất, số vật, ô giữ, người đang giữ và bằng chứng truy lại được.
- [ ] Bảng kê bao đối chiếu đúng phiên bản chốt; số kiện thiếu và vật chưa nhận dạng không bị bù trừ trước xác minh.
- [ ] Quy tắc xác minh chỉ rõ bằng chứng đủ, dữ kiện chỉ gợi ý, người duyệt và cách xử lý nhiều ứng viên/hai vật cùng mã.
- [ ] In lại nhãn giữ quan hệ với kiện cũ, có lý do/phiên bản và quét kiểm tra đúng hồ sơ; không sinh COD hay sản lượng mới.
- [ ] Gửi lại cùng mã sự kiện cho một tác động; lần bàn giao thật có mã mới không bị xóa chỉ vì cùng mã kiện.
- [ ] Sự kiện đến muộn lưu cả hai thời điểm và không tự ghi đè vị trí đã có xác nhận; có đường xử lý xung đột.
- [ ] Phiếu ngoại tuyến đồng bộ không tăng số vật; thiếu thẩm quyền hoặc chỉ dẫn hiệu lực thì chưa được giải phóng.
- [ ] Giải phóng kiểm tra đủ danh tính, bao bì, chỉ dẫn, quyền phê duyệt và có xác nhận của đầu nhận trước khi hoàn tất bàn giao.
- [ ] Kết quả giao một phần tổng hợp từ từng kiện/lần giao có bằng chứng, không đánh dấu giao đủ theo vận đơn khi còn kiện giữ.
- [ ] COD chưa thu tách riêng tiền đã thu chưa nộp; đối chiếu bảng kê thu hộ/biên nhận và không cộng khoản lệch vào nhãn kiện khác.
- [ ] Hết mốc tra soát hoặc yêu cầu nhận chủ chưa đủ quyền chỉ tạo việc chuyển cấp; dữ liệu nhãn được giới hạn truy cập, không công khai và không tự xử lý tài sản.

## Ghi nhớ

Nguyên tắc xuyên suốt là **bảo toàn vật, bảo toàn dấu vết, xác minh trước khi nối hồ sơ và chỉ giải phóng khi đủ điều kiện**. Sự cố kết thúc tốt không chỉ vì tìm thấy một kiện, mà vì đúng kiện đã được trả về đúng luồng, với trách nhiệm bàn giao và số tiền liên quan vẫn kiểm chứng được.

## Tài liệu tham khảo

Các nguồn chuẩn dưới đây dùng để đối chiếu định danh, nhãn và sự kiện; không thay thế hợp đồng dịch vụ hoặc quy trình quyết định tài sản, COD và phân quyền của doanh nghiệp. Với nguồn dẫn về trang chính thức, tra cứu đúng tên tài liệu và phiên bản doanh nghiệp áp dụng.

1. [GS1 General Specifications](https://www.gs1.org/): Tra cứu quy tắc định danh, khóa GS1 và biểu diễn mã vạch để phân biệt mã nhận dạng với dữ liệu hiển thị; hữu ích khi đặc tả kiểm tra nhãn rách hoặc nhãn in lại.
2. [GS1 Logistic Label Guideline](https://www.gs1.org/): Tra cứu cấu trúc nhãn logistics, SSCC cho đơn vị logistics và việc dùng nhãn trong giao nhận; dùng đối chiếu cách liên kết bao/đơn vị gom với danh sách kiện, không coi quét bao là kiểm nhận mọi kiện.
3. [GS1 EPCIS và Core Business Vocabulary (CBV)](https://www.gs1.org/standards/epcis): Tra cứu mô hình sự kiện quan sát, thời điểm sự kiện, thời điểm ghi nhận, địa điểm và quan hệ gom/tách; hỗ trợ đặc tả truy vết, bản tin đến muộn và đối chiếu chuỗi bàn giao.
