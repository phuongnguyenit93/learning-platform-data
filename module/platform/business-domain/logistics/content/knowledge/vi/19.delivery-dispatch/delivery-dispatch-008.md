# Điều chỉnh tuyến khi người nhận đổi lịch hoặc đổi địa điểm

> **Trọng tâm bài học:** Biến yêu cầu đổi lịch hoặc địa điểm thành một kế hoạch giao khả thi, được xác nhận và truy vết đến từng kiện. **Nguyên tắc cốt lõi:** Chỉ kích hoạt phiên bản mới khi không tạo hai quyền thực thi cho cùng kiện; không dùng thay đổi kế hoạch để viết lại bằng chứng giao, trách nhiệm giữ hàng hay tiền đã thu.

## Mục tiêu học tập

- Phân biệt yêu cầu thay đổi, phiên bản tuyến có hiệu lực và sự kiện thực tế của từng kiện.
- Tính lại thời điểm đến, chờ, phục vụ và ảnh hưởng đến các cửa sổ giao khi thay địa điểm.
- Thiết kế điều kiện chấp thuận, xác nhận thực thi và bàn giao khi đổi tuyến hoặc đổi người giao.
- Xử lý quét trùng, sự kiện đến sai thứ tự và mất kết nối mà không giao trùng hoặc làm mất lịch sử.
- Xây dựng tiêu chí nghiệm thu cho giao một phần và COD còn phải thu sau khi đổi kế hoạch.

Trong điều phối giao hàng, yêu cầu “chiều mới có nhà” hoặc “giao sang văn phòng” không chỉ là sửa một trường lịch hẹn hay địa chỉ. Thay đổi đó có thể làm dịch chuyển các điểm giao khác, chuyển kiện sang một người giao khác, kéo dài thời gian giữ hàng và ảnh hưởng đến đối soát thu hộ. Một lời hứa với người nhận chưa đồng nghĩa với một tuyến giao mới đã có hiệu lực.

Bài học tập trung vào cách phân tích và kiểm soát việc đổi lịch, đổi địa điểm đối với hàng hóa thông thường trong quy trình giao nhận hợp lệ. Mục tiêu là biến yêu cầu thay đổi thành quyết định vận hành có thể thực hiện, truy vết được và nghiệm thu được, thay vì chỉ cập nhật địa chỉ hiển thị.

## 1. Nhận diện đúng đối tượng bị thay đổi

### 1.1. Không dùng một trạng thái để đại diện cho mọi đối tượng

| Đối tượng | Ý nghĩa trong bài | Tác động của việc đổi lịch hoặc địa điểm |
|---|---|---|
| Đơn hàng | Cam kết thương mại giữa bên bán và người mua | Không tự đổi giá trị hàng, số lượng đặt mua hay điều kiện thu tiền chỉ vì tuyến giao thay đổi |
| Kiện hàng | Đơn vị vật lý được nhận diện và quét mã khi xử lý, bàn giao, giao nhận | Phải biết từng kiện đang ở đâu, do ai giữ và kiện nào còn được phép điều chỉnh |
| Vận đơn | Hồ sơ vận chuyển liên kết hàng cần giao, dịch vụ và yêu cầu giao nhận | Lưu yêu cầu địa điểm, lịch giao và phạm vi kiện áp dụng; quan hệ một hay nhiều kiện phải được quy định trong hệ thống cụ thể |
| Lần giao | Một lần thực hiện việc giao cho một phạm vi kiện đã xác định | Lưu việc tiếp cận điểm giao, kết quả và bằng chứng; đổi lịch không mặc nhiên tạo một lần giao thất bại |
| Điểm dừng | Một lượt ghé trong kế hoạch tuyến, có thể phục vụ nhiều vận đơn | Có thể bị đổi vị trí, thời gian dự kiến hoặc bị tách thành nhiều điểm |
| Tuyến giao | Kế hoạch có thứ tự điểm dừng, người giao, phương tiện và thời gian | Cần phiên bản mới và xác nhận tiếp nhận khi nội dung thực thi thay đổi |
| Bàn giao | Sự chuyển trách nhiệm giữ một hoặc nhiều kiện giữa các bên | Không xảy ra chỉ vì hệ thống đã gán kiện sang tuyến hoặc người giao mới |

Ví dụ, một đơn gồm hai kiện K1 và K2, cùng liên kết với vận đơn V1 trong mô hình đang sử dụng. K1 đã giao có bằng chứng, K2 còn trên xe. Người nhận muốn chuyển K2 sang địa điểm khác. Phạm vi thay đổi là K2, không phải toàn bộ đơn hoặc cả hai kiện. Bằng chứng giao K1 vẫn gắn với địa điểm thực tế trước đó.

Nếu hệ thống quản lý mỗi kiện bằng một vận đơn riêng, cần dùng đúng các vận đơn tương ứng. Không mặc định mọi doanh nghiệp đều cho phép nhiều kiện trên một vận đơn.

### 1.2. Tách ba lớp thông tin

1. **Yêu cầu thay đổi:** Người nhận muốn gì, yêu cầu đã được xác minh hay chưa, đang chờ ai quyết định.
2. **Kế hoạch thực thi:** Tuyến, điểm dừng, lịch dự kiến, người giao và phiên bản đang có hiệu lực.
3. **Sự thật vận hành:** Kiện đang do ai giữ, đã quét ở đâu, đã giao hay chưa, đã thu bao nhiêu tiền.

Thay đổi lớp thứ nhất không được tự viết lại lớp thứ ba. Chẳng hạn, đổi lịch sang ngày mai không xóa nhật ký người giao đã đến hôm nay; sửa địa chỉ không sửa tọa độ trong bằng chứng giao đã được lập.

## 2. Đặc tả yêu cầu thay đổi trước khi tính lại tuyến

### 2.1. Phân biệt lịch hẹn, cửa sổ phục vụ và ETA

- **Lịch hẹn được chấp thuận:** Mốc hoặc khoảng thời gian mà quy trình đã cam kết với người nhận.
- **Cửa sổ phục vụ:** Khoảng được phép phục vụ theo điều kiện vận hành, chẳng hạn giờ tiếp nhận của tòa nhà hoặc của kho nhận hàng.
- **ETA:** Thời gian đến dự kiến theo kế hoạch và tình hình hiện tại, có thể thay đổi khi tuyến thay đổi.

Không được coi ETA trên bản đồ là một lịch hẹn đã được chấp thuận. Nếu người nhận yêu cầu 16:00–17:00 nhưng hệ thống mới tính được ETA 16:20, yêu cầu vẫn cần qua bước kiểm tra điều kiện và xác nhận theo chính sách.

Phải nêu rõ giới hạn của cửa sổ: người giao chỉ cần đến trước giờ kết thúc, bắt đầu phục vụ trước giờ đó, hay hoàn tất giao trước giờ đó. Cùng một ETA có thể đạt điều kiện thứ nhất nhưng không đạt điều kiện cuối cùng.

### 2.2. Thông tin tối thiểu của một yêu cầu

| Nhóm | Dữ liệu cần có | Lý do vận hành |
|---|---|---|
| Nhận diện | Mã yêu cầu, vận đơn, danh sách kiện áp dụng, mã lần giao hoặc điểm dừng liên quan nếu đã có | Tránh sửa nhầm toàn bộ đơn hoặc nhầm kiện đã giao |
| Nguồn yêu cầu | Kênh tiếp nhận, thời điểm tiếp nhận, vai trò người yêu cầu, kết quả xác minh theo chính sách | Không coi mọi tin nhắn thay địa chỉ là hợp lệ |
| Nội dung cũ và mới | Ngày giao, cửa sổ giờ, địa chỉ, tọa độ nếu có, hướng dẫn tiếp cận | Cho phép đánh giá chênh lệch và truy vết quyết định |
| Ràng buộc | Phạm vi phục vụ, thời hạn lưu hàng, số lần hẹn lại, điều kiện dịch vụ, yêu cầu người nhận thay thế nếu có | Xác định thay đổi nào được xử lý ngay, thay đổi nào cần phê duyệt |
| Ảnh hưởng tài chính | COD còn phải thu, phí phát sinh nếu có, bên chịu phí, trạng thái chấp thuận phí | Tránh dùng thay đổi tuyến để tự sửa nghĩa vụ thu tiền |
| Trạng thái hiện tại | Vị trí và bên giữ từng kiện, phiên bản tuyến, trạng thái kết nối của người giao | Không tạo phương án chỉ đúng trên màn hình điều phối |
| Kết quả | Chấp thuận hoặc từ chối, lý do, phương án được chọn, thời điểm có hiệu lực | Phân biệt “đã nhận yêu cầu” với “đã đổi thành công” |

Địa chỉ mới cần đủ để giao thực tế: số nhà hoặc cổng nhận, đường, khu vực hành chính phù hợp với hệ thống địa chỉ đang dùng, điểm tiếp cận và hạn chế ra vào nếu có. Tọa độ chỉ hỗ trợ định vị, không thay thế việc làm rõ địa chỉ thiếu hoặc mâu thuẫn. Nếu địa chỉ văn bản và ghim bản đồ khác nhau, yêu cầu ở trạng thái chờ làm rõ, không tự chọn một bên rồi xác nhận thành công.

### 2.3. Chính sách cần được chốt thành quy tắc

Không có một ngưỡng đổi lịch hoặc đổi địa điểm phù hợp cho mọi mạng lưới. Đặc tả phải xác định ít nhất:

- Ai được quyền yêu cầu và ai được quyền phê duyệt theo mức thay đổi.
- Mốc khóa sửa theo ngày khai thác, theo thời gian còn lại trước điểm giao hoặc theo giai đoạn thực hiện.
- Địa bàn nào được đổi trong cùng tuyến, địa bàn nào phải chuyển trạm hoặc tạo kế hoạch ngày khác.
- Điều kiện đổi người nhận, đổi số liên hệ và đổi nơi giao; không gộp ba việc này thành một quyền duy nhất.
- Giới hạn hẹn lại, thời hạn lưu, cách xử lý hàng không còn đủ điều kiện tiếp tục giữ.
- Cách thông báo phí, thay đổi cam kết dịch vụ và trường hợp cần bên gửi chấp thuận.
- Quy tắc giao một phần, phân bổ COD và xử lý kiện còn lại.

Các ngưỡng và khoảng giờ trong ví dụ của bài là giả định học tập, không phải quy định bắt buộc của ngành logistics.

## 3. Chọn cách xử lý theo thời điểm yêu cầu

| Tình huống tại thời điểm xử lý | Hướng xử lý cần phân tích | Không được suy diễn |
|---|---|---|
| Kiện còn tại trạm, chưa phân tuyến | Kiểm tra lịch và địa bàn mới; cập nhật kế hoạch phân tuyến hoặc ngày khai thác | Đổi địa chỉ không có nghĩa là kiện đã được xuất kho |
| Đã gán tuyến nhưng chưa rời trạm | Tính lại tải, thứ tự điểm và bảng kê xuất tuyến; yêu cầu xác nhận phiên bản mới | Không để hai bảng kê có hiệu lực mâu thuẫn cho cùng kiện |
| Người giao đang trên đường, chưa bắt đầu phục vụ điểm này | Tính lại phần tuyến còn lại, đánh giá ảnh hưởng các cam kết khác; xác nhận tại thời điểm thao tác an toàn | Không thay lịch rồi mặc định người giao đã biết |
| Người giao đã đến hoặc đang thực hiện giao | Xác định phần việc đã xảy ra, dừng hoặc kết thúc lần giao theo kết quả thực tế; chỉ lập kế hoạch tiếp theo cho phần còn lại | Không ghi “không liên lạc được” nếu thực tế người nhận đã liên lạc để đổi lịch |
| Một phần kiện đã giao | Khóa kiện đã giao, kiểm tra chính sách và COD của kiện còn lại; tách phạm vi điều chỉnh rõ ràng | Không đưa kiện đã giao trở lại trạng thái đang giao |
| Kiện đã hoàn tất giao hoặc hoàn tất hoàn trả | Không dùng chức năng đổi lịch để viết lại lịch sử; đi theo quy trình xử lý sai sót hoặc yêu cầu mới phù hợp | Không sửa trực tiếp bằng chứng giao, tiền đã thu hoặc bàn giao đã hoàn tất |
| Người giao mất kết nối | Lưu yêu cầu chờ xử lý, giữ một kế hoạch thực thi rõ ràng; chỉ kích hoạt phương án mới khi đủ điều kiện xác nhận và chống giao trùng | Không xem “đã gửi xuống thiết bị” là “thiết bị đã nhận” |

### Đổi lịch không đồng nghĩa với giao thất bại

Một yêu cầu hẹn lại được chấp thuận trước khi lần giao bắt đầu có thể làm điểm dừng được dời khỏi tuyến mà không tăng bộ đếm lần giao thất bại. Ngược lại, nếu người giao đã thực hiện một lần giao nhưng không bàn giao được hàng, phải lưu kết quả theo sự kiện thực tế và lý do đúng.

Doanh nghiệp cần định nghĩa “bắt đầu lần giao” bằng sự kiện nào: bắt đầu phục vụ điểm, xác nhận đến nơi hay một mốc khác. Không dùng việc tạo điểm trên tuyến, tự động cấp mã lần giao hoặc quét xuất trạm làm bằng chứng duy nhất rằng người nhận đã được phục vụ một lần.

Nếu hẹn lại sang ngày khác, cần xác định hàng sẽ ở đâu sau khi kết thúc ca: tiếp tục do người giao giữ theo quyền hạn đã quy định hay nhập lại trạm. Trường hợp nhập trạm phải có nhận lại từng kiện và đối chiếu bảng kê, không chỉ đổi ngày trên vận đơn.

## 4. Kiểm tra tính khả thi của tuyến mới

### 4.1. Chỉ tối ưu phần còn được phép thay đổi

Chụp trạng thái làm cơ sở tính toán gồm thời điểm hiện tại, vị trí xuất phát khả dụng, kiện trên phương tiện, các điểm đã hoàn tất, điểm đang phục vụ và những điểm còn lại. Điểm đã hoàn tất không được đưa lại vào bài toán như chưa giao. Phần tuyến đang thực hiện có thể cần khóa ngắn để tránh cập nhật xung đột.

Với mỗi phương án, kiểm tra theo thứ tự:

1. **Được phép thay đổi:** Yêu cầu hợp lệ, kiện chưa ở trạng thái kết thúc, chính sách cho phép đổi.
2. **Đến được và phục vụ được:** Trong vùng phục vụ, đúng giờ tiếp nhận, đáp ứng điều kiện phương tiện, tải và đường tiếp cận áp dụng cho hàng thông thường.
3. **Giữ được cam kết liên quan:** Không đẩy các điểm khác vượt cửa sổ phục vụ, thời gian kết ca hoặc mốc bàn giao bắt buộc.
4. **Bàn giao khả thi:** Nếu đổi người giao hoặc trạm, có nơi và thời gian bàn giao, xác nhận bên nhận và phương án xử lý khi thiếu kiện.
5. **Ảnh hưởng chấp nhận được:** Quãng đường, thời gian chờ, chi phí, phí người nhận cần chấp thuận và độ tin cậy của ETA.

Không lấy phương án “gần địa chỉ mới nhất” làm phương án mặc định. Điểm gần có thể đóng cửa sớm hơn, phương tiện có thể không còn đủ thời gian quay lại trạm hoặc người được gán mới chưa nhận được kiện.

### 4.2. Cách tính thời gian phục vụ

Với điểm tiếp theo `i`, một cách biểu diễn đơn giản là:

```text
đến_i = rời_điểm_trước + thời_gian_di_chuyển
bắt_đầu_i = max(đến_i, giờ_mở_cửa_sổ_i)
kết_thúc_i = bắt_đầu_i + thời_gian_phục_vụ_i
```

Nếu yêu cầu phải hoàn tất trong cửa sổ thì `kết_thúc_i` không được lớn hơn giờ đóng cửa sổ. Thời gian chờ là phần chênh giữa lúc đến và lúc bắt đầu phục vụ. Thời gian phục vụ phải tính cả các thao tác cần thiết như kiểm đếm kiện, thu COD và xác nhận nhận hàng theo quy trình.

Thời gian di chuyển chỉ là dự báo. Khi biên thời gian quá nhỏ, cần áp dụng mức dự phòng hoặc ngưỡng rủi ro đã được doanh nghiệp chấp thuận, thay vì hứa chắc với người nhận bằng một phép tính vừa đủ phút.

### 4.3. Ví dụ tính lại thứ tự điểm

Giả định tại 13:00, người giao đang ở vị trí H và có thể khởi hành ngay. Các kiện của ba điểm B, C, D đều còn trên xe. Mỗi điểm cần 10 phút phục vụ; tất cả cửa sổ trong ví dụ yêu cầu **hoàn tất phục vụ trước hoặc đúng giờ kết thúc**. Không có ràng buộc tải hoặc tiếp cận bổ sung.

Tuyến cũ là H → B → C → D:

| Điểm | Cửa sổ cũ | Thời gian đi từ điểm trước | Bắt đầu – kết thúc dự kiến |
|---|---|---:|---|
| B | 13:15–13:45 | H → B: 20 phút | 13:20–13:30 |
| C | 13:40–14:10 | B → C: 20 phút | 13:50–14:00 |
| D | 14:10–14:50 | C → D: 15 phút | 14:15–14:25 |

Người nhận B muốn đổi sang địa điểm E và nhận trong khoảng 14:00–14:20. Yêu cầu áp dụng cho cả hai kiện chưa giao của B. Các thời gian di chuyển liên quan:

| Chặng | Phút |
|---|---:|
| H → E | 40 |
| E → C | 25 |
| H → C | 25 |
| C → E | 15 |
| E → D | 20 |
| C → D | 15 |

**Phương án 1: H → E → C → D.** Đến E lúc 13:40, chờ đến 14:00, phục vụ xong 14:10. Đến C lúc 14:35 và xong 14:45, vượt giờ đóng cửa sổ C là 14:10. Phương án này không khả thi dù E vẫn được phục vụ đúng hẹn.

**Phương án 2: H → C → E → D.**

| Điểm | Đến | Chờ | Bắt đầu – kết thúc | Kết quả |
|---|---|---:|---|---|
| C | 13:25 | 15 phút | 13:40–13:50 | Đạt |
| E, thay cho B | 14:05 | 0 phút | 14:05–14:15 | Đạt |
| D | 14:35 | 0 phút | 14:35–14:45 | Đạt |

Tổng di chuyển tăng từ 55 lên 60 phút; có thêm 15 phút chờ. Thời điểm hoàn tất cuối tuyến dịch từ 14:25 sang 14:45, tức muộn 20 phút. Đây là tác động cần nhìn thấy, không chỉ là “thêm 5 phút đi đường”.

Phương án 2 có thể được chọn nếu còn đáp ứng các ràng buộc chưa biểu diễn trong bảng, như thời gian kết ca và mức dự phòng. Kết quả tính dựa trên mốc 13:00; nếu đến lúc kích hoạt kế hoạch, người giao đã đi xa H hoặc thời gian đã trôi qua đáng kể, phải kiểm tra lại. Không dùng kết quả cũ để tự động xác nhận một lời hẹn mới.

## 5. Kích hoạt thay đổi mà không tạo hai kế hoạch thực thi

### 5.1. Vòng đời yêu cầu độc lập với vòng đời kiện

Một mô hình tham khảo cho yêu cầu thay đổi:

```mermaid
flowchart TD
    A["Đã tiếp nhận yêu cầu"] --> B["Xác minh người yêu cầu và phạm vi kiện"]
    B --> C["Đánh giá chính sách và tính khả thi"]
    C --> D["Từ chối và lưu lý do"]
    C --> E["Chờ bổ sung hoặc phê duyệt"]
    E --> C
    C --> F["Chờ xác nhận thực thi"]
    F --> G{"Phiên bản cơ sở và trạng thái kiện còn phù hợp?"}
    G -->|Không| C
    G -->|Có và đủ xác nhận| H["Kế hoạch mới có hiệu lực"]
    H --> I["Bàn giao từng kiện nếu đổi bên giữ"]
    I --> J["Thực hiện giao và đối soát"]
    H --> K["Hết hiệu lực hoặc bị thay thế có kiểm soát"]
```

Sơ đồ thể hiện vòng đời yêu cầu và các điểm kiểm soát liên quan, không phải chuỗi trạng thái vật lý của kiện. Nhánh bàn giao chỉ cho phép người mới xuất phát khi đã nhận trách nhiệm; nếu giữ nguyên người giao thì kiểm tra này không tạo bàn giao giả. Các nhánh ra từ bước đánh giá là những kết quả lựa chọn khác nhau, không phải các thao tác cùng được thực hiện.

Tên trạng thái có thể khác giữa các hệ thống. Điều quan trọng là định nghĩa điều kiện vào, điều kiện ra và quyền thao tác. “Có hiệu lực” phải có nghĩa rõ: phiên bản tuyến nào đang được dùng, từ thời điểm nào, với những kiện nào.

Trạng thái “chờ xác nhận thực thi” không được hiển thị với người nhận như “đã đổi thành công”. Nếu chưa thể cam kết, chỉ xác nhận đã nhận yêu cầu và nêu tình trạng chờ bằng nội dung phù hợp với quy trình thông báo.

### 5.2. Chuỗi xử lý có kiểm soát

1. **Nhận diện và xác minh yêu cầu.** Kiểm tra người yêu cầu theo chính sách, danh sách kiện và thay đổi cụ thể. Lưu yêu cầu gốc, không ghi đè dữ liệu cũ ngay.
2. **Đọc trạng thái mới nhất.** Đối chiếu nhật ký quét, bên đang giữ kiện, kết quả lần giao, COD và phiên bản tuyến. Nếu dữ liệu mâu thuẫn thì đưa vào xử lý ngoại lệ trước khi cam kết.
3. **Tính phương án.** Đánh giá cùng tuyến, sang tuyến khác, hẹn lại ngày khác hoặc từ chối có lý do. Khi cần phê duyệt phí hay thay đổi dịch vụ, chờ phê duyệt đúng phạm vi.
4. **Chuẩn bị kế hoạch mới.** Xác định thay đổi thứ tự điểm, thời gian, người thực hiện và danh sách kiện. Không sửa địa chỉ của một điểm gộp nếu điểm đó còn chứa vận đơn của người nhận khác.
5. **Xác nhận thực thi.** Bên đang thực hiện nhận đúng phiên bản; nếu chuyển người giao, xác nhận việc dừng phân công cũ và điều kiện nhận phân công mới. Không yêu cầu thao tác trên thiết bị khi đang điều khiển phương tiện.
6. **Kích hoạt có kiểm tra xung đột.** Chỉ áp dụng nếu kiện chưa phát sinh sự kiện không tương thích và phiên bản cơ sở vẫn đúng. Phiên bản cũ hết quyền thực thi đối với phạm vi đã chuyển.
7. **Hoàn tất bàn giao vật lý nếu có.** Quét từng kiện, ghi bên giao, bên nhận và chênh lệch. Người mới chỉ đi giao sau khi đã nhận đủ trách nhiệm với kiện được phép mang đi.
8. **Thông báo kết quả và giám sát.** Cập nhật lịch hoặc địa điểm đã được chấp thuận, ETA tương ứng và hướng xử lý nếu người giao không thể thực hiện. Lưu lịch sử trước và sau thay đổi.

Về nghiệp vụ, việc kích hoạt phải bảo đảm không có trạng thái trung gian khiến hai người cùng được quyền giao một kiện. Cách triển khai kỹ thuật có thể là kiểm tra phiên bản hoặc cơ chế điều phối khác, nhưng tiêu chí nghiệm thu phải quan sát được cả khi cập nhật chỉ thành công một phần.

Nếu hệ thống đã sửa bảng điều phối nhưng chưa gửi được cho người giao, không được coi quy trình hoàn tất. Cần giữ yêu cầu chờ, khôi phục kế hoạch khả dụng hoặc chuyển sang xử lý có kiểm soát theo chính sách; không để các bên tự đoán phiên bản nào đúng.

### 5.3. Đổi người giao khác với đổi thứ tự điểm

Khi địa điểm mới nằm trên địa bàn của tuyến khác, việc gán tuyến mới chỉ là thay đổi kế hoạch. Kiện vẫn thuộc trách nhiệm của bên giữ hiện tại cho đến khi có bàn giao hợp lệ.

Bảng kê bàn giao cần chỉ rõ từng kiện, tình trạng, người giao nhận, thời gian và nơi bàn giao. Nếu dự kiến chuyển hai kiện nhưng bên nhận chỉ xác nhận một, không đánh dấu cả hai đã chuyển. Kiện còn thiếu phải giữ trạng thái trách nhiệm đúng thực tế và mở xử lý chênh lệch.

## 6. Dữ liệu sự kiện, quét mã và hoạt động mất kết nối

### 6.1. Dữ liệu giúp phân biệt yêu cầu, kế hoạch và sự kiện

| Nhóm sự kiện | Dữ liệu cần giữ | Câu hỏi có thể trả lời |
|---|---|---|
| Yêu cầu đổi lịch/địa điểm | Mã yêu cầu, thời điểm, kênh, kết quả xác minh, trước/sau, phạm vi kiện | Ai yêu cầu đổi gì và đã được phép hay chưa? |
| Quyết định điều phối | Mã yêu cầu, quyết định, lý do, phương án, người có thẩm quyền, phiên bản cơ sở và phiên bản mới | Vì sao đổi tuyến và phương án có phù hợp trạng thái lúc quyết định không? |
| Xác nhận thiết bị/người thực hiện | Phiên bản đã nhận, thời điểm nhận, phạm vi công việc, kết quả xác nhận | Người giao có đang dùng cùng một kế hoạch với điều phối không? |
| Quét và bàn giao | Mã sự kiện, mã kiện, loại quét, thời điểm phát sinh, thời điểm nhận hệ thống, địa điểm, người/thiết bị và bên giữ | Kiện thật sự đi qua đâu, trách nhiệm chuyển lúc nào? |
| Giao hàng và COD | Mã lần giao, kiện đã giao/chưa giao, bằng chứng, số tiền phải thu và đã thu, chứng từ đối soát | Đã giao phần nào, có đủ điều kiện đóng giao và đóng tiền không? |

Không chỉ lưu một trường “cập nhật lúc” dùng chung cho mọi việc. Trong tình huống mất kết nối, thời điểm sự kiện xảy ra khác với thời điểm máy chủ nhận sự kiện. Giữ cả hai giúp hiểu đúng thứ tự, nhưng thời gian thiết bị không phải căn cứ duy nhất nếu có sai lệch đồng hồ; cần đối chiếu phiên bản, chuỗi sự kiện và bằng chứng liên quan.

### 6.2. Quét trùng và gửi lặp yêu cầu

- Cùng một yêu cầu được gửi lại do hết thời gian chờ phải trả về kết quả của yêu cầu đã nhận, không tạo nhiều thay đổi độc lập nếu khóa nhận diện cho thấy đó là cùng thao tác.
- Cùng một sự kiện quét được đồng bộ nhiều lần chỉ tác động một lần đến tồn kiện và số lượng bàn giao.
- Hai lần quét có mã sự kiện khác nhau nhưng cùng kiện và cùng loại không thể bị bỏ qua máy móc. Có thể là thao tác lặp, nhưng cũng có thể là sự kiện thực tế khác. Cần đối chiếu lần giao, điểm, thời gian và chuỗi trách nhiệm.
- Không dùng quy tắc “mã kiện đã từng quét rồi thì bỏ” vì một kiện có thể hợp lệ đi qua nhiều lần xử lý.

### 6.3. Sự kiện đến sai thứ tự

Ví dụ, yêu cầu đổi địa chỉ được ghi nhận lúc 15:04. Đến 15:08, thiết bị mới đồng bộ bằng chứng cho biết một kiện đã được giao thực tế lúc 15:02, trước khi tiếp nhận yêu cầu. Hệ thống không được đưa kiện đó quay lại “đang giao” để khớp kế hoạch mới.

Cần xác minh bằng chứng và trạng thái trách nhiệm, loại kiện đã giao ra khỏi phạm vi có thể thay đổi và xử lý lại quyết định cho các kiện còn lại. Nếu tuyến mới đã được kích hoạt, tạo sự kiện điều chỉnh hoặc xử lý ngoại lệ có lý do, không xóa lịch sử yêu cầu lúc 15:04 hoặc sửa thời gian giao cho thuận tiện.

Tương tự, một quét “rời trạm” đến muộn không được tự động kéo kiện từ “đã giao” về “đang vận chuyển”. Quy tắc chuyển trạng thái phải xét ý nghĩa và quan hệ sự kiện, không áp dụng đơn giản bản tin đến sau cùng thắng.

### 6.4. Khi người giao mất kết nối

Đặc tả phải trả lời rõ bốn vấn đề:

1. Phiên bản đã xác nhận gần nhất còn được quyền thực thi đến đâu?
2. Trong thời gian yêu cầu thay đổi đang chờ, người giao có được tiếp tục đến điểm cũ không?
3. Có kênh điều phối thay thế đã được cho phép không, và bằng chứng xác nhận trên kênh đó được ghi nhận thế nào?
4. Khi kết nối lại, xử lý xung đột giữa việc đã xảy ra và kế hoạch đang chờ ra sao?

Nếu chưa có cơ chế xác nhận dừng công việc cũ, không giao quyền thực thi đồng thời cho một người khác. Nếu chính sách không thể bảo đảm việc đổi kịp thời, cần trả kết quả chưa thể xác nhận hoặc đề xuất phương án khác, thay vì hứa đã đổi.

Khi kết nối lại, đồng bộ sự kiện đang chờ trước hoặc phối hợp đối chiếu trước khi chấp nhận các lệnh thay đổi không còn phù hợp. Thiết bị không được đơn thuần tải phiên bản mới rồi làm mất bằng chứng đã thu thập khi ngoại tuyến.

## 7. Giao một phần và COD khi đổi kế hoạch

### 7.1. Xác định phạm vi còn được phép đổi

Giả sử vận đơn VX có hai kiện X1 và X2. X1 đã giao, X2 chưa giao. Yêu cầu đổi nơi giao X2 chỉ được thực hiện khi dịch vụ và bên có thẩm quyền cho phép tách phần giao còn lại. Nếu không cho phép giao một phần thì cần đưa vào quy trình xử lý phù hợp, không tự tách trên giao diện để vượt qua ràng buộc.

Nếu được phép tách, cần giữ:

- Bằng chứng và kết quả lần giao chứa X1.
- Danh sách X2 còn lại cùng bên đang chịu trách nhiệm.
- Điểm dừng hoặc lần giao tiếp theo dành riêng cho X2.
- Quy tắc hoàn tất vận đơn và đơn hàng khi các kiện có kết quả khác nhau.
- Số tiền còn phải thu, nếu việc phân bổ đã được cho phép và xác định rõ.

Không đánh dấu hoàn tất cả vận đơn chỉ vì một điểm dừng đã kết thúc; điểm dừng có thể kết thúc với kết quả giao một phần.

### 7.2. Đổi địa chỉ không tự đổi COD

COD là nghĩa vụ thu hộ theo hồ sơ được phép áp dụng, không phải số tiền tùy chỉnh để tuyến mới dễ thực hiện. Nếu thay đổi địa điểm làm phát sinh phí, phải phân biệt phí đó với COD của hàng, xác định bên trả và chấp thuận cần thiết. Không cộng hoặc trừ âm thầm vào số tiền đang hiển thị cho người giao.

Ví dụ minh họa: VX có COD 900.000 đồng, trong đó việc giao một phần đã được phê duyệt với phân bổ X1 là 400.000 đồng và X2 là 500.000 đồng. X1 đã giao, có chứng từ thu 400.000 đồng. Sau khi đổi địa điểm X2, số COD còn phải thu vẫn là 500.000 đồng, nếu không có điều chỉnh tài chính hợp lệ nào khác.

Không suy ra phân bổ này bằng cách chia đều theo số kiện hoặc khối lượng. Nếu thiếu quy tắc phân bổ được chấp thuận, đó là điểm chặn đối với phương án giao một phần có thu tiền, không phải chỗ để hệ thống tự đoán.

### 7.3. Tách kết quả giao hàng khỏi kết quả đối soát tiền

Nếu X2 được giao có bằng chứng nhưng người giao báo thu 450.000 đồng thay vì 500.000 đồng, cần lưu đúng bằng chứng, số tiền báo thu và khoản lệch 50.000 đồng. Không sửa COD gốc thành 450.000 đồng, không thu lại 900.000 đồng và không dùng việc đổi tuyến để làm sạch chênh lệch.

Quy trình có thể chưa cho đóng lần giao hoặc chưa cho đóng tiền tùy chính sách, nhưng phải giữ riêng sự thật bàn giao hàng và ngoại lệ thu tiền. Bảng kê COD phải truy được về người thu, lần giao và các khoản thực thu; việc chuyển tuyến không xóa trách nhiệm đối với tiền đã thu trước đó.

## 8. Tiêu chí nghiệm thu

### 8.1. Các tiêu chí cần quan sát được

| Ca kiểm thử nghiệp vụ | Kết quả cần nghiệm thu |
|---|---|
| Đổi lịch hợp lệ khi kiện chưa xuất trạm | Lịch mới áp dụng đúng kiện; kế hoạch xuất tuyến cập nhật; không phát sinh quét xuất giả hoặc lần giao thất bại giả |
| Đổi địa điểm cùng tuyến khi đang giao | Tính lại phần tuyến còn lại, kiểm tra cửa sổ của các điểm bị ảnh hưởng; chỉ xác nhận thành công sau khi kế hoạch đủ điều kiện có hiệu lực |
| Địa điểm mới chưa đủ rõ hoặc ngoài vùng cho phép | Không kích hoạt tuyến mới; lưu lý do chờ làm rõ, từ chối hoặc đề xuất phương án đúng chính sách |
| Hai yêu cầu liên tiếp cho cùng kiện | Quyết định sau kiểm tra trạng thái và phiên bản mới nhất; yêu cầu trước không được đến muộn rồi ghi đè yêu cầu sau đã có hiệu lực |
| Tuyến đã đổi sau khi phương án được tính | Phương án dựa trên phiên bản cũ bị kiểm tra lại; không áp dụng mù theo kết quả tính trước đó |
| Thay địa điểm một vận đơn trong điểm gộp | Chỉ vận đơn và kiện thuộc yêu cầu chuyển sang điểm mới; các vận đơn còn lại giữ địa điểm đúng |
| Gửi lặp cùng yêu cầu hoặc cùng quét bàn giao | Không tăng số lần đổi, số kiện bàn giao hay số lần giao; trả kết quả nhất quán cho cùng sự kiện |
| Người giao ngoại tuyến | Người nhận thấy đúng trạng thái chờ; không phát sinh hai người cùng có quyền giao kiện; sự kiện ngoại tuyến không bị mất khi kết nối lại |
| Bằng chứng giao đến muộn nhưng giao đã xảy ra trước yêu cầu đổi | Không hạ trạng thái kiện đã giao; kiểm tra lại phạm vi yêu cầu và lưu lịch sử xử lý xung đột |
| Chuyển tuyến dự kiến hai kiện, bàn giao thực nhận một kiện | Chỉ kiện đã xác nhận nhận mới chuyển trách nhiệm; kiện thiếu được ghi nhận chênh lệch, không tự coi đã giao đủ |
| Đổi lịch sau khi giao một phần | Kiện đã giao và bằng chứng cũ không thay đổi; kiện còn lại có kế hoạch riêng nếu chính sách cho phép |
| Giao phần còn lại có COD lệch | Ghi đúng tiền thực thu và khoản lệch, liên kết bảng kê; không tự sửa nghĩa vụ COD và không đánh dấu đối soát khớp |

Các ca trên nên được đối chiếu đồng thời ở màn hình điều phối, kế hoạch người giao, nhật ký kiện, bằng chứng giao và bảng kê tiền. Kiểm tra chỉ một màn hình có thể bỏ sót việc kế hoạch đã đổi nhưng trách nhiệm giữ hàng hoặc số tiền vẫn sai.

## 9. Sản phẩm mẫu: Hồ sơ đổi địa điểm có hiệu lực đến đối soát

### 9.1. Bối cảnh và đầu vào

Dùng phương án tính tại mục 4.3 cho hàng thông thường. Trong ca minh họa này, vận đơn VB có hai kiện B1, B2 trên xe người giao A, chưa bắt đầu lần giao; COD của VB là 700.000 đồng và không cho giao một phần. Tuyến R phiên bản 12 đang có hiệu lực, thứ tự H → B → C → D. Người nhận đã được xác minh, yêu cầu CR-B-01 đổi cả B1 và B2 từ điểm B sang điểm E minh họa, cửa sổ mới 14:00–14:20. Địa chỉ văn bản và điểm tiếp cận E đã được làm rõ, trong vùng phục vụ; không đổi người nhận, COD hay phí. Không có dữ liệu địa chỉ cá nhân thật trong ví dụ.

Tại mốc 13:00, A đang dừng an toàn ở H và xác nhận có thể tiếp tục từ H; mọi thời gian di chuyển, phục vụ giữ nguyên mục 4.3. Giả định bài tập bỏ qua thời gian trao đổi tại mốc này; trong vận hành phải tính lại nếu xác nhận làm dịch mốc xuất phát. Ca kết thúc lúc 15:00; mức dự phòng được ca minh họa chấp thuận là 5 phút trước giờ đóng từng cửa sổ. Không có điểm hay ràng buộc ẩn khác.

### 9.2. Hồ sơ quyết định và quy tắc thực thi hoàn chỉnh

| Thành phần hồ sơ CR-B-01 | Giá trị/điều kiện được chấp thuận |
|---|---|
| Phạm vi | VB, B1 và B2; các vận đơn ở C, D không đổi địa điểm hoặc nghĩa vụ thu tiền |
| Kế hoạch cơ sở | R/v12, B1 và B2 do A giữ; chưa có bằng chứng giao, không có bàn giao chờ xử lý |
| Phương án bị loại | H → E → C → D vì C kết thúc 14:45, trễ cửa sổ 14:10 |
| Kế hoạch đề xuất | R/v13: H → C → E → D; kết thúc C 13:50, E 14:15, D 14:45 |
| Kiểm tra dự phòng | C còn 20 phút, E còn 5 phút, D còn 5 phút so với giờ đóng; đạt ngưỡng giả định 5 phút, kết ca vẫn đạt |
| Điều kiện kích hoạt | A xác nhận nhận v13 tại vị trí dừng an toàn; kiểm tra v12 vẫn là cơ sở hiện tại, B1/B2 chưa có sự kiện xung đột; chỉ sau đó thay quyền thực thi bằng v13 |
| Trách nhiệm kiện | Giữ nguyên ở A; không sinh quét chuyển người chỉ vì đổi thứ tự và địa điểm |
| Thu hộ | B1/B2 giao cùng nhau, thu tổng 700.000 đồng một lần cho VB; không nhân số tiền theo hai kiện |
| Nội dung kết quả | Yêu cầu có hiệu lực với E và cửa sổ đã chấp thuận; ETA 14:05 là dự kiến riêng, không phải lời bảo đảm chính xác phút |
| Lưu vết | Yêu cầu gốc, xác minh, dữ liệu cũ/mới, kết quả tính, người quyết định, xác nhận v13, sự kiện kích hoạt và liên kết các bằng chứng sau giao |

Nhật ký minh họa đầu-cuối:

| Mốc/sự kiện | Ghi nhận và trạng thái sau sự kiện |
|---|---|
| Tiếp nhận tại 13:00 | Tạo CR-B-01 và xác minh đúng phạm vi; chưa ghi “đổi thành công” chỉ vì đã nhận yêu cầu |
| Kiểm tra và xác nhận tại mốc xuất phát | Lưu kết quả phương án, A xác nhận v13, kiểm tra không xung đột rồi kích hoạt; v12 không còn quyền điều hướng B1/B2 |
| Phục vụ C | Đến 13:25, chờ đến 13:40, hoàn tất 13:50; lưu kết quả riêng của điểm C |
| Phục vụ E | Đến 14:05, hoàn tất 14:15; lần giao LG-VB-01 liên kết B1/B2, vị trí giao thực tế và bằng chứng nhận hàng hợp lệ |
| Thu hộ tại E | Sự kiện tiền PAY-VB-01 ghi nghĩa vụ 700.000, thực thu 700.000 đồng, người thu A, liên kết LG-VB-01; hai quét kiện không tạo hai khoản thu |
| Hoàn tất tuyến | D kết thúc 14:45; không thay bằng chứng ở C hoặc D do VB đổi địa điểm |
| Cuối ca | Bảng kê COD COD-A-01 ghi dòng VB/LG-VB-01/PAY-VB-01 phải thu 700.000, thực thu 700.000, đã nộp 700.000, lệch 0 đồng; người nhận tiền xác nhận theo quy trình rồi mới đóng đối soát |

Những tiêu chí Given–When–Then dưới đây là một phần của sản phẩm bàn giao cho đội vận hành và kiểm thử:

1. **Given** CR-B-01 đã xác minh nhưng A chưa xác nhận v13, **When** điều phối xem kết quả, **Then** yêu cầu vẫn chờ xác nhận, không hiển thị đã đổi thành công và không tạo người giao thứ hai.
2. **Given** A xác nhận v13, cơ sở vẫn là v12 và B1/B2 còn hợp lệ, **When** kích hoạt, **Then** v13 là phiên bản thực thi duy nhất cho B1/B2; điểm B cũ không còn việc giao VB và C/D giữ đúng nghĩa vụ.
3. **Given** có bằng chứng giao đủ B1/B2 ở E, **When** đồng bộ lại cùng mã PAY-VB-01 hoặc cùng mã sự kiện quét, **Then** chỉ có một khoản thu 700.000 và mỗi sự kiện chỉ tác động một lần.
4. **Given** hàng đã giao hợp lệ nhưng thực thu chỉ 650.000 đồng, **When** đối chiếu, **Then** lưu thực thu 650.000, mở lệch 50.000 và không đóng tiền khớp; không sửa COD gốc hoặc sửa bằng chứng hàng để che lệch.
5. **Given** sau lúc tính, A báo đã rời H hoặc có phiên bản R/v13 khác được kích hoạt trước, **When** chuẩn bị áp dụng CR-B-01, **Then** không dùng phương án cũ; đọc trạng thái mới và tính lại trước khi xác nhận.

### 9.3. Ba quyết định thiết kế và nhánh ngoại lệ

- **Tách yêu cầu khỏi kế hoạch:** CR-B-01 có thể được tiếp nhận trước khi v13 có hiệu lực, vì quyền yêu cầu không chứng minh người giao đã biết. Cách này tránh lời hứa đổi thành công khi thiết bị chưa nhận thay đổi.
- **Khóa theo phiên bản và phạm vi kiện:** Kiểm tra v12 cùng trạng thái B1/B2 ngay trước kích hoạt ngăn kết quả tính cũ ghi đè sự kiện mới. Giữ riêng phạm vi VB còn tránh sửa nhầm vận đơn khác ở một điểm gộp.
- **Tách sự thật hàng và tiền:** LG-VB-01 chứng minh kết quả giao, PAY-VB-01 và COD-A-01 chứng minh khoản thu/nộp. Vì hai kiện cùng một nghĩa vụ COD, dùng liên kết nghĩa vụ thay vì cộng COD theo lượt quét kiện.

**Nhánh ngoại lệ mất kết nối:** Nếu A ngoại tuyến trước khi xác nhận v13 và không có kênh thay thế được cho phép, giữ CR-B-01 ở chờ xác nhận. Không trao quyền giao VB cho người khác; quy định rõ phạm vi v12 còn được thực hiện theo chính sách ngoại tuyến. Khi A trực tuyến lại, đối chiếu sự kiện phát sinh trước khi tính lại. Nếu đã giao hợp lệ ở B trước thời điểm thay đổi có hiệu lực, giữ bằng chứng thực tế và đóng/xử lý yêu cầu không còn áp dụng được, không chuyển ngược kiện sang đang giao ở E.

## Lỗi thường gặp và cách sửa

| # | Biểu hiện/cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|---|
| 1 | Sửa địa chỉ hiển thị rồi báo đã đổi thành công | Gộp yêu cầu với kế hoạch; người giao có thể tiếp tục đến địa chỉ cũ | Sai: lưu địa chỉ là hoàn tất → Đúng: xác minh, tính khả thi, xác nhận phiên bản và kiểm tra xung đột trước khi kích hoạt |
| 2 | Chọn điểm mới gần nhất mà không tính các điểm còn lại | Bỏ thời gian chờ/phục vụ nên đẩy điểm khác trễ cửa sổ | Tính đến–bắt đầu–kết thúc từng điểm; loại H → E → C → D trong mục 4.3 vì C kết thúc muộn |
| 3 | Gán tuyến B là coi B đã giữ hàng | Nhầm kế hoạch với bàn giao; mất dấu trách nhiệm khi thiếu kiện | Bảng kê ghi từng kiện dự kiến/thực nhận; chỉ chuyển bên giữ của kiện đã có xác nhận nhận hợp lệ |
| 4 | Đổi cả vận đơn về đang giao dù một kiện đã giao | Phạm vi cập nhật quá rộng; phá lịch sử và có nguy cơ giao trùng | Khóa kiện đã giao; chỉ đánh giá kiện còn lại khi chính sách tách phần và phân bổ COD đã rõ |
| 5 | Lấy bản tin đến sau cùng ghi đè trạng thái | Không xét thời điểm phát sinh, phiên bản và bằng chứng; quét rời trạm muộn hạ trạng thái đã giao | Lưu hai thời điểm, xét chuỗi sự kiện; đưa xung đột vào xác minh thay vì tự đảo trạng thái kết thúc |
| 6 | Đồng bộ quét lặp làm tăng số kiện hoặc thu hộ hai lần | Không nhận diện cùng thao tác; cộng tiền theo lượt quét kiện | Khử tác động lặp theo mã sự kiện/khóa thao tác; liên kết khoản thu với nghĩa vụ COD và lần giao, kiểm tra mã khác theo ngữ cảnh |
| 7 | Thu thiếu 50.000 đồng thì giảm COD gốc cho khớp | Nhầm số thực thu với nghĩa vụ; che chênh lệch và mất trách nhiệm người thu | Giữ COD phải thu, ghi tiền thực thu, mở khoản lệch và liên kết bảng kê; chỉ điều chỉnh nghĩa vụ qua thẩm quyền hợp lệ |
| 8 | Xóa lần giao đã xảy ra khi người nhận xin hẹn lại | Dùng thay đổi kế hoạch để làm đẹp chỉ số; mất bằng chứng phục vụ | Giữ lần giao và lý do thực tế; chỉ hẹn trước khi bắt đầu mới không tạo thất bại giả theo định nghĩa sự kiện của doanh nghiệp |

## Bài thực hành

### Bài 1. Phạm vi thay đổi sau giao một phần

Vận đơn VQ có Q1/Q2 thuộc đơn OQ. Dịch vụ cho phép giao một phần, phân bổ COD đã được phê duyệt: Q1 là 300.000, Q2 là 600.000 đồng. Q1 đã giao và thu đủ 300.000, Q2 do người giao A giữ. Người nhận đã xác minh yêu cầu đổi Q2 đến điểm N trong vùng phục vụ; chưa kiểm tra tuyến, chưa đổi người nhận hay phí.

Yêu cầu: Lập bảng giữ nguyên/thay đổi/chờ xác nhận cho đơn, từng kiện, vận đơn, lần giao cũ, kế hoạch mới và COD; nêu số còn phải thu và hai điều kiện cần trước khi báo đổi thành công.

### Bài 2. Tính phương án theo cửa sổ hoàn tất

Lúc 09:00, người giao ở H, đủ hàng trên xe, chưa bắt đầu phục vụ điểm nào. Điểm X cần 10 phút, cửa sổ hoàn tất 09:20–10:00; điểm Y cần 10 phút, cửa sổ 09:00–09:40. Người nhận X xin chuyển đến Z, cửa sổ mới 09:30–10:10 và thời gian phục vụ vẫn 10 phút. Chặng H→Z 15 phút, Z→Y 20 phút, H→Y 10 phút, Y→Z 15 phút. Bài tính yêu cầu hoàn tất trong cửa sổ, không có ràng buộc khác và chưa áp dụng dự phòng.

Yêu cầu: Tính đến, chờ, bắt đầu, kết thúc cho H→Z→Y và H→Y→Z; chọn phương án khả thi. Nêu vì sao kết quả tính chưa đủ để xác nhận thay đổi đã có hiệu lực.

### Bài 3. Mất kết nối và bằng chứng đến muộn

Một tuyến R đang ở phiên bản 7. Người giao A giữ hai kiện M1 và M2 của vận đơn M, chưa có bằng chứng giao. Lúc 10:00, người nhận được xác minh hợp lệ yêu cầu đổi địa điểm cho cả hai kiện sang địa bàn tuyến S. Chính sách cho phép đổi địa bàn sau khi kiểm tra và bàn giao thực tế. Thiết bị A mất kết nối từ 09:55; hệ thống chưa xác nhận A đã dừng đến địa chỉ cũ. Người giao B của tuyến S đang trực tuyến.

Giả định không có kênh xác nhận thay thế được phép trong tình huống này. Không có dữ kiện chứng minh kiện đã được bàn giao từ A sang B. Chưa phát sinh yêu cầu đổi COD.

Hãy xác định:

1. Yêu cầu có thể được ghi nhận và đánh giá không? Đã đủ điều kiện xác nhận đổi thành công chưa?
2. B có được giao ngay hai kiện M1, M2 trên kế hoạch thực thi không?
3. Khi A kết nối lại, cần đối chiếu những dữ liệu gì trước khi áp dụng phương án mới?
4. Nếu A đồng bộ bằng chứng M1 đã giao lúc 09:58, còn M2 chưa giao, phạm vi thay đổi phải được xử lý thế nào?

### Bài 4. Thiết kế nhận sự kiện và đối soát khi chuyển tuyến

Vận đơn VT có T1/T2, COD phân bổ hợp lệ T1 là 400.000, T2 là 500.000 đồng; dịch vụ cho giao một phần. T1 đã giao, đã thu/nộp đủ 400.000. Yêu cầu đổi địa điểm T2 đã xác minh; A xác nhận dừng công việc cũ, phương án tuyến S/v4 đã được kiểm tra và kích hoạt đúng chính sách. Bảng kê BG-01 chỉ chuyển T2 từ A sang B. Các bản tin sau gửi về hệ thống:

| Mã sự kiện | Phát sinh | Máy chủ nhận | Nội dung |
|---|---|---|---|
| HB-02 | 11:05 | 11:06 | B xác nhận nhận T2 theo BG-01, có đối chiếu bên giao |
| HB-02 | 11:05 | 11:07 | Bản gửi lặp nguyên sự kiện trên |
| POD-02 | 12:00 | 12:10 | B giao T2 có bằng chứng nhận hợp lệ tại điểm mới |
| SC-OLD | 08:00 | 12:12 | Quét T2 rời trạm lúc sáng, thuộc kế hoạch trước |
| PAY-02 | 12:00 | 12:13 | B thực thu 450.000 đồng cho T2, liên kết lần giao có POD-02 |

Cuối ca B nộp 450.000 đồng theo bảng kê COD-B-02, chưa có điều chỉnh nghĩa vụ COD. Giả định các bằng chứng nêu trên đã được xác minh đúng, không có sự kiện giao/thu khác.

Yêu cầu: (a) Lập kết quả xử lý từng bản tin về trách nhiệm, trạng thái kiện và tác động tiền; (b) Tính thiếu so với phải thu và chênh giữa tiền thu–tiền nộp của B; (c) Viết ba tiêu chí Given–When–Then bao phủ gửi lặp, sai thứ tự và lệch COD, không che mất kết quả giao hàng.

## Câu hỏi tự kiểm tra

1. Vì sao ETA 16:20 không tự trở thành lịch hẹn được chấp thuận trong khoảng 16:00–17:00?
2. Thay thứ tự điểm trên cùng xe khác gì với chuyển kiện sang người giao khác về trách nhiệm giữ hàng?
3. Một yêu cầu hẹn lại trước khi bắt đầu lần giao có luôn làm tăng số lần giao thất bại không? Cần chốt định nghĩa gì?
4. Vì sao mã kiện giống nhau chưa đủ để loại mọi quét sau là quét trùng?
5. Nếu địa chỉ văn bản và ghim bản đồ mâu thuẫn, điều phối nên kích hoạt tuyến mới hay giữ chờ? Vì sao?
6. Khi một điểm gộp có ba vận đơn nhưng chỉ một vận đơn đổi nơi giao, cần giữ nguyên điều gì và tách điều gì?

## Đáp án gợi ý

<details>
<summary>Đáp án Bài thực hành 1–4</summary>

**Bài 1.**

| Đối tượng | Kết quả đề xuất |
|---|---|
| Đơn OQ | Giữ nghĩa vụ thương mại; không sửa giá hoặc coi đã giao toàn bộ |
| Q1 | Giữ đã giao, bằng chứng và 300.000 đã thu; không đưa về đang giao |
| Q2 | Giữ A chịu trách nhiệm; địa điểm N mới là yêu cầu chờ kế hoạch đủ điều kiện |
| VQ | Giữ kết quả giao một phần, liên kết yêu cầu đổi Q2; chưa đóng hoàn tất toàn bộ |
| Lần giao cũ | Bảo toàn kết quả và bằng chứng Q1, không thay địa chỉ thực tế của bằng chứng |
| Kế hoạch mới | Chỉ lập cho Q2; kiểm tra vùng/cửa sổ/các điểm bị ảnh hưởng, nhận xác nhận phiên bản trước khi kích hoạt |
| COD | Còn 600.000 đồng cho Q2, không chia lại 900.000 hoặc thu lại phần Q1 |

Hai điều kiện tối thiểu là phương án còn khả thi trên trạng thái mới nhất và người thực hiện xác nhận đúng phiên bản trước khi kích hoạt không xung đột. Chỉ xác minh người yêu cầu là chưa đủ, vì kế hoạch và bên giữ kiện vẫn có thể chưa đổi được.

**Bài 2.**

| Phương án | Điểm | Đến | Chờ | Bắt đầu–kết thúc | Đánh giá |
|---|---|---|---|---|---|
| H→Z→Y | Z | 09:15 | 15 phút | 09:30–09:40 | Đạt Z |
| H→Z→Y | Y | 10:00 | 0 phút | 10:00–10:10 | Trễ Y 30 phút so với giờ đóng 09:40 |
| H→Y→Z | Y | 09:10 | 0 phút | 09:10–09:20 | Đạt Y |
| H→Y→Z | Z | 09:35 | 0 phút | 09:35–09:45 | Đạt Z |

Chọn H→Y→Z theo dữ kiện, vì cả hai điểm hoàn tất trong cửa sổ. Vẫn cần kiểm tra trạng thái/phiên bản hiện tại, xác nhận của người giao và kích hoạt đúng quyền; phép tính ở 09:00 không chứng minh những bước đó đã xảy ra.

**Bài 3.**

1. Có thể tiếp nhận và đánh giá yêu cầu, nhưng chưa đủ điều kiện kích hoạt thay đổi. Quyền yêu cầu đã được xác minh không thay thế xác nhận thực thi và kiểm tra trách nhiệm giữ kiện.
2. Không. B có thể được xem xét trong phương án dự kiến, nhưng chưa có hàng và chưa có điều kiện chống thực thi đồng thời. Việc xuất hiện tên B trên màn hình không chứng minh B đã nhận kiện.
3. Đối chiếu phiên bản A đang dùng, vị trí và trách nhiệm giữ từng kiện, sự kiện chưa đồng bộ, kết quả lần giao, bằng chứng và tiền nếu có; sau đó kiểm tra lại tính khả thi, xác nhận thay đổi và bàn giao theo đúng phạm vi.
4. Xác minh bằng chứng M1, giữ lịch sử giao thực tế và loại M1 khỏi phần có thể đổi. Chỉ tiếp tục đánh giá M2 nếu chính sách cho phép xử lý riêng phần còn lại; không đảo trạng thái M1 hoặc mặc định cả vận đơn vẫn chưa giao. Nếu thiếu điều kiện tách hoặc phân bổ COD cần thiết, dừng ở trạng thái chờ xử lý đúng thẩm quyền.

**Bài 4.**

| Bản tin | Cách xử lý |
|---|---|
| HB-02 lần đầu | Ghi T2 chuyển trách nhiệm A→B lúc 11:05 theo BG-01; không chuyển T1, không tạo khoản COD |
| HB-02 gửi lặp | Trả kết quả đã nhận; không tăng số kiện bàn giao hoặc chuyển trách nhiệm lần hai vì cùng mã sự kiện |
| POD-02 | Ghi giao T2 và bằng chứng tại điểm mới, giữ liên kết lần giao; trạng thái hàng đã giao không khẳng định tiền đã khớp |
| SC-OLD | Giữ làm lịch sử rời trạm, không hạ T2 từ đã giao về vận chuyển; thời điểm nhận muộn không đổi ý nghĩa sự kiện |
| PAY-02 | Ghi thực thu 450.000, nghĩa vụ 500.000, lệch thiếu 50.000; liên kết B và lần giao T2, không sửa COD gốc |

Đối với B: phải thu 500.000 − thực thu 450.000 = **thiếu 50.000 đồng**; thực thu 450.000 − nộp 450.000 = **lệch thu–nộp 0 đồng**. Hai phép đối chiếu khác nhau, nên nộp đủ số đã thu không có nghĩa đã thu đủ nghĩa vụ. Toàn VT thực thu/nộp 850.000 trên nghĩa vụ 900.000; phần 400.000 của T1 giữ nguyên, không thu lần hai.

Ba tiêu chí mẫu:

1. **Given** HB-02 đã áp dụng, **When** nhận lại cùng HB-02, **Then** BG-01 vẫn ghi đúng một T2 chuyển A→B, tiền không thay đổi; vì đây là bản gửi lặp của cùng sự kiện.
2. **Given** POD-02 đã xác minh, **When** nhận SC-OLD phát sinh trước đó, **Then** giữ T2 đã giao và lưu quét trong lịch sử; vì nhận sau không đồng nghĩa xảy ra sau hoặc được quyền đảo trạng thái.
3. **Given** T2 đã giao, nghĩa vụ 500.000 và thực thu/nộp 450.000, **When** đối soát COD-B-02, **Then** giữ bằng chứng giao, ghi lệch phải thu 50.000 và chưa đóng tiền khớp, dù lệch thu–nộp bằng 0; vì nghĩa vụ vẫn chưa được đáp ứng đủ.

</details>

<details>
<summary>Đáp án Câu hỏi tự kiểm tra 1–6</summary>

1. ETA là dự báo vận hành; lịch hẹn chỉ được chấp thuận sau kiểm tra chính sách, khả thi và xác nhận thực thi. Ngoài ra phải biết cửa sổ yêu cầu đến, bắt đầu hay hoàn tất, vì ETA nằm trong khoảng chưa chắc giao xong kịp.
2. Đổi thứ tự không chuyển người giữ nên không tự tạo bàn giao. Chuyển người giao cần xác nhận dừng quyền cũ và bàn giao từng kiện thực nhận, vì phân công trên màn hình chưa chứng minh trách nhiệm vật lý đã chuyển.
3. Không luôn tăng. Doanh nghiệp phải định nghĩa sự kiện bắt đầu lần giao và quy tắc kết quả, vì tạo điểm dừng hay quét xuất trạm chưa chứng minh đã phục vụ người nhận; cũng không được xóa lần giao thực sự đã xảy ra.
4. Một kiện đi qua nhiều bước và nhiều lần xử lý hợp lệ. Khử cùng mã sự kiện là một việc; hai mã khác nhau cần đối chiếu loại quét, lần giao, điểm, thời gian và chuỗi trách nhiệm trước khi kết luận lặp.
5. Giữ chờ làm rõ địa chỉ theo nguồn được phép, không tự chọn ghim hoặc văn bản. Hai nguồn mâu thuẫn có thể dẫn đến giao sai nơi dù thời gian tuyến tính toán vẫn đẹp.
6. Chỉ tách vận đơn và danh sách kiện thuộc yêu cầu sang điểm mới; hai vận đơn còn lại giữ đúng địa điểm, cam kết và nghĩa vụ tiền. Không sửa trực tiếp toàn bộ điểm gộp vì phạm vi điểm dừng không đồng nhất với phạm vi yêu cầu.

</details>

## Checklist nghiệm thu

- [ ] Yêu cầu có nguồn được xác minh, mã riêng, dữ liệu cũ/mới và danh sách kiện cụ thể; quyền đổi nơi giao không tự bao gồm đổi người nhận hoặc COD.
- [ ] Kết quả lần giao và bằng chứng đã tồn tại được bảo toàn; kiện kết thúc không quay lại trạng thái giao chỉ do đổi kế hoạch.
- [ ] Phương án tính đủ di chuyển, chờ, phục vụ, cửa sổ hoàn tất và mức dự phòng được chấp thuận cho các điểm bị ảnh hưởng.
- [ ] Kích hoạt kiểm tra phiên bản cơ sở và trạng thái mới nhất; có ca kiểm thử phương án cũ bị từ chối hoặc tính lại khi xung đột.
- [ ] Trạng thái chờ xác nhận không hiển thị thành đã đổi thành công; người giao xác nhận phiên bản khi ở điều kiện thao tác an toàn.
- [ ] Mỗi kiện chỉ có một quyền thực thi có hiệu lực; kịch bản mất kết nối không cho người thứ hai đi giao khi chưa có điều kiện dừng quyền cũ.
- [ ] Bảng kê chuyển tuyến đối chiếu từng kiện thực nhận, bên giao/nhận và chênh lệch; gán tuyến không tự chuyển trách nhiệm.
- [ ] Gửi lặp cùng mã yêu cầu/quét chỉ tác động một lần; sự kiện khác mã được đối chiếu ngữ cảnh thay vì loại theo mã kiện đơn thuần.
- [ ] Sự kiện đến muộn giữ thời điểm phát sinh/nhận và bằng chứng; quét rời trạm cũ không hạ trạng thái đã giao.
- [ ] Giao một phần chỉ đổi phần còn lại theo chính sách và phân bổ COD hợp lệ, không thu lại tiền phần đã giao.
- [ ] Bảng kê COD liên kết nghĩa vụ, lần giao, người thu, thực thu và tiền nộp; lệch phải thu và lệch thu–nộp được tính riêng, không sửa số gốc để khớp.
- [ ] Địa chỉ/ghim mâu thuẫn được chặn để làm rõ; thông báo và quyền xem địa chỉ mới chỉ áp dụng cho vai trò có nhiệm vụ liên quan.

## Tổng kết

Một quy trình điều chỉnh tuyến tốt không chỉ làm địa chỉ mới xuất hiện trên ứng dụng. Nó bảo đảm yêu cầu đã được phép, phương án còn khả thi, người thực hiện biết phiên bản đúng, từng kiện có một trách nhiệm rõ ràng và hàng giao cùng tiền thu vẫn đối soát được sau thay đổi.

## Tài liệu tham khảo

1. [Google Maps Platform — Route Optimization API](https://developers.google.com/maps/documentation/route-optimization): Tra cứu mô hình lô hàng, điểm lấy/giao, cửa sổ thời gian và ràng buộc tuyến để làm rõ dữ liệu đầu vào của phương án điều phối; không thay thế chính sách phê duyệt đổi lịch của doanh nghiệp.
2. [GS1 — EPCIS](https://www.gs1.org/standards/epcis): Tra cứu tiêu chuẩn chia sẻ sự kiện chuỗi cung ứng, ngữ cảnh sự kiện và khả năng truy vết; dùng để phân tích lịch sử kiện thay vì ghi đè sự thật bằng kế hoạch mới.
3. [Universal Postal Union — UPU](https://www.upu.int): Tra cứu chủ đề Addressing và tiêu chuẩn S42 về thành phần/biểu mẫu địa chỉ để chuẩn hóa đầu vào khi đổi nơi giao; tiêu chuẩn địa chỉ không tự xác minh quyền yêu cầu thay đổi hay cam kết phục vụ tại địa chỉ đó.
