# Cấp số tài khoản và xử lý yêu cầu số tài khoản lựa chọn

Số tài khoản là định danh ngân hàng dùng để nhận diện một tài khoản cụ thể trong các giao dịch, tra cứu, ghi sổ và đối soát. Khi mở tài khoản, ngân hàng có thể cấp số tự động theo quy tắc của từng sản phẩm hoặc cho khách hàng đề nghị một số tài khoản mong muốn nếu chính sách cho phép. Dù số được hệ thống cấp hay khách hàng lựa chọn, ngân hàng phải bảo đảm số đó thuộc đúng tài khoản, không trùng với tài khoản khác, không cấp cho người không đủ điều kiện và có thể truy vết trong suốt vòng đời.

Việc cấp số tài khoản không tự làm phát sinh tiền. Mở tài khoản chỉ tạo đối tượng tài khoản và liên kết với hồ sơ khách hàng, sản phẩm, hợp đồng hoặc điều khoản mở tài khoản. Số dư chỉ thay đổi khi có nghiệp vụ tài chính riêng như nộp tiền, thu phí, giải ngân hoặc bút toán điều chỉnh hợp lệ. Vì vậy, cần tách rõ thời điểm cấp số, thời điểm tài khoản được kích hoạt và thời điểm phát sinh bút toán đầu tiên.

## 1. Số tài khoản và các mã định danh liên quan

Một quan hệ ngân hàng có nhiều loại mã. Số tài khoản không thay thế mã khách hàng, mã hợp đồng, mã giao dịch hoặc số thẻ.

| Mã/định danh | Đối tượng được nhận diện | Ví dụ mục đích sử dụng |
|---|---|---|
| CIF/mã khách hàng | Cá nhân hoặc tổ chức có quan hệ với ngân hàng | Tra cứu hồ sơ, tổng hợp các tài khoản và hợp đồng của khách hàng. |
| Số tài khoản | Một tài khoản cụ thể | Nhận tiền, chuyển tiền, ghi nợ/ghi có, tra cứu số dư. |
| Mã tài khoản nội bộ | Bản ghi tài khoản trong hệ thống ngân hàng | Liên kết sổ cái, sản phẩm và các hệ thống nghiệp vụ; có thể khác số tài khoản khách hàng nhìn thấy. |
| Mã hợp đồng/khế ước | Cam kết cụ thể giữa khách hàng và ngân hàng | Quản lý kỳ hạn tiền gửi, nghĩa vụ vay, lãi suất, phí và điều kiện. |
| Số thẻ | Một phương tiện thanh toán/thẻ được phát hành | Nhận diện thẻ trong giao dịch thẻ; thẻ có thể liên kết với tài khoản hoặc hạn mức. |
| Mã giao dịch/mã tham chiếu | Một ý định hoặc giao dịch cụ thể | Tra cứu trạng thái lệnh, xử lý gửi lại, tra soát và đối soát. |

Một khách hàng có thể có nhiều số tài khoản; một tài khoản có thể có nhiều chủ tài khoản hoặc người được ủy quyền. Một số tài khoản thường gắn với một tài khoản trong phạm vi ngân hàng tại một thời điểm, theo quy tắc định danh của ngân hàng. Số tài khoản không chứng minh người đang nhập số đó là chủ sở hữu; khi thực hiện giao dịch vẫn phải xác minh quyền của người lập lệnh.

Không nên giả định mọi ngân hàng đều mã hóa cùng một loại thông tin trong số tài khoản. Có ngân hàng dùng cấu trúc có thể nhận biết đơn vị, sản phẩm hoặc nhóm tài khoản; có ngân hàng dùng dãy số tuần tự hoặc định danh không mang ý nghĩa nghiệp vụ trực tiếp. Cấu trúc cụ thể phải lấy từ chính sách số tài khoản của ngân hàng, không suy luận từ độ dài hoặc các chữ số nhìn thấy.

## 2. Quy tắc cấu trúc và tính hợp lệ của số tài khoản

Trước khi cấp hoặc chấp nhận số khách hàng lựa chọn, ngân hàng cần xác định quy tắc định dạng áp dụng cho đúng loại tài khoản. Các thuộc tính có thể gồm:

- Độ dài số và việc có cho phép chữ cái hay chỉ chữ số.
- Tiền tố hoặc dải số dành cho sản phẩm, chi nhánh, kênh hoặc loại tiền nếu ngân hàng có quy định.
- Quy tắc ký tự đầu/cuối, số 0 ở đầu và cách hiển thị trên chứng từ.
- Chữ số kiểm tra (check digit) nếu cấu trúc có sử dụng.
- Dải số đã cấp, dải số dành riêng, dải số bị khóa hoặc không được phép sử dụng.
- Quy tắc dành cho tài khoản đặc biệt, tài khoản kỹ thuật, tài khoản trung gian hoặc tài khoản nội bộ.

| Kiểm tra | Câu hỏi nghiệp vụ | Kết quả mong đợi |
|---|---|---|
| Định dạng | Số có đúng độ dài, tập ký tự và quy tắc tiền tố không? | Số sai định dạng bị từ chối trước khi giữ chỗ hoặc cấp. |
| Dải số | Số có thuộc dải được phép cho sản phẩm/kênh/loại tài khoản không? | Không cấp số thuộc dải dành riêng hoặc không tương thích sản phẩm. |
| Chữ số kiểm tra | Nếu có check digit, số có vượt qua phép kiểm tra không? | Số không hợp lệ bị từ chối; không tự sửa số khách hàng nhập mà không thông báo. |
| Trùng lặp | Số đã được cấp, đang giữ chỗ hoặc bị khóa chưa? | Chỉ một yêu cầu được quyền giữ/cấp số tại một thời điểm. |
| Trạng thái lịch sử | Số từng gắn với tài khoản đã đóng, bị thu hồi hoặc bị cấm tái sử dụng chưa? | Áp dụng chính sách tái sử dụng; mặc định cần giữ lịch sử và tránh cấp lại nếu không có quy định rõ. |
| Phù hợp sản phẩm | Số có được phép dùng cho sản phẩm và loại tiền khách hàng chọn không? | Không gắn số thuộc dải sản phẩm khác vào tài khoản. |

Số tài khoản cần được lưu và hiển thị nhất quán. Nếu số có số 0 ở đầu, không được tự loại bỏ số 0 khi lưu, xuất báo cáo hoặc truyền sang hệ thống thanh toán. Trường số tài khoản nên được xử lý như định danh dạng chuỗi, không như số học để tránh mất ký tự đầu hoặc biến đổi định dạng.

## 3. Hai cách cấp số: tự động và khách hàng lựa chọn

### 3.1. Cấp số tự động

Với cách cấp tự động, khách hàng hoàn tất điều kiện mở tài khoản và ngân hàng chọn số từ dải số được phép. Cách cấp có thể theo dãy tuần tự, theo vùng số hoặc theo bộ sinh định danh của ngân hàng. Nhân viên và khách hàng không cần chọn từng số.

Quy tắc cần xác định rõ:

- Dải số nào dành cho từng sản phẩm, loại tài khoản, chi nhánh hoặc kênh.
- Thời điểm số được lấy khỏi dải số khả dụng: khi tạo yêu cầu, khi phê duyệt hay khi tài khoản được tạo chính thức.
- Số đã cấp nhưng quy trình mở tài khoản thất bại được xử lý thế nào.
- Số đã cấp cho tài khoản đóng có được giữ vĩnh viễn, khóa một thời gian hay tái sử dụng theo chính sách.
- Khi nhiều yêu cầu mở tài khoản đồng thời, cách bảo đảm không cấp cùng một số cho hai tài khoản.

Nếu dãy số tuần tự có khoảng trống do yêu cầu bị hủy, khoảng trống đó không nhất thiết là lỗi. Số đã được cấp hoặc đã xuất hiện trong chứng từ có thể phải giữ lại để kiểm toán và tránh nhầm lẫn. Không tự động lấp số trống hoặc tái sử dụng số cũ nếu chính sách không cho phép.

### 3.2. Khách hàng lựa chọn số tài khoản

Một số sản phẩm cho phép khách hàng đề nghị số tài khoản dễ nhớ hoặc một số nằm trong danh sách được phép. Chính sách có thể giới hạn số lượng lựa chọn, độ dài, mẫu số, dải số, số lặp, số đẹp, mức phí hoặc phân khúc khách hàng.

Yêu cầu lựa chọn số cần phân biệt:

- **Đề nghị số:** khách hàng nhập hoặc chọn số mong muốn; ngân hàng mới kiểm tra điều kiện, chưa cam kết số đó đã thuộc về khách hàng.
- **Giữ chỗ số:** ngân hàng tạm dành số cho yêu cầu trong thời hạn xác định để khách hàng hoàn tất hồ sơ hoặc thanh toán phí nếu có.
- **Cấp số chính thức:** số được gắn với tài khoản đã được tạo theo đúng thẩm quyền và điều kiện.
- **Kích hoạt tài khoản:** tài khoản được phép sử dụng theo trạng thái và điều kiện sản phẩm. Số đã được cấp chưa chắc tài khoản đã hoạt động.

Thông điệp cho khách hàng phải phản ánh đúng trạng thái. Kết quả “số đang được giữ chỗ” không phải xác nhận tài khoản đã mở; kết quả “số khả dụng tại thời điểm kiểm tra” không bảo đảm số vẫn còn nếu chưa có bước giữ chỗ thành công.

## 4. Điều kiện tiếp nhận số tài khoản lựa chọn

Không phải khách hàng hoặc sản phẩm nào cũng được chọn số. Trước khi tiếp nhận, cần kiểm tra các lớp điều kiện sau:

| Lớp điều kiện | Nội dung cần kiểm tra | Ví dụ |
|---|---|---|
| Khách hàng | Hồ sơ đã được xác minh, khách hàng thuộc phân khúc được hưởng dịch vụ, không có hạn chế ngăn cản. | Chương trình số lựa chọn chỉ áp dụng cho khách hàng cá nhân đã hoàn tất định danh. |
| Sản phẩm | Sản phẩm có hỗ trợ số lựa chọn, đúng loại tài khoản và loại tiền. | Tài khoản thanh toán cá nhân có thể hỗ trợ; tài khoản kỹ thuật hoặc tài khoản vay không thuộc phạm vi. |
| Định dạng | Số đáp ứng độ dài, ký tự, mẫu số và dải được phép. | Không cho nhập chữ cái nếu chính sách chỉ nhận chữ số. |
| Tính sẵn có | Số chưa được cấp, chưa giữ chỗ cho yêu cầu khác và không nằm trong danh sách khóa. | Số đã có tài khoản hoạt động phải báo không khả dụng. |
| Điều kiện thương mại | Khách hàng thuộc nhóm được chọn miễn phí hay phải trả phí. | Số thuộc nhóm tiêu chuẩn miễn phí; số thuộc nhóm đặc biệt có phí theo biểu phí. |
| Điều kiện hoàn tất | Hồ sơ mở tài khoản, hợp đồng, chữ ký và phê duyệt đã đạt. | Chỉ cấp số chính thức khi tài khoản được tạo thành công theo quy trình. |

Số tài khoản có thể bị từ chối vì trùng, thuộc dải dành riêng, chứa mẫu không được phép, có nguy cơ gây nhầm lẫn, nằm trong danh sách cấm hoặc không phù hợp với sản phẩm. Ngân hàng nên cung cấp lý do ở mức đủ để khách hàng chọn số khác nhưng không tiết lộ thông tin chủ tài khoản hiện hữu. Ví dụ, trả lời “số này hiện không khả dụng” thay vì tiết lộ tên hoặc loại tài khoản đang sử dụng số đó.

## 5. Quy trình xử lý yêu cầu số lựa chọn

Một quy trình nghiệp vụ điển hình gồm các bước:

1. **Tiếp nhận yêu cầu:** ghi nhận CIF, sản phẩm dự kiến, số khách hàng đề nghị, kênh, thời điểm và mã yêu cầu duy nhất.
2. **Kiểm tra khách hàng/sản phẩm:** xác định khách hàng có quyền đăng ký sản phẩm và có được sử dụng dịch vụ số lựa chọn không.
3. **Kiểm tra định dạng và dải số:** xác nhận số đúng quy tắc của loại tài khoản.
4. **Kiểm tra khả dụng:** kiểm tra số đã cấp, đang giữ chỗ, bị khóa hoặc đã nằm trong lịch sử không được tái sử dụng.
5. **Báo phí và điều kiện:** thông báo phí, thời hạn giữ chỗ, điều kiện hoàn phí và các bước cần hoàn tất.
6. **Giữ chỗ:** nếu chính sách cho phép, tạo giữ chỗ có thời hạn và trả mã tham chiếu. Việc giữ chỗ phải bảo đảm không có yêu cầu khác cùng nhận số.
7. **Hoàn tất mở tài khoản:** xác minh hồ sơ, ký điều khoản, phê duyệt và thu phí nếu có theo đúng thời điểm phát sinh.
8. **Cấp số và liên kết:** tạo tài khoản, gắn số lựa chọn với tài khoản và CIF, sản phẩm, hợp đồng/điều khoản liên quan.
9. **Kích hoạt và thông báo:** chỉ thông báo tài khoản hoạt động khi trạng thái đã đạt; cung cấp xác nhận và thông tin sử dụng.
10. **Giải phóng giữ chỗ nếu không hoàn tất:** hết hạn hoặc hủy yêu cầu thì giải phóng theo quy tắc, ghi nhận lý do và xử lý phí theo điều khoản.

```mermaid
flowchart TD
    A[Khách hàng đề nghị số] --> B[Kiểm tra khách hàng và sản phẩm]
    B --> C{Đủ điều kiện chọn số?}
    C -->|Không| D[Thông báo không đủ điều kiện]
    C -->|Có| E[Kiểm tra định dạng và dải số]
    E --> F{Số hợp lệ?}
    F -->|Không| G[Yêu cầu chọn số khác]
    F -->|Có| H[Kiểm tra khả dụng]
    H --> I{Số còn khả dụng?}
    I -->|Không| G
    I -->|Có| J[Thông báo phí và điều kiện]
    J --> K[Giữ chỗ số có thời hạn]
    K --> L[Hoàn tất hồ sơ, hợp đồng và phê duyệt]
    L --> M{Mở tài khoản thành công?}
    M -->|Không| N[Hủy yêu cầu, giải phóng số theo quy tắc]
    M -->|Có| O[Cấp số và liên kết tài khoản]
    O --> P[Kích hoạt và thông báo]
```

Nếu khách hàng đề nghị nhiều số theo thứ tự ưu tiên, ngân hàng cần quy định số lượng tối đa, thời gian giữ từng số và cách chuyển sang lựa chọn tiếp theo. Không giữ đồng thời quá nhiều số nếu chính sách không cho phép vì sẽ làm giảm số lượng số khả dụng cho khách hàng khác.

## 6. Giữ chỗ, hết hạn và giải phóng số

Giữ chỗ là trạng thái nghiệp vụ quan trọng để tránh hai khách hàng cùng được hứa cấp một số. Một bản ghi giữ chỗ cần có số được giữ, mã yêu cầu, khách hàng, sản phẩm dự kiến, thời điểm bắt đầu, thời điểm hết hạn, trạng thái và căn cứ giữ.

| Trạng thái giữ chỗ | Ý nghĩa | Cách xử lý |
|---|---|---|
| Khả dụng | Số chưa được cấp hoặc giữ và được phép đề nghị. | Có thể tiếp nhận yêu cầu mới. |
| Đang kiểm tra | Đang xác minh điều kiện nhưng chưa khóa số. | Không thông báo đã giữ; kiểm tra lại trước khi xác nhận. |
| Đã giữ chỗ | Số được dành riêng cho một yêu cầu trong thời hạn. | Yêu cầu khác không được giữ cùng số. |
| Đã cấp | Số đã gắn với tài khoản được tạo. | Không tiếp tục xuất hiện trong danh sách số khả dụng. |
| Hết hạn | Thời gian giữ chỗ kết thúc mà chưa hoàn tất. | Giải phóng số theo quy tắc, trừ khi đang có trạng thái xử lý cần đối soát. |
| Đã hủy | Khách hàng hoặc ngân hàng hủy yêu cầu hợp lệ. | Ghi lý do và giải phóng số khi không còn giao dịch đang xử lý. |
| Bị khóa | Số bị loại khỏi danh sách cấp do rủi ro, lỗi hoặc yêu cầu có thẩm quyền. | Không cho phép giữ hoặc cấp cho yêu cầu mới. |

Khi giữ chỗ hết hạn, cần kiểm tra trạng thái mở tài khoản trước khi giải phóng. Nếu tài khoản đã được tạo nhưng phản hồi bị chậm, không được giải phóng số rồi cấp cho người khác. Nếu chưa tạo tài khoản và không còn yêu cầu hợp lệ, giải phóng số để có thể được chọn lại theo chính sách. Thời điểm hết hạn và thời gian gia hạn (nếu có) phải rõ ràng.

Việc hủy yêu cầu không đồng nghĩa tài khoản đã mở bị xóa. Nếu số đã được cấp chính thức và tài khoản đã tạo, việc đóng tài khoản phải theo quy trình đóng tài khoản. Số tài khoản đã sử dụng có thể cần được giữ trong danh mục lịch sử và không tái sử dụng để tránh nhầm lẫn với giao dịch, chứng từ và người thụ hưởng cũ.

## 7. Phí số tài khoản lựa chọn và bút toán liên quan

Ngân hàng có thể miễn phí số tiêu chuẩn và thu phí cho một số mẫu số đặc biệt, số dễ nhớ hoặc dịch vụ giữ số. Phí phải được công bố trong biểu phí hoặc điều khoản được khách hàng chấp thuận, với căn cứ tính, thời điểm thu và điều kiện hoàn.

| Sự kiện | Quy tắc thu phí | Tác động tài khoản |
|---|---|---|
| Khách hàng chỉ kiểm tra số khả dụng | Thông thường chưa phát sinh phí nếu biểu phí không quy định phí tra cứu. | Không tạo bút toán. |
| Giữ chỗ số lựa chọn | Chỉ thu phí giữ chỗ nếu điều khoản quy định rõ. | Có thể thu phí hoặc ghi nhận khoản phải thu; không ghi nhận như tiền gửi của khách hàng. |
| Cấp số và mở tài khoản thành công | Thu phí cấp số theo gói/biểu phí đã chấp thuận. | Ghi nợ tài khoản thu phí hoặc thu qua phương thức hợp lệ; số tài khoản được cấp không tự làm thay đổi số dư. |
| Yêu cầu hết hạn do khách hàng không hoàn tất | Xử lý phí theo điều kiện giữ chỗ và thông tin đã công bố. | Hoàn, giữ hoặc không thu phí theo điều khoản; mọi khoản hoàn phải tham chiếu khoản thu ban đầu. |
| Ngân hàng không thể cấp số do lỗi hoặc số không còn khả dụng | Áp dụng quy tắc hoàn phí nếu khách hàng đã trả tiền và dịch vụ không được cung cấp. | Ghi bút toán hoàn phí hợp lệ; không xóa bút toán thu gốc. |
| Khách hàng đổi sang số khác | Kiểm tra số lần đổi miễn phí, chênh lệch phí và điều kiện của số mới. | Chỉ thu thêm hoặc hoàn phần chênh lệch theo chính sách. |

Ví dụ minh họa: phí cấp số lựa chọn là 200.000 đồng và chỉ thu khi tài khoản được mở thành công. Khách hàng được giữ số trong 24 giờ nhưng không hoàn tất hồ sơ. Khi hết hạn, ngân hàng giải phóng số và không ghi nợ 200.000 đồng vì điều kiện phát sinh phí chưa xảy ra. Nếu biểu phí quy định riêng phí giữ chỗ không hoàn lại, ngân hàng chỉ được thu khoản đó khi khách hàng đã được thông báo và chấp thuận trước.

Nếu phí được thu từ tài khoản thanh toán khác của khách hàng, cần kiểm tra quyền ghi nợ, số dư khả dụng và hạn mức giao dịch. Không được tự ghi nợ tài khoản chỉ vì khách hàng nhập số lựa chọn. Nếu việc thu phí là một giao dịch riêng, phải có mã giao dịch và trạng thái riêng để tra soát.

## 8. Liên kết số tài khoản với khách hàng, sản phẩm và hợp đồng

Sau khi cấp số, ngân hàng cần liên kết số với đúng tài khoản nội bộ, CIF, loại sản phẩm, loại tiền, chi nhánh/kênh nếu có, điều khoản mở tài khoản và trạng thái. Liên kết này là căn cứ để giao dịch được hạch toán đúng.

Các quy tắc cần xác định:

- Một tài khoản chỉ có một số tài khoản đang hiệu lực theo quy tắc ngân hàng; nếu đổi số được phép, phải lưu lịch sử số cũ và số mới cùng thời điểm hiệu lực.
- Một khách hàng có thể có nhiều tài khoản và mỗi tài khoản có số riêng; không dùng CIF thay cho số tài khoản trong lệnh thanh toán.
- Tài khoản đồng sở hữu phải giữ các chủ tài khoản và quy tắc chữ ký; số tài khoản không biến người được ủy quyền thành chủ sở hữu.
- Tài khoản tiền gửi có kỳ hạn hoặc tài khoản vay có thể có mã tài khoản riêng hoặc số tham chiếu tùy sản phẩm; không tự giả định mọi sản phẩm đều có số tài khoản thanh toán để nhận chuyển tiền.
- Số tài khoản đã cấp phải được truyền nhất quán sang kênh giao dịch, sao kê, chứng từ, hệ thống thanh toán và công cụ tra cứu.
- Khi một tài khoản bị đóng, số vẫn phải tra cứu được trong lịch sử để giải thích giao dịch trước đây và xử lý tra soát.

Nếu khách hàng đổi số tài khoản theo dịch vụ được phép, ngân hàng phải xác định số cũ có còn nhận tiền, được chuyển hướng, bị khóa hay kết thúc hiệu lực từ thời điểm nào. Thông tin người thụ hưởng đã lưu, lệnh định kỳ và giao dịch đang chờ cần được rà soát. Không đổi số tài khoản trong dữ liệu lịch sử như thể khách hàng đã dùng số mới từ trước.

## 9. Phân biệt gửi lại yêu cầu với hai yêu cầu mở tài khoản hợp lệ

Khi kênh giao dịch mất kết nối hoặc phản hồi chậm, khách hàng có thể gửi lại yêu cầu mở tài khoản hoặc yêu cầu chọn số. Ngân hàng phải phân biệt lần gửi lại cùng một ý định với hai yêu cầu độc lập.

| Tình huống | Dấu hiệu nghiệp vụ | Xử lý |
|---|---|---|
| Gửi lại cùng yêu cầu | Cùng mã yêu cầu nghiệp vụ, cùng khách hàng, sản phẩm và số được đề nghị; lần gửi lại do chưa nhận kết quả. | Tra cứu yêu cầu hiện có và trả trạng thái/kết quả cũ; không tạo tài khoản thứ hai, không giữ số lần nữa và không thu phí trùng. |
| Hai yêu cầu độc lập | Hai mã yêu cầu riêng, khách hàng chủ động xác nhận hai lần mở tài khoản hoặc hai số khác nhau theo sản phẩm cho phép. | Đánh giá từng yêu cầu; có thể tạo hai tài khoản nếu sản phẩm và chính sách cho phép, mỗi tài khoản có số riêng. |
| Hai khách hàng cùng chọn một số | Hai CIF khác nhau gửi yêu cầu riêng cho cùng số đang khả dụng. | Chỉ một yêu cầu được giữ số thành công; yêu cầu còn lại nhận kết quả không khả dụng và được đề nghị chọn số khác. |
| Cùng khách hàng chọn lại số sau khi yêu cầu cũ hết hạn | Mã yêu cầu mới, yêu cầu cũ đã hết hạn và số đã được giải phóng. | Có thể tiếp nhận yêu cầu mới sau khi kiểm tra lại khả dụng; không khôi phục giữ chỗ cũ. |

Ví dụ, khách hàng gửi yêu cầu mở tài khoản chọn số `686868` với mã `REQ-001`. Kênh bị timeout và khách hàng bấm gửi lại cùng mã. Ngân hàng phải trả trạng thái của `REQ-001`; nếu số đã được cấp thì trả lại chính số tài khoản đó, không tạo thêm tài khoản. Nếu khách hàng chủ động tạo yêu cầu thứ hai `REQ-002` để mở một tài khoản khác và sản phẩm cho phép nhiều tài khoản, đây là ý định độc lập và phải được xét riêng.

Không coi hai yêu cầu là trùng chỉ vì cùng CIF, cùng số lựa chọn hoặc được gửi gần nhau. Cần dùng mã yêu cầu/ý định do kênh tạo và bằng chứng khách hàng xác nhận. Ngược lại, không được cấp cùng số cho hai yêu cầu khác nhau chỉ vì hai luồng kiểm tra khả dụng cùng đọc thấy số đang trống.

## 10. Tải cao, độ trễ và tính đúng của việc cấp số

Trong đợt mở tài khoản hàng loạt hoặc chương trình chọn số, nhiều yêu cầu có thể cùng đề nghị một số hoặc cùng xin cấp từ một dải số tự động. Phản hồi chậm không có nghĩa số chưa được giữ hoặc tài khoản chưa được tạo. Trạng thái nghiệp vụ cần phân biệt rõ đã tiếp nhận, đang kiểm tra, đã giữ chỗ, đã cấp, đã kích hoạt, bị từ chối, hết hạn và chưa xác định kết quả.

Yêu cầu độ trễ cần tách thời gian phản hồi tiếp nhận, kiểm tra khả dụng và hoàn tất cấp số. Mục tiêu p95/p99 phải được ngân hàng xác định theo kênh và quy mô tải dự kiến. Phản hồi “đã tiếp nhận yêu cầu” không được diễn đạt thành “đã giữ số”; phản hồi “đã giữ số” không được diễn đạt thành “tài khoản đã hoạt động” khi các bước mở tài khoản chưa hoàn tất.

Tính đúng của số tài khoản phải được bảo đảm khi nhiều yêu cầu đến đồng thời:

- Một số chỉ có thể có một chủ thể giữ chỗ hợp lệ tại một thời điểm.
- Một số chỉ được gắn chính thức với một tài khoản theo quy tắc định danh.
- Cấp số tự động phải tránh lấy trùng số khi nhiều yêu cầu mở tài khoản cùng lúc.
- Gửi lại cùng mã yêu cầu phải trả cùng kết quả, không cấp số mới hoặc tạo tài khoản mới.
- Hai yêu cầu độc lập được xử lý riêng; nếu cùng chọn một số thì yêu cầu thắng giữ chỗ được tiếp tục, yêu cầu còn lại phải nhận kết quả không khả dụng.
- Không giải phóng số đang gắn với tài khoản đã tạo chỉ vì phản hồi về kênh bị mất.
- Nếu trạng thái tạo tài khoản chưa rõ, phải tra cứu theo mã yêu cầu và mã tài khoản trước khi thử lại hoặc giải phóng số.

Khi có giao dịch tài chính đồng thời như thu phí cấp số hoặc nộp tiền ban đầu, phải đối chiếu trạng thái tài khoản và bút toán riêng. Tài khoản đã tạo nhưng bút toán thu phí chưa rõ kết quả không được thu lại chỉ vì kênh timeout. Một lệnh nộp tiền ban đầu bị gửi lại cùng mã tham chiếu cũng chỉ được ghi có một lần; hai lệnh nộp tiền độc lập được xác nhận riêng phải được xử lý như hai giao dịch riêng.

## 11. Giao dịch chưa rõ kết quả và đối soát

Khi hệ thống cấp số đã xử lý nhưng kênh chưa nhận được phản hồi, yêu cầu phải được tra cứu bằng mã yêu cầu, số được đề nghị, CIF và mã tài khoản nội bộ nếu đã tạo. Nguồn dữ liệu có thẩm quyền phải cho biết số đang khả dụng, giữ chỗ, đã cấp, đã giải phóng hay bị khóa.

| Kết quả tra cứu | Cách xử lý |
|---|---|
| Yêu cầu chưa được tiếp nhận | Có thể tiếp nhận lại theo cùng mã tham chiếu; không tạo hai yêu cầu nghiệp vụ. |
| Yêu cầu đã tiếp nhận, chưa giữ số | Tiếp tục kiểm tra theo cùng yêu cầu hoặc trả trạng thái đang xử lý; không thông báo số đã được bảo đảm. |
| Số đã giữ chỗ | Trả lại thời hạn và trạng thái giữ chỗ hiện có; không tạo thêm giữ chỗ. |
| Tài khoản đã tạo và số đã cấp | Trả lại đúng số tài khoản và trạng thái; không tạo tài khoản khác. |
| Tài khoản đã tạo nhưng phản hồi kích hoạt chưa rõ | Kiểm tra điều kiện kích hoạt và trạng thái tài khoản; không giải phóng số. |
| Yêu cầu đã bị từ chối hoặc hết hạn | Trả kết quả cuối và cho phép tạo yêu cầu mới theo mã mới nếu khách hàng muốn thử lại. |
| Số đã được yêu cầu khác giữ/cấp | Báo không khả dụng; không tiết lộ chủ tài khoản hoặc dữ liệu cá nhân của yêu cầu khác. |

Đối soát cuối ngày cần so sánh danh sách yêu cầu mở tài khoản, danh sách giữ chỗ, danh sách số đã cấp và danh sách tài khoản thực tế. Các trường hợp cần phát hiện gồm:

- Có yêu cầu được xác nhận đã cấp nhưng không tìm thấy tài khoản tương ứng.
- Có tài khoản đã tạo nhưng không có yêu cầu hoặc hồ sơ mở tài khoản hợp lệ.
- Một số tài khoản xuất hiện ở nhiều tài khoản đang hoạt động.
- Một số có nhiều bản ghi giữ chỗ còn hiệu lực trái quy tắc.
- Giữ chỗ hết hạn nhưng số chưa được giải phóng hoặc đã được cấp cho yêu cầu mới khi tài khoản cũ thực tế đã tạo.
- Phí cấp số đã thu nhưng dịch vụ không được cung cấp, hoặc dịch vụ đã cung cấp nhưng phí không được thu theo điều khoản.
- Giao dịch thu phí/nộp tiền có mã tham chiếu trùng hoặc trạng thái chưa xác định.

Nếu phát hiện số cấp trùng hoặc liên kết sai, cần khóa xử lý tiếp theo theo thẩm quyền, xác định tài khoản và giao dịch bị ảnh hưởng, rồi sửa bằng quy trình nghiệp vụ có dấu vết. Không xóa tài khoản hoặc bút toán để che lỗi cấp số. Nếu phải đổi số tài khoản cho một khách hàng, cần phê duyệt, thông báo, quản lý số cũ và bảo đảm mọi giao dịch lịch sử tiếp tục tra cứu được.

## 12. Ngoại lệ thường gặp

| Ngoại lệ | Kiểm tra nghiệp vụ | Kết quả cần bảo đảm |
|---|---|---|
| Số khách hàng chọn sai định dạng | Độ dài, ký tự, tiền tố, check digit và dải số. | Từ chối trước khi giữ chỗ; nêu quy tắc cần sửa mà không tự biến đổi số. |
| Số đã được cấp cho tài khoản khác | Trạng thái hiện tại và lịch sử cấp số. | Báo không khả dụng; không tiết lộ thông tin chủ tài khoản hiện hữu. |
| Số đang được khách hàng khác giữ chỗ | Mã yêu cầu, thời hạn và trạng thái giữ chỗ. | Không tạo giữ chỗ thứ hai; yêu cầu mới chọn số khác hoặc chờ theo chính sách. |
| Số thuộc dải bị khóa/dành riêng | Danh mục dải số và lý do khóa. | Không cấp dù số chưa gắn với tài khoản khách hàng. |
| Khách hàng không đủ điều kiện chọn số | Phân khúc, sản phẩm, trạng thái hồ sơ và điều kiện chương trình. | Có thể tiếp tục mở tài khoản với số tự động nếu sản phẩm cho phép; không thu phí số lựa chọn chưa cung cấp. |
| Khách hàng không hoàn tất hồ sơ trong thời gian giữ | Thời điểm hết hạn, trạng thái tạo tài khoản và điều khoản phí. | Giải phóng số khi chắc chắn chưa cấp; xử lý phí đúng điều khoản. |
| Hai yêu cầu đồng thời chọn cùng số | Thứ tự giữ chỗ được xác nhận và mã yêu cầu. | Chỉ một yêu cầu thắng; yêu cầu còn lại nhận kết quả rõ ràng, không phát sinh hai tài khoản cùng số. |
| Gửi lại yêu cầu do timeout | Mã yêu cầu, trạng thái giữ chỗ/cấp số/tài khoản. | Trả kết quả hiện có; không cấp số mới hoặc thu phí trùng. |
| Tài khoản tạo thành công nhưng kênh báo lỗi | Tra cứu mã tài khoản và số đã gắn. | Giữ số và trả kết quả đã tạo; không giải phóng hoặc mở lại tài khoản. |
| Thu phí thành công nhưng chưa rõ kết quả cấp số | Mã thu phí, trạng thái mở tài khoản và điều kiện hoàn. | Đối soát trước khi thu lại; hoàn phí nếu không cung cấp dịch vụ theo điều khoản. |
| Khách hàng muốn đổi số sau khi kích hoạt | Chính sách đổi số, quyền phê duyệt, phí và ảnh hưởng giao dịch. | Thực hiện nghiệp vụ đổi số riêng; giữ tham chiếu số cũ và thông báo bên liên quan. |
| Tài khoản đóng nhưng số còn trong lịch sử | Chính sách khóa/tái sử dụng số và thời hạn lưu. | Không làm mất khả năng tra cứu giao dịch cũ; chỉ tái sử dụng nếu chính sách cho phép rõ ràng. |

## 13. Ví dụ nghiệp vụ

### Ví dụ A: Cấp số tự động

Khách hàng cá nhân đã hoàn tất định danh, đăng ký tài khoản thanh toán và chấp thuận điều khoản mở tài khoản. Sản phẩm sử dụng dải số tự động do ngân hàng quản lý. Sau khi kiểm tra điều kiện và phê duyệt, ngân hàng lấy một số chưa được cấp, liên kết với tài khoản mới và trả kết quả cho khách hàng.

Việc cấp số không tạo số dư. Nếu khách hàng chưa nộp tiền, số dư tài khoản vẫn bằng 0 theo quy tắc sản phẩm. Khi khách hàng nộp 2.000.000 đồng bằng một giao dịch hợp lệ, ngân hàng mới ghi có 2.000.000 đồng. Mã tài khoản nội bộ, số tài khoản khách hàng nhìn thấy và mã giao dịch nộp tiền phải được lưu riêng.

### Ví dụ B: Hai khách hàng cùng chọn một số

Khách hàng A và B cùng đề nghị số `686868`. Cả hai đều đủ điều kiện sử dụng dịch vụ. Yêu cầu của A được giữ chỗ thành công trước; yêu cầu của B đến gần như đồng thời nhưng sau khi số đã được giữ.

Ngân hàng chỉ xác nhận số `686868` cho yêu cầu A. Yêu cầu B nhận trạng thái không khả dụng và có thể chọn số khác. Không tạo hai bản ghi tài khoản có cùng số, không thu phí cấp số của B nếu dịch vụ không được cung cấp theo điều khoản, và không tiết lộ CIF hoặc tên khách hàng A cho B.

### Ví dụ C: Gửi lại cùng yêu cầu sau timeout

Khách hàng C đề nghị số `123456` bằng mã `REQ-9001`. Ngân hàng đã giữ số và tạo tài khoản nhưng phản hồi đến ứng dụng bị timeout. C gửi lại đúng yêu cầu `REQ-9001`.

Ngân hàng tra cứu thấy số đã gắn với tài khoản. Kết quả trả về phải là cùng số và cùng tài khoản đã tạo; không tạo `REQ-9002`, không cấp số khác và không thu phí lần nữa. Nếu tài khoản đã tạo nhưng chưa kích hoạt do còn thiếu điều kiện, ngân hàng trả trạng thái tương ứng và giữ số theo chính sách; không thông báo tài khoản đã hoạt động.

### Ví dụ D: Phí cấp số và số dư tài khoản

Biểu phí giả định quy định phí cấp số lựa chọn 200.000 đồng, chỉ thu sau khi mở tài khoản thành công. Khách hàng đã mở tài khoản với số lựa chọn và có số dư khả dụng 500.000 đồng. Ngân hàng thu phí 200.000 đồng bằng một giao dịch riêng được khách hàng chấp thuận.

Sau khi bút toán thu phí được ghi sổ, số dư sổ cái giảm 200.000 đồng; nếu không có khoản giữ chỗ hoặc giao dịch khác, số dư còn 300.000 đồng. Việc cấp số không tạo thêm bút toán tiền. Nếu kênh timeout sau khi phí đã được ghi nợ, lần gửi lại phải tra cứu mã thu phí cũ và trả kết quả đó, không ghi nợ thêm 200.000 đồng.

## 14. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí dưới đây xác nhận quy trình cấp số tự động và số lựa chọn. Độ dài số, dải số, thời gian giữ chỗ, mức phí, ngưỡng tải và thời gian phản hồi cụ thể phải theo chính sách đã phê duyệt của ngân hàng.

| Mã | Điều kiện kiểm tra | Kết quả được chấp nhận |
|---|---|---|
| AC-01 | Khách hàng đủ điều kiện mở tài khoản sử dụng cấp số tự động. | Một số hợp lệ trong dải được phép được liên kết với đúng tài khoản và CIF. |
| AC-02 | Khách hàng nhập số lựa chọn sai định dạng. | Yêu cầu bị từ chối trước khi giữ chỗ; không tạo tài khoản hoặc bút toán phí ngoài điều khoản. |
| AC-03 | Khách hàng chọn số đã được cấp. | Số được báo không khả dụng; không tiết lộ chủ tài khoản đang sử dụng. |
| AC-04 | Khách hàng chọn số đang được giữ chỗ. | Không tạo giữ chỗ thứ hai; trả trạng thái không khả dụng hoặc hướng dẫn chọn số khác. |
| AC-05 | Khách hàng không thuộc nhóm được chọn số. | Từ chối dịch vụ chọn số; vẫn cho phép phương án cấp tự động nếu sản phẩm cho phép. |
| AC-06 | Số lựa chọn thuộc dải dành riêng hoặc bị khóa. | Không cấp số dù số chưa gắn với tài khoản khách hàng. |
| AC-07 | Hai khách hàng đồng thời yêu cầu cùng một số. | Chỉ một yêu cầu được giữ/cấp số; yêu cầu còn lại nhận kết quả không khả dụng. |
| AC-08 | Một yêu cầu giữ số và hoàn tất mở tài khoản trong thời hạn. | Số được gắn với đúng tài khoản; trạng thái chuyển từ giữ chỗ sang đã cấp theo một kết quả nhất quán. |
| AC-09 | Yêu cầu giữ số hết hạn nhưng tài khoản chưa được tạo. | Số được giải phóng theo chính sách; lịch sử giữ chỗ và lý do hết hạn được lưu. |
| AC-10 | Tài khoản đã tạo nhưng phản hồi về kênh bị timeout. | Gửi lại cùng mã yêu cầu trả đúng số/tài khoản cũ; không cấp trùng hoặc giải phóng số. |
| AC-11 | Hai yêu cầu mở tài khoản độc lập của cùng khách hàng. | Mỗi yêu cầu được đánh giá riêng; chỉ tạo nhiều tài khoản khi sản phẩm và chính sách cho phép. |
| AC-12 | Phí số lựa chọn chỉ phát sinh khi tài khoản mở thành công. | Không thu phí khi yêu cầu bị từ chối/hết hạn trước khi cung cấp dịch vụ; thu đúng một lần khi đủ điều kiện. |
| AC-13 | Phí đã thu nhưng kết quả cấp số chưa rõ. | Tra cứu theo mã thu phí và mã yêu cầu; không ghi nợ lần hai; hoàn phí nếu dịch vụ không được cung cấp theo điều khoản. |
| AC-14 | Cấp số và thu phí trong tải cao. | Độ trễ tiếp nhận/giữ chỗ/cấp số đạt ngưỡng p95/p99 đã thống nhất; số không trùng và phí không bị thu lặp. |
| AC-15 | Số tài khoản có số 0 ở đầu hoặc định dạng đặc biệt được phép. | Lưu, hiển thị, truyền nhận và đối soát giữ nguyên chuỗi số, không mất ký tự. |
| AC-16 | Tài khoản đã đóng có số từng được sử dụng. | Lịch sử số và tài khoản vẫn tra cứu được; không tái sử dụng trái chính sách. |
| AC-17 | Khách hàng đổi số sau khi tài khoản hoạt động. | Có phê duyệt và lịch sử số cũ/mới; giao dịch cũ tiếp tục tra cứu được và bên liên quan được cập nhật theo quy tắc. |
| AC-18 | Đối soát cuối ngày danh sách giữ chỗ, số đã cấp và tài khoản thực tế. | Phát hiện được số giữ chỗ trùng, số đã cấp không có tài khoản, tài khoản thiếu số hoặc phí sai; mỗi sai lệch có mã tham chiếu để xử lý. |
| AC-19 | Giao dịch nộp tiền ban đầu bị gửi lại cùng mã tham chiếu. | Chỉ ghi có một lần; số dư không tăng trùng do gửi lại. |
| AC-20 | Hai giao dịch nộp tiền độc lập được xác nhận riêng. | Cả hai được ghi nhận nếu hợp lệ; không gộp thành lần gửi lại chỉ vì cùng số tiền/tài khoản. |

Quy trình chỉ được coi là hoàn tất khi số tài khoản hợp lệ, được cấp duy nhất, gắn với đúng khách hàng và sản phẩm, trạng thái giữ chỗ/cấp/kích hoạt rõ ràng, phí được thu đúng điều kiện và mọi yêu cầu có thể truy vết. Sau khi mở, số tài khoản phải dùng nhất quán trong giao dịch và chứng từ; số dư chỉ thay đổi bởi các bút toán tài chính hợp lệ, không phải bởi việc cấp số.
