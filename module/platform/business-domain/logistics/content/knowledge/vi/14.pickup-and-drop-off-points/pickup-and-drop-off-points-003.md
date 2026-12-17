# Quy trình nhận hộ hàng tại cửa hàng đối tác theo thỏa thuận

> **Trọng tâm bài học:** Phân tích luồng cửa hàng đối tác tiếp quản, lưu giữ và trao từng kiện cho người nhận theo đúng phạm vi thỏa thuận. **Nguyên tắc cốt lõi:** Xác nhận tiếp nhận tại điểm, quyền cho khách lấy, bằng chứng đã trao và nghĩa vụ COD là các kết quả riêng; chỉ chuyển kết quả tương ứng khi đủ điều kiện và chứng cứ, kể cả khi quét trùng hoặc dữ liệu đến muộn.

## Mục tiêu học tập

- Phân biệt nhận gửi đầu vào với nhận lưu giữ đầu ra và xác định mốc chuyển trách nhiệm ở từng luồng.
- Chuyển điều khoản nhận hộ thành điều kiện kiểm tra theo cửa hàng, nhân viên, tập kiện và phiên bản thỏa thuận.
- Thiết kế kết quả tiếp nhận theo từng kiện khi bảng kê giao thiếu, giao thừa, có kiện cách ly hoặc đề nghị giao một phần.
- Kiểm chứng chuyển trạng thái bằng nhật ký quét, bằng chứng giao và quy tắc xử lý quét trùng, sai thứ tự, mất kết nối.
- Tính tồn vật lý, tồn sẵn sàng lấy và COD còn phải nộp; viết tiêu chí nghiệm thu cho kết quả lệch hàng hoặc lệch tiền.

Một cửa hàng nằm gần người nhận có thể giúp giảm quãng đường đi nhận hàng, nhưng cũng tạo thêm một nơi lưu giữ hàng và một lần chuyển trách nhiệm. Vấn đề nghiệp vụ không chỉ là bổ sung nút “đã nhận tại cửa hàng”. Cần xác định cửa hàng nhận thay cho ai, nhận loại hàng nào, bằng chứng nào làm phát sinh trách nhiệm, ai được lấy hàng và tiền thu được phải chuyển cho bên nào.

Bài học xây dựng một mô hình nghiệp vụ minh họa cho hàng hóa thông thường. Các mốc thời gian, hạn mức, mức tiền và chính sách dưới đây là **giả định thiết kế**, không phải quy định chung của mọi hãng vận chuyển hay hướng dẫn pháp lý. Khi áp dụng thực tế phải thay bằng nội dung thỏa thuận đang có hiệu lực giữa đơn vị vận chuyển và cửa hàng.

## 1. Chốt đúng ý nghĩa của “nhận hộ”

Trong chương Điểm gửi và nhận, cùng một cửa hàng có thể tham gia hai dịch vụ khác nhau:

| Dịch vụ | Ai mang hàng tới? | Cửa hàng làm thay việc gì? | Điểm kết thúc của nghiệp vụ tại cửa hàng |
|---|---|---|---|
| Nhận gửi đầu vào | Người gửi hoặc người được người gửi ủy quyền | Tiếp nhận kiện để đơn vị vận chuyển đến lấy và đưa vào mạng lưới | Bàn giao có xác nhận cho nhân viên lấy hàng của đơn vị vận chuyển |
| Nhận lưu giữ đầu ra | Nhân viên giao hoặc tuyến trung chuyển của đơn vị vận chuyển | Nhận kiện để lưu giữ và trao cho người nhận đủ điều kiện | Trao đúng kiện cho đúng người, ghi nhận bằng chứng và khoản phải thu nếu có |

Bài này lấy **nhận lưu giữ đầu ra** làm luồng chính. Luồng nhận gửi đầu vào được đối chiếu ở phần sau để tránh dùng chung một trạng thái cho hai nghĩa khác nhau. Một cửa hàng được nhận hàng đầu ra không mặc nhiên được nhận gửi, nhận hoàn, thu COD hay thu phí dịch vụ.

Với luồng chính, có ba lần xác nhận phải phân biệt:

1. **Cửa hàng xác nhận đã tiếp quản kiện từ người giao.** Đây là thay đổi nơi giữ hàng và trách nhiệm bảo quản.
2. **Hệ thống xác nhận kiện đủ điều kiện cho người nhận đến lấy.** Có thể xảy ra sau bước 1 nếu còn cần kiểm tra sai lệch.
3. **Cửa hàng xác nhận đã trao kiện cho người nhận.** Đây mới là giao hàng cuối cùng trong phạm vi dịch vụ lấy tại điểm.

Không được suy diễn bước 1 thành bước 3. Tin nhắn “hàng đã đến điểm nhận” cũng không phải bằng chứng người nhận đã lấy hàng.

## 2. Các đối tượng phải tách biệt

Không thiết kế quy trình chỉ xoay quanh một trường “trạng thái đơn”. Một đơn hàng có thể tách thành nhiều kiện, đến cửa hàng ở các chuyến khác nhau và được phép hoặc không được phép giao một phần.

| Đối tượng | Ý nghĩa trong quy trình | Điều không được suy diễn |
|---|---|---|
| Đơn hàng | Nhu cầu mua hoặc yêu cầu dịch vụ của khách | Một kiện đã tới không có nghĩa toàn bộ đơn đã tới |
| Kiện hàng | Đơn vị vật lý được quét, cất giữ và bàn giao | Một mã đơn không thay thế được danh sách kiện thực tế |
| Vận đơn | Hồ sơ vận chuyển gắn với phạm vi kiện và điều khoản giao đã xác định | Không mặc định mọi vận đơn chỉ có một kiện |
| Lần giao vào điểm | Một lần nhân viên vận chuyển đề nghị bàn giao một tập kiện cho cửa hàng | Giao thiếu lần đầu không xóa nghĩa vụ giao phần còn lại |
| Lần trao cho người nhận | Một lần người nhận hoặc người được ủy quyền đến lấy một tập kiện | Không đồng nhất với lần giao vào điểm |
| Bảng kê bàn giao | Danh sách dự kiến và kết quả xác nhận theo từng kiện giữa hai bên | Chữ ký tổng không được che mất ngoại lệ của từng kiện |
| Phiếu lưu giữ tại điểm | Hồ sơ kiện đang được cửa hàng giữ, vị trí và tình trạng | Có hàng trong cửa hàng chưa chắc đã đủ điều kiện cho lấy |
| Nhật ký sự kiện | Các lần quét, xác nhận, từ chối và điều chỉnh có nguồn phát sinh | Một bản tin gửi lại không phải một lần di chuyển hàng mới |
| Bằng chứng giao hàng | Chứng cứ của việc trao kiện cụ thể cho người đủ điều kiện | Ảnh kiện trên kệ không chứng minh khách đã nhận |
| Khoản COD | Số tiền phải thu theo phạm vi được giao, cùng các lần thu và nộp | “Đã giao” không có nghĩa cửa hàng đã nộp COD về đơn vị vận chuyển |

Mỗi kiện cần được liên kết với mã điểm, vận đơn, bảng kê hoặc hồ sơ ngoại lệ, và bên đang chịu trách nhiệm. Nếu chưa biết kiện thuộc vận đơn nào thì đó là kiện chưa định danh, không phải lý do tự tạo một vận đơn hợp lệ.

### Tách các chiều trạng thái

Có thể trình bày màn hình gọn, nhưng mô hình nghiệp vụ phải giữ ít nhất các chiều sau:

- **Vật lý và trách nhiệm:** trên xe, đang kiểm đếm, cửa hàng giữ bình thường, giữ cách ly, đã trao khách, đã bàn giao hoàn.
- **Khả năng phục vụ:** chưa đủ điều kiện lấy, sẵn sàng lấy, tạm khóa, hết hạn chờ lấy.
- **Dữ liệu:** sự kiện tạm ghi, đã được đối chiếu, đang tranh chấp hoặc đã điều chỉnh.
- **Tiền:** chưa đến lúc thu, phải thu khi giao, đã thu, đã nộp một phần, đã đối soát đủ, đang lệch.

Ví dụ, một kiện có thể “cửa hàng đang giữ”, “tạm khóa vì rách bao bì” và “chưa thu COD”. Không ép ba sự thật đó vào nhãn “đã nhận” rồi để các bộ phận tự hiểu khác nhau.

## 3. Biến thỏa thuận thành điều kiện có thể kiểm tra

Thỏa thuận là đầu vào của quy tắc nghiệp vụ, không phải tài liệu chỉ đọc khi xảy ra tranh chấp. BA cần làm rõ những nội dung sau trước khi vẽ luồng chi tiết.

| Nhóm điều khoản | Câu hỏi cần chốt | Hệ quả vận hành |
|---|---|---|
| Phạm vi dịch vụ | Nhận đầu ra, nhận gửi, nhận hoàn, thu COD, thu phí nào? | Từ chối đúng loại yêu cầu ngoài phạm vi |
| Tư cách hoạt động | Điểm đang hoạt động, tạm dừng hay chấm dứt? Nhân sự nào được xác nhận? | Không nhận mới bằng tài khoản hoặc thỏa thuận hết hiệu lực |
| Năng lực | Loại hàng, kích thước, khối lượng, số vị trí lưu và giờ tiếp nhận? | Có thể từ chối trước khi xe xuất phát hoặc khi thực tế vượt giới hạn |
| Bằng chứng nhận | Quét từng kiện, kiểm tra ngoại quan và hai bên xác nhận theo cách nào? | Xác định được tập kiện và thời điểm chuyển trách nhiệm |
| Ngoại lệ | Có cho nhận kèm bảo lưu với kiện hư hỏng không? Ai duyệt? | Phân biệt từ chối nhận và đã giữ nhưng chưa cho lấy |
| Chính sách lấy | Người nhận tự lấy, người được ủy quyền, điều kiện giao một phần? | Thiết kế xác minh người lấy và phân bổ tiền theo phần được phép |
| Thời hạn lưu | Tính từ mốc nào, lịch nghỉ có tính không, thông báo và gia hạn ra sao? | Không tự sinh lệnh hoàn chỉ từ ngày xe giao tới |
| Thu và nộp tiền | Thu hộ ai, hạn nộp, phương thức, chứng cứ, quy tắc lệch tiền? | Tách xác nhận giao, xác nhận thu và đối soát nộp tiền |
| Phí và thù lao | Ai trả phí, ai trả thù lao cho điểm, có được bù trừ không? | Không tự trừ thù lao vào tiền COD phải nộp |
| Mất kết nối | Được tiếp nhận tạm không? Có được trao khách hoặc thu tiền không? | Có luồng ngoại tuyến và giới hạn rõ ràng |
| Xử lý sự cố | Ai quyết định khi thiếu, mất, nhầm, hỏng; chứng cứ cần giữ? | Không để nhân viên tự sửa lịch sử để làm đẹp số tồn |

Cần lưu phiên bản điều khoản được áp dụng cho từng đợt tiếp nhận. Nếu thỏa thuận mới giảm giới hạn COD từ ngày mai, phải xác định cách xử lý kiện đã nhận theo điều khoản cũ, thay vì áp điều khoản mới hồi tố không có căn cứ.

**Ví dụ điều kiện trước chuyến:** cửa hàng A được nhận đầu ra, còn chỗ cho 20 kiện và chỉ nhận trong khung giờ đã đăng ký. Tuyến dự kiến đưa 25 kiện không được mặc nhiên đặt toàn bộ lên bảng kê “sẽ nhận”. Điều phối phải xác nhận thêm sức chứa hoặc chọn điểm khác. Sức chứa dự kiến cũng cần được kiểm tra lại khi xe đến vì có thể đã thay đổi do các lượt tiếp nhận khác.

Thỏa thuận còn phải chỉ rõ ai chịu trách nhiệm trong khoảng hàng đã được mang vào khu kiểm đếm nhưng chưa hoàn tất xác nhận nhận. “Chưa nhấn nút nhận” không đủ để phủ nhận việc một bên thực tế đã giữ hàng; cần ghi nhận tình trạng thực và mở xử lý nếu bằng chứng không khớp.

## 4. Luồng nhận lưu giữ đầu ra

Sơ đồ dưới đây áp dụng cho **từng kiện**, không xác nhận toàn bộ bảng kê chỉ vì một kiện đi hết luồng. Nhánh giữ tạm cũng phải xác định bên đang giữ và vị trí thực tế; nhánh từ chối không làm tăng tồn tại điểm nếu người giao mang kiện đi.

```mermaid
flowchart TD
    A["Danh sách dự kiến và thỏa thuận áp dụng"] --> B["Đối chiếu quyền nhận và sức chứa tại điểm"]
    B --> C["Quét từng kiện và kiểm tra ngoại quan"]
    C --> D{"Đủ điều kiện nhận bình thường?"}
    D -->|Có| E["Hai bên xác nhận tập kiện thực nhận"]
    D -->|Không| O{"Có căn cứ cho điểm giữ kiện?"}
    O -->|Không| P["Từ chối có ghi lý do, người giao tiếp tục giữ"]
    O -->|Có| F["Giữ tạm hoặc cách ly có hồ sơ và vị trí"]
    F --> G["Người có thẩm quyền xác minh ngoại lệ"]
    G -->|Đủ căn cứ nhận và mở khóa| E
    G -->|Chuyển trả được duyệt| L["Chờ bàn giao xuất điểm, vẫn tính tồn đang giữ"]
    E --> H{"Đủ điều kiện sẵn sàng lấy?"}
    H -->|Chưa| G
    H -->|Đủ| I["Gán vị trí và thông báo cho người nhận"]
    I --> J["Xác minh quyền lấy, tập kiện và COD được duyệt"]
    J --> K["Thu hợp lệ nếu có, trao kiện và ghi bằng chứng"]
    I -->|Hết hạn lưu và được duyệt chuyển trả| L
    L --> M["Bàn giao thực tế có xác nhận bên nhận"]
    K --> N["Đối chiếu tồn, bằng chứng giao và COD"]
    M --> N
```

Khi mất kết nối, luồng dừng ở ghi nhận tiếp nhận tạm theo chính sách minh họa, chưa đi tới thông báo hoặc trao khách. Sự kiện trùng và đến muộn được đối chiếu trước khi làm thay đổi các kết quả trong sơ đồ.

### 4.1. Chuẩn bị trước khi xe tới

Đơn vị vận chuyển gửi danh sách kiện dự kiến tới đúng điểm. Danh sách cần có mã bảng kê, chuyến hoặc lần giao vào điểm, mã từng kiện, vận đơn, số kiện liên quan, yêu cầu kiểm tra, COD và chỉ dẫn giao đặc biệt đã được chấp thuận. Thông tin cá nhân chỉ hiển thị trong phạm vi cần cho phục vụ.

Cửa hàng kiểm tra khả năng phục vụ và bố trí khu kiểm đếm. Việc xác nhận “có thể nhận dự kiến” không chuyển trách nhiệm đối với các kiện vẫn đang ở trên xe.

Khi địa điểm nhận thay đổi, cần có quyết định điều phối và cập nhật chỉ dẫn theo quy trình đã được chấp thuận. Không dùng một lần quét tại cửa hàng khác để âm thầm thay địa điểm nhận mà người nhận đã được thông báo.

### 4.2. Đối chiếu khi hàng đến

Nhân viên cửa hàng và người giao đối chiếu đúng điểm, đúng bảng kê và đúng người được phép bàn giao. Sau đó xử lý từng kiện:

1. Đọc mã kiện và kiểm tra khả năng định danh.
2. Đối chiếu kiện có trong tập dự kiến hoặc có chấp thuận bổ sung hay không.
3. Kiểm tra ngoại quan theo phạm vi thỏa thuận, không tự mở hàng khi không được phép.
4. Xác định kết quả: nhận bình thường, nhận kèm bảo lưu, từ chối, hoặc giữ tạm để xác minh.
5. Ghi lý do, bằng chứng cần thiết và người xác nhận.
6. Gán vị trí lưu khi đã được tiếp nhận hoặc khu cách ly khi còn ngoại lệ.

Kiểm tra ngoại quan không phải cam kết rằng hàng bên trong đầy đủ hoặc hoạt động tốt. Phạm vi kiểm tra phải hiện trên hướng dẫn tiếp nhận để không biến một chữ ký nhận bao bì thành một bảo đảm khác.

### 4.3. Xác nhận tập kiện thực nhận

Bảng kê kết thúc lần giao phải thể hiện kết quả **theo từng kiện**, kèm tổng số để đối chiếu. Có thể tồn tại đồng thời kiện nhận đủ, kiện chưa tới và kiện bị từ chối. Nếu cho nhận kèm bảo lưu, phải thể hiện cửa hàng đang giữ kiện đó nhưng kiện chưa được phép giao khách.

Hai bên xác nhận kết quả theo cơ chế trong thỏa thuận. Mốc chuyển trách nhiệm được ghi nhận cho tập kiện được xác nhận, không cho toàn bộ tập dự kiến. Khi chỉ một bên ký hoặc mất kết nối, trạng thái xác nhận chưa hoàn tất phải được nhìn thấy, cùng người có trách nhiệm xử lý tiếp.

Nếu cửa hàng không nhận một kiện và người giao mang kiện đi, kiện vẫn phải có người giữ và đích xử lý tiếp theo. Không đưa kiện vào tồn cửa hàng chỉ để khép bảng kê cho đủ số.

### 4.4. Đưa kiện sang sẵn sàng lấy

Chỉ chuyển “sẵn sàng lấy” khi đáp ứng đủ điều kiện của chính sách:

- Đã xác định đúng kiện, vận đơn và điểm nhận.
- Đã hoàn tất bằng chứng tiếp nhận cần thiết.
- Kiện không bị khóa vì hư hỏng, thiếu kiện đi kèm hoặc tranh chấp.
- Thông tin COD và điều kiện giao một phần đã được xác nhận.
- Nhân viên xác định được vị trí lưu để có thể tìm đúng kiện khi khách đến.

Thông báo cho người nhận là một kết quả của trạng thái này, không phải tác nhân tự làm kiện đủ điều kiện. Nếu gửi thông báo thất bại, kiện vẫn có thể đã sẵn sàng nhưng phải có trạng thái thông báo và kênh xử lý riêng. Không gửi lặp thông báo vì cùng sự kiện tiếp nhận được chuyển lại nhiều lần.

### 4.5. Trao cho người nhận

Khi khách đến, cửa hàng kiểm tra điều kiện lấy theo thỏa thuận: người đến có đủ căn cứ nhận thay không, mã nhận còn hiệu lực không, kiện có bị khóa hay đã giao chưa, số tiền và phương thức thanh toán nào được chấp thuận. Không coi việc biết tên hoặc số điện thoại của người nhận là đương nhiên đủ quyền lấy.

Nhân viên lấy đúng kiện, đối chiếu lại trước mặt người nhận và thực hiện thu tiền nếu có. Phải phân biệt việc khách đưa tiền với việc khoản thanh toán đã được xác nhận theo phương thức đó. Một ảnh giao dịch chưa kiểm chứng không tự làm phát sinh kết quả “đã thanh toán”.

Việc trao kiện và ghi bằng chứng giao cần được gắn với cùng một lần trao. Nếu đã xác nhận thu nhưng chưa trao được hàng, phải có hồ sơ đang xử lý, hoàn tiền hoặc tiếp tục giao theo quy tắc được duyệt; không tạo bằng chứng giao giả để cân bằng số liệu.

Bằng chứng nên xác định được kiện nào, điểm nào, nhân viên nào, người nhận theo vai trò nào, thời điểm phát sinh và hình thức xác nhận được chấp thuận. Chỉ thu thập dữ liệu định danh cần thiết, có quyền truy cập và thời hạn lưu phù hợp với chính sách áp dụng.

### 4.6. Hết thời hạn lưu và trả về mạng lưới

Hết hạn chờ lấy không có nghĩa cửa hàng đã chuyển trả kiện. Cần tách các mốc:

- Đến hạn xử lý theo chính sách, có kiểm tra gia hạn và tranh chấp còn mở.
- Được duyệt chuyển trả hoặc điều chuyển.
- Chuẩn bị kiện và đưa lên bảng kê xuất điểm.
- Bàn giao thực tế cho người nhận hàng của đơn vị vận chuyển.
- Hai bên xác nhận kết quả và chốt trách nhiệm đối với tập kiện đã rời điểm.

Trong lúc chờ xe lấy hàng hoàn, cửa hàng vẫn đang giữ kiện. Nếu khách đến trong khoảng đó, hệ thống phải thực hiện quyết định cho lấy hoặc không theo trạng thái khóa và thẩm quyền đã quy định, tránh vừa giao khách vừa để kiện trên bảng kê xuất điểm.

## 5. Những ngoại lệ quyết định chất lượng quy trình

### Giao thiếu, giao thừa và giao một phần

Giao thiếu vào điểm và giao một phần cho người nhận là hai quyết định khác nhau. Cửa hàng nhận được hai trong ba kiện không tự tạo quyền trao hai kiện đó cho khách.

Nếu cho phép giao một phần, phải có danh sách phần được giao, số tiền COD của phần đó và cách xử lý phần còn lại. Không tự chia COD theo số kiện, khối lượng hoặc giá trị ước đoán. Nếu vận đơn chỉ có tổng COD mà chưa có quy tắc phân bổ được chấp thuận, phải giữ phần chưa đủ điều kiện thay vì tùy ý thu một phần tiền.

Kiện giao thừa không được tự thêm vào vận đơn gần giống. Nếu cửa hàng tạm giữ vì người giao đã để lại, phải có hồ sơ giữ tạm, người đang giữ, vị trí, bằng chứng và thời hạn xác minh. Kiện này phải được tính trong kiểm đếm vật lý nhưng không được tự biến thành tồn sẵn sàng lấy của một khách bất kỳ.

### Quét trùng

Phân biệt ba tình huống:

- Cùng một sự kiện được gửi lại: ghi nhận việc nhận lại bản tin nếu cần, nhưng không cộng tồn, tính thêm phí, thu thêm COD hay gửi lại thông báo.
- Nhân viên quét lại cùng kiện để kiểm tra vị trí: đây có thể là sự kiện kiểm kê hợp lệ, nhưng không phải một lần nhận mới.
- Kiện thật sự rời điểm rồi quay lại: cần một nghiệp vụ quay lại có căn cứ, không bỏ qua chỉ vì mã kiện đã xuất hiện trước đó.

Do đó, nhận diện trùng phải xét ý nghĩa sự kiện, tham chiếu lần bàn giao và trạng thái hiện tại, không chỉ xét mã kiện. Nhật ký cần cho phép phân biệt thao tác lặp và lần di chuyển vật lý mới.

### Sự kiện đến sai thứ tự

Cần lưu cả thời điểm sự việc xảy ra và thời điểm hệ thống nhận được dữ liệu. Một sự kiện “điểm nhận kiện” gửi chậm không được kéo kiện từ “đã trao khách” quay lại “chờ khách lấy”. Nó có thể bổ sung lịch sử nếu bằng chứng nhất quán; nếu mâu thuẫn, mở ngoại lệ để xác minh.

Không luôn tin tuyệt đối đồng hồ thiết bị. Khi thời gian bất thường hoặc hai bên khai khác nhau, giữ dữ liệu gốc và đối chiếu bằng chứng bàn giao, chuyến, người xác nhận. Việc điều chỉnh phải có người thực hiện và lý do, không xóa dấu vết ban đầu.

### Mất kết nối

Trong mô hình giả định của bài này, thỏa thuận cho **ghi nhận tiếp nhận tạm ngoại tuyến**, nhưng không cho trao khách hoặc thu COD ngoại tuyến. Quy tắc có chủ ý ưu tiên kiểm soát rủi ro, không phải quy tắc bắt buộc cho mọi mạng lưới.

Khi mất kết nối:

- Nhân viên ghi danh sách kiện, tình trạng, vị trí giữ và xác nhận hai bên theo mẫu dự phòng được chấp thuận.
- Hàng nhận tạm có khu vực và nhãn phân biệt; không gửi thông báo sẵn sàng lấy.
- Người giao giữ bản đối chiếu để không mất dấu tập kiện đã để lại.
- Khi có mạng, đối chiếu từng sự kiện trước khi công nhận kết quả; không cộng thêm một lượt tồn do nhập lại phiếu giấy.
- Nếu kiện đã được xử lý ở nơi khác hoặc số lượng không khớp, giữ ngoại lệ, không ép toàn bộ lô thành thành công.

Nếu đơn vị muốn cho phép lấy hàng ngoại tuyến, cần một quyết định nghiệp vụ khác về xác minh quyền lấy, khóa giao lặp, tiền, bằng chứng và giới hạn tổn thất. Không bật tính năng chỉ vì thiết bị có thể lưu dữ liệu cục bộ.

### Hư hỏng, nhầm và mất hàng

Kiện có dấu hiệu hư hỏng được xử lý theo quyền nhận kèm bảo lưu hoặc từ chối đã thỏa thuận. Không đổi thành “đã giao thất bại cho khách” vì khách chưa đến lấy. Nếu quét nhầm vị trí nhưng kiện vẫn ở điểm, sửa vị trí bằng nghiệp vụ điều chỉnh; không tạo một lần chuyển kho giả.

Khi thiếu kiểm kê, cần khoanh vùng thời điểm và người giữ gần nhất dựa trên nhật ký, bảng kê và bằng chứng. Việc mở sự cố không đồng nghĩa đã kết luận bên nào bồi thường. Quyết định trách nhiệm và bồi thường cần đúng thẩm quyền, điều khoản và chứng cứ.

## 6. Sản phẩm mẫu: tiếp nhận có sai lệch và COD còn thiếu

### Dữ kiện giả định

Cửa hàng A được nhận lưu giữ đầu ra, thu COD khi trao đủ phần được phép và nhận kèm bảo lưu nếu bao bì bất thường. Không được giao một phần của cùng một vận đơn nếu chưa có phân bổ COD được duyệt. Nhận tạm ngoại tuyến được phép; trao khách ngoại tuyến không được phép.

Bảng kê B-17 dự kiến năm kiện: P101, P102, P103, P104 và P105. Trong ví dụ, mỗi kiện thuộc một vận đơn riêng để số liệu tiếp nhận dễ kiểm tra. Người giao thực tế đưa tới P101, P102, P103, P104 và P199.

| Kiện | Kết quả kiểm tra | Kết quả ghi nhận |
|---|---|---|
| P101 | Đúng bảng kê, bình thường, COD 450.000 đồng | Nhận bình thường, đủ điều kiện thì cho lấy |
| P102 | Đúng bảng kê, bình thường, không COD | Nhận bình thường, đủ điều kiện thì cho lấy |
| P103 | Đúng bảng kê, bình thường, COD 300.000 đồng | Nhận bình thường, đủ điều kiện thì cho lấy |
| P104 | Đúng bảng kê, bao bì rách, được phép giữ kèm bảo lưu | Ghi nhận đang giữ cách ly; khóa lấy; mở xử lý ngoại lệ |
| P105 | Có trên bảng kê nhưng không có thực tế | Ghi nhận thiếu ở lần bàn giao; chưa nhập tồn tại A |
| P199 | Có thực tế nhưng không thuộc bảng kê | Giữ tạm riêng theo biên bản; chưa cho lấy, chờ xác minh |

### Đối chiếu sau khi xe rời điểm

Có **năm kiện vật lý** trong cửa hàng: ba kiện nhận bình thường, một kiện giữ kèm bảo lưu và một kiện giữ tạm chưa thuộc bảng kê. Chỉ có **bốn kiện dự kiến** đã thực tế vào điểm; một kiện dự kiến còn thiếu. P199 không được dùng để bù P105 chỉ vì tổng số vật lý bằng tổng số trên bảng kê.

Kết quả B-17 là tiếp nhận có ngoại lệ, không phải “đủ năm kiện”. Trách nhiệm đối với P104 được ghi nhận theo biên bản nhận kèm bảo lưu. Việc giữ P199 có hồ sơ riêng liên kết với lần giao, tránh trở thành kiện vô chủ trên kệ. Mức tồn sẵn sàng lấy tối đa lúc này là ba kiện, sau khi những điều kiện còn lại đã đạt.

### Diễn biến sau đó

1. P101 được trao đúng người, có bằng chứng giao và thu COD 450.000 đồng. Tồn vật lý tại điểm giảm một; khoản đã thu tăng 450.000 đồng.
2. P102 được trao đúng quy trình, không phát sinh COD. Tồn vật lý giảm thêm một.
3. P103 chưa được lấy, nên COD 300.000 đồng vẫn là số phải thu khi giao, **chưa phải tiền cửa hàng đã thu và phải nộp**.
4. Thiết bị gửi lại sự kiện nhận P101. Hệ thống nhận diện thao tác lặp, không tăng tồn và không mở lại quyền lấy P101.
5. Một sự kiện tiếp nhận P102 có thời điểm phát sinh trước khi giao khách nhưng đến hệ thống sau đó. Sự kiện được đối chiếu vào lịch sử, không phục hồi P102 vào danh sách chờ lấy.

Tại thời điểm này có ba kiện vật lý còn ở điểm: P103, P104 và P199. Trong đó chỉ P103 thuộc nhóm sẵn sàng lấy; hai kiện còn lại vẫn có lý do khóa hoặc giữ tạm.

### Đối soát COD

Cuối kỳ, bằng chứng giao và giao dịch thu hợp lệ xác định cửa hàng đã thu COD **450.000 đồng** cho P101. Không cộng 300.000 đồng của P103 chưa giao. Cửa hàng thực nộp và được xác nhận nhận tiền **440.000 đồng**.

```text
COD đã thu hợp lệ:                 450.000 đồng
COD đã nộp và được xác nhận:       440.000 đồng
COD còn phải nộp / lệch chưa xử lý:  10.000 đồng
```

Giữ nguyên sự thật P101 đã được giao nếu bằng chứng giao hợp lệ. Không đổi thành chưa giao để xóa chênh tiền. Đồng thời không đánh dấu đối soát đủ vì có một chứng từ nộp tiền. Hồ sơ lệch 10.000 đồng cần người phụ trách, nguyên nhân và quyết định xử lý.

Nếu thỏa thuận trả thù lao cho cửa hàng, đó là khoản phải trả riêng. Chỉ được bù trừ với COD khi có điều khoản và chứng từ cho phép; nhân viên không tự lấy khoản thù lao dự kiến để giải thích thiếu tiền. Phí dịch vụ thu từ khách, nếu có, cũng phải có loại khoản và bên hưởng riêng, không gộp tất cả thành COD.

### Đầu ra hoàn chỉnh tại thời điểm chốt kỳ

Bộ kết quả bàn giao cho vận hành gồm bảng kê B-17 có ngoại lệ, sổ theo dõi dưới đây, hai hồ sơ trao khách hợp lệ cho P101/P102 và bảng đối soát COD 450.000 − 440.000 = 10.000 đồng. Các mã hồ sơ mô tả bên dưới là tham chiếu nghiệp vụ trong ví dụ; khi triển khai phải có mã duy nhất thực tế cho từng hồ sơ, không chỉ lưu tổng cuối kỳ.

| Kiện | Kết quả B-17 hoặc hồ sơ liên quan | Có vật lý tại A cuối kỳ? | Khả năng phục vụ cuối kỳ | Tiền và việc còn mở |
|---|---|---|---|---|
| P101 | Đã nhận bình thường; đã trao đúng người có bằng chứng | Không | Đã hoàn tất lần trao; không mở lại khi nhận bản tin lặp | Đã thu 450.000 đồng, liên kết bảng kê COD cuối kỳ |
| P102 | Đã nhận bình thường; đã trao đúng người có bằng chứng | Không | Đã hoàn tất lần trao; bản tin nhận đến muộn chỉ bổ sung lịch sử | Không COD |
| P103 | Đã nhận bình thường, có vị trí lưu | Có | Sẵn sàng lấy | 300.000 đồng chỉ phải thu khi giao, chưa vào tiền đã thu |
| P104 | Nhận kèm bảo lưu, có tình trạng bao bì và xác nhận hai bên | Có | Khóa lấy, giữ cách ly | Nhân sự xử lý ngoại lệ được chỉ định xác minh và quyết định theo thẩm quyền |
| P105 | Thiếu trong lần giao B-17; chưa có căn cứ nhận tại A | Không | Không nằm trong danh sách chờ lấy tại A | Điều phối truy tìm theo người giữ gần nhất, không kết luận mất chỉ từ việc thiếu ở lần này |
| P199 | Hồ sơ giữ tạm liên kết B-17, chưa ghép vận đơn | Có | Chưa được cho lấy | Điều phối xác minh nguồn, người giữ và đích xử lý; nhân viên A bảo quản tại vị trí giữ tạm |

Tổng chốt: **ba kiện vật lý**, **một kiện sẵn sàng lấy**, **hai kiện đang giữ nhưng bị khóa/chưa định danh**, **một kiện dự kiến chưa tới**. Bảng kê tiền ghi **đã thu 450.000 đồng, đã nhận nộp 440.000 đồng, chênh còn mở 10.000 đồng**; bộ phận đối soát phụ trách chênh tiền và không đóng kỳ là “đủ”. Khi P104/P199 có quyết định mới, ghi sự kiện xử lý tiếp, không sửa mất kết quả chốt kỳ ban đầu.

### Vì sao chọn cấu trúc thiết kế này?

1. **Chốt theo tập mã kiện thay vì tổng đếm:** P199 không thể bù P105. Cấu trúc này bảo toàn danh sách ngoại lệ để điều phối biết phải tìm kiện nào và không gửi nhầm thông báo cho khách của P105.
2. **Tách đang giữ với sẵn sàng lấy:** P104/P199 vẫn chiếm chỗ, vẫn có trách nhiệm bảo quản nhưng chưa được trao khách. Nhờ vậy kiểm kê không “mất” hai kiện chỉ vì chúng không hiện trong hàng chờ lấy.
3. **Tách ba nguồn chứng cứ:** nhật ký tiếp nhận xác định lịch sử, bằng chứng giao xác nhận P101/P102 đã rời điểm, bảng kê COD xác định tiền còn phải nộp. Không dùng chênh tiền để đảo trạng thái hàng.
4. **Chốt kết quả có ngoại lệ thay vì ép thành công toàn bộ:** hồ sơ mở có người xử lý và hành động tiếp theo. Đây là đầu ra hợp lệ của kỳ đối chiếu, không phải thiếu bước cho đến khi nhân viên tự gán hoặc xóa kiện để hết cảnh báo.

### Tiêu chí nghiệm thu của sản phẩm mẫu

| Mã | Given — dữ kiện đã có | When — hành động | Then — kết quả phải giữ được |
|---|---|---|---|
| SP-01 | B-17 dự kiến P101–P105; thực có P101–P104 và P199 | Hai bên xác nhận kết quả từng kiện | B-17 có bốn kiện dự kiến đã tới, một thiếu; P199 có hồ sơ riêng, không được thay P105 |
| SP-02 | P101 đã trao, bằng chứng giao và thu 450.000 đồng hợp lệ | Gửi lại cùng sự kiện nhận của P101 | Không tăng tồn, COD đã thu hoặc số thông báo; lần trao cũ vẫn có hiệu lực |
| SP-03 | P102 đã trao hợp lệ | Nhận muộn sự kiện tiếp nhận có bằng chứng nhất quán | Lưu thời điểm phát sinh/tiếp nhận; không tạo lại quyền lấy P102 |
| SP-04 | Chỉ P101 phát sinh tiền thu hợp lệ trong kỳ; đã xác nhận nhận nộp 440.000 đồng | Chạy đối soát COD | Chênh mở 10.000 đồng; không cộng COD P103 chưa thu, không bù trừ thù lao chưa được phép |

## 7. Quy tắc nghiệp vụ và dữ liệu cần bàn giao cho đội triển khai

Một danh sách quy tắc hữu ích phải nêu điều kiện, kết quả, bằng chứng và ngoại lệ, thay vì chỉ viết “hệ thống kiểm tra hợp lệ”.

| Mã | Quy tắc đề xuất trong mô hình minh họa | Bằng chứng hoặc dữ liệu cần có |
|---|---|---|
| NH-01 | Chỉ điểm và nhân viên có quyền hiện hành mới xác nhận nhận mới trong phạm vi dịch vụ được duyệt | Mã điểm, vai trò, phiên bản thỏa thuận, thời điểm áp dụng |
| NH-02 | Nhập tồn theo từng kiện có căn cứ tiếp nhận; không nhập cả bảng kê chỉ từ chữ ký tổng | Mã kiện, kết quả kiểm tra, bảng kê, xác nhận các bên |
| NH-03 | Kiện ngoài bảng kê cần chấp thuận bổ sung hoặc hồ sơ giữ tạm; không tự ghép đơn | Mã hồ sơ ngoại lệ, vị trí, người giữ, hướng xử lý |
| NH-04 | Kiện nhận kèm bảo lưu có ghi nhận giữ hàng nhưng chưa đủ điều kiện lấy | Lý do khóa, ảnh hoặc ghi chú theo chính sách, người xử lý |
| NH-05 | Một thao tác lặp không tạo thêm biến động tồn, COD, phí hay thông báo | Tham chiếu sự kiện và lần nghiệp vụ, kết quả xử lý lặp |
| NH-06 | Sự kiện đến muộn không tự làm lùi trạng thái hiện hành | Thời điểm phát sinh, thời điểm nhận dữ liệu, nguồn và lịch sử liên quan |
| NH-07 | Sẵn sàng lấy chỉ được xác lập sau khi đạt đầy đủ điều kiện tiếp nhận và phục vụ | Kết quả kiểm tra, vị trí, tình trạng khóa, điều kiện thu tiền |
| NH-08 | Trao một phần chỉ được thực hiện với tập kiện và số tiền được phê duyệt | Chính sách giao phần, danh sách kiện, COD được phân bổ |
| NH-09 | Một lần trao hợp lệ phải liên kết tập kiện, người có quyền lấy, bằng chứng và khoản thu tương ứng | Mã lần trao, căn cứ quyền lấy, chứng cứ giao và giao dịch tiền |
| NH-10 | Đã giao, đã thu và đã nộp đủ là các kết quả riêng | Bằng chứng giao, chứng từ thu, bảng kê và xác nhận nhận tiền |
| NH-11 | Nhận tạm ngoại tuyến không tự tạo quyền giao khách trong chính sách ví dụ | Mã phiếu dự phòng, thời điểm, tập kiện, trạng thái đối chiếu |
| NH-12 | Hết hạn lưu không tự giảm tồn; giảm tồn khi có chuyển giao thực tế có căn cứ | Quyết định chuyển trả, bảng kê xuất, xác nhận bên nhận |
| NH-13 | Điều chỉnh không xóa sự kiện cũ và không mặc nhiên kết luận trách nhiệm bồi thường | Sự kiện gốc, lý do, người duyệt, sự kiện điều chỉnh |

### Một bản ghi tiếp nhận tối thiểu nên trả lời được gì?

Không nhất thiết dồn vào một biểu mẫu, nhưng hồ sơ cần truy vết được: kiện nào, tại điểm nào, từ ai sang ai, thuộc lần giao và bảng kê nào, tình trạng thực tế, kết quả nhận, vị trí lưu, thời điểm phát sinh, thời điểm ghi nhận, người xác nhận, phiên bản quy tắc và ngoại lệ liên quan.

Nhật ký quét mã là một nguồn bằng chứng, không phải toàn bộ sự thật. Một lần quét hợp lệ về kỹ thuật nhưng sai cửa hàng hoặc xảy ra khi kiện vẫn ở trên xe không đủ để kết luận cửa hàng đã tiếp quản. Ngược lại, hàng đã thật sự được giữ tại điểm trong lúc mất mạng cần hồ sơ dự phòng để không mất dấu trách nhiệm.

Khi trình bày yêu cầu, cần xác định thao tác nào nhân viên điểm được làm, thao tác nào cần điều phối hoặc bộ phận đối soát. Quyền sửa COD, mở khóa kiện hư hỏng và hủy bằng chứng giao không nên được suy ra từ quyền quét mã thông thường.

## 8. Tiêu chí nghiệm thu theo tình huống

Các tiêu chí dưới đây dùng để thống nhất kết quả quan sát được giữa vận hành, đối soát và đội triển khai. Khi đưa vào dự án, bổ sung các mã dữ liệu và giới hạn thực của thỏa thuận.

| Tình huống | Khi thực hiện | Kết quả phải quan sát được |
|---|---|---|
| Điểm bị tạm dừng nhận mới | Nhân viên đề nghị nhận một kiện mới | Không xác nhận nhận bình thường; hiển thị lý do và luồng xử lý hàng đã tới; không làm mất trách nhiệm đối với hàng tồn cũ |
| Giao thiếu bảng kê | Chỉ bốn trong năm kiện dự kiến được xác nhận | Chỉ bốn kiện có kết quả tương ứng; kiện thiếu vẫn mở; bảng kê không báo nhận đủ |
| Kiện ngoài bảng kê | Quét P199 chưa có chấp thuận bổ sung | Không tự gán vào P105 hay vận đơn khác; ghi ngoại lệ/giữ tạm theo quyền được cấp |
| Bao bì bất thường | Nhận P104 kèm bảo lưu | Có bằng chứng và người xác nhận, có vị trí cách ly; chưa gửi thông báo cho lấy |
| Gửi lại cùng sự kiện | Sự kiện nhận P101 được truyền lại | Tồn, phí và thông báo không tăng; có thể truy vết kết quả nhận diện lặp |
| Dữ liệu đến chậm | Sự kiện nhận P102 tới sau khi đã giao hợp lệ | Lịch sử được đối chiếu nhưng kiện không xuất hiện lại trong danh sách chờ lấy |
| Tiếp nhận khi mất mạng | Có phiếu tạm và sau đó nhập/đồng bộ lại | Không tính hai lần; chỉ công nhận sẵn sàng lấy khi đối chiếu xong |
| Khách lấy khi chưa đủ căn cứ | Người đến không đáp ứng điều kiện nhận hoặc kiện đang khóa | Không ghi đã giao, không thu COD như một lần giao hoàn tất; có hướng xử lý phù hợp |
| Đơn nhiều kiện còn thiếu | Khách muốn lấy một kiện nhưng chưa có phân bổ COD được duyệt | Không tự chia COD; giữ trạng thái chờ quyết định giao phần hoặc chờ đủ kiện |
| Thu xong nhưng chưa trao | Gặp sự cố ở bước trao hàng | Có hồ sơ tiền và hàng còn chờ xử lý; không tự sinh bằng chứng đã giao |
| Nộp COD thiếu | Đã thu 450.000 đồng, nhận nộp 440.000 đồng | Ghi thiếu 10.000 đồng, chưa đối soát đủ; không đảo kết quả giao hợp lệ |
| Chuẩn bị chuyển trả | Kiện đã được duyệt hoàn nhưng xe chưa nhận | Kiện vẫn nằm trong tồn và trách nhiệm tại điểm; chưa báo đã bàn giao hoàn |

### Kiểm soát sau vận hành

Ba bảng đối chiếu phải liên kết được nhưng không thay thế nhau:

1. **Tồn vật lý:** đầu kỳ + các lần thực nhận − các lần thực xuất ± điều chỉnh có căn cứ. Kiện giữ tạm và cách ly cũng nằm trong kiểm đếm, được tách nhóm rõ ràng.
2. **Trách nhiệm theo bảng kê:** tập dự kiến, tập nhận, tập từ chối, tập thiếu và tập ngoại lệ; mỗi kiện có người xử lý tiếp.
3. **Tiền:** khoản phải thu theo phần giao, khoản đã thu hợp lệ, khoản đã nộp được xác nhận và phần chênh còn mở.

Có thể theo dõi thời gian từ nhận thực tế đến đủ điều kiện lấy, số kiện giữ tạm chưa xác minh, số kiện lệch kiểm kê và số tiền COD quá hạn nộp. Phải nêu rõ mốc bắt đầu, kết thúc và mẫu số khi đo. Ví dụ, thời gian xử lý ngoại lệ P104 không nên bị giấu trong một con số thời gian nhận trung bình chỉ tính các kiện bình thường.

## 9. Đối chiếu với luồng nhận gửi đầu vào

Khi cửa hàng nhận kiện từ người gửi, cấu trúc kiểm soát vẫn cần định danh, kiểm tra, ghi nhận trách nhiệm, vị trí lưu và bàn giao tiếp. Tuy nhiên, các mốc có nghĩa khác:

- “Cửa hàng đã nhận từ người gửi” không phải “đơn vị vận chuyển đã đưa kiện vào chuyến vận chuyển”. Cần xác định cửa hàng đại diện bên nào và mốc cam kết dịch vụ theo thỏa thuận.
- Thông báo cho người gửi là xác nhận tiếp nhận với phạm vi kiểm tra đã thực hiện, không phải bằng chứng giao cho người nhận cuối.
- Kiện chờ lấy bởi nhân viên vận chuyển vẫn thuộc tồn điểm; chỉ xuất khi bàn giao đúng người, đúng tập kiện có xác nhận.
- Phí gửi thu tại quầy và COD dự kiến thu ở đầu nhận là các khoản khác nhau. Việc nhập COD 450.000 đồng trên vận đơn đầu vào không làm cửa hàng đã thu 450.000 đồng.
- Nếu nhân viên lấy hàng chỉ nhận một phần bảng kê, phần chưa nhận tiếp tục ở điểm với lý do và kế hoạch xử lý, không được biến mất vì chuyến lấy hàng đã đóng.

Hai dịch vụ có thể dùng chung thao tác quét, nhưng không được dùng chung nghĩa trạng thái một cách mơ hồ. Trên màn hình, cần cho nhân viên biết đang nhận từ người gửi, nhận từ tuyến vào điểm, trao khách hay bàn giao cho tuyến lấy hàng.

## Lỗi thường gặp và cách sửa

| Lỗi: biểu hiện hoặc cách làm sai | Nguyên nhân hoặc hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Quét bảng kê rồi xác nhận đã nhận toàn bộ dù chưa kiểm đủ từng kiện | Tổng đếm che lấp giao thừa/giao thiếu; có thể thông báo cho lấy kiện chưa tới | Ghi tập mã thực nhận, thiếu, từ chối và giữ tạm. Sai: P199 bù P105 → Đúng: P105 thiếu; P199 có hồ sơ riêng |
| Dùng “đã nhận” cho cả điểm tiếp quản và khách đã lấy | Không xác định được ai đang giữ; bằng chứng nhận vào bị dùng thay bằng chứng giao | Tách lần giao vào điểm và lần trao khách; mỗi mốc có tập kiện, người xác nhận và chứng cứ riêng |
| Loại kiện cách ly khỏi tồn vì chưa được cho lấy | Sức chứa và kiểm kê vật lý bị thiếu; kiện không có người chịu trách nhiệm bảo quản | Tính mọi kiện đang giữ vào kiểm kê, tách nhóm bình thường/cách ly/giữ tạm; chỉ lọc nhóm đủ điều kiện vào danh sách sẵn sàng lấy |
| Chia tổng COD theo số kiện để giao một phần | Nhân viên tự quyết nghĩa vụ tiền; phần còn lại có thể bị thu thiếu hoặc thu trùng | Chặn trao phần chưa được duyệt; yêu cầu tập kiện, COD từng phần và tổng nghĩa vụ còn lại do bên có thẩm quyền xác nhận |
| Mỗi lần nhận bản tin đều tăng tồn, hoặc luôn lấy bản tin đến cuối làm trạng thái mới nhất | Bản tin lặp và bản tin chậm biến thành di chuyển hàng giả; kiện đã giao có thể được mở lấy lần nữa | Đối chiếu mã sự kiện, lần bàn giao và lịch sử. Gửi lại cùng sự kiện không thêm biến động; dữ liệu chậm nhất quán chỉ bổ sung lịch sử |
| Mất mạng vẫn cho trao khách; có mạng nhập phiếu giấy như lần nhận mới | Vi phạm phạm vi ngoại tuyến của thỏa thuận minh họa, dễ giao/nhập tồn hai lần | Nhận tạm có mẫu dự phòng và vị trí riêng; không trao/thu COD ngoại tuyến; khi kết nối lại đối chiếu phiếu với sự kiện đã ghi trước khi công nhận |
| Đánh dấu COD đủ khi có chứng từ nộp, hoặc hủy kết quả giao để xóa chênh tiền | Chứng từ có thể chỉ chứng minh nộp một phần; tiền và hàng bị sửa sai để khớp tổng | Đối chiếu khoản đã thu hợp lệ với khoản nộp đã xác nhận; mở chênh có người xử lý. Sai: 450.000 thu, 440.000 nộp là đủ → Đúng: còn 10.000 đồng, giữ bằng chứng giao hợp lệ |

## Bài thực hành

Các bài dưới đây là **bốn tình huống độc lập**, không cộng tồn hoặc tiền giữa các bài. Tất cả dùng hàng hóa thông thường và chính sách minh họa của bài học, trừ khi đề nêu điều kiện cụ thể hơn.

### Bài 1 — Tổng số bằng nhau có phải nhận đủ?

Một bảng kê dự kiến sáu kiện. Cửa hàng thực nhận năm kiện đúng bảng kê và một kiện ngoài bảng kê; một trong năm kiện đúng bảng kê phải giữ cách ly. Hãy xác định số kiện vật lý, số kiện dự kiến thực tới, số kiện dự kiến thiếu, số kiện ngoài bảng kê và số kiện tối đa có thể sẵn sàng lấy. Giả định bốn kiện bình thường đã đạt mọi điều kiện khác.

### Bài 2 — Một vận đơn ba kiện nhưng mới tới hai

Vận đơn V có ba kiện, tổng COD 900.000 đồng. Hai kiện đã tới cửa hàng và bình thường. Người nhận đề nghị lấy ngay hai kiện, trả 600.000 đồng. Thỏa thuận cho phép giao một phần nhưng hồ sơ chưa có số COD được phân bổ cho từng phần. Nhân viên có được thu theo đề nghị này không? Cần bổ sung điều kiện gì?

### Bài 3 — Giao xong nhưng dữ liệu và tiền chưa khớp

Kiện K có bằng chứng giao hợp lệ và đã thu COD 800.000 đồng. Sau đó hệ thống nhận một sự kiện tiếp nhận cũ của K. Cửa hàng nộp và được xác nhận nhận tiền 780.000 đồng; đồng thời đề nghị giữ 20.000 đồng làm thù lao nhưng thỏa thuận không cho bù trừ. Hãy lập kết quả đối với tồn, trạng thái giao và đối soát tiền, kèm bằng chứng cần đối chiếu và việc còn mở.

### Bài 4 — Thiết kế đối chiếu sau mất kết nối

Điểm B chỉ được nhận tạm ngoại tuyến, không được trao khách hoặc thu COD ngoại tuyến. Phiếu dự phòng F-08 có xác nhận hai bên ghi nhận thực giữ hai kiện M1 và M2, đều bình thường và thuộc bảng kê gửi tới B. Khách đến đòi lấy M1 khi điểm chưa có mạng. Khi kết nối lại, cùng sự kiện tiếp nhận M1 được gửi hai lần với mã E-81 và tham chiếu F-08; hệ thống cũng hiển thị một sự kiện M2 đã trao tại điểm C mà chưa có bằng chứng kèm theo. Kiểm kê tại B vẫn có cả M1 và M2. Không có khoản thu nào.

Yêu cầu đầu ra: (1) lập bảng xử lý M1/M2 gồm người giữ thực tế, kết quả công nhận, quyền cho lấy và ngoại lệ; (2) viết ba tiêu chí Given–When–Then cho khách đến lúc mất mạng, bản tin E-81 lặp và xung đột M2; (3) nêu điều kiện để kết thúc đối chiếu F-08. Giả định sau khi có mạng, M1 đã đạt các điều kiện phục vụ còn lại, còn xung đột M2 chưa được giải quyết.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

**Bài 1.** Sáu kiện vật lý; năm kiện dự kiến thực tới; một kiện dự kiến thiếu; một kiện ngoài bảng kê; tối đa bốn kiện sẵn sàng lấy. Năm kiện đúng bảng kê gồm bốn bình thường và một cách ly, nên không bỏ kiện cách ly khỏi kiểm kê. Kiện ngoài bảng kê không thay thế được mã kiện thiếu dù hai tổng số bằng nhau.

**Bài 2.** Chưa được thu 600.000 đồng và trao hai kiện theo phép tự chia. Cần phương án giao phần được bên có thẩm quyền phê duyệt, nêu chính xác tập kiện trao lần này, COD lần này, tập còn lại và nghĩa vụ tiền còn lại sao cho tổng không vượt/thiếu 900.000 đồng theo quy tắc được duyệt. Chính sách cho phép giao phần chưa phê duyệt một cách phân bổ cụ thể; đề nghị của khách không thay thế căn cứ đó.

**Bài 3.** Không nhập lại K vào tồn và không làm lùi kết quả giao. Đối chiếu sự kiện tiếp nhận cũ với mã kiện, lần bàn giao, thời điểm phát sinh/nhận dữ liệu và bằng chứng giao; nếu nhất quán thì chỉ bổ sung lịch sử. Đã thu 800.000 đồng, đã nộp được xác nhận 780.000 đồng, còn 20.000 đồng chưa nộp/xử lý. Mở hồ sơ chênh có người phụ trách và căn cứ xử lý; không sửa đã thu thành 780.000 đồng. Thù lao là khoản riêng vì thỏa thuận không cho bù trừ.

**Bài 4.** Kết quả đề xuất:

| Kiện | Người giữ thực tế | Công nhận và quyền lấy | Ngoại lệ/việc tiếp theo |
|---|---|---|---|
| M1 | Điểm B theo F-08 và kiểm kê | Công nhận một lần tiếp nhận sau đối chiếu; có thể sẵn sàng lấy khi có mạng và đủ điều kiện đã giả định | Ghi nhận E-81 được gửi lặp, không tạo thêm tồn hoặc lần nhận |
| M2 | Điểm B theo kiểm kê; lưu riêng việc dữ liệu đang mâu thuẫn | Chưa công nhận đã giao tại C; tạm khóa lấy trong lúc xác minh | Điều phối xác minh sự kiện tại C và bằng chứng liên quan, nhân viên B giữ kiện có vị trí; không xóa bản tin mâu thuẫn |

Ba tiêu chí tương ứng:

1. **Given** M1 mới nhận tạm tại B và đang mất mạng, **When** khách đến lấy, **Then** không ghi đã trao/không thu COD, hướng dẫn khách chờ kết nối theo chính sách; vẫn có hồ sơ hàng đang giữ. Quyền nhận tạm không bao gồm quyền giao ngoại tuyến.
2. **Given** M1 đã đối chiếu từ F-08 với sự kiện E-81, **When** nhận lại cùng E-81, **Then** chỉ có một biến động nhận M1 và không thêm thông báo; lần truyền lại không phải kiện mới.
3. **Given** M2 đang có vật lý tại B nhưng có bản tin đã trao tại C chưa có chứng cứ, **When** đối chiếu F-08, **Then** mở ngoại lệ, khóa lấy và giữ cả nguồn dữ liệu để xác minh; không cho bản tin đến sau tự phủ nhận kiểm kê.

F-08 có kết quả đối chiếu một phần: M1 hoàn tất, M2 còn mở. Chỉ kết thúc toàn bộ đối chiếu khi M2 có kết luận được người có thẩm quyền xác nhận, sự kiện điều chỉnh nếu cần và trách nhiệm/vị trí hiện hành rõ ràng. Có thể chốt công việc của M1 mà không ép M2 thành thành công; cuối thời điểm nêu trong đề B vẫn giữ hai kiện vật lý, chưa có bằng chứng trao mới và chưa có tiền thu.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một cửa hàng được nhận lưu giữ đầu ra không mặc nhiên được thu COD hoặc nhận gửi đầu vào?
2. Một đơn hàng nhiều kiện dùng chung vận đơn có thể có những kết quả nào khác nhau giữa các lần giao vào điểm và lần trao khách?
3. Ảnh kiện trên kệ và thông báo “sẵn sàng lấy” có thay thế bằng chứng giao hàng được không? Vì sao?
4. Làm sao phân biệt quét kiểm kê lặp với một kiện thực sự quay lại sau khi đã rời điểm?
5. Điều gì xảy ra với tồn và trách nhiệm khi hết hạn lưu nhưng xe chuyển trả chưa tới?
6. Vì sao cần lưu thời điểm sự việc xảy ra và thời điểm nhận dữ liệu, thay vì chỉ sắp trạng thái theo giờ bản tin đến?
7. Khi đã thu tiền nhưng chưa trao được kiện, vì sao không được tự đánh dấu đã giao hoặc coi tiền là đã nộp?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–7</summary>

1. Phạm vi dịch vụ và quyền thu tiền được xác định riêng theo thỏa thuận đang áp dụng. Suy từ quyền giữ hàng sang quyền thu COD hoặc nhận gửi sẽ tạo nghĩa vụ và rủi ro ngoài phạm vi đã được duyệt.
2. Một lần giao vào điểm có thể chỉ đưa tới một phần kiện; lần sau mới giao phần còn thiếu. Lần trao khách cũng có thể gồm một phần được phê duyệt hoặc phải chờ đủ. Vì vậy trạng thái kiện và kết quả từng lần không được tự nâng thành toàn bộ đơn/vận đơn hoàn tất.
3. Không. Ảnh trên kệ chứng minh một tình trạng giữ hàng, còn thông báo thể hiện khả năng phục vụ hoặc việc đã gửi tin. Bằng chứng giao cần gắn tập kiện thực trao với người đủ quyền lấy và một lần trao cụ thể.
4. Xét loại nghiệp vụ, tham chiếu sự kiện/lần bàn giao và lịch sử xuất–nhận thực tế. Quét kiểm kê không làm phát sinh một lượt nhận; kiện quay lại phải có căn cứ di chuyển mới, lý do và bên chuyển giao, không bị loại chỉ vì trùng mã kiện.
5. Kiện vẫn nằm trong tồn và trách nhiệm bảo quản tại điểm; hết hạn chỉ kích hoạt bước xử lý theo chính sách. Chỉ giảm tồn khi có bàn giao thực tế có căn cứ, tránh vừa báo đã hoàn vừa còn hàng trên kệ.
6. Hai thời điểm cho thấy độ trễ và giúp dựng lại trình tự nghiệp vụ. Một sự kiện tiếp nhận gửi chậm có thể xảy ra trước lần trao; lấy giờ đến làm thứ tự duy nhất sẽ mở lại kiện đã giao. Khi đồng hồ hoặc chứng cứ mâu thuẫn vẫn phải xác minh, không tự tin tuyệt đối vào giờ thiết bị.
7. Tiền đã thu và kiện chưa trao là một hồ sơ dở dang cần xử lý tiếp hoặc hoàn tiền theo thẩm quyền. Chưa có bằng chứng giao thì không tạo kết quả đã giao; đã thu tại điểm cũng chưa chứng minh tiền đã chuyển tới bên nhận COD. Gộp các mốc sẽ làm mất dấu cả quyền nhận hàng lẫn nghĩa vụ tiền.

</details>

## Checklist nghiệm thu

- [ ] Ghi rõ điểm được nhận lưu giữ, nhận gửi, nhận hoàn và thu những khoản nào; thử yêu cầu ngoài phạm vi phải có kết quả từ chối/xử lý rõ ràng.
- [ ] Mỗi lần nhận truy được phiên bản thỏa thuận, quyền nhân viên và điều kiện hoạt động/sức chứa đang áp dụng tại thời điểm đó.
- [ ] Đơn hàng, vận đơn, kiện, lần giao vào điểm và lần trao khách có tham chiếu phân biệt; thử một vận đơn nhiều kiện đến hai chuyến không bị chốt hoàn tất sớm.
- [ ] Bảng kê có kết quả từng mã kiện; ca tổng số bằng nhau nhưng khác tập mã vẫn phát hiện đủ kiện thiếu và kiện ngoài bảng kê.
- [ ] Kiện cách ly/giữ tạm có vị trí, người giữ và hồ sơ ngoại lệ; tính vào tồn vật lý nhưng không xuất hiện như kiện sẵn sàng lấy.
- [ ] Chỉ tạo quyền lấy sau bằng chứng tiếp nhận và các kiểm tra cần thiết; thông báo gửi lỗi có trạng thái riêng, không làm mất kết quả sẵn sàng lấy.
- [ ] Ca giao một phần chưa có phân bổ COD được duyệt bị chặn; phần được duyệt liên kết tập kiện, khoản thu và nghĩa vụ còn lại.
- [ ] Gửi lại cùng sự kiện nhận không tăng tồn, phí, tiền hoặc số thông báo; ca quay lại thực tế có nghiệp vụ mới vẫn được xử lý theo căn cứ.
- [ ] Sự kiện nhận đến sau bằng chứng trao hợp lệ không mở lại quyền lấy; mâu thuẫn thời gian/chứng cứ có luồng xác minh và dấu vết điều chỉnh.
- [ ] Mất mạng chỉ cho nhận tạm trong chính sách minh họa; thử khách đến lấy phải bị chặn, có mạng đối chiếu phiếu không tạo nhận trùng.
- [ ] Hồ sơ trao nối được người đủ quyền lấy, tập kiện, chứng cứ và khoản thu; ca thu xong chưa trao không tạo bằng chứng giả.
- [ ] COD đã thu, đã nộp được xác nhận và chênh còn mở được tính riêng; ca nộp thiếu không đảo giao hợp lệ hoặc tự bù thù lao, ca hết hạn chưa bàn giao hoàn vẫn giữ tồn.

## Kết luận

Quy trình nhận hộ tốt phải trả lời được ba câu hỏi độc lập: **kiện đang ở đâu và ai đang giữ; kiện đã được phép trao và thực sự trao cho ai; tiền nào đã thu và đã được nộp tới đâu**. Thỏa thuận xác định ranh giới dịch vụ và bằng chứng cần có. Nhật ký quét giúp truy vết từng kiện, bằng chứng giao xác nhận lần trao thực tế, còn bảng kê COD xác nhận nghĩa vụ tiền. Chỉ khi nối đúng ba mạch này, cửa hàng đối tác mới là một điểm nhận có kiểm soát thay vì một nhãn trạng thái mới trong hành trình đơn hàng.

## Tài liệu tham khảo

1. [UPS — UPS Access Point Locations: Package Pickup & Drop-Off](https://www.ups.com/us/en/business-solutions/expand-your-online-business/ups-access-point)
   Tra cứu mô hình điểm đối tác và phân biệt tiện ích nhận hàng với gửi hàng; đây là ví dụ dịch vụ của UPS tại thị trường Hoa Kỳ, không phải phạm vi mặc định của mọi cửa hàng.
2. [DHL eCommerce Netherlands — Can someone other than me collect the parcel from the DHL ServicePoint?](https://www.dhlecommerce.nl/en/consumer/faq/receiving/collect-parcel)
   Tra cứu điều kiện người khác đến lấy và yêu cầu xác minh tại điểm của dịch vụ được nêu; dùng để đặt câu hỏi về quyền nhận thay, không sao chép thành chính sách chung tại Việt Nam.
3. [GS1 — EPCIS Standard](https://ref.gs1.org/standards/epcis/)
   Tra cứu mô hình sự kiện truy vết, thời điểm, địa điểm và bối cảnh nghiệp vụ khi đặc tả nhật ký tiếp nhận/bàn giao giữa đối tác; không dùng chuẩn dữ liệu này để tự quyết quyền giao hoặc nghĩa vụ COD.

Các quy tắc COD, ngoại tuyến, bảo lưu và giao một phần trong bài là giả định thiết kế đã nêu. Khi triển khai, đối chiếu lại thỏa thuận được duyệt và tài liệu dịch vụ đúng thị trường; ba nguồn tham khảo không thay thế thỏa thuận đó.
