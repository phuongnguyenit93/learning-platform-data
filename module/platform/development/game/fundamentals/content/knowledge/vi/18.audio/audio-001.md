# Phân loại nhạc nền, hiệu ứng, môi trường và lời thoại

> **Trọng tâm bài học:** Phân loại âm thanh theo công việc nó làm cho trải nghiệm, rồi biến phân loại đó thành quy tắc định tuyến, quyền điều khiển và vòng đời. **Nguyên tắc cốt lõi:** tách vai trò nội dung khỏi kiểu phát và quyền sống; mọi lần phát cần bus, owner và đường thu hồi rõ ràng, còn tiến trình trò chơi không phụ thuộc việc người chơi có nghe được âm hay không. Một tệp có tiếng người không đương nhiên thuộc bus lời thoại; một âm thanh kéo dài không đương nhiên là nhạc nền.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Giải thích bốn vai trò nhạc nền, hiệu ứng, môi trường và lời thoại bằng ví dụ có ngữ cảnh.
- Phân biệt vai trò nội dung với vị trí phát, kiểu lặp, mức ưu tiên và chủ sở hữu vòng đời.
- Lập bảng cue có đủ dữ kiện để lập trình viên, người thiết kế âm thanh và người kiểm thử cùng triển khai.
- Vẽ đường đi từ sự kiện trò chơi đến nguồn phát, bus nhóm và đầu ra chung.
- Xác định cách xử lý âm chồng nhau, mất nguồn sở hữu, tắt tiếng và lời thoại bị ngắt.
- Kiểm tra một bộ điều phối âm thanh bằng nhật ký quyết định mà không nhầm kết quả mô phỏng với chất lượng âm thanh thực tế.

## 1. Bối cảnh và điều kiện chuẩn bị

Cần biết sự kiện, đối tượng, bản đồ khóa–giá trị và thời gian tính bằng giây. Không cần có bộ âm thanh thương mại hoặc biết sáng tác nhạc. Ví dụ sử dụng một trò chơi chăm vườn nhỏ: người chơi tưới cây, mở bảng nhiệm vụ, nghe người hướng dẫn và đi giữa các khu vườn. Mọi con số, cue và chính sách ưu tiên trong bài là thiết kế minh họa, không phải cấu hình chuẩn cho mọi trò chơi.

Ta sẽ xây dựng **bộ điều phối quyết định phát**, không xây bộ giải mã hay bộ trộn mẫu âm. Chương trình JavaScript chạy trong Node.js không phát âm, không đọc micro, không tải tệp và không đo độ trễ thiết bị.

## 2. Phân loại theo ý nghĩa, không chỉ theo thứ nghe thấy

### 2.1. Nhạc nền: tổ chức nhịp điệu và bối cảnh cảm xúc

Nhạc nền thường tạo tính liên tục cho trải nghiệm, làm rõ một trạng thái lớn hoặc hỗ trợ nhịp độ. Trong trò chăm vườn, một bản nhạc yên tĩnh có thể nối nhiều hành động ngắn mà không phải phản ứng từng lần tưới.

Nhưng “nhạc nền” không đồng nghĩa với “tệp dài, lặp vô hạn”:

- Nhạc ở màn hình kết quả có thể chỉ phát một lần.
- Một câu nhạc ngắn báo hoàn thành bộ sưu tập vẫn có thể thuộc hệ thống nhạc nếu cần cùng quy tắc phối, nhịp hoặc điều khiển.
- Một bản nhạc nghe từ chiếc radio trong thế giới có thể vừa mang vai trò nhạc, vừa có vị trí và khoảng cách.
- Một lớp nhạc chuyển đoạn có thể chỉ sống trong vài giây, dù hệ thống nhạc tồn tại xuyên cảnh.

Câu hỏi hữu ích là: **nếu người chơi kéo thanh Music xuống 0, họ có mong âm này biến mất không?** Đây không phải chân lý duy nhất, nhưng giúp phát hiện phân loại không phù hợp với giao diện điều khiển.

Không để nhạc là kênh duy nhất thông báo điều kiện thắng hoặc trạng thái quan trọng. Người chơi có thể tắt nhạc, không có thiết bị phát hoặc cần chơi trong im lặng.

### 2.2. Hiệu ứng: làm rõ một hành động, trạng thái hoặc phản hồi

Hiệu ứng âm thanh, thường gọi là SFX, tạo phản hồi cụ thể: nước rót từ bình, nút được xác nhận, vật được đặt xuống, cửa nhà kính mở. Chúng giúp người chơi hiểu “điều gì vừa xảy ra” hoặc “đối tượng đang ở trạng thái nào”.

SFX có thể là:

- Một lần ngắn: tiếng xác nhận mở bảng nhiệm vụ.
- Nhiều biến thể: các bước chân khác nhau để giảm lặp máy móc.
- Một vòng lặp có điểm dừng: tiếng máy bơm khi người chơi giữ nút.
- Nguồn cố định hoặc chuyển động: tiếng xe chở cây lăn qua.
- Âm giao diện không gắn vị trí thế giới.

Đừng đồng nhất SFX với “mọi âm không phải nhạc”. Nếu gom lời thoại và môi trường vào SFX chỉ vì chúng không có giai điệu, thanh SFX có thể vô tình tắt cả hướng dẫn bằng giọng nói hoặc khiến việc cân chỉnh môi trường rất khó.

Một sự kiện trò chơi có thể tạo nhiều lớp SFX. “Đặt chậu” có thể có tiếng tiếp xúc, tiếng lá rung và âm xác nhận giao diện. Ba lớp không được phép tự tạo ba lần thay đổi trạng thái trò chơi. Mô phỏng quyết định chậu đã được đặt; âm thanh chỉ trình bày quyết định đó.

### 2.3. Âm môi trường: làm rõ không gian và sự liên tục của thế giới

Âm môi trường, hay ambience, giúp không gian có tính liên tục: gió qua tán lá, tiếng nước ở khu tưới, côn trùng xa, tiếng thông gió nhà kính.

Có hai hình thức thường gặp:

1. **Lớp nền bao phủ:** cảm giác gió chung trong khu vườn; không nhất thiết có một điểm nguồn duy nhất.
2. **Điểm nguồn trong môi trường:** vòi phun, quạt thông gió, bụi cây có tiếng chim; có vị trí và phạm vi.

Không nhất thiết phải phát liên tục một tệp duy nhất. Một hệ thống môi trường có thể kết hợp lớp nền với sự kiện rời có khoảng nghỉ. Điều cần giữ liên tục là **ngữ cảnh nghe**, không phải mọi nguồn phát đều phải sống mãi.

Tiếng vòi phun đang chạy có thể được xếp vào ambience vì nó diễn tả khu vực. Tiếng bật công tắc vòi phun thuộc SFX vì nó diễn tả một hành động. Hai âm liên quan cùng đối tượng nhưng khác vai trò.

Khi rời khu vườn, ai chịu trách nhiệm dừng lớp gió? Nếu câu trả lời là “chắc nguồn phát tự mất”, vòng đời đang chưa được thiết kế. Một nguồn được đưa vào pool hoặc tách khỏi cây cảnh có thể vẫn tồn tại sau khi cảnh đã đóng.

### 2.4. Lời thoại: ưu tiên khả năng hiểu thông điệp

Lời thoại là phần tiếng nói cần được quản lý theo ý nghĩa: người hướng dẫn nói cách chăm cây, nhân vật trao đổi, người dẫn chuyện đọc mô tả. Nhu cầu quan trọng không chỉ là “phát tệp giọng nói” mà còn gồm:

- Dòng nào được phép bắt đầu?
- Có thể ngắt không, và nếu ngắt thì thông điệp còn được cung cấp bằng cách nào?
- Hai người nói chồng nhau có làm mất thông tin không?
- Phụ đề, người nói và ngôn ngữ có khớp không?
- Bỏ qua lời thoại có tác động gì đến trạng thái hội thoại?
- Tắt tiếng Dialogue có giữ phụ đề không?

Một tiếng ngân không có ngôn từ trong bản nhạc chưa chắc là lời thoại. Một tiếng gọi ngắn có nội dung cảnh báo trong trò chơi có thể cần chính sách lời thoại, dù chỉ dài nửa giây. Tiếng đám đông không có câu cần hiểu có thể là môi trường. Vai trò được xác định bằng **cách người chơi sử dụng thông tin**, không chỉ bằng vật liệu ghi âm.

Không dùng sự kiện “nguồn âm đã phát hết” làm nơi duy nhất hoàn thành nhiệm vụ. Tệp có thể thiếu, voice có thể bị loại, người chơi có thể tắt tiếng hoặc bỏ qua. Hệ thống hội thoại phải có hợp đồng hoàn thành/hủy riêng; âm thanh báo trạng thái trình bày chứ không sở hữu tiến trình trò chơi.

## 3. Sáu trục độc lập để tránh phân loại sai

Bốn nhóm là điểm khởi đầu cho quyền điều khiển và chính sách. Chúng không thay thế mọi metadata. Một bản ghi cue tốt tách ít nhất các trục sau.

| Trục | Ví dụ giá trị | Câu hỏi nó trả lời |
|---|---|---|
| Vai trò | Music, SFX, Ambience, Dialogue | Người chơi đang dùng âm này để hiểu điều gì? |
| Quan hệ với thế giới | Trong thế giới, ngoài thế giới, giao diện | Nhân vật có thể coi âm này là một phần của thế giới không? |
| Không gian hóa | Không vị trí, 2D theo bản đồ, 3D | Vị trí và khoảng cách tác động thế nào? |
| Kiểu thời gian | Một lần, vòng lặp, chuỗi đoạn | Khi nào bắt đầu/kết thúc và có lặp không? |
| Quyền sống | Toàn ứng dụng, cảnh, thực thể, màn giao diện | Ai được dừng, hủy và giải phóng? |
| Mức quan trọng | Trang trí, phản hồi, thông tin cần hiểu | Khi thiếu voice, điều gì được giữ hoặc thay thế? |

“Trong thế giới” thường được gọi là **diegetic**: nguồn âm có ý nghĩa trong thế giới hư cấu. “Ngoài thế giới” không có nghĩa âm đó kém quan trọng. Nhạc không gian bên ngoài thế giới vẫn có thể là phần cốt lõi của nghệ thuật trò chơi.

Một số tổ hợp minh họa:

| Tình huống | Vai trò chính | Không gian | Thời gian | Quyền sống |
|---|---|---|---|---|
| Chủ đề màn hình chính | Music | Không vị trí | Vòng lặp | Ứng dụng hoặc màn hình chính |
| Radio trong nhà kính | Music theo thiết kế ở đây | Có vị trí | Vòng lặp | Thực thể radio/cảnh |
| Tiếng tưới một chậu | SFX | Tại chậu | Một lần | Hành động hoặc cảnh |
| Tiếng giữ cần bơm | SFX | Tại máy bơm | Vòng lặp | Hành động giữ nút |
| Gió chung khu vườn | Ambience | Lớp nền | Vòng lặp/lớp sự kiện | Cảnh |
| Vòi phun ở góc vườn | Ambience | Có vị trí | Vòng lặp | Thực thể vòi phun |
| Người hướng dẫn nói | Dialogue | Theo ngữ cảnh | Một lần/chuỗi | Hội thoại |
| Tiếng đám đông không cần hiểu | Ambience | Theo vùng | Lớp liên tục | Cảnh |

Không cố tìm một nhãn “đúng tuyệt đối” cho radio. Có dự án muốn thanh Music điều khiển radio; có dự án đưa nó vào nhóm âm thế giới. Việc cần làm là ghi rõ lựa chọn, nhất quán với lời giải thích trong phần cài đặt và thử các tình huống tắt từng nhóm.

**Một cue nên có một đường điều khiển chính rõ ràng.** Nếu muốn cả thanh Music và thanh âm thế giới tác động lên radio, thiết kế đồ thị gain cụ thể. Không phát hai bản sao cùng tệp qua hai bus rồi hy vọng hai thanh trượt sẽ cho kết quả đúng.

## 4. Phân biệt asset, cue, sự kiện, voice và bus

Nhiều lỗi “âm thanh bị phát hai lần” bắt đầu từ việc dùng chung một từ cho các thực thể khác nhau.

- **Asset:** dữ liệu âm, ví dụ tệp thu hoặc tài nguyên đã giải mã. Nhiều lần phát có thể dùng chung asset.
- **Cue:** định nghĩa nội dung ở mức trò chơi, chẳng hạn `water_pour`. Cue có thể chọn một trong nhiều asset, quy định bus, mức gain và giới hạn.
- **Sự kiện:** một lần yêu cầu có ý nghĩa cụ thể, chẳng hạn “lượt tưới số 42 của người chơi”. Hai lần tưới hợp lệ là hai sự kiện khác nhau dù cùng cue.
- **Voice:** một lần phát đang được engine quản lý. Nó có thời điểm bắt đầu, trạng thái và handle để dừng. Voice không phải tệp.
- **Bus/nhóm trộn:** điểm tập hợp tín hiệu để điều khiển và xử lý chung.
- **Handle:** định danh quyền điều khiển một lần phát cụ thể; không nên dùng mỗi tên tệp làm handle.

Ví dụ có 30 chậu cùng dùng cue tưới. Dự án có thể có 4 asset biến thể, 30 yêu cầu phát trong một khoảng ngắn, nhưng chỉ 6 voice được chấp nhận. Bus SFX vẫn chỉ là một nhóm trong cấu hình đơn giản. Con số ở từng tầng khác nhau không phải bằng chứng lỗi.

Mẫu bảng cue ở giai đoạn nguyên mẫu:

| Cue | Vai trò/bus | Kiểu | Chủ sở hữu | Điều kiện kết thúc | Quy tắc khi dày đặc |
|---|---|---|---|---|---|
| `garden_theme` | Music | Lặp | Ứng dụng | Đổi trạng thái lớn hoặc tắt ứng dụng | Không nhân đôi cùng owner |
| `wind_bed` | Ambience | Lặp | Cảnh vườn | Rời cảnh | Không nhân đôi cùng owner |
| `fountain` | Ambience | Lặp | Vòi phun | Tắt vòi/rời cảnh | Giới hạn theo lớp môi trường |
| `water` | SFX | Một lần | Lượt tưới/cảnh | Kết thúc tự nhiên hoặc dừng | Có giới hạn SFX |
| `ui` | SFX | Một lần | Màn giao diện | Kết thúc tự nhiên | Ưu tiên hơn chi tiết tưới |
| `line` | Dialogue | Một lần | Hội thoại/cảnh | Kết thúc, bỏ qua hoặc ngắt | Không chồng hai câu trong mẫu |
| `lineNext` | Dialogue | Một lần | Hội thoại/cảnh | Như trên | Được phép ngắt câu mẫu ưu tiên thấp |
| `bell` | SFX | Một lần | Sự kiện hoàn thành/cảnh | Kết thúc tự nhiên | Có thể thay SFX trang trí |

Tên owner phải gắn với một **lần tồn tại** có thật. Khi tải lại cùng khu vườn, dùng token như `garden:load-17` thay vì chỉ tên `garden` nếu callback cũ có thể đến muộn. Nhờ vậy lệnh dừng của cảnh cũ không dừng âm của cảnh mới.

Catalog không cần chứa mọi thông tin trong một tệp lớn. Trong sản phẩm thực, nội dung, bản địa hóa, đường dẫn asset và policy có thể tách riêng. Điều quan trọng là có validator để cue không trỏ vào bus không tồn tại và có cách truy vết từ sự kiện đến voice.

## 5. Đường đi của tín hiệu và đường đi của quyết định

Hai đường này liên quan nhưng không giống nhau.

**Đường quyết định:** sự kiện trò chơi → tra cue → kiểm tra quyền sống và ngân sách → cấp handle → yêu cầu backend phát.

**Đường tín hiệu:** nguồn phát → gain riêng → bus nhóm → bus tổng → thiết bị. Tín hiệu có thể còn đi qua xử lý không gian hoặc hiệu ứng, tùy đồ thị.

Sơ đồ sau mô tả cả việc chấp nhận lẫn từ chối; các mũi tên đến bus là đường tín hiệu dự kiến sau khi có voice.

```mermaid
flowchart TD
    A["Sự kiện trò chơi đã xác nhận"] --> B["Tra cue và kiểm tra dữ liệu"]
    B --> C{"Sự kiện lặp trong cửa sổ nhớ?"}
    C -->|"Có"| X["Bỏ bản lặp, không tạo voice"]
    C -->|"Không"| D{"Còn chỗ hoặc có voice thấp ưu tiên hơn?"}
    D -->|"Không"| Y["Ghi lý do từ chối, giữ phản hồi thay thế"]
    D -->|"Có"| E["Cấp handle và gắn owner"]
    E --> F["Nguồn phát và gain riêng"]
    F --> M["Music"]
    F --> S["SFX"]
    F --> V["Ambience"]
    F --> L["Dialogue"]
    M --> O["Master và thiết bị"]
    S --> O
    V --> O
    L --> O
    E --> G["Tự kết thúc, dừng hoặc owner bị hủy"]
    G --> H["Thu hồi voice và cập nhật trạng thái mix"]
```

Trong mô hình đơn giản, mỗi voice chỉ đi qua một bus vai trò rồi Master. Một lựa chọn cue sai có thể làm âm vẫn phát bình thường nhưng không còn chịu thanh trượt mà người dùng mong đợi.

Godot mô tả bus là điểm định tuyến/xử lý tín hiệu; layout của engine có quy tắc hướng gửi để tránh vòng lặp. Đừng coi sơ đồ tự vẽ là bằng chứng cấu hình engine đã đúng: cần kiểm tra tên bus và tín hiệu thực qua các nhóm. [Godot: Audio buses](https://docs.godotengine.org/en/stable/tutorials/audio/audio_buses.html)

### 5.1. Thanh trượt là hợp đồng với người chơi

Một bộ điều khiển ban đầu có thể gồm Master, Music, SFX, Ambience và Dialogue. Không nhất thiết trò chơi nào cũng cần đủ năm thanh. Nếu gộp Ambience vào SFX để giao diện gọn hơn, ghi rõ phạm vi và thử khả năng điều chỉnh trong cảnh có tiếng nền dày.

Cần quyết định riêng cho UI. Trong mẫu, UI thuộc SFX để dễ thấy tác động của giới hạn nhóm. Sản phẩm có thể thêm UI bus với ngân sách riêng, đặc biệt khi tiếng xác nhận không được phép bị tiếng thế giới lấn át.

Đừng để:

- Thanh Music chỉ tác động bản đầu mà không tác động bản chuyển cảnh.
- Một hiệu ứng mới rơi thẳng vào Master nên bỏ qua thanh SFX.
- Dialogue bị tắt nhưng phụ đề cũng bị tắt theo ngoài mong đợi.
- Khôi phục cài đặt volume làm mất giá trị người dùng đã chọn chỉ vì một snapshot đổi trạng thái.

### 5.2. Gain tuyến tính và decibel không phải hai loại âm lượng độc lập

Trong mô hình một nhánh không có hiệu ứng phi tuyến:

`gain_hieu_luc = gain_asset × gain_nguoi_dung_nhom × gain_Master × gain_trang_thai`

Ví dụ gain asset là 0,6; Music của người dùng là 0,5; Master là 0,8; mức giảm tạm khi có lời thoại là 0,5. Tích bằng 0,12. Đây là hệ số biên độ trên nhánh giả định, không phải “người chơi nghe to 12%”.

Đổi hệ số biên độ dương `g` sang decibel tương đối:

`dB = 20 × log10(g)`; ngược lại `g = 10^(dB/20)`.

- `g = 1` tương ứng 0 dB thay đổi gain.
- `g = 0,5` xấp xỉ −6,02 dB thay đổi gain.
- `g = 0` cần trạng thái mute hoặc xử lý giới hạn riêng; không lấy log của 0 rồi truyền vô hạn tùy tiện vào mọi API.

Đây là tỷ số gain, không tự biến thành dB SPL tại tai. Mức đỉnh số, độ to cảm nhận và mức âm ngoài đời là các đại lượng khác nhau. Không suy ra ngưỡng nghe an toàn từ thanh volume hoặc từ bộ kiểm thử này.

Ngay cả khi mọi gain riêng đều không vượt 1, tổng nhiều tín hiệu vẫn có thể vượt mức mong muốn. Giới hạn số voice không chứng minh không clipping. Cần đo đầu ra thực, xét tương quan pha, headroom, hiệu ứng và đường thiết bị.

## 6. Từ bốn nhóm đến chính sách vận hành

### 6.1. Một lần, vòng lặp và nguồn chờ

Một âm một lần có thể tự kết thúc, nhưng vẫn cần đường dừng khi cảnh đóng. Một vòng lặp phải có chủ sở hữu và điều kiện dừng rõ ràng; chờ “hết tệp” không giải quyết được vòng lặp.

Ba trạng thái thường bị gộp:

- **Chưa có yêu cầu phát:** không có voice.
- **Có voice nhưng đang không nghe thấy:** mute, quá xa hoặc backend tạm ảo hóa.
- **Đã dừng và thu hồi:** không còn quyền phát hay giữ tài nguyên của lần phát ấy.

Hạ gain về 0 không có nghĩa tài nguyên đã được giải phóng. Ngược lại, dừng rồi phát lại có thể mất vị trí nhạc hoặc làm tiếng môi trường khởi đầu lặp rõ. Chọn hành vi dựa trên trải nghiệm và tài nguyên, rồi đo ở backend.

### 6.2. Ngân sách voice và ưu tiên không phải độ to

Giả sử mẫu chỉ cho phép tổng 5 voice, Music 1, SFX 2, Ambience 2 và Dialogue 1. Tổng giới hạn nhóm lớn hơn 5 có chủ ý: giới hạn toàn cục là rào thứ hai.

Priority trong mẫu là số càng lớn càng được giữ. Đây là quy ước của chương trình này, **không phải cam kết API engine dùng cùng chiều số**.

Khi yêu cầu mới đến:

1. Thu hồi voice đã hết hạn.
2. Nếu nhóm đã đầy, chỉ tìm ứng viên bị thay trong nhóm đó.
3. Nếu nhóm chưa đầy nhưng tổng đã đầy, tìm trên toàn bộ voice.
4. Chỉ thay khi priority mới **lớn hơn nghiêm ngặt** priority của ứng viên thấp nhất.
5. Nếu bằng điểm thấp nhất, giữ âm hiện có để tránh việc âm mới liên tục cắt âm cũ.
6. Nếu nhiều ứng viên cùng điểm, chọn voice bắt đầu sớm nhất; nếu cùng thời điểm, chọn serial nhỏ nhất.

Thứ tự bước 2 quan trọng. Khi SFX đã đầy, cắt một ambience không làm SFX bớt đầy. Một cách chọn nạn nhân toàn cục trước rồi mới xét nhóm có thể vừa mất nền vừa vẫn vượt cap SFX.

Đây là cơ chế dễ kiểm tra, không phải bộ chọn tối ưu cảm nhận. Một dự án thật có thể cần dự trữ slot cho hội thoại, khoảng cách, loại UI, trọng số ước lượng độ nghe được hoặc virtual voices. Priority không thay thế việc phân loại nội dung có ý nghĩa.

### 6.3. Ducking cần tách khỏi giá trị người dùng

Ducking là giảm tạm một số lớp để lớp khác rõ hơn. Mẫu giảm Music và Ambience còn hệ số 0,5 khi có voice Dialogue và gain Dialogue/Master lớn hơn 0. SFX không bị giảm trong mẫu.

Tại sao không “lưu Music cũ → đặt thấp → trả Music cũ khi câu kết thúc”?

- Hai câu hoặc hai yêu cầu có thể chồng nhau.
- Người chơi có thể chỉnh Music trong khi lời thoại chạy.
- Một câu có thể bị ngắt nên callback kết thúc tự nhiên không xảy ra.
- Callback cũ có thể trả âm lượng sai sau khi cảnh đã đổi.

Giải pháp ở đây: giữ gain người dùng riêng, tính duck từ **tập voice hiện đang còn hiệu lực**. Chấm dứt một voice rồi tính lại không cần nhớ một “giá trị cũ” dễ lỗi.

Mẫu không có thời gian attack/release; gain thay tức thời chỉ để kiểm tra logic. Khi tích hợp âm thật, cần ramp hoặc phương pháp làm mượt phù hợp để tránh chuyển mức đột ngột. Cũng phải quyết định duck dựa trên “lời thoại đang có voice”, “thực sự có năng lượng âm” hay “hệ thống hội thoại đang giữ lượt”; ba cách này khác nhau ở khoảng lặng và khi voice bị mute.

### 6.4. Tắt tiếng không được làm mất thông tin trò chơi

Kết quả “không cấp voice” không có nghĩa sự kiện trò chơi thất bại. Chậu vẫn được tưới, nút vẫn được xác nhận, phụ đề vẫn có thể hiện.

Với nội dung cần hiểu, có thể:

- Cung cấp văn bản tương ứng và nhãn người nói.
- Hiện trạng thái thành công trên giao diện.
- Tránh chỉ dùng cao độ hoặc hướng âm để truyền một khác biệt thiết yếu.
- Cho người chơi tắt lớp nền mà không mất nội dung chính.
- Cung cấp tùy chọn phụ đề/nhãn âm độc lập với thanh volume.

Đối với trang web, WCAG 2.2 SC 1.4.2 nêu yêu cầu điều khiển cho âm tự phát kéo dài hơn 3 giây. Đây là ngữ cảnh web cụ thể, không phải giấy chứng nhận khả năng tiếp cận cho toàn bộ game. Dù nền tảng nào, chủ động cho người dùng kiểm soát âm vẫn là lựa chọn thiết kế tốt. [W3C WAI: Audio Control](https://www.w3.org/WAI/WCAG22/Understanding/audio-control.html)

## 7. Ví dụ hoàn chỉnh: bảng âm cho khu vườn nhỏ

### 7.1. Đầu vào và yêu cầu

Nguyên mẫu có một bản nhạc toàn ứng dụng, lớp gió của cảnh, hiệu ứng tưới cây, âm UI, tiếng chuông hoàn thành và hai câu hướng dẫn. Không có yêu cầu dùng bản quyền nhạc cụ thể; chương trình chỉ xử lý mã cue.

Dữ kiện cố định:

- Tối đa 5 voice logic.
- Cap nhóm: Music 1, SFX 2, Ambience 2, Dialogue 1.
- Cue một lần có thời lượng khai báo theo giây; cue lặp không tự hết.
- Đồng hồ logic không đi lùi; bằng thời gian trước đó được phép.
- Cửa sổ nhớ event ID là 10 giây, số entry tối đa là 32 mặc định.
- Lặp cùng cue, cùng owner không tạo thêm voice dù event ID khác.
- Callback âm thanh thật, tải asset, khoảng cách và hàng đợi hội thoại nằm ngoài ví dụ.

Đầu ra cần quan sát không phải tệp âm mà là:

1. Kết quả `played`, `duplicate`, `already-playing` hoặc `dropped`.
2. Handle của voice được cấp hoặc giữ.
3. Handle bị thay, nếu có.
4. Tập voice và gain hiệu lực sau mỗi thao tác.
5. Lý do thu hồi như `expired`, `stolen`, `stop`, `unload`.

### 7.2. Những lựa chọn có chủ ý

**Music có scope global.** Chuyển cảnh vườn không tự dừng nhạc. Nhưng “global” không có nghĩa bất tử: ứng dụng vẫn giữ handle và dừng được khi cần.

**Ambience thuộc owner cảnh.** Việc đóng đúng owner thu hồi cả lớp nền và nguồn phụ của cảnh đó, nhưng không chạm nguồn toàn ứng dụng.

**UI tạm cùng SFX.** Điều này cho thấy cùng một nhóm điều khiển có thể chứa nguồn không gian và không vị trí. Mẫu không đủ bảo đảm UI luôn được nghe; nếu sản phẩm yêu cầu đó, thêm chính sách riêng.

**Dialogue dùng cap 1.** Mẫu giải quyết chồng câu bằng thay ưu tiên, không có hàng đợi. Hội thoại cần nghe đủ câu phải dùng bộ lập lịch ngữ nghĩa ở tầng trên, không đổi tùy tiện toàn bộ priority thành thật lớn.

**Sự kiện bị từ chối vẫn được nhớ.** Nếu cùng yêu cầu cũ được gửi lại trong cửa sổ nhớ khi slot rảnh, nó không phát muộn thành một tiếng không còn đúng ngữ cảnh. Một hành động mới phải có event ID mới.

**Dedupe hữu hạn.** Bộ nhớ có TTL và giới hạn số entry. ID cũ có thể được chấp nhận lại sau khi hết TTL hoặc bị đẩy khỏi bộ nhớ. Nó không cung cấp “đúng một lần vĩnh viễn”, không phải bảo đảm mạng hay chống gian lận.

### 7.3. Các nhánh ngoại lệ

- Cue lạ hoặc dữ liệu không hợp lệ: báo lỗi trước khi thay đổi trạng thái.
- Tổng voice đầy và không có ứng viên điểm thấp hơn: từ chối âm mới; không thay đổi trò chơi.
- Lời thoại bị ngắt: thu hồi handle cũ, cập nhật duck theo voice còn lại; tầng hội thoại xử lý nội dung bị bỏ.
- Cảnh đóng khi vòng lặp còn chạy: dừng đúng voice có scope scene và owner khớp.
- Mute Dialogue: trong policy này không giữ duck, nhưng voice và thời gian logic vẫn tiếp tục.
- Tải lại cảnh: nên dùng owner token mới và chặn callback cũ ở adapter; hàm mẫu không tự quản lý asset bất đồng bộ.

## 8. Ví dụ chạy được: bộ điều phối voice logic

Chép khối sau vào `audio-roles-demo.js` và chạy `node audio-roles-demo.js`. Không cần thư viện ngoài. Chương trình cố ý tách policy khỏi backend: không tạo AudioContext và không phát ra loa.

Trong catalog, `duration` chỉ là thời lượng logic giả định khi tốc độ phát bằng 1. Đổi pitch/rate, thêm đuôi hiệu ứng hoặc stream thật sẽ làm mô hình kết thúc này chưa đủ; adapter cần callback/trạng thái backend và quy tắc thu hồi đáng tin cậy.

```javascript
"use strict";

let checks = 0;
function check(condition, message) {
  checks++;
  if (!condition) throw new Error("CHECK FAILED: " + message);
}
function near(actual, expected, message) {
  check(Math.abs(actual - expected) < 1e-10, message);
}
function mustThrow(fn, message) {
  let threw = false;
  try { fn(); } catch (_) { threw = true; }
  check(threw, message);
}
function text(value) {
  return typeof value === "string" && value.trim().length > 0;
}
function finite(value) {
  return typeof value === "number" && Number.isFinite(value);
}

const POLICY = Object.freeze({
  music: Object.freeze({ bus: "Music", cap: 1 }),
  sfx: Object.freeze({ bus: "SFX", cap: 2 }),
  ambience: Object.freeze({ bus: "Ambience", cap: 2 }),
  dialogue: Object.freeze({ bus: "Dialogue", cap: 1 })
});
const CUES = Object.freeze({
  theme: Object.freeze({
    role: "music", mode: "loop", priority: 10, gain: 0.6, scope: "global"
  }),
  wind: Object.freeze({
    role: "ambience", mode: "loop", priority: 10, gain: 0.4, scope: "scene"
  }),
  fountain: Object.freeze({
    role: "ambience", mode: "loop", priority: 15, gain: 0.4, scope: "scene"
  }),
  water: Object.freeze({
    role: "sfx", mode: "once", duration: 0.5,
    priority: 20, gain: 0.5, scope: "scene"
  }),
  ui: Object.freeze({
    role: "sfx", mode: "once", duration: 0.25,
    priority: 30, gain: 0.5, scope: "scene"
  }),
  bell: Object.freeze({
    role: "sfx", mode: "once", duration: 0.5,
    priority: 60, gain: 0.5, scope: "scene"
  }),
  line: Object.freeze({
    role: "dialogue", mode: "once", duration: 2,
    priority: 80, gain: 0.8, scope: "scene"
  }),
  lineNext: Object.freeze({
    role: "dialogue", mode: "once", duration: 2,
    priority: 90, gain: 0.8, scope: "scene"
  })
});

function validateCatalog() {
  for (const [name, cue] of Object.entries(CUES)) {
    if (!text(name) || !Object.hasOwn(POLICY, cue.role))
      throw new Error("Invalid role");
    if (!["once", "loop"].includes(cue.mode))
      throw new Error("Invalid mode");
    if (!["scene", "global"].includes(cue.scope))
      throw new Error("Invalid scope");
    if (!finite(cue.gain) || cue.gain < 0 || cue.gain > 1)
      throw new Error("Invalid cue gain");
    if (!finite(cue.priority)) throw new Error("Invalid priority");
    if (cue.mode === "once" &&
        (!finite(cue.duration) || cue.duration <= 0))
      throw new Error("Invalid duration");
  }
}
validateCatalog();

class AudioDirector {
  constructor(maxVoices = 5, seenLimit = 32) {
    if (!Number.isInteger(maxVoices) || maxVoices < 1 ||
        !Number.isInteger(seenLimit) || seenLimit < 1)
      throw new Error("Positive integer limits required");
    this.maxVoices = maxVoices;
    this.seenLimit = seenLimit;
    this.now = 0;
    this.serial = 0;
    this.active = new Map();
    this.seen = new Map();
    this.log = [];
    this.user = { master: 1, music: 1, sfx: 1, ambience: 1, dialogue: 1 };
  }

  validateTime(at) {
    if (!finite(at) || at < this.now)
      throw new Error("Time must be finite and monotonic");
  }

  remove(handle, reason) {
    const voice = this.active.get(handle);
    if (!voice) return false;
    this.active.delete(handle);
    this.log.push({ at: this.now, action: reason, handle, cue: voice.cue });
    return true;
  }

  advance(at) {
    this.validateTime(at);
    this.now = at;
    for (const voice of [...this.active.values()]) {
      if (voice.end <= at) this.remove(voice.handle, "expired");
    }
    for (const [id, expires] of this.seen) {
      if (expires <= at) this.seen.delete(id);
    }
  }

  remember(id) {
    this.seen.set(id, this.now + 10);
    while (this.seen.size > this.seenLimit)
      this.seen.delete(this.seen.keys().next().value);
  }

  play(event) {
    if (!event || !text(event.id) || !text(event.owner) ||
        !Object.hasOwn(CUES, event.cue))
      throw new Error("Invalid audio event");
    this.validateTime(event.at);
    const cue = CUES[event.cue];

    // Invalid input has caused no state mutation above this line.
    this.advance(event.at);
    if (this.seen.has(event.id)) return { status: "duplicate" };
    this.remember(event.id);

    if (cue.mode === "loop") {
      const sameLoop = [...this.active.values()].find(voice =>
        voice.cue === event.cue && voice.owner === event.owner);
      if (sameLoop)
        return { status: "already-playing", handle: sameLoop.handle };
    }

    const all = [...this.active.values()];
    const sameRole = all.filter(voice => voice.role === cue.role);
    const candidates = sameRole.length >= POLICY[cue.role].cap
      ? sameRole
      : (all.length >= this.maxVoices ? all : []);
    let stolen = null;

    if (candidates.length > 0) {
      candidates.sort((a, b) =>
        a.priority - b.priority || a.start - b.start || a.serial - b.serial);
      const victim = candidates[0];
      if (cue.priority <= victim.priority) {
        this.log.push({
          at: this.now, action: "dropped", cue: event.cue,
          reason: "no-strictly-lower-priority"
        });
        return { status: "dropped" };
      }
      stolen = victim.handle;
      this.remove(stolen, "stolen");
    }

    const serial = ++this.serial;
    const handle = "voice-" + serial;
    this.active.set(handle, {
      handle, serial, cue: event.cue, role: cue.role,
      bus: POLICY[cue.role].bus, owner: event.owner,
      scope: cue.scope, priority: cue.priority, gain: cue.gain,
      mode: cue.mode, start: this.now,
      end: cue.mode === "loop" ? Infinity : this.now + cue.duration
    });
    this.log.push({ at: this.now, action: "played", handle, cue: event.cue });
    return { status: "played", handle, stolen };
  }

  setGain(group, value) {
    if (!Object.hasOwn(this.user, group) ||
        !finite(value) || value < 0 || value > 1)
      throw new Error("Gain must be a known group and within [0,1]");
    this.user[group] = value;
  }

  dialogueAudibleByPolicy() {
    return this.user.master > 0 && this.user.dialogue > 0 &&
      [...this.active.values()].some(voice => voice.role === "dialogue");
  }

  effectiveGain(handle) {
    const voice = this.active.get(handle);
    if (!voice) return 0;
    const duck = this.dialogueAudibleByPolicy() &&
      ["music", "ambience"].includes(voice.role) ? 0.5 : 1;
    return voice.gain * this.user[voice.role] * this.user.master * duck;
  }

  stop(handle, at) {
    this.advance(at);
    return this.remove(handle, "stop");
  }

  unload(owner, at) {
    if (!text(owner)) throw new Error("Owner required");
    this.advance(at);
    let removed = 0;
    for (const voice of [...this.active.values()]) {
      if (voice.scope === "scene" && voice.owner === owner) {
        this.remove(voice.handle, "unload");
        removed++;
      }
    }
    return removed;
  }

  dispose(at) {
    this.advance(at);
    for (const handle of [...this.active.keys()])
      this.remove(handle, "dispose");
    this.seen.clear();
  }
}

function event(id, cue, at = 0, owner = "garden:1") {
  return { id, cue, at, owner };
}
function invariant(director) {
  check(director.active.size <= director.maxVoices, "global cap");
  check(director.seen.size <= director.seenLimit, "bounded dedupe");
  for (const role of Object.keys(POLICY)) {
    const count = [...director.active.values()].filter(v => v.role === role).length;
    check(count <= POLICY[role].cap, "role cap " + role);
  }
  const loopKeys = new Set();
  for (const voice of director.active.values()) {
    check(voice.end > director.now, "no expired active voice");
    check(voice.bus === POLICY[voice.role].bus, "routing matches role");
    const gain = director.effectiveGain(voice.handle);
    check(finite(gain) && gain >= 0 && gain <= 1, "branch gain bounded");
    if (voice.mode === "loop") {
      const key = JSON.stringify([voice.cue, voice.owner]);
      check(!loopKeys.has(key), "one loop per cue/owner");
      loopKeys.add(key);
    }
  }
}

// A. Full garden scene and deterministic SFX replacement.
const garden = new AudioDirector();
const theme = garden.play(event("m1", "theme", 0, "app"));
garden.play(event("a1", "wind"));
const water = garden.play(event("s1", "water"));
const line = garden.play(event("d1", "line"));
const ui = garden.play(event("u1", "ui"));
check(garden.active.size === 5, "initial five voices");
const bell = garden.play(event("b1", "bell", 0.125));
check(bell.stolen === water.handle, "replace weakest SFX");
check(garden.active.has(ui.handle), "keep stronger UI");
check(garden.play(event("b1", "bell", 0.125)).status === "duplicate",
      "duplicate event ignored");
check(garden.play(event("s2", "water", 0.125)).status === "dropped",
      "weak SFX cannot replace stronger voices");
check(garden.play(event("m2", "theme", 0.125, "app")).status === "already-playing",
      "loop not multiplied by new event ID");
near(garden.effectiveGain(theme.handle), 0.3, "dialogue ducks music");
garden.setGain("music", 0.5);
garden.setGain("master", 0.8);
near(garden.effectiveGain(theme.handle), 0.12, "independent user and duck gains");
garden.stop(line.handle, 0.125);
near(garden.effectiveGain(theme.handle), 0.24, "duck released after explicit stop");
check(garden.unload("garden:1", 0.5) === 2, "remove wind and bell; UI expired");
check(garden.active.size === 1, "global theme survives scene unload");
check(garden.unload("app", 0.5) === 0, "unload does not delete global scope");
check(garden.stop(theme.handle, 0.5), "global theme still explicitly stoppable");
check(garden.active.size === 0, "no remaining voices");
invariant(garden);

// B. Dialogue interruption and muted-dialogue policy.
const speech = new AudioDirector();
const sm = speech.play(event("sm", "theme", 0, "app"));
const oldLine = speech.play(event("old", "line"));
const newLine = speech.play(event("new", "lineNext", 0.25));
check(newLine.stolen === oldLine.handle, "one dialogue slot");
check(speech.play(event("weak", "line", 0.25)).status === "dropped",
      "lower dialogue does not interrupt");
speech.setGain("dialogue", 0);
near(speech.effectiveGain(sm.handle), 0.6, "muted dialogue does not duck in this policy");
check(speech.active.has(newLine.handle), "mute is not stop");
speech.setGain("dialogue", 1);
near(speech.effectiveGain(sm.handle), 0.3, "unmuted dialogue restores duck");
speech.advance(2.25);
near(speech.effectiveGain(sm.handle), 0.6, "natural expiry releases duck");
invariant(speech);

// C. Global cap, equal-priority ties and expiry boundaries.
const tiny = new AudioDirector(1);
const tm = tiny.play(event("tm", "theme", 0, "app"));
check(tiny.play(event("td", "line")).stolen === tm.handle, "global replacement");
check(tiny.play(event("tu", "ui")).status === "dropped", "global budget drop");
invariant(tiny);
const ties = new AudioDirector();
const first = ties.play(event("f", "water"));
ties.play(event("g", "water"));
check(ties.play(event("h", "water")).status === "dropped", "equal priority stays");
check(ties.play(event("i", "bell")).stolen === first.handle, "serial breaks equal start");
ties.advance(0.5);
check(ties.active.size === 0, "end boundary is exclusive");
invariant(ties);

// D. Bounded event memory is intentionally not an eternal guarantee.
const memory = new AudioDirector(5, 2);
memory.play(event("one", "ui"));
memory.advance(0.25);
check(memory.play(event("one", "ui", 0.25)).status === "duplicate", "TTL remembers ended cue");
memory.play(event("two", "ui", 0.25));
memory.play(event("three", "ui", 0.25));
check(!memory.seen.has("one"), "oldest ID evicted by memory cap");
check(memory.play(event("one", "ui", 0.5)).status === "played", "evicted ID may play again");
const ttl = new AudioDirector();
ttl.play(event("same", "ui"));
check(ttl.play(event("same", "ui", 10)).status === "played", "TTL expires at boundary");
invariant(memory);
invariant(ttl);

// E. Bad external inputs must not advance time or allocate a voice.
const invalid = new AudioDirector();
for (const bad of [
  event("", "water"), event("x", "missing"),
  event("x", "water", NaN), event("x", "water", -1),
  event("x", "water", 0, "")
]) {
  mustThrow(() => invalid.play(bad), "reject invalid event");
  check(invalid.active.size === 0 && invalid.now === 0, "invalid event unchanged");
}
mustThrow(() => invalid.setGain("unknown", 0.5), "unknown group");
mustThrow(() => invalid.setGain("music", Infinity), "nonfinite gain");
mustThrow(() => invalid.setGain("sfx", -0.1), "negative gain");
mustThrow(() => new AudioDirector(0), "zero voice limit");
invalid.advance(1);
mustThrow(() => invalid.advance(0.5), "backward clock");

// F. Reproducible stress trace; no real audio rendering or benchmark.
const stress = new AudioDirector();
const names = Object.keys(CUES);
for (let i = 0; i < 1000; i++) {
  const at = i / 8;
  const owner = i % 2 ? "garden:A" : "garden:B";
  stress.play(event("stress:" + i, names[i % names.length], at, owner));
  if (i % 13 === 0) stress.unload(owner, at);
  if (i % 17 === 0 && stress.active.size > 0)
    stress.stop(stress.active.keys().next().value, at);
  if (i % 19 === 0) stress.setGain("dialogue", i % 38 === 0 ? 0 : 1);
  invariant(stress);
}
stress.dispose(stress.now);
check(stress.active.size === 0 && stress.seen.size === 0, "dispose releases state");
console.log(JSON.stringify({
  allChecksPassed: true,
  checks,
  finalVoices: stress.active.size,
  rememberedEvents: stress.seen.size
}, null, 2));
```

Với đúng phiên bản mã trên, đầu ra hoàn chỉnh là:

```json
{
  "allChecksPassed": true,
  "checks": 19915,
  "finalVoices": 0,
  "rememberedEvents": 0
}
```

Chương trình phải kết thúc bình thường, in `allChecksPassed: true`, `finalVoices: 0` và `rememberedEvents: 0`. Trường `checks` cho biết số điều kiện được kiểm tra trong đúng phiên bản mã; nó không phải số khung âm thanh đã render.

### 8.1. Đọc ca vườn theo từng bước

Lúc đầu có theme, wind, water, line và ui: tổng 5 voice. Hai SFX là water ưu tiên 20 và ui ưu tiên 30. Bell ưu tiên 60 đến ở `t = 0,125`:

- Nhóm SFX đã đạt cap 2, nên chỉ xét hai SFX.
- Water thấp điểm hơn ui, nên water bị thay.
- Theme tuy chỉ có priority 10 vẫn được giữ trong bước này; cắt theme không làm nhóm SFX có chỗ.
- Có lời thoại, nên Music/Ambience bị nhân duck 0,5.
- Event bell trùng ID không tạo thêm voice hoặc kéo dài thời lượng.

Sau khi dừng line, Music trở về tích gain người dùng hiện tại, không trở về một giá trị lưu cũ. Tại `t = 0,5`, ui đã tự hết vì kết thúc ở `0,25`. Bell bắt đầu `0,125` và kéo dài `0,5`, nên chưa hết ở `0,5`; nó sẽ kết thúc tự nhiên ở `0,625` nếu không bị dừng.

`unload("garden:1", 0.5)` vì vậy loại wind và bell, trả về 2. Theme còn vì có scope global. Lệnh unload với owner app cũng không tự loại global theme; lệnh stop theo handle vẫn làm được.

### 8.2. Bất biến nào đã được kiểm tra?

Bộ kiểm tra xác nhận các đặc tính logic:

- Tổng active không vượt giới hạn.
- Từng vai trò không vượt cap.
- Voice tồn tại có end lớn hơn thời gian hiện tại.
- Vai trò trỏ đúng bus trong policy.
- Gain mỗi nhánh là số hữu hạn trong khoảng quy định.
- Không có hai loop cùng cue và owner.
- Bộ nhớ event ID không vượt cap.
- Dọn toàn bộ xong thì không còn active hoặc event ID.

Nó **không** chứng minh tổng đầu ra không clipping, lời thoại dễ nghe, âm không bị click, CPU thấp hoặc độ trễ đủ tốt. Một tập gain đúng và một tập tệp sai vẫn tạo trải nghiệm âm thanh tệ.

### 8.3. Giới hạn quan trọng của thiết kế mẫu

`log` tăng theo số quyết định và chỉ phục vụ chạy thử hữu hạn. Trong ứng dụng chạy lâu, thay bằng ring buffer, bộ đếm tổng hợp hoặc exporter có giới hạn; không giữ mọi log mãi trong RAM.

`active` và `seen` được để public cho người học quan sát, không nên để mã gameplay sửa trực tiếp khi tích hợp. Có thể dùng trường private, snapshot chỉ đọc và API chẩn đoán riêng.

Hết hạn ở đây dựa trên duration khai báo, không dựa trên sample đã phát. Không dùng nó để đồng bộ phụ đề chính xác theo âm thật hoặc hẹn một sự kiện gameplay chính xác theo thiết bị.

`dialogueAudibleByPolicy` chỉ là tên cho một phép suy luận chính sách: gain khác 0 và có voice Dialogue. Nó không đo nội dung đang có mẫu khác 0, không xét khoảng cách hoặc trạng thái thiết bị. Với backend thật, nên đổi tên/định nghĩa cho đúng điều kiện dự án sử dụng.

Stop, steal và unload thu hồi ngay trong mô hình. Nếu backend cần fade-out giữ voice thêm một khoảng, phải tính cả voice đang fade vào ngân sách hoặc dùng ngân sách chuyển tiếp riêng. Không âm thầm cho nhiều nguồn đang tắt tồn tại ngoài cap.

## 9. Đưa bảng phân loại vào engine mà không mất hợp đồng

### 9.1. Adapter cần làm gì?

Giữ bộ điều phối ở mức ý định, rồi gắn adapter thực hiện:

1. Tra cue sang asset đúng nền tảng/ngôn ngữ.
2. Tải hoặc đảm bảo tài nguyên sẵn sàng.
3. Tạo/nhận nguồn phát từ pool theo quy tắc backend.
4. Gắn bus, gain, vị trí và callback trước khi bắt đầu khi API yêu cầu.
5. Lưu ánh xạ handle logic → nguồn/callback token.
6. Xử lý kết thúc, dừng, mất owner và tải thất bại bằng đường thu hồi idempotent.
7. Gỡ callback/nguồn đúng vòng đời; không để callback cũ sửa lần phát mới.

“Idempotent” ở đây nghĩa là dọn lại cùng một handle không gây hỏng trạng thái. Tình huống điển hình: cảnh đóng gần lúc nguồn âm kết thúc; cả hai đường dọn có thể cùng được gọi.

Phải có câu trả lời khi asset chưa tải xong:

- Bỏ SFX ngắn đã quá ngữ cảnh, thay vì phát tiếng tưới sau khi người chơi đi xa.
- Cho nhạc chờ trạng thái sẵn sàng có kiểm soát.
- Giữ nội dung hội thoại bằng văn bản nếu voice lỗi.
- Hủy yêu cầu đang tải khi owner đã mất.
- Kiểm tra generation token trước khi callback tải tạo nguồn.

Không tạo callback “sau khi tải xong cứ play” mà không xét lại owner, trạng thái cài đặt và thời hạn sự kiện.

### 9.2. Godot

`AudioStreamPlayer` phù hợp phát không vị trí; các biến thể 2D/3D dành cho phát theo vị trí. Thuộc tính `bus` chọn nhóm đầu ra; cần kiểm tra tên bus vì bus thiếu có thể rơi về Master. Tín hiệu `finished` không được phát cho mọi kiểu dừng, nên đường dọn khi stop/đóng cảnh phải được thiết kế riêng. [Godot: AudioStreamPlayer](https://docs.godotengine.org/en/stable/classes/class_audiostreamplayer.html)

Một ánh xạ ban đầu có thể là player nhạc dưới dịch vụ ứng dụng, player môi trường dưới owner cảnh và pool SFX có handle riêng. Nếu pool sống toàn ứng dụng, đừng nhầm nơi chứa node với quyền sống của cue: một SFX scope scene trong pool global vẫn phải dừng khi scene owner đóng.

Khi dùng giới hạn polyphony có sẵn, kiểm tra chính sách nguồn nào bị cắt thay vì cho rằng nó giống thuật toán ưu tiên trong bài. Không bật đồng thời hai cơ chế loại voice mà không xác định lớp nào sở hữu quyết định cuối.

### 9.3. Unity

`AudioSource.outputAudioMixerGroup` là điểm nối nguồn với nhóm mixer; `spatialBlend` liên quan mức áp dụng không gian hóa 3D. Vai trò Music/Dialogue vẫn là metadata của dự án, không thể suy hoàn toàn từ một thuộc tính spatial. [Unity: AudioSource](https://docs.unity.com/en-us/engine/6000.0/script-reference/unityengine/audiosource)

Audio Mixer tổ chức nhóm và chuỗi xử lý, hỗ trợ bố cục mix. Thiết kế người dùng chỉnh volume cần tách khỏi các thay đổi trạng thái tạm thời. Kiểm tra hỗ trợ trên nền tảng đích thay vì suy từ Editor; tài liệu Unity lưu ý Web hỗ trợ Audio Mixer có giới hạn. [Unity: Audio Mixer](https://docs.unity.com/en-us/engine/6000.0/manual/audio/mixer/mixer)

Không cần tạo một GameObject mới cho mỗi mục trong bảng cue. Có thể dùng pool, nhưng mỗi lần phát vẫn cần danh tính riêng. Một component dùng cho nhiều one-shot không có nghĩa mọi one-shot có thể bị dừng độc lập theo cách thuật toán mẫu đòi hỏi. Chọn cấu trúc backend sau khi xác định loại quyền điều khiển cần có.

### 9.4. Web Audio

Web Audio mô hình hóa định tuyến bằng đồ thị node; `GainNode` là một thành phần để điều khiển gain. Một adapter có thể tạo nhóm gain theo vai trò và master, rồi nối nguồn vào nhóm tương ứng. Quy tắc bắt đầu/kết thúc của source và đồng hồ âm thanh phải theo API, không lấy vòng lặp render hình làm bộ lập lịch mẫu âm. [W3C: Web Audio Recommendation 2021](https://www.w3.org/TR/2021/REC-webaudio-20210617/)

Ví dụ Node.js ở bài không triển khai đồ thị đó và không kiểm tra quyền phát âm của trình duyệt. Bản web thực cần quy trình khởi tạo âm phù hợp tương tác người dùng, xử lý trạng thái context và thử trên các trình duyệt/nền tảng mục tiêu.

Không giữ một giả định “giây của simulation luôn bằng giây audio”. Pause trò chơi, thay time scale hoặc tab bị hạn chế đều có thể làm các đồng hồ khác nhau. Khi đồng bộ cần chính xác, ghi rõ phép đổi và ai sở hữu lịch phát.

## 10. Quy trình kiểm tra trong nguyên mẫu có âm thật

Thực hiện ở mức nghe thoải mái do người thử tự chọn, bắt đầu nhỏ và cho phép dừng bất kỳ lúc nào. Không dùng thử nghiệm “tăng dần đến khi khó chịu” để chứng minh mix tốt.

### 10.1. Kiểm tra chức năng từng nhóm

Tạo cảnh thử có thể bật riêng từng cue và hiển thị cue ID, owner, bus, handle:

- Hạ Music về 0: nhạc mẫu im, UI và lời thoại vẫn hoạt động.
- Hạ SFX về 0: tiếng tưới/UI theo cấu hình mẫu im, nhạc không bị tắt.
- Hạ Ambience về 0: lớp gió im mà không làm mất nội dung hướng dẫn.
- Hạ Dialogue về 0: phụ đề và trạng thái hội thoại vẫn đúng; duck thực hiện theo policy đã công bố.
- Hạ Master về 0: không còn âm từ các nhánh trò chơi; kiểm tra xem có nguồn bỏ qua mixer không.
- Khôi phục từng giá trị: đúng giá trị người dùng, không “nhảy” do lời thoại vừa kết thúc.

Kết quả phải kiểm tra trên bản build đích, không chỉ nhìn tham số trong cửa sổ editor.

### 10.2. Kiểm tra vòng đời

Lặp chuỗi: vào cảnh → mở hội thoại → bật nguồn môi trường → đổi cảnh → quay lại. Theo dõi số voice, node và tài nguyên sau nhiều lần.

Một dấu hiệu lỗi có giá trị hơn cảm giác “hơi ồn” là: mỗi lần quay lại cảnh số loop gió tăng thêm 1. Nhưng count ổn định vẫn chưa đủ chứng minh không rò tài nguyên giải mã; cần profiler/tài nguyên backend nếu nghi ngờ.

Thử thêm:

- Đóng cảnh ngay khi asset bắt đầu tải.
- Bấm bỏ qua lời thoại gần lúc nguồn kết thúc.
- Dừng âm hai lần cùng handle.
- Tải cảnh mới có cùng tên nhưng owner token khác.
- Đổi ngôn ngữ giữa các đoạn theo chính sách hỗ trợ.
- Mở/tắt menu pause trong lúc có loop.
- Mất và khôi phục khả năng phát của backend nếu nền tảng cung cấp tình huống đó.

### 10.3. Kiểm tra mật độ và khả năng hiểu

Cho nhiều hành động hợp lệ xảy ra gần nhau; ghi rõ cue nào bị drop hoặc thay và vì sao. Không đánh giá bằng số lượng voice đơn thuần: 10 lớp nền nhỏ có thể ít cản lời hơn một âm ngắn ở vùng tần số khó chịu với đoạn thoại.

Tách ba câu hỏi:

1. Logic cấp voice có tuân thủ policy không?
2. Người chơi có hiểu phản hồi và lời thoại không?
3. Backend có đáp ứng CPU, bộ nhớ, độ trễ và đầu ra âm thanh không?

Mỗi câu cần bằng chứng riêng. Log trả `played` chỉ trả lời rằng bộ điều phối đã chấp nhận ý định; không xác nhận loa thực đã phát đúng âm.

Khi đo, ghi nền tảng, phiên bản engine, đầu ra, tần số mẫu/cấu hình liên quan và workload. Không công bố số ms lấy từ vòng lặp JavaScript quản lý Map như “độ trễ âm thanh của game”.

### 10.4. Ghi nhận một ca lỗi có thể sửa được

Ví dụ báo cáo tốt:

“Trong build thử X, owner `garden:17` đã unload ở timestamp Y. Voice `voice-44`, cue wind, scope scene, vẫn active sau lệnh unload. Music đã về mức người dùng đúng; lỗi tập trung ở đăng ký owner của ambience.”

Báo cáo chưa đủ:

“Âm thanh kỳ kỳ sau vài cảnh.”

Chỉ ghi metadata cần thiết. Không cần thu micro hoặc âm thanh môi trường riêng của người dùng để kiểm tra sự kiện game có định tuyến đúng hay không.

## Lỗi thường gặp và cách sửa

| Triệu chứng | Nguyên nhân cần kiểm tra | Cách xử lý cụ thể |
|---|---|---|
| Music = 0 nhưng một đoạn nhạc vẫn nghe | Cue chuyển đoạn đi thẳng Master | Sửa routing catalog/adapter; thử mọi nhánh nhạc với Music = 0 |
| SFX = 0 làm mất lời hướng dẫn | Dialogue bị gộp vào SFX ngoài thiết kế | Tách quyền điều khiển hoặc ghi rõ nhóm; giữ văn bản thay thế |
| Mỗi lần vào cảnh âm nền dày hơn | Loop không có owner/token hoặc init nhiều lần | Dedupe loop theo cue/owner và dọn scene owner |
| Tiếng click UI bị mất khi tưới nhanh | UI dùng chung ngân sách, không có bảo đảm | Điều chỉnh cap/priority hoặc thêm bus/ngân sách UI riêng |
| Nhạc bật lớn sai sau lời thoại | Trả về gain cũ, ghi đè cài đặt mới | Tách user gain với duck state; tính lại từ trạng thái hiện tại |
| Duck kẹt sau khi bỏ qua câu | Chỉ dọn qua callback kết thúc tự nhiên | Dọn chung cho stop, stolen, unload và natural end |
| Hai câu hướng dẫn nói chồng | Nhầm số asset với giới hạn voice hội thoại | Dùng policy/quyền sở hữu lượt hội thoại rõ ràng |
| Cảnh mới bỗng phát tiếng tưới cũ | Callback tải không kiểm tra owner/thời hạn | Gắn generation token, hủy hoặc bỏ sự kiện quá hạn |
| Log played nhưng không nghe | Asset/context/output/routing hoặc mute | Kiểm tra từng tầng; đừng sửa state gameplay để ép nghe |
| Âm quá gắt dù gain từng voice nhỏ | Tổng tín hiệu hoặc hiệu ứng vượt headroom | Đo mix đầu ra; chỉnh nội dung/gain/routing, không chỉ giảm cap |
| Mute làm nhạc khởi đầu lại liên tục | Mute được triển khai bằng stop/restart không chủ ý | Quy định giữ playhead hay dừng; thử chuyển mute lặp lại |
| Tắt cảnh cũ làm im cảnh mới | Owner dùng tên tái sử dụng, callback cũ còn sống | Dùng token theo lần tải và kiểm tra token callback |
| Event cũ phát lại sau thời gian dài | Dedupe TTL/bộ nhớ hữu hạn đã hết | Chấp nhận phạm vi hoặc bổ sung giao thức sự kiện đúng tầng |
| Cần nghe câu để nhiệm vụ hoàn thành | Game state phụ thuộc voice finished | Chuyển quyền quyết định sang hệ thống nhiệm vụ/hội thoại |

Đừng sửa mọi lỗi bằng cách nâng priority. Nếu tất cả cue đều “khẩn cấp”, thuật toán không còn biểu diễn sự khác biệt. Nếu một âm tắt không đúng thanh trượt, tăng priority không sửa được routing.

## Bài thực hành

Mỗi bài độc lập, không cộng dồn trạng thái giữa các bài. Có thể dùng bảng hoặc kiểm thử bằng mã; ghi giả định trước kết luận.

### Bài 1 — Phân loại tình huống nhập nhằng

Trò chơi có năm âm:

1. Một bản hát có lời phát từ radio trong nhà kính, không chứa thông tin nhiệm vụ.
2. Một tiếng nói “Cây này cần ít nước” cần người chơi hiểu.
3. Tiếng người trò chuyện xa không nghe rõ từ khu chợ trang trí.
4. Âm xác nhận mở bảng nhiệm vụ.
5. Tiếng quạt chạy suốt khi nhà kính đang mở.

Với từng âm, chọn vai trò chính, không gian hóa và owner. Giải thích một lựa chọn có thể khác giữa hai dự án mà không phải lỗi.

### Bài 2 — Tính gain mà không ghi đè người dùng

Một voice Music có gain asset 0,8. Người dùng đặt Music 0,5 và Master 0,75. Duck Dialogue bằng 0,4.

a) Tính gain nhánh khi có lời thoại.  
b) Trong khi câu vẫn nói, Music được người dùng đổi thành 0,25. Tính gain mới.  
c) Lời thoại dừng. Gain nhánh phải là bao nhiêu?  
d) Có được suy từ kết quả rằng mức âm tại tai bằng đúng một phần trăm tương ứng không?

### Bài 3 — Chọn voice bị thay

Đây là snapshot giả định độc lập để áp dụng policy, không phải yêu cầu dựng lại nguyên catalog cố định ở mục 8. Dùng quy tắc ưu tiên của ví dụ, tổng cap 5 và cap SFX 2; cue SFX mới trong bài tập có priority 25. Các voice đang có:

| Handle | Vai trò | Priority | Bắt đầu |
|---|---|---:|---:|
| m | Music | 10 | 0 |
| a | Ambience | 10 | 0 |
| w1 | SFX | 20 | 1 |
| w2 | SFX | 30 | 2 |
| d | Dialogue | 80 | 3 |

Một cue SFX mới priority 25 đến ở giây 3,1. Giả sử chưa voice nào hết hạn.

a) Handle nào bị thay, vì sao không chọn m hoặc a?  
b) Sau đó một SFX priority 25 khác đến ngay, xử lý thế nào?  
c) Nếu đây là UI quan trọng và không chấp nhận bị drop, hãy nêu một thay đổi policy có thể kiểm thử thay vì chỉ nói “tăng volume”.

### Bài 4 — Thu hồi đúng chủ sở hữu

Một director mới có ba voice loop:

- Theme, scope global, owner `app`.
- Wind, scope scene, owner `garden:4`.
- Fountain, scope scene, owner `garden:5`.

Tại giây 8, gọi `unload("garden:4", 8)`. Không voice nào tự hết.

a) Voice nào còn?  
b) Gọi tiếp `unload("app", 8)` có dừng theme không?  
c) Khi ứng dụng chuyển sang trạng thái cần dừng nhạc, phải dùng quyền điều khiển nào?  
d) Vì sao owner `garden` không có số lần tải dễ gây lỗi hơn?

### Bài 5 — Tìm lỗi ở vòng đời lời thoại

Một lập trình viên thực hiện: khi bắt đầu câu, lưu Music vào `oldMusic` rồi đặt 0,2; khi signal natural finished đến thì đặt Music về `oldMusic`. Không có đường dọn khác.

Trong lúc câu đang chạy, người chơi đổi Music xuống 0,1, sau đó bỏ qua câu. Nêu ít nhất ba lỗi có thể xảy ra và phác cách sửa không phụ thuộc một callback duy nhất. Không cần viết API engine cụ thể.

### Bài 6 — Phạm vi của bằng chứng

Một nhóm chạy ví dụ Node.js, mọi check pass, rồi viết: “Hệ thống âm thanh đã được xác nhận không clipping, luôn dễ nghe, không rò bộ nhớ và có độ trễ thấp trên điện thoại.”

Tách từng mệnh đề thành:

- Điều nào bộ kiểm thử hiện tại thực sự hỗ trợ?
- Điều nào cần thêm bằng chứng và bằng chứng gì?
- Điều nào còn sai ngay trong thiết kế log của ví dụ nếu chạy vô hạn?

<details>
<summary>Gợi ý đối chiếu sáu bài tập</summary>

**Bài 1.** Một phương án nhất quán: radio → Music, có vị trí, owner thực thể radio/cảnh; câu hướng dẫn → Dialogue, vị trí tùy cách trình bày, owner hội thoại; đám đông → Ambience, theo vùng, owner cảnh; âm mở bảng → SFX/UI không vị trí, owner màn giao diện; quạt → Ambience có vị trí, owner quạt/cảnh. Radio có thể thuộc nhóm âm thế giới ở một dự án khác nếu thanh trượt được thiết kế và giải thích theo cách đó. Có tiếng người không đủ để tự động xếp Dialogue.

**Bài 2.** a) `0,8 × 0,5 × 0,75 × 0,4 = 0,12`. b) `0,8 × 0,25 × 0,75 × 0,4 = 0,06`. c) Duck trở về 1 nên `0,8 × 0,25 × 0,75 = 0,15`; không trả về giá trị Music cũ 0,5. d) Không. Đây là tích gain biên độ theo mô hình, không phải độ to cảm nhận hay dB SPL tại tai.

**Bài 3.** a) SFX đã đầy, ứng viên nằm trong SFX; w1 có priority 20 thấp nhất và nhỏ hơn 25 nên bị thay. Cắt m/a không giải phóng slot nhóm SFX. b) Hai SFX hiện có priority 25 và 30; cue mới 25 không lớn hơn nghiêm ngặt mức thấp nhất 25 nên bị drop. c) Ví dụ tách ngân sách UI, dự trữ slot UI, hoặc policy cho loại UI cụ thể. Cần kiểm thử burst UI và SFX, đồng thời không làm nội dung cần hiểu khác bị cắt ngoài ý muốn. Tăng gain không cấp thêm voice.

**Bài 4.** a) Theme và fountain còn; wind bị dừng. b) Không, unload chỉ nhắm scope scene. c) Stop handle theme hoặc dispose dịch vụ nếu thực sự đóng toàn bộ âm của director. d) Tên không có token có thể bị tái sử dụng khi lần tải cũ chưa dọn xong, khiến callback/lệnh unload cũ chạm vào nguồn của lần tải mới.

**Bài 5.** Natural finished không nhất thiết xảy ra sau skip/stop nên duck có thể kẹt. Nếu finished vẫn đến sau khi người dùng đổi Music, khôi phục oldMusic ghi đè lựa chọn mới. Nhiều câu chồng hoặc callback muộn có thể trả sai trạng thái. Sửa bằng user gain riêng, state duck riêng tính từ tập yêu cầu/voice còn hiệu lực và đường dọn idempotent cho mọi kết thúc. Tầng hội thoại quản lý skip/hoàn thành nội dung, không bắt game chờ nguồn âm.

**Bài 6.** Check pass hỗ trợ tính nhất quán policy ở các ca đã chạy: cap, routing logic, gain từng nhánh, dedupe hữu hạn và thu hồi trong mô hình. Không chứng minh không clipping vì chưa có tổng tín hiệu mẫu; cần đo mix thực. Không chứng minh dễ hiểu; cần đánh giá nội dung/mix với cách trình bày và người dùng phù hợp, không ép mức âm. Không chứng minh độ trễ thiết bị hay tài nguyên backend; cần build đích và phép đo/profiler. `log` là mảng tăng không giới hạn trong bản học nên không được kết luận bộ nhớ luôn bounded chỉ vì active/seen bị giới hạn.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao phân loại chỉ bằng đuôi tệp hoặc thời lượng thường sai?
2. Một voice loop có đồng nghĩa với một ambience không?
3. Khác nhau giữa event ID và handle là gì?
4. Vì sao cap nhóm cần được xét trước ứng viên thay toàn cục?
5. Khi Dialogue bị mute, duck có bắt buộc giữ nguyên ở mọi trò chơi không?
6. Vì sao stop và natural end cần đi về cùng một hợp đồng dọn nhưng không nhất thiết cùng callback?
7. Điều gì vẫn có thể tăng bộ nhớ dù active voice và seen ID đều bị chặn?
8. Đâu là giới hạn của một kết quả `played` từ bộ điều phối?

<details>
<summary>Đáp án gợi ý tám câu hỏi tự kiểm tra</summary>

1. Đuôi tệp cho biết cách lưu/giải mã, còn thời lượng chỉ mô tả độ dài. Vai trò phụ thuộc công việc của âm trong trải nghiệm: một giọng hát ở radio có thể là Music, còn câu hướng dẫn rất ngắn vẫn là Dialogue.
2. Không. Loop là kiểu thời gian; một tiếng máy bơm giữ nút có thể là SFX, một chủ đề màn hình chính có thể là Music, còn ambience cũng có thể gồm những sự kiện rời có khoảng nghỉ.
3. Event ID nhận diện một yêu cầu có ý nghĩa để loại bản gửi trùng trong cửa sổ nhớ; handle nhận diện một lần phát để dừng/thu hồi. Hai hành động mới dùng cùng cue vẫn cần event ID khác, và một yêu cầu bị drop có thể không nhận handle nào.
4. Khi nhóm đã đầy, chỉ bỏ voice trong chính nhóm đó mới giải phóng được slot nhóm. Nếu cắt một ambience để nhận SFX thứ ba trong cap SFX 2, ta vừa mất nền vừa không sửa điều kiện vi phạm; chỉ khi nhóm còn chỗ nhưng tổng đầy mới xét toàn cục.
5. Không. Mẫu chọn bỏ duck khi gain Dialogue hoặc Master bằng 0; trò khác có thể duck theo quyền giữ lượt hội thoại, kể cả trong khoảng lặng. Cần công bố policy và kiểm thử, không suy rằng mute đồng nghĩa stop hoặc cùng hành vi ở mọi sản phẩm.
6. Cả hai đều phải trả tài nguyên và cập nhật tập voice/duck nhất quán, nhưng API có thể không phát natural-finished khi gọi stop hay rời cảnh. Đường thu hồi idempotent dùng chung hợp đồng; mỗi nguồn kết thúc chủ động gọi nó thay vì trông vào một signal duy nhất.
7. Mảng log không giới hạn, tài nguyên đã giải mã ở backend, callback bị giữ hoặc cache ngoài director vẫn có thể tăng. Chặn active/seen chỉ giới hạn hai cấu trúc đó; cần log có giới hạn và bằng chứng tài nguyên trên build thật.
8. Nó chỉ xác nhận policy chấp nhận yêu cầu và cấp voice logic. Asset, đồ thị routing, trạng thái context, thiết bị hoặc mute vẫn có thể khiến không nghe; khả năng hiểu, clipping, độ trễ và mức âm thực phải được xác minh riêng.

</details>

## Checklist nghiệm thu

Trước khi nối backend hoặc bàn giao bảng âm, đánh dấu từng điều kiện bằng bằng chứng cụ thể:

- [ ] Mỗi cue có vai trò/bus hợp lệ và owner theo đúng lần tồn tại; validator từ chối cue/bus không tồn tại.
- [ ] Mỗi loop có đường dừng rõ ràng; gửi lại cùng cue/owner không làm tăng số voice.
- [ ] Tắt từng thanh trượt chỉ tác động đúng phạm vi công bố, kể cả nhạc chuyển cảnh và âm UI.
- [ ] Log/hiển thị chẩn đoán phân biệt được “không cấp voice”, “asset lỗi” và “không nghe do cài đặt”.
- [ ] Mất âm hoặc mute không làm mất thông tin thiết yếu hay chặn tiến trình trò chơi; có phản hồi thay thế thích hợp.
- [ ] Các ca callback cũ, skip và chuyển cảnh đã kiểm tra riêng; dọn lặp không chạm voice mới.
- [ ] Có kế hoạch và kết quả kiểm tra âm thật ngoài các check logic; ghi rõ build/nền tảng/thiết bị khi đưa ra kết luận.
- [ ] Kiểm thử riêng cap nhóm, cap toàn cục, ưu tiên bằng nhau và trường hợp không có nạn nhân điểm thấp hơn.
- [ ] User gain tách khỏi duck; đổi Music khi đang thoại rồi stop/skip vẫn khôi phục đúng tích gain hiện tại.
- [ ] TTL và giới hạn entry của dedupe được ghi rõ; không mô tả chúng thành bảo đảm đúng-một-lần vĩnh viễn.
- [ ] Active, callback, cache và log có chính sách giới hạn/thu hồi; không suy hết rò bộ nhớ chỉ từ active = 0.
- [ ] Hồ sơ kiểm thử phân biệt đo mix/clipping, đánh giá khả năng hiểu và đo độ trễ; không suy ngưỡng nghe an toàn từ gain số.

## Tài liệu tham khảo

Các nguồn dưới đây được đối chiếu khi soạn bài. Chúng giải thích nền tảng/API, không xác nhận cue, priority, giới hạn 5 voice hoặc kết quả thiết kế khu vườn trong bài. Khóa phiên bản engine và kiểm tra tài liệu của nền tảng đích; đường `stable` có thể thay đổi.

1. [W3C — Web Audio API, Recommendation 17-06-2021](https://www.w3.org/TR/2021/REC-webaudio-20210617/): mô hình đồ thị, node, gain và vòng đời nguồn; dùng bản có ngày cố định thay vì nhầm bản nháp mới là chuẩn đã chốt.
2. [Godot — Audio buses](https://docs.godotengine.org/en/stable/tutorials/audio/audio_buses.html): định tuyến và tổ chức bus.
3. [Godot — AudioStreamPlayer](https://docs.godotengine.org/en/stable/classes/class_audiostreamplayer.html): nguồn không vị trí, bus, giới hạn phát và phạm vi tín hiệu kết thúc.
4. [Unity 6.0 — Audio Mixer](https://docs.unity.com/en-us/engine/6000.0/manual/audio/mixer/mixer): cấu trúc nhóm và xử lý; đối chiếu giới hạn nền tảng.
5. [Unity 6.0 — AudioSource](https://docs.unity.com/en-us/engine/6000.0/script-reference/unityengine/audiosource): routing mixer và thuộc tính nguồn.
6. [W3C WAI — Understanding SC 1.4.2 Audio Control](https://www.w3.org/WAI/WCAG22/Understanding/audio-control.html): phạm vi yêu cầu điều khiển âm tự phát trên trang web và lý do tránh gây cản trở.
