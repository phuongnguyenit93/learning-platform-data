# Thiết kế hành vi đối thủ và nhân vật không do người chơi điều khiển

> **Trọng tâm bài học:** Thiết kế hành vi NPC bằng thông tin được phép biết, luật ưu tiên và phản hồi có thể giải thích trong một vòng lặp xác định. **Nguyên tắc cốt lõi:** Bộ quyết định chỉ đề nghị ý định; world kiểm tra lại điều kiện và xác nhận tài nguyên, vị trí, điểm trước khi lớp trình bày báo thành công.

## Mục tiêu học tập

Sau khi hoàn thành, bạn cần làm được sáu việc:

1. Viết một mô tả hành vi có điều kiện bắt đầu, kết thúc, thất bại và quyền được ngắt.
2. Phân biệt sự thật của thế giới, thông tin NPC quan sát, trí nhớ cục bộ, ý định và kết quả đã xác nhận.
3. Dùng bảng luật và trạng thái hữu hạn để điều khiển một NPC đơn giản mà không trộn vào mã hoạt ảnh.
4. Giữ quyết định ổn định, xác định thứ tự khi hai NPC tranh một đơn vị công việc và chỉ thưởng điểm cho kết quả hợp lệ.
5. Tái hiện ca lỗi bằng cùng dữ kiện và cùng chuỗi tick, kiểm tra các bất biến thay vì chỉ nhìn nhân vật “có vẻ chạy đúng”.
6. Chỉ ra phần phải thay khi chuyển mô hình lưới sang motor, bộ tìm đường và công cụ AI của engine.


Một nhân vật tự biết đi đến luống cây khô chưa chắc đã có hành vi tốt. Nó có thể giành phần việc vừa được người chơi chọn, quay đầu liên tục giữa hai luống, cộng điểm dù chưa tưới được cây, hoặc tiếp tục đi theo dữ liệu của cảnh đã đóng. Ngược lại, một người làm vườn máy chỉ có vài luật rõ ràng vẫn tạo cảm giác có chủ đích nếu người chơi hiểu nó đang làm gì và vì sao.

Trong bài này, **NPC** là nhân vật trong trò chơi không nhận quyết định trực tiếp từ người chơi ở mỗi bước. “Đối thủ” có thể chỉ là một người thi chăm vườn để lấy điểm, không đồng nghĩa với chiến đấu. Ta thiết kế một trợ lý nhà kính và một bạn thi cùng luật, dùng mô phỏng lưới số học để nhìn rõ đường đi của một quyết định.

> Ý chính: bộ quyết định chỉ tạo **ý định** từ thông tin được phép biết. Hệ thống trò chơi kiểm tra lại và xác nhận **kết quả**. Di chuyển, hoạt ảnh, âm thanh và giao diện không được tự biến một ý định chưa thành công thành sự thật.

Bài thuộc chương **AI trong game**, trong phạm vi nền tảng phát triển trò chơi. Ta quan tâm đến luật, khả năng đọc hiểu hành vi, tích hợp vòng lặp và kiểm thử, không huấn luyện mô hình học máy. Tất cả nhân vật, vị trí, cảm nhận và vùng công việc dưới đây là dữ liệu của trò chơi giả lập.

## 1. Bối cảnh và kiến thức cần có

Kiến thức đầu vào: biến, hàm, mảng, đối tượng, câu điều kiện, vòng lặp cập nhật, tọa độ 2D, trạng thái nhân vật và sự kiện gameplay. Chỉ cần biết JavaScript cơ bản để chạy ví dụ. Người dùng engine khác có thể giữ cấu trúc dữ liệu và hợp đồng, không cần bê nguyên cú pháp.

Một **tick** trong ví dụ là một bước mô phỏng nguyên. Quy ước giải thích là 1 tick = 0,25 giây mô phỏng; chương trình không chờ thời gian thật. Một ô là đơn vị vị trí, không mặc định bằng mét. Tần số 4 tick/giây này chỉ để đọc bảng dễ hơn, không phải khuyến nghị tần số vật lý cho engine.

## 2. Thiết kế trải nghiệm trước khi chọn kỹ thuật AI

### 2.1. Ba câu hỏi mà người chơi nên trả lời được

Với người làm vườn máy, người chơi cần hiểu:

- **Nó muốn gì?** Biểu tượng luống cây cho biết nó đang nhận một việc tưới.
- **Vì sao nó chưa làm?** Bình rỗng thì đi nạp; đang nghỉ thì có động tác chờ; không có việc trong vùng biết thì đứng yên.
- **Điều gì khiến nó đổi ý?** Luống đã đủ nước, đối tượng không còn là phiên bản cũ, nhân vật bị tắt hoặc có kết quả thất bại.

Nếu không trả lời được ba câu này, thêm nhiều nhánh ngẫu nhiên thường làm hành vi khó đọc hơn chứ không làm NPC có vẻ thông minh hơn.

“AI tốt” trong game không có một chỉ số duy nhất. Tùy vai trò, ta có thể ưu tiên:

| Vai trò | Điều muốn người chơi cảm nhận | Quyết định thiết kế có thể kiểm tra |
|---|---|---|
| Trợ lý nhà kính | Đáng tin, không tranh việc vô lý | Không tự cộng điểm; giữ việc đang làm nếu còn hợp lệ |
| Bạn thi chăm vườn | Có nhịp riêng nhưng cùng luật | Cùng tầm quan sát, cùng lượng nước, cùng điều kiện xác nhận |
| Nhân vật hướng dẫn | Dễ theo dõi, không bỏ người chơi | Dừng hoặc chuyển trạng thái theo tiến độ hướng dẫn |
| Nhân vật nền | Làm cảnh sống động mà ít gây nhiễu | Hạn chế tác động vào tài nguyên quan trọng |
| Nhân vật chở hàng | Hoàn thành công việc, báo được lỗi | Có phản hồi khi không đi được, không “dịch chuyển cho xong” |

Đừng bắt một hệ thống tối ưu mọi mục tiêu cùng lúc. Trợ lý luôn giành luống gần nhất có thể tăng tổng điểm nhưng làm người chơi mất vai trò. Một khoảng chờ hoặc nguyên tắc nhường việc có thể tốt hơn về trải nghiệm.

### 2.2. Hành vi không bắt buộc phải là học máy

Một nhánh “hết nước thì nạp, còn nước thì tưới luống hợp lệ gần nhất” đã là cơ chế ra quyết định tự động. Ta có thể triển khai bằng điều kiện, máy trạng thái, cây hành vi hoặc cách chấm điểm hành động. Không cần gắn mô hình ngôn ngữ vào vòng lặp để có NPC.

Các mô hình phức tạp thêm chi phí về dữ liệu đầu vào, độ trễ, khả năng tái hiện, kiểm soát nội dung và xử lý khi không có kết quả. Ở mức nền tảng, chọn kỹ thuật nhỏ nhất đủ diễn tả hành vi và đủ quan sát để sửa lỗi.

Một quy tắc trực tiếp cũng tạo hành vi phong phú khi môi trường thay đổi: luống khô mới xuất hiện trong vùng biết, bình nước cạn, người chơi hoàn thành việc trước, đường đi bị chặn. Kiểm soát rõ những phản ứng này trước khi thêm tính bất định.

### 2.3. Viết một thẻ hành vi ngắn

Trước khi lập trình, viết một bản mô tả như sau:

- Vai trò: trợ lý tưới cây trong vùng nó biết.
- Đầu vào: trạng thái bản thân, trạm nạp công khai, luống quan sát ở tick hiện tại.
- Thứ tự luật: bị tắt → nghỉ → cần nạp → giữ hoặc chọn việc → di chuyển hoặc thực hiện.
- Hoàn thành: world xác nhận luống giảm đúng một đơn vị nhu cầu và NPC mất đúng một đơn vị nước.
- Thất bại: vị trí không hợp lệ, luống đã xong, phiên bản đối tượng đổi, lệnh thuộc tick/cảnh cũ.
- Ngắt: được ngắt khi nhân vật bị tắt, đổi cảnh hoặc việc không còn hợp lệ.
- Phản hồi: hiển thị trạng thái từ bộ điều khiển; thông báo thành công chỉ từ kết quả xác nhận.
- Giới hạn đã biết: chưa khám phá bản đồ, chưa tìm đường vòng, chưa có va chạm giữa các NPC.

Đây là hợp đồng để lập trình, thiết kế màn chơi và kiểm thử cùng đối chiếu.

## 3. Năm lớp dữ liệu không được nhập làm một

### 3.1. Sự thật của thế giới

World giữ vị trí thật của actor, lượng nước, nhu cầu từng luống và điểm. Đây là nơi áp dụng luật gameplay. Không phải mọi thông tin nằm trong world đều được đưa cho bộ quyết định.

Nếu NPC đối thủ đọc mọi luống ở toàn bản đồ nhưng người chơi chỉ thấy khu vực gần mình, nó có lợi thế thông tin. Lợi thế ấy có thể là chủ ý của game, nhưng phải thiết kế và truyền đạt rõ, không vô tình có do một câu tìm kiếm toàn scene.

### 3.2. Quan sát được phép dùng

Quan sát là một bản sao có phạm vi và thời điểm:

- `tick`, `epoch`: ảnh chụp này thuộc bước và đời cảnh nào.
- `self`: trạng thái bản thân.
- `station`: vị trí trạm nạp công khai.
- `plants`: các luống lọt trong vùng cảm nhận quy định.

Trong ví dụ, cảm nhận là khoảng cách Manhattan không quá 3 ô:

**d = abs(x₁ − x₂) + abs(y₁ − y₂).**

Đó là luật cảm nhận của mô phỏng, không phải tầm nhìn vật lý. Tường chặn di chuyển không tự chặn cảm nhận. Muốn có che khuất phải thêm kiểm tra đường nhìn riêng; không được quảng bá bán kính này là mô hình thị giác.

### 3.3. Trí nhớ của một NPC

Bộ nhớ nhỏ của NPC gồm:

- `epoch`: cảnh mà bộ nhớ thuộc về.
- `goal`: ID và generation của luống đang cam kết.
- `until`: tick sớm nhất được quyết định sau lần nghỉ.
- `mode`: nhãn trạng thái để trình bày và kiểm tra.

Một blackboard cũng là dạng bộ nhớ dữ liệu phục vụ quyết định. Tên gọi đó không tự bảo đảm dữ liệu mới, đúng nguồn hay đã được xác nhận. Tài liệu Unreal tách logic cây hành vi khỏi dữ liệu Blackboard; khi dùng công cụ đó ta vẫn phải định nghĩa ý nghĩa từng key. [Behavior Tree Overview](https://dev.epicgames.com/documentation/en-us/unreal-engine/behavior-tree-in-unreal-engine---overview).

Trong mô hình này, `goal` chỉ là một cam kết ngắn. Mỗi tick phải thấy lại đúng `id`, đúng `gen`, còn nhu cầu thì mới tiếp tục. Ta chưa lưu dấu vị trí cũ để đi tìm một đối tượng khuất vùng biết.

### 3.4. Ý định

Lệnh `MOVE`, `WATER`, `REFILL` hoặc `WAIT` là đề nghị của NPC.

| Trường | Ý nghĩa |
|---|---|
| `actorId`, `actorGen` | Đúng thực thể gửi, không chỉ trùng tên |
| `epoch`, `tick` | Đúng đời cảnh và bước mô phỏng |
| `type` | Loại ý định |
| `to` | Ô muốn bước tới, nếu là di chuyển |
| `targetId`, `targetGen` | Luống của công việc, nếu có |

`gen` là số phiên bản vòng đời của thực thể. Nếu một luống bị xóa rồi tái tạo với cùng ID nhưng generation tăng, lệnh cũ không được tác động lên luống mới.

Một lệnh có `targetId` không phải quyền sửa luống. Nó chỉ là khóa của đối tượng trong trò chơi, không phải bất kỳ hệ thống xác định đối tượng ngoài đời nào.

### 3.5. Kết quả

World kiểm tra điều kiện hiện tại, áp dụng hoặc từ chối, rồi trả kết quả. Chỉ kết quả `WATER` thành công mới giảm nhu cầu, trừ nước và cộng điểm.

- `mode = WATER`: bộ quyết định **muốn** thực hiện.
- `command.type = WATER`: đã tạo đề nghị.
- `result.ok = true`: đề nghị đã được gameplay chấp nhận.
- Âm thanh hoặc hoạt ảnh tưới: lớp trình bày, không phải bằng chứng tài nguyên đổi.

Một hoạt ảnh đẹp không được che mất giao dịch thất bại. Khi world từ chối vì luống đã xong, NPC có thể kết thúc động tác bằng phản hồi nhẹ rồi chọn việc khác, không phát dấu thưởng giả.

## 4. Vòng lặp: quan sát chung trước, xác nhận sau

Một lỗi phổ biến là cập nhật NPC A hoàn toàn rồi mới cho B quan sát. Thứ tự node trong scene trở thành một lợi thế thông tin không được thiết kế.

Ví dụ chọn quy trình:

1. Giữ world ở trạng thái đầu tick.
2. Tạo quan sát và lệnh cho tất cả NPC, chưa sửa world.
3. Sắp thứ tự giải quyết lệnh bằng luật đã công bố.
4. World xác nhận từng lệnh trên trạng thái mới nhất.
5. Bộ nhớ NPC nhận phản hồi.
6. Tăng tick; lớp trình bày đọc trạng thái đã xác nhận.

Cả hai NPC có thể cùng thấy một luống thiếu một đơn vị nước. Điều đó không sai. Sai là cả hai tự nhận điểm mà không có một nơi phân xử.

```mermaid
flowchart TD
    A["Bắt đầu tick: world ổn định"] --> B["Tạo quan sát có phạm vi cho từng NPC"]
    B --> C["Đọc bộ nhớ và luật ưu tiên"]
    C --> D{"Bị tắt hoặc đang nghỉ?"}
    D -->|"Có"| E["Tạo ý định WAIT"]
    D -->|"Không"| F["Giữ hoặc chọn công việc hợp lệ"]
    F --> G["Tạo MOVE, WATER hoặc REFILL"]
    E --> H["Thu toàn bộ lệnh, chưa sửa world"]
    G --> H
    H --> I["Xếp thứ tự phân xử xác định"]
    I --> J{"Điều kiện hiện tại còn đúng?"}
    J -->|"Có"| K["Áp dụng đúng một hành động"]
    J -->|"Không"| L["Trả lý do từ chối"]
    K --> M["Phản hồi vào bộ nhớ và lớp trình bày"]
    L --> M
    M --> N["Tăng tick, xóa dấu lần thử trong tick"]
```

Trong Unity, không nên dựa vào thứ tự gọi cùng một callback giữa những instance để tự tạo cam kết mô phỏng. Dùng một bộ điều phối hoặc cơ chế thứ tự phù hợp với kiến trúc dự án. [Thứ tự thực thi Unity](https://docs.unity.com/en-us/engine/6000.0/manual/scripting/managing-update-order/execution-order).

Trong Godot, xử lý mỗi frame và xử lý vật lý có nhịp khác nhau. Bộ quyết định có thể chạy theo lịch riêng, nhưng motor và các phép kiểm tra liên quan vật lý phải ghép vào đúng nhịp, không thay toàn bộ cơ chế engine bằng vòng lặp lưới của bài. [Idle and Physics Processing](https://docs.godotengine.org/en/4.5/tutorials/scripting/idle_and_physics_processing.html).

**Cùng tick không tự động có nghĩa là cùng snapshot.** Muốn đảm bảo điều đó, phải tách thu lệnh và áp dụng lệnh như trên, hoặc thiết kế một cơ chế khác có ý nghĩa rõ ràng.

## 5. Từ bảng luật đến các trạng thái có thể giải thích

### 5.1. Bảng quyết định

Các luật được xét từ trên xuống. Luật đầu phù hợp được dùng.

| Ưu tiên | Điều kiện | Ý định | Nhãn trạng thái |
|---|---|---|---|
| 1 | Actor không được bật | Chờ, bỏ công việc cũ | `DISABLED` |
| 2 | Tick hiện tại nhỏ hơn `until` | Chờ | `WAIT` |
| 3 | Nước bằng 0 và đã ở trạm | Nạp | `REFILL` |
| 4 | Nước bằng 0 và chưa ở trạm | Bước về trạm | `TO_REFILL` |
| 5 | Không có luống hợp lệ trong vùng biết | Chờ | `IDLE` |
| 6 | Có luống, chưa cùng ô | Bước đến ô của luống | `TO_BED` |
| 7 | Có luống, đã cùng ô | Đề nghị tưới | `WATER` |

`DISABLED` đứng trước nghỉ để nhân vật bị tắt không còn giữ việc. Cần nạp đứng trước chọn luống để không chạy đến luống bằng một bình rỗng. Nghỉ đứng trước chọn việc để hành vi có nhịp ổn định.

### 5.2. Trạng thái không nhất thiết là một thư viện FSM

Ví dụ dùng hàm luật ưu tiên, còn `mode` được suy ra sau mỗi quyết định. Đây là cách biểu diễn hành vi hữu hạn đơn giản, không phải thư viện FSM tổng quát có đồ thị chuyển và callback vào/ra.

Khi cần hành động kéo dài, ta thường tách vòng đời:

- `Ready`: được phép bắt đầu.
- `Running`: đang thực hiện một lần công việc.
- `Succeeded`: nhận kết quả thành công.
- `Failed`: không thể hoàn thành lần hiện tại.
- `Cancelled`: chủ sở hữu chủ động kết thúc.

Đừng biến `Running` thành “cứ đợi mãi”. Một task cần có nguồn kết thúc, điều kiện hủy và cách báo không tiến triển. Bộ đi của bài chỉ làm một bước nguyên mỗi tick; chưa có task bất đồng bộ nên chưa cần lưu request tìm đường.

### 5.3. Điều kiện kết thúc quan trọng không kém điều kiện bắt đầu

Với hành động tưới:

- Đề nghị khi cùng ô và còn nước trong quan sát.
- World kiểm tra lại vị trí, nước, generation và nhu cầu.
- Hoàn thành khi giao dịch hợp lệ đã xảy ra.
- Nếu thất bại thì bỏ cam kết, nghỉ có giới hạn rồi quyết định lại.
- Đổi cảnh làm bộ nhớ cũ hết hiệu lực.
- Không lấy việc “đang ở trạng thái WATER” làm lý do giảm tài nguyên mỗi frame render.

Nếu chỉ viết điều kiện bắt đầu, lỗi thường lộ ra ở lúc luống bị xóa, cảnh đóng, người chơi hoàn thành trước hoặc callback đến muộn.

## 6. Cam kết, công bằng và mức thử thách

### 6.1. Giữ việc đang làm để tránh đảo ý liên tục

Nếu mỗi tick luôn chọn luống gần nhất, một dao động nhỏ của vị trí hoặc danh sách ứng viên có thể làm nhân vật đổi hướng liên tục. Luật của bài:

1. Giữ luống đã cam kết nếu còn thấy đúng phiên bản và còn nhu cầu.
2. Nếu không giữ được, chọn luống hợp lệ gần nhất.
3. Nếu bằng khoảng cách, so ID ASCII ổn định.

Đây là **cam kết cứng cho một công việc nhỏ**, không phải một hàm utility có hysteresis số học. Nó ưu tiên tính dễ đọc hơn việc luôn chọn lựa tốt nhất ở mỗi tick.

Hệ quả: một luống mới rất gần có thể không được chọn cho đến khi luống hiện tại xong hoặc mất tính hợp lệ. Nếu game không chấp nhận hệ quả này, thiết kế ngưỡng đổi việc hoặc quyền ngắt rõ ràng. Không vừa nói “giữ cam kết” vừa lén thay mục tiêu vì thứ tự mảng đổi.

### 6.2. Cùng thông tin không loại bỏ nhu cầu phân xử

Giả sử `a` và `b` cùng đứng ở một luống còn một đơn vị nhu cầu. Cả hai có thể chọn tưới từ cùng snapshot.

World sẽ:

- Sắp ID ổn định.
- Xoay vị trí bắt đầu theo `tick % số_actor`.
- Kiểm tra lệnh theo thứ tự đó.
- Người được xét trước có thể tưới; người sau thấy luống đã xong và bị từ chối.

Ở tick 1 với hai actor ID `a`, `b`, thứ tự là `b`, `a`. Ở tick 0 là `a`, `b`.

Xoay ưu tiên tránh việc cùng một ID luôn được xét trước trong ca đối xứng lặp lại. Nó **không chứng minh công bằng toàn cục**: vị trí, thời điểm sẵn sàng, đường đi, actor bị tắt và công việc hữu hạn vẫn tạo kết quả khác nhau. Nếu cần công bằng mạnh hơn, phải định nghĩa chỉ số và cơ chế, chẳng hạn hàng đợi nhận việc với thời điểm chờ; không chỉ gắn nhãn “fair”.

### 6.3. Tăng độ khó bằng thông số có nghĩa

Với bạn thi chăm vườn, có thể điều chỉnh:

- Độ trễ trước khi chọn lại công việc.
- Lượng nước trong bình.
- Tốc độ motor theo đơn vị world/giây.
- Phạm vi công việc được quan sát.
- Mức cam kết hoặc chính sách nhường việc.
- Tỷ lệ ưu tiên một loại cây cụ thể.

Thay đổi thông số không được vô tình phá luật: tầm quan sát khác phải là chủ ý, motor nhanh vẫn qua va chạm, bình lớn vẫn tuân giới hạn. Không cộng điểm trước, đi xuyên tường hoặc đọc dữ liệu giấu chỉ vì NPC ở mức khó.

Nếu dùng ngẫu nhiên để tạo khác biệt tính cách, đặt nguồn ngẫu nhiên riêng và lưu trạng thái cần cho tái hiện. Godot mô tả seed có thể tái tạo chuỗi trong điều kiện tương ứng nhưng cũng lưu ý thuật toán nền là chi tiết triển khai; không suy ra replay ổn định xuyên mọi phiên bản engine. [RandomNumberGenerator](https://docs.godotengine.org/en/4.5/classes/class_randomnumbergenerator.html). Chương trình dưới đây không cần ngẫu nhiên.

## 7. Ví dụ hoàn chỉnh: hai người làm vườn máy

### 7.1. Dữ kiện đầy đủ

Bản đồ là lưới 7 × 3, tọa độ nguyên `x = 0..6`, `y = 0..2`. Trạm nạp cố định ở `(0,1)`.

| Đối tượng | Vị trí đầu | Nước đầu | Sức chứa | Nhu cầu đầu |
|---|---|---:|---:|---:|
| `mam` — trợ lý | `(0,1)` | 1 | 2 | Không áp dụng |
| `may` — bạn thi | `(4,1)` | 1 | 2 | Không áp dụng |
| Luống `a` | `(1,1)` | Không áp dụng | Không áp dụng | 2 |
| Luống `b` | `(3,1)` | Không áp dụng | Không áp dụng | 1 |

Mỗi lần tưới thành công:

- Nước của actor giảm 1.
- Nhu cầu của luống giảm 1.
- Điểm actor tăng 1.
- Actor nghỉ đúng một tick kế tiếp.

Nạp thành công đưa nước lên sức chứa. Nguồn nước ở trạm là vô hạn trong mô hình. Sau nạp cũng nghỉ một tick.

Nếu hành động thành công ở tick `t`, bộ nhớ đặt `until = t + 2`. Điều kiện chờ là `currentTick < until`: tick `t + 1` nghỉ, tick `t + 2` được quyết định tiếp.

### 7.2. Những giản lược phải công khai

- Actor và luống được phép cùng ô; đây là ký hiệu vị trí thao tác.
- Các actor có thể cùng ô với nhau. Không có va chạm người-người.
- Motor mẫu đi một ô theo trục x trước, rồi mới y.
- Có thể khai báo ô tường để kiểm tra lệnh bị chặn, nhưng không có thuật toán tìm đường vòng.
- Bộ cảm nhận là bán kính Manhattan, không xét che khuất.
- Mỗi tick đều tạo quan sát mới, không có bộ nhớ tầm xa.
- Lệnh được sinh trong cùng tiến trình, không phải dữ liệu mạng hay đầu vào không tin cậy.
- `until` là nhịp hành vi của brain. Nó **không phải cooldown gameplay có thẩm quyền**; world trong mẫu không ngăn một controller khác bỏ qua quy tắc nghỉ. Nếu nghỉ là luật bắt buộc, phải chuyển kiểm tra đó vào world.
- Tham số world là cố định và các bộ đếm chỉ chạy trong bài thử ngắn, không giải quyết tràn số cho dịch vụ vô hạn.
- Đây là ví dụ nguyên lý, không phải triển khai điều khiển robot thật hay bộ AI sản xuất hoàn chỉnh.

### 7.3. Đầu ra cần quan sát và lý do thiết kế

Chạy chín tick từ 0 đến 8. Ta muốn nhận được:

- Trace ghi mode và kết quả lệnh từng tick.
- Tổng nhu cầu về 0.
- Tổng điểm là 3, không phải số lần đề nghị tưới.
- `mam` có 2 điểm, `may` có 1 điểm trong ca dữ liệu này.
- Không có nước âm hoặc vượt sức chứa.
- Đảo thứ tự mảng actor/luống đầu vào không đổi kết quả.
- Lệnh cũ, đối tượng đổi generation và công việc đã xong bị từ chối rõ lý do.

Bốn lựa chọn kiến trúc cần hiểu:

1. **Tách quan sát khỏi xác nhận:** cùng thông tin đầu tick nhưng không cấp hai điểm cho một việc.
2. **Giữ goal:** nhân vật không đảo ý theo thứ tự mảng hay việc mới chỉ gần hơn một chút.
3. **Dùng tick nguyên và thứ tự ID:** trace có thể đối chiếu mà không lệ thuộc số frame vẽ.
4. **Motor lưới tối giản:** tập trung vào hành vi; chấp nhận chưa giải bài toán đường vòng và đám đông.

Đầu ra chỉ kiểm chứng luật mô hình. Nó không chứng minh người chơi thấy hành vi vui, đọc được động tác hay chấp nhận nhịp 0,25 giây giả định.

## 8. Chương trình tự chứa và cách chạy

Sao chép **toàn bộ** khối JavaScript vào `npc-garden.cjs`, rồi chạy `node npc-garden.cjs` với Node.js 18 trở lên. Không cần gói ngoài, engine, mạng hay tài nguyên hình ảnh. Các kiểm thử nằm ngay trong ví dụ để bạn thay luật và thấy bất biến bị phá.

Nếu chỉ đọc kiến trúc, tập trung theo thứ tự `observe → plan → resolve/apply → feedback → step`. Các hàm test ở nửa sau không phải thành phần gameplay.

```javascript
"use strict";

// Node.js 18+, không cần gói ngoài. Tọa độ là ô; thời gian là tick.
let checks = 0;
function ok(value, label) {
  checks++;
  if (!value) throw new Error("FAIL: " + label);
}
function eq(actual, expected, label) {
  ok(JSON.stringify(actual) === JSON.stringify(expected), label);
}
function rejects(fn, label) {
  let caught = false;
  try { fn(); } catch { caught = true; }
  ok(caught, label);
}
const clone = value => structuredClone(value);
const integer = (n, lo, hi) =>
  Number.isSafeInteger(n) && n >= lo && n <= hi;
const idOK = x => typeof x === "string" && /^[a-z][a-z0-9-]*$/.test(x);
const compareId = (a, b) => a.id < b.id ? -1 : a.id > b.id ? 1 : 0;
const distance = (a, b) => Math.abs(a.x - b.x) + Math.abs(a.y - b.y);
const sameCell = (a, b) => a.x === b.x && a.y === b.y;

function makeWorld(actors, beds, walls = []) {
  const w = {
    tick: 0, epoch: 1, width: 7, height: 3,
    station: {x: 0, y: 1},
    actors: clone(actors), beds: clone(beds),
    walls: [...walls], acted: new Set()
  };
  const inside = p => integer(p.x, 0, w.width - 1)
    && integer(p.y, 0, w.height - 1);
  for (const list of [w.actors, w.beds]) {
    if (new Set(list.map(x => x.id)).size !== list.length)
      throw new Error("duplicate id in one entity kind");
    for (const x of list)
      if (!idOK(x.id) || !integer(x.gen, 1, 1000000) || !inside(x))
        throw new Error("invalid entity");
  }
  for (const a of w.actors)
    if (!integer(a.cap, 1, 9) || !integer(a.water, 0, a.cap)
        || !integer(a.score, 0, 1000000) || typeof a.enabled !== "boolean")
      throw new Error("invalid actor");
  for (const b of w.beds)
    if (!integer(b.need, 0, 99)) throw new Error("invalid bed");
  if (new Set(w.walls).size !== w.walls.length
      || w.walls.some(key => !/^[0-6],[0-2]$/.test(key)))
    throw new Error("invalid wall");
  return w;
}
const actor = (id, x, y, water = 1) =>
  ({id, gen: 1, x, y, water, cap: 2, score: 0, enabled: true});
const bed = (id, x, y, need = 1) => ({id, gen: 1, x, y, need});

// Chỉ đây đọc world để tạo dữ liệu mà bộ quyết định được phép biết.
function observe(w, a, radius = 3) {
  if (!integer(radius, 0, 100)) throw new Error("invalid radius");
  const plants = w.beds
    .filter(b => distance(a, b) <= radius)
    .map(b => Object.freeze({...b}))
    .sort(compareId);
  return Object.freeze({
    tick: w.tick, epoch: w.epoch,
    self: Object.freeze({...a}),
    station: Object.freeze({...w.station}), // bản đồ công khai
    plants: Object.freeze(plants)
  });
}
function brain() {
  return {epoch: null, goal: null, until: 0, mode: "IDLE"};
}
function command(v, type, extra = {}) {
  return {
    actorId: v.self.id, actorGen: v.self.gen,
    epoch: v.epoch, tick: v.tick, type, ...extra
  };
}
// Bộ đi mẫu: ưu tiên trục x rồi y, KHÔNG phải thuật toán tìm đường.
function oneStep(from, to) {
  return from.x !== to.x
    ? {x: from.x + Math.sign(to.x - from.x), y: from.y}
    : {x: from.x, y: from.y + Math.sign(to.y - from.y)};
}
function plan(m, v) {
  if (m.epoch !== v.epoch) {
    m.epoch = v.epoch; m.goal = null; m.until = 0;
  }
  const stop = (mode, reason) => {
    m.mode = mode;
    return command(v, "WAIT", {reason});
  };
  if (!v.self.enabled) {
    m.goal = null;
    return stop("DISABLED", "disabled");
  }
  if (v.tick < m.until) return stop("WAIT", "recovery");
  if (v.self.water === 0) {
    m.goal = null;
    if (sameCell(v.self, v.station)) {
      m.mode = "REFILL";
      return command(v, "REFILL");
    }
    m.mode = "TO_REFILL";
    return command(v, "MOVE", {to: oneStep(v.self, v.station)});
  }
  let chosen = m.goal && v.plants.find(b =>
    b.id === m.goal.id && b.gen === m.goal.gen && b.need > 0);
  if (!chosen) {
    chosen = v.plants.filter(b => b.need > 0).sort((a, b) =>
      distance(v.self, a) - distance(v.self, b) || compareId(a, b))[0];
  }
  if (!chosen) {
    m.goal = null;
    return stop("IDLE", "no-visible-work");
  }
  m.goal = {id: chosen.id, gen: chosen.gen};
  const target = {targetId: chosen.id, targetGen: chosen.gen};
  if (!sameCell(v.self, chosen)) {
    m.mode = "TO_BED";
    return command(v, "MOVE", {to: oneStep(v.self, chosen), ...target});
  }
  m.mode = "WATER";
  return command(v, "WATER", target);
}

// World là nơi duy nhất sửa tài nguyên, vị trí và điểm.
function apply(w, c) {
  const fail = reason => ({actorId: c.actorId, type: c.type, ok: false, reason});
  if (c.epoch !== w.epoch || c.tick !== w.tick) return fail("stale-clock");
  const a = w.actors.find(x => x.id === c.actorId && x.gen === c.actorGen);
  if (!a) return fail("stale-actor");
  if (w.acted.has(a.id)) return fail("already-attempted");
  w.acted.add(a.id); // một lần thử mỗi NPC mỗi tick, kể cả thất bại.
  if (!a.enabled) return fail("disabled");
  if (c.type === "WAIT")
    return {actorId: a.id, type: "WAIT", ok: true, reason: c.reason};
  if (c.type === "MOVE") {
    const p = c.to;
    if (!p || !integer(p.x, 0, w.width - 1)
        || !integer(p.y, 0, w.height - 1) || distance(a, p) !== 1)
      return fail("bad-step");
    if (w.walls.includes(p.x + "," + p.y)) return fail("blocked");
    a.x = p.x; a.y = p.y;
    return {actorId: a.id, type: "MOVE", ok: true};
  }
  if (c.type === "REFILL") {
    if (!sameCell(a, w.station)) return fail("not-at-station");
    const amount = a.cap - a.water;
    if (amount === 0) return fail("already-full");
    a.water = a.cap;
    return {actorId: a.id, type: "REFILL", ok: true, amount};
  }
  if (c.type !== "WATER") return fail("unknown-command");
  const b = w.beds.find(x => x.id === c.targetId && x.gen === c.targetGen);
  if (!b) return fail("stale-bed");
  if (!sameCell(a, b)) return fail("not-at-bed");
  if (b.need === 0) return fail("bed-done");
  if (a.water === 0) return fail("empty");
  a.water--; b.need--; a.score++;
  return {actorId: a.id, type: "WATER", ok: true, targetId: b.id};
}
function resolve(w, commands) {
  if (new Set(commands.map(c => c.actorId)).size !== commands.length)
    throw new Error("duplicate actor in batch"); // trước mọi mutation.
  const ids = [...w.actors].sort(compareId).map(a => a.id);
  const offset = ids.length ? w.tick % ids.length : 0;
  const rotated = ids.slice(offset).concat(ids.slice(0, offset));
  const rank = new Map(rotated.map((id, i) => [id, i]));
  const sorted = [...commands].sort((a, b) =>
    (rank.get(a.actorId) ?? Infinity) - (rank.get(b.actorId) ?? Infinity)
      || compareId({id:a.actorId}, {id:b.actorId}));
  return sorted.map(c => apply(w, c));
}
function feedback(m, result, tick) {
  if ((result.ok && ["WATER", "REFILL"].includes(result.type))
      || (!result.ok && result.reason !== "already-attempted")) {
    m.until = tick + 2; // tick hiện tại xong; nghỉ đúng tick tiếp theo.
  }
  if (!result.ok) m.goal = null;
}
function step(w, minds) {
  const before = w.tick;
  const commands = [...w.actors].sort(compareId)
    .map(a => plan(minds[a.id], observe(w, a)));
  const results = resolve(w, commands); // mọi observe đã xong.
  for (const r of results) feedback(minds[r.actorId], r, before);
  const row = {
    tick: before,
    decisions: commands.map(c => c.actorId + ":" + minds[c.actorId].mode),
    results: results.map(r => r.actorId + ":" + r.type
      + ":" + (r.ok ? "ok" : r.reason))
  };
  w.tick++; w.acted.clear();
  return row;
}
function mindsFor(w) {
  return Object.fromEntries(w.actors.map(a => [a.id, brain()]));
}
function summary(w) {
  return {
    actors: [...w.actors].sort(compareId)
      .map(a => ({id:a.id, x:a.x, y:a.y, water:a.water, score:a.score})),
    beds: [...w.beds].sort(compareId)
      .map(b => ({id:b.id, need:b.need}))
  };
}

// Thử nghiệm đơn vị: tri thức, cam kết, nguồn quyền và biên.
{
  const w = makeWorld([actor("mam",0,1)], [bed("a",3,1),bed("b",4,1)]);
  const v = observe(w,w.actors[0]);
  eq(v.plants.map(b=>b.id), ["a"], "chỉ thấy bán kính Manhattan 3");
  rejects(()=>{v.self.water=9;}, "view bất biến");
  eq(w.actors[0].water,1,"không sửa được world qua view");
  const m = brain();
  plan(m,v);
  eq(m.goal,{id:"a",gen:1},"chọn việc nhìn thấy");
  w.beds.push(bed("c",0,1));
  plan(m,observe(w,w.actors[0]));
  eq(m.goal,{id:"a",gen:1},"giữ cam kết dù việc khác gần hơn");
  w.beds.find(b=>b.id==="a").gen++;
  plan(m,observe(w,w.actors[0]));
  eq(m.goal,{id:"c",gen:1},"mục tiêu đổi generation phải chọn lại");
}
{
  const w = makeWorld([actor("mam",1,1)], [bed("a",1,1)]);
  const m = brain(), c = plan(m,observe(w,w.actors[0]));
  w.beds[0].need = 0; // thế giới đổi sau observe.
  const r = apply(w,c);
  eq(r.reason,"bed-done","commit không tin quan sát cũ");
  eq(w.actors[0].water,1,"không trừ nước khi việc đã xong");
  eq(w.actors[0].score,0,"không tự cộng điểm từ ý định");
}
{
  const w = makeWorld([actor("mam",1,1)], [bed("a",1,1,2)]);
  const c=plan(brain(),observe(w,w.actors[0]));
  eq(apply(w,c).ok,true,"lần đầu hợp lệ");
  eq(apply(w,c).reason,"already-attempted","lặp trong tick không làm hai lần");
  eq(w.beds[0].need,1,"chỉ giảm need một đơn vị");
  w.tick++;
  eq(apply(w,c).reason,"stale-clock","lệnh cũ không được phát lại tick mới");
  w.acted.clear();
  const fresh=plan(brain(),observe(w,w.actors[0]));
  w.epoch++;
  eq(apply(w,fresh).reason,"stale-clock","lệnh scene cũ bị loại");
}
{
  const w=makeWorld([actor("mam",0,1)], [bed("a",1,1)],["1,1"]);
  const minds=mindsFor(w);
  eq(step(w,minds).results,["mam:MOVE:blocked"],"bị tường không dịch chuyển");
  eq(step(w,minds).decisions,["mam:WAIT"],"không thử lại ngay tick sau");
  eq(step(w,minds).results,["mam:MOVE:blocked"],"thử lại đúng hạn");
  eq(w.actors[0].x,0,"bộ đi đơn giản không xuyên tường");
}
{
  const w=makeWorld([actor("mam",0,1,0)],[]);
  const m=brain(), v=observe(w,w.actors[0]);
  const c=plan(m,v);
  const before=summary(w);
  rejects(()=>resolve(w,[c,c]),"batch hai lệnh một actor bị từ chối");
  eq(summary(w),before,"batch sai không sửa tài nguyên");
  const r=apply(w,c); feedback(m,r,w.tick);
  eq(w.actors[0].water,2,"nạp đúng cap");
  w.tick=1; w.acted.clear();
  eq(plan(m,observe(w,w.actors[0])).reason,"recovery","nghỉ ở tick 1");
  w.tick=2;
  eq(plan(m,observe(w,w.actors[0])).reason,"no-visible-work","hết nghỉ ở tick 2");
  w.actors[0].enabled=false;
  eq(plan(m,observe(w,w.actors[0])).reason,"disabled","disabled thắng recovery");
  w.epoch++;
  m.goal={id:"old",gen:1}; m.until=999;
  plan(m,observe(w,w.actors[0]));
  eq([m.epoch,m.goal,m.until],[w.epoch,null,0],"scene mới xóa trí nhớ cũ");
}
{
  const w=makeWorld([actor("a",1,1),actor("b",1,1)],[bed("z",1,1)]);
  w.tick=1; // offset 1 => b được xét trước a.
  const row=step(w,mindsFor(w));
  eq(row.results,["b:WATER:ok","a:WATER:bed-done"],"cùng snapshot, commit tuần tự");
  eq(w.actors.map(a=>a.score),[0,1],"một đơn vị việc chỉ tạo một điểm");
}
rejects(()=>makeWorld([actor("a",0,1),actor("a",1,1)],[]),"ID trùng");
rejects(()=>makeWorld([actor("a",0,1,3)],[]),"nước vượt cap");
rejects(()=>makeWorld([actor("a",0,1)],[bed("b",7,1)]),"ô ngoài map");

// Tái hiện không lệ thuộc thứ tự mảng, và bất biến tài nguyên.
for (let seed=0; seed<40; seed++) {
  const actors=[actor("a",0,1,seed%3),actor("b",4,1,(seed+1)%3)];
  const beds=[bed("p",1,1,1+seed%3),bed("q",3,1,1+(seed+1)%3)];
  const w=makeWorld(actors,beds), reversed=makeWorld([...actors].reverse(),[...beds].reverse());
  const m=mindsFor(w), rm=mindsFor(reversed);
  const initialNeed=w.beds.reduce((s,b)=>s+b.need,0);
  let availableWater=w.actors.reduce((s,a)=>s+a.water,0), waters=0;
  for(let tick=0;tick<24;tick++) {
    const row=step(w,m), other=step(reversed,rm);
    eq(row,other,"trace không đổi khi đảo mảng");
    eq(summary(w),summary(reversed),"world không đổi khi đảo mảng");
    for(const a of w.actors) {
      ok(integer(a.water,0,a.cap),"water nằm trong giới hạn");
      ok(integer(a.score,0,1000000),"score nguyên không âm");
    }
    for(const b of w.beds) ok(integer(b.need,0,99),"need nguyên không âm");
    const totalScore=w.actors.reduce((s,a)=>s+a.score,0);
    const totalNeed=w.beds.reduce((s,b)=>s+b.need,0);
    eq(totalScore+totalNeed,initialNeed,"bảo toàn công việc và điểm");
    // Đếm từ kết quả thực tế, không từ mode WATER.
    waters+=row.results.filter(s=>s.endsWith(":WATER:ok")).length;
    eq(totalScore,waters,"điểm đúng số commit thành công");
    availableWater=w.actors.reduce((s,a)=>s+a.water,0);
    ok(availableWater>=0 && availableWater<=4,"tổng nước khả thi");
  }
}
const demo=makeWorld(
  [actor("mam",0,1),actor("may",4,1)],
  [bed("a",1,1,2),bed("b",3,1,1)]
);
const dm=mindsFor(demo), trace=[];
for(let i=0;i<9;i++) trace.push(step(demo,dm));
console.log(JSON.stringify({checks, trace, final:summary(demo)},null,2));

```

### 8.1. Kết quả chuẩn của ca chạy

Chương trình in `checks: 10590`, sau đó là trace chín tick và trạng thái cuối. Bảng rút gọn dưới đây giữ nguyên thứ tự quyết định; thứ tự giải quyết có thể khác vì cơ chế xoay.

| Tick | `mam` | `may` | Điều đã được world xác nhận |
|---:|---|---|---|
| 0 | `TO_BED` | `TO_BED` | Mỗi người bước một ô về luống đã chọn |
| 1 | `WATER` | `WATER` | `a` còn 1; `b` về 0; mỗi người được 1 điểm |
| 2 | `WAIT` | `WAIT` | Không đổi tài nguyên |
| 3 | `TO_REFILL` | `TO_REFILL` | Cả hai bình đã rỗng, cùng bước về trạm |
| 4 | `REFILL` | `TO_REFILL` | `mam` nạp 2 nước; `may` tiếp tục đi |
| 5 | `WAIT` | `TO_REFILL` | `may` đến trạm; `mam` nghỉ |
| 6 | `TO_BED` | `REFILL` | `mam` đến `a`; `may` nạp 2 nước |
| 7 | `WATER` | `WAIT` | `a` về 0; `mam` đạt 2 điểm |
| 8 | `WAIT` | `IDLE` | Hết việc nhìn thấy; không phát sinh điểm |

Đừng dự đoán `mam` tưới lần hai ở tick 3: bình ban đầu chỉ có 1 nước, nên nó phải nạp trước.

Phần `final` là:

```json
{
  "actors": [
    {"id":"mam","x":1,"y":1,"water":1,"score":2},
    {"id":"may","x":0,"y":1,"water":2,"score":1}
  ],
  "beds": [
    {"id":"a","need":0},
    {"id":"b","need":0}
  ]
}
```

Số nước còn là 3 vì **2 nước đầu + 4 nước được nạp − 3 nước đã dùng = 3**. Trạm vô hạn không được đưa vào bất biến “tổng nước không đổi”; chỉ có quan hệ thu-chi đã chỉ rõ mới đúng.

### 8.2. Những kiểm thử thực sự chứng minh điều gì?

`checks` đếm số mệnh đề kiểm tra trong lần chạy, không phải số kịch bản độc lập hay thước đo chất lượng tuyệt đối. Nhiều mệnh đề lặp lại cùng bất biến trên 40 bộ dữ kiện và 24 tick mỗi bộ.

Chương trình kiểm tra:

- Ranh giới cảm nhận đúng 3 ô, view không sửa trực tiếp world.
- Giữ cam kết khi việc khác gần hơn, nhưng bỏ khi phiên bản việc đổi.
- Luống hoàn thành giữa quan sát và xác nhận không gây trừ nước/cộng điểm giả.
- Phát lại cùng lệnh trong tick không làm lần thứ hai.
- Tick hoặc epoch cũ bị loại.
- Ô tường không bị đi xuyên.
- Nhịp nghỉ có biên mở đúng tại `until`.
- Batch chứa hai lệnh cùng actor bị từ chối trước khi sửa tài nguyên.
- Phân xử ca tranh việc đúng thứ tự xoay.
- Tài nguyên và điểm giữ bất biến trong nhiều bước.
- Thứ tự ban đầu của mảng actor/luống không làm lệch trace.

Không có kiểm thử hình ảnh, vật lý engine, đường đi, profiler trên thiết bị, multiplayer hoặc đánh giá của người chơi trong chương trình này.

### 8.3. Vì sao cần cả ID và generation?

ID trả lời “luống tên gì”; generation trả lời “đời luống nào”. Nếu xóa `a` rồi tạo luống `a` mới, giữ generation cũ sẽ khiến yêu cầu cũ trông vẫn hợp lệ.

Hệ thống tạo/hủy thực thể của game phải cấp generation. Mã chỉ kiểm tra con số đã cung cấp; không có trình quản lý spawn đầy đủ. Đổi epoch scene không thay generation nếu tái sử dụng ID trong cùng cảnh.

`acted` chỉ bảo vệ một actor khỏi nhiều lần thử trong **tick hiện tại**, không phải sổ giao dịch bền vững. Khi tick tăng, lệnh cũ bị chặn bởi tick/epoch. Không quảng bá các cơ chế này thành “exactly once” cho mạng, lưu đĩa hay tiến trình khởi động lại.

## 9. Đọc mã bằng hợp đồng thay vì chỉ bằng tên hàm

### 9.1. `observe` là ranh giới thông tin

`plan` không nhận world, chỉ nhận view. Cách chia chữ ký hàm làm việc đọc ngoài phạm vi khó xảy ra hơn. Nó cũng giúp kiểm thử bằng view nhỏ tự tạo.

`Object.freeze` bảo vệ các đối tượng view đã sao chép trong phạm vi ví dụ. Nó không đóng băng world hay toàn bộ hệ sinh thái JavaScript. Đây không phải cơ chế bảo mật trước mã độc; giá trị chính là làm lộ lỗi gán vô tình vào dữ liệu quan sát.

Dữ liệu công khai như vị trí trạm có thể có trong view dù ở xa. Dữ liệu bị giấu như toàn bộ nhu cầu luống không được đưa vào. Ghi rõ sự khác biệt trong thiết kế.

### 9.2. `plan` chỉ sửa trí nhớ của chính NPC

Hàm có thể thay `goal`, `mode`, `until` khi reset cảnh, nhưng không trừ nước. Nó không phát âm thanh, không thêm điểm, không gọi callback của luống.

Nhờ vậy, khi cần hiển thị “vì sao NPC chọn việc này”, có thể ghi lại view và quyết định mà không thực hiện gameplay thêm lần nữa. Tuy nhiên, gọi `plan` cũng có thể thay bộ nhớ; muốn so sánh chính sách mà không ảnh hưởng NPC thật, dùng bản sao bộ nhớ.

Không đặt `Date.now()`, random toàn cục hay đọc bàn phím trực tiếp trong `plan` nếu yêu cầu replay theo cùng dữ kiện. Chúng tạo đầu vào ẩn, làm “cùng trạng thái mà kết quả khác” khó giải thích.

### 9.3. `apply` kiểm tra sự thật hiện tại

Ngay cả khi view mới ở đầu tick, lệnh trước trong batch có thể đã thay world. Bởi vậy điều kiện của `WATER` phải kiểm tra lại ở nơi xác nhận.

| Kết quả | Ý nghĩa | Phản ứng phù hợp |
|---|---|---|
| `stale-clock` | Không thuộc tick/cảnh đang áp dụng | Bỏ lệnh; không sửa tick để ép chạy lại |
| `stale-actor` | Không còn đúng đời actor | Bỏ kết quả liên quan chủ cũ |
| `already-attempted` | Đã dùng suất thử trong tick | Không thực hiện lần thứ hai |
| `blocked` | Ô bước tới bị chặn | Dừng bước, chờ hoặc giao navigation xử lý |
| `stale-bed` | Luống/phiên bản không còn đúng | Bỏ việc cũ, quan sát lại |
| `bed-done` | Việc đã hoàn thành trước | Không trừ nước, chọn việc khác sau |
| `empty` | World thấy bình rỗng | Không thưởng điểm, cập nhật bản thân |
| `not-at-bed` | Chưa đúng vị trí thao tác | Không tưới từ xa |

Lệnh không hợp lệ vẫn có thể ghi trace hoặc tiêu thụ suất thử của tick. Khi nói “không có mutation khi thất bại”, phải nêu đang nói **tài nguyên gameplay** hay toàn bộ bộ nhớ. Mẫu chỉ bảo đảm tài nguyên/vị trí không đổi ở nhánh từ chối tương ứng; `acted` có thể đã thay.

### 9.4. `feedback` là phản ứng, không phải viết lại lịch sử

Phản hồi đặt thời gian nghỉ và bỏ goal khi thất bại. Nó không biến `ok: false` thành thành công vì “chắc chỉ trễ một frame”.

Khi tách nhiều hệ thống, cần kiểm tra phản hồi còn thuộc actor và đời task hiện tại. Mẫu đồng bộ cùng tick không có callback muộn; bản bất đồng bộ cần token task, không chỉ dựa vào tên state.

## 10. Thất bại có kiểm soát và giới hạn của bản mẫu

### 10.1. Gần không có nghĩa là đi được

Khoảng cách Manhattan là thước đo chọn việc, không phải độ dài đường đi thực tế. Motor ưu tiên x rồi y không tìm đường vòng.

Khi có tường:

- World từ chối bước vào ô chặn.
- Brain bỏ cam kết và nghỉ một tick.
- Sau nghỉ, nó có thể chọn lại cùng luống và lại bị chặn.

Đó là giới hạn rõ ràng, không phải xử lý “kẹt” hoàn chỉnh. Nghỉ giới hạn **tần suất thử**, không giới hạn **tổng số lần thử**. Không có cam kết liveness rằng mọi công việc cuối cùng sẽ xong.

Bản mở rộng tốt có thể:

1. Giao tìm đường cho hệ thống riêng.
2. Phân biệt `Pending`, `Reachable`, `Unreachable`, `Cancelled`.
3. Gắn kết quả vào scene/actor/task generation.
4. Hạn chế tần suất hỏi lại.
5. Chỉ xét lại việc không đi được khi có sự kiện có nghĩa, như navigation revision đổi, hoặc hết khoảng tạm loại đã thiết kế.
6. Có cách không bỏ đói vĩnh viễn một việc chỉ thất bại tạm thời.

Đừng kiểm tra “có đi được không” mỗi frame rồi lại xin đường mỗi frame. Tài liệu Godot nêu tránh reset/truy vấn đường không cần thiết và phân bố lịch cập nhật. Đây là hướng tối ưu, không phải hiệu năng đã đo cho chương trình này. [Optimizing Navigation Performance](https://docs.godotengine.org/en/4.5/tutorials/navigation/navigation_optimizing_performance.html).

### 10.2. Không thấy việc không đồng nghĩa với không còn việc

Luống ở khoảng cách 4 không có trong view bán kính 3. NPC đứng yên có thể đúng với tri thức của nó nhưng thiếu hành vi khám phá mà thiết kế muốn.

Ba lựa chọn khác nhau:

- Chỉ phục vụ vùng nhỏ: đứng yên là đúng, bố trí màn chơi tương ứng.
- Tự đi thăm các điểm: thêm nhiệm vụ khám phá với dữ liệu công khai.
- Nhận bảng việc toàn nhà kính: công bố đó là nguồn thông tin khác, không giả là cảm nhận cục bộ.

Chọn cách rồi cập nhật mô tả và test. Đừng âm thầm cho `plan` truy cập toàn world để “sửa cho thông minh”.

### 10.3. Không có va chạm NPC nên chưa có hành vi đám đông

Khi chuyển sang body vật lý, đường hẹp, xếp hàng và vùng thao tác tạo vấn đề mới. Cần phân biệt:

- Hành vi cấp cao: chọn nhiệm vụ.
- Điều hướng: tìm tuyến đi.
- Theo đường: tạo vận tốc mong muốn.
- Motor: áp dụng chuyển động theo vật lý.
- Tránh nhau: giảm xung đột giữa actor.
- Phân bổ chỗ thao tác: ai được đứng ở vị trí nào trong bao lâu.

Không dùng một biến `state = MOVING` thay tất cả các lớp.

### 10.4. Số phép thử không phải benchmark

Chạy 10.590 assertions không nói thời gian CPU là bao nhiêu hay bao nhiêu NPC đạt 60 FPS. Node kiểm tra số học không đo chi phí engine, physics query, navmesh, animation, rendering hay bộ thu gom rác của game thật.

Muốn đánh giá hiệu năng, đo riêng:

- Số actor cập nhật mỗi tick/frame.
- Số ứng viên cảm nhận trước/sau lọc.
- Số lần chọn lại việc và xin lại đường.
- Thời gian phân vị của từng giai đoạn.
- Số thất bại lặp, task chờ quá lâu.
- Cấp phát do bản sao view và trace.
- Khả năng đọc hành vi khi giảm tần số quyết định.

Giữ cảnh đối chiếu giống nhau, tách số đo khỏi suy đoán. Không xóa kiểm tra gameplay có thẩm quyền chỉ để giảm vài phép so sánh.

## 11. Chuyển kiến trúc sang engine

### 11.1. Thay motor, không xóa ranh giới trách nhiệm

Trong engine 2D/3D:

- `observe`: truy vấn layer tương tác, bản đồ hoặc gameplay đã lọc.
- `plan`: chọn nhiệm vụ/trạng thái, xuất yêu cầu.
- Navigation: trả đường hoặc vị trí kế tiếp.
- Motor: cập nhật body ở vòng lặp thích hợp.
- World interaction: kiểm tra lại điều kiện và áp dụng giao dịch.
- Presentation: đọc kết quả, phát hoạt ảnh/âm thanh/gợi ý.

Godot mô tả NavigationAgent hỗ trợ tìm đường, theo đường và tránh nhau, nhưng không tự di chuyển node cha. Bạn vẫn phải cung cấp mã chuyển động. “Đã có NavigationAgent” không có nghĩa “đã có hành vi và motor đúng”. [Using NavigationAgents](https://docs.godotengine.org/en/4.5/tutorials/navigation/navigation_using_navigationagents.html).

Không chép vị trí từ đường đi vào transform đồng thời với một motor khác đang di chuyển. Hai chủ sở hữu vị trí dễ gây rung, đi xuyên và sai khoảng cách tương tác.

### 11.2. Máy trạng thái, cây hành vi và chấm điểm

| Cách tổ chức | Điểm mạnh | Điều cần cẩn thận |
|---|---|---|
| Luật ưu tiên trực tiếp | Nhỏ, đọc toàn bộ thứ tự | Nhánh mới có thể che nhánh cũ |
| FSM rõ đồ thị | Trạng thái và quyền ngắt dễ theo dõi | Nhiều tổ hợp dễ nổ số state |
| Cây hành vi | Tổ chức task, điều kiện, cấu trúc con | Phải hiểu running, ngắt và dữ liệu chung |
| Chấm điểm/utility | So sánh nhiều lựa chọn liên tục | Điểm phải có nghĩa, chống đổi ý quá nhạy |
| Lập kế hoạch mục tiêu | Kết hợp chuỗi hành động từ điều kiện | Kiểm soát tìm kiếm và biến đổi world |

Không cần triển khai mọi kỹ thuật. Có thể dùng rule cho mục tiêu cao, FSM cho vòng đời task và bộ tìm đường riêng. Chọn theo độ phức tạp thật, không theo tên.

Cây hành vi Unreal có đặc tính triển khai riêng, tài liệu mô tả cách vận hành theo sự kiện. Không suy rộng rằng mọi thư viện behavior tree đều có cùng lịch, ngắt hay chi phí. [Behavior Tree Overview](https://dev.epicgames.com/documentation/en-us/unreal-engine/behavior-tree-in-unreal-engine---overview).

### 11.3. Task bất đồng bộ cần danh tính riêng

Khi hỏi đường hoặc chờ animation event, một hợp đồng đề nghị là:

- `sceneEpoch`.
- `actorId`, `actorGeneration`.
- `taskGeneration`.
- Loại việc và phiên bản dữ liệu liên quan.
- Trạng thái `Running/Succeeded/Failed/Cancelled`.

Chỉ áp dụng kết quả nếu còn trùng chủ sở hữu và đời task. NPC đã đổi việc thì callback tìm đường cũ phải bị bỏ qua, không kéo NPC quay lại.

Hủy task gồm:

1. Không chấp nhận thêm kết quả.
2. Yêu cầu backend dừng nếu API hỗ trợ.
3. Dừng motor/loop trình bày do task sở hữu.
4. Giải phóng chỗ giữ tạm/đăng ký sự kiện.
5. Xác định phần tài nguyên đã xác nhận có hoàn hay không theo luật.

Không coi đặt `goal = null` là đã hủy toàn bộ tác dụng phụ.

### 11.4. Dữ liệu hành vi và vai trò

Thay vì nhân bản class cho trợ lý và bạn thi, giữ chung cơ chế nhưng tách:

- Nước tối đa.
- Loại việc được nhận.
- Thời gian nghỉ.
- Bán kính thông tin.
- Quy tắc tie-break/nhường việc.
- Phản hồi trạng thái cho người chơi.

Kiểm tra đơn vị, khoảng giá trị và tính tương thích khi nạp. Tính cách không nên thay luật world; nếu bạn thi không nghỉ hoặc có bình lớn hơn, ghi rõ tham số vai trò thay vì sửa lén ở nơi cộng điểm.

### 11.5. Lịch AI chậm hơn không có nghĩa motor cũng giật theo

Có thể quan sát/chọn việc ở nhịp thấp hơn trong khi motor theo đường cập nhật đều. Lúc đó:

- Lệnh di chuyển có vòng đời, không hết hạn sau đúng một frame render.
- Kiểm tra cục bộ quan trọng vẫn chạy đúng nhịp.
- Sự kiện bị tắt, đổi cảnh, mất đường phải hủy nhanh.
- Thời gian nghỉ dùng clock phù hợp, không đếm callback bất định.
- Cảm nhận có timestamp và chính sách hết hạn.

Mẫu thu lệnh đồng bộ mỗi tick chưa triển khai đa nhịp. Hãy thay có test, không chỉ đặt `if frameCount % 10` quanh toàn controller.

## 12. Lỗi thường gặp và cách sửa

### 12.1. Bản ghi trả lời được “vì sao”

Một trace thực dụng nên có:

- Tick/scene/actor generation.
- Mode trước/sau.
- Lý do luật thắng.
- Goal ID/generation và tuổi quan sát.
- Ý định.
- Kết quả cùng mã lý do.
- Tài nguyên trước/sau nếu có giao dịch.

Trace trong mã chỉ giữ phần ngắn; bản tích hợp nên thêm khi cần, giới hạn dung lượng và tắt ghi chi tiết ở cấu hình không phù hợp. Đừng ghi toàn world mỗi frame vô hạn.

Công cụ AI Debugging của Unreal hiển thị dữ liệu chung, nhánh Behavior Tree và giá trị Blackboard. Chúng giúp thấy NPC biết gì, đang chạy task nào, nhưng không thay hợp đồng ứng dụng của bạn. [AI Debugging](https://dev.epicgames.com/documentation/en-us/unreal-engine/ai-debugging-in-unreal-engine).

### 12.2. Bảng triệu chứng – nguyên nhân – cách xử lý

| Triệu chứng | Nguyên nhân cần kiểm tra | Cách xử lý cụ thể |
|---|---|---|
| Biết luống ngoài vùng thiết kế | `plan` đọc thẳng world | Chỉ truyền view lọc; test sát ngoài biên |
| Đổi hướng giữa hai việc | Chọn lại mỗi frame, tie-break bất định | Giữ cam kết; so ID ổn định |
| Có điểm nhưng luống không đổi | Cộng điểm lúc chọn state/animation | Chỉ cộng ở giao dịch thành công |
| Hai điểm từ một đơn vị việc | Không kiểm tra lại lúc phân xử | Thu lệnh chung, resolve theo luật, kiểm tra nhu cầu |
| Sau tái tạo vẫn đi việc cũ | ID thiếu generation/scene | Cấp vòng đời và loại lệnh cũ |
| Đi xuyên ô chặn | Brain trực tiếp gán vị trí | Motor/world xác nhận bước |
| Cứ thử lối cụt | Khoảng cách bị hiểu là đường đi được | Dùng navigation, hạn chế hỏi lại, có fallback |
| Cây xa không được tưới | Không khám phá, cảm nhận nhỏ | Chọn tuần tra, bảng việc hoặc vùng dịch vụ |
| FPS đổi làm quyết định đổi nhịp | Đếm frame callback | Clock/tick có định nghĩa, tách render |
| Sau hủy vẫn nhận callback | Thiếu task generation | So token, giải phóng đăng ký |
| Liên tục xin cùng đường | Reset đích dù việc chưa đổi | Chỉ cập nhật khi có thay đổi có nghĩa |
| Không tái hiện được lỗi | Mảng/random/thời gian thật là đầu vào ẩn | Sắp thứ tự, tiêm clock/RNG, lưu replay |
| Tối ưu làm bỏ qua điều kiện | Xóa kiểm tra world | Giảm truy vấn/tần suất chọn, giữ xác nhận |
| Đứng yên không biết vì sao | Idle, chờ và lỗi chung một nhãn | Tách lý do và ghi kết quả task |

### 12.3. Ma trận kiểm thử tối thiểu

- Không actor, không việc, bình đầy, bình rỗng.
- Luống đúng biên cảm nhận và sát ngoài biên.
- Hai việc bằng khoảng cách; đảo thứ tự mảng.
- Luống hoàn thành/đổi generation sau quan sát.
- Hai NPC cùng chọn một đơn vị việc.
- Lặp cùng lệnh trong tick, lệnh tick/cảnh cũ.
- Bị tắt khi nghỉ hoặc đang đi.
- Đường bị chặn: không đi xuyên, không tuyên bố tìm được đường.
- Đổi cảnh khi còn goal.
- Chuỗi dài tìm nước âm, điểm tự tăng, goal không còn chủ.
- Tích hợp engine: physics/animation/render ở nhiều nhịp.
- Trải nghiệm: người chơi có nhận ra chờ và lý do đổi việc không?

Test số học có thể chứng minh không trừ hai nước trong tick. Nó không chứng minh biểu tượng chờ đủ dễ thấy hay đối thủ tạo cảm giác công bằng. Hai loại kiểm tra cần cùng tồn tại.

## 13. Bài thực hành

Mỗi bài độc lập trừ khi nêu rõ. Dùng đúng luật chương trình, không cộng dồn thay đổi từ bài trước.

### Bài 1 — Chọn việc và giữ cam kết

World mới: actor `a` ở `(2,1)`, `water = 1`; luống `amber` ở `(1,1)` và `birch` ở `(3,1)`, mỗi luống `need = 1`, generation 1. Không tường, tick 0.

Ba ca riêng:

1. Brain mới chưa có goal.
2. Brain thuộc epoch 1, giữ `{id:"birch", gen:1}`.
3. Như ca 2 nhưng `birch.need = 0` trước quan sát.

Ghi goal, mode, ô trong lệnh `MOVE` ở mỗi ca. Giải thích tại sao không phải ca nào cũng chọn `amber`.

### Bài 2 — Ý định, công việc và tài nguyên

Chạy đúng demo chín tick, không đổi dữ kiện.

1. Liệt kê tick tưới/nạp thành công của từng NPC.
2. Tính điểm, nước cuối, nhu cầu cuối bằng tay.
3. Có bao nhiêu đề nghị `WATER`? Nó có luôn bằng số thành công trong mọi cảnh không?
4. Viết hai bất biến: công việc/điểm và thu-chi nước.

Đầu ra: timeline ngắn, phương trình thu-chi, assertions phù hợp. Đừng viết “tổng nước giữ nguyên” vì trạm bổ sung nước.

### Bài 3 — Dữ kiện đổi trước khi xác nhận

World mới: `a` ở `(1,1)`, có 1 nước; luống `z` cùng ô, `need = 2`, generation 1.

Lấy lệnh từ `plan` ở tick 0, **chưa áp dụng**. Mỗi ca sau độc lập: thay world rồi gọi `apply` đúng một lần.

1. Đổi generation luống `z` thành 2.
2. Đặt `z.need = 0`.
3. Đổi generation actor `a` thành 2.
4. Tăng `world.epoch` từ 1 lên 2.

Ghi `reason`, nước, điểm, nhu cầu còn. Lệnh có quyền tự sửa generation/epoch để cố chạy tiếp không?

### Bài 4 — Không thấy không có nghĩa không tồn tại

World mới: `a` ở `(0,1)`, 1 nước; `near` ở `(3,1)`, `far` ở `(4,1)`, mỗi luống cần 1 nước; tường ở `(2,1)`.

1. `observe` trả những ID nào?
2. Chọn việc nào ở tick 0?
3. Tường có tự làm luống đó biến khỏi quan sát không?
4. Ca độc lập chỉ còn `far`: mode/ý định gì?
5. Mở rộng nào giúp xử lý việc xa mà không cho `plan` đọc lén world?

Phân biệt cảm nhận, điều hướng và khám phá; không giải thích bằng “AI chưa đủ thông minh”.

### Bài 5 — Tranh việc và biên nghỉ

Phần A: hai world độc lập đều có `a`, `b` cùng `(1,1)`, mỗi người 1 nước; `z` cùng ô, `need = 1`. Một world bắt đầu tick 0, một world tick 1. Brain mới.

- Ai được điểm ở mỗi world?
- Lý do từ chối người còn lại?
- Đảo mảng actor có làm đổi người thắng không?

Phần B độc lập: `a` và luống `z` cùng `(1,1)`, 1 nước, `z.need = 2`. World ở tick 6, brain mới; cho tưới thành công rồi `feedback`.

- `until` là bao nhiêu?
- Ở tick 7 mode gì?
- Ở tick 8 mode gì nếu không đổi gì khác?
- `apply` có cưỡng chế nghỉ như luật gameplay không?

### Bài 6 — Đặc tả fallback khi không đi được

World mới: `a` ở `(0,1)`, 1 nước; `z` ở `(1,1)`, `need = 1`; tường ở `(1,1)`.

1. Chạy ba tick bằng `step`, ghi kết quả/vị trí.
2. Bản mẫu giới hạn số lần thử hay chỉ giãn cách?
3. Thiết kế mở rộng có navigation riêng: tối đa ba lỗi tạm thời cho một đời task, sau đó chờ navigation revision đổi hoặc timeout có định nghĩa.
4. Chỉ rõ task generation, lúc reset số lần, phản hồi hủy và test callback muộn.
5. Viết tiêu chí không tuyên bố “đã đến” khi backend báo hết đường nhưng vị trí thao tác còn xa.

Không cần A*. Nộp bảng trạng thái và ít nhất bốn test; nếu viết thêm mã, phân biệt phần đã chạy với đặc tả chưa triển khai.

## 14. Đáp án gợi ý bài thực hành

<details>
<summary>Mở lời giải và giải thích sáu bài tập</summary>

### Bài 1

- Ca 1: `amber` thắng vì cùng khoảng cách 1 nhưng ID trước theo ASCII. Mode `TO_BED`, đến `(1,1)`.
- Ca 2: giữ `birch` còn hợp lệ, mode `TO_BED`, đến `(3,1)`. Cam kết xét trước tìm ứng viên gần nhất.
- Ca 3: `birch` hết nhu cầu; chọn `amber`, đến `(1,1)`.

Ca 2/3 phải đặt brain `epoch = 1` trước. Nếu để `null`, lần đầu `plan` reset goal do nhận cảnh mới; đó là bài thử khác.

### Bài 2

- `mam` tưới tick 1/7, nạp tick 4.
- `may` tưới tick 1, nạp tick 6.
- Điểm cuối `mam = 2`, `may = 1`.
- Nước cuối `mam = 1`, `may = 2`.
- Nhu cầu hai luống về 0.

Ba đề nghị `WATER` trong riêng demo đều thành công. Không suy rộng: tranh một luống thiếu 1 đơn vị có hai đề nghị nhưng một thành công.

Bất biến không phát sinh nhu cầu mới:

**Tổng điểm mới nhận + tổng nhu cầu còn = tổng nhu cầu đầu.**

Nếu có điểm lịch sử, dùng phần tăng điểm trong khoảng kiểm tra, không cộng điểm cũ.

Thu-chi:

**Nước cuối = nước đầu + tổng lượng nạp thành công − số tưới thành công.**

Demo: `3 = 2 + 4 − 3`. Không lấy số lần nạp nhân cap nếu bình có thể chưa rỗng; dùng `amount` từng kết quả.

### Bài 3

| Ca | `reason` | Nước | Điểm | Nhu cầu |
|---|---|---:|---:|---:|
| 1 | `stale-bed` | 1 | 0 | 2, trên generation mới |
| 2 | `bed-done` | 1 | 0 | 0, đã đổi trước áp dụng |
| 3 | `stale-actor` | 1 | 0 | 2 |
| 4 | `stale-clock` | 1 | 0 | 2 |

Không sửa lệnh cũ cho khớp phiên bản mới. Cần quan sát/quyết định mới đúng chủ sở hữu; nếu không, ý định cũ có thể tác động nhầm thực thể/cảnh.

Ca tìm được actor hợp lệ rồi thất bại có thể đã đánh dấu `acted`. Điều đó không mâu thuẫn với nước/điểm không đổi.

### Bài 4

1. Chỉ `near`, cách 3. `far` cách 4 bị lọc.
2. Goal `near`, mode `TO_BED`, bước đầu đến `(1,1)`.
3. Không; cảm nhận không kiểm tra che khuất.
4. Chỉ `far` thì không có việc trong view, mode `IDLE`, `WAIT` lý do `no-visible-work`.
5. Ví dụ hợp lệ: tuyến thăm điểm công khai. Khi rảnh, `EXPLORE` đi đến điểm tiếp theo rồi quan sát. Hoặc công bố bảng việc toàn nhà kính là nguồn mới, mô tả tác động tới công bằng thông tin.

Tường `(2,1)` chưa chặn bước đầu. NPC chỉ bị chặn khi muốn từ `(1,1)` vào `(2,1)`; không báo bị chặn tick 0 chỉ vì có tường trên tuyến.

### Bài 5

Phần A:

- Tick 0: `a` trước, được điểm; `b` nhận `bed-done`.
- Tick 1: `b` trước, được điểm; `a` nhận `bed-done`.
- Đảo mảng không đổi vì quyết định/phân xử đều có thứ tự rõ.

Phần B:

- Thành công tick 6 đặt `until = 8`.
- Tick 7 `WAIT` do nghỉ.
- Tick 8 bình rỗng, chưa ở trạm `(0,1)`, nên `TO_REFILL`, bước từ `(1,1)` về `(0,1)`.
- `apply` không kiểm tra `until`: quy tắc brain, không phải khóa gameplay. Nếu thời gian hồi là luật bắt buộc, world cần mốc riêng để xác nhận.

### Bài 6

- Tick 0: `MOVE:blocked`, ở `(0,1)`.
- Tick 1: `WAIT:ok`, vị trí không đổi.
- Tick 2: lại `MOVE:blocked`, vị trí không đổi.

Mẫu chỉ giãn tần suất, không giới hạn tổng lần thử hay tìm đường thay thế.

Một đặc tả mở rộng:

- `NeedPath`: yêu cầu có epoch/actor/task generation và navigation revision.
- `WaitingPath`: không phát lại mỗi frame; có deadline.
- `Following`: motor theo đường hợp lệ.
- `Backoff`: lỗi tạm, tăng bộ đếm của đời task, đợi đến mốc quy định.
- `Suspended`: sau ba lỗi, dừng việc và báo lý do; chỉ mở lại khi revision đổi hoặc mốc xét lại đã công bố.
- `Cancelled`: chặn kết quả cũ, giải phóng quyền giữ chỗ, không phát thành công.

Reset bộ đếm theo đời task hoặc chính sách phục hồi rõ ràng, không reset mỗi callback làm vô hiệu giới hạn.

Bốn test: đường thành công; ba lỗi tạm; callback thành công cũ sau hủy bị bỏ; hết đường nhưng ngoài vùng thao tác không được `Succeeded`. Nên thêm revision đổi, timeout và việc đổi generation.

“Hết đường đang theo” và “đạt điều kiện thao tác” khác nhau. Test vị trí/tương tác bằng dữ kiện thật từ motor/world.

</details>

## 15. Câu hỏi tự kiểm tra

1. Vì sao NPC không dùng học máy vẫn tạo cảm giác có mục đích?
2. Goal có thay thế sự thật hiện tại của world không?
3. Vì sao thu quyết định cả hai NPC trước khi giải quyết?
4. Mode tưới khác kết quả tưới thành công thế nào?
5. Xoay ưu tiên bảo đảm gì, không bảo đảm gì?
6. Vì sao bán kính cảm nhận, đường đi được, vị trí thao tác khác nhau?
7. Phải thay/bổ sung gì trước khi dùng trong engine?
8. Giảm tần số AI thì vì sao vẫn cần hủy/lifecycle và xác nhận gameplay đúng nhịp?

Tự giải thích bằng ca nhà kính, phân biệt sai luật với phần chủ động chưa hỗ trợ.


<details>
<summary>Mở đáp án và giải thích tám câu tự kiểm tra</summary>

1. **Hành vi có mục đích đến từ hợp đồng nhất quán, không từ tên kỹ thuật.** Luật “hết nước thì nạp, còn nước thì giữ một việc hợp lệ” nối dữ kiện, quyết định và kết quả. Người chơi đọc được mục đích khi trạng thái chờ, việc được nhận và lý do đổi ý có phản hồi tương ứng.

2. **Không.** Goal là trí nhớ về ý định, có thể lỗi thời ngay sau quan sát. Luống đã đủ nước hoặc đổi generation phải được world từ chối; giữ goal không cấp quyền trừ nước hay cộng điểm.

3. **Để không biến thứ tự cập nhật node thành lợi thế thông tin ngầm.** Cả hai quyết định từ world đầu tick, rồi phân xử theo luật công bố. Cùng thấy một việc không có nghĩa cùng được thưởng; nơi xác nhận kiểm tra lại sau từng giao dịch.

4. **Mode là đề nghị, kết quả mới là sự thật gameplay.** `WATER` có thể thất bại vì luống đã xong hoặc actor chưa ở vị trí thao tác. Chỉ `ok: true` ở giao dịch tưới mới cho phép giảm nhu cầu, trừ một nước và cộng một điểm.

5. **Xoay ưu tiên loại bỏ lợi thế cố định của ID trong ca đối xứng, không bảo đảm công bằng toàn cục.** Nước, vị trí, thời điểm và số việc còn lại vẫn khác nhau. Muốn phát biểu mạnh hơn cần chỉ số công bằng, dữ kiện và cơ chế như hàng đợi chờ riêng.

6. **Chúng thuộc ba câu hỏi khác nhau.** Bán kính quyết định dữ liệu quan sát; navigation trả tuyến khả thi; world/motor xác nhận vị trí thao tác. Luống trong bán kính 3 có thể nằm sau ô chặn; hết đường theo không tự chứng minh đã đến luống.

7. **Thay từng adapter, giữ ranh giới sở hữu.** Gắn quan sát vào truy vấn/layer phù hợp, motor vào nhịp physics, navigation vào task có hủy/token, gameplay vào nơi commit và feedback vào trình bày. Kiểm tra vật lý thật trong engine, generation do hệ spawn cấp và callback muộn; ví dụ lưới không kiểm chứng các phần đó.

8. **Vì giảm lịch suy nghĩ không làm các luật và vòng đời ngừng tồn tại.** Cảnh đóng hoặc task bị hủy phải chặn lệnh/kết quả cũ; tương tác vẫn xác nhận trên trạng thái hiện tại. Có thể phân bố quan sát/chọn việc, nhưng motor, điều kiện gameplay và clock cần nhịp, deadline cùng quyền hủy được định nghĩa riêng.

</details>

## 16. Checklist nghiệm thu

- [ ] Viết được thẻ hành vi với bắt đầu, kết thúc, thất bại và quyền ngắt; nêu rõ vai trò trợ lý hoặc bạn thi.
- [ ] Test luống đúng biên và ngoài biên chứng minh `plan` chỉ nhận view được phép, không đọc toàn world.
- [ ] Xóa/tạo lại luống hoặc đổi epoch làm goal và lệnh cũ hết hiệu lực; generation có chủ sở hữu cấp phát.
- [ ] Đảo mảng ứng viên không đổi tie-break; việc đang hợp lệ vẫn được giữ theo luật cam kết.
- [ ] Mỗi task có kết quả thành công/thất bại/hủy; callback cũ bị loại nếu bản tích hợp có bất đồng bộ.
- [ ] Tưới bị từ chối không trừ nước/cộng điểm; test thu-chi và điểm–nhu cầu đối chiếu được từ giao dịch thật.
- [ ] Thu mọi ý định trước resolve; test hai NPC cùng chọn một đơn vị việc chỉ cho đúng một kết quả thành công.
- [ ] Chỉ motor sở hữu vị trí; navigation đề xuất tuyến và animation/feedback chỉ đọc trạng thái được giao.
- [ ] Trace phân biệt `IDLE`, nghỉ, bị chặn và bị tắt, kèm tick, goal cùng lý do kết quả.
- [ ] Chạy ca không việc, hết nước, tường, việc đổi generation, lệnh lặp và đổi cảnh; không báo hoàn tất cho phần chưa hỗ trợ.
- [ ] Tách số assertions khỏi benchmark; nghiệm thu tính dễ đọc/công bằng bằng kiểm tra trải nghiệm riêng khi có bản engine.
- [ ] Công bố chưa có khám phá, tìm đường, đám đông, đa nhịp, mạng hoặc lưu bền; nếu cần thì bổ sung hợp đồng và test trước khi mở phạm vi.

Nếu còn ô chưa đạt, nêu phạm vi nguyên mẫu thay vì che bằng nhãn “AI thông minh”.

## 17. Tài liệu tham khảo

Các nguồn được đối chiếu khi viết bài. Chúng hỗ trợ khái niệm engine và điểm tích hợp, không xác nhận số liệu nhà kính, thuật toán lưới, lịch xoay hay kết quả kiểm thử tự xây dựng. Chọn đúng phiên bản engine/package; tài liệu trực tuyến có thể thay đổi.

1. [Epic Games — Behavior Tree Overview](https://dev.epicgames.com/documentation/en-us/unreal-engine/behavior-tree-in-unreal-engine---overview): logic cây, Blackboard và đặc tính theo sự kiện của Unreal; không cần triển khai cây để hoàn thành bài.
2. [Epic Games — AI Debugging](https://dev.epicgames.com/documentation/en-us/unreal-engine/ai-debugging-in-unreal-engine): quan sát controller, task, nhánh cây và dữ liệu Blackboard.
3. [Godot 4.5 — Using NavigationAgents](https://docs.godotengine.org/en/4.5/tutorials/navigation/navigation_using_navigationagents.html): tìm/theo đường, tránh nhau và trách nhiệm di chuyển node cha.
4. [Godot 4.5 — Optimizing Navigation Performance](https://docs.godotengine.org/en/4.5/tutorials/navigation/navigation_optimizing_performance.html): giảm truy vấn/reset đường dư thừa, phân bố lịch cập nhật.
5. [Godot 4.5 — Idle and Physics Processing](https://docs.godotengine.org/en/4.5/tutorials/scripting/idle_and_physics_processing.html): frame thường, nhịp vật lý và đơn vị giây của delta.
6. [Unity 6.0 — Event function execution order](https://docs.unity.com/en-us/engine/6000.0/manual/scripting/managing-update-order/execution-order): đặt quan sát, chuyển động và phản hồi đúng vòng lặp; không suy đoán thứ tự instance.
7. [Godot 4.5 — RandomNumberGenerator](https://docs.godotengine.org/en/4.5/classes/class_randomnumbergenerator.html): seed, state và giới hạn khi dựa vào thuật toán engine để tái hiện.
