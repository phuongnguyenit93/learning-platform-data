# Lựa chọn nguồn đối chiếu và dữ liệu tham chiếu đáng tin cậy

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt **dữ liệu cần kiểm tra**, **nguồn đối chiếu**, **dữ liệu tham chiếu** và **bằng chứng xác nhận**; giải thích vì sao không có một “nguồn sự thật” đúng cho mọi trường hợp.
- Chọn nguồn đối chiếu theo **thuộc tính, phạm vi, thời điểm, độ chi tiết và mục đích sử dụng**, thay vì mặc định tin bảng có tên `master` hoặc nguồn có nhiều bản ghi nhất.
- Đánh giá mức tin cậy qua thẩm quyền quản trị, tính độc lập, độ bao phủ, độ chính xác, khả năng truy vết, lịch sử phiên bản, tính kịp thời và quyền truy cập.
- Thiết kế phép nối, quy tắc so khớp và kết quả đối chiếu để phân biệt **sai lệch thật** với trường hợp thiếu nguồn chuẩn, tham chiếu hết hiệu lực hoặc ánh xạ mơ hồ.
- Thực hành đối chiếu giá trị với dữ liệu tham chiếu có hiệu lực theo thời gian bằng SQL, biểu diễn quy tắc tương đương trong Java, và đề xuất các chỉ số giám sát.

**Bối cảnh:** Module **DATA_QUALITY** đánh giá chất lượng dữ liệu theo tính **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời**. Data profiling và kiểm tra định dạng chỉ cho biết dữ liệu trông như thế nào hoặc có thỏa điều kiện cục bộ hay không. Để biết một giá trị có **đúng trong nghiệp vụ** hay không, ta thường phải đối chiếu với chứng cứ có thẩm quyền và phù hợp ngữ cảnh. Việc chọn sai nguồn đối chiếu có thể khiến một quy tắc SQL/Java chạy đúng nhưng kết luận chất lượng lại sai.

## 1. Vì sao phải xác định nguồn đối chiếu trước khi đo?

Giả sử dữ liệu đơn hàng lưu:

```text
order_line_id = OL-101
product_id = P-42
order_at = 2026-01-14 09:00:00+07
listed_unit_price_vnd = 120000
```

Hệ thống quản lý giá hiện tại cho biết sản phẩm `P-42` có giá niêm yết **135.000 VND**. Có nên kết luận đơn hàng sai 15.000 VND?

**Chưa thể.** Nếu lịch sử giá được duyệt cho thấy giá là 120.000 VND trong ngày 14/01, và đến 15/01 mới tăng lên 135.000 VND, dữ liệu đơn hàng hoàn toàn đúng tại thời điểm đặt mua. Ngược lại, nếu bản giá 120.000 VND chỉ xuất hiện trong một bảng sao chép chưa được phê duyệt, nó chưa đủ sức làm bằng chứng.

Muốn kiểm chứng, phải trả lời đủ các câu hỏi:

1. **Kiểm tra khẳng định nào?** “Giá niêm yết trước khuyến mại tại lúc đặt hàng đúng với bảng giá được duyệt”, hay “số tiền khách thực trả đúng với giao dịch thanh toán”? Đây là hai khẳng định khác nhau.
2. **Đối tượng nào?** Một dòng hàng (`order_line_id`), một đơn (`order_id`) hay một lần thanh toán (`transaction_id`)?
3. **Thời điểm nào?** Khi khách đặt hàng, khi thanh toán, khi hoàn tiền, hay hiện tại?
4. **Đối chiếu với ai?** Danh mục giá đã được phê duyệt, nhật ký thanh toán đã quyết toán, hay file Excel do nhân viên xuất thủ công?
5. **Khác bao nhiêu thì được xem là sai?** So sánh chính xác từng đồng hay có quy tắc làm tròn, thuế, tỷ giá, khuyến mại?

Điều quan trọng là **mục đích sử dụng quyết định nguồn tham chiếu**, không phải tên bảng hay mức độ quen thuộc của nguồn. Một bảng giá chính thức có thể kiểm chứng **giá niêm yết**, nhưng không thể tự xác nhận **số tiền thực thu** sau giảm giá, hoàn tiền hoặc điều chỉnh thanh toán.

## 2. Bốn vai trò dữ liệu thường bị nhầm lẫn

| Vai trò | Ý nghĩa | Ví dụ | Điều cần lưu ý |
| --- | --- | --- | --- |
| **Dữ liệu cần kiểm tra (subject data)** | Bản ghi/thuộc tính mà ta đánh giá chất lượng | `orders.listed_unit_price_vnd` | Phải biết ngữ nghĩa, khóa và thời điểm của trường |
| **Nguồn đối chiếu (comparison source)** | Hệ thống, bộ hồ sơ hoặc tập dữ liệu dùng để kiểm chứng một khẳng định | Dịch vụ quản lý giá, hệ thống thanh toán, hồ sơ giao nhận | Nguồn có thể đáng tin cho một thuộc tính nhưng không đáng tin cho thuộc tính khác |
| **Dữ liệu tham chiếu (reference data)** | Tập giá trị/quy tắc được quản lý dùng để phân loại hoặc xác định giá trị hợp lệ | Mã quốc gia, trạng thái chuẩn, danh mục sản phẩm, bảng giá có hiệu lực | Có phạm vi, phiên bản và khoảng thời gian hiệu lực; chưa chắc chứng minh dữ liệu thực tế chính xác |
| **Bằng chứng xác nhận (validation evidence)** | Dấu vết độc lập hoặc tài liệu có thể kiểm tra để xác minh kết luận | Bản ghi giao dịch đã quyết toán, chứng từ đã duyệt, lịch sử thay đổi có chữ ký/định danh | Giúp kiểm tra cả chất lượng của nguồn tham chiếu, tránh tin một nguồn một cách vòng tròn |

Một số thuật ngữ liên quan:

- **System of record:** hệ thống được giao trách nhiệm quản lý bản ghi chính thức cho một thực thể hoặc thuộc tính. Nó vẫn có thể gặp lỗi nhập liệu, lỗi đồng bộ hoặc cập nhật chậm.
- **Golden record:** bản ghi hợp nhất theo quy tắc từ nhiều nguồn, thường gặp trong Master Data Management (MDM). Đây là **kết quả của một quá trình xử lý**, không tự động là bằng chứng độc lập hoặc không sai sót.
- **Ground truth:** giá trị có cơ sở tin cậy đủ mạnh để đánh giá trường hợp đang xét, ví dụ giao dịch đã xác nhận của bên thanh toán cho câu hỏi “đã thu tiền hay chưa”. Trong nhiều nghiệp vụ, ground truth có sai số, độ trễ hoặc không tồn tại; cần ghi rõ mức chắc chắn thay vì coi tất cả giá trị đối chiếu là chân lý tuyệt đối.
- **Data contract:** thỏa thuận về schema, ý nghĩa trường, khóa, quy tắc, lịch cập nhật và trách nhiệm giữa bên phát và bên nhận. Hợp đồng rõ ràng giúp giảm lỗi, nhưng không thay thế phép kiểm chứng thực tế.

### Một ví dụ về nguồn chuẩn theo từng thuộc tính

| Khẳng định cần xác minh | Nguồn đối chiếu ưu tiên | Nguồn phụ để làm rõ khi có bất đồng |
| --- | --- | --- |
| Mã sản phẩm thuộc danh mục được phép bán lúc tạo đơn | Danh mục sản phẩm có lịch sử hiệu lực được quản trị | Quyết định mở/khóa bán, nhật ký thay đổi danh mục |
| Giá niêm yết của sản phẩm lúc đặt hàng | Bảng giá đã duyệt có hiệu lực tại `order_at` | Nhật ký phát hành bảng giá, bản xác nhận từ hệ thống giá |
| Số tiền thực thu của đơn | Các giao dịch thanh toán đã được xác nhận/đối soát, tính đúng hoàn tiền và loại giao dịch | Biên lai, sao kê hoặc dữ liệu từ đơn vị xử lý thanh toán |
| Trạng thái giao hàng | Dấu mốc giao nhận có nguồn gốc từ đơn vị vận chuyển | Biên nhận, lịch sử quét kiện hàng, xác nhận người nhận |
| Địa chỉ liên hệ hiện tại của khách | Dữ liệu khách đã xác nhận theo chính sách nghiệp vụ | Lịch sử cập nhật, lần xác minh gần nhất; phải xét quyền sử dụng |

Không nhất thiết có một nguồn duy nhất cho cả bảng đơn hàng. Cách tiếp cận đáng tin cậy hơn là xác định **nguồn chuẩn theo từng khẳng định/thuộc tính**, cùng các điều kiện áp dụng.

## 3. Tiêu chí chọn nguồn đối chiếu đáng tin cậy

Đánh giá ứng viên theo bảng dưới đây trước khi đưa dữ liệu đó vào bộ quy tắc chất lượng:

| Tiêu chí | Câu hỏi kiểm chứng | Dấu hiệu rủi ro |
| --- | --- | --- |
| **Thẩm quyền và trách nhiệm** | Ai tạo, duyệt, chịu trách nhiệm sửa dữ liệu? Đây có phải nguồn được giao quản trị thuộc tính cần kiểm tra? | Bảng sao chép không rõ chủ sở hữu, file cá nhân được dùng thay hệ thống gốc |
| **Tính độc lập** | Nguồn này có được suy ra trực tiếp từ chính dữ liệu cần kiểm tra không? Có bằng chứng độc lập nào khác không? | Hai bảng cùng sinh từ một cột gốc, nên cùng sai mà vẫn so khớp |
| **Phù hợp ngữ nghĩa và độ chi tiết** | Khóa, đơn vị, tiền tệ, trạng thái, grain và quy tắc tính có giống nhau không? | So `net_paid` với `gross_amount`, so giá một dòng với tổng đơn |
| **Độ bao phủ** | Nguồn bao phủ những sản phẩm, khu vực, khách hàng, loại giao dịch và thời kỳ nào? | Chỉ có sản phẩm còn bán, thiếu dữ liệu ngừng kinh doanh hoặc dữ liệu lịch sử |
| **Độ chính xác có thể xác nhận** | Có hồ sơ duyệt, đối soát mẫu hoặc bằng chứng giao dịch để kiểm chứng giá trị không? | Nguồn chưa được hiệu chỉnh, không có kiểm tra độc lập |
| **Lịch sử và hiệu lực thời gian** | Có `valid_from`, `valid_to`, thời điểm ghi nhận và phiên bản để tái hiện kết quả cũ? | Chỉ giữ giá trị hiện tại; cập nhật ghi đè làm mất lịch sử |
| **Tính kịp thời** | Trễ bao lâu sau sự kiện nguồn được cập nhật? Trễ đó có đáp ứng thời hạn đánh giá? | Nguồn chuẩn chỉ cập nhật cuối ngày nhưng dùng để chặn giao dịch thời gian thực |
| **Truy vết và kiểm soát thay đổi** | Có nguồn phát, định danh bản ghi, phiên bản quy tắc, người duyệt và nhật ký sửa? | Không biết vì sao giá trị thay đổi, không thể tái hiện lần đánh giá |
| **Quyền và mức an toàn sử dụng** | Được phép truy cập dữ liệu gì, ở môi trường nào, lưu kết quả so sánh ra sao? | Đưa dữ liệu nhạy cảm vào log, tải bản sao không kiểm soát hoặc dùng dữ liệu sai mục đích |
| **Độ sẵn sàng vận hành** | Có API, bảng snapshot, SLA, khả năng xử lý lỗi và cơ chế chạy lại không? | Nguồn thường xuyên lỗi, đổi schema âm thầm, không có người xử lý khi lệch |

### Cách ra quyết định

Có thể dùng thang điểm 0–3 cho mỗi tiêu chí (*0: chưa đáp ứng, 1: yếu, 2: đáp ứng có điều kiện, 3: có bằng chứng rõ ràng*) và ưu tiên trọng số theo mức rủi ro. Tuy nhiên, điểm trung bình **không được che lỗi loại trừ**: nguồn không xác định chủ sở hữu, không được phép sử dụng hoặc không có dữ liệu lịch sử cần thiết thì có thể không phù hợp dù các tiêu chí còn lại cao.

Ví dụ với yêu cầu “xác minh giá niêm yết **tại lúc đặt hàng**”:

| Ứng viên | Điểm mạnh | Hạn chế | Kết luận |
| --- | --- | --- | --- |
| Bảng giá hiện tại trong ứng dụng bán hàng | Nhanh, dễ kết nối | Thiếu lịch sử thay đổi | **Không đủ** để kết luận về đơn lịch sử |
| Bảng giá có phiên bản, hiệu lực thời gian, lịch sử phê duyệt | Đúng ngữ nghĩa, có thể truy vết thời điểm | Cần kiểm tra khoảng hiệu lực chồng lấn và độ trễ phát hành | **Ưu tiên**, sau khi kiểm định chất lượng của chính bảng giá |
| File tổng hợp doanh thu cuối ngày | Dễ lấy, có vẻ khớp tổng tiền | Giá thực thu chịu tác động của giảm giá/hoàn tiền, có thể lấy từ đơn hàng | **Sai mục đích** cho giá niêm yết |

Nếu chưa có nguồn đạt yêu cầu, ghi trạng thái **chưa thể kiểm chứng** và tạo nhu cầu bổ sung bằng chứng. Không lấy dữ liệu còn nghi ngờ làm “đáp án đúng” chỉ để có tỷ lệ chất lượng.

## 4. Tính độc lập: tránh kiểm chứng vòng tròn

Giả sử một pipeline sao chép cột `customer_phone` từ ứng dụng vào kho dữ liệu. Nếu đem giá trị trong kho dữ liệu đối chiếu lại với chính giá trị của ứng dụng, ta chỉ kiểm tra được **tính nhất quán khi sao chép**. Hai nơi có thể cùng chứa một số điện thoại sai nhưng phép đối chiếu vẫn trả `MATCH`.

```mermaid
flowchart TD
    A["Ứng dụng: số điện thoại người dùng khai báo"] --> B["Bảng giao dịch"]
    B --> C["Kho dữ liệu"]
    B <-->|"So khớp kỹ thuật"| C
    D["Bằng chứng xác minh độc lập, có quyền sử dụng"] --> E["Kiểm tra tính chính xác"]
    B --> E
```

Phân biệt hai câu hỏi:

1. **Có chuyển đúng dữ liệu không?** So khớp source–target, kiểm tra số lượng, checksum/khóa và phiên bản. Đây là phép kiểm tra **nhất quán/tính toàn vẹn truyền tải**.
2. **Dữ liệu có đúng về thế giới thực không?** Cần bằng chứng độc lập phù hợp: giao dịch xác nhận, tài liệu được duyệt hoặc phản hồi xác minh. Đây là phép kiểm tra **chính xác**.

Cũng không nên mặc định nguồn bên ngoài luôn đúng. Dịch vụ xác minh địa chỉ, danh mục mã hay tệp do đối tác cung cấp có thể có độ trễ và giới hạn vùng phủ. Phải ghi rõ nguồn, phiên bản, quy tắc sử dụng và thời điểm bằng chứng được thu thập. Khi hai nguồn có thẩm quyền cùng bất đồng, điều tra theo thứ tự ưu tiên đã thỏa thuận; nếu chưa phân định được, trả về trạng thái **tranh chấp/chưa xác định** thay vì chọn tùy tiện.

## 5. Ngữ nghĩa, khóa và thời gian là điều kiện tiên quyết

### 5.1. Chốt *grain* và khóa so khớp

*Grain* là điều mà **một dòng dữ liệu biểu diễn**. Trước khi `JOIN`, cần biết liệu một dòng tương ứng với một sản phẩm, một phiên bản giá, một dòng hàng hay một giao dịch.

- Với giá lịch sử, khóa thường là **`product_id` + khoảng thời gian hiệu lực**, có thể thêm thị trường, kênh bán, đơn vị tiền tệ hoặc phân khúc giá.
- Với thanh toán, cần phân biệt **`order_id`**, **`payment_id`** và **`transaction_id`**. Một đơn có thể có nhiều lần thu, hoàn, hủy hoặc thử lại.
- Với khách hàng, cần có quy tắc gộp định danh đã được quản trị; trùng tên hoặc số điện thoại không đủ để tự động kết luận là cùng một người.

Các bước chuẩn hóa khóa (`TRIM`, chuẩn chữ hoa/thường, mã hóa, mapping ID) phải có quy tắc riêng và lưu phiên bản. Không nên tùy ý bỏ ký tự hoặc dùng so khớp gần đúng để ghép giao dịch tài chính: một phép ghép nhầm có thể tạo kết quả “đúng” giả. Với so khớp mờ, nên lưu điểm tin cậy, tỷ lệ ghép sai và chuyển các trường hợp không chắc chắn sang xác minh thủ công.

### 5.2. Phân biệt các mốc thời gian

| Mốc | Ý nghĩa | Tác dụng trong đối chiếu |
| --- | --- | --- |
| **Event time** | Thời điểm sự kiện thật xảy ra, ví dụ lúc đặt hàng | Chọn quy tắc hoặc bảng giá áp dụng cho sự kiện |
| **Valid time** | Khoảng thời gian một giá trị tham chiếu được xem là có hiệu lực về nghiệp vụ | Truy vấn bản giá đúng trong lịch sử |
| **Recorded/ingestion time** | Thời điểm hệ thống ghi nhận/nhận được dữ liệu | Biết nguồn có sẵn vào lúc đánh giá hay chưa |
| **Evaluation time** | Thời điểm và phiên bản dữ liệu dùng để chạy phép kiểm chứng | Giúp tái hiện kết quả và phân biệt bản kiểm tra ban đầu với lần kiểm tra lại |

Ví dụ bảng giá có:

| `product_id` | `valid_from` | `valid_to` | `list_price_vnd` | Tình trạng |
| --- | --- | --- | ---: | --- |
| `P-42` | 01/01/2026 00:00 +07 | 15/01/2026 00:00 +07 | 120.000 | Đã phê duyệt |
| `P-42` | 15/01/2026 00:00 +07 | Chưa có ngày kết thúc | 135.000 | Đã phê duyệt |

Hãy quy ước khoảng hiệu lực dạng **`[valid_from, valid_to)`**: bao gồm thời điểm bắt đầu, không bao gồm thời điểm kết thúc. Vì vậy giá lúc `2026-01-14 09:00+07` là 120.000 VND; đúng `2026-01-15 00:00+07` sẽ là 135.000 VND. Hai khoảng kề nhau không chồng lấn.

Nếu một bản giá được ghi nhận ngày 17/01 nhưng ghi **hiệu lực hồi tố** từ 14/01, kết quả đối chiếu chạy ngày 16/01 và ngày 18/01 có thể khác nhau. Muốn giải thích được, hãy lưu cả thời gian hiệu lực nghiệp vụ và thời gian bản tham chiếu được hệ thống biết tới, kèm ID/phiên bản tham chiếu. Với yêu cầu kiểm toán cao, có thể triển khai lịch sử hai chiều thời gian (*bitemporal*).

### 5.3. Chuẩn hóa đơn vị và ý nghĩa chỉ số

Trước khi so sánh giá trị, cần thống nhất:

- Đơn vị: VND/USD, gram/kg, giây/mili giây, múi giờ.
- Phương pháp tính: trước/sau thuế, trước/sau khuyến mại, số gộp hay số ròng, có bao gồm khoản hủy/hoàn hay không.
- Quy tắc làm tròn và dung sai: kiểm tra bằng số thập phân chính xác khi làm việc với tiền; chỉ áp dụng ngưỡng sai số nếu nghiệp vụ cho phép.
- Phạm vi dữ liệu: kênh bán, quốc gia, sản phẩm, trạng thái giao dịch, bản ghi đã quyết toán hay còn chờ xử lý.

Không giải quyết bất đồng ngữ nghĩa bằng cách tăng ngưỡng dung sai tùy tiện. Nếu một nguồn là giá niêm yết và nguồn kia là số tiền thực thu, cần sửa **phép đo** trước khi bàn tới tỷ lệ sai lệch.

## 6. Chất lượng của nguồn tham chiếu cũng phải được đánh giá

Nguồn tham chiếu có thể thiếu khóa, lặp bản ghi, có hai giá cùng hiệu lực, cập nhật muộn hoặc chứa giá trị chưa được duyệt. Một phép kiểm tra downstream đáng tin cậy cần kiểm tra upstream reference trước.

Các quy tắc profiling tối thiểu gồm:

1. **Đầy đủ:** tỷ lệ bản ghi thiếu khóa, đơn vị, thời gian hiệu lực, trường giá trị và trạng thái duyệt.
2. **Hợp lệ:** `valid_to > valid_from` khi có ngày kết thúc; giá trị nằm trong miền nghiệp vụ được phép; đơn vị và schema đúng hợp đồng.
3. **Duy nhất/không mơ hồ:** tại cùng một khóa nghiệp vụ và một thời điểm, có **tối đa một bản tham chiếu được duyệt và có hiệu lực**, trừ khi nghiệp vụ chủ đích cho nhiều mức và có thêm khóa phân biệt.
4. **Bao phủ:** số/tỷ lệ thực thể trong dữ liệu cần kiểm tra có bản tham chiếu phù hợp trong kỳ; phải chỉ rõ mẫu số.
5. **Kịp thời:** độ trễ từ lúc phê duyệt hoặc bắt đầu hiệu lực tới khi bản giá có thể dùng trong pipeline.
6. **Truy vết và thay đổi:** lịch sử phiên bản, nguồn gốc, người duyệt, tỷ lệ thay đổi bất thường và khả năng khôi phục bản cũ.

Nên dùng **trạng thái riêng** khi nguồn chuẩn có vấn đề:

| Kết quả | Ý nghĩa | Hướng xử lý |
| --- | --- | --- |
| `MATCH` | Một bản tham chiếu phù hợp và giá trị khớp | Ghi nhận kiểm chứng thành công |
| `VALUE_MISMATCH` | Một bản tham chiếu phù hợp nhưng giá trị lệch | Điều tra dữ liệu cần kiểm tra hoặc nguồn tham chiếu; chưa tự chọn bên sai |
| `NO_REFERENCE` | Không tìm thấy bản tham chiếu có hiệu lực | Điều tra độ bao phủ, khóa, thời gian và độ trễ |
| `AMBIGUOUS_REFERENCE` | Có hơn một bản tham chiếu đáp ứng phép so khớp | Sửa logic lựa chọn hoặc dữ liệu tham chiếu bị chồng lấn |
| `INCOMPLETE_INPUT` | Thiếu trường đầu vào bắt buộc để so sánh | Xử lý lỗi đầy đủ/hợp lệ ở nguồn |
| `REFERENCE_NOT_READY` | Biết nguồn tham chiếu chưa cập nhật đủ tới thời điểm cần đánh giá | Tạm hoãn hoặc đánh giá lại theo SLA; không kết luận mismatch |
| `UNVERIFIED` | Thiếu bằng chứng đủ tin cậy hoặc có xung đột chưa phân giải | Cách ly kết luận, gửi người sở hữu dữ liệu xác minh |

Trong một báo cáo, không được tính `NO_REFERENCE` hay `UNVERIFIED` thành `MATCH`, nhưng cũng không nên tự động gọi mọi trường hợp đó là **dữ liệu nghiệp vụ sai**. Chúng là vấn đề khác nhau và cần có chỉ số riêng.

## 7. Thực hành SQL: đối chiếu giá lịch sử đúng thời điểm

Giả định PostgreSQL có hai bảng sau:

```text
staging_order_lines
  source_row_id BIGINT PRIMARY KEY,
  order_line_id TEXT, product_id TEXT,
  order_at TIMESTAMPTZ,
  listed_unit_price_vnd NUMERIC(18, 0),
  ingested_at TIMESTAMPTZ

product_price_reference
  reference_id TEXT PRIMARY KEY,
  product_id TEXT,
  valid_from TIMESTAMPTZ,
  valid_to TIMESTAMPTZ NULL,
  list_price_vnd NUMERIC(18, 0),
  approval_status TEXT,
  recorded_at TIMESTAMPTZ
```

Quy tắc nghiệp vụ của ví dụ: mỗi dòng đơn có **một sản phẩm**, `listed_unit_price_vnd` là **giá niêm yết trước khuyến mại và thuế tại thời điểm đặt hàng**, đơn vị VND. Bảng `product_price_reference` có các phiên bản giá được phê duyệt, với khoảng hiệu lực `[valid_from, valid_to)`. Giả sử ở ví dụ này `product_id` đã là định danh chuẩn duy nhất, không có mức giá riêng theo khu vực/kênh; nếu thực tế có, phải thêm các khóa đó vào `JOIN`.

Để tái hiện một lần đánh giá, dùng mốc `evaluation_cutoff` cố định thay vì phụ thuộc trực tiếp vào `NOW()`:

```sql
-- PostgreSQL. Mỗi source_row_id là một bản ghi vật lý duy nhất.
-- Bảng tham chiếu phải được profiling riêng trước khi diễn giải mismatch.
WITH params AS (
    SELECT TIMESTAMPTZ '2026-01-18 12:00:00+07' AS evaluation_cutoff
),
matched AS (
    SELECT
        o.source_row_id,
        o.order_line_id,
        o.product_id,
        o.order_at,
        o.listed_unit_price_vnd,
        COUNT(r.reference_id) AS reference_count,
        MAX(r.list_price_vnd) AS reference_price_vnd,
        MAX(r.reference_id) AS reference_id
    FROM staging_order_lines AS o
    CROSS JOIN params AS p
    LEFT JOIN product_price_reference AS r
      ON r.product_id = o.product_id
     AND r.approval_status = 'APPROVED'
     AND r.recorded_at <= p.evaluation_cutoff
     AND r.valid_from <= o.order_at
     AND (r.valid_to IS NULL OR o.order_at < r.valid_to)
    WHERE o.ingested_at <= p.evaluation_cutoff
    GROUP BY
        o.source_row_id, o.order_line_id, o.product_id,
        o.order_at, o.listed_unit_price_vnd
)
SELECT
    source_row_id,
    order_line_id,
    product_id,
    reference_count,
    CASE WHEN reference_count = 1 THEN reference_id END
        AS matched_reference_id,
    CASE WHEN reference_count = 1 THEN reference_price_vnd END
        AS matched_reference_price_vnd,
    CASE
        WHEN product_id IS NULL OR BTRIM(product_id) = ''
          OR order_at IS NULL OR listed_unit_price_vnd IS NULL
            THEN 'INCOMPLETE_INPUT'
        WHEN reference_count = 0
            THEN 'NO_REFERENCE'
        WHEN reference_count > 1
            THEN 'AMBIGUOUS_REFERENCE'
        WHEN reference_price_vnd IS NULL
            THEN 'UNVERIFIED'
        WHEN listed_unit_price_vnd <> reference_price_vnd
            THEN 'VALUE_MISMATCH'
        ELSE 'MATCH'
    END AS check_result
FROM matched
ORDER BY source_row_id;
```

**Giải thích từng điểm quan trọng:**

- `LEFT JOIN` giữ lại những dòng không tìm thấy giá tham chiếu. Nếu dùng `INNER JOIN`, các trường hợp thiếu nguồn chuẩn biến mất khỏi mẫu đánh giá, làm tỷ lệ chất lượng có vẻ tốt hơn thực tế.
- Điều kiện `valid_from <= order_at` và `order_at < valid_to` chọn đúng giá **đang có hiệu lực khi đặt hàng**. So với giá hiện tại sẽ gây sai lệch giả ở các đơn lịch sử.
- `recorded_at <= evaluation_cutoff` chỉ dùng các phiên bản tham chiếu đã có trong hệ thống trước lần đánh giá. Cùng với cutoff cố định, điều này hỗ trợ tái hiện; để tái hiện sau khi có chỉnh sửa hồi tố, cần lưu snapshot/phiên bản đã kiểm tra hoặc lịch sử record-time đầy đủ.
- `reference_count = 0` nghĩa là **chưa tìm được giá chuẩn theo điều kiện chọn**, không nhất thiết giá của đơn sai. Có thể do thiếu bao phủ, chậm đồng bộ, sai khóa hoặc thời điểm.
- `reference_count > 1` cho thấy phép đối chiếu mơ hồ; không lấy `MAX` làm “giá đúng”. Các giá trị `MAX(...)` trong CTE chỉ được sử dụng làm kết quả khi `reference_count = 1`.
- `source_row_id` là khóa kỹ thuật dùng để giữ từng dòng đầu vào riêng biệt. Cần kiểm tra **trùng `order_line_id`** theo quy tắc nghiệp vụ bằng truy vấn riêng; không gom các dòng trùng trước rồi làm mất tín hiệu lỗi.
- `NUMERIC(18, 0)` và phép `<>` phù hợp với quy tắc ví dụ so sánh **giá VND nguyên số**. Nếu hệ thống sử dụng giá có phần thập phân, ngoại tệ hoặc quy tắc làm tròn khác, phải thống nhất cách biểu diễn và sai số trước khi đối chiếu.

Để phát hiện nhiều bản giá được duyệt có **khoảng hiệu lực chồng lấn** cho cùng sản phẩm:

```sql
SELECT a.product_id,
       a.reference_id AS first_reference_id,
       b.reference_id AS second_reference_id
FROM product_price_reference AS a
JOIN product_price_reference AS b
  ON a.product_id = b.product_id
 AND a.reference_id < b.reference_id
 AND a.valid_from < COALESCE(b.valid_to, 'infinity'::timestamptz)
 AND b.valid_from < COALESCE(a.valid_to, 'infinity'::timestamptz)
WHERE a.approval_status = 'APPROVED'
  AND b.approval_status = 'APPROVED';
```

Truy vấn trên giả định mỗi `reference_id` là duy nhất và khoảng hiệu lực có `valid_from` không rỗng, `valid_to` lớn hơn `valid_from`. Cần kiểm tra các điều kiện đó **riêng**, vì dòng có thời gian `NULL` hoặc khoảng hiệu lực đảo ngược có thể không xuất hiện ở phép nối. Khi sản phẩm có nhiều mức giá hợp lệ cho các kênh/địa bàn khác nhau, hãy đưa những chiều đó vào khóa để tránh báo chồng lấn sai.

**Lưu ý về phiên bản sửa hồi tố:** Nếu cùng một giá có nhiều bản hiệu chỉnh được ghi lại dưới dạng nhiều dòng, truy vấn cần thêm quy tắc chọn **phiên bản bản ghi còn hiệu lực theo recorded-time**. Nếu không có thông tin đủ để chọn một phiên bản duy nhất, hãy trả `AMBIGUOUS_REFERENCE` và sửa thiết kế tham chiếu; không âm thầm loại bản cũ bằng `DISTINCT`.

## 8. Minh họa quy tắc tương đương bằng Java

Trong pipeline Java, có thể đưa logic chọn nguồn tham chiếu thành một thành phần có đầu ra rõ ràng. Ví dụ Java 17+ dùng `BigDecimal` để tránh lỗi so sánh tiền bằng số thực nhị phân; danh sách tham chiếu giả định đã tải từ nguồn được quản trị:

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.List;
import java.util.Objects;

public class PriceReferenceCheck {
    record OrderLine(String productId, Instant orderAt,
                     BigDecimal listedPriceVnd) {}

    record PriceReference(String referenceId, String productId,
                          Instant validFrom, Instant validTo,
                          Instant recordedAt, boolean approved,
                          BigDecimal listPriceVnd) {}

    enum Result {
        MATCH, VALUE_MISMATCH, NO_REFERENCE,
        AMBIGUOUS_REFERENCE, INCOMPLETE_INPUT, UNVERIFIED
    }

    static Result evaluate(OrderLine line,
                           List<PriceReference> referenceRows,
                           Instant evaluationCutoff) {
        Objects.requireNonNull(line);
        Objects.requireNonNull(referenceRows);
        Objects.requireNonNull(evaluationCutoff);

        if (line.productId() == null || line.productId().isBlank()
                || line.orderAt() == null || line.listedPriceVnd() == null) {
            return Result.INCOMPLETE_INPUT;
        }

        List<PriceReference> candidates = referenceRows.stream()
            .filter(Objects::nonNull)
            .filter(r -> r.approved()
                && Objects.equals(r.productId(), line.productId())
                && r.recordedAt() != null
                && !r.recordedAt().isAfter(evaluationCutoff)
                && r.validFrom() != null
                && !line.orderAt().isBefore(r.validFrom())
                && (r.validTo() == null
                    || line.orderAt().isBefore(r.validTo())))
            .toList();

        if (candidates.isEmpty()) return Result.NO_REFERENCE;
        if (candidates.size() > 1) return Result.AMBIGUOUS_REFERENCE;

        BigDecimal expected = candidates.get(0).listPriceVnd();
        if (expected == null) return Result.UNVERIFIED;
        return line.listedPriceVnd().compareTo(expected) == 0
            ? Result.MATCH : Result.VALUE_MISMATCH;
    }
}
```

Đoạn code chỉ mô tả **một quy tắc giá niêm yết**; chưa thay thế các bước chuẩn hóa định danh, kiểm tra ngày hiệu lực không hợp lệ, lựa chọn snapshot ghi nhận, xác thực nguồn chuẩn hay đối soát thanh toán. Khi xử lý nhiều triệu dòng, không nên tải mọi tham chiếu vào bộ nhớ rồi quét toàn bộ với mỗi dòng: có thể dùng bảng tra cứu được lập chỉ mục, cache theo khóa và phiên bản hoặc phép nối tại hệ thống dữ liệu. Với độ trễ tham chiếu chưa đáp ứng SLA, cần biểu diễn `REFERENCE_NOT_READY` ở tầng điều phối thay vì vội kết luận `NO_REFERENCE`/`VALUE_MISMATCH`.

## 9. Thiết kế chỉ số chất lượng và chỉ số tin cậy của phép đối chiếu

Hai tỷ lệ có vẻ giống nhau nhưng trả lời các câu hỏi khác nhau:

\[
\text{Coverage} = \frac{\text{Số bản ghi có đúng 1 tham chiếu phù hợp}}{\text{Tổng bản ghi trong phạm vi cần đối chiếu}} \times 100\%
\]

\[
\text{Match rate} = \frac{\text{Số bản ghi MATCH}}{\text{Số bản ghi có đúng 1 tham chiếu phù hợp và có thể so sánh}} \times 100\%
\]

Giả sử một batch có 1.000 dòng: 900 dòng tìm đúng một nguồn tham chiếu đầy đủ; trong số đó có 882 dòng khớp, 18 dòng lệch. 70 dòng không có tham chiếu, 20 dòng khớp nhiều phiên bản và 10 dòng thiếu trường đầu vào (các nhóm này được phân loại loại trừ nhau trong ví dụ). Khi đó:

- **Coverage = 900/1.000 = 90%.**
- **Match rate = 882/900 = 98%.**
- **Tỷ lệ `VALUE_MISMATCH` trên toàn batch = 18/1.000 = 1,8%.**
- **Có 100 dòng không thể xác minh bằng quy tắc này**, cần được theo dõi riêng theo nguyên nhân.

Không được công bố “98% dữ liệu đúng” mà không nói rõ chỉ có 90% tập dữ liệu được tham chiếu đầy đủ. Đồng thời, `MATCH` chứng minh sự phù hợp với **nguồn đã chọn**, chưa tự chứng minh nguồn đó đúng với thực tế.

Để đánh giá chất lượng phép kiểm tra, nên giám sát thêm:

| Nhóm chỉ số | Ví dụ | Câu hỏi mà chỉ số trả lời |
| --- | --- | --- |
| Chất lượng tham chiếu | Tỷ lệ khóa trùng, khoảng hiệu lực chồng lấn, trường quan trọng thiếu | Bản chuẩn có đủ sạch để dùng làm căn cứ không? |
| Độ bao phủ | Coverage theo kênh, vùng, sản phẩm, ngày/giờ | Những nhóm nào chưa có căn cứ so sánh? |
| Sai lệch | Match rate, số `VALUE_MISMATCH`, độ lệch tiền tuyệt đối | Quy tắc phát hiện bao nhiêu khác biệt và mức độ là bao nhiêu? |
| Độ trễ | p95 thời gian từ phê duyệt đến khả dụng, số `REFERENCE_NOT_READY` | Bằng chứng có sẵn đúng thời hạn không? |
| Chất lượng so khớp | Tỷ lệ ghép mơ hồ/không khớp, tỷ lệ kết luận sai khi lấy mẫu xác minh | Logic ghép có gây báo động sai hoặc bỏ sót không? |
| Khả năng truy vết | Tỷ lệ kết quả ghi `rule_version`, `reference_id`, cutoff và nguồn | Có tái hiện được kết luận khi bị chất vấn không? |

Một tỷ lệ `MATCH` tăng đột biến cũng không luôn là tin tốt: có thể pipeline vô tình loại bỏ các dòng `NO_REFERENCE`, chỉ còn phần dễ ghép. Cần theo dõi **mẫu số và phân phối trạng thái**, không chỉ một phần trăm tổng hợp.

## 10. Xử lý bất đồng và vận hành đối chiếu trong pipeline

```mermaid
flowchart TD
    A["Chốt khẳng định, khóa, thời gian và SLA"] --> B["Chọn nguồn chuẩn và bằng chứng"]
    B --> C{"Nguồn đủ điều kiện?"}
    C -->|Không| U["UNVERIFIED / REFERENCE_NOT_READY"]
    C -->|Có| D["Chuẩn hóa & đối chiếu theo phiên bản"]
    D --> E{"Kết quả"}
    E -->|Khớp| P["MATCH: lưu dấu vết"]
    E -->|Lệch| M["VALUE_MISMATCH: điều tra"]
    E -->|Không có/đa nghĩa| R["NO_REFERENCE / AMBIGUOUS_REFERENCE"]
    M --> F["Xác minh bằng chứng, sửa đúng nguồn"]
    R --> F
    U --> F
    F --> G["Chạy lại có kiểm soát, đo hậu quả"]
```

### 10.1. Không tự động chọn bên thắng khi lệch

`VALUE_MISMATCH` chỉ nói rằng **hai giá trị không đồng ý** theo quy tắc đã xác định. Nguồn cần kiểm tra có thể sai; nhưng cũng có thể bảng tham chiếu chưa cập nhật hoặc có sai sót. Một quy trình xử lý hợp lý là:

1. Lưu `subject_record_id`, tên quy tắc và phiên bản, `reference_id`, thời điểm sự kiện, cutoff, hai giá trị được so sánh và mã kết quả.
2. Kiểm tra mẫu lỗi theo mức độ ảnh hưởng: số tiền, số khách/đơn, nhóm quan trọng, việc đã gây hành động downstream chưa.
3. Xác minh lại ngữ nghĩa, đơn vị, khóa nối, múi giờ và lịch sử nguồn trước khi kết luận nguyên nhân.
4. Dựa vào chứng từ, nhật ký phê duyệt hoặc chủ sở hữu nguồn để quyết định sửa dữ liệu gốc, sửa tham chiếu, sửa logic so khớp hay chấp nhận ngoại lệ có thời hạn.
5. Chạy lại phép đánh giá trên dữ liệu đã sửa; kiểm tra downstream và lưu lịch sử điều chỉnh. Nếu có backfill hoặc replay sự kiện, dùng khóa idempotency để tránh tạo bản ghi/nhân tác vụ.

### 10.2. Tách “cách ly để xử lý” khỏi “chặn toàn bộ pipeline”

Không phải mọi lỗi nguồn đối chiếu đều cần dừng dịch vụ. Có thể quy định:

- **Chặn/cách ly:** dữ liệu thanh toán giá trị lớn bất đồng với giao dịch đã quyết toán; việc tiếp tục có khả năng gây chuyển tiền sai.
- **Cho chạy có cảnh báo:** thuộc tính phân tích không quan trọng tạm thiếu tham chiếu, miễn là downstream biết cờ chất lượng và báo cáo không khẳng định đã kiểm chứng.
- **Đợi rồi thử lại:** bản tham chiếu cập nhật theo lô chưa đến thời hạn SLA; đánh dấu `REFERENCE_NOT_READY`, sau đó đánh giá lại theo lịch.
- **Đưa vào hàng xác minh:** nhiều bản nguồn đều có bằng chứng nhưng không phân định được; cần người chịu trách nhiệm đưa ra phán quyết và ghi nhận quyết định.

Việc xử lý phụ thuộc tác động nghiệp vụ, tính đảo ngược của hành động và thời hạn sử dụng dữ liệu. Hãy tránh “sửa cho khớp” bằng cách ghi đè thẳng dữ liệu gốc theo bản tham chiếu không có bằng chứng.

### 10.3. Lưu dấu vết để tái hiện

Một bản ghi kết quả kiểm tra tối thiểu nên lưu:

```json
{
  "subject_record_id": "OL-101",
  "rule_id": "ORDER_LIST_PRICE_AS_OF",
  "rule_version": "1.0",
  "evaluation_cutoff": "2026-01-18T05:00:00Z",
  "event_time": "2026-01-14T02:00:00Z",
  "reference_source": "approved_product_price_history",
  "reference_id": "P42-PRICE-V1",
  "reference_version": "2026-01-01",
  "check_result": "MATCH"
}
```

Đây là **định dạng minh họa**, không phải schema bắt buộc. Khi cần kiểm toán, có thể lưu ID phiên bản snapshot hoặc hash nội dung tham chiếu và định danh pipeline; với dữ liệu nhạy cảm, chỉ lưu mã định danh/giá trị đã được kiểm soát theo chính sách thay vì in đầy đủ vào log. Quy tắc truy xuất kết quả phải giữ khả năng trả lời: **đã kiểm tra bằng nguồn nào, lúc nào, với phiên bản nào và vì sao kết luận như vậy?**

## 11. Tình huống thực hành: chọn nguồn để kiểm tra dữ liệu giao dịch

Một hệ thống có ba nguồn:

- **A — `order_service`:** ghi nhận số tiền đơn hàng và trạng thái `PAID`; cập nhật ngay lúc người dùng thao tác, có thể ghi trạng thái trước khi đơn vị thanh toán xác nhận cuối cùng.
- **B — `payment_ledger`:** lưu các sự kiện thu/hoàn tiền có định danh giao dịch, trạng thái đã quyết toán và thời điểm xảy ra; có độ trễ tối đa theo SLA đối soát.
- **C — `daily_sales_export`:** báo cáo CSV tạo từ `order_service` vào cuối ngày, phục vụ dashboard; không có bằng chứng thanh toán độc lập.

Yêu cầu: đánh giá khẳng định **“số tiền ròng thực thu của mỗi đơn đến thời điểm chốt T là đúng”**.

**Phân tích lựa chọn:**

1. Nguồn A phù hợp để biết **số tiền hệ thống đơn hàng kỳ vọng**, nhưng chính giá trị ở A là đối tượng cần kiểm tra.
2. Nguồn C được tạo từ A, nên chỉ phù hợp đối chiếu tính nhất quán dữ liệu xuất báo cáo; không độc lập để xác minh tiền thực thu.
3. Nguồn B là ứng viên chính cho giá trị thực thu **khi đã xử lý đủ các sự kiện thanh toán được xác nhận**, gồm hoàn tiền và hủy theo quy tắc nghiệp vụ; cần xác định `as-of T`, thời gian ghi nhận và SLA để không coi giao dịch đang chờ quyết toán là sai.

Nếu `payment_ledger` chứa nhiều sự kiện cho một đơn, không nối trực tiếp từng dòng ledger với từng dòng đơn rồi so tổng. Trước hết cần kiểm tra trùng `transaction_id`/event replay, xác định loại giao dịch hợp lệ và tổng hợp tới **grain một dòng cho mỗi `order_id` tại T**. Sau đó mới đối chiếu với trường số tiền ròng trên nguồn A. Với các khoản tiền chưa quyết toán, nên ghi **chưa đủ căn cứ**, không tự suy ra bằng 0.

### Bài tập áp dụng

1. Với bảng giá ở mục 5, xác định giá tham chiếu cho `P-42` vào ngày 14/01 và 16/01/2026. Giải thích tại sao dùng bảng giá hiện tại cho đơn 14/01 sẽ gây kết luận sai.
2. Nếu bảng giá có thêm một phiên bản được duyệt hiệu lực từ 10/01 đến 20/01 cho chính `P-42` với cùng phạm vi áp dụng, kết quả SQL nên là gì? Nêu lý do không được chọn ngẫu nhiên một dòng.
3. Nếu 100 trong 1.000 dòng đơn không có giá tham chiếu tại thời điểm tương ứng, hãy nêu ít nhất ba nguyên nhân khác nhau và cách phân biệt bằng dữ liệu.
4. Thiết kế `rule_id`, khóa nghiệp vụ, timestamp, tham chiếu và kết quả cần lưu để có thể kiểm tra lại cùng một báo cáo sau sáu tháng.
5. Chỉ ra một phép đối chiếu **nhất quán** và một phép đối chiếu **chính xác** cho trường `net_paid_vnd`; giải thích yêu cầu tính độc lập của bằng chứng.

**Gợi ý tự kiểm:** Với bài 1, lần lượt là **120.000 VND** và **135.000 VND** theo khoảng hiệu lực. Bài 2 phải là **`AMBIGUOUS_REFERENCE`**, trừ khi mô hình dữ liệu cung cấp rõ khóa phân biệt hoặc quy tắc chọn phiên bản hợp lệ. Bài 3 có thể do chưa có giá lịch sử, sai mapping `product_id`, bản tham chiếu chưa được duyệt, cập nhật muộn hoặc vùng/kênh bán chưa được bao phủ; cần phân loại trước khi gọi là giá đơn sai.

## 12. Checklist trước khi đưa quy tắc đối chiếu vào vận hành

- [ ] Xác định rõ khẳng định chất lượng, mức rủi ro và quyết định nghiệp vụ phụ thuộc vào kết quả.
- [ ] Xác định *grain*, khóa đối chiếu, thuộc tính, đơn vị, múi giờ và ngữ nghĩa giá trị.
- [ ] Nêu rõ nguồn tham chiếu chính, nguồn bằng chứng bổ sung, người chịu trách nhiệm và phạm vi được áp dụng.
- [ ] Kiểm tra mức độ độc lập, độ bao phủ, tính đúng và quyền sử dụng nguồn tham chiếu.
- [ ] Có quy tắc hiệu lực thời gian, versioning, cutoff và xử lý sửa hồi tố.
- [ ] Profiling nguồn tham chiếu: khóa thiếu, trùng, giá trị không hợp lệ và khoảng hiệu lực chồng lấn.
- [ ] Phân loại riêng `MATCH`, `VALUE_MISMATCH`, `NO_REFERENCE`, `AMBIGUOUS_REFERENCE` và trạng thái chưa đủ căn cứ.
- [ ] Công bố đầy đủ mẫu số của tỷ lệ đối chiếu, coverage, độ trễ và số lượng ngoại lệ.
- [ ] Lưu ID bản ghi, ID tham chiếu, phiên bản quy tắc và thời điểm để tái hiện kết quả.
- [ ] Có chủ sở hữu, SLA, hướng xử lý bản ghi lỗi, điều kiện chạy lại và cảnh báo theo mức độ ảnh hưởng.

## Ghi nhớ

Nguồn đối chiếu đáng tin cậy phải **đúng thẩm quyền, đúng khẳng định, đúng thực thể, đúng thời điểm và có thể truy vết**. Một phép `JOIN` cho kết quả trùng khớp chỉ chứng minh hai dữ liệu đồng ý trong điều kiện đã đặt ra; muốn khẳng định **chính xác**, phải có bằng chứng đủ độc lập và phù hợp mục đích. Trong **DATA_QUALITY**, việc chọn và đánh giá nguồn tham chiếu là bước nền trước khi dùng SQL/Java để đặt quy tắc, đo chỉ số, phát hiện bất thường và xử lý bản ghi lỗi; khi nguồn chưa đủ tin cậy, kết quả chính xác nhất đôi khi là **“chưa thể xác minh”**.
