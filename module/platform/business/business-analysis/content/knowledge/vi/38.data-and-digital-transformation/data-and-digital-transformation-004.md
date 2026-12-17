# Phân tích yêu cầu tích hợp và trao đổi dữ liệu giữa tổ chức

## 1. Mục tiêu và phạm vi

Một luồng tích hợp thành công phải giúp hai tổ chức hiểu cùng một sự kiện, xử lý đúng trách nhiệm và phát hiện được dữ liệu chưa tới nơi. Việc API trả về thành công mới chứng minh một bước giao tiếp, chưa đủ chứng minh nghiệp vụ đã hoàn tất.

Trong vai trò Business Analyst (BA), bạn cần chuyển nhu cầu phối hợp thành bộ yêu cầu có thể thống nhất, xây dựng và nghiệm thu:

- Xác định mục tiêu nghiệp vụ, ranh giới trách nhiệm và hệ thống có thẩm quyền đối với từng dữ liệu.
- Đặc tả hợp đồng dữ liệu, cách đối chiếu định danh và quy tắc chuyển đổi.
- Làm rõ cách xử lý gửi trùng, đến sai thứ tự, thất lạc và sửa dữ liệu.
- Xác định cơ chế đối soát, người xử lý ngoại lệ và tiêu chí đo hiệu quả.

Bài học dùng tình huống giả lập: doanh nghiệp bán hàng A nhận sự kiện giao hàng từ đơn vị vận chuyển B. Trọng tâm là yêu cầu trao đổi liên tổ chức, không phải hướng dẫn lập trình một API cụ thể.

## 2. Bắt đầu bằng kết quả nghiệp vụ

Yêu cầu “đồng bộ trạng thái giao hàng theo thời gian thực” còn thiếu nhiều quyết định:

- Trạng thái nào cần nhận và phục vụ quyết định gì?
- Bên nào xác nhận hàng đã giao? Bên nào được điều chỉnh thông tin đơn hàng?
- “Theo thời gian thực” là sau bao lâu, tính từ mốc nào?
- Nếu B đã giao nhưng A chưa cập nhật, ai phát hiện và ai xử lý?
- Một sự kiện gửi lại có được tạo thêm thông báo khách hàng không?
- Sau khi có trạng thái giao hàng, hệ thống nào được phép kích hoạt đối soát thanh toán?

BA nên phát biểu mục tiêu theo kết quả quan sát được. Ví dụ giả lập:

> A cần có trạng thái giao hàng đáng tin cậy từ B để chăm sóc khách hàng. Một sự kiện hợp lệ chỉ tạo một tác động nghiệp vụ, dù được gửi nhiều lần. Các sự kiện còn thiếu phải được phát hiện và khôi phục qua đối soát.

Câu này chưa đủ để phát triển nhưng giúp tách mục tiêu khỏi giải pháp. Có thể dùng webhook để nhận nhanh và một API tra cứu để đối soát. Chọn webhook không tự giải quyết được mất sự kiện.

### 2.1. Các bên cần tham gia khảo sát

| Bên tham gia | Điều cần làm rõ |
|---|---|
| Vận hành của A | Trạng thái nào giúp nhân viên hành động; khi nào cần can thiệp |
| Vận hành của B | Ý nghĩa trạng thái, thời điểm ghi nhận và cách sửa sai |
| Chủ hệ thống hai bên | Định danh, khả năng truy vấn lại, giới hạn và lịch bảo trì |
| An toàn thông tin | Danh tính bên gửi, quyền truy cập, dữ liệu được phép trao đổi |
| Bộ phận phụ trách dữ liệu và tuân thủ | Mục đích dùng, thời hạn lưu, phạm vi chia sẻ |
| Hỗ trợ tích hợp | Đầu mối xử lý lỗi, thông tin cần có trong phiếu sự cố |

Đừng chỉ phỏng vấn đội kỹ thuật. Hai API có thể trao đổi thành công nhưng mỗi tổ chức lại hiểu “đã giao” khác nhau.

## 3. Lập ranh giới trách nhiệm và quyền sở hữu dữ liệu

### 3.1. Phân biệt các loại dữ liệu

- **Dữ liệu chủ hoặc định danh:** mã đối tác, mã đơn, mã vận đơn.
- **Lệnh:** đề nghị tạo vận đơn, hủy yêu cầu giao. Lệnh có thể được chấp nhận hoặc từ chối.
- **Sự kiện:** một việc B đã ghi nhận, chẳng hạn hàng đã được bàn giao. Sự kiện không phải yêu cầu A tùy ý thực hiện lại việc đó.
- **Ảnh chụp trạng thái:** trạng thái hiện tại tại một thời điểm. Nó không nhất thiết chứa lịch sử đầy đủ.

Nhận ảnh chụp “DELIVERED” không đồng nghĩa đã nhận đủ mọi sự kiện trước đó. Ngược lại, nhận đủ sự kiện không tự chứng minh các mã đã được gắn đúng đơn hàng.

### 3.2. Ma trận trách nhiệm theo dữ liệu

| Dữ liệu hoặc quyết định | Bên có thẩm quyền | Trách nhiệm của bên nhận |
|---|---|---|
| Mã đơn hàng và quan hệ đơn với vận đơn | A quản lý quan hệ trên hệ thống A; hai bên thống nhất mã tham chiếu khi tạo vận đơn | Không đoán đơn từ số điện thoại hoặc tên người nhận |
| Mã vận đơn, mã sự kiện và thứ tự sự kiện vận chuyển | B | Lưu nguyên định danh để chống trùng và đối soát |
| Sự kiện đã giao do B ghi nhận | B | A xác thực, kiểm tra quan hệ và cập nhật theo quy tắc đã thống nhất |
| Trạng thái hiển thị trong ứng dụng A | A, nhưng phải truy vết được về dữ liệu B | Không sửa âm thầm lịch sử nguồn để làm đẹp màn hình |
| Thông báo cho khách hàng | A | Không gửi lại chỉ vì một sự kiện được giao lại |
| Sửa một sự kiện B đã công bố | B phát hành thông tin sửa có liên kết và lý do | A xử lý theo quy trình sửa riêng, không coi đó là gửi trùng bình thường |

Cần thống nhất cả phạm vi định danh. Nếu mã vận đơn chỉ duy nhất trong từng nhà vận chuyển, khóa vận đơn phải gồm `carrier_id + tracking_no`. Một đơn có thể có nhiều vận đơn; không dùng mã đơn làm khóa chống trùng của sự kiện vận chuyển.

### 3.3. Ranh giới trong quy trình

Luồng có thể biểu diễn bằng hai pool trong BPMN: A và B, nối nhau bằng message flow. Trong A, tách bước “tiếp nhận và lưu bền vững” khỏi “áp dụng vào nghiệp vụ”.

```mermaid
sequenceDiagram
    participant B as Đơn vị vận chuyển B
    participant R as Tiếp nhận của A
    participant P as Xử lý nghiệp vụ A
    participant O as Vận hành và đối soát
    B->>R: Gửi sự kiện có định danh
    R->>R: Xác thực, kiểm tra và lưu tiếp nhận
    R-->>B: Xác nhận đã tiếp nhận
    R->>P: Sự kiện đã lưu
    P->>P: Chống trùng, kiểm tra thứ tự và cập nhật
    P-->>O: Kết quả hoặc ngoại lệ
    O->>B: Tra cứu lịch sử khi đối soát
    B-->>O: Sự kiện và mốc dữ liệu nguồn
```

Xác nhận trong sơ đồ là xác nhận tiếp nhận, không phải xác nhận toàn bộ nghiệp vụ đã hoàn thành. Hợp đồng phải giải thích rõ ý nghĩa đó để B không phải gửi lại chỉ vì A còn đang xử lý nội bộ.

## 4. Biến luồng trao đổi thành hợp đồng dữ liệu

Hợp đồng gồm cấu trúc và ngữ nghĩa, không chỉ một JSON mẫu. Với mỗi thông điệp, cần có:

1. Mục đích và sự kiện kích hoạt.
2. Bên gửi, bên nhận và phạm vi được phép sử dụng.
3. Định danh, trường bắt buộc, kiểu dữ liệu, giới hạn giá trị.
4. Ý nghĩa từng trường và cách ánh xạ sang dữ liệu đích.
5. Kết quả tiếp nhận, lỗi, gửi lại và giới hạn lưu lịch sử.
6. Quy tắc phiên bản, bảo mật, đo lường và hỗ trợ vận hành.

### 4.1. Ví dụ thông điệp giả lập

```json
{
  "schema_version": "1.0",
  "carrier_id": "B",
  "tracking_no": "VD-100",
  "event_id": "E03",
  "source_sequence": 3,
  "event_type": "DELIVERED",
  "occurred_at": "2026-06-15T09:20:00+07:00"
}
```

A bổ sung `received_at` và kết quả xử lý trong hồ sơ tiếp nhận của mình. Không sửa `occurred_at` thành thời điểm nhận. Một sự kiện có thể xảy ra trước nhiều phút nhưng tới sau một sự kiện mới hơn.

| Trường | Yêu cầu của tình huống |
|---|---|
| `carrier_id` | Mã tổ chức gửi đã được thống nhất và được kiểm tra với danh tính truy cập |
| `tracking_no` | Chuỗi, không tự bỏ số 0 đầu; duy nhất trong phạm vi nhà vận chuyển |
| `event_id` | Chuỗi bất biến, duy nhất trong một vận đơn của một nhà vận chuyển |
| `source_sequence` | Số nguyên dương, liên tiếp từ 1, tăng trong từng vận đơn |
| `event_type` | Một trong các mã trạng thái đã công bố |
| `occurred_at` | Thời điểm nghiệp vụ có múi giờ rõ ràng |
| `schema_version` | Phiên bản cấu trúc mà bên nhận đã hỗ trợ |
| `received_at` | Do A ghi nhận cho từng lần nhận, không dùng làm thứ tự nghiệp vụ |

Cam kết số thứ tự liên tiếp là giả định riêng của bài tập. Nếu B không cung cấp cam kết này, khoảng nhảy số không đủ để kết luận mất sự kiện. BA phải tìm cơ chế khác, chẳng hạn danh mục mã sự kiện hoặc ảnh chụp nguồn có mốc phiên bản, chứ không tự suy diễn.

### 4.2. Bảng ánh xạ cần chứa ngữ nghĩa

| Nguồn B | Đích A | Quy tắc và lưu ý |
|---|---|---|
| `CREATED` | Đã tạo vận đơn | Không đồng nghĩa A đã bàn giao hàng |
| `IN_TRANSIT` | Đang vận chuyển | Dựa trên sự kiện B, không tự đặt thời gian giao dự kiến |
| `OUT_FOR_DELIVERY` | Đang giao cho người nhận | Không diễn giải thành đã giao thành công |
| `DELIVERED` | Đã giao | Chỉ áp dụng khi thông điệp hợp lệ và đủ điều kiện xử lý |
| Mã chưa hỗ trợ | Ngoại lệ ánh xạ | Lưu để điều tra, không mặc định thành “đang vận chuyển” |

Nếu B dùng một mã bao hàm nhiều ý nghĩa hơn A, phải làm rõ điều kiện phân loại. Không nên viết một quy tắc chuyển đổi để che giấu sự khác biệt nghiệp vụ.

## 5. Đặc tả ba rủi ro: trùng, sai thứ tự và thất lạc

### 5.1. Gửi trùng và tính lũy đẳng

“Tính lũy đẳng” trong bài này nghĩa là xử lý lại cùng một sự kiện không tạo thêm tác động nghiệp vụ. Lưu hai bản ghi lần nhận là chấp nhận được; cập nhật hai lần một tác vụ hoặc gửi hai thông báo cho cùng sự kiện thì không.

Khóa nhận diện sự kiện:

```text
(carrier_id, tracking_no, event_id)
```

Yêu cầu phải phân biệt:

- **Cùng khóa, cùng nội dung nghiệp vụ:** ghi nhận lần gửi lại; không áp dụng tác động lần hai.
- **Cùng khóa, khác nội dung nghiệp vụ:** lỗi xung đột. Giữ bằng chứng và chuyển xử lý, không tự lấy “bản đến sau”.
- **Khác khóa, cùng vận đơn:** không tự kết luận là trùng. Có thể là một sự kiện mới hợp lệ.
- **Cùng số thứ tự nhưng khác mã sự kiện:** vi phạm hợp đồng của bài tập, cần cách ly để xác minh.

Khi so nội dung trùng, bỏ qua thông tin do bên nhận thêm cho mỗi lần giao, như `received_at`. Các trường nguồn bất biến phải được so sánh theo quy tắc thống nhất.

BA đặc tả kết quả cần bảo đảm ngay cả khi hai bản trùng tới đồng thời. Đội kỹ thuật lựa chọn cơ chế bảo vệ cập nhật và tác động liên quan; một phép “kiểm tra rồi ghi” rời rạc chưa chứng minh được kết quả đó.

### 5.2. Đến sai thứ tự

Sắp xếp theo thời điểm nhận có thể làm trạng thái “đã giao” bị ghi đè bởi “đang vận chuyển”. Chỉ sắp theo thời điểm xảy ra cũng chưa đủ nếu đồng hồ nguồn lệch hoặc hai sự kiện có cùng thời điểm.

Trong tình huống này, hai bên chọn `source_sequence` làm thứ tự nghiệp vụ. A lưu `last_applied_sequence`, tức số thứ tự cuối cùng đã áp dụng liên tục.

| Số thứ tự nhận được | Cách xử lý theo hợp đồng bài tập |
|---|---|
| Bằng số cuối đã áp dụng + 1 | Kiểm tra chuyển trạng thái, áp dụng và tiếp tục kiểm tra các sự kiện đang chờ |
| Lớn hơn số cuối đã áp dụng + 1 | Lưu chờ, đánh dấu khoảng thiếu, chưa thay đổi trạng thái nghiệp vụ |
| Nhỏ hơn hoặc bằng số cuối đã áp dụng | Đối chiếu lịch sử định danh; bản trùng không tạo tác động mới, bản mâu thuẫn thành ngoại lệ |

Đây là lựa chọn **chờ đủ chuỗi**, ưu tiên tính nhất quán của lịch sử. Không phải mọi doanh nghiệp đều phải chọn như vậy. Nếu chọn cho phép tiến thẳng tới trạng thái mới hơn, cần nêu rõ tác động nào được phép chạy trước, cách bổ sung lịch sử và cách tránh phát lại tác động cũ. Không trộn hai chính sách trong một tiêu chí nghiệm thu.

Chuyển trạng thái hợp lệ trong phạm vi giả lập:

```text
Chưa có → CREATED → IN_TRANSIT → OUT_FOR_DELIVERY → DELIVERED
                              ↘ DELIVERED
```

Bài tập cho phép đi từ IN_TRANSIT thẳng tới DELIVERED. Các luồng hủy, trả hàng và sửa sai nằm ngoài mô hình này; khi đưa vào hệ thống thật, phải đặc tả riêng, không ép mọi luồng vào thứ tự tăng của các nhãn trạng thái.

### 5.3. Thất lạc và đối soát

Có hai loại thiếu:

1. **Thiếu ở giữa:** đã nhận số 1 và 3 nhưng chưa có số 2.
2. **Thiếu ở cuối:** chỉ nhận tới số 2, trong khi nguồn đã có số 3. A không phát hiện được chỉ bằng dữ liệu nhận của mình.

Vì vậy cần kênh kiểm tra độc lập với việc nhận sự kiện, ví dụ:

- B cung cấp danh sách vận đơn và số thứ tự mới nhất tại một mốc dữ liệu.
- A so với số đã nhận, số đã áp dụng và các khoảng thiếu.
- A truy vấn lịch sử theo vận đơn để lấy lại sự kiện.
- Sự kiện lấy lại đi qua cùng quy tắc định danh, chống trùng và chuyển trạng thái.
- Vận hành xử lý các chênh lệch vẫn còn sau khôi phục.

Cần quy định phạm vi lấy danh sách vận đơn, phân trang và cách chốt mốc dữ liệu. Nếu trang đầu phản ánh buổi sáng còn trang cuối phản ánh buổi chiều, kết quả so sánh có thể tạo chênh lệch giả. Khi không có ảnh chụp nhất quán, phải thống nhất khoảng lấy dữ liệu chồng lấn và cách kiểm chứng lại trước khi kết luận lỗi.

### 5.4. Không bỏ quên việc sửa dữ liệu

Một bản ghi đã áp dụng không nên bị sửa âm thầm vì bên gửi gửi lại cùng mã sự kiện với trạng thái khác. Cần hợp đồng sửa riêng: mã sự kiện sửa, tham chiếu sự kiện bị sửa, lý do, người hoặc hệ thống có thẩm quyền và tác động cần bù trừ.

Chống trùng giải quyết việc giao lại cùng thông tin. Nó không thay thế quản lý sửa sai.

## 6. Tiếp nhận, lỗi và vận hành giữa hai tổ chức

### 6.1. Phân loại lỗi theo người có thể sửa

| Tình huống | Phản ứng cần thống nhất | Bên hành động tiếp |
|---|---|---|
| Không xác thực được bên gửi | Không áp dụng dữ liệu; ghi vết an toàn | B hoặc đầu mối quản lý kết nối |
| Sai cấu trúc, thiếu định danh, phiên bản không hỗ trợ | Trả kết quả lỗi đủ cụ thể để sửa, tránh chứa dữ liệu nhạy cảm | B sửa dữ liệu hoặc phối hợp nâng phiên bản |
| A tạm không thể tiếp nhận | Kết quả cho biết chưa tiếp nhận; B gửi lại có giới hạn | B, sau đó chuyển hỗ trợ nếu vượt ngưỡng |
| A đã lưu nhưng phản hồi không tới B | B có thể gửi lại; A nhận diện trùng | Hai hệ thống xử lý tự động |
| Thiếu số thứ tự | Lưu chờ và tạo chênh lệch để khôi phục | A đối soát, B cung cấp lịch sử |
| Không tìm được quan hệ vận đơn với đơn hàng | Không đoán hoặc gắn vào đơn bất kỳ | Vận hành kiểm tra mã tham chiếu |
| Cùng khóa nhưng nội dung khác | Cách ly xung đột, giữ cả bằng chứng | Đầu mối dữ liệu của hai bên |

Mã phản hồi và ý nghĩa chính xác cần được ghi trong đặc tả API của dự án. Đừng yêu cầu “gửi lại mọi lỗi”: lỗi dữ liệu không tự hết nhờ gửi lại hàng nghìn lần.

### 6.2. Các yêu cầu phi chức năng phải đo được

Một bộ ngưỡng minh họa, chỉ dùng cho tình huống giả lập:

- B giữ lịch sử truy vấn lại ít nhất 30 ngày.
- A đối soát các vận đơn đang theo dõi mỗi 15 phút.
- Khoảng thiếu tồn tại quá 15 phút sau lần đầu phát hiện phải được đưa vào danh sách xử lý.
- Trong cửa sổ vận hành bình thường, ít nhất 95% sự kiện hợp lệ được A nhận trong 2 phút tính từ `occurred_at`.
- Độ trễ áp dụng được đo riêng từ `received_at` đến `applied_at`; thời gian chờ thiếu sự kiện phải có lý do.
- Không phát sinh thêm tác động nghiệp vụ khi phát lại bản trùng.

Các con số trên là giả định để học cách đặc tả, không phải chuẩn chung. Khi chốt thật, cần kiểm tra khả năng của B, khối lượng dữ liệu, chi phí và mức ảnh hưởng nếu thông tin chậm.

Đo ít nhất ba loại thời gian:

```text
Độ trễ giao nhận = received_at - occurred_at
Độ trễ xử lý tại A = applied_at - received_at
Thời gian khôi phục = thời điểm hết chênh lệch - thời điểm phát hiện
```

Việc so thời gian giữa hai tổ chức phụ thuộc chất lượng đồng hồ nguồn. Cần theo dõi sai lệch và tách dữ liệu thời gian bất thường khỏi số đo độ trễ bình thường.

### 6.3. Bảo vệ và truy vết

- Chỉ gửi dữ liệu cần cho mục tiêu. Thông điệp trạng thái không mặc nhiên cần tên, địa chỉ hay số điện thoại người nhận.
- Ràng buộc danh tính truy cập với phạm vi đối tác; không tin riêng giá trị `carrier_id` trong nội dung.
- Thống nhất cách xác thực, bảo vệ đường truyền, thay khóa và thu hồi quyền.
- Tách quyền xem trạng thái khỏi quyền tra cứu lịch sử chi tiết hoặc xử lý lại dữ liệu.
- Lưu đủ định danh và kết quả để truy vết qua hai bên; không đưa bí mật truy cập vào nhật ký.
- Chốt thời hạn giữ dữ liệu tiếp nhận, lịch sử xử lý và khóa chống trùng. Nếu xóa khóa chống trùng trước khi hết thời gian được phép phát lại, sự kiện cũ có thể bị áp dụng lần nữa.

## 7. Chuyển phân tích thành yêu cầu và nghiệm thu

BA nên gắn mỗi yêu cầu với quy tắc và bằng chứng kiểm thử, thay vì viết một câu “tích hợp ổn định”.

| Mã | Yêu cầu có thể kiểm chứng | Bằng chứng |
|---|---|---|
| INT-01 | Xác định duy nhất sự kiện bằng nhà vận chuyển, vận đơn và mã sự kiện | Hai vận đơn có cùng E01 vẫn nhận đủ hai sự kiện |
| INT-02 | Bản trùng cùng nội dung không tạo tác động lần hai | Nhật ký lần nhận, lịch sử áp dụng và số thông báo |
| INT-03 | Chỉ áp dụng chuỗi liên tục theo số thứ tự | Số 3 đến trước số 2 được lưu chờ; sau số 2 thì xử lý đúng |
| INT-04 | Đối soát phát hiện cả thiếu giữa chuỗi và thiếu cuối chuỗi | Báo cáo so với mốc nguồn và lịch sử khôi phục |
| INT-05 | Sự kiện khôi phục dùng cùng quy tắc như sự kiện nhận trực tiếp | Phát lại lịch sử không tăng số tác động |
| INT-06 | Cùng định danh nhưng khác nội dung không tự ghi đè | Hồ sơ ngoại lệ có mã liên kết để hai bên điều tra |
| INT-07 | Không thể áp dụng dữ liệu vào vận đơn ngoài phạm vi đối tác được cấp quyền | Kết quả kiểm thử phân quyền và không đổi dữ liệu |

Ví dụ tiêu chí nghiệm thu cho INT-03:

> **Cho trước** A đã áp dụng E01, số 1 của VD-100.  
> **Khi** E03, số 3 đến trước E02, số 2.  
> **Thì** A lưu E03 ở trạng thái chờ, ghi nhận thiếu số 2 và vẫn hiển thị CREATED.  
> **Khi** E02 hợp lệ tới sau đó.  
> **Thì** A áp dụng E02 rồi E03, đạt DELIVERED; E03 tạo tối đa một thông báo đã giao.

Bổ sung ca B nhận timeout rồi gửi lại, ca hai bản trùng đến đồng thời, ca sai phiên bản, ca không khớp đơn và ca lịch sử nguồn không còn đủ. Đội nghiệp vụ cần nghiệm thu trạng thái cuối và tác động; kiểm thử API đơn thuần chưa bao phủ các kết quả này.

## 8. Bài thực hành: đối soát sự kiện API giao hàng

### 8.1. Đề bài và dữ kiện

A và B sử dụng hợp đồng dữ liệu và quy tắc xử lý giả lập ở các phần trên. Có ba vận đơn VD-100, VD-200, VD-300, đều thuộc nhà vận chuyển B và đã được gắn đúng với đơn hàng trên A. Trong lượt kiểm thử này, đối soát tự động được tạm dừng tới 11:30 để quan sát lỗi; đây không phải lượt đo cam kết vận hành bình thường mỗi 15 phút.

Các quy tắc bổ sung:

- Ban đầu A chưa nhận sự kiện nào; số cuối đã áp dụng là 0.
- Số thứ tự của mỗi vận đơn bắt đầu từ 1 và liên tiếp, không có sự kiện sửa trong bộ dữ liệu.
- E01, E02, E03 chỉ duy nhất trong từng vận đơn, không duy nhất trên toàn B.
- Tất cả thời điểm trong bảng thuộc ngày 15/06/2026, múi giờ UTC+07:00.
- Cấu trúc, xác thực, phiên bản và trường không hiển thị trong bảng đều hợp lệ.
- Dòng 3 lặp nguyên nội dung nguồn của dòng 2; chỉ thời điểm A nhận khác nhau.
- A chọn chính sách chờ đủ chuỗi; thông báo “đã giao” chỉ phát một lần khi sự kiện DELIVERED được áp dụng.

**Các lần nhận qua webhook, theo thứ tự nhận:**

| Lần nhận | Vận đơn | Mã sự kiện | Số thứ tự | Trạng thái | Xảy ra tại B | A nhận lúc |
|---|---|---|---:|---|---|---|
| 1 | VD-100 | E01 | 1 | CREATED | 09:00 | 09:01 |
| 2 | VD-100 | E03 | 3 | DELIVERED | 09:20 | 09:21 |
| 3 | VD-100 | E03 | 3 | DELIVERED | 09:20 | 09:22 |
| 4 | VD-100 | E02 | 2 | IN_TRANSIT | 09:10 | 09:25 |
| 5 | VD-200 | E01 | 1 | CREATED | 10:00 | 10:01 |
| 6 | VD-200 | E03 | 3 | OUT_FOR_DELIVERY | 10:20 | 10:21 |
| 7 | VD-300 | E01 | 1 | CREATED | 11:00 | 11:01 |
| 8 | VD-300 | E02 | 2 | IN_TRANSIT | 11:10 | 11:11 |

Tại 11:30, A nhận được danh mục chốt tại cùng mốc 11:30 của B:

| Vận đơn | Số thứ tự mới nhất tại B | Trạng thái tại B |
|---|---:|---|
| VD-100 | 3 | DELIVERED |
| VD-200 | 3 | OUT_FOR_DELIVERY |
| VD-300 | 3 | DELIVERED |

A truy vấn lịch sử từ số kế tiếp số cuối đã áp dụng: từ số 2 cho VD-200 và từ số 3 cho VD-300. API lịch sử của B trả về đầy đủ các dòng trong phạm vi đó:

| Vận đơn | Mã sự kiện | Số thứ tự | Trạng thái | Xảy ra tại B |
|---|---|---:|---|---|
| VD-200 | E02 | 2 | IN_TRANSIT | 10:10 |
| VD-200 | E03 | 3 | OUT_FOR_DELIVERY | 10:20 |
| VD-300 | E03 | 3 | DELIVERED | 11:20 |

Thời điểm nhận các dòng lịch sử chưa được cung cấp; không tự tính độ trễ hoặc thời gian khôi phục cuối cùng từ dữ kiện này.

### 8.2. Việc cần làm

1. Đếm số lần nhận webhook và số sự kiện nguồn duy nhất trước đối soát. Nêu khóa dùng để đếm.
2. Lập bảng trạng thái của A ngay trước đối soát: số cuối đã áp dụng, trạng thái, khoảng thiếu đã biết, sự kiện đang chờ.
3. Xác định vận đơn thiếu giữa chuỗi và vận đơn thiếu cuối chuỗi. Vì sao không chỉ so `MAX(source_sequence)` của dữ liệu nhận?
4. Xử lý ba dòng lịch sử và tính số sự kiện mới, số bản trùng.
5. Tính tổng số sự kiện duy nhất sau khôi phục, trạng thái cuối và số thông báo đã giao cần phát trong toàn bộ tình huống.
6. Viết một tiêu chí nghiệm thu cho bản trùng và một tiêu chí cho mất sự kiện cuối chuỗi.
7. Nêu dữ liệu còn thiếu nếu muốn đánh giá mục tiêu độ trễ 2 phút và thời gian khôi phục.

Hãy tự giải trước khi đọc phần đối chiếu.

## 9. Tự đối chiếu

### 9.1. Trước đối soát

Có **8 lần nhận webhook**, tương ứng **7 sự kiện duy nhất** theo khóa `(carrier_id, tracking_no, event_id)`. Dòng 3 là một lần gửi trùng, không phải một sự kiện nghiệp vụ mới.

| Vận đơn | Số cuối đã áp dụng | Trạng thái A | Khoảng thiếu đã biết từ webhook | Đang chờ |
|---|---:|---|---|---|
| VD-100 | 3 | DELIVERED | Không còn | Không |
| VD-200 | 1 | CREATED | Số 2 | E03, số 3 |
| VD-300 | 2 | IN_TRANSIT | Chưa thấy khoảng thiếu nội bộ | Không |

Với VD-100, E03 được giữ chờ từ 09:21; bản trùng lúc 09:22 không tạo thêm sự kiện chờ. Đến 09:25, E02 được áp dụng, sau đó E03 được áp dụng và tạo một thông báo đã giao.

VD-200 thiếu giữa chuỗi. `MAX(source_sequence)` đã bằng 3, trùng với số mới nhất ở B, nhưng A mới áp dụng liên tục tới 1. Chỉ so giá trị lớn nhất sẽ bỏ sót số 2.

VD-300 thiếu cuối chuỗi. Nhật ký webhook không có khoảng nhảy nào. Danh mục nguồn tại 11:30 cho biết B đã có số 3, từ đó mới xác định chênh lệch.

### 9.2. Sau đối soát và khôi phục

- VD-200/E02 là sự kiện mới: áp dụng số 2 rồi xử lý E03 đang chờ.
- VD-200/E03 từ lịch sử là bản trùng của sự kiện đã có; không tạo tác động thứ hai.
- VD-300/E03 là sự kiện mới: áp dụng số 3 và tạo một thông báo đã giao.

| Vận đơn | Số cuối đã áp dụng | Trạng thái cuối | Sự kiện duy nhất | Thông báo đã giao trong toàn tình huống |
|---|---:|---|---:|---:|
| VD-100 | 3 | DELIVERED | 3 | 1 |
| VD-200 | 3 | OUT_FOR_DELIVERY | 3 | 0 |
| VD-300 | 3 | DELIVERED | 3 | 1 |

Sau khôi phục có **9 sự kiện duy nhất**. Nếu đếm mọi bản ghi được giao qua cả hai kênh thì có **11 lần nhận**: 8 qua webhook và 3 qua lịch sử. Trong đó có 2 lần nhận trùng: VD-100/E03 qua webhook và VD-200/E03 qua lịch sử. Có tổng cộng 2 thông báo đã giao.

Không cộng số bản ghi nhận vào số sự kiện duy nhất. Không loại mọi E03 là trùng chỉ vì mã đó xuất hiện ở nhiều vận đơn.

### 9.3. Tiêu chí nghiệm thu tham khảo

**Bản trùng:**

> Cho trước VD-100/E03 đã được lưu và đang chờ số 2, khi cùng sự kiện với cùng nội dung được gửi lại, A giữ một sự kiện nghiệp vụ, ghi nhận thêm lần nhận trùng và chưa phát thông báo đã giao.

**Mất sự kiện cuối chuỗi:**

> Cho trước A đã áp dụng tới số 2 của VD-300, khi danh mục chốt cùng mốc cho biết B đã tới số 3, A ghi nhận chênh lệch, lấy E03 từ lịch sử và áp dụng một lần. Khi chạy lại đối soát trên cùng dữ liệu, không phát sinh thêm thông báo.

Để tính đầy đủ độ trễ của từng sự kiện, cần thời điểm nhận của các sự kiện khôi phục; nếu đánh giá độ trễ áp dụng, cần thêm `applied_at`. Để đo thời gian khôi phục, cần mốc chênh lệch được đóng. Riêng VD-100/E02 đã tới chậm 15 phút. Nếu giả sử lấy đúng chín sự kiện duy nhất làm tập đo, dù tám sự kiện còn lại đều đạt thì tỷ lệ cũng chỉ tối đa 8/9, khoảng 88,9%, thấp hơn 95%. Tuy nhiên, lượt thử có chủ ý tạm dừng đối soát không được dùng để kết luận hệ thống vi phạm cam kết của cửa sổ vận hành bình thường.

## 10. Hồ sơ bàn giao và những lỗi thường gặp

Một hồ sơ yêu cầu tích hợp đủ dùng nên có:

- Sơ đồ ngữ cảnh, quy trình trao đổi và phạm vi ngoài luồng.
- Danh mục dữ liệu, định danh, bảng ánh xạ và bên có thẩm quyền.
- Hợp đồng thông điệp, kết quả tiếp nhận và quy tắc phiên bản.
- Quy tắc chống trùng, thứ tự, sửa sai, đối soát và phát lại.
- Ma trận trách nhiệm xử lý ngoại lệ giữa hai tổ chức.
- Ngưỡng vận hành, cách tính chỉ số và thời hạn giữ dữ liệu.
- Bộ dữ liệu nghiệm thu gồm cả luồng bình thường và các ca lỗi.
- Liên kết từ mục tiêu nghiệp vụ tới yêu cầu, tiêu chí và bằng chứng nghiệm thu.

| Lỗi phân tích | Hệ quả | Cách sửa |
|---|---|---|
| Chỉ đặc tả trường JSON | Hai bên hiểu khác nhau dù trao đổi đúng cấu trúc | Ghi cả ý nghĩa và tác động nghiệp vụ |
| Dùng thời điểm nhận để chọn trạng thái | Trạng thái có thể lùi khi sự kiện cũ tới muộn | Chốt thứ tự nguồn và chính sách áp dụng |
| Chống trùng bằng mã sự kiện đơn lẻ | Loại nhầm sự kiện của vận đơn khác | Chốt phạm vi định danh và khóa ghép |
| So số bản ghi hoặc số thứ tự lớn nhất | Bỏ sót thiếu giữa chuỗi | So khóa sự kiện, độ liên tục và mốc nguồn |
| Chỉ dựa vào webhook để tìm mất dữ liệu | Không thấy sự kiện cuối chưa từng tới | Có đối soát độc lập với nguồn |
| Xem xác nhận tiếp nhận là hoàn tất | Hai bên ngừng theo dõi khi nghiệp vụ còn treo | Tách trạng thái tiếp nhận và trạng thái áp dụng |
| Không chốt đầu mối xử lý | Lỗi bị chuyển vòng giữa hai tổ chức | Giao trách nhiệm, thời hạn và cách leo thang cụ thể |

## 11. Ghi nhớ

Yêu cầu tích hợp liên tổ chức cần trả lời rõ năm câu hỏi: **ai có thẩm quyền, trao đổi điều gì, nhận diện bằng khóa nào, xử lý khi lệch ra sao, và chứng minh đã khớp bằng cách nào**.

Trong ví dụ giao hàng, mã vận đơn xác định đối tượng cần đối soát; mã sự kiện xác định sự kiện đã nhận; số thứ tự giúp kiểm tra chuỗi; danh mục nguồn giúp phát hiện phần cuối bị thất lạc. Kết hợp các bằng chứng đó mới giúp BA đặc tả một luồng trao đổi đáng tin cậy thay vì chỉ một kết nối chạy được.

