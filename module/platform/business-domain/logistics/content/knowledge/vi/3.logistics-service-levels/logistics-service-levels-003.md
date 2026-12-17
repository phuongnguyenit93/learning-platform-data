# Cam kết thời gian theo giờ chốt, ngày làm việc và ngày nghỉ

> **Trọng tâm bài học:** Kiểm chứng cam kết “hai ngày làm việc” bằng sự kiện bắt đầu, giờ chốt, lịch áp dụng và bằng chứng kết thúc của đúng phần hàng. **Nguyên tắc cốt lõi:** Đánh giá theo sự việc đã được xác minh, không theo một bản quét đơn lẻ hay thứ tự nhận dữ liệu; một kiện đến muộn trong hệ thống chưa chắc giao muộn ngoài thực tế.

## Mục tiêu học tập

- Phân biệt thời điểm nhận giữ thực tế, ngày hiệu lực tính hạn, giờ chốt và hạn giao thành công.
- Tính hạn từng kiện qua cuối tuần và ngoại lệ lịch, nêu được ngày nào được đếm và ngày nào bị bỏ qua.
- Thiết kế hồ sơ cam kết có phiên bản dịch vụ, lịch, múi giờ, bằng chứng mở/đóng và quy tắc ranh giới.
- Đánh giá lại kết quả khi POD đến muộn mà không tạo lần giao, khoản thu hay mẫu số báo cáo trùng.
- Xác định phần cần phê duyệt khi đổi lịch hoặc dịch vụ, đồng thời bảo toàn hạn gốc và tách sai lệch COD.

Bối cảnh của bài:

Một khách hàng tạo đơn vào chiều thứ Sáu, kho giao hai kiện trước giờ chốt và giao kiện còn lại sau giờ chốt. Mạng vận hành nghỉ cuối tuần, thứ Hai có một ngày đóng dịch vụ đã được công bố trong lịch học tập. Câu hỏi “đơn này hạn giao ngày nào?” không thể trả lời chỉ bằng ngày tạo đơn cộng hai ngày.

Bài học xây dựng bộ quy tắc nghiệp vụ để tính và giải thích hạn cam kết, theo dõi giao một phần, đồng bộ muộn và xử lý thay đổi lịch. Tất cả mã, lịch D0–D7, giờ chốt, số ngày, số tiền và điều kiện trong ví dụ đều **giả định cho việc học**; không phải lịch nghỉ chính thức, điều kiện nhận gửi hay cam kết của bất kỳ hãng vận chuyển nào.

## 1. Cam kết thời gian phải có đối tượng và điểm kết thúc

Trong một luồng logistics có nhiều lời hẹn khác nhau: đến lấy hàng, xuất kho, hoàn tất vận chuyển chặng, thử giao lần đầu, giao được cho người nhận, nhận hoàn và chuyển trả tiền thu hộ. Chúng không dùng chung một đồng hồ chỉ vì cùng tham chiếu một vận đơn.

| Cam kết | Sự kiện có thể mở đồng hồ theo hợp đồng | Sự kiện đủ để đóng đồng hồ | Điều không được đánh đồng |
| --- | --- | --- | --- |
| Đến lấy hàng | Yêu cầu lấy đã được chấp nhận trong phạm vi phục vụ | Nhân viên đến và có bằng chứng theo quy tắc dịch vụ | Tạo yêu cầu không chứng minh hãng đã chấp nhận lịch |
| Nhận hàng vào mạng | Bên giao xuất trình hàng đủ điều kiện | Bên nhận xác nhận đúng kiện thực nhận | In nhãn không phải tiếp nhận vật lý |
| Giao cuối cho người nhận | Tiếp nhận từng kiện theo điều kiện đã chốt | Bằng chứng giao hợp lệ cho kiện và người nhận đúng phạm vi | “Đang giao” hoặc đến điểm phát không phải giao thành công |
| Thử giao lần đầu | Tiếp nhận hoặc phân công theo dịch vụ cụ thể | Lần thử đáp ứng định nghĩa “thử giao hợp lệ” | Thử không thành công không được tính như giao thành công |
| Chuyển hoàn | Yêu cầu hoàn đủ điều kiện đã được chấp thuận | Bên nhận hoàn xác nhận hàng thực nhận | Tạo lệnh hoàn không phải hàng đã về |
| Chuyển trả COD | Mốc tiền được xác nhận theo thỏa thuận | Giao dịch chuyển trả đủ căn cứ và được đối chiếu | Giao hàng đúng hạn không chứng minh tiền đã chuyển trả |

Khi viết yêu cầu, phải nêu rõ bài toán đang đo **thời gian đến lần thử giao đầu** hay **thời gian giao thành công**. Một kiện được thử giao trước hạn nhưng khách vắng có thể đạt chỉ tiêu thứ nhất và chưa đạt chỉ tiêu thứ hai. Không được đổi tên chỉ tiêu sau khi đã có kết quả để làm số liệu đẹp hơn.

Cũng cần phân biệt bốn cấp:

- **Đơn hàng** thể hiện yêu cầu thương mại; có thể được chia nhiều kho, nhiều vận đơn và nhiều đợt nhận hàng.
- **Kiện hàng** là phạm vi vật lý mà bên vận chuyển tiếp nhận và theo dõi trong ví dụ của bài.
- **Vận đơn** liên kết phạm vi dịch vụ và các kiện; một ngày in nhãn chung không chứng minh các kiện cùng được nhận.
- **Lần giao** là một lượt thực hiện có đối tượng, người thực hiện và kết quả riêng; gửi lại bản tin không tạo thêm lần giao.

Nếu dịch vụ quy định cam kết ở cấp vận đơn trọn bộ, cần chỉ rõ điều kiện “nhận đủ bộ” và cách xử lý kiện nhận thiếu. Ví dụ dưới đây chọn **cấp kiện** để không giấu sự khác nhau giữa các thời điểm nhận; đây là một lựa chọn nghiệp vụ có khai báo, không phải quy tắc bắt buộc cho mọi dịch vụ.

## 2. Phân biệt giờ chốt và ba loại lịch

**Giờ chốt** là ranh giới để một sự kiện đủ điều kiện được xếp vào kỳ xử lý nào. Nó không mặc nhiên là giờ đóng cửa của cơ sở, cũng không phải mọi sự kiện trước giờ đó đều được nhận vào cùng kỳ.

| Ranh giới | Câu hỏi cần chốt | Hậu quả nếu bỏ qua |
| --- | --- | --- |
| Chốt yêu cầu lấy hàng | Yêu cầu đến trước giờ nào để được nhận lịch lấy cùng ngày? Có cần chấp nhận? | Hứa lấy cùng ngày cho yêu cầu chưa được xác nhận |
| Chốt tiếp nhận tính cam kết | Kiện được nhận đủ điều kiện trước giờ nào để ngày đó là ngày hiệu lực? | Dùng ngày tạo đơn thay cho ngày nhận |
| Chốt xuất chuyến | Phải bàn giao và đóng chuyến trước giờ nào để đi chuyến dự kiến? | Coi quét vào kho là đã kịp chuyến |
| Chốt bàn giao phát | Kiện đến điểm phát trước giờ nào để được phân công lượt phát? | Hứa giao trong ngày dù đã lỡ lượt |
| Hạn giao cam kết | Kết quả giao phải xảy ra không muộn hơn mốc nào ở nơi nhận? | Dùng giờ chốt xuất kho để đánh giá người nhận đã nhận đúng hạn |

Một mạng có thể nhận giữ hàng lúc 18:00 nhưng chỉ tính kỳ dịch vụ hiện tại cho hàng nhận trước 16:00. Hàng sau 16:00 vẫn có bên chịu trách nhiệm giữ; chỉ **ngày hiệu lực để tính hạn** chuyển sang kỳ tiếp theo. Không được sửa thời điểm nhận thật sang ngày sau để biểu diễn thay đổi đó.

Cần quản lý lịch theo chức năng, không chỉ theo tên địa điểm:

1. **Lịch tiếp nhận tại nguồn:** ngày nào được dùng làm ngày hiệu lực, có nhận vào cuối tuần không, có ngoại lệ đóng nhận không.
2. **Lịch vận hành các chặng:** ngày xe chạy, kho mở, giờ đóng chuyến, khả năng nối chuyến. Lịch này phục vụ kế hoạch thực hiện.
3. **Lịch ngày dịch vụ dùng để đếm cam kết:** lịch được điều kiện dịch vụ chọn cho tuyến, sản phẩm và địa bàn. Nó có thể khác lịch nguồn hoặc đích đơn lẻ.

Kho mở thứ Bảy không đồng nghĩa thứ Bảy được tính là một ngày cam kết giao cuối. Ngược lại, một dịch vụ có giao cuối tuần không được mặc định bỏ thứ Bảy chỉ vì bộ phận văn phòng nghỉ. **Không tự lấy giao của tất cả lịch, cũng không tự lấy hợp của tất cả lịch.** Phải có quy tắc riêng xác định lịch nào điều khiển phép tính nào.

Lịch nghỉ của nhà vận chuyển có thể phụ thuộc nơi cung cấp dịch vụ và thông tin được công bố cho dịch vụ đó. [Trang lịch hoạt động của UPS](https://www.ups.com/vn/en/support/shipping-support/shipping-services/holiday-shipping-schedule) là một ví dụ về nguồn cần tra cứu, không phải lịch dùng để tính các ví dụ D0–D7 trong bài.

## 3. Một đặc tả tính hạn cần chốt đủ dữ kiện

Yêu cầu “trước 16 giờ, giao trong hai ngày làm việc” còn thiếu nhiều quyết định. Bộ quy tắc dưới đây minh họa cách làm cho một lời hẹn có thể truy vết.

| Nhóm thông tin | Câu hỏi phải được trả lời | Dạng dữ kiện đầu ra |
| --- | --- | --- |
| Đối tượng | Theo kiện, vận đơn trọn bộ hay phần hàng? | Mã đối tượng và phạm vi được tính |
| Dịch vụ | Tuyến, địa bàn, loại hàng và điều kiện nào được chấp nhận? | Mã dịch vụ cùng phiên bản điều kiện |
| Mốc gốc | Sự kiện nào mở đồng hồ? Cần xác nhận của ai? | Sự kiện tiếp nhận hợp lệ, bên nhận, bằng chứng |
| Giờ chốt | Áp tại nguồn nào, theo múi giờ nào, có bao gồm đúng ranh giới không? | Giờ, múi giờ, toán tử so sánh và độ chính xác |
| Ngày hiệu lực | Sau giờ chốt hoặc nhận vào ngày không làm việc thì dời thế nào? | Quy tắc tìm ngày đủ điều kiện tiếp theo |
| Cách đếm | Ngày hiệu lực có tính là ngày thứ nhất không? | Quy tắc bao gồm hoặc không bao gồm ngày gốc |
| Lịch đếm | Lịch nào áp dụng cho đúng tuyến và dịch vụ? | Mã lịch, phiên bản, ngoại lệ ngày cụ thể |
| Hạn cuối | Kết thúc ngày là 17:00, 18:00 hay một khung hẹn? | Mốc hạn đầy đủ, múi giờ và điều kiện bao gồm |
| Bằng chứng kết thúc | POD có phải đúng kiện, đúng lần và đã được xác minh không? | Sự kiện giao hiệu lực và chứng từ liên kết |
| Ngoại lệ | Những lý do nào được xem xét loại trừ? Ai phê duyệt? | Hồ sơ lý do, thời hạn hiệu lực và quyết định |
| Thay đổi | Có được tính lại cam kết đã chấp nhận không? | Bản cũ, bản mới, lý do, quyền và thông báo |

Không trộn **hạn đã chấp nhận** với **thời gian dự kiến mới nhất**. ETA là ước lượng phục vụ điều hành, có thể thay đổi khi xe chậm hoặc điểm phát quá tải. Việc ETA lùi không tự kéo lùi cam kết đã có. Màn hình nên hiển thị được cả hai, đồng thời chỉ ra phần việc đang có nguy cơ trễ.

Tương tự, một thông báo ngừng tuyến không mặc nhiên làm mọi kiện cũ được miễn đánh giá. Cần xác định chính sách áp dụng cho hàng đã nhận và lưu căn cứ của từng quyết định. Chưa có căn cứ thì ghi chờ xác minh, không tự sửa hạn gốc hoặc xóa kiện khỏi báo cáo.

## 4. Tính ngày hiệu lực rồi mới đếm ngày dịch vụ

Một phép tính rõ ràng có thể diễn đạt theo năm bước nghiệp vụ:

1. Xác minh sự kiện tiếp nhận thực tế, phạm vi kiện và cấu hình dịch vụ đã được chấp nhận.
2. Đổi thời điểm về cách nhìn tại nguồn để so với giờ chốt đúng nơi; giữ thời điểm tuyệt đối để đối chiếu giữa các hệ thống.
3. Chọn ngày hiệu lực: nếu đủ điều kiện và trong ranh giới thì giữ ngày đó; nếu không thì chọn ngày tiếp theo đủ điều kiện theo lịch bắt đầu.
4. Liệt kê các ngày được đếm theo lịch dịch vụ và quy tắc bao gồm ngày hiệu lực; dừng ở ngày thứ N.
5. Ghép ngày đích với giờ hạn và múi giờ đích đã quy định; lưu cả kết quả lẫn dấu vết vì sao tính ra kết quả đó.

```mermaid
flowchart TD
    A["Sự kiện nhận kiện và cấu hình dịch vụ"] --> B["Kiểm phạm vi, bằng chứng và thời điểm"]
    B --> C{"Đủ dữ kiện tính hạn?"}
    C -->|Không| D["Chờ xác minh, giao người xử lý"]
    C -->|Có| E["So giờ chốt theo múi giờ nguồn"]
    E --> F["Chọn ngày hiệu lực bằng lịch bắt đầu"]
    F --> G["Đếm ngày dịch vụ theo lịch và phiên bản đã chốt"]
    G --> H["Lập hạn đầy đủ theo giờ và múi giờ đích"]
    H --> I["Theo dõi từng kiện và nguy cơ trễ"]
    I --> J["Kiểm bằng chứng giao cùng thời điểm phát sinh"]
    J --> K["Đánh giá hạn gốc, xử lý ngoại lệ riêng"]
    K --> L["Lưu kết quả, lần tính và lý do hiệu chỉnh"]
    D --> B
```

Ví dụ một dịch vụ giả định `S2-v1` quy định:

- Tiếp nhận được xác nhận **không muộn hơn 16:00:00** của ngày hợp lệ tại nguồn thì ngày đó là ngày hiệu lực. Mốc này bao gồm chính xác 16:00:00; 16:00:01 là sau giờ chốt.
- Nếu tiếp nhận muộn hoặc vào ngày không được làm ngày hiệu lực, chọn ngày hợp lệ tiếp theo. Lịch nguồn chỉ cho phép thứ Hai đến thứ Sáu và có ngoại lệ đóng dịch vụ đã nêu.
- Cam kết giao thành công trong **hai ngày dịch vụ sau ngày hiệu lực**, không tính ngày hiệu lực. Lịch đếm trong ví dụ cũng chỉ tính thứ Hai đến thứ Sáu, trừ ngoại lệ đã khai báo.
- Hạn cuối là **18:00:00**, bao gồm chính xác mốc này, theo múi giờ đích. Nguồn và đích trong ví dụ cùng UTC+07:00.
- Cơ sở có thể nhận giữ ngoài kỳ tính cam kết nếu được phép, nhưng phải lưu thời điểm nhận thật. Ví dụ không có dịch vụ giao cuối tuần và không có cơ chế dừng đồng hồ tự động.

Lịch học tập được ấn định như sau. D0–D7 là các ngày liên tiếp, không phải mã ngày thực tế trong lịch nghỉ của một quốc gia.

| Ngày | Thứ | Được làm ngày hiệu lực? | Được tính ngày dịch vụ? | Lý do |
| --- | --- | --- | --- | --- |
| D0 | Sáu | Có | Có | Ngày hoạt động thông thường |
| D1 | Bảy | Không | Không | Ngoài lịch S2-v1 |
| D2 | Chủ nhật | Không | Không | Ngoài lịch S2-v1 |
| D3 | Hai | Không | Không | Ngoại lệ đóng dịch vụ đã có trong lịch được chấp nhận |
| D4 | Ba | Có | Có | Ngày hoạt động thông thường |
| D5 | Tư | Có | Có | Ngày hoạt động thông thường |
| D6 | Năm | Có | Có | Ngày hoạt động thông thường |
| D7 | Sáu | Có | Có | Ngày hoạt động thông thường |

| Nhận đủ điều kiện | Ngày hiệu lực | Ngày dịch vụ 1 | Ngày dịch vụ 2 | Hạn giao |
| --- | --- | --- | --- | --- |
| D0 15:55:00 | D0 | D4 | D5 | D5 18:00:00 |
| D0 16:00:00 | D0 | D4 | D5 | D5 18:00:00 |
| D0 16:00:01 | D4 | D5 | D6 | D6 18:00:00 |
| D1 10:00:00, có nhận giữ nhưng ngoài lịch hiệu lực | D4 | D5 | D6 | D6 18:00:00 |
| D4 09:00:00 | D4 | D5 | D6 | D6 18:00:00 |

Ngày D0 có trong lịch đếm không có nghĩa D0 được đếm cho các kiện có ngày hiệu lực D0. Bởi `S2-v1` loại ngày hiệu lực, hai ngày được đếm là D4 và D5. Không dùng phép cộng 48 giờ; cũng không cộng ba ngày nghỉ thêm một lần nữa sau khi phép đếm đã bỏ chúng.

Hệ thống cần xuất được lời giải: “Ngày hiệu lực D0; bỏ D1, D2 theo tuần và D3 theo ngoại lệ lịch; ngày thứ nhất D4; ngày thứ hai D5; hạn 18:00 tại đích”. Một kết quả chỉ có ngày D5 nhưng không giải thích được các bước sẽ khó giải quyết tranh chấp hoặc sửa lỗi cấu hình.

## 5. Thời điểm phát sinh, thời điểm tiếp nhận dữ liệu và độ tin cậy

Nhân viên giao ngoài vùng phủ sóng có thể hoàn tất giao lúc 17:50 và tải bằng chứng lên sáng hôm sau. Một trung tâm cũng có thể nhận bản quét “đã nhận hàng” sau khi hệ thống đã ghi nhận kiện đang ở điểm tiếp theo. Vì vậy, ít nhất cần phân biệt:

| Dữ kiện thời gian | Ý nghĩa | Không được dùng thay cho |
| --- | --- | --- |
| Thời điểm sự việc phát sinh | Khi nhận kiện, thử giao hoặc giao thực tế xảy ra | Không mặc định đáng tin chỉ vì thiết bị tự khai |
| Thời điểm máy chủ tiếp nhận | Khi bản tin được dịch vụ nhận | Không mặc định là lúc khách thực nhận |
| Thời điểm xác minh | Khi bằng chứng đủ căn cứ được người hoặc quy trình chấp nhận | Không mặc định là lúc sự kiện vận hành xảy ra |
| Ngày hiệu lực tính hạn | Ngày nhãn nghiệp vụ sau khi áp giờ chốt và lịch | Không phải thao tác viết lại thời điểm nhận thực tế |
| Mốc chốt báo cáo | Báo cáo sử dụng dữ liệu được biết đến lúc nào | Không phải sửa lịch sử vì có bản tin đến sau |

Các chuẩn dữ liệu sự kiện như GS1 EPCIS phân biệt thời điểm sự kiện, thông tin múi giờ và thời điểm ghi nhận ở kho dữ liệu. Có thể tham khảo [mô hình ObjectEvent của GS1](https://ref.gs1.org/epcis/ObjectEvent) khi thống nhất các trường thời gian; việc chọn mốc nào quyết định SLA vẫn thuộc đặc tả dịch vụ, không do chuẩn này tự quyết định.

Bản tin đến sau hạn không bị kết luận trễ chỉ vì đến sau. Nhưng cũng không được chấp nhận mọi giờ khai báo trước hạn để tự chuyển thành đúng hạn. Bộ quy tắc cần yêu cầu định danh sự kiện, kiện, lần giao, người thực hiện, chứng từ và căn cứ thời gian phù hợp. Đồng hồ thiết bị sai, ảnh thiếu phạm vi hoặc giờ xảy ra bất khả thi phải mở hồ sơ xác minh.

Với bản tin trùng, giữ dấu vết nhận lại nhưng không tạo thêm lần giao, POD, khoản thu hoặc dòng đánh giá. Với bản tin sai thứ tự, kiểm tra quan hệ sự kiện để bổ sung lịch sử; không để một bản tin “đang giao” cũ kéo kiện từ “đã giao có bằng chứng” về “đang giao”. Nếu dữ kiện xung đột, chuyển kiểm tra có chủ thể thay vì tự chọn bản đến sau.

Dữ liệu trao đổi phải biểu diễn được ngày, giờ và độ lệch UTC, không chỉ chuỗi “17:50”. [RFC 3339](https://www.rfc-editor.org/rfc/rfc3339) là một nguồn cho dạng timestamp đầy đủ. Để tính lịch lặp trong một địa bàn, đặc tả còn cần định danh múi giờ và quy tắc lịch; một độ lệch UTC đơn lẻ không đại diện cho toàn bộ quy tắc thời gian của mọi ngày ở mọi nước.

## 6. Sản phẩm mẫu: ba kiện, hai hạn giao và một lần đồng bộ muộn

### 6.1. Dữ kiện và chính sách đã chốt

Đơn `DH-T01`, vận đơn `VD-T01` có ba kiện. Các kiện dùng `S2-v1` và lịch D0–D7 ở mục 4; tất cả thời điểm dưới đây cùng UTC+07:00.

| Kiện | Tiếp nhận thực tế đủ điều kiện | COD phân bổ được chủ hàng chấp nhận | Ngày hiệu lực | Hạn giao thành công |
| --- | --- | ---: | --- | --- |
| `K-A` | D0 15:55 | 300.000 đồng | D0 | D5 18:00 |
| `K-B` | D0 15:55 | 200.000 đồng | D0 | D5 18:00 |
| `K-C` | D0 16:05 | 100.000 đồng | D4 | D6 18:00 |
| Tổng | Không dùng một mốc nhận chung thay cho ba kiện | 600.000 đồng | Theo từng kiện | Không có một hạn duy nhất để gán mù |

Dịch vụ cho phép giao tách theo kiện và thu đúng COD của phần được nhận. Không có phí trong COD. Giao không thành công do người nhận vắng **không tự dừng đồng hồ và không tự được loại trừ**; nếu có yêu cầu xem xét, phải có hồ sơ và quyết định riêng. Trong tình huống này không có quyết định loại trừ nào được phê duyệt.

`K-C` được bên nhận chấp nhận lúc 16:05 là sự thật vận hành. Dời ngày hiệu lực sang D4 không thay đổi bên đang giữ kiện từ D0 và không cho phép coi thời gian D0–D4 là “chưa ai nhận”.

### 6.2. Nhật ký phát sinh và việc hệ thống biết đến

| Mã sự kiện | Thời điểm phát sinh | Thời điểm hệ thống nhận | Phạm vi, bằng chứng và kết quả |
| --- | --- | --- | --- |
| `NH-AB` | D0 15:55 | D0 15:56 | Bên nhận xác nhận `K-A`, `K-B`; đủ căn cứ ngày hiệu lực D0 |
| `NH-C` | D0 16:05 | D0 16:06 | Xác nhận `K-C` thực nhận; ngày hiệu lực D4 do sau giờ chốt |
| `G-A-01` | D5 17:50 | D6 08:10 | Giao `K-A`, lần `LG-A-01`, POD hợp lệ, thực thu 300.000; thiết bị trước đó mất mạng |
| `T-B-01` | D5 17:58 | D5 17:59 | Lần `LG-B-01` của `K-B` không giao được vì người nhận vắng; chưa thu tiền |
| `G-B-02` | D6 10:00 | D6 10:02 | Lần mới `LG-B-02` giao `K-B`, POD hợp lệ, thực thu 200.000 |
| Gửi lại `G-A-01` | Vẫn D5 17:50 | D6 10:05 | Cùng định danh sự kiện và bằng chứng; không có lần giao hay khoản thu mới |
| Bản tin cũ `X-A` | D5 16:20 | D6 10:07 | Thông tin phân công trước khi giao A; lưu lịch sử, không hạ kết quả giao |
| `G-C-01` | D6 17:30 | D6 17:32 | Giao `K-C`, lần `LG-C-01`, POD hợp lệ, thực thu 100.000 |
| `NOP-01` | D7 09:00 | D7 09:01 | Bên nhận tiền xác nhận thực nhận 590.000 theo bảng kê nộp ba khoản thu |

Tại mốc chốt D5 18:15, hệ thống chưa nhận `G-A-01`. Báo cáo lúc đó phải thể hiện A **chưa có bằng chứng giao được tiếp nhận; quá hạn cần xác minh**, B có một lần thử thất bại và chưa giao thành công, C còn trong hạn. Không khẳng định A chắc chắn giao trễ hoặc chắc chắn đúng hạn khi chưa có căn cứ.

Sau khi `G-A-01` được nhận và xác minh, kết quả theo thời điểm phát sinh của A là giao đúng hạn. Hồ sơ báo cáo cũ vẫn được giữ; một lần tính hiệu chỉnh tham chiếu sự kiện đến muộn giải thích vì sao số liệu thay đổi. Nếu dữ liệu thời gian của A chưa đáng tin, giữ cờ chờ xác minh thay vì áp ngay kết quả đúng hạn.

### 6.3. Hồ sơ đầu ra và đối chiếu cuối tình huống

| Kiện | Hạn gốc | Kết quả giao hiệu lực | Đánh giá giao thành công theo hạn gốc | Hồ sơ cần giữ |
| --- | --- | --- | --- | --- |
| `K-A` | D5 18:00 | D5 17:50 | Đúng hạn sau xác minh | POD, căn cứ thời gian, bản tin nhận muộn và lần tính hiệu chỉnh |
| `K-B` | D5 18:00 | D6 10:00 | Trễ hạn | Lần thử D5 thất bại, lần giao thành công D6, không có quyết định loại trừ |
| `K-C` | D6 18:00 | D6 17:30 | Đúng hạn | Sự kiện nhận 16:05, vết chọn ngày hiệu lực D4, POD |
| `VD-T01` | Bảo toàn hai hạn theo kiện | Giao đủ tại D6 17:30 | Không đạt điều kiện “mọi kiện đúng hạn” | Kết quả hỗn hợp, không lấy C làm căn cứ xóa trễ của B |

Nếu chỉ xét ba kiện đã giao, đủ bằng chứng và đều thuộc phạm vi chỉ tiêu này, kết quả là **2/3 kiện giao đúng hạn**. Đây không phải tỷ lệ trên số lần giao, cũng không phải tỷ lệ trên số bản tin. Muốn công bố chỉ tiêu cấp vận đơn cần quy tắc tổng hợp riêng; ví dụ “mọi kiện bắt buộc đều đúng hạn” cho kết quả vận đơn không đạt.

Đối chiếu COD thực thu là 300.000 + 200.000 + 100.000 = **600.000 đồng**. Bảng kê nộp xác nhận **590.000 đồng**, nên mở chênh lệch **10.000 đồng** cho đúng bên có nghĩa vụ bàn giao tiền; chưa có căn cứ coi đó là phí hoặc kết luận hành vi sai phạm. Không sửa hạn giao hay POD để làm khớp số tiền.

Tại thời điểm `K-C` chưa giao, 100.000 đồng của C còn là khoản dự kiến phải thu theo điều kiện giao, không phải tiền đã thu bị thiếu nộp. Thời hạn giao, số tiền phải thu, số tiền đã thu và số tiền thực nộp cần liên kết nhưng được đánh giá theo bằng chứng riêng.

### 6.4. Vì sao chọn thiết kế này?

1. **Tính theo kiện giữ đúng sự thật nhận hàng:** hai kiện trước giờ chốt và một kiện sau giờ chốt không bị kéo về một ngày hiệu lực chỉ vì chung vận đơn.
2. **Đóng băng phiên bản lịch làm hạn có thể giải thích:** người vận hành chỉ ra được D3 bị bỏ qua vì điều kiện nào đã được chấp nhận, không do một lịch vừa sửa hôm nay.
3. **Tách sự việc và dữ liệu nhận muộn tránh oan sai:** A không bị tính trễ chỉ vì thiết bị mất mạng, nhưng kết quả chỉ đổi sau khi bằng chứng được xác minh.
4. **Tách lần thử với kết quả giao ngăn đánh tráo chỉ tiêu:** B có hoạt động trước hạn nhưng chưa hoàn thành lời hẹn giao thành công.
5. **Tách đối soát tiền tránh sửa sai dòng nghiệp vụ:** khoản thiếu nộp không làm giao hàng thành chưa giao, và giao đúng hạn không tự đóng hồ sơ COD.

Nhánh biên cần thử thêm là POD A khai giờ D5 17:50 nhưng không xác định được múi giờ hoặc đồng hồ thiết bị có sai lệch chưa được giải thích. Khi đó chưa đủ căn cứ so với D5 18:00. Hệ thống giữ dữ liệu gốc, tạo yêu cầu xác minh và thể hiện kết quả chưa chốt, không làm tròn hoặc chọn giờ có lợi để mặc định đạt.

## 7. Thay đổi lịch, đổi dịch vụ và ngoại lệ không được xóa cam kết gốc

Lịch vận hành có thể thay đổi sau khi đã nhận hàng: cơ sở đóng đột xuất, điều chỉnh ngày nghỉ, đổi giờ chốt hoặc mở dịch vụ thứ Bảy. Người phân tích phải tách ba câu hỏi:

- Từ lúc nào cấu hình mới áp dụng cho **đơn được chấp nhận mới**?
- Hàng đang đi có thay đổi kế hoạch/ETA như thế nào?
- Có căn cứ nào cho phép thay cam kết đã chấp nhận của hàng đang đi, và ai được phê duyệt?

Một bản cập nhật lịch không được âm thầm tính lại tất cả hạn cũ. Lưu bản cam kết gốc, cấu hình tính, hạn mới nếu được duyệt, lý do, người hoặc cơ chế phê duyệt, thời điểm hiệu lực và bằng chứng thông báo/chấp nhận theo chính sách. Nếu không có quyền đổi hạn, chỉ cập nhật dự kiến cùng cảnh báo nguy cơ.

Khi người nhận đổi địa chỉ, cần xác minh vùng phục vụ và dịch vụ mới. Bài toán có thể trở thành tái hẹn theo thỏa thuận hoặc mở một chặng dịch vụ mới; không tự coi mọi thay đổi địa chỉ đều được cộng thêm N ngày. Phần đã giao giữ nguyên kết quả, phần chưa giao được xác định lại đúng phạm vi; không tạo nghĩa vụ COD mới cho phần hàng đã thu.

Đối với lý do khách vắng, địa chỉ không liên lạc được hoặc thời tiết, phải phân biệt **lý do vận hành được ghi nhận** với **quyết định miễn/loại trừ chỉ tiêu**. Một mã lý do không phải giấy phép tự dừng đồng hồ. Nếu có cơ chế tạm dừng, đặc tả cần nêu điểm bắt đầu/kết thúc, nguồn bằng chứng, phạm vi áp dụng, cách đếm qua ngày nghỉ và quyền duyệt. Không vừa dời hạn vừa loại cùng khoảng thời gian một lần nữa.

Báo cáo nên giữ tối thiểu: kết quả theo hạn gốc, tình trạng xác minh, quyết định loại trừ nếu có và kết quả theo quy tắc điều chỉnh được phép. Nhờ vậy có thể giải thích khác biệt giữa chất lượng thực hiện, nguyên nhân ngoại lệ và cách tính chỉ tiêu đã thỏa thuận.

## 8. Bộ quy tắc nghiệm thu nghiệp vụ mẫu

Các quy tắc sau dùng cấu hình `S2-v1` và lịch D0–D7, không dùng cho dịch vụ khác khi chưa thay cấu hình phù hợp.

| Mã | Điều kiện / sự kiện kiểm thử | Kết quả phải đạt |
| --- | --- | --- |
| TG-01 | Tạo đơn D0 10:00, chưa có xác nhận nhận kiện | Chưa tính hạn dựa trên tiếp nhận; có thể hiển thị dự kiến có điều kiện, không giả sự kiện nhận |
| TG-02 | Nhận đủ điều kiện D0 16:00:00 | Ngày hiệu lực D0, hạn D5 18:00:00 |
| TG-03 | Nhận đủ điều kiện D0 16:00:01 | Ngày hiệu lực D4, hạn D6 18:00:00; thời điểm nhận thật vẫn D0 |
| TG-04 | Nhận giữ D1 và được phép nhận ngoài kỳ | Bên nhận giữ được ghi từ D1; ngày hiệu lực D4 theo cấu hình |
| TG-05 | D3 bị loại khỏi lịch trước khi chấp nhận cam kết | Phép đếm bỏ D3 đúng một lần và lưu lý do trong vết tính |
| TG-06 | Một vận đơn có kiện trước chốt và kiện sau chốt | Hạn từng kiện được lưu riêng; không kéo tất cả về hạn thuận lợi hơn |
| TG-07 | POD hợp lệ phát sinh đúng D5 18:00:00 với hạn cùng mốc | Đạt do cấu hình bao gồm hạn; một giây sau là trễ, không cắt bỏ giây |
| TG-08 | Bằng chứng giao xảy ra trước hạn, nhận sau hạn | Chờ xác minh khi thiếu căn cứ; sau khi đủ thì tính theo sự việc, giữ lần tính hiệu chỉnh |
| TG-09 | Gửi lại cùng sự kiện giao và khoản thu | Không tạo lần giao, khoản thu hay mẫu số SLA mới |
| TG-10 | Lần thử trước hạn thất bại, giao thành công sau hạn | Chỉ tiêu giao thành công là trễ theo hạn gốc nếu không có điều chỉnh hợp lệ |
| TG-11 | Lịch mới sửa D3 thành ngày hoạt động sau khi hàng đã nhận | Cam kết gốc không tự đổi; cần quyết định áp dụng riêng có dấu vết nếu chính sách cho phép |
| TG-12 | Đã giao đủ, tiền nộp ít hơn tiền thu 10.000 đồng | Giữ kết quả thời gian giao; mở sai lệch COD đúng phạm vi |

Có thể viết tiêu chí TG-08 theo dạng Given–When–Then: **Cho** kiện có hạn D5 18:00 và báo cáo chốt D5 18:15 chưa có POD; **khi** đến D6 hệ thống nhận bằng chứng giao D5 17:50 và xác minh đạt; **thì** kết quả hiệu chỉnh của kiện là đúng hạn, có tham chiếu báo cáo và căn cứ sửa; không xóa dấu vết rằng báo cáo ban đầu thiếu dữ liệu.

Trong dữ liệu nghiệm thu phải có ít nhất cặp ngay trước/đúng/ngay sau ranh giới, một ngày nghỉ tuần, một ngoại lệ lịch, một sự kiện nhận muộn và một vận đơn nhiều kiện. Chỉ thử trường hợp thứ Hai nhận, thứ Tư giao sẽ bỏ sót phần dễ tranh chấp nhất của quy tắc.

## Lỗi thường gặp và cách sửa

| Mô tả hoặc cách xử lý sai | Hệ quả vận hành | Cách làm rõ hoặc sửa |
| --- | --- | --- |
| “Hai ngày làm việc” nhưng không có lịch và cách đếm ngày gốc | Kho, chăm sóc khách và báo cáo cho ba hạn khác nhau | Ghi mốc gốc, ngày hiệu lực, lịch, quy tắc đếm và giờ cuối |
| Cộng 48 giờ vào lúc tạo đơn | Cam kết chạy cả khi chưa nhận hàng hoặc chạy xuyên kỳ nghỉ trái điều kiện | Chỉ dùng sự kiện đã chốt và liệt kê ngày hợp lệ |
| Dùng một giờ chốt cho lấy hàng, xuất chuyến và giao cuối | Báo kịp chuyến hoặc kịp giao dù chỉ kịp tạo yêu cầu | Đặt tên và phạm vi cho từng ranh giới |
| Thấy quét sau cùng rồi dùng thời điểm máy chủ nhận | Đồng bộ muộn bị tính thành giao muộn; bản tin cũ làm lùi trạng thái | Lưu hai thời điểm và xác minh bằng chứng đúng quan hệ |
| Dùng ngày nhận đầu tiên hoặc cuối cùng cho mọi kiện | Một phần hàng bị hứa sớm vô căn cứ hoặc được kéo hạn che trễ | Áp cấp đối tượng đã thỏa thuận; tổng hợp minh bạch |
| Khách vắng là tự tạm dừng hoặc tự loại khỏi mẫu số | Chỉ tiêu không còn thể hiện điều kiện đã cam kết | Lưu lý do và quyết định loại trừ riêng, không tự suy quyền |
| Đổi lịch hôm nay rồi tính lại báo cáo tháng trước | Không tái hiện được cam kết mà khách đã nhận | Khóa phiên bản cấu hình và giữ lịch sử lần tính |
| Giao đúng hạn nên đóng luôn tiền thu hộ | Che khuất thiếu nộp hoặc khoản chuyển trả chưa hoàn tất | Theo dõi hạn và bằng chứng của dòng tiền riêng |

Một lỗi tinh vi khác là làm tròn xuống phút trước khi so ranh giới. Nếu cấu hình nhận chính xác đến giây, 16:00:45 không được cắt thành 16:00 rồi nhận vào kỳ trước. Khi nguồn dữ liệu chỉ có độ chính xác phút, phải chốt quy tắc xử lý độ bất định thay vì giả thêm số giây bằng không để có vẻ chính xác.

## Bài thực hành

Bốn bài dưới đây độc lập. Không cộng khoản thu, kiện hoặc kết quả của bài này sang bài khác. D0–D7 và cấu hình `S2-v1` dùng đúng dữ kiện ở mục 4; mọi thời điểm trong đề đều cùng UTC+07:00.

1. **Tính hạn và giải thích qua cuối tuần.** Dùng đúng `S2-v1` và lịch D0–D7. Có bốn kiện P, Q, R, S được nhận đủ điều kiện lần lượt D0 15:59:59, D0 16:00:00, D0 16:00:01 và D4 08:30:00. Không có thay đổi lịch hoặc ngoại lệ loại trừ. Lập bảng bốn dòng gồm thời điểm nhận thật, ngày hiệu lực, hai ngày được đếm và hạn đầy đủ. Giải thích vì sao ngày nhận thật của R không đổi dù ngày hiệu lực được dời.

2. **Đọc lại báo cáo khi POD đến muộn.** Kiện M có hạn D5 18:00. Tại mốc chốt D5 18:30 chưa có POD. D6 09:00 nhận sự kiện giao `GM-1` khai giờ D5 17:55, cùng mã kiện và lần `LGM-1`; chứng từ và thời gian được xác minh hợp lệ lúc D6 09:20. D6 09:25 nhận lại cùng `GM-1`. D6 09:30 nhận một bản tin “đang giao” thực sự phát sinh D5 16:00. COD đã thu một lần 250.000 đồng; chưa có chứng từ nộp tiền. Viết kết quả tại mốc chốt đầu, kết quả sau xác minh, danh sách hồ sơ hiệu chỉnh cần giữ và tác động của hai bản tin đến sau. Nêu trạng thái COD có thể kết luận, không tự bịa số đã nộp.

3. **Thiết kế thay đổi dịch vụ mà không che khuất hạn gốc.** Hai kiện U và V thuộc một vận đơn, đều có hạn gốc D5 18:00. U giao đúng D5 17:00. V chưa giao. D5 17:10 người nhận đề nghị đổi địa chỉ V; bộ phận vận hành dự kiến giao D6 15:00. D5 17:30 một nhân viên sửa lịch hiện hành để D3 thành ngày hoạt động, nhưng không có quyền sửa cam kết đã được chấp nhận. Chưa có bằng chứng người có thẩm quyền chấp thuận hạn mới của V. U có COD phân bổ 400.000 đồng đã thu; V có 200.000 đồng chưa thu. Tạo bảng theo từng kiện gồm hạn gốc, dự kiến, kết quả hoặc trạng thái chưa chốt, quyết định còn thiếu và tác động tiền. Đề xuất ba điều kiện nghiệm thu ngăn tự đổi hạn, tự chuyển kết quả của U sang V hoặc thu trùng khi đổi địa chỉ.

4. **Đặc tả hiệu chỉnh lịch có phạm vi và kiểm thử ranh giới.** Dịch vụ `S2-v1` được giữ nguyên cho các kiện đã nhận. Cấu hình mới `S2-v2` chỉ áp cho kiện được chấp nhận từ D4 12:00:00 trở đi; bản này đổi giờ chốt thành 15:00:00, vẫn bao gồm đúng ranh giới, không tính ngày hiệu lực và vẫn đếm hai ngày dịch vụ. Cả hai bản dùng lịch D0–D7 ở mục 4. X được chấp nhận D4 11:59:59 theo v1; Y được chấp nhận D4 15:00:00 theo v2; Z được chấp nhận D4 15:00:01 theo v2. Giả sử chỉ có Y đã giao hợp lệ D6 18:00:00, COD thu 120.000 đồng nhưng chưa có chứng từ nộp. Tại D6 18:10, X chưa có bằng chứng giao; Z chưa giao. Lập bảng phiên bản, ngày hiệu lực, hai ngày đếm, hạn và kết quả có thể kết luận cho từng kiện. Viết ba tiêu chí Given–When–Then kiểm việc chọn phiên bản, ranh giới giờ chốt và đánh giá kết quả; nêu riêng trạng thái COD của Y.

<details>
<summary>Đáp án gợi ý cho bốn bài thực hành</summary>

1. **Bảng hạn của P–S:**

   | Kiện | Nhận thực tế UTC+07:00 | Ngày hiệu lực | Hai ngày đếm | Hạn UTC+07:00 |
   | --- | --- | --- | --- | --- |
   | P | D0 15:59:59 | D0 | D4, D5 | D5 18:00:00 |
   | Q | D0 16:00:00 | D0 | D4, D5 | D5 18:00:00 |
   | R | D0 16:00:01 | D4 | D5, D6 | D6 18:00:00 |
   | S | D4 08:30:00 | D4 | D5, D6 | D6 18:00:00 |

   P và Q thuộc kỳ D0 vì giờ chốt bao gồm 16:00:00; D1–D3 không được đếm. R chuyển ngày hiệu lực đến D4 nhưng trách nhiệm nhận giữ vẫn bắt đầu theo sự thật D0. Chỉ dời dữ kiện tính lời hẹn, không viết lại lịch sử vật lý.

2. **Hai góc nhìn của M:** tại D5 18:30 ghi thiếu bằng chứng giao, đã qua hạn và cần xác minh; chưa kết luận thời điểm giao thực tế. Từ D6 09:20, kết quả đã xác minh là giao đúng hạn vì D5 17:55 trước D5 18:00. Giữ mốc chốt, phiên bản báo cáo ban đầu, bản tin và POD mới, căn cứ thời gian, người/quy trình xác minh và lần tính hiệu chỉnh. `GM-1` gửi lại không tăng số lần giao hoặc số tiền thu; bản “đang giao” cũ chỉ bổ sung lịch sử, không hạ trạng thái. COD mới có căn cứ đã thu 250.000 đồng; chưa đủ căn cứ xác nhận đã nộp hoặc xác định một số thiếu nộp cụ thể.

3. **Bảng giữ hạn gốc của U–V tại thông tin đề cho:**

   | Kiện | Hạn gốc | Dự kiến / kết quả | Quyết định còn thiếu | COD |
   | --- | --- | --- | --- | --- |
   | U | D5 18:00 | Đã giao D5 17:00, đúng hạn | Không có thay đổi của U cần duyệt | Đã thu 400.000 đồng; việc nộp đánh giá riêng |
   | V | D5 18:00 | Chưa giao; D6 15:00 chỉ là ETA | Xác minh địa chỉ/phạm vi mới và chấp thuận điều chỉnh nếu chính sách cho phép | 200.000 đồng chưa thu, không phải thiếu nộp |

   Ba tiêu chí: (a) khi lịch hiện hành đổi mà không có quyết định sửa cam kết, hạn gốc cả hai kiện giữ nguyên và việc đổi có dấu vết; (b) khi U có POD, chỉ U được chuyển kết quả, V vẫn mở theo bằng chứng riêng; (c) khi yêu cầu đổi địa chỉ V được ghi nhận, không tạo bản sao khoản thu U và không ghi 200.000 đồng thành đã thu. Chưa thể đánh giá kết quả cuối của V vì đề chưa cho thời điểm giao; sau hạn chỉ báo phần quá hạn chưa hoàn tất theo bằng chứng hiện có, không gán giờ giao giả.

4. **Bảng phiên bản và hạn:**

   | Kiện | Phiên bản | Ngày hiệu lực | Hai ngày đếm | Hạn UTC+07:00 | Kết luận tại D6 18:10 |
   | --- | --- | --- | --- | --- | --- |
   | X | v1 | D4 | D5, D6 | D6 18:00:00 | Quá hạn chưa có bằng chứng giao, cần xác minh |
   | Y | v2 | D4 | D5, D6 | D6 18:00:00 | Giao đúng hạn tại chính ranh giới |
   | Z | v2 | D5 | D6, D7 | D7 18:00:00 | Chưa giao nhưng vẫn trong hạn |

   X được chấp nhận trước mốc áp dụng v2 nên không chuyển cấu hình khi đồng hồ chạy. Y ở đúng 15:00:00 còn trong kỳ D4; Z sau chốt nên ngày hiệu lực là D5. Ba tiêu chí Given–When–Then: **Cho** X đã chốt v1, **khi** v2 có hiệu lực, **thì** X giữ phiên bản và vết tính v1; **cho** giờ chốt v2 bao gồm 15:00:00, **khi** nhận Y lúc 15:00:00 và Z lúc 15:00:01, **thì** ngày hiệu lực lần lượt D4 và D5; **cho** hạn Y là D6 18:00:00 và POD hợp lệ cùng mốc, **khi** đánh giá, **thì** Y đạt, còn X thiếu bằng chứng không được suy đạt từ Y. COD Y chỉ xác nhận đã thu 120.000 đồng; chưa có căn cứ để đóng nộp tiền hoặc tính một khoản thiếu nộp xác định.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một kiện được nhận giữ sau giờ chốt vẫn phải ghi trách nhiệm giữ từ thời điểm nhận thật?
2. Kho mở vào thứ Bảy có đủ để kết luận thứ Bảy được đếm vào cam kết giao cuối không? Cần kiểm dữ kiện nào?
3. Điểm khác nhau giữa “giao thành công trong hai ngày dịch vụ” và “thử giao lần đầu trong hai ngày dịch vụ” là gì?
4. Vì sao ETA mới không được tự thay hạn gốc? Nếu có quyền điều chỉnh, tối thiểu cần giữ dấu vết nào?
5. Một POD khai giờ trước hạn nhưng thiếu múi giờ và có cảnh báo lệch đồng hồ có được tự kết luận đúng hạn không?
6. Tại sao nhận lại sự kiện giao không tăng mẫu số SLA, số lần giao hoặc tiền thực thu; và tại sao giao đúng hạn chưa đủ để chốt COD?

<details>
<summary>Đáp án gợi ý cho sáu câu hỏi tự kiểm tra</summary>

1. Trách nhiệm giữ hàng mô tả thực tế đã nhận, còn ngày hiệu lực chỉ phục vụ quy tắc tính cam kết. Dời cả thời điểm nhận thật sẽ tạo khoảng trống không có người chịu trách nhiệm và làm sai truy vết bàn giao.
2. Không. Phải tra phiên bản điều kiện dịch vụ và lịch được chọn để đếm cam kết của đúng tuyến/địa bàn. Lịch kho mở phục vụ vận hành không tự trở thành lịch SLA giao cuối.
3. Chỉ tiêu đầu cần bằng chứng người nhận đã nhận đúng phạm vi; chỉ tiêu sau cần một lần thử đủ điều kiện đã định nghĩa. Thử thất bại trước hạn có thể đạt chỉ tiêu thử đầu nhưng chưa đạt giao thành công, nên không được thay tên chỉ tiêu để che trễ.
4. ETA là dự báo thay đổi theo tình hình, không phải quyết định sửa cam kết đã chấp nhận. Điều chỉnh hợp lệ phải giữ bản gốc, bản mới, đối tượng/phạm vi, lý do, thẩm quyền, thời điểm hiệu lực, cấu hình tính và căn cứ thông báo hoặc chấp thuận theo chính sách; như vậy báo cáo vẫn tái hiện được lời hẹn ban đầu.
5. Không. Chưa thể so hai thời điểm có độ tin cậy và múi giờ không xác định. Giữ dữ liệu gốc và trạng thái chờ xác minh, thu căn cứ thời gian; chỉ hiệu chỉnh sau khi đủ bằng chứng, không làm tròn hay tự đặt múi giờ có lợi.
6. Bản gửi lại không phải sự việc mới; dùng định danh sự kiện và phạm vi để không nhân đôi kết quả. SLA giao hàng đánh giá mốc giao, còn COD phải đối chiếu khoản đã thu với xác nhận nộp/chuyển trả riêng; giao đúng hạn không tạo ra chứng từ tiền còn thiếu.

</details>

## Checklist nghiệm thu

- [ ] Mỗi cam kết chỉ rõ cấp đối tượng, loại kết quả được đo và bằng chứng đủ để đóng đồng hồ.
- [ ] Sự kiện nhận giữ thực tế được giữ nguyên dù ngày hiệu lực chuyển qua kỳ khác.
- [ ] Giờ chốt ghi đúng nơi áp dụng, múi giờ, độ chính xác và toán tử bao gồm hoặc loại trừ ranh giới.
- [ ] Lịch bắt đầu và lịch đếm có mã/phiên bản; ngày nghỉ tuần và ngoại lệ ngày cụ thể được giải thích.
- [ ] Vết tính liệt kê ngày hiệu lực, từng ngày được đếm và hạn đầy đủ; không cộng ngày nghỉ hai lần.
- [ ] Ca ngay trước, đúng và ngay sau giờ chốt/hạn cuối cho kết quả đúng quy tắc đã chấp nhận.
- [ ] Vận đơn nhiều kiện giữ hạn và bằng chứng riêng của từng kiện, quy tắc tổng hợp không xóa kết quả hỗn hợp.
- [ ] POD đến muộn hoặc thiếu độ tin cậy có hồ sơ xác minh và lần tính hiệu chỉnh, không xóa báo cáo cũ.
- [ ] Bản tin trùng hoặc sai thứ tự không tạo thêm lần giao, khoản thu, mẫu số SLA hoặc làm lùi kết quả có căn cứ.
- [ ] Thay đổi ETA, lịch hoặc địa chỉ không tự sửa hạn gốc; mọi điều chỉnh có phạm vi, thẩm quyền và dấu vết.
- [ ] Lý do thất bại được tách khỏi quyết định tạm dừng/loại trừ; không áp hai cơ chế cho cùng khoảng thời gian hai lần.
- [ ] Kết quả hạn giao, tiền dự kiến, tiền đã thu và tiền thực nộp được đánh giá riêng theo bằng chứng tương ứng.

## Ghi nhớ khi chốt cam kết với vận hành

Một hạn có thể sử dụng được phải trả lời đầy đủ: **đối tượng nào, dịch vụ phiên bản nào, sự kiện mở nào, giờ chốt nào, lịch nào, cách đếm nào, hạn tại múi giờ nào và bằng chứng kết thúc nào**. Kết quả cần giải thích được qua từng ngày, không chỉ hiện một con số.

Giữ sự thật vận hành và quyết định đánh giá ở hai lớp có liên kết. Nhận hàng sau chốt vẫn là đã nhận hàng; dữ liệu đến sau không mặc nhiên là giao sau; một lần thử không thành công không trở thành giao thành công. Khi sửa lịch hoặc xem xét ngoại lệ, bảo toàn lời hẹn ban đầu cùng căn cứ thay đổi. Khi giao đủ hàng, tiếp tục theo dõi COD theo bằng chứng riêng cho đến khi phần việc tài chính thực sự được đối chiếu.

## Tài liệu tham khảo

- [UPS Việt Nam — Holiday Shipping Schedule](https://www.ups.com/vn/en/support/shipping-support/shipping-services/holiday-shipping-schedule): tham khảo cách nhà vận chuyển công bố lịch hoạt động và ảnh hưởng của ngày nghỉ đối với dịch vụ; phải tra đúng dịch vụ và thời kỳ khi dùng thực tế, không dùng thay lịch giả định D0–D7 của bài.
- [GS1 — EPCIS and CBV Linked Data Model, ObjectEvent](https://ref.gs1.org/epcis/ObjectEvent): đối chiếu các khái niệm thời điểm sự kiện, múi giờ và thời điểm ghi nhận khi phân tích dữ liệu quét; chuẩn dữ liệu này không tự định nghĩa cách tính ngày làm việc hoặc quyền loại trừ SLA.
- [RFC Editor — RFC 3339, Date and Time on the Internet: Timestamps](https://www.rfc-editor.org/rfc/rfc3339): tra cứu biểu diễn ngày giờ và độ lệch UTC khi trao đổi mốc tiếp nhận, giao hàng và hạn; quy tắc lịch dịch vụ, giờ chốt và phạm vi bằng chứng vẫn phải được đặc tả riêng.
