# Phân biệt luật công khai, luật ẩn và cách truyền đạt luật

> **Trọng tâm bài học:** phân biệt luật được truyền đạt, trạng thái còn ẩn và những điều người chơi đã hiểu để chọn đúng cách hướng dẫn. **Nguyên tắc cốt lõi:** giữ bí mật phục vụ khám phá nhưng phải nhất quán về chi phí, quyền được biết và phản hồi; không công khai mọi dòng mã, cũng không dùng nhãn “luật ẩn” để che sự lệch giữa đặc tả và hành vi.

## Mục tiêu học tập

- Phân biệt luật chưa được giải thích với trạng thái bị che, kết quả ngẫu nhiên và chi tiết triển khai nội bộ.
- Lập bảng thông tin theo người được biết, thời điểm được biết và điều kiện tiết lộ.
- Chọn cách hướng dẫn giữ được sự khám phá nhưng không làm sai lệch chi phí hoặc hậu quả của lựa chọn.
- Thiết kế thông báo, bản đồ và hành động dò xét không vô tình làm lộ dữ liệu chưa được biết.
- Kiểm tra mối quan hệ giữa đặc tả, phép chuyển trạng thái và những gì từng người chơi thực sự nhận được.

## 1. Tách luật, trạng thái và mô hình hiểu của người chơi

Khi người thử nói “tôi không biết luật này”, đội phát triển chưa nên lập tức thêm một bảng hướng dẫn. Họ có thể đang thiếu một quy tắc, không nhìn thấy dữ kiện hiện tại, hiểu sai biểu tượng hoặc vừa gặp lỗi triển khai. Bốn vấn đề đó cần bốn cách sửa khác nhau.

### 1.1. Luật xác định hành vi của hệ thống

Luật trả lời những câu hỏi như:

- Hành động nào được chấp nhận ở trạng thái hiện tại?
- Hành động hợp lệ tiêu tốn bao nhiêu tài nguyên?
- Dữ liệu nào thay đổi sau hành động?
- Khi nào kết quả được chốt, và điều kiện nào có ưu tiên?
- Ai được biết thông tin nào sau sự kiện?

Ví dụ, “mỗi lần bước vào ô nguy hiểm mất một lá chắn” là luật. Vị trí của ô nguy hiểm là dữ kiện của màn chơi. Hai màn có vị trí nguy hiểm khác nhau vẫn có thể dùng cùng luật.

Luật không chỉ nằm ở câu chữ trong tài liệu. Nếu mã làm người chơi mất lá chắn lần đầu nhưng không mất ở lần quay lại, trong khi đặc tả nói mỗi lần bước vào đều mất, phiên bản đang chạy có hành vi khác với điều đã cam kết. Cần sửa sự lệch đó, không gọi nó là một bí mật để người chơi tự khám phá.

### 1.2. Trạng thái là dữ kiện của một thời điểm

Trạng thái có thể gồm vị trí nhân vật, lượng tài nguyên, lá bài chưa lật, mục tiêu đang hoạt động, thời gian còn lại và lịch sử ô đã khám phá. Không phải mọi phần của trạng thái đều được trình bày cho mọi người.

Ta có thể phân biệt:

| Lớp | Ví dụ trong một game khám phá ô | Câu hỏi kiểm tra |
| --- | --- | --- |
| Luật | Quét một ô kề tiêu tốn một pin và một lượt | Cùng điều kiện thì quy tắc có nhất quán không? |
| Trạng thái thật | Ô `(2, 1)` hiện có nguy hiểm | Ai được biết dữ kiện này và từ khi nào? |
| Thông tin đã được cấp | Người chơi đã quét ô `(1, 0)` và thấy nguy hiểm | Giao diện có lưu đúng kết quả đã biết không? |
| Mô hình hiểu | Người chơi cho rằng quét không mất lượt | Họ học điều đó từ đâu, và có mâu thuẫn với luật không? |
| Chi tiết triển khai | Bản đồ được lưu bằng mảng hay bảng băm | Chi tiết này có làm thay đổi cam kết với người chơi không? |

Một bảng băm không phải luật ẩn chỉ vì người chơi không biết nó. Ngược lại, thay đổi chi phí theo trạng thái có thể là một phần của luật dù được thực hiện bằng một dòng điều kiện rất nhỏ.

### 1.3. Thông tin đã hiển thị chưa chắc đã được hiểu

Một dòng chữ xuất hiện trong hai giây không chứng minh người chơi đã tiếp nhận được nó. Họ có thể đang nhìn mục tiêu khác, chơi không có âm thanh hoặc quay lại sau nhiều ngày. Cần kiểm tra ba tầng riêng:

1. Hệ thống có tạo đúng thông tin không?
2. Thông tin có đến được kênh mà người chơi sử dụng không?
3. Người chơi có diễn giải đúng để quyết định hành động tiếp theo không?

Nếu tầng một sai, đó là vấn đề luật hoặc phản hồi. Nếu tầng hai có rào cản, cần sửa cách trình bày. Nếu tầng ba sai, cần xem lại câu chữ, minh họa, ngữ cảnh và những gì màn chơi đã dạy trước đó.

## 2. Công khai và ẩn không phải chỉ có hai nhãn cố định

Trong bài này, “công khai” và “ẩn” được dùng như một công cụ thiết kế theo **người nhận và thời điểm**, không phải một hệ phân loại duy nhất cho mọi trò chơi.

### 2.1. Luật được nói rõ và luật được học qua tương tác

**Luật được nói rõ** có mô tả trực tiếp: văn bản, lời thoại có phụ đề, sơ đồ hoặc một bước hướng dẫn ghi rõ điều kiện. Ví dụ: “Mỗi lần quét tốn 1 pin và 1 lượt, dù ô đó an toàn hay nguy hiểm.”

**Luật được truyền đạt bằng tương tác** có thể chưa được viết thành câu, nhưng màn chơi tạo một tình huống để người chơi thực hiện và quan sát. Ví dụ, tại khu vực an toàn, người chơi thử bước lên một công tắc, nhìn thấy cửa mở rồi bước ra và thấy cửa đóng.

Hai cách có thể phối hợp. Một lần trình diễn giúp hình thành hiểu biết; phần trợ giúp cho phép xem lại chi tiết khi cần. Không nên suy rằng “không có chữ” nghĩa là không có hướng dẫn, hoặc “đã có chữ” nghĩa là nhiệm vụ hướng dẫn đã hoàn thành.

Trong hướng dẫn về độ rõ mục tiêu, Microsoft khuyến nghị có cách xem lại mục tiêu và phần hướng dẫn cơ chế bằng tương tác hoặc minh họa. Bài học ở đây là để người chơi tiếp cận lại điều cần biết, không buộc họ nhớ mọi thông báo đã đi qua. [XAG 109: Objective clarity](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-109-objective-clarity).

### 2.2. Luật ẩn khác với trạng thái ẩn

So sánh hai thiết kế:

- **Trạng thái ẩn:** người chơi biết ô nguy hiểm gây mất lá chắn, nhưng chưa biết ô nào nguy hiểm. Quét là cách thu thập thông tin.
- **Luật chưa được tiết lộ:** người chơi chưa biết rằng bước chéo bị tính hai lượt, hoặc rằng lần dùng thứ ba của một hành động luôn bị phạt.

Thiết kế thứ nhất tạo ra quyết định dưới thông tin chưa đầy đủ. Thiết kế thứ hai yêu cầu người chơi khám phá cả quy tắc vận hành. Cả hai đều có thể là chủ đích, nhưng phải được đánh giá bằng mục tiêu trải nghiệm và cái giá khi hiểu sai. Không thể chỉ thêm nhãn “bí ẩn” để bỏ qua hậu quả của một quy tắc chưa từng được báo hiệu.

Một cơ chế bí mật có thể đem lại khám phá nếu có dấu hiệu để thử, phản hồi đủ nhận ra quan hệ nhân quả và cơ hội thử lại phù hợp. Nếu người chơi mất một phiên rất dài mà không có cách biết mình đã vi phạm điều gì, vấn đề cần xem xét không chỉ là độ khó.

### 2.3. Kết quả bất định không đồng nghĩa với luật bí mật

Người chơi có thể biết luật lựa chọn ngẫu nhiên nhưng chưa biết kết quả của lần tiếp theo. Ngược lại, một bản đồ cố định vẫn chứa thông tin chưa biết đối với người chơi lần đầu.

Khi thiết kế có yếu tố ngẫu nhiên, cần ghi rõ phạm vi điều được hứa:

- “Có thể xuất hiện” không nói xác suất chính xác.
- “Luôn xuất hiện sau ba lần” là một cam kết khác và cần được thực hiện đúng.
- Một gợi ý về “khu vực nhiều dấu vết” không nên được trình bày như bảo đảm tìm thấy vật phẩm nếu nó chỉ là khả năng.
- Lặp lại một thất bại chưa đủ chứng minh luật đổi; cần dữ liệu của đúng bản dựng và điều kiện thực hiện.

Không cần công khai mọi cách lấy mẫu để giải thích một hành động. Tuy nhiên, giao diện không nên diễn đạt điều bất định như kết quả chắc chắn, hoặc biến một quy tắc cố định thành một lời giải thích ngẫu nhiên để che lỗi.

### 2.4. Không được biết khác với chưa chú ý

“Người chơi chưa đọc lời giải” và “hệ thống không cấp lời giải cho người chơi” là hai điều khác nhau. Khi nghiệm thu lớp che thông tin, không thể chỉ nhìn màn hình rồi kết luận bí mật được bảo toàn.

Ví dụ, ô bị sương che nhưng tooltip, âm báo, danh sách chọn mục tiêu hoặc dữ liệu gửi xuống máy khách có thể đã chứa loại ô. Trong một nguyên mẫu chơi đơn, điều này có thể làm hỏng thử nghiệm khám phá. Trong một game nhiều người, cần thiết kế thêm ranh giới dữ liệu và nguồn xác nhận, không chỉ che bằng một lớp hình ảnh.

## 3. Quyết định điều gì cần được biết trước lựa chọn

Không có một công thức buộc mọi game phải công bố mọi điều. Thay vào đó, hãy viết rõ **hợp đồng thông tin**: người chơi được kỳ vọng biết gì để lựa chọn, cái gì phải tự tìm và thông tin nào chỉ xuất hiện sau hành động.

### 3.1. Bảng hợp đồng thông tin

Một bản thiết kế có thể dùng bảng sau cho từng cơ chế quan trọng:

| Hạng mục | Nội dung phải chốt |
| --- | --- |
| Người nhận | Một người chơi, đồng đội, tất cả người chơi hay người quan sát? |
| Trước hành động | Mục tiêu, điều kiện hợp lệ, chi phí và mức chắc chắn của kết quả |
| Chưa được biết | Dữ kiện cụ thể nào vẫn bị che? |
| Điều kiện tiết lộ | Đến gần, quét, thực hiện hành động, nhận sự kiện hay kết thúc phiên? |
| Sau tiết lộ | Thông tin có được lưu lại, chia sẻ hoặc có thể mất hiệu lực không? |
| Khi thất bại | Người chơi nhận lời giải thích tới mức nào? |
| Kênh tương đương | Người không dùng màu, âm thanh hoặc một kiểu điều khiển nhận thông tin ra sao? |
| Bằng chứng | Ca thử nào chứng minh hệ thống thực hiện đúng chính sách này? |

Ví dụ với thao tác quét: chi phí và miền mục tiêu là thông tin công khai; loại ô là thông tin ẩn; kết quả quét được lưu đến hết phiên; một mục tiêu đã được quét không được tiêu pin lần nữa theo luật của bản này.

### 3.2. Chi phí khó hoàn tác cần được truyền đạt đúng lúc

Nếu một hành động làm mất tài nguyên hiếm, đổi trạng thái lâu dài hoặc chốt kết quả phiên, người chơi cần đủ thông tin về **loại hậu quả đã được cam kết** trước khi thực hiện. Điều này không nhất thiết bao gồm đáp án của câu đố.

Trong game khám phá, có thể nói: “Bước vào một ô chưa biết có thể mất 1 lá chắn.” Câu đó giữ bí mật vị trí nguy hiểm nhưng cho biết rủi ro. Nếu thực tế có ô lấy toàn bộ lá chắn mà không có quy tắc hoặc dấu hiệu phân biệt, mô tả trên không còn đủ để giải thích hệ thống.

Xác nhận lại cũng phải có chọn lọc. Nếu mọi bước đều mở hộp thoại, nhịp chơi bị đứt. Có thể:

- Dạy một lần ở khu vực an toàn và cho xem lại luật.
- Hiển thị chi phí ngay trên nút hoặc cạnh con trỏ.
- Chỉ xác nhận cho lựa chọn không thể hoàn tác hoặc khác biệt rõ với hành động thông thường.
- Thể hiện trạng thái “chưa biết” đúng nghĩa, thay vì dùng biểu tượng khiến người chơi tưởng đó là “an toàn”.

### 3.3. Giữ bí mật nhưng không thay luật sau lựa chọn

Một tình huống gây bất ngờ có thể đến từ thông tin chưa biết. Nó không cần đến việc hệ thống tùy tiện đổi điều kiện sau khi người chơi đã quyết định.

Nếu trò chơi có sự kiện làm thay đổi quy tắc, hãy đặc tả thời điểm thay đổi, dấu hiệu chuyển chế độ và phần nào của luật vẫn giữ nguyên. “Màn này đang có gió mạnh: mỗi lần đi về hướng đông tốn hai lượt” là một chế độ có thể truyền đạt. “Nút vẫn ghi một lượt nhưng đôi lúc bị trừ hai mà không có tín hiệu” là một hợp đồng không nhất quán.

Khi người chơi có thể chọn mức hỗ trợ, phần hỗ trợ cần nói rõ nó thay đổi thông tin hay thay đổi luật. Hiện đường gợi ý, thêm lượt và giảm thiệt hại là ba can thiệp khác nhau. Không nên gộp tất cả thành một tùy chọn mơ hồ rồi so sánh kết quả thử như thể các phiên có cùng điều kiện.

## 4. Truyền đạt luật theo vòng quyết định

Một quy tắc nên xuất hiện ở nơi nó giúp người chơi hành động, không chỉ ở nơi đội phát triển có chỗ trống để đặt chữ.

```mermaid
flowchart TD
    A["Xác định điều người chơi cần quyết định"] --> B["Tách luật công khai và dữ kiện còn ẩn"]
    B --> C["Trình bày mục tiêu và chi phí trước lựa chọn"]
    C --> D["Người chơi hành động hoặc dò xét"]
    D --> E["Hệ thống xác nhận hành động hợp lệ"]
    E --> F["Cập nhật trạng thái và quyền được biết"]
    F --> G["Phản hồi kết quả bằng kênh phù hợp"]
    G --> H["Lưu điều đã học để quyết định tiếp"]
    H --> D
    G --> I["Quan sát chỗ người chơi hiểu sai"]
    I --> C
```

### 4.1. Trước hành động: chỉ rõ miền lựa chọn

Một tín hiệu hữu ích trả lời được: “Tôi có thể làm gì ở đây, với giá nào?”

- Nhãn “Quét: 1 pin + 1 lượt” cụ thể hơn nhãn “Dùng”.
- Ô có dấu `?` cùng chú giải “Chưa được khám phá” rõ hơn việc tô tối mà không giải thích.
- Nút bị vô hiệu hóa nên có lý do có thể tiếp cận: “Hết pin”, “Chỉ quét ô kề” hoặc “Ô này đã được biết”.
- Con trỏ chọn mục tiêu phải dựa trên thông tin đã được phép công khai.

Điểm cuối dễ bị bỏ sót: nếu nút quét chỉ sáng khi dưới lớp sương có vật phẩm, bản thân trạng thái sáng đã trở thành một kênh tiết lộ. Hệ thống chưa cần hiển thị tên vật phẩm để bí mật bị lộ.

### 4.2. Trong hành động: phân biệt ý định và xác nhận

Hiệu ứng bấm nút chỉ xác nhận thiết bị đã nhận thao tác; nó chưa chứng minh luật đã chấp nhận yêu cầu. Nếu một lệnh bị từ chối, không nên trừ tài nguyên hoặc phát âm thanh như thể hành động đã thành công, trừ khi luật quy định rõ phí thử thất bại.

Với xử lý có độ trễ, các trạng thái “đã yêu cầu”, “đang chờ” và “đã được xác nhận” nên có nghĩa riêng. Không thông báo đã khám phá ô trước khi có kết quả xác nhận. Bài này dùng mô hình đồng bộ để tập trung vào luật thông tin, nhưng sự phân biệt ý định–kết quả vẫn cần giữ khi chuyển sang nhiều người.

### 4.3. Sau hành động: giải thích đúng phần được biết

Phản hồi cần nối hành động với kết quả:

- “Đã quét `(1, 0)`: nguy hiểm. Còn 1 pin, 7 lượt.”
- “Không quét: mục tiêu không kề vị trí hiện tại. Không mất pin hoặc lượt.”
- “Bước vào ô nguy hiểm: mất 1 lá chắn. Vị trí ô đã được ghi trên bản đồ.”

Tránh thông báo quá chung như “Thất bại” nếu người chơi cần phân biệt hết tài nguyên, chọn sai mục tiêu và chạm giới hạn lượt. Cũng không bổ sung dữ kiện trái chính sách tiết lộ. Ví dụ “không thể quét vì ô đó không có phần thưởng” đã làm lộ loại ô, trong khi lý do hợp lệ có thể chỉ là “ngoài phạm vi quét”.

### 4.4. Nhiều kênh nhưng cùng một ý nghĩa

Một cảnh báo bằng màu nên có thêm biểu tượng hoặc nhãn; âm thanh chứa thông tin quan trọng cần một cách thể hiện thay thế phù hợp. Đây là hướng thiết kế mà XAG 103 trình bày cho tín hiệu hình ảnh và âm thanh. Không nên coi việc thêm màu thứ hai là đã giải quyết mọi rào cản giác quan. [XAG 103: Additional cues](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-103-additional-cues).

Mục tiêu là giữ **ý nghĩa tương đương**. Nếu âm thanh nói chính xác hướng nguy hiểm, bản thay thế chỉ nhấp nháy “có gì đó” có thể cung cấp ít thông tin hơn. Ngược lại, văn bản thay thế không nên vô tình nêu tọa độ chính xác mà người dùng âm thanh chỉ được biết một vùng rộng, trừ khi đó là mức hỗ trợ đã được lựa chọn rõ ràng.

Khi có nhiều ngôn ngữ, ưu tiên một thông điệp có cấu trúc như `SCAN_COST(pin=1, turn=1)` rồi chuyển thành câu của ngôn ngữ hiện tại. Cách tổ chức này giúp đối chiếu ý nghĩa giữa giao diện và luật; không tự bảo đảm bản dịch đúng. Tài liệu Godot về quốc tế hóa là một ví dụ chính thức cho quản lý bản dịch và kiểm tra cách hiển thị theo ngôn ngữ. [Godot: Internationalizing games](https://docs.godotengine.org/en/stable/tutorials/i18n/internationalizing_games.html).

## 5. Ví dụ hoàn chỉnh: hợp đồng thông tin của “Đường sương”

Đây là nguyên mẫu tự xây dựng để minh họa, không phải đặc tả của một game thương mại. Ta muốn người chơi cân nhắc giữa tiến nhanh và dùng một phần lượt để tìm hiểu nguy hiểm.

### 5.1. Luật công khai và dữ kiện ẩn

Bản đồ là lưới rộng 4 ô, cao 3 ô. Tọa độ `(0, 0)` ở góc trên trái; X tăng sang phải, Y tăng xuống. Người chơi bắt đầu ở `(0, 0)`, có 2 lá chắn, 2 pin và tối đa 8 hành động hợp lệ. Đích `(3, 2)` được công khai là an toàn.

| Nội dung | Người chơi được biết trước phiên |
| --- | --- |
| Di chuyển | Một bước lên/xuống/trái/phải trong lưới tốn 1 lượt |
| Nguy hiểm | Mỗi lần bước vào ô nguy hiểm mất 1 lá chắn, kể cả quay lại ô đã biết |
| Quét | Quét một ô kề chưa biết tốn 1 pin và 1 lượt; không di chuyển, không gây mất lá chắn |
| Kết quả quét | Nêu đúng loại ô và giữ thông tin đó đến hết phiên |
| Đầu vào bị từ chối | Không mất lượt, pin hoặc lá chắn; không tiết lộ loại ô chưa biết |
| Kết thúc | Hết lá chắn thì thua; nếu còn lá chắn và tới đích thì thắng; nếu chưa tới đích mà dùng hết 8 lượt thì thua |
| Sau kết thúc | Không nhận thêm hành động thay đổi phiên; không tự mở toàn bản đồ |

Vị trí nguy hiểm cố định trong bản kiểm chứng là `(1, 0)` và `(2, 1)`. Đây là dữ liệu cho người xây và kiểm thử; màn hình người chơi không được nhận hai tọa độ đó từ đầu. Các ô khác an toàn. Thông báo mở đầu chỉ cần nói có ô nguy hiểm, không hứa số lượng nếu thiết kế chưa chọn công khai số lượng.

Một giao diện tối thiểu cần có:

- Mục tiêu: “Đến `(3, 2)` trong 8 hành động hợp lệ, còn ít nhất 1 lá chắn.”
- Bộ đếm riêng cho lượt, lá chắn và pin.
- Bản đồ với `?` cho ô chưa biết, ký hiệu kèm chú giải cho an toàn/nguy hiểm/đích.
- Nút xem lại luật quét, di chuyển và ưu tiên kết thúc.
- Nhật ký kết quả đã được xác nhận, không chứa dữ liệu thế giới chưa tiết lộ.

### 5.2. Lõi luật JavaScript tự chứa

Lưu đoạn mã thành `duong-suong.js` và chạy bằng Node.js. Mã dùng API JavaScript phổ biến, không cần gói phụ thuộc. Đây là mô hình luật và đầu ra thông tin, không phải giao diện đồ họa.

`view()` tạo dữ liệu được phép trình bày; giao diện không nhận nguyên trạng thái nội bộ. Trong ví dụ một tiến trình này, người đọc mã vẫn thấy bản đồ bí mật. Vì vậy, đoạn mã **không phải cơ chế chống xem dữ liệu trên máy khách**. Nếu game cần giữ bí mật trước một máy khách có thể kiểm tra mã, dữ kiện đó phải được giữ ở nguồn có thẩm quyền và chỉ gửi phần đã được cấp quyền biết.

```javascript
"use strict";

const RULES = Object.freeze({
  width: 4,
  height: 3,
  maxActions: 8,
  initialShields: 2,
  initialBatteries: 2,
  scanActionCost: 1,
  scanBatteryCost: 1,
  goalX: 3,
  goalY: 2
});

const DIRECTIONS = new Map([
  ["up", [0, -1]], ["down", [0, 1]],
  ["left", [-1, 0]], ["right", [1, 0]]
]);
const HAZARDS = new Set(["1,0", "2,1"]);
const key = (x, y) => `${x},${y}`;
const inside = (x, y) =>
  Number.isInteger(x) && Number.isInteger(y) &&
  x >= 0 && x < RULES.width && y >= 0 && y < RULES.height;

function terrainAt(x, y) {
  if (x === RULES.goalX && y === RULES.goalY) return "goal";
  return HAZARDS.has(key(x, y)) ? "hazard" : "safe";
}

function start() {
  return {
    x: 0, y: 0,
    shields: RULES.initialShields,
    batteries: RULES.initialBatteries,
    usedActions: 0,
    phase: "playing",
    known: { "0,0": "safe", "3,2": "goal" }
  };
}

function view(state) {
  const tiles = [];
  for (let y = 0; y < RULES.height; y += 1) {
    for (let x = 0; x < RULES.width; x += 1) {
      tiles.push({ x, y, type: state.known[key(x, y)] ?? "unknown" });
    }
  }
  return {
    position: { x: state.x, y: state.y },
    shields: state.shields,
    batteries: state.batteries,
    actionsLeft: RULES.maxActions - state.usedActions,
    phase: state.phase,
    tiles
  };
}

function reject(state, code) {
  return { state, events: [{ code }] };
}

function finish(state, events) {
  let reason = null;
  if (state.shields <= 0) {
    state.phase = "lost";
    reason = "NO_SHIELDS";
  } else if (state.x === RULES.goalX && state.y === RULES.goalY) {
    state.phase = "won";
    reason = "GOAL_REACHED";
  } else if (state.usedActions >= RULES.maxActions) {
    state.phase = "lost";
    reason = "NO_ACTIONS";
  }
  if (reason !== null) events.push({ code: "ENDED", outcome: state.phase, reason });
  return { state, events };
}

function apply(state, action) {
  if (state.phase !== "playing") return reject(state, "SESSION_ENDED");
  if (action === null || typeof action !== "object") {
    return reject(state, "INVALID_ACTION");
  }

  if (action.type === "MOVE") {
    const direction = DIRECTIONS.get(action.direction);
    if (direction === undefined) return reject(state, "INVALID_DIRECTION");
    const x = state.x + direction[0];
    const y = state.y + direction[1];
    if (!inside(x, y)) return reject(state, "OUTSIDE_BOARD");

    const tile = terrainAt(x, y);
    const next = { ...state, known: { ...state.known } };
    next.x = x;
    next.y = y;
    next.usedActions += 1;
    next.known[key(x, y)] = tile;
    const events = [{ code: "MOVED", x, y, tile }];
    if (tile === "hazard") {
      next.shields -= 1;
      events.push({ code: "SHIELD_LOST", amount: 1, x, y });
    }
    return finish(next, events);
  }

  if (action.type === "SCAN") {
    const { x, y } = action;
    if (!inside(x, y)) return reject(state, "OUTSIDE_BOARD");
    if (Math.abs(x - state.x) + Math.abs(y - state.y) !== 1) {
      return reject(state, "NOT_ADJACENT");
    }
    if (Object.hasOwn(state.known, key(x, y))) {
      return reject(state, "ALREADY_KNOWN");
    }
    if (state.batteries < RULES.scanBatteryCost) {
      return reject(state, "NO_BATTERY");
    }

    const tile = terrainAt(x, y);
    const next = { ...state, known: { ...state.known } };
    next.batteries -= RULES.scanBatteryCost;
    next.usedActions += RULES.scanActionCost;
    next.known[key(x, y)] = tile;
    return finish(next, [{ code: "SCANNED", x, y, tile }]);
  }

  return reject(state, "INVALID_ACTION");
}

function check(condition, label) {
  if (!condition) throw new Error(label);
}

let state = start();
const tileAt = (snapshot, x, y) =>
  snapshot.tiles.find(tile => tile.x === x && tile.y === y).type;
check(tileAt(view(state), 1, 0) === "unknown", "Initial hazard must be hidden");
check(tileAt(view(state), 3, 2) === "goal", "Goal is public");

const invalid = apply(state, { type: "SCAN", x: 2, y: 1 });
check(invalid.state === state, "Rejected scan must not mutate state");
check(invalid.events[0].code === "NOT_ADJACENT", "Public rejection reason");

state = apply(state, { type: "SCAN", x: 1, y: 0 }).state;
check(state.shields === 2, "Scanning is not entering");
check(state.batteries === 1 && state.usedActions === 1, "Scan costs");
check(tileAt(view(state), 1, 0) === "hazard", "Scanned hazard stays known");
check(tileAt(view(state), 2, 1) === "unknown", "Other hazard stays hidden");

for (const direction of ["down", "right", "down", "right", "right"]) {
  state = apply(state, { type: "MOVE", direction }).state;
}
check(state.phase === "won", "Expected route reaches goal");
check(state.usedActions === 6 && state.shields === 2, "Expected route costs");
check(tileAt(view(state), 2, 1) === "unknown", "Winning does not reveal all cells");

const afterEnd = apply(state, { type: "MOVE", direction: "left" });
check(afterEnd.state === state, "No state changes after end");
console.log(JSON.stringify(view(state), null, 2));
console.log("PASS: public costs, hidden cells, reveal, route and terminal state");
```

Mã giả định `state` được tạo và quản lý trong lõi luật, không lấy một đối tượng trạng thái tùy ý do người chơi gửi làm nguồn đáng tin. Kiểm tra dữ liệu mạng, lưu phiên và phục hồi tiến độ thuộc phần triển khai rộng hơn, không được suy ra là đã hoàn thành chỉ vì các kiểm tra trong ví dụ chạy qua.

### 5.3. Dấu vết đầu-cuối của một lượt chơi

| Bước | Hành động | Vị trí sau bước | Lượt đã dùng | Pin | Lá chắn | Thông tin mới |
| --- | --- | --- | ---: | ---: | ---: | --- |
| 0 | Bắt đầu | `(0, 0)` | 0 | 2 | 2 | Điểm đầu an toàn và đích công khai |
| 1 | Quét `(1, 0)` | `(0, 0)` | 1 | 1 | 2 | Ô `(1, 0)` nguy hiểm |
| 2 | Xuống | `(0, 1)` | 2 | 1 | 2 | Ô `(0, 1)` an toàn |
| 3 | Phải | `(1, 1)` | 3 | 1 | 2 | Ô `(1, 1)` an toàn |
| 4 | Xuống | `(1, 2)` | 4 | 1 | 2 | Ô `(1, 2)` an toàn |
| 5 | Phải | `(2, 2)` | 5 | 1 | 2 | Ô `(2, 2)` an toàn |
| 6 | Phải | `(3, 2)` | 6 | 1 | 2 | Kết quả thắng; ô chưa khám phá vẫn bị che |

Đường đi này là dữ liệu kiểm chứng cho người viết, không phải lời giải phải đưa vào hướng dẫn mở đầu. Người chơi có thể lựa chọn một đường khác, chịu rủi ro hoặc dùng pin ở vị trí khác.

### 5.4. Vì sao thiết kế có những ranh giới này?

1. **Công khai chi phí, giữ ẩn vị trí:** quyết định dùng pin có nghĩa vì nó cạnh tranh với ngân sách lượt. Nếu chỉ báo phí sau lần dùng đầu, ta đang thử khả năng đoán một chi phí chưa được biết, không chỉ thử quyết định khám phá.
2. **Tách quét khỏi bước vào:** quét cho kiến thức nhưng không gây thiệt hại. Nếu hai hành động có cùng hình ảnh mà khác hậu quả, giao diện phải giữ tên và phản hồi đủ phân biệt.
3. **Lưu điều đã biết:** người chơi không phải ghi lại tọa độ trên giấy để bù một giao diện quên kết quả. Nếu game khác chủ đích thử trí nhớ, cần định nghĩa chế độ đó riêng thay vì vô tình xóa kiến thức khi đóng bảng bản đồ.
4. **Lý do từ chối không xem dữ liệu ẩn:** kiểm tra ngoài lưới, không kề và đã biết trước khi gọi `terrainAt`. Một lần chọn sai không trở thành công cụ dò bí mật miễn phí.
5. **Chốt kết quả trước hành động tiếp theo:** người chơi không thể gửi thêm lệnh để kéo dài ván đã thua hoặc nhận hai kết quả khác nhau cho cùng một lượt kết thúc.

### 5.5. Những nhánh biên phải đọc đúng

- **Quay lại nguy hiểm đã biết:** đi phải từ đầu mất 1 lá chắn; đi trái về đầu; đi phải lần nữa mất lá chắn còn lại và thua. “Đã được biết” không biến ô đó thành an toàn.
- **Quét lại ô đã biết:** bị từ chối, không mất tài nguyên. Thông báo dựa trên lịch sử được biết, không dựa vào việc ô đó thực chất nguy hiểm hay không.
- **Tới đích đúng hành động thứ tám:** thắng nếu còn lá chắn, vì kiểm tra đạt đích đứng trước kiểm tra hết hành động.
- **Dùng lần quét hợp lệ làm hành động thứ tám:** vẫn nhận kết quả quét, nhưng sau đó thua vì chưa tới đích. Giao diện có thể cảnh báo “Còn 1 lượt; quét không di chuyển”, không cần làm lộ bản đồ.
- **Sau thắng hoặc thua:** lệnh mới chỉ nhận `SESSION_ENDED`; không tiêu tài nguyên và không tiết lộ thêm ô.

Những quy tắc này phải được thống nhất trong mô tả và mã. Không nên viết hướng dẫn theo ý định ban đầu rồi để thứ tự `if` quyết định một kết quả khác ở biên.

## 6. Kiểm chứng cả điều được nói và điều không được nói

### 6.1. Kiểm tra tính đúng của thông báo

Một ca thử nên ghi ít nhất:

- Trạng thái trước và thông tin người chơi đã được biết.
- Lệnh hoặc thao tác được gửi.
- Kết quả xác nhận, chi phí thực tế và trạng thái sau.
- Thông báo nào được hiển thị cho người chơi, trên kênh nào.
- Có thêm dữ kiện ẩn nào bị tiết lộ ngoài chính sách hay không.

“Có hiện thông báo” là điều kiện quá yếu. Với quét, cần so sánh cả số pin, số lượt và loại ô được mở. Với lệnh bị từ chối, cần kiểm tra tài nguyên không thay đổi và thông báo không vô tình chứa kết quả mà hành động chưa được phép xem.

### 6.2. So sánh hai thế giới chưa thể phân biệt

Một cách thử hữu ích là tạo hai bản đồ chỉ khác ở một ô chưa được biết. Trước khi có hành động được phép tiết lộ ô đó, phần trình bày công khai của hai trạng thái nên giống nhau theo hợp đồng đã chọn.

Ví dụ, ô `(2, 1)` là an toàn trong bản A và nguy hiểm trong bản B, còn mọi dữ kiện đã được biết đều giống nhau. Tại thời điểm đầu phiên:

- Nhãn ô đều phải là “chưa biết”.
- Tên, tooltip và khả năng chọn quét không được khác chỉ vì loại ô bị ẩn.
- Một lệnh quét từ quá xa đều bị từ chối bởi điều kiện khoảng cách.

Sau khi quét hợp lệ, hai kết quả **được phép khác nhau**. Kiểm tra này không yêu cầu thế giới khác nhau phải tạo cùng tương lai; nó kiểm tra rằng việc khác nhau chỉ xuất hiện vào đúng lúc mà luật cho phép người chơi nhận ra.

Với game nhiều người, còn phải lặp theo từng người nhận. Dữ kiện của người A không tự trở thành dữ kiện của người B chỉ vì cả hai đang cùng một phòng. Người quan sát và bản phát lại có thể có quyền khác, cần đặc tả riêng.

### 6.3. Chơi thử để tìm sự hiểu sai

Đề nghị người thử giải thích hành động tiếp theo bằng lời trước khi bấm: “Bạn nghĩ quét sẽ tốn gì? Bạn dự đoán nhận được thông tin nào?” Sau hành động, hỏi họ hiểu thông báo ra sao. Không sửa ngay mọi câu trả lời trong lúc đang thu quan sát, trừ khi cần bảo đảm an toàn của phiên thử; nếu có trợ giúp, hãy ghi lại.

Một mẫu ghi nhận gọn:

| Quan sát | Giả thuyết cần kiểm tra | Thử sửa có kiểm soát |
| --- | --- | --- |
| Ba người mới nói quét miễn phí lượt | Nhãn chỉ hiện pin nên chi phí lượt bị bỏ sót | Thêm “+ 1 lượt”, giữ nguyên luật và bản đồ |
| Người chơi xem ô tối như ô trống an toàn | Kiểu trình bày “chưa biết” thiếu chú giải | Thêm dấu `?` và nhãn, thử lại với người chưa biết bản đồ |
| Người chơi lại bước vào nguy hiểm và ngạc nhiên mất lá chắn | Câu hướng dẫn bị hiểu là chỉ phạt lần đầu | Sửa thành “mỗi lần bước vào”, thêm ca minh họa quay lại |

Các con số trong bảng là tình huống minh họa, không phải kết quả nghiên cứu đã thực hiện. Một nhóm thử nhỏ giúp phát hiện vấn đề, không đủ để khẳng định mọi người chơi đều hiểu hoặc không hiểu cùng một điều.

## Lỗi thường gặp và cách sửa

| Nhầm lẫn | Vì sao gây sai thiết kế | Hướng xử lý |
| --- | --- | --- |
| Gọi mọi dữ liệu không hiện trên HUD là luật ẩn | Lẫn trạng thái, nội dung và cách cài đặt; khó chốt thứ cần hướng dẫn | Viết riêng luật, dữ kiện, quyền được biết và mô hình hiểu |
| Dùng một đoạn hướng dẫn dài để thay mọi phản hồi | Người chơi khó nối lỗi hiện tại với một câu đã đọc từ đầu | Cho xem lại luật, kèm phản hồi ngắn đúng ngữ cảnh |
| Chỉ che sprite nhưng gửi toàn bộ bản đồ xuống phần hiển thị | Tooltip, bộ lọc hoặc logic nút có thể đọc được dữ liệu bí mật | Tạo mô hình quan sát theo người nhận, không truyền nguyên đối tượng trạng thái |
| Coi một lần bấm bị từ chối là cơ hội hợp lý để lộ kết quả | Lệnh sai trở thành cách dò không trả giá | Quy định rõ lý do được công khai và kiểm tra trước khi đọc nội dung ẩn |
| Giấu chi phí rồi giải thích rằng bất ngờ là chủ đích | Người thử không thể phân biệt rủi ro được chọn với quy tắc vừa bị phát hiện | Xác định phần khám phá mong muốn và cái giá của hiểu sai; báo đúng loại chi phí |
| Dịch từng từ nhưng đổi nghĩa “mỗi lần” thành “lần đầu” | Các ngôn ngữ dạy hai luật khác nhau | Đối chiếu bản dịch bằng ca thử có cùng trạng thái và cùng hành động |

## Bài thực hành

### Bài 1. Phân loại điều còn chưa biết

Một nguyên mẫu có các phát biểu sau:

A. Người chơi có thể mở một rương bằng 1 chìa khóa.

B. Rương bên trái hiện chứa một mảnh bản đồ.

C. Sau mỗi nhóm ba rương được mở trong cùng phiên, thời gian đã dùng được cộng thêm 10 giây, nhưng giao diện chỉ nói “mỗi rương tốn 1 chìa khóa”.

D. Người chơi đã nhìn thấy biểu tượng có gạch chéo nhưng cho rằng đó là lỗi đồ họa.

E. Mã lưu danh sách rương bằng `Map` thay vì mảng.

Phân loại từng phát biểu thành luật, trạng thái, cách truyền đạt/mô hình hiểu hoặc chi tiết triển khai. Với C, nêu hai phương án thiết kế khác nhau thay vì chỉ thêm một lời giải thích sau khi người chơi đã bị tính phí.

### Bài 2. Đọc dấu vết mà không làm lộ bản đồ

Dùng nguyên luật “Đường sương”, bắt đầu từ trạng thái mới. Thực hiện lần lượt:

1. Quét `(2, 1)`.
2. Quét `(1, 0)`.
3. Quét lại `(1, 0)`.
4. Đi phải.
5. Đi trái.
6. Đi phải.
7. Quét `(0, 1)`.

Nộp bảng vị trí, pin, lá chắn, lượt đã dùng và trạng thái sau từng lệnh. Ghi rõ sự kiện ở bước 1 và bước 7 có được phép tiết lộ loại ô hay không, cùng lý do.

### Bài 3. Truyền đạt cùng luật trên hai kênh

Ở màn khám phá, người chơi được biết: “Một lần quét hợp lệ tốn 1 pin và 1 lượt. Chỉ quét một ô kề chưa biết. Ô nguy hiểm được biết sau quét, không gây mất lá chắn khi quét.” Hiện giao diện chỉ có nút hình con mắt đổi màu, một tiếng bíp và dòng “Xong”.

Thiết kế lại ba thời điểm: trước quét, đang chờ kết quả và sau kết quả. Nộp nhãn nút, thông báo kết quả cho một ô nguy hiểm, thông báo khi quét ô đã biết, và một cách thể hiện thay thế khi người chơi không dùng âm thanh hoặc không phân biệt được màu. Không được tiết lộ loại những ô chưa quét.

### Bài 4. Thiết kế bảng nghiệm thu cho hai thế giới

Một bài thử riêng có lưới rộng 3 ô, cao 2 ô; đầu `(0, 0)`, đích công khai `(2, 1)`. Mỗi bản bắt đầu với 2 lá chắn, 1 pin, 0 lượt dùng và tối đa 4 hành động hợp lệ. Ngoài đầu và đích, các ô đều chưa biết. Bản A có ô nguy hiểm `(1, 0)`; bản B có ô ấy an toàn. Tất cả ô khác đều an toàn. Bản đồ không thay đổi trong phiên.

Quét một ô kề chưa biết tốn 1 pin và 1 lượt, công bố loại ô mà không gây mất lá chắn; lần quét bị từ chối không tốn gì. Thứ tự kiểm tra là: phiên còn chơi → tọa độ trong lưới → kề → chưa biết → đủ pin. Đi vào một ô kề tốn 1 lượt, công bố ô đó và mất 1 lá chắn nếu nguy hiểm. Hết lá chắn thì thua; nếu còn lá chắn và tới đích thì thắng; nếu chưa tới đích mà dùng hết 4 lượt thì thua.

Thực hiện độc lập trên A và B: quét `(2, 0)` → quét `(1, 0)` → quét lại `(1, 0)` → đi phải. Nộp:

1. Bảng sau mỗi lệnh gồm vị trí, pin, lá chắn, lượt dùng, kết quả và thông tin mới được phép hiển thị.
2. Hai thời điểm mà dữ liệu công khai của A và B bắt buộc giống nhau, cùng thời điểm đầu tiên được phép khác.
3. Một tiêu chí nghiệm thu bắt được lỗi nút quét sáng theo loại ô ẩn, và một tiêu chí bắt được lỗi quét lại khi pin đã hết. Không dùng bản đồ thật làm dữ liệu đầu vào trực tiếp cho tooltip.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

**Bài 1.** A là luật chi phí và điều kiện hành động. B là trạng thái ẩn của nội dung rương. C là luật phụ đang không được truyền đạt đầy đủ, đồng thời tạo khoảng cách giữa mô tả và hành vi. D là dữ kiện về cách truyền đạt và mô hình hiểu, chưa đủ chứng minh bản thân luật sai. E là chi tiết triển khai nếu không đổi hành vi công khai.

Với C, có thể bỏ phí bổ sung để giữ đúng hợp đồng “1 chìa khóa”; hoặc chọn cơ chế cộng 10 giây vào thời gian đã dùng sau mỗi nhóm ba rương, công khai trước lựa chọn bằng bộ đếm và mô tả đúng thời điểm. Nếu chủ đích là khám phá cơ chế bí mật, cần thiết kế dấu hiệu, cơ hội suy luận và cái giá thử phù hợp, đồng thời không để câu chữ hứa một chi phí đầy đủ trái thực tế. Phương án này phải được thử như một trải nghiệm khác, không coi là cách chữa mọi lỗi thông tin.

**Bài 2.**

| Lệnh | Vị trí | Pin | Lá chắn | Lượt dùng | Trạng thái |
| --- | --- | ---: | ---: | ---: | --- |
| Ban đầu | `(0, 0)` | 2 | 2 | 0 | `playing` |
| Quét `(2, 1)` | `(0, 0)` | 2 | 2 | 0 | `playing` |
| Quét `(1, 0)` | `(0, 0)` | 1 | 2 | 1 | `playing` |
| Quét lại `(1, 0)` | `(0, 0)` | 1 | 2 | 1 | `playing` |
| Phải | `(1, 0)` | 1 | 1 | 2 | `playing` |
| Trái | `(0, 0)` | 1 | 1 | 3 | `playing` |
| Phải | `(1, 0)` | 1 | 0 | 4 | `lost` |
| Quét `(0, 1)` | `(1, 0)` | 1 | 0 | 4 | `lost` |

Bước 1 trả `NOT_ADJACENT`, không đọc và tiết lộ loại ô đích. Bước 7 trả `SESSION_ENDED`, không quét và không tiết lộ thêm dữ kiện. Bước 3 là `ALREADY_KNOWN`, không tốn pin/lượt. Việc biết `(1, 0)` nguy hiểm không bảo vệ khỏi thiệt hại ở lần bước vào thứ hai.

**Bài 3.** Một phương án: trước thao tác hiển thị “Quét: 1 pin + 1 lượt” và chú giải ô `?`. Khi gửi yêu cầu hiển thị “Đang chờ kết quả quét `(1, 0)`”, không trừ tài nguyên theo một kết quả tự dự đoán. Khi xác nhận, hiển thị biểu tượng nguy hiểm kèm chữ “Nguy hiểm tại `(1, 0)`”, cập nhật bộ đếm và ghi nhật ký; âm thanh là kênh bổ sung. Với ô đã biết, thông báo “Ô này đã được khám phá. Không mất pin hoặc lượt.” Nếu nút không khả dụng, lý do phải có cách đọc hoặc xem lại, không chỉ dựa vào màu. Kênh thay thế giữ nguyên tọa độ và loại ô đã được cấp quyền biết, không kể thêm vị trí ô nguy hiểm khác.

**Bài 4.** Trạng thái đầu ở cả hai bản là `(0, 0)`, pin 1, lá chắn 2, lượt 0, còn chơi; chỉ đầu và đích đã biết.

| Lệnh | Vị trí A/B | Pin A/B | Lá chắn A/B | Lượt A/B | Kết quả và quyền tiết lộ |
| --- | --- | --- | --- | --- | --- |
| Quét `(2, 0)` | `(0, 0)` / `(0, 0)` | 1 / 1 | 2 / 2 | 0 / 0 | Cùng từ chối do không kề; không nêu loại ô |
| Quét `(1, 0)` | `(0, 0)` / `(0, 0)` | 0 / 0 | 2 / 2 | 1 / 1 | Hợp lệ; A công bố nguy hiểm, B công bố an toàn; không mất lá chắn |
| Quét lại `(1, 0)` | `(0, 0)` / `(0, 0)` | 0 / 0 | 2 / 2 | 1 / 1 | Cùng từ chối do đã biết; không trừ thêm pin/lượt |
| Đi phải | `(1, 0)` / `(1, 0)` | 0 / 0 | 1 / 2 | 2 / 2 | A mất 1 lá chắn, B không mất; cả hai vẫn còn chơi |

Trước lệnh đầu tiên và sau lệnh không kề đầu tiên, hai mô hình quan sát phải giống nhau: vị trí, tài nguyên, các ô đã biết và các ô `?` không khác. Khác biệt được phép xuất hiện sau lần quét hợp lệ, vì chính hành động ấy cấp quyền biết loại ô. Sau đó bản đồ và nhật ký có thể khác nhau ở ô đã quét, nhưng không được tiết lộ thêm ô khác.

Tiêu chí thứ nhất: khi hai bản chỉ khác dữ liệu chưa được cấp quyền biết, nhãn, tooltip và trạng thái khả dụng của nút trên cùng ô kề chưa biết phải giống nhau; nút quyết định từ điều kiện công khai như khoảng cách, pin và lịch sử đã biết, không từ loại ô. Tiêu chí thứ hai: ở cả A và B, quét lại ô đã biết khi pin 0 phải nhận lý do “Ô đã được khám phá”, đúng ưu tiên kiểm tra, không trừ lượt và không đổi trạng thái. Nếu giao diện chọn hiện tất cả lý do không khả dụng thay vì lý do đầu, đó phải là hợp đồng khác được quy định và kiểm tra nhất quán; không tự đổi ưu tiên trong bài thử này.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao “ô này chưa được vẽ” không đủ chứng minh thông tin về ô vẫn bị ẩn?
2. Người chơi biết chính xác quy tắc lấy mẫu nhưng chưa biết kết quả tiếp theo: đó là luật ẩn hay bất định về kết quả? Vì sao?
3. Khi nào giữ một cơ chế chưa được giải thích có thể phục vụ khám phá, và điều gì khiến nó khác với một lỗi truyền đạt chi phí?
4. Nếu một tooltip nói “không quét vì ô đó an toàn” khi chưa có quét hợp lệ, hệ thống đã vi phạm điều gì dù không mất pin?
5. Thêm văn bản bên cạnh một cảnh báo bằng màu đã bảo đảm mọi người dùng tiếp cận được chưa? Nêu một việc vẫn cần kiểm tra.
6. Vì sao thử lại bản dịch bằng cùng trạng thái và hành động có giá trị hơn chỉ so từng từ “mỗi lần” với “lần đầu”?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. Phần hình ảnh chỉ là một kênh. Tooltip, tên nút, trạng thái khả dụng, âm thanh hoặc mô hình dữ liệu mà giao diện nhận có thể đã làm lộ loại ô. Phải đối chiếu mọi đầu ra với quyền được biết của đúng người nhận, không chỉ ảnh chụp màn hình.
2. Đây là bất định về kết quả, không tự động là luật ẩn: người chơi có thể hiểu quy tắc nhưng chưa quan sát được lần lấy mẫu tới. Phải tách thứ được biết về cơ chế với dữ kiện chưa được biết của phiên.
3. Nó có thể phù hợp khi mục tiêu là suy ra quy tắc, có dấu hiệu, phản hồi giúp kiểm chứng và cái giá thử phù hợp. Câu chữ hứa một chi phí đầy đủ nhưng thực tế thu thêm phí không được báo hiệu là sự lệch hợp đồng, không được chữa bằng cách gọi nó là bí mật sau khi hành động đã xảy ra.
4. Tooltip đã công bố loại ô trước điều kiện tiết lộ. Việc không trừ tài nguyên không cứu được chính sách che thông tin; lý do từ chối chỉ nên dùng dữ kiện công khai như không kề, đã biết hoặc hết pin theo thứ tự đã chọn.
5. Chưa. Chữ có thể vẫn quá nhỏ, không được trình đọc màn hình đọc hoặc biến mất quá nhanh; người không nhìn thấy màn hình không dùng được cả chữ lẫn màu. Cần kiểm tra cách tiếp cận và kênh phù hợp với người chơi mục tiêu, đồng thời giữ thông tin tương đương giữa các kênh.
6. Một bản dịch có thể đúng từng từ nhưng đổi phạm vi, thời điểm hoặc số lần áp dụng khi ghép thành thông báo. Ca quay lại ô nguy hiểm lần hai kiểm tra được người đọc được dạy rằng mất lá chắn mỗi lần, đồng thời đối chiếu với cùng hành vi của bản dựng; không chỉ kiểm tra từ vựng.

</details>

## Checklist nghiệm thu hợp đồng thông tin

- [ ] Phân loại riêng luật, trạng thái thật, điều đã được cấp quyền biết và chi tiết triển khai cho cơ chế đang xét.
- [ ] Ghi người nhận, thời điểm và điều kiện tiết lộ của từng dữ kiện ẩn.
- [ ] Hiển thị đúng điều kiện hợp lệ và cả chi phí pin/lượt trước thao tác quét.
- [ ] Có cách xem lại mục tiêu và hướng dẫn cơ chế mà không buộc người chơi nhớ một thông báo đã mất.
- [ ] Kiểm tra lệnh bị từ chối không đổi tài nguyên và không tiết lộ loại ô chưa biết.
- [ ] Đối chiếu nhãn, tooltip, trạng thái nút và âm báo giữa hai thế giới còn phải giống nhau theo hợp đồng.
- [ ] Lưu đúng kết quả đã khám phá và không vô tình biến ô nguy hiểm đã biết thành ô an toàn.
- [ ] Xác nhận thứ tự hết lá chắn, tới đích, hết lượt và hành vi sau kết thúc bằng ca biên.
- [ ] Có biểu đạt thay thế phù hợp cho người không dùng âm thanh hoặc không phân biệt màu; kiểm tra cả khả năng tiếp cận lẫn mức thông tin.
- [ ] Chạy cùng dấu vết ở các ngôn ngữ để bắt thay đổi nghĩa về chi phí, thời điểm hoặc số lần áp dụng.
- [ ] Ghi riêng điều người thử đã thấy và cách họ giải thích; không lấy việc đã hiện hướng dẫn làm bằng chứng chắc chắn rằng họ đã hiểu.

## Ghi nhớ

Một thiết kế thông tin tốt không cần giải sẵn câu đố. Nó làm rõ **câu hỏi nào người chơi đang được yêu cầu giải**. Nếu thử thách là tìm vị trí nguy hiểm, hãy công khai quy tắc dò xét và hậu quả của bước đi; nếu thử thách là khám phá một cơ chế, hãy thiết kế dấu hiệu và cơ hội kiểm chứng cho chính việc khám phá đó.

Luôn đối chiếu ba thứ: luật trong đặc tả, hành vi của bản dựng và thông tin từng người nhận được. Công khai, ẩn, đã khám phá và đã hiểu là những trạng thái khác nhau. Đặt tên đúng cho chúng giúp nhóm sửa đúng vấn đề thay vì chỉ bổ sung thêm chữ vào màn hình.

## Tài liệu tham khảo

- [Microsoft XAG 109 — Objective clarity](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-109-objective-clarity): tham khảo khả năng xem lại mục tiêu, tiến độ và hướng dẫn cơ chế; không dùng hướng dẫn tiếp cận này làm yêu cầu phải công khai lời giải của mọi câu đố.
- [Microsoft XAG 103 — Additional cues](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-103-additional-cues): đối chiếu cách biểu đạt thông tin quan trọng bằng kênh bổ sung và tránh lệ thuộc một giác quan hoặc màu đơn lẻ.
- [Godot Engine — Internationalizing games](https://docs.godotengine.org/en/stable/tutorials/i18n/internationalizing_games.html): tài liệu chính thức về tổ chức bản dịch và xem trước giao diện theo ngôn ngữ; dùng để kiểm tra việc chuyển ngôn ngữ không làm mất ý nghĩa của luật.
