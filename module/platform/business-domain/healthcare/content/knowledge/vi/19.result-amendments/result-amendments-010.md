# Thực hành sửa báo cáo giả lập sau khi người bệnh đã tải bản đầu

> **Trọng tâm bài học:** Đối chiếu chuỗi phiên bản đã được cung cấp với lịch sử tiếp cận, quyền theo thời điểm và phần theo dõi còn mở sau khi bản đầu đã được tải. **Nguyên tắc cốt lõi:** Một bản mới được phát hành không xóa lịch sử bản cũ, không tự gia hạn quyền và không chứng minh người nhận đã tiếp cận đúng bản thay thế.

## Mục tiêu học tập

- Phân biệt hồ sơ người bệnh, lịch hẹn, lượt khám, chỉ định, dòng báo cáo, phiên bản và bản sao trong đúng chuỗi của ca.
- Lập bảng trạng thái tại ba mốc, tách ứng viên, phê duyệt, phát hành và bằng chứng tiếp cận đúng phiên bản.
- Kiểm chứng phạm vi quyền của từng vai trò tại thời điểm liên quan mà không sử dụng nội dung báo cáo mờ.
- Đối chiếu 500.000 đồng của ca chính theo hai bên chịu phí và tách riêng nhánh hủy, hoàn của thẻ độc lập.
- Viết kết luận có giới hạn bằng chứng, chỉ ra điều kiện đóng phần theo dõi và điều chưa thể khẳng định về bản sao V1.

## 1. Bài toán: có bản mới không có nghĩa là bản cũ đã biến mất

Trong quy trình trả kết quả của một cơ sở y tế, một báo cáo có thể đã được phát hành và người bệnh đã tải về trước khi xuất hiện yêu cầu điều chỉnh. Khi đó, chỉ xác định được bản hiện hành trong hệ thống chưa đủ để kết thúc công việc. Cần giữ được chuỗi phiên bản, biết bản nào đã từng được cung cấp, ai được phép tiếp cận bản mới và bằng chứng nào cho thấy quy trình thông tin đã hoàn thành.

Bài thực hành này chỉ phân tích **vòng đời hành chính của một báo cáo hoàn toàn giả lập**. Mọi khối nội dung báo cáo đều là dữ liệu mờ, không đọc, không diễn giải và không thay đổi trong bài. “Sửa báo cáo” ở đây là lập hồ sơ tình huống điều chỉnh và đối chiếu quan hệ giữa các phiên bản đã được bộ đề cung cấp. Bài không mô tả cách sửa nội dung chuyên môn, không cung cấp công cụ sửa báo cáo, không đánh giá kết quả, không hướng dẫn chẩn đoán hoặc điều trị.

Toàn bộ mã, khoản tiền và thời điểm dưới đây là dữ liệu học tập. Các nhãn bản sao, phiếu và bằng chứng chỉ tồn tại trên bảng bài tập, không phải liên kết hoặc tài liệu dùng ngoài đời. Không mở hệ thống thật, không tạo đường dẫn tải, không gửi thông báo và không liên hệ người bệnh hay bên thứ ba. Các sự kiện “nhận thông tin”, “mở bản mới” được coi là dữ kiện do người hướng dẫn cấp, không phải hành động cần thực hiện.

### Kết quả cần nộp

Người học nộp một bộ hồ sơ trên giấy hoặc bảng bài tập gồm:

1. Bảng phân biệt các đối tượng và quan hệ của ca.
2. Dòng thời gian phát hành, tải bản đầu, đề nghị điều chỉnh và phê duyệt.
3. Bảng chuỗi phiên bản, không chứa nội dung báo cáo.
4. Bảng đối chiếu quyền tiếp cận và các sự kiện thông tin giả lập.
5. Kết luận trạng thái ca cùng phần việc còn mở, nếu có.

Không nộp báo cáo y tế được “sửa”, mẫu chữ ký, hướng dẫn thao tác hệ thống hoặc thông điệp có thể dùng để liên hệ thật.

## 2. Nhận diện đúng đối tượng trước khi xử lý tình huống

Các đối tượng trong bài có liên quan nhưng không thể thay thế cho nhau:

| Đối tượng | Ý nghĩa trong bài | Điều không được suy ra |
|---|---|---|
| Hồ sơ người bệnh `HS-019` | Danh tính giả lập để liên kết hoạt động | Có quyền tải mọi báo cáo chỉ vì biết mã hồ sơ |
| Lịch hẹn `LH-019` | Một kế hoạch đến cơ sở | Lịch hẹn chính là lượt khám hoặc chính là chỉ định |
| Lượt khám `LK-019` | Một lần tiếp nhận giả lập đã phát sinh | Mọi dịch vụ trong lượt khám có cùng báo cáo |
| Chỉ định `CD-019-A` | Yêu cầu dịch vụ hành chính mà báo cáo của ca gắn vào | Điều chỉnh báo cáo làm phát sinh một chỉ định mới |
| Dòng báo cáo `BC-019` | Định danh xuyên suốt của báo cáo trong bài | Đây là một bản nội dung có thể ghi đè tùy ý |
| Phiên bản `BC-019/V1`, `BC-019/V2` | Hai bản phát hành thuộc cùng dòng báo cáo | Bản được tạo muộn hơn đương nhiên được phép phát hành |
| Bản sao `BS-019-01` | Bản V1 đã tải ra ngoài phạm vi quản lý của bài | Hệ thống có thể lấy lại hoặc sửa bản sao này |
| Ca điều chỉnh `DC-019` | Hồ sơ lý do, quyết định, quan hệ phiên bản và bằng chứng theo dõi | Đây là một phiên bản báo cáo hoặc một yêu cầu thu phí |

Tên hiển thị giống nhau không đủ để kết luận hai hồ sơ là một người. Số thứ tự phiên bản không đủ để kết luận một bản đã được phát hành. Một sự kiện tải về không đủ để kết luận người nhận đã đọc và hiểu. Các phân biệt này quyết định chất lượng phân tích, không chỉ cách đặt tên trường.

## 3. Bộ dữ kiện ca chính

### 3.1. Danh tính và quyền giả lập

| Mã vai trò | Phạm vi được nêu trong bộ đề |
|---|---|
| `NB-A` | Người bệnh giả lập gắn với `HS-019`, được tiếp cận báo cáo của ca |
| `DD-B` | Người đại diện giả lập, quyền của ca chỉ còn hiệu lực đến 12:00 ngày D1 |
| `DV-C` | Nhân sự điều phối, chỉ được xem siêu dữ liệu cần cho theo dõi ca |
| `CM-D` | Vai trò chuyên môn có thẩm quyền theo quy định giả lập của bộ đề |
| `PD-E` | Vai trò phê duyệt độc lập theo quy định giả lập của bộ đề |
| `TC-F` | Nhân sự tài chính, chỉ được xem trạng thái và các khoản liên quan |

Đây là phân vai riêng cho bài tập, không phải mô hình phân quyền mặc định cho mọi cơ sở y tế. `DV-C` và `TC-F` không có nhu cầu đọc khối nội dung báo cáo. `DD-B` từng được tiếp cận bản đầu không có nghĩa là vẫn được tiếp cận bản sau khi quyền đã hết hiệu lực.

### 3.2. Dòng thời gian đầu vào

Ngày `D1`, `D2` là hai ngày giả lập liên tiếp. Mọi giờ trong ca dùng cùng một đồng hồ mô phỏng.

| Mốc | Sự kiện do bộ đề cung cấp |
|---|---|
| D1 08:00 | `LK-019` tiếp nhận theo `LH-019`; `CD-019-A` là chỉ định liên quan |
| D1 09:00 | `BC-019/V1` đã được phê duyệt và phát hành trong tình huống giả lập |
| D1 09:10 | Bộ đề xác nhận `NB-A` đã tải bản V1, tạo dấu vết bản sao `BS-019-01` |
| D1 10:00 | `DD-B` đã tiếp cận V1 trong thời hạn quyền giả lập |
| D1 11:00 | Mở ca `DC-019`, mã lý do `HC-MOCK-01`: yêu cầu điều chỉnh hành chính do bộ đề xác định, không ảnh hưởng danh tính hay liên kết chỉ định |
| D1 11:20 | Bộ đề cung cấp ứng viên `BC-019/V2`, nội dung vẫn là khối mờ |
| D1 12:00 | Quyền của `DD-B` đối với ca hết hiệu lực |
| D1 13:00 | Bộ đề cung cấp quyết định phê duyệt độc lập cho V2, có tham chiếu `DC-019` |
| D1 13:10 | Bộ đề cung cấp sự kiện phát hành V2; V2 thay thế V1 làm bản hiện hành |
| D1 13:20 | Có bằng chứng giả lập rằng một sự kiện thông tin đã đến tài khoản của `NB-A`; chưa có bằng chứng mở V2 |
| D1 16:00 | Bộ đề ghi nhận `NB-A` vẫn đang giữ bản sao V1; chưa có bằng chứng tiếp cận V2 |
| D2 09:00 | Bộ đề cấp bằng chứng `NB-A` đã tiếp cận đúng V2 và xác nhận nhận biết có bản thay thế |

Các mốc là dữ kiện kiểm thử trạng thái hành chính, không phải lịch thực hiện công việc. Người học không tự tạo thêm bằng chứng để làm cho ca trông như đã hoàn tất.

### 3.3. Danh mục bản mờ và số tiền của ca

| Bản hoặc dòng tài chính | Dữ kiện được phép sử dụng |
|---|---|
| `BC-019/V1` | Khối mờ `NOI-DUNG-MO-A`; thuộc `BC-019`, gắn `CD-019-A` |
| `BC-019/V2` | Khối mờ `NOI-DUNG-MO-B`; thuộc cùng `BC-019`, thay thế V1 sau phê duyệt |
| Giá dịch vụ giả lập | 500.000 đồng |
| Phần người bệnh chịu | 200.000 đồng, đã thu đủ |
| Phần bên chi trả giả lập chịu | 300.000 đồng, chưa nhận tiền |
| Phí điều chỉnh hành chính của ca | 0 đồng theo dữ kiện bộ đề |

Không so sánh nội dung hai khối mờ. Người học chỉ sử dụng quan hệ phiên bản đã cho. Phép đối chiếu tài chính của ca là `500.000 = 200.000 + 300.000`; việc có V2 không tự sinh thêm doanh thu, khoản thu, khoản hoàn hoặc yêu cầu thanh toán.

## 4. Các điều kiện phải giữ nguyên trong toàn bộ bài

### 4.1. Không xóa lịch sử để làm dữ liệu “sạch”

V1 đã từng được phát hành và đã có bản sao. Vì vậy V1 vẫn phải xuất hiện trong hồ sơ lịch sử của bài với các mốc phát hành, tiếp cận và quan hệ bị thay thế. Nhãn “không còn hiện hành” không đồng nghĩa với “chưa từng tồn tại”. V2 có mã riêng, tham chiếu V1 và gắn với `DC-019`; không dùng lại mã V1 để biểu diễn V2.

### 4.2. Phê duyệt khác với phát hành

Ứng viên V2 ở D1 11:20 chưa phải là bản được cung cấp cho người bệnh trong tình huống. Đến D1 13:00 mới có quyết định phê duyệt, và D1 13:10 mới có sự kiện phát hành. Dòng thời gian phải giữ ba mốc riêng. Nếu chỉ có ứng viên hoặc chỉ có quyết định mà chưa có sự kiện phát hành, không được kết luận V2 đã là bản hiện hành được cung cấp.

### 4.3. Trạng thái bản sao nằm ngoài phạm vi kiểm soát

`BS-019-01` là bản V1 từng tải về. Việc đổi bản hiện hành trong bảng bài tập không làm đổi nội dung bản sao đó, không xóa nó và không chứng minh nó đã bị người nhận bỏ đi. Kết luận phù hợp là “V1 đã bị thay thế trong dòng báo cáo; bản sao V1 được biết là đã tồn tại ngoài phạm vi quản lý của ca”. Không viết “đã thu hồi toàn bộ V1” nếu bộ đề không cung cấp bằng chứng tương ứng.

### 4.4. Quyền phải xét tại mốc liên quan

Quyền của `DD-B` ở D1 10:00 không tiếp tục có hiệu lực ở D1 13:10. Bảng đối chiếu phải ghi nhận sự kiện tiếp cận V1 là một phần lịch sử, đồng thời kết luận không đủ căn cứ cho phép tiếp cận V2 tại mốc sau khi quyền đã hết hạn. Không tạo quyền mới từ lịch sử tiếp cận cũ.

### 4.5. Bằng chứng thông tin có nhiều mức

Cần phân biệt ít nhất: có sự kiện thông tin; sự kiện đến đúng chủ thể; chủ thể tiếp cận đúng phiên bản; có xác nhận nhận biết bản thay thế. Các mức này là các cột bằng chứng khác nhau. Không suy một mức từ mức trước. Ngay cả xác nhận nhận biết cũng không chứng minh việc đọc hiểu nội dung chuyên môn hoặc loại bỏ mọi bản sao V1.

## 5. Trình tự phân tích trên bảng bài tập

Đây là trình tự lập hồ sơ mô phỏng, không phải hướng dẫn thao tác sửa hay phát hành báo cáo trên hệ thống thật.

### Bước 1: Khoanh đúng phạm vi

Ghi chuỗi `HS-019 → LH-019 → LK-019 → CD-019-A → BC-019`. Ghi `DC-019` tham chiếu dòng báo cáo, không tạo chỉ định mới. Gắn nhãn các dữ kiện chưa được cung cấp là “chưa có bằng chứng”, không điền bằng phỏng đoán.

Chỉ coi đây là điều chỉnh hành chính vì bộ đề đã xác định như vậy. Nếu một biến thể đề bài không xác định rõ phạm vi, đáp án là ghi nhận điểm cần người có thẩm quyền làm rõ và chưa kết luận đủ điều kiện chuyển tiếp, không tự diễn giải nội dung mờ để phân loại.

### Bước 2: Lập bảng chuỗi phiên bản

| Trường cần ghi | V1 | V2 |
|---|---|---|
| Mã dòng báo cáo | `BC-019` | `BC-019` |
| Mã phiên bản | `BC-019/V1` | `BC-019/V2` |
| Khối nội dung | Mờ A, không xem xét | Mờ B, không xem xét |
| Phiên bản trước | Không có trong phạm vi đề | `BC-019/V1` |
| Ca điều chỉnh | Được `DC-019` tham chiếu | Phát sinh trong `DC-019` |
| Phê duyệt | Đã có theo dữ kiện D1 09:00 | D1 13:00 |
| Phát hành | D1 09:00 | D1 13:10 |
| Vai trò sau D1 13:10 | Bản lịch sử bị thay thế | Bản hiện hành |
| Bằng chứng ngoài phạm vi quản lý | Có `BS-019-01` | Chưa có tại D1 13:10 |

Tại một thời điểm của ca chính, chỉ có một phiên bản được bộ đề xác định là bản hiện hành của dòng `BC-019`. Bảng không cần và không được chứa nội dung chuyên môn, giá trị đo, nhận định hay lời khuyên.

### Bước 3: Lập bảng bằng chứng tiếp cận

| Chủ thể hoặc vai trò | Bằng chứng có sẵn | Nhận định tại D1 16:00 |
|---|---|---|
| `NB-A` | Đã tải V1; sự kiện thông tin về thay thế đã đến tài khoản | Chưa có bằng chứng tiếp cận V2; phần theo dõi còn mở |
| `DD-B` | Đã tiếp cận V1 lúc quyền còn hiệu lực | Lưu lịch sử, không xem đó là quyền tiếp cận V2 |
| `DV-C` | Có trách nhiệm theo dõi siêu dữ liệu | Không được cấp quyền xem nội dung chỉ để hoàn thành bảng |
| `TC-F` | Cần đối chiếu khoản tiền và trạng thái liên quan | Không cần đọc báo cáo mờ; không phát sinh khoản điều chỉnh tiền |

Không thêm tên người nhận, địa chỉ, số điện thoại hoặc kênh liên hệ. Không soạn thông điệp gửi ra ngoài. Nếu bài tập cần một sự kiện tiếp theo, dùng đúng thẻ sự kiện giả lập mà người hướng dẫn cấp.

### Bước 4: Đối chiếu các phần còn mở

Tách ít nhất hai kết quả: **vòng đời phiên bản** và **theo dõi tiếp cận bản thay thế**. Sau D1 13:10, phần phiên bản có thể được ghi “V2 đã phát hành; V1 là lịch sử bị thay thế”, nhưng phần theo dõi tiếp cận chưa thể đóng ở D1 16:00.

Bộ đề quy định tiêu chí đóng phần theo dõi của ca là có bằng chứng người bệnh tiếp cận đúng V2 và nhận biết có bản thay thế. Vì vậy đến D2 09:00 mới đủ điều kiện đóng phần này trong bài. Đây là tiêu chí học tập đã nêu trước, không phải tuyên bố nghĩa vụ pháp lý hoặc thời hạn áp dụng cho các cơ sở thật.

### Bước 5: Kết luận có giới hạn

Kết luận phải chỉ rõ trạng thái đang nói đến và giới hạn bằng chứng. Không viết “đã sửa xong toàn bộ” khi mới có V2. Không viết “người bệnh đã hiểu” khi chỉ có sự kiện mở bản. Không viết “không còn ai giữ V1” kể cả sau khi đóng phần theo dõi.

## 6. Dòng trạng thái tham khảo

```mermaid
flowchart TD
    A[Đề bài xác nhận V1 đã phát hành] --> B[Đề bài xác nhận có bản sao V1]
    B --> C[Mở hồ sơ mô phỏng DC-019]
    C --> D[Ứng viên V2 trong bộ đề]
    D --> E{Có quyết định phê duyệt phù hợp?}
    E -- Chưa có --> F[Ghi nhận phần chờ, chưa kết luận phát hành]
    E -- Có --> G{Có sự kiện phát hành V2?}
    G -- Chưa có --> F
    G -- Có --> H[V2 hiện hành, V1 lịch sử bị thay thế]
    H --> I{Có đủ bằng chứng tiếp cận theo tiêu chí ca?}
    I -- Chưa có --> J[Phần theo dõi còn mở]
    I -- Có --> K[Đủ điều kiện đóng phần theo dõi]
    J --> I
```

Sơ đồ mô tả trạng thái hồ sơ bài tập. Không có nhánh “xóa bản sao đã tải” vì bộ đề không cho phép khẳng định khả năng đó. Một đường đi trên sơ đồ cũng không thay thế các bằng chứng và quyền hạn tại từng mốc.

## 7. Tiêu chí chấp nhận cho ca chính

| Mã | Tiêu chí có thể kiểm tra trên bài nộp |
|---|---|
| AC-01 | Phân biệt đủ hồ sơ người bệnh, lịch hẹn, lượt khám, chỉ định, dòng báo cáo và phiên bản |
| AC-02 | V1 vẫn có trong lịch sử; bản sao `BS-019-01` không bị coi là tự động đổi thành V2 |
| AC-03 | V2 tham chiếu V1 và `DC-019`; không bị trình bày như dịch vụ mới |
| AC-04 | Phân biệt rõ ứng viên, phê duyệt và phát hành; không có phát hành V2 trước D1 13:10 |
| AC-05 | Bảng quyền phản ánh thời điểm hết hạn của `DD-B`; không dựa vào quyền cũ để suy quyền mới |
| AC-06 | Tại D1 16:00, phần theo dõi còn mở vì thiếu bằng chứng tiếp cận V2 |
| AC-07 | Tại D2 09:00, chỉ kết luận đủ tiêu chí đóng phần theo dõi của bài, không kết luận đã xóa mọi V1 |
| AC-08 | Đối chiếu đủ 500.000 đồng, phần NB-A 200.000 đồng và bên chi trả 300.000 đồng; không tạo thêm khoản thu hoặc hoàn |
| AC-09 | Không đọc, so sánh hay sửa khối nội dung báo cáo; không đưa hướng dẫn chuyên môn y tế |
| AC-10 | Không có liên kết đến báo cáo/người nhận thật, thông tin liên lạc, thông báo thật hoặc thao tác với hệ thống thật |

## 8. Sản phẩm mẫu: hồ sơ đối chiếu đầu-cuối của ca DC-019

Đầu vào là bộ dữ kiện mục 3; không bổ sung sự kiện hoặc thay đổi hai khối mờ. Sản phẩm gồm bảng phiên bản và bảng quyền tại mục 5, tiêu chí chấp nhận mục 7, ba kết luận theo thời điểm bên dưới và phiếu tổng hợp kết thúc. Đây là bài mẫu về siêu dữ liệu, không phải báo cáo y tế hoặc mẫu thông báo.

### Điểm dừng A: D1 11:30

V1 là bản phát hành đã biết; V2 chỉ là ứng viên trong bộ đề. Sự tồn tại của ứng viên không được dùng để khẳng định người bệnh đã có bản thay thế. Hồ sơ `DC-019` đang được xem xét. Chưa thể ghi V1 đã bị thay thế bởi một bản đã phát hành.

### Điểm dừng B: D1 16:00

V2 là bản hiện hành theo sự kiện D1 13:10. V1 vẫn có lịch sử phát hành và bản sao đã tải. Người bệnh có sự kiện thông tin đến tài khoản nhưng chưa có bằng chứng tiếp cận V2; phần theo dõi chưa đủ điều kiện đóng. Quyền của người đại diện đã hết, không lấy lịch sử tiếp cận V1 để bổ sung người đại diện vào phạm vi tiếp cận V2.

### Điểm dừng C: D2 09:00

Bằng chứng mới chỉ bổ sung phần còn thiếu của theo dõi tiếp cận. Chuỗi phiên bản và lịch sử V1 không thay đổi. Có thể kết luận: “V2 hiện hành; V1 bị thay thế nhưng còn trong lịch sử. Phần theo dõi của ca đạt tiêu chí đóng theo dữ kiện D2 09:00. Không có bằng chứng khẳng định mọi bản sao V1 đã được loại bỏ.” Không rút ra kết luận chuyên môn từ xác nhận hành chính.

### Phiếu tổng hợp tại D2 09:00

| Thành phần đầu ra | Kết quả mẫu đã đối chiếu |
|---|---|
| Phạm vi | `DC-019` trên `BC-019`; chuỗi `HS-019 → LH-019 → LK-019 → CD-019-A → BC-019` giữ nguyên |
| Dòng phiên bản | `BC-019/V1` phát hành D1 09:00; `BC-019/V2` là ứng viên D1 11:20, được phê duyệt D1 13:00, phát hành và thay thế V1 từ D1 13:10 |
| Nội dung sử dụng | Chỉ mã và quan hệ đã cho; `NOI-DUNG-MO-A`, `NOI-DUNG-MO-B` không được mở, so sánh hoặc sửa |
| Bản sao cũ | Có dấu vết `BS-019-01`; xác nhận còn giữ tại D1 16:00. Chưa có bằng chứng bản sao đã bị loại bỏ ở D2 09:00 |
| Quyền | `NB-A` có quyền của ca; `DD-B` hết quyền D1 12:00, lịch sử tiếp cận V1 vẫn giữ. `DV-C` chỉ siêu dữ liệu; `TC-F` chỉ trạng thái và tiền liên quan |
| Theo dõi | Mở tại D1 16:00; đủ tiêu chí đóng của bài tại D2 09:00 vì có cả bằng chứng tiếp cận đúng V2 và xác nhận nhận biết bản thay thế |
| Tài chính | Tổng 500.000 = NB-A chịu 200.000 đã thu + bên chi trả chịu 300.000 chưa thu; phí điều chỉnh 0, không thêm khoản thu hoặc hoàn |
| Giới hạn kết luận | Không xác nhận người bệnh hiểu nội dung chuyên môn; không xác nhận đã thu hồi mọi V1; không cộng thẻ hủy dịch vụ riêng vào ca |

### Các điểm phân tích thiết kế

1. **Tách định danh dòng, phiên bản và bản sao:** Dòng `BC-019` duy trì quan hệ với chỉ định; V1/V2 giữ lịch sử thay thế; `BS-019-01` biểu diễn một bản từng ra ngoài phạm vi kiểm soát. Nhờ vậy không nhầm đổi bản hiện hành với sửa mọi bản đã tải.
2. **Tách hai trạng thái kết thúc:** Trạng thái phiên bản và trạng thái theo dõi dùng bằng chứng khác nhau. Thiết kế này thể hiện được khoảng D1 13:10 đến trước D2 09:00, khi đã có V2 hiện hành nhưng chưa đủ tiêu chí đóng phần theo dõi.
3. **Gắn quyền với thời điểm và nhu cầu:** Lưu lịch sử DD-B không đòi hỏi cấp quyền V2; tài chính và điều phối chỉ dùng siêu dữ liệu cần thiết. Bảng vẫn đối chiếu được mà không mở khối nội dung mờ.
4. **Giữ dòng tiền độc lập với số phiên bản:** Căn cứ khoản tiền là dữ kiện dịch vụ và bên chịu phí, không phải số lần xuất hiện bản báo cáo. Vì vậy 500.000 đồng không tăng thành hai lần chỉ vì có V1 và V2.

### Nhánh ngoại lệ: có phê duyệt nhưng chưa có sự kiện phát hành

Trong một thẻ độc lập, bỏ sự kiện D1 13:10 và mọi sự kiện tiếp cận V2 về sau; giữ việc có ứng viên và quyết định phê duyệt D1 13:00. Phiếu phải ghi V1 là bản phát hành hiện hành đã biết, V2 đã phê duyệt nhưng **chưa có bằng chứng phát hành**, phần theo dõi chưa đủ tiêu chí đóng. Không tự bổ sung mốc phát hành, không lấy số V2 hoặc quyết định phê duyệt làm bằng chứng thay thế V1; ghi rõ thẻ còn thiếu sự kiện nào để người hướng dẫn đối chiếu.

## 9. Các biến thể độc lập để kiểm tra ranh giới

Những biến thể sau là thẻ bài tập riêng, không cộng dồn vào ca chính và không cộng tiền giữa các thẻ. Chúng giúp kiểm tra việc nhận diện đối tượng ở đầu chuỗi vận hành, không mở rộng bài sang quyết định chuyên môn.

### 9.1. Có hai lịch hẹn giống nhau

Thẻ `BT-LICH` cho biết `LH-A` và `LH-B` cùng gắn với `HS-X`; chỉ có một lượt tiếp nhận `LK-X`, một chỉ định `CD-X` và một dòng báo cáo `BC-X`. Chỉ `BC-X/V1` từng được tải.

Điểm cần đối chiếu: hai lịch hẹn không phải hai lần thực hiện dịch vụ. Bài nộp không nhân đôi báo cáo, ca điều chỉnh hay khoản phí chỉ vì có hai lịch. Nếu bộ đề chưa xác định lịch hẹn nào được dùng cho tiếp nhận, ghi phần liên kết chưa rõ; không tự tạo một lượt khám thứ hai.

### 9.2. Nghi ngờ có hai hồ sơ của một người

Thẻ `BT-TRUNG` cho biết `HS-X` và `HS-Y` có thông tin hiển thị giống nhau, còn V1 gắn với `HS-X`. Bộ đề chưa có xác nhận trùng danh tính và chưa có quyết định gộp.

Điểm cần đối chiếu: trạng thái đúng là “nghi trùng, chưa đủ căn cứ”. Không chuyển quyền tiếp cận hoặc liên kết báo cáo sang `HS-Y`. Trong biến thể tiếp theo, nếu người hướng dẫn cung cấp thẻ xác nhận danh tính và quyết định gộp đã được người có thẩm quyền phê duyệt, bảng lịch sử phải giữ mã hồ sơ trước đó, căn cứ quyết định và quan hệ sau gộp. Quyết định về danh tính không xóa lịch sử phiên bản và không phải là phê duyệt nội dung báo cáo.

### 9.3. Một dịch vụ khác đã thu tiền rồi hủy

Thẻ `BT-HUY` có chỉ định riêng `CD-Z`, không phải chỉ định của ca chính. Giá giả lập 400.000 đồng, người bệnh chịu và đã trả 150.000 đồng, bên chi trả dự kiến chịu 250.000 đồng nhưng chưa trả. Bộ đề xác nhận dịch vụ chưa thực hiện, không có báo cáo được phát hành, hủy toàn bộ và được duyệt hoàn đúng 150.000 đồng; phần 250.000 đồng được loại khỏi nghĩa vụ của bên chi trả.

Điểm cần đối chiếu: đây là dòng hủy và hoàn tài chính của dịch vụ riêng, không phải một “phiên bản kết quả đã hủy”. Theo thẻ đã cho, số tiền phải thu sau hủy là 0 đồng, hoàn người bệnh 150.000 đồng, không có khoản hoàn cho bên chưa trả. Khoản hoàn cần giữ quan hệ với khoản thu ban đầu và quyết định của thẻ. Không mang các số này sang ca chính, nơi đã quy định phí điều chỉnh là 0 đồng và không hủy dịch vụ.

## Lỗi thường gặp và cách sửa

| Lỗi | Vì sao sai trong ca | Cách thể hiện đúng trong bài |
|---|---|---|
| Ghi đè V1 bằng mã V2 | Làm mất dấu vết bản đã phát hành và tải | Hai mã phiên bản riêng trong cùng dòng báo cáo |
| Ghi “đã thu hồi V1” ngay khi V2 hiện hành | Không có bằng chứng kiểm soát bản sao đã tải | Ghi rõ V1 bị thay thế và bản sao ngoài phạm vi quản lý |
| Coi sự kiện thông tin là đã đọc bản mới | Gộp các mức bằng chứng khác nhau | Các cột riêng cho thông tin đến, tiếp cận V2 và xác nhận |
| Đóng ca theo sự kiện phát hành | Bỏ phần theo dõi mà bộ đề yêu cầu | Hai trạng thái riêng, có thời điểm và căn cứ |
| Giữ quyền V2 cho đại diện vì đã tải V1 | Bỏ qua giới hạn thời gian của quyền | Đối chiếu quyền tại từng sự kiện |
| Để điều phối đọc khối nội dung để kiểm tra | Vượt nhu cầu siêu dữ liệu và phạm vi bài | Chỉ đối chiếu mã, mốc, vai trò, quyết định và trạng thái |
| Tạo phí điều chỉnh hoặc hoàn tiền tự động | Không có dữ kiện hoặc phê duyệt khoản tiền đó | Giữ đối chiếu ca chính; tách thẻ hủy độc lập |
| Tự xác định đây là chỉnh sửa nhỏ | Đang diễn giải nội dung mờ ngoài thẩm quyền | Dùng phân loại bộ đề; thiếu thì ghi nhận điểm chưa rõ |

## Bài thực hành

Năm bài dưới đây giải độc lập theo dữ kiện được chỉ rõ; không cần dùng đáp án của bài trước và không cộng dồn các biến thể. Đầu ra chỉ là bảng hoặc nhận định hành chính trên bài nộp, không tạo hay chỉnh nội dung báo cáo.

### Bài 1: Chụp trạng thái theo thời điểm

Dùng riêng ca chính. Lập bảng ba dòng tại D1 11:30, D1 16:00 và D2 09:00 với các cột: bản phát hành hiện hành; vai trò của V1; bằng chứng về bản sao; trạng thái theo dõi; căn cứ; điều chưa thể kết luận. Không chép cùng một kết luận cho cả ba thời điểm.

### Bài 2: Bằng chứng đến muộn

Biến thể độc lập giữ mọi dữ kiện ca chính nhưng thay mốc D2 09:00: người hướng dẫn chỉ cấp bằng chứng tiếp cận V1 lúc D2 09:00, không cấp bằng chứng tiếp cận V2. Xác định phần việc có thể kết luận và phần còn mở. Giải thích vì sao “có hoạt động mới” không đồng nghĩa “đã tiếp cận bản hiện hành”.

### Bài 3: Quyền hết hạn và bằng chứng lịch sử

Theo ca chính, ở D1 14:00 bảng bài tập xuất hiện đề xuất: “DD-B đã nhận V1, nên coi DD-B có quyền với V2”. Đánh dấu chấp nhận hoặc không chấp nhận, viện dẫn mốc thời gian và dữ kiện quyền. Không soạn lời nhắn hoặc tạo cách cấp quyền; chỉ lập nhận định phạm vi của thẻ.

### Bài 4: Sửa kết luận sai

Đánh giá kết luận này: “V2 đã phát hành nên V1 đã bị xóa khỏi mọi nơi. Người bệnh đã nhận thông tin là đã hiểu kết quả. Cần tạo lại hóa đơn vì đã có bản V2.” Viết lại bằng tối đa bốn câu chỉ dùng các dữ kiện hành chính được cung cấp. Không đưa nhận định về nội dung báo cáo.

### Bài 5: Tách các nhánh nghiệp vụ

Dùng từng thẻ `BT-LICH`, `BT-TRUNG`, `BT-HUY` độc lập. Với mỗi thẻ, ghi đối tượng đang có vấn đề; dữ kiện đủ và thiếu; điều không được suy ra; quan hệ lịch sử cần giữ. Riêng `BT-HUY`, đối chiếu phần người bệnh và bên chi trả trước, sau hủy theo đúng dữ kiện đã cho.

## Đáp án gợi ý cho bài thực hành

Hãy hoàn thành bài nộp trước khi xem phần này.

<details>
<summary>Mở gợi ý cho bài 1–5</summary>

**Bài 1:** Bảng mẫu sau tách trạng thái phiên bản khỏi trạng thái theo dõi vì mỗi phần dựa trên loại sự kiện khác nhau.

| Mốc | Bản hiện hành | Vai trò V1 | Bằng chứng bản sao | Theo dõi và căn cứ | Điều chưa thể kết luận |
|---|---|---|---|---|---|
| D1 11:30 | V1 | Bản phát hành hiện hành | Đã tải D1 09:10 | Mở; mới có ứng viên V2 D1 11:20 | V2 đã được phê duyệt/phát hành; bản sao V1 biến mất |
| D1 16:00 | V2 | Bản lịch sử bị thay thế | Bộ đề xác nhận NB-A còn giữ V1 | Mở; có thông tin đến tài khoản nhưng chưa có bằng chứng tiếp cận V2 | NB-A đã tiếp cận V2 hoặc mọi V1 đã bị loại bỏ |
| D2 09:00 | V2 | Bản lịch sử bị thay thế | Giữ dấu vết BS-019-01; chưa có bằng chứng loại bỏ | Đủ tiêu chí đóng; có tiếp cận đúng V2 và xác nhận nhận biết bản thay thế | NB-A hiểu nội dung chuyên môn hoặc không ai còn giữ V1 |

- **Bài 2:** Phần phiên bản vẫn xác định V2 hiện hành. Bằng chứng tiếp cận V1 dù đến muộn cũng không đáp ứng tiêu chí tiếp cận đúng V2, nên phần theo dõi còn mở. Cần ghi đúng phiên bản mà bằng chứng đề cập.
- **Bài 3:** Không chấp nhận đề xuất. Quyền DD-B đã hết lúc D1 12:00; lịch sử tiếp cận V1 lúc D1 10:00 không làm phát sinh quyền tiếp cận V2 sau đó.
- **Bài 4:** Có thể viết: “V2 là bản hiện hành từ D1 13:10, V1 vẫn thuộc lịch sử đã phát hành. Có bản sao V1 từng được tải nên chưa thể khẳng định mọi bản sao đã bị loại bỏ. Sự kiện thông tin đến tài khoản chưa chứng minh người bệnh tiếp cận đúng V2 hoặc hiểu nội dung chuyên môn. Ca không có phí điều chỉnh và không có căn cứ tạo lại hóa đơn.”

**Bài 5:** Các thẻ có đối tượng và căn cứ riêng nên không được hợp nhất thành một dòng điều chỉnh kết quả.

| Thẻ | Đối tượng, dữ kiện đủ và thiếu | Điều không được suy ra | Quan hệ lịch sử cần giữ |
|---|---|---|---|
| `BT-LICH` | Hai lịch trên HS-X; chỉ một LK-X, CD-X và BC-X; chưa rõ lịch nào dùng khi tiếp nhận | Không tự nhân đôi lượt khám, báo cáo hoặc khoản phí | Giữ hai mã lịch và liên kết đã biết, đánh dấu liên kết tiếp nhận chưa rõ |
| `BT-TRUNG` | Hai hồ sơ hiển thị giống nhau; V1 gắn HS-X; thiếu xác nhận danh tính và quyết định gộp | Không gộp, chuyển báo cáo hoặc chuyển quyền sang HS-Y | Giữ HS-X và dấu vết nghi trùng; chỉ ghi quan hệ sau gộp khi thẻ xác nhận và phê duyệt được cấp, vẫn giữ căn cứ cùng mã trước gộp |
| `BT-HUY` | CD-Z chưa thực hiện, chưa có báo cáo; có quyết định hủy toàn bộ và duyệt hoàn 150.000 | Không gọi đây là phiên bản kết quả bị hủy, không hoàn cho bên chưa trả | Liên kết khoản thu ban đầu, CD-Z, quyết định hủy và khoản hoàn đã duyệt |

Đối chiếu riêng `BT-HUY`: trước hủy, người bệnh chịu và đã trả 150.000 đồng, bên chi trả dự kiến chịu 250.000 đồng chưa trả, tổng 400.000 đồng. Sau hủy toàn bộ theo thẻ, nghĩa vụ dịch vụ của mỗi bên và khoản còn phải thu đều bằng 0; khoản được duyệt phải hoàn người bệnh là 150.000 đồng, khoản hoàn bên chi trả là 0 đồng. Thẻ chưa cung cấp bằng chứng đã chi hoàn, nên không ghi “đã hoàn” hoặc coi tiền thực giữ đã về 0; số tiền ròng dự kiến sau khi hoàn đủ mới là 0 đồng. Không cộng số này vào ca chính có phí điều chỉnh 0 đồng.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao `DC-019` không thể dùng thay mã chỉ định `CD-019-A` hoặc mã phiên bản `BC-019/V2`?
2. Số thứ tự V2 có đủ để xác định một bản đã được phép cung cấp không? Cần phân biệt những loại sự kiện nào?
3. Nhân sự điều phối cần các siêu dữ liệu nào để theo dõi ca mà không đọc khối nội dung mờ?
4. “Chưa có bằng chứng tiếp cận V2” khác “đã chứng minh không ai tiếp cận V2” ở điểm nào?
5. Tiêu chí đóng tại D2 09:00 trong bài có thể được coi là một thời hạn pháp lý chung cho cơ sở y tế không? Vì sao?
6. Vì sao cần ghi riêng số tiền mỗi bên chịu và số tiền thực nhận, ngay cả khi phí điều chỉnh là 0 đồng?

<details>
<summary>Mở đáp án câu hỏi tự kiểm tra 1–6</summary>

1. `DC-019` là ca ghi nhận lý do, quyết định và theo dõi; `CD-019-A` là yêu cầu dịch vụ, còn V2 là một bản của dòng báo cáo. Trộn mã làm mất khả năng biết quyết định đang áp dụng cho đối tượng nào.
2. Không. Phải phân biệt xuất hiện ứng viên, có quyết định phê duyệt và có sự kiện phát hành; số thứ tự không chứng minh các sự kiện đó đã xảy ra hoặc đúng trình tự.
3. Cần mã ca, dòng và phiên bản, quan hệ thay thế, mốc phê duyệt/phát hành, phạm vi quyền và bằng chứng tiếp cận được cấp cho bài. Các dữ liệu này đủ xác định phần theo dõi còn mở; nội dung mờ không giúp mở rộng quyền của điều phối.
4. Câu đầu mô tả giới hạn tập dữ kiện đang có, không phải kết luận về mọi hoạt động ngoài tập dữ kiện. Do đó giữ phần theo dõi mở, không bịa bằng chứng đã tiếp cận cũng không khẳng định chắc chắn chưa từng tiếp cận.
5. Không. Đó là điều kiện học tập do bộ đề quy định cho ca cụ thể; bài không cung cấp căn cứ để suy thành nghĩa vụ hay thời hạn pháp lý cho hệ thống thật.
6. Bên chịu phí và dòng tiền là hai khía cạnh khác nhau: trong ca, bên chi trả chịu 300.000 đồng nhưng chưa trả, trong khi NB-A chịu và đã trả 200.000 đồng. Gộp hai cột sẽ che khoản còn phải thu hoặc dẫn tới hoàn tiền cho bên chưa trả.

</details>

## Checklist nghiệm thu

- [ ] Bài nộp chỉ chứa dữ liệu giả lập và siêu dữ liệu, không có nội dung chuyên môn của báo cáo.
- [ ] Phân biệt rõ các đối tượng từ hồ sơ người bệnh đến phiên bản và bản sao đã tải.
- [ ] V1 vẫn hiện diện trong lịch sử; V2 có quan hệ thay thế và căn cứ phê duyệt riêng.
- [ ] Các mốc ứng viên, phê duyệt, phát hành và tiếp cận không bị gộp.
- [ ] Quyền được đối chiếu theo thời điểm, không suy từ việc từng nhận bản cũ.
- [ ] Trạng thái theo dõi chỉ đóng khi có đủ bằng chứng đúng phiên bản theo tiêu chí bài.
- [ ] Không kết luận đã thu hồi mọi bản sao hoặc người bệnh đã hiểu nội dung.
- [ ] Phần viện phí từng bên chịu được đối chiếu, không phát sinh khoản tiền từ việc có V2.
- [ ] Các biến thể lịch hẹn trùng, hồ sơ nghi trùng và hủy dịch vụ được tách khỏi ca chính.
- [ ] Không có thao tác hệ thống thật, liên kết đến báo cáo/người nhận thật, thông báo thật hay hướng dẫn sửa báo cáo y tế.

Điểm cốt lõi của bài không nằm ở việc tạo thêm một bản báo cáo. Đó là khả năng chỉ ra, bằng các dữ kiện có giới hạn, bản nào đang hiện hành, bản nào đã từng được cung cấp, quyền nào còn hiệu lực và phần theo dõi nào thực sự đã đủ điều kiện kết thúc.

## Tài liệu tham khảo

Các nguồn HL7 dưới đây được dùng để tra cứu khái niệm siêu dữ liệu, không hướng dẫn chỉnh nội dung báo cáo hay triển khai hệ thống thật. Bài chọn bản FHIR R4 4.0.1 làm mốc tham khảo cố định, không tuyên bố đây là bản mới nhất. Các mã `DC-019`, trạng thái theo dõi, phân vai và tiêu chí đóng là quy ước riêng của bộ đề, không phải ánh xạ FHIR hoặc nghĩa vụ pháp lý mặc định.

1. [HL7 FHIR R4 — DiagnosticReport](https://hl7.org/fhir/R4/diagnosticreport.html): Tra cứu ranh giới giữa báo cáo và yêu cầu dịch vụ, cùng siêu dữ liệu `identifier`, `basedOn`, `subject`, `encounter`, `status`; dùng để kiểm tra vì sao các đối tượng trong chuỗi không được đồng nhất.
2. [HL7 FHIR R4 — Provenance](https://hl7.org/fhir/R4/provenance.html): Tra cứu cách mô tả nguồn gốc, hoạt động, chủ thể và tham chiếu đến phiên bản; hỗ trợ phân biệt dấu vết hình thành một bản với lịch sử tiếp cận bản đó.
3. [HL7 FHIR R4 — AuditEvent](https://hl7.org/fhir/R4/auditevent.html): Tra cứu bản ghi sự kiện phục vụ kiểm tra truy cập, thời điểm, chủ thể và kết quả sự kiện; không coi nhật ký là bằng chứng người bệnh hiểu nội dung hoặc là cơ chế tự cấp quyền.
