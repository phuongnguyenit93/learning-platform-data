# Đọc luồng thực thi và luồng dữ liệu trong đồ thị Blueprint

> **Trọng tâm bài học:** Đọc điểm vào, đường exec, Target và nguồn dữ liệu để giải thích một lời gọi Blueprint ở đúng instance và thời điểm. **Nguyên tắc cốt lõi:** Dữ liệu không tự kích hoạt lệnh hay lưu quá khứ; chụp giá trị cần giữ, theo đường chấp nhận hoặc từ chối và dùng output của đúng lời gọi trước khi kết luận.

Trong một màn bảo tàng ảo, một bảng đếm số dấu xác nhận đã nhận. Hai dây cùng đi vào node không nhất thiết mang cùng ý nghĩa: một dây quyết định lúc nào node được gọi, dây còn lại cung cấp giá trị cho lần gọi đó. Bài học này dùng một bàn thử nhỏ để bạn đọc được cả hai loại quan hệ, dự đoán kết quả rồi tìm bằng chứng ở đúng instance.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Chỉ ra điểm vào, đường exec, dữ liệu đầu vào và Target của một đoạn Blueprint.
- Phân biệt tính một giá trị, lưu một giá trị và thực hiện một hành động.
- Giải thích vì sao cùng một getter có thể cung cấp giá trị khác ở hai thời điểm đọc.
- Dự đoán các nhánh chấp nhận hoặc từ chối của một yêu cầu, kể cả khi pin có giá trị mặc định.
- Dựng, chạy thử và ghi bằng chứng cho một bàn thử hai instance mà không nhầm dữ liệu của chúng.
- Dùng breakpoint, Watch và đầu ra chẩn đoán trong đúng phạm vi, không coi một dây sáng hay một ảnh giao diện là toàn bộ kết luận.

## 1. Bối cảnh: một yêu cầu, một bảng, một thời điểm

Bài dùng Blueprint Class kế thừa Actor và một Level Blueprint làm bộ điều khiển thử. Không cần C++, mạng, input của nhân vật, Tick, timer hay asset tải ngoài. Bạn chỉ cần biết tạo Blueprint, thêm Component, tạo biến và mở một Level thử riêng.

Ví dụ mang tên **FlowLabelLab**. Hai bảng `Panel_A` và `Panel_B` cùng dùng một class. Mỗi bảng có sức chứa cố định ba dấu. Một yêu cầu gửi số lượng nguyên `Delta`:

- Bảng chỉ nhận khi đã reset cho ca thử, đang mở và số lượng hợp lệ.
- Số lượng phải dương và không vượt phần còn trống.
- Nếu nhận, toàn bộ `Delta` được cộng một lần; bài này không nhận một phần.
- Nếu từ chối, số dấu giữ nguyên.
- Text được dựng từ trạng thái; việc in log không tự cộng dấu.
- Các instance có dữ liệu riêng. Thử trên A không được âm thầm sửa B.

Các bảng số liệu trong bài là **kết quả suy ra từ thiết kế**, không phải kết quả đã chạy Unreal. Khi thực hành, ghi phiên bản engine của mình, số liệu quan sát và trạng thái PASS, FAIL, BLOCKED hoặc NOT RUN. Không chuyển một bảng dự đoán thành biên bản kiểm thử chỉ bằng cách chép lại nó.

Tài liệu khái niệm được đối chiếu với Epic UE 5.6. Một số trang Blueprint API hiện hiển thị UE 5.9; các node `Set Text`, `Print Text` và `Format Text` phải được xác nhận lại bằng loại Target, pin và tooltip trong Editor đang dùng. Không lấy vị trí menu hoặc màu node làm hợp đồng ổn định giữa mọi phiên bản.

## 2. Hai loại dây trả lời hai câu hỏi khác nhau

### 2.1. Exec trả lời “khi nào thực hiện?”

Dây exec nối các pin thực thi. Trong graph thông thường, bạn thường thấy chúng là đường trắng có hướng. Hãy đọc pin và tooltip, không chỉ nhìn màu trên ảnh hoặc theme.

Ví dụ:

```text
Event BeginPlay
  exec -> ResetCase
  exec -> TraceStamp
  exec -> TraceState
```

Đây là cách viết tắt bằng chữ cho một chuỗi node, không phải mã có thể dán để tự tạo Blueprint. Mỗi dòng `exec ->` nghĩa là nối output exec của node trước với input exec của node tiếp theo.

Trong chuỗi đồng bộ này, `TraceStamp` chỉ được gọi khi đường exec tới nó. Đặt một node ở cạnh `ResetCase` nhưng không nối đường thực thi không tạo thứ tự. Comment “Bước 2” hoặc vị trí trái–phải cũng không kích hoạt node.

Khi xem một node có exec, hỏi:

1. Đường nào có thể đi tới input exec này?
2. Điều kiện nào có thể làm đường đó không được chọn?
3. Sau khi node được gọi, đường nào tiếp tục?
4. Có đoạn chờ hoặc callback khiến kết quả hoàn tất ở một thời điểm khác không?

Bài chỉ dùng chuỗi đồng bộ ở các ca chính. Phần về `Delay` là một nhánh minh họa riêng, không được trộn vào bộ đếm của bàn thử.

### 2.2. Data trả lời “lần gọi này dùng cái gì?”

Một node `Set Count` cần một số nguyên mới. Dữ liệu có thể đến từ một hằng trên pin, một biến, kết quả phép tính hoặc output của một lời gọi trước đó.

```text
BeforeLocal --               Integer + -> Set Count.Value
Delta --------/

đường exec riêng -> Set Count
```

Phép cộng cung cấp số cho pin Value. Nó không tự bảo đảm `Set Count` được gọi. Ngược lại, nếu exec tới `Set Count` nhưng pin Value đang để hằng sai, lệnh vẫn có thể chạy với hằng đó.

Cách phân biệt pin và dây này được mô tả trong [Nodes của Epic UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/nodes-in-unreal-engine?application_version=5.6).

Trong một node gọi hàm:

- **Exec** quyết định lời gọi được thực hiện theo đường nào.
- **Target** xác định đối tượng nhận lời gọi, nếu hàm thuộc một đối tượng khác.
- **Các input dữ liệu** mang tham số.
- **Output dữ liệu** mô tả giá trị trả về của lời gọi hoặc phép tính tương ứng.

Đi từ dây trắng sang pin Target là một bước đọc bắt buộc. Hai node cùng tên `TraceStamp` có thể gọi trên A và B. Tên hàm giống nhau không làm trạng thái của hai instance nhập thành một.

### 2.3. Cùng một hình chữ nhật có thể chứa cả hai quan hệ

Xem node `TryStamp`:

```text
exec vào
Target = Panel_A
Delta = 2

exec ra
Accepted = true
Before = 1
After = 3
Reason = ACCEPT
Serial = 2
```

Các output ở đây chỉ có ý nghĩa của **lần gọi đã chạy trên A**. Nối `After` vào `Format Text` chưa tự in thông tin. Cần exec gọi `Print Text`, và Format Text phải cung cấp Result cho đúng pin In Text của node đó.

Tránh đọc graph bằng câu “dây này đi qua node đó”. Hãy nói rõ hơn: “output số nguyên After của lời gọi trên A cấp dữ liệu cho bản ghi được in sau khi lời gọi trả về”.

## 3. Tính, đọc và lưu là ba việc khác nhau

### 3.1. Pure không cần dây exec riêng, nhưng cũng không phải một lệnh ngầm

Một getter hoặc phép toán pure cung cấp dữ liệu khi bên sử dụng cần nó. Hàm pure phải giữ lời hứa không sửa trạng thái. Đừng đặt tăng bộ đếm, gửi thông báo hay tạo hiệu ứng bên trong getter rồi trông chờ số lần nó được đánh giá sẽ điều khiển gameplay.

Đối chiếu khái niệm với [Functions](https://dev.epicgames.com/documentation/en-us/unreal-engine/functions-in-unreal-engine?application_version=5.6) và cảnh báo về pure trong [UFunctions](https://dev.epicgames.com/documentation/en-us/unreal-engine/ufunctions-in-unreal-engine?application_version=5.6).

Trong bàn thử, `ReadCount` là hàm pure chỉ trả `Count`. Nó không:

- Tăng `Count`.
- Ghi log.
- Cập nhật text.
- Lưu kết quả lần đọc vào một biến khác.

Không cần đoán chính xác compiler sẽ đánh giá một mạng pure bao nhiêu lần để viết đúng bài này. Khi cần một giá trị ổn định cho nhiều bước, hãy có bước chụp rõ ràng. Khi muốn kiểm chi phí pure, đo trên phiên bản và graph cụ thể thay vì biến số lần nối dây thành cam kết hiệu năng.

### 3.2. Một getter nối ra hai nơi không đồng nghĩa với một ảnh chụp chung

Giả sử trước thao tác, `Count = 0`:

```text
ReadCount --data--> Print PRE
ReadCount --data--> Print POST

exec: Print PRE -> TryStamp(2) -> Print POST
```

Ở PRE, trạng thái được đọc trước yêu cầu. Ở POST, trạng thái đã có thể khác. Không có bước `Set CapturedBefore` nào trong graph nên không có lý do gọi cả hai giá trị là “số cũ”.

Thiết kế chính dùng biến local `BeforeLocal`:

```text
exec: Set BeforeLocal = Count
      -> kiểm điều kiện
      -> Set Count = BeforeLocal + Delta
      -> trả BeforeLocal và Count
```

Trong phạm vi một lời gọi đồng bộ, local giữ số đã chụp. Nó không phụ thuộc một getter `Count` được đọc lại sau khi `Count` đã thay đổi.

### 3.3. Một log có thể sai dù biến thật đã đúng

Đọc graph giả định này trên một bản sao dùng để học:

```text
Get Count + Delta --data--> Set Count.Value
Get Count + Delta --data--> Format Text "Candidate={Value}"

exec: Set Count -> Print Text
```

Với Count ban đầu 0 và Delta 2, lệnh Set có thể ghi đúng 2. Nhưng biểu thức đang đọc trực tiếp `Count + Delta` lại được cần ở bước in sau đó; nó không phải ảnh chụp của ứng viên trước Set. Khi Count đã là 2, đọc biểu thức đó mang nghĩa 2 + 2.

Cách sửa theo ý định:

- Muốn ghi ứng viên trước Set: chụp `CandidateLocal`, rồi dùng local cho cả Set và log.
- Muốn ghi trạng thái sau Set: đọc `Count` sau Set.
- Muốn báo kết quả một yêu cầu: dùng output `Before` và `After` của đúng lời gọi đó.

Xác định nguồn và thời điểm đọc của log trước khi sửa thuật toán đếm.

### 3.4. Output của một lời gọi impure không phải nút gọi lại

Khi output `After` của một `TryStamp` đã chạy nối vào log, dây dữ liệu không yêu cầu thực hiện `TryStamp` lần hai. Đường exec mới là đường gọi hàm impure đó.

Nhưng output của một node cũ cũng không phải kết quả của một node khác vừa chạy. Nếu sao chép ba node gọi `TryStamp`, phải kiểm dây của từng bản ghi. Log sau lời gọi thứ ba mà vẫn lấy `After` từ lời gọi thứ nhất là lỗi cấp dữ liệu, không phải chứng cứ lần ba không cập nhật.

## 4. Điều kiện chỉ có tác dụng tại nơi được đọc

### 4.1. Branch chọn một đường, không tự tạo điều kiện đúng

Theo [Flow Control của Epic](https://dev.epicgames.com/documentation/en-us/unreal-engine/flow-control-in-unreal-engine?application_version=5.6), Branch chọn đường exec bằng Boolean đầu vào. Một Branch cần exec tới nó và Boolean ở pin Condition. Trong bàn thử, các câu hỏi được xếp theo thứ tự:

1. Ca thử đã được khởi tạo chưa?
2. Bảng có đang mở không?
3. Delta có dương không?
4. Delta có nhỏ hơn hoặc bằng phần còn trống không?

Chỉ đường qua cả bốn điều kiện mới đến `Set Count`.

```mermaid
flowchart TD
    A["TryStamp nhận Delta"] --> B["Chụp BeforeLocal, tăng RequestSerial"]
    B --> C{"Ready?"}
    C -- Không --> D["Từ chối NOT_READY"]
    C -- Có --> E{"IsOpen?"}
    E -- Không --> F["Từ chối CLOSED"]
    E -- Có --> G{"Delta > 0?"}
    G -- Không --> H["Từ chối NON_POSITIVE"]
    G -- Có --> I{"Delta <= 3 - BeforeLocal?"}
    I -- Không --> J["Từ chối OVER_CAPACITY"]
    I -- Có --> K["Chụp CandidateLocal = BeforeLocal + Delta"]
    K --> L["Ghi Count, tăng AcceptedCount"]
    L --> M["RenderLabel từ Count mới"]
    M --> N["Trả Accepted và snapshot trước/sau"]
    D --> O["Tăng RejectedCount, trả Count không đổi"]
    F --> O
    H --> O
    J --> O
```

Sơ đồ mô tả logic của sản phẩm, không phải ảnh xuất từ Editor. Trong Blueprint, mỗi nhánh từ chối có Return riêng hoặc một helper từ chối được thiết kế rõ; không nối nó sang đuôi chấp nhận chỉ vì muốn giảm số dây.

### 4.2. Giá trị mặc định trên pin cũng là một đầu vào

Ví dụ pin Condition của Branch bị rút dây và còn hằng `true`. Graph có thể trông vẫn “đủ node kiểm IsOpen”, nhưng Boolean IsOpen không còn cấp dữ liệu cho Branch.

Tương tự:

- Delta để mặc định 0 có thể khiến mọi yêu cầu bị từ chối.
- Pin Target để Self có thể đúng trong Blueprint Class nhưng không phải A trong một graph khác.
- Format Text có hằng ghi “Delta=2” không chứng minh lời gọi nhận 2.

Trong bộ điều khiển thử, Delta của `TraceStamp` và Delta trong log đều đến từ **cùng tham số đầu vào của wrapper**, không gõ hai giá trị độc lập.

Không đặt một pin mặc định quan trọng rồi quên ghi nó trong phiếu baseline. Một dây không nối chưa chắc là lỗi, nhưng giá trị được chọn khi không nối phải có chủ ý.

### 4.3. Điều kiện dữ liệu không thay thế một đường xử lý thất bại

Một biểu thức Boolean phức tạp có thể hữu ích, nhưng đừng dùng nó để che mất đường từ chối. Với bài này, các Branch tách riêng giúp đọc được lý do ưu tiên.

Nếu bảng đóng và Delta bằng 0, kết quả là CLOSED vì điều kiện mở được kiểm trước. Không vừa trả CLOSED vừa tăng thống kê NON_POSITIVE như thể hai yêu cầu đã xảy ra.

Nếu sau này một điều kiện cần gọi đối tượng qua reference có thể rỗng, không coi một dây Boolean ghép với IsValid là bảo đảm mọi dữ liệu bên kia được truy cập an toàn. Chọn một đường exec kiểm hợp lệ trước khi gọi vào đối tượng đó. Bàn thử dùng hai Actor tồn tại suốt các ca chính, nên không mở rộng sang quản lý vòng đời ở đây.

## 5. Một quy trình đọc graph có thể lặp lại

Dùng quy trình này cả khi graph được bố trí rất đẹp:

| Lượt đọc | Câu hỏi | Ghi được gì? |
|---|---|---|
| 1. Khoanh phạm vi | Graph của class, function, EventGraph hay Level Blueprint? | Tên asset, tên graph và đối tượng đang xem |
| 2. Tìm điểm vào | Event hoặc function entry nào có thể bắt đầu đoạn này? | Một điểm vào cụ thể, không chỉ tên node giữa graph |
| 3. Theo exec | Nhánh nào được chọn với đầu vào đang xét? | Chuỗi node dự kiến, gồm đường từ chối |
| 4. Kiểm Target | Mỗi lời gọi và Set thuộc instance/Component nào? | A, B, Self hoặc LabelText được xác định |
| 5. Lần ngược data | Pin dùng hằng, biến live, local snapshot hay output lời gọi? | Nguồn của từng dữ kiện quan trọng |
| 6. Đánh dấu thời điểm | Giá trị được lấy trước hay sau một lần ghi? | Before/After có định nghĩa |
| 7. Tìm ranh giới chờ | Có latent node hoặc callback không? | Phần nào chưa được phép kết luận đã hoàn tất |
| 8. Chọn bằng chứng | Breakpoint, output pin, log hoặc text chứng minh điều gì? | Phép kiểm và giới hạn của nó |

Khoanh một triệu chứng và đúng lời gọi trước, rồi kiểm cả exec lẫn nguồn dữ liệu của bản ghi liên quan.

## 6. Sản phẩm mẫu FlowLabelLab

### 6.1. Asset và hình dạng tối thiểu

Trong một dự án thử của bạn:

1. Tạo folder `/Game/FlowLabelLab`.
2. Tạo Blueprint Class kế thừa Actor tên `BP_FlowPanel`.
3. Giữ một Scene root và thêm Text Render Component tên `LabelText` làm con.
4. Đặt Text ban đầu là `NOT STARTED`, World Size đủ đọc, ví dụ 24; dịch text lên Z = 120 cm để dễ quan sát.
5. Không cần mesh, collision, input hoặc Tick. Để EventGraph của class không có logic BeginPlay/Tick tự sửa Count.
6. Tạo Level thử `L_FlowLabelLab`, đặt hai instance và đổi Actor label thành `Panel_A`, `Panel_B`.
7. Đặt A ở (0, 0, 0), B ở (0, 250, 0). Các số này chỉ để tách chúng khi quan sát, không tham gia phép tính dấu.
8. Trên A, đặt PanelId là `A`; trên B là `B`.

Nếu text nhìn từ phía sau hoặc ngoài camera, dùng góc nhìn phù hợp để kiểm tra. Logic và log phải vẫn đối chiếu được; đừng sửa Count để chữa một lỗi bố trí text.

### 6.2. Biến của BP_FlowPanel

| Tên | Kiểu | Mặc định | Phạm vi và ý nghĩa |
|---|---|---:|---|
| PanelId | String | PANEL | Cho phép chỉnh từng instance; chỉ nhận diện bản ghi |
| Capacity | Integer | 3 | Giữ cố định trong bài; không mở setter từ bên ngoài |
| Count | Integer | 0 | Số dấu đã nhận của instance này |
| Ready | Boolean | false | Đã reset cho ca thử |
| IsOpen | Boolean | true | Điều kiện được nhận yêu cầu |
| RequestSerial | Integer | 0 | Số thứ tự lời gọi TryStamp trong ca |
| AcceptedCount | Integer | 0 | Số yêu cầu chấp nhận, không phải tổng Delta |
| RejectedCount | Integer | 0 | Số yêu cầu bị từ chối |
| RenderCount | Integer | 0 | Số lần RenderLabel thực sự được gọi |
| LabelValue | Text | rỗng | Text cuối đã cấp cho LabelText |

Chỉ PanelId cần Instance Editable. Các biến chẩn đoán có thể được xem bằng debugger; không cần cho các Blueprint bên ngoài tùy ý ghi chúng. Capacity không được đổi sang 0 hoặc âm trong các ca của bài.

`AcceptedCount = 2` không có nghĩa `Count = 2`. Nếu hai lần nhận Delta 1 và 2, Count là 3. Đặt tên rõ giúp tránh việc nối nhầm hai biến cùng kiểu Integer.

### 6.3. Hợp đồng hàm

| Hàm | Pure? | Đầu vào | Đầu ra / tác dụng |
|---|---|---|---|
| ResetCase | Không | InOpen: Boolean | Đặt baseline, Ready=true và dựng label ban đầu |
| ReadCount | Có | Không | Trả Count; không sửa gì |
| RenderLabel | Không | Không | Format Text từ trạng thái, Set Text trên LabelText, tăng RenderCount |
| TryStamp | Không | Delta: Integer | Trả Accepted, Before, After, Reason, Serial |
| TraceStamp | Không | CaseTag: Text, Delta: Integer | Gọi TryStamp trên Self rồi in một bản ghi từ output |
| TraceState | Không | CaseTag: Text | In trạng thái hiện tại của đúng instance |

Các function do bạn tạo trong Blueprint Editor. Để `Pure` tắt cho mọi hàm có tác dụng; chỉ bật cho `ReadCount`. Các đoạn mô tả graph bên dưới dùng tên biến và hàm đã khai báo, không đòi hỏi plugin hay node tự chế chưa được định nghĩa.

## 7. Dựng các graph và kiểm đường cấp dữ liệu

### 7.1. ResetCase: khởi tạo bằng một lời gọi rõ ràng

Nối exec theo thứ tự:

```text
ResetCase(InOpen)
  -> Set Ready = false
  -> Set Count = 0
  -> Set RequestSerial = 0
  -> Set AcceptedCount = 0
  -> Set RejectedCount = 0
  -> Set RenderCount = 0
  -> Set IsOpen = InOpen
  -> Set Ready = true
  -> RenderLabel
  -> Return
```

Không reset PanelId hoặc Capacity trong hàm. Text sau reset do RenderLabel tạo từ Count=0, không gõ sẵn “A” hoặc “B” trong graph chung.

Kết quả chuẩn sau một reset hợp lệ là Count=0, RequestSerial=0, AcceptedCount=0, RejectedCount=0, RenderCount=1. RenderCount có giá trị 1 vì hàm đã dựng label ban đầu. Đừng chờ lần nhận dấu đầu tiên mới cho bảng biết nó đang có 0/3.

Hàm không có latent node, dispatcher hoặc callback bên ngoài. Ready=false trong lúc ghi baseline là thiết kế đọc được của bài, không phải tuyên bố đã có khóa đa luồng hay giao dịch mạng.

### 7.2. ReadCount: getter đúng nghĩa

Trong function `ReadCount`:

1. Thêm output `Value` kiểu Integer.
2. Bật Pure.
3. Nối Get Count vào Value của Return.
4. Không thêm Print, Set, RenderLabel hoặc thay đổi bất kỳ biến nào.

```text
Get Count --data--> Return.Value
```

Nếu thêm biến đếm số lần getter chạy để làm luật, bạn đã đổi hợp đồng. Muốn quan sát cách đọc dữ liệu, dùng breakpoint ở các node impure sử dụng nó hoặc so giá trị đầu vào/đầu ra của ca thử; không phá getter chính để lấy một phép đo khó diễn giải.

### 7.3. RenderLabel: dữ liệu không tự hiển thị

Tạo function impure. Dùng `Format Text` với mẫu:

```text
{Id} | {N}/{Cap}
```

Cấp các argument bằng PanelId, Count và Capacity. Pin Text/format có thể cần chuyển kiểu tương thích do Editor cung cấp; kiểm tooltip của node chuyển kiểu. Nếu dùng String cho PanelId, việc chuyển sang Text trong mẫu chẩn đoán không phải thiết kế bản địa hóa hoàn chỉnh cho một sản phẩm.

Đường exec:

```text
RenderLabel
  -> Set LabelValue = FormatText.Result
  -> Set Text
       Target = LabelText
       Value  = Get LabelValue
  -> Set RenderCount = RenderCount + 1
  -> Return
```

Cần chọn **Set Text của Text Render Component**, không node cùng tên thuộc widget hoặc Text 3D plugin. Kéo reference LabelText vào graph rồi tìm từ pin đó để giảm nhầm Target.

Format Text là phần cấp dữ liệu. Set Text mới là lệnh áp dụng dữ liệu lên Component. Text đẹp không chứng minh số dấu chỉ tăng một lần; vì vậy bàn thử còn giữ Serial và các bộ đếm yêu cầu.

### 7.4. TryStamp: một đường ghi và các đường trả về

Tạo output:

- `Accepted`: Boolean.
- `Before`, `After`, `Serial`: Integer.
- `Reason`: String.

Tạo hai local Integer trong function: `BeforeLocal`, `CandidateLocal`. Không dùng biến class để chia sẻ “Before của lời gọi hiện tại” giữa các tính năng.

Đầu hàm:

```text
Function Entry
  -> Set BeforeLocal = Count
  -> Set RequestSerial = RequestSerial + 1
  -> Branch(Ready)
```

Đuôi từ chối dùng cùng quy tắc, nhưng mỗi đường cấp Reason đúng của nó:

```text
Set RejectedCount = RejectedCount + 1
  -> Return
       Accepted = false
       Before   = BeforeLocal
       After    = Count
       Reason   = lý do của nhánh
       Serial   = RequestSerial
```

Trong Blueprint, có thể tạo các Return node riêng cho NOT_READY, CLOSED, NON_POSITIVE, OVER_CAPACITY. Đây là bốn đường thay thế của một lời gọi; chỉ một đường được thực hiện.

Đường qua các điều kiện:

```text
Branch Ready
  False -> đuôi từ chối với NOT_READY
  True  -> Branch IsOpen

Branch IsOpen
  False -> đuôi từ chối với CLOSED
  True  -> Branch (Delta > 0)

Branch (Delta > 0)
  False -> đuôi từ chối với NON_POSITIVE
  True  -> Branch (Delta <= Capacity - BeforeLocal)

Branch (Delta <= Capacity - BeforeLocal)
  False -> đuôi từ chối với OVER_CAPACITY
  True  -> Set CandidateLocal = BeforeLocal + Delta
        -> Set Count = CandidateLocal
        -> Set AcceptedCount = AcceptedCount + 1
        -> RenderLabel
        -> Return
             Accepted = true
             Before   = BeforeLocal
             After    = Count
             Reason   = ACCEPT
             Serial   = RequestSerial
```

Nhánh từ chối không gọi RenderLabel. Bài chọn quy tắc này để đối chiếu số lần dựng text: reset một lần cộng số lần chấp nhận. Nếu sản phẩm thật muốn phản hồi “bảng đang đóng”, thêm một kênh thông báo riêng; không cộng dấu hay phát lại phản hồi nhận thành công để báo lỗi.

Vì Capacity cố định 3, Count chỉ được tăng sau khi kiểm Delta không vượt phần còn trống. Không có phép cộng hai số nguyên không giới hạn trong đường chấp nhận của fixture. Nếu biến thiết kế này thành API tổng quát với số lớn, phải rà lại miền giá trị và tràn số, không sao chép nguyên các giả định nhỏ.

### 7.5. TraceStamp: log phải nhận đúng output

Tạo wrapper impure `TraceStamp(CaseTag, Delta)` trong BP_FlowPanel:

```text
TraceStamp
  -> TryStamp
       Target = Self
       Delta  = tham số Delta của TraceStamp
  -> Print Text
       In Text = Format Text từ các input/output của cùng lời gọi
       Print to Log = true
       Print to Screen = false
  -> Return
```

Mẫu Format Text:

```text
FL|Case={Case}|Panel={Id}|Call={Serial}|Delta={Delta}|Accepted={Accepted}|Before={Before}|After={After}|Reason={Reason}
```

Nối Case từ CaseTag; Id từ PanelId; Delta từ tham số wrapper; năm trường kết quả từ **node TryStamp nằm ngay trước Print Text này**.

Không lấy Before bằng cách Get Count sau lời gọi. Lúc đó Count là số mới. Output Before tồn tại chính để mô tả số đã chụp khi vào hàm.

Print Text chỉ phục vụ chẩn đoán trong bàn thử. TryStamp không cần Print để đúng. Dạng hiển thị Boolean, số và phần tiền tố do Unreal thêm có thể khác bản ghi minh họa; so nội dung và trường có nghĩa, không so toàn bộ dòng engine bằng một chuỗi máy cứng.

### 7.6. TraceState: bản ghi hiện tại, không phải lịch sử

Tạo wrapper impure `TraceState(CaseTag)`, Format Text từ biến đang có:

```text
FL|Case={Case}|Panel={Id}|STATE|Count={N}|Serial={S}|AcceptedCalls={A}|RejectedCalls={R}|Renders={V}|Label={L}
```

Nối lần lượt Count, RequestSerial, AcceptedCount, RejectedCount, RenderCount và LabelValue. Không tăng bất kỳ bộ đếm nào trong TraceState.

ReadCount và TraceState khác nhau: một hàm cấp số qua dây dữ liệu; hàm kia nhận exec và xuất bản ghi tại thời điểm được gọi. Cả hai không đóng dấu.

## 8. Dựng bộ điều khiển và chạy các ca độc lập

### 8.1. Một điểm vào để bỏ nhiễu về input và thứ tự Actor

Mở Level Blueprint của L_FlowLabelLab. Tạo reference tới hai Actor đã đặt. Đặt tên comment cho các reference A và B; không dùng Get All Actors Of Class rồi chọn phần tử đầu tiên làm danh tính.

Tạo biến `CaseId` kiểu Integer trong Level Blueprint, mặc định 1. Biên dịch sau khi tạo biến rồi chọn giá trị mặc định của ca muốn chạy. Mỗi ca phải dừng PIE trước, đặt CaseId và bắt đầu phiên mới.

Đường vào:

```text
Event BeginPlay
  -> Is Valid (Panel_A)
       Is Not Valid -> Print Text "FL|BLOCKED|A_MISSING", rồi kết thúc đường
       Is Valid    -> Is Valid (Panel_B)
           Is Not Valid -> Print Text "FL|BLOCKED|B_MISSING", rồi kết thúc đường
           Is Valid    -> Switch on Int (CaseId)
```

Switch giữ Default: in CaseId cùng `FL|BLOCKED|UNKNOWN_CASE`, không tự chọn ca gần nhất. Các ca chính không phá hủy Actor và không có latent node giữa kiểm reference và lời gọi. Với một tính năng có vòng đời phức tạp hơn, kiểm đầu vào ở từng ranh giới sử dụng tương ứng.

BP_FlowPanel không có BeginPlay tự reset. Vì thế Level Blueprint gọi ResetCase theo thứ tự rõ ràng; bài không dựa vào giả định A.BeginPlay phải xảy ra trước B.BeginPlay.

### 8.2. R1: nhận hai lần rồi hết chỗ

Từ pin CaseId=1, nối một chuỗi đồng bộ:

```text
A.ResetCase(true)
  -> B.ResetCase(true)
  -> A.TraceStamp("R1", 1)
  -> A.TraceStamp("R1", 2)
  -> A.TraceStamp("R1", 1)
  -> A.TraceState("R1-END")
  -> B.TraceState("R1-CONTROL")
```

Trước khi nhấn Play, điền dự đoán:

| Bước của A | Before | Delta | Accepted | After | Reason | Serial |
|---|---:|---:|---|---:|---|---:|
| Yêu cầu 1 | 0 | 1 | true | 1 | ACCEPT | 1 |
| Yêu cầu 2 | 1 | 2 | true | 3 | ACCEPT | 2 |
| Yêu cầu 3 | 3 | 1 | false | 3 | OVER_CAPACITY | 3 |

Trạng thái cuối dự kiến:

| Instance | Count | RequestSerial | AcceptedCount | RejectedCount | RenderCount | LabelValue |
|---|---:|---:|---:|---:|---:|---|
| A | 3 | 3 | 2 | 1 | 3 | A \| 3/3 |
| B | 0 | 0 | 0 | 0 | 1 | B \| 0/3 |

RenderCount của A bằng 3: một reset và hai chấp nhận. Lần thứ ba bị từ chối nên không dựng lại label. B đã reset để có mốc đối chứng, nhưng không nhận yêu cầu nào.

### 8.3. R2: đầu vào không hợp lệ không được sửa Count

CaseId=2 bắt đầu lại từ một phiên mới, không chạy tiếp sau R1:

```text
A.ResetCase(true)
  -> B.ResetCase(true)
  -> A.TraceStamp("R2", 0)
  -> A.TraceStamp("R2", -1)
  -> A.TraceStamp("R2", 4)
  -> A.TraceStamp("R2", 2)
  -> A.TraceState("R2-END")
  -> B.TraceState("R2-CONTROL")
```

| Call | Delta | Before | After | Reason |
|---:|---:|---:|---:|---|
| 1 | 0 | 0 | 0 | NON_POSITIVE |
| 2 | -1 | 0 | 0 | NON_POSITIVE |
| 3 | 4 | 0 | 0 | OVER_CAPACITY |
| 4 | 2 | 0 | 2 | ACCEPT |

Cuối ca, A có Count=2, RequestSerial=4, AcceptedCount=1, RejectedCount=3, RenderCount=2. B vẫn Count=0, Serial=0, RenderCount=1.

Nếu Count=-1 sau call 2, đừng chỉ đổi text thành 0. Lần theo exec để tìm đường nào đã đi tới Set Count khi Delta không dương, rồi kiểm pin Condition đang nhận dữ liệu hay còn một hằng.

### 8.4. R3: cùng số lượng, khác điều kiện cho phép

CaseId=3:

```text
A.ResetCase(false)
  -> B.ResetCase(true)
  -> A.TraceStamp("R3", 1)
  -> A.TraceState("R3-END")
  -> B.TraceState("R3-CONTROL")
```

A phải trả CLOSED, Before=After=0, Serial=1. AcceptedCount=0, RejectedCount=1 và RenderCount=1.

Text A | 0/3 tự nó không nói bảng mở hay đóng vì mẫu text của bài chỉ hiển thị số dấu. Kết luận về quyền nhận phải dựa vào IsOpen/Reason của đúng instance. Đây là ví dụ vì sao một phần nhìn không chứa mọi trạng thái của tính năng.

### 8.5. R4: phân biệt getter live và snapshot đã chụp

Thêm biến Integer `CapturedBefore` trong Level Blueprint. Ca này dùng một Sequence ba output, nhưng mọi đường đều đồng bộ và không có node chờ.

Trước Sequence, gọi ResetCase(true) trên A rồi B. Trong cùng graph, tạo một node pure `A.ReadCount`. Fan-out output của nó tới các nơi đọc live được mô tả dưới đây.

```text
Sequence
  Then 0:
    Set CapturedBefore = A.ReadCount
    -> Print Text "FL|R4|PRE|live={A.ReadCount}|captured={CapturedBefore}"

  Then 1:
    A.TraceStamp("R4", 2)

  Then 2:
    Print Text "FL|R4|POST|live={A.ReadCount}|captured={CapturedBefore}"
    -> A.TraceState("R4-END")
    -> B.TraceState("R4-CONTROL")
```

Các trường trong dấu ngoặc là dây vào Format Text, không phải một chuỗi sẽ tự tìm biến khi in. Nối Result của từng Format Text tới Print Text tương ứng.

Dự đoán:

1. PRE đọc live=0 và captured=0.
2. TraceStamp trả chấp nhận, Before=0, After=2.
3. POST đọc live=2 nhưng captured vẫn 0.
4. A cuối ca có Count=2, Serial=1, AcceptedCount=1, RejectedCount=0, RenderCount=2.

Không suy ra từ ca này một định luật “getter chạy đúng ba lần”. Ca chứng minh sự khác nhau giữa đọc trạng thái tại các điểm tiêu thụ và lưu một scalar ở một điểm exec rõ ràng.

### 8.6. R6: một lời gọi trước reset

Dành CaseId=6 để xem cổng Ready. Không gọi ResetCase cho A trước yêu cầu:

```text
A.TraceStamp("R6", 1)
  -> A.TraceState("R6-END")
```

Đây phải là một phiên mới. Theo mặc định class, A có Ready=false, Count=0, Serial=0 và RenderCount=0 trước lời gọi. Dự kiến sau lời gọi: NOT_READY, Count=0, Serial=1, AcceptedCount=0, RejectedCount=1, RenderCount=0. Text Component vẫn là NOT STARTED vì không có RenderLabel nào.

Không chạy R6 sau một reset trong cùng phiên rồi chờ nhận NOT_READY. Bạn đã thay đầu vào của ca. Dừng phiên, kiểm CaseId và chạy mới thay vì thêm một Set Ready=false vào giữa tính năng đang điều tra.

## 9. Debug bằng một câu hỏi nhỏ và đúng đối tượng

### 9.1. Chọn đúng instance trước khi xem dây sáng

Với R1, mở BP_FlowPanel và chọn instance runtime của A trong bộ chọn đối tượng debug khi PIE chạy. Kiểm tên Actor và ngữ cảnh PIE; không chỉ nhìn tên class.

Một dây sáng cho biết có thực thi đi qua đoạn đang được quan sát. Nó không chứng minh:

- Mọi trường dữ liệu đều đúng.
- B không bị thay đổi ở đoạn khác.
- Hàm chỉ được gọi một lần.
- Một callback bất đồng bộ đã hoàn tất.
- Kết quả sẽ giống trong bản đóng gói.

Trong bàn thử, log có PanelId và trạng thái B riêng để bổ sung những điều animation dây không thể nói hết.

### 9.2. Đặt breakpoint tại ranh giới trước và sau lần ghi

Để điều tra call 2 của R1:

1. Đặt breakpoint trên node Set Count ở đường chấp nhận.
2. Chạy ca mới. Khi dừng call 1, xem BeforeLocal=0, Delta=1, CandidateLocal=1 rồi tiếp tục.
3. Khi dừng call 2, xác nhận Serial=2, BeforeLocal=1, Delta=2, CandidateLocal=3.
4. Step qua Set Count và xem giá trị sau bước ghi.
5. Step tiếp tới Return hoặc node nhận kết quả ở TraceStamp; so Before=1, After=3.
6. Tiếp tục tới call 3. Nó phải đi đường OVER_CAPACITY, không quay lại Set Count.

Breakpoint dừng trước node đang được chỉ vào không có nghĩa node ấy đã thay đổi biến. Ghi rõ “trước Set” hoặc “sau Set” trong ảnh và ghi chú, không chỉ chụp số 1 rồi nói After sai.

### 9.3. Watch là dữ liệu của ngữ cảnh debug, không phải đồng hồ giám sát vạn năng

Xem [Blueprint Debugging Example](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-debugging-example-in-unreal-engine?application_version=5.6) để đối chiếu ý nghĩa Watch và breakpoint. Thêm Watch cho Delta, BeforeLocal, CandidateLocal hoặc output After phù hợp. Pin chưa được đánh giá có thể chưa có dữ liệu; pin đã chạy trước đó có thể hiển thị lần đánh giá gần nhất. Kiểm node, instance và thời điểm trước khi diễn giải.

Nếu Watch của CandidateLocal ở lần bị từ chối còn một giá trị cũ, đừng kết luận nhánh chấp nhận vừa chạy. Lần từ chối không cần gán CandidateLocal. Bằng chứng quyết định là đường exec/Return cùng dữ liệu có ý nghĩa của chính lần đó.

Call Stack giúp xác định TraceStamp gọi TryStamp từ đâu. Execution Trace hỗ trợ lần ngược các node vừa chạy. Không dùng số lượng dòng stack hay tốc độ dây sáng làm số đo hiệu năng.

### 9.4. Khi biểu hiện và số thật không khớp

Ví dụ label của A vẫn 0/3 nhưng TraceState báo Count=3:

- Xem LabelValue có là A | 3/3 không.
- Nếu LabelValue đúng, kiểm Set Text có exec và Target đúng LabelText không.
- Nếu LabelValue sai, lần ngược dữ liệu vào Format Text.
- Nếu Count cũng sai, quay lại TryStamp; lỗi đã ở lớp dữ liệu trước hiển thị.
- Nếu đang chọn B để debug, sửa ngữ cảnh quan sát trước khi sửa graph A.

Sửa từ nơi nhỏ nhất có bằng chứng. Đừng thêm RenderLabel vào Tick để che việc thiếu một dây exec. Nó có thể làm label trông cập nhật nhưng phá mục tiêu đọc số lần áp dụng và không giải thích lỗi gốc.

## 10. Sequence không phải bộ chờ hoàn tất bất đồng bộ

### 10.1. Ý nghĩa trong R4 có điều kiện rõ ràng

R4 chỉ dùng function đồng bộ, phép gán và Print Text. Trong phạm vi ấy, thứ tự Then 0, Then 1, Then 2 đủ để đặt PRE trước lần sửa và POST sau nó.

Đó không phải lý do dùng Sequence như một hàng đợi công việc bất đồng bộ. Một nhánh có thể bắt đầu một việc chờ rồi trả quyền điều khiển, trong khi nhánh sau đã được gọi.

### 10.2. R5 là nhánh minh họa riêng trong EventGraph

Thêm CaseId=5 trong **Level EventGraph**, không đặt Delay bên trong các function đã tạo. Không gọi ResetCase hay TryStamp ở ca này.

```text
Sequence
  Then 0:
    Print Text "FL|R5|REQUEST"
    -> Delay (Duration = 0.2)
    -> Completed của Delay -> Print Text "FL|R5|LATE"

  Then 1:
    Print Text "FL|R5|NEXT"
```

[Delay](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/Utilities/FlowControl/Delay?application_version=5.6) có output Completed để tiếp tục đường chờ; ví dụ chỉ kích hoạt một lần nên không thử ngữ nghĩa gọi lặp trong lúc đang chờ.

Trong một phiên còn chạy và chỉ có lần kích hoạt này, thứ tự cần kiểm là REQUEST, NEXT, rồi LATE sau khi nhánh chờ được tiếp tục. Không dùng 0.2 làm cam kết thời gian đồng hồ chính xác, không suy từ thứ tự này rằng các nhánh chạy trên hai thread, và không đòi LATE phải xuất hiện nếu bạn đã dừng PIE trước đó.

Ca này tách khỏi thống kê dấu. Đường Then 1 không chờ LATE. Nếu một tính năng phải tiếp tục **sau kết quả** của thao tác chờ, nối phần tiếp theo vào đường hoàn tất tương ứng hoặc thiết kế tín hiệu kết quả rõ ràng. Thêm một Sequence hoặc một Delay ngẫu nhiên không tự tạo bằng chứng hoàn tất.

### 10.3. Không đem một phép kiểm demo thành luật kiến trúc

R5 chỉ minh họa ranh giới đọc exec. Tải asset, mạng hoặc hủy callback cần hợp đồng riêng; không suy ra chúng từ ba dòng log.

## 11. Bộ bàn giao phải phân biệt dự đoán và quan sát

### 11.1. Các đầu ra tối thiểu

Bàn giao một nhóm bằng chứng có cùng CaseId và phiên:

- Phiên bản engine, tên map và class.
- Ảnh toàn đường exec của ca, không cắt mất input của Switch hoặc Target.
- Ảnh TryStamp thấy bốn điều kiện và một đường chấp nhận.
- Bảng lời gọi Before/After/Reason lấy từ lần chạy.
- TraceState của A và B đối chứng, nếu ca có B.
- Một ảnh breakpoint ghi rõ trước/sau node nào.
- Ghi nhận phần chưa chạy, không có ảnh hoặc bị chặn.

Đây là hồ sơ mẫu đã điền **kỳ vọng**, không phải log chạy:

```json
{
  "fixture": "FlowLabelLab",
  "map": "/Game/FlowLabelLab/L_FlowLabelLab",
  "class": "/Game/FlowLabelLab/BP_FlowPanel",
  "case": "R1",
  "targetLabels": ["Panel_A", "Panel_B"],
  "component": "BP_FlowPanel.LabelText",
  "driver": "L_FlowLabelLab.LevelBlueprint.EventGraph",
  "engineVersionObserved": null,
  "executionStatus": "NOT RUN",
  "expected": {
    "A": {
      "count": 3,
      "requestSerial": 3,
      "acceptedCalls": 2,
      "rejectedCalls": 1,
      "renders": 3,
      "label": "A | 3/3"
    },
    "B": {
      "count": 0,
      "requestSerial": 0,
      "acceptedCalls": 0,
      "rejectedCalls": 0,
      "renders": 1,
      "label": "B | 0/3"
    },
    "requestReasons": ["ACCEPT", "ACCEPT", "OVER_CAPACITY"]
  },
  "expectedIndependentCases": {
    "R1": {"A": [3, 3, 2, 1, 3], "B": [0, 0, 0, 0, 1]},
    "R2": {"A": [2, 4, 1, 3, 2], "B": [0, 0, 0, 0, 1]},
    "R3": {"A": [0, 1, 0, 1, 1], "reason": "CLOSED"},
    "R4": {"preLive": 0, "capturedBefore": 0, "postLive": 2, "A": [2, 1, 1, 0, 2]},
    "R5": {"traceOrder": ["REQUEST", "NEXT", "LATE"], "panelMutation": false},
    "R6": {"A": [0, 1, 0, 1, 0], "reason": "NOT_READY", "label": "NOT STARTED"}
  },
  "counterOrder": ["Count", "RequestSerial", "AcceptedCount", "RejectedCount", "RenderCount"],
  "caseStatus": {"R1": "NOT RUN", "R2": "NOT RUN", "R3": "NOT RUN", "R4": "NOT RUN", "R5": "NOT RUN", "R6": "NOT RUN"},
  "observed": null,
  "evidence": [],
  "limits": [
    "Single-player PIE teaching fixture",
    "No runtime result has been recorded",
    "No packaged-build or performance conclusion"
  ]
}
```

Khi thực hành, bổ sung observed và evidence thật, giữ expected để so. Không ghi observed bằng expected rồi để executionStatus=PASS.

### 11.2. Điều kiện chấp nhận cho sản phẩm nhỏ

| Mã / lượt | Given — mốc đầu vào | When — thao tác kiểm | Then — điều kiện đạt và bằng chứng |
|---|---|---|---|
| FL-01 / dựng fixture | Map và class đúng đường dẫn; hai reference hợp lệ | Đọc Target ở bộ điều khiển và PanelId từng instance | A/B khác instance, cùng class; lưu ảnh reference và header log, không chọn theo thứ tự tìm Actor |
| FL-02 / R1–R4 | Phiên mới, InOpen đúng từng ca | Reset A và B trước yêu cầu, chụp TraceState | Count=0, Serial=0, AcceptedCount=RejectedCount=0, RenderCount=1; mốc này chưa chứa thống kê ca khác |
| FL-03 / R1 | A mở, Capacity=3, baseline FL-02 | Gửi 1, 2, 1 qua ba TraceStamp đúng Target | Reason=ACCEPT, ACCEPT, OVER_CAPACITY; A cuối [3,3,2,1,3] theo counterOrder; so cả output và text A |
| FL-04 / R2 | Phiên độc lập, A mở và rỗng | Gửi 0, -1, 4, 2 | A cuối [2,4,1,3,2]; ba từ chối không tới Set Count hoặc RenderLabel; đối chiếu từng Reason với Call |
| FL-05 / R3 | Reset A với InOpen=false | Gửi Delta=1 | CLOSED, Before=After=0, A cuối [0,1,0,1,1]; Watch IsOpen và Return chứng minh lý do mà label không biểu đạt |
| FL-06 / R1–R4 | B đã reset và không được cấp yêu cầu | Đọc TraceState B sau ca A | B giữ [0,0,0,0,1], label B; nếu khác, kiểm Target/điểm vào trước khi sửa phép cộng của A |
| FL-07 / R4 | CapturedBefore được gán trước yêu cầu | PRE → TraceStamp(2) → POST theo graph đồng bộ | PRE live=0/captured=0, POST live=2/captured=0; A cuối [2,1,1,0,2]; ảnh dây dữ liệu kèm cùng phiên log |
| FL-08 / R6 | Phiên mới, A chưa reset, Ready=false | Gửi Delta=1 rồi TraceState | NOT_READY, A cuối [0,1,0,1,0], text NOT STARTED; không lấy kết quả từ một phiên đã reset |
| FL-09 / R5 | Nhánh EventGraph độc lập, chỉ kích một lần và phiên còn chạy | Sequence gọi nhánh Delay và nhánh NEXT | REQUEST trước NEXT trước LATE; lưu trace, không đòi thời gian đồng hồ đúng 0.2 hoặc suy ra nhiều thread |
| FL-10 / chốt hồ sơ | Expected tách observed, từng CaseId có phiên riêng | So FL-01–09 và phạm vi bằng chứng | Chỉ PASS phần đã chạy và khớp; sai dữ kiện là FAIL, thiếu đầu vào/bằng chứng cần thiết là BLOCKED, chưa chạy là NOT RUN |

Các mảng số trong manifest và bảng cổng dùng đúng thứ tự counterOrder, không cộng các ca thành một tổng. R5 không reset hay gửi dấu; R6 phải chạy từ mặc định class. Giữ observed=null cùng NOT RUN cho đến khi có ghi nhận thực tế, còn R5 dừng phiên trước khi Delay tiếp tục phải được ghi nhận đúng là chưa có bằng chứng LATE, không lấy log của phiên khác bù vào.

Nếu khác biệt ở FL-07 xuất phát từ việc gọi cả hai lần Print trước TryStamp, ghi FAIL và sửa đường exec chứ không đổi expected để hợp thức hóa ca sai. Nếu TextRender không tồn tại hoặc reference Actor bị mất, đánh dấu BLOCKED ở phép kiểm liên quan; dừng lượt bị chặn, sửa đầu vào rồi bắt đầu một phiên mới với cùng baseline. Không thêm Tick, giả một output chấp nhận hoặc sửa thống kê để làm text trông đúng.

### 11.3. Vì sao chọn các ràng buộc này?

1. **Một bộ điều khiển Level, không input hay Tick:** giảm các điểm vào không nhìn thấy để người học tập trung vào dây đang đọc. Khi thêm input thật, phải chứng minh số lần kích hoạt thay vì giữ nguyên giả định ca.
2. **Chụp BeforeLocal trước khi sửa:** làm hợp đồng Before/After độc lập với số lần getter pure được cần ở graph phía gọi.
3. **Ba dấu và nhận toàn bộ hoặc từ chối:** các trường hợp biên kiểm được bằng tay; không trộn thêm quy tắc nhận một phần vốn cần output số lượng thực nhận.
4. **Hai instance và log có PanelId:** phát hiện Target nhầm mà một bảng duy nhất rất dễ che giấu.
5. **Render và Trace tách khỏi TryStamp:** có thể điều tra sai phần nhìn hoặc log mà không tạo thêm đường thay đổi luật.

## 12. Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả | Cách sửa và điểm kiểm |
|---|---|---|
| Có phép cộng nhưng Count luôn 0 | Chỉ cấp data, Set Count chưa có exec; biểu thức không tự ghi biến | Lần từ điểm vào tới Set Count, đặt breakpoint và kiểm đúng ca có được chấp nhận |
| Mọi yêu cầu đều nhận dù bảng đóng | Condition bị rút dây và còn hằng true; IsOpen không còn tham gia quyết định | Nối lại dữ liệu, chạy R3, xác nhận không chạm Set Count |
| Log Delta=2 nhưng hàm nhận 0 | Dòng log gõ hằng khác với pin đầu vào; báo cáo gây chẩn đoán sai | TraceStamp dùng cùng tham số Delta cho lời gọi và format; Watch pin tại Entry |
| Before bằng After mới | Get Count được đọc sau lần ghi; mất bằng chứng trạng thái đầu và dễ quy sai lỗi cho phép cộng | Set BeforeLocal ở đầu hàm và lấy output Before của đúng TryStamp |
| Candidate trong log lớn hơn số thật | Mạng pure đọc lại Count sau Set; log mang nghĩa mới khiến báo cáo tưởng một yêu cầu đã cộng thừa | Chụp CandidateLocal trước Set hoặc ghi Count sau Set theo đúng ý định |
| Log của call 3 vẫn dùng After của call 1 | Dây dữ liệu lấy từ node gọi cũ, trong khi exec đã sang lời gọi khác | Lần ngược từng trường từ Print của call 3, không chỉ nhìn dây exec |
| A không đổi nhưng B tăng | Target lời gọi hoặc Set thuộc B; đối chứng bị sửa và kết luận về A không còn đáng tin | Kiểm reference A/B và chọn đúng Debug Object; chạy lại với đối chứng |
| Label đúng nhưng AcceptedCount tăng thừa | Đường gameplay được kích nhiều lần; giao diện chỉ phản ánh trạng thái cuối | So RequestSerial và các call; bỏ các điểm vào khác khỏi ca chính |
| Count đúng nhưng text cũ | Format chỉ cấp data hoặc Set Text sai Target/thiếu exec; người quan sát có thể gửi lại dù luật đã nhận | So LabelValue, RenderCount rồi Set Text trên LabelText |
| Getter pure làm Count tăng | Getter vi phạm hợp đồng đọc; số lần đánh giá trở thành tác dụng ngoài ý muốn | Chuyển lệnh vào TryStamp impure, trả getter về đọc thuần |
| Dây trắng không sáng nên kết luận “không chạy” | Chọn sai instance debug hoặc điểm vào không thuộc đối tượng đang xem | Đối chiếu PanelId/log/breakpoint và ngữ cảnh PIE trước khi sửa |
| Watch chưa có số hoặc giữ số trước | Pin chưa được đánh giá trong ngữ cảnh đó hoặc hiển thị lần gần nhất; dễ gán nhầm cho ca hiện tại | Step tới consumer, ghi node/thời điểm và dùng output có ý nghĩa của lần gọi |
| Then 1 chạy trước khi Delay ở Then 0 hoàn tất | Sequence phát các đường theo thứ tự nhưng không join kết quả chờ | Dùng đường hoàn tất khi cần dữ liệu sau chờ; giữ R5 riêng |
| Không thấy gì khi CaseId=9 | Default Switch bị bỏ; lỗi chọn ca thành im lặng | Giữ nhánh UNKNOWN_CASE có CaseId, không tự chạy ca khác |
| Cộng số liệu R1 và R2 thành một lần chạy | Không reset hoặc trộn log của nhiều phiên; mất baseline | Dừng PIE giữa các ca, ghi CaseId và lọc bản ghi đúng phiên |
| Label `B \| 0/3` bị coi là lỗi vì A đã đủ dấu | Nhầm dữ liệu instance với mặc định class | Kiểm Target; B chính là đối chứng giữ nguyên trong ca này |

## 13. Bài thực hành

Các bài sau có đủ dữ kiện riêng. Hãy dự đoán trước, vẽ đường exec và nguồn dữ liệu rồi mới mở đáp án. Không cần sửa asset chính để giải các bài tư duy.

### Bài 1: dự đoán toàn bộ một ca mới

Một instance X có Capacity=4. ResetCase(true) đã đặt Count=0, Serial=0, AcceptedCount=0, RejectedCount=0, RenderCount=1. Thuật toán giống TryStamp của bài nhưng dùng Capacity=4.

Gửi lần lượt Delta 2, 3, 2, 1. Với mỗi lần, ghi Before, After, Reason và Serial. Sau cùng ghi Count, AcceptedCount, RejectedCount và RenderCount. Giả định không có lời gọi khác hoặc node chờ.

### Bài 2: phân biệt tính với ghi

Graph có Count=5, Delta=2. Một node Integer + lấy Count và Delta rồi nối data vào Value của Set Count. Không có dây exec tới Set Count. Event BeginPlay chỉ nối tới Print Text, trong đó đọc Count.

Graph còn một comment “Cộng trước khi in”. Dự đoán số in và giải thích cần sửa phần nào nếu ý định là in 7 sau khi ghi Count.

### Bài 3: thiết kế snapshot không bị đổi nghĩa

Trạng thái S ban đầu Count=1. Graph gọi:

```text
Print PRE với ReadCount
  -> TryStamp(1)
  -> Print POST với cùng node ReadCount
```

Capacity=3, Ready và IsOpen đều true. Người viết yêu cầu PRE và POST cùng in “Before=1”, đồng thời vẫn báo Count mới là 2.

Thiết kế lại nguồn dữ liệu và các bước exec tối thiểu. Không biến ReadCount thành hàm ghi hoặc hard-code số 1 vào log.

### Bài 4: tìm Target bị nhầm

A và B đã ResetCase(true), đều Count=0. Level graph gọi A.TraceStamp(1), sau đó một node TraceStamp có Target=B và Delta=2. Cuối cùng TraceState của A và B được gọi riêng. Các hàm không có lỗi nội bộ.

Viết Count, Serial, AcceptedCount, RejectedCount và RenderCount cuối của cả hai. Nếu người kiểm mong A=3, nguyên nhân nằm ở thuật toán TryStamp hay ở đâu?

### Bài 5: đọc thứ tự khi có nhánh chờ

Trong EventGraph mới, chỉ một sự kiện gọi Sequence:

- Then 0 in ALPHA, đi qua Delay 0.2 rồi in OMEGA.
- Then 1 in BETA.
- Then 2 in GAMMA.

Không có lời gọi khác và phiên vẫn chạy đủ lâu. Dự đoán quan hệ thứ tự giữa bốn bản ghi, chỉ ra điều không được suy ra về thời gian thực hoặc thread. Nếu GAMMA phải dùng kết quả được chuẩn bị ở OMEGA, bạn sửa cách nối nào?

### Bài 6: lập kế hoạch bằng chứng thay vì đoán từ label

Theo R1 chuẩn, A phải Count=3 và RenderCount=3. Bạn thấy label A | 1/3 nhưng chưa xem số thật. Debug Object đang là B; một Watch ở A.Get Count trong lần trước hiển thị 1.

Đề xuất ít nhất năm bước điều tra có thứ tự, nêu bằng chứng nào sẽ phân biệt:
- Count sai.
- Dữ liệu format sai.
- Set Text sai Target hoặc không được gọi.
- Chỉ là xem sai instance hoặc dữ liệu Watch cũ.

<details>
<summary>Đáp án gợi ý Bài 1–6</summary>

**Bài 1.** Bốn output lần lượt:

| Serial | Delta | Before | After | Reason |
|---:|---:|---:|---:|---|
| 1 | 2 | 0 | 2 | ACCEPT |
| 2 | 3 | 2 | 2 | OVER_CAPACITY |
| 3 | 2 | 2 | 4 | ACCEPT |
| 4 | 1 | 4 | 4 | OVER_CAPACITY |

Cuối: Count=4, AcceptedCount=2, RejectedCount=2, RenderCount=3. Hai lần chấp nhận có tổng Delta=4; hai lần bị từ chối không gọi RenderLabel. Serial đếm cả chấp nhận và từ chối.

**Bài 2.** In 5. Dữ liệu cấp vào một lệnh chưa chạy không làm Count thay đổi. Cần nối đường exec từ BeginPlay tới Set Count rồi tới Print Text; Value của Set nhận 5+2, Print đọc Count sau bước ghi. Comment và vị trí node không tham gia điều khiển.

**Bài 3.** Thêm Set CapturedBefore = ReadCount trước Print PRE. PRE và POST dùng CapturedBefore cho trường Before, còn POST dùng output After của đúng TryStamp hoặc đọc Count tại bước sau để báo số mới. CapturedBefore giữ 1 vì đã được lưu trước mutation; ReadCount vẫn chỉ đọc.

**Bài 4.** A: Count=1, Serial=1, AcceptedCount=1, RejectedCount=0, RenderCount=2. B: Count=2, Serial=1, AcceptedCount=1, RejectedCount=0, RenderCount=2. Thuật toán làm đúng trên từng đối tượng; Target của lời gọi thứ hai khác ý định. Đổi Expectation thành A=3 không giải quyết lỗi chọn đối tượng, cũng không nên cộng trạng thái B vào A sau ca để che lỗi.

**Bài 5.** Trong phạm vi đã nêu, ALPHA tới trước BETA, BETA trước GAMMA, OMEGA tới sau đoạn chờ. Không suy ra ba nhánh chạy song song trên ba thread hoặc OMEGA xảy ra đúng tại 0.2 giây đồng hồ. Nếu GAMMA cần kết quả sau OMEGA, đặt phần xử lý đó trên đường tiếp tục sau OMEGA thay vì Then 2 độc lập; các hệ bất đồng bộ phức tạp hơn cần tín hiệu hoàn tất có hợp đồng.

**Bài 6.** Một trình tự hợp lý:
1. Dừng phiên cũ, chọn CaseId=1 và xác nhận map/reference A/B.
2. Chạy mới, lọc log có Panel=A và chọn đúng runtime A trong Debug Object.
3. So ba output TryStamp và TraceState cuối; nếu Count khác 3, điều tra đường exec/Target của gameplay trước.
4. Nếu Count=3, xem LabelValue và RenderCount sau lời gọi thứ hai. LabelValue=1/3 cho thấy dữ liệu đọc/format hoặc thời điểm gọi còn sai.
5. Nếu LabelValue=3/3 nhưng Component hiện 1/3, đặt breakpoint tại Set Text, kiểm LabelText và pin Value sau Set LabelValue.
6. Chọn Watch có dữ liệu ở đúng node/thời điểm; không dùng số 1 của phiên trước làm bằng chứng hiện tại.
7. Lấy trạng thái B làm đối chứng, xác nhận không có node đang cấp kết quả của B cho label A.

Số bước không quan trọng bằng việc mỗi bước loại được một nhóm giả thuyết bằng dữ liệu.

</details>

## 14. Câu hỏi tự kiểm tra

1. Một node impure có đủ dây dữ liệu nhưng không được exec kích hoạt có tự thực hiện tác dụng không?
2. Target=Self trong TraceStamp của Panel_A nói đến class BP_FlowPanel hay instance A đang nhận lời gọi?
3. Vì sao một biến local BeforeLocal giúp giải thích Before/After tốt hơn dây Get Count chạy tới mọi log?
4. Có được dùng số lần đánh giá getter pure làm số lần cấp dấu không? Vì sao?
5. Condition để hằng true trên Branch khác gì nối IsOpen vào Condition?
6. Sequence Then 0 đứng trước Then 1 có bảo đảm mọi tác vụ chờ khởi động ở Then 0 đã hoàn tất không?
7. Một Watch chưa có dữ liệu hoặc đang hiện giá trị cũ cho phép kết luận gì về lần gọi hiện tại?
8. Một text đúng hoặc log đúng có đủ để báo toàn bộ ca kiểm PASS, bao gồm đối chứng B và bản đóng gói không?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–8</summary>

1. **Không.** Dữ liệu là đầu vào; với lệnh impure, cần đường thực thi phù hợp để gọi nó. Cần xem cả pin exec và điểm vào.
2. **Instance A.** Class định nghĩa hành vi, còn lời gọi cụ thể có đối tượng nhận cụ thể. Trạng thái B không tự đổi theo.
3. **Vì local được gán tại một điểm exec rõ ràng trước mutation.** Dây getter biểu diễn một phép đọc trạng thái khi dữ liệu được cần, không tự lưu số cũ cho các bước sau.
4. **Không.** Getter phải không có tác dụng phụ và số lần mạng pure được đánh giá không phải giao thức gameplay. Cấp dấu cần đi qua lệnh có đầu vào và kết quả rõ.
5. **Hằng true bỏ qua giá trị IsOpen.** Trong R3, bảng đóng vẫn có thể đi tiếp nếu bạn thay điều kiện bằng hằng; việc node Get IsOpen còn nằm gần đó không giúp gì.
6. **Không.** Thứ tự phát các đường không tự tạo phép chờ/join. Phải dùng đúng đường hoàn tất khi cần kết quả của tác vụ chờ.
7. **Chưa đủ để kết luận.** Cần xác nhận node đã được đánh giá, đúng instance/phiên và đúng thời điểm. Đường exec cùng output có nghĩa của lần gọi hiện tại mới hoàn thiện bằng chứng.
8. **Không.** Nó chỉ chứng minh phần được quan sát trong phạm vi đó. Phải so từng điều kiện chấp nhận; ca chưa chạy giữ NOT RUN, không mở rộng kết luận sang packaged build hay hiệu năng.

</details>

## 15. Checklist nghiệm thu

- [ ] Ghi đúng asset, graph, CaseId và instance trước khi đọc dây.
- [ ] Tìm được một điểm vào thực sự, không dùng vị trí node hoặc comment thay đường exec.
- [ ] Theo được đường chấp nhận và từng đường từ chối của TryStamp.
- [ ] Xác nhận Target của các lời gọi là A, B, Self hoặc LabelText đúng ý định.
- [ ] Phân biệt hằng trên pin, getter live, local snapshot và output của lời gọi đã chạy.
- [ ] Chụp BeforeLocal trước lần ghi Count; không lấy “Before” bằng getter sau mutation.
- [ ] Giữ ReadCount pure và không dùng số lần đánh giá của nó làm luật.
- [ ] TraceStamp lấy các output của đúng TryStamp và dùng cùng tham số Delta cho gọi lẫn log.
- [ ] Reset đầu mỗi ca và giữ thống kê độc lập; không gộp phiên R1 với R2.
- [ ] Kiểm B đối chứng, không chỉ nhìn label A.
- [ ] Đọc Watch với node/instance/thời điểm, phân biệt trước và sau breakpoint.
- [ ] Giữ R5 latent riêng và không dùng Sequence như tín hiệu hoàn tất.
- [ ] Ghi quan sát thật hoặc NOT RUN/BLOCKED; không nhận kết quả dự đoán là đã kiểm thử.
- [ ] Tắt hoặc gỡ công cụ debug thử không còn cần thiết trước khi đưa hành vi vào một tính năng khác.

## Tài liệu tham khảo

- [Nodes — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/nodes-in-unreal-engine?application_version=5.6): pin, dây exec/data, kiểu dữ liệu và kết nối.
- [Functions — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/functions-in-unreal-engine?application_version=5.6): input/output, pure/impure và graph function.
- [Function Calls — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/function-calls-in-unreal-engine?application_version=5.6): lời gọi Self, lời gọi trên đối tượng khác và phép tính pure.
- [Flow Control — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/flow-control-in-unreal-engine?application_version=5.6): Branch, Switch, Sequence và ý nghĩa các nhánh.
- [Blueprint Variables — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-variables-in-unreal-engine?application_version=5.6): kiểu biến, dữ liệu instance và pin biến.
- [Blueprint Debugging Example — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-debugging-example-in-unreal-engine?application_version=5.6): chọn đối tượng debug, breakpoint, Watch, Call Stack và Execution Trace.
- [Blueprint Best Practices — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-best-practices-in-unreal-engine?application_version=5.6): phạm vi local/class, tái sử dụng và ranh giới function với latent node.
- [Level Blueprint — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/level-blueprint-in-unreal-engine?application_version=5.6): graph theo Level và reference tới Actor đã đặt.
- [UFunctions — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/ufunctions-in-unreal-engine?application_version=5.6): ngữ nghĩa BlueprintPure và cảnh báo không coi pure là bộ nhớ cache.
- [Set Text — Text Render Component](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/Rendering/Components/TextRender/SetText): đúng loại Target và pin Value; trang API hiện hiển thị UE 5.9.
- [Print Text](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/Development/PrintText): đầu ra chẩn đoán và các tùy chọn log/màn hình; trang API hiện hiển thị UE 5.9.
- [Format Text](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/Utilities/Text/FormatText): argument có tên trong mẫu text; trang API hiện hiển thị UE 5.9.
- [Delay — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/Utilities/FlowControl/Delay?application_version=5.6): latent action, Duration và output Completed dùng trong ca R5 riêng.
