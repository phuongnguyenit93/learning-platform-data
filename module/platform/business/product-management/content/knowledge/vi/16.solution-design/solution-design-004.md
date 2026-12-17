# Thiết kế user flow, thông tin và điểm quyết định trong trải nghiệm

> **Trọng tâm bài học:** Thiết kế luồng từ mục tiêu người dùng, thông tin tại từng bước và điều kiện làm thay đổi kết quả, thay vì bắt đầu bằng danh sách màn hình. **Nguyên tắc cốt lõi:** Mỗi nhánh phải cho biết người dùng đang ở trạng thái nào, dựa vào bằng chứng gì và có thể tiếp tục ra sao; hành động gửi yêu cầu không đồng nghĩa với thành công.

## Mục tiêu học tập

Sau bài học này, người học có thể:

- Chuyển một nhu cầu thành luồng tác vụ có điểm bắt đầu, điều kiện trước và kết quả hoàn thành rõ ràng.
- Phân biệt user flow, luồng màn hình, kiến trúc thông tin và trạng thái hệ thống.
- Xác định thông tin cần có tại từng thời điểm để người dùng quyết định đúng.
- Tách lựa chọn của người dùng khỏi kiểm tra của hệ thống và quy tắc nghiệp vụ.
- Bao phủ đường đi chính, các nhánh thay thế, gián đoạn và kết quả chưa xác định.
- Dùng sơ đồ, bảng quyết định và đặc tả ngắn để chuẩn bị kiểm chứng và bàn giao giải pháp.

## 1. Bối cảnh và phạm vi

Một ý tưởng giải pháp chỉ trở nên đủ rõ để kiểm chứng khi nhóm mô tả được người dùng bắt đầu ở đâu, cần biết gì, thực hiện lựa chọn nào và nhận được kết quả gì. Nếu chỉ liệt kê màn hình, nhóm có thể bỏ sót những câu hỏi quyết định trải nghiệm: người dùng quay lại sau khi gián đoạn có mất dữ liệu không, hệ thống xử lý yêu cầu đã gửi đến đâu, hoặc vì sao một lựa chọn không còn khả dụng.

Trong quản lý sản phẩm, thiết kế luồng trải nghiệm giúp nối vấn đề đã xác định với một giải pháp có thể thử nghiệm, ưu tiên và triển khai. Người quản lý sản phẩm không cần tự quyết mọi chi tiết giao diện, nhưng cần làm rõ mục tiêu, quy tắc, giả định và bằng chứng cần thu thập để nhóm thiết kế, kỹ thuật, nghiên cứu và vận hành cùng giải quyết một vấn đề.

## 2. Phân biệt những khái niệm dễ trộn lẫn

| Khái niệm | Câu hỏi chính | Sản phẩm đầu ra thường gặp |
|---|---|---|
| Hành trình người dùng | Trước, trong và sau khi dùng sản phẩm, người dùng trải qua điều gì? | Các giai đoạn, điểm chạm, khó khăn và cơ hội |
| User flow, hay luồng tác vụ | Để đạt một mục tiêu cụ thể, người dùng và hệ thống đi qua những bước nào? | Sơ đồ hành động, điều kiện và kết quả |
| Luồng màn hình | Người dùng di chuyển giữa những giao diện nào? | Các màn hình được nối với nhau |
| Kiến trúc thông tin | Nội dung, đối tượng và chức năng được nhóm, đặt tên và tìm thấy như thế nào? | Cấu trúc điều hướng, phân nhóm, nhãn và quan hệ |
| Trạng thái | Tại thời điểm này, đối tượng hoặc yêu cầu đang ở tình trạng nào? | Chưa nhập, đang gửi, đã xác nhận, bị từ chối, chưa rõ kết quả |
| Điểm quyết định | Điều kiện hoặc lựa chọn nào làm thay đổi bước tiếp theo? | Câu hỏi rẽ nhánh và các kết quả có thể xảy ra |

Một màn hình có thể chứa nhiều trạng thái. Ví dụ, cùng trang chi tiết đặt phòng có thể đang kiểm tra yêu cầu, đã xác nhận hoặc cần người dùng chọn lại giờ. Ngược lại, một trạng thái như “bản nháp” có thể xuất hiện trên nhiều màn hình.

Vì vậy, đếm số màn hình không cho biết luồng đã đầy đủ. Luồng đầy đủ phải giải thích được điều gì khiến trạng thái thay đổi và người dùng nhận biết thay đổi đó bằng cách nào.

### Ba lớp cần thiết kế cùng nhau

1. **Luồng hành động:** người dùng làm gì và hệ thống phản hồi ra sao.
2. **Thông tin hỗ trợ:** người dùng cần biết gì để hiểu tình huống và chọn bước tiếp theo.
3. **Logic quyết định:** lựa chọn nào được phép, điều kiện nào phải được kiểm tra và kết quả nào được tạo ra.

Nếu thiếu lớp thông tin, luồng có thể chạy đúng nhưng người dùng chọn sai. Nếu thiếu logic, giao diện có thể đẹp nhưng không giải quyết được tranh chấp hoặc lỗi. Nếu thiếu luồng, quy tắc và nội dung vẫn chưa tạo thành một trải nghiệm hoàn chỉnh.

## 3. Khóa phạm vi trước khi vẽ

Không bắt đầu bằng câu hỏi “cần bao nhiêu màn hình?”. Trước hết, viết một hợp đồng ngắn cho tác vụ.

| Thành phần | Cần làm rõ |
|---|---|
| Người thực hiện | Ai có mục tiêu này? Có quyền hoặc kiến thức đặc biệt nào không? |
| Tác nhân khởi đầu | Sự kiện hoặc nhu cầu nào khiến họ bắt đầu? |
| Mục tiêu | Kết quả nào có giá trị với người dùng, không chỉ với sản phẩm? |
| Điểm vào | Họ đến từ trang chủ, lịch, liên kết trực tiếp hay một tác vụ khác? |
| Điều kiện trước | Điều gì đã đúng trước khi bắt đầu, điều gì cần kiểm tra trong luồng? |
| Dữ liệu đầu vào | Hệ thống đã có gì, người dùng còn phải cung cấp gì? |
| Kết quả hoàn thành | Bằng chứng nào cho thấy mục tiêu đã đạt? |
| Điểm kết thúc khác | Hủy, tạm dừng, không đủ quyền, không có lựa chọn phù hợp hoặc chưa rõ kết quả? |
| Giới hạn | Điều gì nằm ngoài luồng này và được chuyển sang luồng nào khác? |

### Ví dụ xuyên suốt: đặt phòng họp nội bộ

Các dữ kiện dưới đây là giả định học tập, không phải dữ liệu của một sản phẩm có thật:

- Nhân viên muốn đặt phòng cho sáu người, từ 10:00 đến 11:00 ngày làm việc họ đã chọn, có màn hình trình chiếu.
- Tất cả thời gian trong ví dụ dùng giờ địa phương của văn phòng, giả định là UTC+7.
- Phòng được đặt theo khoảng thời gian. Danh sách còn trống chỉ phản ánh thời điểm được tải; người khác có thể đặt trước khi yêu cầu của nhân viên được xác nhận.
- Chỉ nhân viên đã xác thực và có quyền đặt phòng tại văn phòng tương ứng mới được tạo đặt chỗ.
- Hệ thống chỉ thông báo thành công sau khi có kết quả lưu đặt chỗ được xác nhận. Việc bấm nút hoặc nhìn thấy dấu đang tải chưa phải là hoàn thành.
- Hủy và sửa một đặt chỗ đã xác nhận là hai luồng liên quan nhưng nằm ngoài phạm vi tạo mới. Điểm dẫn sang các luồng đó vẫn cần có trên kết quả đặt chỗ.

**Tuyên bố mục tiêu:** nhân viên biết chắc mình có một phòng phù hợp cho cuộc họp, hoặc biết vì sao chưa đặt được và lựa chọn tiếp theo là gì.

**Điều kiện hoàn thành:** có đặt chỗ đã xác nhận, với mã tham chiếu, phòng, thời gian và sức chứa phù hợp; người dùng có thể tìm lại kết quả trong danh sách đặt chỗ của mình.

Cách viết này ngăn nhóm dùng một chỉ số yếu như “đã bấm Đặt phòng” làm đại diện cho giá trị đã nhận được.

## 4. Đi từ tác vụ đến luồng đầu tiên

### 4.1. Viết các bước bằng động từ và kết quả

Một đường đi chính ban đầu của ví dụ là:

1. Xác định văn phòng, ngày, giờ, số người và thiết bị cần dùng.
2. Xem những phòng phù hợp với tiêu chí và khả dụng tại thời điểm kiểm tra.
3. So sánh rồi chọn một phòng.
4. Kiểm tra lại phòng, ngày giờ, múi giờ và điều kiện sử dụng liên quan.
5. Xác nhận gửi yêu cầu đặt phòng.
6. Nhận kết quả đặt chỗ đã được xác nhận.
7. Tìm lại đặt chỗ và biết nơi sửa hoặc hủy nếu cần.

Tên bước nên mô tả việc cần làm, không gắn sớm với một thành phần giao diện. “Chọn khoảng thời gian” để ngỏ nhiều cách thiết kế hơn “mở hộp thoại chọn giờ”. Những bước này có thể nằm chung hoặc khác màn hình sau khi nhóm kiểm chứng cấu trúc phù hợp.

### 4.2. Bổ sung trách nhiệm của hệ thống

Với mỗi hành động, thêm phản hồi mà hệ thống phải cung cấp:

| Hành động của người dùng | Phản hồi cần có |
|---|---|
| Nhập giờ kết thúc trước giờ bắt đầu | Chỉ rõ vấn đề tại trường liên quan; giữ các dữ liệu đã nhập hợp lệ |
| Tìm phòng | Cho biết đang tìm, đã có kết quả, không có kết quả hay tải thất bại |
| Chọn một phòng | Hiển thị thông tin phù hợp và những giới hạn liên quan trước khi xác nhận |
| Xác nhận đặt | Cho biết yêu cầu đang được xử lý; không tạo kỳ vọng rằng đặt chỗ đã xong |
| Chờ kết quả | Trả về kết quả rõ ràng hoặc trạng thái chưa xác định kèm cách tiếp tục |
| Quay lại sau gián đoạn | Hiển thị tình trạng hiện tại, không dựa vào thông tin cũ còn trên thiết bị |

### 4.3. Dùng ký hiệu nhất quán

Không cần sơ đồ phức tạp. Một bộ ký hiệu nhỏ thường đủ:

- Hình bắt đầu/kết thúc: điểm vào và một kết quả kết thúc được đặt tên rõ.
- Hình chữ nhật: hành động hoặc phản hồi.
- Hình thoi: câu hỏi rẽ nhánh.
- Mũi tên: thứ tự hoặc chuyển trạng thái; ghi nhãn khi đi ra từ quyết định.
- Ghi chú: giả định, thông tin cần hiển thị hoặc quy tắc chưa được xác thực.

Một nút nên mô tả một việc có ý nghĩa. Nếu một nút vừa chứa “nhập dữ liệu, chọn phòng, xác nhận, xử lý lỗi”, hãy tách nhỏ. Nếu sơ đồ có hàng chục thao tác nhấp không làm thay đổi trạng thái hay quyết định, hãy gộp lại ở mức tác vụ.

## 5. Kiến trúc thông tin: giúp người dùng tìm đúng thứ

User flow mô tả một đường đi; kiến trúc thông tin quyết định người dùng có tìm thấy đường đi đó và hiểu những gì gặp trên đường hay không.

### 5.1. Tìm đối tượng cốt lõi trước khi lập menu

Trong ví dụ, các đối tượng cốt lõi gồm:

- **Văn phòng:** nơi chứa các phòng và quy định thời gian tương ứng.
- **Phòng:** sức chứa, vị trí, thiết bị, điều kiện sử dụng.
- **Khoảng thời gian:** ngày, giờ bắt đầu và giờ kết thúc.
- **Đặt chỗ:** người đặt, phòng, khoảng thời gian, trạng thái và mã tham chiếu.

Những đối tượng này có quan hệ khác nhau. “Phòng trống” là kết quả truy vấn theo khoảng thời gian, không phải một thuộc tính bất biến của phòng. “Đặt chỗ của tôi” là tập hợp các đặt chỗ gắn với người dùng, không phải một danh sách phòng yêu thích.

Nếu nhóm trộn các khái niệm này, nhãn điều hướng có thể gây hiểu nhầm. Chẳng hạn, mục “Phòng của tôi” không cho biết đó là phòng đã lưu hay những lần đặt trong tương lai.

### 5.2. Nhóm theo cách người dùng tìm kiếm

Một cấu trúc giả định có thể gồm:

```text
Đặt phòng
  Chọn văn phòng và thời gian
  Tìm phòng phù hợp

Đặt chỗ của tôi
  Sắp tới
  Đã qua
  Đã hủy

Thông tin phòng
  Vị trí
  Sức chứa và thiết bị
  Điều kiện sử dụng
```

Đây là phương án để kiểm chứng, không phải cấu trúc bắt buộc. Nếu nhân viên thường bắt đầu từ lịch, tác vụ đặt phòng có thể nằm ngay trong lịch. Nhu cầu tìm lại đặt chỗ vẫn phải được giải quyết dù điểm vào thay đổi.

Nhãn nên phản ánh ngôn ngữ người dùng hiểu. Những tên như “Tài nguyên”, “Giao dịch” hoặc mã phòng nội bộ chỉ phù hợp khi người dùng thực sự dùng và phân biệt được chúng. Có thể hiển thị mã cùng tên dễ nhận biết thay vì buộc người dùng ghi nhớ mã.

### 5.3. Phân biệt ba loại cấu trúc

- **Điều hướng toàn cục:** đi đến các khu vực lớn như tìm phòng hoặc đặt chỗ của tôi.
- **Điều hướng trong tác vụ:** quay lại sửa giờ, đổi phòng, xem lại thông tin trước khi gửi.
- **Thứ bậc nội dung tại một bước:** điều gì là tiêu đề, thông tin chính, thông tin bổ sung và hành động tiếp theo.

Một menu hợp lý không thay thế cho thứ bậc nội dung. Người dùng có thể đến đúng trang nhưng vẫn bỏ sót múi giờ hoặc không phân biệt “đang xử lý” với “đã xác nhận”.

## 6. Thiết kế thông tin theo thời điểm quyết định

Với mỗi bước, hỏi: **người dùng cần biết điều gì để thực hiện lựa chọn này mà không phải đoán?** Không phải mọi dữ liệu hệ thống có đều cần xuất hiện, nhưng thông tin có thể thay đổi quyết định không nên bị giấu sau khi đã cam kết.

### 6.1. Lập bảng nhu cầu thông tin

| Thời điểm | Quyết định của người dùng | Thông tin tối thiểu | Rủi ro nếu thiếu |
|---|---|---|---|
| Xác định nhu cầu | Đặt ở đâu, lúc nào? | Văn phòng, ngày, giờ, múi giờ, số người, thiết bị cần thiết | Đặt đúng phòng nhưng sai địa điểm hoặc sai giờ |
| Xem kết quả | Phòng nào phù hợp? | Sức chứa, vị trí, thiết bị, thời gian được áp dụng, tình trạng khả dụng | Chọn phòng không đáp ứng cuộc họp |
| So sánh lựa chọn | Chấp nhận đánh đổi nào? | Những khác biệt có ý nghĩa như khoảng cách, sức chứa hoặc thiết bị thiếu | So sánh bằng tên hoặc hình ảnh thay vì nhu cầu |
| Kiểm tra trước khi gửi | Có muốn đặt đúng phương án này? | Tóm tắt phòng, ngày giờ, người đặt và điều kiện liên quan | Xác nhận nhầm hoặc không biết hạn chế sử dụng |
| Đang xử lý | Có cần chờ, thoát hay thử lại? | Trạng thái hiện tại, điều gì chưa được xác nhận, cách theo dõi | Gửi trùng hoặc tưởng đã thất bại |
| Hoàn thành | Có thể dựa vào kết quả này không? | Kết quả xác nhận, mã tham chiếu, phòng, thời gian, nơi tìm lại | Không có cơ sở để tổ chức cuộc họp |

### 6.2. Làm rõ chất lượng của thông tin

Với mỗi thông tin quan trọng, nhóm cần ghi rõ:

- **Nguồn:** người dùng nhập, hồ sơ sẵn có hay dữ liệu khả dụng của hệ thống.
- **Thời điểm:** dữ liệu phản ánh lúc nào và lúc nào cần kiểm tra lại.
- **Độ chắc chắn:** đã xác nhận, đang tính, ước lượng hay chưa có dữ liệu.
- **Phạm vi:** khả dụng cho đúng văn phòng, ngày giờ và người dùng nào.
- **Cách xử lý thiếu:** có thể bỏ trống, cần bổ sung hay không được tiếp tục.

Ví dụ, “khả dụng tại lần kiểm tra gần nhất” và “đã đặt thành công” là hai mức chắc chắn khác nhau. Không dùng cùng một nhãn “Sẵn sàng” cho cả hai.

### 6.3. Tiết lộ dần nhưng không che thông tin thiết yếu

Có thể mở rộng sơ đồ vị trí chi tiết khi người dùng muốn xem. Không nên để điều kiện khiến họ không được dùng phòng chỉ xuất hiện sau xác nhận. Nguyên tắc là ưu tiên thông tin theo quyết định hiện tại, không phải giảm chữ bằng mọi giá.

Nếu hệ thống dùng giá trị mặc định, cần hiển thị và cho phép thay đổi khi phù hợp. Mặc định văn phòng từ lần dùng trước giúp tiết kiệm thao tác nhưng có thể gây sai sót khi nhân viên chuyển địa điểm. Ngữ cảnh đã thay đổi phải khiến nhóm xem lại độ an toàn của mặc định đó.

## 7. Thiết kế điểm quyết định rõ ràng

### 7.1. Tách ai là người quyết định

| Loại quyết định | Ví dụ | Hệ quả thiết kế |
|---|---|---|
| Lựa chọn của người dùng | Đổi giờ hay chọn phòng khác? | Cần phương án và thông tin về đánh đổi |
| Kiểm tra dữ liệu | Giờ kết thúc có sau giờ bắt đầu không? | Cần chỉ rõ dữ liệu sai và cách sửa |
| Quy tắc nghiệp vụ | Người này có quyền đặt phòng ở văn phòng đã chọn không? | Cần nguồn quy tắc, kết quả và đường xử lý phù hợp |
| Xác định trạng thái hệ thống | Yêu cầu trước đã tạo đặt chỗ hay chưa? | Cần đối chiếu kết quả trước khi khuyến khích gửi lại |

Không yêu cầu người dùng chọn thay một điều hệ thống phải biết. Câu hỏi “Bạn đã đặt thành công chưa?” không giải quyết được tình huống hệ thống chưa biết kết quả của một yêu cầu.

### 7.2. Viết điều kiện có thể kiểm tra

Một điểm quyết định tốt có:

1. Câu hỏi hoặc điều kiện cụ thể.
2. Dữ liệu cần để trả lời.
3. Các kết quả được đặt tên rõ.
4. Bước tiếp theo của từng kết quả.
5. Cách xử lý khi dữ liệu thiếu hoặc chưa có kết luận.

“Có hợp lệ không?” quá rộng nếu bao gồm cả thời gian, quyền, thiết bị và xung đột. Tách thành các kiểm tra có kết quả khác nhau để biết phải hiển thị lỗi gì và ai chịu trách nhiệm giải quyết.

Các nhánh nên bao phủ đủ trường hợp và tránh chồng lấn. Khi nhiều điều kiện có thể cùng sai, hãy ghi thứ tự xử lý. Chẳng hạn, trước hết kiểm tra quyền; không hiển thị chi tiết một tài nguyên mà người dùng không được phép xem chỉ để giải thích một xung đột thời gian.

### 7.3. Đưa tổ hợp điều kiện vào bảng quyết định

Bảng dưới đây mô tả quyết định khi gửi yêu cầu đặt phòng trong ví dụ:

| Trường hợp | Quyền đặt | Dữ liệu đầu vào | Kiểm tra cuối cùng và lưu | Kết quả cho người dùng |
|---|---|---|---|---|
| A | Không có | Không xét tiếp | Không thực hiện đặt | Chưa tạo đặt chỗ; nêu giới hạn và đường quay lại phù hợp |
| B | Có | Không hợp lệ | Không thực hiện đặt | Chỉ rõ trường cần sửa, giữ phần đã nhập hợp lệ |
| C | Có | Hợp lệ | Phòng không còn phù hợp hoặc đã bị đặt | Chưa tạo đặt chỗ; mời đổi phòng hoặc giờ, giữ tiêu chí tìm kiếm |
| D | Có | Hợp lệ | Đã lưu đặt chỗ thành công | Hiển thị xác nhận và mã tham chiếu |
| E | Chưa có kết luận về các kiểm tra sau khi gửi | Đã gửi yêu cầu | Chưa có kết luận đáng tin cậy về yêu cầu đó | Hiển thị chưa xác định; kiểm tra trạng thái cùng yêu cầu, không kết luận thành công hay thất bại |

Hàng E là trạng thái tạm thời, không phải thông báo lỗi chung để kết thúc luồng. Khi có kết luận, trải nghiệm chuyển sang kết quả tương ứng. Nếu chưa có kết luận, người dùng cần biết cách tìm lại yêu cầu và khi nào nên dùng hỗ trợ. Nếu lỗi xảy ra trước khi gửi và chắc chắn chưa tạo yêu cầu đặt, giữ bản nháp để thử lại bước kiểm tra; không tạo một yêu cầu chờ giả. Nếu không biết yêu cầu đã được tiếp nhận hay chưa, phải đối chiếu bằng tham chiếu của ý định gửi trước khi tạo mới.

### 7.4. Đừng biến mọi ngã rẽ thành một câu hỏi cho người dùng

Một thông báo “Bạn muốn tiếp tục?” sau mỗi bước làm tăng tải quyết định nhưng không nhất thiết giảm rủi ro. Chỉ thêm xác nhận khi người dùng cần kiểm tra cam kết hoặc có hậu quả đáng kể, khó đảo ngược hay dễ nhầm.

Ngược lại, không tự động đổi phòng hoặc thời gian rồi hoàn tất nếu thay đổi đó ảnh hưởng mục tiêu của họ. Hệ thống có thể gợi ý phương án gần nhất nhưng cần thể hiện rõ điều gì đã thay đổi và để người dùng chọn.

## 8. Ghép thành luồng có thể thảo luận

Sơ đồ sau tập trung vào tạo đặt chỗ. Luồng xác thực được tham chiếu riêng: nếu cần đăng nhập, người dùng được đưa trở lại tác vụ với dữ liệu phù hợp đã giữ lại, thay vì bắt đầu từ trang chủ.

```mermaid
flowchart TD
    A["Bắt đầu từ mục tiêu đặt phòng"] --> B["Nhập văn phòng, thời gian và nhu cầu"]
    B --> C{"Dữ liệu tìm kiếm hợp lệ?"}
    C -->|"Không"| D["Chỉ rõ dữ liệu cần sửa"]
    D --> B
    C -->|"Có"| E["Tìm các phòng phù hợp"]
    E --> F{"Kết quả tìm kiếm?"}
    F -->|"Tải thất bại"| G["Giữ tiêu chí và cho phép thử lại"]
    G --> E
    F -->|"Không có phòng"| H["Gợi ý đổi tiêu chí hoặc dừng"]
    H -->|"Đổi tiêu chí"| B
    H -->|"Dừng"| Z["Kết thúc: chưa đặt phòng"]
    F -->|"Có phòng"| I["Chọn phòng và xem lại thông tin"]
    I --> J{"Người dùng chọn gì?"}
    J -->|"Sửa thông tin"| B
    J -->|"Hủy"| Z
    J -->|"Xác nhận đặt"| K["Kiểm tra quyền, kiểm tra cuối cùng và xử lý đặt"]
    K --> L{"Kết quả xử lý?"}
    L -->|"Đã xác nhận"| M["Hiển thị đặt chỗ và mã tham chiếu"]
    M --> N["Kết thúc: có đặt chỗ xác nhận"]
    L -->|"Không đủ quyền"| O["Giải thích giới hạn và đường quay lại"]
    O --> Z
    L -->|"Dữ liệu cần sửa"| B
    L -->|"Phòng không còn phù hợp"| P["Giải thích thay đổi và giữ tiêu chí"]
    P --> E
    L -->|"Chưa rõ kết quả"| Q["Theo dõi cùng yêu cầu, không tạo yêu cầu mới"]
    Q --> R{"Đã có kết luận?"}
    R -->|"Đã đặt"| M
    R -->|"Chưa đặt, có thể tiếp tục"| I
    R -->|"Chưa có"| S["Giữ trạng thái chờ và nơi tìm lại hoặc nhận hỗ trợ"]
```

### Đọc sơ đồ như một cuộc trao đổi sản phẩm

- Nhánh không có phòng cho người dùng thay đổi tiêu chí hoặc dừng, thay vì mắc kẹt ở danh sách rỗng.
- Việc kiểm tra trước khi hiển thị kết quả không thay thế kiểm tra tại lúc tạo đặt chỗ. Đây là hai thời điểm khác nhau.
- Thành công phải đi qua kết quả xác nhận, không đi trực tiếp từ hành động nhấn nút.
- “Chưa rõ kết quả” có nhánh riêng. Sự cố kết nối sau khi gửi không chứng minh rằng yêu cầu chưa được xử lý.
- Từ nhánh chờ, người dùng có thể rời giao diện rồi tìm lại yêu cầu. Nhóm cần đặc tả nơi tìm lại và trạng thái hiển thị, không chỉ vẽ vòng lặp tải vô hạn.
- Nếu kết quả cuối cùng là chưa đặt và người dùng muốn tiếp tục, các điều kiện có thể đã thay đổi. Luồng phải kiểm tra lại khi gửi, không dùng kết quả khả dụng cũ làm bảo đảm.

Sơ đồ không thay thế bảng quy tắc. Các điều kiện kết hợp, nội dung lỗi và chính sách khôi phục cần được ghi cùng sơ đồ để tránh diễn giải khác nhau.

## 9. Thiết kế nhánh ngoài đường đi chính

### 9.1. Phân biệt rỗng, lỗi và chưa xác định

Ba trạng thái này dẫn đến hành động khác nhau:

- **Không có phòng phù hợp:** dữ liệu đã tải được, nhưng không có kết quả thỏa điều kiện. Hành động phù hợp là sửa tiêu chí, xem phương án khác hoặc dừng.
- **Không tải được danh sách:** chưa biết có phòng hay không. Hành động phù hợp là thử lại và giữ tiêu chí, không thông báo rằng tất cả phòng đã hết.
- **Chưa rõ kết quả đặt:** yêu cầu đã được gửi nhưng chưa có kết luận. Hành động phù hợp là kiểm tra cùng yêu cầu và tránh tạo đặt chỗ trùng.

Một thông báo “Có lỗi xảy ra” dùng cho cả ba sẽ đẩy trách nhiệm phân loại tình huống cho người dùng.

### 9.2. Quy định dữ liệu được giữ khi quay lại

| Tình huống | Cần giữ | Cần kiểm tra lại |
|---|---|---|
| Sửa một trường sai | Những trường hợp lệ đã nhập | Trường sai và các trường phụ thuộc nó |
| Phòng vừa bị người khác đặt | Văn phòng, thời gian, số người, thiết bị | Danh sách và khả dụng hiện tại |
| Phiên đăng nhập hết hạn | Bản nháp nếu được phép lưu an toàn | Danh tính, quyền và khả dụng sau khi đăng nhập |
| Người dùng thoát khi đang gửi | Tham chiếu yêu cầu đã gửi | Kết quả của chính yêu cầu đó |
| Mở lại một kết quả tìm kiếm cũ | Tiêu chí để thuận tiện tiếp tục | Tất cả dữ liệu biến động trước khi xác nhận |

Giữ dữ liệu không đồng nghĩa giữ mọi thứ mãi mãi. Nhóm cần xác định dữ liệu nào được lưu, ở đâu, trong bao lâu và ai có thể xem, đặc biệt khi người dùng dùng thiết bị chung.

### 9.3. Thiết kế hành động quay lại có nghĩa

“Quay lại” có thể mang nhiều ý nghĩa: về bước trước, bỏ thay đổi chưa lưu hoặc rời cả tác vụ. Cần quy định cụ thể:

- Quay lại từ trang kiểm tra có giữ lựa chọn phòng không?
- Đổi văn phòng có làm mất phòng đã chọn không? Nếu có, khi nào người dùng được biết?
- Thoát khi đang gửi có hủy yêu cầu không, hay yêu cầu vẫn tiếp tục?
- Hủy thao tác nhập có khác hủy một đặt chỗ đã xác nhận không?

Nhãn và thông điệp phải phân biệt “bỏ bản nháp” với “hủy đặt chỗ”. Tránh để cùng một nút “Hủy” làm hai hành động có hậu quả khác nhau mà không có ngữ cảnh.

### 9.4. Khả năng tiếp cận nằm trong logic luồng

Không chỉ kiểm tra màu sắc ở cuối thiết kế. Luồng phải cho phép người dùng:

- Hiểu nhãn trường và thông tin lỗi mà không chỉ dựa vào màu.
- Di chuyển theo thứ tự hợp lý bằng phương thức nhập họ sử dụng.
- Nhận biết việc tải, lỗi hoặc xác nhận bằng tín hiệu phù hợp, không chỉ qua một thay đổi hình ảnh nhỏ.
- Sửa lỗi mà không mất phần dữ liệu đúng.
- Hoàn tất tác vụ mà không bị buộc thao tác trong thời gian quá ngắn nếu mục tiêu không thực sự đòi hỏi điều đó.

Nếu có cơ chế giữ chỗ trong thời gian giới hạn, đó là một quy tắc sản phẩm cần minh bạch và thiết kế cách khôi phục. Không thêm đồng hồ đếm ngược chỉ để tạo cảm giác khẩn cấp.

## 10. Từ sơ đồ đến đặc tả đủ để phối hợp

Một luồng có ích phải giúp các vai trò đưa ra cùng một cách hiểu, không chỉ giúp tác giả trình bày ý tưởng. Có thể mô tả mỗi bước quan trọng bằng một thẻ ngắn.

### Ví dụ thẻ: xác nhận đặt phòng

| Trường | Nội dung minh họa |
|---|---|
| Mã bước | FLOW-BOOK-05 |
| Mục tiêu | Gửi đúng yêu cầu mà người dùng đã xem lại |
| Điều kiện vào | Có dữ liệu hợp lệ và phòng đã chọn; trạng thái khả dụng hiển thị không phải bảo đảm cuối cùng |
| Thông tin hiển thị | Văn phòng, phòng, ngày, giờ, múi giờ, sức chứa, thiết bị và điều kiện liên quan |
| Hành động chính | Xác nhận đặt |
| Hành động phụ | Sửa thông tin hoặc rời tác vụ |
| Phản hồi tức thời | Cho biết đang xử lý; tránh việc kích hoạt lặp tạo nhiều yêu cầu độc lập |
| Kết quả thành công | Có đặt chỗ đã xác nhận với mã tham chiếu |
| Kết quả khác | Không đủ quyền, dữ liệu cần sửa, xung đột hoặc chưa rõ kết quả |
| Dữ liệu giữ lại | Tiêu chí và dữ liệu nhập phù hợp; tham chiếu yêu cầu nếu đã gửi |
| Câu hỏi còn mở | Bản nháp được giữ bao lâu? Người dùng tìm lại yêu cầu chờ ở đâu? |

### Tiêu chí chấp nhận minh họa

```text
Tình huống 1: đặt thành công
Cho trước: nhân viên có quyền và yêu cầu có dữ liệu hợp lệ.
Khi: nhân viên xác nhận, hệ thống kiểm tra cuối cùng và lưu thành công.
Thì: hiển thị trạng thái đã xác nhận, mã tham chiếu, phòng và thời gian;
đặt chỗ xuất hiện trong nơi tìm lại dành cho nhân viên đó.

Tình huống 2: phát sinh xung đột
Cho trước: một phòng từng xuất hiện trong kết quả tìm kiếm.
Khi: phòng không còn khả dụng tại thời điểm xử lý đặt.
Thì: không tạo xác nhận thành công; nêu rõ thay đổi;
giữ tiêu chí để nhân viên có thể tìm phòng khác.

Tình huống 3: chưa biết kết quả sau khi gửi
Cho trước: yêu cầu đã được gửi nhưng giao diện chưa nhận được kết quả cuối.
Khi: kết nối bị gián đoạn.
Thì: không khẳng định yêu cầu thất bại và không yêu cầu tạo đặt chỗ mới;
cho phép theo dõi kết quả của cùng yêu cầu qua tham chiếu phù hợp.

Tình huống 4: nhấn xác nhận nhiều lần
Cho trước: một yêu cầu đang được xử lý.
Khi: nhân viên kích hoạt lại hành động xác nhận cho cùng yêu cầu.
Thì: không phát sinh nhiều đặt chỗ cho cùng ý định chỉ vì thao tác lặp;
giao diện vẫn dẫn về kết quả của yêu cầu đang được xử lý.
```

Đây là yêu cầu về hành vi sản phẩm. Cách bảo đảm nhất quán, chống trùng và xử lý đồng thời cần được kỹ thuật thiết kế cùng nhóm; chỉ vô hiệu hóa một nút không đủ chứng minh hành vi cuối cùng đã đúng.

## 11. Chọn phương án bằng đánh đổi, không chỉ bằng số bước

Hai phương án đều có thể đáp ứng mục tiêu:

| Phương án | Điểm mạnh giả định | Rủi ro cần kiểm chứng |
|---|---|---|
| Nhập nhu cầu trước, xem danh sách phù hợp sau | Giảm lựa chọn không liên quan; phù hợp người biết thời gian cuộc họp | Nhập nhiều trước khi thấy giá trị; có thể không phù hợp người linh hoạt giờ |
| Xem lịch phòng trước, chọn khoảng trống rồi bổ sung nhu cầu | Thuận tiện khi có phòng quen hoặc muốn dò lịch | Dễ chọn phòng thiếu sức chứa hoặc thiết bị nếu thông tin không xuất hiện đúng lúc |

Người quản lý sản phẩm cần liên kết lựa chọn với vấn đề đã nghiên cứu. Nếu khó khăn chính là không tìm được phòng đủ chỗ đúng giờ, lọc theo nhu cầu trước có thể là giả thuyết hợp lý. Nếu nhân viên chủ yếu sử dụng một phòng gần nhóm và linh hoạt thời gian, cách bắt đầu từ lịch có thể phù hợp hơn.

Đây là suy luận thiết kế cần kiểm chứng, không phải kết luận rằng một mẫu giao diện luôn tốt hơn. Những yếu tố nên cân nhắc gồm tần suất tác vụ, mức quen thuộc, chi phí chọn sai, khả năng đảo ngược và độ tin cậy của dữ liệu.

Giảm một bước kiểm tra nhưng làm tăng đặt sai phòng không phải cải thiện. Ngược lại, một trang xác nhận lặp lại thông tin mà người dùng vừa thấy rõ có thể không đáng với chi phí thêm thao tác. Hãy dùng bằng chứng thay vì mặc định “càng ít bước càng tốt”.

## 12. Kiểm chứng đúng sự không chắc chắn của luồng

Thiết kế luồng thường chứa cả giả định về nhu cầu, cách hiểu và khả năng vận hành. Tách chúng ra để chọn cách kiểm chứng phù hợp.

| Điều chưa chắc | Cách kiểm chứng phù hợp | Dấu hiệu cần quan sát |
|---|---|---|
| Người dùng có hiểu “Đặt chỗ của tôi” không? | Thử tìm thông tin trên cấu trúc điều hướng hoặc nguyên mẫu | Tìm đúng nơi mà không được gợi ý nhãn |
| Thông tin đã đủ để chọn phòng chưa? | Thử tác vụ so sánh với nguyên mẫu | Có hỏi thêm dữ kiện quan trọng hoặc chọn sai yêu cầu không |
| Người dùng có phân biệt đang gửi với đã xác nhận không? | Mô phỏng trạng thái xử lý và hỏi họ hiểu kết quả hiện tại thế nào | Có dựa vào một đặt chỗ chưa được xác nhận không |
| Luồng xử lý xung đột có phục hồi được không? | Cho tình huống phòng vừa không còn khả dụng | Có tìm phương án khác mà không phải nhập lại từ đầu không |
| Hệ thống có tránh tạo đặt chỗ trùng không? | Kiểm tra hành vi thực thi với nhóm kỹ thuật | Nhiều thao tác lặp có dẫn về cùng ý định đặt chỗ hay không |

Nguyên mẫu có thể kiểm tra mức dễ hiểu nhưng không chứng minh được khả năng xử lý đồng thời của hệ thống thật. Tương tự, kiểm thử kỹ thuật thành công không chứng minh rằng người dùng hiểu trạng thái đang nhìn thấy.

### Một buổi thử tác vụ ngắn

Đưa tình huống: “Bạn cần phòng cho sáu người từ 10:00 đến 11:00, có màn hình. Hãy thực hiện như khi bạn tự dùng sản phẩm.” Không chỉ đường bằng tên nút hoặc nói trước các bước.

Sau đó thay đổi một điều kiện: phòng vừa được người khác đặt, hoặc kết quả gửi chưa được xác nhận. Quan sát cách người dùng diễn giải tình huống và chọn bước tiếp theo. Có thể hỏi sau khi họ hành động: “Hiện tại bạn nghĩ mình đã có phòng chưa? Thông tin nào khiến bạn nghĩ vậy?”

Ghi lại lỗi, do dự và cách phục hồi, không chỉ ghi ý kiến “giao diện dễ dùng”. Khi kết luận, nêu rõ phạm vi người tham gia và tình huống đã thử; không biến vài quan sát thành tỷ lệ đại diện cho toàn bộ người dùng.

### Đo sau triển khai

Một bộ đo phù hợp với mục tiêu có thể gồm:

- Tỷ lệ tác vụ tạo đặt chỗ hoàn tất với xác nhận, trên những lần bắt đầu có định nghĩa rõ.
- Thời gian hoàn tất tác vụ, tách trường hợp thành công, thất bại và chờ chưa rõ kết quả.
- Tỷ lệ sửa dữ liệu, gặp xung đột hoặc quay lại đổi tiêu chí.
- Tỷ lệ khôi phục thành công sau xung đột.
- Tình huống tạo trùng, đặt sai giờ hoặc tìm hỗ trợ vì không biết kết quả.

Cần định nghĩa đơn vị đo. Một người có thể thử nhiều lần trong cùng một tác vụ; số lần nhấn nút không phải số ý định đặt phòng. Một yêu cầu chờ sau đó thành công cần được đối chiếu với cùng tác vụ, không ghi thành hai kết quả độc lập.

Nếu so sánh hai phiên bản, hãy xem phân bố tình huống và thời gian quan sát. Tỷ lệ hoàn tất giảm có thể do nguồn cung phòng ít hơn, không chỉ do luồng kém. Tỷ lệ nhấn “Đặt” tăng nhưng xác nhận không tăng cũng chưa chứng minh giá trị tăng. Không cần thu nội dung họp hoặc dữ liệu cá nhân không liên quan để đo chất lượng luồng.

## Sản phẩm mẫu: luồng đặt phòng từ nhu cầu đến kết quả

### Đầu vào và phạm vi của kịch bản

Đây là bộ dữ kiện giả định để hoàn thiện ví dụ xuyên suốt, không phải kết quả nghiên cứu hay số liệu vận hành. Nhân viên An đã đăng nhập và có quyền tại văn phòng Trung tâm; cần phòng cho sáu người, có màn hình, ngày 18/12/2026 từ 10:00 đến 11:00, giờ văn phòng UTC+7. Danh mục có phòng Sen, tám chỗ, có màn hình; phòng Trúc, bốn chỗ, có màn hình; và phòng Mai, sáu chỗ, không có màn hình. Ở lần tải đầu, cả ba còn trống trong khoảng đã chọn; dữ liệu này chưa bảo đảm khả dụng lúc đặt.

Phạm vi là tạo mới và tìm lại kết quả, không gồm sửa/hủy đặt chỗ đã xác nhận. Với sản phẩm mẫu này, bổ sung quy ước thiết kế: bản nháp chỉ giữ trong phiên làm việc hiện tại; sau đăng xuất không hiện lại bản nháp. Yêu cầu đã gửi được tìm lại trong **Đặt chỗ của tôi**, theo quyền truy cập của chính nhân viên; mã yêu cầu không phải bằng chứng cấp quyền. Những quy ước này là lựa chọn minh họa cần nhóm xác nhận khi áp dụng thật.

### Sản phẩm đầu ra: đặc tả luồng FLOW-BOOK

| Bước | Thông tin và hành động của An | Kết quả hệ thống phải cung cấp |
|---|---|---|
| 1. Bắt đầu | Vào từ lịch hoặc mục Đặt phòng; xem và sửa văn phòng, ngày, 10:00–11:00 UTC+7, sáu người, cần màn hình | Hai điểm vào cùng dùng bộ tiêu chí hiển thị; dữ liệu điền sẵn không bị ẩn |
| 2. Tìm | Chọn “Tìm phòng phù hợp” | Kiểm tra giờ kết thúc sau giờ bắt đầu, tìm theo bộ tiêu chí; chỉ Sen đáp ứng sức chứa và thiết bị |
| 3. Chọn và xem lại | Chọn Sen; xem Trung tâm, tám chỗ, màn hình, ngày giờ và múi giờ; có thể sửa tiêu chí hoặc bỏ bản nháp | Phân biệt “còn trống khi kiểm tra” với “đã xác nhận”; sửa thời gian làm mất hiệu lực kết quả khả dụng cũ |
| 4. Gửi | Chọn “Xác nhận đặt phòng Sen” một lần | Gắn ý định gửi với tham chiếu REQ-018, hiển thị đang xử lý; kiểm tra quyền, tính hợp lệ và khả dụng tại thời điểm xử lý |
| 5. Hoàn tất | Đọc kết quả, sau đó mở Đặt chỗ của tôi | Chỉ sau khi lưu thành công mới hiện “Đã xác nhận”, mã BK-018, Sen, Trung tâm, 18/12/2026, 10:00–11:00 UTC+7; nơi tìm lại hiển thị cùng kết quả |

REQ-018 và BK-018 là hai mã giả định có vai trò khác nhau: mã thứ nhất dùng đối chiếu một yêu cầu, mã thứ hai nhận diện đặt chỗ đã xác nhận. Có mã yêu cầu không có nghĩa là đã có phòng. Sau thành công, liên kết sửa/hủy dẫn sang luồng tương ứng; việc rời trang kết quả không hủy đặt chỗ.

### Quy tắc xử lý ngoại lệ và tiêu chí chấp nhận

Các hàng sau là các lần chạy thử độc lập, không cùng xảy ra trong một lần đặt:

| Mã | Cho trước (Given) | Khi (When) | Thì (Then) |
|---|---|---|---|
| AC-01 | An có quyền; Sen còn trống và đầu vào hợp lệ | Xử lý REQ-018 thành công | Tạo đúng một đặt chỗ, hiển thị BK-018 và đầy đủ thời gian; tìm lại được trong tài khoản An |
| AC-02 | Sen từng còn trống ở bước 2 | Người khác đã đặt Sen trước kiểm tra cuối | Không xác nhận; giải thích Sen không còn trống, giữ bộ tiêu chí, cho tìm lại; không tự chọn Trúc hoặc bỏ yêu cầu màn hình |
| AC-03 | REQ-018 đã gửi; chưa nhận kết luận | Mất kết nối, An rời trang rồi quay lại | Tìm lại và đối chiếu REQ-018; nếu chưa rõ thì hiện trạng thái chưa rõ, không mời tạo yêu cầu mới; nếu đã thành công thì hiện BK-018 |
| AC-04 | REQ-018 đang xử lý | An kích hoạt xác nhận nhiều lần | Các lần kích hoạt cùng ý định không tạo thêm đặt chỗ; trạng thái vẫn dẫn về REQ-018 và kết quả cuối của nó |
| AC-05 | An không còn quyền tại Trung tâm trước khi gửi | Kiểm tra quyền trả về bị từ chối | Không tạo đặt chỗ; nêu giới hạn truy cập, cho quay lại khu vực được phép; không lộ chi tiết đặt chỗ của người khác |
| AC-06 | Đang có bản nháp, chưa gửi | An đổi văn phòng rồi quay lại lựa chọn phòng | Giữ dữ liệu còn phù hợp, xóa lựa chọn phòng thuộc văn phòng cũ, kiểm tra lại múi giờ và khả dụng trước khi cho xác nhận |

Riêng nhánh AC-03 cần một kết thúc vận hành: trong bản thiết kế mẫu, trang yêu cầu có hành động kiểm tra trạng thái và liên kết hỗ trợ nội bộ kèm mã REQ-018. Không hứa thời hạn xử lý khi chưa có cam kết vận hành. Khi đối chiếu kết luận **chưa tạo đặt chỗ**, người dùng có thể quay lại xem thông tin và chủ động gửi lại sau kiểm tra mới; khi **đã tạo**, dẫn về BK-018; khi **vẫn chưa rõ**, tiếp tục theo dõi cùng yêu cầu. Như vậy, “thử lại” không vô tình biến thành tạo thêm một đặt chỗ.

### Vì sao chọn thiết kế này?

1. **Lọc theo mục tiêu thay vì tên phòng:** Sen đáp ứng cả sáu chỗ và màn hình; Trúc và Mai không phải phương án thay thế tương đương. Luồng không cải thiện tỷ lệ hoàn tất bằng cách âm thầm hạ yêu cầu của người dùng.
2. **Cho xem lại trước cam kết:** Văn phòng, ngày giờ và múi giờ được trình bày cùng lựa chọn vì mỗi trường đều có thể làm cuộc họp thất bại nếu sai. Mẫu [Check answers của GOV.UK](https://design-system.service.gov.uk/patterns/check-answers/) là nguồn tham khảo cho bước xem lại và sửa dữ liệu trước khi gửi, không phải lý do buộc mọi sản phẩm có cùng số màn hình.
3. **Tách yêu cầu khỏi kết quả:** Hai mã và hai thông điệp giảm nguy cơ coi trạng thái đang gửi là đã đặt. Trang hoàn tất và nơi tìm lại tham khảo nguyên tắc thông báo kết quả và bước tiếp theo trong [Confirmation pages của GOV.UK](https://design-system.service.gov.uk/patterns/confirmation-pages/).
4. **Phục hồi mà không đánh đổi an toàn:** Giữ tiêu chí giúp chọn lại nhanh; kiểm tra quyền và khả dụng mới ngăn dùng dữ liệu cũ; bản nháp không tồn tại sau đăng xuất trên thiết bị chung. Đây là các quyết định minh họa, cần xác minh với kỹ thuật và thử mức dễ hiểu với người dùng.

## Lỗi thường gặp và cách sửa

| Lỗi | Vì sao gây hại | Hướng sửa |
|---|---|---|
| Bắt đầu từ danh sách màn hình | Bỏ sót mục tiêu và trạng thái không có màn hình riêng | Viết tác vụ, điều kiện trước và kết quả trước |
| Chỉ vẽ đường đi thành công | Nhóm tự ứng biến lỗi khi triển khai | Bổ sung nhánh thay thế, lỗi, thoát và khôi phục |
| Dùng nút “Tiếp tục” ở mọi nơi | Người dùng không biết cam kết tiếp theo | Đặt nhãn theo hành động có ý nghĩa, như “Xem phòng” hoặc “Xác nhận đặt” |
| Giấu điều kiện đến sau xác nhận | Người dùng quyết định khi chưa đủ thông tin | Đưa điều kiện có thể thay đổi lựa chọn lên trước cam kết |
| Xem danh sách cũ là sự thật hiện tại | Tạo kỳ vọng sai khi tài nguyên thay đổi | Nêu mức chắc chắn và kiểm tra lại tại thời điểm phù hợp |
| Đồng nhất mất kết nối với thất bại | Dễ khiến người dùng gửi lại và tạo trùng | Thiết kế trạng thái chưa xác định và đối chiếu yêu cầu |
| Không có nơi tìm lại | Người dùng phải ghi nhớ hoặc chụp màn hình | Cung cấp điểm truy cập kết quả sau khi rời luồng |
| Tự thay lựa chọn của người dùng | Có thể đạt thao tác nhưng sai mục tiêu | Gợi ý rõ khác biệt và để người dùng quyết định |
| Đưa mọi quy tắc vào sơ đồ | Sơ đồ khó đọc và dễ lệch với mô tả | Giữ luồng ở mức tác vụ, đưa tổ hợp vào bảng quyết định |
| Chốt thiết kế vì ít nhấp hơn | Bỏ qua độ chính xác và khả năng phục hồi | Đo hoàn tất đúng mục tiêu, lỗi và thời gian có ngữ cảnh |

## Bài thực hành

Các bài độc lập, sắp từ xác định tác vụ đến xử lý ngoại lệ và tổng hợp. Dữ kiện đều giả định; không cần viết mã hay dựng giao diện hoàn chỉnh.

### Bài 1. Viết tác vụ thay vì liệt kê màn hình

**Đầu vào:** Ứng dụng thư viện cho thành viên đã đăng nhập đặt bàn học cá nhân trong một ngày đã chọn. Người dùng bắt đầu từ lịch hoặc mục “Đặt bàn”; chọn một bàn và một khoảng giờ. Chỉ khi dịch vụ xác nhận lưu mới có chỗ; kết quả có mã đặt và tìm lại trong “Lịch đặt của tôi”. Sửa/hủy là tác vụ khác.

**Đầu ra:** Viết hợp đồng tác vụ có người thực hiện, mục tiêu, hai điểm vào, điều kiện trước, dữ liệu nhập, điều kiện hoàn thành và ngoài phạm vi. Viết tiếp một đường đi chính bằng 5–7 bước hành động/kết quả, không dùng tên thành phần giao diện làm tên bước.

### Bài 2. Chọn thông tin đúng thời điểm

**Đầu vào:** Một dịch vụ đặt phòng có văn phòng Đông dùng UTC+7 và văn phòng Tây dùng UTC+8. Bản nháp đang chọn Đông, phòng D1, ngày 18/12/2026, 09:00–10:00 giờ văn phòng. Người dùng đổi sang Tây và vẫn muốn 09:00–10:00 theo giờ địa phương của Tây. Mỗi phòng chỉ thuộc một văn phòng; chưa có dữ liệu khả dụng của Tây.

**Đầu ra:** Lập bảng ba thời điểm “sau đổi văn phòng”, “chọn phòng mới”, “trước gửi”, nêu thông tin cần hiện, dữ liệu giữ, dữ liệu bị vô hiệu và việc phải kiểm tra lại. Viết một thông báo ngắn giải thích thay đổi, không tự coi D1 hoặc khả dụng cũ là hợp lệ tại Tây.

### Bài 3. Phân loại trạng thái và hành động khôi phục

**Đầu vào:** Xét riêng từng lần dùng sau: A tải thành công nhưng không có phòng theo tiêu chí; B tải danh sách thất bại trước khi gửi đặt; C đã gửi yêu cầu REQ-027 rồi mất kết nối, chưa có kết luận; D REQ-027 đã được đối chiếu và có đặt chỗ BK-027; E đối chiếu REQ-027 xác nhận không tạo đặt chỗ do xung đột.

**Đầu ra:** Với mỗi trường hợp, ghi trạng thái, thông điệp một câu và hành động tiếp theo. Chỉ rõ trường hợp nào được quay lại chọn và gửi sau kiểm tra mới, trường hợp nào phải tiếp tục theo dõi cùng yêu cầu; không suy diễn C thành D hoặc E.

### Bài 4. Thiết kế bảng quyết định và kiểm tra quy tắc

**Đầu vào:** Dịch vụ đặt phòng học nhóm chỉ cho thành viên có quyền tạo mới. Khoảng giờ hợp lệ khi giờ kết thúc sau giờ bắt đầu; phòng phải đủ chỗ và còn trống lúc xử lý. Kiểm tra quyền trước dữ liệu, sau đó kiểm tra phù hợp/khả dụng. Chỉ lưu thành công mới báo xác nhận; sau gửi có thể chưa biết kết quả. Không có quy tắc phê duyệt hay thanh toán.

**Đầu ra:** Lập bảng quyết định cho năm nhóm kết quả: không có quyền; dữ liệu sai; phòng không phù hợp/không trống; đã lưu; chưa rõ sau gửi. Nêu hành động và dữ liệu giữ lại cho mỗi hàng. Viết hai tiêu chí Given–When–Then cho thao tác gửi lặp và mất kết nối; giải thích vì sao khóa nút đơn thuần chưa chứng minh quy tắc chống trùng.

### Bài 5. Tổng hợp luồng đặt phòng họp

Dùng đúng tình huống giả định đặt phòng họp của bài. Nhân viên cần phòng cho sáu người từ 10:00 đến 11:00 tại một văn phòng, có màn hình. Người dùng có thể bắt đầu từ lịch hoặc từ danh sách phòng. Khả dụng có thể thay đổi trước khi xác nhận, và kết nối có thể gián đoạn sau khi gửi yêu cầu.

Hãy tạo các đầu ra sau:

1. Hợp đồng tác vụ gồm người thực hiện, điều kiện trước, mục tiêu, điểm vào và điều kiện hoàn thành.
2. Luồng có đường đi chính cùng ít nhất bốn nhánh: dữ liệu sai, không có kết quả, xung đột lúc đặt và chưa rõ kết quả sau khi gửi.
3. Bảng thông tin cần có tại ba thời điểm: chọn phòng, trước xác nhận và sau gửi.
4. Một bảng quyết định cho thời điểm xác nhận, làm rõ trường hợp không đủ quyền.
5. Quy tắc quay lại hoặc tiếp tục sau gián đoạn, bao gồm dữ liệu giữ lại và dữ liệu phải kiểm tra mới.
6. Hai giả định thiết kế cần kiểm chứng và cách thu bằng chứng cho mỗi giả định.

Không cần vẽ giao diện hoàn chỉnh. Nếu thêm quy tắc ngoài đề như giới hạn thời lượng đặt hoặc cơ chế phê duyệt, hãy ghi đó là giả định mới, không trình bày như dữ kiện đã có.

## Đáp án gợi ý

<details>
<summary>Đáp án Bài thực hành: bài 1–5</summary>

### Bài 1. Hợp đồng tác vụ và đường đi chính

- **Người thực hiện:** thành viên đã đăng nhập. **Mục tiêu:** có bàn học cho khoảng đã chọn, không chỉ gửi biểu mẫu.
- **Điểm vào:** lịch hoặc Đặt bàn. **Điều kiện trước:** đã xác thực; dịch vụ phải kiểm tra điều kiện tạo đặt tại lúc xử lý, không mặc định dữ liệu cũ luôn đúng.
- **Dữ liệu:** ngày, khoảng giờ, bàn đã chọn; danh tính từ phiên đã xác thực. **Hoàn thành:** nhận kết quả lưu xác nhận, có mã và tìm lại được trong Lịch đặt của tôi. **Ngoài phạm vi:** sửa/hủy đặt đã xác nhận.
- **Luồng sáu bước:** chọn ngày/giờ → tìm bàn phù hợp → chọn bàn → xem lại và sửa nếu cần → gửi, nhận trạng thái xử lý → nhận xác nhận và tìm lại đặt bàn.

Cách viết này kiểm chứng được bằng kết quả của tác vụ. “Mở màn hình thành công” chưa đủ vì chưa chứng minh dịch vụ đã giữ bàn cho người dùng.

### Bài 2. Thông tin và dữ liệu phụ thuộc

| Thời điểm | Cần hiện | Giữ và làm mới |
|---|---|---|
| Sau đổi văn phòng | Tây, UTC+8, 18/12/2026, 09:00–10:00 theo giờ Tây; yêu cầu chọn phòng lại | Giữ ngày và giờ địa phương đúng ý định đề bài; bỏ D1 và mọi khả dụng của Đông, chưa có lựa chọn phòng mới |
| Chọn phòng mới | Phòng thuộc Tây, sức chứa/thiết bị nếu có dữ kiện, thời gian áp dụng và kết quả tìm | Tải danh mục và khả dụng của Tây; không suy từ dữ liệu Đông |
| Trước gửi | Tây, phòng mới, ngày, giờ bắt đầu/kết thúc và UTC+8 | Kiểm tra lại đầu vào, quyền và khả dụng khi xử lý; không bảo đảm bằng kết quả vừa tải |

Thông báo mẫu: “Đã đổi sang văn phòng Tây (UTC+8), giữ 09:00–10:00 theo giờ Tây. Vui lòng chọn lại phòng; kết quả của văn phòng Đông không còn áp dụng.” Không tự chuyển thành 10:00–11:00 vì đề đã nói người dùng muốn giữ giờ địa phương, không phải giữ cùng thời điểm tuyệt đối.

### Bài 3. Năm trường hợp có năm đường xử lý

| Trường hợp | Trạng thái và thông điệp mẫu | Tiếp theo |
|---|---|---|
| A | Rỗng: “Chưa có phòng đáp ứng các tiêu chí này.” | Giữ tiêu chí, cho sửa rồi tìm lại hoặc dừng; chưa gửi đặt nên không có yêu cầu cần đối chiếu |
| B | Lỗi tải: “Chưa tải được danh sách, hãy thử tải lại.” | Giữ tiêu chí, tải lại; không tuyên bố hết phòng vì chưa có dữ liệu |
| C | Chưa xác định: “REQ-027 chưa có kết quả xác nhận.” | Đối chiếu cùng REQ-027 và cung cấp nơi tìm lại/hỗ trợ, không gửi mới khi chưa rõ |
| D | Đã xác nhận: “Đặt chỗ BK-027 đã được xác nhận.” | Hiện thông tin đặt chỗ và nơi tìm lại; không tạo yêu cầu thay thế |
| E | Đã có kết luận chưa đặt: “Yêu cầu không tạo đặt chỗ vì phòng vừa hết trống.” | Giữ tiêu chí, cho chọn lại và chỉ gửi sau kiểm tra mới |

A và E đều có thể dẫn về chọn lại, nhưng E là kết quả của yêu cầu đã gửi còn A chỉ là kết quả tìm. C phải chờ đối chiếu vì mất phản hồi không chứng minh thất bại; B chỉ nên thử lại truy vấn danh sách, không phải gửi đặt.

### Bài 4. Bảng quyết định và tiêu chí chấp nhận

| Nhóm | Điều kiện, theo thứ tự ưu tiên | Hành động và dữ liệu giữ |
|---|---|---|
| 1 | Đã kết luận không có quyền | Không lưu; nêu giới hạn, không lộ dữ liệu trái quyền; chỉ giữ bản nháp trong phạm vi được phép |
| 2 | Có quyền, giờ kết thúc không sau giờ bắt đầu | Không lưu; chỉ rõ giờ cần sửa và giữ các trường hợp lệ |
| 3 | Có quyền, giờ hợp lệ, phòng thiếu chỗ hoặc không trống | Không lưu; nêu lý do tương ứng và giữ tiêu chí để chọn lại |
| 4 | Đủ điều kiện và đã lưu thành công | Xác nhận, hiển thị mã đặt, phòng và giờ; lưu liên kết kết quả để tìm lại |
| 5 | Sau gửi chưa có kết luận đáng tin cậy | Chưa kết luận thành công/thất bại; giữ tham chiếu và theo dõi cùng yêu cầu |

Hàng 5 mô tả mức hiểu biết tạm thời, không phải một điều kiện nghiệp vụ cạnh tranh với các hàng đã có kết luận.

- **Gửi lặp:** Given một ý định đặt đang xử lý có tham chiếu; When người dùng kích hoạt gửi lại cho cùng ý định; Then không tạo thêm đặt chỗ và dẫn về cùng kết quả. Khóa nút chỉ là phản hồi giao diện, không bao phủ tải lại trang, nhiều thiết bị hoặc xử lý lặp ở dịch vụ; cần kiểm chứng hành vi với kỹ thuật.
- **Mất kết nối:** Given yêu cầu đã gửi nhưng chưa nhận kết quả; When kết nối gián đoạn rồi người dùng quay lại; Then đối chiếu cùng tham chiếu, chỉ báo thành công khi có xác nhận và không tạo mới lúc còn chưa rõ. Quy tắc này tránh đánh đồng lỗi truyền phản hồi với lỗi lưu.

### Bài 5. Bộ đặc tả tổng hợp và lý do lựa chọn

1. **Hợp đồng:** nhân viên đã xác thực và có quyền tại văn phòng; vào từ lịch hoặc danh sách; cần sáu chỗ có màn hình 10:00–11:00 UTC+7 trong ngày đã chọn. Hoàn tất khi có mã đặt xác nhận và nơi tìm lại, không phải sau nhấn nút.
2. **Luồng:** nhập nhu cầu → kiểm tra → tìm phòng → chọn → xem lại → gửi → xác nhận → tìm lại. Giờ sai quay về trường liên quan; không có kết quả cho đổi tiêu chí; xung đột giữ tiêu chí và tìm lại; chưa rõ sau gửi đối chiếu cùng yêu cầu. Các nhánh này không được gộp vào thông báo lỗi chung vì cách phục hồi khác nhau.
3. **Thông tin:** khi chọn cần văn phòng, thời gian/múi giờ, sức chứa và màn hình; trước gửi cần tóm tắt đúng lựa chọn, điều kiện và cách sửa; sau gửi cần phân biệt đang xử lý, chưa rõ và đã xác nhận. Chỉ kết quả cuối mới có căn cứ cho người dùng dựa vào đặt chỗ.
4. **Quyết định:** không đủ quyền thì dừng tạo mới; có quyền nhưng dữ liệu sai thì sửa; dữ liệu đúng nhưng xung đột thì chọn lại; đã lưu thì xác nhận; chưa biết sau gửi thì đối chiếu. Thứ tự kiểm tra quyền trước thông tin tài nguyên ngăn lộ dữ liệu ngoài phạm vi.
5. **Khôi phục:** giữ phần nhập hợp lệ, tiêu chí khi xung đột và tham chiếu sau gửi; kiểm tra lại quyền, khả dụng và dữ liệu phụ thuộc khi đổi văn phòng/giờ. Có thể giả định bản nháp trong phiên và xóa khi đăng xuất như sản phẩm mẫu, nhưng phải ghi là quyết định bổ sung; thời hạn lưu yêu cầu đã gửi cần được nhóm xác định riêng.
6. **Kiểm chứng:** thử nguyên mẫu để quan sát người dùng có diễn giải đúng “đang xử lý” và tìm lại được kết quả sau khi rời luồng không; kiểm tra với kỹ thuật tình huống gửi lặp và đối chiếu sau mất kết nối để xác minh không tạo trùng. Không dùng nguyên mẫu để tuyên bố hệ thống thật xử lý đồng thời chính xác.

Khi tự đối chiếu, một lời giải có cơ sở còn thể hiện được:

- Hai điểm vào có thể dẫn đến cùng tác vụ, nhưng dữ liệu được điền sẵn phải hiển thị và kiểm tra được.
- Người dùng biết thời gian, văn phòng, sức chứa và thiết bị của phương án họ chọn.
- Không có phòng và không tải được danh sách là hai trạng thái riêng.
- Trước khi xác nhận, người dùng có thể sửa thông tin mà không bị mất dữ liệu không liên quan.
- Kết quả thành công chỉ xuất hiện sau xác nhận đáng tin cậy từ hệ thống.
- Nếu xung đột, tiêu chí được giữ để chọn lại; không tự đổi sang một phòng khác rồi hoàn tất.
- Nếu kết quả chưa rõ, trải nghiệm theo dõi cùng yêu cầu và cung cấp nơi tìm lại, thay vì thúc người dùng gửi mới.
- Không đủ quyền dẫn đến giải thích và lựa chọn phù hợp, không tạo cảm giác có thể khắc phục bằng cách nhấn lại nhiều lần.
- Giả định về cách hiểu được thử với người dùng; giả định về xử lý yêu cầu được xác minh cùng kỹ thuật.

Có thể có nhiều cấu trúc màn hình đúng. Điều cần bảo vệ là mục tiêu, tính nhất quán của trạng thái, thông tin tại thời điểm quyết định và khả năng phục hồi khi điều kiện thay đổi.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một sơ đồ nối đủ tất cả màn hình vẫn có thể thiếu luồng tác vụ?
2. “Phòng trống” khác “đặt chỗ đã xác nhận” về thời điểm và mức chắc chắn như thế nào?
3. Khác biệt giữa lựa chọn của người dùng và kiểm tra của hệ thống là gì? Nêu một ví dụ cho mỗi loại.
4. Khi nào nên đưa một điều kiện vào bảng quyết định thay vì nhồi thêm nhánh vào sơ đồ?
5. Nếu phiên bản mới tăng số lần nhấn “Xác nhận” nhưng không tăng đặt chỗ đúng nhu cầu, có thể kết luận luồng tốt hơn không? Vì sao?
6. Kết quả thử nguyên mẫu có chứng minh được rằng sản phẩm thật không tạo đặt chỗ trùng không? Cần bổ sung bằng chứng nào?

<details>
<summary>Đáp án Câu hỏi tự kiểm tra: câu 1–6</summary>

1. Một màn hình chứa nhiều trạng thái, và một tác vụ có thể đi qua nhiều điểm vào. Nếu sơ đồ không nêu điều kiện chuyển, dữ liệu cần biết, ngoại lệ và kết quả, nhóm vẫn không biết cách xử lý khi người dùng không đi đúng đường chính.
2. “Phòng trống” là kết quả kiểm tra theo thời điểm, khoảng giờ và tiêu chí; nó có thể đổi trước lúc gửi. “Đã xác nhận” là kết quả đã lưu được dịch vụ xác nhận, có thông tin để dựa vào và tìm lại; vì vậy không thể dùng hai nhãn thay nhau.
3. Người dùng quyết định chấp nhận đánh đổi, chẳng hạn đổi giờ hay chọn phòng khác. Hệ thống kiểm tra điều nó có trách nhiệm xác định, chẳng hạn quyền đặt hoặc kết quả yêu cầu đã gửi; đẩy việc này cho người dùng sẽ bắt họ đoán một sự thật họ không thể biết.
4. Khi nhiều điều kiện kết hợp, có ưu tiên hoặc dẫn đến phản hồi khác nhau, bảng làm rõ từng tổ hợp và hạn chế chồng lấn. Sơ đồ vẫn giữ đường đi và kết quả chính; hai tài liệu cần dùng cùng tên trạng thái để không lệch nhau.
5. Chưa thể kết luận. Nhấn nút chỉ là hành động, có thể tăng vì gửi lặp hoặc người dùng không hiểu trạng thái; cần xem xác nhận đúng nhu cầu, lỗi, phục hồi, thời gian và bối cảnh nguồn cung để đánh giá giá trị.
6. Không. Nguyên mẫu kiểm tra cách hiểu và hành vi tương tác, không thực thi đầy đủ xử lý đồng thời. Cần kiểm chứng hệ thống với kỹ thuật về gửi lặp, mất phản hồi và đối chiếu cùng yêu cầu, rồi quan sát dữ liệu vận hành; hai loại bằng chứng trả lời hai câu hỏi khác nhau.

</details>

## Checklist nghiệm thu

- [ ] Hợp đồng tác vụ ghi rõ người thực hiện, điểm vào, điều kiện trước, kết quả hoàn thành và ngoài phạm vi; không dùng nhấn nút làm điều kiện thành công.
- [ ] Mỗi nhánh trong sơ đồ có điều kiện, kết quả và hành động tiếp theo; các tên trạng thái khớp bảng quyết định.
- [ ] Người dùng thấy văn phòng, ngày giờ và múi giờ tại bước chọn và trước gửi; giá trị mặc định được kiểm tra hoặc sửa được.
- [ ] Các điều kiện có thể thay đổi quyết định, như sức chứa và thiết bị, xuất hiện trước cam kết; không tự giảm nhu cầu khi thiếu phòng.
- [ ] Bảng quyết định phân biệt quyền, hợp lệ, phù hợp/khả dụng, xác nhận và chưa rõ; nêu thứ tự xử lý khi nhiều điều kiện cùng sai.
- [ ] Có đường phục hồi riêng cho không có kết quả, lỗi tải và chưa rõ sau gửi, với dữ liệu giữ lại và kiểm tra mới tương ứng.
- [ ] Gửi lặp và gián đoạn sau gửi dẫn về cùng yêu cầu; có tiêu chí kiểm chứng chống trùng cùng kỹ thuật, không chỉ khóa nút.
- [ ] Quy tắc đổi văn phòng/giờ, quay lại, bỏ bản nháp và rời khi đang xử lý không dùng cùng nhãn “Hủy” cho các hậu quả khác nhau.
- [ ] Trang kết quả có bằng chứng xác nhận và nơi tìm lại; tham chiếu không cho phép người khác xem thông tin ngoài quyền; quy tắc lưu/xóa bản nháp được ghi rõ.
- [ ] Thông báo lỗi chỉ trường cần sửa và không chỉ dựa vào màu; thử tác vụ kiểm tra được cách hiểu trạng thái và khả năng tìm lại, còn đo lường phân biệt thao tác với kết quả.

## Tóm tắt

Thiết kế user flow bắt đầu từ mục tiêu và kết quả, rồi nối hành động của người dùng với phản hồi, dữ liệu và quy tắc của hệ thống. Kiến trúc thông tin giúp họ tìm đúng nơi; thông tin tại từng bước giúp họ chọn đúng; điểm quyết định rõ ràng giúp nhóm xử lý nhất quán cả thành công lẫn ngoại lệ.

Một luồng đủ tốt để đưa vào kiểm chứng cần trả lời được bốn câu hỏi: **người dùng đang cố đạt điều gì, họ cần biết gì ngay lúc này, điều kiện nào quyết định bước tiếp theo, và họ tiếp tục thế nào khi chưa đạt kết quả?** Khi bốn câu hỏi này còn mơ hồ, thêm màn hình hoặc giảm thao tác chưa giải quyết được vấn đề thiết kế.

## Tài liệu tham khảo

1. [GOV.UK Design System — Check answers](https://design-system.service.gov.uk/patterns/check-answers/)
   Tra cứu cách cho người dùng xem lại và sửa thông tin trước khi gửi; dùng để đối chiếu bước kiểm tra trước cam kết.
2. [GOV.UK Design System — Confirmation pages](https://design-system.service.gov.uk/patterns/confirmation-pages/)
   Tra cứu thông tin xác nhận hoàn tất, mã tham chiếu, bước tiếp theo và cách hỗ trợ người quay lại kết quả sau giao dịch.
3. [W3C WAI — Forms Tutorial: User Notification](https://www.w3.org/WAI/tutorials/forms/notifications/)
   Tra cứu phản hồi thành công/lỗi, nội dung chỉ dẫn sửa lỗi và cách giúp người dùng nhận biết kết quả gửi biểu mẫu một cách dễ tiếp cận.
