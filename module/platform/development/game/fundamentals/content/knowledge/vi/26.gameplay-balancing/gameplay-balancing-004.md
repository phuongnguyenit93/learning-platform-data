# Thiết kế kinh tế tài nguyên và vòng lưu chuyển vật phẩm

> **Trọng tâm bài học:** Thiết kế nguồn cấp, kho, nơi tiêu thụ và công thức như một mạng dòng tài nguyên có đơn vị, giới hạn và mục đích chơi rõ ràng. **Nguyên tắc cốt lõi:** Đối soát từng loại tài nguyên qua trạng thái đã cam kết, kiểm tra đủ đầu vào trước khi cộng đầu ra, và giữ nguyên quyết định khi retry; một sổ đúng số học chưa chứng minh vòng chơi hấp dẫn hoặc công bằng.

## Mục tiêu học tập

- Phân biệt số đang có trong kho với lượng đi qua hệ thống trong một khoảng thời gian.
- Vẽ nguồn cấp, nơi tiêu thụ, công thức chuyển đổi và trao đổi, đồng thời chỉ rõ ranh giới đang quan sát.
- Lập phương trình biến thiên theo từng loại tài nguyên mà không cộng lẫn đơn vị.
- Tìm nút thắt, vòng phản hồi và trường hợp kho đầy làm mất ý nghĩa của một phần thưởng.
- Chọn quy tắc tràn kho, giới hạn nguồn và cập nhật nguyên tử, rồi kiểm tra chúng bằng dữ kiện cụ thể.
- Đọc kết quả mô hình đúng phạm vi: kiểm thử số học không thay cho quan sát lựa chọn, nhịp độ và cảm nhận của người chơi.

Một người chơi có tám hạt giống nhưng không có nước chưa chắc đang “giàu”. Nếu mọi hành động có ích đều cần nước, tám hạt ấy đang nằm ngoài vòng sử dụng. Ngược lại, một kho lúc nào cũng đầy có thể cho thấy nguồn cấp quá mạnh, nhưng cũng có thể do người chơi không hiểu nơi tiêu thụ hoặc không muốn đổi vật phẩm đang giữ.

Thiết kế kinh tế tài nguyên bắt đầu từ câu hỏi **tài nguyên giúp người chơi quyết định điều gì**, rồi mới đến câu hỏi mỗi hành động cộng hoặc trừ bao nhiêu. Bài này dùng một khu vườn hư cấu để nối ba lớp: sơ đồ thiết kế, phương trình tồn kho và chương trình cập nhật có thể kiểm tra lại. Không có tiền thật, mua bán ngoài trò chơi, cơ chế đặt cược hoặc mục tiêu ép người chơi quay lại.

## 1. Bối cảnh và kiến thức đầu vào

Bài giả định bạn đọc được bảng, hàm JavaScript, mảng và đối tượng. Không cần engine để chạy ví dụ. Kiến thức về tiến trình và dữ liệu lưu giúp hiểu ranh giới tích hợp, nhưng bài không yêu cầu một dự án hay định dạng lưu từ bài khác.

**Phạm vi mô hình:** mỗi lệnh là một sự kiện được bộ điều phối trò chơi tin cậy chuyển vào. Phép chuyển đổi diễn ra tức thời trong mô hình kế toán; nó chưa mô phỏng cây lớn theo thời gian, di chuyển đến luống, hoạt ảnh, tải tài nguyên, mạng hay ghi đĩa. Những điều đó phải được nối thêm bằng hợp đồng riêng, không suy ra từ tên công thức.

## 2. Tài nguyên, tồn kho và dòng chảy không phải một đại lượng

### 2.1. Một đơn vị phải có nghĩa trước khi nó có giá

Trong khu vườn:

| Mã | Ý nghĩa trong bài | Đơn vị |
|---|---|---|
| water | Nước có thể dùng ngay | Một đơn vị nước hư cấu |
| seed | Hạt giống có thể trồng | Một hạt |
| crop | Nông sản đã thu vào kho | Một nông sản |
| compost | Phân ủ đã hoàn tất | Một gói |
| ticket | Phiếu trang trí kiếm trong trò chơi | Một phiếu, không quy đổi tiền thật |

“Có 3” không đủ để tạo một hợp đồng dữ liệu. Phải biết đó là ba cây đang lớn, ba sản phẩm đã thu hoạch hay ba phiếu trang trí. Nếu một cây còn phải chờ hoàn tất mới thu được sản phẩm, cây đang lớn và sản phẩm sẵn dùng là hai loại trạng thái khác nhau.

Tài nguyên cũng không nhất thiết là vật phẩm nhìn thấy được. Một lượt gieo đang rảnh, chỗ chứa, thời gian người chơi chủ động thao tác hoặc quyền chọn một phần thưởng có thể là giới hạn quan trọng. Tuy vậy, không nên ép tất cả vào cùng một số dư. Một “lượt máy rảnh” và một “hạt giống” có hành vi lưu, tiêu hao và phục hồi khác nhau.

Trong sơ đồ của bài, chỗ chứa là **ràng buộc** của kho. Nó chưa phải vật phẩm có thể trao đổi. Nếu game có túi đồ hoặc nâng cấp kho, cần mô hình riêng cho quyền sở hữu túi và sức chứa do túi cung cấp.

### 2.2. Tồn kho là ảnh chụp; dòng chảy là lượng trong một cửa sổ

Ký hiệu \(x_i(t)\) là số dư tài nguyên \(i\) tại thời điểm \(t\). Đây là tồn kho, chẳng hạn 8 đơn vị nước tại cuối một lượt.

Một dòng chảy có thể được mô tả bằng:

- **Số lượng trong cửa sổ:** đã nhận 15 nước trong ba sự kiện mưa.
- **Tốc độ:** dự kiến nhận trung bình 5 nước mỗi phút.
- **Số lượt giao dịch:** đã đổi nông sản hai lần.
- **Hiệu suất:** tạo được bao nhiêu nông sản trên một đơn vị nước.

Bốn con số không thay thế nhau. Hai lần đổi có thể dùng một hoặc nhiều mẻ; tốc độ thiết kế không bảo đảm sự kiện thật đã xảy ra; tổng phần thưởng được đề nghị không đồng nghĩa với lượng đã vào kho.

Khi ghi “5 nước/phút”, cần nói phút nào:

1. Phút mô phỏng đang chạy, không tính tạm dừng?
2. Phút thực tế từ lúc mở game?
3. Phút thao tác trong một hoạt động cụ thể?
4. Trung bình của những phiên có hành động đó, hay mọi phiên đủ điều kiện?

Mô hình bên dưới không tự phát mưa theo phút. Nó nhận các sự kiện mưa có tick theo thứ tự đã cam kết. Vì thế kết quả “15 nước được đề nghị” là đếm ba sự kiện, không phải một phép đo tốc độ sản xuất.

### 2.3. Số dư bằng nhau có thể che hai trải nghiệm rất khác

Giả sử sau mười phút hai người đều còn bốn hạt:

- Người A nhận bốn hạt, dùng bốn hạt, rồi nhận thêm bốn.
- Người B bắt đầu với bốn hạt và không làm gì.

Ảnh chụp cuối không cho biết vòng kinh tế có hoạt động. Cần xem ít nhất tồn đầu, tổng vào, tổng ra và tồn cuối. Khi đánh giá trải nghiệm, bổ sung cơ hội tiêu thụ, quyết định được chọn, lần thiếu tài nguyên và thời gian chờ. Không thể kết luận người B “không thích trồng” chỉ từ việc số dư không đổi.

## 3. Vẽ mạng tài nguyên trước khi chỉnh từng con số

Ngôn ngữ sơ đồ Machinations là một cách nhìn trò chơi qua nguồn, kho, nơi tiêu thụ, chuyển đổi và trao đổi. Đây là công cụ biểu diễn quan hệ, không phải bằng chứng rằng một cấu hình tự động cân bằng. Tài liệu gốc phân biệt các nút tạo, giữ, tiêu hủy, đổi loại và trao đổi tài nguyên. [Machinations: Framework basics](https://machinations.io/docs/framework-basics)

### 3.1. Chọn ranh giới quan sát

Một nông sản rời kho người chơi để đến hội chợ có thể là:

- Nơi tiêu thụ, nếu hệ thống chỉ quan sát kho người chơi và không mô hình hóa hàng hóa bên hội chợ.
- Chuyển đổi nông sản thành phiếu, nếu chỉ theo dõi đầu vào và đầu ra của giao dịch.
- Trao đổi giữa hai tác nhân, nếu còn theo dõi kho nông sản và kho phiếu của hội chợ.

Không có mâu thuẫn nếu ranh giới được ghi rõ. Sai lầm là gọi một thao tác “chuyển cho NPC”, nhưng chỉ trừ kho người chơi ở một nơi rồi lại cộng một phần thưởng từ nơi khác mà không có giao dịch liên kết.

Trong bài, hội chợ không có kho riêng. Lệnh exchange được ghi như một công thức: ba nông sản ra, hai phiếu vào. Nó không chứng minh hội chợ có nguồn cung vô hạn trong thế giới game; đó là quyết định đơn giản hóa của mô hình.

### 3.2. Nguồn cấp không chỉ là một dấu cộng

Mỗi nguồn cần trả lời:

- Điều kiện nào cho phép nguồn phát?
- Ai xác nhận điều kiện ấy?
- Phát một lần, theo sự kiện hay theo chu kỳ?
- Có giới hạn theo phiên, ngày mô phỏng hoặc hoạt động không?
- Kho đầy thì từ chối, giữ ngoài thế giới, chuyển vào hộp thư hay ghi nhận phần tràn?
- Có thể nhận lại cùng một sự kiện không?

Ví dụ, một túi hạt đầu phiên chỉ được nhận một mẻ. Mưa có thể đề nghị nhiều nước hơn chỗ trống. Hai nguồn này cố ý có chính sách khác nhau: túi hạt từ chối toàn bộ nếu không chứa được, còn mưa chấp nhận phần chứa được và ghi rõ phần tràn.

Không nên dùng chung một hàm “cộng rồi clamp” mà không biết mất gì. Một túi hạt tự biến mất khi kho gần đầy gây bất ngờ khác hẳn nước mưa chảy tràn đã được diễn đạt trước.

### 3.3. Nơi tiêu thụ phải tạo một quyết định có nghĩa

Nơi tiêu thụ đưa tài nguyên ra khỏi ranh giới đang xét. Trong vườn, dùng ba phiếu để trang trí hoặc tặng một nông sản là nơi tiêu thụ của phiếu hoặc nông sản.

Một nơi tiêu thụ không có giá trị với người chơi có thể làm số dư tăng mãi dù phương trình rất đẹp. Ngược lại, nơi tiêu thụ bắt buộc quá dày có thể khiến người chơi không bao giờ thử lựa chọn tùy ý. Vì vậy cần ghi cả:

- Điều kiện mở.
- Lợi ích hoặc thay đổi được cam kết.
- Chi phí và thời điểm trừ.
- Có hủy trước khi cam kết hay không.
- Hành vi khi không đủ số dư.

Chương trình chỉ mô hình hóa trừ phiếu của decorate. Nó chưa tạo vật trang trí. Trong game thật, quyền sở hữu trang trí và trừ phiếu phải nằm trong cùng một giao dịch mô hình, hoặc có cơ chế phục hồi rõ. Không được lấy ví dụ trừ phiếu này làm sẵn một hệ thống mua vật phẩm hoàn chỉnh.

### 3.4. Chuyển đổi nối các vòng, nhưng cũng nối các rủi ro

Ba nông sản đổi hai phiếu nối vòng trồng trọt với vòng trang trí. Hai nông sản làm một phân ủ, rồi một phân ủ cùng một nước tạo hai hạt, nối đầu ra về đầu vào.

Lúc này, chỉnh sản lượng crop không chỉ tác động đến tốc độ nhận phiếu. Nó còn thay đổi nguồn hạt qua phân ủ. Một thay đổi có thể đồng thời:

- Làm bớt thiếu hạt.
- Tăng cạnh tranh giữa dùng crop để ủ và để đổi phiếu.
- Làm kho phân ủ đầy hơn.
- Tăng lượng nước cần để tái tạo hạt.

Cần xét cả mạng thay vì “giảm giá trang trí cho dễ” mà không biết phiếu đến từ đâu.

### 3.5. Sơ đồ vòng vườn

Sơ đồ dưới là đồ thị giải thích, không phải cú pháp chạy trong Machinations. Các nhãn ghi số cho **một mẻ** của ví dụ.

```mermaid
flowchart LR
    Rain["Mưa: đề nghị 5 nước"] --> Water["Kho nước, cap 10"]
    Kit["Túi đầu phiên: 2 hạt, tối đa 1 mẻ"] --> Seed["Kho hạt, cap 8"]
    Water --> Grow["grow: 2 nước + 1 hạt"]
    Seed --> Grow
    Grow --> Crop["Kho nông sản: +3, cap 10"]
    Crop --> Composting["compost: 2 nông sản"]
    Composting --> Compost["Kho phân ủ: +1, cap 4"]
    Compost --> Enrich["enrich: 1 phân + 1 nước"]
    Water --> Enrich
    Enrich --> Seed
    Crop --> Exchange["exchange: 3 nông sản"]
    Exchange --> Ticket["Kho phiếu: +2, cap 6"]
    Ticket --> Decorate["decorate: tiêu thụ 3 phiếu"]
    Crop --> Donate["donate: tiêu thụ 1 nông sản"]
    Water --> Spill["Phần mưa không chứa được: ghi spill"]
```

Đồ thị làm lộ chỗ tách quyết định: cùng một crop có thể thành phiếu, phân ủ hoặc quà tặng. Nó cũng làm lộ phụ thuộc: nhiều hạt chưa đủ nếu nước là đầu vào của cả grow và enrich.

## 4. Phương trình số dư: đối soát theo từng tài nguyên

### 4.1. Quy tắc cơ bản

Với tài nguyên \(i\) trong một cửa sổ:

\[
x_i^{cuối}
= x_i^{đầu}
+ credit_i
- debit_i.
\]

credit là lượng thực sự được đưa vào kho. debit là lượng thực sự được lấy khỏi kho. Chúng gồm cả đầu ra và đầu vào của công thức, không chỉ nguồn ngoài và nơi tiêu thụ cuối.

Đối với nguồn có tràn:

\[
offered_i = sourceAccepted_i + spill_i.
\]

offered là lượng nguồn đề nghị. spill là phần không vào kho. Trong chương trình, offered và spill chỉ tăng với sự kiện source đã được cam kết. Một túi hạt bị từ chối không tính là nguồn đã phát rồi mất; nó là một đề nghị chưa được chấp nhận.

Không thay credit bằng offered trong phương trình số dư. Nếu kho nước 9, mưa đề nghị 5 nhưng cap 10, credit chỉ là 1 và spill là 4.

### 4.2. Vector chuyển đổi

Theo thứ tự nước, hạt, nông sản, phân ủ, phiếu:

\[
\Delta grow = (-2,-1,+3,0,0)
\]

\[
\Delta compost = (0,0,-2,+1,0)
\]

\[
\Delta enrich = (-1,+2,0,-1,0)
\]

\[
\Delta exchange = (0,0,-3,0,+2).
\]

Đây không phải định luật bảo toàn khối lượng. Mỗi trục dùng một đơn vị thiết kế khác nhau. Tổng các thành phần của một vector không phải “giá trị kinh tế” và cũng không phải “năng lượng”.

Nếu bạn cần một thước đo quy đổi, phải đặt một mô hình giá trị riêng: chẳng hạn chi phí cơ hội tính theo nước và thao tác trong một bối cảnh cụ thể. Giá trị đó không tự có vì mọi tài nguyên đang lưu dưới kiểu số nguyên.

### 4.3. Mẻ nguyên và tốc độ trung bình

Một công thức cần hai crop không thể chạy 0,5 mẻ tức thời nếu game không hỗ trợ chia nhỏ. Tuy nhiên, trong phân tích dài hạn có thể dùng 1,5 mẻ/phút để mô tả ba mẻ trong hai phút.

Hãy tách:

- Đại lượng phân tích trung bình.
- Giao dịch rời rạc.
- Thời điểm công thức được phép bắt đầu.
- Thời điểm đầu ra sẵn dùng.

Mô hình sự kiện ở mục 8 chỉ xử lý mẻ nguyên, tối đa 100 mẻ trong một lệnh. Nó không tự bảo đảm một tỷ lệ trung bình có lịch thực hiện khả thi.

### 4.4. Tiền tố quan trọng hơn tổng cuối

Một kế hoạch có đủ tổng đầu vào vẫn có thể không chạy được theo thứ tự đã chọn. Ví dụ, enrich tạo hạt từ phân ủ, nhưng phân ủ lại cần crop; nếu bắt đầu không có hạt, crop hoặc phân ủ, vòng ấy không tự khởi động dù xét tổng một chu kỳ có vẻ thuận lợi.

Điều kiện cho từng giao dịch:

\[
stock_i^{trước} \ge input_i.
\]

Sau khi trừ đầu vào và cộng đầu ra:

\[
0 \le stock_i^{sau} \le cap_i.
\]

Đầu ra của chính giao dịch không được dùng để biện hộ cho đầu vào chưa có. Với công thức có cùng một tài nguyên ở cả hai vế, chỉ kiểm tra delta ròng là chưa đủ. Trường hợp công thức đổi hai hạt thành ba hạt vẫn phải có ít nhất hai hạt trước khi chạy.

Chương trình kiểm tra debit trên tồn trước, sau đó mới xét trạng thái sau. Danh mục hiện tại không có công thức cùng tài nguyên ở cả hai vế, nhưng thứ tự kiểm tra vẫn được giữ để không cài sẵn giả định sai.

## 5. Giới hạn kho, thời gian và tính nguyên tử

### 5.1. Cap không phải chỉ là một con số chống tràn kiểu dữ liệu

Cap tạo áp lực lựa chọn và cũng tạo khả năng lãng phí. Một kho nhỏ có thể khuyến khích dùng thường xuyên, nhưng còn có thể:

- Ép người chơi đi trả đồ liên tục.
- Làm phần thưởng mất ý nghĩa trước khi được nhìn thấy.
- Khiến người dùng phương án điều khiển chậm hơn có nhiều thao tác quản lý hơn.
- Làm một công thức không thể chạy vì một đầu ra phụ không còn chỗ.

Đừng dùng cap như lời giải duy nhất cho nguồn cấp quá mạnh. Nó có thể che thặng dư: số dư đứng yên tại 10 nhưng mưa vẫn tràn 100. Đồ thị số dư phẳng không cho biết hệ thống đã cân bằng.

### 5.2. Hai chính sách tràn khác nhau trong bài

**Nguồn mưa:** nhận phần vừa kho, ghi phần tràn, sự kiện vẫn được cam kết kể cả tất cả nước đều tràn. Điều này phù hợp với một sự kiện thời tiết đã xảy ra; số mẻ nguồn vẫn được dùng.

**Túi hạt và mọi công thức:** nếu bất kỳ đầu ra nào vượt cap, từ chối toàn bộ. Không trừ một phần đầu vào; không tự giảm số mẻ; không tự bán hoặc hủy phần thừa.

Bởi vậy grow hai mẻ không tương đương hai lần grow một mẻ nếu giữa hai lần có hành động dùng crop. Lệnh nhiều mẻ là một yêu cầu nguyên tử trên cùng một ảnh chụp.

Nếu sản phẩm muốn hỗ trợ “làm nhiều nhất có thể”, hãy thiết kế nó thành hành vi có tên, công bố số mẻ thật trước cam kết và ghi lại số mẻ đã làm. Không để một lệnh 10 mẻ âm thầm trở thành 7 mẻ trong code.

### 5.3. Một mốc cam kết duy nhất

Cập nhật sau đây không nguyên tử:

1. Trừ hạt.
2. Phát hoạt ảnh.
3. Trừ nước.
4. Phát hiện kho crop đầy.
5. Báo thất bại.

Người chơi mất hạt dù không nhận đầu ra. Một cố gắng cộng trả có thể lại thất bại nếu observer hoặc một thao tác khác xen vào.

Mô hình bài dùng trình tự:

1. Chuẩn hóa lệnh và nhận diện retry.
2. Kiểm tra revision, tick và giới hạn nguồn.
3. Tạo debit, credit, offered, spill trên biến tạm.
4. Kiểm tra đủ đầu vào, cap và giới hạn số nguyên.
5. Tạo dòng sổ cùng receipt.
6. Công bố trạng thái mới một lần, không gọi callback ngoài ở giữa.

Tính nguyên tử ở đây chỉ là trong một hàm đồng bộ chạy trên bộ nhớ. Ví dụ không mô phỏng lỗi cấp phát bộ nhớ hoặc lỗi máy ảo chen giữa các phép gán nội bộ. Nó không bảo đảm tiến trình không bị tắt, giao dịch máy chủ không xung đột hoặc tệp đã xuống thiết bị. Hệ thống nhiều người chơi cần nơi quyết định có thẩm quyền và giao dịch lưu phù hợp. Một hàng đợi UI không thay cho điều đó.

### 5.4. Tách ý định, sự thật và hiệu ứng trình bày

Người chơi nhấn “ủ hai mẻ” là ý định. Lệnh được cam kết với revision mới là sự thật mô hình. Hạt sáng, âm thanh và toast là trình bày.

Chỉ cập nhật số dư từ snapshot được xác nhận. Không vừa trừ ở UI khi nhấn nút, vừa trừ thêm khi nhận callback. Nếu cần dự đoán để phản hồi nhanh, phải có lớp dự đoán tách biệt và khả năng đối chiếu với trạng thái thật.

Việc kết nối signal vào engine giúp các thành phần nhận thông báo, nhưng không tự mang ngữ nghĩa chỉ xử lý một lần. Kết nối trùng, mở lại HUD hoặc nhận lại thông điệp vẫn cần được thiết kế. [Godot 4.5: Using signals](https://docs.godotengine.org/en/4.5/getting_started/step_by_step/signals.html)

## 6. Nút thắt và phản hồi: cân bằng mạng, không chỉ cân bằng kho

### 6.1. Tài nguyên hiếm theo mục tiêu đang chọn

Trong nhánh trang trí, grow rồi exchange biến một hạt và hai nước thành hai phiếu. Trong nhánh tái tạo, grow–compost–enrich tiêu nước để giữ vòng hạt.

Khi người chơi dồn crop vào trang trí, họ bớt nguyên liệu để tái tạo hạt. Điều đó có thể là một lựa chọn tốt nếu còn nguồn hạt phía trước, hoặc là ngõ cụt nếu trò chơi yêu cầu tiếp tục trồng mà không có đường hồi phục.

Một bảng cân bằng cần ghi câu hỏi “người chơi còn con đường nào sau quyết định này?”. Việc mọi số dư không âm không chứng minh mục tiêu còn đạt được. Phân tích khả năng hoàn thành cần đưa số dư và quyền mở khóa vào không gian trạng thái, kèm giới hạn tìm kiếm trung thực.

### 6.2. Vòng tăng tài nguyên không tự động là lỗi

Một chu kỳ có thể tạo thêm hạt vì nó còn tiêu nước, thời gian và thao tác. Nếu gọi đó là “vòng lời vô hạn” chỉ bằng cách nhìn hạt, bạn đã bỏ ranh giới.

Hãy cộng vector của cả chu kỳ, bao gồm:

- Đầu vào ngoài vòng.
- Chỗ máy và chỗ kho.
- Thời gian khóa.
- Giới hạn nguồn.
- Chi phí thay thế hoặc điều kiện tái kích hoạt.

Khi tất cả đầu vào thực sự đã được tính mà một vòng vẫn tạo giá trị thiết kế không giới hạn, hỏi đó là chủ ý của game hay không. Một trò chơi thư giãn có thể muốn sự dồi dào sau giai đoạn làm quen; trò chơi giải đố tài nguyên có thể không. Không có tỷ lệ đúng chung cho mọi thể loại.

### 6.3. Phản hồi dương và âm cần được gọi tên

Ví dụ giả định: thêm luống giúp thu được nhiều crop; nhiều crop giúp mở thêm luống. Đây là phản hồi dương nếu lợi thế tự củng cố. Nó có thể tạo cảm giác phát triển, nhưng cũng có thể làm người đi sau khó bắt kịp trong chế độ cạnh tranh.

Phản hồi âm có thể đến từ giới hạn chỗ trồng, chi phí vận hành hoặc mục tiêu tiêu thụ tăng theo quy mô. Không phải cứ tăng chi phí là trải nghiệm tốt: nếu mọi lợi ích bị triệt tiêu hoàn toàn, nâng cấp có thể chỉ làm số lớn hơn mà không thay đổi quyết định.

Trong bài thực hành không có nâng cấp luống hay tự động tăng nguồn. Các ví dụ phản hồi này là hướng phân tích khi mở rộng, không phải khả năng đã được kiểm thử của chương trình.

### 6.4. Theo dõi dòng bị chặn, không chỉ dòng đã xảy ra

Sổ cam kết cho biết cái gì đã chuyển. Receipt từ chối giúp phân biệt:

- Thiếu đầu vào.
- Đầy đầu ra.
- Hết giới hạn nguồn.
- Dữ liệu ý định đã cũ.
- Tick đi ngược.
- Không còn chỗ cho lịch sử giao dịch.

Nhưng số lần từ chối chưa bằng nhu cầu độc lập. Một người nhấn 20 lần cùng một nút có thể tạo 20 ý định mới hoặc chỉ một ý định bị gửi lại. Cần đếm theo mục đích phân tích, không lấy số callback làm số người hay số lựa chọn.

Receipt trong chương trình chỉ lưu kết quả để retry đúng. Nó chưa là hệ thống phân tích hành vi có cửa sổ, nhóm người hay quyền đồng ý thu thập dữ liệu.

## 7. Ví dụ hoàn chỉnh: một phiên vườn nhỏ

**Hợp đồng đầu-cuối:** đầu vào là năm số dư và cap ở bảng 7.1, catalog tám thao tác cùng chuỗi 11 lệnh ở bảng 7.2. Sản phẩm bàn giao là chương trình JavaScript đầy đủ ở mục 8, kèm snapshot, sổ đối soát và receipt: tồn cuối phải là water = 8, seed = 3, crop = 1, compost = 0, ticket = 1; revision = 11, receiptCount = 13 sau hai từ chối. Chạy lại lệnh grow ở tick 3 phải trả quyết định cũ mà không tăng tài nguyên.

**Ngoại lệ cần nghiệm thu:** lần nhận seedKit thứ hai bị SOURCE_LIMIT; grow bốn mẻ bị MISSING_INPUT; nước mưa vượt chỗ chứa được ghi spill chứ không được cộng vào stock. Các nhánh ấy được giải thích ở 7.2 và kiểm tra trực tiếp trong chương trình, không cần kết nối engine hay hệ thống tiền thật.

### 7.1. Điều kiện đầu và danh mục

Mọi giá trị là số nguyên hư cấu. Phiếu trang trí không có giá trị ngoài game.

| Tài nguyên | Tồn đầu | Cap |
|---|---:|---:|
| water | 4 | 10 |
| seed | 2 | 8 |
| crop | 0 | 10 |
| compost | 0 | 4 |
| ticket | 0 | 6 |

| Loại thao tác | Mã | Đầu vào một mẻ | Đầu ra một mẻ | Quy tắc đặc biệt |
|---|---|---|---|---|
| Nguồn | rain | Không | Đề nghị 5 water | Nhận phần vừa kho; ghi spill; tối đa 30 mẻ trong phiên |
| Nguồn | seedKit | Không | 2 seed | Từ chối nếu không đủ chỗ; tối đa 1 mẻ được cam kết |
| Công thức | grow | 1 seed, 2 water | 3 crop | Tức thời trong mô hình |
| Công thức | compost | 2 crop | 1 compost | Không hẹn giờ sản xuất |
| Công thức | enrich | 1 compost, 1 water | 2 seed | Không tự kích hoạt |
| Công thức | exchange | 3 crop | 2 ticket | Không theo dõi kho hội chợ |
| Tiêu thụ | decorate | 3 ticket | Không có stock đầu ra | Chưa thực hiện quyền sở hữu vật trang trí |
| Tiêu thụ | donate | 1 crop | Không | Không tự tăng điểm nhiệm vụ |

Giới hạn 30 mẻ rain chỉ để làm rõ một nguồn hữu hạn theo phiên. Nó không được trình bày như thiết kế nhịp độ đã tối ưu. Chương trình cũng không giới hạn rain theo khoảng cách giữa hai tick; bộ điều phối có trách nhiệm chỉ phát sự kiện thời tiết thật.

### 7.2. Chuỗi cam kết dự kiến

Mỗi dòng dùng một ID mới, tick tăng từ 1 đến 11, expectedRevision bằng revision hiện hành:

| Tick | Lệnh | water | seed | crop | compost | ticket |
|---:|---|---:|---:|---:|---:|---:|
| 0 | Ban đầu | 4 | 2 | 0 | 0 | 0 |
| 1 | seedKit ×1 | 4 | 4 | 0 | 0 | 0 |
| 2 | rain ×1 | 9 | 4 | 0 | 0 | 0 |
| 3 | grow ×2 | 5 | 2 | 6 | 0 | 0 |
| 4 | exchange ×1 | 5 | 2 | 3 | 0 | 2 |
| 5 | compost ×1 | 5 | 2 | 1 | 1 | 2 |
| 6 | enrich ×1 | 4 | 4 | 1 | 0 | 2 |
| 7 | rain ×1 | 9 | 4 | 1 | 0 | 2 |
| 8 | rain ×1 | 10 | 4 | 1 | 0 | 2 |
| 9 | grow ×1 | 8 | 3 | 4 | 0 | 2 |
| 10 | exchange ×1 | 8 | 3 | 1 | 0 | 4 |
| 11 | decorate ×1 | 8 | 3 | 1 | 0 | 1 |

Tick 8 đề nghị năm nước nhưng chỉ nhận một, vì kho trước đó có chín. Bốn nước còn lại được ghi spill. Không có dòng trừ nước khỏi kho cho phần spill vì nó chưa từng vào kho.

Sau đó thử hai lệnh độc lập:

- seedKit lần nữa: SOURCE_LIMIT.
- grow bốn mẻ: MISSING_INPUT vì cần bốn hạt nhưng còn ba.

Cả hai không đổi số dư, tổng dòng đã cam kết hoặc revision. Chúng có receipt từ chối, nên tổng receipt là 13 còn journal chỉ có 11 dòng.

Gửi lại nguyên lệnh grow ở tick 3 phải trả receipt revision 3 và không trồng lại. “Nguyên lệnh” bao gồm expectedRevision cũ, tick cũ và số mẻ cũ. Thay đổi một trường mà giữ ID là xung đột, không phải retry.

### 7.3. Vì sao chọn các quy tắc này?

1. **Kho tách theo loại:** dễ chỉ ra thiếu gì và đối soát đơn vị, thay vì một “điểm tài nguyên” che mọi phụ thuộc.
2. **Mưa tràn nhưng túi hạt không tràn:** minh họa hai ngữ nghĩa có chủ ý; người đọc không mặc định mọi nguồn đều clamp.
3. **Công thức nguyên tử theo mẻ:** đầu vào không mất khi đầu ra bị chặn, và yêu cầu người chơi không tự bị đổi lượng.
4. **Receipt lưu cả từ chối:** retry là hỏi lại kết quả cũ, không phải thử lại trong trạng thái mới.
5. **Lịch sử có giới hạn nhưng không âm thầm xóa:** giữ đúng phạm vi idempotency và tạo một đường dừng cần xử lý, thay vì giả vờ bộ nhớ vô hạn.
6. **Không có callback ngoài trong commit:** tập trung minh họa một nơi sở hữu số dư; hiệu ứng trình bày chỉ đọc snapshot sau đó.

Không quy tắc nào ở trên thay thế xác thực sự kiện nguồn. Người có thể tự bịa ID rain mới vẫn có thể yêu cầu nguồn trong giới hạn còn lại. Lớp này là mô hình kinh tế nội bộ, không phải ranh giới chống gian lận hoặc dịch vụ cấp phát công khai.

## 8. Ví dụ chạy được: sổ tài nguyên có đối soát

### 8.1. Cách chạy và kết quả mong đợi

Sao chép toàn bộ khối JavaScript vào một tệp thử nghiệm do bạn tự tạo, chẳng hạn economy-demo.cjs, rồi chạy bằng Node.js có hỗ trợ private fields và Object.hasOwn. Chương trình không cần gói ngoài, không đọc mạng, không ghi tệp và không phát âm thanh hay hình ảnh.

Các số kiểm tra bên dưới là số assertion của bộ thử tổng hợp trong bài, không phải số người chơi, số cấu hình cân bằng tốt hay benchmark. Bộ thử có 24 chuỗi giả ngẫu nhiên cố định, mỗi chuỗi 180 lệnh, và so sánh quyết định với một oracle kế toán nhỏ tách biệt. Catalog được dùng chung như dữ kiện; oracle không phải một bộ quy tắc sản phẩm độc lập.

Đầu ra mong đợi:

```json
{
  "checks": 25990,
  "finalStock": {
    "water": 8,
    "seed": 3,
    "crop": 1,
    "compost": 0,
    "ticket": 1
  },
  "revision": 11,
  "receipts": 13,
  "offered": {
    "water": 15,
    "seed": 2,
    "crop": 0,
    "compost": 0,
    "ticket": 0
  },
  "spill": {
    "water": 4,
    "seed": 0,
    "crop": 0,
    "compost": 0,
    "ticket": 0
  }
}
```

### 8.2. Chương trình đầy đủ

```javascript
"use strict";

const R = ["water", "seed", "crop", "compost", "ticket"];
const LIMIT = 1_000_000_000;
const VERSION = "garden-econ-v1";
const SOURCE = {
  rain: { output: { water: 5 }, policy: "spill", maxBatches: 30 },
  seedKit: { output: { seed: 2 }, policy: "reject", maxBatches: 1 }
};
const RECIPE = {
  grow: { input: { seed: 1, water: 2 }, output: { crop: 3 } },
  compost: { input: { crop: 2 }, output: { compost: 1 } },
  enrich: { input: { compost: 1, water: 1 }, output: { seed: 2 } },
  exchange: { input: { crop: 3 }, output: { ticket: 2 } }
};
const SINK = {
  decorate: { ticket: 3 },
  donate: { crop: 1 }
};
const DEFAULT_CAP = { water: 10, seed: 8, crop: 10, compost: 4, ticket: 6 };
const DEFAULT_INITIAL = { water: 4, seed: 2, crop: 0, compost: 0, ticket: 0 };

function fail(message) { throw new Error(message); }
function plain(x) {
  return x !== null && typeof x === "object" &&
    Object.getPrototypeOf(x) === Object.prototype;
}
function integer(x, min, max, label) {
  if (!Number.isSafeInteger(x) || x < min || x > max) fail(label);
  return x;
}
function exact(x, names, label) {
  if (!plain(x)) fail(label);
  const got = Reflect.ownKeys(x).sort();
  const want = [...names].sort();
  if (JSON.stringify(got) !== JSON.stringify(want)) fail(label);
}
function copy(x) { return JSON.parse(JSON.stringify(x)); }
function freeze(x) {
  if (x && typeof x === "object") {
    for (const value of Object.values(x)) freeze(value);
    Object.freeze(x);
  }
  return x;
}
function zero() { return Object.fromEntries(R.map(r => [r, 0])); }
function same(a, b) { return JSON.stringify(a) === JSON.stringify(b); }
function vec(input, label, positive = false) {
  exact(input, R, label);
  return Object.fromEntries(R.map(r => [
    r, integer(input[r], positive ? 1 : 0, LIMIT, label)
  ]));
}
function add(a, b) {
  const n = a + b;
  return integer(n, 0, LIMIT, "ARITHMETIC_LIMIT");
}
function mul(a, b) {
  const n = a * b;
  return integer(n, 0, LIMIT, "ARITHMETIC_LIMIT");
}
function scaled(sparse, n) {
  const out = zero();
  for (const r of R) out[r] = mul(sparse[r] || 0, n);
  return out;
}
freeze(SOURCE); freeze(RECIPE); freeze(SINK);
freeze(DEFAULT_CAP); freeze(DEFAULT_INITIAL); freeze(R);

class GardenEconomy {
  #stock; #initial; #cap; #epoch; #revision = 0; #lastTick = 0;
  #totals = { credit: zero(), debit: zero(), offered: zero(), spill: zero() };
  #sourceUsed = { rain: 0, seedKit: 0 };
  #receipts = new Map(); #rows = []; #historyLimit;

  constructor({
    epoch = "garden-session-1",
    initial = DEFAULT_INITIAL,
    cap = DEFAULT_CAP,
    historyLimit = 256
  } = {}) {
    if (typeof epoch !== "string" || !/^[a-z0-9-]{1,48}$/.test(epoch))
      fail("BAD_EPOCH");
    this.#epoch = epoch;
    this.#cap = vec(cap, "BAD_CAP", true);
    this.#initial = vec(initial, "BAD_INITIAL");
    for (const r of R)
      if (this.#initial[r] > this.#cap[r]) fail("INITIAL_OVER_CAP");
    this.#stock = { ...this.#initial };
    this.#historyLimit = integer(historyLimit, 1, 4096, "BAD_HISTORY_LIMIT");
  }

  snapshot() {
    return freeze(copy({
      catalogVersion: VERSION, epoch: this.#epoch,
      revision: this.#revision, lastTick: this.#lastTick,
      initial: this.#initial, cap: this.#cap, stock: this.#stock,
      totals: this.#totals, sourceUsed: this.#sourceUsed,
      receiptCount: this.#receipts.size, journalCount: this.#rows.length
    }));
  }

  journal() { return freeze(copy(this.#rows)); }

  #normalize(raw) {
    exact(raw, ["catalogVersion", "epoch", "id", "tick",
      "expectedRevision", "kind", "ref", "batches"], "BAD_COMMAND_SHAPE");
    if (raw.catalogVersion !== VERSION) fail("WRONG_CATALOG");
    if (raw.epoch !== this.#epoch) fail("WRONG_EPOCH");
    if (typeof raw.id !== "string" || !/^[A-Za-z0-9_-]{1,48}$/.test(raw.id))
      fail("BAD_ID");
    integer(raw.tick, 0, LIMIT, "BAD_TICK");
    integer(raw.expectedRevision, 0, LIMIT, "BAD_REVISION");
    integer(raw.batches, 1, 100, "BAD_BATCHES");
    const table = raw.kind === "source" ? SOURCE :
      raw.kind === "recipe" ? RECIPE : raw.kind === "sink" ? SINK : null;
    if (!table || typeof raw.ref !== "string" ||
        !Object.hasOwn(table, raw.ref)) fail("BAD_ACTION");
    return Object.fromEntries([
      "catalogVersion", "epoch", "id", "tick", "expectedRevision",
      "kind", "ref", "batches"
    ].map(k => [k, raw[k]]));
  }

  apply(raw) {
    const c = this.#normalize(raw);
    const key = JSON.stringify(c);
    const previous = this.#receipts.get(c.id);
    // Exact retry is resolved before revision/time checks.
    if (previous) {
      if (previous.key !== key) fail("ID_CONFLICT");
      return freeze(copy(previous.result));
    }
    if (this.#receipts.size >= this.#historyLimit) fail("HISTORY_FULL");

    const reject = code => {
      const result = freeze({
        ok: false, code, id: c.id, revision: this.#revision
      });
      this.#receipts.set(c.id, { key, result });
      return freeze(copy(result));
    };
    if (c.expectedRevision !== this.#revision) return reject("STALE_REVISION");
    if (c.tick < this.#lastTick) return reject("TIME_BACKWARDS");

    const credit = zero(), debit = zero(), offered = zero(), spill = zero();
    let used = { ...this.#sourceUsed };
    let next, totals, revision;
    try {
      if (c.kind === "source") {
        const def = SOURCE[c.ref];
        const count = add(used[c.ref], c.batches);
        if (count > def.maxBatches) return reject("SOURCE_LIMIT");
        Object.assign(offered, scaled(def.output, c.batches));
        for (const r of R) {
          const room = this.#cap[r] - this.#stock[r];
          if (def.policy === "reject" && offered[r] > room)
            return reject("CAPACITY");
          credit[r] = Math.min(offered[r], room);
          spill[r] = offered[r] - credit[r];
        }
        used[c.ref] = count;
      } else if (c.kind === "recipe") {
        const def = RECIPE[c.ref];
        Object.assign(debit, scaled(def.input, c.batches));
        Object.assign(credit, scaled(def.output, c.batches));
      } else {
        Object.assign(debit, scaled(SINK[c.ref], c.batches));
      }

      // Outputs may not finance missing inputs in the same transaction.
      for (const r of R)
        if (this.#stock[r] < debit[r]) return reject("MISSING_INPUT");
      next = zero();
      for (const r of R) {
        next[r] = add(this.#stock[r] - debit[r], credit[r]);
        if (next[r] > this.#cap[r]) return reject("CAPACITY");
      }
      totals = copy(this.#totals);
      for (const name of Object.keys(totals))
        for (const r of R)
          totals[name][r] = add(totals[name][r],
            ({ credit, debit, offered, spill })[name][r]);
      revision = add(this.#revision, 1);
    } catch (error) {
      if (error.message !== "ARITHMETIC_LIMIT") throw error;
      return reject("ARITHMETIC_LIMIT");
    }

    // No external callback occurs between staging and publication.
    const row = freeze(copy({
      revision, id: c.id, tick: c.tick, kind: c.kind, ref: c.ref,
      batches: c.batches, credit, debit, offered, spill, after: next
    }));
    const result = freeze({
      ok: true, code: "COMMITTED", id: c.id, revision
    });
    // Atomic only within this synchronous in-memory model.
    this.#stock = next; this.#totals = totals; this.#sourceUsed = used;
    this.#revision = revision; this.#lastTick = c.tick;
    this.#rows.push(row);
    this.#receipts.set(c.id, { key, result });
    return freeze(copy(result));
  }

  audit() {
    const stock = { ...this.#initial }, seen = new Set();
    const totals = { credit: zero(), debit: zero(), offered: zero(), spill: zero() };
    const used = { rain: 0, seedKit: 0 };
    let tick = 0;
    for (let i = 0; i < this.#rows.length; i++) {
      const row = this.#rows[i];
      if (row.revision !== i + 1 || seen.has(row.id) || row.tick < tick)
        fail("BAD_JOURNAL_ORDER");
      seen.add(row.id); tick = row.tick;
      if (row.kind === "source") used[row.ref] += row.batches;
      for (const r of R) {
        if (stock[r] < row.debit[r]) fail("DEBIT_BEFORE_CREDIT");
        stock[r] = add(stock[r] - row.debit[r], row.credit[r]);
        if (stock[r] > this.#cap[r]) fail("AUDIT_CAP");
        if (row.kind === "source" &&
            row.offered[r] !== row.credit[r] + row.spill[r])
          fail("UNEXPLAINED_SOURCE");
        for (const name of Object.keys(totals))
          totals[name][r] = add(totals[name][r], row[name][r]);
      }
      if (!same(stock, row.after)) fail("AFTER_MISMATCH");
    }
    if (!same(stock, this.#stock) || !same(totals, this.#totals) ||
        !same(used, this.#sourceUsed) || this.#revision !== this.#rows.length ||
        this.#lastTick !== tick) fail("AUDIT_MISMATCH");
    return true;
  }
}

let checks = 0;
function check(condition, label) {
  checks++;
  if (!condition) fail("CHECK: " + label);
}
function throws(fn, message) {
  let got = "";
  try { fn(); } catch (e) { got = e.message; }
  check(got === message, message + " got " + got);
}
function command(e, id, tick, kind, ref, batches = 1) {
  const s = e.snapshot();
  return { catalogVersion: VERSION, epoch: s.epoch, id, tick,
    expectedRevision: s.revision, kind, ref, batches };
}

const demo = new GardenEconomy();
const plan = [
  ["source", "seedKit", 1], ["source", "rain", 1],
  ["recipe", "grow", 2], ["recipe", "exchange", 1],
  ["recipe", "compost", 1], ["recipe", "enrich", 1],
  ["source", "rain", 1], ["source", "rain", 1],
  ["recipe", "grow", 1], ["recipe", "exchange", 1],
  ["sink", "decorate", 1]
];
let retry;
for (let i = 0; i < plan.length; i++) {
  const [kind, ref, n] = plan[i];
  const c = command(demo, "e" + (i + 1), i + 1, kind, ref, n);
  if (i === 2) retry = copy(c);
  check(demo.apply(c).ok, "demo commit " + i);
  check(demo.audit(), "demo reconcile " + i);
}
const beforeRetry = JSON.stringify(demo.snapshot());
const retryResult = demo.apply(retry);
check(retryResult.revision === 3, "original receipt");
check(JSON.stringify(demo.snapshot()) === beforeRetry, "no second growth");
const limit = demo.apply(command(demo, "e12", 12, "source", "seedKit"));
check(limit.code === "SOURCE_LIMIT", "finite seed source");
const missing = demo.apply(command(demo, "e13", 13, "recipe", "grow", 4));
check(missing.code === "MISSING_INPUT", "pre-stock check");
check(same(demo.snapshot().stock,
  { water: 8, seed: 3, crop: 1, compost: 0, ticket: 1 }), "final stock");
check(demo.snapshot().totals.spill.water === 4, "explicit spilled water");
check(demo.snapshot().revision === 11, "rejected not commit");
check(demo.snapshot().receiptCount === 13, "rejected receipt retained");
check(demo.audit(), "demo audit");

// Independent simple oracle: no receipts, journal or total accumulation.
function oracle(stock, used, kind, ref, n, cap) {
  const after = { ...stock }, nextUsed = { ...used };
  if (kind === "source") {
    const def = SOURCE[ref];
    if (used[ref] + n > def.maxBatches) return { code: "SOURCE_LIMIT" };
    for (const r of R) {
      const amount = (def.output[r] || 0) * n;
      if (def.policy === "reject" && after[r] + amount > cap[r])
        return { code: "CAPACITY" };
      after[r] = Math.min(cap[r], after[r] + amount);
    }
    nextUsed[ref] += n;
  } else {
    const input = kind === "recipe" ? RECIPE[ref].input : SINK[ref];
    const output = kind === "recipe" ? RECIPE[ref].output : {};
    for (const r of R)
      if (stock[r] < (input[r] || 0) * n) return { code: "MISSING_INPUT" };
    for (const r of R) {
      after[r] = stock[r] - (input[r] || 0) * n + (output[r] || 0) * n;
      if (after[r] > cap[r]) return { code: "CAPACITY" };
    }
  }
  return { code: "COMMITTED", after, used: nextUsed };
}
const actions = [
  ["source", "rain"], ["source", "seedKit"],
  ["recipe", "grow"], ["recipe", "compost"],
  ["recipe", "enrich"], ["recipe", "exchange"],
  ["sink", "decorate"], ["sink", "donate"]
];
for (let seed = 1; seed <= 24; seed++) {
  const e = new GardenEconomy({ epoch: "test-" + seed });
  let x = seed, stock = { ...DEFAULT_INITIAL }, used = { rain: 0, seedKit: 0 };
  const nextInt = () => { x = (Math.imul(x, 1664525) + 1013904223) >>> 0; return x; };
  for (let i = 1; i <= 180; i++) {
    const [kind, ref] = actions[(nextInt() >>> 16) % actions.length];
    const n = 1 + (nextInt() >>> 16) % 3;
    const c = command(e, "t" + i, i, kind, ref, n);
    const expect = oracle(stock, used, kind, ref, n, DEFAULT_CAP);
    const got = e.apply(c);
    check(got.code === expect.code, "oracle decision");
    if (got.ok) { stock = expect.after; used = expect.used; }
    check(same(e.snapshot().stock, stock), "oracle stock");
    check(same(e.snapshot().sourceUsed, used), "oracle source quota");
    check(e.audit(), "prefix accounting");
    const before = JSON.stringify(e.snapshot());
    check(same(e.apply(copy(c)), got), "exact replay receipt");
    check(JSON.stringify(e.snapshot()) === before, "replay no mutation");
  }
}

const tight = new GardenEconomy({ initial: { ...DEFAULT_INITIAL, crop: 10 } });
const tightBefore = tight.snapshot();
check(tight.apply(command(tight, "full", 1, "recipe", "grow")).code ===
  "CAPACITY", "all-or-nothing output cap");
check(same(tight.snapshot().stock, tightBefore.stock), "cap did not consume seed");
check(same(tight.snapshot().totals, tightBefore.totals), "no failed flow");

const rejected = new GardenEconomy({ initial: zero() });
const once = command(rejected, "failed", 1, "recipe", "grow");
check(rejected.apply(once).code === "MISSING_INPUT", "sticky failure");
check(rejected.apply(command(rejected, "seeds", 2, "source", "seedKit")).ok,
  "supply arrived");
check(rejected.apply(command(rejected, "water", 3, "source", "rain")).ok,
  "water arrived");
const stickyBefore = JSON.stringify(rejected.snapshot());
check(rejected.apply(once).code === "MISSING_INPUT", "replay not reevaluation");
check(JSON.stringify(rejected.snapshot()) === stickyBefore, "sticky unchanged");
check(rejected.apply(command(rejected, "fresh", 4, "recipe", "grow")).ok,
  "fresh attempt succeeds");

const guard = new GardenEconomy();
const good = command(guard, "a", 4, "source", "rain");
check(guard.apply(good).ok, "guard base");
const beforeConflict = JSON.stringify(guard.snapshot());
throws(() => guard.apply({ ...good, batches: 2 }), "ID_CONFLICT");
check(JSON.stringify(guard.snapshot()) === beforeConflict, "conflict no mutation");
check(guard.apply(command(guard, "old-time", 3, "sink", "donate")).code ===
  "TIME_BACKWARDS", "time order");
const stale = command(guard, "stale", 5, "source", "rain");
stale.expectedRevision = 0;
check(guard.apply(stale).code === "STALE_REVISION", "revision guard");
for (const bad of [0, -1, 1.5, NaN, Infinity, "2", 101]) {
  const c = command(guard, "bad", 5, "source", "rain");
  c.batches = bad;
  const before = JSON.stringify(guard.snapshot());
  throws(() => guard.apply(c), "BAD_BATCHES");
  check(JSON.stringify(guard.snapshot()) === before, "malformed unchanged");
}
throws(() => guard.apply({ ...good, extra: 1 }), "BAD_COMMAND_SHAPE");
throws(() => guard.apply({ ...good, epoch: "old" }), "WRONG_EPOCH");
throws(() => guard.apply({ ...good, catalogVersion: "old" }), "WRONG_CATALOG");

const bounded = new GardenEconomy({ historyLimit: 1 });
const first = command(bounded, "only", 1, "source", "rain");
const original = bounded.apply(first);
check(same(bounded.apply(first), original), "retry at history limit");
throws(() => bounded.apply(command(bounded, "second", 2, "source", "rain")),
  "HISTORY_FULL");
check(bounded.snapshot().revision === 1, "no silent eviction");

const isolated = demo.snapshot();
let mutationRejected = false;
try { isolated.stock.water = 0; } catch (error) {
  mutationRejected = error instanceof TypeError;
}
check(mutationRejected, "frozen snapshot rejects mutation");
check(demo.snapshot().stock.water === 8, "snapshot isolated");

// Configured stocks may reach the explicit integer-domain boundary.
const large = new GardenEconomy({
  initial: { water: 0, seed: 0, crop: 0, compost: 0, ticket: LIMIT },
  cap: { water: LIMIT, seed: LIMIT, crop: LIMIT, compost: LIMIT, ticket: LIMIT }
});
check(large.audit(), "large integer boundary");
throws(() => new GardenEconomy({ initial: { ...DEFAULT_INITIAL, crop: 1.2 } }),
  "BAD_INITIAL");
throws(() => new GardenEconomy({ cap: { ...DEFAULT_CAP, crop: 0 } }), "BAD_CAP");

console.log(JSON.stringify({
  checks,
  finalStock: demo.snapshot().stock,
  revision: demo.snapshot().revision,
  receipts: demo.snapshot().receiptCount,
  offered: demo.snapshot().totals.offered,
  spill: demo.snapshot().totals.spill
}, null, 2));

```

## 9. Đọc chương trình như một hợp đồng kinh tế

### 9.1. Bốn sổ tổng không có cùng ý nghĩa

Chạy demo rồi xem snapshot.totals:

| Tài nguyên | Tồn đầu | credit | debit | Tồn cuối |
|---|---:|---:|---:|---:|
| water | 4 | 11 | 7 | 8 |
| seed | 2 | 4 | 3 | 3 |
| crop | 0 | 9 | 8 | 1 |
| compost | 0 | 1 | 1 | 0 |
| ticket | 0 | 4 | 3 | 1 |

Ví dụ, seed có credit 4: hai từ seedKit và hai từ enrich. Nếu chỉ nhìn nguồn bên ngoài, bạn sẽ thấy hai và không đối soát được tồn cuối. crop có debit 8: sáu để đổi phiếu và hai để ủ. Không được gọi toàn bộ debit crop là “người chơi tặng nông sản”.

offered.water bằng 15 chỉ đếm nguồn rain; credit.water bằng 11 là lượng nguồn thực nhận vì danh mục không có công thức tạo nước. Hai đại lượng tình cờ có quan hệ đơn giản ở tài nguyên này. Với seed, credit còn có đầu ra công thức, nên không thể lấy offered.seed trừ spill.seed rồi gọi đó là toàn bộ credit.seed.

Muốn phân tích theo nguồn hoặc công thức cụ thể, dùng kind và ref trong từng dòng journal. Không suy loại dòng từ dấu của thay đổi số dư.

### 9.2. Ledger không tự chứng minh tính đúng của chính sách

audit tái dựng số dư từ tồn đầu và các dòng đã cam kết, rồi so sánh với trạng thái hiện hành. Nó bắt được sự lệch giữa tồn, tổng và dòng sổ trong mô hình này.

Nhưng audit không chứng minh:

- rain thực sự đã xảy ra trong thế giới game.
- Người chơi đứng đúng chỗ để dùng công thức.
- Sản lượng ba crop là hợp lý.
- Một event ID do tác nhân hợp lệ tạo.
- Dữ liệu lưu được bảo vệ trước sửa đổi.
- Vườn còn đường hoàn thành mục tiêu.
- Người chơi hiểu chi phí.

Một hệ thống có thể ghi rất chính xác một quy tắc thiết kế sai. Bởi vậy có hai nhóm kiểm tra: tính nhất quán kế toán và tính phù hợp của luật. Chúng hỗ trợ nhau nhưng không thay thế nhau.

### 9.3. Từ chối có thể đổi receipt nhưng không đổi tài nguyên

Câu “thất bại không thay đổi trạng thái” dễ gây hiểu sai. Trong bài:

- Lệnh sai hình dạng, sai epoch, ID xung đột hoặc HISTORY_FULL ném lỗi và không thêm receipt.
- Lệnh hợp lệ nhưng thất bại nghiệp vụ có receipt từ chối.
- Receipt thất bại không tăng revision mô hình, không cập nhật lastTick và không thêm journal.
- Một retry nguyên vẹn nhận lại receipt cũ, kể cả khi trạng thái nay đã có đủ tài nguyên.

Vì vậy kiểm thử từ chối nên so sánh riêng stock, totals, sourceUsed, revision và journal. Không yêu cầu receiptCount đứng yên với một thất bại nghiệp vụ mới.

Ví dụ, grow từ kho rỗng thất bại. Sau khi nhận hạt và nước, retry đúng ID cũ vẫn thất bại theo kết quả cũ. Muốn có một **ý định mới**, đọc trạng thái mới và cấp ID mới. Đây là ranh giới giữa hỏi lại điều đã quyết định và đề nghị quyết định lại.

### 9.4. ID không chỉ là chuỗi ngẫu nhiên

Một ID giao dịch dùng lại phải có cùng nội dung. Chương trình chuẩn hóa thứ tự field rồi so sánh toàn bộ lệnh, bao gồm version, epoch, tick, revision, loại, mã và số mẻ.

Hai trường hợp:

- Cùng ID, cùng payload: trả receipt cũ.
- Cùng ID, payload khác: ID_CONFLICT, không dùng “payload mới nhất”.

Thứ tự field JSON không làm thay đổi retry vì lệnh được chuẩn hóa. Tuy vậy đây chỉ là encoding cố định cho một schema nhỏ do bài kiểm soát, không phải hàm canonicalization JSON tổng quát.

Nếu một thao tác gồm nhiều phần ở nhiều hệ thống, cần định danh sự kiện nghiệp vụ gốc và các bước liên quan. Chỉ đổi ID mỗi lần người dùng mở lại màn hình sẽ làm mất ý nghĩa deduplication.

### 9.5. Giới hạn lịch sử là một phần giao thức

receipt có thể tăng cả khi số dư không đổi. Dùng một Map không giới hạn cho phiên dài là một quyết định bộ nhớ, không phải chi tiết vô hại.

Ví dụ giới hạn 256 receipt:

- Retry của ID đã có vẫn được trả khi Map đầy.
- ID mới bị HISTORY_FULL.
- Không tự xóa receipt cũ.
- Không tự đổi epoch rồi nhận lại mọi nguồn một lần.

Một sản phẩm có thể chuyển sang checkpoint phiên, lưu receipt bền theo cửa sổ, hoặc đóng hẳn lượt chơi. Nhưng khi thay epoch phải có hợp đồng chuyển số dư, sourceUsed và từ chối thông điệp epoch cũ. Lớp học tập không có chức năng nhập lại toàn bộ phiên, nên tạo một instance mới với tồn mặc định không phải cách “dọn lịch sử” an toàn.

Với cửa sổ dedup có thời hạn, phải công bố sau cửa sổ cái gì còn được bảo đảm. Không nên nói “exactly once mãi mãi” nếu receipt chỉ nhớ 200 sự kiện gần nhất.

### 9.6. Tick và revision phục vụ hai câu hỏi khác nhau

revision hỏi: “Lệnh dựa trên phiên bản số dư nào?”

tick hỏi: “Cam kết này có đi ngược trật tự thời gian mô hình không?”

Hai lệnh có thể cùng tick nếu được xử lý tuần tự với revision đúng. Ví dụ một bộ điều phối có thứ tự nguồn trước, công thức sau trong cùng lượt. Tuy nhiên, đổi thứ tự hai lệnh có thể đổi kết quả khi nguồn hoặc cap liên quan, nên thứ tự phải được xác định từ luật, không phụ thuộc thứ tự callback tình cờ.

lastTick trong bài chỉ là tick của **cam kết thành công cuối cùng**. Receipt từ chối ở tick 13 không biến journal thành một dòng lịch sử tất cả đầu vào đến tick 13. Nếu cần nhật ký tiếp nhận mọi lệnh theo đồng hồ, thêm lớp đó riêng và ghi rõ clock domain.

Tương tự, expectedRevision là cơ chế từ chối ý định cũ trong bộ điều phối một luồng. Nó không phải compare-and-swap nhiều tiến trình hoặc khóa cơ sở dữ liệu.

### 9.7. Số nguyên có giới hạn rõ

Mỗi số lượng, cap, tổng tích lũy và tick thuộc miền số nguyên an toàn và còn bị chặn trong miền của bài, tối đa một tỷ. Cap trong constructor phải ít nhất là 1; tắt hẳn một loại tài nguyên bằng cap 0 không được hỗ trợ trong schema demo. Việc kiểm tra số nguyên an toàn theo ECMAScript ngăn coi mọi Number là bộ đếm chính xác vô hạn. [ECMAScript: Number.isSafeInteger](https://tc39.es/ecma262/multipage/numbers-and-dates.html#sec-number.issafeinteger)

Phép nhân theo batches và phép cộng tổng đều được kiểm tra trước công bố. Không ép chuỗi "3" thành số 3; không làm tròn 1,7 mẻ; không biến Infinity thành cap.

Trong catalog nhỏ và cửa sổ lịch sử của demo, nhiều nhánh giới hạn số học khó chạm tới từ tồn mặc định. Chúng vẫn là ràng buộc triển khai, không phải bằng chứng đã kiểm thử mọi mở rộng catalog tương lai. Nếu tăng mức trần hoặc thêm đầu ra lớn, phải thêm ca sát biên và tính lại miền trung gian.

Object.freeze của JavaScript chỉ có hiệu lực trên đối tượng được gọi; nó không tự đóng băng mọi lớp con. Hàm freeze trong ví dụ đi đệ quy trên các cây dữ liệu thuần mà lớp tự tạo. Không dùng nó như bộ xử lý tùy ý cho object có vòng, getter, Proxy hoặc kiểu engine. [ECMAScript: Object.freeze](https://tc39.es/ecma262/multipage/fundamental-objects.html#sec-object.freeze)

## 10. Dùng mô hình để ra quyết định cân bằng

Nghiên cứu Machinations của Joris Dormans minh họa cách mô phỏng cấu trúc dòng tài nguyên để khảo sát cơ chế trước khi hoàn thiện trò chơi. Lợi ích chính ở đây là làm giả định và vòng phản hồi có thể quan sát. Nó không biến dữ liệu mô phỏng thành dữ liệu người chơi thật. [Dormans: Simulating Mechanics to Study Emergence in Games](https://cdn.aaai.org/ojs/12477/12477-52-16005-1-2-20201228.pdf)

### 10.1. Bắt đầu từ một câu hỏi đủ hẹp

Ví dụ tốt:

> Trong một cửa sổ thiết kế hai phút, người chơi muốn giữ vòng hạt mà vẫn đưa ròng 12 crop ra ngoài vòng. Với các công thức đã cho, tối thiểu cần bao nhiêu nước theo cân bằng trung bình, trước khi xét lịch hành động?

Ví dụ quá mơ hồ:

> Kinh tế có vui không?

Câu đầu có thể giải bằng hệ phương trình rồi thử một lịch rời rạc. Câu sau cần nhiều loại bằng chứng hơn: lựa chọn có ý nghĩa, khả năng hiểu luật, nhịp độ, mục tiêu và phương án điều khiển.

Ngay cả câu đầu cũng chưa trả lời được liệu lịch vừa giải có chạy được trong kho cap nhỏ, có đủ hạt để khởi động, hay người chơi có đủ thời gian thao tác. Giữ các câu hỏi thành từng tầng.

### 10.2. Các đại lượng nên xuất khi so sánh hai cấu hình

Trong mô hình:

| Nhóm | Ví dụ đại lượng | Cách diễn giải đúng |
|---|---|---|
| Tồn kho | Min, max, tồn cuối theo loại | Không tự biểu thị lợi ích |
| Dòng đã cam kết | Tổng credit/debit theo kind/ref | Không gồm ý định bị từ chối |
| Nguồn bị lãng phí | offered và spill | Chỉ có nghĩa với chính sách nguồn đã ghi |
| Giao dịch bị chặn | Thiếu input, đầy output, hết quota | Cần phân biệt retry với ý định mới |
| Tiến triển mục tiêu | Số phiếu đã tiêu cho mục tiêu | Khác số phiếu đang giữ |
| Khả năng hồi phục | Có hành động khả thi khi nguồn một lần đã hết | Phụ thuộc toàn bộ trạng thái |
| Chi phí thực hiện | Số bước hoặc số lệnh của lịch | Không phải thời gian CPU hoặc thời gian người dùng |

Trong bản build có người dùng thử, có thể quan sát thêm người chơi hiểu chi phí hay không, họ thấy mình bị buộc đi một vòng vô nghĩa không, và cách trình bày có làm họ bỏ lỡ lựa chọn. Thu thập cần phù hợp phạm vi được đồng ý; bài không yêu cầu thu dữ liệu cá nhân.

### 10.3. So sánh chính sách, không trộn cấu hình

Giả sử muốn thử tăng cap nước từ 10 lên 15:

1. Giữ nguyên tồn đầu, nguồn, công thức và thứ tự lệnh.
2. Chỉ đổi cap.
3. Chạy lại cùng lịch và xuất cả số dư lẫn spill.
4. Xem việc giảm spill có đổi khả năng thực hiện hành động hay không.
5. Sau đó mới thử chính sách hành động khác, và ghi rõ đã đổi người điều khiển mô phỏng.

Nếu vừa tăng cap, vừa tăng rain, vừa cho tác nhân tự ưu tiên trang trí, không thể quy kết thay đổi crop cho riêng cap.

Một fixture cố định hữu ích để phát hiện regression. Nó chưa đại diện cho mọi cách chơi. Tác nhân “luôn trồng tối đa” và tác nhân “giữ lại hai hạt” trả lời những câu hỏi khác nhau. Đặt tên chiến lược và kiểm tra biên, không giấu nó trong vòng lặp.

### 10.4. Trung bình có thể che tình trạng cạn giữa chừng

Tồn đầu và tồn cuối cùng bằng hai hạt không có nghĩa không hề thiếu hạt. Tương tự, trung bình số dư nước 5 không cho biết có bao nhiêu thời điểm người chơi muốn tưới nhưng không đủ nước.

Cần xem chuỗi hoặc các cửa sổ phù hợp. Trong mô hình có thể lưu min của các tiền tố thành công và mã từ chối. Trong bản build cần biết một lần thiếu có phải lựa chọn chiến lược tự nguyện hay rào cản bất ngờ. Không suy cảm nhận từ số dư.

### 10.5. Hồi quy nên giữ cả ca xấu có chủ đích

Danh sách tối thiểu:

- Không đủ đầu vào, đầu ra còn trống.
- Đủ đầu vào nhưng một đầu ra vượt cap.
- Nguồn tràn toàn bộ.
- Nguồn một lần đã hết.
- Công thức nhiều mẻ có thể bị từ chối dù một mẻ riêng lẻ có thể chạy.
- Retry của thành công.
- Retry của thất bại sau khi điều kiện đã thay đổi.
- Cùng ID nhưng payload khác.
- Receipt đầy, bao gồm retry khi đã đầy.
- Snapshot bên ngoài không sửa được số dư thật.
- Đổi catalog hoặc epoch không được âm thầm tái sử dụng lệnh cũ.

Bộ thử tổng hợp của bài kiểm tra các lớp tính chất này ở phạm vi đã khai báo. Không có phép chạy engine, đo tốc độ khung hình, chơi thử người thật hoặc đo độ hấp dẫn.

## 11. Nối mô hình vào engine mà không làm lệch sổ

### 11.1. Catalog là dữ liệu thiết kế; số dư là trạng thái phiên

Với Godot, có thể đặt thông số công thức trong Resource tùy chỉnh và giữ số dư của từng phiên ở một đối tượng runtime riêng. Tài liệu Godot mô tả Resources là nơi chứa dữ liệu và cũng lưu ý tài nguyên đã tải có thể được chia sẻ. Vì vậy, không nên dùng chính asset catalog dùng chung làm ví tiền thay đổi cho mọi người chơi. [Godot 4.5: Resources](https://docs.godotengine.org/en/4.5/tutorials/scripting/resources.html)

Tương ứng với engine khác, nguyên tắc vẫn là:

- Dữ liệu định nghĩa có ID và phiên bản.
- Trạng thái instance thuộc đúng phiên hoặc hồ sơ.
- Tham chiếu runtime không lọt vào DTO kế toán.
- Khi catalog đổi, không áp công thức mới cho một công việc cũ mà không có quy tắc tương thích.

Bài chưa cài loader catalog ngoài. SOURCE, RECIPE và SINK là dữ liệu cố định, đã biết trong code. Nếu nhập từ công cụ thiết kế, cần một bước biên dịch/validation riêng trước khi công bố catalog cho phiên.

### 11.2. Ai được phát lệnh source?

Không gắn trực tiếp nút “nhặt” vào một lệnh grant do UI tùy chọn. Cần một chủ sở hữu xác nhận việc nhặt còn hợp lệ, vật thể chưa được nhận và event ID gắn với lần nhận đã cam kết.

Trong mô hình:

- Bộ điều phối thời tiết phát rain.
- Bộ điều phối bắt đầu phiên phát seedKit.
- Giao diện đề nghị recipe hoặc sink.
- Mô hình trả receipt và snapshot.
- Renderer chỉ trình bày kết quả.

Đây là sơ đồ trách nhiệm, không phải triển khai xác thực. Đừng dùng tên “trusted event” để bỏ qua việc kiểm tra thẩm quyền trong bản nhiều người chơi.

### 11.3. Công việc mất thời gian cần thêm trạng thái, không thêm setTimeout tùy tiện

Nếu grow mất 30 giây mô phỏng, phải trả lời:

- Trừ đầu vào lúc bắt đầu hay lúc hoàn tất?
- Đầu ra có được giữ chỗ trong kho không?
- Khi hủy thì trả gì?
- Nếu cap đổi trong lúc chờ thì xử lý ra sao?
- Nếu scene bị đóng, công việc còn tồn tại không?
- ID công việc và thế hệ scene nào được phép hoàn tất?
- Lưu lại ở trạng thái nào?

Có hai chiến lược phổ biến cần chọn rõ:

**Giữ đầu vào và chỗ đầu ra:** tránh hoàn tất rồi không chứa được, nhưng chỗ trống hiển thị phải tách phần đã đặt trước.

**Không giữ chỗ đầu ra:** công việc có thể hoàn tất vào kho trung gian, hoặc chờ người chơi thu; phải có kho trung gian và quy tắc mất/hủy cụ thể.

Cả hai đều mở rộng không gian trạng thái. Lớp trong bài không có hàng đợi công việc hay reservation, nên không được giả định chỉ cần bọc apply bằng timer là đủ.

### 11.4. Tồn kho vật phẩm có hình dạng hoặc trọng lượng là ràng buộc khác

Per-resource cap không mô phỏng:

- Chỗ xếp hình trong túi.
- Tổng trọng lượng.
- Stack theo instance có chất lượng khác nhau.
- Vật phẩm đã trang bị.
- Hạn dùng.
- Kho khác vùng hoặc không thể chuyển ngay.

Nếu sản phẩm có các yếu tố ấy, giao dịch phải kiểm tra tất cả ràng buộc liên quan trong cùng bản nháp trước commit. Không để lớp kinh tế bảo “đã nhận”, rồi lớp túi đồ bảo “không có chỗ” mà không có một trạng thái nhận chờ rõ.

### 11.5. Lưu và tải không chỉ lưu stock

Để tiếp tục đúng ngữ nghĩa của mô hình, tối thiểu phải cân nhắc:

- Version catalog và epoch.
- Số dư.
- Giới hạn nguồn đã dùng.
- Revision hoặc định danh snapshot.
- Receipt hoặc chính sách hết hạn retry.
- Trạng thái công việc đang chờ nếu có.
- Ràng buộc mục tiêu và quyền sở hữu liên quan.

Chỉ lưu stock rồi tạo lại seedKit chưa dùng làm nguồn một lần biến thành nguồn lặp sau mỗi lần tải. Ngược lại, lưu quota đã dùng nhưng quên phần thưởng đã nhận có thể làm người chơi mất đường hồi phục.

Chương trình không có import/save. snapshot phục vụ kiểm tra và trình bày, không tự được tuyên bố là định dạng lưu bền đầy đủ.

### 11.6. Thông báo hậu cam kết có thể thất bại mà giao dịch vẫn thành công

Nếu tiếng thông báo không phát hoặc HUD chưa dựng, giao dịch không nên bị thực hiện lần nữa để “sửa UI”. Mở lại HUD phải đọc snapshot hiện hành. Toast có thể được dedup theo event ID; số dư không cộng từ toast.

Nếu cần tác vụ ngoài mô hình như cấp một vật thể đã xác nhận, dùng một cơ chế giao nhận có trạng thái và khả năng đối chiếu riêng. Receipt chỉ nói điều gì đã quyết định; nó không bảo đảm mọi observer đã nhìn thấy.

## Lỗi thường gặp và cách sửa

| Biểu hiện | Nguyên nhân cần kiểm tra | Cách sửa có thể kiểm chứng |
|---|---|---|
| Kho đứng ở cap nhưng phần thưởng “biến mất” | Chỉ vẽ stock, không ghi offered/spill | Ghi riêng lượng thực nhận và phần tràn; thử nguồn ở cap−1 |
| Đổi nhiều mẻ làm mất nguyên liệu khi đầy | Trừ trước rồi mới xét output | Dựng bản nháp; ca cap output phải giữ nguyên mọi input |
| Hạt tăng nhưng người chơi vẫn không tiến triển | Nước hoặc một quyền mở là nút thắt | Vẽ đầy đủ input và mục tiêu; kiểm tra trạng thái sau khi nguồn một lần đã hết |
| Tải lại game nhận lại túi đầu phiên | Chỉ lưu số dư, quên quota/epoch | Xác định scope nguồn và khôi phục quota nhất quán |
| Retry tạo thêm crop | Chỉ kiểm tra đủ input, không nhớ quyết định cũ | Lưu receipt có payload chuẩn hóa; thử lại sau khi revision đã tăng |
| Lệnh từng thất bại nay lại thành công với cùng ID | Retry bị hiểu thành ý định mới | Giữ receipt thất bại; cấp ID mới cho lần đề nghị mới |
| Mất dữ liệu khi lịch sử đầy | Tự xóa receipt rồi vẫn hứa chống lặp vô hạn | Chặn ID mới hoặc thiết kế chuyển epoch có checkpoint đầy đủ |
| Tổng “giá trị” lệch khi cộng mọi vật phẩm | Cộng lẫn nước, hạt và phiếu | Đối soát vector từng đơn vị; mô hình giá trị riêng phải có giả định |
| Đầu ra tự tài trợ đầu vào | Chỉ xét delta ròng | Kiểm tra đủ input trên tồn trước giao dịch |
| Hai nút dùng cùng một số dư cũ | Không có kiểm tra phiên bản ý định | Từ chối revision cũ; UI đọc lại rồi đề nghị mới |
| Toast nói thành công nhưng model không đổi | Hiệu ứng phát trước commit | Phát hiệu ứng từ sự thật đã xác nhận, số dư đọc từ snapshot |
| Một người chơi đổi số dư của người khác | Asset định nghĩa dùng chung bị sửa runtime | Tách catalog và instance; thử hai phiên độc lập |
| Mô phỏng kết luận “cân bằng” quá nhanh | Chỉ chạy một lịch hoặc chỉ so trung bình | Giữ nhiều lịch có tên, ca biên, kiểm tra định tính trong build |
| Bảo đảm vượt phạm vi | Ledger được coi là chống gian lận hoặc lưu bền | Ghi rõ nguồn thẩm quyền, persistence và giới hạn chưa triển khai |
| Công việc chờ xong không còn chỗ nhận | Không có reservation/kho trung gian | Chọn mô hình chờ rõ; kiểm tra cap đổi/hủy/đóng scene |
| Thêm nguồn mới gây tăng phiếu ngoài dự kiến | Chỉ chỉnh một con số, bỏ nhánh chuyển đổi | Cộng lại vector các vòng và chạy bộ hồi quy từ tồn đầu giống nhau |

Không phải mọi lần thiếu tài nguyên đều là lỗi. Thiết kế có thể chủ ý tạo khan hiếm. Lỗi là luật và dữ liệu không khớp, người chơi không có quyết định được giải thích, hoặc bằng chứng không đủ mà kết luận đã chắc.

## Bài thực hành

Mỗi bài dưới đây độc lập. Không mang số dư cuối của bài trước sang bài sau nếu đề không nói. Hãy ghi cả phép tính, giả định ranh giới và điều kiện từ chối, không chỉ đáp số.

### Bài 1. Đối soát phiên mẫu

Bắt đầu một phiên độc lập với stock (water, seed, crop, compost, ticket) = (4,2,0,0,0), cap = (10,8,10,4,6). Lần lượt thực hiện seedKit ×1, rain ×1, grow ×2, exchange ×1, compost ×1, enrich ×1, rain ×1, rain ×1, grow ×1, exchange ×1, decorate ×1 ở tick 1–11, mỗi lệnh có ID mới và expectedRevision hiện hành. Sau đó đề nghị seedKit ×1 ở tick 12 và grow ×4 ở tick 13 bằng hai ID mới; các quota và công thức như bảng 7.1. Mỗi grow tạo ba crop, compost tiêu hai crop, enrich tạo hai seed, exchange tiêu ba crop tạo hai ticket, decorate tiêu ba ticket.

Yêu cầu:

1. Tính credit và debit cho từng tài nguyên.
2. Tính tồn cuối.
3. Tính offered và spill của water.
4. Cho biết vì sao offered.seed không bằng credit.seed.
5. Nêu số revision, journal và receipt sau hai lệnh thất bại mô tả ở mục 7, trước mọi lệnh mới khác.

### Bài 2. Từ chối nguyên tử tại cap đầu ra

Một phiên mới có stock:

- water = 4, seed = 2, crop = 9, compost = 0, ticket = 0.
- Cap như mặc định.
- Quota còn đủ, history còn trống, tick/revision hợp lệ.

Gửi grow ×1. Sau đó, trong **một trường hợp độc lập bắt đầu lại từ cùng stock**, gửi grow ×2.

Yêu cầu: tính đủ đầu vào, tồn dự kiến nếu cộng đầu ra, mã kết quả, stock thật và số dòng journal. Đề xuất cách UI thông báo mà không tự giảm số mẻ.

### Bài 3. Hai chính sách nguồn ở cùng một kho

Phiên mới: water = 9, seed = 7, các tài nguyên khác bằng 0; cap mặc định; quota nguồn chưa dùng.

Thực hiện:

1. rain ×2 ở tick 1 với ID r.
2. seedKit ×1 ở tick 2 với ID s.
3. Gửi lại nguyên lệnh r.

Yêu cầu: tính stock, offered, credit và spill theo nguồn; sourceUsed của rain/seedKit; revision, journalCount, receiptCount. Cho biết retry r có cần expectedRevision mới hay không.

### Bài 4. Tốc độ vòng hạt và đầu ra ròng

Đây là **mô hình phân tích trung bình riêng**, không phải tuyên bố chương trình tự chạy theo phút. Dùng ba công thức grow, compost, enrich. Không nhận seed từ ngoài; giữ mức seed và compost không đổi về trung bình; muốn đưa ròng 6 crop/phút ra khỏi vòng. Bỏ qua thời gian thao tác, cap và quota trong bước đại số; nước là đầu vào ngoài.

Yêu cầu:

1. Đặt tốc độ g, c, e lần lượt cho ba công thức.
2. Giải tốc độ và nhu cầu water/phút.
3. Đổi kết quả sang số mẻ nguyên trong cửa sổ hai phút.
4. Nếu nguồn chỉ cấp 6 water/phút, đầu ra crop ròng tối đa theo cùng cân bằng đại số là bao nhiêu?
5. Nêu hai lý do lời giải trung bình chưa bảo đảm lịch game chạy được.

### Bài 5. Vòng tăng hạt có thật sự “miễn phí”?

Một đề xuất độc lập thêm công thức redeem: 2 ticket → 2 seed. Nó **chưa có trong catalog code**.

Xét một chu kỳ gồm grow ×1, exchange ×1, redeem ×1. Giữ nguyên grow tiêu 1 seed và 2 water, tạo 3 crop; exchange đổi 3 crop lấy 2 ticket.

Bắt đầu water = 10, seed = 1, còn lại 0, cap mặc định. Không có nguồn khác; bỏ qua thời gian và quota; mỗi bước vẫn kiểm tra đủ input/cap.

Yêu cầu:

1. Tính delta của một chu kỳ.
2. Chạy được bao nhiêu chu kỳ trọn vẹn?
3. Tồn cuối là gì?
4. Vì sao chỉ nhìn seed sẽ kết luận thiếu ranh giới?
5. Nếu sản phẩm muốn đánh giá cảm giác phát triển, còn phải kiểm tra gì ngoài phép tính này?

### Bài 6. Retry thất bại và bộ nhớ hữu hạn

Tạo phiên bằng GardenEconomy với initial là vector toàn 0 và historyLimit = 3. Mọi lệnh mới dùng revision hiện hành:

- a: grow ×1 ở tick 1.
- b: seedKit ×1 ở tick 2.
- c: rain ×1 ở tick 3.
- Retry nguyên lệnh a.
- d: grow ×1 ở tick 4, ID mới.

Yêu cầu:

1. Ghi kết quả từng bước, revision và stock cuối.
2. Giải thích vì sao a không được đánh giá lại sau b/c.
3. d có được thêm receipt không?
4. Có nên tạo instance mặc định mới để dọn lịch sử không? Nêu dữ liệu nào sẽ cần được chuyển nếu thiết kế một ranh giới phiên mới thật sự.

<details>
<summary>Đáp án và lập luận để đối chiếu sau khi tự làm</summary>

**Bài 1**

Theo thứ tự water, seed, crop, compost, ticket:

- credit = (11, 4, 9, 1, 4).
- debit = (7, 3, 8, 1, 3).
- Tồn cuối = (8, 3, 1, 0, 1).

water được đề nghị 15 từ ba mẻ rain; thực nhận 11 và spill 4. seed được đề nghị từ nguồn ngoài 2, nhưng còn nhận 2 từ enrich nên credit.seed là 4. offered không gồm đầu ra recipe.

11 cam kết tạo revision 11 và journalCount 11. Hai thất bại hợp lệ nghiệp vụ có receipt riêng nhưng không có dòng kế toán; receiptCount 13. Retry nguyên lệnh cũ không tăng các số đó.

**Bài 2**

grow một mẻ cần 2 water và 1 seed, đủ từ tồn đầu. Nếu thực hiện, crop sẽ lên 12 > cap 10. Kết quả CAPACITY; stock thật vẫn (4,2,9,0,0); journalCount 0.

grow hai mẻ cần 4 water và 2 seed, cũng đủ input, nhưng crop dự kiến 15 > 10. Kết quả vẫn CAPACITY; không mất nước hay hạt; journalCount 0. Mỗi trường hợp độc lập có một receipt thất bại và revision 0.

UI có thể nêu “Cần chỗ chứa thêm 3 nông sản; kho hiện chỉ còn 1” với một mẻ, đồng thời giữ nguyên ý định. Với hai mẻ phải nói cần thêm 6, còn 1. Không tự đổi hai mẻ thành một mẻ; trong trạng thái này ngay cả một mẻ cũng không chứa được.

**Bài 3**

rain hai mẻ đề nghị 10 nước. Kho còn chỗ 1 nên credit.water = 1, offered.water = 10, spill.water = 9; water lên 10. sourceUsed.rain = 2.

seedKit đề nghị 2 hạt nhưng kho chỉ còn chỗ 1. Vì policy reject, kết quả CAPACITY; seed còn 7, sourceUsed.seedKit = 0. Sự kiện chưa phát được cam kết nên offered.seed, credit.seed và spill.seed đều bằng 0.

Retry r trả lại receipt thành công revision 1. Stock không đổi. Tồn cuối (10,7,0,0,0); revision 1; journalCount 1; receiptCount 2. Retry phải giữ expectedRevision ban đầu 0; đổi trường ấy mà giữ ID là ID_CONFLICT.

**Bài 4**

Từ cân bằng seed: 2e − g = 0. Từ compost: c − e = 0. Crop ròng: 3g − 2c = 6.

Suy ra e = 1,5; c = 1,5; g = 3 mẻ/phút. Nước cần 2g + e = 7,5 water/phút.

Trong hai phút: grow 6 mẻ, compost 3 mẻ, enrich 3 mẻ; dùng 15 water; tạo ròng 12 crop; seed và compost ròng bằng 0.

Với nguồn 6 water/phút, mỗi e đòi 5 water và tạo 4 crop ròng. Vì vậy e = 1,2 mẻ/phút, g = 2,4, c = 1,2 và crop ròng = 4,8/phút. Đây là cận theo mô hình tỷ lệ đó, không phải tốc độ người chơi đã đạt.

Hai giới hạn quan trọng: cần tồn khởi động để chạy đúng thứ tự, và cần cap/lịch/tốc độ công việc đủ chứa cùng thực hiện số mẻ. Còn có thể bị giới hạn thao tác, vị trí hoặc mục tiêu game.

**Bài 5**

Một chu kỳ trừ 2 water và 1 seed ở grow, rồi hoàn lại 2 seed qua redeem. Crop/ticket về 0 sau chu kỳ. Delta = (−2,+1,0,0,0).

Có thể chạy 5 chu kỳ, sau đó water = 0, seed = 6, còn lại 0. Các tồn trung gian crop = 3 và ticket = 2 vừa cap; seed cuối chưa vượt cap 8. Chu kỳ thứ sáu không đủ nước.

Đây là chuyển một đầu vào ngoài vòng thành seed, không phải tạo miễn phí theo toàn bộ vector. Cảm giác phát triển còn phụ thuộc thời gian thao tác, cơ hội dùng seed, mục tiêu, khả năng hiểu và các lựa chọn cạnh tranh. Phép tính không chứng minh vòng này hấp dẫn hay công bằng.

**Bài 6**

- a: MISSING_INPUT, revision 0, stock toàn 0, một receipt.
- b: COMMITTED, revision 1, seed = 2.
- c: COMMITTED, revision 2, water = 5, seed = 2.
- Retry a: trả MISSING_INPUT và revision 0 trong receipt gốc; không đổi stock hoặc revision hiện hành.
- d: ném HISTORY_FULL trước đánh giá nghiệp vụ, không thêm receipt và không tạo crop.

Stock cuối (5,2,0,0,0); revision 2; journalCount 2; receiptCount 3.

a là kết quả của ý định đã quyết định. Một ý định mới cần ID mới, nhưng lớp đã hết chỗ nhận ID mới. Không được giải quyết bằng xóa receipt tùy tiện.

Tạo instance mặc định sẽ đổi tồn, quota và định danh phiên, đồng thời không tự giải quyết thông điệp cũ. Một ranh giới phiên có thiết kế cần chuyển số dư, quota nguồn, công việc đang chờ, định danh checkpoint/version và chính sách receipt; phải từ chối epoch cũ sau chuyển đổi. Lớp demo chưa triển khai giao thức nhập/chuyển đó.

</details>

## Câu hỏi tự kiểm tra

1. Một kho luôn đầy có đủ bằng chứng để nói nguồn và nơi tiêu thụ cân bằng không?
2. Vì sao không dùng tổng water + seed + crop làm thước đo “giá trị còn lại”?
3. Khi một công thức có cùng tài nguyên ở cả đầu vào và đầu ra, kiểm tra delta ròng bỏ sót điều gì?
4. Vì sao nguồn mưa có thể commit khi credit bằng 0, còn túi hạt không nên âm thầm làm như vậy?
5. Retry nguyên lệnh bị từ chối có cần được đánh giá lại khi kho thay đổi không?
6. Giới hạn 256 receipt tác động gì đến lời hứa chống lặp?
7. Một lượt trừ phiếu decorate đã đủ để nói vật trang trí được cấp đúng chưa?
8. Khi chuyển từ công thức tức thời sang sản xuất mất thời gian, những loại trạng thái nào phải được bổ sung?

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. Chưa. Kho có thể bị cap che thặng dư rất lớn; xem offered/spill, nhu cầu và giao dịch bị chặn.
2. Các loại dùng đơn vị và mục đích khác nhau. Đối soát từng trục; mô hình giá trị phải công bố cách quy đổi và bối cảnh.
3. Đầu ra có thể làm delta ròng dương dù chưa có đủ input để khởi động. Phải kiểm tra tồn trước ít nhất bằng debit.
4. Mưa là sự kiện ngoài đã xảy ra, có phần tràn được ghi rõ. Túi hạt trong bài là một quyền nhận có thể chưa cam kết; mất hạt ngoài dự kiến sẽ đổi hợp đồng phần thưởng.
5. Không trong giao thức này. Retry hỏi lại quyết định cũ; lần đề nghị mới cần ID mới và trạng thái mới.
6. Chỉ bảo đảm trong lịch sử đang giữ của phiên. Khi đầy phải ngừng ID mới hoặc chuyển phiên có giao thức; xóa không làm lời hứa vô hạn trở thành đúng.
7. Chưa. Demo chỉ ghi sink phiếu. Quyền sở hữu đầu ra hoặc hiệu ứng đích phải được ghép vào giao dịch mô hình hay giao nhận có đối chiếu riêng.
8. Công việc có ID, trạng thái bắt đầu/chờ/hoàn tất/hủy, input đã giữ hoặc trừ, chỗ output hoặc kho trung gian, clock domain, owner/scene generation và quy tắc lưu/khôi phục. Timer đơn lẻ không định nghĩa những điều đó.

</details>

## Checklist nghiệm thu

- [ ] Mỗi tài nguyên có đơn vị, phạm vi sở hữu và vai trò với quyết định người chơi.
- [ ] Nguồn cấp có điều kiện phát, người xác nhận, giới hạn và chính sách kho đầy.
- [ ] Nơi tiêu thụ có mục đích được giải thích, không chỉ tồn tại để làm số dư giảm.
- [ ] Mỗi công thức có vector input/output và quy tắc nhiều mẻ.
- [ ] Đầu vào được kiểm tra trên tồn trước, không dựa vào delta ròng.
- [ ] Đầu ra đầy không làm mất một phần input ngoài hợp đồng.
- [ ] offered, lượng thực nhận và spill không bị nhập thành một số.
- [ ] Từng prefix journal đối soát về đúng stock, không chỉ tổng cuối.
- [ ] Retry thành công, retry thất bại và cùng ID khác payload có ca kiểm tra riêng.
- [ ] Giới hạn receipt/journal có đường xử lý được công bố, không xóa âm thầm.
- [ ] Nguồn một lần và quota được giữ nhất quán khi lưu/tải hoặc chuyển phiên.
- [ ] UI đọc trạng thái đã xác nhận; hiệu ứng không tự cộng/trừ tài nguyên.
- [ ] Vòng tái tạo đã được cộng cả đầu vào ngoài, thời gian và giới hạn kho.
- [ ] Mô hình có ca người chơi dành tài nguyên cho nhánh khác, không chỉ lịch tối ưu duy nhất.
- [ ] Nhánh tắc và trạng thái không hồi phục được nhận diện hoặc đánh dấu chưa kiểm tra.
- [ ] Tốc độ thiết kế, số liệu tổng hợp và quan sát người thật được ghi khác nhau.
- [ ] Không có lời hứa xác thực, lưu bền, nhiều người chơi hay cấp vật phẩm thật vượt phần đã làm.
- [ ] Có kế hoạch thử khả năng hiểu, lựa chọn và nhịp độ trong bản build với phương án điều khiển phù hợp.

Một vòng kinh tế tốt không nhất thiết giữ mọi tài nguyên ổn định. Nó làm cho lượng tăng, giảm, khan hiếm và chuyển đổi phục vụ trải nghiệm đã chọn, đồng thời cho phép đội phát triển giải thích chính xác điều gì đã xảy ra khi người chơi thực hiện một hành động.

## Tài liệu tham khảo

Các nguồn sau được kiểm tra khi biên soạn. Chúng hỗ trợ thuật ngữ hoặc hành vi nền; toàn bộ dữ kiện khu vườn, tỷ lệ, chương trình và bài tập là ví dụ tự xây dựng, không phải số liệu của một trò chơi thương mại.

1. [Machinations — Framework basics](https://machinations.io/docs/framework-basics): nguồn, kho, nơi tiêu thụ, chuyển đổi và trao đổi trong sơ đồ kinh tế nội bộ.
2. [Joris Dormans — Simulating Mechanics to Study Emergence in Games, 2011](https://cdn.aaai.org/ojs/12477/12477-52-16005-1-2-20201228.pdf): nghiên cứu gốc về biểu diễn và mô phỏng dòng tài nguyên, hữu ích để đặt phạm vi cho mô hình sớm.
3. [ECMAScript — Number.isSafeInteger](https://tc39.es/ecma262/multipage/numbers-and-dates.html#sec-number.issafeinteger): ngữ nghĩa số nguyên an toàn của Number; bản đặc tả trực tuyến có thể tiếp tục được cập nhật.
4. [ECMAScript — Object.freeze](https://tc39.es/ecma262/multipage/fundamental-objects.html#sec-object.freeze): cơ sở để hiểu đóng băng đối tượng và lý do cần xử lý các cây dữ liệu con riêng.
5. [Node.js — Assert](https://nodejs.org/api/assert.html): tài liệu chính thức về assertion khi phát triển bộ thử thật. Demo dùng hàm check nhỏ để đếm assertion, không phụ thuộc API assert của Node.
6. [Godot 4.5 — Resources](https://docs.godotengine.org/en/4.5/tutorials/scripting/resources.html): phân biệt dữ liệu định nghĩa với đối tượng chạy; chú ý khả năng chia sẻ tài nguyên đã tải.
7. [Godot 4.5 — Using signals](https://docs.godotengine.org/en/4.5/getting_started/step_by_step/signals.html): kết nối thông báo giữa các đối tượng. Signal không tự cung cấp transaction, receipt hay bảo đảm trình bày chỉ một lần.
