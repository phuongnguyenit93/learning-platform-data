# Thiết kế đường đi chính, nhánh phụ và điểm định hướng

> **Trọng tâm bài học:** Thiết kế tuyến chính, nhánh phụ và mốc định hướng bằng những lời hứa có thể kiểm tra về lựa chọn, điểm nối lại và cách tiếp tục.
> **Nguyên tắc cốt lõi:** Tách khả năng hoàn thành trong đồ thị khỏi khả năng nhận ra đường trong bản dựng; có một lối tới đích không chứng minh mọi nơi người chơi vào được đều có lối tiếp tục.

## Mục tiêu học tập

Sau khi hoàn thành bài, bạn có thể:

1. Vẽ một tuyến tham chiếu từ đầu tới đích mà không đồng nhất nó với đường ngắn nhất duy nhất.
2. Phân biệt nhánh nối lại ở phía trước, nhánh đi rồi quay về và nhánh chỉ có vẻ tùy chọn.
3. Ghi hợp đồng cho một chỗ rẽ: điểm vào, điểm nối lại, thông tin trước khi chọn và phương án khi người chơi muốn quay lại.
4. Dùng hình dáng, nhãn và chuỗi mốc định hướng để làm rõ đường đi, thay vì chỉ tăng độ sáng hoặc đổi màu.
5. Kiểm tra hướng cạnh, chi phí, khả năng tiếp tục và một số khai báo tín hiệu bằng JavaScript tự chứa.
6. Thiết kế phép quan sát để phân biệt khám phá có chủ ý với lỗi định hướng, không suy diễn cảm xúc từ một chỉ số đơn lẻ.

## 1. Bối cảnh, phạm vi và kiến thức đầu vào

Một màn chơi không chỉ cần một đường nối từ điểm bắt đầu tới đích. Người chơi còn phải hiểu mình đang ở đâu, có những lựa chọn nào, việc rẽ sang một nhánh sẽ dẫn tới điều gì và làm sao tiếp tục sau khi khám phá xong. Một sơ đồ liên thông có thể vẫn gây lạc; ngược lại, một hành lang dễ nhìn có thể dẫn vào ngõ cụt không thoát được.

Bài học dùng trò chơi hư cấu **Nhà kính Ban Mai**: một robot nhỏ mang cây giống tới bến giao cây. Không có chiến đấu. Người chơi có thể đi qua khu trung tâm, thăm vườn lan, lên ban công hoặc dừng ở góc sổ tay. Các tên vùng, thời gian, đồ thị và phép kiểm thử dưới đây đều là dữ liệu giảng dạy tự xây dựng.

Điều quan trọng là giữ hai lời hứa riêng: **cấu trúc cho phép tiếp tục**, và **thông tin giúp người chơi chọn cách tiếp tục**. Kiểm thử đồ thị hỗ trợ lời hứa thứ nhất. Muốn đánh giá lời hứa thứ hai, cuối cùng vẫn phải kiểm tra camera, hình ảnh, điều khiển và hành vi thực trong bản dựng.

Bạn cần biết biến, mảng, hàm và vòng lặp JavaScript; hiểu khái niệm vùng chơi, camera và va chạm cơ bản. Chương trình chạy bằng Node.js, không cần game engine hay thư viện ngoài. Kiến thức tìm đường có ích nhưng không bắt buộc: thuật toán đường ngắn nhất ở đây chỉ là một thước đo phụ.

**Phạm vi:** thiết kế không gian trong một trò chơi. Đồ thị không phải mô phỏng giao thông, chỉ dẫn di chuyển ngoài đời hay hệ thống điều khiển thiết bị. Ví dụ cũng không triển khai navmesh, bộ điều khiển nhân vật, raycast, bản đồ có khóa/chìa hay lưu checkpoint.

## 2. Ba loại “đường” không được nhập làm một

### 2.1. Tuyến chính là một lựa chọn thiết kế

Trong bài này, tuyến chính là **xương sống do tác giả chọn để tổ chức trải nghiệm và đối chiếu**. Nó chỉ rõ các vùng được giới thiệu theo thứ tự và nơi người chơi có thể rẽ nhánh. Nếu đi theo tuyến đó, người chơi hoàn thành mục tiêu mà không phải săn phần thưởng phụ.

Tuyến chính không nhất thiết là:

- Chuỗi cạnh có tổng khoảng cách nhỏ nhất.
- Tuyến bắt buộc đi từng bước trong mọi lần chơi.
- Chuỗi vật thể luôn nằm ở giữa khung hình.
- Đường được đánh dấu bằng một màu cố định.
- Đường người chơi có nghĩa vụ chọn ngay lần đầu.

Có màn cần nhiều tuyến chính tương đương. Khi đó, hãy ghi rõ tập các tuyến được chấp nhận và mục tiêu chúng cùng đáp ứng. Đừng ép một đường duy nhất vào sơ đồ chỉ để báo cáo trông đơn giản hơn.

Trong ví dụ, người thiết kế dùng tuyến S–A–J1–B–J2–G–E làm xương sống. Người đi qua ban công vẫn hoàn thành hợp lệ. Chọn ban công không phải “đi sai”.

### 2.2. Đường ngắn nhất là kết quả của mô hình chi phí

Một đường ngắn nhất chỉ có ý nghĩa sau khi đã chọn:

- Những trạng thái nào được coi là nút.
- Hướng nào được phép di chuyển.
- Chi phí là quãng đường, thời gian ước lượng, năng lượng hay đại lượng khác.
- Cửa và vật cản đang ở trạng thái nào.
- Hồ sơ nhân vật nào đang được xét.

Chẳng hạn, một hành lang ngắn hơn về mét có thể nhiều góc khuất hơn và mất thời gian quan sát lâu hơn. Đừng cộng mét, giây và điểm căng thẳng thành một con số nếu chưa giải thích cách quy đổi.

Chương trình của bài dùng **số giây di chuyển ước lượng**, là số nguyên dương cho mỗi cạnh có hướng. Nó không dùng dữ liệu người chơi thật, không cộng thời gian đọc nhãn và không mô phỏng gia tốc.

### 2.3. Đường người chơi biết không phải toàn bộ đồ thị

Tác giả nhìn bản đồ từ trên xuống. Người chơi chỉ nhận được những gì camera, âm thanh, nhãn, trí nhớ và điều khiển hiện tại cho phép.

Một kết nối tồn tại trong editor không chứng minh người chơi đã nhận ra nó. Một mốc nằm trong cùng vùng cũng không chứng minh nó hiện ra ở góc nhìn khi cần. Ngược lại, một cánh cửa giả giống cửa đi được có thể tạo kỳ vọng sai dù không có cạnh tương ứng trong dữ liệu.

Giữ ba lớp tài liệu:

| Lớp | Câu hỏi cần trả lời | Bằng chứng phù hợp |
|---|---|---|
| Cấu trúc | Vùng nào nối tới vùng nào, theo hướng nào? | Đồ thị và kiểm thử dữ liệu |
| Hình học, vận động | Nhân vật thực sự đi qua được không? | Blockout, motor, va chạm trong engine |
| Nhận biết | Người chơi hiểu lựa chọn và tìm lại hướng không? | Khung hình đúng góc nhìn, điều khiển, quan sát có đồng ý |

The Level Design Book phân biệt việc lập kế hoạch luồng di chuyển với cảm giác chỉ đánh giá được sau blockout và playtest. Bài này dùng cách tách đó làm điểm xuất phát, không coi sơ đồ là bằng chứng trải nghiệm. [Nguồn về flow](https://book.leveldesignbook.com/process/layout/flow)

## 3. Bắt đầu từ một mục tiêu và một xương sống ngắn

### 3.1. Viết điều kiện hoàn thành trước khi vẽ hành lang

Mục tiêu của Nhà kính Ban Mai trong bài là:

> Đưa robot từ sân vào S đến điểm bàn giao E. Các nhánh khám phá không chứa điều kiện bắt buộc để mở E.

Đây là hợp đồng rất đơn giản. Nếu về sau bổ sung “phải lấy thẻ ở vườn lan”, vườn lan không còn tùy chọn cho mục tiêu này. Không được giữ nhãn tùy chọn chỉ vì nó nằm lệch khỏi tuyến nhìn chính.

Nếu có nhiều mục tiêu, phân biệt rõ:

- Hoàn thành màn cơ bản.
- Hoàn thành mục tiêu phụ.
- Hoàn thành bộ sưu tập.
- Đi theo một lộ trình thử thách tự chọn.

Một nhánh có thể tùy chọn đối với mục tiêu đầu nhưng bắt buộc đối với mục tiêu bộ sưu tập. Nhãn và tiêu chí kiểm thử phải nói đang xét mục tiêu nào.

### 3.2. Chọn các nhịp không gian, không chỉ các tọa độ

Xương sống gồm bảy vùng:

| Mã | Vùng hư cấu | Vai trò |
|---|---|---|
| S | Sân vào | Đặt đích ban đầu và cho người chơi ổn định điều khiển |
| A | Hành lang mái vòm | Cho thấy khu nhà kính phía trước |
| J1 | Ngã rẽ dưới giàn hoa | Lựa chọn đầu tiên giữa tiếp tục và khám phá |
| B | Sảnh tưới cây | Điểm nối lại, xác nhận đã quay về tuyến tiến triển |
| J2 | Sân chia đường | Lựa chọn giữa bến, ban công và góc sổ tay |
| G | Sàn chờ bến | Nhận diện đích gần và chuẩn bị kết thúc |
| E | Điểm bàn giao | Hoàn thành, không có cạnh đi tiếp trong mô hình |

Không gian A và B có thể không “khó” về vận động nhưng vẫn hữu ích: chúng tạo chỗ nhìn lại, đổi nhịp hoặc nhận biết mốc. Nếu xóa một vùng, hỏi chức năng của nó được chuyển đi đâu, thay vì chỉ vui vì tổng khoảng cách ngắn hơn.

### 3.3. Ghi thứ tự thông tin

Tại J1, trước khi bước vào lối bị che bởi vách, người chơi cần biết:

1. Hướng nào tiếp tục tới nhà kính trung tâm.
2. Hướng nào là vườn lan tùy chọn.
3. Nhánh tùy chọn sẽ nối lại ở sảnh B.
4. Có thể quay về trước khi đến sảnh hay không.

Không nhất thiết hiện cả bốn thành một đoạn chữ dài. Có thể kết hợp bảng ngắn, bố cục và góc nhìn. Nhưng cần một phương án cho người không nhìn thấy bảng, không đọc được chữ nhỏ hoặc đã bỏ lỡ lần giới thiệu đầu.

Không đặt toàn bộ thông tin ở phía sau điểm không thể quay lại rồi gọi đó là hướng dẫn trước lựa chọn.

## 4. Thiết kế nhánh phụ như một lời hứa có thể kiểm tra

### 4.1. Nhánh vòng nối lại phía trước

Nhánh ORCHID đi J1–O1–O2–B. Nó cho người chơi ngắm và thu nhãn cây trang trí, rồi quay về cùng một sảnh B. Các đoạn này hai chiều trong mô hình.

Những trường cần ghi:

- Điểm tách: J1.
- Điểm nối lại: B.
- Phần thưởng: nhãn trang trí, không mở cổng bắt buộc.
- Khả năng rút lui: có, qua các cạnh ngược đã khai báo.
- Xác nhận khi nối lại: biển “Sảnh tưới cây”, mốc trung tâm và hướng tới J2.
- Chi phí thay thế đoạn J1–B: đi 24 giây thay vì 12 giây, tăng 12 giây ước lượng.

Vòng nối lại giảm nhu cầu quay nguyên một hành lang, nhưng không tự làm màn dễ hiểu. Nếu cửa ra B giống cửa vào O1, người chơi có thể tưởng mình vẫn đang ở đầu nhánh. Hình dạng và nhãn nhận diện tại nơi nối lại cần khác với dấu “đi vào nhánh”.

### 4.2. Nhánh đi rồi quay về

Nhánh NOTEBOOK là J2–V–J2. V là góc sổ tay nhỏ. Không có lối ra phía sau. Cả hai chiều J2→V và V→J2 đều phải tồn tại.

Đường cụt không mặc định là lỗi. Nó có thể tạo chỗ đọc ghi chú, ngắm cảnh hoặc kiểm tra xem người chơi có muốn khám phá thêm không. Vấn đề là lời hứa:

- Độ sâu nhánh có tương xứng với nội dung không?
- Người chơi có biết đó là một chỗ ghé ngắn không?
- Lối về có nhận ra được từ vị trí cuối nhánh không?
- Có vật thể, camera hoặc trạng thái nào vô tình chặn đường về không?

Trong mô hình, đi vào rồi ra mất 10 giây ước lượng. Đây không phải ngưỡng phổ quát cho một đường cụt “tốt”. Một nội dung dài hơn hoặc nhịp chơi khác có thể cần cấu trúc khác.

### 4.3. Nhánh một chiều vẫn có thể tùy chọn

BALCONY đi J2→R→G. Không có cạnh R→J2, nên robot không thể quay ngược ngay đoạn vừa đi vào. Trong đồ thị cụ thể này, vẫn có thể đi tiếp R→G rồi G→J2 nếu chưa kết thúc tại E. Một chiều của một đoạn không đồng nghĩa mất mọi đường quay lại vùng cũ.

Điều này chấp nhận được khi:

- Người chơi biết tính một chiều trước điểm cam kết.
- Đích G vẫn có thể tới được.
- Không có tài nguyên bắt buộc bị bỏ lại phía sau.
- Người chơi không bị kẹt do lựa chọn hợp lệ.
- Nếu nhiệm vụ cho phép quay lại thu thập sau, cơ chế đó phải được thiết kế rõ, không ngầm giả định.

Ở bài này, đi qua ban công không khóa kết thúc và đường hồi lưu qua G vẫn tồn tại trước E. Hợp đồng cơ bản chỉ yêu cầu tới E, không yêu cầu thu hết trang trí. Nếu sản phẩm hứa cho phép thu thập mọi thứ trong một lượt, phải kiểm tra cả khả năng hồi lưu và thời điểm kết thúc; không suy ra lời hứa đó chỉ từ một cạnh ngược.

### 4.4. Nhánh tùy chọn không đồng nghĩa nhánh chậm hơn

Đường phụ có thể là một lối tắt thưởng cho việc quan sát. Khi đó, tổng chi phí thấp hơn tuyến tham chiếu không nhất thiết là lỗi.

Điểm cần tránh là thay đổi không chủ ý: nghệ thuật đánh dấu một lối là phụ, nhưng mọi người đều dùng nó để bỏ qua đoạn giới thiệu duy nhất của một cơ chế. Cần quyết định cơ chế đó có thực sự bắt buộc không và sửa một trong các hợp đồng, không chỉ tăng chi phí tùy tiện.

Chương trình sẽ báo cờ shortcut khi một nhánh rẻ hơn đoạn xương sống nó thay thế. Nó không tự kết luận thiết kế xấu.

## 5. Điểm quyết định và mốc định hướng

### 5.1. Điểm quyết định phụ thuộc hướng tiếp cận

Một phòng có ba cửa không phải lúc nào cũng là cùng một bài toán. Người vừa vào từ A nhìn J1 khác người quay về từ O1. Sau khi kết thúc một mục tiêu, thứ họ cần tìm cũng có thể khác.

Một bản ghi thiết kế tốt nên có:

- Vùng đang đứng.
- Lối vừa đi vào hoặc góc camera đại diện.
- Mục tiêu hiện tại.
- Những lựa chọn thật sự còn hiệu lực.
- Chỗ xuất hiện thông tin.
- Chỗ cam kết lựa chọn.
- Cách nhận biết đã đến đúng nơi.

Trong chương trình, việc kiểm tra tín hiệu chỉ xét **các hướng tiến trên xương sống tại những nút có nhánh**. Nó không bao phủ mọi hướng nhìn, mọi lần quay lại hoặc mọi trạng thái của màn 3D. Đây là giới hạn cố ý, không phải sự bảo đảm bị quên triển khai.

### 5.2. Mốc toàn cục và mốc cục bộ làm việc khác nhau

Nhà kính có một tháp mái kính tại G. Tháp giúp liên hệ các vùng ở xa, nhưng không có nghĩa “cứ đi thẳng về tháp là được”. Giữa J1 và G vẫn có vách và lối đi.

Dùng hai tầng:

- **Mốc toàn cục:** tháp, mái nhà lớn hoặc cấu trúc có hình dáng đặc biệt giúp nhận ra hướng tương đối.
- **Mốc cục bộ:** giàn hoa ở J1, bồn tưới tại B, biểu tượng khay cây ở G giúp xác nhận đang ở đoạn nào.

Một chuỗi có thể là: thấy mái kính từ A; tới giàn hoa J1; rời vườn lan gặp bồn tưới B; qua sân J2 nhìn lại được mái kính; đến G thấy nhãn bến giao cây. Mỗi mắt xích cần kiểm tra trong bản dựng với camera thật.

Đừng đặt hai mốc gần như giống nhau ở hai nhánh rồi kỳ vọng người chơi nhớ chi tiết nhỏ. Nếu việc phân biệt là mục tiêu của câu đố, hãy nói rõ đó là một cơ chế có dạy và có phản hồi, không phải lặp asset vô ý.

### 5.3. Thông tin hướng đi và thông tin đã đến nơi

Một bảng mũi tên nói “Vườn lan →” giúp chọn hướng. Biển “Vườn lan” ngay cửa vào giúp xác nhận địa điểm. Cả hai không thay thế nhau.

Khi nối lại ở B:

- Nhãn “Sảnh tưới cây” xác nhận địa điểm.
- Dấu hướng tới J2 giúp tiếp tục.
- Cách nhìn lại giàn hoa hoặc bồn tưới giúp ghép với trí nhớ.
- Nếu hỗ trợ chỉ đường theo yêu cầu, câu trả lời phải dùng trạng thái thật và các lối hiện còn mở.

Một mũi tên luôn trỏ đích qua vách dễ tạo kỳ vọng sai. Nó có thể biểu diễn hướng tương đối, nhưng giao diện phải phân biệt hướng đích với lối đi kế tiếp.

Cách xem wayfinding như công cụ để người chơi chủ động hiểu không gian, thay vì ép họ đi một đường, được trình bày trực tiếp trong [The Level Design Book: Wayfinding](https://book.leveldesignbook.com/process/blockout/wayfinding). Các hợp đồng chi tiết và trường dữ liệu ở đây là đề xuất riêng của bài.

### 5.4. Không dựa vào màu hoặc âm thanh duy nhất

Nhánh chính và phụ trong ví dụ dùng nhãn cùng hình dạng: mái nhà, lá, khay cây, bậc thang, sổ mở. Màu có thể bổ sung nhưng không phải dấu hiệu duy nhất.

Tuy nhiên, nhãn cộng hình dạng vẫn đều là thị giác. Nó không đủ cho người không nhìn màn hình. Nếu trò chơi đặt mục tiêu hỗ trợ chơi không thị giác, phải có đường truyền thông tin tương đương như mô tả theo yêu cầu hoặc hệ thống âm thanh/narration phù hợp, có kiểm tra thực tế. Rung tùy chọn không phải thiết bị nào cũng có, cũng không tự mô tả đủ tên nơi đến.

[Xbox XAG 103](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-103-additional-cues) phân biệt tín hiệu ngoài màu và tín hiệu ở các giác quan khác. Trong ví dụ số, kiểm tra text + shape chỉ kiểm tra khai báo đa dạng thị giác; tuyệt đối không phải chứng nhận khả năng tiếp cận.

## 6. Ví dụ hoàn chỉnh: bản thiết kế Nhà kính Ban Mai

### 6.1. Đồ thị và hướng di chuyển

Các mũi tên hai chiều trong sơ đồ có chi phí bằng nhau ở hai hướng. G→E, J2→R và R→G là một chiều. E là điểm kết thúc.

```mermaid
flowchart LR
  S["S: Sân vào"] <-->|"8 giây"| A["A: Mái vòm"]
  A <-->|"10 giây"| J1["J1: Giàn hoa"]
  J1 <-->|"12 giây"| B["B: Sảnh tưới"]
  B <-->|"10 giây"| J2["J2: Sân chia đường"]
  J2 <-->|"8 giây"| G["G: Sàn chờ bến"]
  G -->|"6 giây"| E["E: Bàn giao"]
  J1 <-->|"7 giây"| O1["O1: Vườn lan"]
  O1 <-->|"8 giây"| O2["O2: Nhà trưng bày"]
  O2 <-->|"9 giây"| B
  J2 -->|"9 giây, một chiều"| R["R: Ban công"]
  R -->|"7 giây, một chiều"| G
  J2 <-->|"5 giây"| V["V: Góc sổ tay"]
```

Sơ đồ biểu diễn liên kết, không phải tỷ lệ không gian hoặc hình dạng hành lang. Hai nét cắt nhau không tự tạo một nút. Độ dài mũi tên do Mermaid bố trí không phải thời gian di chuyển.

### 6.2. Hợp đồng ở hai điểm rẽ tiến chính

| Vị trí tiếp cận | Lựa chọn | Nhãn dự kiến | Lời hứa |
|---|---|---|---|
| A→J1 | B | Nhà kính trung tâm | Tiếp tục tuyến tham chiếu |
| A→J1 | O1 | Vườn lan — tùy chọn | Có thể khám phá và nối lại B |
| B→J2 | G | Bến giao cây | Tiếp tục tới đích |
| B→J2 | R | Ban công — nối lại ở bến | Một chiều, vẫn tới G |
| B→J2 | V | Góc sổ tay — quay lại đây | Đường cụt có đường hồi về J2 |

Giả định tín hiệu xuất hiện trước điểm cam kết. Đây là yêu cầu cho blockout, không phải kết quả đo. Người làm hình học phải ghi lại vị trí camera, nơi biển có thể bị che, khoảng cần đọc và phương án khi đổi cỡ chữ.

### 6.3. Ba phép tính dùng để trao đổi trong nhóm

Tuyến tham chiếu:

- S→A→J1→B→J2→G→E.
- Tổng: 8 + 10 + 12 + 10 + 8 + 6 = **54 giây ước lượng**.

Tuyến ghé vườn lan, góc sổ tay và ban công đúng một lần:

- S→A→J1→O1→O2→B→J2→V→J2→R→G→E.
- Tổng: **84 giây ước lượng**.
- Phần tăng: 12 + 10 + 8 = **30 giây**.

Điều chỉnh cho vườn lan thành lối tắt:

- Giữ J1→O1 là 7.
- Đổi O1→O2 và O2→B thành 1 mỗi đoạn.
- Nhánh mất 9, ít hơn đoạn J1→B là 12.
- Tuyến ngắn nhất mới mất 51, nhưng tuyến tham chiếu vẫn 54.

**84 không phải thời gian tối đa của mọi lượt chơi.** Người chơi có thể dừng, đi lại nhiều lần, đọc lâu hoặc quay về giữa nhánh. Đồ thị có cạnh hai chiều nên chi phí của một hành trình lặp không bị chặn bởi 84.

### 6.4. Vì sao chọn cấu trúc này?

1. **J1 không có quá nhiều nhánh phụ cùng lúc.** Lựa chọn đầu tập trung vào tiếp tục hoặc ngắm vườn lan; không bắt người học đọc một bản đồ lớn trước khi hiểu cách di chuyển.
2. **B là chỗ nối lại nhận diện được.** Nó giúp đối chiếu lợi ích của vòng nhánh, thay vì chỉ so tổng chiều dài.
3. **J2 chứa hai kiểu nhánh khác nhau.** Người học kiểm tra được lời hứa “đi rồi quay lại” khác “một chiều nối phía trước”.
4. **Nội dung phụ không giữ chìa khóa bắt buộc.** Có thể kiểm tra tuyến tới E khi loại các cạnh vườn lan mà vẫn hiểu thế nào là tùy chọn.
5. **Có một trường hợp sửa sai cụ thể.** Xóa V→J2 tạo vùng vào được nhưng không thoát được, dù tuyến từ S tới E vẫn tồn tại.
6. **Mô hình đủ nhỏ để tính tay.** Kết quả chương trình có thể đối chiếu bằng cộng số và lần theo hướng cạnh, tránh tin một công cụ như hộp đen.

Nếu mục tiêu là game khám phá tự do với rất nhiều mục đích đồng thời, cấu trúc này quá hẹp. Hãy mở rộng cách biểu diễn mục tiêu và hướng tiếp cận trước, không chỉ thêm hàng chục nhánh vào cùng quy tắc kiểm tra.

## 7. Chương trình chạy được: kiểm tra cấu trúc và khai báo

### 7.1. Chương trình kiểm tra điều gì?

Sao chép toàn bộ khối JavaScript vào một tệp tên route-lab.cjs trên máy học tập rồi chạy:

```text
node route-lab.cjs
```

Đoạn mã chỉ dùng module kiểm tra của Node.js. Không nạp asset, không mở mạng và không phát sinh hình ảnh hoặc âm thanh.

Đầu vào gồm:

- Danh sách nút và các cạnh **có hướng**.
- Chi phí nguyên dương từ 1 đến 1.000.000 giây ước lượng mỗi cạnh.
- Một điểm đầu và một điểm kết thúc khác nhau.
- Tuyến xương sống không lặp nút.
- Những nhánh thuộc hai dạng đơn giản: nối lại phía trước hoặc quay về cùng một nút.
- Danh sách tín hiệu cho hướng tiến tại các nút tách nhánh.

Các giới hạn 64 nút, 256 cạnh, 32 nhánh, 64 nút trong một đường nhánh và 4.096 bản ghi vào vùng là **miền dữ liệu của ví dụ**, không phải khuyến nghị kích thước màn chơi.

Đầu ra gồm chi phí tuyến tham chiếu, chi phí ngắn nhất, số vùng tới được, danh sách vùng bị mắc kẹt, phần tăng chi phí của từng nhánh và số bước quay ngược trong hai trace tổng hợp.

### 7.2. Mã hoàn chỉnh

```javascript
"use strict";
const assert = require("node:assert/strict");
let checks = 0;
function ok(x, message) { checks++; assert.ok(x, message); }
function eq(a, b, message) { checks++; assert.deepEqual(a, b, message); }
function bad(fn) { checks++; assert.throws(fn); }
const copy = x => JSON.parse(JSON.stringify(x));
const MAX_NODES = 64, MAX_EDGES = 256, MAX_COST = 1000000;
const idOK = x => typeof x === "string" && /^[A-Z][A-Z0-9]{0,15}$/.test(x);
function costOK(x) {
  return Number.isSafeInteger(x) && x > 0 && x <= MAX_COST;
}
function compile(spec) {
  if (!spec || !Array.isArray(spec.nodes) || !Array.isArray(spec.edges))
    throw Error("schema");
  if (!spec.nodes.length || spec.nodes.length > MAX_NODES ||
      spec.edges.length > MAX_EDGES) throw Error("size");
  const ids = spec.nodes.slice();
  if (ids.some(x => !idOK(x)) || new Set(ids).size !== ids.length)
    throw Error("node id");
  if (!ids.includes(spec.start) || !ids.includes(spec.exit) ||
      spec.start === spec.exit) throw Error("start/exit");
  const out = new Map(ids.map(x => [x, []]));
  const rev = new Map(ids.map(x => [x, []]));
  const costs = new Map();
  for (const e of spec.edges) {
    if (!e || !out.has(e.from) || !out.has(e.to) ||
        e.from === e.to || !costOK(e.sec)) throw Error("edge");
    const key = e.from + ">" + e.to;
    if (costs.has(key)) throw Error("duplicate edge");
    costs.set(key, e.sec);
    out.get(e.from).push(e.to);
    rev.get(e.to).push(e.from);
  }
  for (const a of [...out.values(), ...rev.values()]) a.sort();
  if (out.get(spec.exit).length) throw Error("exit must be terminal");
  return { ids: ids.sort(), start: spec.start, exit: spec.exit, out, rev, costs };
}
function reach(adj, starts) {
  const seen = new Set(starts), q = [...seen];
  for (let i = 0; i < q.length; i++) {
    for (const to of adj.get(q[i]) || []) {
      if (!seen.has(to)) { seen.add(to); q.push(to); }
    }
  }
  return seen;
}
function routeCost(g, path) {
  if (!Array.isArray(path) || path.length < 2 ||
      path.some(x => !g.out.has(x))) throw Error("path");
  let sum = 0;
  for (let i = 1; i < path.length; i++) {
    const c = g.costs.get(path[i - 1] + ">" + path[i]);
    if (c === undefined) throw Error("missing directed edge");
    sum += c;
    if (!Number.isSafeInteger(sum)) throw Error("cost overflow");
  }
  return sum;
}
function shortest(g, start, end) {
  if (!g.out.has(start) || !g.out.has(end)) throw Error("query");
  const d = new Map(g.ids.map(x => [x, Infinity])), done = new Set();
  d.set(start, 0);
  while (done.size < g.ids.length) {
    let u = null;
    for (const x of g.ids) {
      if (!done.has(x) && (u === null || d.get(x) < d.get(u))) u = x;
    }
    if (u === null || d.get(u) === Infinity) return Infinity;
    if (u === end) return d.get(u);
    done.add(u);
    for (const v of g.out.get(u)) {
      const nd = d.get(u) + g.costs.get(u + ">" + v);
      if (nd < d.get(v)) d.set(v, nd);
    }
  }
  return d.get(end);
}
function auditRoutes(g, main, branches) {
  if (!Array.isArray(main) || main[0] !== g.start ||
      main.at(-1) !== g.exit || new Set(main).size !== main.length)
    throw Error("main route");
  const mainSec = routeCost(g, main), index = new Map(main.map((x, i) => [x, i]));
  const seenIds = new Set(), usedInterior = new Set(), rows = [];
  if (!Array.isArray(branches) || branches.length > 32) throw Error("branches");
  for (const b of branches) {
    if (!b || !idOK(b.id) || seenIds.has(b.id) ||
        !["loop", "return"].includes(b.kind) ||
        !index.has(b.entry) || !index.has(b.rejoin) ||
        !Array.isArray(b.path) || b.path.length < 3 || b.path.length > 64)
      throw Error("branch schema");
    seenIds.add(b.id);
    if (b.path[0] !== b.entry || b.path.at(-1) !== b.rejoin)
      throw Error("branch endpoints");
    const interior = b.path.slice(1, -1);
    if (new Set(interior).size !== interior.length ||
        interior.some(x => index.has(x) || usedInterior.has(x)))
      throw Error("branch interior");
    if (b.kind === "return" && b.entry !== b.rejoin) throw Error("return anchor");
    if (b.kind === "loop" && index.get(b.rejoin) <= index.get(b.entry))
      throw Error("loop must rejoin later");
    const sec = routeCost(g, b.path);
    const suffix = b.kind === "return" ? [b.entry] :
      main.slice(index.get(b.entry), index.get(b.rejoin) + 1);
    const baseline = suffix.length === 1 ? 0 : routeCost(g, suffix);
    for (const x of interior) usedInterior.add(x);
    rows.push({ id: b.id, sec, extraSec: sec - baseline,
      shortcut: sec < baseline });
  }
  const accessible = reach(g.out, [g.start]), canFinish = reach(g.rev, [g.exit]);
  const stranded = [...accessible].filter(x => !canFinish.has(x)).sort();
  return { mainSec, shortestSec: shortest(g, g.start, g.exit),
    reachable: accessible.size, stranded, branches: rows };
}
function auditCues(g, main, branches, cues) {
  // Only the authored forward-approach list, not all views in a 3D level.
  const needs = [];
  for (let i = 0; i + 1 < main.length; i++) {
    const node = main[i], bs = branches.filter(b => b.entry === node);
    if (!bs.length) continue;
    needs.push({ at: node, to: main[i + 1], role: "main" });
    for (const b of bs) needs.push({ at: node, to: b.path[1], role: "optional" });
  }
  if (!Array.isArray(cues)) throw Error("cues");
  const issues = [];
  for (const n of needs) {
    const found = cues.filter(c => c.at === n.at && c.to === n.to);
    const tag = n.at + ">" + n.to;
    if (found.length !== 1) { issues.push(tag + ":count"); continue; }
    const c = found[0];
    if (c.role !== n.role || !g.out.get(c.at).includes(c.to))
      issues.push(tag + ":role");
    if (c.beforeCommit !== true) issues.push(tag + ":too-late");
    if (typeof c.label !== "string" || !c.label.trim() ||
        typeof c.shape !== "string" || !c.shape.trim())
      issues.push(tag + ":semantic");
    if (!Array.isArray(c.evidence) || !c.evidence.includes("text") ||
        !c.evidence.includes("shape")) issues.push(tag + ":visual-redundancy");
  }
  return issues.sort();
}
function analyzeTrace(g, rows) {
  if (!Array.isArray(rows) || !rows.length || rows.length > 4096)
    throw Error("trace size");
  let last = -1;
  for (let i = 0; i < rows.length; i++) {
    const r = rows[i];
    if (!r || !g.out.has(r.node) || !Number.isSafeInteger(r.ms) ||
        r.ms < 0 || r.ms < last) throw Error("trace row");
    if (i && !g.out.get(rows[i - 1].node).includes(r.node))
      throw Error("trace transition");
    last = r.ms;
  }
  if (rows[0].node !== g.start) throw Error("trace start");
  let reversals = 0;
  for (let i = 2; i < rows.length; i++)
    if (rows[i].node === rows[i - 2].node) reversals++;
  return { elapsedMs: rows.at(-1).ms - rows[0].ms,
    complete: rows.at(-1).node === g.exit, reversals };
}
const nodes = ["S", "A", "J1", "B", "J2", "G", "E", "O1", "O2", "R", "V"];
const edges = [];
function link(a, b, sec, both = true) {
  edges.push({ from: a, to: b, sec });
  if (both) edges.push({ from: b, to: a, sec });
}
link("S", "A", 8); link("A", "J1", 10);
link("J1", "B", 12); link("B", "J2", 10);
link("J2", "G", 8); link("G", "E", 6, false);
link("J1", "O1", 7); link("O1", "O2", 8); link("O2", "B", 9);
link("J2", "R", 9, false); link("R", "G", 7, false);
link("J2", "V", 5);
const spec = { nodes, edges, start: "S", exit: "E" };
const main = ["S", "A", "J1", "B", "J2", "G", "E"];
const branches = [
  { id: "ORCHID", kind: "loop", entry: "J1", rejoin: "B",
    path: ["J1", "O1", "O2", "B"] },
  { id: "BALCONY", kind: "loop", entry: "J2", rejoin: "G",
    path: ["J2", "R", "G"] },
  { id: "NOTEBOOK", kind: "return", entry: "J2", rejoin: "J2",
    path: ["J2", "V", "J2"] }
];
const cue = (at, to, role, label, shape) =>
  ({ at, to, role, label, shape, beforeCommit: true, evidence: ["text", "shape"] });
const cues = [
  cue("J1", "B", "main", "Nhà kính trung tâm", "mái nhà"),
  cue("J1", "O1", "optional", "Vườn lan - tùy chọn", "lá"),
  cue("J2", "G", "main", "Bến giao cây", "khay cây"),
  cue("J2", "R", "optional", "Ban công - nối lại ở bến", "bậc thang"),
  cue("J2", "V", "optional", "Góc sổ tay - quay lại đây", "sổ mở")
];
const g = compile(spec), report = auditRoutes(g, main, branches);
eq(report, {
  mainSec: 54, shortestSec: 54, reachable: 11, stranded: [],
  branches: [
    { id: "ORCHID", sec: 24, extraSec: 12, shortcut: false },
    { id: "BALCONY", sec: 16, extraSec: 8, shortcut: false },
    { id: "NOTEBOOK", sec: 10, extraSec: 10, shortcut: false }
  ]
});
eq(auditCues(g, main, branches, cues), []);
const direct = ["S", "A", "J1", "B", "J2", "G", "E"];
const explored = ["S", "A", "J1", "O1", "O2", "B", "J2", "V", "J2", "R", "G", "E"];
function syntheticTrace(path) {
  let t = 0;
  return path.map((node, i) => {
    if (i) t += g.costs.get(path[i - 1] + ">" + node) * 1000;
    return { node, ms: t };
  });
}
eq(analyzeTrace(g, syntheticTrace(direct)),
  { elapsedMs: 54000, complete: true, reversals: 0 });
eq(analyzeTrace(g, syntheticTrace(explored)),
  { elapsedMs: 84000, complete: true, reversals: 1 });
ok(analyzeTrace(g, syntheticTrace(["S", "A", "J1"])).complete === false);
const trapped = copy(spec);
trapped.edges = trapped.edges.filter(e => !(e.from === "V" && e.to === "J2"));
eq(auditRoutes(compile(trapped), main, branches.slice(0, 2)).stranded, ["V"]);
bad(() => auditRoutes(compile(trapped), main, branches));
const noOrchid = copy(spec);
noOrchid.edges = noOrchid.edges.filter(e =>
  !["O1", "O2"].includes(e.from) && !["O1", "O2"].includes(e.to));
eq(shortest(compile(noOrchid), "S", "E"), 54);
const cheap = copy(spec);
for (const e of cheap.edges)
  if ((e.from === "O1" && e.to === "O2") || (e.from === "O2" && e.to === "B"))
    e.sec = 1;
const cheapReport = auditRoutes(compile(cheap), main, branches);
eq(cheapReport.mainSec, 54); eq(cheapReport.shortestSec, 51);
eq(cheapReport.branches[0].extraSec, -3);
eq(cheapReport.branches[0].shortcut, true);
const late = copy(cues); late[0].beforeCommit = false;
eq(auditCues(g, main, branches, late), ["J1>B:too-late"]);
const colorOnly = copy(cues); colorOnly[1].evidence = ["color"];
eq(auditCues(g, main, branches, colorOnly),
  ["J1>O1:visual-redundancy"]);
const duplicated = copy(cues); duplicated.push(copy(cues[0]));
eq(auditCues(g, main, branches, duplicated), ["J1>B:count"]);
const noGoal = copy(spec); noGoal.edges = noGoal.edges.filter(e => e.to !== "E");
eq([...reach(compile(noGoal).out, ["S"])].filter(x =>
  !reach(compile(noGoal).rev, ["E"]).has(x)).sort(),
  ["A", "B", "G", "J1", "J2", "O1", "O2", "R", "S", "V"]);
bad(() => auditRoutes(compile(noGoal), main, branches));
const malformed = copy(spec); malformed.nodes.push("S");
bad(() => compile(malformed));
for (const value of [0, -1, 1.5, Infinity, NaN, MAX_COST + 1, "8"]) {
  const s = copy(spec); s.edges[0].sec = value;
  bad(() => compile(s));
}
const unknown = copy(spec); unknown.edges[0].to = "NO";
bad(() => compile(unknown));
const dupEdge = copy(spec); dupEdge.edges.push(copy(dupEdge.edges[0]));
bad(() => compile(dupEdge));
const exitEdge = copy(spec); exitEdge.edges.push({ from: "E", to: "G", sec: 6 });
bad(() => compile(exitEdge));
const tooMany = copy(spec);
tooMany.nodes = Array.from({ length: 65 }, (_, i) => "N" + i);
tooMany.start = "N0"; tooMany.exit = "N64"; tooMany.edges = [];
bad(() => compile(tooMany));
bad(() => routeCost(g, ["S", "E"]));
bad(() => shortest(g, "S", "NO"));
const wrongLoop = copy(branches); wrongLoop[0].rejoin = "S";
wrongLoop[0].path = ["J1", "O1", "J1", "A", "S"];
bad(() => auditRoutes(g, main, wrongLoop));
const wrongInterior = copy(branches);
wrongInterior[0].path = ["J1", "B", "J2", "B"];
bad(() => auditRoutes(g, main, wrongInterior));
bad(() => analyzeTrace(g, [{ node: "S", ms: 1 }, { node: "E", ms: 2 }]));
bad(() => analyzeTrace(g, [{ node: "A", ms: 0 }]));
bad(() => analyzeTrace(g, [{ node: "S", ms: 10 }, { node: "A", ms: 9 }]));
bad(() => analyzeTrace(g, [{ node: "S", ms: Infinity }]));
bad(() => analyzeTrace(g, []));
const frozenInput = JSON.stringify({ spec, main, branches, cues });
for (let k = 0; k < 200; k++) {
  // Each rotation, and its reverse, changes authoring order but not the graph.
  const ns = spec.nodes.slice(k % spec.nodes.length).concat(
    spec.nodes.slice(0, k % spec.nodes.length));
  const es = spec.edges.slice(k % spec.edges.length).concat(
    spec.edges.slice(0, k % spec.edges.length));
  const permuted = { ...copy(spec),
    nodes: k % 2 ? ns.reverse() : ns,
    edges: k % 3 ? es.reverse() : es };
  const pg = compile(permuted);
  eq(auditRoutes(pg, main, branches), report);
  eq(auditCues(pg, main, branches, cues), []);
  eq(analyzeTrace(pg, syntheticTrace(explored)),
    { elapsedMs: 84000, complete: true, reversals: 1 });
}
eq(JSON.stringify({ spec, main, branches, cues }), frozenInput);
console.log(JSON.stringify({
  mainSec: report.mainSec, shortestSec: report.shortestSec,
  reachable: report.reachable, stranded: report.stranded,
  branchExtraSec: report.branches.map(x => [x.id, x.extraSec]),
  direct: analyzeTrace(g, syntheticTrace(direct)),
  explored: analyzeTrace(g, syntheticTrace(explored)),
  checks
}, null, 2));
```

### 7.3. Kết quả cần đối chiếu

Lần chạy nguyên trạng in JSON có các giá trị chính:

```json
{
  "mainSec": 54,
  "shortestSec": 54,
  "reachable": 11,
  "stranded": [],
  "branchExtraSec": [
    ["ORCHID", 12],
    ["BALCONY", 8],
    ["NOTEBOOK", 10]
  ],
  "direct": {
    "elapsedMs": 54000,
    "complete": true,
    "reversals": 0
  },
  "explored": {
    "elapsedMs": 84000,
    "complete": true,
    "reversals": 1
  },
  "checks": 639
}
```

Node có thể xuống dòng các mảng khác cách trình bày rút gọn phía trên, nhưng giá trị phải giống. Nếu một phép kiểm thất bại, chương trình ném lỗi và không nên được diễn giải là đạt một phần.

Các trace do syntheticTrace dựng từ chi phí cạnh. Vì vậy, 54.000 ms và 84.000 ms **không phải thời gian chơi đã đo**. Việc chương trình tính lại đúng tổng chỉ chứng minh công thức và phép chuyển đổi đơn vị nhất quán với dữ liệu đầu vào.

## 8. Đọc phép kiểm trước khi tin kết luận

### 8.1. Hướng cạnh là dữ kiện, không phải nét trang trí

Hàm compile tách danh sách cạnh đi ra và danh sách cạnh ngược. Nếu có V→J2 thì mới quay được từ góc sổ tay. Có J2→V không tự tạo chiều ngược.

Chỉ một lệnh gọi link với cờ both bằng true mới thêm hai cạnh. Những kết nối một chiều được khai báo tường minh. Điều này làm lộ một loại lỗi dễ bỏ sót khi sơ đồ vẽ một nét nhưng logic game chỉ mở một hướng.

Trong engine, hướng này có thể tương ứng với cửa khóa sau lưng, bục chỉ nhảy xuống được hoặc cơ chế hoàn thành đoạn. Nhưng mô hình không suy ra khả năng thật từ chiều cao, lực nhảy hay collider. Bạn phải xác nhận rằng mỗi cạnh là một kết nối **thực thi được** với hồ sơ nhân vật và trạng thái tương ứng.

### 8.2. Có đường thắng không có nghĩa không thể bị kẹt

Ta tính hai tập:

- R: những vùng tới được từ S bằng các cạnh đi ra.
- W: những vùng có thể tới E, bằng cách duyệt ngược từ E.
- R trừ W: những vùng vào được nhưng không thể tới E trong mô hình hiện tại.

Với bản gốc, R có 11 vùng và R trừ W rỗng.

Khi xóa V→J2, S vẫn đi theo xương sống tới E. Tuy nhiên, V thuộc R mà không thuộc W. Một người ghé V sẽ không tiếp tục được. Câu trả lời “đã có một lối tới đích” không giải quyết trường hợp đó.

Kiểm tra nhánh NOTEBOOK đầy đủ còn báo thiếu cạnh của chính đường đã hứa. Bài thử dùng thêm danh sách nhánh chỉ chứa ORCHID và BALCONY để minh họa rằng phép kiểm toàn cục vẫn tìm được V, dù tác giả bỏ quên nó trong danh sách nhánh đã mô tả.

**Giới hạn quan trọng:** nút hiện chỉ là vùng. Nếu kết nối phụ thuộc chìa khóa, pin, nhiệm vụ hoặc cửa đã đóng, nút phải trở thành trạng thái như “vùng + vật mang + cờ cửa”. Đồ thị vùng không thể chứng minh an toàn cho những trạng thái nó không biểu diễn. Không ngầm thêm “restart sẽ cứu” nếu restart chưa là một hành động trong hợp đồng.

### 8.3. Mô hình nhánh cố ý đơn giản

Mỗi nhánh có đúng một đường đại diện. Các nút bên trong không được trùng nút xương sống hoặc nội thất của nhánh khác. Một nhánh return bắt đầu và kết thúc tại cùng điểm; một nhánh loop nối vào vị trí phía sau trên xương sống.

Những ràng buộc đó giúp tính phần tăng chi phí rõ ràng. Chúng không khẳng định mọi màn tốt đều phải có nhánh không giao nhau. Nếu hai nhánh cùng dùng một sân trung gian, đây có thể là thiết kế hay, nhưng không phù hợp schema đơn giản này.

Khi cần mở rộng:

1. Đổi “path” thành một tiểu đồ thị có tập điểm vào, điểm ra.
2. Định nghĩa rõ việc đi ngược, quay về sớm và giao với nhánh khác.
3. Chọn thước đo chi phí phù hợp: ngắn nhất, một lộ trình tham chiếu hay nhiều lộ trình.
4. Giữ phép kiểm toàn cục độc lập với nhãn do người thiết kế khai báo.
5. Thêm ca hồi quy trước khi chấp nhận nội dung cũ theo schema mới.

Không bỏ các kiểm tra chỉ để hợp thức hóa một dữ liệu phức tạp hơn mà chưa hiểu nghĩa.

### 8.4. “Chính” và “ngắn nhất” là hai cột khác nhau

Hàm shortest dùng chi phí dương để tìm tổng thấp nhất. Đây là một bản Dijkstra nhỏ, duyệt chọn nút có khoảng cách tốt nhất bằng vòng lặp; không tối ưu cho bản đồ lớn. Nó phục vụ so sánh với tuyến do tác giả chọn.

Ca cheap cho kết quả 51 và cờ shortcut ở ORCHID, trong khi mainSec vẫn là 54. Chương trình không đổi thứ tự bài học chỉ vì một hành lang được rút ngắn.

Tương tự, việc tắt các cạnh liên quan O1 và O2 mà vẫn còn lối 54 giây cho thấy vườn lan không giữ điều kiện bắt buộc **trong đồ thị tĩnh này**. Nó không chứng minh người chơi đã được dạy đủ kỹ năng ở phần còn lại.

### 8.5. Kiểm tra tín hiệu không phải kiểm tra tầm nhìn

auditCues đối chiếu các cặp đích được kỳ vọng tại điểm rẽ tiến. Nó kiểm tra:

- Có đúng một bản ghi, tránh bỏ sót hoặc chồng hai nhãn.
- Vai trò main hay optional đúng theo dữ liệu.
- Nhãn và hình dạng không rỗng.
- Tác giả khai báo có text và shape.
- Tác giả khai báo thông tin xuất hiện trước điểm cam kết.

Nó không làm được các việc sau:

- Đo góc nhìn, cỡ chữ, độ tương phản hoặc che khuất.
- Xác nhận biểu tượng có dễ hiểu trong ngôn ngữ/văn hóa của nhóm chơi không.
- Kiểm tra thông tin đã được narration đọc đúng lúc.
- Chứng minh người chơi đã thấy, nghe hoặc hiểu thông tin.
- Tự tìm mọi điểm quyết định phát sinh từ camera hay đường đi ngược.

Trường beforeCommit là **khẳng định cần được kiểm chứng**. Đổi nó từ false thành true chỉ làm dữ liệu phù hợp schema; nó không di chuyển một tấm biển trong scene.

### 8.6. Một lần quay đầu chưa nói lên sự bối rối

Trace explored chứa J2–V–J2. analyzeTrace đếm đây là một reversal vì quay về vùng cách hai bước. Nhưng V vốn là nhánh đọc sổ tay. Sự quay về đó là điều đã dự kiến.

Các lý do khác có thể có:

- Người chơi muốn sưu tập đủ vật phẩm.
- Người chơi xem lại một mốc đã nhớ.
- Có cuộc hội thoại hoặc tương tác mới mở.
- Họ thực sự không nhận ra lối ra.
- Camera và điều khiển làm họ không đi được như mong muốn.

Vì vậy, tên chỉ số là “số mẫu quay về hai bước”, không phải “số lần lạc”. Hãy kết hợp với nhiệm vụ, vị trí, mục đích tự thuật sau lượt chơi và quan sát có đồng ý. Không gán động cơ cho người chơi từ một trace tổng hợp.

### 8.7. Vì sao kiểm tra hoán vị đầu vào?

Hai mươi dòng đầu trong editor có thể được sắp xếp khác sau một lần xuất dữ liệu. Một kiểm tra chỉ đúng khi cạnh được khai báo đúng thứ tự là rất mong manh.

200 phép hoán vị ở cuối chương trình kiểm tra rằng:

- Tổng tuyến và tập vùng bị kẹt không phụ thuộc thứ tự khai báo nút/cạnh.
- Kiểm tra tín hiệu vẫn cho cùng kết quả.
- Trace vẫn được diễn giải giống nhau.
- Dữ liệu đầu vào không bị các hàm kiểm tra sửa đổi.

Nó không chứng minh mọi đồ thị có tối đa 64 nút đều đúng. Đây là kiểm tra hồi quy trên cùng một cấu trúc, không phải chứng minh hình thức cho toàn bộ miền dữ liệu.

## 9. Đưa bản thiết kế vào engine mà không làm sai hợp đồng

### 9.1. Gắn ID ổn định cho vùng và kết nối

Mỗi vùng cần một ID dữ liệu không phụ thuộc tên hiển thị. Nhãn tiếng Việt có thể được sửa hoặc bản địa hóa mà không phá trace. Mỗi kết nối nên gắn với các đối tượng thực thi và hồ sơ nhân vật được phép dùng.

Khi một nhánh bị chặn bởi nội dung đang tải, cổng tương tác hay thay đổi trạng thái, đừng giữ đồ thị “mọi cửa đều mở” làm bằng chứng. Tạo snapshot đúng trạng thái hoặc vô hiệu hóa cạnh theo một quy tắc đã kiểm tra.

Nếu dùng Godot AStar2D để biểu diễn một đồ thị phụ trợ, tài liệu có tham số bidirectional cho kết nối và cơ chế vô hiệu hóa điểm. Hãy đối chiếu phiên bản của dự án; không cho rằng một nét trong editor đã đồng bộ với trạng thái gameplay. [Tài liệu Godot AStar2D](https://docs.godotengine.org/en/stable/classes/class_astar2d.html)

Đồ thị cho validator và đồ thị navmesh của engine có thể khác độ phân giải. Cần cách ánh xạ rõ vùng thiết kế sang vị trí thực, thay vì coi ID vùng là tọa độ.

### 9.2. Dựng các nút rẽ trước, rồi mới thêm chi tiết

Làm một blockout với sàn, vách, cửa và mốc hình học:

1. Đặt đúng chiều rộng và chiều cao đủ cho motor/camera.
2. Đi tuyến chính để kiểm tra kết nối.
3. Tới J1 từ A, dừng ở vị trí có thể quyết định; kiểm tra thông tin.
4. Rẽ vào O1, thử quay lại sớm rồi đi hết tới B.
5. Đến J2 từ B, kiểm tra phân biệt ba lựa chọn.
6. Tới V và quay ra; đến R và kiểm tra việc không thể quay ngược có đúng lời hứa.
7. Đi tới E; bảo đảm tín hiệu “đã tới” khác tín hiệu “đích ở phía đó”.
8. Thử thay camera hoặc cỡ chữ; sửa bố trí khi tín hiệu không còn dùng được.

Tài liệu Level Designer Quick Start của Epic hướng dẫn tạo level, đặt actor và chạy thử level. Đây là nền thao tác editor; dữ liệu 54/84 giây và quy tắc nhánh của bài không phải template của Epic. [Epic: Level Designer Quick Start](https://dev.epicgames.com/documentation/en-us/unreal-engine/level-designer-quick-start-in-unreal-engine)

### 9.3. Kiểm tra mốc sau khi thêm art

Art pass có thể làm hỏng một giải pháp từng hoạt động:

- Tán cây mới che mái kính.
- Vật trang trí sáng hơn biển chỉ dẫn.
- Đường vân trên sàn trông như một lối đi được nhưng gặp collider.
- Cửa sổ và cửa đi dùng cùng ngôn ngữ hình dạng.
- Asset lặp khiến B và O1 khó phân biệt.
- Sương, hiệu ứng hậu kỳ hoặc mức chất lượng thấp làm mất dấu phụ.
- Chữ tự co nhỏ để vừa biển, khiến cỡ thực thấp hơn dự kiến.

Lưu ảnh hoặc đoạn ghi hình ở đúng góc tiếp cận. Ảnh từ camera tự do của nhà thiết kế không thay thế ảnh từ camera gameplay.

Nếu giảm hiệu ứng, tắt âm hoặc đổi bảng màu làm mất tín hiệu duy nhất, hãy bổ sung kênh phù hợp. Đừng giải quyết bằng việc buộc bật một hiệu ứng mà người chơi đã chủ động tắt.

### 9.4. Fallback phải cụ thể

Một số phương án phục hồi có thể dùng trong trò chơi, tùy mục tiêu:

- Nút “nhắc lại đích hiện tại” đọc tên nơi đến và gợi ý lối kế tiếp hợp lệ.
- Bản đồ cho thấy vị trí hiện tại, các nơi đã ghé và biểu tượng của đích.
- Biển xác nhận tại điểm nối lại, không cần bắt người chơi nhớ toàn bộ chuỗi.
- Khi nội dung tùy chọn tạm không dùng được, đánh dấu “chưa thể vào” trước lối rẽ và giữ đường tiến khác.
- Nếu thật sự cần đưa nhân vật về một điểm hợp lệ, định nghĩa hành động đó, chi phí và việc bảo toàn trạng thái; kiểm thử như một hệ thống riêng.

Không có nút fallback nào trong chương trình. Không được lấy các gợi ý này làm lý do bỏ qua lỗi V bị kẹt. Trước khi được triển khai và kiểm thử, chúng chỉ là phương án thiết kế.

## 10. Kiểm tra với người chơi: hỏi đúng câu trước khi thu số

### 10.1. Chọn câu hỏi có thể quan sát

“Người chơi có hiểu màn không?” quá rộng. Chia thành câu hỏi:

- Từ A, họ có nhận ra lựa chọn tại J1 trước khi đi qua nó không?
- Người muốn tới bến có phân biệt được hướng chính với nhánh vườn lan không?
- Người chủ động vào vườn lan có nhận ra mình đã nối lại ở B không?
- Tại J2, họ có biết V là chỗ ghé rồi quay về không?
- Người vào ban công có hiểu không quay ngược ngay đoạn vào được, nhưng có thể hồi lưu qua G trước khi kết thúc không?
- Khi yêu cầu nhắc lại đích, thông tin có phù hợp trạng thái màn lúc đó không?

Có thể đề nghị hai nhiệm vụ khác nhau trong các lượt thử phù hợp:

1. Tới bến giao cây, được quyền bỏ qua nội dung phụ.
2. Tìm một ghi chú tùy chọn, rồi tiếp tục tới bến.

Đừng gộp hai nhóm thành một tỷ lệ “đi nhầm”: cùng một lần rẽ có thể đúng nhiệm vụ ở nhóm này nhưng không phù hợp mục tiêu đang xét ở nhóm kia.

### 10.2. Ghi thời điểm và phạm vi bằng chứng

Một mẫu ghi quan sát có thể gồm:

| Trường | Ý nghĩa |
|---|---|
| Build và snapshot màn | Phiên bản hình học, camera, nhãn và trạng thái cửa được kiểm tra |
| Mục tiêu được giao | Đi tới bến hay có yêu cầu khám phá |
| Cách tiếp cận | Ví dụ A→J1, không chỉ ghi J1 |
| Mốc ready | Khi vùng và tín hiệu đã sẵn sàng trình bày theo định nghĩa kỹ thuật |
| Mốc chọn | Khi người chơi cam kết đi vào một lối |
| Lựa chọn | Cạnh hoặc vùng kế tiếp được xác nhận |
| Trợ giúp | Có mở bản đồ, hỏi người điều phối hay dùng nút nhắc đích không |
| Kết cục | Tiếp tục, dừng tự nguyện, lỗi kỹ thuật hoặc cần trợ giúp |
| Ghi chú sau lượt | Người chơi mô tả mình đang muốn làm gì, nếu họ đồng ý trả lời |

Mốc ready từ renderer không chứng minh người chơi đã nhận biết. Khoảng ready–chọn chỉ là khoảng quan sát theo hợp đồng đo, không phải thời gian “suy nghĩ thuần”.

Không bắt buộc người chơi phải nói liên tục trong lúc chơi nếu mục tiêu là đo hành vi tự nhiên. Hỏi lại ngắn sau đoạn thử có thể ít làm thay đổi nhịp hơn. Cách nào cũng phải ghi vì chính phương thức quan sát có thể ảnh hưởng kết quả.

Hãy có đồng ý rõ về việc ghi hình hoặc lưu trace, cho phép dừng, chỉ thu dữ liệu cần cho câu hỏi thiết kế. Không cần chẩn đoán khả năng nhận thức hay hỏi thông tin riêng tư để kết luận một biển chỉ dẫn bị che bởi cây.

The Level Design Book khuyến khích xác định phạm vi và câu hỏi trước phiên thử, sau đó quan sát hành vi thay vì chỉ thu ý kiến chung. Quy trình cụ thể và các trường ở bảng trên là đề xuất cho ví dụ này. [Nguồn về playtesting](https://book.leveldesignbook.com/process/blockout/playtesting)

### 10.3. Không thưởng cho một con số đẹp nhưng sai mục tiêu

Một số bẫy phân tích:

- **Hoàn thành nhanh hơn:** có thể do dấu chỉ tốt hơn, nhưng cũng có thể người chơi bỏ qua toàn bộ nội dung hấp dẫn.
- **Ít rẽ nhánh hơn:** có thể vì nhánh không được nhận ra, không phải tuyến chính rõ hơn.
- **Ít quay đầu hơn:** có thể vì các lựa chọn đã trở thành một chiều.
- **Nhiều người hỏi trợ giúp:** có thể do câu chữ nhiệm vụ không rõ, không chỉ do hình học.
- **Mọi người đều tới E:** chưa cho biết có người đã mất nhiều thời gian vì lỗi camera hay không.
- **Một người chưa tới E:** có thể do họ dừng theo quyền đã thống nhất; không tự tính như thất bại gameplay.

Tách lỗi kỹ thuật, nhiệm vụ chưa kết thúc, lựa chọn khám phá và yêu cầu trợ giúp. Với mẫu nhỏ, mô tả số ca cùng điều kiện thử cụ thể thường trung thực hơn một tỷ lệ phần trăm có nhiều chữ số.

Không có dữ liệu người thật nào được tạo hoặc thu trong bài. Các số 54, 84, 51 và các trace JavaScript chỉ là kiểm tra mô hình.

### 10.4. Sửa một giả thuyết rồi thử lại

Ví dụ, nếu người từ O2 đi ra B rồi quay vào O2 nhiều lần, ta chưa biết nguyên nhân. Có thể thử:

- Giả thuyết về nhận diện: biển B bị giống biển O1.
- Giả thuyết về camera: cửa tới J2 nằm ngoài vùng nhìn.
- Giả thuyết về mục tiêu: nhiệm vụ yêu cầu “tới nhà kính” nhưng người chơi nghĩ mình đã tới.
- Giả thuyết về động cơ: họ muốn xem lại một nhãn hoa.

Chọn thay đổi có lý do, chẳng hạn làm rõ biển xác nhận B và hướng tới J2. Ghi phiên bản. Thử lại đúng hướng tiếp cận, đồng thời kiểm tra việc thay đổi đó có vô tình làm nhánh O1 trông như bị khóa hay không.

Đừng dời cả cửa, sửa nhãn, tăng sáng, đổi camera và thay nội dung nhiệm vụ cùng lúc rồi khẳng định đã xác định nguyên nhân duy nhất.

## 11. Lỗi thường gặp và cách sửa

| Biểu hiện | Nguyên nhân cần kiểm tra | Cách sửa cụ thể |
|---|---|---|
| Đường chính nối đúng nhưng vẫn khó tìm | Đồ thị liên thông bị coi là bằng chứng nhận biết | Kiểm tra lại góc vào, điểm chọn, vị trí biển và câu hỏi quan sát |
| Nhánh ghi tùy chọn nhưng phải vào mới hoàn thành | Điều kiện mục tiêu bị giấu trong nhánh | Chuyển điều kiện ra xương sống hoặc đổi nhãn và cập nhật định nghĩa mục tiêu |
| Vào được V nhưng không thể ra | Thiếu chiều ngược hoặc collider chặn hồi lưu | Kiểm tra V→J2 trong dữ liệu và đi thử bằng motor thực |
| Thấy tháp nhưng đi thẳng vào vách | Hướng đích bị hiểu là lối kế tiếp | Tách chỉ báo hướng tương đối khỏi chỉ dẫn tới cửa hợp lệ |
| Ra khỏi nhánh mà tưởng quay về đầu nhánh | Asset/biển hai nơi quá giống | Tạo mốc nhận diện B khác O1 và một dấu tiếp tục tới J2 |
| Biển nhánh một chiều nằm ở R | Thông tin xuất hiện sau điểm cam kết | Đưa cảnh báo trước lối J2→R; giữ xác nhận tại R |
| Chỉ đổi màu để phân biệt nhánh | Vai trò không được mã hóa bằng ngôn ngữ khác | Thêm nhãn/hình dạng; thiết kế kênh không thị giác khi phạm vi yêu cầu |
| Tất cả mốc đều sáng và chuyển động | Tín hiệu cạnh tranh, không còn thứ bậc | Chọn một điểm nhấn phù hợp quyết định, giảm trang trí cạnh tranh |
| “100% không lạc” sau một phép duyệt đồ thị | Kiểm thử cấu trúc bị diễn giải thành kết quả con người | Báo tập trạng thái đã kiểm tra và các bằng chứng render/playtest còn thiếu |
| Chọn nhánh phụ nhanh hơn bị coi là lỗi thuật toán | Đồng nhất tuyến tác giả với đường ngắn nhất | Giữ riêng mainSec, shortestSec và mục đích thiết kế |
| Dùng số quay đầu làm số lần bối rối | Không biết mục tiêu và động cơ người chơi | Đặt tên chỉ số trung tính, đối chiếu nhiệm vụ và quan sát sau lượt |
| Thêm cửa có khóa nhưng validator vẫn chỉ có vùng | Thiếu biến trạng thái trong nút | Mở rộng không gian trạng thái hoặc giới hạn tuyên bố kiểm tra |
| Một nhánh mới giao nhánh cũ rồi bị schema từ chối | Schema hiện tại chỉ hỗ trợ nội thất nhánh tách biệt | Thiết kế schema tiểu đồ thị và test mới, không bỏ kiểm tra tùy tiện |
| Bản đồ debug quá rõ nên tưởng người chơi sẽ hiểu | Nhà thiết kế có thông tin mà người chơi không có | Tách lượt có overlay debug và lượt gameplay không overlay |
| Sau art pass mất đường nhìn | Mốc bị che hoặc bị cạnh tranh | Kiểm tra lại cùng vị trí camera ở các mức chất lượng và cỡ chữ |
| Tỷ lệ hoàn thành trông tốt sau khi bỏ người dừng | Kết cục bị lọc không minh bạch | Báo riêng dừng tự nguyện, lỗi kỹ thuật, chưa kết thúc và hoàn thành |

Các lỗi trên không có một bản sửa dùng cho mọi thể loại. Với câu đố định hướng, việc thiếu một phần thông tin có thể là chủ đích. Khi đó phải kiểm tra khả năng suy luận trong cơ chế đã dạy, không viện lý do “bí ẩn” cho một tín hiệu bị hỏng.

## 12. Bài thực hành

Mỗi bài độc lập. Hãy bắt đầu lại từ dữ liệu nguyên trạng trong khối JavaScript, không cộng dồn thay đổi của bài trước. Đơn vị sec vẫn là giây ước lượng của mô hình; ms chỉ dùng cho trace.

### Bài 1 — Kiểm tra lời hứa “tùy chọn”

Phân loại ba nhánh ORCHID, BALCONY, NOTEBOOK theo các câu hỏi:

- Nối lại phía trước hay quay về cùng điểm?
- Có thể quay ngược trực tiếp trên toàn nhánh không?
- Phần tăng chi phí so với đoạn xương sống tương ứng là bao nhiêu?

Sau đó tạo một bản sao spec, bỏ mọi cạnh có đầu hoặc cuối là O1 hay O2. Giữ hai nút đó trong danh sách nhưng loại ORCHID khỏi danh sách branches. Chạy auditRoutes với hai nhánh còn lại.

Nộp: số vùng tới được từ S, chi phí tuyến chính, chi phí ngắn nhất và danh sách vùng tới được nhưng không thể tới E. Giải thích phép kiểm này có chứng minh được người chơi đã được dạy đủ cơ chế không.

### Bài 2 — Nhánh phụ trở thành lối tắt

Chỉ đổi hai cạnh có hướng:

- O1→O2 từ 8 thành 1.
- O2→B từ 9 thành 1.

Không đổi các cạnh ngược. Tính chi phí nhánh ORCHID, extraSec, mainSec và shortestSec. Nêu vì sao kết quả không bắt buộc phải được sửa bằng cách kéo dài nhánh.

Nộp thêm một câu hỏi thiết kế cần trả lời trước khi chấp nhận thay đổi.

### Bài 3 — Bẫy một chiều trong góc sổ tay

Từ spec gốc, xóa đúng V→J2 nhưng giữ J2→V.

1. Cho biết vì sao tuyến S tới E vẫn tồn tại.
2. Gọi auditRoutes với main và branches.slice(0, 2), tức không có hợp đồng NOTEBOOK trong danh sách, nhưng V vẫn trong đồ thị.
3. Gọi lại với toàn bộ branches gốc.

Nộp: tập stranded của lần thứ hai, loại lỗi của lần thứ ba và một bản sửa tối thiểu khôi phục đúng lời hứa cũ.

Không giả định nút restart hoặc dịch chuyển tồn tại.

### Bài 4 — Tín hiệu có dữ liệu nhưng sai thời điểm

Từ cues gốc:

- Đặt beforeCommit bằng false cho tín hiệu J1→B.
- Đổi evidence của tín hiệu J1→O1 thành mảng chỉ có chuỗi color; giữ nguyên các trường nhãn và hình dạng.

Nộp chính xác hai thông báo do auditCues trả về. Sau đó giải thích:

- Vì sao metadata có nhãn/hình dạng mà vẫn bị lỗi khai báo?
- Vì sao sửa hai trường cho validator hết lỗi chưa đủ chứng minh biển dùng được?
- Text + shape có đủ để tuyên bố hỗ trợ chơi không thị giác không?

### Bài 5 — Quay đầu có thể là một lượt khám phá hợp lệ

Dùng đường:

S→A→J1→O1→J1→B→J2→G→E.

Tạo thời gian bằng syntheticTrace của chương trình gốc. Không dừng đọc hoặc thêm độ trễ.

Nộp elapsedMs, complete, reversals. So sánh với explored có 84.000 ms và một reversal. Có thể kết luận người chơi ở trace nào “lạc hơn” không?

Cuối cùng, đề xuất hai dữ kiện bổ sung để kiểm tra giả thuyết rằng người chơi không nhận ra B.

### Bài 6 — Kế hoạch kiểm chứng một điểm nối lại

Bạn chuẩn bị dựng B trong engine. Dữ kiện:

- B nhận lối từ J1 và từ O2.
- Người từ O2 cần biết đã nối lại tuyến tiến triển và hướng tiếp tới J2.
- Người có thể đổi cỡ chữ, tắt âm và dùng phương án không dựa vào màu.
- Chưa có kết quả render, chưa có người chơi thử.
- Dữ liệu auditCues hiện chỉ kiểm tra hướng tiến J1 và J2.

Nộp:

1. Ba thông tin phải được thể hiện tại B.
2. Ba tình huống thử cụ thể, gồm ít nhất một lượt từ O2 và một lượt dùng cỡ chữ lớn.
3. Một mẫu ghi lỗi với phiên bản build, hướng tiếp cận, trạng thái/kênh và kết quả quan sát.
4. Hai điều chưa được phép khẳng định ngay cả khi toàn bộ kiểm tra JavaScript đều xanh.

Không cần gửi lời mời hay thu dữ liệu người thật; đây là kế hoạch và fixture thiết kế.

<details>
<summary>Đáp án giải thích để tự đối chiếu sáu bài tập</summary>

**Bài 1.**

- ORCHID là vòng nối J1 sang B. Các cạnh của nó đều có chiều ngược trong bản gốc. Chi phí 24, thay đoạn 12, tăng 12.
- BALCONY nối J2 sang G, nhưng một chiều. Chi phí 16, thay đoạn 8, tăng 8. “Nối lại” không có nghĩa “quay ngược được”.
- NOTEBOOK đi J2 tới V rồi về J2. Chi phí 10, không thay đoạn tiến nào nên baseline bằng 0, tăng 10.

Sau khi loại cạnh chạm O1/O2, chỉ còn 9 vùng tới được. O1 và O2 vẫn tồn tại nhưng không thuộc tập reachable; chúng không được báo stranded vì tiêu chí này chỉ xét những nơi người chơi có thể vào từ S. mainSec bằng 54, shortestSec bằng 54 và stranded rỗng.

Điều đó hỗ trợ tính tùy chọn về kết nối của vườn lan trong snapshot tĩnh. Nó không biết nội dung giảng dạy, vật phẩm bắt buộc hay việc người chơi có thể thực hiện được motor trong thế giới thật của game hay không.

**Bài 2.**

ORCHID mới mất 7 + 1 + 1 = 9. Đoạn thay thế J1→B vẫn mất 12, nên extraSec bằng −3, shortcut bằng true. Tuyến tác giả vẫn 54. Đường S–A–J1–O1–O2–B–J2–G–E mất 51 và là ngắn nhất trong dữ liệu mới.

Một lối tắt có thể là phần thưởng khám phá hợp lệ. Câu hỏi cần đặt ra là: “Có bài giới thiệu hay điều kiện tiến triển bắt buộc nào chỉ tồn tại trên đoạn J1→B trực tiếp không?” Nếu có, phải sửa cấu trúc dạy, điều kiện hoặc ý nghĩa tùy chọn. Kéo dài nhánh chỉ để ép mọi người đi tuyến chính có thể làm mất giá trị khám phá mà không giải quyết hợp đồng nội dung.

**Bài 3.**

Đường xương sống không qua V nên vẫn nối S tới E với 54. Khi chỉ dùng hai hợp đồng nhánh đầu, auditRoutes trả stranded là mảng chứa duy nhất V. Phép duyệt toàn cục vẫn nhìn thấy V qua J2→V.

Với đầy đủ branches, routeCost của đường J2–V–J2 ném lỗi missing directed edge trước khi trả báo cáo. Đây là lỗi dữ liệu hợp đồng nhánh, không phải chương trình im lặng kết luận tất cả đều ổn.

Bản sửa tối thiểu là thêm lại V→J2 với sec bằng 5, rồi kiểm tra trong blockout rằng chiều ngược thật sự đi được và nhận ra được. Thêm một lối V→G có thể khôi phục khả năng hoàn thành, nhưng sẽ không khôi phục lời hứa “quay lại J2” hoặc path NOTEBOOK gốc; đó là một thiết kế khác cần đổi hợp đồng.

**Bài 4.**

Hai chuỗi đã sắp xếp là:

- J1>B:too-late
- J1>O1:visual-redundancy

Trong ví dụ, evidence là khai báo các dạng tín hiệu được cam kết cho điểm tiếp cận. Nó chỉ có color nên không thỏa điều kiện khai báo text + shape, dù trường label/shape chưa bị xóa. Đây cũng là nhắc nhở không suy ra asset render từ một object dữ liệu.

Đổi beforeCommit thành true và thêm text/shape vào evidence chỉ sửa khẳng định. Cần kiểm chứng vị trí, che khuất, cỡ chữ, thứ bậc thị giác, bản địa hóa và hoạt động đúng trạng thái. Text + shape vẫn là thị giác, không chứng minh có phương án chơi không thị giác.

**Bài 5.**

Tổng là 8 + 10 + 7 + 7 + 12 + 10 + 8 + 6 = 68 giây, nên elapsedMs bằng 68.000. complete bằng true. reversals bằng 1 tại J1–O1–J1.

Cả trace này lẫn explored đều có một lần quay về hai bước. Một người có thể chủ động xem vườn rồi rút lui; người kia đi đủ góc sổ tay và phải quay về theo thiết kế. Không trace nào tự chứng minh bối rối, càng không thể xếp “lạc hơn” chỉ từ tổng thời gian hoặc số quay đầu.

Hai dữ kiện có thể thu trong phiên thử phù hợp:

- Góc camera và thông tin thực sự được trình bày khi đi từ O2 ra B, gồm biển B và lối tới J2.
- Câu trả lời sau lượt về nơi người chơi nghĩ mình đã tới và mục tiêu họ đang theo, cùng việc có dùng trợ giúp không.

Cần đồng ý với cách ghi nhận; một log “ready” vẫn không chứng minh họ đã đọc hiểu.

**Bài 6.**

Ba thông tin: tên/nét nhận diện B; xác nhận nhánh vườn lan đã nối lại tuyến tiến triển; hướng tới J2 hoặc đích kế tiếp đang hợp lệ. Có thể dùng bồn tưới đặc trưng, nhãn “Sảnh tưới cây” và dấu tiếp tục, nhưng phải có phương án ngoài thị giác nếu phạm vi hỗ trợ yêu cầu.

Một bộ ba tình huống có thể là:

1. Bản dựng thường, vào B từ O2, không mở overlay debug; kiểm tra nhận ra B và tìm tiếp J2.
2. Cỡ chữ lớn trên viewport hẹp, vào B từ J1 rồi từ O2; kiểm tra nhãn không cắt dấu, không chồng lối chọn và điểm điều khiển còn dùng được.
3. Âm tắt và chế độ không phụ thuộc màu, vào B từ O2; xác nhận thông tin quyết định vẫn được thể hiện. Nếu thử nhu cầu không thị giác, lập thêm tình huống với kênh không thị giác thực, không coi phép thử âm tắt là đại diện.

Mẫu lỗi: “Build G12, state all-open, tiếp cận O2→B, viewport hẹp/cỡ chữ lớn/âm tắt; nhãn sảnh bị cắt dòng cuối, dấu hướng J2 nằm ngoài khung camera; người điều phối chưa diễn giải động cơ; cần sửa layout và thử lại.” Đây là mẫu giả lập cách ghi, không phải quan sát đã xảy ra.

Không được khẳng định người chơi thật đều hiểu đường hoặc sản phẩm đã đáp ứng khả năng tiếp cận rộng. Cũng chưa được khẳng định motor qua cửa thật hay mốc không bị che trong mọi camera. Kiểm tra JavaScript không bao phủ các lớp đó.

</details>

## 13. Câu hỏi tự kiểm tra

Trước khi áp dụng vào màn khác, tự trả lời ngắn:

1. Vì sao một tuyến được tác giả gọi là chính có thể dài hơn tuyến ngắn nhất?
2. “Có một đường từ S tới E” thiếu điều kiện gì để phát hiện V bị kẹt?
3. Một nhánh không có đường quay ngược có nhất thiết sai không?
4. Cần gì tại điểm nối lại ngoài việc tạo một cửa ra?
5. Vì sao trước điểm cam kết khác với trước điểm tới nơi?
6. Kiểm tra text + shape không chứng minh được khả năng nào?
7. Vì sao đo thời gian từ ready tới chọn không phải đo trực tiếp thời gian hiểu?
8. Khi thêm chìa khóa và cửa đóng theo trạng thái, điều gì phải thay đổi trong mô hình kiểm tra?

<details>
<summary>Gợi ý trả lời tám câu tự kiểm tra</summary>

1. “Chính” đang mô tả xương sống tổ chức trải nghiệm; “ngắn nhất” tối ưu một đại lượng đã chọn. Hai tiêu chí có thể khác mà không mâu thuẫn.
2. Phải xét cả những trạng thái tới được từ S có còn đường tới E hay không. Ở đồ thị vùng tĩnh, dùng tập reachable trừ canFinish.
3. Không. Một nhánh một chiều có thể hợp lệ nếu được thông báo trước cam kết và vẫn bảo đảm các lời hứa mục tiêu. Nếu cần quay về sưu tập, phải hỗ trợ rõ.
4. Cần xác nhận địa điểm, liên hệ với không gian đã biết và thông tin tiếp tục theo mục tiêu hiện tại. Kết nối hình học không tự tạo nhận biết.
5. Thông tin lựa chọn phải xuất hiện khi người chơi còn quyền chọn/không chọn, chứ không chỉ sau khi họ đã đi vào một đoạn không thể quay lại.
6. Không chứng minh có kênh ngoài thị giác, không chứng minh kích thước/độ tương phản đủ và không chứng minh người chơi đã hiểu. Nó mới là kiểm tra khai báo thị giác.
7. Ready là thời điểm kỹ thuật định nghĩa; người chơi có thể đang quan sát chỗ khác hoặc theo một mục tiêu khác. Cần diễn giải cùng bối cảnh và quan sát.
8. Nút phải bao gồm đủ trạng thái quyết định kết nối, hoặc validator phải được giới hạn tuyên bố rõ ràng. Đồ thị vùng “mọi cửa mở” không kiểm tra được trạng thái không chìa.

</details>

## 14. Checklist nghiệm thu

Rà soát các điều kiện sau trước khi chuyển bản thiết kế sang blockout và thử nghiệm:

- [ ] Điều kiện hoàn thành cơ bản tách khỏi mục tiêu sưu tập hoặc thử thách phụ.
- [ ] Tuyến tham chiếu được ghi bằng ID vùng ổn định, không bị nhầm với đường ngắn nhất.
- [ ] Mỗi cạnh ghi hướng và hồ sơ/trạng thái dùng được; không tự suy chiều ngược.
- [ ] Mỗi nhánh có điểm vào, điểm nối lại hoặc điểm quay về, nội dung và chi phí ước lượng.
- [ ] Nhánh được gọi là tùy chọn không chứa điều kiện bắt buộc chưa được công bố.
- [ ] Đã kiểm tra nơi vào được nhưng không thể tiếp tục, trong đúng miền trạng thái của mô hình.
- [ ] Thông tin vai trò và tính một chiều có trước điểm cam kết.
- [ ] Mốc toàn cục đi cùng dấu cục bộ và xác nhận tại nơi nối lại.
- [ ] Tín hiệu không chỉ dựa vào màu; nhu cầu không thị giác có phương án riêng nếu thuộc phạm vi.
- [ ] Các hướng tiếp cận, camera và lượt quay lại chưa được validator bao phủ đã được liệt kê.
- [ ] Trace dùng tên chỉ số trung tính, tách dữ liệu tổng hợp khỏi thời gian/hành vi đã đo.
- [ ] Kế hoạch blockout/playtest có câu hỏi, phiên bản, điều kiện, quyền dừng và tiêu chí thử lại.

**Ghi nhớ:** Kết quả mong muốn của thiết kế là người chơi có quyền lựa chọn, nhận ra hậu quả của việc rẽ và có cách tiếp tục đúng lời hứa. Đồ thị giúp ngăn một số lỗi cấu trúc; mốc và tín hiệu giúp không gian có thể hiểu; chỉ bản dựng và kiểm chứng phù hợp mới cho biết chúng đang cùng hoạt động.

## 15. Tài liệu tham khảo

Các liên kết được kiểm tra khi biên soạn ngày 17-12-2026. Tài liệu trực tuyến và đường stable có thể thay đổi; hãy đối chiếu phiên bản engine mà dự án thực sự dùng. Các ID, chi phí, đồ thị Nhà kính Ban Mai, schema, test và bài tập là ví dụ độc lập của bài, không phải benchmark hoặc dữ liệu trích từ một game thương mại.

1. [The Level Design Book — Flow](https://book.leveldesignbook.com/process/layout/flow): cách tác giả phân biệt lập kế hoạch luồng di chuyển và trải nghiệm cần blockout/playtest. Không dùng các phần trăm hay ví dụ thể loại ở nguồn như ngưỡng đã được đo cho bài này.
2. [The Level Design Book — Wayfinding](https://book.leveldesignbook.com/process/blockout/wayfinding): góc nhìn đặt người chơi chủ động hiểu không gian và dùng thông tin định hướng. Mô hình cue trong bài chỉ là một công cụ nhỏ, không phải bản triển khai toàn bộ lý thuyết của nguồn.
3. [The Level Design Book — Playtesting](https://book.leveldesignbook.com/process/blockout/playtesting): lập câu hỏi, phạm vi và quan sát phiên thử. Kế hoạch được đề xuất ở đây chưa được chạy với người tham gia.
4. [Godot Engine — AStar2D](https://docs.godotengine.org/en/stable/classes/class_astar2d.html): tham khảo biểu diễn điểm, kết nối có tham số hai chiều và trạng thái vô hiệu hóa điểm. JavaScript trong bài là đồ thị/validator riêng, không gọi API Godot.
5. [Epic Games — Level Designer Quick Start](https://dev.epicgames.com/documentation/en-us/unreal-engine/level-designer-quick-start-in-unreal-engine): thao tác tạo level, đặt actor và chạy thử trong Unreal Editor. Không dùng để xác nhận độ rõ của các mốc trong một bản dựng chưa có.
6. [Xbox Accessibility Guideline 103 — Additional cues](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-103-additional-cues): thông tin quan trọng không phụ thuộc màu hay một giác quan duy nhất. Một phép kiểm metadata hoặc mô phỏng màu không chứng nhận khả năng tiếp cận toàn bộ trò chơi.
