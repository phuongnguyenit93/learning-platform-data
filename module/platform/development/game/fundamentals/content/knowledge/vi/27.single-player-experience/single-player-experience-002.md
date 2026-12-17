# Tổ chức hướng dẫn, nhịp học và độ khó ban đầu

> **Trọng tâm bài học:** Thiết kế một đoạn mở đầu để người chơi **hiểu việc cần làm, thử trong điều kiện có thể kiểm soát, nhận phản hồi đúng và tự chọn bước tiếp theo**. **Nguyên tắc cốt lõi:** Việc người chơi hoàn thành một tình huống chỉ là bằng chứng trong tình huống đó, không phải phép đo trí thông minh, chẩn đoán khả năng hay giấy chứng nhận đã thành thạo.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Tách nhu cầu giải thích mục tiêu, gợi nhắc điều khiển, giải thích luật và tăng yêu cầu vận dụng thay vì gộp vào một thanh “độ khó”.
2. Viết một bước hướng dẫn có đầu vào, cơ hội hành động, kết quả quan sát được và các lựa chọn thử lại, xem trợ giúp hoặc bỏ qua.
3. Thiết kế nhịp giới thiệu–thực hành–kiểm tra–vận dụng mà không dùng thời gian đứng yên làm bằng chứng người chơi không hiểu.
4. Phân biệt hỗ trợ tiếp cận với gợi ý lời giải; giữ tùy chọn người chơi khi thử lại hoặc đổi yêu cầu thử thách.
5. Xây dựng bộ điều phối hướng dẫn có token ngữ cảnh, hợp đồng chuỗi sự kiện, đồng hồ cơ hội và kiểm thử xác định.
6. Lập kế hoạch kiểm tra trong bản dựng thật, biết điều gì mô hình số học chưa chứng minh và không suy diễn dữ liệu tổng hợp thành hiệu quả học tập thực tế.

Một trò chơi chơi đơn có thể có hệ thống điều khiển tốt, đồ họa rõ và luật nhất quán nhưng vẫn khiến người mới rời đi ở phút đầu. Vấn đề thường không nằm ở một con số “dễ” hay “khó”. Người chơi có thể chưa thấy mục tiêu, chưa biết nhãn phím đã đổi, đang đọc chú thích, chưa có cơ hội thao tác, hoặc đang thử một cách hợp lệ khác với cách tác giả dự đoán.

Bài này dùng trò chơi **Vườn Nhỏ**: người chơi điều khiển một robot làm vườn, đi đến biển hình lá, tưới luống mẫu rồi vận dụng hai thao tác ở khu mới. Không có chiến đấu, mất vật phẩm hay phạt điểm trong phần tập. Các số 3.000 ms, một hoặc hai luống và các mã trạng thái trong ví dụ là **quyết định minh họa của mô hình**, không phải ngưỡng tốt cho mọi trò chơi hay kết quả thử nghiệm với người thật.

## 1. Bối cảnh, phạm vi và nền tảng cần có

Nên biết trước vòng lặp cập nhật, state machine, sự kiện gameplay và ý tưởng chụp một snapshot chỉ đọc. Không cần một engine cụ thể để chạy chương trình. Đoạn JavaScript dùng các tính năng Node.js hiện đại như `Array.prototype.at` và mô-đun chuẩn `node:assert/strict`.

Phạm vi bài là **tổ chức trải nghiệm mở đầu**. Bài không xây renderer, nhận dữ liệu thiết bị thật, điều khiển nhân vật vật lý hay bộ lưu bền. “Đã tưới” là sự thật do mô phỏng trò chơi cung cấp; bộ hướng dẫn không tự tưới và không tự cấp phần thưởng.

## 2. Gỡ đúng rào cản trước khi tăng hoặc giảm thử thách

### 2.1. Cùng một biểu hiện có thể có nhiều nguyên nhân

Giả sử robot đứng trước luống mà chưa tưới. Có ít nhất năm câu hỏi khác nhau:

| Lớp cần kiểm tra | Câu hỏi của người thiết kế | Bằng chứng phù hợp hơn việc chỉ đếm giây |
|---|---|---|
| Mục tiêu | Người chơi biết đang cần tưới luống nào và để làm gì chưa? | Mục tiêu hiện tại rõ; luống mục tiêu có tên; có cách mở lại hướng dẫn |
| Điều khiển | Người chơi có cách thực hiện hành động đã chọn không? | Nhãn thao tác lấy từ cấu hình hiện hành; có phương án đầu vào thay thế |
| Luật | Người chơi biết điều kiện hợp lệ và kết quả của tưới không? | Luống thay trạng thái khi thành công; lỗi chỉ rõ nguyên nhân có thể khắc phục |
| Không gian | Người chơi có thực sự đến nơi cho phép hành động không? | Bộ gameplay xác nhận vùng tương tác, không chỉ khoảng cách camera nhìn thấy |
| Nhu cầu vận dụng | Người chơi có đang phải ghép quá nhiều việc mới cùng lúc không? | Tách bài tập một thao tác, sau đó ghép hai thao tác đã giới thiệu |

“Không có tiến triển sau 10 giây” không phân biệt được năm lớp này. Cũng không phân biệt được người đang đọc, người bị mất focus với người tự do khám phá. Vì vậy, nếu dùng thời gian để **đề nghị** trợ giúp, phải mô tả điều kiện thời gian đó được tính. Không biến một bộ đếm thành nhãn “người chơi yếu”.

### 2.2. Mục tiêu rõ không đồng nghĩa chỉ đường bắt buộc

Một mục tiêu tốt nói việc cần hoàn thành: “Tưới luống cà chua đang khô để mở khu nhà kính kế tiếp.” Nó khác với một danh sách thao tác cưỡng bức: “Đi ba bước sang trái, quay phải, bấm nút màu xanh.” Danh sách thứ hai có ích để minh họa ban đầu nhưng có thể che mất luật, khiến người chơi không chuyển được kiến thức sang nơi khác.

Có thể dùng ba mức gợi ý do người chơi tự mở:

- **Nhắc mục tiêu:** cho biết kết quả đang hướng đến.
- **Nhắc thao tác:** cho biết hành động và phím hiện được gán.
- **Gợi cách giải:** chỉ luống, tuyến đường hoặc thứ tự cụ thể.

Nhãn phải nói đúng nội dung sẽ hiện. Nút “Nhắc phím” không nên bí mật bật một mũi tên lời giải. Ngược lại, người chơi muốn xem ví dụ đầy đủ không nên phải thất bại nhiều lần mới được quyền xem.

[Xbox XAG 109](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-109-objective-clarity) khuyến nghị mục tiêu có thể xem lại và hướng dẫn cơ chế có thể gọi lại khi cần. Trong bài, điều đó được áp dụng thành sổ hướng dẫn và đường “Luyện lại”, không phải yêu cầu phải hoàn thành mọi bài tập mới được vào trò chơi.

### 2.3. Hỗ trợ tiếp cận không phải bằng chứng đã được “giải hộ”

Phụ đề, chữ lớn, đổi phím hay cách kích hoạt một lần thay vì giữ không tự quyết định mức khó của bài toán. Một người có thể dùng chữ lớn và vẫn muốn giải tình huống phức tạp. Một người quen tay cầm vẫn có thể muốn xem ví dụ rõ ràng sau vài tháng không chơi.

Giữ riêng:

- **Cấu hình truy cập và trình bày:** cỡ chữ, phụ đề, nhãn phím, narration, cách đưa ý định vào trò chơi.
- **Yêu cầu thử thách:** số điều kiện phải phối hợp, mật độ lựa chọn, tính khẩn cấp nếu có.
- **Hỗ trợ nội dung:** nhắc mục tiêu, giải thích luật, minh họa hay lời giải.

[Xbox XAG 107](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-107-input) nêu việc hỗ trợ đầu vào thay thế và cập nhật nội dung gợi nhắc theo remap. Ví dụ ở đây nhận nhãn hành động từ adapter; chương trình số không chứng minh bàn phím, tay cầm hoặc thiết bị hỗ trợ thật đã hoạt động tốt.

## 3. Một bước hướng dẫn phải có hợp đồng, không chỉ có đoạn chữ

Hãy đặc tả mỗi bước bằng bảy thành phần:

1. **Mục đích:** đang giới thiệu hoặc kiểm tra điều gì?
2. **Kiến thức vào:** điều gì đã được giải thích trước?
3. **Tình huống:** nơi nào có cơ hội thực hiện, không bị việc khác tranh quyền điều khiển?
4. **Thông tin:** người chơi được biết gì, bằng các kênh nào?
5. **Điều kiện quan sát:** sự thật nào cho phép báo hoàn thành?
6. **Phục hồi:** thử lại giữ gì, đặt lại gì và có mất tài nguyên không?
7. **Lựa chọn:** tiếp tục, xem lại, nhờ trợ giúp, bỏ qua hoặc rời bài tập được thực hiện thế nào?

Ví dụ bước “Đến biển lá”:

- Mục đích là nhận ý nghĩa của thao tác di chuyển và điểm đích trong thế giới.
- Người chơi có thể mở tùy chọn trước khi bắt đầu; không có đồng hồ hoàn thành.
- Adapter gameplay chỉ phát `arrived/leaf-sign` khi robot đạt vùng đích hợp lệ.
- Di chuyển chuột trên màn hình hay bấm phím được gán không đủ để hoàn thành.
- Khi đạt đích, màn hình phản hồi nói “Đã đến biển lá”, sau đó chờ người chơi chọn tiếp.
- Thử lại tạo một lượt tập mới, xóa bằng chứng lượt hiện tại nhưng giữ cấu hình truy cập.
- Bỏ qua kết thúc tuyến hướng dẫn với nhãn `skipped`, không giả rằng người chơi đã thực hiện bước.

**Điều kiện quan sát nên gần với việc cần làm nhưng không lớn hơn bằng chứng có thật.** Một sự kiện “đã đến” chứng minh rằng trạng thái gameplay đạt điều kiện; nó không chứng minh người chơi đã hiểu lý do, nhớ lâu hay có thể lặp lại trong bối cảnh mới.

### 3.1. Phân biệt bốn mốc dễ bị nhập làm một

| Mốc | Có thể khẳng định | Chưa thể khẳng định |
|---|---|---|
| Renderer nhận yêu cầu | Hệ thống đã gửi dữ liệu trình bày | Người chơi đã thấy |
| Renderer xác nhận dựng xong | Adapter báo view tương ứng đã sẵn sàng | Nội dung thực sự đọc được trên thiết bị đó |
| Người chơi chọn “Bắt đầu tập” | Có lựa chọn bắt đầu từ UI trong ngữ cảnh hợp lệ | Người chơi đã hiểu toàn bộ lời giải |
| Gameplay xác nhận đạt điều kiện | Một điều kiện khai báo đã xảy ra | Kỹ năng đã chuyển giao hoặc người chơi thích đoạn mở đầu |

Chương trình dùng `ack` cho mốc thứ hai theo hợp đồng adapter, không đặt tên `understood`. Một callback đến muộn sau khi đổi bài không được biến thành chứng nhận cho bài hiện tại.

### 3.2. Đường vòng không phải lỗi học

Người chơi có thể:

- xem sổ hướng dẫn nhưng không luyện;
- vào luyện ngay vì đã biết thao tác;
- thử lại để đổi phím;
- dùng hỗ trợ giải thích;
- bỏ qua hướng dẫn rồi quay lại sau;
- dừng giữa chừng vì muốn nghỉ.

Đó là các tuyến hợp lệ cần thiết kế. Nếu bài tập là tùy chọn, không được lén khóa nội dung chính bằng cờ “đã làm bài tập”. Nếu một kỹ năng thật sự là điều kiện an toàn cho một cơ chế ảo phức tạp về sau, cần đường học hoặc trợ giúp tương đương và thông tin rõ, thay vì khóa người chơi trong phòng kiểm tra vô hạn.

## 4. Nhịp học: giảm số thứ phải đoán, không chỉ giảm số thứ phải bấm

### 4.1. Giới thiệu, thực hành, kiểm tra và chuyển bối cảnh

Chuỗi gợi ý cho Vườn Nhỏ:

| Bước | Điều đã biết | Điều mới chính | Phản hồi xác nhận | Bước sau tăng ở đâu? |
|---|---|---|---|---|
| Đi đến biển lá | Có điều khiển di chuyển | Liên hệ hướng nhập với vị trí trong thế giới | Đã đến vùng biển | Thêm một hành động tương tác, chưa thêm áp lực thời gian |
| Tưới luống mẫu | Cách đi và đọc đích | Một hành động làm thay trạng thái luống | Gameplay xác nhận luống A được tưới | Giữ cùng luật nhưng đổi bối cảnh |
| Tự ghép hai thao tác | Đã được giới thiệu đi và tưới | Chọn đúng đích, đến nơi rồi tưới | Hai sự thật đúng thứ tự ở cùng luống | Có thể thêm lựa chọn hoặc yêu cầu phối hợp trong màn chính sau đó |

Ở bước cuối, đổi cả màu sắc, camera, nhãn điều khiển, thời hạn và số công cụ cùng lúc sẽ làm khó việc phân biệt người chơi đang vướng ở đâu. Chọn một biến tăng chính, còn các hỗ trợ trình bày giữ nhất quán.

Không có công thức bắt buộc “một bước phải kéo dài 20 giây”. Một thao tác đã quen có thể hoàn thành ngay; một lời giải thích cần được xem lại tùy người. Nhịp tốt phải có **khoảng cho lựa chọn**, không chỉ có khoảng không có chuyển động.

### 4.2. Ba đồng hồ khác nhau

- **Thời gian phiên:** trôi từ khi mở bài, có thể gồm đọc, nghỉ và mất focus.
- **Thời gian mô phỏng:** chỉ trôi khi gameplay đang chạy theo chính sách pause/speed.
- **Thời gian cơ hội tập:** chỉ cộng khi lượt tập đang hoạt động và adapter xác nhận người chơi có cơ hội thực hiện việc đang học.

Mô hình chỉ cài đồng hồ thứ ba, tính bằng số nguyên mili giây. Nó nhận cờ `opportunity`; chính mô hình không biết hình ảnh có bị che hay focus thiết bị có còn. Adapter phải sở hữu quyết định đó.

Ví dụ 30 giây trong menu cài đặt không được đổi thành 30 giây “không biết chơi”. Thời gian chờ nạp luống hoặc đọc một hộp hướng dẫn cũng không được cộng. Tương tự, nếu nút tương tác bị UI khác giữ, việc thiếu sự kiện tưới chưa phải một lần thử sai.

### 4.3. Đề nghị trợ giúp khác với tự mở lời giải

Sau 3.000 ms cơ hội trong ví dụ:

- `hintOffered` chuyển thành `true`;
- `hintVisible` vẫn `false` cho đến khi người chơi chọn trợ giúp;
- không có tự giảm số yêu cầu;
- không có tự thất bại;
- không có tự chuyển bài.

Ngưỡng này được chọn để kiểm tra đường logic, không lấy làm đề xuất thời gian đọc. Khi triển khai thật, cần thử các kịch bản và hỏi xem lời đề nghị có hữu ích hay gây phiền; cho tắt lời đề nghị nếu có thể. Trợ giúp vẫn có thể mở **trước ngưỡng**, vì người chơi không cần “chứng minh mình gặp khó” mới được hỏi.

Với UI không phải cơ chế thử thách cốt lõi, [XAG 116](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-116-time-limits) lưu ý nhu cầu đủ thời gian đọc và thao tác. Bài chọn cách chờ xác nhận, không cho nội dung quan trọng tự biến mất sau một thời hạn cứng.

## 5. Sản phẩm mẫu: đoạn mở đầu ba bước trong nhà kính

### 5.1. Đầu vào, sản phẩm và các giả định

Đầu vào thiết kế:

- Trò chơi một người, toàn bộ hoạt động minh họa là ảo.
- `leaf-sign` là vùng đích di chuyển.
- `bed-a` là luống mẫu ngay trong vùng có thể tương tác của bước tưới.
- `bed-b` và `bed-c` là hai luống ở khu vận dụng; mỗi luống cần một xác nhận đến nơi rồi một xác nhận tưới.
- Vùng tập có tài nguyên không giới hạn, không trao tiền, điểm chính hoặc vật phẩm.
- Mỗi lượt tập chỉ nhận sự thật từ adapter của mô phỏng, không nhận “đã thành công” trực tiếp từ nút UI.
- Chế độ `relaxed` yêu cầu một luống ở bước vận dụng; `standard` yêu cầu hai luống khác nhau.
- Không chế độ nào có thời hạn thất bại trong ví dụ.

Sản phẩm cần bàn giao là một **bộ điều phối logic** cùng hợp đồng tích hợp: biết đang ở bước nào, chờ điều gì, cho phép lựa chọn gì và xử lý callback cũ ra sao. Đầu ra không phải một màn chơi đã dựng hoặc minh chứng người chơi thực sự học tốt hơn.

**Đầu ra nghiệm thu của đường minh họa:** Khi chạy trọn chương trình ở phần ví dụ và đọc `sample`, kết quả phải là `route=completed`, ba record theo thứ tự `move → water → transfer` và `lastStage=transfer`. Chỉ record `move` mang `completed-with-hint`; record `water` và `transfer` mang `completed`, đích của record cuối là `["bed-b"]` vì đường minh họa dùng `relaxed`. `lastOpportunityMs=0` là đồng hồ bước cuối, không phải thời gian cả phiên.

Ba kiểm tra đối chứng làm rõ hợp đồng đầu-cuối: bỏ qua ngay cho `route=skipped` và không có record; thay yêu cầu ở bước vận dụng giữ hai record trước nhưng tạo lượt hiện tại mới; callback giữ token cũ sau lượt mới phải trả `stale` và không thay tiến triển. Các nhánh này được mô tả ở phần ngoại lệ và có kiểm thử trong chương trình; chúng không phải các kết quả phải cộng chung vào một người chơi hay một lượt tập.

### 5.2. Vì sao chọn những quyết định này?

**Tách chọn mức thử thách khỏi cấu hình truy cập.** Chữ lớn không làm giảm số luống; chọn một luống không tự tắt phụ đề. Hai trục độc lập giúp giải thích thay đổi bằng ngôn ngữ cụ thể thay vì suy đoán theo loại người chơi.

**Chờ phản hồi gameplay.** Bấm nút tưới có thể bị từ chối do không có luống, UI đang giữ input hoặc tình huống đã thay đổi. Chỉ khi mô phỏng chấp nhận tác vụ mới chuyển bằng chứng.

**Cố định tuyến ba bước nhưng cho bỏ qua.** Điều này giữ chương trình nhỏ, dễ kiểm thử; không đồng nghĩa một trò chơi thật phải tuyến tính. `skip` mở tuyến ra nhưng không tạo bản ghi thực hiện giả.

**Không tự tiếp tục sau thành công.** Người chơi có thể nhìn lại sự thay đổi trên luống. Nút tiếp được dành riêng; adapter input cần xử lý nhả nút trước khi cho một lần nhấn mới, tránh hành động vừa tưới đồng thời đóng phản hồi.

**Thử lại tạo generation mới.** Thế giới tập có thể được đặt lại, callback cũ còn trong hàng đợi. Token `epoch/generation/stage` cho phép bỏ callback đã lỗi ngữ cảnh mà không sửa sai bài hiện tại.

**Ghi tên kết quả theo bằng chứng.** `completed-with-hint` chỉ nói lượt đó đã mở gợi ý rồi đạt điều kiện. `completed` không có nghĩa người chơi chưa từng dùng trợ giúp ở phiên trước. Các cấu hình truy cập không biến thành nhãn “được trợ giúp lời giải”.

### 5.3. Nhánh lỗi và lựa chọn cần được nói rõ

1. **View chưa sẵn sàng:** `begin` trả `not-shown`. UI vẫn phải có nút trở lại hoặc bỏ qua; không cho mất khả năng thoát khi renderer gặp lỗi.
2. **Sự kiện cũ:** token sai trả `stale`, không cộng tiến triển.
3. **Thiếu số thứ tự:** trả `gap` và không thay snapshot. Adapter có thể yêu cầu snapshot/retry; không tự bịa sự kiện bị thiếu.
4. **Đổi yêu cầu:** lệnh `challenge` đổi yêu cầu và khởi tạo lại đúng lượt hiện tại; UI phải thông báo rõ việc này. Những bước đã xác nhận vẫn giữ.
5. **Đạt đích nhưng chưa tưới:** vẫn tập, không cộng hoàn thành luống.
6. **Tưới trước sự thật đến nơi ở bước vận dụng:** trả `arrival-required`. Đây là hợp đồng chuỗi của bài, không phải mô phỏng khoảng cách.
7. **Rời hướng dẫn:** trạng thái `done/skipped` là tuyến ra bình thường, không phải lỗi.
8. **Hết miền đếm định danh:** từ chối đổi định danh, không quay vòng về token cũ. Sản phẩm thật cần quy trình tạo phiên mới trước khi chạm giới hạn.

## 6. Máy trạng thái và ranh giới trách nhiệm

### 6.1. Máy trạng thái nhỏ

`intro` chờ giao diện sẵn sàng và lựa chọn bắt đầu. `practice` nhận bằng chứng và cộng đồng hồ cơ hội. `review` phản hồi kết quả và chờ người chơi chọn tiếp hoặc tập lại. `done` kết thúc tuyến hướng dẫn, theo nhãn hoàn thành hoặc bỏ qua.

```mermaid
flowchart TD
    A["Mở hướng dẫn"] --> B["Intro của bước hiện tại"]
    B --> C["Adapter xác nhận view đã dựng"]
    C --> D["Người chơi chọn bắt đầu"]
    D --> E["Practice: nhận sự thật gameplay"]
    E --> F{"Đủ điều kiện khai báo?"}
    F -- "Chưa" --> E
    F -- "Đủ" --> G["Review: chờ người chơi"]
    E --> H["Đề nghị trợ giúp nếu đủ cơ hội"]
    H --> E
    G --> I{"Còn bước?"}
    I -- "Có và chọn tiếp" --> B
    I -- "Không và chọn tiếp" --> J["Done: completed"]
    B --> K["Done: skipped"]
    E --> K
    G --> K
    G -- "Tập lại" --> L["Generation mới, giữ tùy chọn"]
    E -- "Đổi yêu cầu có giải thích" --> L
    L --> B
    J -- "Luyện lại tự chọn" --> M["Epoch mới"]
    K -- "Luyện lại tự chọn" --> M
    M --> B
```

Mũi tên không có nghĩa engine tự tạo button hay animation. Mỗi lựa chọn còn cần focus, nhãn, cơ chế hủy và kênh thông tin tương đương trong bản dựng thật.

### 6.2. Hợp đồng sự kiện

| Loại | Nguồn có trách nhiệm tạo | Ý nghĩa |
|---|---|---|
| `ack` | Adapter renderer | View cho đúng token đã được chuẩn bị |
| `begin/next/retry/skip/help` | Bộ UI | Một lựa chọn có chủ ý trong ngữ cảnh hiện tại |
| `fact` | Adapter sự thật gameplay | Một sự kiện đã được chấp nhận, có sequence cục bộ theo lượt tập |
| `tick` | Một clock owner duy nhất | Đoạn thời gian hợp lệ, tối đa 1.000 ms/lần, kèm cờ cơ hội |
| `pause` | Bộ điều phối pause | Tạm ngưng nhận tiến triển và cộng thời gian tập |
| `access` | Kho tùy chọn người chơi | Cập nhật cỡ chữ, phụ đề và nhãn hành động của view |
| `challenge` | UI đổi yêu cầu | Đổi số yêu cầu của bước vận dụng và tạo lượt hiện tại mới |
| `replay` | Lối mở lại hướng dẫn | Bắt đầu một phiên tập mới, giữ tùy chọn |

Token không phải chữ ký xác thực và sequence không cung cấp “exactly once” cho thế giới. Mọi hàm trong ví dụ chạy cùng một tiến trình đáng tin; chỉ có bảo vệ khỏi xử lý nhầm ngữ cảnh, lặp hoặc đứt chuỗi **theo hợp đồng đã khai báo**.

Một sequence liên tiếp được dùng ở đây vì adapter của lượt tập được giả định cung cấp stream riêng, đầy đủ. Nếu bạn lấy một bus gameplay toàn cục rồi chỉ lọc sự kiện liên quan sau khi gắn số, stream được lọc tự nhiên có khoảng trống. Khi đó không thể áp dụng quy tắc `lastSeq + 1` này mà không đổi thiết kế adapter.

### 6.3. Dữ liệu nào không nên trở thành cờ thành thạo?

- Có mở hộp hướng dẫn.
- Có bật phụ đề.
- Có chọn chữ lớn.
- Có dùng tay cầm hay bàn phím.
- Có dừng lâu trong menu.
- Có bỏ qua vì đã biết.
- Có một lần làm đúng sau khi xem ví dụ.

Có thể ghi sự kiện tối thiểu phục vụ trạng thái UI hoặc chẩn đoán lỗi, nhưng không cần gán “năng lực” cho người dùng. Trong mô hình, `records` là lịch sử ba bước của **phiên tập hiện tại**, không phải hồ sơ cá nhân. Chỉ thêm bản ghi khi `next` được chọn ở `review`, vì cần phân biệt “đã quan sát kết quả” với “đã kết thúc phản hồi để tiếp tục”.

## 7. Ví dụ chạy được: bộ điều phối hướng dẫn không phụ thuộc engine

Sao chép toàn bộ khối sau vào một tệp JavaScript của riêng bạn và chạy bằng Node.js. Chương trình không đọc hoặc ghi save, không kết nối mạng và không phát hình ảnh/âm thanh. Bộ test gọi sự kiện giả lập theo hợp đồng; nó không xác nhận robot vật lý đã đi hoặc UI thật đã hiện.

Các hàm trả mã để adapter lựa chọn phản hồi. Trường `s` là dữ liệu nội bộ của mô hình; mã tích hợp không được sửa trực tiếp. Trong sản phẩm, có thể dùng private field hoặc đóng gói module để cưỡng chế ranh giới này. `snapshot()` trả bản sao, không trả quyền sửa trạng thái đang chạy.

```javascript
"use strict";
const assert = require("node:assert/strict");
const STAGES = Object.freeze([
  Object.freeze({id:"move", title:"Đến biển lá", targets:["leaf-sign"]}),
  Object.freeze({id:"water", title:"Tưới luống mẫu", targets:["bed-a"]}),
  Object.freeze({id:"transfer", title:"Tự ghép hai thao tác", targets:["bed-b","bed-c"]})
]);
const clone = x => JSON.parse(JSON.stringify(x));
const ownKeys = (o, keys) =>
  o !== null && typeof o === "object" && !Array.isArray(o) &&
  Object.keys(o).sort().join("|") === [...keys].sort().join("|");
const nat = (x, max=1000000) => Number.isSafeInteger(x) && x>=0 && x<=max;
function validToken(t) {
  return ownKeys(t,["epoch","generation","stage"]) &&
    nat(t.epoch) && t.epoch>0 && nat(t.generation) && t.generation>0 &&
    nat(t.stage,2);
}
function validate(e) {
  if (!e || typeof e!=="object" || Array.isArray(e)) return false;
  switch(e.type) {
    case "ack": case "begin": case "help": case "retry": case "next": case "skip":
      return ownKeys(e,["type","token"]) && validToken(e.token);
    case "fact":
      return ownKeys(e,["type","token","seq","kind","target"]) &&
        validToken(e.token) && nat(e.seq) && e.seq>0 &&
        ["arrived","watered"].includes(e.kind) &&
        ["leaf-sign","bed-a","bed-b","bed-c"].includes(e.target);
    case "tick":
      return ownKeys(e,["type","token","ms","opportunity"]) &&
        validToken(e.token) && nat(e.ms,1000) &&
        typeof e.opportunity==="boolean";
    case "pause":
      return ownKeys(e,["type","value"]) && typeof e.value==="boolean";
    case "challenge":
      return ownKeys(e,["type","token","value"]) && validToken(e.token) &&
        ["relaxed","standard"].includes(e.value);
    case "access":
      return ownKeys(e,["type","textScale","captions","actionLabel"]) &&
        [1,1.5,2].includes(e.textScale) && typeof e.captions==="boolean" &&
        typeof e.actionLabel==="string" &&
        e.actionLabel.trim().length>0 && e.actionLabel.length<=32 &&
        !/[\u0000-\u001f\u007f]/u.test(e.actionLabel);
    case "replay":
      return ownKeys(e,["type"]);
    default: return false;
  }
}
class Onboarding {
  constructor() {
    this.s={
      epoch:1,generation:1,stage:0,mode:"intro",route:null,
      challenge:"relaxed",paused:false,ack:false,
      opportunityMs:0,hintOffered:false,hintVisible:false,
      lastSeq:0,arrived:null,completed:[],
      access:{textScale:1,captions:true,actionLabel:"Tương tác"},
      records:[]
    };
  }
  snapshot(){return clone(this.s);}
  token(){const {epoch,generation,stage}=this.s;return {epoch,generation,stage};}
  same(t){const q=this.token();return Object.keys(q).every(k=>q[k]===t[k]);}
  resetAttempt() {
    this.s.generation++;
    this.s.ack=false; this.s.mode="intro";
    this.s.opportunityMs=0;this.s.hintOffered=false;this.s.hintVisible=false;
    this.s.lastSeq=0;this.s.arrived=null;this.s.completed=[];
  }
  targets() {
    const stage=STAGES[this.s.stage];
    return this.s.stage===2 && this.s.challenge==="relaxed"
      ? stage.targets.slice(0,1) : [...stage.targets];
  }
  apply(e) {
    if(!validate(e)) return "invalid";
    const s=this.s;
    if("token" in e && !this.same(e.token)) return "stale";
    if(e.type==="access") {
      s.access={textScale:e.textScale,captions:e.captions,actionLabel:e.actionLabel};
      return "access-updated";
    }
    if(e.type==="pause"){s.paused=e.value;return "pause-updated";}
    if(e.type==="replay"){
      if(s.mode!=="done") return "wrong-mode";
      if(s.epoch===1000000) return "identity-limit";
      const prefs=clone(s.access),challenge=s.challenge,epoch=s.epoch+1;
      this.s=new Onboarding().s;
      this.s.epoch=epoch;this.s.access=prefs;this.s.challenge=challenge;
      return "replayed";
    }
    if(s.mode==="done") return "wrong-mode";
    if(e.type==="skip"){s.mode="done";s.route="skipped";return "skipped";}
    if(e.type==="challenge"){
      if(s.challenge===e.value) return "unchanged";
      if(s.generation===1000000) return "identity-limit";
      s.challenge=e.value;this.resetAttempt();return "challenge-restarted";
    }
    if(e.type==="retry"){
      if(s.generation===1000000) return "identity-limit";
      this.resetAttempt();return "retried";
    }
    if(e.type==="ack"){
      if(s.mode!=="intro") return "wrong-mode";
      s.ack=true;return "shown";
    }
    if(e.type==="begin"){
      if(s.paused) return "paused";
      if(s.mode!=="intro") return "wrong-mode";
      if(!s.ack) return "not-shown";
      s.mode="practice";return "started";
    }
    if(e.type==="help"){
      s.hintVisible=true;return "help-shown";
    }
    if(e.type==="next"){
      if(s.mode!=="review") return "wrong-mode";
      if(s.generation===1000000) return "identity-limit";
      s.records.push({
        stage:STAGES[s.stage].id,challenge:s.challenge,
        outcome:s.hintVisible?"completed-with-hint":"completed",
        targets:[...s.completed]
      });
      if(s.stage===2){s.mode="done";s.route="completed";return "finished";}
      s.stage++;this.resetAttempt();return "advanced";
    }
    if(s.mode!=="practice") return "wrong-mode";
    if(s.paused) return "paused";
    if(e.type==="tick"){
      if(e.opportunity) s.opportunityMs=Math.min(60000,s.opportunityMs+e.ms);
      if(s.opportunityMs>=3000) s.hintOffered=true;
      return "clocked";
    }
    if(e.type==="fact"){
      if(e.seq<=s.lastSeq) return "duplicate";
      if(e.seq!==s.lastSeq+1) return "gap";
      s.lastSeq=e.seq;
      const allowed=this.targets();
      if(!allowed.includes(e.target)) return "irrelevant";
      if(s.completed.includes(e.target)) return "already-counted";
      if(s.stage===0){
        if(e.kind!=="arrived") return "irrelevant";
        s.completed.push(e.target);
      } else if(s.stage===1) {
        if(e.kind!=="watered") return "irrelevant";
        s.completed.push(e.target);
      } else if(e.kind==="arrived"){
        s.arrived=e.target;return "arrival-recorded";
      } else {
        if(s.arrived!==e.target) return "arrival-required";
        s.completed.push(e.target);s.arrived=null;
      }
      if(s.completed.length===allowed.length){s.mode="review";return "observed";}
      return "progressed";
    }
    throw new Error("unreachable");
  }
}
let checks=0;
function eq(a,b){checks++;assert.deepEqual(a,b);}
function cmd(o,type,extra={}){return o.apply({type,token:o.token(),...extra});}
function begin(o){eq(cmd(o,"ack"),"shown");eq(cmd(o,"begin"),"started");}
function fact(o,kind,target) {
  return cmd(o,"fact",{seq:o.snapshot().lastSeq+1,kind,target});
}
function finishStage(o) {
  begin(o);
  const s=o.snapshot();
  for(const t of o.targets()){
    if(s.stage===0) eq(fact(o,"arrived",t),"observed");
    else if(s.stage===1) eq(fact(o,"watered",t),"observed");
    else {
      eq(fact(o,"arrived",t),"arrival-recorded");
      eq(fact(o,"watered",t),t===o.targets().at(-1)?"observed":"progressed");
    }
  }
  return cmd(o,"next");
}
const o=new Onboarding();
eq(cmd(o,"begin"),"not-shown");
const first=o.token();
begin(o);
eq(o.apply({type:"pause",value:true}),"pause-updated");
eq(cmd(o,"tick",{ms:1000,opportunity:true}),"paused");
eq(o.snapshot().opportunityMs,0);
eq(o.apply({type:"pause",value:false}),"pause-updated");
for(let i=0;i<7;i++) eq(cmd(o,"tick",{ms:1000,opportunity:false}),"clocked");
eq(o.snapshot().opportunityMs,0);
for(let i=0;i<3;i++) cmd(o,"tick",{ms:1000,opportunity:true});
eq(o.snapshot().hintOffered,true);eq(o.snapshot().hintVisible,false);
eq(cmd(o,"help"),"help-shown");
eq(fact(o,"watered","bed-a"),"irrelevant");
eq(fact(o,"arrived","leaf-sign"),"observed");
eq(cmd(o,"next"),"advanced");
eq(o.apply({type:"fact",token:first,seq:3,kind:"arrived",target:"leaf-sign"}),"stale");
eq(o.snapshot().records[0].outcome,"completed-with-hint");
eq(finishStage(o),"advanced");
begin(o);
eq(fact(o,"watered","bed-b"),"arrival-required");
eq(fact(o,"arrived","bed-b"),"arrival-recorded");
eq(fact(o,"watered","bed-b"),"observed");
eq(cmd(o,"next"),"finished");
const sample=o.snapshot();
eq(sample.route,"completed");eq(sample.records.length,3);
eq(sample.records[2].targets,["bed-b"]);
const sampleOutput={
 route:sample.route,
 records:sample.records,
 lastStage:STAGES[sample.stage].id,
 lastOpportunityMs:sample.opportunityMs
};
// Invalid input is atomic.
for(const bad of [
 null,[],{}, {type:"tick",token:o.token(),ms:NaN,opportunity:true},
 {type:"access",textScale:0,captions:true,actionLabel:"E"},
 {type:"access",textScale:1,captions:true,actionLabel:"E\n"},
 {type:"fact",token:o.token(),seq:1,kind:"pressed",target:"bed-a"},
 {type:"skip",token:o.token(),extra:true}
]) {const before=o.snapshot();eq(o.apply(bad),"invalid");eq(o.snapshot(),before);}
// Copy-out and replay protect identity; access settings are not assistance.
const copy=o.snapshot();copy.records[0].targets.push("fake");
eq(o.snapshot().records[0].targets,["leaf-sign"]);
const doneToken=o.token();
eq(o.apply({type:"access",textScale:2,captions:false,actionLabel:"Phím G"}),"access-updated");
eq(o.apply({type:"replay"}),"replayed");
eq(o.snapshot().access.textScale,2);
eq(o.apply({type:"skip",token:doneToken}),"stale");
eq(cmd(o,"challenge",{value:"standard"}),"challenge-restarted");
eq(finishStage(o),"advanced");eq(finishStage(o),"advanced");
begin(o);
eq(fact(o,"arrived","bed-b"),"arrival-recorded");
eq(fact(o,"watered","bed-b"),"progressed");
eq(o.snapshot().mode,"practice");
const beforeRetry=o.token();
eq(cmd(o,"retry"),"retried");eq(o.snapshot().completed,[]);
eq(o.apply({type:"begin",token:beforeRetry}),"stale");
begin(o);
for(const t of ["bed-b","bed-c"]){
 eq(fact(o,"arrived",t),"arrival-recorded");
 eq(fact(o,"watered",t),t==="bed-c"?"observed":"progressed");
}
eq(cmd(o,"next"),"finished");
eq(o.snapshot().records.map(r=>r.outcome),["completed","completed","completed"]);
// Skip is a route choice, not a performance or mastery record.
const skip=new Onboarding();eq(cmd(skip,"skip"),"skipped");
eq(skip.snapshot().records,[]);eq(skip.snapshot().route,"skipped");
// Sequence policy: gap has no mutation, irrelevant fact consumes next sequence.
const seq=new Onboarding();begin(seq);let before=seq.snapshot();
eq(cmd(seq,"fact",{seq:2,kind:"arrived",target:"leaf-sign"}),"gap");
eq(seq.snapshot(),before);
eq(fact(seq,"arrived","bed-c"),"irrelevant");
eq(cmd(seq,"fact",{seq:1,kind:"arrived",target:"leaf-sign"}),"duplicate");
eq(fact(seq,"arrived","leaf-sign"),"observed");
// Test timing partitions and cap, not empirical reading speed.
for(let trial=0;trial<128;trial++){
 const a=new Onboarding(),b=new Onboarding();begin(a);begin(b);
 let remaining=trial*79;
 while(remaining>0){let n=Math.min(remaining,1000);cmd(a,"tick",{ms:n,opportunity:true});remaining-=n;}
 remaining=trial*79;
 while(remaining>0){let n=Math.min(remaining,137);cmd(b,"tick",{ms:n,opportunity:true});remaining-=n;}
 eq(a.snapshot().opportunityMs,b.snapshot().opportunityMs);
 eq(a.snapshot().hintOffered,b.snapshot().hintOffered);
 eq(a.snapshot().mode,"practice");
}
const cap=new Onboarding();begin(cap);
for(let i=0;i<100;i++) cmd(cap,"tick",{ms:1000,opportunity:true});
eq(cap.snapshot().opportunityMs,60000);
eq(cap.snapshot().mode,"practice");
// Repeated roundtrips do not grow records beyond stage count.
const loop=new Onboarding();
for(let round=0;round<64;round++){
 eq(finishStage(loop),"advanced");eq(finishStage(loop),"advanced");
 eq(finishStage(loop),"finished");eq(loop.snapshot().records.length,3);
 eq(loop.apply({type:"replay"}),"replayed");eq(loop.snapshot().records.length,0);
}
console.log(JSON.stringify({checks,sample:sampleOutput},null,2));

```

## 8. Đọc kết quả: hệ thống đã chứng minh điều gì?

Chương trình kết thúc với `checks: 2016`. Phần `sample` của đường minh họa có nội dung:

```json
{
  "route": "completed",
  "records": [
    {
      "stage": "move",
      "challenge": "relaxed",
      "outcome": "completed-with-hint",
      "targets": ["leaf-sign"]
    },
    {
      "stage": "water",
      "challenge": "relaxed",
      "outcome": "completed",
      "targets": ["bed-a"]
    },
    {
      "stage": "transfer",
      "challenge": "relaxed",
      "outcome": "completed",
      "targets": ["bed-b"]
    }
  ],
  "lastStage": "transfer",
  "lastOpportunityMs": 0
}
```

Thứ tự các key khi in từ chương trình có thể xuống dòng khác khối rút gọn, nhưng giá trị phải trùng.

### 8.1. Vì sao bước đầu có gợi ý, bước sau không?

Đường minh họa tạo đủ 3.000 ms cơ hội rồi gọi `help` ở bước di chuyển. Vì vậy chỉ bản ghi của bước đó có nhãn `completed-with-hint`. Hai bước sau không mở gợi ý trong lượt cuối cùng, nên có nhãn `completed`.

Không suy ra hai bước sau “không được giúp đỡ trong đời”. Hướng dẫn vừa qua và các kỹ năng trước đó đều ảnh hưởng. Nhãn này chỉ là metadata phiên tập để người thiết kế kiểm tra luồng UI, không phải điểm thi.

`lastOpportunityMs` bằng 0 vì đang nhìn đồng hồ **bước cuối**: bước đó hoàn thành qua các sự kiện giả lập mà không có `tick`. Nó không phải tổng thời gian phiên. Nếu cần tổng thời gian để nghiên cứu, phải đặt tên và phạm vi riêng; không đọc nhầm một trường tiện dụng.

### 8.2. Cùng một đích không được cộng hai lần

Ở bước vận dụng `standard`, `targets()` trả `bed-b` và `bed-c`. Tưới `bed-b` nhiều lần không đủ thay thế `bed-c`. `completed` chứa các mã đích khác nhau; sự kiện cho đích đã có trả `already-counted`.

Quy tắc này phù hợp với case đang dạy nhận và tiếp cận **hai vị trí**. Nếu luật của bài tập khác là “tưới cùng luống hai nhịp”, phải mô hình hóa hai lần tác vụ bằng định danh tác vụ hoặc trạng thái riêng; không thay một yêu cầu bằng yêu cầu khác chỉ để tái sử dụng code.

Ở bước tưới mẫu, không cần một sự kiện đến nơi trước đó: tình huống bắt đầu ngay cạnh `bed-a`. Ở bước vận dụng mới kiểm tra thứ tự `arrived` rồi `watered` trên cùng đích. Đây là sự thay đổi có chủ ý của yêu cầu, không phải thiếu tính nhất quán của luật vật lý. Renderer cần nói rõ rằng nay người chơi tự đến luống mới trước khi tương tác.

### 8.3. Chưa có sự kiện không phải đã thử sai

Chương trình không có bộ đếm “thất bại vì đứng im”. `tick` chỉ có thể đề nghị trợ giúp. Trong một trò chơi có thử thách thời gian thật sự, thất bại cần là sự kiện từ mô phỏng theo luật đã thông báo, không phải việc timer của UI chạm một mốc tiện lợi.

Tương tự, `arrival-required` là kết quả mô hình không đủ chuỗi bằng chứng, chưa phải kết luận về người chơi. Adapter có thể đã phát sự kiện sai thứ tự, hoặc callback khung trước đến trễ. Khi debug, kiểm tra log và hợp đồng sự kiện trước khi sửa mức khó.

### 8.4. Phạm vi 2.016 kiểm tra

Bộ test bao phủ:

- không bắt đầu trước xác nhận view;
- pause và thời gian không có cơ hội không cộng vào đồng hồ;
- đạt đúng ngưỡng đề nghị trợ giúp nhưng không tự hiện lời giải;
- phân biệt input, sự thật liên quan và sự thật không liên quan;
- sai token sau đổi bước, retry hoặc replay;
- từ chối payload không hợp lệ mà không đổi snapshot;
- xử lý lặp, thiếu sequence và cờ đã đếm;
- khác nhau giữa yêu cầu một luống và hai luống;
- giữ tùy chọn truy cập qua replay;
- kết quả skip không tạo bản ghi hoàn thành giả;
- chia cùng tổng thời gian thành nhiều đoạn vẫn cho cùng đồng hồ và trạng thái đề nghị;
- giới hạn đồng hồ và lịch sử hữu hạn qua 64 lần đi hết rồi mở lại.

Nhiều kiểm tra không biến một mô hình nhỏ thành một hệ thống đầy đủ. Bộ test chưa phát input vật lý, chưa tạo luống, chưa render tiếng Việt, chưa đo tải khung hình, chưa kiểm tra lời đọc màn hình và chưa quan sát ai chơi. Không dùng con số số lượng assertion như thước đo chất lượng trải nghiệm.

## 9. Đưa vào engine: bốn adapter và một chủ sở hữu trạng thái

### 9.1. Gameplay adapter xác nhận sự thật

Adapter phải nối đúng với nơi mô phỏng đã chấp nhận thay đổi:

- `arrived` dựa trên vùng đích của lượt tập, không phải khoảng cách camera;
- `watered` phát sau khi điều kiện hợp lệ đã được kiểm tra và luống chuyển trạng thái;
- một UI animation tưới không được phát `watered` trước khi mô phỏng xác nhận;
- sự kiện chứa định danh luống và token được chụp khi tạo tác vụ, không lấy token mới tại lúc callback chạy.

Nếu callback tưới của `bed-a` thuộc generation 4 đến trong generation 5, việc đọc token hiện hành ngay trước khi phát sẽ “hợp thức hóa” tác vụ cũ. Token phải đi cùng nguồn công việc từ lúc bắt đầu.

Code chỉ theo dõi sequence **cục bộ cho từng lượt hướng dẫn**, bắt đầu từ 1. Đặt lại generation phải đồng thời đặt lại adapter sequence theo hợp đồng. Không lấy số sequence toàn cục rồi trừ một hằng tùy ý; một stream bị mất phần đầu cần đồng bộ lại rõ ràng.

### 9.2. Input adapter chuyển thao tác thành ý định

UI có các hành động ngữ nghĩa như `tutorial_begin`, `tutorial_help`, `tutorial_retry` và `tutorial_skip`. Không mã hóa cố định “phím E là tiếp tục” ở nhiều nơi.

Một sự kiện nhấn có thể cần được UI tiêu thụ trước gameplay. Sau khi đóng popup, yêu cầu trạng thái trung tính hoặc lần nhấn mới để tránh cùng một lần nhấn thực hiện hai việc. Việc này nằm ngoài controller ở ví dụ; đưa vào danh sách kiểm thử tích hợp, không mặc định engine làm đúng.

Tài liệu [Godot 4.5 về input](https://docs.godotengine.org/en/4.5/tutorials/inputs/input_examples.html) phân biệt phản ứng theo sự kiện và kiểm tra trạng thái đang giữ. Chọn cách phù hợp với hành động; “Tiếp” thường là một ý định rời rạc, khác với di chuyển liên tục. Một cơ chế toggle hoặc thiết bị thay thế vẫn nên đưa về cùng ý định ngữ nghĩa.

Đổi phím trong menu phải làm nhãn hướng dẫn đổi theo trước khi cho tập lại. Trong mô hình, `actionLabel` chỉ minh họa dữ liệu đã phân giải từ cấu hình. Nó không phải công cụ remap và không xác nhận rằng nhãn đó tương ứng thiết bị vật lý thật.

### 9.3. Renderer adapter không được tự cấp bằng chứng gameplay

Renderer nhận snapshot và dựng:

- tiêu đề bước cùng kết quả đang hướng đến;
- hướng dẫn một hành động hiện tại;
- gợi nhắc theo binding thực tế;
- trạng thái đang tập, đã đạt hay đang chờ;
- các lựa chọn trợ giúp, retry, skip và tiếp tục;
- nội dung tương đương cho kênh truy cập được hỗ trợ.

Chỉ gửi `ack` cho view có đúng token. Nếu font nạp lỗi hoặc widget không dựng được, cần giữ đường trở lại/thoát và báo lỗi phù hợp. `ack` không phải bằng chứng nội dung đủ tương phản hoặc lời đọc đã nghe được; các mặt đó cần kiểm tra riêng trên nền tảng.

Mô hình không có revision riêng cho việc nạp lại font hoặc đổi nhãn bất đồng bộ. Nếu đổi preference làm view cần dựng lại, adapter phải khóa hành động bắt đầu trong lúc refresh và xác nhận đúng revision trình bày; không tái dùng một ack cũ làm chứng nhận cho font hoặc nhãn mới. Đây là phần việc tích hợp chưa được chương trình cài đặt.

`hintOffered` có thể hiện thành nút hoặc thông báo không chiếm điều khiển. Không tự mở một modal vào lúc robot đang di chuyển. Đề nghị trợ giúp không nên đẩy mất focus khỏi thao tác đang có; lời đề nghị cũng không được là âm thanh đơn độc.

### 9.4. Clock adapter chỉ phát một đoạn thời gian một lần

Bộ đếm `tick` không có ID riêng và không tự chống gọi trùng. Chủ clock phải bảo đảm không cộng cùng delta từ cả `_process` lẫn `_physics_process`. Nếu hai nguồn cùng cộng, thời gian đề nghị gợi ý sẽ trôi nhanh gấp đôi mà kiểm thử logic độc lập vẫn không phát hiện.

Khi pause, lựa chọn trợ giúp và menu có thể vẫn hoạt động, nhưng đồng hồ tập và nhận sự thật tiến triển của controller đang bị ngưng. Khi resume, bỏ dữ liệu input cũ và khôi phục đúng focus, không “bù” thời gian đọc menu vào thời gian cơ hội.

[Godot 4.5 về pausing](https://docs.godotengine.org/en/4.5/tutorials/scripting/pausing_games.html) mô tả process mode và lưu ý signals vẫn có thể gọi hàm khi node không xử lý. Vì vậy, chỉ dựa vào việc dừng một callback cập nhật chưa đủ bảo vệ controller; cần guard pause/token tại điểm nhận sự kiện và kiểm thử callback bất đồng bộ.

### 9.5. Chọn hành vi khi stream bị thiếu

Có ba cách hợp lệ tùy kiến trúc, nhưng phải chọn rõ:

1. **Stream cục bộ đồng bộ, đầy đủ:** gap là lỗi hợp đồng, giữ nguyên tiến triển và cho reset lượt.
2. **Có snapshot trạng thái đầy đủ:** đối chiếu snapshot theo phiên và ngữ cảnh, dùng điều kiện trạng thái để khôi phục; không làm lại tác dụng tưới chỉ để phát lại âm thanh.
3. **Có stream có thể replay:** yêu cầu phần còn thiếu trong cùng thế hệ, kiểm tra phiên và tính toàn vẹn trước khi phát tiếp.

Ví dụ dùng cách thứ nhất. Nó không có mạng, snapshot-world recovery hay bền vững qua sự cố tiến trình. Mã `gap` nên được log kỹ thuật; không biến thành thông báo đổ lỗi “Bạn thao tác sai”.

## 10. Độ khó ban đầu là một tập lựa chọn có ý nghĩa

### 10.1. Không để một preset thay đổi mọi thứ

Trong case này, mức `relaxed` và `standard` chỉ khác số luống cần vận dụng ở bước cuối. Mục tiêu vẫn là di chuyển rồi tưới, không thêm thời hạn, không bí mật tăng tốc robot và không giấu hướng dẫn.

Một sản phẩm lớn hơn có thể dùng một bảng được mô tả rõ:

| Chiều điều chỉnh | Ví dụ thay đổi | Không được suy ra tự động |
|---|---|---|
| Số việc phối hợp | Một đích trước, sau đó hai đích khác nhau | Người dùng nhiều hỗ trợ là không muốn thử hai đích |
| Tính khẩn cấp | Chọn không giới hạn thời gian hoặc có tùy chọn dài hơn trong một bài phụ | Người đọc chậm thì thiếu kỹ năng chiến lược |
| Độ rõ thông tin | Nhắc luật, trạng thái và mục tiêu hiện tại | Thông tin cơ bản phải bị giấu để tạo khó |
| Mức lời giải | Có gợi ý nơi thử hoặc ví dụ từng bước, do người chơi chọn | Cứ bật phụ đề là được lời giải |
| Giá phải trả khi thử lại | Vùng tập không mất tài nguyên; màn chính có checkpoint rõ | Thử lại nhiều phải bị phạt để học nhanh hơn |

Không bắt buộc mọi chiều đều có slider. Mỗi lựa chọn cần ảnh hưởng hiểu được, giữ nhất quán và có giá trị sử dụng thật.

[Xbox XAG 108](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-108-difficulty-options) nhấn mạnh nhiều tùy chọn độ khó, điều chỉnh theo cơ chế và đổi lựa chọn mà không mất tiến trình. Trong mô hình nhỏ, đổi yêu cầu tạo lại **lượt tập hiện tại** với thông báo rõ; không xóa các bước trước, không chạm save chính và không đánh giá người chơi. Trò chơi thật cần cho biết điều gì sẽ reset trước khi áp dụng.

### 10.2. Hiệu chỉnh bằng lựa chọn, không chẩn đoán

Một menu mở đầu có thể hỏi:

- “Bạn muốn xem ví dụ trước hay thử ngay?”
- “Bạn muốn tập một luống hay hai luống?”
- “Bạn có muốn giữ gợi nhắc điều khiển trên màn hình?”
- “Bạn có muốn mở lại phần tập bất cứ lúc nào?”

Đây là những câu hỏi về **cách chơi hiện tại**. Không cần hỏi tuổi, bệnh lý hay tự gắn kiểu người chơi để cài các lựa chọn này. Nếu có đề nghị thay đổi dựa trên việc thử, dùng câu cụ thể: “Bạn có muốn thử phiên bản một luống?” kèm giữ nguyên lựa chọn, không dùng “Bạn không đủ khả năng”.

Hiệu chỉnh ban đầu cũng có thể sai: một người đã hoàn thành nhanh vì quen thể loại nhưng vẫn chưa hiểu luật tưới riêng của trò chơi. Vì vậy, đừng khóa tùy chọn về sau hoặc tắt vĩnh viễn hướng dẫn chỉ vì hai sự kiện đầu đến nhanh.

### 10.3. Không tạo một bài thi khó hơn trò chơi chính

Các điều kiện phổ biến khiến tutorial vô tình thành rào cản:

- đòi nhấn chính xác vào một thời điểm mà gameplay chính không cần;
- bắt đọc trong lúc vẫn có thử thách chạy phía sau;
- bắt giữ tổ hợp phím trong khi cơ chế chính có thể dùng toggle;
- khóa retry sau một số lần, dù vùng tập không có chi phí;
- không cho rời hoặc mở cài đặt trước bài đầu;
- yêu cầu một tuyến đường duy nhất trong khi nhiều đường đều hợp lệ.

Để kiểm tra, so từng điều kiện hoàn thành tutorial với luật thật của màn chính. Điều kiện thêm vào chỉ để tiện viết test cần được loại bỏ hoặc giải thích rõ. Kiểm thử một controller dễ không có giá trị nếu nó nhận một loại sự kiện mà gameplay thật không bao giờ phát.

## 11. Xem lại, thử lại và lưu tiến trình hướng dẫn

### 11.1. Ba việc không giống nhau

**Xem lại nội dung** chỉ mở một tấm hướng dẫn hoặc ví dụ; không cần reset thế giới.

**Luyện lại** tạo một lượt tập mới và có thể đặt lại đạo cụ tập. Mọi reset phải giới hạn trong sandbox tập; đừng vô tình trả lại một vật phẩm hay nhân bản phần thưởng của màn chính.

**Tiếp tục hành trình chính** dùng trạng thái gameplay thật. Việc đóng hoặc bỏ qua hướng dẫn không được tự hoàn thành một nhiệm vụ chính không liên quan.

Chương trình chỉ mô phỏng luyện lại qua `replay`; nó giữ cấu hình truy cập và challenge, tăng epoch rồi xóa bản ghi của phiên tập cũ. Không lưu dữ liệu xuống đĩa. Nếu thêm lưu bền, cần một schema có phiên bản cho chính sách tutorial, mô tả rõ cờ “đã xem”, “đã hoàn thành bước” và “không muốn hiện lại” là ba điều khác nhau.

### 11.2. Đổi phiên không phải đổi người

`epoch` trong chương trình phân biệt các phiên luyện; nó không xác định một tài khoản hay cá nhân. Không dùng nó để thống kê hành vi giữa nhiều phiên sản phẩm như thể cùng một người. Cũng không dùng ID thiết bị làm bằng chứng danh tính.

Nếu người chơi đổi hồ sơ trong sản phẩm thật, toàn bộ callback của hồ sơ cũ phải mất hiệu lực theo tầng lifecycle cao hơn. Controller bài này không xây hồ sơ, nên không được giới thiệu nó như giải pháp xác thực hay quản lý nhiều người dùng.

### 11.3. Lịch sử cần nhỏ, đúng mục đích

`records` tối đa ba bản ghi của phiên tập, mỗi bản ghi một số hữu hạn đích. Đồng hồ cơ hội có trần 60.000 ms chỉ để tránh tăng vô hạn; trần không gây thất bại và không có ý nghĩa “đã chờ đủ lâu”.

Nếu cần log chẩn đoán, dùng ring buffer và giới hạn dung lượng. Không ghi mọi phím thô, nội dung người dùng nhập hoặc thông tin nhạy cảm chỉ để xem họ có hoàn thành tutorial. Tách log kỹ thuật phục vụ lỗi khỏi dữ liệu nghiên cứu có thỏa thuận riêng.

## 12. Kiểm tra trong bản dựng và diễn giải dữ liệu

### 12.1. Ma trận kiểm tra tối thiểu trong bản dựng

Một ma trận thực tế nên đi theo tình huống, không chỉ theo màn hình:

- Mở lần đầu, vào cài đặt trước khi tập, đổi phím rồi trở lại.
- Đọc chậm, để hướng dẫn mở lâu; không bị tự thất bại.
- Bỏ qua ngay, vào chơi rồi mở lại bài tập mà không mất tiến trình chính.
- Mất focus khi đang giữ một phím; trở lại không tự bắt đầu hoặc tự chọn tiếp.
- Đổi yêu cầu ở bước vận dụng; thông báo reset đúng lượt, cài đặt truy cập giữ nguyên.
- Callback tưới cũ đến sau khi retry; không cộng tiến triển mới.
- Luống hoặc cảnh chưa sẵn sàng; không cộng thời gian “có cơ hội”.
- Hoàn thành bằng phương án điều khiển thay thế đã hỗ trợ.
- Chữ lớn và tiếng Việt nhiều dấu trên viewport hẹp; các nút trợ giúp, skip và tiếp vẫn có thể tiếp cận.
- Tắt âm; thông tin chính không biến mất. Nếu hỗ trợ không nhìn màn hình, kiểm tra kênh thông tin và điều hướng phi thị giác riêng.
- Tập lại nhiều lần; không nhân đôi điểm, không tăng vô hạn số subscription hoặc widget.
- Tải lại bản dựng với schema tutorial mới; không đọc cờ cũ thành kết luận mới.

Các mục này là kế hoạch, **chưa được chạy trong bài**. Kiểm thử số học chỉ loại bớt một lớp lỗi trước khi dành thời gian cho engine, thiết bị và người chơi thật.

### 12.2. Dữ liệu học tập: mô tả đúng mẫu và kết quả

Nếu muốn biết đoạn mở đầu có hữu ích, đặt câu hỏi nhỏ: “Sau khi tự chọn tuyến mở đầu, người tham gia có tìm và tưới đúng một luống mới mà không cần gợi lời giải không?” Ghi rõ bối cảnh, nội dung đã được giới thiệu và định nghĩa gợi lời giải.

Đừng dùng một chỉ số “tỷ lệ hoàn thành” trộn tất cả:

- hoàn thành không gợi lời giải;
- hoàn thành sau gợi lời giải;
- chọn bỏ qua;
- dừng tự nguyện;
- gặp lỗi kỹ thuật/chưa có cơ hội;
- hết phiên mà không có đủ thông tin.

Không suy kết quả của người bỏ qua là thất bại hay thành công. Việc họ bỏ qua có thể có nhiều lý do mà dữ liệu không biết. Không suy cỡ chữ hay thiết bị là khả năng học.

Một thử nghiệm có người thật cần thỏa thuận tham gia, quyền dừng và cách thu thập dữ liệu tối thiểu. Tác giả cần tách nhận xét quan sát “đã mở hướng dẫn ba lần” khỏi suy đoán “không nhớ được luật”. Hỏi người chơi và xem tình huống trước khi thay toàn bộ mức khó.

## 13. Lỗi thường gặp và cách sửa

| Triệu chứng | Nguyên nhân có thể kiểm tra | Cách sửa hoặc thí nghiệm cụ thể |
|---|---|---|
| Người chơi đứng trong menu mà gợi ý liên tục xuất hiện | Timer chạy theo thời gian tường | Chỉ cộng cơ hội khi gameplay/input/view hợp lệ; test khoảng pause dài |
| Bấm nút tưới là tutorial báo xong dù luống chưa thay đổi | UI tự cấp sự kiện thành công | Đưa bằng chứng sang transaction gameplay đã xác nhận |
| Retry xong lập tức hoàn thành lại | Callback cũ bị gắn token mới | Chụp token khi tạo công việc; test callback cũ sau generation đổi |
| Đọc hết chưa kịp thì chữ biến mất | Tutorial dùng timeout đóng UI | Chờ xác nhận hoặc cho tùy chỉnh; giữ đường xem lại |
| Phím gợi ý không giống cấu hình | Văn bản viết cứng | Phân giải action label theo binding hiện hành, refresh khi remap |
| Người chơi đổi chữ lớn thì bài tự giảm yêu cầu | Gộp truy cập vào preset năng lực | Tách preference và challenge; test mọi tổ hợp không tự liên kết |
| Đã tưới một luống hai lần mà qua yêu cầu hai luống | Đếm số sự kiện thay vì định danh đích | Kiểm tra tập đích khác nhau hoặc model đúng loại nhiệm vụ |
| Controller báo gap trong mọi phiên dù không mất sự kiện | Lọc bus toàn cục sau khi gắn sequence | Stream riêng hoặc thiết kế snapshot/sequence phù hợp; không nới guard tùy tiện |
| Một lần bấm vừa đóng hướng dẫn vừa tưới | Input bị hai tầng tiêu thụ | Quy định input ownership và neutral-to-press khi đổi ngữ cảnh |
| Sau khi quay lại, focus nằm sau popup | Chưa quản lý focus modal | Chỉ định focus đầu, khóa phạm vi và khôi phục mục hợp lệ |
| Bỏ qua hướng dẫn vẫn ghi “đã thành thạo” | Gộp tuyến ra với thành tích | Lưu route riêng; không tạo cờ thực hiện giả |
| Hai chế độ có tỷ lệ hoàn thành khác nên kết luận chế độ A dạy tốt hơn | Người tự chọn, mẫu khác nhau | Báo theo tuyến và bối cảnh; không suy nhân quả từ lựa chọn quan sát |
| Hoàn thành lần đầu nhanh nhưng màn sau vẫn bối rối | Chỉ kiểm tra thao tác lặp lại | Thêm bài chuyển bối cảnh có cùng luật, không thêm nhiều biến một lúc |
| Bài tập mô phỏng chạy đúng nhưng UI thật vẫn không đọc được | Nhầm logic với trải nghiệm | Kiểm tra font, layout, thiết bị, âm/narration và task thật riêng |
| Luyện lại làm tăng điểm chính | Vùng tập dùng transaction phần thưởng thật | Sandbox dữ liệu và sự kiện; kiểm tra score trước/sau nhiều vòng |
| Hệ thống tự mở lời giải lúc đang hành động | Gộp đề nghị với chấp nhận hỗ trợ | Giữ hai trạng thái riêng; gợi ý không giành focus |

## 14. Bài thực hành

Mỗi bài dưới đây độc lập, bắt đầu từ instance mới trừ khi đề nêu chuỗi đưa đến bước vận dụng. Không cộng dữ kiện giữa các bài. Có thể dùng các helper `cmd`, `begin`, `fact` và `finishStage` trong chương trình.

### Bài 1. Đồng hồ nào đang trôi?

Tạo instance mới và gọi `begin`. Thực hiện:

1. `tick(1000, opportunity=false)`.
2. `tick(1000, opportunity=true)`.
3. `pause=true`, sau đó một `tick(1000,true)`.
4. `pause=false`, sau đó `tick(999,true)`.
5. `tick(1000,true)`.
6. `tick(1,true)`.

Lập bảng `opportunityMs` và `hintOffered` sau mỗi dòng. Cuối chuỗi, `hintVisible`, `mode` và `records` là gì? Giải thích vì sao chưa được kết luận người chơi đã không hiểu sau ba giây.

### Bài 2. Lặp, thiếu và không liên quan

Instance mới ở bước move đã bắt đầu. Gọi bốn `fact` theo thứ tự, tất cả dùng token hiện hành:

1. `seq=1, kind=watered, target=bed-a`.
2. `seq=1, kind=arrived, target=leaf-sign`.
3. `seq=3, kind=arrived, target=leaf-sign`.
4. `seq=2, kind=arrived, target=leaf-sign`.

Hãy ghi mã trả về, `lastSeq` và `mode` sau từng sự kiện. Sau đó gọi `next`. Kết quả record có trợ giúp không? Sửa adapter nào nếu stream gốc là stream gameplay toàn cục có nhiều sự kiện khác mà tutorial không nhận?

### Bài 3. Đổi yêu cầu sau khi đã quan sát kết quả

Dùng instance mới, chạy xong hai bước đầu bằng `finishStage`. Bước transfer đang `intro`, challenge `relaxed`. Bắt đầu, phát `arrived/bed-b` rồi `watered/bed-b` bằng hai số sequence liên tiếp. Chụp token hiện tại.

Trước khi gọi `next`, người chơi chọn đổi sang `standard` qua lệnh `challenge` với token vừa chụp. Hỏi:

- Bước nào và mode nào sau thay đổi? Những record trước đó có bị xóa không?
- `next` dùng token cũ trả gì?
- Sau `ack` và `begin` cho lượt mới, chỉ làm `bed-b` có đủ chưa?
- Cần thêm hai `fact` nào để hoàn thành?
- Bản ghi cuối cùng mang challenge nào?

Nêu thông tin UI phải cho biết trước khi áp dụng để tránh làm người chơi bất ngờ.

### Bài 4. Bỏ qua và mở lại

Instance mới hoàn thành bước move rồi gọi `next`, đến intro của water. Chụp token. Gọi `skip`, sau đó `replay`. Gửi lại một `ack` mang token trước khi skip.

Ghi route, số record ngay sau skip; epoch, stage và số record sau replay; kết quả callback cũ. Việc này có chứng minh người chơi đã làm được bước water không? Có nên tự động mở khóa nội dung chính dựa trên `route=skipped`?

### Bài 5. Truy cập không phải lời giải

Instance mới đã bắt đầu bước move. Gọi:

```javascript
o.apply({
  type:"access",
  textScale:2,
  captions:false,
  actionLabel:"Phím G"
});
```

Sau đó phát `arrived/leaf-sign` đúng sequence và gọi `next`. Không gọi `help`. Xác định `outcome` của record và các preference còn giữ. Viết một kiểm thử chống hồi quy bảo đảm đổi cỡ chữ không tự đổi challenge hay targets. Đề xuất cách cải thiện mô hình nếu muốn phân biệt nhắc phím, nhắc luật và mở lời giải, thay vì chỉ có một cờ `hintVisible`.

### Bài 6. Không biến một bảng tổng hợp thành kết luận dạy tốt hơn

Dữ liệu sau hoàn toàn tổng hợp, không lấy từ người thật. Mỗi build có sáu phiên đã đăng ký cùng task “tìm và tưới một luống mới”; tất cả phiên đều có trong mẫu:

| Kết quả ở task sau đoạn mở đầu | Build A | Build B |
|---|---:|---:|
| Hoàn thành, không gợi lời giải | 2 | 3 |
| Hoàn thành, có gợi lời giải | 1 | 1 |
| Bỏ qua/không làm task | 1 | 0 |
| Dừng tự nguyện trước kết quả | 0 | 1 |
| Lỗi kỹ thuật, chưa có cơ hội thực hiện | 1 | 0 |
| Thiếu kết quả, chưa rõ lý do | 1 | 1 |

Tính tỷ lệ hoàn thành không gợi lời giải trên toàn bộ phiên đăng ký. Tính thêm tỷ lệ hoàn thành có hoặc không gợi ý trên cùng mẫu, nhưng giữ hai loại riêng trong báo cáo. Nêu ít nhất bốn lý do không được nói “B đã chứng minh dạy tốt hơn A”. Viết một kế hoạch kiểm tra tiếp theo có quyền dừng và không thu dữ liệu sức khỏe hay phím thô không cần thiết.

<details>
<summary>Đáp án gợi ý và cách tự đối chiếu</summary>

**Bài 1.** Sau sáu dòng, đồng hồ lần lượt là 0, 1000, 1000, 1999, 2999, 3000 ms. Cờ đề nghị chỉ true ở dòng cuối. Trong lúc pause, `tick` trả `paused`; các tick còn lại trả `clocked`. Cuối chuỗi `hintVisible=false`, `mode=practice` và `records=[]`. Không có lời giải tự mở, thất bại hay record hoàn thành. Ba giây là thời gian logic được adapter gắn cờ có cơ hội; không chứa bằng chứng về đọc hiểu hay quan sát người thật.

**Bài 2.** Kết quả lần lượt:

| Sự kiện | Mã trả về | `lastSeq` | `mode` |
|---|---|---:|---|
| Tưới A, seq 1 | `irrelevant` | 1 | practice |
| Đến biển, seq 1 | `duplicate` | 1 | practice |
| Đến biển, seq 3 | `gap` | 1 | practice |
| Đến biển, seq 2 | `observed` | 2 | review |

Sự kiện không liên quan vẫn chiếm một số trong stream cục bộ hợp lệ. Gap không làm đổi snapshot. `next` chuyển sang water và tạo record move có `outcome=completed`. Nếu adapter thực tế lọc một stream toàn cục, phải thiết kế số thứ tự cục bộ sau khi xác định tập sự kiện nhận, hoặc dùng hợp đồng watermark/snapshot khác phù hợp. Không thể xem mọi khoảng trống toàn cục là sự kiện tutorial mất; không được bỏ guard bằng cách gán `lastSeq=e.seq` trước khi kiểm tra.

**Bài 3.** Sau tưới B trong relaxed, mode là review. Đổi challenge tạo generation mới và reset lượt hiện tại về intro, stage vẫn transfer; hai record move và water giữ nguyên. `completed=[]` và `lastSeq=0` của lượt mới. `next` mang token cũ trả `stale`. Sau ack/begin mới, arrival B rồi water B trả `arrival-recorded` và `progressed`; cần `arrived/bed-c`, `watered/bed-c` tiếp theo để vào review, rồi chọn next. Record cuối mang `standard` và có cả B/C. UI cần nói rõ “Đổi yêu cầu sẽ tập lại bước hiện tại, các bước trước và cài đặt được giữ”; người chơi có lựa chọn không áp dụng. Code không tự mở popup xác nhận này.

**Bài 4.** Ngay sau skip: `mode=done`, `route=skipped` và một record move; water chưa có record. Replay tăng epoch từ 1 lên 2, stage trở về 0 và records về rỗng. Callback ack cũ trả `stale`. Không có bằng chứng thực hiện water. Việc vào trò chơi sau skip là chính sách cho tuyến hướng dẫn tùy chọn; nó không được tự giả lập thành tích hoặc mở khóa nhiệm vụ dựa trên một sự kiện chưa xảy ra. Nếu nội dung chính không cần cờ hoàn thành hướng dẫn, cứ mở tuyến ra mà không bịa record.

**Bài 5.** Record move là `completed` vì trong lượt đó chưa mở gợi ý. `textScale=2`, `captions=false` và `actionLabel="Phím G"` vẫn giữ sau chuyển bước; challenge vẫn relaxed. Kiểm thử có thể chụp challenge/targets trước lệnh access rồi so sánh sau, bên cạnh kiểm tra preference đã đổi. Nếu tách ba kiểu hỗ trợ, thay một boolean bằng sự kiện có loại hữu hạn, bản ghi riêng theo lượt và phiên; mô tả việc gì thực sự đã hiện. Nhắc phím không tự xem là mở lời giải, và record đó vẫn không phải đánh giá năng lực. Không lưu nội dung cá nhân để phân loại người chơi.

**Bài 6.** Không gợi ý: A = 2/6 = 33,3%; B = 3/6 = 50,0%. Có hoặc không gợi ý: A = 3/6 = 50,0%; B = 4/6 = 66,7%. Trong phần báo cáo phân loại, một phiên có gợi ý vẫn là có gợi ý, không đổi tên thành thành công độc lập.

Ít nhất các giới hạn sau cần giữ: dữ liệu là giả lập; chỉ sáu phiên/build; chưa có kế hoạch phân bổ hoặc cân bằng kinh nghiệm trước; khác biệt thiếu dữ liệu/lỗi kỹ thuật/dừng; chỉ một task cụ thể; chưa đo duy trì hay chuyển kiến thức; không có bằng chứng về sở thích/cảm nhận. Không xóa các phiên chưa có kết quả để tỷ lệ trông đẹp hơn và không diễn giải dừng tự nguyện là thất bại học tập.

Kiểm tra tiếp theo có thể cố định bản dựng, task và cấu hình nền; ghi nhận kinh nghiệm trước bằng câu hỏi lựa chọn ngắn nếu cần; phân bổ phù hợp kế hoạch so sánh; định nghĩa trước kết quả và hỗ trợ nội dung; giữ nguyên quyền mở tùy chọn, bỏ qua và dừng; thu thời điểm/sự thật tối thiểu theo thỏa thuận. Quan sát và hỏi người chơi về lý do, không suy từ thiết bị hoặc preference. Dữ liệu chỉ dùng đúng mục đích, bảo vệ phiên và cho biết giới hạn mẫu. Chưa được gọi đó là bằng chứng nhân quả trước khi thiết kế, thu thập và phân tích thật sự hỗ trợ kết luận.

</details>

## 15. Câu hỏi tự kiểm tra

1. Vì sao `ack` không nên có tên “người chơi đã hiểu”?
2. Một `watered` ở bước move không giúp hoàn thành nhưng vẫn tăng `lastSeq`; điều này có mâu thuẫn không?
3. Vì sao đề nghị trợ giúp và mở trợ giúp là hai trạng thái?
4. Đổi phím, chữ lớn và giảm số luống có cần nằm trong một preset chung không?
5. Vì sao token phải được chụp lúc công việc bắt đầu chứ không lúc callback chạy?
6. `completed` trong record chứng minh gì, và không chứng minh gì?
7. Khi controller báo gap, vì sao không nên tự tạo lại hành động tưới để “chữa”?
8. Những điều gì phải kiểm tra trong engine và với người chơi thật ngoài chương trình ở bài này?

<details>
<summary>Giải thích để đối chiếu</summary>

1. Ack chỉ là lời xác nhận kỹ thuật từ adapter rằng view tương ứng đã chuẩn bị. Khả năng nhìn, nghe, đọc được và hiểu là các tầng bằng chứng khác. Đặt tên quá lớn dễ dẫn đến cờ nghiệp vụ sai.
2. Không mâu thuẫn khi stream theo lượt được khai báo chứa cả các loại sự kiện đó. Sequence là trật tự stream, còn relevance là ý nghĩa với bước. Nếu stream nguồn có quy tắc khác, phải đổi adapter chứ không ngầm đổi định nghĩa tại mỗi nhánh.
3. Đề nghị giữ quyền lựa chọn và tránh giành focus/tiết lộ lời giải ngoài ý muốn. Người cần hỗ trợ có thể chủ động mở sớm, còn người muốn tự thử có thể bỏ qua đề nghị.
4. Không. Đó là các chiều khác nhau: binding, trình bày và yêu cầu nhiệm vụ. Có thể có preset tiện dụng, nhưng không được khóa các chiều hoặc suy người chơi cần mức thử thách nào chỉ từ lựa chọn tiếp cận.
5. Nếu đọc token mới khi callback chạy, kết quả của lượt cũ bị khoác ngữ cảnh mới. Mang token gốc cho phép guard từ chối khi retry, đổi bước hoặc mở phiên mới.
6. Nó nói điều kiện khai báo đã xảy ra trong lượt được ghi, và lượt đó không mở cờ trợ giúp của mô hình. Không chứng minh trí nhớ, chuyển giao, không từng được giúp trước đây, mức thích thú hoặc năng lực cá nhân.
7. Sự kiện đã bị thiếu có thể chỉ là lỗi truyền/log hoặc có tác dụng đã áp dụng trong thế giới. Phát lại hành động có thể tưới hai lần, tốn tài nguyên hoặc cấp phần thưởng lặp. Cần đồng bộ theo trạng thái/stream đã thiết kế, hoặc reset sandbox tập rõ ràng.
8. Luật và không gian thật, thứ tự input, focus, pause, callback bất đồng bộ, font/layout tiếng Việt, các kênh thay thế, thiết bị, lưu/khôi phục và tác dụng lên tiến trình chính. Với người thật còn có quyền lựa chọn, rõ ràng, nhịp độ, lý do gặp khó và hiệu quả chuyển bối cảnh; thử nghiệm số không thay thế các tầng này.

</details>

## 16. Checklist nghiệm thu / rà soát

- [ ] Mỗi bước có mục tiêu ngắn, điều kiện quan sát rõ và nguồn sự thật gameplay.
- [ ] Gợi nhắc dùng binding hiện tại; đổi phím không để chữ cũ ở tutorial.
- [ ] View có đường trở lại, cài đặt hoặc bỏ qua ngay cả khi chưa bắt đầu tập.
- [ ] Không dùng thời gian đọc/menu/mất focus làm điểm thất bại.
- [ ] Đồng hồ cơ hội có một chủ sở hữu và hợp đồng không cộng trùng.
- [ ] Đề nghị trợ giúp không tự mở lời giải hoặc chiếm focus.
- [ ] Retry/đổi bước/replay tạo ngữ cảnh mới và chặn callback cũ.
- [ ] Các preference truy cập độc lập với yêu cầu thử thách và được giữ khi tập lại.
- [ ] Skip không giả tạo record thành thạo; mở lại không nhân đôi thưởng/đăng ký sự kiện.
- [ ] Chọn rõ cách xử lý stream gap, pause và bất đồng bộ trong adapter.
- [ ] Có test chuyển bối cảnh và các kiểm tra thật về input, font, layout, âm/narration mà sản phẩm tuyên bố hỗ trợ.
- [ ] Báo cáo phân biệt logic đã chạy, thiết kế dự kiến, dữ liệu tổng hợp và bằng chứng thật; không có chẩn đoán hoặc tuyên bố tuân thủ từ một mô hình.

Điểm dừng tốt của phần mở đầu không phải “người chơi đã nghe hết lời giảng”, mà là **người chơi có đủ thông tin và quyền lựa chọn để tiếp tục, thử lại hoặc hỏi thêm mà hệ thống không hiểu sai trạng thái của họ**.

## 17. Tài liệu tham khảo

Các nguồn sau được mở kiểm tra khi biên soạn. Chúng hỗ trợ nguyên tắc hoặc API cụ thể được dẫn; toàn bộ robot, luống, threshold, controller, trace và bài tập trong bài là mô hình tự xây dựng. Không nguồn nào xác nhận số liệu là kết quả thử nghiệm với người thật. Khóa phiên bản engine và kiểm tra lại nguồn trực tuyến khi áp dụng.

1. [Xbox XAG 109 — Objective clarity](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-109-objective-clarity): mục tiêu có thể xem lại, hướng dẫn cơ chế và khả năng gọi lại khi cần.
2. [Xbox XAG 108 — Difficulty options](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-108-difficulty-options): lựa chọn thử thách, điều chỉnh theo cơ chế và đổi lựa chọn; không phải công thức tự phân loại người chơi.
3. [Xbox XAG 107 — Input](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-107-input): đầu vào thay thế và gợi nhắc cập nhật theo cấu hình.
4. [Xbox XAG 116 — Time limits](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-116-time-limits): thời gian đọc/thao tác UI ngoài cơ chế thử thách cốt lõi.
5. [Godot Engine 4.5 — Input examples](https://docs.godotengine.org/en/4.5/tutorials/inputs/input_examples.html): phân biệt sự kiện rời rạc và kiểm tra trạng thái đầu vào.
6. [Godot Engine 4.5 — Pausing games and process mode](https://docs.godotengine.org/en/4.5/tutorials/scripting/pausing_games.html): process mode, pause và giới hạn của việc chỉ ngừng vòng cập nhật.
