# Vai trò của lập trình, thiết kế, mỹ thuật và âm thanh

> **Trọng tâm bài học:** phân biệt đầu ra và trách nhiệm của bốn chuyên môn trong cùng một tính năng có thể chơi, thay vì chia dự án thành bốn phần tách rời. **Nguyên tắc cốt lõi:** luật và trạng thái phải có nguồn xác nhận thống nhất; hình ảnh, âm thanh và mã chỉ hoàn tất khi cùng truyền đạt đúng một kết quả cho người chơi.

Một thao tác nhặt đồng xu có thể chỉ diễn ra trong một khoảnh khắc, nhưng nó chứa công việc của nhiều chuyên môn: luật quyết định khi nào được nhặt, chương trình xác nhận va chạm và tăng điểm, hình ảnh cho biết đồng xu đã biến mất, âm thanh báo thao tác thành công. Nếu một phần không khớp, người chơi có thể không hiểu điều vừa xảy ra dù từng tệp riêng lẻ đều có vẻ đúng.

Bài học này xem bốn vai trò như bốn góc nhìn cùng tạo nên **một trải nghiệm có thể chơi và kiểm chứng**, không phải bốn công đoạn làm xong rồi chuyển việc một chiều. Các cách chia việc và thông số trong ví dụ là phương án minh họa của bài học, không phải cơ cấu bắt buộc của mọi studio.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt trách nhiệm chính và sản phẩm bàn giao của lập trình, thiết kế trò chơi, mỹ thuật và âm thanh.
- Giải thích sự khác nhau giữa luật chơi, trạng thái trong chương trình và phản hồi nghe nhìn.
- Viết một thỏa thuận bàn giao ngắn cho một tính năng có đủ bốn chuyên môn tham gia.
- Phân loại một lỗi trải nghiệm và xác định những người cần phối hợp thay vì mặc định lỗi thuộc lập trình viên.
- Dùng một bản chơi thử nhỏ để kiểm tra cả tính đúng đắn lẫn khả năng truyền đạt thông tin cho người chơi.

## 1. Vai trò là trách nhiệm, không đồng nghĩa với số người

**Vai trò** là một nhóm trách nhiệm và quyết định cần được thực hiện. **Chức danh** là cách một tổ chức đặt tên cho vị trí. **Người thực hiện** là người đang đảm nhận trách nhiệm đó trong dự án cụ thể. Ba khái niệm này không luôn trùng nhau.

Trong một nhóm nhỏ, một người có thể vừa lập trình vừa thiết kế luật; một người khác có thể làm hình ảnh, giao diện và âm thanh. Trong nhóm lớn, lập trình có thể tách thành gameplay, đồ họa, công cụ, mạng và âm thanh; mỹ thuật có thể tách thành concept, nhân vật, môi trường, hiệu ứng và hoạt họa. Vì vậy, đừng suy rằng một game cần đúng bốn người hoặc ai giữ chức danh nào thì không được góp ý sang lĩnh vực khác. Danh mục nghề nghiệp của [Microsoft Game Dev](https://developer.microsoft.com/en-us/games/resources/industry-careers/) cũng phân biệt các chuyên môn như game design, engineering, visual arts, animation và audio, thay vì đồng nhất toàn bộ công việc với viết mã.

Để phối hợp được, nhóm nên làm rõ ba câu hỏi cho mỗi đầu ra:

1. Ai chủ trì tạo ra và cập nhật đầu ra này?
2. Ai cần tham gia trước khi chốt vì thay đổi sẽ ảnh hưởng tới phần việc của họ?
3. Ai xác nhận nó đạt yêu cầu trong bản game đã tích hợp?

Ví dụ, người thiết kế chủ trì thông số “thu thập đủ ba đồng xu để thắng”, nhưng lập trình cần xác nhận điều kiện đếm và xử lý trùng; người làm hình ảnh và âm thanh cần biết có phân biệt đồng xu cuối cùng hay không. Không nên để một lựa chọn quan trọng chỉ tồn tại trong cuộc trò chuyện giữa hai người.

## 2. Thiết kế trò chơi: xác định người chơi làm gì và vì sao

**Thiết kế trò chơi** không chỉ là nghĩ ra ý tưởng hoặc viết cốt truyện. Trách nhiệm cốt lõi là biến mục tiêu trải nghiệm thành luật, lựa chọn, thử thách và phản hồi có thể kiểm chứng.

Một phát biểu như “game phải vui và hồi hộp” chưa đủ để triển khai. Người thiết kế cần chuyển nó thành giả thuyết cụ thể, chẳng hạn: “Người chơi nhận ra mục tiêu thu thập trong lượt đầu; ba mục tiêu được đặt đủ xa để việc chọn đường đi tạo ra quyết định.” Giả thuyết có thể bị bác bỏ khi chơi thử, và đó là thông tin hữu ích để điều chỉnh.

### Những quyết định thiết kế thường gặp

- **Mục tiêu và điều kiện kết thúc:** cần đạt điều gì, thắng hoặc thua khi nào?
- **Hành động hợp lệ:** người chơi được di chuyển, tương tác, tạm dừng hoặc chơi lại trong trạng thái nào?
- **Luật và tài nguyên:** điểm, thời gian, lượt, năng lượng được thay đổi bằng quy tắc nào?
- **Thử thách và tiến triển:** điều gì khiến lựa chọn có ý nghĩa, mức khó tăng ra sao?
- **Thông tin và phản hồi:** người chơi cần biết gì trước và sau hành động?
- **Thông số để thử nghiệm:** tốc độ, khoảng cách, thời hạn hoặc thời gian báo hiệu nên được chỉnh ở đâu?

Đầu ra hữu ích có thể là bảng luật, sơ đồ trạng thái, bố cục màn chơi dạng khối đơn giản, danh sách tình huống biên và ghi chép chơi thử. Một tài liệu dài nhưng không trả lời được “nhặt đồng xu cuối cùng đúng lúc hết giờ thì chuyện gì xảy ra?” vẫn để lại khoảng trống thiết kế.

Thiết kế cũng không có nghĩa là áp đặt mọi chi tiết cho người khác. Nếu một hiệu ứng làm vật thể khó nhìn hoặc một luật khó triển khai trong thời hạn, người thiết kế cần cùng các chuyên môn khác tìm phương án giữ được mục tiêu trải nghiệm trong giới hạn dự án.

## 3. Lập trình: hiện thực hóa luật và bảo vệ tính nhất quán

**Lập trình game** xây dựng hành vi có thể thực thi: nhận đầu vào, cập nhật trạng thái, xử lý tương tác, kết nối nội dung và phản hồi theo luật đã thống nhất. Không phải game nào cũng cần tự viết engine, hệ vật lý hay bộ phát âm thanh từ đầu; lựa chọn dùng khả năng có sẵn của engine cũng là một quyết định kỹ thuật.

Với một tính năng nhặt vật phẩm, lập trình viên thường phải xử lý:

- Phát hiện tương tác theo quy tắc va chạm đã chọn.
- Ngăn cùng một vật phẩm được tính nhiều lần.
- Cập nhật số lượng thu thập và trạng thái thắng/thua.
- Phát thông báo để giao diện, hiệu ứng và âm thanh cùng phản ứng.
- Cung cấp thông số để người thiết kế chỉnh mà không cần sửa nhiều chỗ trong mã.
- Kiểm tra khi chơi lại, tạm dừng, mất tập trung cửa sổ hoặc thiếu tài nguyên.

### Trạng thái chính và phần trình bày

Điểm số nên được xác định từ logic trò chơi, không suy từ số biểu tượng đang hiển thị. Nếu hiệu ứng biến mất sớm hoặc âm thanh chưa tải xong, luật vẫn phải nhất quán. Ngược lại, trạng thái đúng nhưng người chơi không nhận ra thì tính năng vẫn chưa đạt yêu cầu trải nghiệm.

Một hướng tổ chức là logic phát ra sự kiện mang ý nghĩa như `coin_collected`, rồi các thành phần giao diện và nghe nhìn tiếp nhận sự kiện đó. Đây là cách tách quyết định nghiệp vụ khỏi trình bày; nó không đòi hỏi mọi game phải có một hệ thống sự kiện phức tạp. Trong Godot, cơ chế signal là một ví dụ chính thức cho việc cho các đối tượng phản ứng với thay đổi mà không cần tham chiếu trực tiếp lẫn nhau. Xem [Using signals](https://docs.godotengine.org/en/stable/getting_started/step_by_step/signals.html).

Lập trình viên không nên âm thầm quyết định một luật đang thiếu rồi coi đó là thiết kế đã chốt. Cần ghi rõ câu hỏi, đề xuất phương án và tác động. Chẳng hạn, “bỏ qua tương tác khi đã hết giờ” khác với “cho phép vật phẩm cuối cứu lượt chơi ở khung hình kết thúc”. Hai phương án đều có thể lập trình được nhưng tạo ra trải nghiệm khác nhau.

## 4. Mỹ thuật: làm cho thế giới và thông tin có thể đọc được

**Mỹ thuật game** không chỉ làm hình ảnh đẹp hơn sau khi game đã chạy. Hình dáng, màu sắc, bố cục, chuyển động, ánh sáng và hiệu ứng trực tiếp ảnh hưởng tới việc người chơi hiểu mục tiêu, ước lượng khoảng cách và nhận biết trạng thái.

Trong bài học này, “mỹ thuật” được dùng theo nghĩa rộng để trao đổi về hình ảnh. Ở một nhóm cụ thể, concept art, mô hình 3D, animation, VFX và UI có thể do những vai trò khác nhau phụ trách. Thiết kế UX cũng có thể được chia sẻ giữa người thiết kế trò chơi, người thiết kế giao diện và người nghiên cứu trải nghiệm.

### Từ ý đồ tới tài nguyên dùng được

Một tài nguyên hình ảnh cần nhiều thông tin hơn tên tệp:

| Thông tin bàn giao | Câu hỏi cần trả lời | Ví dụ minh họa |
| :--- | :--- | :--- |
| Chức năng | Người chơi cần nhận ra điều gì? | Vật phẩm còn có thể thu thập |
| Hình dáng và độ nổi bật | Có phân biệt được trên nền và ở kích thước chơi thật không? | Biểu tượng tròn có dấu sao, không chỉ khác màu |
| Kích thước và điểm neo | Đặt tài nguyên theo tọa độ nào? | Ảnh 32 × 32, điểm neo ở giữa |
| Quan hệ với va chạm | Hình nhìn thấy có phản ánh vùng tương tác không? | Vùng nhặt được thỏa thuận riêng, không tự đổi theo từng khung hình ảnh |
| Chuyển động | Khi nào bắt đầu, kết thúc và có thể bị ngắt không? | Hiệu ứng thu thập chỉ là trình bày, không quyết định điểm |
| Cấu hình sử dụng | Tài nguyên được nhập và hiển thị ra sao? | Có nền trong suốt; chọn bộ lọc phù hợp phong cách |

Các con số trong ví dụ là lựa chọn cho nguyên mẫu, không phải chuẩn chung. Với game 3D, thỏa thuận tương tự cần nói tới đơn vị đo, trục hướng, vật liệu, bộ xương và các chuyển động. Với game 2D, tỷ lệ ảnh, điểm neo và cách đặt vùng va chạm thường là những chỗ dễ lệch ngay từ lần tích hợp đầu.

Việc xuất tệp không kết thúc trách nhiệm. Người làm hình ảnh cần kiểm tra tài nguyên **trong bản game ở kích thước hiển thị thực tế**, không chỉ trong phần mềm vẽ. Một biểu tượng rõ ở mức phóng đại có thể khó đọc khi thu nhỏ; một hiệu ứng đẹp có thể che thông tin quan trọng.

## 5. Âm thanh: truyền thông tin, hành động và cảm xúc theo thời gian

Âm thanh giúp người chơi nhận biết hành động đã được chấp nhận, phân biệt sự kiện, cảm nhận nhịp độ và hiểu không gian. Nó không chỉ là một bài nhạc nền phát lặp từ đầu tới cuối.

Các lớp nội dung thường cần phân biệt gồm:

- **Hiệu ứng:** nhặt vật phẩm, bước chân, xác nhận thao tác.
- **Âm thanh môi trường:** gió, nước hoặc tiếng máy tạo cảm giác về không gian.
- **Âm nhạc:** hỗ trợ nhịp độ, tâm trạng và chuyển đoạn.
- **Lời thoại:** thông tin hoặc biểu đạt của nhân vật.
- **Âm thanh giao diện:** thông báo thao tác trên menu, lựa chọn hoặc lỗi.

Không phải trò chơi nhỏ nào cũng cần đủ các lớp này. Chọn ít âm thanh có chức năng rõ thường giúp nguyên mẫu dễ đánh giá hơn là thêm nhiều lớp chưa được phối hợp.

### Tạo tệp âm thanh và triển khai âm thanh là hai phần liên quan

Người thiết kế âm thanh xác định đặc trưng của tín hiệu, cách ghi hoặc tổng hợp, biên tập và phối trộn. Phần triển khai quyết định sự kiện nào kích hoạt, phát ở đâu, phát mấy lần, có chồng lấn không và dừng trong tình huống nào. Một người có thể làm cả hai; nhóm khác có thể tách riêng người tạo nội dung và người lập trình âm thanh.

Ví dụ “phát âm nhặt xu” còn thiếu các câu trả lời:

1. Chỉ phát khi logic xác nhận nhặt thành công hay ngay khi bắt đầu va chạm?
2. Nhặt ba vật phẩm trong cùng một bước cập nhật phát ba âm, một âm gộp hay âm thắng?
3. Khi đã thua, các âm thu thập đang chờ có được phát nữa không?
4. Tắt âm có làm mất thông tin bắt buộc để chơi không?

Trong nguyên mẫu, có thể chia nhóm `Music`, `SFX` và `UI` để kiểm soát riêng nếu cần. Audio bus là một cơ chế định tuyến và xử lý nhóm âm thanh; tài liệu [Godot Audio buses](https://docs.godotengine.org/en/stable/tutorials/audio/audio_buses.html) minh họa cách các tín hiệu được đưa qua bus trước khi ra thiết bị. Tên nhóm và cách phối trong mỗi dự án vẫn cần được nhóm thỏa thuận, không nên suy ra từ tên tệp.

## 6. Một tính năng hoàn chỉnh cần cả bốn góc nhìn

Xét phản hồi “nhặt đồng xu”:

| Góc nhìn | Đóng góp chính | Dấu hiệu chưa hoàn tất |
| :--- | :--- | :--- |
| Thiết kế | Định nghĩa mục tiêu, điều kiện nhặt, thưởng và mức quan trọng của sự kiện | Chưa quyết định đồng xu cuối cùng có phản hồi riêng không |
| Lập trình | Xác nhận nhặt đúng một lần, cập nhật trạng thái, phát sự kiện | Điểm tăng hai lần khi có hai callback va chạm |
| Mỹ thuật | Làm vật phẩm dễ nhận ra, thể hiện thay đổi và kết quả | Vật phẩm đã được tính nhưng vẫn trông như chưa nhặt |
| Âm thanh | Báo hiệu thành công và phân biệt kết quả | Âm thắng lẫn với âm nhặt khiến người chơi không nhận ra kết thúc |

Tính năng không hoàn tất chỉ vì “mã đã xong”, “đã có ảnh” hoặc “đã gửi tệp WAV”. Đầu ra chung cần là một bản có thể chơi trong đó luật, trạng thái và thông tin cho người chơi khớp nhau.

Luồng phối hợp có thể được hình dung như sau:

```mermaid
flowchart TD
    A["Mục tiêu trải nghiệm"] --> B["Luật và tình huống biên"]
    B --> C["Nguyên mẫu logic"]
    B --> D["Ngôn ngữ hình ảnh"]
    B --> E["Ý đồ âm thanh"]
    C --> F["Tích hợp tính năng"]
    D --> F
    E --> F
    F --> G["Chơi thử và quan sát"]
    G --> H["Chốt vấn đề và giả thuyết sửa"]
    H --> B
```

Các nhánh không có nghĩa là mỗi người phải chờ bản luật hoàn hảo rồi mới bắt đầu. Nhóm có thể dùng khối hình, âm đơn giản và thông số tạm để kiểm chứng sớm. Điều cần giữ là mọi người biết **điều gì đang là giả định**, ai chốt giả định đó và bằng chứng nào sẽ khiến nhóm thay đổi.

## 7. Sản phẩm mẫu: gói bàn giao tính năng “Ba ngôi sao”

Đây là một **đặc tả tích hợp hoàn chỉnh ở phạm vi tính năng**, không phải mã nguồn của cả game. Nó dùng chung một tập giả định để thể hiện cách bốn chuyên môn bàn giao và nghiệm thu. Toàn bộ bố cục, thời hạn và tiêu chí bên dưới là dữ liệu học tập do bài học đặt ra.

### 7.1. Mục tiêu và luật đã chốt

Game 2D chơi đơn nhìn từ trên xuống, có một nhân vật và ba ngôi sao trong phòng trống. Người chơi dùng bốn phím hướng để thu thập đủ ba ngôi sao trước khi lượt chơi hết 20 giây.

| Mục | Quy định của nguyên mẫu |
| :--- | :--- |
| Sân chơi | Hình chữ nhật 640 × 360 đơn vị; gốc tọa độ trên trái; trục x sang phải, y xuống dưới |
| Nhân vật | Bắt đầu tại (80, 180); tốc độ 120 đơn vị/giây; bán kính va chạm 12 |
| Ngôi sao | `s1` tại (200, 100), `s2` tại (360, 260), `s3` tại (540, 100); bán kính nhặt 10 |
| Di chuyển | Giữ toàn bộ vùng va chạm trong sân: tâm nhân vật có x từ 12 đến 628 và y từ 12 đến 348; chuẩn hóa hướng chéo để không nhanh hơn hướng ngang/dọc |
| Điều kiện nhặt | Tâm nhân vật cách tâm ngôi sao không quá 22 đơn vị; sao đó còn hoạt động; lượt đang `PLAYING` và thời gian còn lại lớn hơn 0 |
| Điểm số | Mỗi ngôi sao duy nhất tăng tiến độ đúng 1; mục tiêu là `3/3` |
| Hết thời gian | Cập nhật thời gian trước kiểm tra nhặt; nếu thời gian về 0 thì chuyển `LOST`, không nhận thêm sao trong bước đó |
| Thắng | Sau khi nhận sao hợp lệ thứ ba, chuyển ngay `WON`; không nhận thêm đầu vào di chuyển |
| Tạm dừng | Phím P đổi giữa `PLAYING` và `PAUSED`; khi dừng, không giảm giờ và không nhặt |
| Mất tập trung | Khi cửa sổ mất tập trung trong lúc chơi, chuyển `PAUSED`; người chơi chủ động tiếp tục |
| Chơi lại | Từ `WON` hoặc `LOST`, nút Chơi lại đưa về vị trí đầu, đủ ba sao và 20 giây |

Trạng thái khởi đầu là `READY`, với hướng dẫn và nút Bắt đầu. Nhấn Bắt đầu tạo lượt mới và chuyển `PLAYING`. Từ `PAUSED` tiếp tục quay về `PLAYING` với số sao và thời gian giữ nguyên. Không có chuyển trực tiếp từ `WON` sang `LOST` hoặc ngược lại. Nếu một bước cập nhật có nhiều sao hợp lệ, xử lý theo thứ tự mã `s1`, `s2`, `s3`; mỗi sao vẫn chỉ được nhận một lần.

**Điểm cần thống nhất:** quy tắc “hết giờ được xét trước” chỉ là lựa chọn của nguyên mẫu. Nó có thể hơi nghiêm khắc với người chơi ở biên thời gian. Nhóm cần quan sát chơi thử trước khi quyết định thay đổi, chứ không để mỗi thành phần thực hiện một cách khác.

### 7.2. Hợp đồng sự kiện và phần việc lập trình

Logic giữ bản trạng thái duy nhất gồm mã lượt, trạng thái chơi, thời gian, vị trí nhân vật và tập ngôi sao còn hoạt động. Sự kiện chỉ được phát **sau khi** trạng thái hợp lệ đã được cập nhật.

| Sự kiện | Dữ liệu tối thiểu | Bên nhận và phản ứng |
| :--- | :--- | :--- |
| `round_started` | `roundId`, `remainingSeconds=20`, `collected=0`, `target=3` | HUD lấy giá trị ban đầu; hình ảnh đặt lại; âm thanh xóa tín hiệu còn chờ từ lượt cũ |
| `star_collected` | `roundId`, `starId`, `collected`, `target`, `isFinal` | Ẩn sao đã nhận; HUD hiển thị tiến độ; âm thanh chỉ phát cue thu thập nếu `isFinal=false` |
| `round_paused` | `roundId`, `remainingSeconds` | Hiện nhãn Tạm dừng; không tạo cue gameplay mới |
| `round_resumed` | `roundId`, `remainingSeconds` | Bỏ nhãn Tạm dừng; tiếp tục lượt cũ |
| `round_finished` | `roundId`, `result`, `collected` | Hiện bảng kết quả, nút Chơi lại; phát đúng một cue thắng hoặc thua |

Sự kiện kết thúc chỉ phát một lần cho mỗi lượt. Khi nhặt sao cuối, logic phát `star_collected` với `isFinal=true`, sau đó `round_finished` với `result="WON"`. Phần âm thanh không phát cue thu thập ở sự kiện cuối nên không phải tự đoán có nên chồng âm thắng hay không.

`roundId` giúp bên trình bày bỏ phản hồi cũ đến muộn sau khi chơi lại. Ngôi sao đã xóa khỏi tập còn hoạt động trước khi phát sự kiện; callback va chạm lặp cùng `starId` không tạo thêm điểm. Thời gian được hiển thị từ trạng thái lượt chơi, không dựa vào độ dài âm thanh hoặc animation.

### 7.3. Gói hình ảnh tối thiểu

| Tài nguyên | Đặc tả bàn giao cho bản mẫu | Kiểm tra khi tích hợp |
| :--- | :--- | :--- |
| Nhân vật | Hình vuông bo góc 32 × 32, điểm neo giữa; hình dáng khác ngôi sao | Tâm ảnh và tâm va chạm trùng nhau; giữ nguyên vùng va chạm khi thay ảnh |
| Ngôi sao | 32 × 32, nền trong suốt; có hình sao và viền rõ trên nền sân | Nhìn được ở kích thước thật; không dùng riêng màu để phân biệt mục tiêu |
| Thu thập | Hiệu ứng ngắn tại vị trí sao vừa nhặt; không còn vùng tương tác | Không che nhân vật; việc kết thúc hiệu ứng không thay đổi tiến độ |
| HUD | Văn bản `Đã thu thập: n/3` và `Còn lại: t giây` | Luôn đọc được; nhãn không chỉ là ba chấm cùng màu |
| Kết quả | `Hoàn thành 3/3` hoặc `Hết giờ: n/3`, cùng nút Chơi lại | Đúng kết quả từ logic, không suy từ animation đang phát |

Nguyên mẫu có thể dùng hình cơ bản thay vì tệp ảnh để giảm công sức ban đầu. Khi thay bằng tài nguyên thật, giữ nguyên hợp đồng về điểm neo, kích thước hiển thị và va chạm. Cấu hình nhập tài nguyên là một phần của kết quả tích hợp; ví dụ, [Import process của Godot](https://docs.godotengine.org/en/stable/tutorials/assets_pipeline/import_process.html) mô tả việc engine nhập tài nguyên và lưu thiết lập nhập, chứ không coi sao chép một tệp ảnh là toàn bộ quy trình.

### 7.4. Gói âm thanh tối thiểu

| Cue | Mục đích | Quy tắc phát của bản mẫu |
| :--- | :--- | :--- |
| `pickup` | Báo một sao thường đã được chấp nhận | Một lần mỗi `star_collected` không phải cuối; nếu nhiều sự kiện cùng bước, chỉ phát một cue thu thập cho bước đó |
| `win` | Phân biệt rõ việc hoàn tất mục tiêu | Một lần khi `round_finished.result="WON"`; ưu tiên hơn cue thu thập còn chờ |
| `lose` | Báo lượt đã kết thúc vì hết giờ | Một lần khi `round_finished.result="LOST"`; hủy cue gameplay còn chờ |

Các cue nên ngắn và dễ phân biệt trong bản mẫu. Người phụ trách âm thanh chọn chất liệu, độ dài cụ thể và mức phối sau khi nghe cùng game; không có lý do để chọn một con số âm lượng duy nhất cho mọi thiết bị. Bản mẫu có nút tắt âm: khi tắt, số đếm, hiệu ứng và bảng kết quả vẫn truyền đạt đủ thông tin. Không dùng âm thanh làm cơ chế duy nhất để nhận biết thắng/thua.

### 7.5. Tiêu chí nghiệm thu chung

| Mã | Tình huống | Kết quả phải quan sát được |
| :--- | :--- | :--- |
| AC-01 | Bắt đầu lượt mới | Nhân vật đúng vị trí, ba sao hoạt động, HUD 0/3 và 20 giây |
| AC-02 | Nhận `s1` khi còn thời gian | Tiến độ 1/3, `s1` không còn tương tác, có phản hồi hình và cue thu thập khi không tắt âm |
| AC-03 | Callback va chạm lặp với `s1` | Tiến độ vẫn 1/3, không phát thêm sự kiện thu thập |
| AC-04 | Nhận sao cuối khi thời gian vẫn lớn hơn 0 | Tiến độ 3/3, trạng thái WON, một cue thắng, không thêm cue thu thập cho sao cuối |
| AC-05 | Thời gian về 0 trong bước đang tiếp cận sao cuối | Trạng thái LOST theo luật đã chốt; không tăng tiến độ trong bước hết giờ |
| AC-06 | Tạm dừng và chờ năm giây thực | Thời gian lượt và vị trí nhân vật không đổi; không nhặt thêm sao |
| AC-07 | Chơi lại ngay khi phản hồi lượt cũ chưa kết thúc | Trạng thái mới đúng; phản hồi cũ không làm đổi HUD hoặc kết quả lượt mới |
| AC-08 | Tắt âm rồi hoàn tất lượt | Vẫn nhận ra số sao và kết quả từ hình ảnh, văn bản; game không bị kẹt |

### 7.6. Dấu vết nghiệm thu đầu-cuối

Bảng dưới là một kịch bản kiểm thử được thiết kế cho đặc tả, **không phải kết quả của một bản game đã được chạy**. Người kiểm thử có thể dùng nó làm đầu ra mong đợi khi tích hợp. Các mốc thời gian là thời gian chơi tích lũy của lượt, không tính thời gian đang tạm dừng. Người kiểm thử điều khiển và chờ sao cho lần đầu vào vùng nhặt là tại mốc đã ghi; ba vị trí nhặt trong bảng nằm đúng trên biên cách tâm sao 22 đơn vị, không cần đi tới tâm sao mới được nhận.

| Bước | Thao tác hoặc đầu vào | Trạng thái và đầu ra phải có |
| :--- | :--- | :--- |
| 1 | Bấm Bắt đầu, tạo `roundId="luot-41"` | `PLAYING`, còn 20 giây, 0/3; phát `round_started`; nhân vật ở (80, 180), ba sao hiện đủ |
| 2 | Ở giây chơi thứ 2, tâm nhân vật tới (178, 100) | `s1` được nhận, còn 18 giây, 1/3; phát một `star_collected`, ẩn `s1`, cập nhật HUD và phát `pickup` nếu có âm |
| 3 | Callback khác lại gửi tương tác với `s1` | Vẫn 1/3; không phát sự kiện thu thập thứ hai vì `s1` không còn hoạt động |
| 4 | Tạm dừng, chờ năm giây thực rồi tiếp tục | Trong lúc dừng vẫn 18 giây và 1/3, không di chuyển; tiếp tục cùng mã `luot-41` |
| 5 | Ở giây chơi thứ 5, tới (338, 260) | Nhận `s2`, còn 15 giây, 2/3; HUD, ảnh và cue cùng phản ánh một lần nhận hợp lệ |
| 6 | Ở giây chơi thứ 9, tới (518, 100) | Nhận `s3`, còn 11 giây, 3/3; `star_collected.isFinal=true` rồi `round_finished.result="WON"`; chỉ phát cue thắng, khóa di chuyển và hiện Chơi lại |
| 7 | Bấm Chơi lại, tạo `roundId="luot-42"`; phản hồi cũ của `luot-41` đến muộn | Lượt mới giữ 20 giây và 0/3; xóa cue cũ còn chờ, bỏ phản hồi thuộc lượt cũ, không hiện bảng thắng của `luot-41` |

**Nhánh biên để đối chiếu:** tạo lượt mới, đã thu thập 2/3 và còn 0,01 giây. Đặt nhân vật trong vùng nhặt của sao cuối rồi cập nhật thêm 0,02 giây. Theo luật thời gian của bản mẫu, giờ được chặn ở 0, chuyển `LOST`, tiến độ vẫn 2/3; phát một `round_finished.result="LOST"`, không phát `star_collected` cho sao cuối. Người thiết kế chốt ưu tiên này, lập trình bảo vệ thứ tự xử lý, mỹ thuật hiển thị `Hết giờ: 2/3`, âm thanh phát `lose` nếu không tắt âm. Đây là cùng một ca nghiệm thu cho cả bốn chuyên môn, không phải bốn kết quả có thể chọn độc lập.

**Vì sao gói bàn giao này được tổ chức như vậy?**

1. **Một nguồn luật và trạng thái:** tránh để âm thanh hoặc animation tự tăng điểm, giúp sửa phần trình bày mà không đổi kết quả trò chơi.
2. **Sự kiện diễn đạt ý nghĩa:** người làm hình ảnh và âm thanh biết “đã nhận sao” thay vì phải tự suy từ callback vật lý.
3. **Điều kiện biên được chốt trước:** kết quả khi hết giờ, callback lặp hoặc chơi lại không phụ thuộc ngẫu nhiên vào thứ tự tác vụ.
4. **Thông tin có nhiều kênh:** hình dáng, văn bản và âm thanh hỗ trợ nhau; tắt một kênh không xóa thông tin bắt buộc.

## 8. Tổ chức vòng làm việc để tránh tích hợp muộn

### Bước 1: thống nhất một lát cắt nhỏ

Chọn một tính năng có hành động, biến đổi trạng thái và phản hồi rõ ràng. Đặt mục tiêu như “nhận được một sao và hiểu ngay tiến độ tăng”, không chọn ngay “hoàn thiện toàn bộ hệ thống trải nghiệm”.

### Bước 2: chốt hợp đồng trước tài nguyên hoàn thiện

Ghi ngắn luật, trạng thái, sự kiện, kích thước và quy tắc âm thanh. Tất cả phần việc nên biết đối tượng nào là tạm và phần nào đã được dùng làm đầu vào cho người khác. Nếu thay tên sự kiện hoặc điểm neo, cần thông báo như một thay đổi hợp đồng, không coi là chỉnh sửa nội bộ.

### Bước 3: tích hợp bằng vật liệu rẻ

Dùng hình khối và cue đơn giản để kiểm tra thao tác trong bản chạy. Điều này giúp phát hiện sớm lỗi về luật và thời điểm. Nó không có nghĩa mỹ thuật, âm thanh chỉ được làm việc sau; các chuyên môn có thể thử ý đồ riêng đồng thời rồi ghép vào lát cắt đang chạy.

### Bước 4: đánh giá ở hai mức

- **Đúng theo đặc tả:** sự kiện không trùng, kết quả đúng, tài nguyên được nạp và chơi lại được.
- **Hiệu quả trải nghiệm:** người chơi có nhận ra mục tiêu, hiểu phản hồi và phân biệt kết quả hay không?

Một phần mềm có thể đúng hoàn toàn theo một thiết kế chưa tốt. Ví dụ, 20 giây có thể đủ về toán học nhưng quá ngắn cho người mới đang học điều khiển. Khi đó cần xem lại giả thuyết thiết kế, không chỉ tìm lỗi trong mã.

### Bước 5: sửa theo bằng chứng

Thay vì ghi “nhặt sao không sướng”, ghi rõ: “Ba người chơi thử vẫn đi vào vị trí sao đã nhặt vì hiệu ứng che mất việc sao biến mất.” Đây là bằng chứng giả định để minh họa cách viết ghi nhận, không phải kết quả nghiên cứu đã thực hiện. Hướng sửa có thể là giảm hiệu ứng, thay silhouette hoặc thêm thay đổi ở HUD; không nhất thiết viết lại logic nhặt.

## Lỗi thường gặp và cách sửa

| Cách làm sai hoặc biểu hiện | Hệ quả | Cách sửa cụ thể |
| :--- | :--- | :--- |
| Thiết kế chỉ ghi “phản hồi rõ và hấp dẫn” | Mỗi người hiểu khác nhau, khó nghiệm thu | Ghi sự kiện, thông tin cần truyền, đối tượng nhận và tình huống kiểm tra |
| Chỉ tăng điểm khi animation kết thúc | Đổi animation có thể đổi tốc độ nhận điểm hoặc làm mất điểm khi bị ngắt | Xác nhận điểm trong logic; animation phản ứng sau sự kiện |
| Artist đổi điểm neo nhưng không báo | Hình ảnh lệch vùng tương tác, người chơi thấy chạm mà không nhận | Ghi điểm neo trong hợp đồng, xem lớp va chạm cùng hình trong bản chạy |
| Gọi phát âm mỗi khung hình đang chạm vật phẩm | Âm chồng và phát lại dù vật phẩm chỉ được tính một lần | Phát từ sự kiện nhận hợp lệ, có quy tắc ưu tiên và giới hạn chồng âm |
| Để toàn bộ nghe nhìn tới sát cuối | Đúng luật nhưng khó đọc, sửa cấu trúc muộn | Tạo lát cắt có đủ các kênh ngay khi dùng tài nguyên tạm |
| Chốt chất lượng bằng ảnh chụp hoặc tệp âm rời | Không thấy sai thời điểm, sai tỷ lệ hoặc âm bị che trong phối chung | Nghiệm thu trong bản chạy, cả khi tắt âm và ở kích thước hiển thị thực |

Khi phát hiện lỗi, ưu tiên mô tả hiện tượng và điều kiện tái hiện trước khi gán cho một vai trò. “Bảng kết quả báo thua dù HUD đủ 3/3” có thể là luật biên chưa chốt, sự kiện cũ đến muộn hoặc giao diện đọc dữ liệu sai. Chỉ ảnh chụp màn hình chưa đủ để kết luận ai đã làm sai.

## Bài thực hành

### Bài 1: phân công theo đầu ra

Một nhóm hai người làm game “Ba ngôi sao”. Người A lập trình được và biết chỉnh âm cơ bản; người B vẽ 2D và có kinh nghiệm thiết kế màn chơi. Hãy lập bảng có ít nhất sáu đầu ra: luật, trạng thái, hợp đồng sự kiện, hình nhân vật, cue âm thanh và bản nghiệm thu. Với mỗi đầu ra, chỉ rõ người chủ trì và người cần tham gia duyệt. Không được bỏ trách nhiệm chỉ vì nhóm thiếu một chức danh riêng.

### Bài 2: xử lý thay đổi hợp đồng

Người làm hình ảnh muốn tăng kích thước sao hiển thị từ 32 × 32 lên 48 × 48, trong khi bán kính nhặt vẫn là 10. Hãy nêu ít nhất ba câu hỏi cần trao đổi trước khi chốt; phân biệt thay đổi chỉ ở phần trình bày với thay đổi ảnh hưởng luật. Đề xuất một tình huống chơi thử để phát hiện sai lệch.

### Bài 3: truy tìm lỗi liên chuyên môn

Sau khi chơi lại, đôi lúc âm thắng của lượt cũ phát trong lượt mới dù tiến độ đang 0/3. Hãy mô tả dữ liệu cần ghi nhận để tái hiện, chỉ ra hai giả thuyết nguyên nhân và đề xuất nơi cần kiểm tra trong hợp đồng sự kiện. Không kết luận ngay rằng tệp âm thanh bị lỗi.

### Bài 4: thiết kế gói bàn giao và nghiệm thu một thay đổi

Nhóm muốn thêm “sao bị khóa” vào một nguyên mẫu mới: có ba sao; `s1` mở sẵn, `s2` và `s3` chỉ mở sau khi thu thập `s1`. Chạm sao đang khóa không tăng tiến độ, không ẩn sao và không phát cue thu thập. Khi mở khóa, cả hai sao phải đổi hình dáng hoặc ký hiệu để người chơi không cần dựa riêng vào màu. Game vẫn có thể chơi khi tắt âm. Đây là yêu cầu cho bài tập này, chưa phải thay đổi đối với đặc tả “Ba ngôi sao” ở mục 7.

Hãy nộp: (a) bảng bốn dòng phân công đầu ra cho thiết kế, lập trình, mỹ thuật và âm thanh; (b) hợp đồng ngắn cho sự kiện `stars_unlocked`, chỉ rõ dữ liệu cần gửi; (c) ít nhất bốn ca nghiệm thu bao phủ chạm sao khóa, mở khóa, nhận sao đã mở và chơi lại. Với mỗi ca, ghi trạng thái logic, dấu hiệu hình ảnh và âm thanh mong đợi. Ghi rõ điểm nào cần cả nhóm duyệt trước khi làm tài nguyên hoàn thiện.

<details>
<summary>Gợi ý đối chiếu bài thực hành</summary>

1. Một phương án là B chủ trì luật và hình ảnh; A chủ trì trạng thái, tích hợp sự kiện và cue tạm; hợp đồng sự kiện do A viết nhưng B cùng duyệt; bản nghiệm thu do cả hai chơi theo cùng tiêu chí. Lý do là trách nhiệm thiết kế, âm thanh và kiểm tra vẫn tồn tại dù không có người chuyên trách riêng. Phương án khác được chấp nhận nếu có người chịu trách nhiệm rõ cho từng đầu ra và có người kiểm tra tác động liên quan.
2. Cần hỏi phần nhìn thấy có làm người chơi kỳ vọng vùng nhặt lớn hơn không, điểm neo có giữ giữa không, kích thước mới có che nhân vật/HUD không và có ảnh hưởng bố cục không. Nếu chỉ thay ảnh, luật bán kính không tự đổi. Nếu tăng bán kính nhặt, đó là thay đổi hành vi cần người thiết kế và lập trình cùng chốt. Chơi thử đi sát mép sao ở nhiều hướng, bật lớp hiển thị vùng nhặt để đối chiếu điều người chơi thấy với điều logic chấp nhận.
3. Ghi `roundId`, thứ tự và thời điểm phát/nhận `round_finished`, thao tác chơi lại và trạng thái cue đang chờ. Hai giả thuyết là tác vụ phát âm trì hoãn không bị hủy, hoặc người nhận không kiểm tra mã lượt của sự kiện cũ. Hợp đồng cần quy định xóa phản hồi còn chờ khi bắt đầu lượt mới và bỏ sự kiện không thuộc lượt hiện tại; thay tệp WAV không sửa được sai lệch vòng đời này.
4. Một phương án bàn giao như sau; có thể chọn cách triển khai khác nếu vẫn đáp ứng đủ yêu cầu và phân công rõ người chịu trách nhiệm:

   | Vai trò | Đầu ra cần bàn giao và duyệt |
   | :--- | :--- |
   | Thiết kế | Bảng luật khóa/mở và bốn ca nghiệm thu; cùng lập trình chốt thứ tự nhận `s1` rồi mở hai sao còn lại |
   | Lập trình | Trạng thái khóa riêng cho từng sao; chỉ mở một lần và phát `stars_unlocked` sau khi cập nhật trạng thái; cùng nghe nhìn duyệt hợp đồng |
   | Mỹ thuật | Hai cách thể hiện khóa/mở bằng hình hoặc ký hiệu, không chỉ màu; kiểm tra ở kích thước chơi thực |
   | Âm thanh | Nếu dùng cue mở khóa, định nghĩa một cue cho một sự kiện mở cả nhóm; không phát pickup khi chạm sao khóa, tắt âm không ảnh hưởng luật |

   Hợp đồng có thể gồm `roundId`, `starIds=["s2","s3"]` và `reason="s1_collected"`; bên nhận bỏ sự kiện của lượt cũ. Không để phần hình ảnh tự xóa khóa trong logic: cùng một trạng thái đã được xác nhận phải điều khiển cả cách hiện và điều kiện tương tác.

   | Ca nghiệm thu | Logic | Hình ảnh và âm thanh |
   | :--- | :--- | :--- |
   | Chạm `s2` trước `s1` | 0/3, `s2` vẫn khóa | Giữ ký hiệu khóa; không cue thu thập |
   | Nhận `s1` | 1/3; `s2`, `s3` mở; một sự kiện mở khóa | `s1` biến mất; hai sao đổi ký hiệu; cue mở khóa theo hợp đồng đã chốt |
   | Nhận `s2` đã mở, rồi callback lặp | 2/3, không tăng thành 3/3 do callback lặp | `s2` biến mất đúng một lần, không lặp cue pickup |
   | Kết thúc lượt rồi Chơi lại | 0/3; `s1` mở, `s2`, `s3` khóa như ban đầu | Đặt lại hình ảnh, không phát lại cue mở khóa của lượt cũ |

   Nhóm cần duyệt thứ tự các sự kiện khi nhặt `s1` và việc ưu tiên/gộp cue thu thập với cue mở khóa. Cả khi tắt âm, các ca vẫn có kết quả logic và dấu hiệu hình ảnh như trên. Các quyết định này được duyệt trước để người làm âm thanh không phải tự đoán luật từ số âm đã phát.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một nhóm một người vẫn cần phân biệt bốn nhóm trách nhiệm?
2. “Thiết kế game” khác “thiết kế hình ảnh của game” ở điểm nào?
3. Vì sao âm thanh không nên tự quyết định rằng người chơi đã thắng chỉ vì đã phát ba cue thu thập?
4. Một tính năng đúng theo bảng luật có chắc đã truyền đạt tốt cho người chơi không? Nêu một ví dụ.
5. Nếu thiếu người chuyên trách âm thanh, nhóm có thể bỏ luôn trách nhiệm kiểm tra âm thanh và khả năng chơi khi tắt âm không? Vì sao?

<details>
<summary>Gợi ý trả lời</summary>

1. Vì luật, logic, thông tin hình ảnh và thông tin âm thanh đều cần được tạo ra và kiểm tra. Một người có thể làm tất cả, nhưng nếu không tách trách nhiệm để tự kiểm tra thì dễ quên một loại đầu ra hoặc lẫn quyết định trình bày với luật.
2. Thiết kế game chủ yếu xác định mục tiêu, hành động, luật, thử thách và phản hồi cần có. Thiết kế hình ảnh xác định cách thông tin và thế giới được thể hiện bằng hình dáng, bố cục, màu, chuyển động và các phương tiện hình ảnh khác. Hai bên phối hợp vì hình ảnh ảnh hưởng khả năng hiểu luật, nhưng không phải cùng một nhóm quyết định.
3. Vì cue có thể bị bỏ, gộp, tắt hoặc đến muộn. Số cue đã phát không phải nguồn trạng thái của trò chơi. Kết quả phải được logic xác nhận rồi mới chuyển thành thông tin nghe nhìn.
4. Không chắc. Sao có thể bị xóa đúng và điểm tăng đúng nhưng HUD quá khó đọc nên người chơi không nhận ra tiến bộ. Cần kiểm tra cả tính đúng đắn và khả năng người chơi hiểu phản hồi trong bản chạy.
5. Không. Nhóm có thể giảm phạm vi, dùng cue đơn giản hoặc quyết định không có âm thanh, nhưng vẫn phải chỉ rõ ai kiểm tra quyết định đó trong bản chơi. Nếu có âm thì cần đúng thời điểm và không chồng sai; nếu tắt hoặc bỏ âm thì thông tin thiết yếu vẫn phải có ở hình ảnh hay văn bản. Thiếu một chức danh không làm mất trách nhiệm đối với kết quả tích hợp.

</details>

## Checklist nghiệm thu

- [ ] Mỗi đầu ra về luật, logic, hình ảnh và âm thanh có người chủ trì cùng người tham gia duyệt được ghi rõ.
- [ ] Bảng luật chốt được hành động hợp lệ, điều kiện thắng/thua và ưu tiên khi nhận vật phẩm đúng lúc hết giờ.
- [ ] Điểm số, trạng thái kết thúc và vật phẩm đã nhận được xác nhận từ logic, không suy ra từ ảnh đang hiện hoặc số cue đã phát.
- [ ] Callback lặp với cùng một vật phẩm không tăng tiến độ và không phát thêm sự kiện thu thập.
- [ ] Tài nguyên hình ảnh giữ đúng kích thước, điểm neo và quan hệ với vùng va chạm đã thỏa thuận khi nhập vào bản chơi.
- [ ] Người kiểm thử nhận ra mục tiêu, tiến độ và kết quả ở kích thước chơi thật mà không cần dựa riêng vào màu hoặc âm thanh.
- [ ] Cue thu thập và cue kết thúc có quy tắc phát, ưu tiên và hủy rõ ràng; sao cuối không phát hai cue trái hợp đồng.
- [ ] Tạm dừng không làm giảm thời gian hoặc cho phép nhặt thêm; tiếp tục không tạo một lượt mới ngoài ý muốn.
- [ ] Chơi lại đặt đúng trạng thái ban đầu và loại được phản hồi hay cue còn chờ thuộc `roundId` cũ.
- [ ] Ghi nhận chơi thử tách lỗi sai đặc tả khỏi vấn đề khó hiểu về trải nghiệm, kèm điều kiện tái hiện thay vì chỉ quy lỗi cho một vai trò.

## Tổng kết

Lập trình bảo đảm hành vi được thực thi nhất quán; thiết kế xác định luật và mục tiêu trải nghiệm; mỹ thuật giúp người chơi đọc thế giới và trạng thái; âm thanh bổ sung thông tin, nhịp và cảm xúc. Chất lượng không đến từ việc tối đa hóa từng phần riêng lẻ mà từ việc chúng cùng phục vụ một hành động chơi rõ ràng.

Khi bắt đầu một tính năng mới, hãy thống nhất luật, đầu ra và hợp đồng tích hợp; đưa tất cả vào một lát cắt nhỏ; sau đó kiểm tra cả kết quả kỹ thuật lẫn điều người chơi thực sự nhận biết. Mỗi tệp hoàn tất là một phần việc; một trải nghiệm hoàn tất cần các phần việc ấy hoạt động cùng nhau.

## Tài liệu tham khảo

- [Microsoft Game Dev — Industry Careers](https://developer.microsoft.com/en-us/games/resources/industry-careers/): đối chiếu các nhóm chuyên môn và ví dụ trách nhiệm trong thiết kế, lập trình, hình ảnh và âm thanh.
- [Godot Engine — Using signals](https://docs.godotengine.org/en/stable/getting_started/step_by_step/signals.html): xem một cơ chế chính thức cho giao tiếp sự kiện giữa các thành phần của game.
- [Godot Engine — Import process](https://docs.godotengine.org/en/stable/tutorials/assets_pipeline/import_process.html): tra quy trình đưa tài nguyên vào engine và quản lý cấu hình nhập.
- [Godot Engine — Audio buses](https://docs.godotengine.org/en/stable/tutorials/audio/audio_buses.html): tra cách định tuyến, nhóm và xử lý tín hiệu âm thanh khi tích hợp.
