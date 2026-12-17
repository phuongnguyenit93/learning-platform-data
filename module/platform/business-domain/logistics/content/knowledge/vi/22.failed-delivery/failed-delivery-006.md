# Xử lý người nhận yêu cầu giữ hàng hoặc nhận tại điểm

> **Trọng tâm bài học:** Chuyển yêu cầu giữ hàng hoặc nhận tại điểm thành chỉ dẫn có thẩm quyền, phạm vi từng kiện, thời hạn và điều kiện bàn giao kiểm chứng được. **Nguyên tắc cốt lõi:** Phê duyệt phương án không thay thế bằng chứng kiện đã đến điểm, người nhận đã lấy hàng hoặc COD đã được thu và đối soát.

## Mục tiêu học tập

- Phân biệt yêu cầu giữ, vị trí kiện, kết quả lần giao và lượt nhận tại điểm để không đóng nhầm cả vận đơn.
- Thiết kế điều kiện duyệt, chuyển trách nhiệm và thông báo sẵn sàng theo từng kiện và phiên bản chỉ dẫn.
- Tính COD phải thu của lượt nhận một phần và tách chênh lệch thu khỏi chênh lệch nộp tiền.
- Kiểm chứng nhật ký quét khi gửi lại, mất mạng hoặc cập nhật sai thứ tự mà không tăng tồn hay kéo lùi trạng thái.
- Viết tiêu chí nghiệm thu cho xác thực người nhận, hết hạn giữ và chuyển luồng xử lý tiếp có bằng chứng.

## 1. Bài toán nghiệp vụ

Sau một lần giao không thành công, người nhận có thể đề nghị: “Giữ giúp đến chiều mai”, “Đừng giao tiếp, tôi ra bưu cục lấy” hoặc “Chuyển đến điểm gần cơ quan”. Những câu này không đồng nghĩa với việc đã đổi địa điểm giao thành công, hàng đã có tại điểm hay nghĩa vụ thu hộ đã kết thúc.

Bài toán của đơn vị logistics là chuyển mong muốn đó thành một phương án có thể thực hiện, xác định rõ:

- Kiện nào được giữ, giữ ở đâu và đến thời điểm nào.
- Ai có quyền yêu cầu, ai duyệt và ai đang chịu trách nhiệm vật lý với kiện.
- Có cần điều chuyển, phí bổ sung hoặc chấp thuận từ người gửi hay không.
- Khi nào được thông báo hàng sẵn sàng nhận và người nào được nhận.
- Thu bao nhiêu COD, dùng bằng chứng nào để xác nhận bàn giao và đối soát tiền.
- Hết hạn mà chưa nhận thì tiếp tục xử lý theo quyết định nào.

**Điểm cốt lõi:** yêu cầu giữ hàng là một chỉ dẫn xử lý có điều kiện; chỉ dẫn đó không tự tạo ra bằng chứng nhập điểm, bằng chứng giao hàng hoặc bằng chứng thu tiền.

Bài học tập trung vào phân tích nghiệp vụ kho, điều phối và giao nhận. Các mã, mốc giờ, số tiền và chính sách dưới đây là dữ liệu minh họa cho hàng hóa thông thường trong một quy trình được phép. Chúng không phải chính sách mặc định của mọi đơn vị vận chuyển.

Sau bài học, người học cần mô tả được quy trình giữ hàng và nhận tại điểm theo từng kiện; thiết kế điều kiện chuyển trạng thái; nối được nhật ký quét mã, bằng chứng giao hàng và bảng kê COD; đồng thời viết tiêu chí nghiệm thu cho các ngoại lệ vận hành.

## 2. Phân biệt đối tượng trước khi phân tích trạng thái

| Đối tượng | Ý nghĩa trong bài toán | Điều không được suy diễn |
|---|---|---|
| Đơn hàng | Cam kết thương mại giữa người mua và người bán, có thể gồm nhiều dòng hàng | Một kiện được nhận không có nghĩa toàn bộ đơn đã hoàn tất |
| Kiện hàng | Đơn vị vật lý được đóng gói, gắn mã và bàn giao qua các bên | Yêu cầu trên vận đơn không thay thế việc xác nhận từng kiện có mặt tại điểm |
| Vận đơn | Hồ sơ vận chuyển dùng để liên kết dịch vụ, người gửi, người nhận, các kiện và chỉ dẫn | Một mã vận đơn không nhất thiết chỉ có một kiện |
| Lần giao | Một lần thực hiện giao theo phạm vi, thời gian và kết quả xác định | Chấp nhận yêu cầu giữ hàng không phải một lần giao thành công hoặc thất bại mới |
| Yêu cầu giữ/nhận tại điểm | Đề nghị thay đổi cách xử lý, có người yêu cầu, phiên bản và kết quả phê duyệt | “Đã tiếp nhận” không đồng nghĩa “đã chấp thuận” |
| Lượt nhận tại điểm | Lần người nhận thực hiện thủ tục để nhận một tập kiện tại điểm | Kiện được chuyển vào điểm chưa phải được bàn giao cho người nhận |
| Bàn giao trách nhiệm | Sự kiện chuyển quyền quản lý vật lý giữa nhân viên, tuyến, kho hoặc điểm | Bàn giao nội bộ không thay cho bằng chứng giao cho người nhận |

Một đơn có thể được tách thành nhiều vận đơn; một vận đơn cũng có thể quản lý nhiều kiện tùy thiết kế. BA phải xác nhận cấu trúc thật của đơn vị triển khai, không dùng chung một trường “trạng thái đơn” để thay cho tất cả các đối tượng này.

Ví dụ, vận đơn có hai kiện: kiện A đã được người nhận lấy, kiện B vẫn ở điểm. Kết quả đúng phải thể hiện phần đã bàn giao và phần còn giữ, không chuyển cả vận đơn sang “đã giao đủ”. Nếu đơn vị không cho nhận tách kiện, hệ thống phải chặn bàn giao một phần thay vì ngầm coi việc tách là hợp lệ.

## 3. Ba phương án dễ bị gọi chung là “giữ hàng”

### 3.1. Giữ tại cơ sở đang quản lý

Kiện được đưa vào khu giữ của kho hoặc điểm có thẩm quyền, ngừng đưa vào chuyến giao mới trong khoảng thời gian đã duyệt. Địa chỉ giao có thể không đổi. Đến hạn, hệ thống chỉ đưa kiện vào hàng đợi để quyết định giao lại hoặc xử lý tiếp, không mặc nhiên coi kiện đã được xếp lên xe.

Nếu kiện đang trên xe, chấp nhận giữ hàng không làm vị trí kiện đổi thành kho. Cần chỉ dẫn hồi về cơ sở, bàn giao và quét nhận thực tế. Không dùng việc nhân viên mang hàng theo mình qua nhiều ca như một hình thức giữ hàng không có kiểm soát trách nhiệm.

### 3.2. Nhận tại điểm đang quản lý kiện

Người nhận muốn đến cơ sở nơi kiện đã nằm sẵn. Có thể không phát sinh chặng điều chuyển, nhưng vẫn phải kiểm tra cơ sở có phục vụ nhận hàng, loại hàng có phù hợp, thời gian mở cửa, khả năng thu COD và quy tắc xác thực người nhận.

Một kho trung chuyển không tự động trở thành điểm nhận công khai chỉ vì có kiện trong kho.

### 3.3. Chuyển sang một điểm khác để nhận

Đây là thay đổi có thêm vận chuyển nội bộ. Cần có điểm đích được duyệt, kế hoạch chuyển, bảng kê bàn giao, xác nhận xuất ở nơi đi và xác nhận nhập ở nơi đến.

Người nhận chọn điểm P07 chỉ tạo ra **điểm mong muốn**. Điểm P07 chỉ trở thành **điểm phục vụ đã duyệt** sau khi kiểm tra điều kiện. Kiện chỉ **sẵn sàng nhận tại P07** sau khi có bằng chứng nhận vật lý hợp lệ và các điều kiện bàn giao đã đủ.

Nếu không thể đáp ứng đúng điểm hoặc đúng hạn, phải trả kết quả không chấp thuận hoặc phương án khác để người có quyền quyết định lựa chọn. Không âm thầm đổi sang điểm xa hơn rồi thông báo như yêu cầu ban đầu đã được đáp ứng.

## 4. Quyền quyết định và các điều kiện cần xác nhận

Không nên xây quy tắc “người nhận nói gì cũng làm” hoặc “mọi thay đổi đều phải hỏi người gửi”. Quyền thay đổi cần theo hợp đồng dịch vụ, loại yêu cầu và phạm vi ảnh hưởng.

| Vai trò | Trách nhiệm cần làm rõ |
|---|---|
| Người nhận/người được ủy quyền hợp lệ | Đề nghị phương án, xác thực yêu cầu, đến nhận và thực hiện nghĩa vụ thanh toán thuộc phạm vi được phép |
| Người gửi/chủ tài khoản vận chuyển | Quyết định các thay đổi thuộc quyền của họ, như điều chỉnh COD hoặc chấp thuận nhận một phần nếu dịch vụ yêu cầu |
| Chăm sóc khách hàng | Ghi nhận đúng yêu cầu, kiểm tra quyền, truyền đạt điều kiện và kết quả; không tự xác nhận kiện có tại điểm |
| Điều phối | Kiểm tra tuyến, trạng thái thực tế, hạn xử lý; phát chỉ dẫn giữ hoặc điều chuyển và thu hồi chỉ dẫn cũ khi cần |
| Nhân viên giao nhận | Ghi nhận kết quả lần giao, bảo quản và bàn giao kiện thực tế; không tự giảm COD để thuận tiện giao |
| Kho/điểm nhận | Nhận kiện, xác nhận ngoại quan và số lượng, quản lý vị trí lưu, kiểm tra điều kiện nhận và lập bằng chứng bàn giao |
| Bộ phận đối soát COD | Đối chiếu khoản phải thu, khoản đã thu, bảng kê nộp tiền và phần chênh lệch; không sửa trạng thái giao để làm khớp sổ |

Trước khi duyệt, BA cần đưa các câu hỏi sau thành quy tắc có nguồn chịu trách nhiệm:

1. Những ai được yêu cầu giữ, đổi điểm, hủy yêu cầu hoặc gia hạn? Cần xác thực thế nào theo từng kênh?
2. Điểm nào nhận loại kiện này? Có giới hạn kích thước, tải chứa, tình trạng hàng hay khả năng thu COD không?
3. Hạn giữ tính từ lúc chấp thuận, lúc nhập điểm hay lúc thông báo sẵn sàng? Có giới hạn tối đa và giờ chốt không?
4. Có được nhận một phần không? Phần COD của từng kiện được xác định bằng nguồn nào?
5. Thay đổi có phát sinh phí? Ai thanh toán, ai phải chấp thuận trước khi thực hiện?
6. Chỉ tiêu giao hàng nào tiếp tục chạy, chỉ tiêu nào được tạm dừng theo thỏa thuận? Ghi nhận lý do và mốc bắt đầu/kết thúc ra sao?
7. Khi kiện đã lên chuyến hoàn hoặc đã được nhận, còn được đổi phương án không? Ai giải quyết trường hợp vượt quyền?

Nếu chưa xác định được quyền hoặc nghĩa vụ tiền, yêu cầu phải ở trạng thái chờ xử lý với lý do cụ thể. Không báo “đã giữ thành công” chỉ để kết thúc cuộc trao đổi.

## 5. Hồ sơ yêu cầu và dữ liệu tối thiểu

Một yêu cầu cần liên kết được đến các kiện thực sự chịu tác động, thay vì chỉ lưu ghi chú tự do trên hồ sơ khách hàng.

| Nhóm | Dữ liệu nghiệp vụ cần có |
|---|---|
| Nhận diện | Mã yêu cầu, vận đơn, danh sách kiện, mã lần giao liên quan nếu có |
| Nguồn và quyền | Kênh tiếp nhận, thời điểm, người yêu cầu, kết quả kiểm tra quyền, người ghi nhận |
| Nội dung | Giữ chờ giao lại hay nhận tại điểm; điểm mong muốn; thời gian mong muốn; có nhận một phần hay không |
| Quyết định | Chấp thuận/từ chối/chờ; người hoặc quy tắc quyết định; lý do; thời điểm quyết định; phiên bản |
| Phương án đã duyệt | Điểm thực hiện, hạn giữ có múi giờ, danh sách kiện được duyệt, điều kiện nhận, phí và bên chịu phí nếu có |
| Liên kết thực thi | Chỉ dẫn điều phối, bảng kê chuyển, sự kiện quét nhận, vị trí lưu, thông báo đã gửi |
| Kết thúc | Các lượt nhận, bằng chứng giao, COD liên quan, kiện còn lại, lý do hết hạn/hủy/không thể thực hiện |

Địa chỉ hay số điện thoại do người yêu cầu nhập lại không tự động thay thế thông tin đã xác minh. Nếu việc thay đổi thông tin nằm ngoài quyền của người yêu cầu, phải dùng luồng duyệt tương ứng.

Chỉ lưu bằng chứng xác thực cần thiết. Nhân viên tại điểm nên biết kết quả kiểm tra, phạm vi được nhận và thông tin cần đối chiếu; không mặc định được xem toàn bộ lịch sử liên lạc hay bản chụp giấy tờ. Việc thu thập, hiển thị và lưu bằng chứng phải theo chính sách dữ liệu của đơn vị.

## 6. Quy trình từ tiếp nhận đến kết thúc

### Bước 1. Ghi đúng kết quả lần giao và tiếp nhận yêu cầu

Giữ nguyên kết quả đã xảy ra của lần giao trước. Nếu lần giao LG-01 thất bại do chưa liên hệ được, việc người nhận gọi lại không biến LG-01 thành thành công. Ghi một yêu cầu mới liên kết LG-01 và các kiện liên quan.

Yêu cầu giữ cũng có thể đến trước khi có lần giao thất bại. Khi đó không được tạo một lần giao thất bại giả để đủ điều kiện dùng màn hình giữ hàng.

### Bước 2. Kiểm tra điều kiện và chốt phương án

Kiểm tra quyền người yêu cầu, trạng thái vật lý, các chỉ dẫn đang hiệu lực, điểm nhận, khả năng phục vụ, thời hạn, COD và quyền nhận một phần. Kiểm tra cả lệnh hoàn hoặc sự cố đang mở.

Kết quả có thể là chấp thuận, từ chối có lý do hoặc chờ bổ sung. Một câu “đã ghi nhận” gửi người nhận cần nói rõ rằng phương án còn chờ xác nhận nếu chưa được duyệt.

### Bước 3. Phát hành chỉ dẫn vận hành và xử lý chỉ dẫn cũ

Khi được duyệt, phát hành phiên bản chỉ dẫn mới cho đúng tập kiện. Gỡ kiện khỏi việc phân công giao lại trong phạm vi được phép, hoặc yêu cầu điều phối xác nhận việc thay đổi nếu tuyến đã khóa.

Nếu tài xế đang cầm kiện và chưa nhận được chỉ dẫn, phải thể hiện “chờ tài xế xác nhận” hoặc trạng thái thực thi tương đương. Không giả định một thay đổi trên màn hình chăm sóc khách hàng đã đến được thiết bị đang mất mạng.

### Bước 4. Bàn giao vào khu giữ hoặc điều chuyển đến điểm

Ở nơi đi, lập bảng kê theo từng mã kiện. Khi đổi người giữ hoặc địa điểm, ghi bên giao, bên nhận, thời điểm, số kiện, ngoại quan và sai lệch.

Ở điểm đích, quét nhập từng kiện và ghi vị trí lưu. “Xuất chuyển đi P07” không phải “P07 đã nhận”. Nếu bảng kê có hai kiện nhưng điểm chỉ quét nhận một kiện, phần còn lại phải hiện thiếu hoặc đang trên đường, không được nhập đủ theo số tổng trên bảng kê.

### Bước 5. Xác định sẵn sàng nhận và thông báo

Chỉ một kiện đã thỏa điều kiện mới được đánh dấu sẵn sàng nhận. Tùy dịch vụ, còn cần kiểm tra nguyên vẹn, không có khóa sự cố, có số tiền phải thu hợp lệ và có hướng dẫn nhận rõ ràng.

Thông báo cần có điểm nhận chính xác, giờ phục vụ, hạn nhận, phạm vi kiện có thể nhận, điều kiện xác thực và khoản phải thanh toán. Nếu mới có một trong hai kiện, thông báo phải nói rõ điều đó hoặc chờ đủ nếu không cho nhận tách. Không dùng mẫu “đơn đã đến điểm” để che việc còn thiếu kiện.

Phân biệt thông báo đã được hệ thống chấp nhận gửi, đã phát đến kênh và đã được người nhận xác nhận đọc nếu có dữ liệu. Gửi không thành công phải có hàng đợi xử lý, không đánh dấu khách đã được báo.

### Bước 6. Thực hiện lượt nhận tại điểm

Nhân viên chọn đúng yêu cầu và quét mã kiện, kiểm tra quyền nhận còn hiệu lực, tình trạng kiện và các khóa xử lý. Xác thực người nhận theo quy trình của dịch vụ. Mã nhận hàng, nếu dùng, chỉ có giá trị trong phạm vi, thời hạn và số lần sử dụng đã quy định.

Trước bàn giao, hiển thị rõ các kiện và số tiền phải thu của lượt nhận. Thanh toán chuyển khoản phải có kết quả xác nhận theo luồng được phép; ảnh chụp màn hình chuyển tiền tự nó không nhất thiết là chứng từ xác nhận tiền đã về.

Kết thúc lượt nhận bằng bằng chứng gắn với đúng các kiện thực tế: ai nhận, nhân viên giao, điểm, thời điểm, kết quả xác thực, kết quả thu tiền và các xác nhận cần thiết. Nếu có hư hỏng, thiếu hàng hoặc người nhận từ chối, mở ngoại lệ thay vì xác nhận giao đủ.

### Bước 7. Xử lý phần còn lại và hết hạn

Sau nhận một phần, chỉ đóng giữ đối với kiện đã giao. Các kiện còn lại giữ nguyên nghĩa vụ, hạn và trách nhiệm được duyệt, trừ khi có một yêu cầu thay đổi hợp lệ khác.

Khi hết hạn, kiểm tra lại xem còn kiện tại điểm, có lượt nhận đang xử lý, giao dịch thanh toán chưa rõ kết quả, thiết bị chưa đồng bộ hoặc yêu cầu gia hạn đang được duyệt không. “Hết hạn” là căn cứ đưa vào hàng đợi xử lý tiếp, không phải bằng chứng đã hoàn về người gửi.

Nếu được quyết định hoàn, cần lệnh hoàn và chuỗi bàn giao của luồng hoàn. Chỉ đóng nghĩa vụ tương ứng khi có bằng chứng hoàn tất theo quy trình đó.

## 7. Thiết kế trạng thái theo nhiều chiều

Một trường duy nhất như `GIU_HANG` không đủ cho chăm sóc khách hàng, kho và đối soát cùng sử dụng.

| Chiều theo dõi | Ví dụ trạng thái | Câu hỏi được trả lời |
|---|---|---|
| Yêu cầu | Tiếp nhận, chờ duyệt, chấp thuận, từ chối, hủy, kết thúc | Phương án đã được ai cho phép chưa? |
| Thực thi chỉ dẫn | Chờ xác nhận, đã xác nhận, đang điều chuyển, đã vào khu giữ, ngoại lệ | Vận hành đã làm đến đâu? |
| Kiện và trách nhiệm | Trên xe, đang chuyển, tại P07, đã giao người nhận, trong luồng hoàn | Kiện ở đâu và ai chịu trách nhiệm? |
| Khả năng nhận | Chưa sẵn sàng, sẵn sàng, đang làm thủ tục, đã nhận, bị khóa | Có được bàn giao tại thời điểm này không? |
| Thu hộ | Chưa đến lượt thu, phải thu, đang xác nhận, đã thu, chênh lệch, đã đối soát | Tiền đang ở bước nào? |

Tên trạng thái có thể khác trong sản phẩm thật; sự tách biệt ý nghĩa mới là điều quan trọng. “Đã nhận tại điểm” nên được đặt tên đủ rõ để không nhầm điểm nhận kiện với người nhận lấy kiện.

### Bảng chuyển trạng thái trọng yếu

| Sự kiện | Điều kiện nghiệp vụ | Tác động được phép | Không được làm |
|---|---|---|---|
| Chấp thuận yêu cầu | Đủ quyền, phương án khả thi, không có xung đột chưa giải quyết | Kích hoạt chỉ dẫn mới và phạm vi kiện được duyệt | Tự ghi vị trí kiện là điểm đích |
| Điểm quét nhận kiện | Đúng mã kiện, đúng điểm, đúng tuyến bàn giao hoặc ngoại lệ đã được duyệt | Ghi nhận trách nhiệm, vị trí lưu, xét điều kiện sẵn sàng | Nhập đủ các kiện khác chỉ vì cùng vận đơn |
| Bàn giao cho người nhận | Đúng quyền nhận, kiện sẵn sàng, đủ bằng chứng và điều kiện tiền | Kết thúc giữ của các kiện giao, ghi lượt nhận và bằng chứng | Đóng cả vận đơn nếu còn kiện chưa giao |
| Hủy/gia hạn yêu cầu | Đúng người có quyền; kiểm tra chặng thực thi hiện tại | Tạo phiên bản quyết định mới, cập nhật phần chưa hoàn tất | Xóa lịch sử hoặc kéo kiện đã giao về trạng thái giữ |
| Đến hạn | Còn kiện chưa nhận, mốc hạn đã tới theo quy tắc | Đánh dấu hết hạn, tạo việc kiểm tra/ra quyết định tiếp | Tự ghi đã hoàn, đã mất hoặc đã giao thất bại một lần mới |
| Nhận sự kiện cũ | Xác định được thời điểm xảy ra và quan hệ với sự kiện mới hơn | Bổ sung lịch sử, kiểm tra ảnh hưởng hoặc đưa vào ngoại lệ | Ghi đè trạng thái hiện tại chỉ vì sự kiện đến sau |

Một chuỗi bình thường cho một kiện có thể được biểu diễn như sau. Đây là các mốc nghiệp vụ, không phải lý do gom mọi trạng thái vào một cột:

```mermaid
flowchart TD
    A["Yêu cầu được duyệt cho từng kiện"] --> B["Chỉ dẫn được xác nhận"]
    B --> C{"Cần chuyển điểm?"}
    C -->|Có| D["Bàn giao và vận chuyển đến điểm đã duyệt"]
    C -->|Không| E["Điểm đang giữ kiểm tra tồn và trách nhiệm"]
    D --> F["Điểm đích xác nhận nhận từng kiện"]
    E --> G{"Đủ điều kiện sẵn sàng?"}
    F --> G
    G -->|Chưa đủ| H["Khóa nhận và xử lý ngoại lệ"]
    G -->|Đủ| I["Thông báo đúng phạm vi kiện và hạn nhận"]
    I --> J{"Mở lượt nhận hợp lệ trước hạn?"}
    J -->|Có| K["Xác thực quyền nhận và hoàn tất điều kiện tiền"]
    K --> L["Bàn giao có bằng chứng cho đúng tập kiện"]
    L --> M["Đóng phần đã nhận và kiểm tra kiện còn lại"]
    J -->|Không và đã đến hạn| N["Đối chiếu tồn và kiểm tra ngoại lệ đang chờ"]
    M -->|Còn kiện khi đến hạn| N
    N --> O["Quyết định giao lại, gia hạn hoặc hoàn theo thẩm quyền"]
```

Sơ đồ không cho phép đi từ phê duyệt thẳng tới sẵn sàng nhận; nhánh hết hạn cũng dừng ở quyết định xử lý, chưa phải bằng chứng đã hoàn. Nhánh nhận hợp lệ chỉ hoàn tất khi có kết nối theo chính sách minh họa ở mục 11.

## 8. Thời hạn, SLA và thay đổi yêu cầu

### 8.1. Thời hạn phải có định nghĩa tính được

“Hết ngày mai” dễ gây tranh chấp nếu điểm đóng cửa lúc 17:00 nhưng hệ thống tính đến 23:59. Hồ sơ cần có hạn cụ thể và múi giờ; thông báo phải dùng cách diễn đạt người nhận hiểu được.

BA cần phân biệt ít nhất:

- Hạn giải quyết yêu cầu: bao lâu phải trả kết quả duyệt.
- Hạn thực thi: khi nào kiện cần được đưa đến khu giữ hoặc điểm nhận.
- Hạn giữ: đến lúc nào người nhận có thể nhận theo phương án được duyệt.
- Giờ phục vụ: điểm có thực sự mở cửa trong khoảng đó hay không.
- SLA giao và SLA hoàn: được tính, tạm dừng hoặc tiếp tục theo thỏa thuận nào.

Không tự tạm dừng SLA chỉ vì có ghi chú “khách yêu cầu giữ”. Nếu dịch vụ cho phép tạm dừng, phải lưu điều kiện đủ, mốc bắt đầu, mốc kết thúc và lý do để báo cáo không loại bỏ thời gian tùy tiện.

Nếu hàng đến điểm muộn khiến khoảng nhận thực tế không còn như cam kết, phải mở ngoại lệ và chốt phương án mới. Không tự kéo dài một hợp đồng giữ cố định hoặc quy lỗi cho người nhận chưa đến.

### 8.2. Gia hạn hoặc đổi ý là một quyết định mới

Yêu cầu gia hạn không sửa trực tiếp dấu thời gian của yêu cầu cũ. Cần có mốc hạn cũ, hạn mới, người duyệt và thời điểm hiệu lực. Những chỉ dẫn đang chạy phải được kiểm tra lại.

Ví dụ, người nhận hủy nhận tại P07 sau khi kiện đã xuất khỏi kho. Hệ thống có thể tiếp nhận đề nghị nhưng phải chuyển điều phối đánh giá khả năng chặn chuyến. Không tuyên bố hủy điều chuyển thành công trong khi kiện vẫn đang đi.

Nếu hai yêu cầu đến gần nhau từ hai kênh, phải có một phương án đang hiệu lực được xác định rõ theo phiên bản và quyền quyết định. Không để kho thấy “giữ”, tài xế thấy “giao lại” và chăm sóc khách hàng thấy “chuyển điểm” mà không có cảnh báo xung đột.

## 9. Thu hộ COD và nhận một phần

Giữ hàng không làm COD bằng không. Chuyển điểm cũng không chuyển quyền điều chỉnh số tiền cho nhân viên tại điểm.

Phải phân biệt:

1. **Khoản COD phải thu:** số tiền được phép thu theo chỉ dẫn hợp lệ.
2. **Khoản đã thu từ người nhận:** tiền thực tế được xác nhận trong từng lượt nhận.
3. **Khoản đã kê khai và nộp/đối soát:** tiền được điểm hoặc nhân viên bàn giao cho luồng tài chính.
4. **Phí bổ sung nếu có:** một nghĩa vụ khác, cần nêu bên chịu phí và không gộp lẫn vào COD khi đối soát.

Nếu cho nhận một phần, nguồn phân bổ COD phải được xác định trước: theo kiện, theo nhóm kiện bắt buộc nhận cùng hoặc theo chỉ dẫn được người có quyền duyệt. Không tự chia đều tổng COD theo số kiện, trọng lượng hoặc giá trị ước đoán của nhân viên.

Với một lượt nhận hợp lệ:

```text
COD phải thu của lượt nhận
  = tổng COD được duyệt cho các kiện giao trong lượt đó

Chênh lệch thu
  = tiền thực thu được xác nhận - COD phải thu của lượt nhận
```

Trong tình huống không có ngoại lệ thanh toán được cho phép, chênh lệch phải bằng 0 trước khi xác nhận bàn giao. Nếu không có cơ sở phân bổ cho một phần kiện, chặn nhận một phần và chuyển người có quyền quyết định. Không để thao tác viên chọn “đã giao” rồi hẹn điều chỉnh tiền sau như luồng bình thường.

Nếu phát hiện thu thiếu sau khi hàng đã được giao thực tế, giữ nguyên sự thật bàn giao, mở hồ sơ chênh lệch và xử lý trách nhiệm. Không kéo kiện trở lại “đang giữ” để che tiền thiếu. Tương tự, “đã giao” không đồng nghĩa tiền đã được nộp đầy đủ cho bộ phận đối soát.

Một dòng bảng kê COD tối thiểu phải lần được về lượt nhận, kiện, khoản phải thu, khoản thực thu, phương thức thanh toán, nhân viên/điểm thu, tham chiếu thu tiền, lần nộp và tình trạng đối soát. Tiền mặt phải đối chiếu với bảng kê bàn giao tiền; tiền chuyển khoản phải đối chiếu với xác nhận thanh toán được chấp nhận.

## 10. Nhật ký quét mã và bằng chứng: đọc đúng thứ tự sự thật

### 10.1. Dữ liệu sự kiện phục vụ vận hành

| Trường | Giá trị nghiệp vụ |
|---|---|
| Mã sự kiện nguồn | Nhận ra một lần ghi nhận được gửi lại, tránh cộng lặp |
| Loại sự kiện | Phân biệt nhập điểm, xuất điểm, chuyển vị trí, bàn giao người nhận, thu tiền |
| Mã kiện và liên kết vận đơn | Xác định đúng đối tượng bị tác động |
| Thời điểm xảy ra | Khi nhân viên thực hiện thao tác tại hiện trường |
| Thời điểm hệ thống nhận | Khi dữ liệu được đồng bộ về hệ thống chung |
| Người/thiết bị/điểm ghi nhận | Xác định trách nhiệm và ngữ cảnh quét |
| Bảng kê hoặc lượt nhận | Liên kết chuỗi bàn giao cụ thể |
| Phiên bản chỉ dẫn | Biết nhân viên làm theo phương án nào |
| Bằng chứng liên quan | Xác minh ngoại quan, quyền nhận, bàn giao hoặc thu tiền |
| Kết quả xử lý sự kiện | Được áp dụng, trùng, chờ tiền đề hoặc cần kiểm tra |

Nhật ký quét chứng minh một hành động quét trong một ngữ cảnh, không tự chứng minh toàn bộ chuỗi. Muốn kết luận “người nhận đã lấy kiện” cần sự kiện bàn giao người nhận và bằng chứng của lượt nhận, không chỉ mã quét nhập điểm.

### 10.2. Quét trùng và gửi lại

Một thiết bị gửi lại cùng mã sự kiện do chưa nhận phản hồi chỉ được áp dụng một lần. Việc gửi lại không được tạo thêm tồn, thêm lượt nhận, thêm tiền thu hoặc thêm thông báo sẵn sàng.

Hai lần quét cùng mã kiện nhưng khác sự kiện chưa chắc là trùng: có thể là nhập điểm rồi chuyển kệ, hoặc xuất điều chuyển rồi nhập lại. Cần xét loại sự kiện và liên kết bàn giao. Không xóa mọi sự kiện có cùng mã kiện.

Nếu nhân viên quét nhập điểm thêm lần nữa mà không có một chặng xuất hợp lệ ở giữa, hệ thống cần cảnh báo “kiện đã được ghi nhận tại điểm” và không tăng số lượng. Vẫn có thể giữ dấu vết lần quét để kiểm tra thao tác.

### 10.3. Mất kết nối và cập nhật sai thứ tự

Ví dụ, điểm quét nhập lúc 10:12 nhưng đến 10:25 mới đồng bộ. Lịch sử cần giữ cả hai mốc. Thời điểm nhận dữ liệu không được thay thế thời điểm nhận vật lý; ngược lại, thời gian trên thiết bị cũng phải kiểm tra tính hợp lý trước khi dùng làm căn cứ tính hạn.

Nếu sự kiện “xuất kho đi P07” đến sau sự kiện “P07 nhận”, không kéo kiện từ P07 trở lại trạng thái đang chuyển. Hệ thống nối lại lịch sử nếu đủ bằng chứng; nếu không khớp mã bảng kê, nơi giao hoặc người nhận trách nhiệm, đưa vào ngoại lệ.

Quyền thao tác khi mất mạng phải được thiết kế theo từng công việc:

- Có thể cho ghi nhận quét nhập cục bộ, nhưng khả năng nhận trên hệ thống chung vẫn chờ xác nhận đồng bộ theo quy tắc.
- Nếu chưa kiểm tra được quyền nhận, chỉ dẫn mới nhất, mã đã dùng hay kết quả thanh toán, có thể phải dừng bàn giao cho khách và hướng dẫn chờ xác nhận.
- Nếu đơn vị cho phép bàn giao ngoại tuyến theo cơ chế riêng, phải có quyền được cấp trước, giới hạn phạm vi, cách chống bàn giao hai lần và quy trình đối soát sau đồng bộ. Không coi mất mạng là quyền bỏ qua kiểm soát.

Bài minh họa ở phần sau chỉ cho phép quét nhập ngoại tuyến; bàn giao người nhận và xác nhận COD phải thực hiện khi có kết nối.

## 11. Sản phẩm mẫu: hai kiện, một kiện được nhận

### 11.1. Dữ kiện và chính sách minh họa

Đơn hàng **DH-2407** được vận chuyển theo **VD-2407**, gồm hai kiện hàng thông thường:

| Kiện | Nội dung minh họa | COD được người gửi duyệt cho kiện |
|---|---|---:|
| K-A | Một hộp đồ gia dụng | 450.000 đồng |
| K-B | Một hộp văn phòng phẩm | 250.000 đồng |
| Tổng | Hai kiện độc lập về bàn giao | 700.000 đồng |

Áp dụng các giả định riêng của bài:

- Dịch vụ cho nhận một phần, người gửi đã duyệt phân bổ COD nêu trên. Không có phí bổ sung.
- Người nhận đã được xác thực khi yêu cầu giữ và khi đến nhận.
- Điểm P07 được phép nhận hai loại kiện này, phục vụ 08:00–17:00 trong hai ngày 18 và 19/08/2026, múi giờ UTC+7.
- Yêu cầu YCG-31 được duyệt với hạn nhận cố định **17:00 ngày 19/08/2026, UTC+7**. Không tự gia hạn khi quét trùng hoặc gửi lại thông báo.
- Bàn giao người nhận phải có kết nối, kết quả xác thực, COD khớp và bằng chứng giao. Điểm được ghi quét nhập ngoại tuyến nhưng chỉ thông báo sẵn sàng sau khi hệ thống chung chấp nhận.
- Tại mốc 17:00, không mở lượt nhận mới theo yêu cầu đã hết hạn. Lượt đã mở chỉ được hoàn tất theo quy tắc đã duyệt; trong tình huống này không có lượt nào đang mở.
- Khi hết hạn, kiểm tra tồn và ngoại lệ trước khi điều phối quyết định bước tiếp theo. Không tự ghi hoàn hàng.

### 11.2. Dòng thời gian

| Mốc UTC+7 | Sự kiện thực tế | Kết luận nghiệp vụ |
|---|---|---|
| 18/08, 08:40 | LG-01 không liên hệ được người nhận; cả hai kiện vẫn do nhân viên giao giữ | Lần giao thất bại; chưa có bàn giao cho người nhận |
| 09:05 | Người nhận yêu cầu nhận cả hai kiện tại P07 trước hạn đã nêu | YCG-31 được tiếp nhận; chưa có cam kết sẵn sàng |
| 09:12 | YCG-31 được duyệt, điều phối phát hành chỉ dẫn phiên bản 1 | Ngừng phân giao lại theo phương án cũ sau xác nhận thực thi; vị trí kiện vẫn theo thực tế |
| 09:20 | Nhân viên giao xác nhận chỉ dẫn và bàn giao theo bảng kê BK-81 để chuyển P07 | Bắt đầu chuỗi chuyển trách nhiệm; chưa thể báo khách đến lấy |
| 10:00 | P07 nhận và quét K-A, có xác nhận ngoại quan | K-A có mặt tại điểm; K-B chưa được kết luận đã nhập |
| 10:05 | Thiết bị gửi lại đúng sự kiện nhập K-A lúc 10:00 | Đánh dấu gửi lại; tồn vẫn một K-A, không thêm COD |
| 10:12 | P07 nhận và quét K-B khi thiết bị mất mạng | Có bản ghi cục bộ; hệ thống chung chưa đủ dữ liệu báo cả hai sẵn sàng |
| 10:25 | Sự kiện K-B được đồng bộ và chấp nhận | Ghi nhận nhập thực tế 10:12, đồng bộ 10:25; lúc này đủ điều kiện gửi thông báo cả hai kiện có thể nhận |
| 16:00 | Người nhận chỉ lấy K-A, thu đủ 450.000 đồng và lập lượt nhận NTN-01 cùng bằng chứng | K-A đã giao; YCG-31 mới hoàn tất một phần; K-B còn giữ với COD 250.000 đồng |
| 19/08, 17:00 | K-B chưa được nhận; kiểm tra không có lượt nhận hoặc thanh toán đang chờ | K-B hết hạn nhận và vào hàng đợi xử lý; vẫn nằm tại P07 cho đến bàn giao tiếp |

Việc thông báo riêng K-A trước 10:25 có thể được cho phép nếu mẫu thông báo nêu đúng chỉ một kiện sẵn sàng và phù hợp chính sách nhận một phần. Bảng trên chọn phương án đợi đủ hai kiện rồi gửi một thông báo chung.

### 11.3. Đối chiếu tại cuối ngày 18/08

**Hàng hóa:** hai kiện đã nhập P07, một kiện K-A đã giao ra có bằng chứng, một kiện K-B còn ở vị trí giữ.

```text
Tồn của nhóm kiện VD-2407 tại P07
  = 2 kiện nhập hợp lệ - 1 kiện bàn giao người nhận
  = 1 kiện: K-B
```

**Thu hộ:** COD đã phân bổ là 700.000 đồng. NTN-01 phải thu 450.000 đồng và thực thu 450.000 đồng, nên chênh lệch của lượt bằng 0. Phần chưa thu gắn với K-B là 250.000 đồng.

Nếu bảng kê nộp tiền của điểm cuối ngày chỉ ghi 440.000 đồng cho NTN-01 trong khi chứng từ thu xác nhận 450.000 đồng, đây là chênh lệch nộp/đối soát 10.000 đồng, không phải lý do sửa COD của K-A thành 440.000 đồng. K-A vẫn đã được bàn giao; hồ sơ tiền phải mở ngoại lệ để xác minh.

Khi K-B đi vào luồng hoàn, 250.000 đồng không tự trở thành khoản đã thu hoặc khoản mất tiền. Cần chuyển nghĩa vụ của phần chưa thu theo quy trình hoàn và quyết toán dịch vụ tương ứng, với lịch sử đầy đủ.

### 11.4. Bộ hồ sơ đầu ra hoàn chỉnh và lý do thiết kế

Đây là bản đặc tả kết quả của kịch bản chính, dùng cùng bảng điều kiện chuyển trạng thái ở mục 7 và các tiêu chí nghiệm thu ở mục 13. Nhánh bảng kê 440.000 đồng là phép thử ngoại lệ riêng, không được coi là số nộp đã xác nhận của kịch bản chính.

| Hồ sơ đầu ra | Nội dung phải lưu/hiển thị | Căn cứ kiểm chứng |
|---|---|---|
| Kết quả LG-01 | Thất bại do chưa liên hệ được; liên kết YCG-31 nhưng không thay kết quả lần giao | Nhật ký lần giao lúc 08:40 ngày 18/08 |
| Quyết định YCG-31 phiên bản 1 | K-A, K-B; điểm P07; cho nhận tách; COD 450.000/250.000 đồng; hạn 17:00 ngày 19/08/2026 UTC+7 | Quyền yêu cầu đã xác minh; quyết định lúc 09:12; xác nhận chỉ dẫn lúc 09:20 |
| Bàn giao BK-81 | Theo dõi hai kiện xuất; P07 nhận K-A lúc 10:00, K-B lúc 10:12; đồng bộ K-B lúc 10:25 | Quét nhận từng kiện, người nhận trách nhiệm và ngoại quan; bản gửi lại K-A không áp dụng thêm |
| Thông báo sẵn sàng | Hai kiện tại P07, giờ 08:00–17:00, hạn cố định đã duyệt, điều kiện nhận và COD; chỉ phát khi đủ điều kiện sau đồng bộ 10:25 | Hai sự kiện nhập đã chấp nhận và trạng thái gửi thông báo; không suy diễn người nhận đã đọc |
| Lượt NTN-01 | Chỉ K-A; xác thực hợp lệ, COD phải thu = thực thu = 450.000 đồng; bàn giao 16:00 ngày 18/08 | Bằng chứng giao ghi K-A và tham chiếu chứng từ thu, nhân viên/điểm thu |
| Ảnh chụp kết quả cuối ngày 18/08 | K-A đã giao, K-B tại P07; tồn một kiện; 450.000 đồng đã thu, 250.000 đồng chưa thu; tình trạng nộp tiền phải có chứng từ riêng | Tồn = hai nhập hợp lệ trừ một bàn giao; không gán đã đối soát chỉ từ kết quả thu |
| Việc xử lý lúc hết hạn | K-B hết hạn lúc 17:00 ngày 19/08, P07 vẫn chịu trách nhiệm; chờ quyết định tiếp, không tự ghi đã hoàn | Kiểm kê, không còn lượt nhận/thanh toán chờ, kiểm tra đồng bộ và phiên bản chỉ dẫn |

Các lựa chọn thiết kế cần bảo vệ khi bàn giao đặc tả:

1. **Tách theo kiện:** bằng chứng nhập và giao chỉ tác động mã được liệt kê, vì BK-81 có hai kiện nhưng NTN-01 chỉ giao K-A. Cách này giữ được tồn K-B và tránh đóng cả VD-2407.
2. **Tách hàng và tiền:** chứng từ thu xác nhận 450.000 đồng không tự chứng minh đã nộp đủ. Nếu bảng kê chỉ 440.000 đồng, mở chênh lệch nộp 10.000 đồng gắn NTN-01 thay vì sửa COD hoặc xóa bằng chứng giao.
3. **Giữ hai mốc thời gian:** K-B có mặt 10:12 nhưng chỉ đủ dữ liệu thông báo chung sau 10:25. Nhờ đó đo đúng thời gian vận hành mà không giả vờ hệ thống đã biết sự kiện khi còn mất mạng.
4. **Hạn và quyền nhận có phiên bản:** quét trùng không kéo hạn; đến hạn không tự hoàn. Nhận sau hạn cần quyết định hợp lệ mới và kiểm tra lệnh hoàn, tránh giao hai lần hoặc đi ngược chỉ dẫn đang hiệu lực.

## 12. Ma trận ngoại lệ và cách bảo toàn sự thật

| Ngoại lệ | Hành vi nghiệp vụ cần có | Bằng chứng/kiểm tra cần giữ |
|---|---|---|
| Người nhận yêu cầu giữ khi kiện vẫn trên xe | Ghi nhận phương án, gửi chỉ dẫn và theo dõi xác nhận; chỉ ghi vào kho sau bàn giao thực | Người đang giữ, phản hồi điều phối, quét hồi kho |
| P07 hết chỗ hoặc không nhận loại kiện | Không duyệt tự động; đề xuất điểm khác và xin quyết định đúng thẩm quyền | Kết quả kiểm tra điều kiện, phương án được chấp thuận |
| Chọn nhầm điểm nhưng kiện chưa xuất | Thay đổi chỉ dẫn bằng phiên bản mới, thu hồi chỉ dẫn cũ | Lịch sử phiên bản, phạm vi kiện chưa thực hiện |
| Kiện đã xuất rồi người nhận đổi điểm | Chờ điều phối đánh giá và xác nhận chặn/chuyển được; không đổi vị trí bằng sửa dữ liệu | Bảng kê đang chạy, bên giữ thực tế, quyết định đổi tuyến |
| Chỉ một phần kiện đến điểm | Quản lý theo từng kiện; chỉ cho nhận phần có mặt nếu được phép | Chênh lệch bảng kê, mã kiện thiếu, trạng thái từng kiện |
| Điểm nhận sai kiện hoặc sai điểm | Cách ly xử lý, lập ngoại lệ bàn giao; không mở nhận cho người không đúng | Mã quét, nơi nhận, bên giao và kết quả kiểm kê |
| Kiện hỏng hoặc có dấu hiệu bất thường | Khóa sẵn sàng nhận theo quy tắc sự cố; thông báo bộ phận có trách nhiệm | Ngoại quan, thời điểm, bàn giao gần nhất, quyết định xử lý |
| Người đến nhận thay nhưng chưa đủ quyền | Chưa bàn giao; hướng dẫn hoàn tất quy trình ủy quyền hoặc xác thực | Phạm vi quyền nhận và kết quả xác minh, không chỉ lời khai |
| Hai nhân viên cùng mở lượt nhận một kiện | Chỉ một lượt được quyền hoàn tất; lượt còn lại nhận cảnh báo và kiểm tra lại | Mã lượt, trạng thái giữ chỗ, kết quả thu và bàn giao |
| Quét nhập hoặc yêu cầu gửi lại | Không tăng tồn, không tạo thêm chỉ dẫn hoặc thông báo trùng ngoài quy tắc gửi lại | Mã sự kiện/yêu cầu nguồn, liên kết bản đã xử lý |
| Sự kiện xuất đến sau sự kiện nhập | Nối lịch sử hoặc mở ngoại lệ; không kéo lùi trạng thái hiện tại | Hai mốc thời gian, bảng kê, chuỗi trách nhiệm |
| Hết hạn trong khi thiết bị chưa đồng bộ | Kiểm tra tồn và các phiên chưa đồng bộ trước khi bàn giao hoàn | Danh sách thiết bị, bản ghi cục bộ, biên bản xác minh |
| Thu thiếu, thu thừa hoặc thanh toán chưa rõ | Chưa hoàn tất nếu phát hiện trước bàn giao; nếu đã bàn giao thì mở chênh lệch, không sửa sự thật | COD đã duyệt, chứng từ thu, bảng kê nộp, lượt nhận |
| Đến nhận sau hạn nhưng hàng vẫn ở kệ | Kiểm tra lệnh hoàn và quyền gia hạn/khôi phục; không giao chỉ vì vẫn tìm thấy hàng | Quyết định mới, tình trạng khóa, nơi đang chịu trách nhiệm |

Một nguyên tắc xuyên suốt: thao tác sửa sai phải có lý do và dấu vết. Không xóa sự kiện quét hoặc bằng chứng bàn giao chỉ để báo cáo có một chuỗi trạng thái đẹp.

## 13. Tiêu chí nghiệm thu theo kết quả vận hành

Các ví dụ sau áp dụng chính sách minh họa của VD-2407. Khi đưa vào đặc tả thật, thay mã, thời hạn và quyền hạn bằng chính sách đã được xác nhận của đơn vị triển khai.

### AC1. Duyệt yêu cầu không làm thay đổi vị trí vật lý

**Cho trước** K-A và K-B vẫn do nhân viên giao giữ sau LG-01. **Khi** YCG-31 được duyệt nhận tại P07. **Thì** hệ thống ghi phương án và chỉ dẫn mới; vị trí và người chịu trách nhiệm vẫn theo bàn giao gần nhất; chưa thông báo cả hai đã có tại P07.

### AC2. Không phát sinh lần giao thất bại giả

**Cho trước** người nhận đã được duyệt giữ đến hạn. **Khi** ngày hôm sau không phân công giao tận nơi vì đang giữ đúng chỉ dẫn. **Thì** không tự tăng số lần giao thất bại; vẫn ghi được khoảng giữ và chỉ dẫn hiệu lực để giải thích vì sao không đi giao.

### AC3. Quét trùng không tăng số lượng

**Cho trước** sự kiện nhập K-A đã được áp dụng một lần. **Khi** cùng mã sự kiện được gửi lại. **Thì** tồn chỉ có một K-A, lịch sử cho biết bản gửi lại không được áp dụng thêm, không có thêm khoản COD hoặc thông báo sẵn sàng mới do sự kiện trùng.

### AC4. Kiện chưa đến không được coi đã sẵn sàng

**Cho trước** P07 mới nhận K-A và nhận một phần được phép. **Khi** nhân viên mở hồ sơ VD-2407. **Thì** nhìn thấy K-A có thể nhận nếu đủ điều kiện, K-B chưa sẵn sàng; không có nút bàn giao cả hai như thể đã đủ tồn.

### AC5. Giao một phần đóng đúng phạm vi

**Cho trước** cả hai kiện sẵn sàng và COD đã được phân bổ. **Khi** NTN-01 chỉ giao K-A, xác thực hợp lệ và thu đủ 450.000 đồng. **Thì** chỉ K-A chuyển đã giao, bằng chứng liệt kê K-A, K-B tiếp tục giữ đến hạn cũ với 250.000 đồng chưa thu; tổng vận đơn không hiện đã giao đủ.

### AC6. Không tự chia COD khi thiếu cơ sở

**Cho trước** một vận đơn khác chỉ có tổng COD, chưa có quy tắc phân bổ và không có chỉ dẫn nhận tách hợp lệ. **Khi** nhân viên chọn một kiện để nhận riêng. **Thì** thao tác chưa được hoàn tất và có lý do cần phê duyệt; hệ thống không tự chia đều COD hoặc cho nhân viên nhập một số tùy ý.

### AC7. Dữ liệu ngoại tuyến không giả lập trạng thái đã xác nhận

**Cho trước** P07 quét K-B lúc 10:12 khi mất mạng và đồng bộ lúc 10:25. **Khi** hệ thống chấp nhận sự kiện. **Thì** lưu cả hai mốc, chỉ phát thông báo chung sau khi đủ điều kiện; một sự kiện xuất kho cũ đến tiếp theo không kéo K-B ra khỏi P07 trên màn hình hiện tại.

### AC8. Thiếu điều kiện thanh toán không được báo hoàn tất

**Cho trước** nhân viên chưa có kết quả thanh toán được chấp nhận cho một lượt nhận COD. **Khi** người nhận đưa ảnh chuyển khoản nhưng giao dịch chưa được xác minh. **Thì** lượt nhận còn ở trạng thái cần xác nhận, không báo đã thu và đã giao theo luồng thông thường; có hướng dẫn xử lý theo thẩm quyền.

### AC9. Hết hạn không đồng nghĩa hoàn xong

**Cho trước** K-B còn tại P07, không có lượt nhận hoặc giao dịch chờ và đồng hồ đạt hạn. **Khi** tác vụ kiểm tra hết hạn chạy. **Thì** tạo việc xử lý tiếp với K-B hết hạn; nơi chịu trách nhiệm vẫn là P07; chỉ chuyển trách nhiệm khi có bàn giao tiếp theo, không tự ghi đã hoàn người gửi.

### AC10. Chênh lệch tiền không được che bằng sửa trạng thái giao

**Cho trước** NTN-01 có bằng chứng giao K-A và chứng từ thu 450.000 đồng. **Khi** bảng kê nộp ghi 440.000 đồng. **Thì** đối soát báo chênh lệch 10.000 đồng, liên kết đúng NTN-01 và người/điểm thu; không đổi K-A về đang giữ hoặc giảm COD được duyệt.

## 14. Chỉ số theo dõi và câu hỏi kiểm soát

Đo riêng thời gian ra quyết định, thời gian thực thi và thời gian người nhận đến lấy. Nếu gộp tất cả thành “thời gian giữ”, rất khó biết chậm do điều chuyển, thông báo hay khách chưa nhận.

Các chỉ số hữu ích gồm:

- Thời gian từ tiếp nhận đến quyết định, theo loại yêu cầu và lý do chờ.
- Thời gian từ duyệt đến sẵn sàng nhận, theo từng kiện và điểm đến.
- Số kiện sắp hết hạn/hết hạn còn tồn thực tế, kèm người chịu trách nhiệm xử lý.
- Tỷ lệ nhận trong hạn, xác định rõ mẫu số là kiện hay yêu cầu; không trộn hai đơn vị.
- Số thông báo sẵn sàng sai, như thông báo trước khi có quét nhập hợp lệ.
- Số ngoại lệ quét trùng, sai thứ tự, chậm đồng bộ và bàn giao không đủ bằng chứng.
- Số tiền chênh lệch thu, số tiền chênh lệch nộp và tuổi tồn từng hồ sơ đối soát.

Với yêu cầu gồm nhiều kiện, nên phân biệt hoàn tất toàn bộ, hoàn tất một phần và kết thúc do hết hạn/hủy. Không cộng một yêu cầu vừa nhận một phần vừa hoàn phần còn lại vào nhóm “người nhận đã lấy đủ”.

Người quản lý điểm cần trả lời được ngay: “Trên kệ còn kiện nào, theo chỉ dẫn nào, ai có thể nhận, cần thu bao nhiêu, đến hạn nào và có khóa gì?”. Chăm sóc khách hàng cần cùng một sự thật đó nhưng chỉ thấy các dữ liệu phù hợp vai trò.

## Lỗi thường gặp và cách sửa

| Lỗi/biểu hiện sai | Nguyên nhân và hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Duyệt đổi sang P07 rồi hiển thị ngay “hàng có tại điểm” | Gộp quyết định với vị trí vật lý; khách đến nhưng kiện còn trên xe, trách nhiệm bị đứt đoạn | Chỉ đổi chỉ dẫn khi duyệt; chờ quét nhập và xác nhận trách nhiệm từng kiện mới xét sẵn sàng. Sai: duyệt = nhập điểm → Đúng: duyệt → thực thi → nhận thực tế |
| Tự chia 700.000 đồng thành hai khoản 350.000 đồng để nhận một kiện | Không có nguồn phân bổ COD; thu sai nghĩa vụ và khó đối soát với người gửi | Dùng phân bổ đã duyệt 450.000/250.000 đồng trong ca mẫu; nếu chưa có cơ sở thì chặn nhận tách và xin quyết định đúng quyền |
| Cộng thêm tồn khi thiết bị gửi lại, hoặc xóa mọi sự kiện cùng mã kiện | Dùng sai dấu hiệu trùng; cách đầu tăng tồn giả, cách sau làm mất chặng bàn giao hợp lệ | Nhận diện gửi lại bằng mã sự kiện và ngữ cảnh; lưu kết quả không áp dụng thêm, nhưng vẫn giữ các sự kiện nhập/chuyển kệ khác nhau hợp lệ |
| Cho thông điệp xuất cũ đến sau kéo kiện từ P07 về đang chuyển | Cập nhật chỉ theo thứ tự nhận dữ liệu; kho và chăm sóc khách hàng thấy vị trí sai | Giữ cả thời điểm xảy ra và đồng bộ, kiểm tra bảng kê/chuỗi trách nhiệm; nối lịch sử hoặc mở ngoại lệ, không ghi đè vị trí hiện hành |
| Chấp nhận ảnh chuyển khoản hoặc quét nhập làm bằng chứng đã giao và đã thu | Nhầm loại bằng chứng; có thể giao khi tiền chưa xác nhận hoặc không có người nhận thật | Kiểm tra quyền nhận, kết quả thanh toán được chấp nhận và bằng chứng bàn giao đúng lượt; thiếu điều kiện thì giữ chờ theo quy trình |
| Ghi “đã hoàn” ngay khi hết hạn, hoặc sửa K-A về đang giữ khi thiếu tiền nộp | Dùng trạng thái mong muốn để che sự thật; sai tồn, sai người chịu trách nhiệm và sai báo cáo | Hết hạn chỉ tạo việc xử lý tiếp; hoàn cần quyết định và bàn giao. Chênh lệch tiền mở hồ sơ riêng, không xóa bằng chứng giao K-A |
| Cho mọi nhân viên điểm xem toàn bộ ảnh giấy tờ và lịch sử liên lạc để xác thực | Thu thập/hiển thị quá phạm vi cần thiết; tăng rủi ro lộ dữ liệu người nhận | Chỉ hiển thị kết quả xác thực, tập kiện được nhận và thông tin đối chiếu cần thiết theo vai trò; quản lý quyền truy cập và thời hạn lưu bằng chứng |

## Bài thực hành

Sáu bài dưới đây độc lập, tăng từ đọc kết quả đến thiết kế kiểm soát. Các bài dùng những nhánh của VD-2407 nhưng nêu lại dữ kiện cần thiết; không cộng dồn thay đổi giữa các bài. Mọi mốc giờ là UTC+7, mọi khoản tiền là đồng và không có phí bổ sung.

1. **Phê duyệt chưa phải sẵn sàng.** LG-01 thất bại lúc 08:40 ngày 18/08/2026, hai kiện còn trên xe. YCG-31 được duyệt lúc 09:12 để nhận tại P07; đến 09:15 chưa có bàn giao hoặc quét nhập điểm. Người nhận hỏi có thể lấy cả hai ngay không. **Đầu ra:** viết câu trả lời hai câu và liệt kê ba nhóm bằng chứng/điều kiện còn thiếu để xác nhận sẵn sàng, không tạo thêm lần giao thất bại.
2. **Định lượng tác động quét trùng.** P07 nhập K-A lúc 10:00 ngày 18/08; K-B chưa đến. Lúc 10:05, hệ thống nhận lại đúng mã sự kiện nhập K-A; chưa có lượt bàn giao khách hoặc thu tiền. **Đầu ra:** ghi số kiện được hệ thống chung xác nhận tại P07, COD đã thu và ba tác động không được phát sinh từ bản gửi lại; nêu cách giữ dấu vết.
3. **Nhận một phần.** VD-2407 có K-A và K-B cùng sẵn sàng tại P07. Người gửi đã duyệt nhận tách với COD K-A 450.000 và K-B 250.000; hạn là 17:00 ngày 19/08/2026. Lúc 16:00 ngày 18/08, NTN-01 chỉ bàn giao K-A với xác thực, kết nối, bằng chứng và thu đủ. **Đầu ra:** bảng trạng thái hai kiện, tiền đã/chưa thu, trạng thái tổng hợp vận đơn và một tiêu chí Cho trước–Khi–Thì bảo vệ K-B.
4. **Sự kiện cũ đến muộn sau mất mạng.** K-B nhập thực tế P07 lúc 10:12, đồng bộ và được chấp nhận lúc 10:25 ngày 18/08; chưa giao khách. Lúc 16:10, thông điệp “xuất kho đi P07” xảy ra trước 10:12 mới đến. **Đầu ra:** mô tả cách giữ hai mốc nhập, vị trí hiện tại, chèn lịch sử khi khớp BK-81 và xử lý khi không khớp bảng kê; nêu một kiểm tra ngăn thông báo sẵn sàng sai.
5. **Chênh lệch nộp tiền.** NTN-01 đã giao K-A hợp lệ; COD phải thu và chứng từ thực thu đều là 450.000, nhưng bảng kê nộp chỉ có 440.000. **Đầu ra:** tính số thiếu nộp, phân loại chênh lệch, liệt kê ba hồ sơ cần nối để xác minh và viết một tiêu chí nghiệm thu ngăn sửa COD/bằng chứng giao để làm khớp sổ.
6. **Thiết kế luồng sau hết hạn.** K-B còn tại P07, COD chưa thu 250.000; YCG-31 hết hạn cố định 17:00 ngày 19/08/2026. Đúng hạn chưa có lượt nhận đang mở; việc đồng bộ thiết bị và lệnh thay đổi vẫn phải được kiểm tra. **Đầu ra:** lập chuỗi kiểm tra trước xuất hoàn, xác định trạng thái và bên chịu trách nhiệm khi chưa bàn giao tiếp; viết hai tiêu chí nghiệm thu, một cho khi còn dữ liệu chờ xác minh và một cho khi đủ điều kiện trình quyết định hoàn.

<details>
<summary>Đáp án gợi ý cho 6 bài thực hành</summary>

1. **Trả lời:** “Phương án nhận tại P07 đã được duyệt nhưng hai kiện chưa được xác nhận có tại điểm. Anh/chị vui lòng chờ thông báo sẵn sàng trước khi đến nhận.” Ba nhóm cần có: bàn giao/chỉ dẫn được thực thi; quét nhận từng kiện cùng trách nhiệm và ngoại quan; kiểm tra điều kiện sẵn sàng tại P07 gồm quyền nhận, COD, thời hạn và khóa sự cố. Chấp thuận chỉ là quyết định, nên LG-01 vẫn giữ nguyên kết quả và không tạo một lần giao mới.
2. **Kết quả:** một kiện K-A và COD đã thu bằng 0. Không tăng tồn, không tạo thêm lượt nhận/tiền thu, không tự tạo thêm thông báo sẵn sàng do bản trùng. Giữ mã sự kiện nguồn và liên kết bản đã áp dụng, ghi kết quả “gửi lại, không áp dụng thêm”. Quét nhập không phải một giao dịch thu tiền và cùng sự kiện không thể làm xuất hiện kiện thứ hai.
3. **Bảng kết quả:**

   | Phạm vi | Trạng thái sau NTN-01 | Đã thu | Chưa thu |
   |---|---|---:|---:|
   | K-A | Đã giao, không còn ở tồn P07 | 450.000 | 0 |
   | K-B | Đang giữ tại P07, hạn vẫn 17:00 ngày 19/08 | 0 | 250.000 |
   | VD-2407 | Hoàn tất một phần, chưa giao đủ | 450.000 | 250.000 |

   **Cho trước** hai kiện sẵn sàng và COD phân bổ hợp lệ; **Khi** NTN-01 chỉ bàn giao K-A và thu đủ 450.000; **Thì** bằng chứng chỉ liệt kê K-A, K-B giữ nguyên hạn và nghĩa vụ 250.000. Chỉ phần có bằng chứng bàn giao mới được đóng.
4. **Xử lý:** lưu nhập thực tế 10:12 và nhận dữ liệu 10:25; K-B vẫn ở P07. Nếu mã kiện, BK-81 và các bên bàn giao khớp, nối sự kiện xuất về trước lần nhập theo thời điểm thực và quan hệ trách nhiệm. Nếu không khớp, giữ dấu vết, mở ngoại lệ xác minh chứ không kéo vị trí về đang chuyển. Kiểm tra thông báo không được phát từ bản quét cục bộ chưa được chấp nhận, vì hệ thống chung chưa đủ căn cứ trước 10:25.
5. **Tính và đối chiếu:** thiếu nộp = 450.000 − 440.000 = 10.000; chênh lệch thu của lượt vẫn bằng 0. Nối NTN-01/bằng chứng giao K-A, chứng từ thực thu và bảng kê nộp theo nhân viên/điểm thu để xác minh. **Cho trước** giao và thu hợp lệ 450.000; **Khi** đối soát thấy bảng kê 440.000; **Thì** mở ngoại lệ thiếu nộp 10.000 gắn đúng lượt, giữ COD và bằng chứng giao. Vấn đề thuộc bước nộp/đối soát, không thay đổi sự thật hàng đã giao.
6. **Chuỗi kiểm tra:** xác nhận hạn và phiên bản chỉ dẫn → đối chiếu tồn K-B → kiểm tra lượt nhận/thanh toán chờ → xác minh các thiết bị/sự kiện chưa đồng bộ → kiểm tra gia hạn, lệnh thay đổi và lệnh hoàn → trình quyết định đúng quyền → lập bảng kê xuất, bàn giao thực tế. Trước bàn giao, K-B hết hạn nhưng vẫn tại P07 do P07 chịu trách nhiệm; 250.000 chưa thu không thành khoản đã thu. **Tiêu chí 1:** Cho trước còn sự kiện chưa xác minh; khi chạy xử lý hết hạn; thì ghi chờ xác minh, chưa cho xuất hoàn tự động. **Tiêu chí 2:** Cho trước tồn khớp, không còn giao dịch/lượt nhận chờ hoặc chỉ dẫn xung đột; khi kiểm tra hết hạn hoàn tất; thì tạo việc trình quyết định hoàn, không ghi đã hoàn người gửi. Quyết định và chuỗi bàn giao tiếp theo mới cho phép chuyển trách nhiệm.

</details>

## Câu hỏi tự kiểm tra

1. Yêu cầu giữ đến trước lần giao đầu tiên có buộc phải tạo một lần giao thất bại để dùng quy trình giữ không? Vì sao?
2. Vì sao hai sự kiện cùng mã kiện nhưng một là nhập điểm, một là chuyển kệ không được tự động gộp thành quét trùng?
3. Điểm đang chứa kiện có mặc nhiên đủ điều kiện cho người nhận đến lấy không? Cần kiểm tra những gì ngoài sự hiện diện của kiện?
4. Một mã nhận hàng còn hạn có thay thế mọi kiểm tra quyền nhận, phạm vi kiện và tình trạng đã sử dụng không?
5. Vì sao phải xác định giờ phục vụ và mốc bắt đầu tính hạn trước khi cam kết “giữ đến ngày mai”?
6. Có được tự dừng SLA giao hàng khi nhân viên thêm ghi chú “khách nhờ giữ” không? Cần bằng chứng nào nếu dịch vụ cho dừng?
7. Khi giao diện kho và chăm sóc khách hàng cần cùng một sự thật, có nhất thiết cho hai vai trò xem cùng toàn bộ dữ liệu xác thực người nhận không?

<details>
<summary>Đáp án gợi ý cho 7 câu hỏi tự kiểm tra</summary>

1. **Không.** Liên kết yêu cầu với các kiện và vận đơn hiện có; chỉ liên kết lần giao nếu thực sự đã diễn ra. Tạo thất bại giả làm sai số lần giao và chỉ số chất lượng dịch vụ.
2. **Không cùng ý nghĩa nghiệp vụ.** Nhập điểm chuyển trách nhiệm/vị trí phục vụ, chuyển kệ cập nhật vị trí lưu nội bộ; hai sự kiện có thể đều hợp lệ. Phải xét mã sự kiện, loại thao tác và liên kết bàn giao trước khi kết luận gửi lại.
3. **Không mặc nhiên.** Còn phải kiểm tra điểm có phục vụ công khai, giờ mở cửa, khả năng xử lý loại kiện và COD, quyền nhận, hạn và khóa sự cố. Kho trung chuyển có hàng vẫn có thể không được phép bàn giao cho khách.
4. **Không.** Mã chỉ có giá trị theo phạm vi, hạn, quyền và số lần dùng được duyệt. Nhân viên phải kiểm tra trạng thái mới nhất; nếu không kiểm tra được thì dùng quy trình chờ/xác minh được phép, không bỏ kiểm soát để giao.
5. **Vì hạn phải thực hiện được và đo được.** Cần biết tính từ duyệt, nhập hay thông báo và điểm đóng cửa lúc nào, kèm múi giờ. Không thể cam kết nhận đến cuối ngày nếu điểm đã ngừng phục vụ từ 17:00, cũng không được âm thầm đổi hạn cố định thành hạn trượt.
6. **Không.** Chỉ tạm dừng theo thỏa thuận đã xác nhận, có điều kiện đủ, lý do và mốc bắt đầu/kết thúc. Ghi chú tự do không đủ để loại thời gian chậm khỏi báo cáo.
7. **Không.** Cùng thấy trạng thái, tập kiện được nhận và kết quả kiểm tra cần thiết là đủ cho phối hợp; quyền xem bản gốc bằng chứng vẫn theo nhiệm vụ và chính sách dữ liệu. Chia sẻ quá mức không làm tăng độ đúng của chuỗi bàn giao.

</details>

## Checklist nghiệm thu

- [ ] Hồ sơ tách đơn hàng, vận đơn, kiện và lần giao; thử nhận một kiện không làm vận đơn hiển thị giao đủ.
- [ ] Quyền yêu cầu, duyệt, hủy, gia hạn và nhận thay có nguồn chính sách và người chịu trách nhiệm được xác nhận.
- [ ] Phê duyệt chỉ đổi phương án; vị trí và bên giữ chỉ đổi khi có bằng chứng bàn giao hợp lệ.
- [ ] Kiểm tra điểm phục vụ, loại kiện, giờ mở cửa, hạn có múi giờ và quy tắc tại đúng mốc hết hạn trước khi gửi cam kết.
- [ ] Thông báo chỉ nêu tập kiện đủ điều kiện; phân biệt gửi thành công với đọc thông báo và có xử lý khi gửi lỗi.
- [ ] Thử gửi lại cùng mã sự kiện không tăng tồn, tiền thu, lượt nhận hoặc thông báo; sự kiện khác loại hợp lệ không bị xóa nhầm.
- [ ] Thử xuất cũ đến sau nhập không kéo lùi vị trí; dữ liệu mất mạng giữ đủ thời điểm xảy ra và đồng bộ.
- [ ] Bàn giao người nhận bị chặn nếu thiếu kết nối, quyền nhận, xác nhận thanh toán hoặc bằng chứng theo chính sách minh họa; có kiểm soát hai lượt cùng chọn một kiện.
- [ ] Nhận một phần chỉ dùng phân bổ COD đã duyệt; bảng kê nối được kiện, lượt nhận, phải thu, thực thu, nộp và chênh lệch riêng.
- [ ] Tác vụ hết hạn kiểm tra tồn, giao dịch/lượt nhận chờ và đồng bộ; không tự đánh dấu đã hoàn khi chưa có chuỗi bàn giao hoàn.
- [ ] Dữ liệu xác thực hiển thị theo vai trò, lưu đúng phạm vi và thời hạn; chỉnh sai có lý do, người thực hiện và lịch sử thay vì xóa bằng chứng.

## Kết luận

Xử lý giữ hàng hoặc nhận tại điểm là quản lý một thay đổi có điều kiện xuyên qua chỉ dẫn, vị trí kiện, trách nhiệm bàn giao và nghĩa vụ tiền. Một thiết kế tốt không chỉ có nút “giữ hàng”: nó chứng minh được từng kiện đang ở đâu, ai được nhận, khi nào được giao, tiền nào phải thu và bằng chứng nào đủ để kết thúc đúng phần việc đã hoàn tất.

## Tài liệu tham khảo

Các nguồn dưới đây hỗ trợ chuẩn hóa thuật ngữ và dữ liệu bằng chứng, không thay thế hợp đồng dịch vụ nội địa. Thời hạn, quyền đổi điểm, nhận tách và COD của tình huống vẫn là giả định đã nêu trong bài; khi triển khai phải đối chiếu chính sách đơn vị.

1. [Universal Postal Union — Convention Manual](https://www.upu.int/): tra cứu tài liệu Công ước và quy định thực hiện liên quan đến phát, lưu giữ và xử lý bưu gửi không phát được trong phạm vi bưu chính quốc tế; dùng để xác định câu hỏi chính sách, không áp nguyên thời hạn cho mọi dịch vụ logistics.
2. [Universal Postal Union — Standard S10: Identification of postal items](https://www.upu.int/): tra cứu chuẩn nhận diện bưu gửi trong bộ tiêu chuẩn UPU để phân biệt mã theo dõi đối tượng vận chuyển với mã yêu cầu giữ, mã sự kiện và mã lượt nhận; không coi một mã định danh là bằng chứng bàn giao.
3. [GS1 — EPCIS and Core Business Vocabulary](https://www.gs1.org/standards/epcis): tra cứu mô hình sự kiện quan sát hàng hóa, thời gian, địa điểm và ngữ cảnh nghiệp vụ để đặc tả nhập điểm, chuyển trách nhiệm và lịch sử sự kiện khi nhận tại điểm.
