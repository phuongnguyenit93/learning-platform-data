# Quản lý tiến trình theo màn, nhân vật và hồ sơ người chơi

> **Trọng tâm bài học:** Tổ chức tiến trình theo đúng hồ sơ, nhân vật và biến thể màn, rồi kiểm chứng việc chia sẻ, tổng hợp và chặn callback cũ bằng các ca cụ thể. **Nguyên tắc cốt lõi:** Chỉ nơi chốt kết quả được ghi dữ kiện theo chủ sở hữu đã ràng buộc; hình chiếu dùng để đọc không được tự trở thành nguồn sự thật mới.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Gán một trường tiến trình vào đúng chủ sở hữu thay vì mặc định mọi thứ thuộc “player data”.
2. Tạo khóa màn gồm định danh màn, chế độ và bộ luật; nhận ra kết quả không nên gộp.
3. Tách dữ kiện nhân vật khỏi thống kê chia sẻ theo hồ sơ.
4. Nhận diện kết quả gửi lặp và kết quả mâu thuẫn của một lượt.
5. Chặn callback của hồ sơ, nhân vật hoặc lượt cũ mà không chuyển sang lựa chọn hiện tại.
6. Trả ảnh chụp chỉ đọc cho UI và kiểm tra cô lập bằng trạng thái trước/sau.

Một người chơi hoàn thành khu vườn bằng nhân vật Mầm, đổi sang nhân vật Lá và thấy cửa khu tiếp theo mở. Điều đó có thể đúng: trò chơi chia sẻ việc mở khu trong cùng hồ sơ. Nhưng nếu kỷ lục của Mầm cũng trở thành kỷ lục của Lá, hoặc hồ sơ gia đình khác được mở cửa theo, hệ thống đã nhầm **phạm vi sở hữu**.

Bài học tổ chức và cập nhật tiến trình ở ba tầng: biến thể màn, nhân vật và hồ sơ. Mục tiêu là trả lời được: “Sự thật nào vừa được xác nhận, thuộc về ai, được chia sẻ không, và kết quả đến muộn còn được ghi không?”. Ví dụ xuyên suốt là trò chơi nhà kính hư cấu, không có dữ liệu người thật, giao dịch mua hay kết nối tài khoản.

Thực hành dùng JavaScript chạy trong bộ nhớ để kiểm tra định danh, kết quả hoàn thành, ảnh chụp trạng thái và cô lập chủ sở hữu. Ghi tệp bền vững, khôi phục sau sự cố, nhiều thiết bị và xác thực dịch vụ là hợp đồng khác; chương trình không giả vờ đã triển khai chúng.

## 1. Bối cảnh và kiến thức cần có


Cần biết hàm, mảng, đối tượng, lớp và kiểm thử cơ bản. Điểm trong bài là số nguyên 0–100; thời lượng là số nguyên dương tính bằng mili giây. “Revision” là phiên bản trạng thái tiến trình, không phải phiên bản bản đồ. “Epoch” là đời ngữ cảnh lựa chọn, không phải thời gian lịch.

## 2. Ba tầng tiến trình không phải ba bản sao cùng dữ liệu

### 2.1. Tiến trình màn cần chủ sở hữu

“Màn sân vườn đã hoàn thành” chưa đủ. Cần hỏi nhân vật nào, hồ sơ nào, chế độ nào, bộ luật nào và đây là kỷ lục hay một lượt đang dở.

Khóa đầy đủ trong ví dụ là **hồ sơ → nhân vật → biến thể màn**. Biến thể gồm màn, chế độ và bộ luật. Nếu hai mùa phải tách kỷ lục, thêm chiều mùa vào hợp đồng. Không thêm mọi chiều tùy tiện: mỗi chiều làm tăng số ô dữ liệu và chi phí chuyển phiên bản.

Tên “Sân vườn”, đường dẫn scene và vị trí trên menu có thể đổi. ID nội dung ổn định phải khác những nhãn đó.

### 2.2. Tiến trình nhân vật thuộc instance

- `family-a / mint` là nhân vật Mầm của A.
- `family-a / leaf` là Lá của A.
- `family-b / mint` là Mầm của B, không chia sẻ kỷ lục với Mầm A.

Nếu tạo hai instance từ một mẫu “người làm vườn”, `archetypeId` chỉ mô tả mẫu; mỗi instance cần `characterId` riêng. Dùng mẫu làm khóa sẽ khiến chúng ghi đè nhau.

### 2.3. Hồ sơ là miền chia sẻ do thiết kế quy định

Hồ sơ địa phương chỉ là vùng dữ liệu hư cấu trong ứng dụng. Nó không tự đồng nghĩa với tài khoản nền tảng, tài khoản hệ điều hành hay danh tính đã được dịch vụ xác thực.

Bộ sưu tập, khu đã mở và hướng dẫn chung có thể chia sẻ trong hồ sơ. Phải công bố luật chia sẻ, không suy từ việc cùng tệp rằng mọi trường dùng chung.

### 2.4. Phân biệt trạng thái chạy và tùy chọn

Vị trí, vận tốc, nút đang giữ, animation và thông báo đang hiện là trạng thái chạy. Chúng có thể cần cho checkpoint nhưng không tự là kỷ lục màn.

Âm lượng, đổi phím và cỡ chữ là tùy chọn. Chúng thuộc thiết bị, hồ sơ hay người dùng cần quyết định riêng; không để đổi nhân vật vô tình đổi cỡ chữ gây khó đọc. Một tệp chứa nhiều nhóm không xóa ranh giới ngữ nghĩa, quyền sửa hoặc vòng đời.

## 3. Lập bảng sở hữu trước API

Đây là chính sách của ví dụ, không phải chuẩn bắt buộc cho mọi game.

| Dữ kiện | Phạm vi | Cập nhật | Không được suy ra |
|---|---|---|---|
| Điểm cao nhất | Hồ sơ + nhân vật + biến thể | Lấy lớn hơn giữa cũ và mới | Điểm Lá không phải điểm Mầm |
| Thời gian tốt nhất | Cùng khóa trên | Lấy nhỏ hơn giữa các lần hoàn thành | Điểm cao và thời gian nhanh có thể từ hai lượt |
| Số lần hoàn thành | Cùng khóa trên | Tăng khi nhận lượt mới | Gửi lặp không tăng |
| Sao | Hình chiếu điểm tốt nhất | Tính theo ngưỡng | Không cộng sao mọi lần chơi |
| Biến thể nhân vật đã qua | Nhân vật trong hồ sơ | Đếm bản ghi hoàn thành | Không đếm số lượt |
| Biến thể hồ sơ đã qua | Một hồ sơ | Hợp khóa mọi nhân vật | Hai nhân vật cùng biến thể chỉ tính một |
| Cửa Kênh thường | Chia sẻ trong hồ sơ | Bất kỳ nhân vật nào qua Sân thường luật v1 | Qua Sân hỗ trợ không mở |
| Lượt chờ | Ngữ cảnh hoạt động | Tối đa một lượt | Không chuyển sang nhân vật vừa chọn |
| Biên nhận gần đây | Instance dịch vụ | Giữ hữu hạn | Không bền vững sau thoát |

Nếu lượt một được 80 điểm trong 10 giây, lượt hai được 70 trong 9 giây, tổng hợp là 80 điểm và 9 giây. Không hiện nhãn “lượt 80 điểm hoàn thành trong 9 giây”. Muốn hiện một lượt kỷ lục hoàn chỉnh, phải lưu bản ghi lượt và quy tắc chọn, chẳng hạn ưu tiên điểm rồi thời gian khi điểm bằng nhau.

“Số biến thể” cũng khác “số màn vật lý”. Sân thường và Sân hỗ trợ là hai biến thể trong bài. Nếu muốn số màn duy nhất, chiếu khóa xuống `levelId` trước khi hợp và đặt nhãn đúng.

## 4. Định danh: tên, khóa và đời dữ liệu

### 4.1. Khóa ghép không nhập nhằng

Nối phần khóa bằng dấu tùy tiện dễ va chạm nếu chính ID chứa dấu đó hoặc một nơi nhầm thứ tự các phần.

Chương trình mã hóa mảng ba chuỗi có thứ tự cố định bằng `JSON.stringify`:

- `["yard","standard","rules-v1"]`.
- `["yard","assisted","rules-v1"]`.
- `["yard","standard","rules-v2"]`.

Đây là khóa nội bộ với miền chuỗi hạn chế, không phải hash, chữ ký hay chuẩn canonical JSON cho đối tượng bất kỳ. Nếu nhiều ngôn ngữ trao đổi khóa, cần schema và kiểm thử chéo.

ID trong code chỉ nhận ASCII thường, số và gạch nối theo biểu thức công bố. Tên có dấu, nhãn bản địa hóa và đường dẫn tài nguyên nằm ngoài ID. Hạn chế này giữ mẫu đơn giản, không phải bảo mật.

### 4.2. Ba phiên bản trả lời ba câu hỏi

| Loại | Câu hỏi | Khi nào đổi? |
|---|---|---|
| `rulesId` | Hai kết quả có cùng ý nghĩa so sánh không? | Đổi bộ luật tính kỷ lục |
| `revision` hồ sơ | Trạng thái nhận thêm kết quả nào? | Mỗi kết quả mới áp dụng |
| `epoch` lựa chọn | Callback còn thuộc lần chọn hiện tại không? | Mỗi lần chọn, kể cả chọn lại cùng cặp |

Phiên bản schema lưu trữ là chiều khác. Đổi biểu diễn từ mảng sang bảng có thể cần migration mà không đổi ý nghĩa kỷ lục. Giữ nguyên JSON nhưng đổi thang điểm lại có thể cần miền kỷ lục mới.

### 4.3. Xóa rồi tạo lại khác đổi tên

Mẫu không triển khai xóa hồ sơ/nhân vật. Khi thêm, không tái dùng ID rồi giả định callback cũ đã mất. Cấp ID instance mới hoặc generation do nơi tạo quản lý.

Đổi tên chỉ đổi nhãn, không chuyển dữ liệu sang khóa khác. Đổi thứ tự hồ sơ trên màn hình chọn cũng không đổi danh tính.

## 5. Dữ kiện gốc, hình chiếu và chia sẻ

### 5.1. Chọn một nơi ghi sự thật

Dữ kiện gốc là các dòng tổng hợp của từng nhân vật. Thống kê hồ sơ và trạng thái mở Kênh được tính từ chúng khi đọc.

Không lưu đồng thời `mint.yard.cleared`, `profile.clearedYard`, `profile.canalUnlocked` rồi cho ba hệ thống sửa độc lập. Chúng dễ lệch khi hủy thao tác, đổi hồ sơ hoặc nạp dữ liệu. Tính hình chiếu từ gốc giảm một lớp bất nhất.

Tính lại cũng có chi phí. Mẫu giới hạn 4 hồ sơ, 3 nhân vật mỗi hồ sơ và 4 biến thể nên quét mảng nhỏ hợp lý. Dữ liệu lớn có thể cần cache, nhưng cache phải có quy tắc invalidation, đối chiếu và dựng lại. “Nhận event rồi cộng một” chưa phải thiết kế đầy đủ.

### 5.2. Phép hợp không phải phép cộng

Mầm qua Sân thường, Lá cũng qua Sân thường và qua Kênh thường:

- Mầm có một biến thể.
- Lá có hai.
- Hồ sơ có hai biến thể duy nhất, không phải ba.

Phép hợp chỉ duyệt nhân vật **thuộc hồ sơ được hỏi**, không phải mọi nhân vật trong scene hay mọi tệp cùng thư mục. Không dùng tên hiển thị để phân nhóm.

### 5.3. Mở cửa chung không sao chép kỷ lục

Mầm qua Sân thường mở Kênh cho Lá trong cùng hồ sơ. Dòng Sân thường của Lá vẫn chưa có điểm, thời gian hay số lần hoàn thành.

Đây là quy tắc tiến trình cho nội dung hư cấu, không phải kiểm tra quyền mua hàng hoặc xác thực tài khoản. Với nội dung do dịch vụ quản lý quyền, một cờ tiến trình địa phương không thay nguồn quyền đó.

### 5.4. Chính sách không chỉ nằm trong UI

Nút Kênh có thể bị mờ, nhưng `begin(CANAL)` vẫn kiểm tra lại. UI đọc trạng thái và gửi ý định; nó không giữ độc quyền luật mở khóa.

Nếu UI cũ hiện cửa mở rồi người dùng đổi hồ sơ, lớp tiến trình phải quyết định từ hồ sơ mới. Trạng thái nút cũ không phải bằng chứng cho phép bắt đầu.

## 6. Hợp đồng của lượt hoàn thành

### 6.1. Ticket đóng trên chủ sở hữu

`begin` tạo ticket bất biến chứa hồ sơ, nhân vật, khóa biến thể, epoch và serial. Mẫu còn giữ **chính object ticket** làm capability nội bộ. Callback hợp lệ đóng trên object được trả về; một object khác có cùng trường không tự trở thành lượt đang chờ.

Đó là ràng buộc logic địa phương, không phải token xác thực mạng. Nó không ngăn người điều khiển mã game sửa chương trình. Qua biên tiến trình, tệp hay mạng cần định danh và cơ chế kiểm tra khác phù hợp với biên đó.

### 6.2. Mẫu chủ ý chỉ có một lượt chờ

- Chọn hồ sơ/nhân vật mới hủy lượt cũ.
- Bắt đầu lượt hợp lệ mới thay lượt đang chờ.
- Yêu cầu biến thể lạ hoặc khóa không thay lượt cũ.
- `cancel` đóng lượt, không ghi kết quả.
- Lượt đã bị thay không được ghi khi callback đến muộn.

Nhiều hồ sơ chơi đồng thời trên cùng máy cần nhiều ngữ cảnh độc lập theo người tham gia hoặc phiên điều khiển. Không thể bỏ một kiểm tra rồi coi mô hình một ngữ cảnh đã hỗ trợ ghép máy.

### 6.3. Kết quả được gameplay xác nhận, không do bảng kết quả tự tạo

Nút bấm, animation kết thúc, scene unload và bảng “Thành công” hiện ra không tự là kết quả xác nhận. Trong bài, lớp gameplay tin cậy gọi `complete(ticket,result)` sau khi điều kiện kết thúc hợp lệ.

Payload chỉ có `score` và `elapsedMs`. Không nhận một `profileId` mới từ payload để đổi chủ. Ghi theo ticket đã cấp, không theo nhãn UI hiện tại.

Mẫu không mô phỏng gameplay thật để chứng minh điểm báo đúng với hành động. Nó chứng minh rằng **với kết quả hợp lệ về miền số và nguồn gọi đã giả định**, hệ thống cập nhật đúng phạm vi. Đó không phải chống gian lận.

### 6.4. Idempotent phải nêu miền và thời hạn

Cùng ticket, cùng kết quả, cùng ngữ cảnh còn hợp lệ: trả `DUPLICATE`, không đổi revision hay số lần hoàn thành. Cùng ticket nhưng điểm hoặc thời gian khác: `RESULT_CONFLICT`, không chọn bản đến sau.

Biên nhận hữu hạn. Khi biên nhận cũ bị loại, ticket cũ trả `CLOSED_OR_UNKNOWN`, không thành lượt mới. Nó không bị áp dụng lại vì chỉ `#pending` mới có thể sinh giao dịch mới; ticket đã đóng không quay lại làm pending.

Sau khi ứng dụng bị hủy, lịch sử in-memory mất. Retry sau khởi động lại cần ID nghiệp vụ và trạng thái áp dụng cùng một giao dịch bền vững hoặc giao thức tương đương. Mẫu không hứa “exactly once” xuyên sự cố, nhiều thiết bị hoặc máy chủ.

### 6.5. Thứ tự kiểm tra là một phần của hợp đồng

Với ticket cũ sau khi đổi nhân vật, hệ thống trả `STALE_CONTEXT` trước khi phân tích điểm. Không tiết lộ hoặc sửa kết quả trong ngữ cảnh mới.

Với ticket đang chờ nhưng payload sai, hệ thống ném lỗi, không đóng lượt. Người gọi có thể sửa lỗi dữ liệu và gửi lại bằng chính ticket đó. Không nên tự biến số âm thành 0 hoặc xóa trường lạ rồi “cố lưu”: như vậy lỗi tích hợp bị che và kết quả có thể bị đổi nghĩa.

Ticket hợp lệ có biên nhận rồi được so fingerprint. Trong mẫu, fingerprint là chuỗi của đúng hai số nguyên đã chuẩn hóa, không phải hash bảo mật. Nó dùng để phát hiện việc cùng một lượt lại báo hai kết quả khác nhau.

## 7. Ví dụ hoàn chỉnh: tiến trình nhà kính

Sản phẩm đầu-cuối là kho `ProgressBook` chạy được ở mục 8: từ hai hồ sơ rỗng qua chuỗi lượt dưới đây đến snapshot A revision 3, B revision 2, không lẫn kỷ lục riêng hoặc tăng số lần hoàn thành khi gửi lặp. Mục 8.3 cho đầu ra JSON đầy đủ để đối chiếu; tình huống callback cũ, khóa chưa mở, ticket sao chép và payload sai đều phải giữ nguyên dữ kiện không liên quan.

### 7.1. Đầu vào hư cấu

Có hai hồ sơ: `family-a` chứa `mint`, `leaf`; `family-b` chỉ chứa `mint`.

| Viết tắt | Màn | Chế độ | Bộ luật | Tiền điều kiện |
|---|---|---|---|---|
| `YARD` | `yard` | `standard` | `rules-v1` | Không |
| `ASSIST` | `yard` | `assisted` | `rules-v1` | Không |
| `CANAL` | `canal` | `standard` | `rules-v1` | Hồ sơ đã qua `YARD` |
| `YARD_V2` | `yard` | `standard` | `rules-v2` | Không |

Dữ liệu ban đầu rỗng. Mỗi kết quả mới áp dụng là một lần hoàn thành, dù điểm 0. Bỏ lượt không ghi hoàn thành. Sao suy từ điểm cao nhất: 90–100 được 3; 60–89 được 2; 0–59 được 1. Chưa qua có 0 sao. `null` phân biệt chưa có kỷ lục với hoàn thành được 0 điểm.

### 7.2. Chuỗi tình huống

1. Mầm A qua `YARD`: 80 điểm, 10.000 ms.
2. Gửi lại cùng ticket/kết quả: không áp dụng lần hai.
3. Gửi cùng ticket nhưng 81 điểm: mâu thuẫn.
4. Mầm A chơi lại: 70 điểm, 9.000 ms.
5. Lá A vào `CANAL` nhờ mở khu chung, ghi 95 điểm, 12.000 ms.
6. Khi lượt A khác còn chờ, chọn B rồi nhận callback A: từ chối ngữ cảnh cũ.
7. Mầm B qua `ASSIST`: chưa mở Kênh.
8. Hủy lượt `YARD` của B: không tạo kỷ lục.
9. Với lượt B mới, thử payload lỗi và ticket sao chép: từ chối, không phá lượt thật.
10. B hoàn thành `YARD` hợp lệ: bây giờ Kênh B mở.

A có revision 3 và hai biến thể duy nhất. Mầm có 80 điểm cao nhất, 9.000 ms nhanh nhất, hai lần hoàn thành; Lá có một biến thể và tổng điểm tốt nhất 95.

B có revision 2 và hai biến thể vì thực sự qua Hỗ trợ rồi Thường bằng hai lượt khác nhau. Kênh B mở ở cuối không phải do callback A hay lượt Hỗ trợ.

### 7.3. Những lựa chọn thiết kế

- **Bản ghi nằm trong nhân vật của hồ sơ:** giảm nguy cơ quên một phần khóa tại mỗi nơi ghi.
- **Hình chiếu từ gốc:** không phải đồng bộ nhiều cờ mở cửa.
- **Ticket giữ chủ và epoch:** không đọc nhầm lựa chọn khi callback đến muộn.
- **Kỷ lục hai đại lượng độc lập:** không bịa một lượt vừa nhanh nhất vừa cao điểm nhất.
- **Biên nhận hữu hạn:** bộ nhớ có giới hạn, đồng thời công bố giới hạn retry.
- **Snapshot plain records/arrays:** có thể clone/freeze sâu; không nhầm rằng freeze Map sẽ khóa các entry của Map.

### 7.4. Luồng tiếp nhận

```mermaid
flowchart TD
    A["Chọn hồ sơ và nhân vật"] --> B["Tăng epoch; hủy lượt cũ"]
    B --> C["Yêu cầu bắt đầu biến thể màn"]
    C --> D{"ID tồn tại và đủ điều kiện?"}
    D -- "Không" --> E["Trả lý do; không sửa tiến trình"]
    D -- "Có" --> F["Cấp ticket; giữ đúng object đang chờ"]
    F --> G["Gameplay xác nhận kết quả"]
    G --> H{"Ticket còn đúng ngữ cảnh?"}
    H -- "Không" --> E
    H -- "Có" --> I{"Đã có biên nhận?"}
    I -- "Có" --> J["So kết quả: lặp hoặc mâu thuẫn"]
    I -- "Không" --> K["Kiểm tra pending và miền dữ liệu"]
    K --> L["Dựng bản mới; cập nhật đúng nhân vật"]
    L --> M["Công bố state và biên nhận đồng bộ"]
    M --> N["UI đọc snapshot/hình chiếu đã xác nhận"]
```

## 8. Ví dụ chạy được: kho tiến trình địa phương

### 8.1. Cách chạy và miền đầu vào

Lưu khối JavaScript dưới đây thành `scoped-progress.cjs` trong thư mục thực hành riêng của người học, chạy bằng Node.js 22 trở lên:

`node scoped-progress.cjs`

Tên file này là hướng dẫn cho người học, không phải yêu cầu game tự đọc một tệp bên ngoài. Chương trình không gọi mạng, không đọc hồ sơ thật và không ghi tệp. Nó chỉ dựng dữ liệu hư cấu và kiểm tra trong bộ nhớ.

Các giới hạn chủ ý:

- Tối đa 4 hồ sơ; mỗi hồ sơ có 1–3 nhân vật.
- Catalog cố định 4 biến thể, không hot-reload trong ví dụ.
- Tối đa một lượt đang chờ.
- Biên nhận giữ 1–64 ticket, cấu hình lúc tạo dịch vụ.
- Điểm 0–100, thời gian 1–3.600.000 ms, đều là số nguyên an toàn.
- Caller là mã địa phương tin cậy. Payload kết quả không nhận accessor thông thường, nhưng mẫu không phải sandbox cho JavaScript độc hại hoặc Proxy không tin cậy.
- Counter không được tràn rồi quay về 0; hết miền số thì báo lỗi.

Các Map chỉ nằm bên trong lớp. Snapshot công khai là đối tượng/mảng được sao chép và đóng băng đệ quy. Quy tắc này rất cụ thể: không phải mọi đối tượng JavaScript đều trở nên bất biến sâu chỉ vì gọi một lần `Object.freeze`. Xem tài liệu chuẩn về `Object.freeze` và tài liệu Node về `structuredClone` ở cuối bài khi chuyển cách biểu diễn.

### 8.2. Chương trình đầy đủ

```javascript
"use strict";

// Chạy bằng Node.js 22+; không đọc/ghi tệp, không gọi mạng.
const assert = require("node:assert/strict");
let checks = 0;
function eq(actual, expected) {
  checks += 1; assert.deepStrictEqual(actual, expected);
}
function throws(fn, pattern) {
  checks += 1; assert.throws(fn, pattern);
}
function id(s) {
  if (typeof s !== "string" || !/^[a-z][a-z0-9-]{0,31}$/.test(s))
    throw new Error("INVALID_ID");
  return s;
}
function courseKey(levelId, modeId, rulesId) {
  return JSON.stringify([id(levelId), id(modeId), id(rulesId)]);
}
function freezeTree(value) {
  if (value && typeof value === "object" && !Object.isFrozen(value)) {
    for (const child of Object.values(value)) freezeTree(child);
    Object.freeze(value);
  }
  return value;
}
function safeIncrement(n) {
  if (!Number.isSafeInteger(n) || n < 0 || n === Number.MAX_SAFE_INTEGER)
    throw new Error("COUNTER_EXHAUSTED");
  return n + 1;
}
function exactResult(value) {
  if (!value || Object.getPrototypeOf(value) !== Object.prototype)
    throw new Error("INVALID_RESULT");
  const keys = Reflect.ownKeys(value);
  if (keys.length !== 2 || !keys.includes("score") || !keys.includes("elapsedMs"))
    throw new Error("INVALID_RESULT_FIELDS");
  const descriptors = Object.getOwnPropertyDescriptors(value);
  if (!Object.hasOwn(descriptors.score, "value") ||
      !Object.hasOwn(descriptors.elapsedMs, "value"))
    throw new Error("INVALID_RESULT_FIELDS");
  const score = descriptors.score.value;
  const elapsedMs = descriptors.elapsedMs.value;
  if (!Number.isSafeInteger(score) || score < 0 || score > 100 ||
      !Number.isSafeInteger(elapsedMs) || elapsedMs < 1 ||
      elapsedMs > 3600000) throw new Error("INVALID_RESULT_RANGE");
  // Plain data do gameplay tin cậy tạo; không hỗ trợ Proxy không tin cậy.
  return freezeTree({score, elapsedMs});
}
const YARD = courseKey("yard", "standard", "rules-v1");
const ASSIST = courseKey("yard", "assisted", "rules-v1");
const CANAL = courseKey("canal", "standard", "rules-v1");
const YARD_V2 = courseKey("yard", "standard", "rules-v2");
const COURSE_ROWS = freezeTree([
  {key:YARD, prerequisite:null},
  {key:ASSIST, prerequisite:null},
  {key:CANAL, prerequisite:YARD},
  {key:YARD_V2, prerequisite:null}
]);
function findCharacter(profile, characterId) {
  const c = profile.characters.find(row => row.id === characterId);
  if (!c) throw new Error("UNKNOWN_CHARACTER");
  return c;
}
function clearedKeys(profile) {
  return [...new Set(profile.characters.flatMap(c =>
    c.levels.filter(x => x.clearCount > 0).map(x => x.key)))].sort();
}
function rowOrDefault(character, key) {
  return character.levels.find(row => row.key === key) ||
    {key, bestScore:null, bestTimeMs:null, clearCount:0};
}
function medals(score) {
  return score >= 90 ? 3 : score >= 60 ? 2 : 1;
}

class ProgressBook {
  #profiles = new Map();
  #catalog = new Map(COURSE_ROWS.map(row => [row.key, row]));
  #selected = null;
  #epoch = 0;
  #serial = 0;
  #pending = null;
  #receipts = new Map();
  #receiptLimit;
  constructor(definitions, receiptLimit = 8) {
    if (!Array.isArray(definitions) ||
        definitions.length < 1 || definitions.length > 4 ||
        !Number.isSafeInteger(receiptLimit) ||
        receiptLimit < 1 || receiptLimit > 64) throw new Error("INVALID_SETUP");
    this.#receiptLimit = receiptLimit;
    for (const def of definitions) {
      id(def.id);
      if (this.#profiles.has(def.id) ||
          !Array.isArray(def.characters) ||
          def.characters.length < 1 || def.characters.length > 3)
        throw new Error("INVALID_SETUP");
      const seen = new Set();
      const characters = def.characters.map(characterId => {
        id(characterId);
        if (seen.has(characterId)) throw new Error("INVALID_SETUP");
        seen.add(characterId);
        return {id:characterId, levels:[]};
      });
      this.#profiles.set(def.id, freezeTree({
        id:def.id, revision:0, characters
      }));
    }
  }
  #profile(profileId) {
    const p = this.#profiles.get(profileId);
    if (!p) throw new Error("UNKNOWN_PROFILE");
    return p;
  }
  #selectionMatches(ticket) {
    return !!ticket && !!this.#selected &&
      ticket.epoch === this.#epoch &&
      ticket.profileId === this.#selected.profileId &&
      ticket.characterId === this.#selected.characterId;
  }
  select(profileId, characterId) {
    const p = this.#profile(profileId);
    findCharacter(p, characterId); // Kiểm tra trước mọi thay đổi.
    const epoch = safeIncrement(this.#epoch);
    this.#pending = null; // Kết quả từ màn hình cũ không được tự chuyển chủ.
    this.#epoch = epoch;
    this.#selected = freezeTree({profileId, characterId});
    return freezeTree({profileId, characterId, epoch});
  }
  begin(key) {
    if (!this.#selected) return freezeTree({status:"NO_SELECTION"});
    const course = this.#catalog.get(key);
    if (!course) return freezeTree({status:"UNKNOWN_COURSE"});
    const {profileId, characterId} = this.#selected;
    const p = this.#profile(profileId);
    if (course.prerequisite !== null &&
        !clearedKeys(p).includes(course.prerequisite))
      return freezeTree({status:"LOCKED"});
    const serial = safeIncrement(this.#serial);
    const ticket = freezeTree({
      profileId, characterId, key, epoch:this.#epoch, serial
    });
    this.#serial = serial;
    this.#pending = ticket; // Lượt trước, nếu còn, được hủy trong mô hình 1 lượt.
    return freezeTree({status:"STARTED", ticket});
  }
  cancel(ticket) {
    if (!this.#selectionMatches(ticket))
      return freezeTree({status:"STALE_CONTEXT"});
    if (this.#pending !== ticket)
      return freezeTree({status:"CLOSED_OR_UNKNOWN"});
    this.#pending = null;
    return freezeTree({status:"CANCELLED"});
  }
  complete(ticket, rawResult) {
    if (!this.#selectionMatches(ticket))
      return freezeTree({status:"STALE_CONTEXT"});
    const oldReceipt = this.#receipts.get(ticket);
    if (!oldReceipt && this.#pending !== ticket)
      return freezeTree({status:"CLOSED_OR_UNKNOWN"});
    const result = exactResult(rawResult);
    const fingerprint = JSON.stringify([result.score, result.elapsedMs]);
    if (oldReceipt) {
      return freezeTree({
        status:oldReceipt.fingerprint === fingerprint ?
          "DUPLICATE" : "RESULT_CONFLICT",
        revision:oldReceipt.revision
      });
    }
    // Không await hay callback bên ngoài từ đây tới lúc publish.
    const original = this.#profile(ticket.profileId);
    const next = structuredClone(original);
    const c = findCharacter(next, ticket.characterId);
    let row = c.levels.find(x => x.key === ticket.key);
    if (!row) {
      row = {key:ticket.key, bestScore:null, bestTimeMs:null, clearCount:0};
      c.levels.push(row);
      c.levels.sort((a,b) => a.key < b.key ? -1 : a.key > b.key ? 1 : 0);
    }
    row.bestScore = row.bestScore === null ? result.score :
      Math.max(row.bestScore, result.score);
    row.bestTimeMs = row.bestTimeMs === null ? result.elapsedMs :
      Math.min(row.bestTimeMs, result.elapsedMs);
    row.clearCount = safeIncrement(row.clearCount);
    next.revision = safeIncrement(next.revision);
    const frozenNext = freezeTree(next);
    const nextReceipts = new Map(this.#receipts);
    nextReceipts.set(ticket, freezeTree({fingerprint, revision:next.revision}));
    while (nextReceipts.size > this.#receiptLimit)
      nextReceipts.delete(nextReceipts.keys().next().value);
    this.#profiles.set(ticket.profileId, frozenNext);
    this.#receipts = nextReceipts;
    this.#pending = null;
    return freezeTree({status:"APPLIED", revision:next.revision});
  }
  snapshot(profileId) {
    return freezeTree(structuredClone(this.#profile(profileId)));
  }
  levelView(profileId, characterId, key) {
    if (!this.#catalog.has(key)) throw new Error("UNKNOWN_COURSE");
    const p = this.#profile(profileId);
    const row = rowOrDefault(findCharacter(p, characterId), key);
    return freezeTree({...structuredClone(row),
      stars:row.bestScore === null ? 0 : medals(row.bestScore)});
  }
  characterView(profileId, characterId) {
    const c = findCharacter(this.#profile(profileId), characterId);
    return freezeTree({
      id:c.id,
      completedVariants:c.levels.length,
      bestScoreSum:c.levels.reduce((sum, row) => sum + row.bestScore, 0)
    });
  }
  profileView(profileId) {
    const p = this.#profile(profileId);
    const shared = clearedKeys(p);
    return freezeTree({
      id:p.id, revision:p.revision,
      distinctClearedVariants:shared.length,
      canalUnlocked:shared.includes(YARD)
    });
  }
  stats() {
    return freezeTree({
      retainedReceipts:this.#receipts.size,
      pendingAttempts:this.#pending === null ? 0 : 1
    });
  }
}

const DEFINITIONS = [
  {id:"family-a", characters:["mint","leaf"]},
  {id:"family-b", characters:["mint"]}
];
function makeBook(limit = 8) {
  return new ProgressBook(DEFINITIONS, limit);
}
function start(book, profileId, characterId, key) {
  book.select(profileId, characterId);
  const r = book.begin(key);
  eq(r.status, "STARTED");
  return r.ticket;
}
const book = makeBook(4);
eq(book.begin(YARD).status, "NO_SELECTION");
book.select("family-a", "mint");
eq(book.begin(CANAL).status, "LOCKED");
eq(book.begin("missing").status, "UNKNOWN_COURSE");
const first = book.begin(YARD).ticket;
const r1 = {score:80, elapsedMs:10000};
eq(book.complete(first,r1), {status:"APPLIED",revision:1});
eq(book.complete(first,r1), {status:"DUPLICATE",revision:1});
eq(book.complete(first,{score:81,elapsedMs:10000}).status, "RESULT_CONFLICT");
eq(book.levelView("family-a","mint",YARD),
  {key:YARD,bestScore:80,bestTimeMs:10000,clearCount:1,stars:2});
eq(book.characterView("family-a","leaf").completedVariants, 0);
eq(book.profileView("family-a").canalUnlocked, true);
eq(book.profileView("family-b").canalUnlocked, false);
const aSnapshot = book.snapshot("family-a");
throws(() => { aSnapshot.characters[0].levels[0].bestScore = 999; }, TypeError);
const bBefore = JSON.stringify(book.snapshot("family-b"));
const replay = book.begin(YARD).ticket;
eq(book.complete(replay,{score:70,elapsedMs:9000}).status,"APPLIED");
eq(book.levelView("family-a","mint",YARD),
  {key:YARD,bestScore:80,bestTimeMs:9000,clearCount:2,stars:2});
eq(aSnapshot.revision,1);
eq(aSnapshot.characters[0].levels[0].bestTimeMs,10000);
const leaf = start(book,"family-a","leaf",CANAL);
eq(book.complete(leaf,{score:95,elapsedMs:12000}).status,"APPLIED");
eq(book.characterView("family-a","leaf"),
  {id:"leaf",completedVariants:1,bestScoreSum:95});
eq(JSON.stringify(book.snapshot("family-b")), bBefore);
const stale = book.begin(YARD).ticket;
book.select("family-b","mint");
eq(book.complete(stale,{score:100,elapsedMs:1000}).status,"STALE_CONTEXT");
eq(book.profileView("family-b").distinctClearedVariants,0);
const assisted = book.begin(ASSIST).ticket;
eq(book.complete(assisted,{score:100,elapsedMs:5000}).status,"APPLIED");
eq(book.profileView("family-b").canalUnlocked,false);
eq(book.levelView("family-b","mint",YARD).bestScore,null);
eq(book.levelView("family-b","mint",YARD_V2).clearCount,0);
const cancelled = book.begin(YARD).ticket;
eq(book.cancel(cancelled).status,"CANCELLED");
eq(book.complete(cancelled,{score:90,elapsedMs:1000}).status,"CLOSED_OR_UNKNOWN");
const valid = book.begin(YARD).ticket;
const preInvalid = JSON.stringify(book.snapshot("family-b"));
throws(() => book.complete(valid,{score:NaN,elapsedMs:5}), /INVALID_RESULT_RANGE/);
throws(() => book.complete(valid,{score:20,elapsedMs:5,owner:"family-a"}),
  /INVALID_RESULT_FIELDS/);
eq(JSON.stringify(book.snapshot("family-b")),preInvalid);
eq(book.stats().pendingAttempts,1);
eq(book.complete({...valid},{score:20,elapsedMs:5}).status,"CLOSED_OR_UNKNOWN");
eq(book.complete(valid,{score:20,elapsedMs:5}).status,"APPLIED");
eq(book.profileView("family-b").canalUnlocked,true);
eq(book.profileView("family-b").distinctClearedVariants,2);
eq(courseKey("a-b","c","v"),'["a-b","c","v"]');
throws(() => courseKey("../outside","c","v"), /INVALID_ID/);
throws(() => new ProgressBook([{id:"p",characters:["c","c"]}]), /INVALID_SETUP/);

// Bounded receipt history: old ticket becomes unknown, never pending again.
const bounded = makeBook(2);
bounded.select("family-a","mint");
const old = bounded.begin(YARD).ticket;
eq(bounded.complete(old,{score:10,elapsedMs:100}).status,"APPLIED");
for (let i=0; i<12; i++) {
  const t = bounded.begin(YARD).ticket;
  eq(bounded.complete(t,{score:i,elapsedMs:200+i}).status,"APPLIED");
  eq(bounded.stats().retainedReceipts <= 2,true);
}
const beforeEvictedReplay = JSON.stringify(bounded.snapshot("family-a"));
eq(bounded.complete(old,{score:10,elapsedMs:100}).status,"CLOSED_OR_UNKNOWN");
eq(JSON.stringify(bounded.snapshot("family-a")),beforeEvictedReplay);

// Property-style deterministic sample: independent scopes and monotone bests.
for (let sample=0; sample<80; sample++) {
  const b = makeBook(3);
  b.select("family-a","mint");
  let best=-1, fastest=Infinity;
  for (let i=0; i<10; i++) {
    const score=(sample*17+i*23)%101, elapsedMs=1000+((sample+i*7)%97);
    const t=b.begin(YARD).ticket;
    const beforeOther=JSON.stringify(b.snapshot("family-b"));
    eq(b.complete(t,{score,elapsedMs}).status,"APPLIED");
    best=Math.max(best,score); fastest=Math.min(fastest,elapsedMs);
    const view=b.levelView("family-a","mint",YARD);
    eq(view.bestScore,best);
    eq(view.bestTimeMs,fastest);
    eq(view.clearCount,i+1);
    eq(b.profileView("family-a").distinctClearedVariants,1);
    eq(b.characterView("family-a","leaf").completedVariants,0);
    eq(JSON.stringify(b.snapshot("family-b")),beforeOther);
    eq(b.complete(t,{score,elapsedMs}).status,"DUPLICATE");
    eq(b.stats().retainedReceipts<=3,true);
  }
}
console.log(JSON.stringify({
  checks,
  mint:book.levelView("family-a","mint",YARD),
  leaf:book.characterView("family-a","leaf"),
  familyA:book.profileView("family-a"),
  familyB:book.profileView("family-b"),
  bounded:bounded.stats()
},null,2));
```

### 8.3. Kết quả của chương trình

Chương trình kiểm tra 7.265 điều kiện, gồm 80 mẫu dữ liệu xác định, mỗi mẫu có 10 lượt hoàn thành. Đây là kiểm thử mô hình, không phải 7.265 người dùng hoặc phép đo hiệu năng.

Kết quả in ra:

```json
{
  "checks": 7265,
  "mint": {
    "key": "[\"yard\",\"standard\",\"rules-v1\"]",
    "bestScore": 80,
    "bestTimeMs": 9000,
    "clearCount": 2,
    "stars": 2
  },
  "leaf": {
    "id": "leaf",
    "completedVariants": 1,
    "bestScoreSum": 95
  },
  "familyA": {
    "id": "family-a",
    "revision": 3,
    "distinctClearedVariants": 2,
    "canalUnlocked": true
  },
  "familyB": {
    "id": "family-b",
    "revision": 2,
    "distinctClearedVariants": 2,
    "canalUnlocked": true
  },
  "bounded": {
    "retainedReceipts": 2,
    "pendingAttempts": 0
  }
}
```

Nếu sửa code, con số kiểm tra có thể đổi. Khi một assert thất bại, trước hết đối chiếu trường và hợp đồng, không xóa assert để giữ dòng “PASS”.

### 8.4. Vì sao snapshot cũ không đổi?

Khi nhận kết quả mới, `complete` clone một hồ sơ, sửa clone rồi đóng băng clone. Hồ sơ cũ không bị sửa tại chỗ. `snapshot` lại trả một bản clone chỉ đọc, nên UI không giữ tham chiếu trực tiếp vào vùng ghi của dịch vụ.

Việc này tạo ra hai bảo đảm riêng:

1. UI sửa nhầm ảnh chụp không sửa nguồn.
2. Ảnh chụp đã đọc không tự đổi khi kết quả mới được nhận.

Đổi lại, UI không được mong ảnh chụp cũ “tự sống”. Sau revision mới hoặc khi binding ngữ cảnh đổi, phải lấy ảnh chụp mới. Nếu dùng mô hình dữ liệu có theo dõi thay đổi của engine, vẫn cần quy định ai có quyền sửa và phản ứng với ngữ cảnh cũ; cơ chế tự cập nhật UI không thay phần đó.

Không nên serialize trực tiếp Map biên nhận bằng `JSON.stringify` rồi tưởng đã giữ đủ entry. Định dạng lưu cần chuyển sang cấu trúc được schema cho phép. Mẫu chỉ sử dụng JSON cho mảng khóa, fingerprint số và đầu ra plain data, không cung cấp hàm save tổng quát cho mọi kiểu.

### 8.5. Giao dịch đồng bộ có nghĩa gì?

Từ lúc dựng bản `next` đến lúc công bố, không có `await` hoặc callback bên ngoài. Dữ liệu và tập biên nhận mới được dựng trước, sau đó tham chiếu nội bộ được thay trong cùng đoạn thực thi đồng bộ.

Các lỗi miền số và counter được phát hiện trước lúc công bố. Do đó lỗi dữ liệu bình thường không để lộ trạng thái “đã tăng điểm nhưng chưa ghi biên nhận”.

Điều này **không phải** giao dịch đĩa chống mất điện. Nó cũng không chứng minh chịu lỗi hết bộ nhớ hay tiến trình bị hủy giữa chừng. Nếu thêm callback UI ngay giữa cập nhật state và receipt, hoặc thêm `await writeFile` vào đoạn này, các giả định thay đổi và cần thiết kế lại.

### 8.6. Tại sao không dùng revision hồ sơ làm khóa chống lặp?

Revision mô tả các lần thay đổi tiến trình của hồ sơ, không phải danh tính lượt. Hai lượt khác nhau có thể được tạo khi cùng nhìn một revision; một callback cũ có thể quay lại khi revision đã tăng.

Định danh lượt nhận diện nghiệp vụ; revision nhận diện ảnh chụp. Cặp này giải quyết hai việc khác nhau. Dùng số “đã chơi ba lần” làm ID lượt cũng nguy hiểm nếu lượt bỏ dở không được tính hoặc nếu có reset.

### 8.7. Đọc đúng các phản hồi

| Phản hồi | Ý nghĩa trong mô hình | UI/adapter nên làm |
|---|---|---|
| `STARTED` | Đã cấp ticket mới | Giữ object đúng cho callback lượt này |
| `LOCKED` | Tiền điều kiện hồ sơ chưa đủ | Hiện điều kiện còn thiếu; không giả bắt đầu |
| `UNKNOWN_COURSE` | Catalog không có khóa | Báo lỗi nội dung/tích hợp, không tự tạo dòng |
| `APPLIED` | Tiến trình bộ nhớ đã đổi | Đọc revision/snapshot mới; chưa ghi nhãn “đã lưu ra đĩa” |
| `DUPLICATE` | Kết quả đã áp dụng, khớp dữ kiện | Không cộng lại, không cần thêm một toast thưởng |
| `RESULT_CONFLICT` | Cùng lượt báo dữ kiện khác | Giữ kết quả cũ, ghi chẩn đoán tối thiểu |
| `STALE_CONTEXT` | Lựa chọn đã đổi | Bỏ cập nhật UI/nghiệp vụ từ callback cũ |
| `CANCELLED` | Lượt chờ được đóng không ghi tiến trình | Trở lại màn phù hợp, không xóa kỷ lục cũ |
| `CLOSED_OR_UNKNOWN` | Không còn lượt chờ/biên nhận tương ứng | Không suy rằng phải áp dụng lại |
| Lỗi `INVALID_RESULT...` | Payload vi phạm hợp đồng | Sửa nguồn dữ liệu, trạng thái gốc vẫn giữ |

Trong mẫu, duplicate của một lượt A sau khi chọn lại A vẫn có thể trả `STALE_CONTEXT` vì epoch đã đổi, dù ID hồ sơ và nhân vật giống trước. Đó là chính sách ngữ cảnh, không phải mất kết quả đã ghi. Đọc snapshot sẽ thấy kết quả cũ vẫn tồn tại.

## 9. Tích hợp vòng lặp game, scene và giao diện

### 9.1. Một luồng tích hợp hợp lý

1. Màn chọn nhân vật yêu cầu dịch vụ chọn đúng cặp ID.
2. Khi người chơi yêu cầu vào màn, adapter xin ticket cho khóa nội dung cụ thể.
3. Nếu bắt đầu được, controller scene giữ ticket; không để widget kết quả tự lấy “ticket hiện tại”.
4. Gameplay tạo số điểm và thời gian theo quy tắc của khóa đó.
5. Nơi chốt kết quả gọi `complete`, kiểm tra phản hồi.
6. UI đọc hình chiếu mới của đúng chủ sở hữu.
7. Lớp lưu bền, nếu có, nhận một yêu cầu riêng với chủ sở hữu, revision và dữ kiện xác định.
8. Chỉ sau xác nhận của lớp lưu phù hợp, UI mới báo trạng thái bền vững tương ứng.

Phân biệt “kết quả đã được chấp nhận trong phiên này” và “kết quả đã lưu bền” giúp tránh hứa sai khi ổ đĩa đầy, quyền ghi lỗi hoặc ứng dụng đóng sớm.

### 9.2. Đổi hồ sơ không chỉ đổi một biến tên

Trong chuyển ngữ cảnh, cân nhắc toàn bộ chuỗi:

- Đóng hoặc hủy lượt đang chạy.
- Vô hiệu callback cũ bằng epoch/binding.
- Hủy đăng ký UI cũ.
- Đổi nguồn dữ liệu và xóa giá trị tạm đang hiển thị.
- Nạp dữ liệu hồ sơ mới nếu cần.
- Xác nhận bước nạp vẫn thuộc ngữ cảnh đã yêu cầu.
- Chọn nhân vật hợp lệ của hồ sơ mới.
- Sau đó cho phép bắt đầu lượt.

Nếu nạp A chậm hơn nạp B, callback A đến sau không được gán vào trường “hồ sơ hiện tại” của B. Ticket/binding của **yêu cầu nạp** là một hợp đồng khác với ticket kết thúc lượt. Mẫu hiện tại không thực hiện I/O bất đồng bộ; hãy dùng cùng nguyên tắc ràng buộc chủ sở hữu thay vì chép nguyên API object-reference qua mạng hay tệp.

### 9.3. Một nơi viết, nhiều nơi đọc

Nhiều màn hình có thể cùng đọc tiến trình: menu, HUD, kết quả, bộ chọn hồ sơ. Chúng không nên cùng có quyền sửa các bản sao rồi hợp lại bằng “bản nào mới nhất”.

Ví dụ menu muốn “mở khu”, HUD muốn “tăng số sao”, kết quả muốn “cộng lần hoàn thành”. Nếu cả ba cùng viết, một lượt có thể được tính ba lần. Hãy để chúng gửi ý định hoặc đọc hình chiếu sau một giao dịch gameplay duy nhất.

Thông báo tạm thời có thể dựa trên event đã áp dụng, còn con số ổn định dựa trên snapshot. Mở lại menu không phát lại phần thưởng. Cần phân biệt mất một toast với mất kết quả: hai việc không có cùng cách sửa.

### 9.4. Chọn đơn vị thời gian trước khi giữ kỷ lục

Code chỉ nhận `elapsedMs` hợp lệ về miền số. Nó không đo đồng hồ và không biết có trừ thời gian pause, loading hay trợ giúp hay không.

Phải định nghĩa rõ trong luật:

- Bắt đầu tính khi loading xong hay khi người chơi có điều khiển?
- Pause dừng timer không?
- Mở menu tùy chọn trong chế độ chia sẻ có dừng mô phỏng không?
- Hỗ trợ tốc độ làm thay đổi miền kỷ lục thế nào?
- Đo bằng đồng hồ đơn điệu hay lấy thời gian lịch?

Không so sánh thời lượng mô phỏng của một bộ luật với thời lượng thực của bộ luật khác chỉ vì cả hai đều ghi hậu tố `Ms`. Mẫu cố ý đặt `rulesId` trong khóa để có chỗ biểu diễn chính sách này.

### 9.5. Engine không tự tạo nhiều hồ sơ nghiệp vụ

Tài liệu Godot về lưu game hướng dẫn xác định đối tượng cần giữ và dữ liệu cần serialize; đó là điểm bắt đầu tích hợp, không phải một hệ thống nhiều hồ sơ có sẵn cho ví dụ này. Tài liệu Unity về PlayerPrefs mô tả các giá trị tùy chọn địa phương và lưu ý không mã hóa; tên API không khiến một khóa như `bestScore` tự có namespace hồ sơ.

Trong engine thật, cần một adapter chuyển dữ liệu miền sang định dạng và vị trí được phép. Đường dẫn lưu không dùng trực tiếp tên hiển thị hoặc một chuỗi chưa kiểm tra. Không dùng tùy chọn địa phương để chứa bí mật; và không suy “đã gọi hàm đặt giá trị” thành một bảo đảm durability mà tài liệu không hứa.

### 9.6. Reset phải nói rõ tầng nào

“Chơi lại màn”, “đặt lại nhân vật” và “xóa hồ sơ” khác nhau:

- Chơi lại: tạo lượt runtime mới, thường giữ kỷ lục.
- Đặt lại nhân vật: xóa hoặc thay tiến trình một instance; có thể ảnh hưởng unlock hồ sơ nếu unlock là hình chiếu.
- Xóa hồ sơ: ảnh hưởng mọi nhân vật và dữ kiện chung trong hồ sơ.
- Đặt lại tùy chọn: không nhất thiết xóa tiến trình.
- Khôi phục checkpoint: khôi phục một snapshot chạy, không nhất thiết xóa kết quả màn đã xác nhận trước đó.

Nếu unlock phải giữ vĩnh viễn dù nhân vật đóng góp bị xóa, đó là một dữ kiện hồ sơ độc lập, không thể tiếp tục coi nó chỉ là hình chiếu của nhân vật hiện tồn tại. Cần thay bảng sở hữu và quy tắc xóa, không chữa bằng cách bí mật giữ một cờ dư.

## 10. Giới hạn khi mở rộng và những quyết định không được lờ đi

### 10.1. Từ sparse record đến danh mục lớn

Không tạo sẵn mọi tổ hợp hồ sơ × nhân vật × màn × chế độ × phiên bản nếu đa số chưa chơi. Mảng `levels` chỉ có dòng sau hoàn thành; `rowOrDefault` tạo hình chiếu mặc định khi đọc, không ghi một dòng rỗng vào kho.

Với catalog lớn, dùng index riêng có thể giảm quét. Nhưng đừng đổi sang đối tượng khóa tùy ý mà quên thuộc tính kế thừa, chuẩn hóa ID hoặc rò tham chiếu. Dữ liệu lưu và dữ liệu index runtime có thể khác cấu trúc.

### 10.2. Cộng dồn và phép lấy tốt nhất không cùng luật hợp

Lấy max điểm hoặc min thời gian có tính chất thuận lợi khi kết hợp các bản tổng hợp cùng miền, nhưng đếm lần hoàn thành không thể cộng hai bản save nếu cả hai có thể chứa cùng lượt. Tương tự, hai ví coin địa phương có thể chứa chi tiêu hoặc phần thưởng trùng.

Bài không có đồng bộ đa thiết bị. Nếu thêm, mỗi trường cần luật hợp, định danh sự kiện và phạm vi quyền riêng; không áp dụng “lấy max cho mọi số” vì nó có thể hồi lại tài nguyên đã dùng hoặc làm mất ý nghĩa tiến trình.

### 10.3. Migration không phải “load lỗi thì tạo mới”

Nếu định dạng cũ không hiểu được, ghi đè bằng hồ sơ rỗng có thể khiến người chơi mất dữ liệu. Một luồng thật cần phân biệt chưa có file, schema cũ có thể chuyển, nội dung thiếu và lỗi đọc. Chính sách giữ bản cũ, hỏi người dùng hoặc dùng chế độ chỉ đọc thuộc sản phẩm cụ thể.

Ở đây không có hàm import dữ liệu save. Constructor chỉ nhận định nghĩa hư cấu để dựng kho mới. Không dùng việc constructor chạy thành công như bằng chứng có thể nạp một JSON tùy ý.

### 10.4. Logging đủ để tìm nhầm phạm vi, không thành kho dữ liệu người chơi

Chẩn đoán hữu ích có thể gồm mã phản hồi, profile ID hư cấu/nội bộ, character ID, khóa biến thể, epoch, serial và revision. Không cần sao toàn bộ nội dung save vào log mỗi frame.

Trong sản phẩm thật, ID liên kết được với người thật có thể là dữ liệu cần bảo vệ. Chỉ giữ thông tin cần thiết, thời hạn phù hợp và phạm vi truy cập được cho phép. Mẫu không đọc hoặc gửi bất kỳ hồ sơ thật nào.

### 10.5. Không đánh đồng bài test mô hình với tính đúng của sản phẩm

Một test cô lập hồ sơ không kiểm tra được:

- Scene có gọi đúng ID từ bộ chọn hay không.
- UI có hiển thị tên và nhân vật tương ứng không.
- Tệp có được ghi nguyên vẹn và nạp lại sau crash không.
- Hai thiết bị có hợp dữ liệu đúng không.
- Người dùng có hiểu nhãn “điểm tốt nhất” khác “điểm lượt này” không.
- Giao diện hỗ trợ đọc màn hình hoặc nhập thay thế có dùng được không.

Đó là các lớp bằng chứng bổ sung phải có trong build thật. Giữ ranh giới này làm kết quả kiểm thử đáng tin hơn, không làm nó kém hữu ích.

## 11. Lỗi thường gặp và cách sửa

| Triệu chứng | Nguyên nhân có thể có | Kiểm tra và cách sửa |
|---|---|---|
| Đổi hồ sơ thấy điểm của hồ sơ trước | Cache chỉ theo `levelId` | Log đủ hồ sơ/nhân vật/biến thể; khóa lại cache và xóa binding cũ |
| Đổi nhân vật thấy cả kỷ lục riêng được chia sẻ | Ghi vào mẫu nhân vật hoặc dữ liệu hồ sơ chung | Tách instance nhân vật; chỉ chia sẻ hình chiếu đã công bố |
| Chơi cùng màn ở hỗ trợ làm đổi kỷ lục thường | Khóa thiếu chế độ/bộ luật | Thêm chiều có ý nghĩa so sánh, không đoán từ scene hiện tại |
| Hiện tổng số màn là 3 khi chỉ có 2 biến thể | Cộng số bản ghi của các nhân vật | Dùng hợp khóa hoặc đổi nhãn thống kê nếu thực sự muốn đếm lượt nhân vật |
| Số lần hoàn thành tăng khi mở lại bảng kết quả | UI gọi lại lệnh ghi không có định danh lượt | Chốt một nơi và tái dùng ticket; UI đọc snapshot |
| Nhận điểm đúng nhưng thời gian không thuộc cùng lượt | Hiểu nhầm hai kỷ lục độc lập | Đổi nhãn hoặc lưu một bản ghi lượt hoàn chỉnh theo quy tắc chọn |
| Callback cũ ghi cho nhân vật mới | Đọc biến global “đang chọn” lúc callback chạy | Đóng trên ticket có chủ sở hữu/epoch và kiểm tra lại |
| Retry báo thành công lần hai sau khi biên nhận bị loại | Lấy thiếu biên nhận làm bằng chứng lượt mới | Chỉ pending hợp lệ mới được áp dụng; unknown không đồng nghĩa chưa xử lý |
| UI giữ snapshot rồi tự sửa kỷ lục | Rò tham chiếu hoặc cho UI quyền ghi | Trả clone chỉ đọc; API cập nhật duy nhất |
| Số 0 bị hiểu là chưa chơi | Dùng giá trị giả thay trạng thái chưa có | Dùng `null` kỷ lục và `clearCount=0` trước hoàn thành |
| Đổi tên làm mất tiến trình | Tên hiển thị là khóa | Dùng ID ổn định; rename chỉ đổi nhãn |
| Chạy test qua nhưng mất dữ liệu sau thoát | Nhầm commit bộ nhớ với save bền | Bổ sung adapter lưu, lỗi I/O và kiểm thử khởi động lại, không đổi nhãn PASS của test mô hình |

Khi điều tra nhầm phạm vi, bắt đầu bằng một trace ngắn: lựa chọn trước, ticket đã cấp, callback nhận, mã phản hồi, revision sau. Không cần log mọi frame. Nếu dòng ticket đã sai chủ từ lúc tạo, sửa nơi bắt đầu; nếu ticket đúng nhưng callback bị gắn sang chủ mới, sửa chuỗi binding. Hai lỗi này có triệu chứng giống nhau nhưng vị trí sửa khác nhau.

## 12. Bài thực hành

Mỗi bài dưới đây độc lập. Trừ khi nói khác, tạo `makeBook()` mới từ đầu, không dùng trạng thái sau chương trình minh họa. Chỉ dùng hồ sơ hư cấu trong bộ nhớ.

### Bài 1 — Phân loại quyền sở hữu trước khi lưu

Cho tám trường:

1. Điểm tốt nhất Sân thường của Mầm A.
2. Thời gian tốt nhất Sân hỗ trợ của Mầm A.
3. Điều kiện mở Kênh thường của A.
4. Nhân vật đang được chọn trong một màn hình.
5. Nút tương tác đang giữ.
6. Tên hiển thị của hồ sơ.
7. Bản ghi kết quả lượt đang chờ.
8. Cỡ chữ người dùng đã chọn.

Hãy ghi tầng sở hữu đề xuất, điều kiện invalidation/reset và hai cặp trường tuyệt đối không được gộp. Với cỡ chữ, nếu chưa có quyết định sản phẩm, nêu điều cần làm rõ thay vì đoán rằng nó luôn theo nhân vật.

Đầu ra mong muốn là bảng ngắn có lý do; không cần viết serializer.

### Bài 2 — Kỷ lục và duplicate

Chọn `family-a/mint` một lần. Thực hiện ba lượt mới `YARD`:

- Lượt T1: 50 điểm, 12.000 ms.
- T2: 90 điểm, 14.000 ms.
- Gửi lặp T2 đúng dữ kiện.
- Gửi T2 một lần nữa với 91 điểm, 14.000 ms.
- T3: 80 điểm, 10.000 ms.

Tính `bestScore`, `bestTimeMs`, `clearCount`, `stars`, revision hồ sơ, tổng điểm tốt nhất của Mầm và số biến thể duy nhất của A. Viết assert để bảo đảm bản gửi mâu thuẫn không sửa số đã nhận.

### Bài 3 — Chia sẻ có giới hạn

Tạo kho mới:

1. Mầm B hoàn thành `ASSIST` 100 điểm, 5.000 ms.
2. Hỏi B có thể bắt đầu `CANAL` không.
3. Mầm A hoàn thành `YARD` 70 điểm, 10.000 ms.
4. Chọn Lá A, yêu cầu `CANAL` nhưng chưa hoàn thành.
5. Hỏi bản ghi `YARD` của Lá A và `YARD_V2` của Mầm A.
6. Hỏi Kênh B lần nữa.

Viết câu trả lời và assert phân biệt “đã mở cửa”, “đã bắt đầu lượt” và “đã hoàn thành biến thể”.

### Bài 4 — Callback cũ, lựa chọn lỗi và ticket sao chép

Với kho mới:

- Chọn Mầm A, bắt đầu `YARD` và giữ ticket T.
- Gọi `select("unknown","mint")`, bắt lỗi.
- Gọi `begin(CANAL)` và `begin("bad")`.
- Gửi bản sao `{...T}` cùng kết quả 80 điểm/10.000 ms.
- Gửi chính T với kết quả đó.
- Bắt đầu lượt U bằng `begin(YARD)`, sau đó gọi lại `select("family-a","mint")`.
- Gửi U với 100 điểm/1 ms.

Xác định mã phản hồi hoặc lỗi của từng bước, kết quả cuối của Mầm A và lý do chọn lại cùng ID vẫn làm U cũ.

### Bài 5 — Biên nhận hữu hạn và ảnh chụp cũ

Tạo `makeBook(2)`, chọn Mầm A một lần. Hoàn thành T1 ở `YARD` với 10 điểm/5.000 ms và giữ snapshot S.

Sau đó hoàn thành bốn lượt mới, lần lượt:

- 20 điểm/4.500 ms.
- 30 điểm/4.000 ms.
- 40 điểm/3.500 ms.
- 50 điểm/3.000 ms.

Gửi lại chính ticket T1 với dữ kiện cũ. Dự đoán phản hồi, số biên nhận, revision, kỷ lục và `clearCount`. Kiểm tra S vẫn chứa dữ kiện đầu, và thử sửa S không làm đổi kho.

Giải thích vì sao đây không phải bằng chứng retry sau khi ứng dụng khởi động lại sẽ an toàn.

### Bài 6 — Hai cách đếm khác nhau

Không sửa nơi ghi của lớp. Viết một hàm đọc từ snapshot để đếm số `levelId` gốc duy nhất đã hoàn thành trong một hồ sơ, bỏ qua mode và rules.

Tạo kho mới và cho Mầm A hoàn thành cả bốn biến thể `YARD`, `ASSIST`, `YARD_V2`, `CANAL` theo thứ tự đó; mọi lượt 60 điểm/1.000 ms. Cho Lá A qua `YARD` với 30 điểm/2.000 ms.

So sánh:

- Số biến thể duy nhất A.
- Số màn gốc duy nhất A.
- Tổng số dòng hoàn thành ở các nhân vật A.
- Hai chỉ số đầu của B.

Không dùng tên hiển thị. Chỉ phân tích khóa sau khi biết nó được tạo bởi schema của bài; không biến hàm này thành bộ nạp JSON ngoài không kiểm tra.

### Đáp án để tự đối chiếu

<details>
<summary>Mở sau khi đã tự tính và chạy thử</summary>

**Bài 1.**

| Trường | Phạm vi/hành vi |
|---|---|
| Điểm Sân thường Mầm A | Dữ kiện riêng của A/Mầm/biến thể thường; chỉ đổi bởi lượt mới hợp lệ hoặc reset rõ ràng |
| Thời gian Sân hỗ trợ Mầm A | Khác khóa với thường; không gộp hai miền kỷ lục |
| Mở Kênh A | Hình chiếu hồ sơ A theo chính sách bài; đổi khi nguồn hoàn thành của A đổi |
| Lựa chọn trên màn hình | Ngữ cảnh runtime; đổi lựa chọn tăng epoch và hủy binding cũ |
| Nút đang giữ | Trạng thái input runtime; cần xử lý release/focus; không ghi làm kỷ lục |
| Tên hồ sơ | Metadata của profile, không dùng làm ID hoặc khóa tệp trực tiếp |
| Lượt đang chờ | Sở hữu bởi ngữ cảnh lượt, không phải dữ kiện hoàn thành; đóng khi hủy/đổi ngữ cảnh |
| Cỡ chữ | Tùy chọn; phải làm rõ theo người/thiết bị/hồ sơ và cách giữ khi chuyển, không mặc định theo nhân vật |

Hai cặp phải tách: hỗ trợ/thường; lựa chọn runtime/định danh bền của hồ sơ. Cũng cần tách template nhân vật với instance.

**Bài 2.** T2 lặp trả `DUPLICATE`, bản 91 điểm trả `RESULT_CONFLICT`. Kết quả: `bestScore=90`, `bestTimeMs=10000`, `clearCount=3`, `stars=3`, revision 3. Mầm có `bestScoreSum=90` vì chỉ có một dòng biến thể; A có một biến thể duy nhất. Tổng 220 điểm của ba lượt không phải chỉ số `bestScoreSum` đã định nghĩa.

Thời gian 10.000 ms đi với T3, trong khi 90 điểm đi với T2. Nhãn UI phải phản ánh đó là hai kỷ lục riêng.

**Bài 3.** B qua Hỗ trợ có một biến thể nhưng Kênh vẫn `LOCKED`. Mầm A qua Thường làm Kênh mở trong A. Lá A nhận `STARTED` khi xin Kênh nhưng vẫn chưa có bản ghi hoàn thành Kênh; `YARD` của Lá có điểm/thời gian `null`, `clearCount=0` và 0 sao. `YARD_V2` của Mầm A cũng còn rỗng. B vẫn khóa Kênh vì tiến trình không đi qua ranh giới hồ sơ.

**Bài 4.** Chọn hồ sơ lạ ném `UNKNOWN_PROFILE` trước khi hủy T. `begin(CANAL)` trả `LOCKED`; `begin("bad")` trả `UNKNOWN_COURSE`. Cả hai không thay pending T. Bản sao T trả `CLOSED_OR_UNKNOWN` vì không phải object được cấp. Chính T áp dụng, revision 1 và một lần hoàn thành 80 điểm/10.000 ms. Chọn lại Mầm A tăng epoch; U trả `STALE_CONTEXT` và không thay kỷ lục. Điều này chứng minh invalidation theo đời ngữ cảnh, không chỉ so tên ID.

**Bài 5.** Có năm lượt mới áp dụng nên revision 5, `clearCount=5`, điểm cao nhất 50, thời gian tốt nhất 3.000 ms và 1 sao. Chỉ giữ hai biên nhận. T1 bị loại nên trả `CLOSED_OR_UNKNOWN`, không có giao dịch thứ sáu. Snapshot S vẫn revision 1 với 10 điểm/5.000 ms; sửa thuộc tính trong strict mode ném `TypeError`.

Kho mới sau khởi động không còn pending và receipt cũ. Muốn khôi phục cần schema/ID/giao dịch lưu được thiết kế thêm, không thể mang object ticket trong bộ nhớ cũ qua một tiến trình mới.

**Bài 6.** A có bốn biến thể, hai màn gốc (`yard`, `canal`), năm dòng hoàn thành phân bố trên hai nhân vật. B có 0 biến thể, 0 màn gốc. Đừng cộng số dòng rồi gọi nó là số màn duy nhất.

Một hình chiếu tối thiểu cho snapshot đã qua schema của bài:

```javascript
function uniqueBaseLevelCount(snapshot) {
  const ids = new Set();
  for (const c of snapshot.characters) {
    for (const row of c.levels) {
      if (row.clearCount > 0) {
        ids.add(JSON.parse(row.key)[0]);
      }
    }
  }
  return ids.size;
}
```

Hàm này chỉ đọc clone snapshot, không sửa nguồn. Trong sản phẩm, có thể giữ các phần khóa dưới dạng trường đã chuẩn hóa thay vì parse lại chuỗi; điều quan trọng là dùng ID nội dung chứ không dịch ngược nhãn.

</details>

## 13. Câu hỏi tự kiểm tra

1. Hai nhân vật cùng mẫu và cùng tên hiển thị có được dùng một khóa tiến trình không?
2. Vì sao một hồ sơ có thể mở Kênh cho Lá nhưng Sân thường của Lá vẫn có 0 sao?
3. Tại sao hai kỷ lục độc lập không nên hiển thị thành một lượt kỷ lục?
4. Bản gửi cùng ticket, khác thời gian nên được xử lý thế nào?
5. Nếu receipt không còn, có được suy rằng kết quả chưa được áp dụng không?
6. `APPLIED` trong ví dụ có nghĩa đã ghi ra đĩa chưa?
7. Khi xóa nhân vật đóng góp mở cửa, điều gì cần làm rõ về unlock của hồ sơ?
8. Vì sao test 80 × 10 lượt không chứng minh UI chọn đúng nhân vật trong engine?

<details>
<summary>Đối chiếu lập luận</summary>

1. Không. Mẫu và nhãn không phải instance. Khóa cần gắn với nhân vật cụ thể trong hồ sơ cụ thể.
2. Unlock là chính sách chia sẻ từ dữ kiện của Mầm. Nó không tạo thành tích cho Lá.
3. Điểm max và thời gian min có thể thuộc hai lượt khác nhau. Muốn hiện một lượt cần lưu và chọn một bản ghi lượt.
4. Trả mâu thuẫn, không đổi state đã nhận; điều tra nguồn kết quả. Không âm thầm lấy thời gian nhỏ hơn dưới cùng ticket.
5. Không. Receipt có thể bị loại hoặc chưa được nạp; chỉ lượt pending hợp lệ được phép tạo giao dịch mới.
6. Chưa. Đó là cập nhật in-memory; adapter lưu bền cần xác nhận riêng.
7. Unlock là hình chiếu của nhân vật đang tồn tại hay một sự thật vĩnh viễn của hồ sơ? Hai chính sách dẫn tới dữ liệu và quy tắc xóa khác nhau.
8. Test chỉ gọi API với ID hư cấu đúng theo fixture. Nó không chạy scene, renderer, input hay binding thật; cần kiểm tra tích hợp và quan sát phù hợp.

</details>

## 14. Checklist nghiệm thu

- [ ] Mỗi trường có phạm vi sở hữu và chính sách reset/chia sẻ ghi rõ.
- [ ] ID hồ sơ, nhân vật instance và mẫu nhân vật không bị dùng thay nhau.
- [ ] Khóa màn bao gồm các chiều cần tách kết quả, không chứa nhãn hiển thị.
- [ ] Qua biến thể hỗ trợ không ghi vào kỷ lục thường trừ khi đó là chính sách được công bố rõ.
- [ ] Thống kê hồ sơ dùng phép hợp/chiếu đúng ý nghĩa, không vô tình cộng bản sao giữa nhân vật.
- [ ] Chỉ một nơi chốt kết quả, UI không tự cộng phần thưởng khi dựng lại.
- [ ] Lặp, mâu thuẫn, hủy, thay lượt và callback sau đổi ngữ cảnh có test riêng.
- [ ] Payload sai không làm đổi state hoặc đóng nhầm lượt thật.
- [ ] Snapshot không rò quyền ghi và không tự biến đổi sau cập nhật mới.
- [ ] Nhãn “đã áp dụng” và “đã lưu bền” không bị đánh đồng.
- [ ] Giới hạn receipt, lượt đồng thời và counter được công bố, không hứa retry vô hạn.
- [ ] Build thật có kiểm tra binding hồ sơ/nhân vật, scene lifecycle, lưu/nạp và cách người chơi hiểu nhãn, ngoài test mô hình.

## 15. Tài liệu tham khảo

Các nguồn được mở kiểm tra khi biên soạn. Chúng hỗ trợ API hoặc điểm tích hợp, không xác nhận chính sách nhà kính, giới hạn dữ liệu hoặc số kiểm tra tự xây dựng của bài. Tài liệu trực tuyến có thể thay đổi; khi áp dụng, khóa phiên bản runtime/engine và đối chiếu API tương ứng.

1. [Godot — Saving games](https://docs.godotengine.org/en/stable/tutorials/io/saving_games.html): xác định dữ liệu cần giữ, serialize và khôi phục đối tượng; không tự cung cấp chính sách nhiều hồ sơ của ví dụ.
2. [Unity 6000.0 — PlayerPrefs](https://docs.unity.com/en-us/engine/6000.0/script-reference/unityengine/playerprefs): phạm vi giá trị tùy chọn địa phương và lưu ý không mã hóa. Cần tự thiết kế namespace nghiệp vụ; không dùng để chứa bí mật.
3. [ECMAScript — Map Objects](https://tc39.es/ecma262/multipage/keyed-collections.html#sec-map-objects): hành vi khóa/giá trị của Map, hữu ích để đọc cơ chế giữ object ticket của mẫu.
4. [ECMAScript — Object.freeze](https://tc39.es/ecma262/multipage/fundamental-objects.html#sec-object.freeze): đóng băng thuộc tính đối tượng; không coi một lần freeze là giải pháp bất biến sâu cho mọi kiểu dữ liệu.
5. [ECMAScript — JSON.stringify](https://tc39.es/ecma262/multipage/structured-data.html#sec-json.stringify): quy tắc serialize JSON. Khóa mảng chuỗi trong bài là hợp đồng hẹp, không phải serializer/canonicalizer tổng quát.
6. [Node.js — structuredClone](https://nodejs.org/api/globals.html#structuredclonevalue-options): API clone mà ví dụ dùng cho plain records/arrays; cần kiểm tra môi trường đích và kiểu dữ liệu thực tế trước khi chuyển sang adapter engine.

