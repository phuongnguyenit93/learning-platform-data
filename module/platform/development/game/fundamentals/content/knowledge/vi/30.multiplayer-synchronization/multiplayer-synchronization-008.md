# Lọc thông tin theo vùng quan tâm và mức liên quan

> **Trọng tâm bài học:** Thiết kế lát cắt trạng thái riêng cho mỗi kết nối, có vùng quan tâm, hạn mức và vòng đời bản sao kiểm chứng được. **Nguyên tắc cốt lõi:** Quyền công bố phải được kiểm tra ở phía có thẩm quyền trước khi xét khoảng cách, ưu tiên hoặc tạo dữ liệu gửi đi; mức liên quan và việc có vẽ đối tượng không thể thay thế quyền đó. Khung đầy đủ mới chỉ được cài sau khi kiểm tra toàn bộ, để khung cũ hoặc lỗi không làm trạng thái bị ghép nửa chừng.

## Mục tiêu học tập

- Phân biệt culling khi vẽ, quyền đọc thông tin và mức liên quan để đồng bộ.
- Xác định tập ứng viên, tập được phép công bố và tập thực sự được chọn cho từng kết nối.
- Áp dụng hai bán kính vào/ra để giảm dao động membership ở biên mà không trì hoãn thu hồi quyền.
- Thiết kế lát cắt giới hạn K/B với baseline vào vùng đầy đủ, cập nhật và leave đúng vòng đời.
- Xử lý khung cũ, đổi đời phiên và tái sử dụng id bằng epoch, seq và generation đúng vai trò.
- Kiểm chứng các bất biến và ca biên bằng mô hình chạy độc lập trước khi tối ưu tìm kiếm không gian.

## 1. Bài toán: mỗi người nhận một lát cắt phù hợp của thế giới

Trong trò chơi nhiều người, trạng thái có trên máy chủ không đồng nghĩa với trạng thái nên có trên mọi máy khách. Một người đang chăm các chậu cây ở nhà kính phía đông thường không cần liên tục nhận vị trí, nhãn và giai đoạn phát triển của toàn bộ chậu cây trong các nhà kính khác. Máy chủ phải xác định phần thông tin phù hợp cho **từng kết nối**, rồi mới tạo dữ liệu đồng bộ cho kết nối đó.

**Interest management** là việc quản lý tập đối tượng hoặc thuộc tính có liên quan đối với một bên nhận. **Area of interest**, viết tắt AOI, là vùng quan tâm, thường được xác định bằng vị trí và khoảng cách. AOI là một cách tính mức liên quan, không phải toàn bộ bài toán.

Bài học thuộc phạm vi đồng bộ nhiều người trong phát triển trò chơi: từ quy tắc gửi trạng thái, xây nguyên mẫu, đến kiểm thử tính đúng và cân nhắc hiệu năng. Toàn bộ ví dụ dùng **các chậu cây ảo bất động** trong mô phỏng bộ nhớ. Không có tài khoản thật, dữ liệu thật bị ẩn, máy chủ bên ngoài, socket hay yêu cầu mạng.

### Kiến thức nên có

Bạn nên biết mảng, tập hợp, bảng ánh xạ, bình phương khoảng cách trong mặt phẳng và khác biệt giữa trạng thái máy chủ với bản sao máy khách. Ví dụ chính dùng JavaScript với Node.js và thư viện kiểm thử tích hợp; không cần thư viện game hoặc tài khoản dịch vụ.

### Thuật ngữ sử dụng

| Thuật ngữ | Nghĩa trong bài |
|---|---|
| Observer | Bên quan sát gắn với một kết nối và một điểm quan sát được máy chủ công nhận |
| Relevance set | Tập đối tượng được chọn cho bên quan sát ở một lần cập nhật |
| Baseline | Trạng thái nền đầy đủ đủ để tạo một bản sao hợp lệ, không cần bản cập nhật trước đó |
| Enter | Một đối tượng bắt đầu có mặt trong lát cắt của kết nối |
| Leave | Một đối tượng không còn có mặt trong lát cắt đó |
| Proxy | Bản sao cục bộ biểu diễn đối tượng máy chủ trên máy khách |
| Hysteresis | Ngưỡng vào và ngưỡng ra khác nhau, quyết định có sử dụng trạng thái trước |
| Generation | Số thế hệ để phân biệt các lần tồn tại khác nhau của cùng một id |
| Epoch | Định danh đời phiên kết nối; bài dùng số nguyên dương do phía tin cậy thiết lập |

Không hiểu “visibility” trong tài liệu mạng là chỉ riêng việc renderer có vẽ đối tượng hay không. Chẳng hạn, [tài liệu Object visibility của Unity Netcode for GameObjects 1.11.0](https://mp-docs.dl.it.unity3d.com/netcode/1.11.0/basics/object-visibility/) mô tả visibility theo góc nhìn mạng và bản sao đối tượng ở máy khách.

## 2. Ba câu hỏi phải tách riêng

Giả sử thế giới có bốn chậu cây ảo:

| Chậu | Vị trí x, y | Quyền xem giả lập | Nội dung công khai có thể gửi |
|---|---|---|---|
| aloe | 1, 0 | Linh, thuộc phòng glasshouse | Nhãn, vị trí, giai đoạn phát triển |
| basil | 2, 0 | Linh, thuộc phòng glasshouse | Nhãn, vị trí, giai đoạn phát triển |
| fern | 9, 0 | Linh, thuộc phòng glasshouse | Nhãn, vị trí, giai đoạn phát triển |
| orchid | 0, 0 | Chỉ Minh, thuộc phòng glasshouse | Không gửi cho Linh |

Linh đang ở gốc tọa độ. Orchid gần nhất, nhưng vẫn không được gửi cho Linh. Khoảng cách không tạo ra quyền đọc.

| Lớp quyết định | Câu hỏi | Nơi ra quyết định có thẩm quyền | Nếu không đạt |
|---|---|---|---|
| Quyền công bố | Kết nối này có được nhận thông tin này không? | Máy chủ hoặc lớp chính sách tin cậy | Không đưa vào tải dữ liệu mới |
| Mức liên quan | Trong số dữ liệu được phép, phần nào cần cho trải nghiệm lúc này? | Máy chủ quản lý lát cắt | Có thể chưa đồng bộ hoặc giảm tần suất |
| Hiển thị | Trong số dữ liệu đã nhận, phần nào cần vẽ ở khung hình này? | Máy khách | Không vẽ, nhưng dữ liệu có thể vẫn đang nằm trong bộ nhớ |

### 2.1. Tắt vẽ không phải ngăn công bố

Nếu máy chủ gửi đầy đủ tất cả chậu cây rồi máy khách chỉ tắt renderer của một số chậu, máy khách vẫn đã nhận thông tin đó. Tắt vẽ giúp giảm công vẽ, không thu hồi được dữ liệu đã chuyển đến bên nhận.

Với dữ liệu không được phép công bố, hãy loại bỏ ở phía có thẩm quyền **trước khi tuần tự hóa**. Không dựa vào màu trong suốt, một cờ ẩn giao diện hoặc lời hứa rằng máy khách sẽ không đọc trường đó.

[Tài liệu Interest Management của Mirror](https://mirror-networking.gitbook.io/docs/manual/interest-management) trình bày lý do chỉ gửi phần thế giới phù hợp thay vì phát toàn bộ trạng thái cho mọi người. Trong bài này, ta dùng nguyên tắc đó cho dữ liệu chậu cây giả lập và không xây dựng bất kỳ công cụ truy tìm thông tin bị ẩn nào.

### 2.2. Liên quan không phải quyền thực hiện hành động

Được nhận nhãn và vị trí của một chậu cây không mặc nhiên cho phép sửa, di chuyển hoặc xóa nó. Ngược lại, một hành động hợp lệ theo luật chơi đôi khi cần tham chiếu một đối tượng chưa được hiển thị cục bộ.

Do đó, nếu sau này thêm thao tác chăm cây, máy chủ vẫn phải kiểm tra riêng quyền thao tác, phiên làm việc và luật chơi. Bài này chỉ quyết định **dữ liệu đọc được công bố**, không triển khai đường nhận lệnh thay đổi thế giới.

### 2.3. Rời vùng không xóa lịch sử đã biết

Một thông điệp leave có thể yêu cầu bản sao cục bộ dừng hiển thị và giải phóng bộ nhớ làm việc. Nó không chứng minh rằng bên nhận đã quên thông tin từng nhận. Người dùng hoặc chương trình có thể đã lưu thông tin đó từ trước.

Bảo đảm thực tế ở đây là:

> Tại mỗi bước hợp lệ, máy chủ chỉ tạo khung dữ liệu mới từ các đối tượng được phép công bố ở bước đó.

Đó không phải lời hứa “quyền vừa bị thu hồi thì dữ liệu cũ biến mất tức thì trên mọi thiết bị”. Thời gian vận chuyển, khung đang chờ xử lý và lịch sử bên nhận đều nằm ngoài bảo đảm đó.

## 3. Hợp đồng dữ liệu của nguyên mẫu nhà kính

Ta làm việc với thế giới hai chiều, đơn vị khoảng cách quy ước của game. Các chậu cây đứng yên trong từng đầu vào; một bước kiểm thử có thể thay bộ dữ liệu để mô phỏng thay đổi do máy chủ quản lý.

### 3.1. Đối tượng máy chủ và hình chiếu công khai

Một đối tượng ở máy chủ có thể chứa:

- id và generation;
- phòng logic;
- vị trí;
- nhãn;
- giai đoạn phát triển;
- danh sách người được xem giả lập;
- ghi chú nội bộ hoàn toàn hư cấu.

Bản ghi gửi cho máy khách chỉ gồm:

```json
{
  "key": "aloe:1",
  "id": "aloe",
  "generation": 1,
  "x": 1,
  "y": 0,
  "stage": 0,
  "label": "aloe"
}
```

Không sao chép toàn bộ đối tượng bằng một phép trải thuộc tính rồi hy vọng xóa đủ trường về sau. Hãy tạo đối tượng mới từ **danh sách trường được phép**.

Nhãn trong ví dụ là văn bản. Nếu gắn nhãn vào giao diện web, hiển thị dưới dạng văn bản, không tự diễn giải nó thành HTML. Việc kiểm tra schema trên máy khách hỗ trợ tính đúng của bản sao, nhưng không thay thế việc lọc trước khi gửi ở máy chủ: một trường không được phép đã tới máy khách thì sự công bố đã xảy ra.

### 3.2. Observer là dữ liệu do phía tin cậy quản lý

Observer trong ví dụ có id, epoch, vị trí và danh sách phòng được phép quan sát. Tất cả do chương trình mô phỏng cấp trực tiếp.

Không triển khai bằng cách cho một gói yêu cầu tùy ý tự khai “tôi được xem mọi phòng” rồi dùng nguyên văn. Trong sản phẩm thật, tọa độ quan sát, camera phụ, chế độ khán giả và quyền phòng phải tuân theo luật được máy chủ xác nhận. Một camera phụ hợp lệ cũng mở rộng lượng dữ liệu có thể công bố; cần có hạn mức riêng chứ không tự động hợp nhất vô hạn.

### 3.3. Danh tính đối tượng không chỉ là id

Khóa của bài là cặp:

```text
entityKey = id + ":" + generation
```

Id được giới hạn bằng biểu thức chính quy ASCII và không chứa dấu hai chấm. Generation là số nguyên dương an toàn trong JavaScript.

Nếu chậu aloe thế hệ 1 kết thúc và một chậu mới dùng lại id aloe với thế hệ 2, máy khách phải xử lý như **rời khóa aloe:1, vào khóa aloe:2**. Không áp dụng trạng thái cũ của aloe:1 cho aloe:2 chỉ vì hai đối tượng có cùng id.

Đây là quy tắc định danh của mô hình, không phải cơ chế xác thực hoặc mã hóa. Máy chủ thực tế phải quản lý cấp generation và đời phiên một cách nhất quán.

## 4. Định nghĩa tập và các bất biến

Với kết nối c tại bước t, đặt:

- U_t: toàn bộ đối tượng tồn tại trong ảnh chụp thế giới của bước t.
- A(c, t): tập đối tượng trong U_t được phép công bố cho c.
- V(c, t): tập đã được máy chủ chọn cho c ở bước t.
- K: số đối tượng tối đa trong một lát cắt.
- B: số đối tượng mới được nhận vào tối đa mỗi bước.
- R_in: bán kính cho đối tượng chưa nằm trong lát cắt.
- R_out: bán kính để giữ đối tượng đã nằm trong lát cắt, với R_out lớn hơn hoặc bằng R_in.

Tính các đối tượng cũ còn đủ điều kiện:

```text
Retained =
  { p thuộc U_t giao A(c,t) :
      key(p) thuộc Keys(V(c,t-1))
      và distance(p, observer) <= R_out }
```

Tính ứng viên mới:

```text
NewCandidates =
  { p thuộc U_t giao A(c,t) :
      key(p) không thuộc Keys(V(c,t-1))
      và distance(p, observer) <= R_in }
```

Sắp NewCandidates theo khoảng cách tăng dần, rồi theo khóa để phân xử hòa. Chọn tối đa min(B, K - |Retained|) phần tử đầu, gọi là Admitted. Cuối cùng:

```text
V(c,t) = Retained hợp Admitted
```

Đây là chính sách **giữ chỗ cho đối tượng cũ còn hợp lệ**. Nó không thay thế đối tượng cũ chỉ vì xuất hiện một chậu mới gần hơn.

### Bất biến cần giữ

1. V(c,t) luôn là tập con của A(c,t).
2. Số phần tử của V(c,t) không vượt K.
3. Số khóa vào mới không vượt B trong một bước.
4. Đối tượng mới chỉ vào ở khoảng cách không vượt R_in.
5. Đối tượng được giữ chỉ ở khoảng cách không vượt R_out.
6. Một khóa không xuất hiện hai lần trong một khung.
7. Bản ghi công khai chỉ chứa các trường đã định nghĩa.
8. Quyền bị thu hồi loại đối tượng khỏi khung mới, không chờ ngân sách vào.
9. Máy khách chỉ thay trạng thái sau khi khung mới đã được kiểm tra đầy đủ.

Các bất biến này mô tả chính sách của nguyên mẫu. Chúng không chứng minh rằng mọi đối tượng đủ điều kiện cuối cùng đều được nhận vào. Nếu K chỗ luôn có người giữ hợp lệ, một ứng viên mới có thể chờ mãi.

### Vì sao dùng bình phương khoảng cách?

Với dx = p.x - observer.x và dy = p.y - observer.y:

```text
d² = dx² + dy²
d <= R tương đương d² <= R², khi R không âm.
```

So sánh bình phương tránh việc lấy căn bậc hai cho từng ứng viên. Phải dùng cùng hệ tọa độ, cùng đơn vị và cùng thời điểm ảnh chụp. Không trộn vị trí hiển thị đã nội suy ở máy khách với vị trí có thẩm quyền ở máy chủ mà không có một hợp đồng rõ ràng.

## 5. Hysteresis: một đường biên không đủ ổn định

Nếu chỉ có bán kính 10, một điểm quan sát dao động nhỏ có thể làm cùng chậu cây lặp lại enter, leave, enter, leave. Mỗi lần vào lại thường cần tạo bản sao và nhận baseline, gây tốn công dù thế giới gần như không đổi.

Chọn R_in = 10 và R_out = 12:

- Chưa có trong lát cắt: chỉ vào khi d không vượt 10.
- Đã có trong lát cắt: tiếp tục ở lại khi d không vượt 12.
- Trong vành 10 < d <= 12: kết quả phụ thuộc trạng thái trước.

| Bước | Khoảng cách | Có ở bước trước? | Có sau xét vùng? | Lý do |
|---|---:|---|---|---|
| 1 | 10.2 | Không | Không | Chưa vào được ngưỡng trong |
| 2 | 10.0 | Không | Có thể có | Đạt ngưỡng vào; còn phụ thuộc chỗ và B |
| 3 | 10.2 | Có | Có | Nằm trong ngưỡng ra |
| 4 | 12.0 | Có | Có | Bài dùng dấu nhỏ hơn hoặc bằng |
| 5 | 12.001 | Có | Không | Vượt ngưỡng ra |
| 6 | 11.0 | Không | Không | Không được dùng ngưỡng ra để tái nhập |
| 7 | 10.0 | Không | Có thể có | Đủ điều kiện vào lại |

Không có quyền thì kết quả luôn là không, kể cả ở khoảng cách 0. Không áp dụng “thời gian nán lại” để trì hoãn thu hồi quyền.

### Chọn độ rộng vành trễ

Vành quá hẹp giảm ít dao động. Vành quá rộng giữ nhiều bản sao không còn hữu ích, tăng dữ liệu cập nhật và chiếm K chỗ lâu hơn.

Có thể bắt đầu bằng cách đo:

- dao động vị trí quan sát giữa các bước;
- tốc độ thay đổi vùng khi đi dọc biên;
- chi phí một lần baseline;
- thời gian chờ của đối tượng mới;
- số proxy còn giữ nhưng không còn được vẽ.

Không có tỷ lệ phần trăm phù hợp với mọi trò chơi. Bài chọn 10 và 12 để phép tính dễ kiểm tra, không phải một thông số khuyến nghị chung.

Hysteresis không tự giải quyết điểm quan sát dịch chuyển xa tức thời. Khi chuyển phòng, đổi đời cảnh hoặc thiết lập phiên mới, hãy xác định rõ có xóa lát cắt cũ hay chuyển tiếp một cách có kiểm soát. Việc chỉ tăng R_out để che mọi tình huống thường làm phạm vi công bố quá rộng.

## 6. Giới hạn K và ngân sách baseline B

Ràng buộc số lượng là một phần của quy tắc, không phải bước cắt bừa mảng sau khi đã gửi.

Với K = 3, B = 1 và thứ tự khoảng cách aloe, basil, fern:

| Bước | Đối tượng được giữ | Đối tượng vào mới | Lát cắt kết quả |
|---|---|---|---|
| 1 | Không có | aloe | aloe |
| 2 | aloe | basil | aloe, basil |
| 3 | aloe, basil | fern | aloe, basil, fern |
| 4 | Cả ba còn hợp lệ | Không có | aloe, basil, fern |

Orchid ở vị trí 0 nhưng chỉ Minh được xem sẽ không tham gia lựa chọn cho Linh. Không tính nó vào danh sách chờ công khai, không gửi id hoặc lý do bị loại cho Linh.

### 6.1. Ngân sách vào không phải ngân sách ra

Nếu ở bước 5 quyền xem aloe bị thu hồi, aloe phải bị loại khỏi khung mới. Không được nói “B đã dùng hết nên chờ bước sau mới leave”.

Với giao thức incremental, một hàng đợi điều khiển ra vùng cần bảo đảm không bị dồn vô hạn phía sau hàng đợi baseline vào. Với khung đầy đủ của bài, tập kết quả không chứa aloe nữa; máy khách suy ra leave khi thay tập.

### 6.2. Giữ đối tượng cũ là một lựa chọn, không phải tối ưu tuyệt đối

Chính sách giữ chỗ giảm churn và dễ kiểm thử, nhưng có đánh đổi:

- Một chậu gần hơn vừa xuất hiện có thể phải chờ.
- Không có bảo đảm công bằng hoặc thời hạn được vào.
- K nhỏ có thể làm trải nghiệm thiếu đối tượng quan trọng.
- B nhỏ làm quá trình lấp đầy sau đổi vùng chậm hơn.

Nếu cảnh có loại đối tượng bắt buộc cho luật chơi, hãy thiết kế lớp ưu tiên hoặc phần dung lượng dành riêng. Không để một vật trang trí vô tình chặn dữ liệu cần thiết để hiểu trạng thái game.

Một phiên bản có thay thế cần thêm quy tắc: mức chênh lệch ưu tiên đủ lớn, số thay thế tối đa, thời gian giữ tối thiểu và điều kiện bỏ giữ khi quyền đổi. Đừng quảng cáo ưu tiên theo khoảng cách là “công bằng” khi chưa định nghĩa công bằng là gì.

### 6.3. Số lượng không phải số byte

K giới hạn số hàng; B giới hạn số lần nhận vào. Chúng chưa tự giới hạn chính xác số byte, CPU hoặc thời gian tạo đối tượng.

Trong mã mẫu, nhãn, tọa độ và id có miền giá trị hữu hạn để tránh dữ liệu không giới hạn, nhưng không tuyên bố một trần byte cụ thể cho mọi bộ mã hóa. Hệ thống thực nên đo kích thước tuần tự hóa và có trần byte riêng.

Nếu dùng giới hạn byte, lựa chọn tập và việc công bố tập phải nhất quán. Không ghi known ở máy chủ là 20 đối tượng rồi cắt payload còn 12 đối tượng mà vẫn coi 8 đối tượng bị cắt đã được giới thiệu thành công.

## 7. Enter, baseline, cập nhật và leave

### 7.1. Vòng đời logic

```mermaid
stateDiagram-v2
    state "Chưa có trong lát cắt" as Absent
    state "Ứng viên đủ quyền và trong R_in" as Candidate
    state "Chờ chỗ hoặc ngân sách vào" as Waiting
    state "Có trong lát cắt với baseline" as Present
    state "Phiên đã kết thúc" as Ended
    [*] --> Absent
    Absent --> Candidate: đủ điều kiện vào
    Candidate --> Waiting: hết K hoặc hết B của bước
    Waiting --> Candidate: bước kế tiếp còn đủ điều kiện
    Candidate --> Absent: mất quyền hoặc không còn đủ điều kiện
    Waiting --> Absent: mất quyền hoặc không còn đủ điều kiện
    Candidate --> Present: được chọn và có baseline đầy đủ
    Present --> Present: còn quyền và trong R_out
    Present --> Absent: mất quyền, biến mất, vượt R_out hoặc đổi thế hệ
    Absent --> Ended: kết thúc phiên
    Candidate --> Ended: kết thúc phiên
    Waiting --> Ended: kết thúc phiên
    Present --> Ended: kết thúc phiên và gỡ bản sao
    Ended --> [*]
```

Candidate và Waiting là hai trạng thái logic ở phía chọn tập, không có nghĩa máy khách đã có proxy. Trong nguyên mẫu, các ứng viên chờ được tính lại từ ảnh chụp hiện tại mỗi bước, không có một hàng đợi pending tồn tại độc lập. Một ứng viên mất quyền trước khi được nhận vào sẽ không được phát baseline sau đó.

Một baseline tối thiểu phải đủ để dựng proxy hợp lệ cho loại đối tượng đó. Ở đây đó là toàn bộ bản ghi công khai. Nếu game khác cần loại tài nguyên, hệ quy chiếu hoặc phiên bản prefab, các trường ấy phải được định nghĩa rõ trong schema.

Leave khỏi lát cắt chỉ xóa proxy của **kết nối đó**. Nó không xóa chậu cây trên máy chủ hoặc khỏi lát cắt của người khác. Việc đối tượng thật sự chấm dứt tồn tại là một sự kiện thế giới khác, dù kết quả bản sao cục bộ có thể cùng là không còn proxy.

### 7.2. Hai cách biểu diễn giao thức

| Biểu diễn | Đặc điểm | Điều phải giải quyết |
|---|---|---|
| Khung đầy đủ | Mỗi khung chứa toàn bộ lát cắt đã chọn | Tốn lặp trạng thái, nhưng khung mới độc lập khung cũ |
| Thay đổi gia tăng | Tách enter baseline, update và leave | Cần biết nền nào đã có, thứ tự, mất bản tin, tái nhập, phục hồi |

**Mã mẫu chọn khung đầy đủ.** Khi một khóa mới xuất hiện trong khung, hàng của nó là baseline. Khi một khóa cũ không còn xuất hiện trong khung mới, máy khách phát sinh leave. Với khóa còn tồn tại, hàng mới thay trạng thái công khai cũ.

Do đó B trong ví dụ là số **khóa mới nhận vào**, không có nghĩa những hàng cũ không được gửi lại. Đây là nguyên mẫu ưu tiên tính đúng của vòng đời, không phải bộ mã hóa delta tiết kiệm nhất.

Không chuyển sang giao thức incremental chỉ bằng cách xóa các hàng không đổi khỏi members. Khi đó, “không có trong payload” đã đổi nghĩa từ leave sang không thay đổi. Máy khách cần một hợp đồng khác và các bản tin enter/update/leave rõ ràng.

### 7.3. Epoch, sequence và generation giải ba việc khác nhau

| Trường | Phân biệt | Không thay thế cho |
|---|---|---|
| epoch | Đời phiên kết nối | Quyền xem |
| seq | Thứ tự các khung đầy đủ trong cùng phiên | Đồng hồ thời gian thực |
| generation | Đời tồn tại của một id đối tượng | Định danh phiên |

Máy khách chỉ nhận khung có epoch đúng phiên được phía tin cậy thiết lập. Trong cùng epoch, nó bỏ qua seq cũ hoặc bằng seq đã nhận.

Ví dụ, khung 3 đến trước khung 2. Vì khung 3 là một lát cắt đầy đủ, máy khách cài khung 3 rồi bỏ khung 2. Nó không cần nền của khung 2. Bảo đảm này **không áp dụng nguyên xi cho delta** phụ thuộc nền trước.

Sau reconnect, ví dụ tạo một ClientView mới với epoch mới và tập rỗng. Không tự chấp nhận một epoch bất kỳ chỉ vì số của nó lớn hơn. Trong sản phẩm, việc thiết lập epoch phải nằm trong cơ chế quản lý phiên đáng tin cậy; con số trong payload không tự chứng minh nguồn gửi.

### 7.4. Khi nào cần token lần đăng ký?

Nếu dùng các bản tin riêng biệt và một đối tượng rời rồi vào lại cùng id/generation, chỉ generation của đối tượng chưa đủ phân biệt hai lần đăng ký vào lát cắt. Khi đó có thể thêm subscription token do máy chủ cấp, bên cạnh epoch và khóa đối tượng.

Update chỉ được áp dụng khi proxy đã có baseline phù hợp và token khớp. Leave hoặc tombstone phải ngăn update cũ làm proxy sống lại. Nếu thiếu baseline, bỏ hoặc chờ trong một vùng đệm có giới hạn, không tự dựng một proxy thiếu trường.

Nguyên mẫu tránh bài toán này bằng khung đầy đủ có seq toàn lát cắt. Đừng cho rằng mã mẫu đã triển khai xác nhận baseline, hàng đợi delta, retransmission hay giao thức vận chuyển.

## 8. Quy trình một bước ở máy chủ

```mermaid
flowchart TD
    A["Ảnh chụp thế giới và observer"] --> B["Kiểm tra miền giá trị và phiên"]
    B --> C["Lọc quyền công bố"]
    C --> D["Phân loại khóa cũ và khóa mới"]
    D --> E["Giữ khóa cũ trong R_out"]
    D --> F["Lọc khóa mới trong R_in"]
    F --> G["Xếp theo khoảng cách rồi khóa"]
    E --> H["Tính chỗ trống K"]
    G --> I["Nhận tối đa B và số chỗ trống"]
    H --> I
    I --> J["Tạo hình chiếu trường công khai"]
    J --> K["Tạo khung đầy đủ epoch seq members"]
    K --> L["Cập nhật known phía máy chủ"]
```

Tất cả quyết định của một bước nên đọc cùng một ảnh chụp hợp lệ. Nếu quyền thay đổi giữa lúc chọn đối tượng và lúc tuần tự hóa từ một đối tượng dùng chung đang bị sửa, điều kiện lúc chọn có thể không còn đúng lúc gửi.

Nguyên mẫu đồng bộ, chạy trong một lượt JavaScript, sao chép dữ liệu cần dùng và không có callback bất đồng bộ giữa các bước. Mô hình đa luồng hoặc nhiều dịch vụ cần cơ chế ảnh chụp/phiên bản tương ứng. Không suy ra tính nguyên tử xuyên hệ thống từ một hàm đồng bộ.

Trạng thái known trong ServerView nghĩa là **đã được máy chủ chọn ở bước trước**, không phải đã được máy khách xác nhận nhận. Trong giao thức full-view của bài, khung mới vẫn đầy đủ nên phân biệt đó không tạo phụ thuộc baseline. Với delta, “đã đưa vào hàng gửi” và “bên nhận có nền” là hai trạng thái khác nhau.

## 9. Tìm ứng viên nhanh hơn mà không đổi luật

Mã mẫu duyệt tối đa 5.000 chậu cho mỗi bước của một kết nối, rồi sắp các ứng viên mới. Với N đối tượng và C kết nối, cách duyệt thẳng có phần tìm kiếm xấp xỉ O(CN). Nó đơn giản, phù hợp làm bản tham chiếu cho kiểm thử, nhưng không phải lựa chọn cuối cùng cho cảnh lớn.

### 9.1. Lưới không gian là broad phase

Chia mặt phẳng thành ô cạnh h. Chỉ số ô:

```text
cellX = floor(x / h)
cellY = floor(y / h)
```

Với tọa độ âm phải dùng floor. Ví dụ floor(-1/8) = -1, không phải 0.

Để tìm ứng viên trong bán kính R, lấy các ô cắt hình vuông bao quanh hình tròn rồi kiểm tra khoảng cách chính xác. Ô giao nhau chỉ tạo **tập ứng viên rộng**, không chứng minh đối tượng nằm trong hình tròn hoặc được phép xem.

Một cách bảo toàn luật của bài:

1. Lấy ứng viên mới từ các ô giao vùng R_in.
2. Xét riêng toàn bộ khóa đang known để kiểm tra tồn tại, quyền và R_out.
3. Hợp tập trước khi tạo kết quả, loại trùng.
4. Vẫn áp dụng phép so sánh khoảng cách chính xác và whitelist thuộc tính.

Hoặc truy vấn vùng R_out rồi phân biệt khóa cũ/mới ở bước lọc chính xác. Nếu chỉ truy vấn R_in cho tất cả, bạn sẽ loại sai những đối tượng đang được giữ ở vành trễ.

### 9.2. Chỉ mục cũng phải có đời sống

Nếu sau này chậu được chuyển vị trí bởi máy chủ:

- cập nhật ô khi đối tượng thay vị trí;
- xóa mục cũ khi đối tượng chấm dứt;
- không để mục cùng id nhưng generation cũ trỏ vào đối tượng mới;
- áp dụng thay đổi chỉ mục và ảnh chụp có thứ tự nhất quán.

So sánh kết quả bản chỉ mục với bản duyệt thẳng trên cùng đầu vào là một kiểm thử hữu ích. Số ô ít không có nghĩa chắc chắn nhanh hơn: một ô đông vẫn có thể chứa rất nhiều ứng viên. Cần đo mật độ, số ứng viên và thời gian thực tế.

### 9.3. Khoảng cách không phải mọi loại liên quan

Các game khác có thể cần cùng phòng, cùng tầng, cùng nhóm hợp tác hoặc một sự kiện luật chơi được máy chủ xác nhận. Không giả định người ở gần theo đường thẳng luôn có cùng quyền hoặc cùng thông tin cần thiết.

Ví dụ ở hai tầng chồng lên nhau có khoảng cách ngang nhỏ nhưng không cùng không gian chơi. Có thể dùng room/scene như điều kiện trước hình học, hoặc đặt hệ quy chiếu rõ cho từng không gian.

Tài liệu [Actor Relevancy của Unreal Engine](https://dev.epicgames.com/documentation/en-us/unreal-engine/actor-relevancy-in-unreal-engine) mô tả mức liên quan theo từng kết nối và có các quy tắc liên quan riêng của engine. Các tập, bán kính và chính sách giữ chỗ trong bài là thiết kế minh họa, không phải bản triển khai lại toàn bộ quy tắc của Unreal.

## 10. Ví dụ hoàn chỉnh: lát cắt nhà kính từ máy chủ đến bản sao

### Dữ kiện và tiêu chí đầu ra

Linh quan sát tại (0,0), epoch 1, phòng glasshouse. Dùng R_in = 10, R_out = 12, K = 3 và B = 1. Ảnh chụp ban đầu có aloe ở (1,0), basil ở (2,0), fern ở (9,0), đều được Linh xem; orchid ở (0,0) chỉ cho Minh. Tất cả có generation 1, stage 0, nhãn bằng id và y = 0. Chương trình tự dựng toàn bộ đầu vào, không cần lấy dữ liệu ngoài.

Sản phẩm là một file JavaScript chạy độc lập gồm bộ chọn ở máy chủ, schema công khai, bản sao máy khách và kiểm thử. Chỉ frame là dữ liệu dành cho bên nhận; diagnostics ở lại phía kiểm thử máy chủ. Luồng đầu-cuối chính phải cho kết quả:

| Bước máy chủ | Thay đổi đầu vào | Khóa trong frame đầy đủ | Quan sát ở máy khách |
|---|---|---|---|
| 1 | Ảnh chụp ban đầu | aloe:1 | Cài f1, tạo một proxy |
| 2 | Giữ nguyên | aloe:1, basil:1 | Cố ý chưa cài f2 |
| 3 | Giữ nguyên | aloe:1, basil:1, fern:1 | Cài f3, tạo thêm hai proxy; f2 đến sau bị bỏ |
| 4 | Thu hồi quyền xem aloe | basil:1, fern:1 | Cài khung mới, gỡ aloe:1; f1 cũ không thể phục hồi nó |

Ở cả bốn bước, orchid và các trường nội bộ không có trong frame. Mỗi bước máy chủ vẫn nhận vào không quá B; việc máy khách nhảy từ f1 tới f3 có hai enter không vi phạm ràng buộc đó.

### Vì sao chọn thiết kế này?

1. **Tách quyền khỏi xếp hạng:** quyền lọc trước hình học nên orchid không chiếm chỗ, không vào danh sách công khai và không được cứu bởi bán kính hay ưu tiên.
2. **Giữ khóa cũ với hai ngưỡng:** giảm churn ở vành biên; đổi lại ứng viên mới không được hứa một thời hạn chờ tối đa. K và B ràng buộc hai tài nguyên logic khác nhau.
3. **Khung đầy đủ tự chứa:** máy khách có thể bỏ qua f2 mà vẫn cài đúng f3. Đổi lại dữ liệu của thành viên cũ bị gửi lặp; đây không phải mã hóa delta.
4. **Whitelisted baseline và thay tập nguyên tử:** mọi khóa được đưa vào đều đủ bảy trường; một hàng lỗi khiến toàn khung mới bị từ chối, thay vì cài trước một phần rồi mới báo lỗi.

Các nhánh ngoại lệ được chạy ngay trong bộ thử: d = R_in được vào nhưng d > R_out phải rời; mất quyền loại khóa khỏi khung mới dù vẫn ở gần; thay generation tạo leave khóa cũ/enter khóa mới; sai epoch hoặc seq cũ không đổi bản sao; đầu vào lỗi không tăng seq hay commit known. Các nhóm này dùng ServerView/ClientView riêng khi cần, không nối nhầm thành bước 5 của bảng luồng chính.

### Chương trình chạy độc lập

Chép **toàn bộ khối mã dưới đây** vào một file JavaScript của riêng bạn, ví dụ interest-plants.cjs, rồi chạy bằng Node.js:

```text
node interest-plants.cjs
```

Đoạn mã chỉ dùng bộ nhớ và node:assert/strict. Không mở cổng, không tạo kết nối, không đọc hoặc ghi file khi chạy. Dữ liệu quyền và ghi chú là hư cấu. Nó không phải hướng dẫn đọc dữ liệu bị ẩn trong một trò chơi thật.

Mỗi ServerView phục vụ đúng một observer/epoch. ClientView chỉ là mô hình bản sao. Vòng kiểm thử mô phỏng các thứ tự đưa khung cho hàm apply, không mô phỏng một giao thức mạng thật.

```javascript
"use strict";
const assert = require("node:assert/strict");
const ID = /^[a-z][a-z0-9-]{0,23}$/;
const MAX_WORLD = 5000;
const COORD_LIMIT = 1_000_000;
const ROW_FIELDS = ["generation", "id", "key", "label", "stage", "x", "y"];
const clone = value => JSON.parse(JSON.stringify(value));
const keyOf = p => p.id + ":" + p.generation;
const cmpKey = (a, b) => {
  const x = keyOf(a), y = keyOf(b);
  return x < y ? -1 : x > y ? 1 : 0;
};
function need(test, message) {
  if (!test) throw new Error(message);
}
function validId(value) {
  return typeof value === "string" && ID.test(value);
}
function validCounter(value) {
  return Number.isSafeInteger(value) && value > 0;
}
function validCoord(value) {
  return Number.isFinite(value) && Math.abs(value) <= COORD_LIMIT;
}
function normalizeWorld(world) {
  need(Array.isArray(world) && world.length <= MAX_WORLD, "world limit");
  const ids = new Set();
  return world.map(p => {
    need(p && validId(p.id) && !ids.has(p.id), "plant id");
    ids.add(p.id);
    need(validCounter(p.generation), "plant generation");
    need(validId(p.room), "plant room");
    need(validCoord(p.x) && validCoord(p.y), "plant position");
    need(Number.isInteger(p.stage) && p.stage >= 0 && p.stage <= 3, "stage");
    need(typeof p.label === "string" && [...p.label].length <= 32, "label");
    need(Array.isArray(p.audience) && p.audience.length <= 64 &&
      p.audience.every(validId), "audience");
    return {
      id: p.id, generation: p.generation, room: p.room,
      x: p.x, y: p.y, stage: p.stage, label: p.label,
      audience: new Set(p.audience)
    };
  });
}
function normalizeObserver(o, owner, epoch) {
  need(o && o.id === owner && o.epoch === epoch, "observer session");
  need(validCoord(o.x) && validCoord(o.y), "observer position");
  need(Array.isArray(o.rooms) && o.rooms.length <= 16 &&
    o.rooms.every(validId), "observer rooms");
  return {id: owner, x: o.x, y: o.y, rooms: new Set(o.rooms)};
}
function mayDisclose(o, p) {
  return o.rooms.has(p.room) && p.audience.has(o.id);
}
function distance2(o, p) {
  const dx = o.x - p.x, dy = o.y - p.y;
  return dx * dx + dy * dy;
}
function publicRow(p) {
  return {
    key: keyOf(p), id: p.id, generation: p.generation,
    x: p.x, y: p.y, stage: p.stage, label: p.label
  };
}
class ServerView {
  constructor(owner, epoch, cfg) {
    need(validId(owner) && validCounter(epoch), "session config");
    need(cfg && Number.isFinite(cfg.enter) && cfg.enter > 0 &&
      Number.isFinite(cfg.leave) && cfg.leave >= cfg.enter &&
      cfg.leave <= 10_000, "radii");
    need(Number.isInteger(cfg.capacity) && cfg.capacity >= 1 &&
      cfg.capacity <= 64, "capacity");
    need(Number.isInteger(cfg.baselineBudget) && cfg.baselineBudget >= 1 &&
      cfg.baselineBudget <= cfg.capacity, "baseline budget");
    this.owner = owner;
    this.epoch = epoch;
    this.cfg = {...cfg};
    this.seq = 0;
    this.known = new Map();
  }
  step(world, observer) {
    // Validate all inputs before changing seq or known.
    const plants = normalizeWorld(world);
    const o = normalizeObserver(observer, this.owner, this.epoch);
    need(this.seq < Number.MAX_SAFE_INTEGER, "sequence exhausted");
    const old = this.known;
    const retained = [], newcomers = [];
    const in2 = this.cfg.enter ** 2, out2 = this.cfg.leave ** 2;
    for (const p of plants) {
      // Authorization is evaluated before hysteresis or capacity.
      if (!mayDisclose(o, p)) continue;
      const d2 = distance2(o, p);
      if (old.has(keyOf(p))) {
        if (d2 <= out2) retained.push(p);
      } else if (d2 <= in2) {
        newcomers.push({p, d2});
      }
    }
    retained.sort(cmpKey);
    newcomers.sort((a, b) => a.d2 - b.d2 || cmpKey(a.p, b.p));
    const slots = this.cfg.capacity - retained.length;
    const admitted = newcomers.slice(0, Math.min(slots, this.cfg.baselineBudget));
    const selected = retained.concat(admitted.map(item => item.p)).sort(cmpKey);
    const next = new Map(selected.map(p => [keyOf(p), publicRow(p)]));
    const enters = [...next.keys()].filter(key => !old.has(key));
    const leaves = [...old.keys()].filter(key => !next.has(key));
    const frame = {
      epoch: this.epoch, seq: this.seq + 1,
      members: [...next.values()].map(clone)
    };
    // These diagnostics stay server-side; only frame is a client payload.
    const diagnostics = {
      enters, leaves, retained: retained.length,
      waiting: newcomers.length - admitted.length, known: next.size
    };
    this.known = next;
    this.seq += 1;
    return {frame, diagnostics};
  }
}
function validateRows(rows, capacity) {
  need(Array.isArray(rows) && rows.length <= capacity, "frame capacity");
  const ids = new Set();
  return new Map(rows.map(row => {
    need(row && typeof row === "object" &&
      JSON.stringify(Object.keys(row).sort()) === JSON.stringify(ROW_FIELDS),
      "public schema");
    need(validId(row.id) && !ids.has(row.id), "frame duplicate id");
    ids.add(row.id);
    need(validCounter(row.generation) && row.key === keyOf(row), "frame key");
    need(validCoord(row.x) && validCoord(row.y), "frame position");
    need(Number.isInteger(row.stage) && row.stage >= 0 && row.stage <= 3,
      "frame stage");
    need(typeof row.label === "string" && [...row.label].length <= 32,
      "frame label");
    return [row.key, clone(row)];
  }));
}
class ClientView {
  constructor(epoch, capacity) {
    need(validCounter(epoch), "client epoch");
    need(Number.isInteger(capacity) && capacity >= 1 && capacity <= 64,
      "client capacity");
    this.epoch = epoch; // Set by the trusted session setup, not by a frame.
    this.capacity = capacity;
    this.seq = 0;
    this.members = new Map();
  }
  apply(frame) {
    need(frame && validCounter(frame.epoch) && validCounter(frame.seq),
      "frame envelope");
    if (frame.epoch !== this.epoch) return {accepted: false, reason: "epoch"};
    if (frame.seq <= this.seq) return {accepted: false, reason: "stale"};
    // Full frame: skipped sequence numbers do not require an older baseline.
    const next = validateRows(frame.members, this.capacity);
    const enters = [...next.keys()].filter(key => !this.members.has(key));
    const leaves = [...this.members.keys()].filter(key => !next.has(key));
    this.members = next; // Atomic replacement only after every row validates.
    this.seq = frame.seq;
    return {accepted: true, enters, leaves};
  }
}
function plant(id, x, extra = {}) {
  return {
    id, generation: 1, room: "glasshouse", x, y: 0,
    stage: 0, label: id, audience: ["linh"],
    privateMemo: "fictional-server-only-note", ...extra
  };
}
const observer = (extra = {}) => ({
  id: "linh", epoch: 1, x: 0, y: 0, rooms: ["glasshouse"], ...extra
});
const config = (extra = {}) => ({
  enter: 10, leave: 12, capacity: 3, baselineBudget: 1, ...extra
});
let checks = 0;
const eq = (a, b) => { checks++; assert.deepEqual(a, b); };
const ok = value => { checks++; assert.ok(value); };
const bad = fn => { checks++; assert.throws(fn); };
const keys = frame => frame.members.map(row => row.key);

// Budget, complete baselines, and authorization before proximity.
const server = new ServerView("linh", 1, config());
const client = new ClientView(1, 3);
let world = [
  plant("aloe", 1), plant("basil", 2), plant("fern", 9),
  plant("orchid", 0, {audience: ["minh"]})
];
const f1 = server.step(world, observer());
eq(keys(f1.frame), ["aloe:1"]);
eq(f1.diagnostics.waiting, 2);
eq(client.apply(f1.frame).enters, ["aloe:1"]);
const f2 = server.step(world, observer());
eq(keys(f2.frame), ["aloe:1", "basil:1"]);
const f3 = server.step(world, observer());
eq(keys(f3.frame), ["aloe:1", "basil:1", "fern:1"]);
eq(client.apply(f3.frame).enters, ["basil:1", "fern:1"]); // Gap is safe.
eq(client.apply(f2.frame).reason, "stale");
ok(!JSON.stringify(f3.frame).includes("orchid"));
ok(!JSON.stringify(f3.frame).includes("privateMemo"));
ok(!JSON.stringify(f3.frame).includes("audience"));
ok(!JSON.stringify(f3.frame).includes("glasshouse"));

// Hysteresis and exact boundaries.
const edge = new ServerView("linh", 1, config());
eq(keys(edge.step([plant("aloe", 10)], observer()).frame), ["aloe:1"]);
eq(keys(edge.step([plant("aloe", 12)], observer()).frame), ["aloe:1"]);
eq(keys(edge.step([plant("aloe", 12.001)], observer()).frame), []);
eq(keys(edge.step([plant("aloe", 11)], observer()).frame), []);
eq(keys(edge.step([plant("aloe", 10)], observer()).frame), ["aloe:1"]);
const ring = new ServerView("linh", 1, config());
eq(keys(ring.step([plant("aloe", 11)], observer()).frame), []);

// Revocation cannot be protected by hysteresis or baseline budget.
world = world.map(p => p.id === "aloe" ? {...p, audience: []} : p);
const revoked = server.step(world, observer());
eq(revoked.diagnostics.leaves, ["aloe:1"]);
eq(keys(revoked.frame), ["basil:1", "fern:1"]);
eq(client.apply(revoked.frame).leaves, ["aloe:1"]);
eq(client.apply(f1.frame).reason, "stale");
ok(!client.members.has("aloe:1"));

// Generation change is leave-old / enter-new even when id and position match.
const generation = new ServerView("linh", 1, config());
generation.step([plant("aloe", 1)], observer());
const fresh = generation.step([plant("aloe", 1, {generation: 2})], observer());
eq(fresh.diagnostics.leaves, ["aloe:1"]);
eq(fresh.diagnostics.enters, ["aloe:2"]);
const newSession = new ClientView(2, 3);
eq(newSession.apply(fresh.frame).reason, "epoch");
const epoch2 = new ServerView("linh", 2, config());
eq(newSession.apply(epoch2.step([plant("aloe", 1)],
  observer({epoch: 2})).frame).accepted, true);

// Removing local proxies does not remove the server plant.
const staticWorld = [plant("aloe", 1)];
const far = new ServerView("linh", 1, config());
far.step(staticWorld, observer());
eq(far.step(staticWorld, observer({x: 100})).diagnostics.leaves, ["aloe:1"]);
eq(staticWorld.length, 1);
eq(staticWorld[0].id, "aloe");

// Input failure and malformed fresh frames are atomic.
const stableSeq = server.seq, stableKnown = JSON.stringify([...server.known]);
bad(() => server.step([plant("bad", NaN)], observer()));
bad(() => server.step([plant("same", 0), plant("same", 1)], observer()));
bad(() => server.step([], observer({rooms: ["invalid room"]})));
eq(server.seq, stableSeq);
eq(JSON.stringify([...server.known]), stableKnown);
const clientBefore = JSON.stringify([...client.members]), seqBefore = client.seq;
bad(() => client.apply({epoch: 1, seq: 999,
  members: [{...f3.frame.members[0], privateMemo: "not-allowed"}]}));
bad(() => client.apply({epoch: 1, seq: 999, members: Array(4).fill(f3.frame.members[0])}));
eq(client.seq, seqBefore);
eq(JSON.stringify([...client.members]), clientBefore);

// Returned and accepted rows do not share mutable row objects with the server.
const copied = new ServerView("linh", 1, config());
const original = copied.step([plant("aloe", 1)], observer()).frame;
const copyClient = new ClientView(1, 3);
copyClient.apply(original);
original.members[0].label = "changed-after-apply";
eq(copied.known.get("aloe:1").label, "aloe");
eq(copyClient.members.get("aloe:1").label, "aloe");

// Deterministic tie-break for this ASCII id domain, independent of array order.
const a = [plant("basil", 1), plant("aloe", -1), plant("fern", 2)];
const orderA = new ServerView("linh", 1, config()).step(a, observer()).frame;
const orderB = new ServerView("linh", 1, config()).step([...a].reverse(), observer()).frame;
eq(orderA, orderB);

// Full frames may arrive out of order without reviving a removed object.
const reorderS = new ServerView("linh", 1, config());
const frames = [
  reorderS.step([plant("aloe", 0)], observer()).frame,
  reorderS.step([plant("aloe", 11)], observer()).frame,
  reorderS.step([plant("aloe", 13)], observer()).frame
];
for (const order of [[0, 1, 2], [0, 2, 1], [1, 0, 2],
  [1, 2, 0], [2, 0, 1], [2, 1, 0]]) {
  const c = new ClientView(1, 3);
  for (const index of order) c.apply(frames[index]);
  eq(c.seq, 3);
  eq(c.members.size, 0);
}

// Seeded property-style tests: no sockets, clocks, engine, or filesystem.
let seed = 413;
function random() {
  seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0;
  return seed / 2 ** 32;
}
const propertyS = new ServerView("linh", 1,
  config({capacity: 5, baselineBudget: 2}));
const propertyC = new ClientView(1, 5);
let previous = new Set();
for (let tick = 0; tick < 800; tick++) {
  const scene = Array.from({length: 32}, (_, i) =>
    plant("p-" + i, Math.floor(random() * 41) - 20, {
      y: Math.floor(random() * 21) - 10,
      generation: 1 + Math.floor(tick / 100),
      audience: random() < 0.7 ? ["linh"] : ["minh"],
      room: random() < 0.9 ? "glasshouse" : "closed-room"
    }));
  const o = observer({x: Math.floor(random() * 9) - 4});
  const result = propertyS.step(scene, o);
  const rows = result.frame.members;
  ok(rows.length <= 5);
  ok(result.diagnostics.enters.length <= 2);
  eq(result.diagnostics.enters.length,
    rows.filter(row => !previous.has(row.key)).length);
  for (const row of rows) {
    const p = scene.find(item => keyOf(item) === row.key);
    ok(p.audience.includes(o.id) && o.rooms.includes(p.room));
    const radius = previous.has(row.key) ? 12 : 10;
    ok(distance2(o, p) <= radius * radius);
    eq(Object.keys(row).sort(), ROW_FIELDS);
  }
  eq(propertyC.apply(result.frame).accepted, true);
  eq([...propertyC.members.values()], rows);
  previous = new Set(rows.map(row => row.key));
}
console.log("PASS " + checks + " assertions; 800 seeded ticks; 6 delivery orders.");
```

### Kết quả mong đợi

```text
PASS 10905 assertions; 800 seeded ticks; 6 delivery orders.
```

Số kiểm tra này thuộc đúng chương trình và bộ dữ liệu cố định phía trên. Không diễn giải nó thành số người chơi hỗ trợ, độ trễ mạng, khả năng chạy engine hay mức an toàn đã được chứng nhận.

## 11. Đọc chương trình theo các trách nhiệm

### 11.1. normalizeWorld và normalizeObserver

Các hàm chuẩn hóa giới hạn miền dữ liệu trước khi đổi trạng thái ServerView:

- Tối đa 5.000 đối tượng trong đầu vào thế giới.
- Mỗi id xuất hiện một lần trong cùng ảnh chụp.
- Generation và epoch là số nguyên dương an toàn.
- Tọa độ là số hữu hạn có trị tuyệt đối không quá 1.000.000.
- Stage thuộc 0, 1, 2 hoặc 3.
- Nhãn dài tối đa 32 điểm mã Unicode.
- Danh sách audience giả lập không quá 64 phần tử.
- Danh sách phòng của observer không quá 16 phần tử.
- K từ 1 đến 64; B từ 1 đến K.
- 0 < R_in <= R_out <= 10.000.

Đây là giới hạn học tập, không phải thông số engine. Kiểm tra id trùng ngăn hai hàng của cùng một id thế chỗ nhau âm thầm trong Map. Khi đổi generation, ảnh chụp hợp lệ chỉ có thế hệ mới, không đồng thời hai thế hệ cùng id.

Nếu đầu vào sai, step ném lỗi trước khi cập nhật seq hoặc known. Điều này bảo toàn tính nguyên tử của **lần gọi**, không tự giải quyết chính sách vận hành khi hệ thống cung cấp quyền gặp lỗi. Không có khung mới được trả về, nhưng bản sao cũ ở máy khách không vì thế tự biến mất.

Trong một sản phẩm thật, nếu không xác định được quyền hiện tại thì cần chính sách dừng công bố, đóng hoặc đặt lại phiên thích hợp. Không được tự phát lại dữ liệu cũ vô hạn rồi gọi đó là đã xử lý thu hồi quyền. Bài chỉ kiểm thử lỗi đầu vào trong mô hình đồng bộ, không triển khai một dịch vụ phân quyền.

### 11.2. mayDisclose chạy trước khoảng cách

Điều kiện của bài là cùng phòng được observer cho phép **và** id observer có trong audience của chậu. Đây là phép giao hai điều kiện, không phải phép hợp.

Phải lọc quyền trước khi:

- đưa vào tập xếp hạng;
- tạo bản ghi công khai;
- ghi vào payload;
- sử dụng một ngoại lệ “luôn quan tâm”.

Một đối tượng có thể ở rất gần mà không đủ quyền. Ngược lại, đủ quyền chỉ cho phép xét tiếp mức liên quan, không bắt buộc phải đồng bộ mọi đối tượng đó.

Tất cả audience và rooms trong chương trình đều được bộ kiểm thử tạo trong bộ nhớ. Không có kết nối đăng nhập, token thật hoặc quyền đọc hệ thống nào được cấp bởi ví dụ này.

### 11.3. ServerView.step giữ chỗ rồi mới nhận thêm

Mã phân biệt hai mảng:

- retained: khóa cũ còn được phép và còn trong R_out;
- newcomers: khóa mới được phép và trong R_in.

Những đối tượng không còn tồn tại trong ảnh chụp không vào được mảng nào, nên tự rời tập kết quả. Những đối tượng mất quyền cũng vậy. Sau đó máy chủ tính số chỗ trống và nhận thêm không quá B.

Thứ tự hòa sử dụng phép so sánh chuỗi trên miền id ASCII đã giới hạn, không phụ thuộc thứ tự đầu vào của mảng thế giới. Thứ tự này để lặp lại phép thử, không phải đánh giá đối tượng nào “quan trọng hơn” về thiết kế game.

Hai bước có tập ứng viên giống nhau nhưng trạng thái known khác nhau vẫn có thể cho kết quả khác nhau. Đó là hệ quả có chủ đích của hysteresis và giữ chỗ, không phải tính bất định.

### 11.4. publicRow là biên công bố

normalizeWorld không mang ghi chú hư cấu vào mô hình chuẩn hóa; publicRow tiếp tục chỉ dựng bảy trường công khai. Hai bước này làm biên dữ liệu dễ đọc và kiểm thử.

Cần giữ quy tắc này cả khi thêm baseline riêng, bản cập nhật định kỳ, thông báo sự kiện và công cụ chẩn đoán. Một tuyến phụ gửi toàn bộ đối tượng có thể phá vỡ chính sách của tuyến đồng bộ chính.

diagnostics trong kết quả step phục vụ kiểm thử tại máy chủ. Nó không nằm trong frame. Không gửi nguyên kết quả step cho máy khách một cách tiện tay. Ngay cả số lượng đang chờ, lý do bị loại hoặc danh sách id nội bộ cũng có thể mang ý nghĩa công bố mà thiết kế chưa cho phép.

Đo kích thước tải giả lập chỉ nên đo frame, ví dụ:

```javascript
const payloadBytes = Buffer.byteLength(JSON.stringify(result.frame), "utf8");
```

Trong đó result là kết quả một lần gọi step ở phía máy chủ. Dòng minh họa chỉ tính số byte trong bộ nhớ; nó không gửi dữ liệu đi đâu. Giá trị ấy chưa gồm phần đầu giao thức, mã hóa kênh truyền, phân mảnh hoặc lưu lượng truyền lại.

### 11.5. ClientView.apply thay tập một cách nguyên tử

Hàm apply có thứ tự:

1. Kiểm tra epoch và seq có miền giá trị hợp lệ.
2. Loại khung khác đời phiên.
3. Bỏ khung cũ hoặc trùng.
4. Kiểm tra toàn bộ members, số lượng và schema.
5. Tạo tập mới độc lập.
6. Tính enter/leave bằng hiệu hai tập.
7. Thay members và seq sau cùng.

Nếu hàng thứ ba của một khung mới bị lỗi, hai hàng đầu không được cài nửa chừng. Bộ kiểm thử cố tình đưa vào trường ngoài schema và khung vượt K để xác minh trạng thái không đổi sau lỗi.

ClientView không tự chứng minh khung đến từ máy chủ thật. Trong nguyên mẫu, nơi gọi apply là bộ kiểm thử được tin cậy. Khi tích hợp, xác định nguồn và phiên là trách nhiệm của lớp giao tiếp có thẩm quyền.

Việc sao chép hàng cũng có chủ đích. Sửa object của một frame sau khi apply không làm thay đổi ngầm trạng thái máy chủ hoặc bản sao đã cài. Trong ứng dụng lớn, có thể dùng cấu trúc bất biến hoặc quyền sở hữu dữ liệu khác, miễn hợp đồng tương đương.

### 11.6. Vì sao B = 1 nhưng máy khách có thể enter hai đối tượng?

Ở đầu bộ thử:

- Máy khách nhận f1, có aloe.
- Máy chủ tạo f2, nhận thêm basil.
- Máy chủ tạo f3, nhận thêm fern.
- Máy khách nhận thẳng f3, không nhận f2 trước đó.

Mỗi bước máy chủ chỉ nhận vào một khóa, đúng B = 1. Nhưng từ góc nhìn máy khách, chuyển từ f1 sang f3 tạo ra hai enter: basil và fern.

Vì vậy **B không phải trần số proxy mới máy khách tạo trong mỗi lần nhận khung**, nhất là khi bỏ qua khung trung gian. Với K hữu hạn, số enter trong một lần cài full view có thể lớn tới K.

Nếu tạo proxy tốn nhiều thời gian, cần một ngân sách xử lý ở máy khách riêng. Khi trì hoãn dựng hình, vẫn phải giữ phiên bản khung hiện tại và hủy việc dựng của khóa đã rời hoặc mất hiệu lực. Không dựng xong công việc của một khung cũ rồi tự đưa đối tượng trở lại cảnh.

## 12. Những ca mà bộ kiểm thử thực sự bao phủ

| Nhóm kiểm thử | Điều được khẳng định |
|---|---|
| Ngân sách vào | Mỗi bước máy chủ nhận không quá B khóa mới |
| Giới hạn tập | Tập kết quả không vượt K |
| Quyền giả lập | Mọi hàng đều đúng phòng và audience trong đầu vào hiện tại |
| Schema | Hàng chỉ có các trường công khai, không mang ghi chú nội bộ |
| Biên chính xác | d = R_in được vào, d = R_out được giữ, lớn hơn ngưỡng ra thì rời |
| Vành trễ | Đối tượng mới ở giữa hai bán kính không được tự vào |
| Thu hồi quyền | Khóa bị thu hồi biến mất khỏi khung tiếp theo hợp lệ |
| Đổi generation | Khóa cũ rời, khóa mới vào với baseline đầy đủ |
| Đổi epoch | Máy khách của phiên mới không nhận khung của phiên cũ |
| Khung đảo thứ tự | Sáu hoán vị của ba full frame đều kết thúc ở khung mới nhất |
| Lỗi dữ liệu | Lần gọi lỗi không cài một phần trạng thái |
| Sao chép | Sửa frame đã trả ra không sửa ngầm trạng thái đã lưu |
| Dữ liệu sinh có seed | 800 bước kiểm tra lại các bất biến trên đầu vào thay đổi |

Các phép thử 800 bước dùng seed cố định để dễ tái hiện. Chúng không duyệt hết mọi đầu vào có thể, không chứng minh định lý và không thay thế kiểm thử tích hợp.

Chưa kiểm thử trong bài:

- Mất gói và phân mảnh ở giao thức thật.
- Hàng đợi vận chuyển, tốc độ kết nối hoặc tắc nghẽn.
- Xác nhận baseline và delta dựa trên nền.
- Tạo, hủy hoặc pool GameObject/Node trong engine.
- Renderer, tài nguyên hình ảnh và thời gian dựng proxy.
- Đa luồng, đồng hồ giữa máy hoặc dịch vụ phân quyền.
- Hiệu năng cho hàng nghìn kết nối đồng thời.
- Kết quả render sơ đồ Mermaid.

Bộ thử thứ tự chỉ đưa object cho apply theo thứ tự khác nhau trong cùng tiến trình. Nó không tạo hoặc gửi lưu lượng thực.

## 13. Ước lượng lợi ích rồi đo bằng số liệu phù hợp

Đặt:

- C là số kết nối;
- N là số đối tượng toàn thế giới;
- K_avg là số đối tượng trung bình được chọn cho một kết nối;
- S là số byte trung bình cho một bản ghi trạng thái;
- f là số lần gửi một giây.

Một mô hình thô cho phát toàn bộ trạng thái:

```text
Traffic_all = C × N × S × f
```

Với lát cắt:

```text
Traffic_view ≈ C × K_avg × S × f
```

Ví dụ hoàn toàn giả định:

```text
C = 50 kết nối
N = 800 chậu
K_avg = 40 chậu mỗi kết nối
S = 240 byte mỗi bản ghi
f = 10 lần/giây

Phát toàn bộ: 50 × 800 × 240 × 10 = 96.000.000 byte/giây
Theo lát cắt: 50 × 40 × 240 × 10 = 4.800.000 byte/giây
Giảm phần bản ghi theo mô hình: 95%
```

Đây là MB thập phân khi đổi 1.000.000 byte thành 1 MB. Không đổi nhầm sang megabit hoặc MiB. Chưa tính phần đầu khung, thay đổi kích thước baseline, nén, độ lệch phân bố, tần suất riêng hoặc truyền lại.

Tập giới hạn không đảm bảo băng thông ổn định nếu nội dung mỗi hàng lớn hoặc các kết nối đồng loạt đổi vùng. Cũng không đảm bảo CPU thấp nếu bước tìm ứng viên vẫn duyệt toàn thế giới cho mọi kết nối.

### Các chỉ số nên quan sát tại máy chủ

| Chỉ số | Đơn vị hoặc cách tính | Câu hỏi giúp trả lời |
|---|---|---|
| Kích thước lát cắt | Số khóa mỗi kết nối | K thường bị chạm hay còn dư? |
| Ứng viên sau quyền và hình học | Số đối tượng mỗi bước | Tìm kiếm đang rộng tới đâu? |
| Số enter/leave | Số khóa mỗi giây | Có dao động biên hoặc đổi vùng dồn dập không? |
| Tuổi chờ | Số bước từ đủ điều kiện tới được vào | Giữ chỗ có làm ứng viên chờ lâu không? |
| Byte của frame | Byte thực sau tuần tự hóa | Số hàng có đại diện tốt cho lưu lượng không? |
| Thời gian tính lát cắt | Thời gian mỗi bước, phân vị | Đỉnh tải có nằm ở tìm kiếm hay sắp hạng? |
| Bản sao cục bộ | Số proxy và thời gian tạo/hủy | Tiết kiệm mạng có đổi thành giật hình không? |
| Khung cũ bị bỏ | Số khung theo epoch/seq | Hành vi bản sao có khớp chính sách phiên không? |

Tuổi chờ chưa được lưu trong mã mẫu. Muốn đo nó cần một cấu trúc có giới hạn và quy tắc xóa khi ứng viên không còn đủ điều kiện. Đừng khẳng định đã đo một chỉ số chỉ vì tên nó xuất hiện trong bảng.

### Phân biệt giảm tần suất và rời vùng

Một đối tượng được phép, còn liên quan nhưng thay đổi chậm có thể chỉ cần cập nhật ít hơn. Đây là quyết định tần suất, không nhất thiết là leave.

Với khung đầy đủ đang dùng, bỏ một hàng khỏi frame nghĩa là leave. Muốn gửi một số hàng với tần suất riêng mà vẫn giữ proxy, bạn cần chuyển hợp đồng sang “tập thành viên đầy đủ kèm dữ liệu có phiên bản” hoặc giao thức incremental rõ ràng.

Không nên để cùng một trường members lúc thì nghĩa là toàn bộ tập, lúc thì nghĩa là các hàng vừa thay đổi. Kiểu nhập nhằng này thường làm proxy biến mất hoặc đóng băng khó giải thích.

## 14. Từ nguyên mẫu sang engine: giữ nguyên hợp đồng, đọc đúng ngữ nghĩa

Các engine có cơ chế quản lý đối tượng và vòng đời khác nhau. Không thay tên ServerView bằng một component rồi mặc định mọi bảo đảm sẽ giữ nguyên.

Các nguồn chính thức về Unity, Godot, Unreal Engine, Mirror và Photon Fusion được tập hợp ở mục Tài liệu tham khảo cuối bài. Hãy đối chiếu cơ chế được chọn với đúng phiên bản dự án trước khi thay mô hình bộ nhớ bằng API engine.

Những nguồn này giúp đối chiếu khái niệm và hành vi engine. Các giới hạn K/B, phép chọn, schema chậu cây và bộ kiểm thử trong bài là thiết kế minh họa tự chứa, không trích từ một sample engine.

Trước khi tích hợp, hãy tự trả lời:

1. Cơ chế nào thực sự quyết định dữ liệu đi tới từng kết nối?
2. Mất interest có ngừng cập nhật, ẩn, hủy proxy hay kết hợp các việc đó?
3. Khi có interest trở lại, engine tự gửi nền nào?
4. API nào chỉ kiểm tra lúc spawn và API nào cần được gọi lại khi điều kiện đổi?
5. Dữ liệu RPC/sự kiện có tuân theo cùng phạm vi với thuộc tính không?
6. Mặc định không cấu hình có gửi rộng hơn mong muốn không?
7. Thay đổi quyền có được phản ánh trước khi tạo dữ liệu tiếp theo không?

Chỉ trả lời sau khi kiểm tra đúng phiên bản đang chạy. Bài không khẳng định đã tích hợp hoặc thử nghiệm bất kỳ engine nào.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả | Cách sửa cụ thể |
|---|---|---|
| Gửi cả thế giới rồi ẩn renderer | Dữ liệu đã được công bố dù không được vẽ | Lọc quyền và chiếu thuộc tính trước khi tuần tự hóa |
| Chỉ dùng khoảng cách | Đối tượng gần nhưng không đủ quyền vẫn được gửi | Áp điều kiện quyền độc lập, bắt buộc |
| Dùng phép hợp cho quyền phòng và audience | Chỉ đạt một điều kiện đã được xem | Định nghĩa rõ phép giao của các điều kiện |
| Dùng R_out cho đối tượng chưa từng vào | Vành trễ bị biến thành vùng vào lớn | Dựa vào membership bước trước |
| Dùng R_in cho mọi đối tượng | Không còn hysteresis | Tách khóa cũ và khóa mới |
| Để B trì hoãn thu hồi quyền | Khung mới còn chứa đối tượng không được phép | Loại không đủ quyền trước mọi lựa chọn ngân sách |
| Tự động đẩy người cũ để lấy người gần nhất | Churn và baseline dồn dập | Chọn chính sách thay thế có điều kiện, đo số lần thay |
| Cắt payload sau khi cập nhật known | Máy chủ và máy khách hiểu khác nhau về membership | Chốt tập trong ngân sách rồi mới công bố và commit |
| Dùng id mà không có generation | Trạng thái đời cũ nhập vào đối tượng mới | Dùng khóa định danh cả đời tồn tại |
| Để khung tự đổi epoch của máy khách | Khung cũ hoặc không đúng phiên đổi đời bản sao | Epoch được thiết lập bởi điều khiển phiên tin cậy |
| Coi full frame như delta khi nhận | Đối tượng thiếu cập nhật bị giữ hoặc xóa sai | Một hợp đồng duy nhất, được ghi rõ và kiểm thử |
| Tự tạo proxy từ update thiếu baseline | Bản sao thiếu trạng thái nền | Chờ hoặc yêu cầu phục hồi có giới hạn theo giao thức |
| Gửi diagnostics cùng frame | Lộ thêm id, số lượng hoặc lý do ngoài thiết kế | Tách dữ liệu nội bộ và payload, whitelist cả tuyến phụ |
| Giữ dữ liệu cũ khi quyền không thể kiểm tra | Ngưng công bố mới bị nhầm là đã thu hồi từ xa | Có chính sách lỗi/đóng phiên riêng, không hứa xóa lịch sử |
| Dùng Math.trunc cho tọa độ ô âm | Phân loại ô sai ở bên âm | Dùng Math.floor và có kiểm thử tọa độ âm |
| Cho rằng K/B chứng minh tốc độ mạng | Đánh giá thấp byte, CPU, tạo proxy và đỉnh tải | Đo các tài nguyên riêng, giữ giới hạn độc lập |

## Bài thực hành

Mỗi bài dưới đây có dữ kiện riêng. Không cộng dồn trạng thái giữa các bài. Hãy tự làm trước khi mở phần đối chiếu.

### Bài 1. Giữ chỗ, ngân sách vào và thu hồi quyền

Một observer ở (0,0), R_in = 10, R_out = 12, K = 2, B = 1. Tất cả có generation 1 và ban đầu tập rỗng.

Ở bước 1 và 2, thế giới gồm:

- aloe ở (7,0), được phép;
- basil ở (-7,0), được phép;
- fern ở (11,0), được phép;
- orchid ở (0,0), không được phép.

Ứng viên hòa khoảng cách được xếp theo khóa ASCII tăng dần.

Ở bước 3, aloe chuyển tới (11.5,0); thêm mint ở (0,0), được phép. Basil và fern không đổi. Ở bước 4, thu hồi quyền xem aloe; các dữ kiện khác giữ nguyên.

Hãy ghi lát cắt sau từng bước. Mint có được thay basil ở bước 3 không?

<details>
<summary>Đối chiếu bài 1</summary>

- Bước 1: aloe:1. Aloe và basil hòa khoảng cách, aloe được chọn trước; B chỉ cho một khóa mới.
- Bước 2: aloe:1, basil:1. Aloe giữ chỗ, basil nhận chỗ còn lại.
- Bước 3: aloe:1, basil:1. Aloe vẫn trong R_out, basil hợp lệ; không có chỗ cho mint. Chính sách không thay người cũ chỉ vì mint gần hơn.
- Bước 4: basil:1, mint:1. Aloe bị loại ngay vì quyền, mint được nhận vào chỗ trống trong B.

Fern chưa từng vào và ở khoảng cách 11, nên không được dùng R_out để vào. Orchid không tham gia tập đủ quyền dù gần nhất.

</details>

### Bài 2. Truy vết đường biên

Chỉ có một chậu, luôn tồn tại cùng khóa, K = 1, B = 1, R_in = 5, R_out = 7. Ban đầu không có trong tập.

Khoảng cách qua tám bước lần lượt là:

```text
7; 5; 6.9; 7; 7.01; 6.99; 5; 4
```

Bảy bước đầu có quyền xem; bước cuối quyền bị thu hồi. Hãy xác định có/không sau mỗi bước và các bước enter/leave.

<details>
<summary>Đối chiếu bài 2</summary>

| Bước | Kết quả | Sự kiện |
|---|---|---|
| 1 | Không | Chưa đạt ngưỡng vào |
| 2 | Có | Enter |
| 3 | Có | Giữ trong vành trễ |
| 4 | Có | Bằng ngưỡng ra vẫn được giữ |
| 5 | Không | Leave vì vượt ngưỡng ra |
| 6 | Không | Chưa đạt ngưỡng vào lại |
| 7 | Có | Enter với baseline đầy đủ |
| 8 | Không | Leave vì quyền, không vì khoảng cách |

Nếu chỉ ghi chuỗi có/không mà không dùng trạng thái trước, bạn sẽ không giải thích được sự khác nhau giữa bước 3 và bước 6.

</details>

### Bài 3. Tính đúng đơn vị lưu lượng

Mô hình ước lượng full-state có:

- C = 16 kết nối;
- N = 300 chậu;
- S = 180 byte cho mỗi bản ghi;
- f = 12 lần/giây;
- sau lọc, mỗi kết nối nhận trung bình 25 chậu.

Bỏ qua mọi phần đầu và chi phí khác. Tính byte/giây trước lọc, sau lọc, lượng giảm và phần trăm giảm. Các con số có chứng minh tốc độ chạy của chương trình trên máy của bạn không?

<details>
<summary>Đối chiếu bài 3</summary>

```text
Trước: 16 × 300 × 180 × 12 = 10.368.000 byte/giây
Sau:   16 ×  25 × 180 × 12 =    864.000 byte/giây
Giảm:                         9.504.000 byte/giây

Tỷ lệ giảm = 1 - 25/300
           = 11/12
           ≈ 91.67%
```

Phần bản ghi giảm theo hệ số 12 trong mô hình giả định này. Đây không phải đo đạc mạng, CPU hay engine; chưa có căn cứ kết luận số khung hình hoặc số kết nối mà máy thực hỗ trợ.

</details>

### Bài 4. Khung đến muộn và đời phiên

ClientView đang ở epoch 1, đã cài seq 8 với aloe:1. Sau đó nhận theo thứ tự:

1. epoch 1, seq 10, members rỗng;
2. epoch 1, seq 9, members chứa aloe:1;
3. epoch 1, seq 11, members chứa baseline aloe:2.

Tiếp theo chương trình kết thúc phiên cũ và tạo ClientView mới ở epoch 2 với tập rỗng. Một khung epoch 1, seq 999 đến trước khung epoch 2, seq 1 chứa basil:1.

Hãy ghi trạng thái sau mỗi lần nhận. Có được dùng seq 999 để đổi epoch không?

<details>
<summary>Đối chiếu bài 4</summary>

- Seq 10 của epoch 1 thay tập bằng rỗng: aloe:1 leave.
- Seq 9 bị bỏ vì cũ: không khôi phục aloe:1.
- Seq 11 được nhận: aloe:2 enter. Generation 2 là khóa khác, có baseline đầy đủ.
- ClientView epoch 2 từ chối khung epoch 1 dù seq là 999.
- Khung epoch 2, seq 1 được nhận: tập của phiên mới có basil:1.

Seq chỉ có nghĩa thứ tự trong cùng một epoch. Nó không cấp quyền đổi phiên hoặc thay thế xác định nguồn gửi.

</details>

### Bài 5. Truy vấn ô có tọa độ âm

Lưới cạnh ô h = 8. Observer ở (-1,3), cần tìm mọi đối tượng trong bán kính 12. Dùng hình vuông bao quanh hình tròn để tìm tập ô ứng viên.

Hãy tính khoảng chỉ số ô theo x, theo y và số ô cần kiểm tra theo cách này. Điểm (-13,-9) có thuộc hình tròn không? Điểm (-1,-1) nằm ở ô nào?

<details>
<summary>Đối chiếu bài 5</summary>

Hình vuông có:

```text
x từ -13 tới 11
y từ -9 tới 15

cellX từ floor(-13/8) = -2 tới floor(11/8) = 1
cellY từ floor(-9/8)  = -2 tới floor(15/8) = 1

Số ô theo cách bao vuông: 4 × 4 = 16
```

Với điểm (-13,-9), dx = -12 và dy = -12:

```text
d² = 144 + 144 = 288 > 12² = 144
```

Điểm đó thuộc tập ứng viên bao vuông nhưng không thuộc vùng tròn. Vẫn phải lọc khoảng cách chính xác.

Điểm (-1,-1) ở ô (-1,-1) vì floor(-1/8) = -1. Dùng cắt phần thập phân về 0 sẽ cho kết quả sai.

</details>

### Bài 6. Rà soát một thiết kế trước khi tích hợp

Một thiết kế giả lập đề xuất:

1. Baseline dùng toàn bộ đối tượng máy chủ, bao gồm ghi chú nội bộ hư cấu.
2. Máy khách bỏ các trường không dùng nên được coi là không có công bố thêm.
3. Quyền bị thu hồi chỉ được xử lý sau khi xong hàng đợi enter.
4. leave gọi xóa đối tượng khỏi thế giới máy chủ.
5. Update riêng lẻ không có baseline vẫn được phép tạo proxy với giá trị mặc định.
6. Thống kê nội bộ và frame được gộp vào cùng object gửi cho mọi người.

Hãy sửa từng điểm mà không xây công cụ đọc hoặc thăm dò bất kỳ dữ liệu thật nào.

<details>
<summary>Đối chiếu bài 6</summary>

1. Dựng một bản ghi mới bằng whitelist trường công khai, sau khi kiểm tra quyền.
2. Lọc trước khi tuần tự hóa. Máy khách bỏ qua không làm sự công bố đã xảy ra biến mất.
3. Quyền là điều kiện cứng cho mỗi khung mới, không chờ ngân sách vào. Cần tách chính sách quyền khỏi xếp lịch baseline.
4. Leave khỏi một lát cắt chỉ gỡ proxy của bên nhận đó. Sự tồn tại trong thế giới do quy tắc máy chủ riêng quyết định.
5. Với incremental, yêu cầu nền và định danh lần đăng ký phù hợp; thiếu nền thì bỏ hoặc phục hồi theo chính sách có giới hạn. Hoặc dùng hợp đồng full-frame tự chứa như bài.
6. Chỉ frame là payload cho bên nhận. Giữ chẩn đoán trong môi trường có thẩm quyền và kiểm soát quyền truy cập riêng.

Tất cả điều chỉnh trên là thiết kế phòng vệ cho mô hình bộ nhớ. Không cần dữ liệu ngoài hoặc lưu lượng thực để kiểm tra các bất biến.

</details>

## Câu hỏi tự kiểm tra

Trả lời ngắn trước khi xem đáp án:

1. Vì sao một chậu ở cách observer 0 đơn vị vẫn có thể không được gửi?
2. Một đối tượng mới ở d = 11 với R_in = 10 và R_out = 12 có được vào không?
3. K = 3 và B = 1 có đảm bảo một lần apply chỉ tạo nhiều nhất một proxy không?
4. Full frame seq 20 có thể cài trước seq 19 không? Delta phụ thuộc nền có chắc được như vậy không?
5. Tại sao id phải đi cùng generation?
6. Vì sao ClientView không tự lấy epoch mới từ một frame khác phiên?
7. Bộ lọc phòng đã có rồi thì có thể bỏ whitelist thuộc tính không?
8. Tại sao 800 bước với seed cố định không đủ kết luận hiệu năng mạng của sản phẩm?

<details>
<summary>Đáp án tự kiểm tra</summary>

1. Khoảng cách không cấp quyền. Đối tượng vẫn phải qua điều kiện công bố của kết nối.
2. Không, vì nó chưa là thành viên và chưa đạt ngưỡng vào. Đối tượng đã có từ trước ở d = 11 có thể được giữ nếu còn quyền.
3. Không. B giới hạn lần nhận vào mỗi bước máy chủ. Máy khách bỏ qua khung có thể thấy nhiều khóa mới cùng lúc, tối đa theo K trong mô hình này.
4. Có với full frame tự chứa và đúng epoch; seq 19 đến sau sẽ bị bỏ. Delta có thể cần nền hoặc cơ chế phục hồi nên không được suy luận tương tự.
5. Để phân biệt các đời tồn tại của cùng id và không trộn trạng thái cũ vào đối tượng mới.
6. Vì payload không có quyền thiết lập phiên. Epoch phải do luồng quản lý phiên tin cậy thiết lập.
7. Không. Quyền đối tượng và quyền thuộc tính là hai việc khác nhau; không phải mọi trường nội bộ của đối tượng được xem đều nên được công bố.
8. Chúng kiểm tra các bất biến logic trên đầu vào tái hiện được, không chạy đường truyền, engine hoặc tải kết nối thực.

</details>

## Checklist nghiệm thu

- [ ] Ghi rõ từng trường được công bố và phía quyết định quyền; tách quyền đọc khỏi quyền sửa, không cho camera/spectator tự mở rộng quyền.
- [ ] Xác nhận mọi đường tạo khung đều kiểm tra quyền trước xếp hạng/ngân sách; ca thu hồi quyền không chờ enter và không hứa xóa lịch sử bên nhận.
- [ ] Ghi cùng đơn vị cho R_in/R_out và kiểm thử đúng dấu bằng ở hai biên, tái nhập ở vành trễ cùng membership bước trước.
- [ ] Kiểm tra số thành viên không vượt K và số khóa mới mỗi bước không vượt B; nêu rõ giữ chỗ có thể làm ứng viên chờ vô hạn, không tự nhận là công bằng.
- [ ] Xác nhận enter đủ baseline, leave chỉ gỡ proxy của kết nối tương ứng, không xóa đối tượng thế giới; id/generation không bị dùng thay epoch/seq.
- [ ] Ghi duy nhất một nghĩa cho members là toàn bộ lát cắt; kiểm thử khung bỏ qua, đảo thứ tự, đổi generation và khác epoch mà không làm proxy cũ sống lại.
- [ ] Đối chiếu chính xác whitelist bảy trường, tách diagnostics khỏi frame và kiểm tra mọi tuyến phụ có cùng biên công bố.
- [ ] Từ chối đầu vào quá lớn hoặc sai miền giá trị; khung có hàng lỗi không cài một phần, lỗi kiểm tra quyền có chính sách dừng/đặt lại phiên rõ ràng khi tích hợp.
- [ ] Kiểm thử độc lập rằng sửa dữ liệu đã trả ra không đổi ngầm known hay members; đọc lại toàn bộ dữ liệu hợp lệ trước commit trạng thái.
- [ ] Đo riêng số đối tượng, baseline mới, byte tuần tự hóa và thời gian dựng proxy; kiểm tra đỉnh tải đổi vùng thay vì chỉ trung bình, so chỉ mục với bản duyệt thẳng nếu thêm chỉ mục.
- [ ] Đối chiếu visibility/interest đúng phiên bản engine, công bố giới hạn kiểm thử; không coi kiểm thử bộ nhớ là kiểm thử mạng, renderer hoặc tải kết nối thật.

## Kết luận

Một hệ thống vùng quan tâm tốt không chỉ hỏi “đối tượng nào ở gần?”. Nó phải quyết định **được phép công bố gì, cần công bố gì, trong hạn mức nào và với vòng đời bản sao ra sao**.

Với nhà kính ảo, mô hình nhỏ đã thể hiện đủ những điểm nền tảng: quyền là điều kiện cứng, hysteresis sử dụng membership trước, giới hạn K/B có phạm vi rõ, enter cần trạng thái đầy đủ và leave chỉ ảnh hưởng lát cắt. Khi tối ưu chỉ mục hoặc chuyển sang engine, giữ các bất biến đó làm bản tham chiếu trước khi thêm độ phức tạp.

## Tài liệu tham khảo

- [Unity Netcode for GameObjects 1.11.0: Object visibility](https://mp-docs.dl.it.unity3d.com/netcode/1.11.0/basics/object-visibility/) giới thiệu các thao tác visibility và quan hệ với bản sao mạng. Đây là tài liệu phiên bản cố định trên website cũ; khi tích hợp hãy dùng tài liệu package đúng phiên bản dự án.
- [Godot 4.5: MultiplayerSynchronizer](https://docs.godotengine.org/en/4.5/classes/class_multiplayersynchronizer.html) mô tả các phương thức điều khiển visibility và bộ lọc theo peer, cùng sự phối hợp với MultiplayerSpawner. Cần đọc điều kiện về node gốc và cơ chế sinh node của phiên bản đang dùng.
- [Unreal Engine: Actor Relevancy](https://dev.epicgames.com/documentation/en-us/unreal-engine/actor-relevancy-in-unreal-engine) là điểm bắt đầu để hiểu quyết định relevancy theo connection và các quy tắc Actor. Không áp trực tiếp bán kính hoặc chính sách giữ chỗ của bài thành mặc định engine.
- [Mirror: Interest Management](https://mirror-networking.gitbook.io/docs/manual/interest-management) trình bày lý do lọc thế giới cho từng người và các hệ thống hỗ trợ. Một giải pháp khoảng cách vẫn phải được đặt trong quy tắc công bố của trò chơi.
- [Photon Fusion 2: Interest Management and Area of Interest](https://doc.photonengine.com/fusion/v2/manual/advanced/interest-management) phân biệt các cơ chế interest và có callback vào/ra. Trạng thái đối tượng khi mất interest có ngữ nghĩa riêng; không mặc định luôn hủy proxy giống cách ClientView của bài thay tập.
