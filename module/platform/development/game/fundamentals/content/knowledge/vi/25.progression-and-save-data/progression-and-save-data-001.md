# Thiết kế điểm số, nhiệm vụ và điều kiện mở khóa

> **Trọng tâm bài học:** Thiết kế điểm số, nhiệm vụ và điều kiện mở khóa từ bằng chứng gameplay đã xác nhận, để người chơi biết mình đang làm gì, được ghi nhận khi nào và còn thiếu điều kiện nào.
> **Nguyên tắc cốt lõi:** Chỉ một chủ thể commit đồng thời số dư và cờ đã nhận hoặc đã mở; UI đọc trạng thái ấy, còn retry không được cấp thêm thưởng. Một commit trong bộ nhớ không phải xác nhận lưu bền hay quyền sở hữu nội dung trả phí.

## Mục tiêu học tập

- Phân biệt điểm thành tích tích lũy, tài nguyên có thể chi tiêu và tiến độ của một mục tiêu nhiệm vụ.
- Viết một nhiệm vụ có điều kiện bắt đầu, nguồn bằng chứng, ngưỡng hoàn thành, cách nhận thưởng và chính sách lặp rõ ràng.
- Mô hình hóa điều kiện mở khóa như một phép kiểm tra trên trạng thái đã xác nhận, thay vì một chuỗi kiểm tra nằm rải rác trong giao diện.
- Cấp thưởng và đánh dấu đã nhận trong cùng một lần chuyển trạng thái, không tạo cửa sổ cấp hai lần.
- Xử lý phát lại thông điệp, hành động nhấn lặp, bản giao diện đã cũ và sự kiện xảy ra trước lúc nhiệm vụ được kích hoạt.
- Kiểm chứng mô hình bằng một chương trình nhỏ, đồng thời phân biệt bảo đảm trong bộ nhớ với việc lưu bền, nhiều người chơi và chống gian lận.

Một robot làm vườn tưới ba luống cây. Màn hình báo “3/3”, người chơi bấm nhận thưởng và nhà kính mở. Chuỗi thao tác trông đơn giản ấy thực ra chứa nhiều quyết định thiết kế: ba lần tưới hay ba luống khác nhau, điểm thưởng hay tiền tiêu được, hoàn thành có đồng nghĩa đã nhận thưởng không, bấm hai lần có phát hai phần thưởng không, và nhà kính được mở nhờ đạt điểm hay nhờ hoàn tất một nhiệm vụ cụ thể?

Bài học này xây dựng một mô hình tiến trình nhỏ nhưng đầy đủ các ranh giới đó. Trọng tâm là **ý nghĩa của tiến trình và hợp đồng cập nhật nó**, trước khi chọn định dạng file lưu. Chương trình thực hành chạy hoàn toàn trong bộ nhớ, không dùng tài khoản thật, vật phẩm trả phí, dịch vụ thành tích hay quyền sở hữu nội dung bên ngoài trò chơi.

## 1. Bối cảnh và kiến thức chuẩn bị

Kiến thức cần có là biến và hàm, mảng hoặc tập hợp, đối tượng dữ liệu, điều kiện Boolean, sự kiện trong trò chơi và kiểm thử bằng khẳng định. Mã minh họa dùng JavaScript trên Node.js có hỗ trợ `structuredClone` và `Object.hasOwn`. Không cần thư viện ngoài. Kinh nghiệm engine giúp việc tích hợp thuận lợi hơn, nhưng các quy tắc trong bài không phụ thuộc Godot, Unity hay một giao diện cụ thể.

Đây là bài mở đầu của phần “Tiến trình và lưu dữ liệu”. Việc tách hồ sơ, định dạng lưu, khôi phục sau lỗi và di chuyển phiên bản sẽ cần hợp đồng riêng. Không nên gọi một đối tượng còn nằm trong RAM là “đã lưu trò chơi”.

## 2. Bắt đầu từ trải nghiệm muốn ghi nhận

### 2.1. Điểm số là lời giải thích về điều trò chơi coi trọng

Nếu mọi lần bấm tưới đều cho điểm, người chơi có thể đứng bên một luống và bấm mãi. Nếu chỉ mỗi luống mới cho điểm một lần, trò chơi khuyến khích khám phá. Nếu chỉ cấp điểm khi nhận nhiệm vụ, hành động hữu ích trong thế giới và hành động tăng điểm không còn là cùng một sự kiện.

Không có lựa chọn đúng cho mọi trò chơi. Vấn đề là lựa chọn phải nhất quán với trải nghiệm và được truyền đạt rõ.

Xét ba mục tiêu thiết kế khác nhau:

| Mục tiêu trải nghiệm | Bằng chứng nên ghi nhận | Hệ quả đối với hệ thống |
| --- | --- | --- |
| Khuyến khích chăm sóc đủ các luống | Tập ID của các luống hợp lệ đã được tưới | Không chỉ tăng bộ đếm trên mọi callback |
| Khuyến khích hoàn thành một lượt thử | Kết quả lượt đã được xác nhận | Điểm không xuất phát từ việc mở màn hình kết quả |
| Khuyến khích lựa chọn giữa các phần thưởng | Số dư tài nguyên và giao dịch chi tiêu | Cần kiểm tra đủ tiền và trừ tiền cùng lúc mở nội dung |

Bài này chọn cách đầu kết hợp nhận thưởng nhiệm vụ. Thế giới xác nhận robot đã tưới một luống; nhiệm vụ ghi nhận luống đó nếu đang hoạt động; khi đủ ba luống, người chơi nhận một phần thưởng cố định. Nhiệm vụ không trả thêm theo số lần tưới vượt mức.

Điểm không phải thước đo trung lập. Một luật thưởng cũng là một luật khuyến khích. Trước khi viết code, hãy liệt kê một hành vi lặp dễ nhất mà người chơi có thể dùng, rồi hỏi liệu phần thưởng của nó có tương xứng với hành vi mong muốn không.

### 2.2. Không trộn ba loại con số

Trong ví dụ nhà kính, ba trường có vai trò khác nhau:

1. **Tiến độ mục tiêu:** `3/3 luống`. Con số này mô tả nhiệm vụ, có ngưỡng bão hòa và không bị trừ khi nhận thưởng.
2. **Điểm tích lũy:** `score`. Chỉ tăng do thưởng đã nhận; dùng cho thành tích và một ngưỡng mở khóa; không dùng để mua.
3. **Phiếu chăm vườn:** `tokens`. Tăng khi nhận thưởng, giảm khi chi trả mở một khu. Không hiển thị như điểm thành tích.

Nếu gọi cả `score` và `tokens` là “điểm”, người học rất dễ dùng một biến cho cả hai. Khi mở nhà kính tốn 2 phiếu, điểm thành tích 20 phải vẫn là 20. Cửa đã mở không được tự đóng vì người chơi vừa tiêu số phiếu còn lại ở nơi khác.

Một cách kiểm tra tên trường là đọc thành câu:

- “Tổng điểm thành tích của hồ sơ là 50.”
- “Số phiếu có thể tiêu hiện tại là 3.”
- “Đã tưới 3 luống khác nhau cho nhiệm vụ này.”
- “Phần thưởng của nhiệm vụ đã được nhận.”

Bốn câu đó tương ứng bốn sự thật, không phải bốn cách hiển thị của cùng một biến.

### 2.3. Khi nào dùng số nguyên?

Mô hình dùng số nguyên không âm cho điểm và phiếu. Không làm tròn ngầm từ `2.7` thành `2`; đầu vào đó bị từ chối. Khi cộng, chương trình kiểm tra cả đầu vào và kết quả bằng `Number.isSafeInteger`, không chỉ kiểm tra `value >= 0`. Giới hạn này liên quan đến miền số nguyên biểu diễn an toàn của JavaScript, không phải một cơ chế kinh tế. [Đặc tả ECMAScript về Number.isSafeInteger](https://tc39.es/ecma262/multipage/numbers-and-dates.html#sec-number.issafeinteger).

Nếu trò chơi có đơn vị phân số, chẳng hạn năng lượng tính đến một phần trăm, hãy quy định đơn vị nhỏ nhất ngay trong schema: `energyCentiUnits`, không phải một số thực được cộng rồi so sánh bằng tuyệt đối. Nếu dùng điểm lớn hơn miền số an toàn, phải chọn biểu diễn khác và kiểm tra cả đường truyền, hiển thị, xuất nhập. Không thể chỉ thay một phép cộng trong code rồi coi bài toán đã xong.

## 3. Viết hợp đồng nhiệm vụ trước khi viết máy trạng thái

### 3.1. Mẫu đặc tả có thể dùng trong dự án

Một nhiệm vụ tối thiểu cần trả lời được các câu hỏi sau:

| Trường hợp cần chốt | Ví dụ của nhiệm vụ đầu |
| --- | --- |
| Định danh ổn định | `first_beds`, không dùng tên dịch làm ID |
| Phạm vi | Một tiến trình nhà kính trong mô hình bộ nhớ |
| Cách bắt đầu | Tự hoạt động ngay từ đầu |
| Sự kiện được chấp nhận | `WATERED` từ hệ thống mô phỏng có thẩm quyền |
| Đối tượng hợp lệ | Bốn ID luống trong catalog |
| Cách đếm | Ba ID luống khác nhau, không phải ba callback |
| Thời điểm tính | Chỉ các sự kiện được chấp nhận khi nhiệm vụ hoạt động |
| Điều kiện xong | Có ít nhất ba ID đã ghi nhận |
| Nhận thưởng | Người chơi gửi lệnh `CLAIM` |
| Phần thưởng | 20 điểm tích lũy và 2 phiếu |
| Sau khi nhận | Trạng thái đã nhận, không nhận lần nữa |
| Lặp lại | Không lặp trong mô hình này |

Hai dòng “thời điểm tính” và “sau khi nhận” thường bị bỏ quên. Chúng quyết định nhiều trường hợp biên hơn tên nhiệm vụ hay câu mô tả.

Không nên dùng câu “Tưới cây để nhận thưởng” làm toàn bộ đặc tả. Một câu như vậy chưa nói cây nào, có cần nhiệm vụ đang hoạt động không, có đếm tưới lại không và phần thưởng được cấp vào lúc nào.

### 3.2. Trạng thái nhiệm vụ không đồng nghĩa trạng thái cửa

Bài dùng bốn trạng thái nhiệm vụ:

- `LOCKED`: còn thiếu nhiệm vụ tiên quyết đã nhận thưởng.
- `ACTIVE`: được phép thu thập bằng chứng và chưa đủ mục tiêu.
- `READY`: đã đủ mục tiêu, có thể nhận thưởng.
- `CLAIMED`: đã cấp phần thưởng và ghi nhận việc nhận.

`READY` không có nghĩa là `CLAIMED`. Nếu UI dùng cùng một chữ “Hoàn thành” cho cả hai, hãy bổ sung hành động và kết quả: “Đủ 3/3 luống, nhận 20 điểm + 2 phiếu” so với “Đã nhận thưởng”.

Một khu có hai trạng thái cơ bản:

- Chưa mở: có thể đủ hoặc chưa đủ điều kiện để gửi lệnh mở.
- Đã mở: một sự thật đã được chấp nhận và được lưu trong trạng thái của mô hình.

Khu chưa mở nhưng đủ điều kiện không cần biến thành “đã mở” khi giao diện vừa được vẽ. Tính đủ điều kiện là truy vấn; mở là lệnh làm thay đổi trạng thái.

### 3.3. Điều kiện tiên quyết phải có nghĩa chính xác

Nhiệm vụ đọc biển chỉ bắt đầu sau khi `first_beds` ở `CLAIMED`, không chỉ ở `READY`. Đây là lựa chọn thiết kế có chủ đích: người chơi làm quen vòng nhận thưởng trước khi chuyển sang nhiệm vụ sau.

Một dự án khác có thể cho nhiệm vụ tiếp theo bắt đầu ngay khi mục tiêu trước đạt đủ. Khi đó điều kiện phải là một kiểu khác, chẳng hạn `objectiveComplete`, thay vì lén thay ý nghĩa của `requires`.

Đừng để hai hệ thống hiểu cùng một cờ khác nhau:

- Quest manager hiểu `completed` là đủ mục tiêu.
- Gate manager hiểu nó là đã nhận thưởng.
- Save loader hiểu nó là đã xem thông báo.
- UI hiểu nó là nút đang có dấu tích.

Dùng các sự thật phân biệt sẽ dễ kiểm tra hơn việc đoán trạng thái từ một cờ tổng hợp.

### 3.4. Tiến độ trước lúc hoạt động có được tính không?

Ví dụ cố tình chọn **không hồi tố**. Robot đọc `sign-a` trước khi nhiệm vụ đọc biển bắt đầu thì sự kiện vẫn là một sự kiện thế giới hợp lệ, nhưng không tăng nhiệm vụ đang khóa. Sau khi nhận thưởng nhiệm vụ đầu, cần đọc biển trong bối cảnh nhiệm vụ mới.

Lựa chọn này chỉ công bằng vì các biển có thể đọc lại miễn phí. Với một vật phẩm chỉ nhặt được một lần, chính sách không hồi tố có thể làm nhiệm vụ không thể hoàn thành. Khi đó phải chọn một trong các cách rõ ràng:

- Bắt đầu theo dõi từ khi vật phẩm xuất hiện.
- Truy vấn trạng thái thế giới hiện tại khi kích hoạt nhiệm vụ.
- Dùng lịch sử có phạm vi và phiên bản để tính lại bằng chứng.
- Thay mục tiêu hoặc cung cấp một đường khôi phục hợp lệ.

Không thể vừa xóa vật phẩm vĩnh viễn, vừa quên lịch sử, vừa yêu cầu nhặt nó sau này. Đây là một lỗi thiết kế trạng thái, không phải lỗi đặt nút UI.

### 3.5. Bằng chứng duy nhất và bằng chứng lặp

“Tưới ba luống” có ít nhất ba cách diễn giải:

- Ba hành động tưới bất kỳ.
- Ba luống khác nhau trong một màn.
- Ba luống khác nhau trong mỗi ngày của trò chơi.

Mô hình chọn cách thứ hai trong một phiên minh họa. Các ID `bed-a` đến `bed-d` là định danh nội dung, không phải vị trí trong mảng. Nếu một luống có hai collider hoặc callback bị phát lại, cùng một luống vẫn chỉ góp một đơn vị.

Nếu chuyển sang nhiệm vụ hằng ngày, khóa bằng chứng phải bao gồm chu kỳ có thẩm quyền, chẳng hạn `dayId + bedId`; bộ nhiệm vụ phải có instance ID riêng. Đừng chỉ xóa tập ID ở phía UI khi đồng hồ thiết bị đổi ngày. Thời gian, chu kỳ, mất kết nối và khôi phục đồng hồ là phạm vi khác chưa được mã thực hành xử lý.

## 4. Cấu trúc điều kiện mở khóa và kiểm tra khả năng đạt được

### 4.1. Tách điều kiện vĩnh viễn khỏi chi phí hiện tại

Nhà kính yêu cầu:

- Đã nhận thưởng `first_beds`.
- Điểm tích lũy ít nhất 20.
- Hiện có ít nhất 2 phiếu.
- Chưa mở nhà kính.

Hai điều kiện đầu kiểm tra thành tích. Điều kiện phiếu kiểm tra khả năng chi trả tại thời điểm gửi lệnh. Sau khi mở, trạng thái `unlocked` giữ sự thật đã mở; không tiếp tục áp ngược chi phí để đóng cửa.

Mã giả của lệnh đúng là:

```text
đọc trạng thái hiện tại
nếu đã mở: trả kết quả không đổi
kiểm tra mọi nhiệm vụ tiên quyết
kiểm tra ngưỡng điểm
kiểm tra số dư đủ chi phí
chuẩn bị bản trạng thái mới
trừ phiếu và ghi đã mở trong cùng một commit
thông báo kết quả sau commit
```

Nếu làm `unlocked = tokens >= cost` ở mỗi frame, khu sẽ khóa lại ngay khi chi trả. Nếu mở khu trước rồi mới thử trừ phiếu, một lỗi ở giữa có thể để lại nội dung mở mà chưa trả chi phí.

### 4.2. AND, OR và điều kiện thay thế

Catalog minh họa chỉ có AND: mọi nhiệm vụ trong `requires` đều phải đã nhận, đồng thời đủ điểm và đủ phiếu. Người học nên đọc được luật này trước khi thêm cây điều kiện tổng quát.

Nếu thiết kế có OR, hãy trình bày theo nhánh có nghĩa:

- Hoàn thành nhiệm vụ tưới **hoặc** hoàn thành nhiệm vụ quan sát.
- Sau đó vẫn cần đủ một phiếu để mở khu thực hành.
- Các điều kiện tùy chọn không được vô tình biến thành điều kiện bắt buộc.

Một UI hiển thị ba dòng thiếu có thể bị hiểu là cần đủ cả ba, trong khi thiết kế định cho chọn một trong hai. Khi có OR, trả về các **nhánh** thiếu, không chỉ một danh sách phẳng.

Không nên nhúng biểu thức thực thi do nội dung cung cấp vào `eval`. Các kiểu điều kiện hữu hạn có schema, bộ kiểm tra và quy tắc hiển thị sẽ dễ bảo trì hơn. Bài này dùng các trường tường minh để tránh biến một bài về tiến trình thành một bộ máy ngôn ngữ điều kiện.

### 4.3. Tránh chu trình tự khóa

Nếu nhiệm vụ A cần phần thưởng B, còn B cần A, cả hai có thể hợp lệ về kiểu dữ liệu nhưng không có điểm khởi đầu. Hàm `validateCatalog` duyệt các cạnh tiên quyết và phát hiện chu trình nhiệm vụ.

Nhưng không có chu trình chưa đủ chứng minh hoàn thành được. Ví dụ:

- A thưởng 2 phiếu.
- Cả hai khu bắt buộc B và C đều tốn 2 phiếu.
- Không còn nguồn phiếu nào khác.
- Mỗi khu đều có thể mở riêng, nhưng không có lộ trình mở cả hai.

Đó là ràng buộc tài nguyên, không chỉ là đồ thị tiên quyết. Trong catalog mẫu, tổng phiếu thưởng là `2 + 3 = 5`; tổng chi phí hai khu là `2 + 3 = 5`, và nhiệm vụ đọc biển không bị khóa sau một khu không thể tới. Với quy mô này, có thể kiểm tra bằng tay và bằng trace. Với nhiều lựa chọn có tiêu hao, cần mô hình hóa cả số dư, nội dung đã nhận và các lựa chọn không thể đảo ngược.

Nếu phần thưởng tùy chọn là nguồn duy nhất để đi tiếp, nó không thực sự tùy chọn. Tên gọi “nhánh phụ” trong thiết kế không sửa được ràng buộc của mô hình.

### 4.4. Điều kiện đúng nhưng không thể biết

Một nhiệm vụ có thể hoàn toàn hợp lệ về logic nhưng khiến người chơi không hiểu vì sao bị khóa. Trả lời “Chưa đủ điều kiện” không đủ khi hệ thống biết chính xác đang thiếu điều gì.

Mô hình `gateReasons` trả danh sách mã lý do. Renderer sẽ ánh xạ chúng thành văn bản:

- `QUEST:first_beds` → “Nhận thưởng nhiệm vụ Chăm ba luống”.
- `SCORE:20` → “Cần 20 điểm thành tích; hiện có 0”.
- `TOKENS:2` → “Cần 2 phiếu; hiện có 0”.

Các mã nội bộ không phải bản dịch cuối. Không hiển thị trực tiếp chúng cho người chơi. Nếu nội dung cần được giữ bí mật, phải có một lớp chính sách công khai riêng; demo coi toàn bộ tên khu và điều kiện là thông tin được phép hiển thị.

## 5. Sự kiện, lệnh và một chủ thể chịu trách nhiệm

### 5.1. Ba loại thông tin không thể hoán đổi

**Lệnh** là đề nghị: “Tôi muốn nhận phần thưởng `first_beds`”. Nó có thể bị từ chối vì tiến độ chưa đủ hoặc giao diện đã cũ.

**Sự kiện đã xác nhận** là sự thật từ mô phỏng: “Luống `bed-a` đã được tưới hợp lệ ở tick 12”. Nó không được sinh chỉ vì animation tưới vừa phát tới một frame.

**Trạng thái** là bức tranh hiện tại: nhiệm vụ có ba luống, phần thưởng đã nhận, điểm 20, phiếu 0, nhà kính đã mở.

UI nên gửi lệnh và hiển thị trạng thái. Không nên tự cộng điểm sau khi phát hiệu ứng pháo giấy, rồi thông báo ngược cho mô phỏng rằng nhiệm vụ đã hoàn thành.

Trong Godot, signals là cơ chế truyền thông báo giữa các node và có thể giảm sự phụ thuộc trực tiếp. Nhưng việc dùng signal không tự quyết định node nào có quyền cấp thưởng. Vẫn cần một chủ sở hữu trạng thái tiến trình và một giao diện thay đổi rõ ràng. [Godot: Using signals](https://docs.godotengine.org/en/stable/getting_started/step_by_step/signals.html).

### 5.2. Phạm vi quyền hạn trong ví dụ

Trong chương trình:

- `fact(...)` là cổng nhận sự kiện **đã được hệ thống mô phỏng tin cậy xác nhận**.
- `command(...)` là cổng nhận yêu cầu từ UI.
- `view()` cung cấp dữ liệu trình bày.
- `snapshot()` cung cấp bản sao trạng thái để kiểm tra, không phải quyền chỉnh trạng thái bên trong.

Kiểm tra ID luống nằm trong catalog không chứng minh người chơi thực sự đã tưới luống đó. Một client độc hại vẫn có thể bịa ID nếu bạn cho nó gọi trực tiếp cổng sự kiện tin cậy. Demo không phải hệ thống chống gian lận hay xác thực mạng.

Trong trò chơi một người, chủ sở hữu có thể là một service thuộc gốc phiên chơi. Trong trò chơi nhiều người, các quyết định có giá trị cần do phía có thẩm quyền xác nhận. Bài này không triển khai mạng và không mô tả cách giả mạo dữ liệu để vượt điều kiện.

### 5.3. Sự kiện có danh tính và thứ tự

Mỗi sự kiện mang:

- `profileId`, `sessionId`: bối cảnh.
- `id`: danh tính của sự kiện để nhận ra phát lại.
- `seq`: thứ tự liên tiếp từ nguồn sự kiện tin cậy trong phiên.
- `tick`: tick mô phỏng không giảm.
- `kind`, `objectId`: loại hành động và đối tượng nội dung.

Hai lớp chống đếm lặp có nhiệm vụ khác nhau:

1. Cùng `event id` và cùng nội dung được giao lại: trả `DUPLICATE_FACT`.
2. Một event mới nhắc lại cùng luống: không tăng tập tiến độ, nhưng có thể là một hành động thế giới mới hợp lệ.

Cùng ID nhưng đổi đối tượng không phải phát lại hợp lệ. Chương trình trả `FACT_ID_CONFLICT` và không thay đổi trạng thái.

Nếu thiếu một `seq`, demo từ chối sự kiện ở tương lai thay vì đoán hoặc âm thầm bỏ qua. Bộ tích hợp phải giải quyết khoảng trống bằng giao thức nguồn phù hợp; không nên cứ tăng `lastSeq` cho khớp UI. Không có hàng đợi sắp thứ tự hay giao thức đồng bộ mạng trong bài.

### 5.4. Tại sao cần revision cho lệnh?

Một UI vẽ nút “Nhận thưởng” ở revision 3. Trong lúc người chơi thao tác, mô phỏng nhận thêm một sự kiện và trạng thái lên revision 4. Lệnh của UI gửi `expectedRevision: 3`.

Demo chọn chính sách bảo thủ: từ chối `STALE_REVISION`, yêu cầu đọc lại view rồi cho người chơi gửi lại. Không có thay đổi nửa chừng. Đôi khi event mới chẳng ảnh hưởng phần thưởng, nhưng revision chung vẫn khiến lệnh bị từ chối. Đó là đánh đổi đơn giản để hợp đồng dễ thấy.

Một dự án lớn có thể dùng revision riêng theo aggregate hoặc kiểm tra điều kiện cụ thể thay vì revision tổng. Không nên xóa kiểm tra chỉ vì nó gây refresh; hãy thay bằng một chính sách đồng thời có thể giải thích được.

Bản sao của một lệnh **đã thành công** được kiểm tra receipt trước revision. Vì thế retry chính xác vẫn nhận ra kết quả cũ dù revision hiện tại đã tăng. Nếu đảo thứ tự này, cùng một lệnh thành công rất dễ bị trả “stale” khiến client tưởng chưa nhận thưởng.

### 5.5. Giới hạn nhật ký không phải quyền quên tùy ý

Để bộ nhớ hữu hạn, demo có `maxFacts` và `maxCommands`. Khi đầy, nó từ chối tiếp nhận thêm thay vì xóa receipt cũ ngay trong phiên.

Nếu xóa receipt của event đã áp dụng, rồi chấp nhận event cũ như mới, tính lặp an toàn không còn đúng. Một trò chơi dài cần thiết kế snapshot, cửa sổ nguồn, cắt lịch sử và thời hạn retry cùng nhau. Không có giải pháp “giữ 100 ID gần nhất” đúng cho mọi giao thức.

Bản mẫu chỉ có hai nhiệm vụ nhận một lần và hai giao dịch mở khu; giới hạn mặc định dư cho trace và kiểm thử. Các số 256/64 là ngân sách của mô hình giảng dạy, không phải khuyến nghị chung cho một trò chơi phát hành.

### 5.6. Đường dữ liệu và ranh giới commit

```mermaid
flowchart TD
    A["Mô phỏng xác nhận hành động"] --> B["Fact có bối cảnh, ID và seq"]
    B --> C{"Đúng phiên và đúng thứ tự?"}
    C -->|"Không"| D["Từ chối, không tăng tiến độ UI"]
    C -->|"Có"| E["Cập nhật tập bằng chứng của quest ACTIVE"]
    E --> F["View ACTIVE hoặc READY"]
    F --> G["Người chơi gửi CLAIM"]
    G --> H{"Receipt cũ khớp hoàn toàn?"}
    H -->|"Có"| I["Trả DUPLICATE, không phát thưởng lần nữa"]
    H -->|"Không"| J{"Revision và điều kiện hợp lệ?"}
    J -->|"Không"| K["Đọc lại view hoặc giải thích điều còn thiếu"]
    J -->|"Có"| L["Stage số dư và claimed trong bản next"]
    L --> M["Commit state mới"]
    M --> N["View mới và notification sau commit"]
```

Nhánh receipt xung đột bị từ chối, không đi tiếp như lệnh mới. Sơ đồ rút gọn nhánh đó vào bước kiểm tra danh tính và payload. Với UNLOCK, cấu trúc tương tự nhưng stage thao tác trừ phiếu và thêm khu đã mở. Các hộp là vai trò logic trong chương trình, không yêu cầu tạo một node engine cho mỗi hộp.

## 6. Ví dụ hoàn chỉnh: tiến trình nhà kính từ luật tới commit

Sản phẩm của case là chương trình `progression-demo.cjs` tự chứa ở mục 7, cùng catalog, trace, kết quả truy vấn và các nhánh từ chối để đối chiếu. Đầu vào là các fact/lệnh được nêu dưới đây; đầu ra chuẩn là JSON có `checks: 3647`, view cuối revision 10, score 50, tokens 0, hai nhiệm vụ CLAIMED và hai khu đã mở. Đường đọc biển sớm, retry, UI cũ và hết receipt đều phải giữ đúng hợp đồng, không chỉ đường nhận thưởng thành công.

### 6.1. Dữ kiện độc lập

Thế giới mẫu có bốn luống: `bed-a`, `bed-b`, `bed-c`, `bed-d`. Có ba biển: `sign-a`, `sign-b`, `sign-c`. Có hai nhiệm vụ và hai khu.

| ID | Điều kiện và mục tiêu | Phần thưởng hoặc chi phí |
| --- | --- | --- |
| `first_beds` | Hoạt động từ đầu; tưới ba luống khác nhau | Nhận 20 điểm và 2 phiếu |
| `read_signs` | Chỉ hoạt động sau khi nhận `first_beds`; đọc hai biển khác nhau | Nhận 30 điểm và 3 phiếu |
| `greenhouse` | Đã nhận `first_beds`, điểm ≥ 20, có 2 phiếu | Trừ 2 phiếu khi mở |
| `pavilion` | Đã nhận cả hai nhiệm vụ, điểm ≥ 50, có 3 phiếu | Trừ 3 phiếu khi mở |

Không có phần thưởng cho việc mở giao diện, cho việc phát lại event, cho hành động tưới lại cùng một luống trong cùng mục tiêu, hoặc cho việc bấm nhận sau khi đã nhận.

Không có vật phẩm hữu hạn cần tiêu để đọc biển; không hồi tố vì vậy không làm nhiệm vụ đọc biển bị mắc kẹt. Catalog không có mua bằng tiền thật và điều kiện khu không liên quan giấy phép nội dung ngoài trò chơi.

### 6.2. Trace chính

Trace chạy một lần gồm:

| Bước | Kết quả quan trọng | Revision sau bước |
| --- | --- | --- |
| Đọc biển trước khi nhiệm vụ đọc biển mở | Event hợp lệ, không tăng nhiệm vụ | 1 |
| Tưới A, B, C | Nhiệm vụ đầu READY, điểm vẫn 0 | 4 |
| Nhận `first_beds` | Điểm 20, phiếu 2, đánh dấu đã nhận | 5 |
| Giao lại chính xác lệnh nhận | Không tăng revision, không thêm thông báo | 5 |
| Mở nhà kính | Điểm 20, phiếu 0, khu được ghi đã mở | 6 |
| Đọc biển A và B sau lúc hoạt động | Nhiệm vụ đọc biển READY | 8 |
| Nhận `read_signs` | Điểm 50, phiếu 3 | 9 |
| Mở chòi `pavilion` | Điểm 50, phiếu 0, cả hai khu đã mở | 10 |

Đây là output của mô hình bộ nhớ với thứ tự cố định, không phải thời gian đo trong engine. Sự kiện đầu tiên đọc biển được lưu để giải quyết phát lại nhưng không nằm trong tập tiến độ của nhiệm vụ đang khóa.

### 6.3. Bốn lựa chọn thiết kế và giá phải trả

**Nhận thưởng tách khỏi đạt mục tiêu.** Người chơi thấy rõ vòng hoàn thành và nhận; đổi lại UI cần biểu đạt READY và CLAIMED khác nhau. Nếu thiết kế không cần nhấn nhận, có thể auto-claim, nhưng vẫn phải commit phần thưởng và cờ đã nhận cùng nhau.

**Điểm và phiếu tách biệt.** Điều kiện thành tích không tụt khi tiêu tài nguyên; đổi lại người chơi cần hiểu hai con số và đơn vị. Không nên thêm một loại tiền chỉ để có thêm một bộ đếm.

**Không hồi tố nhiệm vụ khóa.** Mã đơn giản, trace rõ; đổi lại mục tiêu phải còn làm lại được sau khi kích hoạt. Nếu một quest bị khóa đòi một vật duy nhất đã biến mất, thiết kế này không phù hợp.

**Giữ cờ khu đã mở.** Việc mở khu tồn tại độc lập số dư hiện tại; đổi lại phải quyết định rõ khi nào reset một tiến trình. Trong demo, tạo một engine mới tạo một tiến trình mới; đó không phải tiếp tục hồ sơ cũ.

### 6.4. Biên và lỗi cần nhìn thấy

- Nhận trước khi đủ ba luống: `QUEST_NOT_READY`, không cấp một phần thưởng tạm.
- Nhận bằng revision cũ: `STALE_REVISION`, đọc lại trước khi gửi lệnh mới.
- Event đến sai phiên hoặc sai hồ sơ: `WRONG_CONTEXT`.
- ID event bị dùng lại cho nội dung khác: `FACT_ID_CONFLICT`.
- Nhật ký đầy: `FACT_CAP` hoặc `COMMAND_CAP`, không tự xóa lịch sử.
- Mở khu thiếu điều kiện: `GATE_LOCKED` kèm lý do, không trừ một phần chi phí.
- Nhận lại bằng ID lệnh mới: `ALREADY_CLAIMED`, không thêm điểm.
- Cộng vượt miền số an toàn: ném lỗi trước khi gán bản trạng thái mới.

Những mã trên phục vụ kiểm thử và tích hợp. Trong sản phẩm, thông điệp người chơi phải được viết riêng, tránh dùng tiếng Anh kỹ thuật như “revision conflict” khi chỉ cần nói “Thông tin đã đổi; vui lòng kiểm tra lại”.

## 7. Chương trình tự chứa: tiến trình và giao dịch trong bộ nhớ

Chép toàn bộ khối dưới vào `progression-demo.cjs`, chạy `node progression-demo.cjs`. Chương trình dùng bộ `assert` tiêu chuẩn để dừng khi một bất biến bị phá; số lượng khẳng định không thay thế kiểm thử engine hoặc đánh giá trải nghiệm. [Node.js: Assert](https://nodejs.org/api/assert.html).

Cấu trúc mã được chia thành catalog, kiểm tra miền dữ liệu, engine có trạng thái riêng và một harness kiểm thử. Catalog chỉ mô tả nội dung; nó không giữ `done` hoặc `claimed` của từng người chơi. `snapshot` và `view` trả bản sao đóng băng để code tiêu thụ không sửa nhầm state bên trong.

Điểm commit nằm ở `state = next`. Không có callback, I/O hay `await` trong đoạn chuẩn bị bản `next`. Các thông báo kết quả được trả về sau commit; phát âm thanh và vẽ bảng thưởng nằm ngoài engine.

```javascript
"use strict";
const assert = require("node:assert/strict");

const WATER_IDS = ["bed-a", "bed-b", "bed-c", "bed-d"];
const SIGN_IDS = ["sign-a", "sign-b", "sign-c"];
const QUESTS = {
  first_beds: {
    eventKind: "WATERED", target: 3, requires: [],
    rewardScore: 20, rewardTokens: 2
  },
  read_signs: {
    eventKind: "SIGN_READ", target: 2, requires: ["first_beds"],
    rewardScore: 30, rewardTokens: 3
  }
};
const GATES = {
  greenhouse: { requires: ["first_beds"], minScore: 20, costTokens: 2 },
  pavilion: {
    requires: ["first_beds", "read_signs"],
    minScore: 50, costTokens: 3
  }
};

function frozen(value) {
  if (value && typeof value === "object") {
    Object.values(value).forEach(frozen);
    Object.freeze(value);
  }
  return value;
}
frozen(QUESTS);
frozen(GATES);

function nat(value, name, min = 0, max = Number.MAX_SAFE_INTEGER) {
  if (!Number.isSafeInteger(value) || value < min || value > max) {
    throw new RangeError(name);
  }
  return value;
}
function id(value, name) {
  if (typeof value !== "string" || !/^[a-zA-Z0-9:_-]{1,64}$/.test(value)) {
    throw new TypeError(name);
  }
  return value;
}
function exact(value, keys) {
  if (!value || typeof value !== "object" || Array.isArray(value) ||
      ![Object.prototype, null].includes(Object.getPrototypeOf(value)) ||
      Object.keys(value).sort().join("|") !== [...keys].sort().join("|")) {
    throw new TypeError("shape");
  }
}
function add(a, b) {
  nat(a, "a"); nat(b, "b");
  return nat(a + b, "sum");
}
function clone(value) { return structuredClone(value); }
function signature(value, fields) {
  return JSON.stringify(fields.map(key => value[key]));
}
const FACT_FIELDS = [
  "profileId", "sessionId", "id", "seq", "tick", "kind", "objectId"
];
const COMMAND_FIELDS = [
  "profileId", "sessionId", "id", "expectedRevision", "kind", "target"
];

function validateCatalog() {
  const visiting = new Set(), visited = new Set();
  function visit(key) {
    if (visiting.has(key)) throw new TypeError("quest cycle");
    if (visited.has(key)) return;
    const q = QUESTS[key];
    if (!q) throw new TypeError("missing prerequisite");
    nat(q.target, "target", 1);
    nat(q.rewardScore, "rewardScore");
    nat(q.rewardTokens, "rewardTokens");
    if (!["WATERED", "SIGN_READ"].includes(q.eventKind)) {
      throw new TypeError("eventKind");
    }
    visiting.add(key);
    q.requires.forEach(visit);
    visiting.delete(key);
    visited.add(key);
  }
  Object.keys(QUESTS).forEach(visit);
  for (const g of Object.values(GATES)) {
    nat(g.minScore, "minScore"); nat(g.costTokens, "costTokens");
    if (g.requires.some(key => !QUESTS[key])) throw new TypeError("gate req");
  }
}
validateCatalog();

function createProgression({
  profileId = "player-1", sessionId = "garden-1",
  maxFacts = 256, maxCommands = 64
} = {}) {
  id(profileId, "profileId"); id(sessionId, "sessionId");
  nat(maxFacts, "maxFacts", 1, 4096);
  nat(maxCommands, "maxCommands", 1, 1024);
  let state = {
    profileId, sessionId, revision: 0, lastSeq: 0, lastTick: 0,
    score: 0, tokens: 0,
    progress: Object.fromEntries(Object.keys(QUESTS).map(key => [key, []])),
    claimed: [], unlocked: [], factReceipts: [], commandReceipts: []
  };
  function snapshot() { return frozen(clone(state)); }
  function answer(ok, code, notifications = [], extra = {}) {
    return frozen({ ok, code, revision: state.revision, notifications, ...extra });
  }
  function questStatus(key, s = state) {
    if (s.claimed.includes(key)) return "CLAIMED";
    const q = QUESTS[key];
    if (!q.requires.every(dep => s.claimed.includes(dep))) return "LOCKED";
    return s.progress[key].length >= q.target ? "READY" : "ACTIVE";
  }
  function gateReasons(key, s = state) {
    if (s.unlocked.includes(key)) return [];
    const g = GATES[key], reasons = [];
    for (const q of g.requires) {
      if (!s.claimed.includes(q)) reasons.push("QUEST:" + q);
    }
    if (s.score < g.minScore) reasons.push("SCORE:" + g.minScore);
    if (s.tokens < g.costTokens) reasons.push("TOKENS:" + g.costTokens);
    return reasons;
  }
  function view() {
    return frozen({
      revision: state.revision, score: state.score, tokens: state.tokens,
      quests: Object.keys(QUESTS).map(key => ({
        id: key, status: questStatus(key),
        done: state.progress[key].length, target: QUESTS[key].target
      })),
      gates: Object.keys(GATES).map(key => ({
        id: key, unlocked: state.unlocked.includes(key),
        reasons: gateReasons(key), costTokens: GATES[key].costTokens
      }))
    });
  }
  function fact(f) {
    exact(f, FACT_FIELDS);
    for (const key of ["profileId", "sessionId", "id", "objectId"]) id(f[key], key);
    nat(f.seq, "seq", 1); nat(f.tick, "tick");
    const objects = f.kind === "WATERED" ? WATER_IDS :
      f.kind === "SIGN_READ" ? SIGN_IDS : null;
    if (!objects || !objects.includes(f.objectId)) throw new TypeError("fact domain");
    if (f.profileId !== profileId || f.sessionId !== sessionId) {
      return answer(false, "WRONG_CONTEXT");
    }
    const sig = signature(f, FACT_FIELDS);
    const receipt = state.factReceipts.find(row => row.id === f.id);
    if (receipt) {
      return receipt.sig === sig
        ? answer(true, "DUPLICATE_FACT")
        : answer(false, "FACT_ID_CONFLICT");
    }
    if (f.seq !== state.lastSeq + 1) return answer(false, "FACT_GAP_OR_OLD");
    if (f.tick < state.lastTick) return answer(false, "TICK_REWIND");
    if (state.factReceipts.length >= maxFacts) return answer(false, "FACT_CAP");
    const next = clone(state), changed = [];
    for (const [key, q] of Object.entries(QUESTS)) {
      if (questStatus(key, state) === "ACTIVE" && q.eventKind === f.kind &&
          !next.progress[key].includes(f.objectId)) {
        next.progress[key].push(f.objectId);
        changed.push(key);
      }
    }
    next.lastSeq = f.seq;
    next.lastTick = f.tick;
    next.revision = add(state.revision, 1);
    next.factReceipts.push({ id: f.id, sig });
    state = next;
    return answer(true, changed.length ? "PROGRESSED" : "FACT_NO_PROGRESS", [], {
      changed
    });
  }
  function command(c) {
    exact(c, COMMAND_FIELDS);
    for (const key of ["profileId", "sessionId", "id", "target"]) id(c[key], key);
    nat(c.expectedRevision, "expectedRevision");
    if (!["CLAIM", "UNLOCK"].includes(c.kind)) throw new TypeError("command kind");
    const catalog = c.kind === "CLAIM" ? QUESTS : GATES;
    if (!Object.hasOwn(catalog, c.target)) throw new TypeError("target");
    if (c.profileId !== profileId || c.sessionId !== sessionId) {
      return answer(false, "WRONG_CONTEXT");
    }
    const sig = signature(c, COMMAND_FIELDS);
    const receipt = state.commandReceipts.find(row => row.id === c.id);
    if (receipt) {
      return receipt.sig === sig
        ? answer(true, "DUPLICATE_COMMAND", [], { previousCode: receipt.code })
        : answer(false, "COMMAND_ID_CONFLICT");
    }
    if (c.expectedRevision !== state.revision) return answer(false, "STALE_REVISION");
    if (c.kind === "CLAIM" && state.claimed.includes(c.target)) {
      return answer(true, "ALREADY_CLAIMED");
    }
    if (c.kind === "UNLOCK" && state.unlocked.includes(c.target)) {
      return answer(true, "ALREADY_UNLOCKED");
    }
    if (c.kind === "CLAIM" && questStatus(c.target) !== "READY") {
      return answer(false, "QUEST_NOT_READY");
    }
    if (c.kind === "UNLOCK" && gateReasons(c.target).length) {
      return answer(false, "GATE_LOCKED", [], { reasons: gateReasons(c.target) });
    }
    if (state.commandReceipts.length >= maxCommands) {
      return answer(false, "COMMAND_CAP");
    }
    const next = clone(state);
    let code;
    if (c.kind === "CLAIM") {
      const q = QUESTS[c.target];
      next.score = add(next.score, q.rewardScore);
      next.tokens = add(next.tokens, q.rewardTokens);
      next.claimed.push(c.target);
      code = "CLAIMED";
    } else {
      next.tokens -= GATES[c.target].costTokens;
      nat(next.tokens, "tokens after debit");
      next.unlocked.push(c.target);
      code = "UNLOCKED";
    }
    next.revision = add(state.revision, 1);
    next.commandReceipts.push({ id: c.id, sig, code });
    const note = {
      id: sessionId + ":" + c.id, kind: code, target: c.target,
      revision: next.revision
    };
    state = next;
    return answer(true, code, [note]);
  }
  return Object.freeze({ snapshot, view, fact, command });
}

let checks = 0;
function eq(a, b) { checks++; assert.deepStrictEqual(a, b); }
function yes(value) { checks++; assert.ok(value); }
function bad(fn) { checks++; assert.throws(fn); }
function feed(game, kind, objectId, tick = undefined, extra = {}) {
  const s = game.snapshot();
  return game.fact({
    profileId: s.profileId, sessionId: s.sessionId,
    id: "fact-" + (s.lastSeq + 1), seq: s.lastSeq + 1,
    tick: tick ?? s.lastTick + 1, kind, objectId, ...extra
  });
}
function issue(game, kind, target, commandId, extra = {}) {
  const s = game.snapshot();
  return game.command({
    profileId: s.profileId, sessionId: s.sessionId,
    id: commandId, expectedRevision: s.revision, kind, target, ...extra
  });
}
function firstReady(game) {
  for (const bed of WATER_IDS.slice(0, 3)) feed(game, "WATERED", bed);
}
const game = createProgression();
eq(game.view().quests.map(q => q.status), ["ACTIVE", "LOCKED"]);
eq(issue(game, "CLAIM", "first_beds", "early").code, "QUEST_NOT_READY");
eq(feed(game, "SIGN_READ", "sign-a").code, "FACT_NO_PROGRESS");
firstReady(game);
eq(game.view().quests[0].status, "READY");
eq(game.view().score, 0);
const beforeClaim = game.snapshot();
const claim = {
  profileId: "player-1", sessionId: "garden-1", id: "claim-first",
  expectedRevision: beforeClaim.revision, kind: "CLAIM", target: "first_beds"
};
eq(game.command(claim).code, "CLAIMED");
eq([game.view().score, game.view().tokens], [20, 2]);
const committed = game.snapshot();
const dup = game.command({ ...claim });
eq(dup.code, "DUPLICATE_COMMAND");
eq(dup.notifications, []);
eq(game.snapshot(), committed);
eq(game.command({ ...claim, target: "read_signs" }).code, "COMMAND_ID_CONFLICT");
eq(issue(game, "UNLOCK", "greenhouse", "open-greenhouse").code, "UNLOCKED");
eq([game.view().score, game.view().tokens], [20, 0]);
eq(game.view().quests[1].done, 0);
feed(game, "SIGN_READ", "sign-a");
feed(game, "SIGN_READ", "sign-b");
eq(issue(game, "CLAIM", "read_signs", "claim-signs").code, "CLAIMED");
eq([game.view().score, game.view().tokens], [50, 3]);
eq(issue(game, "UNLOCK", "pavilion", "open-pavilion").code, "UNLOCKED");
eq([game.view().score, game.view().tokens], [50, 0]);
const finalView = game.view();
const finalState = game.snapshot();
eq(issue(game, "CLAIM", "first_beds", "new-claim").code, "ALREADY_CLAIMED");
eq(issue(game, "UNLOCK", "pavilion", "new-open").code, "ALREADY_UNLOCKED");
eq(game.snapshot(), finalState);
bad(() => { game.snapshot().tokens = 999; });
bad(() => { QUESTS.first_beds.rewardScore = 999; });

const facts = createProgression();
const f = {
  profileId: "player-1", sessionId: "garden-1", id: "same",
  seq: 1, tick: 1, kind: "WATERED", objectId: "bed-a"
};
eq(facts.fact(f).code, "PROGRESSED");
const factState = facts.snapshot();
eq(facts.fact({ ...f }).code, "DUPLICATE_FACT");
eq(facts.snapshot(), factState);
eq(facts.fact({ ...f, objectId: "bed-b" }).code, "FACT_ID_CONFLICT");
eq(facts.fact({ ...f, id: "gap", seq: 3 }).code, "FACT_GAP_OR_OLD");
eq(facts.fact({ ...f, id: "rewind", seq: 2, tick: 0 }).code, "TICK_REWIND");
eq(facts.fact({ ...f, profileId: "other" }).code, "WRONG_CONTEXT");
eq(facts.snapshot(), factState);
eq(feed(facts, "WATERED", "bed-a").code, "FACT_NO_PROGRESS");
eq(facts.view().quests[0].done, 1);
bad(() => feed(facts, "WATERED", "missing-bed"));
bad(() => feed(facts, "WATERED", "bed-b", NaN));
bad(() => facts.fact({ ...f, extra: 1 }));
bad(() => add(Number.MAX_SAFE_INTEGER, 1));
bad(() => createProgression({ maxFacts: 0 }));

const stale = createProgression();
firstReady(stale);
const rev = stale.snapshot().revision;
feed(stale, "WATERED", "bed-d");
const staleState = stale.snapshot();
eq(issue(stale, "CLAIM", "first_beds", "stale", {
  expectedRevision: rev
}).code, "STALE_REVISION");
eq(stale.snapshot(), staleState);
eq(issue(stale, "CLAIM", "first_beds", "fresh").code, "CLAIMED");
eq(issue(stale, "UNLOCK", "pavilion", "too-early").code, "GATE_LOCKED");

const capped = createProgression({ maxFacts: 1 });
feed(capped, "WATERED", "bed-a");
const capState = capped.snapshot();
eq(feed(capped, "WATERED", "bed-b").code, "FACT_CAP");
eq(capped.snapshot(), capState);
eq(capped.fact(f).code, "FACT_GAP_OR_OLD");

const commandCap = createProgression({ maxCommands: 1 });
firstReady(commandCap);
issue(commandCap, "CLAIM", "first_beds", "one");
const capCommandState = commandCap.snapshot();
eq(issue(commandCap, "UNLOCK", "greenhouse", "two").code, "COMMAND_CAP");
eq(commandCap.snapshot(), capCommandState);

for (let run = 0; run < 80; run++) {
  const g = createProgression({ sessionId: "run-" + run });
  const order = run % 2 ? [...WATER_IDS].reverse() : [...WATER_IDS];
  for (const bed of order) {
    const s = g.snapshot();
    const event = {
      profileId: s.profileId, sessionId: s.sessionId,
      id: "event-" + s.lastSeq, seq: s.lastSeq + 1,
      tick: s.lastTick + 1, kind: "WATERED", objectId: bed
    };
    yes(g.fact(event).ok);
    const copy = g.snapshot();
    eq(g.fact(event).code, "DUPLICATE_FACT");
    eq(g.snapshot(), copy);
    yes(g.view().quests[0].done <= 3);
  }
  eq(issue(g, "CLAIM", "first_beds", "claim").code, "CLAIMED");
  for (let repeat = 0; repeat < 10; repeat++) {
    const before = g.snapshot();
    eq(issue(g, "CLAIM", "first_beds", "repeat-" + repeat).code,
      "ALREADY_CLAIMED");
    eq(g.snapshot(), before);
  }
  eq([g.view().score, g.view().tokens], [20, 2]);
  eq(issue(g, "UNLOCK", "greenhouse", "open").code, "UNLOCKED");
  eq([g.view().score, g.view().tokens], [20, 0]);
  feed(g, "SIGN_READ", "sign-a");
  feed(g, "SIGN_READ", "sign-a");
  eq(g.view().quests[1].done, 1);
  feed(g, "SIGN_READ", "sign-c");
  eq(issue(g, "CLAIM", "read_signs", "sign-claim").code, "CLAIMED");
  eq(issue(g, "UNLOCK", "pavilion", "pavilion-open").code, "UNLOCKED");
  eq([g.view().score, g.view().tokens], [50, 0]);
  eq(g.view().gates.map(gate => gate.unlocked), [true, true]);
}
console.log(JSON.stringify({ checks, finalView }, null, 2));

```

## 8. Đọc kết quả và kiểm tra điều mà chương trình thực sự bảo đảm

### 8.1. Output mong đợi

Dòng đầu của JSON báo `"checks": 3647`. View cuối có revision 10, điểm 50, phiếu 0, cả hai nhiệm vụ ở `CLAIMED` và cả hai khu ở `unlocked: true`. Các mục tiêu lần lượt là `3/3` và `2/2`.

Giá trị 3.647 là số lần wrapper khẳng định được gọi trong harness đã cho. Nó gồm các lần chạy lại độc lập, thứ tự tưới khác nhau, phát lại event và các kiểm tra giới hạn. Đây không phải số ca người dùng, số bản build hay một chỉ số chất lượng phổ quát.

Nếu sửa ví dụ, trước hết giải thích vì sao output phải đổi. Không cập nhật số mong đợi chỉ để làm kiểm thử xanh. Chẳng hạn, thay phần thưởng nhiệm vụ đầu từ 20 thành 25 có thể hợp lý, nhưng cần xét lại cả cổng có ngưỡng điểm, văn bản UI và bài tập sử dụng 20.

### 8.2. Không tăng điểm khi chỉ đủ mục tiêu

Sau ba luống hợp lệ, `questStatus` trả READY, nhưng `score` vẫn 0. Chỉ nhánh CLAIM trong `command` cấp điểm và phiếu.

Đây là một kiểm thử thiết kế quan trọng. Nếu hệ thống đã cộng 20 khi đủ ba luống rồi lại cộng 20 khi người chơi bấm nhận, bài kiểm thử READY có điểm 0 sẽ phát hiện lỗi. Nếu muốn auto-claim, hãy thay hợp đồng và kiểm thử cho nhất quán, không để cả hai đường cùng tồn tại.

Trong mô hình thật, gameplay và UI thường phát triển ở các thời điểm khác nhau. Một màn hình cũ có thể vẫn tự cộng điểm “cho tiện”. Bất biến hữu ích là **chỉ engine tiến trình được gán số dư và cờ đã nhận**; renderer không có API trực tiếp đặt những trường này.

### 8.3. Tính lặp an toàn có phạm vi

Lệnh nhận được phát lại cùng ID, cùng bối cảnh, cùng target và cùng revision gốc sẽ trả DUPLICATE_COMMAND. Không thêm thông báo và không đổi state. Điều này giúp một nút bị kích hoạt lặp không cấp lại phần thưởng.

Tuy nhiên:

- Chương trình chỉ nhớ receipt trong engine đang tồn tại.
- Không có file, cơ sở dữ liệu hay đồng bộ qua nhiều thiết bị.
- Một ID mới cho cùng nhiệm vụ vẫn không cấp hai lần nhờ cờ CLAIMED.
- Một ID cũ dùng với payload khác bị coi là xung đột, kể cả khi người gửi chỉ tự tính lại `expectedRevision`.
- Một lệnh bị từ chối chưa được giữ vào `commandReceipts`. Mô hình không dành chỗ ID cho các lần chưa commit.

Vì vậy client nên phân biệt **retry cùng lần yêu cầu** với **một quyết định mới sau refresh**. Retry giữ nguyên payload cũ. Quyết định mới sau khi đọc lại trạng thái dùng ID mới. Không tái chế một ID đã thành công cho một ý định khác.

Tính chất đó không phải “giao đúng một lần” qua mạng. Nó là việc áp dụng không lặp trong một phạm vi có danh tính và lịch sử còn nguyên. Ngay cả thông báo thành công cũng có thể bị thất lạc nếu engine commit xong nhưng lớp trình bày không nhận được kết quả.

### 8.4. Vì sao không có âm thanh trong receipt phát lại?

Mỗi commit thành công tạo một notification có ID từ session và command. Retry chính xác trả danh sách notification rỗng. Rebind UI dựa vào `view`, không phát lại toàn bộ hiệu ứng thưởng từ mọi cờ CLAIMED.

Cách này ưu tiên không làm phiền người chơi vì thông báo trùng. Nó không bảo đảm người chơi đã từng nghe hoặc đọc thông báo gốc. Muốn một hộp thư phần thưởng bền, cần một mô hình thông báo có trạng thái đọc, tuổi thọ, lưu và xác nhận riêng; không thể suy ra từ việc sound callback đã được gọi.

UI quan trọng phải còn xem được trạng thái hiện tại: “Đã nhận 20 điểm và 2 phiếu”, không chỉ một toast biến mất sau vài giây. Việc đóng bảng rồi mở lại không nên khiến điểm tăng thêm hoặc thông báo nhận thưởng lặp vô hạn.

### 8.5. Không đổi state khi từ chối

Các nhánh lỗi nghiệp vụ trả một kết quả, nhưng không đổi revision, score, tokens hay receipt. Các lỗi cấu trúc ném exception trước commit. Các phép cộng cũng chạy trên bản sao `next` trước khi gán state.

“Không đổi state” ở đây nghĩa là state của mô hình JS. Nó không có nghĩa thế giới engine, kho vật phẩm, âm thanh và dữ liệu lưu đã có rollback chung. Nếu bạn phát một hạt giống thật trong scene trước commit, rồi commit thất bại, chương trình không tự thu hồi hạt giống đó.

Phần thưởng ngoài aggregate nên được thiết kế thành dữ liệu cùng commit, hoặc một công việc có ID ổn định và trạng thái xử lý để thử lại an toàn. Nếu một kho ngoài chỉ nhận lời gọi `addItem` không có kiểm tra hay receipt, demo này không biến nó thành kho có giao dịch.

### 8.6. Kiểm thử thuộc tính thay vì chỉ một đường thành công

Vòng 80 phiên không phải thử ngẫu nhiên không kiểm soát. Nó đổi thứ tự luống theo hai cách cố định, phát lại từng event, nhấn nhận lặp và kiểm tra tiến độ không vượt ngưỡng. Người khác chạy lại sẽ có cùng dữ kiện.

Những thuộc tính nên mở rộng là:

- Tưới cùng một luống nhiều lần không làm tăng số luống duy nhất.
- Đảo thứ tự các luống không đổi tổng thưởng cuối khi mọi điều kiện tương đương.
- Retry chính xác không đổi state.
- Lệnh lỗi không làm hụt phiếu.
- Mở một khu không làm giảm điểm thành tích.
- Việc tạo view không làm thay đổi mô hình.
- Hai engine mới không chia sẻ tập tiến độ runtime.
- Các sự kiện khóa không được tính hồi tố dưới hợp đồng đã chọn.
- Hết ngân sách được báo rõ, không giả vờ đã tiếp nhận.
- Mọi trạng thái đã nhận đều có số dư tương ứng với một đường commit hợp lệ.

Một bộ thử hữu hạn không chứng minh không có lỗi với mọi chương trình mở rộng. Nó cho biết các hợp đồng nêu trên đúng với dữ kiện đã kiểm tra. Nếu thêm nhiệm vụ lặp, lựa chọn phần thưởng hoặc tiêu vật phẩm, miền trạng thái đổi và bộ thử cũng phải đổi.

## 9. Từ mô hình bộ nhớ sang vòng đời của một trò chơi

### 9.1. Catalog, state và view có tuổi thọ khác nhau

**Catalog** là nội dung thiết kế: ID nhiệm vụ, ngưỡng, phần thưởng, điều kiện khu. **State** là tiến trình một người chơi hoặc một lượt. **View** là phép chiếu có thể tái tạo từ state và chính sách công khai.

Nếu đặt `claimed = true` vào asset catalog dùng chung, hai instance có thể nhìn thấy tiến trình của nhau. Trong Godot, Resource là container dữ liệu và tài nguyên nạp lại có thể được chia sẻ trong bộ nhớ; cần tách rõ dữ liệu dùng chung và dữ liệu runtime riêng. [Godot 4.5: Resources](https://docs.godotengine.org/en/4.5/tutorials/scripting/resources.html).

Tương tự, một ScriptableObject hoặc một đối tượng dữ liệu dùng chung trong engine khác không tự là hồ sơ người chơi. Không dựa vào tên file “PlayerData” để suy ra nó có đúng tuổi thọ.

Khi UI đóng, chỉ view và subscription của nó kết thúc. Không xóa state nhiệm vụ vì node danh sách nhiệm vụ bị hủy. Khi đổi màn, quyết định rõ tiến trình nào cần giữ và state nào thuộc riêng màn cũ.

### 9.2. Một chủ thể quản lý rộng không phải một biến toàn cục tùy ý

Có thể dùng một đối tượng chủ phiên chơi để giữ engine tiến trình. Trong Godot, Autoload là một lựa chọn cho dữ liệu cần qua nhiều scene, nhưng không tự ngăn người phát triển tạo thêm instance. [Godot 4.5: Singletons (Autoload)](https://docs.godotengine.org/en/4.5/tutorials/scripting/singletons_autoload.html).

Việc đặt tên `ProgressionManager` không đủ. Hãy quy định:

- Thành phần nào tạo instance?
- Instance thuộc hồ sơ và session nào?
- Ai có quyền gọi cổng fact?
- Ai có thể gửi command?
- Ai chỉ được đọc view?
- Khi đổi hồ sơ, subscription cũ được hủy bằng cách nào?
- Kết quả bất đồng bộ thuộc phiên cũ sẽ bị từ chối ở đâu?

Tài liệu Godot cũng chỉ ra đánh đổi của global state và khuyến khích giữ phạm vi sở hữu phù hợp; hệ thống quest có thể có phạm vi rộng nhưng nên tự quản dữ liệu của chính nó, không tùy tiện sửa state của mọi node khác. [Godot: Autoloads versus regular nodes](https://docs.godotengine.org/en/4.5/tutorials/best_practices/autoloads_versus_internal_nodes.html).

Một adapter hợp lý biến sự kiện “luống đã được mô phỏng tưới” thành fact có ID ổn định. Adapter không được làm cổng để mọi widget tự gửi fact nhằm làm thanh tiến độ chạy cho đẹp.

### 9.3. Trình tự mỗi tick và nguy cơ từ callback

Một thứ tự đơn giản trong trò chơi một người là:

1. Đọc input thành ý định.
2. Mô phỏng hành động, kiểm tra mục tiêu thế giới.
3. Commit thay đổi thế giới.
4. Tạo các fact đã xác nhận theo thứ tự nguồn.
5. Áp dụng các fact vào tiến trình.
6. Xử lý command UI trên trạng thái đã biết.
7. Chiếu view và phát yêu cầu trình bày.

Đây là một hợp đồng đề xuất, không phải thứ tự bắt buộc cho mọi engine. Nếu muốn xử lý command trước fact trong cùng tick, phải ghi rõ và kiểm tra trạng thái biên. Đừng để thứ tự ngẫu nhiên của các signal quyết định người chơi có nhận thưởng được không.

Đặc biệt tránh callback vừa phát thông báo vừa gọi ngược command thay đổi state. Chương trình bài học không có reentrant callbacks. Trong engine, dùng một hàng lệnh hoặc một ranh giới tick có quyền ghi sẽ dễ kiểm soát hơn. Phát signal sau commit cũng cần hạn chế observer làm thay đổi mô hình ngay trong cùng vòng phát.

### 9.4. Chuyển phiên không phải quên tiến trình

`createProgression()` luôn tạo tiến trình mới. Tạo lại nó sau đổi scene sẽ đặt score về 0 và các nhiệm vụ trở lại từ đầu. Đó là hành vi rõ của demo, không phải hỗ trợ tiếp tục chơi.

Một triển khai tiếp tục hồ sơ cần nạp một snapshot đã kiểm tra với:

- Định danh hồ sơ và phiên bản schema.
- Phiên bản nội dung hoặc quy tắc tương thích.
- Các nhiệm vụ đã nhận và nội dung đã mở.
- Số dư theo đơn vị.
- Bằng chứng đang dùng cho mục tiêu chưa nhận.
- Quy tắc giữ receipt hoặc một cơ chế thay thế có cùng thời hạn đảm bảo retry.

Đổi `sessionId` nhưng mang `claimed` và số dư từ dữ liệu không nhất quán vào sẽ không tự sửa được tiến trình. Nếu chỉ phục hồi score mà quên claimed, người chơi có thể nhận thêm thưởng. Nếu chỉ phục hồi claimed mà mất score, điều kiện khu có thể khóa vô lý.

Bài này không triển khai hàm import state. Việc không có một hàm “load JSON bất kỳ” là có chủ ý: kiểm tra save cần đặc tả sâu hơn là gọi `JSON.parse`.

### 9.5. RAM, serialize và lưu bền là ba mức khác nhau

Một lần gán `state = next` trong JavaScript không phải ghi đĩa. `JSON.stringify(state)` cũng chỉ tạo văn bản trong bộ nhớ. Ngay cả một lời gọi ghi file trả về thành công cũng chưa mô tả đầy đủ phục hồi sau mất điện, đồng bộ nhiều thiết bị hay xung đột phiên bản.

Khi học tích hợp lưu, hãy bắt đầu từ việc xác định đối tượng và trường nào thật sự cần giữ. Tài liệu lưu trò chơi của Godot hướng dẫn đánh dấu các đối tượng cần lưu và chuyển dữ liệu sang cấu trúc có thể serialize; đây là một điểm bắt đầu, không phải lời chứng minh giao dịch thưởng của bài đã bền. [Godot 4.5: Saving games](https://docs.godotengine.org/en/4.5/tutorials/io/saving_games.html).

Một kết quả chính xác nên nói: “Phần thưởng đã commit trong phiên hiện tại; trạng thái lưu bền đang chờ xác nhận” nếu đó là kiến trúc thật. Không hiện chữ “Đã lưu” chỉ vì hiệu ứng nhận thưởng đã chạy.

### 9.6. Không dùng khóa gameplay làm giấy phép trả phí

Các gate trong bài là luật trong một trò chơi hư cấu, chẳng hạn mở khu nhà kính nhờ nhiệm vụ. Chúng không đại diện quyền mua nội dung, giấy phép nền tảng hoặc giao dịch tiền thật.

Nếu dự án có nội dung trả phí, quyền sở hữu phải dựa vào nguồn xác nhận thích hợp và hợp đồng của dịch vụ. Không thay `unlocked.push` trong client rồi coi là đã giải quyết entitlement. Bài không cung cấp phương thức vượt khóa trả phí hay xác thực giao dịch bên ngoài.

## 10. Trình bày tiến trình để người chơi hiểu và điều khiển được

### 10.1. Một hàng nhiệm vụ nên trả lời bốn câu

Ví dụ:

> **Chăm ba luống**  
> Đã tưới 3/3 luống khác nhau.  
> Nhận: 20 điểm thành tích + 2 phiếu chăm vườn.  
> **[Nhận thưởng]**

Sau commit:

> **Chăm ba luống — Đã nhận thưởng**  
> 20 điểm thành tích và 2 phiếu đã được cộng trong phiên này.

Sau khi tiêu 2 phiếu mở nhà kính, dòng nhiệm vụ vẫn là đã nhận; số dư hiện tại ở HUD là 0. Đừng viết câu “Bạn có 2 phiếu” vào mô tả lịch sử phần thưởng nếu nó bị hiểu là số dư hiện tại.

Với nhiệm vụ đang khóa, hiển thị điều kiện công khai và cách bắt đầu. Với READY, không chỉ đổi màu xanh; dùng nhãn trạng thái và hành động cụ thể. Với CLAIMED, giữ cách xem kết quả mà không phát lại hiệu ứng nhận.

### 10.2. View không tự suy ra thành công từ animation

Khi người chơi bấm nhận:

1. Nút có thể hiển thị đang xử lý để hạn chế gửi thêm.
2. UI giữ ID và payload của lần yêu cầu.
3. Engine trả kết quả đã commit hoặc từ chối.
4. UI đọc view hiện tại để vẽ số.
5. Một notification mới có thể tạo phản hồi một lần.

Nếu chưa có xác nhận, đừng tự cộng điểm rồi trừ ngược khi thất bại trừ khi đã thiết kế rõ UI dự đoán. Trong game nhỏ, ưu tiên UI trung thực đơn giản thường tốt hơn một luồng dự đoán khó sửa.

Vô hiệu hóa nút không thay cho kiểm tra ở engine. Người dùng có thể gửi từ tay cầm, một binding thứ hai hoặc một callback cũ; kiểm tra claim vẫn phải bảo vệ được trạng thái.

### 10.3. Phản hồi có ngữ nghĩa, không chỉ màu hoặc âm thanh

“Nhận thưởng thành công” cần có biểu đạt đọc được, số mới và cờ trạng thái. Âm thanh là tín hiệu bổ sung; người chơi tắt âm vẫn hiểu. Không buộc người chơi phải phân biệt hai màu để biết nhiệm vụ đang READY hay CLAIMED.

Khi người chơi không nhìn màn hình, thông tin cần thiết còn đòi một đường trình bày không thị giác phù hợp với nền tảng. Một dòng text nằm trong scene không tự là narration hoặc có thể được trình đọc màn hình truy cập.

Demo không render chữ, không chạy input thiết bị, không đo độ tương phản và không thực hiện thử nghiệm với người chơi. Các yêu cầu trên là phần việc tích hợp và xác minh, không phải chứng nhận accessibility từ kết quả Node.

### 10.4. Khi lệnh bị từ chối, giữ đường đi tiếp

Một số phản hồi thực dụng:

| Mã nội bộ | Cách giải thích theo hành động |
| --- | --- |
| QUEST_NOT_READY | “Còn 1 luống chưa được tính. Mỗi luống chỉ tính một lần.” |
| STALE_REVISION | “Thông tin đã thay đổi. Bảng nhiệm vụ đã được cập nhật.” |
| GATE_LOCKED vì thiếu phiếu | “Cần 3 phiếu chăm vườn; hiện có 1.” |
| WRONG_CONTEXT | “Bạn đã đổi lượt chơi. Hãy mở lại bảng nhiệm vụ.” |
| FACT_CAP | Không đổ lỗi cho người chơi; báo hệ thống chưa ghi nhận và không tăng UI giả |
| ALREADY_CLAIMED | Giữ trạng thái đã nhận, không báo thất bại nghiêm trọng |
| DUPLICATE_COMMAND | Không thông báo thêm nếu lần thành công đã được trình bày |

Các câu chỉ là mẫu, cần bản địa hóa và kiểm thử trong bối cảnh thật. Thông điệp nội bộ không nên lộ dữ liệu người chơi khác hoặc những nhiệm vụ bí mật mà thiết kế chưa cho phép hiển thị.

## 11. Lỗi thường gặp và cách sửa

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra và sửa |
| --- | --- | --- |
| Tưới một luống ba lần là xong | Bộ đếm tăng trên mọi callback | Kiểm tra tập object ID, thử ba event khác ID nhưng cùng luống |
| Đủ 3/3 được cộng điểm, bấm nhận cộng thêm | Hai đường cấp thưởng cùng hoạt động | Chọn auto-claim hoặc explicit claim; chỉ một chủ thể ghi số dư |
| Bấm nhận nhanh cấp hai lần | Cờ claimed cập nhật sau hiệu ứng hoặc sau I/O | Chuẩn bị số dư và cờ trong một bản next rồi commit cùng nhau |
| Mở khu xong bị khóa lại | Đang suy ra unlocked từ số dư sau chi | Ghi sự thật đã mở và chỉ kiểm tra chi phí trước commit |
| Sau đổi màn, điểm về 0 | State sống trong node UI hoặc scene cũ | Đưa chủ sở hữu tới tuổi thọ phù hợp; đừng nhầm với lưu bền |
| Người chơi khác có nhiệm vụ đã nhận | Runtime state đặt trong catalog dùng chung | Tách cấu hình và state từng instance/hồ sơ |
| Lệnh retry báo stale dù đã thành công | Kiểm tra revision trước receipt | Với ID thành công, xác minh payload rồi trả kết quả phát lại |
| Retry cùng ID bỗng xung đột | UI tự thay expectedRevision trong payload cũ | Giữ nguyên retry; sau refresh tạo một command ID mới |
| Nhiệm vụ khóa không bao giờ làm được | Mục tiêu duy nhất đã bị tiêu trước lúc hoạt động | Chốt hồi tố/khôi phục hoặc đổi mục tiêu; kiểm tra khả năng đạt được |
| Điểm thành tích giảm sau mở khu | Dùng một biến cho tiền và thành tích | Tách score khỏi tokens và thử một trace chi tiêu |
| UI tăng điểm sau khi mở lại bảng | UI phát lại event lịch sử thay vì đọc state | Chiếu giá trị tuyệt đối từ view; thông báo có vòng đời riêng |
| Giao cùng event ID nhưng payload khác vẫn tính | Chỉ nhớ ID, không kiểm tra nội dung | Giữ dấu vết payload chuẩn hóa và từ chối xung đột |
| Hết bộ nhớ khi chơi lâu | Receipt hoặc log không có chiến lược tuổi thọ | Đặt cap minh bạch; thiết kế snapshot/retention trước khi cắt lịch sử |
| Thỉnh thoảng mất phiếu nhưng khu chưa mở | Hai thao tác trừ/mở có commit khác nhau | Kiểm thử lỗi trước commit, stage cả hai vào cùng aggregate |
| Ghi “đã lưu” nhưng mở lại app mất thưởng | Đang coi RAM hay serialize là lưu bền | Tách xác nhận phiên chơi và xác nhận lưu, thêm hợp đồng phục hồi |
| Mọi kiểm thử xanh nhưng người chơi vẫn lạc | Chỉ kiểm tra điều kiện số, không kiểm tra giao diện | Kiểm tra lời giải thích, focus, đường nhận và trải nghiệm trong build |

Lỗi cuối đặc biệt quan trọng: tính đúng của phép tính không chứng minh ý nghĩa người chơi hiểu. Ngược lại, một UI đẹp cũng không che được lỗi giao dịch.

## 12. Bài thực hành

Mỗi bài sau độc lập. Trừ khi đề nói khác, tạo một `createProgression()` mới với catalog và giới hạn mặc định; dùng `feed`, `issue` trong chương trình để tự tái hiện. Các tick do helper tăng tuần tự. Không cộng dồn trạng thái giữa các bài.

### Bài 1 — Sự kiện khác nhau, đối tượng trùng nhau

Bắt đầu từ tiến trình mới. Gửi lần lượt WATERED cho `bed-a, bed-a, bed-b, bed-b, bed-c`, mỗi lần là event ID và seq mới.

1. Sau năm event, ghi `done`, status, score, tokens, revision và lastSeq.
2. Gửi CLAIM nhiệm vụ đầu với ID `claim-1` ở revision hiện tại.
3. Giao lại chính xác payload CLAIM vừa thành công.
4. Gửi một CLAIM mới cùng nhiệm vụ bằng ID `claim-2`, expectedRevision hiện tại.
5. Ghi tổng thưởng và revision cuối. Giải thích vì sao hai lớp chống lặp đều cần.

Đầu ra cần có là một bảng năm bước cùng hai snapshot số dư trước và sau claim. Không chỉ nêu “không bị trùng”.

### Bài 2 — Không hồi tố nhưng không làm nhiệm vụ mắc kẹt

Tiến trình mới:

- Đọc sign-a, sign-b trước.
- Tưới bed-a, bed-b, bed-c rồi nhận nhiệm vụ đầu.
- Đọc sign-a, sign-a, sign-b bằng ba event mới.
- Nhận nhiệm vụ đọc biển.
- Mở greenhouse rồi pavilion.

Tính done của nhiệm vụ đọc biển ngay sau khi nhận nhiệm vụ đầu; sau hai lần đọc sign-a; và ngay trước claim nhiệm vụ đọc biển. Tính score, tokens và revision ngay sau hai claim và sau hai lần mở.

Sau đó thay giả định: mỗi biển chỉ được đọc một lần trong đời màn và đã biến mất sau khi đọc sớm. Mã hiện tại còn bảo đảm hoàn thành không? Nêu một cách sửa thiết kế và loại kiểm thử cần thêm.

### Bài 3 — Một UI cũ và một retry không được sửa payload

Tiến trình mới được tưới bed-a, bed-b, bed-c, nên READY ở revision 3. UI lưu một lệnh `claim-old` với expectedRevision 3. Trước khi gửi lệnh đó, mô phỏng tưới bed-d, khiến revision tăng.

1. Dự đoán kết quả `claim-old`; so sánh state trước và sau.
2. UI đọc lại rồi tạo `claim-fresh` với expectedRevision mới. Dự đoán kết quả và revision.
3. Giao lại chính xác `claim-fresh`.
4. Gửi lại ID `claim-fresh`, nhưng đổi expectedRevision thành revision hiện tại sau thành công.
5. Giải thích sự khác nhau giữa bước 3 và 4. Có nên tự sửa payload của một lần retry không?

Đầu ra phải nêu các mã và số dư, không chỉ mô tả chung về race condition.

### Bài 4 — Khả năng đạt được không chỉ là tổng tiền

Tiến trình mới: tưới đủ ba luống, nhận nhiệm vụ đầu. Thử mở pavilion ngay, sau đó mở greenhouse. Đọc hai biển khác nhau, nhận nhiệm vụ đọc biển, cuối cùng mở pavilion.

1. Liệt kê mọi lý do pavilion chưa mở được ở lần thử sớm.
2. Tính số dư sau mỗi commit và điểm cuối.
3. So sánh với thứ tự: nhận cả hai nhiệm vụ trước, mở pavilion trước, greenhouse sau. Catalog mẫu có cho phép không?
4. Nếu đổi chi phí pavilion thành 4, mọi khu riêng lẻ vẫn có thể mở khi đã có tổng 5 phiếu. Có thể mở cả hai khu mà không thêm nguồn phiếu không? Nêu vì sao kiểm tra ngưỡng từng khu riêng lẻ chưa đủ.

Không thực sự sửa catalog đóng băng của chương trình để làm phần 4; đó là một ca thiết kế độc lập với tổng thưởng 5, chi phí greenhouse 2, pavilion 4.

### Bài 5 — Ngân sách lịch sử là một điều kiện của mô hình

Xét ba engine độc lập:

- A: `maxFacts: 3`, còn lại mặc định.
- B: `maxCommands: 1`, còn lại mặc định.
- C: giới hạn được bạn chọn cho đúng trace chính ở mục 6, gồm một event đọc biển sớm, ba luống, hai biển sau khi hoạt động và bốn commit command.

Với A, tưới đủ ba luống và claim nhiệm vụ đầu, rồi đọc sign-a. Với B, tưới đủ ba luống, claim nhiệm vụ đầu, rồi mở greenhouse.

Hãy ghi kết quả event/lệnh cuối, state có thay đổi không, và giới hạn tối thiểu về số receipt cần có cho C nếu chỉ có các event mới nêu trong đề. Retry chính xác có tiêu thêm slot receipt không? Event mới nhưng không tăng tiến độ có tiêu slot không? Vì sao không được giải quyết cap bằng cách xóa claimed rồi tạo lại engine?

### Bài 6 — Tự dựng kiểm thử exception trước commit

Viết một hàm thuần `stageReward(s, questId, reward, injectFailure)`. Dữ liệu đầu vào mẫu là:

- `s = { revision: 7, score: 20, tokens: 0, ready: ["read_signs"], claimed: [] }`.
- `questId = "read_signs"`.
- `reward = { score: 30, tokens: 3 }`.
- Mọi con số là số nguyên an toàn không âm.
- Nếu nhiệm vụ đã claimed, trả một bản sao không đổi.
- Nếu không ready, ném lỗi.
- Nếu hợp lệ, trả bản sao mới: tăng score/tokens, thêm claimed, tăng revision một.
- Nếu `injectFailure` là true, ném lỗi **sau khi chuẩn bị bản sao nhưng trước khi trả kết quả**.

Bên gọi chỉ gán `live = stageReward(...)` sau khi hàm trả thành công. Viết kiểm thử cho lỗi được tiêm, thành công, nhận lại và phần thưởng âm. Chứng minh `live` không đổi trong các đường ném lỗi.

Đây là một kiểm thử mô hình nhỏ, không phải giả lập mất điện, filesystem hay giao dịch cơ sở dữ liệu. Đáp án cần giữ ranh giới đó.

<details>
<summary>Tự đối chiếu sáu bài tập</summary>

**Bài 1.** Sau năm event, `done = 3`, status READY, score 0, tokens 0, revision 5 và lastSeq 5. Hai event tưới lặp vẫn là hai sự kiện nguồn mới được chấp nhận nên revision tăng, nhưng không thêm đối tượng mục tiêu. Claim đầu đưa score lên 20, tokens 2, revision 6. Retry đúng trả DUPLICATE_COMMAND, không đổi state và notification rỗng. Lệnh ID mới trả ALREADY_CLAIMED, state vẫn revision 6. Chống giao lại event không thay được quy tắc “luống khác nhau”; cờ claimed cũng bảo vệ khi ID lệnh khác.

Bảng năm event trước claim (mọi hàng đều có score 0 và tokens 0):

| Event mới | Luống | done sau event | Status | Revision / lastSeq |
| --- | --- | --- | --- | --- |
| 1 | bed-a | 1 | ACTIVE | 1 / 1 |
| 2 | bed-a | 1 | ACTIVE | 2 / 2 |
| 3 | bed-b | 2 | ACTIVE | 3 / 3 |
| 4 | bed-b | 2 | ACTIVE | 4 / 4 |
| 5 | bed-c | 3 | READY | 5 / 5 |

Snapshot số dư trước claim là `(score=0, tokens=0)`; sau claim là `(20, 2)`. Cả retry chính xác lẫn claim ID mới đều giữ `(20, 2)`, nhưng lần đầu trả `DUPLICATE_COMMAND`, lần sau trả `ALREADY_CLAIMED`.

**Bài 2.** Hai event đọc sớm tiêu seq 1–2 nhưng không tăng nhiệm vụ đang khóa. Ba luống tiêu seq 3–5; claim đầu ở revision 6, score 20, tokens 2. Ngay sau đó nhiệm vụ đọc biển có done 0. Đọc sign-a lần mới thứ nhất có done 1; lần thứ hai vẫn 1 nhưng revision tiếp tục tăng. Đọc sign-b có done 2, READY ở revision 9. Claim đọc biển đưa revision 10, score 50, tokens 5. Mở greenhouse: revision 11, tokens 3. Mở pavilion: revision 12, tokens 0, score vẫn 50. Với biển biến mất sau đọc sớm, không còn bảo đảm hoàn thành. Có thể tính mục tiêu từ trạng thái “đã đọc” khi kích hoạt hoặc cho biển xem lại; cần kiểm thử đường đọc sớm rồi kích hoạt, không chỉ đường tiêu chuẩn.

**Bài 3.** Event tưới bed-d sau READY không tăng done quá 3 nhưng được chấp nhận, làm revision lên 4. `claim-old` trả STALE_REVISION, không đổi state, score và tokens vẫn 0. `claim-fresh` với expectedRevision 4 thành công: revision 5, score 20, tokens 2. Retry giữ nguyên payload trả DUPLICATE_COMMAND. Cùng ID nhưng đổi expectedRevision sang 5 trả COMMAND_ID_CONFLICT vì fingerprint không còn khớp. Retry không phải cơ hội chỉnh payload; sau khi quyết định lại dùng một ID mới.

**Bài 4.** Sau claim đầu: score 20, tokens 2. Lần pavilion sớm thiếu `read_signs`, thiếu score 50 và thiếu tokens 3; không trừ gì. Greenhouse mở đưa tokens về 0, score vẫn 20. Sau hai biển và claim sau: score 50, tokens 3. Pavilion mở đưa tokens 0, score vẫn 50. Thứ tự ngược cũng hợp lệ: sau hai claim có 5 phiếu, pavilion dùng 3 còn 2, greenhouse dùng 2 còn 0. Nếu pavilion tốn 4, tổng chi phí bắt buộc là 6 lớn hơn tổng thưởng 5; từng khu riêng lẻ có thể mở nhưng cả hai không thể cùng mở với nguồn đã cho. Không có chu trình đồ thị vẫn có thể thiếu tài nguyên.

**Bài 5.** A nhận đủ ba fact, claim vẫn làm được vì dùng ngân sách command riêng. Event sign-a mới bị FACT_CAP, state không đổi; nhiệm vụ sau không tiến triển thêm trong engine này. B nhận claim đầu thành công; lệnh greenhouse tiếp theo trả COMMAND_CAP, không mất 2 phiếu và khu vẫn chưa mở. Trace C cần tối thiểu sáu fact receipt và bốn command receipt: event sớm vẫn được giữ dù không tăng quest. Retry chính xác không dùng thêm slot, nhưng event ID mới/no-progress thì có. Tạo engine mới sẽ khởi tạo tiến trình trắng, không phải cắt lịch sử an toàn; xóa claimed còn phá tính không cấp lặp. Giải pháp cho trò chơi dài cần retention/snapshot/phạm vi nguồn và import đã kiểm tra, chưa có trong demo.

**Bài 6.** Một đáp án độc lập có thể chạy trên Node:

```javascript
"use strict";
const assert = require("node:assert/strict");

function stageReward(s, questId, reward, injectFailure = false) {
  const integer = n => {
    if (!Number.isSafeInteger(n) || n < 0) throw new RangeError("integer");
    return n;
  };
  integer(s.revision); integer(s.score); integer(s.tokens);
  integer(reward.score); integer(reward.tokens);
  if (s.claimed.includes(questId)) return structuredClone(s);
  if (!s.ready.includes(questId)) throw new Error("not ready");
  const next = structuredClone(s);
  next.score = integer(s.score + reward.score);
  next.tokens = integer(s.tokens + reward.tokens);
  next.revision = integer(s.revision + 1);
  next.claimed.push(questId);
  if (injectFailure) throw new Error("before commit");
  return next;
}

let live = {
  revision: 7, score: 20, tokens: 0,
  ready: ["read_signs"], claimed: []
};
const before = structuredClone(live);
assert.throws(() => {
  live = stageReward(live, "read_signs", { score: 30, tokens: 3 }, true);
});
assert.deepStrictEqual(live, before);
live = stageReward(live, "read_signs", { score: 30, tokens: 3 });
assert.deepStrictEqual(
  [live.revision, live.score, live.tokens, live.claimed],
  [8, 50, 3, ["read_signs"]]
);
const committed = structuredClone(live);
live = stageReward(live, "read_signs", { score: 30, tokens: 3 });
assert.deepStrictEqual(live, committed);
assert.throws(() => {
  live = stageReward(live, "read_signs", { score: -1, tokens: 3 });
});
assert.deepStrictEqual(live, committed);
console.log("stageReward checks passed");
```

Hàm trên giả định cấu trúc state/reward đã đúng như đề, chỉ kiểm tra miền số và điều kiện nhiệm vụ. Nó không phải bộ import JSON tổng quát. Điểm quan trọng là đầu vào không bị sửa; nếu có exception, phép gán bên gọi chưa xảy ra. Nếu thay bằng `s.score += reward.score` trước khi kiểm tra phần còn lại, kiểm thử không đổi state sẽ bắt lỗi. Không suy từ đó rằng ghi file hoặc cấp vật phẩm ở engine khác cũng rollback tự động.

</details>

## 13. Câu hỏi tự kiểm tra

1. Vì sao điểm thành tích và số phiếu chi tiêu không nên là một trường nếu cửa có ngưỡng thành tích?
2. Một nhiệm vụ READY khác nhiệm vụ CLAIMED ở thời điểm nào và ở dữ liệu nào?
3. Cùng luống, event ID mới có phải là phát lại giao thông điệp không? Có được tính thêm tiến độ không?
4. Vì sao retry lệnh đã commit phải giữ expectedRevision gốc, trong khi một quyết định mới sau refresh nên có ID mới?
5. Nếu không có chu trình nhiệm vụ, liệu đã chứng minh được mọi khu bắt buộc đều mở được chưa?
6. Vì sao một receipt sau commit không chứng minh người chơi đã đọc hoặc nghe thông báo?
7. Khi nhận một fact sai phiên hoặc có khoảng trống seq, UI có được tự cộng tiến độ chờ đồng bộ sau không?
8. Các thử nghiệm trong bài đã xác minh phần nào, và chưa xác minh phần nào của việc lưu trò chơi?

Khi tự trả lời, hãy dùng một trace có số liệu thay vì một khẩu hiệu. Ví dụ, “tách dữ liệu cho sạch” chưa giải thích được vì sao chi 2 phiếu không nên làm điểm thành tích từ 20 về 18.

<details>
<summary>Đáp án gợi ý tám câu hỏi tự kiểm tra</summary>

1. **Điểm và phiếu có ý nghĩa khác nhau.** Score ghi thành tích, tokens biểu diễn khả năng chi trả hiện tại. Claim đầu tạo 20 điểm và 2 phiếu; chi 2 phiếu mở greenhouse phải giữ score 20, nếu không ngưỡng thành tích có thể bị phá chỉ vì mua một khu.
2. **READY chưa có thưởng đã commit.** Ba luống khác nhau tạo READY với score 0 và tokens 0. CLAIM hợp lệ mới thêm claimed cùng số dư `(20, 2)` trong bản next, rồi đổi state; một nhãn “Hoàn thành” không đủ phân biệt hai thời điểm ấy.
3. **Event mới không phải bản giao lại của event cũ.** Nó có thể biểu diễn một lần tưới thật khác nên tiêu seq và receipt mới; nhưng tập ID luống đã có bed-a nên done không tăng. Tính duy nhất của nguồn thông điệp và tính duy nhất của mục tiêu phải được kiểm tra riêng.
4. **Retry giữ danh tính của lần yêu cầu cũ.** Receipt so toàn bộ payload trước revision; giữ expectedRevision gốc giúp nhận ra commit đã thành công. Sửa nó dưới cùng ID tạo `COMMAND_ID_CONFLICT`; quyết định lại sau refresh dùng ID mới, nhưng vẫn chịu cờ claimed để không cấp lần hai.
5. **Chưa đủ.** Đồ thị không chu trình chỉ loại một loại tự khóa; nó chưa kiểm tra vật phẩm đã biến mất hoặc nguồn tài nguyên. Tổng thưởng 5 phiếu không đủ mở hai khu có tổng chi phí 6, dù mỗi khu riêng lẻ đều có thể trả được.
6. **Receipt xác nhận mô hình đã commit, không xác nhận nhận thức.** Notification có thể không tới renderer hoặc người chơi có thể không đọc. View hiện tại phải còn xem lại được; đường narration hoặc hộp thư bền cần hợp đồng và thử nghiệm riêng.
7. **Không tự cộng.** `WRONG_CONTEXT` hoặc khoảng trống seq nghĩa là fact chưa được mô hình chấp nhận. UI giữ giá trị từ view đã xác nhận và yêu cầu tích hợp giải quyết bối cảnh/thứ tự; đoán số rồi “đồng bộ sau” sẽ tạo tiến độ không có bằng chứng.
8. **Kiểm thử xác minh các trace và bất biến trong RAM.** Nó kiểm tra thưởng một lần, số dư, điều kiện, retry, cap và từ chối không đổi state. Nó không thực hiện ghi đĩa/cloud, khôi phục sau mất điện, mạng có thẩm quyền, entitlement, engine/UI hay thử nghiệm với người chơi; serialize và output Node không chứng minh các phần ấy.

</details>

## 14. Một quy trình áp dụng vào nguyên mẫu

Trước tiên chỉ chọn một nhiệm vụ, một nguồn sự kiện và một phần thưởng trong gameplay không có giao dịch ngoài. Viết hợp đồng bằng bảng, bao gồm một trường hợp lặp và một trường hợp UI cũ. Đừng bắt đầu bằng một quest editor tổng quát có hàng chục loại điều kiện.

Tiếp theo xây engine bộ nhớ và một view văn bản. Chạy trace từ đầu tới cuối, ghi lại event/command/commit chứ không chỉ ảnh thanh tiến độ. Kiểm tra sau mọi từ chối rằng số dư không đổi. Dùng test nhận lại bằng ID mới để chắc chắn tính không cấp lặp không chỉ dựa vào việc tắt nút.

Sau đó mới nối engine:

- Một cổng fact từ mô phỏng.
- Một cổng command từ input/UI.
- Một view dữ liệu không giữ quyền ghi.
- Một đường thông báo sau commit, có quy tắc chống trùng và tuổi thọ.
- Một cách rời/đổi hồ sơ mà callback cũ không chạm phiên mới.

Chạy build mục tiêu và kiểm tra những phần Node không thấy: focus khi nút nhận biến mất, nhãn tiền khác điểm, text tiếng Việt ở kích thước lớn, màn hình nhỏ, tắt âm và dùng một thiết bị input khác. Ghi riêng kết quả quan sát người chơi, không thay thế bằng log gọi hàm render.

Cuối cùng, trước khi gọi là hệ thống lưu, hãy đặc tả snapshot và ranh giới commit bền. Chứng minh một lần khôi phục không thể vừa giữ cờ nhận vừa mất thưởng, hoặc giữ thưởng mà quên cờ nhận. Đó là công việc tiếp theo, không phải một kết quả đã đạt chỉ nhờ mã của bài này.

## 15. Checklist nghiệm thu

- [ ] Phân biệt score tích lũy, tokens chi tiêu và done/target bằng tên lẫn đơn vị; trace chi tiêu không làm giảm score.
- [ ] Mỗi nhiệm vụ có ID, phạm vi, bằng chứng hợp lệ, thời điểm kích hoạt, ngưỡng, cách nhận và chính sách lặp rõ ràng.
- [ ] Mục tiêu không hồi tố vẫn còn thực hiện được sau khi hoạt động; kiểm tra đường đọc hoặc thu thập sớm.
- [ ] READY chưa cộng thưởng; CLAIMED và thưởng cùng được stage rồi commit, kể cả khi UI gửi hai ID lệnh khác nhau.
- [ ] Fact và command kiểm tra đúng hồ sơ/phiên, miền dữ liệu, thứ tự hoặc revision; từ chối không đổi state.
- [ ] Retry giữ nguyên payload và không phát thêm notification; cùng ID khác payload bị báo xung đột.
- [ ] Mở khu trừ phiếu và ghi unlocked cùng commit; đủ ngưỡng từng khu không thay được kiểm tra tổng tài nguyên cần thiết.
- [ ] Catalog dùng chung không giữ tiến trình runtime; view/snapshot không cấp quyền sửa state và đóng UI không reset tiến trình.
- [ ] Hết receipt trả cap rõ ràng, không tự xóa claimed hoặc tái tạo engine; ghi rõ thời hạn bảo đảm của lịch sử.
- [ ] Chạy mã chính và bài stageReward; đối chiếu revision 10, score 50, tokens 0 và các đường lỗi/khôi phục được liệt kê.
- [ ] Ở build mục tiêu, kiểm tra nhãn trạng thái, focus, chữ tiếng Việt, tắt âm và đường không thị giác nếu cần; ghi riêng phần chưa thử.
- [ ] Không gắn nhãn “đã lưu” hay entitlement cho commit RAM; nêu riêng hợp đồng lưu/khôi phục và nguồn xác nhận bên ngoài nếu tích hợp sau này.

## 16. Tài liệu tham khảo

Các liên kết sau được đối chiếu khi biên soạn. Chúng hỗ trợ cơ chế ngôn ngữ và điểm tích hợp; catalog nhà kính, các ngưỡng 3/2, phần thưởng 20/30, chi phí 2/3 và mô hình receipt là ví dụ tự xây dựng, không phải mã sao chép hay quy tắc bắt buộc của engine.

1. [Godot — Using signals](https://docs.godotengine.org/en/stable/getting_started/step_by_step/signals.html): cơ chế thông báo giữa node. Đường stable có thể đổi theo phiên bản; signal không tự cung cấp giao dịch hay quyền cấp thưởng.
2. [Godot 4.5 — Resources](https://docs.godotengine.org/en/4.5/tutorials/scripting/resources.html): phân biệt container dữ liệu và node, chia sẻ tài nguyên; liên quan việc không để runtime progress lẫn catalog chung.
3. [Godot 4.5 — Singletons (Autoload)](https://docs.godotengine.org/en/4.5/tutorials/scripting/singletons_autoload.html): tuổi thọ dữ liệu qua scene và giới hạn của khái niệm singleton trong engine.
4. [Godot 4.5 — Autoloads versus regular nodes](https://docs.godotengine.org/en/4.5/tutorials/best_practices/autoloads_versus_internal_nodes.html): đánh đổi của global state và phạm vi sở hữu, không phải chỉ thị đặt mọi hệ thống vào một manager chung.
5. [Godot 4.5 — Saving games](https://docs.godotengine.org/en/4.5/tutorials/io/saving_games.html): xác định dữ liệu cần lưu và serialize. Chương trình của bài không thực hiện quy trình lưu bền trong tài liệu.
6. [ECMAScript — Number.isSafeInteger](https://tc39.es/ecma262/multipage/numbers-and-dates.html#sec-number.issafeinteger): miền số nguyên an toàn được dùng trong kiểm tra số dư; không phải bảo đảm an toàn kinh tế hay chống gian lận.
7. [Node.js — Assert](https://nodejs.org/api/assert.html): các khẳng định chạy trong harness. Tài liệu trực tuyến có thể là phiên bản Node khác máy người học; kiểm tra runtime hỗ trợ API trước khi dùng.

