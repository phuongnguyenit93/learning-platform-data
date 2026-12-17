# Thực hành tra soát kiện có thông báo đã đến nhưng không thấy trong tủ

> **Trọng tâm bài học:** tra soát kiện có thông báo sẵn sàng nhưng khách không nhận được bằng chuỗi quét mã, bàn giao, nhật ký tủ, bằng chứng giao hàng và thu hộ. **Nguyên tắc cốt lõi:** một thông báo “kiện đã đến” không chứng minh kiện đã được nạp tủ hoặc khách đã nhận; mọi kết luận và đính chính phải gắn đúng kiện, đúng lần giao và chứng cứ được xác minh.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Tách lời khách phản ánh khỏi trạng thái đã được chứng minh của kiện.
- Phân biệt đơn hàng, vận đơn nhiều kiện, từng kiện và từng lần giao.
- Xác định một thông báo sai bắt nguồn từ sự kiện sai ngữ nghĩa, cập nhật sai thứ tự hay phát sinh trùng.
- Chỉ ra bên giữ hàng cuối cùng đã được xác nhận, thay vì mặc định quy trách nhiệm cho tài xế, điểm nhận hoặc khách.
- Đề xuất xử lý hợp lệ cho kiện đang lưu tạm, giữ đúng số tiền COD còn phải thu.
- Viết quy tắc chuyển trạng thái và tiêu chí nghiệm thu dựa trên bằng chứng vận hành.

## 1. Bối cảnh và giới hạn tra soát

Khi khách báo không tìm thấy kiện, nhiệm vụ tra soát là dựng lại đường đi của **đúng kiện**, xác định bên đang giữ kiện và sửa thông tin sai bằng chứng cứ có thể kiểm tra. Bài học tập trung vào nghiệp vụ tại điểm gửi và nhận có tủ tự phục vụ, không phân tích cách can thiệp thiết bị.

Mọi mã, số tiền, thời điểm và quy tắc trong tình huống dưới đây đều là dữ liệu giả lập để học, không phải hướng dẫn vận hành một hãng hay một loại tủ cụ thể.

**Giới hạn an toàn:** chỉ dùng hồ sơ, nhật ký và kiểm đếm được phân quyền. Không thử mã nhận hàng, không yêu cầu khách cung cấp mã bí mật cho người tra soát, không tìm cách mở tủ ngoài quy trình và không dùng tài khoản của người khác. Nếu cần kiểm tra vật lý trong tủ, việc đó do đơn vị có thẩm quyền thực hiện theo quy trình của họ, có ghi nhận bàn giao và kết quả. Bài học không hướng dẫn mở tủ hoặc vượt kiểm soát truy cập.

## 2. Chốt đúng đối tượng và ý nghĩa của bằng chứng

### 2.1. Bốn đối tượng không được nhập làm một

| Đối tượng | Ý nghĩa trong tình huống | Sai lầm cần tránh |
|---|---|---|
| Đơn hàng | Nhu cầu mua của khách; có thể gồm nhiều kiện | Thấy một kiện đã nhận rồi kết luận toàn bộ đơn hoàn tất |
| Kiện hàng | Đơn vị vật lý có mã riêng để quét và bàn giao | Dùng mã đơn để thay thế mọi mã kiện trong đối soát |
| Vận đơn | Hồ sơ vận chuyển; trong bài này một vận đơn quản lý hai kiện | Mặc định mọi hệ thống đều có quan hệ một vận đơn bằng một kiện |
| Lần giao | Một lượt thực hiện giao cho một kiện, tại một điểm và theo một phương thức xác định | Dùng lại kết quả của lần giao cũ khi chuyển điểm hoặc đổi phương thức |

Trong bài này, **giao một phần** nghĩa là khách đã nhận một trong hai kiện của đơn. Không có việc mở kiện rồi giao một phần hàng bên trong. Việc đặt kiện vào tủ là một mốc lưu giữ tại điểm, không phải mốc khách nhận kiện.

### 2.2. Bằng chứng trả lời những câu hỏi khác nhau

| Nguồn | Có thể hỗ trợ xác nhận | Không tự nó xác nhận |
|---|---|---|
| Quét `ARRIVED_AT_POINT` | Nhân viên hoặc thiết bị ghi nhận kiện đã tới điểm | Kiện đã ở trong một ô tủ xác định |
| Bản ghi đặt chỗ ô tủ | Hệ thống đã dành khả năng chứa cho kiện | Kiện đã được nạp, cửa đã đóng hoặc điểm đã nhận trách nhiệm |
| Xác nhận nạp tủ hợp lệ | Mối liên hệ giữa kiện, điểm, ô và phiên nạp đã hoàn tất theo quy trình | Khách đã nhận hàng |
| Nhật ký trạng thái ô/cảm biến | Tình trạng thiết bị tại một thời điểm | Danh tính chính xác của kiện hoặc người giữ hàng chỉ từ tín hiệu cảm biến |
| Biên bản nhận lưu tạm | Bên nào nhận kiện tại khu lưu tạm và lúc nào | Kiện đã sẵn sàng nhận tại tủ |
| Bằng chứng giao hàng cho khách | Kiện nào được giao trong lần nào, bằng phương thức nào | Các kiện khác của cùng đơn cũng được giao |
| Bảng kê COD và giao dịch tiền | Khoản tiền nào đã thu, treo hoặc đối soát | Vị trí hiện tại của kiện chỉ từ số tiền |
| Thông báo tới khách | Hệ thống đã phát một thông điệp với nội dung nhất định | Sự kiện vật lý được mô tả trong thông điệp đã xảy ra |

Không có một nguồn “thắng tuyệt đối” cho mọi câu hỏi. Muốn biết kiện ở đâu, phải ghép chứng cứ hiện diện với chuỗi bàn giao. Muốn biết khách đã nhận chưa, phải kiểm tra bằng chứng giao đúng kiện. Muốn biết đã thu tiền chưa, phải đối chiếu giao dịch và bảng kê, không suy từ trạng thái hàng.

## 3. Hồ sơ tình huống

### 3.1. Phạm vi và quy ước

Ngày giả lập: **18/06/2025**, mọi giờ trong bài cùng múi giờ UTC+7. Không có sai lệch đồng hồ đã được ghi nhận. `occurred_at` là giờ sự kiện phát sinh tại nguồn; `received_at` là giờ hệ thống trung tâm tiếp nhận. Hai giờ này có thể cách nhau khi thiết bị mất kết nối.

Điểm nhận **DGN-07** gồm tủ tự phục vụ và một khu lưu tạm có nhân viên được phép nhận bàn giao. Đây là hai vị trí nghiệp vụ khác nhau trong cùng điểm. Kiện được giữ ở khu lưu tạm không được quảng bá là đã sẵn sàng trong tủ.

Theo quy ước của bài:

- Tài xế bàn giao cho khu lưu tạm khi việc nạp tủ không thực hiện được; phải có người nhận và bản kê xác nhận.
- Muốn phát thông báo “sẵn sàng nhận tại tủ” phải có xác nhận nạp hợp lệ cho đúng kiện, đúng lần giao, đúng điểm và ô, đồng thời đáp ứng điều kiện thanh toán của phương thức nhận.
- COD được phân bổ cho từng kiện trước khi giao. Không tự chia đều và không tự phân bổ lại khi một kiện có sự cố.
- Giao tại quầy thay cho nhận ở tủ chỉ được thực hiện nếu phương án đó được đơn vị vận hành cho phép và khách đồng ý; phải lập lần giao thích hợp, thu tiền và lưu bằng chứng giao hàng theo quy trình.

### 3.2. Danh mục đối tượng và tiền thu hộ

| Đối tượng | Mã | Dữ kiện |
|---|---|---|
| Đơn hàng | DH-018 | Hai kiện; tổng COD 500.000 đồng |
| Vận đơn | VD-018 | Quản lý hai kiện A và B trong tình huống này |
| Kiện A | K-018-A | COD 320.000 đồng; lần giao tại tủ GD-A01 |
| Kiện B | K-018-B | COD 180.000 đồng; lần giao tại tủ GD-B01 |
| Tài xế | TX-09 | Nhận hai kiện từ điểm xuất và mang đến DGN-07 |
| Nhân viên khu lưu tạm | NV-17 | Được phép tiếp nhận và quản lý hàng lưu tạm tại DGN-07 |
| Tủ tại điểm | TU-07 | Ô R04 dành cho B; ô R05 từng được đặt chỗ cho A |
| Hồ sơ tra soát | TS-018-A | Mở cho phản ánh liên quan K-018-A, không phải phản ánh mất cả đơn |

### 3.3. Nhật ký sự kiện hàng hóa và giao nhận

Các mã sự kiện dưới đây là định danh nghiệp vụ ổn định. Bảng liệt kê cả bản tiếp nhận lặp để người học nhận ra rằng **số dòng nhật ký không bằng số lần bàn giao**.

| Mã sự kiện/chứng từ | `occurred_at` | `received_at` | Đối tượng và nội dung |
|---|---|---|---|
| BK-X01 | 08:55:00 | 08:55:05 | Điểm xuất bàn giao A và B cho TX-09; hai bên xác nhận đủ hai mã kiện |
| EV-B010 | 09:18:00 | 09:18:05 | `DEPOSIT_CONFIRMED`: B, GD-B01, TU-07/R04; phiên nạp hợp lệ kết thúc |
| EV-A020 | 09:20:00 | 10:08:00 | `ARRIVED_AT_POINT`: A, GD-A01, DGN-07; quét từ thiết bị của TX-09 đang ngoại tuyến |
| RSV-A01 | 09:21:00 | 09:21:01 | Đặt chỗ R05 cho A; chưa có xác nhận nạp |
| EX-A01 | 09:23:00 | 09:23:03 | Không thể nạp A do ô được bố trí không phù hợp kích thước; đặt chỗ R05 bị hủy |
| BK-TAM-003 | 09:24:00 | 09:24:05 | TX-09 bàn giao A cho NV-17 tại khu lưu tạm; hai bên xác nhận mã kiện và tình trạng bao gói |
| ST-A01 | 09:24:06 | 09:24:06 | Trạng thái A tại trung tâm: `HELD_AT_POINT_PENDING_LOCKER`, vị trí khu lưu tạm, bên giữ NV-17 |
| POD-B01 | 09:52:00 | 09:52:06 | B được giao cho khách trong phiên nhận hợp lệ; bằng chứng giao chỉ liệt kê K-018-B và GD-B01 |
| EV-A020, bản nhận lặp | 09:20:00 | 10:08:12 | Gửi lại chính sự kiện EV-A020, không có lần tới điểm hoặc bàn giao mới |
| CT-A01 | 10:22:00 | 10:22:01 | Khách thử nhận A bằng phiên hợp lệ; hệ thống báo không có kiện đủ điều kiện nhận; không có giao nhận thành công |
| TS-018-A | 10:25:00 | 10:25:00 | Khách phản ánh đã được báo A sẵn sàng nhưng tại tủ không nhận được |
| KK-A01 | 10:36:00 | 10:36:08 | NV-17 và người kiểm tra được phân quyền xác nhận A còn nguyên bao gói tại khu lưu tạm; ghi nhận lại mã kiện và vị trí |

Thiết bị của TX-09 mất kết nối từ 09:19 đến 10:07. Hệ thống khu lưu tạm và hệ thống tủ vẫn kết nối trong khoảng này. Vì thế biên bản bàn giao khu lưu tạm đến trung tâm trước bản quét tới điểm cũ trên thiết bị tài xế.

### 3.4. Trích xuất phục vụ tra soát từ tủ, trạng thái và thông báo

Đây là dữ liệu đã được đơn vị vận hành có thẩm quyền cung cấp, không phải yêu cầu người học tự truy cập thiết bị.

| Nguồn | Dữ kiện đã xác minh |
|---|---|
| Nhật ký tủ của B | Có xác nhận nạp B tại R04; có phiên nhận thành công tương ứng POD-B01 |
| Nhật ký tủ của A | Có đặt chỗ rồi hủy R05; không có phiên nạp A hoàn tất trong khoảng từ lúc TX-09 đến điểm đến 10:40 |
| Ghi nhận R05 | Trạng thái ô được ghi là trống sau khi hủy đặt chỗ; dữ liệu này chỉ hỗ trợ, không thay thế kiểm đếm kiện |
| Lịch sử trạng thái A | 09:24:06: lưu tạm; 10:08:02: `READY_FOR_LOCKER_PICKUP`, sự kiện nguồn EV-A020; 10:08:13: ghi lại cùng trạng thái từ cùng EV-A020 |
| Thông báo NTF-A01 | Phát 10:08:04: “K-018-A đã sẵn sàng nhận tại tủ DGN-07”; nguồn EV-A020; lần giao GD-A01 |
| Thông báo NTF-A02 | Phát 10:08:14, cùng nội dung, cùng người nhận, cùng kênh và cùng sự kiện nguồn EV-A020 |
| Thông báo của B | Phát sau xác nhận nạp B, chỉ áp dụng K-018-B |
| Phiên nhận A | Không có POD, không có xác nhận giao hàng cho khách; lỗi tại 10:22 không phải một lần giao thành công |

Chỉ nhìn màn hình trạng thái hiện tại sẽ thấy A “sẵn sàng”. Nhìn chuỗi chứng cứ sẽ thấy cơ sở tạo trạng thái đó là bản quét tới điểm từ trước lúc lưu tạm, không phải xác nhận nạp tủ.

### 3.5. Bảng kê COD đến 10:40

Bảng dưới đây là trích xuất đã đối chiếu với giao dịch thu tiền thành công. Không có tiền mặt hoặc giao dịch chờ khác ngoài các dòng được nêu.

| Kiện | COD phải thu | Đã thu thành công | Chứng từ liên quan | Còn phải thu |
|---|---:|---:|---|---:|
| K-018-A | 320.000 | 0 | Chưa có biên nhận hoặc giao dịch thu tiền | 320.000 |
| K-018-B | 180.000 | 180.000 | Giao dịch TT-B01, biên nhận RC-B01, liên kết POD-B01 | 0 |
| **Tổng DH-018** | **500.000** | **180.000** | Không có hủy/hoàn tiền đã duyệt | **320.000** |

Tiền B đã thu không được gán sang A để làm A đủ điều kiện nhận. Cũng không được thu lại toàn bộ 500.000 đồng khi xử lý A.

## 4. Yêu cầu lập hồ sơ tra soát cho tình huống mẫu

Đóng vai BA phối hợp với điều phối điểm nhận. Dùng dữ liệu đến **10:40** để lập hồ sơ tra soát. Chưa giả định khách đồng ý đổi phương thức nhận, chưa giả định có lần nạp hoặc giao mới sau thời điểm này.

### Nhiệm vụ 1: phát biểu sự cố chính xác

Viết tối đa ba câu để trả lời:

1. Khách đã được thông báo điều gì và thực tế khách gặp điều gì?
2. Điều nào đã xác minh, điều nào chỉ là lời phản ánh hoặc giả thuyết?
3. Đối tượng sự cố là kiện nào, lần giao nào; trạng thái của toàn đơn là gì?

Không sử dụng các kết luận “mất hàng”, “khách đã lấy”, “tài xế chưa giao” hoặc “tủ bị mở trái phép” nếu chưa có bằng chứng tương ứng.

### Nhiệm vụ 2: dựng chuỗi bàn giao và trạng thái đúng

Lập một bảng gồm: thời điểm phát sinh, mã kiện, sự kiện, vị trí, bên giữ trước/sau, chứng cứ và ý nghĩa trạng thái. Đánh dấu riêng các sự kiện nhận muộn, bản trùng và bước chỉ là đặt chỗ.

Sau đó trả lời:

- Ai đang giữ A tại 10:40? Bằng chứng cuối cùng nào xác nhận?
- B đã được khách nhận hay mới chỉ nằm trong tủ?
- Có thể dùng mã vận đơn VD-018 để đánh dấu cả hai kiện hoàn tất không?
- Vì sao không thể lấy dòng nhận lúc 10:08 làm bằng chứng A đã được nạp tủ?

### Nhiệm vụ 3: kiểm tra giả thuyết

Với từng giả thuyết dưới đây, ghi “được hỗ trợ”, “bị dữ kiện bác bỏ trong phạm vi bài” hoặc “chưa đủ chứng cứ”, kèm bằng chứng:

1. A đã nạp vào R05 nhưng khách lấy nhầm.
2. A chưa hoàn tất nạp tủ, đang được giữ hợp lệ ở khu lưu tạm.
3. Bản quét tới điểm nhận muộn khiến trạng thái A bị nâng sai thành sẵn sàng.
4. Hai dòng EV-A020 là hai lần tới điểm khác nhau.
5. Đơn DH-018 đã hoàn tất vì đã có POD-B01.

### Nhiệm vụ 4: đề xuất xử lý và yêu cầu thay đổi

Soạn:

- Một phương án ổn định thông tin và giữ an toàn kiện ngay khi tiếp nhận sự cố.
- Hai lựa chọn giao tiếp theo để đơn vị vận hành đưa khách chọn theo quyền hạn hiện có.
- Các điều kiện bắt buộc trước khi gửi lại thông báo nhận tại tủ.
- Cách xử lý số tiền còn phải thu; cách phản ứng nếu khách nói đã trả cho A nhưng chưa có trong bảng kê.
- Ít nhất sáu tiêu chí nghiệm thu, có ca giao một phần, quét trùng, sự kiện muộn do mất kết nối và lệch COD.

**Sản phẩm cần lập:** hồ sơ một đến hai trang hoặc bảng tương đương, kèm ma trận tiêu chí nghiệm thu. Bốn nhiệm vụ này là bộ yêu cầu của sản phẩm mẫu, được đối chiếu lần lượt ở mục 5–8; phần Bài thực hành cuối bài có bốn bài độc lập để tự giải.

## 5. Sản phẩm mẫu: hồ sơ TS-018-A và lập luận thiết kế

Kịch bản đầu-cuối của sản phẩm này dùng đúng dữ kiện mục 3: tiếp nhận phản ánh A tại 10:25, đối chiếu chuỗi bàn giao và thông báo, kiểm đếm có thẩm quyền lúc 10:36, rồi chốt hồ sơ tại 10:40. Đầu ra là kết luận có chứng cứ, bảng quyết định xử lý và phạm vi công việc còn mở, không giả định A đã được giao sau thời điểm chốt.

### 5.1. Đối chiếu nhiệm vụ 1: kết luận tại thời điểm chốt dữ liệu

Có thể mô tả sự cố như sau:

> K-018-A thuộc lần giao GD-A01 được thông báo sẵn sàng nhận tại tủ DGN-07 dù chưa có xác nhận nạp tủ hợp lệ. Khách không nhận được A trong phiên nhận lúc 10:22; kiểm đếm có thẩm quyền lúc 10:36 xác nhận A đang ở khu lưu tạm do NV-17 quản lý. K-018-B đã được khách nhận, nên đơn DH-018 mới hoàn tất một phần, còn COD của A là 320.000 đồng.

Không gọi sự việc này là mất A. Cũng không chuyển A sang “đã giao” chỉ để khớp thông báo đã phát. Trạng thái đúng cần phản ánh kiện đang lưu tạm và chờ phương án giao tiếp theo.

### 5.2. Đối chiếu nhiệm vụ 2: chuỗi trách nhiệm vật lý

```mermaid
flowchart LR
    A1["Điểm xuất giữ A"] -->|BK-X01| A2["TX-09 giữ A"]
    A2 -->|BK-TAM-003| A3["NV-17 giữ A tại khu lưu tạm"]
    A3 -->|KK-A01| A4["Xác nhận A còn hiện diện lúc 10:36"]
    B1["Điểm xuất giữ B"] -->|BK-X01| B2["TX-09 giữ B"]
    B2 -->|EV-B010| B3["Đơn vị vận hành giữ B tại tủ"]
    B3 -->|POD-B01| B4["Khách đã nhận B"]
```

Trong quy ước bài, bên vận hành tủ xác nhận tiếp nhận B qua phiên nạp hợp lệ. Với A, đặt chỗ R05 không tạo một lần bàn giao cho tủ. BK-TAM-003 xác nhận việc TX-09 đã bàn giao A cho khu lưu tạm; KK-A01 xác nhận lại hiện diện sau khi khách báo sự cố.

Chuỗi trên xác định nơi cần phối hợp xử lý tiếp, **không tự động là kết luận lỗi cá nhân hoặc trách nhiệm bồi thường**. Muốn quy trách nhiệm phải đối chiếu nhiệm vụ, quy trình áp dụng và bằng chứng vi phạm cụ thể.

### 5.3. Nguyên nhân trực tiếp, yếu tố góp phần và điều chưa được chứng minh

| Nhận định | Kết luận trong bài | Cơ sở |
|---|---|---|
| A đang ở khu lưu tạm | Đã xác nhận tại thời điểm kiểm đếm | BK-TAM-003 và KK-A01 cùng chỉ đúng A, đúng vị trí, đúng bên giữ |
| A đã hoàn tất nạp tủ | Không được chứng minh; hồ sơ hiện có cho thấy chưa hoàn tất | Đặt chỗ bị hủy, không có xác nhận nạp; A hiện diện ở khu lưu tạm |
| Trạng thái sẵn sàng có căn cứ sai | Đã xác nhận | Lịch sử trạng thái và thông báo cùng tham chiếu EV-A020 loại `ARRIVED_AT_POINT` |
| Sự kiện cũ đến muộn đã ghi đè trạng thái mới hơn về nghiệp vụ | Đã xác nhận | Sự kiện phát sinh 09:20 được nhận 10:08, sau trạng thái lưu tạm phát sinh 09:24 |
| Có phát thông báo nghiệp vụ trùng | Đã xác nhận | NTF-A01 và NTF-A02 cùng kiện, lần giao, sự kiện nguồn, kênh và người nhận |
| Mất kết nối đồng nghĩa tài xế không bàn giao | Sai | Bàn giao lưu tạm được xác nhận độc lập trên hệ thống vẫn trực tuyến |
| Một lỗi phần mềm cụ thể hoặc một cá nhân gây ra toàn bộ sự việc | Chưa đủ để kết luận sâu hơn | Chưa có bằng chứng về cấu hình, thay đổi hệ thống hoặc trách nhiệm thao tác ngoài dữ liệu đã cho |

Nguyên nhân trực tiếp của thông báo sai là nghiệp vụ đã cho phép bản ghi “đến điểm” tạo trạng thái “sẵn sàng trong tủ”. Việc xử lý sự kiện muộn làm trạng thái lưu tạm bị thay thế, còn thiếu kiểm soát trùng tạo thêm một thông báo sai. Cần kiểm tra cơ chế thực thi để xác định lỗi cụ thể, nhưng không cần đợi kết luận kỹ thuật đó mới bảo vệ khách khỏi thông tin sai và ổn định việc giữ A.

Không nên khắc phục bằng cách bỏ mọi sự kiện có giờ phát sinh cũ hơn. Một biên bản bàn giao quan trọng cũng có thể đồng bộ muộn. Quy tắc phải xem **loại sự kiện, lần giao, quan hệ bàn giao và điều kiện chuyển trạng thái**, đồng thời giữ dấu vết sự kiện cũ để tra soát.

### 5.4. Đối chiếu nhiệm vụ 3: năm giả thuyết

1. **A đã nạp vào R05 rồi khách lấy nhầm:** không được hồ sơ hỗ trợ và bị chuỗi dữ kiện của bài bác bỏ; không có nạp hoàn tất, không có POD A, A được xác nhận còn ở khu lưu tạm. Không dùng lời suy đoán để buộc khách chứng minh mình chưa lấy hàng.
2. **A đang lưu tạm hợp lệ:** được hỗ trợ bởi bàn giao hai bên và kiểm đếm sau sự cố.
3. **Bản quét muộn làm nâng sai trạng thái:** được hỗ trợ trực tiếp bởi mã nguồn sự kiện trong lịch sử trạng thái và thông báo.
4. **Hai dòng EV-A020 là hai lần tới điểm:** bị bác bỏ; cùng định danh sự kiện, cùng giờ phát sinh và cùng nội dung, chỉ khác lần tiếp nhận.
5. **Đơn hoàn tất vì có POD-B01:** bị bác bỏ; POD chỉ bao phủ B. Cần tổng hợp theo tập kiện thực tế phải giao của đơn.

Nếu một tình huống thực tế thiếu kiểm đếm hoặc thiếu nhật ký nạp, kết luận phải hẹp hơn: “chưa xác định vị trí” hoặc “chưa đủ bằng chứng nạp”, không bê nguyên đáp án của bộ dữ liệu đầy đủ này sang trường hợp khác.

### 5.5. Đối chiếu nhiệm vụ 4: bảng quyết định và lý do thiết kế

| Hạng mục đầu ra | Quyết định chốt tại 10:40 | Căn cứ và điều kiện tiếp theo |
|---|---|---|
| Vị trí và bên giữ A | DGN-07/khu lưu tạm; NV-17 giữ | BK-TAM-003 và KK-A01; mọi chuyển giữ tiếp theo cần bàn giao mới |
| Trạng thái và thông báo A | Đề nghị người có thẩm quyền đính chính về lưu tạm, chưa sẵn sàng tại tủ | Không có nạp A hoàn tất; giữ lịch sử thông báo sai và lý do sửa, không xóa EV-A020 |
| Kết quả đơn và vận đơn | Giao một phần: B đã giao, A chưa giao | POD-B01 chỉ liệt kê B/GD-B01; không đóng cả VD-018 hoặc DH-018 |
| Nghĩa vụ tiền | A còn phải thu 320.000 đồng; B không thu lại | COD gốc trừ khoản thu hợp lệ theo kiện; chưa có giao dịch A |
| Phương án giao tiếp | Chờ đơn vị vận hành thống nhất với khách: nạp lại hợp lệ hoặc nhận quầy được phép | Chỉ gửi lại thông báo tủ sau xác nhận nạp mới và đủ điều kiện thanh toán; nhận quầy cần lần giao và POD phù hợp |
| Đóng việc | Hoàn thành bước xác định vị trí; còn mở việc giao, COD và khắc phục thông báo | Không gọi toàn bộ sự cố đã giải quyết khi chỉ mới tìm thấy A |

Ba điểm phân tích thiết kế quyết định chất lượng sản phẩm:

1. **Tách vị trí, kết quả giao và tiền:** A còn tại điểm không đồng nghĩa đã nạp tủ; B đã giao không kéo theo A đã giao. Nhờ vậy kết quả một phần không làm mất nghĩa vụ COD của kiện còn lại.
2. **Gắn trạng thái với ngữ nghĩa sự kiện, không với thứ tự nhận:** EV-A020 chỉ chứng minh mốc đến, dù đến trung tâm sau BK-TAM-003. Cách này giữ được lịch sử ngoại tuyến mà không tạo điều kiện nhận sai.
3. **Tách hành động đề nghị khỏi hành động đã hoàn thành:** hồ sơ ghi rõ người có thẩm quyền cần đính chính và cần thống nhất phương án, không tạo một POD hoặc một khoản thu giả để “khép kín” vụ việc.

**Nhánh ngoại lệ:** nếu khách báo đã trả A nhưng chưa thấy giao dịch, chuyển phần tiền sang chờ đối soát, giữ nguyên COD gốc và xác minh trước khi quyết định thu tiếp hoặc hoàn. Nếu chưa có KK-A01, chỉ có thể ghi NV-17 là bên nhận bàn giao cuối đã xác nhận lúc 09:24; không được kết luận A vẫn hiện diện tại 10:40. Mẫu hồ sơ mục 7.2 và ma trận mục 8 cụ thể hóa các quyết định trên thành bàn giao công việc và điều kiện nghiệm thu.

## 6. Từ kết quả tra soát sang quy tắc nghiệp vụ

### 6.1. Tách các trục thông tin

Một nhãn duy nhất như “đã đến” thường không đủ. Hồ sơ tối thiểu nên thể hiện riêng:

| Trục | Ví dụ đúng của A tại 10:40 |
|---|---|
| Vị trí và bên giữ | DGN-07/khu lưu tạm; NV-17 theo BK-TAM-003, được KK-A01 xác nhận lại |
| Tiến độ xử lý | Chờ phương án giao tiếp theo; chưa hoàn tất nạp tủ |
| Điều kiện khách nhận | Chưa đủ điều kiện nhận tại tủ |
| Kết quả giao cho khách | Chưa có POD A; GD-A01 chưa giao thành công |
| Tiền COD | Phải thu 320.000; đã thu 0; không có hoàn tiền được duyệt |
| Thông tin khách đã nhận | Hai thông báo sẵn sàng đã phát sai, cần đính chính theo thẩm quyền |

Việc đính chính thông báo không tự đổi bên giữ kiện. Việc tìm thấy kiện không tự ghi nhận đã giao. Việc thu đủ COD cũng không thay thế bằng chứng giao hàng.

### 6.2. Các quy tắc có thể đưa vào đặc tả

| Mã | Quy tắc nghiệp vụ | Hệ quả vận hành |
|---|---|---|
| BR-01 | Quét tới điểm chỉ ghi nhận mốc đến, không đủ để xác lập sẵn sàng nhận tại tủ | Không phát thông báo lấy hàng chỉ từ `ARRIVED_AT_POINT` |
| BR-02 | Trạng thái sẵn sàng tại tủ cần xác nhận nạp hợp lệ, liên kết đúng kiện, lần giao, điểm và ô, chưa bị hủy hoặc thay thế | Không dùng đặt chỗ, mã vận đơn chung hoặc phiên nạp của B cho A |
| BR-03 | Bàn giao lưu tạm phải xác định bên giao, bên nhận, thời điểm, kiện và chứng từ | Điều phối biết đầu mối giữ hàng; không để kiện “trôi” giữa tài xế và điểm |
| BR-04 | Sự kiện đến muộn vẫn lưu vào lịch sử nhưng chỉ đổi trạng thái khi thỏa điều kiện nghiệp vụ hiện hành | Không làm A quay từ lưu tạm sang sẵn sàng chỉ vì trung tâm vừa nhận bản quét cũ |
| BR-05 | Một sự kiện nghiệp vụ được nhận lại không tạo bàn giao, khoản thu hoặc thông báo mới | Lưu dấu lần nhận lặp để tra soát, không cộng thành hai hoạt động thực tế |
| BR-06 | POD áp dụng đúng danh sách kiện và lần giao được ghi nhận | B giao xong không đóng A hoặc toàn đơn |
| BR-07 | COD theo kiện và các khoản đã thu hợp lệ quyết định số còn phải thu | A còn 320.000; không thu lại COD của B, không tự chuyển khoản B sang A |
| BR-08 | Mọi đính chính trạng thái hoặc tiền đều có căn cứ, người có thẩm quyền, lý do và lịch sử trước/sau | Không xóa bản quét cũ, sửa giờ cho đẹp hoặc tạo bằng chứng giao hàng thay thế sự thật |

Chống trùng cần phân biệt việc tiếp nhận lặp cùng sự kiện với một hoạt động mới hợp lệ. Ví dụ, một lần nạp mới sau khi xử lý ngoại lệ có định danh riêng và có bằng chứng nạp mới; không được chặn nó chỉ vì cùng mã kiện. Ngược lại, thay định danh thông báo không biến việc xử lý lại EV-A020 thành sự kiện mới.

### 6.3. Sơ đồ trạng thái phục vụ thảo luận

```mermaid
flowchart TD
    A["Kiện đến điểm"] --> B{"Nạp tủ hoàn tất hợp lệ?"}
    B -->|Không| C["Bàn giao lưu tạm có xác nhận"]
    C --> D{"Phương án tiếp theo được duyệt và khách đồng ý?"}
    D -->|Chưa| C
    D -->|Tiếp tục nhận tủ| E["Nạp mới đúng kiện, lần giao, điểm và ô"]
    E --> B
    B -->|Có| F{"Đủ điều kiện nhận và thanh toán?"}
    F -->|Chưa| G["Chờ xử lý điều kiện còn thiếu"]
    G --> F
    F -->|Đủ| H["Sẵn sàng nhận tại tủ và phát thông báo hợp lệ"]
    H --> I["Khách nhận đúng kiện, có bằng chứng"]
    D -->|Nhận quầy được phép| J["Ghi lần giao phù hợp và kiểm tra điều kiện nhận, COD"]
    J --> I
    I --> K["Đã giao đúng kiện cho khách"]
```

Sơ đồ chỉ mô tả nhánh liên quan bài. Một sự kiện tới điểm đồng bộ muộn không tạo đường tắt từ “lưu tạm” sang “sẵn sàng”. Nếu chuyển sang giao tại quầy, cần ghi nhận phương thức và lần giao phù hợp thay vì dựng một phiên nạp tủ không hề xảy ra.

## 7. Phương án xử lý hợp lệ và hồ sơ tra soát

### 7.1. Thứ tự công việc

**Bước 1: bảo toàn chứng cứ và ổn định quyền giữ kiện.** Liên kết TS-018-A với đúng A, VD-018 và GD-A01; lưu tham chiếu các bản ghi nguồn. Xác nhận NV-17 tiếp tục giữ A theo quy trình, tránh điều chuyển khi chưa có bàn giao mới. Không cần dừng hoạt động của cả điểm nếu chưa có căn cứ ảnh hưởng rộng.

**Bước 2: kiểm soát thông tin gây hiểu nhầm.** Đề nghị người có thẩm quyền đính chính trạng thái sẵn sàng sai, ngăn gửi lại thông báo cho cùng điều kiện không hợp lệ và xác minh hiệu lực của hướng dẫn nhận cũ. Nội dung cập nhật phải nêu rằng A chưa sẵn sàng nhận tại tủ, không mô tả A bị mất hoặc đã giao. Không hứa giờ có thể nhận khi chưa có xác nhận từ vận hành.

**Bước 3: xác nhận phương án tiếp theo.** Đơn vị vận hành có thể đưa khách chọn, nếu quy trình cho phép:

- Tiếp tục nhận tại tủ sau khi có ô phù hợp, nạp thành công và đáp ứng điều kiện COD; chỉ báo nhận lại sau khi đã kiểm chứng.
- Chuyển sang nhận tại quầy được phép, với sự đồng ý của khách, đối chiếu người nhận, chứng từ giao và COD đúng kiện.

Đây là lựa chọn cần được thống nhất, không phải các hành động đã hoàn thành trong dữ liệu bài. Không yêu cầu nhân viên trao kiện ngoài luồng chỉ vì khách đưa được ảnh thông báo.

**Bước 4: đối chiếu tiền trước khi thu hoặc hoàn.** A còn phải thu 320.000 đồng. Nếu phát sinh lời khách báo đã trả A, mở đối chiếu khoản thu: mã giao dịch, số tiền, thời điểm, trạng thái thanh toán và liên kết kiện/lần giao. Không yêu cầu thu lần hai chỉ vì bảng kê chậm cập nhật, cũng không xác nhận đã thanh toán hoặc hoàn tiền chỉ từ ảnh chụp chưa xác minh. Khi dữ liệu tiền mâu thuẫn, đánh dấu chờ đối soát và thực hiện theo quyền xử lý ngoại lệ hiện có.

**Bước 5: kiểm chứng kết quả, rồi mới đóng phần việc.** Đóng việc tìm vị trí khi có bằng chứng xác nhận A; đóng việc giao khi có kết quả giao hoặc kết quả xử lý khác được chấp thuận; đóng việc tiền khi đã đối soát. Lỗi phát thông báo có thể còn là hạng mục khắc phục riêng, không được đánh dấu đã sửa chỉ vì đã tìm thấy A.

### 7.2. Mẫu ghi nhận ngắn tại 10:40

```text
Hồ sơ: TS-018-A
Phạm vi: K-018-A / VD-018 / GD-A01 / DGN-07
Phản ánh: Đã nhận thông báo sẵn sàng nhưng không nhận được A tại tủ.

Đã xác minh:
- A đang ở khu lưu tạm do NV-17 giữ; căn cứ BK-TAM-003, KK-A01.
- Chưa có nạp tủ hoàn tất hoặc POD của A.
- Hai thông báo sai cùng tham chiếu EV-A020; sự kiện này phát sinh 09:20,
  đến trung tâm 10:08 và được nhận lặp một lần.
- B đã giao theo POD-B01; COD B 180.000 đã thu theo TT-B01/RC-B01.
- COD A còn 320.000, chưa có khoản thu được xác nhận.

Kết luận phạm vi:
- Chưa có căn cứ ghi mất A; đơn mới hoàn tất một phần.
- Trạng thái sẵn sàng tại tủ của A không phù hợp bằng chứng.

Việc còn mở:
- Điều phối điểm: đính chính theo thẩm quyền và giữ A an toàn.
- Bộ phận chăm sóc: thống nhất phương án nhận hợp lệ với khách.
- Bộ phận đối soát: theo dõi khoản COD của A khi thực hiện giao tiếp theo.
- Chủ quy trình/hệ thống: sửa điều kiện sẵn sàng, xử lý sự kiện muộn và chống trùng.

Chưa được ghi nhận: khách đồng ý phương án mới; A được giao; đã thu COD A;
lỗi thông báo đã được khắc phục.
```

Nếu cần chia sẻ trích xuất với bên phối hợp, chỉ chia sẻ phần họ cần và theo quyền truy cập. Không đưa mã nhận hàng, dữ liệu nhận diện đầy đủ hoặc thông tin thanh toán nhạy cảm vào nhóm trao đổi rộng. Hồ sơ nên giữ tham chiếu đến chứng cứ gốc thay vì sao chép tràn lan.

## 8. Ma trận tiêu chí nghiệm thu

Các tiêu chí dưới đây kiểm tra kết quả nghiệp vụ, không chỉ kiểm tra màn hình có đổi chữ hay không.

| Ca | Dữ kiện đưa vào | Kết quả cần nghiệm thu |
|---|---|---|
| AT-01: chỉ tới điểm | A có `ARRIVED_AT_POINT`, chưa có nạp hoàn tất | Chỉ ghi nhận mốc đến; không tạo trạng thái sẵn sàng, không phát thông báo lấy tại tủ |
| AT-02: chỉ đặt chỗ | Có RSV-A01, sau đó hủy vì không phù hợp | Không coi A đã ở R05; giữ lịch sử đặt/hủy; có nhánh ngoại lệ và đầu mối giữ kiện |
| AT-03: bàn giao lưu tạm | Có BK-TAM-003 đầy đủ hai bên và mã A | Vị trí/bên giữ của A phản ánh khu lưu tạm và NV-17; không coi là khách nhận |
| AT-04: mất kết nối, sai thứ tự | Nhận sự kiện tới điểm phát sinh 09:20 sau trạng thái lưu tạm 09:24 | Lưu cả hai thời điểm, không nâng A thành sẵn sàng; không làm mất chứng cứ lưu tạm |
| AT-05: nhận lặp | EV-A020 được gửi lại cùng định danh và nội dung | Có thể thấy lần nhận lặp trong nhật ký; không thêm lần bàn giao, lần giao thành công hoặc thông báo nghiệp vụ |
| AT-06: sai liên kết kiện | Có xác nhận nạp của B nhưng đang xét điều kiện A | A không đủ điều kiện; chứng cứ của B không được dùng thay cho A dù chung vận đơn |
| AT-07: nạp mới hợp lệ | Sau xử lý ngoại lệ, A có lần nạp mới hợp lệ, liên kết đúng và đủ điều kiện thanh toán | A mới được chuyển sẵn sàng; thông báo tham chiếu sự kiện nạp mới, không tái dùng EV-A020; xử lý lặp sự kiện nạp không phát thêm thông báo cùng mục đích |
| AT-08: giao một phần | B có POD-B01, A chưa có kết quả giao | B hoàn tất riêng; đơn hiển thị giao một phần; A vẫn mở; không tự thu hoặc xóa COD A |
| AT-09: COD bình thường | B đã thu 180.000; giao tiếp A theo phương án được phép | Số còn phải thu là 320.000; tổng thu sau khi A thanh toán hợp lệ là 500.000; không thu lại B |
| AT-10: lệch tiền | Phát sinh khoản khai báo thu A 350.000 thay vì 320.000 | Nhận diện chênh 30.000; giữ nguyên nghĩa vụ COD gốc, mở đối soát và chỉ điều chỉnh/hoàn theo thẩm quyền; không âm thầm sửa COD thành 350.000 |
| AT-11: tiền chưa rõ | Khách báo đã trả A nhưng trạng thái giao dịch còn chờ hoặc chưa tìm thấy | Không tự coi là đã thu hay yêu cầu thu lần hai; có hồ sơ đối soát, bên xử lý và trạng thái chờ rõ ràng |
| AT-12: sửa trạng thái | Người được phép đính chính A từ sẵn sàng sai về lưu tạm | Có lý do, chứng cứ, người thực hiện, thời điểm và lịch sử trước/sau; không xóa thông báo sai đã gửi khỏi hồ sơ |
| AT-13: chuyển nhận tại quầy | Có phê duyệt phương thức, khách đồng ý, lập lần giao phù hợp và giao thành công | POD mới chỉ đúng A và phương thức thực tế; ghi COD theo giao dịch thực; không tạo phiên nạp hoặc POD tủ giả |
| AT-14: đóng tra soát | Đã xác định A nhưng chưa giao tiếp và chưa xử lý xong lỗi thông báo | Có thể đóng bước xác định vị trí, nhưng không ghi toàn bộ sự cố đã giải quyết hoặc đơn đã hoàn tất |

Với AT-10, đây là biến thể kiểm thử độc lập, không cộng thêm vào bảng kê gốc đến 10:40. Tương tự, AT-07 và AT-13 là hai nhánh tiếp theo khác nhau, không giả định cả hai cùng được thực hiện cho một lần giao.

## 9. Tự kiểm tra trước khi kết luận

Một hồ sơ đạt yêu cầu phải trả lời được bốn câu hỏi bằng tham chiếu chứng cứ:

1. **Đúng kiện nào, trong lần giao nào?** Không chỉ có mã đơn hoặc một ảnh thông báo.
2. **Bên nào đang giữ kiện, xác nhận gần nhất lúc nào?** Không dùng trạng thái tổng hợp thay cho bàn giao và kiểm đếm.
3. **Khách đã thực sự nhận chưa và tiền đã đi đến đâu?** POD, thu hộ và thông báo là ba loại bằng chứng khác nhau.
4. **Bước tiếp theo nào được phép, cần điều kiện gì?** Không đổi nhãn để che sai lệch, không giao ngoài quy trình, không thu lại khoản đã thu.

Trong tình huống này, bài học chính không phải “tủ trống là mất hàng” mà là: **thông báo phải được sinh từ điều kiện nghiệp vụ đã được chứng minh; tra soát phải lần theo đúng kiện, đúng bàn giao, đúng thời điểm và đúng khoản tiền.**

## Lỗi thường gặp và cách sửa

| # | Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|---|
| 1 | Thấy ảnh thông báo rồi ghi A đã nạp tủ | Nhầm thông tin đã phát với bằng chứng vật lý; điều phối tìm sai nơi, khách tiếp tục nhận hướng dẫn sai | Sai: lấy NTF-A01 làm chứng cứ nạp. Đúng: đối chiếu phiên nạp đúng A/GD-A01 và BK-TAM-003; thiếu nạp hợp lệ thì chưa được ghi sẵn sàng |
| 2 | Ghi cả đơn hoàn tất vì có POD-B01 | Tổng hợp từ một kiện sang mọi kiện; làm biến mất A và số COD còn phải thu | Duyệt tập kiện của DH-018, gắn POD từng kiện/lần giao; B hoàn tất, A còn mở, đơn giao một phần |
| 3 | Lấy `received_at` mới nhất làm trạng thái đúng | Bỏ qua giờ phát sinh và loại sự kiện; bản quét ngoại tuyến ghi đè lưu tạm | Lưu cả hai giờ, dựng quan hệ bàn giao; EV-A020 được bổ sung lịch sử nhưng không thỏa BR-02 để nâng thành sẵn sàng |
| 4 | Cộng hai dòng EV-A020 thành hai lần tới điểm hoặc gửi hai thông báo | Không phân biệt nhận lặp với hoạt động mới; tăng giả sản lượng và gây phiền khách | Nhận diện cùng định danh, nội dung và nguồn; giữ vết nhận lặp, không tạo thêm bàn giao hay thông báo. Nếu cùng mã nhưng nội dung khác, đưa vào tra soát xung đột thay vì âm thầm bỏ |
| 5 | Sửa bằng cách xóa thông báo sai hoặc tạo POD A cho khớp màn hình | Ưu tiên làm đẹp trạng thái hơn sự thật; phá dấu vết kiểm tra và có thể quy sai trách nhiệm | Người có quyền ghi đính chính kèm lý do, chứng cứ và lịch sử trước/sau; chỉ tạo POD khi có giao thực tế được xác nhận |
| 6 | Thu lại 500.000 đồng hoặc lấy tiền B gán sang A | Không đối chiếu COD theo kiện; thu trùng hoặc che lệch tiền | Tại mốc chốt, A còn 320.000 đồng, B còn 0; nếu khoản thu A bị tranh chấp, mở đối soát trước quyết định thu tiếp hoặc hoàn |
| 7 | Yêu cầu khách gửi mã bí mật hoặc tự kiểm tra vật lý ngoài quyền hạn | Nhầm nhu cầu tra soát với quyền truy cập; lộ thông tin và mất kiểm soát bàn giao | Chỉ xin trích xuất đã được cấp quyền và tham chiếu chứng cứ; kiểm tra vật lý do đơn vị được phép thực hiện, ghi người thực hiện và kết quả, không thử mã hoặc can thiệp tủ |

## Bài thực hành

Bốn bài dưới đây là các tình huống giả lập **độc lập**, không cộng số tiền hoặc sự kiện sang TS-018-A hay sang bài khác. Mỗi bài cung cấp đủ đầu vào, không cần lấy kết quả bài trước.

### Bài 1. Phân loại bằng chứng và xác định bên giữ

**Đầu vào:** kiện K-101 có quét đến điểm P-11 lúc 08:00; đặt chỗ ô S1 lúc 08:02; hủy đặt chỗ lúc 08:04 vì không phù hợp. Biên bản BG-101 lúc 08:06 xác nhận tài xế giao cho nhân viên N-11 tại khu lưu tạm. Lúc 08:30, kiểm đếm được phân quyền KK-101 xác nhận đúng K-101 còn tại đó. Nhật ký đầy đủ đến 08:35 không có xác nhận nạp hoặc POD; khách đã nhận một thông báo sẵn sàng lúc 08:10.

**Yêu cầu đầu ra:** lập ba dòng “vị trí/bên giữ”, “kết quả giao”, “tính hợp lệ thông báo”, mỗi dòng chỉ rõ chứng cứ; nêu một bước xử lý được phép và một điều chưa được kết luận.

### Bài 2. Xử lý muộn và nhận lặp

**Đầu vào:** kiện K-202/lần giao G-202 có sự kiện E-1 loại `ARRIVED_AT_POINT`, phát sinh 09:00, nhận 09:20; biên bản E-2 lưu tạm có hai bên xác nhận, phát sinh 09:05, nhận 09:05:02. Bản gửi lại E-1 có cùng định danh/nội dung, nhận 09:20:10. Đến 09:25 chưa có xác nhận nạp tủ. Quy ước: quét tới điểm không đủ điều kiện sẵn sàng; nhận lặp không tạo tác động nghiệp vụ mới.

**Yêu cầu đầu ra:** sắp ba bản tiếp nhận theo logic nghiệp vụ, ghi trạng thái cần giữ ở 09:25, số thông báo sẵn sàng được phép tạo từ chúng và hai tiêu chí Given–When–Then cho ca muộn/trùng.

### Bài 3. Giao một phần và lệch COD

**Đầu vào:** đơn D-303 gồm K-303-X có COD 210.000 đồng và K-303-Y có COD 90.000 đồng. X đã có POD và giao dịch thành công 210.000 đồng. Y đang lưu tạm, chưa có POD. Một bảng kê tạm ghi đã thu Y 120.000 đồng nhưng chưa xác minh được giao dịch; khách cũng nói đã trả 120.000 đồng. Không có điều chỉnh COD, hoàn tiền hoặc khoản thu nào khác được duyệt.

**Yêu cầu đầu ra:** tính tổng COD gốc, tổng đã xác nhận thu và nghĩa vụ còn lại theo khoản đã xác nhận; tính chênh lệch đang tranh chấp của Y. Phân biệt số chưa đối soát với số sẽ yêu cầu khách nộp ngay; nêu cách xử lý nếu sau đó xác minh 120.000 đồng của Y thực sự đã thu thành công.

### Bài 4. Thiết kế bộ quy tắc khép kín tra soát

**Đầu vào:** K-404/G-404 tại điểm P-44 có thông báo sẵn sàng sai do quét đến điểm; biên bản và kiểm đếm được phân quyền xác nhận kiện đang lưu tạm. COD 160.000 đồng, chưa có giao dịch thu hoặc POD. Chính sách giả lập cho phép tiếp tục nạp tủ sau khi có ô phù hợp hoặc nhận tại quầy khi khách đồng ý. Nhận tại tủ chỉ hợp lệ sau xác nhận nạp và thanh toán thành công; nhận tại quầy cần lần giao phù hợp, thu đúng COD và POD. Hai phương án là lựa chọn thay thế, chưa phương án nào được khách chọn.

**Yêu cầu đầu ra:** viết bảng quyết định tối thiểu bốn dòng bao phủ trạng thái hiện tại, hai phương án giao và sự kiện cũ nhận lại sau khi đã giao. Viết ba tiêu chí Given–When–Then cho nạp chưa trả tiền, giao quầy hợp lệ và đóng hồ sơ. Phân biệt điều kiện đóng bước xác định vị trí với đóng giao/tiền, đồng thời giữ hạng mục sửa thông báo nếu chưa được kiểm chứng.

<details>
<summary>Đáp án gợi ý cho Bài thực hành 1–4</summary>

**Bài 1.** Vị trí/bên giữ: khu lưu tạm P-11, N-11, theo BG-101 và KK-101; kết quả giao: chưa có bằng chứng giao khách vì thiếu POD; thông báo: sai điều kiện, vì đặt chỗ đã hủy và không có nạp hoàn tất. Bước được phép là yêu cầu người có thẩm quyền đính chính và thống nhất phương án nhận hợp lệ. Không kết luận mất hàng hoặc khách đã lấy: kiểm đếm vẫn xác nhận đúng kiện tại điểm, còn thông báo không chứng minh bàn giao cho khách.

**Bài 2.** Thứ tự nghiệp vụ là E-1 phát sinh 09:00 → E-2 phát sinh 09:05; bản E-1 nhận 09:20:10 chỉ là một lần tiếp nhận lặp, không phải bước vật lý thứ ba. Giữ trạng thái lưu tạm theo E-2; số thông báo sẵn sàng hợp lệ là **0**, vì cả ba bản tiếp nhận đều không phải nạp tủ hoàn tất. Hai tiêu chí mẫu:

1. **Given** K-202 đang lưu tạm theo E-2, **When** E-1 phát sinh trước đó được đồng bộ muộn, **Then** lưu đủ hai giờ và lịch sử nhưng không nâng thành sẵn sàng hoặc phát thông báo nhận tủ.
2. **Given** E-1 đã được xử lý, **When** nhận lại cùng định danh và nội dung, **Then** ghi dấu nhận lặp, không tạo thêm bàn giao hay thông báo. Phải kiểm tra ngữ nghĩa và điều kiện chuyển trạng thái, không chỉ sắp xếp theo giờ nhận.

**Bài 3.** COD gốc = 210.000 + 90.000 = **300.000 đồng**. Khoản đã xác nhận thu = **210.000 đồng**; phần nghĩa vụ chưa được tất toán theo chứng cứ đã xác nhận = **90.000 đồng** của Y. Khoản kê tạm Y 120.000 đồng cao hơn COD Y **30.000 đồng**, nhưng chưa được cộng vào số thu đã xác minh. Đây không phải căn cứ để yêu cầu khách trả ngay thêm 90.000 đồng: phải mở đối soát khoản khách báo đã trả để tránh thu trùng. Nếu xác minh Y thực sự đã thu 120.000 đồng, tổng thực thu là **330.000 đồng**, vượt tổng COD **30.000 đồng**; Y không còn COD phải thu, mở xử lý thu thừa 30.000 đồng theo thẩm quyền, không đổi COD Y thành 120.000 đồng. Đơn vẫn giao một phần cho đến khi Y có kết quả giao phù hợp, vì tiền không thay thế POD.

**Bài 4.** Bảng quyết định mẫu:

| Điều kiện | Trạng thái/kết quả được ghi | Việc tiếp theo và kiểm soát |
|---|---|---|
| Hiện tại: lưu tạm đã kiểm đếm, chưa chọn phương án | Xác định được vị trí, chưa giao, COD chưa thu | Đính chính theo quyền hạn, giữ chứng cứ và chờ lựa chọn hợp lệ; không ghi đã giao |
| Khách chọn tủ; nạp mới hợp lệ và trả đủ 160.000 đồng | Đủ điều kiện sẵn sàng; chỉ ghi đã giao sau bằng chứng nhận khách | Thông báo gắn nạp mới, đúng kiện/lần giao; không tái dùng sự kiện đến điểm |
| Khách đồng ý quầy; có lần giao phù hợp, thu đủ COD và POD | Đã giao K-404 tại quầy, COD đã thu | Lưu giao dịch/POD thực tế, không tạo phiên nạp tủ giả |
| Sự kiện đến điểm cũ nhận lại sau khi đã giao | Không hạ hoặc nâng sai trạng thái đã giao | Giữ lịch sử nhận lặp/muộn, không phát lại thông báo tủ hoặc thu thêm |

1. **Given** nạp tủ K-404 hợp lệ nhưng chưa thanh toán, **When** xét điều kiện nhận, **Then** chưa phát thông báo sẵn sàng và chưa cho kết luận đủ điều kiện nhận tủ, vì chính sách bài này yêu cầu đã trả tiền.
2. **Given** khách đồng ý nhận quầy, **When** lần giao phù hợp có POD đúng K-404 và giao dịch thành công 160.000 đồng, **Then** ghi giao quầy hoàn tất, COD còn 0 và không tạo bằng chứng nạp tủ.
3. **Given** đã có kiểm đếm hợp lệ, **When** xét đóng hồ sơ, **Then** có thể đóng bước xác định vị trí; chỉ đóng giao/tiền khi có chứng cứ tương ứng, và hạng mục sửa thông báo vẫn mở nếu chưa kiểm chứng khắc phục. Việc tách các phần việc giúp không dùng “đã tìm thấy kiện” để che kết quả giao và tiền còn thiếu.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao ảnh thông báo sẵn sàng và trạng thái ô trống không đủ để kết luận khách đã lấy kiện?
2. Đặt chỗ ô tủ khác xác nhận nạp ở điểm nghiệp vụ nào?
3. Vì sao không nên loại bỏ mọi sự kiện có `occurred_at` cũ hơn trạng thái hiện tại?
4. Khi cùng định danh sự kiện được nhận lại nhưng nội dung khác bản đầu, có nên coi ngay đó là bản trùng vô hại không?
5. Khách đã trả đủ COD nhưng chưa có POD thì có thể đóng kết quả giao không? Vì sao?
6. Một lần nạp mới hợp lệ của cùng kiện khác việc phát lại thông báo từ sự kiện cũ như thế nào?

<details>
<summary>Đáp án gợi ý cho Câu hỏi tự kiểm tra 1–6</summary>

1. Thông báo chỉ chứng minh hệ thống đã phát tin, còn tín hiệu ô trống không định danh được kiện hoặc người nhận. Cần liên kết sự kiện nạp, lần nhận và bằng chứng giao đúng kiện mới kết luận khách đã nhận.
2. Đặt chỗ là phân bổ khả năng chứa, chưa chuyển quyền giữ kiện. Xác nhận nạp hợp lệ chứng minh bước tiếp nhận thực tế theo quy trình, có liên kết kiện/lần giao/điểm/ô; dù vậy nó vẫn chưa phải POD khách nhận.
3. Biên bản bàn giao hợp lệ cũng có thể đồng bộ muộn khi mất kết nối. Phải lưu để dựng lại chuỗi trách nhiệm và xét loại sự kiện, quan hệ bàn giao, điều kiện chuyển trạng thái; xóa theo tuổi sự kiện có thể làm mất chứng cứ quan trọng.
4. Không. Đây là xung đột cần đối chiếu nguồn và phân quyền xử lý; không áp dụng cả hai tác động hoặc âm thầm ghi đè. Chống trùng dựa vào nhận diện cùng sự kiện và nội dung nhất quán, không phải bỏ qua mọi mâu thuẫn có cùng mã.
5. Không. Thanh toán chứng minh kết quả tiền, không chứng minh bàn giao vật lý; phải giữ kết quả giao chưa xác nhận và kiểm tra bằng chứng giao riêng, tránh tạo POD chỉ để khớp khoản thu.
6. Nạp mới là hoạt động vật lý có định danh và bằng chứng mới, được xét lại theo điều kiện hiện hành. Phát lại từ cùng sự kiện cũ không tạo hoạt động mới; đổi mã thông báo không làm sự kiện đó trở thành căn cứ nạp hợp lệ.

</details>

## Checklist nghiệm thu

- [ ] Hồ sơ chỉ rõ mã kiện và lần giao bị phản ánh, liên kết được đơn và vận đơn mà không gộp nhầm kết quả các kiện.
- [ ] Phản ánh của khách, giả thuyết và sự kiện đã xác minh được ghi tách biệt, mỗi kết luận có chứng cứ nguồn.
- [ ] Bảng thời gian giữ cả giờ phát sinh và giờ tiếp nhận, nhận diện được sự kiện muộn và bản tiếp nhận lặp.
- [ ] Mỗi bàn giao vật lý có bên giao, bên nhận, vị trí và chứng từ; đặt chỗ không được tính thành bàn giao.
- [ ] Kết luận vị trí nêu mốc kiểm đếm gần nhất; nếu thiếu xác minh hiện diện thì ghi rõ giới hạn, không mặc định bên giữ cuối vẫn còn kiện.
- [ ] Quy tắc sẵn sàng yêu cầu nạp hợp lệ đúng kiện/lần giao/điểm/ô và điều kiện thanh toán theo phương thức; quét đến điểm không tạo đường tắt.
- [ ] Ca nhận trùng và đồng bộ muộn không tạo thông báo, POD hoặc khoản thu mới; nạp mới hợp lệ không bị chặn chỉ vì cùng mã kiện.
- [ ] Giao một phần được tổng hợp từ tập kiện và POD tương ứng; chưa đóng toàn đơn khi còn kiện chưa giao.
- [ ] COD gốc, đã thu xác nhận, khoản chờ đối soát và còn phải thu được tách rõ; có phương án thu thừa và tránh thu lần hai khi tiền đang tranh chấp.
- [ ] Mọi đính chính có căn cứ, người có thẩm quyền, thời điểm và lịch sử trước/sau; không xóa bằng chứng sai hoặc dựng POD giả.
- [ ] Phương án nhận tiếp có điều kiện vận hành và sự đồng ý cần thiết; tra soát không yêu cầu mã bí mật hoặc kiểm tra vật lý ngoài quyền hạn.
- [ ] Đóng bước tìm vị trí, đóng giao/tiền và khắc phục thông báo có điều kiện riêng; không ghi đã sửa lỗi khi chưa kiểm chứng.

## Tài liệu tham khảo

Các nguồn dưới đây hỗ trợ thiết kế định danh, ngữ nghĩa sự kiện và truy xuất bàn giao; không thay thế quy trình tủ, điều kiện thanh toán hoặc quyền hạn của đơn vị vận hành. Các mã sự kiện và quy tắc trong tình huống là quy ước của bài, không khẳng định là tên sự kiện bắt buộc của tiêu chuẩn.

1. [GS1 — EPCIS Standard](https://ref.gs1.org/standards/epcis/)
   Tra cứu mô hình sự kiện truy xuất, thời điểm sự kiện/ghi nhận và các trường địa điểm, bước nghiệp vụ để dựng chuỗi chứng cứ khi dữ liệu đồng bộ muộn.
2. [GS1 — Core Business Vocabulary Standard](https://ref.gs1.org/standards/cbv/)
   Tra cứu từ vựng chuẩn cho bước nghiệp vụ và tình trạng đối tượng, hỗ trợ phân biệt mốc đến điểm, lưu giữ và giao nhận thay vì suy từ một nhãn “đã đến”.
3. [GS1 — General Specifications](https://www.gs1.org/)
   Từ trang chính thức, tìm tài liệu **GS1 General Specifications**, phần SSCC và quy tắc định danh đơn vị logistics, để kiểm tra cách nhận diện đơn vị vật lý khi đối chiếu quét mã. Không mặc định mã kiện nội bộ trong bài là SSCC hoặc đồng nhất mã kiện với mã đơn hàng.
