# Đồng bộ đầu vào, sự kiện và ảnh chụp trạng thái

> **Trọng tâm bài học:** phân biệt mẫu điều khiển đang có hiệu lực, yêu cầu rời rạc, quyết định đã commit và ảnh trạng thái để người đang chơi lẫn người vào muộn đọc cùng một thế giới.
> **Nguyên tắc cốt lõi:** chỉ authority quyết định kết quả miền; replica công bố chuỗi revision liên tục hoặc cài một nền đầy đủ nhất quán, còn hiệu ứng không bao giờ được cộng lại nước hay điểm.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân loại một dữ kiện thành mẫu điều khiển liên tục, ý định rời rạc, sự kiện đã được xác nhận hoặc ảnh chụp trạng thái.
2. Chỉ ra chủ thể nào được quyết định kết quả, thời điểm kết quả có hiệu lực và số phiên bản nào mô tả kết quả đó.
3. Thiết kế đường đi cho người tham gia muộn mà không yêu cầu phát lại toàn bộ hiệu ứng cũ.
4. Xử lý dữ liệu trùng, đến khác thứ tự, thiếu phiên bản và ảnh chụp cũ trong một mô hình hữu hạn.
5. Viết phép chuyển trạng thái có thể kiểm thử độc lập với giao diện và lớp truyền tải.
6. Giải thích giới hạn của kết quả kiểm thử trong bộ nhớ, không nhầm nó với kiểm chứng một trò chơi trực tuyến hoàn chỉnh.

## 1. Bối cảnh và kiến thức chuẩn bị

Một người chơi bấm nút tưới cây. Bản sao của người đó hiện tia nước, người cùng chơi nhìn thấy luống cây đổi màu, còn người vào phòng muộn phải biết luống nào đã được tưới. Ba nhu cầu này liên quan nhưng không phải cùng một loại dữ liệu.

Nếu chỉ phát thông báo “vừa tưới cây”, người đến muộn thiếu trạng thái. Nếu chỉ đồng bộ biến `watered = true`, giao diện không nhất thiết biết ai vừa thực hiện thao tác, yêu cầu nào đã được xử lý và có nên phát âm thanh hay không. Nếu coi mọi gói đầu vào là một mệnh lệnh phải thực hiện, mẫu giữ phím cũ có thể làm thao tác tiếp diễn sau khi người chơi đã thả phím.

Bài học xây dựng một hợp đồng đồng bộ cho trò chơi hợp tác chăm sóc nhà kính. Mọi ví dụ đều chạy trong bộ nhớ, dùng mảng để mô phỏng thứ tự bàn giao dữ liệu. Không có kết nối mạng, dịch vụ thật hay phụ thuộc engine. Mục tiêu là hiểu ý nghĩa và điều kiện áp dụng của dữ liệu trước khi chọn API truyền dữ liệu.

Bạn nên biết vòng lặp cập nhật, tick cố định, đối tượng JavaScript, hàm thuần và phép kiểm tra `assert`. Ký hiệu `S_r` là trạng thái sau lần xác nhận thứ `r`; “authority” trong bài là bên được giao quyền quyết định kết quả trò chơi. Authority là một vai trò của thiết kế, không nhất thiết đồng nghĩa với máy của người tạo phòng.

> **Điểm cần nắm:** đầu vào nói “tôi muốn gì”; sự kiện đã xác nhận nói “điều gì đã được quyết định”; ảnh chụp nói “thế giới đang ở trạng thái nào tại một mốc cụ thể”. Ba câu hỏi cần ba hợp đồng, dù cuối cùng chúng có thể cùng đi qua một thư viện.

## 2. Bốn loại thông tin dễ bị gộp nhầm

### 2.1. Mẫu điều khiển liên tục: giá trị mới nhất còn hiệu lực

Người chơi giữ hướng sang phải. Một mẫu có thể mang:

```json
{
  "epoch": "greenhouse-A",
  "sampleSeq": 27,
  "axisX": 1
}
```

Đây là trạng thái mong muốn của điều khiển tại một lần lấy mẫu, không phải lệnh “dịch chuyển thêm một mét”. Nếu mẫu 27 đến sau mẫu 28 đã được chấp nhận, áp lại mẫu 27 có thể làm lùi trạng thái điều khiển.

Một hợp đồng hợp lý cho ví dụ này là:

- Mỗi mẫu chứa đầy đủ trục điều khiển cần thiết, kể cả giá trị 0 khi thả phím.
- Chỉ nhận mẫu có số thứ tự lớn hơn mẫu đã nhận trong cùng phiên và cùng luồng.
- Mẫu mới thay thế mẫu cũ, không cộng dồn.
- Authority đọc mẫu còn hiệu lực ở mỗi tick mô phỏng.
- Sau một số tick không có mẫu mới, dùng trạng thái trung tính theo chính sách đã công bố.

“Chỉ giữ mẫu mới nhất” phù hợp với điều khiển dạng mức, không tự động phù hợp với mọi nút bấm. Nó cũng khác mô hình đồng bộ đầu vào theo tick, trong đó từng đầu vào là dữ kiện bắt buộc của mô phỏng quyết định. Bài này không triển khai lockstep, rollback hay dự đoán chuyển động.

### 2.2. Ý định rời rạc: một yêu cầu có danh tính

Bấm “tưới luống p1” là một hành động riêng. Gọi nó là `WaterCommand`:

```json
{
  "epoch": "greenhouse-A",
  "commandSeq": 4,
  "plotId": "p1",
  "generation": 1
}
```

Yêu cầu chưa chứng minh rằng nước đã bị trừ hay điểm đã tăng. Authority có thể từ chối vì bồn đã hết nước, luống đã được tưới hoặc đối tượng được nhắc tới không còn là cùng một đời.

Tên người thao tác trong hệ thống thật phải đến từ ngữ cảnh phiên đã được ràng buộc đúng, không lấy một trường tự khai trong dữ liệu làm căn cứ cấp quyền. Trong chương trình minh họa, lời gọi hàm trực tiếp đã đóng vai trò ngữ cảnh đó.

Ý định rời rạc cần một khóa nhận diện ổn định trong phạm vi đã định nghĩa. Ví dụ `(epoch, actorId, commandSeq)`. Hai lần vận chuyển cùng ý định không phải hai lần bấm mới.

### 2.3. Sự kiện đã xác nhận: một sự thật của miền trò chơi

Authority xử lý ý định và tạo ra:

```json
{
  "epoch": "greenhouse-A",
  "rev": 8,
  "kind": "WaterResolved",
  "actor": "an",
  "seq": 4,
  "plotId": "p1",
  "generation": 1,
  "accepted": true,
  "reason": null
}
```

Đây không còn là lời đề nghị. Nó mô tả một quyết định đã nằm trong lịch sử phiên bản của nhà kính. Bộ áp dụng sự kiện phải biết chính xác quyết định này thay đổi những gì.

Trong bài, một sự kiện thành công thực hiện ba thay đổi như **một phép chuyển duy nhất**:

1. Giảm bồn nước một đơn vị.
2. Đánh dấu luống đã được tưới.
3. Tăng điểm của người được ghi nhận một đơn vị.

Một yêu cầu bị từ chối cũng tạo `WaterResolved`, nhưng `accepted = false` và có lý do. Nó không thay đổi nước, luống hay điểm; nó vẫn tiến con trỏ “đã xử lý yêu cầu đến số nào”. Nhờ đưa con trỏ này vào cùng lịch sử phiên bản, ảnh chụp không có hai nội dung khác nhau chỉ vì những yêu cầu bị từ chối được xử lý giữa hai lần chụp.

Không có quy tắc phổ quát buộc mọi trò chơi phải ghi sự kiện cho mọi lần từ chối. Bạn có thể dùng một luồng phản hồi riêng. Khi đó phải thiết kế rõ phiên bản của luồng phản hồi, thời gian lưu và quan hệ của nó với ảnh chụp. Bài chọn một luồng để việc suy luận tự chứa.

### 2.4. Thông báo trình diễn: hữu ích trong khoảnh khắc

Tia nước, tiếng “tách” và biểu tượng cộng điểm là thông báo trình diễn. Nếu người vào phòng sau mười giây chỉ thấy cây đã được tưới mà không nghe lại tiếng cũ, đó thường là hành vi đúng.

Không tăng điểm thật trong callback phát hiệu ứng. Điểm thuộc trạng thái miền; hiệu ứng chỉ đọc kết quả. Nếu hiệu ứng bị bỏ qua, trò chơi vẫn phải đúng. Nếu hiệu ứng được nhận lại, nó không được tạo ra một phần thưởng mới.

| Câu hỏi | Ví dụ nhà kính | Quy tắc nhận điển hình |
|---|---|---|
| Người chơi đang giữ gì? | Trục di chuyển hiện tại | Mẫu mới thay mẫu cũ; có hạn dùng |
| Người chơi yêu cầu làm gì? | Tưới p1, yêu cầu số 4 | Nhận diện từng ý định; xử lý theo hợp đồng |
| Authority đã quyết định gì? | Yêu cầu 4 thành công ở rev 8 | Áp dụng theo thứ tự của luồng sự kiện |
| Thế giới hiện ra sao? | Bồn còn 1, p1 ướt, điểm An là 1 | Cài ảnh chụp nhất quán tại một revision |
| Nên trình diễn gì lúc này? | Tia nước của rev 8 | Không làm thay đổi kết quả miền |

## 3. Danh tính và phiên bản: mỗi con số trả lời một câu khác nhau

Một trường `sequence` duy nhất cho toàn bộ hệ thống thường làm hợp đồng mơ hồ. Cần phân biệt ít nhất:

| Trường | Phạm vi | Ý nghĩa | Không được suy ra |
|---|---|---|---|
| `epoch` | Một đời phiên nhà kính | Phân biệt hai lần khởi tạo độc lập | Epoch do dữ liệu tự khai không chứng minh quyền |
| `actorId` | Người/vai trong phiên | Chủ thể có con trỏ đầu vào riêng | Không phải định danh toàn cầu của tài khoản |
| `entityId + generation` | Một đời thực thể | Phân biệt p1 đời 1 với p1 đời 2 | ID giống nhau không có nghĩa là cùng đối tượng |
| `sampleSeq` | Luồng điều khiển của actor | Mẫu nào mới hơn | Không phải thứ tự mọi hành động của thế giới |
| `commandSeq` | Luồng yêu cầu rời rạc của actor | Yêu cầu nào được giải quyết tiếp | Không phải thời gian mô phỏng |
| `rev` | Luồng quyết định của nhà kính | Có bao nhiêu quyết định đã xác nhận | Không phải tick, frame hay số giây |

Nếu p1 bị bỏ đi rồi tạo một p1 mới, `generation` phải đổi theo chính sách vòng đời. Một yêu cầu dành cho p1 đời 1 không nên tác động tới p1 đời 2. Ví dụ chạy bên dưới giữ ba luống cố định ở đời 1; nó kiểm tra từ chối đời sai nhưng **không** triển khai sinh/hủy thực thể.

Epoch không phải một trường mà replica cứ thấy khác là tự chuyển sang. Lớp quản lý phiên phải chọn ngữ cảnh đích trước. Replica chỉ nhận dữ liệu của epoch đã gắn; muốn đổi phiên cần một quy trình chuyển phiên riêng, xóa các hàng đợi và con trỏ theo chính sách mới.

Dấu thời gian có ích cho trình diễn và đo độ trễ, nhưng không thay thế được revision của một luồng quyết định. Hai máy có thể đọc đồng hồ khác nhau; hai quyết định có thể có cùng dấu thời gian. Với một authority duy nhất, số thứ tự do authority cấp đơn giản hơn cho thứ tự miền. Đây không phải giao thức đồng thuận giữa nhiều authority.

## 4. Quyền quyết định, thứ tự xử lý và tính nguyên tử

### 4.1. Chốt đầu vào ở ranh giới rõ ràng

Một vòng cập nhật có thể đi qua các bước:

1. Nhận và kiểm tra hình dạng dữ liệu trong phạm vi adapter.
2. Chọn mẫu điều khiển đủ mới; đưa yêu cầu rời rạc hợp lệ vào hàng đợi hữu hạn.
3. Ở ranh giới tick, chốt tập yêu cầu sẽ xét.
4. Áp dụng thứ tự đã công bố.
5. Quyết định, tạo revision và commit trạng thái.
6. Tạo thông tin đồng bộ từ kết quả đã commit.
7. Cho lớp trình diễn đọc kết quả.

Không thay đổi luật ưu tiên chỉ vì callback nào vô tình chạy trước trong một frame. Ví dụ hai người cùng muốn dùng đơn vị nước cuối: authority cần một quy tắc chọn thứ tự cụ thể. Có thể là thứ tự nhận đã được chốt, luân phiên người được ưu tiên mỗi tick hoặc một quy tắc công bằng khác phù hợp trò chơi.

Chương trình minh họa dùng thứ tự của mảng `commands` làm thứ tự đã chốt. Việc này giúp kiểm thử quyết định, nhưng **không chứng minh công bằng** khi chuyển sang trò chơi thực tế. Bàn giao sự kiện đến replica khác thứ tự không được thay đổi thứ tự authority đã xác nhận.

### 4.2. Không để người xem thấy một nửa giao dịch

Giả sử trạng thái trước là bồn 2, p1 khô, An 0 điểm. Sau quyết định thành công, kết quả phải là bồn 1, p1 ướt, An 1 điểm.

Một trạng thái trung gian “p1 ướt nhưng bồn vẫn 2” có thể khiến giao diện cho phép thao tác không đúng. Đồng bộ ba biến độc lập không tự tạo ra tính nguyên tử ở mức luật chơi.

Ở đây, reducer tạo một bản sao, thực hiện tất cả thay đổi, kiểm tra bất biến rồi mới thay tham chiếu trạng thái. Giao diện đọc bản đã commit. Khi dùng engine, bạn có thể cần một cấu trúc trạng thái ghép, một transaction revision hoặc một tầng lắp ráp trước khi công bố bản đọc. Điều đó phải được thiết kế rõ thay vì giả định callback sẽ đến theo thứ tự mong muốn.

### 4.3. Ba bất biến miền của nhà kính

Ký hiệu `W` là số luống đã được tưới, `T` là nước còn lại, `P_a` là điểm của người a. Với hai đơn vị nước ban đầu và không có bước bổ sung nước:

```text
T + W = 2
T >= 0
tổng P_a = W
```

Trong mô hình một sự kiện cho mỗi yêu cầu đã giải quyết:

```text
processed.an + processed.binh = rev
```

Các bất biến giúp phát hiện trạng thái không nhất quán, nhưng không mô tả mọi quy tắc. Hai bảng điểm có cùng tổng vẫn có thể ghi sai người. Vì thế còn phải kiểm tra quyết định, tính liên tục và nội dung của từng phiên bản, không chỉ kiểm tổng.

## 5. Hợp đồng cho mẫu điều khiển liên tục

Mẫu đầy đủ có ưu điểm: mất một mẫu cũ không nhất thiết làm mất thông tin mãi mãi vì mẫu mới tiếp tục mô tả toàn bộ trục. Ngược lại, một luồng chỉ gửi “nhấn phải” rồi “thả phải” cần thiết kế riêng cho trường hợp mất sự kiện thả.

Ví dụ độc lập sau chỉ quản lý **mẫu điều khiển**, không thay đổi vị trí và không chia sẻ con trỏ với yêu cầu tưới:


```javascript
"use strict";
const assert = require("node:assert/strict");
class LatestControl {
  constructor(epoch, staleAfterTicks = 3) {
    this.epoch = epoch;
    this.seq = 0;
    this.axis = 0;
    this.receivedAt = -1;
    this.staleAfterTicks = staleAfterTicks;
  }
  offer(sample, serverTick) {
    if (sample.epoch !== this.epoch) return false;
    if (!Number.isSafeInteger(sample.seq) || sample.seq <= this.seq) return false;
    if (!Number.isFinite(sample.axis) || Math.abs(sample.axis) > 1) return false;
    if (!Number.isSafeInteger(serverTick) || serverTick < 0 ||
        serverTick < this.receivedAt) return false;
    this.seq = sample.seq;
    this.axis = sample.axis;
    this.receivedAt = serverTick;
    return true;
  }
  forTick(serverTick) {
    assert(Number.isSafeInteger(serverTick) && serverTick >= this.receivedAt);
    const fresh = this.receivedAt >= 0 &&
      serverTick - this.receivedAt <= this.staleAfterTicks;
    return fresh ? this.axis : 0;
  }
}
const controls = new LatestControl("greenhouse-A", 3);
const sample = (seq, axis) => ({epoch: "greenhouse-A", seq, axis});
assert.equal(controls.forTick(0), 0);
assert.equal(controls.offer(sample(1, 1), 10), true);
assert.equal(controls.offer(sample(3, 0), 11), true);
assert.equal(controls.offer(sample(2, -1), 12), false);
assert.equal(controls.forTick(12), 0);
assert.equal(controls.offer(sample(4, -1), 12), true);
assert.equal(controls.forTick(15), -1);
assert.equal(controls.forTick(16), 0);
assert.equal(controls.offer(sample(4, -1), 16), false);
assert.equal(controls.forTick(16), 0);
console.log("latest-control: PASS");
```

Trong chương trình, `serverTick` là tick cục bộ của bên nhận, không phải thời gian do mẫu tự khai. Mẫu số 3 đưa trục về 0; mẫu số 2 đến sau không được làm trục trở lại -1. Với mẫu số 4 nhận ở tick 12 và giới hạn 3 tick, tick 15 vẫn dùng -1, tick 16 trở về 0. Nhận lại mẫu số 4 ở tick 16 không làm mới hạn dùng.

Chính sách trung tính sau ba tick chỉ phục vụ ví dụ, không phải thông số được khuyến nghị cho mọi trò chơi. Ngưỡng quá ngắn khiến điều khiển ngắt quãng, quá dài khiến nhân vật tiếp tục đi khi đầu vào không còn được cập nhật. Chọn ngưỡng từ yêu cầu trải nghiệm, tần suất lấy mẫu và số liệu đo trên môi trường được phép kiểm thử.

Trong tích hợp thật, cần chốt việc lấy mẫu theo lịch đã định nghĩa: xử lý đầu vào ở ranh giới tick nào, liệu dùng nhiều mẫu trong một tick hay chỉ mẫu cuối, và ai gắn thời điểm nhận. Nếu cần tái mô phỏng chính xác từng tick, phải thay hợp đồng “mẫu mới nhất” bằng hợp đồng lưu đầu vào theo tick phù hợp. Không gắn một cạnh bấm cần đếm vào trường có thể bị thay thế.

## 6. Hợp đồng cho yêu cầu rời rạc và phản hồi

### 6.1. Số thứ tự liên tục theo actor

Nhà kính dùng hai con trỏ độc lập:

```text
processed.an   = yêu cầu liên tục cuối cùng của An đã được giải quyết
processed.binh = yêu cầu liên tục cuối cùng của Bình đã được giải quyết
```

Nếu An đã được giải quyết đến số 3:

- `seq = 4`: ứng viên kế tiếp, có thể được chấp nhận hoặc từ chối theo luật.
- `seq <= 3`: đã đi qua con trỏ, không thực hiện lại.
- `seq > 4`: còn thiếu yêu cầu trước, trả “đang thiếu số 4”; không âm thầm bỏ qua.

Con trỏ không phải danh sách lưu mọi phản hồi. Nếu yêu cầu số 2 đã được giải quyết nhưng phản hồi chi tiết không còn được giữ, chỉ có `processed = 3` không cho biết lý do riêng của số 2. Giao diện có thể xóa trạng thái chờ của các yêu cầu đến số 3 và hiển thị trạng thái hiện tại; muốn mở lại từng lý do phải có nhật ký kết quả được giữ đủ lâu.

Mô hình bên dưới không có lưu trữ qua lần khởi động tiến trình. Nó chỉ ngăn áp dụng lặp trong một đời authority còn giữ con trỏ. Không gọi đó là “bảo đảm chính xác một lần trên mạng” hay “lưu bền vĩnh viễn”.

### 6.2. Đã nhận không đồng nghĩa đã commit

Nên đặt tên phản hồi rõ:

| Phản hồi | Ý nghĩa | Giao diện có thể làm |
|---|---|---|
| Đã nhận vào hàng đợi | Adapter đã có yêu cầu | Giữ biểu tượng đang chờ |
| Đã giải quyết, thành công | Authority đã commit quyết định | Đọc trạng thái đã xác nhận |
| Đã giải quyết, từ chối | Yêu cầu đã kết thúc nhưng không đổi nước/điểm | Bỏ chờ, báo lý do phù hợp |
| Đã xử lý qua số N | Con trỏ đã vượt yêu cầu | Bỏ các yêu cầu chờ đến N; không tự suy lý do từng cái |
| Thiếu số N | Chưa có chuỗi liên tục để giải quyết | Giữ yêu cầu và theo cơ chế phục hồi đã định nghĩa |

Không hiển thị dấu hoàn thành vĩnh viễn ngay khi adapter tiếp nhận một yêu cầu. Ngược lại, đừng tiếp tục xoay biểu tượng “đang gửi” sau khi một ảnh chụp tin cậy đã cho biết con trỏ giải quyết vượt qua yêu cầu đó.

Nếu người chơi bấm lại sau khi được thông báo từ chối, đó có thể là **một ý định mới** và cần số mới. Việc vận chuyển lại cùng ý định không được tự sinh số mới. Hai tình huống này phải được tách ngay tại lớp thu thập thao tác.

## 7. Hợp đồng của luồng sự kiện đã xác nhận

Một luồng đơn của nhà kính có quy tắc:

```text
S_r = reduce(S_(r-1), E_r)
E_r.rev = r
E_r.epoch = S_(r-1).epoch
```

Replica chỉ công bố `S_r` sau khi đã có nền `S_(r-1)`. Nếu nhận `E_4` khi đang ở revision 2, nó giữ sự kiện 4 trong hàng đợi chờ 3. Việc “đến sau” không phải lý do áp dụng sai thứ tự.

### 7.1. Trùng, cũ và mâu thuẫn không phải một trường hợp

- **Trùng còn nhớ nội dung:** cùng epoch, cùng revision, cùng nội dung chuẩn hóa. Bỏ qua.
- **Mâu thuẫn còn nhớ nội dung:** cùng epoch, cùng revision, nội dung khác. Dừng áp dụng, giữ trạng thái đã commit và yêu cầu một nền nhất quán.
- **Cũ ngoài cửa sổ nhớ:** revision không vượt revision hiện tại nhưng không còn dấu nội dung để so. Bỏ qua theo chính sách hiện tại; không tuyên bố đã kiểm chứng rằng nó giống bản cũ.
- **Thuộc epoch khác:** không áp dụng cho replica đã gắn phiên này.
- **Sự kiện tương lai còn thiếu nền:** chờ trong giới hạn, không đoán kết quả.

Bộ nhớ hữu hạn đồng nghĩa khả năng đối chiếu trùng cũng có phạm vi hữu hạn. Trong mã, `history` chỉ giữ các sự kiện đã áp dụng gần nhất kể từ lần cài ảnh chụp. Sau ảnh chụp, các sự kiện cũ hơn nền được bỏ qua, không được phát lại để tái tạo hiệu ứng.

### 7.2. Khoảng trống cần chính sách kết thúc chờ

Nếu sự kiện 3 không bao giờ đến, giữ sự kiện 4 vô thời hạn không giúp thế giới tiến lên. Có hai điều kiện cần phân biệt:

1. Hàng đợi quá đầy hoặc khoảng cách revision quá lớn: chuyển ngay sang cần ảnh chụp.
2. Chờ một khoảng trống quá lâu dù hàng đợi còn nhỏ: lớp điều phối cần áp dụng ngân sách chờ hữu hạn, rồi lấy nền mới.

Mã cung cấp `missingRevision()` để lớp điều phối biết đang thiếu số nào. Nó **không** có timer, không tự lấy ảnh chụp, không tự gửi lại yêu cầu. Bài kiểm thử chủ động cài một ảnh chụp được chuẩn bị sẵn. Đây là mô phỏng đường phục hồi, không phải triển khai hoàn chỉnh cơ chế vận chuyển.

### 7.3. Không cần sự kiện cho mọi thay đổi trung gian

Một bảng nước có thể được cập nhật nhiều lần giữa hai thời điểm trình diễn. Người chơi vào muộn thường chỉ cần trạng thái hiện tại. Nếu cần phân tích lịch sử, ghi thành tích hoặc giải thích một quyết định cụ thể, phải giữ sự kiện tương ứng theo yêu cầu sản phẩm.

Đừng lấy callback “giá trị đã đổi” của một thư viện làm bằng chứng rằng nó lưu mọi chuyển tiếp trung gian. Tài liệu Unity Netcode 2.4.2 phân biệt dữ liệu trạng thái được đồng bộ với các lời gọi thời điểm; giá trị trạng thái có thể được gom trước một tick đồng bộ. Điều này giải thích vì sao một biến trạng thái không thay thế tự động cho nhật ký sự kiện. [Unity: RPC vs NetworkVariable](https://mp-docs.dl.it.unity3d.com/netcode/current/learn/rpcvnetvar/)

## 8. Ảnh chụp trạng thái: một nền hoàn chỉnh tại revision R

Ảnh chụp đầy đủ trong bài gồm:

```json
{
  "schema": 1,
  "epoch": "greenhouse-A",
  "rev": 0,
  "tank": 2,
  "plots": [
    {"id": "p1", "generation": 1, "watered": false},
    {"id": "p2", "generation": 1, "watered": false},
    {"id": "p3", "generation": 1, "watered": false}
  ],
  "score": {"an": 0, "binh": 0},
  "processed": {"an": 0, "binh": 0}
}
```

“Đầy đủ” luôn phải gắn với phạm vi. Ảnh này đủ cho **miền tưới cây cố định** của ví dụ, không chứa camera, âm thanh đang phát, vị trí nhân vật hay toàn bộ thế giới của một game thực tế.

### 8.1. Những điều ảnh chụp phải cam kết

- Mọi trường thuộc cùng epoch và cùng điểm commit.
- Revision là mốc của chính dữ liệu đi kèm, không phải mốc đọc trước rồi chụp trường sau.
- Có schema được hai phía hiểu.
- Thực thể được nhận diện bằng ID và đời sống đúng.
- Có các con trỏ cần cho việc kết thúc trạng thái chờ của thao tác.
- Có thể cài một lần mà không phụ thuộc vào các hiệu ứng đã bỏ lỡ.
- Được sao chép hoặc làm bất biến đủ để không đổi nội dung sau khi công bố.

Ảnh chụp không phải ảnh màn hình. Nó cũng không mặc nhiên là bản lưu xuống đĩa. Một object mang tên `snapshot` không có tính bền qua mất tiến trình nếu chưa có thiết kế lưu trữ tương ứng.

### 8.2. Thay nền, không cộng phần thưởng lần nữa

Cài ảnh chụp revision 6 nghĩa là chuyển bản đọc sang trạng thái tại 6, rồi chỉ áp dụng các sự kiện sau 6. Không duyệt các luống đã tưới và cộng thêm điểm vào bảng hiện tại.

Giao diện nên có hai đường:

```text
render(state)          -> hiện nước, luống, điểm đúng với state
presentNewEvent(event) -> hiệu ứng của sự kiện mới thực sự đã áp dụng
```

Đường `render` phải hoạt động ngay cả khi không có một sự kiện hiệu ứng nào trước đó. Đường `presentNewEvent` không quyết định luật và không sửa điểm miền.

### 8.3. Cài nền khi sự kiện đang tiếp tục xuất hiện

Một trình tự hợp lệ:

1. Replica gắn epoch đã chọn và vào trạng thái chờ nền.
2. Lớp điều phối giữ tạm sự kiện đến trong bộ đệm hữu hạn.
3. Authority tạo ảnh chụp nhất quán tại R.
4. Replica kiểm tra rồi cài ảnh chụp R như một bước công bố.
5. Bỏ sự kiện có revision không vượt R.
6. Áp dụng chuỗi R+1, R+2… liên tục đã có; giữ các khoảng trống trong giới hạn.

Điểm khó nằm ở mốc cắt: nếu phía cung cấp chụp R nhưng chỉ đăng ký thu sự kiện từ R+2, sự kiện R+1 có thể rơi vào khoảng hở. Trong tích hợp thật, thao tác “đăng ký luồng + lấy nền” cần một ranh giới chung, hoặc nguồn phải còn giữ đủ sự kiện để lấp khoảng hở. Bộ đệm ở replica không thể khôi phục một sự kiện chưa từng được bàn giao.

```mermaid
sequenceDiagram
    participant S as Điều phối phiên
    participant A as Authority
    participant Q as Bộ đệm có giới hạn
    participant C as Replica
    participant V as Trình diễn
    S->>C: Gắn epoch đã chọn và chờ nền
    S->>Q: Đăng ký giữ sự kiện cùng mốc cắt
    A->>A: Chụp nền revision 2 nhất quán
    A->>Q: Sự kiện 3 và 4
    A->>C: Ảnh chụp tại revision 2
    C->>C: Kiểm tra và cài nền 2 nguyên khối
    C->>V: Render trạng thái 2, không phát hiệu ứng cũ
    Q->>C: Sự kiện 4
    C->>C: Chờ sự kiện 3
    Q->>C: Sự kiện 3
    C->>C: Áp dụng 3 rồi 4
    C->>V: Render trạng thái 4 và hiệu ứng mới của 3
```

### 8.4. Cũ hơn hoặc khác nội dung cùng revision

Với một replica chỉ chứa trạng thái đã xác nhận, ảnh chụp cũ hơn không được âm thầm làm lùi revision. Hai ảnh cùng epoch và cùng revision nhưng khác nội dung cũng không thể cùng là một nền duy nhất của hợp đồng này.

Mã từ chối ảnh cũ và chuyển sang lỗi khi ảnh cùng revision mâu thuẫn. Nó không giải quyết một hệ thống đã phân nhánh lịch sử. Việc chuyển authority, sửa dữ liệu hoặc phục hồi sau lỗi lưu trữ cần quy trình riêng, có thể cần một epoch mới và một lần gắn nền mới được điều phối rõ.

## 9. Ví dụ hoàn chỉnh: hai người, ba luống, hai đơn vị nước

### 9.1. Dữ kiện và quy tắc

- Epoch: `greenhouse-A`.
- Người chăm cây: `an`, `binh`.
- Ba luống p1, p2, p3; mỗi luống ở đời 1, ban đầu khô.
- Bồn có 2 đơn vị nước; tưới thành công tốn 1 đơn vị.
- Một luống chỉ cho điểm ở lần tưới thành công đầu tiên.
- Mỗi thành công cho đúng 1 điểm.
- Yêu cầu rời rạc phải được giải quyết liên tục theo số riêng của từng người.
- Mỗi yêu cầu được giải quyết sinh một revision, kể cả khi từ chối.
- Ưu tiên kiểm tra: tồn tại luống, đúng đời, chưa được tưới, còn nước.
- Thứ tự authority xét chính là thứ tự sáu hàng dưới đây.

| Rev | Yêu cầu đã xét | Kết quả | Nước còn | Điểm An / Bình |
|---|---|---|---:|---:|
| 1 | An #1 tưới p1 đời 1 | Thành công | 1 | 1 / 0 |
| 2 | Bình #1 tưới p1 đời 1 | Từ chối: đã tưới | 1 | 1 / 0 |
| 3 | Bình #2 tưới p2 đời 1 | Thành công | 0 | 1 / 1 |
| 4 | An #2 tưới p3 đời 1 | Từ chối: hết nước | 0 | 1 / 1 |
| 5 | An #3 tưới p2 đời 2 | Từ chối: sai đời | 0 | 1 / 1 |
| 6 | Bình #3 tưới p3 đời 1 | Từ chối: hết nước | 0 | 1 / 1 |

Sau revision 6, p1 và p2 ướt, p3 khô, cả hai con trỏ `processed` bằng 3. Dù sự kiện 6 đến replica trước sự kiện 1, kết quả cuối không được thay đổi.

### 9.2. Cách chạy và ranh giới của chương trình

Chạy đoạn hoàn chỉnh bên dưới bằng Node.js có module chuẩn `node:assert/strict`, trong một tiến trình JavaScript thông thường. Có thể chép vào một file riêng do bạn tạo ở môi trường học tập rồi chạy `node ten-file.js`. Chương trình không cần gói ngoài, không dùng socket, không đọc file và không mở trình duyệt.

`Authority` giữ trạng thái nguồn. `Replica` giữ một bản đọc, một bộ đệm hữu hạn và một cửa sổ so nội dung hữu hạn. `reduce` là quy tắc dùng chung để giải thích quyết định trong ví dụ, không phải lời khuyên bắt buộc mọi client sản phẩm phải tự mô phỏng toàn bộ luật authority.

Đầu vào bài học là các object JSON nhỏ, có hình dạng và kích thước được kiểm soát trong mã. Lớp adapter của sản phẩm thật còn phải giới hạn kích thước, kiểm tra miền giá trị, ràng buộc người gửi và quản lý vòng đời. Những việc đó không được thay thế chỉ bằng một vài `assert`.

`notices` là log hiệu ứng để kiểm thử sáu sự kiện, không phải hàng đợi hiệu ứng cho một phiên chạy vô hạn. Khi tích hợp, thay nó bằng luồng trình diễn được tiêu thụ hoặc bộ đệm có giới hạn. Hai cấu trúc `pending` và `history` mới là các cấu trúc có giới hạn được minh họa ở replica.


```javascript
"use strict";
const assert = require("node:assert/strict");
const ACTORS = ["an", "binh"];
const PLOTS = ["p1", "p2", "p3"];
const INITIAL_TANK = 2;
const copy = x => JSON.parse(JSON.stringify(x));
const integer = n => Number.isSafeInteger(n) && n >= 0;
const canonical = x => {
  if (Array.isArray(x)) return "[" + x.map(canonical).join(",") + "]";
  if (x !== null && typeof x === "object") {
    return "{" + Object.keys(x).sort()
      .map(k => JSON.stringify(k) + ":" + canonical(x[k])).join(",") + "}";
  }
  return JSON.stringify(x);
};
const same = (a, b) => canonical(a) === canonical(b);
function ensure(ok, message) {
  if (!ok) throw new Error(message);
}
function initial(epoch) {
  return {
    schema: 1, epoch, rev: 0, tank: INITIAL_TANK,
    plots: PLOTS.map(id => ({id, generation: 1, watered: false})),
    score: {an: 0, binh: 0},
    processed: {an: 0, binh: 0}
  };
}
function validState(s) {
  ensure(s && s.schema === 1, "schema");
  ensure(typeof s.epoch === "string" && s.epoch.length > 0, "epoch");
  ensure(integer(s.rev) && integer(s.tank), "revision/tank");
  ensure(Array.isArray(s.plots) && s.plots.length === PLOTS.length, "plots");
  let wet = 0, score = 0, processed = 0;
  for (let i = 0; i < PLOTS.length; i++) {
    const p = s.plots[i];
    ensure(p.id === PLOTS[i] && p.generation === 1, "plot identity");
    ensure(typeof p.watered === "boolean", "watered");
    wet += Number(p.watered);
  }
  for (const actor of ACTORS) {
    ensure(integer(s.score[actor]) && integer(s.processed[actor]), "actor counters");
    score += s.score[actor];
    processed += s.processed[actor];
  }
  ensure(s.tank + wet === INITIAL_TANK, "water conservation");
  ensure(score === wet, "score conservation");
  ensure(processed === s.rev, "one resolution per revision");
  return true;
}
function resolution(s, actor, plotId, generation) {
  const plot = s.plots.find(p => p.id === plotId);
  if (!plot) return "missing-plot";
  if (plot.generation !== generation) return "stale-generation";
  if (plot.watered) return "already-watered";
  if (s.tank === 0) return "empty-tank";
  return null;
}
function validEvent(e) {
  ensure(e && e.schema === 1 && e.kind === "WaterResolved", "event schema/kind");
  ensure(typeof e.epoch === "string", "event epoch");
  ensure(integer(e.rev) && e.rev > 0, "event revision");
  ensure(ACTORS.includes(e.actor), "event actor");
  ensure(integer(e.seq) && e.seq > 0, "event sequence");
  ensure(typeof e.plotId === "string", "event plot");
  ensure(integer(e.generation) && e.generation > 0, "event generation");
  ensure(typeof e.accepted === "boolean", "event accepted");
  ensure([null, "missing-plot", "stale-generation", "already-watered",
    "empty-tank"].includes(e.reason), "event reason");
}
function reduce(s, e) {
  validEvent(e);
  ensure(e.epoch === s.epoch && e.rev === s.rev + 1, "event continuity");
  ensure(e.seq === s.processed[e.actor] + 1, "command continuity");
  const reason = resolution(s, e.actor, e.plotId, e.generation);
  ensure(e.reason === reason && e.accepted === (reason === null), "event result");
  const next = copy(s);
  next.rev = e.rev;
  next.processed[e.actor] = e.seq;
  if (e.accepted) {
    next.tank--;
    next.plots.find(p => p.id === e.plotId).watered = true;
    next.score[e.actor]++;
  }
  validState(next);
  return next;
}
class Authority {
  constructor(epoch) {
    this.state = initial(epoch);
    validState(this.state);
  }
  snapshot() { return copy(this.state); }
  submit(actor, seq, plotId, generation) {
    ensure(ACTORS.includes(actor), "unknown bound actor");
    ensure(integer(seq) && seq > 0, "invalid sequence");
    ensure(typeof plotId === "string" && integer(generation) &&
      generation > 0, "invalid command shape");
    const last = this.state.processed[actor];
    if (seq <= last) return {status: "already-processed", through: last};
    if (seq !== last + 1) return {status: "gap", expected: last + 1};
    ensure(this.state.rev < Number.MAX_SAFE_INTEGER, "new epoch required");
    const reason = resolution(this.state, actor, plotId, generation);
    const event = {
      schema: 1, epoch: this.state.epoch, rev: this.state.rev + 1,
      kind: "WaterResolved", actor, seq, plotId, generation,
      accepted: reason === null, reason
    };
    const next = reduce(this.state, event);
    this.state = next; // Commit sau khi toan bo phep chuyen hop le.
    return {status: "resolved", event: copy(event)};
  }
}
class Replica {
  constructor(epoch, limit = 8) {
    ensure(typeof epoch === "string" && epoch.length > 0, "binding epoch");
    ensure(integer(limit) && limit > 0, "limit");
    this.epoch = epoch;
    this.limit = limit;
    this.state = null;
    this.pending = new Map();
    this.history = new Map();
    this.notices = []; // Chi la log VFX cuc bo de kiem thu.
    this.fault = null;
  }
  fail(reason) {
    this.fault = reason;
    this.pending.clear();
    return "needs-snapshot";
  }
  view() { return this.state === null ? null : copy(this.state); }
  missingRevision() {
    return this.state !== null && this.pending.size > 0 ?
      this.state.rev + 1 : null;
  }
  drain() {
    while (this.state && this.pending.has(this.state.rev + 1)) {
      const e = this.pending.get(this.state.rev + 1);
      let next;
      try { next = reduce(this.state, e); }
      catch (error) { return this.fail(error.message); }
      this.pending.delete(e.rev);
      this.state = next;
      this.history.set(e.rev, canonical(e));
      while (this.history.size > this.limit) {
        this.history.delete(this.history.keys().next().value);
      }
      if (e.accepted) this.notices.push(e.rev);
    }
    return "ok";
  }
  receive(raw) {
    // epoch lay tu binding da duoc chon, khong tu theo payload.
    if (!raw || raw.epoch !== this.epoch) return "other-epoch";
    if (this.fault) return "waiting-snapshot";
    let e;
    try { e = copy(raw); validEvent(e); }
    catch (error) { return this.fail(error.message); }
    if (this.state && e.rev <= this.state.rev) {
      const known = this.history.get(e.rev);
      if (known !== undefined && known !== canonical(e)) {
        return this.fail("conflicting-applied-event");
      }
      return "old-or-duplicate";
    }
    if (this.state && e.rev - this.state.rev > this.limit) {
      return this.fail("gap-too-large");
    }
    if (this.pending.has(e.rev)) {
      return same(this.pending.get(e.rev), e) ? "duplicate-pending" :
        this.fail("conflicting-pending-event");
    }
    if (this.pending.size >= this.limit) return this.fail("pending-full");
    this.pending.set(e.rev, e);
    return this.drain();
  }
  install(raw) {
    if (!raw || raw.epoch !== this.epoch) return "other-epoch";
    let s;
    try { s = copy(raw); validState(s); }
    catch (error) { return this.fail(error.message); }
    if (this.state && s.rev < this.state.rev) return "stale-snapshot";
    if (this.state && s.rev === this.state.rev && !same(s, this.state)) {
      return this.fail("conflicting-snapshot");
    }
    this.state = s;
    this.fault = null;
    this.history.clear();
    for (const rev of this.pending.keys()) {
      if (rev <= s.rev) this.pending.delete(rev);
    }
    for (const rev of this.pending.keys()) {
      if (rev - s.rev > this.limit) return this.fail("gap-too-large");
    }
    // Snapshot thay state; khong tao lai cac VFX/phan thuong cu.
    return this.drain();
  }
}
function* permutations(xs) {
  if (xs.length === 0) { yield []; return; }
  for (let i = 0; i < xs.length; i++) {
    const rest = [...xs.slice(0, i), ...xs.slice(i + 1)];
    for (const tail of permutations(rest)) yield [xs[i], ...tail];
  }
}
const EPOCH = "greenhouse-A";
const authority = new Authority(EPOCH);
const snapshots = [authority.snapshot()];
const events = [];
const commands = [
  ["an", 1, "p1", 1],
  ["binh", 1, "p1", 1],
  ["binh", 2, "p2", 1],
  ["an", 2, "p3", 1],
  ["an", 3, "p2", 2],
  ["binh", 3, "p3", 1]
];
for (const args of commands) {
  const result = authority.submit(...args);
  assert.equal(result.status, "resolved");
  events.push(result.event);
  snapshots.push(authority.snapshot());
}
const final = snapshots[6];
assert.deepEqual(events.map(e => e.accepted), [true, false, true, false, false, false]);
assert.equal(final.tank, 0);
assert.deepEqual(final.score, {an: 1, binh: 1});
assert.deepEqual(final.processed, {an: 3, binh: 3});
assert.equal(authority.submit("an", 3, "p1", 1).status, "already-processed");
assert.equal(authority.submit("an", 5, "p1", 1).status, "gap");
assert.deepEqual(authority.snapshot(), final);
let orderCases = 0;
for (const order of permutations(events)) {
  const replica = new Replica(EPOCH);
  assert.equal(replica.install(snapshots[0]), "ok");
  for (const e of order) { replica.receive(e); replica.receive(copy(e)); }
  assert.deepEqual(replica.view(), final);
  assert.deepEqual(replica.notices, [1, 3]);
  assert.equal(replica.fault, null);
  orderCases++;
}
let lossCases = 0;
for (let mask = 0; mask < (1 << events.length); mask++) {
  const replica = new Replica(EPOCH);
  replica.install(snapshots[0]);
  for (let i = events.length - 1; i >= 0; i--) {
    if ((mask & (1 << i)) !== 0) replica.receive(events[i]);
  }
  const beforeNotices = [...replica.notices];
  assert.equal(replica.install(final), "ok");
  for (const e of events) replica.receive(e);
  assert.deepEqual(replica.view(), final);
  assert.deepEqual(replica.notices, beforeNotices);
  lossCases++;
}
const bootstrap = new Replica(EPOCH);
bootstrap.receive(events[3]);
bootstrap.receive(events[2]);
assert.equal(bootstrap.view(), null);
bootstrap.install(snapshots[2]);
assert.deepEqual(bootstrap.view(), snapshots[4]);
assert.deepEqual(bootstrap.notices, [3]);
assert.equal(bootstrap.install(snapshots[0]), "stale-snapshot");
assert.deepEqual(bootstrap.view(), snapshots[4]);
const pendingConflict = new Replica(EPOCH);
pendingConflict.install(snapshots[0]);
pendingConflict.receive(events[1]);
assert.equal(pendingConflict.receive({...events[1], accepted: true}), "needs-snapshot");
assert.deepEqual(pendingConflict.view(), snapshots[0]);
assert.equal(pendingConflict.install(final), "ok");
const appliedConflict = new Replica(EPOCH);
appliedConflict.install(snapshots[0]);
appliedConflict.receive(events[0]);
assert.equal(appliedConflict.receive({...events[0], accepted: false}), "needs-snapshot");
const badSnapshot = copy(snapshots[1]);
badSnapshot.score = {an: 0, binh: 1}; // Tong diem van hop le, nhung khac cung rev.
assert.equal(appliedConflict.install(badSnapshot), "needs-snapshot");
const bounded = new Replica(EPOCH, 2);
bounded.install(snapshots[0]);
assert.equal(bounded.receive(events[5]), "needs-snapshot");
assert.equal(bounded.pending.size, 0);
const detached = new Replica(EPOCH);
const external = copy(final);
detached.install(external);
external.score.an = 999;
assert.deepEqual(detached.view(), final);
const exported = detached.view();
exported.tank = 999;
assert.deepEqual(detached.view(), final);
assert.equal(detached.receive({...events[0], epoch: "greenhouse-B"}), "other-epoch");
assert.equal(detached.install({...final, epoch: "greenhouse-B"}), "other-epoch");
assert.deepEqual(detached.view(), final);
const gap = new Replica(EPOCH);
gap.install(snapshots[0]);
gap.receive(events[2]);
assert.equal(gap.missingRevision(), 1);
assert.equal(gap.view().rev, 0);
gap.install(final);
assert.equal(gap.missingRevision(), null);
const missingPlot = new Authority(EPOCH).submit("an", 1, "pX", 1);
assert.equal(missingPlot.event.reason, "missing-plot");
assert.equal(events[3].reason, "empty-tank");
assert.equal(events[4].reason, "stale-generation");
const invalid = new Replica(EPOCH);
const broken = copy(final);
broken.tank = 1;
assert.equal(invalid.install(broken), "needs-snapshot");
assert.equal(invalid.view(), null);
const unknownSchema = new Replica(EPOCH);
assert.equal(unknownSchema.install({...final, schema: 2}), "needs-snapshot");
console.log(JSON.stringify({
  orderCases, lossCases, revision: final.rev,
  tank: final.tank, score: final.score, result: "PASS"
}));

```

### 9.3. Kết quả chạy và cách đọc

Đầu ra mong đợi:

```text
{"orderCases":720,"lossCases":64,"revision":6,"tank":0,"score":{"an":1,"binh":1},"result":"PASS"}
```

Chương trình đã được chạy với kết quả này cho bản mã trong bài. Ví dụ mẫu điều khiển độc lập in `latest-control: PASS`.

Ý nghĩa các nhóm kiểm thử:

| Nhóm | Dữ liệu đã xét | Điều đã kiểm tra |
|---|---|---|
| Thứ tự | 6! = 720 hoán vị của sáu sự kiện | Chờ revision thiếu, không thay thứ tự luật |
| Bàn giao trùng | Mỗi sự kiện trong mỗi hoán vị được đưa vào hai lần | Không tăng nước/điểm/hiệu ứng lần hai |
| Thiếu sự kiện | 2⁶ = 64 tập con, bàn giao theo chiều ngược | Ảnh chụp cuối đưa bản đọc về đúng trạng thái |
| Vào muộn | Nhận 4 và 3 trước nền 2 | Chỉ công bố sau nền; áp dụng 3 rồi 4 |
| Mâu thuẫn | Khác nội dung ở revision còn được nhớ | Giữ state đã commit, yêu cầu nền |
| Nền không hợp lệ | Sai bảo toàn nước hoặc sai schema | Không cài nền hỏng |
| Sao chép | Sửa object bên ngoài sau khi cài hoặc đọc | Không làm đổi state bên trong |
| Nhầm phiên | Dữ liệu có epoch khác | Không làm đổi replica của phiên hiện tại |

Có hai điểm dễ đọc quá mức:

- 64 tập con được khôi phục vì **bài kiểm thử chủ động đưa ảnh chụp cuối tới**. Nếu không có nền mới và thiếu sự kiện cần thiết, replica không tự hội tụ.
- Ba luống cố định đời 1 chỉ kiểm tra việc từ chối tham chiếu sai đời. Chúng không kiểm tra tái sử dụng ID, quản lý tải cảnh hay sinh/hủy thực thể động.

Đây là kiểm thử ngữ nghĩa trong một tiến trình. Nó chưa đo băng thông, độ trễ, công bằng thời gian thực, dung lượng phiên dài, lưu trữ qua sự cố, hành vi callback của engine hay hiển thị trên thiết bị. Sơ đồ Mermaid trong bài mô tả luồng, không phải kết quả đo hoặc bằng chứng đã chạy trình kết xuất Mermaid.

### 9.4. Ba quyết định thiết kế và nhánh biên nghiệm thu

1. **Một luồng revision bao gồm cả từ chối.** Con trỏ đã xử lý thuộc trạng thái hiện tại, nên tiến con trỏ cũng phải có mốc commit. Nhờ vậy snapshot tại cùng revision không thay nội dung chỉ vì vừa xử lý một yêu cầu thất bại. Đổi lại, ví dụ không thể dùng revision để đếm riêng số lần tưới thành công; phải đọc kết quả sự kiện hoặc trạng thái luống.
2. **Tính xong rồi công bố một bản sao.** Reducer tạo trạng thái kế tiếp và kiểm các bất biến trước khi authority thay bản đang giữ. Nước, luống và điểm vì thế cùng có hiệu lực trong một phép chuyển; lớp trình diễn chỉ đọc. Cách này phù hợp dữ liệu nhỏ của ca học tập, chưa phải kết luận về chi phí sao chép của một thế giới lớn.
3. **Bộ đệm hữu hạn đi cùng nền thay thế, không đi cùng lời hứa chờ mãi.** Replica chỉ drain chuỗi liên tục, nên thứ tự bàn giao không đổi người được điểm. Khi thiếu dữ liệu hoặc phát hiện mâu thuẫn, trạng thái đã commit được giữ lại; lớp điều phối phải thực sự cung cấp một ảnh nhất quán. Cài ảnh thay nước/luống/điểm bằng giá trị tuyệt đối, không phát lại phần thưởng hoặc hiệu ứng cũ.

**Nhánh biên để nghiệm thu:** nếu E3 bị thiếu nhưng E4 đã đến, revision công bố phải đứng ở 2; chỉ sự hiện diện của E4 không đủ để đoán kết quả E3. Một ảnh hợp lệ tại 4 cho phép bỏ khoảng trống cũ mà không phát lại tia nước của E3. Ngược lại, ảnh cùng revision nhưng khác nội dung phải báo mâu thuẫn, ảnh cũ phải bị từ chối, và epoch khác không được tự đổi phiên đang gắn. Những nhánh này đều được phân biệt trong chương trình, thay vì gom thành “nhận được dữ liệu là cập nhật”.

### 9.5. Vì sao replica vẫn kiểm tra luật?

Trong ví dụ, sự kiện chứa quyết định tối thiểu, không chứa toàn bộ trạng thái sau quyết định. Vì vậy replica dùng cùng reducer để suy ra trạng thái và bắt mâu thuẫn với nền đang có.

Một thiết kế khác có thể gửi phần trạng thái sau commit kèm revision rồi cài theo quy tắc nhất quán. Khi đó không cần sao chép mọi quy tắc lên client, nhưng vẫn phải có kiểm tra cấu trúc, nền áp dụng, danh tính và tính nguyên tử phù hợp.

Không trộn hai cách giữa chừng. Nếu một sự kiện vừa nói “cộng 1 điểm” vừa mang “điểm sau cùng = 3”, cần quy định cái nào là nguồn có quyền quyết định. Hai trường dư thừa mà không có điều kiện nhất quán chỉ tạo thêm cách làm sai.

### 9.6. Điều kiện hội tụ được dùng ở đây

Với cùng epoch, cùng ảnh nền hợp lệ và cùng luồng sự kiện chuẩn:

- Reducer là xác định với dữ kiện trong bài.
- Mỗi revision có một nội dung duy nhất.
- Replica chỉ áp dụng chuỗi liên tục.
- Các sự kiện cần thiết cuối cùng được bàn giao trong giới hạn, hoặc một ảnh đầy đủ đủ mới cuối cùng được cài.
- Không có nguồn khác tự sửa trạng thái miền.

Khi các điều kiện này đúng, hai replica đi qua cùng revision sẽ có cùng trạng thái. Nếu một nguồn phát hai nội dung cho cùng revision, nếu nền bị chụp lệch hoặc nếu không bao giờ lấp khoảng trống, kết luận đó không còn được bảo đảm.

## 10. Đưa hợp đồng vào engine mà không đánh đồng API với luật chơi

Phần này là bản đồ khái niệm, không phải mã tích hợp đã chạy trong Unity, Godot hay Unreal. Hãy kiểm tra phiên bản engine và gói thực sự của dự án trước khi chọn API cụ thể.

### 10.1. Unity: dữ liệu hiện tại và thông báo thời điểm

Tài liệu Netcode for GameObjects 2.4.2 mô tả `NetworkVariable` để đồng bộ giá trị hiện tại, bao gồm trường hợp người tham gia muộn; RPC và thông điệp tùy biến là giao tiếp tại một thời điểm, không tự xuất hiện lại cho người chưa kết nối lúc gửi. Với nhà kính, đây là cơ sở để tách nước/luống/điểm khỏi tia nước vừa phát. [Unity: NetworkVariables](https://mp-docs.dl.it.unity3d.com/netcode/current/basics/networkvariable/index.html)

Điều đó không có nghĩa cứ đặt ba `NetworkVariable` là có một giao dịch miền hoàn chỉnh. Bạn vẫn cần bảo đảm màn hình chỉ công bố một tổ hợp nhất quán. Cũng cần cập nhật giao diện từ giá trị nền khi đối tượng sẵn sàng, không chỉ chờ một callback đổi giá trị trong tương lai.

Hai trang Unity được dẫn ở bài thuộc bộ tài liệu đang hiển thị 2.4.2 và có thông báo ngừng cập nhật. Chúng được dùng để đối chiếu khái niệm, không làm cam kết về chữ ký API của một phiên bản gói mới hơn.

### 10.2. Godot: đồng bộ thuộc tính từ authority

`MultiplayerSynchronizer` của Godot 4.5 đồng bộ các thuộc tính được cấu hình từ multiplayer authority. Tài liệu cũng nêu giới hạn với kiểu đối tượng như `Object/Resource` và các định danh riêng của từng peer. Vì thế danh tính miền như `plotId + generation` phải được thiết kế rõ, không dùng một tham chiếu bộ nhớ cục bộ làm ID chung. [Godot 4.5: MultiplayerSynchronizer](https://docs.godotengine.org/en/4.5/classes/class_multiplayersynchronizer.html)

API multiplayer cấp cao còn có các chế độ truyền và kênh riêng. Tách kênh có thể tách các luồng bàn giao, nhưng không tự định nghĩa thứ tự giao dịch của cả nhà kính. Đặc biệt, một chế độ bỏ dữ liệu cũ theo thứ tự không tương đương với hợp đồng “mọi yêu cầu tưới đều phải được giải quyết”. [Godot 4.5: High-level multiplayer, RPC và channels](https://docs.godotengine.org/en/4.5/tutorials/networking/high_level_multiplayer.html)

Không suy số lần commit từ số lần đồng bộ thuộc tính. Hãy giữ revision và các bất biến ở tầng luật, rồi ánh xạ những dữ kiện cần xuất ra sang công cụ của engine.

### 10.3. Unreal: không suy thứ tự toàn cục từ callback

Tài liệu Epic nêu không có thứ tự xác định giữa các callback OnRep của những biến replicated khác nhau, và thứ tự RPC trên các actor khác nhau không được bảo toàn thành một thứ tự chung. Tài liệu khuyến nghị nhóm các biến liên quan trong một struct khi cần ràng buộc thứ tự phù hợp. [Epic: Replicated Object Execution Order](https://dev.epicgames.com/documentation/en-us/unreal-engine/replicated-object-execution-order-in-unreal-engine)

Áp vào nhà kính: nếu bồn thuộc một actor, bảng điểm thuộc actor khác và luống thuộc actor thứ ba, đừng coi thứ tự gửi ba cập nhật là bằng chứng người xem sẽ thấy một giao dịch nguyên khối. Thiết kế miền cần lớp commit hoặc bản đọc ghép thích hợp.

### 10.4. Thuật ngữ “state synchronization” có nhiều phạm vi

Bài viết gốc của Glenn Fiedler dùng “state synchronization” cho kỹ thuật cả hai phía mô phỏng rồi gửi đầu vào cùng cập nhật trạng thái để giữ chúng gần nhau. Đó là một thuật toán có ngữ cảnh riêng, không phải tên bắt buộc cho mọi lần cài một object snapshot. [Glenn Fiedler: State Synchronization](https://gafferongames.com/post/state_synchronization/)

Bài hiện tại không triển khai ngoại suy vật lý hoặc bộ đệm nội suy ảnh chụp. Nó tập trung vào hợp đồng ý nghĩa, thứ tự và nền dữ liệu. Khi thảo luận với nhóm, hãy nói rõ “đồng bộ giá trị hiện tại”, “luồng sự kiện”, “nội suy ảnh chụp” hay “mô phỏng hai phía” thay vì chỉ dùng một cụm từ chung.

## Lỗi thường gặp và cách sửa

| Dấu hiệu | Nguyên nhân thiết kế | Cách sửa |
|---|---|---|
| Vào muộn thấy luống khô dù người cũ thấy ướt | Chỉ có thông báo tưới, không có nền hiện tại | Cấp ảnh đủ trạng thái trước khi cho thao tác |
| Điểm tăng hai lần nhưng luống chỉ đổi một lần | Điểm được cộng trong callback hiệu ứng | Chuyển điểm vào reducer, hiệu ứng chỉ đọc |
| Thả phím rồi nhân vật lại đi | Mẫu cũ ghi đè mẫu mới | Dùng số thứ tự riêng và mẫu đầy đủ |
| Điều khiển tiếp tục quá lâu khi không có mẫu mới | Không có hạn dùng cho điều khiển dạng mức | Công bố chính sách trung tính theo tick nhận |
| Một lần bấm đôi khi biến mất | Cạnh bấm bị nhét vào giá trị mới nhất | Tách ý định có ID và phản hồi giải quyết |
| Yêu cầu cũ tác động tới luống mới cùng tên | ID được tái sử dụng mà không có đời thực thể | Kiểm tra cặp ID/đời trong hợp đồng |
| Giao diện nháy nước, điểm và luống không khớp | Công bố từng trường giữa giao dịch | Lắp ráp và commit bản đọc nguyên khối |
| Replica tiến qua khoảng trống revision | Áp dụng theo thứ tự đến | Chỉ drain chuỗi liên tục từ nền hiện tại |
| Bộ nhớ tăng mãi khi thiếu một sự kiện | Hàng đợi không giới hạn và không có kết thúc chờ | Giới hạn số lượng/khoảng cách và thời gian chờ |
| Sau ảnh chụp lại nghe tiếng của cả quá khứ | Cài nền bị hiểu thành phát lại sự kiện | Tách render trạng thái khỏi hiệu ứng mới |
| Ảnh cũ làm tụt bảng điểm | Không so epoch/revision trước khi cài | Từ chối nền cũ theo hợp đồng đã chọn |
| Hai nội dung cùng revision được áp dụng tùy lần đến | Revision không gắn với một nội dung duy nhất | Giữ state đã commit, đánh dấu lỗi, lấy nền nhất quán |
| Con trỏ yêu cầu thay đổi nhưng snapshot giữ rev cũ | Con trỏ bị cập nhật ngoài giao dịch phiên bản | Đưa nó vào commit hoặc định nghĩa phiên bản riêng |
| Test cục bộ đúng nhưng callback engine sai | Đồng nhất mô hình thuần với bảo đảm của thư viện | Kiểm thử adapter và vòng đời riêng trên phiên bản thật |

Một cách gỡ lỗi có trật tự:

1. Chụp bản đọc trước và sau ở cùng phạm vi miền.
2. Ghi epoch, revision hiện tại, revision đến và loại dữ liệu.
3. Xác định lỗi thuộc thu thập thao tác, quyết định, bàn giao, cài nền hay trình diễn.
4. Thu nhỏ thành mảng thao tác và mảng thứ tự bàn giao có thể chạy lại trong bộ nhớ.
5. Thêm kiểm tra bất biến cho nguyên nhân đó trước khi mở rộng tích hợp.

Log phục vụ bước này không cần nội dung tài khoản, thông tin cá nhân hay địa chỉ kết nối. Một mã phiên học tập, actor ẩn danh, revision và mã lý do thường đủ để phân biệt các lớp lỗi của ví dụ.

## Bài thực hành

Các bài dưới có đầy đủ dữ kiện riêng. Làm trước khi mở lời giải. Không cộng dồn trạng thái giữa các bài trừ khi đề nói dùng ca sáu sự kiện.

### Bài 1. Phân loại dữ liệu, không chỉ tên hàm

Trong một game chăm cây có các bản ghi:

1. “Trục ngang hiện là -1, mẫu số 18.”
2. “Người chơi yêu cầu tưới p2, yêu cầu số 7.”
3. “Yêu cầu số 7 thành công tại revision 25.”
4. “Bồn còn 1, p2 ướt, điểm An là 3, nền revision 25.”
5. “Phát tia nước của revision 25.”
6. “Adapter đã đưa yêu cầu số 7 vào hàng đợi.”
7. “Ảnh hiện tại nói An đã được giải quyết đến yêu cầu số 9.”
8. “Nút tưới đang được giữ.”

Hãy chỉ ra bản ghi nào đủ để thay đổi điểm thật, bản ghi nào giúp người đến muộn, và vì sao bản ghi 8 chưa xác định số lần tưới mong muốn.

<details>
<summary>Đối chiếu bài 1</summary>

1 là mẫu điều khiển dạng mức. 2 là ý định. 3 là quyết định đã xác nhận nhưng cần một nội dung sự kiện đủ dữ kiện cho reducer. 4 là ảnh trạng thái. 5 là trình diễn. 6 chỉ là tiếp nhận, không phải commit. 7 là con trỏ giải quyết nằm trong một ảnh có nền.

Điểm thật được cập nhật qua phép chuyển đã xác nhận hoặc thay thế từ ảnh trạng thái hợp lệ, không qua 1, 2, 5 hay 6. Người đến muộn cần dữ liệu hiện tại như 4, cùng danh tính, schema và các trường bắt buộc của phạm vi. Bản ghi 7 giúp kết thúc trạng thái chờ nhưng không cho biết lý do riêng của từng yêu cầu.

“Nút đang giữ” chưa nói game tưới một lần khi nhấn, lặp theo nhịp hay tưới liên tục theo thời gian. Phải định nghĩa luật thao tác trước khi chọn cách đồng bộ.

</details>

### Bài 2. Mẫu điều khiển cũ có được làm mới hạn dùng?

Dùng đúng quy tắc của `LatestControl`, hạn dùng 3 tick, epoch đúng. Lần lượt nhận:

| Tick nhận | Seq | Axis |
|---:|---:|---:|
| 20 | 1 | 1 |
| 21 | 3 | 0 |
| 22 | 2 | -1 |
| 23 | 4 | -1 |
| 27 | 4 | -1 |

Hỏi giá trị đọc tại tick 22, 26 và 27. Bản nhận cuối có gia hạn điều khiển không? Mẫu số 3 có xác nhận yêu cầu tưới số 3 không?

<details>
<summary>Đối chiếu bài 2</summary>

Tick 22 đọc 0 vì mẫu 3 đã được nhận, mẫu 2 cũ bị bỏ. Mẫu 4 nhận ở tick 23, nên tick 26 đọc -1 vì tuổi bằng 3; tick 27 đọc 0 vì tuổi bằng 4.

Bản nhận cuối là cùng số 4 nên không được nhận lại và không cập nhật `receivedAt`. Nếu cho dữ liệu trùng gia hạn, hạn dùng sẽ không còn phản ánh việc có mẫu mới. Số 3 của luồng điều khiển không xác nhận yêu cầu tưới số 3 vì đó là hai không gian số khác nhau.

</details>

### Bài 3. Drain đúng thứ tự từ một ảnh nền

Dùng nguyên ca sáu sự kiện ở mục 9. Replica đã cài ảnh revision 2. Nó nhận theo thứ tự:

```text
E5, E4, E3, E3, E6
```

Sau mỗi lần nhận, ghi revision công bố và những revision còn chờ. Cuối cùng có bao nhiêu hiệu ứng tưới mới được phát? Không tính hiệu ứng trước lúc cài nền.

<details>
<summary>Đối chiếu bài 3</summary>

| Nhận | Revision công bố | Pending |
|---|---:|---|
| E5 | 2 | 5 |
| E4 | 2 | 4, 5 |
| E3 lần đầu | 5 | Rỗng |
| E3 lần hai | 5 | Rỗng |
| E6 | 6 | Rỗng |

Khi E3 đến, reducer áp dụng 3 rồi 4 rồi 5. Chỉ E3 thành công nên chỉ có **một** hiệu ứng mới. E4 và E5 là quyết định từ chối. E3 nhận lại không cộng điểm và không phát lại hiệu ứng.

Cuối cùng nước 0, điểm An/Bình = 1/1, p1 và p2 ướt, p3 khô, hai con trỏ bằng 3. Cài nền 2 không phát lại hiệu ứng E1.

</details>

### Bài 4. Thay thứ tự authority, không thay thứ tự bàn giao

Đây là ca riêng, **bồn chỉ có 1 đơn vị**, hai luống p1/p2 đều khô, điểm và con trỏ hai người bằng 0. Bình #1 muốn tưới p1; An #1 muốn tưới p2. Luật đã chốt ưu tiên Bình trước trong tick này. Mỗi yêu cầu được giải quyết vẫn sinh một revision.

Hãy viết trạng thái sau hai quyết định. Nếu replica nhận quyết định 2 trước quyết định 1, có được cho An thành công trước không? Quy tắc ưu tiên này có tự chứng minh công bằng lâu dài không?

<details>
<summary>Đối chiếu bài 4</summary>

Revision 1: Bình thành công ở p1, bồn 0, Bình 1 điểm, An 0; con trỏ Bình 1, An 0. Revision 2: An bị từ chối vì hết nước; p2 vẫn khô, hai con trỏ cùng bằng 1.

Replica không được quyết định lại ưu tiên theo thứ tự đến. Nó chờ revision 1 rồi áp dụng 2. Ưu tiên Bình trong một tick là quy tắc xác định, nhưng chưa chứng minh công bằng trên nhiều tick; nếu luôn ưu tiên cùng người thì cần đánh giá riêng theo mục tiêu trải nghiệm.

Ca này độc lập với hằng `INITIAL_TANK = 2` của chương trình chính; không lấy bất biến tổng nước bằng 2 áp vào nó.

</details>

### Bài 5. Ảnh mới chữa được điều gì?

Dùng ca sáu sự kiện. Replica đang ở revision 2, đã giữ E5 và E6, E3/E4 không được bàn giao. Sau một thời gian chờ do lớp điều phối quản lý, nó nhận một ảnh đầy đủ hợp lệ tại revision 4.

Hỏi trạng thái sau cài và drain, số hiệu ứng mới, và điều kiện để kết luận cách này sẽ tiếp tục chữa được mọi khoảng trống về sau.

<details>
<summary>Đối chiếu bài 5</summary>

Ảnh revision 4 đã bao gồm kết quả E3 và E4, nên replica thay nền thành 4, không cần nhận lại chúng để biết nước/luống/điểm hiện tại. Nó áp dụng E5 rồi E6 và đi đến revision 6. Hai sự kiện này bị từ chối nên không phát hiệu ứng tưới mới; ảnh cũng không phát lại hiệu ứng E3.

Không thể kết luận mọi khoảng trống tương lai đều tự được chữa. Cần có đường lấy nền nhất quán đủ mới và thực sự bàn giao được nó; replica phải còn đúng epoch, hiểu schema và có quy trình cài nền đúng. Nếu không có dữ liệu mới, chỉ giữ hàng đợi không tạo thêm thông tin.

</details>

### Bài 6. Bảo toàn tổng chưa đủ để tin nội dung

Tại revision 1 của ca chính, trạng thái đúng là nước 1, p1 ướt, p2/p3 khô, điểm An/Bình = 1/0. Một ảnh khác ghi cùng epoch/revision, vẫn nước 1 và các luống như cũ, nhưng điểm là 0/1. Các con trỏ vẫn An 1, Bình 0.

Ảnh thứ hai có qua được ba bất biến số học không? Replica đang giữ đúng revision 1 phải làm gì? Chỉ kiểm tổng điểm có đủ phát hiện sai người nhận điểm không?

<details>
<summary>Đối chiếu bài 6</summary>

Ảnh thứ hai vẫn thỏa nước + số luống ướt = 2, tổng điểm = số luống ướt = 1 và tổng con trỏ = revision = 1. Vì vậy kiểm các tổng không phát hiện việc ghi điểm sai người.

Replica đã có bản đúng tại cùng revision nhận ra nội dung khác và đánh dấu mâu thuẫn, không thay thế tùy tiện. Phải điều tra nguồn nhất quán hoặc thực hiện quy trình gắn nền mới đã được xác định; không chọn ảnh có số điểm “trông hợp lý hơn”.

Nếu replica khởi đầu từ ảnh sai mà không có nền đáng tin để đối chiếu, những bất biến này không chứng minh được người nhận điểm. Độ đúng của nguồn và đường tạo ảnh vẫn là điều kiện thiết kế.

</details>

## Câu hỏi tự kiểm tra

Trả lời ngắn trước khi mở phần giải thích:

1. Vì sao mẫu điều khiển mới nhất và yêu cầu tưới cần số thứ tự riêng?
2. Một sự kiện thành công có được công bố cập nhật luống trước, điểm sau ở hai bản đọc khác nhau không?
3. Vì sao yêu cầu bị từ chối vẫn làm tăng revision trong chương trình?
4. Replica có nên tự chuyển epoch khi thấy dữ liệu mới hơn không?
5. Nhận sự kiện 9 khi đang ở 6 có chứng minh 7 và 8 không cần thiết không?
6. Cài ảnh revision 10 có bắt buộc phát lại mười hiệu ứng không?
7. Cửa sổ nhớ tám sự kiện có chứng minh một dữ liệu cũ hơn nó giống hệt bản gốc không?
8. PASS 720 hoán vị có chứng minh tích hợp trong mọi engine và mọi điều kiện truyền tải không?

<details>
<summary>Giải thích đáp án tự kiểm tra</summary>

1. Mẫu điều khiển có thể thay thế bằng mẫu mới; ý định rời rạc cần được giải quyết từng cái. Hai luồng có phạm vi và quy tắc khác nhau.
2. Không theo hợp đồng miền của bài. Cần công bố một trạng thái ghép nhất quán sau commit.
3. Nó tiến con trỏ yêu cầu. Đưa việc tiến con trỏ vào một quyết định có revision giữ ảnh trạng thái và con trỏ ở cùng mốc. Đây là lựa chọn của ví dụ, không phải luật phổ quát.
4. Không. Epoch được ràng buộc từ quy trình quản lý phiên, không được chọn chỉ theo payload hoặc so chuỗi.
5. Không. Trong luồng này phải có nền liên tục hoặc một ảnh đủ mới. Sự kiện 9 chỉ cho biết đang có dữ liệu tương lai.
6. Không. Ảnh thay trạng thái hiện tại, không khôi phục lịch sử trình diễn đã trôi qua.
7. Không. Khi nội dung đã bị bỏ khỏi cửa sổ, mã chỉ có thể bỏ qua dữ liệu cũ theo chính sách; không còn bằng chứng đối chiếu nội dung.
8. Không. Test chỉ xác nhận những dữ kiện, phạm vi và đường xử lý đã mô hình hóa. Adapter, vòng đời, timer, lưu trữ và engine cần kiểm thử riêng.

</details>

## Checklist nghiệm thu

Trước khi nối mô hình vào một nguyên mẫu có nhiều người, hãy tự đánh dấu:

- [ ] Mỗi dữ kiện đã được phân loại: điều khiển dạng mức, ý định, sự kiện, nền hay hiệu ứng.
- [ ] Đã công bố ai quyết định, ranh giới tick và quy tắc ưu tiên khi tranh cùng tài nguyên.
- [ ] Actor đến từ ngữ cảnh phiên đúng, không từ một tên tùy ý trong dữ liệu.
- [ ] Epoch, đời thực thể, số mẫu, số yêu cầu và revision có phạm vi riêng.
- [ ] Thu thập thao tác phân biệt bấm mới với vận chuyển lại cùng ý định.
- [ ] Đã phân biệt tiếp nhận, giải quyết thành công, từ chối và con trỏ đã xử lý.
- [ ] Phép chuyển miền bảo toàn nước/điểm và công bố nguyên khối.
- [ ] Ảnh chứa đủ dữ liệu của đúng phạm vi cùng một điểm commit.
- [ ] Người vào muộn thấy giao diện đúng mà không cần các hiệu ứng quá khứ.
- [ ] Cài nền và thu sự kiện có mốc cắt rõ, không tạo khoảng hở R+1.
- [ ] Pending/history và ngân sách chờ có giới hạn; có đường phục hồi thực sự.
- [ ] Mâu thuẫn cùng revision không bị coi là một bản trùng bình thường.
- [ ] Điều khiển thiếu mẫu mới có chính sách hết hạn hợp lý và đo được.
- [ ] Render không sửa điểm; hiệu ứng không quyết định kết quả.
- [ ] Kết quả kiểm thử thuần, adapter và engine được báo riêng, không gộp thành một lời khẳng định.

Các số đo hữu ích khi tích hợp gồm độ sâu pending, khoảng cách giữa revision nhận và revision đã công bố, số lần chờ nền, tuổi mẫu điều khiển theo tick, số yêu cầu đang chờ giải quyết và số nền bị từ chối do cũ/khác schema/mâu thuẫn. Không gộp chúng thành một tỷ lệ “đồng bộ thành công” duy nhất vì mỗi số chỉ một lớp vấn đề khác nhau.

## Ghi nhớ

**Kết luận:** chọn API sau khi đã trả lời rõ “đây là ý định, sự thật đã commit hay trạng thái hiện tại?”. Một ảnh nền đúng, một thứ tự quyết định rõ và một đường trình diễn không sửa luật thường giúp nguyên mẫu nhiều người dễ hiểu và dễ kiểm thử hơn việc gửi thêm thông báo mà chưa xác định ý nghĩa.

## Tài liệu tham khảo

Các nguồn dưới là tài liệu chính thức hoặc bài viết kỹ thuật gốc đã được đối chiếu ngày 17-12-2026. Mô hình nhà kính, reducer, dữ kiện bài tập và các giới hạn là thiết kế minh họa của bài, không phải mã được trích từ engine.

1. [Unity Netcode for GameObjects: NetworkVariables, bộ tài liệu hiển thị 2.4.2](https://mp-docs.dl.it.unity3d.com/netcode/current/basics/networkvariable/index.html): đối chiếu trạng thái hiện tại và người vào muộn. Trang có thông báo ngừng cập nhật; theo tài liệu gói của dự án khi dùng API.
2. [Unity: RPC vs NetworkVariable, bộ tài liệu hiển thị 2.4.2](https://mp-docs.dl.it.unity3d.com/netcode/current/learn/rpcvnetvar/): đọc để phân biệt thông báo thời điểm, giá trị tồn tại và các giá trị trung gian có thể được gom.
3. [Godot 4.5: MultiplayerSynchronizer](https://docs.godotengine.org/en/4.5/classes/class_multiplayersynchronizer.html): đọc phạm vi authority, thuộc tính được cấu hình và giới hạn kiểu dữ liệu.
4. [Godot 4.5: High-level multiplayer](https://docs.godotengine.org/en/4.5/tutorials/networking/high_level_multiplayer.html): đọc phạm vi RPC, chế độ truyền và kênh; không dùng chúng thay hợp đồng miền.
5. [Epic Games: Replicated Object Execution Order](https://dev.epicgames.com/documentation/en-us/unreal-engine/replicated-object-execution-order-in-unreal-engine): đọc kỹ phạm vi bảo đảm thứ tự, nhất là giữa nhiều biến và nhiều actor.
6. [Glenn Fiedler: State Synchronization](https://gafferongames.com/post/state_synchronization/): bài viết gốc giúp nhận diện một kỹ thuật cụ thể khác với hợp đồng sự kiện và nền thuần trong ví dụ này.
