# Thiết kế chế độ hợp tác và đối kháng trên cùng thiết bị

> **Trọng tâm bài học:** Thiết kế hợp tác và đối kháng cục bộ bằng các hợp đồng rõ ràng về mục tiêu, quyền điều khiển và phân xử đồng thời. **Nguyên tắc cốt lõi:** Giữ một nguồn sự thật cho vòng chơi, nhưng tách quyền điều khiển, thông tin cá nhân và điều kiện kết quả. Đổi từ hợp tác sang đối kháng là đổi hợp đồng trải nghiệm, không chỉ đổi màu bảng điểm.

## Mục tiêu học tập

- Phân biệt chơi chung máy, dùng chung màn hình, chia màn hình và thay phiên.
- Viết điều kiện bắt đầu, kết thúc, hòa và gián đoạn cho một vòng hợp tác hoặc đối kháng.
- Tách thiết bị đầu vào, chỗ người chơi, nhân vật và hồ sơ tiến trình.
- Giải thích vì sao callback đến trước không nên tự động quyết định ai lấy tài nguyên trước.
- Kiểm chứng nguồn tài nguyên hữu hạn và kết quả vòng chơi bằng một mô hình tất định.
- Lập danh sách những điều vẫn phải thử trên engine, thiết bị thật và với người chơi thật.

Hai nhân vật cùng xuất hiện trên một màn hình chưa tạo thành một chế độ nhiều người hoàn chỉnh. Người chơi còn cần biết mình đang điều khiển ai, điều gì được tính là thành công, ai được quyền tạm dừng, hai thao tác đồng thời được xử lý thế nào và kết quả thuộc về cả nhóm hay từng người.

Bài này xây dựng hai chế độ từ cùng một trò chơi nhà kính không có bạo lực: hai người thu các gói hạt giống ở hai khay. Một chế độ yêu cầu cả nhóm thu đủ; chế độ còn lại so sánh số gói mỗi người đã thu. Mô hình chạy hoàn toàn trong một tiến trình, không dùng mạng, tài khoản thật, thanh toán hay phần cứng điều khiển thật.

## 1. Bối cảnh và kiến thức đầu vào

Kiến thức cần có: biến và cấu trúc dữ liệu, vòng lặp cập nhật, sự kiện đầu vào, điều kiện chuyển trạng thái và khái niệm snapshot. JavaScript ở ví dụ dùng class, field riêng tư, `structuredClone` và `Object.freeze`. Có thể chạy nguyên khối với Node.js 22; không cần thư viện ngoài.

Bốn tick trong chương trình là bốn bước quyết định trừu tượng để nhìn rõ quy tắc. Chúng **không phải** đề xuất một vòng chơi thực dài bốn khung hình, bốn giây hay một tốc độ bấm cụ thể.

## 2. Bốn câu hỏi phải trả lời trước khi thêm người chơi

### 2.1 Ai cùng chơi và cùng nhìn thấy gì?

“Cùng thiết bị” ở đây nghĩa là cùng một máy chạy trò chơi. Hai người có thể dùng hai tay cầm, bàn phím cộng tay cầm, hoặc những vùng phím được thiết kế riêng trên một bàn phím.

Một máy có thể phục vụ:

| Cách tổ chức | Điểm mạnh | Ràng buộc cần thiết kế |
|---|---|---|
| Chung thế giới và chung camera | Dễ quan sát, ít vùng giao diện | Khoảng cách giữa người chơi, ai kéo camera |
| Chung thế giới, chia màn hình | Mỗi người có góc nhìn riêng | Diện tích hiển thị và chi phí dựng hình |
| Cùng màn hình, các vùng chơi riêng | So sánh dễ, ít tranh chấp di chuyển | Cân xứng thông tin và kích thước vùng |
| Thay phiên trên cùng thiết bị | Ít yêu cầu thao tác đồng thời | Chuyển lượt, riêng tư thông tin, chờ đợi |

Chia màn hình không tự tạo hai bản mô phỏng độc lập. Hai camera có thể đọc cùng một thế giới. Ngược lại, hai cửa sổ hiển thị giống nhau chưa chứng minh chúng dùng chung một trạng thái.

Godot mô tả Viewport/SubViewport như các bề mặt dựng hình và nêu riêng việc phân phối đầu vào. Vì vậy, thiết kế camera và thiết kế quyền nhận input cần được kiểm tra riêng, không suy từ số camera. [Godot 4.5: Using Viewports](https://docs.godotengine.org/en/4.5/tutorials/rendering/viewports.html)

### 2.2 Người chơi đang cùng tối ưu điều gì?

Trong hợp tác, một mục tiêu chung có thể là “thu đủ sáu gói trước khi hết lượt”. Tuy nhiên, nếu cả hai chỉ làm hai việc tách rời hoàn toàn, cảm giác hợp tác có thể rất yếu.

Có thể tạo phối hợp bằng:

- Một người mở đường, người kia chuyển vật phẩm.
- Hai người chọn các khay khác nhau để tránh chờ cùng một tài nguyên.
- Cùng trao đổi thứ tự làm việc, nhưng không ép một người luôn giữ vai phụ.
- Một người cần hỗ trợ trong khi người còn lại vẫn có lựa chọn có ý nghĩa.

Trong đối kháng không bạo lực, mục tiêu có thể là thu nhiều hạt hơn. Cần xác định họ tranh cùng nguồn, làm trên hai nguồn tương đương hay thi theo lượt trên cùng một thử thách.

Không có một cách nào luôn tốt nhất. Nguồn chung tạo tương tác trực tiếp nhưng làm tranh chấp rõ hơn. Khu vực riêng giảm va chạm nhưng dễ biến thành hai trò chơi đơn đặt cạnh nhau. Sự lựa chọn phải phục vụ trải nghiệm mong muốn.

### 2.3 Ai được tác động vào phần nào?

Không để mọi script người chơi đọc cùng một action toàn cục rồi cùng sửa thế giới. Một lần bấm có thể khiến cả P1 và P2 hành động.

Cần có tuyến rõ ràng:

```mermaid
flowchart TD
    D["Sự kiện từ thiết bị cục bộ"] --> R["Bộ định tuyến input"]
    R --> P1["Ý định của chỗ P1"]
    R --> P2["Ý định của chỗ P2"]
    P1 --> Q["Tập ý định cho cùng một tick"]
    P2 --> Q
    Q --> V{"Đúng vòng, ngữ cảnh và thứ tự?"}
    V -->|Không| I["Bỏ ý định cũ và ghi lý do"]
    V -->|Có| C["Phân xử tranh chấp theo luật"]
    C --> W["Công bố trạng thái vòng chơi"]
    W --> H["HUD chung và phần thông tin riêng"]
    W --> E{"Đã kết thúc?"}
    E -->|Chưa| Q
    E -->|Rồi| S["Chốt kết quả một lần"]
```

Đầu vào là **ý định**. “P1 muốn thu ở A” không đồng nghĩa “P1 đã thu được”. Chỉ bộ luật sau phân xử mới tạo sự thật “P1 thu một gói”.

### 2.4 Khi một người không thể tiếp tục thì sao?

Cần chọn chính sách trước khi có lỗi:

- Mất kết nối tay cầm có đóng băng vòng chơi không?
- Nếu một người rời, vòng hợp tác có cho người còn lại tiếp tục với luật mới không?
- Một vòng đối kháng gián đoạn được giữ nguyên, hủy kết quả hay xử theo quy định đã thông báo?
- Có thể vào giữa vòng không, hay chỉ ở phòng chờ?

Bài chọn roster hai người cố định trong một vòng. Thêm người, rời vòng, đổi thiết bị và tái kết nối thuộc bộ điều phối phiên; chương trình số học không tự giải quyết các việc đó.

Gián đoạn kỹ thuật không được tùy tiện ghi thành “thua”. Nếu muốn cho tiếp tục một mình, cần xác định lại mục tiêu, nguồn lực và ý nghĩa kết quả; không âm thầm thay đổi điều kiện khi một người đang mất khả năng thao tác.

## 3. Viết hợp đồng chế độ thành dữ liệu có thể kiểm tra

Hai chế độ nên chia sẻ những quy tắc vật lý hoặc giao dịch giống nhau khi có thể, nhưng không dùng cùng một điều kiện kết quả rồi chỉ thay nhãn.

| Thành phần | Hợp tác của bài | Đối kháng của bài |
|---|---|---|
| Người tham gia | P1, P2, đã xác nhận cấu hình | P1, P2, đã xác nhận cấu hình |
| Nguồn tài nguyên | Khay A có 3, B có 3 | Giống hệt |
| Một lần thu hợp lệ | Trừ 1 khỏi khay, cộng 1 vào số đã thu của người thắng phân xử | Giống hệt |
| Giới hạn mỗi khay | Tối đa 1 gói mỗi tick | Giống hệt |
| Đích | Tổng cả nhóm bằng 6 | Số cá nhân lớn hơn khi chốt vòng |
| Thời điểm chốt | Hết sạch hai khay hoặc đủ 4 tick | Giống hệt |
| Hòa | Không cần chọn người thắng | Cho phép `TIE` |
| Thống kê cá nhân | Thông tin thao tác trong mô hình | Dùng để quyết định kết quả |
| Tiến trình lưu bền | Chưa được chương trình ghi | Chưa được chương trình ghi |

Ở hợp tác, có thể giữ số lượng từng người để debug hoặc đưa phản hồi, nhưng không nhất thiết xếp hạng “ai có ích hơn”. Một trò chơi hoàn chỉnh có hỗ trợ, dẫn đường hoặc giải thích cho bạn chơi; các đóng góp đó không xuất hiện trong bộ đếm thu hạt.

Một hợp đồng nên có thêm:

- `modeId` và phiên bản luật.
- Roster/chỗ chơi và chính sách khách.
- Mức hỗ trợ, cách nhập liệu thay thế và giới hạn thời gian.
- Chính sách hòa, rời vòng và hủy vòng.
- Đầu ra được phép ghi vào tiến trình chung/cá nhân.
- Những thay đổi bắt buộc mọi người xác nhận lại.

Đổi mục tiêu từ 6 xuống 4 sau khi một người đã bấm sẵn sàng phải làm mất hiệu lực xác nhận cũ. Không thể coi sự đồng ý với cấu hình cũ là sự đồng ý với cấu hình mới.

Trong mã mẫu, `agreed` chỉ là dữ kiện bộ điều phối đã kiểm tra. Nó không chứng minh có hai con người thật, không xác minh tài khoản và không thay thế giao diện đồng ý.

## 4. Tách định danh để không nhầm thiết bị với con người

Có ít nhất bốn lớp khác nhau:

| Lớp | Ví dụ | Có giữ nguyên khi đổi tay cầm không? |
|---|---|---|
| Thiết bị/nguồn input | Tay cầm hiện được hệ thống đánh số 8 | Không nên mặc định |
| Chỗ tham gia phiên | `P2` | Thường giữ theo chính sách phiên |
| Nhân vật trong vòng | Robot số 2 | Có thể giữ hoặc đổi ở phòng chờ |
| Hồ sơ tiến trình | Khách hoặc hồ sơ được chọn | Phải có quy tắc riêng |

Số thiết bị không phải định danh con người. P2 cắm lại tay cầm không có nghĩa điểm của P2 được chuyển cho P1. Người thứ hai chọn nhân vật giống người thứ nhất cũng không có nghĩa họ sở hữu cùng một object runtime.

Mẫu giữ hai chỗ `P1/P2` và một thế hệ tuyến input `binding`. Giá trị này là một phần ngữ cảnh do bộ điều phối tạo, không phải chữ ký bảo mật. Khi triển khai đổi thiết bị, cần tăng thế hệ phù hợp và đóng dấu nó **lúc input vào hàng đợi**, không đoán lại khi lấy input ra.

Trong Unity Input System, `PlayerInput` cung cấp hành động và thiết bị ghép cho người chơi; `PlayerInputManager` quản lý việc tham gia/rời. Đây là điểm tích hợp cho adapter, không tự quyết định điểm số hay hồ sơ lưu của trò chơi. [Unity: PlayerInput](https://docs.unity3d.com/Packages/com.unity.inputsystem@1.14/api/UnityEngine.InputSystem.PlayerInput.html), [Unity: PlayerInputManager](https://docs.unity3d.com/Packages/com.unity.inputsystem@1.14/api/UnityEngine.InputSystem.PlayerInputManager.html)

Nếu chia một bàn phím cho hai người, “một thiết bị chỉ thuộc một người” không còn đủ. Cần phân vùng phím hoặc gán theo control cụ thể. Việc nhấn đồng thời nhiều phím còn phụ thuộc phần cứng; kiểm thử bằng intent tổng hợp không chứng minh bàn phím thật nhận được mọi tổ hợp.

## 5. Phân xử hành động đồng thời mà không phụ thuộc callback

### 5.1 Chốt cùng một tập ý định

Giả sử A còn ba gói. P1 và P2 cùng muốn thu ở A.

Cách dễ sai:

1. Callback của P1 chạy trước và trừ kho.
2. Callback của P2 chạy sau thấy kho còn.
3. Mỗi script đều coi mình có quyền thu trong cùng tick.
4. Một giới hạn “mỗi khay chỉ phát một gói/tick” đã bị bỏ qua.

Một cách dễ sai khác là luôn duyệt mảng `players[0]` trước. Khi chỉ còn một gói, P1 có thể luôn nhận được vì vị trí trong mảng, không vì quy tắc đã công bố.

Bài dùng mô hình:

1. Thu ý định vào batch của một tick.
2. Kiểm tra cấu trúc toàn bộ batch trước khi thay trạng thái.
3. Loại input không còn đúng vòng/ngữ cảnh.
4. Gom các ý định hợp lệ theo khay.
5. Phân xử từ cùng snapshot đầu tick.
6. Công bố snapshot mới và các sự kiện đã xác nhận.

Trước một tick, tối đa mỗi người có một ý định thu. Nếu có hai ý định cho cùng người trong batch, chương trình từ chối cả batch vì chưa có quy tắc rõ ràng để chọn. Adapter phải quyết định cách gom input trước đó; không để “phần tử cuối thắng” vô tình thành luật.

### 5.2 Quy tắc ưu tiên của ví dụ

Mỗi khay có một con trỏ ưu tiên:

- Vòng số lẻ: A ưu tiên P1, B ưu tiên P2.
- Vòng số chẵn: A ưu tiên P2, B ưu tiên P1.
- Có đúng một người yêu cầu một khay còn hàng: người đó nhận một gói.
- Hai người yêu cầu cùng khay còn hàng: con trỏ chọn một người, sau đó đổi sang người kia.
- Khay hết hàng: không ai được cộng điểm và con trỏ không đổi.

Đổi thứ tự hai callback trong batch không đổi trạng thái kết quả.

Quy tắc này chống thiên lệch do thứ tự duyệt; nó **không chứng minh** mọi chiến lược hay vị trí đều công bằng. Một nguồn chỉ có ba gói sẽ không chia đều tuyệt đối trong một vòng. Đảo ưu tiên ở vòng sau chỉ giải quyết một phần thiên lệch lặp lại theo chỗ chơi.

Để đánh giá trải nghiệm, còn phải quan sát cơ hội tiếp cận khay, thông tin được thấy, khả năng nhập liệu và mức dễ hiểu của phản hồi. Các yếu tố đó không nằm trong bài kiểm tra số học.

### 5.3 Trường hợp không cần tranh cùng tài nguyên

Có thể chọn một thiết kế khác:

- Hai khay riêng giống nhau, chấm theo thời gian.
- Hai lượt trên cùng bố cục, đổi thứ tự lượt.
- Thu chung rồi chia điểm cá nhân theo một luật độc lập.
- Mỗi người đảm nhiệm một công đoạn nhưng được đổi vai.

Không nên giữ cơ chế tranh chấp nếu nó không phục vụ trải nghiệm. Trong hợp tác, việc cùng bấm vào một khay bị lãng phí có thể tạo trao đổi vui, nhưng cũng có thể khiến một người cảm thấy mình bị người kia chặn. Hãy kiểm tra hành vi đó thay vì coi nó mặc nhiên là “độ sâu”.

## 6. Sản phẩm mẫu: hai chế độ nhà kính từ cùng một bộ luật

Sản phẩm đầu-cuối là lớp `GardenRound`, bộ tạo `intent`, trace kiểm chứng và JSON kết quả chạy độc lập ở mục 7. Với đầu vào cụ thể dưới đây, cùng một bộ phân xử phải tạo đúng kết quả `COOP` hoặc `CONTEST`, không cần renderer hay thiết bị. Nghiệm thu bằng snapshot kho/điểm, lý do chốt và outcome: chia khay ba tick cho `SUCCESS`, còn trace tranh cùng khay bốn tick cho `RETRY` hoặc `TIE` tùy mode. Các lựa chọn kiến trúc ở mục 6.3 và các nhánh lỗi ở mục 6.4 là một phần của sản phẩm, không phải yêu cầu tích hợp đã hoàn thành.

### 6.1 Dữ kiện đầy đủ

- Hai người `P1` và `P2`, không thêm người giữa vòng.
- Hai khay `A/B`, mỗi khay khởi đầu với 3 gói.
- Thu một gói là hành động tức thời trong tick trừu tượng.
- Một khay phát tối đa một gói/tick; hai khay khác nhau có thể cùng phát.
- Mỗi người gửi tối đa một ý định/tick, hoặc không gửi.
- Vòng chốt khi tổng đã thu bằng 6 hoặc khi tick thứ 4 đã được xử lý.
- Hành động ở tick thứ 4 vẫn được giải quyết rồi mới chốt.
- Trong `COOP`, tổng bằng 6 là `SUCCESS`; hết giới hạn mà chưa đủ là `RETRY`.
- Trong `CONTEST`, số cao hơn thắng, bằng nhau là `TIE`.
- Tạm dừng không tăng tick và không cho gameplay tiếp tục.
- Mô hình không có di chuyển, va chạm, hồi nguồn, mạng hoặc lưu bền.

### 6.2 Hai trace đối chiếu

**Phối hợp chia khay:** P1 chọn A, P2 chọn B trong ba tick.

| Sau tick | Kho A/B | Số P1/P2 | Tổng | Kết quả hợp tác |
|---|---|---|---|---|
| 0 | 3 / 3 | 0 / 0 | 0 | Chưa chốt |
| 1 | 2 / 2 | 1 / 1 | 2 | Chưa chốt |
| 2 | 1 / 1 | 2 / 2 | 4 | Chưa chốt |
| 3 | 0 / 0 | 3 / 3 | 6 | `SUCCESS` |

**Cùng chọn một khay:** cả hai chọn A hai tick, rồi cùng chọn B hai tick, vòng 1.

| Tick | Khay được chọn | Người nhận | Kho A/B sau tick | Số P1/P2 |
|---|---|---|---|---|
| 1 | A / A | P1 | 2 / 3 | 1 / 0 |
| 2 | A / A | P2 | 1 / 3 | 1 / 1 |
| 3 | B / B | P2 | 1 / 2 | 1 / 2 |
| 4 | B / B | P1 | 1 / 1 | 2 / 2 |

Cùng trace thứ hai, chế độ hợp tác cho `RETRY` vì mới thu 4/6. Chế độ đối kháng cho `TIE` vì hai người cùng có 2. Không có dữ liệu nào trong trace chứng minh người chơi thật thấy vui hoặc công bằng.

### 6.3 Vì sao chọn kiến trúc này?

1. **Một nguồn trạng thái:** không có hai script riêng cùng trừ kho, giúp bảo toàn gói hạt.
2. **Hành động qua batch:** sự nhanh/chậm của callback không làm đổi người nhận trong cùng tập ý định.
3. **Luật kết quả riêng:** cùng một lượng đã thu được diễn giải đúng theo mục tiêu hợp tác hoặc đối kháng.
4. **Snapshot rời:** giao diện không thể sửa kho bằng cách thay giá trị trong object nó đang giữ.
5. **Chặn input cũ:** vòng, ngữ cảnh và sequence tránh sử dụng lại thao tác đã mất hiệu lực.
6. **Không tích hợp mọi thứ:** lobby, thiết bị và renderer được nêu như adapter cần kiểm tra, thay vì giả vờ một script số học đã giải quyết chúng.

### 6.4 Những nhánh phải có chính sách

- Batch sai cấu trúc: từ chối nguyên batch, không tăng tick; đây là lỗi hợp đồng phần mềm.
- Ý định đúng cấu trúc nhưng cũ: bỏ ý định, ghi lý do; tick mô phỏng vẫn tiến vì vòng đang chạy.
- Không có ý định: tick vẫn tiến và có thể hết giới hạn.
- Tạm dừng: không có tick gameplay, input không được tiêu thụ thành hành động.
- Khay rỗng: trả `EMPTY`, không giữ một “lệnh chờ lấy hàng”.
- Đã chốt: không cộng thêm và không chốt kết quả lần hai.

Phân biệt lỗi batch với input cũ giúp không biến mọi trạng thái trễ thành ngoại lệ phá vòng cập nhật. Tuy vậy, không dùng việc từ chối batch như một nút tạm dừng cho người chơi; adapter phải luôn tạo batch đúng cấu trúc.

## 7. Ví dụ JavaScript chạy độc lập

Sao chép nguyên khối vào một tệp thử riêng rồi chạy `node`. Đoạn cuối là các assertion, không phải phần gameplay bắt buộc. Không cần engine hoặc tài nguyên đồ họa.

```javascript
"use strict";
const P = Object.freeze(["P1", "P2"]);
const TARGETS = Object.freeze(["A", "B"]);
const MODES = Object.freeze(["COOP", "CONTEST"]);
const clone = value => structuredClone(value);

function demand(ok, why) {
  if (!ok) throw new Error(why);
}
function uint(value, name, min = 0) {
  demand(Number.isSafeInteger(value) && value >= min, name);
}
function freezeTree(value) {
  if (value && typeof value === "object" && !Object.isFrozen(value)) {
    for (const item of Object.values(value)) freezeTree(item);
    Object.freeze(value);
  }
  return value;
}
function validateIntent(e) {
  const keys = ["binding", "context", "match", "p", "plot", "round", "seq", "tick"];
  demand(e && Object.getPrototypeOf(e) === Object.prototype, "intent object");
  demand(Object.keys(e).sort().join("|") === keys.join("|"), "intent fields");
  demand(P.includes(e.p) && TARGETS.includes(e.plot), "player/plot");
  demand(typeof e.match === "string" && e.match.length <= 64, "match");
  for (const k of ["binding", "context", "round", "seq", "tick"]) uint(e[k], k, 1);
}

class GardenRound {
  #state;
  constructor({ match, round = 1, mode, agreed }) {
    demand(typeof match === "string" && /^[a-z0-9-]{1,64}$/.test(match), "match id");
    uint(round, "round", 1);
    demand(MODES.includes(mode), "mode");
    demand(Array.isArray(agreed) &&
      agreed.length === 2 && agreed[0] === "P1" && agreed[1] === "P2", "two ready slots");
    const first = round % 2 === 1 ? "P1" : "P2";
    const other = first === "P1" ? "P2" : "P1";
    this.#state = freezeTree({
      match, round, mode, phase: "RUNNING", tick: 0, context: 1,
      binding: { P1: 1, P2: 1 }, lastSeq: { P1: 0, P2: 0 },
      score: { P1: 0, P2: 0 }, stock: { A: 3, B: 3 },
      priority: { A: first, B: other }, pauseOwner: null, result: null
    });
  }
  snapshot() { return clone(this.#state); }
  pause(p) {
    demand(P.includes(p) && this.#state.phase === "RUNNING", "pause");
    const n = this.snapshot();
    n.phase = "PAUSED";
    n.pauseOwner = p;
    n.context += 1;
    this.#state = freezeTree(n);
  }
  resume(p) {
    demand(P.includes(p) && this.#state.phase === "PAUSED" &&
      this.#state.pauseOwner === p, "resume owner");
    const n = this.snapshot();
    n.phase = "RUNNING";
    n.pauseOwner = null;
    n.context += 1;
    this.#state = freezeTree(n);
  }
  runTick(batch) {
    const s = this.#state;
    if (s.phase !== "RUNNING") {
      return { blocked: true, facts: [], ignored: [], state: this.snapshot() };
    }
    demand(Array.isArray(batch) && batch.length <= 2, "batch size");
    const seen = new Set();
    for (const e of batch) {
      validateIntent(e);
      demand(!seen.has(e.p), "one intent per player per tick");
      seen.add(e.p);
    }
    const n = this.snapshot();
    const facts = [], ignored = [], accepted = [];
    for (const e of batch) {
      let reason = null;
      if (e.match !== s.match || e.round !== s.round) reason = "OLD_ROUND";
      else if (e.context !== s.context || e.binding !== s.binding[e.p]) reason = "OLD_ROUTE";
      else if (e.tick !== s.tick + 1) reason = "WRONG_TICK";
      else if (e.seq <= s.lastSeq[e.p]) reason = "OLD_SEQUENCE";
      if (reason) {
        ignored.push({ p: e.p, reason });
      } else {
        n.lastSeq[e.p] = e.seq;
        accepted.push(e);
      }
    }
    n.tick += 1;
    for (const plot of TARGETS) {
      const people = accepted.filter(e => e.plot === plot)
        .map(e => e.p).sort();
      if (people.length === 0) continue;
      if (n.stock[plot] === 0) {
        for (const p of people) facts.push({ tick: n.tick, p, plot, kind: "EMPTY" });
        continue;
      }
      const winner = people.length === 1 ? people[0] : n.priority[plot];
      n.stock[plot] -= 1;
      n.score[winner] += 1;
      facts.push({
        tick: n.tick, p: winner, plot, kind: "COLLECTED",
        id: n.match + ":" + n.round + ":" + n.tick + ":" + plot
      });
      for (const p of people) {
        if (p !== winner) facts.push({ tick: n.tick, p, plot, kind: "CONTESTED" });
      }
      if (people.length === 2) n.priority[plot] = winner === "P1" ? "P2" : "P1";
    }
    const team = n.score.P1 + n.score.P2;
    if (team === 6 || n.tick === 4) {
      n.phase = "FINISHED";
      n.result = {
        mode: n.mode, reason: team === 6 ? "ALL_COLLECTED" : "TIME_LIMIT",
        tick: n.tick, team, score: clone(n.score),
        outcome: n.mode === "COOP" ? (team === 6 ? "SUCCESS" : "RETRY")
          : n.score.P1 === n.score.P2 ? "TIE"
          : n.score.P1 > n.score.P2 ? "P1" : "P2"
      };
    }
    demand(team + n.stock.A + n.stock.B === 6, "conservation");
    demand(n.stock.A >= 0 && n.stock.B >= 0 && n.tick <= 4, "bounds");
    this.#state = freezeTree(n);
    return {
      blocked: false, facts: clone(facts), ignored: clone(ignored),
      state: this.snapshot()
    };
  }
}

function fresh(mode = "COOP", round = 1, match = "garden-demo") {
  return new GardenRound({ match, round, mode, agreed: ["P1", "P2"] });
}
// Đại diện cho intent đã được adapter đóng dấu khi đưa vào hàng đợi.
function intent(g, p, plot, overrides = {}) {
  const s = g.snapshot();
  return {
    match: s.match, round: s.round, context: s.context,
    binding: s.binding[p], tick: s.tick + 1,
    seq: s.lastSeq[p] + 1, p, plot, ...overrides
  };
}
let checks = 0;
function check(ok, name) {
  checks += 1;
  if (!ok) throw new Error("FAIL: " + name);
}
function same(a, b, name) {
  check(JSON.stringify(a) === JSON.stringify(b), name);
}
function throws(fn, name) {
  let rejected = false;
  try { fn(); } catch { rejected = true; }
  check(rejected, name);
}
function splitTick(g) {
  return g.runTick([intent(g, "P1", "A"), intent(g, "P2", "B")]);
}
const coop = fresh();
for (let i = 0; i < 3; i += 1) splitTick(coop);
same(coop.snapshot().result, {
  mode: "COOP", reason: "ALL_COLLECTED", tick: 3,
  team: 6, score: { P1: 3, P2: 3 }, outcome: "SUCCESS"
}, "cooperative result");
const afterFinish = coop.snapshot();
check(coop.runTick([]).blocked, "finished rejects play");
same(coop.snapshot(), afterFinish, "finished immutable");

const conflict = fresh("CONTEST");
for (const target of ["A", "A", "B", "B"]) {
  conflict.runTick([intent(conflict, "P2", target), intent(conflict, "P1", target)]);
}
same(conflict.snapshot().result, {
  mode: "CONTEST", reason: "TIME_LIMIT", tick: 4,
  team: 4, score: { P1: 2, P2: 2 }, outcome: "TIE"
}, "contested trace");

const idle = fresh();
for (let i = 0; i < 4; i += 1) idle.runTick([]);
check(idle.snapshot().result.outcome === "RETRY", "idle is not success");

const paused = fresh();
const stale = intent(paused, "P1", "A");
paused.pause("P2");
const pausedSnapshot = paused.snapshot();
check(paused.runTick([stale]).blocked, "paused blocks");
same(paused.snapshot(), pausedSnapshot, "no paused tick");
throws(() => paused.resume("P1"), "wrong resume owner");
paused.resume("P2");
const oldRoute = paused.runTick([stale]);
same(oldRoute.ignored, [{ p: "P1", reason: "OLD_ROUTE" }], "old context");
same(oldRoute.state.score, { P1: 0, P2: 0 }, "stale never collects");

const atomic = fresh();
const before = atomic.snapshot();
throws(() => atomic.runTick([
  intent(atomic, "P1", "A"), intent(atomic, "P1", "B")
]), "ambiguous duplicate");
same(atomic.snapshot(), before, "invalid batch atomic");
throws(() => atomic.runTick([intent(atomic, "P1", "A", { seq: NaN })]), "NaN");
same(atomic.snapshot(), before, "bad number atomic");
throws(() => atomic.runTick([intent(atomic, "P1", "A", { surprise: true })]), "unknown field");
same(atomic.snapshot(), before, "unknown field atomic");
const snapshot = atomic.snapshot();
snapshot.stock.A = 99;
check(atomic.snapshot().stock.A === 3, "snapshot is detached");

const replay = fresh();
const old = intent(replay, "P1", "A");
replay.runTick([old]);
const replayed = replay.runTick([{ ...old, tick: 2 }]);
same(replayed.ignored, [{ p: "P1", reason: "OLD_SEQUENCE" }], "sequence dedup");
check(replayed.state.score.P1 === 1, "sequence not rewarded twice");
const oldRound = fresh("COOP", 2);
check(oldRound.runTick([old]).ignored[0].reason === "OLD_ROUND", "round isolation");
const oldMatch = fresh("COOP", 1, "another-garden");
check(oldMatch.runTick([old]).ignored[0].reason === "OLD_ROUND", "match isolation");
throws(() => new GardenRound({
  match: "x", mode: "COOP", agreed: ["P1"]
}), "not both ready");

const actions = [null, "A", "B"];
for (const mode of MODES) {
  for (const round of [1, 2]) {
    for (let script = 0; script < 729; script += 1) {
      const left = fresh(mode, round);
      const right = fresh(mode, round);
      let digits = script;
      for (let t = 0; t < 3; t += 1) {
        const frame = digits % 9;
        digits = Math.floor(digits / 9);
        const chosen = [actions[frame % 3], actions[Math.floor(frame / 3)]];
        const a = [], b = [];
        for (let j = 0; j < 2; j += 1) {
          if (chosen[j] !== null) {
            a.push(intent(left, P[j], chosen[j]));
            b.push(intent(right, P[j], chosen[j]));
          }
        }
        left.runTick(a);
        right.runTick(b.reverse());
        const state = left.snapshot();
        same(state, right.snapshot(), "batch order independence");
        check(state.score.P1 + state.score.P2 + state.stock.A + state.stock.B === 6,
          "script conservation");
      }
    }
  }
}
console.log(JSON.stringify({
  checks, cooperative: coop.snapshot().result, competitive: conflict.snapshot().result
}, null, 2));
```

Đầu ra của chương trình:

```json
{
  "checks": 17518,
  "cooperative": {
    "mode": "COOP",
    "reason": "ALL_COLLECTED",
    "tick": 3,
    "team": 6,
    "score": { "P1": 3, "P2": 3 },
    "outcome": "SUCCESS"
  },
  "competitive": {
    "mode": "CONTEST",
    "reason": "TIME_LIMIT",
    "tick": 4,
    "team": 4,
    "score": { "P1": 2, "P2": 2 },
    "outcome": "TIE"
  }
}
```

### 7.1 Các kiểm tra thực sự chứng minh điều gì?

Bộ duyệt dùng 9 cặp lựa chọn mỗi tick: mỗi người có ba khả năng không làm gì, A hoặc B. Nó duyệt `9^3 = 729` kịch bản ba tick, cho hai chế độ và hai tính chẵn/lẻ của số vòng.

Với mỗi kịch bản, chương trình chạy hai bản: thứ tự batch bình thường và đảo ngược. Sau mỗi tick, nó so sánh snapshot và kiểm tra bảo toàn nguồn. Đó là 2.916 cặp kịch bản ba tick. Các ca riêng kiểm tra kết thúc ở tick 3/4, pause, sequence, vòng cũ và lỗi batch.

Nó **không** duyệt mọi kịch bản bốn tick kết hợp mọi thao tác pause; không kiểm tra tay cầm thật, thứ tự callback của engine hoặc độ trễ khung hình. Số assertion lớn không mở rộng phạm vi chứng minh ra ngoài mô hình.

### 7.2 Bất biến quan trọng hơn một trace đẹp

Trong mỗi trạng thái được công bố:

```text
score.P1 + score.P2 + stock.A + stock.B = 6
stock.A >= 0
stock.B >= 0
tick <= 4
```

Khi đã `FINISHED`, mọi lần gọi `runTick` đều giữ nguyên snapshot. `result` được chốt theo trạng thái đã xác nhận, không theo số animation hoặc âm thanh đã phát.

`snapshot()` trả bản sao. Thay `snapshot.stock.A` ở phía HUD không thay trạng thái thật. `freezeTree` bảo vệ cây trạng thái bên trong; đây không phải cơ chế bảo mật chống mã tùy ý cùng tiến trình.

### 7.3 Các token không thay thế xác thực

- `match`: tên phiên cục bộ do bộ điều phối cấp và không tái sử dụng khi còn callback cũ.
- `round`: số vòng trong phiên, không bị quay lại tùy tiện.
- `context`: phiên bản ngữ cảnh nhận input; pause/resume làm nó đổi.
- `binding`: thế hệ tuyến nguồn đầu vào của từng chỗ; ví dụ giữ cố định 1.
- `seq`: thứ tự tăng của ý định đã được chấp nhận trên tuyến.
- `tick`: tick đích, phải đúng tick tiếp theo.

Bất kỳ mã nào được quyền tạo intent cũng có thể điền các field. Vì vậy chúng giải quyết tính nhất quán/lifecycle trong thiết kế cục bộ, không chứng minh danh tính hoặc chống gian lận. Khi tái kết nối thiết bị, bộ điều phối thật phải quản lý thế hệ tuyến; chương trình không có hàm tái kết nối.

Nếu hai phiên tái sử dụng cùng `match`, cùng `round` và cùng token trong khi hàng đợi cũ còn tồn tại, lớp bảo vệ mất ý nghĩa. Cần hủy hàng đợi cũ hoặc cấp định danh mới, không chỉ đặt lại số tick.

### 7.4 Sequence được tiêu thụ khi nào?

Một ý định đúng tuyến/tick và có sequence mới được ghi vào `lastSeq` trước phân xử. Nếu thua tranh chấp hoặc khay rỗng, nó vẫn đã được thử; không tự động chờ đến tick sau để thắng.

Những intent bị loại vì sai vòng/ngữ cảnh/tick hoặc sequence cũ không cập nhật `lastSeq`. Chương trình không bảo đảm mọi số sequence liên tiếp đều đến; nó chỉ yêu cầu số mới lớn hơn số đã chấp nhận.

Thiết kế này phù hợp cho thao tác thu một lần. Di chuyển liên tục, giữ nút, input buffering và hai thao tác khác nhau cùng một tick cần hợp đồng riêng, không mở rộng bằng cách thêm field tùy ý vào object hiện tại.

## 8. Từ mô hình sang vòng lặp engine

### 8.1 Giữ ranh giới ba tầng

**Adapter đầu vào** chuyển sự kiện thiết bị thành ý định có chỗ chơi và token. **Mô phỏng** phân xử và công bố trạng thái. **Trình bày** đọc snapshot và sự kiện đã xác nhận.

Trong Godot, sự kiện input có thể đi qua GUI và các callback khác nhau. Tài liệu khuyến nghị cân nhắc `_unhandled_input` cho gameplay để giao diện có cơ hội nhận trước. Do đó, nút xác nhận trong menu không nên đồng thời trở thành thao tác thu hạt trong thế giới. [Godot 4.5: Using InputEvent](https://docs.godotengine.org/en/4.5/tutorials/inputs/inputevent.html)

Không ghép thẳng mọi callback vào `runTick`. Adapter cần gom chúng theo tick của mô phỏng. Nếu game có cập nhật render và physics khác nhau, phải xác định sự kiện ở ranh giới thuộc tick nào, xử lý một lần và kiểm tra khi tốc độ khung hình đổi.

Mẫu không có đồng hồ thực. Bộ điều phối không được cho một vòng game chạy nhanh hơn chỉ vì màn hình hiển thị nhiều frame hơn.

### 8.2 Lồng ghép ở Unity mà không nhầm quyền

Một hướng tích hợp:

1. Mỗi chỗ chơi có một `PlayerInput` và bản đồ hành động tương ứng.
2. Bộ điều phối kiểm tra ghép thiết bị, roster và xác nhận luật.
3. Khi bắt đầu vòng, khóa tham gia theo chính sách đã chọn.
4. Callback tạo ý định cho đúng chỗ, không trực tiếp sửa kho.
5. Bộ luật chạy một lần ở điểm cập nhật đã thống nhất.
6. HUD và renderer đọc kết quả.

`PlayerInputManager` có API điều khiển việc tham gia và các tùy chọn chia màn hình. Cần đặt giới hạn/điều kiện tham gia theo game, không mặc định mọi thiết bị bấm nút đều được vào giữa một vòng đang chốt kết quả. [Unity: PlayerInputManager](https://docs.unity3d.com/Packages/com.unity.inputsystem@1.14/api/UnityEngine.InputSystem.PlayerInputManager.html)

Khả năng API không quyết định chính sách. Trước khi dùng, khóa phiên bản package, cấu hình control scheme và kiểm tra đúng callback/lifecycle của bản build mục tiêu.

### 8.3 Tạm dừng không chỉ là dừng đồng hồ

Mẫu cho một người sở hữu lần pause. Chỉ người đó được resume. Đây là lựa chọn tối giản, không phải tiêu chuẩn bắt buộc cho mọi trò chơi.

Một bản thực cần thêm:

- Khi người sở hữu pause mất thiết bị, ai có quyền mở lại?
- Menu hỗ trợ cho P1 có đóng băng cả P2 hay chỉ chặn P1?
- Ai được xác nhận “bỏ vòng” và có cần hỏi cả hai không?
- Lúc tiếp tục, các nút đang giữ có cần nhả ra rồi bấm mới không?
- Hiệu ứng âm thanh/camera nào dừng, hiệu ứng giao diện nào vẫn cần chạy?

Mẫu tăng `context` ở pause/resume để input xếp hàng từ ngữ cảnh cũ không tác động. Nó không mô phỏng trạng thái nút vật lý. Hàng rào nhả-nhấn và cleanup thiết bị cần được kiểm tra ở adapter.

Không áp dụng máy móc “chỉ chủ phòng được pause”. Trên cùng máy, cả hai thường cùng chịu ảnh hưởng của việc tạm dừng; có thể dùng bất kỳ người nào yêu cầu pause, rồi cho resume qua xác nhận rõ ràng của những người liên quan.

## 9. Giao diện, camera và thông tin khi mọi người ngồi cạnh nhau

### 9.1 Ai đang được chọn?

Mỗi chỗ nên có:

- Nhãn `P1/P2` hoặc tên được chọn.
- Một ký hiệu/hình dạng ngoài màu sắc.
- Vùng phản hồi riêng và lời nhắc đúng thiết bị đang gán.
- Trạng thái đã sẵn sàng/chưa sẵn sàng rõ ràng.
- Thông tin ai đang điều khiển menu chung.

Không chỉ tô P1 đỏ và P2 xanh. Nhãn chữ cùng biểu tượng giúp nhận diện khi màu khó phân biệt; nếu thông tin quan trọng phải dùng được không nhìn màn hình thì còn cần đường phi thị giác thích hợp. Hai dấu hiệu thị giác không tự đáp ứng nhu cầu đó. [Xbox XAG 103: Additional cues](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-103-additional-cues)

### 9.2 Một focus chung hay mỗi người một focus?

Phòng chờ có thể cho mỗi người chọn nhân vật riêng, nhưng một hộp thoại “thoát về màn hình chính” không nên nhận hai con trỏ mâu thuẫn mà không có chủ sở hữu.

Chọn một trong hai chính sách rõ ràng:

- Menu chung có owner; người khác vẫn có thể yêu cầu chuyển quyền hoặc đóng/hủy theo luật.
- Mỗi chỗ có miền focus riêng; các thao tác ảnh hưởng toàn phiên đi qua hộp xác nhận chung.

Focus cần nhìn thấy và không bị đưa ra phần tử ẩn/phía sau modal. Đây là kiểm tra riêng với việc định tuyến gameplay. [Xbox XAG 113: UI focus handling](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-113-ui-focus-handling)

Đường từ màn hình đầu đến tùy chọn phải sử dụng được bằng các đầu vào hỗ trợ, không buộc một người “mượn chuột của bạn” mới vào được thiết lập của mình. Cách di chuyển/chọn/quay lại nên nhất quán. [Xbox XAG 112: UI navigation](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-112-ui-navigation)

### 9.3 Cùng màn hình không có thông tin bí mật đáng tin cậy

Nếu thi đấu dựa vào lựa chọn bí mật, việc hiển thị hai menu cạnh nhau dễ làm lộ lựa chọn. Một lớp che nhỏ hoặc yêu cầu “đừng nhìn” là quy ước xã hội, không phải tính riêng tư kỹ thuật.

Có thể:

- Chọn cơ chế mọi thông tin đều công khai.
- Chọn đồng thời rồi chốt cùng lúc, nhưng vẫn thừa nhận người bên cạnh có thể thấy đầu vào.
- Dùng thay phiên với bước bàn giao rõ ràng nếu trải nghiệm phù hợp.
- Bỏ yêu cầu bí mật nếu không thể cung cấp phương án thực tế.

Bài không thêm màn hình riêng hay thiết bị phụ vì phạm vi chỉ là một mô hình cục bộ chung màn hình.

### 9.4 Camera là tài nguyên chung

Chung camera có thể khiến P1 kéo P2 ra khỏi vùng nhìn. Đẩy một người lại gần nhau, chia màn hình động hay giới hạn vùng đều có đánh đổi.

Hãy ghi luật bằng trải nghiệm người chơi:

- Có nhìn thấy trước ranh giới không?
- Khi không thể đi xa hơn, có nhãn/lý do hay chỉ bị kẹt?
- Một người có thể liên tục phá trải nghiệm của người kia bằng camera không?
- Chia màn hình có làm chữ quá nhỏ hoặc tăng chi phí render vượt ngân sách không?

Chương trình số học không có vị trí, nên không giải quyết vấn đề camera. Đừng dùng việc nó chạy 17.518 assertion làm bằng chứng cho bố cục hai người.

## 10. Kết quả vòng chơi và tiến trình thuộc về ai?

Một sự kiện kết quả nên chứa định danh phiên/vòng, phiên bản luật, roster và trạng thái đã xác nhận. Hệ thống tiến trình nhận sự kiện đó theo chính sách riêng, không cộng điểm vì màn hình kết quả vừa mở.

Có ba lớp:

1. **Trạng thái vòng:** kho, số đã thu, tick.
2. **Kết quả đã chốt:** thắng/thử lại/hòa và thống kê của vòng.
3. **Tiến trình lưu:** thành tích, mở khóa hoặc kỷ lục theo hồ sơ.

Ví dụ hợp tác có thể mở một màn chung nếu cả nhóm thành công. Nhưng cần quyết định khách có được ghi vào hồ sơ đang đăng nhập không. Không tự xem người cầm tay cầm thứ hai là một hồ sơ khác đã cho phép ghi.

Đối kháng có thể chỉ có bảng kết quả trong phiên, không cần lưu thắng thua dài hạn. Nếu có lưu, phải định danh người nhận và xử lý phát lại cùng `match/round` để không ghi hai lần.

Mã chỉ tạo `result` trong bộ nhớ. Nó không có cơ sở dữ liệu, transaction lưu bền, kiểm tra quyền hồ sơ hay chống gian lận. Ranh giới đó cần được giữ trong tài liệu tích hợp.

Đồng thời, không nên đổi chữ `RETRY` thành một nhãn phán xét khả năng của người chơi. Đây chỉ là điều kiện vòng mô hình chưa đủ sáu gói trước giới hạn. Cho phép chơi lại, đổi cấu hình hợp lệ hoặc trở về phòng chờ.

## Lỗi thường gặp và cách sửa

| Dấu hiệu | Nguyên nhân có thể kiểm tra | Cách sửa cụ thể |
|---|---|---|
| Một nút làm cả hai nhân vật thu | Cả hai cùng đọc action toàn cục không lọc chỗ | Theo dõi nguồn event → chỗ chơi → ý định; chỉ một tuyến sở hữu thao tác |
| P1 luôn thắng khi cùng lấy gói cuối | Duyệt mảng hoặc callback order quyết định | Chốt batch và luật ưu tiên công khai; thử đảo thứ tự input |
| Hợp tác thất bại dù tổng animation là sáu | Animation đang được coi là sự thật | Đọc tổng từ giao dịch `COLLECTED`/snapshot đã chốt |
| Đối kháng tự kết thúc khi người đầu đạt đích hợp tác | Hai mode dùng chung hàm mục tiêu sai | Tách hàm kết quả, giữ quy tắc tài nguyên dùng chung |
| Đang ở menu mà nhân vật vẫn hành động | Input UI không tiêu thụ hoặc ngữ cảnh cũ còn hiệu lực | Tách context; thử một nút dùng cho cả xác nhận và gameplay |
| Resume xong tự thu ngay | Nút giữ hoặc event trước pause bị dùng lại | Hủy hàng đợi cũ, token context và hàng rào nhả-nhấn ở adapter |
| Đổi tay cầm mất điểm người thứ hai | Thiết bị bị coi là hồ sơ/chỗ chơi | Giữ slot ổn định, đổi binding có thế hệ, không chuyển điểm theo device index |
| HUD đổi thì kho thật cũng đổi | Tham chiếu object trạng thái bị chia sẻ | Cấp snapshot rời/chỉ đọc, thử sửa snapshot ở phía nhận |
| Hai người đều “sẵn sàng” sau khi luật vừa đổi | Ready không gắn phiên bản cấu hình | Vô hiệu ready cũ khi đổi cấu hình ảnh hưởng vòng |
| Hết hàng nhưng lệnh cũ sau đó lại lấy được | Ý định thất bại bị giữ như hàng chờ ngầm | Tiêu thụ ý định theo hợp đồng; muốn chờ phải là action khác có UI |
| Hòa bị chọn P1 thắng | So sánh thiếu nhánh bằng nhau | Có outcome `TIE` và test điểm 2–2 |
| Một người rời bị ghi là thua kỹ năng | Lẫn gián đoạn kỹ thuật với kết quả gameplay | Chốt lý do hủy/treo vòng riêng, không tự sinh thành tích |
| Chia màn hình làm cả hai bấm cùng menu | Renderer được thêm nhưng miền input/focus vẫn chung sai | Kiểm tra từng vùng UI và owner của modal toàn phiên |
| Đảo ưu tiên một vòng được coi là chứng minh công bằng | Suy rộng từ một đối xứng hình thức | Đo riêng cơ hội tiếp cận, thiết bị, vai trò và cảm nhận thật |

Khi debug, bắt đầu từ trace ngắn gồm `match, round, context, tick, p, plot, seq, accepted/ignored, reason`. Không cần ghi danh tính thật. Phân biệt “nhận được nút” với “ý định hợp lệ” và “giao dịch thành công”.

Giới hạn kích thước trace trong bản thực. Chương trình trả fact của tick hiện tại và không tích lũy toàn bộ lịch sử vô hạn.

## Bài thực hành

Mỗi bài dưới đây dùng trạng thái mới, không nối tiếp bài trước trừ khi nói rõ. Sử dụng luật vòng 1, kho A/B đều 3, ưu tiên đầu A=P1 và B=P2.

### Bài 1. Một phần phối hợp có đủ không?

Dùng `COOP` và chạy bốn tick:

| Tick | P1 | P2 |
|---|---|---|
| 1 | A | A |
| 2 | A | A |
| 3 | A | B |
| 4 | B | B |

Lập bảng kho và số cá nhân sau từng tick. Xác định tổng, kết quả và lý do chốt. Giải thích vì sao không cộng hai gói ở tick 4 dù B còn hai gói trước phân xử.

### Bài 2. Đảo ưu tiên qua hai vòng

Dùng `CONTEST`. Ở vòng 1, cả hai cùng chọn A trong cả bốn tick. Lặp lại cùng hành vi ở vòng 2 với trạng thái mới.

Tính số cá nhân, người thắng mỗi vòng và tổng hai vòng. Kết luận nào được phép rút ra? Kết luận “thiết bị của hai người công bằng” có được chứng minh không?

### Bài 3. Ý định trước pause

Tạo một `COOP` mới:

1. Gọi `intent(g, "P1", "A")` và giữ object trả về, chưa chạy tick.
2. P2 gọi pause.
3. Thử chạy tick khi đang pause.
4. P1 thử resume.
5. P2 resume.
6. Gửi object cũ ở tick chạy đầu tiên.
7. Từ snapshot mới, tạo intent mới P1→A và chạy tick tiếp.

Ghi context, tick, điểm và lý do bỏ ở những bước liên quan. Nút giữ vật lý đã được chương trình kiểm tra chưa?

### Bài 4. Thất bại tranh chấp không phải lệnh chờ

Dùng `COOP` mới. Tick 1 cả hai chọn A, với ý định P2 có `seq=1`. P1 thắng phân xử theo ưu tiên.

Ở tick 2, gửi lại ý định P2 đó nhưng sửa `tick=2` và `plot="B"`; giữ nguyên sequence, vòng, context và binding. Tick 3 mới tạo một intent P2→B bằng helper từ snapshot hiện tại.

Tính điểm P2 và `lastSeq.P2` sau mỗi tick. Vì sao việc sửa tick không được xem như một lần bấm mới?

### Bài 5. Hai loại từ chối có tiêu tốn tick khác nhau

Tạo hai vòng mới độc lập `g1/g2`.

- `g1` nhận batch có hai intent cho P1, một chọn A và một chọn B.
- `g2` nhận đúng một intent P1→A có context sai nhưng các field khác hợp lệ.

So sánh ngoại lệ, tick, kho và phản hồi. Viết test xác nhận rằng lỗi cấu trúc không công bố trạng thái dở dang; input cũ không làm dừng đồng hồ của vòng đang chạy.

### Bài 6. Sửa đặc tả thay vì chỉ sửa chữ “hợp tác”

Một nhóm muốn bỏ tranh chấp trong chế độ hợp tác bằng cách cho mỗi khay phát tối đa hai gói/tick, nhưng vẫn giới hạn mỗi người một gói/tick. Chế độ đối kháng giữ luật cũ.

Hãy viết:

- Một trường hợp hai người cùng chọn A khi A còn 3.
- Một trường hợp hai người cùng chọn A khi A còn 1.
- Chính sách phần thiếu được công bố thế nào.
- Thay đổi nào cần trong hàm phân xử và test.
- Những gì vẫn chưa thể khẳng định về trải nghiệm hợp tác.

Đây là bài thiết kế và đặc tả, không yêu cầu sửa chương trình gốc. Chính sách của câu trả lời phải nhất quán và không tạo thêm gói.

<details>
<summary>Đáp án đối chiếu có giải thích</summary>

### Bài 1

| Sau tick | Kho A/B | Số P1/P2 | Tổng |
|---|---|---|---|
| 0 | 3 / 3 | 0 / 0 | 0 |
| 1 | 2 / 3 | 1 / 0 | 1 |
| 2 | 1 / 3 | 1 / 1 | 2 |
| 3 | 0 / 2 | 2 / 2 | 4 |
| 4 | 0 / 1 | 2 / 3 | 5 |

Tick 4 là lần tranh chấp đầu ở B nên B ưu tiên P2. Kết quả `RETRY`, `TIME_LIMIT`, `tick=4`, `team=5`. Kho còn một gói. Dù kho trước tick có hai, giới hạn thông lượng của khay là một gói/tick; tồn kho và khả năng phát trong một tick là hai đại lượng khác nhau.

### Bài 2

Vòng 1 nhận lần lượt P1, P2, P1 trong ba tick đầu; tick 4 A rỗng. Số 2–1, P1 thắng. Vòng 2 ưu tiên A đảo lại, số 1–2, P2 thắng. Tổng hai vòng mỗi người thu 3.

Kết quả chứng minh ưu tiên cố định theo chỗ đã được đảo trong hai ca giống nhau này. Nó không chứng minh thiết bị, tốc độ truy cập khay, sự dễ hiểu, mọi chiến lược hoặc người chơi thật công bằng. Không được dùng hai lần chạy số học để suy ra khả năng nhập liệu của phần cứng.

### Bài 3

Ban đầu context=1, tick=0, điểm 0–0. Pause làm context=2; `runTick` trả `blocked=true` và giữ tick=0. P1 resume gây lỗi vì không phải chủ pause; trạng thái vẫn giữ.

P2 resume làm context=3. Object cũ còn context=1 nên bị `OLD_ROUTE`. Lần tick này vẫn được xử lý thành tick=1, không cộng điểm và không cập nhật sequence P1.

Intent mới từ snapshot có context=3, tick=2, seq=1. Tick 2 P1 nhận một gói ở A, điểm 1–0. Chương trình không đọc nút vật lý và chưa chứng minh hàng rào nhả-nhấn trên thiết bị thật.

### Bài 4

Tick 1 P2 không được điểm nhưng intent đã được chấp nhận để phân xử: điểm P2=0, `lastSeq.P2=1`.

Tick 2 dữ kiện mới về tick/khay không thay được việc seq=1 đã tiêu thụ. Trả `OLD_SEQUENCE`, điểm P2 vẫn 0 và sequence vẫn 1.

Tick 3 helper tạo seq=2, tick=3. P2 thu B, điểm P2=1 và sequence=2. Nếu muốn mô hình hóa “giữ chờ đến khi có hàng”, phải có action/ticket/cách hủy riêng, không phát lại ý định một lần đã xử lý.

### Bài 5

`g1` ném ngoại lệ “one intent per player per tick”, giữ tick=0, kho 3/3, điểm 0–0. Toàn bộ kiểm tra cấu trúc chạy trước khi công bố state.

`g2` không ném lỗi vì shape hợp lệ. Nó trả `OLD_ROUTE`, tick=1, kho 3/3, điểm 0–0. Đây là vòng đang chạy nhưng thao tác cũ không có tác dụng, khác với pause.

Hai kiểm tra tối thiểu: so snapshot `g1` trước/sau ngoại lệ bằng nhau; với `g2` kiểm tra tick tăng một, kho không đổi và `ignored` có đúng lý do. Không biến một command cũ thành cách giữ vô hạn thời gian.

### Bài 6

Một chính sách hợp lệ:

- A còn 3, hai người cùng yêu cầu: cả P1 và P2 nhận một, A còn 1, không có người thua tranh chấp.
- A còn 1: chỉ một người nhận theo con trỏ ưu tiên hiện hành; người kia nhận lý do “không đủ phần trong tick”. Con trỏ đổi cho lần tranh chấp tài nguyên tiếp theo theo quy định.
- A còn 0: cả hai nhận `EMPTY`, không đổi ưu tiên.

Hàm phân xử phải tính số suất `min(kho, thông_lượng, số_yêu_cầu)`, cấp tối đa một cho từng người và chỉ đổi ưu tiên khi thực sự thiếu suất giữa nhiều người. Không thể chỉ thay một hằng số trong code hiện tại vì code chỉ sinh một winner.

Cần test A còn 0/1/2/3, batch đảo thứ tự, không người nào nhận hai, bảo toàn sáu gói, luật `CONTEST` không đổi và kết quả `COOP` đúng. Mọi thay đổi cấu hình cần được cả hai xác nhận trước vòng.

Thiết kế giảm chờ cùng khay nhưng chưa chứng minh có trao đổi hay phân vai thú vị. Nó có thể làm một người không cần phối hợp nhiều nữa; phải kiểm tra trải nghiệm thực.

</details>

## Câu hỏi tự kiểm tra

Trước khi đưa vào engine, tự trả lời:

1. Nếu bỏ số cá nhân khỏi HUD hợp tác, điều kiện thành công có còn tính đúng không?
2. Khi cả hai chọn cùng A, vì sao số gói còn lại không quyết định riêng số được phát?
3. Đảo thứ tự batch đã loại được loại thiên lệch nào, chưa loại được loại nào?
4. Vì sao một intent thua phân xử vẫn có thể tiêu thụ sequence?
5. Tạm dừng khác với một tick nhận toàn input cũ ở đâu?
6. Nhân vật, slot, device index và hồ sơ có thể khác nhau thế nào?
7. Tại sao không được ghi mở khóa chỉ vì UI kết quả được mở lại?
8. Một bộ test số học pass có chứng minh hai người đọc đúng thông tin khi chia màn hình không?

<details>
<summary>Đáp án gợi ý cho tám câu hỏi tự kiểm tra</summary>

1. **Vẫn đúng nếu HUD chỉ đọc state.** Điều kiện hợp tác lấy tổng `score.P1 + score.P2` ở bộ luật, không lấy text của label. Bỏ hiển thị số cá nhân chỉ đổi trình bày, không đổi giao dịch hay tiêu chí đủ sáu gói.
2. **Tồn kho khác thông lượng.** `stock` cho biết còn bao nhiêu gói, còn quy tắc mỗi khay chỉ phát một gói/tick giới hạn số được cấp lúc đó. Kho còn hai không tự cho phép cấp hai; thay thông lượng cần đổi đặc tả và test.
3. **Loại thiên lệch do thứ tự callback trong các batch được thử.** Hai bản nhận cùng tập ý định ở hai thứ tự phải cho snapshot giống nhau. Điều đó chưa kiểm tra khoảng cách tới khay, thiết bị, khả năng đọc thông tin, mọi kịch bản hoặc cảm nhận công bằng của người chơi thật.
4. **Sequence mô tả một lần thử đã được tiếp nhận, không phải phần thưởng.** `lastSeq` được cập nhật cho intent mới đúng tuyến/tick trước khi chọn winner. Nếu không tiêu thụ khi thua hoặc khay rỗng, phát lại cùng lần bấm có thể biến thành lệnh chờ chưa được thiết kế.
5. **Pause chặn bước mô phỏng, input cũ không chặn thời gian của vòng đang chạy.** Trong `PAUSED`, `runTick` trả blocked và tick không đổi. Trong `RUNNING`, một intent bị `OLD_ROUTE` không thu gì nhưng tick vẫn tiến; nếu không, input cũ có thể vô tình giữ vòng vô hạn.
6. **Mỗi định danh có quyền sở hữu riêng.** Nhân vật là object mô phỏng, slot là chỗ tham gia phiên, device index là nguồn input hiện tại và hồ sơ là nơi nhận tiến trình được cho phép. Đổi thiết bị theo chính sách có thể giữ slot/điểm mà không đổi hay tự cấp quyền hồ sơ.
7. **UI có vòng đời khác kết quả.** Một màn kết quả có thể đóng/mở nhiều lần nhưng fact đã chốt có định danh phiên/vòng ổn định. Tiến trình xử lý fact đó theo chính sách một lần; dùng sự kiện mở UI để thưởng sẽ tạo lặp. Mã bài này chưa triển khai ghi bền hay receipt của hệ tiến trình.
8. **Không.** Script chỉ chạy bộ luật và assertion trong RAM; không thực thi renderer, bàn phím, tay cầm hoặc con người. Cần thử font/kích thước vùng nhìn, chỉ báo chỗ chơi, tuyến input/focus và nhiệm vụ thật trên các cấu hình được hỗ trợ; một bộ test số học không thay các bằng chứng đó.

</details>

### Một ma trận kiểm thử bản build thực

| Ca thực nghiệm | Quan sát cần ghi | Không được suy diễn quá mức |
|---|---|---|
| Hai tay cầm, cùng bấm một hành động | Mỗi nguồn tạo đúng intent, không điều khiển chéo | Một lần pass không bao phủ mọi thiết bị |
| Một bàn phím chia vùng, nhấn nhiều phím | Tổ hợp có thật sự được nhận, prompt đúng | Intent tổng hợp không mô phỏng ghosting |
| Hai người cùng mở menu | Owner/focus nhìn thấy, không thao tác hậu cảnh | Menu hoạt động không chứng minh gameplay dễ tiếp cận |
| Pause rồi tiếp tục khi đang giữ nút | Không có hành động bất ngờ, không catch-up sai | Token logic không thay kiểm thử callback engine |
| Thi đấu đổi chỗ qua nhiều vòng | Cơ hội, ưu tiên, kết quả và lời giải thích | Kết quả bằng nhau không tự chứng minh cảm nhận công bằng |
| Một người không dùng màu/âm thanh như dự kiến | Đường thông tin thay thế phù hợp nhiệm vụ | Grayscale + tắt tiếng không bao phủ mọi nhu cầu |
| Mở lại màn hình kết quả | Điểm/tiến trình không được cộng lại | Snapshot trong RAM không chứng minh ghi bền |

Nếu có người tham gia thử, giải thích nhiệm vụ, xin phép ghi dữ liệu cần thiết và cho họ dừng. Phản hồi “tôi không hiểu vì sao tôi không lấy được gói” là dữ kiện về sự dễ hiểu cần điều tra, không phải bằng chứng họ chơi sai.

## Checklist nghiệm thu

Trước khi chấp nhận phần mô hình hoặc bản tích hợp tương ứng, kiểm chứng từng điều kiện:

- [ ] Viết riêng hợp đồng từng mode, gồm đích, giới hạn, nhánh hòa và phân loại gián đoạn; xác nhận đổi mode không chỉ thay nhãn.
- [ ] Đối chiếu mỗi nguồn input với slot/nhân vật/UI đích; hai người bấm cùng action không điều khiển chéo.
- [ ] Chỉ một bộ luật công bố thay đổi kho/điểm; HUD và animation đọc snapshot/fact thay vì tự ghi vào vòng chơi.
- [ ] Chạy cả batch gốc lẫn đảo thứ tự với hai người cùng tác động một khay; snapshot phải giống nhau trong miền test.
- [ ] Kiểm tra bảo toàn sáu gói, giới hạn một suất/khay/tick, nhánh khay rỗng và trạng thái bất biến sau `FINISHED`.
- [ ] Vô hiệu ready cũ trong lobby khi thay cấu hình ảnh hưởng vòng và yêu cầu xác nhận cấu hình mới trước khi bắt đầu.
- [ ] Thử pause đúng/sai owner, input từ context/vòng cũ và chính sách mất thiết bị đã công bố; không tự ghi gián đoạn thành thua kỹ năng.
- [ ] Dựng nhãn chỗ chơi và phản hồi ngoài màu; kiểm tra đường thông tin phi thị giác nếu đó là nhu cầu được hỗ trợ.
- [ ] Mở lại UI kết quả không đổi kho/điểm và không tự thưởng tiến trình lần hai; xác nhận quyền lưu hồ sơ ở hệ tích hợp riêng.
- [ ] Ghi rõ các adapter chưa có trong script: ghép/tái kết nối thiết bị, hàng rào nút vật lý, camera/render và lưu bền.
- [ ] Thử bản build bằng các thiết bị/vùng hiển thị hỗ trợ, ghi cả focus/menu và tổ hợp phím thật; không dùng intent tổng hợp để kết luận về phần cứng.
- [ ] Từ menu có đường chơi lại hoặc về lobby rõ ràng; vòng mới nhận định danh/token hợp lệ và không dùng input rác của vòng cũ.

Không cần biến nguyên mẫu thành hệ thống tài khoản đầy đủ. Cần làm đúng những quyền sở hữu mà nó đã tuyên bố, và thành thật về những gì chỉ là mô hình.

## Tài liệu tham khảo

Các nguồn sau được mở kiểm tra khi biên soạn. Quy tắc hai khay, số 3/3, giới hạn bốn tick, con trỏ ưu tiên và chương trình JavaScript là mô hình giảng dạy riêng của bài, không phải thuật toán mặc định của engine hay kết quả thử với người chơi.

1. [Unity Input System 1.14: PlayerInput](https://docs.unity3d.com/Packages/com.unity.inputsystem@1.14/api/UnityEngine.InputSystem.PlayerInput.html). Đối chiếu hành động theo người chơi, thiết bị ghép và liên kết camera/UI; không dùng object này làm bằng chứng về tài khoản thật.
2. [Unity Input System 1.14: PlayerInputManager](https://docs.unity3d.com/Packages/com.unity.inputsystem@1.14/api/UnityEngine.InputSystem.PlayerInputManager.html). Đối chiếu quản lý tham gia/rời, giới hạn tham gia và chia màn hình; chính sách vòng chơi vẫn do ứng dụng quyết định.
3. [Godot 4.5: Using InputEvent](https://docs.godotengine.org/en/4.5/tutorials/inputs/inputevent.html). Đối chiếu luồng xử lý input và giao diện; mẫu không thực thi Godot.
4. [Godot 4.5: Using Viewports](https://docs.godotengine.org/en/4.5/tutorials/rendering/viewports.html). Đối chiếu camera, bề mặt dựng hình và việc phân phối input; thêm viewport không tự tạo mô phỏng hay quyền người chơi.
5. [Xbox Accessibility Guideline 112: UI navigation](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-112-ui-navigation). Dùng để xây dựng đường vào menu/tùy chọn nhất quán bằng các đầu vào hỗ trợ.
6. [Xbox Accessibility Guideline 113: UI focus handling](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-113-ui-focus-handling). Đối chiếu chỉ báo focus và miền modal; cần kiểm tra trên giao diện được dựng thật.
7. [Xbox Accessibility Guideline 103: Additional cues](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-103-additional-cues). Đối chiếu tín hiệu ngoài màu và đường thông tin phi thị giác. Việc trích dẫn hướng dẫn không phải chứng nhận đáp ứng khả năng tiếp cận.
