# Bù trễ cho tương tác cần phản hồi nhanh

> **Trọng tâm bài học:** Tạo phản hồi pending ngay khi người chơi xác nhận bảng nhà kính ảo, rồi xét một ngữ cảnh quá khứ còn hạn mà máy chủ đã cấp. **Nguyên tắc cốt lõi:** Điều kiện lịch sử chỉ cho phép cân nhắc thao tác; điểm phải được commit một lần ở hiện tại, trong đúng cảnh, chu kỳ và phiên, còn UI chỉ nhận kết quả theo session/revision.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt phản hồi cục bộ, tick nguồn, tick cấp ngữ cảnh, tick nhận yêu cầu và xác nhận có thẩm quyền.
- Thiết kế cửa sổ lịch sử hữu hạn và tính đúng các trường hợp tuổi bằng W hoặc đến đúng hạn hiệu lực.
- Ràng buộc yêu cầu với ngữ cảnh do máy chủ cấp thay vì thời điểm đánh giá do client tự chọn.
- Kiểm chứng điều kiện lịch sử tách khỏi commit hiện tại, cộng điểm một lần và trả retry ổn định trong đúng phiên.
- Xử lý phản hồi ngược thứ tự bằng session/revision và kiểm tra đổi cảnh, đổi chu kỳ, giới hạn bộ nhớ.
- Báo cáo đúng phần logic đã kiểm tra và phần mạng, renderer, thiết bị, khả năng tiếp cận chưa được chứng minh.

## 1. Bối cảnh và phạm vi bài học

Trong một trò chơi nhiều người, cảm giác “bấm là có phản hồi” và quyết định “thao tác đã được chấp nhận” là hai việc khác nhau. Nếu chờ máy chủ trả lời rồi mới đổi hình ảnh, giao diện có thể nặng nề. Nếu coi mọi hiệu ứng tức thời là kết quả cuối cùng, điểm và trạng thái chung có thể mâu thuẫn.

Bài này xây dựng một nguyên mẫu **nhà kính ảo hợp tác**. Người chơi xác nhận một bảng chăm sóc cây đang sáng; mỗi chu kỳ của bảng chỉ cộng một điểm cho người được máy chủ chấp nhận trước. Ví dụ chỉ có nút bấm, trạng thái đèn, tick, phiên và điểm. Không có dữ liệu vị trí người thật, kết nối mạng thật hay điều khiển thiết bị.

**Kiến thức cần có:** hàm, object, Map, class JavaScript; vòng lặp cập nhật cố định; máy chủ có thẩm quyền; snapshot; ý nghĩa cơ bản của nội suy và xác nhận thao tác. Bài vẫn giải thích những khái niệm cần dùng, không yêu cầu đọc một bài khác mới chạy được mã.

Mã dùng JavaScript hiện đại với private fields và `structuredClone`. Chạy bằng Node.js có hỗ trợ các tính năng này; có thể dùng Node.js 22 trở lên. Không cài thư viện, không mở socket, không gọi dịch vụ và không ghi dữ liệu ra ngoài bộ nhớ. Tên lớp không phải API của Unity hoặc một engine cụ thể.

## 2. Bù trễ giải quyết việc gì, không giải quyết việc gì?

### 2.1. Một tình huống nhỏ nhưng đủ khó

Ở tick 100, bảng `fern` đang sáng. An nhận một biểu diễn chậm hơn hiện tại của nhà kính và bấm xác nhận. Yêu cầu được xử lý khi bảng đã tắt ở tick 104. Nếu chỉ nhìn trạng thái tick 104, hệ thống có thể từ chối một thao tác phù hợp với ngữ cảnh đã cấp cho An. Nếu luôn nhận mọi thao tác dựa trên một trạng thái cũ bất kỳ, trò chơi lại không có điểm dừng rõ ràng.

**Bù trễ** trong bài là chính sách cho phép máy chủ xét một phần điều kiện theo snapshot quá khứ còn trong cửa sổ được chấp nhận. Nó không làm đường truyền nhanh hơn, không xóa hàng đợi và không đảm bảo mọi người nhận cùng một kết quả.

Quy tắc thiết kế của nhà kính là:

> Nếu ngữ cảnh hợp lệ, bảng từng sáng ở tick nguồn và chu kỳ hiện tại chưa có ai được cộng điểm, máy chủ có thể xác nhận thao tác dù đèn hiện tại đã tắt.

Đây là một lựa chọn luật chơi có chủ đích. Một trò chơi khác có thể quy định bảng tắt là đóng hoàn toàn, kể cả ngữ cảnh cũ. Không có kỹ thuật nào thay bạn quyết định luật đó.

### 2.2. Ba lớp phản hồi

| Lớp | Có thể diễn ra khi nào? | Có được cộng điểm thật không? | Ví dụ trong nhà kính |
|---|---|---:|---|
| Phản hồi đầu vào | Ngay khi nhận thao tác tại client | Không | Nút lõm xuống, dòng “Đang chờ xác nhận” |
| Dự đoán/anticipation về trình bày | Trước khi nhận kết quả máy chủ | Không tự mình quyết định | Viền bảng đổi sang trạng thái chờ |
| Xác nhận có thẩm quyền | Sau kiểm tra và commit phía máy chủ | Có, đúng một lần theo luật | Điểm chính thức tăng từ 2 lên 3 |

Unity phân biệt giá trị trực quan dự kiến với giá trị có thẩm quyền trong tài liệu **Client anticipation**. Đó là cơ sở để hiểu vì sao phản hồi nhanh không đồng nghĩa với quyền tự ghi kết quả. Mô hình ticket/lịch sử của bài là thiết kế giảng dạy riêng, không phải bản cài đặt tính năng đó. [Unity Netcode for GameObjects 2.7: Client anticipation](https://docs.unity3d.com/Packages/com.unity.netcode.gameobjects@2.7/manual/advanced-topics/client-anticipation.html)

Đừng dùng cùng một âm báo “đã hoàn tất” cho cả pending và confirmed. Nếu kết quả sau đó bị từ chối, người chơi sẽ cảm thấy trò chơi thu hồi một phần thưởng đã hứa. Phản hồi tức thời nên xác nhận **đã nhận thao tác**, không khẳng định **đã hoàn thành hành động**.

### 2.3. So sánh những kỹ thuật dễ nhầm

| Kỹ thuật | Câu hỏi chính | Có thay luật xác nhận không? |
|---|---|---|
| Nội suy hiển thị | Trình bày chuyển tiếp giữa các trạng thái đã biết thế nào? | Không tự thay |
| Dự đoán cục bộ | Trước phản hồi, hiển thị điều gì có khả năng xảy ra? | Không tự thay |
| Bù trễ có giới hạn | Nên xét điều kiện theo ngữ cảnh quá khứ nào còn hợp lệ? | Có, theo chính sách rõ ràng |
| Đối chiếu kết quả | Khi kết quả chính thức khác dự kiến thì sửa giao diện thế nào? | Thực hiện quyết định đã có |
| Retry có định danh | Nếu hỏi lại cùng một thao tác, trả lời thế nào? | Không được biến thành lần cộng điểm mới |

Nhà kính dùng phản hồi pending ngay, xét đèn ở một snapshot cũ và ghi điểm ở hiện tại. Nó không chạy lại toàn bộ mô phỏng thế giới từ một thời điểm quá khứ.

## 3. Bốn mốc thời gian và một cửa sổ hữu hạn

### 3.1. Dùng tick có ý nghĩa, không chỉ một con số thời gian

Ký hiệu:

| Ký hiệu | Ý nghĩa | Nguồn quyết định |
|---|---|---|
| `s` | Tick nguồn của snapshot gắn với ngữ cảnh hiển thị | Máy chủ/lịch phân phối snapshot |
| `i` | Tick máy chủ cấp ngữ cảnh | Máy chủ |
| `n` | Tick máy chủ xử lý yêu cầu | Máy chủ |
| `e = i + L` | Tick hết hiệu lực của ngữ cảnh | Máy chủ |
| `W` | Tuổi lịch sử lớn nhất cho phép, tính bằng tick | Luật/cấu hình |
| `L` | Thời hạn sống của ngữ cảnh kể từ lúc cấp | Luật/cấu hình |

Trong mô hình:

```text
0 <= s <= i <= n
0 <= n - s <= W
i <= n < e
e = i + L
```

Điều kiện lịch sử có đầu phải **đóng**: tuổi bằng `W` còn được xét. Thời hạn ngữ cảnh có đầu phải **mở**: đến đúng `e` là hết hiệu lực. Hai phép kiểm tra có mục đích khác nhau, không gộp thành một con số “timeout”.

Tick là đơn vị mô phỏng, không tự là mili giây. Nếu tốc độ cố định là `f = 20 tick/giây`, mỗi tick mô phỏng tương ứng 50 ms. Tuổi bốn tick là 200 ms **theo mô hình đó**. Khi máy chủ bị quá tải, bốn tick mô phỏng có thể mất nhiều hơn 200 ms thời gian thực; cần đo thời gian thực riêng.

Tài liệu Unity mô tả network tick ở tốc độ cố định và phân biệt các giá trị thời gian mạng. Bài dùng tick nguyên tự tăng để làm rõ ranh giới, không giả định network tick luôn trùng một khung hình hiển thị. [Unity: NetworkTime and ticks](https://docs.unity3d.com/Packages/com.unity.netcode.gameobjects@2.7/manual/advanced-topics/networktime-ticks.html)

### 3.2. Ví dụ biên có thể tính tay

Giả sử `s = 100`, `i = 102`, `W = 4`, `L = 6`, nên `e = 108`.

| Tick xử lý `n` | Tuổi `n - s` | Hạn `n < 108` | Kết luận riêng về thời gian |
|---:|---:|---:|---|
| 102 | 2 | Đạt | Còn trong hai giới hạn |
| 104 | 4 | Đạt | Biên lịch sử được chấp nhận |
| 105 | 5 | Đạt | Quá cũ, không được xét |
| 108 | 8 | Không đạt | Hết hạn, đồng thời quá cũ |

Đổi sang `W = 10`, giữ `L = 6`: tại 108, tuổi tám tick chưa vượt `W` nhưng ngữ cảnh vẫn hết hạn. Việc giữ snapshot lâu hơn không có nghĩa mọi ngữ cảnh còn sống lâu tương ứng.

### 3.3. Thời gian tạo thao tác không phải thời gian nguồn đang nhìn

Một giao diện có thể:

1. Nhận snapshot nguồn tick 100.
2. Dùng bộ đệm hiển thị nên vẫn đang trình bày trạng thái nguồn 100 khi máy chủ đã ở tick 102.
3. Nhận thao tác tại một thời điểm cục bộ khác.
4. Gửi yêu cầu được xử lý ở tick 104.

Lấy tick lúc tạo thao tác rồi trừ một nửa RTT không tự khôi phục được snapshot đã được trình bày. Đường đi hai chiều có thể khác nhau; bộ đệm và lịch khung hình cũng góp phần vào độ lệch. Thêm thời gian nội suy một lần trong mapping rồi trừ lần nữa sẽ tính hai lần cùng một độ trễ.

Mô hình bài **không ước lượng phép biến đổi giữa đồng hồ client và server**. Client chỉ tham chiếu một ngữ cảnh đã được máy chủ gắn tick nguồn. Do đó các phép trừ thời gian đều ở cùng miền tick có thẩm quyền.

Với một engine thực, cần ghi rõ trạng thái hiển thị được lấy từ tick nào, hoặc cặp tick nào cùng hệ số nội suy. Đối với thuộc tính rời rạc như `lit`, phải chọn quy tắc lấy mẫu rời rạc; không nội suy boolean thành “sáng 0,4” rồi coi đó là quyền cộng điểm.

### 3.4. Dấu thời gian và bằng chứng có giới hạn

- Có timestamp không có nghĩa hai máy đã đồng bộ đồng hồ.
- Một đồng hồ cục bộ tăng đều chỉ giúp đo khoảng thời gian trong miền của nó, không tạo ra tick chung với máy chủ.
- Máy chủ đã phát ngữ cảnh không chứng minh ngữ cảnh đã đến client.
- Client đã báo hiển thị không chứng minh người chơi đã nhìn thấy hoặc hiểu nội dung.
- Một kết quả `CONFIRMED` chỉ chứng minh đường kiểm tra của mô hình đã chấp nhận, không chứng minh tác vụ vật lý ngoài đời đã hoàn thành.

Đối với đo khoảng thời gian trên web, tài liệu High Resolution Time giải thích khác biệt giữa thời gian lịch có thể bị điều chỉnh và đồng hồ đơn điệu. Điều đó vẫn không thay thế đồng bộ thời gian giữa hai máy. [W3C High Resolution Time, bản thảo đang phát triển](https://www.w3.org/TR/hr-time-3/)

## 4. Định nghĩa luật trước khi viết bộ nhớ lịch sử

### 4.1. Những điều kiện phải được nhìn ở quá khứ

Snapshot của nhà kính chỉ chứa:

- Số thế hệ cảnh `scene`.
- Bảng `fern`, số chu kỳ `cycle`, cờ `lit`.
- Hai người chơi ảo An và Binh, số phiên `session`, cờ kết nối.

Điều kiện lịch sử: bảng sáng và phiên người chơi tồn tại, đang kết nối ở tick nguồn. Ticket còn phải trỏ về cùng cảnh, chu kỳ và phiên hiện tại. Không lưu toàn bộ ảnh, âm thanh hoặc dữ liệu riêng tư của người chơi.

### 4.2. Những điều kiện phải được nhìn ở hiện tại

Ngay cả khi ngữ cảnh quá khứ hợp lệ, máy chủ vẫn phải xét:

- Phiên hiện tại còn hoạt động không?
- Cảnh và chu kỳ đã thay chưa?
- Chu kỳ này đã có người được cộng điểm chưa?
- Yêu cầu đã được xử lý chưa?
- Bộ nhớ receipt có chỗ để lưu kết quả không?
- Bộ đếm số nguyên còn nằm trong miền an toàn không?

Điểm là tác dụng có thẩm quyền ở hiện tại. Không đưa điểm về giá trị snapshot cũ, không khôi phục toàn bộ thế giới và không viết đè các thay đổi hợp lệ đã xảy ra sau tick nguồn.

### 4.3. Các bất biến cần giữ

1. **Máy chủ chọn ngữ cảnh:** yêu cầu không chứa tick đánh giá tự do.
2. **Lịch sử hữu hạn:** tối đa `W + 1` snapshot liên tiếp, gồm hiện tại.
3. **Không xuyên thế hệ:** ticket không dùng qua scene, cycle hoặc session mới.
4. **Một điểm mỗi chu kỳ:** sau commit đầu tiên, yêu cầu khác không thể cộng thêm trong cùng chu kỳ.
5. **Retry ổn định:** cùng phiên, cùng request ID, cùng nội dung trả cùng quyết định đã ghi.
6. **Không đổi ý nghĩa ID:** cùng request ID nhưng khác nội dung bị báo xung đột.
7. **Không âm thầm xóa receipt để thực thi lại:** hết sức chứa thì từ chối yêu cầu mới.
8. **Không rò tham chiếu:** sửa bản sao trả ra không sửa được lịch sử hoặc điểm bên trong.
9. **Điểm không lùi vì kết quả đến muộn:** client xét revision trước khi áp dụng giá trị.
10. **Chỉ hứa trong phạm vi đã mô hình hóa:** “một lần” không phải cam kết qua restart, mất lưu trữ hoặc nhiều máy chủ.

Số thế hệ không phải nhãn trang trí. Nếu tạo bảng mới vẫn dùng tên `fern` nhưng không tăng `cycle`, một ticket cũ có thể bị hiểu nhầm là dành cho lượt mới. Cặp `id + generation` phân biệt đối tượng cùng tên qua các vòng đời.

### 4.4. Thứ tự giải quyết tranh chấp là luật chơi

Nếu An và Binh có ticket cùng hợp lệ, mô hình chọn người có yêu cầu được xử lý trước trong hàng đợi có thẩm quyền. Nó **không chứng minh người đó bấm trước ngoài đời**. Đổi thứ tự hai lời gọi có thể đổi người nhận điểm; tổng điểm vẫn chỉ tăng một.

Trong sản phẩm, lịch xử lý phải định nghĩa cách xếp các yêu cầu trong cùng tick, chẳng hạn thứ tự đã được máy chủ ghi nhận. Không dựa vào thứ tự duyệt một container chưa có hợp đồng. Nếu trải nghiệm hợp tác không cần tranh phần thưởng, lựa chọn tốt hơn có thể là chia điểm cho nhóm hoặc cho từng người quyền xác nhận riêng. Thay luật đơn giản đôi khi có ích hơn kéo dài cửa sổ bù trễ.

## 5. Ngữ cảnh hiển thị do máy chủ cấp

### 5.1. Một view ticket chứa gì?

```text
id, actor, session, scene, cycle,
sourceTick, issued, expires
```

Ticket ràng buộc yêu cầu với một snapshot đã biết. Trong mã, `issueView` là hàm **phía máy chủ**; tham số `sourceTick` phục vụ lịch phân phối snapshot và bộ kiểm tra. Client không gọi hàm này để chọn quá khứ theo ý mình. Client chỉ dùng ID của ticket mà nó được cấp cùng biểu diễn bảng.

Mặc dù gọi là ticket, `v1`, `v2` chỉ là định danh trong một Map của ví dụ. Đây **không phải chữ ký, xác thực người dùng hay cơ chế bảo vệ mạng**. `actorId` được truyền từ ngữ cảnh có thẩm quyền của fixture, không được lấy nguyên một trường “tôi là An” trong yêu cầu để quyết định quyền.

### 5.2. Yêu cầu nhỏ, quyết định lớn

Yêu cầu duy nhất là:

```json
{
  "requestId": "r1",
  "viewId": "v1",
  "panelId": "fern"
}
```

Không có `scoreToAdd`, `approved`, `sourceTick` hay thời gian lùi do client tự khai. Việc xác định bảng, người sở hữu, tuổi lịch sử và quyền cộng điểm diễn ra ở máy chủ.

Bài không dùng ticket như bằng chứng rằng người chơi thực sự đã thấy bảng ở một khung hình cụ thể. Ticket chỉ cho biết: “đây là ngữ cảnh nguồn mà máy chủ sẵn sàng dùng theo luật trong một khoảng hữu hạn”. Muốn nghiên cứu trình bày thực tế phải thêm quan sát của renderer và vẫn giữ giới hạn suy luận về nhận thức người dùng.

### 5.3. Khi không biết chắc nguồn thì đừng đoán để nhận

Nếu renderer đã pha giữa hai snapshot nhưng yêu cầu chỉ giữ một ID không đại diện cho quy tắc rời rạc đã thống nhất, dữ liệu đang thiếu. Cách xử lý hợp lý là làm mới ngữ cảnh, để trạng thái pending hoặc từ chối có giải thích. Không ép mọi nguồn quá cũ về biên gần nhất rồi mặc định thành hợp lệ.

Với bảng rời rạc, có thể giữ nhãn nguồn cùng trạng thái đèn đã chọn cho hiển thị. Khi nguồn hiển thị chuyển, cập nhật cả nhãn và dữ liệu trong một bước. Không hiển thị đèn từ tick A nhưng gửi nhãn tick B.

## 6. Cửa sổ lịch sử và ngân sách tài nguyên

### 6.1. Vì sao cần cả tuổi và sức chứa?

Giữ tối đa bốn tick quá khứ ở hiện tại có nghĩa cần năm snapshot: `[n-4, n-3, n-2, n-1, n]`. Lỗi cấp `W` ô thay vì `W+1` thường làm rơi đúng biên định chấp nhận.

Mô hình lưu snapshot sau mỗi lần `step`. Tick tăng đúng một, snapshot là object đã đóng băng, thao tác sửa state luôn bắt đầu từ một bản sao mới. Không đưa cùng một object đang bị sửa vào nhiều tick.

Nếu sản phẩm có lịch sử thiếu tick, không tìm thấy snapshot phải thành nhánh không đủ dữ kiện. Đừng dùng snapshot gần nhất mà không có chính sách được công bố. Với biến rời rạc, một mẫu “gần” có thể nằm ở phía kia của chuyển trạng thái đèn.

### 6.2. Bốn giới hạn độc lập

| Tài nguyên | Giới hạn trong mã | Khi chạm giới hạn |
|---|---|---|
| Lịch sử trạng thái | `rewind + 1`, tối đa 121 snapshot | Loại tick già hơn cửa sổ |
| View đang sống | `maxViews`, tối đa 64 | Không cấp thêm; chờ hết hạn/làm mới |
| Receipt mỗi người/phiên | `maxReceipts`, tối đa 128 | Trả `CAPACITY` cho yêu cầu mới |
| Miền tick/điểm/revision | Số nguyên an toàn JavaScript | Dừng thao tác không thể biểu diễn chính xác |

Lớp chỉ có hai người và một bảng cố định nên số entry theo người không tăng vô hạn. Receipt bị thay bằng bucket rỗng khi session của người đó tăng. Bộ nhớ người thắng chỉ là một giá trị cho chu kỳ hiện tại, không phải một Map chứa mọi chu kỳ đã qua. Mô hình không giữ lịch sử vô hạn của mọi lần cấp ticket.

Với cấu hình mặc định, có tối đa 5 snapshot, 16 view và 64 receipt cho hai người. Đây là đếm **entry logic**, không phải phép đo byte thực tế của bộ máy JavaScript. Mỗi entry còn có overhead, chuỗi, Map và bản sao; phải đo trên môi trường chạy trước khi suy ra ngân sách RAM.

### 6.3. Độ phức tạp và chọn cấu trúc

Để dễ đọc, ví dụ dùng Map và quét các entry cũ. Một lần `step` có chi phí phụ thuộc số snapshot và view còn giữ, cộng chi phí sao chép state. Các giới hạn nhỏ khiến mức công việc được chặn trên. Đừng gọi nó là “O(1) tuyệt đối” chỉ vì gọi Map.

Một bản tối ưu có thể dùng ring buffer gắn nhãn tick để tránh quét và cấp phát. Nhãn vẫn cần được so sánh khi đọc ô; phép chia dư chỉ chọn ô chứ không chứng minh nội dung trong ô thuộc tick yêu cầu. Tối ưu không được làm mất các bất biến về tuổi, thế hệ và tính bất biến của snapshot.

## 7. Luồng xử lý thống nhất

```mermaid
flowchart TD
    A[Client nhận ngữ cảnh bảng] --> B[Thao tác và hiển thị pending]
    B --> C[Máy chủ nhận request ID và view ID]
    C --> D{Phiên và định dạng hợp lệ?}
    D -- Không --> X[Đồng bộ lại hoặc báo lỗi]
    D -- Có --> E{Đã có receipt?}
    E -- Cùng nội dung --> R[Trả quyết định đã ghi]
    E -- Khác nội dung --> I[Báo xung đột ID]
    E -- Chưa --> F{Còn sức chứa receipt?}
    F -- Không --> X
    F -- Có --> G{View và lịch sử còn hợp lệ?}
    G -- Không --> H[Ghi quyết định không xác nhận]
    G -- Có --> J{Đèn sáng ở tick nguồn?}
    J -- Không --> H
    J -- Có --> K{Chu kỳ hiện tại chưa có điểm?}
    K -- Không --> H
    K -- Có --> L[Commit điểm và revision hiện tại]
    L --> M[Ghi receipt]
    H --> N[Client đối chiếu kết quả]
    M --> N
    R --> N
    N --> O[Cập nhật UI theo session và revision]
```

Lời mô tả thay thế: máy chủ kiểm tra phiên và cấu trúc trước, tra receipt trước khi kiểm tra view còn hạn, rồi mới xét lịch sử và điều kiện hiện tại. Thành công hay thất bại hợp lệ đều được nhớ để lần hỏi lại không đổi nghĩa. Client không áp dụng lại điểm chỉ vì nhận lại một receipt.

Sơ đồ diễn đạt luồng logic; kiểm tra mã JavaScript không đồng nghĩa đã kiểm tra khả năng render Mermaid trong mọi trình đọc.

## 8. Sản phẩm mẫu: nguyên mẫu JavaScript hoàn chỉnh

### 8.1. Cách chạy và hợp đồng của lớp

**Đầu vào của sản phẩm:** hai người chơi ảo An/Binh, bảng fern ở scene 1/cycle 1 sáng tại tick 0; mặc định W = 4, lease = 6, một điểm tối đa mỗi lượt. Máy chủ cấp view nguồn 0, sau đó tắt đèn ở tick 1 và tiếp nhận yêu cầu. **Đầu ra:** một quyết định có request ID, session, tick nhận, điểm và revision; điểm chỉ đổi khi CONFIRMED lần đầu. Vết chạy ở mục 8.4 và kịch bản ở mục 8.5 là tiêu chí đối chiếu đầu-cuối, không phải dự báo độ trễ ngoài đời.

Chép khối mã sau, rồi nối bộ kiểm tra ở mục 9 vào cùng một tệp `greenhouse.cjs`; chạy:

```bash
node greenhouse.cjs
```

Đuôi `.cjs` giúp ví dụ dùng `require("node:assert/strict")` rõ ràng. Không cần tạo server, tài khoản hoặc dữ liệu ngoài. Bạn cũng có thể đưa toàn bộ nội dung vào stdin của Node.

Các API `step`, `issueView`, `inspect` là công cụ của mô phỏng có thẩm quyền và bài kiểm tra, không phải API công khai dành cho client. `confirm` nhận người chơi từ ngữ cảnh phiên của fixture và một yêu cầu chỉ chứa ba trường. Dữ liệu đầu vào của bài là object JSON thuần trong bộ nhớ; không mô hình hóa parser, plugin hoặc object có getter tùy ý.

```javascript
"use strict";
const copy = value => structuredClone(value);
const int = (n, min, max) =>
  Number.isSafeInteger(n) && n >= min && n <= max;

function freezeState(value) {
  Object.freeze(value.panel);
  for (const actor of Object.values(value.actors)) Object.freeze(actor);
  Object.freeze(value.actors);
  return Object.freeze(value);
}

class Greenhouse {
  #now = 0;
  #state;
  #history = new Map();
  #views = new Map();
  #receipts = new Map();
  #scores = { An: 0, Binh: 0 };
  #winner = null;
  #revision = 0;
  #nextView = 1;
  #W; #lease; #maxViews; #maxReceipts;

  constructor({ rewind = 4, lease = 6, maxViews = 16,
                maxReceipts = 32 } = {}) {
    if (!int(rewind, 0, 120) || !int(lease, 1, 240) ||
        !int(maxViews, 1, 64) || !int(maxReceipts, 1, 128)) {
      throw new RangeError("Invalid bounded configuration");
    }
    this.#W = rewind;
    this.#lease = lease;
    this.#maxViews = maxViews;
    this.#maxReceipts = maxReceipts;
    this.#state = freezeState({
      scene: 1,
      panel: { id: "fern", cycle: 1, lit: true },
      actors: {
        An: { session: 1, connected: true },
        Binh: { session: 1, connected: true }
      }
    });
    for (const id of ["An", "Binh"]) {
      this.#receipts.set(id, { session: 1, entries: new Map() });
    }
    this.#capture();
  }

  get tick() { return this.#now; }
  get scoreRevision() { return this.#revision; }
  score(actor) {
    return Object.hasOwn(this.#scores, actor) ? this.#scores[actor] : null;
  }
  inspect() {
    return {
      tick: this.#now,
      state: copy(this.#state),
      historyTicks: [...this.#history.keys()],
      viewCount: this.#views.size,
      receiptCounts: Object.fromEntries(
        [...this.#receipts].map(([id, r]) => [id, r.entries.size])
      ),
      scores: copy(this.#scores),
      winner: this.#winner,
      scoreRevision: this.#revision
    };
  }

  #capture() {
    this.#history.set(this.#now, this.#state);
    const oldest = this.#now - this.#W;
    for (const tick of this.#history.keys()) {
      if (tick < oldest) this.#history.delete(tick);
    }
  }

  #pruneViews() {
    for (const [id, view] of this.#views) {
      const actor = this.#state.actors[view.actor];
      if (this.#now >= view.expires ||
          this.#now - view.sourceTick > this.#W ||
          actor.session !== view.session || !actor.connected ||
          this.#state.scene !== view.scene ||
          this.#state.panel.cycle !== view.cycle) {
        this.#views.delete(id);
      }
    }
  }

  // Chỉ lịch mô phỏng phía máy chủ gọi step và chọn sourceTick.
  step(change = () => {}) {
    if (!int(this.#now + this.#lease + 1, 0, Number.MAX_SAFE_INTEGER)) {
      throw new RangeError("Tick range exhausted");
    }
    const next = copy(this.#state);
    change(next);
    const prev = this.#state;
    if (!int(next.scene, prev.scene, Number.MAX_SAFE_INTEGER) ||
        next.panel.id !== "fern" ||
        !int(next.panel.cycle, prev.panel.cycle, Number.MAX_SAFE_INTEGER) ||
        typeof next.panel.lit !== "boolean" ||
        Object.keys(next.actors).sort().join(",") !== "An,Binh") {
      throw new TypeError("Invalid authoritative state");
    }
    for (const id of ["An", "Binh"]) {
      const actor = next.actors[id];
      const before = prev.actors[id];
      if (!int(actor.session, before.session, Number.MAX_SAFE_INTEGER) ||
          typeof actor.connected !== "boolean" ||
          (!before.connected && actor.connected &&
           actor.session === before.session)) {
        throw new TypeError("Reconnection needs a new session");
      }
    }
    if (next.scene !== prev.scene ||
        next.panel.cycle !== prev.panel.cycle) this.#winner = null;
    for (const id of ["An", "Binh"]) {
      if (next.actors[id].session !== prev.actors[id].session) {
        this.#receipts.set(id, {
          session: next.actors[id].session, entries: new Map()
        });
      }
    }
    this.#state = freezeState(next);
    this.#now += 1;
    this.#capture();
    this.#pruneViews();
  }

  issueView(actorId, sourceTick = this.#now) {
    this.#pruneViews();
    const nowActor = this.#state.actors[actorId];
    const old = this.#history.get(sourceTick);
    if (!nowActor?.connected || !old ||
        !int(sourceTick, Math.max(0, this.#now - this.#W), this.#now) ||
        old.scene !== this.#state.scene ||
        old.panel.cycle !== this.#state.panel.cycle ||
        old.actors[actorId].session !== nowActor.session ||
        !old.actors[actorId].connected) {
      throw new RangeError("No eligible source context");
    }
    if (this.#views.size >= this.#maxViews) {
      throw new RangeError("View capacity reached");
    }
    if (!int(this.#nextView, 1, Number.MAX_SAFE_INTEGER - 1)) {
      throw new RangeError("View sequence exhausted");
    }
    const view = Object.freeze({
      id: "v" + this.#nextView++,
      actor: actorId,
      session: nowActor.session,
      scene: old.scene,
      cycle: old.panel.cycle,
      sourceTick,
      issued: this.#now,
      expires: this.#now + this.#lease
    });
    this.#views.set(view.id, view);
    return copy(view);
  }

  confirm(actorId, request) {
    const actor = this.#state.actors[actorId];
    const base = () => ({
      session: actor?.session ?? null,
      receiveTick: this.#now,
      score: this.score(actorId),
      scoreRevision: this.#revision
    });
    if (!actor?.connected) return { ...base(), code: "SESSION" };
    const fields = ["panelId", "requestId", "viewId"];
    const valid = request && typeof request === "object" &&
      !Array.isArray(request) &&
      Object.keys(request).sort().join(",") === fields.join(",") &&
      fields.every(key => typeof request[key] === "string" &&
        /^[A-Za-z0-9_-]{1,48}$/.test(request[key]));
    if (!valid) return { ...base(), code: "FORMAT" };

    const bucket = this.#receipts.get(actorId);
    const fingerprint = JSON.stringify([request.viewId, request.panelId]);
    const previous = bucket.entries.get(request.requestId);
    if (previous) {
      return previous.fingerprint === fingerprint
        ? { ...copy(previous.result), duplicate: true }
        : { ...base(), requestId: request.requestId, code: "ID_CONFLICT" };
    }
    // Không bỏ receipt cũ để nhường chỗ rồi có thể thực thi lại.
    if (bucket.entries.size >= this.#maxReceipts) {
      return { ...base(), requestId: request.requestId, code: "CAPACITY" };
    }
    const finish = (code, extra = {}) => {
      const result = {
        ...base(), requestId: request.requestId,
        code, duplicate: false, ...extra
      };
      bucket.entries.set(request.requestId, {
        fingerprint, result: copy(result)
      });
      return result;
    };
    const view = this.#views.get(request.viewId);
    if (!view || this.#now >= view.expires ||
        this.#now - view.sourceTick > this.#W) {
      return finish("VIEW_UNAVAILABLE");
    }
    if (view.actor !== actorId || view.session !== actor.session ||
        view.scene !== this.#state.scene ||
        view.cycle !== this.#state.panel.cycle) {
      return finish("VIEW_CONTEXT");
    }
    const old = this.#history.get(view.sourceTick);
    if (!old) return finish("HISTORY_UNAVAILABLE");
    if (request.panelId !== old.panel.id || !old.panel.lit ||
        !old.actors[actorId].connected ||
        old.actors[actorId].session !== view.session) {
      return finish("NOT_ELIGIBLE", { sourceTick: view.sourceTick });
    }
    if (this.#winner !== null) {
      return finish("CURRENT_CONFLICT", { sourceTick: view.sourceTick });
    }
    if (this.#scores[actorId] >= Number.MAX_SAFE_INTEGER ||
        this.#revision >= Number.MAX_SAFE_INTEGER) {
      return finish("SCORE_LIMIT");
    }
    // Một đoạn đồng bộ duy nhất: kiểm tra rồi commit, không await ở giữa.
    this.#winner = actorId;
    this.#scores[actorId] += 1;
    this.#revision += 1;
    return finish("CONFIRMED", { sourceTick: view.sourceTick });
  }
}

const command = (view, requestId = "r1") => ({
  requestId, viewId: view.id, panelId: "fern"
});
```

### 8.2. Đọc mã theo trách nhiệm, không theo thứ tự dòng

**Lưu lịch sử.** `#capture` giữ trạng thái tại tick hiện tại và loại các tick nhỏ hơn `n - W`. State được đóng băng theo các lớp object đang dùng. `step` tạo bản sao rồi mới thay đổi nên snapshot cũ không trỏ vào một panel tiếp tục bị sửa.

**Chuyển vòng đời.** Tăng `scene` hoặc `cycle` mở một lượt bảng mới và xóa người thắng hiện tại. Tăng `session` của một người thay bucket receipt của người đó; view cũ bị loại. Sau ngắt kết nối, kết nối lại phải tăng session, không chỉ đổi `connected` về `true`.

**Cấp ngữ cảnh.** `issueView` chỉ cấp khi tick nguồn có snapshot, nằm trong cửa sổ, cùng cảnh/chu kỳ và cùng phiên. Nó có thể cấp snapshot cũ để mô phỏng một nguồn hiển thị có độ trễ. Đây là quyết định của bộ lịch máy chủ, không phải quyền tự chọn tick từ yêu cầu.

**Đánh giá.** `confirm` không đọc timestamp client. Nó tra ticket, đọc snapshot đúng tick và xét cờ sáng ở đó. Đèn hiện tại có thể đã tắt, nhưng ngữ cảnh cũ không được đi xuyên chu kỳ hoặc cảnh mới.

**Commit.** `#winner`, điểm và revision chỉ thay đổi sau khi mọi điều kiện đạt. Kiểm tra và ghi diễn ra trong cùng đoạn mã đồng bộ không có `await`. Điều này đủ cho một tiến trình giả lập đơn luồng; nếu chuyển sang nhiều worker hoặc cơ sở dữ liệu, cần giao dịch/đồng bộ thích hợp. Bài không cung cấp cơ chế đó.

**Hỏi lại.** Receipt được tra trước view nên cùng một yêu cầu đã xác nhận vẫn trả kết quả cũ sau khi ticket hết hạn, miễn vẫn ở cùng phiên đang hoạt động và receipt còn thuộc phiên đó. Đây không phải lần đánh giá lịch sử mới.

### 8.3. Bảng mã kết quả

| Mã | Ý nghĩa trong mô hình | Cách hiểu cho giao diện |
|---|---|---|
| `CONFIRMED` | Điểm đã được commit hoặc đây là receipt của commit đó | Hiển thị xác nhận; chỉ cập nhật số điểm theo revision |
| `NOT_ELIGIBLE` | Bảng không sáng/không phù hợp ở tick nguồn | Không cộng điểm; làm mới ngữ cảnh |
| `CURRENT_CONFLICT` | Lượt hiện tại đã có người thắng | Không cộng lần hai, dù lịch sử hợp lệ |
| `VIEW_UNAVAILABLE` | Không còn view phù hợp để tra, quá tuổi hoặc hết hạn | Không kết luận người dùng bấm sai; đề nghị làm mới |
| `VIEW_CONTEXT` | View không thuộc người/phiên/ngữ cảnh hiện tại | Không xác nhận |
| `HISTORY_UNAVAILABLE` | Không còn snapshot cần để quyết định | Không đoán nội dung quá khứ |
| `ID_CONFLICT` | Cùng request ID nhưng nội dung khác | Lỗi vòng đời yêu cầu; không tự đổi payload của retry |
| `CAPACITY` | Không còn chỗ nhớ kết quả yêu cầu mới | Không thực thi; làm mới phiên theo luồng ứng dụng |
| `SESSION` | Không có phiên hoạt động phù hợp | Đồng bộ lại phiên |
| `FORMAT` | Yêu cầu không đúng ba trường/kiểu đã định | Sửa luồng tạo yêu cầu |
| `SCORE_LIMIT` | Bộ đếm không thể tăng an toàn | Không thực thi và báo trạng thái cần xử lý |

Một view bị loại khi đổi cảnh/chu kỳ/phiên thường dẫn tới `VIEW_UNAVAILABLE`, không nhất thiết còn đủ dữ liệu để phân biệt nguyên nhân chi tiết. Không suy ra từ mã này rằng chắc chắn xảy ra mất dữ liệu trên đường truyền.

Trong fixture, lịch sử được chụp liên tiếp và view già hơn cửa sổ được dọn nên nhánh `HISTORY_UNAVAILABLE` chủ yếu là hàng rào khi cài đặt về sau thay đổi. Các kiểm tra dưới đây không giả vờ tạo ra lỗ lịch sử bằng API mà lớp không cho phép.

### 8.4. Một vết chạy trước khi xem bộ kiểm tra

| Bước | Tick | Đèn ở state hiện tại | Thao tác | Điểm An | Lý do |
|---|---:|---|---|---:|---|
| Khởi tạo | 0 | Sáng | Cấp view cho An, nguồn 0 | 0 | View còn hạn, chưa xác nhận |
| Tiến một tick | 1 | Tắt | Chỉ đổi trạng thái đèn | 0 | Không có yêu cầu cộng điểm |
| Xác nhận `r1` | 1 | Tắt | Tra nguồn 0 đang sáng | 1 | Nguồn hợp lệ, lượt chưa có người thắng |
| Hỏi lại `r1` | 1 | Tắt | Cùng view và panel | 1 | Trả receipt, `duplicate: true` |
| Gửi `r2` | 1 | Tắt | Cùng view nhưng ID thao tác mới | 1 | Lượt đã commit nên xung đột |

Tắt đèn không xóa người thắng; bật lại đèn mà không tăng `cycle` cũng không tạo thêm lượt. Muốn mở một lượt mới, máy chủ phải thực hiện chuyển chu kỳ có chủ đích.

### 8.5. Quyết định thiết kế và ca đầu-cuối có ngoại lệ

| Quyết định | Vì sao chọn như vậy? | Bằng chứng cần đối chiếu |
|---|---|---|
| View giữ tick nguồn, cảnh, chu kỳ và phiên | Không nhầm thời điểm cấp với trạng thái đã cấp, không dùng ngữ cảnh qua vòng đời mới | Đổi cycle/session làm view cũ không được xác nhận |
| Xét đèn quá khứ nhưng ghi điểm hiện tại | Phản ánh luật nhận ngữ cảnh cũ mà không ghi đè tiến triển hiện tại | Nguồn sáng, hiện tại tắt vẫn có thể nhận; người thứ hai không được cộng thêm |
| Tra receipt trước khi xét view | Hỏi lại kết quả đã commit không phải một lần xin quyền mới | Receipt thành công vẫn trả sau hạn view, không đổi điểm |
| Chặn yêu cầu mới khi hết ngân sách | Không xóa dấu vết cần để giữ retry ổn định trong phiên | CAPACITY không commit, UI chuyển sang luồng làm mới có điều phối |
| UI dùng session và revision thay vì thứ tự nhận | Receipt cũ có điểm cũ nhưng quyết định vẫn đúng | Sau revision 2, receipt revision 1 không làm điểm giảm |

Kịch bản dưới dùng cấu hình riêng lease = 2 để đi đến ngoại lệ hết hạn nhanh. Nối sau lớp ở mục 8.1; không cần bộ kiểm tra mục 9 hay reducer UI. Mọi giá trị đều là dữ liệu trong bộ nhớ.

```javascript
{
  const check = require("node:assert/strict");
  const demo = new Greenhouse({ rewind: 4, lease: 2 });
  const anView = demo.issueView("An");
  const binhView = demo.issueView("Binh");
  const anRequest = command(anView, "demo_an");
  demo.step(s => { s.panel.lit = false; });
  const accepted = demo.confirm("An", anRequest);
  const conflict = demo.confirm("Binh", command(binhView, "demo_binh"));
  demo.step(); // Tick 2: đúng hạn phải mở của hai view.
  const retry = demo.confirm("An", anRequest);
  const expired = demo.confirm("An", command(anView, "demo_new"));
  const summary = {
    codes: [accepted.code, conflict.code, retry.code, expired.code],
    scores: demo.inspect().scores,
    revision: demo.scoreRevision,
    retryWasDuplicate: retry.duplicate
  };
  check.deepEqual(summary, {
    codes: ["CONFIRMED", "CURRENT_CONFLICT", "CONFIRMED", "VIEW_UNAVAILABLE"],
    scores: { An: 1, Binh: 0 },
    revision: 1,
    retryWasDuplicate: true
  });
  check.equal(demo.inspect().state.panel.lit, false);
  check.equal(accepted.sourceTick, 0);
  check.equal(accepted.receiveTick, 1);
  check.equal(demo.inspect().viewCount, 0);
  console.log(JSON.stringify(summary));
}
```

Đầu ra đầy đủ của kịch bản:

```json
{"codes":["CONFIRMED","CURRENT_CONFLICT","CONFIRMED","VIEW_UNAVAILABLE"],"scores":{"An":1,"Binh":0},"revision":1,"retryWasDuplicate":true}
```

**Nhánh ngoại lệ được chứng minh:** Binh có nguồn hợp lệ nhưng lượt hiện tại đã commit nên nhận CURRENT_CONFLICT; yêu cầu mới dùng view đúng hạn hết hiệu lực nhận VIEW_UNAVAILABLE. Ngược lại, retry nguyên yêu cầu của An trả receipt CONFIRMED đã nhớ dù view không còn. Không có thao tác nào trong ba nhánh này cộng thêm điểm hoặc bật lại đèn. Nếu thay đổi luật chọn người nhận điểm, phải sửa cả hợp đồng lẫn kỳ vọng kiểm tra, không chỉ sửa lời thông báo.

## 9. Kiểm tra bằng dữ liệu trong bộ nhớ

### 9.1. Điều cần chứng minh

Thay vì chỉ chạy một ví dụ thành công, bộ kiểm tra xác nhận:

- Biên `W = 0` lẫn các cửa sổ lớn hơn.
- Tuổi đúng `W` và vượt `W` một tick.
- Hết hạn ticket ngay tại đầu phải mở.
- Trạng thái sáng ở quá khứ khác hiện tại theo cả hai chiều.
- Hai người cùng đủ điều kiện nhưng chỉ một lượt được commit.
- View không dùng được cho người khác hoặc qua vòng đời mới.
- Receipt bị sửa từ bên ngoài không đổi dữ liệu đã lưu.
- Snapshot và view trả ra là bản sao, không làm rò quyền sửa.
- Không cấp nguồn trong tương lai, quá cũ, không nguyên hoặc sai kiểu.
- Receipt cũ có thể mang số điểm cũ, cần revision ở phía hiển thị.
- Từ chối đã nhớ không biến thành thành công khi đèn đổi.
- Kết nối lại không được tiếp tục dùng cùng một session.

`node:assert/strict` kiểm tra điều kiện của bài; assertion thất bại làm lần chạy báo lỗi. Nó không tự đo độ trễ hay đánh giá trải nghiệm. [Node.js: Assert](https://nodejs.org/api/assert.html)

### 9.2. Bộ kiểm tra nối ngay sau lớp

```javascript
const assert = require("node:assert/strict");
let assertions = 0;
const eq = (a, b) => { assertions++; assert.deepStrictEqual(a, b); };
const ok = value => { assertions++; assert.ok(value); };
const raises = (fn, Type) => { assertions++; assert.throws(fn, Type); };

// 1. Hiệu ứng cục bộ không cần đợi; chỉ đây mới là điểm đã commit.
{
  const g = new Greenhouse();
  const view = g.issueView("An");
  g.step(s => { s.panel.lit = false; });
  const first = g.confirm("An", command(view));
  eq(first.code, "CONFIRMED");
  eq(first.sourceTick, 0);
  eq(first.receiveTick, 1);
  eq(g.score("An"), 1);
  eq(g.inspect().state.panel.lit, false);
  const again = g.confirm("An", command(view));
  eq(again.duplicate, true);
  eq(g.score("An"), 1);
  eq(again.scoreRevision, first.scoreRevision);
  eq(g.confirm("An", { ...command(view), panelId: "other" }).code,
     "ID_CONFLICT");
}

// 2. Cửa sổ đóng/mở khác nhau: tuổi lịch sử <= W, TTL < expires.
for (let W = 0; W <= 12; W++) {
  for (let delay = 0; delay <= W + 2; delay++) {
    const g = new Greenhouse({ rewind: W, lease: W + 3 });
    const view = g.issueView("An");
    for (let i = 0; i < delay; i++) {
      g.step(s => { s.panel.lit = false; });
      ok(g.inspect().historyTicks.length <= W + 1);
    }
    eq(g.confirm("An", command(view)).code,
       delay <= W ? "CONFIRMED" : "VIEW_UNAVAILABLE");
    eq(g.score("An"), delay <= W ? 1 : 0);
  }
}
{
  const g = new Greenhouse({ rewind: 10, lease: 2 });
  const v = g.issueView("An");
  g.step(); g.step();
  eq(g.confirm("An", command(v)).code, "VIEW_UNAVAILABLE");
  eq(g.score("An"), 0);
}

// 3. Tại tick nguồn không sáng thì hiện tại sáng cũng không hợp lệ.
{
  const g = new Greenhouse();
  g.step(s => { s.panel.lit = false; });
  const v = g.issueView("An");
  g.step(s => { s.panel.lit = true; });
  eq(g.confirm("An", command(v)).code, "NOT_ELIGIBLE");
  eq(g.score("An"), 0);
}

// 4. Hai người đều có ngữ cảnh cũ hợp lệ, nhưng chỉ một commit.
{
  const g = new Greenhouse();
  const a = g.issueView("An"), b = g.issueView("Binh");
  eq(g.confirm("An", command(a, "a")).code, "CONFIRMED");
  eq(g.confirm("Binh", command(b, "b")).code, "CURRENT_CONFLICT");
  eq(g.score("An") + g.score("Binh"), 1);
  eq(g.confirm("An", command(a, "new_request")).code, "CURRENT_CONFLICT");
}

// 5. Cách ly người sở hữu, scene, cycle, session.
{
  const g = new Greenhouse();
  const v = g.issueView("An");
  eq(g.confirm("Binh", command(v)).code, "VIEW_CONTEXT");
  eq(g.confirm("An", command(v)).code, "CONFIRMED");
}
for (const transition of [
  s => { s.scene++; },
  s => { s.panel.cycle++; },
  s => { s.actors.An.session++; },
  s => { s.actors.An.connected = false; }
]) {
  const g = new Greenhouse();
  const v = g.issueView("An");
  g.step(transition);
  ok(g.confirm("An", command(v)).code !== "CONFIRMED");
  eq(g.score("An"), 0);
}

// 6. Giới hạn tài nguyên, retry cũ và dữ liệu trả về không rò tham chiếu.
{
  const g = new Greenhouse({ maxReceipts: 1, maxViews: 2, lease: 1 });
  const v = g.issueView("An");
  const originalId = v.id;
  g.issueView("Binh");
  raises(() => g.issueView("An"), RangeError);
  v.actor = "Binh";
  v.sourceTick = 100000;
  const r = g.confirm("An", { requestId: "r", viewId: originalId,
                              panelId: "fern" });
  eq(r.code, "CONFIRMED");
  r.score = 999;
  g.step();
  eq(g.inspect().viewCount, 0);
  eq(g.confirm("An", { requestId: "r", viewId: originalId,
                       panelId: "fern" }).score, 1);
  eq(g.confirm("An", { requestId: "r2", viewId: originalId,
                       panelId: "fern" }).code, "CAPACITY");
  const external = g.inspect();
  external.state.panel.cycle = 999;
  external.scores.An = 999;
  eq(g.inspect().state.panel.cycle, 1);
  eq(g.score("An"), 1);
}

// 7. Không lấy snapshot quá cũ, tương lai hay sai kiểu.
{
  const g = new Greenhouse({ rewind: 2 });
  for (let i = 0; i < 9; i++) g.step();
  eq(g.inspect().historyTicks, [7, 8, 9]);
  for (const tick of [6, 10, -1, 1.5, NaN, Infinity, "9"]) {
    raises(() => g.issueView("An", tick), RangeError);
  }
  eq(g.confirm("An", { ...command({ id: "v1" }), sourceTick: 0 }).code,
     "FORMAT");
  eq(g.confirm("Nobody", command({ id: "v1" })).code, "SESSION");
  raises(() => new Greenhouse({ rewind: -1 }), RangeError);
  raises(() => new Greenhouse({ lease: 0 }), RangeError);
}

// 8. Receipt cũ không phải ảnh trạng thái điểm mới nhất.
{
  const g = new Greenhouse();
  const first = g.issueView("An");
  eq(g.confirm("An", command(first, "one")).score, 1);
  g.step(s => { s.panel.cycle++; });
  const second = g.issueView("An");
  const newer = g.confirm("An", command(second, "two"));
  const older = g.confirm("An", command(first, "one"));
  eq(newer.score, 2);
  eq(older.score, 1);
  ok(older.scoreRevision < newer.scoreRevision);
  eq(g.score("An"), 2);
}

// 9. Từ chối được ghi nhớ; session mới làm mất phạm vi retry cũ.
{
  const g = new Greenhouse();
  g.step(s => { s.panel.lit = false; });
  const v = g.issueView("An");
  eq(g.confirm("An", command(v)).code, "NOT_ELIGIBLE");
  g.step(s => { s.panel.lit = true; });
  eq(g.confirm("An", command(v)).code, "NOT_ELIGIBLE");
  g.step(s => { s.actors.An.connected = false; });
  raises(() => g.step(s => { s.actors.An.connected = true; }), TypeError);
  g.step(s => { s.actors.An.connected = true; s.actors.An.session++; });
  eq(g.inspect().receiptCounts.An, 0);
  eq(g.confirm("An", command(v)).code, "VIEW_UNAVAILABLE");
}
console.log("PASS: " + assertions + " assertions");
```

Kết quả của bộ kiểm tra lõi khi chạy nguyên khối:

```text
PASS: 849 assertions
```

Vòng lặp thử `rewind` từ 0 đến 12 và các độ trễ nguyên từ 0 đến `W + 2`. Đây là kiểm tra miền hữu hạn có giá trị ở biên, không phải chứng minh hình thức cho mọi số cấu hình và mọi cách mở rộng hệ thống.

Các thử nghiệm chỉ tăng tick và gọi hàm trong bộ nhớ. Chúng không gửi dữ liệu ra mạng, không mô phỏng đường truyền thật, không kiểm tra engine, thiết bị nhập liệu, renderer hoặc phiên chơi công khai.

## 10. Trình bày pending, confirmed và kết quả đến muộn

### 10.1. Receipt là kết quả thao tác, không phải snapshot điểm mới nhất

Giả sử thao tác `one` được cộng điểm ở revision 1, sau đó `two` ở revision 2. Hỏi lại `one` phải trả quyết định cũ; receipt đó vẫn có `score: 1`. Nếu UI gán `displayScore = reply.score` vô điều kiện, điểm có thể lùi từ 2 về 1.

Vì vậy tách:

- **Kết quả từng yêu cầu:** dùng request ID để kết thúc pending tương ứng.
- **Ảnh điểm chính thức:** chỉ nhận số điểm có revision không cũ hơn ảnh đang dùng.
- **Phạm vi phiên:** phản hồi thuộc session cũ không được sửa UI phiên mới.
- **Thông báo:** receipt trùng không cần phát lại lời “đã cộng điểm” nếu không còn pending.

Revision trong lớp chỉ tăng khi điểm thay đổi, không phải revision chung của mọi trạng thái. Nó không chứng minh panel, scene hoặc lịch sử đều mới. Muốn đồng bộ các thuộc tính đó phải có phiên bản trạng thái phù hợp riêng.

### 10.2. Bộ chuyển trạng thái UI thuần dữ liệu

Đoạn dưới nối sau lớp để chạy độc lập với renderer. Điểm pending không được cộng trước. Tối đa bốn mục pending là một lựa chọn nhỏ để ví dụ không tích lũy đầu vào vô hạn; ứng dụng phải kiểm tra việc tạo pending thành công **trước khi gửi** yêu cầu.

```javascript
function startUI(ui, requestId) {
  if (Object.hasOwn(ui.pending, requestId)) return ui;
  if (Object.keys(ui.pending).length >= 4) {
    return { ...ui, notice: "Đang chờ xác nhận. Xin chờ hoặc làm mới." };
  }
  return {
    ...ui,
    pending: { ...ui.pending, [requestId]: true },
    notice: "Đã ghi nhận thao tác, đang chờ xác nhận."
  };
}

function receiveUI(ui, reply) {
  if (reply.session !== ui.session) return ui;
  if (reply.code === "SESSION" || reply.code === "FORMAT") {
    return { ...ui, pending: {}, notice: "Cần đồng bộ lại phiên và bảng." };
  }
  const pending = { ...ui.pending };
  const relevant = Object.hasOwn(pending, reply.requestId);
  delete pending[reply.requestId];
  const newer = Number.isSafeInteger(reply.scoreRevision) &&
    reply.scoreRevision >= ui.revision &&
    Number.isSafeInteger(reply.score) && reply.score >= 0;
  const notice = !relevant ? ui.notice
    : reply.code === "CONFIRMED" ? "Đã xác nhận cộng một điểm."
    : reply.code === "CURRENT_CONFLICT" ? "Lượt này đã có người xác nhận."
    : "Chưa xác nhận được. Hãy làm mới bảng trước khi thử lại.";
  return {
    ...ui, pending, notice,
    score: newer ? reply.score : ui.score,
    revision: newer ? reply.scoreRevision : ui.revision
  };
}

// Ghép sau lớp Greenhouse; không có DOM, âm thanh hay lưu trữ ngoài.
{
  const g = new Greenhouse();
  let ui = { session: 1, score: 0, revision: 0, pending: {}, notice: "" };
  const v1 = g.issueView("An");
  ui = startUI(ui, "one");
  const r1 = g.confirm("An", command(v1, "one"));
  ui = receiveUI(ui, r1);
  g.step(s => { s.panel.cycle++; });
  const v2 = g.issueView("An");
  ui = startUI(ui, "two");
  const r2 = g.confirm("An", command(v2, "two"));
  ui = receiveUI(ui, r2);
  ui = receiveUI(ui, g.confirm("An", command(v1, "one")));
  console.log(ui.score, ui.revision, Object.keys(ui.pending).length);
  // 2 2 0: receipt cũ không làm điểm lùi từ 2 xuống 1.
}
```

Nếu nối sau bộ kiểm tra ở mục 9, đoạn minh họa in thêm:

```text
2 2 0
```

Hàm tạo UI không phải một thư viện mạng hoặc hệ thống retry. Với `CAPACITY`, `ID_CONFLICT` hay view hết hạn, lời nhắc cần tương ứng với trạng thái ứng dụng. Không gửi vòng lặp vô hạn một yêu cầu mà máy chủ đã nhớ là từ chối. Nếu người chơi thực sự muốn thử một thao tác mới sau khi làm mới bảng, tạo request ID mới và view mới.

Nếu UI không nhận được phản hồi, một timeout cục bộ chỉ nên đổi từ “đang chờ” sang “chưa biết kết quả”. Nó không chứng minh server chưa commit. Có thể hỏi lại **cùng ID và cùng nội dung** trong phạm vi phiên; không tự tạo một thao tác cộng điểm mới chỉ vì chờ lâu.

### 10.3. Kiểm tra bổ sung cho UI

Nối phần sau sau bộ kiểm tra và khối UI để dùng lại `eq`:

```javascript
{
  const seed = { session: 1, score: 2, revision: 2,
                 pending: {}, notice: "Đã xác nhận" };
  const old = { session: 1, score: 1, scoreRevision: 1,
                requestId: "old", code: "CONFIRMED" };
  eq(receiveUI(seed, old).score, 2);
  eq(receiveUI(seed, old).notice, seed.notice);
  eq(receiveUI(seed, { ...old, session: 0, score: 999,
                      scoreRevision: 999 }), seed);
  const pending = startUI(seed, "new");
  const next = receiveUI(pending, {
    ...old, requestId: "new", score: 3, scoreRevision: 3
  });
  eq(next.score, 3);
  eq(next.pending, {});
  eq(receiveUI(next, { ...old, requestId: "new",
                      score: 3, scoreRevision: 3 }).notice, next.notice);
  let busy = seed;
  for (let i = 0; i < 6; i++) busy = startUI(busy, "x" + i);
  eq(Object.keys(busy.pending).length, 4);
  eq(receiveUI(busy, { session: 1, code: "SESSION" }).pending, {});
}
console.log("PASS UI: " + assertions + " total assertions");
```

Kết quả cuối cùng là:

```text
PASS UI: 857 total assertions
```

Con số 857 gồm 849 assertion lõi và 8 assertion bổ sung của UI. Nó không phải số người dùng, số phiên thật hay tỉ lệ chính xác của sản phẩm.

### 10.4. Khả năng tiếp cận không phải kéo dài cửa sổ bí mật

Một UI phản hồi nhanh nhưng chỉ đổi màu vẫn có thể khó dùng. Trình bày nên có:

- Nhãn chữ riêng cho pending, confirmed và không xác nhận.
- Dấu hiệu không chỉ dựa vào màu sắc hoặc âm thanh.
- Cách thao tác bằng bàn phím hoặc thiết bị hỗ trợ phù hợp với engine.
- Giữ focus ổn định khi thông báo thay đổi, không kéo focus sang bảng điểm mỗi lần nhận kết quả.
- Tùy chọn giảm chuyển động/hiệu ứng lặp, tránh phát lại thông báo khi receipt trùng.
- Cách làm mới bảng hoặc rời trạng thái chờ mà không làm mất khả năng đối chiếu yêu cầu cũ.

Với giao diện web, có thể ánh xạ thông báo sang vùng trạng thái phù hợp để công nghệ hỗ trợ nhận biết mà không cần chuyển focus. Tài liệu WAI về thông báo trạng thái giải thích mục đích này; dùng một thuộc tính ARIA đơn lẻ không tự chứng nhận cả giao diện đạt chuẩn. [W3C WAI: Understanding SC 4.1.3 Status Messages](https://www.w3.org/WAI/WCAG22/Understanding/status-messages.html)

Cần tách **thời gian người dùng cần để thao tác** khỏi **tuổi ngữ cảnh mạng được máy chủ chấp nhận**. Nếu người dùng cần thêm thời gian đọc bảng, phương án có thể là chế độ xác nhận không bị đếm ngược hoặc luật hợp tác khác được công bố, không phải tự lùi tick theo một con số tùy ý. Các giới hạn thời gian trong nội dung web cần được xem xét theo tiêu chí tương ứng và ngoại lệ áp dụng thực tế; bài không kết luận nhà kính đã đạt WCAG. [WCAG 2.2: Timing Adjustable](https://www.w3.org/TR/WCAG22/#timing-adjustable)

Bộ reducer được kiểm tra bằng object, chưa được kiểm thử với DOM, trình đọc màn hình, tay cầm hay người dùng thật. Hãy ghi rõ khoảng trống đó trong báo cáo nguyên mẫu.

## 11. Chọn cửa sổ bù trễ bằng giả thuyết có thể kiểm chứng

### 11.1. Không lấy một giá trị “chuẩn cho mọi game”

Cửa sổ lớn có thể giúp nhiều yêu cầu chậm còn được xét, nhưng cũng:

- Giữ lịch sử lâu hơn.
- Cho phép kết quả hiện tại phụ thuộc ngữ cảnh cũ hơn.
- Làm người chơi khó giải thích vì sao bảng đã tắt vẫn nhận một xác nhận.
- Tăng khả năng gặp xung đột giữa hai yêu cầu cũ hợp lệ.
- Không giải quyết việc người dùng cần thêm thời gian đọc hoặc thao tác.

Cửa sổ quá nhỏ làm UI hay rơi vào làm mới dù người chơi nhận biểu diễn hợp lệ không lâu trước đó. Điểm cân bằng là quyết định trải nghiệm, không chỉ là tối ưu số lần được nhận.

Một quy trình thực dụng:

1. Viết luật “snapshot nào được quyền xét” bằng ngôn ngữ người chơi hiểu.
2. Chọn vài cấu hình thử với cùng dữ liệu đầu vào được phép.
3. Theo dõi số yêu cầu được xác nhận, quá tuổi, hết hạn và xung đột.
4. Xem riêng các lần UI pending quá lâu và các lần người dùng không hiểu lý do.
5. Kiểm tra bộ nhớ/công việc mỗi tick dưới giới hạn dự kiến.
6. Giữ cấu hình nhỏ nhất vẫn đáp ứng trải nghiệm mục tiêu đã xác định.
7. Ghi rõ giả thuyết chưa được kiểm nghiệm bằng người chơi và thiết bị thật.

Không tăng cửa sổ để che một hàng đợi server đang phình ra. Có thể điểm vẫn đúng luật nhưng phản hồi ngày càng chậm; đó là vấn đề tải, lịch cập nhật hoặc quy trình phân phối, cần được quan sát riêng.

### 11.2. Bộ số liệu tối thiểu và giới hạn suy luận

| Quan sát | Tính được điều gì? | Không tự suy ra điều gì? |
|---|---|---|
| `n - sourceTick` | Tuổi ngữ cảnh ở lúc xử lý, theo tick mô phỏng | Độ trễ một chiều thật |
| `n - issued` | Bao nhiêu tick từ lúc cấp view đến xử lý | Người dùng đã suy nghĩ bao lâu |
| Kết quả `VIEW_UNAVAILABLE` | Không có ngữ cảnh dùng được lúc xét | Người chơi có lỗi |
| `CURRENT_CONFLICT` | Đã có commit trước trong thứ tự máy chủ | Ai bấm trước theo đồng hồ đời thực |
| Thời gian cục bộ bấm → phản hồi UI | Độ dài chờ quan sát ở client đó | Đồng hồ server và client đồng bộ |
| Số snapshot/view/receipt | Sức chứa logic đang dùng | Dung lượng RAM chính xác |
| Tỉ lệ retry trùng | Bao nhiêu lần hỏi lại cùng thao tác | Nguyên nhân chắc chắn là đường truyền |

Nếu tính percentile, nêu tập mẫu, đơn vị, khoảng lấy mẫu và cách tính. Ví dụ “p95 tuổi view của 200 yêu cầu hợp lệ trong bộ fixture X là 4 tick” khác hoàn toàn “95% người chơi ngoài thực tế thấy phản hồi trong 200 ms”. Không đổi một chỉ số mô phỏng thành kết luận trải nghiệm.

### 11.3. Tối thiểu hóa dữ liệu và bảo toàn khả năng giải thích

Để kiểm tra luật của nhà kính, chỉ cần số tick, mã kết quả, revision, mã định danh giả trong phiên và số đếm tài nguyên. Không cần vị trí thật, nội dung thiết bị cá nhân hay suy đoán về người chơi.

Nhật ký chẩn đoán cũng cần hạn lưu và giới hạn kích thước. Đừng giải quyết việc history bị chặn trên bằng cách đẩy toàn bộ lịch sử đó vào một danh sách log vô hạn. Khi có thể, tổng hợp theo mã kết quả và tuổi view; chỉ giữ vết chạy chi tiết đủ cho một ca tái hiện được cho phép.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa có thể kiểm tra |
|---|---|---|
| Cộng điểm ngay khi bấm | Nhầm xác nhận đầu vào với quyền ghi điểm; người chơi thấy điểm bị thu hồi khi yêu cầu bị từ chối | Giữ điểm chính thức, thêm nhãn chờ |
| Chỉ xét đèn hiện tại | Bỏ qua chính sách nguồn quá khứ đã chọn; thao tác theo ngữ cảnh được cấp có thể bị từ chối sai luật | Kiểm tra đèn trong snapshot gắn ticket |
| Chỉ xét snapshot cũ | Bỏ qua việc lượt đã được dùng; hai nguồn hợp lệ có thể cùng được cộng điểm | Xét điều kiện lịch sử rồi điều kiện commit hiện tại |
| Cho yêu cầu truyền tick tùy ý | Không còn ràng buộc với ngữ cảnh đã cấp; quyết định có thể dựa trên một nguồn khác với hợp đồng | Yêu cầu chỉ tham chiếu view ID |
| Tuổi quá lớn thì kẹp vào biên | Biến dữ kiện không đủ thành một nguồn khác; hệ thống xác nhận theo trạng thái không được tham chiếu | Trả không đủ ngữ cảnh/làm mới |
| Giữ W snapshot cho cửa sổ W tick | Thiếu mẫu tuổi W do quên mẫu hiện tại; trường hợp đúng biên bị mất dữ liệu | Giữ W + 1, thử W = 0 và tuổi = W |
| Ticket hợp lệ khi `n <= expires` | Nhầm đầu phải mở thành đóng; view được nhận thêm một tick ngoài hợp đồng | Dùng `n < expires`, thử đúng deadline |
| Lưu cùng một object cho mọi tick | Sửa object dùng chung; snapshot cũ thay đổi theo hiện tại và làm sai quyết định | Copy-on-write và đóng băng/bản sao có kiểm soát |
| Reset chu kỳ nhưng không tăng generation | Không đổi nhãn vòng đời; ticket cũ có thể áp vào lượt mới | Tăng cycle/scene và loại view cũ |
| Xóa receipt cũ mỗi khi đầy | Mất dấu quyết định đã xử lý; retry cũ mất ngữ nghĩa ổn định và có thể bị thực thi lại khi mở rộng | Chặn yêu cầu mới hoặc dùng lưu trữ theo hợp đồng khác |
| Retry bằng ID mới | Đổi định danh thay vì hỏi lại; hệ thống hiểu là thao tác khác, không phải tra receipt | Giữ nguyên ID/payload khi chỉ hỏi lại |
| Gán điểm theo mọi phản hồi | Gán điểm không so phiên/revision; receipt cũ làm UI lùi điểm | So session và revision trước khi áp dụng |
| Giữ khóa logic qua một `await` không bảo vệ | Tách kiểm tra và ghi không có bảo vệ; hai luồng có thể cùng thấy lượt chưa dùng | Dùng đoạn commit/giao dịch phù hợp mô hình thực thi |
| Thấy assertion pass rồi công bố tích hợp xong | Đánh đồng phạm vi kiểm tra; lỗi renderer, mạng hay thiết bị chưa có bằng chứng đã được xử lý | Báo riêng phần logic đã thử và phần chưa thử |
| Chỉ kéo dài timeout cho nhu cầu tiếp cận | Nhầm thời gian thao tác với tuổi nguồn; tăng timeout không sửa rào cản trình bày hoặc đầu vào | Thiết kế lại thời hạn/đầu vào có thông tin rõ ràng |

Một thay đổi nhỏ ở luật có thể đòi hỏi sửa cả kiểm tra. Ví dụ nếu quy định đèn hiện tại tắt là đóng lượt tuyệt đối, ca “nguồn sáng, hiện tại tắt vẫn được nhận” không còn đúng. Đừng sửa mã để làm mọi kiểm tra cũ đều xanh khi hợp đồng đã đổi; cập nhật hợp đồng và bài kiểm tra cùng nhau.

## Bài thực hành

Các bài sau độc lập. Mỗi bài có dữ kiện riêng; không lấy điểm, tick hay trạng thái của bài trước làm đầu vào. Hãy viết lời giải trước khi mở phần đối chiếu.

### Bài 1. Xác định chính xác hai loại biên

**Dữ kiện:** một view có `sourceTick = 50`, `issued = 52`, `expires = 56`. Máy chủ giữ tuổi lịch sử tối đa `W = 5`, chấp nhận tuổi bằng W và không chấp nhận tại expires. Giả sử mọi điều kiện khác đều đạt và snapshot cần thiết vẫn tồn tại trong cửa sổ.

**Yêu cầu:** với `n = 52, 55, 56, 57`, tính tuổi, điều kiện tuổi, điều kiện TTL và kết luận. Sau đó giữ nguyên các số khác nhưng đổi `W = 10`; tại tick 56 có được nhận không?

**Tiêu chí tự kiểm tra:** không dùng một điều kiện thay cho điều kiện kia, không đổi tick thành ms khi chưa cho tốc độ tick.

<details>
<summary>Đối chiếu bài 1</summary>

| n | n - 50 | Tuổi <= 5? | n < 56? | Còn đủ điều kiện thời gian? |
|---:|---:|---|---|---|
| 52 | 2 | Có | Có | Có |
| 55 | 5 | Có | Có | Có |
| 56 | 6 | Không | Không | Không |
| 57 | 7 | Không | Không | Không |

Với W = 10, tại 56 tuổi vẫn trong cửa sổ, nhưng `56 < 56` sai. View vẫn hết hạn. Kết luận chỉ nói về thời gian; muốn xác nhận còn phải đạt điều kiện snapshot và commit hiện tại.

</details>

### Bài 2. Tìm lỗi lịch sử dùng chung tham chiếu

**Dữ kiện:** một nhà kính khác dùng đoạn mã độc lập sau:

```javascript
const state = { panel: { lit: true } };
const history = new Map();
history.set(7, state);
state.panel.lit = false;
history.set(8, state);
console.log(history.get(7).panel.lit);
```

**Yêu cầu:** dự đoán kết quả, giải thích vì sao snapshot tick 7 không còn phản ánh lúc lưu, rồi sửa để tick 7 vẫn sáng và tick 8 tắt. Thêm một assertion cho mỗi tick.

**Tiêu chí tự kiểm tra:** chỉ copy lớp ngoài bằng `{ ...state }` chưa đủ nếu panel bên trong vẫn dùng chung.

<details>
<summary>Đối chiếu bài 2</summary>

Đoạn gốc in `false` vì hai entry trỏ đến cùng object, bao gồm cùng panel. Một cách sửa nhỏ:

```javascript
const assert = require("node:assert/strict");
const state = { panel: { lit: true } };
const history = new Map();
history.set(7, structuredClone(state));
state.panel.lit = false;
history.set(8, structuredClone(state));
assert.equal(history.get(7).panel.lit, true);
assert.equal(history.get(8).panel.lit, false);
```

Cách khác là state bất biến/copy-on-write có hợp đồng rõ. Dù chọn cách nào, không cho người đọc snapshot sửa trực tiếp bản lịch sử dùng chung.

</details>

### Bài 3. Đánh giá lịch sử không đồng nghĩa với quyền cộng thêm

**Dữ kiện:** một lượt duy nhất của bảng `fern`, scene 3, cycle 8, chưa ai được điểm. Binh và An đều có view đúng người, đúng phiên, nguồn đang sáng và còn hạn. Điểm đầu mỗi người bằng 0. Máy chủ xử lý tuần tự:

1. Binh gửi `requestId = b1`, view của Binh.
2. An gửi `requestId = a1`, view của An.
3. Binh hỏi lại nguyên `b1`.
4. Binh gửi ID mới `b2` với cùng view.

**Yêu cầu:** ghi mã kết quả và điểm sau từng bước. Nếu đảo hai bước đầu, điều gì thay đổi, điều gì không đổi? Có được gọi kết quả là “người bấm sớm hơn đã thắng” không?

**Tiêu chí tự kiểm tra:** phân biệt receipt trùng với yêu cầu mới và phân biệt thứ tự xử lý với thời điểm thao tác ngoài hệ thống.

<details>
<summary>Đối chiếu bài 3</summary>

1. Binh: `CONFIRMED`; điểm An 0, Binh 1.
2. An: `CURRENT_CONFLICT`; điểm vẫn 0 và 1.
3. Binh: receipt `CONFIRMED`, `duplicate: true`; không cộng thêm.
4. Binh: `CURRENT_CONFLICT`; ID mới không mở thêm lượt.

Đảo hai yêu cầu đầu thì An nhận điểm. Tổng điểm của lượt luôn là 1. Chỉ được nói người được máy chủ xử lý hợp lệ trước nhận điểm; dữ kiện không chứng minh ai bấm sớm hơn ngoài đời.

</details>

### Bài 4. Gắn đúng nhãn nguồn cho trạng thái rời rạc

**Dữ kiện:** renderer của một bảng khác có hai mẫu cùng scene/cycle: tick 40 đèn tắt, tick 41 đèn sáng. Quy tắc hiển thị được công bố là giữ toàn bộ trạng thái tick 40 khi `0 <= alpha < 1`; chỉ chuyển sang tick 41 khi `alpha = 1`. Không nội suy boolean.

**Yêu cầu:** viết hàm thuần trả cả `sourceTick` và `lit` cho alpha. Chỉ chấp nhận số hữu hạn trong [0, 1]. Tự kiểm tra alpha 0; 0,75; 1 và đầu vào NaN. Giải thích vì sao gửi nhãn 41 khi vẫn hiển thị đèn tắt từ 40 là sai.

**Tiêu chí tự kiểm tra:** nhãn và dữ liệu luôn đến từ cùng mẫu; không có cờ `lit: 0.75`.

<details>
<summary>Đối chiếu bài 4</summary>

```javascript
const assert = require("node:assert/strict");
function discretePanel(alpha) {
  if (!Number.isFinite(alpha) || alpha < 0 || alpha > 1) {
    throw new RangeError("alpha must be in [0, 1]");
  }
  return alpha < 1
    ? { sourceTick: 40, lit: false }
    : { sourceTick: 41, lit: true };
}
assert.deepEqual(discretePanel(0), { sourceTick: 40, lit: false });
assert.deepEqual(discretePanel(0.75), { sourceTick: 40, lit: false });
assert.deepEqual(discretePanel(1), { sourceTick: 41, lit: true });
assert.throws(() => discretePanel(NaN), RangeError);
```

Nếu gửi nhãn 41 khi vẫn hiển thị mẫu 40, máy chủ sẽ đánh giá một ngữ cảnh khác với quy tắc trình bày. Hàm trên chỉ là phép chọn nguồn rời rạc theo đề, không phải bộ nội suy tổng quát hoặc bằng chứng khung hình đã được người dùng nhìn thấy.

</details>

### Bài 5. Áp dụng điểm khi kết quả đến ngược thứ tự

**Dữ kiện:** UI đang ở session 9, điểm 4, revision 12. Nó lần lượt nhận ba phản hồi có thẩm quyền của fixture:

| Phản hồi | Session | Điểm | Revision |
|---|---:|---:|---:|
| A | 9 | 5 | 13 |
| B | 9 | 4 | 12 |
| C | 8 | 99 | 99 |

**Yêu cầu:** tính điểm và revision hiển thị sau từng phản hồi. Vì sao không chọn đơn giản “revision lớn nhất bất kể session”? Nếu B là receipt thành công cũ, có nên phát lại thông báo cộng điểm không?

**Tiêu chí tự kiểm tra:** kiểm tra session trước revision; kết quả thao tác và ảnh điểm là hai khía cạnh khác nhau.

<details>
<summary>Đối chiếu bài 5</summary>

Sau A: điểm 5, revision 13. Sau B: giữ 5 và 13 vì revision cũ hơn. Sau C: vẫn 5 và 13 vì khác session, mặc dù con số revision lớn.

Một session cũ không có quyền sửa UI của phiên mới chỉ vì mang một số lớn. Receipt B có thể dùng để kết thúc pending tương ứng nếu còn pending trong đúng session, nhưng không tự cộng lại điểm hoặc phát lại thông báo cho một thao tác đã hoàn tất.

</details>

### Bài 6. Thiết kế hành vi khi hết ngân sách receipt

**Dữ kiện:** một phiên độc lập có tối đa 2 receipt. Trong phiên đã lưu kết quả cho r1 và r2. View cho r3 còn hạn và bảng đang mở một chu kỳ mới. Không có lưu trữ bền vững ngoài bộ nhớ.

**Yêu cầu:** chọn giữa hai phương án: (A) xóa r1 để xử lý r3; (B) trả trạng thái hết sức chứa mà chưa thực thi r3. Giải thích rủi ro của A khi r1 được hỏi lại. Đề xuất một luồng UI không quay vòng retry liên tục và nêu giới hạn của cam kết khi server restart.

**Tiêu chí tự kiểm tra:** không đánh đồng “muốn tiếp tục” với quyền xóa bằng chứng đã thực thi; không tuyên bố đảm bảo qua restart.

<details>
<summary>Đối chiếu bài 6</summary>

Trong hợp đồng của bài chọn B. Nếu xóa r1, hệ thống mất khả năng phân biệt một lần hỏi lại với yêu cầu chưa xử lý; chỉ dựa vào view/chu kỳ hiện tại có thể tạo ngữ nghĩa không ổn định khi hệ thống được mở rộng.

UI báo chưa thực thi yêu cầu mới, dừng retry tự động không có điểm dừng và đi qua quy trình làm mới phiên do ứng dụng định nghĩa. Việc xoay phiên phải được máy chủ điều phối, giữ hoặc đồng bộ lại điểm và không chấp nhận view của phiên cũ.

Một sản phẩm dài hạn có thể chọn lưu receipt bền vững, một giao thức cửa sổ định danh có xác nhận hoặc mô hình tài nguyên khác. Các lựa chọn đó phải có hợp đồng riêng; bài không cài đặt chúng. Restart mất toàn bộ bộ nhớ nên không có đảm bảo “một lần” xuyên restart.

</details>

## Câu hỏi tự kiểm tra

Tự trả lời từng câu bằng một hoặc hai câu. Nếu chỉ nêu tên thuật ngữ mà chưa giải thích hệ quả, hãy quay lại vết chạy ở mục 8.

1. Vì sao nút có thể phản hồi tức thời nhưng điểm chưa tăng?
2. `sourceTick` và `issued` khác nhau ở đâu?
3. Tại sao W = 4 cần tối đa 5 snapshot?
4. Vì sao một view nguồn hợp lệ chưa đủ để xác nhận?
5. Tại sao retry phải giữ cả request ID lẫn payload?
6. Vì sao tra receipt trước tuổi view?
7. Một ticket do máy chủ cấp chứng minh được điều gì và không chứng minh điều gì?
8. Bộ kiểm tra 857 assertion cho phép công bố điều gì?

<details>
<summary>Gợi ý trả lời 8 câu tự kiểm tra</summary>

1. Phản hồi nút chỉ xác nhận đã nhận đầu vào. Điểm phải chờ quyết định có thẩm quyền và commit.
2. Source là tick của dữ liệu dùng để xét; issued là lúc cấp ngữ cảnh đó. Một nguồn cũ có thể được cấp muộn hơn.
3. Phải giữ các tuổi 0, 1, 2, 3, 4, tổng cộng năm mẫu.
4. Cần kiểm tra phiên/cảnh/chu kỳ hiện tại, người thắng, receipt và ngân sách trước khi commit.
5. ID xác định thao tác; payload cố định ý nghĩa thao tác. Đổi một trong hai không còn là hỏi lại đúng cùng một việc.
6. Hỏi lại quyết định đã ghi không phải một lần đánh giá quá khứ mới. View có thể hết hạn sau commit mà receipt vẫn trả lời ổn định trong đúng phạm vi phiên.
7. Ticket xác định ngữ cảnh mà máy chủ sẵn sàng xét theo luật. Nó không chứng minh đã truyền đến, đã render, đã được nhìn thấy hay đã được hiểu.
8. Có thể báo các ca logic in-memory đã chạy và kết quả cụ thể. Không thể từ đó khẳng định đã thử mạng thật, engine, khả năng tiếp cận hoặc độ công bằng cho mọi người chơi.

</details>

## Checklist nghiệm thu

### Hợp đồng thời gian và vòng đời

- [ ] Đã định nghĩa tuổi nguồn theo miền tick nào, đơn vị nào.
- [ ] Đã ghi rõ `age <= W` và `now < expires`, kèm kiểm tra tại biên.
- [ ] Nhãn tick nguồn đi cùng trạng thái hiển thị theo cùng một quy tắc.
- [ ] Nguồn thiếu, quá cũ hoặc không rõ không tự bị kẹp thành nguồn hợp lệ khác.
- [ ] Scene, cycle và session phân biệt rõ các vòng đời.
- [ ] Kết nối lại không dùng tiếp ticket hoặc receipt của phiên trước.

### Quyền quyết định và tác dụng

- [ ] Yêu cầu không tự chọn số điểm hoặc tick đánh giá tùy ý.
- [ ] Điều kiện quá khứ được tách khỏi điều kiện commit hiện tại.
- [ ] Một lượt không được cộng nhiều lần qua request mới hay retry.
- [ ] Cùng ID khác payload không làm đổi ý nghĩa quyết định cũ.
- [ ] Điểm/revision được ghi trong một đoạn commit phù hợp mô hình thực thi.
- [ ] Cam kết chỉ áp dụng trong phạm vi bộ nhớ/phiên đã nêu.

### Bộ nhớ và trải nghiệm

- [ ] Snapshot không dùng chung tham chiếu có thể bị sửa.
- [ ] Lịch sử, view, receipt, pending và log đều có ngân sách.
- [ ] UI không cộng điểm bằng hiệu ứng dự kiến.
- [ ] UI bỏ qua ảnh điểm cũ và phản hồi sai session.
- [ ] Pending, confirmed và không xác nhận khác nhau bằng chữ, không chỉ màu.
- [ ] Có cách làm mới hoặc hỏi lại cùng thao tác khi chưa biết kết quả.
- [ ] Việc giữ focus, thông báo và nhu cầu thời gian của người dùng được thử riêng.

### Bằng chứng

- [ ] Ghi cấu hình, đầu vào, số ca và kết quả kiểm tra.
- [ ] Không đổi tuổi tick thành độ trễ thực nếu chưa có giả định/đo đạc.
- [ ] Không gọi thứ tự máy chủ là bằng chứng ai thao tác trước ngoài đời.
- [ ] Phần logic, renderer, engine, mạng và thiết bị được báo trạng thái riêng.
- [ ] Không coi checklist đã tích là chứng nhận sản phẩm hoàn chỉnh.

## Tóm tắt

Bù trễ hữu ích khi nó làm quyết định của máy chủ phù hợp hơn với **một ngữ cảnh quá khứ được chấp nhận rõ ràng**, chứ không phải khi nó cố khiến mọi yêu cầu đều thành công.

Trong nhà kính:

1. Client phản hồi thao tác ngay bằng pending.
2. Máy chủ cấp nhãn nguồn có thời hạn và chỉ giữ lịch sử hữu hạn.
3. Đèn được xét ở snapshot nguồn, nhưng điểm được ghi ở hiện tại.
4. Cảnh, chu kỳ, phiên, người thắng và receipt ngăn kết quả cũ đi sai vòng đời.
5. UI áp dụng điểm theo session/revision, không tăng lại vì receipt trùng.
6. Khi thiếu bằng chứng hoặc hết ngân sách, hệ thống nói rõ chưa xác nhận thay vì đoán.

Nếu không thể giải thích một quyết định bằng tick nguồn, giới hạn tuổi, trạng thái hiện tại và receipt, hãy sửa hợp đồng trước khi thêm nhiều lớp dự đoán.

## Tài liệu tham khảo

- [Unity Netcode for GameObjects 2.7.0 — Client anticipation](https://docs.unity3d.com/Packages/com.unity.netcode.gameobjects@2.7/manual/advanced-topics/client-anticipation.html): đối chiếu việc tách trình bày dự kiến và giá trị có thẩm quyền. Không phải nguồn của lớp Greenhouse hoặc chính sách view ticket trong bài.
- [Unity Netcode for GameObjects 2.7.0 — NetworkTime and ticks](https://docs.unity3d.com/Packages/com.unity.netcode.gameobjects@2.7/manual/advanced-topics/networktime-ticks.html): đối chiếu thuật ngữ thời gian mạng và tick. Ví dụ JavaScript không tái hiện toàn bộ hệ thống thời gian của gói Unity.
- [W3C — High Resolution Time](https://www.w3.org/TR/hr-time-3/): tham khảo về đồng hồ đơn điệu và đo khoảng thời gian; liên kết là bản tài liệu đang phát triển, không phải một giao thức đồng bộ server/client.
- [W3C WAI — Understanding SC 4.1.3: Status Messages](https://www.w3.org/WAI/WCAG22/Understanding/status-messages.html): hướng dẫn diễn giải việc trình bày thay đổi trạng thái cho công nghệ hỗ trợ trong nội dung web.
- [W3C — WCAG 2.2, Timing Adjustable](https://www.w3.org/TR/WCAG22/#timing-adjustable): tiêu chí để xem xét giới hạn thời gian của nội dung web và các điều kiện/ngoại lệ tương ứng. Không dùng bài học này làm chứng nhận tuân thủ.
- [Node.js — Assert](https://nodejs.org/api/assert.html): tài liệu API dùng trong các khối kiểm tra JavaScript.

Các quy tắc nhà kính, con số cấu hình, mã nguồn và bài tập là mô hình giảng dạy tự chứa. Khi áp dụng vào engine hoặc dịch vụ thật, cần kiểm tra phiên bản API, vòng đời đối tượng, mô hình thực thi và trải nghiệm thực tế của chính dự án.
