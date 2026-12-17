# Thiết kế kỹ năng, thời gian hồi và chi phí sử dụng

> **Trọng tâm bài học:** Thiết kế kỹ năng như một giao dịch có vòng đời: xác định điều kiện bắt đầu, chi phí giữ chỗ, thời điểm commit và các hạn hồi độc lập. **Nguyên tắc cốt lõi:** Chỉ một chủ sở hữu luật chơi được xác nhận chi phí và tác dụng; giao diện, hoạt ảnh và callback cũ không được tự trừ giá, hoàn tiền hoặc bỏ qua điều kiện dùng.

## Mục tiêu học tập

1. Tách định nghĩa kỹ năng dùng chung khỏi trạng thái của từng nhân vật và từng lần kích hoạt.
2. Phân biệt thời gian chuẩn bị, hồi riêng, khóa nhóm, hồi lượt tích trữ và khoảng hồi phục động tác.
3. Xây dựng cổng kiểm tra có mã lý do, không âm thầm trừ tài nguyên khi yêu cầu thất bại.
4. Giữ chỗ chi phí trước một hành động có độ trễ, rồi xác nhận hoặc giải phóng đúng một lần.
5. Tính hồi lượt bằng deadline trên đồng hồ mô phỏng và xử lý mốc bằng nhau theo thứ tự đã công bố.
6. Viết kiểm thử cho hủy, lặp yêu cầu, đổi đối tượng, đổi cảnh và bảo toàn tài nguyên.

Một nút “Tưới sương” trông đơn giản: bấm nút, bình tưới nghiêng, cây nhận nước, biểu tượng bắt đầu đếm ngược. Nhưng nếu người chơi bấm hai lần trong cùng khung hình, mở menu khi đang chuẩn bị, chuyển cảnh đúng lúc nước sắp chạm cây, hoặc mua hạt giống bằng phần nước đã hứa dùng cho kỹ năng, bốn dòng xử lý ban đầu không còn đủ.

Trong bài này, **kỹ năng** là một hành động có điều kiện và vòng đời, không nhất thiết là hành động đối kháng. Chúng ta dùng robot làm vườn, chậu cây, lượng nước và năng lượng hư cấu. Mục tiêu là làm cho một lần sử dụng có ý nghĩa rõ ràng: lúc nào được nhận yêu cầu, lúc nào thực sự trả giá, lúc nào tạo tác dụng, và lúc nào được thử lần tiếp theo.

## 1. Bối cảnh và kiến thức đầu vào

Bạn nên biết biến trạng thái, hàm, danh sách/bản đồ, vòng lặp cập nhật và khái niệm bước mô phỏng cố định. Ví dụ chính dùng JavaScript chạy trong Node.js, không cần engine. Một **tick** là một bước logic; trong bối cảnh bài, 20 tick tương ứng một giây mô phỏng. Chọn 20 chỉ để các mốc dễ tính, không phải khuyến nghị tần số vật lý cho mọi trò chơi.

Các thuật ngữ quan trọng:

| Thuật ngữ | Nghĩa trong bài | Không được đánh đồng với |
|---|---|---|
| Skill definition | Dữ liệu bất biến: giá, thời gian, loại tác dụng | Số lượt còn lại của người chơi |
| Activation | Một lần sử dụng có token riêng | Nút đang sáng trên giao diện |
| Cost | Lượng tài nguyên phải tiêu khi xác nhận thành công | Mọi lượng đang hiển thị trong túi |
| Reservation | Lượng đã giữ cho một hành động chưa xác nhận | Một lần tiêu rồi tự cộng lại tùy ý |
| Cooldown | Hạn sớm nhất được bắt đầu lần dùng tiếp theo | Thời gian hoạt ảnh còn chạy |
| Charge | Lượt sử dụng có thể tích trữ tới một trần | Tổng số lần dùng trong cả màn |
| Commit | Ranh giới xác nhận chi phí và tác dụng của mô hình | Việc chỉ mới nhận yêu cầu |
| Recovery | Khoảng nhân vật chưa nhận hành động mới sau xác nhận | Deadline hồi charge |
| Epoch | Thế hệ của cảnh/phiên ngữ cảnh | Thời gian tính bằng giây |

Không cần hệ thống lớn để dùng những phân biệt này. Ngược lại, chúng giúp nguyên mẫu nhỏ tránh phải vá từng lỗi bằng một biến Boolean khác.

## 2. Ba lớp dữ liệu và một chủ sở hữu quyết định

### 2.1. Định nghĩa không phải trạng thái đang chạy

Giả sử cả mười robot dùng cùng một loại tưới sương. Dữ liệu “tốn 30 nước, chuẩn bị 4 tick” có thể dùng chung. Nhưng robot A đang còn một lượt, robot B còn hai lượt; không được đặt trường `charges` thay đổi trực tiếp trên tài nguyên định nghĩa dùng chung.

Tách ba lớp:

- **Định nghĩa kỹ năng:** ID ổn định, chi phí, loại tài nguyên, thời gian, giới hạn lượt, loại mục tiêu và hàm tạo kế hoạch tác dụng.
- **Trạng thái theo chủ sở hữu:** kỹ năng đã mở hay chưa, charge hiện tại, hạn hồi riêng, hạn hồi lượt tiếp, hiệu chỉnh của nhân vật.
- **Trạng thái theo activation:** token, thời điểm bắt đầu, hạn xác nhận, handle đối tượng, chi phí/thời gian đã chốt và lượng giữ chỗ.

Một kỹ năng không có thời gian chuẩn bị vẫn cần hai lớp đầu. Một kỹ năng nhiều giai đoạn cần lớp thứ ba để không nhầm callback của lần cũ với lần mới.

### 2.2. Luật chơi quyết định, giao diện chỉ xin phép và trình bày

Một trình tự dễ gây lỗi là:

1. Giao diện thấy còn 30 nước.
2. Giao diện tự trừ 30 và phát hoạt ảnh.
3. Script cây tự tăng độ ẩm khi nhận tín hiệu hoạt ảnh.
4. Script kỹ năng tự khởi động một timer khác.
5. Nếu một trong bốn bước thất bại, một script khác cố hoàn tiền.

Không có điểm nào biết cả giao dịch đã thành công hay chưa. Thay vào đó, một hệ thống luật chơi sở hữu trạng thái chuẩn. Input gửi ý định; hệ thống đó kiểm tra, tạo activation, rồi thực hiện commit hoặc hủy. Hoạt ảnh, âm thanh, hiệu ứng và UI nhận kết quả đã được xác định.

“Chủ sở hữu duy nhất” không có nghĩa toàn bộ trò chơi phải nằm trong một tệp. Các mô-đun có thể tách riêng, nhưng phải có hợp đồng rõ: ai được thay đổi tài nguyên, ai được đổi charge và ai xác nhận thay đổi của cây. Đối tượng hiển thị không được trở thành tác giả thứ hai của cùng một sự kiện.

### 2.3. Khả dụng là một truy vấn, không phải lời hứa

Bạn có thể cung cấp truy vấn để UI hiện “còn thiếu 4 năng lượng”. Tuy nhiên, trạng thái có thể thay đổi sau truy vấn: người chơi bước xa hơn, một hoạt động khác giữ tài nguyên, hoặc chậu cây bị thay thế.

Vì thế cần hai tầng kiểm tra:

- **Trước khi nhận:** đủ điều kiện để bắt đầu và có thể giữ chỗ.
- **Tại commit:** các điều kiện bắt buộc vẫn đúng trước thay đổi không thể coi như chưa xảy ra.

Tài liệu Gameplay Ability của Epic cũng tách kiểm tra khả dụng, kích hoạt, commit chi phí/hồi và kết thúc. Ví dụ của bài lấy ý tưởng vòng đời, không sao chép mã hoặc cam kết tái hiện đầy đủ Gameplay Ability System. [Epic: Using Gameplay Abilities](https://dev.epicgames.com/documentation/unreal-engine/using-gameplay-abilities-in-unreal-engine).

## 3. Vòng đời: nhận yêu cầu chưa có nghĩa là đã sử dụng

### 3.1. Các trạng thái nhỏ, ý nghĩa cụ thể

Một hành động có thể đi theo chuỗi:

`Idle → Preparing → Commit → Recovering → Idle`.

Không nhất thiết lưu cả năm giá trị bằng enum. Trong chương trình, `pending` biểu diễn Preparing; deadline `lockUntil` biểu diễn Recovering; commit là một chuyển đổi đồng bộ, không phải trạng thái kéo dài. Cách biểu diễn nào cũng phải trả lời cùng các câu hỏi:

- Có được nhận yêu cầu mới không?
- Tài nguyên nào đang giữ?
- Có thể hủy không?
- Tác dụng đã xảy ra chưa?
- Ai dọn phần còn lại khi nhân vật hoặc cảnh kết thúc?

Sơ đồ cho mô hình làm vườn:

```mermaid
flowchart TD
    A["Ý định dùng kỹ năng và mã lệnh"] --> B{"Đúng cảnh và lệnh mới?"}
    B -- "Không" --> R["Từ chối; không tiêu chi phí"]
    B -- "Có" --> C{"Điều kiện bắt đầu còn hợp lệ?"}
    C -- "Không" --> R
    C -- "Có" --> D["Giữ tài nguyên và một charge; tạo token"]
    D --> E{"Hủy trước hạn xác nhận?"}
    E -- "Có" --> F["Giải phóng giữ chỗ; không tác dụng"]
    E -- "Không" --> G["Đến deadline; cập nhật hồi charge"]
    G --> H{"Nhân vật và handle đối tượng còn hợp lệ?"}
    H -- "Không" --> F
    H -- "Có" --> I["Commit: tiêu giá, giảm charge, đổi cây"]
    I --> J["Đặt hồi riêng, khóa nhóm và recovery"]
    J --> K["UI và hiệu ứng đọc trạng thái/kết quả"]
```

Sơ đồ không nói rằng một callback timer có thể tự bỏ qua kiểm tra ở nút H. Mũi tên G đến H chính là phần dễ thiếu khi nguyên mẫu phát triển thành trò chơi có chuyển cảnh và hoạt động song song.

### 3.2. Lệnh, activation và tác dụng là ba danh tính khác nhau

Một **lệnh** biểu diễn ý định đầu vào. Một lệnh có thể bị từ chối mà không sinh activation. Nếu lệnh được nhận, activation có token để hủy hoặc theo dõi. Tác dụng tạo ra ở commit có thể có ID riêng khi trò chơi cần đồng bộ nhiều bên.

Trong ví dụ:

- `seq` tăng dần theo actor, không tái dùng trong vòng đời runtime.
- `epoch` đổi khi cảnh đổi.
- Token ghép hai giá trị, chẳng hạn `"2:17"`.
- Lệnh đã xét, dù bị từ chối vì đang bận, không được tự chạy lại khi tình trạng bận hết.

Điều cuối tránh tình huống một nút gửi lặp cùng lệnh cũ; vài giây sau cooldown hết thì nước bị tiêu mà người chơi không bấm thêm. Nếu muốn hỗ trợ “giữ nút để lặp”, bộ input phải phát các ý định mới theo chính sách rõ ràng, không biến một yêu cầu cũ thành quyền thực thi vô thời hạn.

Token không phải chứng thư xác thực hay giải pháp mạng hoàn chỉnh. Trong ví dụ đơn tiến trình, nó chỉ ngăn nhầm lần sử dụng và callback trong một runtime còn sống.

### 3.3. Hủy trước và sau commit phải khác nhau

Bài chọn một luật dễ kiểm tra:

- Hủy khi đang chuẩn bị: giải phóng giữ chỗ; không tiêu giá, không mất charge, không khởi động cooldown.
- Mất điều kiện ở deadline: thất bại; xử lý như giải phóng giữ chỗ.
- Hủy sau commit: không còn activation chuẩn bị để hủy; không cộng trả tài nguyên và không đảo ngược độ ẩm.
- Đổi cảnh: hủy pending cũ, đổi epoch; các deadline và tài nguyên của nhân vật được giữ.

Đây là **lựa chọn thiết kế**, không phải luật phổ quát. Một trò chơi có thể tính phí bắt đầu, phạt hủy hoặc hoàn một phần. Nhưng phải viết luật bằng số và kiểm thử từng nhánh. “Nếu bị ngắt thì hoàn lại” chưa đủ: hoàn phần nào, theo giá nào, sau khi cap thay đổi ra sao, có thể gọi hai lần không?

## 4. Chi phí và giữ chỗ: bảo toàn trước, cảm giác sau

### 4.1. Tiền trong ví khác với tiền còn có thể tiêu

Ký hiệu:

- `R`: tài nguyên thực đang sở hữu.
- `H`: tổng lượng đang giữ cho các activation chưa commit.
- `A = R - H`: lượng còn có thể dùng cho yêu cầu khác.

Bất biến tối thiểu:

`0 ≤ H ≤ R ≤ Rmax`.

Trong runtime một pending của bài, `H` chỉ là giá của pending đó. Khi nhiều hành động có thể chồng nhau, `H` phải là tổng của một sổ giữ chỗ theo token, không phải một biến Boolean “đã khóa nước”.

Ví dụ: robot sở hữu 120 nước. Tưới sương giữ 30, nên available còn 90. Một máy đổi đồ xin 20 qua cùng cổng tài nguyên: được phép; ví còn 100, available còn 70. Khi tưới commit, ví giảm còn 70. Nếu máy đổi đồ xin 91 trước đó, phải từ chối chứ không lấy phần đã hứa cho tưới.

Giữ chỗ giải quyết cạnh tranh tài nguyên bằng hợp đồng. Nó không giúp nếu một script vẫn viết trực tiếp `water -= amount` ở ngoài cổng chung.

### 4.2. Tại sao không trừ ngay rồi cộng lại?

Trừ trước có thể đúng nếu được mô hình hóa như escrow hoặc giao dịch. Nhưng “trừ rồi cộng giá cũ khi hủy” thường hỏng bởi:

- Gọi hủy hai lần sinh thêm tài nguyên.
- Hoàn vào ví đã đầy làm mất một phần không được giải thích.
- Tăng/giảm giá giữa lúc chuẩn bị khiến hoàn theo sai phiên bản.
- Lần kích hoạt cũ hoàn tiền cho lần mới do thiếu token.
- Một callback thất bại sau khi đã tạo tác dụng vẫn kích hoạt nhánh hoàn.

Giữ chỗ chưa thay đổi `R`, nên hủy chỉ xóa `H`; không có phép cộng hoàn. Commit thực hiện một phép trừ thực duy nhất. Chính sách này giảm số đường đi cần chứng minh, nhưng cần UI thể hiện rõ: “120 tổng, 90 khả dụng”, hoặc tạm làm mờ phần đã hứa dùng.

### 4.3. Nhiều tài nguyên phải cùng thành công hoặc cùng thất bại

Một kỹ năng tốn 30 nước và 4 năng lượng không nên chạy:

- Trừ nước.
- Phát hiện thiếu năng lượng.
- Trả về thất bại.

Hãy kiểm tra toàn bộ giá trước, rồi thực hiện một thay đổi đồng bộ. Trong mô hình đơn luồng, có thể tính kế hoạch bằng dữ liệu thuần rồi áp dụng liên tiếp mà không gọi `await` hoặc callback có tác dụng phụ ở giữa.

Nếu cần gọi engine để sinh đối tượng có thể thất bại, đừng gọi thất bại đó là “atomic” chỉ vì mã nằm trong một hàm. Có thể chuẩn bị các tài nguyên trước commit; hoặc ghi một kết quả logic bền vững rồi cho presentation thử thực hiện lại. Các giao dịch qua nhiều dịch vụ, mạng hay ổ đĩa cần thiết kế riêng; chương trình bên dưới không giải quyết chúng.

### 4.4. Giá phần trăm, giá theo thời gian và làm tròn

Với giá nguyên, quy tắc rõ ràng hơn giá float tích lũy. Nếu thiết kế dùng 2,5 đơn vị, có thể lưu “nửa đơn vị” bằng số nguyên; với phần trăm phải công bố cách lượng tử hóa.

Ví dụ quy ước: giá gốc 25, hệ số 80%, làm tròn lên một lần ở lúc tạo activation:

`cost = ceil(25 × 80 / 100) = 20`.

Nếu sau đó có giảm thêm 10%, “áp dụng nối tiếp rồi làm tròn mỗi bước” có thể khác “nhân mọi hệ số rồi làm tròn cuối”. Không chọn dựa vào kết quả nào thuận mắt trong một ca. Viết thứ tự modifier, miền giá trị và thời điểm snapshot thành hợp đồng.

Với kỹ năng giữ để tưới liên tục, cần thêm chu kỳ tính giá. Có thể tiêu từng nhịp 5 tick; tại mỗi nhịp xác nhận đủ giá trước khi thêm nước. Đừng tiêu một giá cho khung hình hiển thị rồi cho tác dụng theo tick vật lý, vì số FPS sẽ làm thay đổi tỷ lệ chi phí/tác dụng.

## 5. Sáu loại thời gian và hai đồng hồ không được trộn

### 5.1. Đếm đúng thứ đang chờ

| Đại lượng | Câu hỏi trả lời | Mốc ví dụ của mist |
|---|---|---|
| Cast / preparation | Mất bao lâu từ lúc nhận đến commit? | 4 tick |
| Cooldown riêng | Khi nào được bắt đầu mist tiếp? | Commit + 12 tick |
| Khóa nhóm | Khi nào kỹ năng khác cùng nhóm tay được bắt đầu? | Commit + 3 tick |
| Recovery | Khi nào actor hết khóa động tác chung? | Commit + 2 tick |
| Recharge | Khi nào hồi thêm một lượt trong kho charge? | Chu kỳ 20 tick |
| Thời lượng tác dụng | Tác dụng tồn tại trong thế giới bao lâu? | Bài này tăng độ ẩm tức thời, không tự hết |

Một biểu tượng có thể bị chặn bởi nhiều điều kiện cùng lúc. Việc cooldown riêng về 0 không đảm bảo dùng được nếu charge bằng 0 hoặc actor đang chuẩn bị grow.

Không lấy thời lượng hoạt ảnh làm một trong các deadline trên một cách ngầm định. Khi animator đổi tốc độ phát, luật tài nguyên không nên tự đổi. Nếu muốn tốc độ hoạt ảnh ảnh hưởng nhịp hành động, hãy dẫn xuất cả hai từ cùng cấu hình đã chốt.

### 5.2. Deadline và khoảng nửa mở

Nếu commit ở tick 4 và cooldown dài 12 tick, đặt `readyAt = 16`. Quy tắc:

- Chặn khi `now < readyAt`.
- Cho qua cổng cooldown khi `now >= readyAt`.

Khoảng bị chặn là `[4, 16)`. Ở tick 16 chính xác đã hết hồi. Đừng dùng `<=` ở một nơi nhưng `<` ở nơi khác rồi bù một tick trên UI.

Nếu chỉ giảm `remaining -= delta`, phải xử lý số âm, bước lớn và nguồn delta. Deadline thường dễ lưu và so sánh hơn. Nó không tự giải quyết mọi vấn đề: deadline phải cùng miền thời gian với `now`, được lượng tử hóa cùng cách và được điều chỉnh khi đổi clock origin.

### 5.3. Đồng hồ mô phỏng và đồng hồ thực

Trong bài, tất cả deadline kỹ năng dùng **tick mô phỏng**. Pause nghĩa là không nâng tick mô phỏng; một menu vẫn có thể tiếp tục vẽ bằng đồng hồ hiển thị khác. Slow motion có thể làm tick mô phỏng tiến chậm so với thời gian thực. Không được lấy `Date.now()` ở chỗ bắt đầu rồi so với số tick ở chỗ kiểm tra.

Trong trình duyệt, `performance.now()` dùng mốc thời gian đơn điệu, khác đồng hồ lịch có thể bị chỉnh. Nó vẫn không phải đồng hồ mô phỏng của trò chơi, và hành vi khi ngủ máy/đóng băng trang cần được xét riêng. [MDN: Performance.now](https://developer.mozilla.org/en-US/docs/Web/API/Performance/now); [W3C: High Resolution Time](https://www.w3.org/TR/hr-time-3/).

Nếu cho hồi kỹ năng trong khi ứng dụng tắt, đó là một luật sản phẩm khác, không phải cứ lưu deadline nội bộ là đủ. Phải xác định nguồn thời gian được tin cậy, giới hạn khoảng bù, xử lý đồng hồ lùi và cách thông báo kết quả. Nguyên mẫu offline không có nguồn tin cậy có thể chọn “không hồi khi tắt”, thay vì hứa một cơ chế chống sửa giờ mà chưa xây dựng.

### 5.4. Cùng tick thì ai trước?

Ví dụ quy định khi gọi `advanceTo(t)`:

1. Nếu pending đến hạn ở hoặc trước `t`, cập nhật charge tới đúng hạn đó.
2. Xử lý commit tại deadline, không phải tại lúc render muộn phát hiện ra.
3. Cập nhật charge từ đó tới `t`.
4. Đặt `now = t`; sau đó người gọi mới gửi các lệnh input của tick hiện tại.

Như vậy, ở tick commit, `advanceTo` thắng lệnh hủy gửi sau nó. Muốn cho input hủy cùng tick thắng, phải đổi thứ tự vòng lặp và kiểm thử lại, không chỉ sửa `cancel`.

Nhảy từ tick 0 sang 100 vẫn commit tưới ở tick 4. Timestamp sự kiện là 4; charge có thể đã đầy ở tick 100. Mô hình chỉ có một pending và không tự nhận lệnh theo thời gian, nên bước nhảy không bỏ qua những lần dùng tự động khác. Đây là giới hạn quan trọng; một hệ thống channel nhiều nhịp phải xử lý tất cả mốc nhịp phù hợp hoặc dùng phép gộp đã chứng minh tương đương.

## 6. Lượt tích trữ: dung lượng, tốc độ hồi và nhịp dùng khác nhau

### 6.1. Một charge không đồng nghĩa một timer

Kỹ năng mist giữ tối đa hai lượt. Sau mỗi commit nó mất một lượt. Ở ví dụ này, hồi lượt **tuần tự**:

- Tiêu lượt đầu tại tick 4, hẹn hồi tại 24.
- Tiêu lượt thứ hai tại tick 20, vẫn giữ mốc 24.
- Tại 24 hồi một lượt; vì còn thiếu một lượt, mốc kế là 44.
- Tại 44 đầy hai lượt; xóa deadline hồi.

Không dời mốc 24 thành 40 khi tiêu lượt thứ hai. Việc đó khiến người chơi mất tiến độ hồi của lượt đầu. Cũng không hồi cả hai ở 24: đó là mô hình hồi tất cả cùng lúc, không phải tuần tự.

Hồi **song song** là lựa chọn khác: mỗi lượt đã tiêu có deadline độc lập, ví dụ 24 và 40. Phải lưu đủ thông tin cho lựa chọn đó. Không thể chỉ đổi một dòng trong công thức tuần tự rồi vẫn giữ một deadline duy nhất cho mọi trường hợp.

### 6.2. Công thức bù bước lớn cho hồi tuần tự

Với:

- `q`: số lượt hiện có.
- `Q`: trần lượt.
- `n`: deadline hồi lượt kế, chỉ có khi `q < Q`.
- `R`: chu kỳ hồi một lượt, số nguyên dương.
- `t`: tick cần cập nhật.

Nếu `t < n`, chưa hồi. Nếu `t >= n`:

`elapsed = 1 + floor((t - n) / R)`

`restored = min(Q - q, elapsed)`

`q' = q + restored`

Nếu đã đầy, đặt `n' = null`. Nếu chưa đầy, đặt `n' = n + restored × R`.

Không cộng chu kỳ từ thời điểm “hôm nay mới cập nhật UI”, vì sẽ làm hồi chậm khi FPS thấp. Không tích lũy tiến độ ẩn sau khi đã đầy nếu thiết kế không cho phép. Một robot đầy lượt ở tick 1000 rồi dùng tại 1004 phải bắt đầu chu kỳ mới từ 1004, không lập tức hồi vì đã chờ lâu trước đó.

### 6.3. Cooldown vẫn có thể đi cùng charge

Charge giải quyết “có thể tích bao nhiêu lần dùng”. Cooldown giải quyết “giãn cách tối thiểu giữa các lần bắt đầu”. Hai thông số có thể cùng tồn tại để tránh hai lần dùng quá sát nhau ngay cả khi kho đầy.

Đối với grow: commit tại 6, hồi riêng xong tại 36, nhưng lượt duy nhất tới 46 mới hồi. Tại 36, UI không nên hiện “sẵn sàng” chỉ vì cooldown bằng 0. Nó nên hiện 0/1 lượt và còn 10 tick để có lượt.

Đối với một kỹ năng không có charge, không nên giả lập kho 1 mà hồi charge và cooldown hai nơi rồi quên nhất quán. Có thể bỏ charge khỏi thiết kế, hoặc viết rõ chúng là hai điều kiện có chủ đích như mô hình bài.

### 6.4. Không đánh giá cân bằng chỉ bằng thời gian hồi

Giả sử một kỹ năng tiêu 30 nước mỗi lần và có thể bắt đầu khoảng mỗi 16 tick trong điều kiện đủ lượt. Lượng nước tối đa 120 chỉ hỗ trợ một số lần dùng hữu hạn trước khi refill, dù cooldown đã hết. Một thay đổi giảm cooldown có thể gần như không ảnh hưởng một lượt chơi ngắn bị giới hạn bởi nước; trong một khu vực có refill liên tục, nó lại ảnh hưởng mạnh.

Hãy tách:

- **Burst:** số lần dùng gần nhau từ kho đầy.
- **Sustain:** số lần duy trì dài hạn sau khi charge và tài nguyên cùng tham gia.
- **Opportunity:** có đối tượng phù hợp và khoảng trống thao tác hay không.
- **Readability:** người chơi có hiểu tại sao bị từ chối và khi nào nên thử lại không.

Đây là các khía cạnh thiết kế độc lập. Không có một công thức cooldown tối ưu cho mọi thể loại.

## 7. Ví dụ hoàn chỉnh: hai dụng cụ chăm cây trong một nhà kính

### 7.1. Dữ kiện, đầu vào và đầu ra

Robot có 120 nước và 60 năng lượng. Một chậu dương xỉ tại tọa độ x = 2, robot tại x = 0; phạm vi hợp lệ là khoảng cách một chiều không vượt quá 5 đơn vị. Cây có độ ẩm trong `[0,100]` và chỉ số tăng trưởng trong `[0,10]`. Đây là thang điểm hư cấu, không phải mô hình sinh học.

| Trường | mist: tưới sương | grow: chăm tăng trưởng |
|---|---:|---:|
| Nước tiêu mỗi commit | 30 | 10 |
| Năng lượng tiêu mỗi commit | 4 | 12 |
| Chuẩn bị | 4 tick | 6 tick |
| Hồi riêng từ commit | 12 tick | 30 tick |
| Khóa nhóm tay từ commit | 3 tick | 3 tick |
| Recovery từ commit | 2 tick | 3 tick |
| Lượt tối đa | 2 | 1 |
| Hồi một lượt tuần tự | 20 tick | 40 tick |
| Tác dụng | +18 độ ẩm, chặn trên 100 | +5 tăng trưởng, chặn trên 10 |

Đầu vào là các lệnh `request`, `cancel`, thay đổi thế giới có kiểm soát và tick tăng dần. Đầu ra cần quan sát:

- Kết quả nhận/từ chối cùng mã lý do.
- Trạng thái tài nguyên tổng và available.
- Số charge, deadline hồi riêng và hồi charge.
- Trạng thái cây sau commit.
- Nhật ký hữu hạn cho trình bày/chẩn đoán.

Không có camera, hình ảnh, collider engine hoặc âm thanh trong chương trình. Phạm vi một chiều chỉ giúp kiểm tra lại điều kiện khoảng cách, không được giới thiệu như hệ thống tương tác vật lý hoàn chỉnh.

### 7.2. Những lựa chọn thiết kế cần bảo vệ bằng lý do

**Một pending trên mỗi actor:** giới hạn này khiến ownership và giữ chỗ dễ nhìn. Nếu sau này cho phép hai tay làm việc song song, cần sổ reservation theo token và chính sách khóa theo slot; không chỉ bỏ điều kiện `BUSY`.

**Chốt giá và thời gian lúc nhận:** mỗi pending lưu bản sao thông số. Nâng cấp dụng cụ giữa lúc chuẩn bị không làm giá nhảy bất ngờ. Nếu thiết kế muốn giá thay đổi ngay, phải xác nhận lại và nêu cách xử lý phần giữ thiếu; chương trình không có modifier động.

**Kiểm tra phiên bản cây:** một thay đổi của cây trong lúc chuẩn bị làm yêu cầu thất bại. Đây là chính sách bảo thủ để không dùng ý định cũ lên dữ liệu mới. Một game khác có thể chỉ kiểm tra generation và điều kiện hiện tại, cho phép phiên bản thay đổi; cần chọn rõ, không xem mọi version mismatch là “lỗi engine”.

**Cooldown và charge khởi động khi commit:** hủy trước đó không khiến người chơi mất cơ hội dùng. Mặt trái là có thể liên tục chuẩn bị rồi hủy mà không trả giá; nếu hành vi đó không phù hợp, thêm phí hoặc khóa hủy có chủ đích, không tạo tác dụng phụ bí mật trong animation.

**Nhật ký hữu hạn, không phải nguồn sự thật:** tối đa 64 sự kiện; phần cũ có thể bị bỏ, kèm bộ đếm. Cây và tài nguyên vẫn đúng ngay cả khi không ai đọc hiệu ứng. Một hệ thống cần giao mọi sự kiện quan trọng tới nơi nhận phải dùng hàng đợi được xác nhận riêng, không tái sử dụng trace chẩn đoán có thể rơi.

**Sai khác ID và lỗi lập trình tách nhau:** một kỹ năng không tồn tại trả mã từ chối; tick âm hoặc tài nguyên âm ném lỗi. Đầu vào người chơi bình thường có thể thất bại; dữ liệu trái hợp đồng của hệ thống cần bị phát hiện rõ.

### 7.3. Theo dấu một chuỗi sự kiện trước khi đọc mã

Bắt đầu từ trạng thái mặc định; mọi dòng dưới đây thuộc cùng một ca:

| Tick/thao tác | Kết quả cốt lõi |
|---|---|
| 0: xin mist, seq 1 | Pending tới 4; giữ 30 nước và 4 năng lượng |
| 0: máy đổi đồ xin 91 nước | Bị từ chối vì chỉ 90 available |
| 0: máy đổi đồ xin 20 nước | Ví còn 100, pending không mất phần giữ |
| 4: cập nhật mô phỏng | Commit mist; nước 70, năng lượng 56, độ ẩm 18 |
| 4: xin grow, seq 2 | BUSY do recovery còn tới 6 |
| 6: xin grow, seq 3 | GROUP_COOLDOWN vì khóa nhóm còn tới 7 |
| 7: xin grow, seq 4 rồi hủy token | Nhận rồi hủy; không tiêu giá, không mất lượt |
| 16: xin mist, seq 5 | Hồi riêng vừa hết; còn một lượt nên nhận |
| 20: cập nhật | Commit mist; nước 40, năng lượng 52, độ ẩm 36 |
| 24: cập nhật | Hồi lượt mist đầu tiên; còn thiếu một lượt |
| 44: cập nhật | Mist đầy 2 lượt; xóa deadline hồi charge |

Các nhánh phải thất bại an toàn gồm: cây biến mất; ID chậu được tái dùng với generation mới; cây đổi version; actor ra khỏi tầm; actor bị khóa; callback hủy của epoch cũ chạy sau khi cảnh mới đã có activation khác. Tất cả phải không làm trừ giá nửa chừng hoặc tạo thêm nước.

## 8. Ví dụ chạy được và kiểm thử bất biến

Sao chép toàn bộ khối JavaScript dưới đây vào một tệp tùy chọn trên máy học tập rồi chạy bằng Node.js, hoặc dán vào môi trường Node tương thích. Mã dùng `Object.hasOwn`, optional chaining và `Array.at`; cần một bản Node hiện đại có các tính năng đó. Không cài gói ngoài, không đọc mạng, không tải tài nguyên.

Các thành viên của lớp được để công khai cho người học quan sát. Trong dự án thực, hãy đóng quyền ghi của presentation và các hệ thống không sở hữu tài khoản; nếu bất kỳ script nào tùy ý sửa `resources`, `pending` hoặc `states`, các bảo đảm của cổng API không còn đúng.


```javascript
"use strict";

// Chạy bằng Node.js; không cần thư viện, engine hoặc tài nguyên ngoài.
const MAX_TICK = 1_000_000_000;
const CAPS = Object.freeze({ water: 120, energy: 60 });
const DEFINITIONS = Object.freeze({
  mist: Object.freeze({
    water: 30, energy: 4, cast: 4, cooldown: 12, group: 3,
    recovery: 2, maxCharges: 2, recharge: 20, property: "moisture",
    amount: 18, maximum: 100
  }),
  grow: Object.freeze({
    water: 10, energy: 12, cast: 6, cooldown: 30, group: 3,
    recovery: 3, maxCharges: 1, recharge: 40, property: "growth",
    amount: 5, maximum: 10
  })
});

function integer(value, name, low = 0, high = MAX_TICK) {
  if (!Number.isSafeInteger(value) || value < low || value > high)
    throw new RangeError(name);
  return value;
}
function clone(value) { return JSON.parse(JSON.stringify(value)); }

class GardenSkills {
  constructor() {
    this.now = 0;
    this.epoch = 1;
    this.lastSeq = 0;
    this.x = 0;
    this.blocked = false;
    this.resources = { water: 120, energy: 60 };
    this.pending = null;
    this.lockUntil = 0;
    this.handsReadyAt = 0;
    this.states = Object.fromEntries(Object.entries(DEFINITIONS)
      .map(([id, d]) => [id, {
        charges: d.maxCharges, nextChargeAt: null, readyAt: 0
      }]));
    this.targets = new Map();
    this.events = [];
    this.droppedEvents = 0;
    this.putTarget("fern", 1, 2);
  }

  putTarget(id, generation, x, moisture = 0, growth = 0) {
    if (typeof id !== "string" || !id || id.length > 40) throw new Error("target id");
    integer(generation, "generation", 1);
    integer(x, "target x", -1000, 1000);
    integer(moisture, "moisture", 0, 100);
    integer(growth, "growth", 0, 10);
    if (!this.targets.has(id) && this.targets.size >= 16) throw new Error("target cap");
    const old = this.targets.get(id);
    if (old && generation <= old.generation) throw new Error("generation must increase");
    this.targets.set(id, { id, generation, version: 1, x, moisture, growth });
  }

  changeTarget(id, patch) {
    const t = this.targets.get(id);
    if (!t) throw new Error("target missing");
    const keys = Object.keys(patch);
    if (!keys.length || keys.some(k => !["x", "moisture", "growth"].includes(k)))
      throw new Error("invalid target patch");
    const n = { ...t, ...patch, version: t.version + 1 };
    integer(n.x, "target x", -1000, 1000);
    integer(n.moisture, "moisture", 0, 100);
    integer(n.growth, "growth", 0, 10);
    integer(n.version, "version", 1);
    this.targets.set(id, n);
  }

  setPosition(x) { this.x = integer(x, "actor x", -1000, 1000); }
  setBlocked(value) {
    if (typeof value !== "boolean") throw new TypeError("blocked");
    this.blocked = value;
  }

  emit(type, data = {}) {
    if (this.events.length === 64) {
      this.events.shift();
      this.droppedEvents++;
    }
    this.events.push({ type, tick: this.now, epoch: this.epoch, ...data });
  }

  drainEvents() {
    const result = { dropped: this.droppedEvents, events: clone(this.events) };
    this.events.length = 0;
    this.droppedEvents = 0;
    return result;
  }

  available(key) {
    if (!Object.hasOwn(CAPS, key)) throw new Error("resource key");
    const held = this.pending ? this.pending.spec[key] : 0;
    return this.resources[key] - held;
  }

  // Mọi người tiêu dùng khác cũng phải đi qua cổng này để tôn trọng reservation.
  spend(key, amount) {
    integer(amount, "spend", 0, 1_000_000);
    if (this.available(key) < amount) return false;
    this.resources[key] -= amount;
    return true;
  }

  add(key, amount) {
    if (!Object.hasOwn(CAPS, key)) throw new Error("resource key");
    integer(amount, "add", 0, 1_000_000);
    const accepted = Math.min(amount, CAPS[key] - this.resources[key]);
    this.resources[key] += accepted;
    return accepted;
  }

  targetError(spec, target, captured = null) {
    if (!target) return "TARGET_MISSING";
    if (target.version >= MAX_TICK) return "TARGET_VERSION_RANGE";
    if (captured && (target.generation !== captured.generation ||
                     target.version !== captured.version)) return "TARGET_CHANGED";
    if (Math.abs(target.x - this.x) > 5) return "OUT_OF_REACH";
    if (target[spec.property] >= spec.maximum) return "TARGET_FULL";
    return null;
  }

  request(seq, expectedEpoch, id, targetId) {
    integer(seq, "seq", 1);
    integer(expectedEpoch, "epoch", 1);
    if (expectedEpoch !== this.epoch) return { ok: false, code: "WRONG_SCENE" };
    if (seq <= this.lastSeq) return { ok: false, code: "STALE_COMMAND" };
    // Một seq đã được xét, kể cả bị từ chối, không tự chạy lại vào tương lai.
    this.lastSeq = seq;
    const d = Object.hasOwn(DEFINITIONS, id) ? DEFINITIONS[id] : null;
    const reject = code => ({ ok: false, code });
    if (!d) return reject("UNKNOWN_SKILL");
    // Giới hạn phiên để mọi deadline vẫn trong miền tick của ví dụ.
    const horizon = d.cast + Math.max(d.cooldown, d.recharge, d.group, d.recovery);
    if (this.now > MAX_TICK - horizon) return reject("CLOCK_RANGE");
    if (this.blocked) return reject("ACTOR_BLOCKED");
    if (this.pending || this.now < this.lockUntil) return reject("BUSY");
    const target = this.targets.get(targetId);
    const error = this.targetError(d, target);
    if (error) return reject(error);
    const s = this.states[id];
    if (this.now < s.readyAt) return reject("COOLDOWN");
    if (this.now < this.handsReadyAt) return reject("GROUP_COOLDOWN");
    if (s.charges < 1) return reject("NO_CHARGE");
    if (this.available("water") < d.water) return reject("NO_WATER");
    if (this.available("energy") < d.energy) return reject("NO_ENERGY");

    const token = this.epoch + ":" + seq;
    this.pending = {
      token, id, due: this.now + d.cast, epoch: this.epoch,
      targetId, generation: target.generation, version: target.version,
      spec: { ...d } // snapshot quyết định chi phí/thời gian của activation này
    };
    this.emit("STARTED", { token, id, due: this.pending.due });
    return { ok: true, code: "STARTED", token, due: this.pending.due };
  }

  cancel(token) {
    if (!this.pending || this.pending.token !== token)
      return { ok: false, code: "NOT_PENDING" };
    const old = this.pending;
    this.pending = null; // Không tiêu từ trước, nên không có phép cộng hoàn tiền.
    this.emit("CANCELLED", { token: old.token, id: old.id });
    return { ok: true, code: "CANCELLED" };
  }

  settleCharges(at) {
    for (const [id, s] of Object.entries(this.states)) {
      const d = DEFINITIONS[id];
      if (s.nextChargeAt === null || s.nextChargeAt > at) continue;
      const elapsed = 1 + Math.floor((at - s.nextChargeAt) / d.recharge);
      const restored = Math.min(d.maxCharges - s.charges, elapsed);
      s.charges += restored;
      s.nextChargeAt = s.charges === d.maxCharges
        ? null : s.nextChargeAt + restored * d.recharge;
    }
  }

  commit() {
    const p = this.pending;
    if (!p || p.due !== this.now) throw new Error("commit contract");
    const d = p.spec;
    const s = this.states[p.id];
    const target = this.targets.get(p.targetId);
    let error = this.blocked ? "ACTOR_BLOCKED" :
      p.epoch !== this.epoch ? "WRONG_SCENE" :
      this.targetError(d, target, p);
    if (!error && (this.resources.water < d.water ||
                   this.resources.energy < d.energy || s.charges < 1))
      error = "ACCOUNTING_BROKEN";
    this.pending = null;
    if (error) {
      this.emit("FAILED", { token: p.token, id: p.id, reason: error });
      return;
    }

    // Vùng commit đồng bộ, không await, không callback engine có thể ném lỗi.
    // Tất cả điều kiện đã được xác minh trước các phép gán này.
    this.resources.water -= d.water;
    this.resources.energy -= d.energy;
    s.charges--;
    if (s.nextChargeAt === null) s.nextChargeAt = this.now + d.recharge;
    s.readyAt = this.now + d.cooldown;
    this.handsReadyAt = this.now + d.group;
    this.lockUntil = this.now + d.recovery;
    target[d.property] = Math.min(d.maximum, target[d.property] + d.amount);
    target.version++;
    this.emit("COMMITTED", {
      token: p.token, id: p.id, targetId: target.id,
      value: target[d.property], water: this.resources.water,
      energy: this.resources.energy
    });
  }

  advanceTo(tick) {
    integer(tick, "tick", this.now);
    // Không có lệnh tự sinh theo thời gian: chỉ tối đa một pending.
    // Vì thế nhảy thẳng tới hạn commit không bỏ mất các lần dùng kỹ năng khác.
    if (this.pending && this.pending.due <= tick) {
      const due = this.pending.due;
      this.settleCharges(due); // Cùng deadline: hồi charge trước, commit sau.
      this.now = due;
      this.commit();
    }
    this.settleCharges(tick);
    this.now = tick;
  }

  sceneReset() {
    const nextEpoch = integer(this.epoch + 1, "epoch", 1);
    if (this.pending) this.cancel(this.pending.token);
    this.epoch = nextEpoch;
    this.targets.clear();
    this.putTarget("fern", 1, 2);
    this.emit("SCENE_RESET");
    // Tài nguyên, cooldown, charge và lastSeq được GIỮ; không phải game mới.
  }

  snapshot() {
    const skills = {};
    for (const [id, s] of Object.entries(this.states)) {
      skills[id] = {
        charges: s.charges,
        reservedCharge: this.pending?.id === id ? 1 : 0,
        cooldownLeft: Math.max(0, s.readyAt - this.now),
        nextChargeIn: s.nextChargeAt === null ? null : s.nextChargeAt - this.now
      };
    }
    return {
      tick: this.now, epoch: this.epoch,
      water: this.resources.water, energy: this.resources.energy,
      availableWater: this.available("water"),
      availableEnergy: this.available("energy"),
      pending: this.pending ? { id: this.pending.id, due: this.pending.due } : null,
      recoveryLeft: Math.max(0, this.lockUntil - this.now),
      groupLeft: Math.max(0, this.handsReadyAt - this.now),
      skills, fern: clone(this.targets.get("fern") ?? null)
    };
  }
}

let checks = 0;
function check(condition, message) {
  checks++;
  if (!condition) throw new Error("check failed: " + message);
}
function equal(actual, expected, message) {
  check(JSON.stringify(actual) === JSON.stringify(expected), message);
}
function throws(action, message) {
  let did = false;
  try { action(); } catch { did = true; }
  check(did, message);
}
function invariants(g) {
  for (const key of Object.keys(CAPS)) {
    check(Number.isInteger(g.resources[key]), "integer " + key);
    check(g.resources[key] >= 0 && g.resources[key] <= CAPS[key], "cap " + key);
    check(g.available(key) >= 0, "reservation " + key);
  }
  for (const [id, d] of Object.entries(DEFINITIONS)) {
    const s = g.states[id];
    check(s.charges >= 0 && s.charges <= d.maxCharges, "charges " + id);
    check((s.charges === d.maxCharges) === (s.nextChargeAt === null), "timer " + id);
    check(s.nextChargeAt === null || s.nextChargeAt > g.now, "settled " + id);
  }
  check(g.events.length <= 64, "bounded events");
}

const demo = new GardenSkills();
const started = demo.request(1, 1, "mist", "fern");
equal(started, { ok: true, code: "STARTED", token: "1:1", due: 4 }, "start");
equal(demo.snapshot().availableWater, 90, "water held");
equal(demo.request(1, 1, "mist", "fern").code, "STALE_COMMAND", "duplicate");
equal(demo.spend("water", 91), false, "cannot spend held resource");
equal(demo.spend("water", 20), true, "other consumer spends available");
demo.advanceTo(4);
equal([demo.resources.water, demo.resources.energy], [70, 56], "one debit");
equal(demo.targets.get("fern").moisture, 18, "effect once");
equal(demo.request(2, 1, "grow", "fern").code, "BUSY", "recovery first");
demo.advanceTo(6);
equal(demo.request(3, 1, "grow", "fern").code, "GROUP_COOLDOWN", "group");
demo.advanceTo(7);
const planting = demo.request(4, 1, "grow", "fern");
equal(planting.ok, true, "other skill");
equal(demo.cancel(planting.token).ok, true, "cancel releases");
equal(demo.cancel(planting.token).code, "NOT_PENDING", "cancel once");
demo.advanceTo(16);
equal(demo.snapshot().skills.mist, {
  charges: 1, reservedCharge: 0, cooldownLeft: 0, nextChargeIn: 8
}, "deadline boundary");
const second = demo.request(5, 1, "mist", "fern");
equal(second.ok, true, "second charge starts");
demo.advanceTo(20);
equal([demo.resources.water, demo.resources.energy], [40, 52], "second debit");
demo.advanceTo(24);
equal(demo.states.mist.charges, 1, "serial first restored");
equal(demo.states.mist.nextChargeAt, 44, "serial second deadline");
demo.advanceTo(44);
equal(demo.states.mist.charges, 2, "serial full");
equal(demo.states.mist.nextChargeAt, null, "no banked recharge");
invariants(demo);

const changed = new GardenSkills();
changed.request(1, 1, "mist", "fern");
changed.changeTarget("fern", { moisture: 1 });
changed.advanceTo(4);
equal(changed.drainEvents().events.at(-1).reason, "TARGET_CHANGED", "version");
equal([changed.resources.water, changed.states.mist.charges], [120, 2], "no partial commit");

const gone = new GardenSkills();
gone.request(1, 1, "mist", "fern");
gone.targets.delete("fern");
gone.advanceTo(4);
equal(gone.drainEvents().events.at(-1).reason, "TARGET_MISSING", "removed target");

const replaced = new GardenSkills();
replaced.request(1, 1, "mist", "fern");
replaced.putTarget("fern", 2, 2);
replaced.advanceTo(4);
equal(replaced.drainEvents().events.at(-1).reason, "TARGET_CHANGED", "generation");
equal(replaced.targets.get("fern").moisture, 0, "replacement untouched");

const moved = new GardenSkills();
moved.request(1, 1, "mist", "fern");
moved.setPosition(-4);
moved.advanceTo(4);
equal(moved.drainEvents().events.at(-1).reason, "OUT_OF_REACH", "revalidate reach");

const blocked = new GardenSkills();
blocked.request(1, 1, "mist", "fern");
blocked.setBlocked(true);
blocked.advanceTo(4);
equal(blocked.drainEvents().events.at(-1).reason, "ACTOR_BLOCKED", "late block");

const epoch = new GardenSkills();
const old = epoch.request(1, 1, "mist", "fern");
epoch.sceneReset();
equal(epoch.request(999, 1, "mist", "fern").code, "WRONG_SCENE", "scene mismatch");
const current = epoch.request(2, 2, "mist", "fern");
equal(epoch.cancel(old.token).code, "NOT_PENDING", "old token cannot cancel new");
epoch.advanceTo(current.due);
equal(epoch.resources.water, 90, "new scene one effect");

const atBoundary = new GardenSkills();
const cancellation = atBoundary.request(1, 1, "mist", "fern");
atBoundary.advanceTo(4);
equal(atBoundary.cancel(cancellation.token).code, "NOT_PENDING", "deadline wins");
equal(atBoundary.resources.water, 90, "no postcommit refund");

const emptyCharge = new GardenSkills();
emptyCharge.request(1, 1, "grow", "fern");
emptyCharge.advanceTo(36);
equal(emptyCharge.request(2, 1, "grow", "fern").code, "NO_CHARGE", "charge independent");
emptyCharge.advanceTo(46);
equal(emptyCharge.request(3, 1, "grow", "fern").ok, true, "charge exact boundary");

const resources = new GardenSkills();
equal(resources.request(1, 1, "toString", "fern").code, "UNKNOWN_SKILL", "prototype id");
throws(() => resources.available("toString"), "prototype resource key");
resources.spend("water", 100);
equal(resources.request(2, 1, "mist", "fern").code, "NO_WATER", "water gate");
equal(resources.add("water", 1000), 100, "clamped refill");
resources.spend("energy", 60);
equal(resources.request(3, 1, "mist", "fern").code, "NO_ENERGY", "energy gate");
resources.add("energy", 60);
resources.changeTarget("fern", { moisture: 100 });
equal(resources.request(4, 1, "mist", "fern").code, "TARGET_FULL", "full target");
resources.changeTarget("fern", { moisture: 0 });
const reserve = resources.request(5, 1, "mist", "fern");
resources.advanceTo(3);
equal(resources.targets.get("fern").moisture, 0, "no early effect");
equal(resources.cancel(reserve.token).ok, true, "precommit cancel");
equal(resources.resources.water, 120, "no chargeback inflation");
equal(resources.states.mist.readyAt, 0, "cancel no cooldown");
equal(resources.states.mist.charges, 2, "cancel no charge");
invariants(resources);

const noBank = new GardenSkills();
noBank.advanceTo(1000);
noBank.request(1, 1, "mist", "fern");
noBank.advanceTo(1004);
equal(noBank.states.mist.nextChargeAt, 1024, "full time not banked");

const largeJump = new GardenSkills();
largeJump.request(1, 1, "mist", "fern");
largeJump.advanceTo(100);
equal(largeJump.states.mist.charges, 2, "jump restores");
equal(largeJump.targets.get("fern").moisture, 18, "jump commits only once");
equal(largeJump.drainEvents().events.find(e => e.type === "COMMITTED").tick, 4,
      "commit timestamp not late poll time");

const invalid = new GardenSkills();
throws(() => invalid.advanceTo(-1), "negative time");
throws(() => invalid.advanceTo(NaN), "nan time");
throws(() => invalid.spend("water", -1), "negative spend");
throws(() => invalid.add("coins", 1), "unknown resource");
throws(() => invalid.request(1.5, 1, "mist", "fern"), "fractional sequence");
throws(() => invalid.putTarget("fern", 1, 2), "same generation forbidden");
invalid.advanceTo(MAX_TICK);
equal(invalid.request(1, 1, "mist", "fern").code, "CLOCK_RANGE", "deadline overflow");
throws(() => invalid.advanceTo(0), "time regression");

let rngState = 123456789;
function randomInt(max) {
  rngState ^= rngState << 13;
  rngState ^= rngState >>> 17;
  rngState ^= rngState << 5;
  return (rngState >>> 0) % max;
}
const stress = new GardenSkills();
let seq = 0;
for (let i = 0; i < 1500; i++) {
  stress.advanceTo(stress.now + randomInt(5));
  const action = randomInt(10);
  if (action < 4) stress.request(++seq, stress.epoch, action % 2 ? "mist" : "grow", "fern");
  else if (action === 4 && stress.pending) stress.cancel(stress.pending.token);
  else if (action === 5) stress.add("water", randomInt(25));
  else if (action === 6) stress.add("energy", randomInt(10));
  else if (action === 7) stress.spend("water", randomInt(8));
  else if (action === 8) stress.changeTarget("fern", { moisture: 0, growth: 0 });
  else stress.setPosition(randomInt(10) - 3);
  invariants(stress);
  if (i % 37 === 0) stress.drainEvents();
}
stress.advanceTo(stress.now + 100);
invariants(stress);

console.log(JSON.stringify({
  checks,
  demo: demo.snapshot(),
  note: "Mô hình logic; chưa tích hợp engine, UI hoặc mạng."
}, null, 2));

```

Kết quả chính của chương trình ở trên có dạng sau. Trường `checks` đếm cả các lần kiểm tra bất biến trong 1.500 thao tác giả ngẫu nhiên, không phải số ca sử dụng độc lập:

```json
{
  "checks": 19595,
  "demo": {
    "tick": 44,
    "epoch": 1,
    "water": 40,
    "energy": 52,
    "availableWater": 40,
    "availableEnergy": 52,
    "pending": null,
    "recoveryLeft": 0,
    "groupLeft": 0,
    "skills": {
      "mist": {
        "charges": 2,
        "reservedCharge": 0,
        "cooldownLeft": 0,
        "nextChargeIn": null
      },
      "grow": {
        "charges": 1,
        "reservedCharge": 0,
        "cooldownLeft": 0,
        "nextChargeIn": null
      }
    },
    "fern": {
      "id": "fern",
      "generation": 1,
      "version": 3,
      "x": 2,
      "moisture": 36,
      "growth": 0
    }
  },
  "note": "Mô hình logic; chưa tích hợp engine, UI hoặc mạng."
}
```

### 8.1. Cách đọc các hàm, thay vì chỉ chạy thấy màu xanh

`request` không phải truy vấn thuần. Nó tiêu thụ một số thứ tự lệnh hợp lệ trong đúng epoch, kể cả khi sau đó từ chối vì cooldown hoặc thiếu tài nguyên. Không dùng hàm này mỗi khung hình để hỏi xem tooltip nên màu gì. UI cần đọc snapshot và, nếu muốn lý do đầy đủ, một hàm preview riêng không đổi bất kỳ trạng thái nào. Preview cũng không thay thế kiểm tra khi nhận lệnh thật.

`available` suy ra lượng giữ từ pending. Nó không tạo một kho tiền mới. `spend` được dành cho những nơi khác cùng tiêu tài nguyên; phải đi qua cổng đó. `add` bổ sung tới cap của ví tổng, không tới một “cap available” riêng. Vì vậy, giải phóng reservation không bao giờ làm ví vượt trần.

`settleCharges` dùng phép tính số mốc đã trôi thay vì vòng lặp mỗi tick. Với số kỹ năng cố định nhỏ, độ phức tạp theo số kỹ năng, không theo độ dài khoảng nhảy thời gian. Nhưng `advanceTo` chỉ đúng với hợp đồng một pending, không sinh thêm các hành động tự động và không có dòng tài nguyên hồi liên tục cần áp dụng xen giữa. Nếu thêm nước tự hồi mỗi tick hoặc một sự kiện thay đổi cây ở giữa, phải đưa chúng vào cùng lịch sự kiện theo thứ tự chuẩn; không gom cuối bước một cách tùy ý.

`commit` lấy lại cây bằng ID rồi so generation và version trước khi viết. Nó không giữ tham chiếu renderer vào chậu đã có thể bị hủy. Sau commit, phiên bản cây tăng. Lần yêu cầu sau chụp phiên bản mới. Thế giới một chiều với vài Map không phải cơ chế handle hay transaction của engine; phần đó phải được nối vào đúng API ở dự án.

Giới hạn handle cần giữ rõ: `putTarget` chỉ so generation với đối tượng hiện còn trong Map, không lưu sổ thế hệ của ID đã xóa. Nếu backend xóa rồi tái dùng cùng ID trong một epoch, nó phải cấp generation mới từ bộ cấp định danh của mình; ví dụ không tự phát hiện việc cố ý tái dùng cả ID, generation và version cũ. `sceneReset` đổi epoch để tách cảnh, nhưng không thay thế hợp đồng định danh trong cùng cảnh.

`sceneReset` trong bài nghĩa là “đi sang cảnh khác với cùng nhân vật”, không phải “bắt đầu một trò chơi mới”. Tài nguyên, charge và cooldown được giữ. Nếu muốn game mới, tạo một runtime mới từ cấu hình ban đầu; đừng dùng chung tên hàm cho hai ý nghĩa trái nhau.

### 8.2. Điều các kiểm thử đã kiểm tra và chưa kiểm tra

Các ca cụ thể kiểm tra deadline chính xác, hủy trước/sau commit, reservation không bị chi tiêu trùng, charge tuần tự, bước thời gian lớn, ID prototype không hợp lệ, thay thế cây, đổi cảnh và token cũ. Chuỗi giả ngẫu nhiên dùng seed cố định giúp tái hiện cùng một lịch thao tác, rồi kiểm tra:

- Tài nguyên là số nguyên và ở trong cap.
- Available không âm.
- Charge nằm trong `[0, maxCharges]`.
- Đầy charge tương đương không còn timer hồi.
- Sau settle, deadline charge chưa tới phải nằm trong tương lai.
- Hàng sự kiện không vượt 64 phần tử.

Một chuỗi 1.500 thao tác không chứng minh mọi chuỗi có thể xảy ra. Cũng không chứng minh không còn lỗi logic ở engine, độ trễ mạng, callback đa luồng hoặc trải nghiệm người chơi. Nó là một lớp bằng chứng cho mô hình thuần đã công bố. Để tìm lỗi khác, thêm ca biên có chủ đích, không chỉ tăng vòng lặp và xem số checks to hơn.

Giới hạn `MAX_TICK` giữ phiên ví dụ hữu hạn. Một sản phẩm chạy rất lâu cần loại số, lịch cuộn mốc hoặc epoch thời gian phù hợp. Không lặng lẽ để một deadline vượt miền đã hứa rồi sửa bằng clamp, vì clamp có thể biến hành động thành sẵn sàng sớm.

## 9. Nối vào engine mà không tạo chủ sở hữu thứ hai

### 9.1. Đường đi từ input tới kết quả

Một kiến trúc tích hợp có thể gồm:

1. **Input adapter:** chuyển bàn phím/gamepad/UI thành action có nghĩa, lọc input đã bị menu dùng và gán sequence mới.
2. **Simulation owner:** ở tick logic, cập nhật các deadline tới tick đó, xử lý world events theo thứ tự đã chọn rồi nhận lệnh.
3. **Skill runtime:** kiểm tra, giữ chỗ, xác nhận và tạo kết quả.
4. **Presentation adapter:** đọc snapshot để vẽ cooldown; đọc sự kiện để bắt đầu, dừng hoặc hoàn tất hiệu ứng.
5. **Persistence adapter:** lưu dữ liệu chuẩn bằng schema có phiên bản, không serialize đồ họa đang chạy như thể đó là nguồn sự thật.

Không để phím tắt và nút UI cùng tự nhận một lần bấm mà không có chính sách hợp nhất. Nếu hỗ trợ remap, prompt phải dùng mapping hiện hành, không in cố định “nhấn E”. Godot cung cấp input actions/InputMap và đường input để GUI có thể xử lý trước gameplay; hãy nối đúng tầng của phiên bản đang dùng. [Godot 4.5: Using InputEvent](https://docs.godotengine.org/en/4.5/tutorials/inputs/inputevent.html).

Ví dụ không tự theo dõi focus cửa sổ. Adapter phải xóa trạng thái giữ nút và ý định chưa gửi khi mất focus nếu đó là luật của trò chơi. “Giữ phím tưới” không được tiếp tục tạo ý định sau khi người chơi mở menu cài đặt và chưa quay lại gameplay.

### 9.2. Timer engine là công cụ đánh thức, không phải toàn bộ luật

Một Timer có thể nhắc runtime rằng deadline đã tới; callback vẫn cần token và epoch. Không lưu `bool canUse` trong UI rồi đặt lại true trong callback cũ mà bỏ qua charge, chi phí hoặc skill mới đang chạy.

Trong Godot, Timer có lựa chọn xử lý theo physics/idle, pause và ảnh hưởng time scale; cấu hình đó phải khớp đồng hồ gameplay đã chọn. Một timer bỏ qua time scale không phù hợp tự động với cooldown dừng khi pause. [Godot 4.5: Timer](https://docs.godotengine.org/en/4.5/classes/class_timer.html).

Trong một hệ thống nhiều timer, cần cân nhắc chi phí và thứ tự phát tín hiệu. Lưu deadline tại một owner rồi kiểm tra các deadline đến hạn có thể dễ tái hiện hơn nhiều callback rời rạc. Không cần tối ưu hóa sớm thành heap sự kiện cho hai kỹ năng; cũng không nên tạo hàng nghìn timer node mà chưa đo.

Khi dùng framework khả năng sẵn có, tìm đúng cơ chế giữ trạng thái và kết thúc của framework. Nếu Epic Gameplay Ability System đã áp giá và cooldown ở commit, đừng tiếp tục tự trừ lần nữa trong handler hoạt ảnh. Với thuộc tính, base value, current value và clamp có vai trò riêng; chọn nơi ghi theo hợp đồng của hệ thống. [Epic: Gameplay Attributes and Attribute Sets](https://dev.epicgames.com/documentation/en-us/unreal-engine/gameplay-attributes-and-attribute-sets-for-the-gameplay-ability-system-in-unreal-engine).

### 9.3. Đồng bộ hoạt ảnh mà không buộc luật vào render

Hoạt ảnh “nghiêng bình” có thể bắt đầu từ sự kiện STARTED. Nếu bị CANCELLED, presentation chuyển về tư thế nghỉ. Khi nhận COMMITTED, phát tia nước, âm thanh hoặc nháy biểu tượng theo lựa chọn người chơi. Độ ẩm đã đổi trong simulation; việc hiệu ứng hạt không tải kịp không được làm hủy giao dịch lần nữa.

Nếu cần marker hoạt ảnh quyết định thời điểm commit, hãy chuyển marker thành sự kiện được kiểm tra bởi simulation với activation token. Không cho nhiều event track của nhiều clip đang blend cùng xác nhận một activation. Chốt một nguồn thời điểm; nếu marker thiếu hoặc clip bị thay thế, phải có quy tắc hủy/hoàn tất rõ, không để pending tồn tại mãi.

Mô hình của bài chốt commit bằng tick nên không cần chờ render. Các test không khẳng định hiệu ứng nhìn khớp tay robot. Kiểm tra đó phải thực hiện trong engine với slow motion, đổi tốc độ hoạt ảnh, FPS thấp và tính năng giảm chuyển động.

### 9.4. Khôi phục sau lưu/tải

Không lưu `readyAt = 1500` rồi khởi tạo đồng hồ mới ở 0 mà không chuyển đổi. Có hai cách phổ biến:

- Giữ cùng mốc thời gian mô phỏng được lưu và tái lập nhất quán.
- Lưu thời gian còn lại tại tick lưu, rồi dựng deadline tương đối trên mốc mới.

Với cách thứ hai, cần lưu riêng thời gian hồi riêng, thời gian tới charge kế, charge hiện tại và các khóa còn lại. Không chỉ lưu “còn 1/2 lượt” vì thiếu tiến độ hồi lượt. Khi đầy charge, deadline kế phải rỗng, không là một số âm được hiểu tùy chỗ.

Một chính sách lưu tối giản cho nguyên mẫu là chỉ lưu ở ranh giới tick và **hủy pending trước khi lưu**. Với reservation chưa tiêu, việc hủy chỉ giải phóng giữ chỗ; không cộng giá vào ví. Nếu phải lưu giữa hành động, cần lưu activation, phiên bản skill, handle thế giới, giai đoạn và trạng thái commit đủ để không áp tác dụng hai lần. Đây không còn là một ảnh chụp vài số UI.

Không dùng save người chơi có thể sửa như nguồn xác thực cho phần chơi trực tuyến. Ví dụ không có server, xác thực lệnh, chống gian lận, rollback hay đồng bộ đồng hồ giữa máy. Bổ sung những khả năng đó cần kiến trúc quyền quyết định riêng; sequence trong ví dụ chỉ giúp tránh lặp lệnh ở một owner, không tự biến đầu vào thành đáng tin.

## 10. Cảm giác sử dụng, khả năng tiếp cận và cân bằng có thể quan sát

### 10.1. Thông báo đúng lý do, không chỉ làm nút xám

Từ chối có thể là kết quả bình thường của gameplay. UI nên biểu diễn các lớp khác nhau:

- `BUSY`: đang chuẩn bị hoặc hồi phục động tác; cho thấy hành động hiện tại.
- `COOLDOWN`: hiển thị thời gian còn lại của kỹ năng đó.
- `GROUP_COOLDOWN`: giải thích nhóm dùng chung thay vì đổ lỗi cho riêng một kỹ năng.
- `NO_CHARGE`: số lượt 0 và thời gian tới lượt kế.
- `NO_WATER`/`NO_ENERGY`: giá và lượng khả dụng, không chỉ lượng tổng.
- `OUT_OF_REACH`: trạng thái không gian của đối tượng.
- `TARGET_CHANGED`: hành động không còn hợp lệ; dừng preview/presentation cũ.

Nếu có nhiều lý do, chọn thứ tự ưu tiên có chủ đích. Mã minh họa ưu tiên BUSY trước cooldown và target trước giá; đó là thứ tự cho mô hình, không tự là cách trình bày tốt nhất. Một truy vấn UI có thể trả cả danh sách điều kiện, trong khi authority vẫn có mã chính để trace.

Không phát âm báo từ chối lớn mỗi khung hình khi giữ nút. Debounce phản hồi hoặc chỉ phát khi lý do thay đổi, đồng thời không dùng cơ chế giảm phản hồi đó để bỏ qua lệnh cần kiểm tra.

### 10.2. Đếm ngược là dữ liệu dẫn xuất

Với deadline `readyAt`, số tick còn là `max(0, readyAt - now)`. UI có thể đổi sang giây bằng chia 20. Nếu hiện số nguyên giây và không muốn báo 0 quá sớm, thường làm tròn lên số còn lại. Vòng hình quạt có thể dùng một tỷ lệ clamped từ thời gian còn và duration đã chốt.

Nhưng một vòng hình quạt duy nhất không truyền tải đủ “còn cooldown 0 nhưng đang 0 charge”. Hãy có biểu tượng hoặc số charge riêng, nhãn sẵn sàng và tín hiệu không chỉ dựa vào màu. Trường `reservedCharge` trong snapshot cho phép UI phân biệt lượt đang giữ cho cast với lượt còn có thể khởi động.

UI có thể nội suy mượt giữa tick, nhưng không được để nội suy quyết định authority. Đừng gửi thêm một lệnh mới chỉ vì vòng hiển thị trông như đã đầy trong khi deadline chưa tới.

### 10.3. Input linh hoạt không làm thay đổi luật tài khoản

Cho phép remap, lựa chọn nhấn để bật/tắt thay vì giữ liên tục khi phù hợp, và phản hồi thay thế không phụ thuộc chỉ vào âm thanh hoặc màu. Những lựa chọn này cần được thử với người dùng và thiết bị đích; test JavaScript không chứng nhận khả năng tiếp cận. [Game Accessibility Guidelines: remap controls](https://gameaccessibilityguidelines.com/allow-controls-to-be-remapped-reconfigured/).

Nếu bật chế độ tự tiếp tục tưới khi đủ tài nguyên, bộ điều khiển lặp phải có quyền dừng rõ ràng và không lưu qua chuyển cảnh một cách bất ngờ. Nhịp lặp vẫn qua kiểm tra giá, target và cooldown cho từng lần; không mở một đường “accessibility mode” bỏ qua tài khoản.

### 10.4. Thu thập số liệu để đặt câu hỏi đúng

Trong thử nghiệm nguyên mẫu, có thể quan sát:

- Số yêu cầu mới và số activation được nhận.
- Phân bố lý do từ chối, không gộp mọi lỗi vào “input không nhạy”.
- Thời gian từ ý định đến tác dụng theo đúng miền đồng hồ.
- Tài nguyên còn lại cuối đoạn chơi và số lần chạm cap trong lúc charge đầy.
- Tần suất hủy trước commit so với thay đổi target ngoài ý muốn.
- Tỷ lệ người chơi giải thích đúng vì sao kỹ năng đang bị khóa.

Đừng gọi tỷ lệ từ chối cooldown cao là bằng chứng chắc chắn cần giảm cooldown. Có thể prompt báo sẵn sàng sai, người chơi giữ nút nên tạo quá nhiều yêu cầu, hoặc mục tiêu biến mất khiến UI nhấp nháy. Trước khi sửa cân bằng, phân biệt lỗi điều khiển, lỗi truyền đạt và luật nhịp chơi.

Mọi con số trong ví dụ là dữ kiện học tập tự đặt. Chúng không phải benchmark hay đề xuất cân bằng đã qua thử người chơi.

## 11. Lỗi thường gặp và cách sửa

| Triệu chứng | Nguyên nhân có khả năng | Cách kiểm tra và sửa |
|---|---|---|
| Thiếu năng lượng nhưng vẫn mất nước | Tiêu từng giá trước khi kiểm tra toàn bộ | Lập kế hoạch đủ mọi giá, kiểm tra trước, commit sau; thêm ca thiếu tài nguyên thứ hai |
| Hủy liên tục làm tăng tài nguyên | Hoàn bằng phép cộng không gắn trạng thái/token | Dùng reservation hoặc sổ hoàn đúng một lần; test hủy hai lần và hủy sau commit |
| Hồi nhanh hơn ở FPS cao | Giảm cooldown hoặc tạo tác dụng theo số frame | Dùng tick/delta cùng đơn vị; so cùng chuỗi timestamp ở nhiều nhịp render |
| Đủ charge nhưng biểu tượng vẫn khóa mãi | Quên kết thúc pending hoặc recovery bị đặt vô hạn | Trace token, due và lockUntil; bảo đảm mỗi nhánh có cleanup và giới hạn thời gian |
| Hết hồi riêng nhưng chưa dùng được, UI lại báo sẵn sàng | Bỏ qua charge, nhóm hoặc giá available | Dẫn xuất readiness từ đủ điều kiện; hiển thị từng lớp cần thiết |
| Dùng lượt hai làm mất tiến độ hồi lượt một | Reset deadline tuần tự mỗi lần tiêu | Chỉ tạo deadline khi chưa có lịch; test các mốc 4, 20, 24 và 44 |
| Đứng đầy charge lâu rồi dùng được hồi ngay | Ngân hàng hóa thời gian đầy kho ngoài ý muốn | Khi đầy đặt timer rỗng; lần tiêu tiếp theo bắt đầu chu kỳ mới |
| Cây mới xuất hiện bị tác dụng của lệnh cũ | Chỉ lưu tên/ID mà không generation và scene | Dùng handle có epoch/generation, xác nhận lại tại commit |
| Bước xa vẫn tác dụng vì ban đầu từng ở gần | Chỉ kiểm tra phạm vi lúc nhận | Kiểm tra lại điều kiện bắt buộc tại commit; viết test di chuyển giữa hai mốc |
| Callback hủy cũ dừng hành động mới | Callback gọi cancel chung thay vì token cụ thể | So activation token; callback cũ phải trở thành no-op có thể quan sát |
| Giao dịch logic đúng nhưng không phát hiệu ứng đôi lúc | Dùng trace hữu hạn làm hàng giao nhận bắt buộc | Presentation có thể đọc lại snapshot; sự kiện quan trọng dùng cơ chế delivery riêng |
| Giao diện làm request bị “STALE_COMMAND” ngẫu nhiên | Gọi hàm có tác dụng phụ để dựng tooltip | Tách preview thuần và lệnh thật; trace nguồn cấp sequence |
| Chuyển cảnh được hồi miễn phí mọi kỹ năng | Tạo lại runtime nhân vật từ mặc định ngoài ý muốn | Phân biệt scene reset và new game; giữ dữ liệu nhân vật theo chính sách |
| Lưu/tải làm thời gian hồi kéo dài bất thường | Deadline dùng gốc cũ còn now dùng gốc mới | Lưu clock origin hoặc lưu remaining và khôi phục nhất quán |
| Hành động channel tốn giá khác nhau theo máy | Giá tính theo frame, tác dụng tính theo tick | Định nghĩa nhịp billing, phạm vi xử lý và thứ tự stop; kiểm thử bước lớn |
| Sửa cooldown khi đang cast làm kết quả khó dự đoán | Trộn snapshot và live modifier không công bố | Chốt thời điểm resolve giá/thời gian; version hóa cấu hình và test thay đổi giữa chừng |

Khi điều tra, ghi một trace nhỏ có: tick, seq, epoch, token, giai đoạn, giá đã chốt, tài nguyên tổng/giữ/available, charge, deadline và handle cây. Không cần log mọi frame của cả trò chơi để tìm một lần trừ nước hai lần.

## 12. Bài thực hành

Mỗi bài độc lập, không cộng tài nguyên hoặc trạng thái của bài trước sang bài sau. Nếu yêu cầu dùng `GardenSkills`, bắt đầu bằng một instance mới, trừ khi đề nói rõ. Không sửa định nghĩa kỹ năng chỉ để đáp án dễ khớp.

### Bài 1. Chuyển đổi mốc thời gian

Dùng runtime mặc định, gọi `advanceTo(10)`, rồi `request(1, 1, "mist", "fern")`. Không thay đổi thế giới, không tiêu ngoài. Sau đó cập nhật tới deadline commit.

Yêu cầu:

- Tính tick commit, readyAt riêng, hết khóa nhóm, hết recovery và hồi charge đầu.
- Cho biết ở tick 25 và 26, cổng hồi riêng đã qua chưa.
- Tính tổng/available nước ngay sau request và ngay sau commit.
- Đổi riêng thời gian cooldown 12 tick và thời gian chuẩn bị 4 tick sang giây mô phỏng.

### Bài 2. Sổ tài nguyên không phình sau hủy

Ở tick 0 nhận mist. Trong lúc pending, lần lượt thực hiện:

1. `spend("water", 80)`.
2. `spend("water", 11)`.
3. `add("water", 100)`.
4. `cancel(token)` với đúng token vừa được nhận.

Chưa gọi `advanceTo` tới deadline. Lập bảng sau mỗi bước gồm: thành công hay không, tổng nước, lượng giữ, available và số charge. Giải thích tại sao bước bổ sung không làm tổng nước thành 140 và tại sao hủy không làm ví thành 150.

### Bài 3. So sánh hồi charge tuần tự và song song

Đây là mô hình toán độc lập, **không phải cấu hình mist/grow**. Trần là 3 lượt, ban đầu đầy, chu kỳ hồi 10 tick. Các lần tiêu diễn ra tại 0, 4 và 12; không có cast, cooldown hay tài nguyên khác. Ở mỗi mốc, áp dụng hồi tới mốc đó trước rồi mới tiêu nếu có lệnh.

Với hồi tuần tự:

- Liệt kê số lượt và deadline kế ngay sau các mốc 0, 4, 10, 12, 20, 25 và 30.
- Nếu đang đầy từ 30 đến 40, rồi tiêu tại 41, lượt ấy hồi ở đâu?

Với hồi song song:

- Liệt kê ba deadline sinh bởi ba lần tiêu.
- Cho biết số lượt tại tick 25.
- Chỉ ra một mốc mà hai mô hình khác nhau, không nhầm phần khác đó với lỗi code.

### Bài 4. Ba ranh giới hủy và dữ liệu cũ

Mỗi nhánh bắt đầu instance mới, nhận mist tại tick 0:

- **A:** đổi độ ẩm cây thành 1 bằng `changeTarget`, rồi `advanceTo(4)`.
- **B:** giữ cây nguyên, `advanceTo(4)`, rồi hủy token ban đầu.
- **C:** gọi `sceneReset()`, nhận mist bằng seq 2 và epoch 2; callback cũ thử hủy token epoch 1; sau đó `advanceTo(4)`.

Với mỗi nhánh, ghi kết quả chính, nước cuối, charge mist và độ ẩm cây cuối. Nêu lý do tại sao “hủy luôn hoàn 30 nước” không phù hợp với cả ba nhánh.

### Bài 5. Thiết kế một kỹ năng tưới liên tục có giới hạn

Mô hình độc lập: ví có 7 nước, bắt đầu tưới tại tick 0; mỗi nhịp dài 3 tick, **nhịp đầu ở 3**, mỗi nhịp tốn 3 nước và tăng độ ẩm 2 điểm. Không có phí bắt đầu, charge, hồi tài nguyên hay chặn trần trong khoảng đang xét. Cây luôn hợp lệ. Nếu không đủ giá cho một nhịp thì dừng và không có tác dụng nhịp đó.

Yêu cầu:

- Tính trạng thái ngay sau 3, 6 và 9.
- Nếu gọi cập nhật một lần từ 0 lên 9, cần xử lý những mốc nào?
- Nếu hủy ở tick 6 theo chính sách “xử lý deadline trước rồi mới input cùng tick”, trạng thái sau hủy là gì?
- Viết ít nhất bốn điều cần thêm vào hợp đồng để biến mô hình này thành channel dùng trong engine.

### Bài 6. Bộ kiểm thử chấp nhận cho prototype

Giữ nguyên mã chính. Viết thêm các test độc lập cho:

1. Refill tới cap trong lúc có reservation rồi hủy.
2. Grow hết cooldown ở tick 36 nhưng chưa có charge tới 46.
3. Một yêu cầu cùng `seq` bị từ chối không tự thực thi khi thời gian tiến.
4. Đổi cảnh không xóa cooldown đã commit.
5. Snapshot hoặc trace bị bỏ đọc một khoảng không được tạo thêm tác dụng.
6. Hai lần cập nhật tới cùng tick không được commit hai lần.

Mỗi test phải có đầu vào, giá trị mong đợi và giải thích đang bảo vệ bất biến nào. Không chỉ assert rằng “không có exception”.

<details>
<summary>Tự đối chiếu bài tập và các phép tính</summary>

**Bài 1**

Request ở 10, cast 4, nên commit tại 14. Hồi riêng tới 26; khóa nhóm tới 17; recovery tới 16; charge đầu hồi tại 34. Ở 25 cổng hồi riêng chưa qua; ở 26 đã qua, miễn các cổng khác cũng hợp lệ.

Ngay sau request: tổng nước 120, giữ 30, available 90. Ngay sau commit: tổng 90, giữ 0, available 90; năng lượng còn 56, mist còn 1 charge, độ ẩm 18. Với 20 tick/giây, cooldown 12 tick là 0,6 giây và cast 4 tick là 0,2 giây mô phỏng. Không cộng hai số rồi gọi toàn bộ là cooldown; lần dùng kế chỉ có thể bắt đầu ở 26, sớm nhất commit tiếp theo ở 30.

**Bài 2**

| Sau thao tác | Kết quả | Tổng nước | Giữ | Available | Charge mist / đang giữ |
|---|---|---:|---:|---:|---|
| Request ban đầu | STARTED | 120 | 30 | 90 | 2 / 1 |
| Tiêu 80 | true | 40 | 30 | 10 | 2 / 1 |
| Xin tiêu 11 | false | 40 | 30 | 10 | 2 / 1 |
| Bổ sung 100 | Nhận thực 80 | 120 | 30 | 90 | 2 / 1 |
| Hủy token | CANCELLED | 120 | 0 | 120 | 2 / 0 |

Cap áp vào ví tổng, nên chỉ nhận thêm 80 trong số 100 đề nghị. Charge chưa bị tiêu ở request; nó chỉ đang giữ. Hủy giải phóng giữ chỗ, không cộng 30. Thêm một lệnh hủy cùng token phải trả NOT_PENDING và giữ tổng 120.

**Bài 3**

Tuần tự:

| Mốc | Lượt ngay sau xử lý tại mốc | Deadline kế |
|---|---:|---|
| 0, đã tiêu | 2 | 10 |
| 4, đã tiêu | 1 | 10 |
| 10, đã hồi | 2 | 20 |
| 12, đã tiêu | 1 | 20 |
| 20, đã hồi | 2 | 30 |
| 25, chỉ quan sát | 2 | 30 |
| 30, đã hồi | 3 | Không có |

Đầy từ 30 đến 40 không tích lũy thời gian hồi ẩn. Tiêu tại 41 tạo deadline 51.

Song song, ba lượt tiêu có deadline 10, 14, 22. Tới 25 đã đầy 3, trong khi tuần tự mới có 2. Cả hai có thể là thiết kế đúng; sai là gọi một mô hình bằng tên mô hình kia hoặc hiển thị tiến độ không khớp.

**Bài 4**

| Nhánh | Kết quả chính | Nước cuối | Charge mist | Độ ẩm cây |
|---|---|---:|---:|---:|
| A | FAILED với TARGET_CHANGED tại 4 | 120 | 2 | 1 |
| B | COMMITTED tại 4; hủy trả NOT_PENDING | 90 | 1 | 18 |
| C | Pending cũ bị hủy; token cũ không hủy pending mới; mới commit tại 4 | 90 | 1 | 18 |

Ở A chưa từng tiêu 30 nên cộng hoàn sẽ sinh nước. Ở B tác dụng đã xảy ra nên hoàn vô điều kiện cho phép tưới miễn phí. Ở C callback cũ phải không được chạm activation mới; cần token/epoch thay vì “hủy kỹ năng mist hiện tại”.

**Bài 5**

Sau 3: nước 4, độ ẩm +2. Sau 6: nước 1, độ ẩm +4. Tại 9: không đủ 3 nước, dừng; vẫn nước 1 và +4 độ ẩm. Bước nhảy 0→9 cần xử lý hạn 3, 6 rồi 9 theo cùng luật; không chỉ tiêu 3 nước một lần ở 9 hoặc cho đủ ba tác dụng rồi trừ sau.

Hủy ở 6 theo deadline-trước-input đã trải qua hai nhịp: nước 1, độ ẩm +4; dừng trước nhịp 9. Nếu input-trước-deadline là luật đã chọn thì có thể khác, nhưng không được trộn hai luật giữa UI và authority.

Các phần hợp đồng cần thêm gồm: clock pause/slow motion; token/scene lifecycle; cách xác nhận target mỗi nhịp; cách tự cập nhật version khi chính channel vừa đổi cây; quyền hủy; giữ chỗ cho từng nhịp hay cả đoạn; giới hạn số nhịp bù; xử lý mất asset trình bày; giá modifier chốt theo nhịp hay lúc bắt đầu. Không cần lựa chọn nào cũng giống kỹ năng tức thời, chỉ cần nhất quán và có test.

**Bài 6**

Một bộ kết quả tối thiểu:

- Ca refill/hủy dùng đúng dữ kiện bài 2, cuối là 120 nước chứ không 150.
- Grow commit ở 6: readyAt 36, nextChargeAt 46. Lệnh mới ở 36 trả NO_CHARGE; lệnh mới có seq khác ở 46 được nhận. Việc thử ở 36 không phải một activation chờ tự chạy.
- Mist commit ở 4, thử seq 2 ở 4 trả BUSY; sau advanceTo(16), gửi lại seq 2 trả STALE_COMMAND, không có pending mới. Muốn dùng lúc 16 cần lệnh mới.
- Mist commit ở 4 rồi sceneReset cùng tick: nước vẫn 90, charge vẫn 1, readyAt vẫn 16; sau recovery/khóa nhóm, ở 7 gửi seq mới cho mist vẫn COOLDOWN. Cảnh mới không phải game mới.
- Mist request ở 0, advanceTo(100), không đọc trace: cây chỉ +18, nước chỉ giảm 30. Snapshot tại 100 đọc một hoặc nhiều lần không thay đổi các số đó.
- Request mist tại 0; advanceTo(4) hai lần. Nước vẫn 90, độ ẩm vẫn 18, chỉ có một sự kiện COMMITTED cho token đó.

Nếu test của bạn dùng seq đã bị từ chối để thử một yêu cầu hợp lệ mới, hãy sửa test cấp seq mới; đừng sửa runtime bỏ dedup chỉ để test qua. Tương tự, không sửa version của cây trực tiếp để né policy kiểm tra thay đổi; hãy quyết định policy mới trước rồi cập nhật test và tài liệu cùng nhau.

</details>

## 13. Câu hỏi tự kiểm tra

1. Tại sao “còn 30 nước” chưa đủ để cho một hành động giá 30 được bắt đầu?
2. Tài nguyên tổng, giữ chỗ và available khác nhau thế nào khi đang chuẩn bị?
3. Nếu cooldown đã hết mà charge bằng 0, UI cần truyền đạt điều gì?
4. Tại sao hồi tuần tự không reset deadline lượt đầu khi tiêu lượt thứ hai?
5. Callback hủy cần mang thông tin nào để không ảnh hưởng activation ở cảnh mới?
6. Deadline tick có tự bảo đảm xử lý pause, lưu/tải và hồi offline không?
7. Khi animation marker bị phát hai lần do blend, tầng nào phải ngăn tác dụng bị áp hai lần?
8. Bộ kiểm thử 19.595 checks đã cung cấp bằng chứng gì và chưa thể chứng minh điều gì?

<details>
<summary>Đáp án gợi ý cho tám câu hỏi tự kiểm tra</summary>

1. **Số tổng chưa phải số khả dụng.** Một phần nước có thể đang giữ cho activation khác; ngoài giá còn phải qua cổng actor, đối tượng, charge, cooldown, khóa nhóm và recovery. Truy vấn UI chỉ mô tả một thời điểm, nên request và commit vẫn cần kiểm tra đúng hợp đồng.
2. **Giữ chỗ không phải tiêu rồi hoàn.** Với 120 tổng và 30 giữ, available là 90; request không làm tổng giảm. Commit trừ 30 và xóa giữ, còn hủy trước commit chỉ xóa giữ nên không sinh thêm nước hay vượt cap.
3. **Hết cooldown không bằng sẵn sàng.** UI cần hiện 0 lượt và hạn hồi charge kế, chẳng hạn grow ở tick 36 còn chờ tới 46. Nó không được bật nút chỉ vì một vòng đếm hồi riêng vừa về 0.
4. **Deadline cũ bảo toàn tiến độ đã chờ.** Tiêu lượt thứ hai không khởi động lại quá trình đang hồi lượt thứ nhất. Với commit ở 4 và 20, các mốc hồi tuần tự vẫn là 24 rồi 44; mô hình song song có dữ liệu và ý nghĩa khác.
5. **Callback phải chỉ đúng activation.** Mang token gồm epoch và sequence, rồi chỉ hủy nếu token khớp pending hiện tại. Callback của cảnh cũ phải trả NOT_PENDING hoặc bị loại, không gọi một lệnh hủy chung lên hành động mới.
6. **Deadline chỉ có nghĩa trong miền đồng hồ đã chọn.** Pause phải dừng tick mô phỏng; lưu/tải phải giữ origin hoặc quy đổi remaining nhất quán. Hồi khi tắt ứng dụng là chính sách bổ sung cần nguồn thời gian và quy tắc riêng, không tự xuất hiện từ một con số readyAt.
7. **Chủ sở hữu simulation ngăn áp dụng đôi.** Marker chỉ là tín hiệu có token; owner kiểm tra activation còn chờ và commit đúng một lần. Hai clip blend hay hai handler trình bày không được trở thành hai nơi ghi tài nguyên hoặc độ ẩm.
8. **Kiểm thử cung cấp bằng chứng có phạm vi.** Các ca chỉ định và chuỗi seed cố định kiểm tra bất biến tài nguyên, charge, deadline, token và giới hạn trace của mã thuần. Chúng không chứng minh mọi lịch đầu vào, engine/UI/mạng, độ khớp hoạt ảnh hoặc khả năng tiếp cận thực tế.

</details>

Trước khi thử với người chơi, hãy tự thực hiện một lượt: dùng, hủy, dùng lại; mở menu khi đang chuẩn bị; đổi cây đúng trước commit; chuyển cảnh sau commit; thử gamepad và mapping thay thế; thử UI chỉ dựa trên snapshot; chạy ở nhịp render thấp mà giữ cùng lịch logic. Ghi lại sai khác bằng tick/token, không bằng cảm giác “hình như timer chậm”.

Bản nguyên mẫu đủ để tiếp tục tích hợp khi bạn giải thích được mọi lần trừ giá bằng một commit, mọi lần giải phóng bằng đúng token, và mọi trạng thái “chưa dùng được” bằng những điều kiện quan sát được. Nó chưa phải hệ thống khả năng sản xuất, chưa có quyền quyết định mạng, và chưa được kiểm tra hình ảnh/hoạt ảnh trong engine.

## 14. Checklist nghiệm thu

- [ ] Định nghĩa kỹ năng dùng chung không chứa charge, pending hoặc deadline đang thay đổi của từng actor.
- [ ] Mỗi ý định mới có sequence mới; lệnh đã xét không tự thực thi lại sau khi hết bận hoặc hết hồi.
- [ ] Tổng, giữ chỗ và available được kiểm tra theo cùng cổng; mọi ca đều giữ được 0 ≤ giữ ≤ tổng ≤ cap.
- [ ] Thiếu bất kỳ tài nguyên nào làm cả yêu cầu thất bại, không tạo trừ giá nửa chừng.
- [ ] Hủy trước commit giải phóng đúng token; hủy lặp và hủy sau commit không làm tăng tài nguyên.
- [ ] Tick commit, cooldown, khóa nhóm, recovery và hồi charge có đơn vị, gốc thời gian và thứ tự mốc bằng nhau được ghi rõ.
- [ ] Hồi tuần tự giữ tiến độ lượt đầu khi tiêu lượt sau; đầy charge không tích lũy tiến độ ngầm.
- [ ] Commit xác nhận lại khoảng cách, actor, scene và handle/generation/version theo policy; ID tái dùng phải được backend cấp thế hệ mới.
- [ ] Đổi cảnh hủy pending cũ nhưng chỉ reset những dữ liệu đã công bố; cooldown đã commit không được hồi miễn phí ngoài ý muốn.
- [ ] UI/animation chỉ đọc snapshot và kết quả; marker lặp hoặc thiếu asset không tạo thêm tác dụng hay hoàn tiền logic.
- [ ] Kiểm thử bao gồm deadline chính xác, bước lớn, target cũ, refill tới cap và cập nhật hai lần cùng tick; kết quả số khớp dữ kiện bài tập.
- [ ] Prompt theo mapping hiện hành và phản hồi không chỉ dựa vào màu/âm thanh; thử engine, thiết bị và người dùng được ghi riêng, không suy từ kiểm thử Node.

## 15. Tài liệu tham khảo

Những nguồn sau được mở để đối chiếu API và khái niệm khi soạn bài. Dữ kiện nhà kính, công thức thời gian của ca thực hành, chương trình và bài tập là mô hình học tập tự xây dựng. Chọn tài liệu đúng phiên bản dự án; đường dẫn stable hoặc tài liệu trực tuyến có thể thay đổi.

1. [Epic: Using Gameplay Abilities](https://dev.epicgames.com/documentation/unreal-engine/using-gameplay-abilities-in-unreal-engine) — vòng đời kiểm tra, kích hoạt, commit, hủy và kết thúc; đối chiếu khi tích hợp framework thay vì tự nhân đôi giá/cooldown.
2. [Epic: Gameplay Attributes and Attribute Sets](https://dev.epicgames.com/documentation/en-us/unreal-engine/gameplay-attributes-and-attribute-sets-for-the-gameplay-ability-system-in-unreal-engine) — thuộc tính, base/current và quản lý thay đổi theo hợp đồng hệ thống.
3. [Godot 4.5: Timer](https://docs.godotengine.org/en/4.5/classes/class_timer.html) — pause, time scale và vòng xử lý của timer; callback đánh thức không thay thế kiểm tra activation.
4. [Godot 4.5: Using InputEvent](https://docs.godotengine.org/en/4.5/tutorials/inputs/inputevent.html) — input actions, mapping và đường xử lý input có GUI.
5. [MDN: Performance.now](https://developer.mozilla.org/en-US/docs/Web/API/Performance/now) — timestamp đơn điệu, đơn vị và những giới hạn khi hệ thống ngủ; không đồng nhất nó với đồng hồ gameplay.
6. [W3C: High Resolution Time](https://www.w3.org/TR/hr-time-3/) — đặc tả time origin và thời gian độ phân giải cao; bản được mở là tài liệu đang phát triển, không phải quy tắc cooldown trò chơi.
7. [Game Accessibility Guidelines: Allow controls to be remapped/reconfigured](https://gameaccessibilityguidelines.com/allow-controls-to-be-remapped-reconfigured/) — lý do cung cấp remap trong trò chơi và prompt phù hợp mapping; không phải chứng nhận kiểm thử cho nguyên mẫu này.
