# Theo dõi yêu cầu nhiệt độ và thời gian ngoài vùng bảo quản

> **Trọng tâm bài học:** Đặc tả cách theo dõi riêng bằng chứng nhiệt độ, hiện diện vùng và thời gian ngoài vùng của từng kiện qua các lần bàn giao. **Nguyên tắc cốt lõi:** Chỉ cho phép bước nghiệp vụ tiếp theo khi đủ bằng chứng theo chính sách đã chốt; quét lại, đổi vận đơn hoặc vào lại vùng không xóa lịch sử và không thay cho bằng chứng giao hàng hay đối soát COD.

## Mục tiêu học tập

- Phân biệt yêu cầu nhiệt độ, hiện diện vùng và thời gian ngoài vùng khi kết luận cho từng kiện.
- Tính tổng các đoạn ngoài vùng không chồng lặp, kể cả đoạn đang mở và ranh giới đúng giới hạn.
- Thiết kế quy tắc nhận sự kiện trùng, sai thứ tự hoặc ngoại tuyến mà vẫn giữ dấu vết chứng cứ.
- Lập kết quả giao một phần và khoản COD tương ứng từ nhật ký quét, bằng chứng giao hàng và bảng kê.
- Viết tiêu chí nghiệm thu cho dữ liệu thiếu, vượt giới hạn và phê duyệt ngoại lệ đúng thẩm quyền.

Một kiện hàng có bản ghi nhiệt độ bình thường chưa chắc đã đủ điều kiện giao tiếp. Kiện đó có thể đã ở ngoài vùng bảo quản lâu hơn giới hạn của dịch vụ, thiếu một đoạn dữ liệu, hoặc được ghi nhận vào nhầm vùng. Ngược lại, một cảnh báo trên thiết bị chưa đủ để kết luận hàng đã hỏng. Nhiệm vụ của phân tích nghiệp vụ là xác định bằng chứng nào làm phát sinh cảnh báo, ai phải xử lý và điều kiện nào cho phép nghiệp vụ tiếp tục.

Bài học thuộc phạm vi phân tích nghiệp vụ logistics: tiếp nhận hàng, xử lý tại kho, chia kiện, trung chuyển, giao nhận, thu hộ và hoàn hàng. Trọng tâm không phải thiết kế thiết bị hay tối ưu hệ thống bảo quản, mà là giữ được dấu vết hàng hóa, chứng từ và trách nhiệm qua từng lần bàn giao.

**Phạm vi ví dụ:** toàn bộ hàng hóa dưới đây là sản phẩm trang trí tiêu dùng hư cấu, trơ, không có thành phần sinh học và không thuộc hàng nguy hiểm. Mọi ngưỡng nhiệt độ, thời gian và quy trình phê duyệt đều là giả định nội bộ phục vụ học tập, không phải tiêu chuẩn vận chuyển hay khuyến nghị bảo quản cho một sản phẩm thực tế. Bài không áp dụng cho hàng lâm sàng, phòng thí nghiệm, sinh học, hóa chất hoặc hàng nguy hiểm.

## 1. Hai điều kiện khác nhau cần được theo dõi

### 1.1. Yêu cầu về nhiệt độ

Yêu cầu nhiệt độ trả lời: **bằng chứng có cho thấy kiện hàng đáp ứng dải nhiệt được chấp thuận trong khoảng cần theo dõi hay không?**

Không nên rút gọn thành một trường `temperature_ok = true`. Một kết luận có ý nghĩa cần ít nhất:

- Dải được áp dụng cho kiện và phiên bản yêu cầu có hiệu lực.
- Khoảng thời gian phải có bằng chứng.
- Nguồn đo và phạm vi đại diện đã được nghiệp vụ chấp thuận: gắn với kiện hay gắn với vùng.
- Khoảng có dữ liệu hợp lệ, khoảng thiếu dữ liệu và giá trị nằm ngoài dải nếu có.
- Người hoặc vai trò có quyền xử lý ngoại lệ.

Một số đo tại 09:00 chỉ chứng minh được điều mà quy tắc bằng chứng cho phép tại thời điểm đó. Không tự suy ra cả giờ trước và sau đều đạt yêu cầu. Dữ liệu của vùng cũng không tự động đại diện cho mọi kiện trong kho nếu chưa chứng minh kiện thực sự ở vùng đó.

### 1.2. Thời gian ngoài vùng bảo quản được chấp thuận

Điều kiện này trả lời: **kiện đã ở ngoài một vùng được công nhận tổng cộng bao lâu?** Đây là đồng hồ vận hành, không phải phép suy đoán nhiệt độ của hàng.

- Một kiện nằm ngoài vùng vẫn có thể có các bản ghi nhiệt độ trong dải.
- Một kiện đã vào vùng vẫn có thể gặp dữ liệu nhiệt độ bất thường hoặc thiếu dữ liệu.
- Vào lại vùng kết thúc một đoạn ở ngoài, nhưng không tự xóa thời gian đã tích lũy.
- Quét đến kho, đến điểm giao hoặc lên xe không đồng nghĩa với vào vùng được chấp thuận.

Vì vậy, cần theo dõi độc lập ít nhất ba chiều: **vị trí/vùng**, **bằng chứng nhiệt độ** và **thời gian ngoài vùng**. Chỉ tổng hợp kết quả sau khi kiểm tra từng chiều.

## 2. Chính sách giả định cho sản phẩm trang trí DECOR-A

Để có cơ sở tính toán thống nhất, doanh nghiệp giả định sử dụng chính sách `DECOR-A-v1` cho một dòng tấm trang trí hư cấu nhạy với nhiệt. Chính sách được chốt khi tiếp nhận kiện.

| Nội dung | Quy tắc của ví dụ |
|---|---|
| Dải nhiệt yêu cầu | Từ 18°C đến 26°C, bao gồm hai đầu mút |
| Giới hạn ngoài vùng | Tối đa 30 phút cộng dồn cho mỗi kiện trong một hành trình theo dõi |
| Ranh giới so sánh | 30 phút đúng chưa vượt; lớn hơn 30 phút là vi phạm thời gian |
| Vùng được công nhận | Mã vùng có trong danh sách nội bộ, còn hiệu lực tại thời điểm kiện vào và có bằng chứng hiện diện của kiện |
| Bằng chứng nhiệt độ | Nguồn đã được chấp thuận cho kiện hoặc vùng tương ứng; phải xác định được khoảng dữ liệu thực sự bao phủ |
| Thiếu bằng chứng bắt buộc | Chưa đủ căn cứ chấp thuận giao tiếp; phải chờ kiểm tra, không tự coi là đạt |
| Phát hiện ngoài dải hoặc vượt thời gian | Đặt cờ chặn nghiệp vụ tiếp tục theo quy trình ngoại lệ; không tự kết luận hàng hỏng |
| Đổi người giữ, đổi vận đơn, giao lại | Không tự đặt lại thời gian tích lũy |
| Giải phóng chặn | Chỉ vai trò được phân quyền phê duyệt trên hồ sơ bằng chứng; không sửa hoặc xóa sự kiện gốc |

**Hành trình theo dõi** trong bài bắt đầu khi đơn vị vận hành chấp nhận trách nhiệm đối với kiện. Nếu kiện được tiếp nhận ngay trong vùng hợp lệ, đồng hồ ngoài vùng chưa chạy. Nếu tiếp nhận ở ngoài vùng, đồng hồ bắt đầu từ lúc chấp nhận đó. Không mặc định trạng thái ban đầu là “đang trong vùng”.

Hành trình kết thúc khi có bàn giao cuối cùng hợp lệ được chấp nhận, hoặc có quyết định đóng hồ sơ theo quy trình xử lý ngoại lệ. Một lần giao thất bại hay lần đưa hàng quay về kho chưa tự đóng hành trình. Đưa hàng về vùng hợp lệ có thể dừng đoạn ngoài vùng đang mở, nhưng thời gian trước đó vẫn được giữ.

Nếu khách nhận hàng trước khi một sự kiện ngoại tuyến bất lợi được tải lên, phải giữ sự thật bàn giao và mở ngoại lệ hậu kiểm. Không xóa bằng chứng giao hàng để làm cho dữ liệu trông như chưa giao.

## 3. Gắn yêu cầu vào đúng đối tượng nghiệp vụ

### 3.1. Không dùng trạng thái đơn hàng thay cho trạng thái từng kiện

| Đối tượng | Vai trò trong bài toán | Không được suy diễn |
|---|---|---|
| Đơn hàng | Yêu cầu thương mại của khách; có thể chứa nhiều kiện | Một kiện đạt không có nghĩa toàn đơn đạt |
| Kiện hàng | Đơn vị vật lý có mã định danh và lịch sử theo dõi riêng | Hai kiện cùng đơn hoặc cùng chuyến không mặc nhiên có cùng lịch sử |
| Vận đơn | Hồ sơ dịch vụ vận chuyển liên kết các kiện theo mô hình doanh nghiệp | Đổi số vận đơn không tạo ra “thời gian ngoài vùng bằng 0” |
| Lần giao | Một lần thực hiện giao cho người nhận; có thể thành công, thất bại hoặc chỉ giao một phần | Thử giao lại không phải hành trình mới để bỏ qua vi phạm cũ |
| Lần bàn giao | Chuyển trách nhiệm giữ hàng giữa hai bên | Quét của một phía chưa chắc chứng minh bên còn lại đã nhận |

Một vận đơn có hai kiện có thể có một kiện được giao, một kiện bị chặn. Màn hình tổng hợp phải cho thấy tình trạng hỗn hợp đó thay vì chỉ hiển thị một nhãn xanh cho cả vận đơn.

### 3.2. Bộ dữ liệu tối thiểu để truy vết

Không nhất thiết tất cả các trường phải nằm trong một bảng, nhưng phải truy vấn được các liên kết sau:

| Nhóm dữ liệu | Trường nghiệp vụ điển hình | Mục đích |
|---|---|---|
| Định danh | `order_id`, `parcel_id`, `waybill_id`, `attempt_id`, `journey_id` | Biết kết luận đang áp dụng cho hàng nào và lần giao nào |
| Yêu cầu | `requirement_version`, dải nhiệt, giới hạn ngoài vùng, hiệu lực | Tránh áp chính sách hiện tại ngược cho lịch sử |
| Vùng | `zone_id`, loại vùng, khoảng hiệu lực, bằng chứng kiện vào/ra | Xác định đúng đoạn trong và ngoài vùng |
| Sự kiện | `event_id`, loại sự kiện, thời điểm xảy ra, người thao tác, điểm vận hành | Dựng lại lịch sử thực tế |
| Tiếp nhận dữ liệu | Thời điểm thiết bị ghi nhận và thời điểm máy chủ nhận | Phát hiện dữ liệu ngoại tuyến và cập nhật muộn |
| Nhiệt độ | Mã nguồn, khoảng dữ liệu, giá trị hoặc min/max hợp lệ, đơn vị, dấu hiệu thiếu dữ liệu | Phân biệt đạt, không đạt và chưa biết |
| Bàn giao | Bên giao, bên nhận, mã bảng kê, xác nhận, chênh lệch kiện | Quy trách nhiệm và xác định ranh giới giữ hàng |
| Quyết định | Loại chặn, lý do, bằng chứng, người duyệt, thời điểm, phạm vi | Kiểm soát ngoại lệ có thể kiểm toán |
| Giao nhận và COD | Mã bằng chứng giao hàng, kiện đã nhận, khoản phải thu và thực thu | Không tách kết luận bảo quản khỏi kết quả giao thực tế |

Nếu thay nhãn kiện, hệ thống phải giữ liên kết mã cũ và mã mới. Nếu chia kiện, lịch sử của phần hàng chuyển sang kiện con phải được truy nguyên. Không cho phép việc thay bao bì hoặc chia kiện tự xóa phần thời gian có liên quan; cũng không cộng hai lần cùng một khoảng lịch sử chỉ vì tồn tại hai mã liên kết.

## 4. Xác định khi nào một kiện thật sự ở trong vùng

Một lần quét `ENTER_ZONE` chỉ được dùng để đóng đồng hồ ngoài vùng khi thỏa đồng thời các điều kiện đã thỏa thuận:

1. Nhận diện đúng kiện, đúng hành trình đang mở.
2. Vùng phù hợp với yêu cầu của kiện và có hiệu lực tại thời điểm sự kiện.
3. Có bằng chứng kiện đã được tiếp nhận vào vùng, không chỉ là đã đến cổng kho.
4. Sự kiện có thời gian hợp lệ và không bị xung đột với chứng từ bàn giao.

GPS nằm trong khuôn viên, một ảnh trước cửa kho hoặc nút bấm “đã về điểm” không đương nhiên đáp ứng bốn điều kiện này.

Ví dụ, lúc 09:08 kiện đến điểm trung chuyển nhưng đến 09:14 mới được xác nhận vào vùng hợp lệ. Đoạn ngoài vùng kết thúc lúc 09:14, không phải 09:08. Khoảng sáu phút chờ vẫn phải được phản ánh.

Nếu một khu vực không còn được công nhận trong một khoảng thời gian, sự hiện diện tại đó không đủ để chứng minh kiện đã trở về vùng hợp lệ trong khoảng đó. BA cần hỏi rõ dữ liệu hiệu lực đến từ đâu, ai xác nhận và hệ thống xử lý hồ sơ đã tính trước đó như thế nào. Không âm thầm thay lịch sử trạng thái theo danh sách vùng mới nhất.

Các sự kiện kho liên quan có thể được diễn giải như sau:

| Sự kiện | Tác động đến đồng hồ ngoài vùng |
|---|---|
| Chấp nhận kiện trong vùng đã xác minh | Ghi trạng thái trong vùng; chưa mở đoạn ngoài vùng |
| Chấp nhận kiện ở ngoài vùng | Mở đoạn ngoài vùng từ thời điểm chấp nhận |
| Rời vùng hợp lệ | Mở đoạn ngoài vùng nếu chưa có đoạn đang mở |
| Vào vùng hợp lệ đã xác minh | Đóng đoạn ngoài vùng đang mở |
| Bàn giao cho lái xe hoặc đến kho | Chỉ đổi bên giữ hoặc điểm vận hành; không tự đóng đồng hồ |
| Thử giao không thành công | Giữ hành trình và đồng hồ phù hợp với vị trí thực tế |
| Giao cuối cùng hợp lệ | Chốt đoạn đang mở tại thời điểm người nhận chấp nhận bàn giao |
| Trả về và nhận lại vào vùng hợp lệ | Đóng đoạn đang mở, giữ tổng cũ và tiếp tục hồ sơ nếu chưa có quyết định đóng |

## 5. Tính thời gian: cộng dồn, không chồng lặp, không làm tròn để né ngưỡng

Giả sử lịch sử đã có đủ bằng chứng để xác định các đoạn ngoài vùng không chồng nhau. Mỗi đoạn có điểm bắt đầu `s` và điểm kết thúc `e`.

```text
Thời gian ngoài vùng đến t
  = tổng độ dài của các đoạn ngoài vùng đã đóng đến t
  + độ dài từ đầu đoạn đang mở đến t, nếu có.

Giới hạn của DECOR-A-v1 = 1.800 giây.
Vượt thời gian khi tổng thời gian > 1.800 giây.
```

Sử dụng khoảng nửa kín `[s, e)` giúp sự kiện vào vùng và rời vùng ở cùng một ranh giới không làm phát sinh hai lần đếm. Hệ thống lưu và so sánh ở độ chính xác đã thống nhất, chẳng hạn giây; màn hình có thể quy đổi ra phút nhưng không được làm tròn xuống trước khi kiểm tra giới hạn.

Ví dụ:

- Đoạn 1: 08:20–08:25, bằng 5 phút.
- Đoạn 2: 09:00–09:08, bằng 8 phút.
- Đoạn 3: 10:00–10:12, bằng 12 phút.
- Tổng: 25 phút, còn 5 phút so với giới hạn của ví dụ.

Ở lần rời vùng thứ ba, đồng hồ không bắt đầu lại từ 0 về mặt tổng tích lũy. Nó bắt đầu một đoạn mới trên nền 13 phút đã dùng.

### Khoảng chưa xác định không phải là 0 phút

Nếu thiếu thời điểm rời vùng hoặc có hai sự kiện mâu thuẫn, không được tự chèn mốc thuận lợi để ra một tổng đẹp. Cần hiển thị:

- Phần thời gian đã có đủ bằng chứng.
- Khoảng chưa xác định cùng lý do.
- Kết luận “chưa đủ bằng chứng” đối với điều kiện thời gian, nếu không xác định được tổng hợp lệ.
- Người đang chịu trách nhiệm bổ sung hoặc đối chiếu chứng từ.

Trường hợp chỉ biết chắc tổng **ít nhất** 22 phút thì không nên trình bày thành “đã dùng 22 phút, còn 8 phút”. Phần còn lại chưa biết có thể đã làm kiện vượt ngưỡng. Một ước lượng vận hành phải được phân biệt với kết quả dùng để chấp thuận giao.

## 6. Dùng nhật ký quét mã và dữ liệu nhiệt độ đúng cách

### 6.1. Thời điểm xảy ra khác thời điểm hệ thống nhận

Một bản ghi cần phân biệt:

- `occurred_at`: thời điểm nghiệp vụ thực sự diễn ra theo bằng chứng được chấp nhận.
- `captured_at`: thời điểm thiết bị ghi sự kiện, nếu khác hoặc cần đối chiếu.
- `received_at`: thời điểm hệ thống trung tâm nhận được bản ghi.

Tổng thời gian được dựng theo lịch sử xảy ra đã xác minh, không theo thứ tự gói tin đến máy chủ. Chênh lệch đồng hồ, thiếu múi giờ hoặc thời gian thiết bị không đáng tin phải được xử lý như vấn đề chất lượng bằng chứng, không sửa bằng cách mặc định mọi việc xảy ra lúc đồng bộ.

### 6.2. Quét trùng và cập nhật sai thứ tự

| Tình huống | Cách xử lý nghiệp vụ cần quy định |
|---|---|
| Cùng `event_id`, cùng nội dung được gửi lại | Ghi nhận một tác động; không cộng thêm phút, không đổi người giữ lần nữa |
| Cùng `event_id` nhưng nội dung khác | Đánh dấu xung đột; không âm thầm ghi đè bản gốc |
| Hai mã sự kiện khác nhau nhưng cùng quét lặp một lần vào vùng | Đối chiếu trạng thái và bằng chứng; không đóng rồi mở lại đồng hồ chỉ vì thêm một lần quét |
| Nhận sự kiện vào vùng trước sự kiện rời vùng trước đó | Giữ dấu vết, chờ hoặc đối chiếu trình tự; không tính ra thời gian âm |
| Nhận muộn sự kiện hợp lệ nằm giữa hai sự kiện đã có | Dựng lại các đoạn liên quan và lưu phiên bản kết quả trước/sau |
| Có xác nhận đến kho nhưng không có xác nhận vào vùng | Không tự kết thúc đoạn ngoài vùng |

Tính chống lặp ở đây là yêu cầu vận hành: gửi lại một bản ghi không được làm thay đổi số phút hoặc làm phát sinh thêm một lần bàn giao. Không cần chọn công nghệ cụ thể để diễn đạt và kiểm thử yêu cầu đó.

### 6.3. Không biến một điểm đo thành cả khoảng đo

Đối với nhiệt độ, BA cần phân biệt ba loại dữ liệu:

1. **Điểm đo riêng lẻ:** cho biết giá trị tại một thời điểm theo phạm vi được công nhận.
2. **Bản ghi bao phủ một khoảng:** chỉ có thể kết luận cho khoảng đó khi nguồn và cách xác nhận độ bao phủ đã được chấp thuận.
3. **Khoảng trống hoặc bản ghi không hợp lệ:** không có bằng chứng đủ để kết luận đạt.

Ví dụ một bản tổng hợp ghi min/max là 20°C/24°C cho 09:00–09:08 nhưng cờ độ bao phủ báo thiếu 09:04–09:06. Không được dùng min/max đó để công nhận toàn bộ tám phút. Cần hiển thị hai phút chưa có bằng chứng.

Nếu phát hiện 27°C trong một bản ghi hợp lệ thuộc phạm vi theo dõi, quy tắc `DECOR-A-v1` tạo ngoại lệ nhiệt độ. Không lấy nhiệt độ trung bình 23°C của cả chuyến để làm mất dấu lần vượt dải đó. Kết luận “có ngoại lệ” cũng không đồng nghĩa với “hàng đã hỏng”; quyết định về hàng thuộc hồ sơ đánh giá riêng của vai trò được giao.

## 7. Tách trạng thái vận chuyển khỏi trạng thái kiểm soát điều kiện

Không nên đưa mọi ý nghĩa vào một danh sách trạng thái duy nhất. Một kiện có thể vừa “đang giao” về mặt hành trình, vừa “chờ xác minh dữ liệu” về mặt điều kiện.

| Chiều trạng thái | Ví dụ giá trị | Câu hỏi được trả lời |
|---|---|---|
| Hành trình kiện | Tại kho, đang trung chuyển, đang giao, đã giao, đang hoàn | Hàng đang ở bước nào? |
| Hiện diện vùng | Trong vùng hợp lệ, ngoài vùng, chưa xác minh | Đồng hồ ngoài vùng phải hoạt động ra sao? |
| Bằng chứng nhiệt độ | Đủ và trong dải, có giá trị ngoài dải, thiếu hoặc xung đột | Có đủ căn cứ đáp ứng yêu cầu nhiệt không? |
| Thời gian ngoài vùng | Trong giới hạn, vượt giới hạn, chưa xác định | Điều kiện thời gian có đạt không? |
| Quyết định vận hành | Được tiếp tục, chờ xác minh, bị chặn, có phê duyệt ngoại lệ | Bước tiếp theo nào được phép? |
| COD | Chưa phát sinh phải thu, đã thu, chờ nộp, đã đối soát, có chênh lệch | Tiền đang ở đâu và đã khớp chưa? |

Một quy tắc chấp thuận tiếp tục thông thường của ví dụ là:

```text
Được tiếp tục khi:
  đúng kiện và đúng phiên bản yêu cầu;
  lịch sử cần thiết đã được xác minh;
  bằng chứng nhiệt độ bắt buộc đầy đủ và trong dải;
  tổng thời gian ngoài vùng xác định được và không vượt giới hạn;
  không có chặn chưa được giải quyết.

Điều kiện trên không tự tạo bằng chứng giao hàng,
không tự xác nhận đã thu COD và không thay xác nhận bàn giao.
```

Khi có nhiều vấn đề, hồ sơ phải giữ tất cả lý do. Bổ sung được dữ liệu nhiệt độ không tự gỡ chặn vượt thời gian. Một phê duyệt ngoại lệ phải nói rõ chặn nào được giải quyết, cho phép bước nào, áp dụng cho kiện nào và dựa trên bằng chứng nào. Không dùng nút “bỏ qua” chung cho toàn bộ vận đơn.


### Luồng quyết định dựa trên bằng chứng

Sơ đồ sau xét một kiện và một bước nghiệp vụ cụ thể; quyền tiếp tục không tự sinh kết quả giao hay thu tiền. Khi nhiều điều kiện cùng lỗi, hệ thống giữ tất cả lý do, dù sơ đồ trình bày theo thứ tự để dễ đọc.

```mermaid
flowchart TD
    A["Nhận diện kiện, hành trình và phiên bản yêu cầu"] --> B{"Đủ bằng chứng bắt buộc?"}
    B -->|Không hoặc xung đột| F["Chờ xác minh và giao người xử lý"]
    B -->|Có| C{"Bằng chứng nhiệt độ trong dải?"}
    C -->|Không| G["Chặn bước tiếp theo và lập hồ sơ ngoại lệ"]
    C -->|Có| D{"Kết quả thời gian ngoài vùng?"}
    D -->|Chưa xác định| F
    D -->|Vượt giới hạn| G
    D -->|Không vượt| E{"Còn chặn chưa giải quyết?"}
    E -->|Có| G
    E -->|Không| H["Cho phép bước tiếp theo đúng phạm vi"]
    H --> I["Ghi riêng bàn giao, bằng chứng giao và COD"]
    F --> J["Giữ sự kiện gốc và lưu phiên bản kết luận"]
    G --> J
```

## 8. Sản phẩm mẫu: giao một phần và đối soát COD

### 8.1. Dữ kiện

Ngày giả định **12/05/2030**, tất cả thời điểm dưới đây cùng múi giờ **UTC+07:00**. Đơn `DH-701` có hai kiện sản phẩm trang trí DECOR-A, cùng vận đơn nội bộ `VD-701` và cùng chính sách `DECOR-A-v1`:

| Kiện | Số tiền COD phân bổ đã được xác nhận trước giao | Kết quả dự kiến cần kiểm tra |
|---|---:|---|
| `K-701-1` | 400.000 đồng | Được xem xét giao trong lần `LG-01` |
| `K-701-2` | 300.000 đồng | Được xem xét giao trong cùng lần `LG-01` |
| Tổng đơn | 700.000 đồng | Dịch vụ cho phép giao một phần; số phải thu theo kiện đã được thống nhất |

Phân bổ COD theo kiện là dữ kiện của tình huống, không phải quy tắc mặc định cho mọi đơn hàng. Nếu hợp đồng chỉ cho thu trọn đơn, BA phải làm rõ trước khi cho phép giao một phần.

Các vùng `Z-A`, `Z-B` và `Z-C` được công nhận cho mặt hàng này tại các thời điểm liên quan. Khi bắt đầu lúc 08:00, cả hai kiện đã được chấp nhận trách nhiệm trong `Z-A` với bằng chứng đầy đủ.

| Thời điểm xảy ra | `K-701-1` | `K-701-2` | Bằng chứng nghiệp vụ |
|---|---|---|---|
| 08:20 | Rời `Z-A` | Rời `Z-A` | Quét ra vùng gắn từng mã kiện |
| 08:25 | Vào lại `Z-A` | Vào lại `Z-A` | Xác nhận tiếp nhận trong vùng |
| 09:00 | Rời `Z-A` | Rời `Z-A` | Bảng kê xuất và quét kiện |
| 09:08 | Vào `Z-B` | Vào `Z-B` | Xác nhận vùng tại điểm trung chuyển |
| 10:00 | Rời `Z-B` | Rời `Z-B` | Bàn giao cho nhân viên giao; mở đoạn ngoài vùng mới |
| 10:10 | Chưa kết thúc giao | Thử giao chưa thành công vì người nhận chưa nhận kiện này | Nhật ký lần giao ghi theo từng kiện, không có bằng chứng nhận `K-701-2` |
| 10:12 | Người nhận chấp nhận `K-701-1`, có bằng chứng giao hợp lệ, thu 400.000 đồng | Vẫn ngoài vùng | Bằng chứng giao hàng và bản ghi thu tiền chỉ rõ `K-701-1` |
| 10:19 | Không còn thuộc hành trình theo dõi đang mở | Nhận lại vào `Z-C` | Quét vào vùng được xác nhận cho `K-701-2` |

Trong dữ kiện gốc này, hồ sơ nhiệt độ của mỗi kiện được nguồn đã chấp thuận xác nhận bao phủ đầy đủ từ 08:00 đến điểm kết thúc tương ứng của bảng. Min/max của các khoảng hợp lệ đều là **20°C/24°C**, không có khoảng thiếu hay bản ghi xung đột. Đây là một **dữ kiện bằng chứng của bài tập**, không phải kết luận rút ra từ hai điểm đo đầu và cuối.

### 8.2. Phân tích thời gian và quyết định

| Kiện | Các đoạn ngoài vùng | Tổng | Đánh giá |
|---|---|---:|---|
| `K-701-1` | 5 phút + 8 phút + 12 phút | 25 phút | Không vượt 30 phút; bằng chứng nhiệt độ cũng đầy đủ và trong dải |
| `K-701-2` | 5 phút + 8 phút + 19 phút | 32 phút | Vượt giới hạn 2 phút dù dữ liệu nhiệt độ trong dải |

Ở thời điểm 10:17, `K-701-2` vừa tích lũy đúng 30 phút. Sau thời điểm đó, khi kiện vẫn ngoài vùng, điều kiện thời gian bị vượt. Không cần chờ quét vào vùng lúc 10:19 mới nhận diện việc vượt ngưỡng nếu hệ thống đang có đoạn ngoài vùng mở và mốc thời gian đáng tin.

Tại 10:19, ghi nhận vào vùng đóng đoạn đang mở, nhưng **không** biến 32 phút thành 0 và **không** xóa cờ vượt thời gian. Kiện phải chờ quyết định xử lý; không tự đưa vào lần giao tiếp theo chỉ vì đã quay lại vùng.

Kết quả tổng hợp:

- Đơn `DH-701`: giao một phần, chưa hoàn tất toàn đơn.
- Vận đơn `VD-701`: một kiện đã giao, một kiện bị chặn chờ xử lý.
- `K-701-1`: đã giao theo `LG-01`, giữ bằng chứng giao và kết quả kiểm soát tương ứng.
- `K-701-2`: chưa giao, đã quay vào vùng, có ngoại lệ vượt thời gian cần người có thẩm quyền xử lý.

### 8.3. COD không được suy ra từ việc quét cả vận đơn

Trong tình huống này, khoản phải thu cho phần đã giao hợp lệ là **400.000 đồng**. Kiện còn lại chưa giao nên chưa phát sinh khoản thu 300.000 đồng theo quy tắc đã cho.

Nếu bảng kê nhân viên giao ghi “phải nộp 700.000 đồng” chỉ vì vận đơn có tổng COD 700.000 đồng, hệ thống phải phát hiện chênh lệch **300.000 đồng** giữa bảng kê đó và phần giao đã được xác nhận. Cần mở đối soát, không tự kết luận nhân viên giao thiếu tiền.

Tối thiểu cần đối chiếu ba bằng chứng:

1. Bằng chứng giao hàng: người nhận chấp nhận kiện nào, thời điểm nào.
2. Bản ghi thu tiền: thực thu bao nhiêu, cho kiện/lần giao nào.
3. Bảng kê COD và chứng từ nộp: phải nộp, đã nộp và phần chênh lệch.

“Đã thu 400.000 đồng” vẫn khác “đã nộp và đối soát đủ 400.000 đồng”. Hệ thống không tự đánh dấu toàn bộ COD của đơn đã hoàn thành chỉ vì một kiện được giao.


### 8.4. Hồ sơ đầu ra hoàn chỉnh tại 10:19

Sản phẩm bàn giao của BA là bảng kết luận có thể đối chiếu chứng từ, không chỉ một nhãn đạt/không đạt. Bảng dưới áp dụng cho **dữ kiện gốc**; hồ sơ phải liên kết đến từng sự kiện trong bảng 8.1 và lưu phiên bản kết luận.

| Phạm vi | Kết luận phải ghi | Bằng chứng và hành động tiếp theo |
|---|---|---|
| Yêu cầu chung | Hai kiện thuộc hành trình đã nhận trách nhiệm lúc 08:00; áp dụng `DECOR-A-v1` | Giữ phiên bản chính sách và chứng cứ tiếp nhận trong `Z-A` |
| `K-701-1` | Tổng ngoài vùng 1.500 giây; nhiệt độ đủ và trong dải đến giao lúc 10:12; hành trình đã kết thúc bằng bàn giao hợp lệ | Giữ ba đoạn thời gian, bằng chứng giao `LG-01` và khoản thực thu 400.000 đồng |
| `K-701-2` | Tổng ngoài vùng 1.920 giây; vào `Z-C` lúc 10:19; nhiệt độ đủ và trong dải đến mốc báo cáo; chưa giao, hành trình chưa đóng | Giữ chặn vượt thời gian; vai trò kiểm soát xem hồ sơ trước khi quyết định bước tiếp theo |
| `DH-701` và `VD-701` | Giao một phần: một kiện đã giao, một kiện chưa giao và bị chặn | Mở được từng kết luận cấp kiện; không gắn nhãn hoàn tất toàn đơn |
| COD lần `LG-01` | Phải thu cho phần đã giao 400.000 đồng; thực thu 400.000 đồng | Chưa kết luận đã nộp/đối soát vì đề chưa cung cấp chứng từ nộp; không ghi hoàn thành 700.000 đồng |
| Nếu bảng kê ghi phải nộp 700.000 đồng | Chênh 300.000 đồng so với phần giao hợp lệ | Giao bộ phận đối soát kiểm tra phạm vi bảng kê và chứng từ; chưa quy kết thiếu tiền |

**Lý do chọn thiết kế:**

1. **Kết luận theo kiện, tổng hợp lên đơn:** Hai kiện có lịch sử cuối khác nhau; quyết định chung cho vận đơn sẽ che ngoại lệ của `K-701-2` hoặc chặn nhầm phần đã giao.
2. **Giữ đồng hồ và bằng chứng nhiệt độ độc lập:** 1.920 giây vẫn vi phạm dù dữ liệu nhiệt độ trong dải. Nhờ tách hai điều kiện, bổ sung một loại bằng chứng không gỡ nhầm chặn khác.
3. **Nối kết quả giao với nghĩa vụ COD:** Khoản phải thu dựa trên kiện thực nhận theo thỏa thuận giao một phần, còn việc nộp tiền dựa trên chứng từ riêng; vì vậy không suy ra nghĩa vụ 700.000 đồng hoặc kết quả đã đối soát từ nhãn vận đơn.
4. **Lưu quyết định có phạm vi và phiên bản:** Vai trò kiểm soát phải chỉ rõ xử lý chặn nào cho kiện nào; kết quả tính lại sau đồng bộ không ghi đè mất căn cứ đã dùng trước đó.

**Nhánh ngoại lệ đã xử lý:** `K-701-2` quay vào vùng nhưng vẫn giữ chặn 32 phút, không tự cho giao lại. Nếu bản quét vào `Z-C` lúc 10:19 được gửi lại cùng mã và cùng nội dung, giữ nguyên 1.920 giây, không tạo lần bàn giao hoặc lần giao mới. Biến thể dữ liệu muộn sau giao được tách riêng ở mục 9.2, không trộn với dữ kiện gốc.

## 9. Ngoại tuyến, sửa sai và chuyển trách nhiệm

### 9.1. Khi mất kết nối

Ứng dụng giao nhận có thể còn dữ liệu cục bộ trong khi trung tâm chưa có đủ lịch sử. Cần hiển thị rõ trạng thái chưa đồng bộ, thời điểm cập nhật cuối và các hành động đang chờ xác minh. Không hiển thị “đạt yêu cầu” như một kết luận chung cuộc chỉ vì chưa nhận được cảnh báo.

Một chính sách ngoại tuyến cần trả lời cụ thể:

- Thiết bị có dữ liệu yêu cầu và lịch sử kiện đầy đủ đến thời điểm nào?
- Bằng chứng tạo ngoại tuyến nào được chấp nhận, bởi ai và khi nào?
- Tình huống nào phải tạm dừng bàn giao vì không chứng minh được điều kiện?
- Dữ liệu tải lại được nối với đúng kiện, đúng lần giao và đúng người giữ ra sao?
- Nếu kết quả sau đồng bộ khác kết quả đã hiển thị, ai nhận hồ sơ xử lý?

Chính sách của bài yêu cầu chờ xác minh nếu thiếu bằng chứng bắt buộc. Việc kết nối trở lại chỉ là điều kiện để nhận dữ liệu, không tự gỡ mọi chặn.

### 9.2. Sự kiện muộn có thể đổi kết luận nhưng không xóa sự thật

Giả sử `K-701-1` đã được ghi nhận giao lúc 10:12. Sau đó một bản ghi ngoại tuyến hợp lệ cho thấy có giá trị 27°C lúc 09:05 thuộc phạm vi cần theo dõi. Khi bản ghi được xác minh:

- Bổ sung ngoại lệ nhiệt độ vào lịch sử của `K-701-1`.
- Giữ bằng chứng giao lúc 10:12 và số tiền thực tế đã thu.
- Đánh dấu kết luận kiểm soát trước đó không còn đủ căn cứ, mở hồ sơ hậu kiểm.
- Chuyển cho vai trò xử lý được chỉ định để quyết định bước tiếp theo với hàng và hồ sơ dịch vụ.
- Không tự phát sinh khoản hoàn tiền, khoản thu mới hoặc đổi trạng thái đối soát tiền nếu chưa có quy tắc và quyết định tương ứng.

Đây là **biến thể độc lập** của tình huống gốc, không được vừa giữ giả định “toàn bộ dữ liệu đều trong dải” vừa cộng thêm bản ghi 27°C mà không nói rõ dữ kiện đã thay đổi.

### 9.3. Trách nhiệm theo từng khoảng giữ hàng

Mỗi khoảng cần xác định được bên đang giữ hàng, điểm vận hành và xác nhận chuyển giao. Nếu vượt thời gian trong đoạn từ kho đến nhân viên giao, không thể quy trách nhiệm chỉ theo người đã tải dữ liệu lên sau cùng.

Khi hai phía ghi nhận lệch nhau, ví dụ kho ghi giao lúc 10:00 nhưng nhân viên giao chỉ xác nhận nhận lúc 10:04, hồ sơ phải nêu khoảng bàn giao chưa thống nhất. Bằng chứng đối chiếu có thể gồm bảng kê, nhật ký quét và xác nhận nhận thực tế. Không tự gán bốn phút tranh chấp cho một phía để hoàn tất báo cáo.

Nhân viên kho xác nhận vào/ra vùng; người giao xác nhận lần giao và bằng chứng nhận; người quản lý dữ liệu kiểm tra bản ghi xung đột; vai trò kiểm soát có quyền phê duyệt ngoại lệ. Việc phân quyền này phải được chốt theo tổ chức thực tế, không mặc định người quét được tự gỡ chặn do chính lần quét đó tạo ra.

## 10. Tiêu chí nghiệm thu cho các điểm dễ sai

Các tiêu chí dưới đây kiểm tra tác động nghiệp vụ, không ràng buộc một cách triển khai công nghệ cụ thể.

| Mã | Cho trước và sự kiện kiểm thử | Kết quả cần nghiệm thu |
|---|---|---|
| AC-01 | Kiện có các đoạn ngoài vùng 5, 8 và 12 phút, bằng chứng đầy đủ | Tổng 25 phút; không phải chỉ 12 phút; truy ra được cả ba đoạn |
| AC-02 | Tổng là đúng 1.800 giây; sau đó tăng lên 1.801 giây khi kiện vẫn ngoài vùng | Mốc đầu chưa vượt; mốc sau vượt. Nhãn làm tròn trên màn hình không thay kết quả |
| AC-03 | Quét vào vùng lúc 08:25 được gửi hai lần với cùng mã và nội dung | Chỉ một tác động; tổng thời gian, số bàn giao và số lần giao không tăng |
| AC-04 | Cùng mã sự kiện nhưng một bản ghi ghi 08:25, bản khác ghi 08:20 | Tạo xung đột cần xử lý; không chọn mốc có lợi rồi ghi đè im lặng |
| AC-05 | Máy chủ nhận sự kiện vào vùng trước bản ghi rời vùng gửi muộn | Không tạo số phút âm; khi đủ bằng chứng, dựng đúng đoạn theo thời điểm xảy ra và lưu dấu tính lại |
| AC-06 | Kiện quét đến kho 09:08, xác nhận vào vùng 09:14 | Dùng 09:14 để kết thúc đoạn ngoài vùng, nếu cả hai bằng chứng được xác minh |
| AC-07 | Kiện có tổng ngoài vùng 32 phút rồi được nhận lại vào vùng | Đóng đoạn đang mở nhưng giữ tổng 32 phút và chặn vượt thời gian |
| AC-08 | Tổng ngoài vùng 25 phút, có khoảng dữ liệu nhiệt độ bị thiếu | Không tự cho đạt toàn bộ điều kiện; chỉ rõ khoảng thiếu và chờ xác minh |
| AC-09 | Nhiệt độ đầy đủ trong dải nhưng tổng ngoài vùng vượt 30 phút | Vẫn bị chặn vì điều kiện thời gian; không dùng nhiệt độ bình thường để miễn điều kiện này |
| AC-10 | Một bản ghi nhiệt độ hợp lệ là 27°C, các bản còn lại bình thường | Giữ ngoại lệ nhiệt độ; không dùng trung bình cả chuyến để gỡ ngoại lệ |
| AC-11 | Giao `K-701-1`, chưa giao `K-701-2`, thực thu 400.000 đồng | Đơn giao một phần; COD phần giao là 400.000 đồng; không ghi đã giao hoặc đã thu đủ 700.000 đồng |
| AC-12 | Nhân viên tải lại cùng bằng chứng giao và thu tiền sau mất mạng | Không tạo thêm lần giao thành công, không thu hộ hai lần, không cộng thêm tiền phải nộp |
| AC-13 | Dữ liệu muộn làm phát hiện ngoại lệ sau khi đã giao | Giữ bằng chứng giao và thực thu, mở hậu kiểm, lưu người xử lý; không sửa lịch sử thành chưa giao |
| AC-14 | Người không có quyền thử bỏ chặn hoặc đổi phiên bản yêu cầu để làm kiện đạt | Không chấp nhận hành động; giữ dấu vết yêu cầu và lý do từ chối |
| AC-15 | Một kiện đổi mã nhãn hoặc được đưa vào lần giao thứ hai | Lịch sử và tổng tích lũy vẫn truy nguyên; không có reset ngầm |

Khi nghiệm thu, mỗi kết quả tính lại nên có mã phiên bản, thời điểm tính, tập sự kiện đầu vào và lý do khác với kết quả trước. Nhờ vậy, kho, giao nhận và đối soát COD có thể nói về cùng một phiên bản sự thật thay vì ba báo cáo khác nhau.

## 11. Thông tin nên có trên màn hình và báo cáo vận hành

Một màn hình kiện hữu ích cần trả lời nhanh: kiện nào, đang do ai giữ, tổng thời gian bao nhiêu, bằng chứng còn thiếu ở đâu và ai xử lý tiếp.

**Ở cấp kiện:** hiển thị phiên bản yêu cầu, vùng hiện tại hoặc “chưa xác minh”, đoạn ngoài vùng đang mở, tổng đã xác định, trạng thái dữ liệu nhiệt độ, lần đồng bộ cuối, tất cả lý do chặn và người phụ trách. Nếu thời gian chưa xác định được, không hiển thị một con số “còn lại” có vẻ chắc chắn.

**Ở cấp đơn/vận đơn:** hiển thị số kiện đã giao, chưa giao, bị chặn và đang hoàn; cho phép mở xuống từng kiện. Tổng hợp không được che khuất một kiện có ngoại lệ.

**Ở cấp bàn giao:** hiển thị danh sách kiện, thời điểm hai bên xác nhận, vùng nhận, kiện thiếu/thừa và khoảng thời gian còn tranh chấp.

**Ở cấp COD:** nối được kiện đã giao với khoản phải thu, thực thu và bảng kê nộp tiền. Không lấy trạng thái nhiệt độ thay cho bằng chứng thu tiền hoặc lấy tổng COD của vận đơn thay cho khoản phải thu của phần đã giao.

Một số chỉ số phục vụ kiểm soát có thể gồm số kiện vượt thời gian, số kiện thiếu bằng chứng nhiệt độ, số hồ sơ chờ xác minh và số kết luận thay đổi do đồng bộ muộn. Khi lập tỷ lệ, cần nêu mẫu số và kỳ đo, chẳng hạn “số kiện có hồ sơ theo dõi đã đóng trong ngày”, thay vì trộn kiện với đơn hoặc lần giao. Các chỉ số này dùng để tìm điểm đứt trong quy trình, không tự chứng minh lỗi của một cá nhân.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Cứ quét đến kho là dừng đồng hồ | Nhầm điểm vận hành với vùng hợp lệ; bỏ mất thời gian chờ tiếp nhận | Sai: dùng 09:08 đến kho. Đúng: dùng 09:14 khi có xác nhận kiện vào vùng có hiệu lực |
| Vào lại vùng hoặc đổi vận đơn thì đặt tổng về 0 | Nhầm kết thúc một đoạn với xóa cả hành trình; cho kiện vi phạm tiếp tục | Giữ các đoạn đã đóng và liên kết mã; 32 phút vẫn là 32 phút sau khi vào vùng |
| Thấy các điểm đo đều trong dải thì tự lấp khoảng thiếu | Nhầm điểm đo với bằng chứng bao phủ; biến chưa biết thành đạt | Giữ rõ khoảng 09:04–09:06 thiếu dữ liệu, chờ xác minh; không sao chép 22°C để lấp chỗ trống |
| Mỗi lần tải lại sự kiện đều cộng tác động mới | Không phân biệt bản gửi lại và sự kiện nghiệp vụ mới; đếm phút, giao hàng hoặc COD hai lần | Cùng mã và nội dung chỉ có một tác động; cùng mã khác nội dung phải vào hồ sơ xung đột |
| Dựng hành trình theo thứ tự máy chủ nhận | Bỏ qua ngoại tuyến và thời điểm xảy ra; tạo thời gian âm hoặc quy sai người giữ | Đối chiếu thời điểm xảy ra, bảng kê và xác nhận, dựng lại đoạn có phiên bản; chưa rõ thì đánh dấu chưa xác định |
| Một kiện đã nhận thì đánh dấu toàn vận đơn đã giao và phải thu toàn COD | Dùng sai cấp đối tượng; bảng kê có thể cao hơn nghĩa vụ thực tế | Ghi từng kiện và lần giao; với tình huống mẫu chỉ phát sinh 400.000 đồng, tách thực thu khỏi đã nộp |
| Xóa bằng chứng giao để che ngoại lệ được phát hiện muộn | Nhầm sửa kết luận với sửa sự thật; mất căn cứ đối soát và trách nhiệm | Giữ bằng chứng giao, thực thu và sự kiện gốc; mở hậu kiểm, lưu kết luận trước/sau và người xử lý |

## Bài thực hành

Bốn bài dưới đây độc lập, đều áp dụng `DECOR-A-v1` cho sản phẩm trang trí hư cấu, trơ đã nêu. Không cộng thời gian hoặc tiền giữa các ca. Thực hiện theo thứ tự từ tính toán cơ bản đến xử lý dữ liệu và đặc tả tổng hợp.

### Đề bài

**Bài 1 (Ca A) — Giới hạn và làm tròn:** Kiện `A-01` đã có 13 phút ngoài vùng. Kiện rời vùng lúc 10:00:00 và được người nhận chấp nhận bàn giao lúc 10:17:01. Bằng chứng nhiệt độ đầy đủ, trong dải. Đầu ra: tính tổng theo giây và phút, kết luận theo ngưỡng, nêu tác động nếu bàn giao đã xảy ra. Có được kết luận đạt thông thường chỉ vì màn hình hiển thị “30 phút” không?

**Bài 2 (Ca B) — Dữ liệu thiếu:** Kiện `B-01` có các đoạn ngoài vùng đã xác minh tổng cộng 24 phút. Hồ sơ nhiệt độ thiếu khoảng 09:04–09:06. Các điểm đo đã có đều là 22°C. Người dùng đề nghị tự điền 22°C cho hai phút thiếu để hoàn tất giao. Đầu ra: lập kết luận riêng cho điều kiện thời gian và nhiệt độ, quyết định bước tiếp theo cùng bằng chứng cần bổ sung.

**Bài 3 (Ca C) — Quét trùng và ngoại tuyến:** Kiện `C-01` rời vùng lúc 14:00 và vào lại lúc 14:08. Bản ghi vào vùng được tải lên hai lần với cùng mã. Bản ghi rời vùng đến máy chủ sau đó. Kiện chưa có đoạn ngoài vùng nào khác. Sau khi xác minh đủ dữ liệu, tổng là 8 hay 16 phút? Đầu ra: nêu tổng sau xác minh, tác động của bản gửi lại và quy tắc dựng trình tự; viết một tiêu chí nghiệm thu chứng minh không cộng lặp. Có được dùng thứ tự máy chủ nhận để kết luận trình tự bất khả thi không?

**Bài 4 (Ca D) — Thiết kế kết quả giao một phần và COD:** Đơn `D-01` gồm hai kiện được phép giao riêng, COD phân bổ lần lượt 250.000 và 150.000 đồng. Kiện thứ nhất đã giao, có bằng chứng thu 250.000 đồng; kiện thứ hai bị chặn trước khi giao do vượt thời gian. Bảng kê ghi phải nộp 400.000 đồng. Đầu ra: lập dòng kết quả cho đơn, hai kiện và COD; tính chênh lệch cần điều tra; viết hai tiêu chí nghiệm thu về giao một phần và đối soát. Dữ kiện chưa cung cấp chứng từ nộp tiền: có đủ căn cứ kết luận người giao thiếu tiền không?

<details>
<summary>Đáp án gợi ý cho bốn bài thực hành</summary>

- **Bài 1 (Ca A):** 13 phút + 17 phút 1 giây = **30 phút 1 giây**, tức 1.801 giây. Vượt giới hạn 1 giây. Không được dùng nhãn làm tròn để chấp thuận thông thường. Nếu bàn giao đã thực sự xảy ra thì giữ sự thật đó, đồng thời mở ngoại lệ và hồ sơ xử lý tương ứng.
- **Bài 2 (Ca B):** Điều kiện thời gian đã biết là trong giới hạn, nhưng bằng chứng nhiệt độ chưa đầy đủ. Không có căn cứ tự điền dữ liệu. Giữ khoảng thiếu, yêu cầu bổ sung hoặc đánh giá theo thẩm quyền; chưa chấp thuận giao tiếp theo luồng thông thường.
- **Bài 3 (Ca C):** Tổng là **8 phút** sau khi các sự kiện được xác minh. Bản tải lại không tạo thêm tác động. Thứ tự nhận chỉ cho biết việc đồng bộ, không thay thế thứ tự nghiệp vụ; hệ thống cần dựng lại lịch sử thay vì tạo thời gian âm hoặc cộng lặp. **Tiêu chí nghiệm thu:** Cho trước hai bản vào vùng cùng mã/cùng nội dung và bản rời vùng đến muộn, khi cả hai thời điểm được xác minh, thì tổng bằng 480 giây và chỉ có một lần vào vùng có tác động.
- **Bài 4 (Ca D):** Phần đã giao phát sinh phải thu **250.000 đồng** theo dữ kiện. Bảng kê cao hơn **150.000 đồng** so với phần giao đã xác nhận. Đây là chênh lệch cần đối soát, chưa phải bằng chứng người giao thiếu tiền. Cần đối chiếu thêm chứng từ nộp trước khi kết luận nghĩa vụ đã được hoàn thành. **Dòng kết quả:** đơn giao một phần; kiện thứ nhất đã giao và thực thu 250.000 đồng; kiện thứ hai chưa giao, giữ chặn vượt thời gian; COD phần giao phải thu 250.000 đồng, chưa kết luận đã nộp. **Tiêu chí 1:** Cho trước chỉ kiện thứ nhất có bằng chứng nhận, khi tổng hợp, thì đơn không được chuyển thành đã giao toàn bộ. **Tiêu chí 2:** Cho trước bảng kê 400.000 đồng nhưng phần giao chỉ phải thu 250.000 đồng, khi đối soát, thì mở chênh 150.000 đồng và không tự gán người giao thiếu tiền.


</details>

## Câu hỏi tự kiểm tra

1. Vì sao không thể dùng một trường trạng thái đơn hàng để biểu diễn điều kiện theo dõi của mọi kiện?
2. Một kiện có đầy đủ dữ liệu nhiệt độ trong dải có đương nhiên được tiếp tục nghiệp vụ không? Vì sao?
3. Bằng chứng tối thiểu nào làm một lần vào vùng đủ căn cứ kết thúc đoạn ngoài vùng?
4. Vì sao min/max hợp lệ của phần dữ liệu đã nhận không chứng minh được cả khoảng có dữ liệu bị thiếu?
5. Kết nối trở lại có tự gỡ mọi chặn và cho phép người quét tự phê duyệt ngoại lệ không?
6. Khi phát hiện ngoại lệ sau giao, vì sao phải giữ bằng chứng giao và thực thu thay vì chuyển ngược thành chưa giao?
7. Người tải bản ghi lên sau cùng có mặc nhiên chịu trách nhiệm toàn bộ khoảng giữ hàng không? Cần tra cứu gì?

<details>
<summary>Đáp án gợi ý cho bảy câu hỏi tự kiểm tra</summary>

1. **Không cùng cấp đối tượng:** mỗi kiện có lịch sử vùng, thời gian và bàn giao riêng; trạng thái đơn chỉ tổng hợp kết quả, có thể là giao một phần. Cần mở xuống được hồ sơ từng kiện để không che ngoại lệ.
2. **Không:** còn điều kiện thời gian, chất lượng lịch sử và các chặn đang mở. Hai chiều nhiệt độ và thời gian không thay thế nhau nên đạt một chiều chưa đủ căn cứ cho bước tiếp theo.
3. **Đúng kiện/hành trình, vùng phù hợp và có hiệu lực, bằng chứng tiếp nhận thực tế cùng thời điểm hợp lệ không xung đột bàn giao.** Các điều kiện này phân biệt vào vùng thật với chỉ đến điểm vận hành; sự kiện chưa đủ căn cứ không tự dừng đồng hồ.
4. **Khoảng được bao phủ bị đứt:** min/max chỉ áp dụng cho dữ liệu hợp lệ đã xác nhận, không nói lên điều gì ở khoảng trống. Phải hiển thị thiếu bằng chứng thay vì suy diễn hai điểm đầu/cuối hoặc số trung bình.
5. **Không:** kết nối chỉ giúp tiếp nhận dữ liệu, còn phải xác minh và tính lại. Phê duyệt phụ thuộc vai trò, phạm vi và lý do; người tạo sự kiện không tự có quyền gỡ chặn.
6. **Vì bàn giao và thu tiền là sự thật đã được chứng minh:** dữ liệu muộn thay đổi kết luận kiểm soát chứ không làm sự thật đó biến mất. Giữ lịch sử và mở hậu kiểm giúp xử lý đúng hàng, tiền và trách nhiệm.
7. **Không:** tải dữ liệu là hành vi đồng bộ, không chứng minh quyền giữ hàng. Cần tra bảng kê, xác nhận hai phía và các khoảng giữ hàng; khoảng tranh chấp phải được ghi rõ trước khi quy trách nhiệm.

</details>

## Checklist nghiệm thu

- [ ] Truy được đơn, từng kiện, vận đơn, hành trình và lần giao; tổng hợp không che kiện đang bị chặn.
- [ ] Mỗi kiện có phiên bản yêu cầu đã chốt, ranh giới so sánh và đơn vị thời gian rõ ràng.
- [ ] Mỗi lần vào vùng có chứng cứ hiện diện và hiệu lực vùng tại thời điểm xảy ra, không thay bằng quét đến kho.
- [ ] Tổng bằng các đoạn không chồng lặp cộng đoạn đang mở; đúng 1.800 giây chưa vượt, 1.801 giây là vượt trong ví dụ.
- [ ] Khoảng thiếu hoặc xung đột được hiển thị là chưa xác định; không tự lấp dữ liệu hoặc báo thời gian còn lại chắc chắn.
- [ ] Sự kiện gửi lại không tăng phút, số lần bàn giao, số lần giao hoặc tiền COD; cùng mã khác nội dung tạo hồ sơ xung đột.
- [ ] Sự kiện ngoại tuyến được đối chiếu theo thời điểm xảy ra; lưu tập bằng chứng và phiên bản kết quả trước/sau khi tính lại.
- [ ] Vào lại vùng, đổi nhãn, đổi vận đơn hoặc giao lại không xóa tổng và không tự giải phóng chặn.
- [ ] Giao một phần có bằng chứng nhận từng kiện, khoản phải thu được thỏa thuận và đối chiếu riêng với thực thu, bảng kê, chứng từ nộp.
- [ ] Ngoại lệ sau giao giữ bằng chứng giao và thu tiền, đồng thời tạo hậu kiểm có người chịu trách nhiệm.
- [ ] Mỗi quyết định gỡ chặn kiểm tra đúng thẩm quyền, lý do và phạm vi kiện/bước nghiệp vụ; không có nút bỏ qua toàn vận đơn.
- [ ] Mọi ngưỡng và dữ kiện DECOR-A được gắn nhãn giả định nội bộ cho hàng trang trí trơ; không trình bày như hướng dẫn cho hàng thực tế.

## 12. Kết luận nghiệp vụ

Theo dõi nhiệt độ và thời gian ngoài vùng là bài toán về **đúng đối tượng, đúng khoảng thời gian, đủ bằng chứng và rõ trách nhiệm**. Dải nhiệt độ không thay cho giới hạn thời gian; vào lại vùng không xóa lịch sử; đồng bộ thành công không tự chứng minh tuân thủ.

Một đặc tả tốt phải làm cho người ở kho, điểm trung chuyển, đội giao và bộ phận COD có thể dựng lại cùng một câu chuyện: kiện đã đi đâu, ai giữ trong từng khoảng, điều kiện nào được chứng minh, ngoại lệ nào còn mở, phần hàng nào thực sự được giao và khoản tiền nào thực sự phát sinh. Đó là cơ sở để chuyển trạng thái và nghiệm thu quy trình, thay vì chỉ có một nhãn “đạt” không giải thích được.


## Tài liệu tham khảo

Các chuẩn dưới đây phục vụ tra cứu mô hình sự kiện, định danh và bằng chứng truy vết; **không** xác lập dải 18–26°C hay giới hạn 30 phút của DECOR-A. Hai ngưỡng đó chỉ là giả định nội bộ của bài. Tại trang chính thức, tìm đúng tên tài liệu và phiên bản được tổ chức chọn áp dụng.

1. [GS1 — EPCIS](https://www.gs1.org/standards/epcis) — Tra cứu EPCIS 2.0 về sự kiện truy vết, thời điểm xảy ra/ghi nhận, vị trí và dữ liệu cảm biến; dùng để đặt câu hỏi về phạm vi bằng chứng nhiệt độ gắn với kiện hoặc vùng.
2. [GS1 — Core Business Vocabulary](https://www.gs1.org/) — Tra cứu CBV về từ vựng bước nghiệp vụ và tình trạng đối tượng; hỗ trợ thống nhất ý nghĩa các sự kiện vào/ra vùng và bàn giao thay vì đặt nhãn mỗi nơi một kiểu.
3. [GS1 — Global Traceability Standard](https://www.gs1.org/) — Tra cứu khung truy vết, sự kiện theo dõi trọng yếu và dữ liệu cần giữ qua các bên; dùng rà soát liên kết định danh, chứng từ và trách nhiệm của hành trình theo dõi điều kiện.
