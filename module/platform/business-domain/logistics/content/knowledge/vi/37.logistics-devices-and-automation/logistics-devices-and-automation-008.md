# Cảm biến nhiệt độ và luồng xử lý khi chỉ số vượt điều kiện bảo quản

> **Trọng tâm bài học:** chuyển nhãn cảnh báo theo hợp đồng thành hồ sơ ngoại lệ truy vết được đến đúng kiện, chặng và bên đang chịu trách nhiệm xử lý. **Nguyên tắc cốt lõi:** lưu bằng chứng trước, chỉ giữ bước nghiệp vụ trong phạm vi có căn cứ và chỉ thay đổi ràng buộc bằng quyết định có thẩm quyền; cảnh báo không thay thế POD hay bảng kê COD.

## Mục tiêu học tập

1. Truy vết một cảnh báo đến đúng kiện, chặng và bên đang giữ kiện bằng dữ liệu có hiệu lực tại thời điểm sự kiện.
2. Phân biệt trạng thái cảnh báo, trạng thái tạm giữ nghiệp vụ, trạng thái giao nhận và trạng thái tiền thu hộ trên cùng hồ sơ logistics.
3. Thiết kế luồng lưu bằng chứng, chặn bước không được phép, chuyển người xử lý và ghi quyết định có thẩm quyền.
4. Viết tiêu chí nghiệm thu cho cảnh báo trùng, dữ liệu đến muộn, mất kết nối và giao một phần mà không làm sai POD hoặc COD.

## 1. Bài toán nghiệp vụ và giới hạn của bài học

Trong luồng logistics, một bản ghi từ cảm biến có thể xuất hiện khi kiện đang ở kho, đã được đưa vào danh sách trung chuyển hoặc đang chờ giao. Công việc của BA là làm rõ bản ghi đó thuộc kiện nào, ai đang chịu trách nhiệm, bước nào phải tạm dừng, cần giữ bằng chứng gì và ai có quyền quyết định bước tiếp theo. Một thông báo thiết bị tự nó chưa đủ để kết luận hàng hỏng, giao thất bại hoặc bên nào phải bồi thường.

Bài học thuộc phạm vi **BUSINESS_DOMAIN_LOGISTICS**, tập trung vào xử lý nghiệp vụ từ tiếp nhận, kho, bàn giao, trung chuyển đến giao nhận, COD và hoàn hàng. Các khái niệm BA cơ bản được coi là đã có; phần dưới đi thẳng vào đối tượng logistics, quy tắc chuyển trạng thái và tiêu chí nghiệm thu.

**Giới hạn tình huống:** toàn bộ ví dụ là dữ liệu học tập về các khối gốm trang trí trơ, không có thành phần sinh học và không nguy hại. Cụm “điều kiện bảo quản” trong tên bài được dùng làm tên trường của một hợp đồng dịch vụ giả lập. Nhãn cảnh báo là quy ước hợp đồng tùy ý, không phải kết luận về đặc tính của hàng. Bài không cung cấp trị số nhiệt độ bảo quản thực, ngưỡng an toàn, phương pháp phục hồi, cách điều chỉnh thiết bị hoặc hướng dẫn xử lý hàng đặc thù.

Trong ví dụ, dịch vụ cung cấp dữ liệu gửi một trong các nhãn:

- `NHAN_TRONG_QUY_UOC`: bản ghi được gắn nhãn nằm trong quy ước của hợp đồng giả lập.
- `NHAN_NGOAI_QUY_UOC`: bản ghi được gắn nhãn cảnh báo theo cùng hợp đồng.
- `CHUA_XAC_DINH`: chưa đủ căn cứ để phân loại theo hợp đồng.

Đây là các **nhãn đầu vào đã được cung cấp**, không phải công thức BA dùng để suy ra từ một giá trị đo. Không chuyển các nhãn này thành hướng dẫn bảo quản thực tế.

## 2. Xác định đúng đối tượng trước khi bàn về cảnh báo

### 2.1. Đơn hàng, kiện hàng, vận đơn và lần giao

Một đơn hàng có thể được chia thành nhiều kiện. Một vận đơn trong mô hình ví dụ có thể tham chiếu nhiều kiện. Một kiện có thể có nhiều lần giao nhưng mỗi lần giao cần kết quả và bằng chứng riêng. Cardinality này là giả định của bài tập; khi làm dự án, BA phải xác nhận mô hình của doanh nghiệp thay vì suy từ tên mã.

| Đối tượng | Ý nghĩa trong bài | Điều cần ghi nhận khi có cảnh báo |
|---|---|---|
| Đơn hàng `DH-508` | Cam kết thương mại chứa các dòng hàng và tổng nghĩa vụ thanh toán | Tổng hợp mức hoàn thành từ các kiện, không tự đổi toàn bộ đơn thành giao thất bại |
| Kiện `K-508-A`, `K-508-B` | Đơn vị được nhận, quét, bàn giao và theo dõi thực tế | Đây là đối tượng áp dụng tạm giữ nếu phạm vi bằng chứng xác định được đúng kiện |
| Vận đơn `VD-508` | Hồ sơ điều phối vận chuyển của hai kiện trong tình huống | Hiển thị từng kiện bị giữ hoặc đã giao, tránh một nhãn tổng hợp che mất sự khác nhau |
| Lần giao `LG-508-01` | Một lần thực hiện giao nhận, với danh sách kiện dự kiến và thực giao | Ghi kết quả từng kiện, POD của kiện đã nhận và lý do chưa giao kiện còn lại |
| Chặng và lần bàn giao | Đơn vị trách nhiệm giữa hai bên tại một thời điểm | Xác định người nhận việc xử lý cảnh báo, không tự suy người gây ra sự cố |
| Nguồn dữ liệu `SRC-07` | Định danh nguồn gửi bản ghi giả lập | Chỉ có ích khi tra được quan hệ liên kết với đúng đối tượng và khoảng hiệu lực |
| Hồ sơ cảnh báo `CB-508-A` | Hồ sơ điều phối việc xem xét một ngoại lệ | Chứa sự kiện nguồn, bằng chứng, phạm vi ảnh hưởng, người phụ trách và lịch sử quyết định |

Nếu một nguồn dữ liệu được khai báo cho một nhóm kiện mà chưa có căn cứ phân biệt từng kiện, hệ thống phải thể hiện **phạm vi chưa xác minh**. Không tự gắn cảnh báo cho một kiện bất kỳ để hoàn thành biểu mẫu. Quy tắc hợp đồng có thể yêu cầu giữ các bước bàn giao đang chờ của phạm vi đã được xác định, nhưng không được tự tuyên bố mọi kiện trong một chuyến đều vi phạm chỉ từ một bản ghi không đủ liên kết.

### 2.2. Liên kết phải có lịch sử hiệu lực

Thông tin “nguồn này hiện thuộc kiện A” không đủ để giải thích một sự kiện cũ. BA cần đặc tả hồ sơ liên kết nguồn dữ liệu với kiện, nhóm kiện hoặc chặng, bao gồm thời điểm bắt đầu và kết thúc hiệu lực, bằng chứng xác nhận, phiên bản và người phê duyệt. Khi có bản ghi đến muộn, sử dụng liên kết có hiệu lực tại **thời điểm sự kiện được khai báo**, không chỉ liên kết hiện tại.

Ví dụ, một bản ghi được nhận sau khi hệ thống đã kết thúc liên kết nguồn với `K-508-A` vẫn có thể liên quan đến thời gian kiện này đang thuộc liên kết cũ. Hệ thống giữ cả dữ liệu cũ và mới để xem xét. Nó không được sửa hồ sơ quá khứ thành liên kết mới rồi kết luận rằng cảnh báo thuộc kiện khác.

Nếu thiếu thời điểm, có hai liên kết chồng lấn hoặc bằng chứng bàn giao mâu thuẫn, kết quả phải là “cần xác minh liên kết”. Trường hợp này chuyển người có trách nhiệm xem xét, không âm thầm chọn một bản ghi thuận tiện nhất.

## 3. Dữ liệu tối thiểu để cảnh báo trở thành một hồ sơ có thể xử lý

### 3.1. Phân biệt quan sát, nhãn đánh giá và quyết định nghiệp vụ

Luồng thông tin có ba lớp độc lập:

1. **Quan sát nguồn:** bản ghi nhận được, dấu thời gian, định danh và tham chiếu dữ liệu gốc. Lớp này cho biết hệ thống đã nhận gì.
2. **Nhãn theo hợp đồng:** kết quả phân loại được cung cấp, kèm phiên bản quy ước. Lớp này cho biết bản ghi được gắn nhãn như thế nào trong bài toán giả lập.
3. **Quyết định nghiệp vụ:** có tạm giữ bước nào, giao ai xử lý và đã được phép tiếp tục hay chưa. Lớp này chỉ thay đổi theo quyền và quy tắc đã được xác nhận.

Không ghi đè quan sát gốc bằng quyết định “đã đóng cảnh báo”. Không sửa nhãn ban đầu để làm lịch sử trông bình thường. Nếu có đính chính, lưu phiên bản đính chính và quan hệ đến bản ghi trước, đồng thời cho biết quyết định nào đã dựa trên dữ liệu cũ.

### 3.2. Hợp đồng dữ liệu ở mức BA

| Nhóm dữ liệu | Trường hoặc bằng chứng cần có | Mục đích nghiệp vụ |
|---|---|---|
| Nhận dạng sự kiện | `eventId`, định danh nguồn, mã sự kiện tại nguồn nếu có | Phân biệt bản ghi mới với bản gửi lại |
| Thời gian | Thời điểm xảy ra được khai báo, thời điểm hệ thống nhận, thông tin độ tin cậy hoặc cờ chưa xác minh | Giải thích đến muộn và tránh dùng thứ tự nhận làm thứ tự thực tế |
| Phân loại | Nhãn đầu vào, phiên bản quy ước hợp đồng, lý do chưa phân loại nếu có | Biết chính xác quy ước nào đang được áp dụng |
| Liên kết logistics | Kiện hoặc phạm vi liên quan, chặng, phiên bản liên kết nguồn | Tránh giữ nhầm kiện hoặc bỏ sót nơi đang chịu trách nhiệm |
| Truy vết vận hành | Mã quét liên quan, lần bàn giao gần nhất có bằng chứng, bên giao và bên nhận | Định tuyến hồ sơ đến đúng đầu mối |
| Bằng chứng nguồn | Tham chiếu bản ghi gốc, nguồn tiếp nhận, lịch sử đính chính | Cho người có quyền kiểm tra căn cứ của nhãn |
| Điều phối xử lý | Mã hồ sơ, mức ưu tiên theo hợp đồng, người phụ trách, mốc phản hồi nội bộ | Ngăn cảnh báo tồn tại mà không ai nhận việc |
| Quyết định | Phạm vi quyết định, lý do, người có thẩm quyền, thời điểm, bằng chứng kèm theo | Chứng minh vì sao một bước được giữ hoặc được phép tiếp tục |

Nếu dữ liệu gốc có đơn vị đo hoặc thông tin mô tả nguồn, giữ nguyên như bằng chứng có kiểm soát truy cập. Bài học không gán trị số thực hoặc cách diễn giải chuyên môn cho dữ liệu đó. BA không tự chuyển đổi một đơn vị hoặc dùng một nhãn từ hợp đồng khác để quyết định trạng thái.

Ví dụ thông điệp đầu vào giả lập, không chứa giá trị nhiệt độ hay ngưỡng bảo quản:

```json
{
  "eventId": "EV-DEMO-021",
  "sourceId": "SRC-07",
  "occurredAt": "D1 08:10",
  "receivedAt": "D1 08:11",
  "conditionLabel": "NHAN_NGOAI_QUY_UOC",
  "policyVersion": "DECOR-DEMO-01",
  "parcelReference": "K-508-A",
  "bindingVersion": "LK-07-03",
  "evidenceReference": "OBS-DEMO-021"
}
```

`D1` là ngày hư cấu của bài tập. Các mốc giờ chỉ dùng để phân tích thứ tự ghi nhận logistics, không phải thời hạn bảo quản. `evidenceReference` là khóa minh họa của một hồ sơ nguồn, không phải đường dẫn đến một tài liệu thật.

### 3.3. Bốn loại bằng chứng cần nối được với nhau

- **Bản ghi nguồn:** chứng minh đã nhận một quan sát và nhãn hợp đồng cụ thể.
- **Nhật ký quét mã:** chứng minh một mã kiện đã được ghi nhận trong một thao tác. Quét mã không tự chứng minh đã giao tận tay người nhận hoặc tiền đã được nộp đủ.
- **Bằng chứng giao hàng (POD):** chứng minh kết quả của lần giao theo điều kiện chấp nhận đã thỏa thuận, kèm danh sách kiện thực nhận. POD của `K-508-B` không thay thế POD của `K-508-A`.
- **Bảng kê COD:** chứng minh số tiền phải đối soát, số đã ghi nhận và các khoản lệch. Bản ghi thu tiền không tự đóng hồ sơ cảnh báo của kiện.

Một dòng báo cáo tổng hợp nên cho phép đi từ đơn đến kiện, từ kiện đến hồ sơ cảnh báo và từ kết quả giao đến POD, COD tương ứng. Không bắt người xử lý tìm kiếm các mã rời rạc rồi tự đoán chúng có cùng một sự việc hay không.

## 4. Luồng nghiệp vụ: ghi nhận, tạm giữ, chuyển xử lý và quyết định

### 4.1. Các bước chính

```mermaid
flowchart TD
    A["Nhận bản ghi và giữ bằng chứng gốc"] --> B["Kiểm tra trùng và dữ liệu bắt buộc"]
    B --> C{"Xác định được phạm vi và quy ước?"}
    C -- Chưa --> D["Mở hồ sơ cần xác minh và chuyển đầu mối"]
    C -- Có --> E{"Nhãn ngoài quy ước hợp đồng?"}
    E -- Có --> F["Ghi cảnh báo và tạm giữ bước đã quy định"]
    E -- Không --> G["Ghi lịch sử; không tự gỡ tạm giữ cũ"]
    F --> H["Định tuyến người phụ trách và yêu cầu xem xét"]
    D --> H
    H --> I["Người có thẩm quyền ra quyết định có bằng chứng"]
    I --> J["Cập nhật đúng phạm vi và lưu dấu vết"]
```

“Tạm giữ” trong bài là **ràng buộc trên thao tác nghiệp vụ của kiện**, chẳng hạn chưa cho xác nhận một lần bàn giao đang chờ. Đây không phải chỉ dẫn di chuyển, thay đổi điều kiện môi trường hoặc can thiệp vào nguồn dữ liệu.

**Bước 1: ghi nhận và bảo toàn nguồn.** Lưu sự kiện trước khi tạo kết quả tổng hợp. Nếu có lỗi liên kết, vẫn giữ dữ liệu để xử lý ngoại lệ. Một bản ghi thiếu dữ kiện không được biến thành “đạt quy ước”.

**Bước 2: kiểm tra tính duy nhất và khả năng áp dụng.** Xác định bản gửi lại, kiện hoặc phạm vi có hiệu lực và phiên bản quy ước tương ứng. Bản gửi lại được ghi nhận lần tiếp nhận nếu cần nhưng không làm phát sinh cùng một quyết định tạm giữ lần nữa. Nếu nội dung khác nhau nhưng cùng mã sự kiện, mở ngoại lệ mâu thuẫn dữ liệu thay vì tùy ý giữ phiên bản cuối cùng.

**Bước 3: xác lập phạm vi ảnh hưởng.** Đối chiếu nhật ký quét và lần bàn giao đã được xác nhận. Với `K-508-A`, phải biết kiện còn thuộc kho, đã thuộc bên trung chuyển hay đã có POD. Nếu bằng chứng không thống nhất, hiển thị tình trạng cần xác minh và chuyển đầu mối; không dùng vị trí dự kiến trong kế hoạch làm vị trí đã xác nhận.

**Bước 4: áp dụng ràng buộc hợp đồng.** Trong tình huống giả lập, nhãn `NHAN_NGOAI_QUY_UOC` hợp lệ của một kiện chưa giao mở hồ sơ cảnh báo và chặn xác nhận bàn giao mới của kiện đó. Các thao tác lưu bằng chứng, bổ sung hồ sơ, đọc lịch sử và đối soát không bị chặn. Kiện khác chỉ tiếp tục nếu quy tắc giao một phần cho phép và có đủ căn cứ độc lập.

**Bước 5: giao người xử lý và chuyển cấp.** Người phụ trách nhận hồ sơ với mã kiện, bước đang bị chặn, nơi chịu trách nhiệm theo bằng chứng, nhãn hợp đồng và dữ liệu còn thiếu. Quá mốc phản hồi nội bộ đã thỏa thuận thì chuyển cấp theo ma trận trách nhiệm. Mốc phản hồi là cam kết điều phối xử lý, không phải một giới hạn bảo quản hàng.

**Bước 6: ghi quyết định có thẩm quyền.** Quyết định có thể giữ nguyên ràng buộc để bổ sung bằng chứng hoặc cho phép tiếp tục bước xác định sau khi hoàn tất việc xem xét theo hợp đồng. Nó phải chỉ rõ kiện, hồ sơ, thao tác được phép và căn cứ. Một quyết định cho chặng này không mặc nhiên áp dụng cho cảnh báo mới, kiện khác hoặc một lần giao khác.

**Bước 7: cập nhật và theo dõi đến khi đóng hồ sơ.** Kiểm tra các ràng buộc còn hiệu lực trước khi cho bước sau tiếp tục. Thông báo kết quả đến các bên có nhiệm vụ liên quan và giữ lịch sử ai đã được thông báo. Đóng hồ sơ cảnh báo chỉ là hoàn thành việc xem xét hồ sơ đó; nó không tự tạo POD, xóa lệch COD hoặc kết thúc nghĩa vụ của đơn hàng.

### 4.2. Quyền quyết định cần tách khỏi quyền thao tác

| Vai trò | Được thực hiện trong tình huống | Không được mặc nhiên thực hiện |
|---|---|---|
| Nhân viên kho hoặc giao nhận | Ghi nhận quét, tải bằng chứng được phép, xác nhận đã nhận việc xử lý | Tự xóa cảnh báo hoặc coi một nhãn mới là quyền tiếp tục |
| Điều phối | Xác định người phụ trách, rà soát kế hoạch và gửi hồ sơ lên cấp phù hợp | Đổi bằng chứng gốc để phù hợp với lịch trình |
| Người xét duyệt được phân quyền theo hợp đồng | Ra quyết định trên phạm vi cụ thể, có lý do và bằng chứng | Phê duyệt một phạm vi không được giao quyền hoặc làm mất lịch sử |
| Người đối soát COD | Xác nhận số tiền theo kiện, lập hồ sơ lệch và ghi điều chỉnh được duyệt | Dùng số tiền khớp làm lý do đóng cảnh báo của kiện |
| Bộ phận chăm sóc khách hàng | Xem trạng thái phù hợp quyền, truyền đạt nội dung đã được duyệt | Kết luận hàng hỏng, quy trách nhiệm hoặc hứa bồi thường chỉ từ nhãn cảnh báo |

BA cần hỏi rõ chức danh thực tế, quyền thay thế khi vắng người và quy tắc kiểm soát quyền. Không ghi chung “quản lý xử lý” rồi để mỗi điểm kho hiểu một cách khác nhau.

## 5. Quy tắc chuyển trạng thái và các trường hợp dễ làm sai

### 5.1. Dùng nhiều trục trạng thái

Không nên đặt mọi kết quả vào một trường duy nhất như `status = LOI`. Cần phân biệt tối thiểu:

| Trục | Ví dụ giá trị trong bài | Nguồn làm thay đổi |
|---|---|---|
| Tiến độ kiện | Đã nhận tại kho, chờ bàn giao, đang thực hiện giao, đã giao | Sự kiện logistics được chấp nhận và bằng chứng tương ứng |
| Hồ sơ cảnh báo | Mở, cần xác minh, đang xem xét, đã có quyết định, đã đóng | Luồng xử lý hồ sơ và quyền phê duyệt |
| Ràng buộc nghiệp vụ | Không có ràng buộc, đang giữ bước bàn giao, đã gỡ ràng buộc cụ thể | Quy tắc hợp đồng hoặc quyết định được phép |
| Kết quả lần giao | Chưa thực hiện, giao một phần, hoàn thành theo phạm vi | Danh sách kiện thực giao và POD |
| COD | Chưa phát sinh nghĩa vụ, chờ đối soát, khớp, đang có lệch | Phân bổ nghĩa vụ, ghi nhận thu và bảng kê đối soát |
| Tình trạng dữ liệu | Đủ căn cứ, đến muộn, thiếu liên kết, có mâu thuẫn | Kiểm tra chất lượng dữ liệu và bổ sung bằng chứng |

Một kiện có thể vừa “đã giao” vừa có “hồ sơ cảnh báo đang xem xét” nếu cảnh báo đến muộn sau khi giao. Hệ thống phải thể hiện cả hai sự thật. Không lùi kiện về “chưa giao” để làm cho bộ trạng thái trông tuyến tính.

### 5.2. Bảng quyết định nghiệp vụ

| Tình huống | Quy tắc xử lý | Điều không được tự suy diễn |
|---|---|---|
| Cảnh báo hợp lệ đến trước bàn giao | Mở hoặc nối vào hồ sơ phù hợp, giữ bước bàn giao của đúng kiện theo hợp đồng | Cả đơn và mọi kiện khác đều bị lỗi |
| Cùng sự kiện được gửi lại, nội dung không đổi | Không nhân đôi hồ sơ, ràng buộc hoặc thông báo cùng loại; giữ dấu nhận lại theo yêu cầu truy vết | Hai lần nhận nghĩa là có hai lần vi phạm |
| Cùng mã sự kiện nhưng nội dung mâu thuẫn | Giữ cả phiên bản, gắn cờ mâu thuẫn và chuyển xác minh | Phiên bản đến sau luôn đúng |
| Nhãn trong quy ước xuất hiện sau một cảnh báo mở | Ghi thêm bằng chứng; ràng buộc cũ chỉ được gỡ qua luồng quyết định hợp lệ | Nhãn mới tự động xóa lịch sử cảnh báo |
| Nhãn cũ đến sau nhãn mới | Đặt vào dòng thời gian theo thời điểm khai báo, ghi rõ đến muộn và xem xét tác động | Thứ tự hệ thống nhận luôn là thứ tự xảy ra |
| Chưa có dữ liệu do mất kết nối | Hiển thị thiếu dữ liệu theo quy tắc hợp đồng; chuyển người xử lý nếu cần | Không có dữ liệu tương đương không có cảnh báo |
| Không xác định được liên kết nguồn với kiện | Mở ngoại lệ liên kết; giữ bằng chứng và xác định phạm vi trước khi kết luận | Chọn một kiện theo tên gần giống |
| Cảnh báo đến sau POD đã chấp nhận | Mở hồ sơ xem xét sau giao, giữ POD và lịch sử; chuyển người phụ trách thích hợp | Tự hủy POD hoặc tạo một lần giao thất bại trong quá khứ |
| Đã có quyết định cho phép tiếp tục nhưng còn một ràng buộc độc lập | Chỉ gỡ ràng buộc được quyết định bao phủ; kiểm tra các ràng buộc còn lại | Một phê duyệt đóng mọi vấn đề của kiện |
| Phát sinh yêu cầu hoàn hàng | Tạo hoặc nối hồ sơ hoàn theo ủy quyền và bằng chứng riêng | Cảnh báo tự nó đã là lệnh hoàn hàng |

### 5.3. Thứ tự sự kiện không thể chỉ dựa vào đồng hồ

BA phải xác định cách doanh nghiệp đánh giá dấu thời gian và bằng chứng. `occurredAt` giúp đặt sự kiện vào bối cảnh nhưng có thể chưa được xác minh; `receivedAt` chứng minh lúc hệ thống nhận được bản ghi nhưng không chứng minh lúc sự việc thực sự xảy ra. Khi hai nguồn xung đột, giữ tình trạng “cần xác minh thứ tự” thay vì tự giải bằng cách sắp xếp một cột thời gian.

Một sự kiện đến muộn có thể yêu cầu xem lại quyết định đã đưa ra. Quy trình cần ghi quyết định nào cần tái xem xét và ai chịu trách nhiệm, không tự sửa mọi trạng thái lịch sử. Ví dụ, nếu bằng chứng mới cho thấy nhãn cảnh báo đã được khai báo trước một lần bàn giao đã xác nhận, hệ thống mở việc đối chiếu hồ sơ bàn giao. Kết quả đối chiếu được ghi bổ sung có dấu vết; không xóa bàn giao cũ rồi tạo lại cho khớp báo cáo.

### 5.4. Khi thao tác giao nhận và tạm giữ xảy ra gần nhau

Yêu cầu ở mức nghiệp vụ là: trước khi xác nhận bàn giao có hiệu lực, hệ thống phải kiểm tra các ràng buộc đang có hiệu lực của kiện. Nếu cảnh báo đã được chấp nhận trước bước xác nhận đó, kết quả bàn giao không được ghi thành công trái quy tắc. BA không cần quy định kỹ thuật triển khai cơ chế kiểm tra, nhưng phải mô tả kết quả mong muốn và dấu vết khi hai yêu cầu cạnh tranh.

Nếu bàn giao đã được chấp nhận trước khi hệ thống nhận cảnh báo đến muộn, đó là ca xem xét sau bàn giao, không phải bằng chứng hệ thống đã biết cảnh báo rồi cố tình bỏ qua. Phải phân biệt hai trường hợp này trong nghiệm thu, báo cáo và phân công trách nhiệm.

## 6. Sản phẩm mẫu: hai kiện, một cảnh báo, một lần giao một phần

### 6.1. Dữ kiện đầu vào giả lập

Đơn `DH-508` gồm hai kiện hàng trang trí trơ, cùng vận đơn `VD-508`:

| Kiện | Phần nghĩa vụ COD được phân bổ theo hợp đồng giả lập | Liên kết nguồn | Trạng thái ban đầu |
|---|---:|---|---|
| `K-508-A` | 120.000 đồng | `SRC-07`, liên kết `LK-07-03` đã được xác minh | Đã nhận tại kho |
| `K-508-B` | 80.000 đồng | Không nằm trong phạm vi `LK-07-03` | Đã nhận tại kho |
| Tổng đơn | 200.000 đồng | Không dùng để mở rộng phạm vi cảnh báo | Chưa kiện nào được giao |

Các giả định hợp đồng của ca này:

- Được giao một phần theo kiện; chỉ những kiện có POD được chấp nhận mới phát sinh phần COD phải thu tương ứng trong lần giao đó.
- Nhãn ngoài quy ước hợp lệ của một kiện chưa giao giữ bước xác nhận bàn giao mới của chính kiện đó.
- Nhãn trong quy ước, quét lại mã hoặc gửi lại sự kiện không tự gỡ ràng buộc.
- Gỡ ràng buộc cần quyết định của người được phân quyền theo hồ sơ, có căn cứ và phạm vi rõ ràng.
- Cảnh báo không phải kết luận về chất lượng, nguyên nhân hoặc nghĩa vụ bồi thường.

Các giả định trên chỉ thuộc ca học tập, không đại diện cho mọi mô hình COD hoặc hợp đồng logistics.

### 6.2. Nhật ký nghiệp vụ

| Mốc | Sự kiện và bằng chứng | Kết quả cần có |
|---|---|---|
| D1 08:00 | Hai bản quét nhận kho riêng cho A và B; bằng chứng liên kết nguồn của A có hiệu lực | Cả hai kiện đã nhận; chưa có POD hoặc khoản thu |
| D1 08:11 | Nhận `EV-DEMO-021`, khai báo xảy ra 08:10, nhãn ngoài quy ước cho A | Mở `CB-508-A`; giữ bước bàn giao mới của A; chỉ định đầu mối đang giữ kiện theo bằng chứng |
| D1 08:12 | Nhận bản ghi mới cho A mang nhãn trong quy ước | Bổ sung hồ sơ; A vẫn bị giữ vì chưa có quyết định gỡ |
| D1 08:15 | Nhận lại `EV-DEMO-021`, nội dung không đổi | Không tạo cảnh báo thứ hai hoặc gửi lặp yêu cầu xử lý như một sự cố mới |
| D1 08:20 | Có yêu cầu xác nhận bàn giao cả A và B; chưa có quyết định với A | Không xác nhận bàn giao A; B được xử lý riêng nếu các điều kiện độc lập còn lại đều đạt |
| D1 09:00 | `LG-508-01` ghi B đang được thực hiện giao; A có lý do chưa đưa vào phần thực giao | Không đổi A sang đang giao chỉ vì cùng vận đơn |
| D1 09:20 | POD được chấp nhận của B, danh sách thực nhận chỉ có B; ghi nhận thu 70.000 đồng | B đã giao; lần giao là giao một phần; phần COD của B đang có lệch |
| D1 09:30 | Nhận bản ghi của A khai báo lúc 08:09, nhãn trong quy ước, được đánh dấu đến muộn | Đặt bản ghi trước cảnh báo 08:10 trong lịch sử khi đủ căn cứ; không gỡ ràng buộc hiện tại |
| D1 10:00 | Chưa có quyết định cho A; bảng kê thu hộ của B đã được lập | A vẫn chờ xem xét; B đã giao và có hồ sơ lệch COD; đơn chưa hoàn tất |

Trong bảng, A và B lần lượt là `K-508-A` và `K-508-B`. Không có dữ kiện nào cho phép kết luận hàng trong A bị hỏng. Chưa có bằng chứng cho phép xác định một bên phải bồi thường.

### 6.3. Kết quả tổng hợp đúng ở D1 10:00

**Về hàng hóa:** một trong hai kiện đã giao có POD. Kiện A chưa giao và đang bị giữ bước bàn giao theo hồ sơ cảnh báo. Vận đơn và đơn hàng hiển thị hoàn thành một phần theo kiện, không hiển thị “đã giao toàn bộ”.

**Về cảnh báo:** một hồ sơ `CB-508-A` đang mở với một ràng buộc liên quan đến A. Bản gửi lại không làm tăng số sự kiện cảnh báo duy nhất. Các nhãn bổ sung nằm trong lịch sử, không thay thế bằng chứng ban đầu.

**Về COD:** phần phải thu trong lần giao đã được chấp nhận là 80.000 đồng cho B. Số ghi nhận đã thu là 70.000 đồng. Khoản thiếu cần đối soát là:

```text
COD phải thu của các kiện có POD trong lần giao = 80.000 đồng
COD ghi nhận đã thu trong cùng phạm vi           = 70.000 đồng
Chênh lệch thiếu cần đối soát                    = 10.000 đồng
```

Không lấy 200.000 trừ 70.000 rồi kết luận thiếu thu 130.000 đồng cho lần giao này. Phần 120.000 đồng của A chưa phát sinh nghĩa vụ thu trong lần giao theo giả định đã nêu. Nó vẫn là nghĩa vụ tiềm năng của phần chưa giao, cần theo dõi riêng chứ không bị xóa khỏi đơn.

Nếu sau đó có ghi nhận bổ sung hoặc điều chỉnh tiền, phải có bằng chứng và luồng phê duyệt tương ứng. Đóng hồ sơ cảnh báo của A không tự sửa bảng kê của B; đối soát đủ tiền của B cũng không gỡ ràng buộc của A.

### 6.4. Một biến thể độc lập về mất kết nối

Đây là ca thay thế để kiểm thử, **không cộng dồn** với số tiền hoặc kết quả của nhật ký trên. Giả sử một lần giao khác có POD được tạo trong lúc mất kết nối và chỉ được hệ thống nhận sau khi đã nhận cảnh báo liên quan đến cùng kiện.

Hệ thống phải lưu riêng thời điểm được khai báo của POD và thời điểm nhận POD. Trước khi công nhận kết quả giao, kiểm tra tính hợp lệ, thẩm quyền, phạm vi kiện và các bằng chứng mâu thuẫn theo quy tắc dự án. Nếu không đủ căn cứ để xác định thứ tự, đưa hồ sơ vào xác minh. Không chọn “giao thành công” chỉ vì POD vừa đồng bộ đến, cũng không tự xóa POD vì cảnh báo đã đến trước trên máy chủ.

BA cần đặc tả cả trạng thái tạm thời người điều phối thấy khi chưa đồng bộ và cách cập nhật sau đối chiếu. Các sự kiện không được âm thầm biến mất sau khi kết nối trở lại.

### 6.5. Hồ sơ đầu ra và lý do chọn thiết kế

Bộ đầu ra của ca chính tại D1 10:00 gồm nhật ký ở mục 6.2, kết quả tính COD ở mục 6.3 và bản chốt phạm vi dưới đây. Đây là trạng thái kết thúc của lượt rà soát, **không phải kết luận rằng mọi việc của đơn đã hoàn thành**.

| Hồ sơ | Kết quả bàn giao cho người xử lý tiếp | Việc còn mở và đầu mối chức năng |
|---|---|---|
| `CB-508-A`, kiện `K-508-A` | Một hồ sơ cảnh báo đang mở; giữ xác nhận bàn giao mới; tham chiếu `EV-DEMO-021`, `LK-07-03` và lịch sử nhãn bổ sung | Người xét duyệt theo hợp đồng xem xét bằng chứng; điều phối theo dõi việc nhận xử lý; chưa có quyết định gỡ |
| `LG-508-01`, kiện `K-508-B` | POD được chấp nhận chỉ cho B; kết quả lần giao một phần; A không thuộc danh sách thực nhận | Đối soát COD theo B: phải thu 80.000 đồng, đã ghi nhận 70.000 đồng, thiếu 10.000 đồng |
| `DH-508`, `VD-508` | Một trong hai kiện đã giao; chưa hoàn tất toàn bộ; không có lệnh hoàn hàng được suy ra từ cảnh báo | Theo dõi riêng 120.000 đồng chưa phát sinh của A và khoản lệch đã phát sinh của B |

Ba lựa chọn thiết kế quyết định tính đúng của đầu ra:

1. **Giữ theo kiện và bước, không theo tên đơn:** liên kết chỉ bao phủ A nên cảnh báo không lan sang B. Nhờ vậy giao một phần có bằng chứng vẫn được phản ánh đúng mà không che mất việc A còn bị giữ.
2. **Tách sự kiện, ràng buộc và quyết định:** nhãn trong quy ước mới hơn chỉ bổ sung lịch sử; bản gửi lại không nhân đôi hồ sơ. Thiết kế này ngăn một bản cập nhật dữ liệu bị hiểu nhầm thành phê duyệt tiếp tục.
3. **Đối soát tiền theo phạm vi POD và hợp đồng:** COD đã phát sinh của B được tính riêng với phần chưa giao của A. Vì thế khoản thiếu 10.000 đồng có đúng căn cứ, không bị phóng đại thành 130.000 đồng.

Nhánh biên ở mục 6.4 dùng một hồ sơ độc lập: khi thời điểm POD ngoại tuyến và cảnh báo chưa đủ tin cậy, đầu ra là hồ sơ cần xác minh thứ tự, bằng chứng được giữ và người phụ trách được xác định. Không ép hồ sơ đó thành kết quả của ca chính để có một kết luận nhanh.

## 7. Chuyển thành yêu cầu và tiêu chí nghiệm thu

### 7.1. Một số yêu cầu đủ cụ thể để kiểm thử

**YC-01 — Truy vết phạm vi:** từ hồ sơ cảnh báo phải xem được kiện hoặc phạm vi chưa xác minh, phiên bản liên kết, bản ghi nguồn, quét liên quan và lần bàn giao có bằng chứng. Không dùng đơn hàng làm đơn vị tạm giữ thay cho kiện nếu hợp đồng quy định theo kiện.

**YC-02 — Tính duy nhất:** xử lý lại cùng sự kiện không tạo thêm ràng buộc có cùng nguyên nhân và phạm vi. Các bản ghi khác nhau vẫn được lưu riêng dù có cùng nhãn; cơ chế nhóm thành hồ sơ phải có quy tắc được chấp thuận.

**YC-03 — Kiểm soát bước tiếp theo:** khi ràng buộc có hiệu lực, bước bị giữ không được xác nhận thành công. Màn hình nêu đúng lý do, hồ sơ liên quan và đầu mối, nhưng vẫn cho phép lưu bằng chứng phù hợp quyền.

**YC-04 — Quyết định có thể truy vết:** gỡ ràng buộc cần người được phân quyền, căn cứ và phạm vi; không xóa lịch sử. Nếu còn ràng buộc độc lập thì kiện vẫn không được tiếp tục bước đang bị ràng buộc đó chặn.

**YC-05 — Đồng bộ và đến muộn:** giữ hai mốc thời gian, thông tin chất lượng dữ liệu và lịch sử quyết định. Sự kiện đến muộn không tự ghi đè kết quả đã được chấp nhận; nó khởi tạo việc đối chiếu phù hợp.

**YC-06 — Tách kết quả giao và thu hộ:** hiển thị POD, danh sách kiện thực giao, nghĩa vụ COD phát sinh theo hợp đồng và khoản lệch. Không gộp chênh lệch tiền với cảnh báo dữ liệu thành một lý do duy nhất.

### 7.2. Tiêu chí nghiệm thu theo tình huống

| Mã | Cho trước | Khi | Thì cần quan sát được |
|---|---|---|---|
| AC-01 | A chưa giao; liên kết và quy ước hợp lệ; chưa có hồ sơ cảnh báo | Nhận nhãn ngoài quy ước của A | Có hồ sơ liên kết đến sự kiện; bước bàn giao mới của A bị giữ; B không bị gắn cảnh báo theo A |
| AC-02 | Đã xử lý `EV-DEMO-021` | Nhận lại cùng mã và cùng nội dung | Vẫn một hồ sơ và một ràng buộc tương ứng; có dấu nhận lại nếu được yêu cầu; không gửi lặp như một cảnh báo mới |
| AC-03 | A đang bị giữ; người dùng chỉ có quyền ghi nhận kho | Người dùng yêu cầu tiếp tục bàn giao | Yêu cầu không được chấp nhận; hiển thị lý do và đầu mối; không thay đổi bằng chứng nguồn |
| AC-04 | A đang bị giữ chưa có quyết định | Nhận nhãn trong quy ước mới hơn | Nhãn được thêm vào lịch sử; ràng buộc vẫn có hiệu lực |
| AC-05 | A đang bị giữ | Nhận một nhãn cũ hơn nhưng đến muộn | Giữ cả thời điểm khai báo và tiếp nhận; đánh dấu đến muộn; không ghi đè trạng thái hiện tại một cách mù quáng |
| AC-06 | Sự kiện không có liên kết đủ tin cậy | Hệ thống tiếp nhận bản ghi | Bằng chứng được lưu; có ngoại lệ cần xác minh và người phụ trách; không xác nhận một kiện tùy chọn đã vi phạm |
| AC-07 | A bị giữ; hợp đồng cho giao một phần; B đủ điều kiện độc lập | POD chỉ chấp nhận B trong `LG-508-01` | B đã giao; A chưa giao; lần giao và đơn thể hiện một phần; POD không tự mở rộng sang A |
| AC-08 | B có COD phát sinh 80.000 đồng và ghi nhận thu 70.000 đồng | Lập bảng kê của lần giao B | Có khoản thiếu 10.000 đồng gắn với B và lần giao; không tính phần 120.000 đồng chưa phát sinh của A thành thiếu thu |
| AC-09 | Kiện đã có POD hợp lệ; sau đó mới nhận cảnh báo cũ | Xử lý cảnh báo đến muộn | POD và lịch sử giao được giữ; mở hồ sơ xem xét sau giao; không tự đổi thành chưa giao hoặc tạo hoàn hàng |
| AC-10 | Có hai ràng buộc độc lập đối với cùng kiện | Phê duyệt gỡ đúng một ràng buộc | Chỉ ràng buộc được nêu trong quyết định được gỡ; bước còn bị ràng buộc khác chặn vẫn chưa thể tiếp tục |
| AC-11 | Cùng mã sự kiện nhưng nội dung hai lần nhận khác nhau | Hệ thống nhận phiên bản mâu thuẫn | Giữ được hai nội dung và dấu thời gian; có cờ xác minh; không tự chọn bản cuối để đóng cảnh báo |
| AC-12 | Một yêu cầu bàn giao và một cảnh báo được xử lý gần nhau | Cảnh báo đã có hiệu lực trước bước xác nhận bàn giao | Kết quả bàn giao không được chấp nhận trái ràng buộc; có dấu vết để phân biệt với ca cảnh báo thực sự đến muộn |

Với mỗi tiêu chí, bộ dữ liệu kiểm thử cần chỉ rõ quyền người dùng, phạm vi kiện, quy ước hợp đồng và bằng chứng nào được chấp nhận. Chỉ kiểm tra màu sắc hiển thị hoặc việc có nhận thông báo chưa đủ để nghiệm thu tác động nghiệp vụ.

## 8. Khai thác yêu cầu với vận hành và theo dõi hiệu quả

### 8.1. Câu hỏi BA cần chốt với từng đầu mối

**Với vận hành kho và điều phối:** bước nào chính xác bị giữ, ai đang giữ kiện theo bằng chứng nào, ai nhận việc khi cảnh báo đến giữa hai lần bàn giao, và quy tắc giao một phần có áp dụng cho hợp đồng đang xét không? Khi vị trí kế hoạch khác lần quét có bằng chứng, ai chịu trách nhiệm xác minh?

**Với người quản lý hợp đồng:** nhãn đầu vào mang ý nghĩa gì, phiên bản nào áp dụng, mốc phản hồi và tuyến chuyển cấp là gì? Quyết định cho phép tiếp tục cần những bằng chứng và cấp quyền nào? Không để quy định quan trọng chỉ tồn tại trong trao đổi miệng.

**Với bộ phận giao nhận:** kết quả được ghi theo kiện hay toàn vận đơn, POD liệt kê kiện thực nhận bằng cách nào, và quy tắc xử lý khi bằng chứng đến muộn ra sao? Một lần giao chưa hoàn thành phải ghi lý do ở đâu để người sau không hiểu nhầm là giao thất bại do người nhận?

**Với đối soát:** nghĩa vụ COD phát sinh khi nào, phân bổ cho kiện thế nào, điều chỉnh và lệch tiền nằm trong hồ sơ nào? Tránh dùng số tiền toàn đơn nếu hợp đồng của ca chỉ phát sinh nghĩa vụ theo phần đã giao.

**Với đầu mối dữ liệu:** mã sự kiện có duy nhất trong phạm vi nào, phiên bản liên kết có lịch sử không, dữ liệu thiếu hoặc mâu thuẫn được biểu diễn thế nào? Đây là câu hỏi về khả năng chứng minh sự kiện, không phải yêu cầu thay đổi thiết bị để làm cảnh báo biến mất.

### 8.2. Màn hình hồ sơ nên giúp người xử lý trả lời điều gì?

Một hồ sơ hữu ích trả lời được: kiện nào bị ảnh hưởng, bằng chứng nào xác định phạm vi, bên nào đang có trách nhiệm xử lý, bước nào đang bị giữ, dữ liệu nào đến muộn, còn thiếu gì và ai có quyền quyết định. Tách rõ “bản ghi nguồn”, “đánh giá theo hợp đồng” và “quyết định nghiệp vụ” để người xem không nhầm một thông báo tự động với quyết định đã được phê duyệt.

Thông tin dành cho khách hàng chỉ thể hiện trạng thái dịch vụ và nội dung đã được phép cung cấp. Một thông báo nội bộ có thể viết: “Kiện K-508-A đang chờ xem xét hồ sơ điều kiện hợp đồng; bước bàn giao mới đang được giữ; chưa có kết luận về hàng hóa.” Không đổi câu này thành “hàng đã hỏng” khi chưa có căn cứ và thẩm quyền.

### 8.3. Chỉ số theo dõi phải có định nghĩa đếm

| Chỉ số | Định nghĩa cần thống nhất | Bẫy thường gặp |
|---|---|---|
| Số sự kiện cảnh báo duy nhất | Đếm sự kiện sau quy tắc nhận dạng trùng | Đếm mọi lần gửi lại làm tăng giả số cảnh báo |
| Số hồ sơ đang mở | Đếm hồ sơ chưa hoàn tất theo quy tắc đóng | Đếm một hồ sơ gộp nhiều sự kiện như nhiều vụ độc lập |
| Thời gian chưa có người nhận việc | Từ mốc hệ thống nhận đủ điều kiện mở việc đến mốc nhận phụ trách | Dùng thời điểm khai báo cũ để đánh giá thời gian đội vận hành đã biết |
| Thời gian bị giữ nghiệp vụ | Các khoảng ràng buộc có hiệu lực của từng kiện và bước | Cộng chồng nhiều ràng buộc rồi gọi là thời gian kiện bị giữ thực tế |
| Tỷ lệ hồ sơ thiếu liên kết | Hồ sơ chưa xác định được phạm vi trên tổng hồ sơ thuộc cùng kỳ và phạm vi báo cáo | Chuyển hồ sơ không xác định sang trạng thái đạt để làm đẹp tỷ lệ |
| Số ca bàn giao trái ràng buộc đã có hiệu lực | Ca đã được đối chiếu với thời điểm quyết định và bằng chứng | Gộp cảnh báo thực sự đến muộn vào cùng nhóm rồi quy trách nhiệm sai |
| Số lần giao một phần có lệch COD | Lần giao có POD một phần và chênh lệch theo nghĩa vụ đã phát sinh | Dùng tổng COD toàn đơn làm mẫu đối soát |

Các chỉ số giúp tìm điểm nghẽn điều phối và chất lượng dữ liệu. Không dùng chúng để suy ra mức độ hư hỏng, chất lượng hàng hoặc trách nhiệm pháp lý từ một nhãn giả lập.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả nghiệp vụ | Cách sửa cụ thể |
|---|---|---|
| Nhận cảnh báo của A rồi đặt toàn `DH-508` thành giao thất bại | Dùng đơn thay cho kiện làm mất kết quả giao độc lập của B | Sai: mọi kiện đều lỗi. Đúng: giữ bước của A theo liên kết, tổng hợp đơn một phần theo POD của từng kiện |
| Nhãn trong quy ước đến sau làm cảnh báo biến mất | Trộn bằng chứng đầu vào với quyết định, dẫn đến bàn giao chưa được duyệt | Thêm nhãn vào lịch sử; chỉ gỡ ràng buộc được nêu trong quyết định có thẩm quyền và còn phải kiểm tra ràng buộc khác |
| Mỗi lần nhận lại cùng sự kiện mở một hồ sơ mới | Không xác định phạm vi duy nhất của mã nguồn, làm tăng giả số cảnh báo và việc xử lý | Chốt khóa nhận dạng với nguồn; cùng mã và cùng nội dung không nhân đôi tác động; cùng mã khác nội dung chuyển xác minh, giữ cả hai bản |
| Cập nhật liên kết hiện tại rồi gắn sự kiện cũ cho kiện mới | Không lưu lịch sử hiệu lực, dẫn đến giữ nhầm kiện và giao sai đầu mối | Tra phiên bản liên kết tại thời điểm sự kiện được khai báo; nếu thời điểm hoặc liên kết chưa tin cậy thì đánh dấu cần xác minh |
| Coi chưa có dữ liệu là nhãn trong quy ước | Nhầm mất kết nối với bằng chứng đáp ứng hợp đồng, làm báo cáo che mất khoảng trống dữ liệu | Hiển thị tình trạng thiếu dữ liệu; giữ dấu nhận, giao đầu mối và áp dụng đúng quy tắc hợp đồng, không tự sinh nhãn đạt |
| Coi quét lại kiện là POD hoặc quyền bỏ giữ | Trộn thao tác ghi nhận với kết quả giao và thẩm quyền xét duyệt | Lưu quét theo quy tắc riêng; kiểm tra ràng buộc khi xác nhận bước; yêu cầu POD đúng danh sách kiện và quyết định gỡ độc lập |
| Dùng 200.000 trừ 70.000 để báo thiếu thu của lần chỉ giao B | Lấy COD toàn đơn thay cho nghĩa vụ đã phát sinh theo phần giao | Trong ca mẫu: 80.000 trừ 70.000 bằng thiếu 10.000 đồng của B; theo dõi riêng 120.000 đồng của A chưa phát sinh trong lần này |
| POD ngoại tuyến đến sau cảnh báo bị xóa hoặc tự công nhận ngay | Chỉ dựa vào thứ tự nhận, làm mất bằng chứng hoặc hợp thức hóa kết quả chưa đủ căn cứ | Giữ POD và hai mốc thời gian; đối chiếu liên kết, quyền và lịch sử quyết định; chuyển xác minh nếu thứ tự chưa rõ |

## Bài thực hành

Sáu bài dưới đây là các hồ sơ độc lập, tăng dần từ xác định phạm vi đến thiết kế nghiệm thu ngoại lệ. Mọi kiện đều chứa khối gốm trang trí trơ giả lập như giới hạn đầu bài; mọi nhãn là đầu vào theo hợp đồng tùy ý. Không cộng dồn sự kiện, tiền hoặc quyết định giữa các bài và ca mẫu.

### Bài 1. Xác định đúng phạm vi trước bàn giao

**Đầu vào:** đơn `DH-601`, vận đơn `VD-601` có `K-601-A` và `K-601-B`, cả hai đã nhận kho. Liên kết đã xác minh `LK-601` chỉ bao phủ A. D1 08:10 nhận sự kiện hợp lệ `EV-601` có nhãn ngoài quy ước cho A; hợp đồng giữ xác nhận bàn giao mới của đúng kiện và cho phép giao một phần. Đến 08:20 chưa kiện nào có bàn giao được chấp nhận, chưa có POD và chưa có quyết định gỡ.

**Đầu ra:** lập bảng hai dòng cho A và B, ghi tiến độ, hồ sơ cảnh báo, ràng buộc và việc được phép tiếp theo. Nêu vì sao không được gọi B là đã giao hoặc giữ B theo A.

### Bài 2. Tóm tắt giao một phần và đối soát COD

**Đầu vào:** `DH-602` có A phân bổ 120.000 đồng và B phân bổ 80.000 đồng; hợp đồng cho giao một phần và chỉ phát sinh COD của kiện có POD được chấp nhận. D1 10:00, A chưa giao, đang giữ bàn giao theo `CB-602-A`, chưa có quyết định gỡ; B đã có POD hợp lệ trong `LG-602-01`, ghi nhận thu 70.000 đồng. Chưa có đính chính hoặc khoản thu bổ sung.

**Đầu ra:** viết bản tóm tắt điều phối tối đa năm câu, kèm phép tính COD phát sinh, số đã ghi nhận và chênh lệch của lần giao. Tách phần tiền của A chưa phát sinh khỏi lệch đã phát sinh của B; không kết luận chất lượng hàng hoặc trách nhiệm bồi thường.

### Bài 3. Dữ liệu mới không đồng nghĩa được chuyển trạng thái

**Đầu vào:** `K-603` chưa giao; mọi liên kết đều hợp lệ và thời điểm khai báo đã được xác minh. `EV-603-1` ngoài quy ước xảy ra 08:10, nhận 08:11 và đã mở một ràng buộc bàn giao. `EV-603-2` trong quy ước xảy ra và nhận 08:12. `EV-603-1` được nhận lại không đổi lúc 08:15. `EV-603-3` trong quy ước xảy ra 08:09 nhưng nhận 09:30. Đến 10:00 không có quyết định gỡ; hợp đồng không cho nhãn mới tự gỡ ràng buộc.

**Đầu ra:** ghi thứ tự ba sự kiện duy nhất theo lúc xảy ra, liệt kê tác động của từng lần nhận và chốt số sự kiện ngoài quy ước duy nhất, số ràng buộc còn hiệu lực. Giải thích ít nhất hai lần nhận không được tự chuyển kiện sang được phép bàn giao.

### Bài 4. Phân biệt quét lặp và gửi lại cảnh báo

**Đầu vào:** `K-604` đang bị giữ bàn giao bởi `EV-604`. Hai thao tác quét mới `SCAN-604-1` và `SCAN-604-2` quét cùng mã kiện ở hai lần thao tác riêng; quy tắc nhật ký lưu chúng riêng. Sau đó nguồn gửi lại `EV-604` cùng nội dung; hợp đồng chỉ tạo một tác động giữ từ cùng sự kiện. Nhân viên kho chỉ có quyền ghi nhận quét, không có quyền phê duyệt gỡ giữ.

**Đầu ra:** viết hai tiêu chí Cho trước–Khi–Thì: một tiêu chí cho chuỗi quét và yêu cầu xác nhận bàn giao, một tiêu chí cho bản gửi lại cảnh báo. Mỗi tiêu chí nêu số bản ghi phù hợp, tác động nghiệp vụ và bằng chứng không được mất.

### Bài 5. Quyết định có phạm vi và phần còn thiếu

**Đầu vào:** `K-605` chưa giao, có hai ràng buộc độc lập `RG-605-1` và `RG-605-2`, cả hai đều chặn xác nhận bàn giao. Hồ sơ quyết định `QD-605-1` hợp lệ có người phê duyệt đúng quyền, căn cứ, thời điểm và phạm vi chỉ gỡ `RG-605-1`. Chưa có quyết định cho `RG-605-2`; bản ghi nhãn trong quy ước mới được bổ sung sau đó.

**Đầu ra:** chốt trạng thái từng ràng buộc và khả năng xác nhận bàn giao. Liệt kê dữ kiện hoặc quyết định còn thiếu trước khi gỡ ràng buộc thứ hai; viết một tiêu chí nghiệm thu chứng minh quyết định thứ nhất không mở rộng phạm vi.

### Bài 6. Thiết kế xử lý bằng chứng ngoại tuyến đến muộn

**Đầu vào:** `K-606` có POD ngoại tuyến `POD-606` khai báo tạo D1 09:00 nhưng được nhận lúc 11:00. Cảnh báo `EV-606` được nhận 10:00, khai báo xảy ra 08:50; độ tin cậy của thời điểm này chưa được xác minh. Chưa đủ nhật ký bàn giao để kết luận thứ tự; hợp đồng yêu cầu xem xét mâu thuẫn trước khi chấp nhận kết quả giao. Chưa có quyết định và không có dữ kiện COD trong bài này.

**Đầu ra:** thiết kế hồ sơ cần xác minh gồm ít nhất ba nhóm bằng chứng phải đối chiếu, người phụ trách theo vai trò, trạng thái tạm thời và ba việc hệ thống không được âm thầm sửa. Viết một tiêu chí nghiệm thu cho kết quả khi vẫn thiếu căn cứ, không tự tạo kết luận giao thành công, thất bại hoặc hoàn hàng.

<details>
<summary>Đáp án gợi ý cho Bài thực hành 1–6</summary>

**Bài 1.**

| Kiện | Tiến độ | Cảnh báo và ràng buộc | Bước tiếp theo |
|---|---|---|---|
| A | Đã nhận kho, chưa bàn giao | Hồ sơ từ `EV-601` mở; giữ xác nhận bàn giao mới | Lưu bằng chứng và chuyển xét duyệt, chưa xác nhận bàn giao |
| B | Đã nhận kho, chưa bàn giao | Không có cảnh báo được suy từ A; không bị giữ bởi `EV-601` | Kiểm tra điều kiện độc lập trước khi xử lý bàn giao |

`LK-601` chỉ bao phủ A nên không có căn cứ mở rộng cảnh báo sang B. B chưa có kết quả bàn giao hoặc POD, vì vậy khả năng được xử lý riêng không đồng nghĩa đã giao.

**Bài 2.** Bản tóm tắt phù hợp: “B đã giao trong LG-602-01 với POD được chấp nhận; A chưa giao, đang chờ xem xét CB-602-A và chưa được xác nhận bàn giao mới. COD phát sinh của B là 80.000 đồng, ghi nhận đã thu 70.000 đồng, thiếu 10.000 đồng cần đối soát. Phần 120.000 đồng của A chưa phát sinh trong lần này và tiếp tục được theo dõi riêng. Đơn chưa hoàn tất.” Phép tính là `80.000 − 70.000 = 10.000 đồng`; dùng tổng 200.000 đồng sẽ tính nhầm phần chưa giao thành thiếu thu.

**Bài 3.** Thứ tự xảy ra là `EV-603-3` lúc 08:09, `EV-603-1` lúc 08:10, `EV-603-2` lúc 08:12. Thứ tự nhận được giữ riêng: 08:11 mở ràng buộc; 08:12 thêm nhãn vào lịch sử nhưng không gỡ; 08:15 ghi dấu nhận lại nhưng không nhân đôi tác động; 09:30 ghi sự kiện đến muộn vào đúng vị trí lịch sử mà không ghi đè hiện tại. Kết quả có ba sự kiện duy nhất, trong đó một sự kiện ngoài quy ước và một ràng buộc còn hiệu lực. Hai nhãn trong quy ước không phải quyết định có thẩm quyền nên không tự cho phép bàn giao; bản gửi lại cũng không phải sự cố mới.

**Bài 4.** Tiêu chí thứ nhất: Cho trước `K-604` đang giữ và nhân viên chỉ có quyền quét; khi nhận hai thao tác quét riêng rồi nhân viên yêu cầu xác nhận bàn giao; thì nhật ký có hai bản quét theo quy tắc đã nêu, yêu cầu bàn giao không được chấp nhận, ràng buộc vẫn có hiệu lực và bằng chứng quét được giữ. Tiêu chí thứ hai: Cho trước `EV-604` đã được xử lý; khi nhận lại cùng mã và nội dung; thì vẫn một sự kiện cảnh báo duy nhất và một tác động giữ tương ứng, có dấu tiếp nhận lại để truy vết, không nhân đôi hồ sơ hay xóa bản gốc. Hai loại dữ liệu có khóa và ý nghĩa khác nhau: quét ghi nhận thao tác, gửi lại là tiếp nhận lại cùng sự kiện nguồn; không loại nào tạo POD hoặc quyền gỡ giữ.

**Bài 5.** `RG-605-1` đã được gỡ đúng phạm vi; `RG-605-2` còn hiệu lực nên chưa thể xác nhận bàn giao. Còn thiếu quyết định riêng bao phủ `RG-605-2`, căn cứ đáp ứng điều kiện hợp đồng, người có quyền, lý do, thời điểm và thao tác được phép; chưa thể tự điền một kết quả xét duyệt thuận lợi. Tiêu chí: Cho trước hai ràng buộc đều chặn bàn giao; khi áp dụng `QD-605-1` và thêm nhãn trong quy ước; thì chỉ `RG-605-1` đổi trạng thái, `RG-605-2` vẫn chặn, lịch sử cả hai và quyết định được giữ. Nhãn bổ sung là bằng chứng, không mở rộng phạm vi của quyết định đã có.

**Bài 6.** Hồ sơ liên kết `K-606`, `POD-606` và `EV-606`, giao điều phối phụ trách đối chiếu, chuyển người xét duyệt đúng quyền ra quyết định. Ba nhóm tối thiểu: (1) POD với danh sách kiện, người ghi nhận và điều kiện chấp nhận; (2) nhật ký quét/bàn giao và lịch sử liên kết nguồn; (3) hai mốc thời gian, độ tin cậy, cảnh báo và lịch sử quyết định có hiệu lực. Trạng thái là cần xác minh thứ tự, kết quả giao chưa được chấp nhận theo đề; ràng buộc và bằng chứng hiện có vẫn được hiển thị riêng, không biến khoảng trống dữ liệu thành kết luận. Không tự xóa POD, không ghi đè bản ghi nguồn, không sửa thời điểm quá khứ. Tiêu chí: Cho trước thiếu căn cứ về thứ tự; khi POD được nhận lúc 11:00; thì cả POD và cảnh báo được giữ với hai mốc thời gian, hồ sơ có người phụ trách và trạng thái cần xác minh, không tự công nhận giao thành công, giao thất bại hoặc tạo hoàn hàng. Lý do là thứ tự nhận không chứng minh thứ tự thực tế.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một đơn, một vận đơn và một lần giao không nhất thiết có cùng tập kiện đã hoàn thành?
2. Quyền “đóng hồ sơ cảnh báo” có đồng nghĩa quyền xác nhận giao hàng và đối soát COD không?
3. “Không nhận được dữ liệu” khác “đã nhận nhãn trong quy ước” ở bằng chứng nào?
4. Vì sao liên kết nguồn đang có hiệu lực hôm nay chưa đủ để giải thích một sự kiện cũ?
5. Khi hai lần nhận cùng mã sự kiện có nội dung khác nhau, vì sao không chọn bản đến cuối làm sự thật duy nhất?
6. Một nhãn ngoài quy ước hợp đồng có chứng minh bên đang giữ kiện gây thiệt hại hoặc phải bồi thường không?

<details>
<summary>Đáp án gợi ý cho Câu hỏi tự kiểm tra 1–6</summary>

1. **Vì chúng biểu diễn các phạm vi khác nhau.** Đơn chứa cam kết thương mại, vận đơn điều phối các kiện, còn lần giao ghi phạm vi thực hiện và POD cụ thể. Khi giao một phần, hoàn thành của một kiện không tự lan sang phần còn lại.
2. **Không.** Đóng hồ sơ chỉ kết thúc việc xem xét trong phạm vi quyết định; xác nhận giao cần POD đúng kiện, còn đối soát cần nghĩa vụ tiền và bảng kê. Phân quyền và bằng chứng của mỗi luồng phải được kiểm tra riêng.
3. **Một bên là khoảng trống dữ liệu, bên kia là bản ghi tồn tại có nhãn và quy ước xác định.** Mất kết nối không cung cấp bằng chứng đáp ứng hợp đồng; hệ thống phải thể hiện thiếu dữ liệu thay vì tự gắn nhãn đạt.
4. **Nguồn có thể đã đổi đối tượng liên kết.** Phải tra lịch sử hiệu lực tương ứng với thời điểm sự kiện được khai báo và độ tin cậy của thời điểm đó; dùng liên kết hiện tại có thể giữ nhầm kiện.
5. **Vì mã trùng nhưng nội dung khác là mâu thuẫn cần giải thích, không phải bản gửi lại thông thường.** Giữ cả phiên bản và dấu nhận để xác minh, đồng thời chỉ rõ quyết định nào từng dùng dữ liệu cũ; chọn bản cuối sẽ làm mất căn cứ kiểm toán.
6. **Không.** Nhãn chỉ là đầu vào của quy ước hợp đồng giả lập. Xác định bên phụ trách giúp giao việc xử lý, không tự chứng minh chất lượng hàng, nguyên nhân, thiệt hại hoặc nghĩa vụ bồi thường.

</details>

## Checklist nghiệm thu

- [ ] Phân biệt rõ mã đơn, kiện, vận đơn và lần giao; danh sách POD khớp tập kiện thực nhận.
- [ ] Truy được cảnh báo đến nguồn, phiên bản quy ước và liên kết có hiệu lực; ca thiếu hoặc chồng lấn liên kết đi vào xác minh.
- [ ] Lưu riêng quan sát nguồn, nhãn hợp đồng và quyết định; đính chính không ghi đè lịch sử.
- [ ] Ca gửi lại cùng mã/cùng nội dung không nhân đôi tác động; cùng mã/khác nội dung có hồ sơ mâu thuẫn giữ cả hai bản.
- [ ] Nhãn trong quy ước và quét lặp không tự gỡ giữ, tạo POD hoặc xác nhận bàn giao.
- [ ] Ràng buộc chặn đúng kiện, đúng thao tác; yêu cầu bàn giao khi đang bị giữ không được ghi thành công.
- [ ] Quyết định gỡ có quyền, căn cứ và phạm vi; nghiệm thu ca vẫn còn ràng buộc độc lập sau khi gỡ một ràng buộc.
- [ ] Giữ cả thời điểm khai báo và thời điểm nhận; ca đến muộn, sai thứ tự và mất kết nối không tự sửa POD hay trạng thái quá khứ.
- [ ] Giao một phần không kéo theo hoàn thành toàn đơn; COD tính theo nghĩa vụ đã phát sinh đúng hợp đồng và tách khoản chưa phát sinh.
- [ ] Hồ sơ cần xác minh có đầu mối, tuyến chuyển cấp và dấu vết nhận xử lý; thông tin hiển thị đúng quyền truy cập.
- [ ] Nhãn cảnh báo không tự kết luận chất lượng, quy lỗi, bồi thường hoặc tạo hoàn hàng; mọi hành động mới cần căn cứ và ủy quyền riêng.
- [ ] Dữ liệu học tập chỉ là hàng trang trí trơ và nhãn hợp đồng tùy ý; nội dung không đưa ngưỡng bảo quản thực, phục hồi hay can thiệp thiết bị.

## Tổng kết

Điểm cốt lõi của bài là thiết kế một luồng có thể chứng minh và kiểm soát được: **đúng kiện, đúng bằng chứng, đúng phạm vi tạm giữ, đúng người quyết định**. Cảnh báo hỗ trợ điều phối ngoại lệ; mọi kết luận tiếp theo phải dựa trên hợp đồng, thẩm quyền và hồ sơ tương ứng.

## Tài liệu tham khảo

Các nguồn chính thức dưới đây chỉ dùng cho mô tả sự kiện, nhật ký và truy vết bằng chứng minh bạch. Chúng không quy định ngưỡng bảo quản hoặc quyết định thay cho hợp đồng giả lập của bài.

1. [CloudEvents, dự án CNCF](https://cloudevents.io/): tra cách mô tả dữ liệu sự kiện thống nhất khi BA xác định thông tin nguồn, định danh và ngữ cảnh của bản ghi cảnh báo.
2. [W3C, PROV-DM: The PROV Data Model](https://www.w3.org/TR/prov-dm/): tra quan hệ giữa dữ liệu, hoạt động và chủ thể chịu trách nhiệm để mô tả nguồn gốc bằng chứng và căn cứ của quyết định.
3. [OpenTelemetry, Logs Data Model](https://opentelemetry.io/docs/specs/otel/logs/data-model/): tra mô hình bản ghi nhật ký và hai trường `Timestamp`/`ObservedTimestamp` để phân biệt thời điểm sự kiện với thời điểm quan sát. Khi áp dụng vào logistics phải định nghĩa riêng ý nghĩa `receivedAt`; không mặc định nó trùng mọi mốc quan sát kỹ thuật.
