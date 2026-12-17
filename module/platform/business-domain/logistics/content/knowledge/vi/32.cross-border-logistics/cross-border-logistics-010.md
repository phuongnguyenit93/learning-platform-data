# Thực hành tra soát đơn bị giữ tại điểm thông quan nhưng hệ thống vẫn báo đang giao

> **Trọng tâm bài học:** Tra soát nhãn “đang giao” bằng định danh từng kiện, nhật ký sự kiện và bằng chứng bàn giao, thay vì lấy nhãn của toàn đơn làm sự thật vật lý. **Nguyên tắc cốt lõi:** Chỉ đổi trạng thái trong đúng phạm vi và theo bằng chứng có thẩm quyền; sửa dữ liệu dẫn xuất phải giữ dấu vết, không tạo lần giao hoặc dịch chuyển COD để che mâu thuẫn.

## Mục tiêu học tập

- Phân biệt đơn hàng, kiện hàng, vận đơn theo chặng và lần giao khi đối chiếu một phản ánh sai trạng thái.
- Dựng hai trục thời gian xảy ra và tiếp nhận để xử lý sự kiện đến muộn, quét trùng và đồng bộ sau mất kết nối.
- Lập hồ sơ tra soát nêu trạng thái từng kiện, bên giữ, bằng chứng căn cứ, điều chưa xác minh và người xử lý tiếp.
- Thiết kế quy tắc tổng hợp đơn tách kiện, điều kiện giao thành công và cách ghi nhận giao một phần mà không thu sai COD.
- Viết tiêu chí nghiệm thu cho sửa trạng thái dẫn xuất, ngoại lệ bằng chứng và lệch tiền thu hộ, bao gồm kiểm tra lại các kênh khách hàng.

## Bối cảnh và giới hạn của bài thực hành

Một nhãn “đang giao” có thể khiến người nhận chờ tài xế, trong khi kiện thực tế còn nằm tại điểm thông quan. Sai lệch này không chỉ là lỗi hiển thị: nó có thể kích hoạt thông báo sai, tính sai thời gian giao, ghi nhận lần giao không tồn tại và làm lệch đối soát thu hộ.

Bài học tập trung vào cách người phân tích nghiệp vụ logistics xác định **kiện nào đang ở đâu, ai đang giữ, bằng chứng nào cho phép đổi trạng thái và cần sửa quy tắc nào để lỗi không lặp lại**. Kiến thức BA nền tảng không được trình bày lại. Đầu ra cần đạt là một hồ sơ tra soát có thể dùng để điều phối vận hành và viết tiêu chí nghiệm thu.

Toàn bộ mã, thời gian, số tiền và quy ước dưới đây là dữ liệu giả lập phục vụ học tập. Hàng hóa chỉ gồm bìa hồ sơ nhựa thông thường, không nguy hiểm và không thuộc nhóm cần xử lý đặc biệt trong tình huống. Việc tra cứu, theo dõi và trao đổi dữ liệu diễn ra trong phạm vi được ủy quyền. Bài học không hướng dẫn thủ tục pháp lý, không xác định điều kiện thông quan thực tế và không cho phép chuyển hàng qua bước kiểm soát bắt buộc.

## 1. Tách đúng đối tượng trước khi đọc trạng thái

Trong luồng xuyên biên giới, một đơn mua hàng không nhất thiết tương ứng với một kiện, một vận đơn hay một lần giao.

| Đối tượng | Ý nghĩa trong bài | Không được suy ra chỉ từ đối tượng này |
|---|---|---|
| Đơn hàng | Cam kết thương mại với khách; chứa hai nhóm hàng được đóng thành hai kiện | Hai kiện cùng vị trí hoặc cùng được phép giao |
| Kiện hàng | Đơn vị vật lý được quét mã và bàn giao; mỗi kiện có định danh riêng | Một lần quét của kiện khác áp dụng cho kiện này |
| Vận đơn | Bản ghi dịch vụ vận chuyển, liên kết kiện với bên vận chuyển và chặng có hiệu lực | Một mã ở chặng quốc tế luôn là mã của chặng giao cuối |
| Chặng vận chuyển | Phạm vi trách nhiệm của một bên trong hành trình | Kết thúc chặng quốc tế đồng nghĩa đã giao cho người nhận |
| Lần giao | Một lần thực hiện giao đến người nhận, có mã lần giao, kết quả và bằng chứng | Tạo tuyến hoặc xếp kế hoạch đã là một lần giao thực tế |
| Hồ sơ thông quan | Liên kết các kiện và chứng từ liên quan đến việc xử lý ở điểm thông quan | Mọi kiện cùng đơn thương mại dùng chung một quyết định xử lý |

Trong hệ thống thực tế, quan hệ giữa kiện và vận đơn có thể phức tạp hơn. Khi đổi nhãn hoặc chuyển đối tác, phải giữ lịch sử ánh xạ theo chặng và khoảng hiệu lực. Không dùng riêng `order_id` để ghép sự kiện vào tất cả kiện thuộc đơn.

Một hồ sơ tra soát nên mở từ đơn khách phản ánh, sau đó đi xuống từng kiện, vận đơn, chặng và lần giao. Chiều ngược lại cũng cần kiểm tra: một mã quét lạ có đang bị gắn nhầm vào đơn của khách hay không.

## 2. Đề bài: hai kiện, một nhãn “đang giao” sai

### 2.1. Phạm vi dữ liệu và thời điểm chốt

Ảnh chụp dữ liệu được chốt lúc **11:00 ngày 18/08/2026, múi giờ UTC+07:00**. Mọi thời gian trong đề đều theo múi giờ này; khi tích hợp phải giữ cả độ lệch múi giờ. Chỉ được kết luận từ dữ liệu có sẵn đến mốc chốt, không giả định một sự kiện thông quan trong tương lai.

Đơn `DH-XB-260818-041` gồm hai kiện độc lập về xử lý vận chuyển:

| Thuộc tính | Kiện `K-041-A` | Kiện `K-041-B` |
|---|---|---|
| Hàng hóa | Bìa hồ sơ nhựa, nhóm hàng A | Bìa hồ sơ nhựa, nhóm hàng B |
| Vận đơn quốc tế | `QT-041-A` | `QT-041-B` |
| Mã hồ sơ xử lý tại điểm thông quan | `HS-041-A` | `HS-041-B` |
| Vận đơn chặng giao cuối | Chưa phát sinh | `GN-041-B` |
| COD phân bổ phải thu khi giao thành công | 360.000 đồng | 240.000 đồng |
| Đơn vị đang chịu trách nhiệm theo biên bản bàn giao gần nhất | Đối tác xử lý tại điểm thông quan | Đối tác giao cuối sau biên bản `BG-041-B` |

Tổng COD của đơn là **600.000 đồng**. Trong tình huống này, hợp đồng cho phép giao từng kiện, thu đúng phần COD của kiện giao thành công; không cho phép thu toàn bộ 600.000 đồng ở lần giao một kiện. Đây là quy ước riêng của đề, không phải quy tắc chung cho mọi dịch vụ. COD không bao gồm phí hay nghĩa vụ thông quan.

Lúc 10:30, khách phản ánh trang theo dõi hiển thị “Đang giao” cho cả đơn lẫn hai kiện nhưng không tìm thấy thông tin tài xế của kiện A. Bộ phận chăm sóc khách hàng chưa hứa thời điểm giao mới.

### 2.2. Nhật ký sự kiện gốc

`occurred_at` là lúc nghiệp vụ xảy ra tại nguồn. `received_at` là lúc nền tảng nhận được sự kiện. “Nguồn điểm thông quan” dưới đây là đầu mối đối tác được phân quyền cung cấp trạng thái vận hành; không phải mọi sự kiện của nguồn này đều là quyết định thông quan.

| ID nguồn | Kiện / vận đơn trong payload | Sự kiện | occurred_at | received_at | Bằng chứng hoặc ghi chú |
|---|---|---|---|---|---|
| `CQ-801` | A / `QT-041-A` | `ARRIVED_CHECKPOINT` | 08:40 | 08:41 | Quét nhập khu vực xử lý |
| `CQ-802` | B / `QT-041-B` | `ARRIVED_CHECKPOINT` | 08:42 | 08:43 | Quét nhập khu vực xử lý |
| `CQ-803` | A / `QT-041-A` | `REVIEW_STARTED` | 08:50 | 10:45 | Gói tin đến muộn, không phải thông báo giải phóng |
| `CQ-804` | A / `QT-041-A` | `CUSTOMS_HOLD` | 09:05 | 09:07 | Lý do nội bộ H01: chờ đối chiếu chứng từ; tham chiếu `HS-041-A` |
| `CQ-805` | A / `QT-041-A` | `CUSTODY_CONFIRMED` | 09:08 | 10:50 | Thiết bị mất kết nối rồi đồng bộ; xác nhận kiện còn tại vị trí `CT-02` |
| `CQ-806` | B / `QT-041-B` | `CUSTOMS_RELEASED` | 09:10 | 09:12 | Tham chiếu xử lý `HS-041-B`; nguồn đúng thẩm quyền nghiệp vụ trong đề |
| `GN-901` | B / `GN-041-B` | `HANDOVER_ACCEPTED` | 09:40 | 09:42 | Bảng kê `BG-041-B`, hai bên xác nhận; chỉ có kiện B |
| `GN-902` | B / `GN-041-B` | `ROUTE_ASSIGNED` | 10:00 | 10:01 | Tuyến `T-B17`; chưa phải khởi hành giao |
| `GN-903` | B / `GN-041-B` | `OUT_FOR_DELIVERY` | 10:20 | 10:21 | Mã lần giao `LG-041-B-01`, quét xuất giao của kiện B |
| `GN-903` | B / `GN-041-B` | `OUT_FOR_DELIVERY` | 10:20 | 10:25 | Bản gửi lại cùng ID và cùng nội dung |

Các sự kiện `CQ-*` thuộc cùng nguồn điểm thông quan; các sự kiện `GN-*` thuộc cùng nguồn giao cuối. Payload `GN-903` có cả `order_id = DH-XB-260818-041` và `parcel_id = K-041-B`, không có kiện A.

Tại mốc chốt:

- Không có sự kiện giải phóng hoặc đính chính giữ kiện A.
- Không có biên bản bàn giao kiện A sang đơn vị giao cuối.
- Không có lần giao nào của kiện A.
- Chưa có bằng chứng giao hàng (POD) cho cả hai kiện.
- Sổ theo dõi thu hộ ghi nhận tiền đã thu là 0 đồng cho mỗi kiện; chưa có tiền thu hộ nào được nộp về.

### 2.3. Dữ liệu dẫn xuất đang sai

Nhật ký xử lý lúc 10:21 có một bản ghi:

```text
input_event: GN-903
input_parcel_id: K-041-B
projection_scope_used: order_id
matched_parcels: K-041-A, K-041-B
updated_parcel_rows: 2
written_label: OUT_FOR_DELIVERY
```

Dòng này là dấu vết xử lý phục vụ bài tập, không phải một sự kiện vật lý mới. Màn hình vận hành và trang khách hàng đều đọc bảng trạng thái dẫn xuất bị cập nhật theo phạm vi đơn. Sự kiện quét gốc của kiện A chưa bị sửa hoặc xóa.

### 2.4. Các câu hỏi hồ sơ phải giải quyết

Sản phẩm mẫu ở mục 6 và các quy tắc liên quan phải giải quyết đủ các yêu cầu sau. Đây là phạm vi của hồ sơ mẫu; các bài thực hành độc lập được đặt riêng ở cuối bài.

1. Lập trạng thái đúng của từng kiện và của toàn đơn tại 11:00. Tách vị trí, bên giữ, tình trạng thông quan, giao cuối và COD.
2. Chỉ ra sự kiện hoặc tài liệu chứng minh từng kết luận. Đánh dấu điều gì chưa thể khẳng định.
3. Phân loại nguyên nhân chính và các yếu tố dễ làm sai kết luận. Không quy lỗi cho thiết bị mất mạng nếu dữ liệu không chứng minh điều đó.
4. Viết phương án ngăn thông báo sai, sửa dữ liệu dẫn xuất và phân công trách nhiệm tra soát. Giữ nguyên sự kiện gốc.
5. Viết tiêu chí nghiệm thu cho lỗi ghép phạm vi đơn, quét trùng, sự kiện đến muộn, mất kết nối và thiếu POD.
6. Xử lý nhánh giả định độc lập: kiện B giao thành công và thu 240.000 đồng thì đơn được gọi là gì? Nếu bảng kê lại ghi thu 600.000 đồng thì cần làm gì?

## 3. Cách tra soát có thể áp dụng tại bàn vận hành

Sơ đồ dưới đây mô tả luồng xử lý hồ sơ, không phải lệnh di chuyển kiện qua điểm kiểm soát. Nhánh chưa đủ bằng chứng phải để mở, không ép thành một kết quả giao nhận.

```mermaid
flowchart TD
    A["Tiếp nhận phản ánh và giữ ảnh chụp nhãn sai"] --> B["Khóa định danh kiện, vận đơn và chặng"]
    B --> C["Dựng thời gian xảy ra và thời gian nhận"]
    C --> D{"Bằng chứng đủ và nhất quán?"}
    D -->|Chưa đủ hoặc mâu thuẫn| E["Mở ngoại lệ và giao đầu mối xác minh"]
    E --> C
    D -->|Đủ cho kết luận hiện tại| F["Chốt từng chiều trạng thái của từng kiện"]
    F --> G["Duyệt sửa dữ liệu dẫn xuất và nhãn tổng hợp"]
    G --> H["Kiểm tra lại màn hình, thông báo, lần giao và COD"]
    H --> I{"Nhận lại sự kiện có tái tạo lỗi?"}
    I -->|Có| G
    I -->|Không| J["Đóng lỗi dữ liệu, giữ riêng việc vận hành còn chờ"]
```

### Bước 1: ghi nhận đúng lời phản ánh và chặn tác động tiếp diễn

Ghi thời điểm phản ánh, ảnh chụp nhãn sai, mã đơn, mã kiện khách đang hỏi và kênh đã gửi thông báo. Không yêu cầu khách cung cấp lại chứng từ mà hệ thống đã có và người xử lý được phép truy cập.

Nếu có quyền thao tác phù hợp, bộ phận vận hành có thể tạm dừng các thông báo khẳng định “kiện A đang đến” xuất phát từ nhãn nghi sai. Việc này không được ngăn đối tác tiếp tục gửi sự kiện thật. Không đổi kiện A thành “giao thất bại”, không tạo một lần giao bù và không gắn lỗi cho khách để làm sạch bảng theo dõi.

Trước khi sửa, giữ ảnh chụp và phiên bản dữ liệu dẫn xuất. Việc giảm tác động cho khách và việc điều tra nguyên nhân có thể chạy song song.

### Bước 2: khóa phạm vi định danh

Đối chiếu mã trên phản ánh với danh sách kiện thuộc đơn, các vận đơn theo chặng và lịch sử đổi mã. Với mỗi sự kiện, cần trả lời được:

- Sự kiện áp dụng cho một kiện hay cả danh sách kiện được nêu rõ?
- Vận đơn trong payload thuộc chặng nào, có hiệu lực tại thời điểm sự kiện không?
- Bảng kê bàn giao có liệt kê đúng kiện hay chỉ ghi tổng số kiện?
- Nếu sự kiện chỉ có mã đơn, có đủ thông tin để phân giải duy nhất xuống kiện không?

Nếu chưa xác định được kiện, đưa sự kiện vào hàng chờ xác minh và hiển thị tình trạng chưa xác nhận; không rải sự kiện xuống mọi kiện. Một quy tắc dùng được cho đơn một kiện có thể trở thành lỗi ngay khi người bán tách kiện.

### Bước 3: dựng hai trục thời gian

Sắp xếp sự kiện theo lúc nghiệp vụ xảy ra để hiểu hành trình; đồng thời xem lúc nhận để hiểu vì sao màn hình đã hiển thị như vậy tại một thời điểm cụ thể.

`CQ-803` xuất hiện trong hệ thống lúc 10:45 nhưng diễn ra lúc 08:50. Nó không được làm mất lệnh giữ đã có lúc 09:05. `CQ-805` đến lúc 10:50 do thiết bị mất kết nối, xác nhận nơi giữ vào 09:08, không chứng minh vị trí vật lý đúng từng phút đến 11:00. Ở mốc chốt, vị trí được báo cáo gần nhất của A là `CT-02`; cần kiểm tra độ mới theo yêu cầu vận hành nếu muốn điều phối tiếp.

Không chỉ chọn sự kiện có `received_at` mới nhất. Cũng không chỉ chọn `occurred_at` lớn nhất rồi bỏ qua loại nghiệp vụ, quyền phát sự kiện, sai lệch đồng hồ và bằng chứng. Hai sự kiện xung đột có cùng thời gian vẫn cần kiểm tra quan hệ nhân quả hoặc số thứ tự do nguồn cung cấp, nếu có.

### Bước 4: đối chiếu bằng chứng theo từng câu hỏi

| Câu hỏi cần trả lời | Bằng chứng cần ưu tiên | Điều bằng chứng đó không tự chứng minh |
|---|---|---|
| Kiện nào bị giữ để xử lý? | Sự kiện giữ đúng hồ sơ, đúng kiện và đúng nguồn nghiệp vụ | Vị trí vật lý hiện tại nếu thông tin đã cũ |
| Ai đang chịu trách nhiệm giữ kiện? | Biên bản bàn giao nhận, quét tiếp nhận và xác nhận của bên giữ | Kiện đã được phép giao cho người nhận |
| Kiện được phép đi tiếp chưa? | Sự kiện giải phóng hoặc đính chính hợp lệ áp dụng đúng kiện/hồ sơ | Đã xuất kho giao cuối hoặc đã giao thành công |
| Đã khởi hành giao chưa? | Quét xuất giao gắn đúng kiện, đúng chặng và mã lần giao | Người nhận đã nhận hoặc đã trả COD |
| Đã giao thành công chưa? | Kết quả lần giao và POD đáp ứng quy định dịch vụ | Tiền đã nộp về hoặc đã đối soát xong |
| Đã thu và bàn giao COD bao nhiêu? | Ghi nhận thu tiền, bảng kê nộp tiền và đối soát | Có thể bỏ qua POD hoặc thay đổi trạng thái thông quan |

Không có một nguồn luôn đúng cho mọi trường dữ liệu. Đối tác giao cuối là nguồn của quét xuất giao; đầu mối được phân quyền xử lý thông quan là nguồn xác nhận nghiệp vụ thông quan. Khi hai bên đưa ra bằng chứng vật lý trái nhau cho cùng một kiện, mở ngoại lệ để kiểm tra định danh và bàn giao thay vì âm thầm cho một nguồn thắng.

### Bước 5: tách sự thật vật lý, điều kiện đi tiếp và nhãn khách hàng

Một mô hình làm việc tối thiểu gồm các chiều độc lập:

```text
Kiện
  ├─ tình trạng xử lý thông quan
  ├─ bên giữ và vị trí được báo cáo gần nhất
  ├─ chặng vận chuyển hiện hành
  ├─ lần giao hiện hành và kết quả
  ├─ tiền phải thu / đã thu / đã nộp / đã đối soát
  └─ cờ ngoại lệ và mức độ xác minh

Đơn hàng = tổng hợp có quy tắc từ các kiện, không sao chép một kiện đại diện.
```

Không ép mọi chiều vào một cột trạng thái rồi ghi đè lẫn nhau. “Có vị trí quét mới” không xóa trạng thái chờ đối chiếu. “Có số tiền thu” không tự tạo POD. Ngược lại, trạng thái giữ trong dữ liệu cũng không được dùng để phủ nhận một bằng chứng giao thực tế mâu thuẫn: cần xử lý ngoại lệ, điều tra và ghi đính chính có thẩm quyền.

### Bước 6: chốt phương án và đầu mối chịu trách nhiệm

| Hạng mục | Đầu mối thực hiện | Đầu ra cần lưu |
|---|---|---|
| Xác minh trạng thái hồ sơ A và thông tin còn thiếu | Vận hành xuyên biên giới với đầu mối được ủy quyền | Kết quả xác nhận, thời điểm và tham chiếu; không tự bịa ngày được đi tiếp |
| Xác minh quyền giữ và vị trí được báo cáo | Đơn vị giữ kiện / điều phối bàn giao | Biên bản hoặc xác nhận gắn đúng kiện |
| Khoanh lỗi cập nhật sai phạm vi | Nhóm tích hợp và hệ thống vận hành | Danh sách sự kiện và bản ghi dẫn xuất bị ảnh hưởng |
| Duyệt sửa trạng thái dẫn xuất | Người có quyền điều chỉnh vận hành | Trạng thái trước/sau, lý do, người duyệt, sự kiện căn cứ |
| Sửa nhãn và thông báo khách | Chăm sóc khách hàng | Nội dung đính chính đúng mức độ chắc chắn, kênh và thời gian gửi |
| Kiểm tra lệch tiền nếu phát sinh | Bộ phận thu hộ / đối soát | Khoản chênh lệch, số tiền xác minh, người đang giữ tiền |

Có thể đặt mục tiêu nội bộ giả lập: phân loại trong 15 phút sau tiếp nhận, yêu cầu xác minh được giao đúng đầu mối trong 30 phút, cập nhật khách khi có thay đổi hoặc đến mốc hẹn đã thống nhất. Các mốc này phải được cấu hình theo hợp đồng dịch vụ thực tế; không phải thời hạn xử lý của cơ quan thông quan và không phải lời hứa giải phóng kiện.

## 4. Quy tắc chuyển trạng thái cần đặc tả

### 4.1. Trạng thái thông quan không bị ghi đè bởi quét thông thường

| Trạng thái / điều kiện hiện có | Sự kiện mới | Xử lý nghiệp vụ |
|---|---|---|
| Chưa tới điểm xử lý | Quét đến đúng kiện | Ghi nhận đã đến; không tự ghi “đã thông quan” |
| Đang xem xét | Sự kiện giữ đúng hồ sơ, đúng nguồn | Chuyển sang chờ xử lý, lưu lý do và điều kiện cần xác minh |
| Đang bị giữ | Quét kiểm kê hoặc xác nhận nơi giữ | Cập nhật bằng chứng vị trí; vẫn giữ trạng thái chờ xử lý |
| Đang bị giữ | Đã tải lên/chuyển tiếp chứng từ | Ghi nhận tiến độ bổ sung, chưa tự giải phóng |
| Đang bị giữ | Sự kiện giải phóng hoặc đính chính hợp lệ, đúng phạm vi | Cập nhật điều kiện đi tiếp, lưu liên kết sự kiện căn cứ |
| Đang bị giữ | Quét xuất giao cho cùng kiện, chưa có căn cứ đi tiếp | Đánh cờ mâu thuẫn, kiểm tra định danh/bàn giao; không tự xóa trạng thái giữ |
| Bất kỳ | Sự kiện chỉ có mã đơn nhiều kiện, không có phạm vi rõ | Chờ phân giải; không cập nhật hàng loạt các kiện |

Nếu sau khi giải phóng lại phát sinh một sự kiện giữ mới có hiệu lực, phải đánh giá theo chuỗi nghiệp vụ mới. Không thiết kế “đã giải phóng” như một trạng thái vĩnh viễn không thể có ngoại lệ.

### 4.2. Phân biệt kế hoạch giao, đang giao và kết quả giao

`ROUTE_ASSIGNED` chỉ cho biết có kế hoạch tuyến. `OUT_FOR_DELIVERY` cần gắn đúng kiện và một lần giao thực tế theo quy ước dịch vụ. Lần giao mới không được tự sinh vì một sự kiện cũ gửi lại.

Giao thành công cần kết quả lần giao và POD hợp lệ theo thỏa thuận, ví dụ thời điểm, danh tính/quan hệ người nhận ở mức được phép thu thập, và bằng chứng xác nhận nhận hàng. Không mặc định ảnh vị trí hay chữ ký rỗng là đủ. Thiếu POD phải đi vào luồng “chờ xác minh kết quả giao”, không dùng thu tiền hoặc quét xuất giao để lấp chỗ trống.

Nếu có giao thất bại thật, giữ riêng mã lần giao, lý do, bằng chứng và phương án tiếp theo. “Chờ thông quan” không phải một lần giao thất bại và không được tính vào số lần tài xế đã thử giao.

### 4.3. Tổng hợp trạng thái đơn nhiều kiện

Với dữ liệu đã xác minh và không có mâu thuẫn chưa xử lý, có thể dùng quy tắc sau trong phạm vi bài:

- Hai kiện cùng chờ xử lý tại điểm thông quan: nhãn tổng hợp nêu chờ xử lý; có thể hiện từng lý do ở mức phù hợp với khách.
- Một kiện chờ xử lý, một kiện đang giao: nhãn “Đơn tách kiện: 1 kiện đang giao, 1 kiện chờ xử lý tại điểm thông quan”.
- Một kiện giao thành công, một kiện chờ xử lý: nhãn “Đã giao một phần”, kèm trạng thái kiện còn lại.
- Chỉ khi mọi kiện thuộc phạm vi cam kết đã giao và đủ bằng chứng mới ghi đơn “Đã giao toàn bộ”.

Nếu có kiện bị hủy hoặc hoàn, phải tổng hợp theo quy tắc hủy/hoàn của dịch vụ, không lấy số kiện còn lại để làm như toàn bộ đơn ban đầu đã giao. Nhãn đơn và chi tiết kiện phải nhất quán; không để nhãn chung hứa giao toàn bộ hôm nay trong khi phần chi tiết còn đang giữ một kiện.

### 4.4. Quét trùng, đến muộn và mất kết nối

Đặc tả sự kiện nên có nguồn, ID sự kiện, phiên bản, mã kiện, vận đơn, chặng, loại sự kiện, thời điểm xảy ra, thời điểm nhận và tham chiếu bằng chứng. Các thông tin nhạy cảm trong bằng chứng chỉ cho người có quyền xem.

- **Gửi lại cùng sự kiện:** dùng khóa chống trùng theo nguồn và ID; nếu có phiên bản thì xử lý theo hợp đồng phiên bản. `GN-903` đến lần hai không tạo thêm lần giao, không tăng bộ đếm và không gửi lại thông báo.
- **Cùng ID nhưng nội dung khác:** không bỏ qua âm thầm và cũng không chấp nhận bản đến sau đè bản cũ. Xác minh đây là phiên bản đính chính hợp lệ hay lỗi dữ liệu.
- **Hai quét độc lập gần nhau:** không coi là trùng chỉ vì cùng mã kiện và cùng phút. Có thể là hai điểm kiểm soát khác nhau.
- **Đến muộn:** bổ sung vào lịch sử và đánh giá lại trạng thái theo chuỗi nghiệp vụ. Sự kiện xem xét trước lệnh giữ không khiến kiện quay về “đang xem xét”.
- **Mất kết nối:** giữ thời điểm xảy ra tại thiết bị và thời điểm đồng bộ riêng; kiểm tra độ tin cậy đồng hồ. Không hứa trạng thái thời gian thực trong khoảng chưa có dữ liệu.
- **Thiếu thứ tự đáng tin cậy:** gắn ngoại lệ và yêu cầu xác minh khi kết luận ảnh hưởng bàn giao hoặc giao hàng; không chọn thứ tự một cách tùy tiện.

Từ góc độ vận hành, công nghệ cần giúp nhìn rõ “đã xảy ra lúc nào” và “được biết lúc nào”, không chỉ làm màn hình cập nhật nhanh hơn.

## 5. Kế hoạch khắc phục không làm mất dấu vết

Với dữ liệu đề bài, các bước sửa được đề xuất như sau:

1. Ghi nhận phạm vi chắc chắn bị ảnh hưởng: đơn `DH-XB-260818-041` và hai bản ghi trạng thái kiện đã bị nhánh xử lý `GN-903` chạm tới. Không giả định mọi đơn xuyên biên giới đều sai; dùng cùng dấu vết xử lý để xác định có cần mở rộng kiểm tra hay không.
2. Tạm ngăn việc tiếp tục sao chép sự kiện giao cuối theo `order_id` xuống toàn bộ kiện. Không chặn sự kiện hợp lệ của kiện B.
3. Dựng lại trạng thái kiện A từ chuỗi sự kiện gốc đã xác minh. Giữ lý do H01, hồ sơ `HS-041-A`, bên giữ và vị trí được báo cáo gần nhất. Không thêm một sự kiện giả “giữ lại lần nữa” để che lỗi hiển thị.
4. Giữ trạng thái đang giao của kiện B theo `GN-903` và lần giao `LG-041-B-01`; bản gửi lại không tạo thay đổi nghiệp vụ.
5. Tính lại nhãn đơn và các bản đọc phục vụ màn hình vận hành, trang theo dõi, thông báo. Lưu ai duyệt điều chỉnh, lý do, thời điểm và sự kiện căn cứ.
6. Kiểm tra kết quả ở tất cả các kênh bị ảnh hưởng, kể cả bản nhớ tạm và tác vụ thông báo đang chờ. Không coi sửa một màn hình là đã sửa toàn bộ trải nghiệm.
7. Liên hệ đầu mối được ủy quyền để xác minh trạng thái A và nhu cầu bổ sung chứng từ nếu có. Chỉ nêu ngày giao mới khi có căn cứ điều phối phù hợp.
8. Theo dõi kiện A đến khi có căn cứ đi tiếp và bàn giao thật. Đóng lỗi trạng thái không đồng nghĩa hồ sơ thông quan đã hoàn tất.

Không chỉnh sửa trực tiếp nhật ký quét, POD hoặc số tiền thu để làm dữ liệu khớp với nhãn mong muốn. Nếu sự kiện gốc sai, xử lý bằng bản đính chính có liên kết, người chịu trách nhiệm và lý do; bản gốc vẫn truy vết được theo chính sách lưu trữ.

## 6. Sản phẩm mẫu: hồ sơ tra soát đầu-cuối

Với đầu vào và mốc chốt ở mục 2, hồ sơ mẫu đi từ phản ánh của khách đến kết luận có bằng chứng, phương án sửa, đầu mối tiếp nhận và điều kiện nghiệm thu. Điểm kết thúc là **đóng được lỗi dữ liệu sau khi kiểm tra đạt**, không phải tự giả định kiện A đã được giải phóng. Các bảng trạng thái, bản ghi `TS-041`, quy tắc ở mục 4–5 và tiêu chí ở mục 8 hợp thành bộ đầu ra để vận hành và nhóm hệ thống dùng chung.

### 6.1. Trạng thái tại mốc 11:00

| Nội dung | Kiện A | Kiện B |
|---|---|---|
| Tình trạng thông quan đã ghi nhận | Chờ đối chiếu chứng từ, chưa có căn cứ giải phóng | Đã có căn cứ giải phóng áp dụng cho B |
| Vị trí / bên giữ được báo cáo gần nhất | `CT-02` theo xác nhận lúc 09:08; đối tác điểm thông quan chịu trách nhiệm theo hồ sơ | Đã bàn giao cho đối tác giao cuối theo `BG-041-B`, đang trong lần giao được xác nhận |
| Trạng thái giao cuối | Chưa bàn giao sang giao cuối, chưa có lần giao | Đang giao, `LG-041-B-01` |
| Giao thành công | Chưa có | Chưa có POD nên chưa được xác nhận thành công |
| COD phải thu | 360.000 đồng | 240.000 đồng |
| COD đã thu / đã nộp | 0 / 0 đồng | 0 / 0 đồng |

Bằng chứng vị trí không phải theo dõi liên tục. Không suy ra tọa độ hiện thời của A hoặc vị trí cụ thể của tài xế B từ dữ liệu không có trong đề.

Nhãn phù hợp của toàn đơn là **“Đơn tách kiện: 1 kiện đang giao, 1 kiện chờ xử lý tại điểm thông quan”**. Tổng phải thu vẫn là 600.000 đồng; tổng đã thu và đã nộp đều là 0 đồng. Chưa có kiện nào được xác nhận đã giao thành công.

### 6.2. Nguyên nhân và yếu tố gây nhiễu

**Nguyên nhân trực tiếp đã có bằng chứng:** bộ dựng trạng thái dùng phạm vi `order_id` của `GN-903` và cập nhật hai kiện, mặc dù payload chỉ định kiện B. Đây là lỗi lan trạng thái từ một kiện sang các kiện cùng đơn.

Dữ liệu đề chưa chứng minh vì sao quy tắc đó được thiết kế hoặc triển khai như vậy. Cần kiểm tra yêu cầu ban đầu, cấu hình ánh xạ và phạm vi triển khai trước khi kết luận lỗi do cá nhân hay nhóm cụ thể.

Các yếu tố khác có trong đề nhưng không phải nguyên nhân trực tiếp đã chứng minh:

- `GN-903` gửi lại là rủi ro tạo trùng, nhưng nhãn sai đã được ghi từ lần nhận đầu lúc 10:21.
- `CQ-803` đến muộn có thể gây lùi trạng thái nếu hệ thống sắp theo thời điểm nhận, nhưng nó không phải lệnh xuất giao.
- `CQ-805` đồng bộ sau mất mạng giải thích độ trễ bằng chứng vị trí, không giải thích việc gắn mã lần giao B sang A.
- Không có POD nên không được dùng chữ “đã giao”, nhưng thiếu POD không phủ nhận trạng thái “đang giao” hợp lệ của B.

### 6.3. Bản ghi tra soát mẫu

```text
Mã hồ sơ: TS-041
Mốc dữ liệu: 11:00, 18/08/2026, UTC+07:00
Phạm vi: DH-XB-260818-041; K-041-A; K-041-B

Sai lệch: Nhãn OUT_FOR_DELIVERY đã bị lan từ kiện B sang kiện A.
Căn cứ: GN-903 chỉ có parcel_id K-041-B; dấu vết xử lý cập nhật 2 dòng.
A: Giữ để đối chiếu theo CQ-804; chưa có căn cứ giải phóng/bàn giao giao cuối.
B: Đang giao theo GN-903, LG-041-B-01; chưa có POD.
Tiền: Phải thu A 360.000; B 240.000; đã thu 0; đã nộp 0.

Cần sửa: Bản dựng trạng thái của A và nhãn tổng hợp đơn; kiểm tra các kênh đọc.
Không sửa: Sự kiện gốc, lần giao hợp lệ của B, phân bổ COD.
Còn chờ: Xác minh tình trạng mới của A và yêu cầu chứng từ nếu có.
Chủ sở hữu: Điều phối xuyên biên giới; nhóm tích hợp xử lý lỗi phạm vi.
Điều kiện đóng lỗi dữ liệu: Readback đúng các kiện, không tái lan trạng thái khi nhận lại sự kiện.
Điều kiện đóng tra soát vận hành: Có xác nhận và phương án xử lý tiếp theo, đã thông tin cho khách.
```

Thông báo ngắn có thể dự thảo cho khách, sau khi người có trách nhiệm xác nhận nội dung:

> Đơn của anh/chị được chia thành 2 kiện. Kiện B đang được giao; kiện A vẫn chờ đối chiếu chứng từ tại điểm thông quan. Trạng thái trước đó đã hiển thị nhầm cả hai kiện là đang giao. Bên vận chuyển đang xác minh bước tiếp theo cho kiện A; hiện chưa có thời điểm giao mới được xác nhận.

Không đính kèm toàn bộ hồ sơ hoặc dữ liệu nội bộ cho khách. Chỉ nêu thông tin người nhận được phép biết và cần biết về đơn của mình.

### 6.4. Vì sao chọn thiết kế này và khi nào phải dừng kết luận

1. **Định danh đến kiện trước khi tổng hợp đơn:** `GN-903` chỉ cập nhật B, rồi nhãn đơn được tính lại từ A và B. Thiết kế này giữ đúng phạm vi của bằng chứng, không làm kiện A có một hành trình giao cuối chưa từng xảy ra.
2. **Tách điều kiện đi tiếp, bên giữ và kết quả giao:** `CQ-804` trả lời tình trạng xử lý A; `CQ-805` cung cấp vị trí được báo cáo; `GN-903` chứng minh lần giao B đã bắt đầu. Tách các chiều giúp một quét kiểm kê không vô tình xóa trạng thái giữ, và tiền thu không thay cho POD.
3. **Sửa bản dẫn xuất có dấu vết thay vì sửa sự kiện gốc:** người duyệt lưu trạng thái trước/sau và căn cứ; nhóm hệ thống dựng lại cùng bộ sự kiện để kiểm tra tính ổn định. Nhờ vậy có thể giải thích cả nhãn sai đã thấy lúc 10:30 lẫn kết luận đúng tại 11:00.
4. **Tách đóng lỗi dữ liệu khỏi đóng nghĩa vụ vận hành:** kiểm tra đạt cho phép kết thúc phần sửa nhãn; hồ sơ A vẫn có người chịu trách nhiệm cập nhật. Cách này tránh biến một màn hình đã đúng thành bằng chứng giả rằng hàng đã đi tiếp.

**Nhánh ngoại lệ của hồ sơ mẫu:** nếu sau đó nhận một quét xuất giao ghi đúng mã A nhưng vẫn thiếu căn cứ đi tiếp và bàn giao, không tự đổi A sang đang giao. Lưu cả hai bằng chứng, đánh cờ mâu thuẫn, giao điều phối kiểm tra định danh và chuỗi bàn giao với bên được ủy quyền; chỉ điều chỉnh sau kết luận có căn cứ. Trong lúc chờ, nhãn khách hàng nêu đang xác minh, không hứa A đang đến và không tạo lần giao bù. Nhánh này không thay đổi kết luận của ảnh chụp lúc 11:00.

## 7. Nhánh giả định: giao một phần và lệch COD

Các nhánh dưới đây là bài mở rộng độc lập với ảnh chụp lúc 11:00, không được cộng thêm vào kết luận của đề chính.

### Nhánh A: kiện B giao thành công, thu đúng 240.000 đồng

Giả sử sau mốc chốt, lần giao `LG-041-B-01` có POD hợp lệ và ghi nhận đã thu 240.000 đồng. Kiện A vẫn chờ đối chiếu.

Kết quả:

- Kiện B: giao thành công; phải thu 240.000 đồng, đã thu 240.000 đồng.
- Kiện A: vẫn chờ xử lý; phải thu 360.000 đồng, đã thu 0 đồng.
- Đơn: “Đã giao một phần”, còn một kiện chờ xử lý.
- Tổng đã thu: 240.000 đồng; số còn phải thu theo đơn: 360.000 đồng.
- Tiền đã nộp và đã đối soát chưa được suy ra. Nếu chưa có bằng chứng nộp tiền, không đánh dấu “đã nộp đủ” chỉ vì tài xế đã thu đủ phần B.

### Nhánh B: bảng kê ghi nhận 600.000 đồng ở kiện B

Giả sử B có POD nhưng bảng kê thu hộ ghi 600.000 đồng. So với phần được phép thu của B, chênh lệch là:

```text
600.000 - 240.000 = 360.000 đồng vượt phần COD của kiện B
```

Đây mới là chênh lệch giữa số ghi trên bảng kê và nghĩa vụ thu của kiện B. Chưa được khẳng định đã thu thực tế vượt 360.000 đồng nếu chưa đối chiếu bằng chứng thu tiền.

Cần mở ngoại lệ đối soát: kiểm tra tài xế thực thu bao nhiêu, người nhận đã trả bao nhiêu, dữ liệu thiết bị và biên nhận có trùng hay nhập sai không, ai đang giữ khoản tiền nào. Không tự chuyển 360.000 đồng sang A để làm hết công nợ, vì hợp đồng đề không cho thu trước phần A tại lần giao B.

Nếu xác minh chỉ là nhập sai, tạo điều chỉnh có dấu vết theo quyền được cấp. Nếu đã thu thừa thực tế, chuyển sang quy trình xử lý và hoàn khoản thừa được phê duyệt, kèm thông tin rõ cho người nhận. B có thể vẫn là giao thành công nếu POD hợp lệ, nhưng có ngoại lệ tài chính chưa đóng. Không đổi A thành đã giao để khớp tiền và không đóng đối soát đơn khi sai lệch chưa được giải quyết.

## 8. Tiêu chí nghiệm thu gắn với bằng chứng vận hành

Mỗi kiểm thử cần kiểm tra cả lịch sử sự kiện, trạng thái kiện, nhãn đơn, số lần giao, thông báo và tiền thu hộ; không chỉ kiểm tra một dòng trạng thái trên giao diện.

| Mã | Cho trước / khi | Kết quả cần nghiệm thu |
|---|---|---|
| AC-01 | Đơn có A đang giữ và B đủ điều kiện đi tiếp; nhận `GN-903` chỉ định B | Chỉ B chuyển sang đang giao; A vẫn chờ xử lý. Nhãn đơn nêu hai trạng thái; không tạo vận đơn hoặc lần giao cho A |
| AC-02 | Nhận lại `GN-903` cùng nguồn, ID và nội dung | Không thêm lần giao, không tăng số kiện đang giao, không gửi trùng thông báo, không thay COD |
| AC-03 | Sau khi đã nhận lệnh giữ 09:05, nhận `REVIEW_STARTED` xảy ra 08:50 | Lịch sử bổ sung sự kiện cũ; trạng thái giữ vẫn có hiệu lực, không lùi về đang xem xét |
| AC-04 | Nhận xác nhận nơi giữ xảy ra 09:08 nhưng đồng bộ 10:50 | Hiển thị riêng thời điểm xảy ra và thời điểm nhận; cập nhật vị trí được báo cáo, không xóa trạng thái giữ và không tạo lần giao |
| AC-05 | Nhận giải phóng chỉ tham chiếu `HS-041-B` | Chỉ B thay đổi điều kiện thông quan; A không được giải phóng theo |
| AC-06 | Tạo tuyến cho B nhưng chưa quét xuất giao | B ở bước kế hoạch giao theo quy ước, chưa thông báo đã khởi hành giao |
| AC-07 | Có quét xuất giao B nhưng chưa có POD | B đang giao; không ghi đã giao thành công và không tự ghi đã thu COD |
| AC-08 | B có POD hợp lệ và thu 240.000 đồng, A chưa giao | Đơn đã giao một phần; tổng đã thu 240.000 đồng, còn phải thu 360.000 đồng; trạng thái nộp tiền theo bằng chứng riêng |
| AC-09 | B có POD, bảng kê ghi thu 600.000 đồng | Mở ngoại lệ chênh 360.000 đồng so với nghĩa vụ B; không tự chuyển tiền sang A, không đóng đối soát |
| AC-10 | Sự kiện xuất giao chỉ có mã đơn hai kiện, không phân giải được kiện | Không rải sang A/B; đưa vào chờ xác minh, có người nhận xử lý và thông tin chưa chắc chắn |
| AC-11 | Nhận quét xuất giao đúng mã A trong khi lệnh giữ vẫn hiệu lực, chưa có căn cứ đi tiếp | Đánh cờ mâu thuẫn, giữ bằng chứng hai bên; không tự giải phóng, không phát thông báo chắc chắn kiện A đang đến |
| AC-12 | Cùng nguồn và ID nhưng payload đổi từ B sang A, không có phiên bản đính chính hợp lệ | Ghi ngoại lệ dữ liệu, không đè sự kiện cũ hoặc xử lý như gửi lại vô hại |
| AC-13 | Dựng lại trạng thái từ cùng bộ sự kiện sau khi sửa lỗi | A/B và nhãn tổng hợp đúng như tự đối chiếu; số lần giao và số tiền không thay đổi khi dựng lại nhiều lần |
| AC-14 | Sửa xong bản trạng thái vận hành nhưng trang khách vẫn đọc nhãn cũ | Chưa đạt nghiệm thu; cần làm nhất quán các kênh bị ảnh hưởng và xử lý thông báo sai đang chờ |
| AC-15 | Người dùng không có quyền điều chỉnh yêu cầu sửa trạng thái hoặc xem chứng từ nhạy cảm | Không thực hiện sửa/xem vượt quyền; ghi nhận yêu cầu theo luồng phê duyệt, không làm mất nhật ký |

Bộ dữ liệu kiểm thử phải có cả đơn một kiện và nhiều kiện. Nếu chỉ chạy lại với đơn một kiện, lỗi chọn phạm vi `order_id` có thể bị che khuất vì số dòng cập nhật vẫn bằng một.

## 9. Đóng tra soát và theo dõi chất lượng

Cần phân biệt ba việc có thể hoàn thành vào các thời điểm khác nhau:

1. **Đóng sai lệch hiển thị:** các kênh đã phản ánh đúng từng kiện và tổng hợp đơn; nhận lại sự kiện không tái tạo lỗi.
2. **Đóng ngoại lệ vận hành:** đã xác minh trạng thái thật, giao trách nhiệm xử lý tiếp và cập nhật khách. Việc tiếp tục chờ xử lý có thể còn là hồ sơ theo dõi riêng, không được biến mất khỏi danh sách công việc.
3. **Đóng nghĩa vụ giao nhận và tài chính:** mọi kiện có kết quả cuối phù hợp, POD đầy đủ khi giao thành công, tiền thu/nộp/đối soát được giải quyết. Sửa màn hình không đủ điều kiện đóng bước này.

Các chỉ số hữu ích gồm số kiện có trạng thái giao mâu thuẫn với điều kiện đi tiếp chưa được giải quyết, thời gian từ phát hiện đến xác nhận đầu mối, số thông báo sai thực sự đã gửi và số hồ sơ phải mở lại. Khi đo, dùng kiện để tránh che mất lỗi trong đơn tách kiện; có thể tổng hợp thêm theo đơn để thấy ảnh hưởng tới khách.

Dùng mốc dữ liệu đã biết để tính thời gian xử lý sự cố. Không quy toàn bộ thời gian chờ chứng từ thành chậm giao của tài xế, cũng không loại khỏi chỉ số chỉ bằng cách chuyển nhãn sang một trạng thái khác.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Nhận sự kiện B rồi gán “đang giao” cho mọi kiện cùng đơn | Ghép theo `order_id` làm A có hành trình và thông báo không có thật | Sai: cập nhật A/B từ `GN-903`. Đúng: phân giải theo kiện và vận đơn có hiệu lực, chỉ cập nhật B rồi tổng hợp đơn |
| Chọn bản tin nhận sau cùng làm trạng thái hiện tại | Nhầm thời điểm nhận với chuỗi nghiệp vụ; `CQ-803` đến muộn có thể xóa lệnh giữ mới hơn về nghiệp vụ | Lưu hai thời điểm; đặt sự kiện vào chuỗi đúng ngữ nghĩa, giữ hiệu lực `CQ-804` và mở ngoại lệ nếu thứ tự không đáng tin |
| Xem gói gửi lại là một lần giao mới | Không chống trùng theo nguồn và ID làm tăng số lần thử giao, gửi lặp thông báo | `GN-903` cùng nội dung chỉ có một tác động; nếu cùng ID nhưng đổi nội dung thì xác minh đính chính, không bỏ qua như bản trùng |
| Dùng quét kiểm kê hoặc việc đã nộp chứng từ làm bằng chứng được đi tiếp | Nhầm tiến độ xử lý với căn cứ giải phóng; gây điều phối và cam kết giao sai | Giữ trạng thái chờ xử lý của A; chỉ đổi điều kiện đi tiếp từ sự kiện giải phóng/đính chính đúng quyền, đúng hồ sơ |
| Gọi B “đã giao” vì đang trên tuyến hoặc có dòng tiền | Lẫn kế hoạch, xuất giao, POD và thu tiền; có thể đóng đơn khi khách chưa nhận | Yêu cầu kết quả lần giao và POD hợp lệ; thiếu bằng chứng thì chờ xác minh, không tạo POD để khớp số tiền |
| Chuyển phần COD vượt của B sang A để tổng đơn hết nợ | Che chênh lệch và vi phạm quy ước chỉ thu theo kiện giao trong đề | So 600.000 với nghĩa vụ B 240.000; mở ngoại lệ 360.000, xác minh thực thu và xử lý điều chỉnh/hoàn theo phê duyệt, không ghi A đã giao |
| Sửa nhãn trên màn hình vận hành rồi xóa dấu vết để đóng hồ sơ | Trang khách, thông báo chờ gửi hoặc lần dựng lại có thể tái xuất hiện lỗi; không còn căn cứ giải thích | Giữ sự kiện gốc, lưu người duyệt/lý do/trước-sau, kiểm tra lại mọi kênh bị ảnh hưởng và nhận lại sự kiện trước khi đóng lỗi dữ liệu |

## Bài thực hành

Mỗi bài dưới đây là **một tình huống độc lập**, dùng hàng văn phòng phẩm thông thường, không nguy hiểm. Các mã và mốc dữ liệu riêng không bổ sung vào hồ sơ `TS-041`; chỉ dùng theo dõi được ủy quyền và không bỏ qua bước kiểm soát bắt buộc.

### Bài 1. Ghép đúng phạm vi và xác định trách nhiệm

Đơn `DH-P1` có hai kiện `P1-A`, `P1-B`, được phép giao tách kiện. Lúc 14:00 cùng ngày, A có lệnh giữ `H-A` hiệu lực từ 12:00 và xác nhận bên giữ tại điểm xử lý lúc 12:05, chưa có giải phóng. B đã được giải phóng, có bảng kê nhận `BG-B` lúc 12:30 và quét xuất giao `X-B` lúc 13:00, lần giao `LG-B-01`. `X-B` chỉ có mã B. Chưa có POD; COD đã thu của cả hai bằng 0.

**Đầu ra:** lập bảng A/B gồm điều kiện đi tiếp, bên chịu trách nhiệm, trạng thái giao cuối và bằng chứng; viết một nhãn đơn phù hợp và nêu hai kết luận không được suy ra.

### Bài 2. Sự kiện đến muộn và bản gửi lại

Kiện `P2-C` có các sự kiện cùng ngày, cùng múi giờ: `E1 REVIEW_STARTED` xảy ra 08:00, nhận 10:20; `E2 CUSTOMS_HOLD` xảy ra 08:30, nhận 08:31; `E3 CUSTODY_CONFIRMED` xảy ra 08:40 tại `CT-07`, nhận 10:25 do mất kết nối. Sau đó nhận lại `E3` cùng nguồn, cùng ID, cùng nội dung lúc 10:28. Không có giải phóng, không có bàn giao giao cuối; đồng hồ nguồn đã được xác minh cho các mốc này.

**Đầu ra:** sắp thứ tự nghiệp vụ, kết luận tại 10:30, chỉ ra số sự kiện nghiệp vụ duy nhất và số bản tin đã nhận. Viết hai tiêu chí nghiệm thu cho đồng bộ muộn và bản gửi lại, gồm điều không được thay đổi.

### Bài 3. Giao một phần nhưng bảng kê vượt nghĩa vụ

Đơn `DH-P3` có kiện D phải thu 180.000 đồng và E phải thu 120.000 đồng. Hợp đồng bài chỉ cho thu phần kiện đã giao. E vẫn chờ xử lý tại điểm thông quan, đã thu 0. D có POD hợp lệ và biên nhận người nhận trả 180.000 đồng. Bảng kê tài xế lại ghi D đã thu 300.000 đồng; chưa có bằng chứng nộp tiền. Không có khoản phí khác trong tình huống.

**Đầu ra:** xác định trạng thái đơn, tính chênh lệch bảng kê D so với nghĩa vụ D, tách số tiền có bằng chứng thu khỏi số đang tranh lệch, và lập ba bước xử lý mà không chuyển tiền sang E hoặc tự kết luận đã thu thừa thực tế.

### Bài 4. Thiết kế xử lý bằng chứng mâu thuẫn

Đơn một kiện `DH-P4`, kiện `P4-F`, đang bị giữ theo `H-F` đúng nguồn lúc 09:00. Lúc 11:00 nền tảng nhận `X-F` từ đối tác giao cuối, ghi xuất giao lúc 10:30, đúng mã F và lần giao `LG-F-01`; chưa có sự kiện giải phóng hoặc biên bản bàn giao. Nhật ký nguồn phải được giữ nguyên. Nhóm vận hành chưa biết đây là ghép nhầm mã hay thiếu bằng chứng. Trang khách đang chuẩn bị gửi thông báo “hàng đang đến”.

**Đầu ra:** thiết kế bảng quyết định tối thiểu ba dòng cho: chưa đủ bằng chứng; xác minh ghép nhầm mã; xác minh còn thiếu bản tin hợp lệ trong chuỗi đi tiếp/bàn giao. Nêu trạng thái hiển thị, người xử lý, bằng chứng cần có và điều kiện đóng lỗi. Viết hai tiêu chí nghiệm thu, một cho ngăn thông báo sai và một cho kiểm tra lại sau điều chỉnh được duyệt.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** A còn chờ xử lý theo `H-A`, bên giữ là đầu mối điểm xử lý theo xác nhận 12:05; chưa có bàn giao giao cuối hay lần giao. B đủ căn cứ đi tiếp, trách nhiệm đã sang đối tác giao cuối theo `BG-B`, đang giao theo `X-B` và `LG-B-01`. Nhãn đơn: “Đơn tách kiện: 1 kiện đang giao, 1 kiện chờ xử lý tại điểm thông quan”. Không suy ra A đang giao từ sự kiện B, và không suy ra B đã giao/đã thu tiền khi chưa có POD hoặc bằng chứng thu. Tách phạm vi giúp nhãn chung không làm sai trách nhiệm của từng kiện.

**Bài 2.** Thứ tự nghiệp vụ là E1 lúc 08:00 → E2 lúc 08:30 → E3 lúc 08:40. Có 3 sự kiện duy nhất nhưng 4 bản tin đã nhận; bản gửi lại E3 không có tác động nghiệp vụ mới. Tại 10:30 C vẫn chờ xử lý; vị trí được báo cáo gần nhất là `CT-07` lúc 08:40, không phải xác nhận vị trí tức thời lúc 10:30. Tiêu chí 1: khi đồng bộ E1/E3 muộn, lịch sử giữ cả hai mốc thời gian, lệnh giữ E2 không bị xóa và không tạo lần giao. Tiêu chí 2: khi nhận lại E3, không thêm chuyển trạng thái, không gửi lặp thông báo, không thay trách nhiệm giữ hoặc COD. Lý do là nhận muộn và nhận lặp không tạo căn cứ giải phóng mới.

**Bài 3.** Đơn đã giao một phần vì D đủ POD còn E chưa giao. Bảng kê D vượt nghĩa vụ D `300.000 − 180.000 = 120.000 đồng`; đây là chênh lệch ghi nhận, không mặc nhiên là tiền đã thu thừa. Bằng chứng hiện có xác nhận người nhận trả 180.000; bảng kê khai 300.000 cần xác minh, chưa có căn cứ đã nộp tiền. Ba bước: (1) mở ngoại lệ liên kết nghĩa vụ, POD, biên nhận và bảng kê D; (2) đối chiếu tài xế, ghi nhận thiết bị và bên trả tiền qua đầu mối được ủy quyền để xác định thực thu/người giữ tiền; (3) nếu nhập sai thì điều chỉnh có duyệt và dấu vết, nếu xác minh có thu thừa thì xử lý khoản thừa theo quy trình được phê duyệt rồi đối soát lại. Không gán 120.000 cho E vì đề không cho thu trước; không đóng ngoại lệ tài chính chỉ vì tổng trên bảng kê bằng tổng COD đơn.

**Bài 4.** Một bảng quyết định đạt yêu cầu có thể là:

| Điều kiện | Hiển thị và hành động | Đầu mối / bằng chứng / điều kiện đóng |
|---|---|---|
| Chưa xác minh được xung đột `H-F` và `X-F` | Giữ thông tin chờ xử lý kèm cờ đang xác minh; ngăn thông báo chắc chắn hàng đang đến, không xóa hai sự kiện | Điều phối nhận hồ sơ, kiểm tra định danh và yêu cầu căn cứ đi tiếp/bàn giao; chưa đóng khi còn xung đột |
| Xác minh `X-F` bị ghép nhầm mã bằng tài liệu có trách nhiệm xác nhận | Điều chỉnh ánh xạ và bản dẫn xuất theo phê duyệt, trả F về tình trạng đúng; không tạo sự kiện giải phóng giả | Nhóm tích hợp phối hợp vận hành, lưu đính chính liên kết bản gốc; đóng lỗi sau khi dựng lại và kiểm tra các kênh không tái lan sai |
| Xác minh nguồn thiếu bản tin, sau đó nhận đủ căn cứ đi tiếp và bàn giao hợp lệ đúng F, đúng chuỗi thời gian | Đánh giá lại toàn chuỗi rồi mới xác nhận tình trạng giao cuối, không bỏ qua quyền phát sự kiện hoặc tạo POD | Điều phối và đối tác được ủy quyền đối chiếu tham chiếu/hiệu lực; đóng xung đột khi chuỗi nhất quán, không đồng nghĩa đã giao thành công |

Tiêu chí 1: khi chỉ có H-F và X-F như đề, hệ thống phải ghi ngoại lệ và không gửi lời khẳng định “hàng đang đến”; không sửa gốc để giải xung đột. Tiêu chí 2: khi điều chỉnh được duyệt và dựng lại, trạng thái kiện, nhãn đơn và các thông báo chờ phải cùng dựa trên kết luận đã xác minh; nhận lại bản tin cũ không tái sinh lỗi, số lần giao và COD không tự tăng. Hai tiêu chí kiểm tra cả tác động khách hàng lẫn khả năng giữ kết quả sửa ổn định.

</details>

## Câu hỏi tự kiểm tra

1. Tại sao mã đơn có trong payload vẫn không đủ để áp dụng sự kiện cho mọi kiện của đơn?
2. Một quét xác nhận bên giữ mới nhận có tự cho phép xóa lệnh giữ trước đó không? Vì sao?
3. “Đang giao” và “đã giao thành công” khác nhau ở loại bằng chứng nào trong bài?
4. Hai bản tin cùng mã kiện và cùng phút có chắc là quét trùng không? Cần kiểm tra gì trước?
5. Vì sao cần tách tiền đã thu, đã nộp và đã đối soát ngay cả khi một kiện có POD hợp lệ?
6. Điều gì còn phải theo dõi sau khi lỗi hiển thị đã được sửa và kiểm tra đạt?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Mã đơn cho biết quan hệ tổng hợp, không xác định tập kiện bị tác động. Phải dùng mã kiện, vận đơn theo chặng và phạm vi được nêu rõ, vì các kiện có thể đang ở những bước khác nhau.
2. Không. Xác nhận bên giữ hoặc vị trí chỉ bổ sung thông tin về việc giữ kiện; thay đổi điều kiện đi tiếp cần căn cứ giải phóng/đính chính đúng quyền và đúng phạm vi. Bản tin đến mới không tự có ngữ nghĩa đó.
3. “Đang giao” dựa vào quét xuất giao đúng kiện, đúng chặng và lần giao trong chuỗi đủ điều kiện; “đã giao thành công” cần kết quả giao và POD hợp lệ theo dịch vụ. Có tuyến hoặc có dòng tiền không thay thế POD.
4. Không chắc. Cần kiểm tra nguồn, ID, nội dung/phiên bản và ý nghĩa từng điểm kiểm soát; hai quét độc lập có thể xảy ra gần nhau. Chỉ gộp bản gửi lại theo hợp đồng chống trùng, còn cùng ID khác nội dung phải xác minh.
5. POD chứng minh kết quả nhận hàng, không chứng minh dòng tiền đã chuyển qua các bên. Phân tách ba khoản giúp biết ai đang giữ tiền và phát hiện thiếu nộp hoặc lệch bảng kê thay vì đóng nghĩa vụ quá sớm.
6. Vẫn theo dõi tình trạng xử lý thực của kiện còn chờ, trách nhiệm cập nhật khách và ngoại lệ tài chính nếu có. Lỗi hiển thị có thể đóng trước khi hàng được đi tiếp hoặc toàn bộ nghĩa vụ giao nhận, thu hộ hoàn tất.

</details>

## Checklist nghiệm thu

- [ ] Mỗi sự kiện đã phân giải tới đúng kiện, vận đơn theo chặng và phạm vi hiệu lực; bản tin không rõ phạm vi được đưa vào chờ xác minh.
- [ ] Hồ sơ lưu riêng thời điểm xảy ra và tiếp nhận, không dùng bản đến sau để tùy tiện xóa lệnh giữ có hiệu lực.
- [ ] Mỗi kết luận về bên giữ, vị trí, điều kiện đi tiếp và lần giao có tham chiếu bằng chứng; thông tin vị trí nêu rõ thời điểm được báo cáo.
- [ ] Chỉ căn cứ giải phóng hoặc đính chính hợp lệ mới đổi điều kiện đi tiếp; quét kiểm kê hay nộp chứng từ không tự mở bước giao cuối.
- [ ] Quét xuất giao chỉ đổi đúng kiện; có tuyến chưa bị gọi là đã khởi hành, và chưa có POD không bị gọi là giao thành công.
- [ ] Nhận lại cùng sự kiện không tạo thêm lần giao, thông báo hoặc tác động COD; cùng ID khác nội dung có nhánh xác minh riêng.
- [ ] Nhãn đơn phản ánh đầy đủ giao một phần và kiện còn chờ, không lấy trạng thái của một kiện làm đại diện cho toàn đơn.
- [ ] COD của từng kiện được so với nghĩa vụ được phép thu; tiền đã thu, đã nộp, đã đối soát và khoản tranh lệch được tách rõ.
- [ ] Điều chỉnh có người duyệt, lý do, trạng thái trước/sau và sự kiện căn cứ; không sửa hoặc xóa nhật ký gốc để che lỗi.
- [ ] Màn hình vận hành, trang khách, bản nhớ tạm và thông báo chờ đã được kiểm tra lại; dựng lại/nhận lại sự kiện không tái tạo sai lệch.
- [ ] Hồ sơ còn chờ có chủ sở hữu và mốc cập nhật được thống nhất, không hứa thời điểm giao mới khi chưa có căn cứ.
- [ ] Chứng từ, POD và dữ liệu thu hộ chỉ được xem/chia sẻ theo quyền; đóng lỗi dữ liệu không tự đóng xử lý thông quan hay nghĩa vụ tài chính.

## Kết luận

Tra soát đúng bắt đầu từ định danh kiện và chuỗi bằng chứng, không bắt đầu bằng việc chọn nhãn đẹp hơn. Trong tình huống này, kiện A vẫn chờ đối chiếu tại điểm thông quan; chỉ kiện B có căn cứ đang giao. Quy tắc cốt lõi là **sự kiện áp dụng cho đúng phạm vi, bàn giao làm rõ trách nhiệm, POD chứng minh kết quả giao và bảng kê chứng minh dòng tiền**. Mỗi loại bằng chứng giải quyết một câu hỏi riêng; không được dùng loại này để thay cho loại khác.

## Tài liệu tham khảo

Các liên kết dẫn tới trang gốc chính thức để tra tên chuẩn/chuyên mục, không suy diễn chúng thành quy định xử lý một lô hàng cụ thể. Quy tắc nhãn đơn, phân bổ COD và mã sự kiện trong bài là quy ước của tình huống, không phải mã chuẩn bắt buộc của các tổ chức dưới đây.

1. [GS1 — EPCIS và Core Business Vocabulary (CBV)](https://www.gs1.org/)  
   Tra nhóm tiêu chuẩn EPCIS/CBV về chia sẻ dữ liệu sự kiện và ngữ nghĩa nghiệp vụ để rà cách mô tả đối tượng, địa điểm, thời gian và bước xử lý trong nhật ký truy vết.
2. [World Customs Organization — WCO Data Model](https://www.wcoomd.org/)  
   Tra mô hình dữ liệu và nhóm thông tin dùng trong trao đổi dữ liệu xuyên biên giới để phân biệt định danh lô/kiện, hồ sơ và vai trò các bên; không dùng mô hình dữ liệu để tự kết luận đã được thông quan.
3. [Universal Postal Union — Postal supply chain và Customs](https://www.upu.int/)  
   Tra tài liệu về chuỗi cung ứng bưu chính, trao đổi dữ liệu và phối hợp với hải quan; dùng làm đối chiếu phạm vi trao đổi khi có chặng bưu chính, không áp mã hay quy tắc bưu chính cho mọi đối tác giao nhận.
