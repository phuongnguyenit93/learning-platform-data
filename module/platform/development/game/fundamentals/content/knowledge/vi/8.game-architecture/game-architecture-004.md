# Thiết kế máy trạng thái cho màn hình, phiên chơi và nhân vật

> **Trọng tâm bài học:** tách màn hình, phiên chơi và nhân vật theo quyền quyết định, rồi nối chúng bằng chuyển đổi và bất biến rõ ràng. **Nguyên tắc cốt lõi:** chỉ công bố một trạng thái mới khi toàn bộ tổ hợp đã hợp lệ; pause, chơi lại và callback đến muộn không được làm các phạm vi tự diễn giải lại kết quả của nhau.

Máy trạng thái giúp trả lời hai câu hỏi khác nhau: **hệ thống đang ở đâu** và **sự kiện nào được phép làm nó thay đổi**. Trong game, khó khăn thường không nằm ở việc viết `switch`, mà ở việc chọn đúng phạm vi của từng máy: màn hình đang hiển thị, vòng đời một phiên chơi và khả năng hành động của một nhân vật không phải cùng một đại lượng.

Bài này dùng một nguyên mẫu giao bưu kiện nhỏ để thiết kế ba phạm vi ấy. Quy tắc, thời lượng và số liệu đều là giả định phục vụ học tập. Phần mã JavaScript chạy bằng Node.js, không cần engine hay thư viện ngoài. Nó minh họa lõi điều phối và kiểm thử trạng thái, chưa phải hệ thống chuyển scene, vật lý hoặc giao diện đã tích hợp trong một engine.

## Mục tiêu học tập

- Tách trạng thái màn hình, phiên chơi và nhân vật theo quyền quyết định của từng phạm vi.
- Viết một chuyển trạng thái bằng nguồn, sự kiện, điều kiện gác, dữ liệu cập nhật và kết quả xác nhận.
- Phân biệt các trạng thái loại trừ nhau với những chiều trạng thái được phép tồn tại đồng thời.
- Thiết kế pause, tải bất đồng bộ, kết thúc và chơi lại mà không làm callback cũ sửa phiên mới.
- Kiểm tra tổ hợp trạng thái và dấu vết sự kiện thay vì chỉ kiểm tra từng nhánh `if` riêng lẻ.

## 1. Ba phạm vi cần có ba câu hỏi riêng

### Màn hình quyết định cách tương tác với ứng dụng

Ví dụ, màn hình có thể là `home`, `loading`, `play` hoặc `result`. Nó quyết định vùng giao diện nào xuất hiện và nhóm hành động nào được trình bày. Từ màn hình tải, người dùng có thể hủy; từ màn hình kết quả, họ có thể chơi lại hoặc về trang đầu.

Tên màn hình không đủ để kết luận mô phỏng có đang chạy hay không. Một game có thể giữ nguyên màn chơi phía sau bảng pause. Ngược lại, một màn hình loading có thể xuất hiện trong lúc máy chủ vẫn duy trì trận nhiều người. Cần viết rõ chính sách của sản phẩm, không suy ra từ việc một panel đang ẩn hay hiện.

### Phiên chơi quyết định tiến độ và kết quả của một lượt

Phiên có thể đang tải, đang chạy, tạm dừng, thắng hoặc thua. Nó sở hữu thời gian mô phỏng, tiến độ mục tiêu và quyền chốt kết quả. Kết thúc phiên không đồng nghĩa đối tượng nhân vật lập tức bị hủy; màn kết quả có thể vẫn cần chụp hoặc vẽ trạng thái cuối.

Một kết quả đã chốt không nên bị callback âm thanh hoặc animation đến muộn thay đổi lần nữa. Nếu phát sinh thao tác chơi lại, đó là **phiên mới**, kể cả khi dùng lại cùng scene và cùng đối tượng hiển thị.

### Nhân vật quyết định hành động cục bộ nào hợp lệ

Nhân vật có thể đang đứng, di chuyển, choáng hoặc đã hoàn tất vai trò trong lượt chơi. Máy này trả lời: có nhận lệnh di chuyển lúc này không, còn bao nhiêu nhịp choáng, thao tác nào bị hủy khi chuyển trạng thái?

Không nên đưa mọi trạng thái ứng dụng vào enum của nhân vật. `MainMenu`, `Loading`, `Paused`, `Walking`, `Won` trong một danh sách dễ khiến một lớp ôm cả giao diện, tải tài nguyên và luật di chuyển. Khi có thêm nhân vật thứ hai, mỗi nhân vật không thể tự sở hữu một kết quả phiên độc lập nếu luật yêu cầu một kết quả chung.

| Phạm vi | Dữ kiện tiêu biểu | Quyết định thuộc phạm vi | Không nên tự quyết định |
| --- | --- | --- | --- |
| Màn hình | Trang chính, tải, chơi, kết quả | Panel và nguồn đầu vào nào được dùng | Điểm số đã được cấp hay chưa |
| Phiên | Mã lượt, chạy/pause, số tick, kết quả | Mô phỏng có tiến lên, phiên đã kết thúc chưa | Tự suy cách phát âm thanh cụ thể |
| Nhân vật | Đứng/đi/choáng, đích đang đi | Lệnh di chuyển có hợp lệ, chuyển động đã hoàn tất chưa | Tự chuyển ứng dụng về menu |

Việc tách phạm vi không có nghĩa chúng không liên hệ. Một bộ điều phối có thể thực hiện một chuyển đổi liên quan cả ba, chẳng hạn chốt thắng thì đổi phiên sang `won`, màn hình sang `result` và nhân vật sang `finished`. Điều quan trọng là thay đổi ấy có một đường đi có thẩm quyền và được quan sát sau khi hoàn tất, không phải ba callback tự sửa từng phần.

## 2. Chuyển trạng thái là một hợp đồng, không chỉ một phép gán

Một dòng `state = "moving"` chưa cho biết tại sao chuyển được, dữ liệu đi kèm là gì và ai cần được thông báo. Với mỗi chuyển đổi, hãy xác định:

1. **Nguồn:** đang ở trạng thái nào hoặc tập trạng thái nào?
2. **Sự kiện/lệnh:** điều gì đề nghị thay đổi?
3. **Guard:** điều kiện nào phải đúng trước khi cập nhật?
4. **Cập nhật:** dữ liệu nào đổi cùng lúc?
5. **Kết quả:** phát sự kiện xác nhận nào sau khi cập nhật?
6. **Đường từ chối:** giữ nguyên gì và trả lý do nào?

Ví dụ `MOVE(+1)` khi nhân vật `idle`:

- Nguồn hợp lệ: màn `play`, phiên `running`, nhân vật `idle`.
- Guard: lệnh thuộc đúng phiên, hướng là `-1` hoặc `1`, ô đích nằm trong đường.
- Cập nhật: nhân vật sang `moving`, ghi `target`; vị trí hiện tại chưa đổi.
- Kết quả: `MoveStarted` chứa nguồn và đích đã được chấp nhận.
- Từ chối: không trừ thời gian, không sửa vị trí, không phát sự kiện giả như `Arrived`.

Một thao tác nút là **yêu cầu**, không phải bằng chứng chuyển đổi. Nút “Tiếp tục” gửi `RESUME`; chỉ sau khi guard chấp nhận, giao diện mới bỏ bảng pause từ snapshot mới. Nếu dùng cùng một handler để vừa ẩn panel vừa phát lệnh, lệnh bị từ chối có thể để giao diện và luật bất đồng.

### Entry và exit cần có vòng đời rõ ràng

Một số hệ thống dùng `enter`, `update`, `exit` cho mỗi trạng thái. Đây là cách tổ chức hữu ích nhưng không xóa nhu cầu thiết kế hợp đồng:

- Entry chạy một lần khi thực sự vào trạng thái, không chạy lại ở mọi frame.
- Exit hủy quyền tiếp tục của công việc thuộc trạng thái cũ, như subscription hoặc yêu cầu hoạt ảnh.
- Không giả định việc yêu cầu hủy sẽ ngăn mọi completion đã được xếp hàng.
- Nếu entry có thể thất bại, cần có trạng thái hoặc đường lỗi rõ; không đặt tên trạng thái là `ready` trước khi dữ liệu cần thiết đã sẵn sàng.

Trong ví dụ bên dưới, lõi thuần không gọi audio, loader hoặc scene manager trực tiếp. Nó trả danh sách sự kiện. Adapter bên ngoài xử lý tác dụng phụ; khi có kết quả, adapter gửi một lệnh mới kèm mã phiên. Cách này tránh việc renderer gọi lồng vào giữa một phép chuyển đang cập nhật dở dữ liệu.

## 3. Loại trừ, song song và phân cấp

### Một chiều loại trừ nhau nên có một giá trị

Các cờ `isWalking`, `isStunned`, `isFinished` cho phép tạo ra tổ hợp mà luật không định nghĩa. Nếu nhân vật không được vừa đi vừa choáng, một trường `character` với các giá trị `idle | moving | stunned | finished` diễn tả ràng buộc rõ hơn.

Dữ kiện như `hasParcel` lại không nhất thiết là trạng thái loại trừ cùng chiều với đi/đứng. Một người mang bưu kiện vẫn có thể di chuyển hoặc choáng. Đưa `WalkingWithParcel`, `StunnedWithParcel`, `IdleWithoutParcel` vào cùng enum sẽ nhân số trạng thái và lặp lại hành vi.

Giải pháp là tách dữ kiện và bảo vệ bằng bất biến. Không phải mọi boolean đều sai; vấn đề là dùng boolean cho các lựa chọn vốn phải loại trừ hoặc để chúng không có nguồn sở hữu rõ ràng.

### Các máy tách rời vẫn cần bất biến liên máy

Nếu có 4 màn hình, 6 pha phiên và 5 pha nhân vật thì tích lý thuyết có 120 tổ hợp. Không cần tạo 120 lớp, nhưng phải nói tổ hợp nào hợp lệ. Ví dụ của bài chỉ cho phép các nhóm sau:

| Màn hình | Phiên | Nhân vật | Overlay |
| --- | --- | --- | --- |
| `home` | `none` | `none` | `none` |
| `loading` | `loading` | `none` | `none` |
| `play` | `running` | `idle`, `moving`, `stunned` | `none` |
| `play` | `paused` | Giữ nguyên một trong ba trạng thái hoạt động | `pause` |
| `result` | `won` hoặc `lost` | `finished` | `none` |

Không được để `result + running`, `home + moving` hay `paused + finished` xuất hiện, dù chỉ trong một callback mà hệ thống khác có thể quan sát.

### Phân cấp giải quyết lặp lại, không phải giấy phép tạo máy khổng lồ

Khi nhiều trạng thái con cùng phản ứng với `PAUSE`, có thể coi `idle`, `moving`, `stunned` nằm trong vùng hoạt động của một phiên. Guard `session === "running"` là một cách biểu diễn đơn giản cho điều kiện chung ấy.

Một statechart đầy đủ có thể dùng trạng thái cha, vùng song song và lịch sử. Lịch sử nông nhớ trạng thái con trực tiếp; lịch sử sâu có thể nhớ cấu hình lồng bên dưới theo ngữ nghĩa của công cụ. Tuy nhiên, quay lại trạng thái cũ chưa đủ nếu còn dữ liệu như đích đi hoặc bộ đếm choáng. Phải bảo toàn hoặc khôi phục cả dữ kiện cần thiết theo hợp đồng.

Không nên tự gọi một đoạn `switch` là triển khai SCXML chỉ vì có trạng thái lồng. SCXML còn quy định việc chọn và xử lý chuyển, hàng đợi, sự kiện nội bộ và các ngữ nghĩa khác. Mã bài này là một máy đơn giản tự thiết kế, không phải bộ thực thi tiêu chuẩn đó.

### Stack giao diện và FSM không thay thế nhau

Stack có thể phù hợp khi mở cài đặt từ pause rồi quay lại đúng panel trước. Nhưng `push/pop` chỉ nói thứ tự hiển thị. Nó chưa định nghĩa liệu phiên có chạy, nhân vật có được nhận lệnh hay một trận trực tuyến có thể tạm dừng. Hãy tách stack điều hướng khỏi quyền mô phỏng, rồi quy định đường phối hợp giữa chúng.

## 4. Pause, tải và kết thúc cần chính sách cụ thể

### Pause bảo toàn trạng thái, không giả lập một lần vào lại

Trong game một người của bài, pause có nghĩa:

- Không tiêu thụ tick mô phỏng.
- Không hoàn tất bước di chuyển hoặc giảm bộ đếm choáng.
- Bảng pause vẫn nhận thao tác tiếp tục hoặc rời phiên.
- Sau resume, tiếp tục từ đích đi và bộ đếm đã giữ, không gọi lại `START`.

Nếu chọn xóa một bước nhảy đang được giữ hoặc làm rỗng input buffer khi pause, đó là một quyết định khác cũng có thể hợp lý. Cần ghi rõ và kiểm thử. Không mặc định mọi loại đồng hồ đều dừng: âm nhạc menu, animation UI và thời hạn máy chủ có thể dùng đồng hồ riêng.

Trong Godot, process mode quyết định node nào tiếp tục xử lý khi cây bị pause; các signal vẫn có thể gọi hàm kết nối. Vì vậy “node không nhận process tick” không phải hàng rào thay thế cho guard của một callback hoặc kết quả bất đồng bộ. Với game trực tuyến, thường pause menu chỉ ngắt điều khiển cục bộ; bài này không áp chính sách dừng toàn phiên cho trường hợp đó.

### Callback tải phải mang danh tính phiên

Giả sử tải lượt 1, hủy, rồi bắt đầu lượt 2. Completion của lượt 1 có thể về sau khi lượt 2 đang loading. Kiểm tra `screen === "loading"` thôi sẽ chấp nhận nhầm. Mã dưới đây cần đồng thời:

- `runId` của completion trùng phiên hiện tại;
- phiên hiện tại vẫn ở `loading`;
- loại completion hợp lệ với trạng thái nguồn.

Mã phiên tăng đơn điệu trong một lần chạy ứng dụng; việc khởi động lại toàn bộ tiến trình không đòi nó giữ nguyên. Nếu callback có thể đến từ nguồn bên ngoài sống lâu hơn tiến trình, phải dùng danh tính đủ phù hợp với ranh giới đó. Trong ứng dụng thật, một phiên còn có thể cần mã yêu cầu tải riêng nếu cho phép nhiều lần tải cùng phiên; ví dụ nhỏ chỉ có một yêu cầu tải cho mỗi `runId`.

### Chốt kết quả và chuyển màn là một quyết định liên máy

Ở lượt cuối, nếu một tick vừa giao được bưu kiện vừa làm bộ đếm về 0, thứ tự nào thắng? Bài chọn kiểm tra giao thành công trước kiểm tra hết giờ sau khi tick đã được áp dụng. Quy tắc này phải có trong đặc tả, không để thứ tự animation kết thúc hoặc âm thanh quyết định.

Khi chốt thắng/thua, lõi đồng thời đưa nhân vật sang `finished`, xóa đích đi và thời gian choáng, đổi màn hình sang `result`. Những sự kiện phát ra phản ánh kết quả đã chốt. Adapter nhận hai thông báo kết thúc giống nhau cũng không được dùng chúng để cấp thưởng hai lần; quyền cấp thưởng thuộc một hợp đồng khác có khóa và dấu vết của riêng nó.

## 5. Ví dụ hoàn chỉnh: ba máy cho “Bưu kiện qua trạm”

### 5.1. Luật và phạm vi

Một đường có bốn ô `0, 1, 2, 3`. Người chơi bắt đầu ở ô 0, nhặt bưu kiện khi tới ô 1, giao tại ô 3. Một phiên có 6 tick. Hướng đi chỉ nhận `-1` hoặc `1`; bước di chuyển bắt đầu bằng lệnh `MOVE`, hoàn tất ở `TICK` kế tiếp. Mỗi tick khi đang chạy tiêu thụ một đơn vị thời gian, kể cả đứng yên hoặc choáng.

Lệnh `STUMBLE` là tình huống giả lập vấp ngã để thử gián đoạn: nó hủy bước đi đang chờ và làm nhân vật choáng 2 tick. Vị trí chưa hoàn tất không bị cập nhật nửa chừng. Pause giữ nguyên trạng thái nhân vật và không tiêu thụ tick. Giao được bưu kiện ở tick cuối vẫn thắng. Sau kết thúc, mọi tick/di chuyển của phiên ấy bị từ chối.

Các mã tải là giả lập do chương trình kiểm thử gửi. Không có I/O mạng, tải scene thực, renderer hoặc vật lý thời gian thực. Tick là đơn vị rời rạc của luật; không được hiểu lệnh `TICK` tương đương một frame bất kỳ.

```mermaid
flowchart TD
    A["Home: chưa có phiên"] -->|"START: runId mới"| B["Loading: nhân vật chưa hoạt động"]
    B -->|"LOAD_OK đúng runId"| C["Play / running / idle"]
    B -->|"CANCEL_LOAD hoặc LOAD_FAIL"| A
    C -->|"MOVE hợp lệ"| D["Play / running / moving"]
    D -->|"TICK: chưa kết thúc"| C
    C -->|"STUMBLE"| E["Play / running / stunned"]
    D -->|"STUMBLE: hủy đích đi"| E
    E -->|"TICK: hết choáng, còn giờ"| C
    E -->|"TICK: còn choáng, còn giờ"| E
    C -->|"TICK: đứng yên, còn giờ"| C
    C -->|"PAUSE"| P["Play / paused: giữ dữ kiện nhân vật"]
    D -->|"PAUSE"| P
    E -->|"PAUSE"| P
    P -->|"RESUME"| R["Trở lại trạng thái nhân vật đã giữ"]
    R --> C
    R --> D
    R --> E
    D -->|"TICK: giao thành công"| W["Result / won / finished"]
    C -->|"TICK: hết giờ"| L["Result / lost / finished"]
    E -->|"TICK: hết giờ"| L
    D -->|"TICK: chưa giao được, hết giờ"| L
    W -->|"START"| B
    L -->|"START"| B
```

Nút “trở lại” trong sơ đồ mô tả ba khả năng dựa trên dữ kiện đã giữ, không phải chọn ngẫu nhiên hay tự động đi qua `idle`. Mã không thực hiện một chuỗi trung gian `paused → idle → moving`; nó chỉ đổi pha phiên và overlay.

### 5.2. Bảng chuyển cốt lõi

| Lệnh | Nguồn và guard chính | Cập nhật thành công |
| --- | --- | --- |
| `START` | Màn `home` hoặc `result` | Mã phiên tăng; vào loading; tạo dữ liệu lượt mới |
| `LOAD_OK` | Đúng mã, vẫn loading | Màn play, phiên running, nhân vật idle |
| `LOAD_FAIL` / `CANCEL_LOAD` | Đúng mã, vẫn loading | Về home, dữ liệu hoạt động được xóa |
| `PAUSE` | Đúng mã, running | Chỉ phiên/overlay đổi; nhân vật giữ nguyên |
| `RESUME` | Đúng mã, paused | Trở lại running, bỏ overlay |
| `MOVE` | Đúng mã, running, idle, đích hợp lệ | Ghi đích, nhân vật moving |
| `STUMBLE` | Đúng mã, running, idle hoặc moving | Hủy đích; stunned với bộ đếm 2 |
| `TICK` | Đúng mã, running | Áp dụng chuyển động/choáng; trừ 1 tick; xét thắng rồi thua |
| `QUIT` | Đúng mã, đang play hoặc result | Về home; không tạo phiên mới |

Không có lệnh `SET_CHARACTER_STATE` hoặc `SET_SCREEN` công khai. Nếu tầng UI được gửi một chuỗi bất kỳ để ép trạng thái, mọi guard dễ bị đi vòng. Công cụ debug có thể có đường riêng, nhưng cần làm rõ dữ liệu nó đặt và không dùng đường đó như API gameplay bình thường.

### 5.3. Mã JavaScript tự chứa

Lưu toàn bộ khối dưới thành `state-lab.mjs`, dùng bản Node.js có hỗ trợ ES module và `node:assert/strict`, rồi chạy `node state-lab.mjs`. Chương trình chỉ dùng bộ nhớ và in dấu vết; không ghi tệp hoặc gọi mạng.

```javascript
import assert from "node:assert/strict";

const ACTIVE = new Set(["idle", "moving", "stunned"]);
const TYPES = new Set([
  "START", "LOAD_OK", "LOAD_FAIL", "CANCEL_LOAD", "PAUSE",
  "RESUME", "MOVE", "STUMBLE", "TICK", "QUIT"
]);

function initial(runId = 0) {
  return {
    runId, screen: "home", session: "none", overlay: "none",
    character: "none", position: 0, target: null,
    stunLeft: 0, ticksLeft: 0, hasParcel: false, delivered: false
  };
}

function verify(s) {
  assert(Number.isSafeInteger(s.runId) && s.runId >= 0);
  assert(Number.isInteger(s.position) && s.position >= 0 && s.position <= 3);
  assert(Number.isInteger(s.ticksLeft) && s.ticksLeft >= 0 && s.ticksLeft <= 6);
  assert(Number.isInteger(s.stunLeft) && s.stunLeft >= 0 && s.stunLeft <= 2);
  assert.equal(typeof s.hasParcel, "boolean");
  assert.equal(typeof s.delivered, "boolean");

  if (s.screen === "home") {
    assert.equal(s.session, "none");
    assert.equal(s.character, "none");
    assert.equal(s.overlay, "none");
    assert.equal(s.position, 0);
    assert.equal(s.ticksLeft, 0);
    assert.equal(s.hasParcel, false);
  } else if (s.screen === "loading") {
    assert(s.runId > 0);
    assert.equal(s.session, "loading");
    assert.equal(s.character, "none");
    assert.equal(s.overlay, "none");
    assert.equal(s.position, 0);
    assert.equal(s.ticksLeft, 6);
    assert.equal(s.hasParcel, false);
  } else if (s.screen === "play") {
    assert(s.runId > 0);
    assert(["running", "paused"].includes(s.session));
    assert(ACTIVE.has(s.character));
    assert(s.ticksLeft > 0);
    assert.equal(s.overlay, s.session === "paused" ? "pause" : "none");
  } else {
    assert.equal(s.screen, "result");
    assert(s.runId > 0);
    assert(["won", "lost"].includes(s.session));
    assert.equal(s.character, "finished");
    assert.equal(s.overlay, "none");
    if (s.session === "lost") assert.equal(s.ticksLeft, 0);
    if (s.session === "won") {
      assert.equal(s.position, 3);
      assert.equal(s.hasParcel, true);
    }
  }

  if (s.character === "moving") {
    assert(Number.isInteger(s.target));
    assert(s.target >= 0 && s.target <= 3);
    assert.equal(Math.abs(s.target - s.position), 1);
  } else {
    assert.equal(s.target, null);
  }
  if (s.character === "stunned") assert(s.stunLeft > 0);
  else assert.equal(s.stunLeft, 0);
  assert.equal(s.delivered, s.session === "won");
  return s;
}

function reduce(s, command) {
  verify(s);
  const reject = reason => ({ ok: false, reason, state: s, events: [] });
  if (!command || typeof command !== "object" || Array.isArray(command)) {
    return reject("invalid_command");
  }
  if (!TYPES.has(command.type)) return reject("unknown_command");

  const type = command.type;
  if (type !== "START" && command.runId !== s.runId) {
    return reject("stale_run");
  }
  let n = { ...s };
  const events = [];
  const emit = (name, fields = {}) => events.push({ type: name, runId: n.runId, ...fields });
  const finish = outcome => {
    n.screen = "result";
    n.session = outcome;
    n.overlay = "none";
    n.character = "finished";
    n.target = null;
    n.stunLeft = 0;
    n.delivered = outcome === "won";
    emit("SessionEnded", { outcome });
  };

  if (type === "START") {
    if (!["home", "result"].includes(s.screen)) return reject("cannot_start");
    if (s.runId === Number.MAX_SAFE_INTEGER) return reject("run_id_exhausted");
    n = { ...initial(s.runId + 1), screen: "loading", session: "loading", ticksLeft: 6 };
    emit("LoadRequested");
  } else if (["LOAD_OK", "LOAD_FAIL", "CANCEL_LOAD"].includes(type)) {
    if (s.session !== "loading") return reject("not_loading");
    if (type === "LOAD_OK") {
      n.screen = "play";
      n.session = "running";
      n.character = "idle";
      emit("SessionStarted");
    } else {
      n = initial(s.runId);
      emit(type === "LOAD_FAIL" ? "LoadFailed" : "LoadCancelled");
    }
  } else if (type === "QUIT") {
    if (!["play", "result"].includes(s.screen)) return reject("cannot_quit");
    n = initial(s.runId);
    emit("SessionLeft");
  } else if (type === "RESUME") {
    if (s.session !== "paused") return reject("not_paused");
    n.session = "running";
    n.overlay = "none";
    emit("SessionResumed");
  } else {
    if (s.session !== "running") return reject("session_not_running");
    if (type === "PAUSE") {
      n.session = "paused";
      n.overlay = "pause";
      emit("SessionPaused");
    } else if (type === "MOVE") {
      if (s.character !== "idle") return reject("character_busy");
      if (command.direction !== -1 && command.direction !== 1) {
        return reject("invalid_direction");
      }
      const target = s.position + command.direction;
      if (target < 0 || target > 3) return reject("outside_path");
      n.character = "moving";
      n.target = target;
      emit("MoveStarted", { from: s.position, to: target });
    } else if (type === "STUMBLE") {
      if (!["idle", "moving"].includes(s.character)) return reject("already_stunned");
      n.character = "stunned";
      n.target = null;
      n.stunLeft = 2;
      emit("CharacterStunned");
    } else if (type === "TICK") {
      n.ticksLeft -= 1;
      if (s.character === "moving") {
        n.position = s.target;
        n.target = null;
        n.character = "idle";
        emit("Arrived", { position: n.position });
        if (n.position === 1 && !n.hasParcel) {
          n.hasParcel = true;
          emit("ParcelPicked");
        }
      } else if (s.character === "stunned") {
        n.stunLeft -= 1;
        if (n.stunLeft === 0) {
          n.character = "idle";
          emit("CharacterRecovered");
        }
      }
      // Cùng một tick: giao thành công ưu tiên hơn hết giờ.
      if (n.position === 3 && n.hasParcel) finish("won");
      else if (n.ticksLeft === 0) finish("lost");
    }
  }
  verify(n);
  return { ok: true, reason: null, state: n, events };
}

let state = initial();
const trace = [];
function send(type, fields = {}) {
  const before = JSON.stringify(state);
  const result = reduce(state, { type, runId: state.runId, ...fields });
  assert.equal(JSON.stringify(state), before, "reducer không sửa đầu vào");
  if (result.ok) state = result.state;
  else {
    assert.equal(result.state, state);
    assert.deepEqual(result.events, []);
  }
  trace.push(`${type}: ${state.screen}/${state.session}/${state.character}` +
    ` p=${state.position} time=${state.ticksLeft} ${result.ok ? "OK" : result.reason}`);
  return result;
}

send("START");
const firstRun = state.runId;
assert.equal(send("LOAD_OK").ok, true);
assert.equal(send("MOVE", { direction: -1 }).reason, "outside_path");
send("MOVE", { direction: 1 });
send("PAUSE");
const paused = { ...state };
assert.equal(send("TICK").reason, "session_not_running");
assert.deepEqual(state, paused);
send("RESUME");
send("TICK");
assert.equal(state.position, 1);
assert.equal(state.hasParcel, true);
send("MOVE", { direction: 1 });
send("TICK");
send("STUMBLE");
send("TICK");
assert.equal(state.stunLeft, 1);
send("PAUSE");
send("RESUME");
send("TICK");
assert.equal(state.character, "idle");
send("MOVE", { direction: 1 });
send("TICK");
assert.equal(state.session, "won");
assert.equal(state.ticksLeft, 1);
assert.equal(send("TICK").reason, "session_not_running");

send("START");
assert.equal(state.runId, firstRun + 1);
assert.equal(send("LOAD_OK", { runId: firstRun }).reason, "stale_run");
send("LOAD_OK");
for (let i = 0; i < 6; i += 1) send("TICK");
assert.equal(state.session, "lost");
send("QUIT");
assert.equal(state.screen, "home");

console.log(trace.join("\n"));
console.log("PASS: ba phạm vi, pause, callback cũ, thắng và hết giờ");
```

### 5.4. Đọc dấu vết theo thứ tự quyết định

Ở lần chạy đầu, chuỗi chính có kết quả:

| Mốc | Phiên / nhân vật | Vị trí | Tick còn | Giải thích |
| --- | --- | ---: | ---: | --- |
| Sau `LOAD_OK` | running / idle | 0 | 6 | Tải xong mới được nhận gameplay |
| `MOVE(1)`, `PAUSE` | paused / moving | 0 | 6 | Đích 1 đang được giữ, chưa đến nơi |
| Thử `TICK` khi pause | paused / moving | 0 | 6 | Bị từ chối, dữ liệu giữ nguyên |
| Resume rồi tick | running / idle | 1 | 5 | Hoàn tất bước và nhặt bưu kiện |
| Đi/tick tới ô 2 | running / idle | 2 | 4 | Một tick nữa đã trôi qua |
| Vấp rồi một tick | running / stunned | 2 | 3 | Còn một tick choáng |
| Pause/resume rồi tick | running / idle | 2 | 2 | Pause không làm mất hoặc khởi động lại choáng |
| Đi/tick tới ô 3 | won / finished | 3 | 1 | Màn result chỉ xuất hiện sau kết quả luật |

Lần chạy thứ hai dùng mã phiên mới. Completion của lượt trước bị loại dù ứng dụng đang loading. Sau sáu tick đứng yên, bộ đếm về 0 và phiên thua; đó là đúng luật ví dụ, không phải lỗi nhân vật không di chuyển.

### 5.5. Vì sao chọn thiết kế này?

- **Giữ dữ liệu phẳng trong lõi nhỏ:** việc sao chép nông đủ vì mọi trường đều là giá trị nguyên thủy. Nếu thêm inventory dạng object hoặc danh sách thực thể, `{ ...s }` không tự sao chép sâu; cần thiết kế ownership và cách cập nhật phù hợp.
- **Ba trường trạng thái, không ba máy tự phát lệnh vòng tròn:** mỗi lệnh đi qua một reducer có thẩm quyền. Màn hình, phiên và nhân vật vẫn có ranh giới khái niệm; bộ điều phối bảo đảm tổ hợp cuối hợp lệ. Game lớn có thể tách reducer con rồi kiểm tra kết quả tổng hợp trước commit.
- **Guard trước khi trừ hoặc đổi:** bước ra ngoài đường không mất tick; đây là chính sách đã chọn. Một game muốn “đập vào tường vẫn mất lượt” phải đổi đặc tả và kiểm thử, không chỉ sửa mã để làm ví dụ trông mượt hơn.
- **Pause không chuyển nhân vật sang trạng thái giả:** `moving` hoặc `stunned` được giữ cùng dữ kiện. Vì vậy resume không cần suy từ animation đang phát hay nhớ một enum thiếu bộ đếm.
- **Kết quả là dữ liệu, trình bày là phản ứng:** `SessionEnded` chỉ được tạo sau khi trạng thái đã thành `won` hoặc `lost`. Listener không có quyền tạo lại kết quả từ việc âm thanh phát xong.

Trường hợp vấp khi đang `moving` cho thấy một biên quan trọng: `target` bị xóa, còn `position` vẫn là ô trước. Không tồn tại “đã tới ô 1 nhưng chưa nhặt vì bị pause” trong hợp đồng này. Nếu game muốn nội suy vị trí hiển thị giữa hai ô, vị trí trình bày ấy không được tự ghi ngược vào vị trí logic.

## 6. Mở rộng mà không làm mất ranh giới

### Hàng đợi và tính nguyên khối

Trong một vòng cập nhật, thu thập lệnh rồi xử lý từng lệnh theo thứ tự đã chọn. Một lệnh phải hoàn tất cập nhật và kiểm tra bất biến trước khi renderer hoặc subscriber nhìn thấy snapshot mới. Không gọi callback tùy ý trong khi đang đặt `session = "won"` nhưng chưa đổi `screen`.

Mã lõi không phát trực tiếp nên không có reentrancy từ listener. Adapter vẫn cần quyết định nếu subscriber gửi lệnh mới: xếp vào lượt sau hoặc đưa qua hàng đợi đang quản lý, không sửa trực tiếp object cũ. Nếu chính sách là một lệnh mỗi tick, hãy giới hạn ở bộ điều phối và viết ca thử; reducer của bài không tự áp giới hạn đó.

`runId` loại bỏ lệnh của phiên cũ, không tự làm mọi lệnh cùng phiên trở nên idempotent. Hai lệnh `TICK` hợp lệ liên tiếp vẫn tiến hai tick. Mẫu giả định scheduler chỉ phát một lần cho mỗi nhịp; nếu tick hoặc lệnh đến từ hàng đợi có thể phát lại, cần thêm số thứ tự/mã lệnh và chính sách loại trùng phù hợp, thay vì chỉ kiểm tra mã phiên.

### Thêm một lớp hành vi nhân vật

Một nhân vật có thể vừa `grounded/airborne` vừa `armed/unarmed` hoặc `carrying/not-carrying`. Chỉ dùng một FSM cho mọi tổ hợp khi số lượng và chuyển đổi vẫn dễ kiểm soát. Nếu tách thành hai vùng, cần định nghĩa các guard liên vùng: có được đổi trang bị trong lúc rơi không, việc choáng có vô hiệu hóa cả hai không?

State pattern bằng các lớp riêng phù hợp khi mỗi trạng thái có nhiều hành vi và dữ kiện cục bộ. Enum và bảng chuyển phù hợp với máy nhỏ, dễ xem toàn bộ. Không cần một class `IdleState` chỉ để trả một chuỗi nếu điều đó làm hợp đồng khó đọc hơn. Ngược lại, một `switch` hàng nghìn dòng cũng không trở nên đơn giản chỉ vì chưa dùng class.

### Chuyển scene và tải thật

Trong engine, yêu cầu rời scene không nhất thiết đồng nghĩa mọi đối tượng đã được hủy ở đúng dòng lệnh tiếp theo. Gắn quyền xử lý vào vòng đời logic trước, rồi xử lý cơ chế scene theo API của phiên bản engine đang dùng.

Một đường tải an toàn thường có các bước: tạo yêu cầu có mã → hiển thị loading → nhận completion → kiểm tra mã và trạng thái → nhận quyền sở hữu tài nguyên → chuyển sang ready. Nếu completion lỗi thời đã kèm tài nguyên được cấp, adapter phải giải phóng hoặc trả tài nguyên theo hợp đồng loader, không chỉ `return` rồi làm rò tài nguyên. Ví dụ trong bài chỉ truyền tín hiệu thành công nên chưa có đối tượng tài nguyên cần trả.

### Lưu và khôi phục

Snapshot logic cần dữ kiện đủ để tiếp tục: mã lược đồ, pha phiên, trạng thái nhân vật, vị trí, đích, bộ đếm và mục tiêu. Không nên lưu function, kết nối signal hoặc đối tượng scene vào JSON rồi mong nó tự hoạt động khi nạp lại.

Khi nạp snapshot, kiểm tra lược đồ và bất biến trước khi dựng tác dụng phụ. Nếu không cho phép lưu lúc loading hoặc moving, hãy nêu rõ điều kiện đó trong giao diện. Nếu cho phép, phải có chính sách tái lập yêu cầu bên ngoài và vị trí đang chuyển tiếp. Việc serialize thành công không tự chứng minh snapshot dùng lại được.

## Lỗi thường gặp và cách sửa

| Cách làm | Vì sao gây vấn đề | Cách sửa theo hợp đồng |
| --- | --- | --- |
| Một cờ `paused` trên UI, một cờ khác trên nhân vật | Panel có thể đóng trong khi mô phỏng vẫn ngừng hoặc ngược lại | Để pha phiên làm nguồn chuẩn; dựng panel từ snapshot |
| Reset nhân vật về idle lúc resume | Mất bước đi, bộ đếm choáng hoặc điều kiện combo đang giữ | Xác định dữ kiện cần bảo toàn; chỉ đổi quyền tiến thời gian |
| Completion tải chỉ kiểm tra “đang loading” | Callback phiên cũ có thể khớp màn loading của phiên mới | Kiểm tra cả danh tính yêu cầu/phiên và trạng thái nguồn |
| Animation chuyển sang result khi phát xong | Kết quả phụ thuộc tốc độ hoặc việc bỏ qua animation | Chốt kết quả trong luật; animation chỉ trình bày |
| Gọi entry mỗi frame | Tạo lại timer, listener hoặc phát âm thanh nhiều lần | Tách “vừa vào trạng thái” khỏi update liên tục |
| Tách FSM nhưng không kiểm tra tổ hợp | Mỗi máy hợp lệ riêng lẻ vẫn có thể tạo `home + running` | Viết bất biến liên máy và kiểm tra sau commit |
| Dùng trạng thái để thay mọi dữ kiện | Enum phình thành tích của trang bị, vị trí, animation và mục tiêu | Tách chiều độc lập, dữ liệu đi kèm và guard liên vùng |

## Bài thực hành

### Bài 1. Dấu vết pause trong lúc choáng

Dùng đúng chương trình mẫu, bắt đầu một phiên đã `LOAD_OK`. Gửi lần lượt:

`MOVE(1) → STUMBLE → PAUSE → TICK → RESUME → TICK → TICK`.

Vẽ bảng sau từng lệnh, gồm `session`, `character`, `position`, `target`, `stunLeft`, `ticksLeft`. Chỉ rõ lệnh nào bị từ chối và sự kiện nào không được phát. Không giả định `MOVE` đã đổi vị trí ngay khi nhận lệnh.

### Bài 2. Completion của ba lượt tải

Ban đầu ở home, `runId = 0`. Thực hiện:

1. `START` tạo lượt 1; hủy tải lượt 1.
2. `START` tạo lượt 2; `LOAD_FAIL` của lượt 1 đến.
3. Hủy lượt 2; bắt đầu lượt 3.
4. `LOAD_OK` của lượt 2 đến, sau đó `LOAD_OK` của lượt 3 đến hai lần.

Lập bảng trạng thái màn hình/phiên và lý do từ chối. Nêu vì sao kiểm tra đúng mã phiên vẫn chưa đủ để chấp nhận completion lần hai của lượt 3.

### Bài 3. Thắng ở tick cuối

Bắt đầu một phiên mới đã `LOAD_OK`. Gửi ba tick đứng yên, rồi ba cặp `MOVE(1) → TICK`. Cho biết vị trí, thời gian, có bưu kiện và pha phiên sau từng tick. Viết ít nhất ba assertion bảo vệ quy tắc cuối phiên: kết quả tick cuối, hành động đến sau kết thúc và chơi lại không giữ bưu kiện cũ.

### Bài 4. Cài đặt nằm trên pause nhưng không sở hữu thời gian

Một game một người dùng lõi của bài và có stack giao diện bên ngoài reducer. Bắt đầu từ snapshot hợp lệ: `runId = 21`, `screen = play`, `session = running`, `character = moving`, `position = 2`, `target = 3`, `ticksLeft = 2`, `hasParcel = true`, `stunLeft = 0`, `delivered = false`, `overlay = none`. Stack ban đầu rỗng.

Thiết kế quy trình sau: mở pause; mở cài đặt từ pause; đóng cài đặt bằng Escape; một tick mô phỏng đã nằm trong hàng chờ đến; người chơi chọn tiếp tục; tick hợp lệ tiếp theo đến. Trong nhánh độc lập, người chơi **rời phiên khi cài đặt còn mở**, rồi bắt đầu và tải xong phiên mới; sau đó hai lệnh `RESUME(21)` và `TICK(21)` từ phiên cũ đến.

Quy ước cho bài tập: stack chỉ chứa `pause` và `settings`; `overlay` trong lõi vẫn biểu thị quyền pause, không phải tên panel trên cùng. Mở/đóng cài đặt không gửi lệnh tới reducer. Rời phiên gọi `QUIT` đúng mã và xóa stack; bắt đầu lại dùng `START`. Đầu ra cần có: bảng stack và trạng thái sau từng bước của luồng chính; bảng kết quả nhánh rời phiên; một quy tắc ai có quyền gửi `RESUME`; ít nhất bốn ca hồi quy có điều kiện đạt rõ ràng. Không thêm `settings` vào enum nhân vật và không đổi mã mẫu chỉ để làm dấu vết đẹp hơn.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

**Bài 1:** Sau tải: running/idle, vị trí 0, target null, stun 0, còn 6. `MOVE(1)` sang moving, target 1 nhưng vẫn ở 0. `STUMBLE` sang stunned, target null, stun 2, còn 6. Pause chỉ đổi session và overlay. Tick khi pause bị từ chối nên không phát `Arrived`, `CharacterRecovered` hay trừ thời gian. Resume giữ stunned/2. Tick tiếp theo giảm còn stunned/1 và thời gian 5; tick cuối giảm về idle/0, thời gian 4. Vị trí vẫn 0 và chưa có bưu kiện vì bước di chuyển đã bị vấp hủy trước khi hoàn tất.

| Sau lệnh | Session | Character | Position | Target | Stun | Tick còn | Kết quả |
| --- | --- | --- | ---: | --- | ---: | ---: | --- |
| `MOVE(1)` | running | moving | 0 | 1 | 0 | 6 | `MoveStarted` |
| `STUMBLE` | running | stunned | 0 | null | 2 | 6 | `CharacterStunned` |
| `PAUSE` | paused | stunned | 0 | null | 2 | 6 | `SessionPaused` |
| `TICK` | paused | stunned | 0 | null | 2 | 6 | Từ chối, không sự kiện |
| `RESUME` | running | stunned | 0 | null | 2 | 6 | `SessionResumed` |
| `TICK` | running | stunned | 0 | null | 1 | 5 | Không sự kiện |
| `TICK` | running | idle | 0 | null | 0 | 4 | `CharacterRecovered` |

**Bài 2:** Sau hủy lượt 1 trở về home nhưng giữ bộ đếm mã 1. START tiếp tạo 2 và loading. LOAD_FAIL(1) bị `stale_run`, không đưa lượt 2 về home. Sau hủy 2 và START tiếp, mã là 3. LOAD_OK(2) cũng `stale_run`. LOAD_OK(3) đầu tiên hợp lệ, chuyển play/running/idle. Lần hai có mã đúng nhưng bị `not_loading`: completion không còn hợp lệ với trạng thái nguồn. Mã đúng bảo vệ danh tính; guard nguồn bảo vệ vòng đời và chống thực thi lại.

| Lệnh | RunId đang giữ | Screen / session sau lệnh | Kết quả |
| --- | ---: | --- | --- |
| `START` | 1 | loading / loading | Chấp nhận |
| `CANCEL_LOAD(1)` | 1 | home / none | Chấp nhận |
| `START` | 2 | loading / loading | Chấp nhận |
| `LOAD_FAIL(1)` | 2 | loading / loading | `stale_run` |
| `CANCEL_LOAD(2)` | 2 | home / none | Chấp nhận |
| `START` | 3 | loading / loading | Chấp nhận |
| `LOAD_OK(2)` | 3 | loading / loading | `stale_run` |
| `LOAD_OK(3)` lần đầu | 3 | play / running | Chấp nhận |
| `LOAD_OK(3)` lần hai | 3 | play / running | `not_loading` |

**Bài 3:** Ba tick đầu ở vị trí 0, còn lần lượt 5, 4, 3. Ba bước sau đến ô 1/còn 2/có bưu kiện; ô 2/còn 1/có bưu kiện; ô 3/còn 0/won/finished. Assertion cần xác nhận `session === "won"` và `ticksLeft === 0`, tick sau thắng trả `session_not_running` cùng trạng thái không đổi, START tạo runId mới và `hasParcel === false` trong loading. Quy tắc thắng được xét trước timeout sau cập nhật tick nên không bị đảo thành thua ở ô cuối.

Ví dụ kiểm tra độc lập, đặt sau định nghĩa `initial` và `reduce` của bài:

```javascript
let last = reduce(initial(), { type: "START" }).state;
last = reduce(last, { type: "LOAD_OK", runId: last.runId }).state;
for (let i = 0; i < 3; i += 1) {
  last = reduce(last, { type: "TICK", runId: last.runId }).state;
}
for (let i = 0; i < 3; i += 1) {
  last = reduce(last, { type: "MOVE", direction: 1, runId: last.runId }).state;
  last = reduce(last, { type: "TICK", runId: last.runId }).state;
}
assert.equal(last.session, "won");
assert.equal(last.ticksLeft, 0);
const late = reduce(last, { type: "TICK", runId: last.runId });
assert.equal(late.reason, "session_not_running");
assert.equal(late.state, last);
const replay = reduce(last, { type: "START" }).state;
assert.equal(replay.runId, last.runId + 1);
assert.equal(replay.hasParcel, false);
```

**Bài 4:** Chỉ hành động “tiếp tục phiên” của bộ điều phối pause được gửi `RESUME`, với guard rằng stack đang ở lớp pause thích hợp và phiên vẫn paused. Đóng một lớp con của giao diện không có quyền ấy. Stack điều hướng phải được xóa khi rời hoặc kết thúc phiên; `overlay` được dựng từ pha phiên và không thay đổi ý nghĩa thành “panel hiện trên cùng”.

| Bước luồng chính | Stack, từ đáy lên | Session / character | Vị trí / đích | Tick còn | Giải thích |
| --- | --- | --- | --- | ---: | --- |
| Ban đầu | rỗng | running / moving | 2 / 3 | 2 | Chưa hoàn tất bước đi |
| `PAUSE(21)` | `[pause]` | paused / moving | 2 / 3 | 2 | `overlay = pause` |
| Mở cài đặt | `[pause, settings]` | paused / moving | 2 / 3 | 2 | Không gửi lệnh lõi |
| Escape đóng cài đặt | `[pause]` | paused / moving | 2 / 3 | 2 | Không gửi `RESUME` |
| `TICK(21)` chờ sẵn | `[pause]` | paused / moving | 2 / 3 | 2 | `session_not_running`, không sự kiện |
| Chọn tiếp tục | rỗng | running / moving | 2 / 3 | 2 | `RESUME(21)`, bỏ overlay |
| `TICK(21)` kế tiếp | rỗng | won / finished | 3 / null | 1 | `Arrived`, rồi `SessionEnded(won)` |

Nhánh rời phiên lấy lại snapshot sau mở cài đặt, không nối sau luồng đã thắng. `QUIT(21)` về `home/none/none`, giữ bộ đếm mã 21, xóa target/bưu kiện và stack. `START` tạo 22, rồi `LOAD_OK(22)` sang `play/running/idle`, vị trí 0, còn 6 và chưa có bưu kiện. Cả `RESUME(21)` lẫn `TICK(21)` trả `stale_run`, không sửa snapshot phiên 22 và không phát sự kiện. Không thay mã của một lệnh cũ bằng mã hiện tại tại thời điểm nhận: cách đó sẽ biến lệnh lỗi thời thành lệnh mới.

| Mốc của nhánh độc lập | Stack | Mã / màn / phiên / nhân vật | Vị trí / target / tick | Kết quả |
| --- | --- | --- | --- | --- |
| Đang mở cài đặt | `[pause, settings]` | 21 / play / paused / moving | 2 / 3 / 2 | Snapshot gốc của nhánh |
| `QUIT(21)` | rỗng | 21 / home / none / none | 0 / null / 0 | `SessionLeft` |
| `START` | rỗng | 22 / loading / loading / none | 0 / null / 6 | `LoadRequested` |
| `LOAD_OK(22)` | rỗng | 22 / play / running / idle | 0 / null / 6 | `SessionStarted` |
| `RESUME(21)` | rỗng | 22 / play / running / idle | 0 / null / 6 | `stale_run`, không sự kiện |
| `TICK(21)` | rỗng | 22 / play / running / idle | 0 / null / 6 | `stale_run`, không sự kiện |

Bốn ca hồi quy tối thiểu: (1) đóng settings vẫn giữ `paused/moving`, target 3 và tick 2; (2) tick khi pause không phát `Arrived` hay `SessionEnded`; (3) resume rồi tick hoàn tất đúng bước đã giữ và thắng với 1 tick còn, không đi lại từ ô 0; (4) rời lúc settings mở, vào phiên 22 và nhận hai lệnh cũ vẫn giữ `running/idle`, vị trí 0 và tick 6. Thêm ca gửi `RESUME` lần hai khi đã running phải bị `not_paused`; đây là kiểm tra guard nguồn, khác với kiểm tra mã phiên.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao tên màn hình `play` chưa đủ để quyết định mô phỏng có được tiến thời gian?
2. Nếu nhân vật vừa đổi animation vừa mang vật phẩm, có nhất thiết phải thêm một trạng thái cho mọi tổ hợp không? Dựa vào tiêu chí nào để tách?
3. Vì sao một completion có đúng `runId` vẫn có thể bị từ chối? Cho một ví dụ về trạng thái nguồn.
4. Khi rời scene, vì sao chỉ `return` khi callback lỗi thời có thể chưa đủ nếu callback mang tài nguyên đã cấp?
5. Nêu một tổ hợp hợp lệ riêng lẻ của các enum nhưng vô nghĩa cho ứng dụng, và nơi nên chặn việc công bố tổ hợp ấy.
6. `runId` có làm hai `TICK` cùng phiên trở thành một tick không? Nếu nguồn có thể gửi lại, cần bổ sung loại hợp đồng nào?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. `play` mô tả màn đang dùng, còn quyền mô phỏng thuộc pha phiên. Cả `running` và `paused` đều dùng màn play; chỉ trường hợp running nhận tick trong hợp đồng này.
2. Không. Cần xét các giá trị có loại trừ về luật hay chỉ là các chiều dữ kiện độc lập. `hasParcel` có thể tồn tại cùng moving hoặc stunned; tạo enum cho tích các chiều làm lặp hành vi. Nếu animation chỉ trình bày kết quả, nó không nên tự chi phối pha phiên.
3. `LOAD_OK` lặp của phiên hiện tại sau lần tải thành công có mã đúng nhưng nguồn đã running, không còn loading, nên trả `not_loading`. Mã xác nhận danh tính; guard nguồn xác nhận thao tác còn quyền tác động.
4. Bỏ cập nhật logic ngăn phiên cũ sửa phiên mới nhưng không tự thu hồi quyền sở hữu tài nguyên bên ngoài. Adapter phải trả hoặc giải phóng tài nguyên theo loader; không giải phóng nhầm tài nguyên đã chuyển quyền sang chủ mới.
5. Ví dụ `screen = home` nhưng `session = running` và `character = moving`. Mỗi chuỗi có thể là một giá trị enum, nhưng tổ hợp vi phạm hợp đồng. Bộ điều phối phải kiểm tra bất biến trên snapshot tổng hợp trước commit/công bố; không chờ renderer tự sửa.
6. Không. Hai tick hợp lệ vẫn tiêu thụ hai đơn vị thời gian. Nếu scheduler hoặc hàng đợi có thể gửi lại, phải quy định số thứ tự/mã tick, cửa sổ nhận và chính sách loại trùng; kiểm tra mã phiên chỉ loại công việc của phiên khác.

</details>

## Checklist nghiệm thu máy trạng thái

- [ ] Mỗi trường màn hình, phiên và nhân vật có chủ sở hữu và tập giá trị hợp lệ rõ ràng.
- [ ] Mọi lệnh có nguồn, guard, dữ liệu cập nhật, sự kiện xác nhận và kết quả từ chối cụ thể.
- [ ] Snapshot liên máy được kiểm tra bất biến trước khi giao cho renderer hoặc subscriber.
- [ ] Lệnh bị từ chối giữ nguyên trạng thái và không phát sự kiện thành công giả.
- [ ] Pause giữ đích đang đi, bộ đếm choáng và thời gian; tick khi pause không tiến mô phỏng.
- [ ] Resume không gọi lại entry hoặc `START` để giả lập việc tiếp tục.
- [ ] Tải thành công, thất bại, hủy và completion cũ đều có ca thử mã phiên lẫn trạng thái nguồn.
- [ ] Thắng sát hạn và timeout có thứ tự ưu tiên được đặc tả và assertion bảo vệ.
- [ ] Chơi lại tăng mã phiên, xóa dữ kiện lượt cũ và chặn lệnh xếp hàng của lượt trước.
- [ ] Stack cài đặt/pause chỉ điều hướng UI; đóng lớp con không tự cho phép mô phỏng chạy.
- [ ] Khi ghép loader/scene thật, có chính sách trả tài nguyên lỗi thời và ghi rõ phần nào chưa được kiểm chứng trong engine.

## Ghi nhớ trước khi áp dụng

Không cần thêm trạng thái chỉ để đặt tên cho mọi hình ảnh. Hãy thêm khi trạng thái ấy thay đổi tập hành động hợp lệ, dữ liệu cần giữ hoặc cách xử lý một sự kiện. Mô hình tốt giúp biết điều gì không thể xảy ra, không chỉ mô tả điều đang diễn ra trên màn hình.

## Tài liệu tham khảo

- [Robert Nystrom — State, Game Programming Patterns](https://github.com/munificent/game-programming-patterns/blob/master/book/state.markdown): nguồn của tác giả về FSM, dữ kiện gắn với trạng thái, các máy đồng thời và hướng mở rộng phân cấp. Mô hình bưu kiện và các luật tick trong bài là ví dụ tự xây dựng, không phải mã trích từ sách.
- [W3C — State Chart XML: State Machine Notation for Control Abstraction](https://www.w3.org/TR/scxml/): tra định nghĩa trạng thái phức hợp/song song, lịch sử và thứ tự xử lý của một statechart chuẩn. Reducer trong bài không triển khai toàn bộ SCXML.
- [Godot Engine — Pausing games and process mode](https://docs.godotengine.org/en/stable/tutorials/scripting/pausing_games.html): đối chiếu quyền xử lý của node khi pause và việc signal vẫn có thể gọi hàm kết nối. Khi áp dụng, lưu phiên bản engine đã chốt thay vì mặc định nhánh `stable` không thay đổi.
