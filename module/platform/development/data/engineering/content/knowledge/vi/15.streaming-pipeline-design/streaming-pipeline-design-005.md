# Quản lý state store, TTL và kích thước trạng thái

Một pipeline streaming cần nhớ dữ liệu giữa các lần nhận sự kiện: tổng của cửa sổ đang mở, những Event ID đã thấy hoặc các bản ghi đang chờ join. Phần dữ liệu được giữ để tiếp tục phép tính đó là state.

State giúp xử lý tăng dần thay vì đọc lại toàn bộ lịch sử sau mỗi sự kiện. Đổi lại, nó cần một hợp đồng về nội dung, thời hạn giữ, tính nhất quán và khả năng phục hồi. Một TTL ngắn có thể giảm dung lượng nhưng làm mất cơ hội nhận diện bản sao hoặc ghép dữ liệu; một TTL dài có thể làm tăng chi phí lưu, checkpoint và khôi phục.

Bài học trình bày cách thiết kế state store, phân biệt các loại thời hạn, ước lượng dung lượng và xử lý tăng trưởng trạng thái. Các ví dụ là mô hình học tập; API TTL, timer, backend và checkpoint cụ thể phụ thuộc runtime đang sử dụng.

## 1. State store lưu điều gì?

State store là thành phần giữ dữ liệu cần cho các lần xử lý sau. Nó có thể nằm trong bộ nhớ, trên đĩa cục bộ, được quản lý bởi runtime hoặc dùng một dịch vụ lưu trữ bên ngoài theo một giao thức phù hợp.

| Nhu cầu | State điển hình | Nếu xóa quá sớm |
|---|---|---|
| Tổng hợp cửa sổ | Sum, count, tập distinct theo khóa–cửa sổ | Kết quả thiếu hoặc không sửa được dữ liệu muộn |
| Khử trùng | Event ID và thông tin nhận diện đã xử lý | Bản sao cũ có thể tạo tác động mới |
| Join hai luồng | Bản ghi đang chờ phía đối diện | Mất cặp ghép hợp lệ |
| Trạng thái hiện tại | Giá trị và revision có thẩm quyền theo thực thể | Có thể không tiếp tục được hoặc bị cập nhật cũ ghi đè |
| Bộ đệm thứ tự | Sự kiện tới sớm hơn bước còn thiếu | Mất bước cần áp dụng sau khi khoảng trống được bổ sung |
| Timer và metadata | Mốc phát, hạn dọn, phiên bản đầu ra | Vòng đời cửa sổ hoặc giao thức cập nhật bị sai |

### 1.1. State không luôn là cache có thể xóa tùy ý

Một cache chỉ tăng tốc cho dữ liệu có thể lấy lại từ nguồn có thẩm quyền theo hợp đồng. State của một phép tính có thể là nơi duy nhất đang giữ tổng hiện tại hoặc tập bản ghi chờ ghép.

Nếu xóa state rồi đọc tiếp ở offset hiện tại, pipeline có thể chạy mà không có phần lịch sử cần thiết. Việc tiến trình không crash không chứng minh kết quả còn đúng.

Có thể tái tạo state từ log, snapshot hoặc kho raw nếu dữ liệu và logic còn đủ, nhưng đó là một quy trình phục hồi. Không coi khả năng tái tạo là miễn phí hoặc luôn sẵn có.

### 1.2. Khóa state phải có phạm vi rõ

Một aggregate có thể dùng khóa `(tenant_id, merchant_id, window_start, window_end)`. State khử trùng có thể dùng `(source, event_id)`. Hai cấu trúc đó phục vụ mục tiêu khác nhau và có thể có thời hạn khác nhau.

Không dùng partition ID thay khóa nghiệp vụ. Một partition chứa nhiều khóa; khi đổi phân công, state cần đi cùng đúng phạm vi dữ liệu mà runtime quản lý.

Nếu cùng một thực thể có thể bị nhiều tiến trình cập nhật, cần quy tắc sở hữu, đồng bộ hoặc giao dịch phù hợp. Một kho key–value từ xa có độ bền không tự làm mọi chuỗi đọc–sửa–ghi của ứng dụng trở nên nguyên tử.

## 2. Viết hợp đồng vòng đời cho từng loại state

Trước khi chọn tham số TTL, hãy mô tả:

```text
State này phục vụ phép tính nào?
Khóa và nội dung tối thiểu là gì?
Khi nào tạo hoặc cập nhật?
Dựa vào thời gian/tiến độ nào để hết hiệu lực?
Khi hết hiệu lực, sự kiện tới sau được xử lý thế nào?
Có thể tái tạo từ đâu nếu mất state?
Tiến độ nguồn và đầu ra liên quan được bảo vệ ra sao?
```

Một job có thể cần nhiều hợp đồng khác nhau. Không nên đặt một TTL chung cho dedup, join và aggregate chỉ vì chúng cùng dùng một backend.

### 2.1. Hết hiệu lực, bị ẩn và bị xóa vật lý là các mốc khác nhau

Có thể phân biệt:

1. **Hết hiệu lực theo ngữ nghĩa:** ứng dụng không còn được dùng giá trị để ra quyết định như một state hợp lệ.
2. **Không trả lại qua API đọc:** backend/runtime thực thi chính sách hiển thị state đã hết hạn.
3. **Xóa logic:** mục được đánh dấu hoặc loại khỏi cấu trúc đang sống.
4. **Thu hồi vật lý:** file, page, snapshot và các bản sao không còn giữ dữ liệu theo cơ chế lưu trữ.

Một cơ chế lazy cleanup có thể chỉ kiểm tra TTL khi truy cập. Cơ chế nền có thể dọn theo đợt. Compaction hoặc checkpoint giữ lại có thể khiến dung lượng vật lý chưa giảm ngay.

Vì vậy, “TTL = 30 phút” chưa đủ để khẳng định dữ liệu biến mất khỏi mọi nơi sau đúng 30 phút. Cũng cần kiểm tra runtime có trả về state hết hạn trước khi dọn hay không và ứng dụng mong muốn hành vi nào.

### 2.2. Thời hạn state không tự là thời hạn raw hoặc backup

State cửa sổ có thể được dọn sau vài mốc tiến độ, trong khi kho raw giữ lâu hơn để đối soát. Checkpoint hoặc snapshot còn được giữ theo chính sách phục hồi riêng.

Nếu yêu cầu là xóa dữ liệu khỏi toàn bộ vòng đời, cần xem state sống, snapshot, bản sao, log và backup. TTL logic của một operator không tự bao phủ mọi bản sao đó.

## 3. TTL dựa trên miền thời gian nào?

### 3.1. TTL theo thời gian xử lý

Processing-time TTL thường dùng đồng hồ hoặc thời gian xử lý mà runtime định nghĩa. Nó có thể phù hợp cho phạm vi bảo vệ retry được tính từ lúc hệ thống nhận sự kiện.

Ví dụ, giữ Event ID 30 phút từ lần quan sát đầu. Việc sự kiện có event time từ hôm qua không tự làm nó hết hạn ngay nếu hợp đồng giữ bắt đầu từ lúc tiếp nhận hôm nay.

Tuy nhiên, nếu dùng loại TTL này để dọn một join đang chờ đầu vào bị backlog lâu, nó có thể xóa dữ liệu trước khi phía đối diện đến. Cần chứng minh khoảng chờ nghiệp vụ phù hợp, không chỉ thấy timer vẫn chạy khi nguồn dừng.

### 3.2. Dọn theo event time và watermark

Với cửa sổ event time, có thể dọn khi watermark đi qua hạn còn được phép cập nhật. Một chính sách minh họa:

```text
window = [S, E)
allowed_lateness = L
cleanup khi watermark >= E + L
```

Đây là quy tắc của mô hình, không phải API TTL dùng chung cho mọi engine. Timer và điều kiện biên phải được ánh xạ theo runtime.

Nếu watermark đứng yên, state có thể tiếp tục sống dù đồng hồ xử lý đã trôi lâu. Điều này có thể là hành vi đúng vì hệ thống chưa có tiến độ đủ để kết luận về dữ liệu cũ.

### 3.3. TTL từ lần tạo, từ lần ghi hay từ lần đọc

Ngay trong cùng miền thời gian, có nhiều cách tính:

| Chính sách | Mốc hết hạn | Hệ quả |
|---|---|---|
| Cố định từ lần tạo/nhận đầu | `first_seen + H` | Truy cập lại không kéo dài phạm vi giữ |
| Làm mới khi ghi | `last_write + H` | Một khóa cập nhật liên tục có thể sống rất lâu |
| Làm mới khi đọc và ghi | `last_access + H` | Việc đọc thường xuyên cũng có thể ngăn hết hạn |
| Hạn xác định từ nghiệp vụ | Ví dụ `window_end + L` theo tiến độ phù hợp | Không nhất thiết phụ thuộc lần đọc/ghi gần nhất |

Một thao tác cập nhật `last_seen` khi nhận bản sao cũng là một lần ghi. Nếu backend tự gia hạn TTL theo mọi lần ghi, chính sách thực có thể khác ý định “chỉ giữ 30 phút từ lần đầu”.

Các runtime có khả năng hỗ trợ khác nhau. Cần đọc đúng hợp đồng API khi hiện thực; không suy ra mốc hết hạn chỉ từ tên tham số TTL.

## 4. Hai ví dụ về hết hạn

### 4.1. Khử trùng với thời hạn cố định

Mọi thời điểm sau thuộc **2026-05-01 UTC**. Sự kiện e42 được quan sát lần đầu lúc 10:00:00. Danh tính `(source, event_id)` được giữ 30 phút tính theo thời gian xử lý từ lần quan sát đầu, không gia hạn khi đọc hoặc gặp bản sao.

```text
10:00:00  nhận e42 lần đầu -> hạn 10:30:00
10:10:00  gặp bản sao     -> vẫn hạn 10:30:00
10:29:00  đọc state       -> vẫn hạn 10:30:00
10:30:00  đạt hạn         -> không còn coi mục là hợp lệ theo chính sách
10:31:00  e42 được gửi lại
```

Tại 10:31, state này không còn đủ để chứng minh e42 đã được xử lý. Nếu sink không có bảo vệ khác, lần gửi lại có thể tạo tác động mới. Việc backend chưa thu hồi byte vật lý không cho phép ứng dụng tiếp tục dùng một mục đã hết hiệu lực trái hợp đồng.

Trong một tình huống độc lập dùng gia hạn khi đọc, lần đọc 10:29 có thể đẩy hạn tới 10:59. Đó là một chính sách khác, không phải cách thực thi tương đương của TTL cố định.

### 4.2. Cửa sổ không hết hạn chỉ vì đồng hồ chạy

Xét cửa sổ `[10:00, 10:05)`, giữ thêm 10 phút theo watermark. Hạn dọn là 10:15.

Nếu watermark đang ở 10:07 rồi dừng, đồng hồ xử lý tới 11:00 không tự làm điều kiện `watermark >= 10:15` đúng. State vẫn cần giữ theo chính sách event time đó.

Thêm một processing-time timeout để xóa sau một khoảng chờ có thể là quyết định nghiệp vụ khác, nhưng cần công bố ảnh hưởng tới dữ liệu tới sau. Không gọi nó là cùng chính sách chỉ vì đều có con số “10 phút”.

## 5. Chọn state backend theo yêu cầu

| Lựa chọn ở mức kiến trúc | Điểm cần xem |
|---|---|
| State chủ yếu trong bộ nhớ | Giới hạn RAM, cấu trúc đối tượng, snapshot và thời gian nạp lại |
| Backend cục bộ dựa trên đĩa | I/O, cache, compaction, dung lượng đĩa và checkpoint |
| State có log/changelog bền vững | Quan hệ giữa thay đổi state, vị trí nguồn và phục hồi |
| Kho state bên ngoài | Độ trễ mạng, giao dịch, cạnh tranh cập nhật, quyền sở hữu và tính sẵn sàng |

“Lưu trên đĩa” không có nghĩa không dùng RAM. Backend có thể cần cache, buffer ghi, index và page cache. “Lưu bên ngoài” cũng không có nghĩa mọi chi phí khôi phục biến mất; job có thể còn cần nạp metadata và xác nhận tiến độ.

Chọn backend cần xét kích thước state, tốc độ cập nhật, độ trễ, checkpoint, restore và mô hình nhất quán. Không chọn chỉ từ dung lượng tối đa ghi trong một mô tả sản phẩm.
## 6. Bộ dữ liệu thực hành để ước lượng dung lượng

Xét một pipeline có ba nhóm state: dedup, aggregate cửa sổ và bộ đệm join một–một. Dữ kiện sau hoàn toàn là giả định học tập, không phải benchmark hoặc khuyến nghị hệ số cho một backend cụ thể.

Quy ước đơn vị:

```text
1 MB = 1.000.000 byte
1 GB = 1.000.000.000 byte
```

Các số MB dưới đây dùng hệ thập phân. Không trộn với MiB/GiB khi so với số liệu công cụ.

### 6.1. State dedup

Giả định:

```text
Tốc độ danh tính sự kiện mới: 2.000 ID/giây
TTL cố định từ lần nhận đầu: 30 phút = 1.800 giây
Mỗi ID mới khác các ID còn sống trước đó
Bản sao không gia hạn TTL
Nguồn ổn định và đã đạt trạng thái cân bằng
Cleanup theo ngữ nghĩa không bị chậm trong mô hình đếm mục sống
```

Kích thước một mục sau serialization được giả định:

| Thành phần | Byte/mục |
|---|---:|
| Khóa | 32 |
| Giá trị | 48 |
| Metadata đã tính ở mức entry | 24 |
| **Tổng** | **104** |

Số mục còn hiệu lực xấp xỉ:

```text
N_dedup = 2.000 × 1.800 = 3.600.000 mục
```

Kích thước logic:

```text
S_dedup = 3.600.000 × 104
        = 374.400.000 byte
        = 374,4 MB
```

Tốc độ ở đây là ID mới, không phải mọi lần giao. Nếu retry làm số lần giao tăng nhưng không tạo ID mới và không gia hạn TTL, chi phí CPU có thể tăng trong khi số mục dedup sống không tăng theo cùng tỷ lệ.

### 6.2. State aggregate cửa sổ

Giả định 10.000 khóa nhóm hoạt động trong mọi cửa sổ, tumbling window năm phút và giữ thêm 10 phút sau cuối cửa sổ theo watermark. Để tính đơn giản, tiến độ event time bám sát dữ liệu, không có đầu vào giữ watermark, và dọn đúng hạn theo mô hình.

Tại một thời điểm ổn định, mỗi khóa cần giữ ba cửa sổ: cửa sổ hiện tại và hai cửa sổ trước vẫn trong hạn giữ. Số entry:

```text
N_aggregate = 10.000 × 3 = 30.000 mục khóa–cửa sổ
```

Giả định mỗi entry gồm key 40 byte, value 32 byte và metadata 24 byte, tổng 96 byte:

```text
S_aggregate = 30.000 × 96
            = 2.880.000 byte
            = 2,88 MB
```

Value 32 byte chỉ mô tả một aggregate có kích thước cố định trong bài. Nó không chứa một tập distinct không giới hạn hoặc toàn bộ lịch sử sự kiện.

Nếu watermark bị giữ hoặc event time đi trước tiến độ dọn nhiều hơn giả định, số cửa sổ sống có thể lớn hơn ba. Không dùng con số này như một giới hạn cứng cho mọi tải.

### 6.3. Bộ đệm join

Trong mô hình join một–một, bản ghi chờ tới khi ghép xong hoặc hết phạm vi chờ hợp lệ. Giả định ở trạng thái ổn định:

| Phía | Bản ghi mới/giây | Thời gian nằm trong buffer trung bình |
|---|---:|---:|
| Trái | 800 | 90 giây |
| Phải | 1.200 | 60 giây |

Ước lượng số bản ghi chờ bằng tốc độ vào nhân thời gian cư trú trung bình:

```text
N_left  = 800 × 90   = 72.000
N_right = 1.200 × 60 = 72.000
N_join  = 144.000 bản ghi
```

Giả định mỗi bản ghi buffer dùng 160 byte sau serialization, gồm key 40, nội dung cần giữ 96 và metadata 24:

```text
S_join = 144.000 × 160
       = 23.040.000 byte
       = 23,04 MB
```

Đây là ước lượng trung bình trong điều kiện ổn định, không phải mức đỉnh. Thời gian chờ khi một phía dừng hoặc watermark đứng có thể khác hẳn.

Một join cho phép một bản ghi ghép với nhiều bản ghi khác có thể phải giữ nó sau lần match đầu; không áp giả định giải phóng sau match của mô hình một–một sang mọi join.

### 6.4. Tổng logic và phần chi phí backend

| Nhóm state | Kích thước logic |
|---|---:|
| Dedup | 374,4 MB |
| Aggregate | 2,88 MB |
| Join | 23,04 MB |
| **Tổng** | **400,32 MB** |

Trong bài, giả sử dữ liệu làm việc ở backend cần hệ số 1,8 so với kích thước logic, để mô hình hóa phần chi phí lưu trữ/index/cấp phát bổ sung chưa nằm trong entry:

```text
S_backend_model = 400,32 × 1,8 = 720,576 MB
```

Sau đó, giả sử kế hoạch bài tập dành thêm 50% dự phòng cho phần dung lượng backend đang xét:

```text
Budget_model = 720,576 × 1,5 = 1.080,864 MB
```

Hai hệ số là dữ kiện của bài, không phải giá trị nên mặc định dùng cho mọi hệ thống. Cần đo backend và tải thật để thay chúng.

Con số này chưa phải RSS của process, tổng RAM của cluster hay dung lượng đĩa tối đa khi compaction/checkpoint. Nó chưa tự bao gồm execution buffer, cache độc lập, index timer ngoài mô hình, file tạm, dữ liệu mạng đang chờ hoặc các snapshot được giữ lại.

Không cộng mọi con số bộ nhớ và đĩa thành một “dung lượng state” duy nhất nếu chúng thuộc các tài nguyên khác nhau. Cần lập ngân sách RAM, đĩa cục bộ, lưu trữ bền vững và băng thông riêng.

## 7. Phân tích độ nhạy của kích thước state

### 7.1. Tăng TTL không chỉ thay một cấu hình nhỏ

Giữ các giả định dedup khác, tăng từ 30 lên 60 phút:

| TTL | Mục dedup sống | Kích thước logic dedup |
|---|---:|---:|
| 30 phút | 3.600.000 | 374,4 MB |
| 60 phút | 7.200.000 | 748,8 MB |

Phần dedup tăng gấp đôi. Nếu aggregate và join vẫn như cũ, tổng logic mới là:

```text
748,8 + 2,88 + 23,04 = 774,72 MB
```

Với hệ số backend giả định 1,8, phần làm việc tương ứng thành 1.394,496 MB trước dự phòng. Tăng một thời hạn có thể làm checkpoint và restore nặng hơn, không chỉ tăng một map trong bộ nhớ.

### 7.2. Tải bùng có thể làm mức đỉnh vượt mô hình ổn định

Xét tình huống độc lập: dedup đã ổn định ở 3,6 triệu mục, rồi tốc độ ID mới tăng từ 2.000 lên 4.000 mỗi giây trong 10 phút. TTL vẫn cố định 30 phút và không có gia hạn.

Trong 10 phút đầu của đợt tăng, dữ liệu cũ hết hạn theo tốc độ trước đó 2.000 mục/giây, còn mục mới vào 4.000 mỗi giây. Phần tăng ròng:

```text
(4.000 - 2.000) × 600 = 1.200.000 mục
```

Cuối đợt tăng, state dedup có khoảng 4,8 triệu mục còn hiệu lực, tương ứng `4.800.000 × 104 = 499,2 MB` logic theo mô hình.

Dùng duy nhất tốc độ trung bình dài hạn có thể bỏ qua mức đỉnh này. Cleanup vật lý chậm hoặc backend cần compaction còn có thể làm dung lượng lưu thực cao hơn số mục sống.

### 7.3. Một khóa có thể lớn dù số khóa không đổi

Nếu value là một danh sách sự kiện nối thêm, một tập distinct hoặc buffer join theo thực thể, kích thước từng value có thể tăng trong khi số key gần như không đổi.

Ví dụ, 10.000 khóa không đủ để ước lượng state nếu mỗi khóa giữ số phần tử chênh nhau hàng nghìn lần. Cần theo dõi phân phối kích thước value, số phần tử theo khóa và top khóa có chi phí cao.

Các khóa nóng còn ảnh hưởng I/O, serialization và thời gian snapshot. Thêm task không tự chia nhỏ một value phải thuộc cùng miền trạng thái nếu mô hình nghiệp vụ không cho phép.

### 7.4. Join không có ranh giới giữ rõ có thể tăng liên tục

Buffer join cần điều kiện xác định lúc một bản ghi không còn cơ hội match hợp lệ hoặc không còn cần giữ. Điều kiện có thể từ giới hạn event time, ràng buộc một–một đã hoàn tất hoặc một hợp đồng nghiệp vụ khác.

Nếu join không có giới hạn và dữ liệu đối diện có thể tới bất kỳ lúc nào, chỉ bật một TTL tùy ý không chứng minh được tính đúng. Nó đặt ra một giới hạn mới về dữ liệu được chấp nhận, cần được công bố.

Trong ví dụ độc lập, một bản ghi trái chỉ có thể ghép với event time phía phải trong một khoảng hữu hạn. Khả năng dọn nó cần dựa vào tiến độ phía phải cùng chính sách trễ, không chỉ watermark phía trái. API và công thức cleanup thực tế phải theo operator triển khai.

## 8. Timer, cache và chỉ mục là phần chi phí thật

Một entry có thể tạo thêm timer, index phục vụ tìm theo hạn, cấu trúc theo partition hoặc metadata checkpoint. Nếu mỗi key tạo một timer riêng, số timer có thể lớn cùng số key.

Không mặc định kích thước timer bằng kích thước timestamp được lưu. Cấu trúc runtime còn có chi phí điều phối và lưu trữ. Có thể cân nhắc gom hạn dọn hoặc cấu trúc lịch theo cơ chế được hỗ trợ, đồng thời giữ đúng điều kiện nghiệp vụ.

Backend dựa trên đĩa có thể dùng cache đọc, buffer ghi và file tạm cho compaction. Snapshot giữ lại có thể làm tổng byte bền vững cao hơn state hiện tại. Vì vậy, cần đo mức đỉnh I/O và đĩa trong cả lúc bình thường, checkpoint và restore.

Không giải quyết thiếu RAM bằng cách chỉ chuyển value ra đĩa rồi bỏ qua cache và execution memory. Cũng không coi đĩa còn trống là bằng chứng backend không bị giới hạn bởi tốc độ ghi hoặc đọc ngẫu nhiên.
## 9. Giữ tiến độ, state và đầu ra nhất quán

### 9.1. Checkpoint là một ranh giới phục hồi

Một điểm khôi phục cần phối hợp vị trí nguồn, state và trạng thái đầu ra theo cơ chế runtime. Offset mới cùng state cũ có thể bỏ qua tác động chưa có; offset cũ cùng state mới có thể tính lại tác động đã có.

Nếu đánh dấu Event ID đã thấy trước khi aggregate được bảo vệ rồi tiến trình chết, lần đọc lại có thể bị bỏ qua. Nếu aggregate đã tăng nhưng dấu dedup chưa được giữ, lần đọc lại có thể cộng thừa. TTL không tự giải quyết quan hệ này.

Tương tự, xóa state sau khi phát kết quả cần phối hợp với checkpoint và sink. Nếu khôi phục có thể phát lại bản kết quả, sink cần giao thức snapshot có phiên bản, delta có định danh hoặc một cơ chế phù hợp khác.

### 9.2. Restore cần đúng state, đúng nguồn và đúng phiên bản

Trước khi tiếp tục, cần xác nhận:

- Snapshot/checkpoint được chọn hoàn chỉnh và còn truy cập được.
- Dữ liệu nguồn cần đọc tiếp vẫn tồn tại hoặc có đường tái tạo phù hợp.
- Schema state, serializer và định nghĩa phép tính còn tương thích.
- Metadata TTL, timer và quyền sở hữu được khôi phục theo hợp đồng.
- Đầu ra đã ghi trước lỗi được đối soát hoặc xử lý lặp an toàn.

Không xóa state chỉ vì restore chậm rồi cho job đọc tiếp từ vị trí hiện tại. Nếu cần tái dựng từ đầu, phải xác định phạm vi nguồn đủ cho phép tính và giao thức thay thế kết quả.

### 9.3. TTL sau downtime cần được hiểu rõ

Với hợp đồng dedup cố định từ lần nhận đầu theo đồng hồ xử lý của ví dụ, một mục có hạn 10:30 không được coi là hợp lệ trở lại chỉ vì restore từ checkpoint lúc 11:00. Bài muốn thời gian đã trôi qua tiếp tục được tính theo chính sách đó.

Runtime có thể định nghĩa đồng hồ, metadata TTL và thời điểm kiểm tra khác nhau. Khi triển khai, cần kiểm chứng việc restore có thực hiện đúng hợp đồng mong muốn hay không, nhất là khi có thời gian dừng dài.

Với event-time cleanup, phải khôi phục state và tiến độ/timer theo mô hình của engine. Không thay toàn bộ hạn event time bằng “bây giờ cộng TTL” khi khởi động lại; việc đó đổi thời gian giữ và có thể kéo dài state ngoài ý định.

### 9.4. Dung lượng ảnh hưởng thời gian phục hồi

Một checkpoint lớn cần truyền, lưu và nạp nhiều dữ liệu hơn, tùy cơ chế snapshot và backend. Checkpoint tăng dần có thể giảm lượng ghi mỗi lần trong một số điều kiện, nhưng các snapshot giữ lại và cấu trúc file vẫn cần được đo.

Ví dụ tính toán độc lập: nếu một ảnh đầy đủ cần truyền đúng 720,576 MB và đường truyền bền vững dành cho nó là 120 MB/giây, riêng phần truyền lý tưởng đã cần khoảng sáu giây. Đây là phép chia byte cho tốc độ, không phải thời gian checkpoint thực tế.

Thời gian thật còn có barrier/điều phối, chuẩn bị snapshot, serialization, ghi metadata, commit, đọc lại và dựng state. Restore có thể bị giới hạn bởi I/O, CPU hoặc nhiều task cùng tranh băng thông.

Cần đặt mục tiêu phục hồi theo thời gian job sẵn sàng và bắt kịp dữ liệu, không chỉ thời điểm file checkpoint được đọc xong.

## 10. Thay TTL và cấu trúc state có kiểm soát

### 10.1. Tăng TTL không hồi sinh lịch sử đã mất

Nếu dedup đã dọn các ID cũ theo TTL 30 phút, đổi cấu hình sang 60 phút không tự lấy lại các ID nằm trong 30 phút lịch sử đã bị xóa.

Ngay sau thay đổi, phạm vi bảo vệ thực có thể chưa đủ 60 phút cho dữ liệu quá khứ. Có thể cần giai đoạn tích lũy lại, tái dựng từ nguồn hoặc một ràng buộc ở sink để bảo vệ khoảng chuyển tiếp.

Cũng cần biết TTL mới áp lên mọi entry hiện có hay chỉ các lần ghi mới. Một runtime có thể lưu expiry tường minh, runtime khác có thể suy từ timestamp và cấu hình. Không mặc định mọi engine thay đổi giống nhau.

### 10.2. Giảm TTL là thay đổi phạm vi dữ liệu được xử lý

Giảm thời hạn có thể làm bản sao không còn được nhận diện, join bỏ cơ hội match hoặc cửa sổ ngừng được sửa sớm hơn. Cần đánh giá kết quả nghiệp vụ, không chỉ số MB giảm.

Tại thời điểm áp dụng, một số mục có thể lập tức trở thành hết hiệu lực theo policy mới, nhưng byte vật lý vẫn được thu hồi dần. Nếu mục tiêu là giải phóng đĩa ngay trước nguy cơ đầy, giảm TTL không bảo đảm tạo đủ chỗ kịp thời.

Cần có đường xử lý các sự kiện ngoài phạm vi mới, bằng chứng đối soát và kế hoạch quay lại nếu thay đổi không đạt mục tiêu.

### 10.3. Đổi serializer, key hoặc namespace

Thay kiểu dữ liệu của key/value có thể ảnh hưởng khả năng đọc state cũ. Thay thứ tự hoặc encoding key cũng có thể khiến cùng thực thể trông như một khóa khác.

Đổi tên namespace của state mà không chuyển dữ liệu có thể tạo một kho rỗng, trong khi tiến độ nguồn vẫn tiếp tục ở hiện tại. Với dedup, điều đó làm mất phạm vi nhớ; với aggregate, có thể làm mất tổng chưa hoàn tất.

Một kế hoạch nâng cấp cần xác định tương thích, chuyển đổi state hoặc replay sạch, rồi phối hợp cách công bố đầu ra. Chỉ khởi động thành công chưa chứng minh ý nghĩa state còn giống trước.

### 10.4. Khi state chuyển chủ hoặc mở rộng task

State phân vùng thường cần được phân phối lại khi task thay đổi. Thời gian chuyển và nạp state có thể làm giảm throughput tạm thời, đồng thời tăng tải kho checkpoint.

Phải giữ quan hệ giữa khóa, vị trí nguồn, timer và quyền ghi. Task cũ không được tiếp tục cập nhật state/đầu ra ngoài quyền sau khi task mới đã nhận trách nhiệm.

Mở rộng số task có thể chia tải giữa nhiều khóa. Nó không tự chia nhỏ một khóa có value quá lớn hoặc một miền tuần tự bắt buộc. Cần phân tích phân bố state theo shard/task, không chỉ tổng toàn job.

## 11. Các cách giảm state và điều kiện áp dụng

| Cách tiếp cận | Có thể giúp ở đâu | Điều cần bảo vệ |
|---|---|---|
| Giữ sum/count thay toàn bộ sự kiện | Aggregate có thể cập nhật từ thống kê đủ | Không mất thông tin cần cho thu hồi hoặc phép tính mới |
| Loại trường không cần khỏi value | Join/buffer chỉ cần một tập trường | Giữ đủ dữ kiện cho phép tính và truy vết cần thiết |
| Giảm số cửa sổ chồng lấn | Metric cho phép độ phân giải khác | Phải đổi hợp đồng kết quả có chủ đích |
| Dọn theo giới hạn event time đúng | Cửa sổ/join hữu hạn | Không dọn trước tiến độ phía liên quan |
| Cấu trúc distinct xấp xỉ | Chấp nhận sai số theo yêu cầu | Khả năng merge/xóa, sai số và giải thích metric |
| Lưu lịch sử vào kho chuẩn, state chỉ giữ phần đang hoạt động | Có nguồn tái tạo và đường xử lý lịch sử | Độ trễ lookup, nhất quán và khả năng phục hồi |
| Encoding/value hiệu quả hơn | Payload/state có chi phí serialization cao | Tương thích schema, CPU và khả năng đọc cũ |

Không áp dụng mọi tối ưu cùng lúc mà thiếu bằng chứng. Một cấu trúc compact hơn có thể tăng CPU; một lookup bên ngoài có thể giảm state cục bộ nhưng tăng độ trễ và phụ thuộc mạng.

Một TTL ngắn hơn chỉ là một trong các lựa chọn và có thể là lựa chọn làm đổi ngữ nghĩa nhiều nhất. Nếu nguyên nhân state tăng là watermark bị đứng, trước hết cần giải thích vì sao tiến độ không đi tiếp.

### 11.1. Khử trùng và danh tính dài hạn

State dedup hữu hạn thường bảo vệ một khoảng retry trực tuyến. Nếu nghiệp vụ cần chống tác động lặp khi replay nhiều tháng sau, có thể cần một bảng sự kiện chuẩn có khóa duy nhất, sổ thao tác ở sink hoặc một quy trình tính lại có danh tính nhất quán.

Không cố giữ vô hạn mọi Event ID trong operator nếu có một kiến trúc khác đáp ứng tốt hơn, nhưng cũng không tuyên bố TTL 30 phút bảo vệ mọi lịch sử. Cần nêu phạm vi và lớp bổ sung.

### 11.2. State ứng dụng và lưu trữ phân tích

Kho dữ liệu/lakehouse có thể giữ raw và dữ liệu chuẩn lâu hơn state trực tuyến. Một pipeline theo lô có thể dùng chúng để đối soát, dựng lại state hoặc tạo kết quả sửa.

Các mô hình SQL, Spark hoặc dbt phía sau cần thống nhất Event ID, event time và định nghĩa metric. Dọn state trực tuyến không nên làm mất khả năng truy vết sự kiện đã tạo kết quả trong kho phân tích.

Lưu trữ lâu dài cũng cần thời hạn, quyền truy cập và mã hóa phù hợp. Checkpoint có thể chứa dữ liệu nhạy cảm từ nhiều nguồn, không chỉ các con số tổng.

## 12. Quan sát để biết state tăng vì đâu

| Nhóm chỉ số | Ví dụ | Câu hỏi |
|---|---|---|
| Mục sống | Số key, số key–window, số hàng join | Cardinality đang tăng ở cấu trúc nào? |
| Hết hạn và cleanup | Mục hết hiệu lực, tốc độ dọn, backlog cleanup | Policy đã đạt hạn nhưng backend chưa thu hồi? |
| Kích thước | Byte logic, byte backend, phân phối value | Tăng số mục hay tăng kích thước từng mục? |
| Tiến độ thời gian | Watermark theo đầu vào, số cửa sổ chưa dọn | Có đầu vào giữ event-time state không? |
| I/O và tài nguyên | Cache, buffer ghi, compaction, đĩa tạm | Nút thắt là dung lượng, RAM hay tốc độ I/O? |
| Checkpoint/restore | Byte mới, byte giữ lại, thời gian, lỗi | State có còn phục hồi trong mục tiêu không? |
| Kết quả nghiệp vụ | Bản sao lọt, late event, join thiếu, chênh lệch đối soát | Giới hạn state có làm sai dữ liệu không? |

Nếu số entry đã giảm nhưng byte vật lý chưa giảm, cần xem compaction, snapshot còn giữ và cơ chế tính metric. Nếu số entry không giảm, cần xem TTL có thực sự áp dụng, có bị làm mới hay watermark chưa đủ điều kiện.

Nếu tổng số key ổn định mà state tăng, xem độ dài value, các tập distinct, danh sách và buffer theo khóa. Nếu chỉ một task tăng, xem phân bố shard và khóa nóng.

Không ghi mọi key/payload vào metric hoặc log chỉ để tìm state lớn. Có thể dùng top khóa, mẫu có kiểm soát, thống kê phân vị và tham chiếu truy vết phù hợp.

## 13. Runbook khi state vượt dự kiến

1. **Xác định loại tăng.** Tách RAM, byte backend đang sống, đĩa vật lý, snapshot và file tạm; kiểm tra đơn vị đo.
2. **Đối chiếu giả định tải.** Xem tốc độ ID mới, cardinality nhóm, thời gian chờ join và kích thước value so với mô hình.
3. **Kiểm tra vòng đời.** Xác nhận miền thời gian, quy tắc gia hạn, điều kiện cleanup và đầu vào đang giữ watermark.
4. **Giữ khả năng phục hồi.** Xem checkpoint còn thành công, nguồn còn dữ liệu và đích có xử lý đọc lại an toàn không.
5. **Chọn biện pháp theo nguyên nhân.** Sửa tiến độ, giảm value, điều tiết tải, thay phân bố hoặc thay hợp đồng thời hạn sau khi đánh giá dữ liệu.
6. **Theo dõi sau thay đổi.** Kiểm tra cả state lẫn kết quả nghiệp vụ; dung lượng giảm chưa chứng minh thiết kế đúng.
7. **Lưu bằng chứng.** Ghi cấu hình/phiên bản, mức tải, snapshot và các chênh lệch cần đối soát.

Nếu backend không hoạt động, không mặc định thay bằng map rỗng rồi tiếp tục commit nguồn. Có thể cần điều tiết/dừng phạm vi nhận, giữ dữ liệu chưa được bảo vệ và khôi phục theo giao thức của runtime.

Nếu đĩa gần đầy, việc xóa tùy ý file backend/checkpoint có thể phá khả năng phục hồi. Cần dùng quy trình dọn, mở rộng hoặc chuyển đổi được hỗ trợ, có xác định rõ state và snapshot nào còn cần.
## 14. Một hợp đồng TTL có thể kiểm chứng

Có thể mô tả ý định của state dedup trong bài như sau:

```yaml
state_name: seen_events
identity: [source, event_id]
time_domain: processing
expiry_basis: first_observed_at
horizon_seconds: 1800
refresh_on_read: false
refresh_on_duplicate: false
expired_value_is_valid: false
historical_duplicate_protection: destination_event_identity
```

Đây là tài liệu ý định, không phải cấu hình của một thư viện cụ thể. Khi triển khai, cần ánh xạ sang API thực và kiểm chứng nó giữ đúng các điều kiện, gồm hành vi sau restore.

Các tình huống có giá trị để diễn tập trong môi trường phát triển:

- Bản sao xuất hiện trước, đúng và sau hạn để xác nhận quy tắc biên.
- Đọc hoặc cập nhật metadata để xem có vô tình gia hạn TTL không.
- Watermark đứng trong khi đồng hồ xử lý tiến để phân biệt hai miền thời gian.
- Khôi phục sau downtime dài hơn TTL và kiểm tra state hết hạn không bị dùng sai.
- Một phía join chậm, hoặc value distinct tăng dù số key ổn định.
- Lỗi giữa cập nhật dedup, aggregate, đầu ra và checkpoint để kiểm tra mất/lặp tác động.

Bằng chứng cần gắn với kết quả nghiệp vụ, số entry và tiến độ, không chỉ xác nhận một lệnh xóa đã được gọi. Một state nhỏ hơn nhưng bỏ mất sự kiện hợp lệ không đạt mục tiêu của thiết kế.

## 15. Bài tập tự thực hành

Dùng các giả định ở mục 6. Mỗi thay đổi là một tình huống độc lập, không cộng dồn chúng.

### Bài 1: Tính state dedup

Với 2.000 ID mới/giây, TTL 30 phút và entry 104 byte, tính số entry sống và MB logic. Nếu số lần giao tăng do bản sao nhưng số ID mới không đổi, có thể nhân đôi ước lượng state chỉ từ lưu lượng giao không?

### Bài 2: Aggregate và join

Tính số entry aggregate của 10.000 khóa giữ ba cửa sổ, rồi tính dung lượng khi mỗi entry 96 byte. Tính tổng bản ghi join theo hai tốc độ/thời gian cư trú đã cho và dung lượng ở 160 byte/bản ghi.

### Bài 3: Tổng ngân sách mô hình

Tính tổng byte logic của ba nhóm, áp hệ số backend 1,8 và phần dự phòng 50% của bài. Vì sao kết quả cuối chưa thể được dùng trực tiếp làm RAM cần cấp cho process?

### Bài 4: Tăng TTL

Nếu dedup tăng từ 30 lên 60 phút, tính số entry và dung lượng logic dedup. Việc đổi tham số có tự khôi phục được Event ID đã bị dọn trước khi thay đổi không?

### Bài 5: Quy tắc gia hạn

e42 lần đầu lúc 10:00, TTL cố định 30 phút. Bản sao lúc 10:10 và lần đọc lúc 10:29 có làm thay hạn không? Trong tình huống độc lập dùng gia hạn khi đọc, lần đọc 10:29 có thể dẫn tới hạn nào?

### Bài 6: Event-time cleanup

Cửa sổ kết thúc 10:05, giữ thêm 10 phút theo watermark. Watermark dừng ở 10:07, đồng hồ xử lý tới 11:00. Theo chính sách đang xét, state đã đủ điều kiện dọn chưa? Nếu muốn thêm một timeout theo đồng hồ xử lý, cần giải thích điều gì?

### Bài 7: Đỉnh tải

Dedup đang ổn định ở 3,6 triệu entry. ID mới tăng từ 2.000 lên 4.000/giây trong 10 phút, TTL vẫn 30 phút. Theo các giả định của bài, cuối đợt tăng có bao nhiêu entry và bao nhiêu MB logic?

### Bài 8: State ít key nhưng nhiều byte

Số key gần như không đổi nhưng dung lượng tăng. Hãy nêu ba khả năng cần kiểm tra trước khi giảm TTL toàn job.

### Bài 9: Restore và state rỗng

Backend tạm thời không truy cập được. Một người đề xuất dùng map rỗng rồi tiếp tục đọc ở offset hiện tại. Vì sao cách này có thể làm sai dedup, aggregate hoặc join? Cần xác định ranh giới phục hồi nào?

## 16. Tự đối chiếu

**Bài 1.** Có `2.000 × 1.800 = 3.600.000` entry, dùng `3.600.000 × 104 = 374,4 MB` logic. Không nhân đôi state từ số lần giao nếu bản sao không tạo ID mới và không gia hạn; CPU/I/O vẫn có thể tăng nên cần đo riêng.

**Bài 2.** Aggregate có 30.000 entry và 2,88 MB. Join có 72.000 bản ghi phía trái cộng 72.000 phía phải, tổng 144.000 và 23,04 MB. Các số join là trung bình theo thời gian cư trú giả định, không phải giới hạn đỉnh.

**Bài 3.** Tổng logic là 400,32 MB; backend mô hình là 720,576 MB; ngân sách sau dự phòng là 1.080,864 MB. Chúng mô tả phần dữ liệu/backend theo giả định, chưa tách cache, execution memory, file tạm và snapshot; backend dùng đĩa cũng không đồng nhất với RSS.

**Bài 4.** Có 7.200.000 entry và 748,8 MB logic dedup. Không tự lấy lại được ID đã xóa; cần tích lũy hoặc tái dựng và có bảo vệ khoảng chuyển tiếp phù hợp. Cách TTL mới áp lên entry hiện có còn phải theo runtime.

**Bài 5.** Với TTL cố định, hạn vẫn 10:30. Trong chính sách gia hạn khi đọc, lần đọc 10:29 có thể dời hạn tới 10:59. Hai cách có tác động dung lượng và phạm vi bảo vệ khác nhau.

**Bài 6.** Chưa đủ điều kiện vì watermark chưa đạt 10:15. Timeout theo đồng hồ xử lý là một chính sách bổ sung có thể làm mất cơ hội nhận dữ liệu cũ; cần định nghĩa đường xử lý tới sau và ảnh hưởng kết quả, không gọi nó là cùng cơ chế event time.

**Bài 7.** Tăng ròng `2.000 × 600 = 1.200.000` entry, đạt khoảng 4,8 triệu và 499,2 MB logic. Kết quả giả định dữ liệu cũ hết hạn theo tốc độ trước đợt tăng và cleanup ngữ nghĩa không bị chậm.

**Bài 8.** Có thể value dạng danh sách/distinct/buffer lớn hơn, các mục hết hiệu lực chưa thu hồi vật lý, hoặc snapshot/compaction/file tạm chiếm thêm dung lượng. Cũng cần xác nhận đang xem đúng loại metric và đơn vị. Giảm TTL toàn job chưa chắc xử lý đúng nguyên nhân.

**Bài 9.** Map rỗng mất danh tính đã thấy, tổng đang có hoặc bản ghi chờ phía đối diện, trong khi offset hiện tại có thể đã đi qua dữ liệu cần tái tạo. Cần khôi phục một điểm nhất quán giữa tiến độ nguồn, state và đầu ra, hoặc replay từ phạm vi đủ với giao thức công bố được kiểm soát.

## 17. Giữ state hữu hạn mà vẫn đúng dữ liệu

State cần được giữ tới khi phép tính không còn cần nó theo hợp đồng, hoặc tới một giới hạn nghiệp vụ đã được công bố cùng cách xử lý phần nằm ngoài. TTL là một phần của hợp đồng đó, không chỉ là nút giảm bộ nhớ.

Mô hình trong bài cho thấy dedup có thể chiếm phần lớn dung lượng dù mỗi entry nhỏ; join phụ thuộc thời gian chờ; aggregate phụ thuộc khóa và cửa sổ còn sống. Backend, timer và snapshot tạo thêm chi phí phải đo trên từng tài nguyên.

Khi thời hạn, miền thời gian, cách gia hạn và ranh giới phục hồi được ghi rõ, kỹ sư có thể giải thích vì sao state còn tồn tại, khi nào được dọn và tác động của việc thay đổi. Điều đó giúp tối ưu chi phí mà vẫn giữ khả năng đối soát và khôi phục pipeline dữ liệu.