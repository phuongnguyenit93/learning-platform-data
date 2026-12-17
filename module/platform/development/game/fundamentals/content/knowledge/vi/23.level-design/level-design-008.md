# Xây dựng màn thủ công và khái quát sinh nội dung thủ tục

> **Trọng tâm bài học:** Phân chia quyền quyết định giữa tác giả và thuật toán để chọn cách dựng thủ công, thủ tục hoặc lai phù hợp với mục tiêu màn chơi.
> **Nguyên tắc cốt lõi:** Chỉ công bố biến thể vượt hợp đồng nghiệm thu có thể tái hiện; một tuyến thắng hay một seed không thay thế bằng chứng mọi trạng thái còn lối tiếp tục, kiểm tra trong engine và quan sát người chơi.

## Mục tiêu học tập

- Chỉ ra quyết định nào nên khóa bằng thiết kế thủ công và quyết định nào có thể giao cho thuật toán trong một nguyên mẫu cụ thể.
- Viết hợp đồng cho một mảnh màn: vai trò, đầu vào, đầu ra, điều kiện sử dụng và giới hạn của phần hình ảnh.
- Phân biệt thay đổi trang trí, thay đổi cấu trúc đường đi và thay đổi bài toán mà người chơi phải giải.
- Tạo một bộ sinh nhỏ có seed, số lần thử hữu hạn và bản dự phòng được kiểm tra bằng cùng luật.
- Đọc kết quả tìm đường theo trạng thái, không nhầm “có một lộ trình thắng” với “mọi trạng thái đã đến đều có đường tiếp tục”.
- Lập hồ sơ tái hiện lỗi gồm phiên bản, dữ kiện thực tế và phạm vi kiểm thử, thay vì chỉ gửi một số seed.

Một nhóm nhỏ có thể dựng một nhà kính rất chỉn chu bằng tay, nhưng không đủ thời gian dựng hàng trăm nhà kính khác nhau. Ngược lại, một bộ sinh có thể tạo ra hàng trăm sơ đồ mà người chơi vẫn cảm thấy đang đi qua cùng một bài toán. Vấn đề không phải là chọn phe “thủ công” hay “ngẫu nhiên”. Vấn đề là phân chia **quyền quyết định**, **phạm vi biến đổi** và **bằng chứng nghiệm thu**.

Bài này đặt hai cách làm trong cùng một vòng phát triển trò chơi: xác định trải nghiệm cần có, dựng một bản mẫu chơi được, mô tả điều không được phá vỡ, tạo biến thể, kiểm tra rồi đưa vào engine. Ví dụ xuyên suốt là trò chơi nhà kính không bạo lực. Người chơi đi lấy thẻ hạt giống, mở cổng và ra khỏi khu vườn; một nhánh ngắm cây là tùy chọn. Không có công cụ hay chỉ dẫn cho hoạt động ngoài thế giới trò chơi.

Phần thực hành chạy được bằng JavaScript độc lập. Nó sinh **đồ thị phòng trừu tượng**, không sinh mesh, không điều khiển nhân vật và không chứng minh rằng camera, collision, chữ hoặc lối đi thật trong engine đã hoạt động.

## 1. Bối cảnh, kiến thức đầu vào và phạm vi

Cần biết mảng, đối tượng, hàm, tập hợp, hàng đợi và cách duyệt đồ thị cơ bản. Kiến thức về blockout, vòng lặp cập nhật và trạng thái vật phẩm sẽ hữu ích, nhưng mọi giả định của ví dụ đều được nêu lại bên dưới.

Ba giới hạn học thuật quan trọng:

1. **Mô hình phòng không phải không gian vật lý.** Cạnh nối hai phòng chỉ nói rằng thiết kế cho phép một chuyển tiếp; chưa nói một capsule đi lọt cửa.
2. **Mốc trong trò chơi không phải kiến thức trong đầu người chơi.** Cờ “đã có thẻ” là dữ kiện có thể kiểm tra. Cờ “đã hiểu cơ chế” không tự nhiên xuất hiện chỉ vì nhân vật đi vào phòng hướng dẫn.
3. **Tính đa dạng cần được định nghĩa.** Hai bản khác màu có thể là hai tài nguyên khác nhau nhưng vẫn là cùng một cấu trúc quyết định.

Trong tài liệu nghiên cứu, PCG thường nói đến việc tạo nội dung trò chơi bằng thuật toán với đầu vào trực tiếp hạn chế hoặc gián tiếp. Ở đây, ta dùng nghĩa đó cho việc tạo và lắp biến thể màn, không đồng nhất PCG với AI điều khiển NPC hoặc với một công cụ vẽ bản đồ thuần túy. [PCG Book, chương mở đầu](https://www.pcgbook.com/chapter01.pdf)

## 2. Thủ công, thủ tục và lai: ai quyết định điều gì?

### 2.1. Làm thủ công không có nghĩa là không dùng công cụ

Một màn thủ công vẫn có thể dùng công cụ snap ô, nhân bản phòng, tính chiều rộng cửa hoặc chạy kiểm tra đường đi. Điểm chính là tác giả lựa chọn cấu trúc cuối cùng một cách trực tiếp: đoạn nào cho người chơi nhìn thấy đích, ở đâu có nhánh phụ, lúc nào giới thiệu thao tác mới.

Nếu tác giả đặt từng phòng rồi một script chỉ kiểm tra lỗi, chưa nên gọi script đó là bộ sinh màn. Nó là một công cụ hỗ trợ tác giả. Cách phân biệt này giúp nhóm biết đang đầu tư vào giảm thao tác lặp hay vào mở rộng không gian thiết kế.

Lợi thế thực dụng của thủ công:

- Có thể đặt một khoảnh khắc đặc biệt đúng vị trí, ví dụ lần đầu nhìn thấy cả khu vườn qua cửa sổ.
- Dễ thảo luận trên một bản cụ thể và quan sát lại cùng tình huống sau mỗi lần sửa.
- Giữ được ý nghĩa của chi tiết: một hàng chậu dẫn mắt tới công tắc thay vì xuất hiện chỉ để lấp khoảng trống.

Chi phí không nằm riêng ở thời gian kéo thả. Mỗi lần đổi thông số di chuyển, cỡ chữ hoặc camera, bản thủ công cũng cần kiểm tra lại. “Đã được tác giả đặt bằng tay” không phải một loại giấy miễn kiểm thử.

### 2.2. Sinh thủ tục không có nghĩa là bỏ quyền tác giả

Bộ sinh chỉ làm việc trong khả năng biểu diễn và luật đã được viết. Nếu thư viện chỉ có hành lang thẳng, chọn seed khác không tự tạo ra một cơ chế mới. Nếu bộ chấm điểm chỉ thưởng đường đi ngắn, nó không biết tác giả muốn một đoạn dừng để quan sát.

Các quyết định của tác giả chuyển từ “đặt chậu này ở tọa độ này” sang những câu như:

- Nhánh tùy chọn phải trở về tuyến có thể hoàn thành.
- Thẻ mở cổng phải lấy được trước khi cổng yêu cầu nó.
- Có thể thêm một đoạn nối, nhưng không quá ngưỡng độ dài tuyến chứng kiến đã định.
- Trang trí không được thay collision hoặc che dấu hiệu bắt buộc.
- Nếu không tạo được bản hợp lệ trong ngân sách, dùng bản dự phòng đã duyệt.

Như vậy, công việc tác giả không biến mất. Nó trở thành thiết kế **không gian các khả năng** và thiết kế **ranh giới chấp nhận**.

### 2.3. Lai theo lớp thường dễ kiểm soát hơn lai mọi thứ cùng lúc

Một nguyên mẫu nhỏ có thể phân chia như sau:

| Lớp | Tác giả khóa | Thuật toán được chọn | Bằng chứng cần có |
|---|---|---|---|
| Mục tiêu | Lấy thẻ rồi mở cổng | Không đổi | Luật hoàn thành rõ |
| Tuyến chính | Các vai trò bắt buộc | Chèn không hoặc một phòng nối | Có tuyến hoàn thành trong ngưỡng |
| Phòng cơ chế | Nội dung thử thách và cổng kết nối | Chọn biến thể đã kiểm tra | Hợp đồng phòng còn đúng |
| Nhánh phụ | Không chứa vật bắt buộc | Gắn ở một trong hai điểm | Không có trạng thái mắc kẹt |
| Hình thức | Vùng không che thông tin | Bảng màu, số cụm hoa | Không tác động luật chơi |
| Đưa vào engine | Bộ chuyển đổi và quy tắc readiness | Chọn tài nguyên tương ứng | Kiểm tra trong bản chạy thật |

Lai theo lớp không đồng nghĩa với một hệ thống *mixed-initiative* hoàn chỉnh. Theo cách dùng trong nghiên cứu, mixed-initiative nhấn mạnh sự tham gia có chủ động của cả con người lẫn công cụ trong quá trình đồng sáng tạo. Một bộ lắp phòng tự động từ thư viện do người viết là một cách kết hợp thủ công và thuật toán, nhưng chưa nhất thiết có giao diện cộng tác qua lại như vậy. [PCG Book, chương mixed-initiative](https://www.pcgbook.com/chapter11.pdf)

### 2.4. Khi nào nên giữ thủ công?

Nên cân nhắc giữ thủ công khi chi tiết được đặt có giá trị trải nghiệm cao và không dễ mô tả bằng luật: một cảnh giới thiệu, một câu đố cần bố cục chính xác, một tuyến tiếp cận cho lần đầu học điều khiển.

Nên cân nhắc sinh biến thể khi phần lặp có cấu trúc rõ, thư viện đầu vào có hợp đồng ổn định và nhóm có thể kiểm tra đầu ra. Ví dụ: thay đổi phòng nối giữa các mốc, tạo nhiều biến thể thử nghiệm nội bộ, hoặc rải cây trang trí trong vùng đã loại trừ lối đi.

Nếu nhóm chưa làm được một màn mẫu tốt, viết bộ sinh thường chỉ nhân rộng một thiết kế chưa rõ. Một lựa chọn tiết kiệm là hoàn thiện một bản thủ công, trích xuất các phần được phép thay đổi, rồi chỉ tự động hóa phần đó.

## 3. Bắt đầu từ một bản chuẩn, không bắt đầu từ nút “Random”

### 3.1. Viết một câu trải nghiệm có thể thảo luận

Bản chuẩn của bài:

> Người chơi nhìn thấy cổng chưa mở, tìm thẻ hạt giống ở phòng bên, quay lại mở cổng; có thể ghé nhánh ngắm cây nhưng không bị khóa trong nhánh đó.

Câu này nêu trình tự và quyền lựa chọn. Nó vẫn chưa phải một tiêu chí kiểm tra đầy đủ. Cần chuyển thành các mệnh đề về dữ liệu:

- Có đúng một điểm bắt đầu, một thẻ, một cổng và một lối ra.
- Không thể vào cổng hoặc lối ra khi chưa có thẻ.
- Thẻ không bị tiêu thụ, không rơi mất và không bị đối tượng khác lấy trong mô hình này.
- Đi tới phòng thẻ tự động nhận thẻ, không có thao tác bổ sung.
- Mỗi cạnh được phép đi đều tồn tại và không tốn tài nguyên.
- Khi vào lối ra, phiên chơi được coi là hoàn thành; không đi tiếp.
- Từ mỗi trạng thái có thể đến, còn tồn tại một chuỗi bước hợp lệ tới lối ra.
- Tuyến thắng ngắn nhất không quá bảy cạnh.

Đây là **hợp đồng riêng của nguyên mẫu**, không phải định luật của thiết kế màn. Một trò chơi khác có thể cho phép đường một chiều, thẻ tiêu thụ hoặc màn không có đích. Khi đó mô hình và tiêu chí phải đổi.

### 3.2. Đồ thị vai trò của bản thủ công

Sáu phòng:

| ID | Vai trò | Điều gì xảy ra khi tới? |
|---|---|---|
| S | Bắt đầu | Chưa có thẻ |
| F | Ngã rẽ | Có thể chọn nhánh |
| K | Phòng thẻ | Nhận thẻ tự động |
| G | Cổng | Chỉ vào được nếu đã có thẻ |
| E | Lối ra | Chỉ vào khi có thẻ; kết thúc lượt |
| O | Nhánh ngắm cây | Không đổi vật phẩm; phải có đường trở lại |

Các cạnh hai chiều là S–F, F–K, F–G, F–O. Cạnh G→E là một chiều.

Tuyến thắng ngắn nhất: S→F→K→F→G→E, gồm năm cạnh. Đó là **số chuyển phòng** của mô hình, không phải số giây và không phải số lần nhấn nút trong engine.

Khi có thẻ, người chơi vẫn có thể quay về S hoặc ghé O. Vì vậy chỉ lưu tên phòng là không đủ. F trước và sau khi lấy thẻ có các khả năng tiếp theo khác nhau.

### 3.3. Bản chuẩn cần cả ý định và bản giải thích

Đừng chỉ lưu một ảnh đẹp. Một hồ sơ bản chuẩn nên có:

- Sơ đồ vai trò và đường đi.
- Hợp đồng trạng thái ở mỗi chuyển tiếp.
- Lý do một chi tiết phải cố định.
- Danh sách chỗ được phép biến đổi.
- Một tuyến chứng kiến để người khác tái hiện.
- Những phép kiểm tra còn thiếu trong engine.

Ví dụ, yêu cầu F–O có đường về không xuất phát từ việc mọi cạnh trò chơi phải hai chiều. Nó xuất phát từ việc O là nhánh tùy chọn, không có đích riêng và không có cơ chế reset trong hợp đồng. Nếu O trở thành một kết thúc tùy chọn hợp lệ, phải mô tả và kiểm tra lại điều kiện thắng thay vì lặng lẽ bỏ lỗi.

## 4. Biểu diễn nào thì kiểm tra được điều đó

### 4.1. Ba biểu diễn có ích nhưng không thay thế nhau

**Đồ thị nhiệm vụ** mô tả việc phải làm: lấy thẻ, mở cổng, ra khỏi nhà kính.

**Đồ thị không gian** mô tả các vùng và chuyển tiếp: phòng nào nối phòng nào, hướng nào được phép đi.

**Bố cục trong engine** chứa kích thước, collider, vật liệu, ánh sáng, camera, UI và đối tượng tương tác.

Có thể nối hai phòng trên đồ thị mà cửa thật lại bị một chậu trang trí chặn. Có thể dựng một hành lang đủ rộng nhưng đặt thẻ sau chính cổng cần nó. Bài học kiểm tra đồ thị không gian kèm một bit vật phẩm, không tự giải được tất cả các lớp còn lại.

Các phương pháp dựng nội dung khác nhau thường lựa chọn biểu diễn và mức kiểm soát khác nhau; tài liệu về phương pháp constructive minh họa nhiều họ kỹ thuật như phân chia không gian, phát triển đường, automata và grammar. Ta không triển khai các họ thuật toán đó ở đây. [Chương về constructive generation của nhóm tác giả PCG Book](https://www.antoniosliapis.com/articles/pcgbook_dungeons.php)

### 4.2. Hợp đồng mảnh màn

Một mảnh phòng có thể được ghi bằng các nhóm dữ liệu:

- **Ngữ nghĩa:** phòng thẻ, ngã rẽ, phòng nghỉ, đoạn nối.
- **Cổng kết nối:** ID ổn định, hướng, loại chuyển tiếp, điều kiện vào.
- **Trạng thái:** sinh vật phẩm gì, giữ gì khi rời phòng, có thay đổi lâu dài không.
- **Không gian:** khoảng trống tối thiểu, vùng spawn, vùng không đặt đồ.
- **Trình bày:** vị trí bảng chỉ dẫn, tương phản, dấu hiệu không chỉ bằng màu.
- **Chi phí:** số đối tượng, bộ nhớ tài nguyên, yêu cầu cập nhật.
- **Phiên bản:** thay đổi nào tương thích, thay đổi nào cần kiểm tra lại.

Trong mã, “variant” chỉ chọn một biến thể trình bày có cùng ngữ nghĩa. Nếu hai phòng mang cùng vai trò K nhưng một phòng không cho quay ra, chúng không tương đương về hợp đồng. Không nên giấu khác biệt đó sau cùng một nhãn “phòng thẻ”.

### 4.3. Luật cứng và sở thích mềm

Luật cứng chặn công bố bản lỗi: cạnh trỏ tới phòng không tồn tại, không có đường thắng, tồn tại trạng thái mắc kẹt.

Sở thích mềm giúp chọn giữa các bản đã hợp lệ: mức rẽ nhánh mong muốn, nhịp xen kẽ đoạn hẹp/rộng, sự hiện diện của một điểm ngắm cảnh.

Không cộng một số điểm “đẹp” vào điểm “chơi được” để bù một màn không thể kết thúc. Nếu tính điểm tổng khiến màn không có lối ra vẫn được nhận vì nhiều hoa, chính hàm nghiệm thu đã sai mục đích.

Ngưỡng bảy cạnh trong bài là một quy tắc biên tập được áp dụng như luật cứng cho ví dụ. Nó không tự đại diện cho độ khó, thời lượng hoặc sự thích thú.

## 5. Họ quy trình sinh và nơi con người vẫn tham gia

Có thể hình dung bốn lối làm, không cần gắn cả dự án với một nhãn duy nhất:

1. **Dựng trực tiếp:** tạo cấu trúc theo những bước đã biết. Ví dụ giữ chuỗi phòng bắt buộc rồi thêm nhánh quay về.
2. **Sinh rồi kiểm tra:** dựng ứng viên, chạy validator, bỏ bản lỗi và thử trong ngân sách.
3. **Tìm kiếm theo tiêu chí:** so sánh nhiều ứng viên hợp lệ theo hàm đánh giá đã định. Hàm đánh giá vẫn cần kiểm chứng với mục tiêu thiết kế.
4. **Cộng tác qua công cụ:** người thiết kế khóa một số phòng, công cụ đề xuất phần còn lại, người thiết kế sửa hoặc yêu cầu gợi ý khác.

Mã thực hành dùng cách hai với một cấu trúc lai rất nhỏ. Thư viện cố ý cho phép một nhánh không có đường trở về để thể hiện việc **mảnh có thể hợp lệ riêng lẻ nhưng không phù hợp ngữ cảnh**. Validator toàn màn phải bắt được lỗi này. Đây là tình huống giảng dạy, không phải khuyến nghị giữ một tỷ lệ lỗi cố ý trong bộ sinh sản xuất.

Sau khi hiểu lỗi, có hai cách cải tiến hợp lý:

- Lọc các mảnh không có đường trở về trước khi gắn vào một nhánh không có reset.
- Mở rộng luật thiết kế để có cơ chế trở lại rõ ràng, rồi thêm trạng thái và chuyển tiếp đó vào validator.

Cả hai đều tốt hơn việc tăng số lần thử vô hạn. Tăng số lần thử chỉ giảm xác suất chạm fallback trong một phân bố cụ thể; không sửa hợp đồng ghép mảnh sai.

### 5.1. Offline hay runtime?

Sinh offline để tác giả duyệt và lưu bản đã chọn thường dễ kiểm soát đối với nguyên mẫu. Công cụ có thể báo lỗi, tác giả sửa, chạy trong engine và giữ đầu ra.

Sinh runtime cần thêm đường xử lý từ chối, readiness tài nguyên, ngân sách thời gian và lựa chọn bản dự phòng. Không được cho người chơi đi vào một bản vừa được sinh nhưng chưa được kiểm tra xong.

Với nhiều người chơi, từng máy tự chạy cùng seed chưa đủ để bảo đảm cùng màn. Phiên bản thư viện, thứ tự duyệt, nội dung tài nguyên và quyết định nhận/fallback cũng cần thống nhất. Ví dụ bài này là thuần dữ liệu một tiến trình, không có giao thức mạng.

### 5.2. Công cụ cần cho tác giả thấy lý do

Một công cụ hữu ích không chỉ hiển thị “failed”. Nó có thể trả về:

- Mã lỗi và trạng thái gây lỗi.
- Tuyến thắng ngắn nhất tìm được, nếu có.
- Các trạng thái không còn đường tới đích.
- Những quyết định của generator cho ứng viên đó.
- Bản chuẩn đã dùng nếu phải fallback.

Thông báo “nhánh O trở thành điểm cụt sau khi lấy thẻ” giúp tác giả sửa đúng hơn “điểm chất lượng 0,42”. Dữ liệu debug không nhất thiết hiện cho người chơi; đó là hai đối tượng sử dụng khác nhau.

## 6. Seed, phiên bản và tái hiện: một số không phải cả bản đồ

### 6.1. Seed kiểm soát một quá trình, không tự mô tả kết quả

Muốn tái hiện, ít nhất phải biết:

- Seed được hiểu là số nguyên không dấu 32 bit hay chuỗi được chuẩn hóa theo cách nào.
- Thuật toán RNG và thứ tự gọi.
- Phiên bản generator, thư viện phòng và luật nghiệm thu.
- Cấu hình đầu vào.
- Số ứng viên bị loại và ứng viên nào được nhận.
- Bố cục chuẩn hóa thực tế đã công bố.

Nếu một bản cập nhật thêm một lần gọi RNG để chọn màu trước khi chọn nhánh, toàn bộ phần sau có thể đổi dù seed không đổi. Tách luồng topology và trang trí làm giảm kiểu phụ thuộc này; nó không thay thế việc lưu phiên bản.

Không dùng Math.random() cho hợp đồng replay tùy seed trong bài. Đặc tả ECMAScript cho phép cách triển khai của hàm này do môi trường xác định; API cũng không có tham số đặt seed. [ECMAScript, Math.random](https://tc39.es/ecma262/multipage/numbers-and-dates.html#sec-math.random)

### 6.2. RNG của ví dụ được khóa để học, không để bảo mật

Ví dụ tự định nghĩa một LCG 32 bit bằng Math.imul và phép chuyển về unsigned. Hàm chọn số nhỏ lấy 16 bit cao rồi loại phần dư ở cuối miền để không tạo thiên lệch modulo từ kích thước miền 65.536.

Điều đó **không** làm các lần rút độc lập, không chứng minh chất lượng thống kê cho mọi workload và không biến seed thành bí mật. Giới hạn 64 lần rút là một hàng rào hữu hạn của hàm mẫu. Không dùng RNG này cho mục đích bảo mật hoặc hứa hẹn phân bố sản xuất chỉ dựa trên ví dụ.

Hai tag tách luồng trong mã là lựa chọn cụ thể của bài; chúng không phải một cơ chế phân luồng đã được chứng minh độc lập. Ta kiểm tra đúng thuộc tính hẹp cần có: thêm 13 lần rút trang trí không đổi topology của ứng viên cùng seed và số lần thử.

### 6.3. Seed của engine cũng cần quản lý phiên bản

Godot cung cấp RandomNumberGenerator với seed và state. Tài liệu cũng nêu thuật toán bên dưới là chi tiết triển khai. Vì vậy, lưu seed không thay cho khóa phiên bản hoặc lưu đầu ra quan trọng khi cần tái hiện lâu dài. Nếu khôi phục state RNG, dùng giá trị state đã thu từ RNG theo hợp đồng của API, không tự đoán một state tùy ý. [Godot RandomNumberGenerator](https://docs.godotengine.org/en/stable/classes/class_randomnumbergenerator.html)

Trong nguyên mẫu nhỏ, lưu nguyên JSON chuẩn hóa dễ kiểm tra hơn một mã băm tự chế. Chuỗi canonical trong ví dụ không phải chữ ký an toàn và không xác thực nguồn dữ liệu. Nó chỉ giúp so sánh chính xác dữ liệu mà bộ chạy hiện tại đã dùng.

## 7. Ví dụ hoàn chỉnh: một bộ lắp phòng nhà kính có hàng rào nghiệm thu

### 7.1. Đầu vào và đầu ra

Đầu vào:

- Một seed uint32.
- Tối đa bốn ứng viên trong lần dùng thông thường; API cho phép từ 0 đến 32.
- Năm vai trò bắt buộc: start, fork, key, gate, exit.
- Nhánh O luôn có; phòng nối X có thể được chèn vào cấu trúc ứng viên.
- Luật thẻ tồn tại vĩnh viễn sau khi vào K, cổng và lối ra cần thẻ.
- Ngưỡng tuyến thắng ngắn nhất là bảy cạnh.
- Bản thủ công làm fallback và phải qua cùng validator.

Đầu ra được công bố:

- Bản dữ liệu đã chuẩn hóa, không giữ tham chiếu tới ứng viên đầu vào.
- Tuyến chứng kiến, số trạng thái đã đến và danh sách trạng thái mắc kẹt rỗng.
- Ticket ghi phiên bản, seed yêu cầu, số lần thử, lý do loại và canonical của bản thực tế.
- Cờ generated hoặc fallback; không giấu việc dùng dự phòng.

### 7.2. Những quyết định thiết kế có chủ đích

**Giữ vai trò nhiệm vụ.** Bộ sinh không được bỏ K hoặc biến O thành vật bắt buộc. Mục đích là so sánh quy trình dựng màn, chưa phải tạo ra cơ chế mới.

**Biến đổi có giới hạn.** Nó được thêm X trên tuyến F–G, gắn O tại F hoặc G và thay trang trí. Nhóm có thể nắm được không gian kết quả, thay vì sinh ra sơ đồ lớn chưa có cách giải thích.

**Duyệt trạng thái có thẻ.** Người chơi ở O khi chưa có thẻ và khi đã có thẻ là hai trạng thái riêng. Đây là phần dữ liệu làm cho “có đường trên bản đồ” khác “có thể hoàn thành theo luật”.

**Tách ứng viên và bản công bố.** Chỉ pack đầu ra của audit đã đạt. Factory lỗi hoặc ứng viên lỗi không được trả ra như một màn đang chơi.

**Fallback là nội dung thật.** Bản dự phòng được audit trước vòng thử; nếu chính fallback sai, chương trình từ chối chứ không đưa một thứ chưa kiểm tra cho người chơi.

**Không giấu phạm vi bảo đảm.** Kiểm tra có đường tiếp tục không chứng minh người chơi sẽ tự tìm đúng đường, và đồ thị không chứng minh cửa có chiều rộng hợp lệ.

### 7.3. Hai mệnh đề khác nhau phải được kiểm tra riêng

Với tập trạng thái đã đến R và tập trạng thái thắng W:

- Có tuyến thắng từ đầu: tồn tại một đường từ trạng thái đầu tới W.
- Không có trạng thái mắc kẹt theo mô hình: với mọi s thuộc R, tồn tại đường từ s tới W.

Mệnh đề thứ hai vẫn không nói mọi chuỗi thao tác đều kết thúc. Người chơi có thể đi vòng F–O mãi. Nó nói sau mọi trạng thái đã đến trong mô hình, người chơi **vẫn còn khả năng** tiếp tục đến đích.

Thuật toán:

1. Duyệt xuôi từ (S, chưa có thẻ), chỉ thực hiện các cạnh hợp lệ.
2. Lưu quan hệ trước–sau của các trạng thái thực sự đã đến.
3. Từ các trạng thái thắng, duyệt ngược trên quan hệ đó.
4. Trạng thái đã đến nhưng không nằm trong tập duyệt ngược là trạng thái mắc kẹt.
5. Tuyến parent của BFS cung cấp một tuyến thắng ngắn nhất theo số cạnh.

Nếu xóa O→F, tuyến S→F→K→F→G→E vẫn tồn tại. Nhưng O:0 và O:1 trở thành hai trạng thái không thoát được. Validator phải loại bản này, dù ảnh tuyến chính vẫn trông đúng.

### 7.4. Luồng dữ liệu

```mermaid
flowchart TD
  A["Tác giả khóa mục tiêu và hợp đồng"] --> B["Dựng bản chuẩn và thư viện"]
  B --> C["Seed + phiên bản + ngân sách"]
  C --> D["Dựng ứng viên riêng"]
  D --> E["Chuẩn hóa schema"]
  E --> F{"Có tuyến thắng và không mắc kẹt?"}
  F -- "Không" --> G{"Còn lượt thử?"}
  G -- "Có" --> D
  G -- "Không" --> H["Kiểm tra bản dự phòng"]
  H --> I{"Dự phòng đạt?"}
  I -- "Không" --> J["Từ chối công bố và báo lỗi"]
  F -- "Có" --> K["Đóng băng dữ liệu + ticket"]
  I -- "Có" --> K
  K --> L["Adapter engine, readiness và kiểm tra bản chạy"]
  L --> M["Quan sát chơi thử và sửa hợp đồng"]
```

Sơ đồ không biến các giai đoạn thành một phép đo. Mã tiếp theo dừng ở dữ liệu đã audit và ticket; không tự chạy adapter, engine hoặc quan sát người chơi.

## 8. Thực hành chạy được: bản thủ công, ứng viên và công bố

Lưu toàn bộ khối JavaScript sau vào một tệp hybrid.js và chạy bằng Node.js. Không cần package ngoài. Mã nhận các đối tượng JSON-like do bài tự tạo; không chạy mã được tải từ người dùng.

Trong dữ liệu chuẩn hóa, field ngoài schema không được giữ lại. Đây không phải một bộ kiểm tra an ninh cho đối tượng JavaScript có getter hoặc Proxy do bên ngoài cung cấp. Khi nhận JSON từ hệ thống khác, cần giới hạn kích thước trước khi parse và thẩm định ở ranh giới nhập dữ liệu riêng.


```js
"use strict";

// Luu nguyen khoi nay thanh hybrid.js; chay: node hybrid.js
const GEN = "greenhouse-hybrid-v1";
const LIB = "rooms-v1";
const RNG = "lcg32-v1";
const RULE = "key-gate-v1";
const LIMIT = 7;
const copy = x => JSON.parse(JSON.stringify(x));
const cmp = (a, b) => a < b ? -1 : a > b ? 1 : 0;
const uint = x => Number.isInteger(x) && x >= 0 && x <= 0xffffffff;
function need(ok, text) { if (!ok) throw new Error(text); }
function freeze(x) {
  if (x && typeof x === "object") {
    for (const v of Object.values(x)) freeze(v);
    Object.freeze(x);
  }
  return x;
}

function makeRng(seed) {
  need(uint(seed), "seed must be uint32");
  let state = seed;
  return {
    next() {
      state = (Math.imul(1664525, state) + 1013904223) >>> 0;
      return state;
    },
    int(n) {
      need(Number.isInteger(n) && n >= 1 && n <= 32, "bad range");
      const top = 65536 - (65536 % n);
      for (let i = 0; i < 64; i++) {
        const r = this.next() >>> 16;
        if (r < top) return r % n;
      }
      throw new Error("rng draw budget");
    }
  };
}
function derive(seed, attempt, tag) {
  return (seed + Math.imul(attempt + 1, 0x9e3779b9) + tag) >>> 0;
}
const node = (id, kind, variant = "base") => ({ id, kind, variant });
const edge = (from, to) => ({ from, to });

function authored() {
  return {
    schema: "room-graph-v1",
    nodes: [
      node("S", "start"), node("F", "fork"), node("K", "key"),
      node("G", "gate"), node("E", "exit"), node("O", "optional")
    ],
    links: [
      edge("S", "F"), edge("F", "S"),
      edge("F", "K"), edge("K", "F"),
      edge("F", "G"), edge("G", "F"),
      edge("G", "E"), edge("F", "O"), edge("O", "F")
    ],
    decor: { palette: 0, flowerCount: 3 }
  };
}

// Hai luong rieng: trang tri khong duoc lam doi topology.
function candidate(seed, attempt, extraDecorDraws = 0) {
  need(uint(seed), "seed must be uint32");
  need(Number.isInteger(attempt) && attempt >= 0 && attempt < 32,
    "bad attempt");
  need(Number.isInteger(extraDecorDraws) &&
    extraDecorDraws >= 0 && extraDecorDraws <= 100, "bad decor draws");
  const t = makeRng(derive(seed, attempt, 17));
  const d = makeRng(derive(seed, attempt, 0x12345678));
  for (let i = 0; i < extraDecorDraws; i++) d.next();
  // Su dung bit cao qua dich 16 de tranh chi doc bit thap cua LCG.
  const choice = n => t.int(n);
  const addHall = choice(2) === 1;
  const attach = choice(2) === 0 ? "F" : "G";
  const hasReturn = choice(3) !== 0;
  const a = authored();
  a.nodes.find(n => n.id === "K").variant =
    d.int(2) === 0 ? "key-north" : "key-south";
  a.decor = { palette: d.int(4), flowerCount: 2 + d.int(5) };
  a.links = a.links.filter(e => e.from !== "O" && e.to !== "O");
  a.links.push(edge(attach, "O"));
  if (hasReturn) a.links.push(edge("O", attach));
  if (addHall) {
    a.nodes.push(node("X", "path"));
    a.links = a.links.filter(e =>
      !((e.from === "F" && e.to === "G") ||
        (e.from === "G" && e.to === "F")));
    a.links.push(edge("F", "X"), edge("X", "F"),
      edge("X", "G"), edge("G", "X"));
  }
  return a;
}

function compile(raw) {
  need(raw && typeof raw === "object" && !Array.isArray(raw), "object");
  need(raw.schema === "room-graph-v1", "schema");
  need(Array.isArray(raw.nodes) && raw.nodes.length >= 5 &&
    raw.nodes.length <= 12, "node count");
  need(Array.isArray(raw.links) && raw.links.length <= 40, "link count");
  const kinds = new Set(["start", "fork", "key", "gate", "exit",
    "optional", "path"]);
  const nodes = [];
  const byId = new Map();
  for (const n of raw.nodes) {
    need(n && typeof n === "object" &&
      typeof n.id === "string" && /^[A-Z][A-Z0-9_]{0,7}$/.test(n.id),
      "node id");
    need(!byId.has(n.id), "duplicate id");
    need(kinds.has(n.kind), "node kind");
    need(typeof n.variant === "string" &&
      /^[a-z0-9-]{1,32}$/.test(n.variant), "variant");
    const clean = node(n.id, n.kind, n.variant);
    nodes.push(clean); byId.set(clean.id, clean);
  }
  for (const kind of ["start", "fork", "key", "gate", "exit"])
    need(nodes.filter(n => n.kind === kind).length === 1, "unique " + kind);
  const links = [];
  const seen = new Set();
  for (const e of raw.links) {
    need(e && byId.has(e.from) && byId.has(e.to), "edge endpoint");
    need(e.from !== e.to, "self edge");
    const id = e.from + ">" + e.to;
    need(!seen.has(id), "duplicate edge");
    need(byId.get(e.from).kind !== "exit", "exit is absorbing");
    seen.add(id); links.push(edge(e.from, e.to));
  }
  need(raw.decor && Number.isInteger(raw.decor.palette) &&
    raw.decor.palette >= 0 && raw.decor.palette <= 3, "palette");
  need(Number.isInteger(raw.decor.flowerCount) &&
    raw.decor.flowerCount >= 0 && raw.decor.flowerCount <= 20, "flowers");
  nodes.sort((a, b) => cmp(a.id, b.id));
  links.sort((a, b) => cmp(a.from + ">" + a.to, b.from + ">" + b.to));
  // Khong giu tham chieu toi input. Field ngoai schema khong duoc publish.
  return {
    schema: raw.schema, nodes, links,
    decor: { palette: raw.decor.palette, flowerCount: raw.decor.flowerCount }
  };
}

function gameplaySignature(level) {
  return JSON.stringify({
    nodes: level.nodes.map(n => [n.id, n.kind]),
    links: level.links.map(e => [e.from, e.to])
  });
}
function audit(raw) {
  let level;
  try { level = compile(raw); }
  catch (e) { return { ok: false, code: "schema", detail: e.message }; }
  const byId = new Map(level.nodes.map(n => [n.id, n]));
  const start = level.nodes.find(n => n.kind === "start").id;
  const out = new Map(level.nodes.map(n => [n.id, []]));
  for (const e of level.links) out.get(e.from).push(e.to);
  const keyOf = s => s.id + ":" + Number(s.key);
  const states = new Map();
  const parents = new Map();
  const forward = new Map(), reverse = new Map();
  const first = { id: start, key: false };
  const firstKey = keyOf(first);
  states.set(firstKey, first); parents.set(firstKey, null);
  const queue = [firstKey], winning = [];
  for (let head = 0; head < queue.length; head++) {
    const sk = queue[head], s = states.get(sk);
    forward.set(sk, []);
    if (byId.get(s.id).kind === "exit") {
      winning.push(sk); continue;
    }
    for (const id of out.get(s.id)) {
      const kind = byId.get(id).kind;
      if ((kind === "gate" || kind === "exit") && !s.key) continue;
      const next = { id, key: s.key || kind === "key" };
      const nk = keyOf(next);
      forward.get(sk).push(nk);
      if (!reverse.has(nk)) reverse.set(nk, []);
      reverse.get(nk).push(sk);
      if (!states.has(nk)) {
        states.set(nk, next); parents.set(nk, sk); queue.push(nk);
      }
    }
  }
  const canWin = new Set(winning), back = [...winning];
  for (let head = 0; head < back.length; head++)
    for (const prev of reverse.get(back[head]) || [])
      if (!canWin.has(prev)) { canWin.add(prev); back.push(prev); }
  const stranded = [...states.keys()].filter(k => !canWin.has(k)).sort(cmp);
  let witness = [];
  if (winning.length) {
    for (let at = winning[0]; at !== null; at = parents.get(at))
      witness.push(at);
    witness.reverse();
  }
  const steps = witness.length ? witness.length - 1 : null;
  const code = !winning.length ? "no-winning-route" :
    stranded.length ? "stranded-state" :
    steps > LIMIT ? "route-too-long" : "ok";
  return {
    ok: code === "ok", code, level, reachable: states.size,
    stranded, witness, steps,
    gameplay: gameplaySignature(level),
    canonical: JSON.stringify(level)
  };
}

function publish(seed, maxAttempts = 4, make = candidate) {
  need(uint(seed), "seed must be uint32");
  need(Number.isInteger(maxAttempts) &&
    maxAttempts >= 0 && maxAttempts <= 32, "attempt budget");
  need(typeof make === "function", "candidate factory");
  // Fallback cung phai qua dung ruleset, truoc khi co the publish.
  const fallback = audit(authored());
  need(fallback.ok, "invalid fallback");
  const failures = [];
  for (let attempt = 0; attempt < maxAttempts; attempt++) {
    let result;
    try { result = audit(make(seed, attempt)); }
    catch (e) { result = { ok: false, code: "candidate-error" }; }
    if (result.ok) return pack(result, "generated", attempt + 1);
    failures.push({ attempt, code: result.code });
  }
  return pack(fallback, "fallback", maxAttempts);

  function pack(result, mode, attemptsUsed) {
    return freeze({
      level: result.level,
      audit: {
        reachable: result.reachable, stranded: result.stranded,
        witness: result.witness, steps: result.steps
      },
      ticket: {
        generator: GEN, library: LIB, rng: RNG, rules: RULE,
        requestedSeed: seed, mode, attemptsUsed, failures,
        canonical: result.canonical
      }
    });
  }
}

let checks = 0;
function test(ok, label) {
  checks++;
  if (!ok) throw new Error("TEST FAIL " + label);
}
function throws(fn, label) {
  let did = false; try { fn(); } catch (_) { did = true; }
  test(did, label);
}
const base = authored(), before = JSON.stringify(base);
const good = audit(base);
test(good.ok, "manual valid");
test(good.reachable === 9, "nine reached states");
test(good.steps === 5, "manual five edges");
test(good.stranded.length === 0, "manual all reached can finish");
test(good.witness.join(" ") === "S:0 F:0 K:1 F:1 G:1 E:1", "witness");
test(JSON.stringify(base) === before, "audit input unchanged");
const reorder = copy(base);
reorder.nodes.reverse(); reorder.links.reverse();
test(audit(reorder).canonical === good.canonical, "canonical order");
const trap = copy(base);
trap.links = trap.links.filter(e => e.from !== "O");
const bad = audit(trap);
test(bad.code === "stranded-state", "witness is not enough");
test(bad.steps === 5 && bad.stranded.join(" ") === "O:0 O:1", "two traps");
const noKey = copy(base);
noKey.links = noKey.links.filter(e => e.to !== "K");
test(audit(noKey).code === "no-winning-route", "inaccessible key");
const duplicate = copy(base);
duplicate.nodes.push(copy(duplicate.nodes[0]));
test(audit(duplicate).code === "schema", "duplicate rejected");
const badEnd = copy(base);
badEnd.links.push(edge("S", "Z"));
test(audit(badEnd).code === "schema", "unknown endpoint");
const long = copy(base);
long.links = long.links.filter(e => !(e.from === "F" && e.to === "G"));
long.nodes.push(node("A", "path"), node("B", "path"), node("C", "path"));
long.links.push(edge("F", "A"), edge("A", "F"), edge("A", "B"),
  edge("B", "A"), edge("B", "C"), edge("C", "B"), edge("C", "G"));
test(audit(long).code === "route-too-long", "shortest witness budget");
const forced = publish(7, 2, () => copy(trap));
test(forced.ticket.mode === "fallback", "bounded failure falls back");
test(forced.ticket.attemptsUsed === 2 && forced.ticket.failures.length === 2,
  "attempt count exact");
test(forced.ticket.canonical === good.canonical, "authored fallback retained");
const zero = publish(7, 0);
test(zero.ticket.mode === "fallback" && zero.ticket.attemptsUsed === 0,
  "zero attempts");
const failure = publish(0, 1, () => { throw new Error("load failed"); });
test(failure.ticket.failures[0].code === "candidate-error", "factory refusal");
throws(() => publish(-1), "reject negative seed");
throws(() => publish(1.5), "reject fractional seed");
throws(() => publish(1, 33), "reject unbounded retries");
throws(() => makeRng(0).int(0), "reject random range");
throws(() => forced.level.nodes.push(node("Z", "path")), "published frozen");
const r0 = makeRng(0);
test(r0.next() === 1013904223 && r0.next() === 1196435762, "rng vector");
const survey = { generated: 0, fallback: 0, topologyCount: 0,
  rejected: 0, maxAttemptsUsed: 0 };
const signatures = new Set();
for (let seed = 0; seed < 256; seed++) {
  const p = publish(seed, 4), again = publish(seed, 4);
  const a = audit(p.level);
  test(a.ok, "published audit " + seed);
  test(JSON.stringify(p) === JSON.stringify(again), "replay " + seed);
  test(a.stranded.length === 0, "all reached states " + seed);
  test(a.reachable <= 2 * p.level.nodes.length, "finite states " + seed);
  test(p.ticket.attemptsUsed <= 4, "bounded attempts " + seed);
  test(a.steps >= 5 && a.steps <= 6, "toy distance " + seed);
  const c1 = audit(candidate(seed, 0, 0));
  const c2 = audit(candidate(seed, 0, 13));
  test(c1.gameplay === c2.gameplay, "independent decoration stream " + seed);
  test(p.ticket.canonical === JSON.stringify(compile(p.level)),
    "ticket includes actual layout " + seed);
  signatures.add(a.gameplay);
  survey[p.ticket.mode]++;
  survey.rejected += p.ticket.failures.length;
  survey.maxAttemptsUsed = Math.max(survey.maxAttemptsUsed, p.ticket.attemptsUsed);
}
survey.topologyCount = signatures.size;
console.log(JSON.stringify({
  checks,
  manual: { reachable: good.reachable, steps: good.steps, witness: good.witness },
  forced: { mode: forced.ticket.mode, attempts: forced.ticket.attemptsUsed },
  survey
}, null, 2));

```


## 9. Đọc kết quả: đạt cái gì, chưa đạt cái gì?

Chương trình in kết quả cố định sau với đúng mã và tập seed đã nêu:

```json
{
  "checks": 2072,
  "manual": {
    "reachable": 9,
    "steps": 5,
    "witness": [
      "S:0",
      "F:0",
      "K:1",
      "F:1",
      "G:1",
      "E:1"
    ]
  },
  "forced": {
    "mode": "fallback",
    "attempts": 2
  },
  "survey": {
    "generated": 256,
    "fallback": 0,
    "topologyCount": 4,
    "rejected": 120,
    "maxAttemptsUsed": 3
  }
}
```

### 9.1. Bản thủ công có chín trạng thái đã đến

Trước khi lấy thẻ, các trạng thái có thể đến là S:0, F:0 và O:0. Vào K lập tức có thẻ nên không xuất hiện K:0.

Sau khi lấy thẻ có K:1, F:1, S:1, G:1, O:1 và E:1. Tổng là chín. Trong bài này, thẻ chỉ có thể chuyển từ không sang có, nên trạng thái K:0 và trạng thái G:0 không hợp lệ theo chuyển tiếp.

Con số này giúp phát hiện validator vô tình duyệt hình học mà bỏ qua vật phẩm. Nhưng nó không phải số nhánh mà một người chơi sẽ khám phá trong một lượt.

### 9.2. 2.072 phép kiểm tra không phải 2.072 màn đã được chơi

Bộ kiểm tra gồm các khẳng định về schema, RNG, chuẩn hóa, hành vi fallback, tính bất biến dữ liệu và một vòng lặp trên 256 seed. Một seed có nhiều khẳng định. Không được đổi tên checks thành số playtest hoặc số người chơi.

Những kiểm tra đáng chú ý:

- Đảo thứ tự mảng phòng và cạnh không đổi canonical sau chuẩn hóa.
- Audit không sửa đối tượng đầu vào.
- Bản công bố bị đóng băng để ngăn sửa trực tiếp nhánh dữ liệu đã được nghiệm thu.
- Đầu vào seed âm, seed phân số hoặc ngân sách quá lớn bị từ chối.
- Factory ném lỗi không được coi là một ứng viên đạt.
- Màn có một tuyến thắng nhưng có nhánh cụt bị loại.
- Fallback dùng được ngay cả khi ngân sách ứng viên là 0.

Object.freeze bảo vệ đối tượng đang giữ trong tiến trình này. Nó không bảo vệ bản JSON đã gửi qua mạng hoặc bản clone mà một hệ thống khác tự ý sửa. Nơi nhận phải thẩm định dữ liệu và quyền sở hữu riêng.

### 9.3. 256 seed nhưng chỉ bốn topology

Kết quả 256 bản được nhận, 120 ứng viên bị loại và không chạm fallback chỉ là kết quả của **dải seed 0–255 trong phiên bản mẫu này**. Nó không chứng minh seed khác không fallback, không chứng minh xác suất độc lập và không chứng minh bộ sinh “không bao giờ lỗi”.

Tổng số ứng viên đã xét là 256 + 120 = 376. Trung bình mẫu là 376/256 = 1,46875 ứng viên cho một yêu cầu. Mọi yêu cầu trong mẫu này dùng nhiều nhất ba ứng viên, dù ngân sách cho phép bốn.

Bốn topology đến từ hai lựa chọn có ý nghĩa cấu trúc đã được chấp nhận:

- Có hoặc không có phòng nối X.
- Nhánh O gắn ở F hoặc ở G, với đường quay lại hợp lệ.

Đổi bảng màu, số cụm hoa hoặc biến thể phòng thẻ không tạo thêm topology theo chữ ký mà bài định nghĩa. Chữ ký đó cũng chưa đo đa dạng cơ chế hoặc đa dạng trải nghiệm. Nó còn chứa ID phòng, không phải một thuật toán chuẩn hóa đồ thị đẳng cấu. Trong mẫu, các ID S/F/K/G/E/O/X cố định nên việc đếm không bị phình ra do đổi tên; khi mở rộng generator phải xem lại giả định này.

Có thể định nghĩa một chữ ký mạnh hơn gồm khoảng cách giữa các quyết định, thứ tự cơ chế và loại tài nguyên phải quản lý. Khi đó số lớp có thể khác. Không nên chọn một chữ ký chỉ để làm con số đa dạng trông lớn.

### 9.4. Fallback đã được thử dù mẫu seed không chạm nó

Bài ép factory trả về nhánh cụt hai lần. Đầu ra phải là fallback, attempts = 2, danh sách failures có hai mục và canonical đúng bản thủ công.

Đó là kiểm thử fault injection có chủ đích. Nó không phải bằng chứng rằng hai seed ngẫu nhiên đã hỏng, cũng không phải dữ liệu phân bố tự nhiên của generator.

Nếu fallback thay đổi do thư viện hoặc luật mới, phải chạy lại kiểm tra của chính fallback. Giữ một tệp “safe.json” nhiều tháng không tự bảo đảm nó còn phù hợp với capsule, tài nguyên hoặc quy tắc hiện tại.

### 9.5. Ngưỡng bảy cạnh không chặn người chơi đi lòng vòng

Audit chỉ dùng tuyến thắng ngắn nhất để kiểm tra độ dài. Nó không tính đường dài nhất, không chặn chu trình và không tính thời gian thực.

Một người chơi có thể đi S–F–O–F–O nhiều lần. Validator vẫn đạt vì từ các trạng thái đó còn đường tiếp tục tới đích. Nếu yêu cầu thiết kế là “không thể đi vòng vô hạn”, phải đặt một hợp đồng khác; không được suy ra từ kết quả hiện tại.

Tương tự, mọi trạng thái đã đến có đường tới đích không có nghĩa mọi phòng khai báo đều đi tới được. Một vùng trang trí không thể tới sẽ không xuất hiện trong tập R. Nếu tất cả phòng gameplay bắt buộc phải tới được, cần thêm phép kiểm tra phòng bắt buộc và giải thích thế nào là một phòng gameplay.

## 10. Từ đồ thị đạt sang một màn thật trong engine

### 10.1. Bộ chuyển đổi không được tự làm mất hợp đồng

Đồ thị nhận được có thể được chuyển thành scene chứa phòng mẫu và kết nối. Những việc còn phải quyết định:

1. Mỗi vai trò/variant ánh xạ tới tài nguyên nào.
2. Cổng ra của phòng trước khớp cổng vào của phòng sau bằng hệ tọa độ nào.
3. Collider, vùng tương tác và điểm spawn có cùng đơn vị hay không.
4. Trang trí có thay đổi navigation hoặc che thông tin bắt buộc không.
5. Khi nào hệ thống xác nhận tài nguyên và collision thực sự sẵn sàng.

Đừng đặt tên variant là key-north rồi suy ra việc quay scene 90 độ luôn đúng. Quay hoặc phản chiếu có thể đổi hướng chữ, camera, collider, cổng một chiều và khoảng trống. Hợp đồng của biến thể phải nêu các phép biến đổi được phép; adapter không đoán theo tên.

### 10.2. Bốn ranh giới kiểm tra khác nhau

| Ranh giới | Điều có thể kết luận | Điều không được suy ra |
|---|---|---|
| Schema | ID, kiểu, giới hạn kích thước đúng | Có thể chơi |
| Đồ thị trạng thái | Có tuyến tiếp tục theo luật trừu tượng | Nhân vật đi lọt cửa |
| Engine | Collider, navigation, tương tác hoạt động ở cấu hình kiểm tra | Mọi người chơi hiểu màn |
| Chơi thử | Hành vi quan sát được trong nhiệm vụ và mẫu đã mô tả | Mọi seed và mọi nhóm người đều giống vậy |

Ví dụ một cửa có lối rộng 0,9 đơn vị nhưng capsule và khoảng đệm yêu cầu 1,0 đơn vị vẫn là lỗi engine/layout, dù cạnh đồ thị tồn tại. Không sửa lỗi này bằng cách xóa edge trong báo cáo rồi tiếp tục hiển thị cánh cửa như thể đi qua được; dữ liệu, collision và trình bày cần cùng mô tả một màn.

### 10.3. Readiness là trạng thái của adapter, không phải lời khai của ứng viên

Một cấu trúc JSON có thể ghi ready: true, nhưng điều đó không làm asset tải xong. Tín hiệu readiness phải đến từ hệ thống chịu trách nhiệm tạo tài nguyên.

Một giao thức tối thiểu có thể gồm:

- Tạo job có ID hoặc generation mới.
- Sinh và audit dữ liệu trong vùng riêng.
- Nạp/khởi tạo một scene chưa cho người chơi vào.
- Đợi tín hiệu sẵn sàng đúng job.
- Kiểm tra lại job vẫn là yêu cầu hiện tại.
- Hoán đổi scene hoạt động tại một điểm đồng bộ được định nghĩa.
- Hủy scene tạm và callback cũ khi job bị thay thế hoặc bị hủy.

Nếu job A hoàn tất sau khi người chơi đã yêu cầu job B, A không được tự trở thành màn hiện tại. ID của job không phải ID của phòng; đó là hai miền định danh khác nhau.

Godot TileMapLayer có cơ chế gom cập nhật và xử lý vào cuối frame; tài liệu cũng nêu scene tiles có thời điểm khởi tạo liên quan. Bởi vậy, vừa gọi API ghi ô không tự có nghĩa mọi hệ thống phụ thuộc đã phản ánh thay đổi trong cùng dòng lệnh. Kiểm tra đúng hợp đồng phiên bản engine và tín hiệu mà adapter thực sự cần. [Godot TileMapLayer](https://docs.godotengine.org/en/stable/classes/class_tilemaplayer.html)

### 10.4. Ngân sách hữu hạn không tự là deadline thời gian thực

Mã đặt tối đa 32 lần gọi factory, mỗi graph có tối đa 12 phòng và 40 cạnh. Trong không gian một bit thẻ, số trạng thái vị trí có thể là tối đa 24. Các ràng buộc này giúp giữ bài thực hành nhỏ.

Nhưng nếu một factory tùy ý không bao giờ trả về, một vòng for hữu hạn bên ngoài không thể ngắt nó. Ví dụ không cung cấp worker thread, preemption, tải asset có timeout hoặc đo thời gian CPU. Trong runtime thật, đặt ngân sách thời gian và cơ chế hủy ở hệ thống có khả năng thực thi chúng.

Tương tự, fallback không có nghĩa là miễn phí. Nó vẫn cần tải tài nguyên, có thể thiếu asset hoặc bị adapter từ chối. Nhánh lỗi cuối cùng phải đưa về trạng thái có thể khôi phục, không để người chơi điều khiển một thế giới tạo dở.

### 10.5. Bản lưu và bản nhiều người chơi

Một save có thể giữ:

- Ticket của màn và canonical thực tế.
- Trạng thái động thuộc màn đó: thẻ, cửa, vật phẩm, checkpoint.
- Phiên bản luật và chính sách migration.

Tải lại topology mới từ cùng seed rồi gắn trạng thái cũ vào có thể đặt thẻ hoặc checkpoint sai chỗ nếu generator đã đổi. Phải xác định rõ tái dựng từ manifest tương thích hay nạp bố cục đã lưu.

Trong phiên nhiều người, bên có thẩm quyền nên xác nhận manifest thực tế và trạng thái gameplay. Hai máy tự lựa chọn một fallback khác nhau sẽ không được hòa giải chỉ bằng việc so sánh seed. Bài này không triển khai xác thực mạng, chữ ký nội dung hoặc đồng thuận.

## 11. Đánh giá lợi ích: không dùng một điểm tổng để che vấn đề

### 11.1. Các câu hỏi cần trả lời riêng

- **Đúng luật:** Tỷ lệ ứng viên vượt validator? Lỗi nào thường gặp?
- **Chi phí tạo:** Có bao nhiêu lần thử, thời gian thực và đỉnh bộ nhớ trong bản đo?
- **Đa dạng:** Có bao nhiêu cấu trúc quyết định khác nhau theo định nghĩa đã chọn?
- **Kiểm soát:** Đổi một tham số có tạo ra thay đổi dễ dự đoán và hữu ích không?
- **Trải nghiệm:** Người chơi có nhận ra lựa chọn, có bị mất hướng hoặc cần hỗ trợ không?
- **Sản xuất:** Khi thư viện đổi, mất bao nhiêu công để kiểm tra lại và sửa các seed lỗi?

Một generator có thể có tỷ lệ nhận cao nhưng chỉ tạo bốn kiểu. Một generator có thể rất đa dạng nhưng khiến tác giả khó khóa một cảnh bắt buộc. Không có một chỉ số duy nhất giải quyết cả hai.

### 11.2. Bộ seed hồi quy và bộ seed khảo sát không cùng vai trò

**Bộ hồi quy** giữ các ca đã từng hỏng: thẻ không thể lấy, nhánh cụt, phòng nối làm tuyến quá dài, bản dự phòng không còn đạt. Nó cần ổn định để biết thay đổi mới có làm lỗi quay lại.

**Bộ khảo sát** dùng để quan sát phân bố đầu ra, có thể gồm seed liên tiếp, seed được chọn trước hoặc các lát cắt cấu hình. Phải mô tả cách chọn; không chỉ đưa những ảnh đẹp nhất.

**Bộ kiểm tra biên** bao gồm ngân sách bằng 0, seed nhỏ nhất/lớn nhất được hỗ trợ, thư viện thiếu mảnh, schema lỗi và adapter từ chối.

Không dùng cùng tập ảnh đã chọn đẹp làm bằng chứng khách quan rằng mọi đầu ra đều đẹp. Không bỏ các lượt fallback khỏi báo cáo chi phí chỉ vì chúng không phải generated.

### 11.3. Kế hoạch quan sát chơi thử không cần biến thành một cam kết đã làm

Có thể cho người chơi tự nguyện thử ba bản: bản thủ công, một biến thể không X và một biến thể có X. Nhiệm vụ là mở cổng rồi tìm lối ra; không nói trước rằng K ở phòng nào.

Ghi các hành vi liên quan như:

- Chạm F lần đầu rồi chọn nhánh nào.
- Thử vào G khi chưa có thẻ.
- Sau khi có thẻ, có nhận ra ý nghĩa của G không.
- Có hiểu O là tùy chọn và tìm được đường trở lại không.
- Có cần đọc chữ, màu hoặc âm thanh mà cài đặt của họ không cung cấp không.

Nêu quyền dừng, tránh thu dữ liệu cá nhân không cần thiết và tách quan sát khỏi suy đoán. Nếu ai đó quay lại S, chưa thể kết luận họ “không hiểu”; có thể họ đang khám phá hoặc muốn kiểm tra một giả thuyết.

Bài này chỉ đề xuất kế hoạch. Không có người tham gia thực, thời gian hoàn thành thực hoặc dữ liệu đánh giá trải nghiệm nào được thu.

### 11.4. So sánh chi phí bằng một giả định công khai

Giả sử nhóm ước lượng:

- Dựng và kiểm tra cơ bản một màn thủ công: 3 giờ.
- Xây generator, thư viện và validator ban đầu: 18 giờ.
- Duyệt, sửa và kiểm tra cơ bản mỗi đầu ra nhận: 0,5 giờ.

Đây chỉ là số giả định để lập kế hoạch, không phải benchmark hoặc dự báo cho mọi nhóm.

Nếu cần n màn, mô hình chi phí đơn giản là:

- Thủ công: 3n giờ.
- Dùng generator: 18 + 0,5n giờ.

Theo mô hình này, hai vế bằng nhau tại n = 7,2. Với số màn nguyên, từ tám màn trở lên vế generator nhỏ hơn. Tuy nhiên, mô hình bỏ qua thay đổi công cụ, asset, ngoại lệ, kiểm tra nhiều cấu hình và chi phí bảo trì. Nó không chứng minh rằng dự án tám màn nên dùng PCG.

Một quyết định thực dụng hơn là thử một phạm vi hẹp, ghi công việc thực tế và thay số giả định bằng số đo của nhóm. Nếu mục tiêu là sáu màn có khoảnh khắc riêng biệt, giữ thủ công có thể hợp lý dù công thức trên gợi ý tiết kiệm khi n lớn.

## 12. Lỗi thường gặp và cách sửa

| Dấu hiệu | Nguyên nhân có thể có | Hướng kiểm tra hoặc sửa |
|---|---|---|
| Có đường tới đích nhưng người chơi vẫn bị kẹt | Chỉ kiểm tra trạng thái bắt đầu hoặc bỏ qua vật phẩm | Duyệt không gian trạng thái và kiểm tra tập trạng thái có đường tiếp tục |
| Phòng riêng lẻ đạt nhưng ghép màn lỗi | Hợp đồng cổng không mô tả đường trở lại hoặc trạng thái | Thêm điều kiện sử dụng mảnh và kiểm tra toàn màn |
| Seed cũ cho bản khác sau khi đổi màu | Dùng chung luồng RNG cho trang trí và topology | Tách luồng có phiên bản; lưu bố cục thực tế |
| Mọi seed trông khác mà chơi giống nhau | Chỉ thay trang trí | Đo chữ ký cấu trúc và quyết định, không chỉ hash tài nguyên |
| Một lần sinh treo rất lâu | Thử vô hạn hoặc factory không có cơ chế hủy | Ngân sách số lần thử, giới hạn bài toán và deadline ở runtime phù hợp |
| Fallback vẫn không chơi được | Dự phòng không qua luật hiện tại hoặc thiếu asset | Audit cùng luật và kiểm tra readiness của chính fallback |
| Đồ thị đạt nhưng cửa thật đi không lọt | Dữ liệu trừu tượng bỏ kích thước/collision | Kiểm tra blockout bằng controller/collider thật |
| Bản được audit rồi vẫn đổi | Hệ thống khác giữ tham chiếu và sửa dữ liệu | Chuẩn hóa sang snapshot riêng; quản lý revision/ownership |
| Lỗi không tái hiện được | Chỉ lưu seed, không lưu thư viện/luật/bố cục | Lưu ticket đầy đủ và dữ liệu đầu ra chuẩn hóa |
| Điểm chất lượng cao che một lỗi chặn tiến trình | Gộp luật cứng vào điểm mềm | Loại lỗi cứng trước khi xếp hạng các bản còn lại |
| Máy khách nhìn hai màn khác nhau | Tự sinh/fallback độc lập theo trạng thái khác | Đồng bộ manifest thực tế từ bên có thẩm quyền |
| Một bản rất đẹp được dùng để quảng bá chất lượng generator | Chỉ xem đầu ra đã chọn | Báo cáo cả tập khảo sát và ca từ chối |
| Tỷ lệ nhận cao nhưng generator không giúp tiết kiệm | Chi phí thư viện và duyệt bản bị bỏ quên | Ghi thời gian sản xuất thực, không chỉ thời gian chạy thuật toán |
| Màn bị mất vật phẩm khi tải save | Ghép state cũ vào topology mới từ seed cũ | Kiểm tra phiên bản và nạp/migrate một snapshot nhất quán |
| Người chơi khó đọc dấu hiệu sau khi biến thể | Thay màu/đặt đồ chạm tới lớp thông tin | Khóa vùng bảo vệ, dùng tín hiệu dư thừa và kiểm tra bản chạy |

Đọc bảng như danh sách giả thuyết, không như chẩn đoán tự động. Ví dụ việc seed đổi không phải lúc nào cũng là lỗi nếu bản phát hành đã công khai thay generator; lỗi là hứa tái hiện mà không xác định hợp đồng tương thích.

## 13. Bài thực hành

Mỗi bài dưới đây độc lập. Dùng đúng mô hình thẻ tồn tại vĩnh viễn, nhận tự động khi vào K; G và E cần thẻ; E kết thúc lượt. Không có cơ chế restart ngầm để giải thích một điểm cụt.

### Bài 1. Chứng kiến và mắc kẹt

Dùng sáu phòng S, F, K, G, E, O. Các cạnh là S↔F, F↔K, F↔G, F↔O và G→E.

1. Liệt kê số trạng thái đã đến, số cạnh của tuyến thắng ngắn nhất và một tuyến chứng kiến.
2. Xóa duy nhất O→F. Có còn tuyến thắng không? Có bao nhiêu trạng thái mắc kẹt, tên gì?
3. Thêm lại O→F. Tiêu chí “mọi trạng thái đã đến còn có đường tới đích” có cấm người chơi đi vòng vô hạn không?

Yêu cầu: trả lời cả điều mà kết quả chứng minh và điều nó không chứng minh.

### Bài 2. Một phòng nối, hai trạng thái mới

Bắt đầu lại từ bản sáu phòng hợp lệ của bài 1. Xóa cả F→G và G→F. Thêm phòng X loại path với các cạnh F↔X và X↔G. Không đổi O.

1. Số trạng thái đã đến và độ dài tuyến thắng ngắn nhất đổi thành bao nhiêu?
2. Màn có đạt LIMIT = 7 không?
3. Nếu tài nguyên phòng X có collider chặn kín cửa, audit hiện tại có phát hiện không? Cần thêm bằng chứng gì trước khi cho chơi?

Không dùng thời gian đi bộ ước lượng để thay số cạnh của BFS.

### Bài 3. Ngân sách và dự phòng

Gọi publish(42, budget, factory), trong đó factory ghi chỉ số attempt vào một mảng. Nó trả bản có O một chiều từ F ở attempt 0 và 1, rồi trả bản thủ công hợp lệ ở attempt 2.

1. Với budget = 3: mode, attemptsUsed và số mục failures là gì?
2. Với budget = 2: kết quả là gì và factory đã được gọi với những attempt nào?
3. Với budget = 0: factory có được gọi không?
4. Một factory mắc vòng lặp vô hạn có được bảo đảm dừng bởi budget không?

Yêu cầu ghi rõ seed yêu cầu vẫn là 42 cả khi mode là fallback, nhưng dữ liệu thực tế là bản dự phòng.

### Bài 4. Trang trí không được làm đổi đường đi

Chạy candidate(42, 0, 0) và candidate(42, 0, 13), rồi compile và so sánh gameplaySignature.

1. Chữ ký gameplay có bằng nhau không?
2. Palette và flowerCount của hai ứng viên là gì với đúng mã đã cho?
3. Nếu sau này cho flowerCount tạo collider trong lối đi, còn được loại field này khỏi tiêu chí kiểm tra gameplay không?
4. Nếu cùng seed nhưng thay phiên bản thư viện, có được chỉ dựa vào seed để khẳng định cùng bố cục không?

Không suy ra rằng mọi lần rút trang trí khác nhau đều bắt buộc cho canonical khác nhau; các lựa chọn hữu hạn có thể trùng.

### Bài 5. Đọc một báo cáo generator

Với đúng báo cáo 256 yêu cầu trong mục 9:

- generated = 256.
- fallback = 0.
- rejected = 120.
- topologyCount = 4.
- maxAttemptsUsed = 3.
- Ngân sách cho phép là bốn ứng viên mỗi yêu cầu.

Tính:

1. Tổng ứng viên đã xét.
2. Trung bình ứng viên cho mỗi yêu cầu.
3. Tỷ lệ nhận trên tổng ứng viên trong **mẫu này**, làm tròn hai chữ số phần trăm.
4. Số topology khác nhau có chứng minh 256 trải nghiệm khác nhau không?
5. Không có fallback trong mẫu có cho phép xóa nhánh fallback không?

Nêu một phép kiểm tra fault injection cần giữ lại.

### Bài 6. Không công bố một job đã cũ

Một adapter có các sự kiện sau:

| Mốc | Sự kiện | Yêu cầu hiện tại |
|---|---|---|
| a | A bắt đầu; dữ liệu chưa sẵn sàng | A |
| b | B bắt đầu và thay A | B |
| c | A có graph đạt, asset và collider sẵn sàng | B |
| d | B có graph đạt, asset sẵn sàng, collider chưa sẵn sàng | B |
| e | B có graph đạt, asset và collider sẵn sàng | B |

Không job nào bị hủy riêng sau khi trở thành current; ruleset khớp ở mọi mốc. Mỗi job chỉ được công bố một lần.

1. Tại những mốc nào adapter được công bố màn?
2. Mốc c phải xử lý tài nguyên của A ra sao về mặt trách nhiệm?
3. Có được lấy ready: true từ dữ liệu phòng để bỏ qua collider readiness không?
4. Sau khi công bố B, hồ sơ tái hiện cần giữ seed nào và canonical của ai?

Viết điều kiện công bố tối thiểu bằng lời hoặc pseudocode. Không cần viết API engine giả rồi khẳng định nó đã chạy.

<details>
<summary>Đáp án gợi ý và cách tự đối chiếu</summary>

**Bài 1**

Bản gốc có chín trạng thái đã đến và tuyến thắng ngắn nhất năm cạnh: S:0→F:0→K:1→F:1→G:1→E:1. Khi xóa O→F, tuyến này vẫn tồn tại nhưng O:0 và O:1 không còn đường tới E. Có hai trạng thái mắc kẹt.

Thêm lại O→F loại hai điểm cụt này. Nó không cấm chuỗi thao tác đi vòng vô hạn: từ mỗi trạng thái vẫn có một cách đi tới đích, nhưng người chơi không bị ép luôn chọn cách đó. Bằng chứng không bao gồm camera, collision thật hoặc sự hiểu biết của người chơi.

**Bài 2**

Có 11 trạng thái đã đến: X:0 và X:1 là hai trạng thái mới so với bản gốc. Tuyến ngắn nhất là S→F→K→F→X→G→E, sáu cạnh. Nó đạt ngưỡng bảy.

Collider chặn cửa không xuất hiện trong dữ liệu đồ thị, nên audit này không phát hiện. Cần adapter đúng hợp đồng hình học, controller/collision thực trong blockout, điểm spawn và readiness hợp lệ. Kết quả engine vẫn phải ghi cấu hình và phạm vi đã kiểm tra, không biến thành chứng nhận cho mọi cấu hình.

**Bài 3**

Với budget = 3, factory được gọi lần lượt 0, 1, 2; generated, attemptsUsed = 3, failures.length = 2. Với budget = 2, factory chỉ được gọi 0, 1; mode = fallback, attemptsUsed = 2 và có hai lý do loại. Với budget = 0, factory không được gọi; audit bản dự phòng vẫn được thực hiện trước khi pack.

requestedSeed vẫn là 42; canonical phải là dữ liệu thực tế. Ngân sách đếm số lần gọi không thể ngắt một hàm đồng bộ không trả về. Muốn có deadline thời gian cần runtime hỗ trợ hủy hoặc cô lập công việc, không chỉ một biến đếm.

**Bài 4**

Hai chữ ký gameplay bằng nhau. Với đúng phiên bản mã, ứng viên không rút thêm có palette = 1, flowerCount = 5; rút thêm 13 lần có palette = 2, flowerCount = 2. Cả hai chọn variant key-south, minh họa rằng không phải trường trình bày nào cũng buộc thay đổi.

Nếu số hoa tạo collider, nó đã tác động gameplay/không gian. Phải kiểm tra footprint hoặc khóa vùng đặt hoa; không được tiếp tục coi đó là trang trí vô hại bằng định nghĩa cũ. Seed cũng không đủ khi thư viện thay đổi; cần phiên bản và đầu ra thực tế.

**Bài 5**

Tổng ứng viên = 376. Trung bình = 1,46875 ứng viên/yêu cầu. Tỷ lệ nhận theo ứng viên = 256/376 ≈ 68,09%. Đây là tỷ lệ thực nghiệm của tập đã nêu, không phải xác suất độc lập hay bảo đảm cho mọi seed.

Bốn topology không chứng minh 256 trải nghiệm khác nhau; ngay cả bốn topology cũng không tự chứng minh bốn cảm nhận khác nhau. Giữ phép thử factory luôn trả bản cụt: hết hai lượt phải dùng fallback; thêm ca ngân sách 0 và ca fallback sai phải bị từ chối. Không xóa đường dự phòng vì một mẫu chưa chạm nó.

**Bài 6**

Chỉ mốc e đủ điều kiện. Mốc c là callback cũ; A không được thay B. Adapter phải hủy hoặc giải phóng scene tạm và các đăng ký thuộc A theo hợp đồng ownership, không xóa tài nguyên dùng chung mà B còn dùng.

Điều kiện tối thiểu gồm: job là current, chưa công bố, chưa hủy, phiên bản/ruleset phù hợp, graph đạt và các readiness do adapter xác nhận đều đạt. Dữ liệu phòng không được tự cấp readiness cho collider.

Hồ sơ giữ seed và ticket của yêu cầu B, canonical của **bản B thực tế đã mount**; nếu B dùng fallback thì giữ mode đó. Công bố thành công trong mô hình job chưa chứng minh việc chuyển scene của engine là nguyên tử; cần kiểm tra riêng và có đường xử lý adapter từ chối.

</details>

## 14. Câu hỏi tự kiểm tra

Trước khi đưa một bộ sinh vào vòng thử nội bộ, tự trả lời:

1. Một màn thủ công dùng script kiểm lỗi khác một bộ sinh nội dung ở điểm nào?
2. Nếu mỗi seed đổi màu nhưng bốn loại đường đi giữ nguyên, nên nói chính xác độ đa dạng ra sao?
3. Vì sao F:0 và F:1 phải tách, dù chúng cùng một phòng?
4. Một tuyến chứng kiến có bỏ sót nhánh cụt O như thế nào?
5. Nếu luật có thẻ tiêu thụ, công tắc reset hoặc nhiều kết thúc, phần nào của trạng thái và validator phải đổi?
6. Vì sao tăng số lượt thử không sửa được thư viện mảnh thiếu hợp đồng trở lại?
7. Chỉ khóa seed mà không khóa phiên bản có thể làm replay sai ở đâu?
8. Những bằng chứng nào còn thiếu sau khi chương trình in toàn bộ checks đạt?

<details>
<summary>Đáp án gợi ý cho tám câu hỏi tự kiểm tra</summary>

**1.** Script kiểm lỗi chỉ nhận cấu trúc mà tác giả đã chọn và đưa ra chẩn đoán; bộ sinh tự lựa chọn hoặc lắp cấu trúc trong miền khả năng đã định. Cả hai có thể hữu ích trong cùng quy trình, nhưng tự động hóa kiểm tra không đồng nghĩa tự động hóa quyết định thiết kế.

**2.** Theo chữ ký topology của bài, chỉ có bốn cấu trúc đã được nhận trong mẫu; đổi màu là biến thể trình bày. Chưa có bằng chứng về bốn hay 256 trải nghiệm khác nhau, vì chữ ký đồ thị không đo cách người chơi cảm nhận và những cấu hình khác chưa được khảo sát.

**3.** Từ F:0 người chơi chưa thể vào G, còn từ F:1 có thể vào G rồi E. Gộp hai trạng thái sẽ làm mất điều kiện vật phẩm và có thể chấp nhận nhầm một tuyến không thực hiện được.

**4.** Tuyến chứng kiến chỉ giữ một chuỗi bước tới E, nên có thể không ghé O. Phải duyệt mọi trạng thái đã đến và duyệt ngược từ trạng thái thắng để phát hiện O:0/O:1 không còn đường tiếp tục; không thể suy tính chất đó từ riêng tuyến chính.

**5.** Trạng thái phải chứa mọi dữ kiện làm thay đổi bước đi tương lai, như số thẻ còn lại, cờ công tắc và kết thúc đã đạt. Hàm chuyển phải cập nhật chúng đúng thứ tự; tập thắng và phép duyệt ngược phải dùng luật kết thúc mới. Không tiếp tục tuyên bố bảo đảm từ mô hình một bit thẻ cũ.

**6.** Thử thêm chỉ cho generator cơ hội chọn lại trong cùng miền đầu vào. Nếu mọi mảnh được phép gắn đều thiếu đường trở lại thì không số lượt thử nào tạo ra hợp đồng còn thiếu; phải sửa thư viện, điều kiện lắp hoặc cơ chế phục hồi rồi audit lại.

**7.** Cùng seed có thể đi qua thuật toán RNG, thứ tự rút, thư viện, cấu hình hoặc luật nhận khác sau cập nhật. Ticket cần ghi các phiên bản cùng canonical của bản thực tế; khi phải dùng fallback thì canonical phải mô tả fallback đó, không mô tả một ứng viên đã loại.

**8.** Còn thiếu việc dựng đúng tài nguyên, collider và camera trong engine; readiness, hủy job cũ, input, chữ và tín hiệu tiếp cận cần được kiểm tra ở bản chạy. Cũng chưa có dữ liệu người chơi tự nguyện, thời gian thật hoặc bằng chứng hiểu màn. Các khẳng định JavaScript chỉ hỗ trợ mô hình đồ thị và phạm vi dữ liệu đã khai báo.

</details>

## 15. Checklist nghiệm thu

Một gói bàn giao tốt cho nguyên mẫu không chỉ là một tệp sinh map. Đánh dấu từng tiêu chí bằng báo cáo hoặc đầu ra có thể đối chiếu:

- [ ] Lưu bản thủ công chuẩn, vai trò phòng và lý do khóa từng quyết định; ghi riêng trường được biến đổi và trường chỉ trình bày.
- [ ] Chạy schema với ID trùng, cạnh không tồn tại và vượt giới hạn; từng đầu vào phải bị từ chối trước khi công bố.
- [ ] Tái hiện bản chuẩn: chín trạng thái đã đến, tuyến ngắn nhất năm cạnh và danh sách mắc kẹt rỗng theo đúng luật thẻ.
- [ ] Xóa O→F để ép lỗi: vẫn có tuyến thắng nhưng O:0/O:1 bị báo mắc kẹt; thêm lại cạnh phải loại bỏ hai lỗi đó.
- [ ] Giữ ca thẻ không thể tới và ca tuyến vượt bảy cạnh trong bộ hồi quy; chúng không được lọt qua chỉ vì có nhiều trang trí.
- [ ] Kiểm tra ngân sách 0, factory ném lỗi và factory luôn trả bản cụt; đường fallback phải hữu hạn và được audit theo cùng ruleset.
- [ ] Thêm 13 lượt rút trang trí mà chữ ký gameplay vẫn giữ nguyên; nếu trang trí bắt đầu tạo collider thì cập nhật hợp đồng và kiểm tra footprint.
- [ ] Đối chiếu ticket với seed yêu cầu, generator, thư viện, RNG, ruleset, số lần thử, lý do loại và canonical của đúng bản được nhận hoặc fallback.
- [ ] Đảo thứ tự dữ liệu để kiểm tra chuẩn hóa, xác nhận audit không sửa input và bản công bố không giữ tham chiếu mutable của factory.
- [ ] Báo cáo cả bản được nhận, ứng viên bị loại và fallback trong tập khảo sát; nêu chữ ký đa dạng và không gọi bốn topology là 256 trải nghiệm.
- [ ] Adapter chỉ mount job hiện tại sau readiness thực của asset/collider; có ownership và đường hủy tài nguyên tạm, không tin cờ ready do ứng viên tự khai.
- [ ] Ghi rõ phiên bản luật, bộ seed/ca biên/fault injection, các kiểm tra engine còn thiếu và kế hoạch quan sát tự nguyện; tách số đo thật khỏi thiết kế ước lượng.

**Giới hạn của bài thực hành:** mọi phép chạy được báo trong bài là kiểm tra thuần JavaScript trên dữ liệu tổng hợp. Không có tạo scene, bake navigation, phép đo GPU/CPU thực tế, rendering Mermaid, đánh giá chữ/camera, thử input thiết bị hoặc người tham gia thực. Khả năng kết thúc được chứng minh chỉ trong mô hình đồ thị, một bit thẻ và luật chuyển tiếp đã khai báo.

Điểm kết thúc hợp lý của bài không phải “tạo vô hạn màn”. Đó là một quy trình mà tác giả biết mình đang cho thuật toán chọn gì, có thể từ chối đầu ra không phù hợp và có đủ dữ kiện để tái hiện vấn đề.

## 16. Tài liệu tham khảo

Các liên kết được đối chiếu khi biên soạn. Chọn phiên bản engine/API khớp dự án; các đường stable và đặc tả sống có thể thay đổi. Sơ đồ nhà kính, ngưỡng tuyến chứng kiến bảy cạnh, mã JavaScript, số liệu khảo sát và bài tập là mô hình học tập tự xây dựng, không phải kết quả được các nguồn dưới đây chứng nhận.

1. [Togelius, Shaker và Nelson — Introduction, PCG Book](https://www.pcgbook.com/chapter01.pdf): thuật ngữ và cách đặt vấn đề sinh nội dung trò chơi.
2. [Shaker, Liapis và cộng sự — Constructive Generation Methods for Dungeons and Levels](https://www.antoniosliapis.com/articles/pcgbook_dungeons.php): biểu diễn, kỹ thuật dựng cấu trúc và giới hạn kiểm soát.
3. [Liapis, Smith và Shaker — Mixed-initiative content creation](https://www.pcgbook.com/chapter11.pdf): phân biệt công cụ tự động với quá trình con người–máy cùng tham gia sáng tạo.
4. [Godot — RandomNumberGenerator](https://docs.godotengine.org/en/stable/classes/class_randomnumbergenerator.html): seed, state và cảnh báo về thuật toán triển khai.
5. [Godot — TileMapLayer](https://docs.godotengine.org/en/stable/classes/class_tilemaplayer.html): ranh giới dữ liệu ô và các cập nhật trong engine; không phải validator cho đồ thị của bài.
6. [ECMA-262 — Math.random](https://tc39.es/ecma262/multipage/numbers-and-dates.html#sec-math.random): hợp đồng ngẫu nhiên của ngôn ngữ, không phải API replay tùy seed.

