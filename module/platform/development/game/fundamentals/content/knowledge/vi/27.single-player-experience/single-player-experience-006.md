# Thiết kế lựa chọn, hậu quả và khả năng chơi lại

> **Trọng tâm bài học:** Thiết kế lựa chọn từ điều kiện, chi phí và thời điểm cam kết để hệ quả trong lượt, album và lần chơi lại luôn khớp điều người chơi được biết. **Nguyên tắc cốt lõi:** Preview không làm thay đổi gameplay; chỉ quyết định được controller chấp nhận mới công bố hệ quả, còn chơi lại, nạp snapshot và tạo hồ sơ mới phải thực hiện đúng phạm vi đặt lại đã thông báo.

## Mục tiêu học tập

- Viết hợp đồng cho một lựa chọn: điều kiện xuất hiện, chi phí, thời điểm cam kết, tác động tức thời, tác động về sau và phạm vi hoàn tác.
- Phân biệt nhánh kể chuyện, biến thể cách giải, lựa chọn biểu đạt và lựa chọn quản lý tài nguyên.
- Dùng biến trạng thái hoặc kiểu liệt kê để biểu diễn các phương án loại trừ nhau, thay vì nhiều cờ có thể đồng thời đúng.
- Thiết kế màn xem trước và xác nhận không trừ tài nguyên trước khi quyết định được chấp nhận.
- Nêu chính xác khác biệt giữa chơi tiếp, chơi lại một lượt, nạp snapshot cũ và đặt lại hồ sơ.
- Kiểm tra các đoạn kết, trạng thái mắc kẹt và thông báo lỗi bằng một đồ thị hữu hạn, đồng thời chỉ ra giới hạn của phép kiểm tra.

Một khu vườn có hai loại luống, hai cách tưới và hai cách sử dụng vụ thu hoạch. Chừng ấy đã đủ đặt ra câu hỏi thiết kế khó: người chơi biết mình đang đánh đổi điều gì, trò chơi có nhớ quyết định đó không, và khi chơi lại thì cái gì thực sự được đặt lại?

Bài này thuộc **Trải nghiệm chơi đơn** trong phát triển trò chơi nền tảng. Ta nối luật chơi, trạng thái, giao diện, lưu/tải và kiểm thử bằng một nguyên mẫu nhà kính không có bạo lực. Đích đến không phải tạo càng nhiều nút lựa chọn càng tốt, mà là xây dựng các quyết định người chơi hiểu được, có hệ quả nhất quán và có thể khám phá lại mà không bị trò chơi âm thầm đổi luật.

## 1. Bối cảnh, kiến thức đầu vào và phạm vi

Cần biết hàm, đối tượng, mảng, điều kiện và vòng lặp. Phần chạy được dùng JavaScript thuần, thực thi trong Node.js; không cần cài thư viện hay engine. Nếu chưa quen duyệt đồ thị, hãy hiểu một đỉnh là một trạng thái đầy đủ và một cạnh là một hành động được luật hiện tại chấp nhận.

**Phạm vi chứng cứ:** các con số trong bài là dữ kiện tự đặt của nguyên mẫu. Chạy mã chứng minh một số tính chất logic của mô hình, không chứng minh người chơi thấy quyết định hấp dẫn, chữ dễ đọc, phần thưởng đáng giá hay giao diện có khả năng tiếp cận.

## 2. Một quyết định có ý nghĩa không nhất thiết mở một màn chơi mới

### 2.1. Tách thao tác, lựa chọn và hệ quả

Bấm nút là thao tác đầu vào. Lựa chọn là việc chọn giữa những khả năng mà người chơi nhận thức được. Hệ quả là khác biệt do quyết định đã được luật chấp nhận gây ra.

Ba thứ có thể lệch nhau:

- Người chơi bấm “Tặng”, nhưng một sự kiện cũ khiến hệ thống không chấp nhận. Đây chưa phải quyết định đã cam kết.
- Trò chơi vẽ hai nút khác nhau nhưng cả hai chỉ đóng hộp thoại và không có hồi đáp. Người chơi có thể cảm thấy mình không được lắng nghe.
- Hai phương án quay về cùng căn phòng nhưng làm thay đổi công cụ, số phiếu, người nhận quà hoặc lời nhắc về sau. Không gian hội tụ không có nghĩa hệ quả bằng nhau.

Điều cần hỏi là: **sau khi chọn, điều gì khác đi, trong bao lâu và người chơi nhận ra khác biệt bằng cách nào?**

Một lựa chọn thể hiện thái độ, như lời chào thân thiện hay ngắn gọn, có thể chỉ đổi lời đáp. Nó vẫn hữu ích nếu trò chơi hứa đúng phạm vi đó. Không nên ghi “quyết định tương lai của cả khu vườn” khi mã chỉ đổi một câu thoại.

### 2.2. Bốn lớp hệ quả thường dùng

| Lớp | Ví dụ nhà kính | Cách thể hiện | Rủi ro nếu thiết kế không rõ |
|---|---|---|---|
| Tức thời | Mua bồn hứng mưa hết 2 phiếu | Hiện chi phí trước, cập nhật số dư sau xác nhận | Bấm xem thử đã mất phiếu |
| Cách chơi | Bồn mưa cần 1 thao tác chăm, tưới tay cần 2 | Số công còn lại và hoạt ảnh khác | Chỉ đổi hình, không đổi cách chơi như đã hứa |
| Mở khóa/loại trừ | Chọn hoa thì lượt này không trồng rau thơm | Ghi “loại luống cố định trong lượt” | Hai lựa chọn loại trừ cùng bật |
| Hồi đáp kết thúc | Tặng hoặc lưu mẫu tạo đoạn kết khác | Màn tổng kết nhắc đúng người nhận và loại luống | Tổng kết không khớp việc đã làm |

Không cần một lựa chọn phải tác động cả bốn lớp. Chỉ cần khớp chủ đích và không giả vờ có những hậu quả chưa được xây dựng.

### 2.3. Một phép thử phản thực đơn giản

Giữ các điều kiện khác như nhau, thay quyết định A bằng B rồi so sánh:

1. Những biến nào thay đổi?
2. Những hành động tiếp theo nào khác?
3. Phần phản hồi nào khác?
4. Những khác biệt đó có nằm trong điều người chơi được báo trước không?

Nếu không có khác biệt nào và cũng không có giá trị biểu đạt, hãy xem lại lý do tồn tại của lựa chọn. Nếu có khác biệt mà người chơi không có cách nhận ra, vấn đề có thể nằm ở phản hồi, không phải ở số lượng nhánh.

Đây là bài kiểm tra thiết kế, không phải công thức chấm điểm “mức ý nghĩa” tự động.

## 3. Viết hợp đồng trước khi vẽ cây phân nhánh

### 3.1. Mẫu hợp đồng tối thiểu

Với mỗi quyết định quan trọng, ghi đủ:

| Thành phần | Câu hỏi cần trả lời |
|---|---|
| Định danh | Mã ổn định nào dùng trong dữ liệu, log và bản dịch? |
| Điều kiện | Khi nào lựa chọn tồn tại, khi nào bị khóa và lý do hiển thị là gì? |
| Thông tin | Chi phí nào biết chắc, rủi ro nào chưa biết, dự báo nào chỉ là ước lượng? |
| Cam kết | Sự kiện nào khiến hệ thống chấp nhận quyết định? |
| Tác động | Những trường nào thay đổi cùng lúc? |
| Phản hồi | Người chơi thấy, nghe hoặc đọc lại kết quả ở đâu? |
| Hoàn tác | Được đổi trước xác nhận, trong lượt, qua nạp bản cũ hay chỉ ở lượt mới? |
| Tương thích | Khi đổi nội dung hoặc phiên bản luật, dữ liệu cũ được xử lý thế nào? |
| Kiểm thử | Một ca đúng, một ca biên và một ca đầu vào cũ/sai là gì? |

“Không hoàn tác trong lượt” không có nghĩa được xóa snapshot cũ của người chơi. Đó là hai chính sách khác nhau, cần ghi riêng.

### 3.2. Ba mức công khai thông tin

**Thông tin chính xác phải biết trước:** số phiếu bị trừ, vật phẩm bị dùng hết, việc khóa một phương án loại trừ, điều kiện quay lại.

**Dự báo có thể nêu dưới dạng khoảng hoặc xu hướng:** “cần ít thao tác hơn”, “nhân vật này có thể nhắc lại món quà”. Nếu là số ước lượng, không trình bày như bảo đảm.

**Nội dung được giữ bất ngờ:** câu thoại cuối hoặc hình minh họa mở khóa, khi việc giữ kín không làm sai lời hứa về chi phí và phạm vi quyết định.

Ví dụ, có thể giấu nguyên văn đoạn kết nhưng vẫn nói rõ “tặng toàn bộ lô, không giữ mẫu ở lượt này”. Không cần tiết lộ hết cốt truyện để quyết định có thể hiểu được.

### 3.3. Quyết định tạm và quyết định đã chấp nhận

Một trình tự dễ kiểm soát:

1. UI hỏi danh sách phương án từ trạng thái hiện tại.
2. Người chơi yêu cầu xem trước một phương án.
3. Controller tính lại chi phí và gửi mô tả cùng token của đề xuất.
4. Người chơi có thể hủy hoặc yêu cầu xem phương án khác.
5. Khi xác nhận, controller kiểm tra đề xuất còn thuộc đúng phiên UI và revision hiện tại.
6. Controller tạo trạng thái kế tiếp hợp lệ.
7. Trạng thái mới được công bố; UI đọc lại số dư và hậu quả từ đó.

Không cho UI tự trừ phiếu rồi chờ controller xác nhận. Nếu bị từ chối, trò chơi phải hoàn tác một trạng thái chưa bao giờ nên được công bố.

Token ở đây là cơ chế tránh callback cũ trong ứng dụng cục bộ. Nó không phải xác thực tài khoản, chữ ký hay biện pháp chống chỉnh sửa bộ nhớ.

## 4. Sản phẩm mẫu: Một mùa trong Nhà kính nhỏ

**Sản phẩm đầu-cuối cần bàn giao:** một controller tự chứa ở mục 7, snapshot đúng quan hệ nhân quả và bảng phạm vi reset ở mục 6; UI/scene thật là phần tích hợp cần kiểm thử riêng. Với controller mới, chuỗi `rain → herb → care → archive` bắt đầu bằng 4 phiếu và album rỗng phải kết thúc ở `stage="ended"`, còn 1 phiếu, `work=1`, `revision=4`, `ending="herb:archive"` và album `["herb:archive"]`. Đây cũng là mẫu snapshot được chương trình in sau 151 kiểm tra. Một preview bị hủy hoặc token xác nhận từ trước replay phải bị từ chối mà không sửa snapshot sống; các lý do thiết kế và ngoại lệ được giải thích ở mục 4.5.

### 4.1. Dữ kiện nguyên mẫu

Mỗi lượt bắt đầu với **4 phiếu**, không có luống đã chọn và chưa ghi đoạn kết. Có bốn quyết định/hành động theo thứ tự:

1. Chọn cách tưới: `hand` hoặc `rain`.
2. Chọn loại luống: `herb` hoặc `bloom`.
3. Thực hiện đủ thao tác chăm.
4. Chọn dùng toàn bộ lô thu hoạch để `gift` hoặc `archive`.

Hai cách tưới:

| Mã | Nhãn | Chi phí | Công chăm cần cho một lô |
|---|---|---:|---:|
| `hand` | Tưới tay | 0 phiếu | 2 thao tác |
| `rain` | Bồn hứng mưa | 2 phiếu | 1 thao tác |

Hai loại luống:

| Mã | Nhãn | Chi phí | Sản phẩm khi đủ công |
|---|---|---:|---|
| `herb` | Luống rau thơm | 1 phiếu | Một lô gồm 2 phần rau thơm |
| `bloom` | Luống hoa | 2 phiếu | Một lô gồm 2 phần hoa |

Hai cách phân bổ:

- **Tặng lô:** dùng cả 2 phần cho hàng xóm; không giữ mẫu trong lượt.
- **Lưu mẫu:** dùng cả 2 phần để trưng bày trong nhà kính; không tặng lô trong lượt.

Mô hình không có mua bán bằng tiền thật, ngẫu nhiên, hình phạt thời gian, thi đấu hoặc một phương án bí mật “đúng đạo đức” hơn phương án kia.

### 4.2. Hệ quả phải khớp phép tính

Phiếu còn lại sau hai quyết định đầu:

`phiếu còn = 4 − giá cách tưới − giá loại luống`

| Cách tưới | Luống | Phiếu còn | Công chăm |
|---|---|---:|---:|
| Tưới tay | Rau thơm | 3 | 2 |
| Tưới tay | Hoa | 2 | 2 |
| Bồn mưa | Rau thơm | 1 | 1 |
| Bồn mưa | Hoa | 0 | 1 |

Bồn mưa đổi 2 phiếu lấy việc giảm từ 2 xuống 1 thao tác chăm. Không được gọi đó là “nhanh gấp đôi” theo thời gian thực: bài không đo thời gian đọc, di chuyển, hoạt ảnh hay thiết bị đầu vào.

Phiếu chưa dùng không được chuyển sang lượt mới. Đây là quy tắc có chủ đích để người chơi không phải tối ưu tích trữ giữa các lượt. Nếu muốn thêm kinh tế dài hạn, phải thiết kế lại giá trị phiếu, không chỉ giữ trường `tokens` sau khi reset.

### 4.3. Loại trừ được biểu diễn bằng giá trị đơn

Thay vì hai cờ:

`gifted = true` và `archived = true`

ta dùng:

`disposition = null | "gift" | "archive"`

Trong lượt, một lô không thể vừa tặng toàn bộ vừa lưu toàn bộ. Khi cần hỗ trợ chia lô sau này, mô hình phải chuyển sang số lượng theo từng đích và kiểm tra tổng. Không được giữ nguyên quy tắc “dùng cả lô” rồi bật hai cờ.

Tương tự, `method` và `crop` mỗi trường chỉ có một giá trị. Phương án lựa chọn là cấu hình của lượt, không phải bộ sưu tập mở khóa toàn tài khoản.

### 4.4. Bốn đoạn kết nhưng tám trạng thái kết thúc

Mã đoạn kết kết hợp loại luống và cách phân bổ:

- `herb:gift`: tặng rau thơm.
- `herb:archive`: lưu mẫu rau thơm.
- `bloom:gift`: tặng hoa.
- `bloom:archive`: lưu mẫu hoa.

Cách tưới không tạo thêm ID đoạn kết, nhưng vẫn xuất hiện trong tổng kết và số công. Vì vậy có:

- 2 × 2 × 2 = **8 tổ hợp quyết định cuối**;
- **4 ID đoạn kết**;
- một ID đoạn kết có thể đến từ hai cách tưới khác nhau.

Đây là hội tụ có hồi đáp, không phải mất dấu quyết định. Nếu muốn hai cách tưới tạo cảnh kết khác nhau thì phải tăng sản phẩm nội dung và kiểm thử tương ứng; không nên chỉ đổi cách đếm để quảng cáo thêm đoạn kết.

### 4.5. Bốn lý do thiết kế và các ngoại lệ

**Lý do 1: không có cách tưới bắt buộc để hoàn thành.** Cả hai đều cho phép trồng cả hai loại luống. Bồn mưa rút ngắn số thao tác nhưng không khóa người chọn tưới tay khỏi một đoạn kết.

**Lý do 2: việc xem trước không tiêu tài nguyên.** Người chơi có thể đọc và so sánh các phương án. Chỉ controller xác nhận mới đổi phiếu và trạng thái.

**Lý do 3: đoạn kết không tự trao khi đủ công.** Đủ công chỉ tạo lô. Quyết định tặng/lưu mẫu vẫn thuộc người chơi; không nên để một hoạt ảnh thu hoạch tự chọn luôn cách phân bổ.

**Lý do 4: album ghi nhận nội dung đã thấy, không cấp sức mạnh.** Chơi lại giữ album và tùy chọn nhưng khởi tạo lại lượt với 4 phiếu. Người đã chơi nhiều không phải đi qua vòng tăng sức mạnh chỉ để xem biến thể còn lại.

**Ngoại lệ về dữ liệu:** snapshot sai giá trị phiếu, sai stage, sai ID hoặc thuộc phiên bản nội dung khác bị từ chối. Trạng thái sống giữ nguyên.

**Ngoại lệ về UI:** callback xác nhận từ trước reset, trước load hoặc từ đề xuất đã bị thay thế bị từ chối. Không trừ chi phí lần nữa.

**Ngoại lệ về kiểm thử:** nếu bộ duyệt bị giới hạn số đỉnh, kết quả là `UNKNOWN`. Không tự kết luận không có trạng thái mắc kẹt.

### 4.6. Luồng quyết định và chơi lại

```mermaid
flowchart TD
    A["Lượt mới: 4 phiếu"] --> B["Xem trước cách tưới"]
    B --> C{"Xác nhận đề xuất hiện tại?"}
    C -->|"Hủy"| B
    C -->|"Token cũ"| D["Giữ trạng thái, dựng lại UI"]
    D --> B
    C -->|"Hợp lệ"| E["Khóa cách tưới và trừ chi phí"]
    E --> F["Chọn luống, kiểm tra giá"]
    F --> G["Chăm đủ số thao tác"]
    G --> H["Tặng cả lô hoặc lưu cả lô"]
    H --> I["Đoạn kết xác nhận và album"]
    I --> J{"Phạm vi hành động tiếp theo"}
    J -->|"Chơi lại"| K["Reset lượt, giữ album và tùy chọn"]
    K --> B
    J -->|"Hồ sơ mới có xác nhận"| L["Reset lượt, album và tùy chọn"]
    L --> B
```

Sơ đồ mô tả hợp đồng, chưa phải đồ thị đầy đủ của mọi giá trị. Đồ thị trạng thái của mã sẽ có số đỉnh khác số hộp vẽ ở đây.

## 5. Đồ thị trạng thái và chi phí của sự phân nhánh

### 5.1. Đỉnh là trạng thái, không phải màn hình

Hai người cùng đứng ở màn “Chăm luống” có thể có số phiếu, loại luống và số công đã làm khác nhau. Chỉ dùng ID màn hình làm khóa duyệt sẽ gộp sai các tình huống.

Khóa ngữ nghĩa của nguyên mẫu gồm:

- stage;
- phương pháp tưới;
- loại luống;
- số công đã làm;
- phiếu;
- cách phân bổ và ID kết thúc;
- revision, vốn được suy ra từ chuỗi hành động hợp lệ trong mô hình này.

Bộ duyệt không tính các lần mở/hủy preview thành đỉnh mới. Preview không đổi lượt. Album và cỡ chữ cũng không làm đổi tính sẵn có của lựa chọn trong catalog này, nên có thể bỏ khỏi phép chứng minh hoàn thành.

Chỉ được loại một biến khỏi trạng thái duyệt khi biến đó không ảnh hưởng điều kiện, tác động hoặc kết quả đang kiểm tra. Nếu album mở một loại cây mới, lập luận trên hết đúng và phải thêm album hoặc một trạng thái tóm tắt đủ mạnh vào khóa.

### 5.2. Có đường thắng khác với không thể tự mắc kẹt

Kiểm tra hai câu riêng:

1. Từ đầu có ít nhất một chuỗi dẫn tới đoạn kết không?
2. Từ mọi trạng thái gameplay có thể tới, còn ít nhất một đường tới đoạn kết không?

Câu thứ hai mạnh hơn trong mô hình hữu hạn này. Ta duyệt xuôi từ đầu, ghi các cạnh, rồi duyệt ngược từ mọi trạng thái kết thúc. Một đỉnh đã tới nhưng không nằm trong tập có thể dẫn tới kết thúc là trạng thái mắc kẹt.

Nguyên mẫu có đủ 4 phiếu cho tổ hợp đắt nhất 2 + 2. Nhưng đây là một bất biến của dữ kiện hiện tại, không phải tính chất tự nhiên của hệ thống lựa chọn. Chỉ cần tăng giá một loại luống mà không xem lại hợp đồng, một nhánh có thể không còn hoàn thành được.

### 5.3. Hợp lưu để giữ chi phí sản xuất trong tầm kiểm soát

Nếu mỗi quyết định mở một màn độc lập rồi mỗi màn tiếp tục nhân đôi, nội dung và kiểm thử tăng nhanh. Có thể hợp lưu bằng:

- Dùng lại địa điểm nhưng thay một vật thể có nghĩa.
- Dùng lại hành động cốt lõi nhưng đổi chi phí/điều kiện.
- Viết đoạn thoại chung với vài phản hồi theo trạng thái.
- Giữ một số mốc bắt buộc, cho nhiều cách đạt điều kiện mốc.
- Tách “đã thấy đoạn kết” khỏi “trạng thái của lượt đang chơi”.

Hợp lưu không nên xóa nguyên nhân đã dẫn tới đó. Tổng kết trong nhà kính có thể cùng dùng một căn phòng, nhưng nhắc đúng “bồn mưa, luống hoa, lưu mẫu”.

Tài liệu [Writing with ink của inkle](https://github.com/inkle/ink/blob/master/Documentation/WritingWithInk.md) trình bày công cụ tổ chức lựa chọn, biến, điều kiện và luồng hội tụ. Những công cụ đó giúp biểu diễn nhánh; chúng không tự quyết định chi phí hay bảo đảm hệ quả có ý nghĩa. Hợp đồng nhà kính là thiết kế riêng của bài.

## 6. Chơi lại là một hợp đồng reset, không phải “xóa vài cờ”

### 6.1. Bốn hành động dễ bị gọi chung là bắt đầu lại

| Hành động | Lượt hiện tại | Album | Tùy chọn | Ý nghĩa |
|---|---|---|---|---|
| Chơi tiếp | Giữ | Giữ | Giữ | Tiếp tục đúng hậu quả đang có |
| Nạp snapshot cũ | Lấy từ snapshot | Lấy từ snapshot | Lấy từ snapshot | Có thể quay về trước một quyết định |
| Chơi lại lượt mới | Về 4 phiếu và chưa chọn | Giữ | Giữ | Khám phá một biến thể khác |
| Tạo hồ sơ mới | Reset | Xóa | Về mặc định | Một phạm vi đặt lại rộng hơn, cần nói rõ |

Trong nguyên mẫu, `load` khôi phục toàn bộ payload đã lưu. Vì vậy nạp snapshot cũ có thể làm album quay về trạng thái cũ. Đây là **chính sách của ví dụ**, không phải cách duy nhất.

Nếu sản phẩm muốn album luôn hợp nhất, phải định nghĩa phép merge: ID kết thúc nào còn hợp lệ ở phiên bản nội dung hiện tại, có được lấy từ hồ sơ khác không, và cần nguồn tin nào để công nhận. Không thể chỉ dùng `Set` hợp nhất mọi dữ liệu nhận được rồi gọi đó là tiến trình hợp lệ.

### 6.2. Tùy chọn không phải phần thưởng cần kiếm lại

Cỡ chữ, giảm chuyển động và phương án điều khiển cần được xem là lựa chọn sử dụng, không phải tài nguyên để phạt người chơi khi thử một nhánh mới. Chơi lại lượt không nên âm thầm trả chúng về mặc định.

Ở đây tạo **hồ sơ mới** mới trả tùy chọn về mặc định vì đó là phạm vi được công khai. Một game thật có thể giữ tùy chọn theo thiết bị, tách khỏi hồ sơ; khi đó ngay cả “hồ sơ mới” cũng không nên xóa chúng. Điều quan trọng là chốt chính sách trước.

[Xbox XAG 108](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-108-difficulty-options) nhấn mạnh nhiều chiều hỗ trợ và lựa chọn mức thử thách. Bài áp dụng tinh thần cho phép người chơi giữ phương án sử dụng phù hợp, không suy ra rằng cài một cờ `reducedMotion` đã đáp ứng mọi nhu cầu hoặc đạt chứng nhận.

### 6.3. Chơi lại vì tò mò, không vì bị ép cày cùng nội dung

Khả năng chơi lại có thể đến từ:

- Một cách giải thay thế có quy tắc khác.
- Một mục tiêu biểu đạt khác, như chọn món quà.
- Một góc nhìn kể chuyện khác.
- Tổ hợp công cụ/nguồn lực tạo thứ tự quyết định khác.
- Khả năng quay lại một nhánh mà không phải đọc lại mọi đoạn đã biết.

Album có thể giúp nhớ phần đã thấy. Nhưng đừng biến nó thành danh sách gây hiểu lầm: “4 đoạn kết” không có nghĩa mọi người phải xem cả bốn mới được coi đã hoàn thành.

Nếu thêm bỏ qua văn bản đã đọc, vẫn phải giữ thông tin về chi phí mới hoặc khác biệt chưa gặp. “Bỏ qua phần đã biết” không phải “tự xác nhận mọi lựa chọn”.

### 6.4. Hoàn tác, checkpoint và chọn chương không tự tương đương

Một hệ thống undo chỉ đảo những tác động nó đã đăng ký. [Godot UndoRedo](https://docs.godotengine.org/en/4.5/classes/class_undoredo.html) cung cấp cách nhóm thao tác làm/hoàn tác; thứ tự phụ thuộc và vòng đời đối tượng vẫn cần được người triển khai thiết kế.

Không nên dùng việc trả một biến `method` về `null` để giả lập quay lại trước quyết định, trong khi phiếu, vật thể bồn mưa, lô thu hoạch và album giữ nguyên.

Với chọn chương, có hai hợp đồng khác nhau:

- **Chơi lại trong nhánh gốc:** dùng snapshot đầy đủ ở đầu chương, giữ nhân quả đã có.
- **Thử nhánh độc lập:** tạo trạng thái khởi đầu được tác giả xác định và ghi rõ không sửa lượt chính.

Cả hai đều hợp lý. Cái sai là cho người chơi tưởng đang thử độc lập rồi ghi đè lượt chính.

## 7. Ví dụ chạy được: Controller lựa chọn và phạm vi chơi lại

### 7.1. Cách chạy và giới hạn

Sao chép khối mã sau vào một tệp thử riêng, chẳng hạn `choices-demo.js`, rồi chạy `node choices-demo.js`. Chỉ cần Node.js hỗ trợ cú pháp JavaScript hiện đại dùng trong bài. Chương trình tự kiểm tra trước khi in kết quả.

Đoạn mã:

- Không dùng thư viện, không gọi mạng, không đọc/ghi tệp lưu.
- Không tạo UI, hoạt ảnh, âm thanh hay cảm ứng.
- Chỉ nhận DTO plain-object đã qua tầng đọc/parse có giới hạn của ứng dụng; không phải một bộ parse dữ liệu thù địch.
- Không dùng RNG. Cùng một chuỗi lựa chọn hợp lệ tạo cùng trạng thái.
- Không có save chống sửa, tài khoản, đồng bộ cloud hoặc cơ chế chống gian lận.
- Coi thao tác công bố trạng thái JavaScript đồng bộ là ranh giới nguyên tử của **mô hình**, không phải bảo đảm giao dịch của engine hoặc ổ đĩa.

`epoch` thuộc runtime binding. Mỗi reset/load/đổi tùy chọn làm UI cũ mất hiệu lực. Nó không phải ID playthrough bền vững. Snapshot giữ `revision` của lượt nhưng không giữ epoch; load hợp lệ vẫn tăng epoch của controller hiện tại.

### 7.2. Mã nguồn tự chứa

```javascript
"use strict";
const CONTENT = "greenhouse-choices-v1";
const METHODS = Object.freeze({
  hand: Object.freeze({ label: "Tưới tay", cost: 0, effort: 2 }),
  rain: Object.freeze({ label: "Bồn hứng mưa", cost: 2, effort: 1 })
});
const CROPS = Object.freeze({
  herb: Object.freeze({ label: "Luống rau thơm", cost: 1 }),
  bloom: Object.freeze({ label: "Luống hoa", cost: 2 })
});
const ENDINGS = Object.freeze([
  "bloom:archive", "bloom:gift", "herb:archive", "herb:gift"
]);
const MAX_EPOCH = 1000000;
const clone = value => JSON.parse(JSON.stringify(value));
function frozen(value) {
  if (value && typeof value === "object") {
    Object.freeze(value);
    for (const child of Object.values(value)) frozen(child);
  }
  return value;
}
function exact(object, keys) {
  return object !== null && typeof object === "object"
    && !Array.isArray(object)
    && Object.getPrototypeOf(object) === Object.prototype
    && Object.keys(object).sort().join("|") === [...keys].sort().join("|");
}
const integer = (n, lo, hi) => Number.isSafeInteger(n) && n >= lo && n <= hi;
const own = (o, k) => typeof k === "string"
  && Object.prototype.hasOwnProperty.call(o, k);
function initialRun() {
  return {
    stage: "method", tokens: 4, method: null, crop: null, work: 0,
    disposition: null, ending: null, revision: 0
  };
}
function defaultPreferences() {
  return { textScale: 125, reducedMotion: true };
}
function validPreferences(p) {
  return exact(p, ["textScale", "reducedMotion"])
    && [100, 125, 150, 200].includes(p.textScale)
    && typeof p.reducedMotion === "boolean";
}
function validProfile(p) {
  if (!exact(p, ["album", "preferences"]) || !Array.isArray(p.album)
      || !validPreferences(p.preferences)) return false;
  return p.album.length <= ENDINGS.length
    && p.album.every(x => ENDINGS.includes(x))
    && new Set(p.album).size === p.album.length
    && JSON.stringify(p.album) === JSON.stringify([...p.album].sort());
}
function validRun(r) {
  if (!exact(r, ["stage", "tokens", "method", "crop", "work",
                "disposition", "ending", "revision"])) return false;
  if (!integer(r.tokens, 0, 4) || !integer(r.work, 0, 2)
      || !integer(r.revision, 0, 5)) return false;
  if (r.method !== null && !own(METHODS, r.method)) return false;
  if (r.crop !== null && !own(CROPS, r.crop)) return false;
  if (r.disposition !== null && !["gift", "archive"].includes(r.disposition))
    return false;
  if (r.ending !== null && !ENDINGS.includes(r.ending)) return false;
  const methodCost = r.method === null ? 0 : METHODS[r.method].cost;
  const cropCost = r.crop === null ? 0 : CROPS[r.crop].cost;
  if (r.tokens !== 4 - methodCost - cropCost) return false;
  if (r.method === null) {
    return r.stage === "method" && r.crop === null && r.work === 0
      && r.disposition === null && r.ending === null && r.revision === 0;
  }
  if (r.crop === null) {
    return r.stage === "crop" && r.work === 0 && r.disposition === null
      && r.ending === null && r.revision === 1;
  }
  const required = METHODS[r.method].effort;
  if (r.work > required) return false;
  if (r.work < required) {
    return r.stage === "work" && r.disposition === null
      && r.ending === null && r.revision === 2 + r.work;
  }
  if (r.disposition === null) {
    return r.stage === "allocation" && r.ending === null
      && r.revision === 2 + r.work;
  }
  return r.stage === "ended" && r.ending === r.crop + ":" + r.disposition
    && r.revision === 3 + r.work;
}
function validSave(dto) {
  return exact(dto, ["schema", "content", "run", "profile"])
    && dto.schema === 1 && dto.content === CONTENT
    && validRun(dto.run) && validProfile(dto.profile)
    && (dto.run.ending === null || dto.profile.album.includes(dto.run.ending));
}
function options(r) {
  if (!validRun(r)) throw new Error("INVALID_RUN");
  let items = [];
  if (r.stage === "method") {
    items = Object.entries(METHODS).map(([id, m]) => ({
      kind: "method", id, label: m.label, cost: m.cost,
      consequence: "Khóa cách tưới trong lượt này; cần "
        + m.effort + " thao tác chăm."
    }));
  } else if (r.stage === "crop") {
    items = Object.entries(CROPS).map(([id, c]) => ({
      kind: "crop", id, label: c.label, cost: c.cost,
      consequence: "Khóa loại luống; thu được một lô gồm 2 phần."
    }));
  } else if (r.stage === "work") {
    items = [{
      kind: "work", id: "care", label: "Chăm luống một lần", cost: 0,
      consequence: "Tiến thêm 1 thao tác; chưa hoàn tất thì chưa có lô thu hoạch."
    }];
  } else if (r.stage === "allocation") {
    items = [
      { kind: "allocate", id: "gift", label: "Tặng lô cho hàng xóm", cost: 0,
        consequence: "Dùng toàn bộ lô 2 phần; mở đoạn kết Chia sẻ. Không lưu mẫu." },
      { kind: "allocate", id: "archive", label: "Lưu mẫu trong nhà kính", cost: 0,
        consequence: "Dùng toàn bộ lô 2 phần; mở đoạn kết Lưu giữ. Không tặng lô." }
    ];
  }
  return frozen(items.map(x => ({
    ...x, enabled: x.cost <= r.tokens,
    reason: x.cost <= r.tokens ? "" : "Không đủ phiếu trong lượt này."
  })));
}
function reduceRun(r, kind, id) {
  if (!validRun(r)) return { ok: false, code: "INVALID_RUN" };
  const o = options(r).find(x => x.kind === kind && x.id === id);
  if (!o || !o.enabled) return { ok: false, code: "UNAVAILABLE" };
  const next = clone(r);
  next.tokens -= o.cost;
  next.revision += 1;
  if (kind === "method") {
    next.method = id;
    next.stage = "crop";
  } else if (kind === "crop") {
    next.crop = id;
    next.stage = "work";
  } else if (kind === "work") {
    next.work += 1;
    if (next.work === METHODS[next.method].effort) next.stage = "allocation";
  } else {
    next.disposition = id;
    next.ending = next.crop + ":" + id;
    next.stage = "ended";
  }
  if (!validRun(next)) throw new Error("BROKEN_TRANSITION");
  return { ok: true, code: "COMMITTED", run: next };
}
function createGame() {
  let run = initialRun();
  let profile = { album: [], preferences: defaultPreferences() };
  let epoch = 1, serial = 0, pending = null;
  const reject = code => frozen({ ok: false, code });
  const canRotate = () => epoch < MAX_EPOCH;
  const rotate = () => { epoch += 1; serial = 0; pending = null; };
  return Object.freeze({
    view() {
      return frozen(clone({ epoch, run, profile, options: options(run) }));
    },
    preview(kind, id) {
      pending = null; // Mọi yêu cầu preview mới đều hủy đề xuất cũ.
      const o = options(run).find(x => x.kind === kind && x.id === id);
      if (!o || !o.enabled) return reject("UNAVAILABLE");
      if (serial >= MAX_EPOCH) return reject("PREVIEW_LIMIT");
      serial += 1;
      pending = { epoch, revision: run.revision, serial, kind, id };
      return frozen({
        ok: true, token: clone(pending), label: o.label, cost: o.cost,
        remaining: run.tokens - o.cost, consequence: o.consequence,
        policy: "Chỉ xác nhận mới đổi lượt chơi; không hoàn tác trong lượt."
      });
    },
    cancel() { pending = null; return frozen({ ok: true, code: "CANCELLED" }); },
    confirm(token) {
      if (!exact(token, ["epoch", "revision", "serial", "kind", "id"]))
        return reject("INVALID_TOKEN");
      if (!pending || ["epoch", "revision", "serial", "kind", "id"]
          .some(k => token[k] !== pending[k]))
        return reject("STALE_OR_REPLACED");
      if (token.epoch !== epoch || token.revision !== run.revision)
        return reject("STALE_OR_REPLACED");
      const result = reduceRun(run, token.kind, token.id);
      if (!result.ok) return reject(result.code);
      const nextProfile = clone(profile);
      if (result.run.ending !== null
          && !nextProfile.album.includes(result.run.ending)) {
        nextProfile.album.push(result.run.ending);
        nextProfile.album.sort();
      }
      if (!validProfile(nextProfile)) throw new Error("BROKEN_PROFILE");
      run = result.run;
      profile = nextProfile;
      pending = null;
      return frozen({ ok: true, code: "COMMITTED", revision: run.revision });
    },
    save() {
      return frozen(clone({ schema: 1, content: CONTENT, run, profile }));
    },
    load(dto) {
      // Chỉ nhận DTO plain-object do tầng đọc/parse có giới hạn cung cấp.
      if (!validSave(dto)) return reject("INVALID_SAVE");
      if (!canRotate()) return reject("EPOCH_LIMIT");
      const nextRun = clone(dto.run), nextProfile = clone(dto.profile);
      run = nextRun; profile = nextProfile; rotate();
      return frozen({ ok: true, code: "LOADED" });
    },
    reset(scope, confirmed = false) {
      if (!["replay", "new-profile"].includes(scope))
        return reject("INVALID_SCOPE");
      if (confirmed !== true) return reject("CONFIRM_REQUIRED");
      if (!canRotate()) return reject("EPOCH_LIMIT");
      run = initialRun();
      if (scope === "new-profile")
        profile = { album: [], preferences: defaultPreferences() };
      rotate();
      return frozen({ ok: true, code: "RESET", scope });
    },
    preferences(next) {
      if (!validPreferences(next)) return reject("INVALID_PREFERENCES");
      if (!canRotate()) return reject("EPOCH_LIMIT");
      profile = { ...clone(profile), preferences: clone(next) };
      rotate(); // UI phải dựng lại preview/focus theo cấu hình mới.
      return frozen({ ok: true, code: "PREFERENCES_CHANGED" });
    }
  });
}
function semanticGraph(limit = 1000) {
  if (!integer(limit, 1, 1000)) throw new Error("INVALID_LIMIT");
  const states = [initialRun()];
  const index = new Map([[JSON.stringify(states[0]), 0]]);
  const edges = [];
  for (let i = 0; i < states.length; i += 1) {
    for (const option of options(states[i]).filter(x => x.enabled)) {
      const result = reduceRun(states[i], option.kind, option.id);
      if (!result.ok) throw new Error("GRAPH_TRANSITION_REJECTED");
      const key = JSON.stringify(result.run);
      let to = index.get(key);
      if (to === undefined) {
        if (states.length >= limit)
          return { status: "UNKNOWN", reached: states.length, stranded: null };
        to = states.length; index.set(key, to); states.push(result.run);
      }
      edges.push([i, to]);
    }
  }
  const winning = states.map((s, i) => s.stage === "ended" ? i : -1)
    .filter(i => i >= 0);
  const canEnd = new Set(winning);
  let changed = true;
  while (changed) {
    changed = false;
    for (const [from, to] of edges) {
      if (canEnd.has(to) && !canEnd.has(from)) {
        canEnd.add(from); changed = true;
      }
    }
  }
  return {
    status: "COMPLETE", reached: states.length, edges: edges.length,
    terminalStates: winning.length,
    endingIds: [...new Set(winning.map(i => states[i].ending))].sort(),
    stranded: states.length - canEnd.size
  };
}
function choose(g, kind, id) {
  const p = g.preview(kind, id);
  if (!p.ok) throw new Error(p.code);
  const r = g.confirm(p.token);
  if (!r.ok) throw new Error(r.code);
}
function finish(g, method, crop, disposition) {
  choose(g, "method", method);
  choose(g, "crop", crop);
  while (g.view().run.stage === "work") choose(g, "work", "care");
  choose(g, "allocate", disposition);
}
let checks = 0;
function check(condition, label) {
  checks += 1;
  if (!condition) throw new Error("CHECK_FAILED: " + label);
}
function same(a, b, label) { check(JSON.stringify(a) === JSON.stringify(b), label); }

// Mọi phương án của catalog gốc, không suy ra chất lượng cảm nhận.
for (const method of Object.keys(METHODS)) {
  for (const crop of Object.keys(CROPS)) {
    for (const disposition of ["gift", "archive"]) {
      const g = createGame();
      const before = g.save();
      const p = g.preview("method", method);
      same(g.save(), before, "preview khong commit");
      check(p.cost === METHODS[method].cost, "cost preview");
      check(g.confirm(p.token).ok, "commit method");
      const after = g.save();
      check(!g.confirm(p.token).ok, "double confirm bi tu choi");
      same(g.save(), after, "duplicate khong tru phi");
      choose(g, "crop", crop);
      while (g.view().run.stage === "work") choose(g, "work", "care");
      check(g.view().run.ending === null, "chua phan bo chua co ending");
      choose(g, "allocate", disposition);
      const v = g.view();
      check(v.run.tokens === 4 - METHODS[method].cost - CROPS[crop].cost,
        "phieu chinh xac");
      check(v.run.work === METHODS[method].effort, "cong cham");
      check(v.run.ending === crop + ":" + disposition, "ending");
      same(v.profile.album, [crop + ":" + disposition], "album mot muc");
      check(options(v.run).length === 0, "ended khong co lua chon gameplay");
      check(validSave(g.save()), "snapshot hop le");
    }
  }
}
const g = createGame();
const first = g.preview("method", "hand");
const second = g.preview("method", "rain");
check(!g.confirm(first.token).ok, "preview moi thay the preview cu");
check(g.confirm(second.token).ok, "preview hien tai duoc commit");
const cropPreview = g.preview("crop", "bloom");
g.cancel();
check(!g.confirm(cropPreview.token).ok, "cancel huy token");
const stable = g.preview("crop", "herb");
check(!g.preview("crop", "unknown").ok, "invalid preview");
check(!g.confirm(stable.token).ok, "invalid preview cung huy pending cu");
const beforeBadToken = g.save();
check(!g.confirm({ epoch: 1 }).ok, "token sai shape");
same(g.save(), beforeBadToken, "token loi khong sua state");
const pending = g.preview("crop", "herb");
check(g.reset("replay", true).ok, "replay");
check(!g.confirm(pending.token).ok, "ticket cu sau replay");
finish(g, "hand", "herb", "gift");
check(g.preferences({ textScale: 200, reducedMotion: true }).ok, "preferences");
const finished = g.save();
check(g.reset("replay", true).ok, "replay lan hai");
same(g.view().profile, finished.profile, "replay giu album va tuy chon");
check(g.view().run.tokens === 4 && g.view().run.method === null, "replay reset run");
finish(g, "rain", "bloom", "archive");
same(g.view().profile.album, ["bloom:archive", "herb:gift"], "album union");
const beforeRefusedReset = g.save();
check(!g.reset("new-profile", false).ok, "khong reset neu chua xac nhan");
same(g.save(), beforeRefusedReset, "refusal giu nguyen");
check(!g.reset("erase-everything", true).ok, "scope la bi tu choi");
check(g.reset("new-profile", true).ok, "new profile");
same(g.view().profile.album, [], "new profile xoa album");
same(g.view().profile.preferences, defaultPreferences(), "new profile default");

// Load quay ve snapshot cu la quyen chon cua policy nay, khong phai loi.
const source = createGame();
choose(source, "method", "rain");
const saved = clone(source.save());
const target = createGame();
const old = target.preview("method", "hand");
check(target.load(saved).ok, "load");
check(!target.confirm(old.token).ok, "load invalidates old UI");
saved.run.tokens = 0;
check(target.view().run.tokens === 2, "load tao ban sao");
const unchanged = target.save();
for (const mutation of [
  d => { d.run.tokens += 1; },
  d => { d.run.crop = "unknown"; },
  d => { d.run.disposition = "gift"; },
  d => { d.profile.album = ["herb:gift", "herb:gift"]; },
  d => { d.content = "greenhouse-choices-v2"; },
  d => { d.extra = true; }
]) {
  const bad = clone(unchanged); mutation(bad);
  check(!target.load(bad).ok, "bad save bi tu choi");
  same(target.save(), unchanged, "load loi khong thay state");
}
const ended = createGame();
finish(ended, "rain", "herb", "archive");
const missingAlbum = clone(ended.save());
missingAlbum.profile.album = [];
check(!target.load(missingAlbum).ok, "ending hien tai phai co trong album");
same(target.save(), unchanged, "missing album khong thay state");

// Các phép biến đổi đơn lẻ trên mọi snapshot hợp lệ.
for (const method of ["hand", "rain"]) {
  for (const crop of ["herb", "bloom"]) {
    const h = createGame();
    choose(h, "method", method); choose(h, "crop", crop);
    const s = h.save();
    check(validSave(s), "valid before work");
    const bad = clone(s); bad.run.revision += 1;
    check(!validSave(bad), "revision khong tu nhay");
    const oldView = h.view();
    let threw = false;
    try { oldView.run.tokens = 999; } catch (_) { threw = true; }
    check(threw, "view dong bang");
    same(h.save(), s, "view mutation khong tac dong");
  }
}
const graph = semanticGraph();
same(graph, {
  status: "COMPLETE", reached: 21, edges: 20, terminalStates: 8,
  endingIds: ["bloom:archive", "bloom:gift", "herb:archive", "herb:gift"],
  stranded: 0
}, "complete graph");
same(semanticGraph(5), { status: "UNKNOWN", reached: 5, stranded: null },
  "truncated graph khong tu nhan pass");
console.log(JSON.stringify({
  checks, graph,
  example: ended.save(),
  evidence: "In-memory logic only; no engine, rendering, storage or human tests."
}, null, 2));
```

### 7.3. Kết quả quan trọng

Khi chạy bản mã này, trường `checks` là **151**. Báo cáo đồ thị:

```json
{
  "status": "COMPLETE",
  "reached": 21,
  "edges": 20,
  "terminalStates": 8,
  "endingIds": [
    "bloom:archive",
    "bloom:gift",
    "herb:archive",
    "herb:gift"
  ],
  "stranded": 0
}
```

Ví dụ cuối của chương trình là bồn mưa, rau thơm, lưu mẫu: còn **1 phiếu**, thực hiện **1 thao tác chăm**, revision **4**, ID kết thúc `herb:archive` và album có đúng ID đó.

Đếm kiểm thử chỉ giúp tái hiện bản ví dụ. 151 kiểm tra không tự có nghĩa mạnh hơn 20 kiểm tra được chọn đúng bất biến; cần đọc xem từng điều được kiểm tra thực sự chứng minh gì.

### 7.4. Vì sao 21 đỉnh, không phải 4 hay 8?

Có thể kiểm lại độc lập:

| Nhóm trạng thái | Số đỉnh |
|---|---:|
| Chưa chọn cách tưới | 1 |
| Đã chọn cách tưới, chưa chọn luống | 2 |
| Đã chọn luống nhưng công còn thiếu | 6 |
| Đủ công, chưa phân bổ | 4 |
| Đã kết thúc | 8 |
| Tổng | 21 |

Nhóm công còn thiếu có 2 loại luống cho tưới tay ở `work=0` và `work=1`, cộng 2 loại luống cho bồn mưa ở `work=0`: 4 + 2 = 6.

Có 20 cạnh trong cây trạng thái ngữ nghĩa của catalog này. Các lần hủy, mở lại menu, tải và reset không được đưa vào đồ thị hoàn thành một lượt; chúng có kiểm thử riêng ở controller. Đừng nói 20 cạnh đã bao phủ mọi tương tác UI.

### 7.5. Những bất biến đáng chú ý

**Phiếu được suy ra từ quyết định:** mọi snapshot phải có `tokens = 4 − giá method − giá crop`. Nạp `tokens=4` cùng `rain` đã mua bị từ chối, không được “sửa thuận tiện” để tiếp tục.

**Công chăm gắn với method:** bồn mưa chỉ có `work=0` trước khi đủ công và `work=1` khi đủ công. Snapshot bồn mưa có `work=2` không được nhận.

**Đoạn kết gắn với disposition và crop:** không cho `herb` đi kèm `bloom:gift`.

**Trạng thái kết thúc đã được ghi nhận trong album:** model nhận snapshot kết thúc chỉ khi album có ID đó. Nó không chứng minh toàn bộ lịch sử album là đã chơi thật; xác thực nguồn dữ liệu nằm ngoài ví dụ.

**Giao diện chỉ có một đề xuất đang chờ:** bất kỳ yêu cầu preview mới nào, kể cả ID không hợp lệ, đều hủy đề xuất cũ. Hủy đề xuất không làm đổi snapshot gameplay.

**Không có thay đổi một phần:** khi load sai, state sống giữ nguyên. Khi xác nhận đúng, run và profile kế tiếp đã được tính xong trước khi công bố.

### 7.6. Một giới hạn quan trọng của validation

`validRun` kiểm tra trạng thái thuộc một lịch sử hợp lệ của catalog cố định này. Nó không phải xác thực rằng người chơi thật sự tự thao tác. Vì `load` cố ý cho phép khôi phục snapshot, một payload nhất quán có thể đưa controller về một nhánh khác.

Trong game chơi đơn, điều này có thể hoàn toàn phù hợp với chính sách save của sản phẩm. Nếu có thành tích cần bảo vệ, phần thưởng liên tài khoản hoặc dịch vụ mạng, không được tự coi validation cục bộ là nguồn quyền hạn. Cần một thiết kế khác; bài không triển khai nó.

Mô hình cũng không chứng minh nhánh hết phiếu vẫn có thể đi qua không gian thật: nó không chứa cửa vật lý, va chạm, camera, thời gian nhập hay vật phẩm thất lạc ngoài scene.

## 8. Từ nguyên mẫu logic đến một trò chơi có scene và lưu/tải

### 8.1. Một nơi quyết định, nhiều nơi trình bày

Scene UI hiển thị `view()`, gửi yêu cầu preview và gửi token để xác nhận. Nó không tự đặt `method`, `tokens` hay `ending`.

Scene nhà kính phản ánh method và crop đã được chấp nhận:

- Nếu method là bồn mưa, dựng vật thể bồn tương ứng.
- Nếu crop là hoa, dùng đúng mesh/sprite và nội dung nhãn của hoa.
- Số công đã làm quyết định tiến độ hình ảnh; hoạt ảnh chạy xong không được tự cộng thêm một lần chăm nếu controller đã ghi.
- Màn kết thúc lấy ID kết thúc từ trạng thái, không suy ra bằng “cảnh nào đang mở”.

Một callback hoạt ảnh có thể đến sau khi đổi lượt. Nó cần mang danh tính phiên/attempt thích hợp hoặc chỉ làm việc trình bày. Không được gửi ngược một yêu cầu phân bổ từ lượt cũ vào lượt mới.

Cách dễ kiểm tra là ràng buộc mọi view vào một snapshot rõ ràng: trước commit thì UI có thể hiện pending, sau commit thì số dư thật phải đến từ state mới. Nếu thông báo phát hỏng, state vẫn là thật; UI có thể dựng lại từ `view()` thay vì phát lại quyết định để lấy thông báo lần nữa.

### 8.2. Khi dùng một hệ thống kể chuyện bên ngoài

Có hai mô hình quyền hạn hợp lý:

**Mô hình A:** hệ thống truyện giữ biến quyết định và chọn nội dung; gameplay gọi qua một adapter được định nghĩa rõ.

**Mô hình B:** gameplay giữ state thật; hệ thống truyện nhận dữ kiện đã xác nhận và chỉ chọn lời kể phù hợp.

Vấn đề xuất hiện khi cả hai đều sở hữu cùng một số phiếu hoặc cùng một quyết định mà không có quy tắc đồng bộ. Ví dụ engine đã từ chối chi phí nhưng biến truyện vẫn ghi “đã mua bồn”.

Tài liệu [Running your ink](https://github.com/inkle/ink/blob/master/Documentation/RunningYourInk.md) mô tả runtime lựa chọn, biến và trạng thái truyện. Khi tích hợp, phải quyết định ranh giới với state game và save của ứng dụng; lưu riêng truyện mà không lưu các vật thể tương ứng có thể tạo một thế giới không khớp. Bài không dùng hay chạy runtime ink.

Một kiểm thử tích hợp hữu ích:

1. Chọn bồn mưa và rau thơm.
2. Lưu sau khi đủ công nhưng chưa phân bổ.
3. Tải lại.
4. Kiểm tra UI vẫn cho đúng hai lựa chọn phân bổ, cả state truyện lẫn thế giới đều chưa ghi đoạn kết.
5. Xác nhận “Tặng” một lần.
6. Kiểm tra hậu quả chỉ xảy ra một lần, kể cả khi view kết thúc được dựng lại.

### 8.3. Snapshot phải chứa đủ nguyên nhân, không chỉ ảnh kết quả

Dữ liệu cần giữ trong ví dụ: method, crop, work, disposition, ending, số phiếu và revision hợp lệ; profile album và preferences có phạm vi riêng.

Đối với sản phẩm thật, cần thêm hoặc cân nhắc:

- ID nội dung và phiên bản luật.
- Các điều kiện đã dùng để mở lựa chọn.
- Trạng thái thế giới liên quan: vật phẩm đã giao, cửa đã mở, nhiệm vụ đã kết thúc.
- Chính sách RNG nếu thế giới có yếu tố ngẫu nhiên.
- Dữ liệu tương thích giữa phiên bản cũ và mới.
- Ranh giới mà khôi phục một phần không được chấp nhận.

[Godot Saving games](https://docs.godotengine.org/en/4.5/tutorials/io/saving_games.html) minh họa việc chọn đối tượng/thông tin cần lưu và khôi phục chúng. Nó là điểm khởi đầu cho serialization, không thay thế hợp đồng nhân quả của game. Với nhà kính, “hiện một bó hoa” không đủ để suy ra bó đó đã được tặng hay lưu mẫu.

Trong [quy tắc serialization của Unity](https://docs.unity.com/en-us/engine/6000.0/manual/programming-environment/code-reload-serialization/script-serialization/rules), việc trường nào được serialize và cách xử lý tham chiếu có những điều kiện riêng. Khi chuyển DTO JavaScript sang Unity, cần ánh xạ các tập hợp và ID sang dạng engine hỗ trợ; không giả định một cấu trúc dữ liệu bất kỳ được lưu nguyên vẹn.

### 8.4. Ngẫu nhiên phải có phạm vi rõ nếu thêm vào chơi lại

Nguyên mẫu không có RNG để người học nhìn rõ nhân quả. Nếu thêm thời tiết:

- Cho biết khi nào thời tiết được quyết định và người chơi biết nó trước hay sau chọn.
- Tách lựa chọn có thể kiểm soát khỏi kết quả ngẫu nhiên.
- Không đổi seed âm thầm chỉ vì mở preview.
- Chốt việc nạp save lặp lại cùng thời tiết hay tạo một lượt mới.
- Ghi phiên bản bộ sinh nếu muốn tái hiện lỗi qua các lần phát hành.

[Godot RandomNumberGenerator](https://docs.godotengine.org/en/4.5/classes/class_randomnumbergenerator.html) cung cấp seed và state để tái lập chuỗi trong bối cảnh phù hợp, đồng thời nói rõ thuật toán bên dưới là chi tiết triển khai. Vì vậy “cùng seed mãi mãi qua mọi phiên bản engine” không phải một bảo đảm nên tự thêm.

Một phép so sánh nhánh chỉ có ý nghĩa khi giữ các điều kiện ngoài quyết định đủ tương đương. Nếu A gặp nắng còn B gặp mưa, khác biệt không còn chỉ do A/B.

### 8.5. Màn kết thúc và lời mời chơi lại

Màn kết thúc nên nêu đủ:

- Lượt đã hoàn tất theo điều kiện nào.
- Những quyết định chính vừa được chấp nhận.
- Hệ quả có thể xác nhận, thay vì ca ngợi một lựa chọn tác giả thích.
- “Chơi lại lượt mới” giữ và đặt lại gì.
- Cách chơi tiếp/xem lại nội dung nếu sản phẩm hỗ trợ.
- Một đường thoát rõ, không đặt “Xóa hồ sơ” cạnh “Tiếp tục” mà thiếu ngữ cảnh.

Ví dụ cho `bloom:archive`:

> Bạn đã chăm luống hoa bằng bồn hứng mưa và lưu cả lô trong nhà kính. Lượt này dùng hết 4 phiếu. Chơi lại sẽ bắt đầu với 4 phiếu mới; album và tùy chọn hiện tại được giữ.

Đây là lời kể về state đã xác nhận. Không cần gán phẩm chất đạo đức hay suy đoán tính cách của người chơi từ việc giữ một bó hoa.

## 9. Kiểm thử hệ quả và khả năng chơi lại

### 9.1. Ma trận kiểm thử phải theo lời hứa thiết kế

| Lời hứa | Kiểm thử logic | Kiểm thử trong build |
|---|---|---|
| Xem trước không tốn phiếu | Snapshot trước/sau preview bằng nhau | UI hiển thị pending, không nhảy số dư thật |
| Mỗi lượt chỉ một loại luống | Kiểu đơn và validator từ chối tổ hợp sai | Tải lại không có hai luống chồng nhau |
| Không nhận xác nhận cũ | Token trước reset/load bị từ chối | Click/touch cũ không tác động view mới |
| Tặng và lưu mẫu loại trừ | State kết thúc chỉ có một disposition | Thế giới và lời thoại cùng phản ánh một đích |
| Chơi lại giữ tùy chọn | Profile preferences không đổi | Cỡ chữ/điều khiển/giảm chuyển động thật được giữ |
| Bốn ID kết thúc có thể đạt | Bộ duyệt báo đủ bốn ID | Nội dung, bản dịch, tài nguyên từng kết tải được |
| Không mắc kẹt trong mô hình | Mọi đỉnh tới được đều dẫn tới kết thúc | Đi lại, camera và affordance không gây softlock vật lý |
| Kết quả không tự coi là hấp dẫn | Không có assertion “fun=true” | Nhiệm vụ quan sát có đồng thuận và câu hỏi mở |

Không nên ghép các cột thành “test tự động pass nên không cần chơi thử”. Mỗi cột trả lời một nhóm câu hỏi khác nhau.

### 9.2. Kiểm thử trạng thái cũ và bất đồng bộ

Đặc biệt kiểm tra:

- Mở phương án A rồi B; callback A đến sau.
- Mở preview, đổi cỡ chữ, xác nhận từ bố cục cũ.
- Mở preview, nạp snapshot cùng màn nhưng khác tài nguyên.
- Chọn cách phân bổ, UI kết thúc tạo lại do đổi scene.
- Nhấn xác nhận hai lần liên tiếp.
- Đang ở đoạn kết, nhận lại input “chăm luống” từ lượt trước.
- Chơi lại, rồi một callback tải cảnh của lượt cũ hoàn tất.
- Tải snapshot sai; scene cũ vẫn còn hoạt động bình thường.

Runtime ví dụ chỉ mô hình token lựa chọn và load/reset đồng bộ. Nó không triển khai job tải tài nguyên. Với tải bất đồng bộ, phải thêm ticket của tác vụ, stage “đang chuẩn bị”, kiểm tra trước khi công bố và cách giải phóng tài nguyên tải muộn.

### 9.3. Đừng kiểm thử chỉ bằng một đường đi tác giả thích

Đường `rain → bloom → archive` không đi qua:

- Chăm lần thứ hai của tưới tay.
- Kết thúc tặng rau.
- Hủy hoặc thay preview.
- Nạp bản lưu giữa lượt.
- Reset hồ sơ bị từ chối.
- Kết quả duyệt `UNKNOWN`.

Hãy chọn kiểm thử theo **sự khác biệt của hợp đồng**, không chỉ theo độ dài của một lượt hoàn chỉnh. Duyệt toàn bộ 21 đỉnh rất rẻ ở ví dụ; ở game lớn hơn có thể cần tách mô hình, ràng buộc phạm vi và báo độ bao phủ thực tế.

### 9.4. Khi đo với người chơi thật

Có thể đặt nhiệm vụ “Hãy so sánh hai cách tưới mà chưa tiêu phiếu”, rồi quan sát người chơi có hiểu preview là tạm hay không. Hoặc “Bắt đầu một lượt khác nhưng giữ cỡ chữ hiện tại”, rồi xem nhãn reset có truyền đúng phạm vi.

Tách ít nhất ba loại dữ kiện:

1. **Luật đúng:** số phiếu, loại trừ và ghi nhận đoạn kết.
2. **Hiểu biết của người chơi:** họ dự đoán đúng chi phí và phạm vi không thể đổi.
3. **Giá trị trải nghiệm:** họ có muốn thử lại vì tò mò, thấy thay đổi đáng kể hay không.

Đừng dùng số lượt replay cao làm bằng chứng tự đủ về chất lượng. Người chơi có thể phải replay vì nhầm nhãn, save không rõ hoặc game buộc họ lặp lại. Cần ngữ cảnh, đồng thuận, quyền dừng và câu hỏi không dẫn dắt.

## Lỗi thường gặp và cách sửa

| Hiện tượng | Nguyên nhân thường gặp | Hướng sửa/kiểm tra |
|---|---|---|
| Đọc mô tả đã mất phiếu | Preview gọi cùng đường xử lý như commit | Tách hàm đọc/preview khỏi reducer; so snapshot trước/sau |
| Tặng xong vẫn có lô lưu mẫu | Hai cờ độc lập không có bất biến lượng | Dùng disposition đơn hoặc sổ phân bổ có tổng bằng lượng |
| Tải bản cũ hiện đúng chữ nhưng sai thế giới | State truyện và scene được lưu riêng không có ranh giới | Snapshot nguyên nhân liên quan và dựng theo dependency |
| Nhấn nhanh chọn được hai loại cây | UI khóa nút muộn, controller không kiểm stage/revision | Kiểm lại trạng thái khi xác nhận, không tin khóa UI |
| Chơi lại vẫn mất phương án hoa | Giữ tài nguyên/cờ lượt cũ trong profile | Bảng reset theo trường và kiểm thử hai lượt đối lập |
| Đổi cỡ chữ khiến confirm chọn nhầm | Callback/focus thuộc layout cũ còn sống | Đổi binding epoch, dựng lại preview và focus |
| Một kết thúc được báo là tám | Đếm mọi chuỗi thao tác như nội dung độc lập | Tách terminal state, ending ID và số cảnh sản xuất |
| Có ending nhưng vẫn tự mắc kẹt được | Chỉ kiểm một witness route từ đầu | Kiểm mọi đỉnh tới được có đường tới ending |
| Máy duyệt hết budget vẫn báo hợp lệ | Gộp không thấy lỗi với đã duyệt xong | Trả UNKNOWN cùng giới hạn và phạm vi đã duyệt |
| Tạo hồ sơ mới xóa nhầm cấu hình thiết bị | Chưa xác định dữ liệu theo profile hay thiết bị | Định nghĩa scope; không mặc định xóa mọi tùy chọn |
| Album nhân đôi mỗi khi dựng màn kết | Tác động tiến trình gắn vào view lifecycle | Ghi trong commit, dựng lại view chỉ đọc |
| Người chơi hối tiếc vì “phạt bí mật” | Nhãn không báo loại trừ hoặc dùng hết vật phẩm | Công khai chi phí và điểm không quay lại; giữ bất ngờ ở nội dung |
| Một lựa chọn luôn trội nhưng vẫn ép menu | Không có đánh đổi trong bối cảnh thực | Đổi chi phí/khả năng hoặc bỏ quyết định thừa, không giấu thông tin |
| Các nhánh hội tụ bị coi như chưa từng chọn | Hợp lưu xóa mọi biến và phản hồi | Giữ state cần thiết và lời nhắc nhỏ đúng nhân quả |
| Save đúng hình dạng nhưng không thể xảy ra | Chỉ kiểm kiểu dữ liệu | Kiểm chéo phiếu, stage, công, disposition, ending và revision |

Không tự sửa dữ liệu mâu thuẫn bằng cách chọn ngẫu nhiên một hậu quả. Với nhánh lựa chọn, cách “sửa” có thể làm đổi quyết định của người chơi. Nếu sản phẩm có phục hồi, phải ghi rõ nguồn dự phòng, phạm vi và điều gì không thể giữ.

## Bài thực hành

Các bài độc lập. Trừ khi đề nói khác, mỗi bài bắt đầu bằng `createGame()` mới và catalog gốc, không lấy state từ bài trước. Ghi kết quả dự đoán trước khi chạy.

### Bài 1. So sánh hai lượt mà không trộn điều kiện

Lượt A: tưới tay, luống hoa, tặng cả lô.

Lượt B: bồn mưa, luống hoa, lưu mẫu.

Tính cho từng lượt:

- Phiếu còn.
- Số thao tác chăm phải được chấp nhận.
- Revision ở cuối.
- ID đoạn kết.
- Album khi profile ban đầu rỗng.

Sau đó trả lời: từ bảng này có kết luận B tốt hơn A theo thời gian thực hoặc theo cảm nhận không? Viết hai câu mô tả preview chính xác cho lựa chọn cách tưới.

### Bài 2. Đề xuất cũ không còn quyền xác nhận

Dùng một controller mới:

1. Gọi `a = g.preview("method", "hand")`.
2. Gọi `b = g.preview("method", "rain")`.
3. Xác nhận `a.token`.
4. Xác nhận `b.token`.
5. Xác nhận lại `b.token`.
6. Gọi preview luống rau thơm rồi hủy.
7. Xác nhận token luống vừa hủy.

Lập bảng `ok`, `stage`, `tokens` và `revision` sau từng lần xác nhận. Nêu vì sao không nên dùng “nút đã bị disabled” làm bảo đảm duy nhất.

### Bài 3. Đọc đúng báo cáo phủ nhánh

Chạy `semanticGraph()` rồi `semanticGraph(5)`.

- Có bao nhiêu trạng thái tới được, cạnh và trạng thái kết thúc?
- Vì sao số ending ID ít hơn số trạng thái kết thúc?
- `stranded=0` có chứng minh không mắc kẹt trong engine vật lý không?
- Khi limit là 5, ghi chính xác status, reached và stranded. Có được đưa kết quả đó vào số màn “đã xác nhận hoàn thành” không?

Bổ sung một dòng báo cáo tự động mà người khác đọc không nhầm phạm vi chứng cứ.

### Bài 4. Bảng reset theo trường

Tạo game mới, đặt preferences thành `{textScale:200,reducedMotion:false}`. Chơi hết `hand → herb → gift` rồi giữ snapshot `S`.

Gọi replay có xác nhận, chơi hết `rain → bloom → archive`. Sau đó lần lượt, với dữ liệu tại thời điểm đó:

1. Gọi `reset("new-profile", false)`.
2. Gọi `load(S)`.
3. Gọi `reset("replay", true)`.
4. Gọi `reset("new-profile", true)`.

Ghi album, cỡ chữ, reducedMotion, stage và phiếu sau mỗi bước. Nêu rõ load S có hợp nhất album hay thay album trong policy của ví dụ.

### Bài 5. Snapshot có vẻ gần đúng

Tạo snapshot mới bằng cách chọn bồn mưa, luống hoa rồi chăm đúng một lần, nhưng **chưa phân bổ**. Snapshot hợp lệ lúc này là stage allocation, 0 phiếu, work 1, revision 3, disposition và ending đều null.

Tạo sáu bản sao độc lập, mỗi bản chỉ có một thay đổi sau:

A. `tokens=1`.

B. `work=2`.

C. `disposition="gift"` nhưng stage/ending/revision không đổi.

D. `content="greenhouse-choices-v2"`.

E. Thêm field `approvedByUI=true` vào root.

F. Đổi profile album thành `["herb:gift"]`, giữ cấu trúc và thứ tự hợp lệ.

Với mỗi bản, dự đoán `load` nhận hay từ chối. Nếu nhận F, điều đó chứng minh người chơi đã thật sự xem `herb:gift` chưa? Sau một lần load bị từ chối, snapshot sống có được thay một phần không?

### Bài 6. Thêm phương án và phát hiện hợp đồng không còn đủ

Đây là bài thiết kế trên dữ kiện **mới**, không sửa ngầm catalog của các bài trước:

- Lượt bắt đầu 4 phiếu.
- Có method mới `shelter` giá 3 phiếu.
- Sau khi khóa method, hai crop đều giá 2 phiếu.
- Không có hoàn tác method, không có cấp phiếu thêm, không có reset được tính là đường hoàn thành.
- Phải chọn một crop mới có thể chăm và kết thúc.

1. Sau `shelter` còn bao nhiêu phương án crop khả dụng? Trạng thái đó có phải softlock của mô hình không?
2. Nếu mục tiêu là “mỗi method có ít nhất một đường kết thúc”, hạ một crop xuống giá 1 có đủ sửa ca này không?
3. Nếu mục tiêu mạnh hơn là “mỗi method kết hợp được với cả hai crop”, thay đổi đó đã đủ chưa?
4. Đề xuất một sửa khác và nêu tác động lên thông báo preview, save và kiểm thử.
5. Thiết kế một kiểm tra không chỉ xác nhận “từ đầu có thể thắng”.

<details>
<summary>Tự đối chiếu sáu bài tập</summary>

**Bài 1.**

| Lượt | Phiếu cuối | Công | Revision cuối | Ending | Album |
|---|---:|---:|---:|---|---|
| A | 2 | 2 | 5 | `bloom:gift` | `["bloom:gift"]` |
| B | 0 | 1 | 4 | `bloom:archive` | `["bloom:archive"]` |

Revision tăng một lần chọn method, một lần chọn crop, mỗi lần chăm và một lần phân bổ. B có ít thao tác chăm hơn nhưng tiêu nhiều phiếu hơn. Không có dữ liệu thời gian thực hay sở thích để kết luận “tốt hơn”.

Preview phù hợp: “Tưới tay: không tốn phiếu, cần 2 thao tác chăm; cách tưới cố định trong lượt.” Và “Bồn hứng mưa: tốn 2 phiếu, cần 1 thao tác chăm; cách tưới cố định trong lượt.”

**Bài 2.**

| Lần xác nhận | ok | Stage | Phiếu | Revision |
|---|---|---|---:|---:|
| Token a đã bị b thay | false | method | 4 | 0 |
| Token b hiện tại | true | crop | 2 | 1 |
| Lặp token b | false | crop | 2 | 1 |
| Token crop sau hủy | false | crop | 2 | 1 |

UI có thể dựng lại hoặc nhận callback muộn. Controller phải kiểm tra quyền chuyển trạng thái; khóa nút chỉ hỗ trợ trải nghiệm.

**Bài 3.**

Catalog gốc có 21 trạng thái, 20 cạnh, 8 trạng thái kết thúc và 4 ending ID. Hai method tạo hai trạng thái cuối khác phiếu/công nhưng có thể cùng crop/disposition, do đó cùng ending ID.

`stranded=0` chỉ áp dụng cho đồ thị logic được khai báo. Nó không chứng minh va chạm, đường đi, scene hoặc UI thực tế.

Giới hạn 5 trả `{status:"UNKNOWN",reached:5,stranded:null}`. Không được tính là hoàn tất. Dòng báo cáo có thể ghi “COMPLETE trong catalog greenhouse-choices-v1, 21 trạng thái logic; chưa kiểm engine hoặc người chơi”.

**Bài 4.**

Trước chuỗi bốn bước, hai lượt đã kết thúc nên album có `["bloom:archive","herb:gift"]`; preferences là 200/false.

| Bước | Album | Cỡ chữ | reducedMotion | Stage | Phiếu |
|---|---|---:|---|---|---:|
| Reset hồ sơ chưa xác nhận | Hai ID giữ nguyên | 200 | false | ended | 0 |
| Load S | Chỉ `herb:gift` | 200 | false | ended | 3 |
| Replay có xác nhận | Chỉ `herb:gift` | 200 | false | method | 4 |
| Hồ sơ mới có xác nhận | Rỗng | 125 | true | method | 4 |

Load thay album từ snapshot, không merge. Epoch runtime đổi khi load/reset nhưng không phải một phần của dữ liệu tiến trình được khôi phục.

**Bài 5.**

A–E bị từ chối. A sai công thức phiếu; B vượt công của bồn mưa; C phá quan hệ stage/disposition/ending/revision; D sai phiên bản nội dung; E sai tập field root.

F được nhận vì album hợp lệ, chưa có ending hiện tại để đòi hỏi thêm. Validator chỉ kiểm cấu trúc và nhất quán đã định nghĩa, không chứng minh nguồn gốc lịch sử. Không nên diễn giải việc nhận F thành xác thực thành tích.

Load sai không được thay run hay profile. Controller tính và kiểm trước khi công bố.

**Bài 6.**

Sau shelter còn 1 phiếu, không crop nào giá 2 khả dụng. Trạng thái tới được nhưng không thể kết thúc theo luật bài, nên là softlock.

Hạ một crop xuống 1 đủ tạo ít nhất một đường kết thúc từ shelter. Nó chưa cho phép cả hai crop nếu crop còn lại vẫn giá 2.

Tăng ngân sách đầu lên 5 là một cách cho cả hai crop giá 2 đi với shelter, nhưng làm thay kinh tế của mọi method, công thức validator, save compatibility và preview. Cho hoàn tác/refund method cũng có thể phục hồi nhưng cần cạnh quay lại, giao dịch hoàn trả và kiểm thử không nhân phiếu. Không được coi refund đã tồn tại khi đề chưa khai báo.

Bộ kiểm tra nên duyệt mọi trạng thái tới được và reverse reachability từ mọi ending; nếu vượt budget thì trả UNKNOWN. Với yêu cầu “mọi tổ hợp method–crop”, còn cần báo phủ tổ hợp, vì chỉ hết softlock chưa chứng minh mọi kết hợp đều khả dụng.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một lựa chọn hội tụ về cùng căn phòng vẫn có thể có ý nghĩa?
2. Vì sao UI không nên tự trừ chi phí khi người chơi mở preview?
3. Biến nào cần thêm vào khóa duyệt nếu album mở khóa một crop mới?
4. Vì sao dùng hai cờ gifted và archived không phù hợp luật dùng toàn bộ lô?
5. Khác biệt giữa reset lượt và nạp snapshot cũ trong ví dụ là gì?
6. Token epoch/revision của controller có phải cơ chế xác thực thành tích không?
7. Từ số liệu 4 ending ID có được khẳng định người chơi có 4 trải nghiệm cảm nhận khác nhau không?
8. Khi bộ duyệt chưa hoàn tất, cần báo điều gì thay vì “không có lỗi”?

<details>
<summary>Gợi ý đối chiếu câu tự kiểm tra</summary>

1. Cách chơi, tài nguyên, người nhận, trạng thái hoặc hồi đáp vẫn khác nhau. Quan trọng là khác biệt đúng lời hứa và người chơi có thể nhận ra.
2. Preview là so sánh tạm thời. Chi phí chỉ được áp dụng sau khi controller chấp nhận; làm trước gây thay đổi một phần và lỗi hoàn trả.
3. Cần thêm trạng thái album hoặc một biểu diễn tương đương đủ quyết định điều kiện mở khóa. Không còn được loại nó vì “chỉ để xem”.
4. Hai cờ có thể cùng đúng và không biểu diễn được việc toàn bộ lô đã đi về một nơi. Dùng disposition đơn hoặc mô hình lượng có tổng được bảo toàn.
5. Reset lượt dựng initialRun và giữ profile. Load thay run và profile bằng snapshot được chấp nhận; có thể quay về album cũ theo policy bài.
6. Không. Nó tránh callback cũ/replaced trong controller cục bộ. Người gọi có thể cung cấp DTO nhất quán; nguồn quyền hạn khác nằm ngoài mô hình.
7. Không. Nó chỉ là số ID nội dung có thể tới. Khác biệt cảm nhận cần build, nội dung và phản hồi thực tế, cùng dữ kiện người chơi phù hợp.
8. Báo UNKNOWN, giới hạn đã dùng và phạm vi đã khảo sát; không đưa unknown vào tập đã xác nhận hợp lệ.

</details>

## Checklist nghiệm thu

- [ ] Mỗi quyết định quan trọng có ID ổn định và hợp đồng chi phí/điều kiện rõ.
- [ ] Nhãn nêu phần dùng hết, khóa phương án và thời điểm không thể đổi.
- [ ] Preview và hủy không làm thay đổi snapshot gameplay.
- [ ] Controller kiểm lại điều kiện khi xác nhận, không chỉ dựa vào nút đang bật.
- [ ] Các phương án loại trừ không thể đồng thời tồn tại trong state hợp lệ.
- [ ] Tài nguyên và hệ quả được công bố cùng một lần trong mô hình.
- [ ] Đoạn kết, state kết thúc và số chuỗi thao tác được đếm riêng.
- [ ] Hội tụ vẫn có hồi đáp cho các quyết định mà game đã hứa nhớ.
- [ ] Chơi lại, load, chọn chương và tạo hồ sơ mới có bảng reset riêng.
- [ ] Tùy chọn sử dụng được giữ hoặc reset đúng phạm vi đã báo.
- [ ] Callback/token trước reset, load và rebind không đổi lượt mới.
- [ ] Bộ duyệt phân biệt witness, phủ ending, mọi trạng thái phục hồi được và UNKNOWN.
- [ ] Save được kiểm cả kiểu và quan hệ ngữ nghĩa, không âm thầm đổi quyết định.
- [ ] Có ca engine về world/story/UI cùng khớp sau load.
- [ ] Không gọi assertion số học là chứng nhận trải nghiệm, khả năng tiếp cận hoặc độ hấp dẫn.
- [ ] Có cách ra khỏi màn kết hoặc không chơi lại mà không bị gây áp lực.

## Tài liệu tham khảo

Các nguồn dưới đây được mở kiểm tra khi biên soạn. Chúng hỗ trợ công cụ hoặc giới hạn được dẫn, không xác nhận catalog nhà kính, 21 đỉnh, 151 kiểm tra hay các chính sách reset tự thiết kế trong bài.

1. [inkle — Writing with ink](https://github.com/inkle/ink/blob/master/Documentation/WritingWithInk.md): lựa chọn, điều kiện, biến và tổ chức luồng hội tụ. Đường master có thể thay đổi; khóa phiên bản khi tích hợp.
2. [inkle — Running your ink](https://github.com/inkle/ink/blob/master/Documentation/RunningYourInk.md): biên runtime truyện, lựa chọn và trạng thái; không tự thay thế state thế giới của game.
3. [Godot 4.5 — Saving games](https://docs.godotengine.org/en/4.5/tutorials/io/saving_games.html): lựa chọn thông tin cần lưu và khôi phục đối tượng.
4. [Godot 4.5 — RandomNumberGenerator](https://docs.godotengine.org/en/4.5/classes/class_randomnumbergenerator.html): seed/state và giới hạn phụ thuộc thuật toán triển khai.
5. [Godot 4.5 — UndoRedo](https://docs.godotengine.org/en/4.5/classes/class_undoredo.html): thao tác làm/hoàn tác được đăng ký; không phải bộ quay ngược toàn game tự động.
6. [Unity 6.0 — Serialization rules](https://docs.unity.com/en-us/engine/6000.0/manual/programming-environment/code-reload-serialization/script-serialization/rules): kiểu trường, tham chiếu và giới hạn khi ánh xạ state sang dữ liệu engine.
7. [Xbox XAG 108 — Difficulty options](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-108-difficulty-options): lựa chọn mức thử thách và hỗ trợ theo nhiều chiều; cần đánh giá trong sản phẩm thật.
