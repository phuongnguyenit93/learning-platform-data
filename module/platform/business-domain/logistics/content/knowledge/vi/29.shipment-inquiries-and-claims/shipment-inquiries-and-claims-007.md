# Xác định trách nhiệm theo điểm bàn giao và thỏa thuận dịch vụ

> **Trọng tâm bài học:** Xác định đúng kiện, nghĩa vụ và khoảng bàn giao khi xử lý khiếu nại, rồi đối chiếu với phiên bản thỏa thuận dịch vụ áp dụng cho lô hàng. **Nguyên tắc cốt lõi:** Nơi phát hiện sự cố, bên đang giữ hàng và bên phải trả tiền có thể khác nhau; chỉ kết luận trong phạm vi bằng chứng đã được xác minh, đồng thời tách tổn thất hàng khỏi chênh lệch COD.

## Mục tiêu học tập

- Phân biệt trách nhiệm giữ hàng, nghĩa vụ phản hồi khách và trách nhiệm tài chính trên cùng một hồ sơ khiếu nại.
- Dựng chuỗi bàn giao theo mã kiện, phạm vi xác nhận và hai mốc thời gian để khoanh vùng khoảng phát sinh bất thường.
- Chuyển điều khoản dịch vụ thành quy tắc áp dụng được cho nhận có bảo lưu, giao một phần và ghi nhận ngoại tuyến.
- Tính riêng tổn thất hàng đủ điều kiện và chênh lệch COD từ POD, chứng từ giá trị hàng và bảng kê kiểm đếm.
- Thiết kế tiêu chí nghiệm thu cho quét trùng, cập nhật sai thứ tự và đóng từng phần hồ sơ khi bằng chứng chưa đầy đủ.

Trong logistics, nơi phát hiện bất thường không nhất thiết là nơi làm phát sinh bất thường. Một kiện bị móp được phát hiện khi giao cho người nhận có thể đã hư hỏng ở chặng trung chuyển trước đó. Ngược lại, một lần quét “đã nhận tại kho” xuất hiện muộn không chứng minh kiện còn nằm ở kho khi sự cố xảy ra.

Muốn xử lý tra soát và khiếu nại có căn cứ, cần nối được ba lớp thông tin: **đối tượng bị ảnh hưởng, chuỗi bàn giao thực tế và nghĩa vụ đã thỏa thuận**. Bài học này tập trung vào cách phân tích ba lớp đó để xác định phạm vi trách nhiệm, phần còn tranh chấp và điều kiện kết luận. Các doanh nghiệp, mã chứng từ, thời gian và chính sách trong ví dụ đều là giả định phục vụ học tập, không phải quy định pháp luật hay điều khoản áp dụng chung.

## 1. Xác định đúng điều cần kết luận

Câu hỏi “ai chịu trách nhiệm?” thường gộp nhiều câu hỏi khác nhau:

| Câu hỏi | Kết quả cần có | Không được đánh đồng với |
|---|---|---|
| Ai đang giữ hàng? | Bên giữ thực tế hoặc bên giữ cuối cùng có bằng chứng xác nhận | Bên chắc chắn gây hỏng hoặc làm mất hàng |
| Sự cố có thể phát sinh ở đâu? | Một hoặc nhiều khoảng giữa các điểm bàn giao | Điểm đầu tiên tạo phiếu khiếu nại |
| Ai tiếp nhận và trả lời khách hàng? | Đầu mối theo hợp đồng dịch vụ | Người phải tự bỏ tiền bồi thường |
| Ai vi phạm nghĩa vụ nào? | Nghĩa vụ, thời hạn, điều kiện và bằng chứng vi phạm | Mọi bên từng có tên trong nhật ký quét |
| Ai chịu khoản tiền nào? | Khoản tổn thất đủ điều kiện và cách phân bổ theo thỏa thuận | Toàn bộ giá trị đơn, COD và phí vận chuyển cộng chung |

Một hãng vận chuyển có thể là đầu mối giải quyết với chủ hàng, dù sự cố xảy ra tại đối tác trung chuyển. Việc hãng truy trách nhiệm đối tác là luồng xử lý nội bộ khác. Không buộc người gửi tự tìm nhân viên hoặc đối tác gây sự cố nếu hợp đồng quy định hãng vận chuyển là bên tiếp nhận khiếu nại.

Nên trình bày kết luận theo cấu trúc:

> Kiện nào, tổn thất hoặc nghĩa vụ nào, phát sinh trong khoảng bàn giao nào, do bên nào chịu theo điều khoản nào, dựa trên bằng chứng gì, ở mức kết luận nào và còn điều kiện gì chưa xác minh.

“Khu vực giao hàng chịu trách nhiệm” chưa đủ nếu chưa biết đó là trách nhiệm bảo quản, chậm giao, thu tiền hay cung cấp chứng từ.

## 2. Tách đơn hàng, kiện hàng, vận đơn và lần giao

Phân tích trách nhiệm phải xuống đúng cấp phát sinh sự cố.

- **Đơn hàng** thể hiện giao dịch thương mại giữa người bán và người mua. Một đơn có thể được tách thành nhiều đợt gửi hoặc nhiều vận đơn.
- **Kiện hàng** là đơn vị vật lý được đóng gói, nhận diện và bàn giao. Mất, hỏng, niêm phong và số lượng bàn giao phải truy được theo kiện hoặc đơn vị hàng bên trong khi cần.
- **Vận đơn** là hồ sơ vận chuyển theo quy ước của dịch vụ. Trong ví dụ này, một vận đơn được phép có nhiều kiện; đây không phải giả định mặc định cho mọi hãng.
- **Lần giao** là một lần thực hiện giao tại điểm nhận. Một kiện có thể trải qua nhiều lần giao; giao không thành công không tự động có nghĩa kiện bị mất.

Ví dụ đơn `DH-072` gồm năm hộp nhựa gia dụng, chia thành hai kiện trong vận đơn `VD-072`:

| Đối tượng | Thành phần | Giá trị và COD được phân bổ |
|---|---|---:|
| `K01` | 3 hộp, mỗi hộp 240.000 đồng | 720.000 đồng |
| `K02` | 2 hộp, mỗi hộp 240.000 đồng | 480.000 đồng |
| `DH-072` | Tổng 5 hộp | 1.200.000 đồng |

Nếu người nhận nhận `K01`, từ chối `K02` bị hỏng, trạng thái tổng hợp phải phản ánh **giao một phần**. Không chuyển cả vận đơn thành “đã giao đủ”, không thu mặc định toàn bộ 1.200.000 đồng và không lập yêu cầu bồi thường mất cả đơn.

Trước khi phân tích số tiền, phải kiểm tra thỏa thuận có cho giao một phần và phân bổ COD theo kiện hay không. Nếu dịch vụ yêu cầu giao đủ bộ, người giao không được tự áp dụng cách chia tiền của ví dụ này.

## 3. Mô hình hóa một điểm bàn giao đủ căn cứ

### 3.1. Bàn giao không chỉ là một lần quét

Một sự kiện quét có thể chứng minh thiết bị đã đọc một mã, nhưng chưa chắc chứng minh bên nhận đã nhận đủ số kiện và chấp nhận tình trạng hàng. Cần phân biệt:

1. Chuẩn bị bàn giao: lập bảng kê, in nhãn hoặc xếp hàng chờ xuất.
2. Bên giao ghi nhận xuất: một phía xác nhận đã đưa hàng đi.
3. Bên nhận xác nhận thực nhận: chấp nhận số lượng, tình trạng, niêm phong và ngoại lệ.
4. Đối chiếu hoàn tất: giải quyết chênh lệch giữa hai phía nếu có.

Chỉ bước được thỏa thuận là mốc chuyển giao quyền giữ hàng mới dùng để xác định bên giữ theo nghiệp vụ. Quyền sở hữu hàng hóa không nhất thiết chuyển cùng thời điểm đó và không thuộc phạm vi tự suy đoán từ nhật ký kho.

### 3.2. Bộ thông tin cần có tại mỗi bàn giao

| Nhóm | Thông tin nên xác định | Ý nghĩa khi tra soát |
|---|---|---|
| Định danh | Mã bàn giao, vận đơn, danh sách mã kiện, phiên bản bảng kê | Tránh dùng bảng kê cũ hoặc suy kiện từ tổng số |
| Hai phía | Đơn vị giao, đơn vị nhận, người hoặc vai trò xác nhận | Phân biệt bàn giao nội bộ và sang đối tác |
| Phạm vi | Số kiện dự kiến, số kiện thực nhận, kiện thiếu hoặc thừa | Tách nhận đủ với nhận có chênh lệch |
| Tình trạng | Bao bì, niêm phong, trọng lượng khi được đo, ảnh liên quan | Ghi nhận trạng thái trước và sau chặng |
| Thời gian | Thời gian thực hiện, thời gian hệ thống nhận dữ liệu, múi giờ | Giải thích cập nhật chậm và sai thứ tự |
| Chấp nhận | Bằng chứng xác nhận, kết quả chấp nhận, ghi chú bảo lưu | Biết bên nhận đã nhận hàng với điều kiện nào |
| Liên kết | Điểm xuất, điểm đến, chuyến, lồng hoặc bao chứa nếu có | Truy từ kiện về hành trình vật lý |

Với hàng gom theo bao hoặc lồng, việc nhận nguyên bao niêm phong không luôn tương đương xác nhận từng kiện bên trong. Cần ghi rõ bên nhận đã xác nhận ở cấp bao hay cấp kiện, khi nào mở bao và ai cùng đối chiếu. Không dùng một chữ ký nhận bao để mặc định xóa trách nhiệm đối với kiện thiếu đã nằm ngoài phạm vi kiểm đếm lúc ký.

### 3.3. Nhận có bảo lưu vẫn có thể chuyển quyền giữ hàng

Giả sử kho đích nhận `K02` và ghi “góc thùng bị ép, niêm phong còn, chưa kiểm tra hàng bên trong”. Từ thời điểm đó, kho đích có nghĩa vụ bảo quản kiện đang giữ. Tuy nhiên, việc nhận này không xóa dấu vết hư hỏng đã được ghi nhận khi đến.

Cần tách:

- Trách nhiệm đối với bất thường đã tồn tại khi nhận.
- Trách nhiệm bảo quản, cách ly và xử lý tiếp theo sau khi nhận.
- Nghĩa vụ báo ngoại lệ trong thời hạn đã thỏa thuận.

Nếu kho đích tiếp tục xếp chồng sai quy cách làm hư hỏng nặng hơn, có thể tồn tại phần tổn thất phát sinh thêm ở chặng sau. Không mặc định mọi thiệt hại đều thuộc chặng trước chỉ vì đã có một ghi chú bảo lưu.

## 4. Đọc thỏa thuận dịch vụ thành các quy tắc có thể áp dụng

### 4.1. Tách ba nhóm nghĩa vụ

**Nghĩa vụ vận hành:** đóng gói, nhận đủ kiện, bảo quản, quét nhận, thông báo ngoại lệ, thực hiện giao và hoàn hàng.

**Cam kết mức dịch vụ (SLA):** thời gian giao, thời gian ghi nhận ngoại lệ, thời gian phản hồi tra soát, thời gian đối soát COD. Vi phạm thời gian có thể tạo chế tài riêng, không tự động chứng minh mất hàng hay tạo quyền nhận toàn bộ giá trị hàng.

**Cơ chế khiếu nại và bồi thường:** chủ thể gửi yêu cầu, thời hạn thông báo, chứng từ cần có, cách tính tổn thất, giới hạn trách nhiệm, trường hợp loại trừ, trình tự xét duyệt và khiếu nghị lại.

BA cần làm rõ quan hệ giữa ba nhóm. Ví dụ “kho phải báo móp trong 30 phút” là nghĩa vụ thông báo. Hậu quả của việc báo quá 30 phút phải theo điều khoản cụ thể; không tự suy rằng báo muộn đồng nghĩa kho nhận toàn bộ lỗi hỏng hàng.

### 4.2. Trích xuất điều khoản theo tình huống áp dụng

Với mỗi quy tắc, nên ghi đủ:

| Thành phần | Ví dụ quy tắc giả định |
|---|---|
| Đối tượng và phạm vi | Dịch vụ tiêu chuẩn cho hàng gia dụng thông thường |
| Phiên bản áp dụng | Thỏa thuận có hiệu lực khi tiếp nhận lô hàng |
| Mốc bắt đầu | Thời điểm hai bên xác nhận thực nhận tại điểm trung chuyển |
| Mốc kết thúc | Thời điểm ghi nhận ngoại lệ kèm bằng chứng hợp lệ |
| Thời hạn | 30 phút theo thời gian thực hiện, không phải lúc đồng bộ |
| Điều kiện | Có nhận diện kiện và xác nhận của bên nhận |
| Ngoại lệ | Thiết bị mất mạng được ghi ngoại tuyến và đồng bộ trong ngày |
| Hậu quả | Báo muộn tạo vi phạm ghi nhận; trách nhiệm hư hỏng vẫn phải xét bằng chứng |
| Người quyết định | Bộ phận giải quyết khiếu nại theo thẩm quyền |

Không chỉ lưu câu “SLA 30 phút”. Nếu thiếu mốc bắt đầu, múi giờ, giờ làm việc hay thời gian được tạm dừng, các bên có thể tính ra kết quả khác nhau.

Thời gian chờ khách bổ sung chứng từ có thể được tạm dừng đối với đồng hồ xử lý khiếu nại nếu chính sách cho phép. Nó không tự kéo dài cam kết giao của chặng đã hoàn thành. Mọi lần tạm dừng cần có lý do, thời điểm bắt đầu, điều kiện chạy lại và dấu vết thông báo theo quy trình.

### 4.3. Phân biệt đầu mối đối ngoại và phân bổ nội bộ

Nếu chủ hàng ký với hãng `VC-A`, còn `VC-A` thuê `TC-B` trung chuyển:

- Hồ sơ đối ngoại xác định `VC-A` có nghĩa vụ gì với chủ hàng theo hợp đồng đã ký.
- Hồ sơ nội bộ xác định chặng nào của `VC-A` hoặc `TC-B` gây ra tổn thất, nghĩa vụ bàn giao nào bị vi phạm và cơ chế truy hoàn nào được áp dụng.
- Thời hạn phản hồi khách không tự dừng chỉ vì `VC-A` chưa nhận được trả lời từ `TC-B`, trừ khi thỏa thuận cho phép.

Không đem giới hạn bồi hoàn trong hợp đồng nội bộ áp trực tiếp cho khách nếu hợp đồng với khách không quy định như vậy. Đồng thời, không cam kết số tiền ngoài thẩm quyền chỉ vì đã xác định được chặng có khả năng xảy ra sự cố.

## 5. Dựng chuỗi bằng chứng trước khi gán trách nhiệm

### 5.1. Ghép bằng chứng theo câu hỏi, không theo số lượng tệp

| Bằng chứng | Có thể hỗ trợ xác định | Giới hạn cần nhớ |
|---|---|---|
| Nhật ký quét mã | Mã kiện, điểm quét, tài khoản thao tác, thời gian ghi nhận | Có thể quét trùng, quét nhầm vị trí, đồng bộ muộn hoặc quét thay |
| Biên bản hoặc bảng kê hai phía | Phạm vi thực nhận, chênh lệch và bảo lưu | Chữ ký nhận tổng có thể không bao phủ tình trạng từng kiện |
| Ảnh niêm phong, đóng gói, ngoại lệ | Tình trạng nhìn thấy tại thời điểm có thể xác minh | Ảnh vỏ nguyên không chứng minh toàn bộ hàng bên trong nguyên vẹn |
| Bằng chứng giao hàng (POD) | Kiện được giao, người nhận, thời gian, kết quả, khoản thu theo nội dung đã xác nhận | Ảnh cửa nhà hay tọa độ đơn lẻ không chứng minh đã giao đủ |
| Bảng kê COD và biên bản kiểm đếm | Tiền phải thu, tiền khai đã thu, tiền thực nộp và chênh lệch | Tiền chuyển ngân hàng có thể gộp nhiều bảng kê |
| Kết quả kiểm tra hàng hoàn | Số lượng, hư hỏng thực tế, khả năng thu hồi | Tình trạng khi kiểm tra muộn có thể gồm tổn thất trên đường hoàn |

Không xây quy tắc cứng rằng “ảnh luôn thắng quét” hoặc “bản ghi mới nhất luôn đúng”. Giá trị của bằng chứng phụ thuộc vào đối tượng, thời điểm, phạm vi xác nhận, tính toàn vẹn và khả năng đối chiếu với nguồn độc lập.

Chỉ lấy phần dữ liệu cần cho khiếu nại. Khi chia sẻ hồ sơ giữa kho, hãng và đối tác, che thông tin người nhận hoặc tài khoản không phục vụ xác minh. Bản gốc và lịch sử hiệu chỉnh phải được lưu theo chính sách lưu trữ, phân quyền của doanh nghiệp; không sửa bằng chứng gốc để làm cho chuỗi sự kiện có vẻ khớp nhau.

### 5.2. Dùng hai mốc thời gian

Mỗi sự kiện cần phân biệt:

- **Thời gian xảy ra:** lúc kiểm đếm, nhận hàng hoặc giao hàng thực tế theo bằng chứng đã xác minh.
- **Thời gian ghi nhận:** lúc máy chủ nhận dữ liệu.

Thời gian xảy ra do thiết bị ghi ngoại tuyến vẫn phải kiểm tra độ lệch đồng hồ và sự phù hợp với hành trình. Không tin vô điều kiện một dấu thời gian chỉ vì nó được nhập sớm hơn.

Sắp xếp sự kiện để điều tra theo thời gian xảy ra đã kiểm chứng, đồng thời giữ thứ tự ghi nhận để giải thích thao tác hệ thống. Một sự kiện “đến kho đích” đồng bộ muộn không được làm kiện quay từ “đã giao” về “đang ở kho” nếu nó thực sự xảy ra trước lần giao hợp lệ.

### 5.3. Xác định khoảng bất thường

Điểm xuất phát là **lần xác nhận bình thường cuối cùng có đủ phạm vi** và **lần xác nhận bất thường đầu tiên đáng tin cậy**.

- Nếu hai mốc liên tiếp bao quanh một chặng: khoanh vùng chặng đó để điều tra.
- Nếu thiếu một điểm nhận giữa đường: phạm vi có thể bao gồm nhiều chặng, chưa gán lỗi cuối cùng.
- Nếu kiện được ghi nhận có bảo lưu tại điểm nhận: giữ nguyên nội dung bảo lưu khi chuyển sang chặng kế tiếp.
- Nếu dấu niêm phong hoặc mã kiện không khớp: kiểm tra nhận diện trước khi dùng ảnh để kết luận hỏng hoặc mất.
- Nếu không có quét mới sau một ngưỡng: có thể xác định chậm cập nhật hoặc chưa xác định vị trí, không tự động xác định mất hàng.

Kết quả điều tra có thể là “chưa đủ bằng chứng phân bổ giữa hai chặng”. Đây là kết luận hợp lệ về mức độ chắc chắn, nhưng vẫn cần một đầu mối và hạn xử lý tiếp theo. Không để trạng thái chưa xác định trở thành cách đóng hồ sơ mà không trả lời khách.

## 6. Sản phẩm mẫu: hỏng một kiện, giao một phần và lệch COD

### 6.1. Chính sách giả định áp dụng cho `VD-072`

Chủ hàng ký với `VC-A`. Bên trung chuyển `TC-B` thực hiện chặng từ kho gốc đến kho đích. Thỏa thuận của ví dụ quy định:

1. Bàn giao có hiệu lực giữ hàng khi bên nhận xác nhận đúng mã kiện, số lượng và tình trạng; nhận có bảo lưu vẫn chuyển quyền giữ hàng nhưng không xóa bất thường đã ghi.
2. Cho phép giao một phần theo phân bổ `K01 = 720.000`, `K02 = 480.000` đồng. Kiện bị từ chối không được ghi COD đã thu.
3. Kho đích ghi ngoại lệ trong 30 phút từ khi thực nhận. Khi mất mạng, chấp nhận ghi ngoại tuyến nếu có bằng chứng thời gian hợp lệ và đồng bộ trong cùng ngày.
4. Tổn thất hàng hỏng được xem xét theo giá trị có chứng từ trừ giá trị thu hồi đã được hai bên chấp thuận, tối đa 500.000 đồng mỗi kiện. Ví dụ bỏ qua thuế, phí và các chế tài khác để không trộn các khoản.
5. Nhân viên giao nộp COD theo bảng kê; bên nhận tiền kiểm đếm và hai phía xác nhận. Lệch COD là khoản tra soát riêng, không tự động cấn trừ vào tiền bồi thường hàng.
6. `VC-A` tiếp nhận và phản hồi yêu cầu của chủ hàng. Phân bổ nội bộ với `TC-B` không làm thay đổi đầu mối này.

Đóng gói của lô hàng có ảnh kiểm tra hàng nguyên vẹn, vật liệu chèn lót theo hướng dẫn của dịch vụ và số niêm phong gắn với từng kiện. Các hồ sơ này phục vụ kiểm tra điều kiện đóng gói, không làm mất nhu cầu xem xét nguyên nhân hư hỏng.

### 6.2. Nhật ký và hồ sơ bàn giao

Các giờ dưới đây cùng một ngày, cùng múi giờ `UTC+7`. Dữ kiện chỉ thuộc một lô hàng này.

| Mốc | Thời gian xảy ra / máy chủ nhận | Sự kiện và bằng chứng |
|---|---|---|
| `BG01` | 08:00 / 08:01 | Kho gốc giao `K01`, `K02` cho `TC-B`. Hai phía xác nhận đủ 2 kiện, vỏ và niêm phong bình thường; có bảng kê, mã niêm phong và ảnh trước xuất |
| `BG02` | 11:00 / 11:35 | Kho đích `VC-A` nhận đủ 2 kiện từ `TC-B`. Hai phía ghi rõ `K02` bị ép góc, niêm phong còn; `K01` bình thường. Hồ sơ ký nhận ngoại tuyến do mất mạng |
| `EX02` | 11:05 / 11:36 | Kho đích lập ngoại lệ cho `K02`, liên kết `BG02` và ảnh góc thùng bị ép |
| `BG03` | 12:00 / 12:01 | Nhân viên giao nhận đủ hai kiện từ kho đích. Ghi nhận tiếp ngoại lệ đã có của `K02`, không mô tả lại là kiện bình thường |
| `LG01` | 14:08 / 14:42 | Người nhận nhận `K01`; kiểm tra và từ chối `K02` vì hai hộp nhựa bên trong bị nứt. POD tách kết quả hai kiện, có ảnh và xác nhận kiểm tra; xác nhận COD đã trả 720.000 đồng |
| `LG01` gửi lại | 14:08 / 14:43 | Cùng mã sự kiện lần giao được thiết bị gửi lại sau khi có mạng. Không có lần giao hoặc khoản thu mới |
| `BG04` | 16:20 / 16:21 | Nhân viên giao đưa `K02` về khu hàng chờ hoàn. Kho đích xác nhận đúng kiện, niêm phong lại sau kiểm tra và ghi tình trạng đã biết |
| `TIEN01` | 17:00 / 17:02 | Bảng kê ghi COD đã thu 720.000 đồng cho `K01`. Hai phía kiểm đếm và ký thực nộp 700.000 đồng, chênh thiếu 20.000 đồng; không có chứng từ nộp bổ sung |

Bằng chứng bổ sung của tình huống: chủ hàng và bộ phận xử lý xác minh xác nhận trả tiền của người nhận phù hợp với POD; không có khoản giảm giá hay điều chỉnh COD được phê duyệt. Khi hàng hoàn được chủ hàng kiểm tra ở bước sau, hai hộp thuộc `K02` được xác nhận nứt; giá trị thu hồi hai bên chấp thuận là 80.000 đồng. Không phát hiện tổn thất mới trên chặng hoàn. Các dữ kiện bổ sung này chỉ được dùng từ thời điểm chúng thực sự có, không đưa ngược vào kết luận sơ bộ lúc 14:08.

### 6.3. Kết luận sơ bộ theo từng vấn đề

**Tình trạng hàng:** `BG01` là lần xác nhận bình thường trước chặng trung chuyển, `BG02` là lần đầu ghi bất thường về bao bì. Khoảng nghi vấn chính là từ 08:00 đến 11:00, khi `TC-B` giữ hàng. `LG01` ghi nhận hư hỏng bên trong sau đó, phù hợp với dấu ép vỏ nhưng chưa tự nó chứng minh toàn bộ nguyên nhân. Cần đối chiếu đóng gói, đúng mã niêm phong và khả năng hư hỏng tăng thêm sau `BG02` trước khi phê duyệt phân bổ cuối cùng.

**Quyền giữ hàng:** sau `BG03`, nhân viên giao giữ cả hai kiện. Sau `LG01`, người nhận giữ `K01`, nhân viên giao vẫn giữ `K02`. Chỉ sau `BG04` mới có căn cứ kho đích đã nhận lại `K02`. Tạo nhãn hoàn trước `BG04` không đủ để chuyển quyền giữ kiện sang kho.

**SLA thông báo:** thời gian từ thực nhận lúc 11:00 đến lập ngoại lệ lúc 11:05 là 5 phút. Nếu xác minh được thời gian ngoại tuyến và đáp ứng điều kiện đồng bộ trong ngày, mốc này đạt quy tắc 30 phút. Không lấy 11:36 trừ 11:00 để kết luận kho báo chậm chỉ vì máy chủ nhận muộn.

**Kết quả giao:** vận đơn giao một phần. `K01` giao thành công, `K02` bị từ chối và đang theo luồng hoàn. Không ghi hỏng thành mất, không ghi giao đủ và không phát sinh lần giao thứ hai do bản gửi lại lúc 14:43.

**COD:** khoản được thu là 720.000 đồng của `K01`; 480.000 đồng của `K02` không phải khoản thiếu tiền đã thu vì khách chưa nhận và chưa trả cho kiện đó. Khoản chênh 20.000 đồng xuất hiện giữa số đã thu được xác minh và số thực nộp tại `TIEN01`. Cần mở tra soát tiền riêng trong khoảng từ thu khách đến bàn giao tiền, không quy cho chặng `TC-B` chỉ vì chặng đó đang bị điều tra hư hỏng.

Biên bản kiểm đếm hai phía và xác nhận của khách là căn cứ mạnh trong ví dụ. Trong thực tế, nếu chỉ có số tiền do một phía tự nhập, chưa đủ kết luận nhân viên phải chịu khoản chênh. Cần kiểm tra nộp nhiều đợt, gộp bảng kê, hoàn tiền hợp lệ và khoản ngân hàng chưa ghi có trước khi phê duyệt trách nhiệm tài chính.

### 6.4. Kết luận tài chính sau khi bổ sung đủ bằng chứng

Giả sử bước thẩm định sau đó xác nhận điều kiện đóng gói phù hợp, hư hỏng của `K02` phát sinh trong chặng `BG01 → BG02` và không tăng thêm ở chặng sau:

- Giá trị hàng hỏng có chứng từ: 480.000 đồng.
- Giá trị thu hồi đã được chấp thuận: 80.000 đồng.
- Tổn thất đủ điều kiện: `480.000 − 80.000 = 400.000 đồng`.
- Mức bồi thường theo quy tắc giả định: `min(400.000, 500.000) = 400.000 đồng`.

`VC-A` xử lý nghĩa vụ với chủ hàng theo hợp đồng; hồ sơ nội bộ xác định nghĩa vụ của `TC-B` theo hợp đồng trung chuyển. Việc ai giữ, nhận lại hay xử lý phần hàng thu hồi cũng phải được chấp thuận để tránh vừa trừ giá trị thu hồi vừa thu giữ hàng mà không có căn cứ.

Hồ sơ COD vẫn ghi riêng:

| Khoản | Số tiền | Cách hiểu |
|---|---:|---|
| COD khách đã trả cho `K01` | 720.000 đồng | Nghĩa vụ đối soát theo chính sách COD |
| Nhân viên thực nộp tại `TIEN01` | 700.000 đồng | Tiền đã bàn giao có xác nhận |
| Chênh chưa tất toán | 20.000 đồng | Khoản cần xử lý trách nhiệm và thu hồi riêng |
| COD của `K02` | 480.000 đồng | Chưa thu, không ghi là tiền bị thất thoát |
| Bồi thường hàng hỏng | 400.000 đồng | Khoản bồi thường sau phê duyệt, không phải COD |

Không thông báo “bồi thường 380.000 đồng” bằng cách tự trừ 20.000 đồng COD thiếu khỏi 400.000 đồng. Nghĩa vụ chuyển tiền đã thu và nghĩa vụ bồi thường hàng là hai khoản khác nhau; mọi cấn trừ phải có căn cứ, thẩm quyền và chứng từ được chấp thuận.

### 6.5. Bộ quy tắc đầu ra và lý do thiết kế

BA có thể bàn giao bộ quy tắc dưới đây cho người xử lý khiếu nại và đội vận hành. Đây là đầu ra của đúng tình huống `VD-072`, không phải điều khoản mặc định của mọi dịch vụ.

| Mã quy tắc | Điều kiện đã kiểm chứng | Kết quả và căn cứ phải lưu |
|---|---|---|
| `TN-01` | `BG02` xác nhận nhận đúng hai kiện, có bảo lưu `K02` | Kho đích giữ hàng từ 11:00; ngoại lệ của `K02` vẫn liên kết `BG02`, không chuyển thành nhận bình thường |
| `TN-02` | `EX02` xảy ra 11:05, thời gian ngoại tuyến hợp lệ, đồng bộ trong ngày | Đạt nghĩa vụ thông báo 30 phút vì chênh thời gian thực hiện là 5 phút; giữ cả 11:05 và 11:36 để truy xét |
| `TN-03` | POD `LG01` xác nhận giao `K01`, từ chối `K02`, thu 720.000 đồng theo chính sách | Một lần giao hiệu lực; vận đơn giao một phần, `K01` đã giao, `K02` chưa giao; khoản phải nộp từ lần thu là 720.000 đồng |
| `TN-04` | Thiết bị gửi lại cùng mã `LG01`, cùng nội dung | Không thêm lần giao hay khoản thu; lưu dấu vết nhận bản lặp. Nếu cùng mã mà nội dung khác thì chuyển xác minh xung đột, không tự ghi đè |
| `TN-05` | `TIEN01` kiểm đếm hai phía nhận 700.000 đồng, chưa có chứng từ bổ sung | Mở dòng tra soát COD thiếu 20.000 đồng; không sửa POD hoặc phân bổ 480.000 đồng chưa thu của `K02` vào khoản thiếu |
| `TN-06` | Thẩm định xác nhận hỏng ở `BG01 → BG02`, đóng gói đạt, giá trị 480.000 đồng, thu hồi 80.000 đồng, không hỏng tăng thêm | Đề xuất bồi thường 400.000 đồng, có người duyệt; `VC-A` giải quyết với chủ hàng, truy hoàn `TC-B` theo hợp đồng nội bộ riêng |
| `TN-07` | Có phê duyệt bồi thường nhưng chưa có xác nhận thực hiện nghĩa vụ | Dòng hàng hỏng là đã phê duyệt, chưa phải đã chi; dòng COD còn mở. Chỉ đóng từng dòng khi có bằng chứng hoàn thành tương ứng |

**Ba quyết định thiết kế quan trọng:**

1. **Một dòng kết luận cho một nghĩa vụ:** tách hàng hỏng, SLA và tiền để một phát hiện về bao bì không trở thành chứng cứ cho thiếu tiền. Mỗi dòng giữ điều khoản, chứng cứ, người phụ trách và mức kết luận riêng.
2. **Xác nhận bàn giao theo phạm vi:** nhận có bảo lưu chuyển bên giữ mà không xóa tình trạng cũ. Nhờ đó vẫn theo dõi được nghĩa vụ bảo quản sau `BG02` và khả năng tổn thất tăng thêm, thay vì buộc chỉ một bên chịu mọi rủi ro.
3. **Kết quả nghiệp vụ không phụ thuộc thứ tự đồng bộ:** dùng mã sự kiện, phạm vi kiện và thời gian xảy ra đã kiểm chứng để nhận bản lặp và dựng diễn biến. Máy chủ nhận chậm không tạo thêm COD hay đảo ngược kết quả giao.

**Nhánh ngoại lệ cần chặn kết luận:** nếu ảnh tại `BG02` không xác minh được đúng niêm phong `K02`, `TN-06` chưa đủ điều kiện áp dụng. Hồ sơ giữ mức khoanh vùng sơ bộ, phân công đầu mối tra soát của `VC-A` xác minh mã kiện với hai phía trước hạn phản hồi theo hợp đồng; không thông báo đã phê duyệt bồi thường. Các kết quả giao và thu tiền đã được xác minh vẫn có thể giữ nguyên vì có phạm vi bằng chứng riêng.

## 7. Quy trình phân tích một hồ sơ trách nhiệm

Sơ đồ dưới đây biểu diễn luồng xử lý một dòng yêu cầu. Hồ sơ có nhiều dòng tổn thất chạy cùng cách phân tích nhưng không tự đóng tất cả khi một dòng đã hoàn tất.

```mermaid
flowchart TD
    A["Tiếp nhận yêu cầu theo kiện và loại tổn thất"] --> B["Khóa định danh và phiên bản thỏa thuận"]
    B --> C["Dựng chuỗi bàn giao từ quét mã, POD và bảng kê"]
    C --> D["Xác minh thời gian, bản lặp và phạm vi xác nhận"]
    D --> E{"Đủ bằng chứng khoanh nghĩa vụ?"}
    E -->|Chưa| F["Giao đầu mối bổ sung chứng cứ và giữ hạn phản hồi"]
    F --> D
    E -->|Đủ| G["Tách kết luận hàng, SLA và COD"]
    G --> H["Đề xuất trách nhiệm và chuyển đúng thẩm quyền"]
    H --> I["Phản hồi kết luận được duyệt và bước thực hiện"]
    I --> J{"Đã thực hiện đủ nghĩa vụ của dòng?"}
    J -->|Chưa| K["Giữ dòng mở và theo dõi chứng từ thực hiện"]
    K --> J
    J -->|Rồi| L["Đóng dòng và giữ lịch sử khiếu nghị"]
```

### Bước 1: Chốt phạm vi yêu cầu

Ghi rõ loại khiếu nại: chưa nhận hàng, thiếu kiện, hỏng hàng, giao sai, chậm giao, thu sai hay thiếu tiền đối soát. Tách nhiều dòng tổn thất trong cùng hồ sơ nếu cần. Kiểm tra người yêu cầu và thẩm quyền nhận kết quả, nhưng không thu thêm dữ liệu cá nhân không cần thiết.

### Bước 2: Khóa các định danh và điều khoản áp dụng

Liên kết đơn, vận đơn, kiện, lần giao, bảng kê bàn giao hàng và bảng kê COD. Xác định phiên bản dịch vụ và thỏa thuận đang áp dụng cho lô hàng. Nếu điều khoản mâu thuẫn hoặc chưa xác định được hiệu lực, chuyển người có thẩm quyền làm rõ thay vì tự chọn điều khoản có lợi cho một bên.

### Bước 3: Dựng lại chuỗi bàn giao thực tế

Đưa các sự kiện vào trục thời gian. Giữ cả thời gian xảy ra và thời gian nhận dữ liệu. Chỉ rõ điểm nào có xác nhận hai phía, điểm nào mới có ghi nhận một phía và điểm nào nhận có bảo lưu. Bản hiệu chỉnh phải liên kết bản cũ, người sửa, lý do và người duyệt.

### Bước 4: Khoanh khoảng và nghĩa vụ có thể bị vi phạm

Với hàng: dùng lần bình thường cuối cùng, lần bất thường đầu tiên và phạm vi kiểm tra tại từng điểm. Với tiền: dùng khoản phải thu hợp lệ, số đã thu được xác minh, các lần nộp tiền và đối soát chuyển trả. Với thời gian: dùng đúng đồng hồ SLA và điều kiện tạm dừng. Không dùng cùng một suy luận cho cả ba loại.

### Bước 5: Kiểm tra giả thuyết và bằng chứng trái chiều

Ví dụ cần bác bỏ hoặc xác nhận: quét nhầm mã, dùng ảnh của kiện khác, nhận bao chưa kiểm đếm kiện, hàng đã hỏng trước khi gửi, giảm COD đã được duyệt nhưng chưa đồng bộ, khách nhận một phần được phép, hoặc ghi có ngân hàng đến sau. Chỉ nêu giả thuyết liên quan, có đầu mối xác minh; không kéo dài hồ sơ bằng danh sách khả năng vô hạn.

### Bước 6: Ra quyết định theo đúng cấp độ

Có thể dùng các trạng thái xử lý:

- **Đang xác minh:** chưa đủ dữ liệu để khoanh khoảng hoặc nghĩa vụ.
- **Đã khoanh vùng sơ bộ:** có chặng nghi vấn và bên đang cung cấp bằng chứng.
- **Đề xuất trách nhiệm:** đã có lập luận, khoản tiền và căn cứ, chờ người có thẩm quyền duyệt.
- **Đã phê duyệt kết luận:** đủ căn cứ theo quy trình, đã ghi quyền khiếu nghị lại nếu có.
- **Đã thực hiện nghĩa vụ:** đã xác nhận trả tiền, điều chỉnh đối soát hoặc biện pháp khắc phục tương ứng.

Đây là trạng thái hồ sơ khiếu nại, không thay thế trạng thái hàng. Một hồ sơ có thể đã duyệt bồi thường trong khi kiện vẫn chờ hoàn; ngược lại, kiện đã hoàn không đồng nghĩa tiền bồi thường đã chi.

### Bước 7: Phản hồi và đóng từng phần đúng điều kiện

Phản hồi cần có đối tượng bị ảnh hưởng, kết luận, căn cứ đủ để hiểu, số tiền nếu đã duyệt và bước tiếp theo. Không chia sẻ chi tiết nội bộ hoặc dữ liệu người khác không cần thiết. Nếu phần hư hỏng đã kết luận còn COD chưa xong, chỉ đóng phần hư hỏng theo điều kiện của nó; hồ sơ tổng phải thể hiện phần COD còn mở.

## 8. Bảng quyết định cho các ngoại lệ thường gặp

| Dữ kiện quan sát | Cách xử lý trách nhiệm | Điều không được tự kết luận |
|---|---|---|
| Bên giao báo đủ, bên nhận chưa xác nhận | Kiểm tra thực nhận, chứng từ và quy tắc hiệu lực bàn giao; ghi khoảng chưa xác định | Đã chuyển trách nhiệm chỉ vì có quét xuất |
| Nhận đủ kiện nhưng có ghi chú móp | Chuyển quyền giữ theo thỏa thuận, giữ ngoại lệ cũ và khoanh chặng trước | Bên nhận đồng ý chịu mọi hư hỏng vì đã ký |
| Chỉ có tổng số kiện, thiếu mã kiện cụ thể | Đối chiếu bảng kê, bao chứa, kiểm đếm và bằng chứng nhận diện | Kiện đang khiếu nại chắc chắn nằm trong số đã nhận |
| Cùng sự kiện quét hoặc POD gửi lại | Nhận diện bản lặp, không tạo thêm hàng, lần giao hay tiền | Có hai lần thu COD vì có hai bản ghi |
| Hai sự kiện gần giống nhưng khác phạm vi | Kiểm tra mã kiện, lần giao, số tiền và bằng chứng trước khi gộp | Mọi sự kiện cùng phút đều là trùng |
| Dữ liệu đến sai thứ tự | Xác minh thời gian xảy ra, tính lại diễn biến hợp lệ, giữ lịch sử tiếp nhận | Trạng thái có thời gian máy chủ mới nhất luôn đúng |
| Mất mạng, có hồ sơ ngoại tuyến đủ bằng chứng | Xét theo ngoại lệ SLA đã thỏa thuận; đánh dấu đang chờ xác minh nếu chưa đủ | Mất mạng miễn mọi nghĩa vụ hoặc mặc định nhân viên báo sai |
| Khách nhận một phần được phép | Gắn POD, trạng thái và COD từng kiện; tổng hợp giao một phần | Toàn vận đơn giao thành công hoặc thất bại |
| POD ghi thu đủ, tiền thực nộp thiếu | Mở tra soát thu tiền và nộp tiền, kiểm tra giảm trừ và chứng từ các đợt | Đổ toàn bộ chênh cho khách hoặc tự trừ vào bồi thường |
| Không có quét trong thời gian dài | Mở tìm kiếm, xác định người giữ cuối cùng có căn cứ và kiểm tra điểm đứt | Mất hàng đã được chứng minh chỉ từ khoảng trống dữ liệu |

Quy tắc nhận diện bản lặp phải dựa trên định danh sự kiện hoặc tổ hợp dữ kiện đã thống nhất. Không chỉ dùng vận đơn vì một vận đơn có thể có nhiều kiện, nhiều lần giao và nhiều lần bàn giao hợp lệ.

## 9. Tiêu chí nghiệm thu cho vận hành và xử lý khiếu nại

Các tiêu chí dưới đây kiểm tra kết quả nghiệp vụ, không yêu cầu một kiến trúc công nghệ cụ thể.

| Tình huống kiểm tra | Kết quả cần quan sát |
|---|---|
| `BG02` nhận có bảo lưu, sau đó bàn giao cho nhân viên giao | Bên đang giữ thay đổi; ghi chú móp và nguồn chứng cứ vẫn truy được đến `K02` |
| Bản `LG01` đồng bộ hai lần | Chỉ một lần giao hiệu lực, COD đã thu vẫn là 720.000 đồng, không có hai khoản phải nộp |
| Quét đến kho được gửi lên sau POD nhưng xảy ra trước POD | Không lùi `K01` từ đã giao về đang tại kho; hồ sơ vẫn giải thích được thứ tự đồng bộ |
| `K01` giao, `K02` từ chối theo chính sách giao một phần | Tổng vận đơn là giao một phần; `K02` chưa giao, COD không cộng thêm 480.000 đồng |
| Ngoại lệ `EX02` xảy ra sau thực nhận 5 phút, đồng bộ sau 36 phút | Đánh giá quy tắc ngoại tuyến và độ tin cậy thời gian trước khi đánh dấu vi phạm SLA |
| Bảng kê thu 720.000 đồng, kiểm đếm nộp 700.000 đồng | Hiện khoản chênh 20.000 đồng riêng; không sửa số khách đã trả thành 700.000 đồng để làm khớp sổ |
| Có yêu cầu sửa POD từ giao đủ sang giao một phần | Giữ bản cũ, ghi lý do và phê duyệt; xác định ảnh hưởng tới trạng thái hàng, COD và hồ sơ đang xử lý |
| Nhãn hoàn đã được tạo nhưng kho chưa xác nhận nhận `K02` | Không coi kho đã giữ hàng, không đóng hoàn tất hoàn hàng chỉ theo nhãn |
| Người xử lý đề xuất bồi thường 400.000 đồng | Truy được điều khoản, giá trị hàng, giá trị thu hồi, bằng chứng và thẩm quyền; chưa coi đã chi tiền |
| Chặng nghi vấn thuộc đối tác `TC-B` | Khách vẫn có đầu mối `VC-A`; hồ sơ nội bộ không làm mất hạn phản hồi đối ngoại |

Ngoài kiểm tra từng ca, cần đối chiếu các bất biến vận hành: một kiện không đồng thời được xác nhận đang do hai bên giữ trong cùng khoảng mà không có ngoại lệ; nhận một kiện không tự tạo thêm một kiện; một lần thu hợp lệ không bị nhân đôi khi đồng bộ; tổng phân bổ COD cho các phần của đơn phải khớp nghĩa vụ đã được phê duyệt.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Kết luận nhân viên giao gây hỏng vì khách phát hiện lúc giao | Nhầm nơi phát hiện với nơi phát sinh, bỏ qua ngoại lệ đã ghi ở kho | Sai: “hỏng tại lần giao nên bên giao chịu”. Đúng: đối chiếu lần bình thường cuối, lần bất thường đầu và phạm vi kiểm tra để khoanh khoảng, chưa đủ thì giữ kết luận sơ bộ |
| Coi chữ ký nhận `K02` tại `BG02` là nhận hàng bình thường | Bỏ nội dung bảo lưu, làm mất căn cứ về hư hỏng đã tồn tại và gán sai nghĩa vụ | Lưu tình trạng theo kiện cùng phạm vi ký nhận; chuyển bên giữ sang kho nhưng tiếp tục mang ngoại lệ ép góc qua `BG03` |
| Lấy 11:36 trừ 11:00 để phạt SLA ngoại lệ | Trộn thời gian máy chủ nhận với thời gian thực hiện, khiến mất mạng bị coi là báo chậm | Kiểm chứng giờ ngoại tuyến 11:05, đối chiếu điều kiện đồng bộ trong ngày; tính 5 phút nếu đủ bằng chứng, chưa đủ thì yêu cầu xác minh thay vì tự miễn hoặc tự phạt |
| Tạo lần giao và tiền thu mới từ bản gửi lại `LG01` | Không nhận diện sự kiện lặp, gây tăng giả số lần giao và COD phải nộp | Khóa theo mã sự kiện và đối chiếu nội dung, kiện, lần giao; bản lặp cùng nội dung chỉ thêm dấu vết tiếp nhận, bản xung đột chuyển xử lý riêng |
| Gộp 480.000 đồng chưa thu của `K02` vào khoản thiếu tiền | Nhầm phân bổ COD của phần bị từ chối với tiền khách đã trả, dẫn đến truy thu sai | Tách “được phép thu”, “đã thu được xác minh”, “thực nộp”; chỉ tính thiếu 720.000 − 700.000 = 20.000 đồng trong ca gốc |
| Dùng giới hạn truy hoàn với `TC-B` để giảm tiền trả chủ hàng | Nhầm hợp đồng đối tác với hợp đồng khách, kéo dài hoặc làm sai phản hồi đối ngoại | Dẫn riêng điều khoản và phiên bản của từng hợp đồng; `VC-A` vẫn trả lời khách, khoản truy hoàn là dòng nội bộ chưa mặc định bằng tiền phải trả khách |
| Đóng toàn bộ khiếu nại ngay khi duyệt 400.000 đồng | Nhầm phê duyệt với thực hiện và bỏ sót COD còn mở, gây ngừng theo dõi nghĩa vụ | Dòng hàng hỏng chờ chứng từ chi hoặc khắc phục tương ứng; dòng COD tiếp tục tra soát 20.000 đồng, chỉ đóng hồ sơ tổng khi từng dòng đủ điều kiện |

## Bài thực hành

Làm theo thứ tự từ xác định trạng thái đến thiết kế nghiệm thu. Các bài độc lập, không cộng dồn dữ kiện. Bài 2–4 là ba biến thể của `VD-072`: chỉ thay dữ kiện được nêu, giữ các chính sách và dữ kiện còn lại của sản phẩm mẫu; không dùng giả định thẩm định cuối ở mục 6.4 để bỏ qua bằng chứng đang thiếu trong biến thể. Bài 1 và bài 5 có bộ dữ kiện riêng.

### Bài 1. Xác định đối tượng và khoản thu

**Đầu vào:** đơn `DH-310` có vận đơn `VD-310`, hai kiện hộp đựng gia dụng `KA-310` và `KB-310`, COD phân bổ lần lượt 300.000 và 200.000 đồng. Thỏa thuận giả định cho giao một phần theo kiện; bàn giao có hiệu lực khi bên nhận xác nhận thực nhận. Nhân viên đã nhận cả hai kiện từ kho. Lần giao `LG-310` có POD xác nhận khách nhận `KA-310`, trả 300.000 đồng, từ chối `KB-310`; nhân viên còn giữ kiện bị từ chối. Hệ thống đã tạo nhãn hoàn nhưng kho chưa nhận lại hàng. Chưa có bàn giao tiền.

**Đầu ra:** lập bảng gồm trạng thái vận đơn, kết quả từng kiện, bên đang giữ từng kiện, COD đã thu và khoản chưa thu. Giải thích có thể kết luận thiếu tiền hay hoàn hàng xong chưa.

### Bài 2. Biến thể A: thiếu chữ ký nhận tại kho đích

**Đầu vào:** `BG02` chỉ có quét của kho đích và ảnh góc thùng bị ép, chưa có xác nhận phía `TC-B`; chưa xác minh được kiện trong ảnh có đúng mã niêm phong hay không.

**Đầu ra:** viết kết luận sơ bộ tối đa bốn câu, trả lời đủ ba ý: có thể chốt `TC-B` chịu toàn bộ 400.000 đồng chưa; cần bổ sung bằng chứng nào trước tiên; bên nào tiếp tục trả lời chủ hàng.

### Bài 3. Biến thể B: có điều chỉnh COD nhưng chưa duyệt

**Đầu vào:** nhân viên giao nhập lý do “giảm 20.000 đồng theo khách yêu cầu”, không có chấp thuận của chủ hàng và người nhận vẫn xác nhận đã trả 720.000 đồng. Số thực nộp có kiểm đếm tại `TIEN01` vẫn là 700.000 đồng.

**Đầu ra:** lập bảng tách số khách đã trả, số thực nộp, yêu cầu điều chỉnh chưa duyệt và chênh lệch cần tra soát. Kết luận có được sửa nghĩa vụ phải nộp thành 700.000 đồng không, kèm điều kiện để một điều chỉnh có thể tác động nghĩa vụ.

### Bài 4. Biến thể C: kiện bình thường ở kho đích

**Đầu vào:** `BG02` xác nhận hai kiện bình thường theo phạm vi kiểm tra đã thống nhất. Trong biến thể này, `BG03` chỉ xác nhận số lượng, không có mô tả tình trạng hoặc bảo lưu cũ. Chỉ đến `LG01` mới có ảnh bao bì bị ép; chưa có kết quả chứng minh hư hỏng tiềm ẩn từ trước.

**Đầu ra:** xác định hai mốc khoanh khoảng điều tra, các bên có thời gian giữ hàng trong khoảng đó và ít nhất hai bằng chứng cần kiểm tra thêm. Giải thích vì sao chưa thể chỉ dựa vào lần giao để quy trách nhiệm cuối cùng cho nhân viên giao.

### Bài 5. Thiết kế nghiệm thu hồ sơ có đồng bộ muộn

**Đầu vào riêng:** `VD-550` gồm hai kiện đồ nhựa gia dụng `KH1`, `KH2`, COD phân bổ 240.000 và 160.000 đồng. Thỏa thuận giả định cho giao một phần; bên nhận xác nhận thực nhận là mốc chuyển giữ; ngoại lệ phải ghi trong 30 phút, chấp nhận ghi ngoại tuyến với thời gian đã xác minh và đồng bộ cùng ngày. Hãng `VC-C` tiếp nhận khiếu nại của chủ hàng. Tất cả mốc cùng ngày, múi giờ `UTC+7`:

- 09:00, kho gốc và trung chuyển xác nhận hai kiện bình thường.
- 10:00, kho đích xác nhận thực nhận cả hai, bảo lưu `KH2` bị ép góc; bản quét nhận chỉ đến máy chủ lúc 11:35.
- 10:10, kho ghi ngoại lệ `EX-550`; thời gian ngoại tuyến đã xác minh, bản ghi đến máy chủ lúc 12:00.
- 10:30, kho và nhân viên xác nhận bàn giao hai kiện, giữ nguyên bảo lưu `KH2`.
- 11:00, POD `LG-550` xác nhận khách nhận `KH1`, trả 240.000 đồng, từ chối `KH2`; hai bản cùng mã và nội dung đến máy chủ lúc 11:30 và 11:31.
- 16:00, bảng kê và kiểm đếm hai phía xác nhận thực nộp 235.000 đồng; không có giảm trừ hợp lệ hoặc lần nộp khác. Chưa có kết quả xác minh nguyên nhân hỏng bên trong `KH2`, chưa có phê duyệt tài chính hoặc chứng từ chi bồi thường.

**Đầu ra:** viết sáu tiêu chí Given–When–Then, lần lượt kiểm tra: bản POD lặp; quét đến kho đến muộn; SLA ngoại tuyến; trạng thái và COD khi giao một phần; khoản chênh tiền; điều kiện kết luận và đóng hồ sơ hỏng hàng. Nêu đầu mối phản hồi khi việc phân bổ nội bộ chưa rõ. Không suy ra tiền bồi thường từ COD của kiện bị từ chối.

<details>
<summary>Đáp án gợi ý cho Bài thực hành 1–5</summary>

**Bài 1:** vận đơn giao một phần; `KA-310` đã giao, do khách giữ; `KB-310` bị từ chối, do nhân viên giữ cho đến khi có bàn giao nhận lại hợp lệ. COD đã thu là 300.000 đồng, chưa thu 200.000 đồng của kiện bị từ chối. Chưa có bàn giao tiền hoặc hạn nộp trong đề nên chưa kết luận thiếu tiền; tạo nhãn không chứng minh kho đã nhận hàng, vì vậy chưa hoàn hàng xong. Kết luận đúng cần theo từng kiện thay vì gán “đã giao đủ” cho cả đơn.

**Bài 2:** chưa đủ để chốt `TC-B` chịu toàn bộ 400.000 đồng vì ảnh chưa gắn chắc với đúng kiện và xác nhận bàn giao còn thiếu. Ưu tiên xác minh mã kiện, mã niêm phong trong ảnh, bảng kê, phạm vi thực nhận, thời gian và chứng cứ từ cả hai phía. Giữ kết luận khoanh vùng sơ bộ, phân công bổ sung trước hạn phản hồi theo hợp đồng. `VC-A` vẫn là đầu mối trả lời chủ hàng, không đẩy việc tìm đối tác cho khách.

**Bài 3:** bảng đối chiếu phải có: khách trả đã xác minh 720.000 đồng; thực nộp 700.000 đồng; đề nghị giảm chưa duyệt 20.000 đồng; chênh cần tra soát 20.000 đồng. Không sửa nghĩa vụ phải nộp xuống 700.000 đồng chỉ từ lý do tự nhập vì yêu cầu giảm không phải bằng chứng khách trả ít hơn. Điều chỉnh chỉ ảnh hưởng nghĩa vụ sau khi có căn cứ, chấp thuận và chứng từ theo thẩm quyền; nếu dẫn tới hoàn tiền, phải xác minh cả việc thực hiện hoàn, không xóa khoản đã thu bằng cách sửa POD gốc.

**Bài 4:** trọng tâm là khoảng sau `BG02` đến `LG01`, gồm thời gian kho đích rồi nhân viên giao giữ hàng, đồng thời xét phạm vi mà xác nhận “bình thường” thực sự bao phủ. `BG03` chỉ xác nhận số lượng nên chưa đủ thu hẹp tổn thất về riêng nhân viên giao. Cần xem ảnh và niêm phong tại `BG02`/`BG03`, biên bản kiểm tra hoặc xếp dỡ tại kho, chứng cứ đóng gói và khả năng hư hỏng tiềm ẩn. Nơi phát hiện không chứng minh nơi gây hỏng; kết luận cuối cần đối chiếu bằng chứng trái chiều chứ không bỏ qua mốc bình thường mới.

**Bài 5:** sáu tiêu chí mẫu và đầu mối:

1. **Given** có POD `LG-550` hợp lệ, **When** nhận lại cùng mã và nội dung, **Then** chỉ có một lần giao và một khoản thu 240.000 đồng, lưu dấu vết gửi lại; vì bản lặp không phải giao dịch mới.
2. **Given** `KH1` đã giao lúc 11:00, **When** quét nhận kho xảy ra 10:00 đến máy chủ lúc 11:35, **Then** giữ kết quả đã giao và bổ sung diễn biến trước đó; vì thời gian đến máy chủ không làm thay đổi bên đang giữ thực tế.
3. **Given** thực nhận 10:00, **When** ngoại lệ xảy ra 10:10 có giờ ngoại tuyến đã xác minh và đồng bộ 12:00 cùng ngày, **Then** đạt quy tắc 30 phút; vì thời gian thực hiện chênh 10 phút, đủ điều kiện ngoại tuyến của đề.
4. **Given** cho phép giao một phần, **When** khách nhận `KH1` và từ chối `KH2`, **Then** vận đơn giao một phần, COD đã thu 240.000 đồng, 160.000 đồng chưa thu; vì không có giao nhận và trả tiền cho `KH2`.
5. **Given** xác minh đã thu 240.000 đồng, **When** thực nộp 235.000 đồng và không có khoản điều chỉnh hoặc nộp khác, **Then** mở tra soát thiếu 5.000 đồng riêng, không quy ngay trách nhiệm tài chính cá nhân; vì cần đúng quy trình xét duyệt trách nhiệm dù đã xác định khoản chênh.
6. **Given** mới có bảo lưu bao bì `KH2`, **When** chưa xác minh nguyên nhân hỏng và chưa có phê duyệt, **Then** giữ dòng hỏng hàng ở mức khoanh vùng sơ bộ, yêu cầu chứng cứ đúng kiện và nguyên nhân, chưa chốt số tiền hoặc đóng dòng. Nếu sau đó được duyệt, vẫn phải chờ bằng chứng thực hiện nghĩa vụ; vì tổn thất và chi trả là những điều kiện khác nhau.

`VC-C` tiếp tục phản hồi chủ hàng và giữ hạn theo thỏa thuận trong khi phân bổ nội bộ còn mở. COD 160.000 đồng chưa thu không đủ để xác định giá trị tổn thất hay mức bồi thường của `KH2`.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một quét xuất kho chưa đủ chứng minh bên nhận đã có quyền giữ hàng theo thỏa thuận của ví dụ?
2. Nhận có bảo lưu khác từ chối nhận như thế nào về bên đang giữ và ngoại lệ đã ghi?
3. Điều gì xảy ra nếu hai bản cùng mã sự kiện nhưng khác số tiền thu, thay vì giống toàn bộ nội dung?
4. Vì sao khoảng không có quét mới chỉ gợi ý cần tìm kiếm chứ chưa chứng minh mất hàng?
5. Vì sao hãng có thể phải tiếp tục trả lời khách dù chưa kết luận được nghĩa vụ của đối tác trung chuyển?
6. Một dòng bồi thường đã phê duyệt và một kiện đã hoàn về có đủ để kết luận toàn bộ hồ sơ đã hoàn thành không?

<details>
<summary>Đáp án gợi ý cho Câu hỏi tự kiểm tra 1–6</summary>

1. Quét xuất mới là ghi nhận một phía; thỏa thuận của ví dụ cần bên nhận xác nhận đúng kiện, số lượng và tình trạng. Thiếu phạm vi thực nhận thì chưa xác định được mốc chuyển giữ chỉ bằng bản quét đó.
2. Nhận có bảo lưu vẫn là thực nhận và chuyển bên giữ nếu đáp ứng điều kiện thỏa thuận, nhưng không xóa bất thường đã tồn tại. Từ chối nhận không tự tạo bàn giao cho người từ chối; phải kiểm tra ai thực tế còn giữ và chứng từ xử lý tiếp theo.
3. Đó là xung đột nội dung cần xác minh, chưa phải bản lặp có thể bỏ qua hoặc khoản thu mới. Giữ cả dấu vết và khóa ảnh hưởng cộng tiền cho đến khi bản hiệu lực được xác nhận, vì tự ghi đè có thể làm mất chứng cứ hoặc sai COD.
4. Khoảng trống có thể do mất mạng, quét thiếu hoặc bàn giao chưa khớp chứng từ. Phải tìm theo bên giữ cuối có căn cứ và điểm đứt để xác định hàng còn hay mất; không biến thiếu dữ liệu thành kết luận tổn thất vật lý.
5. Nghĩa vụ với khách và truy trách nhiệm đối tác theo hai quan hệ hợp đồng khác nhau. Nếu không có điều khoản cho phép dừng hạn, việc chờ nội bộ không xóa nghĩa vụ phản hồi đối ngoại của hãng.
6. Chưa đủ: cần chứng từ thực hiện bồi thường và xác nhận hoàn thành các nghĩa vụ khác, gồm COD nếu còn mở. Phê duyệt tiền, nhận lại kiện và chi trả là các kết quả khác nhau, nên đóng từng dòng theo đúng bằng chứng hoàn tất.

</details>

## Checklist nghiệm thu

- [ ] Mỗi dòng khiếu nại xác định được vận đơn, kiện, loại tổn thất và phiên bản thỏa thuận áp dụng.
- [ ] Mỗi lần bàn giao dùng làm căn cứ có bên giao, bên nhận, phạm vi xác nhận, tình trạng và bằng chứng liên kết đúng kiện.
- [ ] Ghi chú nhận có bảo lưu còn truy được qua chặng sau; thay bên giữ không xóa ngoại lệ cũ.
- [ ] Chuỗi sự kiện giữ cả thời gian xảy ra và máy chủ nhận, có cách xác minh thời gian ngoại tuyến trước khi tính SLA.
- [ ] Gửi lại cùng mã và nội dung không tăng số kiện, lần giao hoặc COD; cùng mã khác nội dung được chuyển xác minh xung đột.
- [ ] Quét đến muộn không làm lùi kiện đã giao nếu thời gian xảy ra trước POD đã được xác minh.
- [ ] Giao một phần chỉ được áp dụng khi thỏa thuận cho phép; POD, trạng thái và COD khớp kết quả từng kiện.
- [ ] Đối chiếu được tiền phải thu, đã thu, thực nộp và điều chỉnh hợp lệ; COD chưa thu không bị ghi thành tiền thất thoát.
- [ ] Tính tổn thất hàng có căn cứ giá trị, thu hồi, giới hạn giả định và thẩm quyền; không tự cấn trừ với chênh COD.
- [ ] Kết luận sơ bộ nêu rõ bằng chứng còn thiếu, đầu mối bổ sung và hạn phản hồi theo thỏa thuận, không gán lỗi cuối khi thiếu căn cứ.
- [ ] Đóng từng dòng chỉ khi đủ chứng cứ thực hiện nghĩa vụ; hồ sơ tổng vẫn chỉ rõ dòng chưa hoàn tất và đầu mối đối ngoại.
- [ ] Hồ sơ chia sẻ chỉ chứa bằng chứng được phép, che dữ liệu không cần thiết và giữ lịch sử hiệu chỉnh thay vì sửa bản gốc.

## Kết luận

Một kết luận trách nhiệm tốt không bắt đầu bằng tên phòng ban. Nó bắt đầu bằng đúng kiện, đúng nghĩa vụ và đúng khoảng bàn giao. Nhật ký quét giúp dựng hành trình; xác nhận bàn giao cho biết phạm vi chấp nhận; POD cho biết phần đã giao; bảng kê COD cho biết đường đi của tiền. Thỏa thuận dịch vụ quyết định cách các bằng chứng đó được dùng để xác định nghĩa vụ và khoản xử lý.

Khi chưa đủ bằng chứng, cần nói rõ phần chưa biết, bên đang xác minh và mốc xử lý tiếp theo. Khi đã đủ, phải tách được trách nhiệm đối ngoại, phân bổ nội bộ, tổn thất hàng và chênh lệch tiền. Cách tách này giúp giải quyết khiếu nại đúng đối tượng mà không biến một lỗi quét, một bản đồng bộ muộn hay một kiện bị từ chối thành kết luận sai cho cả đơn hàng.

## Tài liệu tham khảo

- [GS1 — EPCIS Standard](https://ref.gs1.org/standards/epcis/): tra cứu mô hình sự kiện về đối tượng, thời gian, địa điểm và bước nghiệp vụ để đối chiếu nhật ký bàn giao. Chuẩn dữ liệu hỗ trợ truy vết, không tự quyết định bên chịu trách nhiệm tài chính.
- [FIATA — Updates Model Rules on Freight Forwarding Services](https://fiata.org/n/model-rules-on-freight-forwarding-services-update/): giới thiệu bộ quy tắc mẫu và các nhóm nội dung về cơ sở trách nhiệm, loại trừ, giới hạn trách nhiệm; dùng định hướng đọc điều khoản giao nhận, không coi là điều khoản tự động áp dụng cho ca giả định.
- [ICC Academy — Incoterms® 2020: New Rules, Old Problems](https://academy.iccwbo.org/incoterms/article/incoterms-2020-new-rules-old-problems/): tra cứu sự phân biệt giữa quy tắc trong quan hệ mua bán, chuyển quyền sở hữu và hợp đồng vận chuyển; tránh lấy phân bổ rủi ro người bán–người mua thay cho nghĩa vụ của hãng với khách.

Các mốc 30 phút, giới hạn 500.000 đồng mỗi kiện và cách phân bổ COD trong `VD-072` chỉ là điều khoản của ví dụ. Khi áp dụng vào nghiệp vụ thật phải xác minh thỏa thuận có hiệu lực và quy định bắt buộc liên quan với bộ phận có thẩm quyền; không lấy nguồn tham khảo thay cho bước này.
