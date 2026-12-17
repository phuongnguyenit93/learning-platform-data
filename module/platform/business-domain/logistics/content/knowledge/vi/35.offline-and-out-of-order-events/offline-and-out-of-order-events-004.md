# Quét nhận hàng cũ đến sau sự kiện chuyển hoàn

> **Trọng tâm bài học:** Phân tích bản quét nhận hàng được tạo khi mất mạng nhưng đến hệ thống sau quyết định chuyển hoàn, để bổ sung đúng lịch sử bàn giao mà không đưa kiện trở lại luồng giao. **Nguyên tắc cốt lõi:** Bằng chứng nhận hàng chỉ có hiệu lực trong đúng kiện, chu kỳ và khoảng trách nhiệm mà nó xác lập; thời điểm trung tâm nhận bản tin không phải căn cứ tự hủy một quyết định hoàn hợp lệ.

## Mục tiêu học tập

- Phân biệt thời điểm bàn giao, thời điểm trung tâm nhận bản quét và mốc có hiệu lực của quyết định hoàn trong một chuỗi sự kiện cụ thể.
- Xác định phạm vi cập nhật theo kiện, vận đơn, đơn hàng và lần giao khi một đơn cho phép giao một phần.
- Thiết kế bảng quyết định phân loại bản nhận đến muộn thành hợp lệ, trùng, chờ xác minh hoặc không được áp dụng.
- Xác định bên giữ hàng hiện tại và khoảng trách nhiệm quá khứ từ các bàn giao đã được xác nhận.
- Viết tiêu chí nghiệm thu bảo toàn luồng hoàn, kết quả giao và COD khi có quét trùng, thiếu bằng chứng hoặc các sự kiện được tiếp nhận theo thứ tự khác nhau.

## 1. Vấn đề nghiệp vụ cần giải quyết

Một kiện đã được quyết định chuyển hoàn trên hệ thống. Sau đó, thiết bị tại trạm giao có mạng trở lại và gửi lên một bản quét nhận hàng được lập trước quyết định chuyển hoàn. Nếu màn hình lấy trạng thái của bản tin đến cuối cùng, kiện có thể quay lại trạng thái “Đã nhận tại trạm”, xuất hiện trong danh sách đi giao và mất dấu công việc hoàn hàng đang thực hiện.

Sai sót nằm ở cách diễn giải bản quét, không nhất thiết ở thao tác của nhân viên. Nhân viên có thể đã nhận đúng kiện, vào đúng thời điểm, nhưng thông tin đến hệ thống muộn do mất kết nối thông thường.

Bài học tập trung vào câu hỏi: **một sự kiện nhận hàng có giá trị chứng minh quá khứ đến muộn thì được bổ sung những gì, và tuyệt đối không được tự thay đổi những gì?** Người phân tích nghiệp vụ cần xác định được:

- Đúng đối tượng bị ảnh hưởng: kiện nào, vận đơn nào, lần giao nào và chu kỳ xử lý nào.
- Ý nghĩa của sự kiện “chuyển hoàn” trong quy trình cụ thể.
- Điều kiện để công nhận bản quét cũ là bằng chứng nhận hàng.
- Cách bổ sung lịch sử bàn giao mà không đảo ngược quyết định chuyển hoàn.
- Các tác động đến phân công, vị trí hàng, trách nhiệm giữ hàng, COD và thông tin gửi khách.

Phạm vi là hàng hóa thông thường, mất mạng ngoài ý muốn và kiểm tra nghiệp vụ phòng ngừa sai trạng thái. Không cần đi sâu vào giải pháp truyền tin hay thiết kế hạ tầng.

## 2. Chốt đúng đối tượng và nghĩa của trạng thái

### 2.1. Bốn đối tượng không được gộp làm một

| Đối tượng | Nội dung cần quản lý | Bản quét nhận cũ được phép nói lên điều gì? |
|---|---|---|
| Đơn hàng | Nhu cầu giao hàng, các dòng hàng, điều kiện giao một phần | Chỉ tác động tổng hợp theo kết quả từng kiện; không mặc nhiên thay trạng thái cả đơn |
| Kiện hàng | Đơn vị vật lý được quét và bàn giao | Kiện cụ thể đã được một bên nhận tại một điểm trong hành trình |
| Vận đơn | Hồ sơ vận chuyển và phạm vi các kiện được liên kết | Ghi nhận diễn biến của đúng kiện thuộc vận đơn tại chu kỳ liên quan |
| Lần giao | Một lần nhân viên thực hiện giao tới người nhận | Bản quét nhận tại trạm không tự tạo lần giao mới hoặc sửa kết quả lần giao đã kết thúc |

Một số mô hình gắn một vận đơn với một kiện; mô hình khác cho phép nhiều kiện thuộc cùng vận đơn. BA phải ghi rõ mô hình của đơn vị vận hành, không suy phạm vi cập nhật từ tên trường “mã vận đơn”. Trong ví dụ của bài, một vận đơn có hai kiện và cho phép giao một phần.

Ngoài mã kiện, cần biết **chu kỳ xử lý**. Một kiện có thể từng được giao, chuyển hoàn rồi được tiếp nhận cho một yêu cầu giao mới. Sự kiện của chu kỳ cũ không được tác động vào lần giao mới chỉ vì mã in trên kiện vẫn giống nhau.

### 2.2. “Chuyển hoàn” phải được định nghĩa trước khi viết quy tắc

Tên hiển thị “Chuyển hoàn” có thể đang chỉ một trong các mốc khác nhau:

1. Đề nghị hoàn đang chờ duyệt.
2. Quyết định hoàn đã có hiệu lực, kiện chờ xuất theo luồng hoàn.
3. Kiện đã xuất khỏi trạm, đang vận chuyển về nơi trả.
4. Kiện đã được bên gửi nhận lại.

Trong tình huống chính của bài, **sự kiện chuyển hoàn là quyết định hoàn đã được người có thẩm quyền xác nhận**, có hiệu lực đối với kiện được chỉ định. Kiện chưa được coi là đã rời trạm hay đã trả cho người gửi. Các nhãn sử dụng là:

- `CHUYỂN_HOÀN_CHỜ_XUẤT`: quyết định hoàn có hiệu lực, đang chuẩn bị xuất.
- `ĐANG_VẬN_CHUYỂN_HOÀN`: đã có bằng chứng xuất theo luồng hoàn.
- `ĐÃ_TRẢ_NGƯỜI_GỬI`: đã có bằng chứng bàn giao trả hợp lệ.

Bản quét đang xem xét là **nhận kiện từ nhân viên giao về trạm sau một lần giao không thành công**. Nó khác với bản quét nhận kiện hoàn tại một kho đích sau khi kiện đã đi trên tuyến hoàn. Hai sự kiện có thể cùng mang chữ “nhận”, nhưng khác bên giao, bên nhận và chặng vận chuyển.

## 3. Sản phẩm mẫu: kiện nhận tại trạm khi thiết bị mất mạng

Dữ liệu sau là ví dụ giả định phục vụ học tập. Tất cả thời điểm thuộc cùng một ngày, theo giờ địa phương UTC+7.

### 3.1. Bối cảnh và chứng từ

- Đơn `DH-431` gồm hai kiện `K-431-01` và `K-431-02`, cùng vận đơn `VD-431`.
- Đơn cho phép giao một phần. Theo thỏa thuận giao nhận, COD được phân bổ cố định: kiện 01 là 600.000 đồng, kiện 02 là 400.000 đồng; tổng là 1.000.000 đồng.
- Kiện 01 đã giao thành công, có bằng chứng giao hàng và ghi nhận thu 600.000 đồng. Tình trạng nhân viên đã nộp tiền hay chưa được theo dõi riêng trong bảng kê COD.
- Kiện 02 có lần giao `LG-02` không thành công lúc 08:35; không thu tiền. Nhân viên mang kiện về trạm `TG-A`.
- Phiếu bàn giao `BG-52`, dòng `BG-52-02`, xác định kiện 02 được nhân viên trạm nhận từ nhân viên giao. Phiếu có xác nhận hai bên theo quy trình của đơn vị.
- Thiết bị nhận hàng ở trạm đang mất mạng. Bản quét nhận được lưu chờ gửi, không phải một lần nhận vật lý mới khi mạng phục hồi.

### 3.2. Hai dòng thời gian

| Thời điểm nghiệp vụ | Sự kiện thực tế | Khi hệ thống trung tâm nhận được | Ý nghĩa |
|---|---|---|---|
| 08:35 | `LG-02` kết thúc không thành công | 08:36 | Kiện 02 chưa giao được, chưa phát sinh tiền thu |
| 09:00 | Trạm nhận kiện 02 theo dòng `BG-52-02` | 09:42 | Đây là sự kiện nhận cũ, đến muộn |
| 09:20 | Điều phối có thẩm quyền duyệt quyết định hoàn `QH-17` cho kiện 02 | 09:20 | Kiện 02 chuyển sang luồng hoàn, chờ xuất |
| 09:42 | Thiết bị gửi bản quét nhận của mốc 09:00 | 09:42 | Hệ thống biết thêm về một việc đã xảy ra, không phải kiện vừa quay lại luồng giao |

Giả định quyết định `QH-17` đã hợp lệ theo điều kiện duyệt hoàn của đơn vị; không lấy riêng bản quét gửi muộn làm căn cứ phủ định quyết định này. Nếu một đơn vị bắt buộc phải có xác nhận nhận hàng trung tâm trước khi duyệt hoàn, BA phải nêu rõ cách quyết định đang chờ xác minh hoặc cách xác nhận bằng chứng thay thế được phê duyệt. Không dùng bài học này để mặc nhiên bỏ qua điều kiện duyệt hoàn.

**Kết quả cần có sau 09:42:**

- Lịch sử bổ sung “Trạm TG-A nhận kiện lúc 09:00; đồng bộ lúc 09:42”.
- Kiện 02 vẫn là `CHUYỂN_HOÀN_CHỜ_XUẤT`, gắn với `QH-17`.
- Nếu chưa có bàn giao vật lý mới hơn và phiếu `BG-52-02` hợp lệ, trạm được xác định là bên giữ kiện từ 09:00.
- Lần giao `LG-02` vẫn không thành công, không được mở lại.
- Kiện 01 vẫn giao thành công. Không xóa bằng chứng giao hàng hay thay đổi số tiền đã thu của kiện 01.
- Không tạo yêu cầu giao lại kiện 02, không gửi thông báo “đang chuẩn bị giao” từ bản quét cũ.

### 3.3. Sản phẩm đầu ra hoàn chỉnh cho hồ sơ xử lý

Bảng sau là mẫu kết luận nghiệp vụ sau khi công nhận bản nhận lúc 09:42. Giả định bằng chứng nhận đủ theo quy trình và chưa có bàn giao vật lý nào sau 09:00. Đây là đầu ra để đối chiếu màn hình, danh sách công việc và bảng kê, không chỉ là thông báo đã nhận dữ liệu.

| Thành phần đầu ra | Giá trị hoặc hành động được chấp nhận |
|---|---|
| Phạm vi | Đơn `DH-431`, vận đơn `VD-431`, chỉ kiện `K-431-02` trong chu kỳ đang xét; liên kết lần giao `LG-02` và dòng `BG-52-02` |
| Kết luận bản nhận | Hợp lệ, bổ sung lịch sử; giữ luồng hoàn. Lưu căn cứ là dòng bàn giao có xác nhận hai bên |
| Lịch sử | Một mốc trạm TG-A nhận từ nhân viên giao lúc 09:00 UTC+7; ghi riêng trung tâm nhận dữ liệu lúc 09:42 UTC+7; liên kết `BG-52-02` |
| Trạng thái kiện 02 | `CHUYỂN_HOÀN_CHỜ_XUẤT`, theo `QH-17` có hiệu lực 09:20; chưa có bằng chứng xuất hay trả người gửi |
| Trách nhiệm giữ hàng | TG-A từ 09:00; chưa chốt thời điểm kết thúc. Không suy ra vị trí ô kệ khi chưa có xác nhận đưa lên kệ |
| Công việc và bảng kê | Giữ công việc chờ xuất hoàn; không phát sinh phân công giao lại, lần giao mới hoặc dòng nhận thứ hai |
| Phần đã giao | Kiện 01 vẫn giao thành công, giữ bằng chứng giao hàng; `LG-02` vẫn không thành công |
| COD | Kiện 01 đã thu 600.000 đồng, tình trạng nộp theo bảng kê riêng; kiện 02 đã thu 0 đồng. Bản nhận không tạo hoặc xóa giao dịch tiền |
| Tổng hợp và thông báo | Đơn thể hiện đã giao một phần, phần kiện 02 đang hoàn; tra được từng kiện. Bổ sung mốc lịch sử nhưng không gửi thông báo sắp giao |
| Dấu vết xử lý | Ghi lý do giữ quyết định hoàn, tham chiếu chứng từ và kết quả xử lý; nếu thiết bị gửi lại cùng nghiệp vụ thì liên kết kết quả này, không thực hiện lại tác động |

### 3.4. Vì sao chọn thiết kế này và nhánh ngoại lệ

1. **Giữ hai thời điểm với hai ý nghĩa:** mốc 09:00 phục vụ chuỗi bàn giao, còn mốc 09:42 giải thích khi trung tâm biết thông tin. Không thay mốc chờ xuất hoàn 09:20 bằng giờ đồng bộ, vì làm vậy che mất thời gian chờ xử lý thực tế.
2. **Tách luồng công việc khỏi trách nhiệm giữ hàng:** bằng chứng nhận xác định TG-A đã nhận kiện, không chứng minh điều phối đã hủy `QH-17`. Nhờ đó trạm có thể chịu trách nhiệm hàng đang chờ hoàn mà không phát sinh lệnh đi giao trái ngược.
3. **Giới hạn theo kiện và nghiệp vụ:** liên kết `BG-52-02` giúp nhận diện cùng một lần nhận khi thiết bị gửi lại; cập nhật riêng kiện 02 bảo vệ kết quả giao và COD của kiện 01 trong đơn giao một phần.
4. **Không suy giao dịch tiền từ chuyển động hàng:** nhận hàng vật lý không chứng minh đã thu hoặc nộp tiền. Mọi lệch COD được chuyển đối soát với chứng từ tiền riêng, không tự bù từ bản nhận.

**Nhánh biên độc lập:** nếu đã có bàn giao xuất hoàn hợp lệ lúc 09:30 theo `BK-H-08`, đầu ra thay đổi ở phần hiện tại: kiện 02 là `ĐANG_VẬN_CHUYỂN_HOÀN`, bên giữ hàng là đơn vị tuyến hoàn. Bản nhận cũ chỉ bổ sung khoảng TG-A giữ hàng từ 09:00 đến 09:30, không cộng lại tồn trạm; các kết quả giao và COD vẫn giữ nguyên. Nếu dòng bàn giao nhận chưa đủ bằng chứng, không áp dụng đầu ra “hợp lệ” ở trên: lưu chờ xác minh, giữ quyết định hoàn đang hiệu lực và giao phụ trách trạm đối chiếu trước khi xác nhận trách nhiệm.

## 4. Tách trạng thái xử lý khỏi lịch sử và trách nhiệm giữ hàng

### 4.1. Không dùng một nhãn để trả lời mọi câu hỏi

Để đặc tả đúng, nên tách các thông tin nghiệp vụ sau, dù giao diện cuối cùng có thể gộp chúng thành vài dòng:

| Nhóm thông tin | Câu hỏi được trả lời | Giá trị sau xử lý tình huống chính |
|---|---|---|
| Luồng xử lý | Kiện đang được xử lý để giao hay để hoàn? | Luồng hoàn theo quyết định `QH-17` |
| Mốc công việc hiện tại | Đã hoàn thành bước nào, đang chờ bước nào? | Đã quyết định hoàn, đang chờ xuất |
| Vị trí được xác nhận gần nhất | Chứng từ nào xác nhận kiện đã ở đâu? | Có xác nhận nhận tại TG-A lúc 09:00 |
| Bên giữ hàng | Ai nhận trách nhiệm giữ kiện ở khoảng thời gian nào? | TG-A từ 09:00 nếu chưa có bàn giao hợp lệ tiếp theo |
| Lần giao | Kết quả lần giao tới người nhận là gì? | `LG-02` không thành công |
| Tiền thu hộ | Đã thu, phải nộp, đã nộp hoặc đang lệch bao nhiêu? | Kiện 02 chưa thu; khoản 600.000 đồng của kiện 01 tiếp tục đối soát riêng |

Trong ví dụ, việc cập nhật trách nhiệm giữ hàng không kéo theo việc đổi luồng xử lý. Ngược lại, quyết định hoàn không đủ chứng minh hàng đã lên xe hoặc đã trả cho người gửi.

### 4.2. Bốn mức xử lý một bản quét

Cần phân biệt rõ:

1. **Ghi nhận đã nhận bản tin:** hệ thống lưu được bản quét cùng nguồn gửi và thời điểm nhận. Chưa kết luận đó là bằng chứng nghiệp vụ hợp lệ.
2. **Công nhận bằng chứng nhận hàng:** xác minh đúng kiện, đúng dòng bàn giao, đúng vai trò và phù hợp chuỗi di chuyển.
3. **Bổ sung diễn biến quá khứ:** chèn mốc nhận tại 09:00, ghi rõ đến muộn lúc 09:42, liên kết chứng từ liên quan.
4. **Áp dụng lên dữ liệu hiện tại:** chỉ cập nhật phần thông tin mà bằng chứng đó thực sự xác lập, không tự ghi đè mọi trạng thái của kiện.

Một bản quét có thể qua bước 1 nhưng đang chờ bước 2. Một bản quét hợp lệ có thể được bổ sung vào lịch sử nhưng không thay trạng thái xử lý hiện tại. BA nên đặt tên kết quả rõ, chẳng hạn “Hợp lệ, bổ sung lịch sử; giữ luồng hoàn”, thay cho thông báo chung “Đồng bộ thành công”.

## 5. Dữ liệu tối thiểu để ra quyết định

Không nhất thiết hiển thị mọi trường cho nhân viên. Tuy nhiên, hồ sơ xử lý cần đủ thông tin để xác định phạm vi, phát hiện gửi lại và giải thích quyết định.

| Nhóm dữ liệu | Trường hoặc bằng chứng cần có | Mục đích nghiệp vụ |
|---|---|---|
| Nhận diện bản quét | Mã sự kiện ổn định, nguồn thiết bị | Nhận biết cùng một bản quét được gửi lại do mất mạng |
| Nhận diện hàng | Mã kiện, liên kết vận đơn có hiệu lực, chu kỳ xử lý | Tránh cập nhật sang kiện hoặc hành trình khác |
| Ngữ nghĩa | Loại nhận, nhận từ ai, nhận tại đâu, thuộc chặng nào | Phân biệt nhận lại từ nhân viên giao với nhận hàng hoàn ở kho đích |
| Chứng từ | Phiếu bàn giao, dòng kiện, xác nhận bên giao và bên nhận theo quy trình | Công nhận việc chuyển trách nhiệm giữ hàng |
| Thời gian | Giờ thao tác được thiết bị ghi lại, giờ trung tâm nhận, múi giờ và độ tin cậy đã biết | Phân biệt xảy ra trước với đến hệ thống trước |
| Tham chiếu điều hành | Lần giao liên quan, quyết định hoàn đang hiệu lực, các bàn giao tiếp theo | Xác định tác động lên công việc hiện tại |
| Kết quả xử lý | Đã nhận, chờ xác minh, hợp lệ bổ sung lịch sử, trùng hoặc bị từ chối áp dụng; kèm lý do | Cho phép vận hành tra cứu, giải trình và xử lý ngoại lệ |

Giờ trên thiết bị là một dữ kiện cần kiểm tra, không phải kết luận cuối cùng về thứ tự thực tế. Phiếu bàn giao, xác nhận hai bên và các mốc di chuyển có thể giúp làm rõ thứ tự. Nếu giờ thao tác không đáng tin cậy và chưa có bằng chứng thay thế, đánh dấu thời điểm đang chờ xác minh; không tự gán mốc 09:00 là sự thật đã được xác nhận.

Việc thiếu mã sự kiện không tự động biến hai bản quét thành hai lần nhận khác nhau. Có thể nhận biết một nghiệp vụ đã có qua mã dòng bàn giao, kiện, bên giao nhận và chặng xử lý. Quy tắc này phải được thống nhất; chỉ so “cùng mã kiện trong vài phút” dễ nhầm với hai bàn giao vật lý khác nhau.

## 6. Quy tắc xử lý sự kiện đến muộn

### 6.1. Các quy tắc cốt lõi

| Mã | Quy tắc | Hệ quả khi áp dụng |
|---|---|---|
| QT-01 | Mọi tác động phải nằm trong đúng kiện và đúng chu kỳ xử lý được xác định | Không lan trạng thái sang kiện đã giao hoặc chu kỳ giao mới |
| QT-02 | Thứ tự nhận bản tin không quyết định thứ tự nghiệp vụ | Bản tin đến lúc 09:42 có thể bổ sung mốc 09:00 |
| QT-03 | Bản quét nhận cũ không có quyền hủy quyết định hoàn đã có hiệu lực | Giữ `QH-17` và công việc hoàn đang mở |
| QT-04 | Chỉ công nhận nhận hàng khi loại nhận, chủ thể và bằng chứng đủ theo quy trình | Thiếu xác nhận bàn giao thì chờ xác minh, chưa tự chuyển trách nhiệm |
| QT-05 | Lịch sử nhận hợp lệ được bổ sung nhưng phải ghi rõ thời điểm đồng bộ muộn | Nhìn thấy cả việc đã xảy ra lẫn lúc hệ thống biết việc đó |
| QT-06 | Trách nhiệm và vị trí hiện tại phải xét toàn bộ bàn giao hợp lệ về sau | Mốc nhận cũ không kéo kiện từ một bên giữ hàng mới hơn trở lại trạm |
| QT-07 | Cùng một nghiệp vụ nhận chỉ phát sinh hiệu lực một lần | Gửi lại không tăng số kiện nhận, tồn kho hay số lần bàn giao |
| QT-08 | Quét nhận không tự tạo lần giao, kết quả giao thành công hoặc giao dịch COD | Bảo toàn kết quả giao và số tiền đã có chứng từ riêng |
| QT-09 | Thay đổi hay hủy quyết định hoàn cần nghiệp vụ riêng được cấp có thẩm quyền xác nhận | Không suy ra “hủy hoàn” từ một bản quét thông thường |
| QT-10 | Mọi ngoại lệ cần chủ xử lý, lý do và bước tiếp theo | Không để kiện nằm vô thời hạn trong trạng thái “lỗi đồng bộ” |

Không nên xây dựng một dãy số trạng thái rồi quy định “luôn giữ số lớn nhất”. Đang giao, chờ giao lại và chuyển hoàn là các nhánh có điều kiện nghiệp vụ, không phải một thang tăng đơn giản. Việc điều chỉnh một quyết định hoàn hợp lệ, nếu được phép, phải đi qua nghiệp vụ điều chỉnh riêng.

### 6.2. Bảng quyết định theo bằng chứng

| Trường hợp | Lịch sử | Luồng xử lý và công việc | Vị trí, trách nhiệm |
|---|---|---|---|
| Bản quét cũ hợp lệ, xảy ra trước quyết định hoàn, chưa có bàn giao vật lý mới hơn | Bổ sung mốc nhận đã xác minh | Giữ luồng hoàn và chờ xuất | Xác nhận trạm nhận trách nhiệm từ mốc bàn giao |
| Bản quét cũ hợp lệ, nhưng đã có bằng chứng xuất hoàn mới hơn | Bổ sung mốc nhận vào trước mốc xuất | Giữ trạng thái đang vận chuyển hoàn | Bổ sung khoảng giữ hàng lịch sử; không đổi bên đang giữ kiện |
| Cùng bản quét hoặc cùng dòng bàn giao đã có hiệu lực | Gắn dấu đã xử lý hoặc liên kết với bản ghi gốc | Không tạo lại công việc | Không tăng tồn hay nhân đôi bàn giao |
| Đúng kiện nhưng thời gian, loại nhận hoặc chứng từ chưa đủ rõ | Lưu bản tin với nhãn chờ xác minh | Giữ trạng thái đã được xác nhận gần nhất; mở việc kiểm tra | Không tự chuyển trách nhiệm theo bản quét chưa xác minh |
| Bản quét thuộc chu kỳ cũ, trong khi kiện đã có chu kỳ mới | Liên kết về hồ sơ cũ nếu đủ căn cứ | Không áp dụng lên chu kỳ mới | Chỉ bổ sung lịch sử cũ nếu hợp lệ |
| Chứng từ cho thấy một lần nhận thực tế mới sau quyết định hoàn | Ghi nhận đúng sự kiện mới sau khi xác minh | Xử lý theo chặng hoàn tương ứng, không mặc định là bản quét cũ | Theo bàn giao thực tế mới, không theo tên quét chung |
| Mã kiện hoặc liên kết vận đơn không xác định được | Giữ hồ sơ ngoại lệ để tra cứu | Không cập nhật đối tượng được phỏng đoán | Không chuyển trách nhiệm hay cộng tồn |

Trường hợp hàng thực tế về trạm sau khi quyết định hoàn được duyệt có thể hoàn toàn hợp lý. Khi đó bản nhận là một bước mới trong luồng hoàn hoặc bước nhận hàng phục vụ hoàn, chứ không phải bằng chứng cho phép đưa kiện trở lại danh sách đi giao.

### 6.3. Trình tự nghiệp vụ đề xuất

```mermaid
flowchart TD
    A["Nhận bản quét khi có mạng trở lại"] --> B{"Xác định được kiện, chu kỳ và loại nhận?"}
    B -->|Không| X["Lưu ngoại lệ; chưa áp dụng vào đối tượng phỏng đoán"]
    B -->|Có| C{"Cùng bản quét hoặc nghiệp vụ đã có hiệu lực?"}
    C -->|Có| D["Liên kết kết quả gốc; không tăng tồn hay tạo việc"]
    C -->|Không| E["Đối chiếu phiếu bàn giao, hai bên và chuỗi di chuyển"]
    E --> F{"Bằng chứng đủ và phù hợp?"}
    F -->|Chưa đủ| G["Chờ xác minh; giao đầu mối xử lý; giữ dữ liệu đã xác nhận"]
    F -->|Có mâu thuẫn xác định| X
    F -->|Đủ| H["Bổ sung mốc nhận quá khứ và giờ trung tâm nhận riêng"]
    H --> I["Xét bàn giao hợp lệ về sau để xác định bên đang giữ hàng"]
    I --> J["Giữ quyết định hoàn; không mở lại lần giao hay sửa COD"]
    X --> K["Lưu kết luận, lý do và bước tiếp theo cho vận hành"]
    D --> K
    G --> K
    J --> K
```

Các quyết định trên phải còn đúng nếu quyết định hoàn và bản quét nhận được xử lý gần như đồng thời. Tiêu chí nghiệp vụ là không xuất hiện hai chỉ dẫn hành động trái ngược cho cùng kiện: vừa được đưa đi giao, vừa được phân vào danh sách xuất hoàn. BA cần ghi yêu cầu này như một kết quả có thể kiểm thử, không chỉ kiểm tra trạng thái của màn hình sau vài phút.

## 7. Tác động lên vận hành, tiền và thông tin khách hàng

### 7.1. Tại trạm và trên bảng kê hoàn

Sau khi bản quét cũ được công nhận:

- Nếu kiện đang chờ xuất hoàn, danh sách chờ hoàn vẫn còn kiện đó và tham chiếu đúng `QH-17`.
- Vị trí lưu trong trạm chỉ được thể hiện theo bằng chứng đã có. Bản quét ở cửa nhận không đủ để khẳng định kiện đã nằm tại một ô kệ hoàn cụ thể.
- Không tạo thêm một dòng kiện trên bảng kê xuất hoàn chỉ vì dữ liệu nhận đến muộn.
- Nếu kiện đã xuất theo bảng kê hoàn, bản quét nhận cũ có thể lấp khoảng thiếu của lịch sử nhận trước khi xuất. Nó không cộng kiện vào số hàng đang có tại trạm.
- Nếu dữ liệu trung tâm trước đó còn ghi nhân viên giao đang giữ kiện, hệ thống cần phân biệt “vừa biết thêm bàn giao cũ” với “nhân viên vừa trả kiện lúc 09:42”.

Việc đưa hàng từ khu nhận về khu chờ hoàn là thao tác kho riêng nếu quy trình yêu cầu xác nhận vị trí. Không báo đã hoàn tất thao tác này chỉ vì đã bổ sung được lịch sử nhận hàng.

### 7.2. Đối với đơn giao một phần

Trong ví dụ, kết quả tổng hợp sau đồng bộ vẫn là: kiện 01 đã giao; kiện 02 đang chuyển hoàn. Nếu hệ thống có nhãn cấp đơn, nhãn phải thể hiện được trạng thái giao một phần và phần đang hoàn theo bảng tổng hợp đã thống nhất.

Không thay toàn đơn thành “Đã nhận tại trạm”. Cũng không đổi toàn đơn thành “Đã hoàn tất hoàn” khi kiện 02 mới chờ xuất. Tổng hợp ở cấp vận đơn và cấp đơn phải giữ khả năng tra xuống kết quả từng kiện.

### 7.3. Đối với COD

Tại thời điểm đang xét:

| Khoản | Kiện 01 | Kiện 02 |
|---|---:|---:|
| COD được phân bổ theo thỏa thuận | 600.000 đồng | 400.000 đồng |
| Tiền đã ghi nhận thu từ người nhận | 600.000 đồng | 0 đồng |
| Căn cứ đang có | Bằng chứng giao hàng và ghi nhận thu | Lần giao không thành công, không thu |

Bản quét nhận hàng không được tạo thêm 400.000 đồng tiền đã thu cho kiện 02, không xóa khoản đã thu của kiện 01, và không đánh dấu 600.000 đồng đã được nhân viên nộp về quỹ. Việc nộp tiền cần bằng chứng và bảng kê COD riêng.

Nếu bảng kê COD lại ghi đã thu tiền của kiện 02, đó là lệch cần đối chiếu giữa kết quả giao, chứng từ thu và xác nhận thực tế. Không dùng bản quét nhận cũ để tự bù trừ, hoàn tiền hoặc đóng chênh lệch. Nghĩa vụ thu hay điều chỉnh khoản phải thu của phần hàng chuyển hoàn do quy tắc COD và quyết định nghiệp vụ liên quan quyết định, không phải do một bản quét đến muộn.

### 7.4. Thông báo và chỉ số vận hành

- Trang tra cứu có thể bổ sung mốc quá khứ đã được xác minh, nhưng trạng thái đầu trang vẫn thể hiện luồng hoàn hiện hành.
- Không phát thông báo “hàng đã đến trạm, sắp giao” nếu bản quét chỉ bổ sung quá khứ cho kiện đã chuyển hoàn.
- Không dời mốc bắt đầu chờ xuất hoàn từ 09:20 sang 09:42. Độ trễ đồng bộ không được che thời gian chờ xử lý thực tế.
- Báo cáo số kiện nhận vật lý ghi một nghiệp vụ nhận. Báo cáo sức khỏe đồng bộ có thể ghi một bản tin đến muộn; đây là hai chỉ số khác nhau.
- Nếu đo khoảng trễ 09:00 đến 09:42, cần nêu rằng giờ thao tác đã được xác minh. Không dùng số đo này cho đánh giá cá nhân khi nguồn thời gian đang có tranh chấp.

## 8. Xử lý ngoại lệ và phân công trách nhiệm

### 8.1. Thiếu chứng từ nhận

Nếu chỉ có bản quét thiết bị mà không tìm được dòng bàn giao cần thiết theo quy trình:

1. Lưu bản quét trong hồ sơ kiện dưới nhãn “Chờ xác minh nhận hàng”.
2. Giữ quyết định hoàn còn hiệu lực; không đổi thành hàng sẵn sàng đi giao.
3. Giao người phụ trách trạm đối chiếu phiếu bàn giao và kiểm tra hàng đang ở đâu.
4. Chỉ cập nhật bên giữ hàng sau khi có bằng chứng đủ theo thẩm quyền xác nhận.
5. Ghi kết luận, căn cứ và thời điểm xác minh; không thay âm thầm giờ cũ thành giờ mới.

Nếu xác minh cho thấy không tìm thấy kiện tại nơi dự kiến, mở quy trình truy tìm hoặc thiếu hàng tương ứng. Không dùng nhãn “đã đồng bộ” để kết luận kho đang giữ được hàng.

### 8.2. Giờ thiết bị không phù hợp chuỗi di chuyển

Một bản quét báo nhận tại TG-A sau mốc xuất hoàn, trong khi phiếu nhận và lời xác nhận hiện trường cho thấy hàng được nhận trước. BA cần quy định ai được xác nhận mốc nghiệp vụ, chứng từ nào được dùng và cách lưu cả giá trị gốc lẫn kết luận hiệu chỉnh.

Trong lúc chưa rõ, không sắp xếp lại toàn bộ lịch sử chỉ dựa vào giờ thiết bị. Có thể công nhận rằng đã có một bàn giao nhưng còn treo thời điểm hoặc thứ tự của nó, nếu quy trình cho phép kết luận từng phần. Màn hình phải nói rõ điều gì đã xác minh và điều gì chưa.

### 8.3. Xuất hiện yêu cầu giao lại sau khi chuyển hoàn

Khách đổi ý hoặc điều phối muốn giao lại phải đi qua nghiệp vụ riêng: kiểm tra quyền điều chỉnh, vị trí thực tế, chặng hoàn đã đi và khả năng thu hồi công việc hoàn. Bản quét nhận cũ chỉ là một dữ kiện của hồ sơ, không là sự đồng ý giao lại.

Nếu đơn vị cho phép hủy hoàn, cần có quyết định hủy hoàn riêng và quy tắc xử lý công việc đang chạy. Bài học này không quy định rằng mọi quyết định hoàn đều có thể hủy.

### 8.4. Bảng phân công tối thiểu

| Vấn đề | Đầu mối chủ trì | Cần làm rõ trước khi đóng |
|---|---|---|
| Thiếu hoặc sai dòng bàn giao | Phụ trách trạm, phối hợp nhân viên giao | Đúng kiện, đúng người giao nhận, tình trạng hàng và thời điểm bàn giao |
| Mâu thuẫn với quyết định hoàn | Điều phối có thẩm quyền | Quyết định nào còn hiệu lực, công việc nào cần tiếp tục |
| Chênh lệch COD | Bộ phận đối soát COD, phối hợp trạm và giao nhận | Đã thu bao nhiêu, căn cứ thu/nộp và nguyên nhân chênh lệch |
| Bản quét gửi nhiều lần | Bộ phận hỗ trợ vận hành hệ thống | Đã có đúng một hiệu lực nghiệp vụ và phản hồi đủ rõ cho thiết bị |
| Không khớp vị trí hoặc người giữ hàng | Điều phối và phụ trách điểm bàn giao liên quan | Bàn giao hợp lệ mới nhất, người chịu trách nhiệm xác minh và bước truy tìm nếu cần |

Thời hạn xử lý ngoại lệ và cơ chế nhắc việc phải theo cam kết vận hành của đơn vị. Khi chưa được cung cấp thời hạn, đặc tả cần ghi đây là tham số phải chốt, không tự đặt một con số áp dụng cho mọi tuyến.

## 9. Tiêu chí nghiệm thu theo kết quả nghiệp vụ

Các ca sau dùng dữ liệu ở mục 3, trừ phần thay đổi được nêu rõ. Mỗi ca kiểm tra cả kết quả hiển thị và tác động phát sinh, không chỉ kiểm tra rằng bản tin đã được nhận.

| Mã | Điều kiện và hành động | Kết quả bắt buộc |
|---|---|---|
| NT-01 | `QH-17` hiệu lực lúc 09:20; bản nhận hợp lệ của 09:00 đến lúc 09:42 | Lịch sử có mốc nhận 09:00 và giờ đồng bộ 09:42; kiện 02 vẫn chờ xuất hoàn; không có phân công giao lại |
| NT-02 | Thiết bị gửi lại đúng bản nhận sau khi đã xử lý thành công | Một lần nhận, một hiệu lực bàn giao; không tăng tồn và không thêm dòng bảng kê hoàn |
| NT-03 | Thiết bị tạo bản ghi khác mã nhưng cùng dòng `BG-52-02`, cùng kiện và cùng nghiệp vụ đã xác nhận | Hệ thống xác định cùng nghiệp vụ theo quy tắc đã chốt; không nhân đôi hiệu lực |
| NT-04 | Thiếu xác nhận nhận theo quy trình bàn giao | Bản quét chờ xác minh; quyết định hoàn được giữ; không tự đổi bên giữ hàng dựa trên bằng chứng thiếu |
| NT-05 | Bản nhận cũ đến sau bằng chứng xuất hoàn hợp lệ lúc 09:30 | Kiện vẫn đang vận chuyển hoàn, bên giữ hàng theo bàn giao mới nhất; trạm chỉ có khoảng trách nhiệm lịch sử từ 09:00 đến 09:30 |
| NT-06 | Kiện 01 đã giao thành công; chỉ kiện 02 có bản nhận cũ | Kết quả giao và COD 600.000 đồng của kiện 01 không bị thay đổi; trạng thái tổng hợp không đánh mất kết quả giao một phần |
| NT-07 | Bản nhận ghi chu kỳ cũ trong khi đã có chu kỳ mới | Không sửa trạng thái, phân công và tồn của chu kỳ mới; có kết quả xử lý rõ cho bản quét cũ |
| NT-08 | Dữ liệu ghi nhận hàng tại trạm nhưng thực chất là nhận trên chặng hoàn, sau quyết định hoàn | Phân loại theo đúng chặng và chứng từ; không đưa kiện sang luồng giao chỉ vì gặp loại “nhận hàng” |
| NT-09 | Quyết định hoàn và bản nhận được xử lý gần như đồng thời, theo hai thứ tự tiếp nhận khác nhau | Cùng kết quả nghiệp vụ cuối: đúng lịch sử nhận, đúng quyết định hoàn; không có lệnh đi giao mâu thuẫn với lệnh hoàn |
| NT-10 | Giờ thiết bị chưa đủ tin cậy, không có bằng chứng để khẳng định thứ tự | Hiển thị phần chưa xác minh, mở việc đối chiếu; không tự tạo kết luận nhận trước hoặc sau hoàn |
| NT-11 | Bảng kê COD có khoản thu của kiện 02 mâu thuẫn với hồ sơ lần giao không thành công | Tạo ngoại lệ đối soát; không tự tạo, xóa, bù trừ hoặc đánh dấu đã nộp tiền từ bản quét nhận |
| NT-12 | Trang tra cứu nhận mốc quá khứ bổ sung | Trạng thái hiện tại vẫn đúng luồng hoàn; không phát thông báo “sắp giao” từ mốc đến muộn |

Với NT-05, giả định bản xuất hoàn đã được công nhận hợp lệ theo quy trình và có bằng chứng bàn giao đủ, dù bản nhận đang đến muộn. Nếu quy trình không cho phép công nhận xuất khi thiếu mốc nhận, phải kiểm tra trạng thái chờ xác minh của bản xuất và cách giải quyết khoảng thiếu, thay vì coi bản xuất mặc nhiên hợp lệ.

Đối với yêu cầu không nhân đôi, cần quan sát cả số kiện trên báo cáo, số dòng bàn giao, danh sách công việc và bảng kê liên quan. Một màn hình chỉ có một dòng chưa đủ chứng minh các tác động nền cũng chỉ xảy ra một lần.

## Lỗi thường gặp và cách sửa

| Lỗi / biểu hiện sai | Nguyên nhân hoặc hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Lấy bản tin đến cuối cùng làm trạng thái hiện tại: 09:42 đổi kiện 02 thành “Đã nhận, chờ giao” | Nhầm giờ nhận dữ liệu với thời điểm nghiệp vụ; công việc hoàn có thể mất và xuất hiện lệnh giao trái ngược | Sai: ghi đè luồng bằng bản nhận. Đúng: bổ sung nhận lúc 09:00, lưu giờ nhận 09:42 và giữ `QH-17` |
| Gán trách nhiệm hiện tại về TG-A dù đã có xuất hoàn 09:30 | Bỏ qua bàn giao hợp lệ mới hơn; trạm bị ghi đang giữ hàng đã đi tuyến | Tính khoảng TG-A 09:00–09:30, giữ bên hiện tại theo `BK-H-08`; đối chiếu tồn trạm không tăng |
| Đếm lần gửi lại 09:45 là lần nhận thứ hai | Chỉ đếm bản tin hoặc chỉ so mã bản ghi, không đối chiếu nghiệp vụ; tồn và báo cáo nhận bị tăng | Nhận diện cùng mã sự kiện hoặc cùng dòng bàn giao/kiện/chặng theo quy tắc đã chốt; liên kết bản gốc và kiểm tra không thêm hiệu lực |
| Đổi toàn `DH-431` sang “Chuyển hoàn” và xóa kết quả kiện 01 | Gộp cấp đơn với cấp kiện; làm mất dấu giao một phần và khoản đã thu | Áp dụng bản nhận riêng kiện 02, tổng hợp đơn từ hai kết quả; giữ bằng chứng giao hàng và COD 600.000 đồng của kiện 01 |
| Chấp nhận giờ thiết bị và tự chuyển bên giữ hàng khi thiếu phiếu nhận | Coi dữ liệu chưa xác minh là chứng cứ hoàn chỉnh; có thể quy trách nhiệm sai người hoặc sai khoảng thời gian | Gắn nhãn chờ xác minh, giao phụ trách trạm đối chiếu hai bên và chứng từ; chỉ xác nhận từng phần có đủ căn cứ, lưu kết luận cùng dữ liệu gốc |
| Tự ghi thu 400.000 đồng hoặc đánh dấu đã nộp 600.000 đồng vì quét nhận thành công | Nhầm luồng hàng với luồng tiền; bảng kê COD sai nhưng được coi đã khớp | Giữ khoản thu theo bằng chứng giao/thu và trạng thái nộp theo bảng kê riêng; mở ngoại lệ đối soát nếu có mâu thuẫn, không tự bù trừ |
| Chỉ kiểm thử màn hình cuối, bỏ qua danh sách phân công và thông báo | Sau khi trạng thái đã đúng vẫn có thể còn lệnh đi giao hoặc thông báo sắp giao được tạo lúc xử lý | Chạy hai thứ tự tiếp nhận và kiểm tra đồng thời công việc, bảng kê, tồn, thông báo, COD; yêu cầu không có hiệu lực mâu thuẫn cho cùng kiện |

## Bài thực hành

Bốn bài dưới đây độc lập, đi từ xác định kết quả đến thiết kế nghiệm thu. Không cộng số kiện hoặc tiền giữa các bài. Các thời điểm cùng ngày, UTC+7; các quyết định và bàn giao được nêu là hợp lệ trừ khi đề bài ghi khác.

### Bài 1. Nhận cũ hợp lệ và gửi lại

**Đầu vào:** Dùng hồ sơ `DH-431` ở mục 3: kiện 01 đã giao, thu 600.000 đồng; kiện 02 có `LG-02` không thành công, chưa thu tiền, được TG-A nhận 09:00 theo `BG-52-02` đủ xác nhận. Không có bàn giao nào sau 09:00. `QH-17` hiệu lực 09:20; bản nhận tới trung tâm 09:42 rồi được gửi lại 09:45.

**Đầu ra:** Lập một bảng ghi trạng thái kiện 02, các mốc lịch sử và giờ đồng bộ, bên giữ hàng cùng khoảng trách nhiệm, ảnh hưởng lên `LG-02`/kiện 01/COD, và một hành động bị cấm. Nêu số nghiệp vụ nhận có hiệu lực sau lần gửi lại và lý do.

### Bài 2. Bản nhận đến sau bàn giao hoàn

**Đầu vào:** Kiện `K-431-02` được TG-A nhận 09:00 theo `BG-52-02`; quyết định `QH-17` hiệu lực 09:20. Bàn giao lên tuyến hoàn 09:30 theo `BK-H-08` đã được công nhận hợp lệ theo quy trình, bên giữ hàng mới là đơn vị vận chuyển tuyến hoàn. Bản nhận 09:00 đủ bằng chứng tới trung tâm lúc 09:42. Kiện 01 cùng đơn đã giao và thu 600.000 đồng, kiện 02 chưa thu tiền.

**Đầu ra:** Viết kết luận gồm trạng thái xử lý hiện tại, thứ tự các mốc nghiệp vụ và giờ trung tâm biết bản nhận, bên giữ hàng hiện tại, khoảng trách nhiệm của TG-A, tác động tồn hiện tại của trạm và COD. Chỉ rõ một việc không được làm khi bổ sung nhận cũ.

### Bài 3. Bằng chứng chưa đủ và chu kỳ khác

**Đầu vào:** Hai hồ sơ độc lập cần phân loại. Hồ sơ C: kiện `K-C`, quyết định hoàn `QH-C` đã hợp lệ; bản nhận ghi giờ 10:00 tới trung tâm 11:10 nhưng giờ thiết bị chưa đáng tin cậy, chưa tìm được dòng bàn giao và không có bàn giao mới đã xác nhận. Hồ sơ D: kiện `K-D` đã có chu kỳ mới `CK-2` đang giao; một bản nhận muộn được xác nhận thuộc `CK-1` đã đóng, có đủ chứng từ nhận của chu kỳ cũ.

**Đầu ra:** Với mỗi hồ sơ, xác định phần có thể lưu/công nhận ngay, phần không được cập nhật vào hiện tại, người hoặc bộ phận xử lý tiếp và điều kiện để đóng hồ sơ. Không tự đặt thời hạn hay xác nhận một giờ bàn giao chưa có căn cứ.

### Bài 4. Thiết kế bộ nghiệm thu liên luồng hàng và tiền

**Đầu vào:** `DH-431` có hai kiện như mục 3, kiện 01 đã thu 600.000 đồng nhưng chưa có bằng chứng nộp tiền; kiện 02 có kết quả `LG-02` không thành công và ghi nhận thu 0 đồng. Bản nhận hợp lệ của kiện 02 lúc 09:00 và quyết định hoàn `QH-17` hiệu lực 09:20 có thể được trung tâm tiếp nhận theo hai thứ tự khác nhau; bản nhận cũng có thể được gửi lại. Một bảng kê COD riêng lại ghi kiện 02 đã thu 400.000 đồng mà chưa có chứng từ giải thích. Không có bàn giao xuất hoàn.

**Đầu ra:** Viết ít nhất bốn tiêu chí Given–When–Then bao phủ hai thứ tự tiếp nhận, gửi lại, bảo toàn giao một phần và chênh COD. Liệt kê các đầu ra cần quan sát ngoài nhãn trạng thái; xác định đầu mối giải quyết lệch tiền và điều không được tự kết luận về khoản 600.000 đồng.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1:** Kiện 02 vẫn chờ xuất hoàn theo `QH-17`. Lịch sử có một nghiệp vụ nhận lúc 09:00 và thông tin nhận bản tin lúc 09:42. Lần gửi lại 09:45 được nhận diện đã xử lý, không tạo lần nhận vật lý thứ hai; có thể lưu dấu nhận lại để giải thích phản hồi cho thiết bị. TG-A giữ trách nhiệm từ 09:00 đến khi có bàn giao hợp lệ tiếp theo; chưa có căn cứ chốt thời điểm kết thúc khoảng này. Không mở lại `LG-02`, không tạo phân công giao mới và không ghi thêm COD, vì bản nhận không phải quyết định giao lại hay chứng từ thu tiền. Kiện 01 vẫn giao thành công, giữ khoản 600.000 đồng đã thu; việc nộp tiền tiếp tục đối soát riêng.

**Bài 2:** Kiện 02 đang vận chuyển hoàn. Lịch sử nhận lúc 09:00 được bổ sung trước quyết định hoàn 09:20 và mốc xuất 09:30, kèm giờ trung tâm nhận bản nhận 09:42. TG-A có khoảng trách nhiệm từ 09:00 đến bàn giao 09:30; bên giữ hàng hiện tại theo `BK-H-08`. Không cộng kiện vào tồn hiện tại của TG-A và không đổi vị trí hiện tại thành TG-A chỉ vì bản nhận đến sau, vì bằng chứng vật lý mới hơn đã chuyển trách nhiệm. Kiện 01 và COD 600.000 đồng đã thu giữ nguyên; kiện 02 không phát sinh thu tiền. Bản nhận không chứng minh đã nộp tiền hay đã trả kiện cho người gửi.

**Bài 3:** Hồ sơ C lưu được bản tin và giờ trung tâm nhận 11:10, nhưng nhãn nhận hàng/thời điểm 10:00 còn chờ xác minh; giữ `QH-C` và dữ liệu trách nhiệm đã được xác nhận gần nhất, không tự công nhận TG-A hay bất kỳ trạm nào đang giữ hàng từ giờ thiết bị. Phụ trách trạm phối hợp người giao đối chiếu dòng bàn giao và tình trạng thực tế; đóng khi có kết luận đủ căn cứ, lý do, thời điểm xác minh và bước xử lý tiếp nếu thiếu hàng. Hồ sơ D liên kết bản nhận hợp lệ vào lịch sử `CK-1`, không đổi trạng thái, tồn, lần giao hay phân công của `CK-2`. Đầu mối hỗ trợ vận hành kiểm tra liên kết chu kỳ; đóng khi đã xác nhận đúng hồ sơ cũ và không có tác động sang chu kỳ mới. Hai cách xử lý khác nhau vì C thiếu chứng cứ nghiệp vụ, còn D có chứng cứ nhưng phạm vi chỉ thuộc quá khứ của chu kỳ khác.

**Bài 4:** Một bộ tiêu chí đạt có thể gồm:

| Mã | Given | When | Then |
|---|---|---|---|
| TH-1 | Nhận 09:00 hợp lệ, `QH-17` hiệu lực 09:20, chưa xuất hoàn | Tiếp nhận bản nhận rồi quyết định hoàn, và chạy lại ca độc lập theo thứ tự ngược | Cùng kết quả cuối: kiện 02 chờ xuất hoàn; lịch sử nhận 09:00 đúng; sau khi quyết định có hiệu lực không còn chỉ dẫn đi giao trái ngược với hoàn |
| TH-2 | Bản nhận đã có hiệu lực nghiệp vụ | Thiết bị gửi lại cùng bản nhận | Chỉ một nghiệp vụ nhận, không tăng tồn, không thêm dòng bảng kê hoặc công việc; phản hồi liên kết kết quả đã có |
| TH-3 | Kiện 01 đã giao và thu 600.000 đồng, kiện 02 chưa giao | Áp dụng bản nhận và quyết định hoàn riêng kiện 02 | Giữ bằng chứng giao hàng kiện 01; đơn thể hiện giao một phần và phần đang hoàn; không sửa `LG-02` thành thành công |
| TH-4 | Bảng kê ghi thu kiện 02 là 400.000 đồng, mâu thuẫn với hồ sơ giao chưa thu | Đối chiếu dữ liệu sau đồng bộ | Mở ngoại lệ cho bộ phận đối soát COD phối hợp trạm và giao nhận; giữ nguồn chứng từ cùng giá trị mâu thuẫn, chưa hợp nhất thành khoản thu đã xác minh; không tự tạo thu, bù trừ hay đóng lệch tiền |

Cần quan sát lịch sử, danh sách chờ hoàn và phân công giao, tồn hiện tại, các dòng bảng kê, thông báo khách hàng, hồ sơ POD và sổ/bảng kê COD. Khoản 600.000 đồng không được đánh dấu đã nộp vì chưa có bằng chứng nộp; tiếp nhận kiện là chuyển động hàng, không xác nhận luồng tiền. Giờ trung tâm nhận thực tế phải lưu theo từng lượt kiểm thử, không ép bằng nhau giữa hai thứ tự xử lý.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao bản tin tới lúc 09:42 không đủ chứng minh rằng trạm vừa nhận kiện lúc 09:42?
2. “Quyết định hoàn có hiệu lực” khác “đã xuất hoàn” và “đã trả người gửi” ở căn cứ nào?
3. Một bản nhận hợp lệ có thể bổ sung lịch sử nhưng không đổi bên giữ hàng hiện tại không? Vì sao?
4. Khi không có mã sự kiện ổn định, vì sao không nên chỉ dựa vào mã kiện và khoảng vài phút để kết luận trùng?
5. Vì sao bản nhận riêng kiện 02 không được đổi kết quả giao và khoản COD của toàn đơn?
6. Nếu phát hiện giờ thiết bị không đáng tin cậy, nên bảo toàn những dữ kiện nào và trì hoãn kết luận gì?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. 09:42 chỉ là lúc trung tâm nhận dữ liệu; việc nhận vật lý có thể xảy ra trước đó khi mất mạng. Phải đối chiếu giờ thao tác và chứng từ bàn giao để xác nhận thời điểm nghiệp vụ, đồng thời giữ riêng giờ đồng bộ.
2. Quyết định hoàn dựa vào phê duyệt có thẩm quyền, xuất hoàn cần bằng chứng bàn giao ra tuyến, trả người gửi cần bằng chứng nhận lại. Ba mốc không thay thế nhau nên không thể suy việc trả đã xong chỉ từ quyết định hoàn.
3. Có. Nếu đã có bàn giao hợp lệ mới hơn, bản nhận chỉ làm rõ khoảng trách nhiệm trước bàn giao đó; bên đang giữ hàng vẫn theo bàn giao mới nhất đã xác nhận.
4. Cùng kiện có thể có hai lần bàn giao vật lý thực sự gần nhau. Cần đối chiếu dòng chứng từ, bên giao nhận, chặng và chu kỳ theo quy tắc nghiệp vụ để vừa tránh nhân đôi vừa không bỏ mất một bàn giao thật.
5. Vì phạm vi sự kiện là kiện 02, còn kết quả kiện 01 có POD và chứng từ thu riêng. Tổng hợp cấp đơn phải giữ phần đã giao và phần đang hoàn, không được biến một quét nhận thành thay đổi toàn bộ đơn hay chứng từ tiền.
6. Giữ bản quét gốc, giờ thiết bị, giờ trung tâm nhận, nguồn gửi, liên kết chứng từ và kết luận xác minh về sau. Trì hoãn khẳng định thứ tự và thời điểm bàn giao chưa đủ bằng chứng; không tự sắp xếp lại trách nhiệm hay luồng công việc dựa riêng vào giờ nghi vấn.

</details>

## Checklist nghiệm thu

- [ ] Phạm vi bản nhận xác định đúng kiện, liên kết vận đơn, chu kỳ và lần giao; không cập nhật sang kiện khác hoặc chu kỳ mới.
- [ ] Giờ nghiệp vụ và giờ trung tâm nhận được thể hiện riêng, có múi giờ và tình trạng đã xác minh; giờ thiết bị nghi vấn không được coi là kết luận cuối.
- [ ] Định nghĩa “chuyển hoàn” ghi rõ là quyết định, xuất tuyến hay đã trả; ca này giữ đúng `QH-17` và không suy đã xuất/đã trả.
- [ ] Bản nhận đủ chứng từ chỉ tạo một hiệu lực bàn giao; thử cả cùng mã bản quét lẫn khác mã nhưng cùng nghiệp vụ theo quy tắc đã chốt.
- [ ] Có bàn giao xuất hoàn mới hơn thì tồn hiện tại và bên giữ hàng không bị kéo về trạm; khoảng trách nhiệm quá khứ vẫn tra được.
- [ ] Thiếu chứng từ hoặc thời điểm mâu thuẫn có nhãn chờ xác minh, đầu mối phụ trách, căn cứ cần bổ sung và điều kiện đóng; không tự chuyển trách nhiệm.
- [ ] Hai thứ tự tiếp nhận quyết định hoàn/bản nhận cho cùng kết quả nghiệp vụ cuối và không tạo chỉ dẫn đi giao trái ngược với hoàn đang hiệu lực.
- [ ] Kiện đã giao trong đơn giao một phần giữ nguyên POD và COD; trạng thái cấp đơn/vận đơn vẫn tra xuống được từng kiện.
- [ ] Gửi lại không tăng số kiện nhận, tồn, dòng bảng kê hoặc công việc; quan sát cả dữ liệu nghiệp vụ ngoài màn hình trạng thái.
- [ ] Quét nhận không tạo, xóa, bù trừ khoản thu hay xác nhận nộp tiền; lệch bảng kê COD được mở đối soát với chứng từ riêng.
- [ ] Tra cứu chỉ bổ sung mốc quá khứ đúng nghĩa, không gửi thông báo sắp giao từ bản nhận cũ; mốc chờ xuất hoàn không bị dời sang giờ đồng bộ.
- [ ] Quyết định hủy hoàn/giao lại, nếu có, được kiểm tra như nghiệp vụ riêng có thẩm quyền; không suy ra từ tên loại quét “nhận hàng”.

## 10. Điểm cần chốt trong đặc tả

Một đặc tả đủ dùng cho tình huống này phải trả lời được: “Khi bản quét nhận cũ tới, hệ thống biết thêm điều gì về quá khứ, và điều gì của công việc hiện tại vẫn phải giữ?”.

Câu trả lời cho ví dụ là: hệ thống biết trạm đã nhận kiện lúc 09:00; quyết định hoàn lúc 09:20 vẫn có hiệu lực. Nếu đã có bàn giao mới hơn thì dùng bản nhận để hoàn thiện khoảng trách nhiệm trước đó, không kéo hàng quay lại vị trí cũ. Nếu bằng chứng chưa đủ thì mở việc xác minh, không phỏng đoán trạng thái.

Nguyên tắc xuyên suốt: **công nhận một sự kiện đến muộn theo đúng bằng chứng và phạm vi của nó; chỉ thay đổi trạng thái hiện tại khi có nghiệp vụ hợp lệ cho phép thay đổi đó.**

## Tài liệu tham khảo

Các nguồn sau hỗ trợ thống nhất thuật ngữ sự kiện, bàn giao và nhận diện bản tin; không thay thế quy trình phê duyệt hoàn, xác nhận chứng từ hay đối soát COD của đơn vị. Tra cứu bản tiêu chuẩn được tổ chức lựa chọn trước khi chốt đặc tả dữ liệu.

1. [GS1 EPCIS — Electronic Product Code Information Services](https://www.gs1.org/standards/epcis): Tra cấu trúc sự kiện truy xuất, ý nghĩa thời điểm sự kiện và thời điểm ghi nhận, cùng thông tin vị trí/bối cảnh để phân biệt “hàng đã ở đâu” với “khi nào hệ thống biết”.
2. [GS1 Core Business Vocabulary (CBV), qua kho tiêu chuẩn GS1](https://ref.gs1.org/standards/): Tra định nghĩa bước nghiệp vụ, tình trạng và nguồn/đích trong các sự kiện chuỗi cung ứng; dùng để rà sự khác nhau giữa nhận tại trạm và nhận trên chặng hoàn, không đồng nhất tên quét với quyết định điều hành.
3. [CloudEvents Specification — trang chính thức của dự án CNCF](https://cloudevents.io/): Tra ý nghĩa các thuộc tính nhận diện, nguồn, loại và thời gian sự kiện; dùng để chốt dữ kiện giúp liên kết một bản tin được gửi lại. Nhận diện bản tin không thay thế đối chiếu cùng nghiệp vụ bàn giao hay tự quyết định hiệu lực luồng hoàn.
