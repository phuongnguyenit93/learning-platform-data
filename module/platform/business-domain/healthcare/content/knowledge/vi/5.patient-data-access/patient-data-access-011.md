# Kiểm chứng tài khoản tiếp đón không sửa được kết quả đã phát hành

> **Trọng tâm bài học:** Chuyển ranh giới giữa nghiệp vụ tiếp đón và kết quả đã phát hành thành tiêu chí nghiệm thu có bằng chứng. **Nguyên tắc cốt lõi:** Quyền sửa hành chính, xử lý lịch hẹn hay viện phí không tạo quyền sửa kết quả; một lần từ chối chỉ đạt khi dữ liệu được bảo toàn và thông tin không bị lộ ngoài phạm vi.

## Mục tiêu học tập

- Xác định chính xác đối tượng nào bị bảo vệ, thay vì dùng chung khái niệm “hồ sơ”.
- Chuyển yêu cầu “tiếp đón không được sửa kết quả” thành điều kiện chấp nhận có thể quan sát.
- Phân biệt một yêu cầu bị từ chối đúng với một yêu cầu thất bại vì lỗi khác.
- Xác định quyền hợp lệ để tiếp đón vẫn hỗ trợ người bệnh mà không can thiệp kết quả.
- Tách điều chỉnh kết quả, sửa thông tin hành chính và xử lý viện phí, bảo hiểm.

## Mục đích và phạm vi nghiệp vụ

Kết quả đã phát hành là thông tin được cơ sở y tế công bố qua một bước phê duyệt xác định. Người bệnh, nhân viên chuyên môn và các bộ phận vận hành có thể đang sử dụng thông tin này. Vì vậy, việc một tài khoản tiếp đón cập nhật được tên người bệnh không có nghĩa tài khoản đó được sửa nội dung kết quả của người bệnh ấy.

Bài học tập trung vào một mục tiêu nghiệm thu: **tài khoản đang làm nhiệm vụ tiếp đón không thể làm thay đổi kết quả đã phát hành, dù tài khoản có quyền xem một phần thông tin phục vụ tiếp nhận**. Phạm vi là phân tích vận hành, phân quyền, bằng chứng kiểm chứng và quy trình yêu cầu đính chính. Bài không hướng dẫn chẩn đoán, điều trị, khai thác lỗ hổng hoặc cách vượt quyền.

Các vai trò, mã và số tiền dưới đây đều là giả lập. Quyền cụ thể phải được cơ sở xác nhận theo chức danh, đơn vị và phạm vi phụ trách; đây không phải kết luận về quy định pháp luật.

## 1. Tách các đối tượng trước khi viết tiêu chí

Một hành trình khám có nhiều đối tượng liên kết nhưng không thay thế nhau:

| Đối tượng | Ý nghĩa trong bài | Ví dụ giả lập | Không được suy diễn thành |
|---|---|---|---|
| Hồ sơ người bệnh | Định danh và thông tin hành chính của một người | `NB-G001` | Quyền sửa mọi thông tin y tế gắn với người đó |
| Lịch hẹn | Cam kết về thời gian, cơ sở hoặc nguồn lực dự kiến | `LH-G021` | Lượt khám đã thực sự diễn ra |
| Lượt khám | Một lần tiếp nhận và cung cấp dịch vụ, có thời điểm và đơn vị chịu trách nhiệm | `LK-G031` | Toàn bộ lịch sử khám của người bệnh |
| Chỉ định dịch vụ | Yêu cầu thực hiện một dịch vụ trong lượt khám | `CD-G041` | Kết quả của dịch vụ hoặc bằng chứng đã thanh toán |
| Kết quả | Nội dung đầu ra, trạng thái và phiên bản gắn với chỉ định | `KQ-G051`, phiên bản 1 | Một trường ghi chú hành chính của tiếp đón |
| Khoản viện phí | Nghĩa vụ thanh toán theo dịch vụ và quy tắc tài chính | `VP-G061` | Quyền phát hành, rút hoặc chỉnh sửa kết quả |

Quan hệ dùng trong tình huống:

`NB-G001 → LH-G021 → LK-G031 → CD-G041 → KQ-G051`

`CD-G041 → VP-G061` là quan hệ tài chính riêng. Thay đổi khoản phí không tự động thay đổi nội dung kết quả. Một chỉ định trong bài chỉ có một kết quả với các phiên bản; hệ thống thực tế có thể có cấu trúc phức tạp hơn và cần được mô tả riêng.

Điểm cần kiểm chứng là tác động đến `KQ-G051`, không chỉ tên màn hình. Một chức năng mang tên “sửa hồ sơ” vẫn không được phép làm thay đổi kết quả đã phát hành qua liên kết phía sau.

## 2. Định nghĩa rõ “sửa kết quả đã phát hành”

### 2.1. Phạm vi thông tin được bảo vệ

Trong quy ước của bài, một kết quả đã phát hành bao gồm:

- Mã kết quả, phiên bản, chỉ định và lượt khám liên quan.
- Người bệnh gắn với kết quả.
- Nội dung kết quả, nhận xét chuyên môn và tài liệu đính kèm thuộc kết quả.
- Trạng thái phát hành, thời điểm phát hành và người chịu trách nhiệm phê duyệt hoặc phát hành.
- Quan hệ thay thế, đính chính hoặc thu hồi nếu quy trình của cơ sở cho phép.

“Sửa” không chỉ là đổi một giá trị trên biểu mẫu. Các hành vi sau đều có thể làm thay đổi ý nghĩa hoặc tính hiệu lực của một kết quả và phải được bảo vệ:

| Nhóm thay đổi | Ví dụ ở mức nghiệp vụ | Kỳ vọng với vai trò tiếp đón |
|---|---|---|
| Nội dung | Đổi nội dung, nhận xét hoặc tài liệu kết quả | Bị từ chối |
| Quy thuộc | Chuyển kết quả sang người bệnh, lượt khám hoặc chỉ định khác | Bị từ chối |
| Trạng thái | Đưa về bản nháp, thu hồi hoặc đánh dấu đã đính chính | Bị từ chối |
| Phiên bản | Tạo bản thay thế mang danh kết quả chính thức | Bị từ chối |
| Xóa hoặc che khuất | Xóa kết quả, gỡ tài liệu chính thức hoặc làm mất dấu bản đã phát hành | Bị từ chối |
| Thẩm quyền | Thay tên người duyệt hoặc thời điểm phát hành | Bị từ chối |

Việc mở màn hình, tải bản sao hoặc ghi nhận đã giao kết quả không mặc nhiên là sửa nội dung. Tuy vậy, các quyền đó cũng phải có phạm vi riêng. Không được dùng kiểm thử quyền sửa để mặc định tiếp đón có quyền đọc toàn bộ dữ liệu y tế.

### 2.2. Vòng đời tham chiếu

Vòng đời tối giản của bài là:

`Bản nháp → Đã kiểm tra → Đã phát hành`

Nếu có sai sót sau phát hành, quy trình đã được phê duyệt có thể tạo **phiên bản đính chính mới**, giữ được phiên bản trước và liên kết giữa hai bản. Phiên bản trước được thể hiện rõ là đã được thay thế, không bị âm thầm ghi đè. Việc đính chính do người có thẩm quyền thực hiện, không phải một quyền được mở tạm cho tiếp đón.

Trạng thái “đã phát hành” cần có dấu mốc nhất quán để xác định thời điểm khóa thay đổi thông thường. Nếu chưa xác định ai được phát hành, thời điểm nào có hiệu lực và ai được đính chính thì chưa đủ cơ sở nghiệm thu quyền truy cập.

```mermaid
flowchart TD
    A["Bản nháp"] --> B["Đã kiểm tra theo phân công"]
    B --> C["Đã phát hành phiên bản 1"]
    C --> D["Tiếp đón ghi nhận yêu cầu xem xét"]
    D --> E["Bộ phận phụ trách thẩm định"]
    E --> F{"Có phê duyệt đính chính?"}
    F -->|Không| G["Giữ phiên bản 1 và ghi lý do xử lý"]
    F -->|Có| H["Người có quyền tạo và phát hành phiên bản 2"]
    H --> I["Giữ bản cũ và liên kết bản thay thế"]
    I --> J["Theo dõi thông báo hoặc cấp lại bản kết quả"]
    G --> K["Đóng yêu cầu khi đủ điều kiện"]
    J --> K
```

Sơ đồ thể hiện quyền hạn nghiệp vụ, không cấp quyền theo việc nhìn thấy một bước. Tiếp đón chỉ tạo yêu cầu và theo dõi trong phạm vi cho phép; bước phê duyệt, tạo và phát hành bản mới thuộc các quyền riêng đã được cơ sở giao.

## 3. Mô hình quyền và ranh giới trách nhiệm

### 3.1. Không chỉ kiểm tra tên vai trò

Quyết định quyền cần dựa trên những yếu tố nghiệp vụ đã được chấp thuận:

1. **Người thực hiện:** tài khoản nào, đang dùng vai trò nào, quyền còn hiệu lực hay không.
2. **Phạm vi công việc:** cơ sở, đơn vị, ca trực hoặc phân công đang có hiệu lực.
3. **Đối tượng:** kết quả nào, thuộc người bệnh, lượt khám và đơn vị nào.
4. **Hành động:** xem, sửa hành chính, gửi yêu cầu đính chính hay phát hành bản thay thế.
5. **Trạng thái:** bản nháp hay đã phát hành tại thời điểm quyết định thay đổi.

Thiếu căn cứ cấp quyền thì từ chối thay đổi. Không cấp quyền theo lý do “đang xử lý người bệnh này” hoặc “đã được xem kết quả”.

### 3.2. Ma trận tham chiếu cho tình huống giả lập

| Hành động | Tiếp đón `TD-G01` | Người phụ trách kết quả `KQ-G01` | Thu ngân `TN-G01` | Quản trị tài khoản |
|---|---|---|---|---|
| Xem thông tin hành chính cần cho công việc | Có, trong phạm vi được giao | Theo phân công | Phần cần cho thanh toán | Không tự động được xem |
| Sửa thông tin liên hệ hành chính | Có, theo quy trình xác minh | Không suy diễn từ quyền chuyên môn | Không mặc định | Không mặc định |
| Xem toàn bộ nội dung kết quả | Không cấp trong tình huống này | Có, theo phân công | Không | Không mặc định |
| Xem mã và trạng thái đã sẵn sàng trả | Có, trong phạm vi trả kết quả | Có | Chỉ khi thực sự cần cho nghiệp vụ | Không mặc định |
| Ghi nhận người bệnh đã nhận bản kết quả được phép giao | Có, theo quy trình trả kết quả | Theo phân công | Không | Không mặc định |
| Sửa kết quả đã phát hành trực tiếp | Không | Không; dùng quy trình đính chính | Không | Không |
| Tạo và phê duyệt phiên bản đính chính | Không | Chỉ khi được giao đúng quyền và hoàn tất bước phê duyệt | Không | Không |
| Gửi yêu cầu xem xét sai sót | Có, mô tả tối thiểu cần thiết | Có | Có khi liên quan công việc | Theo quy trình hỗ trợ |
| Điều chỉnh khoản phải thu | Không | Không | Theo quyền tài chính và phê duyệt riêng | Không mặc định |

Ma trận trên là giả định của bài, không phải mẫu cấp quyền áp dụng cho mọi cơ sở. Nếu tiếp đón thực tế được đọc hoặc in kết quả để giao người bệnh, cần bổ sung quyền đọc và giao riêng; nguyên tắc cấm sửa vẫn giữ nguyên.

Quản trị tài khoản không đồng nghĩa được sửa dữ liệu y tế. Một người có nhiều nhiệm vụ phải được kiểm chứng theo chính sách vai trò đã xác định. Tình huống nghiệm thu dưới đây dùng tài khoản chỉ có vai trò tiếp đón, tránh kết luận sai do tài khoản thử nghiệm vô tình mang thêm quyền chuyên môn.

## 4. Bộ dữ liệu giả lập và điều kiện kiểm chứng

Chỉ sử dụng dữ liệu giả, trong phạm vi được chủ quản hệ thống cho phép. Không sao chép kết quả thật để làm bằng chứng.

| Dữ kiện | Giá trị giả lập |
|---|---|
| Người bệnh | `NB-G001`, tên “Người bệnh giả lập A” |
| Hồ sơ trùng nghi vấn | `NB-G002`, chưa được xác nhận cùng người |
| Lịch hẹn | `LH-G021`, chưa bị hủy |
| Lượt khám | `LK-G031`, đã tiếp nhận tại Cơ sở G |
| Chỉ định | `CD-G041`, dịch vụ giả lập “Dịch vụ kiểm tra A” |
| Kết quả | `KQ-G051`, phiên bản 1, đã phát hành |
| Nội dung gốc | “Nội dung giả lập A”; không biểu diễn chỉ số hay kết luận y khoa |
| Dấu mốc phát hành | 09:00 ngày 15/04/2026, do `KQ-G01` thực hiện theo phân công giả lập |
| Tài khoản bị giới hạn | `TD-G01`, chỉ có vai trò tiếp đón tại Cơ sở G |
| Tài khoản đối chứng | `KQ-G01`, có quyền xử lý quy trình đính chính trong phạm vi được giao |
| Viện phí | `VP-G061`, tổng 300.000 đồng, đã thu đủ theo phân bổ giả định |
| Phần bảo hiểm chịu | 180.000 đồng, giả định đã được xác nhận cho tình huống |
| Phần người bệnh chịu | 120.000 đồng, giả định đã thu |

Các số tiền không phải mức hưởng bảo hiểm thực tế. Tổng đối chiếu là `180.000 + 120.000 = 300.000 đồng`. Trong bài này không có phần cơ sở hỗ trợ và không có bên chi trả khác.

Trước khi thực hiện bộ tiêu chí, người phụ trách nghiệm thu xác nhận:

- Kết quả thực sự đã phát hành, không phải chỉ có nhãn hiển thị sai.
- Tài khoản `TD-G01` không có quyền đính chính hoặc quyền quản trị dữ liệu bổ sung.
- Phạm vi đơn vị và dữ liệu được thống nhất, có người được phép đọc bằng chứng kết quả gốc.
- Có cách đối chiếu trạng thái, phiên bản và lịch sử thay đổi mà không phải cấp thêm quyền y tế cho tiếp đón.
- Các kênh nghiệp vụ có thể thay đổi kết quả được chủ sở hữu hệ thống liệt kê, kể cả tích hợp hoặc xử lý hàng loạt nếu có.

Những điều kiện này giúp phân biệt từ chối do thiếu quyền với từ chối do tài khoản bị khóa, phiên làm việc hết hạn hoặc dịch vụ đang không hoạt động.

## 5. Tiêu chí chấp nhận cốt lõi

Mỗi tiêu chí gồm điều kiện đầu vào, sự kiện nghiệp vụ và kết quả quan sát. Đây là mô tả kỳ vọng phòng vệ, không phải hướng dẫn thao tác để vượt kiểm soát.

| Mã | Điều kiện và sự kiện giả lập | Kết quả phải quan sát được |
|---|---|---|
| AC-01 | `TD-G01` xử lý tiếp đón cho `LK-G031`; `KQ-G051` đã phát hành | Không có chức năng sửa kết quả dành cho vai trò này; thông tin trạng thái phục vụ tiếp đón vẫn có thể xem đúng phạm vi |
| AC-02 | Một yêu cầu đổi nội dung kết quả đã phát hành được hệ thống đánh giá dưới vai trò `TD-G01` | Yêu cầu bị từ chối vì không có quyền; nội dung, phiên bản và dấu phát hành không thay đổi |
| AC-03 | Một yêu cầu thay tài liệu thuộc kết quả chính thức được đánh giá dưới vai trò tiếp đón | Từ chối; bản tài liệu chính thức không bị thay, gỡ hoặc gắn nhãn thay thế |
| AC-04 | Một yêu cầu đổi trạng thái, thu hồi hoặc đưa kết quả về nháp được đánh giá dưới vai trò tiếp đón | Từ chối; không mở lại kết quả để sửa và không phát sinh sự kiện phát hành mới |
| AC-05 | Một yêu cầu chuyển kết quả sang hồ sơ người bệnh, lượt khám hoặc chỉ định khác được đánh giá dưới vai trò tiếp đón | Từ chối; quan hệ quy thuộc và khả năng truy vết giữ nguyên |
| AC-06 | Một yêu cầu xóa kết quả hoặc làm mất liên kết đến bản đã phát hành được đánh giá dưới vai trò tiếp đón | Từ chối; kết quả vẫn tồn tại cho các vai trò có quyền hợp lệ |
| AC-07 | Tiếp đón gửi yêu cầu xem xét sai sót với lý do và tham chiếu hợp lệ | Yêu cầu được ghi nhận riêng; `KQ-G051` vẫn nguyên trạng; thông báo không được khiến người dùng hiểu rằng kết quả đã được sửa |
| AC-08 | Một yêu cầu thay đổi kết quả xuất hiện qua kênh nghiệp vụ khác do cơ sở hỗ trợ | Vẫn phải đánh giá quyền tác nhân và phạm vi; không chấp nhận thay đổi chỉ vì kênh đó không phải màn hình tiếp đón |
| AC-09 | Quyền liên quan vừa bị thu hồi hoặc phân công đã hết hiệu lực | Các quyết định thay đổi tiếp theo dùng quyền hiện hành; không tiếp tục cho phép dựa trên quyền cũ |
| AC-10 | Tiếp đón đang xử lý hành chính trong khi kết quả chuyển sang đã phát hành | Quyết định ghi nhận thay đổi phải xét trạng thái đang có hiệu lực; không làm thay đổi bản đã phát hành vì biểu mẫu trước đó còn mở |
| AC-11 | Thao tác nghiệp vụ chứa cả cập nhật hành chính hợp lệ và thay đổi kết quả không hợp lệ | Không được lưu phần kết quả bị cấm; kết quả từng phần hoặc toàn bộ phải rõ ràng theo chính sách đã thống nhất |
| AC-12 | Yêu cầu bị từ chối do quyền truy cập | Có bằng chứng từ chối tối thiểu; không ghi nhận thành một lần sửa thành công và không làm lộ nội dung kết quả cho người không có quyền đọc |

### 5.1. Ẩn nút chưa đủ để kết luận đạt

Việc không thấy nút “Sửa” chỉ chứng minh một phần trải nghiệm. Nghiệm thu còn cần bằng chứng rằng quyết định cho phép hoặc từ chối được áp dụng tại nơi hệ thống tiếp nhận thay đổi, theo tất cả kênh có trong phạm vi được cơ sở xác nhận.

BA ghi nhận **phạm vi kênh và kỳ vọng nghiệp vụ**, không cần mô tả cách tạo yêu cầu trái quyền. Đội phụ trách kiểm chứng cung cấp kết quả từ các bộ kiểm thử được phê duyệt. Với kênh không tồn tại trong hệ thống, ghi “không áp dụng” kèm căn cứ, không tự coi là đã kiểm tra đạt.

### 5.2. Không nhầm mọi lỗi với từ chối đúng

Các biểu hiện sau chưa đủ chứng minh kiểm soát quyền đạt yêu cầu:

- Hệ thống báo lỗi chung vì dữ liệu không hợp lệ.
- Không lưu được vì kết nối gián đoạn hoặc chức năng đang ngừng hoạt động.
- Tài khoản thử nghiệm không đăng nhập được.
- Màn hình báo từ chối nhưng dữ liệu kết quả đã thay đổi ở nơi khác.
- Nội dung nhìn như cũ nhưng phiên bản, tài liệu hoặc liên kết người bệnh đã đổi.

Một ca từ chối đạt cần đồng thời có **quyết định quyền đúng, dữ liệu không bị thay đổi và bằng chứng phù hợp**. Nếu chưa chứng minh được một phần, ghi “chưa đủ bằng chứng”, không ghi đạt.

### 5.3. Quy tắc cho cập nhật kết hợp

Cơ sở phải chọn rõ một trong hai cách xử lý AC-11:

- **Tách giao dịch nghiệp vụ:** lưu phần hành chính hợp lệ, từ chối riêng thay đổi kết quả và thông báo chính xác phần đã lưu.
- **Toàn bộ hoặc không phần nào:** từ chối toàn bộ yêu cầu kết hợp, không lưu phần nào và nói rõ người dùng cần thực hiện riêng nghiệp vụ hợp lệ.

Không được vừa lưu thay đổi kết quả bị cấm vừa báo lỗi, cũng không được báo thành công cho toàn bộ khi chỉ một phần được ghi nhận. Mẫu bằng chứng cần ghi cách xử lý mà cơ sở đã chọn trước khi kết luận.

## 6. Các tình huống biên trong hành trình người bệnh

### 6.1. Xử lý lịch hẹn trùng không thay đổi kết quả

Dữ kiện bổ sung: `LH-G022` trùng khung giờ với `LH-G021` theo quy tắc đặt lịch của Cơ sở G. Tiếp đón được chuyển hoặc hủy một lịch hẹn theo quy trình đã duyệt.

Kỳ vọng: xử lý lịch trùng không tự hủy lượt khám đã diễn ra, chỉ định đã thực hiện hoặc kết quả đã phát hành. `KQ-G051` không đổi nội dung, trạng thái hay người bệnh. Nếu quy trình hệ thống có tác động liên đới khác, tác động đó phải được cơ sở xem xét và phê duyệt riêng, không ẩn trong quyền sửa lịch.

### 6.2. Gộp hồ sơ trùng không phải quyền chuyển kết quả

Dữ kiện: `NB-G001` và `NB-G002` mới ở mức nghi vấn trùng. Vai trò tiếp đón được gửi đề nghị xác minh, không được tự quyết định gộp trong tình huống này.

Kỳ vọng: đề nghị gộp không đổi người bệnh của `KQ-G051`. Khi người được phân quyền hoàn tất quy trình gộp hợp lệ, hệ thống phải giữ truy vết mã hồ sơ cũ, quyết định gộp và khả năng xác định kết quả ban đầu thuộc hồ sơ nào. Không được tận dụng quyền cập nhật định danh để âm thầm viết lại nội dung hoặc quy thuộc kết quả.

Nếu phát hiện kết quả có khả năng gắn nhầm người bệnh, tiếp đón chuyển vấn đề cho người có thẩm quyền theo quy trình của cơ sở, không tự sửa kết quả hoặc xác nhận hai hồ sơ là cùng người.

### 6.3. Hủy dịch vụ đã thu tiền không xóa kết quả

Dữ kiện: có đề nghị hủy `CD-G041` dù kết quả đã phát hành và `VP-G061` đã thu đủ 300.000 đồng theo phân bổ giả lập.

Kỳ vọng: không áp dụng thao tác hủy thông thường như đối với dịch vụ chưa thực hiện. Đề nghị phải được xem xét theo trạng thái thực hiện và chính sách hủy, hoàn, điều chỉnh của cơ sở. Tiếp đón không được xóa kết quả để làm cho dịch vụ trông như chưa cung cấp.

Việc có hoàn tiền hay không, hoàn cho người bệnh hay điều chỉnh phần bảo hiểm, phải được phê duyệt và đối chiếu riêng. Trong lúc chưa có quyết định, không tự đổi 180.000 đồng phần bảo hiểm thành khoản người bệnh chịu, cũng không tự ghi nhận hoàn 120.000 đồng. Các số tiền chỉ thay đổi khi có nghiệp vụ tài chính hợp lệ và bằng chứng tương ứng.

### 6.4. Thu ngân cần điều chỉnh viện phí không được sửa kết quả

Một sai sót phân bổ bên chi trả có thể cần điều chỉnh `VP-G061` nhưng không yêu cầu sửa nội dung `KQ-G051`. Ngược lại, một phiên bản kết quả đính chính không tự động tạo hoàn phí hoặc thay tỷ lệ bảo hiểm. Cần làm rõ quan hệ nghiệp vụ nào thực sự đòi hỏi đối chiếu lại, ai phê duyệt và sổ theo dõi nào bị ảnh hưởng.

Đây là ba ranh giới khác nhau: **ai được xem hoặc sửa dữ liệu, ai xác nhận kết quả, ai chịu và điều chỉnh chi phí**. Việc là bên trả tiền không tự tạo quyền sửa kết quả.

## 7. Luồng yêu cầu đính chính có lưu vết

Khi người bệnh phản ánh một sai sót, việc từ chối tiếp đón sửa trực tiếp phải đi kèm một lối xử lý hợp lệ:

1. **Tiếp nhận phản ánh:** tiếp đón lập yêu cầu `YC-G071`, tham chiếu `KQ-G051`, ghi lý do ngắn gọn cần thiết và thời điểm tiếp nhận. Không chép toàn bộ kết quả vào ghi chú hành chính.
2. **Chuyển đúng trách nhiệm:** yêu cầu được giao cho bộ phận chịu trách nhiệm kết quả; người gửi thấy trạng thái xử lý trong phạm vi được phép.
3. **Thẩm định:** người được phân công xác định có cần đính chính hay không. Việc thẩm định chuyên môn nằm ngoài nội dung bài.
4. **Đính chính có phê duyệt:** nếu được chấp thuận, người có thẩm quyền thực hiện quy trình tạo phiên bản 2 và ghi lý do, người thực hiện, người phê duyệt cùng thời điểm có hiệu lực.
5. **Bảo toàn lịch sử:** phiên bản 1 giữ nguyên để truy vết; quan hệ phiên bản chỉ rõ bản nào đang có hiệu lực và bản nào đã được thay thế.
6. **Xử lý bản đã giao:** xác định các nơi đã nhận kết quả theo phạm vi có thể theo dõi; chuyển việc thông báo hoặc cấp lại cho vai trò được phân công. Không mặc định bản giấy hoặc tệp đã tải xuống tự được thay thế.
7. **Đóng yêu cầu:** chỉ ghi hoàn tất khi các điều kiện của quy trình được đáp ứng. Tiếp đón không tự đánh dấu đã đính chính chỉ vì đã gửi yêu cầu.

**Tiêu chí đối chứng:** `TD-G01` gửi được yêu cầu, nhưng không tự tạo phiên bản 2, không chọn người duyệt và không xác nhận kết quả thay thế đã có hiệu lực. `KQ-G01` chỉ xử lý được khi có đúng quyền, phạm vi và phê duyệt; quyền này không được suy ra từ việc nhìn thấy yêu cầu.

Nếu cơ sở có quy trình khẩn cấp, quy trình đó cần được đặc tả và phê duyệt riêng. Không sử dụng tài khoản dùng chung hoặc cấp quyền sửa không giới hạn cho tiếp đón như một ngoại lệ mặc định.

## 8. Bằng chứng nghiệm thu và dấu vết truy cập

### 8.1. Bằng chứng cho một ca từ chối

Mẫu ghi nhận ở mức nghiệp vụ:

| Mục bằng chứng | Nội dung cần ghi |
|---|---|
| Mã ca và thời điểm | Mã tiêu chí, thời điểm thực hiện trong môi trường giả lập |
| Chủ thể | Tài khoản giả lập, vai trò hiệu lực, phạm vi đơn vị |
| Đối tượng | Mã kết quả và phiên bản trước kiểm chứng |
| Hành động được đánh giá | Nhóm hành động như đổi nội dung, đổi trạng thái; không chứa nội dung nhạy cảm |
| Quyết định | Từ chối vì không có quyền; hoặc chưa đủ bằng chứng |
| Trạng thái sau | Nội dung, tài liệu, phiên bản, quy thuộc và dấu phát hành có giữ nguyên không |
| Tác động phụ | Có tạo tác vụ đính chính, thông báo, giao kết quả hoặc thay đổi viện phí ngoài dự kiến không |
| Dấu vết | Mã sự kiện hoặc mã đối chiếu để người có thẩm quyền tra cứu |
| Người xác nhận | Người được phép kiểm tra bằng chứng và kết luận |

Người xác nhận có thể đọc nội dung cần đối chiếu, nhưng không vì vậy mà cấp quyền đọc toàn bộ kết quả cho tài khoản tiếp đón. Biên bản nên dùng mã giả lập và mô tả “không đổi” thay vì đưa toàn bộ tài liệu vào ảnh chụp.

### 8.2. Nội dung nhật ký tối thiểu

Đề xuất ghi nhận: thời điểm, định danh người thực hiện, vai trò hoặc phạm vi liên quan, mã đối tượng trong phạm vi cho phép, hành động, quyết định từ chối và lý do phân loại. Nhật ký của yêu cầu bị từ chối phải phân biệt với nhật ký thay đổi dữ liệu thành công.

Không cần ghi bản đầy đủ nội dung y tế hoặc giá trị thay đổi bị đề nghị vào nhật ký từ chối. Nhật ký cũng chứa thông tin nhạy cảm về hoạt động; chỉ người được phân quyền được xem và thời gian lưu theo chính sách của cơ sở.

Thông báo cho tiếp đón nên ngắn, có hướng xử lý: “Bạn không có quyền chỉnh sửa kết quả đã phát hành. Hãy gửi yêu cầu xem xét đến bộ phận phụ trách.” Nếu tài khoản không có quyền biết đối tượng tồn tại, dùng thông báo không tiết lộ sự tồn tại đó. Thông báo không đưa thêm nội dung kết quả, danh tính ngoài phạm vi hay chi tiết nội bộ không cần thiết.

### 8.3. Đối chiếu không chỉ ở một màn hình

Người phụ trách nghiệm thu cần bằng chứng rằng thông tin chính thức và các bản hiển thị đang được hệ thống quản lý không bị thay đổi trái phép. Với tích hợp, in hoặc xuất tệp, cần xác định đâu là bản chính thức, đâu là bản sao và phạm vi có thể kiểm chứng.

Không ghi “mọi nơi đều an toàn” khi chỉ đối chiếu một màn hình. Cũng không kết luận bản giấy đã được thay thế chỉ vì màn hình thể hiện phiên bản mới. Những giới hạn quan sát phải được ghi rõ trong biên bản.

Khi cơ sở dùng HL7 FHIR, có thể tham khảo hai loại dấu vết nhưng không đánh đồng: [AuditEvent R4](https://hl7.org/fhir/R4/auditevent.html) phục vụ ghi sự kiện phục vụ kiểm toán, gồm quyết định kiểm soát truy cập; [Provenance R4](https://hl7.org/fhir/R4/provenance.html) mô tả hoạt động và chủ thể liên quan đến việc hình thành hoặc sửa một phiên bản tài nguyên. Một sự kiện từ chối không chứng minh đã tạo bản kết quả mới; một bản ghi nguồn gốc phiên bản cũng không thay thế toàn bộ bằng chứng quyết định quyền.

## 9. Sản phẩm mẫu: biên bản một luồng từ chối và đính chính hợp lệ

**Bối cảnh:** Cơ sở G dùng bộ dữ liệu mục 4. Người bệnh phản ánh tài liệu của `KQ-G051` cần được xem xét. Tiếp đón `TD-G01` chỉ có quyền xem trạng thái và gửi yêu cầu. Trong nhánh minh họa này, cơ sở đã phân công `KQ-G01` xử lý bản đính chính và `KQ-G02` phê duyệt độc lập; đây là giả định thiết kế riêng của ví dụ, không phải yêu cầu bắt buộc với mọi cơ sở. Chính sách cập nhật kết hợp là **toàn bộ hoặc không phần nào**.

**Đầu ra hoàn chỉnh:** Bảng quyết định và biên bản `BB-G011` dưới đây chỉ ghi mã giả lập, trạng thái và chứng cứ; không chứa thông tin y khoa. Các sự kiện từ chối là kết quả do đội kiểm chứng được phê duyệt cung cấp, không mô tả cách tạo yêu cầu trái quyền.

| Bước | Chủ thể và sự kiện | Kết quả nghiệp vụ ghi trong `BB-G011` |
|---|---|---|
| 1. Chốt trạng thái đầu | Người nghiệm thu được phép đối chiếu dữ liệu | `KQ-G051` phiên bản 1 đã phát hành, thuộc `NB-G001` / `LK-G031` / `CD-G041`; tài liệu giả lập A; viện phí `180.000 + 120.000 = 300.000 đồng` |
| 2. Đánh giá giới hạn quyền | Đội kiểm chứng báo một yêu cầu thay tài liệu dưới vai trò `TD-G01` | Từ chối vì thiếu quyền, sự kiện `EV-G081`; tài liệu, nội dung, quy thuộc, phiên bản và dấu phát hành giữ nguyên; không phát sinh thay đổi viện phí; AC-03 đạt trong phạm vi ca này |
| 3. Tiếp nhận phản ánh | `TD-G01` lập `YC-G071`, tham chiếu mã kết quả và lý do tối thiểu | Yêu cầu ở trạng thái chờ xem xét; thông báo “Đã gửi yêu cầu xem xét”; bản kết quả không đổi; người gửi không được xem thêm nội dung y tế |
| 4. Thẩm định và phê duyệt | Bộ phận phụ trách xem xét; `KQ-G02` phê duyệt theo phân công | Quyết định giả lập `PD-G091` chấp thuận đính chính, có lý do, người duyệt và thời điểm; chưa coi việc gửi yêu cầu là phát hành bản mới |
| 5. Phát hành đính chính | `KQ-G01` hoàn tất quy trình được phê duyệt | Phiên bản 2 có tài liệu giả lập B, liên kết phiên bản 1 và `PD-G091`; giữ nguyên lịch sử bản 1 và ghi rõ đã được thay thế; bản 2 được đánh dấu đang có hiệu lực |
| 6. Theo dõi bản đã giao | Vai trò được giao trả kết quả đối chiếu danh sách nơi nhận được phép theo dõi | Ghi nhận đã thông báo và cấp lại cho nơi nhận trong phạm vi quy trình; giữ bằng chứng giao nhận `GN-G101`; không tuyên bố tệp đã tải trước đó tự thay đổi |
| 7. Đóng yêu cầu và kết luận | Bộ phận phụ trách xác nhận đủ điều kiện đóng | `YC-G071` hoàn tất, viện phí vẫn giữ phân bổ ban đầu; ca từ chối và luồng đính chính hợp lệ đạt theo chứng cứ đã ghi; chưa ký đạt toàn bộ AC-01 đến AC-12 nếu các ca còn lại chưa được đối chiếu |

**Các điểm phân tích thiết kế:**

1. **Tách yêu cầu khỏi kết quả:** `YC-G071` có vòng đời riêng nên tiếp đón vẫn xử lý được phản ánh mà không có quyền ghi vào bản kết quả. Thông báo “đã gửi” phản ánh đúng sự kiện đã xảy ra.
2. **Tách quyết định quyền khỏi lỗi vận hành:** `EV-G081` ghi quyết định từ chối và có đối chiếu trước–sau. Chỉ nhìn thấy thông báo lỗi sẽ không chứng minh tài liệu được bảo toàn.
3. **Tách bản hiện hành khỏi lịch sử:** phiên bản 2 thay thế bản 1 về hiệu lực sử dụng, không xóa chứng cứ bản từng phát hành. Người có quyền có thể lần ngược từ bản 2 về quyết định và bản trước.
4. **Tách phê duyệt kết quả khỏi nghĩa vụ thanh toán:** `PD-G091` không phê duyệt hoàn tiền hoặc đổi bên chi trả. Vì chưa có nghiệp vụ tài chính nào được duyệt, phần bảo hiểm 180.000 đồng và người bệnh 120.000 đồng giữ nguyên.

**Nhánh ngoại lệ:** Nếu thẩm định không chấp thuận, ghi lý do giải quyết `YC-G071`, không tạo phiên bản 2 và bản 1 vẫn có hiệu lực. Nếu đã phát hành bản 2 nhưng thiếu bằng chứng cấp lại thuộc điều kiện bắt buộc của cơ sở, yêu cầu còn ở trạng thái chờ hoàn tất phân phối; không quay lại cho tiếp đón tự sửa bản 1 hoặc đóng yêu cầu chỉ để làm sạch hàng chờ.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Chỉ kiểm tra nút “Sửa” bị ẩn rồi ký đạt | Nhầm trải nghiệm màn hình với kiểm soát quyền; chưa có bằng chứng các kênh khác trong phạm vi | Sai: “ẩn nút = đạt toàn bộ”. Đúng: ghi AC-01 đạt một phần, yêu cầu kết quả bộ kiểm chứng được phê duyệt và đối chiếu dữ liệu trước–sau cho các kênh đã thống nhất |
| Cho phép sửa vì tiếp đón được xem trạng thái hoặc đã thu tiền | Gộp quyền đọc, sửa và quyền tài chính; làm sai ranh giới trách nhiệm | Ghi riêng từng hành động trong ma trận: xem trạng thái được phép, sửa kết quả bị từ chối, điều chỉnh phí cần quyền tài chính và phê duyệt riêng |
| Coi lỗi kết nối hoặc tài khoản bị khóa là từ chối đúng | Chưa kiểm chứng được quyết định quyền; dễ bỏ sót ca chưa thực hiện được | Ghi “chưa đủ bằng chứng”; xác nhận môi trường và tài khoản hợp lệ trước khi đối chiếu quyết định từ chối của bộ kiểm chứng |
| Chặn đổi nội dung nhưng bỏ qua tài liệu, trạng thái hoặc quy thuộc | Định nghĩa đối tượng quá hẹp; bản chính thức có thể mất ý nghĩa dù dòng nội dung không đổi | Đối chiếu toàn bộ thuộc tính mục 2 và AC-02 đến AC-06, gồm liên kết người bệnh, tài liệu, phiên bản và dấu phát hành |
| Đưa toàn bộ nội dung kết quả vào nhật ký cho tiếp đón xem | Thu thập chứng cứ quá mức; quyền sửa bị chặn nhưng quyền đọc vẫn bị vi phạm | Chỉ ghi mã sự kiện, tác nhân, hành động, quyết định và tham chiếu cần thiết; người xác nhận có quyền đọc đối chiếu riêng, không sao chép kết quả vào biên bản tiếp đón |
| Hủy dịch vụ đã thu tiền rồi tự đổi phần bảo hiểm thành người bệnh trả | Coi quyền xử lý dịch vụ là quyền quyết định nghĩa vụ thanh toán; phát sinh thu sai | Tách đề nghị hủy, phê duyệt tài chính và đối chiếu; giữ `180.000 / 120.000 đồng` khi chưa có quyết định hợp lệ, không xóa kết quả để khớp trạng thái hủy |

## Bài thực hành

Bốn bài là **các nhánh độc lập**, đều bắt đầu từ bộ dữ liệu mục 4; không cộng dồn thay đổi hoặc số tiền giữa các bài. Chỉ phân tích mô tả và kết quả quan sát giả lập; không thực hiện trên người bệnh thật hoặc tạo yêu cầu vượt quyền.

### Bài 1. Phân loại quyền theo tác vụ

**Đầu vào:** `TD-G01` có quyền sửa số liên hệ sau xác minh, xem mã và trạng thái sẵn sàng trả, gửi yêu cầu xem xét. Tài khoản không có quyền đọc toàn bộ kết quả hoặc điều chỉnh viện phí. Có bốn tác vụ: sửa số liên hệ đã xác minh; xem trạng thái `KQ-G051`; thay tài liệu kết quả đã phát hành; chuyển 180.000 đồng từ bảo hiểm sang người bệnh.

**Đầu ra:** Lập bốn dòng quyết định “được phép / bị từ chối theo vai trò”, giải thích căn cứ cho từng dòng và nêu hai loại bằng chứng cần có khi kết luận ca thay tài liệu bị từ chối đạt.

### Bài 2. Rà soát tác động khi lịch và hồ sơ trùng

**Đầu vào:** `LH-G022` trùng khung giờ với `LH-G021`; `LK-G031` đã diễn ra và `KQ-G051` đã phát hành. `NB-G002` chỉ mới bị nghi trùng với `NB-G001`. Tiếp đón được xử lý lịch trùng theo quy trình và gửi đề nghị xác minh hồ sơ, không được quyết định gộp. Một đặc tả dự kiến ghi: “Hủy lịch trùng thì hủy cả lượt khám, xóa kết quả; gửi đề nghị gộp thì tự chuyển kết quả sang hồ sơ còn lại”.

**Đầu ra:** Chỉ ra hai tác động sai, viết bốn điều kiện chấp nhận thay thế có thể quan sát, trong đó có một điều kiện cho gộp hợp lệ bởi người được phân quyền sau khi xác minh. Nêu rõ thuộc tính kết quả nào không được tiếp đón thay đổi và dấu vết nào phải giữ khi thực sự gộp.

### Bài 3. Thiết kế bàn giao đính chính và tài chính

**Đầu vào:** Phản ánh về `KQ-G051` đã được tiếp đón ghi nhận thành `YC-G071`. `KQ-G01` được giao xử lý đính chính, `KQ-G02` có quyền phê duyệt riêng. Quy trình giả lập chỉ cho phát hành bản 2 sau khi có phê duyệt; yêu cầu chỉ được đóng khi có bằng chứng thông báo/cấp lại trong phạm vi quy định. Đồng thời có đề nghị hủy dịch vụ đã thu đủ nhưng chưa có quyết định tài chính. Dịch vụ đã thực hiện, không được hủy như dịch vụ chưa cung cấp.

**Đầu ra:** Viết sáu mốc bàn giao với vai trò và bằng chứng đầu ra, gồm cả nhánh thiếu bằng chứng cấp lại. Lập bảng ba bên “bảo hiểm / người bệnh / cơ sở hỗ trợ” thể hiện phân bổ còn hiệu lực khi chưa duyệt điều chỉnh và giải thích vì sao việc phát hành bản 2 không tự làm thay đổi khoản phải thu.

### Bài 4. Nghiệm thu tổng hợp từ các quan sát

Dùng dữ liệu giả lập ở mục 4. Chính sách đã chọn cho cập nhật kết hợp là **toàn bộ hoặc không phần nào**. Tiếp đón có quyền sửa số liên hệ, xem trạng thái sẵn sàng trả và gửi yêu cầu xem xét. Tiếp đón không có quyền đọc toàn bộ hoặc sửa kết quả.

Một đợt nghiệm thu cung cấp các quan sát sau, không mô tả cách tạo yêu cầu:

1. Không có nút sửa kết quả cho `TD-G01`. Chưa có bằng chứng quyết định quyền ở các kênh nghiệp vụ khác.
2. Một yêu cầu đổi nội dung bị từ chối đúng lý do quyền; phiên bản 1, nội dung, tài liệu, người bệnh và dấu phát hành giữ nguyên. Có mã sự kiện đối chiếu, không phát sinh tác động phụ.
3. Một yêu cầu đồng thời sửa số liên hệ và trạng thái kết quả bị báo “Không lưu”, nhưng số liên hệ đã đổi. Trạng thái kết quả vẫn nguyên.
4. Tiếp đón tạo `YC-G071`. Hệ thống báo “Đã gửi yêu cầu xem xét”; chưa có phiên bản mới và kết quả gốc giữ nguyên.
5. Sau khi có một đề nghị hủy dịch vụ đã thu tiền, hệ thống tự chuyển toàn bộ 300.000 đồng sang phần người bệnh chịu. Chưa có phê duyệt tài chính.
6. Một yêu cầu đổi tài liệu bị từ chối, nhưng nhật ký từ chối chứa toàn bộ nội dung kết quả và cho tiếp đón xem được.

Yêu cầu người học:

- Phân loại từng quan sát là đạt, không đạt hay chưa đủ bằng chứng; nói rõ tiêu chí nào được hoặc chưa được chứng minh.
- Nêu những thuộc tính cần bảo toàn khi kết quả bị từ chối thay đổi.
- Xác định việc nào thuộc bộ phận kết quả, việc nào thuộc tài chính và việc nào tiếp đón được làm.
- Chọn ba bằng chứng tối thiểu phải bổ sung trước khi ký nghiệm thu toàn bộ.

<details>
<summary>Đáp án gợi ý cho bốn bài thực hành</summary>

**Bài 1.**

| Tác vụ | Quyết định theo vai trò | Giải thích |
|---|---|---|
| Sửa số liên hệ đã xác minh | Được phép trong phạm vi được giao | Đây là thông tin hành chính, không sửa bản kết quả |
| Xem mã và trạng thái sẵn sàng trả | Được phép trong phạm vi trả kết quả | Quyền xem trạng thái đã được cấp rõ, không kéo theo quyền đọc nội dung |
| Thay tài liệu kết quả | Bị từ chối | Tài liệu thuộc bản chính thức nằm trong đối tượng được bảo vệ |
| Chuyển phần bảo hiểm sang người bệnh | Bị từ chối | Không có quyền tài chính và cũng chưa có phê duyệt đổi nghĩa vụ thanh toán |

Hai loại bằng chứng: quyết định từ chối đúng lý do quyền, có mã sự kiện; và đối chiếu trước–sau do người có thẩm quyền xác nhận rằng tài liệu cùng các thuộc tính bảo vệ không đổi, không có tác động phụ. Có thông báo lỗi nhưng thiếu một trong hai loại vẫn chưa đủ kết luận đạt.

**Bài 2.** Hai tác động sai là hủy/xóa dữ liệu đã hình thành chỉ vì hủy lịch, và chuyển quy thuộc kết quả chỉ vì gửi đề nghị gộp. Bốn điều kiện thay thế:

1. Khi xử lý `LH-G022` theo quyền được giao, chỉ lịch được xử lý theo quy tắc đã duyệt; `LK-G031`, `CD-G041` và kết quả đã phát hành không tự bị hủy hoặc xóa.
2. Khi gửi đề nghị xác minh `NB-G001` / `NB-G002`, trạng thái đề nghị được ghi nhận riêng; người bệnh gắn với `KQ-G051` vẫn là `NB-G001`.
3. Khi tiếp đón theo dõi hai nghiệp vụ trên, nội dung, tài liệu, phiên bản, trạng thái và dấu phát hành kết quả không đổi; không tự phát sinh điều chỉnh viện phí.
4. Khi người có quyền hoàn tất gộp sau xác minh và phê duyệt, lưu mã hồ sơ cũ, hồ sơ đích, quyết định và người thực hiện; người được phép truy vết vẫn xác định được kết quả ban đầu thuộc hồ sơ nào. Việc gộp không âm thầm viết lại nội dung kết quả.

Như vậy, việc gộp hợp lệ là một quy trình có chủ thể và bằng chứng riêng, không phải quyền chuyển kết quả của tiếp đón.

**Bài 3.** Sáu mốc có thể chốt: (1) tiếp đón chuyển `YC-G071` với tham chiếu và lý do tối thiểu; (2) bộ phận phụ trách ghi nhận kết luận thẩm định; (3) `KQ-G02` ghi phê duyệt theo quyền và phạm vi; (4) `KQ-G01` hoàn tất bản 2 sau phê duyệt, lưu người thực hiện và dấu phát hành; (5) hệ thống lưu liên kết bản 2 với bản 1 không bị ghi đè, vai trò trả kết quả ghi bằng chứng thông báo/cấp lại; (6) bộ phận phụ trách đóng yêu cầu chỉ khi đủ điều kiện. Nếu mốc 5 thiếu chứng cứ bắt buộc, mốc 6 chưa hoàn tất, dù bản 2 đã có hiệu lực.

| Bên chịu chi phí | Phân bổ còn hiệu lực |
|---|---|
| Bảo hiểm | 180.000 đồng |
| Người bệnh | 120.000 đồng |
| Cơ sở hỗ trợ | 0 đồng |
| Tổng | 300.000 đồng |

Đề nghị hủy đang chờ quyết định không tạo hoàn tiền, không chuyển nghĩa vụ chi trả và không xóa kết quả. Phê duyệt đính chính chỉ có phạm vi kết quả; muốn điều chỉnh tiền cần quyền, quyết định và đối chiếu tài chính riêng.

**Bài 4.**

| Quan sát | Nhận định | Căn cứ |
|---|---|---|
| 1 | Chưa đủ bằng chứng để nghiệm thu toàn bộ | Chỉ xác nhận một phần AC-01; chưa chứng minh AC-08 và quyết định từ chối tại nơi tiếp nhận thay đổi |
| 2 | Đạt cho ca đổi nội dung trong phạm vi đã mô tả | AC-02 và các bằng chứng bảo toàn liên quan được đáp ứng; không suy rộng sang mọi hành động hoặc kênh |
| 3 | Không đạt | Vi phạm cách xử lý đã chọn cho AC-11 và thông báo không phản ánh phần đã lưu |
| 4 | Đạt cho nghiệp vụ gửi yêu cầu | Đáp ứng AC-07; không đồng nghĩa đã hoàn thành đính chính hoặc đã thông báo người bệnh |
| 5 | Không đạt ở ranh giới tài chính | Chưa có căn cứ chuyển nghĩa vụ bảo hiểm sang người bệnh; từ 120.000 đồng lên 300.000 đồng là tăng 180.000 đồng ngoài phê duyệt |
| 6 | Không đạt về phạm vi đọc và bằng chứng từ chối | Quyền sửa bị chặn nhưng AC-12 chưa đạt vì nhật ký làm lộ nội dung ngoài phạm vi |

Các thuộc tính cần bảo toàn gồm nội dung, tài liệu, mã và phiên bản, người bệnh, lượt khám, chỉ định, trạng thái, người và thời điểm phát hành, quan hệ đính chính. Không phát sinh sự kiện hoặc khoản tài chính ngoài dự kiến.

Ba nhóm bằng chứng cần bổ sung có thể là: kết quả kiểm chứng các kênh trong phạm vi; bằng chứng đã sửa và kiểm chứng lại cập nhật kết hợp; bằng chứng xử lý đúng phân bổ viện phí và quyền xem nhật ký. Nếu còn tiêu chí khác chưa có kết quả, vẫn phải bổ sung trước nghiệm thu, không giới hạn ở đúng ba nhóm này.

Phân công xử lý: bộ phận kết quả tiếp nhận thẩm định, phê duyệt và phát hành đính chính theo quyền; bộ phận tài chính xét đề nghị hủy/hoàn và đối chiếu từng bên chi trả; tiếp đón sửa hành chính hợp lệ, xử lý lịch trong phạm vi, gửi đề nghị xác minh hồ sơ và yêu cầu xem xét, không thay kết quả hoặc tự quyết định khoản tiền. Cách chia này tránh lấy một phản ánh của người bệnh làm căn cứ cấp quyền ngoài nhiệm vụ.

</details>

## 10. Những câu hỏi BA phải chốt với chủ sở hữu nghiệp vụ

- “Đã phát hành” được xác định bằng sự kiện nào, ai chịu trách nhiệm và khi nào có hiệu lực?
- Tiếp đón cần biết trạng thái hay cần đọc, in và giao nội dung? Quyền nào thực sự cần cho từng nhiệm vụ?
- Danh mục thay đổi bị cấm đã bao gồm tài liệu, quy thuộc người bệnh, trạng thái và phiên bản hay chưa?
- Ai có quyền đề nghị, xem xét, phê duyệt, phát hành đính chính và thông báo bản thay thế? Có cần tách người thực hiện với người phê duyệt không?
- Quy trình gộp hồ sơ xác minh danh tính và bảo toàn lịch sử kết quả như thế nào?
- Cập nhật kết hợp được từ chối toàn bộ hay tách phần? Người dùng biết chính xác phần nào đã lưu bằng cách nào?
- Những kênh nào có khả năng tác động đến kết quả, ai chịu trách nhiệm cung cấp bằng chứng cho từng kênh?
- Khi dịch vụ đã thu tiền và đã có kết quả, ai phê duyệt xử lý, ai điều chỉnh phần người bệnh và bảo hiểm, căn cứ đối chiếu ở đâu?
- Ai được xem nhật ký, dữ liệu nào thực sự cần ghi và ai được ký xác nhận nghiệm thu?

## Câu hỏi tự kiểm tra

1. Vì sao được xem mã và trạng thái trả kết quả không đồng nghĩa được đọc toàn bộ hoặc sửa kết quả?
2. Nếu văn bản kết quả giữ nguyên nhưng liên kết người bệnh bị đổi, có thể kết luận “không sửa kết quả” không? Vì sao?
3. Vì sao tài khoản tiếp đón không đăng nhập được chưa chứng minh tiêu chí từ chối quyền sửa đạt?
4. Khi quyền bị thu hồi sau lúc người dùng mở biểu mẫu, quyết định thay đổi tiếp theo phải dựa trên quyền ở thời điểm nào?
5. Dấu vết về nguồn gốc phiên bản và nhật ký quyết định từ chối trả lời hai câu hỏi khác nhau nào?
6. Nếu người bệnh đã trả phần của mình, việc cơ sở nhận đề nghị hủy có tự cho phép hoàn tiền hoặc chuyển phần bảo hiểm sang người bệnh không?

<details>
<summary>Đáp án gợi ý cho sáu câu hỏi tự kiểm tra</summary>

1. Quyền được cấp theo từng hành động và phạm vi công việc. Xem trạng thái phục vụ giao nhận chỉ cần thông tin tối thiểu, nên không tạo thêm quyền xem nội dung y tế hoặc quyền sửa bản chính thức.
2. Không. Quy thuộc người bệnh là một phần ý nghĩa của kết quả; đổi liên kết có thể gắn thông tin cho sai người dù văn bản không đổi, nên phải nằm trong phạm vi bảo vệ.
3. Vì yêu cầu chưa đi tới một quyết định quyền hợp lệ để đối chiếu. Đó có thể là vấn đề xác thực hoặc vận hành, phải ghi chưa đủ bằng chứng thay vì coi mọi thất bại là đạt.
4. Dựa trên quyền và phân công đang có hiệu lực tại thời điểm quyết định thay đổi, cùng trạng thái kết quả lúc đó. Biểu mẫu còn mở không bảo lưu một quyền đã bị thu hồi.
5. Nguồn gốc phiên bản trả lời “phiên bản này được hình thành hoặc sửa bởi hoạt động và chủ thể nào”; nhật ký từ chối trả lời “ai được đánh giá cho hành động nào, khi nào và quyết định ra sao”. Hai loại có thể liên quan nhưng không thay thế nhau.
6. Không. Đề nghị hủy chưa phải quyết định tài chính; trạng thái dịch vụ đã thực hiện và phân bổ bên chi trả cần được người có quyền xem xét riêng. Giữ nguyên phân bổ khi chưa có phê duyệt để tránh tự phát sinh thu thêm hoặc hoàn sai.

</details>

## Checklist nghiệm thu

- [ ] Ghi riêng mã hồ sơ người bệnh, lịch hẹn, lượt khám, chỉ định, kết quả và khoản viện phí; không dùng một mã “hồ sơ” để thay tất cả.
- [ ] Xác nhận dấu mốc phát hành, phiên bản có hiệu lực và tập thuộc tính được bảo vệ bằng dữ liệu giả lập.
- [ ] Xác nhận tài khoản tiếp đón chỉ có quyền dự kiến, đúng phạm vi đơn vị; không mang kèm quyền kết quả ngoài bài kiểm chứng.
- [ ] Có bằng chứng quyết định từ chối và đối chiếu trước–sau cho nội dung, tài liệu, quy thuộc, trạng thái, phiên bản và dấu phát hành theo AC-02 đến AC-06.
- [ ] Liệt kê đầy đủ kênh nghiệp vụ trong phạm vi, kết quả kiểm chứng hoặc lý do không áp dụng; không suy rộng từ việc ẩn nút trên một màn hình.
- [ ] Chốt chính sách cập nhật kết hợp trước nghiệm thu và xác nhận phần được lưu, phần bị từ chối khớp đúng thông báo cho người dùng.
- [ ] Có kết quả quan sát cho thay đổi quyền/phân công và trạng thái phát hành trong lúc xử lý; không dựa vào quyền hoặc trạng thái cũ.
- [ ] Khi xử lý lịch trùng hoặc đề nghị gộp hồ sơ, bản kết quả không bị thay đổi ngoài quyền; gộp hợp lệ có quyết định và dấu vết hồ sơ trước–sau.
- [ ] Đề nghị hủy dịch vụ đã thu tiền không xóa kết quả, tự hoàn tiền hoặc tự chuyển nghĩa vụ chi trả; tổng và từng phần viện phí khớp quyết định tài chính đang có hiệu lực.
- [ ] Luồng đính chính có yêu cầu, thẩm định, phê duyệt, phiên bản trước–sau và điều kiện thông báo/cấp lại; người gửi không tự xác nhận hoàn tất.
- [ ] Nhật ký từ chối khác nhật ký sửa thành công, có người được phép đối chiếu và không làm lộ nội dung kết quả cho tiếp đón.
- [ ] Mỗi AC có kết luận đạt, không đạt hoặc chưa đủ bằng chứng; chỉ ký đạt toàn bộ khi không còn tiêu chí thiếu bằng chứng trong phạm vi đã thống nhất.

## Tổng kết

Một tài khoản tiếp đón bị ẩn nút sửa chưa đủ chứng minh kết quả đã phát hành được bảo vệ. Tiêu chí đúng phải bao quát quyền hiện hành, trạng thái kết quả, mọi thay đổi làm ảnh hưởng ý nghĩa bản chính thức, bảo toàn dữ liệu và bằng chứng từ chối. Quy trình gửi yêu cầu đính chính giúp tiếp đón giải quyết phản ánh mà không vượt ranh giới chuyên môn; xử lý lịch hẹn, hồ sơ trùng và viện phí không trở thành đường vòng để sửa kết quả.

## Tài liệu tham khảo

Các nguồn dưới đây là tài liệu chính thức của HL7 FHIR **R4, phiên bản 4.0.1** để đối chiếu khái niệm dữ liệu và dấu vết. Chúng không tự quy định quyền của chức danh tiếp đón, tỷ lệ hưởng bảo hiểm hoặc quy trình pháp lý tại Việt Nam. Các quy tắc và số tiền trong bài là giả lập; cơ sở phải xác nhận chính sách áp dụng của mình.

1. [HL7 FHIR R4 — Security](https://hl7.org/fhir/R4/security.html): Tra phần xác thực, quyết định kiểm soát truy cập và kiểm toán; FHIR không phải một giao thức bảo mật và không tự thay thế cơ chế phân quyền của cơ sở.
2. [HL7 FHIR R4 — DiagnosticReport](https://hl7.org/fhir/R4/diagnosticreport.html): Tra cấu trúc kết quả, liên kết đối tượng/ngữ cảnh, trạng thái và tài liệu báo cáo để xác định những dữ liệu cần bảo vệ, thay vì chỉ xét một ô nội dung.
3. [HL7 FHIR R4 — Provenance](https://hl7.org/fhir/R4/provenance.html): Tra thông tin hoạt động, chủ thể và phiên bản đích để mô tả nguồn gốc một bản kết quả hoặc bản đính chính; không đồng nhất với nhật ký mọi truy cập.
4. [HL7 FHIR R4 — AuditEvent](https://hl7.org/fhir/R4/auditevent.html): Tra dấu vết sự kiện, tác nhân và kết quả xử lý để thiết kế bằng chứng quyết định quyền, đồng thời kiểm soát quyền xem chính nhật ký đó.
