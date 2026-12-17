# Thiết kế thông điệp, định danh thực thể và tuần tự hóa trạng thái

> **Trọng tâm bài học:** Thiết kế thông điệp, tham chiếu thực thể theo phiên/thế hệ và hai cách tuần tự hóa cho mô hình nhà kính có giới hạn rõ ràng. **Nguyên tắc cốt lõi:** Chỉ công bố trạng thái sau khi toàn bộ hợp đồng biểu diễn, ngữ cảnh và vòng đời đã được kiểm tra; một DTO giải mã hợp lệ không tự tạo quyền hay biến kế hoạch gameplay thành giao dịch đã xác nhận.

## Mục tiêu học tập

Sau khi hoàn thành bài, người học có thể:

1. Phân biệt yêu cầu, sự kiện đã xác nhận, ảnh chụp đầy đủ và phần thay đổi, rồi ghi rõ bên nào được phát từng loại.
2. Thiết kế tham chiếu thực thể có phạm vi phiên và thế hệ, thay vì dùng địa chỉ bộ nhớ hoặc chỉ số trong mảng.
3. Chọn miền số, đơn vị và quy tắc lượng tử hóa trước khi viết bộ mã hóa.
4. Đọc và ghi cùng một hợp đồng bằng JSON và nhị phân, có kiểm tra độ dài, phiên bản và số lượng phần tử.
5. Tách giải mã hợp lệ khỏi quyền gửi, tính mới, điều kiện gameplay và thao tác công bố.
6. Tạo ca kiểm thử vòng đi–về, tham chiếu cũ, ảnh chụp bị cắt, tràn giới hạn và lỗi không làm thay đổi bản hiện hành.

Trong một trò chơi mạng, hai máy không chia sẻ cùng một đối tượng trong bộ nhớ. Chúng chỉ trao đổi những biểu diễn hữu hạn của điều người chơi yêu cầu và điều mô phỏng đã xác nhận. Bài này xây dựng hợp đồng đó cho một nhà kính ảo: một robot giúp việc mang nước tới luống cây. Không có chiến đấu, không mở socket và không gửi lưu lượng mạng thật.

Mục tiêu không phải chọn một định dạng “nhanh nhất”. Ta cần một thông điệp có ý nghĩa rõ ràng, một tham chiếu không trỏ nhầm sang vòng đời khác, và một bộ đọc không công bố nửa trạng thái khi dữ liệu chưa đạt hợp đồng. Bộ mã cuối bài dùng JavaScript độc lập để người học kiểm tra các quyết định này trước khi nối vào engine.

## 1. Kiến thức đầu vào và phạm vi

Cần biết object, array, hàm, số nguyên, luồng cập nhật trò chơi và khái niệm client/server. Không cần một tài khoản dịch vụ, thư viện truyền mạng hay engine cài sẵn. Khi chuyển ví dụ sang dự án thật, cần hiểu thêm API spawn/despawn, ngữ cảnh scene và cơ chế xác thực của nền tảng đó.

### 1.1. Phạm vi của minh họa

Mã thực thi chỉ có hai loại thông điệp: `SNAPSHOT` và `WATER_REQUEST`. Nó minh họa ảnh chụp đầy đủ, không cài delta, đồng bộ vật lý, nén, mã hóa bí mật, gửi lại, tạo kết nối hoặc chứng minh an toàn hệ thống. Nguồn giả `"server"` trong test là dấu do bộ điều hợp tin cậy cung cấp, không phải chữ ký và không phải cách xác thực một máy.

Một lần gọi bộ giải mã nhận đúng một khối byte đã được phân ranh giới. Prefix độ dài giúp kiểm tra khối đó, nhưng mã không gom các mảnh từ stream. Các khác biệt này được giữ công khai để kết quả kiểm thử trong bộ nhớ không bị hiểu thành bằng chứng về mạng thực.

## 2. Thiết kế ý nghĩa trước khi chọn byte

Một biến có tên `water` có thể là lượng nước robot muốn dùng, lượng nước máy chủ chấp nhận, độ ẩm hiện tại của luống hoặc con số HUD đang hiển thị. Cả bốn đều có thể là số nguyên, nhưng không thể đổi chỗ cho nhau.

Hãy mô tả mỗi loại thông điệp bằng một câu có chủ ngữ:

- Client **đề nghị** robot thuộc quyền điều khiển của nó chuyển tối đa ba đơn vị nước.
- Authority **xác nhận** một lần chuyển đã xảy ra theo luật mô phỏng.
- Authority **công bố** ảnh chụp các thực thể đang có trong căn phòng.
- Client **trình bày** dữ kiện đã được nhận, không biến lời đề nghị thành kết quả.

| Loại | Nội dung cốt lõi | Khi lặp lại | Khi bị bỏ lỡ |
|---|---|---|---|
| Yêu cầu | Ý định và đối tượng tham chiếu | Cần chính sách định danh yêu cầu và xử lý lặp | Có thể cần gửi lại hoặc báo chưa biết kết quả |
| Sự kiện xác nhận | Một thay đổi đã được commit | Không được nhân đôi hiệu ứng kinh tế | Cần lịch sử, bù trạng thái hoặc cơ chế phục hồi |
| Full snapshot | Toàn bộ trạng thái trong phạm vi đã định | Bản cùng revision phải có cùng nghĩa | Bản mới hơn có thể thay thế bản cũ |
| Delta | Phần khác biệt so với baseline xác định | Phụ thuộc thiết kế phép toán và thứ tự | Thiếu baseline thì không được áp dụng tùy tiện |

Trong ví dụ, yêu cầu không mang `targetWaterAfter` vì client không có quyền quyết định kết quả. Nó chỉ mang `amount` trong miền cho phép. Ảnh chụp mới chứa lượng nước hiện hành của robot và luống.

### 2.1. Thẻ thông điệp là một kiểu hợp, không phải mọi field đều tùy chọn

Một object gom tất cả field thành tùy chọn thường tạo ra trạng thái vô nghĩa: có cả `entities` lẫn `target` nhưng không rõ đang đề nghị hay xác nhận. Thay vào đó, chọn một thẻ `kind` rồi kiểm tra đúng tập field của nhánh đó.

`SNAPSHOT` phải có tick và danh sách thực thể; không có actor. `WATER_REQUEST` phải có actor, target và amount; không có danh sách thực thể. Field thiếu hay thừa đều làm bản v1 của bài từ chối. Đây là lựa chọn tương thích nghiêm ngặt của ví dụ, không phải yêu cầu mọi giao thức đều phải từ chối field chưa biết.

Không dùng một thẻ “custom” để chuyển cả một object engine tùy ý. Cách đó chỉ dời câu hỏi về schema vào bên trong payload và khiến việc xét giới hạn khó hơn.

### 2.2. Viết rõ điều không có trong dữ liệu

Thông điệp của bài không mang mật khẩu, định danh tài khoản, chuỗi chat, tài sản đồ họa, function hay tham chiếu Node. Nội dung người chơi nhìn thấy được dựng từ trạng thái và catalog cục bộ. Do vậy, thay ngôn ngữ giao diện không làm thay đổi mã thực thể hoặc kiểu thông điệp.

Nếu dự án bổ sung chuỗi tên hiển thị, đó là một thay đổi có hợp đồng riêng: giới hạn byte, chuẩn Unicode, cách escape khi hiển thị, quyền sửa và chính sách lưu. Không suy rằng một field “string” đã giải quyết đủ những điều đó.

## 3. Định danh phải sống lâu hơn một con trỏ, nhưng không lâu vô hạn

Chỉ số `entities[2]` là vị trí trong một mảng hiện tại. Sau khi robot A rời phòng, phần tử thứ ba có thể là luống B. Địa chỉ bộ nhớ còn tệ hơn vì không có ý nghĩa tương ứng trên máy khác.

Một tham chiếu của bài có ba thành phần về mặt ngữ nghĩa:

`(epoch của phòng, id thực thể, gen của vòng đời)`.

`epoch` đặt tại envelope, còn `id` và `gen` nằm trong từng tham chiếu. Hai thành phần ref không đứng một mình ngoài envelope hoặc context đã biết.

| Tên | Trả lời câu hỏi | Không được dùng thay cho |
|---|---|---|
| Định danh kết nối | Thông điệp đến từ tuyến truyền nào? | Người thật hoặc thực thể |
| Slot người chơi | Ai đang tham gia lượt này? | Mã thiết bị vật lý |
| ID thực thể | Đây là vật thể mạng nào trong epoch? | Chỉ số mảng hay tên hiển thị |
| Generation | Đây là lần tồn tại thứ mấy của ID đó? | Revision của toàn thế giới |
| Tick | Trạng thái thuộc bước mô phỏng nào? | Thời điểm byte tới client |
| Sequence/revision | Đây là bản nào của một dòng dữ liệu? | Phiên bản schema |
| Phiên bản giao thức | Những byte/field này được hiểu theo hợp đồng nào? | Nội dung map hoặc phiên hiện hành |

### 3.1. Thực thể được tái sử dụng cần generation

Luống mang `id=7, gen=1` biến mất. Sau đó một luống mới được cấp lại `id=7, gen=2`. Một yêu cầu tưới đang chờ từ trước vẫn chỉ `7:1`, nên không được tưới nhầm `7:2`.

Generation phải được cấp bởi nơi sở hữu vòng đời. Đổi tên, dịch chuyển hoặc sửa lượng nước không làm tăng generation. Hủy rồi tạo một vật thể độc lập có thể cần tăng generation, ngay cả khi hình ảnh giống hệt.

Trong cùng một generation, vai trò helper/luống là bất biến trong mô hình. Nếu muốn biến một luống thành robot bằng cùng ID, phải thiết kế một luật chuyển loại riêng hoặc một vòng đời mới. Bộ replica từ chối đổi role âm thầm trên cùng tham chiếu.

### 3.2. Epoch ngăn dữ liệu scene cũ đi vào scene mới

Sequence nhỏ không tự động có nghĩa “bản đầu tiên của phiên mới”. Nếu client đang ở phòng khác nhưng vẫn nhận callback cũ, đặt sequence về 1 mà không có epoch sẽ tạo nhầm lẫn.

Mã tạo `new Replica(9)` từ một quyết định chọn context của ứng dụng. Replica đó không tự chuyển sang epoch 10 chỉ vì nhận một thông điệp ghi số 10. Khi ứng dụng đã cho phép vào phòng mới, nó tạo replica mới hoặc thực hiện thủ tục thay baseline có kiểm soát.

Con số epoch của bài là nhãn phiên trong bộ nhớ, không phải nguồn bí mật. Một triển khai thật còn phải ràng buộc nhãn đó với phiên và tuyến đã xác thực.

### 3.3. Không quên lịch sử khi vật thể biến mất khỏi full snapshot

Full snapshot kế tiếp không có ID 7 nghĩa là ID đó không còn trong tập thực thể của phòng đang quan sát. Replica vẫn nhớ generation cao nhất đã thấy của ID 7. Nếu bỏ lịch sử ngay khi vật thể biến mất, một bản mới về sequence nhưng chứa vòng đời cũ có thể tái tạo nhầm nó.

Ví dụ giới hạn lịch sử ở 16 ID khác nhau trong một epoch và từ chối cả snapshot khi vượt giới hạn. Nó không xóa tùy ý một mục cũ để “giải phóng chỗ”. Chính sách thật phải dựa trên giới hạn số vòng đời, thời gian sống thông điệp và thủ tục tái đồng bộ; không thể vừa quên mọi dấu vết vừa tuyên bố không bao giờ nhận nhầm vòng đời.

Generation 16 bit không được quay vòng âm thầm từ 65535 về 1 trong cùng epoch. Bài chọn dừng/đổi context có kiểm soát khi không còn miền số. Một thiết kế dùng phép so sánh modulo phải chứng minh thêm cửa sổ dữ liệu cũ; mã này không dùng cách đó.

## 4. Hợp đồng nhà kính: đơn vị, miền số và quyền phát

Nhà kính minh họa là một căn phòng 2D nhỏ. Trục x sang phải, y lên trên. Tọa độ mạng được biểu diễn bằng milimét nguyên, không phải pixel. Góc quay, vận tốc, layer render và đường dẫn texture không cần cho hai tác vụ đang học nên không có trên wire.

### 4.1. Hai vai trò thực thể

| Field | Helper, `role=1` | Luống, `role=2` |
|---|---|---|
| `id` | 1…65535 trong epoch | Cùng miền |
| `gen` | 1…65535 | Cùng miền |
| `xMm, yMm` | −32768…32767 mm | Cùng miền |
| `water` | Nước trong bình: 0…20 đơn vị | Nước trong luống: 0…100 đơn vị |

Một đơn vị nước là một lượng gameplay giả định, không phải lít. Đặt cùng tên field không làm hai sức chứa bằng nhau; validator xét role trước khi xét miền water.

Khi game lớn hơn phòng khoảng 65,5 m mỗi chiều, không tăng giới hạn bằng cách để số tự tràn. Có thể đổi hệ tọa độ theo ô vùng, dùng số nguyên rộng hơn, hoặc tăng bước lượng tử. Mỗi lựa chọn cần phiên bản và sai số được công bố.

### 4.2. Envelope ảnh chụp

```json
{
  "v": 1,
  "kind": "SNAPSHOT",
  "epoch": 9,
  "seq": 1,
  "tick": 100,
  "entities": [
    { "id": 1, "gen": 1, "role": 1, "xMm": 0, "yMm": 0, "water": 10 },
    { "id": 7, "gen": 1, "role": 2, "xMm": 2000, "yMm": 0, "water": 20 }
  ]
}
```

Authority phát snapshot. `seq` tăng trong dòng snapshot của một epoch; `tick` không được lùi khi seq tăng. Nhiều snapshot có thể có cùng tick nếu mô hình ứng dụng cho phép các lần công bố trong một bước. Bộ mã không diễn giải tick thành mili giây hay thời gian đồng hồ.

Snapshot đầy đủ chứa tối đa tám thực thể đang hoạt động trong đúng căn phòng này. Nó không phải toàn bộ thế giới của một MMO. Nếu bổ sung interest management, phải có scope/baseline riêng; việc biến mất khỏi tập quan tâm không tự chứng minh vật thể đã bị hủy trên authority.

### 4.3. Envelope yêu cầu

```json
{
  "v": 1,
  "kind": "WATER_REQUEST",
  "epoch": 9,
  "seq": 1,
  "actor": { "id": 1, "gen": 1 },
  "target": { "id": 7, "gen": 1 },
  "amount": 3
}
```

Đây là đề nghị chuyển **tối đa** ba đơn vị, với amount hợp lệ 1…5. Nếu bình còn hai đơn vị, hoặc luống chỉ còn chỗ cho một đơn vị, bộ lập kế hoạch của bài tính lượng hiệu lực nhỏ nhất của ba giới hạn.

Sequence của request là dòng khác với sequence snapshot. Cùng giá trị 1 không có nghĩa request đã được xác nhận bởi snapshot 1. Muốn trả lời từng yêu cầu, dự án phải thêm receipt có định danh dòng yêu cầu và trạng thái commit. Mã hiện tại chỉ trả kế hoạch kiểm tra trong bộ nhớ, không thực thi giao dịch.

### 4.4. Bốn cổng kiểm tra độc lập

Một yêu cầu có thể qua schema mà vẫn không được thực hiện:

1. **Biểu diễn:** có đúng field, kiểu và miền số không?
2. **Ngữ cảnh:** epoch và vòng đời còn đúng không?
3. **Nguồn/quyền:** tuyến kết nối tin cậy được gắn với actor nào?
4. **Luật gameplay tại commit:** khoảng cách, tài nguyên, mục tiêu và thứ tự giao dịch còn hợp lệ không?

Hàm `planWater` dùng binding do adapter cung cấp để minh họa cổng thứ ba. Nó chưa kiểm tra khoảng cách, đường đi, hàng đợi request, nhịp sử dụng hay cạnh tranh tài nguyên giữa nhiều yêu cầu. Không thể gọi nó hai lần trên cùng snapshot rồi commit cả hai kết quả mà không kiểm tra lại trạng thái.

## 5. Chọn JSON hay nhị phân bằng câu hỏi cụ thể

JSON phù hợp khi cần quan sát field nhanh, làm fixture và đối chiếu hợp đồng. Nhị phân giúp kiểm soát chính xác kích thước và kiểu số trong một profile nhỏ. Cả hai đều cần cùng schema và cùng luật gameplay; định dạng nhị phân không tự có quyền cao hơn.

Bài dùng cả hai để so sánh **cùng một dữ kiện**, chứ không so một JSON chứa mọi metadata với nhị phân bỏ mất field.

| Tiêu chí | JSON profile của bài | Nhị phân profile của bài |
|---|---|---|
| Quan sát thủ công | Dễ thấy tên field | Cần bảng offset/bộ đọc |
| Kích thước ví dụ hai thực thể | 176 byte UTF-8 | 37 byte, đã gồm prefix |
| Độ dài mảng | Qua schema và giới hạn byte | Count và công thức độ dài |
| Số nguyên | Phải kiểm tra trước và sau parse | Kiểu cố định vẫn cần kiểm tra miền |
| Thêm field | V1 nghiêm ngặt sẽ từ chối | Phải đổi layout/phiên bản rõ ràng |
| Trình bày canonical | Thứ tự field do encoder quy định | Thứ tự byte do layout quy định |
| Xác thực/quyền gửi | Không cung cấp | Không cung cấp |

Số byte trên là phép đếm thật của chương trình cho fixture, không phải benchmark thời gian chạy hay số byte trên đường truyền. Header của transport, mã hóa, gói lại, nén và gom nhiều message đều nằm ngoài phép đếm.

### 5.1. JSON của ví dụ là một profile hẹp

Bộ đọc chỉ nhận UTF-8, không nhận BOM, rồi dùng JSON.parse và kiểm tra schema. Cuối cùng nó yêu cầu chuỗi đầu vào bằng đúng cách encoder viết lại DTO đã chuẩn hóa.

Quy tắc cuối có nghĩa: thứ tự field, số không dư và danh sách entity đã sắp xếp đều phải đúng profile. JSON hợp chuẩn nhưng có khoảng trắng đầu dòng sẽ bị từ chối. Đây là lựa chọn sư phạm để có một biểu diễn ổn định và không chấp nhận các dạng mà JSON.parse đã làm mất khác biệt, chẳng hạn khóa lặp.

Nó **không** được quảng cáo là thư viện canonical JSON tổng quát hay triển khai RFC 8785. Nó cũng không cho phép mọi cây JSON. Kích thước đầu vào tối đa là 4096 byte và schema sau parse rất nông; dự án nhận loại dữ liệu rộng hơn phải lựa chọn parser, giới hạn độ sâu, số node và ngân sách bộ nhớ phù hợp trước khi phát hành.

Một định dạng thực tế cho phép bỏ qua field chưa biết cũng có thể hợp lý. Khi đó, cần cơ chế tương thích/schema thư viện rõ ràng, chứ không vừa bỏ qua field vừa khẳng định cùng chuỗi byte canonical.

### 5.2. Số nguyên không đồng nghĩa số JavaScript bất kỳ

Field id không phải số thực. Giá trị 1,5, NaN hoặc Infinity đều bị loại trước khi ghi byte. Các giới hạn 16/32 bit của bài nằm trong miền số nguyên biểu diễn chính xác của JavaScript.

Nếu chuyển sang ID 64 bit, không đọc tùy ý vào Number rồi hy vọng JSON sửa lại. Hãy chọn biểu diễn nhất quán như chuỗi thập phân đã chuẩn hóa hoặc một kiểu nguyên hỗ trợ trong codec, rồi kiểm tra giao tiếp với ngôn ngữ còn lại. BigInt cũng không tự được JSON.stringify xử lý như một số JSON thông thường.

Vấn đề này là hợp đồng kiểu dữ liệu, không phải chỉ là một tối ưu kích thước.

## 6. Bố trí byte: ghi gì, đọc đúng bấy nhiêu

Mọi trường nhiều byte trong profile nhị phân dùng big-endian. Không dùng mặc định máy phát và không dựa vào cách một struct C/C++ tự chèn padding. Các offset được tính trong khối ứng dụng, không phải offset của một gói IP.

### 6.1. Header chung

| Offset byte | Số byte | Nội dung |
|---:|---:|---|
| 0 | 2 | Độ dài phần sau prefix, không tính chính hai byte này |
| 2 | 1 | Phiên bản, luôn 1 |
| 3 | 1 | Tag: 1 là snapshot, 2 là request |
| 4 | 4 | Epoch, số nguyên không dấu |
| 8 | 4 | Sequence, số nguyên không dấu |

Với snapshot, thêm tick bốn byte tại offset 12, count một byte tại 16, rồi count bản ghi bắt đầu từ 17.

### 6.2. Bản ghi thực thể mười byte

| Offset tương đối | Số byte | Field |
|---:|---:|---|
| 0 | 2 | id |
| 2 | 2 | generation |
| 4 | 1 | role |
| 5 | 2 | xMm có dấu |
| 7 | 2 | yMm có dấu |
| 9 | 1 | water |

Kích thước full snapshot là `17 + 10n` byte, n từ 0 đến 8. Hai thực thể cần 37 byte; tám thực thể cần 97 byte. Count không được tin trước khi kiểm tra đồng thời cả giới hạn tám phần tử và độ dài thực tế.

Request không có tick/count. Sau header chung là actor id/gen, target id/gen, mỗi thành phần hai byte, rồi amount một byte: tổng 21 byte.

### 6.3. Vì sao kiểm tra cả prefix và công thức layout?

Prefix khớp không chứng minh count đúng. Count hợp lệ không chứng minh khối còn đủ byte cho bản ghi cuối. Chỉ đọc nếu cả hai khớp; không tự đệm byte thiếu bằng zero và không lặng lẽ bỏ phần đuôi.

Đối với một stream có thể cắt/gộp dữ liệu tùy ý, adapter phải có bộ gom frame riêng: giữ phần chưa đủ, giới hạn tổng chờ, tách đúng từng frame và xử lý kết thúc không hoàn chỉnh. Bài không triển khai adapter đó. Đối với một API đã đưa sẵn message hoàn chỉnh, không thêm một bộ gom không cần thiết chỉ vì thấy prefix.

Giới hạn `LIMIT.frame=512` là trần mô hình ứng dụng, không phải MTU an toàn hay bảo đảm không phân mảnh của bất kỳ transport nào.

### 6.4. Chú ý view của một buffer

Một Uint8Array có thể chỉ nhìn một đoạn của ArrayBuffer lớn hơn. Tạo DataView chỉ từ buffer mà bỏ byteOffset sẽ đọc nhầm các byte phía trước đoạn cần giải mã.

Mã dùng đủ ba tham số buffer, byteOffset và byteLength; test đặt frame ở offset 7 rồi chỉ đưa subarray đúng phạm vi. SharedArrayBuffer không được hỗ trợ trong mô hình để tránh giả định về ghi đồng thời. Dữ liệu sau decode được sao sang DTO độc lập, không giữ tham chiếu vào buffer bên ngoài.

## 7. Lượng tử hóa là quyết định thiết kế, không phải phép cast

Tọa độ cục bộ dạng mét được đưa vào `toMm`. Hàm kiểm tra miền, nhân 1000 rồi làm tròn theo Math.round. Lượng tử nhỏ nhất là 1 mm; sai số riêng của phép làm tròn tối đa khoảng 0,5 mm trong miền được xét, có dung sai số thực nhỏ trong assertion.

Nếu actor ở 1,23456 m, DTO có 1235 mm, khi đọc lại là 1,235 m. Không thể yêu cầu khôi phục chính xác 1,23456 m từ 1235 mm. Kiểm thử vòng đi–về vì thế có hai hợp đồng:

- DTO nguyên hợp lệ đi qua encode/decode phải bằng chính DTO.
- Tọa độ thực qua lượng tử hóa chỉ phải nằm trong sai số đã công bố.

Không tự lượng tử hóa một lần theo mét ở client rồi lần nữa theo pixel ở server. Hãy tách tọa độ mô phỏng, DTO mạng và tọa độ render thành ba bước có đơn vị rõ ràng.

Quy tắc làm tròn tại điểm nửa đơn vị cũng cần được khóa khi triển khai đa ngôn ngữ. Test JavaScript trong bài không chứng minh một thư viện khác dùng cùng quy tắc. Các vị trí lớn hơn miền số phải trả lỗi hoặc dùng vùng tọa độ mới, không clamp âm thầm thành một điểm sát tường nếu đó không phải luật dự án.

## 8. Luồng tiếp nhận và công bố không bị nửa chừng

```mermaid
flowchart TD
  A["Adapter đưa một frame hoàn chỉnh và nguồn đã xác lập"] --> B["Kiểm tra byte cap và framing"]
  B --> C["Đọc version và loại thông điệp"]
  C --> D["Kiểm tra field, miền số và giới hạn mảng"]
  D --> E["Tạo DTO độc lập, bất biến"]
  E --> F{"Đúng epoch và loại dòng dữ liệu?"}
  F -- "Không" --> X["Từ chối, giữ bản hiện hành"]
  F -- "Có" --> G{"Snapshot mới, lặp hay cũ?"}
  G -- "Cũ" --> S["Bỏ qua bản cũ"]
  G -- "Cùng seq khác nghĩa" --> X
  G -- "Mới" --> H["Kiểm tra generation và role trên bản staging"]
  H --> I{"Đủ lịch sử và toàn bộ thực thể hợp lệ?"}
  I -- "Không" --> X
  I -- "Có" --> J["Đổi current bằng một lần công bố"]
  J --> K["Adapter render đọc bản đã xác nhận"]
```

Cùng sequence và cùng nội dung là lặp; cùng sequence nhưng khác nội dung là mâu thuẫn. Không chọn “bản tới sau thắng” cho hai thông điệp tự nhận cùng revision. Nếu đó là kiểu dữ liệu cho phép sửa cùng revision, hợp đồng sequence đã không còn làm đúng việc của nó.

Một snapshot đầy đủ có thể nhảy từ seq 3 tới seq 7 mà vẫn dùng được nếu epoch, tick, generation và mọi field đều đạt hợp đồng. Ngược lại, một delta dựa vào seq 3 không thể áp lên seq 7 chỉ vì nó “mới”. Không mang chính sách của full snapshot sang delta.

Replica clone lịch sử generation để kiểm tra staging, rồi mới thay cả history/current/text. Khi một entity lỗi ở cuối danh sách, những entity ở đầu danh sách không được thay vào bản đang hiển thị. Đây là nguyên tắc công bố nguyên khối trong mô hình đồng bộ một luồng, không phải một giao dịch phân tán hay bảo đảm atomic của engine.

## 9. Ví dụ hoàn chỉnh: hai codec và một vòng đời của luống cây

### 9.1. Đầu vào, đầu ra và cách chạy

Lưu khối JavaScript sau thành một tệp `lesson.mjs` trong thư mục thực hành của người học và chạy bằng Node.js 22 trở lên. Chương trình chỉ xử lý object và byte trong bộ nhớ, không mở mạng hoặc ghi tệp. Node cung cấp TextEncoder, TextDecoder, Uint8Array và DataView dùng trong ví dụ.

Đầu vào đầu tiên có robot `1:1` mang 10 đơn vị nước và luống `7:1` có 20 đơn vị. Request lượng 3 tạo kế hoạch robot còn 7, luống thành 23. Kế hoạch không commit vào replica.

Tiếp theo, snapshot 2 bỏ luống khỏi tập đang tồn tại; snapshot 3 tạo lại ID 7 ở generation 2, water 0. Request cũ tới `7:1` bị từ chối, request mới tới `7:2` tạo kế hoạch luống thành 3. Fixture này kiểm tra định danh vòng đời, không giả lập engine spawn/despawn.

Các assert ở cuối khối là một phần chương trình. Khi assertion sai, tiến trình ném lỗi thay vì in một báo cáo thành công. Số lượng test là số lần kiểm tra dữ kiện trong một bộ fixture cố định, không phải số người chơi hay phép đo hiệu năng.

```javascript
// Chạy bằng Node.js 22+: node lesson.mjs
// Mô hình trong bộ nhớ; không mở socket, không ghi tệp.
const U32 = 0xffffffff;
const LIMIT = Object.freeze({ active: 8, history: 16, frame: 512, json: 4096 });
const enc = new TextEncoder();
const dec = new TextDecoder("utf-8", { fatal: true });
let checks = 0;
function ok(x, why = "assertion") {
  checks++;
  if (!x) throw new Error(why);
}
function mustFail(fn, label) {
  let failed = false;
  try { fn(); } catch { failed = true; }
  ok(failed, label);
}
function reject(code) { throw new Error(code); }
function integer(x, lo, hi, code) {
  if (!Number.isSafeInteger(x) || x < lo || x > hi) reject(code);
  return Object.is(x, -0) ? 0 : x;
}
function exact(o, names) {
  if (o === null || typeof o !== "object" ||
      Object.getPrototypeOf(o) !== Object.prototype) reject("OBJECT");
  const got = Object.keys(o).sort();
  const want = [...names].sort();
  if (got.length !== want.length ||
      got.some((k, i) => k !== want[i])) reject("FIELDS");
}
function ref(o) {
  exact(o, ["id", "gen"]);
  return Object.freeze({
    id: integer(o.id, 1, 65535, "ID"),
    gen: integer(o.gen, 1, 65535, "GEN")
  });
}
function entity(o) {
  exact(o, ["id", "gen", "role", "xMm", "yMm", "water"]);
  const role = integer(o.role, 1, 2, "ROLE");
  return Object.freeze({
    id: integer(o.id, 1, 65535, "ID"),
    gen: integer(o.gen, 1, 65535, "GEN"),
    role,
    xMm: integer(o.xMm, -32768, 32767, "X"),
    yMm: integer(o.yMm, -32768, 32767, "Y"),
    water: integer(o.water, 0, role === 1 ? 20 : 100, "WATER")
  });
}
function message(o) {
  if (o?.kind === "SNAPSHOT") {
    exact(o, ["v", "kind", "epoch", "seq", "tick", "entities"]);
    if (o.v !== 1) reject("VERSION");
    if (!Array.isArray(o.entities) || o.entities.length > LIMIT.active)
      reject("COUNT");
    const entities = Array.from(o.entities, entity).sort((a, b) => a.id - b.id);
    if (entities.some((e, i) => i > 0 && e.id === entities[i - 1].id))
      reject("DUPLICATE_ID");
    return Object.freeze({
      v: 1, kind: "SNAPSHOT",
      epoch: integer(o.epoch, 1, U32, "EPOCH"),
      seq: integer(o.seq, 1, U32, "SEQ"),
      tick: integer(o.tick, 0, U32, "TICK"),
      entities: Object.freeze(entities)
    });
  }
  if (o?.kind === "WATER_REQUEST") {
    exact(o, ["v", "kind", "epoch", "seq", "actor", "target", "amount"]);
    if (o.v !== 1) reject("VERSION");
    return Object.freeze({
      v: 1, kind: "WATER_REQUEST",
      epoch: integer(o.epoch, 1, U32, "EPOCH"),
      seq: integer(o.seq, 1, U32, "SEQ"),
      actor: ref(o.actor), target: ref(o.target),
      amount: integer(o.amount, 1, 5, "AMOUNT")
    });
  }
  reject("KIND");
}
function plainBytes(bytes, cap) {
  if (!(bytes instanceof Uint8Array) ||
      !(bytes.buffer instanceof ArrayBuffer) ||
      bytes.byteLength > cap) reject("BYTES");
}
function jsonText(o) { return JSON.stringify(message(o)); }
function encodeJSON(o) {
  const bytes = enc.encode(jsonText(o));
  if (bytes.length > LIMIT.json) reject("JSON_CAP");
  return bytes;
}
function decodeJSON(bytes) {
  plainBytes(bytes, LIMIT.json);
  if (bytes.length === 0) reject("EMPTY");
  // Profile này không cho BOM, khoảng trắng dư hoặc cách viết số khác.
  if (bytes[0] === 0xef && bytes[1] === 0xbb && bytes[2] === 0xbf)
    reject("BOM");
  const text = dec.decode(bytes);
  const normalized = message(JSON.parse(text));
  if (text !== JSON.stringify(normalized)) reject("NON_PROFILE_JSON");
  return normalized;
}
function encodeBinary(o) {
  const m = message(o);
  const size = m.kind === "SNAPSHOT" ? 17 + 10 * m.entities.length : 21;
  const bytes = new Uint8Array(size);
  const v = new DataView(bytes.buffer);
  v.setUint16(0, size - 2, false); // BE; không gồm chính prefix.
  v.setUint8(2, 1);
  v.setUint8(3, m.kind === "SNAPSHOT" ? 1 : 2);
  v.setUint32(4, m.epoch, false);
  v.setUint32(8, m.seq, false);
  if (m.kind === "SNAPSHOT") {
    v.setUint32(12, m.tick, false);
    v.setUint8(16, m.entities.length);
    m.entities.forEach((e, i) => {
      const p = 17 + i * 10;
      v.setUint16(p, e.id, false);
      v.setUint16(p + 2, e.gen, false);
      v.setUint8(p + 4, e.role);
      v.setInt16(p + 5, e.xMm, false);
      v.setInt16(p + 7, e.yMm, false);
      v.setUint8(p + 9, e.water);
    });
  } else {
    v.setUint16(12, m.actor.id, false);
    v.setUint16(14, m.actor.gen, false);
    v.setUint16(16, m.target.id, false);
    v.setUint16(18, m.target.gen, false);
    v.setUint8(20, m.amount);
  }
  return bytes;
}
function decodeBinary(bytes) {
  plainBytes(bytes, LIMIT.frame);
  if (bytes.length < 12) reject("SHORT_HEADER");
  const v = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
  if (v.getUint16(0, false) !== bytes.length - 2) reject("LENGTH");
  if (v.getUint8(2) !== 1) reject("VERSION");
  const common = {
    v: 1, epoch: v.getUint32(4, false), seq: v.getUint32(8, false)
  };
  const tag = v.getUint8(3);
  if (tag === 1) {
    if (bytes.length < 17) reject("SHORT_SNAPSHOT");
    const count = v.getUint8(16);
    if (count > LIMIT.active || bytes.length !== 17 + count * 10)
      reject("SNAPSHOT_LENGTH");
    const entities = [];
    for (let i = 0; i < count; i++) {
      const p = 17 + i * 10;
      entities.push({
        id: v.getUint16(p, false), gen: v.getUint16(p + 2, false),
        role: v.getUint8(p + 4),
        xMm: v.getInt16(p + 5, false), yMm: v.getInt16(p + 7, false),
        water: v.getUint8(p + 9)
      });
    }
    return message({
      ...common, kind: "SNAPSHOT",
      tick: v.getUint32(12, false), entities
    });
  }
  if (tag === 2) {
    if (bytes.length !== 21) reject("REQUEST_LENGTH");
    return message({
      ...common, kind: "WATER_REQUEST",
      actor: { id: v.getUint16(12, false), gen: v.getUint16(14, false) },
      target: { id: v.getUint16(16, false), gen: v.getUint16(18, false) },
      amount: v.getUint8(20)
    });
  }
  reject("KIND");
}
function toMm(metres) {
  if (!Number.isFinite(metres) || metres < -32.768 || metres > 32.767)
    reject("METRES");
  return integer(Math.round(metres * 1000), -32768, 32767, "QUANTIZE");
}
function sameRef(a, b) { return a.id === b.id && a.gen === b.gen; }

// Đây là một replica của full snapshot trong MỘT epoch đã được adapter chọn.
// "server" chỉ là dấu nguồn giả của test, KHÔNG phải xác thực mạng.
class Replica {
  #epoch; #current = null; #history = new Map(); #text = "";
  constructor(epoch) { this.#epoch = integer(epoch, 1, U32, "EPOCH"); }
  get current() { return this.#current; }
  accept(raw, trustedSource) {
    if (trustedSource !== "server") reject("SOURCE");
    const s = message(raw);
    if (s.kind !== "SNAPSHOT" || s.epoch !== this.#epoch) reject("CONTEXT");
    const text = JSON.stringify(s);
    if (this.#current) {
      if (s.seq < this.#current.seq) return "STALE";
      if (s.seq === this.#current.seq) {
        if (text !== this.#text) reject("SEQ_CONFLICT");
        return "DUPLICATE";
      }
      if (s.tick < this.#current.tick) reject("TICK_BACKWARD");
    }
    const staged = new Map(this.#history);
    for (const e of s.entities) {
      const active = this.#current?.entities.find(x => x.id === e.id);
      const lastGen = staged.get(e.id);
      const continuing = active && active.gen === e.gen;
      if (continuing && active.role !== e.role) reject("ROLE_CHANGED");
      if (!continuing && lastGen !== undefined && e.gen <= lastGen)
        reject("RETIRED_GENERATION");
      staged.set(e.id, e.gen);
    }
    if (staged.size > LIMIT.history) reject("HISTORY_CAP");
    this.#history = staged;
    this.#current = s;
    this.#text = text;
    return "APPLIED";
  }
}

// Chỉ lập một kế hoạch từ một snapshot đã chọn; KHÔNG commit trò chơi.
// binding là dữ liệu adapter/authority cung cấp, không lấy từ request.
function planWater(rawRequest, rawSnapshot, binding) {
  const r = message(rawRequest), s = message(rawSnapshot);
  if (r.kind !== "WATER_REQUEST" || s.kind !== "SNAPSHOT") reject("KIND");
  if (r.epoch !== s.epoch || binding.epoch !== s.epoch) reject("CONTEXT");
  if (!sameRef(r.actor, binding.actor)) reject("ACTOR_BINDING");
  const actor = s.entities.find(e => sameRef(e, r.actor));
  const target = s.entities.find(e => sameRef(e, r.target));
  if (!actor || !target) reject("MISSING_OR_OLD_REF");
  if (actor.role !== 1 || target.role !== 2) reject("ROLE_PAIR");
  const effective = Math.min(r.amount, actor.water, 100 - target.water);
  if (effective === 0) reject("NO_TRANSFER");
  return Object.freeze({
    snapshotSeq: s.seq, requestSeq: r.seq, effective,
    actorWaterAfter: actor.water - effective,
    targetWaterAfter: target.water + effective
  });
}

function clone(x) { return JSON.parse(JSON.stringify(x)); }
function equal(a, b, why) { ok(JSON.stringify(a) === JSON.stringify(b), why); }
const helper = { id: 1, gen: 1, role: 1, xMm: 0, yMm: 0, water: 10 };
const bed = { id: 7, gen: 1, role: 2, xMm: 2000, yMm: 0, water: 20 };
const base = { v: 1, kind: "SNAPSHOT", epoch: 9, seq: 1, tick: 100,
  entities: [helper, bed] };
const request = { v: 1, kind: "WATER_REQUEST", epoch: 9, seq: 1,
  actor: { id: 1, gen: 1 }, target: { id: 7, gen: 1 }, amount: 3 };
const binding = { epoch: 9, actor: { id: 1, gen: 1 } };
const snapBytes = encodeBinary(base), requestBytes = encodeBinary(request);
const replica = new Replica(9);
const first = replica.accept(decodeBinary(snapBytes), "server");
const duplicate = replica.accept(base, "server");
const plan = planWater(decodeBinary(requestBytes), replica.current, binding);
equal(plan, { snapshotSeq: 1, requestSeq: 1, effective: 3,
  actorWaterAfter: 7, targetWaterAfter: 23 }, "demo plan");
const absent = { ...base, seq: 2, tick: 101, entities: [helper] };
replica.accept(absent, "server");
const reborn = { ...base, seq: 3, tick: 102,
  entities: [helper, { ...bed, gen: 2, water: 0 }] };
replica.accept(reborn, "server");
mustFail(() => planWater(request, replica.current, binding), "old ref");
const fresh = { ...request, seq: 2, target: { id: 7, gen: 2 } };
const freshPlan = planWater(fresh, replica.current, binding);
equal(freshPlan, { snapshotSeq: 3, requestSeq: 2, effective: 3,
  actorWaterAfter: 7, targetWaterAfter: 3 }, "fresh ref");
const summary = {
  snapshotBytes: snapBytes.length, requestBytes: requestBytes.length,
  jsonSnapshotBytes: encodeJSON(base).length,
  first, duplicate, oldSnapshot: replica.accept(base, "server"),
  currentSeq: replica.current.seq, targetGen: replica.current.entities[1].gen,
  plan, freshPlan
};

// Kiểm tra hai codec trên 512 mẫu xác định.
for (let i = 0; i < 512; i++) {
  const entities = Array.from({ length: i % 9 }, (_, j) => ({
    id: j + 1, gen: 1 + i % 11, role: j === 0 ? 1 : 2,
    xMm: ((i * 197 + j * 31) % 65536) - 32768,
    yMm: 32767 - ((i * 83 + j * 47) % 65536),
    water: i % (j === 0 ? 21 : 101)
  }));
  const raw = { ...base, epoch: i + 1, seq: i + 1, tick: i * 3,
    entities: [...entities].reverse() };
  const n = message(raw);
  equal(decodeBinary(encodeBinary(raw)), n, "binary roundtrip");
  equal(decodeJSON(encodeJSON(raw)), n, "JSON roundtrip");
  equal([...encodeBinary(raw)], [...encodeBinary(n)], "stable bytes");
  ok(encodeBinary(raw).length === 17 + 10 * entities.length, "size");
  ok(Object.isFrozen(n) && Object.isFrozen(n.entities), "frozen DTO");
  if (entities.length) {
    ok(Object.isFrozen(n.entities[0]), "frozen child");
    const old = n.entities[0].water;
    raw.entities[raw.entities.length - 1].water = 0;
    ok(n.entities[0].water === old, "detached child");
  }
}
for (let i = 0; i < 64; i++) {
  const r = { ...request, seq: i + 1, amount: 1 + i % 5 };
  equal(decodeBinary(encodeBinary(r)), message(r), "request binary");
  equal(decodeJSON(encodeJSON(r)), message(r), "request JSON");
}
for (let i = 0; i < 256; i++) {
  const metres = -32 + i * 0.25 + 0.00031;
  ok(Math.abs(toMm(metres) / 1000 - metres) <= 0.000500000001, "error bound");
}
ok(toMm(-32.768) === -32768 && toMm(32.767) === 32767, "endpoints");
ok(!Object.is(toMm(-0), -0), "negative zero");
for (const x of [NaN, Infinity, -32.769, 32.768])
  mustFail(() => toMm(x), "quantization domain");

// Mọi đoạn cắt ngắn của một frame hoàn chỉnh đều bị từ chối.
for (let n = 0; n < snapBytes.length; n++)
  mustFail(() => decodeBinary(snapBytes.slice(0, n)), "truncated frame");
const padded = new Uint8Array(snapBytes.length + 12);
padded.set(snapBytes, 7);
equal(decodeBinary(padded.subarray(7, 7 + snapBytes.length)),
      message(base), "byteOffset respected");
mustFail(() => decodeBinary(padded), "unframed prefix");
const extra = new Uint8Array(snapBytes.length + 1); extra.set(snapBytes);
mustFail(() => decodeBinary(extra), "trailing byte");
for (const [offset, value] of [[2, 2], [3, 9], [16, 9], [21, 3], [26, 21]]) {
  const changed = snapBytes.slice(); changed[offset] = value;
  mustFail(() => decodeBinary(changed), "ordinary bad binary field");
}
const shortReq = requestBytes.slice(0, -1);
mustFail(() => decodeBinary(shortReq), "short request");
mustFail(() => decodeJSON(enc.encode(" " + jsonText(base))), "JSON profile space");
mustFail(() => decodeJSON(enc.encode(jsonText(base).replace('"v":1', '"v":1,"v":1'))),
  "duplicate key outside profile");
mustFail(() => decodeJSON(new Uint8Array(LIMIT.json + 1)), "JSON byte cap");
mustFail(() => decodeJSON(Uint8Array.of(0xc3)), "incomplete UTF8");
const reversedJSON = JSON.stringify({ ...base, entities: [bed, helper] });
mustFail(() => decodeJSON(enc.encode(reversedJSON)), "canonical order");
for (const change of [
  x => { x.epoch = 0; }, x => { x.seq = 1.5; },
  x => { x.tick = -1; }, x => { x.future = true; },
  x => { delete x.tick; }, x => { x.entities[0].role = 3; },
  x => { x.entities[0].water = 21; }, x => { x.entities[1].water = 101; },
  x => { x.entities[0].xMm = NaN; }, x => { x.entities[0].id = 0; },
  x => { x.entities[1].id = 1; }, x => { x.entities[0].gen = 0; },
  x => { x.entities = Array.from({ length: 9 }, () => ({ ...bed })); }
]) {
  const bad = clone(base); change(bad);
  mustFail(() => message(bad), "ordinary schema mistake");
}
mustFail(() => message({ ...base, entities: new Array(1) }), "sparse array");
mustFail(() => message({ ...request, amount: 0 }), "zero amount");
mustFail(() => message({ ...request, amount: 6 }), "large amount");

// Replica: lỗi bất kỳ không được công bố một phần snapshot.
const stable = jsonText(replica.current);
mustFail(() => replica.accept({ ...reborn, seq: 4, tick: 103,
  entities: [{ ...helper, water: 4 }, { ...bed, gen: 1 }] }, "server"),
  "old generation atomic");
ok(jsonText(replica.current) === stable, "no partial apply");
mustFail(() => replica.accept({ ...reborn, entities: [helper, { ...bed, gen: 2,
  water: 1 }] }, "server"), "same seq conflict");
mustFail(() => replica.accept({ ...reborn, seq: 4, tick: 1 }, "server"),
  "tick backwards");
mustFail(() => replica.accept({ ...reborn, seq: 4 }, "unknown"), "trusted route");
mustFail(() => replica.accept({ ...reborn, epoch: 10, seq: 4 }, "server"), "epoch");
mustFail(() => replica.accept({ ...reborn, seq: 4, tick: 104,
  entities: [{ ...helper, role: 2 }, { ...bed, gen: 2 }] }, "server"),
  "same identity changed role");
ok(jsonText(replica.current) === stable, "still unchanged");
equal(planWater({ ...fresh, amount: 5 },
  { ...reborn, entities: [{ ...helper, water: 2 }, { ...bed, gen: 2, water: 99 }] },
  binding), { snapshotSeq: 3, requestSeq: 2, effective: 1,
    actorWaterAfter: 1, targetWaterAfter: 100 }, "partial amount");
mustFail(() => planWater(fresh, reborn,
  { epoch: 9, actor: { id: 2, gen: 1 } }), "binding mismatch");
mustFail(() => planWater(fresh,
  { ...reborn, entities: [{ ...helper, water: 0 }, { ...bed, gen: 2 }] },
  binding), "empty tank");
const history = new Replica(9);
for (let id = 1; id <= LIMIT.history; id++)
  ok(history.accept({ ...base, seq: id, tick: id,
    entities: [{ ...helper, id }] }, "server") === "APPLIED", "history fill");
mustFail(() => history.accept({ ...base, seq: 17, tick: 17,
  entities: [{ ...helper, id: 17 }] }, "server"), "history cap");
ok(history.current.seq === 16, "cap leaves baseline");
const nextEpoch = new Replica(10); // bước đổi context do ứng dụng cho phép.
ok(nextEpoch.accept({ ...base, epoch: 10 }, "server") === "APPLIED", "new epoch");
mustFail(() => nextEpoch.accept(base, "server"), "old epoch remains invalid");
console.log(JSON.stringify({ ...summary, checks }, null, 2));
```


### 9.2. Kết quả đã đối chiếu của chương trình

Với nguyên khối mã trên, đầu ra là:

```json
{
  "snapshotBytes": 37,
  "requestBytes": 21,
  "jsonSnapshotBytes": 176,
  "first": "APPLIED",
  "duplicate": "DUPLICATE",
  "oldSnapshot": "STALE",
  "currentSeq": 3,
  "targetGen": 2,
  "plan": {
    "snapshotSeq": 1,
    "requestSeq": 1,
    "effective": 3,
    "actorWaterAfter": 7,
    "targetWaterAfter": 23
  },
  "freshPlan": {
    "snapshotSeq": 3,
    "requestSeq": 2,
    "effective": 3,
    "actorWaterAfter": 7,
    "targetWaterAfter": 3
  },
  "checks": 3961
}
```

Điểm dễ bỏ qua: `plan` đầu tiên không sửa baseline. Do đó bình trong snapshot 3 vẫn có 10 đơn vị. `freshPlan` lại đề nghị chuyển 3 từ 10, không phải từ 7. Đây là dụng ý để tránh giả vờ rằng bộ lập kế hoạch là một authority đã commit.

Khi thêm transaction thật, phải dùng trạng thái hiện hành của authority, kiểm tra lại tham chiếu và điều kiện, cập nhật nước hai phía cùng với receipt, rồi mới phát snapshot/sự kiện. Hai kế hoạch tạo từ một snapshot chỉ là hai đề xuất cùng cơ sở, không phải hai giao dịch đã tuần tự hóa.

### 9.3. Vì sao cấu trúc ví dụ được chọn như vậy?

**Một schema chung cho hai codec.** Hàm message tạo DTO chuẩn hóa cho cả JSON và binary. Điều này giảm nguy cơ JSON chấp nhận id 0 nhưng binary coi id 0 là “không có”. Kiểm thử hai codec vẫn cần độc lập vì lỗi ở offset có thể tồn tại dù schema chung đúng.

**Một full snapshot nhỏ trước khi có delta.** Khi loại bỏ một thực thể, tập đầy đủ giúp quan sát rõ sự khác biệt giữa “vắng mặt” và “giữ nguyên”. Giá phải trả là gửi lại state của mọi thực thể trong phạm vi. Tám thực thể không phải một đề xuất giới hạn chung cho trò chơi thật.

**Sắp xếp theo ID nhưng không dùng thứ tự làm ID.** Hai mảng đảo thứ tự cho cùng byte đầu ra khi encoder chuẩn hóa. Các ref vẫn dựa vào id/gen, không dựa vào vị trí sau sắp xếp.

**Staging trước publish.** Replica giữ Map lịch sử dự kiến riêng. Khi một thực thể cuối danh sách có generation sai, lượng nước mới của thực thể đầu danh sách chưa bao giờ trở thành current.

**Không tự sửa dữ liệu sai.** Bộ đọc không clamp water 101 xuống 100 hoặc generation 0 lên 1. Clamp có thể che một bất đồng mô phỏng, biến đề nghị không hợp lệ thành kết quả khác và làm hai ngôn ngữ xử lý khác nhau. Lượng nước chuyển một phần trong planWater là luật gameplay có chủ đích, khác với “sửa” byte sai.

**Không đồng nhất biểu diễn với quyền.** Codec biết role, ID, miền số; nó không biết ai đang điều khiển robot. Binding và trạng thái mô phỏng thuộc tầng khác. Chữ `"server"` trong test chỉ giúp kiểm tra đường đi của một nhánh, không thiết lập lòng tin trên một kết nối thật.

### 9.4. Các nhánh biên có kết quả rõ ràng

- Snapshot count bằng 0 hợp lệ: current thành tập rỗng, lịch sử generation vẫn còn.
- Snapshot mới hơn về seq nhưng tick lùi bị từ chối; bản trước không đổi.
- Snapshot cùng seq và cùng nghĩa trả DUPLICATE, không phát thêm sự kiện tưới.
- Snapshot cùng seq nhưng water khác bị từ chối vì mâu thuẫn.
- Một ID đã nghỉ có gen không tăng bị từ chối dù seq snapshot mới hơn.
- Vượt tám thực thể, vượt 16 ID lịch sử hoặc sai độ dài đều không được công bố một phần.
- Bình rỗng hoặc luống đầy tạo lỗi NO_TRANSFER trong bộ lập kế hoạch, không sửa snapshot.
- Đổi epoch cần ứng dụng cho phép chọn context; dữ liệu tự khai epoch mới không làm replica chuyển phòng.

### 9.5. Byte vector đọc độc lập từ bảng layout

Hai vector sau được đối chiếu theo offset ở mục 6, không lấy kết quả roundtrip làm bằng chứng duy nhất. Mỗi cặp hex biểu diễn một byte; các khoảng trắng chỉ để người học đọc, không phải dữ liệu trong frame.

| Fixture độc lập | Dãy byte hex theo thứ tự trên đường biểu diễn |
|---|---|
| Snapshot gốc hai thực thể, 37 byte | `00 23 01 01 00 00 00 09 00 00 00 01 00 00 00 64 02 00 01 00 01 01 00 00 00 00 0a 00 07 00 01 02 07 d0 00 00 14` |
| Request gốc amount 3, 21 byte | `00 13 01 02 00 00 00 09 00 00 00 01 00 01 00 01 00 07 00 01 03` |

Ở snapshot, `00 23` là 35 byte sau prefix, `02` tại offset 16 là count, và `07 d0` tại offset 32–33 là 2000 mm theo big-endian. Ở request, `00 13` là 19 byte sau prefix; byte cuối `03` là amount. Để nghiệm thu một codec khác, kiểm tra cả hai chiều: encode fixture ra đúng dãy literal và decode chính literal về DTO đã quy định. Không dựng “expected bytes” bằng chính encoder đang kiểm tra, vì như vậy có thể lặp lại cùng lỗi.

Các vector này chỉ xác nhận layout của schema v1 trong bài. Chúng chưa chứng minh adapter C#, Godot, Unity, transport hoặc việc chạy trên hai máy đã được kiểm chứng.

## 10. Delta, baseline và tương thích: phần mở rộng phải có đường phục hồi

Một delta tiết kiệm byte nếu phần lớn trạng thái không đổi. Nhưng “bớt field” không phải hợp đồng delta hoàn chỉnh. Cần định nghĩa ít nhất:

- Phạm vi state và epoch.
- Baseline hoặc tập baseline nào có thể áp.
- ID/generation của từng thực thể.
- Field vắng là giữ nguyên, xóa hay không biết.
- Phép toán tuyệt đối hay tương đối.
- Thứ tự và chính sách dữ liệu đến muộn.
- Khi baseline thiếu thì yêu cầu full snapshot bằng cách nào.
- Sự khác biệt giữa ảnh chụp render và state làm cơ sở delta.

Ví dụ giả định `dxMm=100` áp lên x=1200 cho 1300. Áp hai lần sẽ thành 1400 nếu không khóa baseline. Ngược lại, field tuyệt đối `xMm=1300` lặp lại có thể không đổi x nhưng vẫn cần kiểm tra context và tính mới. Đừng suy “đặt tuyệt đối thì mọi phần khác cũng idempotent”: âm báo, thưởng điểm hoặc một sự kiện spawn có thể vẫn bị lặp.

Bài chưa cài delta nên thẻ DELTA sẽ bị từ chối. Khi mở rộng, không gắn nhãn SNAPSHOT cho một danh sách chỉ chứa thực thể thay đổi, vì replica hiện tại sẽ coi những thực thể còn lại là đã biến mất.

### 10.1. Phiên bản có nhiều trục

`v` của envelope nói cách đọc thông điệp. Phiên bản nội dung nói “role hay vật phẩm này thuộc catalog nào”. Revision state nói thứ tự công bố. Phiên bản generator nói cách tái tạo bố cục. Một con số version duy nhất cho tất cả làm lỗi khó phân loại.

Đổi đơn vị từ mm sang cm mà giữ nguyên tên xMm là thay đổi nghĩa dù kiểu vẫn int16. Thêm giá trị enum cũng cần quy tắc khi bên cũ chưa biết nó. Trường “optional” cần phân biệt thiếu với zero khi hai trạng thái có nghĩa khác.

Nếu dùng Protobuf thay profile tự viết, giữ ổn định định danh field và dành chỗ cho field đã bỏ theo hướng dẫn của thư viện. Nếu dùng CBOR, hãy ghi rõ các lựa chọn encoding/miền số và quy tắc deterministic khi cần so byte. Không gọi một output bất kỳ là canonical chỉ vì nó là nhị phân.

### 10.2. Nâng cấp phải biết từ chối thế nào

Có ba kết quả khác nhau:

1. **Đọc được và hiểu đúng:** schema, nội dung và quyền phù hợp.
2. **Đọc được byte nhưng không hỗ trợ nghĩa:** ví dụ version/capability chưa biết.
3. **Không thể đọc frame hợp lệ:** độ dài, kiểu hoặc giới hạn không đạt.

Không gửi một thông báo lỗi dài chứa toàn bộ dữ liệu người chơi để “dễ debug”. Log nên dùng mã lỗi, loại thông điệp, byteLength, epoch và revision tối thiểu cần thiết, cùng chính sách bảo vệ dữ liệu. Bản phát hành cũng cần tránh log vô hạn trong đường dữ liệu lặp.

Mã minh họa ném Error ngắn để test nhìn thấy nhánh. Bộ điều hợp engine thật phải bắt lỗi, hủy tác vụ liên quan theo hợp đồng và tiếp tục ở trạng thái xác định; nó không được làm vòng render sập chỉ vì không hiểu một message.

## 11. Tích hợp vào engine mà không vô tình đổi hợp đồng

Mã lesson không phải một lớp thay thế RPC của Godot hay NetworkObject của Unity. Dùng nó như một bảng đối chiếu giữa ba tầng:

1. **Adapter engine/transport:** tạo session, biết nguồn thông điệp, gom hoặc nhận frame, lịch callback.
2. **Protocol/domain:** chuyển byte thành DTO, kiểm tra loại/context/tính mới, quyết định authority.
3. **Presentation:** ánh xạ ref sang node/game object cục bộ và vẽ state đã xác nhận.

Trong Godot, đường dẫn node/RPC và dữ liệu được engine cho phép truyền phải phù hợp cấu trúc scene và phiên bản API. Không suy một ObjectID cục bộ là ID mạng bền vững. Trong Unity, thành phần nhận diện và vòng đời đối tượng mạng thuộc package cụ thể; ID prefab và ID một instance đang tồn tại làm những công việc khác nhau. Kiểm tra tài liệu package của dự án trước khi viết adapter, không coi số id/gen của lesson là mã engine sẵn có.

### 11.1. Registry cục bộ nên giữ một phép ánh xạ rõ ràng

Một registry có thể ánh xạ `(epoch,id,gen) → đối tượng render`. Khi vòng đời kết thúc, registry vô hiệu callback/tween gắn với ref cũ, tháo liên kết UI và chỉ hủy đúng instance đó. Nếu thực thể được pooling, đối tượng render được dùng lại cũng không làm callback thế hệ cũ có quyền thao tác thế hệ mới.

Đừng ghi một tham chiếu object engine vào JSON rồi serialize toàn bộ đồ thị. Các thành phần như texture, delegate, physics handle hoặc parent không nhất thiết có hợp đồng mạng. Hãy dựng DTO allowlist từ nguồn state thay vì đoán thư viện serialization sẽ tự bỏ đúng thứ không cần.

### 11.2. Chọn thời điểm capture và publish

Một snapshot phải có ý nghĩa “state tại tick nào”. Nếu lấy x trước bước mô phỏng, water sau bước mô phỏng và danh sách entity trong callback khác, DTO hợp schema vẫn có thể chưa từng tồn tại trên authority.

Trong ví dụ, đầu vào rawSnapshot được cung cấp nguyên khối và normalize sao chép các field. Engine thật cần điểm capture đồng bộ hoặc snapshot cơ sở bất biến. Chỉ ghi tick vào cuối một object bị thay đổi từng phần không chứng minh object đó nhất quán.

Sau decode, cũng không sửa node render dần trong vòng đọc bản ghi. Tạo state dự kiến, kiểm tra trọn bộ rồi công bố. Nếu engine cần tạo node bất đồng bộ, phải có kế hoạch mount/rollback hoặc baseline giữ nguyên cho tới khi đã chuẩn bị đủ; atomic đổi một object JavaScript không tự làm hàng chục thao tác engine thành atomic.

### 11.3. Quyền sở hữu bản sao

Object.freeze trong bài bảo vệ object/array DTO đã dựng và các thực thể con. Nó không đóng băng thế giới ngoài, không bất biến hóa mọi Map trong chương trình khác và không thay cơ chế điều phối thread. Các mảng byte do encoder trả về vẫn có thể bị người gọi sửa; hãy coi chúng thuộc bên nhận sau khi trả hoặc tạo một bản sao ở nơi ownership đổi.

Một decoder nhận Uint8Array đọc đồng bộ rồi trả DTO tách biệt. Nếu adapter dùng một vùng đệm có thể bị ghi lại trong khi đọc ở thread khác, cần cơ chế đồng bộ/copy đúng với nền tảng. Đó là lý do ví dụ không chấp nhận SharedArrayBuffer.

## 12. Kiểm tra tính đúng và chi phí bằng các phép đo phù hợp

Bộ test chạy 512 mẫu snapshot cố định và 64 request; nó cũng kiểm tra lượng tử hóa, độ dài bị cắt, view lệch offset, schema sai, lịch sử generation, nguyên tắc không công bố một phần và điều kiện lập kế hoạch.

Đây là các phép kiểm tra khác nhau:

| Phép kiểm tra | Điều có thể kết luận | Điều chưa thể kết luận |
|---|---|---|
| DTO → bytes → DTO | Hai hàm thỏa fixture trong profile | Game đa ngôn ngữ đã tương thích |
| Kích thước byte | Payload mẫu dài bao nhiêu | Băng thông hoặc độ trễ thực tế |
| Fixture đảo mảng | Encoder ổn định với thứ tự đầu vào mẫu | Mọi định dạng có canonical chuẩn |
| Snapshot lỗi giữ current | Mô hình không publish từng phần | Engine tạo node thực tế có rollback đúng |
| Ref cũ bị từ chối | Hợp đồng generation mẫu được thực hiện | Toàn bộ quyền truy cập đã an toàn |
| ToMm trong sai số | Lượng tử hóa số học theo quy tắc đã chọn | Collider/render không rung hay xuyên |
| Vượt cap bị từ chối | Nhánh giới hạn có test | Ngân sách CPU/heap của bản phát hành đã đạt |

Với snapshot ba thực thể, 20 lần/giây tạo `47 × 20 = 940 byte/giây` ở tầng ứng dụng. Tám thực thể cùng nhịp tạo 1940 byte/giây. Đây là ước lượng từ layout và tần suất giả định, chưa tính request hay overhead khác. Trước khi thay định dạng vì con số đó, cần biết dữ liệu nào thực sự cần đồng bộ và mục tiêu thiết bị/mạng là gì.

### 12.1. Kiểm thử liên ngôn ngữ cần byte vector chung

Nếu một phía dùng JavaScript, phía kia dùng C#, hãy xuất fixture byte literal hoặc dữ liệu chuẩn được kiểm soát phiên bản và kiểm tra hai chiều. Kiểm tra riêng số âm, điểm biên int16/u32, endianness, zero, count rỗng, generation tái sử dụng và loại không hỗ trợ.

Hai codec cùng viết trong một ngôn ngữ có thể cùng mắc lỗi bù trừ. Vì vậy, test roundtrip không thay test byte layout đã biết. Ví dụ chương trình còn kiểm tra kích thước cố định và dùng offset được khai báo; một dự án thật nên bổ sung golden bytes độc lập cho từng schema đã phát hành.

### 12.2. Test lỗi bằng dữ liệu thường gặp, không bằng mạng thật

Để học cổng kiểm tra, chỉ cần các lỗi bình thường như amount 6, thiếu tick, dư field, ID trùng, mảng dài chín, tọa độ ngoài miền hoặc khối byte bị cắt. Không cần gửi chúng đến một sản phẩm, tạo công cụ thử vào hệ thống khác hoặc triển khai thao tác khai thác.

Mọi fixture sai trong bài tồn tại riêng trong bộ nhớ của tiến trình kiểm thử. Không có chẩn đoán bảo mật cho một dịch vụ ngoài và không có tuyên bố codec đủ dùng cho Internet.

## Lỗi thường gặp và cách sửa

| Triệu chứng | Nguyên nhân thường gặp | Hệ quả và cách sửa |
|---|---|---|
| Luống mới nhận yêu cầu cũ | Chỉ gửi id, bỏ generation/epoch | Sai vòng đời; dùng ref đầy đủ và vô hiệu callback khi thay context |
| JSON đúng mà game sai | Chỉ kiểm tra parse, không kiểm tra nghĩa | Sai đơn vị/quyền; thêm schema, binding và kiểm tra commit |
| Frame đầu chạy, frame trong pool sai | Bỏ byteOffset khi tạo DataView | Đọc nhầm đoạn buffer; dùng đủ offset/length và test subarray |
| Một vài entity đổi trước khi có lỗi | Áp dụng ngay trong vòng decode | State lai; staging trọn bộ rồi publish |
| Bình nước âm | Dùng kế hoạch cũ cho nhiều giao dịch | Chi vượt nguồn; authority kiểm tra và commit theo state hiện hành |
| Actor khác được sử dụng | Tin actor trong request là chủ sở hữu | Schema không chứng minh quyền; binding phải do adapter cung cấp |
| Entity biến mất khi dùng delta | Gắn nhãn full snapshot cho danh sách đổi | Sai ngữ nghĩa vắng mặt; định nghĩa loại delta và baseline riêng |
| State lùi khi message tới muộn | So thời điểm callback thay revision | Dùng epoch/seq và chính sách rõ cho từng dòng |
| Hai bản cùng seq cho kết quả khác | Producer tái sử dụng revision | Từ chối mâu thuẫn, điều tra nguồn thay vì chọn ngẫu nhiên |
| ID cũ tái xuất hiện sau khi bỏ khỏi mảng | Xóa cả lịch sử vòng đời | Nhớ generation nghỉ tới khi reset context hợp lệ |
| Text JSON ngắn nhưng vượt dự tính byte | Đếm code unit thay UTF-8 byte | Tính bằng encoder thực và giới hạn trước parse |
| Nhị phân luôn “đọc thành công” | Bỏ qua đuôi hoặc đệm byte thiếu | Đòi prefix và layout khớp chính xác |
| Lượng tử hóa gây vật thể dồn vào tường | Clamp ngoài miền âm thầm | Công bố lỗi miền hoặc thiết kế hệ tọa độ khác |
| Nâng cấp bị hiểu nhầm field | Đổi nghĩa/đơn vị nhưng giữ version | Có quy tắc tương thích và bộ fixture cho phiên bản |
| Log đầy dữ liệu trùng | In toàn payload ở đường nóng | Mã lỗi/rate limit/log tối thiểu theo chính sách |
| Test pass bị coi là an toàn phát hành | Gộp model test với engine/mạng thật | Ghi rõ giới hạn và bổ sung kiểm chứng theo từng adapter |

## Bài thực hành

Mỗi bài độc lập. Nếu một bài yêu cầu sửa bản sao chương trình, tạo bản thực hành riêng; không mang thay đổi hoặc state từ bài trước sang. Đối chiếu dữ kiện trước khi mở phần đáp án.

### Bài 1 — Tính đúng kích thước ở tầng ứng dụng

Dùng layout snapshot `17 + 10n` byte và request 21 byte. Tính độ dài snapshot với n bằng 0, 3 và 8. Nếu chỉ gửi snapshot ba thực thể 20 lần/giây trong đúng chín giây, không request, không header transport và không nén, tổng bao nhiêu byte?

Sau đó so ví dụ hai thực thể: JSON profile 176 byte, binary 37 byte, cùng 20 lần/giây. Viết hai mức byte/giây. Giải thích vì sao các kết quả không phải cam kết về lưu lượng IP hay ping.

**Sản phẩm:** bảng năm độ dài/tốc độ cần thiết và một phép tính tổng theo thời gian, kèm phạm vi.

### Bài 2 — Generation và epoch trong một chuỗi nhận độc lập

Tạo replica epoch 4. Bản đầu seq 10, tick 50 có helper `1:1` và luống `7:5`. Các field khác đều hợp lệ; water của helper là 10, luống là 20.

Xét tuần tự:

1. Seq 11, tick 51 chỉ còn helper.
2. Seq 12, tick 52 thêm lại luống `7:5`.
3. Sau khi bước 2 bị từ chối, thử lại seq 12, tick 52 với luống `7:6`.
4. Một bản đầu seq 10 được chuyển tới muộn.
5. Một bản epoch 5, seq 1 được đưa vào chính replica epoch 4.

**Sản phẩm:** kết quả từng bước, current seq/gen sau bước 3, và lý do bước 5 không tự tạo phiên mới. Không dùng một cơ chế “đặt lại” chưa khai báo.

### Bài 3 — Lượng tử hóa và miền số

Gọi riêng `toMm` cho 1,23456; −1,23456; 0,0005; −0,0005 và 32,768 mét. Với bốn giá trị đầu, ghi số nguyên mm và tọa độ mét sau giải lượng tử. Tính sai số có dấu “sau trừ trước”. Giá trị cuối có được clamp vào điểm biên không?

Dùng đúng quy tắc Math.round của JavaScript và việc normalize âm zero trong bài, không thay bằng quy tắc “làm tròn nửa về số chẵn”.

**Sản phẩm:** bảng bốn hàng số, cùng một quyết định về giá trị ngoài miền và một lý do phải kiểm tra liên ngôn ngữ.

### Bài 4 — Schema đúng chưa đủ để tưới

Dùng một fixture độc lập: snapshot epoch 9, seq 18, tick 200; helper `1:4` mang hai đơn vị nước; luống `7:6` có water 99. Vị trí và role hợp lệ như hợp đồng. Binding epoch 9 trỏ actor `1:4`.

Request epoch 9, seq 3, actor `1:4`, target `7:6`, amount 5.

1. Tính effective và waterAfter hai phía do planWater trả.
2. Nếu target gen bị đổi trong request thành 5 thì lỗi thuộc tầng nào?
3. Hai lần gọi planWater với cùng fixture có tiêu thụ nước hai lần không?
4. Muốn commit hai yêu cầu thật, cần bổ sung trách nhiệm gì ngoài codec?

**Sản phẩm:** object kế hoạch đúng, phân loại lỗi và mô tả giao dịch không chi vượt. Không tự thêm khoảng cách tối đa vì mã chưa định nghĩa điều đó.

### Bài 5 — Profile JSON và phạm vi buffer

Dùng baseline gốc của mục 4 trong từng phép thử riêng:

- A: thêm một dấu cách trước JSON encoder đã xuất.
- B: chỉ đảo thứ tự entity trong text, không đưa qua encodeJSON trước.
- C: thêm một field mới `label` vào object.
- D: đặt frame binary nguyên vẹn vào một Uint8Array lớn hơn, bắt đầu ở offset 7; đưa đúng subarray của frame cho decoder.
- E: nối thêm một byte zero sau frame rồi đưa toàn bộ khối cho decoder.
- F: dùng count bằng 3 nhưng giữ nguyên độ dài frame hai entity.

**Sản phẩm:** pass/fail sáu hàng và cổng kiểm tra liên quan. Với A/B, phân biệt “JSON không hợp chuẩn” với “không thuộc profile của bài”. Đề xuất một nguyên tắc nếu dự án muốn chấp nhận JSON đẹp, không cần viết parser tổng quát.

### Bài 6 — Chọn đúng nơi kiểm tra, không gom mọi lỗi vào codec

Fixture riêng: snapshot epoch 9, seq 18 có helper `1:4` và luống `7:6`; helper water 2, luống water 99, role/vị trí đúng. Replica đang giữ chính snapshot đó. Request chuẩn là epoch 9, seq 3, actor `1:4`, target `7:6`, amount 5; binding đúng actor.

Phân loại từng thay đổi độc lập:

1. Request amount 6.
2. Request target gen 5.
3. Request epoch 8.
4. Snapshot đúng shape nhưng adapter ghi nguồn là `"client"`.
5. Snapshot seq 18 nhưng water luống thành 98.
6. Request giữ nguyên nhưng fixture helper water 0.
7. Một object có kind DELTA được đưa vào codec v1 này.

Với mỗi hàng, chỉ ra tầng đầu tiên có trách nhiệm từ chối trong các hàm đã cho. Sau một lỗi ở replica, current có được đổi không? Nếu “nguồn server” trong payload là một chuỗi client tự viết thì có thể dùng để qua quyền không?

**Sản phẩm:** bảng bảy hàng, một bất biến về publish và một đoạn giải thích ranh giới lòng tin.

<details>
<summary>Đáp án và lập luận cho sáu bài tập</summary>

**Bài 1.**

| Dữ kiện | Kết quả |
|---|---:|
| Snapshot rỗng | 17 byte |
| Ba thực thể | 47 byte |
| Tám thực thể | 97 byte |
| Request | 21 byte |
| Snapshot ba thực thể, 20 lần/giây | 940 byte/giây |
| Chín giây, 180 snapshot ba thực thể | 8460 byte |
| JSON hai thực thể, 20 lần/giây | 3520 byte/giây |
| Binary hai thực thể, 20 lần/giây | 740 byte/giây |

Mọi số tính ở tầng ứng dụng theo giả định đủ đúng 20 lần mỗi giây. Kích thước framing riêng của binary đã nằm trong 47/37 byte; overhead transport, lượng message điều khiển khác và nén không có trong bài toán. Không thể suy RTT từ phép nhân này.

**Bài 2.**

| Bước | Kết quả | State sau bước |
|---|---|---|
| 1 | APPLIED | Seq 11, không có luống; vẫn nhớ gen 5 của ID 7 |
| 2 | Từ chối RETIRED_GENERATION | Giữ seq 11 |
| 3 | APPLIED | Seq 12, luống ID 7 gen 6 |
| 4 | STALE | Giữ seq 12/gen 6 |
| 5 | Từ chối CONTEXT | Giữ replica epoch 4 |

Bước 2 không “tiêu thụ” seq 12 vì không publish. Đổi epoch là một lựa chọn context của ứng dụng/adapter đã được cho phép, không phải tác dụng phụ của việc nhìn thấy một field trong message.

**Bài 3.**

| Mét ban đầu | mm | Mét đọc lại | Sai số có dấu, mét |
|---:|---:|---:|---:|
| 1,23456 | 1235 | 1,235 | +0,00044 |
| −1,23456 | −1235 | −1,235 | −0,00044 |
| 0,0005 | 1 | 0,001 | +0,0005 |
| −0,0005 | 0 | 0 | +0,0005 |

Math.round của JavaScript tại −0,5 tạo âm zero; hàm integer chuẩn hóa nó thành zero. Giá trị 32,768 m bị từ chối METRES, không clamp. Một ngôn ngữ dùng midpoint-to-even có thể xử lý điểm nửa khác; cần byte vector và trường biên thống nhất khi viết adapter.

**Bài 4.** Kế hoạch là:

```json
{
  "snapshotSeq": 18,
  "requestSeq": 3,
  "effective": 1,
  "actorWaterAfter": 1,
  "targetWaterAfter": 100
}
```

Giới hạn còn chỗ của luống là một, nhỏ hơn amount năm và nước bình hai. Target `7:5` vẫn có shape hợp lệ nhưng không có đúng vòng đời trong snapshot, nên planWater từ chối MISSING_OR_OLD_REF.

Hai lần lập kế hoạch không tiêu thụ gì vì hàm không commit, chỉ trả object mới. Authority thật cần nhận diện dòng/yêu cầu, kiểm tra lại trên state hiện hành và cập nhật cả nguồn/đích/receipt theo một thứ tự hoặc giao dịch đã định. Sau lần chuyển đầu, luống đầy; lần sau không thể tự dùng kế hoạch cũ để cộng thêm.

**Bài 5.**

| Ca | Kết quả | Lý do |
|---|---|---|
| A | Fail | Cú pháp JSON có thể hợp lệ nhưng không bằng profile encoder |
| B | Fail | Text entity chưa theo thứ tự ID chuẩn hóa của profile |
| C | Fail | Schema v1 không nhận field label |
| D | Pass | DataView dùng đúng byteOffset và byteLength |
| E | Fail | Prefix/layout không khớp phần đuôi thừa |
| F | Fail | `17 + 10 × 3` khác độ dài thực 37 |

Nếu cần JSON đẹp, phải xác định lại profile và chọn parser/validator có chính sách khóa trùng, miền số và giới hạn phù hợp. Chỉ xóa phép so sánh re-encoding rồi tuyên bố mọi vấn đề của JSON đã được kiểm tra là không đủ. Trong ví dụ ban đầu, encoder giúp dữ liệu đi đúng profile, không có nghĩa mọi JSON khác đều “sai chuẩn JSON”.

**Bài 6.**

| Ca | Nơi từ chối đầu tiên |
|---|---|
| 1 | message: AMOUNT ngoài schema |
| 2 | planWater: ref hợp shape nhưng không có vòng đời đó |
| 3 | planWater: epoch không khớp snapshot/binding |
| 4 | Replica.accept: SOURCE từ adapter không phù hợp |
| 5 | Replica.accept: cùng seq nhưng khác nghĩa, SEQ_CONFLICT |
| 6 | planWater: không thể chuyển nước, NO_TRANSFER |
| 7 | message: KIND chưa được codec v1 hỗ trợ |

Các thay đổi đều được xét độc lập với fixture chuẩn, không cộng dồn. Sau lỗi replica, current vẫn là snapshot trước lỗi. Một field tự khai “tôi là server” không tạo quyền; dấu nguồn trong ví dụ do adapter giả của test cung cấp ngoài payload. Hệ thống thật phải thiết lập tuyến và danh tính bên gửi bằng cơ chế phù hợp, rồi truyền kết quả đó xuống tầng domain.

</details>

## Câu hỏi tự kiểm tra

Trước khi nối codec vào engine, hãy trả lời:

1. Vì sao `seq=1` của request không phải xác nhận cho snapshot seq 1?
2. Tại sao không dùng index của mảng đã sắp xếp làm entity ID?
3. Snapshot mới hơn bỏ một entity có làm replica được quên generation của entity đó ngay không?
4. Thông điệp qua được decodeBinary có được quyền sửa nước trên authority không?
5. Vì sao một JSON hợp chuẩn vẫn bị decodeJSON của bài từ chối?
6. Roundtrip pass có chứng minh implementation C# và JavaScript hiểu cùng layout không?
7. Tại sao full snapshot bị thiếu một entity không có cùng nghĩa với delta không nhắc entity đó?
8. Khi lịch sử 16 ID đầy, vì sao bài không xóa một mục cũ rồi tiếp tục im lặng?

<details>
<summary>Tự đối chiếu câu hỏi</summary>

1. Chúng là hai dòng sequence khác nhau. Cần định danh request và receipt/transaction riêng để nói yêu cầu đã được commit hay chưa.
2. Thứ tự mảng có thể đổi sau spawn/despawn hoặc khác giữa hai encoder. ID phải nhận diện thực thể; vị trí mảng chỉ là cách lưu.
3. Không. Vắng mặt loại entity khỏi tập đang hoạt động, nhưng ref cũ còn có thể tới muộn. Cần giữ dấu vòng đời theo chính sách phiên.
4. Không. Nó chỉ có DTO đạt profile; còn nguồn, quyền, context, tài nguyên và điều kiện tại commit.
5. Profile cố ý khóa một cách biểu diễn ổn định, bao gồm thứ tự và khoảng trắng. Đó là hạn chế của profile, không phải định nghĩa lại JSON chung.
6. Không. Hai hàm trong cùng ngôn ngữ có thể bù cùng một lỗi; cần golden bytes và kiểm thử chéo.
7. Full snapshot tuyên bố danh sách đầy đủ trong scope, còn delta có baseline và ngữ nghĩa field vắng riêng.
8. Xóa dấu cũ phá giả định phân biệt vòng đời. Cần tái đồng bộ/epoch hoặc chính sách hữu hạn được thiết kế, không hy sinh bất biến mà vẫn báo thành công.

</details>

## Checklist nghiệm thu

Một bản thực hành đủ để chuyển sang tích hợp phải có các bằng chứng sau:

- [ ] Mỗi loại message có người phát, ý nghĩa và kết quả khi thiếu/lặp được mô tả.
- [ ] Unit, miền số, count, prefix và endianness có bảng hợp đồng.
- [ ] Vòng đời được phân biệt bằng epoch, id và generation.
- [ ] Decoder tạo DTO độc lập, không sửa state sống trong lúc đọc.
- [ ] Snapshot cùng seq khác nghĩa bị phát hiện.
- [ ] Bộ đọc byte kiểm tra cả offset view, độ dài và phần đuôi.
- [ ] JSON profile được gọi đúng tên, không bị nhầm với canonical chuẩn tổng quát.
- [ ] Fixture ref cũ không tác động tới generation mới.
- [ ] Lỗi ở cuối snapshot không công bố một phần các entity đầu.
- [ ] Kế hoạch gameplay không được báo như một commit hoặc receipt mạng.
- [ ] Byte/giây ước lượng không bị gọi là benchmark RTT hay CPU.
- [ ] Danh sách phần chưa kiểm chứng với engine, ngôn ngữ khác và mạng thật còn được giữ.

## Tài liệu tham khảo

Các nguồn sau đã được mở kiểm tra khi biên soạn. Bộ schema nhà kính, offset, giới hạn 8/16, số liệu và code là ví dụ độc lập của bài, không phải bản sao giao thức của các công cụ dưới đây. Khi tích hợp, khóa phiên bản engine/package và kiểm tra lại tài liệu tương ứng.

1. [IETF — RFC 8259: JSON](https://www.rfc-editor.org/rfc/rfc8259.html): đối chiếu cấu trúc JSON, khả năng tương tác số và tên thành viên. Profile strict re-encoding của bài là lựa chọn bổ sung, không phải toàn bộ chuẩn.
2. [WHATWG — Encoding Standard](https://encoding.spec.whatwg.org/#interface-textdecoder): định nghĩa API TextEncoder/TextDecoder, UTF-8 và lựa chọn báo lỗi khi decode; chương trình dùng fatal và tự từ chối BOM.
3. [ECMA — ECMAScript 2025](https://262.ecma-international.org/16.0/): đối chiếu Number, số nguyên an toàn, Math.round, JSON và DataView; các giới hạn gameplay không do ngôn ngữ quy định.
4. [Protocol Buffers — Language Guide, proto3](https://protobuf.dev/programming-guides/proto3/): đối chiếu định danh field, field presence, phần không biết và quy tắc thay đổi schema. Bài không chạy protoc hay codec Protobuf.
5. [IETF — RFC 8949: CBOR](https://www.rfc-editor.org/rfc/rfc8949.html): một lựa chọn biểu diễn nhị phân có quy tắc riêng; cần chỉ rõ profile thay vì gọi mọi nhị phân là canonical. Bài không triển khai CBOR.
6. [Godot — High-level multiplayer](https://docs.godotengine.org/en/stable/tutorials/networking/high_level_multiplayer.html): đối chiếu tầng engine, authority/RPC và các ranh giới khi tự đồng bộ state. Không suy benchmark hay bảo đảm Internet từ ví dụ trong bộ nhớ.
7. [Glenn Fiedler — Serialization Strategies](https://gafferongames.com/post/serialization_strategies/): bài viết gốc của tác giả về bộ đọc/ghi có miền giá trị và kiểm tra ranh giới. Mã JavaScript ở đây là mô hình giảng dạy tự xây dựng, không phải bản triển khai thư viện của bài viết.
