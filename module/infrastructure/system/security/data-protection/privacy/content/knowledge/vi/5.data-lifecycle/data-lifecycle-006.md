# Lưu trữ dài hạn và lưu trữ pháp lý

> **Chương:** Vòng đời dữ liệu  
> **Phạm vi:** Bảo vệ quyền riêng tư trong suốt vòng đời dữ liệu cá nhân, đặc biệt ở giai đoạn lưu giữ dài hạn, lưu trữ theo nghĩa vụ pháp lý, tạm dừng xóa để bảo toàn chứng cứ (legal hold), hết hạn lưu giữ và tiêu hủy dữ liệu. Bài học kết hợp Privacy by Design, giới hạn mục đích, tối thiểu hóa, minh bạch, thực thi quyền chủ thể dữ liệu, quản lý chia sẻ và đánh giá tác động quyền riêng tư.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **lưu trữ vận hành**, **lưu trữ dài hạn (archive)**, **sao lưu (backup)**, **lưu giữ theo nghĩa vụ pháp lý (legal retention)** và **legal hold**.
2. Thiết kế chính sách lưu giữ dựa trên **mục đích, căn cứ xử lý, thời điểm bắt đầu tính hạn, thời hạn và hành động khi hết hạn**, thay vì giữ dữ liệu vô thời hạn.
3. Giải thích khi nào có thể giới hạn hoặc tạm dừng xóa dữ liệu vì một nghĩa vụ hợp lệ và vì sao ngoại lệ đó phải có **phạm vi, người phê duyệt, rà soát và điều kiện kết thúc**.
4. Thiết kế kho lưu trữ dài hạn có phân quyền, mã hóa, bảo toàn tính toàn vẹn, nhật ký truy cập và cơ chế xóa hoặc khôi phục có kiểm soát.
5. Xử lý yêu cầu của chủ thể dữ liệu, đối tác xử lý, log, bản sao lưu, dữ liệu phân tích và sự cố trong bối cảnh lưu giữ dài hạn.
6. Mô tả cách kiểm thử chính sách lưu giữ và xây dựng bằng chứng phục vụ kiểm toán hoặc đánh giá tác động quyền riêng tư (PIA/DPIA).

## 1. Vì sao lưu giữ dữ liệu dài hạn là vấn đề quyền riêng tư?

Một dịch vụ có thể cần lưu chứng từ để thực hiện nghĩa vụ được áp dụng hoặc giải quyết tranh chấp. Cùng lúc đó, việc giữ dữ liệu cá nhân lâu hơn mức cần thiết làm tăng khả năng dữ liệu bị truy cập, liên kết, suy luận, tiết lộ hoặc sử dụng lại ngoài mục đích ban đầu.

Giả sử một nền tảng thương mại điện tử lưu hồ sơ đơn hàng. Sau khi giao hàng và hết thời gian hỗ trợ, tổ chức vẫn có thể cần giữ **một số chứng từ giao dịch** cho nghĩa vụ thuế, kế toán hoặc giải quyết khiếu nại theo quy định phù hợp. Nhưng điều đó không tự động có nghĩa phải giữ mã thiết bị, nhật ký vị trí chính xác, bản ghi hành vi xem sản phẩm, nội dung chat và mọi bản sao dữ liệu trong cùng thời hạn.

Cần giải quyết đồng thời hai câu hỏi:

- **Có được phép và có cần lưu dữ liệu này đến thời điểm đó không?** Câu trả lời đòi hỏi mục đích cụ thể và căn cứ xử lý phù hợp.
- **Nếu phải lưu, có thể giảm khả năng dữ liệu bị sử dụng ngoài phạm vi, bị truy cập hoặc tồn tại sau khi hết nghĩa vụ không?** Câu trả lời liên quan kiến trúc, phân quyền, vòng đời, kiểm toán và xóa dữ liệu.

**Nguyên tắc nền tảng:** Lưu trữ dài hạn là một giai đoạn của vòng đời dữ liệu, không phải lý do mặc định để bỏ giới hạn mục đích, bỏ các quyền liên quan hoặc ngừng đánh giá sự cần thiết của từng trường dữ liệu.

## 2. Phân biệt những khái niệm dễ nhầm

| Khái niệm | Mục tiêu chính | Ví dụ | Có thể thay thế cho nhau không? |
| --- | --- | --- | --- |
| **Lưu trữ vận hành (active storage)** | Hỗ trợ chức năng đang hoạt động | Hồ sơ đơn hàng đang giao trong database giao dịch | Không; dữ liệu thường cần truy cập thường xuyên |
| **Kho lưu trữ dài hạn (archive)** | Bảo quản hồ sơ ít dùng nhưng còn cần cho mục đích đã xác định | Chứng từ đơn hàng đã kết thúc được chuyển sang kho riêng | Không phải backup; vẫn phải có danh mục, phân quyền và hạn lưu |
| **Sao lưu (backup)** | Khôi phục hệ thống sau sự cố mất hoặc hỏng dữ liệu | Bản sao database hằng ngày để phục hồi | Không phải archive hoặc bằng chứng rằng tổ chức được giữ mọi dữ liệu mãi |
| **Lưu giữ theo nghĩa vụ pháp lý (legal retention)** | Giữ tập thông tin và khoảng thời gian thực sự cần theo nghĩa vụ áp dụng | Một loại hóa đơn, hồ sơ giao dịch hoặc hồ sơ bắt buộc khác | Chỉ áp dụng đúng loại hồ sơ và phạm vi nghĩa vụ |
| **Legal hold / litigation hold** | Tạm dừng xóa hoặc thay đổi có thể làm mất chứng cứ thuộc phạm vi vụ việc | Bảo toàn email và chứng từ liên quan một tranh chấp đang được xử lý | Không đồng nghĩa thời hạn lưu trữ pháp lý chung; phải có điều kiện giải phóng |
| **Quy trình tiêu hủy (disposition)** | Xóa, ẩn danh hóa hợp lệ hoặc chuyển trạng thái khi hết nhu cầu và không còn ngoại lệ | Xóa bản ghi và các bản sao theo quy trình | Phải dựa trên chính sách và trạng thái thực tế |

### 2.1. Archive và backup không giống nhau

**Archive** thường phục vụ việc tra cứu hồ sơ cũ có giá trị được xác định; dữ liệu có danh mục, người sở hữu, quyền truy cập và thời hạn dự kiến. **Backup** thường phục vụ khả năng phục hồi sau sự cố; dữ liệu có thể được lưu theo snapshot hoặc chuỗi bản sao và không nhất thiết cho phép xóa từng hồ sơ trực tiếp.

Nếu xây kho `archive` từ những bản backup rồi cho phép tìm kiếm tùy ý, tổ chức có thể tạo ra một **kho dữ liệu cá nhân không được kiểm soát đúng mục đích**. Ngược lại, nếu gọi archive là “backup” để tránh xóa dữ liệu hết hạn, cơ chế lưu giữ đã mất tính giải trình.

### 2.2. Legal retention và legal hold khác nhau

- **Legal retention** thường phát sinh từ yêu cầu lưu giữ một loại hồ sơ trong một thời hạn, được xác định theo luật, quy định, hợp đồng hoặc nghĩa vụ cụ thể có hiệu lực trong bối cảnh áp dụng. Tổ chức phải kiểm tra chính xác quy tắc phù hợp, kể cả thời điểm tính hạn và ngoại lệ.
- **Legal hold** là chỉ đạo bảo toàn **những hồ sơ có liên quan** đến một vụ kiện, điều tra, yêu cầu của cơ quan có thẩm quyền hoặc tình huống chứng cứ được dự kiến hợp lý, tùy khung pháp lý. Hold có thể vượt qua thời hạn hủy thông thường trong phạm vi cần thiết, nhưng không phải lý do để giữ mọi dữ liệu của mọi khách hàng vô thời hạn.

Ví dụ, chính sách của doanh nghiệp cho xóa log hỗ trợ sau một khoảng thời gian nhất định. Nếu bộ phận pháp lý xác định một nhóm log cụ thể là chứng cứ cần bảo toàn trong tranh chấp, legal hold có thể tạm ngừng xóa **nhóm liên quan**, trong khi dữ liệu không liên quan vẫn tuân thủ chính sách thông thường.

**Không tự suy ra thời hạn từ bài học.** Thời hạn bắt buộc, quyền của chủ thể, điều kiện lưu giữ và chế tài phụ thuộc quốc gia, ngành, loại hồ sơ, quan hệ giữa các bên và thời điểm áp dụng; cần xác minh với bộ phận pháp lý/tuân thủ có thẩm quyền khi thiết kế chính sách thực tế.

## 3. Bắt đầu từ mục đích, không bắt đầu từ dung lượng lưu trữ

Một quyết định lưu giữ hợp lý phải trả lời liên tục các câu hỏi:

1. **Giữ dữ liệu gì?** Mỗi tập dữ liệu và trường thông tin có định danh, mô tả và mức nhạy cảm.
2. **Giữ để làm gì?** Ví dụ xử lý giao dịch, hỗ trợ khách hàng, bảo đảm an ninh, lưu chứng từ theo nghĩa vụ hoặc giải quyết tranh chấp.
3. **Căn cứ nào cho việc lưu?** Có nghĩa vụ bắt buộc hay một cơ sở xử lý phù hợp khác? Căn cứ cho vận hành và căn cứ cho lưu trữ có thể khác nhau.
4. **Thời hạn bắt đầu từ sự kiện nào?** Ngày thu thập, ngày giao dịch kết thúc, ngày kết thúc hợp đồng, ngày hoàn thành nghĩa vụ hoặc mốc được quy định.
5. **Khi nào và bằng cách nào kết thúc?** Xóa, ẩn danh hóa được kiểm chứng, chuyển mục đích theo căn cứ mới hoặc giữ trong một ngoại lệ được phê duyệt.
6. **Ai chịu trách nhiệm?** Chủ sở hữu nghiệp vụ, bên vận hành kho lưu, bộ phận pháp lý, bảo mật, quyền riêng tư và người phê duyệt ngoại lệ.

### 3.1. Tránh “mục đích dự phòng” mơ hồ

Các câu như “lưu để phục vụ phân tích sau này”, “đề phòng khi cần” hoặc “để AI học thêm” chưa đủ cụ thể để xác định dữ liệu, thời hạn và phạm vi sử dụng.

Ví dụ: bộ phận vận hành chỉ cần **số đơn hàng lỗi theo tuần**. Việc lưu nguyên thông tin người mua, địa chỉ nhà và số điện thoại trong kho phân tích suốt nhiều năm có thể không cần thiết. Hãy cân nhắc tạo báo cáo tổng hợp, giới hạn ngày/tháng hoặc loại bỏ định danh trước khi lưu.

### 3.2. Tách dữ liệu cùng một đơn hàng theo mục đích

Một đơn hàng có thể chứa nhiều loại dữ liệu có vòng đời khác nhau:

| Nhóm dữ liệu | Mục đích thường gặp | Câu hỏi lưu giữ |
| --- | --- | --- |
| Thông tin giao dịch/chứng từ | Xử lý thanh toán, đối soát, nghĩa vụ lưu chứng từ | Chính xác những trường nào phải giữ và đến ngày nào? |
| Địa chỉ giao hàng | Thực hiện giao hàng, giải quyết sự cố giao nhận | Có cần giữ đầy đủ sau khi việc giao nhận kết thúc không? |
| Nhật ký hỗ trợ | Giải quyết yêu cầu khách hàng | Mốc nào tính ngày hết hạn? Có yêu cầu tranh chấp đang mở không? |
| Dữ liệu hành vi duyệt web | Cải thiện tính năng đã xác định | Có thể tổng hợp và xóa định danh sớm hơn không? |
| Log bảo mật | Điều tra và phát hiện sự cố | Có thể giảm chi tiết, giới hạn người tra cứu và hạn lưu riêng không? |
| Dữ liệu phục vụ tiếp thị | Gửi bản tin theo phạm vi lựa chọn/căn cứ phù hợp | Khi rút đồng ý hoặc hết mục đích, phần nào còn cần lưu để ghi nhận lựa chọn? |

**Không thiết lập một hạn lưu cho cả bảng `orders` chỉ vì tất cả trường nằm trong cùng một row.** Có thể cần tách dữ liệu hoặc dùng projection, archive bundle tối thiểu và cơ chế xóa riêng từng mục đích.

## 4. Thiết kế lịch lưu giữ (retention schedule)

Lịch lưu giữ là tài liệu vận hành mô tả **loại hồ sơ, mục đích, căn cứ, thời điểm bắt đầu, thời hạn, kho chứa, người chịu trách nhiệm và hành động cuối vòng đời**. Nó cần quản lý phiên bản và phê duyệt; logic xóa trong hệ thống phải dựa theo một chính sách tương ứng.

### 4.1. Mẫu danh mục

| Trường quản trị | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `record_type` | Loại hồ sơ | `order_delivery_address` |
| `data_fields` | Các trường lưu | Tỉnh/thành, địa chỉ chi tiết, người nhận |
| `purpose` | Mục đích đã xác định | Giao hàng và xử lý vấn đề liên quan |
| `legal_basis` | Căn cứ xử lý áp dụng | Căn cứ nghiệp vụ/pháp lý được đánh giá |
| `retention_trigger` | Sự kiện bắt đầu tính hạn | Đơn hoàn tất và hết hỗ trợ |
| `retention_rule` | Khoảng thời gian/công thức | Theo chính sách đã phê duyệt |
| `data_store` | Nơi tồn tại | DB, archive, queue, log, đối tác |
| `disposition` | Xử lý cuối kỳ | Xóa an toàn hoặc tổng hợp/ẩn danh hóa hợp lệ |
| `exceptions` | Nghĩa vụ hay hold có thể ngăn xóa | Legal hold đang hoạt động, nghĩa vụ lưu giữ khác |
| `owner` | Người chịu trách nhiệm | Bộ phận nghiệp vụ + privacy/legal |
| `policy_version` | Phiên bản để kiểm toán | `retention-v3` |

Các giá trị mô tả phải phản ánh **dữ liệu thực tế**, bao gồm bản sao trong log, môi trường kiểm thử, nhà cung cấp xử lý và sao lưu.

### 4.2. Minh họa một lịch lưu giữ

**Bảng sau chỉ dùng làm bài tập thiết kế**: thời hạn 14, 30 hoặc 90 ngày là giả định học tập, **không phải hướng dẫn về thời hạn pháp lý**.

| Loại hồ sơ | Mốc bắt đầu | Thời hạn minh họa | Hành động thông thường |
| --- | --- | --- | --- |
| Log lỗi kỹ thuật đã loại dữ liệu cá nhân không cần thiết | Thời điểm tạo log | 14 ngày | Xóa khỏi hệ thống log |
| Địa chỉ giao hàng vận hành | Khi đơn hoàn thành và đóng hỗ trợ | 30 ngày | Xóa chi tiết địa chỉ khỏi kho vận hành nếu không còn mục đích |
| Hồ sơ hỗ trợ không có tranh chấp | Khi ticket được đóng | 90 ngày | Xóa hoặc giảm dữ liệu theo mục đích |
| Báo cáo thống kê đơn hàng | Khi tạo báo cáo | Theo nhu cầu thống kê đã đánh giá | Chỉ lưu dạng tổng hợp nếu phù hợp |
| Chứng từ phải lưu theo quy định | Mốc được nghĩa vụ áp dụng quy định | **Theo quy định đã xác minh, không lấy số ngày giả định** | Chuyển kho hạn chế quyền; xử lý khi hết nghĩa vụ |
| Tập chứng cứ đang legal hold | Khi có chỉ đạo hold hợp lệ | **Đến khi hold được giải phóng sau đánh giá** | Bảo toàn đúng phạm vi; sau đó tính lại hạn lưu |

Một lỗi thường gặp là lấy `created_at + 365 ngày` cho mọi dữ liệu. Nếu thời hạn cần tính từ **ngày hợp đồng chấm dứt**, cách tính theo `created_at` sẽ sai. Các ngày mốc cần có nguồn sự kiện rõ, vùng giờ thống nhất và quy tắc xử lý trường hợp thiếu hoặc sửa ngày.

### 4.3. Tính hạn lưu khi có nhiều mục đích

Nếu một bản ghi thực sự cần cho các mục đích độc lập với thời hạn khác nhau, cần xác định **tập trường và phạm vi** phải giữ ở từng giai đoạn. Không mặc định lấy ngày xa nhất rồi giữ nguyên mọi trường.

Ví dụ:

- Trong lúc thực hiện đơn, ứng dụng cần địa chỉ giao hàng đầy đủ.
- Sau khi giao xong, mục đích vận hành đó kết thúc, nhưng một tập chứng từ tối thiểu có thể còn phải giữ theo nghĩa vụ khác.
- Khi nghĩa vụ cuối cùng kết thúc và không có hold đang hoạt động, dữ liệu còn lại phải được đưa vào quy trình disposition.

Có thể đạt được bằng cách **tách bảng hoặc dữ liệu phục vụ các mục đích**, giảm trường trong archive, và kiểm soát quyền theo từng giai đoạn.

## 5. Vòng đời: active → archive → disposition, với legal hold là điều kiện chặn

```mermaid
flowchart TD
    A[Thu thập đúng mục đích] --> B[Kho vận hành]
    B --> C{Mục đích vận hành còn cần?}
    C -->|Có| B
    C -->|Không| D{Còn căn cứ lưu giữ phù hợp?}
    D -->|Có| E[Kho lưu trữ dài hạn hạn chế truy cập]
    D -->|Không| F{Có legal hold/ngoại lệ hợp lệ?}
    E --> G{Đến kỳ rà soát/hết hạn?}
    G -->|Chưa| E
    G -->|Đến hạn| F
    F -->|Có| H[Kho được bảo toàn đúng phạm vi hold]
    H --> I{Đã phê duyệt giải phóng hold?}
    I -->|Chưa| H
    I -->|Rồi| D
    F -->|Không| J[Xóa hoặc ẩn danh hóa phù hợp]
    J --> K[Kiểm chứng trên hệ thống phụ thuộc]
    K --> L[Ghi kết quả tối thiểu phục vụ giải trình]
```

Sơ đồ mô tả logic nghiệp vụ, không hàm ý rằng mọi bản ghi phải đi qua archive. Nếu hết mục đích và không còn căn cứ lưu giữ phù hợp, dữ liệu nên được đưa trực tiếp vào quy trình xóa/ẩn danh hóa. Với một số trường hợp, dữ liệu cần được **giữ nguyên tính toàn vẹn** trong legal hold nhưng vẫn phải phân quyền và bảo vệ quyền riêng tư.

**Legal hold là điều kiện kiểm soát trong trạng thái hồ sơ**, không phải thao tác “tắt mọi job xóa của công ty”. Khi hold kết thúc, hệ thống phải tính lại các nghĩa vụ và hạn lưu còn hiệu lực trước khi xử lý tiếp; giải phóng hold không đồng nghĩa mặc nhiên được xóa ngay mọi bản ghi.

## 6. Thiết kế kho lưu trữ dài hạn tôn trọng quyền riêng tư

### 6.1. Phân tầng dữ liệu và tách quyền

Kho vận hành tối ưu cho giao dịch hằng ngày; archive tối ưu cho tra cứu có kiểm soát, lâu dài và ít thường xuyên. Một kiến trúc tốt có thể:

- Tách quyền đọc kho giao dịch khỏi quyền đọc archive; nhân viên chăm sóc khách hàng không tự động được xem toàn bộ hồ sơ cũ.
- Sử dụng nguyên tắc **quyền tối thiểu** và cấp quyền theo vai trò, mục đích hoặc yêu cầu có phê duyệt; quyền đặc biệt có thời hạn.
- Xác định “ai được phép tìm kiếm” và “ai được phép xuất hàng loạt” là hai quyền khác nhau.
- Mã hóa khi truyền và khi lưu theo mức rủi ro; quản lý khóa, kiểm soát truy cập khóa và khả năng phục hồi khóa.
- Giới hạn dữ liệu trong metadata và chỉ mục tìm kiếm; index chứa email hoặc tên vẫn là dữ liệu cá nhân.
- Thiết kế luồng **tái sử dụng (rehydration)** từ archive phải được phê duyệt, giới hạn mục đích và ghi vết thích hợp.

Ví dụ, bộ phận kế toán có thể cần một số trường trên hóa đơn được lưu theo nghĩa vụ áp dụng, nhưng không cần toàn bộ lịch sử click, địa chỉ GPS chính xác hoặc thông tin tiếp thị của cùng khách hàng.

### 6.2. Tính toàn vẹn và khả năng kiểm chứng

Hồ sơ phục vụ kiểm toán hoặc chứng cứ có thể yêu cầu chứng minh **nội dung được bảo toàn**, người đã truy cập và thao tác đã thực hiện.

Các kỹ thuật thường dùng:

1. **Hash kiểm tra tính toàn vẹn:** ghi giá trị băm của tệp ở thời điểm nhập archive và so sánh khi đọc lại. Hash chứng minh nội dung trùng với giá trị đã ghi **khi giá trị gốc đáng tin**; riêng hash không tự chứng minh nguồn tạo, danh tính người ký hoặc tính hợp lệ pháp lý.
2. **Chữ ký số, dấu thời gian tin cậy khi thích hợp:** dùng nếu yêu cầu chứng minh nguồn gốc và thời điểm.
3. **Nhật ký thao tác:** ghi chủ thể truy cập, hành động, mục đích hoặc hồ sơ phê duyệt, thời điểm và kết quả; tránh ghi lại nguyên dữ liệu cá nhân vào log.
4. **Cơ chế bất biến có thời hạn (WORM/object lock) khi cần:** ngăn sửa/xóa trong thời gian bảo toàn phù hợp, nhưng cần thiết kế hạn và điều kiện kết thúc trước khi áp dụng.
5. **Kiểm tra định kỳ:** thử đọc được dữ liệu và metadata, kiểm tra integrity, quyền truy cập và khả năng khôi phục.

**Lưu trữ bất biến không mặc nhiên tốt hơn cho quyền riêng tư.** Nếu khóa giữ mọi tài liệu vô thời hạn, hệ thống có thể không thực thi được chính sách xóa. Chỉ chọn cơ chế bất biến, thời gian khóa và phạm vi tương ứng với nhu cầu bằng chứng/nghĩa vụ đã xác định.

### 6.3. An toàn lưu trữ dài hạn

Cân nhắc rủi ro theo toàn bộ chuỗi:

| Rủi ro | Kiểm soát gợi ý |
| --- | --- |
| Tài khoản thông thường đọc được hồ sơ cũ | Phân quyền riêng cho archive, xác thực mạnh, phê duyệt khi truy xuất |
| Sao chép toàn bộ dữ liệu để phân tích ngoài mục đích | Giới hạn quyền xuất, query/projection theo trường, duyệt tác vụ khối lượng lớn |
| Lộ bản sao ngoài môi trường chính | Kiểm kê dữ liệu thử nghiệm, file xuất, bucket và dữ liệu của đối tác |
| Không đọc được sau nhiều năm | Quản lý định dạng, tương thích dữ liệu, kiểm thử truy xuất, bảo quản khóa |
| Không xóa được khi hết hạn | Thiết kế lifecycle job, metadata hạn lưu, đối soát ngoại lệ và bất biến có thời hạn |
| Log tra cứu chứa dữ liệu cá nhân | Ghi sự kiện tối thiểu, quyền truy cập log và chính sách hạn lưu riêng |
| Di chuyển nơi lưu trữ làm phát sinh nghĩa vụ mới | Đánh giá quốc gia/khu vực, bên nhận và các nghĩa vụ chuyển giao liên quan |

### 6.4. Chia sẻ với bên lưu trữ thuê ngoài

Một nhà cung cấp cloud hoặc dịch vụ lưu hồ sơ có thể xử lý dữ liệu cá nhân thay mặt tổ chức. Việc ký hợp đồng không đủ nếu tích hợp kỹ thuật vẫn chia sẻ nhiều hơn cần thiết.

Cần xác định: phạm vi dữ liệu, mục đích xử lý, quyền truy cập của nhà cung cấp, hệ thống/nhà thầu phụ, địa điểm lưu/chuyển dữ liệu, điều kiện hỗ trợ yêu cầu của chủ thể, quy trình sự cố, thời hạn, cách trả/xóa dữ liệu khi chấm dứt hợp đồng và bằng chứng có thể kiểm tra. Các nghĩa vụ cụ thể phụ thuộc khung pháp lý và vai trò của từng bên.

## 7. Legal hold: bảo toàn chứng cứ mà không giữ quá mức

**Legal hold** có thể phát sinh khi tổ chức có nghĩa vụ bảo toàn thông tin liên quan đến một vụ việc, chẳng hạn tranh chấp, tố tụng, điều tra hoặc yêu cầu có thẩm quyền. Việc xác định **có cần hold, phạm vi và thời điểm** phải do bộ phận pháp lý và các bên có trách nhiệm quyết định trong bối cảnh áp dụng.

Không nên để một kỹ sư tự đánh dấu mọi dữ liệu thành `legal_hold = true` chỉ vì “có thể xảy ra kiện tụng”. Cũng không nên để job xóa chạy mặc kệ quyết định bảo toàn đang có hiệu lực.

### 7.1. Quy trình legal hold khả thi

| Bước | Việc cần làm | Kết quả có thể kiểm chứng |
| --- | --- | --- |
| **1. Xác định sự kiện kích hoạt** | Bộ phận pháp lý đánh giá vụ việc và nghĩa vụ bảo toàn | Hồ sơ vụ việc/điều kiện, người phê duyệt, ngày bắt đầu |
| **2. Xác định phạm vi** | Tập hồ sơ, chủ thể liên quan, hệ thống, khoảng thời gian và dữ liệu cần giữ | Tài liệu chỉ rõ tiêu chí phạm vi; hạn chế giữ dữ liệu không liên quan |
| **3. Thông báo và phối hợp** | Pháp lý thông báo đến người sở hữu dữ liệu, IT, quản trị hệ thống và đối tác cần thiết | Danh sách người/đơn vị nhận chỉ đạo và xác nhận tiếp nhận |
| **4. Tạm dừng disposition** | Hệ thống chặn xóa/sửa trong **phạm vi** đã xác định, bảo toàn bản phù hợp | Hold được áp dụng tại DB, archive, file, queue hoặc kho liên quan |
| **5. Bảo toàn và kiểm tra** | Bảo vệ tính toàn vẹn, truy cập, metadata, thời điểm, bản gốc và lịch sử thao tác | Bằng chứng có thể đối chiếu, lịch sử chain of custody |
| **6. Rà soát định kỳ** | Kiểm tra vụ việc còn tồn tại, phạm vi còn cần không, dữ liệu mới liên quan có xuất hiện không | Ngày rà soát, quyết định cập nhật, người chịu trách nhiệm |
| **7. Phê duyệt giải phóng** | Chỉ bộ phận/đầu mối có thẩm quyền kết thúc hoặc thu hẹp hold | Quyết định release rõ phạm vi và thời điểm |
| **8. Tính lại hạn lưu** | Sau release, kiểm tra các mục đích và nghĩa vụ khác; đưa dữ liệu hết hạn vào disposition | Job xóa hoạt động trở lại, có xác nhận kết quả |

**Phạm vi hold phải được định nghĩa theo dữ liệu thực tế.** Một tranh chấp về giao hàng tháng 5 có thể cần chứng từ và trao đổi liên quan, nhưng không mặc nhiên cần toàn bộ vị trí của mọi khách hàng trong một năm.

### 7.2. Chain of custody và bằng chứng

Trong ngữ cảnh pháp lý hoặc điều tra, cần duy trì chuỗi người/đơn vị đã tiếp nhận, quản lý, sao chép hoặc chuyển giao chứng cứ (**chain of custody**) theo yêu cầu áp dụng.

Một bản ghi theo dõi có thể gồm: ID vụ việc, ID hoặc vị trí chứng cứ, thời điểm thu thập, nguồn, người thu thập, cách thu thập, hash nội dung, phiên bản, thao tác truy cập/chuyển giao và người nhận. Hãy áp dụng giới hạn truy cập và lưu giữ cho chính metadata này, vì nó cũng có thể liên hệ đến con người.

Khả năng kiểm toán được không đồng nghĩa với việc công bố toàn bộ chứng cứ cho mọi nhóm. Có thể cần kiểm soát hai người duyệt khi xuất dữ liệu, công cụ che bớt trường không liên quan, giám sát người đọc và cơ chế cấp quyền tạm thời.

### 7.3. Tránh các “hold vĩnh viễn” ngoài kiểm soát

Một thiết kế thiếu an toàn là:

```java
// Phản ví dụ: không có phạm vi, chủ sở hữu hoặc cơ chế hết hiệu lực.
customer.setLegalHold(true);
repository.save(customer);
```

Cờ boolean không diễn đạt được **vụ việc nào, ai phê duyệt, giữ trường nào, bắt đầu từ khi nào, khi nào rà soát, ai được release**. Khi cần hold có kiểm soát, nên quản lý hồ sơ hold riêng, liên kết với dữ liệu theo phạm vi và lưu lịch sử phê duyệt. Thời gian rà soát không được biến thành cơ chế tự động giải phóng hold nếu pháp lý chưa quyết định; ngược lại, không được bỏ quên hold khi vụ việc đã kết thúc.

## 8. Mô hình dữ liệu ví dụ cho retention và legal hold

Ví dụ dưới đây mô tả một hệ thống lưu chứng từ giao dịch. Đoạn SQL là **mô hình học tập**, chưa phải schema hoàn chỉnh cho sản xuất: cần bổ sung quyền cơ sở dữ liệu, ràng buộc, indexes, quan hệ với dữ liệu nghiệp vụ, ngữ nghĩa hold trên nhiều hệ thống và quy trình đồng bộ.

### 8.1. Metadata quản trị vòng đời

```sql
-- PostgreSQL: metadata tối thiểu cho một bản ghi cần quản lý vòng đời.
CREATE TABLE record_lifecycle (
    record_id UUID PRIMARY KEY,
    record_type TEXT NOT NULL,
    purpose_code TEXT NOT NULL,
    policy_version TEXT NOT NULL,
    retention_start_at TIMESTAMPTZ NOT NULL,
    retain_until TIMESTAMPTZ NOT NULL,
    lifecycle_state TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Hồ sơ hold riêng biệt; legal team quyết định scope và release.
CREATE TABLE legal_hold (
    hold_id UUID PRIMARY KEY,
    matter_id TEXT NOT NULL,
    scope_description TEXT NOT NULL,
    approved_by TEXT NOT NULL,
    started_at TIMESTAMPTZ NOT NULL,
    review_due_at TIMESTAMPTZ,
    released_at TIMESTAMPTZ
);

-- Ví dụ liên kết phạm vi hold tới bản ghi cụ thể.
CREATE TABLE legal_hold_record (
    hold_id UUID NOT NULL REFERENCES legal_hold(hold_id),
    record_id UUID NOT NULL REFERENCES record_lifecycle(record_id),
    PRIMARY KEY (hold_id, record_id)
);
```

Trong thực tế, `matter_id`, `approved_by` và phạm vi vụ việc có thể là dữ liệu nhạy cảm. Chỉ người có nhiệm vụ mới được truy cập. Trường `review_due_at` dùng để nhắc **đánh giá lại**, không tự giải phóng. Hệ thống có thể cần hold theo người quản lý hồ sơ, date range, hệ thống nguồn hoặc query động; bảng liên kết từng `record_id` không diễn đạt đủ mọi trường hợp.

Các trạng thái gợi ý cho `lifecycle_state`: `ACTIVE`, `ARCHIVED`, `PENDING_DISPOSITION`, `DISPOSITION_COMPLETED`. Không suy ra trạng thái chỉ bằng việc kiểm tra bản ghi còn trong database chính, vì dữ liệu có thể tồn tại tại archive hoặc đối tác.

### 8.2. Câu truy vấn tìm ứng viên hết hạn

```sql
-- Đây là câu truy vấn sàng lọc để đánh giá; KHÔNG phải lệnh xóa.
SELECT r.record_id, r.record_type, r.policy_version
FROM record_lifecycle AS r
WHERE r.retain_until <= NOW()
  AND r.lifecycle_state IN ('ACTIVE', 'ARCHIVED')
  AND NOT EXISTS (
      SELECT 1
      FROM legal_hold_record AS hr
      JOIN legal_hold AS h ON h.hold_id = hr.hold_id
      WHERE hr.record_id = r.record_id
        AND h.released_at IS NULL
  );
```

**Chỉ riêng điều kiện `NOT EXISTS` chưa đủ để ra quyết định xóa.** Câu truy vấn này không đại diện cho hold theo tiêu chí rộng, nghĩa vụ lưu giữ khác, quyền của bên thứ ba hoặc trường hợp thay đổi trạng thái ngay trong lúc job chạy.

Trước khi xử lý, hệ thống phải **đánh giá lại trong luồng giao dịch có kiểm soát**, bảo đảm việc đặt hold mới và việc disposition được đồng bộ để tránh race condition. Sau đó cần phối hợp xóa ở các kho khác, lưu trạng thái hoàn thành và retry an toàn. Không nên biến “ứng viên đủ hạn” thành “đã xóa” chỉ vì truy vấn trả về dữ liệu.

### 8.3. Cách ra quyết định trong Java

Đoạn Java 17 dưới đây chỉ biểu diễn **quy tắc quyết định**; những giá trị đầu vào phải đến từ chính sách và dữ liệu hiện hành đã được xác minh:

```java
import java.time.Instant;

enum DispositionDecision {
    KEEP_UNTIL_DUE,
    BLOCKED_BY_LEGAL_HOLD,
    BLOCKED_BY_OTHER_OBLIGATION,
    REQUIRE_REVIEW,
    ELIGIBLE_FOR_DISPOSITION
}

record LifecycleContext(
    Instant now,
    Instant retainUntil,
    boolean activeLegalHold,
    boolean otherRetentionObligation,
    boolean dataMapVerified
) {}

final class RetentionEvaluator {

    DispositionDecision evaluate(LifecycleContext context) {
        if (!context.dataMapVerified()) {
            return DispositionDecision.REQUIRE_REVIEW;
        }
        if (context.activeLegalHold()) {
            return DispositionDecision.BLOCKED_BY_LEGAL_HOLD;
        }
        if (context.otherRetentionObligation()) {
            return DispositionDecision.BLOCKED_BY_OTHER_OBLIGATION;
        }
        if (context.now().isBefore(context.retainUntil())) {
            return DispositionDecision.KEEP_UNTIL_DUE;
        }
        return DispositionDecision.ELIGIBLE_FOR_DISPOSITION;
    }
}
```

`ELIGIBLE_FOR_DISPOSITION` chỉ cho phép bắt đầu **quy trình xử lý cuối vòng đời**, không phải lệnh xóa tức thì. Khi triển khai thật cần:

- Xác định và khóa/đồng bộ phạm vi hold với người thực hiện job xóa.
- Tính `retainUntil` từ đúng sự kiện mốc, phiên bản chính sách và các nghĩa vụ đang áp dụng.
- Đánh giá mục đích trên **từng nhóm trường**; có thể cần giữ chứng từ nhưng xóa dữ liệu hành vi.
- Xử lý xóa/ẩn danh hóa có kiểm chứng tại DB, object store, cache, chỉ mục tìm kiếm, queue, archive và đối tác tương ứng.
- Lưu tiến độ, lỗi và retry bằng mã xử lý tối thiểu; tránh nhét email, tài liệu chứng cứ hoặc nội dung cá nhân vào log tác vụ.

## 9. Vòng đời sao lưu và khôi phục: điểm khó của việc xóa

Một chính sách chỉ thực hiện `DELETE FROM ...` trên database chính chưa đủ. Dữ liệu có thể còn ở:

- Bản sao backup định kỳ, bản sao phục hồi tại trung tâm dự phòng.
- Snapshot máy ảo, volume, database replica, file xuất cho hỗ trợ.
- Hàng đợi, dead-letter queue, cache và các hệ thống tìm kiếm.
- Kho phân tích, dữ liệu đào tạo mô hình hoặc báo cáo có thể liên kết tới người.
- Dịch vụ bên ngoài, nhà thầu phụ và bản sao trên môi trường kiểm thử.

### 9.1. Backup không dễ xóa từng bản ghi

Tùy công nghệ, sửa từng tệp trong backup có thể phá vỡ tính toàn vẹn và khả năng khôi phục. Một thiết kế phù hợp có thể gồm:

1. **Giảm dữ liệu được sao lưu:** tách dữ liệu có vòng đời ngắn khỏi hồ sơ phải giữ lâu khi kiến trúc cho phép.
2. **Đặt thời hạn và chính sách luân chuyển backup** dựa trên nhu cầu phục hồi, nghĩa vụ và mức rủi ro.
3. **Giới hạn mục đích và quyền truy cập backup:** không dùng bản backup làm kho báo cáo hoặc dữ liệu thử nghiệm tùy tiện.
4. **Theo dõi yêu cầu xóa chưa thể áp dụng ở bản sao bất biến**, cùng chính sách hết hạn backup và cơ chế bảo vệ trong thời gian còn lưu.
5. **Thiết kế quy trình restore:** sau khi phục hồi, áp dụng lại các yêu cầu xóa/chặn xử lý và hạn lưu mới nhất trước khi đưa dữ liệu trở lại hệ thống hoạt động.
6. **Kiểm thử:** thử phục hồi có kiểm soát để xác nhận danh sách xóa không bị bỏ qua và bằng chứng chính sách còn truy xuất được.

Không nên hứa “đã xóa khỏi mọi bản backup ngay lập tức” khi kiến trúc không hỗ trợ. Việc đáp ứng yêu cầu cụ thể cần xem xét quy định áp dụng và khả năng kỹ thuật, đồng thời giải thích trung thực về phạm vi thực hiện.

### 9.2. Xóa bằng khóa mã hóa (cryptographic erasure)

Trong một số kiến trúc, dữ liệu được mã hóa bằng khóa riêng theo nhóm hồ sơ hoặc mục đích; hủy khóa có thể làm dữ liệu khó hoặc không thể giải mã. Tuy nhiên, **không thể mặc định việc hủy một khóa là đã xóa hoàn toàn dữ liệu**: cần xem xét bản sao bản rõ, backup khóa, cache, khóa chia sẻ, khả năng khôi phục và bằng chứng bảo đảm dữ liệu không còn giải mã được. Kỹ thuật này phải được đánh giá và kiểm thử theo đặc tính hệ thống.

Với chứng cứ đang có legal hold, không được hủy khóa khiến hồ sơ cần bảo toàn trở nên không thể truy xuất khi chưa có quyết định phù hợp. Ngược lại, giữ mãi khóa để bảo toàn một ít dữ liệu có thể khiến cả kho liên quan khó xóa; kiến trúc khóa theo phạm vi giúp giới hạn xung đột này.

## 10. Quyền của chủ thể dữ liệu khi còn nghĩa vụ lưu giữ

Tùy luật, loại dữ liệu, cơ sở xử lý và trường hợp áp dụng, chủ thể có thể có quyền được thông tin, truy cập, sửa, xóa, phản đối, hạn chế xử lý hoặc rút đồng ý. Một số quyền có **điều kiện hoặc ngoại lệ hợp lệ**, ví dụ có thể liên quan đến nghĩa vụ lưu giữ hoặc bảo vệ yêu cầu pháp lý. Không nên coi một legal hold nội bộ là lý do tự động từ chối mọi quyền.

### 10.1. Cách xử lý yêu cầu xóa

Ví dụ một khách hàng yêu cầu xóa tài khoản sau khi mua hàng. Quy trình nên:

1. **Tiếp nhận yêu cầu và xác minh phù hợp**, tránh thu thêm giấy tờ định danh không cần thiết.
2. **Tra cứu bản đồ dữ liệu** để biết thông tin nằm ở DB, archive, log, backup, đối tác và mục đích nào.
3. **Phân loại theo mục đích:** dữ liệu đăng nhập/tiếp thị, địa chỉ giao hàng, hồ sơ hỗ trợ, chứng từ kế toán, chứng cứ hold.
4. **Đánh giá nghĩa vụ áp dụng và phạm vi ngoại lệ** cùng bộ phận có trách nhiệm; tránh dùng một nhãn `legal` quá chung để giữ nguyên mọi trường.
5. **Xóa hoặc ngừng xử lý các dữ liệu đủ điều kiện**, đồng bộ với kho và đối tác cần thiết; dữ liệu phải giữ thì hạn chế quyền truy cập và mục đích.
6. **Phản hồi rõ trạng thái thực tế**, lý do hợp lệ của phần chưa thể xóa, giới hạn sử dụng và cách xử lý tiếp theo theo yêu cầu áp dụng.
7. **Rà soát lại sau khi hold hoặc nghĩa vụ kết thúc**; đừng để hồ sơ nằm mãi trong vùng ngoại lệ.

**Rút đồng ý tiếp thị** không nhất thiết xóa toàn bộ chứng từ giao dịch đang cần giữ theo căn cứ độc lập. Nhưng nó thường đòi hỏi ngừng hoạt động xử lý dựa vào đồng ý đã được rút và điều chỉnh các luồng liên quan. Không nên viện dẫn nghĩa vụ lưu hóa đơn để tiếp tục gửi quảng cáo.

### 10.2. Mẫu phản hồi theo trạng thái

| Trạng thái thực tế | Cách phản hồi nên phản ánh |
| --- | --- |
| Đã tiếp nhận, đang xác minh và đánh giá | Xác nhận đã nhận, thông tin theo dõi và quy trình tiếp theo |
| Đã xóa khỏi các kho thuộc phạm vi | Nêu rõ dữ liệu/mục đích đã xử lý và những giới hạn có liên quan |
| Một phần còn phải lưu theo nghĩa vụ hợp lệ | Giải thích phạm vi giữ, mục đích còn được phép, giới hạn truy cập và cách xem xét tiếp |
| Tập hồ sơ đang thuộc hold hợp lệ | Thông tin về việc xử lý yêu cầu trong phạm vi pháp luật và quy định cho phép; không tiết lộ nội dung vụ việc không được phép |
| Yêu cầu bị từ chối toàn bộ hoặc một phần | Trình bày lý do phù hợp, phạm vi quyết định và phương thức tiếp tục thực hiện quyền theo quy định áp dụng |

Câu trả lời **“đã xóa xong”** phải dựa trên kết quả kiểm chứng, không phải việc job vừa được đẩy vào queue. Hệ thống theo dõi yêu cầu quyền cũng phải có chính sách lưu giữ và giới hạn dữ liệu.

## 11. Ví dụ vận hành: một đơn hàng có tranh chấp

**Bối cảnh giả định:**

Ngày 10/01, khách hàng đặt hàng và cung cấp địa chỉ giao. Đơn hàng hoàn tất ngày 15/01. Công ty có các nhóm dữ liệu: địa chỉ giao, chứng từ thanh toán, lịch sử chat hỗ trợ, log bảo mật, sự kiện phân tích. Một khiếu nại cụ thể được ghi nhận ngày 20/02 và bộ phận pháp lý xác định cần bảo toàn một nhóm chứng từ và trao đổi liên quan.

Bảng này minh họa quyết định, **không ấn định luật hoặc thời hạn pháp lý**:

| Tập dữ liệu | Mục đích ban đầu | Ảnh hưởng của tranh chấp | Quyết định phù hợp cần xem xét |
| --- | --- | --- | --- |
| Chứng từ giao dịch | Đối soát và lưu theo nghĩa vụ | Có thể liên quan trực tiếp | Bảo toàn đúng chứng từ, hạn chế quyền truy cập, xác minh nghĩa vụ lưu |
| Trao đổi hỗ trợ của đơn hàng | Xử lý khiếu nại | Có thể là chứng cứ | Đánh giá hold theo khoảng thời gian và hồ sơ liên quan |
| Địa chỉ giao hàng | Thực hiện đơn và giải quyết sự cố | Chỉ một phần có thể cần | Xác định dữ liệu nào là chứng cứ; không giữ toàn bộ lịch sử địa chỉ khác |
| Lịch sử tìm kiếm sản phẩm | Cá nhân hóa/đo trải nghiệm | Có thể không liên quan | Tiếp tục chính sách lưu giữ thông thường nếu không có căn cứ riêng |
| Log truy cập ngẫu nhiên | Vận hành/bảo mật | Chỉ giữ khi cụ thể được xác định liên quan | Không dừng xóa tất cả log toàn hệ thống |
| Số liệu tổng hợp không nhận diện | Đo xu hướng bán hàng | Thường không cần hold theo cá nhân | Giữ/tiêu hủy theo mục đích và đánh giá khả năng tái nhận diện |

Khi pháp lý quyết định tranh chấp đã kết thúc và giải phóng hold, đội dữ liệu phải tính lại hạn lưu: chứng từ còn nghĩa vụ độc lập thì tiếp tục giữ phần bắt buộc; thông tin đã quá hạn và không còn căn cứ lưu thì tiến hành disposition.

### 11.1. Nếu có yêu cầu xóa trong thời gian hold?

Quy trình phải tránh cả hai cực đoan:

- Xóa toàn bộ hồ sơ ngay mà không rà soát nghĩa vụ bảo toàn.
- Từ chối chung chung và giữ vĩnh viễn mọi dữ liệu khách hàng.

Thay vào đó, đánh giá **theo từng nhóm dữ liệu và từng căn cứ**, giới hạn quyền sử dụng dữ liệu còn phải giữ, phản hồi trong phạm vi cho phép, và theo dõi thời điểm được xem xét lại.

## 12. Trách nhiệm của các nhóm liên quan

| Vai trò | Trách nhiệm trọng tâm |
| --- | --- |
| **Chủ sản phẩm/nghiệp vụ** | Định nghĩa mục đích, xác nhận thời điểm hoạt động kết thúc và nhu cầu lưu hồ sơ |
| **Pháp lý/tuân thủ** | Xác minh nghĩa vụ lưu giữ, phạm vi legal hold, quyết định release và yêu cầu bảo toàn chứng cứ |
| **Privacy/DPO hoặc đầu mối tương ứng** | Đánh giá tương xứng, tác động tới chủ thể, thông báo, quyền và ngoại lệ |
| **Kỹ thuật và dữ liệu** | Kiểm kê dòng dữ liệu; xây metadata hạn lưu, archive, job xóa, đồng bộ hold, kiểm thử và theo dõi |
| **Bảo mật** | Quản lý quyền, mã hóa, khóa, giám sát, kiểm soát xuất dữ liệu, hỗ trợ ứng phó sự cố |
| **Quản trị nhà cung cấp** | Đánh giá khả năng lưu/xóa, tính toàn vẹn, chuyển dữ liệu, thỏa thuận và trách nhiệm bên ngoài |
| **Kiểm toán nội bộ khi phù hợp** | Kiểm tra bằng chứng chính sách và việc thực thi, báo cáo sai lệch cho người sở hữu |

Một quyết định lưu giữ có thể liên quan nhiều nhóm, nhưng mỗi loại dữ liệu vẫn cần **một người hoặc bộ phận chịu trách nhiệm điều phối rõ ràng**. “Đội IT sẽ tự quyết” là không đủ đối với nghĩa vụ pháp lý; “đã có văn bản chính sách” cũng không đủ nếu không có cơ chế kỹ thuật thực thi.

## 13. Kiểm toán, đo lường và xử lý ngoại lệ

Để chứng minh hệ thống thực hiện đúng thời hạn và giới hạn sử dụng, cần ghi nhận **bằng chứng tối thiểu** từ cấu hình và kết quả vận hành:

- Phiên bản lịch lưu giữ và ngày phê duyệt, chủ sở hữu từng tập dữ liệu.
- Tỷ lệ bản ghi có metadata thời hạn hợp lệ, loại bản ghi thiếu ngày trigger.
- Số hồ sơ đến hạn, số hồ sơ xử lý thành công, thất bại, đang thử lại và bị chặn hợp lệ.
- Danh sách hold và trạng thái rà soát theo quyền phù hợp, không xuất chứng cứ ra báo cáo tổng hợp không cần thiết.
- Số yêu cầu xóa/sửa/truy cập hoàn thành, tồn đọng và ngoại lệ theo thời hạn áp dụng.
- Kết quả kiểm thử restore, so khớp trạng thái dữ liệu đã xóa và vòng đời backup.
- Kết quả rà soát quyền truy cập archive, truy xuất hàng loạt, truy cập khẩn cấp và đối tác.

**Không tạo một bảng audit chứa lại toàn bộ email, hồ sơ và tài liệu gốc.** Bằng chứng giải trình có thể dùng mã hồ sơ, mã yêu cầu, trạng thái, thời điểm, chính sách và người xử lý; chính các mã này có thể là dữ liệu cá nhân nếu còn liên kết được, nên vẫn phải có quyền và hạn lưu.

### 13.1. Xử lý sự cố và sai lệch

Ví dụ job xóa ngừng hoạt động một tháng, hoặc quản trị vô tình xuất toàn bộ archive. Cần xác định dữ liệu nào bị ảnh hưởng, thời gian và phạm vi, khôi phục kiểm soát, xử lý khối tồn đọng theo kế hoạch an toàn, đánh giá ảnh hưởng tới chủ thể và nghĩa vụ thông báo theo quy định áp dụng. Không che giấu bằng cách sửa trạng thái `DISPOSITION_COMPLETED` khi chưa thực hiện thực tế.

Khi một hold bị áp dụng sai phạm vi, cần chuyển cho đầu mối có thẩm quyền xem xét và thu hẹp, sau đó khôi phục lịch xử lý thông thường cho dữ liệu không còn thuộc phạm vi.

## 14. Privacy by Design và PIA/DPIA trong lưu trữ dài hạn

Bảo vệ quyền riêng tư nên được thiết kế ngay từ lúc tạo kiểu hồ sơ, chứ không đến lúc database đầy mới hỏi nên xóa gì.

Một đánh giá tác động quyền riêng tư (**PIA/DPIA**) đối với giải pháp archive/hold nên xem xét:

1. **Mục đích, căn cứ và phạm vi:** tại sao cần giữ, giữ những trường nào, ai bị ảnh hưởng, loại dữ liệu có nhạy cảm không.
2. **Bản đồ luồng dữ liệu:** nguồn, archive, bản sao, nhà cung cấp, quốc gia/khu vực chuyển dữ liệu khi có liên quan, các bên được truy cập.
3. **Tính cần thiết và tương xứng:** liệu lưu chỉ phần chứng từ tối thiểu hoặc bản tổng hợp có đáp ứng mục đích không.
4. **Rủi ro với con người:** truy cập quá rộng, theo dõi lâu dài, liên kết dữ liệu, phục hồi dữ liệu đã xóa, lộ chứng cứ riêng tư, tác động tới người dễ bị tổn thương.
5. **Biện pháp:** phân quyền, mã hóa, quản lý hold có phạm vi, chính sách lưu giữ, quy trình quyền chủ thể, xóa và kiểm tra khôi phục.
6. **Rủi ro còn lại:** người chịu trách nhiệm, kiểm chứng, điều kiện triển khai và thời điểm rà soát khi luật, mục đích hoặc công nghệ thay đổi.

Tùy khung pháp lý, một số hoạt động xử lý có thể yêu cầu đánh giá tác động với thủ tục, hình thức hoặc thời hạn cụ thể. Không tự gán kết luận pháp lý cho một hệ thống chỉ dựa trên việc nó có archive hoặc dùng WORM.

## 15. Các sai lầm thường gặp

| Sai lầm | Vì sao nguy hiểm? | Cách sửa |
| --- | --- | --- |
| “Giữ hết vì ổ cứng rẻ” | Tăng dữ liệu có thể lộ, suy luận, dùng lại và làm khó việc xóa | Xác định mục đích, phân loại trường và hạn lưu từ đầu |
| “Có luật bắt giữ hóa đơn nên giữ toàn bộ hành vi người dùng cùng thời hạn” | Kéo dài xử lý ngoài phạm vi nghĩa vụ | Chỉ giữ nhóm trường và hồ sơ thực sự cần cho nghĩa vụ |
| “Backup = archive; bản sao lưu là bằng chứng đã tuân thủ” | Backup không cung cấp đầy đủ kiểm soát tra cứu, xóa, mục đích | Thiết kế archive riêng khi cần, có hạn lưu và phân quyền |
| “Legal hold nghĩa là bật `true` cho mọi record” | Không có phạm vi, phê duyệt hay kết thúc | Quản lý hold theo vụ việc, tập hồ sơ, chủ sở hữu và release |
| “Rà soát hold đến hạn thì tự giải phóng” | Có thể làm mất chứng cứ khi nghĩa vụ vẫn tồn tại | Ngày rà soát chỉ kích hoạt đánh giá, release cần quyết định có thẩm quyền |
| “Mã hóa tức là được giữ mãi” | Mã hóa không thay thế mục đích, quyền và thời hạn | Dùng mã hóa cùng retention và kiểm soát sử dụng |
| “Đã xóa trong database là đã xóa tất cả” | Dữ liệu có thể còn trong queue, cache, archive, analytics, backup và đối tác | Bản đồ dữ liệu, workflow xóa và kiểm chứng từng nơi |
| “Vừa nhận yêu cầu xóa là trả thành công” | Kết quả công bố không phản ánh thực tế | Theo dõi trạng thái tiếp nhận, thực hiện và xác minh |
| “WORM an toàn nên khóa dữ liệu vô thời hạn” | Cản trở xóa khi hết mục đích hoặc nghĩa vụ | Thiết kế phạm vi và thời gian bất biến theo căn cứ thực tế |
| “Chỉ hỏi legal khi bắt đầu tranh chấp” | Thiếu chính sách lưu, phân vùng dữ liệu và công cụ bảo toàn | Thiết kế retention và luồng hold sẵn, rà soát khi thay đổi nghiệp vụ |

## 16. Checklist trước khi đưa cơ chế lưu trữ vào vận hành

- [ ] Mỗi loại dữ liệu và nhóm trường có mục đích, căn cứ xử lý, chủ sở hữu và nơi lưu rõ ràng.
- [ ] Lịch lưu giữ có mốc bắt đầu tính hạn, thời hạn hoặc quy tắc xác định và phiên bản được phê duyệt.
- [ ] Đã xác minh nghĩa vụ lưu giữ áp dụng với nhóm hồ sơ cụ thể, không suy rộng sang dữ liệu không liên quan.
- [ ] Archive, backup và các bản sao phục vụ kiểm thử được phân biệt, có mục đích và vòng đời riêng.
- [ ] Kho dài hạn có phân quyền, mã hóa phù hợp, bảo vệ khóa, giới hạn xuất dữ liệu và audit log tối thiểu.
- [ ] Chỉ mục tìm kiếm và metadata không vô tình tiết lộ dữ liệu hoặc mở quyền tra cứu rộng.
- [ ] Legal hold có sự kiện/vụ việc, phạm vi, người phê duyệt, ngày bắt đầu, chu kỳ rà soát và quy trình release.
- [ ] Job xóa kiểm tra các nghĩa vụ/hold hiện hành và được đồng bộ với đường cập nhật hold để tránh race condition.
- [ ] Có cơ chế xử lý DB, archive, cache, log, queue, analytics, chỉ mục, bản sao và đối tác trong phạm vi thích hợp.
- [ ] Có chính sách vòng đời backup và kiểm thử khôi phục không hồi sinh dữ liệu đã đủ điều kiện xóa.
- [ ] Yêu cầu truy cập, sửa, xóa, phản đối hoặc rút đồng ý được phân loại theo từng mục đích và ngoại lệ hợp lệ.
- [ ] Kết quả xóa chỉ được ghi nhận hoàn thành sau khi có bằng chứng thực thi phù hợp.
- [ ] Có kiểm tra định kỳ các hold đã lâu, bản ghi quá hạn, sai lệch trong archive và quyền truy cập.
- [ ] Đã xem xét PIA/DPIA và nghĩa vụ khác khi xử lý rủi ro cao hoặc thay đổi mục đích, đối tác, công nghệ lưu trữ.

## 17. Bài tập vận dụng

### Bài tập 1 — Chọn dữ liệu nào được giữ

**Tình huống:** Ứng dụng bán vé lưu email, tên, mã vé, GPS lúc đặt vé, lịch sử tìm kiếm sự kiện và chứng từ thanh toán. Sau khi sự kiện hoàn tất, đội kế toán cần chứng từ theo nghĩa vụ áp dụng; đội marketing đề nghị giữ tất cả dữ liệu để cá nhân hóa trong năm năm.

**Yêu cầu:**

1. Xác định những dữ liệu có thể còn liên quan tới nghĩa vụ kế toán và những dữ liệu không tự động được giữ vì lý do đó.
2. Tìm cách giảm lượng dữ liệu phải lưu.
3. Phân biệt phần xử lý theo nghiệp vụ và phần tiếp thị; quyết định nào cần kiểm tra cơ sở xử lý và thông báo riêng?

**Gợi ý:** cần xác minh tập trường tối thiểu của chứng từ theo quy định cụ thể; không suy ra GPS và lịch sử tìm kiếm phải giữ theo cùng thời hạn. Có thể tổng hợp thống kê, tách dữ liệu tiếp thị, hạn chế quyền archive và thiết kế xóa những phần hết mục đích.

### Bài tập 2 — Legal hold ảnh hưởng đến job xóa

**Tình huống:** Hệ thống chuẩn bị xóa 10.000 bản ghi hỗ trợ đã hết hạn. Pháp lý ra quyết định hold cho chứng cứ của **một tranh chấp liên quan 20 giao dịch**.

**Yêu cầu:** mô tả cách chọn bản ghi phải chặn, bảo đảm hold được áp dụng trước khi job xóa xử lý, cách theo dõi kết quả và việc cần làm khi hold được release.

**Gợi ý:** nhận phạm vi được phê duyệt, ánh xạ chứng cứ ở mọi kho, đồng bộ cập nhật hold với disposition, chỉ chặn tập liên quan; các bản ghi còn lại vẫn xử lý theo chính sách. Sau release, kiểm tra còn nghĩa vụ khác không rồi mới cho tiếp tục disposition.

### Bài tập 3 — Khôi phục bản sao lưu cũ

**Tình huống:** Ứng dụng đã thực hiện yêu cầu xóa của một người, nhưng một tuần sau hệ thống phải khôi phục database từ backup được tạo **trước thời điểm xóa**.

**Yêu cầu:** giải thích vì sao việc phục hồi có thể làm sai cam kết, những dữ liệu/quyết định nào phải được bảo toàn ngoài bản backup và cách kiểm thử.

**Gợi ý:** cần lưu an toàn dấu vết yêu cầu xóa và phạm vi xử lý đủ để phát hiện dữ liệu phục hồi; khi restore, đưa dữ liệu về môi trường kiểm soát, áp dụng lại yêu cầu xóa và hạn lưu, kiểm tra các hệ thống phụ thuộc trước khi cho phép sử dụng bình thường. Dấu vết xóa cũng là dữ liệu có thể liên hệ cá nhân và phải có mục đích, quyền và hạn lưu riêng.

### Bài tập 4 — Quyết định khi quyền xóa và nghĩa vụ lưu giữ giao nhau

**Tình huống:** Một người dùng rút đồng ý bản tin và yêu cầu xóa tài khoản, trong khi một phần chứng từ đang thuộc yêu cầu lưu giữ theo nghĩa vụ pháp lý áp dụng.

**Yêu cầu:** phân loại dữ liệu thành có thể xóa, phải ngừng xử lý cho mục đích tiếp thị, và còn phải lưu trong phạm vi nghĩa vụ. Mô tả thông báo kết quả cho người dùng.

**Gợi ý:** dừng xử lý dựa trên đồng ý đã rút khi áp dụng, xóa dữ liệu hết mục đích và không còn căn cứ, hạn chế truy cập đối với chứng từ bắt buộc giữ, theo dõi ngày hết hạn và phản hồi có phân biệt rõ phần đã xử lý với phần chưa thể xóa hợp lệ.

## 18. Những điều cần ghi nhớ

1. **Lưu dài hạn chỉ phù hợp khi còn mục đích và căn cứ xử lý cụ thể.** Mỗi nhóm trường có thể có thời điểm kết thúc khác nhau.
2. **Archive, backup, legal retention và legal hold có vai trò khác nhau.** Đặc biệt, legal hold phải được xác định theo vụ việc/phạm vi, có phê duyệt và giải phóng được quản lý.
3. **Quyền riêng tư vẫn áp dụng trong kho lưu trữ:** giảm trường, giới hạn người đọc, kiểm soát chia sẻ, giữ tính toàn vẹn, quản lý khóa, xóa đúng kỳ và bảo đảm thực thi quyền khi áp dụng.
4. **Xóa là một quy trình liên hệ nhiều hệ thống**, gồm DB, cache, queue, log, đối tác và bản sao lưu; hoàn thành cần được kiểm chứng.
5. **Khi hết legal hold, phải tính lại hạn lưu và nghĩa vụ hiện hành.** Không giữ vô thời hạn theo thói quen, cũng không tự động xóa nếu còn nghĩa vụ độc lập.

> **Câu hỏi thiết kế quan trọng nhất:** “Nếu dữ liệu còn tồn tại sau khi chức năng chính kết thúc, ai có thể chứng minh *vì sao phải giữ*, *giữ chính xác phần nào*, *ai được dùng*, *bao giờ được xóa* và *làm sao biết việc xóa thực sự hoàn thành*?”
