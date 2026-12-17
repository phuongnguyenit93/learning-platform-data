# Lựa chọn nền tảng, đối tượng người chơi và phạm vi dự án

> **Trọng tâm bài học:** quyết định nền tảng từ người chơi, bối cảnh và điều cần kiểm chứng, thay vì từ công cụ đang phổ biến. **Nguyên tắc cốt lõi:** giữ được một vòng chơi có ý nghĩa trên thiết bị mục tiêu, đồng thời dành đủ năng lực kiểm thử và sửa lỗi trước khi mở rộng phạm vi.

## Mục tiêu học tập

- Phân biệt nền tảng chạy game, thiết bị đầu vào, engine và kênh phân phối.
- Viết mô tả người chơi theo nhu cầu, kinh nghiệm và bối cảnh sử dụng thay vì chỉ theo tuổi.
- Dùng điều kiện loại và bảng so sánh để chọn nền tảng chính cho một nguyên mẫu.
- Chuyển mục tiêu trải nghiệm thành các tính năng, giới hạn và tiêu chí nghiệm thu cụ thể.
- Lập một phạm vi có dự phòng, nhận diện phần phát sinh khi thêm thiết bị hoặc nhiều người chơi.

## 1. Bốn quyết định có liên quan nhưng không đồng nhất

Một đề xuất như “làm game Unity cho điện thoại rồi đưa lên cửa hàng” đang ghép nhiều quyết định khác nhau. Trước khi đánh giá tính khả thi, cần tách chúng ra.

| Quyết định | Câu hỏi cần trả lời | Ví dụ |
| :--- | :--- | :--- |
| Nền tảng thực thi | Bản game sẽ chạy trong môi trường nào? | Trình duyệt desktop, Windows native, Android native |
| Cấu hình thiết bị và đầu vào | Người chơi nhìn, điều khiển và nghe bằng gì? | Laptop 1366 × 768, bàn phím/chuột, có thể tắt âm thanh |
| Công nghệ xây dựng | Nhóm dùng gì để hiện thực và xuất bản game? | Engine, thư viện đồ họa, ngôn ngữ, công cụ nội dung |
| Kênh phân phối | Người chơi nhận bản game bằng đường nào? | Trang web của nhóm, gói tải xuống, cửa hàng ứng dụng |

“Web” không tự đồng nghĩa với “điện thoại”; một bản web có thể chỉ được kiểm thử và hỗ trợ trên máy tính. “Đa nền tảng” của công cụ cũng không đồng nghĩa với việc một bản game đã đạt chất lượng trên tất cả thiết bị mà công cụ có thể xuất tới.

Tương tự, **2D hay 3D là lựa chọn biểu diễn và thiết kế không gian**, không phải tên nền tảng. Một game 2D vẫn có thể nặng vì tài nguyên, hiệu ứng hoặc số lượng đối tượng. Một game 3D nhỏ có thể phù hợp với một cấu hình cụ thể, nhưng cần bằng chứng từ bản chạy thử chứ không thể kết luận bằng số chiều.

### Nền tảng chính và nền tảng có thể xem xét sau

Với dự án đầu tiên, nên xác định một **tổ hợp hỗ trợ chính** đủ rõ:

```text
Môi trường chạy: trình duyệt trên laptop Windows
Đầu vào chính: bàn phím; có nút điều hướng bấm bằng chuột
Cửa sổ thử nhỏ nhất: 1280 × 720
Âm thanh: không bắt buộc để hoàn thành vòng chơi
Kết nối: cần để tải lần đầu; không có tính năng online trong ván
Kênh nhận bản thử: một liên kết HTTPS
```

Đây là một hồ sơ thử nghiệm minh họa, không phải cấu hình tối thiểu chung cho mọi game. Khi nghiệm thu, cần ghi phiên bản bản dựng, trình duyệt, hệ điều hành, thiết bị và điều kiện mạng thực sự đã dùng. “Chạy được trên máy của lập trình viên” chỉ là một bằng chứng, chưa phải tuyên bố hỗ trợ rộng rãi.

## 2. Xác định người chơi bằng hành vi và bối cảnh

“Dành cho tất cả mọi người” không giúp nhóm quyết định kích thước chữ, thời lượng một lượt hay mức hướng dẫn. “Dành cho người trẻ” cũng chưa cho biết họ dùng thiết bị gì hoặc có quen điều khiển game hay không.

Một hồ sơ người chơi hữu ích trả lời ít nhất năm nhóm câu hỏi:

| Nhóm thông tin | Điều cần mô tả | Hệ quả thiết kế có thể kiểm chứng |
| :--- | :--- | :--- |
| Nhu cầu | Họ muốn thư giãn, giải câu đố, thể hiện kỹ năng hay chơi cùng bạn? | Chọn thử thách và loại phản hồi phù hợp |
| Kinh nghiệm | Họ có quen camera 3D, tổ hợp phím hoặc quy ước của thể loại không? | Quyết định hướng dẫn, nhịp tăng độ khó |
| Hoàn cảnh | Chơi ngắn ở nơi công cộng hay chơi dài tại nhà? | Tạm dừng, lưu tiến trình, độ dài một màn |
| Điều kiện sử dụng | Thiết bị, kết nối, không gian màn hình, khả năng cài đặt? | Giới hạn bản dựng và phương thức phân phối |
| Khả năng tiếp cận | Có thể dùng bàn phím, phân biệt màu, nghe tín hiệu hoặc đọc chữ nhỏ không? | Nhiều cách truyền thông tin, điều chỉnh điều khiển và hiển thị |

Không suy toàn bộ các thông tin này từ tuổi, giới tính hoặc một nhãn “casual/hardcore”. Hai người cùng độ tuổi có thể có mức quen game và nhu cầu hoàn toàn khác nhau. Một người chơi thành thạo trên máy tính cũng có thể chưa quen điều khiển chạm.

### Viết giả thuyết người chơi có thể kiểm tra

Mẫu diễn đạt gọn:

> Người chơi chính là **[nhóm có bối cảnh cụ thể]**, muốn **[kết quả trải nghiệm]** khi **[hoàn cảnh]**, sử dụng **[thiết bị và đầu vào]**. Họ đã biết **[kiến thức/điều khiển]** nhưng chưa chắc biết **[quy ước cần hướng dẫn]**.

Ví dụ giả định:

> Người chơi chính là người học tại một câu lạc bộ, có khoảng năm phút giữa hai hoạt động và muốn giải một câu đố ngắn trên laptop. Họ quen bấm nút trên web nhưng chưa chắc hiểu WASD hay ký hiệu của game. Họ có thể đang tắt âm thanh và cần rời chỗ bất kỳ lúc nào.

Từ mô tả này có thể rút ra những quyết định cụ thể:

- Không yêu cầu ghi nhớ tổ hợp phím để bắt đầu.
- Nút “Chơi”, “Làm lại” và hướng dẫn có nhãn rõ ràng.
- Một màn có điểm kết thúc nhìn thấy được, không cần phiên chơi liên tục dài.
- Thông tin quan trọng vẫn có thể hiểu khi tắt âm thanh.
- Không tạo áp lực thời gian chỉ để làm game có vẻ hấp dẫn hơn.

Đây là **suy luận thiết kế từ giả thuyết**, không phải kết quả nghiên cứu đã xác nhận. Trước khi chốt, cho một nhóm nhỏ người phù hợp thử bản rất đơn giản và quan sát họ có hiểu mục tiêu, thao tác và phản hồi không. Một số người thử thuận tiện giúp phát hiện vấn đề sớm, nhưng không đại diện thống kê cho toàn bộ thị trường.

### Người chơi chính không phải người duy nhất được quan tâm

Chọn một nhóm chính giúp ra quyết định khi các nhu cầu xung đột; nó không phải lý do loại bỏ những cải thiện ít tốn kém như chữ dễ đọc hoặc ký hiệu đi kèm màu. Cũng không nên tuyên bố game “tiếp cận được với mọi người” chỉ vì có vài tùy chọn.

Ví dụ, biểu tượng và chữ đi kèm màu giúp khi khó phân biệt màu; chúng chưa đủ để người không nhìn được màn hình chơi game. Tài liệu [XAG 103 về các kênh tín hiệu bổ sung](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-103-additional-cues) phân biệt việc bổ sung dấu hiệu thị giác với việc cung cấp thêm một kênh cảm giác khác. Khi lập phạm vi, hãy ghi rõ nhu cầu nào đã được hỗ trợ, nhu cầu nào chưa được kiểm thử và giới hạn của bản thử.

## 3. Đánh giá nền tảng qua toàn bộ đường đi của người chơi

Đừng chỉ hỏi nền tảng có hiển thị được cảnh game hay không. Hãy đi theo chuỗi từ lúc người chơi nhận bản game đến khi kết thúc hoặc quay lại.

### 3.1. Tiếp cận và khởi động

- Người chơi mở liên kết, tải gói hay cài ứng dụng?
- Họ có quyền thực hiện các bước đó trên thiết bị đang dùng không?
- Nếu quá trình tải lâu, họ có nhận ra game đang làm gì không?
- Sau khi cập nhật, làm thế nào để biết người thử đang chạy đúng bản?

Một nguyên mẫu có thể mất rất ít thời gian phát triển nhưng mất nhiều công sức hỗ trợ nếu từng người thử phải cài một môi trường phức tạp. Ngược lại, một game cần tính năng hệ điều hành cụ thể có thể không phù hợp với đường phân phối bằng trình duyệt. Cần so theo bối cảnh, không xếp một nền tảng luôn tốt hơn nền tảng khác.

### 3.2. Điều khiển và hiển thị

| Điều kiện | Rủi ro nếu thiết kế mặc định sai | Việc cần thử sớm |
| :--- | :--- | :--- |
| Chuột và bàn phím | Dùng thao tác rê chuột nhưng không có cách thực hiện tương đương khi không dùng chuột | Đi qua menu và hoàn thành một lượt bằng đầu vào đã cam kết |
| Màn hình cảm ứng | Ngón tay che nội dung; không có trạng thái hover như chuột | Chạm trên thiết bị thật, kiểm tra tầm với và bấm nhầm |
| Tay cầm | Menu không có focus rõ; lời nhắc hiển thị phím không đúng | Từ màn hình đầu đến chơi lại mà không cần đổi thiết bị |
| Cửa sổ nhỏ | Chữ, nút hoặc vùng chơi bị cắt | Chạy tại kích thước cửa sổ thấp nhất được hỗ trợ |
| Không thể nghe âm thanh | Mất hướng dẫn, cảnh báo hoặc kết quả hành động | Tắt toàn bộ âm thanh và thử các tình huống quan trọng |

Cùng là trình duyệt nhưng đầu vào khác nhau vẫn cần thiết kế và kiểm thử riêng. [MDN: Implementing game control mechanisms](https://developer.mozilla.org/en-US/docs/Games/Techniques/Control_mechanisms) mô tả các cơ chế như cảm ứng, chuột/bàn phím và gamepad. Không nên suy từ việc một trình duyệt mở được trang rằng người chơi đã điều khiển được toàn bộ game.

### 3.3. Tài nguyên, hiệu năng và gián đoạn

Đánh giá trên một **cấu hình đại diện yếu trong phạm vi hỗ trợ**, không chỉ trên máy nhanh nhất của nhóm. Cần xem thời gian khởi động, độ đáp ứng của thao tác, kích thước bản tải và hành vi khi mất focus hoặc quay lại ứng dụng.

Các quyết định về nội dung cũng tác động đến khả năng chạy:

- Thêm nhiều texture và âm thanh có thể tăng tải và bộ nhớ, dù luật chơi không thay đổi.
- Thêm màn chơi không chỉ là chép bản đồ; còn phải thiết kế, kiểm tra khả năng hoàn thành và cân bằng nhịp học.
- Vật lý, AI hoặc hiệu ứng phức tạp làm tăng số tình huống phải đo và thử.
- Một game hoạt động khi online không tự bảo đảm tiếp tục được khi mất mạng.

Ví dụ, [tài liệu xuất Web của Godot](https://docs.godotengine.org/en/stable/tutorials/export/exporting_for_web.html) nêu các yêu cầu của bản xuất và giới hạn cần xem xét trong trình duyệt. Đây là lý do phải thử **bản xuất thật** của công nghệ đã chọn từ sớm, thay vì chỉ chạy bên trong editor. Khi dùng tài liệu có nhãn `stable`, đối chiếu với phiên bản engine mà dự án thực sự khóa, vì tài liệu và khả năng xuất có thể thay đổi.

## 4. Chọn nền tảng bằng điều kiện loại trước, chấm điểm sau

Một bảng điểm không được dùng để che đi điều kiện bắt buộc bị vi phạm. “Điểm đồ họa cao” không bù được việc người chơi không có thiết bị cần thiết.

### Bước 1: Ghi điều kiện không thể thương lượng

Ví dụ cho một bản thử ở câu lạc bộ:

```text
G1. Hoàn thành vòng chơi bằng thiết bị laptop hiện có.
G2. Không cần quyền quản trị hoặc cài thêm công cụ phát triển.
G3. Nhóm có thể tạo và kiểm tra bản phân phối trong tuần đầu.
G4. Hoàn thành mục tiêu và hiểu kết quả khi tắt âm thanh.
```

G2 chưa tự cấm mọi gói tải xuống: một gói chạy độc lập có thể phù hợp hoặc có thể bị chính sách thiết bị chặn. Phải xác minh đúng điều kiện của nơi thử, không suy từ chữ “không cần cài”. Nếu người dùng yêu cầu **chỉ mở liên kết, tuyệt đối không tải tệp thực thi**, hãy ghi điều kiện đó thành một gate khác và loại phương án không đáp ứng.

### Bước 2: Loại ứng viên có bằng chứng không đáp ứng

| Ứng viên | Kết quả gate trong tình huống giả định | Xử lý |
| :--- | :--- | :--- |
| Web trên laptop | Còn khả thi; cần chứng minh bằng bản xuất tối giản | Giữ để đánh giá |
| Windows chạy độc lập từ gói tải xuống | Còn khả thi nếu máy thử cho phép chạy gói đó | Xác minh chính sách trước khi giữ |
| Android native | Không đáp ứng G1 vì thiết bị thử đã chốt là laptop | Không chấm điểm tiếp cho phiên thử này |

Một câu trả lời “chưa biết có đáp ứng không” là **rủi ro cần thử**, không phải PASS. Chỉ đưa phương án vào quyết định cuối sau khi có kết quả.

### Bước 3: So sánh các phương án đã vượt gate

Bảng dưới là **đánh giá giả định của nhóm cho ví dụ**, không phải số liệu đo về các nền tảng hoặc lời khuyên chung. Giả định cả hai ứng viên đã vượt gate và nhóm có khả năng xây bản đơn giản cho cả hai.

Quy ước: 1 là ít thuận lợi, 5 là thuận lợi trong đúng bối cảnh này. Mỗi mức điểm cần có lý do; tổng trọng số bằng 100%.

| Tiêu chí | Trọng số | Web laptop | Windows độc lập |
| :--- | ---: | ---: | ---: |
| Phù hợp cơ chế và đầu vào | 30% | 5 | 4 |
| Thuận tiện đưa bản thử tới nhóm người chơi | 25% | 4 | 4 |
| Năng lực hiện có của nhóm | 20% | 4 | 3 |
| Khả năng kiểm thử trong phạm vi thiết bị | 15% | 4 | 3 |
| Mức đơn giản của triển khai và vận hành | 10% | 4 | 5 |
| **Điểm có trọng số** | **100%** | **4,30** | **3,75** |

Cách tính cho Web:

```text
5 × 0,30 + 4 × 0,25 + 4 × 0,20 + 4 × 0,15 + 4 × 0,10 = 4,30
```

Điểm giúp làm rõ lý do, không biến phán đoán thành sự thật khách quan. Ví dụ, điểm triển khai của Windows cao hơn vì nhóm giả định việc gửi một gói đã kiểm chứng phù hợp hơn việc vận hành nơi lưu trữ web; nếu giả định đổi, điểm phải đổi. Nếu hai phương án gần nhau, thử nhanh phần bất định quan trọng nhất thay vì tranh luận về chênh lệch một vài phần trăm.

### Bước 4: Ghi cả điều kiện xem xét lại

Quyết định cần có dạng:

> Chọn Web laptop cho bản thử này vì cơ chế theo lượt phù hợp đầu vào hiện có và thuận tiện quan sát người chơi qua một liên kết. Xem xét lại nếu bản xuất tối giản không chạy ổn trên máy thử, hoặc nơi thử chặn đường phân phối đã chọn. Không tự chuyển sang điện thoại chỉ vì công cụ có tùy chọn xuất Android.

```mermaid
flowchart TD
    A["Mục tiêu trải nghiệm và người chơi chính"] --> B["Thiết bị, đầu vào và bối cảnh"]
    B --> C["Điều kiện bắt buộc"]
    C --> D{"Ứng viên vượt đủ gate?"}
    D -->|"Không"| E["Loại hoặc đổi giả định có chủ đích"]
    D -->|"Chưa rõ"| F["Thử rủi ro bằng bản nhỏ"]
    F --> D
    D -->|"Có"| G["So sánh đánh đổi và chọn nền tảng chính"]
    G --> H["Chốt phạm vi và tiêu chí nghiệm thu"]
    H --> I["Thử với thiết bị và người chơi đại diện"]
    I --> J{"Bằng chứng phù hợp giả thuyết?"}
    J -->|"Chưa"| E
    E --> B
    J -->|"Có"| K["Giữ quyết định cho mốc hiện tại"]
```

## 5. Chuyển mục tiêu trải nghiệm thành phạm vi

Phạm vi không chỉ là “có bao nhiêu màn”. Nó gồm tính năng, nội dung, chất lượng và những tổ hợp phải hỗ trợ.

### 5.1. Phạm vi theo chiều sâu và chiều rộng

- **Chiều sâu của vòng chơi:** người chơi có mục tiêu, hành động, hệ quả, phản hồi và cách kết thúc hoặc chơi lại.
- **Chiều rộng nội dung:** số màn, nhân vật, loại vật phẩm, chế độ hoặc nhánh cốt truyện.
- **Chiều rộng kỹ thuật:** nền tảng, phương thức nhập liệu, loại màn hình, cấu hình thiết bị.
- **Cam kết vận hành:** tài khoản, lưu dữ liệu, cập nhật, máy chủ, hỗ trợ sau phát hành.

Với nguyên mẫu học tập, giảm chiều rộng thường an toàn hơn cắt mất mắt xích cốt lõi. Một màn có thể đủ chứng minh cơ chế; mười màn nhưng không có thông báo thắng hoặc cách chơi lại vẫn chưa tạo thành vòng thử hữu ích.

### 5.2. Phân chia thành ba lớp rõ ràng

| Lớp | Ý nghĩa | Ví dụ cho game câu đố theo lượt |
| :--- | :--- | :--- |
| Bắt buộc cho giả thuyết | Không có thì không kiểm chứng được mục tiêu | Di chuyển, luật ô hợp lệ, mục tiêu, thắng/thua, làm lại |
| Hỗ trợ kiểm chứng | Giúp quan sát hoặc tránh nhầm lẫn | Hướng dẫn ngắn, ký hiệu trạng thái, mã bản dựng |
| Chưa làm ở mốc này | Không cần cho câu hỏi đang thử | Đăng nhập, bảng xếp hạng, đồng bộ đám mây, nhiều người chơi |

Không xếp “kiểm thử” hoặc “sửa lỗi khiến không thể hoàn thành màn” vào nhóm tùy chọn. Chúng là phần công việc cần để bản thử tạo ra bằng chứng đáng tin.

### 5.3. Tách tăng nội dung khỏi tăng hệ thống

Thêm một màn bằng hệ thống hiện có khác với thêm cơ chế mới. Cả hai đều có công sức kiểm tra, nhưng cơ chế mới còn ảnh hưởng quy tắc, giao diện, dữ liệu và các màn trước.

Đặc biệt, “thêm hai người chơi” không chỉ là thêm một nhân vật:

- Chơi cùng máy có thể cần phân chia đầu vào, camera và thông tin cho từng người.
- Chơi qua mạng cần giải quyết vòng đời phiên, độ trễ, mất kết nối và quyền quyết định trạng thái.
- Chơi chéo nhiều loại thiết bị thêm khác biệt đầu vào và ma trận tương thích.

Không mặc định thêm cả ba khi người đề xuất chỉ nói “muốn chơi với bạn”. Trước tiên xác định điều họ muốn kiểm chứng là hợp tác, đối kháng, cùng chỗ hay từ xa.

## 6. Dự toán bằng năng lực thực có, không bằng lịch lý tưởng

Một tháng không có nghĩa là toàn bộ thời gian trong tháng đều dành cho dự án. Hãy ghi số giờ mà từng người thực sự cam kết và tách phần dự phòng.

```text
Năng lực danh nghĩa = tổng giờ cam kết của tất cả thành viên
Năng lực dùng để lập kế hoạch = năng lực danh nghĩa − phần dự phòng
```

Ví dụ giả định: hai người, mỗi người 10 giờ/tuần, trong bốn tuần:

```text
Tổng giờ cam kết: 2 × 10 × 4 = 80 giờ
Dự phòng: 20% × 80 = 16 giờ
Khối lượng chủ động nhận: 80 − 16 = 64 giờ
```

20% chỉ là quy ước của ví dụ, không phải tỷ lệ đúng cho mọi dự án. Công nghệ mới, dữ liệu chưa rõ hoặc phụ thuộc bên ngoài có thể cần dự phòng khác. Nếu ước lượng ban đầu đã vượt 64 giờ, đừng coi 16 giờ dự phòng là “còn trống để thêm tính năng”. Nó dành cho sai số, lỗi và các điều kiện chưa biết.

Ngoài tổng giờ, phải xét **nút thắt kỹ năng và thứ tự phụ thuộc**. Không thể tự động hoàn thành sớm gấp đôi chỉ vì có hai người. Nếu chỉ một người biết xuất bản, phần đó không trở thành song song bằng cách chia đôi con số. Một màn cần tích hợp điều khiển trước khi người thử đánh giá được lối chơi; lịch phải dành chỗ cho chuỗi phụ thuộc này.

Ước lượng nên gắn với đầu ra kiểm tra được, chẳng hạn “bản xuất mở trên máy thử và ghi nhận kết quả”, thay vì một việc mơ hồ như “nghiên cứu nền tảng”. Một thử nghiệm kỹ thuật có giới hạn thời gian được dùng để trả lời một câu hỏi, không phải để âm thầm xây luôn cả sản phẩm.

## 7. Sản phẩm mẫu: hồ sơ quyết định cho nguyên mẫu “Đường về trạm”

Toàn bộ nhân vật, dữ kiện, giờ công và ngưỡng trong phần này là **tình huống học tập giả định**, chưa phải kết quả triển khai hoặc thử người dùng. Đầu ra cần làm là một quyết định có thể kiểm chứng, không phải cam kết phát hành thương mại.

### 7.1. Đầu vào và câu hỏi cần trả lời

Nhóm có hai người, mỗi người cam kết 10 giờ/tuần trong bốn tuần. Cả hai đã làm giao diện 2D cơ bản; một người từng xuất một bản web đơn giản. Có hai laptop Windows để kiểm thử, chưa có bộ thiết bị cảm ứng để cam kết hỗ trợ mobile.

Người thử dự kiến sử dụng laptop ở câu lạc bộ, có khoảng năm phút rảnh, không nhất thiết đeo tai nghe và không cần kỹ năng phản xạ nhanh. Họ có thể được phép mở một liên kết hoặc chạy gói đã được nơi thử chấp thuận; nhóm phải xác minh điều này trước phiên.

**Giả thuyết trải nghiệm:** một câu đố theo lượt với thông tin rõ ràng sẽ khiến người chơi cân nhắc đường đi, thay vì bấm thử ngẫu nhiên vì không hiểu luật.

**Câu hỏi của mốc bốn tuần:** người chơi mới có thể hiểu mục tiêu và đưa ra lựa chọn đường đi có chủ đích trong một màn ngắn không?

### 7.2. Luật đủ cụ thể để biết mình đang thu hẹp cái gì

- Mỗi màn là lưới 5 × 5, có ô trống, tường, vị trí xuất phát, một sao và trạm đích.
- Mỗi lượt chọn một trong bốn hướng; chỉ di chuyển tới ô kề theo cạnh.
- Đi vào tường hoặc ra ngoài lưới bị từ chối, không tiêu tốn lượt.
- Mỗi di chuyển hợp lệ tiêu tốn một lượt. Khi tới ô sao, trạng thái “đã lấy sao” được bật.
- Đứng trên trạm khi đã có sao là thắng. Nếu di chuyển cuối cùng đưa tới điều kiện đó thì thắng được xét **trước** điều kiện hết lượt.
- Nếu hết lượt mà chưa thắng thì kết thúc màn ở trạng thái thua.
- Không chạy đếm ngược theo thời gian thực. Người chơi có thể đọc và suy nghĩ giữa hai lượt.
- “Làm lại” đưa màn về trạng thái bắt đầu, bao gồm vị trí, sao và số lượt.

Mỗi màn phải có dữ liệu khởi tạo, số lượt và ít nhất một đường giải hợp lệ đã được kiểm tra. Với bản này, ba màn có thể dùng giới hạn lượt khác nhau; không dùng một con số tùy tiện cho mọi bản đồ mà chưa kiểm tra đường giải.

Các luật này không nhằm dạy thuật toán tìm đường ở bài hiện tại. Chúng làm rõ phần vòng chơi phải giữ nguyên khi giảm nội dung hoặc đổi cách trình bày.

### 7.3. Bản quyết định hoàn chỉnh tại mốc bắt đầu

```text
Mã quyết định: DVTR-PROTOTYPE-01
Trạng thái: chấp nhận có điều kiện cho nguyên mẫu bốn tuần

Người chơi chính:
Người học tại câu lạc bộ, quen thao tác web thông thường, có khoảng năm phút,
dùng laptop, có thể tắt âm thanh và chưa chắc biết quy ước điều khiển game.

Nền tảng chính:
Web trên laptop Windows. Chốt danh sách trình duyệt và phiên bản đã thử
trong biên bản kiểm tra bản dựng, không tuyên bố mọi trình duyệt đều được hỗ trợ.

Phương thức phân phối:
Liên kết HTTPS từ nơi lưu trữ được nhóm và nơi thử chấp thuận.
Không yêu cầu tài khoản hoặc cài thêm môi trường phát triển.

Đầu vào:
Phím mũi tên và bốn nút có nhãn hướng; cả hai điều khiển cùng hành động luật chơi.
Không có thao tác giữ nhiều phím hoặc hover bắt buộc.

Phạm vi phải có:
Một vòng chơi theo luật đã mô tả; ba màn 5 × 5 đã có đường giải;
hướng dẫn ngắn; trạng thái sao, số lượt; thắng/thua; làm lại;
thông báo có chữ; ký hiệu không dựa riêng vào màu; mã bản dựng.

Không làm ở mốc này:
Điều khiển cảm ứng được hỗ trợ chính thức, tay cầm, 3D, multiplayer,
đăng nhập, tiền tệ, bảng xếp hạng, lưu đám mây, mua bán hoặc quảng cáo.
Không cam kết tải lần đầu khi không có mạng hoặc khôi phục tiến trình sau khi đóng trang.

Giới hạn năng lực:
80 giờ cam kết, nhận tối đa 64 giờ công việc chủ động; 16 giờ dự phòng.

Điều kiện tiếp tục:
Bản xuất tối giản chạy và nhận đầu vào trên cả hai laptop thử.
Đường phân phối được phép sử dụng tại nơi thử.

Điều kiện mở lại quyết định:
Bản xuất không đáp ứng trên thiết bị đã chốt; không được mở đường phân phối;
hoặc quan sát cho thấy người chơi không có bối cảnh laptop như giả định.
```

### 7.4. Kế hoạch 64 giờ gắn với đầu ra

| Gói công việc | Giờ dự kiến | Đầu ra để xác nhận hoàn thành |
| :--- | ---: | :--- |
| Thử xuất bản và điều kiện thiết bị | 8 | Cảnh tối giản tải được, nhận thao tác và có biên bản trên hai laptop |
| Lõi luật và chuyển trạng thái | 10 | Di chuyển, sao, lượt, thắng/thua và làm lại đúng các ca đã định |
| Giao diện, điều khiển, thông báo | 12 | Người thử thao tác toàn bộ vòng chơi bằng từng cách nhập đã cam kết |
| Ba màn và hướng dẫn | 8 | Mỗi màn có dữ liệu, đường giải, giới hạn lượt và mục đích học rõ |
| Hình ảnh và phản hồi âm thanh đơn giản | 6 | Bộ ký hiệu nhất quán; chơi tắt tiếng không mất thông tin thiết yếu |
| Chơi thử, ghi nhận và sửa lỗi | 12 | Kết quả quan sát, lỗi ảnh hưởng vòng chơi và kết quả kiểm tra lại |
| Đóng gói bản thử và hướng dẫn bàn giao | 8 | Liên kết đúng bản, mã phiên bản, cách mở và giới hạn hỗ trợ |
| **Tổng chủ động** | **64** | **Không lấy thêm tính năng từ 16 giờ dự phòng** |

Gói thử xuất bản được thực hiện sớm. Nếu không thể đưa cảnh đơn giản tới máy mục tiêu, nhóm chưa có cơ sở để dành phần lớn thời gian cho nội dung. Các công việc còn lại có thể chia giữa hai người, nhưng phải có các mốc tích hợp, không đợi tới ngày cuối mới ghép luật, giao diện và tài nguyên.

### 7.5. Tiêu chí nghiệm thu và bằng chứng cần nộp

**Bằng chứng kỹ thuật và chức năng:**

1. Mở đúng liên kết bản thử trên cả hai laptop, ghi bản dựng và môi trường; từ màn hình đầu có thể bắt đầu chơi.
2. Mỗi màn có đường giải hợp lệ; đi vào tường không mất lượt; di chuyển cuối cùng đồng thời đủ điều kiện thắng không bị ghi thành thua.
3. Sau thắng hoặc thua, hành động di chuyển không làm thay đổi kết quả; “Làm lại” khôi phục đúng trạng thái ban đầu.
4. Hoàn thành một lượt bằng phím và một lượt bằng các nút hướng; giao diện không cắt thông tin tại cửa sổ 1280 × 720.
5. Tắt âm thanh vẫn đọc được mục tiêu, hành động bị từ chối, trạng thái sao và kết quả màn.

**Bằng chứng về giả thuyết trải nghiệm:**

- Tổ chức một lượt thử thăm dò với sáu người phù hợp hồ sơ, dùng cùng bản dựng và cùng hướng dẫn mở đầu.
- Mục tiêu nội bộ là ít nhất năm người bắt đầu được màn đầu mà không cần hướng dẫn riêng về điều khiển và giải thích lại đúng “lấy sao rồi về trạm”.
- Sau màn, hỏi người chơi vì sao chọn một đoạn đường; ghi họ có dự đoán hệ quả hay chỉ thử ngẫu nhiên.
- Ghi riêng thời gian, thao tác nhầm, chỗ cần trợ giúp và câu trả lời; không gộp tất cả thành một nhãn “thích game”.

Ngưỡng năm trên sáu là quyết định cho bản thử nhỏ này, **không phải bằng chứng thống kê rằng thị trường sẽ đón nhận game**. Nếu không đạt, phân tích xem giả thuyết về người chơi, cách hướng dẫn, luật hoặc nền tảng có sai không. Không tự kết luận phải thêm nhiều màn hoặc nâng chất lượng đồ họa.

Đầu ra bàn giao là bản quyết định, bản thử có mã phiên bản, danh sách môi trường đã kiểm tra, kết quả từng ca chức năng và bản ghi quan sát đã loại bỏ thông tin không cần cho việc đánh giá. Các tài liệu này phải phân biệt rõ mục tiêu đặt ra với kết quả thực sự đã đo.

### 7.6. Bốn lựa chọn thiết kế quan trọng và lý do

- **Chọn theo lượt thay vì thời gian thực:** phù hợp phiên chơi dễ bị gián đoạn, giúp quan sát quyết định đường đi và giảm sự nhầm lẫn giữa không hiểu luật với phản xạ chậm. Đây là lựa chọn cho giả thuyết của ví dụ, không phải khẳng định game theo lượt luôn tốt hơn.
- **Giữ hai cách nhập trên cùng hành động:** phím và nút hướng đều tạo lệnh di chuyển tương đương. Luật không được viết thành hai phiên bản dễ lệch nhau chỉ vì có hai giao diện nhập.
- **Ba màn thay vì nhiều hệ thống:** đủ để thử việc học luật rồi áp dụng vào tình huống khác, nhưng chưa kéo theo tài khoản, máy chủ hoặc nội dung dài. Mỗi màn mới vẫn phải được giải và kiểm thử.
- **Giữ âm thanh là kênh bổ sung:** bối cảnh có thể tắt tiếng, nên âm thanh không được là bằng chứng duy nhất rằng đã nhận sao hoặc đã thua. Điều này chưa đồng nghĩa bản thử hỗ trợ mọi nhu cầu tiếp cận.

### 7.7. Nhánh ngoại lệ và cách thay đổi có kiểm soát

**Ngoại lệ A: bản Web không chạy được trên một laptop đã chốt.** Trước hết xác định đó là giới hạn môi trường, lỗi cấu hình bản xuất hay lỗi của game. Nếu không giải được trong khoảng thử kỹ thuật đã dành, mở lại quyết định. Có thể cân nhắc gói Windows đã được phép chạy; khi đó phải kiểm tra lại đường phân phối và bản xuất, không coi đó là đổi đuôi tệp.

**Ngoại lệ B: người thử thực tế chỉ có điện thoại.** Giả thuyết bối cảnh đã sai. Không ghi “hỗ trợ mobile” chỉ vì trang mở được trên máy của nhóm. Cần quyết định đổi nhóm người thử hay đổi nền tảng, đầu vào, kích thước giao diện và kế hoạch kiểm thử. Nếu không có năng lực kiểm chứng, ghi rõ chưa thể nhận cam kết đó.

**Ngoại lệ C: đến giữa dự án có đề xuất thêm chế độ online.** Đề xuất không phục vụ câu hỏi về đường đi theo lượt của mốc hiện tại, nên ghi vào danh sách xem xét sau. Nếu người có quyền quyết định muốn đổi mục tiêu, lập lại phạm vi và dự toán; không lén lấy dự phòng hoặc bỏ kiểm thử để giữ nguyên ngày giao.

**Ngoại lệ D: một màn không có đường giải trong giới hạn lượt.** Đó là lỗi nội dung đối với luật đã cam kết. Sửa dữ liệu hoặc thiết kế giới hạn lượt và kiểm tra lại; không để nguyên rồi diễn giải rằng người chơi chưa đủ giỏi.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả thường xuất hiện | Cách sửa cụ thể |
| :--- | :--- | :--- |
| Chọn engine trước rồi tìm lý do đưa game lên mọi nền tảng | Phải hỗ trợ nhiều tổ hợp chưa có thiết bị và người kiểm thử | Chốt người chơi, bối cảnh, gate và nền tảng chính trước; engine là phương án hiện thực |
| Dùng tuổi làm toàn bộ hồ sơ người chơi | Điều khiển, phiên chơi và độ khó không có cơ sở | Bổ sung nhu cầu, kinh nghiệm, thiết bị và tình huống sử dụng có thể quan sát |
| Cho ứng viên điểm tổng cao dù vi phạm điều kiện bắt buộc | Chọn được phương án người chơi không thể dùng | Loại bằng gate trước; chỉ chấm điểm các phương án còn khả thi |
| Ghi “đa nền tảng” nhưng chỉ kiểm tra trong editor | Lỗi bản xuất, đầu vào và hiển thị xuất hiện sát buổi thử | Xuất một lát cắt nhỏ ngay tuần đầu và thử trên cấu hình thật |
| Thêm màn, nhân vật hoặc online mà không sửa dự toán | Tăng công việc tích hợp và kiểm thử trong khi ngày giao vẫn giữ nguyên | Mỗi thay đổi phải nêu lý do, chi phí, phần bị bỏ và quyết định về mốc giao |
| Dùng hết giờ dự phòng để thêm tính năng | Không còn năng lực xử lý lỗi bắt buộc | Giữ dự phòng riêng; cắt phần tùy chọn hoặc giảm chiều rộng khi ước lượng tăng |
| Gọi vài nút tùy chọn là “tiếp cận toàn diện” | Người chơi bị cam kết sai về khả năng sử dụng | Ghi cụ thể các nhu cầu đã thử và giới hạn chưa hỗ trợ |
| Thấy người thử không hiểu luật thì thêm hiệu ứng hoặc nội dung | Chi phí tăng nhưng câu hỏi cốt lõi chưa được giải | Quan sát điểm hiểu sai, sửa lời nhắc hoặc quy tắc rồi thử lại cùng ca |

## Bài thực hành

### Bài 1. Viết lại đối tượng người chơi

Đề xuất ban đầu ghi: “Game giải đố cho mọi người, chơi lúc rảnh”. Bối cảnh bổ sung: người thử dùng laptop ở câu lạc bộ, mỗi lần có khoảng năm phút, có thể tắt tiếng và một số người chưa biết WASD.

Viết một mô tả người chơi chính từ ba đến năm câu. Từ đó đề xuất ba quyết định thiết kế có thể kiểm tra. Ghi thêm một điều chưa biết cần xác minh, không tự bịa thành kết quả quan sát.

### Bài 2. Dùng gate trước khi chấm điểm

Một phiên thử yêu cầu người chơi chỉ mở liên kết trên laptop được quản lý; không tải hoặc chạy tệp thực thi. Nhóm đang cân nhắc Web laptop, Windows tải xuống và Android native. Hãy lập bảng PASS/FAIL/chưa biết cho từng ứng viên theo yêu cầu này. Sau đó nêu hai việc vẫn cần kiểm tra đối với ứng viên được giữ lại.

### Bài 3. Giữ phạm vi trong năng lực

Dùng kế hoạch “Đường về trạm”: 80 giờ cam kết, 16 giờ dự phòng và 64 giờ công việc chủ động. Nhóm đề xuất thêm tính năng mới được ước lượng 14 giờ, chưa tính sai số; tổng công việc cũ chưa thay đổi.

Tính khối lượng chủ động mới. Nêu vì sao “vẫn thấp hơn 80 giờ” chưa đủ để chấp nhận. Đề xuất hai phương án thay đổi có kiểm soát, trong đó ít nhất một phương án giữ mốc bốn tuần.

### Bài 4. Quyết định khi bối cảnh thiết bị thay đổi

Một nhóm khác có tổng năng lực 60 giờ, giữ 12 giờ dự phòng và nhận 48 giờ công việc chủ động cho nguyên mẫu laptop. Trong 48 giờ đó, 36 giờ là luật, giao diện cơ bản, tích hợp và kiểm thử bắt buộc; 12 giờ còn lại dành cho các màn tùy chọn, có thể bỏ toàn bộ mà vẫn kiểm chứng được vòng chơi.

Nơi thử vừa xác nhận người chơi chỉ có hai điện thoại Android; gói thử được phép cài trước phiên. Yêu cầu mới là điều khiển chạm ở màn hình dọc, chơi không cần mạng sau khi cài và trở về đúng trạng thái khi ứng dụng tạm xuống nền rồi được mở lại. Chưa yêu cầu giữ tiến trình sau khi hệ điều hành kết thúc tiến trình ứng dụng.

Nhóm ước lượng các gói chuyển nền tảng **bổ sung**, không thay thế 36 giờ bắt buộc: điều khiển chạm 8 giờ; xuất gói và kiểm tra đường cài đặt 4 giờ; xử lý tạm xuống nền 6 giờ; kiểm thử trên hai điện thoại 6 giờ. Các ước lượng này là dữ kiện giả định của bài, chưa được phép giảm nếu không có bằng chứng mới.

Tính tổng trước và sau khi bỏ toàn bộ màn tùy chọn. Nộp một quyết định ngắn: có nhận yêu cầu mới trong năng lực hiện tại không, điều gì phải được lập lại kế hoạch, và ba ca nghiệm thu cụ thể cho cam kết điện thoại. Đừng đánh dấu PASS cho việc chưa thử.

<details>
<summary>Gợi ý đối chiếu Bài thực hành 1–4</summary>

**Bài 1:** có thể mô tả người chơi muốn một câu đố ngắn, dùng laptop trong giờ nghỉ, quen thao tác web nhưng chưa chắc biết điều khiển game và có thể tắt tiếng. Ba quyết định phù hợp là lời nhắc điều khiển rõ, một vòng chơi có điểm kết thúc ngắn và tín hiệu kết quả nhìn thấy được khi không có âm thanh. Một điều cần xác minh là chính sách mở liên kết của nơi thử hoặc việc người thử có thể dành đủ năm phút. Không được biến các giả định đó thành kết quả đã có.

**Bài 2:** Windows tải xuống FAIL vì trực tiếp vi phạm yêu cầu không chạy tệp thực thi; Android native FAIL vì không đáp ứng đường vào đã chốt trên laptop. Web laptop còn là ứng viên, nhưng chỉ được PASS đầy đủ sau khi chứng minh liên kết được mở và bản xuất chạy trong môi trường quản lý. Cần thử ít nhất đường phân phối thực và toàn bộ luồng đầu vào/hiển thị trên laptop đại diện. Khả năng của engine không thay cho kiểm tra này.

**Bài 3:** công việc chủ động mới là `64 + 14 = 78 giờ`. Nếu giữ tổng năng lực 80 giờ thì chỉ còn 2 giờ cho dự phòng, tức đã tiêu gần hết phần bảo vệ kế hoạch trước khi rủi ro xảy ra. Có thể giữ mốc bằng cách chưa nhận tính năng mới, hoặc thay thế ít nhất 14 giờ công việc thật sự có thể bỏ mà vẫn giữ vòng thử và chất lượng bắt buộc; không được cắt tùy tiện phần kiểm thử cốt lõi. Một phương án khác là đổi mốc hoặc tăng năng lực đã được xác nhận, rồi dự toán lại dự phòng và nút thắt kỹ năng. Không tự kết luận thêm người sẽ chia đôi thời gian.

**Bài 4:** phần bổ sung là `8 + 4 + 6 + 6 = 24 giờ`. Tổng ban đầu trở thành `48 + 24 = 72 giờ`; bỏ hết 12 giờ màn tùy chọn vẫn còn `36 + 24 = 60 giờ` chủ động, vượt mức 48 giờ cho phép **12 giờ**. Dùng hết tổng 60 giờ sẽ làm dự phòng bằng 0, không đáp ứng kế hoạch đã chốt.

Quyết định phù hợp là **chưa nhận cam kết điện thoại với năng lực hiện tại**. Vì người thử chỉ có điện thoại, bản laptop cũng không thể nghiệm thu cho nhóm đó. Cần đổi mốc, xác nhận thêm năng lực hoặc đề xuất một phạm vi mới vẫn trả lời được câu hỏi trải nghiệm, rồi ước lượng lại; không chỉ đổi tên đầu ra thành “mobile”. Một kế hoạch mới giữ quy ước dự phòng 20% và nhận đủ 60 giờ chủ động sẽ cần ít nhất `60 / 0,8 = 75 giờ` tổng năng lực, trong đó 15 giờ dự phòng. Tổng giờ vẫn phải được kiểm tra với người có kỹ năng xuất gói và thứ tự phụ thuộc, không tự biến thành một ngày giao.

Ba ca nghiệm thu dự kiến trên **cả hai điện thoại**:

1. Sau khi cài đúng bản thử, ngắt mạng và mở ứng dụng từ đầu; bắt đầu, hoàn thành và làm lại được một màn. Chưa kết luận hoạt động offline chỉ từ việc màn đã tải vẫn đang mở.
2. Giữ màn hình dọc, dùng hoàn toàn thao tác chạm từ menu tới kết quả và làm lại; không cần bàn phím, hover hoặc nút bị cắt khỏi vùng hiển thị.
3. Ở một trạng thái có vị trí, sao và lượt đã ghi, đưa ứng dụng xuống nền rồi quay lại khi tiến trình vẫn tồn tại; trạng thái không đổi, không tự phát sinh hành động và có thể tiếp tục chơi. Việc khôi phục sau khi tiến trình bị hệ điều hành kết thúc vẫn ghi ngoài phạm vi, không suy ra từ ca này.

Mỗi ca phải ghi bản dựng, máy, phiên bản hệ điều hành, bước thử và kết quả thực. Các ca trên là **tiêu chí cần kiểm chứng**, chưa phải kết quả PASS.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao “engine xuất được Android” chưa đủ để cam kết bản game hỗ trợ điện thoại?
2. Một ứng viên có điểm tổng cao nhất nhưng người chơi không có thiết bị cần thiết nên được xử lý thế nào?
3. Cắt số màn và cắt thông báo thắng/thua khác nhau ở đâu đối với giá trị của nguyên mẫu?
4. Khi sáu người thử chưa hiểu mục tiêu, có thể kết luận cần thêm nội dung hay không?
5. Một bản web chỉ mở được khi có mạng, nhưng yêu cầu mới là chơi offline ngay lần đầu chưa tải: nên sửa điểm “thuận tiện phân phối” hay xử lý như điều kiện bắt buộc? Vì sao?

<details>
<summary>Gợi ý trả lời câu hỏi tự kiểm tra</summary>

1. Khả năng xuất chỉ là một phần; còn đầu vào, hiển thị, hiệu năng, vòng đời ứng dụng và kiểm thử trên thiết bị mục tiêu. Không có những bằng chứng đó thì cam kết hỗ trợ rộng hơn kết quả thực tế.
2. Loại ứng viên theo điều kiện bắt buộc trước khi so điểm. Trọng số chỉ biểu diễn đánh đổi giữa các phương án khả thi, không bù được một ràng buộc không thể vi phạm.
3. Giảm số màn chủ yếu giảm chiều rộng nếu vẫn đủ tình huống để kiểm chứng; mất tín hiệu kết thúc có thể làm đứt vòng phản hồi và khiến quan sát không còn trả lời câu hỏi ban đầu.
4. Không. Cần quan sát họ hiểu sai ở đâu và phân biệt giả thuyết về người chơi, luật, điều khiển và hướng dẫn. Kết quả thử nhỏ chưa tự chứng minh giải pháp là tăng nội dung hoặc tăng độ bóng bẩy.
5. Phải mở lại gate về kết nối và khởi động. Khi chưa có bản game hoặc tài nguyên trên thiết bị, khả năng chơi lần đầu offline chưa được đáp ứng; điểm phân phối cao không bù được điều đó. Cần một đường chuẩn bị trước được chấp nhận hoặc phương án khác đã kiểm chứng, chứ không chỉ đổi trọng số để giữ kết quả chọn cũ.

</details>

## Checklist nghiệm thu hồ sơ quyết định

- [ ] Hồ sơ ghi người chơi chính, nhu cầu, kinh nghiệm và hoàn cảnh sử dụng; giả định được tách khỏi quan sát.
- [ ] Tách rõ môi trường chạy, cấu hình/đầu vào, công nghệ xây dựng và kênh phân phối.
- [ ] Mỗi gate có tiêu chí đạt, bằng chứng hoặc trạng thái chưa biết; ứng viên FAIL không đi tiếp vào bảng điểm.
- [ ] Điểm và trọng số có lý do; tính lại được tổng và không được dùng để che một gate vi phạm.
- [ ] Phạm vi giữ mục tiêu, hành động, hệ quả, phản hồi và kết thúc/làm lại cần cho giả thuyết.
- [ ] Danh sách không làm và giới hạn hỗ trợ ghi rõ; không suy hỗ trợ thiết bị từ khả năng xuất của engine.
- [ ] Tổng công việc vừa năng lực chủ động, giữ dự phòng riêng và nêu nút thắt kỹ năng hoặc phụ thuộc.
- [ ] Kế hoạch thử bản xuất thật bao phủ đầu vào, cửa sổ/thiết bị đích, kết nối và gián đoạn đã cam kết.
- [ ] Có ca thử biên như thắng ở lượt cuối, đầu vào bị từ chối và hành động sau khi kết thúc.
- [ ] Tiêu chí trải nghiệm và chức năng được ghi riêng; ngưỡng thử nhỏ không được diễn giải thành bằng chứng thị trường.
- [ ] Hồ sơ có mã quyết định, bản dựng liên quan, kết quả thực và điều kiện mở lại quyết định khi bối cảnh đổi.

## Ghi nhớ

Chuỗi quyết định cần giữ là **người chơi và bối cảnh → điều kiện bắt buộc → thử rủi ro nền tảng → phạm vi vòng chơi → bằng chứng nghiệm thu**. Không cần quyết định trước mọi chi tiết của sản phẩm tương lai. Cần biết chính xác bản thử hiện tại hỗ trợ ai, hỗ trợ đến đâu, điều gì đã được chứng minh và điều kiện nào khiến nhóm phải mở lại quyết định.

## Tài liệu tham khảo

- [MDN: Implementing game control mechanisms](https://developer.mozilla.org/en-US/docs/Games/Techniques/Control_mechanisms) — đối chiếu khác biệt giữa điều khiển cảm ứng, chuột/bàn phím và gamepad khi xác định phạm vi thiết bị đầu vào.
- [Godot Engine: Exporting for the Web](https://docs.godotengine.org/en/stable/tutorials/export/exporting_for_web.html) — ví dụ tài liệu engine chính thức về yêu cầu và giới hạn của một bản xuất; dùng để lập thử nghiệm kỹ thuật, không xem đây là khuyến nghị mặc định phải chọn Godot.
- [XBOX Accessibility Guideline 103: Additional cues](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-103-additional-cues) — tra cứu cách truyền thông tin qua nhiều kênh và tránh dựa riêng vào màu hoặc âm thanh; áp dụng có chọn lọc cho nhu cầu đã xác định của dự án.
