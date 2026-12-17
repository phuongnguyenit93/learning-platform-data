# Kết hợp session replay, heatmap và nghiên cứu có bảo vệ quyền riêng tư

> **Trọng tâm bài học:** Kết hợp số liệu tổng hợp, heatmap, replay và nghiên cứu trực tiếp để kiểm tra một giả thuyết sản phẩm, thay vì dùng một bản ghi nổi bật để suy ra nguyên nhân. **Nguyên tắc cốt lõi:** Chỉ quan sát trong phạm vi đã được giải thích và người tham gia cho phép; luôn kiểm tra mẫu số, chất lượng phép đo và giả thuyết cạnh tranh trước khi quyết định thay đổi.

## Mục tiêu học tập

- Phân biệt câu hỏi mà heatmap, session replay, thử khả dụng và thử nghiệm tác động có thể trả lời.
- Tính các tỷ lệ hiển thị, nhấp và hoàn tất với đúng đơn vị, mẫu số và phạm vi tham gia.
- Thiết kế kế hoạch lấy mẫu, giảm dữ liệu từ nguồn, phân quyền và dừng thu có thể kiểm chứng.
- Đối chiếu nhiều nguồn bằng chứng để tách quan sát, diễn giải và kết luận nhân quả.
- Soạn bản ghi quyết định cùng tiêu chí nghiệm thu, chỉ số bảo vệ và cách xử lý dữ liệu ngoài phạm vi.

Một nhóm sản phẩm thấy tỷ lệ hoàn tất bước khởi tạo giảm. Heatmap có nhiều lượt nhấp vào ảnh xem trước, session replay cho thấy một số người dừng ở giữa trang, còn một buổi thử khả dụng phát hiện người tham gia không hiểu nút “Tiếp tục” sẽ làm gì. Ba nguồn thông tin này có thể bổ sung cho nhau, nhưng cũng có thể tạo ra một câu chuyện sai nếu nhóm bỏ qua mẫu quan sát, lỗi ghi nhận và quyền riêng tư.

Trong quản lý sản phẩm, mục tiêu không phải là xem người dùng làm mọi việc. Mục tiêu là thu thập lượng bằng chứng vừa đủ để xác định trở ngại, kiểm chứng một giả thuyết và chọn thay đổi có giá trị. Bài học sử dụng các tình huống giả định, dữ liệu học tập và việc tham gia tự nguyện, được giải thích rõ. Không có tình huống nào yêu cầu theo dõi ngầm hoặc thu nội dung riêng tư.

## 1. Ba phương pháp trả lời ba loại câu hỏi

### Session replay: quan sát trình tự tương tác được ghi nhận

Session replay là bản phát lại một phần tương tác trong phiên sử dụng. Tùy cách triển khai, công cụ có thể tái dựng giao diện từ cấu trúc trang và các thay đổi của nó, ghi các sự kiện tương tác, hoặc dùng cơ chế ghi hình khác. Vì vậy, không được mặc định rằng replay chỉ là video, cũng không được cho rằng “không quay video” đồng nghĩa với không thu nội dung nhạy cảm.

Replay có thể giúp nhóm thấy:

- Người dùng đi qua những trạng thái giao diện nào trước khi dừng.
- Một nút đã xuất hiện nhưng không phản hồi rõ ràng sau thao tác hay chưa.
- Có sự lặp lại thao tác, quay lại bước trước hoặc cuộn tìm thành phần nào không.
- Lỗi bố cục có xuất hiện trong một tổ hợp kích thước màn hình và phiên bản cụ thể không.

Replay không tự cho biết ý định, cảm xúc hoặc lý do thực sự. Nhiều lần nhấp có thể do giao diện chậm, trạng thái chưa rõ, thiết bị đầu vào hoặc hành vi thử nghiệm của người dùng. Không gắn nhãn một người là “bực bội” chỉ vì công cụ đánh dấu một chuỗi nhấp nhanh.

### Heatmap: nhìn phân bố tương tác trong một tập quan sát

Heatmap là cách biểu diễn mật độ hoặc tỷ lệ của một đại lượng theo vị trí hoặc thành phần giao diện. Những dạng thường gặp gồm:

| Dạng | Đại lượng có thể thể hiện | Điều không nên suy ra |
|---|---|---|
| Bản đồ nhấp/chạm | Số lượt hoặc tỷ lệ phiên có thao tác tại một vùng | Vùng nóng chắc chắn mang lại giá trị |
| Bản đồ cuộn | Tỷ lệ phiên đạt tới một độ sâu hoặc thấy một thành phần | Người dùng đã đọc và hiểu nội dung |
| Bản đồ di chuyển con trỏ | Vị trí hoặc thời gian xuất hiện con trỏ được ghi nhận | Người dùng đang nhìn đúng vị trí đó |
| Bản đồ theo thành phần | Tỷ lệ tương tác với các phần tử có mã ổn định | Có thể bỏ qua việc phần tử đã được hiển thị hay chưa |

Trước khi đọc màu sắc, phải đọc định nghĩa. Một vùng đỏ có thể biểu thị số lần nhấp tuyệt đối, tỷ lệ phiên tương tác hoặc chỉ là vùng cao nhất trong chính bản đồ đó. Hai bản đồ tự chuẩn hóa màu không đủ để kết luận phiên bản nào được tương tác nhiều hơn.

### Nghiên cứu trực tiếp: tìm cách giải thích hành vi

Thử khả dụng có điều phối giúp quan sát người tham gia thực hiện nhiệm vụ và nghe cách họ diễn giải giao diện. Phỏng vấn giúp hiểu bối cảnh, kỳ vọng và những lựa chọn trước đó. Hai hình thức này bổ sung cho log hành vi, nhưng câu trả lời của người tham gia vẫn cần được đối chiếu với việc họ thực sự làm.

Ví dụ, “Tôi thường nhìn thấy nút ngay” là lời tự thuật. Việc người tham gia tìm nút trong nhiệm vụ thử là quan sát. Không thay thế quan sát bằng lời tự thuật, cũng không coi vài người tham gia là đại diện định lượng cho toàn bộ khách hàng.

**Cách phối hợp:** dùng số liệu để khoanh vùng mức độ và phân khúc; dùng replay để hình thành giả thuyết về chuỗi tương tác; dùng nghiên cứu trực tiếp để làm rõ cách hiểu; dùng thử nghiệm hoặc đánh giá tiếp theo để kiểm tra giải pháp.

## 2. Bắt đầu từ quyết định, không bắt đầu từ nút “ghi lại”

Một câu hỏi như “Người dùng làm gì trên website?” có phạm vi quá rộng. Nó dễ dẫn tới thu quá nhiều dữ liệu mà vẫn không giúp ưu tiên sản phẩm.

Hãy viết trước năm dòng:

1. **Quyết định:** Nhóm cần chọn hoặc thay đổi điều gì?
2. **Hiện tượng:** Sự kiện nào cho thấy có vấn đề, với mẫu số nào?
3. **Giả thuyết:** Cơ chế nào có thể tạo ra hiện tượng đó?
4. **Bằng chứng cần thêm:** Thông tin nào có thể làm nhóm đổi ý?
5. **Giới hạn thu thập:** Màn hình, dữ liệu và nhóm người nào không được đưa vào nghiên cứu?

Ví dụ cho một sản phẩm quản lý công việc:

> Quyết định: Có nên đưa nút tạo bảng mẫu vào vùng nhìn thấy đầu tiên của bước xem trước hay không? Hiện tượng: Trong nhóm tự nguyện tham gia đo lường, nhiều phiên vào bước xem trước nhưng không tạo bảng. Giả thuyết: Một phần người dùng không phát hiện nút nằm dưới nội dung dài. Bằng chứng cần thêm: mức hiển thị nút, chuỗi tìm kiếm thao tác và cách người tham gia hiểu bước này. Giới hạn: chỉ nghiên cứu màn hình khởi tạo bằng dữ liệu mẫu, không ghi bảng làm việc thật, tài khoản hoặc nội dung người dùng nhập.

Nếu số liệu tổng hợp và một thử nghiệm prototype đã đủ trả lời, không cần bật replay. Replay có chi phí vận hành, rủi ro dữ liệu và thiên lệch riêng. Công cụ mạnh hơn không nhất thiết tạo ra bằng chứng phù hợp hơn.

### Luồng lựa chọn bằng chứng và cổng an toàn

```mermaid
flowchart TD
    A["Xác định quyết định và giả thuyết cạnh tranh"] --> B["Chọn bằng chứng tối thiểu cần thiết"]
    B --> C["Kiểm thử phạm vi và loại dữ liệu bằng dữ liệu mẫu"]
    C --> D{"Bộ thu đạt kiểm thử an toàn?"}
    D -->|Không| E["Không mở thu thật; sửa và kiểm thử lại"]
    E --> C
    D -->|Có| F["Giải thích và nhận lựa chọn tham gia theo từng mục đích"]
    F --> G{"Người tham gia cho phép phép đo này?"}
    G -->|Không| H["Không ghi phép đo; vẫn dùng chức năng cốt lõi"]
    G -->|Có| I["Đo tổng hợp và heatmap đúng phạm vi đã chọn"]
    I --> J["Chỉ lấy mẫu replay nếu có lựa chọn riêng"]
    J --> K["Đối chiếu với nghiên cứu trực tiếp tự nguyện"]
    K --> L["Ghi phát hiện cùng giới hạn và cách giải thích khác"]
    L --> M["Kiểm chứng giải pháp bằng chỉ số chính và bảo vệ"]
    M --> N["Lưu quyết định tổng hợp; xóa bản ghi đúng hạn"]
```

Đây là luồng nghiên cứu, không phải yêu cầu bật mọi công cụ: nếu không cần hoặc không có quyền replay, bỏ qua nguồn đó. Quyền dùng heatmap hay đo sự kiện cũng phải khớp lựa chọn tương ứng; một cổng đồng ý chung không thay thế các lựa chọn đã tách mục đích.

## 3. Thiết kế quyền riêng tư trước khi thiết kế mẫu phân tích

### Giải thích rõ và cho phép lựa chọn thực sự

Trong các ví dụ của bài, người tham gia chọn tham gia sau khi biết mục đích, phạm vi ghi nhận, thời hạn lưu, người được truy cập và cách dừng hoặc yêu cầu xử lý dữ liệu. Từ chối không làm mất quyền sử dụng chức năng cốt lõi.

Đồng ý phân tích tổng hợp không tự động là đồng ý replay; đồng ý replay không tự động là đồng ý được liên hệ phỏng vấn; đồng ý tham gia phỏng vấn không tự động là đồng ý ghi âm hoặc chia sẻ đoạn ghi với đội khác. Tách các lựa chọn theo mục đích và không dùng lựa chọn đã đánh dấu sẵn trong thiết kế nghiên cứu này.

Một lời giải thích ngắn có thể viết như sau, sau khi nhóm đã xác nhận nó đúng với hệ thống thực tế:

> Bạn có muốn giúp cải thiện bước tạo bảng mẫu không? Nếu bạn đồng ý, chúng tôi ghi các thao tác trên màn hình khởi tạo dùng dữ liệu mẫu để tìm chỗ khó sử dụng. Chúng tôi không ghi nội dung bạn nhập hoặc các bảng làm việc thật. Bạn có thể từ chối mà vẫn dùng sản phẩm, và có thể dừng tham gia trong phần quyền riêng tư. Trang thông tin nghiên cứu giải thích thời hạn lưu, ai được xem và cách yêu cầu xử lý dữ liệu.

Đây là ví dụ về cách giải thích, không phải một thông báo có thể sao chép rồi mặc nhiên coi là đủ. Nhóm chỉ được hứa “không ghi nội dung nhập” sau khi đã kiểm chứng toàn bộ đường đi dữ liệu, bao gồm các thành phần nhúng và đường xuất dữ liệu.

### Giảm dữ liệu ngay từ nguồn

Ưu tiên chỉ cho phép ghi những màn hình và thành phần cần thiết, thay vì ghi toàn bộ rồi lọc sau. Một thiết kế phù hợp cho nghiên cứu bước khởi tạo có thể là:

- Chỉ hoạt động ở màn hình khởi tạo đã phê duyệt, sau lựa chọn tham gia tương ứng.
- Dùng nền giao diện tĩnh với nội dung mẫu đã duyệt cho heatmap; không lấy ảnh nền từ màn hình chứa nội dung riêng tư của một người.
- Chỉ ghi mã hành động và mã thành phần từ danh sách cho phép, chẳng hạn `preview_opened` hoặc `create_sample_board_button`.
- Không ghi giá trị ô nhập, nội dung clipboard, tổ hợp phím, tên tài liệu, thông báo chứa nội dung người dùng, URL có tham số cá nhân, token hoặc mã xác thực.
- Mặc định che văn bản động, ảnh đại diện, ảnh tải lên và nội dung ngoài phạm vi; chỉ mở hiển thị những nhãn tĩnh đã được kiểm tra.
- Dừng thu ngay khi rời màn hình được phép hoặc khi người tham gia rút lựa chọn tham gia. Không khởi tạo bộ thu sớm rồi gửi dữ liệu sau khi họ đồng ý.

Một mã sự kiện trông vô hại vẫn có thể rò rỉ dữ liệu nếu được tạo từ nội dung nhập, chẳng hạn ghép tên dự án vào mã phần tử. Danh sách trường cho phép phải áp dụng cả tên trường lẫn giá trị trường.

Che dữ liệu ở giao diện xem replay là chưa đủ. Cần ngăn nội dung không được phép đi vào bản ghi tại nguồn, kiểm tra lại ở nơi tiếp nhận và xác minh cả bản xuất. Nếu đã gửi nguyên văn nội dung lên hệ thống rồi chỉ che khi phát lại, dữ liệu gốc vẫn có thể nằm trong kho lưu, log hoặc bản sao.

### Giới hạn việc nối và nhận diện dữ liệu

Mã phiên ngẫu nhiên hoặc mã giả danh vẫn có thể liên kết các hành vi. Đó không tự động là dữ liệu ẩn danh. Những tổ hợp như vị trí rất chi tiết, thời điểm chính xác, loại tài khoản hiếm và lịch sử thao tác có thể làm một cá nhân nổi bật ngay cả khi đã bỏ tên.

Với nghiên cứu một luồng khởi tạo, thường không cần theo dõi liên thiết bị, nhận diện lại người đã từ chối hoặc ghép replay với hồ sơ khách hàng. Chỉ dùng các phân khúc đủ rộng phục vụ câu hỏi, không thêm đặc điểm nhạy cảm hay danh sách người cần “soi kỹ”. Nếu cần xử lý yêu cầu xóa, cơ chế tra cứu có kiểm soát phải được thiết kế riêng và tách khỏi quyền xem replay thông thường.

### Đặt vòng đời và quyền truy cập

Trước khi thu, cần có người chịu trách nhiệm cho từng việc:

| Việc phải xác định | Ví dụ thiết kế cho nghiên cứu giả định |
|---|---|
| Phạm vi | Chỉ bước xem trước bảng mẫu, không gồm không gian làm việc thật |
| Truy cập | Một số người được phân quyền nghiên cứu; không mở cho toàn công ty |
| Lưu bản ghi | Mốc đề xuất 14 ngày, sau đó xóa tự động nếu không có lý do đã phê duyệt để giữ |
| Kết quả lưu lâu hơn | Ghi chú đã khử nhận diện và số liệu tổng hợp cần cho quyết định |
| Xuất dữ liệu | Mặc định tắt tải bản ghi; chỉ chia sẻ tóm tắt đã kiểm tra |
| Rút tham gia | Dừng ghi mới, xử lý dữ liệu đã có theo quy trình được công bố |
| Xóa và bản sao | Có quy trình cho kho chính, nơi xuất dữ liệu và vòng đời bản sao lưu |
| Sự cố | Có người nhận cảnh báo, quyền ngừng bộ thu và quy trình xử lý dữ liệu sai phạm vi |

Mốc 14 ngày trong bảng là lựa chọn minh họa, không phải chuẩn áp dụng cho mọi sản phẩm. Nhóm phải chọn thời hạn phù hợp mục đích và khả năng xử lý, đồng thời nhờ bộ phận phụ trách đánh giá các yêu cầu liên quan. Có giao diện xin đồng ý không tự chứng minh toàn bộ hệ thống đã đáp ứng mọi nghĩa vụ.

## 4. Đo đúng trước khi diễn giải heatmap

### Chọn đơn vị và mẫu số

Với một nút, ba chỉ số khác nhau có thể cùng hữu ích:

- **Tỷ lệ được hiển thị:** số phiên có nút đạt điều kiện hiển thị chia số phiên vào màn hình đủ điều kiện.
- **Tỷ lệ nhấp toàn bước:** số phiên có nhấp nút chia số phiên vào màn hình đủ điều kiện.
- **Tỷ lệ nhấp sau hiển thị:** số phiên có nhấp nút sau khi đạt điều kiện hiển thị chia số phiên đạt điều kiện hiển thị.

Không dùng tổng số lần nhấp để thay cho số phiên có nhấp. Một phiên nhấp mười lần có thể làm bản đồ nóng lên mà không có thêm người hoàn tất nhiệm vụ.

“Được hiển thị” phải có định nghĩa vận hành. Ví dụ, ít nhất 50% diện tích nút nằm trong vùng nhìn thấy liên tục một giây. Đây là quy ước của nghiên cứu, không phải bằng chứng người dùng đã nhìn hoặc đọc. Khi người dùng nhấp quá nhanh trước ngưỡng một giây, bộ đo cần ghi nhận theo quy tắc đã xác định; không âm thầm gán mọi lượt nhấp vào nhóm đạt ngưỡng hiển thị. Kiểm tra trường hợp này trước khi dùng các tập dữ liệu để tính tỷ lệ.

Nếu bài toán đếm người thay vì phiên, cần quy tắc loại trùng phù hợp và được giải thích. Không đổi từ “phiên” sang “người dùng” chỉ vì bảng báo cáo đã có sẵn nhãn đó.

### Không trộn các giao diện khác nhau

Tách hoặc đối chiếu riêng:

- Phiên bản giao diện trước và sau thay đổi.
- Màn hình rộng và màn hình hẹp, dọc và ngang nếu bố cục khác nhau.
- Ngôn ngữ làm thay đổi chiều dài nội dung.
- Trạng thái chưa chọn, đã chọn, đang tải và lỗi.
- Trang có bộ lọc mở hoặc đóng, nội dung động ngắn hoặc dài.

Vị trí tọa độ chỉ có ý nghĩa trong bối cảnh bố cục tương ứng. Trên giao diện thay đổi theo nội dung, mã thành phần ổn định thường hữu ích hơn việc cộng tất cả nhấp ở cùng một điểm ảnh. Dù vậy, mã thành phần không thay thế việc biết nó có thực sự xuất hiện hay không.

Không nối các màn hình đơn trang khác nhau chỉ vì chúng dùng cùng URL. Nhãn màn hình và trạng thái giao diện phải phản ánh đúng đơn vị đang phân tích, đồng thời không chứa dữ liệu cá nhân.

### Chú ý những người heatmap dễ bỏ sót

Bản đồ nhấp không mô tả đầy đủ thao tác bàn phím, công nghệ hỗ trợ, phím tắt hoặc hành động ngoài vùng thu thập. Người dùng hoàn tất bằng bàn phím có thể tạo ít hoặc không có điểm nhấp.

Một vùng ít nhấp có thể là vùng thông tin hữu ích nhưng không cần tương tác. Một vùng nhiều nhấp có thể là thành phần không rõ chức năng. Cần đối chiếu với hành động hoàn tất và nghiên cứu khả dụng, trong đó có người tham gia với cách tương tác phù hợp mục tiêu sản phẩm.

## 5. Chọn replay mà không chọn sẵn câu trả lời

Chỉ xem các phiên thất bại hoặc các phiên công cụ đánh dấu nổi bật sẽ phóng đại vấn đề. Chỉ xem phiên thành công sẽ che khuất trở ngại. Một kế hoạch nhỏ nhưng có kỷ luật gồm:

1. Xác định tập đủ điều kiện: phiên bản, màn hình, thời gian, cách tham gia và các loại trừ.
2. Xác định nhóm có lựa chọn tham gia replay riêng.
3. Chọn một mẫu ngẫu nhiên trong tập này để tìm mẫu hành vi ban đầu.
4. Nếu cần điều tra sâu, chọn thêm mẫu theo kết quả hoặc dấu hiệu cụ thể; gắn nhãn đây là mẫu tìm nguyên nhân, không dùng để ước lượng tỷ lệ phổ biến.
5. Ghi số phiên được chọn, xem được, thiếu đoạn, mất sự kiện hoặc bị loại và lý do.

Mẫu ngẫu nhiên trong nhóm đồng ý replay chỉ đại diện cho tập lấy mẫu đó trong giới hạn thiết kế; nó không tự đại diện cho người từ chối hoặc toàn bộ thị trường. Nếu phân tầng và lấy số phiên bằng nhau ở nhóm đông và nhóm ít, không cộng chúng thành một tỷ lệ tổng mà không xử lý trọng số phù hợp.

Dùng một phiếu quan sát ngắn thay vì kể lại đời sống của một người:

| Trường ghi chú | Ví dụ phù hợp |
|---|---|
| Phạm vi | Bước xem trước, giao diện A, màn hình rộng |
| Quan sát | Nhấp ảnh xem trước hai lần; không thấy thay đổi trạng thái |
| Chất lượng bản ghi | Đủ đoạn quan sát; không có bằng chứng về trạng thái mạng |
| Giải thích có thể có | Ảnh trông giống thành phần chọn mẫu |
| Giải thích cạnh tranh | Phản hồi giao diện chậm; một thay đổi không được replay ghi lại |
| Bằng chứng tiếp theo | Kiểm tra trạng thái tải; thử nhiệm vụ trên prototype với người tham gia tự nguyện |

Không chép nội dung cá nhân xuất hiện bất ngờ vào ghi chú. Nếu thấy dữ liệu ngoài phạm vi, dừng xem và kích hoạt quy trình sự cố. Không tiếp tục xem để “đánh giá xem có nhạy cảm thật không”.

## 6. Tam giác hóa: kiểm tra cùng một giả thuyết bằng nhiều góc nhìn

Tam giác hóa không có nghĩa là ba biểu đồ cùng hướng thì chắc chắn đúng. Heatmap và replay có thể cùng lấy từ một bộ thu bị lỗi; chúng không phải hai xác nhận độc lập về lỗi đó. Giá trị của việc kết hợp nằm ở khả năng kiểm tra các cách giải thích khác nhau.

Với giả thuyết “nút chính khó phát hiện”, lập bảng như sau:

| Nguồn | Dấu hiệu phù hợp giả thuyết | Dấu hiệu khiến phải xem lại |
|---|---|---|
| Sự kiện tổng hợp | Nhiều phiên vào bước nhưng ít phiên đạt điều kiện hiển thị nút | Sự kiện hiển thị bị thiếu ở một trình duyệt |
| Heatmap | Điểm dừng cuộn thường ở trên vị trí nút trong cùng bố cục | Chiều cao trang thay đổi khiến bản đồ chồng sai vị trí |
| Replay | Một số phiên cuộn tìm hoặc dừng trước khi nút xuất hiện | Nút đã hiện rõ nhưng lỗi phản hồi sau nhấp |
| Thử khả dụng | Người tham gia tìm không thấy nút khi tự làm nhiệm vụ | Họ thấy nút nhưng không muốn thực hiện vì chưa hiểu hậu quả |
| Kiểm tra kỹ thuật | Bộ đo và trạng thái hiển thị hoạt động đúng với dữ liệu mẫu | Có lỗi đo, tải chậm hoặc bản ghi không tái dựng đúng giao diện |

Khi nguồn mâu thuẫn, không bỏ nguồn làm câu chuyện kém đẹp. Ví dụ, heatmap cho thấy nút được hiển thị nhiều nhưng người tham gia vẫn không nhận ra nó có thể là dấu hiệu về độ nổi bật hoặc cách diễn đạt, không phải độ sâu cuộn. Cũng có thể nhiệm vụ nghiên cứu không giống bối cảnh sử dụng thực tế. Việc tiếp theo là phân biệt các khả năng này, không vội chọn một nguyên nhân duy nhất.

## 7. Sản phẩm mẫu: kế hoạch cải thiện bước tạo bảng mẫu của Nhịp Việc

### Bối cảnh và ranh giới dữ liệu

Nhịp Việc là sản phẩm giả định giúp nhóm tổ chức công việc. Nhóm sản phẩm muốn cải thiện bước “Xem trước bảng mẫu” cho người mới, trước khi họ nhập bất kỳ dữ liệu làm việc thật nào.

Dữ liệu học tập dưới đây được tạo để minh họa. Trong thiết kế nghiên cứu giả định:

- Chỉ phân tích giao diện A trên màn hình rộng trong 14 ngày.
- Mỗi người chỉ đóng góp phiên đủ điều kiện đầu tiên vào bảng này; bộ dữ liệu có 600 phiên từ 600 người đã chọn tham gia phép đo tối thiểu.
- Không có sự kiện thu trước khi đồng ý; các trường nội dung động đều bị loại khỏi đường thu thập.
- Có 180 người trong nhóm này chọn tham gia replay riêng. Nhóm chọn ngẫu nhiên 60 phiên từ tập 180 phiên; cả 60 bản ghi đủ để quan sát bước nghiên cứu.
- Heatmap dùng bố cục tĩnh đã duyệt và tương tác được tổng hợp trong nhóm 600 phiên. Không đưa nhóm từ chối vào mẫu số rồi ngầm coi họ có cùng hành vi.
- Quy tắc hiển thị nút đã được kiểm tra. Trong bảng dữ liệu giả định này, toàn bộ 240 phiên nhấp nút đều đạt điều kiện hiển thị trước khi nhấp.

### Số liệu tổng hợp

| Sự kiện hoặc điều kiện | Số phiên |
|---|---:|
| Vào bước xem trước đủ điều kiện | 600 |
| Nút tạo bảng mẫu đạt điều kiện hiển thị | 360 |
| Nhấp nút tạo bảng mẫu | 240 |
| Tạo bảng mẫu thành công trong phiên | 210 |

Các tỷ lệ có thể tính trực tiếp:

- Hiển thị nút: `360 / 600 = 60%`.
- Nhấp nút trên toàn bộ phiên đủ điều kiện: `240 / 600 = 40%`.
- Nhấp nút sau khi đã hiển thị: `240 / 360 ≈ 66,7%`.
- Thành công sau nhấp: `210 / 240 = 87,5%`.
- Thành công trên toàn bước: `210 / 600 = 35%`.

240 phiên không ghi nhận nút đạt điều kiện hiển thị là một nhóm cần tìm hiểu. Chưa thể kết luận cả 240 người “không thấy nút”: có thể họ dừng vì không muốn tiếp tục, rời đi để làm việc khác hoặc có tình huống bộ đo không nắm bắt được. Tương tự, 30 phiên đã nhấp nhưng không ghi nhận thành công cần được phân biệt giữa lỗi, hủy thao tác, chậm xử lý và thiếu sự kiện.

Bảng này mô tả nhóm tự nguyện tham gia, không phải ước lượng không điều kiện cho mọi người dùng Nhịp Việc. Tạo bảng thành công cũng mới là kết quả của bước khởi tạo, chưa chứng minh người dùng đã nhận giá trị lâu dài.

### Heatmap và replay bổ sung điều gì?

Trên heatmap cùng phiên bản và bố cục, nhóm thấy ảnh xem trước có nhiều tương tác, còn tỷ lệ đạt độ sâu chứa nút tạo thấp hơn ở đầu trang. Trước khi giải thích, nhóm kiểm tra ảnh là thành phần gì, nút có bị khuất ở một kích thước cửa sổ cụ thể không, và hệ thống có nhầm thao tác bàn phím thành không tương tác không.

Trong 60 replay được chọn:

- 20 phiên có thao tác lặp lại trên ảnh xem trước mà không có thay đổi trạng thái rõ ràng trong bản phát lại.
- 16 phiên kết thúc đoạn quan sát khi nút tạo chưa xuất hiện trong vùng nhìn thấy.
- Có 5 phiên thuộc cả hai nhóm trên.

Không cộng `20 + 16` thành 36 phiên riêng biệt. Số phiên có ít nhất một trong hai dấu hiệu là `20 + 16 - 5 = 31`. Tuy nhiên, nhóm chưa gọi 31 phiên này là “31 trường hợp lỗi”: các dấu hiệu cần giải thích và chưa chứng minh nguyên nhân.

Không lấy `20 / 60` để phát biểu rằng một phần ba của toàn bộ người dùng mắc vấn đề. Đây là mô tả mẫu replay từ nhóm có lựa chọn tham gia riêng, không phải tỷ lệ đã được xác nhận trên toàn bộ sản phẩm.

### Nghiên cứu trực tiếp giải thích khoảng trống

Nhóm mời 8 người mới tự nguyện qua một kênh tuyển nghiên cứu riêng, không truy danh tính từ replay. Họ làm nhiệm vụ trên prototype cùng bố cục bằng dữ liệu mẫu. Người tham gia được giải thích phạm vi quan sát, có thể dừng và không cần mở không gian làm việc cá nhân. Việc ghi hình hoặc ghi âm, nếu cần, có lựa chọn đồng ý riêng; ghi chú không định danh là phương án mặc định.

Nhiệm vụ trung lập:

> Bạn muốn bắt đầu tổ chức một công việc nhỏ bằng mẫu có sẵn. Hãy làm theo cách bạn thấy phù hợp để đi tới một bảng mẫu có thể dùng thử. Bạn không cần nhập thông tin thật.

Không dùng nhiệm vụ “Hãy cuộn xuống và bấm nút tạo” vì nó tiết lộ đúng điều đang cần kiểm tra.

Quan sát giả định:

- 5 trong 8 người nhấp ảnh với kỳ vọng chọn hoặc sử dụng ngay mẫu đó.
- 4 người cần tìm thêm mới phát hiện nút tạo bên dưới.
- Một số người đồng thời có cả hai hành vi; không cộng các nhóm thành số người khác nhau.

Câu hỏi sau nhiệm vụ: “Bạn nghĩ điều gì sẽ xảy ra khi chọn phần này?” hoặc “Điều gì khiến bạn quyết định dừng ở đây?”. Tránh hỏi “Nút bị giấu nên bạn không thấy, đúng không?”.

Các quan sát củng cố hai giả thuyết khác nhau: nút tạo khó phát hiện và ảnh xem trước tạo kỳ vọng tương tác không khớp. Chúng chưa xác định giả thuyết nào đóng góp nhiều hơn vào tỷ lệ không hoàn tất ngoài thực tế.

### Chuyển thành quyết định sản phẩm

Nhóm chọn kiểm tra việc đưa hành động “Tạo bảng mẫu” vào vùng xem trước dễ phát hiện hơn, trong khi giữ nguyên cách tương tác của ảnh ở vòng đầu. Lý do là chỉ số hiển thị, replay và nghiên cứu nhiệm vụ đều cho thấy đây là cơ chế hợp lý cần kiểm chứng. Việc đổi cách chọn mẫu trên ảnh được ghi thành giả thuyết tiếp theo, không trộn ngay vào cùng một thay đổi nếu mục tiêu là tách tác động của từng cơ chế.

Bản đề xuất phải kèm điều kiện:

- Nút mới vẫn có thứ tự bàn phím, tên truy cập và trạng thái phản hồi rõ ràng.
- Nếu dùng vùng hành động cố định, nó không được che nội dung hoặc cản thao tác ở kích thước nhỏ và khi phóng to.
- Không tự tạo bảng chỉ vì người dùng cuộn tới cuối trang; thao tác tạo vẫn do người dùng chủ động.
- Không tăng mức thu thập để “theo dõi kỹ hơn” nhóm chưa chuyển đổi.
- Không quyết định ưu tiên chỉ vì một đoạn replay gây ấn tượng; cần xem mức ảnh hưởng, giá trị người dùng và chi phí thay đổi cùng với các cơ hội khác trong lộ trình.

### Đầu ra hoàn chỉnh: phiếu quyết định và tiêu chí nghiệm thu

Phiếu `NV-preview-01` dưới đây là sản phẩm bàn giao của nghiên cứu giả định, chưa phải thông báo giải pháp đã cải thiện chuyển đổi. Nó nối câu hỏi ban đầu, kết quả quan sát, hành động và cổng cho phép triển khai.

| Trường quyết định | Nội dung đã chốt cho đề xuất |
|---|---|
| Vấn đề cần kiểm chứng | Hành động tạo bảng mẫu có thể khó phát hiện ở bước xem trước giao diện A, màn hình rộng |
| Bằng chứng đang có | 360/600 phiên đạt điều kiện hiển thị; 210/600 tạo thành công; mẫu replay và thử nhiệm vụ gợi ý khó tìm hành động, nhưng chưa xác lập nguyên nhân |
| Thay đổi thử trước | Đưa hành động tạo vào vùng xem trước dễ phát hiện hơn; giữ nguyên tương tác ảnh để chưa trộn hai cơ chế |
| Phạm vi và quyền | Chỉ màn hình mẫu đã duyệt, người mới tự nguyện; đo tổng hợp, replay và liên hệ nghiên cứu theo lựa chọn riêng; không ghi nội dung làm việc thật |
| Phép đo | Định nghĩa sự kiện và cửa sổ trước khi thử; chỉ số chính là tạo thành công trên toàn bộ người đủ điều kiện đã phân nhóm; hiển thị là chẩn đoán, không là mẫu số chính |
| Bảo vệ chất lượng | Kiểm tra lỗi tạo, tạo nhầm, khả năng dùng bàn phím và hoàn tất thao tác tiếp theo; không chỉ đánh giá số nhấp |
| Điều kiện ra quyết định tiếp | Trước tiên đạt kiểm thử quyền riêng tư và khả dụng; sau đó chốt thiết kế thử nghiệm, cỡ mẫu, thời gian, mức cải thiện thực tế và giới hạn bất định trước khi chạy; chưa có các điều này thì chưa triển khai rộng dựa vào tỷ lệ ban đầu |
| Trách nhiệm và kết thúc | PM giữ phiếu quyết định; người phụ trách dữ liệu xác minh phép đo; người phụ trách nghiên cứu quản lý quyền xem và xóa bản ghi sau 14 ngày theo kế hoạch minh họa đã công bố; chỉ giữ tóm tắt đã khử nhận diện cần thiết |

Tiêu chí Given–When–Then áp dụng trước khi mở nghiên cứu thật:

| Given — điều kiện đầu vào | When — tình huống kiểm tra | Then — kết quả nghiệm thu |
|---|---|---|
| Tài khoản thử chưa chọn tham gia | Mở màn hình xem trước và thực hiện thao tác | Không có sự kiện nghiên cứu hoặc bản ghi replay được gửi; chức năng tạo bảng vẫn dùng được |
| Tài khoản chỉ chọn phép đo tổng hợp và heatmap đã giải thích | Thực hiện cùng nhiệm vụ bằng dữ liệu mẫu | Chỉ gửi trường nằm trong danh sách cho phép của hai phép đo; không có bản ghi replay |
| Tài khoản có lựa chọn replay riêng | Mở rồi rời màn hình mẫu được phép | Chỉ tái dựng thành phần đã duyệt trong màn hình mẫu; không tiếp tục thu màn hình làm việc thật |
| Người đang tham gia rút lựa chọn | Tiếp tục tương tác sau khi hệ thống xác nhận rút | Không gửi bản ghi mới cho mục đích đã rút; xử lý dữ liệu cũ đúng quy trình đã công bố, không hứa xóa tức thì nếu chưa kiểm chứng |
| Kiểm thử có thông báo lỗi chứa tên bảng mẫu do người thử nhập | Kiểm tra dữ liệu gửi đi và bản xuất | Không thấy tên bảng trong dữ liệu nghiên cứu; nếu còn thấy thì chặn mở thu, sửa tại nguồn và kiểm thử lại |
| Người thử dùng bàn phím hoặc phóng to giao diện | Tìm và kích hoạt hành động tạo ở bố cục mới | Có tiêu điểm, tên truy cập, thứ tự hợp lý và phản hồi; nút không che nội dung; lỗi khả dụng chưa sửa là lý do chưa mở thử tác động |

**Ba lựa chọn thiết kế và lý do:**

1. Dùng mẫu số toàn bộ người đã phân nhóm cho chỉ số chính để không chọn lại nhóm sau khi vị trí nút đã làm thay đổi khả năng hiển thị.
2. Tách quyền replay khỏi phép đo tổng hợp và tuyển phỏng vấn riêng để chỉ thu đúng mục đích, không biến một dấu hiệu hành vi thành quyền nhận diện hoặc liên hệ cá nhân.
3. Thử một cơ chế giao diện trước và giữ bằng chứng trái chiều để kết quả có thể làm nhóm đổi ý; tăng số nhấp nhưng tăng tạo nhầm không được xem là thành công.

**Nhánh ngoại lệ:** Nếu phát hiện nội dung ngoài phạm vi trong bản ghi thật, người phụ trách dừng thu và giới hạn truy cập bản ghi bị ảnh hưởng, kích hoạt quy trình sự cố và xử lý bản sao/xuất dữ liệu. Không chia sẻ đoạn đó làm minh chứng; chỉ mở lại sau khi sửa nguyên nhân, kiểm thử bằng dữ liệu mẫu và được người chịu trách nhiệm cho phép theo quy trình. Nếu chỉ thiếu sự kiện hiển thị ở một phiên bản, tách dữ liệu lỗi và xác minh lại phép đo, không bù bằng suy đoán từ màu heatmap.

## 8. Kiểm chứng giải pháp mà không nhầm mô tả với nhân quả

So sánh tuần trước và tuần sau có thể bị ảnh hưởng bởi nguồn người dùng, chiến dịch, ngày trong tuần, lỗi hệ thống hoặc sự thay đổi của nhóm đồng ý tham gia. Replay trước và sau giúp hiểu cách sử dụng, nhưng không tự chứng minh thay đổi đã gây ra mức tăng chuyển đổi.

Nếu có thể thực hiện thử nghiệm có phân nhóm ngẫu nhiên, hãy xác định trước:

| Thành phần | Định nghĩa cho ví dụ |
|---|---|
| Tập đủ điều kiện | Người mới vào bước xem trước, cùng phạm vi bố cục và đã chọn tham gia phép đo này trước khi phân nhóm |
| Đơn vị phân nhóm | Người tham gia, gán ổn định trong thời gian thử nghiệm, không đổi nhóm giữa các phiên thuộc cùng nghiên cứu |
| Khác biệt chính | Vị trí và cách trình bày hành động tạo bảng mẫu; không đổi đồng thời luồng tài khoản hoặc nội dung mẫu |
| Chỉ số chính | Tỷ lệ tạo bảng mẫu thành công trong cửa sổ theo dõi đã xác định, với mẫu số là toàn bộ người đủ điều kiện đã được phân nhóm |
| Chỉ số chẩn đoán | Tỷ lệ hiển thị, tỷ lệ nhấp và bước nào chưa hoàn tất |
| Chỉ số bảo vệ | Lỗi tạo bảng, khả dụng bằng bàn phím, thời gian phản hồi, dấu hiệu tạo nhầm, mức hoàn tất thao tác tiếp theo trên bảng mẫu |
| Chất lượng dữ liệu | Chênh lệch phân bổ mẫu, sự kiện thiếu, phiên bản sai, thay đổi phạm vi tham gia |
| Quy tắc quyết định | Mức cải thiện có ý nghĩa thực tế, khoảng bất định chấp nhận được, cỡ mẫu và thời gian được tính trước theo thiết kế |

Các chỉ số thao tác tiếp theo chỉ ghi mã hành động cần thiết đã được giải thích, không ghi nội dung người tham gia tạo. Với chỉ số bảo vệ định lượng sau tạo bảng, ưu tiên báo cáo cả trên toàn bộ người đã phân nhóm để không che giấu tác động bằng cách chỉ giữ lại nhóm đã thành công.

Không dùng “tỷ lệ nhấp sau hiển thị” làm bằng chứng chính duy nhất cho tác động của thử nghiệm. Vị trí nút có thể làm thay đổi chính việc ai được tính là đã thấy nút, tạo ra hai tập người khác nhau để so sánh. Tỷ lệ toàn bộ người đã phân nhóm giữ được câu hỏi quyết định rõ hơn.

Chưa có quy mô mẫu, mức cải thiện mục tiêu và đánh giá bất định thì không tuyên bố “đủ bằng chứng để triển khai”. Nhóm có thể chạy thử khả dụng nhỏ để tìm lỗi trước, nhưng đó là bước giảm rủi ro thiết kế, không thay thế phép kiểm định tác động nếu cần kết luận định lượng.

Nếu không thể ngẫu nhiên hóa, báo cáo trước–sau như bằng chứng quan sát: mô tả khác biệt bối cảnh, hạn chế và các cách giải thích cạnh tranh. Không đổi tên nó thành thử nghiệm chỉ vì có hai phiên bản giao diện.

## 9. Một kế hoạch nghiên cứu tối thiểu có thể thực thi

### Trước khi mở thu thập

- Viết quyết định, giả thuyết chính và ít nhất một giả thuyết cạnh tranh.
- Chốt định nghĩa màn hình, phiên, hiển thị, thành công và cửa sổ quan sát.
- Giải thích phạm vi tham gia bằng ngôn ngữ người dùng hiểu được; kiểm tra từ chối và rút tham gia.
- Dùng tài khoản thử với dữ liệu giả để kiểm tra ô nhập, nội dung động, URL, trạng thái lỗi, cửa sổ bật lên, màn hình nhúng, thay đổi bố cục và đường xuất dữ liệu.
- Xác minh cả dữ liệu gửi đi lẫn dữ liệu xem được, không chỉ ảnh giao diện đã che.
- Kiểm tra hành vi khi chuyển sang màn hình bị loại trừ. Nếu không xác nhận được rằng hệ thống ngừng ghi đúng, không mở nghiên cứu.
- Chốt phương án lấy mẫu, thời hạn lưu, quyền xem, người chịu trách nhiệm và cách xử lý sự cố.

### Trong khi nghiên cứu

- Theo dõi số phiên đủ điều kiện, số chọn tham gia từng hình thức và số bản ghi dùng được.
- Dừng thu nếu có dữ liệu ngoài phạm vi, thay đổi giao diện chưa kiểm tra hoặc cơ chế rút tham gia không hoạt động.
- Ghi quan sát tách khỏi diễn giải; giữ cả bằng chứng trái giả thuyết.
- Không gửi đường dẫn replay thô vào kênh thảo luận mở. Bản ghi dù dùng mã giả danh vẫn cần giới hạn người xem.
- Không liên hệ một người chỉ vì thấy họ trong replay. Nếu cần liên hệ nghiên cứu, phải có kênh và lựa chọn tham gia phù hợp từ trước.

### Khi kết thúc

- Tổng hợp phát hiện ở mức cần cho quyết định; kiểm tra xem các nhóm nhỏ hoặc tổ hợp thuộc tính có làm lộ người tham gia không.
- Với phân khúc nhỏ, có thể gộp hoặc không công bố ô dữ liệu; ngưỡng như 20 người chỉ là một biện pháp thiết kế minh họa, không bảo đảm ẩn danh.
- Kiểm tra chênh lệch giữa người chọn tham gia và tập người mà nhóm muốn phục vụ; ghi rõ giới hạn không thể kiểm chứng.
- Xóa bản ghi theo thời hạn, thu hồi quyền tạm thời và xác nhận các nơi xuất dữ liệu đã được xử lý.
- Lưu quyết định, số liệu tổng hợp cần thiết và câu hỏi còn mở thay vì giữ cả bộ replay “để sau này xem”.

Nếu công cụ phân tích có dịch vụ bên ngoài, chủ sở hữu nghiên cứu cần xác minh ai có quyền truy cập, dữ liệu đi đâu, thời hạn giữ và cách xóa. Không đưa bản ghi vào một công cụ khác chỉ vì công cụ đó hỗ trợ tóm tắt tự động. Việc chuyển dữ liệu hoặc dùng cho mục đích mới cần được đánh giá và cho phép đúng phạm vi trước.

## 10. Viết phát hiện để nhóm ra quyết định đúng

Một phát hiện tốt thể hiện được chuỗi từ dữ kiện đến hành động mà không biến giả thuyết thành sự thật.

**Bản ghi quyết định minh họa:**

> **Quyết định đang cân nhắc:** Thử đưa hành động tạo bảng mẫu vào vùng dễ phát hiện hơn ở bước xem trước.
>
> **Bằng chứng:** Trong 600 phiên đủ điều kiện của nhóm tự nguyện tham gia, 360 phiên đạt điều kiện hiển thị nút; 210 phiên tạo bảng thành công. Mẫu 60 replay từ nhóm chọn tham gia replay và thử nhiệm vụ với 8 người mới đều có dấu hiệu cần tìm hành động tiếp theo.
>
> **Giải thích hiện tại:** Khả năng phát hiện hành động là một trở ngại đáng kiểm tra. Kỳ vọng về ảnh xem trước và phản hồi giao diện là các giả thuyết cạnh tranh chưa được loại trừ.
>
> **Giới hạn:** Chưa đại diện cho người từ chối tham gia, chưa gồm màn hình hẹp và chưa chứng minh quan hệ nhân quả. Thành công ở bước tạo mẫu chưa đồng nghĩa với nhận giá trị lâu dài.
>
> **Bước tiếp theo:** Kiểm tra khả dụng và khả năng tiếp cận của bố cục mới, xác minh phép đo rồi thực hiện thử nghiệm có thiết kế trước. Chỉ đưa vào lộ trình triển khai rộng sau khi đối chiếu tác động, chỉ số bảo vệ và chi phí.
>
> **Cách chia sẻ:** Chia sẻ bảng tổng hợp và mô tả hành vi đã khử nhận diện; không đính kèm bản ghi thô hoặc nội dung của người tham gia.

Tránh viết “Người dùng không thấy nút nên bỏ cuộc” khi bằng chứng mới cho thấy một số phiên chưa ghi nhận hiển thị nút. Tránh viết “Replay chứng minh cần thiết kế lại toàn bộ onboarding” khi nghiên cứu chỉ quan sát một màn hình ở một phân khúc.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| “Vùng này đỏ hơn nên phiên bản B tốt hơn A” | Bản đồ có thể tự chuẩn hóa màu; khác bố cục và số phiên làm so sánh sai | Đúng: so tỷ lệ có cùng định nghĩa, mẫu số và bố cục; dùng màu để định hướng kiểm tra, không thay số liệu |
| “Nhấp nhanh nhiều lần nghĩa là người đó bực bội” | Đồng nhất dấu hiệu với cảm xúc, bỏ qua tải chậm hoặc thiếu phản hồi | Đúng: ghi “nhấp lặp, chưa thấy đổi trạng thái”; kiểm tra độ trễ và hỏi trung lập trong nghiên cứu tự nguyện |
| “20/60 replay chứng minh một phần ba mọi khách hàng gặp lỗi” | Mẫu chỉ thuộc nhóm chọn tham gia replay, còn dấu hiệu chưa xác nhận là lỗi | Đúng: mô tả 20 trong 60 bản ghi của tập lấy mẫu đã định; muốn ước lượng rộng hơn phải có thiết kế và phạm vi suy rộng phù hợp |
| Gộp đồng ý đo lường, replay và liên hệ; tự tra người trong bản ghi để phỏng vấn | Một lựa chọn không cấp quyền cho mục đích khác; có thể làm mất lựa chọn thực sự | Đúng: tách lựa chọn, giữ chức năng cốt lõi khi từ chối, tuyển qua kênh nghiên cứu đã cho phép thay vì truy danh tính từ replay |
| Chỉ che tên ở trình phát lại rồi coi dữ liệu đã an toàn | Tên vẫn có thể đã vào dữ liệu gửi, kho lưu hoặc bản xuất | Đúng: chặn tại nguồn bằng danh sách trường và giá trị cho phép; kiểm tra dữ liệu gửi/bản xuất bằng dữ liệu mẫu, chặn mở thu nếu còn rò rỉ |
| Lấy số phiên nhấp chia số người, hoặc cộng hai nhóm replay có giao nhau | Đổi đơn vị và đếm trùng làm phóng đại tỷ lệ, dẫn tới ưu tiên sai | Đúng: cố định đơn vị phiên/người; với 20 và 16 phiên có giao 5, hợp là 31 chứ không phải 36 |
| Gọi tăng chuyển đổi tuần sau là tác động đã được chứng minh | Nguồn người dùng, lỗi và tỷ lệ chọn tham gia có thể đã thay đổi | Đúng: nếu không ngẫu nhiên hóa, ghi bằng chứng quan sát cùng yếu tố gây nhiễu; nếu thử nghiệm thì chốt thiết kế và quy tắc quyết định trước |
| Bỏ giao diện bàn phím vì heatmap không có nhấp | Bản đồ nhấp bỏ sót cách tương tác, khiến thiết kế mới gây khó dùng dù số nhấp đẹp hơn | Đúng: kiểm thử nhiệm vụ bằng bàn phím/công nghệ hỗ trợ phù hợp, theo dõi hoàn tất và lỗi; không quy ít nhấp thành ít giá trị |

## Bài thực hành

Sáu bài dưới đây độc lập, tăng từ đọc dữ liệu tới xử lý ngoại lệ và thiết kế quyết định. Mọi dữ kiện đều là giả định; không thu thêm dữ liệu cá nhân hoặc giả định nhóm từ chối có cùng hành vi với nhóm tham gia.

1. **Tính và diễn giải tỷ lệ.** Đầu vào: 600 phiên đầu tiên từ 600 người tự nguyện chọn phép đo tối thiểu, 360 phiên đạt điều kiện hiển thị nút, 240 phiên nhấp (đều đã đạt điều kiện hiển thị) và 210 phiên tạo thành công. Đầu ra: bốn tỷ lệ hiển thị, nhấp toàn bước, nhấp sau hiển thị và thành công toàn bước, ghi mẫu số; thêm một câu có thể kết luận và một câu không được kết luận về 240 phiên chưa ghi nhận hiển thị.
2. **Đếm đúng và giới hạn suy rộng.** Đầu vào: chọn ngẫu nhiên 60 replay đủ đoạn từ 180 người có lựa chọn replay riêng; 20 phiên thao tác lặp trên ảnh, 16 kết thúc trước khi nút xuất hiện, 5 thuộc cả hai nhóm. Đầu ra: số và tỷ lệ bản ghi có ít nhất một dấu hiệu trong mẫu 60; viết hai giới hạn khiến tỷ lệ đó không phải tỷ lệ lỗi của toàn bộ sản phẩm.
3. **Tách các cơ chế cạnh tranh.** Đầu vào: trên cùng prototype bằng dữ liệu mẫu, một số người nhấp ảnh xem trước nhiều lần; một số người cuộn tìm rồi mới phát hiện nút tạo. Chưa có thông tin độ trễ. Đầu ra: hai giả thuyết khác nhau, một bằng chứng có thể làm yếu từng giả thuyết và cách kiểm tra bằng dữ liệu mẫu/người tham gia tự nguyện; không suy cảm xúc từ chuỗi nhấp.
4. **Thiết kế nhiệm vụ nghiên cứu.** Đầu vào: 8 người mới tự nguyện thử prototype tạo bảng mẫu; nhóm cần biết họ có phát hiện hành động tiếp theo mà không được chỉ dẫn hay không. Đầu ra: một nhiệm vụ trung lập, hai câu hỏi sau nhiệm vụ và ít nhất ba biện pháp bảo vệ người tham gia; không yêu cầu mở không gian làm việc thật.
5. **Xử lý cổng an toàn bị lỗi.** Đầu vào: trước khi nghiên cứu mở, kiểm thử bằng dữ liệu mẫu phát hiện thông báo lỗi chứa tên bảng đã nhập trong dữ liệu gửi đi, dù trình phát replay che tên. Đầu ra: quyết định mở/dừng thu, trình tự sửa và bằng chứng cần đạt để mở lại; bổ sung nhánh nếu lỗi tương tự xuất hiện khi đã có bản ghi thật.
6. **Tổng hợp thành quyết định kiểm chứng.** Đầu vào: trong 600 phiên tự nguyện, 360 đạt điều kiện hiển thị, 240 nhấp và 210 tạo bảng thành công; replay và thử nhiệm vụ tự nguyện đều gợi ý nút khó phát hiện, nhưng ảnh cũng gây kỳ vọng tương tác. Chưa có kết quả thử nghiệm tác động. Đầu ra: chọn một thay đổi thử trước, chỉ số chính với mẫu số, một chỉ số chẩn đoán và hai chỉ số bảo vệ; viết điều kiện cần chốt trước khi chạy, điều kiện không triển khai rộng và một giới hạn suy rộng. Giải thích vì sao không chỉ tối ưu nhấp hoặc đổi cả nút lẫn ảnh cùng lúc.

<details>
<summary>Đáp án gợi ý cho 6 bài thực hành</summary>

1. Hiển thị là `360/600 = 60%`; nhấp toàn bước `240/600 = 40%`; nhấp sau hiển thị `240/360 ≈ 66,7%`; thành công toàn bước `210/600 = 35%`. Quan hệ tập hợp của lượt nhấp đã được đề xác nhận, nên tỷ lệ có điều kiện tính được. Có thể nói “240 phiên đủ điều kiện không ghi nhận nút đạt ngưỡng hiển thị đã định”; không thể nói “240 người muốn tạo bảng nhưng không thấy nút nên bỏ cuộc”, vì chưa biết ý định, nguyên nhân hoặc sai lệch ghi nhận.
2. Hợp hai nhóm là `20 + 16 - 5 = 31` phiên, tương đương `31/60 ≈ 51,7%` của mẫu replay. Phải trừ giao để không đếm hai lần. Mẫu chỉ nằm trong nhóm chọn replay riêng, không đại diện mặc nhiên cho người từ chối; hơn nữa, dấu hiệu quan sát chưa đồng nghĩa với lỗi hoặc lý do dừng.
3. Giả thuyết thứ nhất: nút khó phát hiện. Nó yếu đi nếu thử nhiệm vụ cho thấy mọi người tìm nút dễ nhưng quyết định chưa tạo vì không rõ lợi ích. Giả thuyết thứ hai: ảnh trông như thành phần chọn mẫu. Nó yếu đi nếu người tham gia hiểu đúng ảnh chỉ để xem, còn nhấp lặp do phản hồi chậm. Thử nhiệm vụ trung lập và hỏi kỳ vọng sau thao tác; đồng thời kiểm tra tải và trạng thái trên tài khoản thử. Như vậy vừa tìm được bằng chứng bác bỏ, vừa không cần truy người trong replay.
4. Nhiệm vụ: “Bạn muốn tổ chức một công việc nhỏ bằng mẫu có sẵn. Hãy làm theo cách bạn thấy phù hợp để tới một bảng mẫu có thể dùng thử; không cần nhập thông tin thật.” Hỏi “Bạn nghĩ điều gì sẽ xảy ra khi chọn phần này?” và “Điều gì khiến bạn quyết định dừng ở đây?”. Giải thích phạm vi quan sát và quyền dừng; dùng dữ liệu mẫu; tách lựa chọn ghi âm/ghi hình; mặc định ghi chú không định danh và giới hạn quyền xem. Không nói “cuộn xuống bấm nút”, vì như vậy sẽ làm mất phép kiểm tra khả năng phát hiện.
5. Không mở thu thật. Xác định nguồn tạo thông báo, loại nội dung nhập khỏi dữ liệu nghiên cứu, kiểm tra danh sách cho phép ở tên lẫn giá trị trường, rồi kiểm thử lại trạng thái lỗi và đường xuất. Chỉ đạt khi nội dung nhập không đi vào dữ liệu gửi, lưu hoặc bản xuất và các trường hợp ngoài phạm vi đều dừng đúng. Nếu đã có dữ liệu thật, dừng thu, giới hạn truy cập và xử lý kho chính, bản xuất/bản sao theo quy trình sự cố, không chỉ che ở trình xem rồi tiếp tục. Đây là lỗi đường dữ liệu, không phải lỗi trình bày.
6. Một đáp án hợp lý là thử vị trí hành động tạo, giữ tương tác ảnh cho vòng sau để tách cơ chế. Chỉ số chính: số người tạo thành công trong cửa sổ định trước chia toàn bộ người đủ điều kiện đã phân nhóm. Chẩn đoán: tỷ lệ đạt điều kiện hiển thị; bảo vệ: lỗi tạo và hoàn tất thao tác tiếp theo, báo cáo cả theo tập đã phân nhóm khi phù hợp. Trước chạy cần chốt phân nhóm ổn định, phạm vi cho phép, chất lượng đo, mức cải thiện thực tế, cỡ mẫu/thời gian và giới hạn bất định; thử khả dụng và quyền riêng tư phải đạt. Không triển khai rộng khi thiếu bằng chứng tác động hoặc chỉ số bảo vệ xấu đi vượt giới hạn đã định. Kết quả chưa suy rộng cho người từ chối hay bố cục chưa nghiên cứu. Nhấp tăng có thể là nhấp nhầm nên không thay thế kết quả công việc.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao vị trí con trỏ trên heatmap không tương đương với vị trí mắt nhìn?
2. Replay và heatmap cùng gợi ý một vấn đề có đủ để gọi là hai nguồn xác nhận độc lập không? Tại sao?
3. Khác biệt giữa che dữ liệu ở trình phát lại và giảm dữ liệu tại nguồn là gì?
4. Người chỉ đồng ý đo lường tổng hợp có mặc nhiên đồng ý replay và được liên hệ nghiên cứu không?
5. Vì sao tỷ lệ nhấp sau hiển thị có thể không phù hợp làm chỉ số chính khi thử thay vị trí nút?
6. Nếu chỉ có thể so sánh tuần trước và tuần sau, nên phát biểu kết quả ở tầng bằng chứng nào và ghi thêm điều gì?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Con trỏ là hành vi của thiết bị đầu vào, không trực tiếp đo hướng nhìn hoặc việc đọc hiểu. Người dùng có thể đọc khi con trỏ đứng yên hoặc thao tác bằng bàn phím, nên chỉ xem đây là dấu hiệu tương tác có giới hạn.
2. Không mặc nhiên. Hai hình thức có thể dùng cùng bộ thu, cùng mẫu thiên lệch hoặc cùng lỗi tái dựng. Cần kiểm tra nguồn dữ liệu và đối chiếu bằng cách khác như kiểm thử phép đo hoặc thử nhiệm vụ tự nguyện.
3. Che ở trình phát chỉ thay đổi điều người xem thấy, còn dữ liệu gốc có thể đã được gửi và lưu. Giảm tại nguồn chặn nội dung không cần thiết trước khi vào đường thu thập, sau đó vẫn phải xác minh nơi tiếp nhận và bản xuất.
4. Không. Các mục đích có rủi ro và phạm vi khác nhau; cần lựa chọn riêng phù hợp. Từ chối một hình thức không được làm mất chức năng cốt lõi trong thiết kế nghiên cứu của bài.
5. Vị trí nút có thể làm thay đổi ai được tính là đã thấy nút; điều kiện sau thay đổi tạo ra hai mẫu số không còn tương đương. Dùng kết quả trên toàn bộ tập đã phân nhóm làm chính, còn tỷ lệ sau hiển thị để chẩn đoán cơ chế.
6. Gọi là bằng chứng quan sát trước–sau, không tự nhận là nhân quả. Ghi nguồn người dùng, phiên bản, thời gian, sự cố, chất lượng đo, thay đổi lựa chọn tham gia và các cách giải thích cạnh tranh để người đọc đánh giá giới hạn.

</details>

## Checklist nghiệm thu

- [ ] Ghi được quyết định cần hỗ trợ, giả thuyết chính và ít nhất một giải thích cạnh tranh trước khi bật bộ thu.
- [ ] Định nghĩa đơn vị phiên/người, hiển thị, thành công, cửa sổ theo dõi và mẫu số cho từng tỷ lệ; thử cả nhấp trước ngưỡng hiển thị.
- [ ] Tách các lựa chọn tổng hợp, heatmap, replay và liên hệ phù hợp mục đích; kiểm thử không có dữ liệu nghiên cứu gửi trước lựa chọn tương ứng.
- [ ] Từ chối vẫn dùng được chức năng cốt lõi; rút lựa chọn dừng dữ liệu mới và kích hoạt quy trình xử lý dữ liệu cũ đã công bố.
- [ ] Kiểm tra bằng dữ liệu mẫu rằng tên, nội dung nhập, thông báo động, URL và trường nhúng ngoài phạm vi không vào dữ liệu gửi/lưu/bản xuất.
- [ ] Xác minh rời màn hình được phép sẽ dừng thu; có người chịu trách nhiệm và cơ chế dừng khi lỗi an toàn xảy ra.
- [ ] Phân biệt phiên bản, bố cục, trạng thái giao diện; kiểm tra khả dụng bàn phím và trường hợp phóng to thay vì chỉ dựa vào nhấp.
- [ ] Ghi tập lấy mẫu, số chọn/xem được/bị loại và lý do; không suy rộng mẫu replay tự nguyện thành mọi khách hàng.
- [ ] Tách quan sát khỏi diễn giải trong phiếu phát hiện; nêu giới hạn và không gọi so sánh trước–sau là bằng chứng nhân quả.
- [ ] Chốt chỉ số chính, chỉ số bảo vệ và quy tắc quyết định trước thử nghiệm; không triển khai rộng chỉ vì tỷ lệ nhấp tăng.
- [ ] Phân quyền người xem, kiểm tra ô tổng hợp nhỏ, hạn chế xuất/chia sẻ và xác minh phạm vi xử lý của dịch vụ bên ngoài nếu có.
- [ ] Xác nhận mốc xóa bản ghi, xử lý nơi xuất/bản sao và thu hồi quyền tạm; giữ quyết định tổng hợp cần thiết thay vì toàn bộ replay.

## Những nguyên tắc cần mang vào công việc sản phẩm

- Mỗi phương pháp có vai trò: số liệu khoanh vùng, replay quan sát chuỗi, nghiên cứu trực tiếp kiểm tra cách hiểu, thử nghiệm đánh giá tác động.
- Hành vi quan sát được, diễn giải về ý định và kết luận nhân quả là ba tầng khác nhau. Ghi rõ tầng bằng chứng đang có.
- Luôn ghi mẫu số, phiên bản, phân khúc, lựa chọn tham gia và chất lượng bản ghi trước khi đọc màu sắc hoặc kể câu chuyện từ replay.
- Chỉ thu dữ liệu cần thiết, theo mục đích minh bạch và lựa chọn tham gia phù hợp; che từ nguồn, giới hạn quyền xem, có thời hạn xóa và cơ chế dừng thực sự.
- Phát hiện phải dẫn tới một quyết định hoặc một câu hỏi kiểm chứng cụ thể. Nếu chưa biết quyết định nào sẽ thay đổi, hãy thu hẹp câu hỏi trước khi tăng mức quan sát.

## Tài liệu tham khảo

Các tài liệu sản phẩm dưới đây giúp tra cách công cụ hoạt động; tính năng che hoặc xin đồng ý không tự chứng minh một nghiên cứu đã phù hợp mọi yêu cầu. Với nguồn dẫn về trang gốc, tìm đúng chuyên mục được nêu thay vì mặc định một cấu hình chung cho mọi sản phẩm.

1. [Microsoft Learn — Microsoft Clarity](https://learn.microsoft.com/en-us/clarity/): Tra các mục recordings, heatmaps và masking để đối chiếu cách tái dựng phiên, đọc bản đồ và giới hạn che dữ liệu.
2. [Matomo — tài liệu Heatmaps & Session Recording](https://matomo.org/): Tại tài liệu chính thức, tra hướng dẫn Heatmaps & Session Recording và quyền riêng tư để kiểm tra phạm vi ghi, cấu hình loại trừ và cách diễn giải mẫu.
3. [W3C — Privacy Principles](https://www.w3.org/TR/): Tra văn bản Privacy Principles trong danh mục W3C, đặc biệt giảm dữ liệu, giới hạn mục đích và quyền kiểm soát của cá nhân khi thiết kế nghiên cứu.
4. [W3C — Web Content Accessibility Guidelines 2.2](https://www.w3.org/TR/WCAG22/): Tra các tiêu chí về bàn phím, tiêu điểm và tên/vai trò/giá trị để kiểm tra tác động của thay đổi giao diện ngoài bản đồ nhấp.
