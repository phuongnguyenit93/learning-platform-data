# Thực hành đối chiếu hành trình hàng với lịch sử trạng thái hiển thị

> **Trọng tâm bài học:** Đối chiếu hành trình từng kiện với dữ liệu đã được chấp nhận và lịch sử thông tin đã công bố tại đúng mốc chốt. **Nguyên tắc cốt lõi:** Nhãn hiển thị không thay thế chứng từ; dữ liệu đến muộn, bản tin gửi lại hoặc việc sửa nhãn không được tự tạo thêm lần giao, khoản thu hay kết quả hoàn.

## Mục tiêu học tập

- Phân biệt hành trình vật lý, quyết định xử lý sự kiện và lịch sử xuất bản trạng thái.
- Lập bảng kết quả theo mốc dữ liệu đã biết và bản tái dựng hồi cứu mà không trộn hai câu hỏi.
- Kiểm chứng phạm vi POD, bàn giao và kết quả từng kiện trước khi tổng hợp lên vận đơn hoặc đơn.
- Tính đúng thực thu, thiếu nộp và phần tiền chưa có chứng từ chuyển trả khi giao một phần.
- Lập phiếu sai lệch có căn cứ, người xác nhận và điều kiện đóng riêng cho hàng, hiển thị và COD.

Một ảnh chụp màn hình “đã giao” chưa chứng minh mọi kiện của đơn đã tới người nhận. Ngược lại, màn hình còn hiện “đang giao” cũng chưa chứng minh kiện vẫn nằm trên xe: nhân viên có thể đã giao nhưng thiết bị chưa đồng bộ, chứng từ chưa được kiểm hoặc bộ phận hiển thị chưa cập nhật. Bài thực hành này yêu cầu lần ngược từ từng dòng trạng thái tới sự việc, đối tượng và bằng chứng tạo ra nó.

Toàn bộ doanh nghiệp, mã, số tiền, mốc ngày và quy tắc dưới đây là dữ liệu giả định phục vụ học tập. Không dùng chúng như quy trình chung hay cam kết của một hãng vận chuyển. Trọng tâm là phân tích vận hành logistics, không phải thiết kế giao diện hoặc thuật toán phần mềm.

## 1. Ba hồ sơ cần đặt cạnh nhau

Khi có khiếu nại “tracking sai”, cần đối chiếu ba hồ sơ khác nhau:

| Hồ sơ | Nó trả lời câu hỏi nào? | Dữ liệu tối thiểu | Giới hạn của kết luận |
|---|---|---|---|
| Hành trình hàng và nhận giữ | Kiện đã đi qua đâu, ai xác nhận nhận giữ, kết quả giao/hoàn thế nào? | Mã kiện, bên giao/nhận, phạm vi, thời điểm, biên bản, POD | Không suy vị trí hay kết quả chỉ từ kế hoạch hoặc nhãn |
| Nhật ký sự kiện và quyết định xử lý | Hệ thống nhận dữ kiện nào, khi nào, đã chấp nhận hay giữ xác minh? | Mã sự kiện, mã nguồn, thời điểm phát sinh/tiếp nhận, kết quả kiểm, lý do, liên kết sửa sai | Bản tin lưu thành công chưa phải kết quả nghiệp vụ đã được xác minh |
| Lịch sử trạng thái hiển thị | Người dùng nào đã nhìn thấy thông tin gì ở cấp đối tượng nào? | Mã đối tượng, nhãn hiển thị, thời điểm xuất bản, dữ liệu nguồn, phiên bản quy tắc, phạm vi người xem | Chỉ chứng minh thông tin được xuất bản hoặc quan sát, không tự chứng minh sự việc vật lý |

Ví dụ, nhật ký đọc mã tại cửa kho chỉ chứng minh mã được ghi nhận trong bối cảnh đó. Muốn kết luận kho đã nhận trách nhiệm cần biết loại thao tác, thẩm quyền, danh sách kiện thực nhận và bằng chứng chấp nhận. Nếu màn hình tự đổi “đã đến kho” từ bản quét đơn lẻ, vấn đề nằm ở điều kiện áp dụng kết quả, không phải lúc nào cũng do nhân viên quét sai.

### 1.1. Không trộn bốn đối tượng

- **Đơn hàng** thể hiện yêu cầu thương mại và phần nhu cầu cần được thực hiện. Một đơn có thể đi nhiều kho hoặc nhiều vận đơn.
- **Kiện hàng** là đơn vị vật lý cần nhận diện và theo dõi. Một kiện giao xong không chứng minh các kiện khác giao xong.
- **Vận đơn** xác định phạm vi dịch vụ vận chuyển và các kiện liên quan trong tình huống. Phải biết tập kiện đang được tổng hợp, không chỉ biết mã đầu vận đơn.
- **Lần giao** là một lượt thực hiện có phạm vi kiện, người thực hiện và kết quả từng kiện. Gửi lại bản tin không tạo thêm một lần giao.

Một nhãn “thành công” chỉ có nghĩa khi nêu được **thành công việc gì, đối tượng nào, trong phạm vi nào**. Kết thúc lần giao có thể gồm một kiện giao được và một kiện giao không được; khi ấy công việc của lượt đã kết thúc nhưng vận đơn chưa giao đủ.

### 1.2. Tách kết quả hàng khỏi tiền

POD là bằng chứng liên quan kết quả giao trong phạm vi được ghi nhận. Khoản thu COD phải có hồ sơ riêng hoặc thông tin liên kết đủ rõ, không được tạo chỉ vì một nhãn giao thành công. Nhân viên đã thu tiền, quỹ đã nhận tiền và chủ hàng đã được chuyển trả là ba mốc khác nhau.

Trong báo cáo đối chiếu, giữ riêng tối thiểu:

1. Kết quả giao hoặc hoàn của từng kiện.
2. Bên nhận giữ cuối cùng được xác nhận và khoảng thời gian còn chưa rõ.
3. POD hoặc chứng từ hoàn đủ cho phạm vi nào.
4. Khoản tiền thực thu và các lần nộp/chuyển liên quan.
5. Ngoại lệ chưa giải quyết và chủ thể phải xử lý.

Không “sửa cho khớp” bằng cách đảo kết quả giao khi quỹ nộp thiếu tiền, hoặc giảm khoản thực thu xuống bằng số thực nộp.

## 2. Chọn mốc thời gian và phạm vi trước khi so sánh

Một sự việc có thể có nhiều thời điểm. Bài này dùng các tên dễ đọc, không yêu cầu triển khai theo một chuẩn dữ liệu cụ thể:

| Mốc | Ý nghĩa trong bài | Ví dụ |
|---|---|---|
| Thời điểm phát sinh | Lúc sự việc được nguồn khai báo là đã xảy ra | Nhân viên giao A lúc 10:20 |
| Thời điểm tiếp nhận | Lúc máy chủ nhận bản tin hoặc chứng từ | POD A được tải lên lúc 13:00 |
| Thời điểm chấp nhận | Lúc kiểm tra đạt và kết quả được phép áp dụng theo quy tắc dịch vụ | POD A đạt lúc 13:10 |
| Thời điểm xuất bản | Lúc một phiên bản trạng thái được đưa ra kênh hiển thị | Màn hình công bố kết quả lúc 13:12 |
| Thời điểm quan sát | Lúc người dùng hoặc người kiểm tra ghi nhận màn hình | Khách chụp màn hình lúc 13:15 |

Thời điểm phát sinh có thể cần xác minh bằng nhiều nguồn; không coi đồng hồ trên thiết bị là đúng tuyệt đối. Thời điểm tiếp nhận trong mô hình nội bộ cũng không mặc nhiên trùng `recordTime` của một hệ thống EPCIS bên ngoài. Khi dùng một chuẩn trao đổi, phải đối chiếu định nghĩa thực của trường đó. GS1 phân biệt thời điểm sự kiện với thời điểm lưu tại kho sự kiện; bài này chỉ sử dụng nguyên tắc phân biệt các lớp thời gian để phân tích hồ sơ [theo tài liệu EPCIS](https://ref.gs1.org/standards/epcis/2.0.1/).

### 2.1. Hai câu hỏi hợp lệ nhưng cho đáp án khác nhau

- **“Tại 11:00, hệ thống có đủ căn cứ để hiển thị gì?”** Chỉ dùng dữ liệu đã tiếp nhận và được chấp nhận không muộn hơn 11:00, theo cấu hình có hiệu lực khi đó.
- **“Sau khi kiểm tra xong, hàng thực tế ở trạng thái nào tại 11:00?”** Có thể dùng chứng từ tới muộn đã được xác minh, nhưng phải ghi rõ đây là bản tái dựng hồi cứu.

Nếu POD xảy ra 10:20 nhưng chỉ được chấp nhận 13:10, báo cáo tái dựng sau 13:10 có thể kết luận A đã giao lúc 10:20. Không được vì vậy nói rằng màn hình lúc 11:00 đã phải biết chắc kết quả này. Cũng không được đổi thời điểm giao thật thành 13:10 chỉ để khớp thời điểm kiểm hồ sơ.

### 2.2. Quy tắc mốc chốt của bài

Các bảng dưới đây dùng giờ địa phương UTC+07:00. `D0`, `D1`, `D2`, `D3` là bốn ngày liên tiếp của tình huống, không gắn lịch nghỉ hoặc một cam kết thời gian cụ thể.

Tại mốc chốt `T`, bản đánh giá “đủ căn cứ ở thời điểm đó” chỉ dùng quyết định đã chấp nhận với thời điểm **không sau T**. Các bản tin chờ kiểm được liệt kê riêng. Sự việc tới muộn có thể bổ sung bản tái dựng, nhưng không xóa ảnh chụp, thời điểm xuất bản hoặc bản báo cáo trước đó.

Nếu chỉ có ảnh chụp lúc 13:15 mà không có nhật ký xuất bản, kết luận đúng là “đã quan sát nhãn này lúc 13:15”. Không tự đặt thời điểm xuất bản là 13:00 hoặc khẳng định mọi khách đều đã thấy nhãn đó.

## 3. Bộ dữ liệu thực hành: ba kiện, hai vận đơn

### 3.1. Chính sách và tập đối tượng đã chốt

Chủ hàng `CH-01` gửi đơn `DH-920`. Hàng đã đóng thành ba kiện, nội dung mỗi kiện không bị tách trong suốt tình huống:

| Kiện | Vận đơn | Phần hàng quy ước | COD phân bổ đã duyệt |
|---|---|---|---:|
| `K-A` | `VD-91` | Dòng hàng A | 300.000 đồng |
| `K-B` | `VD-91` | Dòng hàng B | 450.000 đồng |
| `K-C` | `VD-92` | Dòng hàng C | 250.000 đồng |
| **Tổng** | Hai vận đơn | Ba phần hàng | **1.000.000 đồng** |

Các điều kiện của dịch vụ giả định:

1. Cho phép giao từng kiện độc lập. COD chỉ thu cho kiện được người nhận chấp nhận, đúng mức phân bổ trên; không thu COD của kiện từ chối.
2. Một lần giao có thể gồm nhiều kiện. Kết quả nằm ở từng chi tiết kiện, không suy từ kết quả chung của lần giao.
3. Bàn giao nhận giữ có hiệu lực khi bên nhận xác nhận đúng tập kiện theo biên bản. Danh sách dự kiến hoặc quét xuất chưa thay thế xác nhận thực nhận.
4. Giao thành công cần POD đúng kiện, đúng lần giao và đủ điều kiện xác minh. Bản tin tới nhưng chưa kiểm được giữ “chờ xác minh”; chưa áp kết quả thành công.
5. `VD-91` chỉ “giao đủ” khi cả A và B có kết quả giao được chấp nhận. Khi mới A giao, vận đơn có kết quả giao một phần.
6. C chỉ “đã nhận hoàn” khi chủ hàng xác nhận nhận lại kiện theo chứng từ hoàn. Phê duyệt hoàn hoặc xuất chuyến hoàn không đủ.
7. Đơn `DH-920` không được báo “giao đủ” nếu C hoàn. Có thể chốt phần vận chuyển với kết quả hỗn hợp, còn xử lý thương mại của phần hoàn do chủ hàng giải quyết riêng.
8. Mỗi khoản thu gắn một định danh nghiệp vụ. Cùng sự kiện gửi lại không tạo thêm khoản thu, POD hay lần giao. Nếu cùng mã nhưng nội dung khác, mở xung đột thay vì tự coi hai bản đều đúng.
9. Nộp tiền là mốc riêng. Chưa có bằng chứng chuyển trả chủ hàng thì không công bố “chủ hàng đã nhận COD”.

Các nhãn hiển thị trong bài là nhãn do mô hình giả định quy định. Không dùng chúng để suy schema hoặc chính sách bắt buộc cho mọi doanh nghiệp.

### 3.2. Hành trình chung trước khi giao cuối

| Mã | Phát sinh | Tiếp nhận / chấp nhận | Phạm vi và bằng chứng | Kết luận được phép |
|---|---|---|---|---|
| `E-01` | D0 09:00 | 09:01 / 09:03 | `BG-01`: chủ hàng và nhân viên lấy xác nhận A, B, C | Ba kiện đã vào trách nhiệm nhận giữ của mạng vận chuyển |
| `E-02` | D0 15:00 | 15:01 / 15:03 | `BG-02`: trung tâm chia chọn `HUB-1` nhận đủ A, B, C | Nhận giữ tại HUB-1, không phải giao khách |
| `E-03` | D1 08:00 | 08:02 / 08:05 | `BG-03`: bưu cục phát `BC-P` nhận đủ A, B, C | Ba kiện sẵn cho bước tổ chức phát theo điều kiện dịch vụ |

Đây là các lần bàn giao đã kiểm đủ trong tình huống. Không dùng thời điểm HUB-1 quét xuất để giả lập một bằng chứng BC-P nhận khi chưa có `BG-03`.

### 3.3. Nhật ký giao cuối và hoàn: xếp theo sự việc

Cột tiếp nhận/chấp nhận ghi đầy đủ để có thể dựng lại thứ tự dữ liệu tới máy chủ. Những dòng tới muộn không bị chuyển về cuối hành trình vật lý chỉ vì được nhận sau.

| Mã | Phát sinh | Tiếp nhận / chấp nhận | Sự việc và chứng từ | Phạm vi kết quả |
|---|---|---|---|---|
| `E-04` | D1 09:00 | 13:05 / 13:07 | `BG-04`: nhân viên `NV-7` nhận A, B cho `LG-01`; thiết bị ngoại tuyến | Nhận giữ A, B và bắt đầu lượt, không phải giao thành công |
| `E-07` | D1 09:10 | 09:11 / 09:13 | `BG-05`: NV-8 nhận C cho LG-02 | Nhận giữ và thực hiện C trong lượt riêng |
| `E-05` | D1 10:20 | 13:00 / 13:10 | `POD-A`: người nhận chấp nhận A trong LG-01; khoản `THU-A` 300.000 đồng | A giao thành công; một khoản thực thu A |
| Gửi lại `E-05` | Vẫn D1 10:20 | 13:03 / đối chiếu cùng E-05 lúc 13:10 | Cùng mã nguồn, cùng POD-A, cùng THU-A và cùng nội dung | Một sự việc, không cộng thêm tiền hoặc lượt |
| `E-06` | D1 10:25 | 13:01 / 13:06 | B không giao được vì người nhận vắng; không POD thành công, không thu | Chi tiết B của LG-01 thất bại; B còn phải xử lý |
| `E-08` | D1 11:00 | 11:05 / 11:08 | Người nhận từ chối C; kết quả LG-02 ghi chưa bàn giao, không thu | C chưa giao, chưa thể gọi là đã hoàn |
| `E-09` | D1 11:30 | 11:32 / 11:35 | CH-01 phê duyệt hoàn C về đúng địa chỉ ban đầu | Có quyết định hoàn, chưa có kết quả nhận hoàn |
| `E-10` | D1 12:00 | 12:01 / 12:04 | BC-P nhận lại C từ NV-8 theo `BG-06` | BC-P giữ C chờ chặng hoàn |
| `E-11` | D1 14:00 | 14:01 / 14:04 | Nhà thầu chặng hoàn nhận C theo `BG-07` | C đang đi luồng hoàn, chưa về chủ hàng |
| `E-12` | D1 14:20 | 14:21 / 14:23 | NV-7 nhận phân công B cho LG-03, có căn cứ nhận giữ tiếp tục | Lượt giao lại B; không tạo kiện mới |
| `E-13` | D1 16:00 | 16:10 / 16:20 | `POD-B` xác nhận nhận B trong LG-03; `THU-B` 450.000 đồng | B giao thành công; một khoản thực thu B |
| `E-14` | D2 10:00 | 10:02 / 10:15 | CH-01 nhận C theo `BG-HOAN-01`, không có chênh hàng ghi nhận | C đã nhận hoàn; không phát sinh COD của C |

`E-04` là sự việc nhận giữ xảy ra trước POD A nhưng tới máy chủ sau. Tại 13:07, không được dùng E-04 để khẳng định A “quay lại đang giao”. Tại 13:10, khi bộ chứng từ đã đủ, bản tái dựng xác nhận A giao lúc 10:20, không phải lúc đồng bộ 13:00.

Trong khoảng trước 13:10, hồ sơ A còn ở mức chờ kiểm kết quả. Hệ thống có thể biết có bản tin báo giao nhưng chưa đủ điều kiện khẳng định; cách mô tả này khác với kết luận “A chắc chắn chưa giao”.

### 3.4. Bảng kê COD độc lập

| Hồ sơ | Phát sinh / được xác nhận | Số tiền | Ý nghĩa |
|---|---|---:|---|
| `THU-A` | D1 10:20 / 13:10 | 300.000 | Thực thu từ khách cho A, gắn E-05/POD-A |
| `THU-B` | D1 16:00 / 16:20 | 450.000 | Thực thu từ khách cho B, gắn E-13/POD-B |
| `BK-NOP-01` | D2 16:00 / 16:05 | 740.000 | Quỹ xác nhận thực nhận của đợt nộp cho hai khoản thu |
| `BK-NOP-BO-SUNG` | D3 09:00 / 09:05 | 10.000 | Khoản bổ sung gắn đúng chênh lệch của BK-NOP-01 |

Sau khi THU-A và THU-B được chấp nhận, tổng thực thu khách là **750.000 đồng**, không phải 1.000.000. C không giao nên 250.000 đồng COD kế hoạch của C không trở thành tiền đã thu rồi thất thoát.

Tại D2 16:05, chênh lệch của đợt nộp là `750.000 − 740.000 = 10.000 đồng`. Tại D3 09:05, đợt nộp đã đủ `740.000 + 10.000 = 750.000 đồng` theo bằng chứng cho trước. Không có dữ kiện chuyển trả CH-01, vì vậy vẫn chưa thể nói chủ hàng đã nhận tiền. Cũng chưa có đủ dữ kiện để quy kết nguyên nhân thiếu nộp là gian lận, phí hoặc lỗi ngân hàng.

## 4. Lịch sử trạng thái hiển thị cần kiểm tra

Đội hỗ trợ cung cấp nhật ký xuất bản nội bộ và các bản chụp người xem tương ứng. Với riêng dữ liệu giả định này, đã xác minh được các nhãn dưới đây thực sự được xuất bản; không phải suy từ lời kể.

| Mã hiển thị | Lúc xuất bản | Đối tượng / nhãn đã hiển thị | Dữ liệu mà màn hình sử dụng | Vấn đề nghi vấn |
|---|---|---|---|---|
| `H-01` | D1 08:06 | VD-91: “Đã đến bưu cục phát” | E-03 đã chấp nhận, phạm vi A và B | Cần xác nhận nhãn chỉ nhận giữ, không báo đã giao |
| `H-02` | D1 13:00 | VD-91: “Giao thành công” | Vừa nhận bản tin E-05 của A, chưa qua kiểm | Chốt sớm và kéo kết quả một kiện lên cả vận đơn |
| `H-03` | D1 13:05 | K-A: “Đang giao” | Bản tin E-04 tới muộn, chưa được chấp nhận | Lấy thứ tự tiếp nhận làm thứ tự hành trình |
| `H-04` | D1 14:05 | K-C: “Hoàn thành hoàn hàng” | E-11 đã chấp nhận, mới xác nhận nhà thầu nhận chặng hoàn | Đồng nhất đang hoàn với đã nhận hoàn |
| `H-05` | D1 16:10 | DH-920: “Đã giao đủ — đã thu 1.000.000 đồng” | E-13 vừa tới và tổng COD kế hoạch của đơn | B chưa qua kiểm, C đang hoàn, tiền kế hoạch bị coi là thực thu |
| `H-06` | D2 16:06 | DH-920: “Tiền thu đã chuyển chủ hàng: 740.000 đồng” | BK-NOP-01, quỹ mới xác nhận nhận tiền | Nhầm nộp quỹ với chuyển trả; bỏ qua thiếu nộp |

Các dòng H-02 đến H-06 là **lỗi giả định được cài trong bài thực hành**, không phải mô tả một sản phẩm thật. Mỗi lỗi cần kết luận cụ thể, không gộp thành câu “tracking bị lag”.

### 4.1. Đối chiếu từng nhãn với điều kiện nghiệm thu

| Dòng | Kết luận kiểm tra | Thông tin có thể công bố theo mốc đó | Căn cứ phải giữ |
|---|---|---|---|
| H-01 | Đúng nếu mô tả đúng phạm vi vận đơn A/B và ý nghĩa nhận giữ | VD-91 đã được BC-P nhận đủ A/B, chưa kết luận kết quả giao cuối | E-03, BG-03 và tập kiện VD-91 |
| H-02 | Sai cả cổng chứng từ và cấp tổng hợp | A có bản tin báo giao chờ xác minh; B chưa có kết quả giao thành công | Giữ E-05, trạng thái xử lý và H-02 đã công bố; không xóa để che lỗi |
| H-03 | Sai vì không kiểm hiệu lực sự việc; chưa thể dùng làm vị trí hiện tại | Lưu E-04 trong lịch sử nhận giữ; công bố A chờ xác minh kết quả báo giao cho tới khi đủ chứng từ | Thời điểm 09:00, tiếp nhận 13:05, E-05 và các quyết định chấp nhận |
| H-04 | Sai công đoạn | C đang hoàn, nhà thầu chặng hoàn đã nhận giữ; chưa có xác nhận nhận hoàn | E-11, BG-07 và nhiệm vụ hoàn |
| H-05 | Sai cấp đối tượng, thời điểm chấp nhận và dòng tiền | A đã giao; B có báo giao chờ kiểm; C đang hoàn; thực thu đã xác nhận hiện chỉ A 300.000 | POD A/B, quyết định chấp nhận E-05/E-13, phân bổ COD, tập ba kiện |
| H-06 | Sai loại nghiệp vụ tiền | Quỹ nhận 740.000; còn chênh 10.000 của đợt nộp; chưa có dữ kiện chuyển trả chủ hàng | THU-A, THU-B, BK-NOP-01, hồ sơ chênh lệch và bằng chứng chuyển nếu phát sinh |

Ở H-03, trước khi E-04 được kiểm, có thể có khoảng nhận giữ chưa được xác minh đầy đủ. Không giải quyết bằng cách bịa một lần bàn giao ngược lại từ khách sang NV-7. Khi chứng từ tới đủ, bản hồi cứu chỉ bổ sung bước giao A vào đúng lúc phát sinh.

### 4.2. Khi nào được gọi là lỗi hiển thị, lỗi nguồn hay chưa đủ dữ liệu?

- **Nguồn đúng nhưng quy tắc áp dụng sai:** E-11 mô tả đúng bàn giao chặng hoàn, còn H-04 gán nhầm thành đã nhận hoàn.
- **Nguồn chưa đủ điều kiện nhưng hiển thị đã khẳng định:** E-05 mới tiếp nhận, H-02 bỏ qua cổng xác minh.
- **Tổng hợp sai phạm vi:** một kiện của VD-91 giao không làm cả vận đơn hoặc cả đơn giao đủ.
- **Nguồn mâu thuẫn:** hai bản cùng mã E-05 nhưng một bản ghi A, bản còn lại ghi B. Không thể kết luận bản nào đúng chỉ từ nhãn hiển thị; cần hồ sơ xác minh.
- **Thông tin đã chấp nhận đúng nhưng chưa xuất bản:** nếu sau 13:10 có hồ sơ A đã giao mà kênh vẫn dùng bản cũ, cần xác định thời điểm xuất bản, người xem và quy tắc cập nhật. Chưa có ngưỡng cập nhật được chấp thuận thì không tự tuyên bố vi phạm thời gian dịch vụ.
- **Không có lịch sử hiển thị:** chỉ biết trạng thái hiện tại không đủ tái dựng người dùng đã nhìn thấy gì trước đó. Ghi rõ thiếu chứng cứ này, không tự tạo dòng H cũ.

Việc phân loại giúp giao đúng người xử lý: vận hành xác minh hàng/chứng từ; chủ quy tắc làm rõ nghĩa trạng thái; đội kênh hiển thị đối chiếu bản xuất bản; đối soát kiểm dòng tiền. Không để một phiếu “sai tracking” chạy vòng giữa các bên mà không nêu phần cần xác nhận.

## 5. Sản phẩm mẫu: hồ sơ đối chiếu có thể nghiệm thu

### 5.1. Bảng theo mốc chốt dữ liệu

Bảng dưới đây sử dụng các kết quả đã được chấp nhận tính đến từng mốc. Đây không phải bản hồi cứu sử dụng mọi dữ kiện tương lai.

| Mốc chốt | A | B | C | Tổng hợp hàng và COD được phép |
|---|---|---|---|---|
| D1 11:40 | Chưa đủ căn cứ kiểm kết quả giao; nguồn nhận giữ cuối đã xác nhận là BC-P trước khi E-04 tới | Tương tự A; chưa nhận E-06 | Lần giao không thành công, đã duyệt hoàn; nguồn nhận giữ cuối NV-8 | Chưa có kiện giao thành công được chấp nhận; không ghi COD đã thu |
| D1 13:08 | Có báo giao chờ kiểm; đã biết bước nhận giữ 09:00 của NV-7 | LG-01 thất bại; NV-7 giữ theo hồ sơ đã chấp nhận | BC-P đã nhận lại, chờ chặng hoàn | Chưa áp POD-A thành công; không dùng giờ tới của E-04 để lùi lịch sử |
| D1 13:10 | Đã giao lúc 10:20 theo POD-A | Chưa giao, lượt đầu thất bại | BC-P giữ chờ hoàn | VD-91 giao một phần; thực thu đã xác nhận 300.000 |
| D1 16:25 | Đã giao | Đã giao lúc 16:00 qua LG-03 | Đang hoàn, nhà thầu giữ | VD-91 giao đủ; VD-92 chưa kết thúc hoàn; đơn chưa giao đủ; thực thu 750.000 |
| D2 10:20 | Đã giao | Đã giao | CH-01 đã nhận hoàn | Kết quả hàng hỗn hợp: hai giao, một nhận hoàn; thực thu vẫn 750.000 |
| D2 16:05 | Không thay đổi | Không thay đổi | Không thay đổi | Đợt nộp quỹ thiếu 10.000; không đổi kết quả hàng để cân tiền |
| D3 09:05 | Không thay đổi | Không thay đổi | Không thay đổi | Đợt nộp đã đủ 750.000; chưa xác nhận chuyển trả chủ hàng |

Tại D1 11:40, “nguồn nhận giữ cuối đã xác nhận” không khẳng định kiện vẫn nằm ở BC-P ngoài thực tế. Nó mô tả giới hạn thông tin đã kiểm ở mốc đó. Bản tái dựng sau 13:10 cho thấy A đã được NV-7 nhận rồi giao 10:20; cả hai bảng phải ghi đúng câu hỏi mà chúng trả lời.

### 5.2. Phiếu sai lệch mẫu

| Trường | Giá trị minh họa |
|---|---|
| Mã hồ sơ | `SL-TRACK-01` |
| Đối tượng bị ảnh hưởng | DH-920; VD-91/VD-92; A/B/C theo từng lỗi, không gộp không phân biệt |
| Nguồn phát hiện | H-02 đến H-06, nhật ký xuất bản đã đối chiếu |
| Sai lệch cần sửa | Chốt sớm, tổng hợp vượt phạm vi, hồi trạng thái do bản tin muộn, nhầm mốc hoàn, nhầm nghiệp vụ COD |
| Bằng chứng | E-01 đến E-14; BG/POD; THU-A/B; BK-NOP-01; danh sách nhận dữ liệu và quyết định kiểm |
| Kết quả đúng theo mốc | Tham chiếu bảng 5.1, không chỉ ghi một nhãn “đúng” cuối cùng |
| Phạm vi sửa | Quy tắc áp dụng/công bố và các báo cáo phụ thuộc; không xóa sự kiện hợp lệ hoặc ảnh chụp cũ |
| Người xác nhận | Đại diện vận hành giao/hoàn và bộ phận đối soát cho phần mình; người phụ trách quy tắc duyệt thay đổi hiển thị |
| Điều kiện đóng | Đã xác minh kết quả từng lỗi, công bố bản sửa có liên kết, đối chiếu các kênh liên quan; tiền thiếu có hồ sơ xử lý riêng |

Một phiếu sai lệch trạng thái có thể đóng sau khi nhãn và lịch sử công bố đã đúng, trong khi hồ sơ thiếu nộp vẫn mở. Ngược lại, nộp đủ 10.000 không tự khắc phục H-04 từng báo nhận hoàn quá sớm. Phải nêu phạm vi đóng hồ sơ để không che phần việc còn lại.

### 5.3. Luồng đối chiếu đề xuất

```mermaid
flowchart TD
    A["Chọn đối tượng và mốc chốt"] --> B["Chốt tập kiện và phạm vi dịch vụ"]
    B --> C["Thu hành trình, bàn giao, POD và bảng kê"]
    C --> D["Ghép mã nguồn với đúng sự việc"]
    D --> E["Tách phát sinh, tiếp nhận và chấp nhận"]
    E --> F["Xử lý bản tin trùng hoặc mâu thuẫn"]
    F --> G["Dựng kết quả từng kiện theo bằng chứng"]
    G --> H["Tổng hợp đúng cấp và tách COD"]
    H --> I["So với lịch sử xuất bản đã xác minh"]
    I --> J{"Có sai lệch đủ căn cứ?"}
    J -->|Có| K["Lập phiếu sửa và giao người xác nhận"]
    J -->|Chưa đủ| L["Ghi phần thiếu và giữ chờ xác minh"]
    K --> M["Đọc lại bản sửa và báo cáo liên quan"]
    L --> C
```

Luồng này không yêu cầu sao chép toàn bộ dữ liệu cá nhân người nhận vào báo cáo. Chỉ giữ định danh và bằng chứng cần thiết; quyền xem POD, số điện thoại hoặc chữ ký phải theo phạm vi được doanh nghiệp cho phép. Bản đối chiếu học tập sử dụng mã giả định thay cho thông tin thật.

### 5.4. Bốn quyết định thiết kế và lý do

1. **Tổng hợp từ kết quả từng kiện:** trường hợp A giao/B chưa giao thể hiện ngay, tránh lấy một bản POD đại diện cả VD-91.
2. **Giữ thời gian nhiều lớp:** giải thích được việc H-03 xuất hiện sau E-05 mà không cần đảo hành trình vật lý; đồng thời không gán lỗi cho hệ thống vì chưa biết chứng từ chưa tới.
3. **Giữ lịch sử công bố riêng:** sửa kết luận hiện tại nhưng vẫn chứng minh được đã công bố sai gì, cho đối tượng nào và khi nào; hỗ trợ giải quyết phản hồi từ khách.
4. **Tách các mốc COD:** 250.000 của C chưa thu, 10.000 thiếu nộp và chuyển trả chưa có chứng từ là ba trạng thái khác nhau, cần ba cách xử lý khác nhau.

Những lựa chọn này là sản phẩm phân tích của bài, không phải yêu cầu triển khai theo một công nghệ nhất định. Có thể dùng các màn hình hoặc báo cáo khác nhau miễn vẫn truy được đầy đủ phạm vi và căn cứ.

## 6. Sửa sai mà không viết lại hàng đã di chuyển

Sửa một nhãn sai không cho phép sửa đè mọi bản ghi cũ. Cần tách rõ:

- **Sửa cách diễn đạt:** H-04 đổi từ “hoàn thành hoàn hàng” thành “đã bàn giao chặng hoàn”. E-11 vẫn đúng, không cần hủy nghiệp vụ bàn giao.
- **Sửa phạm vi tổng hợp:** H-02 chỉ có dữ kiện A; giữ kết quả A và tính lại VD-91 từ A/B, không tạo thêm POD B.
- **Sửa căn cứ nghiệp vụ:** nếu POD-A được chứng minh gắn nhầm kiện, phải có quyết định xử lý POD và các kết luận phụ thuộc, không chỉ sửa câu chữ trên màn hình.
- **Bổ sung dữ liệu đến muộn:** E-04 được gắn vào thời điểm 09:00 trong hành trình, giữ rõ lúc tới 13:05 và lúc chấp nhận 13:07.
- **Điều chỉnh tiền:** khoản nộp bổ sung 10.000 liên kết hồ sơ chênh lệch, không sửa BK-NOP-01 từ 740.000 thành 750.000 như thể quỹ đã nhận đủ ngay D2.

Nếu dùng cơ chế sửa sai theo chuẩn trao đổi, cần đọc quy định chính thức thay vì tự tạo một sự kiện “hủy” mang nghĩa tùy ý. Chẳng hạn, mô hình EPCIS có thông tin khai báo lỗi và liên kết sự kiện sửa; điều đó không thay thế quyền phê duyệt nghiệp vụ hay quyết định ai đang giữ kiện trong quy trình của doanh nghiệp [xem mô hình sự kiện GS1](https://ref.gs1.org/epcis/ObjectEvent).

### 6.1. Trường hợp biên: hai bản cùng mã nhưng khác số tiền

Giả sử có thêm bản gửi mang mã E-05 nhưng ghi THU-A là 350.000 thay vì 300.000. Đây là **biến thể độc lập**, không tự cộng vào bộ dữ liệu ở mục 3.

Không được:

- Cộng hai khoản thành 650.000 vì có hai bản tin.
- Chọn 350.000 chỉ vì nó đến sau.
- Đổi phân bổ COD A sang 350.000 để làm dữ liệu “hợp lý”.

Cần giữ hai bản nguồn, đánh dấu xung đột, xác minh POD/chứng từ thu và người có thẩm quyền; xác định quyết định nào bị ảnh hưởng. Nếu bản 300.000 đã được chấp nhận trước đó, hồ sơ phải ghi rõ kết luận này đang bị xem xét, không âm thầm biến bản cũ thành chưa từng tồn tại. Chỉ áp kết quả sửa sau khi đủ căn cứ, đồng thời tính lại tổng thực thu và các bảng kê bị ảnh hưởng theo phạm vi.

### 6.2. Khi thiếu bằng chứng vị trí thực tế

Nếu chỉ có quét xuất ở HUB-1 nhưng BC-P chưa xác nhận nhận, không khẳng định BC-P đang giữ hàng. Kết quả có thể cần nêu “đã xuất theo nguồn, đang chờ đối chiếu tiếp nhận” và mở ngoại lệ bàn giao. Một chuyến xe đã tới điểm không thay cho xác nhận từng kiện hoặc quy tắc kiểm nhận bao đã chốt.

Đối với phần hàng chưa rõ, báo cáo giữ bên nhận giữ được xác nhận cuối, nguồn thông tin gần nhất và người phải xác minh. Không tự kết luận mất hàng, hoàn thành hay trách nhiệm bồi thường từ một khoảng thiếu dữ liệu.

## 7. Tiêu chí nghiệm thu hồ sơ đối chiếu

| Mã | Đầu vào kiểm thử | Kết quả phải quan sát được |
|---|---|---|
| AC-01 | E-05 mới tiếp nhận 13:00, chưa kiểm | Không công bố A hoặc VD-91 giao thành công theo cổng của tình huống; hiển thị đúng mức chờ kiểm |
| AC-02 | E-05 được chấp nhận 13:10, B chưa thành công | A đã giao; VD-91 giao một phần; không kéo B theo A |
| AC-03 | E-05 gửi lại cùng nội dung | Một POD, một THU-A 300.000, không tăng lần giao |
| AC-04 | E-04 tới sau E-05 nhưng phát sinh trước | Bổ sung lịch sử nhận giữ, không tạo chuyển giữ ngược từ khách về NV-7 |
| AC-05 | E-11 đã chấp nhận, chưa có E-14 | C đang hoàn, không “đã nhận hoàn” |
| AC-06 | E-13 đã chấp nhận, C chưa về | VD-91 giao đủ; DH-920 không giao đủ; tổng thực thu 750.000 |
| AC-07 | E-14 được chấp nhận | C đã nhận hoàn, kết quả hàng của đơn hỗn hợp; không tạo COD C |
| AC-08 | BK-NOP-01 thực nhận 740.000 | Giữ thực thu 750.000, mở thiếu nộp 10.000; không nói chủ hàng đã nhận tiền |
| AC-09 | Nộp bổ sung 10.000 được chấp nhận | Đợt nộp đủ; giữ hai chứng từ và mốc lịch sử; không tự xác nhận chuyển trả |
| AC-10 | Yêu cầu báo cáo tại 11:40 và tái dựng sau 13:10 | Hai kết quả ghi rõ câu hỏi/mốc dữ liệu, không trộn dữ kiện tương lai vào báo cáo đã biết khi đó |
| AC-11 | Sửa H-02/H-04 | Có bản sửa, căn cứ và người xác nhận; giữ dấu vết công bố cũ theo quyền truy cập |
| AC-12 | Cùng mã E-05 nhưng nội dung khác | Hồ sơ xung đột có chủ thể xử lý, không tự cộng hay chọn bản mới nhất |

Mỗi tiêu chí cần được đối chiếu trên dữ liệu hàng và chứng từ, không chỉ kiểm câu chữ cuối cùng trên một màn hình. Ví dụ AC-03 cần kiểm cả THU-A và số lần giao; nếu nhãn đúng nhưng khoản thu bị nhân đôi thì vẫn không đạt.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Xếp hành trình hoàn toàn theo lúc máy chủ nhận | POD tới trước bước nhận giữ làm hành trình đảo chiều giả | Giữ nhiều lớp thời gian; xét quan hệ nghiệp vụ và bằng chứng đã chấp nhận |
| Dùng một mã vận đơn thay cho danh sách kiện | Giao một kiện bị báo giao đủ; kiện còn lại mất người theo dõi | Chốt tập kiện của vận đơn và trạng thái chi tiết trước khi tổng hợp |
| Xem nhãn “đã giao” như POD | Không chứng minh được người nhận, phạm vi hoặc điều kiện giao | Truy từ nhãn tới quyết định và POD đúng kiện/lần giao |
| Xóa lịch sử công bố sai sau khi sửa | Không giải thích được ảnh chụp khách gửi và thời điểm gây nhầm | Tạo bản sửa có liên kết; giữ bản cũ theo quy tắc lưu trữ/quyền xem |
| Đồng nhất xuất hoàn với nhận hoàn | Đóng theo dõi khi kiện còn trên mạng, không biết ai phải giao tiếp | Tách phê duyệt, bàn giao chặng và xác nhận nhận hoàn |
| Cộng COD kế hoạch hoặc bản tin gửi lại | Thu tiền ảo, lệch bảng kê và quy trách nhiệm sai | Gắn khoản thu với bằng chứng, mã nghiệp vụ và đúng kiện; đối chiếu riêng với nộp/chuyển |
| Dùng mọi dữ kiện cuối ngày để chê màn hình buổi sáng | Quy lỗi dù chứng từ lúc ấy chưa tới, hoặc che việc hệ thống đã chốt sớm | Tách báo cáo biết-tại-mốc và bản tái dựng hồi cứu |
| Kết luận “do đồng bộ chậm” cho mọi sai lệch | Bỏ sót quy tắc tổng hợp sai, phạm vi POD sai hoặc nhầm nghiệp vụ tiền | Phân loại từng dòng sai theo nguồn, kiểm tra, tổng hợp và xuất bản rồi giao đúng người xử lý |

## Bài thực hành

Các bài dưới đây độc lập với nhau và với biến thể ở mục 6. Không cộng các số tiền hay số lần giao giữa các bài. Mỗi đề cung cấp đủ quy tắc để giải; nếu một điều kiện không được nêu, ghi giới hạn kết luận thay vì tự thêm chính sách.

### Bài 1. Dựng hai bản kết quả cho một POD tới muộn

Vận đơn `V-11` chỉ có kiện `P-11`, COD 200.000 đồng. Quy tắc: chỉ chấp nhận kết quả giao khi POD đạt kiểm; bản tin chờ kiểm không làm phát sinh kết quả thành công đã xác nhận.

- Kho phát nhận giữ P-11 lúc 08:00, chứng từ được chấp nhận 08:05.
- Người giao nhận P-11 lúc 09:00, máy chủ nhận và chấp nhận 09:02.
- POD báo giao và thực thu 200.000 lúc 10:00; tiếp nhận 12:00, chấp nhận 12:15.
- Kênh đã công bố “giao thành công” lúc 12:01 từ bản tin vừa tiếp nhận.

**Yêu cầu:** Lập kết quả đủ căn cứ tại 11:00 và 12:05; lập bản tái dựng lúc 12:20 cho sự việc 10:00. Xác định nhãn 12:01 sai ở điều kiện nào, không đổi thời điểm giao thành 12:15.

### Bài 2. Một vận đơn, hai kết quả và một bản gửi lại

Vận đơn `V-22` gồm `P-A` COD 120.000 và `P-B` COD 180.000. Cho phép giao từng kiện; tiền chỉ thu cho kiện được nhận. Lần `L-1` có cả hai kiện.

- Kết quả P-A được chấp nhận: khách nhận và thu 120.000.
- Kết quả P-B được chấp nhận: khách vắng, không thu; kiện vẫn do người giao giữ theo biên bản.
- Sự kiện kết quả P-A gửi lại cùng mã và cùng nội dung.
- Màn hình vận đơn hiển thị “giao đủ, đã thu 420.000” vì cộng hai bản thu A và COD kế hoạch B.

**Yêu cầu:** Lập bảng kết quả từng kiện, số lượt thực hiện, tổng thực thu và phần việc còn mở. Nêu ba tiêu chí để sửa màn hình mà không tạo thêm lần giao hoặc POD B.

### Bài 3. Phân biệt sửa trạng thái hoàn và xử lý thiếu nộp

Đơn `D-33` có hai kiện. X giao thành công, thực thu đã chấp nhận 500.000. Y bị từ chối, chưa thu COD kế hoạch 400.000. Chủ hàng duyệt hoàn Y lúc 14:00; nhà thầu nhận chặng hoàn lúc 16:00, xác nhận được chấp nhận 16:05. Chưa có chứng từ chủ hàng nhận Y.

Quỹ nhận tiền của X là 490.000, biên nhận được chấp nhận 17:00. Màn hình 17:05 ghi “đã hoàn toàn bộ đơn; đã chuyển chủ hàng 900.000”. Không có dữ kiện chuyển trả.

**Yêu cầu:** Viết phiếu sai lệch tối đa một trang: phạm vi các nhãn sai, kết quả đúng về hàng, tiền, hồ sơ cần giữ và người phải xác minh tiếp. Tách điều kiện đóng lỗi nhãn với điều kiện đóng chênh lệch nộp tiền.

### Bài 4. Ảnh chụp thiếu nhật ký xuất bản và sự kiện xung đột

Vận đơn `V-44` gồm `P-1` COD 220.000 đồng và `P-2` COD 80.000 đồng; cho phép giao từng kiện. Mọi giờ dưới đây cùng ngày và UTC+07:00. Quy tắc giả định: chỉ áp kết quả qua cổng kiểm; bản cùng mã nhưng khác nội dung phải mở xung đột. Kết luận đã chấp nhận trước đó không bị xóa âm thầm, nhưng phải ghi rõ đang xem xét; chỉ đóng xung đột sau quyết định có thẩm quyền.

- Sự kiện `E-44` và POD xác nhận P-1 giao 14:00, thực thu 220.000; tiếp nhận 14:10, chấp nhận 14:20.
- P-2 giao thất bại do người nhận vắng, không thu; kết quả được chấp nhận 14:25, người giao tiếp tục giữ P-2.
- Lúc 14:30, nguồn gửi lại mã E-44 nhưng ghi thực thu 240.000; hồ sơ xung đột mở 14:35, chưa chấp nhận bản này. Không có bằng chứng cho khoản thu mới.
- Khách gửi ảnh chụp V-44 “giao đủ, đã thu 300.000” lúc 15:10. Chưa lấy được nhật ký xuất bản; không biết lúc đầu nhãn này xuất hiện hoặc những ai đã xem.
- Người có thẩm quyền xác minh POD và chứng từ thu, quyết định giữ 220.000 và bác bản 240.000 lúc 16:05. Quyết định này được lưu cùng hai bản nguồn. Bản sửa hiển thị được xuất bản có nhật ký lúc 16:10; chưa có biên nhận nộp quỹ hay chuyển trả chủ hàng.

**Yêu cầu:** Lập bảng kết quả tại 15:15 và 16:15, ghi riêng kết quả hàng, tiền, xung đột và mức chứng minh lịch sử hiển thị. Viết ba tiêu chí nghiệm thu cho bản sửa và một câu kết luận tuyệt đối không được đưa ra từ ảnh chụp. Không cộng các bản cùng mã hay dùng quyết định 16:05 để coi xung đột đã đóng ở 15:15.

<details>
<summary>Đáp án gợi ý cho Bài thực hành 1–4</summary>

1. **Bài 1:** Tại 11:00, căn cứ đã chấp nhận gần nhất cho biết người giao nhận giữ P-11 từ 09:00; chưa có POD để kết luận giao thành công hoặc thực thu. Đây là giới hạn hồ sơ, không khẳng định P-11 thực tế chưa được giao. Tại 12:05, đã có báo giao chờ kiểm, chưa áp thành công. Bản tái dựng lập lúc 12:20 dùng POD đã qua cổng 12:15 để xác nhận giao lúc 10:00 và một khoản thu 200.000. Nhãn 12:01 bỏ qua điều kiện kiểm; không có căn cứ đổi giờ giao thật thành 12:15 hoặc kết luận giao trễ chỉ vì đồng bộ muộn.

2. **Bài 2:** P-A đã giao, thực thu 120.000; P-B chưa giao, không thu và vẫn thuộc phạm vi nhận giữ của người giao theo chứng từ. Có đúng một lần L-1, hai chi tiết, một POD thành công và một khoản thu A. Vận đơn giao một phần, thực thu 120.000; 180.000 của B là kế hoạch chưa thu. Ba tiêu chí sửa: (a) gửi lại cùng E của A không tăng tiền, POD hoặc lượt; (b) nhãn tổng giữ B chưa giao và không báo giao đủ; (c) bản sửa truy được tới quyết định và bằng chứng từng kiện, không tạo POD B. Chính sách bước tiếp của B chưa được nêu nên không tự chọn giao lại hoặc hoàn.

   | Kiện | Kết quả đã xác nhận | COD thực thu | Phần việc còn mở |
   |---|---|---:|---|
   | P-A | Giao thành công trong L-1 | 120.000 | Đối chiếu nộp/chuyển khi có chứng từ |
   | P-B | Không giao được trong cùng L-1 | 0 | Người giao còn giữ, chờ bước tiếp theo được chấp thuận |

3. **Bài 3:** Phiếu sai lệch phải tách ít nhất hai nhóm:

   | Phạm vi | Kết luận đúng tại 17:05 | Căn cứ và phần việc tiếp |
   |---|---|---|
   | Hàng | X đã giao; Y đang trên chặng hoàn, chưa được nhận hoàn; đơn có kết quả hỗn hợp | Giữ POD X, quyết định hoàn Y, biên bản nhà thầu nhận; vận hành theo dõi xác nhận nhận hoàn |
   | COD | Thực thu 500.000; quỹ nhận 490.000; thiếu nộp 10.000; chưa chứng minh chuyển trả | Giữ chứng từ thu/nộp, giao bộ phận đối soát xử lý chênh; COD 400.000 của Y chưa thu không phải tiền thất thoát |
   | Hiển thị | Hai nhãn “hoàn toàn bộ” và “chuyển 900.000” đều vượt bằng chứng | Chủ quy tắc cùng vận hành/đối soát xác nhận, công bố sửa có liên kết và đọc lại các kênh liên quan |

   Hồ sơ nhãn đóng khi bản sửa đúng đã được kiểm cùng lịch sử công bố; hồ sơ thiếu nộp chỉ đóng sau khi khoản 10.000 được xử lý và có căn cứ theo quy tắc. Không xóa biên nhận 490.000 hoặc tạo giả chứng từ nhận hoàn/chuyển trả để đóng phiếu.

4. **Bài 4:** Hai mốc cho cùng kết quả hàng nhưng khác tình trạng xung đột và mức chứng minh bản sửa:

   | Mốc chốt | Hàng | Tiền và xung đột | Lịch sử hiển thị |
   |---|---|---|---|
   | 15:15 | P-1 có kết quả giao được chấp nhận; P-2 chưa giao, người giao còn giữ; không phải giao đủ | Khoản 220.000 đã chấp nhận đang bị xem xét do bản 240.000; chưa xác nhận tiền tăng và không cộng thành 460.000; chưa có bằng chứng nộp/chuyển | Chỉ chứng minh đã quan sát nhãn sai lúc 15:10; không biết thời điểm xuất bản lần đầu hoặc tập người xem |
   | 16:15 | Giữ kết quả từng kiện và vận đơn giao một phần | Quyết định 16:05 xác nhận một khoản 220.000, bác bản 240.000, đóng xung đột theo phạm vi đó; nộp/chuyển vẫn chưa có chứng từ | Bản sửa có bằng chứng xuất bản 16:10; ảnh cũ vẫn được giữ, không đổi nó thành chưa từng có |

   Ba tiêu chí: (a) bản sửa không tạo thêm lượt/POD/khoản thu từ E-44 gửi lại; (b) nhãn tổng giữ P-2 chưa giao, tiền 220.000 không bị trình bày là đã nộp hoặc đã chuyển; (c) quyết định, hai bản nguồn, ảnh cũ và nhật ký xuất bản 16:10 có liên kết, không hồi tố thời điểm đóng xung đột. Không được kết luận “mọi khách đã thấy nhãn này từ 14:30” vì ảnh chụp không chứng minh thời điểm xuất bản hay phạm vi người xem.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao nhật ký máy chủ nhận bản tin không đủ để dựng thứ tự hàng di chuyển?
2. Ảnh chụp trạng thái có thể chứng minh và không chứng minh những điều gì?
3. Hai câu hỏi “hệ thống đủ căn cứ tại T” và “sau xác minh hàng thực tế thế nào tại T” khác nhau ở tập dữ liệu nào?
4. Khi chỉ A của vận đơn A/B có POD đạt kiểm, có thể chốt toàn bộ vận đơn hoặc tiền của B không?
5. Vì sao nộp bổ sung thiếu COD không tự khắc phục nhãn nhận hoàn sai?
6. Nguồn báo một sự việc đúng nhưng nhãn sai nghĩa thì có cần hủy sự việc gốc không?

<details>
<summary>Đáp án gợi ý cho Câu hỏi tự kiểm tra 1–6</summary>

1. Nhật ký tiếp nhận thể hiện thứ tự thông tin tới, có thể đảo do mất mạng hoặc gửi lại. Cần đối chiếu thời điểm phát sinh, phạm vi và chứng từ được chấp nhận; bản đến sau không tự trở thành vị trí hiện tại.
2. Ảnh có nguồn và bối cảnh xác minh được giúp chứng minh nhãn đã được quan sát lúc chụp cho đối tượng/người xem đó. Nó không tự chứng minh hàng đã giao, lúc nhãn xuất bản lần đầu hay mọi người đều nhìn thấy; các kết luận này cần bằng chứng khác.
3. Câu thứ nhất chỉ dùng quyết định đã chấp nhận không sau T, kèm bản chờ kiểm riêng. Câu thứ hai có thể dùng chứng từ tới muộn đã xác minh để tái dựng sự việc tại T, phải ghi là hồi cứu và không thay thế bản báo cáo biết-tại-mốc.
4. Không. POD A chỉ xác nhận đúng phần hàng của A; phải tổng hợp A/B theo quy tắc. B chưa có bằng chứng giao/thu không được tự thành công hoặc phát sinh tiền thực thu.
5. Nộp tiền xử lý nghĩa vụ tài chính; nhận hoàn là kết quả bàn giao hàng có chứng từ riêng. Đủ tiền không chứng minh chủ hàng đã nhận kiện, và sửa nhãn hoàn không xóa chênh lệch tiền.
6. Không hủy chỉ để sửa cách diễn đạt. Giữ sự việc hợp lệ, sửa quy tắc áp dụng hoặc nhãn có dấu vết. Nếu chính căn cứ sai, phải có quyết định sửa căn cứ và đánh giá các kết luận phụ thuộc theo đúng thẩm quyền.

</details>

## Checklist nghiệm thu

- [ ] Mỗi kết luận ghi đúng đơn, vận đơn, kiện hoặc lần giao và tập hàng được tổng hợp.
- [ ] Bản đối chiếu nêu rõ mốc chốt, múi giờ và câu hỏi biết-tại-mốc hay hồi cứu.
- [ ] Các thời điểm phát sinh, tiếp nhận, chấp nhận và xuất bản không bị tráo nghĩa.
- [ ] POD, bàn giao và nhận hoàn truy được tới đúng phần hàng cùng điều kiện kiểm.
- [ ] Bản gửi lại không tăng số lần giao, khoản thu hoặc số kiện hoàn tất.
- [ ] Xung đột cùng mã khác nội dung có hồ sơ và người xử lý, không chọn bản mới nhất tự động.
- [ ] Nhãn tổng không che phần giao thất bại, chờ xác minh hoặc đang hoàn.
- [ ] COD kế hoạch, thực thu, nộp quỹ và chuyển trả được ghi riêng với số liệu có căn cứ.
- [ ] Bản sửa giữ lịch sử cũ, quyết định và phạm vi báo cáo/kênh cần đọc lại.
- [ ] Điều kiện đóng lỗi hiển thị, ngoại lệ hàng và chênh tiền được kiểm riêng.

## 8. Ghi nhớ khi nộp kết quả thực hành

Một bản đối chiếu đạt yêu cầu không chỉ đưa ra “trạng thái cuối đúng”. Nó giải thích được **hàng đã đi thế nào**, **hệ thống biết gì tại từng mốc**, **đã công bố điều gì** và **bằng chứng nào cho phép sửa kết luận**. Cần chỉ ra phần chưa rõ cùng người phải xử lý, không lấp khoảng trống bằng một nhãn thuận tiện.

Hãy kiểm bốn phép tách trước khi chốt: đối tượng riêng, thời gian riêng, phạm vi bằng chứng riêng và dòng tiền riêng. Nếu giữ được chúng, dữ kiện quét trùng, tới muộn hoặc ngoại tuyến vẫn có thể được tiếp nhận mà không làm tăng số lần giao, tạo tiền ảo hoặc đóng sớm trách nhiệm đối với kiện còn nằm trên mạng.

## Tài liệu tham khảo

- [GS1 — EPCIS Standard 2.0.1](https://ref.gs1.org/standards/epcis/2.0.1/): tra định nghĩa thời điểm sự kiện, thời điểm lưu, truy vấn và cơ chế khai báo lỗi; dùng để đối chiếu ý nghĩa trường khi trao đổi sự kiện, không áp nguyên schema vào tình huống giả định.
- [GS1 — EPCIS and CBV Linked Data Model: ObjectEvent](https://ref.gs1.org/epcis/ObjectEvent): tra phạm vi đối tượng, địa điểm, giao dịch liên quan và khai báo lỗi trong một mô hình sự kiện chính thức; không suy một bản quét tự đủ chứng minh nhận giữ hoặc COD.
- [UNECE — White Paper on Integrated Track and Trace for Multimodal Transportation](https://unece.org/trade/publications/white-paper-integrated-track-and-trace-multimodal-transportation-ecetrade466): tham khảo bài toán liên kết thông tin theo dõi xuyên các mắt xích và hệ thống định danh; các quy tắc giao/hoàn và tiền của bài là cấu hình học tập riêng.
