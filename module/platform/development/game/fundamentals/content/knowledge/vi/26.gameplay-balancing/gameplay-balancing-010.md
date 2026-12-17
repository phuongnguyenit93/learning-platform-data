# Phân biệt cân bằng số liệu với cảm nhận về công bằng

> **Trọng tâm bài học:** Phân biệt mệnh đề cân bằng có điều kiện với cảm nhận công bằng, rồi dùng đúng loại bằng chứng để chọn sửa luật, đường trình bày hay quy trình đánh giá. **Nguyên tắc cốt lõi:** Giữ quyền xác nhận tài nguyên và điểm độc lập với tín hiệu, không biến assertion hoặc rating giả lập thành một phán quyết công bằng cho người chơi thật.

## Mục tiêu học tập

1. Viết một mệnh đề cân bằng có điều kiện thay vì chỉ nói “hai bên ngang nhau”.
2. Chỉ ra một cặp công cụ có cùng hiệu suất danh nghĩa nhưng khác kết quả trong cửa sổ ngắn.
3. Tách quy tắc xác nhận kết quả khỏi tín hiệu trình bày và đánh giá do người chơi tự báo cáo.
4. Đọc một dấu vết thời gian để phát hiện cảnh báo muộn, chi phí chưa báo trước hoặc xác nhận chậm.
5. Đối chiếu số người được xếp vào từng điều kiện, kết quả bị thiếu và các cặp câu trả lời thay vì chỉ nhìn một điểm trung bình.
6. Chọn đúng loại sửa chữa: sửa luật, sửa cách thể hiện, sửa lỗi kỹ thuật hay thu thêm bằng chứng.

Một nhóm thử nghiệm nói: “Hai công cụ cùng tạo được 12 đơn vị nước hữu ích, vậy chúng công bằng.” Một người chơi lại nói: “Tôi không biết lúc nào khay nhận nước, bấm rồi không thấy gì, sau đó mới biết đã mất nước.” Hai phát biểu này có thể cùng mô tả đúng những phần khác nhau của cùng một trò chơi.

Cân bằng số liệu trả lời một câu hỏi đã định nghĩa về hệ thống: so sánh cái gì, trong điều kiện nào, với giới hạn thời gian và tài nguyên nào. Cảm nhận về công bằng là trải nghiệm của người chơi trước những gì họ nhận biết, có thể làm và thấy xảy ra. Không thể thay một trong hai bằng phía còn lại.

Bài này dùng trò chơi hư cấu, không thương mại hóa, **Vườn Nhỏ**. Người chơi chọn dụng cụ và tưới các khay cây bằng tài nguyên trong game. Không có tiền thật, phần thưởng mua ngẫu nhiên hay yêu cầu phải tiếp tục chơi. Mọi số liệu khảo sát và log trong bài đều được tạo để học, không thu từ người tham gia thật.

## 1. Bối cảnh và điều kiện chuẩn bị

Kiến thức đầu vào: biết biến trạng thái, điều kiện, vòng lặp cập nhật và kiểm thử đơn giản. Phần JavaScript chỉ dùng số nguyên, mảng và Map; không cần engine hay gói bên ngoài. Người học có thể đọc trước các bảng rồi mới chạy chương trình.

Một bộ kiểm thử chạy được không chứng minh rằng trò chơi đã dễ tiếp cận, người chơi thực sự hiểu tín hiệu hay tất cả mọi người sẽ thấy công bằng. Những kết luận đó cần bằng chứng từ bản build và hoạt động đánh giá phù hợp.

## 2. Hai đối tượng khác nhau cần quan sát

### 2.1. Cân bằng số liệu luôn có hợp đồng so sánh

Một phát biểu đủ dùng có dạng:

> Với cùng ngân sách nước, trên cùng chuỗi khay, trong 24 tick của mô hình, tổng lượng tưới hữu ích của hai công cụ bằng nhau.

Nó khác hẳn:

> Mọi lúc, với mọi người chơi và mọi màn, hai công cụ có giá trị như nhau.

Phát biểu thứ nhất cho biết điều kiện và phạm vi. Phát biểu thứ hai mạnh hơn rất nhiều nhưng chưa có bằng chứng. Khi thời gian còn lại, khoảng cách tới cây, nhịp nạp lại hoặc khả năng đổi quyết định khác đi, thứ tự lựa chọn có thể đổi.

| Thành phần hợp đồng | Câu hỏi phải trả lời | Ví dụ Vườn Nhỏ |
|---|---|---|
| Đối tượng | So công cụ, nhân vật, vị trí hay phiên bản? | Bình nhỏ và bình theo mẻ |
| Mục tiêu | Tối đa sản lượng, hoàn thành nhiệm vụ hay giảm thời gian? | Lượng tưới đã xác nhận |
| Đơn vị | “Nhanh hơn” tính bằng gì? | Đơn vị nước và tick |
| Ngân sách | Tài nguyên và số hành động có giống nhau không? | 12 đơn vị nước |
| Chân trời | Tính tới lúc nào? | 24 tick, kể cả kết quả hoàn tất đúng tick 24 |
| Tình huống | Đầu vào ngoại sinh nào được giữ như nhau? | Không có di chuyển hay khay đầy |
| Điều kiện biên | Có cho đổi công cụ, hủy, cộng dồn, chia nhỏ không? | Không có trong ca tính đầu tiên |
| Bất biến | Điều gì không được vi phạm dù kết quả đẹp? | Không trừ nước hai lần cho cùng lệnh |

“Cân bằng” không nhất thiết là mọi chỉ số bằng nhau. Hai lựa chọn có thể cố ý khác nhau để tạo đánh đổi. Vấn đề là đánh đổi ấy có phục vụ mục tiêu và có lựa chọn khả thi trong những ngữ cảnh dự kiến hay không.

### 2.2. Cảm nhận về công bằng không nằm sẵn trong bảng tuning

Người chơi không trực tiếp đọc biến nội bộ. Họ thấy cảnh, nghe hoặc đọc tín hiệu, dùng thiết bị, hình thành dự đoán, hành động rồi suy luận từ phản hồi. Một quy tắc đúng có thể bị trình bày thiếu; một quy tắc sai cũng có thể trông hợp lý trong một đoạn ngắn.

Có ít nhất bốn câu hỏi riêng:

- **Kết quả:** Tôi nhận được bao nhiêu? Có bị mất tài nguyên vô cớ không?
- **Quy trình:** Cùng một điều kiện có được xử lý nhất quán không?
- **Thông tin và khả năng hành động:** Tôi có cơ hội biết điều cần biết và thực hiện lựa chọn không?
- **Cách giải thích:** Sau một lượt thất bại, tôi có hiểu lý do và thấy một cách thử lại có ý nghĩa không?

Đây là khung chẩn đoán cho bài, không phải bộ câu hỏi tâm lý đã được kiểm định. Không nên cộng bốn phần thành một “điểm công bằng tuyệt đối”.

Khung [MDA của Hunicke, LeBlanc và Zubek](https://aaai.org/papers/ws04-04-001-mda-a-formal-approach-to-game-design-and-game-research/) phân biệt cơ chế, động thái khi chơi và trải nghiệm mong muốn. Trong bài này, cách tách đó giúp tránh nhảy thẳng từ một tham số sang kết luận về trải nghiệm. Nó không cung cấp một công thức chứng nhận công bằng.

### 2.3. Thắng, hài lòng và thấy công bằng không đồng nghĩa

Một người có thể thua nhưng hiểu nguyên nhân, có lựa chọn và vẫn đánh giá lượt chơi là công bằng. Một người có thể thắng nhờ phần thưởng bất ngờ, nhưng cảm thấy kết quả tùy tiện. Một lời phàn nàn có thể chỉ đúng lỗi trình bày dù bản build không sai phép tính.

Cũng không nên suy luận ngược rằng mọi sự khó chịu đều là lỗi. Một câu đố khó, được giới thiệu rõ và có cách thử lại phù hợp, có thể là trải nghiệm có chủ đích. Công việc của người làm game là xác minh rào cản và lời hứa thiết kế, không gạt bỏ cảm xúc cũng không sửa mọi thách thức thành chiến thắng tự động.

## 3. Cùng số trung bình chưa chắc cùng cơ hội

### 3.1. Hiệu suất dài hạn khác kết quả trong một cửa sổ

Hai công cụ độc lập trong ca số học:

| Công cụ | Lượng tưới mỗi lần hoàn tất | Nước phải trả | Thời gian một lần |
|---|---:|---:|---:|
| Bình nhỏ | 2 | 2 | 4 tick |
| Bình theo mẻ | 6 | 6 | 12 tick |

Cả hai có lượng tưới trên nước bằng 1 và sản lượng danh nghĩa trên tick bằng 0,5. Tuy vậy, chỉ cộng sản lượng khi một lần sử dụng đã hoàn tất.

Gọi H là chân trời thời gian, W là nước ban đầu, d là thời gian, c là chi phí và q là lượng tưới. Trong mô hình không di chuyển, không hủy, không giới hạn khay:

- Số lần hoàn tất N = min(floor(H / d), floor(W / c)).
- Lượng tưới hữu ích = N × q.
- Nước đã trả = N × c.

Với H = 24 và W = 12, bình nhỏ hoàn tất ở tick 4, 8, 12, 16, 20, 24; bình theo mẻ ở tick 12 và 24. Cả hai tưới 12 và trả 12.

Với H = 10 và W = 12, bình nhỏ tưới 4 nhưng bình theo mẻ chưa có lần hoàn tất nào. Điều này không chứng minh bình theo mẻ “không công bằng”; nó chỉ bác bỏ phát biểu rằng hai công cụ giống nhau ở mọi chân trời. Nếu các nhiệm vụ thực tế thường kết thúc trong 10 tick, hợp đồng cân bằng 24 tick có thể không phải hợp đồng cần kiểm tra.

### 3.2. Giữ cả phân bố và điều kiện biên

Một bảng tuning nên đi cùng những câu hỏi:

- Công cụ phát huy giá trị ở khoảng thời gian nào?
- Nước dư có dùng tiếp được không, hay bị xóa ở cuối màn?
- Thao tác có thể hủy mà không trả phí không?
- Lượng tưới vượt mức cây cần có bị lãng phí không?
- Công cụ có tác động tới nhiều cây hay chỉ một cây?
- Người chơi có đủ thông tin để chọn theo tình huống không?

Nếu thêm cây chỉ cần 1 nước, công cụ q = 6 có thể tạo nhiều lượng tưới danh nghĩa nhưng phần hữu ích thấp. Nếu thêm thời gian di chuyển, tốc độ xử lý khay không còn bằng q/d. Không được âm thầm thêm các giả định này vào kết quả của chương trình bên dưới; hãy tạo ca khác, nêu lại mô hình và thử lại.

### 3.3. Bình đẳng tham số và tương đương chức năng

Dùng cùng một thời hạn cho mọi thiết bị có thể giữ tham số giống nhau nhưng tạo nhu cầu thao tác khác nhau. Cho phép đổi phím hay dùng chế độ bật/tắt không tự động là cho lợi thế về lượng nước. Cần xem hỗ trợ thay đổi **ý định gameplay** hay chỉ thay cách diễn đạt ý định.

[Xbox XAG 107](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-107-input) đề cập phương án điều khiển thay thế, đổi ánh xạ hành động và giảm các yêu cầu giữ hoặc bấm phức tạp. Áp dụng ở đây: kiểm tra rằng phương án thay thế vẫn đi qua cùng nơi xác nhận tưới, không tự động tạo thêm lệnh.

[Xbox XAG 108](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-108-difficulty-options) thảo luận tùy chọn độ khó và hỗ trợ theo từng cơ chế. Không nên dùng một thứ hạng kỹ năng giả định để phủ nhận nhu cầu truy cập thông tin hoặc thao tác. Mô tả rõ mỗi tùy chọn thay đổi gì, có thể đổi lại ra sao và chế độ so sánh nào áp dụng.

## 4. Một luật đúng có thể đi qua chuỗi thể hiện sai

Sơ đồ dưới đây mô tả các ranh giới, không phải mô hình tâm lý dự đoán suy nghĩ:

```mermaid
flowchart TD
  R["Luật và trạng thái có thẩm quyền"] --> P["Bộ trình bày nhận phiên bản và sự kiện"]
  P --> A["Bằng chứng adapter đã áp dụng tín hiệu"]
  A --> E["Người chơi có cơ hội tiếp nhận"]
  E --> I["Diễn giải và lựa chọn của người chơi"]
  I --> C["Ý định được gửi vào gameplay"]
  C --> V["Xác thực thời gian, tài nguyên, danh tính"]
  V --> F["Kết quả xác nhận hoặc lý do từ chối"]
  F --> P
  F --> N["Kiểm thử số liệu và bất biến"]
  E --> O["Quan sát build, thiết bị và tình huống"]
  I --> Q["Tự báo cáo tự nguyện và câu hỏi mở"]
  N --> D["Quyết định sửa theo bằng chứng"]
  O --> D
  Q --> D
```

### 4.1. Có tín hiệu không có nghĩa đã hiểu tín hiệu

Một lời gọi “hiện biểu tượng” chỉ chứng minh game đã gửi yêu cầu. Adapter báo đã áp dụng có thể chứng minh một phần đường dữ liệu. Chưa chắc biểu tượng nằm trong viewport, không bị che, đủ đọc ở phông chữ hiện tại hay đã được người chơi chú ý.

Bài này dùng cueAck để chỉ **tick giả lập mà adapter báo đã áp dụng tín hiệu**. Đây không phải số đo mắt đã nhìn, tai đã nghe hay con người đã hiểu. Chương trình sẽ ghi MODEL_ONLY để không xóa ranh giới này.

[Xbox XAG 103](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-103-additional-cues) khuyến nghị thông tin quan trọng có phương án qua nhiều kênh, không chỉ màu. Trong Vườn Nhỏ, nhãn và hình dạng giúp tránh phụ thuộc màu; người không dùng được thị giác còn cần đường thông tin không thị giác phù hợp. Hai tín hiệu cùng là hình ảnh không thay thế được đường đó.

### 4.2. Chi phí phải biết trước quyết định liên quan

Nếu game chỉ hiện “tốn 3 nước” sau khi đã chấp nhận lệnh, tổng nước có thể đúng nhưng người chơi thiếu thông tin để lựa chọn. Cách sửa đầu tiên có thể là đưa chi phí vào gợi ý hành động và xác nhận rõ thay đổi, không phải giảm chi phí từ 3 xuống 2.

Điều này không bắt buộc mọi trò chơi phải tiết lộ mọi thứ. Cơ chế thông tin ẩn có thể là một phần của câu đố hoặc chiến lược. Nhưng phải xác định trước thông tin nào được phép ẩn và người chơi biết rằng có bất định gì. Đừng dùng “bí mật thiết kế” để che một nhãn sai về chi phí đã cam kết.

### 4.3. Phản hồi trễ làm một thao tác trông như bị mất

Khi ý định đã được chấp nhận mà UI vẫn đứng yên, người chơi có thể bấm lại. Nếu game nhận lần bấm thứ hai thành hành động mới ngoài dự định, lỗi phản hồi kết hợp lỗi chống lặp tạo hậu quả thật về tài nguyên.

Cần tách:

1. Ý định đã gửi.
2. Gameplay chấp nhận hay từ chối.
3. Trạng thái đã đổi.
4. Adapter đã phản ánh thay đổi.
5. Người chơi có thể diễn giải phản hồi đó.

Không lấy hoạt ảnh bắt đầu làm bằng chứng đã ghi điểm, cũng không lấy tiếng “đã xong” làm nơi cộng điểm.

## 5. Sản phẩm mẫu: khay chỉ nhận một lần trong một cửa sổ

Đây là **ca thứ hai độc lập** với bài toán hai dụng cụ ở mục 3. Không cộng ngân sách hay sản lượng của hai ca.

**Hợp đồng sản phẩm đầu-cuối:** bàn giao luật khay, cùng một dấu vết lệnh, hai cấu hình trình bày và một chương trình JavaScript tự chứa ở mục 6. Đầu vào gồm `RULE`, `COMMANDS`, `A`, `B`, `LIMITS`, cùng bộ `ROSTER`/`ROWS` hư cấu được định nghĩa trọn vẹn trong chương trình; đầu ra là JSON gồm kết quả có thẩm quyền, các issue trình bày và mô tả rating. Nghiệm thu phải giữ kết quả 10 điểm/còn 3 nước, báo bốn issue của A, không tìm thấy issue đã định nghĩa ở B, và vẫn báo đủ ba cặp rating thiếu. Không thêm trường phán quyết `fair = true`, không sửa luật để khớp một đánh giá tự báo cáo. Các quyết định thiết kế và nhánh ngoại lệ ở mục 5.3 giải thích vì sao bộ sản phẩm này tách được các ranh giới mà không giả làm thử nghiệm người thật.

### 5.1. Luật có thẩm quyền

Một tick trong ví dụ tương ứng 100 ms thời gian mô phỏng khi chạy bình thường. Đó là đơn vị giảng dạy; không phải mốc phản ứng thích hợp cho mọi người chơi.

- Lượt hiện tại: garden-1; lần kích hoạt khay: tray-1.
- Khay chấp nhận một lệnh tưới tại các tick từ 6 tới trước 12, tức [6, 12).
- Lệnh phải thuộc đúng lượt và lần kích hoạt.
- Chi phí: 3 nước; phần thưởng: 10 điểm.
- Nước ban đầu: 6; điểm ban đầu: 0.
- Khay chỉ chấp nhận một lệnh trong lần kích hoạt.
- Gửi lại đúng cùng mã lệnh và cùng payload không tạo hiệu ứng mới.
- Cùng mã lệnh nhưng payload khác là dữ liệu mâu thuẫn: từ chối toàn bộ batch trước khi tính.
- Không có mạng, tài khoản, ghi tệp hoặc cạnh tranh giữa các tiến trình trong mô hình.

Thứ tự xử lý cho lệnh chưa có receipt: danh tính → cửa sổ thời gian → khay đã xử lý chưa → đủ nước → cập nhật. Vì vậy lệnh tick 12 được báo outside, dù khay đã xong. Đây là chính sách phân loại cố định của ví dụ, không phải thứ tự phổ quát bắt buộc cho mọi game.

| Lệnh | Tick | Đặc điểm | Kết quả |
|---|---:|---|---|
| early | 5 | Đúng danh tính nhưng sớm | outside |
| old | 7 | Thuộc lượt cũ | stale |
| one | 8 | Hợp lệ và đủ nước | accepted |
| one, phát lại nguyên vẹn | 8 | Cùng mã và payload | duplicate |
| two | 9 | Lệnh mới nhưng khay đã xong | already_done |
| late | 12 | Đúng biên đóng, bị loại bởi [6,12) | outside |

Đầu ra bắt buộc: 10 điểm, còn 3 nước. Không trừ thêm nước vì lệnh phát lại hoặc vì người chơi bấm thêm sau xác nhận.

### 5.2. Hai cách trình bày, cùng một reducer

| Thuộc tính | Phiên bản A | Phiên bản B |
|---|---:|---:|
| Tín hiệu khay được adapter xác nhận | Tick 10 | Tick 4 |
| Chi phí được xác nhận đã thể hiện | Không có bằng chứng | Tick 4 |
| Phản hồi cho lần accepted ở tick 8 | Tick 11 | Tick 9 |
| Kênh khai báo trong fixture | Chỉ màu | Nhãn, hình dạng, narration |
| Luật nhận lệnh, chi phí, điểm | Giống nhau | Giống nhau |

Ta đặt hai mục tiêu kỹ thuật cho **fixture**, không phải tiêu chuẩn sức khỏe hay mức phản ứng của con người:

- Có ít nhất 4 tick sử dụng được sau bằng chứng tín hiệu và trong cửa sổ nhận lệnh.
- Xác nhận kết quả cách accepted không quá 2 tick.

Cửa sổ còn sử dụng được được tính:

available = max(0, close − max(open, cueAck)).

A có 12 − max(6,10) = 2 tick. B có 12 − max(6,4) = 6 tick. B được báo từ tick 4, nhưng không vì thế có 8 tick được phép tưới: lệnh trước tick 6 vẫn bị loại. Phần báo trước và phần chấp nhận là hai khái niệm khác nhau.

Tại tick 8, A xác nhận chậm 3 tick, B chậm 1 tick. A không chứng minh đã thể hiện chi phí trước lệnh. B có trước 4 tick.

Nếu costAck trùng tick accepted, chương trình không biết thứ tự trong tick nên **không coi là đã báo trước**. Cần timestamp có thứ tự rõ hơn, hoặc thể hiện từ tick trước. Quy tắc bảo thủ này tránh dùng một độ phân giải thô để tạo bằng chứng mạnh hơn nó có.

### 5.3. Vì sao không đổi luật ngay?

Bốn lý do thiết kế:

1. **Khoanh vùng nguyên nhân.** Đổi cả chi phí và tín hiệu khiến khó biết sửa nào giải quyết phàn nàn.
2. **Giữ khả năng kiểm thử.** Hai presentation cùng dùng một chuỗi lệnh và một reducer cho phép phát hiện vô tình thay luật.
3. **Giữ quyền quyết định của người chơi.** Biết trước cửa sổ và chi phí tạo cơ hội hành động; game không cần lén cộng điểm bù.
4. **Giữ kết luận đúng mức.** Không có issue trong audit mô hình chỉ nghĩa là không vi phạm những phép kiểm đã viết. Vẫn phải kiểm tra build thực tế và trải nghiệm.

Ngoại lệ: nếu kiểm thử phát hiện lệnh hợp lệ bị trừ nước hai lần, đó là lỗi luật/triển khai phải sửa trước. Không dùng một tooltip đẹp để che tổn thất dữ liệu thật. Nếu có yêu cầu truy cập chưa được hỗ trợ, không đợi đủ điểm khảo sát mới xử lý rào cản đã xác minh.

## 6. Ví dụ JavaScript tự chứa và có thể chạy

Lưu khối sau thành một tệp JavaScript trong môi trường học tập của riêng bạn, chẳng hạn fairness-model.cjs, rồi chạy bằng Node.js. Chương trình không phát âm thanh, không vẽ UI, không ghi tệp và không liên lạc dịch vụ nào.

Nó có ba phần độc lập: tính công cụ; reducer và audit trình bày; tổng hợp bộ quan sát hoàn toàn giả lập. Các hàm trả object mới, không sửa các fixture đầu vào. Hàm exact yêu cầu tập khóa chính xác; miền số và số bản ghi đều có giới hạn.

```javascript
"use strict";
const assert = require("node:assert/strict");
let checks = 0;
const eq = (a,b) => { assert.deepEqual(a,b); checks++; };
const ok = x => { assert.ok(x); checks++; };
const bad = fn => { assert.throws(fn); checks++; };

function nat(n,name,max=1000000) {
  if (!Number.isSafeInteger(n) || n<0 || n>max)
    throw new TypeError(name);
  return n;
}
function text(s,name) {
  if (typeof s!=="string" || !s.length || s.length>100)
    throw new TypeError(name);
  return s;
}
function exact(o,keys) {
  if (!o || Object.getPrototypeOf(o)!==Object.prototype ||
      JSON.stringify(Object.keys(o).sort())!==JSON.stringify([...keys].sort()))
    throw new TypeError("shape");
}
function runTool(tool,water,horizon) {
  exact(tool,["amount","cost","duration"]);
  for (const k of ["amount","cost","duration"]) {
    nat(tool[k],k,10000);
    if (!tool[k]) throw new RangeError(k);
  }
  nat(water,"water",10000); nat(horizon,"horizon",10000);
  let tick=0, output=0, spent=0;
  const commits=[];
  while (tick+tool.duration<=horizon && spent+tool.cost<=water) {
    tick+=tool.duration;
    spent+=tool.cost;
    output+=tool.amount;
    commits.push(tick);
  }
  return {output,spent,commits};
}
const RULE={
  run:"garden-1", activation:"tray-1", open:6, close:12,
  cost:3, reward:10, water:6
};
function validRule(r) {
  exact(r,["run","activation","open","close","cost","reward","water"]);
  text(r.run,"run"); text(r.activation,"activation");
  for (const k of ["open","close","cost","reward","water"])
    nat(r[k],k,10000);
  if (r.open>=r.close || r.cost===0 || r.reward===0)
    throw new RangeError("rule");
}
function play(r,commands) {
  validRule(r);
  if (!Array.isArray(commands) || commands.length>1000)
    throw new TypeError("commands");
  let previous=-1;
  const identities=new Map();
  for (const c of commands) {
    exact(c,["id","run","activation","tick"]);
    text(c.id,"id"); text(c.run,"run"); text(c.activation,"activation");
    nat(c.tick,"tick",10000);
    if (c.tick<previous) throw new RangeError("order");
    previous=c.tick;
    const payload=JSON.stringify([c.run,c.activation,c.tick]);
    if (identities.has(c.id) && identities.get(c.id)!==payload)
      throw new Error("conflicting command id");
    identities.set(c.id,payload);
  }
  let water=r.water, points=0, done=false;
  const receipts=new Map(), log=[];
  for (const c of commands) {
    let decision;
    if (receipts.has(c.id)) decision="duplicate";
    else {
      if (c.run!==r.run || c.activation!==r.activation) decision="stale";
      else if (c.tick<r.open || c.tick>=r.close) decision="outside";
      else if (done) decision="already_done";
      else if (water<r.cost) decision="no_water";
      else {
        water-=r.cost; points+=r.reward; done=true; decision="accepted";
      }
      receipts.set(c.id,decision);
    }
    log.push({id:c.id,tick:c.tick,decision});
  }
  return {water,points,log};
}
const cmd=(id,tick,run=RULE.run)=>({
  id,tick,run,activation:RULE.activation
});
const COMMANDS=[
  cmd("early",5), cmd("old",7,"garden-old"),
  cmd("one",8), cmd("one",8),
  cmd("two",9), cmd("late",12)
];
function auditPresentation(r,p,commitTick,limits) {
  validRule(r);
  exact(p,["cueAck","costAck","feedbackAck","channels","shownCost","shownClose"]);
  exact(limits,["minAvailable","maxFeedbackDelay"]);
  for (const k of ["minAvailable","maxFeedbackDelay"]) nat(limits[k],k,10000);
  for (const k of ["cueAck","costAck","feedbackAck"])
    if (p[k]!==null) nat(p[k],k,10000);
  if (!Array.isArray(p.channels) || !p.channels.length ||
      new Set(p.channels).size!==p.channels.length ||
      p.channels.some(x=>!["color","text","shape","narration"].includes(x)))
    throw new TypeError("channels");
  if (p.shownCost!==null) nat(p.shownCost,"shownCost",10000);
  if (p.shownClose!==null) nat(p.shownClose,"shownClose",10000);
  nat(commitTick,"commitTick",10000);
  if (commitTick<r.open || commitTick>=r.close)
    throw new RangeError("commit outside rule");
  if (p.feedbackAck!==null && p.feedbackAck<commitTick)
    throw new RangeError("feedback before fact");
  const issues=[];
  let available=null, feedbackDelay=null;
  if (p.cueAck===null) issues.push("CUE_EVIDENCE_MISSING");
  else {
    available=Math.max(0,r.close-Math.max(r.open,p.cueAck));
    if (available<limits.minAvailable) issues.push("SHORT_AVAILABLE_WINDOW");
  }
  if (p.costAck===null || p.costAck>=commitTick)
    issues.push("COST_NOT_SHOWN_BEFORE_ACCEPT");
  if (p.shownCost!==r.cost || p.shownClose!==r.close)
    issues.push("DISCLOSURE_MISMATCH_OR_MISSING");
  if (p.channels.every(x=>x==="color")) issues.push("COLOR_ONLY");
  if (p.feedbackAck===null) issues.push("CONFIRMATION_EVIDENCE_MISSING");
  else {
    feedbackDelay=p.feedbackAck-commitTick;
    if (feedbackDelay>limits.maxFeedbackDelay) issues.push("SLOW_CONFIRMATION");
  }
  return {evidence:"MODEL_ONLY",available,feedbackDelay,issues};
}
const LIMITS={minAvailable:4,maxFeedbackDelay:2};
const A={
  cueAck:10,costAck:null,feedbackAck:11,
  channels:["color"],shownCost:3,shownClose:12
};
const B={
  cueAck:4,costAck:4,feedbackAck:9,
  channels:["text","shape","narration"],shownCost:3,shownClose:12
};
const ROSTER=[
  {id:"p1",input:"keyboard",order:"AB"},
  {id:"p2",input:"keyboard",order:"BA"},
  {id:"p3",input:"keyboard",order:"AB"},
  {id:"p4",input:"keyboard",order:"BA"},
  {id:"p5",input:"controller",order:"AB"},
  {id:"p6",input:"controller",order:"BA"},
  {id:"p7",input:"controller",order:"BA"},
  {id:"p8",input:"controller",order:"AB"}
];
const row=(id,version,outcome,rating)=>({id,version,outcome,rating});
const ROWS=[
  row("p1","A","success",2),row("p1","B","success",4),
  row("p2","B","success",4),row("p2","A","success",3),
  row("p3","A","failure",2),row("p3","B","failure",4),
  row("p4","B","success",5),row("p4","A","success",null),
  row("p5","A","success",2),row("p5","B","success",4),
  row("p6","B","failure",3),row("p6","A","failure",1),
  row("p7","B","technical",null),row("p7","A","success",3),
  row("p8","A","success",2),row("p8","B","stopped",null)
];
function summarize(roster,rows) {
  if (!Array.isArray(roster) || !Array.isArray(rows) ||
      roster.length>1000 || rows.length>2000) throw new TypeError("bounds");
  const people=new Map(), byId=new Map();
  const blocks={};
  for (const p of roster) {
    exact(p,["id","input","order"]); text(p.id,"id");
    if (!["keyboard","controller"].includes(p.input) ||
        !["AB","BA"].includes(p.order) || people.has(p.id))
      throw new Error("roster");
    people.set(p.id,p);
    blocks[p.input]??={AB:0,BA:0}; blocks[p.input][p.order]++;
  }
  for (const r of rows) {
    exact(r,["id","version","outcome","rating"]);
    if (!people.has(r.id) || !["A","B"].includes(r.version) ||
        !["success","failure","technical","stopped"].includes(r.outcome))
      throw new Error("record");
    if (r.rating!==null &&
        (!Number.isInteger(r.rating) || r.rating<1 || r.rating>5 ||
         !["success","failure"].includes(r.outcome)))
      throw new Error("rating");
    const key=r.id+":"+r.version;
    if (byId.has(key)) throw new Error("duplicate observation");
    byId.set(key,r);
  }
  // A study stop may leave later planned conditions absent, never observed.
  for (const p of roster) {
    const first=byId.get(p.id+":"+p.order[0]);
    if (first?.outcome==="stopped" && byId.has(p.id+":"+p.order[1]))
      throw new Error("observation after study stop");
  }
  const summary={};
  for (const version of ["A","B"]) {
    const counts={success:0,failure:0,technical:0,stopped:0,missing:0};
    const ratings=[0,0,0,0,0];
    for (const p of roster) {
      const r=byId.get(p.id+":"+version);
      if (!r) { counts.missing++; continue; }
      counts[r.outcome]++;
      if (r.rating!==null) ratings[r.rating-1]++;
    }
    summary[version]={
      enrolled:roster.length,counts,ratings,
      answered:ratings.reduce((a,b)=>a+b,0)
    };
  }
  const pairs={B_higher:0,tied:0,A_higher:0,unpaired:0};
  for (const p of roster) {
    const a=byId.get(p.id+":A"), b=byId.get(p.id+":B");
    if (!a || !b || a.rating===null || b.rating===null) pairs.unpaired++;
    else if (b.rating>a.rating) pairs.B_higher++;
    else if (b.rating<a.rating) pairs.A_higher++;
    else pairs.tied++;
  }
  return {summary,pairs,blocks};
}

const small={amount:2,cost:2,duration:4};
const batch={amount:6,cost:6,duration:12};
eq(runTool(small,12,24),{output:12,spent:12,commits:[4,8,12,16,20,24]});
eq(runTool(batch,12,24),{output:12,spent:12,commits:[12,24]});
eq(runTool(small,12,10).output,4);
eq(runTool(batch,12,10).output,0);
for (let h=0;h<=96;h++) for (let w=0;w<=24;w++) {
  for (const tool of [small,batch]) {
    const n=Math.min(Math.floor(h/tool.duration),Math.floor(w/tool.cost));
    const got=runTool(tool,w,h);
    eq(got.output,n*tool.amount);
    eq(got.spent,n*tool.cost);
    eq(got.commits.length,n);
  }
}
const result=play(RULE,COMMANDS);
eq(result.water,3); eq(result.points,10);
eq(result.log.map(x=>x.decision),
   ["outside","stale","accepted","duplicate","already_done","outside"]);
for (let tick=0;tick<=18;tick++) for (let water=0;water<=7;water++) {
  const r={...RULE,water}, c=cmd("test",tick);
  const got=play(r,[c,c,c]);
  const accepted=tick>=r.open && tick<r.close && water>=r.cost;
  eq(got.points,accepted?r.reward:0);
  eq(got.water,water-(accepted?r.cost:0));
  eq(got.log.slice(1).map(x=>x.decision),["duplicate","duplicate"]);
}
const auditA=auditPresentation(RULE,A,8,LIMITS);
const auditB=auditPresentation(RULE,B,8,LIMITS);
eq(auditA.available,2); eq(auditB.available,6);
eq(auditA.feedbackDelay,3); eq(auditB.feedbackDelay,1);
eq(auditA.issues,["SHORT_AVAILABLE_WINDOW","COST_NOT_SHOWN_BEFORE_ACCEPT",
                  "COLOR_ONLY","SLOW_CONFIRMATION"]);
eq(auditB.issues,[]);
const study=summarize(ROSTER,ROWS);
eq(study.summary.A.counts,{success:6,failure:2,technical:0,stopped:0,missing:0});
eq(study.summary.B.counts,{success:4,failure:2,technical:1,stopped:1,missing:0});
eq(study.summary.A.ratings,[1,4,2,0,0]);
eq(study.summary.B.ratings,[0,0,1,4,1]);
eq(study.summary.A.answered,7); eq(study.summary.B.answered,6);
eq(study.pairs,{B_higher:5,tied:0,A_higher:0,unpaired:3});
eq(study.blocks,{keyboard:{AB:2,BA:2},controller:{AB:2,BA:2}});
const snapshot=JSON.stringify([RULE,COMMANDS,ROSTER,ROWS,A,B]);
play(RULE,COMMANDS); summarize(ROSTER,ROWS); auditPresentation(RULE,A,8,LIMITS);
eq(JSON.stringify([RULE,COMMANDS,ROSTER,ROWS,A,B]),snapshot);
bad(()=>runTool({...small,cost:0},12,24));
bad(()=>runTool(small,NaN,24));
bad(()=>play({...RULE,close:6},[]));
bad(()=>play(RULE,[cmd("x",8),cmd("x",9)]));
bad(()=>play(RULE,[cmd("x",9),cmd("y",8)]));
bad(()=>auditPresentation(RULE,{...B,feedbackAck:7},8,LIMITS));
bad(()=>summarize(ROSTER,[...ROWS,ROWS[0]]));
bad(()=>summarize(ROSTER,[...ROWS.slice(1),{...ROWS[0],rating:0}]));
const missing=summarize(ROSTER,ROWS.filter(r=>!(r.id==="p2"&&r.version==="B")));
eq(missing.summary.B.counts.missing,1);
eq(missing.summary.B.counts.failure,2);
eq(missing.pairs.unpaired,4);
const missingCue=auditPresentation(RULE,{...B,cueAck:null},8,LIMITS);
eq(missingCue.available,null);
ok(missingCue.issues.includes("CUE_EVIDENCE_MISSING"));
console.log(JSON.stringify({
  toolsAt24:{small:runTool(small,12,24).output,batch:runTool(batch,12,24).output},
  toolsAt10:{small:runTool(small,12,10).output,batch:runTool(batch,12,10).output},
  authority:result,auditA,auditB,study,checks
},null,2));

```

### 6.1. Đầu ra cần đối chiếu

Chương trình in object JSON đầy đủ. Những trường then chốt:

| Phần | Đầu ra |
|---|---|
| toolsAt24 | small = 12, batch = 12 |
| toolsAt10 | small = 4, batch = 0 |
| authority | water = 3, points = 10 |
| auditA | available = 2, feedbackDelay = 3, có bốn issue |
| auditB | available = 6, feedbackDelay = 1, issues rỗng |
| Cặp rating đầy đủ | B cao hơn 5, hòa 0, A cao hơn 0 |
| Cặp rating không đủ hai phía | 3 |
| Kiểm tra nhúng | 15.041 assertion PASS |

Bốn issue của A là SHORT_AVAILABLE_WINDOW, COST_NOT_SHOWN_BEFORE_ACCEPT, COLOR_ONLY và SLOW_CONFIRMATION. Không có trường fair = true; cố ý không tạo kết luận đó.

Phần kiểm thử công cụ quét 97 chân trời từ 0 tới 96 và 25 ngân sách từ 0 tới 24, đối chiếu vòng lặp bằng công thức số lần hoàn tất. Phần reducer quét các tick quanh cửa sổ và nhiều mức nước, rồi phát lại lệnh để kiểm tra hiệu ứng chỉ xảy ra một lần. Đây là các kiểm tra độc lập về kết quả của mô hình, không phải đo hiệu năng hay thử người chơi.

Module [node:assert](https://nodejs.org/api/assert.html) hỗ trợ kiểm thử bất biến; chương trình dùng chế độ strict để tránh so sánh kiểu lỏng. Không cần cài package. Nếu assertion thất bại, dừng đọc kết quả tổng hợp như một kết quả đã xác minh và tìm đúng fixture đầu tiên sai.

### 6.2. Các giới hạn kỹ thuật cần biết

- Receipt chỉ tồn tại trong một lần gọi play, tối đa 1.000 lệnh. Không phải hệ thống exactly-once qua mạng hay qua lần khởi động.
- Thời gian là số nguyên cùng miền tick, không phải đồng hồ wall-clock hay timestamp phần cứng.
- Quyết định một lần theo batch không chứng minh xử lý tranh chấp đa luồng hoặc nhiều máy.
- Tập khóa và miền số được kiểm tra nhằm làm ví dụ rõ nghĩa, không phải parser bảo mật cho mọi dữ liệu không tin cậy.
- auditPresentation nhận commitTick do caller đưa vào. Khi tích hợp, phải lấy nó từ sự kiện accepted có thẩm quyền, không lấy từ lúc UI nhận nút bấm.
- Kênh narration là khai báo fixture. Mã không chạy screen reader, không chứng minh nội dung đã đọc, cũng không giải quyết trường hợp cần đồng thời không hình và không âm.
- summarize không thu dữ liệu và không tự chứng minh đã xin đồng ý; quy trình thu thập bên ngoài phải thực hiện việc đó.
- Số lượng assertion lớn là kết quả lặp các ca xác định, không phải số người, số thiết bị hoặc xác suất game không có lỗi.


## 7. Đọc bộ quan sát giả lập mà không biến cảm xúc thành phép tính

### 7.1. Bộ dữ liệu này được tạo để học

ROSTER chứa tám mã người tham gia hư cấu, không có dữ liệu cá nhân thật. Mỗi mã được dự kiến dùng cả A và B. Trong từng nhóm thiết bị của fixture có hai thứ tự AB và hai thứ tự BA. Đây là một bố trí để minh họa việc cân đối thứ tự, không phải mẫu đủ cho bất kỳ kết luận thị trường nào.

Câu hỏi gắn với trường rating được định nghĩa trong bài:

> “Trong lượt vừa chơi, tôi thấy cách xử lý kết quả là công bằng.”

Các mức từ 1 tới 5 tương ứng rất không đồng ý, không đồng ý, trung lập, đồng ý và rất đồng ý. Người tham gia có thể không trả lời. Đây là câu hỏi tự tạo cho bài, không phải thang đo công bằng đã được thẩm định. Trong đánh giá thật, cần kiểm tra cách người tham gia hiểu câu hỏi và hỏi thêm về tình huống cụ thể thay vì coi con số tự giải thích.

| Mã | Nhóm input trong ROSTER | Thứ tự | A | B |
|---|---|---|---|---|
| p1 | keyboard | AB | success, 2 | success, 4 |
| p2 | keyboard | BA | success, 3 | success, 4 |
| p3 | keyboard | AB | failure, 2 | failure, 4 |
| p4 | keyboard | BA | success, không trả lời | success, 5 |
| p5 | controller | AB | success, 2 | success, 4 |
| p6 | controller | BA | failure, 1 | failure, 3 |
| p7 | controller | BA | success, 3 | technical, không rating |
| p8 | controller | AB | success, 2 | stopped, không rating |

Các object ROSTER/ROWS và bảng trên mô tả cùng một fixture. Thứ tự liệt kê A/B trong hai cột không thay đổi thứ tự tham gia AB hoặc BA đã ghi.

Ở p7, lỗi kỹ thuật của B xảy ra trước; việc chuyển sang A trong kịch bản giả lập chỉ có thể đại diện cho một lần tiếp tục tự nguyện sau khi đã giải thích và xử lý vấn đề. Không dùng sự đồng ý ban đầu để mặc nhiên yêu cầu người thật tiếp tục. Ở p8, người tham gia dừng ở B, điều kiện cuối; không có quan sát về sau. Chương trình có guard cấm thêm quan sát sau điều kiện đầu tiên mang trạng thái stopped. Nó không thay việc xin phép, hỗ trợ rút lui hoặc xử lý dữ liệu theo phạm vi đã thỏa thuận.

### 7.2. Báo cả mẫu số đăng ký và số trả lời

Kết quả A:

- 8 lượt được dự kiến; 6 success, 2 failure.
- 7 câu trả lời rating, 1 trường hợp không trả lời.
- Histogram theo các mức 1, 2, 3, 4, 5 là [1, 4, 2, 0, 0].

Kết quả B:

- 8 lượt được dự kiến; 4 success, 2 failure, 1 technical, 1 stopped.
- 6 câu trả lời rating, 2 trường hợp không có rating.
- Histogram là [0, 0, 1, 4, 1].

Có thể mô tả thành công trên số lượt dự kiến: A = 6/8, B = 4/8. Nếu muốn mô tả riêng các lượt có kết quả gameplay success hoặc failure, A = 6/8 và B = 4/6. Nhưng hai mẫu số trả lời hai câu hỏi khác nhau; không đổi qua lại để chọn kết luận đẹp.

technical không có nghĩa luật gameplay làm người chơi thất bại. stopped không có nghĩa không thích game, không đủ khả năng hoặc cố tình từ chối tuân thủ. Không có rating cũng không bằng rating = 1 hay = 0. Nếu một bản ghi bị mất, chương trình đưa vào missing, không lặng lẽ gọi nó là failure.

### 7.3. Dữ liệu thứ bậc và cặp ghép

Với năm mã có rating cả A lẫn B, B cao hơn A trong cả năm cặp. Có ba cặp không đủ hai phía. Đây là mô tả hữu ích hơn việc nói mơ hồ “đa số thích B”, nhưng vẫn chưa đủ kết luận rằng B gây ra cảm nhận công bằng cao hơn trong quần thể.

Tại sao?

1. Có lựa chọn ở việc ai trả lời đủ cả hai phía. Ba cặp thiếu có thể khác năm cặp đầy đủ.
2. Thứ tự và việc đã học nhiệm vụ có thể tác động lần sau. Cân đối AB/BA giảm một nguồn lệch thiết kế nhưng không xóa mọi hiệu ứng học hoặc chuyển giao.
3. B gặp một lỗi kỹ thuật và một lần dừng; không được bỏ hai trường hợp đó khỏi báo cáo.
4. Câu hỏi tự tạo chỉ là một phép hỏi, không bao phủ mọi nghĩa của công bằng.
5. Fixture không phải một thử nghiệm thật, nên không có tác động nhân quả thực nghiệm để ước lượng.

Chương trình chỉ so sánh thứ tự rating, không giả định khoảng cách từ 1 tới 2 bằng khoảng cách từ 4 tới 5. Không cộng tỷ lệ thắng với rating rồi gọi tổng đó là “fairness = 87%”.

### 7.4. Tách nhận xét sau lượt khỏi phán đoán về luật

Hãy đọc p3 và p6: cả hai vẫn failure trong B nhưng rating cao hơn. Fixture cho thấy **về mặt dữ liệu** một lượt thua vẫn có thể đi cùng đánh giá thuận lợi hơn. Nó không chứng minh những người thật sẽ phản ứng như vậy.

Câu hỏi mở thích hợp sau một lượt cụ thể:

- “Bạn dự đoán chuyện gì sẽ xảy ra trước khi bấm?”
- “Điều gì khiến bạn nghĩ khay đang nhận nước?”
- “Bạn thấy kết quả ở đâu?”
- “Có điều gì bạn muốn thử khác ở lượt sau?”

Tránh câu dẫn như “Bạn có thấy bản B rõ ràng công bằng hơn không?”. Không nói người tham gia trả lời sai chỉ vì họ không biết biến nội bộ. Có thể họ đã chỉ ra chính khoảng cách giữa biến đó và trải nghiệm.

## 8. Chọn đúng loại sửa chữa

### 8.1. Không gộp bốn vấn đề thành một nút giảm độ khó

| Bằng chứng hiện có | Kết luận đủ hẹp | Hành động phù hợp | Chưa được kết luận |
|---|---|---|---|
| Trừ 6 nước cho một lệnh cost = 3 bị phát lại | Vi phạm bất biến resource/idempotency | Sửa nơi nhận lệnh, thêm regression | Chỉ cần giải thích UI là xong |
| Hai công cụ chỉ khác ở cửa sổ 10 tick | Hợp đồng 24 tick không bao phủ nhiệm vụ ngắn | Kiểm tra phân bố nhiệm vụ, điều chỉnh vai trò hoặc tuning nếu cần | Một công cụ luôn vượt trội |
| Cuộc gọi cueAck ở tick 10 với close = 12 | Fixture không đạt mục tiêu available = 4 | Sửa lịch tín hiệu, kiểm build thực | Người chơi chắc chắn không thể phản ứng |
| Nhãn cost = 2 nhưng reducer trừ 3 | Lời hứa và luật mâu thuẫn | Đồng bộ nhãn theo dữ liệu cùng phiên bản | Giảm cost là phương án duy nhất |
| Cùng luật, cue rõ hơn, rating tự báo cáo khác | Có giả thuyết về thể hiện và trải nghiệm | Tách lỗi kỹ thuật, kiểm tra nhiệm vụ thực và hỏi không dẫn | Mọi tác động là do cue |
| Chỉ một nhóm input không làm được thao tác | Có rào cản cần điều tra ở đầu vào/thiết bị | Kiểm đường hành động tương đương, quyền truy cập cài đặt | Nhóm đó chơi kém hơn |
| Kết quả đẹp chỉ khi loại technical và stopped | Phân tích có nguy cơ chọn mẫu | Khôi phục mẫu số và phân loại đầy đủ | Bản mới tốt hơn hay tệ hơn nói chung |

Tính nhất quán cũng phải gắn với lời hứa. Nếu mode có trợ giúp tự chọn, không so trực tiếp điểm giữa các luật khác nhau như thể chúng cùng một thí nghiệm. Có thể công bố một nhãn mode, tách bảng điểm hoặc chỉ giữ điểm như phản hồi cá nhân. Không dùng nhãn làm người chơi thấy xấu hổ và không biến tùy chọn truy cập cơ bản thành hình phạt tùy tiện.

### 8.2. Một ma trận hai trục có ích nhưng không phải giấy chứng nhận

Tạm gọi một phía là kiểm tra hợp đồng số, phía kia là bằng chứng trải nghiệm trong phạm vi đánh giá đã làm:

| Hợp đồng số | Bằng chứng trải nghiệm | Cách xử lý |
|---|---|---|
| Vi phạm | Có vẻ dễ chịu trong đoạn quan sát | Vẫn sửa vi phạm, tránh UI che lỗi |
| Vi phạm | Nêu ra bất công hoặc không hiểu | Sửa lỗi thật và xác minh đường thể hiện |
| Chưa thấy vi phạm trong tập kiểm | Có vấn đề được lặp lại ở một tình huống | Tái hiện trên build, khoanh UI/input/thông tin, đừng phủ nhận |
| Chưa thấy vi phạm trong tập kiểm | Chưa thấy vấn đề trong phạm vi đã đánh giá | Ghi phạm vi, giữ regression, không suy rộng tới mọi người |

“Chưa thấy” khác “đã chứng minh không thể có”. Nếu log bị thiếu phiên bản hoặc đồng hồ không so sánh được, ô đúng có thể là chưa đủ bằng chứng, không phải pass.

### 8.3. Lộ trình sửa ca A

Một phương án thay đổi tối thiểu:

1. Đưa cảnh báo tới tick 4 trong mô hình; giữ open = 6 và close = 12.
2. Thể hiện cost = 3 và một quy tắc “mỗi khay một lần” trước lúc người chơi có thể quyết định.
3. Lấy trạng thái accepted làm nguồn cập nhật resource/score, rồi áp dụng phản hồi nhanh hơn.
4. Cung cấp nhãn/hình dạng và đường thông tin không thị giác phù hợp; cho phép tắt kênh tùy chọn mà vẫn hiểu trạng thái.
5. Chạy lại cùng dấu vết để xác nhận điểm, nước và kết quả từ chối không đổi.
6. Kiểm tra actual build cho font, focus, che khuất, âm lượng/narration, thiết bị và cài đặt đã hỗ trợ.
7. Chỉ sau đó đánh giá trải nghiệm bằng hoạt động tự nguyện, phù hợp với câu hỏi.

Nếu muốn kéo dài cửa sổ từ 6 tick lên 10 tick, đó là **thay đổi luật thời gian**, không còn là thay đổi trình bày thuần túy. Có thể là lựa chọn tốt, nhưng phải đặt một giả thuyết khác và ghi rõ mode/tuning mới.

## 9. Đưa các ranh giới vào engine

### 9.1. Kiến trúc dữ liệu nhỏ nhưng rõ quyền

Có thể tách các lớp sau:

- **RuleConfig:** phiên bản luật, chi phí, cửa sổ và phần thưởng.
- **GameplayState:** lượt, kích hoạt khay, nước, điểm, receipt đang còn hiệu lực.
- **Intent:** ý định do input layer tạo, có danh tính và tick thuộc miền đã quy định.
- **ConfirmedFact:** accepted hoặc lý do từ chối sau xác thực.
- **PresentationModel:** nhãn, trạng thái chờ, giá trị HUD đọc từ snapshot và thông báo một lần.
- **EvidenceRecord:** bằng chứng riêng cho request, adapter applied và kết quả quan sát; không thay GameplayState.

Cả chuột, phím, tay cầm và phương án thay thế đều tạo cùng loại ý định semantic. Không để nút UI A trừ nước nhưng phím B đi đường tắt chỉ cộng điểm. Gợi ý điều khiển phải dựa vào binding thực tế, không vẽ một tên phím cố định.

Khi đổi màn, đổi profile hoặc kích hoạt lại khay, dùng danh tính/đời binding thích hợp để callback cũ không ghi feedback sang cảnh mới. Đó là tính đúng của đường dữ liệu, không phải hành động bù điểm để làm tỷ lệ thắng đẹp hơn.

### 9.2. Đồng hồ nào trả lời câu hỏi nào?

Trong code, mọi tick cùng một miền. Bản build thực tế thường có nhiều miền:

| Miền | Dùng cho | Không tự suy ra |
|---|---|---|
| Tick mô phỏng | Cửa sổ nhận lệnh, cooldown, resource commit | Thời gian thực người chơi nhìn thấy |
| Thời gian ứng dụng không scale | Lịch UI/tùy chọn/pause theo thiết kế | Timestamp của input phần cứng |
| Timestamp input do nền tảng cung cấp | Xử lý hàng đợi theo API đã chọn | Mốc nhận biết của con người |
| Adapter áp dụng UI | Phiên bản model đã chuyển sang view | Pixel đã đọc được hoặc narration đã được hiểu |
| Quan sát thực nghiệm có đồng ý | Người tham gia thấy/làm/báo cáo điều gì | Mọi quan hệ nhân quả không kiểm soát |

Nếu tạm dừng đóng băng gameplay mà UI tiếp tục, hãy quyết định cửa sổ đang được đo bằng miền nào. Không lấy thời gian UI tiếp tục trong pause làm “thời gian có thể bấm” khi gameplay không nhận lệnh. Nếu không có ánh xạ đồng hồ đã xác minh, giữ các timestamp riêng và báo chưa so sánh được.

Không chuyển đơn vị bằng cách nhân tùy tiện khi có time scale thay đổi. Một tick gameplay dài hơn theo thời gian thực không có nghĩa resource phải hồi hai lần. Phân biệt hỗ trợ tốc độ, thời gian chủ quan và lượng tài nguyên.

### 9.3. Ghi log đủ tái hiện nhưng không gom dữ liệu không cần thiết

Một log nội bộ phục vụ ca lỗi có thể gồm:

- build/rule version, scene/run/activation ID;
- mã hành động và binding generation nếu liên quan;
- tick gameplay và thời điểm adapter với tên miền đồng hồ;
- kết quả xác thực, water/score trước và sau;
- phiên bản presentation và các kênh đã yêu cầu;
- lý do dữ liệu bị thiếu hoặc bị từ chối.

Mã người tham gia nghiên cứu, nếu cần, phải được quản lý theo phạm vi đã đồng ý và tách khỏi dữ liệu game không cần nó. Không ghi toàn bộ phím bấm ngoài game hoặc suy luận tình trạng sức khỏe từ thao tác. Với mẫu nhỏ, một mã giả không làm bản ghi tự động vô danh; tổ hợp thiết bị, thời gian và lời nói có thể nhận diện một người trong nhóm.

## 10. Đo cảm nhận mà không “thiết kế để người chơi trả lời đúng”

### 10.1. Chốt câu hỏi trước

Ví dụ một câu hỏi có thể kiểm tra:

> Giữ nguyên reducer tưới, thay lịch và nội dung thông báo có làm người tham gia dự đoán đúng cửa sổ/chi phí và giải thích kết quả nhất quán hơn trong nhiệm vụ này không?

Nó cụ thể hơn “B có công bằng không?”. Mục tiêu có thể gồm nhiệm vụ dự đoán, lỗi thao tác, câu hỏi mở và self-report. Không coi một rating thay thế cho toàn bộ những bằng chứng này.

Đặt trước tiêu chí kỹ thuật như không mất nước hai lần. Tách guardrail lỗi, ngừng tham gia và sự cố kỹ thuật khỏi cảm nhận. Không cần chờ điểm số trung bình để sửa một bug đã có ca tái hiện.

### 10.2. Kiểm soát thứ tự, nhiệm vụ và kinh nghiệm

Một bố trí ghép cặp giúp so cùng một người ở hai điều kiện nhưng có nguy cơ học từ lần đầu. Có thể:

- dùng nhiệm vụ tương đương đã kiểm tra thay vì lặp nguyên đáp án;
- cân đối và ngẫu nhiên hóa thứ tự trong các nhóm đã định trước;
- ghi kinh nghiệm liên quan và input mode trước khi phân điều kiện;
- giữ quy trình hướng dẫn, môi trường và cài đặt so sánh phù hợp;
- không tước hỗ trợ truy cập mà người tham gia cần chỉ để “giữ tất cả giống nhau”.

[NIST về randomized block designs](https://www.itl.nist.gov/div898/handbook/pri/section3/pri332.htm) mô tả cách tổ chức so sánh trong các khối có yếu tố phụ tương tự và ngẫu nhiên hóa phần còn lại. Ở đây, nhóm input hoặc mức quen nhiệm vụ có thể là yếu tố cần xem xét; cần chọn trước, không chia vô số nhóm sau khi thấy kết quả.

Việc tám mã giả lập có bố trí cân đối không làm mẫu đó thành thử nghiệm đủ lực thống kê. Chọn cỡ mẫu thật cần phù hợp quyết định, biến thiên và thiết kế nghiên cứu. Bài không đưa một số lượng người tối thiểu phổ quát.

### 10.3. Giữ quyền dừng và quyền không trả lời

Giải thích nhiệm vụ, nội dung được ghi, phạm vi sử dụng và cách dừng trước khi bắt đầu. Không yêu cầu người tham gia chịu khó chịu để tạo “dữ liệu đầy đủ”. Nếu họ dừng, dừng phần hoạt động tương ứng; không tự ghi phần còn lại bằng một outcome giả.

Phân biệt việc dừng tham gia với việc yêu cầu không dùng dữ liệu đã thu; xử lý theo thỏa thuận và quy trình thực tế. Không hứa xóa trên mọi hệ thống nếu công cụ và quy trình chưa hỗ trợ điều đó.

Dữ liệu technical có thể cần một lần kiểm thử kỹ thuật khác trước khi hỏi về thiết kế. Không ép người tham gia thử đi thử lại cho tới khi vừa có đủ hai rating vừa không còn sự cố. Làm vậy thay đổi mẫu quan sát và tạo áp lực không cần thiết.

### 10.4. Viết kết luận có thể dùng để ra quyết định

Mẫu kết luận đủ hẹp:

> Trong fixture, hai presentation giữ nguyên reducer và cùng kết quả accepted ở tick 8. A vi phạm các mục tiêu kỹ thuật đã đặt; B không có các issue ấy trong audit mô hình. Dữ liệu self-report hoàn toàn giả lập có năm cặp đầy đủ đều rating B cao hơn, nhưng cũng có ba cặp thiếu và lỗi kỹ thuật. Cần xác minh build và một quy trình đánh giá thật trước khi kết luận về trải nghiệm.

Không viết:

> B được chứng minh công bằng cho mọi người vì thắng ít hơn nhưng được thích hơn.

Cũng không viết:

> Không cần hỏi người chơi vì mọi assertion đều pass.

## 11. Lỗi thường gặp và cách sửa

| Dấu hiệu | Nhầm lẫn thường gặp | Cách xác minh và sửa |
|---|---|---|
| Hai công cụ q/c bằng nhau nên cho là tương đương | Bỏ thời gian, rời rạc và tài nguyên dư | Quét chân trời/ngân sách, thêm lượng hữu ích và ngữ cảnh |
| Tỷ lệ tổng gần 50% che một vị trí yếu | Trung bình gộp thay thế so sánh theo điều kiện | Đổi vị trí/thiết bị trong thiết kế so sánh phù hợp; báo nhóm và tương tác |
| Người chơi nói bấm không nhận | Chỉ xem callback input | Nối dấu vết ý định → xác thực → accepted → view, kiểm miền thời gian |
| Chi phí hiện sau khi trừ | Coi phép tính đúng là đủ | Hiện trước quyết định và kiểm nhãn theo cùng phiên bản luật |
| Rating thấp nên lén cộng điểm | Dùng kết quả để thao túng câu trả lời | Giữ luật đã công bố, sửa nguyên nhân được xác minh, tách hỗ trợ tự chọn |
| B có issues rỗng nên tuyên bố accessible | Audit metadata thay kiểm build và người dùng | Ghi giới hạn, kiểm đường thông tin/điều khiển thực tế theo nhu cầu |
| Hai icon khác màu bị coi là đủ cho mọi nhu cầu | Hai biểu diễn hình ảnh bị gọi là đa giác quan hoàn chỉnh | Thêm đường không thị giác khi cần; không dựa vào màu duy nhất |
| cueAck được hiểu là người đã nhìn | Chứng cứ kỹ thuật biến thành chứng cứ nhận thức | Đặt tên sự kiện đúng, tách quan sát và tự báo cáo |
| Feedback cho cảnh cũ xuất hiện ở cảnh mới | Thiếu version/life token | Ràng buộc callback vào đời view và cảnh; bỏ callback cũ |
| Điểm được cộng hai lần khi UI mở lại | Dùng notice thay dữ liệu xác nhận | HUD chiếu từ snapshot; notice dedup theo danh tính phù hợp |
| Missing rating được thay bằng trung lập | Tự bịa phản hồi | Giữ thiếu, báo n trả lời và cặp không đủ |
| Loại technical/stopped để tăng tỷ lệ | Chọn mẫu sau khi thấy kết quả | Giữ mẫu số dự kiến, tách outcome và giải thích phạm vi |
| Tính trung bình mọi thứ thành một fairness score | Gộp đại lượng không cùng đơn vị và ý nghĩa | Báo vector bằng chứng, định nghĩa từng metric, quyết định có lập luận |
| Đảo AB thành BA rồi cho rằng hết hiệu ứng học | Cân đối thứ tự bị coi là xóa mọi carryover | Dùng nhiệm vụ tương đương, theo dõi first exposure, nêu giới hạn |
| Một nhóm cần remap nên bị gắn nhãn “kém kỹ năng” | Rào cản thao tác bị nhầm với năng lực chiến lược | Kiểm hành động semantic tương đương và hỏi nhu cầu tự nguyện |
| Đồng ý tham gia bị coi là phải trả lời hết | Hoàn tất dataset ưu tiên hơn quyền dừng | Dừng đúng phạm vi, để dữ liệu thiếu có lý do, không ép thử lại |

## 12. Bài thực hành

Các bài dưới đây độc lập với nhau. Chỉ dùng dữ kiện ghi trong từng bài; không đem số nước hoặc kết quả của bài trước cộng vào bài sau. Tất cả dữ liệu và người tham gia đều hư cấu.

### Bài 1 — Một chân trời khác cho hai công cụ

Dùng hai tool của mục 3. Lần này W = 12 và H = 18; chỉ tính lần hoàn tất có tick không lớn hơn 18.

1. Tính lượng tưới, nước đã trả và nước còn của mỗi tool.
2. Một người nói “bình nhỏ luôn tốt hơn vì lần này hơn 2”. Hãy sửa kết luận.
3. Viết hai assertion bằng runTool để giữ kết quả này trong regression.

### Bài 2 — Có đủ thời gian sau một cue không?

Một rule độc lập có run = "garden-ex2", activation = "tray-ex2", open = 20, close = 30, cost = 3, reward = 10, water = 6. Khi chạy hàm, truyền đúng bảy trường này thay vì tự bổ sung trạng thái từ bài khác. Có sự kiện accepted được xác nhận ở tick 24. Dùng minAvailable = 6 và maxFeedbackDelay = 2.

Presentation P có cueAck = 26, costAck = 24, feedbackAck = 27, channels = ["text", "shape"], shownCost = 3 và shownClose = 30.

1. Tính available, feedbackDelay và danh sách issue theo đúng thứ tự hàm.
2. Sửa chỉ cueAck, costAck và feedbackAck thành 22, 22 và 25. Kết quả là gì?
3. issues rỗng có chứng minh người không dùng thị giác nhận được tín hiệu không?

### Bài 3 — Cập nhật một bản ghi kỹ thuật

Dùng một **bản sao dữ liệu giả lập** ROSTER/ROWS. Giả sử có một bản fixture khác: p7-B có outcome success và rating 4 thay cho technical/null. Các dòng khác giữ nguyên. Đây không phải hướng dẫn sửa kết quả nghiên cứu thật.

1. Tính outcome và histogram B.
2. Tính số cặp B cao hơn, hòa, A cao hơn và không đủ.
3. So tỷ lệ success trên số dự kiến với success trên lượt có outcome gameplay.
4. Vì sao không append dòng p7-B mới vào sau dòng cũ?

### Bài 4 — Đừng diễn giải khoảng cách ordinal thành thước đo tuyệt đối

Bốn cặp có rating A lần lượt là 1, 5, 3 và không trả lời. Rating B lần lượt là 2, 4, 3 và 5. Không có dữ kiện kết quả thắng/thua hoặc thiết bị.

1. Đếm số cặp B cao hơn, A cao hơn, hòa và không đủ.
2. Liệu có thể kết luận B công bằng hơn vì tổng rating B cao hơn không?
3. Viết hai câu hỏi mở không dẫn dắt giúp kiểm tra nguyên nhân chênh lệch.

### Bài 5 — Phân loại bug, vấn đề thông tin và dữ liệu thiếu

Ba log độc lập:

- X: cùng command ID/payload accepted hai lần, mỗi lần trừ 3 nước.
- Y: reducer đúng nhưng costAck chưa có; UI khai báo shownCost = 2 trong khi rule cost = 3.
- Z: cueAck thiếu, còn mọi timestamp khác hợp lệ; không có quan sát về pixel hoặc người chơi.

1. Nêu kết luận chắc nhất và ưu tiên sửa/thu bằng chứng cho từng log.
2. Với Z, có nên gán cueAck = 0 để audit tiếp không?
3. Viết hai ca xấu phải bị chương trình từ chối: một ca về command ID mâu thuẫn và một ca feedback trước accepted.

### Bài 6 — Viết một quyết định chưa phát hành vội

Một team có đúng kết quả JSON của chương trình: bất biến mô hình pass; A có bốn issue; B issues rỗng; năm cặp rating đầy đủ đều B cao hơn; ba cặp thiếu; B có một technical và một stopped. Chưa chạy trên engine, chưa có người tham gia thật.

Hãy viết:

1. Một kết luận hai câu không vượt bằng chứng.
2. Bốn bước kế tiếp theo thứ tự, mỗi bước ghi loại bằng chứng muốn có.
3. Một điều kiện khiến nhóm phải sửa ngay, không chờ nhiều rating hơn.
4. Một điều kiện không được dùng để ép người tham gia tiếp tục thử nghiệm.

<details>
<summary>Đáp án gợi ý và cách đối chiếu sáu bài</summary>

**Bài 1.** Bình nhỏ: min(floor(18/4), floor(12/2)) = 4 lần; tưới 8, trả 8, còn 4. Bình theo mẻ: min(floor(18/12), floor(12/6)) = 1 lần; tưới 6, trả 6, còn 6. Dùng eq(runTool(small,12,18).output,8) và eq(runTool(batch,12,18).output,6). Nếu kiểm cả nước thì đối chiếu spent = 8 và 6. Kết luận đúng là bình nhỏ tạo nhiều lượng đã hoàn tất hơn trong ca 18 tick/ngân sách 12 của mô hình. Chưa xét khay nhiều cây, thao tác, khả năng đổi công cụ hoặc cửa sổ khác; không có chữ “luôn”.

**Bài 2.** P có available = 30 − max(20,26) = 4 và feedbackDelay = 27 − 24 = 3. Danh sách đúng thứ tự là SHORT_AVAILABLE_WINDOW, COST_NOT_SHOWN_BEFORE_ACCEPT, SLOW_CONFIRMATION. Không có COLOR_ONLY vì channels có text/shape; cũng không có DISCLOSURE_MISMATCH_OR_MISSING vì các giá trị khai báo trùng rule. Khi sửa ba tick, available = 8, feedbackDelay = 1 và issues = []. Nhưng hai kênh đều thị giác, không có bằng chứng về đường không thị giác; audit này không đủ để chứng nhận. Các mục tiêu 6 và 2 chỉ là mục tiêu kỹ thuật của bài tập.

**Bài 3.** B: success = 5, failure = 2, technical = 0, stopped = 1, missing = 0; enrolled = 8. Histogram [0,0,1,5,1], answered = 7. Các cặp có đủ rating tăng từ 5 lên 6; B_higher = 6, tied = 0, A_higher = 0, unpaired = 2. Tỷ lệ trên dự kiến là 5/8 = 62,5%; trên outcome gameplay là 5/7, khoảng 71,43%. Hai tỷ lệ khác mẫu số và phải được ghi nhãn. Append làm có hai quan sát cùng p7-B và bị reject; fixture thay thế phải có duy nhất một bản ghi cho khóa ấy. Trong nghiên cứu thật, sửa dữ liệu phải có nguồn gốc và quy trình, không sửa technical thành success chỉ để đủ cặp.

**Bài 4.** B cao hơn 1 cặp, A cao hơn 1, hòa 1, không đủ 1. Không gán mức trung lập cho giá trị thiếu. Tổng của thang thứ bậc không tự làm thành bằng chứng công bằng hơn, chưa kể thiếu outcome/ngữ cảnh và cặp cuối. Câu hỏi mở có thể là “Ở khoảnh khắc nào bạn cảm thấy kết quả khó dự đoán?” và “Bạn đã dùng thông tin gì để quyết định hành động đó?”. Không hỏi “Có phải B dễ hiểu hơn không?” như một tiền đề.

**Bài 5.** X vi phạm bất biến có hậu quả resource thật trong mô hình; sửa quyền xác nhận/receipt trước, bổ sung replay regression. Y có cả thiếu bằng chứng báo trước lẫn lời hứa cost sai; sửa binding theo phiên bản rule và kiểm view, không chỉ giảm giá trị để che lỗi. Z chưa có bằng chứng cue; giữ null và CUE_EVIDENCE_MISSING, tìm request/applied/scene/version hoặc đo trên build. Gán 0 sẽ biến dữ liệu không biết thành tín hiệu rất sớm, làm kết luận tốt giả. Ca xấu command: play(RULE,[cmd("x",8),cmd("x",9)]) phải throw. Ca xấu feedback: auditPresentation(RULE,{...B,feedbackAck:7},8,LIMITS) phải throw. Cả hai là kiểm tra thuần dữ liệu, không cần gây lỗi trên một game thật.

**Bài 6.** Kết luận mẫu: “Trong mô hình cùng reducer, B loại các issue kỹ thuật đã định nghĩa ở A mà không thay đầu ra của dấu vết. Chưa có bằng chứng từ build hoặc người thật để khẳng định B làm tăng cảm nhận công bằng.” Bước kế tiếp: giữ regression luật/cửa sổ; kiểm adapter và bản build ở cấu hình hỗ trợ; sửa/tách lỗi kỹ thuật làm invalid trải nghiệm; tiến hành đánh giá tự nguyện có câu hỏi và mẫu số định trước. Trừ nước hai lần hoặc dùng dữ liệu cảnh cũ để ghi điểm là điều kiện sửa ngay. Không lấy mục tiêu đủ cặp, đủ rating cao hay hoàn tất dashboard làm lý do yêu cầu người đã muốn dừng phải tiếp tục.

</details>

## 13. Câu hỏi tự kiểm tra

1. Vì sao cùng q/c và q/d vẫn khác sản lượng ở H = 10?
2. Tại sao cue ở tick 4 không cho B tám tick được tưới?
3. Nếu UI gọi thành công một hàm hiển thị, còn thiếu bằng chứng gì?
4. Một người thất bại nhưng rating cao có phải dữ liệu mâu thuẫn không?
5. Vì sao technical, stopped và missing không nên gộp vào failure?
6. Không có issue ở auditB cho phép khẳng định điều gì và không cho phép khẳng định điều gì?
7. Cân đối AB/BA có xóa mọi hiệu ứng học không?
8. Nếu phải chọn sửa score hay sửa disclosure đầu tiên, cần loại bằng chứng nào?

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. Phải hoàn tất một lần mới có sản lượng; bình theo mẻ có duration 12 nên chưa xong ở 10, còn bình nhỏ xong hai lần. Tỷ số liên tục bỏ mất lượng tử thời gian.
2. Cửa sổ chấp nhận bắt đầu ở tick 6, không phải khi cue bắt đầu. Công thức dùng max(open,cueAck).
3. Cần phân biệt request, adapter áp dụng, hình/âm thực sự ở điều kiện sử dụng và người có thể tiếp nhận/hiểu. Một mốc không thay mốc khác.
4. Không. Kết quả và cảm nhận là hai loại biến; thua vẫn có thể nhất quán, có lý do và có cách thử lại.
5. Chúng mô tả cơ chế không quan sát/không hoàn tất khác nhau. Gộp chúng vừa sai ý nghĩa vừa làm mất mẫu số và có thể tạo thiên lệch.
6. Chỉ rằng những phép kiểm đã viết trên metadata fixture không tìm thấy các issue đó. Không chứng minh dễ tiếp cận, công bằng mọi bối cảnh hoặc đã được người thật đánh giá.
7. Không. Nó quản lý một phần thiết kế thứ tự; cần xét chuyển giao, nhiệm vụ tương đương, dữ liệu thiếu và phân tích phù hợp.
8. Nếu bất biến resource/score sai thì sửa luật/triển khai. Nếu hợp đồng đúng mà lời hứa hoặc thông tin bị sai/thiếu thì sửa đường trình bày và xác minh. Đừng để một rating tự quyết loại sửa.

</details>

## 14. Checklist nghiệm thu

- [ ] Viết rõ mục tiêu và hợp đồng so sánh, gồm đơn vị, ngân sách, chân trời và giả định.
- [ ] Kiểm thời điểm hoàn tất và lượng hữu ích, không chỉ tỷ số dài hạn.
- [ ] Giữ nơi xác nhận resource/score độc lập với hoạt ảnh, âm thanh và toast.
- [ ] Ràng buộc lệnh, receipt và callback vào đúng lượt/lần kích hoạt/đời view.
- [ ] Nêu rõ biên thời gian bao gồm và loại trừ; kiểm chính xác tick mở và tick đóng.
- [ ] Cung cấp chi phí và thông tin cần cho quyết định ở thời điểm phù hợp.
- [ ] Phân biệt lời gọi thể hiện, adapter applied và nhận biết của người chơi.
- [ ] Có thông tin ngoài màu, có đường không thị giác/không âm phù hợp nhu cầu đã hỗ trợ.
- [ ] Báo outcome, mẫu số dự kiến, câu trả lời thiếu và cặp thiếu riêng.
- [ ] Giữ quyền không trả lời/dừng và không suy nhu cầu truy cập từ định kiến về kỹ năng.
- [ ] Kiểm bản build/thiết bị thực trước khi tuyên bố kết quả trình bày hay trải nghiệm.
- [ ] Ghi kết luận đúng phạm vi, lưu regression và thay đổi từng giả thuyết có thể đối chiếu.

## 15. Tài liệu tham khảo

Các liên kết dưới đây được đối chiếu khi biên soạn. Mô hình Vườn Nhỏ, thời điểm 4/6/8/12 tick, dữ liệu tám mã giả lập và các ngưỡng trong code do bài tự xây dựng, không phải số liệu hay tiêu chuẩn phản ứng rút ra từ những nguồn này.

1. [Hunicke, LeBlanc, Zubek — MDA: A Formal Approach to Game Design and Game Research](https://aaai.org/papers/ws04-04-001-mda-a-formal-approach-to-game-design-and-game-research/). Khung phân biệt cơ chế, động thái và trải nghiệm; không phải thang chứng nhận công bằng.
2. [Xbox XAG 103 — Additional cues](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-103-additional-cues). Đối chiếu thông tin quan trọng qua các kênh phù hợp; nhãn/hình dạng không thay đường không thị giác.
3. [Xbox XAG 107 — Input](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-107-input). Đối chiếu phương án điều khiển tương đương, đổi ánh xạ và các yêu cầu giữ/bấm phức tạp.
4. [Xbox XAG 108 — Difficulty options](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-108-difficulty-options). Đối chiếu tùy chọn theo cơ chế và mô tả tôn trọng người chơi; áp dụng theo phạm vi trò chơi.
5. [NIST/SEMATECH — Randomized block designs](https://www.itl.nist.gov/div898/handbook/pri/section3/pri332.htm). Cơ sở cho tổ chức so sánh trong khối; không làm fixture thành thử nghiệm thật hay loại mọi nhiễu.
6. [Node.js — Assert](https://nodejs.org/api/assert.html). API assertion để chạy ví dụ; dùng tài liệu khớp bản Node của môi trường và không suy số assertion thành số trải nghiệm đã kiểm.
