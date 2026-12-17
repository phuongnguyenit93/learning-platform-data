# Phân biệt tạo yêu cầu trả tiền, chấp thuận trả tiền và tiền đã thu

> **Trọng tâm bài học:** Phân biệt yêu cầu trả tiền, sự đồng ý của khách, quyền thu và khoản thu bằng đúng nguồn bằng chứng của từng phương thức. **Nguyên tắc cốt lõi:** Quyền được thu không phải tiền đã thu; mỗi cửa nhận đơn, bàn giao và hoàn tiền phải dựa trên nghĩa vụ cùng kết quả giao dịch đã đối chiếu, không dựa vào một nhãn chung.

## Mục tiêu học tập

- Phân loại bằng chứng tạo phiên, xác nhận của khách, quyền thu, lệnh thu và giao dịch thu thành công mà không đánh đồng các chủ thể chấp thuận.
- Thiết kế ánh xạ riêng cho thẻ giữ rồi thu, phương thức thu ngay, chuyển khoản và COD theo ý nghĩa của từng bước.
- Tính số đã thu, thu chưa rõ, dư địa quyền, hoàn thành công và thu ròng theo từng khoản nguồn, không cộng hoặc trừ chồng.
- Đặc tả cửa nhận đơn và bàn giao khi quyền hàng, quyền thu và kết quả tiền không cùng hoàn tất một lúc.
- Kiểm chứng xử lý mất phản hồi, thông báo lặp, thu muộn và hoàn một phần bằng hồ sơ truy được về phiên bản giá và dòng hàng.

## 1. Ba câu hỏi khác nhau trong một lần mua

Khách bấm “Thanh toán”, ứng dụng mở trang ngân hàng, điện thoại báo một khoản tiền đang bị giữ và cửa hàng vẫn chưa biết có nên giao hàng. Bốn việc này có thể xảy ra ở những thời điểm khác nhau. Nếu toàn bộ hành trình chỉ được ghi bằng một nhãn `PAID`, đội sản phẩm sẽ không phân biệt được khách mới bắt đầu trả tiền, nguồn tiền đã được cho phép sử dụng, hay cửa hàng đã có bằng chứng khoản thu thành công.

Bài học này tách ba câu hỏi:

1. **Yêu cầu trả tiền nào đã được tạo?** Hệ thống đã ghi nhận việc muốn thu bao nhiêu, bằng phương thức nào và cho nghĩa vụ nào.
2. **Quyền trả hoặc thu tiền nào đã được chấp thuận?** Tùy phương thức, đó có thể là sự đồng ý của khách, quyền thu do bên thanh toán xác nhận, hoặc cả hai. Chúng không đồng nghĩa nhau.
3. **Khoản tiền nào đã thu thành công?** Có bằng chứng giao dịch phù hợp với quy ước ghi nhận tiền của đơn, không chỉ có yêu cầu hoặc thông báo trên màn hình.

Trong bài, khi nói **chấp thuận quyền thu**, ta chỉ kết quả của cơ chế ủy quyền thanh toán hỗ trợ giữ rồi thu sau, thường được gọi là authorization. Khi nói **tiền đã thu**, ta chỉ tổng các giao dịch thu được nguồn có thẩm quyền xác nhận thành công theo hợp đồng tích hợp. Đây không mặc nhiên là số tiền đã về tài khoản ngân hàng của nhà bán.

Các tên trạng thái trong ví dụ là ngôn ngữ đặc tả nghiệp vụ, không phải bộ mã bắt buộc của mọi cổng thanh toán. Phân tích phải ánh xạ chúng với ý nghĩa thực tế của từng phương thức, không ép mọi phương thức đi qua cùng một chuỗi.

### 1.1. Bốn việc dễ bị gọi chung là “đã thanh toán”

| Việc đã xảy ra | Điều có thể kết luận | Điều chưa thể kết luận |
| --- | --- | --- |
| Hệ thống tạo một phiên hoặc yêu cầu thanh toán | Có danh tính và dữ kiện để bắt đầu xử lý | Khách đã đồng ý, ngân hàng đã cho phép hoặc đã thu tiền |
| Khách xác nhận thao tác trong ứng dụng | Khách đã thực hiện bước đồng ý được mô tả | Nguồn tiền đủ, quyền thu còn hiệu lực hoặc giao dịch thành công |
| Bên thanh toán cấp quyền thu trong một giới hạn | Có thể thực hiện thu trong điều kiện và thời hạn của quyền đó | Cửa hàng đã thu đủ, đã nhận đơn hoặc tiền đã về ngân hàng |
| Nguồn thanh toán xác nhận giao dịch thu thành công | Có khoản thu để ghi vào sổ tiền của đơn sau khi đối chiếu đúng nguồn | Đã giao hàng, đã chi trả cho nhà bán hoặc mọi nghĩa vụ đã kết thúc |

Một thiết kế tốt vẫn dùng được khi khách không quay lại trang cửa hàng, khi thông báo đến chậm, hoặc khi cùng một kết quả được gửi nhiều lần.

## 2. Từ vựng và ranh giới cần chốt trước khi đặt nhãn

### 2.1. Nghĩa vụ, yêu cầu, quyền và giao dịch

| Khái niệm | Câu hỏi nó trả lời | Dữ kiện điển hình |
| --- | --- | --- |
| Nghĩa vụ thanh toán của đơn | Khách đang phải trả gì theo phiên bản cam kết nào? | Đơn, phiên bản giá, tiền hàng, phí, thuế nếu có, tiền tệ |
| Lần xác nhận mua | Khách xác nhận mua tập dữ kiện nào? | Mã ý định mua, bản giỏ, tổng tiền và phương án giao đã xác nhận |
| Yêu cầu trả tiền | Cần bắt đầu một luồng trả tiền nào? | Số tiền đề nghị, phương thức, liên kết nghĩa vụ, mã chống gửi lại |
| Lần thử thanh toán | Lần thực hiện cụ thể có kết quả gì? | Danh tính lần thử, bước xác thực, trạng thái, mã nguồn |
| Quyền thu | Còn được phép thu bao nhiêu và đến khi nào? | Số được cấp, nguồn tiền, phạm vi, hạn, phần đã dùng/đang xử lý |
| Yêu cầu thu | Đã đề nghị dùng quyền hoặc thực hiện ghi nợ như thế nào? | Mã thao tác, số tiền, quyền nguồn, phạm vi dòng hoặc thành phần tiền |
| Khoản thu | Giao dịch nào thực sự được xác nhận thu thành công? | Tham chiếu giao dịch nguồn, số tiền, tiền tệ, trạng thái, bằng chứng |
| Nghĩa vụ hoàn | Vì sao cửa hàng phải trả lại bao nhiêu? | Quyết định hủy/trả, dòng, lượng, phân bổ và chính sách áp dụng |
| Giao dịch hoàn | Khoản hoàn nào đã được thực hiện và có kết quả gì? | Khoản thu gốc, số tiền, trạng thái, tham chiếu nguồn |
| Đợt chi trả cho nhà bán | Nhà cung cấp đã chuyển tiền về đâu? | Đợt đối soát, phí, số tiền ròng, tài khoản nhận, thời điểm |

Không nhất thiết phải triển khai mỗi hàng thành một bảng dữ liệu riêng. Tuy nhiên, tài liệu nghiệp vụ phải tách được ý nghĩa và quan hệ của chúng. Một bản ghi kỹ thuật gộp nhiều ý nghĩa vẫn phải giải thích được từng phần mà không dùng một trạng thái thay cho toàn bộ.

### 2.2. “Chấp thuận” phải chỉ rõ ai chấp thuận điều gì

Có ít nhất bốn quyết định không được đánh đồng:

- **Khách đồng ý trả:** khách xác nhận số tiền hoặc thao tác cần làm. Đây là bằng chứng về ý chí trong phạm vi biểu mẫu, không tự chứng minh giao dịch tài chính đã thành công.
- **Nguồn thanh toán chấp thuận quyền thu:** hệ thống được phép thu theo điều kiện cụ thể. Quyền có thể có hạn, bị hủy, chỉ dùng được một lần hoặc không cho chia nhiều lần.
- **Nhà bán chấp nhận đơn:** cửa hàng nhận cam kết thương mại sau khi đáp ứng điều kiện về hàng, giá, ưu đãi và tiền theo mô hình đã chọn.
- **Nhân viên phê duyệt xử lý:** một người được quyền cho phép thao tác nội bộ. Việc này chưa chứng minh bên thanh toán đã thực hiện thao tác đó.

Câu “đơn đã được duyệt thanh toán” là chưa đủ rõ. Nên viết: “nguồn thanh toán đã cấp quyền thu 750.000 đồng cho lần mua PI-2401, còn hiệu lực đến mốc H; cửa hàng chưa gửi lệnh thu”. Người đọc biết ngay đang có quyền gì và tiền đã đi đến đâu.

### 2.3. Trạng thái tiền khác trạng thái hàng

Giữ tiền và giữ hàng đều có thể mang tên “hold”, nhưng bảo vệ hai tài nguyên khác nhau. Được giữ tiền không tạo thêm chiếc bình cuối cùng. Được giữ hàng cũng không bảo đảm khách đã trả được tiền.

Một đơn có thể đồng thời:

- Đã được chấp nhận thương mại.
- Có quyền thu đủ tiền nhưng chưa thu.
- Đã giữ đủ hàng nhưng chưa xuất.
- Chưa có khoản hoàn nào.

Tổng hợp cho khách có thể là “Đơn đã được tiếp nhận, đang chờ xử lý thanh toán”. Màn hình vận hành phải giải thích được căn cứ và bước còn lại, thay vì chỉ ẩn chi tiết dưới nhãn chung.

## 3. Mô hình vòng đời theo từng đối tượng

### 3.1. Luồng giữ rồi thu sau

Giả sử phương thức của nhà bán hỗ trợ cấp quyền thu trước, thu sau. Một luồng bình thường có thể mô tả như sau:

Trong mô hình này, **thu theo quyền** thường được gọi là capture: yêu cầu dùng một phần hoặc toàn bộ quyền đã được cấp để tạo giao dịch thu. Lệnh capture được tiếp nhận vẫn chưa đồng nghĩa giao dịch thu đã thành công; kết quả và giới hạn phụ thuộc hợp đồng của phương thức.

```mermaid
flowchart TD
    A["Nghĩa vụ và bản xác nhận mua"] --> B["Tạo yêu cầu trả tiền và lần thử"]
    B --> C["Khách làm bước xác thực hoặc đồng ý nếu cần"]
    C --> D{"Nguồn đã cấp quyền thu hợp lệ?"}
    D -- "Chưa hoặc bị từ chối" --> E["Giữ đúng kết quả lần thử và xử lý bước tiếp theo"]
    D -- "Đã xác nhận" --> F["Ghi quyền thu và hạn; số đã thu vẫn bằng 0"]
    F --> G{"Đủ điều kiện hàng và cửa nhận đơn?"}
    G -- "Không" --> H["Không hứa có hàng; xử lý quyền chưa dùng theo chính sách"]
    G -- "Có" --> I["Chấp nhận đơn; gửi lệnh thu đúng quyền và phạm vi"]
    I --> J{"Kết quả thu đã được xác minh?"}
    J -- "Chưa rõ" --> K["Giữ hạn mức đang xử lý và phục hồi cùng thao tác"]
    K --> J
    J -- "Thất bại cuối" --> E
    J -- "Thành công" --> L["Ghi một khoản thu theo danh tính giao dịch nguồn"]
    L --> M["Kiểm cửa bàn giao đúng phần hàng và tiền"]
    M --> N["Theo dõi hoàn, đối soát và chi trả thành các luồng riêng"]
```

Đây không phải một dãy nhãn cho cùng đối tượng. Yêu cầu trả tiền có thể đã kết thúc, quyền thu vẫn còn; một lần thử thất bại, lần khác thành công; đơn vẫn đang giao sau khi đã thu đủ.

### 3.2. Các trạng thái tham chiếu

| Đối tượng | Trạng thái tham chiếu | Ý nghĩa nghiệp vụ |
| --- | --- | --- |
| Yêu cầu trả tiền | CREATED | Đã có yêu cầu hợp lệ trong hệ thống, chưa biết kết quả tiền |
| Lần thử | ACTION_REQUIRED | Còn bước khách phải thực hiện |
| Lần thử | PROCESSING | Nguồn đã nhận và đang xử lý; chưa chốt kết quả |
| Quyền thu | AUTHORIZED | Quyền thu được xác nhận, phải kiểm tra phạm vi và hạn |
| Yêu cầu thu | SUBMITTED hoặc PENDING | Đã đề nghị thu nhưng chưa có kết quả cuối được xác minh |
| Khoản thu | SUCCEEDED | Nguồn có thẩm quyền xác nhận thu thành công |
| Lần thử | FAILED_FINAL | Lần thử này có kết quả thất bại cuối theo nguồn, không xóa lần thành công khác |
| Quyền thu | EXPIRED hoặc RELEASED | Không còn được dùng phần quyền đã hết hoặc được giải tỏa |
| Hồ sơ kiểm tra | RECONCILIATION_REQUIRED | Có thiếu hoặc mâu thuẫn bằng chứng cần đối chiếu |

Mã thực tế của nhà cung cấp có thể khác. Ví dụ, một trạng thái có từ “success” có thể chỉ nói việc tạo phiên thành công. Khi viết ánh xạ, phải đọc nội dung sự kiện và hợp đồng, không suy từ một từ đơn lẻ.

### 3.3. “Chưa rõ” là kiến thức của hệ thống, không phải kết quả tiền

Sau khi gửi lệnh thu, kết nối bị ngắt. Có hai khả năng thực tế: nguồn chưa thực hiện, hoặc nguồn đã thu nhưng phản hồi bị mất. Phía cửa hàng chỉ biết **chưa xác định được kết quả**.

Tại thời điểm đó:

- Không được ghi thu thành công chỉ vì lệnh đã gửi.
- Không được ghi thất bại cuối rồi tạo một khoản thu độc lập khác.
- Phải giữ tham chiếu và phần hạn mức đang xử lý để phục hồi đúng thao tác.
- Phải có cách nhận thông báo, truy vấn trạng thái hoặc chuyển đối soát theo hợp đồng nguồn.
- Phản hồi cho khách phải nói đúng sự chưa rõ và cách xem lại; không hướng khách bấm trả lại bằng một danh tính mới khi chưa phân xử lần cũ.

Việc gửi lại an toàn được xác định bởi hợp đồng chống lặp và danh tính tác động, không phải bằng niềm tin rằng kết nối ngắt thì nguồn chưa làm gì.

## 4. Mỗi phương thức tiền cần một ánh xạ riêng

Không phải phương thức nào cũng có bước authorization tách khỏi capture. Một bảng trạng thái dùng chung có thể giữ ba câu hỏi cốt lõi, nhưng phải cho phép một bước không áp dụng.

| Phương thức hoặc mô hình giả định | Tạo yêu cầu | Chấp thuận/quyền thu | Căn cứ ghi tiền đã thu |
| --- | --- | --- | --- |
| Thẻ giữ rồi thu sau | Tạo lần thử và đề nghị quyền | Có quyền thu được xác nhận; kiểm tra hạn và khả năng chia lần | Kết quả giao dịch thu thành công, không chỉ quyền được cấp |
| Phương thức thu ngay | Tạo một luồng ghi nợ | Có thể không lộ riêng bước cấp quyền | Xác nhận thành công của giao dịch theo nguồn |
| Chuyển khoản vào tài khoản nhận | Tạo hướng dẫn hoặc mã tham chiếu | Không giả lập quyền thu thẻ; khách chủ động chuyển | Giao dịch nhận tiền được xác minh và ghép đúng nghĩa vụ |
| COD | Ghi số tiền phải thu theo lần giao | Không có authorization thẻ chỉ vì chọn COD | Bằng chứng thu hộ hợp lệ theo quy ước; tiền đối tác chuyển về theo dõi riêng |
| Ví/số dư nội bộ trong ca ghi nợ ngay | Tạo thao tác sử dụng số dư | Quyền sử dụng và kiểm tra số dư theo hợp đồng | Bút toán ghi nợ thành công gắn đúng thao tác, không chỉ bấm nút |
| Kết hợp hai nguồn | Tạo các thành phần theo một kế hoạch trả | Mỗi thành phần có trạng thái riêng | Tổng các khoản thu thành công, không cộng quyền thu chưa dùng |

### 4.1. Thu ngay không có nghĩa màn hình chuyển trang là bằng chứng

Một phương thức có thể chỉ trả về kết quả thành công/thất bại mà không lộ riêng authorization. Vẫn cần phân biệt:

1. Tạo phiên thành công.
2. Khách hoàn thành bước trên giao diện.
3. Nguồn xác nhận kết quả tài chính.
4. Cửa hàng đã đối chiếu kết quả với đúng lần mua.

Bỏ bước hai khỏi quy tắc ghi tiền không có nghĩa bỏ quyền đồng ý của khách. Nó chỉ có nghĩa màn hình trình duyệt không phải nguồn duy nhất quyết định sổ tiền.

### 4.2. COD: thu hộ khác chuyển tiền về

Nếu đối tác xác nhận đã giao và thu hộ 500.000 đồng theo căn cứ đã thỏa thuận, sổ đơn có thể ghi khách đã đáp ứng nghĩa vụ COD 500.000. Sổ đối soát vẫn ghi đối tác đang phải chuyển số tiền đó cho nhà bán.

Không được kết luận tiền COD đã thu chỉ vì có trạng thái giao thành công nếu hợp đồng chưa xác định bằng chứng thu hộ. Cũng không được bắt khách trả lần hai chỉ vì đối tác chưa chuyển tiền về. Hai quan hệ công nợ có thể khác nhau: khách với nhà bán và đơn vị thu hộ với nhà bán.

### 4.3. Chuyển khoản thiếu hoặc thừa

Một giao dịch nhận tiền thành công chưa chắc thanh toán đủ đơn. Nếu nghĩa vụ là 750.000 mà xác minh được 700.000, cần ghi khoản nhận 700.000 cùng phần còn thiếu 50.000 theo chính sách; không đổi số nhận thành 750.000 để khớp đơn.

Nếu nhận 800.000, không tăng giá trị đơn thành 800.000. Khoản dư 50.000 phải có cách xử lý được phép, chẳng hạn chờ đối chiếu và trả lại đúng người hưởng quyền theo quy định của nhà bán. Không tự coi khoản dư là doanh thu hoặc tự chuyển vào điểm thưởng khi chưa có chính sách và sự chấp thuận cần thiết.

## 5. Hợp đồng dữ liệu để phân biệt đúng bằng chứng

### 5.1. Gắn yêu cầu với phiên bản nghĩa vụ

Một yêu cầu trả tiền cần trả lời được:

- Thu cho lần xác nhận mua hoặc đơn nào?
- Theo phiên bản giá nào và có hiệu lực trong phạm vi nào?
- Số tiền và tiền tệ là gì? Giá trị lưu theo đơn vị nào?
- Nguồn/phương thức nào được chọn? Có chia nguồn không?
- Đây là thao tác mới hay gửi lại một thao tác đã tồn tại?
- Ai có quyền xem, tiếp tục hoặc yêu cầu hủy thao tác?
- Khi thất bại hoặc chưa rõ, ai chịu trách nhiệm đối soát?

Yêu cầu không nên chỉ trỏ về “giỏ hiện tại”. Giỏ có thể đổi sau khi khách xác nhận. Đối chiếu tiền của lần mua cũ phải dùng đúng bản khách đã chấp nhận, không lấy tổng hiện tại để sửa ý nghĩa giao dịch.

### 5.2. Tách mã nội bộ và mã nguồn thanh toán

| Nhóm mã | Mục đích | Không dùng thay cho |
| --- | --- | --- |
| Mã ý định mua | Nối các lần gửi của cùng một lần xác nhận | Danh tính mọi lần mua có giỏ giống nhau |
| Mã yêu cầu trả tiền | Theo dõi một yêu cầu trong nhà bán | Bằng chứng một khoản thu thật |
| Mã lần thử | Phân biệt các lần thực hiện được phép | Tổng hợp trạng thái toàn đơn |
| Mã quyền thu | Chỉ quyền và phần tiền có thể dùng | Mã khoản thu hoặc mã giữ hàng |
| Mã thao tác thu | Chống tạo tác động thu lặp | Mã từng thông báo được nhận |
| Tham chiếu giao dịch nguồn | Nhận diện giao dịch tài chính tại đúng tài khoản/nguồn | Chỉ số tiền hoặc chỉ mã đơn |
| Mã thông báo | Nhận diện một bản tin/lần phát sự kiện | Danh tính toàn bộ tác động nghiệp vụ |
| Mã nghĩa vụ hoàn | Nối quyết định hoàn với nhiều lần thử nếu có | Mỗi lần gửi lệnh hoàn độc lập |

Hai bản tin khác mã thông báo có thể cùng mô tả một khoản thu. Ngược lại, hai khoản thu thật khác nhau có cùng số tiền không được gộp chỉ vì cùng đơn và cùng giá trị.

### 5.3. Một bản ghi nghiệp vụ minh họa

Dưới đây là dữ liệu học tập, không phải cấu trúc API bắt buộc. Không lưu số thẻ đầy đủ hoặc thông tin xác thực nhạy cảm vào hồ sơ đơn.

```json
{
  "purchase_intent_id": "PI-2401",
  "order_id": "O-2401",
  "price_version": "PRICE-1",
  "currency": "VND",
  "amount_due": 750000,
  "payment_request_id": "PR-2401",
  "attempt_id": "PA-2401-1",
  "method_model": "AUTHORIZE_THEN_CAPTURE",
  "authorization": {
    "id": "AUTH-2401",
    "approved_amount": 750000,
    "captured_success_amount": 540000,
    "capture_pending_amount": 210000,
    "released_amount": 0,
    "remaining_available_amount": 0,
    "status": "PARTIALLY_USED_WITH_PENDING_CAPTURE"
  },
  "captures": [
    {
      "operation_id": "CAP-2401-1",
      "source_transaction_ref": "SRC-CAP-1",
      "amount": 540000,
      "status": "SUCCEEDED",
      "allocation": [{"line_id": "L1", "quantity": 2, "amount": 540000}]
    },
    {
      "operation_id": "CAP-2401-2",
      "source_transaction_ref": "SRC-CAP-2",
      "amount": 210000,
      "status": "PENDING",
      "allocation": [
        {"line_id": "L2", "quantity": 1, "amount": 180000},
        {"component": "SHIPPING", "amount": 30000}
      ]
    }
  ]
}
```

Tại ảnh chụp này, **đã thu thành công 540.000**, không phải 750.000. Phần 210.000 đang xử lý đã chiếm hạn mức thao tác trong mô hình ca, nên không còn dư địa gửi thêm một lệnh 210.000 độc lập. Việc chưa còn dư địa không có nghĩa đã thu đủ.

## 6. Số tổng và bất biến phải giải thích được

### 6.1. Các số tiền tối thiểu

Trong một phạm vi nghĩa vụ và cùng tiền tệ, cần phân biệt:

- `D`: số phải trả theo phiên bản cam kết đang xét.
- `C`: tổng các khoản thu được xác nhận thành công.
- `CP`: tổng khoản thu đang xử lý/chưa rõ còn chiếm hạn mức theo chính sách nguồn.
- `R`: tổng giao dịch hoàn đã thành công.
- `RP`: phần nghĩa vụ hoàn đang được xử lý, chưa được xác nhận hoàn thành.
- `N = C − R`: thu ròng thực tế theo quy ước trạng thái của bài.

Không cộng authorization vào `C`. Không trừ `RP` khỏi `C` rồi mô tả như tiền đã về khách. Có thể hiển thị thêm “dự kiến sau khi hoàn xong”, nhưng phải tách khỏi thu ròng thực tế.

Nếu đơn chưa điều chỉnh, chưa hoàn và không có thừa/thiếu, phần nghĩa vụ còn cần thu có thể là `D − C`. Tuy nhiên, **số được phép gửi thu mới** còn phải trừ phần đang xử lý và kiểm tra quyền nguồn; không được thấy `D − C > 0` rồi lập tức tạo lệnh mới.

### 6.2. Giới hạn quyền thu trong ca đơn giản

Với giả định không gia hạn tăng quyền, không thay tiền tệ và không có điều chỉnh đặc biệt, đặt:

```text
Dư địa quyền để gửi thu mới
  = quyền đã được cấp
  − thu thành công dùng quyền đó
  − yêu cầu thu đang xử lý được giữ hạn mức
  − phần quyền đã giải tỏa hoặc hết hiệu lực không còn dùng được
```

Công thức này chỉ áp dụng khi các nhóm không chồng lấn và hợp đồng nguồn thực sự hỗ trợ cách biểu diễn đó. Nếu nhà cung cấp trả số “còn được thu” đã trừ phần đang xử lý, không được trừ lần nữa. Nếu nguồn không cho nhiều lần thu hoặc đã tự giải tỏa phần còn lại sau một lần thu, phải theo bằng chứng hiện hành của nguồn.

### 6.3. Các bất biến cần nghiệm thu

1. Một thông báo lặp không làm tăng `C` hoặc `R` lần thứ hai.
2. Một lần thử thất bại không xóa khoản thu thành công của lần thử khác.
3. Không thu mới vượt nghĩa vụ được phép hoặc vượt quyền còn hiệu lực trong chính sách áp dụng.
4. Tiền tệ và đơn vị của yêu cầu, quyền, thu và nghĩa vụ phải đối chiếu được.
5. Tổng phân bổ của một khoản thu bằng đúng số tiền khoản thu trong phạm vi đã chốt; không đếm lại tổng đầu đơn và dòng như hai lần thu.
6. Giao dịch hoàn phải truy được khoản thu thành công và quyền hoàn hợp lệ; giải tỏa quyền chưa dùng không được cộng vào `R`.
7. Thiếu bằng chứng không được “chữa” bằng cách ghi số tiền mong muốn thành số đã thu.
8. Quyền giữ hàng, quyền mã ưu đãi và quyền tiền có sổ tác động riêng; một đơn duy nhất chưa đủ chứng minh ba sổ đều không trùng.

## 7. Chọn cửa nhận đơn và cửa giao hàng

Ba trạng thái tiền có ý nghĩa vì chúng được dùng trong quyết định nghiệp vụ. Không có một cửa mặc định đúng cho mọi nhà bán.

### 7.1. Ba mô hình tham chiếu

| Mô hình | Cửa nhận đơn giả định | Cửa cho thực hiện hàng giả định | Rủi ro cần đặc tả |
| --- | --- | --- | --- |
| Nhận sau thu | Đủ hàng/giá/ưu đãi và có khoản thu thành công cần thiết | Có thể còn kiểm tra chống gian lận và khả năng thực hiện | Tiền đến nhưng hàng không còn, phải phục hồi hoặc hoàn theo chính sách |
| Nhận sau quyền thu | Đủ hàng và quyền thu phù hợp, dù chưa thu | Thu theo mốc trước bàn giao hoặc theo từng phần | Quyền hết hiệu lực trước khi thu, thu bị từ chối, giao thiếu tiền |
| COD hoặc trả sau được cho phép | Đủ điều kiện thương mại và phương thức đủ tư cách | Có điều kiện thu hộ hoặc công nợ riêng | Giao thành công chưa chứng minh tiền về nhà bán; không tạo authorization giả |

Cần chốt rõ với các bên: “đã chấp nhận” có phải lời hứa bảo đảm hàng hay chỉ tiếp nhận yêu cầu? Nếu là tiếp nhận, tên và thông báo cho khách không được làm khách hiểu đã được bảo đảm.

### 7.2. Cửa quyết định phải xét đúng thời điểm

Khi nguồn cấp quyền thu, cửa hàng vẫn phải kiểm tra điều kiện hàng tại điểm chốt theo mô hình. Ảnh tồn lúc khách mở giỏ không bảo vệ sản phẩm cuối. Ngược lại, khi đang có quyền giữ hàng hợp lệ, không được để thông báo thanh toán cũ tự tạo một quyền giữ thứ hai.

Một ca quan trọng:

- An giữ chiếc bình cuối đến mốc H.
- Quyền của An hết hiệu lực và đã được giải phóng hợp lệ.
- Bình nhận được quyền mới đối với chiếc bình.
- Thông báo thu thành công của An đến sau.

Khoản thu là sự thật tiền cần ghi nhận, nhưng không trao lại chiếc bình đã cam kết cho Bình. Theo chính sách ca, nhà bán dừng lần mua An và xử lý hoàn; nếu có nguồn mới cùng phương án được khách chấp thuận, phục hồi là một quyết định khác có kiểm tra và bằng chứng riêng. Không lấy mốc tiền trong thông báo làm quyền ghi đè nguồn hàng hiện tại.

## 8. Ví dụ hoàn chỉnh: một quyền thu, hai khoản thu và một lần trả hàng

### 8.1. Dữ kiện và giả định

Nhà bán chọn mô hình nhận đơn khi đủ quyền hàng và quyền thu. Phương thức giả định **hỗ trợ nhiều lần thu trên cùng một quyền**, có thông tin hạn mức đang xử lý; mọi thao tác trong ca diễn ra khi quyền còn hiệu lực. Nếu phương thức thật không hỗ trợ, không được sao chép lịch thu này.

Đơn O-2401 có:

| Dòng/thành phần | Dữ kiện gốc | Giảm đã phân bổ | Giá trị phải trả |
| --- | --- | --- | --- |
| L1: áo | 2 × 300.000 = 600.000 | 60.000 | 540.000, mỗi áo 270.000 |
| L2: bình | 1 × 200.000 = 200.000 | 20.000 | 180.000 |
| Phí giao | Một phí cho toàn đơn | 0 | 30.000 |
| Tổng | 830.000 trước giảm | 80.000 | 750.000 |

Chính sách học tập: không có thuế/phụ phí bổ sung; tách hai lần giao không nhân đôi phí; một áo được trả đủ điều kiện thì hoàn 270.000 theo phân bổ gốc; không hoàn phí giao và không xét lại ưu đãi của phần khách giữ. Bằng chứng nhận trả/chất lượng và giao dịch hoàn được theo dõi riêng.

Lần giao S1 gồm hai áo L1, chỉ bàn giao sau khi CAP-2401-1 được xác nhận thành công. Lần giao S2 gồm bình L2, chỉ bàn giao sau CAP-2401-2 thành công; khoản thu thứ hai cũng gồm phí giao chung 30.000. Ca giả định nhà bán cho phép phân bổ phí vào lần thu thứ hai, không yêu cầu S1 đã thu trước toàn bộ phí. Sau khi S1 và S2 đều giao thành công, khách trả một áo của S1; hồ sơ trả trỏ đúng L1, lượng một và căn cứ thực trả 270.000.

### 8.2. Nhật ký tiền và diễn giải đúng

| Mốc | Sự kiện có bằng chứng | Được cấp quyền | Thu thành công C | Thu đang xử lý CP | Hoàn thành công R | Kết luận |
| --- | --- | --- | --- | --- | --- | --- |
| T0 | Tạo PR-2401 cho PI-2401 | 0 | 0 | 0 | 0 | Mới có yêu cầu trả 750.000 |
| T1 | Khách hoàn thành bước xác nhận | Chưa biết | 0 | 0 | 0 | Không suy từ giao diện rằng đã thu |
| T2 | Nguồn cấp AUTH-2401 = 750.000 | 750.000 | 0 | 0 | 0 | Có quyền thu, chưa có tiền đã thu |
| T3 | Nhà bán chấp nhận đơn với quyền hàng hợp lệ | 750.000 | 0 | 0 | 0 | Cam kết thương mại tồn tại theo mô hình ca |
| T4 | CAP-2401-1 được xác nhận thu thành công cho L1 | 750.000 ban đầu | 540.000 | 0 | 0 | Đã thu một phần; không gọi đã thu đủ |
| T5 | Gửi CAP-2401-2 cho L2 và phí, mất phản hồi | Theo nguồn còn hiệu lực | 540.000 | 210.000 | 0 | Chưa rõ phần thứ hai, không tạo lệnh mới |
| T6 | Nguồn xác nhận CAP-2401-2 thành công | Quyền đã dùng đủ | 750.000 | 0 | 0 | Đã thu đủ theo nghĩa vụ PRICE-1 |
| T7 | Nhận lặp kết quả của CAP-2401-2 | Không thay đổi | 750.000 | 0 | 0 | Không cộng thêm 210.000 |
| T8 | Sau giao đủ, duyệt trả một áo | Không tạo lại quyền thu | 750.000 | 0 | 0 | Phát sinh nghĩa vụ hoàn 270.000, chưa hoàn tiền |
| T9 | RF-2401-1 đang xử lý | Không liên quan quyền thu cũ | 750.000 | 0 | 0 | Thu ròng thực tế vẫn 750.000; đang chờ hoàn 270.000 |
| T10 | RF-2401-1 thành công | Không thay đổi | 750.000 | 0 | 270.000 | Thu ròng 480.000 |

Tại T5, nếu nhân viên thấy “còn thiếu 210.000” rồi tạo CAP-2401-3 độc lập, họ có thể thu trùng khi CAP-2401-2 đã thành công nhưng thông báo chậm. Cách đúng là phục hồi CAP-2401-2 bằng danh tính và bằng chứng hiện có, đồng thời chặn tác động mới cùng phạm vi chưa rõ.

### 8.3. Hồ sơ cuối giải thích được theo dòng

| Phạm vi | Tiền đã thu phân bổ | Tiền hoàn thành công | Thu ròng |
| --- | --- | --- | --- |
| L1, hai áo | 540.000 | 270.000 cho một áo | 270.000 |
| L2, một bình | 180.000 | 0 | 180.000 |
| Phí giao | 30.000 | 0 | 30.000 |
| Toàn đơn | 750.000 | 270.000 | 480.000 |

Số 480.000 bằng áo khách giữ 270.000 + bình 180.000 + phí 30.000. Phần áo trả không được tính theo giá niêm yết 300.000. Thông báo hoàn lặp không làm `R` thành 540.000.

Về hàng, hai lần giao và một lần nhận trả cần giữ nguyên lịch sử: đã giao ba đơn vị, nhận trả một, khách còn giữ hai. Không sửa số “đã giao” xuống hai để phù hợp số đang giữ. Hàng trả có thể chờ kiểm tra hoặc không được bán lại dù nghĩa vụ hoàn đã xác định theo chính sách.

### 8.4. Bốn lựa chọn thiết kế và lý do

1. **Tách PR, AUTH và CAP:** tạo yêu cầu hỗ trợ khởi đầu hành trình; quyền cho biết giới hạn được sử dụng; CAP cung cấp bằng chứng tiền. Gộp chúng sẽ làm “cấp quyền” bị hiểu thành “thu đủ”.
2. **Chốt PRICE-1 và phân bổ:** lần thu thứ hai không chạy lại giỏ theo giá hiện tại. Nhờ vậy tổng vẫn 750.000 và hoàn một áo vẫn giải thích được 270.000.
3. **Giữ hạn mức cho kết quả chưa rõ:** phần CP = 210.000 bảo vệ không thu trùng; số `C` vẫn trung thực ở 540.000 đến khi nguồn xác nhận.
4. **Tách hoàn với giải tỏa quyền:** trả áo sau khi đã thu phát sinh hoàn 270.000. Nếu chưa từng thu phần đó, xử lý sẽ liên quan giảm/giải tỏa quyền chưa dùng chứ không tự ghi một khoản hoàn thành công.

### 8.5. Nhánh độc lập: hủy bình trước lần thu thứ hai

Nhánh này thay T5 trở đi, không cộng vào ca chính. Giả sử nhà bán chấp thuận hủy bình khi chưa gửi CAP-2401-2. Khách vẫn phải trả hai áo và phí giao 30.000 theo chính sách ca.

- Nghĩa vụ mới: 540.000 + 30.000 = 570.000.
- Đã thu: 540.000.
- Cần thực hiện thu thêm hợp lệ: 30.000 cho phí giao, không phải 210.000.
- Phần quyền ban đầu không cần dùng: 180.000 của bình, được xử lý giải tỏa/hủy theo hợp đồng phương thức.
- Nếu chưa thu bình, không ghi đã hoàn 180.000 cho khách. Cần nói đúng rằng cửa hàng không thu phần đó và đã yêu cầu hoặc xác nhận giải tỏa quyền theo trạng thái thực tế.

Nếu CAP-2401-2 đã ở trạng thái chưa rõ, không được áp dụng ngay kết luận “bình chưa thu”. Phải đối chiếu CAP-2401-2 trước, rồi chọn xử lý phần đã thu hoặc chưa thu đúng bằng chứng. Quyết định hủy thương mại không làm kết quả tài chính biến mất.

## 9. Xử lý ngoại lệ mà không đảo lộn sự thật tiền

### 9.1. Quyền thu thành công nhưng thu thất bại

Cấp quyền không bảo đảm mọi lệnh thu sau đó sẽ thành công. Khi có kết quả thất bại cuối:

- Ghi thất bại trên đúng yêu cầu/lần thử.
- Không tăng tổng thu.
- Kiểm tra quyền còn dùng được hay đã hết theo nguồn.
- Quyết định tiếp tục, xin khách chọn phương thức khác hoặc dừng theo điều kiện nhận đơn và giao hàng.
- Nếu đã chấp nhận đơn, giữ một ngoại lệ thực hiện rõ ràng; không âm thầm đổi lịch sử chấp nhận thành chưa từng có đơn.

Nếu chỉ là mất phản hồi, chưa được nhảy sang nhánh thất bại cuối. Cần thời hạn và người chịu trách nhiệm đối soát; hết thời gian chờ trên giao diện không phải bằng chứng khoản thu thất bại.

### 9.2. Có khoản thu nhưng chưa có đơn được chấp nhận

Có thể xảy ra khi thu và nhận đơn không chung một cửa quyết định. Ghi nhận khoản thu đúng lần mua trước, sau đó xác định có thể chấp nhận/phục hồi đơn hay phải xử lý hoàn.

Không tự tạo đơn có hàng không còn để “đỡ treo tiền”. Không được bỏ khoản thu khỏi sổ chỉ vì không tìm thấy mã đơn. Mã ý định mua và tham chiếu nguồn giúp đưa khoản tiền vào hồ sơ ngoại lệ có người xử lý.

### 9.3. Hai khoản thu thật cho cùng nghĩa vụ

Phải phân biệt hai tình huống:

- **Một khoản thu, nhiều thông báo:** chỉ ghi một khoản thu, lưu các bằng chứng nhận tin khi cần.
- **Hai giao dịch nguồn thành công:** ghi đúng hai giao dịch và số tiền thực tế, đánh dấu thu thừa/vi phạm bất biến, xử lý phần dư theo quy trình có quyền.

Nếu hai khoản thực sự đã thu 750.000 mỗi khoản, tổng thực tế là 1.500.000 chứ không phải 750.000. Không xóa giao dịch thứ hai để làm báo cáo đẹp. Có thể giữ nghĩa vụ hợp lệ 750.000 và nghĩa vụ trả lại phần dư 750.000, sau khi đối chiếu danh tính và trạng thái.

### 9.4. Kết quả đến sai thứ tự

Một thông báo “đang xử lý” đến sau “thu thành công” không tự làm lùi giao dịch về chờ. Tuy nhiên, điều này không cho phép bỏ mọi sự kiện đến sau. Một đính chính có thẩm quyền, giao dịch đảo, tranh chấp hoặc kết quả đối soát có thể mang ý nghĩa mới cần xử lý riêng.

Quy tắc nên xét đúng giao dịch, loại sự kiện, phiên bản và quan hệ nhân quả. Không dùng “bản tin nào nhận sau thì thắng”, cũng không dùng “đã thành công thì bỏ mọi bản tin sau”.

### 9.5. Hủy và hoàn đang cạnh tranh với thu

Nếu nhà bán nhận yêu cầu hủy khi CAP đang xử lý, phải chốt quyết định thương mại và kiểm soát tiền theo cùng hồ sơ:

1. Xác định phần hủy và điều kiện còn cho hủy.
2. Ngăn tạo thao tác thu mới vượt nghĩa vụ mới nếu được phép.
3. Không giả định CAP đang xử lý đã bị hủy chỉ vì giao diện ghi hủy đơn.
4. Xác minh kết quả CAP.
5. Nếu thu thành công, xử lý nghĩa vụ hoàn hợp lệ; nếu không thu và quyền được giải tỏa, không tạo hoàn tiền giả.

Lịch sử phải chứng minh được vì sao khách thấy tiền bị giữ hoặc bị ghi nợ trong khi đơn đã được chấp thuận hủy.

## 10. Đặc tả màn hình và thông báo theo bằng chứng

### 10.1. Thông tin cho khách

| Bằng chứng đã có | Cách diễn đạt tham chiếu | Không nên nói |
| --- | --- | --- |
| Yêu cầu vừa tạo, còn bước khách | “Tiếp tục bước thanh toán cho lần mua này” | “Đã thanh toán thành công” |
| Đã cấp quyền, chưa thu | “Phương thức đã chấp thuận khoản tiền; cửa hàng chưa ghi nhận thu” theo khả năng diễn giải của phương thức | “Cửa hàng đã nhận đủ tiền” |
| Lệnh thu chưa rõ | “Đang xác minh kết quả. Vui lòng xem lại lần mua hiện tại, chưa tạo thanh toán mới” | “Thất bại, hãy trả lại ngay” |
| Thu thành công, đơn chờ xác nhận | “Đã ghi nhận khoản trả; đơn đang được xác nhận” | “Đã bảo đảm hàng” nếu chưa có cam kết |
| Duyệt hoàn nhưng giao dịch chưa thành công | “Đã chấp thuận hoàn, đang xử lý” | “Tiền đã về tài khoản” |
| Đã yêu cầu giải tỏa quyền chưa dùng | Nêu đúng bước yêu cầu/xác nhận và giới hạn thông tin về hiển thị tại nguồn | Cam kết thời điểm số dư khả dụng thay đổi khi chưa có căn cứ |

Thông điệp cần được điều chỉnh theo phương thức và ngôn ngữ sản phẩm. Không dùng từ “tạm giữ” cho một giao dịch chuyển khoản đã nhận thực tế, hoặc “hoàn tiền” cho mọi trường hợp ngân hàng bỏ hiển thị một khoản đang chờ.

### 10.2. Thông tin cho nhân viên

Màn hình vận hành nên hiển thị tách:

- Nghĩa vụ hiện tại và phiên bản giá.
- Tổng quyền thu còn hiệu lực, gắn từng nguồn; không cộng quyền của cùng một nghĩa vụ nhiều lần để kết luận khả năng trả.
- Đã thu, thu đang chờ/chưa rõ, hoàn thành công, hoàn đang xử lý.
- Phần tiền chưa ghép được đơn hoặc phân bổ.
- Nút thao tác theo quyền và trạng thái: truy vấn/đối soát, tiếp tục bước cũ, đề nghị thu mới, giải tỏa hoặc hoàn.
- Bằng chứng nào cho phép thao tác và cảnh báo khi kết quả cũ chưa rõ.

Quyền bấm nút không được chỉ dựa trên việc nhân viên có vai trò tài chính. Còn phải kiểm tra đúng đơn, đúng phần nghĩa vụ, nguồn tiền và việc có thao tác cạnh tranh đang xử lý hay không.

### 10.3. Giới hạn dữ liệu cần lưu và xuất

Hồ sơ đơn cần tham chiếu an toàn đủ để đối chiếu, không cần số thẻ đầy đủ, mã bảo mật, mật khẩu, mã xác thực một lần hoặc dữ liệu truy cập tài khoản ngân hàng. Báo cáo vận hành không mặc nhiên chứa mọi thông tin thanh toán.

Người kho cần biết cửa cho thực hiện đã mở hay chưa và phạm vi hàng nào được phép, không nhất thiết phải xem chi tiết nguồn tiền. Nhân viên hỗ trợ cần giải thích trạng thái mà không yêu cầu khách cung cấp thông tin xác thực bí mật để “kiểm tra tiền”.

## 11. Tiêu chí nghiệm thu theo tình huống

Các tiêu chí dưới đây áp dụng theo giả định của từng ca, không thay hợp đồng thực tế của phương thức.

| Mã | Cho trước | Khi | Thì |
| --- | --- | --- | --- |
| AC01 | Nghĩa vụ 750.000 và chưa có kết quả tiền | Tạo yêu cầu trả tiền thành công | Có mã yêu cầu; đã thu vẫn 0 |
| AC02 | Khách quay về từ trang thanh toán nhưng nguồn chưa xác nhận | Mở trang đơn | Không tự ghi 750.000 đã thu từ đường dẫn quay về |
| AC03 | Quyền thu 750.000 được cấp | Chưa có giao dịch thu thành công | Hiển thị quyền riêng; tổng thu bằng 0 |
| AC04 | Đã thu 540.000, lệnh 210.000 chưa rõ | Khách hoặc nhân viên yêu cầu thử lại | Phục hồi đúng thao tác; không tạo lệnh thu độc lập cùng phạm vi |
| AC05 | CAP-2 thành công 210.000 đã được ghi | Nhận một thông báo khác cũng mô tả CAP-2 | Tổng thu vẫn 750.000 |
| AC06 | Một lần thử thất bại và một lần khác đã thu 750.000 | Tổng hợp tiền của đơn | Không để thất bại của một lần thử làm mất khoản thu thật |
| AC07 | Đơn nhận theo quyền thu, quyền đã hết trước khi thu | Đề nghị thực hiện giao | Kiểm tra điều kiện tiền và mở ngoại lệ/luồng tiếp theo, không giả định đã thu |
| AC08 | Hết quyền giữ hàng, bình cuối đã thuộc người khác | Xác nhận thu muộn đến | Ghi tiền và xử lý phục hồi/hoàn theo chính sách; không chiếm lại hàng |
| AC09 | Phần bình 180.000 chưa từng thu, được hủy hợp lệ | Giải tỏa phần quyền chưa dùng | Không tăng số hoàn thành công thêm 180.000 |
| AC10 | Đã thu đủ và duyệt trả một áo 270.000 | Khoản hoàn đang xử lý | Đã hoàn vẫn 0, chờ hoàn 270.000; không báo tiền đã về khách |
| AC11 | RF-1 thành công 270.000 | Nhận lặp kết quả hoàn | Thu ròng vẫn 480.000 |
| AC12 | Hai khoản thu nguồn khác nhau cùng 750.000 đều thành công | Đối soát đơn | Ghi đúng tổng 1.500.000 và ngoại lệ thu thừa, không gộp thành một |
| AC13 | Đơn COD đã giao nhưng thiếu bằng chứng thu hộ được chấp nhận | Tổng hợp trạng thái tiền | Không tự suy đã thu từ giao thành công |
| AC14 | Thu hộ đã được xác nhận nhưng đối tác chưa chi trả | Khách xem nghĩa vụ và kế toán đối soát | Không bắt khách trả lại; theo dõi khoản đối tác phải chuyển riêng |
| AC15 | Nghĩa vụ 750.000, chuyển khoản xác minh 700.000 | Ghép tiền vào đơn | Ghi nhận 700.000 và phần thiếu theo chính sách, không sửa số nhận |
| AC16 | CAP thành công rồi nhận bản tin xử lý cũ | Cập nhật trạng thái | Không làm lùi kết quả; vẫn có luồng cho đính chính có căn cứ |

Khi bàn giao kiểm thử, phải chỉ rõ nguồn bằng chứng và số dư ở từng mốc, không chỉ cung cấp danh sách tên trạng thái. Bộ ca có cả “chưa rõ” giúp phát hiện lỗi thu trùng mà đường đi thành công không lộ ra.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả nghiệp vụ | Cách sửa |
| --- | --- | --- |
| Tạo phiên thành công thì đặt đơn là PAID | Đơn có thể được giao khi chưa có tiền hoặc quyền phù hợp | Tách kết quả tạo phiên khỏi giao dịch thu và cửa thực hiện |
| Khách bấm đồng ý nghĩa là ngân hàng đã thu | Nhầm sự đồng ý với kết quả tài chính | Ghi rõ chủ thể, hành động và nguồn xác nhận của từng bước |
| Authorization được cộng vào tổng đã thu | Báo dư tiền, hoàn tiền chưa từng thu hoặc đối soát không khớp | Quyền thu có số dư riêng; chỉ cộng giao dịch thu thành công |
| Mất phản hồi được coi là thất bại cuối | Tạo thêm giao dịch trong khi giao dịch cũ đã thành công | Giữ trạng thái chưa rõ, phục hồi danh tính cũ và chặn tác động độc lập |
| Tổng C còn thiếu nên luôn cho gửi thu mới | Bỏ qua CP đang xử lý hoặc quyền đã hết | Tính dư địa thao tác theo nghĩa vụ, quyền và phần đang xử lý không chồng lấn |
| Nhận mọi thông báo thành công là thêm một khoản thu | Cộng tiền nhiều lần cho cùng giao dịch | Nhận diện giao dịch nguồn và tác động, không chỉ mã thông báo |
| Gộp hai khoản thu thật bằng nhau thành một | Che giấu tiền thừa và làm khách không được trả đúng | Giữ cả hai giao dịch, đánh dấu và xử lý khoản dư có bằng chứng |
| Giải tỏa quyền chưa dùng gọi là hoàn thành công | Khách bị thông báo sai, sổ thu/hoàn lệch | Tách giảm/hủy quyền với hoàn khoản đã thu |
| Đã thu nghĩa là đã về tài khoản nhà bán | Hiểu sai công nợ đối tác, phí và kỳ chi trả | Tách sổ đơn, đối soát và chi trả; không hứa mốc không được xác nhận |
| COD giao thành công luôn là thu thành công | Ghi tiền thiếu căn cứ hoặc đòi khách trả lần hai | Chốt bằng chứng thu hộ và quan hệ công nợ riêng |
| Chạy lại giỏ hiện tại để giải thích tiền cũ | Thu hoặc hoàn sai sau thay giá, đổi mã và tách giao | Liên kết giao dịch với phiên bản cam kết và phân bổ gốc |
| Một nhãn tiền dùng để quyết định mọi quyền | Bỏ qua hàng, hạn mức ưu đãi, quyền khách và ngoại lệ | Mỗi cửa nghiệp vụ nêu đủ điều kiện theo đúng đối tượng và phạm vi |

## Bài thực hành

Các tình huống dưới đây là ca độc lập. Không cộng tiền hoặc lượng giữa các bài.

### Bài 1. Ba thông báo khác ý nghĩa

Đơn dự kiến phải trả 420.000 đồng. Hệ thống ghi ba bằng chứng:

- E1: đã tạo phiên thanh toán thành công, mã PR-A.
- E2: khách hoàn thành bước xác nhận trên trang của phương thức.
- E3: nguồn xác nhận quyền thu AUTH-A là 420.000, chưa có yêu cầu thu nào được gửi.

Yêu cầu:

1. Xác định số tiền đã thu có căn cứ tại mỗi mốc.
2. Viết một câu giải thích cho nhân viên tại E3, không dùng nhãn “đã trả đủ”.
3. Nêu thông tin cần thêm trước khi cho giao nếu chính sách là phải thu thành công trước bàn giao.

<details>
<summary>Tự đối chiếu bài 1</summary>

1. Đã thu có căn cứ tại E1, E2, E3 đều bằng 0. E1 chứng minh tạo phiên, E2 chứng minh bước khách đã thực hiện, E3 chứng minh quyền thu, chưa có giao dịch thu thành công.
2. Có thể viết: “AUTH-A cho phép thu tối đa 420.000 trong điều kiện và thời hạn đã xác nhận; cửa hàng chưa ghi nhận khoản thu thành công.” Cần kiểm tra thêm hạn và trạng thái quyền khi thao tác.
3. Cần lệnh thu hợp lệ, kết quả thành công từ nguồn có thẩm quyền, đối chiếu số tiền/tiền tệ/phạm vi nghĩa vụ và các điều kiện hàng khác của cửa bàn giao. Một phê duyệt nội bộ hoặc đường dẫn quay về không thay bằng chứng đó.

</details>

### Bài 2. Mất phản hồi sau gửi lệnh thu

Đơn B có nghĩa vụ 600.000 đồng, quyền thu 600.000 còn hiệu lực và phương thức cho nhiều lần thu. CAP-B1 thành công 400.000. CAP-B2 được gửi cho 200.000 nhưng mất phản hồi. Hợp đồng ca giữ phần hạn mức tương ứng khi kết quả chưa rõ. Nhân viên đề nghị tạo CAP-B3 mới 200.000 để “thu phần còn thiếu”.

Sau đó nguồn gửi hai bản tin khác mã thông báo, cả hai cùng xác nhận giao dịch SRC-B2 của CAP-B2 thành công 200.000.

Yêu cầu:

1. Ghi C, CP và dư địa tạo lệnh mới ngay sau mất phản hồi.
2. Quyết định có tạo CAP-B3 không và nêu cách phục hồi.
3. Tính tổng thu sau hai bản tin, giải thích danh tính cần dùng.
4. Viết hai tiêu chí kiểm thử bảo vệ khỏi thu lặp.

<details>
<summary>Tự đối chiếu bài 2</summary>

1. C = 400.000; CP = 200.000; dư địa quyền để tạo thao tác thu mới cùng phạm vi bằng 0 theo giả định ca. Khoản thiếu trên nghĩa vụ chưa đồng nghĩa dư địa thực hiện mới.
2. Không tạo CAP-B3 độc lập. Tra cứu/nhận kết quả của CAP-B2 theo hợp đồng và giữ liên kết với SRC-B2; nếu gửi lại được phép thì đó vẫn là cùng thao tác, không phải lần thu mới.
3. Tổng C = 600.000, CP = 0. Hai bản tin khác danh tính truyền nhưng cùng giao dịch tài chính SRC-B2; chỉ một tác động 200.000 được cộng.
4. Cho trước CAP-B2 chưa rõ, khi nhận yêu cầu thu cùng phần, thì không phát sinh CAP-B3 độc lập; cho trước SRC-B2 đã ghi thành công, khi nhận bản tin thứ hai về cùng giao dịch, thì C vẫn 600.000 và chỉ có hai khoản thu nguồn B1/B2 trong sổ.

</details>

### Bài 3. Giải tỏa khác hoàn và thu ròng khác dự kiến

Đơn C có một áo thực trả 240.000 và một túi thực trả 160.000, miễn phí giao; tổng nghĩa vụ ban đầu 400.000. Phương thức giữ rồi thu hỗ trợ thu từng phần. Quyền AUTH-C là 400.000. Đã thu áo 240.000; túi chưa từng có lệnh thu và được chấp thuận hủy. Nguồn xác nhận giải tỏa 160.000 quyền chưa dùng.

Sau khi nhận áo, khách được duyệt trả áo và hoàn đủ 240.000. Giao dịch RF-C đang xử lý, rồi sau đó mới thành công. Không có khoản phí hoặc thu khác.

Yêu cầu:

1. Tính đã thu và đã hoàn sau khi hủy túi.
2. Nêu nghĩa vụ hiện tại của đơn sau hủy, không lấy tổng quyền làm tổng đơn.
3. Tính thu ròng tại lúc RF-C đang xử lý và sau khi thành công.
4. Giải thích vì sao không được báo khách “đã hoàn 400.000”.

<details>
<summary>Tự đối chiếu bài 3</summary>

1. Sau hủy túi: C = 240.000, R = 0. Giải tỏa 160.000 là xử lý quyền chưa dùng, không phải giao dịch hoàn tiền đã thu.
2. Nghĩa vụ sau hủy là 240.000 cho áo. AUTH-C ban đầu 400.000 không còn là căn cứ nói đơn hiện tại phải trả 400.000.
3. Khi RF-C đang xử lý: C = 240.000, R = 0, chờ hoàn 240.000, thu ròng thực tế N = 240.000. Sau thành công: R = 240.000, N = 0. Có thể hiển thị dự kiến sau hoàn bằng 0 nhưng phải đặt đúng nhãn dự kiến.
4. Chỉ có 240.000 từng được thu và được hoàn. Phần 160.000 không thu đã được giải tỏa, có thể thay đổi cách hiển thị khả dụng tại nguồn nhưng không được gộp thành tiền hoàn của cửa hàng.

</details>

### Bài 4. Đặc tả cửa thực hiện cho hai phương thức

Nhà bán có hai đơn độc lập:

- O-D: hai hộp thực trả 180.000 mỗi hộp, phí giao 20.000, tổng 380.000. Khách dùng thẻ giữ rồi thu. AUTH-D được cấp đủ nhưng chưa thu. Quy tắc nhà bán cho nhận đơn khi đủ quyền hàng và quyền thu, chỉ bàn giao sau thu thành công đủ phần sắp giao. Giao toàn đơn một lần.
- O-E: một sách 250.000 và phí giao 25.000, COD tổng 275.000. Đối tác báo đã giao nhưng bản tin chưa có bằng chứng thu hộ được quy định trong hợp đồng. Một ngày sau, bằng chứng thu hộ 275.000 được xác minh. Đối tác chưa chuyển tiền về nhà bán.

Yêu cầu:

1. Lập bảng trạng thái thương mại, tiền và quyền bàn giao cho O-D trước thu và sau thu đủ.
2. Giải thích trạng thái tiền O-E ở hai mốc; phân biệt nghĩa vụ khách với công nợ đối tác.
3. Viết bốn tiêu chí Given–When–Then bao phủ authorization chưa thu, COD thiếu bằng chứng, COD xác minh thu hộ và thông báo thu lặp.
4. Nếu O-D trả lại một hộp sau giao, chính sách giữ phí và hoàn 180.000, nêu số tiền thu ròng sau hoàn thành công; không nhập ca này vào O-E.

<details>
<summary>Tự đối chiếu bài 4</summary>

| Phạm vi | Căn cứ | Tiền đã thu | Kết quả nghiệp vụ |
| --- | --- | --- | --- |
| O-D trước thu | Hàng và AUTH-D hợp lệ | 0 | Có thể đã nhận đơn theo chính sách, chưa được bàn giao toàn đơn |
| O-D sau thu đủ | Giao dịch thu 380.000 thành công đã đối chiếu | 380.000 | Cửa tiền cho bàn giao mở; vẫn phải thỏa điều kiện thực hiện hàng |
| O-E mới báo giao | Thiếu bằng chứng thu hộ theo hợp đồng | Chưa đủ căn cứ ghi thu | Trạng thái giao không thay trạng thái tiền; mở bước xác minh |
| O-E sau xác minh | Thu hộ 275.000 hợp lệ | 275.000 theo quy ước COD của ca | Khách đã đáp ứng nghĩa vụ; đối tác còn khoản phải chuyển về nhà bán |

Bốn tiêu chí tham chiếu:

1. Cho trước O-D chỉ có AUTH-D, khi kho yêu cầu bàn giao, thì cửa tiền chưa mở vì C vẫn 0 dù đơn đã nhận.
2. Cho trước O-E có bằng chứng giao nhưng thiếu bằng chứng thu hộ, khi tổng hợp tiền, thì không tự ghi 275.000 đã thu và có bước đối chiếu rõ.
3. Cho trước bằng chứng thu hộ đã xác minh 275.000, khi đối tác chưa chi trả, thì không yêu cầu khách thanh toán lại; khoản đối tác phải chuyển được theo dõi riêng.
4. Cho trước giao dịch thu O-D đã ghi 380.000, khi nhận thông báo lặp cùng giao dịch, thì C vẫn 380.000, không thành 760.000.

Nhánh trả hàng của O-D: đã thu 380.000, hoàn một hộp 180.000, thu ròng 200.000. Số này bằng hộp khách giữ 180.000 + phí giao 20.000. O-E vẫn là ca COD riêng, không tham gia phép tính.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao việc khách xác nhận thao tác không đủ chứng minh nguồn đã cấp quyền thu hoặc đã thu tiền?
2. Một quyền thu đã hết có làm mất khoản thu thành công trước đó không? Cần phân biệt số dư nào?
3. Vì sao `D − C` còn dương chưa đủ để cho gửi một lệnh thu mới?
4. Giải tỏa quyền chưa dùng khác hoàn một khoản thu thành công ở căn cứ và số tổng nào?
5. Hai thông báo có mã khác nhau nhưng cùng số tiền có đủ để kết luận hai khoản thu không? Vì sao?
6. Một đơn COD đã có bằng chứng thu hộ hợp lệ nhưng nhà bán chưa được chi trả có nên yêu cầu khách trả lại không?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra 1–6</summary>

1. Đó là bằng chứng khách đã làm bước của mình trong phạm vi xác nhận, không phải kết quả từ nguồn tiền. Nguồn có thể còn xử lý hoặc từ chối; cần kết quả có thẩm quyền gắn đúng lần thử, số tiền và tiền tệ để kết luận cấp quyền hay thu.
2. Không. Hết quyền chỉ ngăn dùng phần quyền không còn hiệu lực, không xóa lịch sử tiền đã thu. Phải tách số cấp ban đầu, phần đã dùng thành công, phần đang xử lý, phần giải tỏa/hết hiệu lực và số thực tế còn được phép thu theo hợp đồng.
3. Phần thiếu nghĩa vụ chưa phản ánh lệnh đang xử lý hoặc chưa rõ kết quả, hạn quyền và giới hạn của phương thức. Phải kiểm cả dư địa quyền và phần nghĩa vụ chưa bị thao tác khác chiếm; nếu không, kết quả cũ tới muộn có thể gây thu trùng.
4. Giải tỏa tác động phần quyền chưa thu và không tăng số hoàn thành công `R`. Hoàn cần khoản thu nguồn đã thành công cùng nghĩa vụ trả lại hợp lệ; chỉ khi giao dịch hoàn thành công mới tăng `R` và giảm thu ròng `N = C − R` theo quy ước bài.
5. Chưa đủ. Mã thông báo nhận diện bản tin, còn giao dịch nguồn cùng phạm vi tài khoản/phương thức mới giúp nhận diện khoản thu. Cần đối chiếu tham chiếu nguồn và tác động: nhiều bản tin về một giao dịch chỉ ghi một lần; hai giao dịch thật bằng nhau vẫn phải giữ cả hai và xử lý thu thừa nếu có.
6. Không theo giả định COD của ca. Bằng chứng thu hộ đã đáp ứng nghĩa vụ khách; việc đối tác chưa chuyển về là quan hệ đối soát riêng. Giữ khoản phải thu từ đối tác và bằng chứng liên kết, không biến chậm chi trả thành một nghĩa vụ thanh toán lần hai của khách.

</details>

## Checklist nghiệm thu

- [ ] Mỗi chữ “chấp thuận” chỉ rõ chủ thể, đối tượng và phạm vi được chấp thuận; không gộp đồng ý của khách, quyền thu và chấp nhận đơn.
- [ ] Ánh xạ phương thức chỉ ra bước nào không áp dụng, không tạo authorization giả cho COD hoặc chuyển khoản.
- [ ] Tạo yêu cầu, quay lại trình duyệt và cấp quyền chưa thu đều không tự tăng tổng thu thành công.
- [ ] Yêu cầu và khoản thu liên kết đúng lần mua, phiên bản giá, số tiền, tiền tệ và phần nghĩa vụ; giỏ hiện tại không ghi đè căn cứ cũ.
- [ ] Dư địa gửi thu mới xét riêng quyền còn hiệu lực và lệnh đang xử lý/chưa rõ, không trừ hai lần số nguồn đã trả ròng.
- [ ] Một lần thử thất bại không xóa khoản thu thành công ở lần khác; kết quả chưa rõ có đường phục hồi và người chịu trách nhiệm đối soát.
- [ ] Thông báo lặp cùng giao dịch không tăng tiền; hai giao dịch nguồn thật bằng nhau không bị gộp để che khoản thu thừa.
- [ ] Cửa nhận đơn và cửa bàn giao có điều kiện hàng, ưu đãi và tiền rõ theo từng phần; tiền thu muộn không chiếm lại quyền hàng của người khác.
- [ ] Hủy phần chưa thu xử lý quyền chưa dùng; trả phần đã thu truy được nghĩa vụ hoàn và khoản thu nguồn, không tạo khoản hoàn giả.
- [ ] Ca O-2401 đối chiếu T5 có C = 540.000, CP = 210.000; cuối ca C = 750.000, R = 270.000 và N = 480.000.
- [ ] COD phân biệt bằng chứng thu hộ với chi trả cho nhà bán; thiếu hoặc thừa chuyển khoản giữ đúng số nhận và có hồ sơ xử lý riêng.
- [ ] Màn hình và báo cáo tách tiền thật khỏi dự kiến; chỉ xuất tham chiếu an toàn cần cho vai trò, không lưu hay yêu cầu thông tin xác thực bí mật.

## 12. Bản bàn giao phân tích phải giữ được ba sự thật

Khi kết thúc phân tích, một nhóm sản phẩm cần bàn giao được ít nhất:

1. **Từ điển ý nghĩa:** phân biệt yêu cầu trả tiền, lần thử, sự đồng ý khách, quyền thu, lệnh thu, khoản thu, khoản hoàn và chi trả.
2. **Ánh xạ phương thức:** bước nào áp dụng, bước nào không; nguồn nào có thẩm quyền cho từng kết luận.
3. **Cửa nghiệp vụ:** điều kiện nhận đơn, giữ hàng, bàn giao và kết thúc nghĩa vụ theo chính sách cụ thể.
4. **Sổ và công thức:** số phải trả, đã thu, thu chưa rõ, đã hoàn, hoàn đang xử lý và công nợ đối tác, không trừ/cộng chồng.
5. **Hợp đồng phục hồi:** cùng thao tác được gửi lại ra sao, bao lâu đối soát và ai xử lý khi vẫn chưa rõ; không lấy việc hết phiên trình duyệt làm kết quả tài chính.
6. **Bộ ví dụ đối chiếu:** có một đường đi đầy đủ, một trường hợp quyền chưa thu được giải tỏa, một trường hợp đã thu phải hoàn và một trường hợp thông báo lặp.

Dấu hiệu của tài liệu đúng không phải là có đủ nhiều nhãn trạng thái. Đó là khi người đọc chỉ vào một con số và lần ngược được: yêu cầu nào tạo nó, nguồn nào xác nhận, thuộc nghĩa vụ nào, còn được làm gì, và vì sao gửi lại không làm tiền hoặc quyền hàng phát sinh lần hai.

**Tạo yêu cầu là bắt đầu xử lý. Chấp thuận quyền là được phép trong một phạm vi. Tiền đã thu là kết quả có bằng chứng của giao dịch.** Giữ ba sự thật này độc lập giúp nhà bán không giao nhầm hàng, không thu hoặc hoàn lặp, và giải thích được tình trạng đơn cho khách ngay cả khi mạng, giao diện và nguồn thanh toán không cùng báo kết quả một lúc.

## Tài liệu tham khảo

1. [Stripe — Place a hold on a payment method](https://docs.stripe.com/payments/place-a-hold-on-a-payment-method): Tra sự khác nhau giữa authorization và capture, hạn quyền cùng giới hạn phương thức; không suy rằng mọi phương thức đều hỗ trợ nhiều lần thu như ca O-2401.
2. [Stripe — How Payment Intents and Setup Intents work](https://docs.stripe.com/payments/paymentintents/lifecycle): Tra vòng đời yêu cầu, bước xác thực và kết quả tiền để xây ánh xạ trạng thái; tên đối tượng của nhà cung cấp không thay định nghĩa nghiệp vụ của đơn.
3. [Stripe — Refund and cancel payments](https://docs.stripe.com/refunds): Tra phân biệt hủy giao dịch chưa hoàn tất với hoàn khoản đã thành công, hoàn một phần và giới hạn tiền hoàn theo khoản thu nguồn. Các chính sách giá, giữ phí và quyền trả trong bài là giả định học tập, không phải quy tắc chung từ tài liệu này.
