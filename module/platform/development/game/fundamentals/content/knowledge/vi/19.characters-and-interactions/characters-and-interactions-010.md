# Tách thông số nhân vật khỏi mã xử lý hành vi

> **Trọng tâm bài học:** Tách thông số thiết kế khỏi state instance và mã hành vi bằng một cấu hình có đơn vị, miền chấp nhận, nguồn ghi đè và danh tính nội dung rõ ràng. **Nguyên tắc cốt lõi:** Chỉ công bố snapshot đã kiểm tra tại ranh giới tick; mỗi thay đổi phải có chính sách chuyển state để không reset năng lượng hoặc viết lại cooldown ngoài ý định.

Một robot làm vườn đi nhanh hơn không nhất thiết cần một lớp điều khiển mới. Điều cần thay đổi có thể chỉ là dữ liệu về tốc độ, gia tốc và phạm vi tưới. Nhưng đưa các con số vào JSON chưa đủ: bộ điều khiển phải biết con số đó có nghĩa gì, ai được thay đổi nó, và một bản thay đổi sẽ tác động thế nào đến các robot đang tồn tại.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Phân loại rõ thông số thiết kế, trạng thái từng nhân vật, đầu vào và chính sách xử lý.
- Thiết kế tên trường có đơn vị, kiểu dữ liệu, miền hợp lệ và quan hệ giữa các trường.
- Hợp nhất mặc định và các lớp ghi đè mà không làm mất các giá trị hợp lệ như `0` hoặc `false`.
- Biên dịch dữ liệu soạn thảo thành cấu hình bất biến có thông tin nguồn gốc và giá trị tính sẵn.
- Thay cấu hình tại ranh giới cập nhật xác định, đồng thời áp dụng chính sách chuyển trạng thái rõ ràng.
- Viết kiểm thử độc lập với engine để phát hiện lỗi dữ liệu trước khi chúng trở thành lỗi điều khiển hoặc lỗi cân bằng.

## 1. Bối cảnh và kiến thức đầu vào

Bạn nên biết biến, hàm, object, vòng lặp cập nhật, giây so với tick, và sự khác nhau giữa vận tốc với gia tốc. Ví dụ dùng JavaScript với Node.js và thư viện chuẩn; không cần một engine để chạy phần số học. Khi chuyển sang engine, phần đọc input, vật lý, hình ảnh và âm thanh vẫn phải được tích hợp và kiểm tra riêng.

Phạm vi là kiến trúc dữ liệu cho nhân vật trong trò chơi. Toàn bộ ví dụ là robot tưới cây hư cấu, không mô phỏng tổn thương, thiết bị vật lý hoặc hành vi ngoài đời.

## 2. Vấn đề không nằm ở chỗ lưu con số

### 2.1. Một bộ điều khiển bị gắn chặt vào từng loại robot

Hãy tưởng tượng ba robot trong một nhà kính:

- Robot hướng dẫn đi chậm để người mới theo kịp.
- Robot vận chuyển chậu đi nhanh hơn, nhưng cần thời gian tăng tốc.
- Robot dùng trong màn giải đố phải đứng yên, chỉ cho phép tương tác.

Nếu mọi khác biệt đều được viết thành nhánh `if (robotType === ...)` trong cập nhật chuyển động, cùng một quy tắc tăng tốc sẽ bị lặp ở nhiều nơi. Khi sửa quy tắc phanh, một loại robot có thể vẫn dùng công thức cũ. Khi người thiết kế muốn thử một tốc độ mới, họ phải sửa mã dù cấu trúc hành vi không thay đổi.

Mục tiêu của tách thông số là giữ một thuật toán đủ rõ để nhận nhiều bộ dữ liệu hợp lệ. Không phải mục tiêu nào cũng đạt được bằng cách thêm một trường. Nếu robot mới cần leo tường, trong khi bộ điều khiển chỉ biết đi trên mặt phẳng, thêm `canClimb: true` không tự sinh ra thuật toán leo.

Một câu hỏi hữu ích trước mỗi thay đổi:

**Ta đang chọn một giá trị trong quy tắc hiện có, hay đang tạo một quy tắc mới?**

Nếu chỉ đổi tốc độ trần từ 2 m/s thành 1 m/s, đó là dữ liệu. Nếu đổi cách chuyển động từ gia tốc hữu hạn sang dịch chuyển tức thời, đó là chính sách hoặc loại hành vi khác. Chính sách phải có triển khai, kiểm thử và giao diện dữ liệu của riêng nó.

### 2.2. Dữ liệu tách ra có thể vẫn bị ghép chặt

Các trường hợp sau đều có file cấu hình nhưng chưa thực sự tách trách nhiệm:

- Hàm cập nhật mở và phân tích JSON mỗi khung hình.
- Mã hành vi tìm trực tiếp theo đường dẫn asset của từng màn.
- Hai nhân vật cùng sửa một object cấu hình dùng chung.
- Một trường `speed` được phần di chuyển hiểu là mét/giây, còn phần hoạt ảnh hiểu là hệ số nhân.
- Thay một asset trong editor làm năng lượng hiện tại của tất cả robot trở về giá trị khởi tạo.
- File có thêm trường viết sai nhưng bộ đọc im lặng bỏ qua, khiến người thiết kế tưởng rằng chỉnh sửa đã có tác dụng.

Tách file chỉ là hình thức lưu trữ. Tách trách nhiệm mới là kiến trúc: bộ điều khiển nhận một cấu hình đã được chấp nhận, còn bộ nạp chịu trách nhiệm biến dữ liệu soạn thảo thành cấu hình đó.

## 3. Bốn nhóm dữ liệu phải được đặt đúng chỗ

| Nhóm | Câu hỏi chính | Ví dụ trong nhà kính | Chủ sở hữu |
|---|---|---|---|
| Thông số thiết kế | Loại robot này được phép hoạt động thế nào? | Tốc độ trần 2 m/s; năng lượng tối đa 100 | Hồ sơ cấu hình |
| Trạng thái từng instance | Robot này hiện đang ở đâu, còn bao nhiêu? | Vị trí 3.2 m; năng lượng 55; sẵn sàng tưới ở tick 140 | Instance hoặc mô phỏng |
| Đầu vào | Người chơi hoặc AI đang yêu cầu gì? | Trục di chuyển 0.5; nút tưới được nhấn | Lớp input/ý định |
| Chính sách xử lý | Từ đầu vào và trạng thái, bước tiếp theo được tính thế nào? | Tiến vận tốc về vận tốc đích với gia tốc giới hạn | Mã hành vi |

### 3.1. Capacity không phải current

`energy.capacity` là thông số. `robot.energy` là trạng thái. `energy.initial` là thông số dùng khi sinh instance mới, không phải lệnh nạp lại năng lượng mỗi lần đọc cấu hình.

Một object dùng chung có thể chứa `capacity: 100`, nhưng không được chứa `currentEnergy` của từng robot. Nếu robot A tưới cây làm thuộc tính dùng chung giảm từ 80 xuống 75, robot B không được mất theo 5 năng lượng.

Mẫu sở hữu trong bài:

- Nhiều robot có thể dùng cùng một snapshot cấu hình bất biến.
- Mỗi robot giữ vị trí, vận tốc, năng lượng và thời hạn riêng.
- Bộ xử lý đọc snapshot, nhưng chỉ sửa trạng thái instance.
- Những giá trị tính từ cấu hình, như số tick chờ tưới, được tính một lần khi biên dịch.

### 3.2. Một giá trị có thể thuộc nhiều nhóm ở các thời điểm khác nhau

`initialEnergy` là dữ liệu thiết kế khi soạn hồ sơ. Sau khi sinh robot, giá trị đã sao chép sang `energy` trở thành trạng thái instance. Hai giá trị có thể ban đầu bằng nhau nhưng không còn cùng vòng đời.

Tương tự, tầm tương tác gốc là cấu hình. Tầm hiệu lực sau một hiệu ứng tạm thời là kết quả tính toán ở runtime. Đừng ghi ngược kết quả tạm thời vào hồ sơ gốc. Khi hiệu ứng hết hạn, phải có thể tính lại từ nguồn chuẩn thay vì cố trừ một số đã cộng trước đó qua nhiều tầng.

Bài này không triển khai hệ thống hiệu ứng. Nếu bổ sung, hãy giữ một chuỗi rõ: cấu hình nền → modifier hợp lệ → thông số hiệu lực cho tick. Mỗi lớp cần có thứ tự và quyền sở hữu riêng.

### 3.3. Không biến mọi lựa chọn thành boolean

Một bộ dữ liệu có `canWalk`, `canSlide`, `canFly`, `usesGravity`, `isHovering` dễ tạo ra tổ hợp vô nghĩa. Hãy chọn mô hình phù hợp:

- Boolean cho một tính năng độc lập thực sự, như có bật tưới hay không.
- Enum cho một lựa chọn loại trừ lẫn nhau, như một kiểu điều khiển đã được hỗ trợ.
- Dữ liệu nhóm riêng cho các biến thể có hợp đồng khác nhau.
- Component hoặc bộ xử lý khác khi thay đổi cấu trúc hành vi.

Đừng cho phép chuỗi trong cấu hình được thực thi thành mã. Trong nguyên mẫu này, file chỉ chọn giá trị và enum đã biết; nó không định nghĩa biểu thức, hàm hoặc đường dẫn cần chạy.

## 4. Hợp đồng thông số: tên, đơn vị, miền và quan hệ

### 4.1. Đơn vị nằm trong tên và trong tài liệu

Các thông số của robot mẫu được định nghĩa như sau. Miền là lựa chọn của nguyên mẫu nhà kính này, không phải ngưỡng chuẩn cho mọi trò chơi.

| Đường dẫn | Kiểu, đơn vị | Mặc định | Miền trong bài |
|---|---|---:|---|
| `movement.maxSpeedMps` | Số, mét/giây | 2 | 0 đến 8 |
| `movement.accelMps2` | Số, mét/giây² | 4 | 0.1 đến 30 |
| `movement.brakeMps2` | Số, mét/giây² | 6 | 0.1 đến 30 |
| `interaction.reachM` | Số, mét | 1.25 | 0 đến 3; phải dương khi bật tưới |
| `interaction.cooldownSeconds` | Số, giây | 0.5 | 0 đến 10, độ phân giải 1 ms |
| `energy.capacity` | Số nguyên, điểm năng lượng | 100 | 1 đến 1000 |
| `energy.initial` | Số nguyên, điểm năng lượng | 80 | 0 đến capacity sau hợp nhất |
| `presentation.paletteId` | Enum | `mint` | `mint`, `amber`, `blue` |
| `presentation.showLabel` | Boolean | true | true hoặc false |
| `features.canWater` | Boolean | true | true hoặc false |

Vận tốc không được nhân với thời gian hai lần. Với bước mô phỏng có độ dài `dtSeconds`:

- Mức thay đổi vận tốc tối đa: gia tốc × dt.
- Mức thay đổi vị trí: vận tốc sau cập nhật × dt.

Đây là một bộ tích phân rời rạc rất nhỏ để làm rõ dữ liệu. Không thay thế nó cho CharacterController, rigid body hoặc mô hình va chạm của engine rồi cho rằng mọi kết quả sẽ giống hệt.

### 4.2. Kiểu đúng chưa chắc ý nghĩa đúng

Các giá trị sau đều có thể gây lỗi dù parser đọc được:

- `"2"` là chuỗi, không phải số 2.
- `null` không có nghĩa là “dùng mặc định”.
- Số âm cho phạm vi tương tác không thuộc miền.
- Năng lượng ban đầu 80 vượt capacity 60.
- `canWater: true` nhưng tầm tương tác bằng 0 vi phạm hợp đồng của nguyên mẫu.
- Một số vô hạn hoặc `NaN` có thể được tạo từ mã nội bộ dù không phải literal JSON hợp lệ.
- `maxSpeeedMps` là lỗi tên trường, không phải một thông số mới hợp lệ.

Bộ biên dịch bên dưới dùng kiểm tra kiểu số hữu hạn thay vì ép kiểu. `Number.isFinite` không nhận chuỗi số làm số hữu hạn. Đây là đặc tính của API được mô tả trong [tài liệu MDN về Number.isFinite](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Number/isFinite).

Mỗi lỗi cần chỉ được đường dẫn trường. Thông báo “invalid config” không giúp người soạn tìm thấy `movement.maxSpeedMps` bị viết thành chuỗi trong lớp của màn chơi.

### 4.3. Quy tắc liên trường chạy sau hợp nhất hoàn chỉnh

Giả sử một lớp ghi đè giảm capacity từ 100 xuống 60, lớp sau đặt initial từ 80 xuống 50. Mỗi giá trị số riêng lẻ đều thuộc miền và cấu hình cuối hợp lệ. Vì vậy:

1. Kiểm tra tên, kiểu và miền của từng giá trị xuất hiện trong từng lớp.
2. Hợp nhất các lớp theo thứ tự đã định.
3. Kiểm tra quan hệ giữa các trường trên cấu hình hoàn chỉnh.
4. Chỉ công bố khi tất cả kiểm tra đã qua.

Không áp dụng cấu hình nửa chừng vào thế giới rồi mới phát hiện initial lớn hơn capacity. Cũng không sửa ngầm initial thành capacity trong bộ nạp nếu người thiết kế chưa chọn chính sách đó. Từ chối dữ liệu thiết kế sai và chuyển trạng thái instance khi rollout là hai trách nhiệm khác nhau.

### 4.4. Giây soạn thảo và tick thực thi

Người thiết kế có thể dễ đọc 0.2 giây hơn 4 tick. Tuy nhiên mô phỏng cần thời hạn rời rạc. Trong bài:

- Tần số mô phỏng `tickHz` là số nguyên 10–240 và không đổi trong một phiên.
- Cooldown được soạn bằng giây, tối đa ba chữ số thập phân.
- Biên dịch sang số nguyên mili giây trước.
- Sau đó lấy trần: `cooldownTicks = ceil(cooldownMs × tickHz / 1000)`.

Ở 20 Hz, 0.2 giây thành 4 tick. Ở 60 Hz, 0.141 giây thành 9 tick, tương đương thời gian mô phỏng 0.15 giây. Đây là làm tròn về phía không cho hành động sẵn sàng sớm hơn khoảng chờ được yêu cầu.

Một số thập phân nhị phân có thể không được biểu diễn chính xác. Mẫu chấp nhận sai số rất nhỏ khi kiểm tra bước 1 ms, rồi dùng phép nhân số nguyên có miền nhỏ để đổi sang tick. Nó không cố xây thư viện số thập phân tổng quát. Nếu trò chơi cần số học đồng bộ đa nền tảng chặt chẽ hơn, hãy chọn định dạng số nguyên hoặc số cố định cho toàn bộ hợp đồng liên quan.

## 5. Mặc định và ghi đè có thứ tự

### 5.1. Chuỗi ưu tiên phải nhìn thấy được

Nguyên mẫu có mặc định trong mã, rồi một danh sách lớp có thứ tự. Ví dụ:

**mặc định → archetype → màn chơi → biến thể thử nghiệm**

Trường xuất hiện ở lớp phía sau ghi đè trường tương ứng phía trước. Trường vắng mặt giữ nguyên. Object nhóm được hợp nhất theo các trường đã biết, không thay cả nhóm một cách mù quáng.

Nếu lớp màn chỉ đặt `movement.maxSpeedMps`, nó không được làm biến mất `movement.accelMps2` và `movement.brakeMps2`.

Không dùng một hàm deep merge tùy ý rồi hy vọng ý nghĩa phù hợp. Hãy trả lời từng câu:

- Object được hợp nhất theo key hay thay nguyên khối?
- Mảng được thay, nối hay hợp nhất theo ID?
- `null` là giá trị, thao tác xóa hay lỗi?
- Key lạ bị từ chối hay bỏ qua?
- Có được ghi đè metadata không?
- Lớp nào đã thắng trên từng trường?

Bài này không có mảng thông số, không có thao tác xóa và không nhận `null`. Schema chỉ có một số nhóm cố định với các leaf số, boolean, enum. Lựa chọn hẹp giúp nguyên mẫu có quy tắc dự đoán được.

### 5.2. “Thiếu” khác với “falsy”

Đừng viết:

`effectiveSpeed = patch.maxSpeedMps || defaultSpeed`

Robot đứng yên có tốc độ 0 hợp lệ nhưng biểu thức trên thay nó bằng tốc độ mặc định. Boolean false cũng có thể bị mất theo cách tương tự.

Kiểm tra key có tồn tại bằng own-property, rồi kiểm tra giá trị theo schema. Trong bài, `null` vẫn là lỗi ngay cả khi dùng toán tử gộp null có thể che nó bằng mặc định. Đừng để cú pháp tiện lợi tự quyết định ngữ nghĩa dữ liệu.

### 5.3. Từ chối key lạ là quyết định sản phẩm

Đối với một bộ thông số nhỏ, từ chối key lạ phát hiện lỗi gõ sớm. Nếu dùng JSON Schema, chỉ khai báo `properties` không tự cấm mọi trường khác; phải thiết kế chính sách trường bổ sung phù hợp. Xem [JSON Schema: object](https://json-schema.org/understanding-json-schema/reference/object).

Tương tự, `default` trong JSON Schema là mô tả mặc định, không mặc nhiên điền giá trị thiếu trong quá trình validation theo tài liệu. Trong kiến trúc này, thao tác điền mặc định thuộc bộ biên dịch của ứng dụng. Xem [JSON Schema: annotations](https://json-schema.org/understanding-json-schema/reference/annotations).

Mã mẫu dùng validator tự viết cho miền dữ liệu rất hẹp. Nó **không phải** trình thực thi JSON Schema. Nếu chuyển sang một thư viện schema, phải kiểm tra các lựa chọn ép kiểu, tự thêm mặc định, bỏ key lạ và cách báo lỗi của chính thư viện đó; đừng giả định chúng giống hàm trong bài.

### 5.4. Provenance: biết con số đến từ đâu

Snapshot không chỉ có giá trị cuối mà còn có `origins`, ví dụ:

- `movement.maxSpeedMps: "level"`
- `movement.accelMps2: "defaults"`

Thông tin này giải quyết câu hỏi “tại sao tôi chỉnh hồ sơ robot mà trong màn vẫn đi chậm?”. Nếu màn chơi đang ghi đè tốc độ, số trong hồ sơ không phải nguồn thắng.

Provenance không cần được tra bằng chuỗi trong mỗi phép tính chuyển động. Nó phục vụ công cụ kiểm tra và ghi nhận bản phát hành. Bộ điều khiển dùng các trường đã biên dịch có cấu trúc ổn định.

Để giới hạn độ phức tạp, mẫu nhận tối đa tám lớp và mỗi lớp có tên duy nhất. Không có kế thừa đệ quy giữa hồ sơ. Nếu thêm tham chiếu hồ sơ cha, phải phát hiện vòng, giới hạn độ sâu và ghi lại thứ tự giải quyết. Đó là công việc khác, không phải hệ quả tự động của JSON.

## 6. Từ file soạn thảo đến snapshot được phép chạy

### 6.1. Một tài liệu lớp dữ liệu

Dưới đây là một tài liệu nguồn hợp lệ, có thể đưa vào `parseLayerDocument`:

```json
{
  "schemaVersion": 1,
  "profileId": "garden/helper",
  "patch": {
    "movement": {
      "maxSpeedMps": 1.5
    },
    "presentation": {
      "showLabel": false
    }
  }
}
```

`schemaVersion` nói định dạng tài liệu nào đang được đọc. `profileId` nói tài liệu dành cho hồ sơ nào. Chúng không thuộc patch để một lớp thông số có thể vô tình đổi danh tính hoặc đổi phiên bản parser.

Bản phát hành cấu hình còn có `revision` do công cụ phát hành cung cấp. Nó khác schema version:

- Schema version thay khi hợp đồng định dạng thay.
- Revision tăng khi công bố một bộ cấu hình mới cho cùng hồ sơ và phiên.
- Content hash nhận diện nội dung hiệu lực theo cách serialize xác định của mẫu.

Hai revision khác nhau có thể có cùng content hash nếu thông số hiệu lực giống nhau. Hai tài liệu có cách thụt lề khác nhau cũng có thể biên dịch ra cùng nội dung. Ngược lại, chỉ lưu một ID hồ sơ không đủ để tái hiện một lượt chơi nếu nội dung hồ sơ đã được chỉnh.

### 6.2. Hai giai đoạn kiểm tra, một điểm công bố

Luồng xử lý được tổ chức như sau:

```mermaid
flowchart TD
    A["Tài liệu nguồn và danh sách lớp"] --> B["Giới hạn kích thước và phân tích cú pháp"]
    B --> C{"Phiên bản và danh tính đúng?"}
    C -->|Không| X["Báo lỗi, giữ snapshot đang dùng"]
    C -->|Có| D["Kiểm tra key, kiểu và miền từng lớp"]
    D --> E{"Từng leaf hợp lệ?"}
    E -->|Không| X
    E -->|Có| F["Hợp nhất theo thứ tự, ghi nguồn"]
    F --> G{"Quan hệ liên trường hợp lệ?"}
    G -->|Không| X
    G -->|Có| H["Tính dữ liệu dẫn xuất, hash và đóng băng"]
    H --> I["Stage với expected revision"]
    I --> J{"Lệnh của tick kế tiếp hợp lệ?"}
    J -->|Không| K["Không tiến tick, chưa commit"]
    K --> J
    J -->|Có| L["Đầu tick: chuyển trạng thái và đổi snapshot"]
    L --> M["Hành vi đọc cấu hình mới, chỉ sửa instance"]
```

Việc đọc file có thể bất đồng bộ. Thời điểm file tải xong không được tự quyết định nửa đầu một tick dùng cấu hình nào. Trong mẫu, `stage` chỉ xếp một snapshot vào hàng chờ; `step` mới công bố nó tại đầu một tick hợp lệ.

Trong dự án thực, cần bổ sung danh tính phiên hoặc scene cho kết quả nạp bất đồng bộ. Nếu người chơi đã rời màn, kết quả cũ không được stage vào màn mới chỉ vì profile ID vẫn trùng.

### 6.3. Bất biến sau biên dịch

Snapshot được tạo từ bản sao dữ liệu, không giữ tham chiếu đến patch do bên gọi sở hữu. Sau đó cây object được đóng băng đệ quy. Nhờ vậy:

- Bên soạn patch sửa object cũ không làm snapshot thay theo.
- Một robot không thể sửa cấu hình làm robot khác bị ảnh hưởng.
- Dữ liệu dẫn xuất và giá trị nguồn không bị lệch vì một bên bị sửa riêng.

`Object.freeze` chỉ đóng băng trực tiếp object được truyền vào, không tự đóng băng mọi object con. Mẫu có hàm đệ quy cho cây dữ liệu acyclic mà chính bộ biên dịch tạo ra. Không dùng hàm này như tiện ích tổng quát cho mọi object JavaScript. Xem [MDN: Object.freeze](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Object/freeze).

Bộ kiểm tra plain object từ chối getter, symbol và prototype tùy chỉnh ở các object dữ liệu đầu vào. Đây là ranh giới gọn cho ví dụ, không phải sandbox chạy mã. Thực tế nên nạp từ định dạng dữ liệu đã giới hạn, không nhận object tùy ý từ mã không tin cậy rồi cho rằng validation đã biến nó an toàn.

### 6.4. Giới hạn nguồn cần nói rõ

`parseLayerDocument` nhận tối đa 16 KiB UTF-8 cho một tài liệu và chỉ nhận schema version 1. Parser JSON tiêu chuẩn không báo mọi lỗi soạn thảo mà một công cụ chuyên dụng có thể muốn bắt. Chẳng hạn key trùng trong một object có thể đã bị parser xử lý trước khi validator nhìn thấy.

Vì vậy pipeline soạn thảo nên có kiểm tra key trùng nếu cần cấm nó. Giới hạn kích thước ở đây cũng không thay thế giới hạn thời gian đọc, quyền nguồn, số tài liệu hay chính sách tải asset của sản phẩm.

Hash SHA-256 trong mẫu giúp đối chiếu nội dung. Nó không chứng minh ai đã phê duyệt cấu hình, không thay chữ ký hay xác thực nguồn. Cơ chế `WeakSet` chỉ phân biệt object do bộ biên dịch này tạo trong cùng tiến trình, không phải quyền hạn mạng.

## 7. Ví dụ hoàn chỉnh: đổi hồ sơ mà không làm mất trạng thái

### 7.1. Dữ kiện và đầu ra mong muốn

Thế giới chạy ở 20 Hz, mỗi tick dài 0.05 giây. Hai robot A và B cùng dùng hồ sơ `garden/helper`, revision 1, mặc định ở bảng mục 4.

- Khi sinh, mỗi robot có 80 năng lượng.
- Mỗi lần tưới thành công tốn cố định 5 năng lượng. Con số này là quy tắc cố định của nguyên mẫu, không phải một trường cấu hình hiện tại.
- Tick 0: A đi sang phải với trục 1 và yêu cầu tưới cây cách 1 m; B đứng yên.
- Sau tick 0: A có vận tốc 0.2 m/s, vị trí 0.01 m, năng lượng 75 và hạn tưới kế tiếp là tick 10.
- Revision 2 được stage sau tick 0: tốc độ trần 1 m/s, capacity 60, initial 50, cooldown 0.2 giây.
- Tick 1 có lệnh hợp lệ: cấu hình mới phải được áp dụng cho cả thế giới trước khi hành vi của tick này chạy.
- A không được tưới sớm ở tick 1 chỉ vì cooldown mới ngắn hơn.
- Robot C sinh sau commit revision 2 phải bắt đầu với 50 năng lượng.
- Nếu yêu cầu tưới liên tục, A được tưới lại ở tick 10; lúc đó hạn mới dùng 4 tick, thành tick 14.
- Revision 3 tắt tính năng tưới; yêu cầu ở tick 11 không tạo thêm lần tưới.

Đầu ra cần quan sát gồm trace đổi revision, số lần tưới, năng lượng từng robot, vị trí và các thời hạn. Không cần dựng hình để xác nhận những đại lượng này.

**Sản phẩm đầu-cuối:** Tài liệu nguồn ở mục 6 đi qua bộ biên dịch và thế giới mẫu chạy được ở mục 8; JSON ở mục 9 là đầu ra để đối chiếu. Bản hoàn thành phải giữ B độc lập với A, sinh C từ initial mới, giữ hạn cũ của A đến tick 10 và không tạo water ở tick 11 sau khi tắt tính năng. Các assertion đi kèm kiểm tra cả đường thành công lẫn các lần từ chối trước khi công bố.

### 7.2. Các quyết định thiết kế

**Một snapshot cho một hồ sơ trong thế giới mẫu.** Cấu hình thay đồng thời ở đầu tick, không thay từng robot tùy thứ tự tải. Nếu cần nhiều archetype cùng tồn tại, dùng bảng snapshot theo profile ID, nhưng vẫn chốt bản nhìn thấy trong một tick.

**Không nạp lại initial khi rollout.** Khi capacity giảm, năng lượng hiện tại bị chặn ở capacity mới; khi capacity tăng, robot không tự được hồi thêm. Initial chỉ dùng để sinh robot mới. Đây là chính sách của ca, không phải quy luật duy nhất. Có trò chơi chọn giữ tỷ lệ; nếu chọn cách đó phải kiểm thử và truyền đạt khác.

**Giữ nguyên hạn tuyệt đối đã hứa.** Một lần tưới đã được chấp nhận ở revision 1 giữ thời hạn tick 10. Cooldown mới chỉ áp dụng cho lần tưới được chấp nhận sau commit. Không tính lại toàn bộ hạn từ “thời điểm hiện tại” vì hành vi đó có thể kéo dài hoặc rút ngắn chờ ngoài ý định.

**Giới hạn vận tốc ngay khi tốc độ trần giảm.** Trước khi mô phỏng tick mới, vận tốc được chặn về miền tốc độ mới. Điều này tránh một khoảng tạm thời vượt trần, nhưng có thể tạo thay đổi cảm giác đột ngột. Nếu sản phẩm muốn giảm dần, cần một chính sách chuyển tiếp rõ thay vì dùng từ “tự nhiên” để che lựa chọn.

**Giữ tick rate cố định.** Thời hạn đang lưu bằng tick không được giữ nguyên số nguyên rồi đổi ý nghĩa giây khi tần số thay. Bài từ chối đổi tickHz trong phiên. Việc đổi tần số toàn thế giới cần một thiết kế riêng cho mọi đồng hồ, không chỉ cooldown.

**Không merge patch vào snapshot đang chạy.** Revision mới được xây lại từ mặc định và danh sách lớp nguồn đầy đủ của bản phát hành. Một trường đã bỏ khỏi màn chơi phải trở về nguồn thấp hơn, không tiếp tục “dính” giá trị từ lần nạp trước.

### 7.3. Nhánh lỗi và ranh giới

- Số liệu sai: không stage; thế giới vẫn dùng snapshot cũ.
- Expected revision cũ: từ chối stage thay vì ghi đè thay đổi mới hơn.
- Đã có pending: từ chối yêu cầu thứ hai; người gọi phải quyết định hủy hoặc thay pending bằng giao thức riêng.
- Một lệnh của tick sai: không tiến tick, không commit pending, không sửa robot.
- Thiếu lệnh của robot: robot nhận ý định đứng yên và không tưới.
- Tầm tương tác: mẫu nhận khoảng cách đã tính từ lớp khác. Nó không xác nhận cây còn tồn tại, bị che, hay bị một robot khác sử dụng. Những điều kiện đó phải được revalidate ở lớp tương tác của engine.
- Không đủ năng lượng: yêu cầu không được chấp nhận, không tiêu năng lượng và không bắt đầu cooldown.
- Cooldown bằng 0: có thể tưới mỗi tick, nhưng vẫn tối đa một lần cho mỗi lệnh boolean của robot trong tick đó.

Ví dụ ưu tiên ranh giới dữ liệu và thời điểm công bố. Nó không triển khai rollback mạng, va chạm, quyền máy chủ hay thao tác lưu đĩa.

## 8. Chương trình JavaScript chạy độc lập

Chép nguyên khối sau vào một file cục bộ do bạn tạo, chẳng hạn `character-config-demo.cjs`, rồi chạy `node character-config-demo.cjs`. Chương trình dùng `node:crypto` để băm nội dung, không cần thư viện bên ngoài hoặc kết nối mạng.

Các phần theo thứ tự là: kiểm tra cấu trúc → schema/mặc định → hợp nhất → biên dịch snapshot → thế giới mẫu → kiểm thử. Kiểm thử gọi bộ biên dịch nhiều lần để thăm dò ranh giới; đó không phải lời khuyên biên dịch trong mỗi tick.

```javascript
"use strict";
const { createHash } = require("node:crypto");

const own = (o, k) => Object.prototype.hasOwnProperty.call(o, k);
function fail(path, message) { throw new Error(path + ": " + message); }
function plain(o, path) {
  if (o === null || typeof o !== "object" || Array.isArray(o))
    fail(path, "expected object");
  const p = Object.getPrototypeOf(o);
  if (p !== Object.prototype && p !== null) fail(path, "plain object only");
  for (const key of Reflect.ownKeys(o)) {
    if (typeof key !== "string") fail(path, "symbol key not allowed");
    const d = Object.getOwnPropertyDescriptor(o, key);
    if (!d.enumerable || !own(d, "value")) fail(path, "data properties only");
  }
}
function exact(o, keys, path) {
  plain(o, path);
  for (const k of Object.keys(o)) if (!keys.includes(k)) fail(path + "." + k, "unknown key");
  for (const k of keys) if (!own(o, k)) fail(path + "." + k, "missing key");
}
function finite(x, min, max, path) {
  if (typeof x !== "number" || !Number.isFinite(x) || x < min || x > max)
    fail(path, "finite number outside allowed domain");
}
function integer(x, min, max, path) {
  finite(x, min, max, path);
  if (!Number.isSafeInteger(x)) fail(path, "safe integer required");
}
function identifier(x, path) {
  if (typeof x !== "string" || !/^[a-z][a-z0-9._/-]{0,63}$/.test(x))
    fail(path, "invalid identifier");
}
const number = (min, max, extra = {}) => ({ type: "number", min, max, ...extra });
const SCHEMA = {
  movement: {
    maxSpeedMps: number(0, 8), accelMps2: number(0.1, 30), brakeMps2: number(0.1, 30)
  },
  interaction: { reachM: number(0, 3), cooldownSeconds: number(0, 10, { milliseconds: true }) },
  energy: { capacity: number(1, 1000, { integer: true }), initial: number(0, 1000, { integer: true }) },
  presentation: { paletteId: { type: "enum", values: ["mint", "amber", "blue"] },
                  showLabel: { type: "boolean" } },
  features: { canWater: { type: "boolean" } }
};
const DEFAULTS = {
  movement: { maxSpeedMps: 2, accelMps2: 4, brakeMps2: 6 },
  interaction: { reachM: 1.25, cooldownSeconds: 0.5 },
  energy: { capacity: 100, initial: 80 },
  presentation: { paletteId: "mint", showLabel: true },
  features: { canWater: true }
};
function copyData(o) {
  if (o === null || typeof o !== "object") return o;
  const r = {};
  for (const k of Object.keys(o)) r[k] = copyData(o[k]);
  return r;
}
function freezeData(o) {
  if (o !== null && typeof o === "object") {
    for (const value of Object.values(o)) freezeData(value);
    Object.freeze(o);
  }
  return o;
}
freezeData(SCHEMA); freezeData(DEFAULTS);
function leaf(value, spec, path) {
  if (spec.type === "number") {
    finite(value, spec.min, spec.max, path);
    if (spec.integer && !Number.isSafeInteger(value)) fail(path, "integer required");
    if (spec.milliseconds && Math.abs(value * 1000 - Math.round(value * 1000)) > 1e-8)
      fail(path, "use whole milliseconds");
  } else if (spec.type === "boolean") {
    if (typeof value !== "boolean") fail(path, "boolean required");
  } else if (spec.type === "enum") {
    if (!spec.values.includes(value)) fail(path, "unsupported enum");
  } else fail(path, "unsupported schema leaf");
}
function merge(dst, patch, spec, origins, layer, path = "") {
  plain(patch, path || "patch");
  for (const key of Object.keys(patch)) {
    const here = path ? path + "." + key : key;
    if (!own(spec, key)) fail(here, "unknown parameter");
    const s = spec[key], value = patch[key];
    if (own(s, "type")) {
      leaf(value, s, here);
      dst[key] = value;
      origins[here] = layer;
    } else merge(dst[key], value, s, origins, layer, here);
  }
}
function seedOrigins(spec, out = {}, path = "") {
  for (const key of Object.keys(spec)) {
    const here = path ? path + "." + key : key;
    if (own(spec[key], "type")) out[here] = "defaults";
    else seedOrigins(spec[key], out, here);
  }
  return out;
}
function parseLayerDocument(text, expectedProfileId) {
  if (typeof text !== "string" || Buffer.byteLength(text, "utf8") > 16384)
    fail("document", "text exceeds 16 KiB or is not text");
  const doc = JSON.parse(text);
  exact(doc, ["schemaVersion", "profileId", "patch"], "document");
  if (doc.schemaVersion !== 1) fail("schemaVersion", "unsupported version");
  identifier(doc.profileId, "profileId");
  if (doc.profileId !== expectedProfileId) fail("profileId", "wrong profile");
  // Shape, unknown keys, ranges and cross-field rules are checked by compile.
  plain(doc.patch, "patch");
  return doc.patch;
}
const COMPILED = new WeakSet();
function compile({ profileId, revision, tickHz, layers = [] }) {
  identifier(profileId, "profileId");
  integer(revision, 1, 1000000, "revision");
  integer(tickHz, 10, 240, "tickHz");
  if (!Array.isArray(layers) || layers.length > 8) fail("layers", "max 8 layers");
  const values = copyData(DEFAULTS), origins = seedOrigins(SCHEMA), names = new Set();
  for (const item of layers) {
    exact(item, ["name", "patch"], "layer");
    identifier(item.name, "layer.name");
    if (item.name === "defaults" || names.has(item.name)) fail("layer.name", "duplicate/reserved");
    names.add(item.name);
    merge(values, item.patch, SCHEMA, origins, item.name);
  }
  if (values.energy.initial > values.energy.capacity) fail("energy", "initial exceeds capacity");
  if (values.features.canWater && values.interaction.reachM <= 0)
    fail("interaction.reachM", "positive reach required when watering enabled");
  const cooldownMs = Math.round(values.interaction.cooldownSeconds * 1000);
  const derived = { dtSeconds: 1 / tickHz, cooldownTicks: Math.ceil(cooldownMs * tickHz / 1000) };
  const canonical = JSON.stringify({ schemaVersion: 1, profileId, tickHz, values });
  const contentHash = createHash("sha256").update(canonical).digest("hex");
  const snapshot = freezeData({
    schemaVersion: 1, profileId, revision, tickHz, values, derived, origins, contentHash
  });
  COMPILED.add(snapshot);
  return snapshot;
}
function compiled(c) {
  if (!COMPILED.has(c)) fail("snapshot", "must come from compile in this process");
}
function approach(current, goal, step) {
  return current < goal ? Math.min(current + step, goal) : Math.max(current - step, goal);
}
const clamp = (x, lo, hi) => Math.max(lo, Math.min(hi, x));
class GardenWorld {
  constructor(snapshot) {
    compiled(snapshot);
    this.current = snapshot;
    this.pending = null;
    this.nextTick = 0;
    this.robots = new Map();
  }
  spawn(id) {
    identifier(id, "robot.id");
    if (this.robots.has(id)) fail("robot.id", "duplicate");
    this.robots.set(id, {
      id, xM: 0, vMps: 0, energy: this.current.values.energy.initial,
      nextWaterTick: 0, successfulWaters: 0
    });
  }
  stage(snapshot, expectedRevision) {
    compiled(snapshot);
    if (this.pending) fail("stage", "pending rollout already exists");
    if (expectedRevision !== this.current.revision) fail("stage", "stale expectedRevision");
    if (snapshot.profileId !== this.current.profileId) fail("stage", "different profile");
    if (snapshot.tickHz !== this.current.tickHz) fail("stage", "tickHz is session invariant");
    if (snapshot.revision !== this.current.revision + 1) fail("stage", "next revision required");
    this.pending = snapshot;
  }
  step(commands = {}) {
    plain(commands, "commands");
    // Validate all commands before committing rollout or mutating any robot.
    for (const id of Object.keys(commands)) {
      if (!this.robots.has(id)) fail("commands", "unknown robot");
      const q = commands[id];
      exact(q, ["move", "water", "targetDistanceM"], "command");
      finite(q.move, -1, 1, "command.move");
      if (typeof q.water !== "boolean") fail("command.water", "boolean required");
      finite(q.targetDistanceM, 0, 100, "command.targetDistanceM");
    }
    const tick = this.nextTick, events = [];
    if (this.pending) {
      const next = this.pending;
      for (const r of this.robots.values()) {
        r.energy = Math.min(r.energy, next.values.energy.capacity);
        r.vMps = clamp(r.vMps, -next.values.movement.maxSpeedMps, next.values.movement.maxSpeedMps);
        // xM, successfulWaters and absolute nextWaterTick are retained.
      }
      this.current = next;
      this.pending = null;
      events.push({ type: "config", tick, revision: next.revision, hash: next.contentHash });
    }
    const c = this.current, v = c.values, dt = c.derived.dtSeconds;
    for (const id of [...this.robots.keys()].sort()) {
      const r = this.robots.get(id);
      const q = own(commands, id) ? commands[id] : { move: 0, water: false, targetDistanceM: 100 };
      const targetV = q.move * v.movement.maxSpeedMps;
      r.vMps = approach(r.vMps, targetV, (q.move === 0 ? v.movement.brakeMps2 : v.movement.accelMps2) * dt);
      r.xM += r.vMps * dt;
      if (q.water && v.features.canWater && tick >= r.nextWaterTick &&
          q.targetDistanceM <= v.interaction.reachM && r.energy >= 5) {
        r.energy -= 5;
        r.successfulWaters++;
        r.nextWaterTick = tick + c.derived.cooldownTicks;
        events.push({ type: "water", tick, id, revision: c.revision });
      }
    }
    this.nextTick++;
    return events;
  }
  view(id) {
    if (!this.robots.has(id)) fail("view", "unknown robot");
    return { ...this.robots.get(id) };
  }
}
let checks = 0;
function check(ok, name = "") { checks++; if (!ok) throw new Error("CHECK FAILED " + name); }
function eq(a, b, name = "") { check(JSON.stringify(a) === JSON.stringify(b), name); }
function near(a, b, name = "") { check(Math.abs(a - b) <= 1e-9, name); }
function rejects(fn, name = "") {
  let caught = false;
  try { fn(); } catch { caught = true; }
  check(caught, name);
}
const mk = (revision = 1, patch = {}, tickHz = 20) => compile({
  profileId: "garden/helper", revision, tickHz,
  layers: [{ name: "level", patch }]
});
const base = mk();
eq(base.derived.cooldownTicks, 10);
eq(base.origins["movement.maxSpeedMps"], "defaults");
const tuned = compile({
  profileId: "garden/helper", revision: 2, tickHz: 20,
  layers: [
    { name: "archetype", patch: { movement: { maxSpeedMps: 3 }, presentation: { paletteId: "blue" } } },
    { name: "level", patch: { movement: { maxSpeedMps: 1 }, presentation: { showLabel: false } } }
  ]
});
eq(tuned.values.movement.maxSpeedMps, 1);
eq(tuned.values.movement.accelMps2, 4);
eq(tuned.values.presentation.showLabel, false);
eq(tuned.origins["movement.maxSpeedMps"], "level");
eq(tuned.origins["movement.accelMps2"], "defaults");
check(Object.isFrozen(tuned.values.movement));
rejects(() => { tuned.values.movement.maxSpeedMps = 5; });
const zero = mk(1, { movement: { maxSpeedMps: 0 }, features: { canWater: false }, interaction: { reachM: 0 } });
eq(zero.values.movement.maxSpeedMps, 0);
eq(zero.values.features.canWater, false);
for (const bad of [null, [], "3", NaN, Infinity, -1, 9]) {
  rejects(() => mk(1, { movement: { maxSpeedMps: bad } }), "bad speed");
}
for (const patch of [
  { movement: { maxSpeeedMps: 3 } }, { movement: null },
  { features: { canWater: 1 } }, { presentation: { paletteId: "purple" } },
  { energy: { capacity: 50 } }, { energy: { initial: 3.5 } },
  { interaction: { reachM: 0 } }, { interaction: { cooldownSeconds: 0.0001 } },
  { schemaVersion: 1 }, JSON.parse('{"__proto__":{"polluted":true}}')
]) rejects(() => mk(1, patch));
const accessor = {};
Object.defineProperty(accessor, "movement", { enumerable: true, get() { throw Error("must not read"); } });
rejects(() => mk(1, accessor));
rejects(() => compile({ profileId: "bad id", revision: 1, tickHz: 20 }));
rejects(() => mk(1, {}, 20.5));
rejects(() => mk(0));
rejects(() => compile({ profileId: "garden/helper", revision: 1, tickHz: 20,
  layers: [{ name: "same", patch: {} }, { name: "same", patch: {} }] }));
const source = { movement: { maxSpeedMps: 3 } };
const isolated = mk(1, source); source.movement.maxSpeedMps = 7;
eq(isolated.values.movement.maxSpeedMps, 3);
eq(mk(1).contentHash, mk(2).contentHash, "revision not content");
const documentText = '{"schemaVersion":1,"profileId":"garden/helper","patch":{"movement":{"maxSpeedMps":1.5}}}';
eq(parseLayerDocument(documentText, "garden/helper").movement.maxSpeedMps, 1.5);
rejects(() => parseLayerDocument(documentText, "garden/other"));
rejects(() => parseLayerDocument(documentText.replace('"schemaVersion":1', '"schemaVersion":2'), "garden/helper"));
rejects(() => parseLayerDocument(" ".repeat(16385), "garden/helper"));
rejects(() => parseLayerDocument("{", "garden/helper"));
rejects(() => parseLayerDocument('{"schemaVersion":1,"profileId":"garden/helper","patch":{},"speed":3}', "garden/helper"));
for (let ms = 0; ms <= 10000; ms += 7) {
  const c = mk(1, { interaction: { cooldownSeconds: ms / 1000 } });
  eq(c.derived.cooldownTicks, Math.ceil(ms * 20 / 1000), "tick conversion");
}
const demo = new GardenWorld(base);
demo.spawn("a"); demo.spawn("b");
demo.step({
  a: { move: 1, water: true, targetDistanceM: 1 },
  b: { move: 0, water: false, targetDistanceM: 1 }
});
near(demo.view("a").xM, 0.01);
eq(demo.view("a").energy, 75);
eq(demo.view("b").energy, 80);
const rollout = mk(2, {
  movement: { maxSpeedMps: 1 },
  energy: { capacity: 60, initial: 50 },
  interaction: { cooldownSeconds: 0.2 }
});
demo.stage(rollout, 1);
eq(demo.current.revision, 1);
const beforeInvalid = demo.view("a");
rejects(() => demo.step({ missing: { move: 0, water: false, targetDistanceM: 0 } }));
eq(demo.current.revision, 1); eq(demo.nextTick, 1); eq(demo.view("a"), beforeInvalid);
const switched = demo.step({ a: { move: 1, water: true, targetDistanceM: 1 } });
eq(switched.length, 1); eq(switched[0].type, "config");
eq(demo.current.revision, 2); near(demo.view("a").xM, 0.03);
eq(demo.view("a").energy, 60); eq(demo.view("a").nextWaterTick, 10);
demo.spawn("c"); eq(demo.view("c").energy, 50);
for (let t = 2; t <= 10; t++) demo.step({ a: { move: 0, water: true, targetDistanceM: 1 } });
eq(demo.view("a").successfulWaters, 2);
eq(demo.view("a").energy, 55);
eq(demo.view("a").nextWaterTick, 14);
rejects(() => demo.stage(mk(3), 1));
rejects(() => demo.stage(mk(4), 2));
rejects(() => demo.stage(mk(3, {}, 30), 2));
rejects(() => demo.stage({ ...mk(3) }, 2), "not branded");
const disabled = mk(3, { features: { canWater: false } });
demo.stage(disabled, 2);
rejects(() => demo.stage(disabled, 2), "one pending");
demo.step({ a: { move: 0, water: true, targetDistanceM: 0 } });
eq(demo.view("a").successfulWaters, 2);
eq(demo.view("a").energy, 55);
function replay(reverseInsertion) {
  const w = new GardenWorld(base);
  for (const id of reverseInsertion ? ["b", "a"] : ["a", "b"]) w.spawn(id);
  const events = [];
  for (let t = 0; t < 40; t++) {
    if (t === 15) w.stage(mk(2, { movement: { maxSpeedMps: 0.75 } }), 1);
    const a = { move: t < 20 ? 1 : 0, water: t % 3 === 0, targetDistanceM: 1 };
    const b = { move: t < 10 ? -1 : 0, water: t % 7 === 0, targetDistanceM: 2 };
    events.push(...w.step(reverseInsertion ? { b, a } : { a, b }));
  }
  return { a: w.view("a"), b: w.view("b"), events, hash: w.current.contentHash };
}
eq(replay(false), replay(true), "stable iteration");
for (let speedStep = 0; speedStep <= 40; speedStep++) {
  const speed = speedStep / 10, w = new GardenWorld(mk(1, { movement: { maxSpeedMps: speed } }));
  w.spawn("a");
  for (let t = 0; t < 80; t++) {
    w.step({ a: { move: t < 40 ? 1 : -1, water: false, targetDistanceM: 0 } });
    check(Number.isFinite(w.view("a").xM), "finite position");
    check(Math.abs(w.view("a").vMps) <= speed + 1e-9, "speed bound");
  }
}
console.log(JSON.stringify({
  checks,
  demo: { nextTick: demo.nextTick, revision: demo.current.revision, a: demo.view("a"), c: demo.view("c") },
  sameReplay: JSON.stringify(replay(false)) === JSON.stringify(replay(true))
}, null, 2));
```

## 9. Đọc kết quả và hiểu phạm vi bằng chứng

### 9.1. Đầu ra của chương trình

Khi chạy nguyên khối chương trình trên, phần cuối in:

```json
{
  "checks": 8056,
  "demo": {
    "nextTick": 12,
    "revision": 3,
    "a": {
      "id": "a",
      "xM": 0.035,
      "vMps": 0,
      "energy": 55,
      "nextWaterTick": 14,
      "successfulWaters": 2
    },
    "c": {
      "id": "c",
      "xM": 0,
      "vMps": 0,
      "energy": 50,
      "nextWaterTick": 0,
      "successfulWaters": 0
    }
  },
  "sameReplay": true
}
```

`nextTick: 12` nghĩa là các tick 0 đến 11 đã được xử lý, không phải tick 12 đã chạy. A đi một đoạn rất ngắn trong hai tick đầu, rồi phanh về 0. Tại tick 10, A tưới lần thứ hai và giữ thời hạn 14 dù revision 3 đã tắt tưới ở tick 11.

Robot C giữ 50 năng lượng sau lần rollout tiếp theo. Revision 3 có capacity mặc định 100 và initial mặc định 80, nhưng tăng capacity không được coi là hồi năng lượng, và initial không áp dụng lại cho instance đã sinh.

Giá trị hash không được in trong ảnh chụp kết quả này để người học tập trung vào hợp đồng. Nó vẫn có trong snapshot và sự kiện config. Nếu tự sửa thuật toán serialize hoặc schema, hãy kiểm tra lại cách băm; không hứa hash sẽ giống giữa các cách triển khai khác ngôn ngữ.

### 9.2. Các nhóm kiểm thử đang bảo vệ điều gì?

- **Kiểu và miền:** chuỗi số, NaN, vô hạn, key sai, enum ngoài danh sách và độ phân giải cooldown không hợp lệ.
- **Ghi đè:** trường thiếu giữ nguồn cũ; false và 0 được giữ; dữ liệu nhóm không mất các trường không ghi đè.
- **Cô lập:** patch nguồn bị sửa sau compile không làm snapshot thay; sửa nested config đã đóng băng bị chặn.
- **Lịch công bố:** stage không đổi current; lệnh tick sai không commit pending; expected revision cũ bị từ chối.
- **Chuyển trạng thái:** giảm capacity chặn năng lượng, không reset initial, giữ hạn cooldown cũ.
- **Tái hiện:** thay thứ tự đưa robot vào Map và thứ tự key của commands không làm đổi trace kết quả.
- **Bất biến chuyển động:** các giá trị thử cho tốc độ không tạo vị trí không hữu hạn hoặc vận tốc vượt trần trong kịch bản đã chạy.

Số lượng assertions không phải chỉ số chất lượng tổng quát. Một vòng lặp thăm dò nhiều giá trị tạo nhiều lần kiểm tra; nó không thay thế một test case còn thiếu về đổi scene hoặc quyền cập nhật. Cần đọc mục tiêu của từng nhóm, không chỉ nhìn số 8056.

### 9.3. Những điều kiểm thử này không chứng minh

Đây là kiểm thử mô hình dữ liệu và mô phỏng JavaScript xác định trong một tiến trình. Nó không đo FPS, thời gian GC, độ trễ input, băng thông tải hoặc bộ nhớ engine.

Nó cũng không xác nhận:

- Va chạm thực tế giữ nguyên hành vi như motor một chiều mẫu.
- UI đã hiển thị đúng nguồn ghi đè hoặc đọc được bằng công nghệ hỗ trợ.
- Asset được lưu bền khi tiến trình hoặc thiết bị gặp sự cố.
- Cấu hình từ máy khác đã được xác thực.
- Replay số thực sẽ giống hệt trên mọi engine, máy và phiên bản runtime.
- Một lớp có các field public có thể chống mã khác tự ý sửa `world.robots` hoặc `world.current`.

Trong sản phẩm, nên ẩn chi tiết state sau API hoặc dùng ranh giới module phù hợp. Trường public ở đây giữ ví dụ dễ quan sát, không phải mô hình phân quyền. Bộ điều khiển engine phải tự bảo vệ thứ tự gọi, trạng thái vật lý và đầu vào từ bên ngoài.

## 10. Đưa kiến trúc vào dự án mà không đánh mất ranh giới

### 10.1. Dữ liệu soạn thảo, dữ liệu chạy và save là ba sản phẩm khác nhau

Một file dễ sửa cho người thiết kế có thể chứa mô tả, đơn vị, nhóm inspector, tham chiếu asset và ghi chú. Snapshot hiệu lực nên chỉ giữ những gì runtime hoặc công cụ chẩn đoán cần. Save chứa trạng thái của một lượt chơi, không nên là bản dump tùy tiện của asset đang mở trong editor.

Ví dụ luồng phù hợp:

1. Người thiết kế chỉnh nguồn, chạy kiểm tra kiểu và miền.
2. Công cụ xác định danh sách lớp, schema, revision và nội dung hiệu lực.
3. Runtime nhận snapshot hợp lệ, không phải tiếp tục giải thích file soạn thảo trong mỗi frame.
4. Save lưu state instance cùng danh tính cấu hình cần tái hiện.
5. Load chọn rõ: yêu cầu đúng cấu hình cũ, hay migrate state sang cấu hình được hỗ trợ mới.

Nếu save chỉ giữ `profileId: garden/helper`, sau một đợt cân bằng, bản load có thể dùng capacity và tốc độ khác mà không ai biết. Hãy ghi ít nhất revision hoặc content identity phù hợp với chính sách sản phẩm. Nếu muốn hỗ trợ bản cũ, còn phải lưu giữ được nội dung mà identity đó trỏ đến; một hash không tự khôi phục file đã xóa.

Đừng serialize `COMPILED` hay cho rằng `WeakSet` sống qua lần khởi động mới. Sau load, phải nạp lại nguồn/bundle được tin cậy, kiểm tra định dạng rồi biên dịch lại. Snapshot được trao đổi qua tiến trình không còn bằng chứng brand nội bộ của tiến trình trước.

### 10.2. Điểm nối với Unity và Godot

Trong Unity, ScriptableObject phù hợp làm tài sản dữ liệu dùng chung; nó không thay thế state riêng của mỗi nhân vật. Một hướng triển khai là đọc tài sản soạn thảo rồi tạo dữ liệu hiệu lực không bị gameplay sửa. Tránh giữ năng lượng hiện tại trong tài sản chung. Khả năng lưu dữ liệu lúc chạy phụ thuộc môi trường, không suy từ việc asset sửa được trong Editor. Xem [Unity 6000.1: ScriptableObject](https://docs.unity3d.com/6000.1/Documentation/Manual/class-ScriptableObject.html).

Trong Godot, Resource có thể chứa dữ liệu cho Node sử dụng. Cần chú ý tham chiếu Resource được chia sẻ: chỉnh dữ liệu dùng chung có thể ảnh hưởng nhiều instance. Hãy quyết định rõ dữ liệu nào dùng chung, dữ liệu nào sao chép và state nào thuộc Node. Xem [Godot 4.5: Resources](https://docs.godotengine.org/en/4.5/tutorials/scripting/resources.html).

Các đoạn mô tả trên chỉ ánh xạ vai trò kiến trúc. Chương trình mẫu không chạy Unity hoặc Godot và không kiểm tra API editor. Khi dùng phiên bản khác, đối chiếu tài liệu và xác nhận hành vi duplicate/cache/import của đúng phiên bản đó.

### 10.3. Giá trị inspector không thay validation

Một thanh trượt có min/max giúp thao tác, nhưng không phải bằng chứng mọi dữ liệu đầu vào đều hợp lệ. Dữ liệu có thể đi qua import, script, save cũ hoặc một đường nạp khác.

Tách hai vai trò:

- **Hướng dẫn soạn:** nhãn rõ đơn vị, mô tả, nhóm logic, ví dụ, dải gợi ý.
- **Chấp nhận thực thi:** kiểm tra kiểu, trường lạ, miền cứng, quan hệ, tài nguyên tham chiếu và quyền nguồn.

Có thể cho người thiết kế thử giá trị ngoài dải gợi ý trong editor, nhưng runtime vẫn phải có miền chấp nhận của chính nó. Nếu dải gợi ý và miền cứng khác nhau, công cụ cần thể hiện sự khác biệt, không chỉ có một con số min/max mang hai ý nghĩa.

Với tham chiếu asset, không lưu chuỗi tùy ý rồi tải ngay trong tick. Resolve ID tới tài nguyên được cho phép ở bước chuẩn bị; kiểm tra thiếu tài nguyên và lựa chọn fallback trước khi công bố snapshot. Một enum palette không tự đảm bảo shader/material tương ứng đã sẵn sàng.

### 10.4. Rollout lớn hơn một hồ sơ

Mẫu thay một hồ sơ cho cả thế giới. Nếu bản cập nhật đồng thời đổi robot, vật phẩm và màn chơi, việc thay từng bộ độc lập có thể tạo tổ hợp không hợp lệ.

Ví dụ một cấu hình mới giả định robot được mang ba chậu, nhưng bảng túi đồ vẫn là bản chỉ có hai ô. Khi có ràng buộc xuyên dữ liệu, nên xây một bundle đã kiểm tra toàn cục rồi công bố một identity bundle tại ranh giới tick hoặc lúc chuyển màn.

Điều đó không có nghĩa khóa mọi thông số vào một file khổng lồ. File soạn thảo có thể nhỏ và tách theo người phụ trách; điểm công bố vẫn có thể là một manifest cố định với các nội dung đã giải quyết.

Quyết định thay đổi nào được áp dụng khi đang chơi cũng là thiết kế trải nghiệm:

- Màu nhãn có thể cho phép thay tức thời nếu tài nguyên sẵn.
- Capacity cần chính sách chuyển state.
- Cấu trúc túi đồ có thể chỉ đổi khi quay về màn chuẩn bị.
- Tick rate trong bài không đổi trong phiên.
- Dữ liệu đụng đến kết quả chơi được xếp hạng cần chính sách công bằng và ghi nhận phiên bản phù hợp.

Không dùng khả năng hot reload làm lý do cho phép mọi thứ hot reload.

### 10.5. Thay schema cần migration có tên

Đổi trường từ `speed` sang `maxSpeedMps` chỉ là đổi tên nếu hợp đồng cũ cũng thực sự dùng mét/giây. Nếu phiên bản cũ lưu pixel/giây, migration còn cần quy đổi theo tỷ lệ thế giới xác định.

Một migration phải trả lời:

- Nó nhận đúng phiên bản nào?
- Nó tạo ra phiên bản nào?
- Quy tắc với trường thiếu và trường thừa là gì?
- Nó có mất dữ liệu hay không?
- Nếu không thể chuyển, người dùng công cụ thấy lỗi nào?
- Nó được kiểm thử bằng các bản nguồn cũ nào?

Đừng cho validator hiện tại tự đoán đơn vị từ độ lớn con số. Một tốc độ 200 có thể là 200 pixel/giây ở một trò chơi và dữ liệu lỗi ở trò chơi khác.

Mẫu chỉ hỗ trợ version 1 và từ chối version khác. Đây là lựa chọn trung thực hơn một “migration” giả chỉ sửa nhãn phiên bản. Khi thêm version 2, hãy giữ phép chuyển đổi tách khỏi mã hành vi và kiểm tra lại kết quả bằng validator của version đích.

## 11. Lỗi thường gặp và cách sửa

| Biểu hiện | Nguyên nhân cần kiểm tra | Cách sửa hoặc thí nghiệm cô lập |
|---|---|---|
| Đặt tốc độ 0 nhưng robot vẫn đi | Dùng phép OR để lấy mặc định | Kiểm tra own-property; thêm test với 0 |
| Tắt tính năng nhưng vẫn được bật | false bị coi là không có giá trị | Giữ boolean chính xác, không truthy-coercion |
| Chỉnh một robot làm robot khác đổi state | State nằm trong object cấu hình chung | Tách instance state; thử A tưới và xác nhận B không mất năng lượng |
| Một lần đổi capacity hồi đầy năng lượng | Gán lại initial khi rollout | Viết bảng migration state, chỉ dùng initial khi spawn |
| Sửa tốc độ trong archetype không thấy tác dụng | Màn chơi hoặc lớp thử nghiệm ghi đè | Hiển thị giá trị hiệu lực và nguồn thắng |
| Ghi đè một trường làm mất gia tốc | Thay cả object movement bằng patch | Hợp nhất theo schema hoặc yêu cầu nhóm đầy đủ có kiểm tra |
| Robot A dùng bản mới, robot B dùng bản cũ cùng tick | Commit ngay khi file tải xong | Chốt snapshot ở một ranh giới mô phỏng |
| Hành động sẵn sàng sớm sau đổi cấu hình | Tính lại hạn cũ bằng cooldown mới | Giữ thời hạn đã ghi nhận; áp dụng bản mới cho hành động mới |
| Một key gõ sai không báo lỗi | Bộ đọc bỏ qua trường lạ | Từ chối key không thuộc schema, báo đường dẫn |
| Dữ liệu hợp lệ nhưng vị trí thành NaN | Đầu vào hoặc state chưa được kiểm tra | Tách test config và test command; tìm tick đầu xuất hiện không hữu hạn |
| Bỏ một override nhưng giá trị cũ vẫn còn | Merge patch vào current qua nhiều lần reload | Biên dịch lại từ nguồn chuẩn và danh sách lớp đầy đủ |
| Replay khác dù input giống nhau | Không ghi lịch rollout, tick rate hoặc nội dung config | Ghi identity và tick commit; kiểm tra thứ tự xử lý |
| Hash giống nhưng người chơi vẫn thấy khác | Hash chỉ bao phần thông số, code/asset khác | Xác định bundle/code/asset version cần đối chiếu, không chỉ một hash |
| Lỗi chỉ xuất hiện khi load save cũ | Schema/state compatibility bị bỏ qua | Tạo fixture version cũ, migration rõ hoặc từ chối có giải thích |

Khi debug, ưu tiên tái hiện nhỏ: một robot, một snapshot, một chuỗi command ngắn và một tick đổi cấu hình. Ghi nhận trước/sau bằng đơn vị thật, không chỉ ghi “speed changed”. Một log hữu ích có profile, revision, content hash, tick, nguồn trường và state bị chuyển.

Không cần log mọi leaf cho mọi robot mỗi tick. Lưu snapshot metadata và sự kiện rollout một lần; ở trace ngắn mới bật chi tiết cần điều tra. Giới hạn bộ đệm trace để công cụ debug không tự tạo vấn đề hiệu năng.

## 12. Bài thực hành

Mỗi bài độc lập, trừ khi chính đề nói giữ liên tục trạng thái giữa các tick. Dùng mặc định ở mục 4 và hành vi của chương trình mục 8. Không lấy kết quả bài trước làm đầu vào ngầm.

### Bài 1 — Xếp đúng trách nhiệm

Cho các mục: tốc độ trần; năng lượng hiện tại; trục di chuyển của tick; công thức tiến vận tốc về vận tốc đích; palette ID; số tick sẵn sàng tưới tiếp theo; năng lượng khởi tạo; vị trí hiện tại; quy tắc giữ hạn cũ khi đổi cấu hình; revision đang chạy.

1. Xếp từng mục vào thông số, state, input, chính sách hoặc metadata của snapshot.
2. Nêu hai hậu quả cụ thể nếu đặt năng lượng hiện tại vào dữ liệu dùng chung.
3. Viết một hợp đồng một câu phân biệt initial và current.

Sản phẩm: bảng phân loại và ba câu giải thích. Không cần chạy engine.

### Bài 2 — Hợp nhất mà không làm mất 0 và false

Biên dịch `garden/helper`, revision 7, 20 Hz với ba lớp theo đúng thứ tự:

- `archetype`: tốc độ trần 3, gia tốc 6, palette `blue`.
- `level`: tốc độ trần 1.5, capacity 60, initial 40.
- `preview`: tốc độ trần 0, tắt tưới, reach 0, ẩn nhãn.

Các trường không nói tới là không xuất hiện trong patch. Dùng đúng tên trường trong bảng mục 4.

1. Liệt kê toàn bộ giá trị hiệu lực.
2. Nêu nguồn thắng của tốc độ, gia tốc, phanh và initial.
3. Nếu tạo một bản revision 8 mới chỉ từ mặc định, không lớp nào, tốc độ là bao nhiêu? Giải thích vì sao không còn 0.

Sản phẩm: object hiệu lực và bốn provenance. Bài này kiểm tra biên dịch nguồn, không áp dụng rollout liên tục từ revision 7 sang 8 trong một world.

### Bài 3 — Phân biệt từ chối và chuyển đổi

Mỗi trường hợp sau là một lần compile riêng từ mặc định, ở 60 Hz:

A. `movement.maxSpeedMps` bằng chuỗi `"2"`.

B. `features.canWater` false và `interaction.reachM` 0.

C. Chỉ đổi capacity thành 60, giữ initial mặc định.

D. Cooldown 0.141 giây.

E. Cooldown 0.0001 giây.

F. Thêm trường `movement.maxSpeeedMps` bằng 2.

G. Tốc độ trần 0, các trường khác mặc định.

Với từng trường hợp, kết luận hợp lệ hay từ chối, lý do và đường dẫn liên quan. Với D, tính số tick và thời gian chờ theo lưới 60 Hz.

### Bài 4 — Giảm tốc độ trần giữa lượt chạy

Một world mới dùng revision 1 mặc định, 20 Hz, một robot A mới sinh. Trong tick 0, 1, 2, A luôn nhận move 1, water false, distance 0. Không có va chạm.

Sau tick 2, stage revision 2 có tốc độ trần 0.3, capacity 70, initial 40, các trường khác mặc định. Tick 3 cũng nhận cùng command. Sau tick 3, spawn robot B.

Tính:

1. Vận tốc và vị trí A sau tick 2.
2. Vận tốc và vị trí A sau tick 3, nhớ chính sách clamp trước cập nhật.
3. Năng lượng A và B sau khi B sinh.
4. Điều gì phải đổi trong hợp đồng nếu muốn giảm vận tốc từ từ thay vì clamp ngay?

Sản phẩm: bốn số chuyển động kèm đơn vị, hai giá trị năng lượng và một mô tả chính sách.

### Bài 5 — Cooldown cũ và cấu hình mới

World mới 20 Hz, revision 1 mặc định; A sinh với 80 năng lượng. A đứng yên, yêu cầu tưới cây cách 1 m tại tick 0.

Stage revision 2 sau tick 0: cooldown 0.2 giây, capacity 60, initial 50. Từ tick 1 đến hết tick 10, A đứng yên và yêu cầu tưới ở mọi tick. Các trường khác giữ mặc định.

1. Sau tick 0, năng lượng và nextWaterTick bằng bao nhiêu?
2. Sau tick 9, A đã tưới mấy lần, còn bao nhiêu năng lượng?
3. Sau tick 10, số lần tưới, năng lượng và hạn tiếp theo là gì?
4. Robot mới sinh sau commit revision 2 bắt đầu với bao nhiêu năng lượng?

Không áp dụng revision 3 ở bài này.

### Bài 6 — Tick lỗi không được công bố nửa bản

World mới ở nextTick 0, revision 1 mặc định, robot A đã sinh. Stage revision 2 với capacity 60 và initial 50, các trường khác mặc định.

- Lần gọi step đầu có command của A với move 2, water false, distance 0.
- Bắt lỗi ở bên gọi, rồi gọi `step()` không truyền command.

Hãy xác định:

1. Sau lần gọi lỗi: nextTick, current revision, pending revision, năng lượng A.
2. Sau lần gọi hợp lệ: nextTick, current revision, năng lượng A.
3. Sự kiện nào xuất hiện ở lần gọi hợp lệ, tại tick nào?
4. Vì sao “đã kiểm tra cấu hình” không cho phép bỏ bước kiểm tra command?
5. Bổ sung một test chống expected revision cũ và một test chứng minh đảo thứ tự thêm A/B không đổi trace.

<details>
<summary>Đáp án và hướng tự đối chiếu sáu bài tập</summary>

**Bài 1.** Thông số: tốc độ trần, palette ID, năng lượng khởi tạo. State instance: năng lượng hiện tại, hạn tưới tiếp theo, vị trí hiện tại. Input: trục di chuyển. Chính sách: công thức cập nhật vận tốc và quy tắc giữ hạn cũ. Metadata snapshot: revision đang chạy. Nếu current energy dùng chung, A tiêu năng lượng có thể làm B mất theo; việc spawn/reset B có thể vô tình sửa mức của A. Hợp đồng ngắn: initial chỉ được sao chép khi sinh instance mới, còn current thuộc vòng đời riêng của instance đó.

**Bài 2.** Movement: maxSpeedMps 0, accelMps2 6, brakeMps2 6. Interaction: reachM 0, cooldownSeconds 0.5. Energy: capacity 60, initial 40. Presentation: paletteId blue, showLabel false. Features: canWater false. Nguồn lần lượt cho tốc độ/gia tốc/phanh/initial là preview/archetype/defaults/level. Reach 0 hợp lệ vì tưới đã tắt. Revision 8 không có lớp bắt đầu lại từ mặc định nên tốc độ là 2 m/s. Revision không lưu lịch sử patch để tự cộng dồn.

**Bài 3.** A từ chối tại movement.maxSpeedMps vì sai kiểu. B hợp lệ. C từ chối quan hệ energy vì initial 80 lớn hơn capacity 60. D hợp lệ: 141 ms × 60/1000 = 8.46 tick, lấy trần thành 9 tick; 9/60 = 0.15 giây mô phỏng. E từ chối vì không theo bước mili giây nguyên. F từ chối key lạ. G hợp lệ, robot không di chuyển nhưng vẫn có thể tưới trong reach mặc định.

**Bài 4.** Vận tốc tăng 0.2 m/s mỗi tick. Sau tick 0: v 0.2, x 0.01; sau tick 1: v 0.4, x 0.03; sau tick 2: v 0.6 m/s, x 0.06 m. Đầu tick 3 clamp v xuống 0.3, vận tốc đích cũng 0.3 nên không tăng thêm. X mới = 0.06 + 0.3 × 0.05 = 0.075 m. A từ 80 bị chặn xuống 70; B mới sinh nhận initial 40. Nếu giảm từ từ, cần cho phép vận tốc tạm vượt trần thiết kế trong pha chuyển tiếp và định nghĩa lực/mức phanh, thời điểm hết chuyển tiếp, va chạm và cách đổi config lần nữa. Chỉ bỏ dòng clamp chưa đủ mô tả sản phẩm mong muốn.

**Bài 5.** Tick 0 tưới thành công: năng lượng 75, ready tick 10. Tick 1 commit capacity 60 nên current thành 60, nhưng ready vẫn 10. Sau tick 9 chỉ một lần tưới, năng lượng 60. Tick 10 đủ hạn nên lần thứ hai được chấp nhận, năng lượng 55; cooldown mới 4 tick nên ready 14. Robot mới sinh sau commit nhận 50. Không được dùng initial 50 để đặt lại A.

**Bài 6.** Sau lỗi: [nextTick 0, current revision 1, pending revision 2, energy 80]. Validation command chạy trước mọi mutation nên chưa áp dụng config. Sau step không command: [nextTick 1, current revision 2, energy 60]. Có một sự kiện config tại tick 0, revision 2; không có water. Config hợp lệ không đảm bảo input hợp lệ: move 2 vượt miền [-1,1]. Test stale có thể stage revision 3 với expectedRevision 1 sau khi current đã 2 và phải nhận lỗi. Test thứ tự tạo hai world cùng snapshot, cùng command từng tick, thêm A/B theo thứ tự ngược; so sánh view và event trace. Dữ liệu môi trường/rollout phải giống nhau thì so sánh mới có nghĩa.

</details>

## 13. Câu hỏi tự kiểm tra

1. Một file JSON riêng vì sao vẫn có thể làm mã hành vi bị ghép chặt?
2. Vì sao không dùng truthiness để quyết định trường ghi đè có tồn tại?
3. Khi nào quy tắc liên trường phải được kiểm tra?
4. Đóng băng object đầu tiên đã ngăn sửa object con chưa?
5. Schema version, revision và content hash giải quyết ba câu hỏi khác nhau thế nào?
6. Nếu capacity tăng từ 60 lên 100, vì sao current không tự thành 100 trong chính sách của bài?
7. Một hash đúng có chứng minh bản cấu hình được phê duyệt hay không?
8. Để tái hiện lượt chơi có rollout, ngoài input còn cần những gì?

<details>
<summary>Gợi ý trả lời tám câu tự kiểm tra</summary>

1. Khi hàm hành vi vẫn tự tìm file, parse, áp dụng mặc định và chọn phiên bản mỗi frame; trách nhiệm chưa tách dù lưu trữ đã tách.
2. Vì 0 và false có thể có ý nghĩa thiết kế hợp lệ. Kiểm tra sự hiện diện và validation giá trị là hai thao tác khác nhau.
3. Sau khi toàn bộ chuỗi lớp đã hợp nhất; vẫn kiểm tra tên/kiểu/miền từng leaf ngay khi đọc lớp.
4. Chưa. Cần cây bất biến được tạo có kiểm soát hoặc cơ chế read-only phù hợp; freeze nông không bảo vệ object con.
5. Schema version chọn hợp đồng đọc; revision chọn lần công bố trong chuỗi; content hash đối chiếu nội dung hiệu lực được băm.
6. Tăng capacity chỉ mở trần, không phát sinh sự kiện hồi năng lượng. Muốn hồi phải chọn chính sách hoặc hành động riêng.
7. Không. Hash chỉ hỗ trợ kiểm tra nội dung tương ứng, không xác thực chủ thể hay quyền phát hành.
8. Cần state đầu, code/mô hình phù hợp, tick rate, nội dung cấu hình chính xác, lịch commit ở tick nào, đầu vào môi trường liên quan và thứ tự xử lý xác định. Replay trong một mô hình không tự đảm bảo replay giữa mọi nền tảng.

</details>

Khi thiết kế hồ sơ thật, hãy viết một ghi chú ngắn gồm: nguồn chuẩn, thứ tự ghi đè, đơn vị, quy tắc từ chối, điểm công bố và bảng chuyển state. Nếu một trong những điều này còn “tùy chỗ dùng”, dữ liệu chưa có hợp đồng đủ rõ để chia sẻ an toàn giữa nhiều nhân vật.

## 14. Checklist nghiệm thu

- [ ] Phân loại từng trường thành thông số, state, input, chính sách hoặc metadata; mã cập nhật không mở hay phân tích file trong mỗi tick.
- [ ] Ghi đơn vị và miền hợp lệ cho mọi leaf; kiểm tra riêng các quan hệ initial/capacity và canWater/reach sau hợp nhất.
- [ ] Chứng minh chuỗi số, null, NaN, vô hạn và key lạ bị từ chối với đường dẫn lỗi, không bị ép kiểu hoặc sửa ngầm.
- [ ] Kiểm thử 0 và false không bị thay bằng mặc định; bỏ một override và biên dịch lại từ nguồn đầy đủ phải trả về nguồn thấp hơn.
- [ ] Đối chiếu cooldown 0.141 giây ở 60 Hz thành 9 tick và từ chối độ phân giải ngoài hợp đồng 1 ms.
- [ ] Thử sửa patch nguồn và object con sau compile; snapshot đang dùng không đổi và các robot không dùng chung state có thể sửa.
- [ ] Hiển thị được nguồn thắng của từng trường, schema version, revision và content identity; không mô tả hash như bằng chứng phê duyệt.
- [ ] Kiểm thử stage từ chối expected revision cũ, revision nhảy cóc, sai profile, đổi tick rate và pending thứ hai mà không đổi current.
- [ ] Gửi một command sai khi có pending; xác nhận tick, snapshot và state robot giữ nguyên trước khi thử lại bằng command hợp lệ.
- [ ] Khi capacity giảm, đối chiếu clamp current; khi capacity tăng, xác nhận không tự hồi và initial chỉ áp dụng cho robot mới sinh.
- [ ] Đổi cooldown giữa lượt: lần đã chấp nhận giữ hạn tuyệt đối cũ, còn lần được chấp nhận sau commit dùng cấu hình mới.
- [ ] Tái chạy trace với thứ tự thêm robot đảo ngược; ghi rõ code/config/tick cần tái hiện và tách các kiểm tra engine, scene, save khỏi bằng chứng số học.

## 15. Tài liệu tham khảo

Các nguồn sau được mở để đối chiếu khái niệm/API khi soạn bài. Những miền số, robot nhà kính, thuật toán hợp nhất, chính sách rollout và toàn bộ bài tập là thiết kế học tập của bài, không phải cấu hình chuẩn của các engine.

1. [JSON Schema — Object](https://json-schema.org/understanding-json-schema/reference/object): đối chiếu object, thuộc tính bắt buộc và trường bổ sung; mẫu không tuyên bố là trình thực thi JSON Schema.
2. [JSON Schema — Annotations](https://json-schema.org/understanding-json-schema/reference/annotations): phân biệt mô tả mặc định với hành vi điền giá trị của ứng dụng.
3. [MDN — Number.isFinite](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Number/isFinite): kiểm tra số hữu hạn, không ép chuỗi số.
4. [MDN — Object.freeze](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Object/freeze): phạm vi đóng băng và lý do cần xử lý các object con có kiểm soát.
5. [Unity 6000.1 — ScriptableObject](https://docs.unity3d.com/6000.1/Documentation/Manual/class-ScriptableObject.html): điểm nối với tài sản dữ liệu dùng chung trong Unity.
6. [Godot 4.5 — Resources](https://docs.godotengine.org/en/4.5/tutorials/scripting/resources.html): điểm nối giữa Resource dữ liệu và Node sử dụng dữ liệu.
