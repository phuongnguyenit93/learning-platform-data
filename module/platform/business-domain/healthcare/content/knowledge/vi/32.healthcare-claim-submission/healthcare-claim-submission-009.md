# Bổ sung chứng từ theo yêu cầu và giữ liên kết bộ đã gửi

> **Trọng tâm:** phân tích cách một yêu cầu bổ sung được gắn với đúng phiên bản bộ đề nghị thanh toán trong bài tập mô phỏng. Bộ nền đã chốt không bị sửa đè; mỗi đợt bổ sung là một nhánh liên kết có danh tính và lịch sử riêng.
>
> **Ranh giới:** toàn bộ mã, trạng thái và số liệu dưới đây là dữ liệu lớp học tự đặt. “Đã gửi”, “tiếp nhận” và “đóng” chỉ là nhãn của bộ mô phỏng nội bộ, không xác nhận bất kỳ trao đổi hay quyết định nào từ bên chi trả. Bài không tạo, yêu cầu tải lên hoặc mô tả nội dung chứng từ thật; không dùng dữ liệu người bệnh, không liên hệ bên chi trả, không hướng dẫn nộp hồ sơ, giao thức kỹ thuật, chẩn đoán, điều trị hay xử lý tài chính/pháp lý thực tế.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Phân biệt bộ nền đã chốt, yêu cầu bổ sung và đợt bổ sung; chỉ ra định danh nào dùng để tìm đúng bộ cũ.
- Mô tả quan hệ giữa từng mục yêu cầu và từng mã chứng cứ giả lập mà không đưa nội dung tài liệu vào danh sách theo dõi.
- Thiết kế các điểm kiểm soát để một đợt bổ sung không làm mất lịch sử của bộ đã gửi mô phỏng.
- Tách trạng thái hoàn tất bổ sung khỏi trạng thái xét duyệt, thanh toán và trách nhiệm viện phí.
- Viết tiêu chí chấp nhận cho trường hợp bổ sung từng phần, yêu cầu lặp, sai bộ nền và phát hiện dữ liệu nguồn đã đổi.

## 1. Bối cảnh và phạm vi

Câu hỏi trung tâm của BA là: **“Mục bổ sung này giải thích cho điều gì, thuộc bộ nào, đáp ứng yêu cầu nào và ai đã xác nhận mối liên kết đó?”** Một thư mục có nhiều mục mới chưa đủ trả lời bốn câu hỏi này.

Phạm vi bài là mô hình theo dõi nội bộ của cơ sở y tế trong lớp học. Yêu cầu do giảng viên nhập dưới dạng thẻ mô phỏng. Cơ sở không thật sự gửi thẻ hay tài liệu đến một tổ chức bên ngoài. Các trường và điểm kiểm soát là lựa chọn thiết kế cho tình huống này, không phải danh mục hồ sơ bắt buộc của một chương trình bảo hiểm.

## 2. Nhận diện đúng các đối tượng

### 2.1. Bộ nền không phải hồ sơ người bệnh

| Đối tượng | Vai trò trong vận hành | Không được đánh đồng với |
|---|---|---|
| Hồ sơ người bệnh | Liên kết các dữ kiện về một chủ thể trong hệ thống giả lập | Bộ đề nghị thanh toán hoặc một lượt khám |
| Lịch hẹn | Ghi nhận kế hoạch sử dụng khung giờ/nguồn lực | Bằng chứng dịch vụ đã thực hiện |
| Lượt khám | Bối cảnh tiếp nhận và xử lý nghiệp vụ của một lần đến | Một lịch hẹn hoặc một chỉ định đơn lẻ |
| Chỉ định dịch vụ | Đối tượng yêu cầu dịch vụ, có trạng thái riêng | Dịch vụ đã hoàn thành, khoản đã thu hoặc kết quả |
| Kết quả | Đối tượng đầu ra có phiên bản và lịch sử điều chỉnh | Toàn bộ hồ sơ người bệnh hoặc quyết định chi trả |
| Bộ nền đã chốt | Ảnh chụp nghiệp vụ của bộ đề nghị thanh toán mô phỏng tại một mốc | Dữ liệu nguồn luôn thay đổi hoặc toàn bộ các tài liệu của người bệnh |
| Yêu cầu bổ sung | Các điểm cần phản hồi trong bài tập, gắn với một bộ nền | Một lần sửa trực tiếp bộ nền |
| Đợt bổ sung | Gói liên kết mới dùng để đáp ứng một hoặc nhiều mục yêu cầu | Bản sao thay thế, ghi đè hoặc tái gửi bộ nền |

Một đợt bổ sung không có quyền biến lịch hẹn thành lượt khám, đánh dấu chỉ định là đã thực hiện hoặc thay bản kết quả đang được dùng. Nó chỉ ghi nhận quan hệ tới các phiên bản nguồn đã được phép tham chiếu trong mô hình.

### 2.2. Bốn danh tính cần giữ tách biệt

Trong bài dùng các mã mờ đục, không mang thông tin cá nhân:

- `BL-7Q2M`: bộ nền bất biến đã chốt trong lớp học.
- `RQ-5M7N`: thẻ yêu cầu bổ sung mô phỏng, trỏ tới `BL-7Q2M`.
- `AD-A8V4`: đợt bổ sung thứ nhất, đáp ứng một phần thẻ yêu cầu.
- `AD-L3P9`: đợt bổ sung thứ hai, đáp ứng phần còn lại.

Mã đợt bổ sung không cần suy ra được mã bộ nền. Người dùng phải nhìn thấy liên kết rõ ràng trên màn hình nghiệp vụ. Không phân tích tiền tố, tên tệp hay thứ tự xuất hiện để đoán quan hệ. Các mã trong bài chỉ là nhãn của bản ghi lớp học, không phải mẫu mã cho hệ thống hay chứng từ thực tế.

Một đợt bổ sung đã chốt có đúng một bộ nền cha. Một thẻ yêu cầu có thể cần nhiều đợt bổ sung. Một bộ nền có thể có nhiều thẻ yêu cầu độc lập. Vì vậy, đếm số đợt bổ sung không cho biết có bao nhiêu yêu cầu đã hoàn tất.

## 3. Bộ nền bất biến và danh mục liên kết

### 3.1. “Giữ bộ đã gửi” có nghĩa gì trong mô hình này?

Khi bộ mô phỏng được chốt làm nền, lớp học giữ nguyên:

1. Danh tính bộ nền và phiên bản được chốt.
2. Danh sách các dòng nghiệp vụ đã có trong bộ đó.
3. Danh sách mã tham chiếu nguồn và phiên bản đã được ghi nhận ở mốc chốt.
4. Mốc, vai trò chốt và sự kiện chuyển sang nhãn “đã gửi mô phỏng”.
5. Các giá trị đối chiếu phí giả lập tại thời điểm chốt.

Không đổi danh sách cũ thành danh sách mới rồi vẫn dùng danh tính cũ. Không gắn thêm mục vào bộ nền để khiến người xem tưởng mục đó đã có từ đầu. Nếu phát hiện sai liên kết, ghi sự kiện phát hiện và chuyển vào nhánh xử lý ngoại lệ; không sửa lịch sử cho khớp hiện tại.

Bất biến của bộ nền **không có nghĩa dữ liệu nguồn không bao giờ đổi**. Một kết quả nguồn có thể được điều chỉnh qua quy trình riêng. Khi đó bộ nền vẫn phản ánh phiên bản nó đã tham chiếu, còn đợt bổ sung phải chỉ rõ phiên bản nào đang được đề xuất giải thích cho yêu cầu. Người có thẩm quyền trong bài tập quyết định có cho tiếp tục nhánh bổ sung hay giữ chờ đánh giá lại phạm vi.

### 3.2. Danh mục chỉ giữ metadata, không chứa tài liệu

“Chứng cứ” trong bài là một thẻ metadata rỗng về nội dung. Không có tệp đính kèm, ảnh, bản chụp, thông tin định danh hoặc mô tả lâm sàng phía sau các mã.

| Nhóm bản ghi | Trường cần quan sát trong lớp học | Ý nghĩa kiểm soát |
|---|---|---|
| Bộ nền | Mã nền, nhãn phiên bản, trạng thái chốt | Xác định chính xác lịch sử được giải thích |
| Thẻ yêu cầu | Mã yêu cầu, mã nền đích, các mã mục yêu cầu | Tránh lấy một yêu cầu của bộ khác để đóng việc |
| Đợt bổ sung | Mã đợt, mã nền cha, mã yêu cầu đích, trạng thái | Giữ danh tính riêng cho phần được thêm sau |
| Mục liên kết | Mã mục yêu cầu, mã chứng cứ mờ đục, nhãn phiên bản, dòng đích | Chỉ ra phạm vi đáp ứng, không suy luận từ tên |
| Quan hệ tiếp nối | Đợt trước nếu có, lý do tạo đợt sau | Giữ lịch sử bổ sung từng phần hoặc sửa liên kết |
| Sự kiện kiểm soát | Vai trò thực hiện, hành động, mốc giả lập, lý do | Phân biệt người chuẩn bị với người chấp nhận liên kết |

Mục liên kết có thể có kết luận “đủ cho mục yêu cầu”, “mới đáp ứng một phần” hoặc “chưa xác định”. Đây là kết luận bài tập của người kiểm tra nội bộ. Nó không nói tài liệu đã được một bên ngoài chấp nhận.

Không thêm tên, ngày sinh, số thẻ, số hồ sơ thật, nội dung kết quả hay địa chỉ lưu tệp vào bảng. Một mã tham chiếu chỉ giúp lần theo đối tượng theo quyền hạn; mã đó không tự cấp quyền đọc nguồn. Nếu không đủ quyền, giao diện có thể cho biết “có tham chiếu, cần vai trò kiểm tra” thay vì lộ nội dung.

## 4. Vòng đời nội bộ của một đợt bổ sung

Trong lớp học, đợt bổ sung đi qua các trạng thái do mô hình tự định nghĩa:

| Trạng thái | Ý nghĩa | Điều kiện chuyển tiếp chính |
|---|---|---|
| Nháp | Đang chọn các liên kết giả lập | Bộ nền đích và thẻ yêu cầu đều xác định |
| Chờ kiểm tra | Người chuẩn bị đã nêu phạm vi đáp ứng | Có đủ mã mục, mã chứng cứ và phiên bản được đề xuất |
| Giữ chờ | Có vấn đề về phạm vi, quyền hoặc tính nhất quán | Có lý do và vai trò chịu trách nhiệm làm rõ |
| Được chốt | Người kiểm tra nội bộ chấp nhận tập liên kết | Bộ nền còn đúng; ngoại lệ bắt buộc đã được giải quyết |
| Đã ghi nhận mô phỏng | Đợt đã chốt được đưa vào sổ theo dõi lớp học | Có sự kiện ghi nhận duy nhất cho đúng đợt đã chốt |
| Không sử dụng | Nháp bị bỏ hoặc đợt chốt được xác định không còn dùng cho bước tiếp | Giữ được lý do và quan hệ tới đợt tiếp nối nếu có |

Sau khi “được chốt”, nội dung liên kết của đợt không sửa tại chỗ. Nếu cần thay một liên kết, tạo đợt tiếp nối có danh tính mới. Không xóa đợt cũ để làm sạch màn hình. Nếu một nháp chưa chốt được chỉnh sửa, lịch sử vẫn phải cho người kiểm tra biết điều gì đã thay đổi trước khi họ chốt.

Thẻ yêu cầu có vòng đời riêng: `Mở` → `Đáp ứng một phần` → `Hoàn tất nội bộ`, hoặc `Giữ chờ`. Đợt bổ sung đã được ghi nhận không tự động làm thẻ yêu cầu hoàn tất. Muốn hoàn tất phải có kết luận cho **từng mục bắt buộc trong thẻ mô phỏng**. Nếu giảng viên bổ sung một mục mới, đó phải là một sự kiện mở rộng yêu cầu có thể phân biệt với các mục đã hoàn tất.

```mermaid
flowchart TD
    A["Thẻ yêu cầu mô phỏng có bộ nền đích"] --> B{"Đúng bộ nền và có quyền?"}
    B -- Không --> C["Giữ chờ và ghi lý do"]
    B -- Có --> D["Tạo đợt bổ sung có mã riêng"]
    D --> E["Liên kết từng mục với mã chứng cứ và phiên bản"]
    E --> F{"Kiểm tra phạm vi và thay đổi nguồn"}
    F -- Có ngoại lệ --> C
    F -- Đạt --> G["Chốt đợt bổ sung nội bộ"]
    G --> H["Ghi nhận vào sổ lớp học"]
    H --> I{"Tất cả mục yêu cầu đã đủ?"}
    I -- Chưa --> J["Thẻ yêu cầu đáp ứng một phần"]
    I -- Rồi --> K["Thẻ yêu cầu hoàn tất nội bộ"]
    J --> D
```

Các nhánh trong sơ đồ không bao gồm hành động truyền dữ liệu, thông báo ra ngoài hay cập nhật quyết định chi trả.

## 5. Vai trò, quyền và bàn giao

| Vai trò lớp học | Có thể làm | Giới hạn quan trọng |
|---|---|---|
| Điều phối yêu cầu | Tạo thẻ từ dữ kiện giảng viên cho; kiểm tra bộ nền đích | Không tự suy diễn nội dung chứng từ cần có |
| Người chuẩn bị liên kết | Tạo nháp, chọn mã chứng cứ, giải thích phạm vi | Không tự chốt đợt mình chuẩn bị trong mô hình phân tách vai trò này |
| Chủ quản nguồn | Xác nhận nhãn phiên bản và tình trạng nguồn bằng metadata | Không sửa bộ nền hoặc quyết định mục yêu cầu đã đủ |
| Người kiểm tra nội bộ | Chấp nhận/từ chối liên kết; ghi lý do giữ chờ | Không dùng thao tác này để điều chỉnh viện phí |
| Người đối chiếu phí | Xem phần số liệu giả lập được phân quyền và phát hiện chênh lệch | Không cần quyền đọc nội dung nguồn; không đổi nghĩa vụ qua đợt bổ sung |
| Người rà soát lịch sử | Lần theo chuỗi yêu cầu, đợt bổ sung và mốc chốt | Không mặc nhiên được đọc mọi dữ liệu của hồ sơ người bệnh |

Một bàn giao tốt phải nêu được: “Đợt nào, thuộc bộ nào, đang chờ ai, thiếu kết luận ở mục nào, có ngoại lệ nào chưa xử lý?”. Dòng “đã bổ sung xong” không đủ nếu người nhận không thấy yêu cầu còn một mục mở.

Quyền được xét theo vai trò và phạm vi bộ được phân công, không chỉ theo việc người dùng biết mã đợt. Tìm kiếm phải không làm lộ nội dung của một bộ khác. Mã sai bộ nền là lỗi liên kết, không phải lý do cho phép mở rộng quyền để người dùng tự dò tìm.

## 6. Sản phẩm mẫu: hai đợt cho một thẻ yêu cầu

### 6.1. Dữ kiện lớp học

Không có người bệnh hay tài liệu thật. Các dòng bắt đầu bằng `LN-` chỉ là hai dòng nghiệp vụ giả lập; không biểu thị chẩn đoán, loại điều trị hoặc nội dung dịch vụ cụ thể.

Bộ `BL-7Q2M`, nhãn phiên bản `B0`, đã được chốt và gắn nhãn “đã gửi mô phỏng”. Danh mục của bộ nền có hai dòng:

| Dòng giả lập | Tham chiếu nguồn tại mốc chốt | Chứng cứ đã ghi nhận trong nền |
|---|---|---|
| `LN-Q4T8` | `SR-H6N2`, nhãn `V1` | `EV-K8D3`, nhãn `V1` |
| `LN-W9C5` | `SR-P2L7`, nhãn `V1` | `EV-T4R6`, nhãn `V1` |

Các mã bắt đầu bằng `EV-` chỉ là thẻ chứng cứ mờ đục. Bài không cung cấp nội dung hoặc tệp của chúng.

Giảng viên tạo thẻ `RQ-5M7N`, đích `BL-7Q2M/B0`:

| Mục yêu cầu giả lập | Phạm vi cần giải thích trong bài | Tiêu chí hoàn tất nội bộ do đề bài đặt |
|---|---|---|
| `IT-F6B2` | Làm rõ quan hệ của một mã chứng cứ bổ sung với `LN-Q4T8` | Người kiểm tra xác nhận đúng dòng, đúng phiên bản và có lý do liên kết |
| `IT-N3V7` | Làm rõ quan hệ của một mã chứng cứ bổ sung với `LN-W9C5` | Chủ quản nguồn xác nhận nhãn phiên bản; người kiểm tra xác nhận phạm vi đáp ứng |

Không hiểu tên mục là yêu cầu của một bên chi trả thật. Đây chỉ là hai tiêu chí kiểm thử mà giảng viên đặt ra.

### 6.2. Đợt đầu: một mục đủ, một mục chưa được phép chốt

Người chuẩn bị lập `AD-A8V4` với hai liên kết dự kiến:

| Mục yêu cầu | Mã chứng cứ được đề xuất | Phiên bản | Kết quả rà soát |
|---|---|---|---|
| `IT-F6B2` | `EV-M7A9` | `V1` | Đủ liên kết theo đề bài |
| `IT-N3V7` | `EV-C5U8` | Chưa xác nhận | Giữ chờ chủ quản nguồn |

Trong mô hình này, đợt được chốt chỉ chứa các liên kết đã đạt kiểm tra. Người chuẩn bị loại liên kết chưa xác nhận khỏi **nháp** `AD-A8V4`, giữ lịch sử chỉnh nháp và ghi mục `IT-N3V7` còn chờ ở thẻ yêu cầu. Người kiểm tra chốt `AD-A8V4` chỉ cho `IT-F6B2`, sau đó ghi nhận trong sổ lớp học.

Kết quả quan sát:

- `BL-7Q2M/B0` giữ nguyên hai chứng cứ nền; không có `EV-M7A9` chen vào danh mục ban đầu.
- `AD-A8V4` có đúng một liên kết đã chốt: `IT-F6B2` → `EV-M7A9/V1` → `LN-Q4T8`.
- `RQ-5M7N` là “Đáp ứng một phần”. Mục `IT-N3V7` vẫn mở và có người chịu trách nhiệm làm rõ.
- Dòng thời gian cho thấy `AD-A8V4` xuất hiện sau mốc bộ nền được chốt. Người đọc không thể nhầm chứng cứ mới là chứng cứ đã có từ đầu.

### 6.3. Đợt sau: hoàn tất nội bộ mà không thay đợt trước

Chủ quản nguồn xác nhận trong dữ liệu lớp học: `EV-C5U8` có nhãn phù hợp `V2`. Người chuẩn bị tạo **đợt mới** `AD-L3P9`, cùng bộ nền và cùng thẻ yêu cầu, có quan hệ tiếp nối `AD-A8V4`.

`AD-L3P9` chỉ đáp ứng `IT-N3V7` bằng liên kết `EV-C5U8/V2` → `LN-W9C5`. Người kiểm tra kiểm tra lại quyền, bộ nền đích và phạm vi liên kết, rồi chốt và ghi nhận đợt này. Không sao chép lại `EV-M7A9/V1` để tạo cảm giác có thêm một lần đáp ứng.

Thẻ `RQ-5M7N` có thể chuyển “Hoàn tất nội bộ” vì cả hai mục đều có kết luận đủ theo tiêu chí của đề bài. Sổ lớp học cho phép lần theo:

```text
BL-7Q2M / B0                 [bộ nền giữ nguyên]
  RQ-5M7N                   [thẻ yêu cầu mô phỏng]
    IT-F6B2 <- AD-A8V4       [EV-M7A9 / V1 -> LN-Q4T8]
    IT-N3V7 <- AD-L3P9       [EV-C5U8 / V2 -> LN-W9C5]
                 tiếp nối AD-A8V4
```

“Hoàn tất nội bộ” chỉ kết thúc công việc liên kết trong lớp học. Nó không đổi trạng thái xét duyệt, không ghi nhận tiền về và không xác nhận khoản nào được bảo hiểm chi trả.

### 6.4. Đối chiếu trách nhiệm phí không đổi qua bổ sung

Đề bài đặt một sổ phí độc lập, dùng **điểm phí giả lập không quy đổi ra tiền hoặc quyền lợi**, không phải tiền, đơn giá hay tỷ lệ bảo hiểm thực tế:

| Chỉ tiêu | Trước bổ sung | Sau `AD-A8V4` | Sau `AD-L3P9` |
|---|---:|---:|---:|
| Tổng điểm phí | 100 | 100 | 100 |
| Phần người sử dụng dịch vụ giả lập chịu | 30 | 30 | 30 |
| Phần bên chi trả giả lập chịu | 70 | 70 | 70 |
| Đã ghi nhận từ người sử dụng dịch vụ giả lập | 30 | 30 | 30 |
| Đã ghi nhận từ bên chi trả giả lập | 40 | 40 | 40 |
| Còn chờ ở phần bên chi trả giả lập | 30 | 30 | 30 |

Kiểm tra: `30 + 70 = 100`; phần bên chi trả còn chờ là `70 - 40 = 30`. Bổ sung thêm hai mã chứng cứ không làm điểm phí thành 102, không làm khoản còn chờ bằng 0 và không chuyển 30 điểm còn chờ sang phần người sử dụng dịch vụ.

Nếu phát hiện sai số liệu, đợt bổ sung chỉ ghi nhận vấn đề để chuyển sang nhánh đối chiếu phí riêng trong mô hình. Việc điều chỉnh số liệu cần sự kiện và thẩm quyền riêng; không dùng trường “đã đủ bổ sung” làm lệnh sửa sổ. Các con số này chỉ giúp thử tính nhất quán của mô hình dữ liệu.

### 6.5. Sản phẩm đầu ra hoàn chỉnh để nghiệm thu ca

Bảng dưới là sổ liên kết đã giải quyết hết hai mục của tình huống, không phải biểu mẫu chứng từ hoặc cấu trúc nộp hồ sơ. Người rà soát chỉ cần dùng các mã và quan hệ để đối chiếu:

| Mục của thẻ `RQ-5M7N` | Bộ nền/phiên bản | Dòng đích | Đợt đã ghi nhận | Chứng cứ/phiên bản | Kết luận và quan hệ tiếp nối |
|---|---|---|---|---|---|
| `IT-F6B2` | `BL-7Q2M/B0` | `LN-Q4T8` | `AD-A8V4` | `EV-M7A9/V1` | Đủ theo đề bài; đợt đầu không sửa nền |
| `IT-N3V7` | `BL-7Q2M/B0` | `LN-W9C5` | `AD-L3P9` | `EV-C5U8/V2` | Đủ theo đề bài; đợt này tiếp nối `AD-A8V4` |

Kết quả cuối có đủ ba phần kiểm tra độc lập: bộ nền vẫn là hai dòng ở mục 6.1; thẻ yêu cầu hoàn tất nội bộ nhờ hai kết luận trên; sổ điểm vẫn là 100 với 30 điểm bên chi trả giả lập còn chờ. Mốc và vai trò kiểm tra/chốt/ghi nhận nằm ở lịch sử riêng của từng đợt, không bị suy ra từ thứ tự hàng trong bảng.

Bộ quy tắc quyết định dùng cùng sổ liên kết:

| Điều kiện kiểm tra nội bộ | Hành động được phép trong bài | Kết quả không được tạo |
|---|---|---|
| Đúng nền, còn quyền, phiên bản đã xác nhận, phạm vi đã đủ | Người kiểm tra chốt đúng tập liên kết rồi ghi nhận một lần | Sửa bộ nền hoặc tự đổi sổ điểm |
| Có mục đủ và mục chưa rõ phiên bản | Thu hẹp nháp về mục đủ, lưu lịch sử; giữ mục còn lại mở | Đóng toàn thẻ chỉ vì có một đợt đã chốt |
| Phát hiện sai nền trước chốt | Giữ chờ hoặc từ chối liên kết; giao người phụ trách làm rõ | Dùng mã chứng cứ có thật trong lớp làm lý do bỏ qua sai nền |
| Phát hiện sai nền sau chốt | Giữ đợt cũ, ghi lý do không sử dụng; quan hệ tới đợt tiếp nối nếu có | Đổi mã cha, xóa hoặc che mất sự kiện cũ |
| Sự kiện ghi nhận cùng đợt xuất hiện lại | Giữ một kết quả nghiệp vụ, ghi được sự kiện lặp | Thêm lần đáp ứng hoặc điểm phí |

Các dòng quyết định được kiểm chứng bằng AC-01 đến AC-10 ở mục 8.2. Nhánh thiếu phiên bản trong đợt đầu là ngoại lệ thực sự: thẻ phải dừng ở đáp ứng một phần, rồi chỉ hoàn tất sau khi đợt thứ hai được kiểm tra độc lập.

### 6.6. Vì sao chọn thiết kế này?

1. **Tách bộ nền và đợt bổ sung:** người rà soát phân biệt được điều đã tồn tại lúc chốt với điều được giải thích thêm sau đó. Nếu chỉ sửa một danh sách chung thì không tái dựng được lịch sử.
2. **Kết luận ở mức từng mục:** cho phép ghi nhận phần đã đủ nhưng không che mục thiếu phiên bản. Vì thế hai đợt không đồng nghĩa hai yêu cầu, và một đợt không mặc nhiên đóng cả thẻ.
3. **Chốt phiên bản cụ thể và kiểm tra lại quyền:** cùng một mã chứng cứ chưa bảo đảm cùng bối cảnh nguồn hoặc người thực hiện còn quyền. Nhánh giữ chờ ngăn một kết luận cũ bị áp cho phiên bản hoặc phạm vi mới.
4. **Tách trạng thái liên kết khỏi sổ điểm:** việc bổ sung chỉ chứng minh khả năng truy lại quan hệ của bài tập. Nó không phải sự kiện thay đổi trách nhiệm phí, xét duyệt hay ghi nhận thu; các bảng điểm trước và sau phải bằng nhau.

## 7. Ngoại lệ cần thiết kế trước

### 7.1. Cùng yêu cầu được nhập hai lần

Giảng viên nhập lại cùng thẻ `RQ-5M7N`. Điều phối phải phân biệt sự kiện xuất hiện lặp với một yêu cầu mới có phạm vi mới. Nếu chỉ là bản lặp của cùng thẻ, giữ một yêu cầu nghiệp vụ và ghi nhận sự kiện lặp; không tạo hai công việc cần hoàn tất, hai đợt đã ghi nhận hoặc hai khoản phí.

Hai thẻ có nội dung gần giống nhưng trỏ hai bộ nền khác nhau không tự động là bản lặp. Cần giữ riêng để người có trách nhiệm kiểm tra. Nội dung giống nhau không thay thế kiểm tra danh tính bộ nền.

### 7.2. Mã chứng cứ hợp lệ nhưng liên kết sai nền

`EV-M7A9/V1` có trong danh mục lớp học, nhưng người chuẩn bị chọn một bộ nền khác. Người kiểm tra phải giữ chờ hoặc từ chối liên kết theo đề bài. Không được đổi mã bộ nền trên một đợt đã chốt; không chuyển đợt đã ghi nhận sang một bộ khác.

Nếu sai sót được phát hiện sau chốt, giữ nguyên lịch sử, đánh dấu đợt không còn sử dụng cho bước tiếp với lý do, và để người phụ trách xác định nhánh tiếp nối. Không coi một cờ “ẩn” là đã sửa đầy đủ quan hệ.

### 7.3. Kết quả nguồn được điều chỉnh có lưu vết

Giả sử một đối tượng kết quả giả lập có phiên bản nguồn mới sau khi bộ nền chốt. Người chuẩn bị chỉ được thấy metadata theo quyền, không được đọc hay phán xét nội dung lâm sàng trong bài này.

Cần làm rõ: bộ nền tham chiếu phiên bản nào; mã chứng cứ bổ sung đang gắn với phiên bản nào; phiên bản cũ còn dùng cho mục đích nào trong lịch sử; ai có thẩm quyền xác nhận phạm vi. Khi các câu hỏi đó chưa có đáp án, giữ chờ. Không thay liên kết phiên bản cũ trong bộ nền bằng “phiên bản mới nhất”. Không dùng thao tác bổ sung để tự sửa kết quả nguồn.

### 7.4. Hủy dịch vụ sau khi đã thu trong mô hình

Dữ liệu lớp học có thể phát hiện một dòng dịch vụ bị hủy sau một sự kiện thu giả lập. Đây là thay đổi trạng thái dịch vụ và sổ phí, không phải một chứng cứ mới đủ để đóng yêu cầu.

Người điều phối đánh dấu vấn đề ảnh hưởng phạm vi, chuyển người chịu trách nhiệm xử lý nhánh hủy/đối chiếu/hoàn giả lập và giữ chờ mục liên quan. Bài không chỉ dẫn cách hoàn tiền hoặc điều chỉnh một đề nghị thanh toán thật. Không xóa dòng đã có trong nền, không âm thầm đổi bên chịu phí và không ghi “đã hoàn” chỉ vì đã tạo đợt bổ sung.

### 7.5. Nghi ngờ hồ sơ trùng hoặc lịch hẹn trùng

Hai lịch hẹn giống nhau chưa chứng minh có hai lần cung cấp dịch vụ. Hai mã hồ sơ nghi trùng chưa cho phép tự hợp nhất. Giữ nguyên tham chiếu của bộ nền, ghi vấn đề liên quan và chờ người có thẩm quyền trong nhánh kiểm tra danh tính/lượt khám.

Nếu bài tập riêng đã có quyết định gộp hồ sơ được người phụ trách phê duyệt, quan hệ mã cũ với mã sau gộp phải có lịch sử để tra cứu. Không thay các mã lịch sử trên bộ nền rồi mất khả năng biết bộ đó ban đầu liên quan tới đối tượng nào. Đợt bổ sung không tự thực hiện quyết định gộp.

### 7.6. Quyền bị thu hồi trong lúc chuẩn bị

Người chuẩn bị từng được giao phạm vi, nhưng trước lúc chốt quyền đó không còn. Nháp không được tự đi tiếp chỉ vì đã được tạo hợp lệ trước đây. Chuyển người có quyền hoặc giữ chờ, đồng thời giữ lịch sử bàn giao. Không sao chép metadata nhạy cảm ra ghi chú tự do để người khác tiếp tục ngoài phạm vi được giao.

## 8. Các bất biến và tiêu chí chấp nhận

### 8.1. Bất biến nghiệp vụ

1. Bộ nền đã chốt không đổi khi thêm, bỏ nháp hoặc chốt một đợt bổ sung.
2. Mỗi đợt đã chốt có một bộ nền cha, một phạm vi yêu cầu rõ ràng và tập liên kết đã được kiểm tra.
3. Mỗi liên kết chỉ rõ mã chứng cứ cùng nhãn phiên bản, không chỉ nói “bản hiện tại”.
4. Trạng thái thẻ yêu cầu được tính theo từng mục yêu cầu, không theo số lượng đợt.
5. Sự kiện bổ sung không tự cập nhật kết quả, trạng thái dịch vụ, trách nhiệm phí hoặc khoản đã thu.
6. Đợt không còn sử dụng vẫn tra cứu được quan hệ, lý do và đợt tiếp nối theo quyền.
7. Một thao tác ghi nhận bị lặp không tạo thêm một lần đáp ứng nghiệp vụ cho cùng đợt đã chốt.

### 8.2. Tiêu chí chấp nhận có thể quan sát

| Mã | Điều kiện và thao tác trên mô hình lớp học | Kết quả phải thấy |
|---|---|---|
| AC-01 | Mở bộ `BL-7Q2M/B0` trước và sau khi chốt hai đợt | Danh mục nền vẫn giữ hai mã cũ; hai đợt xuất hiện ở khu vực bổ sung có liên kết riêng |
| AC-02 | Chỉ ghi nhận `AD-A8V4` | `IT-F6B2` đủ, `IT-N3V7` mở; thẻ yêu cầu không được hoàn tất |
| AC-03 | Đề xuất chứng cứ không có nhãn phiên bản | Đợt không được chốt cho mục đó; có lý do và người cần làm rõ |
| AC-04 | Chọn đúng chứng cứ nhưng sai bộ nền | Liên kết bị giữ chờ hoặc từ chối; nền và các đợt đã chốt không đổi |
| AC-05 | Thực hiện lại thao tác ghi nhận cùng đợt đã chốt | Chỉ có một kết quả ghi nhận nghiệp vụ; sự kiện lặp có thể được giải thích trong lịch sử |
| AC-06 | Ghi nhận đủ hai đợt của tình huống | Thẻ hoàn tất nội bộ; sổ điểm phí vẫn là 100, phần còn chờ vẫn là 30 |
| AC-07 | Phát hiện nhãn phiên bản nguồn thay đổi trước chốt | Mục liên quan giữ chờ đến khi phạm vi được xác nhận; không tự chuyển sang bản mới nhất |
| AC-08 | Người không được giao bộ tìm bằng mã đợt | Không đọc được nội dung ngoài quyền và không thể chốt; lịch sử không bị thay đổi |
| AC-09 | Phát hiện sai liên kết sau khi chốt | Đợt cũ giữ lịch sử; có lý do không sử dụng và đợt tiếp nối riêng nếu được tạo |
| AC-10 | Tìm lại một mục đã hoàn tất | Lần được về mục yêu cầu, đợt đã đáp ứng, mã chứng cứ/phiên bản và bộ nền ban đầu |

Các AC này đánh giá thiết kế nghiệp vụ của lớp học, không phải thủ tục để gửi chứng từ hay tiêu chuẩn chấp nhận của bên chi trả.

## Lỗi thường gặp và cách sửa

| Sai lầm | Điều bị mất hoặc bị hiểu sai | Cách sửa trong bài tập |
|---|---|---|
| Thêm trực tiếp mã chứng cứ vào danh mục nền | Không biết mã đó có từ đầu hay được bổ sung sau | Giữ nền, tạo đợt có danh tính và mốc chốt riêng |
| Dùng tên tệp hoặc ghi chú để đoán bộ cha | Chọn nhầm bộ khi tên gần giống | Hiện liên kết bộ cha và phiên bản rõ ràng |
| Một nút “xong” đóng tất cả mục | Mục còn thiếu bị che khuất | Kết luận từng mục, tổng hợp thành trạng thái thẻ |
| Tự thay bằng phiên bản nguồn mới nhất | Đứt quan hệ với dữ liệu tại thời điểm chốt nền | Tham chiếu phiên bản cụ thể và có bước đánh giá thay đổi |
| Lặp cả đợt cũ vào đợt mới | Tăng giả số lần đáp ứng, khó biết phần nào mới | Đợt sau chỉ ghi phần mới và liên kết đợt trước |
| Coi đã bổ sung là đã được trả tiền | Sổ phí và khoản còn chờ bị sai | Giữ ba nhóm trạng thái độc lập: bổ sung, xét duyệt mô phỏng, sổ phí |
| Sửa mã cha sau khi đợt đã chốt | Dấu vết cũ không còn đáng tin | Ghi ngoại lệ, giữ lịch sử và lập quan hệ tiếp nối |
| Dùng mã tham chiếu như quyền truy cập | Người biết mã đọc được dữ liệu ngoài phạm vi | Kiểm tra vai trò/phạm vi ở mỗi bước có tác động |

## Bài thực hành

Bốn bài độc lập dùng bốn bộ dữ kiện khác nhau, không cộng dồn điểm hay chuyển kết luận giữa các ca. Chỉ thao tác với mã giả lập và metadata rỗng nội dung; mọi điểm đều không quy đổi ra tiền hoặc quyền lợi.

### Bài 1. Dựng liên kết đúng danh tính

Bộ nền `BL-C2K6/B0` có dòng `LN-H4R8`. Thẻ `RQ-J6T3` thuộc bộ này, có một mục `IT-P8M2` cho dòng đó. Chứng cứ đề xuất là `EV-W3N7/V1`; chủ quản nguồn đã xác nhận nhãn phiên bản. Đợt nháp `AD-F5Q9` đã ghi đúng mã chứng cứ nhưng chưa có liên kết bộ cha và mục yêu cầu. Người chuẩn bị và người kiểm tra là hai vai trò khác nhau, đều còn quyền đối với ca.

Yêu cầu đầu ra: viết một hàng liên kết hoàn chỉnh với sáu thành phần bộ nền/phiên bản, thẻ, mục, dòng, đợt, chứng cứ/phiên bản. Nêu thêm hai điều kiện phải kiểm tra trước khi chốt và giải thích vì sao mã chứng cứ hợp lệ chưa đủ để chốt nháp hiện tại. Không cần tạo mã mới.

### Bài 2. Tách sự kiện lặp khỏi kết quả nghiệp vụ

Ca riêng có `BL-V7D2/B0`, thẻ `RQ-X9A4` chỉ gồm mục `IT-E6L8` cho dòng `LN-S2G5`. Đợt `AD-B8R3` đã được người có quyền chốt và ghi nhận, đáp ứng đúng mục bằng `EV-Q4H7/V1`. Sau đó giảng viên đưa lại hai sự kiện có cùng danh tính đợt: một sự kiện ghi nhận lặp; một lần người ngoài phạm vi bộ nền thử xem đợt bằng mã. Không có mục yêu cầu mới hoặc thay đổi nguồn.

Yêu cầu đầu ra: lập hai hàng kiểm thử, mỗi hàng nêu kết quả đối với đợt, thẻ yêu cầu và lịch sử. Nêu số lần đáp ứng nghiệp vụ cuối cùng; chỉ rõ điều người ngoài phạm vi không được thấy hoặc thực hiện. Không coi lịch sử có nhiều sự kiện là có nhiều lần đáp ứng.

### Bài 3. Bổ sung từng phần và phát hiện sai nền sau chốt

Giảng viên cho một bộ nền khác `BL-Z8R4/B0`, gồm hai dòng `LN-A6F2`, `LN-J7M3`. Không dùng chung dữ kiện với tình huống `BL-7Q2M`.

Thẻ `RQ-U4H9` có hai mục:

- `IT-B2S8` cho `LN-A6F2`, đã có kết luận liên kết đủ.
- `IT-G5K1` cho `LN-J7M3`, chưa có nhãn phiên bản nguồn được xác nhận.

Nháp `AD-D9W6` có `EV-R3P5/V1` cho mục thứ nhất và `EV-N8C2` chưa có nhãn phiên bản cho mục thứ hai. Một người dùng đề xuất ba cách rút ngắn việc:

1. Thêm cả hai mã vào bộ nền rồi đổi thẻ thành hoàn tất.
2. Chốt phần thứ nhất thành một đợt riêng, giữ mục thứ hai mở.
3. Cứ dùng “phiên bản mới nhất” cho mã thứ hai để khỏi chờ.

Sổ điểm phí giả lập của ca này là 80: người sử dụng dịch vụ chịu 20, bên chi trả chịu 60; đã ghi nhận lần lượt 20 và 45.

Hãy trả lời:

- Chọn đề xuất phù hợp với mô hình, giải thích trạng thái của đợt và thẻ sau đó.
- Nêu ít nhất bốn liên kết hoặc dữ kiện kiểm soát cần giữ để truy lại đúng lịch sử.
- Tính phần bên chi trả còn chờ và cho biết việc bổ sung làm thay đổi con số này không.
- Sau khi chốt phần đầu, phát hiện nó đã trỏ nhầm bộ nền. Nêu điều không được làm và dữ kiện ngoại lệ cần giữ.

Không tạo mẫu chứng từ, tải tài liệu, tìm hồ sơ thật hoặc soạn thông điệp gửi một bên nào để làm bài.

### Bài 4. Thiết kế kiểm tra khi nguồn đổi và quyền bị thu hồi

Trong ca riêng `BL-M8Y5/B0`, dòng `LN-K7P4` giữ tham chiếu nguồn `SR-U2F9/V1`. Thẻ `RQ-D6W3` có một mục `IT-A9C8`. Nháp `AD-H3N6` đang đề xuất `EV-L5S2/V1` cho mục đó. Trước chốt, chủ quản nguồn báo có nhãn mới `V2`; chưa có kết luận rằng liên kết đang đề xuất còn đáp ứng phạm vi. Đồng thời quyền của người chuẩn bị đối với bộ này bị thu hồi. Người kiểm tra hiện tại vẫn có quyền và chưa chốt nháp. Đề bài không cho nội dung nguồn, không kết luận phiên bản nào được dùng tiếp và không cung cấp sự kiện điều chỉnh điểm phí.

Yêu cầu đầu ra: viết bốn tiêu chí Given–When–Then cho: phát hiện thay đổi nguồn; kiểm tra quyền; bàn giao; và chốt lại sau khi đủ điều kiện. Trong tiêu chí cuối chỉ nêu điều kiện cho phép, không tự cho rằng các điều kiện đã xảy ra. Liệt kê những gì phải giữ nguyên và thông tin cần chủ quản nguồn/người kiểm tra xác nhận; không tự chọn `V2`, tự cấp lại quyền hoặc sửa nguồn.

<details>
<summary>Đáp án gợi ý cho bốn bài thực hành</summary>

**Bài 1.** Hàng đúng là `BL-C2K6/B0` → `RQ-J6T3` → `IT-P8M2` → `LN-H4R8` → `AD-F5Q9` → `EV-W3N7/V1`; thứ tự hiển thị có thể khác nhưng quan hệ phải đủ. Trước chốt cần kiểm tra bộ cha của nháp đúng bộ của thẻ và người kiểm tra xác nhận phạm vi đáp ứng theo đúng dòng/phiên bản, kèm quyền còn hiệu lực và sự phân tách vai trò đã cho. Hiện nháp thiếu bộ cha và mục yêu cầu nên chưa xác định được nó đáp ứng việc gì; mã chứng cứ hợp lệ không tự tạo các quan hệ này.

**Bài 2.** Hàng sự kiện lặp: `AD-B8R3` vẫn chỉ có một kết quả ghi nhận, `RQ-X9A4` vẫn hoàn tất nội bộ vì mục duy nhất đã đủ; lịch sử phân biệt lần xuất hiện lặp nhưng không tạo đợt hoặc lần đáp ứng mới. Hàng truy cập ngoài phạm vi: không thay đổi đợt hay thẻ; người đó không được xem metadata của ca ngoài quyền, không được chốt hoặc sửa trạng thái; lịch sử kiểm soát ghi việc bị từ chối theo quyền rà soát, không làm lộ dữ liệu cho người bị từ chối. Số lần đáp ứng nghiệp vụ là một vì cả hai sự kiện sau không bổ sung kết luận mới ở mức mục.

**Bài 3.**

- Đề xuất 2 phù hợp. Trong mô hình này, nháp được thu hẹp về phần đã đạt kiểm tra trước khi chốt, có lịch sử chỉnh nháp. Đợt được ghi nhận cho `IT-B2S8`; `IT-G5K1` còn mở nên `RQ-U4H9` là “Đáp ứng một phần”. Không đổi nền và không tự gán nhãn “mới nhất”.
- Cần giữ ít nhất: bộ nền cha cùng phiên bản `BL-Z8R4/B0`; thẻ yêu cầu `RQ-U4H9`; mục `IT-B2S8`; dòng `LN-A6F2`; mã chứng cứ `EV-R3P5/V1`; danh tính đợt `AD-D9W6`; vai trò/mốc/lý do chốt. Danh sách nhiều mã nhưng không có các quan hệ giữa chúng vẫn chưa đủ.
- Phần bên chi trả còn chờ là `60 - 45 = 15` điểm phí giả lập. Bổ sung không thay đổi số này; tổng phần chịu vẫn là `20 + 60 = 80`.
- Không đổi mã cha của đợt đã chốt, không xóa đợt và không sửa nền để hợp thức hóa. Ghi phát hiện sai liên kết, lý do không sử dụng cho bước tiếp, vai trò xử lý và quan hệ tới đợt mới nếu được tạo; việc đúng lại phải quan sát được mà lịch sử cũ vẫn còn.

**Bài 4.** Một bộ tiêu chí đạt yêu cầu:

1. **Given** nháp chưa chốt và có thông tin nhãn nguồn mới nhưng chưa rõ phạm vi; **When** kiểm tra thay đổi nguồn; **Then** mục `IT-A9C8` giữ chờ, ghi phiên bản đang tham chiếu và vai trò cần xác nhận, không tự đổi sang `V2`. Nhãn mới chưa chứng minh phạm vi mới đã được chấp nhận.
2. **Given** quyền người chuẩn bị đã bị thu hồi; **When** người đó định sửa hoặc chuyển nháp đi tiếp; **Then** từ chối thao tác theo quyền hiện tại và giữ lịch sử nháp. Quyền tại lúc tạo nháp không thay thế quyền tại lúc thực hiện thao tác mới.
3. **Given** nháp giữ chờ và cần người tiếp quản; **When** người có thẩm quyền bàn giao cho vai trò được phép; **Then** ghi được vai trò cũ/mới, phạm vi bộ, mục còn thiếu và lý do bàn giao, không sao chép metadata ra kênh ngoài quyền. Bàn giao hợp lệ không đồng nghĩa mục đã đủ.
4. **Given** đã có xác nhận rõ phiên bản được phép tham chiếu, phạm vi đáp ứng và người thực hiện/kiểm tra còn quyền; **When** người kiểm tra độc lập rà soát lại tập liên kết đã cập nhật trong nháp có lịch sử; **Then** mới cho chốt và ghi nhận một lần đúng tập liên kết đó. Nếu thiếu bất kỳ điều kiện nào, tiếp tục giữ chờ; đề bài chưa đủ dữ kiện kết luận nhánh này đã thành công.

Bộ nền `BL-M8Y5/B0`, tham chiếu lịch sử `SR-U2F9/V1`, lịch sử nháp và sổ điểm đều không bị thao tác bổ sung sửa đè. Chủ quản nguồn cần xác nhận metadata phiên bản; người kiểm tra cần kết luận quan hệ với dòng và phạm vi mục yêu cầu. Không cần và không được suy diễn nội dung kết quả để đưa ra các kết luận nghiệp vụ này.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một đợt đã ghi nhận chưa đủ để kết luận thẻ yêu cầu hoàn tất?
2. Nếu mã chứng cứ không đổi nhưng phiên bản đổi, điều gì cần được xác nhận lại?
3. Bộ nền giữ nguyên có ngăn dữ liệu nguồn được điều chỉnh qua quy trình riêng không?
4. Ai biết mã đợt có mặc nhiên được đọc nguồn liên quan không?
5. Dấu hiệu nào cho thấy chức năng bổ sung đang lấn sang chức năng sổ phí?

<details>
<summary>Đáp án ngắn</summary>

1. Một thẻ có nhiều mục, một đợt chỉ có thể đáp ứng một phần. Cần kết luận đủ cho từng mục theo tiêu chí của bài.
2. Phải xác nhận phiên bản cụ thể, quan hệ với dòng đích, phạm vi đáp ứng và tác động tới việc chốt; không kế thừa kết luận chỉ vì cùng mã.
3. Không. Bộ nền giữ ảnh chụp lịch sử; thay đổi nguồn có lịch sử riêng và cần đánh giá trước khi tham chiếu bổ sung.
4. Không. Mã định danh không thay cho quyền theo vai trò và phạm vi.
5. Khi thao tác chốt/ghi nhận bổ sung tự đổi phần bên chịu, khoản đã thu hoặc khoản còn chờ mà không có quy trình, sự kiện và thẩm quyền riêng.

</details>

## Checklist nghiệm thu

- [ ] Chỉ dùng thẻ metadata và mã giả lập; không chứa chứng từ, thông tin cá nhân hay nội dung lâm sàng.
- [ ] Người xem phân biệt được nền, yêu cầu, đợt bổ sung, mục yêu cầu và phiên bản nguồn.
- [ ] Bộ nền và các đợt đã chốt không bị sửa đè khi có bổ sung sau.
- [ ] Mỗi mục biết đang đủ, thiếu hay giữ chờ và ai chịu trách nhiệm.
- [ ] Mối liên kết tới bộ cha được kiểm tra rõ, không suy ra từ tên.
- [ ] Có cách xử lý sự kiện lặp mà không nhân đôi kết quả nghiệp vụ.
- [ ] Có nhánh giữ chờ khi đổi phiên bản, hủy dịch vụ, nghi trùng hồ sơ hoặc thay quyền.
- [ ] Điều chỉnh kết quả, gộp hồ sơ, hủy/hoàn và đối chiếu phí nằm ở nhánh riêng có thẩm quyền.
- [ ] Trạng thái hoàn tất bổ sung không bị hiểu thành chấp thuận chi trả hoặc tiền đã về.
- [ ] Từ một mục hoàn tất có thể lần về đúng bộ nền, đợt, phiên bản và lịch sử kiểm tra theo quyền.

## Ghi nhớ

**Kết luận:** giá trị của chức năng bổ sung nằm ở việc giải thích được phần mới mà vẫn giữ nguyên điều đã có tại mốc chốt cũ. Với bài tập này, đầu ra là chuỗi liên kết có kiểm soát, không phải bộ chứng từ thật hay một giao dịch với bên chi trả.


## Tài liệu tham khảo

Các nguồn chính thống dưới đây được dùng để đối chiếu khái niệm truy nguyên, trạng thái công việc và lịch sử kiểm soát. Việc áp dụng vào mô hình bổ sung của bài là lựa chọn thiết kế lớp học, không phải tuyên bố tuân thủ FHIR, danh mục chứng từ bắt buộc hay hướng dẫn triển khai/nộp hồ sơ thật.

1. [HL7 FHIR R4 — Provenance, Scope and Usage; Boundaries and Relationships](https://hl7.org/fhir/R4/provenance.html): tra cứu quan hệ nguồn gốc, tác nhân và tham chiếu tới phiên bản cụ thể; giúp kiểm tra vì sao liên kết bổ sung phải giữ được phiên bản và nguồn gốc khác với bộ nền.
2. [HL7 FHIR R4 — Task, Scope and Usage; Boundaries and Relationships](https://hl7.org/fhir/R4/task.html): tra cứu cách tách trạng thái hoàn thành công việc khỏi đối tượng nghiệp vụ được tham chiếu; dùng để đối chiếu vòng đời thẻ yêu cầu và các đợt bổ sung, không suy từ “xong việc” sang quyết định chi trả.
3. [HL7 FHIR R4 — AuditEvent, Background and Context](https://hl7.org/fhir/R4/auditevent.html): tra cứu vai trò của lịch sử sự kiện và kiểm soát truy cập; giúp phân biệt sự kiện ghi nhận lặp với một lần đáp ứng mới, và giữ khả năng rà soát đợt cũ mà không sửa mất lịch sử.
