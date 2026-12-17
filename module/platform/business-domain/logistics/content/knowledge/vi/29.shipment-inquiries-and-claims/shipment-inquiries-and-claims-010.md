# Thực hành giải quyết khiếu nại đã thu COD nhưng chủ hàng chưa nhận tiền

> **Trọng tâm bài học:** Tra soát khiếu nại COD bằng cách nối lần giao, lần thu, bảng kê bàn giao tiền, dòng công nợ và kết quả ngân hàng của đúng chủ hàng. **Nguyên tắc cốt lõi:** Chỉ giảm nghĩa vụ khi có bằng chứng thanh toán hợp lệ; quét trùng, nhãn giao sai và thiếu tiền bàn giao nội bộ không được làm tăng hoặc giảm tùy tiện khoản phải trả chủ hàng.

## Mục tiêu học tập

- Phân biệt đơn hàng, kiện hàng, vận đơn, lần giao, lần thu và lần chuyển tiền khi lập hồ sơ tra soát COD.
- Tính riêng COD thực thu, tiền thủ quỹ thực nhận, tiền ròng phải trả, tiền đã ghi có và phần còn quá hạn tại một mốc chốt.
- Xử lý quét trùng, mất kết nối, sự kiện đến sai thứ tự và giao một phần mà vẫn bảo toàn bằng chứng gốc.
- Thiết kế điều kiện tạo lệnh chuyển thay thế, sửa thông tin thụ hưởng và đóng khiếu nại mà không trả trùng hoặc khấu trừ phí lặp.
- Viết tiêu chí nghiệm thu kiểm chứng được cả trạng thái giao nhận, dòng tiền, trách nhiệm bàn giao và phạm vi dữ liệu được chia sẻ.

## Tình huống cần giải quyết

Một chủ hàng phản ánh: “Hệ thống đã báo giao hàng, người nhận đã trả tiền, nhưng tôi chưa nhận đủ COD”. Nếu chỉ kiểm tra trạng thái `Đã giao` hoặc trạng thái `Đã thanh toán` trên một màn hình, nhân viên có thể trả lời sai, thu hồi nhầm tiền từ người nhận hoặc chuyển tiền lần thứ hai.

Bài thực hành này đi theo dòng vận hành từ lần giao, bằng chứng thu tiền, bàn giao tiền tại bưu cục, ghi nhận nghĩa vụ COD đến chuyển tiền cho chủ hàng. Mục tiêu là xác định **tiền nào thực sự đã thu, tiền nào phải trả, tiền nào đã trả thành công và phần còn lại đang mắc ở đâu**. Các khái niệm phân tích nghiệp vụ nền tảng được giả định đã học; trọng tâm ở đây là quy tắc và bằng chứng đặc thù logistics.

Toàn bộ mã, số tiền, thời điểm và chính sách dưới đây là **dữ liệu giả lập để học**, không phải chính sách mặc định của mọi doanh nghiệp hay căn cứ pháp lý. Hàng hóa trong tình huống là hàng tiêu dùng thông thường; người xử lý được phép truy cập các bản ghi liên quan.

## 1. Tách đúng đối tượng trước khi tra soát

| Đối tượng | Ý nghĩa trong bài | Không được suy diễn |
|---|---|---|
| Đơn hàng | Giao dịch bán hàng của chủ hàng; quy định hàng và số tiền cần thu | Một đơn hàng không nhất thiết chỉ có một kiện hoặc một vận đơn |
| Kiện hàng | Đơn vị vật lý có mã riêng để quét, bàn giao và giao nhận | Giao một kiện không chứng minh mọi kiện của đơn đã giao |
| Vận đơn | Hồ sơ vận chuyển liên kết đơn hàng, kiện hàng, người nhận và dịch vụ COD | Trạng thái vận đơn không tự chứng minh ngân hàng đã ghi có cho chủ hàng |
| Lần giao | Một lần nhân viên thực hiện giao tại điểm nhận, có thời điểm và kết quả | Giao lại không mặc nhiên tạo thêm một lần thu toàn bộ COD |
| Lần thu tiền | Một nghiệp vụ thu thực tế, có mã, số tiền và bằng chứng | Quét lại hoặc đồng bộ lại không tạo thêm tiền đã thu |
| Nghĩa vụ thanh toán COD | Khoản phải thanh toán cho đúng chủ hàng sau khi áp dụng các khoản khấu trừ được phép | Không đồng nhất với số tiền đang nằm tại bưu cục |
| Lần chuyển tiền | Một yêu cầu chuyển tiền ngân hàng, có mã và kết quả riêng | Gửi lệnh thành công về kỹ thuật chưa có nghĩa người thụ hưởng đã nhận tiền |

Cấu trúc tham chiếu cần đi được hai chiều:

```text
Chủ hàng → Đơn hàng → Vận đơn → Kiện hàng
                            → Lần giao → Lần thu tiền → POD/biên nhận
Lần thu tiền → Bảng kê bàn giao tiền → Phiếu thu bưu cục
Lần thu tiền → Dòng công nợ COD → Dòng bảng kê thanh toán
                                → Lần chuyển tiền → Kết quả ngân hàng
```

POD là bằng chứng giao hàng, chẳng hạn xác nhận điện tử có mã kiện, thời điểm, kết quả và thông tin thu tiền. POD ghi nhận giao hàng nhưng không có số tiền hoặc không liên kết được lần thu chưa đủ để khẳng định số tiền thực thu. Tương tự, bảng kê do nhân viên tự lập chỉ là số tiền khai nộp; phải đối chiếu thêm số tiền thủ quỹ thực nhận.

## 2. Hồ sơ bài tập: khiếu nại KN-046

### 2.1. Mốc chốt và yêu cầu của chủ hàng

Lúc **10:00 ngày 12/08/N**, chủ hàng `CH-MINH` gửi khiếu nại `KN-046`, cho rằng chưa nhận **4.280.000 đồng** COD của bốn vận đơn bên dưới. Mọi ngày trong hồ sơ đều là ngày vận hành và thanh toán ngân hàng của tình huống giả lập; tất cả thời điểm dùng cùng một múi giờ. Hãy chốt số liệu tại mốc này, không tự coi một kết quả xảy ra sau đó là bằng chứng đã có.

| Đơn hàng | Vận đơn | Kiện hàng | COD theo chỉ thị ban đầu | Phản ánh của chủ hàng |
|---|---|---|---:|---|
| DH-101 | VD-101 | K-101 | 1.200.000 | Hàng đã giao, chưa thấy tiền |
| DH-102 | VD-102 | K-102 | 980.000 | Người nhận xác nhận đã trả tiền |
| DH-103 | VD-103 | K-103A, K-103B | 1.500.000 | Màn hình vận đơn báo đã giao toàn bộ |
| DH-104 | VD-104 | K-104 | 600.000 | POD ghi đã thu đủ |
| **Tổng chủ hàng yêu cầu kiểm tra** | | | **4.280.000** | Chưa trừ phí |

Bốn vận đơn thuộc đúng `CH-MINH`. Trong bài này mỗi đơn chỉ có một vận đơn, nhưng đó là dữ kiện của tình huống, không phải quy tắc thiết kế chung.

### 2.2. Chính sách áp dụng riêng cho bài tập

- Các lần thu có bằng chứng hợp lệ và được ghi nhận vào sổ COD trước **18:00 ngày D** phải được thanh toán chậm nhất **17:00 ngày D+1**. Chỉ thị và bằng chứng ở đây đã đủ điều kiện kiểm tra trong các ngày nêu dưới đây.
- Mỗi vận đơn có phát sinh giao hàng và thu tiền chịu **20.000 đồng phí dịch vụ**, khấu trừ đúng một lần vào COD. Mức này là khoản khấu trừ cuối cùng trong bài; không có thuế, phí ngân hàng, phí hoàn hàng hoặc khoản bù trừ nào khác cần cộng thêm. VD-103 giao một phần vẫn chỉ khấu trừ 20.000 đồng.
- VD-103 được chủ hàng cho phép giao, thu COD và thanh toán theo từng phần: K-103A là **900.000 đồng**, K-103B là **600.000 đồng**. Chỉ thị này có trước lần giao và không bị sửa sau khi giao.
- Khi đã xác minh người nhận trả tiền hợp lệ, chênh lệch nhân viên bàn giao tiền là vấn đề thu hồi nội bộ của đơn vị vận chuyển. Trong chính sách giả lập này, không giữ lại khoản phải trả chủ hàng chỉ vì nhân viên nộp thiếu.
- Chỉ kết luận một lần chuyển tiền đã hoàn thành nghĩa vụ khi có kết quả ngân hàng đủ xác định tiền đã đến đúng tài khoản thụ hưởng. `Đã tạo lệnh`, `Đã gửi` hoặc `Đang xử lý` chưa đủ.
- Lệnh bị ngân hàng từ chối chỉ được lập lại sau khi xác minh thông tin thụ hưởng qua kênh đã đăng ký, có phê duyệt sửa và biết chắc kết quả cuối của lệnh cũ. Người thay đổi tài khoản không tự phê duyệt thay đổi đó.

Những quy tắc này là đầu vào để giải bài, không phải nội dung người học được tùy ý thay nhằm làm khớp số tiền.

### 2.3. Bộ bằng chứng tại mốc chốt

| Vận đơn | Bằng chứng giao và thu | Bàn giao tiền thực tế | Sổ COD và thanh toán |
|---|---|---|---|
| VD-101 | Lần giao LG-101 ngày 09/08; POD và biên nhận TN-101 cùng xác nhận thu tiền mặt 1.200.000 | Thủ quỹ xác nhận nhận đủ 1.200.000 theo BK-101 | Ghi sổ 09/08 lúc 16:20; bảng kê TT-10: COD 1.200.000, phí 20.000, chuyển ròng 1.180.000; ngân hàng xác nhận ghi có ngày 10/08 lúc 16:00, mã NH-101, đúng tài khoản đã đăng ký của CH-MINH |
| VD-102 | LG-102 ngày 10/08 lúc 17:20; POD và TN-102 xác nhận thu tiền mặt 980.000; thiết bị mất kết nối ngắn | Thủ quỹ nhận đủ 980.000 theo BK-102 | Một dòng thu hợp lệ 980.000 được ghi sổ 10/08 lúc 17:35; TT-11-102 có phí 20.000, chuyển ròng 960.000; NH-102 bị từ chối cuối cùng ngày 11/08 lúc 16:35 vì tài khoản cũ đã đóng. Ngân hàng xác nhận lệnh chưa ghi nợ và không phát sinh ghi có |
| VD-103 | LG-103 ngày 11/08; K-103A giao thành công, TN-103 thu 900.000; K-103B bị người nhận từ chối và chưa thu 600.000; POD ghi kết quả theo kiện | Thủ quỹ nhận 900.000 theo BK-103 | Ghi sổ hợp lệ 900.000 ngày 11/08 lúc 17:30; phí 20.000; dòng chuyển ròng 880.000 đã vào hàng đợi thanh toán ngày 12/08, chưa có lệnh ngân hàng tại 10:00 |
| VD-104 | LG-104 ngày 11/08 lúc 16:15; POD và TN-104 xác nhận người nhận đã trả tiền mặt 600.000 | Bảng kê nhân viên khai thu 600.000, nhưng thủ quỹ chỉ thực nhận 400.000 theo BK-104; nhân viên xác nhận còn thiếu nộp 200.000 | Ghi sổ số đã thu hợp lệ 600.000 ngày 11/08 lúc 17:40; phí 20.000; dòng chuyển ròng 580.000 vào hàng đợi ngày 12/08, chưa có lệnh ngân hàng tại 10:00 |

Mã NH-101 được truy xuất từ dòng bảng kê của đúng chủ hàng, không chỉ từ tổng tiền trích nợ tài khoản của đơn vị vận chuyển. Dữ liệu ngân hàng đã được che bớt số tài khoản khi đưa vào hồ sơ khiếu nại. Việc chủ hàng nói “chưa thấy tiền” vẫn cần được phản hồi bằng đối chiếu cụ thể, nhưng không làm mất hiệu lực của chứng từ ghi có hợp lệ đã xác minh.

### 2.4. Nhật ký quét mã có lỗi cần xử lý

| Mã sự kiện | Đối tượng | Thời điểm nghiệp vụ | Thời điểm máy chủ nhận | Nội dung |
|---|---|---|---|---|
| E-102-C | TN-102, VD-102, K-102, LG-102 | 10/08 17:20 | 10/08 17:32 | Thu tiền 980.000; đồng bộ sau mất kết nối |
| E-102-C, truyền lại | Cùng mã lần thu và cùng nội dung | 10/08 17:20 | 10/08 17:33 | Thiết bị gửi lại do chưa nhận được xác nhận |
| E-103-B | VD-103, K-103B, LG-103 | 11/08 14:59 | 11/08 16:00 | Người nhận từ chối kiện B; COD thực thu 0 |
| E-103-A | VD-103, K-103A, LG-103 | 11/08 15:01 | 11/08 15:03 | Giao kiện A, thu 900.000 theo TN-103 |
| E-103-SUM | Tổng hợp VD-103 | 11/08 15:05 | 11/08 15:05 | Màn hình vận đơn bị cập nhật thành “Đã giao toàn bộ” do lấy kết quả một kiện làm kết quả cả vận đơn; không có lần thu hay POD mới |

K-103B đang trong luồng hoàn; chưa có sự kiện hoàn tất hoàn hàng. Không được sửa thành “đã hoàn” chỉ để kết thúc tra soát. Dữ liệu giao từng kiện và lần thu đã được kiểm chứng, trong khi trạng thái tổng hợp trên màn hình đang sai.

### 2.5. Nhiệm vụ của người học

Trước khi đọc phần đối chiếu, hãy lập một hồ sơ giải quyết gồm:

1. Bảng nối bốn vận đơn với lần giao, lần thu, chứng từ nộp tiền và kết quả chuyển tiền.
2. Bốn tổng riêng: COD thực thu hợp lệ, tiền thủ quỹ nhận, tiền ròng phải trả chủ hàng và tiền ròng chủ hàng đã nhận.
3. Số tiền còn phải thanh toán, phần đã quá hạn tại 10:00 ngày 12/08 và nguyên nhân của từng phần chưa thanh toán.
4. Cách xử lý quét trùng, sự kiện đến muộn, giao một phần và chênh lệch nộp tiền mà không làm mất dấu vết.
5. Hành động tiếp theo, bộ phận chịu trách nhiệm và bằng chứng cần có để đóng khiếu nại.
6. Tiêu chí nghiệm thu đủ để kiểm tra bản sửa vận hành hoặc hệ thống.

Không kết luận nhân viên chiếm dụng tiền chỉ từ một dòng chênh lệch. Trong dữ liệu này có bằng chứng nộp thiếu; việc xác định nguyên nhân và trách nhiệm tiếp theo thuộc hồ sơ xử lý nội bộ.

## 3. Cách tổ chức tra soát tại thời điểm tiếp nhận

### 3.1. Tiếp nhận đúng phạm vi, không yêu cầu người nhận trả lại

Nhân viên chăm sóc chủ hàng mở KN-046 với mốc chốt, danh sách vận đơn, số tiền phản ánh và cách liên hệ đã xác thực. Chủ hàng không cần gửi lại toàn bộ thông tin người nhận nếu các mã vận đơn đã đủ tra cứu. Người xử lý chỉ được xem dữ liệu thuộc bốn vận đơn này và các dòng thanh toán liên quan.

Ngay khi tiếp nhận, phải kiểm tra liệu có khiếu nại khác đang mở cho cùng dòng COD hay không. Nếu có, liên kết hồ sơ thay vì tạo hai yêu cầu chi tiền. Không yêu cầu người nhận thanh toán COD lần nữa vì bưu cục nộp thiếu hoặc ngân hàng chưa chuyển cho chủ hàng.

### 3.2. Chốt ảnh chụp bằng chứng, không đóng băng vận hành

Ghi rõ thời điểm xuất bảng kê và phiên bản từng dòng dữ liệu. Bưu cục vẫn có thể xử lý hoàn hàng, kế toán vẫn có thể chạy lịch thanh toán bình thường. Hồ sơ khiếu nại phải ghi nhận các thay đổi mới như một diễn biến sau mốc chốt; không ghi đè ảnh chụp ban đầu.

Nếu một dòng đang bị nghi thanh toán trùng, có thể chặn tạo **lệnh bổ sung cho đúng dòng đó** trong khi xác minh. Không khóa cả tài khoản chủ hàng hoặc dừng mọi vận đơn không liên quan. Phải có người chịu trách nhiệm xem lại chặn thanh toán để tránh biến biện pháp kiểm soát thành nguyên nhân chậm tiền mới.

### 3.3. Đối chiếu theo từng lớp bằng chứng

Thứ tự này giúp tìm điểm đứt trong dòng tiền, không phải bảng xếp hạng tuyệt đối cho mọi nguồn:

1. **Có được phép thu và thu bao nhiêu?** Đọc chỉ thị COD, thay đổi được duyệt trước giao, quy định giao một phần.
2. **Đã giao gì, thực thu bao nhiêu?** Nối mã kiện, lần giao, POD và biên nhận thu tiền; kiểm tra xác nhận của người nhận nếu bằng chứng còn mâu thuẫn.
3. **Ai đang giữ tiền?** So sánh bảng kê khai nộp với phiếu thủ quỹ nhận, biên bản chênh lệch và bằng chứng nộp ngân hàng nếu có.
4. **Đã hình thành công nợ thế nào?** Kiểm tra dòng COD, phí được phép, ngày đủ điều kiện và kỳ thanh toán.
5. **Tiền đã đến chủ hàng chưa?** Nối dòng bảng kê với lệnh ngân hàng và kết quả cuối; một giao dịch tổng gộp phải truy được các dòng cấu thành.

Khi hai nguồn mâu thuẫn, đánh dấu đúng khoản tiền cần xác minh và giao người bổ sung bằng chứng. Không tự chọn nguồn có số khớp với phản ánh để “làm sạch” hồ sơ.

## 4. Phần tự đối chiếu: xác định số tiền đúng

### 4.1. Đừng bắt đầu từ con số 4.280.000 đồng để tạo công nợ

Đó là tổng COD ban đầu của bốn vận đơn, chưa phải tổng thu thực tế. Với VD-103, chỉ K-103A có lần thu 900.000 đồng; 600.000 đồng của K-103B chưa thu. Vì vậy:

```text
COD theo yêu cầu tra soát                  4.280.000
Trừ COD của K-103B chưa thu                  600.000
COD thực thu hợp lệ                       3.680.000 đồng
```

Không gọi 600.000 đồng này là “ngân hàng giữ” hoặc “đơn vị vận chuyển nợ chủ hàng”. Nếu sau đó kiện B được giao và thu tiền thật, phải có lần giao/lần thu mới để ghi nhận nghĩa vụ mới; bài tập chưa có sự kiện đó.

### 4.2. Bảng đối chiếu công nợ cho chủ hàng

| Vận đơn | COD thực thu hợp lệ | Phí đã thỏa thuận | Ròng phải trả | Đã ghi có cho chủ hàng | Ròng còn phải trả tại mốc chốt |
|---|---:|---:|---:|---:|---:|
| VD-101 | 1.200.000 | 20.000 | 1.180.000 | 1.180.000 | 0 |
| VD-102 | 980.000 | 20.000 | 960.000 | 0 | 960.000 |
| VD-103 | 900.000 | 20.000 | 880.000 | 0 | 880.000 |
| VD-104 | 600.000 | 20.000 | 580.000 | 0 | 580.000 |
| **Tổng** | **3.680.000** | **80.000** | **3.600.000** | **1.180.000** | **2.420.000** |

Trong bài, không có điều chỉnh hoặc hoàn trả sau thanh toán, nên dùng được công thức:

```text
Ròng phải trả = COD thực thu hợp lệ − Phí được phép khấu trừ
Còn phải trả = Ròng phải trả − Số đã ghi có hợp lệ cho chủ hàng

3.680.000 − 80.000 − 1.180.000 = 2.420.000 đồng
```

Tổng thu, phí và chuyển tiền là ba đại lượng khác nhau. Không trừ 80.000 đồng thêm một lần nữa khỏi 2.420.000 đồng vì phí đã nằm trong từng số ròng.

### 4.3. Đối chiếu trách nhiệm giữ tiền

| Vận đơn | Đã thu từ người nhận | Thủ quỹ đã nhận | Chênh lệch chưa nộp |
|---|---:|---:|---:|
| VD-101 | 1.200.000 | 1.200.000 | 0 |
| VD-102 | 980.000 | 980.000 | 0 |
| VD-103 | 900.000 | 900.000 | 0 |
| VD-104 | 600.000 | 400.000 | 200.000 |
| **Tổng** | **3.680.000** | **3.480.000** | **200.000** |

Chênh lệch 200.000 đồng phải mở hồ sơ nội bộ gắn BK-104, người bàn giao, người nhận tiền và thời điểm. Không được:

- Đổi số “người nhận đã trả” của VD-104 từ 600.000 xuống 400.000 để khớp quỹ.
- Cộng 200.000 đồng vào 2.420.000 đồng còn phải trả, vì nó đã nằm trong COD 600.000 đồng của VD-104.
- Trừ 200.000 đồng khỏi khoản trả cho CH-MINH, vì chính sách tình huống không cho phép chuyển rủi ro nộp thiếu sang chủ hàng.
- Dùng tổng tiền thủ quỹ đang giữ để suy ra số chủ hàng đã nhận. Các giao dịch chuyển ngân hàng được đối chiếu ở lớp riêng.

### 4.4. Phần nào đã quá hạn?

| Khoản còn phải trả | Hạn theo chính sách | Kết luận tại 12/08 10:00 |
|---|---|---|
| VD-102: 960.000 | 11/08 17:00 | Đã quá hạn; lệnh cũ bị từ chối, chưa có lần chuyển thành công thay thế |
| VD-103: 880.000 | 12/08 17:00 | Chưa quá hạn; đang chờ kỳ chuyển hợp lệ |
| VD-104: 580.000 | 12/08 17:00 | Chưa quá hạn; chênh lệch nội bộ không làm đổi hạn trả chủ hàng |

Như vậy, **còn phải thanh toán 2.420.000 đồng**, trong đó **960.000 đồng đã quá hạn** và **1.460.000 đồng đến hạn trong ngày**. “Chủ hàng chưa nhận tiền” là phản ánh đúng về các khoản này, nhưng không đồng nghĩa toàn bộ 2.420.000 đồng đều chậm hạn tại thời điểm tiếp nhận.

VD-101 đã được ghi có 1.180.000 đồng. Cần gửi bảng kê đối chiếu và mã tham chiếu phù hợp để chủ hàng nhận diện, không hứa chuyển lại khoản này. Nếu chủ hàng đưa ra chứng cứ mới cho thấy ghi có sai người hưởng hoặc đã bị hoàn trả, mở lại xác minh giao dịch đó thay vì bỏ qua chỉ vì màn hình từng báo thành công.

## 5. Xử lý bốn sai lệch vận hành cốt lõi

### 5.1. Mất kết nối và quét trùng ở VD-102

Hai bản tin E-102-C biểu diễn cùng một lần thu TN-102, không phải hai lần thu 980.000 đồng. Hệ thống phải nhận diện việc gửi lại bằng mã sự kiện hoặc mã nghiệp vụ ổn định từ thiết bị. Bản tin lặp có thể được ghi vào nhật ký tiếp nhận, nhưng không tạo thêm dòng thu, dòng công nợ hay phí.

Không dùng duy nhất mã vận đơn làm khóa chống trùng: một vận đơn có thể được phép thu nhiều phần ở các lần giao khác nhau. Cần liên kết mã lần thu, loại nghiệp vụ và phạm vi tiền; đồng thời phát hiện xung đột nếu cùng mã được gửi lại với số tiền khác.

Tác động đến vận hành: nhân viên có thể tiếp tục giao khi mất kết nối trong phạm vi quy trình cho phép, thấy rõ bản ghi đang chờ xác nhận và không phải thu tiền lại để tạo sự kiện mới. Nếu bản ghi chưa về máy chủ, trạng thái phải là “chưa xác minh đủ dữ liệu”, không tự coi là chưa thu hoặc tự chuyển tiền từ ảnh chụp không đối chiếu.

### 5.2. Giao một phần ở VD-103

K-103A và K-103B có kết quả khác nhau trong LG-103. Trạng thái tổng hợp đúng của vận đơn tại mốc chốt là **giao một phần**, kèm K-103B trong luồng hoàn chưa hoàn tất. Tiền đã thu là 900.000 đồng, không phụ thuộc vào nhãn sai “Đã giao toàn bộ”.

Bản sửa phải tính kết quả tổng hợp từ các kiện và chỉ thị giao hợp lệ. Không lấy một lần quét thành công của một kiện để đánh dấu cả vận đơn. Mặt khác, cũng không chờ kiện B hoàn về kho mới thừa nhận khoản thu hợp lệ của kiện A, vì bài đã cho phép thanh toán theo phần.

### 5.3. Cập nhật sai thứ tự

E-103-B xảy ra lúc 14:59 nhưng máy chủ nhận lúc 16:00, sau sự kiện giao kiện A. Nếu áp dụng “bản tin nhận cuối cùng thắng”, hệ thống có thể hạ cả vận đơn thành giao thất bại hoặc xóa số đã thu.

Cần giữ cả thời điểm nghiệp vụ và thời điểm tiếp nhận; áp dụng sự kiện đúng kiện, đúng lần giao và theo quy tắc chuyển trạng thái. Không chỉ sắp xếp lại theo đồng hồ thiết bị rồi tin tuyệt đối: đồng hồ có thể sai, còn một sửa sai hợp lệ có thể được duyệt sau nghiệp vụ gốc. Khi không xác định được thứ tự đáng tin cậy, chuyển cho người có quyền xác minh với POD và lịch sử bàn giao.

Trong bài, dữ kiện đã đủ xác định A giao thành công và B từ chối. Sửa trạng thái tổng hợp bằng bản ghi điều chỉnh có lý do, người duyệt và tham chiếu E-103-SUM; không xóa sự kiện sai hoặc tạo giả một lần thu bổ sung.

### 5.4. Lệch tiền bàn giao ở VD-104

Hai sự thật cùng tồn tại: người nhận đã trả 600.000 đồng; bưu cục mới nhận 400.000 đồng. Cần một khoản theo dõi thiếu nộp 200.000 đồng có chủ sở hữu, không cần “chọn một số đúng duy nhất” để thay mọi trường dữ liệu.

Quản lý giao nhận kiểm tra biên nhận và bàn giao; thủ quỹ xác nhận thực nhận; bộ phận được phân quyền xử lý phần thiếu theo quy định nội bộ. Kế toán COD vẫn đưa 580.000 đồng ròng vào lịch trả chủ hàng. Khi thu bổ sung 200.000 đồng từ nhân viên, đó là hoàn tất bàn giao nội bộ, **không phải lần thu COD mới từ người nhận** và không tăng công nợ chủ hàng thêm 200.000 đồng.

## 6. Trạng thái cần theo dõi độc lập

Không nên có một cờ “hoàn tất” dùng chung cho cả giao hàng và tiền. Với KN-046, một ảnh chụp trạng thái phù hợp là:

| Vận đơn | Trạng thái giao nhận | Trạng thái thu COD | Trạng thái bàn giao tiền | Trạng thái trả chủ hàng |
|---|---|---|---|---|
| VD-101 | Đã giao | Đã thu đủ | Đã nộp đủ | Đã ghi có 1.180.000 |
| VD-102 | Đã giao | Đã thu đủ | Đã nộp đủ | Lần chuyển cũ bị từ chối; còn phải trả 960.000 |
| VD-103 | Giao một phần | Đã thu phần giao 900.000 | Đã nộp đủ phần đã thu | Đủ điều kiện trả 880.000, chờ kỳ ngày 12/08 |
| VD-104 | Đã giao | Đã thu đủ 600.000 | Thiếu nộp 200.000 | Đủ điều kiện trả 580.000, chờ kỳ ngày 12/08 |

Luồng một lần chuyển tiền có thể mô tả như sau:

```mermaid
flowchart TD
    A["Khoản COD đủ điều kiện thanh toán"] --> B["Lập một lệnh cho khoản còn mở"]
    B --> C["Gửi lệnh ngân hàng"]
    C --> D{"Kết quả đã xác minh?"}
    D -->|"Ghi có đúng thụ hưởng"| E["Giảm công nợ đúng một lần"]
    D -->|"Chưa rõ hoặc đang xử lý"| F["Tra trạng thái và giữ nghĩa vụ mở"]
    F --> D
    D -->|"Từ chối cuối cùng, chưa ghi nợ"| G["Giữ công nợ và lưu kết quả lệnh cũ"]
    G --> H["Xác minh thụ hưởng và phê duyệt độc lập"]
    H --> I["Kiểm tra chưa có lệnh khác đang xử lý"]
    I --> J["Tạo lần chuyển thay thế cùng nghĩa vụ"]
    J --> C
```

Đây là luồng nghiệp vụ, không yêu cầu mọi ngân hàng dùng cùng tên trạng thái. Nhánh từ chối trong sơ đồ dùng điều kiện cụ thể của NH-102: kết quả đã là cuối cùng và ngân hàng xác nhận chưa ghi nợ, chưa ghi có. Mã phản hồi của từng kênh phải được ánh xạ rõ sang trạng thái có ý nghĩa vận hành. Trường hợp không rõ kết quả khác với bị từ chối cuối cùng: chưa được gửi lệnh mới khi giao dịch cũ vẫn có khả năng ghi có.

Nếu ngân hàng đã trích nợ nhưng sau đó hoàn tiền, cần ghi nhận riêng cả giao dịch gốc và hoàn tiền đã xác minh trước khi xác định nghĩa vụ còn mở. Không lấy cách xử lý NH-102 trong bài, vốn chưa ghi nợ, áp cho mọi mã lỗi ngân hàng.

## 7. Sản phẩm mẫu: phương án giải quyết KN-046

Sản phẩm đầu ra dưới đây nối đủ bước **tiếp nhận → đối chiếu → phân công xử lý → xác minh ghi có → đóng đúng phạm vi**. Đầu vào là bốn vận đơn của CH-MINH, yêu cầu kiểm tra 4.280.000 đồng và bộ chứng từ tại 12/08 lúc 10:00 ở mục 2. Kết luận đã kiểm chứng ở mục 4 là: thu hợp lệ 3.680.000 đồng, thủ quỹ nhận 3.480.000 đồng, ròng phải trả 3.600.000 đồng, đã ghi có 1.180.000 đồng, còn trả 2.420.000 đồng; chỉ 960.000 đồng đã quá hạn. Bộ sản phẩm gồm bảng giao việc, nội dung phản hồi, nhánh bằng chứng sau mốc chốt và điều kiện đóng; không coi các hành động dự kiến là hành động đã hoàn thành.

### 7.1. Kế hoạch tại 10:00 ngày 12/08

| Việc cần làm | Người/bộ phận chịu trách nhiệm | Bằng chứng hoàn tất | Điều không được làm |
|---|---|---|---|
| Xác nhận và giải thích khoản VD-101 đã trả | Chăm sóc chủ hàng phối hợp kế toán COD | Bảng kê dòng TT-10, mã NH-101, ngày ghi có và phần tài khoản đã che | Chuyển lại 1.180.000 chỉ vì chủ hàng chưa nhận diện giao dịch |
| Xác minh thụ hưởng mới cho VD-102 | Chủ hàng qua kênh đăng ký; nhân viên có quyền cập nhật và người phê duyệt độc lập | Dấu vết xác minh, phê duyệt, phiên bản thụ hưởng áp dụng | Dùng số tài khoản gửi từ người lạ hoặc từ thông tin người nhận hàng |
| Lập lần chuyển thay thế 960.000 | Kế toán COD/người phê duyệt chi | NH-102 từ chối cuối cùng; lệnh mới liên kết TT-11-102; kết quả ghi có của lệnh mới | Tạo thêm nghĩa vụ COD 980.000 hoặc khấu trừ phí 20.000 lần nữa |
| Giữ lịch trả 880.000 và 580.000 trước 17:00 | Kế toán thanh toán | Dòng bảng kê ngày 12/08 và kết quả từng dòng ngân hàng | Chờ xong sửa trạng thái hiển thị hoặc chờ thu đủ tiền nhân viên mới trả |
| Sửa trạng thái tổng hợp VD-103 | Vận hành và bộ phận quản lý dữ liệu/trạng thái | Kết quả theo hai kiện, lý do điều chỉnh, người duyệt, dấu vết trước/sau | Xóa sự kiện gốc hoặc chuyển K-103B thành hoàn tất hoàn khi chưa có bằng chứng |
| Xử lý thiếu nộp 200.000 của VD-104 | Quản lý bưu cục, thủ quỹ và bộ phận được phân quyền | Hồ sơ chênh lệch liên kết BK-104, hạn xử lý và người nhận việc | Chuyển khoản thiếu thành khoản phạt chủ hàng hoặc thu người nhận lần nữa |

Mọi thời hạn bổ sung do nhóm xử lý cam kết phải được ghi rõ và theo dõi. Nếu chưa xác minh được tài khoản mới, không hứa “đã thanh toán”; phải nêu khoản 960.000 đồng đang chờ đúng thông tin nào và ai đang xử lý. Các khoản 1.460.000 đồng khác vẫn chạy đúng lịch, không bị giữ theo khoản đang vướng tài khoản.

### 7.2. Nội dung phản hồi mẫu cho chủ hàng

> Chúng tôi đã đối chiếu bốn vận đơn tại 10:00 ngày 12/08. Tổng COD thực thu là 3.680.000 đồng; 600.000 đồng của kiện K-103B chưa thu do người nhận từ chối kiện này. Sau 80.000 đồng phí theo thỏa thuận, số ròng phải trả là 3.600.000 đồng.
>
> Khoản 1.180.000 đồng của VD-101 đã được ngân hàng xác nhận ghi có ngày 10/08, mã tham chiếu NH-101. Số còn phải thanh toán là 2.420.000 đồng: 960.000 đồng của VD-102 bị ngân hàng từ chối vì tài khoản cũ đã đóng, cần xác minh tài khoản nhận mới qua kênh đăng ký; 1.460.000 đồng của VD-103 và VD-104 đang chờ kỳ thanh toán, hạn 17:00 hôm nay. Chúng tôi sẽ cập nhật kết quả khi có xác nhận ngân hàng, không yêu cầu người nhận hàng trả COD lần nữa.

Đây là mẫu nội dung học tập, chưa phải thông báo đã được gửi. Khi sử dụng thực tế, phải thay bằng dữ liệu đã xác minh và chỉ gửi qua kênh được phép. Không gửi nguyên ảnh POD có số điện thoại, chữ ký hoặc địa chỉ người nhận khi chỉ cần bảng đối chiếu tiền. Chênh lệch trách nhiệm nội bộ không cần đưa vào phản hồi nếu không cần thiết để giải thích khoản phải trả chủ hàng.

### 7.3. Diễn biến tiếp theo để luyện điều kiện đóng

Giả sử sau mốc chốt có thêm các bằng chứng **mới**, chỉ dùng cho phần luyện đóng hồ sơ:

- 12/08 lúc 14:00: tài khoản mới của CH-MINH được xác minh và phê duyệt đúng quy trình. Thông tin mới chỉ áp dụng cho các lệnh chưa hoàn tất, không làm đổi tài khoản lịch sử của NH-101.
- Lệnh thay thế `NH-102-R1` cho 960.000 đồng liên kết TT-11-102; NH-102 cũ vẫn lưu kết quả từ chối cuối cùng, không bị đổi mã thành thành công.
- Ngân hàng xác nhận ghi có 960.000 đồng lúc 16:10. Dòng chuyển 880.000 và 580.000 đồng được xác nhận ghi có lúc 16:30, mỗi dòng truy được trong bảng kê ngày 12/08.
- CH-MINH đối chiếu được cả khoản 1.180.000 đồng trước đó và ba khoản mới. Hồ sơ thiếu nộp 200.000 đồng đã có mã liên kết, người chịu trách nhiệm và hạn xử lý, nhưng chưa thu hồi xong.

Khi đó, tổng đã trả chủ hàng là:

```text
1.180.000 + 960.000 + 880.000 + 580.000 = 3.600.000 đồng
Công nợ ròng của bốn vận đơn còn mở = 0 đồng
```

Có thể đóng phần khiếu nại thanh toán COD của CH-MINH theo chính sách đóng hồ sơ, đồng thời giữ hồ sơ thiếu nộp nội bộ và luồng hoàn K-103B còn mở. Không đánh dấu toàn bộ vận hành giao nhận và thu hồi tiền nội bộ đã xong chỉ vì chủ hàng đã nhận đủ khoản phải trả.

### 7.4. Vì sao chọn cách thiết kế này?

1. **Chốt thời điểm trước khi kết luận:** Tách ảnh chụp 10:00 khỏi chứng từ 16:10 và 16:30 giúp báo cáo ban đầu tái lập được. Nếu dùng kết quả cuối ngày để nói khoản tiền đã được trả từ buổi sáng, nhóm xử lý sẽ che mất sự chậm hạn của VD-102.
2. **Tách ba trách nhiệm tiền:** Thu từ người nhận, nộp cho thủ quỹ và trả chủ hàng là ba lớp khác nhau. Vì vậy VD-104 vừa có nghĩa vụ trả ròng 580.000 đồng, vừa có hồ sơ thiếu nộp 200.000 đồng; thu hồi khoản thiếu không tạo thêm công nợ COD.
3. **Tách nghĩa vụ khỏi lần chuyển:** TT-11-102 chỉ còn một nghĩa vụ 960.000 đồng dù có NH-102 và NH-102-R1. Cách nối này giữ được nguyên nhân từ chối, không tính phí lại và giúp ngăn hai người cùng tạo hai lệnh thay thế.
4. **Đóng theo phạm vi bằng chứng:** COD đã ghi có đủ có thể kết thúc nhánh khiếu nại thanh toán, nhưng không làm kiện B tự hoàn tất hoàn hay tiền thiếu tự thu hồi. Đây là ngoại lệ quan trọng của ca: kết quả thanh toán, giao nhận và bàn giao nội bộ không cần cùng kết thúc một lúc.

## 8. Tiêu chí nghiệm thu cho nghiệp vụ và hệ thống

Các tiêu chí phải kiểm tra cả số tiền, trạng thái và dấu vết bàn giao; chỉ kiểm tra nhãn “đã xử lý” là không đủ.

| Mã | Tình huống kiểm tra | Kết quả chấp nhận |
|---|---|---|
| AC-01 | Mở KN-046 tại 12/08 10:00 với bốn vận đơn | Hiển thị tổng thu hợp lệ 3.680.000; phí 80.000; ròng 3.600.000; đã trả 1.180.000; còn trả 2.420.000; không lấy tổng COD ban đầu làm tổng thực thu |
| AC-02 | Nhận E-102-C hai lần với cùng mã và cùng nội dung | Chỉ một lần thu 980.000, một nghĩa vụ tương ứng, một lần phí; có dấu vết lần truyền lại |
| AC-03 | Nhận lại cùng mã TN-102 nhưng số tiền khác | Không tự cộng hoặc ghi đè; đưa vào danh sách xung đột để xác minh, giữ bản gốc và nguồn gửi |
| AC-04 | Thiết bị gửi lần thu sau khi có kết nối | Giữ thời điểm thu thực tế và thời điểm nhận; liên kết POD, nhân viên, lần giao; không tự tạo thêm lần giao hay yêu cầu người nhận trả lại |
| AC-05 | E-103-B đến sau E-103-A | K-103A vẫn giao thành công, thu 900.000; K-103B từ chối, thu 0; vận đơn giao một phần; không xóa khoản thu A |
| AC-06 | Điều chỉnh nhãn “Đã giao toàn bộ” của VD-103 | Lưu trước/sau, lý do, người duyệt và sự kiện liên quan; không tạo thêm 600.000 thu hoặc đánh dấu hoàn tất hoàn giả |
| AC-07 | Đối chiếu VD-104 | Đồng thời thấy đã thu 600.000, đã nộp 400.000, thiếu nộp 200.000 và ròng trả chủ hàng 580.000; không trừ khoản thiếu vào tiền chủ hàng |
| AC-08 | Nhận kết quả cuối NH-102 bị từ chối, chưa ghi nợ | Dòng nghĩa vụ 960.000 vẫn mở, không được tính vào tiền đã trả; ghi rõ nguyên nhân và người xử lý |
| AC-09 | Lệnh ngân hàng đang xử lý hoặc chỉ hết thời gian chờ phản hồi | Không đánh dấu bị từ chối cuối cùng, không lập lệnh thay thế tự động; phải tra trạng thái để tránh chuyển hai lần |
| AC-10 | Phê duyệt tài khoản mới và tạo NH-102-R1 | Áp dụng đúng phiên bản tài khoản; cùng nghĩa vụ 960.000; không khấu trừ phí lần hai; lưu người cập nhật/người duyệt |
| AC-11 | Hai nhân viên đồng thời bấm tạo lệnh thay thế | Chỉ một lệnh hợp lệ cho khoản còn mở tại thời điểm đó; lần còn lại được báo đã có lệnh xử lý, không sinh lệnh trùng |
| AC-12 | Ngân hàng gửi lại xác nhận ghi có NH-102-R1 | Chỉ giảm công nợ 960.000 một lần; không làm công nợ âm, không tạo khoản phải thu lại từ chủ hàng |
| AC-13 | Tính thời hạn tại 12/08 10:00 | Tách 960.000 đã quá hạn và 1.460.000 chưa quá hạn; không dời hạn chỉ vì mở khiếu nại |
| AC-14 | Mới có lệnh gửi cho VD-103, chưa có xác nhận ghi có | Khoản tương ứng vẫn chưa được coi là chủ hàng đã nhận; khiếu nại chưa được đóng đủ tiền |
| AC-15 | Đủ kết quả ghi có ở diễn biến tiếp theo | Tổng đã trả 3.600.000, còn phải trả 0; hồ sơ nội bộ 200.000 và hoàn K-103B vẫn truy được và không tự đóng theo |
| AC-16 | Xuất bảng đối chiếu gửi đúng chủ hàng | Chỉ có bốn vận đơn, số tiền và tham chiếu cần thiết; che dữ liệu nhạy cảm không cần dùng; không lộ dòng thanh toán của chủ hàng khác trong cùng lô |

Kiểm tra thêm trường hợp một lần chuyển gộp chỉ thành công một số dòng: công nợ chỉ giảm cho những dòng được xác nhận ghi có. Không gán “thành công cả lô” nếu ngân hàng phản hồi kết quả theo từng người thụ hưởng hoặc từng dòng chi.

## 9. Điều kiện đóng hồ sơ và tín hiệu tái mở

Hồ sơ thanh toán chỉ được đóng khi đã có kết luận bằng chứng cho toàn bộ phạm vi khiếu nại, gồm:

- Xác định đúng khoản không phát sinh thu, khoản đã trả và khoản còn phải trả; chủ hàng nhận được bảng đối chiếu giải thích được chênh lệch với yêu cầu ban đầu.
- Mỗi khoản còn phải trả đã có kết quả thanh toán cuối cùng hoặc cách giải quyết khác được phê duyệt theo chính sách thực tế. Trong nhánh kết thúc bài này, tất cả tiền ròng đã được ghi có.
- Không còn một lệnh ngân hàng chưa rõ kết quả có thể tạo thanh toán trùng cho cùng khoản.
- Lịch sử điều chỉnh COD, sửa trạng thái vận đơn, đổi thụ hưởng và chuyển thay thế được lưu, nối được với người phê duyệt và nguồn bằng chứng.
- Các việc chưa thuộc phạm vi đóng, như thiếu nộp nội bộ và hoàn kiện, đã có hồ sơ liên kết cùng người nhận trách nhiệm; không bị bỏ quên khi chăm sóc chủ hàng đóng KN-046.

Tái mở hoặc mở hồ sơ liên kết nếu có bằng chứng mới như ngân hàng hoàn trả giao dịch từng xác nhận, chủ hàng chứng minh sai người thụ hưởng, hoặc phát hiện một lần thu thật chưa được ghi nhận. Không sửa lặng lẽ kết luận cũ; phải thể hiện dữ liệu mới, ảnh hưởng tiền và bước giải quyết tiếp.

Một báo cáo kết thúc tốt trả lời được bốn câu ngắn: **Đã thu bao nhiêu? Phải trả bao nhiêu? Đã đến chủ hàng bao nhiêu? Ai đang xử lý phần việc còn lại?** Với nhánh giả lập đã hoàn tất ở trên, câu trả lời là: thu 3.680.000 đồng, ròng phải trả 3.600.000 đồng, đã ghi có 3.600.000 đồng; thiếu nộp 200.000 đồng do hồ sơ nội bộ tiếp tục xử lý, còn K-103B theo luồng hoàn riêng.

## Lỗi thường gặp và cách sửa

| Lối xử lý sai | Hậu quả trong tình huống | Cách làm đúng |
|---|---|---|
| Tin nhãn “Đã giao toàn bộ” hơn bằng chứng theo kiện | Ghi thêm 600.000 chưa thu của K-103B | Khôi phục kết quả theo kiện và lần thu hợp lệ |
| Cộng mọi bản tin quét mã | Gấp đôi COD của VD-102 | Nhận diện cùng nghiệp vụ, không cộng lần gửi lại |
| Trừ thiếu quỹ nhân viên vào tiền chủ hàng | Trả thiếu 200.000 cho CH-MINH | Tách nghĩa vụ chủ hàng với thu hồi nội bộ theo chính sách bài |
| Coi gửi lệnh là đã trả | Đóng VD-102 dù ngân hàng từ chối | Đối chiếu kết quả cuối và đúng thụ hưởng |
| Chuyển lại ngay khi chưa thấy phản hồi ngân hàng | Có thể trả trùng một nghĩa vụ | Xác minh lệnh cũ trước, quản lý lần chuyển thay thế |
| Sửa trực tiếp lịch sử để bảng kê khớp | Mất dấu trách nhiệm qua bàn giao | Ghi điều chỉnh có lý do và phê duyệt, giữ bản gốc |
| Chờ giải quyết mọi lỗi kỹ thuật rồi mới trả khoản hợp lệ | Làm chậm 1.460.000 đến hạn ngày 12/08 | Cô lập sai lệch, giữ lịch trả các dòng đã đủ bằng chứng |
| Đóng cả hồ sơ vận hành khi trả xong chủ hàng | Bỏ sót thu hồi thiếu nộp và hoàn kiện | Đóng đúng phạm vi, chuyển tiếp có người chịu trách nhiệm |

Điểm mấu chốt không phải tìm một trạng thái duy nhất cho vận đơn. Đó là nối được bằng chứng vật lý, nhật ký giao nhận và từng bước dòng tiền, rồi sửa đúng lớp dữ liệu mà không tạo thêm nghĩa vụ hoặc xóa trách nhiệm đã phát sinh.

## Bài thực hành

Bốn bài dưới đây là **bốn hồ sơ độc lập**, không cộng với nhau hoặc với KN-046. Mọi số tiền tính bằng đồng; chỉ dùng bằng chứng được nêu, không tự bổ sung phí hoặc suy đoán kết quả ngân hàng. Các mã có tiền tố A, B, C, D thuộc riêng bài tương ứng.

### Bài 1. Tách tiền thu và tiền nộp

**Đầu vào:** CH-A có đơn DH-A1, vận đơn VD-A1, một kiện K-A1. LG-A1 giao thành công; POD và biên nhận TN-A1 xác nhận người nhận trả đủ 750.000 tiền mặt. Bảng kê khai nộp 750.000 nhưng thủ quỹ thực nhận 700.000 theo BK-A1; phần 50.000 còn thiếu đã được người bàn giao xác nhận. Thu hợp lệ đã ghi sổ; phí thỏa thuận duy nhất là 20.000 cho vận đơn này. Chưa có lệnh chuyển ngân hàng; hạn trả là ngày vận hành kế tiếp, chưa đến hạn tại mốc chốt. Chính sách của bài không cho phép giữ tiền chủ hàng vì thiếu nộp nội bộ.

**Yêu cầu đầu ra:** Lập một dòng đối chiếu có COD thực thu, tiền thủ quỹ nhận, phí, ròng phải trả, đã ghi có, còn trả, thiếu nộp và tình trạng hạn. Nêu bộ phận nhận xử lý từng khoản còn mở và giải thích vì sao không thu thêm từ người nhận.

### Bài 2. Chọn đúng nghiệp vụ sau mất kết nối

**Đầu vào:** VD-B1 có hai kiện được phép giao, thu và thanh toán theo phần: K-B1 thu 420.000 ở LG-B1; K-B2 thu 180.000 ở LG-B2. Hai POD và biên nhận gốc tương ứng TN-B1, TN-B2 đã được xác minh. Sau khi có kết nối, máy chủ nhận các bản tin sau:

| Thứ tự nhận | Mã sự kiện / lần thu | Nội dung bản tin |
|---|---|---|
| 1 | E-B1 / TN-B1 | K-B1, LG-B1, thu 420.000 |
| 2 | E-B1 / TN-B1 | Cùng nội dung như lần nhận 1, thiết bị gửi lại |
| 3 | E-B1 / TN-B1 | Cùng mã nhưng số tiền bị đổi thành 450.000, chưa được duyệt điều chỉnh |
| 4 | E-B2 / TN-B2 | K-B2, LG-B2, thu 180.000 |

Thủ quỹ đã nhận đủ 600.000 theo hai dòng bàn giao hợp lệ. Phí 20.000 khấu trừ một lần cho VD-B1; chưa trả chủ hàng. Bản tin số 3 là xung đột cần xác minh, không phải chứng từ điều chỉnh đã phê duyệt.

**Yêu cầu đầu ra:** Phân loại cả bốn bản tin thành nghiệp vụ hợp lệ, truyền lại hoặc xung đột; tính tổng thu được xác minh, ròng phải trả và còn trả. Đề xuất các định danh cần giữ để nhận diện gửi lại mà không loại bỏ lần thu hợp lệ thứ hai. Viết một tiêu chí nghiệm thu cho bản tin xung đột.

### Bài 3. Giao một phần và lệnh chưa rõ kết quả

**Đầu vào:** VD-C1 gồm K-C1 được phân COD 640.000 và K-C2 được phân COD 360.000; chủ hàng cho phép giao, thu và trả tiền từng phần. Phí duy nhất của vận đơn là 20.000. Tất cả dữ liệu dùng cùng múi giờ:

| Sự kiện | Thời điểm nghiệp vụ | Máy chủ nhận | Bằng chứng |
|---|---|---|---|
| K-C2 bị từ chối | 14:00 | 16:00 | POD theo kiện, thu 0 |
| K-C1 giao thành công | 14:05 | 14:10 | POD và TN-C1 xác nhận thu 640.000 |
| Nhãn tổng hợp báo đã giao toàn bộ | 14:15 | 14:15 | Không có POD hoặc lần thu mới |

Thu 640.000 đã được ghi sổ và bàn giao đủ; K-C2 mới vào luồng hoàn, chưa hoàn tất hoàn. Đến mốc chốt 17:10, lệnh NH-C1 chuyển 620.000 đã gửi lúc 17:00 nhưng chỉ nhận thông báo hết thời gian chờ; chưa biết đã ghi nợ hay ghi có. Hạn trả chủ hàng của bài là 17:30 cùng ngày.

**Yêu cầu đầu ra:** Lập bốn trạng thái độc lập cho giao nhận, thu COD, bàn giao tiền và trả chủ hàng; tính ròng còn trả tại mốc chốt. Chọn có hay không tạo lệnh thay thế ngay và nêu bằng chứng cần kiểm tra tiếp. Viết ba tiêu chí Given–When–Then về sự kiện đến muộn, sửa nhãn tổng hợp và kết quả ngân hàng chưa rõ.

### Bài 4. Lập hồ sơ giải quyết và đóng đúng phạm vi

**Đầu vào:** CH-D yêu cầu kiểm tra 1.400.000 COD ban đầu của hai vận đơn. Cả hai đều giao đủ, thu tiền có POD và biên nhận hợp lệ, đã ghi sổ. Chính sách riêng: phí 20.000 mỗi vận đơn một lần; thiếu nộp không giảm nghĩa vụ trả chủ hàng; đổi tài khoản phải xác minh qua kênh đăng ký và có người duyệt độc lập. Chốt tại **14/09/N lúc 09:00**, các ngày nêu đều là ngày vận hành và thanh toán.

| Vận đơn | COD thu hợp lệ | Thủ quỹ nhận | Thanh toán và hạn |
|---|---:|---:|---|
| VD-D1 | 900.000 | 900.000 | NH-D1 chuyển 880.000 bị từ chối cuối cùng; ngân hàng xác nhận chưa ghi nợ, chưa ghi có. Tài khoản cũ đã đóng, tài khoản mới chưa được xác minh. Hạn trả 13/09 lúc 17:00 |
| VD-D2 | 500.000 | 300.000 | NH-D2 ghi có đúng CH-D 480.000 lúc 13/09 16:00, trước hạn 17:00 cùng ngày; 200.000 thiếu nộp đã có biên bản |

**Yêu cầu đầu ra:** Lập bảng tổng hợp thu, quỹ nhận, phí, ròng phải trả, đã trả, còn trả và quá hạn; phân công hành động với bằng chứng hoàn tất. Soạn kết luận hồ sơ nội bộ ba câu, không thông báo đã gửi lệnh khi chưa có bằng chứng. Với nhánh tiếp theo độc lập về thời gian: lúc 14/09 10:00 tài khoản mới được xác minh và duyệt; một lệnh thay thế duy nhất trả 880.000 có ghi có lúc 11:00, CH-D nhận bảng kê và đối chiếu đủ; các điều chỉnh đã lưu, không còn lệnh chưa rõ kết quả. Hồ sơ thiếu nộp 200.000 đã có người nhận việc và hạn xử lý nhưng chưa thu hồi. Hãy quyết định đóng phần nào theo chính sách đóng COD của mục 9 và phần nào phải theo dõi tiếp.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án Bài 1–4 sau khi tự giải</summary>

1. **Bài 1:** Dòng đối chiếu đúng là: thu 750.000; thủ quỹ nhận 700.000; phí 20.000; ròng phải trả 730.000; đã ghi có 0; còn trả 730.000; thiếu nộp 50.000; chưa quá hạn. Kế toán COD nhận lịch trả 730.000; quản lý giao nhận và thủ quỹ nhận hồ sơ thiếu nộp 50.000 liên kết BK-A1, kèm người chịu trách nhiệm và hạn xử lý. Không cộng khoản thiếu vào công nợ hoặc trừ khỏi 730.000, vì nó đã nằm trong số thu 750.000. Người nhận có bằng chứng đã trả đủ nên không có nghĩa vụ trả lần nữa.
2. **Bài 2:** Bản tin 1 là lần thu hợp lệ 420.000; bản tin 2 là truyền lại, chỉ lưu dấu tiếp nhận; bản tin 3 là xung đột, giữ bản gốc và yêu cầu xác minh; bản tin 4 là lần thu hợp lệ mới 180.000. Tổng thu đã xác minh 600.000, phí 20.000, ròng phải trả và còn trả đều 580.000, đã ghi có 0. Cần giữ mã sự kiện, mã lần thu, vận đơn, kiện, lần giao, loại nghiệp vụ, số tiền, nguồn gửi và dấu thời gian; mã nhận diện nghiệp vụ ổn định được kiểm tra cùng nội dung. Không chống trùng chỉ bằng mã vận đơn vì sẽ mất TN-B2. Tiêu chí: Given TN-B1 gốc 420.000 đã xác minh; When cùng mã đến với 450.000 chưa được duyệt; Then không ghi đè hay cộng thêm, giữ tổng đã xác minh 600.000, lưu cả bản gửi và mở việc xác minh có người nhận.
3. **Bài 3:** Giao nhận: giao một phần, K-C1 thành công, K-C2 từ chối và chờ hoàn; thu COD: đã thu phần giao 640.000; bàn giao: nộp đủ 640.000; trả chủ hàng: lệnh 620.000 chưa rõ kết quả, chưa xác nhận đã trả. Ròng phải trả 620.000, đã ghi có được xác minh 0 nên còn trả 620.000 tại 17:10, chưa quá hạn 17:30. Không tạo lệnh thay thế ngay; kế toán tra mã NH-C1, kết quả cuối và dấu ghi nợ/ghi có qua kênh ngân hàng được phép để tránh trả hai lần. Ba tiêu chí: (a) Given K-C1 đã giao và thu 640.000; When sự kiện từ chối K-C2 đến muộn; Then chỉ cập nhật K-C2, giữ thu K-C1 và kết quả giao một phần. (b) Given nhãn tổng hợp sai; When có phê duyệt điều chỉnh theo POD từng kiện; Then lưu trước/sau, lý do và người duyệt, không sinh thu 360.000 hay hoàn tất hoàn giả. (c) Given NH-C1 chỉ hết thời gian chờ; When nhân viên yêu cầu tạo lệnh mới; Then giữ công nợ mở, chặn lệnh thay thế trong lúc chưa rõ kết quả và giao người theo dõi trước hạn trả.
4. **Bài 4:** Tại 09:00: thu 1.400.000; quỹ nhận 1.200.000; thiếu nộp 200.000; phí 40.000; ròng phải trả 1.360.000; đã ghi có 480.000; còn trả 880.000 và toàn bộ 880.000 đã quá hạn. VD-D1 còn 880.000, VD-D2 còn 0; thiếu nộp VD-D2 không tạo nợ mới cho CH-D. Chăm sóc chủ hàng phối hợp người có quyền xác minh tài khoản, người duyệt độc lập lưu bằng chứng duyệt; kế toán kiểm tra kết quả cuối NH-D1, không có lệnh khác đang chạy rồi tạo lệnh thay thế cùng nghĩa vụ và theo dõi ghi có; quản lý bưu cục/thủ quỹ theo dõi biên bản thiếu nộp 200.000. **Kết luận nội bộ ba câu:** “Tại 14/09 09:00, COD thu hợp lệ là 1.400.000 đồng, ròng phải trả 1.360.000 đồng và đã ghi có 480.000 đồng cho CH-D. Khoản VD-D1 còn 880.000 đồng đã quá hạn, đang chờ xác minh và phê duyệt tài khoản mới trước khi lập lệnh thay thế. Thiếu nộp 200.000 đồng ở VD-D2 được xử lý nội bộ, không trừ vào tiền chủ hàng hoặc yêu cầu người nhận trả thêm.” Ở nhánh 11:00, tổng ghi có thành 1.360.000, còn trả 0; các điều kiện đối chiếu và dấu vết đã đủ nên đóng phần khiếu nại COD theo chính sách đã cho, giữ hồ sơ thiếu nộp nội bộ mở đến khi thực sự xử lý xong. Không ghi lùi thời điểm thanh toán về 09:00.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao trạng thái “Đã giao” và POD không có thông tin thu tiền chưa đủ để kết luận chủ hàng đã nhận COD?
2. “Ngân hàng từ chối cuối cùng, chưa ghi nợ” khác “hết thời gian chờ phản hồi” thế nào khi xem xét lập lệnh thay thế?
3. Vì sao không dùng riêng mã vận đơn làm khóa nhận diện mọi lần thu trùng?
4. Khi một kiện bị từ chối, có được ghi phần COD chưa thu của kiện đó vào công nợ chỉ vì màn hình vận đơn từng báo giao toàn bộ không?
5. Nếu nhân viên nộp bổ sung khoản thiếu đã được ghi nhận, vì sao không tạo một lần thu COD mới từ người nhận?
6. Vì sao phải giữ cả thời điểm nghiệp vụ và thời điểm máy chủ nhận sự kiện, thay vì luôn lấy bản tin nhận sau cùng làm kết quả đúng?

### Đáp án gợi ý câu hỏi tự kiểm tra

<details>
<summary>Mở đáp án Câu 1–6 sau khi tự trả lời</summary>

1. **Câu 1:** “Đã giao” nói về giao nhận, POD thiếu số tiền chưa chứng minh thực thu, còn nhận COD là kết quả thanh toán đến đúng chủ hàng. Phải nối bằng chứng thu hợp lệ với dòng công nợ, bảng kê thanh toán và xác nhận ghi có; không suy ra một lớp từ nhãn của lớp khác.
2. **Câu 2:** Từ chối cuối cùng và chưa ghi nợ trong tình huống là bằng chứng lệnh cũ không chi trả; có thể xem xét lệnh thay thế sau các bước xác minh và phê duyệt còn lại. Hết thời gian chờ chỉ là chưa nhận được kết quả, lệnh cũ vẫn có thể ghi có nên phải tra soát trước để tránh trả trùng.
3. **Câu 3:** Một vận đơn có thể có nhiều lần giao và nhiều lần thu theo phần đã được phép. Cần mã lần thu/mã sự kiện ổn định và đối chiếu nội dung, kiện, lần giao; nếu dùng mỗi vận đơn sẽ gộp nhầm các lần thu thật hoặc bỏ mất lần thu sau.
4. **Câu 4:** Không. Công nợ trong bài dựa trên thu hợp lệ, không dựa vào nhãn tổng hợp sai; phải giữ phần chưa thu là chưa phát sinh nghĩa vụ COD và sửa nhãn có dấu vết. Nếu sau này giao và thu thật thì ghi nhận nghiệp vụ mới cùng bằng chứng mới.
5. **Câu 5:** Đó là hoàn tất bàn giao nội bộ của khoản tiền đã thu trước đó. Ghi thêm lần thu từ người nhận sẽ làm tăng sai tổng thu và nghĩa vụ chủ hàng, trong khi người nhận không trả thêm đồng nào.
6. **Câu 6:** Mất kết nối có thể làm sự kiện cũ đến sau sự kiện mới, còn hai kiện có thể có kết quả khác nhau trong cùng lần giao. Hai dấu thời gian giúp tái lập diễn biến, nhưng vẫn phải kiểm tra đúng đối tượng, bằng chứng và điều chỉnh được duyệt; đồng hồ thiết bị hay thứ tự nhận riêng lẻ đều không đủ bảo đảm kết quả đúng.

</details>

## Checklist nghiệm thu

- [ ] Phạm vi khiếu nại có đúng chủ hàng, vận đơn, mốc chốt và phiên bản bằng chứng; dữ liệu phát sinh sau mốc chốt được ghi thành diễn biến mới.
- [ ] Từng khoản thu nối được đơn hàng, vận đơn, kiện, lần giao, biên nhận/POD và dòng công nợ, không chỉ nối đến một nhãn “đã giao”.
- [ ] Bảng đối chiếu tách đủ thực thu, thủ quỹ nhận, phí được phép, ròng phải trả, đã ghi có, còn trả và thiếu nộp; các tổng tự cân đối được.
- [ ] Phần chưa thu của kiện bị từ chối không được ghi thành nợ COD; trạng thái giao một phần và hoàn chưa xong hiển thị đúng bằng chứng.
- [ ] Gửi lại cùng nghiệp vụ không tăng thu, phí hoặc công nợ; cùng mã khác số tiền vào luồng xung đột có người xác minh.
- [ ] Sự kiện đến muộn giữ cả hai dấu thời gian, chỉ tác động đúng kiện/lần giao và không xóa khoản thu hợp lệ của kiện khác.
- [ ] Chênh lệch bàn giao có biên bản, người nhận xử lý và hạn theo dõi; khoản thu bổ sung nội bộ không tạo lần thu COD mới.
- [ ] Tiền đã trả chỉ tính cho đúng dòng có ghi có hợp lệ, đúng người hưởng; lệnh tổng gộp chỉ giảm nghĩa vụ của các dòng thực sự thành công.
- [ ] Lệnh chưa rõ kết quả không được gửi lại như lệnh thất bại; lệnh thay thế nối đúng nghĩa vụ và được kiểm tra chống tạo trùng đồng thời.
- [ ] Thông tin thụ hưởng mới có xác minh qua kênh đăng ký, người duyệt độc lập và phiên bản áp dụng; lịch sử giao dịch cũ không bị sửa theo.
- [ ] Hạn trả và phần quá hạn được tính từ chính sách đã cho; mở khiếu nại hoặc thiếu nộp không tự dời hạn, không khấu trừ phí lần hai.
- [ ] Đóng COD chỉ khi đủ điều kiện ở mục 9; hồ sơ nội bộ và hoàn kiện còn mở vẫn có người phụ trách, còn bảng gửi chủ hàng che dữ liệu không cần thiết và không lộ chủ hàng khác.

## Tài liệu tham khảo

Các nguồn dưới đây dùng để tra cứu cấu trúc bằng chứng và quy trình ngành; số tiền, hạn D+1, phí và điều kiện chi trả trong bài vẫn là **chính sách giả lập đã nêu**, không phải quy định được suy ra từ các nguồn này.

1. [UPU — Universal Postal Union](https://www.upu.int/): Tra cứu bộ văn kiện và sổ tay nghiệp vụ bưu chính, tìm các phần về cash-on-delivery, enquiries và liability để đối chiếu cách quản lý thu hộ, tra soát và trách nhiệm trong phạm vi dịch vụ áp dụng; không mặc nhiên áp quy tắc bưu chính quốc tế cho mọi hợp đồng logistics trong nước.
2. [GS1 — EPCIS Standard](https://ref.gs1.org/standards/epcis/): Tra cứu cấu trúc sự kiện truy xuất, định danh đối tượng, thời điểm và bối cảnh nghiệp vụ để thiết kế chuỗi quét mã/bàn giao có thể đối chiếu; EPCIS không tự xác nhận tiền đã đến tài khoản chủ hàng.
3. [ISO 20022 — Official Repository and Message Catalogue](https://www.iso20022.org/): Tra cứu danh mục thông điệp thanh toán, báo cáo trạng thái và báo cáo tài khoản để xây bảng ánh xạ với kênh ngân hàng thực tế; cần xác minh ý nghĩa kết quả từng kênh, không coi mọi phản hồi tiếp nhận lệnh là bằng chứng ghi có.
