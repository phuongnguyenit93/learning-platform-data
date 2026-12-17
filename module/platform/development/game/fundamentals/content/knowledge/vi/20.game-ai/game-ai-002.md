# Máy trạng thái hữu hạn cho tuần tra, truy đuổi và chiến đấu

> **Trọng tâm bài học:** Một NPC dễ kiểm soát không phải là NPC có nhiều câu lệnh `if`, mà là NPC có đúng một trạng thái điều khiển tại một thời điểm, điều kiện chuyển rõ ràng và quyền ghi thế giới được giới hạn. **Nguyên tắc cốt lõi:** Hãy tách **quan sát → quyết định → thực hiện → phản hồi**, rồi kiểm tra từng ranh giới bằng một chuỗi tick có thể phát lại.

## Mục tiêu học tập

Sau khi hoàn thành, bạn có thể:

1. Vẽ một máy trạng thái hữu hạn với trạng thái, điều kiện bảo vệ, thứ tự ưu tiên, hành động vào/ra và chính sách cập nhật xác định.
2. Phân biệt vị trí thật trong thế giới game, quan sát hiện tại và dữ liệu đã nhớ; giải thích vì sao việc mất quan sát không cho phép đọc vị trí thật.
3. Dùng ngưỡng vào/giữ, thời hạn bộ nhớ và ranh giới tick để tránh hành vi rung mà không cấp thêm quyền ghi điểm.
4. Triển khai một ví dụ JavaScript chạy độc lập, không vượt điểm đích, chỉ có tối đa một chuyển trạng thái và một lần ghi điểm trong mỗi tick.
5. Kiểm tra các ca mất dấu, đổi thế hệ thực thể, tạm dừng, vô hiệu hóa và phát lại dữ liệu mà không phụ thuộc hoạt ảnh hay hình ảnh màn chơi.
6. Chỉ ra phần phải thay khi đưa mô hình vào engine: nguồn quan sát, điều hướng, motor, giao dịch gameplay và lớp trình bày.

Trong bài, các tên thường gặp như *patrol*, *chase* và *combat* chỉ là nhãn của hành vi **trong trò chơi**. Ví dụ xuyên suốt là một robot đồ chơi đi giữa các ô nhà kính, bám theo một biểu tượng hạt giống đang nhìn thấy và kích hoạt một vùng ghi điểm không bạo lực khi đủ gần. Không có vũ khí, thương tích hay mô phỏng hành động ngoài đời. Tên trạng thái trong mã là `PATROL`, `FOLLOW`, `TAG`, `RECOVER`, `RETURN`, `DISABLED` để làm rõ điều đó.

Sáu trạng thái không phải một bộ công thức áp dụng cho mọi trò chơi. Chúng là một mô hình đủ nhỏ để quan sát trọn vẹn, nhưng đủ nhiều tình huống để thấy các lỗi thật của FSM: đổi trạng thái liên tiếp trong một lượt, theo vị trí mà NPC chưa biết, khởi động lại bộ đếm mỗi khung hình, ghi điểm lặp và dùng nhầm một thực thể đã được tạo lại.

## 1. Bối cảnh và kiến thức cần có

Bạn nên biết biến, đối tượng, hàm, `switch`, mảng, vòng lặp cập nhật và ý nghĩa của tick cố định. Không cần học máy hoặc hệ thống tìm đường trước. Ví dụ chỉ di chuyển trên một hàng ô số nguyên nên không cần thư viện đồ họa.

**Đầu ra học tập:** một bảng chuyển trạng thái, một bản chạy có kiểm thử và một biên bản ngắn giải thích được một lần chuyển sai. “Robot trông có vẻ hợp lý” chưa phải bằng chứng rằng bộ điều khiển đúng.

## 2. Chọn trạng thái từ trách nhiệm, không từ tên hoạt ảnh

### 2.1. Máy trạng thái điều khiển là gì?

Một FSM đơn giản có:

- Tập trạng thái hữu hạn \(S\).
- Trạng thái khởi đầu \(s_0\).
- Dữ liệu đầu vào của lượt cập nhật.
- Các cạnh chuyển trạng thái có điều kiện.
- Hành động xảy ra khi vào, đang ở hoặc rời trạng thái.

Ta có thể viết ý tưởng như sau:

\[
(s_{t+1}, b_{t+1}, e_t)
= F(s_t, b_t, o_t)
\]

Trong đó:

- \(s_t\): trạng thái điều khiển, chẳng hạn `FOLLOW`.
- \(b_t\): dữ liệu bổ sung, chẳng hạn vị trí đã thấy, tick cuối thấy và hạn kết thúc.
- \(o_t\): snapshot quan sát hợp lệ của tick.
- \(e_t\): các sự kiện đã được mô hình xác nhận trong tick đó.

Về thuật ngữ chặt chẽ, khi thêm các biến dữ liệu như bộ đếm và bộ nhớ, ta đang dùng **FSM mở rộng**. Phần điều khiển vẫn hữu hạn; không cần tạo một trạng thái riêng cho từng vị trí hoặc từng giá trị bộ đếm. Việc liệt kê sáu nhãn không tự giải quyết tính đúng đắn: hàm chuyển và các bất biến mới quyết định hành vi.

### 2.2. Một trạng thái trả lời một câu hỏi chủ đạo

| Trạng thái | Câu hỏi đang giải quyết | Có di chuyển trong bản mẫu? | Có thể ghi điểm? |
|---|---|---|---|
| `PATROL` | Đang đi tiếp đến mốc nào của tuyến? | Có, tối đa một ô/tick | Không |
| `FOLLOW` | Đi về vị trí đã quan sát gần nhất hay kết thúc theo? | Có, hoặc chuyển trạng thái | Không |
| `TAG` | Vùng ghi điểm đang chuẩn bị có còn hợp lệ đến lúc xác nhận? | Không | Chỉ tại tick xác nhận hợp lệ |
| `RECOVER` | Đã hết khoảng nghỉ của lần kích hoạt trước chưa? | Không | Không |
| `RETURN` | Có quay về mốc gốc hay có quan sát mới được phép nhận? | Có, hoặc chuyển trạng thái | Không |
| `DISABLED` | Bộ điều khiển có được hoạt động trở lại không? | Không | Không |

Ở đây `TAG` bao gồm giai đoạn chờ trước xác nhận; `RECOVER` được tách riêng để việc nghỉ có một hợp đồng độc lập. Cũng có thể đặt chúng trong một trạng thái cha `ACTION`. Đừng thêm phân cấp trước khi nó giúp giảm lặp thực sự.

`Walk`, `Idle`, `Turn`, `Blink` thường là các trạng thái trình bày, không nhất thiết là trạng thái quyết định. Một NPC `FOLLOW` có thể đứng yên vì đã tới vị trí nhớ; một NPC `RETURN` có thể bị motor chặn. Nếu lấy “đang phát clip đi bộ” làm bằng chứng “đang tiến được”, bạn đang dùng kết quả của hệ thống khác thay cho dữ kiện gameplay.

### 2.3. Không ghép tất cả tổ hợp vào một enum

Giả sử NPC có sáu ý định, ba mức năng lượng, hai loại trang phục và bốn biểu cảm. Tạo \(6 \times 3 \times 2 \times 4 = 144\) trạng thái sẽ làm đồ thị khó đọc mà không tăng thông tin hữu ích.

Một cách tách phù hợp hơn:

- FSM ý định sở hữu mục đích và yêu cầu di chuyển.
- Mô hình tài nguyên sở hữu năng lượng.
- Lớp trình bày đọc vận tốc thực và trạng thái để chọn biểu cảm.
- Một chính sách toàn cục quyết định khi nào `DISABLED` thắng.

Tách hệ thống không có nghĩa là cho chúng tự ý cạnh tranh cùng ghi vị trí. Phải chỉ định một chủ sở hữu cuối cùng cho mỗi đại lượng. Ví dụ bản mẫu chỉ có hàm `step` ghi `x`; khi tích hợp engine, motor sẽ là chủ sở hữu vị trí thực còn FSM chỉ đề xuất đích.

## 3. Hợp đồng thời gian và dữ liệu của nhà kính

### 3.1. Các con số của mô hình

Bản mẫu có một hàng ô logic từ `0` đến `20`. Đây không phải mét, pixel hay tọa độ thiết bị.

| Tham số | Giá trị | Ý nghĩa |
|---|---:|---|
| Mốc gốc | `0` | Điểm trở về sau khi kết thúc nhiệm vụ |
| Tuyến lặp | `[0, 4]` | Đi qua hai mốc rồi lặp lại |
| Tốc độ | `1` ô/tick | Bước bị giới hạn để không vượt đích |
| Nhịp mô phỏng giả định | `10` tick/giây | Dùng để diễn giải; mã nhận tick, không nhận giây |
| Khoảng nhận theo mới | `4` ô, kể cả bằng | Dùng ở `PATROL`, `RETURN` và khi kết thúc nghỉ |
| Khoảng chấp nhận quan sát tiếp | `8` ô, kể cả bằng | Lọc sample do adapter gửi vào |
| Vùng nhiệm vụ | Cách gốc không quá `10` ô | Không kéo nhiệm vụ ra toàn bản đồ |
| Tuổi dữ liệu nhớ | Tối đa `3` tick | Tuổi `4` là hết hạn |
| Khoảng ghi điểm | Không quá `1` ô | Phải có sample hiện tại, đúng thực thể |
| Chuẩn bị | `2` tick sau khi vào `TAG` | Không ghi điểm ngay lúc vào |
| Nghỉ | `3` tick sau khi vào `RECOVER` | Không kích hoạt lại trong khoảng này |
| Nhật ký chuyển | Tối đa `16` bản ghi | Không tăng vô hạn theo thời gian chơi |

Ở nhịp minh họa 10 Hz, chuẩn bị hai tick là 0,2 giây. Con số này chỉ để người học đối chiếu tick, không phải khuyến nghị cân bằng hoặc cảm giác điều khiển. Đổi nhịp mà giữ nguyên số tick sẽ đổi thời lượng theo giây. Muốn giữ thời lượng thiết kế, phải biên dịch tham số giây sang tick bằng một quy tắc làm tròn đã chọn và kiểm thử lại các biên.

Mã chỉ tiến đúng một tick mỗi lần gọi. Nó không tự tính thời gian tường, không tự đuổi kịp một giây bị treo và không tự bỏ qua các tick. Vòng lặp game bên ngoài phải quyết định cách thực hiện các bước cố định hoặc giới hạn công việc khi thiết bị chậm.

### 3.2. Snapshot đầu vào

Mỗi lần gọi `step`, frame chứa:

- `tick`: đúng `a.tick + 1`.
- `scene`: mã ngữ cảnh trùng với phiên đang chạy.
- `enabled`: quyền hoạt động của bộ điều khiển.
- `paused`: có đóng băng thời gian mô phỏng không.
- `seen`: `null` hoặc một quan sát gồm `id`, `generation`, `x`, `eligible`.

`seen` không phải bản sao toàn bộ thế giới. Nó là **một sample đã được adapter của game lựa chọn**. Nếu game dùng kiểm tra tầm nhìn, nhóm tương tác, chướng ngại hay luật màn chơi thì adapter xử lý chúng trước khi gửi sample. Ví dụ không triển khai các phép truy vấn engine đó. Lọc khoảng cách trong `step` không thay thế kiểm tra che khuất.

`eligible` có nghĩa là biểu tượng hiện được luật chơi cho phép ghi điểm. Một biểu tượng có thể vẫn nhìn thấy nhưng đang khóa theo luật màn chơi. Không có sample và biết rõ sample không đủ điều kiện là hai thông tin khác nhau:

- `null`: không có thông tin mới; có thể giữ vị trí cũ một thời gian ngắn.
- Sample hiện tại có `eligible: false`: biết đối tượng không dùng được; xóa nhớ trong mô hình một-đối-tượng này.

Điểm thứ hai là một chính sách của bài, không phải quy tắc chung cho mọi bộ nhớ AI. Nếu adapter trả nhiều ứng viên, không được vô tình để một đối tượng không liên quan xóa bộ nhớ đối tượng đang theo; cần danh tính và chính sách lựa chọn rõ ràng hơn.

### 3.3. Tránh quyền biết mọi thứ

Sau khi thấy biểu tượng tại ô `4` ở tick `1`, robot chỉ nhớ ô `4`. Nếu tick sau adapter gửi `null`, robot không thể biết biểu tượng thật đã chuyển đến ô `12`. Đi về ô `4` là sử dụng ký ức; đi về ô `12` từ dữ liệu mà adapter không cung cấp là vượt hợp đồng thông tin.

Một lỗi rất dễ viết là lưu tham chiếu tới đối tượng sống trong thế giới. Khi thế giới đổi `object.x`, “ký ức” cũng đổi theo, dù NPC không có quan sát mới. Mã bên dưới chỉ sao chép khóa, tọa độ quan sát và tick. Nó không giữ đối tượng gốc.

Giữ cả `id` và `generation` để phân biệt:

- `seed:1`: lần tồn tại trước.
- `seed:2`: biểu tượng được tạo lại với cùng tên nhưng thế hệ khác.

Một lần chuẩn bị đã khóa `seed:1` không được ghi điểm cho `seed:2`. Cấp thế hệ mới là trách nhiệm của chủ sở hữu thực thể, không phải tự tăng khi một sample tạm biến mất.

## 4. Ngưỡng, tuổi nhớ và thứ tự ưu tiên

### 4.1. Ngưỡng vào khác ngưỡng giữ

Nếu dùng cùng một ngưỡng cho nhận theo và từ bỏ theo, nhiễu quanh ranh giới có thể làm trạng thái đổi liên tục. Bản mẫu dùng:

\[
r_{\text{acquire}} = 4,\qquad r_{\text{keep}} = 8
\]

Từ `PATROL`, sample ở khoảng `6` chưa cho phép nhận nhiệm vụ. Nhưng sau khi đã vào `FOLLOW`, sample trong khoảng `6` vẫn có thể cập nhật vị trí nhớ.

**Lưu ý về nghĩa của “giữ”:** ở đây `keep` là khoảng chấp nhận sample. Khi sample nằm xa hơn, robot không biết vị trí mới và chỉ giữ vị trí cũ đến hết TTL. Nó không lập tức đọc vị trí xa để đi tiếp. Nếu thiết kế muốn mất nhiệm vụ ngay khi quan sát xác nhận ra khỏi vùng, cần một thông tin “đã thấy rời vùng” riêng hoặc một quy tắc khác, không giả vờ `null` mang nghĩa đó.

Ngưỡng giữ cũng không tăng khoảng ghi điểm. Trong mọi trường hợp, ghi điểm vẫn cần sample hiện tại cách không quá một ô. Hysteresis làm ổn định quyết định, không tạo quyền tương tác từ xa.

### 4.2. Ranh giới thời gian phải có dấu bằng cụ thể

Tuổi của bộ nhớ tại tick \(t\):

\[
\text{age} = t - \text{seenAt}
\]

Bản mẫu giữ khi `age <= 3`, xóa khi `age > 3`. Với lần thấy cuối tại tick `1`:

- Tick `2`: tuổi `1`, còn dùng.
- Tick `3`: tuổi `2`, còn dùng.
- Tick `4`: tuổi `3`, còn dùng.
- Tick `5`: tuổi `4`, hết hạn.

Khi vào `TAG` ở tick `2`, đặt `commitAt = 4`. Tick `2` chỉ là lúc vào; không xác nhận trong cùng tick đó. Tick `3` còn chờ. Tick `4` phải kiểm tra lại sample rồi mới ghi điểm.

Nếu ghi điểm ở tick `4`, vào `RECOVER` ngay trong lượt đó và đặt `deadline = 7`. Các tick `5` và `6` vẫn nghỉ. Tick `7` có thể chuyển sang `FOLLOW` hoặc `RETURN`, nhưng không chạy luôn hành vi của trạng thái vừa vào. Đó là lựa chọn **tối đa một chuyển trạng thái mỗi tick** của bài.

Không có một quy tắc run-to-completion duy nhất cho mọi FSM. Chẳng hạn các bộ thực thi statechart có thể xử lý nhiều vi bước theo ngữ nghĩa riêng. Khi chọn một chuyển/tick, ta đổi một chút độ trễ có chủ đích để đổi lấy trace đơn giản. Đừng gọi mã mẫu là bộ thực thi SCXML; nó không triển khai tiêu chuẩn đó.

### 4.3. Ưu tiên toàn cục trước ưu tiên cục bộ

Theo thứ tự:

1. Kiểm tra frame; sai định dạng, sai tick hoặc sai ngữ cảnh thì từ chối.
2. Nếu tạm dừng, không tiến tick và không phát sự kiện.
3. Nếu `enabled` sai, vô hiệu hóa và hủy hành động chờ.
4. Nếu vừa bật lại từ `DISABLED`, chuyển `RETURN`; chưa nhận nhiệm vụ trong cùng tick.
5. Cập nhật quan sát/bộ nhớ và thực hiện quy tắc của trạng thái hiện tại.
6. Trả snapshot mới và sự kiện; không gọi ngược renderer hay callback gameplay trong lúc chọn cạnh.

Như vậy nếu tick `4` vừa là hạn xác nhận vừa có `enabled: false`, kết quả là `DISABLED`, không cộng điểm. Nếu cả `paused: true` và `enabled: false`, pause thắng trong API này: trạng thái giữ nguyên đến khi có bước không pause. Nếu sản phẩm cần vô hiệu hóa ngay cả trong pause, nên dùng một lệnh vòng đời riêng hoặc đổi ưu tiên và kiểm thử lại; không để điều đó phụ thuộc thứ tự callback tình cờ.

### 4.4. Bảng chuyển trọng yếu

Các điều kiện trong một hàng được đọc theo thứ tự từ trên xuống của trạng thái tương ứng.

| Từ | Điều kiện | Sang | Tác dụng quan trọng |
|---|---|---|---|
| Bất kỳ trạng thái hoạt động | `enabled` sai | `DISABLED` | Xóa hành động, hạn và bộ nhớ |
| `DISABLED` | `enabled` đúng, không pause | `RETURN` | Khởi động lại có một tick riêng |
| `PATROL` | Có sample được nhận trong 4 ô, trong vùng nhiệm vụ | `FOLLOW` | Chưa di chuyển theo trong tick chuyển |
| `FOLLOW` | Nhớ hết hạn hoặc được biết là không đủ điều kiện | `RETURN` | Không đi tiếp bằng dữ liệu cũ |
| `FOLLOW` | Vị trí nhớ nằm ngoài vùng nhiệm vụ | `RETURN` | Xóa nhớ, không mở rộng nhiệm vụ |
| `FOLLOW` | Có sample hiện tại, đủ điều kiện, trong 1 ô | `TAG` | Khóa danh tính và hạn xác nhận |
| `TAG` | Không còn sample phù hợp với khóa và khoảng | `RECOVER` | Hủy ghi điểm, vẫn có khoảng nghỉ |
| `TAG` | Còn phù hợp và đã đến hạn | `RECOVER` | Cộng đúng một điểm, phát một sự kiện |
| `RECOVER` | Chưa đến hạn | Giữ nguyên | Không xét kích hoạt mới |
| `RECOVER` | Đến hạn, có sample nhận được | `FOLLOW` | Không vào `TAG` trong cùng tick |
| `RECOVER` | Đến hạn, không có sample nhận được | `RETURN` | Quay về ở tick sau |
| `RETURN` | Có sample nhận được | `FOLLOW` | Nhận nhiệm vụ mới trong vùng cho phép |
| `RETURN` | Không nhận mới và đã về gốc | `PATROL` | Tuyến lặp tiếp tục theo chỉ số đã giữ |

Bộ nhớ có thể được cập nhật trong `RECOVER`, nhưng không vì thế mà ghi điểm. Tương tự, `PATROL` có thể nhận một sample quá xa ngưỡng bắt đầu; dữ liệu đó không đủ để tự chuyển sang `FOLLOW`. Phải phân biệt “có dữ liệu” với “được phép dùng dữ liệu cho quyết định này”.

## 5. Sơ đồ điều khiển và ranh giới hệ thống

Sơ đồ dưới diễn tả những nút quyết định quan trọng, không thêm một vòng chuyển đệ quy bên trong mỗi tick.

```mermaid
flowchart TD
  A["Frame của tick kế tiếp"] --> B["Kiểm tra tick, scene và kiểu dữ liệu"]
  B -->|Sai| X["Từ chối, giữ snapshot cũ"]
  B -->|Đúng| C["Đang tạm dừng?"]
  C -->|Có| Y["Không tiến mô phỏng, không sự kiện"]
  C -->|Không| D["Bộ điều khiển được bật?"]
  D -->|Không| OFF["DISABLED: hủy hành động và nhớ"]
  D -->|Có, trước đó tắt| RET["RETURN: về gốc hoặc nhận lại"]
  D -->|Có, đang hoạt động| E["Chụp sample và cập nhật tuổi nhớ"]
  E --> P["PATROL: đi các mốc ảo"]
  E --> F["FOLLOW: đi về vị trí đã biết"]
  E --> T["TAG: chờ và xác nhận vùng điểm"]
  E --> R["RECOVER: nghỉ đến deadline"]
  E --> RET
  P -->|Nhận sample gần| F
  F -->|Nhìn thấy trong vùng điểm| T
  F -->|Hết nhớ hoặc ngoài vùng nhiệm vụ| RET
  T -->|Xác nhận hoặc hủy| R
  R -->|Hết nghỉ, sample gần| F
  R -->|Hết nghỉ, không nhận được| RET
  RET -->|Về gốc| P
  RET -->|Nhận sample gần| F
  OFF -->|Bật ở tick sau| RET
```

Ở triển khai thực, nên tách ít nhất bốn biên:

**Adapter quan sát.** Lấy snapshot từ dữ liệu của game, không đưa cả cây scene vào FSM. Các truy vấn nên có phạm vi, nhóm và thời điểm rõ ràng.

**FSM quyết định.** Nhận snapshot, tạo ý định và yêu cầu hành động. Không trực tiếp mở audio, thay UI hay ghi transform ở nhiều nơi.

**Motor và luật gameplay.** Motor xác nhận di chuyển thực; chủ sở hữu gameplay xác nhận sự kiện tính điểm. Không coi một ý định là kết quả đã xảy ra.

**Trình bày.** Đọc trạng thái đã xác nhận và các sự kiện để phát hình/âm thanh. Hoạt ảnh có thể phản hồi chậm hoặc bị giảm chuyển động nhưng không được làm luật chờ vào một callback hình ảnh không được bảo đảm.

Bản mẫu cố tình đặt motor ô đơn giản và điểm trong cùng một hàm thuần theo snapshot để dễ học. Đây là sự gộp có giới hạn, không phải lời khuyên cho một scene lớn.

## 6. Ví dụ hoàn chỉnh: robot và biểu tượng hạt giống

**Hợp đồng ca mẫu:** bắt đầu từ `create("garden-1")`, xử lý bảy tick liên tiếp với sample `seen(1)`, luôn bật và không pause. Sản phẩm gồm toàn bộ chương trình ở mục 6.2, JSON mong đợi và bảng trace ở mục 6.3: cuối tick 7 là `FOLLOW`, điểm bằng `1`, action đã xóa. Mục 7 đối chiếu thêm hai ca độc lập, sáu lý do thiết kế và các nhánh từ chối/hủy; không ghép dữ kiện các ca ấy vào trace bảy tick này.

### 6.1. Cách chạy và phạm vi bằng chứng

Lưu duy nhất khối JavaScript dưới đây thành `fsm-garden.cjs` trong một thư mục thử của bạn rồi chạy `node fsm-garden.cjs` bằng môi trường Node.js hỗ trợ `structuredClone` và `node:assert/strict`.

Không cần package bên ngoài, tài nguyên tải mạng hay engine. Hàm `step` không đọc đồng hồ thật và không sinh ngẫu nhiên. Bộ kiểm thử phát lại dùng một bộ sinh số xác định riêng để tạo **dữ liệu thử**, không phải cho quyết định ẩn trong FSM.

Mô hình chỉ có một ứng viên quan sát do adapter chọn và một trục số nguyên. Nó **không** triển khai tìm đường, tránh vật cản, vật lý liên tục, đồ họa, cảm biến thật, mạng hay đồng bộ âm thanh.

### 6.2. Mã đầy đủ

```javascript
"use strict";
const assert = require("node:assert/strict");
const C = Object.freeze({
  home: 0, route: Object.freeze([0, 4]), maxX: 20,
  acquire: 4, keep: 8, leash: 10, memoryTicks: 3,
  startupTicks: 2, recoverTicks: 3, traceLimit: 16
});
const STATES = new Set([
  "PATROL", "FOLLOW", "TAG", "RECOVER", "RETURN", "DISABLED"
]);
const tokenKey = o => o.id + ":" + o.generation;
const distance = (a, b) => Math.abs(a - b);
const moveOne = (x, goal) => x + Math.sign(goal - x);
const integer = (x, lo, hi) =>
  Number.isSafeInteger(x) && x >= lo && x <= hi;
function freezeDeep(o) {
  if (o && typeof o === "object" && !Object.isFrozen(o)) {
    for (const value of Object.values(o)) freezeDeep(value);
    Object.freeze(o);
  }
  return o;
}
function create(scene = "garden-1") {
  assert.match(scene, /^[a-z][a-z0-9-]{0,31}$/);
  return freezeDeep({
    scene, tick: 0, state: "PATROL", x: 0, waypoint: 1,
    memory: null, action: null, deadline: 0,
    activation: 0, score: 0, trace: []
  });
}
function validateFrame(a, f) {
  assert.ok(STATES.has(a.state), "unknown state");
  assert.ok(f && typeof f === "object", "frame required");
  assert.equal(f.scene, a.scene, "stale scene");
  assert.ok(integer(f.tick, 1, Number.MAX_SAFE_INTEGER - 10));
  assert.equal(f.tick, a.tick + 1, "next simulation tick only");
  assert.equal(typeof f.enabled, "boolean");
  assert.equal(typeof f.paused, "boolean");
  assert.ok(f.seen === null ||
    (typeof f.seen === "object" && !Array.isArray(f.seen)));
  if (f.seen !== null) {
    assert.match(f.seen.id, /^[a-z][a-z0-9-]{0,31}$/);
    assert.ok(integer(f.seen.generation, 1, Number.MAX_SAFE_INTEGER));
    assert.ok(integer(f.seen.x, 0, C.maxX), "integer board cell");
    assert.equal(typeof f.seen.eligible, "boolean");
  }
}
function step(a, f) {
  validateFrame(a, f); // Never mutate a or f.
  if (f.paused) return freezeDeep({ state: a, events: [] });
  const n = structuredClone(a), events = [], t = f.tick;
  n.tick = t;
  function enter(next, reason) {
    if (next === n.state) return;
    const from = n.state;
    n.state = next;
    n.action = null;
    n.deadline = 0;
    if (next === "TAG") {
      n.activation++;
      n.action = {
        key: n.memory.key,
        id: n.scene + ":helper:" + n.activation,
        commitAt: t + C.startupTicks
      };
    }
    if (next === "RECOVER") n.deadline = t + C.recoverTicks;
    if (next === "RETURN" || next === "DISABLED") n.memory = null;
    const e = { type: "transition", tick: t, from, to: next, reason };
    events.push(e);
    n.trace.push(e);
    if (n.trace.length > C.traceLimit) n.trace.shift();
  }
  if (!f.enabled) {
    enter("DISABLED", "disabled");
    n.memory = null;
    return freezeDeep({ state: n, events });
  }
  if (n.state === "DISABLED") {
    enter("RETURN", "enabled-again");
    return freezeDeep({ state: n, events });
  }

  // f.seen is one observation selected by the game's perception adapter.
  // Null means "no usable visual sample", never a hidden world position.
  const o = f.seen &&
    distance(n.x, f.seen.x) <= C.keep ? f.seen : null;
  if (o && o.eligible) {
    n.memory = { key: tokenKey(o), x: o.x, seenAt: t };
  } else if (o && !o.eligible) {
    n.memory = null; // Known unavailable, not merely unseen.
  }
  if (n.memory && t - n.memory.seenAt > C.memoryTicks) {
    n.memory = null;
  }
  const withinHome = o && distance(o.x, C.home) <= C.leash;
  const acquire = o && o.eligible && withinHome &&
    distance(n.x, o.x) <= C.acquire;
  const currentTagSample = n.action && o && o.eligible &&
    withinHome && tokenKey(o) === n.action.key &&
    distance(n.x, o.x) <= 1;

  switch (n.state) {
    case "PATROL":
      if (acquire) enter("FOLLOW", "observed-in-acquire-range");
      else {
        n.x = moveOne(n.x, C.route[n.waypoint]);
        if (n.x === C.route[n.waypoint]) {
          n.waypoint = (n.waypoint + 1) % C.route.length;
        }
      }
      break;
    case "FOLLOW":
      if (!n.memory) enter("RETURN", "memory-expired-or-unavailable");
      else if (distance(n.memory.x, C.home) > C.leash) {
        enter("RETURN", "outside-task-area");
      } else if (o && o.eligible &&
        tokenKey(o) === n.memory.key && distance(n.x, o.x) <= 1) {
        enter("TAG", "observed-in-score-zone");
      } else {
        n.x = moveOne(n.x, n.memory.x);
      }
      break;
    case "TAG":
      if (!currentTagSample) enter("RECOVER", "score-window-cancelled");
      else if (t >= n.action.commitAt) {
        // This synchronous model owns both the score and the event.
        // A real world backend would validate/commit its own transaction.
        n.score++;
        events.push({
          type: "score", tick: t, id: n.action.id,
          token: n.action.key, value: 1
        });
        enter("RECOVER", "score-committed");
      }
      break;
    case "RECOVER":
      if (t >= n.deadline) {
        enter(acquire ? "FOLLOW" : "RETURN", "recovery-complete");
      }
      break;
    case "RETURN":
      if (acquire) enter("FOLLOW", "observed-on-return");
      else {
        n.x = moveOne(n.x, C.home);
        if (n.x === C.home) enter("PATROL", "home-reached");
      }
      break;
    default:
      throw new Error("unreachable state");
  }
  return freezeDeep({ state: n, events });
}

const seen = (x, generation = 1, eligible = true) =>
  ({ id: "seed", generation, x, eligible });
const frame = (a, observation = null, extra = {}) => ({
  tick: a.tick + 1, scene: a.scene, enabled: true, paused: false,
  seen: observation, ...extra
});
let checks = 0;
function eq(actual, expected) {
  checks++; assert.deepEqual(actual, expected);
}
function ok(value) { checks++; assert.ok(value); }
function throws(fn) { checks++; assert.throws(fn); }
function advance(a, o = null, extra = {}) {
  return step(a, frame(a, o, extra)).state;
}

// 1. Patrol does not overshoot, even at route ends.
let a = create();
const patrol = [];
for (let i = 0; i < 8; i++) {
  a = advance(a); patrol.push(a.x);
}
eq(patrol, [1, 2, 3, 4, 3, 2, 1, 0]);
eq(a.state, "PATROL");

// 2. One transition per tick; no score on entering the action.
a = create();
const sequence = [], scores = [];
for (let i = 0; i < 7; i++) {
  const r = step(a, frame(a, seen(1)));
  a = r.state;
  sequence.push(a.state);
  scores.push(...r.events.filter(e => e.type === "score"));
  ok(r.events.filter(e => e.type === "transition").length <= 1);
}
eq(sequence, ["FOLLOW", "TAG", "TAG", "RECOVER",
  "RECOVER", "RECOVER", "FOLLOW"]);
eq(scores, [{
  type: "score", tick: 4, id: "garden-1:helper:1",
  token: "seed:1", value: 1
}]);
eq(a.score, 1);

// 3. Missing sample uses only saved position, for ages 1, 2, 3.
a = advance(create(), seen(4));
const lost = [];
for (let i = 0; i < 7; i++) {
  a = advance(a); lost.push([a.tick, a.state, a.x]);
}
eq(lost, [
  [2, "FOLLOW", 1], [3, "FOLLOW", 2], [4, "FOLLOW", 3],
  [5, "RETURN", 3], [6, "RETURN", 2],
  [7, "RETURN", 1], [8, "PATROL", 0]
]);

// 4. Acquisition and retention are not the same threshold.
eq(advance(create(), seen(6)).state, "PATROL");
a = advance(create(), seen(4));
a = advance(a, seen(6));
eq([a.state, a.x, a.memory.x], ["FOLLOW", 1, 6]);
a = advance(a, seen(20)); // Beyond retention range; do not read x=20.
eq([a.state, a.x, a.memory.x], ["FOLLOW", 2, 6]);
a = advance(a, seen(2, 1, false));
eq([a.state, a.memory], ["RETURN", null]);

// 5. New generation or a missing sample cancels a pending score.
for (const observation of [seen(1, 2), seen(3), null, seen(1, 1, false)]) {
  let b = advance(advance(create(), seen(1)), seen(1));
  eq(b.state, "TAG");
  b = advance(b, observation);
  eq([b.state, b.score, b.action], ["RECOVER", 0, null]);
}

// 6. Pause preserves simulation time, including the action deadline.
a = advance(advance(create(), seen(1)), seen(1));
const paused = step(a, frame(a, seen(1), { paused: true }));
eq(paused.state, a);
eq(paused.events, []);
a = advance(paused.state, seen(1));
eq([a.tick, a.state, a.score], [3, "TAG", 0]);
a = advance(a, seen(1));
eq([a.tick, a.state, a.score], [4, "RECOVER", 1]);

// 7. Disable wins over a commit on exactly its scheduled tick.
a = create();
for (let i = 0; i < 3; i++) a = advance(a, seen(1));
a = advance(a, seen(1), { enabled: false });
eq([a.state, a.score, a.action, a.memory],
  ["DISABLED", 0, null, null]);
a = advance(a, seen(1));
eq([a.state, a.score], ["RETURN", 0]);
a = advance(a, seen(1));
eq(a.state, "FOLLOW");

// 8. Visible data outside the task area cannot prolong following.
a = advance(create(), seen(4));
for (const x of [8, 10, 10, 11]) a = advance(a, seen(x));
eq([a.tick, a.state, a.memory], [5, "RETURN", null]);

// 9. Reject malformed/stale frames without mutating the source.
a = create();
const before = JSON.stringify(a);
for (const patch of [
  { tick: 0 }, { tick: 2 }, { scene: "another-scene" },
  { enabled: 1 }, { paused: null }, { seen: seen(NaN) },
  { seen: seen(1.5) }, { seen: seen(-1) }, { seen: seen(21) },
  { seen: seen(1, 0) }, { seen: { ...seen(1), id: "bad:key" } },
  { seen: { ...seen(1), eligible: "yes" } }
]) throws(() => step(a, frame(a, null, patch)));
eq(JSON.stringify(a), before);
ok(Object.isFrozen(a) && Object.isFrozen(a.trace));
a = advance(a);
throws(() => step(a, { ...frame(a), tick: a.tick }));

// 10. Long trace: score/event accounting, finite logs, legal movement.
a = create("long-run");
const ids = new Set();
for (let i = 0; i < 1000; i++) {
  const previous = a;
  const r = step(a, frame(a, seen(1)));
  a = r.state;
  ok(STATES.has(a.state));
  ok(a.trace.length <= C.traceLimit);
  ok(distance(a.x, previous.x) <= 1);
  ok(a.score - previous.score >= 0 && a.score - previous.score <= 1);
  const commits = r.events.filter(e => e.type === "score");
  ok(commits.length <= 1);
  for (const e of commits) {
    ok(!ids.has(e.id)); ids.add(e.id);
  }
  eq(a.score, ids.size);
}
eq(a.score, 167);
eq(a.trace.length, 16);

// 11. Replaying identical synthetic input streams gives equal snapshots.
function replay() {
  let b = create("replay"), seed = 17;
  for (let i = 0; i < 500; i++) {
    seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0;
    const o = seed % 4 === 0 ? null : seen(seed % 21);
    b = advance(b, o, { enabled: seed % 31 !== 0 });
    ok(integer(b.x, 0, C.maxX));
    ok(b.trace.length <= 16);
  }
  return b;
}
eq(replay(), replay());

console.log(JSON.stringify({
  checks,
  sampleStates: sequence,
  firstScore: scores[0],
  longRunScore: 167,
  traceBound: 16
}, null, 2));
```

### 6.3. Kết quả mong đợi

Khi chạy nguyên khối trên, đầu ra là:

```json
{
  "checks": 8218,
  "sampleStates": [
    "FOLLOW",
    "TAG",
    "TAG",
    "RECOVER",
    "RECOVER",
    "RECOVER",
    "FOLLOW"
  ],
  "firstScore": {
    "type": "score",
    "tick": 4,
    "id": "garden-1:helper:1",
    "token": "seed:1",
    "value": 1
  },
  "longRunScore": 167,
  "traceBound": 16
}
```

`checks` đếm số lần gọi các hàm kiểm tra của ví dụ, bao gồm kiểm tra bất biến trong các vòng lặp. Nó không có nghĩa là có 8.218 kịch bản độc lập, không phải độ phủ mọi nhánh và không phải chứng nhận cho một engine.

Trong chuỗi đầu, sample luôn ở ô `1`, robot ở ô `0`:

| Tick | Trạng thái cuối | Điểm | Giải thích |
|---:|---|---:|---|
| 1 | `FOLLOW` | 0 | Nhận quan sát; chưa thực hiện luôn hành vi theo |
| 2 | `TAG` | 0 | Khóa `seed:1`, đặt `commitAt = 4` |
| 3 | `TAG` | 0 | Còn chuẩn bị, sample hiện tại vẫn hợp lệ |
| 4 | `RECOVER` | 1 | Xác nhận một lần, đặt hạn nghỉ bằng 7 |
| 5 | `RECOVER` | 1 | Chưa đến hạn |
| 6 | `RECOVER` | 1 | Chưa đến hạn |
| 7 | `FOLLOW` | 1 | Hết nghỉ và còn sample nhận được |

Sau đó nếu biểu tượng vẫn ở ô `1`, tick `8` vào `TAG`, tick `10` ghi điểm lần thứ hai. Với chuỗi liên tục 1.000 tick, các tick có điểm là `4, 10, 16, ... , 1000`. Số lần:

\[
1 + \frac{1000 - 4}{6} = 167
\]

Đây là kết quả của luật đồ chơi đã đặt, không phải kết quả đo hiệu năng hoặc mức nhịp hành động khuyến nghị cho game.

### 6.4. Vì sao điểm không lặp trong giai đoạn chờ?

Không phải vì renderer tự ngăn. Trong `TAG` chỉ có một nhánh có thể cộng điểm. Khi nhánh đó chạy, ngay trong cùng lần gọi, trạng thái chuyển sang `RECOVER` và `action` được xóa. Tick tiếp không thể chạy lại nhánh của `TAG`.

Khóa `scene:helper:activation` giúp một consumer nhận biết cùng một sự kiện, nhưng **không tự tạo exactly-once cho cả hệ thống**. Bản mẫu đã cộng `n.score` trước khi trả sự kiện; consumer bên ngoài nên dùng sự kiện cho trình bày hoặc projection có cơ chế chống lặp. Nếu consumer lại cộng vào cùng bộ điểm thì bạn tạo hai chủ sở hữu.

Đối với backend gameplay có thể từ chối, không nên sao chép nguyên cách `n.score++` rồi hy vọng backend sẽ đồng ý. Cần tách ý định, kết quả xác nhận và trạng thái chờ phù hợp. Ví dụ một lệnh có `activationId` được bộ luật thế giới xử lý đồng bộ trong tick, hoặc một yêu cầu bất đồng bộ có ngữ cảnh và cơ chế hủy. Điều đó nằm ngoài mã nhỏ hiện tại.

## 7. Phân tích ca thực hành từ đầu vào đến kết luận

### 7.1. Ca A: mất sample nhưng không đọc vị trí thật

**Đầu vào độc lập:**

- Bắt đầu từ `create()`.
- Tick `1` có sample `seen(4)`.
- Từ tick `2` đến `8`, sample bằng `null`.
- Luôn bật, không pause, không đổi scene.

**Đầu ra cần giải thích:**

| Tick | Trạng thái cuối | Ô robot | Ô nhớ |
|---:|---|---:|---|
| 1 | `FOLLOW` | 0 | 4 |
| 2 | `FOLLOW` | 1 | 4 |
| 3 | `FOLLOW` | 2 | 4 |
| 4 | `FOLLOW` | 3 | 4 |
| 5 | `RETURN` | 3 | Đã xóa |
| 6 | `RETURN` | 2 | Không có |
| 7 | `RETURN` | 1 | Không có |
| 8 | `PATROL` | 0 | Không có |

Tại tick `5`, robot **không** đi nốt đến ô `4` rồi mới hết nhớ. Luật kiểm tra tuổi chạy trước hành vi trạng thái. Cũng không đi về gốc trong cùng tick chuyển sang `RETURN`. Bản trace vì thế chỉ ra chính xác cái giá một tick của chính sách đã chọn.

Nếu một lập trình viên chỉ kiểm tra rằng cuối cùng robot về gốc, họ có thể bỏ sót việc robot đã đọc vị trí ẩn trong ba tick trung gian. Cần kiểm tra cả đường đi và dữ liệu nhớ, không chỉ trạng thái kết thúc.

### 7.2. Ca B: thế hệ mới không kế thừa lần chuẩn bị cũ

**Đầu vào độc lập:**

- Tick `1` và `2` đều có `seen(1, 1)`.
- Tick `3` có `seen(1, 2)`.
- Các điều kiện khác giữ mặc định.

Ở cuối tick `2`, action khóa `seed:1`. Sang tick `3`, sample `seed:2` có thể làm mới bộ nhớ quan sát nhưng **không khớp khóa action**. Kết quả là `RECOVER`, điểm `0` và action `null`. Không có sự kiện điểm.

Đây là lý do cần phân biệt:

- “Đang thấy một biểu tượng ở gần.”
- “Đang thấy đúng lần tồn tại mà lần kích hoạt này đã khóa.”

Hai phát biểu không tương đương. Việc đổi màu hoặc đổi vị trí không nhất thiết làm đổi generation; việc hủy rồi tạo lại thực thể mới thì phải có danh tính vòng đời mới.

### 7.3. Sáu quyết định thiết kế và cái giá của chúng

**Một: chỉ một chuyển trạng thái mỗi tick.** Trace đơn giản, không có chuỗi `FOLLOW → TAG → RECOVER` trong cùng lượt. Đổi lại, việc nhận nhiệm vụ rồi bắt đầu hành động có một bước trễ có chủ đích. Nếu cần chuỗi tức thời, phải thêm giới hạn số vi bước, thứ tự ưu tiên và kiểm thử chu kỳ; đừng chỉ thêm `while` không giới hạn.

**Hai: nhớ tọa độ snapshot chứ không giữ tham chiếu.** NPC không được cập nhật vị trí mới ngoài quan sát. Đổi lại, việc đi tới chỗ cũ có thể trông “không tối ưu”; đó là đặc điểm của thông tin hạn chế. Người thiết kế có thể thêm dấu hiệu đọc được thay vì cấp quyền biết mọi thứ.

**Ba: hủy vùng điểm khi sample mất hoặc không khớp.** Không ghi điểm vào một vật không còn được xác nhận. Đổi lại, jitter của adapter có thể làm hành động bị hủy. Sửa bằng hợp đồng sensor, ngưỡng hoặc chính sách chuẩn bị thích hợp; không dùng TTL của hành vi theo để ngầm cho phép điểm.

**Bốn: hủy cũng phải nghỉ.** Nếu cho hủy xong lập tức kích hoạt lại, NPC có thể chớp pha chuẩn bị mỗi tick. Khoảng nghỉ chặn vòng đó. Đổi lại, người chơi có thể quan sát và tận dụng nhịp nghỉ; trong game đó thường là một phần của tính dễ đọc, không phải lỗi cần che giấu.

**Năm: tách nhận nhiệm vụ và vùng nhiệm vụ.** Một sample gần NPC nhưng nằm ngoài khu vực được giao không kéo robot đi mãi. Đổi lại, biên khu vực trở thành một tình huống thiết kế cần truyền đạt. Hãy dùng bố cục hoặc biểu tượng trạng thái, không để NPC đổi ý mà không có tín hiệu.

**Sáu: snapshot bất biến và nhật ký giới hạn.** Dữ liệu cũ không bị sửa ngoài ý muốn; trace không phình theo phiên chơi. Đổi lại, `structuredClone` và đóng băng toàn bộ ở mỗi tick có chi phí. Đây là lựa chọn kiểm chứng cho bài nhỏ, không phải kiến trúc tối ưu cho hàng nghìn NPC.

### 7.4. Những nhánh ngoại lệ phải có kết quả

| Ngoại lệ | Kết quả bản mẫu | Điều phải quyết định thêm khi tích hợp |
|---|---|---|
| Sai tick hoặc sai scene | Ném lỗi trước khi sửa snapshot | Biên runtime ghi lỗi, bỏ packet hay dừng phiên debug? |
| Sample tọa độ không hợp lệ | Từ chối toàn frame | Adapter có cần loại sample và báo lý do trước không? |
| Mất sample trong `TAG` | Hủy sang `RECOVER`, không điểm | Giảm nhiễu quan sát mà không kéo dài quyền tương tác |
| Pause đúng tick xác nhận | Không tiêu thụ tick, không điểm | UI và âm thanh có dùng cùng chính sách pause không? |
| Disable đúng tick xác nhận | Hủy, không điểm | Cleanup VFX/audio ở đâu, và có bảo đảm gọi đúng một lần? |
| Đường về bị chặn trong engine | Bản mẫu chưa mô phỏng | Timeout, thử lại có giới hạn và điểm dự phòng là gì? |

Không đặt tên “ngoại lệ” rồi bỏ lửng. Một hệ thống hoàn chỉnh phải cho biết snapshot, ý định và sự kiện còn lại là gì sau mỗi nhánh đó.

## 8. Entry, update và exit: nơi sở hữu tác dụng phụ

### 8.1. Việc chỉ làm một lần khi vào trạng thái

Khi vào `TAG`:

- Tăng số lần kích hoạt.
- Chụp khóa biểu tượng.
- Tạo mã sự kiện của lần kích hoạt.
- Đặt hạn xác nhận bằng tick hiện tại cộng số tick chuẩn bị.

Khi vào `RECOVER`:

- Xóa action cũ.
- Đặt deadline nghỉ một lần.

Nếu đặt `deadline = currentTick + recoverTicks` trong mỗi lần cập nhật `RECOVER`, deadline luôn chạy trước NPC; nó không bao giờ hết nghỉ. Cùng lỗi xảy ra với bộ đếm chuẩn bị nếu cứ đặt lại `commitAt`.

Nên xem entry là một phép biến đổi có chủ sở hữu, không phải callback tùy ý gọi âm thanh, tạo đối tượng và phát tín hiệu đồng bộ đến mọi hệ thống. Trong ví dụ, `enter` chỉ thay snapshot cục bộ và ghi sự kiện; không có code ngoài nào được phép chen vào giữa thao tác đó.

### 8.2. Việc phải dọn khi ra

`enter` trong bản mẫu xóa action và deadline trước khi thiết lập dữ liệu của trạng thái mới. Điều này giúp `RETURN` không mang một action cũ có thể vô tình được consumer dùng lại.

Trong engine, còn có thể phải hủy:

- Hiệu ứng chuẩn bị gắn với một activation.
- Subscription sự kiện hoặc yêu cầu đường đi thuộc trạng thái cũ.
- Ý định vận tốc của tick trước.
- Một yêu cầu bất đồng bộ chưa hoàn tất.

Không phải mọi lần chuyển đều hủy mọi thứ. Đường đi có thể thuộc nhiệm vụ dài hơn một trạng thái; âm thanh môi trường có thể thuộc scene. Quy tắc là **dọn theo chủ sở hữu**, không dọn theo danh sách đối tượng tình cờ thấy trong scene.

### 8.3. Tránh tái nhập trong lúc chuyển

Giả sử entry phát một signal đồng bộ, listener lập tức gọi `changeState` lần nữa, rồi entry ban đầu tiếp tục chạy. Kết quả có thể là trạng thái `RETURN` nhưng action của `TAG` lại được gắn vào sau đó.

Một giải pháp đơn giản cho dự án nhỏ:

1. Chụp đầu vào thành snapshot.
2. Tính và áp dụng một chuyển cục bộ.
3. Kết thúc thay đổi trạng thái.
4. Phát danh sách sự kiện ra ngoài sau.
5. Mọi lệnh phát sinh từ listener được đưa vào hàng đợi cho ranh giới cập nhật kế tiếp.

Nếu sản phẩm yêu cầu phản ứng đồng bộ trong cùng tick, hãy đặt nó trong transaction được quy định rõ, không để callback hình ảnh tự sửa FSM đang chạy.

### 8.4. Dữ liệu trạng thái không phải API công khai tùy ý

Ví dụ dùng `Object.freeze` và clone để chỉ nhận snapshot do `create` hoặc `step` sinh ra. `validateFrame` kiểm tra đầu vào frame; nó **không** phải một trình nạp save file kiểm tra toàn bộ snapshot tùy ý.

Đừng đọc một JSON cũ rồi truyền trực tiếp vào `step` chỉ vì trông có các field đúng tên. Save/load cần kiểm tra phiên bản schema, phạm vi số, trạng thái hợp lệ và quan hệ giữa action với deadline. Một frame hợp lệ không thể cứu một snapshot giả mạo đã có điểm vô hạn hoặc action thiếu khóa.

Tương tự, `scene` trong bài là một token ngữ cảnh do caller cấp; nó không tự bảo đảm độc nhất. Khi tạo lại cùng NPC trong cùng vùng tên, hệ thống thật cần thêm generation của NPC hoặc token vòng đời. Không đặt lại `activation` về `0` trong cùng vùng tên rồi mong mã sự kiện không trùng.

## 9. Tích hợp vào engine mà không thay đổi nghĩa của mô hình

### 9.1. Một nhịp quyết định có thời gian xác định

Trong Godot, công việc liên quan chuyển động vật lý cần phối hợp với nhịp physics, không phụ thuộc số lần vẽ hình. Trong Unity cũng phải phân biệt cập nhật mỗi frame và cập nhật theo bước cố định. Đó là lý do ví dụ định nghĩa tick rõ ràng, không phải tuyên bố rằng hai engine có cùng thứ tự callback. [Godot: Physics introduction](https://docs.godotengine.org/en/stable/tutorials/physics/physics_introduction.html), [Unity: Manage time and frame rate](https://docs.unity.com/en-us/engine/6000.0/manual/scripting/managing-time-and-frame-rate).

Một thứ tự tích hợp có thể là:

1. Lấy kết quả thế giới của bước đã xác nhận.
2. Tạo observation với tick và ngữ cảnh.
3. Chạy FSM một lần.
4. Gửi ý định đến motor/luật gameplay.
5. Xác nhận kết quả di chuyển và giao dịch.
6. Gửi snapshot hiển thị/sự kiện cho renderer, UI và audio.

Thứ tự cụ thể tùy game, nhưng cần ghi rõ sample phản ánh thế giới trước hay sau chuyển động. Nếu một bên dùng khoảng cách trước bước còn bên khác dùng vị trí sau bước, các lỗi “chỉ đôi khi ở ranh giới” sẽ rất khó truy.

### 9.2. Thay `moveOne` bằng motor có kết quả

`moveOne` của bài luôn thành công trên một hàng không vật cản. Engine không có bảo đảm ấy. Với một body do mã điều khiển, motor có thể nhận vận tốc mong muốn rồi trả vị trí/vận tốc thực, trạng thái bị chặn và các thông tin tiếp xúc phù hợp. Godot cung cấp `CharacterBody2D` với API hỗ trợ chuyển động và xử lý va chạm; chính mã game vẫn phải đặt luật sử dụng nó. [Godot: CharacterBody2D](https://docs.godotengine.org/en/stable/classes/class_characterbody2d.html).

Nếu motor không tiến được:

- Không cập nhật “đã đến mốc” từ đích mong muốn.
- Không phát hoạt ảnh chạy theo độ dài yêu cầu mà quên vận tốc thực.
- Không đổi sang `TAG` chỉ vì yêu cầu theo đã kéo dài đủ lâu.
- Có một hợp đồng “không tiến được” với thời hạn, số lần thử và fallback.

Không cần nhét mọi chi tiết va chạm vào FSM. Cho FSM dữ liệu kết quả đủ để chọn nhiệm vụ kế tiếp, còn giải quyết trượt tường hoặc mặt dốc vẫn ở motor.

### 9.3. Điều hướng không đồng nghĩa quyết định trạng thái

`FOLLOW` quyết định **muốn đi về đâu** dựa trên thông tin NPC có. Hệ thống đường đi quyết định **đường có thể đi**, motor quyết định **thực tế đi được bao nhiêu**. Ba câu hỏi này khác nhau.

NavigationAgent trong Godot hỗ trợ đường đi, đi theo đường và tránh tác nhân; nó không tự di chuyển node cha. Vì thế không nên vừa cho FSM đặt transform, vừa cho motor dùng đường đi từ agent, vừa cho hoạt ảnh root motion ghi vị trí. [Godot: Using NavigationAgents](https://docs.godotengine.org/en/stable/tutorials/navigation/navigation_using_navigationagents.html).

Một callback đường đi muộn phải mang mã yêu cầu, tick/phiên hoặc revision cần thiết. Khi NPC đã `RETURN` hoặc sang scene khác, kết quả cũ không được tự bật lại `FOLLOW`. Có thể hủy yêu cầu khi exit và vẫn kiểm tra token khi kết quả đến; hủy không phải lúc nào cũng ngăn mọi callback đã được xếp hàng.

### 9.4. Máy hoạt ảnh là consumer, không tự thay luật AI

Một graph hoạt ảnh cũng có state và transition, nhưng điều đó không có nghĩa nó nên sở hữu toàn bộ ý định NPC. Các công cụ như Unity Animator hoặc Godot AnimationTree chủ yếu tổ chức phát/trộn hoạt ảnh; ta có thể truyền tham số từ trạng thái gameplay đã xác nhận sang chúng. [Unity: State machine basics](https://docs.unity.com/en-us/engine/6000.0/manual/animation-section/animation-mecanim/animation-animator-controller/animation-state-machines/state-machine-basics), [Godot: Using AnimationTree](https://docs.godotengine.org/en/stable/tutorials/animation/animation_tree.html).

Ví dụ:

- Vận tốc thực chọn mức trộn đứng/đi.
- Vào `TAG` tạo một cue chuẩn bị mang activation ID.
- Sự kiện điểm đã xác nhận tạo cue ghi điểm.
- Vào `RECOVER` chuyển nhịp trình bày nhưng không tự cộng điểm.
- Vô hiệu hóa hủy cue còn thuộc activation cũ.

Nếu dùng animation marker để đề nghị một bước gameplay, marker cần đi qua điều kiện hợp lệ của hệ thống gameplay. Không để một clip chạy lặp phát nhiều lệnh điểm mà không có identity và giới hạn.

### 9.5. Pause và vòng đời không chỉ là dừng `update`

Trong Godot, process mode và trạng thái pause ảnh hưởng đến các callback, nhưng signal vẫn có thể gọi listener. Vì thế “NPC đang pause” không có nghĩa mọi callback từ bên ngoài đã biến mất. [Godot: Pausing games and process mode](https://docs.godotengine.org/en/stable/tutorials/scripting/pausing_games.html).

Dùng token scene/life và kiểm tra khi nhận lệnh. Với callback cũ, có thể bỏ qua hoặc ghi lý do debug thay vì phá dữ liệu mới. Khi tháo node, dọn các subscription thuộc node, nhưng vẫn giữ cơ chế xác minh ngữ cảnh tại biên nhận.

### 9.6. Không nhầm replay của hàm thuần với tính quyết định của engine

Bộ kiểm thử chứng minh rằng cùng một chuỗi frame cho cùng một snapshot trong **mô hình này**. Nó không chứng minh vật lý engine, lịch thread, thứ tự danh sách ứng viên hay network sẽ giống nhau trên mọi máy.

Để tái hiện lỗi tích hợp, cần lưu đầu vào đã được chuẩn hóa: tick, mã ngữ cảnh, khóa ứng viên được chọn, vị trí quan sát, trạng thái motor và lệnh được chấp nhận. Nếu ghi “nhìn thấy hạt giống” mà không ghi cái nào và phiên bản nào, trace không đủ để phát lại.

## 10. Kiểm thử theo bất biến trước khi chỉnh cảm giác chơi

### 10.1. Phân lớp kiểm tra

| Lớp | Câu hỏi | Ví dụ trong bài | Không suy ra được |
|---|---|---|---|
| Kiểm tra dữ liệu | Frame có đúng miền và đúng tick? | Tọa độ phân số/NaN bị từ chối | Sensor ngoài engine đã đúng |
| Chuyển đơn | Guard này dẫn tới cạnh nào? | Mất sample trong `TAG` thì hủy | Cả phiên không bao giờ sai |
| Chuỗi | Kết quả qua nhiều tick có đúng không? | Mất nhớ rồi về gốc | Tìm đường trên bản đồ phức tạp |
| Bất biến | Điều gì phải luôn đúng? | Trace không quá 16, bước không quá 1 | Đồ họa không bị giật |
| Phát lại | Cùng đầu vào có cùng đầu ra? | 500 frame giả lập lặp hai lần | Vật lý đa nền tảng tuyệt đối xác định |
| Tích hợp | Các hệ thống có cùng hợp đồng? | Motor thật, pause, animation cue | Đã cân bằng trải nghiệm người chơi |

Cần cả ca thành công và ca không xảy ra tác dụng phụ. “Điểm bằng 0 sau khi hủy” quan trọng không kém “điểm tăng khi hợp lệ”.

### 10.2. Những biên phải bắn trúng

- Khoảng cách bằng ngưỡng, nhỏ hơn một đơn vị, lớn hơn một đơn vị.
- Tick ngay trước hạn, bằng hạn và sau hạn.
- Sample biến mất lúc vào `TAG` hoặc ngay tick xác nhận.
- Cùng ID nhưng generation khác.
- Disable đúng tick có thể ghi điểm.
- Pause lặp nhiều frame nhưng không tiêu thụ tick.
- Lệnh tick trùng và lệnh của scene cũ.
- Dữ liệu không hợp lệ không sửa snapshot ban đầu.

Không dùng tổng số kiểm tra để thay bảng phủ điều kiện. Hai nghìn lượt xác nhận `x >= 0` không thay cho một ca generation thay đúng lúc xác nhận.

### 10.3. Nhật ký đủ lý do, không ghi tất cả vô hạn

Trace của bài lưu tick, trạng thái cũ/mới và reason. Khi điều tra một lỗi, có thể chụp thêm một vòng đệm nhỏ với:

- Khóa sample đã chọn và tuổi nhớ.
- Khoảng cách đã dùng cho từng guard.
- Deadline hiện tại.
- Ý định motor và độ dời thực.
- Mã action hoặc yêu cầu đường đi.

Tách thông tin debug này khỏi tín hiệu dành cho người chơi. Người chơi cần một dấu hiệu rõ robot đang nhận nhiệm vụ hay đang nghỉ; họ không cần nhìn tất cả biến nội bộ. Ngược lại, một biểu tượng “đang theo” trên màn hình không thay thế trace để lập trình viên biết vì sao guard thắng.

### 10.4. Hiệu năng: số trạng thái không phải chi phí lớn nhất

Một `switch` sáu nhánh thường không phải điều cần tối ưu đầu tiên. Chi phí có thể nằm ở truy vấn scene, đường đi, clone dữ liệu, phân bổ đối tượng hoặc cập nhật trình bày. Không kết luận “FSM chậm” chỉ vì cùng frame có nhiều NPC.

Bản mẫu clone và deep-freeze để thuận kiểm chứng. Đối với số lượng lớn, có thể dùng cấu trúc trạng thái cố định, bộ đệm ghi/đọc riêng và giới hạn trace. Chỉ thay sau khi đo trên build và thiết bị mục tiêu.

Nếu giảm tần số quyết định, deadline và giao dịch một lần không được mất đi. Có thể cập nhật ý định ít hơn nhưng vẫn xử lý lịch hành động ở tick gameplay cần thiết. Nếu bỏ qua từ tick `3` sang tick `5` trong một API yêu cầu tick kế tiếp, mã mẫu từ chối; đó là đúng hợp đồng hiện tại. Muốn hỗ trợ bước nhảy cần thiết kế interval semantics mới và kiểm tra mọi mốc bị vượt, không sửa dấu `==` thành `>=` rồi coi là đủ.

## 11. Lỗi thường gặp và cách sửa

| Biểu hiện | Nguyên nhân có thể kiểm chứng | Cách sửa trong đúng tầng |
|---|---|---|
| Đổi qua lại mỗi tick ở mép vùng | Một ngưỡng cho cả nhận mới và giữ | Tách ngưỡng, ghi rõ khoảng được dùng; kiểm thử trace ranh giới |
| Đi đến vị trí chưa từng thấy | Bộ nhớ giữ tham chiếu object sống | Sao chép sample, không đọc vị trí thật trong nhánh mất quan sát |
| Vừa nhận nhiệm vụ đã ghi điểm | Chạy tiếp code trạng thái mới trong cùng lượt | Chọn một-chuyển/tick hoặc quy định vi bước có giới hạn |
| Chuẩn bị không bao giờ xong | Reset `commitAt` trong update | Chỉ đặt khi entry, kiểm tra tại update |
| Ghi điểm mỗi khung hình | Side effect nằm trong nhánh duy trì thay vì xác nhận | Dùng activation, commit một lần rồi rời trạng thái |
| Ghi điểm cho biểu tượng mới | Chỉ so ID hoặc vị trí, bỏ generation | Khóa identity vòng đời tại entry và kiểm tra khi commit |
| Hủy rồi lập tức chuẩn bị lại liên tục | Không có recovery cho nhánh hủy | Quy định nhịp nghỉ/cooldown và lý do có chủ đích |
| Hoạt ảnh đi nhưng NPC không tiến | Đọc ý định thay vì kết quả motor | Dùng độ dời/vận tốc thực; xử lý bị chặn ở hợp đồng motor |
| Về gốc mãi không tới | So tọa độ float bằng tuyệt đối hoặc bước vượt đích | Dùng tiêu chí đến phù hợp, clamp bước, timeout có giới hạn |
| Request cũ kéo NPC trở lại nhiệm vụ | Callback đường đi không kiểm tra phiên | Hủy theo owner và kiểm tra token/revision khi nhận |
| Pause vẫn xác nhận một hành động | Dùng clock thật hoặc callback ngoài bypass | Chọn clock và biên commit rõ; kiểm tra pause tại chủ sở hữu luật |
| Tắt NPC nhưng điểm vẫn tăng cùng tick | Commit chạy trước global disable | Đặt thứ tự ưu tiên và test đúng tick hạn |
| Gửi lại sự kiện làm tăng điểm hai lần | Hai consumer cùng sở hữu bộ điểm | Một transaction chủ; projection/cue chống lặp theo ID |
| Chạy lâu tốn bộ nhớ | Log hoặc danh sách tác vụ không giới hạn | Vòng đệm, vòng đời dọn rõ, ngân sách quan sát và request |
| Đồ thị có hàng trăm nút | Trộn ý định, hình ảnh và mọi thông số thành trạng thái | Tách dữ liệu/miền trực giao; chỉ phân cấp khi giảm lặp |
| Test thuần qua nhưng bản thật sai | Khác thứ tự sampling, motor hoặc callback | Ghi đầu vào adapter thật và kiểm tra tích hợp tại ranh giới |

Khi chẩn đoán, sửa một giả thuyết mỗi lần. Nếu vừa tăng khoảng, vừa giảm chuẩn bị, vừa thay tốc độ thì việc lỗi biến mất không cho biết nguyên nhân.

## 12. Bài thực hành

Các bài sau **độc lập**. Trừ khi nói khác, mỗi bài bắt đầu bằng `create()`, luôn bật, không pause, đúng scene và generation `1`. Dùng các hằng số gốc, không mang snapshot cuối bài trước sang bài sau.

### Bài 1 — Bảng mất nhớ

Tick `1` gửi `seen(4)`; các tick `2–8` gửi `null`.

1. Viết trạng thái cuối và ô robot ở từng tick.
2. Đánh dấu tick đầu tiên tuổi nhớ không còn hợp lệ.
3. Cho biết có lần nào robot đi trong chính tick vừa chuyển sang `RETURN` không.

**Nộp:** bảng tám dòng, một bất biến về việc không dùng vị trí thật và một kiểm tra tự động cho tick biên.

### Bài 2 — Ngưỡng vào và ngưỡng giữ

Thực hiện ba ca độc lập:

- A: từ `create()`, tick `1` gửi `seen(6)`.
- B: tick `1` gửi `seen(4)`, tick `2` gửi `seen(6)`, tick `3` gửi `seen(20)`.
- C: giống B đến hết tick `2`, nhưng tick `3` gửi `seen(2, 1, false)`.

Với mỗi ca, ghi trạng thái, vị trí robot và dữ liệu nhớ cuối cùng. Ở B, giải thích vì sao bộ nhớ không đổi sang ô `20` dù frame có field ấy.

**Nộp:** kết quả ba ca và một câu phân biệt “không có sample chấp nhận được” với “biết là không đủ điều kiện”.

### Bài 3 — Khóa thế hệ trong pha chuẩn bị

Bắt đầu mới. Tick `1` và `2` gửi `seen(1, 1)`, tick `3` gửi `seen(1, 2)`. Tick `4` tiếp tục `seen(1, 2)`.

1. Cuối tick `2` action khóa gì, hạn nào?
2. Tick `3` có cộng điểm không? Deadline nghỉ là bao nhiêu?
3. Tick `4` ở trạng thái nào và có được bắt đầu lần chuẩn bị mới không?

**Nộp:** trace và một test chứng minh không phát sự kiện điểm cho generation mới bằng activation cũ.

### Bài 4 — Pause, disable và thời gian

Tạo ba ca riêng, đều gửi `seen(1)` trong ba tick mô phỏng đầu. Mọi frame sau đó cũng gửi `seen(1)`; chỉ thay các field `paused`/`enabled` như từng ca mô tả.

- A: ở bước định xử lý tick `4`, gửi `paused: true` năm lần, rồi gửi frame không pause cho tick `4`.
- B: thay vì pause, tick `4` gửi `enabled: false`; tick `5` bật lại với sample `seen(1)`; tick `6` cũng vậy.
- C: ở bước định xử lý tick `4`, gửi đồng thời `paused: true` và `enabled: false`; sau đó gửi lại tick `4` với pause sai, enabled sai.

**Nộp:** tick lưu trong snapshot, trạng thái và điểm sau từng mốc; giải thích chính sách ưu tiên chứ không chỉ ghi kết quả.

### Bài 5 — Đếm và kiểm tra trace dài

Trong một phiên mới, sample luôn là `seen(1)` từ tick `1` đến `25`. Không có pause hoặc disable.

1. Liệt kê các tick phát điểm và tổng điểm.
2. Cuối tick `25` là trạng thái nào, action/hạn hiện tại là gì?
3. Nếu giữ chuỗi đến tick `1000`, trace có dài bằng số lần chuyển không? Tại sao?

**Nộp:** kết quả tính tay, một phép tính từ cấp số cộng và các kiểm tra ID sự kiện không trùng.

### Bài 6 — Thiết kế adapter motor bị chặn

Không thay logic ghi điểm của mẫu. Bạn đang tích hợp một motor thật và có dữ liệu:

- NPC ở ô logic `3`, FSM muốn về gốc `0`.
- Motor báo độ dời thực bằng `0` trong `5` tick liên tiếp.
- Một request đường đi cũ thuộc `scene-A` đến sau khi NPC đã tạo lại trong `scene-B`.
- Không có sample hợp lệ mới.

Đề xuất một mở rộng nhỏ cho kết quả motor và chính sách fallback. Quy định:

1. Tiến độ được đo từ đại lượng nào.
2. Khi nào đếm “bị chặn”, khi nào reset.
3. Một giới hạn thử lại cụ thể và trạng thái/ý định an toàn khi hết giới hạn.
4. Cách từ chối kết quả request cũ.
5. Những gì bạn **không** thể chứng minh chỉ bằng JavaScript ô một chiều.

**Nộp:** hợp đồng dữ liệu, bảng ít nhất bốn ca và giải thích vì sao việc teleport tùy ý về gốc không phải sửa chữa mặc định.

<details>
<summary>Đáp án và hướng tự đối chiếu bài tập</summary>

### Bài 1

Bảng tương ứng:

| Tick | State | x |
|---:|---|---:|
| 1 | `FOLLOW` | 0 |
| 2 | `FOLLOW` | 1 |
| 3 | `FOLLOW` | 2 |
| 4 | `FOLLOW` | 3 |
| 5 | `RETURN` | 3 |
| 6 | `RETURN` | 2 |
| 7 | `RETURN` | 1 |
| 8 | `PATROL` | 0 |

Tick `5` là tuổi `4`, hết hạn. Không có chuyển động ở tick chuyển `FOLLOW → RETURN`. Một test ngắn có thể lấy snapshot cuối tick `4`, gọi với `null` rồi kiểm tra `state === "RETURN"`, `x === 3`, `memory === null`.

Bất biến thông tin: khi `seen` là `null`, tọa độ lưu trong memory không được đổi sang vị trí thật chưa được quan sát. Robot được phép đi đến vị trí cũ, không được dùng tọa độ mới của object ngoài input.

### Bài 2

- A kết thúc tick `1`: `PATROL`, `x = 1`, memory gồm `key: "seed:1"`, `x: 6`, `seenAt: 1`. Sample trong khoảng giữ nên có thể lưu, nhưng chưa đủ ngưỡng nhận mới 4 ô. Bộ nhớ đó không tự cấp quyền chuyển trạng thái.
- B kết thúc tick `3`: `FOLLOW`, `x = 2`, memory vẫn là ô `6` với `seenAt = 2`. Ở đầu tick `3` robot tại ô `1`, khoảng đến `20` bằng `19`, ngoài khoảng chấp nhận `8`; sample bị lọc. Tuổi nhớ là `1`.
- C kết thúc tick `3`: `RETURN`, `x = 1`, memory `null`. Sample ô `2` đang gần và xác nhận không đủ điều kiện, vì thế nhớ bị xóa; tick chuyển không di chuyển.

Lưu ý A thường bị làm sai khi người học giả định `PATROL` không thể giữ bất kỳ dữ liệu nào. Code không có bất biến ấy. Bất biến cần thiết là nhận nhiệm vụ đúng guard, không phải mọi field đều bằng null ngoài `FOLLOW`.

### Bài 3

Cuối tick `2`: `TAG`, khóa `seed:1`, ID `garden-1:helper:1` và `commitAt = 4`.

Tick `3`: sample mới có khóa `seed:2` không khớp action. Không điểm, chuyển `RECOVER`, action xóa, deadline bằng `3 + 3 = 6`.

Tick `4`: còn `RECOVER`, score `0`; dù sample mới ở rất gần cũng chưa nhận lại. Chỉ ở tick `6` mới có thể sang `FOLLOW`; quy tắc một chuyển/tick vẫn ngăn vào `TAG` ngay cùng tick đó.

Test phải quan sát cả `events.filter(e => e.type === "score")` rỗng, không chỉ snapshot có action đã xóa.

### Bài 4

Sau ba tick đầu, snapshot là `tick = 3`, `TAG`, score `0`, commitAt `4`.

- A: cả năm frame pause đều giữ snapshot tick `3`, không sự kiện. Khi xử lý tick `4` không pause với sample hợp lệ, điểm tăng `1` và state là `RECOVER`, deadline `7`. Thời gian thật đã chờ không làm thay tick.
- B: tick `4` `DISABLED`, score `0`, action và memory null. Tick `5` bật lại: `RETURN`, chưa nhận nhiệm vụ. Tick `6` mới `FOLLOW`.
- C: frame vừa pause vừa disable giữ `TAG` ở tick `3` vì API xét pause trước. Lần gọi không pause nhưng disable cho tick `4` mới chuyển `DISABLED`, điểm `0`.

Một game có thể chọn ưu tiên vòng đời khác; điều quan trọng là mọi tầng dùng đúng chính sách đã công bố. Không đổi thứ tự giữa các platform chỉ vì callback khác nhau.

### Bài 5

Các tick có điểm đến `25` là `4, 10, 16, 22`: tổng `4`.

Sau điểm tại `22`, deadline nghỉ là `25`. Tick `25` có sample gần nên chuyển `FOLLOW`, action `null` và deadline `0`. Chưa bắt đầu lần chuẩn bị tiếp; tick `26` mới có thể vào `TAG`.

Đến `1000` có `167` điểm vì:

\[
N = \left\lfloor\frac{1000-4}{6}\right\rfloor + 1 = 167
\]

Trace giữ tối đa `16` lần chuyển gần nhất, không phải toàn bộ lịch sử. Mỗi lần ghi điểm có activation tăng trong cùng ngữ cảnh; Set ID trong kiểm thử chứa `167` phần tử. Nếu tạo lại NPC và dùng lại vùng tên, bảo đảm này cần bổ sung generation NPC như mục 8.4 đã lưu ý.

### Bài 6

Một phương án hợp lệ, không phải đáp án duy nhất:

- Motor trả `{tick, scene, requestId, requestedDelta, actualDelta, blocked}`; tọa độ dùng cùng một hệ quy chiếu.
- Tiến độ tính từ khoảng cách thực đến đích giảm được bao nhiêu, không từ độ lớn vận tốc yêu cầu.
- Chỉ tăng bộ đếm khi có yêu cầu di chuyển đáng kể mà tiến độ dưới epsilon trong tick hợp lệ; reset khi tiến được, đổi đích hoặc đổi ngữ cảnh.
- Chẳng hạn sau `5` tick không tiến, yêu cầu lại đường **một lần**; nếu lại đủ `5` tick không tiến, dừng ý định motor và giữ một trạng thái `WAIT_FOR_ROUTE` có thời hạn hoặc báo lỗi nhiệm vụ để bộ điều phối chọn mốc dự phòng. Phải quy định thêm cạnh thoát và ưu tiên vô hiệu hóa của trạng thái mới.
- Callback `scene-A` bị bỏ qua vì không khớp `scene-B`; không được làm đổi state hay x.
- Bốn ca tối thiểu: có tiến độ; bị chặn chưa hết ngưỡng; hết ngưỡng/lần thử cuối; callback cũ sau đổi scene.

Để phương án này kiểm chứng được, chọn cụ thể: reset bộ đếm khi gửi lần thử lại duy nhất; nếu lần thử ấy vẫn không tiến đủ 5 tick thì đặt ý định motor bằng 0 và vào `WAIT_FOR_ROUTE` tối đa 10 tick mô phỏng hợp lệ. Kết quả đường mới đúng request có thể đưa về `RETURN`; hết 10 tick mà chưa có kết quả thì báo nhiệm vụ thất bại, giữ motor bằng 0 để bộ điều phối chọn phương án mới. Vô hiệu hóa vẫn ưu tiên cao hơn chờ/nhận đường. Đây là hợp đồng mở rộng đề xuất, chưa có trong mã mẫu.

| Dữ kiện độc lập của adapter | Đầu ra và trạng thái cần kiểm tra | Lý do |
|---|---|---|
| Đích 0, vị trí từ 3 sang 2, requestedDelta = -1 | Tiến độ = 1, reset đếm bị chặn về 0 | Dùng khoảng cách thực giảm, không dùng độ lớn lệnh |
| Vị trí giữ 3, requestedDelta = -1, bộ đếm trước = 3 | Bộ đếm = 4, chưa tạo request mới | Chưa đủ 5 tick không tiến |
| Như trên, bộ đếm trước = 4, chưa thử lại lần nào | Phát đúng một request mới, tăng số thử và reset bộ đếm | Giới hạn lần thử có thể xác nhận bằng log |
| Đã dùng lần thử duy nhất, lại đủ 5 tick không tiến tại tick t | Motor = 0, vào chờ với hạn t + 10 | Không quay vòng yêu cầu vô hạn |
| Callback của scene-A đến khi hiện tại là scene-B | Bỏ callback, không đổi x/state/bộ đếm | Kết quả không còn thuộc ngữ cảnh sở hữu |
| Đang chờ, request hiện hành có đường hợp lệ trước hạn | Sang RETURN; motor chỉ thực thi ở lượt đã quy định | Có cạnh thoát thành công rõ ràng |
| Đang chờ đến đúng hạn, chưa có kết quả hợp lệ | Báo thất bại, giữ motor = 0 | Có cạnh thoát hữu hạn; không teleport tùy ý |

Không teleport tùy ý vì có thể vượt tường, chồng lấn vật thể, phá câu đố hoặc làm người chơi không hiểu. Nếu game thiết kế một điểm khôi phục, việc đặt lại phải do hệ thống vòng đời xác nhận vị trí hợp lệ.

Test hàm thuần kiểm tra bộ đếm, ưu tiên và token; nó không chứng minh đường trên navmesh có lối đi, va chạm không xuyên, hoạt ảnh không trượt hoặc người chơi đọc được tín hiệu.

</details>

## 13. Câu hỏi tự kiểm tra

Trước khi mở lời giải, trả lời bằng mô tả một hoặc hai câu:

1. Vì sao `isFollowing`, `isTagging` và `isReturning` là ba boolean độc lập dễ gây mâu thuẫn hơn một state?
2. Việc mẫu có lưu memory ở `PATROL` có làm NPC tự động nhận nhiệm vụ không?
3. Vì sao không được dùng TTL theo dấu để cho phép ghi điểm khi sample hiện tại mất?
4. Tại sao generation của biểu tượng và activation của hành động giải quyết hai vấn đề khác nhau?
5. Vì sao guard không nên vừa kiểm tra điều kiện vừa tăng điểm?
6. “Cùng input cho cùng output” của hàm mẫu không chứng minh điều gì về vật lý engine?
7. Khi một callback đường đi đến muộn, chỉ gọi hủy ở exit đã đủ chưa?
8. Nếu đang nghỉ mà khoảng cách thay đổi liên tục, điều gì bảo đảm deadline không bị kéo dài mãi?

<details>
<summary>Gợi ý trả lời phần tự kiểm tra</summary>

1. Ba boolean có tám tổ hợp, trong đó nhiều tổ hợp không có nghĩa, chẳng hạn vừa về gốc vừa chuẩn bị. Một enum giới hạn miền trạng thái điều khiển; dữ liệu đi kèm vẫn cần bất biến riêng.
2. Không. Chuyển trạng thái dùng guard nhận mới với sample hiện tại trong 4 ô và vùng nhiệm vụ. Có dữ liệu không đồng nghĩa được phép dùng cho mọi quyết định.
3. TTL cho phép đi về vị trí đã biết, không chứng minh biểu tượng vẫn ở vùng tương tác. Ghi điểm cần điều kiện hiện tại và đúng identity tại biên commit.
4. Generation phân biệt các lần tồn tại của đối tượng. Activation phân biệt các lần sử dụng hành động của NPC. Cần cả hai khi một đối tượng cũ biến mất và một hành động mới bắt đầu.
5. Guard nên là phép đọc ổn định. Nếu gọi guard hai lần để debug hoặc lựa chọn ưu tiên mà nó có side effect, kết quả thế giới có thể thay đổi trước khi biết cạnh nào thắng.
6. Không chứng minh sensor thật, thứ tự callback, solver vật lý, đường đi, mạng hay floating-point đa nền tảng có cùng kết quả. Cần ghi và kiểm thử các biên tích hợp ấy.
7. Chưa. Callback có thể đã được xếp hàng hoặc không hủy được hoàn toàn. Khi nhận vẫn kiểm tra scene/life/request token và trạng thái còn sở hữu yêu cầu.
8. Deadline được đặt một lần tại entry `RECOVER`, không tính lại từ khoảng cách hoặc từ current tick mỗi update. Guard chỉ so tick hiện tại với hạn đã lưu.

</details>

## 14. Khi nào mở rộng và khi nào nên dừng?

### 14.1. Switch nhỏ chưa phải vấn đề

Với sáu trạng thái, một `switch` dễ kiểm tra thường tốt hơn framework nhiều lớp không ai giải thích được thứ tự gọi. Khi số trạng thái và hành vi entry/exit tăng, có thể dùng đối tượng trạng thái riêng hoặc bảng chuyển. Dù biểu diễn nào, vẫn phải giữ được:

- Một nơi quyết định ưu tiên.
- Một ngữ nghĩa đồng hồ.
- Một chủ sở hữu trạng thái.
- Một cách tạo trace lý do.
- Một quy tắc chặn vòng chuyển không kết thúc.

Không đổi sang cây hành vi chỉ để tránh viết bảng chuyển. Cây hành vi có vấn đề riêng về trạng thái tác vụ, hủy và ưu tiên. Bài này chưa cần giải quyết những vấn đề ấy.

### 14.2. Phân cấp khi có sự lặp thật

Nếu nhiều trạng thái hoạt động đều cần “không nhận hành động mới khi tắt”, có thể gom chúng dưới state cha `ACTIVE` và đặt cạnh vô hiệu hóa ở đó. Nhưng phải hiểu thứ tự ưu tiên giữa cạnh cha và con. Không để một event bị cả hai xử lý rồi phát hai kết quả.

Nếu `TAG` và `RECOVER` cùng thuộc một lần hành động, một state cha có thể sở hữu activation và cleanup. Khi exit cả nhóm, cleanup làm một lần. Đó là lợi ích cụ thể, khác với việc tạo class chỉ cho đẹp sơ đồ.

### 14.3. Đưa tham số ra dữ liệu sau khi hợp đồng đã ổn

Có thể cấu hình tuyến, tốc độ, ngưỡng và thời lượng. Trình nạp phải kiểm tra:

- Tuyến không rỗng, mỗi mốc có tọa độ hợp lệ.
- Ngưỡng giữ không nhỏ hơn ngưỡng nhận theo nếu dùng cùng chính sách hysteresis.
- Vùng điểm không bị vô tình lấy từ khoảng giữ.
- Thời lượng có đơn vị và quy tắc lượng tử hóa.
- Thay cấu hình giữa một action có áp dụng cho action đang chạy hay chỉ activation sau.

Đổi startup từ hai xuống một tick giữa pha chuẩn bị mà không có chính sách sẽ làm mỗi máy chọn một tick xác nhận khác nhau. Một cách dễ kiểm chứng là chụp cấu hình action tại entry, còn cấu hình mới chỉ có hiệu lực với lần sau.

### 14.4. Giữ tính dễ đọc cho người chơi

NPC có thể đúng về mặt code mà vẫn gây khó hiểu nếu tín hiệu trình bày không tương ứng với luật. Có thể dùng:

- Biểu tượng đơn giản khi nhận nhiệm vụ.
- Dấu hiệu chuẩn bị có thời lượng tương ứng action.
- Một phản hồi rõ khi điểm được xác nhận, không ngay lúc có ý định.
- Dấu hiệu nghỉ hoặc trở về.
- Tín hiệu dự phòng không chỉ dựa vào màu hay âm thanh.

Không cần lộ mọi chi tiết debug. Tính công bằng đến từ luật nhất quán và tín hiệu đủ để người chơi hiểu quyết định, không phải từ việc vẽ toàn bộ memory của NPC lên HUD.

## 15. Checklist nghiệm thu

- [ ] Kể tên được mọi state và trách nhiệm của nó bằng một câu.
- [ ] Có bảng ưu tiên cho các điều kiện cùng đúng.
- [ ] Ghi rõ một hay nhiều chuyển trạng thái được phép trong một tick.
- [ ] Mọi thời hạn đều có đơn vị, dấu bằng và nơi khởi tạo một lần.
- [ ] Bộ nhớ chỉ chứa thông tin đã quan sát, không giữ tham chiếu world sống.
- [ ] Phân biệt đúng entity generation, action activation và scene/life context.
- [ ] Guard đọc dữ liệu, không tự gây tác dụng phụ.
- [ ] Có test mất sample, đổi generation, pause và disable đúng tick xác nhận.
- [ ] Ý định di chuyển không được coi là độ dời thực hoặc bằng chứng đã đến.
- [ ] Callback/lệnh cũ bị kiểm tra ngữ cảnh tại nơi nhận.
- [ ] Điểm có một chủ sở hữu và cơ chế sự kiện không khiến cộng hai lần.
- [ ] Trace, request và dữ liệu trình bày có giới hạn và cleanup.
- [ ] Không suy từ test ô một chiều sang bảo đảm vật lý hoặc trải nghiệm người chơi.

## 16. Tài liệu tham khảo

Các nguồn chính thức sau được đối chiếu khi soạn bài. Chúng hỗ trợ khái niệm và biên tích hợp; dãy ô, các ngưỡng, luật điểm và chương trình kiểm thử là mô hình tự xây dựng của bài. Đường `stable` có thể thay đổi theo phiên bản; khi áp dụng, chọn tài liệu khớp engine/package của dự án.

1. [W3C — State Chart XML (SCXML)](https://www.w3.org/TR/scxml/): tham khảo state, transition, entry/exit và ngữ nghĩa thực thi statechart. Mã trong bài không triển khai SCXML.
2. [Godot — Physics introduction](https://docs.godotengine.org/en/stable/tutorials/physics/physics_introduction.html): nhịp physics, loại đối tượng va chạm và giới hạn khi suy về tính quyết định.
3. [Godot — CharacterBody2D](https://docs.godotengine.org/en/stable/classes/class_characterbody2d.html): chuyển động body điều khiển bằng mã và các API liên quan.
4. [Godot — Using NavigationAgents](https://docs.godotengine.org/en/stable/tutorials/navigation/navigation_using_navigationagents.html): phân biệt đường đi, đi theo đường và mã thực sự di chuyển actor.
5. [Godot — Pausing games and process mode](https://docs.godotengine.org/en/stable/tutorials/scripting/pausing_games.html): phối hợp pause, process mode và tín hiệu.
6. [Godot — Using AnimationTree](https://docs.godotengine.org/en/stable/tutorials/animation/animation_tree.html): máy hoạt ảnh và chức năng trộn/chuyển trình bày.
7. [Unity 6.0 — Manage time and frame rate](https://docs.unity.com/en-us/engine/6000.0/manual/scripting/managing-time-and-frame-rate): các miền thời gian và nhịp cập nhật.
8. [Unity 6.0 — State machine basics](https://docs.unity.com/en-us/engine/6000.0/manual/animation-section/animation-mecanim/animation-animator-controller/animation-state-machines/state-machine-basics): biểu diễn trạng thái và transition trong hệ thống hoạt ảnh.
