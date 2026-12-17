# Thực hành xử lý hai khách hàng có cam kết giao hàng khác nhau

> **Trọng tâm bài học:** Dựng hồ sơ cam kết và kết quả riêng cho từng khách, từng kiện và từng mốc chốt dữ liệu dù hàng đi chung một mạng vận chuyển. **Nguyên tắc cốt lõi:** Chỉ đánh giá theo phiên bản đã được chấp thuận và bằng chứng đúng phạm vi; dự kiến giao, giờ đồng bộ, kết quả nhận hàng và đối soát COD không được thay thế cho nhau.

## Mục tiêu học tập

- Xác định hạn của từng kiện từ lịch, giờ chốt và cấu hình dịch vụ đã chấp thuận.
- Phân biệt kết quả giao, mức đáp ứng cam kết và tình trạng bằng chứng ở từng mốc báo cáo.
- Xử lý bản tin trùng, dữ liệu đến muộn và đề nghị đổi hẹn mà không làm mất lịch sử.
- Tính chỉ tiêu đúng hạn với mẫu số được nêu rõ và đối chiếu COD độc lập với chỉ tiêu giao hàng.
- Lập bảng đầu ra cùng tiêu chí nghiệm thu cho hai khách có điều kiện giao khác nhau.

Hai khách hàng cùng gửi hàng trong một buổi và dùng chung một mạng vận chuyển không có nghĩa họ có cùng hạn giao. Khách A có thể mua dịch vụ hẹn một khung giờ, còn khách B chấp thuận giao trong hai ngày làm việc. Người phân tích nghiệp vụ phải chỉ ra hạn nào áp dụng cho từng phần hàng, bằng chứng nào kết thúc việc giao và ai xử lý khi lịch vận hành không còn đáp ứng cam kết.

Bài thực hành dưới đây dùng một doanh nghiệp giao nhận giả định. Mã hồ sơ, lịch, số tiền và quy tắc dịch vụ đều là dữ liệu học tập, không mô tả điều kiện của một hãng thực tế và không xác định quyền bồi thường pháp lý. Mục tiêu là xây dựng một hồ sơ phân tích có thể nghiệm thu, thay vì chỉ kết luận “ưu tiên khách hàng quan trọng”.

## 1. Kết quả cần tạo và đơn vị cần theo dõi

Sau khi xử lý tình huống, sản phẩm phân tích cần có:

- Bảng cấu hình cam kết riêng cho từng khách hàng, kèm phiên bản và phạm vi áp dụng.
- Hạn giao của từng kiện, điều kiện hoàn tất và cách tổng hợp lên vận đơn.
- Nhật ký sự kiện có thời điểm phát sinh và thời điểm hệ thống tiếp nhận.
- Bảng kết quả giao, đánh giá đúng hạn và đối chiếu COD tách biệt.
- Danh sách ngoại lệ, người chịu trách nhiệm xử lý và tiêu chí nghiệm thu.

Không lấy một trường `trạng thái đơn` để thay toàn bộ các sản phẩm trên. Trong bài này cần tách rõ:

| Đối tượng | Ý nghĩa trong tình huống | Điều không được suy ra từ nó |
| --- | --- | --- |
| Đơn hàng `DH-A01`, `DH-B01` | Yêu cầu thương mại của từng khách | Đơn được xác nhận chưa có nghĩa hãng đã nhận kiện |
| Kiện `K-A1`, `K-A2`, `K-B1`, `K-B2` | Đơn vị vật lý có thể nhận, giữ và giao riêng | Một kiện giao xong không chứng minh kiện còn lại đã giao |
| Vận đơn `VD-A01`, `VD-B01` | Phạm vi dịch vụ vận chuyển đã được chấp thuận | Hạn của vận đơn này không dùng thay hạn của vận đơn kia |
| Lần giao `LG-A01`, `LG-A02`, `LG-B01`, `LG-B02` | Một lượt thực hiện có phạm vi kiện xác định | Gửi lại bản tin của một lượt không tạo lượt giao mới |
| POD | Bằng chứng kết quả giao trong đúng phạm vi | POD không tự chứng minh tiền đã được nộp về quỹ |
| Khoản thu và bảng kê nộp | Tiền khách trả và tiền bên nhận quỹ xác nhận | COD kế hoạch không phải tiền thực thu hoặc thực nộp |

Ở đây mỗi lần giao chỉ chứa một kiện để việc kiểm tra phạm vi dễ theo dõi. Đây là lựa chọn của bộ dữ liệu thực hành, không phải quy định mọi hệ thống phải tạo một lần giao cho mỗi kiện.

## 2. Đề bài: hai cấu hình dịch vụ cùng ngày nhận hàng

### 2.1. Lịch và cách tính thời gian

Lịch minh họa `LICH-N01-v1` đã được doanh nghiệp và hai khách chấp thuận:

- `D0` là thứ Hai, `D1` là thứ Ba, `D2` là thứ Tư trong cùng tuần giả định.
- Cả ba ngày đều là ngày làm việc, không có ngày nghỉ hoặc gián đoạn đã được phê duyệt.
- Toàn bộ mốc giờ dùng cùng múi giờ `UTC+07:00`.
- Giờ chốt nhận dịch vụ là **16:00 D0**, tính theo sự kiện hãng xác nhận thực nhận kiện, không theo thời điểm in nhãn.
- Khi có quy tắc “trong hai ngày làm việc”, ngày nhận đủ điều kiện không được tính là ngày thứ nhất; D1 là ngày thứ nhất, D2 là ngày thứ hai.
- Tình huống gốc không cho phép tự dừng đồng hồ vì thiếu xe, chia chọn sai hoặc thiết bị mất mạng.

Tất cả kiện được nhận lúc **15:30 D0**, trước giờ chốt. Không cần suy ra cách tính cho kiện nhận sau 16:00 vì tình huống gốc không có kiện như vậy; nếu mở rộng đề, phải bổ sung quy tắc nhận sau giờ chốt trước khi tính.

### 2.2. Cam kết theo khách hàng

| Thành phần cần chốt | Khách A: `CS-A-v3` | Khách B: `CS-B-v2` |
| --- | --- | --- |
| Phạm vi | `VD-A01`, gồm `K-A1`, `K-A2` | `VD-B01`, gồm `K-B1`, `K-B2` |
| Sản phẩm được chấp thuận | Giao có khung giờ vào ngày làm việc kế tiếp | Giao trong hai ngày làm việc |
| Hạn cụ thể từ đầu vào này | Từng kiện được nhận trong **09:00–12:00 D1** | Từng kiện được nhận **không muộn hơn 18:00 D2** |
| Điều kiện kết thúc giao | Người nhận hợp lệ xác nhận từng kiện, có POD được kiểm chứng | Tương tự, có thể giao hai kiện ở hai ngày khác nhau |
| Giao tách | Cho phép, nhưng cả hai kiện đều phải đáp ứng khung giờ của A | Cho phép; không tự gia hạn kiện còn lại sau lần giao đầu |
| Ranh giới thời gian | 09:00 và 12:00 đều thuộc khung; giao trước 09:00 không tự coi đạt hẹn | 18:00 thuộc hạn; đúng 18:00:01 thì vượt hạn nếu độ chính xác dữ liệu cho phép phân biệt |
| Thay đổi hạn | Chỉ người được khách A ủy quyền mới được chấp thuận; đề nghị chưa duyệt không đổi hạn | Tương tự với người được khách B ủy quyền |
| Tự tạm dừng vì sự cố vận hành | Không | Không |
| Hoàn tất đối soát COD | Theo khoản thu và xác nhận nộp, tách khỏi đánh giá hạn giao | Tương tự |

Bài này không có sửa đổi cam kết đã được duyệt. Không được biến một ETA mới hoặc lời đề nghị của điều phối thành phiên bản cam kết mới.

### 2.3. Hàng và tiền dự kiến

COD được hai khách chấp thuận phân bổ theo kiện, cho phép thu đúng phần đã giao. Phí vận chuyển thanh toán riêng, không khấu trừ vào COD của tình huống.

| Khách | Đơn | Vận đơn | Kiện | COD của kiện |
| --- | --- | --- | --- | ---: |
| A | `DH-A01` | `VD-A01` | `K-A1` | 300.000 đồng |
| A | `DH-A01` | `VD-A01` | `K-A2` | 500.000 đồng |
| B | `DH-B01` | `VD-B01` | `K-B1` | 200.000 đồng |
| B | `DH-B01` | `VD-B01` | `K-B2` | 500.000 đồng |
| **Tổng A** | | | **Hai kiện** | **800.000 đồng** |
| **Tổng B** | | | **Hai kiện** | **700.000 đồng** |

Nhân viên giao phải gắn khoản thu với đúng kiện và lần giao. Một nhân viên có thể thực hiện nhiều lượt, nhưng không vì vậy được gộp các khách thành một nghĩa vụ thu hoặc một lần giao.

## 3. Nhật ký vận hành cần phân tích

Các sự kiện dưới đây đều thuộc phạm vi đã được xác minh, trừ yêu cầu đổi hạn chưa được duyệt. `Phát sinh` là lúc sự việc xảy ra; `Tiếp nhận` là lúc bản ghi đến hệ thống nghiệp vụ trong bài. Việc xác minh POD gồm kiểm tra đúng kiện, người nhận, thời điểm và tính nhất quán với nhiệm vụ được giao.

| Mã / hồ sơ | Phát sinh | Tiếp nhận | Phạm vi và sự việc | Bằng chứng / ý nghĩa |
| --- | --- | --- | --- | --- |
| `BG-01` | 15:30 D0 | 15:31 D0 | Hãng nhận đủ bốn kiện từ hai khách | Có xác nhận nhận giữ theo từng kiện; bắt đầu tính cam kết theo cấu hình tương ứng |
| `BG-02` | 20:00 D0 | 20:01 D0 | Kho xuất bàn giao đủ bốn kiện lên chặng vận chuyển | Đơn vị chặng xác nhận nhận; chưa phải kết quả giao cuối |
| `BG-03` | 07:30 D1 | 07:31 D1 | Bưu cục đích xác nhận nhận đủ bốn kiện | Bưu cục đang giữ hàng; chưa có POD của người nhận |
| `EX-A2-01` | 08:15 D1 | 08:16 D1 | `K-A2` bị đưa sai khu chờ xuất, chưa lên tuyến giao | Kiểm kê tại điểm xác nhận kiện vẫn ở bưu cục; mở ngoại lệ cho điều phối |
| `ETA-A2-01` | 09:10 D1 | 09:10 D1 | Điều phối dự kiến `K-A2` có thể giao lúc 12:20 D1 | Là dự báo vượt khung, không sửa hạn 12:00 |
| `YC-A-01` | 10:15 D1 | 10:15 D1 | Điều phối đề nghị khách A dời hạn `K-A2` tới 13:00 | Người có thẩm quyền chưa chấp thuận; hồ sơ ở trạng thái chờ phản hồi |
| `EV-A1` / `LG-A01` | 11:45 D1 | 11:46 D1 | Giao `K-A1`, người nhận hợp lệ nhận kiện, trả 300.000 đồng | `POD-A1` và khoản `THU-A1` được chấp nhận |
| `EV-A2` / `LG-A02` | 12:20 D1 | 12:40 D1 | Giao `K-A2`, người nhận nhận kiện, trả 500.000 đồng; thiết bị mất mạng khi giao, đồng bộ sau đó | `POD-A2` và `THU-A2` được kiểm chứng; giao vượt khung 20 phút |
| Gửi lại `EV-A2` | 12:20 D1 | 12:41 D1 | Thiết bị gửi lại cùng định danh và nội dung do chưa nhận xác nhận trước đó | Bản gửi lại, không tạo giao hoặc thu thêm |
| `EV-B1` / `LG-B01` | 16:40 D1 | 16:41 D1 | Giao `K-B1`, thu 200.000 đồng | `POD-B1`, `THU-B1` hợp lệ; `K-B2` vẫn còn phải giao |
| `NOP-A-01` | 18:30 D1 | 18:31 D1 | Quỹ xác nhận nhận 800.000 đồng từ các khoản thu của A | Đối chiếu đúng 300.000 + 500.000; chưa nói đến chuyển trả chủ hàng |
| `CAP-B2-01` | 15:00 D2 | 15:01 D2 | Bưu cục bàn giao `K-B2` cho nhân viên thực hiện `LG-B02` | Mốc cấp phát, chưa chứng minh người nhận đã nhận |
| `EV-B2` / `LG-B02` | 17:50 D2 | 18:15 D2 | Giao `K-B2`, thu 500.000 đồng; thiết bị mất mạng lúc giao | `POD-B2` và `THU-B2` được xác minh sau đồng bộ |
| Gửi lại `EV-B2` | 17:50 D2 | 18:16 D2 | Cùng sự kiện, cùng kiện, cùng lần giao và khoản thu | Không phát sinh thêm lượt hoặc thêm 500.000 đồng |
| Bản gửi muộn của `CAP-B2-01` | 15:00 D2 | 18:17 D2 | Bản tin cấp phát cũ được gửi lại sau POD | Giữ lịch sử; không kéo `K-B2` về “đang giao” |
| `NOP-B-01` | 18:30 D2 | 18:31 D2 | Quỹ kiểm và xác nhận thực nhận 690.000 đồng cho các khoản `THU-B1`, `THU-B2` | So với thực thu 700.000 đồng còn chênh 10.000 đồng chưa giải thích |

Đề không cho biết khoản chênh của B là do phí, ghi nhầm, thiếu tiền mặt hay nguyên nhân khác. Không được tự chọn một nguyên nhân cho tiện đóng hồ sơ.

## 4. Cách xử lý: từ cam kết tới hành động vận hành

### 4.1. Chốt hạn trước khi nhìn trạng thái giao

Với A, ngày nhận D0 đủ điều kiện trước giờ chốt, nên ngày hẹn là D1 và khung được chấp thuận là 09:00–12:00. Cả `K-A1` và `K-A2` dùng `CS-A-v3`; việc một kiện bị đưa sai khu không làm kiện đó tự chuyển sang sản phẩm hai ngày.

Với B, D0 không được tính là ngày thứ nhất. Đếm D1 rồi D2, hạn là 18:00 D2 cho từng kiện. Không gắn hạn A vào B chỉ vì hai vận đơn đi chung chuyến; cũng không gắn hạn B vào A để làm báo cáo bớt trễ.

Một hồ sơ hạn có thể trình bày bằng bảng dữ liệu nghiệp vụ, không cần phụ thuộc cách triển khai phần mềm:

| Kiện | Phiên bản | Căn cứ nhận | Bắt đầu cửa sổ | Kết thúc / hạn | Điều kiện hoàn tất |
| --- | --- | --- | --- | --- | --- |
| `K-A1` | `CS-A-v3` | `BG-01`, 15:30 D0 | 09:00 D1 | 12:00 D1 | Người nhận hợp lệ nhận kiện, POD được xác minh |
| `K-A2` | `CS-A-v3` | Như trên | 09:00 D1 | 12:00 D1 | Như trên |
| `K-B1` | `CS-B-v2` | Như trên | Không có khung hẹn riêng | 18:00 D2 | Như trên |
| `K-B2` | `CS-B-v2` | Như trên | Không có khung hẹn riêng | 18:00 D2 | Như trên |

“Không có khung hẹn riêng” không có nghĩa được giao vào bất cứ thời điểm hoặc cho bất cứ ai. Các điều kiện vận hành, khả năng người nhận và quy tắc chấp nhận giao vẫn áp dụng; đề chỉ không đặt mốc mở cửa sổ riêng cho B.

### 4.2. Cảnh báo nguy cơ, không đợi tới hạn mới xử lý

Tại 09:10 D1, ETA của `K-A2` đã vượt 12:00. Điều phối cần xác định người giữ kiện, khả năng chuyển tuyến, cách lấy lại kiện và thời điểm kiểm tra tiếp theo. Trước khi đổi phương án phải bảo đảm không mất kiểm soát bàn giao và không tạo hai nhân viên cùng nhận một kiện.

Một phương án sớm hơn chỉ hợp lệ khi có nguồn lực và điểm bàn giao thực sự được xác nhận. Không sửa ETA về 11:59 để triệt cảnh báo; cũng không yêu cầu bỏ qua kiểm nhận để kịp chỉ tiêu.

Việc liên hệ khách để đề nghị đổi hẹn là một nhánh xử lý, không phải kết quả đã được chấp thuận. Hồ sơ `YC-A-01` phải ghi ai đề nghị, phạm vi chỉ là `K-A2`, hạn đề nghị, người có thẩm quyền trả lời và trạng thái hiện tại. Trong dữ liệu gốc không có chấp thuận, nên mốc 12:00 vẫn còn hiệu lực.

### 4.3. Kiểm bằng chứng đúng phạm vi và đúng thời điểm

Bản quét đến bưu cục lúc 07:30 không hoàn tất giao cuối. POD của `K-A1` chỉ kết thúc `LG-A01` trong phạm vi một kiện. Khi đánh giá `K-A2`, phải dùng `POD-A2` cùng lần giao tương ứng, không mượn POD của kiện đã giao trước.

Với mỗi kết quả, đặt ít nhất năm câu hỏi:

1. Kiện nào thực sự được người nhận chấp nhận?
2. Bằng chứng có nối được tới lần giao được phép thực hiện không?
3. Thời điểm được ghi là thời điểm giao hay chỉ là thời điểm đồng bộ?
4. Có sự kiện trước đó xung đột cần xác minh không?
5. Đây là sự kiện mới hay bản gửi lại của sự kiện đã xử lý?

Mô hình EPCIS của GS1 cũng phân biệt thời điểm sự kiện và thời điểm ghi nhận tại kho dữ liệu. Bài này vận dụng sự phân biệt đó khi đọc nhật ký; không tuyên bố rằng bảng mẫu đã là một tài liệu EPCIS hợp chuẩn. [GS1 EPCIS 2.0.1](https://ref.gs1.org/standards/epcis/2.0.1/).

### 4.4. Giữ việc giao và tiền trên hai trục

`K-A2` giao trễ nhưng vẫn được người nhận chấp nhận và trả 500.000 đồng. Không đảo kết quả giao hoặc xóa khoản thu để biểu diễn việc trễ hẹn. Ngược lại, B giao trong hạn nhưng còn khoản thiếu nộp 10.000 đồng; việc đúng hạn không phải lý do đóng đối soát.

Sơ đồ xử lý ở cấp kiện:

```mermaid
flowchart TD
    A["Kiện đã được nhận và xác định khách"] --> B["Chọn phiên bản dịch vụ có hiệu lực"]
    B --> C["Tính hạn và điều kiện kết thúc"]
    C --> D["Theo dõi vị trí và rủi ro vượt hạn"]
    D --> E{"Có đề nghị đổi hẹn?"}
    E -->|Có| F["Kiểm thẩm quyền và bằng chứng chấp thuận"]
    F --> G["Giữ hạn cũ nếu chưa được duyệt"]
    E -->|Không| G
    G --> H["Nhận sự kiện giao đúng kiện và lần giao"]
    H --> I["Kiểm POD, thời điểm và bản tin trùng"]
    I --> J["Ghi kết quả giao và đánh giá cam kết"]
    J --> K["Đối chiếu khoản thu với bảng kê thực nhận"]
    K --> L["Giữ ngoại lệ còn mở với người xử lý"]
```

Nhánh sơ đồ dùng hạn cũ vì đó là tình huống gốc của bài. Nếu thật sự có chấp thuận đổi hạn, cần một nhánh riêng lưu phiên bản mới và bản cũ, không sửa mất lịch sử.

## 5. Sản phẩm mẫu: lời giải theo mốc chốt dữ liệu

### 5.1. Tại 12:05 D1: A đã quá khung nhưng còn thiếu kết quả

Tại mốc này, hệ thống đã nhận `EV-A1` nhưng chưa có `EV-A2`. Hồ sơ `YC-A-01` vẫn chờ phản hồi. Bảng điều hành cần thể hiện:

| Phạm vi | Dữ kiện đã có | Kết luận vận hành tại mốc chốt |
| --- | --- | --- |
| `K-A1` | POD hợp lệ 11:45; thu 300.000 đồng | Đã giao trong khung |
| `K-A2` | Ngoại lệ sai khu, ETA 12:20; chưa có POD được ghi nhận | Phần giao còn mở, đã vượt mốc cam kết và phải tiếp tục xử lý; chưa có thời điểm giao thực tế để tính chính xác độ trễ |
| `VD-A01` | Một kiện xong, một kiện còn mở | Giao một phần, không đánh dấu toàn vận đơn đã giao đúng hẹn |
| COD A | Một khoản thu 300.000 đồng đã xác nhận | 500.000 đồng của kiện chưa có kết quả không phải khoản thiếu nộp quỹ |

Không dùng “chưa có POD” như kết luận kiện đã mất, người nhận từ chối hoặc nhân viên chưa từng đến. Đây là khoảng thiếu bằng chứng kết quả cần được theo dõi; dữ kiện thực tế sẽ làm rõ sau đó.

### 5.2. Tại 12:45 D1: có đủ căn cứ đánh giá A

Sau đồng bộ và xác minh `POD-A2`, kết quả là:

- `K-A1` giao lúc 11:45, nằm trong khung 09:00–12:00.
- `K-A2` giao lúc 12:20, vượt mốc kết thúc 20 phút. 12:40 là giờ tiếp nhận dữ liệu, không dùng để tính thành trễ 40 phút.
- `VD-A01` đã giao đủ hai kiện, nhưng không đạt điều kiện “tất cả kiện đúng khung”.
- Tỷ lệ kiện đúng khung của A là **1/2 = 50%**. Nếu đo vận đơn đúng khung toàn bộ thì **0/1 = 0%**. Hai chỉ tiêu khác mẫu số, phải ghi đúng tên.
- Chỉ có hai lần giao, hai POD và tổng thực thu **800.000 đồng**. Bản gửi lại `EV-A2` không làm tổng thành 1.300.000 đồng.

Tại 12:45 chưa có sự kiện nhận quỹ `NOP-A-01` của 18:30 D1. Có thể nói đã thu đủ của người nhận, nhưng chưa được nói đã nộp đủ quỹ. Đến sau 18:31 D1 mới có căn cứ xác nhận bước nộp quỹ của A khớp.

### 5.3. Tại 18:05 D2: phân biệt chưa biết với giao trễ đã xác minh

Hệ thống đã nhận sự kiện cấp phát `K-B2`, chưa nhận `EV-B2`. Vì hạn 18:00 đã qua, bảng điều hành phải đưa kiện này vào nhóm **quá mốc, chờ xác minh kết quả**, có điều phối phụ trách liên hệ và kiểm tra bằng chứng.

Không thể từ dữ liệu đang có khẳng định B đã giao trễ vào một thời điểm cụ thể. Cũng không được tự ghi “đúng hạn” chỉ vì người giao nói đang mất mạng. Báo cáo theo mốc 18:05 phải giữ trạng thái bằng chứng tại đúng thời điểm đó; khi bổ sung dữ liệu phải có lịch sử hiệu chỉnh.

Tách hai thuộc tính giúp tránh nhập nhằng:

| Thuộc tính | Giá trị của `K-B2` tại 18:05 D2 |
| --- | --- |
| Theo dõi đồng hồ | Mốc cam kết đã qua |
| Kết quả giao đã được hệ thống xác minh | Chưa đủ dữ liệu |
| Đánh giá đúng hạn cuối cùng | Chờ bằng chứng, không tự xác nhận đạt |
| Hành động | Điều phối kiểm tra POD, vị trí và liên hệ người thực hiện |

### 5.4. Sau 18:31 D2: kết quả cuối của bộ dữ liệu

`POD-B2` được kiểm chứng cho thấy sự việc xảy ra lúc 17:50 D2, sớm hơn hạn 10 phút. Ghi nhận một chỉ dấu đồng bộ muộn riêng; không biến chỉ dấu này thành lỗi giao trễ. Bản tin cấp phát đến 18:17 không làm lùi kết quả đã được xác nhận.

| Phạm vi | Kết quả giao | Đánh giá theo cấu hình gốc | Tiền đã thu | Tiền quỹ đã xác nhận | Việc còn mở |
| --- | --- | --- | ---: | ---: | --- |
| `K-A1` | Đã giao 11:45 D1 | Trong khung A | 300.000 | Theo bảng kê A | Không có ngoại lệ riêng trong đề |
| `K-A2` | Đã giao 12:20 D1 | Ngoài khung, trễ 20 phút | 500.000 | Theo bảng kê A | Hồ sơ không đạt hẹn; đề nghị đổi hẹn chưa được chấp thuận |
| **A / `VD-A01`** | **Đã giao đủ hai kiện** | **Không đạt toàn bộ đúng khung** | **800.000** | **800.000** | Xử lý chất lượng dịch vụ theo hợp đồng; không tự kết luận mức bồi thường |
| `K-B1` | Đã giao 16:40 D1 | Không muộn hơn hạn B | 200.000 | Theo bảng kê B | Không có ngoại lệ riêng trong đề |
| `K-B2` | Đã giao 17:50 D2 | Không muộn hơn hạn B | 500.000 | Theo bảng kê B | Theo dõi đồng bộ muộn, không tạo thêm lần giao |
| **B / `VD-B01`** | **Đã giao đủ hai kiện** | **Đạt điều kiện giao trong hạn** | **700.000** | **690.000** | Chênh lệch nộp quỹ **10.000 đồng** |

Bảng kê B chỉ xác nhận tổng thực nhận 690.000 đồng. Không tự phân bổ 10.000 đồng thiếu vào `K-B1` hay `K-B2` khi chưa có bằng chứng; dùng liên kết các khoản thu để điều tra tiếp. Tổng hai khách đã thu **1.500.000 đồng**, quỹ đã nhận **1.490.000 đồng**. Đây là đối chiếu dòng tiền của bộ dữ liệu, không phải chỉ tiêu giao đúng hạn.

### 5.5. Vì sao thiết kế này dùng được khi có ngoại lệ?

1. **Ràng buộc cam kết theo kiện và phiên bản:** hai khách cùng mạng vẫn giữ điều kiện khác nhau; thay đổi cấu hình ngày sau không tính lại âm thầm hạn đã chốt.
2. **Tách kết quả thực tế khỏi thời điểm biết được:** hồ sơ theo mốc 18:05 vẫn giải thích được vì sao khi đó B còn chờ xác minh, dù kết quả sau cùng cho thấy đã giao đúng hạn.
3. **Giữ đề nghị tách khỏi chấp thuận:** `YC-A-01` không tự chữa việc A2 giao trễ; có thể truy lại ai đã đề nghị và ai chưa phê duyệt.
4. **Tách trách nhiệm hàng và tiền:** người nhận có đủ hàng không làm biến mất trách nhiệm nộp 10.000 đồng còn chênh; A giao trễ không làm tiền đã thu trở thành chưa thu.
5. **Lưu sự kiện trùng và muộn nhưng kiểm soát tác động:** có thể tra soát thiết bị, trong khi số lần giao, kết quả hiện tại và số tiền không bị nhân đôi.

## 6. Hồ sơ ngoại lệ và quyết định còn phải theo dõi

| Hồ sơ | Căn cứ mở | Người / bộ phận xử lý | Điều kiện có thể kết thúc |
| --- | --- | --- | --- |
| Sai khu `EX-A2-01` | Kiểm kê xác nhận A2 chưa ra đúng tuyến | Điều phối và bưu cục giữ kiện | Tìm đúng kiện, bàn giao có bằng chứng, xác định tác động và hành động phòng ngừa theo phạm vi được giao |
| Đề nghị `YC-A-01` | Đề nghị đổi hạn chưa có chấp thuận | Người quản lý dịch vụ làm việc với đại diện có thẩm quyền của A | Có phản hồi được ghi nhận; dù phản hồi đến sau vẫn giữ lịch sử cam kết gốc và thời điểm quyết định |
| Không đạt hẹn A2 | POD 12:20 so với hạn 12:00 | Bộ phận chất lượng / quản lý khách hàng | Kết luận và phương án xử lý theo đúng điều kiện hợp đồng, không chỉ vì hàng đã giao |
| Đồng bộ muộn B2 | Phát sinh 17:50, tiếp nhận 18:15 | Vận hành thiết bị và điều phối | Xác minh dữ kiện, giữ dấu vết hiệu chỉnh và xử lý nguyên nhân; không sửa giờ giao cho khớp giờ mạng |
| Chênh COD B | Thực thu 700.000, thực nộp 690.000 | Đối soát và bên có nghĩa vụ nộp theo bảng kê | Có chứng từ giải thích/điều chỉnh được duyệt hoặc xác nhận nộp bổ sung; không tự hạ số thực thu |

Trong trường hợp phải chuyển hoàn một kiện thay vì giao thành công, cần mở một luồng hàng riêng với bên đang giữ, điểm nhận hoàn, thẩm quyền quyết định và bằng chứng nhận hoàn. “Không đạt hẹn” không tự đồng nghĩa “đã hoàn”; “được duyệt hoàn” cũng chưa phải “người gửi đã nhận lại”. Tình huống gốc không phát sinh hoàn nên không thêm kết quả hoàn giả vào bảng cuối.

## 7. Quy tắc và tiêu chí nghiệm thu có thể kiểm chứng

| Mã | Cho trước | Khi xử lý | Kết quả phải quan sát được |
| --- | --- | --- | --- |
| NT-01 | Bốn kiện nhận 15:30 D0, đủ hai cấu hình | Tính hạn | A có khung D1 09:00–12:00; B có hạn D2 18:00; cùng lịch nhưng không cùng hạn |
| NT-02 | Chỉ có đề nghị `YC-A-01` | Điều phối cập nhật ETA 12:20 | Hạn A2 vẫn 12:00; đề nghị vẫn chờ; phát sinh cảnh báo nguy cơ |
| NT-03 | POD A1 11:45, chưa có POD A2 | Tổng hợp lúc 12:05 D1 | Chỉ một kiện đã giao, vận đơn A giao một phần; A2 còn mở và quá mốc |
| NT-04 | POD A2 phát sinh 12:20, tiếp nhận 12:40 | Đánh giá sau xác minh | A2 giao trễ 20 phút, không phải 40; kết quả nhận hàng vẫn thành công |
| NT-05 | Gửi lại cùng `EV-A2` và `EV-B2` | Nhận bản tin lần nữa | Không tăng số lần giao, số POD hoặc COD; giữ khả năng tra soát bản gửi |
| NT-06 | Chưa có POD B2 tại 18:05 D2 | Lập báo cáo theo mốc | Hiện quá mốc/chờ xác minh, không có kết luận cuối cùng đúng hạn dựa vào phỏng đoán |
| NT-07 | POD B2 hợp lệ 17:50 được nhận 18:15 | Hiệu chỉnh theo bằng chứng | B2 được đánh giá trong hạn; lịch sử báo cáo 18:05 và lý do hiệu chỉnh vẫn truy được |
| NT-08 | Bản cấp phát B2 cũ đến sau POD | Xử lý sự kiện muộn | Không đưa B2 từ đã giao về đang giao và không giao lại |
| NT-09 | A thực thu đủ 800.000 nhưng chưa có xác nhận quỹ lúc 12:45 | Báo cáo COD | Chỉ xác nhận đủ tiền từ người nhận; không xác nhận đã nộp quỹ trước 18:30 |
| NT-10 | B thực thu 700.000, quỹ nhận 690.000 | Đối soát | Mở chênh 10.000, không tự khấu trừ phí hoặc gán thiếu vào một kiện |
| NT-11 | A1 và A2 có kết quả khác nhau về khung giờ | Lập KPI | Phân biệt 50% kiện trong khung với 0% vận đơn đạt toàn bộ; không trộn mẫu số |
| NT-12 | Một yêu cầu hoàn mới chỉ được duyệt | Theo dõi kiện | Chỉ mở công việc hoàn, chưa ghi nhận người gửi đã nhận hoàn |

Cần kiểm cả tình huống biên tại đúng 12:00 của A và đúng 18:00 của B. Nếu nguồn dữ liệu chỉ chính xác đến phút, không tự suy thêm giây để buộc một kiện đạt hoặc trượt; phải chốt cách xử lý sai số và bằng chứng bổ sung.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả cụ thể | Cách sửa |
| --- | --- | --- |
| Ưu tiên theo nhãn “khách VIP” thay vì hạn từng kiện | Điều phối không giải thích được lựa chọn, có thể bỏ lỡ cam kết gần hơn | Dùng hạn, mức nguy cơ, vị trí, khả năng bàn giao và chính sách ưu tiên đã được duyệt |
| Cho cả chuyến dùng hạn hai ngày của B | A2 bị che giấu lỗi trễ hẹn | Giữ cấu hình ở đúng khách/vận đơn/kiện và chốt phiên bản khi nhận |
| Coi ETA 12:20 là hạn A mới | Đề nghị nội bộ biến thành chấp thuận của khách | Tách trường dự báo và cam kết, giữ hạn 12:00 cho tới khi có căn cứ thay đổi |
| Dùng giờ đồng bộ để đánh giá giao | A2 bị tính trễ sai; B2 bị kết luận trễ dù có POD 17:50 | Kiểm thời điểm phát sinh và tính hợp lệ bằng chứng, theo dõi trễ đồng bộ riêng |
| Tính lại thời gian giao mỗi khi bản tin cũ tới | Kiện đã giao quay lại đang phát | Giữ quan hệ lịch sử và quy tắc áp hiệu lực, không dùng “bản đến cuối thắng” |
| Coi bản gửi lại là lần giao mới | Số lần, tiền thu và năng suất tăng giả | Kiểm định danh cùng nội dung và phạm vi nghiệp vụ trước khi tạo tác động |
| Đóng đối soát vì B đã giao đủ | Khoản thiếu nộp 10.000 bị bỏ qua | Chỉ đóng từng nghĩa vụ khi có chứng từ tương ứng; giữ khoản chênh độc lập |
| Xóa báo cáo 18:05 khi đã biết kết quả B2 | Không giải thích được cảnh báo hoặc hành động trước đó | Lưu mốc chốt, bằng chứng tới sau và phiên bản hiệu chỉnh thay vì sửa mất lịch sử |

## Bài thực hành

Các bài dưới đây là biến thể độc lập. Không cộng kết quả của chúng vào tình huống gốc.

### Bài 1. Đổi cấu hình nhưng không đổi kiện

Có hai kiện `X-01` và `Y-01`, cùng được xác nhận nhận 15:50 D0. X dùng đúng `CS-A-v3`; Y dùng đúng `CS-B-v2`. Cả hai đều có POD hợp lệ lúc 12:05 D1 và không có sửa đổi được duyệt.

Hãy lập bảng hạn, đánh giá từng kiện và giải thích vì sao cùng thời điểm giao có thể cho hai kết quả khác nhau. Với X, tính số phút vượt mốc cuối khung.

### Bài 2. Mốc chốt và bằng chứng tới sau

Kiện `B-X` dùng `CS-B-v2`. Lúc 18:05 D2, hệ thống chỉ có cấp phát 15:00. Đến 18:20, nhận được POD ghi giao 17:58 D2; POD được kiểm chứng và gắn đúng lần giao. Lúc 18:21 thiết bị gửi lại cùng sự kiện, không có nội dung mâu thuẫn. COD của B-X là 400.000 đồng và chỉ có một khoản thu thực tế được bằng chứng xác nhận.

Hãy viết trạng thái ở hai mốc 18:05 và 18:25, số lần giao có kết quả trong dữ liệu, COD được ghi nhận sau xác minh và dấu vết cần giữ để không biến hiệu chỉnh thành che giấu lỗi.

### Bài 3. Khách chấp nhận đổi hẹn có phạm vi hẹp

Biến thể này thay riêng dữ kiện về đề nghị của A: lúc 10:50 D1, đại diện có thẩm quyền của A chấp thuận bằng chứng hợp lệ chuyển khung của **chỉ `K-A2`** thành **12:00–13:00 D1**, có hiệu lực trước khi thực hiện giao. `K-A1` giữ khung 09:00–12:00; cả hai giữ kết quả thực giao 11:45 và 12:20 như đề gốc. Hợp đồng yêu cầu báo cáo cả mức đáp ứng cam kết ban đầu và cam kết đã sửa đổi. COD không đổi.

Hãy trình bày các bản cam kết cần lưu, đánh giá hai cách nhìn của A và nêu điều gì không được thay trong lịch sử giao/thu tiền. Không tự đưa ra mức miễn giảm hoặc bồi thường.

### Bài 4. Kiểm biên thời gian và tổng hợp hai khách

Đây là bộ dữ liệu mới, không thay đổi hoặc cộng dồn vào đề gốc. `C0`, `C1`, `C2` lần lượt là thứ Hai, thứ Ba, thứ Tư, đều là ngày làm việc; cùng múi giờ UTC+07:00. Bốn kiện được hãng thực nhận lúc 15:30 C0, trước giờ chốt 16:00. Khách X có khung **09:00–12:00 C1**, bao gồm hai đầu mút. Khách Y có hạn **18:00:00 C2**, cũng bao gồm đúng mốc cuối. Không có tạm dừng hoặc sửa đổi được duyệt. Vận đơn của mỗi khách chỉ đạt toàn bộ đúng hẹn khi cả hai kiện của khách đó đạt.

Mỗi dòng dưới đây là một lần giao riêng, có người nhận hợp lệ, POD đã được kiểm chứng và khoản thu đúng số tiền ghi nhận. Thiết bị được xác nhận đủ chính xác đến giây; không có tranh chấp đồng hồ.

| Kiện | Thời điểm giao thực tế đã kiểm chứng | COD thực thu |
| --- | --- | ---: |
| X1 | 09:00:00 C1 | 100.000 đồng |
| X2 | 08:55:00 C1 | 200.000 đồng |
| Y1 | 18:00:00 C2 | 150.000 đồng |
| Y2 | 18:00:01 C2 | 250.000 đồng |

Sau đó quỹ xác nhận nhận đủ 300.000 đồng cho X và 390.000 đồng cho các khoản thu của Y. Phí thanh toán riêng. Y2 bị gửi lại cùng định danh và nội dung một lần, không có khoản thu mới. Tất cả bằng chứng nêu trên đã có trước mốc báo cáo cuối.

Hãy lập: (a) bảng kết quả giao và đánh giá cam kết từng kiện; (b) tỷ lệ kiện đúng hẹn và tỷ lệ vận đơn đạt toàn bộ của từng khách, có mẫu số; (c) bảng đối chiếu COD theo khách; (d) hai tiêu chí nghiệm thu để ngăn xử lý sai mốc biên và thu trùng. Nêu vì sao X2 đã nhận hàng vẫn có thể không đạt dịch vụ hẹn giờ.

<details>
<summary>Đáp án gợi ý cho bốn bài thực hành</summary>

1. **Bài 1:** X có khung D1 09:00–12:00, giao 12:05 nên vượt cuối khung 5 phút. Y có hạn D2 18:00 nên sự kiện D1 12:05 vẫn trước hạn. Cần giữ phiên bản và phạm vi, không dùng việc đi chung tuyến để làm đồng nhất hợp đồng.
2. **Bài 2:** Tại 18:05: quá mốc, chờ xác minh kết quả. Tại 18:25: giao trong hạn, trước hạn 2 phút, sau khi POD đã được xác minh. Có một lần giao có kết quả trong dữ liệu, thực thu 400.000 đồng chứ không phải 800.000; chưa thể nói tiền đã nộp quỹ. Giữ mốc chốt đầu, bản POD tới sau, kết quả xác minh, bản gửi lại và lý do hiệu chỉnh.
3. **Bài 3:** Giữ `CS-A-v3` và bản sửa đổi chỉ gắn K-A2, cùng người chấp thuận, chứng cứ và thời điểm hiệu lực. Theo hạn gốc: A1 trong khung, A2 trễ 20 phút; toàn vận đơn không đạt toàn bộ đúng khung ban đầu. Theo cam kết sửa đổi: A1 vẫn trong khung cũ, A2 trong khung mới, hai kiện đều đạt theo phiên bản áp dụng. Không sửa thời điểm giao, định danh lần giao, POD, các khoản thu hay mở rộng sửa đổi sang A1. Kết quả đánh giá mới có căn cứ, không xóa rủi ro hoặc lịch sử hạn gốc.
4. **Bài 4:** Đánh giá từng kiện như bảng dưới. Việc người nhận thực sự nhận hàng và trả tiền vẫn được bảo toàn; phép đo hẹn giờ kiểm tra một điều kiện dịch vụ khác, nên X2 không được đảo thành chưa giao để thể hiện giao sớm ngoài khung.

| Kiện | Kết quả giao | Đánh giá cam kết | Căn cứ |
| --- | --- | --- | --- |
| X1 | Đã giao | Đạt | Đúng mốc mở khung 09:00:00 được tính trong khung |
| X2 | Đã giao | Không đạt khung | 08:55:00 sớm hơn đầu khung 5 phút; không có chấp thuận đổi khung |
| Y1 | Đã giao | Đạt | Đúng hạn 18:00:00 được chấp nhận |
| Y2 | Đã giao | Không đạt hạn | Vượt hạn một giây trên nguồn đủ độ chính xác; không làm tròn để chuyển thành đạt |

X có **1/2 kiện = 50%** đúng khung và **0/1 vận đơn = 0%** đạt toàn bộ. Y có **1/2 kiện = 50%** trong hạn và **0/1 vận đơn = 0%** đạt toàn bộ. Không gọi X2 là “trễ”: đây là giao sớm ngoài khung, khác loại vi phạm của Y2.

| Khách | Thực thu đã xác nhận | Quỹ thực nhận | Chênh thiếu nộp chưa giải thích |
| --- | ---: | ---: | ---: |
| X | 300.000 | 300.000 | 0 |
| Y | 400.000 | 390.000 | 10.000 |
| Tổng | 700.000 | 690.000 | 10.000 |

Hai tiêu chí nghiệm thu: **Given** các mốc biên và độ chính xác đã chốt, **When** đánh giá bốn POD, **Then** X1/Y1 đạt, X2 không đạt khung, Y2 vượt hạn một giây và giữ nguyên cả bốn kết quả giao. **Given** bản gửi lại Y2 cùng định danh và nội dung, **When** tiếp nhận, **Then** vẫn chỉ bốn lần giao có kết quả và tổng thực thu 700.000 đồng; quỹ Y vẫn chênh 10.000 đồng cho tới khi có căn cứ xử lý riêng. Không gán khoản thiếu cho Y2 chỉ vì kiện đó giao trễ.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một vận đơn đi chung chuyến với vận đơn khác vẫn cần hồ sơ hạn riêng?
2. ETA mới vượt khung có đủ để đổi cam kết không? Dữ kiện quyết định còn thiếu là gì?
3. Cần phân biệt những gì giữa “quá mốc, chờ xác minh” và “đã xác minh giao trễ”?
4. Vì sao POD đến sau hạn vẫn có thể chứng minh một kiện đã giao trong hạn?
5. Tại sao không được dùng tỷ lệ kiện đúng hẹn thay cho tỷ lệ vận đơn đạt toàn bộ?
6. Khách đã nhận đủ hàng và đủ COD đã được thu thì có thể đóng cả hồ sơ chuyển hoàn lẫn đối soát tiền không?

<details>
<summary>Đáp án gợi ý cho sáu câu hỏi tự kiểm tra</summary>

1. Đi chung chuyến chỉ mô tả phương án vận chuyển. Hạn còn phụ thuộc khách, sản phẩm, lịch, phạm vi và phiên bản được chấp thuận; dùng một hạn chung có thể che việc vi phạm của một bên.
2. Không. Cần bằng chứng chấp thuận của đúng người có thẩm quyền, phạm vi kiện, nội dung sửa đổi và hiệu lực. Dự báo hoặc đề nghị nội bộ chỉ tạo nhu cầu xử lý, không tự thay quyền và nghĩa vụ đã chốt.
3. Trường hợp đầu chỉ biết mốc đã qua nhưng chưa có kết quả giao đủ căn cứ. Trường hợp sau có thời điểm giao đã kiểm chứng nằm ngoài hạn. Phải lưu riêng tình trạng bằng chứng và kết luận đánh giá để cảnh báo không bị hiểu thành kết luận cuối cùng.
4. Giờ tiếp nhận dữ liệu và giờ sự việc là hai mốc khác nhau. Nếu POD hợp lệ xác nhận giao trước hạn, có thể hiệu chỉnh kết quả theo sự việc, đồng thời giữ dấu vết đồng bộ muộn và báo cáo ở mốc trước đó; không mặc nhiên tin giờ thiết bị khi chưa kiểm chứng.
5. Một vận đơn có thể có một kiện đạt và một kiện không đạt. Khi điều kiện là tất cả kiện đều đạt, vận đơn đó không đạt dù tỷ lệ kiện là 50%; hai phép đo có đơn vị, mẫu số và quy tắc tổng hợp khác nhau.
6. Không tự đóng mọi nghĩa vụ. Tiền đã thu chưa chứng minh tiền đã nộp hoặc chuyển chủ hàng; chuyển hoàn chỉ phát sinh và kết thúc theo đúng phạm vi hàng cùng bằng chứng nhận hoàn. Tình huống gốc không có hàng hoàn nên không được tạo hồ sơ hoàn giả, còn ngoại lệ hẹn giờ và chênh COD phải có căn cứ xử lý riêng.

</details>

## Checklist nghiệm thu

- [ ] Mỗi kiện nối được về đúng khách, đơn, vận đơn và phiên bản dịch vụ áp dụng.
- [ ] Hạn giao thể hiện đủ ngày, giờ, múi giờ, giờ chốt và lịch dùng để tính.
- [ ] Khung hẹn kiểm cả đầu khung lẫn cuối khung; quy tắc biên và độ chính xác được nêu rõ.
- [ ] Đề nghị đổi hẹn chưa duyệt không làm đổi hạn; sửa đổi hợp lệ giữ được bản cũ, phạm vi và căn cứ chấp thuận.
- [ ] Mỗi kết quả giao có POD cùng lần giao và kiện phù hợp, không mượn bằng chứng của kiện khác.
- [ ] Báo cáo theo mốc chốt phân biệt dữ kiện đã biết với bằng chứng chỉ tới sau mốc đó.
- [ ] Bản tin trùng không tạo thêm lần giao, POD hay khoản thu; bản tin cũ không làm lùi kết quả đã xác minh.
- [ ] Chỉ tiêu đúng hạn ghi rõ đơn vị kiện/vận đơn, tử số, mẫu số và quy tắc tổng hợp.
- [ ] COD kế hoạch, thực thu và quỹ thực nhận được tách riêng; chênh lệch có người xử lý và không tự gán nguyên nhân.
- [ ] Không đánh đồng không đạt hẹn, đã duyệt hoàn và đã nhận hoàn; mỗi ngoại lệ chỉ đóng khi có căn cứ đúng phạm vi.

## 8. Ghi nhớ khi bàn giao sản phẩm phân tích

Báo cáo tốt phải trả lời được “đúng hạn theo điều kiện nào, với phần hàng nào, ở mốc biết dữ liệu nào”. Sau đó mới tổng hợp để so sánh khách hàng. Đừng để một trạng thái tổng hợp che khuất sự khác biệt giữa đã giao, đạt cam kết, đủ bằng chứng và đã đối soát tiền.

Trong tình huống gốc, A đã giao đủ nhưng có một kiện ngoài khung; B giao đủ trong hạn nhưng còn thiếu nộp tiền. Hai kết quả đó không mâu thuẫn. Chúng cho thấy chất lượng dịch vụ, truy vết dữ kiện và trách nhiệm dòng tiền cần liên kết được nhưng không được nhập làm một.

## Tài liệu tham khảo

- [GS1 — EPCIS Standard 2.0.1](https://ref.gs1.org/standards/epcis/2.0.1/): tra cứu mô hình sự kiện, thời điểm phát sinh và thời điểm ghi nhận khi thiết kế bằng chứng xuyên các mắt xích. Các quy tắc hẹn giờ/COD của bài là giả định riêng, không phải quy tắc do EPCIS ban hành.
- [GS1 — EPCIS and CBV Linked Data Model: ObjectEvent](https://ref.gs1.org/epcis/ObjectEvent): đối chiếu trường mô tả đối tượng và thời điểm trong sự kiện; dùng để đặt câu hỏi về phạm vi bằng chứng, không thay việc xác minh POD.
- [UPS Việt Nam — Tracking Support](https://www.ups.com/vn/en/support/tracking-support): tham khảo việc trình bày cửa sổ giao và khác biệt theo dịch vụ trong một mạng thực tế. Không lấy thông tin của UPS làm điều kiện áp dụng cho hai khách giả định hoặc suy ra quyền hoàn cước của họ.
