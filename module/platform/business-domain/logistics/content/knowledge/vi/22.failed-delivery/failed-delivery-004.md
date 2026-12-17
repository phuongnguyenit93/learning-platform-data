# Hẹn lại thời gian giao và xác định bên xác nhận lịch mới

> **Trọng tâm bài học:** Hẹn lại sau giao thất bại hoặc giao một phần phải xác định đúng phần hàng còn lại, người có quyền đồng ý nhận và bên cam kết năng lực phục vụ. **Nguyên tắc cốt lõi:** Chỉ chốt đúng phiên bản lịch khi đủ cả hai căn cứ xác nhận; thay lịch không được làm sai lịch sử lần giao, bằng chứng giao hàng hay khoản COD đã thu.

## Mục tiêu học tập

1. Phân biệt lịch giao lại với đơn hàng, kiện hàng, vận đơn và lần giao để chọn đúng phạm vi chưa hoàn tất.
2. Lập ma trận quyền đề nghị, đồng ý nhận, xác nhận năng lực và ghi nhận chốt lịch cho các vai trò vận hành.
3. Thiết kế điều kiện chuyển từ đề xuất sang lịch đã chốt, gồm hiệu lực phản hồi, phiên bản và quyền xác nhận.
4. Xử lý lịch bị thay thế, yêu cầu ngoại tuyến, quét trùng và sự kiện sai thứ tự mà không phát sinh hai cam kết cho cùng kiện.
5. Kiểm chứng danh sách kiện và COD của lịch mới bằng nhật ký quét, bằng chứng giao hàng và bảng kê thu hộ; viết tiêu chí nghiệm thu cho các ngoại lệ.

## 1. Hẹn lại là một cam kết vận hành mới, không chỉ là sửa ngày giao

Sau một lần giao không thành công, câu hỏi “giao lại lúc nào?” thực chất gồm ba quyết định khác nhau:

- Người có quyền nhận hàng có đồng ý với khoảng thời gian mới không?
- Đơn vị vận chuyển có thể phục vụ đúng địa chỉ, đúng phạm vi hàng còn lại trong khoảng đó không?
- Ai được ghi nhận rằng hai phía đã thống nhất, bằng bằng chứng nào?

Nếu chỉ thêm ô “ngày giao lại” vào màn hình của nhân viên giao hàng, hệ thống dễ biến một lời đề nghị thành một lời hứa. Tài xế có thể ghi ngày mai vì thuận tuyến, trong khi người nhận mới nói “để tôi xem lại”; tổng đài có thể báo đã chốt nhưng kho chưa thể xuất kiện. Một lịch đúng phải nối được ý chí của người nhận với năng lực thực hiện của bên vận chuyển.

Bài học tập trung vào việc phân tích quy trình hẹn lại sau giao thất bại hoặc giao một phần đối với hàng hóa thông thường. Các mã, khung giờ, giới hạn và số tiền bên dưới là dữ liệu minh họa, không phải chính sách mặc định của mọi doanh nghiệp.

### 1.1. Phân biệt bốn đối tượng trước khi viết quy tắc

| Đối tượng | Ý nghĩa trong bài toán hẹn lại | Không được suy diễn |
|---|---|---|
| Đơn hàng | Giao dịch mua bán, có thể được tách thành nhiều phần giao | Một lịch mới cho một phần hàng không có nghĩa toàn bộ đơn hàng chưa được giao |
| Kiện hàng | Đơn vị vật lý được đóng gói, quét mã và bàn giao | Kiện đã giao có bằng chứng hợp lệ không tự trở lại danh sách giao lại |
| Vận đơn | Hồ sơ vận chuyển liên kết các kiện và thông tin giao nhận theo mô hình doanh nghiệp | Mã vận đơn không thay thế danh sách kiện cụ thể khi có giao một phần |
| Lần giao | Một lần thực hiện giao theo quy tắc đếm đã thống nhất, có kết quả và bằng chứng riêng | Chốt lịch, đổi ca hay gọi điện hẹn không tự tạo một lần giao thất bại |

Quan hệ giữa vận đơn và kiện khác nhau tùy hệ thống. BA phải xác định quan hệ đang dùng, thay vì mặc định mỗi đơn hàng chỉ có một vận đơn hoặc mỗi vận đơn chỉ có một kiện. Trong ví dụ xuyên suốt bài, một vận đơn có nhiều kiện và một lần đến địa chỉ có thể có kết quả khác nhau theo từng kiện.

Một **lịch giao lại** là hồ sơ cam kết phục vụ cho phạm vi hàng chưa hoàn tất, có khoảng thời gian, địa chỉ, phiên bản và căn cứ xác nhận. Lịch không phải bằng chứng kiện đã xuất kho, đã lên xe hay đã giao thành công.

### 1.2. Phân biệt mong muốn và lịch đã chốt

- **Mong muốn:** “Ngày mai tôi ở nhà sau 14 giờ.” Chưa đủ để hứa giao ngày mai.
- **Đề xuất:** Bên vận chuyển đưa ra “ngày mai, 14:00–16:00” cho các kiện còn lại, chờ người có quyền nhận đồng ý hoặc chờ kiểm tra năng lực.
- **Đã chốt:** Người có quyền đã đồng ý với đúng phiên bản đề xuất và vận hành đã xác nhận khả năng phục vụ, không còn điều kiện chặn theo chính sách.
- **Thông báo lịch:** Hệ thống gửi lại thông tin đã chốt. Việc gửi hoặc đọc thông báo không tự chứng minh người nhận đã đồng ý nếu trước đó chưa có hành vi đồng ý hợp lệ.

Không dùng một cờ `rescheduled = true` để thay thế cả bốn ý nghĩa trên.

## 2. Xác định ai xác nhận phần nào

### 2.1. Tách quyền đồng ý khỏi quyền nhập dữ liệu

Người thao tác trên phần mềm có thể không phải người ra quyết định. Tổng đài viên nhập lịch sau cuộc gọi nhưng người nhận mới là người đồng ý nhận hàng. Điều phối viên phê duyệt năng lực tuyến nhưng không thể đồng ý thay người nhận. Nhân viên giao hàng biết tình hình thực địa nhưng chỉ được chốt lịch nếu đã được phân quyền và có đủ xác nhận cần thiết.

Một mô hình dễ kiểm soát là tách ba vai trò:

1. **Bên đồng ý nhận hàng:** người nhận được chỉ định hoặc người thay thế có căn cứ ủy quyền phù hợp.
2. **Bên cam kết năng lực:** bộ phận điều phối, điểm phát hoặc cơ chế xác nhận năng lực đã được doanh nghiệp phê duyệt.
3. **Bên ghi nhận chốt lịch:** người hoặc hệ thống được phép chuyển hồ sơ lịch sang trạng thái đã chốt sau khi kiểm tra hai phần trên.

Một người có thể đảm nhận nhiều vai trò nếu quy trình cho phép, nhưng dữ liệu vẫn phải thể hiện từng căn cứ riêng. Việc nhân viên có quyền sửa màn hình không đồng nghĩa họ có quyền thay đổi mọi cam kết.

### 2.2. Ma trận trách nhiệm tham khảo

| Chủ thể | Có thể đề nghị lịch | Có thể đồng ý nhận trong khung giờ | Có thể cam kết năng lực giao | Trách nhiệm khi ghi nhận |
|---|---|---|---|---|
| Người nhận đã được xác minh theo chính sách | Có | Có, trong phạm vi hàng của mình | Không | Đồng ý đúng địa chỉ, khoảng thời gian và điều kiện nhận đã nêu |
| Người được nhận thay hợp lệ | Có | Có trong phạm vi ủy quyền | Không | Căn cứ nhận thay phải còn hiệu lực và phù hợp phạm vi |
| Người mua không phải người nhận | Có | Chỉ khi có quyền đại diện theo thỏa thuận | Không | Không suy quyền từ việc biết mã đơn hoặc đã trả tiền |
| Người gửi/chủ hàng | Có | Tùy hợp đồng và thẩm quyền đại diện | Không thay bên vận chuyển | Chỉ đạo giao lại phải tách khỏi đồng ý của người nhận và năng lực tuyến |
| Nhân viên giao hàng | Có | Không đồng ý thay người nhận | Chỉ trong phạm vi được ủy quyền | Ghi đúng điều đã trao đổi; không hứa vượt tuyến hoặc vượt thời gian được phép |
| Tổng đài/chăm sóc khách hàng | Có | Ghi nhận đồng ý có căn cứ, không tự tạo đồng ý | Tùy quyền được giao | Phân biệt “khách yêu cầu” và “đã chốt với khách” |
| Điều phối/điểm phát | Có | Không thay người nhận | Có trong phạm vi địa bàn và nguồn lực | Kiểm tra hàng, tuyến, thời gian và các chặn vận hành |
| Hệ thống tự phục vụ | Hiển thị các lựa chọn được phép | Ghi nhận thao tác của chủ thể đã xác minh | Chỉ với khung giờ đã được cấp năng lực | Kiểm tra lại điều kiện tại thời điểm chốt, không chỉ lúc hiển thị |

Đây là cấu trúc tham khảo để BA làm rõ quy trình của doanh nghiệp, không phải danh sách quyền bắt buộc cho mọi đơn vị vận chuyển.

### 2.3. Tình huống dễ xác nhận sai người

**Người đặt hàng khác người nhận.** Người đặt yêu cầu giao lúc 09:00 nhưng người nhận chỉ có mặt sau 15:00. Yêu cầu của người đặt là đầu vào cần xử lý, không tự biến thành lịch đã chốt. Nếu hợp đồng cho phép người đặt quyết định lịch, quy trình vẫn phải xử lý khả năng người nhận không thể nhận; không được ghi “người nhận đã đồng ý” khi thực tế chưa có.

**Bảo vệ hoặc lễ tân trả lời điện thoại.** Họ biết giờ làm việc của tòa nhà không có nghĩa họ có quyền nhận thay hoặc hẹn thay. BA phải nêu rõ điều kiện ủy quyền, giới hạn địa điểm và phạm vi nhận, thay vì coi mọi người nghe máy là người nhận hợp lệ.

**Tài xế nhờ đồng nghiệp giao thay.** Đây là thay đổi người thực hiện. Nếu ngày, khung giờ, địa chỉ và điều kiện phục vụ không đổi thì có thể chỉ cần điều chỉnh phân công và thông báo theo chính sách, không bắt khách xác nhận lại toàn bộ. Nếu việc đổi tuyến làm khung giờ thay đổi, phải tạo đề xuất lịch mới.

**Không liên lạc được.** Cuộc gọi nhỡ, tin nhắn đã gửi hoặc trạng thái đã xem không đủ để ghi đồng ý. Nếu hợp đồng có cơ chế giao theo lịch định kỳ đã được chấp thuận trước, cần lưu căn cứ áp dụng cơ chế đó; không đặt tên căn cứ này là “khách vừa xác nhận”.

### 2.4. Bằng chứng xác nhận tối thiểu

Hồ sơ cần trả lời được: ai đã đồng ý, đồng ý với nội dung nào, qua kênh nào, khi nào và do ai ghi nhận. Ví dụ bằng chứng có thể là tham chiếu cuộc gọi theo chính sách lưu trữ, xác nhận trên ứng dụng, phản hồi tin nhắn có liên kết với đề xuất, hoặc phiếu yêu cầu được kiểm tra thẩm quyền.

Không bắt buộc thu thập giấy tờ tùy thân hoặc bản ghi âm trong mọi trường hợp. BA cần chọn mức xác minh phù hợp chính sách, lưu tham chiếu và giới hạn truy cập; không sao chép dữ liệu cá nhân không cần thiết vào ghi chú lịch. Bằng chứng đồng ý hẹn lại cũng không thay thế bằng chứng giao hàng khi thực hiện lần giao sau.

## 3. Mô hình lịch độc lập với trạng thái kiện và lần giao

### 3.1. Các trạng thái lịch tham khảo

| Trạng thái lịch | Ý nghĩa | Có thể dùng để cam kết với người nhận? |
|---|---|---|
| `PROPOSED` — Đề xuất | Đã có phạm vi và thời gian dự kiến; còn thiếu ít nhất một điều kiện chốt | Không, phải thể hiện rõ đang chờ xác nhận |
| `CONFIRMED` — Đã chốt | Đủ căn cứ đồng ý, đủ năng lực, còn hiệu lực và không bị chặn | Có, trong phạm vi và mức cam kết đã nêu |
| `SUPERSEDED` — Được thay thế | Lịch cũ đã được thay bằng một lịch mới đã chốt | Không dùng để phát sinh tác vụ mới |
| `CANCELLED` — Đã hủy | Không tiếp tục thực hiện lịch này, có lý do và thẩm quyền hủy | Không |
| `EXPIRED` — Hết hiệu lực | Đề xuất quá hạn hoặc lịch không được thực hiện trong thời hạn áp dụng | Không; phải phân loại nguyên nhân tiếp theo |
| `CONSUMED` — Đã dùng cho lần giao | Lần giao tương ứng đã bắt đầu thực hiện theo điều kiện doanh nghiệp định nghĩa | Không dùng lại cho một lần giao mới |

`CONSUMED` không có nghĩa giao thành công. Một lần giao sử dụng lịch vẫn có thể giao một phần hoặc thất bại. Kết quả được ghi ở lần giao và từng kiện, không được suy từ trạng thái lịch.

Vòng đời minh họa:

```mermaid
flowchart TD
    P["PROPOSED: Đề xuất"] -->|Đúng người đồng ý, đủ năng lực, còn hiệu lực| C["CONFIRMED: Đã chốt"]
    P -->|Quá hạn phản hồi| E["EXPIRED: Hết hiệu lực"]
    P -->|Hủy đúng thẩm quyền| X["CANCELLED: Đã hủy"]
    C -->|Đạt điều kiện bắt đầu giao| U["CONSUMED: Đã dùng cho lần giao"]
    C -->|Không thực hiện đúng hạn áp dụng| E
    C -->|Hủy đúng thẩm quyền trước khi dùng| X
    C -->|Lịch mới đủ điều kiện và được chốt| S["SUPERSEDED: Được thay thế"]
```

Nếu lịch cũ đã được dùng để bắt đầu giao, lịch đề nghị sau đó thuộc lần giao tiếp theo. Không sửa lịch đã dùng để làm cho lịch sử trông như lần giao cũ đã được hẹn từ đầu ở một thời điểm khác.

### 3.2. Khi thay lịch đã chốt

Giả sử lịch A đã chốt 09:00–11:00. Khách yêu cầu đổi sang 14:00–16:00 nhưng điều phối chưa duyệt. Lịch B mới là đề xuất; không được báo B đã chốt.

Tuy nhiên, cũng không được giữ A như một chỉ dẫn chắc chắn nếu khách nói rõ họ không còn nhận được lúc 09:00–11:00. Có hai tình huống khác nhau:

- **Khách chỉ hỏi có thể đổi không, vẫn nhận được lịch A:** có thể giữ A đang hiệu lực trong khi chờ B, nếu đã thông báo rõ cho khách và người thực hiện.
- **Khách rút khả năng nhận theo A:** phải ghi việc rút đồng ý và tạm ngăn xuất giao theo A trong lúc xử lý. A được hủy theo thẩm quyền hoặc chuyển vào luồng xử lý xung đột; không âm thầm tiếp tục giao chỉ vì B chưa được chốt.

Khi B được chốt, việc kích hoạt B, vô hiệu hóa chỉ dẫn theo A và cập nhật phân công phải có hiệu lực nhất quán. Mỗi kiện không được có hai lịch đã chốt còn hiệu lực cho cùng một nhu cầu giao lại. Có thể có nhiều đề xuất đang xem xét, nhưng chỉ một cam kết thực hiện có hiệu lực cho mỗi kiện trong phạm vi đó.

### 3.3. Ba trục trạng thái không được nhập làm một

| Sự kiện | Lịch | Kiện | Lần giao |
|---|---|---|---|
| Khách đề nghị sáng mai | Tạo đề xuất | Giữ trạng thái thực tế hiện tại | Chưa tạo thêm kết quả giao |
| Điều phối chốt lịch mới | Đã chốt | Chưa được coi đã lên xe | Có thể tạo kế hoạch, chưa coi đã thực hiện |
| Quét xuất giao đúng kế hoạch | Lịch được dùng khi đạt điều kiện bắt đầu giao | Chuyển trạng thái theo quét và bàn giao hợp lệ | Bắt đầu lần giao thực hiện |
| Giao một phần | Không sửa thành “giao thành công toàn bộ” | Cập nhật riêng từng kiện theo bằng chứng | Kết quả một phần |
| Hẹn lại phần chưa giao | Lịch mới chỉ chứa phần còn lại | Kiện đã giao vẫn hoàn tất | Không xóa lần giao một phần trước đó |

Nếu hệ thống tạo trước bản ghi lần giao để chuẩn bị tuyến, cần phân biệt `PLANNED` với lần giao đã thực sự diễn ra. BA phải thống nhất sự kiện làm tăng bộ đếm số lần giao. Không mặc định mọi bản ghi kế hoạch, mọi lần gọi điện hay mọi lần đổi lịch đều tính là một lần giao.

## 4. Luồng nghiệp vụ và các điểm cần quyết định

### 4.1. Từ kết quả thất bại đến đề xuất lịch mới

**Bước 1 — Chốt kết quả lần giao trước bằng dữ liệu đủ tin cậy.** Xác định vận đơn, các kiện liên quan, kết quả từng kiện, lý do chưa giao được và vị trí giữ hàng. Nếu kết quả đang tranh chấp hoặc dữ liệu ngoại tuyến chưa đồng bộ, có thể tiếp nhận mong muốn về lịch nhưng chưa phát lệnh giao lại dựa trên một danh sách kiện chưa chắc chắn.

**Bước 2 — Xác định phần hàng đủ điều kiện giao lại.** Loại khỏi phạm vi các kiện đã giao, đã bàn giao hoàn, đang mất dấu hoặc bị giữ xử lý ngoại lệ. Kiện đang ở điểm phát nhưng chưa kiểm đếm lại cần có bước xác nhận sẵn sàng. Đề xuất lịch cho ngày mai không thay thế việc bàn giao hàng về điểm phát hôm nay.

**Bước 3 — Làm rõ lý do thất bại và điều kiện khắc phục.** Người nhận vắng có thể chỉ cần đổi giờ; địa chỉ không tìm thấy cần xác minh địa chỉ; người nhận từ chối hàng có thể cần người gửi xử lý trước. Không dùng “hẹn lại” để che một tranh chấp về hàng, COD hoặc yêu cầu hoàn đã có hiệu lực.

**Bước 4 — Thu nhận mong muốn và kiểm tra thẩm quyền.** Ghi rõ ai đề nghị, ai sẽ nhận, thời gian mong muốn, điều kiện nhận và có rút đồng ý với lịch đang hiệu lực hay không. “Chiều mai” phải được chuẩn hóa thành ngày, múi giờ và khoảng giờ cụ thể trước khi chốt.

**Bước 5 — Kiểm tra năng lực thực hiện.** Cần tính thời gian đưa hàng về điểm phát, tuyến phục vụ, giờ mở cửa nơi nhận, ngày nghỉ, giờ khóa tuyến và nguồn lực xử lý. Không hứa khung 08:00–10:00 nếu hàng chỉ dự kiến về điểm phát lúc 10:30.

**Bước 6 — Đưa đề xuất rõ ràng.** Nội dung gồm phạm vi kiện, địa chỉ, ngày, khoảng giờ, số COD còn phải thu nếu áp dụng, điều kiện nhận và hạn phản hồi. Đề xuất phải nói rõ khung giờ được giữ tạm hay chỉ là lựa chọn chưa giữ năng lực.

### 4.2. Từ đề xuất đến lịch đã chốt

**Bước 7 — Nhận đồng ý và kiểm tra lại phiên bản.** Phản hồi phải trỏ đến đúng nội dung được đề nghị. Khách đồng ý khung 14:00–16:00 không thể được dùng để chốt phiên bản đã đổi thành 16:00–18:00. Nếu phản hồi đến sau hạn giữ chỗ, phải kiểm tra năng lực lại; không coi lịch tự động chắc chắn chỉ vì khách vừa bấm đồng ý.

**Bước 8 — Ghi nhận chốt và phát thông tin nhất quán.** Lưu người ghi nhận, căn cứ đồng ý, căn cứ năng lực và thời điểm chốt. Tạo hoặc cập nhật kế hoạch tuyến theo lịch mới, gửi thông báo đến các bên cần biết. Thông báo gồm phần hàng thực sự sẽ giao, không mặc định toàn bộ đơn hàng.

**Bước 9 — Kiểm tra trước xuất giao.** Quét kiểm đếm phải khớp danh sách kiện; địa chỉ và COD phải còn phù hợp; chưa có hủy hoặc đổi lịch mới hơn. Nếu không đạt, mở ngoại lệ vận hành và thông báo đúng sự thật, không tự chuyển lịch sang đã thực hiện để giải phóng công việc.

**Bước 10 — Liên kết kết quả lần giao mới.** Mỗi kết quả theo kiện, bằng chứng giao hàng và khoản thu phát sinh được gắn với lần giao mới. Nếu tiếp tục thất bại, áp dụng điều kiện giao lại hoặc hoàn theo chính sách, giữ nguyên lịch sử trước đó.

### 4.3. Sổ quy tắc cần chốt với vận hành

| Mã | Quy tắc minh họa | Dữ liệu hoặc quyết định BA phải làm rõ |
|---|---|---|
| BR-01 | Chỉ chốt cho kiện còn đủ điều kiện giao lại | Nguồn xác định kiện còn lại, trạng thái giữ hàng, thời điểm dữ liệu có hiệu lực |
| BR-02 | Không tự coi im lặng là đồng ý | Kênh xác nhận hợp lệ, cơ chế ủy quyền hoặc đồng ý trước nếu có |
| BR-03 | Lịch chốt cần cả đồng ý và năng lực | Bên sở hữu từng xác nhận; quyền chốt của tài xế, tổng đài và điều phối |
| BR-04 | Khung giờ phải có ngày, múi giờ và ý nghĩa cam kết | Giao trong khoảng giờ hay chỉ là thời gian dự kiến; xử lý đến sớm, đến muộn |
| BR-05 | Đề xuất có hạn phản hồi và cơ chế giữ năng lực rõ ràng | Giữ chỗ bao lâu, hết hạn trả năng lực thế nào, xử lý phản hồi muộn |
| BR-06 | Đổi điều kiện trọng yếu cần xác nhận lại | Thời gian, địa chỉ, phạm vi kiện hoặc khoản phải thu thay đổi theo chính sách |
| BR-07 | Một kiện chỉ có một lịch giao lại đã chốt còn hiệu lực | Cách giải quyết yêu cầu đồng thời, nguồn dữ liệu có thẩm quyền |
| BR-08 | Hẹn lại không tự đặt lại đồng hồ cam kết giao | Cách tính SLA, điều kiện tạm dừng hoặc điều chỉnh đã được thỏa thuận |
| BR-09 | Hẹn lại không tự xóa hoặc tăng số lần giao đã thực hiện | Sự kiện được tính lần giao, ngưỡng chuyển duyệt ngoại lệ hoặc hoàn |
| BR-10 | Lịch mới không thay đổi COD nếu không có căn cứ điều chỉnh riêng | Phân bổ COD, phí giao lại, hoàn tiền và quyền phê duyệt nếu có |
| BR-11 | Lịch đã dùng không được tái sử dụng để phát một lần giao khác | Quan hệ lịch–kế hoạch–lần giao, cách tạo lịch tiếp theo |
| BR-12 | Phải dừng phát chỉ dẫn cũ khi lịch bị hủy hoặc thay thế | Kênh đến tài xế, thời điểm khóa thao tác, hàng đã trên đường được xử lý ra sao |

SLA là cam kết mức dịch vụ, chẳng hạn thời hạn giao trong thỏa thuận. Nếu doanh nghiệp cho phép điều chỉnh thời hạn do người nhận hẹn lại, phải lưu cả hạn gốc, căn cứ điều chỉnh và hạn áp dụng mới. Không ghi đè hạn gốc để chỉ số đúng hạn trông tốt hơn.

### 4.4. Biên giữa giao lại và hoàn hàng

Hàng đã có lệnh hoàn chưa chắc còn đủ điều kiện nhận lịch giao lại. Cần phân biệt ít nhất:

- Mới đề nghị hoàn, chưa được duyệt: có thể xem xét lịch giao lại theo quyền hạn.
- Đã duyệt hoàn nhưng chưa bàn giao chặng hoàn: cần hủy hoặc đảo quyết định hoàn bằng luồng có kiểm soát trước khi chốt lịch mới.
- Đã bàn giao cho chặng hoàn: không hứa giao lại từ điểm phát khi hàng không còn ở đó; cần quy trình thu hồi lệnh hoặc yêu cầu vận chuyển khác nếu được phép.

Một cuộc gọi “khách muốn nhận rồi” không tự đảo tất cả trạng thái và bàn giao đã diễn ra. BA phải chỉ ra điểm dừng, người có quyền quyết định và thông tin cần trả lại cho khách.

## 5. Hồ sơ dữ liệu và xử lý cập nhật không đồng bộ

### 5.1. Dữ liệu tối thiểu của một lịch giao lại

| Nhóm dữ liệu | Trường minh họa | Mục đích nghiệp vụ |
|---|---|---|
| Định danh | Mã lịch, mã vận đơn, tham chiếu đơn hàng, mã lần giao trước | Truy được nguồn phát sinh mà không nhập nhằng đối tượng |
| Phạm vi | Danh sách mã kiện, lý do còn phải giao, phiên bản phạm vi | Tránh giao lại kiện đã hoàn tất hoặc bỏ sót kiện |
| Thời gian | Ngày, giờ bắt đầu/kết thúc, múi giờ, hạn phản hồi | Tránh hiểu “ngày mai” theo thời điểm đồng bộ hoặc giờ của thiết bị |
| Điểm nhận | Phiên bản địa chỉ, hướng dẫn vào điểm nhận, người liên hệ theo quyền truy cập | Biết người nhận đã đồng ý nhận ở đâu |
| Đồng ý | Chủ thể, vai trò, căn cứ xác minh/ủy quyền, kênh, thời điểm, tham chiếu bằng chứng | Chứng minh ai đã đồng ý nội dung nào |
| Năng lực | Điểm phát, tuyến hoặc nhóm tuyến, xác nhận năng lực, thời hạn giữ chỗ | Không hứa dựa trên lựa chọn đã hết khả năng phục vụ |
| COD | Khoản còn phải thu, tiền tệ, tham chiếu phiên bản phân bổ | Không thu lại khoản đã thu cho phần giao trước |
| Kiểm soát | Trạng thái, phiên bản, người ghi nhận, lý do thay/hủy, lịch bị thay thế | Xử lý tranh chấp và cập nhật đồng thời |
| Nhật ký | Mã sự kiện, nguồn, thời điểm xảy ra, thời điểm nhận vào hệ thống | Phân biệt thứ tự nghiệp vụ với thứ tự đồng bộ |

Không nhất thiết lưu bản sao đầy đủ của mọi thông tin trong lịch. Có thể tham chiếu hồ sơ khác, nhưng phải truy được đúng phiên bản đã được các bên xác nhận. Nếu chỉ tham chiếu địa chỉ hiện tại luôn thay đổi, sau này không thể chứng minh lịch đã chốt tại địa chỉ nào.

### 5.2. Mất kết nối: xác nhận tại thiết bị chưa chắc đã là cam kết toàn hệ thống

Ví dụ tài xế nhập đề xuất trên thiết bị lúc 16:10 khi mất mạng. Trong thời gian đó, tổng đài đã chốt một lịch khác lúc 16:20. Đến 16:40 thiết bị mới đồng bộ.

Không chọn “bản gửi đến sau thắng” vì như vậy dữ liệu cũ sẽ ghi đè cam kết mới. Cũng không chỉ so thời gian trên thiết bị vì đồng hồ có thể sai, và thời điểm nhập không chứng minh quyền chốt.

Quy trình nên xác định:

1. Thiết bị ngoại tuyến được lưu mong muốn, đề xuất hay được phép chốt trong phạm vi nào.
2. Nếu chưa thể kiểm tra năng lực chung, màn hình và lời nói với khách phải thể hiện đang chờ xác nhận, không báo chắc chắn.
3. Khi đồng bộ, hệ thống kiểm tra phiên bản lịch và phạm vi kiện hiện tại. Nếu dữ liệu đã đổi, đưa yêu cầu cũ vào xử lý xung đột, không âm thầm thay lịch mới.
4. Nhân viên có trách nhiệm liên hệ lại khi cần làm rõ; dữ liệu xung đột vẫn được giữ trong nhật ký, không biến mất khỏi lịch sử.

Nếu doanh nghiệp thực sự cho phép xác nhận ngoại tuyến, cần có năng lực đã cấp trước, giới hạn rõ và quy trình xử lý khi không thể giữ cam kết. BA không nên mặc định khả năng đó tồn tại.

### 5.3. Quét trùng và sự kiện sai thứ tự

- **Gửi lại cùng sự kiện chốt:** mạng chập chờn làm thiết bị gửi lại. Cùng mã sự kiện và cùng nội dung chỉ tạo một tác động nghiệp vụ, trả về lịch đã tạo; không nhân đôi tuyến hoặc lần giao. Cùng mã nhưng nội dung khác phải được báo lỗi hoặc đưa kiểm tra, không nhận như bản cập nhật bình thường.
- **Quét kiện trùng:** không thêm kiện hai lần vào lịch, không nhân đôi COD, không tăng số lần giao. Mỗi quét vẫn có thể được giữ làm dấu vết, nhưng chỉ quét hợp lệ mới tạo thay đổi trạng thái.
- **Sự kiện thất bại cũ đến sau bằng chứng giao thành công:** kiểm tra lần giao, mã kiện, nguồn bằng chứng và phiên bản. Không đưa kiện đã giao trở lại danh sách hẹn chỉ vì sự kiện thất bại đến muộn. Nếu hai bằng chứng thực sự mâu thuẫn, mở ngoại lệ xác minh thay vì tự chọn kết quả có timestamp lớn hơn.
- **Hủy lịch đến sau lúc đã xuất giao:** không xóa việc hàng đã rời điểm phát. Chuyển yêu cầu hủy sang điều phối xử lý hàng đang trên đường, thông báo người thực hiện và ghi kết quả xử lý riêng.

Tác động công nghệ cần được mô tả bằng hậu quả vận hành: có phát sinh hai tuyến không, có thu trùng không, tài xế còn thấy lịch cũ không, có kiện nào bị bỏ lại kho không. Không cần sa vào lựa chọn hạ tầng nếu chưa giải quyết các câu hỏi đó.

### 5.4. COD không tự thay đổi theo ngày hẹn

COD là khoản tiền thu hộ theo hồ sơ được phép áp dụng, không phải số tiền có thể suy từ số kiện còn lại. Khi giao một phần, chỉ tính phần còn phải thu nếu nghiệp vụ có quy tắc phân bổ hợp lệ; không chia đều tổng COD cho số kiện nếu chưa được cho phép.

Phân biệt ba dữ liệu:

- Khoản phải thu cho phần hàng sẽ giao lại.
- Khoản đã thực thu có bằng chứng ở lần giao trước.
- Khoản nhân viên đã bàn giao theo bảng kê thu hộ.

Ví dụ bằng chứng lần trước ghi đã thu 200.000 đồng nhưng bảng kê nhân viên bàn giao chỉ có 180.000 đồng: chênh lệch 20.000 đồng là ngoại lệ đối soát của khoản đã thu, không tự cộng vào COD lần giao sau. Nếu phần COD còn phải thu đã rõ, có thể tiếp tục hẹn theo chính sách trong khi xử lý chênh lệch riêng. Nếu không xác định được khoản phải thu của phần còn lại, chỉ ghi nhận mong muốn, chưa phát hành cam kết giao có thu tiền sai hoặc chưa rõ.

Phí giao lại, nếu có, là điều kiện riêng cần đúng căn cứ và thẩm quyền. Không tự tăng COD chỉ vì phát sinh lịch mới.

## 6. Sản phẩm mẫu: hẹn lại hai kiện sau giao một phần

### 6.1. Dữ kiện minh họa

Ngày 12/09/2028, vận đơn `VD-081` của đơn `DH-081` gồm ba kiện. Hợp đồng minh họa cho phép giao một phần và đã có phân bổ COD được duyệt:

| Kiện | COD được phân bổ | Kết quả lần giao `LG-081-01` |
|---|---:|---|
| `K-081-A` | 200.000 đồng | Đã giao, có bằng chứng giao hàng; đã thu 200.000 đồng |
| `K-081-B` | 150.000 đồng | Chưa giao do người nhận chưa thể nhận hết hàng |
| `K-081-C` | 250.000 đồng | Chưa giao do người nhận chưa thể nhận hết hàng |
| **Tổng** | **600.000 đồng** | Đã giao một kiện; còn hai kiện cần xử lý |

Các dữ kiện bổ sung:

- `LG-081-01` là một lần đến địa chỉ có kết quả một phần, không phải ba lần giao chỉ vì có ba mã kiện.
- Hai kiện B và C được quét bàn giao về điểm phát lúc 17:20 ngày 12/09 và đủ điều kiện giao tiếp.
- Người nhận được chỉ định yêu cầu giao hai kiện còn lại vào ngày 13/09, khoảng 14:00–16:00, tại địa chỉ cũ. Múi giờ dùng trong tình huống là `Asia/Ho_Chi_Minh`.
- Điểm phát có năng lực khung 14:00–16:00; điều phối có quyền xác nhận năng lực. Tổng đài được quyền ghi nhận chốt khi đủ cả đồng ý và năng lực.
- Đề xuất có hạn phản hồi đến 18:00 ngày 12/09. Người nhận có thể phản hồi qua kênh đã xác minh.
- Không có lệnh hoàn, không có khoản phí giao lại, không có chênh lệch COD trong nhánh tình huống này.

### 6.2. Dòng sự kiện và cách ghi nhận đúng

| Thời điểm | Sự kiện | Kết quả nghiệp vụ |
|---|---|---|
| 16:30, 12/09 | Chốt kết quả lần giao một phần, ghi bằng chứng của A và khoản đã thu | A hoàn tất; B, C chưa giao. Không hẹn lại A |
| 17:20, 12/09 | Điểm phát quét nhận lại B, C | Xác nhận hàng đang ở điểm phát, sẵn sàng xem xét kế hoạch tiếp |
| 17:25, 12/09 | Người nhận đề nghị 14:00–16:00 ngày 13/09 | Ghi nhận mong muốn cho B, C, chưa báo đã chốt |
| 17:30, 12/09 | Điều phối xác nhận năng lực và tạo đề xuất `HEN-081-02`, phiên bản 1 | Gửi đề xuất: B, C; địa chỉ cũ; khung giờ cụ thể; COD 400.000 đồng; hạn 18:00 |
| 17:35, 12/09 | Người nhận đồng ý đúng đề xuất phiên bản 1 | Ghi nhận căn cứ đồng ý cho đúng phạm vi và điều kiện |
| 17:36, 12/09 | Tổng đài kiểm tra điều kiện lần cuối và chốt | Lịch chuyển `CONFIRMED`, phát thông tin cho người nhận và điều phối |
| 13:30, 13/09 | Quét xuất giao B, C, bắt đầu `LG-081-02` | Lịch được dùng theo quy tắc; số lần giao thực hiện tăng khi đạt điều kiện bắt đầu đã định nghĩa |
| 14:40, 13/09 | Giao B, C, thu 400.000 đồng, có bằng chứng tương ứng | Cập nhật kết quả `LG-081-02`; đối soát khoản thu của lần mới |

Đối chiếu COD trong nhánh này:

```text
Tổng phải thu theo phân bổ:       600.000 đồng
Đã thu ở LG-081-01 cho kiện A:    200.000 đồng
Phải thu ở LG-081-02 cho B và C:  150.000 + 250.000 = 400.000 đồng
Tổng thực thu sau hai lần:        200.000 + 400.000 = 600.000 đồng
```

Không được lấy lại 600.000 đồng cho lần hai, cũng không sửa khoản đã thu ở lần một thành 0 chỉ để số tiền màn hình giao lại khớp với tổng vận đơn.

### 6.3. Nếu phát sinh thay đổi trước khi xuất giao

**Nhánh A — Người nhận đề nghị đổi tiếp sang 16:00–18:00.** Tạo đề xuất phiên bản mới hoặc lịch mới liên kết lịch cũ theo mô hình đã chọn. Xác định người nhận còn chấp nhận lịch 14:00–16:00 hay đã rút đồng ý; không để điều phối hiểu sai. Chỉ khi đề xuất mới được chốt mới phát cam kết mới. Không cộng thêm một lần giao chỉ vì phát sinh đề xuất này.

**Nhánh B — Kiện C không qua kiểm đếm xuất giao.** Không âm thầm giao B nhưng vẫn thông báo sẽ giao cả B và C. Mở ngoại lệ tìm C, xác định có được giao tiếp một phần hay không. Nếu chuyển thành chỉ giao B, đây là thay đổi phạm vi trọng yếu; cần xử lý xác nhận lại theo chính sách. COD cho riêng B là 150.000 đồng theo phân bổ của tình huống, không phải 400.000 đồng.

**Nhánh C — Thiết bị gửi lại xác nhận 17:36 hai lần.** Chỉ tồn tại một tác động chốt lịch, một chỉ dẫn kế hoạch có hiệu lực và khoản COD 400.000 đồng. Không sinh `LG-081-03` vì bản gửi lặp.

**Nhánh D — Nhận muộn một sự kiện “A giao thất bại” của dữ liệu cũ.** Không thêm A vào `HEN-081-02`. Sự kiện phải được kiểm tra theo lần giao và bằng chứng; dữ liệu mâu thuẫn được đưa ra xử lý, không phủ nhận bằng chứng giao A bằng thứ tự nhận tin.

Các nhánh trên độc lập để phân tích, không cộng dồn thành một chuỗi sự cố duy nhất.

### 6.4. Hồ sơ lịch hoàn chỉnh tại thời điểm chốt và lập luận thiết kế

Bảng dưới là sản phẩm hồ sơ tại **17:36 ngày 12/09/2028**, trước bước xuất giao ngày hôm sau. Các tham chiếu bằng chứng là mã minh họa, không chứa số điện thoại, địa chỉ thật hay bản ghi cuộc gọi. Mã phiên bản nội dung đề xuất được giữ riêng với dấu vết chuyển trạng thái: thao tác chốt không được âm thầm sửa nội dung mà người nhận đã đồng ý.

| Thành phần hồ sơ | Giá trị mẫu đã chốt |
|---|---|
| Đơn hàng / vận đơn / lần giao nguồn | `DH-081` / `VD-081` / `LG-081-01` |
| Mã lịch / phiên bản nội dung | `HEN-081-02` / `1` |
| Trạng thái tại thời điểm hồ sơ | `CONFIRMED`; chốt lúc 17:36, 12/09/2028 |
| Phạm vi được chốt | `K-081-B` và `K-081-C`; loại `K-081-A` do đã giao có bằng chứng |
| Sẵn sàng tại điểm phát | Tham chiếu nhật ký nhận lại B, C lúc 17:20, 12/09; không có chặn hoàn hoặc giữ xử lý |
| Khoảng giao / múi giờ | 13/09/2028, 14:00–16:00 / `Asia/Ho_Chi_Minh` |
| Điểm nhận | Tham chiếu phiên bản địa chỉ cũ trong hồ sơ được kiểm soát truy cập; không ghi lại địa chỉ thật trong bảng mẫu |
| Người đề nghị / người đồng ý | Người nhận được chỉ định, đã xác minh theo kênh được phép; không suy từ quyền người đặt hàng |
| Bằng chứng đồng ý | `XN-NHAN-081-01`: phản hồi 17:35 ngày 12/09, gắn với lịch, phiên bản 1, đúng B/C, giờ, địa chỉ và COD |
| Bằng chứng năng lực | `XN-TUYEN-081-01`: điều phối xác nhận 17:30 ngày 12/09, còn hiệu lực tại lúc chốt, đủ phục vụ B/C trong khung đã nêu |
| Hạn phản hồi | 18:00 ngày 12/09/2028; phản hồi 17:35 hợp lệ về hạn |
| Khoản thu tại lần giao tiếp | 400.000 VND = 150.000 cho B + 250.000 cho C, theo phân bổ được duyệt của tình huống |
| Khoản đã thu và lịch sử | 200.000 VND cho A tại `LG-081-01`; giữ nguyên bằng chứng giao A và kết quả giao một phần |
| Chủ thể ghi nhận chốt | Tổng đài có quyền chốt sau kiểm tra đồng ý, năng lực và điều kiện chặn |
| Sự kiện chốt | `EV-CHOT-081-02`; lưu nguồn, thời điểm phát sinh và tiếp nhận; bản gửi lại cùng nội dung không tạo tác động mới |
| Đầu ra điều phối | Một chỉ dẫn còn hiệu lực cho B/C theo lịch này; người giao nhận được khung giờ và COD 400.000 VND, không coi hai kiện đã lên xe |

Ba quyết định thiết kế cần giải thích khi bàn giao cho vận hành:

1. **Chốt theo tập kiện, không theo toàn vận đơn.** Đối chiếu bằng chứng giao A với quét nhận lại B/C để không đưa A vào tuyến mới. Nhờ vậy COD và kết quả giao một phần không bị đặt lại chỉ vì dùng chung mã vận đơn.
2. **Tách hai căn cứ xác nhận và khóa theo phiên bản nội dung.** Đồng ý của người nhận chứng minh khả năng nhận; điều phối chứng minh khả năng phục vụ. Lưu cả hai tham chiếu giúp giải thích vì sao 17:25 mới là mong muốn còn 17:36 mới đủ điều kiện chốt, đồng thời chặn việc dùng phản hồi cũ cho giờ mới.
3. **Chốt lịch không thay thế quét xuất giao hoặc đối soát thu hộ.** Hồ sơ 17:36 chưa tạo kết quả lần giao thứ hai; chỉ quét và sự kiện bắt đầu hợp lệ hôm sau mới xác lập lần thực hiện. Sau giao 14:40, liên kết bằng chứng B/C và khoản thực thu 400.000 đồng với `LG-081-02`, rồi đối chiếu bảng kê riêng; trạng thái lịch đã dùng không tự chứng minh đã giao hoặc đã bàn giao tiền.

**Ngoại lệ có đầu ra xác định:** Nếu C không sẵn sàng trước xuất giao, giữ dấu vết cam kết B/C, mở ngoại lệ cho C và chặn phát chỉ dẫn cũ như thể đủ hai kiện. Chỉ khi được phép giao riêng B và có xác nhận cần thiết, phát phiên bản phạm vi B với COD 150.000 đồng, vô hiệu hóa chỉ dẫn B/C theo quyền; C vẫn chờ xử lý, A và khoản đã thu 200.000 đồng không thay đổi. Nhánh này không cộng dồn với các nhánh A/C/D ở mục 6.3.

## 7. Tiêu chí nghiệm thu theo rủi ro vận hành

Bộ tiêu chí cần kiểm tra cả điều hệ thống cho phép và điều phải ngăn chặn. Các tiêu chí dưới đây áp dụng theo mô hình minh họa của bài; BA phải thay các điều kiện bằng chính sách đã được xác nhận của đơn vị triển khai.

| Mã | Cho trước | Khi | Kết quả cần nghiệm thu |
|---|---|---|---|
| AC-01 | Kết quả giao một phần đã xác nhận; A đã giao, B và C chưa giao | Tạo lịch giao lại từ vận đơn | Chỉ B và C đủ điều kiện được chọn; không đặt lại A vào danh sách giao |
| AC-02 | Có đề nghị của khách nhưng chưa có năng lực tuyến | Nhân viên lưu lịch | Lưu ở dạng đề xuất; không hiển thị đã chốt hoặc gửi thông báo hứa chắc khung giờ |
| AC-03 | Có năng lực nhưng người nhận chưa phản hồi | Đề xuất được gửi hoặc tin được đánh dấu đã xem | Không tự ghi đồng ý; giữ chờ hoặc hết hạn theo quy tắc |
| AC-04 | Người gọi không có căn cứ hẹn thay | Yêu cầu chốt lịch | Không chốt dưới danh nghĩa người nhận; ghi yêu cầu và chuyển xác minh theo chính sách |
| AC-05 | Người nhận đồng ý phiên bản 1, đề xuất đã đổi giờ ở phiên bản 2 | Nhận phản hồi cho phiên bản 1 | Không dùng phản hồi cũ để chốt phiên bản 2; trả kết quả cần xác nhận lại |
| AC-06 | Đề xuất hết hạn giữ năng lực | Nhận đồng ý muộn | Kiểm tra lại năng lực và hiệu lực; không tự chốt bằng chỗ đã được giải phóng |
| AC-07 | Tổng đài và tài xế cùng sửa một lịch | Yêu cầu thứ hai dùng phiên bản cũ | Phát hiện xung đột; chỉ một cam kết còn hiệu lực cho từng kiện; không ghi đè âm thầm |
| AC-08 | Thiết bị gửi lại cùng mã sự kiện và nội dung | Hệ thống nhận lặp | Không tạo thêm lịch, chỉ dẫn tuyến, COD hay số lần giao; trả về kết quả đã ghi |
| AC-09 | Cùng mã sự kiện nhưng khác nội dung | Nhận bản thứ hai | Không xử lý như gửi lại hợp lệ; ghi nhận lỗi hoặc ngoại lệ kiểm tra |
| AC-10 | Tài xế lưu mong muốn khi mất mạng, tổng đài đã chốt lịch mới hơn | Thiết bị đồng bộ | Không thay lịch mới bằng đề xuất cũ; giữ dấu vết và yêu cầu xử lý xung đột |
| AC-11 | Lịch cũ đã chốt; khách nói không còn nhận theo lịch cũ | Lịch thay thế còn chờ năng lực | Ngăn tiếp tục phát chỉ dẫn cũ như một cam kết hợp lệ; điều phối thấy việc rút đồng ý và xử lý hủy/chờ theo quyền |
| AC-12 | Lịch đã hủy hoặc được thay thế | Tuyến cũ chuẩn bị xuất giao | Chặn dùng lịch cũ; tác vụ điều phối và màn hình người giao phản ánh thay đổi |
| AC-13 | Hàng đã xuất giao | Nhận yêu cầu hủy | Không xóa quét xuất giao; tạo xử lý hàng đang trên đường và ghi kết quả thực tế |
| AC-14 | A đã thu 200.000 đồng; B, C còn phải thu 400.000 đồng | Chốt và thực hiện lịch B, C | Thông tin lịch và chỉ dẫn thu tiền là 400.000 đồng, không thu lại phần A |
| AC-15 | Khoản đã thu có chênh lệch khi bàn giao bảng kê | Lập lịch phần còn lại | Không cộng chênh lệch vào COD người nhận; tách ngoại lệ đối soát khỏi khoản phải thu tiếp |
| AC-16 | Bằng chứng giao A hợp lệ đã được xử lý | Sự kiện thất bại cũ đến muộn | Không tự đưa A về trạng thái cần hẹn; giữ và xử lý mâu thuẫn theo nguồn/lần giao |
| AC-17 | Hẹn lại ba lần nhưng chưa phát sinh lần giao thực hiện mới | Xem bộ đếm và lịch sử | Không tự tăng thêm ba lần giao; vẫn giữ lịch sử ba thay đổi lịch |
| AC-18 | Có lệnh hoàn đã bàn giao chặng hoàn | Người nhận yêu cầu hẹn ngày mai | Không chốt trực tiếp từ điểm phát; đi qua luồng xử lý hoàn và thẩm quyền phù hợp |

### 7.1. Những chỉ số cho biết quy trình có thực sự hoạt động

Một số chỉ số hữu ích là tỷ lệ lịch chốt có đủ hai căn cứ xác nhận, tỷ lệ lịch phải đổi do bên vận chuyển thiếu năng lực, số trường hợp xuất giao theo lịch đã hủy, tỷ lệ giao thành công của phần hàng đã hẹn và số trường hợp thu sai sau giao một phần.

Mỗi chỉ số cần mẫu số rõ ràng. Ví dụ, tỷ lệ giao lại thành công theo lịch có thể tính bằng số lần giao lại thành công đầy đủ phạm vi đã chốt chia cho số lần giao lại thực hiện theo lịch trong kỳ. Nếu muốn đo theo kiện thay vì theo lần giao, phải đặt tên và công thức khác; không trộn hai mẫu số.

Không chỉ đo “số lịch đã chốt”. Một đội có thể chốt rất nhiều nhưng thất hẹn cao hoặc tự chốt khi chưa có khách đồng ý. Cũng cần theo dõi các đề xuất hết hạn và lý do, nhưng không gộp mọi đề xuất hết hạn vào lỗi giao hàng của tài xế.

## Lỗi thường gặp và cách sửa

| # | Biểu hiện / cách làm sai | Nguyên nhân và hệ quả vận hành | Cách sửa cụ thể: Sai → Đúng |
|---|---|---|---|
| 1 | Tổng đài lưu ngay “đã chốt” khi khách chỉ hỏi chiều mai có giao được không | Gộp mong muốn với cam kết; tuyến chưa có hàng hoặc hết chỗ vẫn mang lời hứa với khách | “Khách hỏi = đã chốt” → ghi đề xuất, kiểm tra năng lực và lấy đồng ý đúng nội dung trước chuyển `CONFIRMED` |
| 2 | Người mua hoặc lễ tân nói được lịch nào thì ghi người nhận đã đồng ý lịch đó | Nhầm quyền đề nghị với quyền nhận thay; đến nơi vẫn không có người được phép nhận | “Biết mã đơn = có quyền hẹn” → kiểm tra căn cứ đại diện, lưu vai trò và bằng chứng; nếu thiếu chỉ tiếp nhận yêu cầu, không chốt dưới danh nghĩa người nhận |
| 3 | Đổi giờ ở phiên bản 2 nhưng tái sử dụng đồng ý phiên bản 1 | Phản hồi không còn khớp cam kết; dễ tranh chấp người nhận đã chấp nhận khung nào | “Đồng ý 14:00–16:00 dùng cho 16:00–18:00” → giữ phản hồi cũ, lấy xác nhận mới cho phiên bản mới, kiểm tra lại năng lực |
| 4 | Khởi tạo lịch từ toàn bộ vận đơn, kéo cả kiện đã giao và tổng COD ban đầu sang lần sau | Không đối chiếu phạm vi theo kiện; đưa hàng không còn tại kho vào kế hoạch và thu trùng tiền | “A/B/C, COD 600.000” → chỉ B/C còn đủ điều kiện, COD 400.000 theo phân bổ; giữ nguyên bằng chứng A và khoản đã thu |
| 5 | Đồng bộ ngoại tuyến đến sau thì ghi đè, hoặc gửi lặp làm sinh hai lịch và hai lần giao | Lấy thứ tự nhận tin làm thẩm quyền; tuyến và bộ đếm lệch thực tế | “Bản đến sau thắng” → so phiên bản, phạm vi và quyền; sự kiện lặp cùng mã/nội dung chỉ có một tác động, dữ liệu cũ khác nội dung vào xử lý xung đột |
| 6 | Khách rút đồng ý lịch cũ nhưng hệ thống vẫn để tài xế xuất giao trong lúc chờ lịch mới | Coi lịch cũ còn khả dụng chỉ vì lịch thay thế chưa chốt; tái diễn giao thất bại | “Chờ lịch mới nên cứ chạy lịch cũ” → ghi rút đồng ý, ngăn xuất theo chỉ dẫn cũ, xử lý hủy/chờ theo quyền và thông báo điều phối; đã xuất thì xử lý hàng trên đường |
| 7 | Cộng thiếu hụt bảng kê tiền lần trước vào COD của lần sau | Nhầm khoản đã thu với khoản đã bàn giao nội bộ; bắt người nhận bù chênh lệch không thuộc nghĩa vụ của họ | “Thiếu 20.000 nên B/C thu 420.000” → giữ COD B/C 400.000, mở ngoại lệ đối soát 20.000 với bên chịu trách nhiệm bàn giao tiền |

## Bài thực hành

Sáu bài độc lập, theo mức từ xác định quyền đến thiết kế nghiệm thu. Dữ liệu và bằng chứng đều giả định; không cộng các sự cố ở các bài với nhau. Mỗi bài sử dụng cùng quy tắc minh họa: người nhận được chỉ định hoặc người đại diện hợp lệ đồng ý nhận, điều phối xác nhận năng lực, tổng đài chốt khi đủ điều kiện.

1. **Phân loại quyền xác nhận.** Đầu vào: `VD-081` còn B/C chưa giao; người mua không phải người nhận gọi yêu cầu giao sáng 13/09/2028, chưa có căn cứ hẹn thay và chưa kiểm tra năng lực. Đầu ra: lập bảng ba dòng “được ghi nhận / chưa được ghi nhận / bước tiếp theo”, chỉ rõ ai còn phải xác nhận phần nào.
2. **Khóa đúng phiên bản.** Đầu vào: B/C đã được người nhận đồng ý khung 14:00–16:00 ở phiên bản 1; trước khi tổng đài chốt, điều phối đổi sang 16:00–18:00 ở phiên bản 2. Đầu ra: quyết định có chốt được không, hai hành động để có thể chốt và danh sách dấu vết phải giữ để giải thích phản hồi cũ.
3. **Đổi phạm vi và kiểm tra COD.** Đầu vào: A đã giao và thu 200.000 đồng ở `LG-081-01`; phân bổ B = 150.000, C = 250.000; lịch B/C đã chốt COD 400.000 đồng nhưng C không sẵn sàng. Doanh nghiệp cho phép và người nhận đồng ý chỉ giao B. Đầu ra: bảng cập nhật lịch/phạm vi, chỉ dẫn tuyến, khoản phải thu, tình trạng C và bảng liệt kê lịch sử không được sửa.
4. **Xử lý cập nhật ngoại tuyến đến muộn.** Đầu vào: ngày 12/09/2028, tài xế lưu đề xuất B/C lúc 17:15 khi ngoại tuyến, dựa trên bản chưa chốt; tổng đài chốt 14:00–16:00 ngày 13/09 lúc 17:36; đề xuất tài xế muốn 16:00–18:00 đến hệ thống lúc 18:10. Đầu ra: quyết định đối với cam kết hiện tại và đề xuất cũ, dữ liệu cần so sánh, bên xử lý xung đột; giải thích vì sao không chọn “bản đến sau thắng”.
5. **Tách ngoại lệ thu hộ.** Đầu vào độc lập: A đã có bằng chứng thu 200.000 đồng nhưng bảng kê bàn giao chỉ 180.000 đồng; B/C còn phải thu lần lượt 150.000 và 250.000 theo phân bổ hợp lệ, các điều kiện hẹn khác đã đủ. Đầu ra: tính chênh lệch, COD cho B/C và viết tuyến trách nhiệm xử lý tiền thiếu; nêu khoản nào tuyệt đối không được cộng vào tiền người nhận phải trả.
6. **Thiết kế nghiệm thu thay lịch.** Đầu vào: một lịch 14:00–16:00 đang chốt cho B/C, một lịch mới 16:00–18:00 đã đủ căn cứ và vừa chốt thay lịch cũ. Nhánh chính: B/C còn tại điểm phát. Nhánh biên độc lập thay thế dữ kiện chốt mới: B/C đã xuất giao trước yêu cầu đổi giờ, lịch mới chưa được chốt. Đầu ra: viết hai tiêu chí Cho trước–Khi–Thì, một tiêu chí ngăn phát sinh lần giao từ chỉ dẫn cũ, một tiêu chí không xóa quét đã xảy ra; cả hai phải xác định điều phối/người giao cần thấy thông tin gì.

<details>
<summary>Đáp án gợi ý cho Bài thực hành 1–6</summary>

1. **Quyền xác nhận:** Được ghi nhận yêu cầu, nguồn yêu cầu và mong muốn nhận sáng 13/09. Chưa được ghi “người nhận đã đồng ý” hoặc “năng lực đã duyệt”, vì người gọi chưa có căn cứ hẹn thay và chưa có kiểm tra tuyến. Bước tiếp theo: xác minh quyền đại diện hoặc lấy đồng ý của đúng người nhận; điều phối kiểm tra khung cụ thể rồi tổng đài mới chốt khi đủ điều kiện. Nếu tìm được căn cứ đại diện hợp lệ thì lưu đúng căn cứ đó, không ghi giả danh người xác nhận.
2. **Phiên bản:** Chưa đủ để chốt phiên bản 2, vì đồng ý trước chỉ gắn với 14:00–16:00. Hai hành động cần có là kiểm tra năng lực phiên bản 2 còn hiệu lực và lấy đồng ý mới cho 16:00–18:00, rồi tổng đài kiểm tra các điều kiện chặn trước chốt. Giữ đề xuất phiên bản 1, phản hồi cũ, phiên bản 2, lý do đổi, chủ thể và các mốc thay đổi; không sửa timestamp để biến phản hồi cũ thành phản hồi cho khung mới.
3. **Phạm vi và COD:** Cập nhật lịch sang phiên bản phạm vi chỉ B đã được xác nhận; chỉ dẫn tuyến và thông báo phải ghi chỉ giao B, thu 150.000 đồng. C vẫn chưa giao và có ngoại lệ xử lý riêng, không đánh dấu đã giao hoặc âm thầm bỏ khỏi nhu cầu vận chuyển. Giữ nguyên bằng chứng A, khoản đã thu 200.000 đồng, kết quả `LG-081-01` và lịch sử cam kết B/C ban đầu; tổng phân bổ cho ba kiện vẫn 600.000 đồng nếu không có điều chỉnh thương mại riêng. Sửa phạm vi không xóa nghĩa vụ theo dõi C hoặc tạo ra lần giao thực hiện mới.
4. **Ngoại tuyến:** Giữ lịch tổng đài chốt lúc 17:36; không để đề xuất khác giờ đến lúc 18:10 ghi đè. Đối chiếu phiên bản thiết bị dựa vào, phạm vi B/C, nội dung giờ hẹn, quyền chủ thể, lịch hiệu lực và hai mốc phát sinh/tiếp nhận. Lưu đề xuất ngoại tuyến như dữ liệu đến muộn/xung đột; điều phối phối hợp tổng đài và người giao xử lý, liên hệ lại để lấy xác nhận khi thực sự cần đổi cam kết. Nếu nội dung trùng cam kết thì có thể liên kết dấu vết theo quy tắc; ở dữ kiện đề bài giờ khác nhau nên không gộp như gửi lại hợp lệ. Thứ tự nhận tin không chứng minh thẩm quyền hay nội dung được người nhận đồng ý.
5. **Thu hộ:** Chênh lệch là 200.000 − 180.000 = 20.000 đồng; COD B/C vẫn 150.000 + 250.000 = 400.000 đồng, không tăng thành 420.000 đồng. Bộ phận đối soát/thu hộ phối hợp người chịu trách nhiệm bàn giao tiền kiểm tra bằng chứng thu và bảng kê, mở ngoại lệ cho khoản thiếu. Không thu lại từ người nhận để bù sai lệch nội bộ, vì khoản đã thu cho A và khoản còn phải thu cho B/C là hai nghĩa vụ phải theo dõi tách biệt.
6. **Nghiệm thu hai nhánh:** Nhánh chính: “Cho trước lịch cũ đã chốt cho B/C, hàng còn tại điểm phát và lịch mới đã chốt thay thế; khi người giao mở tác vụ xuất giao từ lịch cũ, thì không cho phát sinh lần giao từ lịch cũ, hiển thị lịch có hiệu lực và dấu vết thay thế; danh sách việc điều phối không còn lịch cũ như chỉ dẫn được phép thực hiện.” Nhánh biên độc lập: “Cho trước B/C đã có quét xuất giao hợp lệ theo lịch cũ và chưa chốt lịch mới; khi nhận yêu cầu đổi giờ, thì giữ nguyên quét và lần giao thực tế, không tự chuyển lịch đã dùng thành lịch bị thay thế hoặc tạo lần xuất giao thứ hai; điều phối nhận tác vụ xử lý hàng trên đường, người giao thấy yêu cầu đang chờ quyết định và nhận chỉ dẫn có thẩm quyền khi được xử lý.” Tiếp tục giao theo chỉ dẫn mới hay đưa hàng về phải ghi kết quả thực tế; nếu cần lần giao tiếp theo thì tạo lịch cho lần tiếp theo, không sửa ngược lịch đã dùng. Vì vậy hai nhánh không dùng chung giả định có thể thu hồi một thao tác quá khứ.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao “thông báo lịch đã được đọc” không phải lúc nào cũng chứng minh người nhận đồng ý nhận hàng?
2. Một lịch ở trạng thái `CONSUMED` có chứng minh tất cả kiện đã giao thành công không? Kết quả phải tra ở đâu?
3. Tại sao đổi nhân viên giao nhưng giữ nguyên mọi điều kiện phục vụ có thể khác với đổi khung giờ giao?
4. Đề xuất đã hết hạn giữ năng lực nhưng người nhận vừa đồng ý: cần kiểm tra điều gì trước khi đưa ra cam kết?
5. Vì sao phải lưu cả thời điểm sự kiện xảy ra và thời điểm hệ thống nhận sự kiện, thay vì dùng một timestamp để quyết định mọi trạng thái?
6. Nếu người nhận yêu cầu giao lại nhưng hàng đã bàn giao chặng hoàn, cuộc gọi đó có đủ để chốt lịch từ điểm phát không? Vì sao?

<details>
<summary>Đáp án gợi ý cho Câu hỏi tự kiểm tra 1–6</summary>

1. Đã đọc chỉ chứng minh một tín hiệu của kênh thông báo, không chứng minh chủ thể hợp lệ đã chấp thuận đúng phạm vi, giờ và điều kiện. Cần hành vi đồng ý hoặc căn cứ đồng ý trước được chính sách cho phép, gắn với phiên bản lịch.
2. Không. `CONSUMED` chỉ xác định lịch đã dùng cho lần thực hiện theo sự kiện bắt đầu được quy định; tra kết quả lần giao, trạng thái từng kiện và bằng chứng giao hàng để biết thành công, một phần hay thất bại.
3. Đổi người thực hiện có thể chỉ là phân công nội bộ nếu cam kết với người nhận không đổi và chính sách cho phép. Đổi khung giờ làm thay đổi điều đã đồng ý, nên phải xử lý phiên bản và xác nhận lại, không lấy quyền phân công để thay cam kết.
4. Kiểm tra năng lực còn khả dụng, hàng còn đủ điều kiện, quyền người đồng ý và phiên bản nội dung. Hết hạn có thể đã giải phóng chỗ, nên phản hồi muộn không tự khôi phục năng lực hoặc chuyển đề xuất thành đã chốt.
5. Hai mốc cho phép phát hiện đồng bộ chậm và phân biệt trình tự nghiệp vụ với trình tự nhận tin. Tuy vậy chúng không tự giải quyết xung đột: vẫn cần mã sự kiện, lần giao, phiên bản và nguồn bằng chứng để không cho thất bại cũ phủ nhận giao thành công hợp lệ.
6. Không. Hàng không còn ở điểm phát và đã có bàn giao thật; phải đi qua quy trình xử lý hoàn, quyền đảo quyết định hoặc yêu cầu vận chuyển khác nếu được phép. Mong muốn mới không tự hủy trách nhiệm và lịch sử của chặng hoàn.

</details>

## Checklist nghiệm thu

- [ ] Xác định rõ quan hệ đơn hàng–vận đơn–kiện–lần giao và kiểm thử chọn đúng phần kiện chưa hoàn tất sau giao một phần.
- [ ] Ma trận quyền chỉ rõ ai đồng ý nhận, ai duyệt năng lực, ai chốt; yêu cầu của người không có quyền hẹn thay không được ghi thành đồng ý của người nhận.
- [ ] Lịch chốt lưu đủ phạm vi kiện, phiên bản địa chỉ, ngày/khung giờ/múi giờ, COD và hai tham chiếu xác nhận có hiệu lực tại thời điểm chốt.
- [ ] Phản hồi phiên bản cũ, đã xem thông báo và đồng ý muộn sau hết hạn không tự chốt phiên bản hiện tại hoặc khôi phục năng lực đã giải phóng.
- [ ] Khi khách rút đồng ý lịch cũ, kiểm thử người giao không còn xuất theo chỉ dẫn cũ trong lúc chờ lịch thay thế; có người chịu trách nhiệm xử lý hủy/chờ.
- [ ] Chốt lịch thay thế không để cùng một kiện có hai chỉ dẫn đã chốt còn hiệu lực cho cùng nhu cầu; màn hình điều phối và tác vụ người giao phản ánh lịch mới.
- [ ] Gửi lại cùng mã sự kiện/nội dung và quét kiện trùng không tăng số lịch, số kiện, COD hoặc bộ đếm lần giao; cùng mã khác nội dung có báo ngoại lệ.
- [ ] Đề xuất ngoại tuyến dùng bản cũ không ghi đè cam kết mới; sự kiện thất bại cũ không đưa kiện đã giao có bằng chứng về danh sách hẹn lại.
- [ ] Trước xuất giao, quét kiểm đếm khớp phạm vi; thiếu kiện có xử lý xác nhận lại và COD đúng phần giao, không âm thầm giảm hàng trong thông báo.
- [ ] Bằng chứng thực thu được đối chiếu riêng với bảng kê bàn giao; chênh lệch nội bộ không cộng vào COD lần sau hoặc xóa khoản đã thu trước.
- [ ] Yêu cầu thay/hủy sau xuất giao và yêu cầu giao lại hàng đã bàn giao chặng hoàn giữ lịch sử quét, có luồng điều phối riêng thay vì đảo trạng thái tự động.
- [ ] Nhật ký truy được người thao tác, căn cứ, phiên bản và các mốc sự kiện; bằng chứng chỉ lưu tham chiếu cần thiết, phân quyền truy cập và không dùng dữ liệu cá nhân thật trong tài liệu kiểm thử.

## Ghi nhớ

Điểm cốt lõi của bài toán không nằm ở việc cho phép sửa ngày bao nhiêu lần. BA phải thiết kế được một chuỗi bằng chứng: **đúng phần hàng → đúng người đồng ý → đúng năng lực phục vụ → đúng phiên bản lịch → đúng lần giao và khoản phải thu**. Khi chuỗi này rõ ràng, lịch hẹn mới trở thành một cam kết có thể thực hiện và kiểm chứng, thay vì một ghi chú dễ gây tranh chấp.

## Tài liệu tham khảo

Các nguồn dưới đây dùng để đối chiếu thuật ngữ, lựa chọn hẹn lại và cơ chế xác nhận của nhà vận chuyển, không biến tính năng của một thị trường thành chính sách chung. Khi áp dụng, tra hướng dẫn chính thức cho đúng quốc gia, loại dịch vụ và hợp đồng; bộ trạng thái, quyền hạn và COD trong bài là mô hình minh họa cần được doanh nghiệp phê duyệt.

1. [DHL Express — On Demand Delivery](https://delivery.dhl.com/)
   Tra mục thay đổi ngày giao và các lựa chọn nhận hàng để phân tích dữ liệu người nhận đề nghị so với lịch phục vụ được nhà vận chuyển cho phép.
2. [UPS — trang chính thức, mục UPS My Choice và Change a Delivery](https://www.ups.com/)
   Tra điều kiện thay đổi giao hàng, hẹn lại và quyền lựa chọn của người nhận; dùng để xác định câu hỏi về chủ thể xác nhận, giới hạn dịch vụ và thông báo thay đổi.
3. [FedEx — Delivery Manager](https://www.fedex.com/en-us/delivery-manager.html)
   Tra lựa chọn quản lý giao hàng dành cho người nhận và các giới hạn áp dụng; dùng đối chiếu mong muốn thay đổi với khả năng cung cấp lựa chọn, không mặc định mọi yêu cầu đều được chốt.
