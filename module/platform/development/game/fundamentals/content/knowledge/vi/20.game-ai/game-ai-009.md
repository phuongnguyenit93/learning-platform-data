# Gỡ lỗi quyết định và giới hạn chi phí cập nhật AI

> **Trọng tâm bài học:** Gỡ lỗi bằng cách phân biệt dữ kiện NPC đã thấy, quyết định đã chọn, lượt được cấp và giao dịch thật sự được chấp nhận. **Nguyên tắc cốt lõi:** một bộ lập lịch chỉ được xem là đạt khi giữ cả giới hạn chi phí lẫn hợp đồng phản hồi; giảm số lượt hoặc giữ đúng token không chứng minh CPU nhanh hơn hay hành vi còn đúng.

## Mục tiêu học tập

1. Phân biệt lỗi quan sát, lựa chọn, lập lịch, thực thi và trình bày.
2. Đọc một bản ghi quyết định có tick, danh tính, lý do và độ tuổi dữ liệu.
3. Lập ngân sách số lượt hoặc đơn vị công việc mà không nhầm với ngân sách CPU thực đo.
4. Theo dõi thời gian chờ, lượt chạy muộn và độ cũ của quyết định để phát hiện đói lượt.
5. Xây dựng ca tái hiện xác định, kể cả quá tải, dữ liệu cũ và thay cảnh.
6. Đánh giá một thay đổi hiệu năng bằng cả chi phí và chất lượng phản hồi.

## 1. Bài toán: NPC quyết định sai, hay chưa được chạy?

Trong một trò chơi làm vườn, robot N04 vẫn đứng cạnh luống cây khô. Người chơi có thể nghĩ robot “không hiểu việc”. Lập trình viên nhìn vào cây hành vi và muốn đổi điều kiện chọn việc. Nhưng có ít nhất năm nguyên nhân khác nhau:

- Robot chưa nhận được quan sát về độ khô mới.
- Quan sát đúng, nhưng kế hoạch gần nhất ưu tiên đi nạp pin.
- Robot đã đến hạn lập kế hoạch nhưng chưa được bộ lập lịch cấp lượt.
- Kế hoạch mới đã có, nhưng cổng thực thi từ chối vì luống cây vừa đổi phiên bản.
- Logic đã chuyển sang tưới, còn hoạt ảnh hoặc âm thanh trình bày vẫn giữ trạng thái cũ.

Sửa ngưỡng độ khô không chữa được bốn nguyên nhân còn lại. Tương tự, cho mọi NPC chạy toàn bộ AI mỗi khung hình có thể che bớt độ trễ nhưng tạo giật khung hình. Cần làm rõ **hợp đồng quyết định** và **hợp đồng cấp lượt** cùng lúc.

Kiến thức đầu vào: vòng lặp cập nhật, tick mô phỏng, điều kiện chuyển trạng thái, mảng/bảng tra cứu và một hàm lựa chọn việc đơn giản. Ví dụ dùng JavaScript chạy bằng Node.js để quan sát trực tiếp logic; không cần engine, hình ảnh hay tài nguyên âm thanh.

**Phạm vi:** tất cả NPC, luống cây, pin và nhiệm vụ đều là đối tượng ảo trong trò chơi không bạo lực. “AI” ở đây là luật và bộ điều phối do lập trình viên viết, không phải mô hình ngôn ngữ, hệ thống cảm biến ngoài đời hay điều khiển robot thật.

## 2. Chia một quyết định thành các ranh giới có thể kiểm tra

### 2.1. Đừng dùng một biến state để giải thích toàn bộ hệ thống

Một pipeline nhỏ vẫn có nhiều điểm chuyển giao:

| Ranh giới | Đầu vào | Đầu ra | Câu hỏi gỡ lỗi |
| --- | --- | --- | --- |
| Quan sát | Trạng thái thế giới mà NPC được phép biết | Facts có thời điểm lấy mẫu | Dữ kiện này đúng và mới đến đâu? |
| Lựa chọn | Facts, cấu hình và trí nhớ hợp lệ | Ý định kèm lý do | Vì sao chọn việc này, không chọn việc kia? |
| Cấp lượt | Các job sẵn sàng, hạn và ngân sách | Danh sách được chạy | NPC nào còn phải chờ, vì sao? |
| Thực thi | Ý định và trạng thái hiện tại của thế giới | Giao dịch được chấp nhận hoặc từ chối | Tài nguyên, mục tiêu và ngữ cảnh còn hợp lệ không? |
| Trình bày | Kết quả đã xác nhận, trạng thái đang diễn ra | Tư thế, biểu tượng, tiếng động | Người chơi có nhìn thấy đúng điều đã xảy ra không? |

Không suy luận “đã tưới” từ việc animation tưới vừa phát. Cũng không suy luận “AI chậm” từ việc khung hình chậm: việc tạo chuỗi log, vẽ nhãn debug hoặc cập nhật UI có thể mới là phần tốn thời gian.

Một bản ghi `action=WATER` chỉ nói hàm lựa chọn đề xuất tưới. Muốn kết luận luống đã nhận nước cần sự kiện xác nhận của hệ thống gameplay. Đây là điểm phân biệt giữa **ý định** và **sự thật đã commit**.

### 2.2. Dùng nhiều đồng hồ nhưng ghi rõ tên

Các đại lượng dưới đây không thay thế nhau:

- `simTick`: tick mô phỏng có thứ tự xác định. Khi game pause theo chính sách dừng mô phỏng, tick không tăng.
- `sampleTick`: thời điểm lớp quan sát lấy facts. Sao chép facts ở tick 100 không biến mẫu gốc ở tick 92 thành mẫu mới.
- `releaseTick`: job bắt đầu đủ điều kiện được chạy.
- `deadlineTick`: tick cuối mà job vẫn được xem là đúng hạn theo hợp đồng.
- `plannedAt`: tick lập xong ý định.
- `expiresAt`: mốc hết hiệu lực của ý định.
- `cpuDurationMs`: thời gian CPU đo quanh một đoạn mã trên thiết bị, không suy từ tick.
- `renderFrame`: số khung hình trình bày. Một khung render có thể chứa nhiều tick bù mô phỏng hoặc không có tick mô phỏng.

Một ví dụ nhất quán:

\[
\text{evidenceAge} = \text{plannedAt} - \text{sampleTick}
\]

\[
\text{queueWait} = \text{plannedAt} - \text{releaseTick}
\]

\[
\text{lateness} = \max(0,\ \text{plannedAt} - \text{deadlineTick})
\]

Ba giá trị có thể khác nhau hoàn toàn. Job chạy đúng hạn vẫn có thể đọc facts quá cũ. Job muộn vẫn có thể dùng facts vừa được cập nhật. Thời gian CPU ngắn không chứng minh thời gian chờ ngắn.

Trong ví dụ, ý định dùng khoảng nửa mở `[plannedAt, expiresAt)`: tại đúng `expiresAt` phải từ chối. Riêng facts cho phép `evidenceAge <= 2`; tuổi 2 còn được dùng để lựa chọn, tuổi 3 phải giữ trạng thái an toàn. Hai quy tắc này khác nhau có chủ ý.

### 2.3. Danh tính có vòng đời, không chỉ có tên

Một NPC tên N04 bị xóa rồi được tạo lại vẫn có thể dùng cùng tên hiển thị. Callback cũ không được tác động vào instance mới. Tối thiểu cần tách:

- `actorId`: tên ổn định trong phạm vi quản lý.
- `generation`: đời của instance.
- `sceneEpoch`: đời của thế giới/cảnh đang chạy.
- `configVersion`: bộ luật đã dùng để quyết định.
- `sourceRevision`: phiên bản dữ kiện liên quan.
- `decisionId` hoặc số thứ tự ý định: cần khi thực thi giao dịch không được lặp.

Không để thao tác “lấy lại NPC bằng tên” làm mất các điều kiện đời/cảnh. Trong mã ở dưới, guard kiểm tra ngữ cảnh và phiên bản; giao dịch đúng-một-lần vẫn là trách nhiệm riêng của dịch vụ gameplay, chưa được triển khai.

## 3. Thiết kế bản ghi có khả năng trả lời “vì sao”

### 3.1. Một record ngắn nhưng có cấu trúc

Record quyết định nên có schema cố định, thay vì nối chuỗi tùy ý trong vòng lặp:

| Nhóm | Ví dụ field | Giá trị gỡ lỗi |
| --- | --- | --- |
| Ngữ cảnh | actor, generation, scene, config | Loại trừ callback/trace thuộc đời cũ |
| Thời gian | tick, release, deadline, sampleTick | Tách dữ liệu cũ với chờ cấp lượt |
| Kết quả | action, reason, candidateMask | Biết lựa chọn thắng và các việc đủ điều kiện |
| Dữ kiện nhỏ | battery, ripe, space, dryness, water, pad | Đối chiếu điều kiện bằng số cụ thể |
| Lập lịch | workUnits, wait, late | Biết job có chạy trong ngân sách và hạn không |
| Chẩn đoán | seq, traceNotRetained | Biết có khoảng trống trong lịch sử hay không |

Ví dụ `candidateMask=6` nghĩa là bit 1 và bit 2 bật: PICK và WATER đều hợp lệ. Nếu PICK được ưu tiên hơn WATER, kết quả PICK không phải lỗi “bỏ qua cây khô”. Nếu pin thấp, hai việc đó bị chặn trước khi so ưu tiên, dù luống vẫn khô.

`reason=NO_PAD` không đồng nghĩa không thấy trạm nạp trong thế giới thật của game. Nó chỉ nói facts đưa vào quyết định hiện tại có `pad=false`. Hãy quay về ranh giới quan sát nếu người kiểm thử nhìn thấy trạm nhưng NPC không có dữ kiện về trạm.

Record đủ để tái chạy **hàm chọn việc thuần** khi giữ cùng cấu hình. Nó chưa đủ tái hiện cả gameplay: không chứa lịch callback backend, trạng thái va chạm, toàn bộ kho đồ hoặc thứ tự commit của các NPC khác.

### 3.2. Vẽ đường đi của thông tin, không chỉ vẽ nhánh hành vi

```mermaid
flowchart TD
    A["Tick mô phỏng và ngữ cảnh hiện hành"] --> B["Kiểm tra trọn bộ facts đầu vào"]
    B --> C{"Schema và danh tính hợp lệ?"}
    C -->|"Không"| D["Từ chối tick, giữ nguyên state"]
    C -->|"Có"| E["Tạo tối đa một job đang chờ mỗi NPC"]
    E --> F["Sắp theo deadline, release và ID ổn định"]
    F --> G{"Còn ngân sách cho một job?"}
    G -->|"Không"| H["Giữ deadline cũ và đo thời gian chờ"]
    G -->|"Có"| I["Đọc facts và chọn việc có lý do"]
    I --> J["Lưu ý định hữu hạn cùng record có giới hạn"]
    J --> F
    H --> K["Cổng thực thi kiểm tra lại thế giới hiện tại"]
    K --> L{"Ngữ cảnh, phiên bản và điều kiện còn đúng?"}
    L -->|"Không"| M["Từ chối, chờ kế hoạch mới hoặc fallback"]
    L -->|"Có"| N["Chuyển sang giao dịch gameplay có chống lặp"]
```

Mũi tên từ lựa chọn đến cổng thực thi không cho phép bỏ qua việc kiểm tra hiện tại. Ngân sách thấp làm ý định cũ hơn; vì vậy tối ưu bằng giảm tần suất cập nhật càng cần guard và fallback rõ ràng.

Sơ đồ là hợp đồng dữ liệu và quyền sở hữu. Nó không chứng minh máy sẽ đáp ứng deadline CPU hoặc NPC chắc chắn hoàn thành một nhiệm vụ trong thế giới ảo.

### 3.3. Giới hạn trace trước khi đưa vào scene đông NPC

Một ring buffer giữ `K` record mới nhất giúp chặn tăng bộ nhớ **giữ lại** theo thời gian. Khi đã đầy, record mới thay record cũ. Đếm tổng record đã phát để suy ra số không còn lưu.

Ba điều thường bị bỏ quên:

1. Giới hạn số record không tự giới hạn byte nếu mỗi record mang một chuỗi hoặc mảng không giới hạn. Schema mẫu chỉ chứa giá trị nguyên thủy, ID ngắn và mã lý do hữu hạn.
2. Ring buffer không đồng nghĩa không cấp phát. Mẫu JavaScript vẫn tạo object mới cho mỗi quyết định; production có thể cần vùng nhớ cấp sẵn, lưu enum bằng số và xuất chuỗi ngoài hot path.
3. Giữ 32 record cuối không phải lưu “toàn bộ bug”. Khi xuất báo cáo cần kèm cửa sổ tick, phiên bản cấu hình và bộ dữ kiện tái hiện riêng.

Không mở console mỗi frame để đổ mọi NPC. Hãy thu record vào vùng giới hạn, chọn một NPC hoặc một khoảng tick rồi xuất sau. Overlay cũng nên đọc snapshot chẩn đoán, không gọi lại hàm AI để biết nó sẽ làm gì.

Bật hoặc tắt trace không được thay đổi seed, thứ tự chọn việc, bộ đếm gameplay hay thứ tự commit. Bài sẽ kiểm thử planner với trace capacity 0 và 5 để xác nhận state logic giống nhau trong cùng fixture.

## 4. Ngân sách công việc và chất lượng phản hồi

### 4.1. Ba kiểu ngân sách khác nhau

**Ngân sách số lượt:** mỗi tick chạy tối đa \(K\) planner. Dễ giải thích nhưng hai planner có thể có chi phí rất khác nhau.

**Ngân sách đơn vị công việc:** gán chi phí mô hình cho tác vụ hoặc tách thuật toán thành các phần nhỏ. Ví dụ một bước xét ô A* hay một lượt đánh giá nhóm ứng viên. Cần định nghĩa rõ một đơn vị chứa gì và phần chi phí nào chưa tính.

**Ngân sách thời gian đo:** kiểm tra đồng hồ để không khởi động thêm job sau khi đã tiêu gần hết khoảng thời gian được giao. Nó không ngắt được một hàm đồng bộ đang chạy. Nếu job cuối kéo dài 4 ms, kiểm tra ngân sách 1 ms trước job không biến nó thành 1 ms.

Trong mã, mỗi job tính `COST=4` và mỗi tick có `budget=B`. Đây là quy ước số học của mô hình. Nó **không** có nghĩa bốn phép tính máy, bốn node cây hành vi hay bốn microsecond. Mã chỉ chứng minh tổng chi phí khai báo của các lần gọi planner không vượt B.

Quét danh sách NPC, kiểm tra đầu vào, sắp xếp job, ghi trace và xuất kết quả nằm ngoài tổng token đó. Tất cả vẫn phải được đo khi tích hợp. Giới hạn 32 NPC và record hữu hạn làm mẫu dễ kiểm tra, không phải khuyến nghị số NPC tối đa cho một engine.

### 4.2. Tần suất phải đi cùng độ cũ tối đa

Định nghĩa chu kỳ \(P_i\) của mẫu là số tick từ **lượt lập kế hoạch xong** đến lúc job tiếp theo được phát hành. Nếu job đó chờ \(W_i\) tick mới chạy:

\[
\text{khoảng cách giữa hai lượt}_i = P_i + W_i
\]

Cho phép chờ thêm \(S_i\) tick:

\[
D_i = R_i + S_i
\]

Trong đó \(R_i\) là release và \(D_i\) là deadline. Job chạy ở \(D_i\) còn đúng hạn; chạy sau \(D_i\) bị tính muộn. Nếu mọi job đúng hạn thì khoảng cách lập kế hoạch không vượt \(P_i+S_i\), theo đúng hợp đồng phát hành này.

Đây không phải bộ phát hành chu kỳ tuyệt đối từ một epoch cố định. Khi bị trì hoãn, mẫu đặt release kế tiếp từ tick thực chạy, không tạo hàng loạt job bù cho các mốc lý tưởng đã lỡ. Điều đó giữ tối đa một job chờ mỗi NPC, đổi lại nhịp phản ứng có thể chậm đi. Cần đo và công khai sự chậm đi, không gọi đó là “đã xử lý đủ”.

Một ước lượng tải danh định khi đáp ứng được nhịp là:

\[
U = \sum_i C_i / P_i
\]

\(U > B\) là tín hiệu cấu hình không đủ sức phục vụ nhịp danh định trong mô hình token. \(U \le B\) **không đủ** chứng minh mọi deadline được giữ: release đồng pha, job không chia nhỏ, chi phí chưa tính, hạn quá chặt và thay đổi số lượng NPC đều ảnh hưởng.

Không dùng công thức này như định lý bảo đảm lịch CPU. Nó là phép kiểm tra sơ bộ cho mô hình giảng dạy có phạm vi hẹp.

### 4.3. Ưu tiên gần người chơi không được biến thành bỏ đói phần còn lại

Có thể tăng tần suất NPC liên quan trực tiếp đến thao tác hiện tại. Nhưng nếu cứ chọn lại nhóm gần camera rồi bỏ phần còn lại, NPC xa có thể không bao giờ được chạy.

Các cách kiểm soát:

- Giữ một release và deadline gốc cho job đang chờ; không đặt lại deadline mỗi khi job bị hoãn.
- Giới hạn lượng công việc khẩn để vẫn còn phần ngân sách cho công việc bình thường.
- Theo dõi tuổi của lượt lập kế hoạch cuối theo nhóm, không chỉ tổng số job mỗi frame.
- Khi đổi mức chi tiết hành vi, xác định dữ kiện nào vẫn phải được cập nhật hoặc vô hiệu hóa ngay.
- Tách phản ứng luật chơi bắt buộc khỏi suy nghĩ tùy chọn: xóa một mục tiêu khỏi thế giới phải vô hiệu hóa tham chiếu, dù planner chưa đến lượt.

Mẫu dùng thứ tự deadline tăng dần, rồi release, rồi ID ổn định để dễ tái hiện. Nó không chia ưu tiên camera hoặc lane khẩn. Các kiểm thử hữu hạn cho thấy mọi NPC ở những fixture đó đều được phục vụ; không được suy ra một bảo đảm chống đói lượt cho mọi hệ thống động.

### 4.4. Quá tải phải có trạng thái nhìn thấy được

Đừng giảm số lần gọi AI rồi chỉ báo “CPU tốt hơn”. Cần đồng thời xem:

| Đại lượng | Đơn vị | Ý nghĩa |
| --- | --- | --- |
| Jobs chạy | lượt/tick | Lượng planner thực sự được phục vụ |
| Declared work | token/tick | Chi phí mô hình đã chi |
| Pending | job | Job sẵn sàng nhưng chưa được chạy |
| Overdue pending | job | Job còn chờ sau deadline |
| Queue wait | tick | Độ trễ từ phát hành đến chạy |
| Late runs | lượt | Job hoàn thành sau deadline, đếm một lần khi chạy |
| Last-plan age | tick | Thời gian từ lượt lập kế hoạch cuối |
| Evidence age | tick | Tuổi facts mà planner đọc |
| Guard rejection | lần theo mã | Ý định không được phép thực thi |
| CPU duration | ms | Chi phí thực đo của phạm vi đã ghi rõ |

`overduePending=3` qua năm tick không có nghĩa 15 NPC khác nhau trễ. Đó có thể là ba job chờ dai dẳng. Phải ghi rõ đang đếm job, actor hay job-tick quá hạn.

Fallback cũng cần cụ thể. Robot làm vườn có thể đứng chờ, tiếp tục một hành vi đã được backend xác nhận an toàn, hoặc phát biểu tượng “đang tính”. Nó không được tiếp tục chi tiêu nước dựa trên một ý định hết hạn. Mẫu dưới chỉ xuất mã HOLD/WAIT và guard; chưa có motor hay backend thực để tự tiếp tục hành động.

## 5. Sản phẩm mẫu: sáu robot làm vườn dùng chung một bộ lập lịch

### 5.1. Dữ kiện

- Có sáu NPC: N00 đến N05.
- Mỗi planner có chi phí khai báo 4 token.
- Chu kỳ của mỗi NPC là 3 tick, slack là 0 tick.
- Hai NPC đầu release ở tick 0, hai tiếp theo ở tick 1, hai cuối ở tick 2.
- Facts cơ sở: pin 60/100, một cây chín, hai chỗ trống trong giỏ, độ khô 80/100, còn ba đơn vị nước, có trạm nạp.
- Thứ tự chọn: pin thấp bắt buộc xét nạp; nếu không, PICK ưu tiên hơn WATER; không có việc thì WAIT.
- Ngân sách bình thường B=8 token/tick. Biến thể quá tải dùng B=4.
- Chạy 12 tick, từ 0 đến 11. Không có engine, chuyển động, âm thanh hay giao dịch thu hoạch thật.

Các đại lượng này là dữ liệu tự xây dựng cho bài. Không phải thông số lấy từ một trò chơi thương mại, benchmark của JavaScript hoặc khuyến nghị cấu hình cho engine.

### 5.2. Kết quả mong đợi ở B=8

Tải danh định: \(6 \times 4 / 3 = 8\) token/tick. Vì release được chia thành ba cặp:

| Tick | Cặp được chạy | Token |
| --- | --- | --- |
| 0, 3, 6, 9 | N00, N01 | 8 |
| 1, 4, 7, 10 | N02, N03 | 8 |
| 2, 5, 8, 11 | N04, N05 | 8 |

Mỗi NPC chạy bốn lượt, tổng 24 lượt, không có lượt muộn. PICK được chọn vì cả PICK và WATER hợp lệ nhưng PICK có ưu tiên cao hơn.

Trace capacity 5 chỉ còn năm record cuối. Tổng 24 record được tạo, 19 record không còn được giữ. Điều đó không có nghĩa 19 planner không chạy.

### 5.3. Kết quả mong đợi ở B=4

Mỗi tick chỉ đủ một planner. Trong 12 tick mỗi NPC chạy hai lượt, tổng 12 lượt; 11 lượt chạy muộn. Sáu NPC đều được phục vụ trong fixture này, nhưng không đáp ứng chu kỳ danh định.

Sau tick 11, ba job còn chờ; hai job đã quá hạn, một job vừa release ở tick 11 nên chưa bị gọi là quá hạn. `oldestWait=2` đo trên các job **vẫn còn chờ sau tick**. Nó không bao gồm job vừa chạy với thời gian chờ lớn hơn.

Ngân sách được giữ không đồng nghĩa yêu cầu phản hồi được giữ. Nếu chất lượng trải nghiệm yêu cầu nhịp ba tick, B=4 là cấu hình không đạt dù chương trình không vượt token.

### 5.4. Vì sao chọn thiết kế này?

1. **Mỗi NPC tối đa một job chờ:** tránh hàng đợi tăng vô hạn khi quá tải. Ý nghĩa là hợp nhất nhu cầu “cần suy nghĩ lại”, không phát lại mọi lượt suy nghĩ lý tưởng đã lỡ.
2. **Không làm mới deadline của job bị hoãn:** chờ lâu phải hiện ra trong số liệu. Reset deadline mỗi tick sẽ biến job đói lượt thành “luôn chưa đến hạn”.
3. **Tie-break bằng ID:** cùng facts và cùng cấu hình cho thứ tự xác định, bất kể thứ tự đăng ký actor.
4. **Facts được kiểm tra trọn bộ trước khi đổi state:** dữ liệu sai của NPC cuối danh sách không để lại một nửa tick đã cập nhật.
5. **Record quyết định độc lập với quyền commit:** ngân sách không phải lý do chấp nhận một tham chiếu đời cũ hoặc kết quả hết hạn.
6. **Không đo đồng hồ trong bài kiểm thử logic:** kết quả lịch không phụ thuộc tốc độ máy chạy kiểm thử. Đo thời gian CPU là một thí nghiệm riêng.

Nếu yêu cầu thực tế khác, đổi hợp đồng trước khi đổi mã. Ví dụ, cần nhịp phát hành tuyệt đối thì phải thiết kế chính sách bỏ/hợp nhất job bị lỡ rõ ràng; cần deadline cứng thì phải phân tích chi phí và môi trường mạnh hơn nhiều.

## 6. Ví dụ chạy được: planner, ring trace và kiểm thử

Sao chép toàn bộ khối JavaScript vào một tệp tùy chọn, chẳng hạn `ai-budget-demo.cjs`, rồi chạy `node ai-budget-demo.cjs` trên Node.js có module chuẩn `node:assert/strict` và hỗ trợ `Array.prototype.at`.

Các đối tượng `Planner.actors` được công khai để tiện quan sát trong bài; không coi đây là API production chống sửa state từ bên ngoài. Trong engine, nên đóng gói state và chỉ đưa snapshot chẩn đoán ra UI.

Các assertions ở cuối cùng kiểm tra fixture cụ thể, invariants, đầu vào sai và nhiều cấu hình hữu hạn. Số lượng assertions không thay thế chứng minh toán học, kiểm thử engine hoặc đo hiệu năng thực tế.

```javascript
"use strict";
const assert = require("node:assert/strict");

let checks = 0;
function ok(v, message) { checks++; assert.ok(v, message); }
function eq(a, b, message) { checks++; assert.deepEqual(a, b, message); }
function throws(fn) { checks++; assert.throws(fn); }
function int(v, lo, hi, name) {
  if (!Number.isSafeInteger(v) || v < lo || v > hi) {
    throw new Error("invalid " + name);
  }
  return v;
}
const COST = 4;          // Don vi mo hinh, KHONG phai microsecond.
const EVIDENCE_TTL = 2;  // Tuoi bang chung duoc chap nhan: 0, 1, 2 tick.
const INTENT_TTL = 2;    // Intent hop le tren [plannedAt, plannedAt + 2).
const MAX_ACTORS = 32;
const FIELDS = [
  "id", "generation", "scene", "sampleTick", "revision",
  "battery", "ripe", "space", "dryness", "water", "pad"
];

function checkedFact(raw, actor, tick, scene) {
  if (!raw || Object.getPrototypeOf(raw) !== Object.prototype) {
    throw new Error("fact must be a plain record");
  }
  const keys = Object.keys(raw).sort();
  if (JSON.stringify(keys) !== JSON.stringify([...FIELDS].sort())) {
    throw new Error("unexpected fact schema");
  }
  if (raw.id !== actor.id || raw.generation !== actor.generation ||
      raw.scene !== scene) throw new Error("fact context mismatch");
  int(raw.sampleTick, 0, tick, "sampleTick");
  int(raw.revision, 0, 1000000, "revision");
  int(raw.battery, 0, 100, "battery");
  int(raw.dryness, 0, 100, "dryness");
  for (const key of ["ripe", "space", "water"]) int(raw[key], 0, 1000, key);
  if (typeof raw.pad !== "boolean") throw new Error("invalid pad");
  return Object.freeze({...raw});
}

// Goi voi fact da duoc checkedFact kiem tra.
function decide(f, tick) {
  if (tick - f.sampleTick > EVIDENCE_TTL) {
    return {action: "HOLD", reason: "STALE_EVIDENCE", mask: 0};
  }
  const low = f.battery < 20;
  const charge = low && f.pad;
  const pick = !low && f.ripe > 0 && f.space > 0;
  const water = !low && f.dryness >= 60 && f.water > 0;
  const mask = Number(charge) + 2 * Number(pick) + 4 * Number(water);
  if (charge) return {action: "CHARGE", reason: "LOW_BATTERY", mask};
  if (low) return {action: "HOLD", reason: "NO_PAD", mask};
  if (pick) return {action: "PICK", reason: "RIPE_AND_SPACE", mask};
  if (water) return {action: "WATER", reason: "DRY_AND_WATER", mask};
  return {action: "WAIT", reason: "NO_ELIGIBLE_TASK", mask};
}

class Ring {
  constructor(capacity) {
    int(capacity, 0, 256, "trace capacity");
    this.capacity = capacity;
    this.data = new Array(capacity);
    this.next = 0;
    this.size = 0;
    this.total = 0;
  }
  push(row) {
    const seq = this.total++;
    if (!this.capacity) return;
    this.data[this.next] = Object.freeze({...row, seq});
    this.next = (this.next + 1) % this.capacity;
    this.size = Math.min(this.capacity, this.size + 1);
  }
  rows() {
    if (!this.size) return [];
    const start = this.size === this.capacity ? this.next : 0;
    return Array.from({length: this.size},
      (_, i) => this.data[(start + i) % this.capacity]);
  }
  stats() {
    return {retained: this.size, total: this.total,
      notRetained: this.total - this.size};
  }
}

class Planner {
  constructor(specs, {budget = 8, traceCapacity = 16,
                       scene = 1, config = 1} = {}) {
    int(budget, COST, 128, "budget");
    int(scene, 1, 1000000, "scene");
    int(config, 1, 1000000, "config");
    if (!Array.isArray(specs) || specs.length < 1 ||
        specs.length > MAX_ACTORS) throw new Error("actor count");
    const ids = new Set();
    const actors = specs.map(s => {
      if (!s || typeof s.id !== "string" ||
          !/^[A-Z][A-Z0-9]{0,7}$/.test(s.id) || ids.has(s.id)) {
        throw new Error("invalid/duplicate id");
      }
      ids.add(s.id);
      int(s.period, 1, 1000, "period");
      int(s.slack, 0, 1000, "slack");
      int(s.offset, 0, s.period - 1, "offset");
      return {id: s.id, generation: 1, period: s.period,
        slack: s.slack, nextRelease: s.offset,
        job: null, intent: null, lastRun: null, runs: 0};
    });
    // Khong cho thu tu dang ky quyet dinh tie-break.
    actors.sort((a, b) => a.id < b.id ? -1 : a.id > b.id ? 1 : 0);
    this.actors = actors;
    this.budget = budget;
    this.scene = scene;
    this.config = config;
    this.tick = -1;
    this.trace = new Ring(traceCapacity);
    this.totalRuns = 0;
    this.lateRuns = 0;
  }
  state() {
    return JSON.parse(JSON.stringify({
      tick: this.tick, totalRuns: this.totalRuns, lateRuns: this.lateRuns,
      actors: this.actors
    }));
  }
  advance(tick, rawFacts) {
    int(tick, 0, 1000000, "tick");
    if (tick !== this.tick + 1) throw new Error("non-contiguous tick");
    if (!Array.isArray(rawFacts) || rawFacts.length !== this.actors.length) {
      throw new Error("one fact per actor required");
    }
    const byId = new Map();
    for (const raw of rawFacts) {
      if (!raw || byId.has(raw.id)) throw new Error("duplicate/missing fact");
      byId.set(raw.id, raw);
    }
    const facts = new Map();
    // Kiem tra TOAN BO input truoc khi doi state.
    for (const a of this.actors) {
      facts.set(a.id, checkedFact(byId.get(a.id), a, tick, this.scene));
    }

    this.tick = tick;
    for (const a of this.actors) {
      if (!a.job && tick >= a.nextRelease) {
        a.job = {release: a.nextRelease,
                 deadline: a.nextRelease + a.slack};
      }
    }
    const ready = this.actors.filter(a => a.job).sort((a, b) =>
      a.job.deadline - b.job.deadline ||
      a.job.release - b.job.release ||
      (a.id < b.id ? -1 : a.id > b.id ? 1 : 0)
    );
    let remaining = this.budget;
    const order = [];
    let lateThisTick = 0;
    for (const a of ready) {
      // Khong vuot ngan sach; phien ban nay moi job cung COST.
      if (COST > remaining) break;
      remaining -= COST;
      const job = a.job;
      const f = facts.get(a.id);
      const d = decide(f, tick);
      const late = tick > job.deadline;
      if (late) { this.lateRuns++; lateThisTick++; }
      a.intent = Object.freeze({
        actor: a.id, generation: a.generation,
        scene: this.scene, config: this.config,
        plannedAt: tick, expiresAt: tick + INTENT_TTL,
        revision: f.revision, action: d.action,
        reason: d.reason, mask: d.mask
      });
      a.lastRun = tick;
      a.runs++;
      a.nextRelease = tick + a.period; // Khong catch-up burst.
      a.job = null;
      this.totalRuns++;
      order.push(a.id);
      this.trace.push({
        tick, actor: a.id, generation: a.generation,
        scene: this.scene, config: this.config,
        release: job.release, deadline: job.deadline,
        wait: tick - job.release, late,
        action: d.action, reason: d.reason, mask: d.mask,
        sampleTick: f.sampleTick, revision: f.revision,
        evidenceAge: tick - f.sampleTick,
        battery: f.battery, ripe: f.ripe, space: f.space,
        dryness: f.dryness, water: f.water, pad: f.pad,
        workUnits: COST
      });
    }
    const pending = this.actors.filter(a => a.job);
    return {
      tick, order, used: this.budget - remaining,
      pending: pending.length,
      overduePending: pending.filter(a => tick > a.job.deadline).length,
      oldestWait: pending.length ?
        Math.max(...pending.map(a => tick - a.job.release)) : 0,
      lateThisTick
    };
  }
}

// Chi la cong kiem tra, KHONG phai giao dich thu hoach/nap pin.
function guardIntent(intent, actor, rawCurrent, tick, scene, config) {
  int(tick, 0, 1000000, "commit tick");
  const f = checkedFact(rawCurrent, actor, tick, scene);
  if (!intent) return "NO_INTENT";
  if (intent.actor !== actor.id || intent.generation !== actor.generation ||
      intent.scene !== scene || intent.config !== config) return "OLD_CONTEXT";
  if (tick < intent.plannedAt) return "NOT_YET";
  if (tick >= intent.expiresAt) return "EXPIRED";
  if (f.sampleTick !== tick) return "NOT_CURRENT_WORLD";
  if (f.revision !== intent.revision) return "REVISION_CHANGED";
  if (intent.action === "HOLD" || intent.action === "WAIT") return "NO_COMMAND";
  if (decide(f, tick).action !== intent.action) return "NO_LONGER_ELIGIBLE";
  return "OK_TO_VALIDATE_TRANSACTION";
}

function fact(a, tick, overrides = {}, scene = 1) {
  return {id: a.id, generation: a.generation, scene,
    sampleTick: tick, revision: 7, battery: 60, ripe: 1,
    space: 2, dryness: 80, water: 3, pad: true, ...overrides};
}
function specs(count = 6, aligned = false) {
  return Array.from({length: count}, (_, i) => ({
    id: "N" + String(i).padStart(2, "0"), period: 3, slack: 0,
    offset: aligned ? 0 : Math.floor(i / 2) % 3
  }));
}
function run(planner, ticks) {
  const frames = [];
  for (let tick = 0; tick < ticks; tick++) {
    frames.push(planner.advance(tick,
      planner.actors.map(a => fact(a, tick))));
  }
  return frames;
}

const normal = new Planner(specs(), {budget: 8, traceCapacity: 5});
const normalFrames = run(normal, 12);
eq(normalFrames.map(f => f.order.join(",")), [
  "N00,N01", "N02,N03", "N04,N05",
  "N00,N01", "N02,N03", "N04,N05",
  "N00,N01", "N02,N03", "N04,N05",
  "N00,N01", "N02,N03", "N04,N05"
]);
eq(normal.actors.map(a => a.runs), [4,4,4,4,4,4]);
eq(normal.lateRuns, 0);
eq(normal.trace.stats(), {retained: 5, total: 24, notRetained: 19});
eq(normal.trace.rows().map(r => r.seq), [19,20,21,22,23]);
const off = new Planner(specs(), {budget: 8, traceCapacity: 0});
run(off, 12);
eq(off.state(), normal.state());
eq(off.trace.rows(), []);
const reversed = new Planner(specs().reverse(), {budget: 8});
run(reversed, 12);
eq(reversed.state(), normal.state());

const overloaded = new Planner(specs(), {budget: 4, traceCapacity: 16});
const overloadFrames = run(overloaded, 12);
eq(overloaded.actors.map(a => a.runs), [2,2,2,2,2,2]);
eq(overloaded.lateRuns, 11);
eq(overloadFrames.at(-1),
   {tick:11,order:["N05"],used:4,pending:3,
    overduePending:2,oldestWait:2,lateThisTick:1});
const aligned = new Planner(specs(6, true), {budget: 8});
run(aligned, 3);
eq(aligned.lateRuns, 4);
eq(aligned.actors.map(a => a.lastRun), [0,0,1,1,2,2]);

const one = new Planner(specs(1), {budget: 4});
const a = one.actors[0];
const f0 = fact(a, 0);
one.advance(0, [f0]);
const intent = a.intent;
eq(guardIntent(intent, a, f0, 0, 1, 1), "OK_TO_VALIDATE_TRANSACTION");
eq(guardIntent(intent, a, fact(a, 1), 1, 1, 1), "OK_TO_VALIDATE_TRANSACTION");
eq(guardIntent(intent, a, fact(a, 2), 2, 1, 1), "EXPIRED");
eq(guardIntent(intent, a, fact(a, 1, {sampleTick:0}), 1, 1, 1),
   "NOT_CURRENT_WORLD");
eq(guardIntent(intent, a, fact(a, 1, {revision:8}), 1, 1, 1),
   "REVISION_CHANGED");
eq(guardIntent(intent, a, fact(a, 1, {space:0}), 1, 1, 1),
   "NO_LONGER_ELIGIBLE");
const recycled = {...a, generation: 2};
eq(guardIntent(intent, recycled, fact(recycled,1), 1,1,1), "OLD_CONTEXT");
eq(guardIntent(intent,a,fact(a,1,{},2),1,2,1), "OLD_CONTEXT");
eq(guardIntent(intent,a,fact(a,1),1,1,2), "OLD_CONTEXT");
eq(decide(fact(a,3,{sampleTick:0}),3).reason, "STALE_EVIDENCE");
eq(decide(fact(a,2,{sampleTick:0}),2).action, "PICK");
eq(decide(fact(a,0,{battery:19}),0).action, "CHARGE");
eq(decide(fact(a,0,{battery:19,pad:false}),0).reason, "NO_PAD");
eq(decide(fact(a,0,{battery:20}),0).action, "PICK");
eq(decide(fact(a,0,{ripe:0}),0).action, "WATER");
eq(decide(fact(a,0,{ripe:0,dryness:59}),0).action, "WAIT");
eq(decide(fact(a,0,{ripe:0,water:0}),0).action, "WAIT");
eq(decide(fact(a,0),0).mask, 6); // PICK va WATER deu hop le, PICK thang.

const before = JSON.stringify(one.state());
for (const bad of [
  [], [fact(a,1),fact(a,1)],
  [fact(a,1,{battery:NaN})],
  [fact(a,1,{sampleTick:2})],
  [fact(a,1,{generation:2})],
  [{...fact(a,1),extra:true}],
  [fact(a,1,{ripe:-1})]
]) {
  throws(() => one.advance(1,bad));
  eq(JSON.stringify(one.state()),before);
}
throws(() => one.advance(3,[fact(a,3)]));
eq(JSON.stringify(one.state()),before);
throws(() => new Planner(specs(),{budget:3}));
throws(() => new Planner([]));
throws(() => new Planner(specs(33)));
throws(() => new Planner([{id:"A",period:1,offset:1,slack:0}]));
throws(() => new Planner([specs(1)[0],specs(1)[0]]));
throws(() => new Ring(257));
const rows = normal.trace.rows();
throws(() => { rows[0].actor = "ALTERED"; });
rows.pop();
eq(normal.trace.rows().length,5);

// Kiem tra 64 tick tren moi cau hinh; khong do thoi gian CPU.
for (let n = 1; n <= 32; n++) {
  const ss = Array.from({length:n},(_,i) => ({
    id:"A"+String(i).padStart(2,"0"), period:1+(i%7),
    slack:i%4, offset:i%(1+(i%7))
  }));
  for (const budget of [4,8,12,17]) {
    const p = new Planner(ss,{budget,traceCapacity:7});
    for (let tick=0;tick<64;tick++) {
      const frame = p.advance(tick,p.actors.map(x => fact(x,tick)));
      ok(frame.used <= budget);
      eq(frame.used,frame.order.length*COST);
      eq(new Set(frame.order).size,frame.order.length);
      ok(frame.pending <= n);
      ok(p.trace.rows().length <= 7);
      for (const x of p.actors) {
        if (x.lastRun === tick) {
          eq(x.nextRelease,tick+x.period);
          eq(x.job,null);
        }
      }
    }
    ok(p.actors.every(x => x.runs > 0),
       "finite scenario: each actor was served");
    eq(p.actors.reduce((s,x)=>s+x.runs,0),p.totalRuns);
  }
}
console.log(JSON.stringify({
  normal:{runs:normal.totalRuns,late:normal.lateRuns,
    perActor:normal.actors.map(x=>x.runs),trace:normal.trace.stats()},
  overload:{runs:overloaded.totalRuns,late:overloaded.lateRuns,
    perActor:overloaded.actors.map(x=>x.runs),
    lastFrame:overloadFrames.at(-1)},
  alignedInitialLate:aligned.lateRuns,
  checks
},null,2));
```

## 7. Đọc kết quả mà không suy diễn vượt bằng chứng

Phần tóm tắt của chương trình có các giá trị sau:

```json
{
  "normal": {
    "runs": 24,
    "late": 0,
    "perActor": [4, 4, 4, 4, 4, 4],
    "trace": {
      "retained": 5,
      "total": 24,
      "notRetained": 19
    }
  },
  "overload": {
    "runs": 12,
    "late": 11,
    "perActor": [2, 2, 2, 2, 2, 2],
    "lastFrame": {
      "tick": 11,
      "order": ["N05"],
      "used": 4,
      "pending": 3,
      "overduePending": 2,
      "oldestWait": 2,
      "lateThisTick": 1
    }
  },
  "alignedInitialLate": 4,
  "checks": 79035
}
```

### 7.1. Vì sao cùng tải danh định vẫn có lượt muộn ban đầu?

`aligned` cho cả sáu job release ở tick 0, deadline đều là 0. B=8 chỉ chạy được hai job, nên bốn job còn lại buộc phải muộn. Dù tải dài hạn đủ, hạn “ngay tick phát hành” không cho phép hấp thụ đợt đồng pha này.

Sau khi được chạy, mỗi actor tự đặt release tiếp từ lượt thực hoàn thành. Điều đó làm lịch dần được chia pha. Kết quả chỉ ra tác dụng của dàn thời điểm phát hành; nó không chứng minh mọi hệ thống dùng deadline sớm đều sẽ tự ổn định.

Trong production, spawn hàng trăm NPC cùng frame là một nguồn burst cần có chính sách nhập hệ thống: khởi tạo dữ kiện tối thiểu, chia lứa công việc tùy chọn, giữ phản hồi người chơi quan trọng và đánh dấu NPC nào chưa có kế hoạch đầu tiên.

### 7.2. Invariants mà ví dụ đã kiểm tra

- Chi phí khai báo của các job chạy trong tick không vượt budget.
- Một actor không được lập kế hoạch hai lần trong cùng tick.
- Mỗi actor giữ tối đa một job đang chờ.
- Job hoàn tất đặt release tiếp ở `tick + period`, không sinh vòng lặp bù vô hạn.
- Trace giữ không quá capacity record.
- Đảo thứ tự đăng ký actor không đổi state sau cùng.
- Trace tắt hoặc bật không đổi state logic trong fixture.
- Facts sai bị từ chối trước khi đổi tick hoặc state planner.
- Ý định hết hạn, khác đời/cảnh/cấu hình hoặc khác revision không qua cổng.
- Trong bộ 128 cấu hình hữu hạn, chạy 64 tick mỗi cấu hình, mọi actor đều có ít nhất một lượt.

Những assertions này kiểm tra chương trình mẫu, không đo được chất lượng animation, độ mượt chuyển động hoặc hiệu năng thiết bị.

### 7.3. Những điều ví dụ chưa làm

**Chưa có giao dịch gameplay.** `guardIntent` trả `OK_TO_VALIDATE_TRANSACTION`, không trừ nước, không nhặt cây và không đánh dấu đã tiêu thụ ý định. Gọi guard hai lần không tạo quyền thực thi hai lần. Backend cần `decisionId/actionId`, kiểm tra tài nguyên và chống commit lặp.

**Chưa có cảm biến engine.** Facts được tạo từ fixture. Bộ lập lịch không gọi raycast, truy vấn không gian hoặc chạy tìm đường. Nếu cảm biến thật tốn 5 ms thì ngân sách planner không tự bao phủ nó.

**Chưa có tác vụ bất đồng bộ.** Guard thể hiện việc so danh tính, nhưng mẫu không khởi tạo worker thread hay coroutine. Hủy một yêu cầu logic không có nghĩa công việc backend cũ đã ngừng chiếm CPU.

**Chưa có hard real-time.** `COST=4` là nhãn mô hình. Không có worst-case execution time đã chứng minh, không có cắt ngang một job đang chạy và không có đảm bảo deadline trên hệ điều hành thực.

**Chưa có phục hồi sau lỗi tiến trình.** Kiểm tra “không đổi state khi input sai” chỉ áp dụng đường validate có chủ ý trong mẫu. Nó không làm mọi cập nhật trở thành transaction bền vững trước thiếu bộ nhớ, tiến trình bị tắt hoặc object có getter độc hại. Facts giả định là dữ liệu nội bộ đáng tin sau parse/validation; không đưa object thực thi tùy ý vào API này.

**Chưa có bảo đảm nhịp hành động.** Ý định sống hai tick còn chu kỳ planner cơ sở ba tick. Một ý định là đề xuất hữu hạn để backend xét, không phải lệnh motor được lặp trong toàn bộ khoảng cách giữa hai lần suy nghĩ. Luật tiếp tục hoặc đứng chờ của một hành vi đang chạy phải được định nghĩa ở lớp thực thi.

## 8. Quy trình tìm lỗi từ một báo cáo “robot bị đơ”

### 8.1. Bước 1: biến cảm giác thành điều kiện có thể quan sát

Báo cáo “AI ngốc” quá rộng. Một báo cáo hữu ích hơn:

> Trong scene thử nghiệm chỉ có sáu robot, từ tick 40 đến 52, N04 còn pin 60, giỏ trống và có luống chín trong facts. Không có kết quả PICK được commit. Budget đang là 4 token/tick. Không thay cấu hình giữa cửa sổ này.

Báo cáo vẫn chưa khẳng định planner sai. Nó đặt các điều kiện cần kiểm tra và giữ cửa mở cho nguyên nhân khác.

Ghi lại số lượng actor, lịch phát hành, cấu hình budget, seed nếu có ngẫu nhiên, tick bắt đầu, phiên bản dữ liệu và các thay đổi scene. Với bug chỉ xảy ra khi debug bật, cần giữ cả cấu hình trace/overlay.

### 8.2. Bước 2: đi ngược từ sự thật đã commit

Thứ tự kiểm tra có ích:

1. Có sự kiện gameplay thành công hoặc từ chối hay không?
2. Ý định gần nhất là gì, được tạo và hết hạn lúc nào?
3. Planner có chạy ở cửa sổ đó không?
4. Job đã release hay chưa, deadline có bị đặt lại liên tục không?
5. Facts mà planner đọc có khác thế giới hiện tại không?
6. Lựa chọn có tuân thủ thứ tự ưu tiên và cấu hình không?
7. Presentation có đang hiển thị sai một trạng thái thực ra đã đúng không?

Nếu không có record vì ring đã ghi đè, kết luận đúng là “chưa đủ lịch sử”, không phải “không có quyết định”. Tăng cửa sổ thu có giới hạn hoặc thu riêng actor tái hiện, thay vì mở ghi log vô hạn.

### 8.3. Bước 3: phân loại trước khi sửa

| Quan sát | Nhánh điều tra tiếp |
| --- | --- |
| Không có job, `nextRelease > tick` | Chu kỳ, pause hoặc chính sách nhập scene |
| Có job, wait tăng và không được cấp lượt | Budget, deadline, tie-break, starvation |
| Có quyết định HOLD vì facts cũ | Cảm biến, timestamp nguồn, nhịp cập nhật facts |
| PICK hợp lệ nhưng CHARGE thắng | Luật ưu tiên và pin, không phải lỗi scheduler |
| Có ý định nhưng `OLD_CONTEXT` | Callback đời cũ, scene reload, đổi cấu hình |
| Có ý định nhưng revision đổi | Tần suất thay dữ kiện và phạm vi revision |
| Commit thành công nhưng biểu tượng không đổi | Event bridge hoặc UI/animation |
| Chi phí AI thấp nhưng frame vẫn giật | Phạm vi đo khác: trace, UI, physics, rendering hoặc hệ thống |

Không sửa nhiều tầng cùng lúc. Giữ ca tái hiện, thay một giả thuyết, chạy lại điều kiện cũ và thêm kiểm thử chặn tái phát.

### 8.4. Bước 4: chứng minh bản sửa giữ được hành vi mong muốn

Ví dụ, nếu bug là mọi NPC khởi tạo cùng tick, chia offset có thể loại burst. Nhưng cần kiểm tra:

- NPC quan trọng có phải đợi quá lâu trước kế hoạch đầu tiên không?
- Callback cảm biến cũ có bị dùng sau khi scene đã đổi không?
- Dàn offset có làm một hành động yêu cầu phản hồi nhanh bị trì hoãn không?
- Quá tải lâu dài có thực sự giảm, hay chỉ dời đợt giật sang thời điểm khác?
- Tắt trace có giữ kết quả logic giống fixture bật trace không?

“Không thấy giật trong một lần chạy” chưa đủ khép bug. Biên bản nên nêu điều kiện tái hiện, kết quả trước/sau, giới hạn kiểm tra và ca regression đã thêm.

## 9. Tối ưu đúng phần việc, không chỉ giảm số lần Update

### 9.1. Tách nhịp cảm nhận, suy nghĩ và thực thi

Không phải thành phần nào cũng cần cùng tần suất:

- Logic hủy một tham chiếu vừa bị xóa cần được xử lý ở ranh giới vòng đời phù hợp.
- Duy trì hành vi đang chạy có thể cần cập nhật đều theo tick physics.
- Chọn lại nhiệm vụ ở xa có thể thưa hơn nếu hợp đồng phản hồi cho phép.
- Cập nhật biểu đồ debug có thể thưa hơn nhiều.
- Một truy vấn nặng có thể chia nhỏ nếu lưu cursor và snapshot đúng cách.

Giảm nhịp planner không cho phép ngừng timer luật chơi, cho phép tài nguyên âm hay bỏ kiểm tra đối tượng còn tồn tại. Những điều đó thuộc lớp gameplay có thẩm quyền.

Mức chi tiết AI nên thay đổi theo yêu cầu trải nghiệm, không chỉ theo khoảng cách camera. Một NPC ở xa nhưng đang điều khiển công tắc liên quan đến người chơi có thể quan trọng hơn một NPC gần chỉ trang trí.

### 9.2. Gộp sự kiện không được làm mất ý nghĩa bắt buộc

Các yêu cầu “cần suy nghĩ lại” trong cùng tick thường có thể hợp nhất thành một dirty flag. Nhưng việc hợp nhất không nên làm mất:

- Phiên bản dữ liệu mới nhất cần đọc.
- Thông tin vòng đời đã vô hiệu hóa mục tiêu.
- Lý do hủy tác vụ đang chạy.
- Giao dịch gameplay bắt buộc xử lý đúng một lần.

Dirty flag là lời nhắc đọc lại state, không phải hàng đợi giao dịch. Hai cây được nhặt trong thế giới không được “gộp thành một” chỉ vì NPC chỉ lập kế hoạch lại một lần.

### 9.3. Cache theo dữ liệu và phạm vi vô hiệu hóa

Một kết quả query được cache phải có khóa gồm những thứ ảnh hưởng đến nó: actor generation, scene, phiên bản graph hoặc dữ liệu liên quan, tham số truy vấn và thời điểm lấy mẫu.

TTL chỉ nói “chưa quá già theo thời gian”, không nói “chưa bị vô hiệu hóa bởi thay đổi”. Cửa ảo vừa đóng có thể làm đường cache sai ngay trong cùng tick. Tương tự, revision toàn cục đổi theo mọi vật trang trí có thể khiến mọi ý định bị bác liên tục; production thường cần revision theo vùng hoặc theo đối tượng liên quan.

Mẫu dùng một revision số nguyên để làm rõ cơ chế. Không nên sao chép nó thành một bộ đếm global đổi sau mọi thao tác nhỏ rồi kết luận mọi job phải chạy lại.

### 9.4. Chia nhỏ thuật toán phải lưu điểm tiếp tục hợp lệ

Nếu một job tìm đường được chia thành nhiều quantum, mỗi phần cần biết:

- Đang xử lý yêu cầu nào, do actor đời nào tạo.
- Snapshot hoặc graph version nào được phép đọc.
- Cursor/open set nằm ở đâu và giới hạn bộ nhớ là bao nhiêu.
- Công việc có thể bị hủy hay hết hạn vào lúc nào.
- Kết quả hoàn tất còn hợp lệ trước khi commit không.
- Khi không thể tiếp tục thì NPC giữ hành vi nào.

Việc chia job không tự giải quyết mọi deadline; nó thay đổi đơn vị lập lịch và tạo thêm trạng thái phải quản lý. Không chạy vô hạn “đến khi xong” trong một frame chỉ vì hàm có tên coroutine.

Mã trong bài chưa chia nhỏ job. Nếu chi phí thực tế của một planner không có cận đủ nhỏ, cần đổi thiết kế trước khi xem budget token như một giải pháp hiệu năng.

### 9.5. Giới hạn cả việc quản lý hệ thống

Bản thân scheduler có thể thành nút thắt:

- Quét toàn bộ actor nhiều lần mỗi tick.
- Sort cùng một danh sách lớn mỗi khung.
- Sao chép toàn bộ state để UI debug đọc.
- Lấy tất cả đối tượng trong scene rồi mới lọc.
- Tạo chuỗi tên marker hoặc JSON cho từng quyết định.
- Thu quá nhiều dữ kiện chi tiết dù chỉ cần một actor tái hiện.

Ở quy mô lớn, có thể dùng bucket phát hành, heap theo deadline, event-driven registration và vùng nhớ tái sử dụng. Đổi cấu trúc chỉ sau khi đã đo đúng nút thắt; heap cũng có chi phí và không sửa được hợp đồng deadline sai.

Mẫu cố ý dùng scan/sort dễ đọc với giới hạn nhỏ. Nếu thay bằng heap, phải kiểm thử lại tie-break, xóa job đời cũ, không lưu entry lỗi thời vô hạn và không làm mất job khi đổi period.

## 10. Đưa quan sát vào engine mà không đổi thẩm quyền gameplay

### 10.1. Tích hợp theo một chiều

Một luồng cập nhật có thể là:

1. Áp dụng các sự kiện vòng đời và thay đổi thế giới được chấp nhận ở tick này.
2. Lấy snapshot facts theo quy tắc quan sát.
3. Cấp lượt planner và tạo ý định.
4. Chuyển ý định còn hợp lệ đến lớp gameplay để kiểm tra/commit.
5. Xuất snapshot chẩn đoán nhỏ cho công cụ.
6. Cho animation/UI phản ứng với state và kết quả đã xác nhận.

Không để bảng debug thay đổi `lastRun`, gọi lại planner, tăng revision hay phát sự kiện gameplay. Khi muốn chỉnh thông số từ debug UI, đi qua một command cấu hình rõ ràng tại ranh giới tick, kèm version mới.

Nếu engine cập nhật từng actor lần lượt và mỗi actor sửa thế giới ngay, actor cuối có thể đọc kết quả của actor đầu. Điều đó có thể là chính sách hợp lệ nhưng phải được nêu rõ. Fixture của bài cấp facts cho cả tập trước khi lập lịch; nó không mô phỏng giao dịch tuần tự trong engine.

### 10.2. Quan sát với Godot

Godot 4.5 có profiler để xem thời gian khung hình, physics và script. Phân biệt Inclusive với Self khi tìm phần thân hàm thật sự tốn chi phí, thay vì cộng nhầm thời gian hàm cha với hàm con. Profiler cũng có chi phí nên phép đo cần ghi rõ đang bật công cụ nào. [Godot 4.5: The Profiler](https://docs.godotengine.org/en/4.5/tutorials/scripting/debug/the_profiler.html).

Có thể đưa pending jobs, late jobs hoặc số ý định bị từ chối lên custom monitor; giữ getter nhẹ và đọc bộ đếm đã tích lũy, không chạy lại query AI để tính số hiển thị. Cơ chế monitor lấy dữ liệu theo nhịp riêng, vì vậy graph monitor không thay một trace chi tiết từng tick. [Godot 4.5: Custom performance monitors](https://docs.godotengine.org/en/4.5/tutorials/scripting/debug/custom_performance_monitors.html).

Để đo khoảng thời gian ngắn trong Godot, dùng đồng hồ đơn điệu như `Time.get_ticks_usec()`, không dùng giờ lịch có thể bị chỉnh. Cần chuyển đúng đơn vị: hiệu microsecond chia 1.000 thành millisecond. [Godot 4.5: Time](https://docs.godotengine.org/en/4.5/classes/class_time.html).

Các điểm tích hợp trên chưa được chạy bằng Godot trong bài. Không sao chép tên màn hình hoặc giả định hỗ trợ ngôn ngữ giữa các phiên bản mà không đối chiếu tài liệu dự án.

### 10.3. Quan sát với Unity hoặc nền web

Trong Unity, một marker ổn định như `AI.Scheduler`, `AI.Observe`, `AI.Plan` và `AI.Trace` giúp tách chi phí. `ProfilerMarker` là API chính thức để đánh dấu phạm vi mã cho profiler; tránh tạo một tên marker mới cho từng instance hoặc từng tick. [Unity 6000.0: ProfilerMarker](https://docs.unity.com/en-us/engine/6000.0/script-reference/unity/profiling/profilermarker).

Đo trên thiết bị mục tiêu và ghi rõ build, backend, cảnh và cấu hình profiling. Một kết quả trong Editor không được đổi nhãn thành số liệu của bản chạy trên điện thoại hoặc máy người chơi. [Unity 6000.0: Collect performance data on a target platform](https://docs.unity.com/en-us/engine/6000.0/manual/analysis/profiler/profiling-applications/profiling-target-device).

Với bản web, marks/measures có thể biểu diễn các phạm vi quan tâm; phải có chính sách đọc/xóa dữ liệu đo và giới hạn metadata. User Timing mô tả công cụ đo của ứng dụng, không bảo đảm job AI đáp ứng deadline mô phỏng. Tài liệu hiện hành được dẫn là bản dự thảo, cần kiểm tra khả năng hỗ trợ của môi trường dùng thật. [W3C: User Timing](https://www.w3.org/TR/user-timing/).

Mẫu JavaScript chỉ kiểm thử bằng Node, không tạo `performance.mark`, không chạy browser frame loop và không giả định một phép đo đồng hồ là thời gian riêng của thuật toán, tách khỏi GC hay hoạt động khác.

## 11. Đo trước và sau bằng cùng một thí nghiệm

### 11.1. Một protocol nhỏ nhưng tái lập được

Trước khi đổi tần suất cập nhật:

1. Chọn scene, số NPC, chuỗi input và seed cố định.
2. Ghi phiên bản game, cấu hình, bản build và thiết bị.
3. Làm nóng tài nguyên theo một quy trình nhất quán; tách rõ cửa sổ khởi tạo.
4. Đo toàn bộ phạm vi AI và các phạm vi con, không chỉ thân hàm quyết định.
5. Thu đủ cửa sổ bình thường lẫn burst: spawn, pause/resume, đổi cảnh và thay graph.
6. Ghi count, median, percentile và max, cùng số mẫu không hợp lệ hoặc thiếu.
7. Thu late jobs, tuổi quyết định và guard rejection theo từng nhóm NPC.
8. Lặp lại thí nghiệm sau khi thay đúng một biến; đổi thứ tự A/B giữa các lần nếu điều kiện thiết bị trôi.
9. Giữ tiêu chuẩn hành vi đã chốt trước, không đổi tiêu chuẩn để làm bản mới có vẻ tốt.

Nếu mục tiêu tổng khung hình là 60 FPS thì khoảng khung danh định gần 16,67 ms. Không dành cả khoảng đó cho AI: còn simulation, rendering, audio, UI và chi phí nền. Con số dành cho AI là quyết định của dự án dựa trên đo đạc, không lấy B=8 của bài để suy ra một số millisecond.

Tài liệu tối ưu Godot nhấn mạnh việc đo nút thắt và sự khác biệt giữa phần cứng; spike, chi phí lặp đều và chi phí khởi tạo là những dạng vấn đề cần tách. [Godot 4.5: General optimization tips](https://docs.godotengine.org/en/4.5/tutorials/performance/general_optimization.html).

### 11.2. Đừng biến missing data thành zero

Một duration bị NaN, âm, thiếu nhãn phạm vi hoặc đến từ build khác không được thay bằng 0 để percentile đẹp hơn. Báo số mẫu bị loại và lý do. Nếu cửa sổ mất dữ liệu đúng lúc giật, kết quả không đại diện cho toàn bộ cửa sổ đó.

Đừng loại một frame chậm chỉ vì nó làm đồ thị xấu. Frame đó có thể là bằng chứng quan trọng của cấp phát, tải tài nguyên hoặc bắt đầu một loạt query cùng lúc.

Với percentile, nêu quy ước. Trong bài tập dưới, nearest-rank ở mức \(p\) dùng phần tử thứ \(\lceil pn\rceil\) của dãy tăng dần, đánh số từ 1. Với mười mẫu, p95 lấy phần tử thứ 10. Không so trực tiếp với một công cụ dùng nội suy mà không nói sự khác biệt.

### 11.3. Nhiều physics tick trong một render frame

Giới hạn 0,5 ms mỗi tick physics không giới hạn tổng AI ở 0,5 ms mỗi frame nếu frame đó chạy bốn tick bù. Cần xem cả tổng trong frame trình bày, số tick bù và chính sách khi game bị tụt nhịp.

Tương tự, “chỉ chạy hai planner mỗi tick” có thể thành tám planner trong một render frame có bốn tick. Điều đó không phải scheduler vi phạm ngân sách tick; đó là budget được đặt ở phạm vi khác với điều người dùng đang cảm nhận.

Không đổi tick số nguyên thành render delta tùy tiện để chữa đồ thị. Hãy quyết định rõ mô phỏng giữ nhịp, giảm chi tiết tùy chọn, hoặc giới hạn bù như thế nào và kiểm thử tác động gameplay.

### 11.4. Một tối ưu tốt phải qua hai cổng

**Cổng chi phí:** tổng thời gian thực đo, tail latency, cấp phát, pending và bộ nhớ không vượt tiêu chí dự án.

**Cổng hành vi:** độ cũ quyết định, thứ tự luật bắt buộc, phản hồi người chơi, khả năng tái hiện, đời/cảnh và giao dịch không lặp vẫn đúng.

Chuyển từ tất cả NPC mỗi frame sang cập nhật thưa hơn có thể giảm thời gian trung bình nhưng làm một nhóm NPC mất phản hồi. Ngược lại, tăng tần suất một nhóm quan trọng có thể hợp lý dù tổng số job tăng. Cần nói chính xác đổi được gì và trả giá gì.

## 12. Lỗi thường gặp và cách sửa

| Triệu chứng | Nguyên nhân dễ gặp | Hệ quả | Cách kiểm tra và sửa |
| --- | --- | --- | --- |
| NPC đứng yên nhưng action log là PICK | Chỉ log ý định, không log commit | Tìm lỗi nhầm trong lựa chọn | Theo decision ID đến kết quả backend và mã từ chối |
| Deadline không bao giờ trễ dù NPC chờ lâu | Đặt lại deadline mỗi tick | Che giấu starvation | Giữ release/deadline của job đến khi phục vụ hoặc hủy có lý do |
| Token luôn dưới B nhưng frame vẫn giật | Chi phí token không phải CPU, hoặc bỏ qua scheduler/trace | Kết luận tối ưu sai | Đo cả phạm vi và các phần con trên build mục tiêu |
| Mọi NPC chậm cùng lúc lúc spawn | Release đồng pha | Burst và phản hồi ban đầu kém | Chia offset công việc tùy chọn, giữ nhiệm vụ bắt buộc, đo admission |
| Chỉ nhóm gần camera được cập nhật | Ưu tiên không có phần công bằng/aging | Nhóm khác đói lượt | Đo last-plan age theo nhóm và giữ một chính sách phục vụ hữu hạn |
| Bật debug làm game đổi hành vi | Log gọi RNG hoặc cập nhật bộ đếm logic | Bug khó tái hiện | Trace chỉ đọc, kiểm thử on/off cùng fixture |
| Đổi cảnh rồi NPC mới nhận ý định cũ | Chỉ kiểm tra actor ID | Lỗi vòng đời | Kiểm tra scene, generation và config trước khi nhận kết quả |
| Facts rất cũ nhưng ghi timestamp mới | Gắn tick sao chép thay tick lấy mẫu | Dùng dữ liệu sai với vẻ hợp lệ | Giữ sampleTick gốc và tách receiveTick nếu cần |
| Ý định bị bác liên tục dù thế giới liên quan ổn định | Revision global quá rộng | Tốn lập kế hoạch mà không tiến triển | Thu hẹp khóa revision, đo tỷ lệ từ chối theo nguyên nhân |
| Hàng đợi tăng vô hạn khi overload | Enqueue mỗi tick không hợp nhất yêu cầu | Tăng bộ nhớ và xử lý lại quá khứ | Một pending job/NPC hoặc queue bounded với chính sách bỏ rõ ràng |
| Ring buffer nhỏ nhưng GC tăng mạnh | Bounded retention bị nhầm với không allocation | Spike do chẩn đoán | Đo allocation rate, dùng vùng nhớ tái sử dụng khi cần |
| UI debug gây planner chạy thêm | Getter tính lại hành vi | Tăng chi phí, lệch state | Getter đọc snapshot/bộ đếm đã có, không chọn lại việc |
| Tối ưu bỏ kiểm tra vật thể còn sống | Nhầm luật gameplay với công việc tùy chọn | Tham chiếu cũ hoặc giao dịch sai | Luôn vô hiệu hóa vòng đời và revalidate ở commit |
| Trung bình tốt nhưng vẫn giật | Không nhìn percentile/max hoặc cắt mẫu chậm | Bỏ sót burst | Giữ mẫu chậm hợp lệ, xem trace cửa sổ spike |
| Không thấy record nên kết luận không có job | Record đã bị ring ghi đè | Chẩn đoán sai bằng chứng | Hiển thị tổng phát, số giữ lại và khoảng tick còn lưu |
| Một actor chạy hai lần trong tick | Nhiều nơi gọi update hoặc job không được retire | Tiêu tài nguyên/lệch nhịp | Một chủ sở hữu scheduler, assert unique actor trong frame |
| Runtime kiểm thử đơn vị nhanh nên tuyên bố bản game nhanh | Không có engine, backend hoặc thiết bị thật | Số liệu không có giá trị nghiệm thu | Gắn nhãn mô phỏng; đo lại đầy đủ khi tích hợp |

## 13. Bài thực hành

Các bài độc lập, không cộng dồn dữ liệu. Giữ nguyên `COST=4` trừ khi đề ghi khác. Hãy tính hoặc chạy fixture trước khi mở đáp án.

### Bài 1: phân biệt nhịp yêu cầu và số lượt đã phục vụ

Dùng sáu actor, mỗi actor P=3, slack=0, offset theo cặp 0/1/2, chạy tick 0 đến 11 như ca thực hành.

1. Tính tải danh định U.
2. Tính tổng số lượt, số lượt mỗi actor và số lượt muộn ở B=8 và B=4.
3. Trong phần lịch đã ổn định của hai fixture, khoảng cách giữa hai lượt của cùng actor là bao nhiêu tick? Nếu mô phỏng chạy 60 tick/giây, đổi sang millisecond.
4. Có được gọi B=4 là đạt yêu cầu “mỗi actor được lập kế hoạch ít nhất một lần trong mọi ba tick” không?

Đầu ra: bảng hai cấu hình cùng một kết luận ngắn, không dùng thời gian chạy Node để thay các đại lượng yêu cầu.

### Bài 2: xử lý burst đồng pha và ring bị ghi đè

Tạo bốn actor A, B, C, D; period=2, slack=0, offset=0 cho tất cả. Budget=8, trace capacity=3. Facts giữ như cơ sở trong mã. Chạy bốn tick 0, 1, 2, 3.

1. Ghi thứ tự actor được chạy mỗi tick.
2. Tính tổng số lượt chạy muộn.
3. Ghi `lastRun` của mỗi actor sau tick 3.
4. Tính tổng record, số giữ lại, số không còn giữ và các `seq` còn lại.

Đầu ra: lịch bốn dòng và thống kê trace. Không tái sử dụng release của fixture sáu actor.

### Bài 3: ý định nào còn được chuyển đến giao dịch?

Một ý định PICK thuộc actor A đời 1, scene 4, config 2, plannedAt=10, expiresAt=12, revision=7. Mỗi hàng sau là một tình huống độc lập. Actor và facts hiện tại phải khớp nhau để `checkedFact` không ném lỗi. Các facts khác giữ pin=60, ripe=1, space=2, dryness=80, water=3, pad=true.

| Ca | Tick xét | Actor/scene/config hiện tại | sampleTick | Revision hiện tại | Thay đổi khác |
| --- | --- | --- | --- | --- | --- |
| a | 10 | đời 1, scene 4, config 2 | 10 | 7 | Không |
| b | 11 | đời 1, scene 4, config 2 | 10 | 7 | Không |
| c | 11 | đời 1, scene 4, config 2 | 11 | 8 | Không |
| d | 12 | đời 1, scene 4, config 2 | 12 | 7 | Không |
| e | 11 | đời 2, scene 4, config 2 | 11 | 7 | Không |
| f | 11 | đời 1, scene 4, config 2 | 11 | 7 | space=0 |

Ghi chính xác mã trả về của `guardIntent`. Vì sao ca a không có nghĩa người gọi được tự nhặt cây hai lần nếu gọi guard hai lần?

### Bài 4: đọc hai record có triệu chứng giống nhau

Hai record độc lập:

- X: tick=12, release=10, deadline=10, sampleTick=12, action=PICK, reason=RIPE_AND_SPACE, mask=6.
- Y: tick=12, release=12, deadline=12, sampleTick=9, action=HOLD, reason=STALE_EVIDENCE, mask=0.

1. Tính queueWait, evidenceAge và lateness cho mỗi record.
2. Với X, WATER có bị loại vì không hợp lệ không?
3. Với Y, tăng planner budget chắc chắn chữa được vấn đề không?
4. Để phân biệt “không có quyết định” với “record đã ghi đè”, cần thêm thống kê nào ở trace export?

Đầu ra: một bảng số và ba giải thích ngắn. Không dùng hình ảnh nhân vật đứng yên làm bằng chứng cho tầng nào bị lỗi.

### Bài 5: thêm kiểm thử phản hồi và nguyên tử đầu vào

Viết kiểm thử độc lập cho từng ca, không nối các fixture thành một timeline:

1. Tại tick 0, facts pin=20, ripe=0, dryness=60, water=0, space=2, pad=true. Kỳ vọng action và mask là gì?
2. Chỉ đổi water thành 1. Kỳ vọng action và mask là gì?
3. Facts pin=19, pad=false, ripe=1, dryness=80, water=3. Kỳ vọng action, reason và mask là gì?
4. Tại tick 3, dùng mẫu hợp lệ về schema nhưng sampleTick=0. Kỳ vọng reason là gì?
5. Tạo planner một actor A, period=1, slack=0, offset=0, B=4; chạy tick 0 hợp lệ. Lưu state. Gửi tick 1 với water=-1. Kiểm tra lời gọi ném lỗi và state sau lỗi vẫn bằng state trước lỗi.

Đầu ra: ít nhất bảy assertions bao gồm cả kết quả logic và bất biến sau từ chối. Không dùng `state()` để sửa trực tiếp nội bộ planner.

### Bài 6: có được nghiệm thu một “tối ưu” hay chưa?

Dữ liệu tổng hợp, không phải đo thiết bị:

- Trước: mười duration ms là `[0.4,0.4,0.4,0.4,0.4,0.4,0.4,0.4,0.4,2.4]`.
- Sau: mười duration ms đều bằng 0.6.
- Ngưỡng phạm vi AI là 0.8 ms; đếm vi phạm khi duration **lớn hơn** ngưỡng.
- Trước có 0 lượt planner muộn, sau có 3 lượt muộn; yêu cầu nghiệm thu cho phép 0.
- Hai mẫu bổ sung `NaN` và `-0.1` không thuộc hai mảng trên, được gửi kèm để kiểm tra validator.
- Dùng nearest-rank p95.

Tính mean, median, p95, max và số duration vượt ngưỡng cho hai mảng. Xử lý hai mẫu sai như thế nào? Có đủ điều kiện nghiệm thu và gọi “nhanh hơn 4 lần” không? Nêu một bước đo thực tế còn thiếu.

<details>
<summary>Đáp án và hướng tự đối chiếu sáu bài</summary>

### Đối chiếu bài 1

U=\(6 \times 4 / 3 = 8\) token/tick.

| B | Tổng lượt | Mỗi actor | Lượt muộn | Khoảng cách lượt trong fixture ổn định |
| --- | --- | --- | --- | --- |
| 8 | 24 | 4 | 0 | 3 tick, tương đương 50 ms ở 60 Hz |
| 4 | 12 | 2 | 11 | 6 tick, tương đương 100 ms ở 60 Hz |

B=4 giữ giới hạn token nhưng không đạt nhịp ba tick. Con số 50/100 ms là đổi đơn vị tick của fixture, không phải duration CPU hay cam kết phản hồi trong engine.

### Đối chiếu bài 2

- Tick 0: A, B; đúng hạn.
- Tick 1: C, D; job release ở 0 nên hai lượt này muộn.
- Tick 2: A, B; release tiếp là 2 nên đúng hạn.
- Tick 3: C, D; release tiếp tính từ lượt chạy ở 1 cộng period 2, bằng 3 nên đúng hạn.

Tổng tám lượt, hai lượt muộn. `lastRun` theo A/B/C/D là `[2,2,3,3]`.

Trace có total=8, retained=3, notRetained=5. Các seq còn lại là `[5,6,7]`, tương ứng record thứ sáu đến thứ tám. Seq không bắt đầu lại từ 0 khi ring ghi đè.

### Đối chiếu bài 3

| Ca | Mã trả về |
| --- | --- |
| a | OK_TO_VALIDATE_TRANSACTION |
| b | NOT_CURRENT_WORLD |
| c | REVISION_CHANGED |
| d | EXPIRED |
| e | OLD_CONTEXT |
| f | NO_LONGER_ELIGIBLE |

Ca f hiện còn đủ nước và cây khô nên quyết định mới là WATER, không còn PICK; guard bác ý định PICK. Việc thay lựa chọn ưu tiên sau thay đổi dữ kiện được kiểm tra cả khi người viết fixture quên tăng revision.

Ca a chỉ vượt cổng kiểm tra. Giao dịch thật phải chống commit lặp bằng danh tính hành động và cập nhật tài nguyên nguyên tử. Guard không triển khai phần đó, nên lặp guard không tạo quyền lặp hiệu ứng.

### Đối chiếu bài 4

| Record | Queue wait | Evidence age | Lateness |
| --- | --- | --- | --- |
| X | 2 tick | 0 tick | 2 tick |
| Y | 0 tick | 3 tick | 0 tick |

X có mask=6: PICK và WATER đều hợp lệ; PICK thắng thứ tự ưu tiên. X chỉ rõ trì hoãn ở cấp lượt, không phải facts cũ.

Y chạy ngay release nhưng mẫu quá cũ. Tăng planner budget không chắc giúp nếu lớp quan sát vẫn giữ sampleTick=9. Cần kiểm tra nhịp cảm biến và quy tắc làm mới/invalidate facts.

Trace export cần tổng record đã tạo, số hiện giữ, số không còn giữ, seq hoặc khoảng seq và tick đầu/cuối đang lưu. Thiếu record là thiếu bằng chứng; không được tự biến thành bằng chứng không có job.

### Đối chiếu bài 5

1. WAIT, mask=0: không cây chín, không nước dù đạt ngưỡng khô.
2. WATER, mask=4.
3. HOLD, reason=NO_PAD, mask=0: pin thấp chặn PICK/WATER.
4. STALE_EVIDENCE vì tuổi mẫu bằng 3, lớn hơn TTL cho phép 2.
5. `advance(1,...)` phải ném lỗi ở kiểm tra water. Tick và mọi state planner phải giữ nguyên sau lời gọi bị từ chối.

Có thể kiểm action và mask riêng ở hai ca đầu để đủ số assertions; thêm so state serialization trước/sau. Mỗi ca thuần dùng facts riêng, tránh biến previous state thành một dữ kiện ngầm.

### Đối chiếu bài 6

| Chỉ số | Trước | Sau |
| --- | --- | --- |
| Mean | 0,6 ms | 0,6 ms |
| Median | 0,4 ms | 0,6 ms |
| p95 nearest-rank | 2,4 ms | 0,6 ms |
| Max | 2,4 ms | 0,6 ms |
| Số mẫu lớn hơn 0,8 ms | 1 | 0 |
| Lượt planner muộn | 0 | 3 |

Hai mẫu NaN và âm phải bị báo sai, không thay bằng 0, không chèn âm vào thống kê để hạ mean. Vì hai mảng hợp lệ đã được cho riêng nên thống kê của chúng không cần suy đoán mẫu sai thuộc cấu hình nào.

Tail duration trong bộ số sau nhỏ hơn, nhưng mean không đổi và median tăng. Yêu cầu 0 lượt muộn bị vi phạm nên chưa nghiệm thu. Có thể nói p95 của **bộ dữ liệu tổng hợp này** giảm từ 2,4 xuống 0,6 ms, không gọi toàn game nhanh gấp bốn.

Còn thiếu thí nghiệm trên build/thiết bị mục tiêu với cùng scene/input, đủ cửa sổ burst và đo toàn phạm vi, kèm tiêu chuẩn hành vi. Số liệu tổng hợp không chứng minh thay đổi mã làm game thực tế nhanh hơn.

</details>

## 14. Câu hỏi tự kiểm tra

1. Bạn có phân biệt được “NPC chưa release”, “job đang chờ”, “planner chọn HOLD” và “backend từ chối” bằng dữ liệu hay chỉ bằng hình ảnh?
2. Deadline của một job bị hoãn có được giữ nguyên, hay đang bị đẩy về tương lai mỗi frame?
3. Khi job chạy, bạn có biết sampleTick gốc và tuổi dữ kiện không?
4. Nếu tắt toàn bộ trace, thứ tự lựa chọn và các bộ đếm gameplay có giữ nguyên không?
5. Budget đang giới hạn token, số lượt, tick mô phỏng hay tổng frame trình bày?
6. Một intent hết hạn hoặc thuộc NPC đời cũ sẽ bị chặn ở đâu, trước khi hiệu ứng nào xảy ra?
7. Hàng đợi và record đều có giới hạn, nhưng allocation rate và backend đang chạy dở đã được đo chưa?
8. Bản sửa giảm p95 CPU nhưng làm một nhóm NPC vượt độ cũ cho phép thì bạn có từ chối nghiệm thu không?

<details>
<summary>Đáp án gợi ý tám câu hỏi tự kiểm tra</summary>

1. **Phải phân biệt được bằng record ở từng ranh giới.** Đọc release/job để biết NPC đã đủ điều kiện chưa; đọc action/reason để biết planner có chủ ý HOLD; đọc kết quả backend để biết giao dịch bị bác. Một hình đứng yên không xác định được tầng lỗi.
2. **Giữ release và deadline gốc của job đang chờ.** Đẩy deadline ra sau mỗi tick làm việc chờ lâu biến mất khỏi thống kê trễ. Chỉ tạo mốc cho lượt kế tiếp sau khi lượt hiện tại được phục vụ hoặc bị hủy theo một chính sách có ghi lý do.
3. **Phải giữ sampleTick của nguồn.** Tuổi bằng chứng bằng tick quyết định trừ sampleTick; thời điểm sao chép/nhận record là đại lượng khác. Tại tuổi 2 mẫu còn được xét trong fixture, tuổi 3 trả HOLD vì STALE_EVIDENCE.
4. **Phải giữ nguyên kết quả logic.** Trace chỉ quan sát, không gọi RNG hoặc kích hoạt planner. Chạy hai fixture giống nhau với capacity 0 và capacity dương rồi so state, thứ tự và bộ đếm gameplay; số record giữ lại được phép khác.
5. **Ghi rõ đại lượng và phạm vi của budget.** B=8 ở bài chỉ chặn tổng COST của planner mỗi tick. Nó không bao gồm mọi scan/sort/trace và không phải 8 ms; nhiều tick bù trong một frame còn có thể cộng chi phí trình bày. Đo CPU bằng đồng hồ/profiler là cổng kiểm tra khác.
6. **Chặn trước giao dịch gây hiệu ứng.** So scene/generation/config, khoảng hiệu lực, facts hiện hành, revision và điều kiện ở cổng thực thi. Sau guard vẫn cần lớp gameplay kiểm tra tài nguyên và chống commit lặp; OK_TO_VALIDATE_TRANSACTION không đồng nghĩa đã thu hoạch.
7. **Giới hạn giữ lại không thay việc đo chi phí.** Ring hữu hạn vẫn có thể cấp phát object mỗi lượt, còn backend bị hủy logic vẫn có thể đang chạy. Đo allocation rate, số công việc đang thực thi và toàn phạm vi; báo rõ những gì chưa được đo trong mô hình Node.
8. **Từ chối nghiệm thu theo tiêu chuẩn đã chốt.** p95 CPU tốt hơn không bù được vi phạm độ cũ tối đa hoặc đói lượt của một nhóm NPC. Ghi cả hai kết quả, điều chỉnh thiết kế/budget và chạy lại cùng protocol, không nới yêu cầu âm thầm để chấp nhận bản sửa.

</details>

Một kết quả thực hành tốt nên có: fixture chạy được; schema record; trace có giới hạn; các ca quá tải/dữ liệu cũ/vòng đời; số liệu trước sau ghi đúng phạm vi; và một danh sách giới hạn đã biết. Không cần dựng một dashboard lớn trước khi trả lời được các câu hỏi nhỏ này.

## 15. Checklist nghiệm thu

- [ ] Ca tái hiện ghi scene, actor, tick, cấu hình và dữ kiện đầu vào, chạy lại cho cùng trace logic.
- [ ] Tách rõ facts, ý định, job và kết quả commit; không dùng action log làm bằng chứng đã đổi gameplay.
- [ ] Record giữ sampleTick nguồn cùng release/deadline/plannedAt; kiểm tra ba phép tính tuổi, chờ và trễ bằng fixture số.
- [ ] Job bị hoãn không tự đẩy deadline; mỗi actor giữ tối đa một job đang chờ và không chạy hai lần trong cùng tick.
- [ ] Cả cấu hình B=8 chia pha và B=4 quá tải cho đúng số lượt, pending và late; không gọi giữ token là giữ deadline.
- [ ] Đảo thứ tự đăng ký và bật/tắt trace không đổi state logic trên cùng dữ kiện.
- [ ] Trace có capacity/schema hữu hạn, thống kê tổng/giữ lại/không còn giữ và cửa sổ lịch sử; không xuất chuỗi vô hạn trong hot path.
- [ ] Facts sai ở bất kỳ actor nào bị từ chối trước thay đổi state; kiểm thử nước âm, tuổi tương lai và sai danh tính.
- [ ] Ý định hết hạn, khác đời/cảnh/cấu hình/revision bị chặn trước commit; lớp giao dịch có hợp đồng chống lặp riêng.
- [ ] Phân biệt token mô hình, thời gian chờ theo tick và CPU duration thực đo; báo chi phí scheduler/trace và tick bù khi tích hợp.
- [ ] Protocol trước/sau giữ điều kiện so sánh, giữ mẫu chậm hợp lệ, báo mẫu thiếu/sai và nêu quy ước percentile.
- [ ] Chỉ nghiệm thu khi cả chi phí thực đo lẫn phản hồi hành vi đạt; ghi rõ Node chưa kiểm engine, backend, animation hay thiết bị mục tiêu.

## 16. Tài liệu tham khảo

Các liên kết sau được đối chiếu khi soạn bài. Khóa phiên bản engine theo dự án; tài liệu trực tuyến có thể thay đổi. Các robot, budget token, scheduler, công thức áp dụng cho fixture và dữ liệu duration là ví dụ tự xây dựng, không phải benchmark hay thuật toán do các trang nguồn bảo đảm.

1. [Godot 4.5: The Profiler](https://docs.godotengine.org/en/4.5/tutorials/scripting/debug/the_profiler.html) — phạm vi đo, Inclusive/Self và đo đoạn mã; xem giới hạn hỗ trợ ngôn ngữ của phiên bản đang dùng.
2. [Godot 4.5: Custom performance monitors](https://docs.godotengine.org/en/4.5/tutorials/scripting/debug/custom_performance_monitors.html) — đưa bộ đếm dự án lên monitor; không đồng nhất nhịp monitor với từng tick mô phỏng.
3. [Godot 4.5: General optimization tips](https://docs.godotengine.org/en/4.5/tutorials/performance/general_optimization.html) — nhận diện nút thắt, chi phí thường xuyên và spike, cùng sự khác biệt phần cứng.
4. [Godot 4.5: Time](https://docs.godotengine.org/en/4.5/classes/class_time.html) — đồng hồ tick đơn điệu và đơn vị đo.
5. [Unity 6000.0: ProfilerMarker](https://docs.unity.com/en-us/engine/6000.0/script-reference/unity/profiling/profilermarker) — marker cho phạm vi mã tùy chỉnh.
6. [Unity 6000.0: Collect performance data on a target platform](https://docs.unity.com/en-us/engine/6000.0/manual/analysis/profiler/profiling-applications/profiling-target-device) — thu dữ liệu từ ứng dụng trên nền tảng mục tiêu.
7. [W3C: User Timing](https://www.w3.org/TR/user-timing/) — marks/measures và metadata cho đo hiệu năng ứng dụng web; bản dẫn hiện là tài liệu dự thảo, không phải bảo đảm lịch thời gian thực.
