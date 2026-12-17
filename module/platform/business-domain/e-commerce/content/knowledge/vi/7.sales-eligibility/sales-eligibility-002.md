# Xác định phạm vi bán theo kênh, vùng và nhóm khách

> Trọng tâm là xác định một chào bán có được nhận mua trong đúng ngữ cảnh của khách hay không, trước khi cửa hàng hứa giao hàng hoặc khởi tạo thu tiền. Nguyên tắc cốt lõi là kiểm tra đồng thời kênh bán, vùng áp dụng và nhóm khách ở cấp dòng: nhìn thấy sản phẩm, đủ tồn hoặc có mã giảm giá không tự chứng minh được quyền mua.

## Mục tiêu học tập

- Tách phạm vi được bán khỏi khả năng giao, tồn khả dụng và điều kiện hưởng ưu đãi.
- Đặc tả quy tắc kết hợp kênh, vùng và nhóm khách mà không tạo các trường hợp được bán ngoài chủ ý.
- Xác định nguồn ngữ cảnh, thời điểm đánh giá và cách xử lý dữ liệu chưa xác minh khi chốt giỏ.
- Viết kết quả nghiệp vụ khi khách đổi kênh, địa chỉ hoặc tài khoản, bao gồm tranh sản phẩm cuối và yêu cầu gửi lại.
- Bảo toàn căn cứ giá, quyền mua và quyền hoàn của từng dòng sau khi đơn đã được chấp nhận.

## 1. Phạm vi bán là quyết định về một chào bán trong ngữ cảnh

Một sản phẩm có thể xuất hiện trên website, ứng dụng và cổng mua doanh nghiệp, nhưng không nhất thiết được nhận mua ở mọi nơi. Cũng một sản phẩm, cửa hàng có thể chỉ mở một chào bán cho tài khoản doanh nghiệp đã duyệt, chỉ phục vụ một vùng giao hoặc chỉ nhận qua một kênh cụ thể.

Đơn vị kiểm tra nên đủ để biết **khách đang mua chào bán nào, của ai, với điều kiện gì**. Trong hệ thống đơn giản, sản phẩm và chào bán có thể cùng được biểu diễn trên một màn hình. Điều đó không làm mất khác biệt về ý nghĩa nghiệp vụ.

Ví dụ, mẫu bình P có hai chào bán:

- Chào bán A do cửa hàng Mộc cung cấp qua website và ứng dụng, dành cho khách có tài khoản trong vùng R1.
- Chào bán B do một nhà bán khác cung cấp trên sàn, chỉ nhận trong vùng R2 với điều kiện giao riêng.

Khách ở R2 không mua được A không có nghĩa sản phẩm P không thể mua ở đâu cả. Tuy nhiên, hệ thống không được tự đổi từ A sang B mà giữ nguyên bên bán, giá, phí và chính sách cũ. Đề xuất phương án thay thế là một bước cần khách nhìn thấy và chấp nhận.

### 1.1. Ba chiều phạm vi trả lời ba câu hỏi riêng

| Chiều | Câu hỏi cần trả lời | Dữ liệu không đủ để kết luận |
|---|---|---|
| Kênh bán | Yêu cầu mua này có đi qua kênh được phép nhận chào bán không? | Khách mở một đường dẫn vốn được chia sẻ từ ứng dụng |
| Vùng | Địa điểm hoặc phạm vi phục vụ liên quan đến lần mua thuộc vùng nào? | Vị trí IP, địa chỉ mặc định cũ hoặc vị trí hiện tại của điện thoại |
| Nhóm khách | Chủ thể mua có thuộc nhóm được phép tại thời điểm đánh giá không? | Khách tự chọn nhãn “doanh nghiệp”, có email công ty hoặc từng thuộc nhóm đó |

Khi một giỏ có nhiều dòng, mỗi dòng có thể cho kết quả khác nhau. Được mua túi không suy ra được mua bình; nhà bán A được phục vụ R1 không suy ra nhà bán B cũng vậy.

### 1.2. Không gộp bốn quyết định vào một nhãn “còn hàng”

| Quyết định | Ví dụ kết quả | Việc còn phải kiểm tra |
|---|---|---|
| Được phép nhận bán | Chào bán được mở cho website, R1, khách có tài khoản | Có nguồn hàng và phương án giao phù hợp không |
| Có thể đáp ứng | Có tuyến giao và loại kiện phù hợp địa chỉ đã chọn | Còn đủ lượng có thể dành riêng không |
| Giữ được tài nguyên | Đã giữ hai bình cho đúng yêu cầu | Giá, ưu đãi và những điều kiện cuối còn hợp lệ không |
| Được hưởng ưu đãi | Khách thành viên được giảm 10% ở dòng bình | Điều này không thay cho quyền mua và không chứng minh tiền đã thu |

Khách có thể được phép mua nhưng không được miễn phí giao. Ngược lại, một mã ưu đãi đang hiển thị có thể áp dụng cho vùng rộng hơn phạm vi phục vụ của chào bán; mã không được dùng để vượt giới hạn nhận bán.

## 2. Đặc tả từng chiều sao cho hệ thống lấy được ngữ cảnh đúng

### 2.1. Kênh bán không phải kênh thông báo hoặc một chuỗi khách tự khai

Trong bài này, kênh bán là ngữ cảnh thương mại cửa hàng chấp nhận cho việc đặt mua, chẳng hạn `WEB`, `APP` và `PORTAL_B2B`. Email xác nhận, tin nhắn chăm sóc khách hàng hoặc quảng cáo đưa khách đến sản phẩm không tự trở thành kênh bán của giao dịch.

Cần làm rõ các điểm sau:

1. **Điểm ghi nhận kênh:** hệ thống xác lập kênh từ giao diện hoặc luồng đặt mua đã được nhận diện, không tin trực tiếp một trường do khách sửa thành `APP`.
2. **Phạm vi hiệu lực:** kênh của lượt xem, giỏ và yêu cầu chốt có thể khác nhau. Chính sách phải chỉ ra mốc dùng để xét quyền mua hoặc giá, không mặc định lấy kênh đầu tiên mãi mãi.
3. **Chuyển tiếp hợp lệ:** khách có thể được phép chuyển giỏ từ website sang ứng dụng, nhưng cần đánh giá lại các điều kiện gắn với kênh tại mốc đã quy định.
4. **Dấu vết sau chốt:** đơn giữ được kênh đã dùng để chấp nhận giao dịch. Mở đơn trên một thiết bị khác không biến đơn cũ thành đơn của kênh mới.

Nếu cửa hàng chỉ mở một mẫu hàng trên ứng dụng, đường dẫn sâu mở được trang web không được coi là đã đáp ứng điều kiện ứng dụng. Giao diện web có thể giải thích cách mua phù hợp, nhưng thao tác chốt ở web vẫn phải theo quy tắc chặn đã công bố.

Kênh cũng có thể liên quan đến nhà bán hoặc đơn vị vận hành khác nhau. Không dùng một quy tắc toàn sàn để ghi đè phạm vi riêng của một chào bán khi chưa có thỏa thuận nghiệp vụ tương ứng.

### 2.2. Vùng phải có đối tượng áp dụng và cách phân giải

Từ “vùng bán” có thể chỉ nơi giao kiện, điểm nhận hàng, khu vực cung cấp dịch vụ hoặc phạm vi khác. Bài học này dùng **vùng giao của địa chỉ khách đã chọn cho lần mua**. Nếu module thực tế còn có địa chỉ thanh toán hoặc nơi đặt trụ sở công ty, phải đặt tên và quy tắc riêng cho từng loại.

Một quy tắc vùng đủ rõ cần có:

- Bộ định danh vùng ổn định, không chỉ tên hiển thị tự do.
- Dữ liệu đầu vào để phân giải vùng, ví dụ phần địa chỉ đã chuẩn hóa và mã điểm nhận nếu có.
- Ranh giới bao gồm và loại trừ, cùng thứ tự áp dụng khi có ngoại lệ.
- Kết quả khi chưa đủ dữ liệu hoặc địa chỉ nằm ngoài vùng đã cấu hình.
- Phiên bản và thời điểm hiệu lực, nhất là khi cửa hàng đổi ranh giới phục vụ.

Không lấy địa chỉ mặc định trong tài khoản thay cho địa chỉ hiện tại của phiên chốt. Khách có thể đặt quà cho người khác, hoặc vừa chọn nơi nhận khác với nhà riêng. Đổi mặc định ở sổ địa chỉ cũng không được âm thầm đổi vùng của đơn đã chốt.

Nếu giỏ cho phép giao nhiều nơi, phạm vi vùng phải gắn được với phần lượng tương ứng. Ví dụ, một dòng có ba chiếc, hai chiếc giao R1 và một chiếc giao R2. Không thể chỉ kiểm tra địa chỉ đầu tiên rồi chấp nhận cả ba. Cần biết cửa hàng có hỗ trợ tách phần lượng để xét phạm vi hay yêu cầu mỗi lần mua chỉ chọn một nơi giao.

### 2.3. Nhóm khách phải là tư cách được xác nhận, không phải một nhãn giao diện

Nhóm có thể được xác định từ tài khoản đã đăng nhập, quan hệ với một đơn vị doanh nghiệp, chương trình thành viên hoặc hồ sơ được duyệt. Một người có thể thuộc nhiều nhóm, nhưng không phải lúc nào cũng được mua dưới mọi tư cách cùng một lúc.

Ví dụ, cùng một người là thành viên cá nhân và nhân viên của công ty C. Mua cho bản thân và mua đại diện C có thể dùng catalog, hạn mức, địa chỉ thanh toán và quyền phê duyệt khác nhau. Phiên chốt phải nêu rõ chủ thể của lần mua. Không tự dùng tư cách doanh nghiệp để mở một chào bán rồi dùng ưu đãi cá nhân ở bước tính tiền nếu chính sách không cho phép kết hợp.

Các trạng thái cần tách:

| Trạng thái tư cách | Kết luận hợp lệ | Không được suy ra |
|---|---|---|
| Vãng lai | Chưa có bằng chứng thuộc nhóm tài khoản trong ngữ cảnh này | Chắc chắn không phải người từng có tài khoản |
| Tài khoản thông thường | Đã xác nhận danh tính tài khoản theo luồng của hệ thống | Đủ quyền mua catalog doanh nghiệp |
| Thành viên có hiệu lực | Có căn cứ xét nhóm thành viên tại thời điểm quy định | Mọi ưu đãi đều được dùng và mọi dòng đều mở bán |
| Doanh nghiệp đang chờ duyệt | Có yêu cầu xét tư cách, chưa hoàn thành | Có thể nhận giá, hạn mức hoặc hàng dành riêng như đã duyệt |
| Đại diện bị thu hồi quyền | Không được tạo hành động mới dựa trên quyền đã mất | Đơn trước đó tự biến mất hoặc tiền đã thu phải bị xóa |

Hệ thống chỉ cần lưu đủ căn cứ để truy vết quyết định. Không sao chép mọi thông tin nhạy cảm của khách vào dòng đơn chỉ vì muốn giữ lịch sử xét nhóm. Kết quả kiểm tra nội bộ cũng không nên để lộ chi tiết quy tắc phân nhóm hoặc dữ liệu của tài khoản khác cho người bị từ chối.

## 3. Kết hợp quy tắc để không mở rộng phạm vi ngoài dự kiến

### 3.1. Dùng phép kết hợp đúng giữa các chiều và trong từng chiều

Với chính sách cơ bản của bài này, một dòng chỉ qua cổng phạm vi khi **đồng thời** qua cả ba chiều:

```text
Qua phạm vi bán
    = kênh được phép
      VÀ vùng được phép
      VÀ tư cách mua được phép
      VÀ chào bán đang có hiệu lực nhận mới
```

Trong từng tập cho phép, có thể chọn một trong nhiều giá trị. Ví dụ, kênh thuộc `{WEB, APP}` là web **hoặc** ứng dụng; sau đó vẫn phải qua vùng và nhóm. Không biến toàn bộ công thức thành “đúng bất kỳ một điều kiện là cho mua”.

Nếu nhiều quy tắc cùng khớp, cần xác định chúng là các phương án phạm vi hoàn chỉnh hay các mảnh điều kiện cần giao nhau. Hai dòng chính sách `WEB + R1 + MEMBER` và `APP + R2 + B2B_APPROVED` không tự tạo ra quyền mua `WEB + R2 + MEMBER`. Tách các cột rồi hợp mọi giá trị của từng cột sẽ mở thêm các tổ hợp mà cửa hàng chưa từng cho phép.

### 3.2. Bảng quyết định mẫu phải nêu rõ cách đọc

Các vùng và mã dưới đây là dữ liệu giả định phục vụ học tập, không biểu thị vùng địa lý thực tế. Mỗi hàng là **một phương án đầy đủ**; dòng mua được phép nếu khớp trọn ít nhất một hàng có hiệu lực. Phần loại trừ được kiểm tra trước nếu chính sách có khai báo loại trừ.

| Chào bán | Kênh trong phương án | Vùng giao | Nhóm được nhận mua | Ghi chú |
|---|---|---|---|---|
| CB-BINH | WEB hoặc APP | R1 | STANDARD hoặc MEMBER | Khách vãng lai phải xác nhận tài khoản phù hợp trước khi chốt |
| CB-TUI | WEB | R1 hoặc R2 | GUEST, STANDARD hoặc MEMBER | Không mở trên APP trong bộ mẫu |
| CB-QUA-DN | PORTAL_B2B | R1 hoặc R2 | B2B_APPROVED | Phải chọn đúng đơn vị mua đã được duyệt |

Một vài kết quả kiểm tra:

| Yêu cầu | Kết quả phạm vi | Lý do |
|---|---|---|
| MEMBER mua CB-BINH trên WEB, giao R1 | Qua | Khớp đủ kênh, vùng và nhóm |
| MEMBER mua CB-BINH trên WEB, giao R2 | Không qua | Đúng kênh và nhóm nhưng sai vùng |
| GUEST mua CB-BINH trên APP, giao R1 | Chưa đủ điều kiện chốt | Chưa có tư cách mua được chấp nhận cho chào bán này |
| MEMBER mua CB-TUI trên APP, giao R1 | Không qua | Có hàng và đúng vùng không thay cho điều kiện kênh WEB |
| Tài khoản đang chờ duyệt mua CB-QUA-DN trên PORTAL_B2B, R1 | Không qua | Trạng thái chờ không tương đương đã duyệt |

“Không qua” phải gắn được với hành động cụ thể: từ chối nhận mới, yêu cầu bổ sung ngữ cảnh, chuyển sang một phương án có thể xác nhận, hoặc giữ giỏ ở trạng thái chưa chốt. Không trả một thông báo “hết hàng” cho mọi nguyên nhân.

### 3.3. Quy tắc loại trừ, kế thừa và chưa xác định

Nếu có quy tắc chung ở ngành hàng và quy tắc riêng ở chào bán, phải chỉ rõ quy tắc riêng đang **thu hẹp** hay **thay thế** quy tắc chung. Một ngoại lệ ở một dòng không mặc nhiên gỡ hạn chế của tất cả dòng cùng sản phẩm.

Các lựa chọn cần được chốt trong hợp đồng nghiệp vụ:

- Loại trừ cụ thể có thắng cho phép rộng hay không.
- Không có quy tắc thì mặc định chặn, dùng phạm vi chung đã công bố, hay coi là lỗi cấu hình.
- Ngữ cảnh chưa xác định là chờ bổ sung hay từ chối ngay; tuyệt đối không âm thầm coi là “mọi vùng/mọi khách”.
- Khi nhiều nhóm cùng khớp, có được chọn phương án mua hay không; giá và quyền phê duyệt đi theo phương án nào.
- Khi chính sách lỗi hoặc dịch vụ xác minh tạm không có kết quả, đơn được giữ ở trạng thái nào và ai xử lý tiếp.

Trong bộ mẫu, **thiếu căn cứ thì chưa được chấp nhận giao dịch mới**. Hệ thống có thể lưu lựa chọn trong giỏ để khách sửa, nhưng chưa giữ chỗ hoặc khởi tạo thu tiền cho một dòng chưa qua cổng theo thiết kế của ví dụ.

## 4. Đặt cổng kiểm tra đúng mốc của giỏ và lần chốt

### 4.1. Xem trang và thêm giỏ chỉ là kiểm tra sơ bộ

Trang sản phẩm chưa biết địa chỉ có thể hiển thị “Phục vụ một số vùng; kiểm tra sau khi chọn nơi nhận”. Nó không nên hứa “giao được cho bạn” chỉ vì hệ thống đang dùng địa chỉ mặc định hoặc một vị trí gần đúng.

Sau khi thêm giỏ, khách vẫn có thể đổi địa chỉ, đăng xuất, thay tư cách mua hoặc mở giỏ ở kênh khác. Vì thế, kết quả kiểm tra sơ bộ cần gắn với ngữ cảnh và thời điểm, không coi là quyền mua vĩnh viễn.

| Mốc | Mục đích | Điều chưa được hứa |
|---|---|---|
| Xem chào bán | Giải thích phạm vi, thu đủ lựa chọn cần thiết | Chưa dành riêng hàng và chưa chốt giá toàn giỏ |
| Thêm/cập nhật giỏ | Phát hiện sớm dòng không phù hợp ngữ cảnh hiện tại | Chưa bảo đảm kết quả giữ tồn ở lần chốt |
| Khách xác nhận bản tính | Xác nhận đúng dòng, nơi nhận, chủ thể và điều kiện | Không dùng kết quả cũ nếu ngữ cảnh bắt buộc đã đổi |
| Chấp nhận giao dịch | Hoàn tất các cổng cần thiết và lưu cam kết | Không suy ra đã thu tiền hoặc đã giao từ việc chấp nhận |
| Sau chốt | Thực hiện cam kết, xử lý thay đổi và ngoại lệ | Không áp cấu hình mới hồi tố một cách âm thầm |

### 4.2. Kiểm tra phạm vi và giữ tồn phải nối được thành một kết quả

Sơ đồ dưới dùng chính sách chốt toàn giỏ của ví dụ: mọi dòng phải đủ điều kiện; giữ hàng không thành công thì không chấp nhận một phần mà khách chưa đồng ý.

```mermaid
flowchart TD
    A["Khách gửi ý định chốt giỏ"] --> B["Nhận diện yêu cầu và kiểm quyền truy cập"]
    B --> C{"Đã có mã yêu cầu?"}
    C -->|Có| D{"Nội dung trùng khớp?"}
    D -->|Có| M["Trả giao dịch hoặc tiến độ gốc"]
    D -->|Không| N["Báo xung đột, không tạo tác động mới"]
    C -->|Chưa| E["Lấy kênh, địa chỉ, tư cách và bản giỏ hợp lệ"]
    E --> F["Xét phạm vi từng chào bán theo chính sách có hiệu lực"]
    F --> G{"Mọi dòng qua cổng phạm vi?"}
    G -->|Không| H["Nêu dòng cần sửa và chưa chấp nhận toàn giỏ"]
    G -->|Có| I["Kiểm phương án giao, tính tiền và giữ đúng nguồn hàng"]
    I --> J{"Đủ điều kiện chốt cuối?"}
    J -->|Không| K["Hoàn tác phần giữ cần nhả và trả kết quả rõ"]
    J -->|Có| L["Lưu cam kết từng dòng và tiếp tục vòng đời thanh toán"]
```

Trình tự triển khai cụ thể có thể khác, nhưng kết quả nghiệp vụ phải rõ: không được để một lần kiểm tra phạm vi thành công ở đầu luồng hợp thức hóa một đơn được chấp nhận sau khi điều kiện đã thay đổi mà không có quy tắc xử lý.

Nếu cấu hình thay đổi trong lúc đang giữ hàng, chính sách cần xác định cổng cuối dùng phiên bản nào và phạm vi bảo đảm trong thời gian giữ. Nếu không đủ căn cứ để quyết định, giữ trạng thái chưa chấp nhận có thời hạn và cách giải phóng tài nguyên, không để hàng bị giữ vô hạn.

### 4.3. Gửi lại không phải một cơ hội nhận mua mới

Yêu cầu lặp cùng mã và cùng nội dung phải nối về kết quả gốc sau khi kiểm quyền truy cập hiện tại. Không tạo thêm một đơn hoặc giữ thêm một suất chỉ vì lần lặp đến từ thiết bị/kênh khác.

Nếu cùng mã nhưng đổi địa chỉ từ R1 sang R2 hoặc đổi chào bán, đó là xung đột nội dung, không phải bản gửi lại hợp lệ. Khách cần một hành động thay đổi hoặc ý định chốt mới đúng quy trình. Ý định mới phải qua điều kiện hiện hành và không được tiếp tục dùng đồng thời giữ chỗ cũ một cách không kiểm soát.

Nếu một người vừa bị thu hồi quyền xem đơn, việc họ giữ mã yêu cầu cũ không cho phép hệ thống trả toàn bộ thông tin đơn cho họ. **Không tạo tác động lặp** và **được xem kết quả** là hai cổng riêng; cổng sau phải kiểm tra đúng quyền.

## 5. Ví dụ hoàn chỉnh: cùng giỏ nhưng ba chiều làm thay đổi kết quả

### 5.1. Dữ kiện và chính sách giả định

Cửa hàng Mộc dùng bảng phạm vi ở mục 3.2. Bộ mẫu chỉ có một địa chỉ giao cho một lần chốt, giá dưới đây đã là giá phải trả trong ví dụ, không phát sinh khoản thuế hay phụ phí khác.

Khách An đã được xác nhận là `MEMBER`, đang chốt trên `WEB`, chọn địa chỉ thuộc R1. Giỏ gồm:

| Dòng | Chào bán và biến thể | Lượng | Đơn giá trước giảm | Phạm vi liên quan |
|---|---|---:|---:|---|
| L1 | CB-BINH, bình P xanh 500 ml | 2 chiếc | 300.000 đồng/chiếc | WEB/APP, R1, STANDARD/MEMBER |
| L2 | CB-TUI, túi Q đen | 1 chiếc | 200.000 đồng/chiếc | WEB, R1/R2, GUEST/STANDARD/MEMBER |

Quy tắc bổ sung của tình huống:

- Thành viên được giảm 10% tiền hàng của L1; khách STANDARD vẫn được mua L1 nhưng không có khoản giảm này. Đây là quy tắc ưu đãi riêng, không phải định nghĩa phạm vi.
- L2 không được giảm. Phí giao cả giỏ tại R1 là 30.000 đồng, theo phương án giao đã chọn.
- Kho có đủ lượng cho giỏ chính. Khi nghiệm thu tranh chiếc cuối ở mục khác, dùng ca độc lập có đúng một bình, không trộn với tồn của luồng này.
- Chốt toàn giỏ hoặc không; nếu một dòng không hợp lệ, hệ thống không tự bỏ dòng và thu phần còn lại.
- Chỉ khởi tạo thu sau khi giao dịch được chấp nhận theo các cổng đã nêu. Mỗi yêu cầu và khoản thu có định danh để chống tác động lặp.
- Trong nhánh hậu mãi, khách đã nhận đủ, được chấp nhận trả một bình. Không tính lại ưu đãi của chiếc giữ lại; phí giao ban đầu không hoàn ở nhánh này.

### 5.2. Sản phẩm đầu ra: kết quả phạm vi và bản tiền đã chốt

| Dòng | Kênh | Vùng | Nhóm | Kết quả phạm vi | Tiền trước giảm | Giảm | Tiền hàng thực trả |
|---|---|---|---|---|---:|---:|---:|
| L1 | WEB qua | R1 qua | MEMBER qua | Được nhận mua nếu qua các cổng còn lại | 600.000 | 60.000 | 540.000 |
| L2 | WEB qua | R1 qua | MEMBER qua | Được nhận mua nếu qua các cổng còn lại | 200.000 | 0 | 200.000 |
| **Tổng hàng** | | | | | **800.000** | **60.000** | **740.000** |

Tổng phải trả là **770.000 đồng** = 540.000 + 200.000 + 30.000. Mỗi bình có giá thực trả **270.000 đồng**. Bản chốt giữ được phạm vi của từng chào bán, địa chỉ giao đã chấp nhận, tư cách dùng cho lần mua, căn cứ ưu đãi và phần giảm phân bổ.

Không nhất thiết sao chép toàn bộ bảng cấu hình vào mỗi dòng, nhưng hồ sơ phải đủ để giải thích tại sao dòng được chấp nhận và tính lại đúng tiền hoàn từ điều kiện của đơn. Một trường `eligible=true` không có căn cứ liên quan sẽ không đủ khi vận hành cần giải thích ngoại lệ.

### 5.3. Nhật ký đầu-cuối có kết quả quan sát được

| Mốc | Sự kiện | Kết quả nghiệp vụ cần giữ |
|---|---|---|
| E1 | An xem bình và túi trên WEB | Hiển thị điều kiện theo chào bán; chưa giữ lượng chỉ vì xem |
| E2 | Chọn địa chỉ R1 và giỏ phiên bản G7 | Bản tính 770.000 gắn với G7, WEB, tư cách MEMBER và R1 |
| E3 | An gửi R-101 với nội dung đã xác nhận | Kiểm quyền, nhận diện chống trùng và xét phạm vi của hai dòng |
| E4 | Giữ đủ 2 bình và 1 túi; mọi cổng cuối đạt | Chấp nhận O-101, giữ quan hệ giữa R-101, dòng đơn và tài nguyên đã dành |
| E5 | R-101 cùng nội dung được gửi lại do mất phản hồi | Trả O-101 hoặc tiến độ của nó; không tạo O-102 và không giữ thêm hàng |
| E6 | Thu PAY-101 thành công 770.000 | Ghi đúng một kết quả thu; chưa coi là đã giao |
| E7 | Giao đủ 2 bình và 1 túi theo cam kết | Lưu lượng và bằng chứng giao của từng dòng |
| E8 | Phạm vi mới ngừng nhận CB-BINH tại R1 | Chặn giao dịch mới theo hiệu lực, không xóa dòng L1 đã mua |
| E9 | Chấp nhận trả 1 bình thuộc L1 | Giữ quyền hoàn 270.000 dựa trên bản chốt, không lấy giá hoặc nhóm hiện tại |
| E10 | Hoàn REF-101 thành công 270.000 | Tiền thu ròng còn 500.000; yêu cầu lặp không sinh hoàn thứ hai |

Đối chiếu sau hoàn: 270.000 cho bình còn giữ + 200.000 cho túi + 30.000 phí giao = **500.000 đồng**. Sự thay đổi phạm vi nhận bán tại E8 không làm một bình trong O-101 trở thành món chưa từng được mua hoặc không còn đủ dữ liệu để xét hậu mãi.

### 5.4. Vì sao thiết kế như vậy?

1. **Xét theo chào bán và dòng:** CB-TUI chỉ mở WEB, trong khi CB-BINH mở cả WEB/APP. Gộp một quyền mua ở cấp giỏ sẽ bỏ sót khác biệt này.
2. **Giữ địa chỉ theo lần mua:** nếu An sửa địa chỉ mặc định sau E4, đơn vẫn phải theo nơi giao đã chấp nhận, trừ khi có yêu cầu thay đổi đơn được xử lý riêng.
3. **Tách quyền mua và quyền giảm:** CB-BINH cho STANDARD mua nhưng ưu đãi 10% chỉ dành MEMBER. Nhãn “không đủ thành viên để giảm” không đồng nghĩa “bị cấm mua”.
4. **Dùng bản chốt cho hậu mãi:** hoàn 270.000 phản ánh khoản khách đã trả cho bình, không phụ thuộc CB-BINH hôm nay còn mở vùng R1 hay không.
5. **Nối yêu cầu và tác động:** mã chống trùng bảo vệ đơn, giữ tồn và tiền; kiểm quyền truy cập bảo vệ người được xem kết quả. Hai kiểm soát không thay cho nhau.

### 5.5. Các nhánh ngoại lệ độc lập

Các nhánh sau đều bắt đầu trước khi giao dịch chính được chấp nhận, trừ khi nói rõ khác. Không cộng các khoản tiền hoặc lượng của chúng vào O-101.

| Nhánh | Thay đổi | Kết quả đúng |
|---|---|---|
| A | Giữ giỏ G7 nhưng chuyển sang APP | L1 vẫn qua kênh; L2 không qua. Theo chốt toàn giỏ, chưa chấp nhận và chưa khởi tạo thu. Nếu khách muốn bỏ túi, phải xác nhận giỏ/bản tính mới |
| B | Vẫn WEB/MEMBER nhưng chọn R2 | L1 không qua vùng, L2 có thể qua. Không tự nhận cả hai chỉ vì kho còn bình |
| C | Vẫn WEB/R1 nhưng MEMBER hết hiệu lực và được xác nhận thành STANDARD trước chốt | Hai dòng vẫn qua phạm vi; ưu đãi L1 không còn. Tổng mới **830.000 đồng** = 600.000 + 200.000 + 30.000, cần khách xác nhận lại thay vì thu theo bản 770.000 |
| D | An đăng xuất thành GUEST trước khi tạo yêu cầu mới | L1 chưa đủ tư cách theo bộ mẫu. Có thể yêu cầu xác nhận tài khoản phù hợp; không giả định người cũ vẫn còn quyền ở phiên hiện tại |
| E | Hai yêu cầu độc lập cùng qua phạm vi, nhưng ca riêng chỉ còn 1 bình | Chỉ một yêu cầu được giữ chiếc đó. Qua phạm vi không tạo thêm nguồn tồn; yêu cầu thua nhận kết quả thiếu hàng theo chính sách chốt |
| F | Cùng R-101 nhưng nội dung đổi địa chỉ | Báo xung đột nội dung hoặc hướng về luồng thay đổi hợp lệ; không sửa âm thầm R-101 thành giao dịch khác và không tạo giữ mới dưới cùng mã |

Nếu một khoản thu xuất hiện sau khi luồng đã thất bại hoặc giữ chỗ hết hiệu lực, phải liên kết đúng giao dịch gốc và xử lý ngoại lệ tiền. Không dùng khoản thu đến muộn làm bằng chứng rằng khách đột nhiên đủ phạm vi hoặc cửa hàng được quyền lấy hàng đã dành cho người khác.

## 6. Sau khi đơn phát sinh: phân biệt hạn chế nhận mới và nghĩa vụ đang mở

Một chính sách có thể ngừng nhận mua mới ở một kênh hoặc vùng từ một mốc hiệu lực. Điều đó không tự trả lời số phận của đơn đã được chấp nhận, đơn đang chờ tiền, giữ chỗ còn hiệu lực hoặc khoản hoàn đang xử lý.

| Hồ sơ tại mốc thay đổi | Câu hỏi cần chốt | Điều không được làm tự động khi chưa có quy tắc |
|---|---|---|
| Chỉ có giỏ, chưa chấp nhận | Giỏ cũ phải đánh giá lại thế nào, thông báo thay đổi gì? | Giữ nhãn đủ điều kiện cũ vô hạn |
| Đang giữ nhưng chưa chấp nhận | Phiên giữ có được bảo đảm phạm vi/giá trong thời hạn không? | Vừa giữ hàng vô hạn vừa không cho khách hoàn tất |
| Đã chấp nhận, chưa thu | Cam kết và thời hạn tiền nào còn hiệu lực? | Chuyển về đơn không tồn tại chỉ vì cấu hình nhận mới thay đổi |
| Đã thu, chưa giao | Còn thể thực hiện không, nếu không thì xử lý nghĩa vụ gì? | Đóng hồ sơ thất bại mà bỏ tiền khách đã trả |
| Đã giao, có yêu cầu trả | Chính sách của phần hàng đã mua và bằng chứng hiện có là gì? | Chặn quyền gửi/xem hậu mãi chỉ vì không mở mua mới tại vùng đó |
| Hoàn đang xử lý | Khoản hoàn nào đã dành tiền, kết quả nào đã xác nhận? | Khởi tạo lại vì thay nhóm, kênh hoặc người xử lý |

Không có quy tắc “mọi đơn cũ luôn được giao bất kể mọi hạn chế”. Nếu phát sinh một hạn chế bắt buộc hoặc điều kiện khiến việc thực hiện không thể tiếp tục, phải đi qua luồng ngoại lệ có thẩm quyền, bảo toàn lịch sử và xử lý quyền lợi liên quan. Điểm quan trọng là **không dùng một thay đổi cấu hình nhận bán để âm thầm sửa cam kết hoặc che nghĩa vụ**.

Người lập yêu cầu nên đặc tả được: hồ sơ nào cần thông báo, ai ra quyết định, ai xử lý tiền/hàng, thời hạn theo dõi và bằng chứng nào cho phép đóng việc. Đó là kết quả vận hành, không phải chỉ đổi màu nút “Mua ngay”.

## 7. Tiêu chí nghiệm thu theo các rủi ro của phạm vi

### AC1 — Phải qua đồng thời ba chiều

**Given** CB-BINH mở WEB/APP, chỉ R1 và STANDARD/MEMBER, **When** khách MEMBER chốt trên WEB nhưng giao R2, **Then** dòng bình không được chấp nhận; giao diện nêu không phục vụ nơi nhận đã chọn, không mô tả sai là hết hàng và không dùng tồn còn để bỏ qua quy tắc vùng.

### AC2 — Không sinh tổ hợp cho phép từ các hàng khác nhau

**Given** một chào bán có hai phương án `WEB + R1 + MEMBER` và `APP + R2 + B2B_APPROVED`, **When** MEMBER mua trên WEB tại R2, **Then** không phương án nào khớp trọn vẹn và yêu cầu không qua phạm vi. Không hợp riêng danh sách vùng/kênh/nhóm để tạo quyền mới.

### AC3 — Đổi tư cách có thể chỉ làm đổi ưu đãi

**Given** giỏ chính hiển thị 770.000 cho MEMBER, tư cách trước chốt được xác nhận thành STANDARD và phạm vi vẫn cho mua, **When** khách tiếp tục chốt, **Then** nhận bản mới 830.000 và phải xác nhận trước khi tạo giao dịch theo giá mới; không báo khách bị cấm mua chỉ vì mất khoản giảm thành viên.

### AC4 — Chuyển kênh không mở mọi dòng

**Given** giỏ có CB-BINH và CB-TUI trên WEB, **When** khách tiếp tục ở APP, **Then** kiểm lại phạm vi kênh của cả hai. CB-TUI bị đánh dấu không đủ điều kiện tại kênh này, giỏ chưa được chốt theo chính sách toàn giỏ, và không tự bỏ túi rồi khởi tạo thu cho bình.

### AC5 — Địa chỉ của phiên quyết định vùng trước chốt

**Given** tài khoản có mặc định R1 nhưng phiên chốt chọn R2, **When** xét CB-BINH, **Then** dùng R2 và trả kết quả không qua vùng. Nếu thay mặc định sau khi O-101 được chấp nhận, không tự sửa địa chỉ giao đã chốt của O-101.

### AC6 — Tranh chiếc cuối phải giữ bất biến lượng

**Given** ca độc lập có 1 bình khả dụng, hai yêu cầu hợp lệ ở các kênh được phép cùng mua một bình, **When** giữ hàng cạnh tranh, **Then** tổng giữ có hiệu lực không vượt 1. Chỉ một yêu cầu được chấp nhận theo chính sách không bán vượt; yêu cầu kia không được dùng việc qua phạm vi làm chứng cứ giữ thành công.

### AC7 — Gửi lại không đổi phạm vi của giao dịch gốc

**Given** R-101 cùng nội dung đã tạo O-101, **When** cùng người có quyền gửi lại từ thiết bị khác, **Then** nhận đúng kết quả/tiến độ O-101, không tạo đơn hoặc thu/giữ thêm. Nếu đổi nơi nhận dưới cùng mã, hệ thống trả xung đột thay vì ghi đè nội dung gốc. Quyền xem kết quả vẫn được kiểm tra trước khi trả thông tin.

### AC8 — Ngừng nhận mới không xóa căn cứ hoàn

**Given** O-101 đã thu 770.000, giao đủ, sau đó CB-BINH ngừng mở bán R1, **When** yêu cầu trả 1 bình được chấp nhận theo chính sách của đơn, **Then** quyền hoàn là 270.000; giao dịch mới bị chặn theo phạm vi mới nhưng hồ sơ cũ vẫn tra cứu được bởi vai trò có quyền. Chỉ khi có bằng chứng hoàn thành mới ghi đã hoàn, và gửi lại không tạo thêm 270.000.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả | Cách sửa cụ thể |
|---|---|---|
| Đúng một trong kênh, vùng, nhóm là cho mua | Khách đúng nhóm ở sai vùng vẫn được hứa giao | Xác định phép kết hợp giữa các chiều và kiểm từng phương án đầy đủ |
| Lấy kênh từ tham số khách tự sửa | Chào bán riêng kênh bị nhận mua qua luồng khác | Xác lập kênh từ ngữ cảnh tin cậy, mô tả chuyển tiếp kênh hợp lệ |
| Lấy vùng từ IP hoặc địa chỉ mặc định | Chặn nhầm khách hoặc nhận hàng không thể giao tại nơi đã chọn | Dùng địa chỉ/điểm nhận của đúng lần mua và quy tắc phân giải vùng |
| Tự khai “doanh nghiệp” là thuộc nhóm đã duyệt | Mở catalog hoặc giá sai tư cách | Tách trạng thái khai báo, chờ duyệt và quyền đại diện có hiệu lực |
| Không được ưu đãi thì gắn cờ không được mua | Mất giao dịch hợp lệ hoặc thông báo sai nguyên nhân | Tách kết quả phạm vi khỏi kết quả giá/ưu đãi |
| Qua phạm vi là coi đã có hàng | Hai khách cùng được hứa chiếc cuối | Kiểm/giữ đúng nguồn sau cổng phạm vi và kiểm chứng bất biến lượng |
| Chốt từ kết quả cũ dù địa chỉ hoặc nhóm đã đổi | Thu tiền theo bộ điều kiện khách chưa chấp nhận | Gắn kết quả với ngữ cảnh/phiên bản, tạo bản tính cần xác nhận lại |
| Ngừng vùng mới rồi khóa mọi hậu mãi của đơn cũ | Khách không tiếp cận được quyền đã phát sinh | Tách nhận mua mới với thực hiện/tra cứu/hậu mãi của giao dịch lịch sử |
| Mỗi thiết bị/kênh tạo lại một yêu cầu mới khi mất phản hồi | Trùng đơn, trùng giữ và có thể trùng thu | Nối về ý định gốc và kết quả chưa rõ, phát hiện xung đột nội dung |

## Bài thực hành

### Bài 1 — Đọc đúng phương án phạm vi

Chào bán X có hai phương án độc lập: `(WEB, R1, MEMBER)` và `(APP, R2, B2B_APPROVED)`. Mỗi phương án yêu cầu khớp cả ba thành phần. Không có quy tắc cho phép khác.

Hãy đánh giá bốn yêu cầu độc lập: (a) MEMBER trên WEB tại R1; (b) MEMBER trên WEB tại R2; (c) B2B_APPROVED trên APP tại R2; (d) B2B_APPROVED trên WEB tại R2. Trình bày phương án khớp hoặc chiều không khớp, và giải thích tại sao không thể hợp các cột thành một tập lớn.

### Bài 2 — Tách quyền mua khỏi quyền giảm và tiền hoàn

Giỏ trên WEB tại R1 gồm 2 bình giá 250.000 đồng/chiếc và 1 túi 150.000 đồng. Cả hai chào bán đều mở cho STANDARD và MEMBER. Chỉ MEMBER được giảm 10% tiền bình; túi không giảm. Phí giao 20.000 đồng. Giá và phí đã là giá cuối cho bài, không có khoản khác.

Hai nhánh độc lập:

- Nhánh A: khách mất hiệu lực MEMBER thành STANDARD trước khi đơn được chấp nhận.
- Nhánh B: khách vẫn là MEMBER khi chốt và đã thanh toán/giao đủ. Sau đó nhóm đổi thành STANDARD, khách được chấp nhận trả một bình; không tính lại ưu đãi và không hoàn phí giao.

Tính tổng ở bản MEMBER, tổng mới của nhánh A và hành động xác nhận cần thiết; với nhánh B, tính tiền hoàn và tiền thu ròng sau khi hoàn thành. Không cộng hai nhánh với nhau.

### Bài 3 — Viết kết quả cho kênh khác và chiếc cuối

Chào bán P chỉ mở `WEB hoặc APP + R1 + STANDARD hoặc MEMBER`, theo nghĩa phải qua cả ba chiều. Có đúng 1 chiếc khả dụng, giá 400.000 đồng, không ưu đãi/phí khác. Không giữ trước khi chốt, không bán vượt, chỉ khởi tạo thu sau khi giữ thành công và chấp nhận đơn.

Khách K1 STANDARD gửi yêu cầu REQ-K1 trên WEB tại vùng R1; khách K2 MEMBER gửi yêu cầu REQ-K2 trên APP tại vùng R1. K1 gửi lại REQ-K1 cùng nội dung vì chưa nhận phản hồi. Sau đó K1 thử dùng chính REQ-K1 nhưng đổi nơi nhận sang vùng R2. Hãy viết hai nhánh thắng giữ có thể xảy ra, ba bất biến cần kiểm tra và kết quả cho hai lần gửi lại. Không mặc định K1 thắng chỉ vì được nêu trước.

### Bài 4 — Thiết kế mốc hiệu lực và bảo toàn giao dịch cũ

Chào bán CB-HOP có giá 250.000 đồng/hộp, chỉ nhận WEB, R1 và MEMBER theo chính sách V1. Từ 10:00, V2 ngừng nhận mọi giao dịch mới của CB-HOP tại R1. Chính sách đã thống nhất: cổng chấp nhận cuối dùng cấu hình đang hiệu lực; giữ chỗ chưa chấp nhận không được bảo đảm V1. Nếu không qua cổng cuối thì nhả phần giữ, không khởi tạo thu. Các dữ kiện sau là hai hồ sơ độc lập, không chia sẻ lượng giữ:

- REQ-N gửi trước 10:00, đã giữ 2 hộp nhưng đến 10:01 mới tới cổng chấp nhận cuối. Khách vẫn MEMBER, trên WEB tại R1; chưa thu tiền. Sau đó khách gửi lại đúng REQ-N cùng nội dung.
- O-C đã được chấp nhận theo V1, thu 520.000 đồng và giao đủ 2 hộp từ trước: tiền hàng 500.000, phí giao 20.000, không giảm giá. Sau 10:00, khách được duyệt trả 1 hộp theo chính sách của đơn; không hoàn phí giao và không tính lại giá hộp giữ lại.

Hãy lập bảng kết quả cho cổng cuối REQ-N, lần gửi lại và quyền hoàn O-C; nêu tiền thu ròng của O-C sau hoàn thành. Viết 3 AC Given–When–Then kiểm tra ba tình huống đó, và liệt kê tối thiểu 4 loại bằng chứng cần giữ để giải thích vì sao cùng vùng R1 nhưng kết quả khác nhau.

<details>
<summary>Gợi ý đối chiếu bốn bài thực hành</summary>

**Bài 1.** (a) Qua phương án thứ nhất; (b) không qua: phương án thứ nhất sai vùng, phương án thứ hai sai kênh và nhóm; (c) qua phương án thứ hai; (d) không qua: không phương án nào có đủ WEB, R2 và B2B_APPROVED cùng lúc. Nếu hợp mọi kênh/vùng/nhóm thành ba tập lớn rồi lấy tích kết hợp, hệ thống sẽ tạo các tổ hợp chưa được cấp, trong đó có (b) và (d).

**Bài 2.** Bản MEMBER có tiền bình 500.000 − 50.000 = 450.000; cộng túi 150.000 và phí 20.000 thành **620.000 đồng**. Nhánh A vẫn qua quyền mua nhưng không còn giảm: tổng mới là **670.000 đồng**. Khách phải thấy mức tăng 50.000 và chấp nhận điều kiện mới trước khi chốt; không tự thu thêm chỉ vì dữ liệu nhóm đổi. Nhánh B dùng bản đã chốt: mỗi bình thực trả 225.000, nên hoàn **225.000 đồng**. Sau hoàn thành, tiền thu ròng còn **395.000 đồng** = 225.000 bình giữ lại + 150.000 túi + 20.000 giao. Không dùng nhóm mới để hoàn 250.000 hoặc điều chỉnh hồi tố chiếc còn lại.

**Bài 3.** Cả hai yêu cầu mới đều qua phạm vi; một trong hai có thể thắng giữ. Nếu REQ-K1 thắng, REQ-K2 không được nhận chiếc đó; nếu REQ-K2 thắng thì REQ-K1 không được nhận. Ba bất biến: tổng giữ hiệu lực không vượt 1; tổng đơn thành công cam kết chiếc đó không vượt 1; chỉ yêu cầu được chấp nhận mới có một nghĩa vụ thu 400.000 theo luồng và không bị nhân lên bởi thông báo lặp. Gửi lại REQ-K1 cùng nội dung nối về giao dịch/kết quả REQ-K1, kể cả đang xử lý hoặc đã thất bại; không tạo một cơ hội giữ mới. Dùng REQ-K1 đổi nơi nhận là nội dung khác, phải trả xung đột hoặc hướng về luồng thay đổi hợp lệ. Một ý định mới tại vùng R2 vẫn không qua vùng của P; mã mới không làm vùng R2 trở nên hợp lệ.

**Bài 4.** Bảng kết quả:

| Hồ sơ và hành động | Kết quả phạm vi/cam kết | Kết quả lượng và tiền |
|---|---|---|
| REQ-N tới cổng cuối tại 10:01 | Không qua V2; không được chấp nhận | Nhả 2 hộp đang giữ; không khởi tạo thu |
| Gửi lại REQ-N cùng nội dung | Trả kết quả hoặc tiến độ gốc sau kiểm quyền | Không tạo đơn, thử giữ lại hoặc tạo thu mới |
| Trả 1 hộp của O-C đã được duyệt | Dùng bản chốt V1 và quyền hậu mãi của đơn | Quyền hoàn 250.000; chỉ ghi đã hoàn khi có bằng chứng hoàn thành |

Sau khi hoàn thành, thu ròng O-C còn **270.000 đồng** = 250.000 của hộp giữ lại + 20.000 phí giao. Không hoàn 520.000 và không chặn hoàn chỉ vì V2 ngừng nhận bán.

Ba AC gợi ý: (1) **Given** REQ-N chưa chấp nhận, còn giữ 2 hộp, V2 có hiệu lực, **When** cổng cuối chạy tại 10:01, **Then** lưu kết quả không qua V2, nhả đúng 2 hộp và không tạo khoản thu; (2) **Given** REQ-N đã có kết quả đó, **When** người có quyền gửi lại cùng mã/nội dung, **Then** trả kết quả hoặc tiến độ xử lý gốc, không sinh đơn/giữ/thu mới; (3) **Given** O-C đã thu 520.000 và được duyệt trả 1 hộp, **When** hoàn tiền được xác nhận thành công, **Then** ghi đúng một khoản 250.000, thu ròng 270.000, không dùng V2 làm lý do từ chối quyền đã duyệt. Cần giữ ít nhất: phiên bản và mốc hiệu lực của chính sách; mốc/trạng thái chấp nhận của từng hồ sơ; ngữ cảnh WEB/R1/MEMBER đã xác minh; quan hệ mã yêu cầu với nội dung và kết quả gốc; lượng giữ và bằng chứng nhả; bản tiền từng dòng, lượng trả được duyệt và kết quả thu/hoàn. Các bằng chứng này phân biệt cam kết đã phát sinh với một ý định còn chờ, thay vì chỉ so vùng hiện tại.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một sản phẩm được hiển thị trên ứng dụng chưa chứng minh khách có thể chốt mọi chào bán của sản phẩm đó trên ứng dụng?
2. Trong một phương án phạm vi có nhiều kênh được phép, phép HOẶC nằm ở đâu và phép VÀ nằm ở đâu?
3. Địa chỉ mặc định và địa chỉ giao của phiên chốt khác nhau thì lấy địa chỉ nào để xét vùng trong mô hình của bài? Vì sao?
4. Khi không xác minh được nhóm khách, tại sao không được mặc định nhóm là “mọi khách” dù giỏ đã được thêm trước đó?
5. Nhãn “không đủ điều kiện” cần phân biệt tối thiểu những nguyên nhân nào để khách có thể sửa đúng? Có nên dùng “hết hàng” cho tất cả không?
6. Vì sao mã chống tác động lặp không thay thế việc kiểm quyền xem kết quả đơn hàng?

<details>
<summary>Gợi ý trả lời sáu câu hỏi tự kiểm tra</summary>

1. Hiển thị là một cổng khác với nhận cam kết mua. Chào bán có thể khác bên bán, phạm vi hoặc phương án giao; hệ thống phải xét đúng dòng và kênh chốt, không lấy sự xuất hiện của sản phẩm làm quyền mua toàn bộ chào bán.
2. Trong cùng một phương án, kênh có thể là WEB **hoặc** APP; kết quả đó vẫn phải **và** với vùng, nhóm và hiệu lực chào bán. Nếu có nhiều phương án hoàn chỉnh, chỉ cần khớp trọn một phương án; không lấy kênh từ hàng này ghép vùng/nhóm từ hàng khác.
3. Dùng nơi giao được chọn cho chính phiên chốt, vì vùng trong mô hình gắn với nơi nhận hàng. Địa chỉ mặc định có thể cũ hoặc chỉ là gợi ý; đổi sổ địa chỉ sau chấp nhận cũng không tự sửa cam kết của đơn.
4. Không xác minh được là chưa đủ căn cứ, không phải đã có quyền. Trong chính sách mẫu, giữ giỏ để bổ sung hoặc phục hồi kiểm tra nhưng chưa chấp nhận/khởi tạo thu cho dòng chưa qua cổng; việc thêm giỏ trước đó không bảo đảm quyền mua mãi mãi.
5. Cần tách sai kênh, ngoài vùng, thiếu/sai tư cách, thiếu tồn, không có phương án giao và không đủ điều kiện ưu đãi. Chỉ gọi hết hàng khi thật sự là vấn đề tồn; cách báo khác phải hướng được khách về hành động hợp lệ mà không lộ thông tin nhạy cảm.
6. Mã chỉ liên kết một ý định với kết quả và giúp tránh nhân tác động; người giữ mã vẫn có thể đã mất quyền đại diện hoặc không phải chủ thể hợp lệ. Vì vậy phải kiểm quyền hiện tại trước khi trả thông tin, nhưng việc từ chối xem không được sinh lại đơn hoặc khoản thu.

</details>

## Checklist nghiệm thu

- [ ] Xác định chào bán, biến thể và bên bán của từng dòng, không chỉ một quyền chung cho sản phẩm hoặc giỏ.
- [ ] Mỗi phương án nêu đủ kênh, vùng, nhóm và hiệu lực; kiểm thử không sinh tổ hợp chéo ngoài các phương án đã cấp.
- [ ] Chỉ rõ nguồn xác lập kênh tin cậy và quy tắc khi chuyển kênh; tham số khách tự khai không cấp quyền mua.
- [ ] Vùng được phân giải từ địa chỉ/điểm nhận của lần mua; có kết quả cho thiếu địa chỉ và ranh giới loại trừ.
- [ ] Tư cách khách gắn đúng chủ thể và đơn vị đại diện; trạng thái chờ duyệt, hết hiệu lực hoặc chưa xác minh không được coi là đã được cấp.
- [ ] Kết quả quyền mua tách khỏi ưu đãi, khả năng giao và giữ tồn; thông báo chỉ đúng dòng và nguyên nhân cần sửa.
- [ ] Đổi ngữ cảnh trước chốt kích hoạt đánh giá lại; thay giá/ưu đãi phải có bản tiền và xác nhận mới theo chính sách.
- [ ] Hai yêu cầu cùng tranh chiếc cuối không làm tổng giữ và cam kết vượt lượng; thất bại có cách nhả phần giữ và không khởi tạo thu sai.
- [ ] Cùng mã/cùng nội dung nối về kết quả gốc; cùng mã/khác nội dung báo xung đột; quyền xem kết quả được kiểm tra riêng.
- [ ] Thay đổi phạm vi có mốc/phiên bản và quy tắc cho hồ sơ đang mở; đơn cũ giữ bản tiền từng dòng để tính hoàn một phần và đối chiếu thu ròng.

## 8. Ghi nhớ khi bàn giao quy tắc phạm vi

Một bản đặc tả dùng được phải giải thích được **đúng chào bán nào, qua kênh nào, giao ở đâu, dưới tư cách nào, tại mốc nào** thì cửa hàng nhận cam kết. Đừng thay câu trả lời này bằng một cờ “được mua” chung cho toàn bộ giỏ.

Phạm vi, giao nhận, tồn và ưu đãi là các cổng liên quan nhưng không thay thế nhau. Kết quả trước mua cần được đánh giá lại khi ngữ cảnh bắt buộc đổi; kết quả sau chấp nhận cần được bảo toàn như một căn cứ lịch sử để thực hiện và xử lý hậu mãi. Mọi đường phục hồi, đặc biệt gửi lại từ kênh khác, phải tiếp tục cùng giao dịch thay vì tự sinh thêm hàng, đơn hoặc tiền.

## Tài liệu tham khảo

Các tài liệu dưới đây dùng để đối chiếu cách nền tảng thực tế biểu diễn catalog và ngữ cảnh mua. Quy tắc kết hợp, mặc định và kế thừa của từng nền tảng có thể khác chính sách giả định của bài; không suy ra rằng chỉ cần cấu hình catalog là đã bảo đảm giữ tồn, chống tác động lặp hoặc hậu mãi.

1. [commercetools — Model assortments with Product Selections](https://docs.commercetools.com/guides/product-selections). Tra cứu cách chia tập sản phẩm/biến thể theo vùng và gán vào Store để kiểm tra phạm vi danh mục của từng cửa hàng.
2. [Shopify Help Center — Creating catalogs for markets](https://help.shopify.com/en/manual/markets/customizations/catalogs). Tra cứu quan hệ giữa catalog, market, khả dụng trên kênh và quy tắc kế thừa; hữu ích khi phân biệt vùng được bán với kênh công bố sản phẩm.
3. [Shopify Help Center — Creating and managing B2B catalogs with Markets](https://help.shopify.com/en/manual/b2b/markets/catalogs). Tra cứu catalog dành cho đơn vị mua doanh nghiệp, yêu cầu đăng nhập và khác biệt giữa điều kiện địa điểm công ty với nơi giao hàng khi xác định khách nào được mua.
