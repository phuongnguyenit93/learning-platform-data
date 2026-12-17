# Chuyển đổi đơn vị đo, tiền tệ và múi giờ khi nhận dữ liệu

> **Trọng tâm bài học:** Chuẩn hóa đơn vị đo, tiền tệ và thời gian để dữ liệu nhận vào giữ đúng ý nghĩa khi chia tải, cập nhật bàn giao và đối soát COD. **Nguyên tắc cốt lõi:** Luôn giữ bản gốc, xác định đúng đối tượng và phiên bản quy tắc trước khi chuyển đổi; một bản tin gửi lại không được tạo thêm trạng thái giao hoặc khoản thu.

## Mục tiêu học tập

- Phân biệt số đo của kiện, khoản tiền của đơn/vận đơn và thời điểm của từng sự kiện trong một lần giao.
- Tính được khối lượng chuẩn, khối lượng thể tích và khối lượng tính cước theo cấp làm tròn đã quy định.
- Chuẩn hóa số tiền theo mã tiền và cách biểu diễn; tách tiền gốc, tiền báo cáo và nghĩa vụ COD.
- Chuyển thời điểm có độ lệch sang UTC và ngày vận hành địa phương mà vẫn giữ riêng giờ xảy ra, giờ nhận và giờ xử lý.
- Thiết kế tiêu chí nghiệm thu cho thiếu đơn vị, trùng sự kiện, nhận sai thứ tự, giao một phần và chênh lệch bảng kê COD.


Một kiện hàng nặng `1250 g` có thể bị tính như `1250 kg` nếu bên nhận bỏ qua đơn vị. Một số tiền `300000` có thể bị chia thêm cho 100 dù nguồn đã gửi theo đồng. Một lần giao ngay sau nửa đêm tại nơi nhận có thể rơi vào ngày hôm trước khi lưu theo UTC. Cả ba lỗi đều có thể đi qua tích hợp mà không gây lỗi kỹ thuật, nhưng làm sai chia tuyến, tính cước, đối soát hoặc kết luận giao đúng hạn.

Trong nghiệp vụ logistics, chuyển đổi dữ liệu không chỉ là đổi cách hiển thị. Mục tiêu là giữ nguyên ý nghĩa của lần cân đo, khoản tiền và thời điểm xảy ra sự kiện khi dữ liệu đi từ người gửi, kho, đơn vị vận chuyển hoặc ứng dụng giao nhận vào hệ thống quản lý.

Bài này tập trung vào quy tắc nhận dữ liệu và hệ quả vận hành. Các con số, tỷ giá và quy tắc tính cước dưới đây đều là giả định phục vụ học tập, không phải biểu phí, tỷ giá hiện hành hay hướng dẫn tài chính.

## 1. Xác định đối tượng trước khi chuyển đổi

Cùng một trường `amount` hoặc `weight` nhưng gắn với đối tượng khác nhau sẽ mang ý nghĩa khác nhau. Trước khi chuẩn hóa, cần biết dữ liệu đang mô tả điều gì:

| Đối tượng | Vai trò trong tình huống logistics | Sai sót cần tránh |
|---|---|---|
| Đơn hàng | Yêu cầu thương mại của khách; có thể được tách thành nhiều kiện | Lấy khối lượng của một kiện làm khối lượng cả đơn |
| Kiện hàng | Đơn vị vật lý được đóng gói, cân đo, quét và bàn giao | Cộng lại khối lượng kiện mỗi lần nhận một bản quét trùng |
| Vận đơn | Hồ sơ vận chuyển theo thỏa thuận của đơn vị vận chuyển; ví dụ trong bài, một vận đơn chứa hai kiện | Mặc định quan hệ một vận đơn luôn tương ứng một kiện ở mọi đối tác |
| Lần giao | Một lần thực hiện việc giao tại điểm nhận, có kết quả cho từng kiện | Gán kết quả giao của một kiện cho toàn bộ vận đơn hoặc xem lần gửi lại dữ liệu là lần giao mới |

Cần quy định rõ dữ liệu cân đo thuộc lúc tiếp nhận, lúc tái cân tại kho hay lúc xuất tuyến. Giá trị mới từ cân tại kho không tự động thay thế số đo dùng để báo giá nếu chưa có quy tắc chấp nhận tái cân. Tương tự, thời điểm nhận bản tin không phải thời điểm bàn giao kiện.

Một bộ dữ liệu chuẩn nên giữ đồng thời:

- Dữ liệu gốc: giá trị, đơn vị, mã tiền, chuỗi thời gian và bên gửi.
- Dữ liệu chuẩn hóa: giá trị theo đơn vị nội bộ, số tiền có mã tiền, thời điểm UTC.
- Dấu vết chuyển đổi: phiên bản hợp đồng dữ liệu, quy tắc làm tròn, tỷ giá nếu có và lý do xử lý ngoại lệ.
- Danh tính nghiệp vụ: mã đơn, mã kiện, mã vận đơn, mã lần giao và mã sự kiện khi có liên quan.

Giữ dữ liệu gốc giúp giải thích chênh lệch mà không phải suy ngược từ một giá trị đã làm tròn.

## 2. Lập hợp đồng dữ liệu theo nguồn nhận

Không nên đoán đơn vị dựa vào độ lớn của con số hoặc đoán múi giờ dựa vào địa chỉ khách hàng. Mỗi nguồn tích hợp cần có hồ sơ dữ liệu đã thống nhất với bên gửi.

| Nhóm trường | Nội dung phải thống nhất | Câu hỏi vận hành cần trả lời |
|---|---|---|
| Khối lượng | Tên đại lượng, đơn vị, độ chia của cân, số lẻ được phép | Đây là khối lượng cả bao bì hay khối lượng hàng bên trong? |
| Kích thước | Đơn vị của từng chiều, cách đo, giá trị thiếu | Kích thước sau đóng gói hay kích thước sản phẩm? |
| Số lượng | Cái, hộp, thùng, kiện; quy cách nếu được phép quy đổi | Một thùng có luôn cùng số cái không? |
| Tiền | Mã tiền, loại khoản tiền, số tiền theo đơn vị chính hay đơn vị nhỏ nhất | Đây là tiền COD phải thu, đã thu, cước hay giá trị khai báo? |
| Tỷ giá | Chiều quy đổi, ngày hiệu lực, nguồn được duyệt, phạm vi sử dụng | Dùng để lập báo cáo hay xác định nghĩa vụ thanh toán? |
| Thời gian | Định dạng, UTC/độ lệch/múi giờ, ý nghĩa nghiệp vụ | Đây là lúc quét, lúc giao, lúc thiết bị tạo dữ liệu hay lúc máy chủ nhận? |
| Định dạng số | Dấu thập phân, dấu phân nhóm, có cho phép ký hiệu đơn vị kèm số không | Chuỗi `1,250` là một phẩy hai năm hay một nghìn hai trăm năm mươi? |

Nếu hai nguồn dùng hai quy ước khác nhau, phải có hai cấu hình tương ứng. Không áp dụng thao tác thay mọi dấu phẩy thành dấu chấm trên toàn bộ luồng dữ liệu.

Ví dụ, nguồn A quy định `1,250` theo định dạng thập phân dấu phẩy thì giá trị là `1.250`. Nguồn B quy định dấu phẩy phân nhóm hàng nghìn thì cùng chuỗi đó là `1250`. Nếu không xác định được nguồn hoặc phiên bản định dạng, cách an toàn là đưa bản ghi vào hàng chờ làm rõ, không chọn cách hiểu có vẻ hợp lý hơn.

Trạng thái tiếp nhận dữ liệu cũng phải tách khỏi trạng thái vận chuyển. `CHỜ_LÀM_RÕ_ĐƠN_VỊ` là vấn đề tích hợp; nó không có nghĩa kiện đã giao thất bại. Với cập nhật của một kiện đã tồn tại, hệ thống giữ trạng thái hợp lệ gần nhất, đồng thời cho người vận hành thấy bản cập nhật nào đang bị giữ lại.

## 3. Chuẩn hóa đơn vị đo nhưng không làm mất căn cứ tính cước

### 3.1. Tách chuyển đổi vật lý khỏi quy tắc tính cước

Các quy đổi sau giữ nguyên đại lượng vật lý:

```text
Khối lượng chuẩn (kg) = khối lượng (g) / 1000
Chiều dài chuẩn (cm) = chiều dài (mm) / 10
Chiều dài chuẩn (cm) = chiều dài (m) × 100
```

Nếu nhận đơn vị khác, hợp đồng dữ liệu phải có bảng hệ số rõ ràng. Không coi hai ký hiệu gần giống nhau là cùng đơn vị. Đơn vị thể tích cũng phải được xử lý theo thể tích, không áp dụng hệ số đổi chiều dài trực tiếp cho thể tích.

Khối lượng quy đổi để tính cước lại là quy tắc thương mại. Ví dụ giả định của bài:

```text
Khối lượng thể tích (kg) = dài (cm) × rộng (cm) × cao (cm) / 5000
Khối lượng tính cước trước làm tròn = max(khối lượng thực, khối lượng thể tích)
Khối lượng tính cước cuối = làm tròn lên theo nấc 0.5 kg cho từng kiện
```

Hệ số `5000` có đơn vị tương ứng `cm³/kg`; đây không phải hằng số đổi đơn vị phổ quát. Cần ghi hệ số, dịch vụ áp dụng và phiên bản quy tắc. Không lấy hệ số của dịch vụ này dùng cho dịch vụ khác.

### 3.2. Ví dụ hai kiện trên một vận đơn

Đơn `DH-640` gồm quần áo và sổ tay thông thường, được đóng thành hai kiện `K-640-A` và `K-640-B` trên vận đơn `VD-640`. Quan hệ này là giả định riêng của tình huống.

| Trường | Kiện A từ nguồn | Kiện B từ nguồn |
|---|---|---|
| Khối lượng thực cả bao bì | `1250 g` | `2.2 kg` |
| Dài × rộng × cao sau đóng gói | `400 × 300 × 250 mm` | `30 × 20 × 10 cm` |
| Sau chuẩn hóa | `1.25 kg`; `40 × 30 × 25 cm` | `2.2 kg`; `30 × 20 × 10 cm` |
| Khối lượng thể tích | `30000 / 5000 = 6 kg` | `6000 / 5000 = 1.2 kg` |
| Khối lượng tính cước trước làm tròn | `6 kg` | `2.2 kg` |
| Sau làm tròn lên theo nấc giả định | `6 kg` | `2.5 kg` |

Nếu hệ thống đưa trực tiếp số đo milimét của kiện A vào công thức yêu cầu centimét, kết quả sẽ lớn gấp 1000 lần. Nếu chỉ đổi một chiều mà bỏ sót hai chiều còn lại, kết quả vẫn sai dù giao diện có hiển thị nhãn `cm`.

Việc hiển thị ba chữ số thập phân không có nghĩa cân chính xác tới một gam. Độ chính xác lưu trữ, độ chia thiết bị và quy tắc làm tròn để tính cước là ba vấn đề khác nhau. Cần giữ số đo đủ độ chính xác được nguồn cam kết, tính toán trên giá trị chưa làm tròn cho mục đích hiển thị, rồi chỉ làm tròn tại bước nghiệp vụ đã thống nhất.

Nếu hợp đồng tính cước theo từng kiện thì phải làm tròn ở cấp kiện. Không tự gộp kích thước của hai kiện thành một khối hộp để tính lại. Khi thay đổi cách đóng gói hoặc tái cân, cần ghi nhận phiên bản số đo và người/bộ phận chấp nhận thay đổi thay vì ghi đè âm thầm.

### 3.3. Số lượng đóng gói không phải đơn vị đo có hệ số cố định

`1 thùng = 24 cái` chỉ đúng với một quy cách cụ thể. Một đơn có hai thùng nhưng chưa biết mã quy cách thì không thể kết luận có 48 cái. Tương tự, tách một kiện thành hai kiện làm thay đổi số đơn vị bàn giao, không tự làm tăng số lượng hàng thương mại.

Khi quy cách thiếu hoặc không còn hiệu lực, bản ghi phải chờ bổ sung quy cách. Không dùng quy cách của lần nhập gần nhất chỉ vì cùng khách gửi.

## 4. Chuẩn hóa tiền tệ và bảo vệ ý nghĩa khoản COD

### 4.1. Số tiền luôn đi cùng mã tiền và loại khoản tiền

Một trường tiền có ý nghĩa tối thiểu khi biết:

```text
Giá trị + mã tiền + cách biểu diễn + loại khoản tiền + đối tượng liên quan
```

Ví dụ, `amount=300000`, `currency=VND`, `representation=major_unit`, `kind=COD_COLLECTED` nghĩa là đã thu 300000 đồng theo hợp đồng của nguồn. Không chia cho 100 chỉ vì một nguồn khác thường gửi số tiền theo đơn vị nhỏ nhất.

Trong hồ sơ giả định khác, `amount=1234`, `currency=USD`, `representation=minor_unit`, `scale=2` biểu diễn `12.34 USD`. Quy tắc này thuộc hợp đồng của nguồn và mã tiền, không được áp cho mọi đồng tiền. Hệ thống không suy đoán mã tiền từ ký hiệu `$`, địa chỉ người nhận hoặc ngôn ngữ ứng dụng.

Tiền COD phải thu, COD thực thu, cước vận chuyển, phí thu hộ, giá trị hàng khai báo và tiền hoàn cho người gửi cần là các khoản riêng. Chúng có thể cùng mã tiền nhưng không có cùng bản chất.

### 4.2. Quy đổi để báo cáo không tự thay đổi tiền phải thu

Giả sử giá trị khai báo của hàng là `10.00 USD`. Tỷ giá minh họa được duyệt cho một báo cáo là:

```text
1 USD = 24500 VND
10.00 USD × 24500 VND/USD = 245000 VND
```

Cần giữ cả `10.00 USD` gốc và `245000 VND` quy đổi, kèm mã bảng tỷ giá, ngày hiệu lực, mục đích quy đổi và quy tắc làm tròn. Nếu bảng tỷ giá được ghi theo chiều ngược lại, phải dùng đúng phép toán tương ứng. Không chỉ lưu một con số `24500` mà bỏ hai mã tiền.

Trong cùng đơn `DH-640`, COD được thỏa thuận độc lập bằng VND:

- Kiện A: phải thu `300000 VND` nếu giao thành công.
- Kiện B: phải thu `200000 VND` nếu giao thành công.
- Tổng COD của đơn nếu giao đủ cả hai: `500000 VND`.

Giá trị khai báo quy đổi không phải COD. Không thay tổng COD thành `245000 VND` chỉ vì đó là kết quả quy đổi giá trị hàng. Trong thực tế, việc phân bổ COD theo kiện phải được thỏa thuận; ví dụ trên đã có sẵn phân bổ, không hàm ý mọi đơn hàng đều được tự chia COD.

### 4.3. Làm tròn và đối soát theo đúng cấp

Cần ghi rõ số lẻ được giữ trong tính toán, quy tắc xử lý điểm giữa và cấp làm tròn: từng dòng, từng kiện, từng vận đơn hay tổng bảng kê. Ví dụ độc lập, theo quy tắc giả định làm tròn tới đồng gần nhất, phần `.5` làm tròn lên:

```text
Hai khoản sau quy đổi: 10.4 VND và 10.4 VND
Làm tròn từng khoản rồi cộng: 10 + 10 = 20 VND
Cộng rồi làm tròn: round(20.8) = 21 VND
```

Không có một kết quả đúng cho mọi hợp đồng. Hai bên phải dùng cùng cấp làm tròn; chênh lệch phải được giải thích bằng quy tắc đã duyệt. Không tự thêm một khoản điều chỉnh để ép số liệu khớp.

Với COD thu bằng VND, nên so sánh COD phải thu và thực thu trong cùng mã tiền gốc. Chênh lệch tỷ giá của báo cáo không được trộn với thiếu tiền mặt. Phí thu hộ chỉ được khấu trừ ở bước đối soát có quy tắc; không biến `COD thực thu` thành số tiền sau trừ phí mà vẫn giữ nhãn cũ.

Nếu thiếu tỷ giá cho một trường chỉ phục vụ báo cáo, có thể giữ tiền gốc và treo riêng phần quy đổi khi quy trình cho phép. Nếu thiếu mã tiền của khoản COD phải thu, không phát hành yêu cầu thu tiền dựa trên giá trị chưa rõ nghĩa.

## 5. Chuẩn hóa thời gian mà không đổi ngày nghiệp vụ ngoài ý muốn

### 5.1. Tách ba thời điểm

| Thời điểm | Ý nghĩa | Cách sử dụng |
|---|---|---|
| `occurred_at` | Lúc quét hoặc nghiệp vụ thực sự xảy ra theo nguồn | Xét trình tự bàn giao, mốc SLA khi đủ tin cậy |
| `received_at` | Lúc hệ thống tích hợp nhận dữ liệu | Đo độ trễ, theo dõi mất kết nối |
| `processed_at` | Lúc dữ liệu được kiểm tra và áp dụng | Theo dõi xử lý nội bộ, điều tra tồn đọng |

Khi ứng dụng giao nhận mất kết nối, `received_at` có thể muộn hơn `occurred_at` nhiều giờ. Không thay thời điểm giao bằng thời điểm nhận chỉ để dữ liệu có thứ tự tăng dần.

Dữ liệu thời gian nên thể hiện rõ độ lệch, ví dụ `2026-02-18T00:10:00+07:00`. Hệ thống lưu cùng thời điểm theo UTC là `2026-02-17T17:10:00Z`. Hai chuỗi khác ngày nhưng là cùng một thời điểm.

Nếu nhận `2026-02-18 00:10:00` không có độ lệch, chỉ được diễn giải khi hồ sơ nguồn đã quy định múi giờ và quy tắc xử lý. Không lấy múi giờ của máy chủ làm mặc định. Với nơi có đổi giờ theo mùa, một giờ địa phương có thể xuất hiện hai lần hoặc không tồn tại; cần độ lệch hoặc căn cứ được nguồn xác nhận để phân biệt. Không tự đẩy thêm một giờ cho bản ghi mơ hồ.

### 5.2. Ngày vận hành và mốc cam kết phải có cơ sở địa phương

Giả sử trong bài, ngày giao tại điểm nhận tính theo `+07:00`, từ 00:00 đến trước 00:00 hôm sau. Lần giao lúc `2026-02-18T00:10:00+07:00` thuộc ngày giao 18/02, dù ngày UTC là 17/02. Nếu báo cáo gom nhóm bằng ngày UTC, doanh thu COD và số kiện giao của ca/ngày địa phương sẽ lệch.

Với một cam kết cụ thể “giao không muộn hơn 00:00 ngày 18/02 theo +07:00”, mốc so sánh tương ứng là `2026-02-17T17:00:00Z`. Lần giao lúc `17:10:00Z` muộn 10 phút. Đây là quy tắc cam kết giả định, không phải cách diễn giải mặc định cho câu “giao trong ngày”.

Nếu một kho chốt ca lúc 02:00, cần thêm quy tắc ngày ca riêng. Không sửa thời điểm sự kiện để ép sự kiện về ca trước. Mỗi báo cáo phải biết dùng ngày giao tại điểm nhận, ngày ca kho, ngày nhập bảng kê hay ngày thanh toán.

### 5.3. Nhận sai thứ tự không đồng nghĩa nghiệp vụ xảy ra sai thứ tự

Trong ví dụ, hai sự kiện của kiện A đến máy chủ theo thứ tự sau:

| Sự kiện | Thời điểm xảy ra theo UTC | Máy chủ nhận theo UTC |
|---|---|---|
| Giao thành công | `2026-02-17T17:10:00Z` | `2026-02-17T18:10:00Z` |
| Rời kho giao | `2026-02-17T16:20:00Z` | `2026-02-17T18:15:00Z` |

Bản rời kho đến sau nhưng nghiệp vụ xảy ra trước. Sau khi đối chiếu mã kiện, nhật ký quét và bằng chứng giao hàng, có thể bổ sung sự kiện rời kho vào lịch sử mà không kéo trạng thái hiện tại từ “đã giao” về “đang giao”. Không chỉ sắp xếp theo thời gian rồi áp mọi trạng thái: thiết bị có thể sai đồng hồ hoặc nguồn gửi sai dữ liệu.

Hợp đồng phải xác định mức lệch đồng hồ và độ trễ được chấp nhận, căn cứ kiểm tra như số thứ tự sự kiện của thiết bị và quy trình xử lý ngoại lệ. Nếu xuất hiện mốc giao trước mốc xuất kho do dữ liệu thực sự mâu thuẫn, đánh dấu để xác minh; không tự sửa giờ gốc hay tự bịa sự kiện còn thiếu.

## 6. Luồng nhận dữ liệu gắn với bàn giao và đối soát

Một luồng nghiệp vụ có thể được mô tả như sau:

```mermaid
flowchart TD
    A["Nhận bản tin và giữ bản gốc"] --> B["Xác định nguồn, phiên bản, đối tượng và mã sự kiện"]
    B --> C{"Đối chiếu khóa nguồn và sự kiện"}
    C -->|"Trùng nguyên nội dung"| D["Ghi nhận lần gửi lại, không lặp tác động"]
    C -->|"Cùng khóa khác nội dung"| E["Giữ ngoại lệ và chờ xác minh"]
    C -->|"Sự kiện mới"| F["Kiểm tra đơn vị, mã tiền và thời gian"]
    F -->|"Thiếu hoặc không hợp lệ"| E
    F -->|"Hợp lệ"| G["Chuẩn hóa và ghi phiên bản quy tắc"]
    G --> H["Đối chiếu nhật ký quét, bằng chứng giao và phân bổ COD"]
    H -->|"Mâu thuẫn"| E
    H -->|"Đủ căn cứ"| I["Cập nhật lịch sử và trạng thái đúng một lần"]
    I --> J["Đối soát bảng kê COD theo mã tiền gốc"]
    J --> K["Lưu kết quả và mở chênh lệch nếu có"]
```

Cần ngăn tác động nghiệp vụ lặp lại, không chỉ ngăn hiển thị lặp. Với cùng một `source_id + event_id`, gửi lại bản tin không được tăng số kiện đã giao, cộng thêm tiền COD hoặc tạo thêm lần giao. Nếu nguồn không có mã sự kiện ổn định, hai bên cần thỏa thuận khóa chống trùng có đủ ngữ cảnh. Không dùng riêng mã vận đơn vì một vận đơn có nhiều sự kiện hợp lệ.

Nếu cùng mã sự kiện nhưng nội dung khác, đây là xung đột hoặc yêu cầu sửa dữ liệu, không phải một bản trùng có thể bỏ qua. Cần giữ hai phiên bản và áp dụng quy trình đính chính có thẩm quyền. Đổi tỷ giá báo cáo hay cấu hình làm tròn cũng không được khiến bản tin cũ gửi lại bị tính tiền lần thứ hai.

### Tình huống giao một phần sau khi mất kết nối

Lần giao `LG-640-1` có kết quả:

- Kiện A giao thành công, có bằng chứng giao hàng gắn với đúng kiện và lần giao; tài xế khai đã thu `300000 VND`.
- Kiện B chưa giao được, được bàn giao lại cho kho; nhật ký quét xác nhận kho nhận lại kiện.
- Ứng dụng gửi dữ liệu sau khi kết nối lại. Bản tin giao thành công của A bị gửi lại một lần.
- Bảng kê giao nộp ghi nhận `295000 VND` cho khoản COD của A, cùng mã tiền VND, chưa có điều chỉnh hay khoản khấu trừ được duyệt.

Kết quả cần phân biệt:

1. Kiện A đã giao nếu bằng chứng và quy tắc chuyển trạng thái hợp lệ. Chỉ một sự kiện giao tạo tác động, không phải hai lần vì gửi lại.
2. Kiện B đã được kho nhận lại sau lần giao không thành công. Trạng thái “hoàn về người gửi” chỉ được xác lập khi có đủ điều kiện và bằng chứng hoàn tương ứng, không suy ra từ việc về kho.
3. Vận đơn và đơn hàng thể hiện giao một phần theo mô hình đã thống nhất, không “giao đủ” chỉ vì một kiện thành công.
4. COD phải thu cho phần đã giao là `300000 VND`, không phải `500000 VND`. Đây là kết quả của phân bổ đã cho trong tình huống.
5. So sánh khai thu với bảng kê có thiếu `300000 - 295000 = 5000 VND`. Phải mở chênh lệch đối soát, chưa kết luận nguyên nhân hay quy trách nhiệm ngay cho tài xế.
6. Không đổi số tiền đã thu khai báo thành `295000` để xóa chênh lệch; không tự coi `5000` là phí; không đảo trạng thái giao hàng chỉ vì tiền chưa khớp.

Bằng chứng giao hàng trả lời “kiện nào đã giao cho ai, khi nào, trong lần giao nào”. Nhật ký quét trả lời “kiện đã đi qua điểm và lần bàn giao nào”. Bảng kê COD trả lời “khoản tiền nào được khai, nộp, nhận hoặc còn lệch”. Ba nguồn có vai trò bổ sung, không thay thế cho nhau.

## 7. Chuyển quy tắc thành tiêu chí nghiệm thu

Tiêu chí nghiệm thu cần chỉ ra cả giá trị chuẩn hóa và tác động lên vận hành. Một số trường hợp tiêu biểu:

| Điều kiện đầu vào | Kết quả phải quan sát được |
|---|---|
| Kiện A có `1250 g`, ba chiều theo mm như ví dụ | Lưu `1.25 kg`, `40 × 30 × 25 cm`; khối lượng tính cước `6 kg` theo đúng quy tắc giả định; giữ số đo gốc |
| Thiếu đơn vị khối lượng và hồ sơ nguồn không quy định mặc định | Không đoán `kg`; giữ bản ghi ở hàng chờ, không dùng số đó tính cước hoặc chia tải |
| Chuỗi `1,250` đến từ nguồn dùng thập phân dấu phẩy | Chuẩn hóa thành `1.250`, không thành `1250`; lưu được phiên bản định dạng đã dùng |
| Nhận COD `300000 VND` theo đơn vị chính | Số tiền chuẩn vẫn là `300000 VND`, không thành `3000 VND` |
| Nhận tiền không có mã tiền và hợp đồng không bổ sung được | Không phát hành lệnh thu hay đưa vào đối soát như thể đã biết mã tiền |
| Bản giao A ghi `2026-02-18T00:10:00+07:00` | UTC là `2026-02-17T17:10:00Z`; ngày giao địa phương là 18/02 |
| Bản rời kho hợp lệ đến sau bản giao do gửi bù | Bổ sung lịch sử; không lùi trạng thái A; giữ cả thời điểm xảy ra và nhận |
| Cùng mã sự kiện giao A được gửi lại nguyên nội dung | Không tăng số kiện giao, không cộng thêm COD, không tạo lần giao mới |
| Cùng mã sự kiện nhưng số tiền đổi | Phát hiện xung đột; không âm thầm ghi đè hoặc cộng cả hai khoản |
| A giao thành công, B được kho nhận lại như tình huống | Hiển thị giao một phần; COD phần đã giao `300000 VND`; không xác nhận đã hoàn tới người gửi |
| Khai thu A là `300000`, bảng kê nộp `295000`, cùng VND | Tạo chênh lệch thiếu `5000 VND`, truy được chứng từ; không tự trừ phí |

Cần bổ sung ca biên theo hợp đồng thực tế: số âm không được phép với khối lượng; chiều dài bằng không; đơn vị không hỗ trợ; giá trị vượt khả năng thiết bị hoặc giới hạn dịch vụ; ngày không hợp lệ; thời gian thiếu độ lệch; bảng tỷ giá hết hiệu lực; giá trị ở đúng ranh giới làm tròn. Số âm có thể hợp lệ với một loại chứng từ điều chỉnh tiền được định nghĩa riêng, nhưng không vì thế cho phép COD thu âm trong mọi bản tin.

Ngoài kết quả đúng của một bản tin, phải kiểm tra việc gửi lại cùng dữ liệu, gửi bù sau mất kết nối và nhận bản đính chính. Một phép quy đổi đúng nhưng bị áp hai lần vẫn là lỗi nghiệp vụ.

## Sản phẩm mẫu — Hồ sơ tiếp nhận và đối soát DH-640

### Đầu vào và phạm vi quyết định

Đây là hồ sơ hoàn chỉnh cho đơn quần áo và sổ tay `DH-640` đã dùng ở trên, không phải một đơn mới. Hai kiện A/B nằm trên `VD-640`; lần giao `LG-640-1` có A giao thành công và B được kho nhận lại. Số đo, phân bổ COD, bảng kê `295000 VND` và các mốc giờ giữ nguyên như các mục 3–6. Giá trị khai báo `10.00 USD` chỉ dùng cho báo cáo với tỷ giá minh họa `24500 VND/USD`.

Để hồ sơ có thể nghiệm thu, giả định bổ sung các mã liên kết: nguồn `SRC-640` theo hợp đồng `HD-640-v1`; sự kiện giao A `EV-640-A-GIAO`; sự kiện rời kho A `EV-640-A-XUAT`; bằng chứng giao A `POD-640-A`; quét kho nhận lại B `SC-640-B-KHO`; bảng kê `BK-640`. Đây là mã minh họa, không phải liên kết đến chứng từ thật. Hợp đồng quy định số đo như bảng mục 3, COD theo đơn vị chính VND, ngày giao theo `+07:00` và làm tròn khối lượng tính cước lên nấc `0.5 kg` ở cấp kiện. Giả định bằng chứng giao và quét kho đã được người có trách nhiệm xác nhận hợp lệ.

### Đầu ra bàn giao cho vận hành và kiểm thử

| Hạng mục đầu ra | Giá trị/kết luận phải lưu | Căn cứ và tác động |
|---|---|---|
| Danh tính nghiệp vụ | `DH-640 → VD-640 → K-640-A/K-640-B`; kết quả thuộc `LG-640-1` | Không gán một kết quả giao cho cả hai kiện |
| Số đo kiện A | Gốc `1250 g`, `400 × 300 × 250 mm`; chuẩn `1.25 kg`, `40 × 30 × 25 cm` | Thể tích `30000 cm³`, khối lượng thể tích và tính cước đều `6 kg` |
| Số đo kiện B | Gốc `2.2 kg`, `30 × 20 × 10 cm`; chuẩn giữ nguyên | Khối lượng thể tích `1.2 kg`, tính cước `2.5 kg`; tổng tính cước hai kiện `8.5 kg` là tổng sau làm tròn từng kiện |
| Giá trị báo cáo | Gốc `10.00 USD`; quy đổi `245000 VND` | Lưu chiều tỷ giá, phiên bản bảng tỷ giá minh họa và mục đích báo cáo; không thay COD |
| Thời điểm giao A | Gốc `2026-02-18T00:10:00+07:00`; UTC `2026-02-17T17:10:00Z`; nhận `2026-02-17T18:10:00Z` | Ngày giao 18/02 theo điểm nhận; độ trễ 1 giờ. Giờ xử lý do hệ thống ghi thực tế, không bịa bằng giờ nhận |
| Lịch sử A | Xuất kho `16:20Z` trước giao `17:10Z` ngày 17/02; bản xuất kho được nhận lúc `18:15Z` | Bổ sung lịch sử của A nhưng giữ trạng thái hiện tại đã giao, liên kết `POD-640-A` |
| Trùng sự kiện giao A | Một tác động giao, một khoản khai thu `300000 VND` | Lần gửi lại cùng `SRC-640 + EV-640-A-GIAO` không tạo lần giao, số kiện hoặc khoản tiền mới |
| Trạng thái B và cấp tổng hợp | B được kho nhận lại, liên kết `SC-640-B-KHO`; đơn/vận đơn giao một phần | Chưa xác nhận hoàn về người gửi và chưa thu COD của B |
| Đối soát COD | Phải thu phần đã giao `300000 VND`; khai thu `300000 VND`; bảng kê `BK-640` ghi `295000 VND`; thiếu `5000 VND` | Mở hồ sơ chênh lệch gắn A, lần giao, bằng chứng và bảng kê; không tự khấu trừ phí hay kết luận trách nhiệm |
| Dấu vết quyết định | Bản tin gốc, giá trị chuẩn, `HD-640-v1`, quy tắc tính cước, người/bộ phận duyệt ngoại lệ | Có thể giải thích và kiểm tra lại từng bước mà không ghi đè chứng cứ gốc |

Ba loại kết quả phải được nghiệm thu riêng: **được nhận về mặt dữ liệu**, **được áp dụng vào trạng thái vận chuyển**, và **đã khớp tiền đối soát**. Hồ sơ trên đạt điều kiện giao A nhưng chưa đạt khớp tiền; một trạng thái “thành công” duy nhất cho cả hồ sơ sẽ che mất khoản lệch.

### Phân tích thiết kế và nhánh ngoại lệ

1. **Chuẩn hóa trước tính cước, làm tròn sau theo từng kiện.** Nhờ giữ cả số đo gốc và quy tắc `5000 cm³/kg`, người kiểm thử giải thích được vì sao A tính `6 kg` dù cân thực `1.25 kg`; không nhầm đây là lỗi cân.
2. **Khóa chống trùng ở cấp sự kiện, kết quả giao ở cấp kiện/lần giao.** Mã vận đơn không đủ phân biệt bản giao A và bản xuất kho A. Khóa sự kiện ngăn gửi bù làm tăng COD, còn quan hệ kiện/lần giao ngăn B bị đánh dấu đã giao theo A.
3. **Giữ thời điểm xảy ra và thời điểm nhận độc lập.** Chuẩn UTC cho phép so sánh hai sự kiện cùng thời điểm tham chiếu; ngày địa phương phục vụ chốt ngày giao. Bản xuất kho đến muộn chỉ bổ sung lịch sử khi đủ căn cứ, không tự làm lùi trạng thái.
4. **Tách bằng chứng giao khỏi bằng chứng tiền.** `POD-640-A` xác nhận giao, còn `BK-640` làm lộ thiếu tiền. Chênh lệch được xử lý ở đối soát, không xóa kết quả giao hay sửa số tiền gốc để khớp.

**Nhánh biên có kiểm soát:** Nếu nguồn gửi lại `EV-640-A-GIAO` nhưng đổi khai thu từ `300000` sang `295000 VND`, hệ thống giữ bản tin mới ở trạng thái xung đột và giữ nguyên bản đã chấp nhận. Bộ phận được phân quyền phải xác minh đây là đính chính hay sai dữ liệu; chỉ khi có chứng từ và quyết định hợp lệ mới tạo bản điều chỉnh liên kết bản gốc. Không coi đây là bản trùng vô hại, không cộng thêm khoản mới và không tự sửa `BK-640`.

| Mã tiêu chí | Given — điều kiện | When — thao tác nhận | Then — kết quả quan sát được |
|---|---|---|---|
| AC-640-1 | Số đo A và hợp đồng `HD-640-v1` đầy đủ | Chuẩn hóa để tính cước | A có `1.25 kg` thực, `6 kg` tính cước và giữ số đo nguồn; không áp đổi đơn vị hai lần |
| AC-640-2 | A đã được chấp nhận giao và khai thu một lần | Nhận lại cùng sự kiện, cùng nội dung | Số kiện giao vẫn là 1, khai thu vẫn `300000 VND`, `LG-640-1` không bị nhân đôi |
| AC-640-3 | A đã giao, B có quét kho nhận lại | Nhận bù xuất kho A có thời điểm trước giao và chứng cứ hợp lệ | Lịch sử bổ sung xuất kho; A không lùi trạng thái, B không thành đã hoàn người gửi, cấp tổng hợp vẫn giao một phần |
| AC-640-4 | Khai thu A `300000 VND` và bảng kê `295000 VND` | Đối soát cùng mã tiền, cùng khoản COD | Ghi thiếu `5000 VND` và tham chiếu chứng từ; giữ kết quả giao và hai số tiền gốc |
| AC-640-5 | Sự kiện giao A đã chấp nhận `300000 VND` | Nhận cùng khóa nhưng khác số tiền | Giữ ngoại lệ xung đột; không ghi đè, không lặp tác động; truy được cả hai bản và người xử lý |

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả vận hành | Cách sửa cụ thể (Sai → Đúng) |
|---|---|---|
| Gắn nhãn kg cho số `1250` nhận theo g | Chỉ đổi nhãn mà không đổi giá trị; chia tải và tính cước vượt thực tế | `1250 kg` → `1.25 kg`; lưu đồng thời `1250 g` gốc và cấu hình nguồn |
| Dùng số đo mm trong công thức yêu cầu cm | Ba chiều chưa cùng đơn vị; khối lượng thể tích có thể lớn gấp 1000 lần | `400 × 300 × 250 / 5000` → `40 × 30 × 25 / 5000 = 6 kg`; kiểm tra đơn vị từng chiều trước tính |
| Mặc định một thùng luôn có 24 cái | Quy cách phụ thuộc hàng và hiệu lực; tồn kho hoặc số lượng bàn giao bị sai | “2 thùng = 48 cái” khi thiếu quy cách → chờ mã quy cách hợp lệ, không đoán theo lần nhập cũ |
| Chia mọi số tiền cho 100 hoặc coi tiền báo cáo là COD | Trộn cách biểu diễn và bản chất khoản tiền; phát hành lệnh thu sai | `300000 VND` đơn vị chính → giữ `300000 VND`; chỉ đổi khi hợp đồng xác định đơn vị nhỏ nhất, không lấy `245000 VND` khai báo thay COD |
| Làm tròn trước ở sai cấp rồi cộng | Cấp làm tròn không khớp hợp đồng; bảng cước hoặc bảng kê lệch | Hợp đồng theo kiện → tính/làm tròn từng kiện rồi cộng; kiểm thử ranh giới `0.5 kg` và giữ giá trị trước làm tròn |
| Dùng ngày UTC làm ngày giao hoặc lấy giờ nhận làm giờ quét | Bỏ mốc địa phương và độ trễ gửi bù; đẩy sai ca, ngày COD hoặc kết luận muộn sai | Giữ `occurred_at`, `received_at`, `processed_at`; `17:10Z` ngày 17/02 → `00:10+07:00` ngày 18/02 cho báo cáo điểm nhận |
| Áp trạng thái theo thứ tự bản tin đến hoặc cộng COD khi gửi lại | Không đối chiếu khóa sự kiện và bằng chứng; kiện đã giao lùi về đang giao hoặc tiền bị nhân đôi | Bản xuất kho đến muộn → bổ sung lịch sử sau xác minh; bản giao trùng nguyên nội dung → không lặp tác động; cùng khóa khác nội dung → giữ xung đột |
| Tự ghi thiếu `5000 VND` thành phí hoặc đổi khai thu để khớp bảng kê | Che mất chênh lệch và mất căn cứ truy trách nhiệm | Giữ khai thu `300000`, bảng kê `295000`, mở lệch `5000 VND`; chỉ điều chỉnh theo chứng từ được duyệt, không đảo kết quả giao |

## Bài thực hành

Các bài sau là các ca độc lập; không cộng các con số của chúng vào đơn `DH-640`. Tỷ giá, hệ số và quy tắc làm tròn đều là giả định học tập.

1. **Chuẩn hóa số theo nguồn.** Nguồn quy định số thập phân dùng dấu phẩy. Bản cân gửi `2,500 kg`; hệ thống hiểu thành `2500 kg` và chặn chia tuyến. Hãy xuất giá trị đúng, cấu hình cần sửa và cách xử lý các bản ghi đã bị ảnh hưởng mà vẫn giữ dữ liệu gốc.
2. **Tính cước theo kiện.** Một kiện có số đo `0.6 × 0.4 × 0.3 m`, khối lượng thực `8 kg`. Áp dụng hệ số `5000 cm³/kg` và làm tròn lên nấc `0.5 kg` theo kiện. Lập bảng gồm kích thước chuẩn, thể tích, khối lượng thể tích, giá trị trước làm tròn và khối lượng tính cước.
3. **Chuẩn hóa khoản tiền.** Nguồn gửi `amount=1234`, USD, đơn vị nhỏ nhất với `scale=2`. Tỷ giá báo cáo `25000 VND/USD`, làm tròn cuối cùng tới đồng. Xuất tiền gốc, tiền quy đổi và thông tin cần giữ để truy vết. Quyết định có được dùng khoản đó làm COD phải thu khi chưa có thỏa thuận COD hay không, kèm lý do.
4. **Độ trễ và thời điểm thiếu căn cứ.** Bản quét `Q-4A` ghi `2026-03-05T23:50:00+08:00`; kho xem theo `+07:00`; máy chủ nhận `2026-03-05T17:20:00Z`. Bản `Q-4B` của một kiện khác chỉ ghi `2026-03-05 23:50:00`, hồ sơ nguồn chưa quy định múi giờ. Lập kết quả UTC, giờ kho, độ trễ cho A và quyết định tiếp nhận B; viết một tiêu chí nghiệm thu chứng minh không thay giờ quét bằng giờ nhận.
5. **Thiết kế nhận bù và đối soát.** Đơn `DH-955` có hai kiện `K-955-A/B` trên `VD-955`, một lần giao `LG-955-1`. Phân bổ COD đã duyệt: A `180000 VND`, B `120000 VND`. Nguồn `SRC-955` theo hợp đồng dùng VND đơn vị chính, ngày điểm nhận `+07:00`. Sự kiện `E955-G` có POD hợp lệ của A, xảy ra `2026-04-06T00:05:00+07:00`, được nhận `2026-04-05T18:00:00Z`, khai thu `180000 VND`; sau đó bị gửi lại nguyên nội dung. Sự kiện `E955-X` rời kho A xảy ra `2026-04-05T16:00:00Z` nhưng nhận lúc `18:05:00Z` cùng ngày; nhật ký quét xác minh hợp lệ. B có quét kho nhận lại sau giao không thành công. Bảng kê `BK-955` ghi giao nộp `178000 VND` cho A, chưa có điều chỉnh/phí được duyệt. Cuối cùng, nguồn gửi lại `E955-G` với khai thu đổi thành `178000 VND`. Hãy lập bảng xử lý từng bản tin, trạng thái kiện/đơn, ngày giao A, COD phải thu phần đã giao, khoản lệch và ba tiêu chí Given–When–Then cho trùng, sai thứ tự và xung đột nội dung.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

1. Giá trị đúng là `2.5 kg`. Sửa/chọn đúng cấu hình phân tích số của nguồn và phiên bản hợp đồng, không sửa thành quy tắc thay dấu chung toàn hệ thống. Xác định các bản ghi đã dùng cấu hình sai, xử lý lại có kiểm soát và không lặp tác động chia tải/tính cước đã phát sinh; giữ bản tin gốc để giải thích vì sao giá trị đổi.
2. Kích thước chuẩn `60 × 40 × 30 cm`; thể tích `72000 cm³`; khối lượng thể tích `72000 / 5000 = 14.4 kg`. Chọn `max(8, 14.4) = 14.4 kg` rồi làm tròn lên nấc `0.5 kg`, được `14.5 kg`. Phải đổi đủ ba chiều trước tính, không dùng trực tiếp mét trong công thức yêu cầu centimét.
3. Tiền gốc `1234 / 100 = 12.34 USD`; tiền báo cáo `12.34 × 25000 = 308500 VND`. Giữ số nguyên nguồn, cách biểu diễn, scale, mã tiền, bảng tỷ giá/phiên bản, ngày hiệu lực, chiều USD → VND, mục đích và cấp làm tròn. Không suy ra COD vì quy đổi chỉ đổi đơn vị biểu diễn của khoản tiền, không tạo nghĩa vụ thu hộ.
4. A xảy ra `2026-03-05T15:50:00Z`, giờ kho `22:50+07:00` cùng ngày; nhận muộn 1 giờ 30 phút. B giữ ở hàng chờ làm rõ múi giờ, không tự gán múi giờ kho hay máy chủ. Tiêu chí mẫu: Given A có độ lệch hợp lệ, When nhận lúc `17:20Z`, Then lưu giờ xảy ra `15:50Z` và giờ nhận `17:20Z` riêng, dùng mốc xảy ra được chấp nhận để xét bàn giao; không ghi đè giờ gốc. Với B, tiêu chí đạt là chưa áp cập nhật phụ thuộc thời điểm cho đến khi xác định được nghĩa thời gian.
5. Bảng kết quả có thể như sau:

   | Bản tin / hạng mục | Xử lý và kết quả |
   |---|---|
   | `E955-G` lần đầu | Chấp nhận giao A một lần với POD, khai thu `180000 VND`; giờ xảy ra `2026-04-05T17:05:00Z`, ngày giao địa phương 06/04; độ trễ nhận 55 phút |
   | `E955-G` gửi lại nguyên nội dung | Ghi nhận lần truyền lại; không thêm kiện giao, COD hoặc lần giao |
   | `E955-X` đến sau | Giữ thời điểm xuất kho `16:00Z`; bổ sung lịch sử nhờ quét hợp lệ, không lùi A từ đã giao về đang giao |
   | B được kho nhận lại | B chưa giao, chưa kết luận hoàn về người gửi; đơn/vận đơn giao một phần |
   | `BK-955` | COD phải thu phần đã giao `180000 VND`; khai thu `180000`, nộp `178000`, thiếu `2000 VND`; mở đối soát chưa kết luận nguyên nhân |
   | `E955-G` đổi nội dung | Giữ ngoại lệ xung đột, bảo toàn bản đã chấp nhận và bản mới; chưa đổi khai thu hoặc bảng kê khi chưa có đính chính được duyệt |

   Ba tiêu chí: **Trùng:** Given `E955-G` đã áp dụng, When cùng nguồn/khóa/nội dung gửi lại, Then tác động giao và thu vẫn đúng một lần. **Sai thứ tự:** Given A đã giao, When nhận `E955-X` có giờ trước giao và quét hợp lệ, Then lịch sử có xuất kho nhưng A vẫn đã giao. **Xung đột:** Given bản gốc khai `180000`, When cùng khóa khai `178000 VND`, Then giữ xung đột để xác minh và không ghi đè. Các kết quả này tách sự thật giao hàng khỏi tranh chấp tiền, tránh dùng bản gửi lại để làm mất khoản lệch.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao đã biết mã vận đơn vẫn chưa đủ để gán một số đo hoặc một kết quả giao cho toàn bộ đơn hàng?
2. Hệ số khối lượng thể tích khác hệ số đổi đơn vị vật lý ở điểm nào? Điều gì phải thay đổi khi chuyển dịch vụ vận chuyển?
3. Hai khoản cùng mã tiền có luôn được bù trừ ngay không? Vì sao COD thực thu và tiền nộp theo bảng kê vẫn cần tách?
4. Khi nào chuỗi thời gian có độ lệch đã đủ để xác định một thời điểm, và vì sao vẫn cần quy tắc múi giờ/ngày ca khi lập báo cáo?
5. Cùng một mã sự kiện gửi hai lần có luôn là trùng vô hại không? Cần so sánh và giữ lại điều gì?
6. Nếu thiếu tỷ giá cho khoản chỉ phục vụ báo cáo nhưng COD gốc đầy đủ, có nhất thiết chặn mọi hoạt động giao nhận không? Điều gì quyết định phạm vi chặn?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Một vận đơn có thể chứa nhiều kiện và mỗi kiện có kết quả khác nhau trong cùng lần giao. Phải biết số đo thuộc kiện nào, lần cân nào và kết quả thuộc kiện/lần giao nào; nếu không, giao một phần dễ bị nâng thành giao đủ.
2. Đổi g → kg bảo toàn cùng đại lượng theo hệ số vật lý cố định; hệ số thể tích `5000 cm³/kg` là quy tắc tính cước giả định. Khi đổi dịch vụ phải chọn đúng hệ số, phạm vi hiệu lực và cấp làm tròn theo thỏa thuận, không coi hệ số cũ là hằng số chuẩn đo lường.
3. Không. Cùng VND vẫn có thể là COD phải thu, khai đã thu, đã nộp, cước hoặc phí, khác nghĩa vụ và chứng từ. Tách thực thu với giao nộp giúp phát hiện tiền đang giữ hoặc thiếu, còn khấu trừ phải có quy tắc và chứng từ được duyệt.
4. Ngày giờ hợp lệ kèm độ lệch UTC xác định được thời điểm mà không cần đoán múi giờ máy chủ. Tuy nhiên, báo cáo phải biết quy tắc địa phương và mốc chốt ca để gom nhóm; chỉ giữ ngày UTC sẽ xếp sai ngày giao hoặc ngày ca. Nếu cần diễn giải giờ địa phương theo khu vực, phải dùng quy tắc múi giờ phù hợp ngày sự kiện.
5. Không. Cùng nguồn/khóa và cùng nội dung mới là lần gửi lại không lặp tác động; cùng khóa khác số tiền, giờ hoặc kết quả là xung đột/đính chính. Giữ các phiên bản và căn cứ xét duyệt để không che mất thay đổi hoặc đếm hai lần.
6. Không nhất thiết nếu quy trình cho phép treo riêng bước quy đổi báo cáo và dữ liệu vận hành/COD đã đủ hợp lệ. Hợp đồng và quan hệ phụ thuộc nghiệp vụ quyết định bước nào được tiếp tục; trái lại, thiếu mã tiền của COD phải chặn phát hành yêu cầu thu vì chưa biết nghĩa khoản tiền.

</details>

## Checklist nghiệm thu

- [ ] Mỗi trường đã xác định đối tượng đơn/kiện/vận đơn/lần giao và loại số đo/khoản tiền/thời điểm, không suy từ tên trường chung.
- [ ] Nguồn và phiên bản hợp đồng quy định định dạng số, đơn vị từng chiều, cách biểu diễn tiền và nghĩa thời gian; dữ liệu thiếu căn cứ đi vào hàng chờ xác định rõ.
- [ ] Bản tin gốc và giá trị chuẩn cùng dấu vết chuyển đổi được giữ; xử lý lại không ghi đè bằng chứng hoặc áp hệ số hai lần.
- [ ] Đã kiểm thử g/kg, mm/cm/m, số âm/0/giới hạn thiết bị và quy cách thùng thiếu; không dùng hệ số chiều dài cho thể tích.
- [ ] Công thức khối lượng thể tích, hệ số theo dịch vụ và cấp làm tròn được ghi phiên bản; ca đúng ranh giới nấc và ca nhiều kiện cho kết quả đã tính trước.
- [ ] COD phải thu, khai đã thu, tiền giao nộp, cước và giá trị khai báo tách riêng theo mã tiền; tiền báo cáo không tự thay nghĩa vụ thu.
- [ ] Quy đổi tiền giữ chiều tỷ giá, nguồn/phiên bản được duyệt, hiệu lực, mục đích và cấp làm tròn; thiếu tỷ giá chỉ chặn đúng bước phụ thuộc.
- [ ] Giữ riêng giờ xảy ra/nhận/xử lý; đã kiểm thử sự kiện qua nửa đêm địa phương, thiếu độ lệch và quy tắc ngày ca, không dùng giờ máy chủ để đoán.
- [ ] Bản gửi lại nguyên nội dung không tăng số kiện, COD hoặc lần giao; cùng khóa khác nội dung tạo xung đột và có luồng đính chính được phân quyền.
- [ ] Sự kiện đến sai thứ tự sau mất kết nối chỉ bổ sung lịch sử khi đủ căn cứ; không làm lùi trạng thái hợp lệ hoặc tự sửa giờ nguồn.
- [ ] Kết quả giao một phần dựa trên từng kiện và bằng chứng giao/quét kho; kho nhận lại chưa bị đánh đồng với hoàn tới người gửi.
- [ ] Đối soát so sánh đúng khoản, cùng mã tiền và chứng từ; chênh lệch giữ nguyên các số gốc, không tự trừ phí hoặc quy trách nhiệm khi chưa xác minh.

## Kết luận

Một thiết kế nhận dữ liệu tốt luôn trả lời được: “Giá trị này thuộc đối tượng nào, đo hay phát sinh lúc nào, hiểu theo hợp đồng nào và đã tác động tới nghiệp vụ gì?”. Chuẩn hóa đơn vị giúp kho chia tải và tính cước đúng. Chuẩn hóa tiền giữ riêng nghĩa vụ COD, thực thu và tiền giao nộp. Chuẩn hóa thời gian giúp đọc đúng hành trình và ngày vận hành. Trong cả ba nhóm, giữ bản gốc, dấu vết chuyển đổi và quy tắc xử lý ngoại lệ là điều kiện để giải thích được chênh lệch, chứ không chỉ làm cho bản tin được nhận thành công.


## Tài liệu tham khảo

- [BIPM — Hệ đơn vị quốc tế SI](https://www.bipm.org/): Tra cứu SI Brochure để kiểm chứng đại lượng, ký hiệu đơn vị và tiền tố; dùng cho đổi đơn vị vật lý, không coi hệ số tính cước là chuẩn SI.
- [ISO — ISO 4217 Currency codes](https://www.iso.org/iso-4217-currency-codes.html): Tra cứu mã tiền và khái niệm đơn vị tiền; cách nguồn gửi đơn vị chính/nhỏ nhất vẫn phải được chốt trong hợp đồng tích hợp.
- [IETF — RFC 3339: Date and Time on the Internet: Timestamps](https://www.rfc-editor.org/rfc/rfc3339): Tra cứu biểu diễn thời điểm, UTC và độ lệch trong chuỗi ngày giờ trao đổi giữa hệ thống.
- [IANA — Time Zone Database](https://www.iana.org/time-zones): Tra cứu dữ liệu quy tắc múi giờ theo địa điểm và lịch sử đổi giờ; dùng khi chuyển giờ địa phương theo vùng, không dùng để tự suy giờ quét từ giờ nhận bản tin.
