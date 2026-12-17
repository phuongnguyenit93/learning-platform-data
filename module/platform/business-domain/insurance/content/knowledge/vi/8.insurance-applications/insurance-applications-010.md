# Tình huống sửa tờ khai sau khi đã gửi sang bộ phận thẩm định

> Một tờ khai đã gửi là bằng chứng về thông tin được cung cấp tại một thời điểm, không còn là bản nháp để sửa đè. Khi nhận thông tin điều chỉnh, hệ thống phải nối được phiên bản cũ, nội dung sửa, người xác nhận và kết quả thẩm định lại, đồng thời ngăn phát hành từ một bộ dữ liệu đã không còn phù hợp.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân loại đính chính sai sót, bổ sung bằng chứng, khai báo sự việc mới và thay đổi nhu cầu bảo hiểm mà không đánh đồng chúng.
- Xác định đúng bên mua bảo hiểm, người được bảo hiểm, người thụ hưởng và người hỗ trợ khi tiếp nhận đề nghị sửa tờ khai.
- Mô hình hóa yêu cầu sửa, phiên bản tờ khai, bộ chứng từ, xác nhận và lần thẩm định thành các đối tượng có liên kết rõ ràng.
- Thiết kế điều kiện tiếp nhận, kiểm tra ảnh hưởng và bàn giao lại cho thẩm định, kể cả khi hồ sơ đang chờ phát hành.
- Viết tiêu chí nghiệm thu cho phiên bản lỗi thời, gửi trùng, sửa đồng thời và kết quả thẩm định đến muộn.
- Truy vết từ tờ khai đã sửa tới hợp đồng được phát hành, nhưng không dùng bản sửa mới để tự thay đổi quyền lợi của sự kiện đã xảy ra.

## 1. Bối cảnh: nút lưu không giải quyết được việc sửa một lời khai

Trong hồ sơ tham gia bảo hiểm, khách hàng có thể phát hiện thông tin chưa chính xác sau khi đã gửi tờ khai. Bộ phận tiếp nhận cũng có thể thấy tài liệu mới không khớp với dữ liệu đã chuyển sang thẩm định. Yêu cầu nghe có vẻ đơn giản: mở lại màn hình, sửa và gửi tiếp. Tuy nhiên, ở thời điểm đó có thể đã tồn tại:

- Một bản tờ khai đã được các chủ thể liên quan xác nhận.
- Một tập tài liệu đã chuyển cho người thẩm định.
- Một công việc thẩm định đang xử lý trên phiên bản cũ.
- Một quyết định đã ban hành nhưng chưa gửi cho khách hàng.
- Một bảng phí hoặc điều kiện đang chờ khách hàng chấp thuận.
- Một lệnh phát hành đã xếp hàng.

Nếu chỉ sửa giá trị hiện tại, người thẩm định có thể tưởng mình đã xem thông tin mới trong khi quyết định thực tế dựa trên bản cũ. Ngược lại, nếu cứ có đề nghị sửa là xóa toàn bộ kết quả cũ, hệ thống mất dấu lịch sử và có thể làm lại những kiểm tra không bị ảnh hưởng.

Bài này tập trung vào phân tích nghiệp vụ sửa tờ khai **sau khi đã gửi nhưng trước khi hợp đồng mới được phát hành**. Liên kết sang quản lý hợp đồng và giải quyết quyền lợi chỉ nhằm bảo toàn truy vết. Đây không phải hướng dẫn chẩn đoán sức khỏe, quyết định nhận bảo hiểm hoặc kết luận một khách hàng vi phạm nghĩa vụ pháp lý.

Các tên, sản phẩm, mã hồ sơ, thời gian, ngưỡng và số tiền trong tình huống dưới đây đều là dữ liệu giả lập. Quy trình phê duyệt, biểu mẫu, người phải xác nhận và điều kiện phát hành phải được đối chiếu với sản phẩm, pháp luật và quy định nội bộ thực tế.

## 2. Phân biệt bốn loại thay đổi trước khi thiết kế luồng

### 2.1 Đính chính thông tin đã sai ngay tại lần gửi trước

Ví dụ: tờ khai ghi nghề nghiệp của người được bảo hiểm là công việc văn phòng, nhưng mô tả đúng tại ngày ký phải là giám sát tại công trường. Đề nghị sửa cho biết **bản cũ không phản ánh đúng dữ kiện tại thời điểm đã khai**.

Hệ thống cần giữ cả giá trị cũ, giá trị đề nghị, lý do và mốc dữ kiện được nói tới. Không được đổi ngày xác nhận của bản cũ thành ngày mới rồi coi như chưa từng có sai sót. Cũng không được tự gắn nhãn gian lận chỉ vì có chênh lệch; việc đánh giá nguyên nhân, mức độ ảnh hưởng và hậu quả thuộc thẩm quyền phù hợp.

### 2.2 Bổ sung bằng chứng cho nội dung chưa thay đổi

Ví dụ: người được bảo hiểm đã khai một đợt điều trị, sau đó bổ sung bản sao chứng từ theo yêu cầu. Nếu câu trả lời và dữ kiện không đổi, đây có thể là **một lần bổ sung tài liệu**, không nhất thiết là phiên bản câu trả lời mới.

Cần chỉ rõ tài liệu bổ sung cho câu hỏi, sự việc và yêu cầu nào. Tài liệu đến sau vẫn có thể làm người thẩm định cần xem lại đánh giá; không suy ra “không sửa ô nhập” đồng nghĩa “không có ảnh hưởng nghiệp vụ”.

### 2.3 Khai báo sự việc mới phát sinh sau lần xác nhận trước

Ví dụ: sau khi gửi hồ sơ, người được bảo hiểm thay đổi công việc. Đây là dữ kiện có mốc phát sinh mới, khác với sửa thông tin vốn đã sai.

Phải hỏi rõ thời điểm sự việc, thời điểm khách hàng biết, thời điểm thông báo và phạm vi câu hỏi của biểu mẫu. Một thay đổi xảy ra sau ngày ký không tự chứng minh lời khai tại ngày ký là sai. Nghĩa vụ cập nhật và cách đánh giá trong khoảng chờ giao kết cần được xác định theo tài liệu áp dụng, không tự suy rộng từ quy tắc thay đổi rủi ro của hợp đồng đang thực hiện.

### 2.4 Thay đổi lựa chọn bảo hiểm

Ví dụ: bên mua đề nghị tăng số tiền bảo hiểm, thêm sản phẩm bán cùng hoặc đổi định kỳ đóng phí trong khi hồ sơ đang thẩm định. Đó là **yêu cầu thay đổi phương án**, có thể đi kèm câu hỏi hoặc bằng chứng mới, chứ không phải đơn thuần sửa thông tin thực tế.

Cần nối sang báo giá hoặc bảng minh họa tương ứng. Không biến thao tác nhập số tiền mong muốn thành quyết định chấp thuận nhận bảo hiểm hoặc thành phạm vi đã có hiệu lực.

| Câu hỏi phân loại | Đính chính | Bổ sung chứng từ | Sự việc mới | Đổi phương án |
|---|---|---|---|---|
| Dữ kiện cũ có bị khẳng định là sai không? | Có thể có | Không nhất thiết | Không nhất thiết | Không phải bản chất |
| Có mốc sự việc cần lưu không? | Mốc mà dữ kiện đúng đáng lẽ áp dụng | Mốc chứng từ và sự việc được chứng minh | Mốc phát sinh mới đặc biệt quan trọng | Mốc khách hàng yêu cầu và mốc áp dụng nếu được chấp thuận |
| Có thể cần thẩm định xem lại không? | Có | Có | Có | Có |
| Chắc chắn tạo hợp đồng mới hoặc quyền lợi mới? | Không | Không | Không | Không |
| Bằng chứng chính cần liên kết | Giá trị trước/sau, lý do, xác nhận | Chứng từ, yêu cầu bổ sung, kết quả kiểm tra | Diễn biến, ngày phát sinh, ngày biết và thông báo | Phương án, mức phí, điều kiện và chấp thuận tương ứng |

Việc phân loại có thể có nhiều nhãn. Một yêu cầu vừa sửa mô tả nghề nghiệp đã nhập sai, vừa bổ sung tài liệu nghề nghiệp và xin tăng số tiền bảo hiểm phải được tách thành các hạng mục có thể đánh giá riêng, không nhét hết vào một ô “ghi chú”.

## 3. Đúng người đề nghị, đúng người xác nhận, đúng thẩm quyền xử lý

### 3.1 Vai trò trong hồ sơ

| Vai trò | Điều cần phân biệt khi sửa tờ khai |
|---|---|
| Bên mua bảo hiểm | Người hoặc tổ chức đề nghị giao kết và đóng phí; có thể đề nghị đổi phương án nhưng không mặc nhiên thay người khác xác nhận mọi thông tin cá nhân |
| Người được bảo hiểm | Chủ thể có sức khỏe, tính mạng, tài sản hoặc lợi ích được xem xét; các nội dung khai báo liên quan cần được xác nhận theo biểu mẫu và quy tắc áp dụng |
| Người thụ hưởng | Chủ thể được chỉ định nhận quyền lợi trong phạm vi áp dụng; chỉ có tên trong hồ sơ không tự tạo quyền sửa tờ khai sức khỏe hoặc đổi phương án |
| Tư vấn viên hoặc người hỗ trợ | Có thể hỗ trợ nhập, thu nhận và chuyển hồ sơ trong phạm vi được phép; người nhập không nhất thiết là người khai hoặc người chấp thuận |
| Người thẩm định | Đánh giá thông tin, yêu cầu bổ sung và quyết định theo phân quyền; cần biết chính xác phiên bản đã xem |
| Bộ phận phát hành | Kiểm tra bộ dữ liệu đủ điều kiện phát hành; không tự diễn giải một bản sửa chưa được xem xét thành quyết định nhận bảo hiểm |

Không gộp các vai trò vào trường `customerId`. Một người có thể giữ nhiều vai trò, nhưng từng hành động vẫn cần gắn với tư cách cụ thể tại thời điểm thực hiện.

### 3.2 Ba bằng chứng không được đánh đồng

1. **Bằng chứng người gửi đã được nhận diện:** hệ thống biết tài khoản hoặc người nộp là ai.
2. **Bằng chứng người đó có quyền thực hiện yêu cầu:** người gửi được phép đề nghị hoặc đại diện cho đúng nội dung.
3. **Bằng chứng xác nhận nội dung:** người phải xác nhận đã được trình bày và xác nhận đúng phiên bản thay đổi.

Đăng nhập thành công không thay thế cả ba lớp. Một mã xác thực cũng không tự chứng minh người dùng đã chấp thuận toàn bộ bộ hồ sơ nếu màn hình chỉ hiển thị xác nhận việc nộp tài liệu.

Trong triển khai thật, BA cần lập ma trận nội dung và xác nhận. Ví dụ, thay đổi lựa chọn đóng phí, đính chính khai báo sức khỏe và điều chỉnh người thụ hưởng không được mặc định cùng một bộ người ký. Trường hợp người chưa thành niên, đại diện tổ chức hoặc ủy quyền cần nhánh riêng được pháp chế và chủ quy trình xác nhận; bài này không tự đặt quy tắc đại diện cho các trường hợp đó.

## 4. Từ một nút sửa thành chuỗi bằng chứng có phiên bản

### 4.1 Các đối tượng nghiệp vụ tối thiểu

| Đối tượng | Chức năng | Liên kết quan trọng |
|---|---|---|
| Hồ sơ tham gia | Gốc liên kết của nhu cầu tham gia đang xử lý | Bên mua, các đối tượng, sản phẩm, lần gửi |
| Phiên bản tờ khai | Ảnh chụp bộ câu trả lời tại một lần xác nhận và gửi | Mã biểu mẫu, phiên bản câu hỏi, người khai, thời điểm |
| Yêu cầu sửa | Đề nghị thay đổi có lý do và trạng thái riêng | Phiên bản nền, hạng mục thay đổi, người gửi |
| Hạng mục thay đổi | Một nội dung cụ thể được đề nghị sửa hoặc bổ sung | Câu hỏi, chủ thể, giá trị trước/sau, mốc dữ kiện |
| Bộ chứng từ | Tập tài liệu được đóng gói cho một lần xử lý | Tài liệu, nguồn, mục đích, kết quả kiểm tra |
| Xác nhận nội dung | Bằng chứng xác nhận đúng bộ nội dung | Người, vai trò, nội dung hiển thị, phiên bản và phương thức |
| Lần thẩm định | Công việc đánh giá một bộ dữ liệu xác định | Phiên bản tờ khai, bộ chứng từ, phạm vi xem lại |
| Quyết định thẩm định | Kết quả được ban hành theo thẩm quyền | Lần thẩm định, điều kiện, phí, giới hạn, ngoại lệ |
| Chấp thuận phương án | Việc khách hàng đồng ý với nội dung được đề xuất | Đúng quyết định, bảng phí, điều kiện và thời hạn liên quan |
| Gói phát hành | Bộ dữ liệu đã khóa để tạo hợp đồng | Các phiên bản nguồn và kết quả kiểm tra cuối |

Một hồ sơ có thể có nhiều lần thẩm định nhưng vẫn là cùng một hồ sơ tham gia. Một tài liệu có thể được dùng trong nhiều đánh giá mà không cần nhân bản nội dung; cần phân biệt tài liệu gốc với từng lần liên kết sử dụng.

### 4.2 Không dùng một trường trạng thái cho mọi thứ

Nếu hồ sơ chỉ có `Đang thẩm định`, người dùng không biết bản sửa đã tới đâu. Nên tách tối thiểu:

- **Tờ khai:** đã gửi, phiên bản bị thay thế, hoặc phiên bản hiện đang được xem xét.
- **Yêu cầu sửa:** nháp, đã nộp, cần bổ sung, đã kiểm tra, đã chuyển xem xét, đã xử lý, rút yêu cầu hoặc không chấp nhận xử lý.
- **Thẩm định:** chưa bắt đầu, đang xử lý, chờ bổ sung, cần xem lại, đã có quyết định.
- **Phát hành:** chưa đủ điều kiện, đang tạm giữ, đủ điều kiện, đã phát hành hoặc thất bại cần xử lý.

Các tên này là gợi ý thiết kế cho tình huống, không phải bộ mã bắt buộc toàn ngành. Điều quan trọng là không gọi yêu cầu sửa “đã hoàn tất” chỉ vì đã tải tệp lên, trong khi tác động tới quyết định cũ chưa được giải quyết.

### 4.3 Các mốc thời gian mang ý nghĩa khác nhau

```text
occurredAt        Khi sự việc được khai đã xảy ra hoặc bắt đầu
knownAt           Khi chủ thể cho biết đã biết sự việc
confirmedAt       Khi người có trách nhiệm xác nhận nội dung
submittedAt       Khi yêu cầu được gửi đi
receivedAt        Khi hệ thống có thẩm quyền tiếp nhận ghi nhận nhận được
reviewedAt        Khi việc xem xét được hoàn thành
acceptedAt        Khi khách hàng chấp thuận phương án tương ứng, nếu cần
contractEffective Thời điểm bảo hiểm có hiệu lực theo hồ sơ/hợp đồng được chấp thuận
```

Không buộc mọi loại thông tin phải có đủ cả tám mốc. Nhưng không thay một mốc bằng mốc khác chỉ để làm đủ dữ liệu. Đính chính ngày điều trị phải có thể diễn tả “sự việc xảy ra trước, nay mới bổ sung chính xác”, mà không làm lùi thời điểm hệ thống nhận yêu cầu.

## 5. Ví dụ hoàn chỉnh: bản sửa đến khi người thẩm định đang xử lý

### 5.1 Dữ kiện ban đầu

Doanh nghiệp bảo hiểm giả lập **An Tín** đang xử lý hồ sơ `APP-810` cho sản phẩm sức khỏe mẫu `SK-27`. Mọi điều kiện ở đây chỉ là giả định học tập, không phải mô tả sản phẩm đang bán.

| Thành phần | Dữ kiện giả lập |
|---|---|
| Bên mua bảo hiểm | Chị Hạnh, có mã chủ thể `P-101` |
| Người được bảo hiểm | Anh Quang, chồng chị Hạnh, mã `P-202`, là người trưởng thành |
| Người thụ hưởng được khai | Chị Hạnh; tư cách này không làm thay quyền xác nhận thông tin của anh Quang |
| Người hỗ trợ | Tư vấn viên Dũng, mã `AG-19` |
| Hồ sơ | `APP-810`, chỉ một hồ sơ tham gia đang xử lý trong tình huống |
| Tờ khai lần đầu | `D-810/v1`, sử dụng bộ câu hỏi giả lập `Q-SK27/01` |
| Lần thẩm định ban đầu | `UW-810/01`, dữ liệu đầu vào là `D-810/v1` và bộ tài liệu `M-810/01` |
| Lựa chọn khách hàng | Quyền lợi nội trú, hạn mức năm dự kiến 120.000.000 đồng, khấu trừ mẫu 2.000.000 đồng mỗi sự kiện đủ điều kiện |
| Ngày bảo hiểm dự kiến | 12/01/2027, chưa phải xác nhận đã có hiệu lực |

Giả định quy trình cho bài thực hành:

- Anh Quang xác nhận nội dung sức khỏe và nghề nghiệp của mình; chị Hạnh xác nhận yêu cầu tham gia và phương án liên quan với tư cách bên mua. Tư vấn viên không xác nhận thay.
- Bất kỳ sửa đổi sức khỏe hoặc nghề nghiệp đang mở nào cũng phải được thẩm định phân loại ảnh hưởng trước phát hành.
- Việc nhận đề nghị sửa đặt chốt tạm giữ phát hành theo quy tắc mẫu. Không đợi người thẩm định đọc tệp mới đặt chốt.
- Quyết định có thể giữ nguyên hoặc thay đổi sau xem xét; hệ thống không tự chọn mức phí hoặc loại trừ.
- Nếu có điều kiện hoặc phí mới cần khách hàng chấp thuận, phải trình đúng nội dung mới theo quy trình, không kế thừa chấp thuận của phương án cũ.

### 5.2 Các sự kiện xảy ra

| Thời điểm, UTC+07:00 | Sự kiện | Trạng thái và bằng chứng cần có |
|---|---|---|
| 05/01/2027 09:00 | Các chủ thể cần thiết xác nhận rồi gửi `D-810/v1` | Lưu bản gửi, mã nội dung và người xác nhận, không còn sửa đè v1 |
| 05/01 09:05 | Tiếp nhận giao `UW-810/01` cho người thẩm định | Đầu vào được khóa là v1 và `M-810/01` |
| 06/01 14:10 | Anh Quang phát hiện câu trả lời nghề nghiệp chưa đúng tại ngày ký | Ghi nhận là đề nghị đính chính, chưa kết luận nguyên nhân pháp lý |
| 06/01 14:20 | Chị Hạnh và anh Quang nhờ tư vấn viên gửi đề nghị sửa | Tạo `CR-810/01` tham chiếu v1; người hỗ trợ không trở thành người xác nhận |
| 06/01 14:22 | Hệ thống tiếp nhận yêu cầu và đặt chốt tạm giữ phát hành | Có biên nhận; thông báo cho đầu mối thẩm định; không coi là sửa đã được chấp thuận |
| 06/01 15:00 | Anh Quang cung cấp diễn giải và chứng từ; người cần thiết xác nhận bộ nội dung mới | Đóng gói `D-810/v2`, `M-810/02`, liên kết `CR-810/01` |
| 06/01 15:15 | Người thẩm định xác nhận cần xem lại phạm vi nghề nghiệp và tài liệu sức khỏe | Mở `UW-810/02`; quyết định từ lần 01 không được tự dùng để phát hành |
| 07/01 10:00 | Hoàn tất xem xét trên v2 với kết quả giả lập cần phương án phí mới | Ban hành `DEC-810/02`, ghi rõ đầu vào, điều kiện và người phê duyệt |
| 07/01 14:00 | Trình phương án mới cho các chủ thể theo quy trình | Lưu đúng bản nội dung được trình, không chỉ một dấu đồng ý chung |
| 08/01 09:00 | Nhận chấp thuận hợp lệ, không còn yêu cầu mở khác | Gỡ chốt thuộc `CR-810/01` sau kiểm tra; các chốt khác nếu có vẫn giữ |
| 12/01 | Phát hành và bảo hiểm bắt đầu theo bộ hồ sơ giả lập đã đủ điều kiện | Gói phát hành liên kết v2, quyết định 02 và bằng chứng chấp thuận tương ứng |

Các thời điểm trên dùng để kiểm thử thứ tự nghiệp vụ. Bài không đặt thời hạn thẩm định hoặc cam kết thời gian xử lý cho doanh nghiệp thực tế.

### 5.3 Bảng so sánh thay đổi

| Mục | V1 đã gửi | Nội dung đề nghị | Loại thay đổi | Việc cần xử lý |
|---|---|---|---|---|
| Nghề nghiệp của anh Quang | Nhân viên văn phòng, không làm việc tại công trường | Giám sát lắp đặt, có hiện diện tại công trường theo lịch làm việc | Đính chính dữ kiện có trước ngày gửi | Xác minh mô tả thực tế và chuyển thẩm định đánh giá; không tự suy ra phân nhóm nghề |
| Câu hỏi sức khỏe giả lập | Đã khai có một lần điều trị nhưng chưa đủ chi tiết ngày tháng | Bổ sung đúng ngày và tài liệu của cùng đợt điều trị | Làm rõ dữ kiện và bổ sung chứng từ | Liên kết cùng sự việc, giữ lịch sử trước/sau và nguồn; không tự tạo đợt điều trị thứ hai |
| Số điện thoại liên hệ của chị Hạnh | Số cũ, vẫn tồn tại trong ảnh chụp v1 | Số mới đề nghị dùng nhận thông báo | Điều chỉnh liên hệ | Kiểm tra theo quy trình liên hệ; không chuyển xác nhận sức khỏe của anh Quang sang tài khoản chị Hạnh |
| Hạn mức đề nghị | 120.000.000 đồng/năm | Không yêu cầu đổi | Không thay đổi lựa chọn | Không tự nâng hoặc hạ quyền lợi chỉ vì tạo v2 |

Bảng này là công cụ nhận diện phạm vi. Nó không thay thế quyết định thẩm định hoặc kết luận về nghĩa vụ khai báo.

### 5.4 Kết quả giả lập sau xem xét

Người có thẩm quyền trong tình huống quyết định tiếp tục xem xét nhận bảo hiểm với cùng hạn mức và khấu trừ đã chọn, nhưng phát hành một phương án phí mới. Các con số sau được cung cấp sẵn để luyện truy vết, **không phải cách tính phụ phí nghề nghiệp hoặc sức khỏe**:

| Thành phần | Phương án trước sửa | Phương án sau xem xét v2 |
|---|---|---|
| Mã phương án | `OFFER-810/01` | `OFFER-810/02` |
| Phí một năm giả lập | 8.400.000 đồng | 9.600.000 đồng |
| Hạn mức nội trú năm | 120.000.000 đồng | 120.000.000 đồng |
| Khấu trừ mẫu | 2.000.000 đồng/sự kiện đủ điều kiện | Không đổi |
| Nguồn tờ khai | V1 | V2 |
| Nguồn quyết định | Chỉ được dùng nếu còn phù hợp và đủ điều kiện | `DEC-810/02` |
| Xác nhận được phép kế thừa? | Không dùng xác nhận v1 làm bằng chứng đã đọc v2 | Cần bằng chứng xác nhận v2 và chấp thuận phương án 02 theo quy trình |

Chênh lệch phí là `9.600.000 − 8.400.000 = 1.200.000 đồng/năm`. Tỷ lệ chênh so với mức trước là khoảng `14,29%`. Đó chỉ là phép so sánh hai phương án đã được cung cấp, không phải quy luật tăng phí khi sửa tờ khai.

Giả sử hệ thống thu phí đã ghi nhận 8.400.000 đồng vào đúng hồ sơ, chưa hoàn hoặc điều chuyển và không có khoản khác. Khi phương án 02 đã được chấp thuận, phần còn phải đối soát thu trong bài là 1.200.000 đồng. Không tạo giao dịch thu mới 9.600.000 đồng mà bỏ qua khoản đã nhận; cũng không coi “đã đóng phí theo phương án 01” là đủ điều kiện cho phương án 02.

### 5.5 Bản bàn giao đã điền cho tình huống

| Trường bàn giao | Giá trị giả lập đã xác định |
|---|---|
| Mã bàn giao | `HANDOFF-810/02` |
| Yêu cầu làm căn cứ | `CR-810/01`, ba hạng mục sửa trong mục 5.3 |
| Bản cũ được bảo toàn | `D-810/v1` và `M-810/01` |
| Bộ đầu vào mới | `D-810/v2`, `M-810/02`, đúng chủ thể và bộ câu hỏi `Q-SK27/01` |
| Bằng chứng xác nhận | `CONF-810-Q/02` cho phần khai của anh Quang; `CONF-810-H/02` cho phần của chị Hạnh theo quy trình mẫu |
| Kết quả xem xét | `DEC-810/02`, phát sinh `OFFER-810/02` |
| Chấp thuận khách hàng | `ACCEPT-810/02`, liên kết đúng phương án 02 và bộ điều kiện được trình |
| Điều kiện phí | Đối soát tổng cần nhận 9.600.000 đồng; kiểm tra khoản 8.400.000 đồng cũ và 1.200.000 đồng bổ sung |
| Điều kiện đóng yêu cầu sửa | Các hạng mục được xử lý, không thiếu xác nhận; việc xem lại quyết định cũ được ghi nhận; không có bản sửa mới chưa giải quyết |
| Điều kiện phát hành cuối | Tất cả chốt đã được giải quyết bởi đúng chủ sở hữu, bộ dữ liệu phát hành còn là phiên bản hợp lệ tại thời điểm thực hiện |
| Kết quả phát hành trong kịch bản | Hợp đồng `POL-810/01`, bảo hiểm có hiệu lực 12/01/2027 theo giả định đã đủ điều kiện |

“Không còn yêu cầu mở” phải là kết quả kiểm tra, không phải một câu tư vấn viên tự nhập. Nếu bản sửa khác đến trước lúc phát hành thật sự, bàn giao này phải được kiểm tra lại.

### 5.6 Ba quyết định thiết kế và lý do

**Giữ bất biến bản đã gửi.** V1 chứng minh hồ sơ mà người thẩm định lần đầu đã xem. V2 là bản mới có liên kết thay thế cho mục đích xử lý hiện tại, không xóa v1 khỏi lịch sử.

**Tách xác nhận tờ khai khỏi chấp thuận phương án.** Người khai có thể đã xác nhận thông tin mới nhưng chưa đồng ý mức phí 9.600.000 đồng. Ngược lại, đồng ý mức phí không tự chứng minh đã xác nhận đúng toàn bộ lời khai liên quan.

**Chốt phát hành gắn với nguyên nhân.** Chốt của `CR-810/01` chỉ được gỡ sau khi yêu cầu đó đủ điều kiện. Nếu còn chốt phí hoặc yêu cầu sửa khác, lệnh gỡ một chốt không được mở toàn bộ hồ sơ.

### 5.7 Nhánh ngoại lệ và kết quả kiểm tra cuối

Bản bàn giao `HANDOFF-810/02` phải dùng được cả khi đường đi thuận lợi không xảy ra. Những biến thể sau độc lập với kết quả phát hành thành công ngày 12/01; không coi chúng đồng thời đã xảy ra:

| Biến thể kiểm thử | Kết quả cần ghi nhận | Điều kiện đi tiếp |
|---|---|---|
| Anh Quang chưa xác nhận v2 nhưng chị Hạnh đã chấp thuận mức phí mới | Nội dung khai còn thiếu xác nhận; chấp thuận phương án không bù cho thiếu hụt đó | Hoàn thiện đúng xác nhận và chuyển thẩm định trên bộ đầu vào hợp lệ |
| `DEC-810/01` trả về sau khi mở lần xem xét 02 | Lưu kết quả dưới đầu vào v1, không thay `DEC-810/02` hoặc tự gỡ chốt | Người có thẩm quyền xem xét v2 và ban hành hoặc xác nhận kết quả phù hợp |
| Mới xác nhận có 8.400.000 đồng, chưa xác minh khoản bổ sung | Ghi còn 1.200.000 đồng phải đối soát; không tự sinh biên nhận thu | Có kết quả đối soát đúng phương án 02 và đáp ứng điều kiện phí mẫu |
| Một bản sửa mới được nhận trước khi tác vụ phát hành hoàn tất | Kiểm tra lại phiên bản và chốt; không dùng kết quả đủ điều kiện đã hết phù hợp | Giải quyết bản sửa mới rồi tái kiểm tra; không tạo thêm hợp đồng khi thử lại |

Trong đường đi thành công, ngày 12/01 đã được **giả định đủ điều kiện**. Riêng dấu chấp thuận ngày 08/01 hoặc phép trừ phí không chứng minh tiền bổ sung thực tế đã nhận. Khi nghiệm thu, cần đối chiếu kết quả kiểm tra phiên bản, từng chốt và đối soát phí của gói phát hành; nếu thiếu bằng chứng thì kết quả phải là chờ xử lý, không tự điền “đã thu đủ” vào bản bàn giao.

## 6. Luồng xử lý nghiệp vụ được đề xuất

```mermaid
flowchart TD
    A["Nhận đề nghị sửa sau khi gửi"] --> B["Kiểm tra hồ sơ gốc và giai đoạn xử lý"]
    B --> C{"Đã phát hành hoặc đã giao kết cần luồng khác?"}
    C -->|Có| D["Chuyển quy trình phù hợp và giữ dấu tiếp nhận"]
    C -->|Chưa| E["Tạo yêu cầu sửa trên phiên bản nền"]
    E --> F["Kiểm tra chủ thể, thẩm quyền và nội dung"]
    F --> G{"Đủ dữ kiện và xác nhận cần thiết?"}
    G -->|Chưa| H["Yêu cầu bổ sung, giữ chốt phù hợp"]
    H --> F
    G -->|Đủ| I["Đóng gói đầu vào mới và đánh giá ảnh hưởng"]
    I --> J["Thẩm định xem lại hoặc ghi nhận không đổi có căn cứ"]
    J --> K["Hoàn tất điều kiện và chấp thuận phương án nếu cần"]
    K --> L["Kiểm tra phiên bản cuối, các chốt và lệnh đang chờ"]
    L --> M["Phát hành từ bộ dữ liệu đã khóa hợp lệ"]
```

### 6.1 Tiếp nhận không có nghĩa chấp thuận

Biên nhận nên thể hiện mã yêu cầu, hồ sơ gốc, thời điểm nhận và trạng thái đang xử lý. Thông điệp không nên viết “Thông tin đã được thay đổi thành công” nếu mới tải tệp hoặc tạo yêu cầu.

Thông báo tốt hơn cho tình huống là: “Đã nhận yêu cầu CR-810/01 cho hồ sơ APP-810. Nội dung đang được kiểm tra và xem xét. Việc tiếp nhận chưa phải chấp thuận điều kiện bảo hiểm hoặc xác nhận bảo hiểm đã có hiệu lực.”

Đây là mẫu câu sản phẩm giả lập, không phải hướng dẫn gửi thông báo thực tế trong bài học.

### 6.2 Xác nhận phạm vi cần xem lại

Thẩm định cần trả lời rõ:

- Nội dung nào ảnh hưởng hoặc có thể ảnh hưởng việc đánh giá rủi ro?
- Kết quả nào của lần trước vẫn dùng được và căn cứ là gì?
- Nội dung nào cần tài liệu hoặc xác nhận thêm?
- Có thay đổi phạm vi, điều kiện, phí hoặc yêu cầu khám/xác minh không?
- Có cần điều chỉnh quyết định, hay giữ nguyên sau khi đã xem xét thông tin mới?
- Gói nào được phép dùng để phát hành sau khi hoàn tất?

Không ép mọi sửa nhỏ thành thẩm định toàn bộ; cũng không cho phép hệ thống tự coi một thay đổi là “nhỏ” chỉ dựa trên độ dài chuỗi ký tự hoặc một danh sách trường chưa được chủ nghiệp vụ phê duyệt.

### 6.3 Yêu cầu bị rút không làm dữ kiện đã biết biến mất

Anh Quang có thể đề nghị rút `CR-810/01`. Khi đó cần xử lý trạng thái yêu cầu và ghi lý do, nhưng không tự xóa tài liệu đã nhận hoặc giả vờ doanh nghiệp chưa biết nội dung có thể ảnh hưởng rủi ro.

Theo quy trình mẫu, thẩm định phải quyết định cách xử lý dữ kiện đã tiếp nhận. Chỉ khi các bên có thẩm quyền xác nhận điều kiện phù hợp mới được xem xét mở lại phát hành. BA cần phân biệt quyền rút một đề nghị với khả năng xóa hiệu lực nghiệp vụ của thông tin đã cung cấp.

## 7. Ma trận xử lý theo giai đoạn của hồ sơ

| Giai đoạn khi nhận sửa | Rủi ro chính | Phản ứng cần đặc tả |
|---|---|---|
| Đã gửi, chưa phân công thẩm định | Đơn vị thẩm định lấy nhầm bộ cũ | Lưu v1, hoàn thiện bộ mới, phân công đúng đầu vào và dấu chốt |
| Người thẩm định đang xem v1 | Màn hình và quyết định không cùng nguồn | Thông báo rõ có bản sửa; yêu cầu xác nhận đã nhận phạm vi mới trước khi hoàn tất |
| Đã có quyết định nhưng chưa trình khách hàng | Gửi điều kiện cũ sau khi dữ kiện thay đổi | Tạm giữ phát hành/trình phương án theo quy tắc; thẩm định xác định việc giữ nguyên hoặc thay thế quyết định |
| Đã có chấp thuận phương án cũ | Kế thừa đồng ý sang nội dung khác | Đánh giá ảnh hưởng, trình lại nội dung cần chấp thuận theo quy trình; giữ bằng chứng cũ đúng phạm vi |
| Đã xếp lệnh phát hành | Hàng đợi thực hiện lệnh từ phiên bản cũ | Kiểm tra phiên bản và chốt tại thời điểm thực thi, không chỉ lúc xếp lệnh |
| Hệ thống báo đã phát hành | Vô tình sửa hồ sơ trước phát hành để thay hợp đồng | Chuyển luồng điều chỉnh/sai sót sau phát hành, liên kết nguồn; không sửa đè gói đã phát hành |
| Chưa rõ có giao kết hoặc có hiệu lực hay chưa | Suy luận sai từ tên trạng thái hệ thống | Đối chiếu bằng chứng giao kết, điều kiện và thời điểm áp dụng; chuyển người có thẩm quyền xác định |

Trong thực tế, thời điểm giao kết, phát hành và bắt đầu bảo hiểm không luôn đồng nhất. Vì vậy, điều kiện rẽ nhánh phải dựa trên ý nghĩa nghiệp vụ đã thống nhất, không chỉ một cờ kỹ thuật `issued=true`.

## 8. Bổ sung, trùng lặp và sửa đồng thời

### 8.1 Hai kênh gửi cùng một nội dung

Giả sử `CR-810/01` được anh Quang gửi trên cổng khách hàng và tư vấn viên đồng thời nộp cùng bản tài liệu qua quầy. Hệ thống có thể có hai biên nhận nhưng chưa chắc có hai yêu cầu thay đổi độc lập.

Cần so sánh đúng hồ sơ, chủ thể, nội dung, phiên bản nền và phạm vi. Dấu vân tay tệp giống nhau là một tín hiệu, không phải bằng chứng duy nhất cho ý định nghiệp vụ. Hai tài liệu giống tệp nhưng được dùng cho hai người khác nhau không được tự gộp; hai tệp khác nhau có thể vẫn mô tả cùng một đợt điều trị.

Kết quả phân giải có thể là liên kết bổ sung vào cùng yêu cầu, xác định gửi lại, hoặc duy trì hai yêu cầu khác phạm vi. Phải lưu dấu nguồn tiếp nhận và lý do xử lý, không xóa âm thầm một kênh.

### 8.2 Hai bản sửa có cùng phiên bản nền

Ví dụ, `CR-A` và `CR-B` đều được tạo trên v1. CR-A sửa nghề nghiệp; CR-B sửa cùng câu trả lời nghề nghiệp nhưng khác nội dung. Nếu CR-A tạo v2 trước, không được lấy toàn bộ ảnh chụp v1 của CR-B ghi đè v2.

Cách xử lý cần có:

1. Phát hiện phiên bản nền đã không còn là bản hiện tại dùng để xử lý.
2. Hiển thị khác biệt và nội dung xung đột cho người có thẩm quyền, không tự chọn bản đến sau.
3. Xác định hạng mục nào có thể kết hợp, hạng mục nào cần khách hàng làm rõ.
4. Đóng gói bản kết quả mới và xác nhận lại đúng phần cần xác nhận theo quy trình.
5. Liên kết kết quả về cả hai yêu cầu để không bỏ sót một yêu cầu đang mở.

Không phải mọi trường hợp đều cần dựng v3. Nếu một yêu cầu chưa hoàn tất hoặc bị xác định gửi trùng, phiên bản xử lý có thể không tăng. Số phiên bản phải phản ánh bản nội dung đã được chốt, không phải số lần người dùng bấm lưu.

### 8.3 Quyết định thẩm định đến muộn

`DEC-OLD` trả về từ lần thẩm định v1 sau khi v2 đã được tiếp nhận. Quyết định vẫn phải được lưu với đầu vào v1. Nó không được tự trở thành quyết định mới nhất đủ điều kiện phát hành chỉ vì thời điểm nhận kết quả muộn hơn.

Một quy tắc nghiệp vụ quan trọng là: **mới nhất theo thời gian nhận không đồng nghĩa phù hợp với bộ dữ liệu đang được xét**. Cần có liên kết đầu vào và điều kiện áp dụng, cùng xử lý riêng nếu người thẩm định xác nhận quyết định giữ nguyên sau khi đã xem v2.

### 8.4 Phát hành và bản sửa chạy gần nhau

Ở thời điểm kiểm tra ban đầu, hồ sơ đủ điều kiện trên v1. Trước khi tác vụ phát hành thực thi, hệ thống nhận bản sửa thuộc nhóm phải giữ phát hành. Nếu chỉ kiểm tra một lần lúc xếp hàng, hợp đồng có thể được tạo từ dữ liệu không còn phù hợp.

Đặc tả cần yêu cầu kiểm tra cuối việc phát hành theo cùng bộ phiên bản và trạng thái chốt. Nếu có thay đổi, dừng tác vụ với lý do rõ ràng, bảo toàn lệnh cũ và không tạo hai hợp đồng khi chạy lại. Cơ chế kỹ thuật do thiết kế hệ thống lựa chọn; BA phải diễn đạt được kết quả nguyên tử mong muốn: hoặc phát hành đúng bộ dữ liệu hợp lệ, hoặc không phát hành, chứ không để kết quả nửa cũ nửa mới.

## 9. Dữ liệu kiểm soát và quyền xem thông tin

Màn hình cho người tiếp nhận nên có đủ thông tin để hướng đúng yêu cầu, nhưng không mặc định hiển thị toàn bộ chi tiết y tế cho mọi người có quyền xem tiến độ.

| Nhóm dữ liệu | Mục đích | Điểm kiểm soát |
|---|---|---|
| Hồ sơ, đối tượng, phiên bản nền | Chọn đúng nơi sửa | Không chỉ tìm theo số điện thoại hoặc tên gần giống |
| Nội dung trước/sau, mã câu hỏi và phiên bản biểu mẫu | So sánh và xác nhận | Không tái sử dụng mã câu hỏi có ý nghĩa đã đổi mà không lưu phiên bản |
| Mốc sự việc và mốc tiếp nhận | Phân biệt đính chính với sự việc mới | Không lùi ngày nhận hoặc tự giả định ngày không có dữ liệu |
| Lý do sửa và nguồn yêu cầu | Giải thích đường đi nghiệp vụ | Không biến ghi chú hỗ trợ thành lời khai của khách hàng |
| Bộ tài liệu và kết quả kiểm tra | Chứng minh nội dung được xem xét | Có trạng thái chưa kiểm tra, không rõ, không phù hợp; không chỉ có có/không |
| Người khai, người nộp, người xác nhận | Kiểm chứng tư cách và trách nhiệm | Lưu riêng; một người có thể xuất hiện ở nhiều vai trò |
| Phạm vi xem lại và quyết định | Xác định đầu ra thẩm định nào còn dùng | Không chọn chỉ bằng thời điểm cập nhật cuối |
| Chốt và người chịu trách nhiệm | Ngăn phát hành khi chưa đủ điều kiện | Gỡ đúng nguyên nhân, không xóa toàn bộ chốt hồ sơ |
| Đối soát phí và phương án | Không thu trùng hoặc phát hành sai phí | Gắn với giao dịch thực tế, hoàn/điều chuyển nếu có |
| Gói phát hành và lịch sử hợp đồng | Truy nguyên sau này | Bản sửa hồ sơ tham gia không sửa ngược hợp đồng đã phát hành |

Dữ liệu sức khỏe nên được phân quyền theo nhiệm vụ, hiển thị tối thiểu cần thiết và có dấu truy cập phù hợp. Lịch sử bất biến phục vụ truy vết không có nghĩa mọi người đều được xem mọi phiên bản, hoặc dữ liệu được giữ vô thời hạn bất chấp chính sách lưu trữ hợp lệ. Cần thống nhất việc bảo vệ, lưu trữ và xử lý yêu cầu liên quan dữ liệu cá nhân với bộ phận chuyên trách.

## 10. Nối sang hợp đồng và hạn mức mà không sửa lại quá khứ

### 10.1 Nguồn gốc tờ khai khác với nguồn xác định quyền lợi

Khi cần giải thích hợp đồng được phát hành từ đâu, có thể truy ngược:

```text
POL-810/01
  -> gói phát hành đã khóa
  -> OFFER-810/02 và ACCEPT-810/02
  -> DEC-810/02, UW-810/02
  -> D-810/v2 và M-810/02
  -> CR-810/01
  -> D-810/v1 cùng lịch sử đính chính
```

Khi giải quyết một sự kiện, không chỉ lấy tờ khai mới nhất rồi đọc số tiền đề nghị trong đó. Phải xác định hợp đồng hoặc phần sửa đổi hợp đồng có hiệu lực tại ngày xảy ra sự kiện, đối tượng, quyền lợi, phạm vi, loại trừ, khấu trừ, giới hạn và mức còn có thể chi trả. Việc đánh giá ảnh hưởng của khai báo tới quyền lợi là bước có thẩm quyền và căn cứ riêng, không phải suy luận tự động từ chữ “đính chính”.

### 10.2 Ví dụ độc lập về biên hiệu lực và hạn mức chung

Sau phát hành, giả sử `POL-810/01` có giới hạn năm 120.000.000 đồng. Một điều chỉnh khác về sau đã được chấp thuận, tạo `END-810/01` nâng giới hạn lên 180.000.000 đồng **từ 15/02/2027**; mọi điều kiện áp dụng đã được xác định trong kịch bản. Sự kiện C xảy ra ngày 10/02/2027, nên trong ví dụ này vẫn dùng giới hạn 120.000.000 đồng, không dùng mức 180.000.000 đồng chỉ vì hồ sơ yêu cầu chi trả được nộp sau ngày 15/02.

Đối với riêng sự kiện C và cùng nhóm hạn mức đang xét, dữ kiện độc lập được cho như sau:

- Chi phí đủ điều kiện trước khấu trừ: 45.000.000 đồng.
- Khấu trừ một lần cho sự kiện C: 2.000.000 đồng; chưa áp dụng trước đó cho C.
- Không có đồng chi trả hoặc giới hạn phụ trong ví dụ này.
- Các sự kiện khác đã chi trả 70.000.000 đồng trong cùng năm và nhóm hạn mức.
- Một hồ sơ khác đang được giữ chỗ 20.000.000 đồng theo quy tắc mẫu, chưa chi trả.
- Sự kiện C chưa có khoản giữ chỗ hoặc chi trả nào; chỉ đang tính số có thể phân bổ mới.

```text
Nhu cầu C sau khấu trừ = 45.000.000 − 2.000.000 = 43.000.000 đồng
Khả dụng để phân bổ mới = 120.000.000 − 70.000.000 − 20.000.000
                       = 30.000.000 đồng
Phân bổ tối đa mới cho C = min(43.000.000, 30.000.000)
                        = 30.000.000 đồng
```

Đây là minh họa **phân bổ theo quy tắc giữ chỗ giả lập**, không khẳng định 30.000.000 đồng đã được phê duyệt thanh toán hoặc phần vượt hạn mức luôn được xử lý giống nhau ở mọi sản phẩm. Nếu khoản giữ chỗ của hồ sơ khác được giải phóng, phải xem xét lại theo trình tự và điều kiện thực tế.

Nếu C được nộp lại qua kênh khác, phải nhận diện cùng yêu cầu và không tạo thêm một khoản phân bổ 30.000.000 đồng. Nếu C bổ sung chứng từ, trước hết cập nhật bằng chứng hoặc đánh giá chênh lệch của cùng hồ sơ; không khấu trừ thêm chỉ vì có lần nộp mới. Nếu hai yêu cầu khác cùng xin sử dụng 30.000.000 đồng còn lại, cần kiểm soát cập nhật đồng thời để tổng cam kết không vượt hạn mức. Khi chuyển một khoản giữ chỗ sang đã trả, phải đồng thời thay thế phần giữ chỗ tương ứng, không trừ cả hai lần.

Ví dụ này không được cộng chung với phép so sánh phí ở mục 5.4. Phí tham gia, hạn mức, dự phòng giữ chỗ và số chi trả là những đại lượng khác nhau.

## 11. Quy tắc nghiệp vụ và tiêu chí nghiệm thu mẫu

Các tiêu chí dưới đây áp dụng cho quy trình giả lập APP-810; cần hiệu chỉnh khi triển khai sản phẩm thật.

| Mã | Given — dữ kiện | When — hành động | Then — kết quả cần quan sát |
|---|---|---|---|
| AC-01 | V1 đã được xác nhận và gửi | Người tiếp nhận nhập đề nghị sửa | V1 không bị ghi đè; có yêu cầu sửa tham chiếu v1 và nội dung trước/sau |
| AC-02 | Tư vấn viên chỉ có quyền hỗ trợ nộp | Tư vấn viên gửi thay đổi nghề nghiệp của anh Quang | Lưu người nộp đúng tư cách, không tạo xác nhận của anh Quang hoặc chị Hạnh từ hành động hỗ trợ |
| AC-03 | Yêu cầu sửa sức khỏe/nghề nghiệp đã được tiếp nhận và còn mở | Tác vụ phát hành kiểm tra điều kiện | Tác vụ bị giữ theo quy tắc mẫu, có mã yêu cầu và nguyên nhân; không thông báo đã phát hành |
| AC-04 | Người thẩm định lần 01 chỉ xử lý v1 | Quyết định lần 01 trả về sau lúc nhận v2 | Quyết định được lưu dưới v1, không tự giải phóng chốt của v2 |
| AC-05 | V2 đã được xác nhận nhưng phương án phí 02 chưa được chấp thuận | Người dùng yêu cầu tiếp tục phát hành | Hệ thống nêu điều kiện chấp thuận còn thiếu, không sử dụng đồng ý cho phương án 01 thay thế |
| AC-06 | Hai đề nghị khác nội dung cùng dựa trên v1 và chạm cùng câu hỏi | Đề nghị thứ hai được xử lý sau khi đã có v2 | Hiển thị xung đột và yêu cầu xử lý, không ghi đè toàn bộ v2 bằng dữ liệu v1 |
| AC-07 | Hai biên nhận đã được xác định cùng một yêu cầu sửa | Người xử lý xác nhận gửi trùng | Liên kết nguồn về yêu cầu hợp lệ, không mở thẩm định hoặc thu phí trùng chỉ vì hai kênh |
| AC-08 | Đã xếp lệnh phát hành nhưng chưa thực thi | Bản sửa thuộc diện giữ phát hành đến trước kiểm tra cuối | Lệnh không tạo hợp đồng từ bộ cũ; có kết quả dừng hoặc chuyển xử lý rõ ràng |
| AC-09 | Yêu cầu sửa đã hoàn tất, còn chốt đối soát phí | Người xử lý đóng CR-810/01 | Chỉ chốt của yêu cầu sửa được gỡ; chốt phí vẫn ngăn phát hành |
| AC-10 | Một hợp đồng đã phát hành và có hiệu lực theo gói đã khóa | Người dùng đề nghị “sửa lại tờ khai trước phát hành” | Yêu cầu được định tuyến sang quy trình phù hợp, không thay nội dung gói phát hành đã dùng |

Tiêu chí cần có dữ liệu kiểm thử đối chứng. Ví dụ, AC-04 phải chứng minh cả hai điều: quyết định cũ vẫn tồn tại trong lịch sử, và nó không trở thành đầu ra đủ điều kiện cho v2 khi chưa được xem xét. Chỉ kiểm tra “có thông báo bản sửa” là chưa đủ.

## 12. Lỗi thường gặp và cách sửa

| Lỗi | Hậu quả | Cách sửa |
|---|---|---|
| Mở khóa v1 và sửa trực tiếp | Không chứng minh được người thẩm định đã thấy gì | Giữ bản gửi, tạo yêu cầu sửa và bộ nội dung mới có liên kết |
| Gọi mọi thay đổi là bổ sung giấy tờ | Mất khác biệt giữa lời khai sửa và bằng chứng thêm | Phân loại từng hạng mục, lưu mốc sự việc và giá trị trước/sau |
| Xem lỗi nhập liệu là gian lận đã xác định | Kết luận vượt thẩm quyền, sai bản chất vụ việc | Ghi nhận chênh lệch trung tính, chuyển đánh giá có căn cứ |
| Cho bên mua xác nhận thay mọi dữ kiện của người được bảo hiểm | Bằng chứng xác nhận không đúng chủ thể | Lập ma trận nội dung, người xác nhận và đại diện theo quy trình áp dụng |
| Dùng OTP nộp tệp làm chấp thuận điều kiện mới | Không có bằng chứng người dùng đã đọc nội dung cần đồng ý | Liên kết mục đích, nội dung hiển thị và phiên bản của từng xác nhận |
| Cứ có v2 thì xóa quyết định v1 | Mất lịch sử, không giải thích được đường đi | Lưu quyết định theo đầu vào; ghi trạng thái áp dụng và kết quả xem lại |
| Chọn quyết định đến sau cùng | Quyết định v1 trả chậm lấn quyết định hoặc luồng v2 | Chọn theo liên kết đầu vào và phạm vi áp dụng, không theo mỗi thời gian nhận |
| Đóng yêu cầu sửa là tự mở phát hành | Bỏ qua phí, chấp thuận hoặc yêu cầu khác | Quản lý chốt theo nguyên nhân, kiểm tra tổng điều kiện tại phát hành |
| Nhận hai kênh thì tạo hai lần thẩm định | Làm việc trùng và thông báo mâu thuẫn | Phân giải ý định, chủ thể, nội dung; lưu cả nguồn biên nhận |
| Bản sửa đến sau ghi đè toàn bộ dữ liệu hiện tại | Làm mất thay đổi đã được xử lý ở bản trước | So sánh phiên bản nền và xung đột ở cấp nội dung |
| Chỉ kiểm tra đủ điều kiện lúc xếp hàng | Phát hành bộ cũ khi bản sửa đã đến | Kiểm tra cuối gắn phiên bản và chốt; chạy lại không tạo trùng |
| Dùng hạn mức mới cho mọi hồ sơ nộp sau | Thay đổi quyền lợi ngược về sự kiện trước hiệu lực | Chọn hợp đồng/điều chỉnh có hiệu lực tại ngày sự kiện và đúng quyền lợi |

## 13. Bài thực hành

Mỗi bài dưới đây là một tình huống độc lập, không cộng dồn số liệu hoặc trạng thái giữa các bài.

### Bài 1 — Phân loại sửa gì, bổ sung gì

**Dữ kiện:** Hồ sơ `APP-A` đã gửi tờ khai `DA/v1` ngày 03/03/2027. Ngày 04/03, người được bảo hiểm trưởng thành gửi ba nội dung: số tháng của đợt điều trị cũ đã gõ nhầm; một chứng từ bổ sung cho chính đợt điều trị đã khai; thông báo vừa bắt đầu công việc mới ngày 04/03. Chưa có quyết định thẩm định. Không có dữ kiện nào chứng minh cố ý che giấu.

**Yêu cầu:** Lập bảng ba dòng gồm loại thay đổi, mốc phải lưu, bằng chứng cần liên kết và việc không được tự kết luận.

<details>
<summary>Gợi ý đối chiếu bài 1</summary>

- Sửa tháng điều trị là đính chính dữ kiện cũ: lưu giá trị trước/sau, ngày sự việc chính xác được đề nghị, lý do, người xác nhận và ngày nhận đính chính. Không lùi ngày tiếp nhận về ngày điều trị.
- Chứng từ cho cùng đợt đã khai là bổ sung bằng chứng: liên kết đúng sự việc và yêu cầu bổ sung nếu có, kiểm tra tài liệu; không tự tạo thêm một đợt điều trị chỉ vì có tệp mới.
- Công việc bắt đầu 04/03 là sự việc mới sau lần gửi: lưu mốc bắt đầu, mốc biết và thông báo khi cần, rồi đánh giá theo quy trình áp dụng; không suy ra nghề nghiệp đã khai ngày 03/03 vốn sai.
- Cả ba đều có thể cần thẩm định xem xét. Không tự chẩn đoán, tự tính phụ phí, tự từ chối hoặc gắn nhãn gian lận.

</details>

### Bài 2 — Ai nộp, ai xác nhận

**Dữ kiện:** Chị Mai là bên mua, anh Nam là người được bảo hiểm, chị Mai đồng thời là người thụ hưởng. Hai người đều trưởng thành; trong bài không có ủy quyền hay đại diện đặc biệt. Tư vấn viên có quyền hỗ trợ nhập và nộp, không có quyền ký thay. Quy trình mẫu yêu cầu anh Nam xác nhận nội dung sức khỏe của mình; chị Mai xác nhận phương án tham gia và điều kiện phí. Tư vấn viên đã nộp đề nghị sửa sức khỏe từ tài khoản hỗ trợ, chị Mai đã đồng ý tăng phí, anh Nam chưa xác nhận nội dung sửa.

**Yêu cầu:** Xác định những bằng chứng đã có, bằng chứng còn thiếu và trạng thái phù hợp trước khi chuyển bộ nội dung xác nhận hoàn chỉnh cho thẩm định.

<details>
<summary>Gợi ý đối chiếu bài 2</summary>

Có bằng chứng nộp của tư vấn viên đúng vai trò hỗ trợ và bằng chứng chị Mai đồng ý phương án nếu nội dung đồng ý đã liên kết đúng bản phí. Chưa có bằng chứng anh Nam xác nhận phần khai sức khỏe sửa. Không dùng tư cách bên mua hoặc người thụ hưởng của chị Mai thay phần xác nhận này.

Yêu cầu sửa có thể ở trạng thái đã nhận, chờ hoàn thiện xác nhận theo quy trình. Thông tin đã biết vẫn cần được chuyển đúng đầu mối để quản lý rủi ro và chốt phát hành; không giả vờ yêu cầu chưa tồn tại chỉ vì chưa đủ xác nhận. Khi anh Nam xác nhận, phải chỉ rõ phiên bản nội dung; nếu sửa tiếp sau xác nhận thì đánh giá lại phạm vi phải xác nhận, không dùng dấu cũ bao phủ mọi nội dung mới.

</details>

### Bài 3 — Quyết định cũ trả về muộn

**Dữ kiện:** `UW-B/01` nhận tờ khai v1 lúc 09:00. Yêu cầu sửa nghề nghiệp được tiếp nhận lúc 10:00 và đặt chốt phát hành theo quy tắc mẫu. Tờ khai v2 hoàn thiện xác nhận lúc 11:00. Lúc 11:05, hệ thống nhận quyết định chấp thuận chuẩn `DEC-B/01` chỉ liên kết v1. Người thẩm định chưa xem v2. Chưa có hợp đồng được phát hành.

**Yêu cầu:** Viết ba tiêu chí Given–When–Then chứng minh quyết định cũ được lưu đúng, chốt không bị mở nhầm và v2 được xử lý tiếp. Không tự chọn kết quả thẩm định v2.

<details>
<summary>Gợi ý đối chiếu bài 3</summary>

1. Given đầu vào của `DEC-B/01` là v1; When nhận quyết định lúc 11:05; Then lưu quyết định dưới `UW-B/01` và v1, giữ đủ dấu thời gian, không đổi nguồn thành v2.
2. Given yêu cầu sửa v2 vẫn mở và thuộc diện giữ phát hành; When bộ phận phát hành đánh giá `DEC-B/01`; Then không coi quyết định đó tự giải quyết bản sửa hoặc tự gỡ chốt, dù nó đến muộn hơn v2.
3. Given v2 đã đủ xác nhận nhưng chưa được xem xét; When bàn giao thẩm định; Then đầu vào thể hiện v2, bộ chứng từ và khác biệt với v1, có nhiệm vụ xem lại hoặc xác nhận giữ nguyên theo thẩm quyền. Kết quả có thể khác hoặc giống trước, nhưng không được giả định trước khi xem xét.

</details>

### Bài 4 — Hai đề nghị và một hàng đợi phát hành

**Dữ kiện:** Hồ sơ `APP-C` đang dùng v4. `CR-C1` và `CR-C2` đều tạo trên v4, cùng sửa câu nghề nghiệp của một người nhưng hai giá trị khác nhau. CR-C1 đã tạo v5 và đang thẩm định. CR-C2 mới được nhận. Một lệnh phát hành `ISS-C/01` đã xếp hàng trước khi nhận CR-C1, chứa tham chiếu v4. Quy trình mẫu không cho phát hành khi bản sửa nghề nghiệp chưa xử lý xong; chưa có lần phát hành thành công nào.

**Yêu cầu:** Thiết kế tối thiểu bốn dòng quyết định và hai tiêu chí nghiệm thu để không mất nội dung v5, không bỏ CR-C2 và không phát hành v4. Nêu rõ đầu ra bàn giao tiếp theo còn thiếu gì.

<details>
<summary>Gợi ý đối chiếu bài 4</summary>

| Điều kiện | Kết quả xử lý mẫu |
|---|---|
| CR-C2 dựa v4 trong khi v5 đang được xem xét | Ghi nhận phiên bản nền lỗi thời, không dùng toàn bộ ảnh chụp v4 ghi đè v5 |
| Cùng câu hỏi có hai giá trị khác nhau | Mở xử lý xung đột, đề nghị người có trách nhiệm làm rõ và xác nhận nội dung kết quả |
| Chưa có kết quả hợp nhất được xác nhận và xem xét | Giữ các chốt tương ứng, không đóng tùy tiện một yêu cầu để giảm số đang mở |
| ISS-C/01 tham chiếu v4 và có bản sửa đang mở | Không phát hành từ v4 khi tác vụ chạy; lưu nguyên nhân dừng, không tạo hợp đồng trùng khi thử lại |

AC thứ nhất có thể kiểm tra: Given CR-C2 có phiên bản nền v4 và xung đột với v5; When người xử lý tiếp nhận; Then v5 được bảo toàn, CR-C2 có trạng thái cần làm rõ, cả hai nguồn đều nhìn thấy trong lịch sử.

AC thứ hai có thể kiểm tra: Given ISS-C/01 chưa thực thi và có chốt của CR-C1/CR-C2; When lệnh chạy; Then không có hợp đồng tạo thành công từ v4, có kết quả dừng rõ ràng và chạy lại không tạo thêm bản phát hành.

Bàn giao tiếp theo chưa thể có bộ nội dung cuối, xác nhận cuối hoặc quyết định thẩm định cuối. Cần hoàn tất phân giải, xác nhận theo phạm vi, thẩm định và điều kiện phát hành. Không bịa một v6 đã được chấp thuận khi đề bài chưa có dữ kiện đó.

</details>

### Bài 5 — Thiết kế bản ghi kiểm soát phiên bản và hạn mức

**Dữ kiện:** Một hợp đồng giả lập có giới hạn chung 90.000.000 đồng cho năm đang xét. Điều chỉnh tăng lên 140.000.000 đồng có hiệu lực từ 01/06/2027. Sự kiện X xảy ra 25/05, hồ sơ gửi 03/06. Với X, chi phí đủ điều kiện 32.000.000 đồng, khấu trừ 2.000.000 đồng áp dụng một lần và chưa áp dụng trước đó. Không có đồng chi trả hoặc giới hạn phụ. Các sự kiện khác cùng hạn mức đã trả 50.000.000 đồng, đang giữ chỗ 15.000.000 đồng. X chưa được giữ chỗ hoặc trả. Một lần gửi khác của X được xác nhận là trùng, sau đó X bổ sung chứng từ không làm đổi chi phí đủ điều kiện.

**Yêu cầu:** Tính nhu cầu sau khấu trừ và khả dụng phân bổ mới, xác định giới hạn dùng, rồi thiết kế một bản ghi bàn giao đã điền gồm ngày chọn phiên bản, giới hạn, đã trả, đang giữ chỗ, nhu cầu và kết quả phân bổ tối đa. Nêu ba kiểm soát cho gửi trùng, bổ sung và cập nhật đồng thời; viết hai tiêu chí Given–When–Then tương ứng với lần gửi trùng và lần bổ sung. Không tự khẳng định đã phê duyệt hoặc trả tiền cho X.

<details>
<summary>Gợi ý đối chiếu bài 5</summary>

Ngày sự kiện trước 01/06 nên dùng giới hạn 90.000.000 đồng theo dữ kiện hợp đồng trong bài, không lấy 140.000.000 đồng vì ngày nộp hồ sơ.

- Nhu cầu sau khấu trừ: `32.000.000 − 2.000.000 = 30.000.000 đồng`.
- Khả dụng phân bổ mới: `90.000.000 − 50.000.000 − 15.000.000 = 25.000.000 đồng`.
- Phân bổ tối đa mới cho X trong mô hình mẫu: `min(30.000.000, 25.000.000) = 25.000.000 đồng`, chưa phải xác nhận đã thanh toán.

Liên kết lần gửi trùng về X, không tạo khoản giữ chỗ thứ hai. Bổ sung chứng từ không đổi tổng đủ điều kiện thì cập nhật bằng chứng của X, không áp dụng thêm khấu trừ hoặc nhân số tiền yêu cầu. Cập nhật hạn mức dùng chung phải kiểm tra và ghi nhận nhất quán để yêu cầu khác không đồng thời dùng lại cùng 25.000.000 đồng. Khi trả từ khoản đã giữ chỗ, chuyển phần tương ứng từ giữ chỗ sang đã trả, không cộng cả hai như hai nghĩa vụ tách biệt.

Bản ghi bàn giao mẫu có thể biểu diễn như sau; số tối đa là kết quả tính tại ảnh chụp dữ liệu, không phải một khoản giữ chỗ đã được ghi thành công:

| Thành phần | Giá trị/kết quả của X |
|---|---|
| Căn cứ chọn phiên bản | Ngày sự kiện 25/05/2027, trước hiệu lực điều chỉnh 01/06; không chọn theo ngày nộp 03/06 |
| Giới hạn áp dụng | 90.000.000 đồng trong cùng năm và nhóm hạn mức đang xét |
| Số đã trả và đang giữ chỗ trước X | 50.000.000 đồng và 15.000.000 đồng cho các sự kiện khác |
| Nhu cầu X sau khấu trừ | 30.000.000 đồng; khấu trừ một lần 2.000.000 đồng |
| Khả dụng và phân bổ tối đa mới | 25.000.000 đồng; phải kiểm tra lại nhất quán khi ghi nhận phân bổ |
| Trạng thái kết quả | Chưa có bằng chứng giữ chỗ, phê duyệt hoặc thanh toán; lần gửi trùng và bổ sung liên kết cùng X |

1. **Given** lần gửi thứ hai đã được xác định là trùng X và X chỉ có một danh tính yêu cầu nghiệp vụ; **When** xử lý lần gửi đó; **Then** lưu nguồn tiếp nhận liên kết về X, không tạo yêu cầu chi trả độc lập hoặc khoản giữ chỗ thứ hai.
2. **Given** X bổ sung chứng từ nhưng chi phí đủ điều kiện vẫn 32.000.000 đồng; **When** đánh giá lại bộ bằng chứng; **Then** giữ một khấu trừ cho cùng sự kiện, không nhân nhu cầu thành hai khoản; tính lại theo số đã trả/giữ chỗ hiện hành trước mọi ghi nhận phân bổ mới.

</details>

## 14. Câu hỏi tự kiểm tra

1. Vì sao mở khóa và sửa trực tiếp tờ khai đã gửi gây rủi ro ngay cả khi chỉ sửa một câu?
2. Một tài liệu mới không làm thay đổi câu trả lời có thể cần thẩm định xem lại không?
3. Khác biệt giữa ngày sự việc xảy ra và ngày nhận đề nghị sửa có ích gì?
4. Đăng nhập của tư vấn viên chứng minh được những gì và chưa chứng minh được gì?
5. Tại sao quyết định thẩm định đến muộn nhất không chắc là quyết định được phép phát hành?
6. Đóng yêu cầu sửa có đồng nghĩa toàn bộ hồ sơ đủ điều kiện phát hành không?
7. Rút đề nghị sửa có làm doanh nghiệp chưa từng nhận được dữ kiện mới không?
8. Vì sao phải tách việc truy nguyên tờ khai với việc chọn hợp đồng có hiệu lực cho sự kiện?

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. Bản gửi đã gắn với xác nhận và đầu vào thẩm định. Sửa đè làm mất bằng chứng nội dung cũ, người đã xác nhận và bộ dữ liệu dùng cho quyết định.
2. Có. Bằng chứng mới có thể làm rõ hoặc thay đổi cách hiểu về rủi ro dù giá trị ô nhập không đổi. Người có thẩm quyền quyết định phạm vi xem lại.
3. Giúp phân biệt dữ kiện cũ khai chưa đúng với thay đổi mới sau khi gửi; đồng thời ngăn lùi ngày tiếp nhận hoặc suy đoán một lời khai vốn sai.
4. Có thể chứng minh tài khoản hỗ trợ thực hiện việc gửi. Không tự chứng minh tư vấn viên là người khai, được ký thay hoặc khách hàng đã chấp thuận toàn bộ nội dung.
5. Quyết định có thể dựa trên v1, trong khi v2 đang cần xem xét. Liên kết đầu vào và điều kiện áp dụng quan trọng hơn thứ tự nhận kết quả.
6. Không. Có thể còn chốt phí, chấp thuận, chứng từ hoặc yêu cầu sửa khác. Phải kiểm tra tổng điều kiện trên đúng bộ phiên bản tại lúc phát hành.
7. Không. Trạng thái đề nghị và dữ kiện đã tiếp nhận là hai lớp khác nhau. Cần xử lý theo thẩm quyền và chính sách, không xóa dấu để quay lại như chưa nhận.
8. Tờ khai giải thích nguồn thông tin và quá trình đánh giá; quyền lợi cho sự kiện phải căn cứ hợp đồng/điều chỉnh có hiệu lực, đúng sản phẩm, đối tượng và hạn mức. Bản mới nhất không được tự áp ngược.

</details>

## 15. Checklist trước khi bàn giao đặc tả

- [ ] Xác định giai đoạn nghiệp vụ bằng bằng chứng, không chỉ theo tên trạng thái kỹ thuật.
- [ ] Giữ bất biến bản tờ khai đã gửi và bộ tài liệu đã chuyển thẩm định.
- [ ] Mỗi yêu cầu sửa có hồ sơ gốc, đối tượng và phiên bản nền chính xác.
- [ ] Phân biệt đính chính, bổ sung chứng từ, sự việc mới và thay đổi phương án.
- [ ] Lưu đúng giá trị trước/sau, mốc sự việc, mốc xác nhận và tiếp nhận cần thiết.
- [ ] Tách người nhập, người nộp, người khai, người xác nhận và tư cách đại diện.
- [ ] Xác định phạm vi phải xác nhận lại, không kế thừa dấu đồng ý sang nội dung mới tùy tiện.
- [ ] Tách trạng thái yêu cầu sửa, tờ khai, thẩm định và phát hành.
- [ ] Gắn quyết định với đúng bộ đầu vào và ghi kết quả xem lại thông tin mới.
- [ ] Quản lý chốt theo nguyên nhân, trách nhiệm và điều kiện gỡ cụ thể.
- [ ] Phát hiện yêu cầu trùng và giữ dấu nguồn tiếp nhận.
- [ ] Phát hiện xung đột giữa các bản sửa có cùng phiên bản nền.
- [ ] Kiểm tra lệnh phát hành tại lúc thực thi; chạy lại không tạo trùng.
- [ ] Đối soát phí theo đúng phương án, tính cả khoản đã nhận, hoàn hoặc điều chuyển thực tế.
- [ ] Phân quyền chi tiết nhạy cảm theo nhiệm vụ, đồng thời giữ truy vết phù hợp.
- [ ] Liên kết gói phát hành với tờ khai, quyết định và chấp thuận đúng phiên bản.
- [ ] Khi nối sang quyền lợi, chọn phiên bản hợp đồng theo ngày sự kiện và kiểm soát hạn mức dùng chung.
- [ ] Các tiêu chí nghiệm thu có dữ kiện, đầu ra quan sát được và nhánh ngoại lệ rõ ràng.

## 16. Tài liệu tham khảo và phạm vi áp dụng

Các nguồn dưới đây được kiểm tra ngày 17/12/2026. Chúng cung cấp căn cứ và ví dụ thực tế; mô hình phiên bản, mã trạng thái, chốt phát hành, tình huống và phép tính trong bài là thiết kế giả lập để học phân tích nghiệp vụ.

1. [Văn bản hợp nhất 31/VBHN-VPQH ngày 13/03/2026 — Luật Kinh doanh bảo hiểm, Cổng thông tin Chính phủ](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/3/31-vbhn-vpqh.pdf). Điều 4 phân biệt các chủ thể; Điều 16, 20–22 đặt nền tảng về trung thực, cung cấp thông tin và bảo mật. Chênh lệch tờ khai không tự đủ để kết luận điều kiện pháp lý về cố ý cung cấp sai. Không áp máy móc Điều 23 về thay đổi rủi ro trong thực hiện hợp đồng cho mọi sửa đổi trước giao kết.
2. [Prudential — Phiếu yêu cầu điều chỉnh hồ sơ/hợp đồng bảo hiểm nhân thọ, NBA05, V3.2026](https://www.prudential.com.vn/content/dam/prudential-aem-lbu/pva/vi_VN/pdf/tai-lieu-bieu-mau/pyc-dieu-chinh.pdf). Biểu mẫu thể hiện thông tin hồ sơ, nội dung trước/sau và các vị trí xác nhận theo vai trò. Đây là biểu mẫu phạm vi điều chỉnh cụ thể, không phải bằng chứng rằng mọi sửa tờ khai sức khỏe đều dùng cùng phiếu hoặc cùng nhóm người ký.
3. [Prudential — Hướng dẫn sử dụng website PRUOnline, cập nhật 15/07/2025](https://www.prudential.com.vn/content/dam/prudential-aem-lbu/pva/vi_VN/pdf/pruonline/huong-dan-su-dung-website-pruonline.pdf.coredownload.inline.pdf), mục 10 và 10.5. Hướng dẫn phân biệt xem hồ sơ và các loại tài liệu bổ sung, với thao tác xác thực tùy luồng. Nguồn minh họa kênh tiếp nhận; không công bố toàn bộ quy tắc thẩm định, chữ ký hoặc thời điểm hiệu lực cho mọi sản phẩm.
