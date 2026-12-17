# Lập bảng kê thu hộ theo ca, nhân viên, điểm nhận và đối tác

> **Trọng tâm bài học:** Lập bảng kê COD từ các giao dịch tiền đã có căn cứ, rồi tổng hợp nhất quán theo ca, người thu, điểm chịu trách nhiệm và đối tác. **Nguyên tắc cốt lõi:** Nhật ký quét kiện và bằng chứng giao hàng giúp kiểm chứng phạm vi giao nhưng không tự tạo khoản thu; mọi tổng tiền phải truy về giao dịch duy nhất, còn chênh lệch phải được giải trình bằng chứng từ thay vì sửa số cho khớp.

## Mục tiêu học tập

- Phân biệt COD phải thu, COD thực thu thuần, tiền mặt phải nộp và khoản đã chuyển trực tiếp cho đối tác.
- Xác định hạt dữ liệu, khóa chống trùng và bốn chiều phân loại có hiệu lực tại thời điểm thu.
- Tính toán và kiểm tra chéo bảng kê theo ca, nhân viên, điểm nhận và đối tác từ cùng tập chi tiết.
- Thiết kế quy tắc cho giao một phần, cập nhật sai thứ tự và khoản thu mất kết nối đến sau khi chốt ca.
- Viết tiêu chí nghiệm thu về phiên bản bảng kê, bàn giao tiền mặt và xử lý chênh lệch có dấu vết kiểm tra.

Bảng kê thu hộ COD không chỉ trả lời “đã giao bao nhiêu đơn”. Nó phải chỉ ra khoản tiền nào đã được khách trả, ai thu, thuộc điểm nghiệp vụ nào, phải theo dõi cho đối tác nào và tiền đang ở đâu. Cùng một chuyến giao có thể phát sinh giao một phần, nhiều lần thu, trả lại tiền hoặc đồng bộ muộn. Nếu chỉ cộng trường COD trên các vận đơn có trạng thái “đã giao”, bảng kê có thể vừa đếm trùng vừa bỏ sót nghĩa vụ tiền.

Trong phạm vi bài này, bảng kê là sản phẩm nghiệp vụ phục vụ vận hành giao nhận và đối soát. Nó không thay thế chứng từ thu, chứng từ bàn giao tiền, xác nhận thanh toán hoặc sổ kế toán. Các khoản thu, hoàn và điều chỉnh đều phải có thẩm quyền, căn cứ và dấu vết kiểm tra; không được tạo giao dịch giả để làm cho tổng tiền khớp.

## 1. Chốt đúng đối tượng và ý nghĩa của bốn chiều tổng hợp

### 1.1. Không lấy đơn hàng, kiện hàng, vận đơn và lần giao làm cùng một đơn vị

| Đối tượng | Ý nghĩa trong luồng thu hộ | Rủi ro khi dùng sai để cộng tiền |
|---|---|---|
| Đơn hàng | Yêu cầu mua bán của khách với người bán | Một đơn có thể tách thành nhiều vận đơn; cộng toàn bộ COD của đơn ở từng vận đơn sẽ nhân tiền |
| Kiện hàng | Đơn vị đóng gói vật lý được quét và bàn giao | Một vận đơn có nhiều kiện; mỗi lần quét kiện không phải một lần thu |
| Vận đơn | Hồ sơ vận chuyển gắn với phạm vi giao và quy định COD | Số COD yêu cầu không chứng minh số tiền đã thực thu |
| Lần giao | Một lần nhân viên thực hiện giao nhận với người nhận | Lần giao thất bại không tự phát sinh thu; một vận đơn có thể có nhiều lần giao |
| Giao dịch thu hộ | Sự kiện tiền thực tế được xác nhận theo phương thức thu | Đây là hạt dữ liệu để lập dòng tiền trong bảng kê, không phải số lần quét hay số lần giao |

Ví dụ, một vận đơn có hai kiện, cùng được giao trong một lần và khách trả 600.000 đồng bằng một giao dịch. Nhật ký có thể có hai lượt quét kiện, một bằng chứng giao hàng và một biên nhận thu tiền. Bảng kê phải ghi một khoản thu 600.000 đồng, không phải hai khoản 600.000 đồng.

Một vận đơn cũng có thể có hai khoản thu hợp lệ, chẳng hạn thu 200.000 đồng ở lần giao thứ nhất và 150.000 đồng ở lần thứ hai theo chính sách giao một phần đã được duyệt. Khi đó, không thể dùng riêng mã vận đơn làm khóa chống trùng: làm vậy sẽ bỏ mất lần thu sau.

### 1.2. Thống nhất “ca”, “nhân viên”, “điểm nhận” và “đối tác”

Các tên gọi dưới đây là quy ước của ví dụ trong bài. Khi áp dụng, BA phải chốt nghĩa với bộ phận vận hành và tài chính thay vì để người xem tự suy ra từ tên cột.

| Chiều | Quy ước sử dụng | Không được đánh đồng với |
|---|---|---|
| Ca | Ca nghiệp vụ của giao dịch thu, được xác định theo thời điểm phát sinh đã kiểm chứng và quy tắc phân ca | Ca tải dữ liệu lên máy chủ; ca nhân viên nộp tiền; ngày chuyển tiền cho đối tác |
| Nhân viên | Người thực hiện thu tiền của giao dịch | Người giao cuối cùng trên vận đơn hiện tại; thu ngân nhận tiền; người lập bảng kê |
| Điểm nhận | Điểm nghiệp vụ chịu trách nhiệm quản lý khoản thu tại lúc phát sinh, như bưu cục hoặc trạm giao | Địa chỉ người nhận hàng; kho đang giữ kiện; quầy thực tế nhận tiền bàn giao sau đó |
| Đối tác | Chủ thể được theo dõi quyền hưởng khoản COD theo thỏa thuận hợp lệ, thường là người bán hoặc khách hàng gửi hàng | Đơn vị vận chuyển chặng cuối hoặc cổng thanh toán chỉ vì họ tham gia giao dịch |

Nhân viên thu tại nhà khách vẫn có thể thuộc một trạm giao chịu trách nhiệm quản lý khoản thu. Cần giữ riêng `collection_point_id` của khoản thu với `cash_receiving_point_id` trên phiếu nộp tiền. Nếu doanh nghiệp dùng “điểm nhận” để chỉ điểm tiếp nhận hàng ban đầu, hãy đặt tên cột rõ là “điểm nhận hàng gốc” và dùng trường dữ liệu đó nhất quán; không trộn hai nghĩa vào một báo cáo.

Một người có thể thu cho nhiều đối tác, hoặc đổi điểm công tác giữa ngày. Vì vậy, mã điểm và đối tác phải lấy theo thông tin có hiệu lực của từng giao dịch, không lấy duy nhất từ hồ sơ nhân viên hay trạng thái vận đơn ở thời điểm chạy báo cáo. Lưu mã định danh cùng thông tin lịch sử cần thiết để bảng kê đã chốt không đổi chỉ vì đổi tên điểm hoặc điều chuyển người.

### 1.3. Bốn chiều là bốn cách nhìn cùng một tập giao dịch

Từ cùng tập giao dịch hợp lệ có thể lập:

- Tổng theo ca để người phụ trách ca biết khối lượng thu và các khoản chưa xử lý.
- Tổng theo nhân viên trong ca để xác định khoản tiền cần bàn giao và kiểm tra chênh lệch.
- Tổng theo điểm nhận để điểm vận hành quản lý trách nhiệm tiếp nhận tiền.
- Tổng theo đối tác để biết khoản COD đã thu cho từng chủ thể và chuẩn bị đối soát tiếp theo.
- Chi tiết kết hợp ca × nhân viên × điểm nhận × đối tác để truy ngược từng tổng.

Không cộng tổng của bốn báo cáo vào nhau: chúng chứa lại cùng các giao dịch. Mỗi chiều chỉ được có một giá trị phân loại trên một dòng tiền; nếu phải phân bổ cho nhiều đối tác, cần các dòng phân bổ có căn cứ và tổng bằng đúng giao dịch gốc, không sao chép toàn bộ số tiền cho mỗi bên.

## 2. Xác định khoản nào được vào bảng kê

### 2.1. Tách yêu cầu thu, tiền đã thu, tiền đã bàn giao và tiền đã chuyển đối tác

Một chuỗi vận hành điển hình có các mốc khác nhau:

```mermaid
flowchart TD
    A["Xác định COD được phép của phạm vi giao"] --> B["Đối chiếu quét kiện và bằng chứng giao hàng"]
    B --> C["Xác minh khoản khách trả và bên nhận tiền"]
    C --> D{"Đủ căn cứ thu và phân loại?"}
    D -->|Chưa đủ| E["Theo dõi ngoại lệ và người xử lý"]
    E --> C
    D -->|Đủ| F["Ghi giao dịch tiền duy nhất và gán ca gốc"]
    F --> G["Lập bảng kê bốn chiều từ cùng chi tiết"]
    G --> H["Chốt phiên bản theo quyền và quy tắc ngoại lệ"]
    H --> I["Đối chiếu chứng từ bàn giao và nơi đang giữ tiền"]
    I --> J["Đối soát và chuyển tiền đối tác theo thỏa thuận"]
    K["Khoản thu đồng bộ muộn đã được xác minh"] --> L["Duyệt bổ sung liên kết ca và phiên bản gốc"]
    L --> G
```

Bằng chứng giao hàng trả lời hàng nào đã được giao, cho ai và kết quả ra sao. Chứng từ thu và xác nhận thanh toán trả lời khách đã trả bao nhiêu, bằng phương thức nào. Phiếu nộp tiền trả lời tiền mặt đã chuyển từ ai sang ai. Các bằng chứng hỗ trợ lẫn nhau nhưng không thay thế nhau.

Cần phân biệt ít nhất ba nhóm số tiền:

1. **COD phải thu của phạm vi giao:** nghĩa vụ dự kiến theo dữ liệu đã được phép áp dụng.
2. **COD thực thu thuần:** tiền khách thực trả đã xác nhận, trừ tiền thực hoàn cho khách được duyệt trong phạm vi bảng kê.
3. **Tiền mặt cần bàn giao:** phần thực thu thuần do nhân viên đang chịu trách nhiệm tiền mặt, không gồm khoản khách chuyển trực tiếp vào tài khoản của đối tác.

Khoản đã thu chưa đồng nghĩa đã nộp. Khoản đã nộp chưa đồng nghĩa đã chuyển đối tác. Khoản đã chuyển trực tiếp cho đối tác có thể vẫn xuất hiện để giải trình kết quả thu nhưng phải được tách khỏi nghĩa vụ nộp tiền mặt của nhân viên và khỏi khoản cần chuyển lại lần nữa.

### 2.2. Quy tắc chọn giao dịch

Một dòng thu chính thức trong ví dụ phải có:

- Mã giao dịch nghiệp vụ duy nhất và liên kết được tới vận đơn, lần giao hoặc căn cứ thu phù hợp.
- Số tiền, loại tiền, phương thức và bên thực nhận tiền đã xác định.
- Xác nhận thu đạt điều kiện của phương thức đó. Với chuyển khoản, ảnh khách chụp lệnh chuyển không tự động tương đương xác nhận tiền đã vào đúng nơi.
- Ca, người thu, điểm nhận và đối tác có thể giải trình bằng dữ liệu có hiệu lực.
- Trạng thái không bị ghi nhận lặp, không bị hủy nhầm và không nằm trong nhóm đang tranh chấp chưa đủ bằng chứng để xác nhận.

Tùy nguồn, một khoản thu có thể không phát sinh từ một lần giao thành công trọn vẹn. Ví dụ thu hợp lệ cho phần hàng được nhận trong một lần giao một phần. Ngược lại, “giao thành công” mà chưa đủ bằng chứng thu không đủ để tự tạo khoản thu.

Các khoản chờ xác minh phải hiện trong danh sách ngoại lệ kèm số lượng, số tiền dự kiến nếu biết và nguyên nhân. Không âm thầm loại chúng để bảng kê trông như đã đầy đủ. Nếu thiếu đối tác nhưng đã xác nhận có tiền, phải theo dõi khoản chưa phân loại và chặn chốt phạm vi liên quan, không gán cho đối tác mặc định.

### 2.3. Phân tách cấu phần tiền và phương thức

Nếu khách trả cả tiền hàng, phí giao hàng và khoản khác, từng cấu phần phải được gắn chủ thể hưởng và quy tắc thu rõ ràng. Không đưa toàn bộ tiền khách trả vào “COD tiền hàng” nếu chỉ một phần là tiền thu hộ cho người bán.

| Cấu phần | Ý nghĩa | Cách sử dụng |
|---|---|---|
| COD tiền hàng | Khoản thu hộ thuộc phạm vi đối soát COD | Tổng hợp theo đối tác hưởng khoản thu |
| Phí vận chuyển thu từ người nhận | Khoản phí theo thỏa thuận vận chuyển | Theo dõi riêng; không cộng ngầm vào COD tiền hàng |
| Phương thức thu | Tiền mặt, chuyển khoản hoặc phương thức được phép khác | Xác định đường đi của tiền và chứng từ xác nhận |
| Bên nhận tiền | Nhân viên, tài khoản doanh nghiệp, tài khoản đối tác | Xác định ai đang giữ tiền và tránh yêu cầu nộp lại |

Các phép tính sau trong bài chỉ có COD tiền hàng, cùng loại tiền VND; không có phí vận chuyển, thuế, chiết khấu hoặc bù trừ khác. Nếu có nhiều loại tiền, lập tổng riêng từng loại. Không cộng số tiền khác loại tiền vào cùng một tổng hoặc tự quy đổi khi chưa có quy tắc được duyệt.

## 3. Thiết kế dữ liệu đủ để tổng hợp và truy vết

### 3.1. Một dòng tiền có căn cứ thay vì một dòng cho mỗi lượt quét

Nguồn lập bảng kê nên là nhật ký giao dịch tiền đã chuẩn hóa. Nhật ký quét mã và bằng chứng giao hàng dùng để kiểm chứng ngữ cảnh, không được nhân dòng tiền khi ghép dữ liệu một-nhiều.

| Nhóm dữ liệu | Trường tiêu biểu | Mục đích nghiệp vụ |
|---|---|---|
| Định danh | `transaction_id`, `source_system`, `source_event_id` | Xác định giao dịch và phát hiện phát lại cùng sự kiện |
| Liên kết hàng hóa | `order_id`, `waybill_id`, `delivery_attempt_id`, tham chiếu kiện liên quan | Truy lại phạm vi giao mà không lấy số kiện làm số lần thu |
| Số tiền | `amount`, `currency`, `transaction_type`, `payment_method` | Phân biệt thu, hoàn thực tế và cấu phần tiền |
| Trách nhiệm | `collector_id`, `collection_point_id`, `partner_id`, `funds_holder` | Tổng hợp đúng người, điểm, đối tác và nơi đang giữ tiền |
| Thời gian | `occurred_at`, `received_at`, `business_shift_id` | Tách lúc phát sinh với lúc máy chủ nhận; xử lý giao dịch đến muộn |
| Căn cứ | Tham chiếu biên nhận, xác nhận thanh toán, bằng chứng giao hàng, phê duyệt | Kiểm tra tính có thật và thẩm quyền của khoản tiền |
| Quan hệ điều chỉnh | `original_transaction_id`, lý do, người duyệt | Biết giao dịch hoàn hoặc điều chỉnh tác động tới khoản nào |
| Vết lập bảng kê | `statement_id`, phiên bản, kỳ thu gốc, kỳ ghi nhận bổ sung | Giữ lịch sử chốt và không tính một khoản hai lần |

Tên trường chỉ là gợi ý phân tích, không phải yêu cầu chọn một công nghệ cụ thể. Giá trị quan trọng là truy vết được từ tổng tiền về dòng tiền, rồi về căn cứ thu và trách nhiệm giao nhận.

Khi một giao dịch liên quan nhiều kiện, có thể dùng một quan hệ tham chiếu nhiều kiện. Không sao chép số tiền giao dịch lên từng kiện rồi cộng tổng. Tương tự, nhiều ảnh giao hàng hoặc nhiều lượt quét cho một lần giao không tạo thêm quyền ghi nhận tiền.

### 3.2. Giữ tách sổ giao dịch khách trả và sổ bàn giao tiền mặt

Hai tập dữ liệu có hạt khác nhau:

- **Giao dịch thu/hoàn với khách:** chứng minh tiền đã thu hoặc đã trả khách.
- **Giao dịch bàn giao tiền:** chứng minh chuyển trách nhiệm giữ tiền từ nhân viên sang thu ngân, từ điểm này sang điểm khác hoặc sang tài khoản nhận được phép.

Một nhân viên có thể nộp một lần cho nhiều khoản thu. Một khoản thu có thể được nộp qua nhiều phiếu nếu quy trình cho phép. Vì vậy, cần chi tiết phân bổ phiếu nộp cho ca hoặc bảng kê tương ứng. Tổng tiền phân bổ không được vượt số tiền của phiếu; phần chưa phân bổ phải còn nhìn thấy.

Nộp tiền không được tạo thêm dòng “thu COD từ khách”. Chuyển tiền giữa hai điểm cũng không làm tăng tổng COD thực thu toàn mạng lưới. Khi chuyển trách nhiệm giữ tiền, có chứng từ bên giao và xác nhận bên nhận, nhưng chỉ ghi nhận một dòng tiền gốc của khách.

### 3.3. Khóa phân ca và dữ liệu lịch sử

Quy tắc minh họa: ca sáng nhận các giao dịch có thời điểm phát sinh trong khoảng `[08:00, 12:00)` theo múi giờ đã cấu hình. Giao dịch đúng 12:00 thuộc ca kế tiếp. Ca qua nửa đêm cần mã ca và ngày nghiệp vụ rõ ràng, không suy ra chỉ từ ngày trên đồng hồ.

Trong vận hành mất kết nối, `received_at` có thể muộn hơn `occurred_at`. Phân ca không được dựa đơn giản vào giờ nhận dữ liệu. Tuy nhiên, thời gian do thiết bị gửi cũng không mặc nhiên đúng: đồng hồ lệch, người dùng sửa giờ hoặc bằng chứng mâu thuẫn phải vào ngoại lệ để xác minh. Khi đã xác minh, lưu cả thời gian ban đầu, thời gian nghiệp vụ được chấp nhận và căn cứ xử lý.

Việc đổi nhân viên phụ trách vận đơn sau khi đã thu không tự chuyển khoản thu sang người mới. Nếu thực sự chuyển giao tiền, cần nghiệp vụ bàn giao tiền riêng. Nếu sửa người thu do nhập sai, đó là điều chỉnh phân loại có phê duyệt, không phải phát sinh thêm tiền.

## 4. Quy trình lập và chốt bảng kê trong vận hành

### Bước 1: Xác định phạm vi và thời điểm chụp dữ liệu

Người lập chọn ca hoặc khoảng ca, điểm nhận, nhóm nhân viên, đối tác và loại tiền. Hệ thống phải hiển thị rõ:

- Đang xem theo ca phát sinh thu hay ca tiếp nhận tiền bàn giao.
- Dữ liệu đã nhận đến thời điểm nào và còn thiết bị hoặc tuyến chưa đồng bộ hay không.
- Các trạng thái được đưa vào tổng chính thức, cùng số lượng ngoại lệ chưa đưa vào.
- Bảng đang là bản nháp, bản đã chốt hay phiên bản bổ sung của bản nào.

Một bảng kê “đến hết 12:00” nhưng dữ liệu mới nhận đến 11:30 không được thể hiện như đã hoàn tất ca. Nếu chưa biết tổng dữ liệu còn thiếu, phải ghi “chưa xác định”, không hiển thị 0 như thể không còn khoản nào.

### Bước 2: Chuẩn hóa và kiểm tra nguồn

Kiểm tra giao dịch trùng, dữ liệu thiếu, cấu phần tiền, phương thức thanh toán và liên kết với vận đơn/lần giao. Những dòng có thể xác nhận độc lập được giữ lại; nhóm chưa đủ bằng chứng được đánh dấu để xử lý theo quy tắc của doanh nghiệp.

Đặc biệt kiểm tra:

- COD trên đơn, trên vận đơn và trên lần giao có đang dùng cùng phạm vi hay không.
- Có chính sách giao một phần và số COD được phép thu cho phần giao đó hay không.
- Khoản chuyển trực tiếp cho đối tác có bị nhầm thành tiền mặt của nhân viên hay không.
- Giao dịch hoàn có liên kết giao dịch gốc, đã thực hoàn và được phê duyệt hay chỉ là một yêu cầu hoàn.
- Có cùng mã sự kiện nhưng nội dung số tiền khác nhau hay không. Đây là xung đột cần xử lý, không phải bản sao có thể bỏ qua tùy ý.

### Bước 3: Tạo chi tiết và tổng hợp bốn chiều

Mỗi dòng chi tiết cần đủ mã để lần ngược về chứng từ. Từ tập chi tiết đó mới tính các bảng tổng. Đối với một nhóm bất kỳ:

```text
Thu gộp = tổng các khoản khách trả đã xác nhận trong phạm vi
Hoàn thực tế = tổng các khoản đã trả khách được duyệt trong phạm vi
COD thực thu thuần = Thu gộp − Hoàn thực tế

Tiền mặt thuần = Thu tiền mặt − Hoàn tiền mặt hợp lệ
Phi tiền mặt thuần = Thu phi tiền mặt − Hoàn phi tiền mặt hợp lệ
COD thực thu thuần = Tiền mặt thuần + Phi tiền mặt thuần
```

Số tiền thuần âm ở một kỳ không nhất thiết là sai: có thể kỳ này hoàn tiền của khoản thu kỳ trước. Nhưng phải chỉ ra giao dịch gốc, kỳ gốc, nguồn tiền thực hoàn và phạm vi trách nhiệm; không được che giấu bằng cách gộp sang đối tác khác.

Nếu một khoản hoàn được trả bằng phương thức khác khoản thu gốc, phải ghi đúng dòng tiền thực tế và nơi tài trợ khoản hoàn. Khi đó không được suy ra nghĩa vụ tiền mặt chỉ từ phương thức của giao dịch gốc.

### Bước 4: Kiểm tra trách nhiệm tiền mặt và ngoại lệ

Để không lẫn thu mới với số tồn, bảng kiểm soát tiền mặt theo người hoặc điểm nên có ranh giới trách nhiệm rõ ràng. Với một phạm vi được chọn:

```text
Số cần giải trình bằng nộp tiền hoặc tồn cuối được phép
  = Tồn tiền mặt đầu phạm vi đã xác nhận
  + Tiền mặt thuần phát sinh thuộc phạm vi
  + Tiền mặt nhận bàn giao từ phạm vi khác có căn cứ
  − Tiền mặt chuyển sang phạm vi trách nhiệm khác có căn cứ

Chênh lệch kiểm soát
  = Tiền mặt đã nộp được xác nhận + Tồn cuối được phép đã xác nhận
  − Số cần giải trình
```

Các khoản chuyển sang phạm vi trách nhiệm khác ở dòng cuối của công thức đầu không bao gồm các phiếu nộp đang đặt ở vế thực tế của công thức sau. Ví dụ, khi đối chiếu nhân viên, khoản chuyển cho nhân viên khác có thể là chuyển trách nhiệm; phiếu nộp cho thu ngân là chứng từ thực nộp để so sánh. Một chứng từ chỉ được đi vào một vai trò trong phép đối chiếu, không vừa trừ giảm số cần giải trình vừa cộng vào số đã nộp.

Có thể lập sổ tồn riêng và bảng đối chiếu số phải nộp riêng nếu giao diện khó diễn đạt hai góc nhìn. Phạm vi theo điểm cũng cần được tổng hợp lại từ sổ trách nhiệm tương ứng, không cộng máy móc các lượt chuyển nội bộ vì có thể đếm cùng tiền nhiều lần.

Trong ví dụ đơn giản không có tồn đầu, không có nhận/chuyển giữa nhân viên và phải nộp hết, số phải nộp chính là tiền mặt thuần. Khi đó:

```text
Chênh lệch nộp = Tiền mặt đã nộp được xác nhận − Tiền mặt phải nộp
Âm: thiếu so với phạm vi cần nộp
Dương: thừa hoặc phân bổ sai, cần xác minh
```

Một chênh lệch chưa xác minh không phải kết luận gian lận hoặc kết luận ai phải bồi hoàn. Trước hết cần xem dữ liệu thiếu, phiếu nộp chưa xác nhận, phân ca sai, giao dịch đồng bộ muộn và nhầm phương thức thu.

### Bước 5: Chốt có kiểm soát và tiếp nhận bổ sung

Luồng trạng thái tham khảo:

```text
NHÁP → CHỜ XÁC NHẬN → ĐÃ CHỐT
  ↑          |
  └── trả về kèm lý do

ĐÃ CHỐT → đề nghị bổ sung/điều chỉnh → duyệt → PHIÊN BẢN BỔ SUNG
```

Tên trạng thái có thể khác theo hệ thống, nhưng cần phân quyền rõ người lập, người xác nhận khoản thu và người chốt. Không cho người dùng tự sửa trực tiếp tổng tiền của bảng đã chốt.

Chốt bảng kê chứng minh phạm vi dữ liệu đã được xác nhận ở một thời điểm; nó không tự chứng minh tất cả tiền mặt đã nộp hoặc đối tác đã được thanh toán. Trạng thái bảng kê, trạng thái bàn giao tiền và trạng thái thanh toán đối tác cần được theo dõi riêng.

Khi còn ngoại lệ, doanh nghiệp cần quy định chặn chốt toàn bộ hay cho chốt phần đã xác nhận kèm danh sách treo được duyệt. Không để “đã chốt” bị hiểu là không còn gì cần xử lý nếu vẫn còn khoản chưa phân loại hoặc thiết bị chưa đồng bộ. Trong tình huống ở mục 5, cho phép chốt phần đã xác nhận và công khai tuyến chưa đồng bộ; mọi khoản đến muộn đều qua phê duyệt bổ sung.

Bản chốt cần giữ tập giao dịch, tổng tiền, bộ lọc, thời điểm chụp, phiên bản quy tắc và người xác nhận. Giao dịch đến muộn tạo phần bổ sung có liên kết tới ca gốc; không sửa lén bản cũ. Khi xuất “bản mới nhất”, phải phân biệt tổng lũy kế mới với phần tăng/giảm của lần bổ sung để bên nhận không ghi nhận cả hai lần.

## 5. Sản phẩm mẫu: bảng kê hoàn chỉnh cho một ca, hai nhân viên, hai điểm và hai đối tác

### 5.1. Dữ kiện và giả định

Đây là dữ liệu học tập tự chứa, không phản ánh giao dịch thật. Tất cả khoản tiền là COD tiền hàng bằng VND. Ngày nghiệp vụ minh họa là 18/05/2026, múi giờ Việt Nam. Ca S1 từ 08:00 đến trước 12:00.

- NV01 là Mai, NV02 là Nam.
- Điểm A và B là điểm chịu trách nhiệm khoản thu theo định nghĩa ở mục 1.
- Đối tác ĐT-A và ĐT-B là hai chủ khoản COD độc lập.
- Không có tồn đầu ca, không có chuyển tiền giữa nhân viên, không có phí hoặc bù trừ khác.
- Mỗi mã giao dịch sau là duy nhất. Các khoản đều đã có chứng từ đủ điều kiện xác nhận, trừ những bản tin trùng không tạo giao dịch mới.

| Mã | Giờ phát sinh | Vận đơn / lần giao | Người thu | Điểm | Đối tác | Nội dung | Số tiền ghi sổ |
|---|---|---|---|---|---|---|---:|
| T01 | 08:35 | VD101 / L1 | NV01 | A | ĐT-A | Thu tiền mặt | +300.000 |
| T02 | 09:15 | VD102 / L1 | NV01 | A | ĐT-B | Thu tiền mặt cho phần hàng đã giao | +200.000 |
| T03 | 10:05 | VD103 / L1 | NV02 | A | ĐT-A | Khách chuyển trực tiếp tài khoản ĐT-A, đã xác nhận | +450.000 |
| T04 | 10:40 | VD104 / L1 | NV02 | B | ĐT-B | Thu tiền mặt | +150.000 |
| T05 | 11:20 | VD105 / L1 | NV01 | A | ĐT-A | Thu tiền mặt ban đầu | +500.000 |
| T06 | 11:45 | VD105 / L1 | NV01 | A | ĐT-A | Hoàn tiền mặt thực tế 100.000 từ khoản T05, có duyệt | −100.000 |
| T07 | 11:55 | VD106 / L1 | NV02 | B | ĐT-A | Thu tiền mặt khi mất kết nối, đồng bộ lúc 14:10 | +250.000 |

Các dữ kiện bổ sung:

- VD102 có COD cả vận đơn là 350.000 đồng. Phần được phép giao ở L1 có COD 200.000 đồng, được khách nhận và thanh toán. Phần còn lại 150.000 đồng chưa được thu, vẫn chờ xử lý giao nhận; không đưa vào thực thu của ca.
- T06 là hoàn tiền có thật cho phần giá trị được chấp thuận trả lại, không phải sửa giá trị T05 từ 500.000 xuống 400.000. Cần giữ cả thu gộp lẫn hoàn để thấy diễn biến.
- Bản tin T02 được thiết bị gửi lại sau lần gửi đầu, giữ cùng định danh và cùng nội dung. Hệ thống tiếp nhận lại nhưng không tạo khoản thu thứ hai.
- T07 được xác minh thời điểm phát sinh là 11:55 của S1. Ca S1 đã có bản chốt v1 lúc 12:15, nên T07 được duyệt bổ sung bằng v2 lúc 14:20. Không gán T07 thành khoản thu S2 chỉ vì đồng bộ lúc 14:10.
- Tại mốc đối chiếu bàn giao 14:30, phiếu nộp đã xác nhận và phân bổ cho S1 của NV01 là 880.000 đồng, của NV02 là 400.000 đồng. Theo giả định phải nộp hết, không có khoản được phép giữ lại.

### 5.2. Tổng hợp theo nhân viên trong ca S1, bản v2

| Nhân viên | Thu gộp | Hoàn thực tế | Thuần tiền mặt | Thuần chuyển trực tiếp đối tác | COD thực thu thuần |
|---|---:|---:|---:|---:|---:|
| NV01 | 1.000.000 | 100.000 | 900.000 | 0 | 900.000 |
| NV02 | 850.000 | 0 | 400.000 | 450.000 | 850.000 |
| **Tổng** | **1.850.000** | **100.000** | **1.300.000** | **450.000** | **1.750.000** |

T03 vẫn giúp giải trình NV02 đã hoàn thành thu 450.000 đồng cho ĐT-A, nhưng NV02 không cầm khoản đó. Nếu buộc NV02 nộp 850.000 đồng tiền mặt là đã cộng sai phần khách chuyển trực tiếp.

### 5.3. Tổng hợp theo điểm và đối tác từ cùng tập chi tiết

| Điểm nhận | ĐT-A: thực thu thuần | ĐT-B: thực thu thuần | Tổng điểm |
|---|---:|---:|---:|
| A | 1.150.000 | 200.000 | 1.350.000 |
| B | 250.000 | 150.000 | 400.000 |
| **Tổng** | **1.400.000** | **350.000** | **1.750.000** |

Tổng theo đối tác cho biết 1.400.000 đồng thuộc ĐT-A, 350.000 đồng thuộc ĐT-B. Trong 1.400.000 đồng của ĐT-A, 450.000 đồng đã tới thẳng tài khoản đối tác. Phần COD thuần đang đi qua tuyến thu hộ của doanh nghiệp cho ĐT-A là 950.000 đồng, cho ĐT-B là 350.000 đồng, trước khi xem xét các chứng từ chuyển tiền tiếp theo.

Không được gọi ngay 950.000 đồng là “số phải thanh toán cuối cùng cho ĐT-A” nếu chưa kiểm tra số đã chuyển, các kỳ trước và những khoản điều chỉnh hoặc phí được thỏa thuận. Bảng kê thu hộ cung cấp đầu vào, không tự cấp quyền khấu trừ.

### 5.4. Đối chiếu bàn giao tiền mặt

| Nhân viên | Phải nộp tiền mặt của S1 | Đã nộp, đã xác nhận lúc 14:30 | Chênh lệch nộp | Kết luận tại thời điểm đối chiếu |
|---|---:|---:|---:|---|
| NV01 | 900.000 | 880.000 | −20.000 | Chưa khớp 20.000, mở xử lý chênh lệch |
| NV02 | 400.000 | 400.000 | 0 | Khớp phần tiền mặt |
| **Tổng** | **1.300.000** | **1.280.000** | **−20.000** | Còn khoản chưa khớp |

Không giảm T01 hoặc thêm một dòng “hoàn 20.000” để bảng kê NV01 khớp phiếu nộp. Cần giữ nguyên số khách đã trả và kiểm tra phiếu nộp, tiền còn giữ, chứng từ hoàn hoặc sai phân bổ nếu có.

Bản v1 chưa có T07 ghi nhận COD thuần 1.500.000 đồng, trong đó tiền mặt thuần 1.050.000 đồng và chuyển trực tiếp 450.000 đồng. Bản v2 có phần tăng thêm 250.000 đồng, đưa tổng lũy kế lên 1.750.000 đồng. Gói bổ sung phải chỉ rõ “tăng thêm 250.000” và “tổng mới 1.750.000”; bên nhận không được cộng v1 với toàn bộ v2 thành 3.250.000 đồng.

### 5.5. Gói bảng kê đầu ra và quyết định thiết kế

Gói đầu ra để người phụ trách ca duyệt gồm: mã `BK-S1-18052026`, bản v2 bổ sung từ v1, ngày nghiệp vụ 18/05/2026, ca S1 `[08:00, 12:00)`, múi giờ Việt Nam, loại tiền VND; thời điểm duyệt v2 là 14:20, mốc đối chiếu phiếu nộp là 14:30. Phạm vi là NV01/NV02, điểm A/B và ĐT-A/ĐT-B. Đây là bản chốt phần thu đã xác nhận, **không phải xác nhận đã bàn giao đủ tiền mặt**. Vai trò lập là phụ trách ca; vai trò duyệt là kiểm soát COD được phân quyền. Khi triển khai thật phải lưu định danh người thực hiện và tham chiếu chứng từ, không dùng tên vai trò thay cho vết phê duyệt.

Chi tiết giao dịch là T01–T07 tại mục 5.1; bảng kết hợp dưới đây là đầu ra tổng hợp, không thay thế các dòng chứng từ đó:

| Ca | Nhân viên | Điểm nhận | Đối tác | Thuần tiền mặt | Thuần chuyển trực tiếp | COD thuần |
|---|---|---|---|---:|---:|---:|
| S1 | NV01 | A | ĐT-A | 700.000 | 0 | 700.000 |
| S1 | NV01 | A | ĐT-B | 200.000 | 0 | 200.000 |
| S1 | NV02 | A | ĐT-A | 0 | 450.000 | 450.000 |
| S1 | NV02 | B | ĐT-A | 250.000 | 0 | 250.000 |
| S1 | NV02 | B | ĐT-B | 150.000 | 0 | 150.000 |
| **Tổng** | | | | **1.300.000** | **450.000** | **1.750.000** |

Các kết quả phải đi kèm bảng kê: T02 chỉ có một hiệu lực dù nhận bản tin lặp; VD102 còn 150.000 chưa thu; T07 thuộc S1 và phần bổ sung là 250.000; NV01 có ngoại lệ nộp thiếu 20.000 tại 14:30. Khoản thiếu được giao cho kiểm soát COD phối hợp NV01 và thu ngân kiểm tra chứng từ; hạn xử lý tuân theo quy định nội bộ đã duyệt, không suy ra nguyên nhân hoặc nghĩa vụ bồi hoàn chỉ từ số chênh lệch.

Ba quyết định thiết kế chính:

1. **Hạt là giao dịch tiền, không phải kiện hay vận đơn.** Nhờ vậy bản tin gửi lại của T02 không nhân tiền, nhưng một lần thu thật mới của VD102 vẫn có thể được nhận bằng định danh giao dịch mới và căn cứ riêng.
2. **Giữ phương thức và nơi nhận tiền trong chi tiết.** T03 vẫn nằm trong tổng COD cho ĐT-A, song được loại khỏi nghĩa vụ tiền mặt của NV02 và không chuyển cho đối tác lần nữa.
3. **Giữ ca gốc và phiên bản chốt tách khỏi thời điểm đồng bộ.** T07 đến muộn tạo v2 có phần tăng 250.000, không ghi đè v1 và không làm sai trách nhiệm ca S2. Ngoại lệ thiếu tiền mặt không được biến thành một giao dịch hoàn giả.

Luồng đầu-cuối là: đối chiếu hàng giao và chứng từ thu → nhận giao dịch duy nhất → tổng hợp theo bốn chiều → chốt v1 có công khai nguồn chưa đồng bộ → xác minh và duyệt T07 vào v2 → đối chiếu tiền mặt lúc 14:30 → chuyển xử lý khoản 20.000 chưa khớp. Bộ tiêu chí ở mục 8 kiểm chứng từng điểm chuyển trạng thái và các nhánh biên của gói đầu ra này.

## 6. Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Ghi đủ COD vận đơn dù chỉ giao một phần | Lấy nghĩa vụ toàn vận đơn thay cho khoản đã trả; VD102 bị ghi 350.000 thay vì 200.000 | Liên kết phần hàng được giao, mức COD được duyệt và chứng từ thu; ghi thực thu 200.000, giữ 150.000 chưa thu ở nghĩa vụ còn lại |
| Mỗi lượt quét hoặc bản tin gửi lại tạo thêm tiền; hoặc loại mọi lần thu sau vì trùng vận đơn | Dùng hạt kiện hoặc khóa vận đơn cho giao dịch tiền; vừa có thể đếm trùng vừa có thể mất lần thu thật | Quét lặp không đổi tổng; cùng khóa giao dịch và cùng nội dung chỉ có một hiệu lực, vẫn lưu lần nhận lại. Hai khoản thu thật trên cùng vận đơn phải có định danh và căn cứ riêng |
| Tự chọn bản đến sau khi cùng mã sự kiện khác số tiền; hoặc tạo thêm tiền khi kết quả giao đến sau sự kiện thu | Nhầm thứ tự tiếp nhận với thứ tự nghiệp vụ, che mất xung đột dữ liệu | Giữ các sự kiện và bằng chứng, mở ngoại lệ có người xử lý khi nội dung xung đột. Kiểm tra quan hệ thu–giao; kết quả giao đến muộn chỉ bổ sung ngữ cảnh, không nhân khoản thu |
| Đưa khoản đồng bộ muộn vào ca nhận dữ liệu hoặc sửa ngầm bản đã chốt | Mất kết nối làm lệch hai thời điểm; tổng mạng lưới có thể đúng nhưng trách nhiệm ca sai | Xác minh thời điểm thu, giữ ca gốc và bản cũ; lập bổ sung có duyệt. T07 tăng v2 của S1 thêm 250.000, không tạo thu mới ở S2; thời gian chưa đáng tin phải treo xác minh |
| Bảng kê lịch sử tự đổi điểm hoặc người thu theo hồ sơ hiện tại | Lấy phân công mới thay dữ liệu có hiệu lực khi thu; dời sai trách nhiệm giữ tiền | Lưu phân loại lịch sử theo giao dịch. Chuyển tiền thật cần chứng từ bàn giao riêng; sửa phân loại nhập sai cần phê duyệt và phiên bản, không tự dời T04/T07 khỏi B |
| Coi ảnh lệnh chuyển là đã thu hoặc bắt nhân viên nộp lại tiền khách chuyển thẳng đối tác | Không phân biệt xác nhận nhận tiền, phương thức và bên giữ tiền; tạo thiếu giả hoặc chuyển tiền hai lần | Khoản chưa xác nhận nằm ở chờ xác minh, không gán thành tiền mặt. T03 đã xác nhận được tính 450.000 COD nhưng không tăng tiền mặt NV02 phải nộp và không chuyển lại cho ĐT-A |
| Xóa khoản thu khi giao hàng đổi thành thất bại, hoặc xóa thu gốc khi hoàn sau chốt/đã chuyển đối tác | Lấy trạng thái hàng thay dòng tiền; mất lịch sử thu, nguồn hoàn và nghĩa vụ giữa các bên | Mở ngoại lệ hàng–tiền, xác minh thực tế. Chỉ ghi hoàn khi có căn cứ thực hoàn và thẩm quyền; liên kết khoản thu/kỳ gốc, nguồn trả và cách xử lý với đối tác, giữ nguyên lịch sử |
| Tính cả phiếu nộp chưa xác nhận hoặc lấy phiếu ca khác bù vào ca đang kiểm tra | Bỏ điều kiện xác nhận và phân bổ theo phạm vi; che khoản chưa khớp hoặc tính một phiếu nhiều lần | Chỉ cộng phần phiếu được chấp nhận và phân bổ đúng ca; phần chưa phân bổ vẫn hiện. Thiếu 20.000 của NV01 phải mở ngoại lệ chứng từ, không tạo hoàn giả hoặc giảm số thực thu |

Phân biệt hai việc thường bị trộn:

- **Hoàn tiền thực tế:** có dòng tiền trả khách; giữ giao dịch thu gốc và ghi giao dịch hoàn liên kết.
- **Sửa ghi nhận sai:** ví dụ lỡ ghi thu hai lần nhưng khách chỉ trả một lần. Đây là điều chỉnh dữ liệu có kiểm soát, không được giả thành đã hoàn tiền khách nếu không có dòng tiền đó.

Nếu một giao dịch hoàn đến hệ thống trước giao dịch gốc do lệch thứ tự đồng bộ, cần giữ ở trạng thái chờ liên kết hoặc ngoại lệ. Không làm mất sự kiện chỉ vì chưa thấy giao dịch gốc; cũng không tự trừ khỏi một đối tác khác để tổng toàn điểm cân bằng.

## 7. Thông tin cần có trên bản xem và bản xuất

### 7.1. Phần đầu bảng kê

Một bản có thể dùng để đối chiếu cần hiển thị ít nhất:

- Mã bảng kê, phiên bản, trạng thái và tham chiếu bản trước nếu có bổ sung.
- Ca/ngày nghiệp vụ, múi giờ, loại tiền, phạm vi điểm, nhân viên và đối tác.
- Thời điểm lấy dữ liệu, thời điểm chốt, người lập và người xác nhận.
- Định nghĩa điểm nhận, nguyên tắc phân ca và phương thức nào được tính vào từng tổng.
- Số giao dịch hợp lệ, số khoản chờ xác minh, số nguồn/tuyến chưa hoàn tất đồng bộ nếu kiểm soát được.

Ngày thu, ngày nộp tiền và ngày thanh toán đối tác phải là các thông tin riêng. Không đặt chung một cột “ngày đối soát” nếu người dùng không biết đang dùng ngày nào.

### 7.2. Phần chi tiết và phần kiểm soát

Chi tiết nên cho phép đi từ tổng nhóm xuống các giao dịch cấu thành, xem chứng từ theo quyền và quay lại cùng phạm vi lọc. Các cột tiền thu gộp, hoàn, thuần và phương thức cần hiện rõ. Nếu hiển thị hoàn bằng số âm ở dòng chi tiết, phần tổng “Hoàn thực tế” vẫn cần ghi rõ quy ước số dương để tránh trừ hai lần.

Phần kiểm soát cần tách:

1. Thu hộ từ khách: gộp, hoàn, thuần, theo phương thức.
2. Bàn giao tiền mặt: phải nộp, đã nộp được xác nhận, còn giữ được phép, chênh lệch.
3. Ngoại lệ: loại lỗi, số tiền liên quan nếu xác định được, người xử lý, hạn xử lý và trạng thái.
4. Dữ liệu đến muộn hoặc điều chỉnh: giao dịch gốc, phần tăng/giảm và phiên bản chịu tác động.

Bản xuất phải dùng đúng tập dữ liệu của phiên bản được chọn, không lấy tổng từ bản chốt nhưng chi tiết từ dữ liệu đang thay đổi. Nếu giao diện phân trang, số tổng chính thức là tổng toàn phạm vi đã lọc, không phải chỉ tổng trang đang xem. Khi chia tệp theo nhân viên hoặc đối tác, tổng các tệp con không giao nhau phải khớp tổng tệp cha trong cùng phạm vi.

Quyền xem chứng từ cần theo vai trò. Đối tác chỉ xem các khoản thuộc quyền của mình; một nhân viên không mặc nhiên thấy dữ liệu thu hộ của mọi người. Không đưa đầy đủ số điện thoại, tài khoản hoặc ảnh chứng từ nhạy cảm lên mọi bản xuất nếu không cần cho đối soát.

## 8. Tiêu chí nghiệm thu bám luồng kho và giao nhận

Các kiểm tra sau dùng dữ kiện ở mục 5 và những biến thể được mô tả riêng, không cộng dồn biến thể vào bộ số liệu chính.

| Mã | Đầu vào hoặc điều kiện | Kết quả nghiệm thu |
|---|---|---|
| AC01 | Một vận đơn hai kiện, một giao dịch thu 600.000; cả hai kiện đều có lượt quét | Chi tiết tiền chỉ có một khoản 600.000; tổng không tăng do số kiện hoặc số ảnh giao hàng |
| AC02 | T02 đã ghi nhận, cùng bản tin được gửi lại ba lần | Thu gộp vẫn 200.000 cho T02; lưu được dấu vết nhận lặp, không tạo khoản thu mới |
| AC03 | Một giao dịch hợp lệ thứ hai 150.000 phát sinh ở lần giao sau của VD102 | Ghi nhận riêng đúng ca mới; tổng thực thu lũy kế của VD102 là 350.000, không loại vì trùng vận đơn |
| AC04 | Chỉ có T02 cho phần đã giao của VD102 | Bảng kê ghi 200.000; 150.000 chưa thu nằm ở nghĩa vụ còn lại, không tăng thực thu và không kết luận đã thu đủ |
| AC05 | T03 được xác nhận chuyển trực tiếp cho ĐT-A | COD thực thu có 450.000; nghĩa vụ nộp tiền mặt của NV02 không tăng 450.000; không lập yêu cầu chuyển lại khoản này |
| AC06 | T06 đã được duyệt và thực hoàn 100.000 | VD105 hiện thu gộp 500.000, hoàn 100.000, thuần 400.000; T05 vẫn truy xuất được |
| AC07 | T07 nhận lúc 14:10, ca S1 đã chốt v1, thời điểm phát sinh 11:55 được xác minh | v1 không thay đổi; v2 tăng 250.000; tổng thuần S1 v2 là 1.750.000; không cộng T07 vào thu gốc S2 |
| AC08 | Chưa thể xác minh thời gian thiết bị của một khoản đồng bộ muộn | Khoản đó có ngoại lệ phân ca và số tiền theo dõi; hệ thống không tự kết luận đã khép đủ ca |
| AC09 | Sự kiện thu đến trước thông tin kết quả giao hàng | Khoản có đủ căn cứ thanh toán được theo dõi theo quy tắc xác nhận; thiếu bằng chứng bắt buộc được treo rõ; khi kết quả giao đến không sinh thêm tiền |
| AC10 | Chạy các nhóm tổng trên bản S1 v2 | Tổng theo nhân viên, theo điểm và theo đối tác đều bằng 1.750.000 trong cùng loại tiền; tiền mặt thuần là 1.300.000 |
| AC11 | Phiếu nộp đã xác nhận của NV01 là 880.000 cho S1 | Hiện thiếu 20.000 so với phải nộp 900.000; mở ngoại lệ, không tự giảm khoản thu hoặc tạo khoản hoàn giả |
| AC12 | Đổi hồ sơ NV02 sang điểm A sau ca nhưng T04 và T07 thuộc điểm B tại lúc thu | Bảng kê lịch sử vẫn giữ T04, T07 ở B; nếu sửa phân loại phải có phê duyệt và phiên bản rõ ràng |
| AC13 | Khoản tiền đã xác nhận nhưng thiếu mã đối tác | Có dòng chưa phân loại và cảnh báo; không mất khoản tiền khỏi tổng kiểm soát, không tự gán đối tác và không chốt sạch ngoại lệ |
| AC14 | Xuất lại cùng bản chốt sau khi có dữ liệu bổ sung | Bản cũ giữ nguyên nội dung; bản mới ghi đúng phiên bản, phần tăng/giảm và tổng mới; chi tiết khớp tổng của từng bản |

Ngoài kết quả tiền, cần kiểm tra quyền và trách nhiệm: ai có thể đề nghị sửa, ai được duyệt, bằng chứng nào bắt buộc và ai tiếp nhận ngoại lệ. Mỗi khoản chưa khớp phải có người xử lý, không chỉ có một biểu tượng cảnh báo không ai phụ trách.

## Bài thực hành

Mỗi bài dưới đây là một bộ dữ liệu độc lập, không cộng vào tình huống mục 5 hoặc bài khác. Tất cả số tiền là VND, chỉ có COD tiền hàng, không có phí và bù trừ; khoản thu/hoàn đều đã có chứng từ hợp lệ trừ khi đề nêu khác. Không có tồn đầu, chuyển trách nhiệm tiền mặt hoặc tiền được phép giữ lại; nhân viên phải nộp hết tiền mặt thuần.

1. **Cơ bản: lập một dòng nhóm bốn chiều.** Ca S-A từ 08:00 đến trước 12:00, nhân viên E1, điểm P1, đối tác ĐT-X. Lúc 09:00 thu tiền mặt 120.000; 10:00 khách chuyển thẳng ĐT-X 80.000 và bên nhận đã xác nhận; 11:00 hoàn thực tế 20.000 tiền mặt từ khoản thu 09:00, có duyệt và liên kết giao dịch gốc. Đầu ra: một dòng ca × nhân viên × điểm × đối tác gồm thu gộp, hoàn, tiền mặt thuần, chuyển trực tiếp thuần, COD thuần và số tiền mặt phải nộp; giải thích vì sao khoản chuyển trực tiếp không vào số phải nộp.
2. **Biên giao một phần và phát lại.** Vận đơn V21 có hai kiện, COD toàn vận đơn 500.000. Ở lần giao L1 thuộc ca S-B, chính sách cho nhận một phần với COD được duyệt 200.000; người nhận đã trả đủ phần đó bằng tiền mặt cho E2 tại điểm P2, thu hộ ĐT-Y. Sự kiện tiền E21 được gửi ba lần cùng định danh, cùng nội dung; nhật ký có hai lượt quét cùng kiện đã giao. Chưa có thu cho phần còn lại. Đầu ra: số giao dịch tiền có hiệu lực, COD thuần của nhóm S-B/E2/P2/ĐT-Y, COD còn chưa thu và hai tiêu chí Given–When–Then kiểm tra quét lặp cùng phát lại sự kiện tiền.
3. **Nâng cao: hoàn đến trước thu và bổ sung ca đã chốt.** Ca S-C là `[08:00, 12:00)`, bản v1 chốt 12:15 đã có 600.000 thuần tiền mặt cho E3/P3/ĐT-Z. U31 là thu tiền mặt 150.000 phát sinh 11:50 nhưng nhận ở máy chủ 13:10. U32 hoàn thực tế 50.000 từ U31 lúc 11:55, nhận ở máy chủ 13:05; có phê duyệt và bằng chứng trả khách. Cả hai thời điểm phát sinh được kiểm chứng; không khoản nào có trong v1. Đầu ra: cách giữ U32 lúc chưa thấy U31, điều kiện đưa hai khoản vào bản bổ sung, phần tăng/giảm, tổng thuần v2 và ảnh hưởng đến ca kế tiếp. Không sửa v1 hoặc tạo khoản hoàn khác để cân số.
4. **Tổng hợp: bảng kê, bàn giao và phân quyền.** Trong ca N1 `[13:00, 17:00)`, E4/P4 thu tiền mặt 300.000 cho ĐT-A và ghi nhận chuyển trực tiếp 200.000 cho ĐT-B đã được xác nhận. E5/P5 thu tiền mặt 250.000 cho ĐT-A rồi hoàn tiền mặt thực tế 50.000 từ khoản đó, được duyệt. Phiếu nộp đã xác nhận và phân bổ đúng N1: E4 nộp 290.000, E5 nộp 200.000. Đầu ra: bảng nhóm ca × nhân viên × điểm × đối tác; tổng thu gộp/hoàn/thuần và theo phương thức; tổng theo từng nhân viên, điểm, đối tác; chênh lệch tiền mặt từng người. Viết ba tiêu chí Given–When–Then về khoản thiếu, tiền chuyển trực tiếp và quyền xem của ĐT-A.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. Dòng S-A/E1/P1/ĐT-X có thu gộp `120.000 + 80.000 = 200.000`, hoàn 20.000, tiền mặt thuần 100.000, chuyển trực tiếp thuần 80.000, COD thuần 180.000; E1 phải nộp tiền mặt 100.000. Khoản 80.000 đã đến đúng đối tác nên giải trình kết quả thu nhưng không phải tiền E1 đang giữ; yêu cầu nộp lại sẽ tạo nghĩa vụ tiền mặt sai.
2. Chỉ **một** giao dịch tiền E21 có hiệu lực, nhóm S-B/E2/P2/ĐT-Y thuần 200.000 và còn 300.000 chưa thu. Hai lượt quét không làm tăng tiền vì chúng mô tả kiện, còn ba bản tin là ba lần nhận cùng sự kiện tiền, không phải ba lần khách trả. Tiêu chí thứ nhất: **Given** đã có một khoản E21 200.000 và nhật ký quét kiện, **When** nhận thêm lượt quét cùng kiện, **Then** tổng vẫn 200.000 và nhật ký quét có dấu vết. Tiêu chí thứ hai: **Given** E21 đã được xác nhận, **When** nhận lại cùng định danh và nội dung hai lần, **Then** vẫn một khoản 200.000, lưu được lần nhận lặp và nghĩa vụ chưa thu vẫn 300.000.
3. Lúc 13:05, giữ U32 ở chờ liên kết giao dịch gốc, không bỏ sự kiện và không trừ tạm sang nhóm khác. Khi U31 đến, kiểm tra quan hệ U32→U31, chứng từ thu/hoàn, người duyệt, thời điểm nghiệp vụ và việc cả hai chưa có trong v1; sau đó duyệt bổ sung cùng ca S-C. Phần bổ sung có thu 150.000 và hoàn 50.000, tăng thuần 100.000; v2 lũy kế là `600.000 + 150.000 − 50.000 = 700.000`, toàn bộ là tiền mặt. v1 giữ 600.000; ca kế tiếp không nhận 100.000 này như thu của mình vì giờ nhận dữ liệu không quyết định ca thu. Quy trình xử lý phải lưu được cả thời điểm nhận đảo thứ tự và căn cứ xác minh.
4. Bảng nhóm: N1/E4/P4/ĐT-A có tiền mặt thuần 300.000; N1/E4/P4/ĐT-B có chuyển trực tiếp thuần 200.000; N1/E5/P5/ĐT-A có tiền mặt thuần 200.000. Tổng thu gộp 750.000, hoàn 50.000, thuần 700.000 = tiền mặt 500.000 + chuyển trực tiếp 200.000. Theo nhân viên: E4 500.000, E5 200.000; theo điểm: P4 500.000, P5 200.000; theo đối tác: ĐT-A 500.000, ĐT-B 200.000. Ba cách tổng đều ra 700.000 vì dùng cùng tập giao dịch. Chênh lệch E4 = `290.000 − 300.000 = −10.000`; E5 = `200.000 − 200.000 = 0`; không lấy COD thuần 500.000 của E4 làm số tiền mặt phải nộp.

   Ba tiêu chí: **Given** E4 phải nộp 300.000 và đã nộp 290.000 được xác nhận, **When** đối chiếu N1, **Then** hiện thiếu 10.000 và mở ngoại lệ có người xử lý, không giảm khoản thu. **Given** khoản 200.000 đã chuyển thẳng ĐT-B, **When** tính tiền mặt phải nộp và đầu vào chuyển tiền tiếp, **Then** khoản đó không làm tăng tiền mặt E4 phải nộp và không bị chuyển cho ĐT-B lần nữa. **Given** tài khoản chỉ có quyền ĐT-A, **When** xem hoặc xuất bảng kê, **Then** chỉ có chi tiết của ĐT-A với thuần 500.000, không lộ giao dịch, chứng từ hoặc số tổng riêng của ĐT-B.

</details>

## Câu hỏi tự kiểm tra

Dùng đúng dữ kiện ở mục 5, không thêm khoản mới:

1. Tính COD thuần của ĐT-A do NV01 thu. Vì sao không thể lấy tổng COD của tất cả vận đơn liên quan để thay thế?
2. Nếu người lập báo cáo gán T07 vào ca nhận dữ liệu S2, S1 và S2 sẽ sai thế nào so với quy tắc đã chọn?
3. Một báo cáo hiển thị “NV02 còn phải nộp 450.000 đồng” sau khi Nam đã nộp 400.000 đồng. Hãy xác định lỗi logic có khả năng xảy ra từ bộ số liệu.
4. Có nên giảm số COD thuần của NV01 xuống 880.000 đồng để khớp tiền đã nộp không? Cần mở việc gì thay vì sửa tổng?
5. Nếu chỉ gửi toàn bộ v2 mà không ghi rõ thay thế hay bổ sung, bên nhận đã nhận v1 có thể hiểu sai số tiền thế nào?

<details>
<summary>Đáp án gợi ý cho 5 câu hỏi tự kiểm tra</summary>

1. NV01 thuần cho ĐT-A là `300.000 + 500.000 − 100.000 = 700.000` đồng. COD yêu cầu trên vận đơn có thể gồm phần chưa giao hoặc chưa thu; không đại diện cho giao dịch tiền thực tế và không thể hiện hoàn tiền.
2. S1 bị thiếu 250.000 đồng, S2 bị tăng 250.000 đồng dù không phát sinh khoản thu này ở S2. Tổng hai ca có thể vẫn đúng nhưng trách nhiệm theo ca, phiên bản chốt và đối chiếu nhân viên đều sai. Cần bổ sung ca gốc sau xác minh, giữ dấu vết tiếp nhận dữ liệu ở ca sau.
3. Báo cáo có khả năng lấy COD thuần 850.000 trừ tiền mặt đã nộp 400.000, bỏ qua 450.000 đã chuyển trực tiếp đối tác. Tiền mặt phải nộp của NV02 chỉ là 400.000 và đã khớp.
4. Không. COD thuần NV01 vẫn là 900.000 đồng. Mở ngoại lệ 20.000 đồng để kiểm tra chứng từ nộp, phân bổ, tiền thực tế và các căn cứ liên quan; chưa đủ cơ sở để kết luận nguyên nhân hay trách nhiệm bồi hoàn.
5. Nếu cộng v1 1.500.000 với toàn bộ v2 1.750.000, bên nhận sẽ ra 3.250.000 đồng sai. Phải ghi rõ v2 là tổng lũy kế thay thế cho góc nhìn hiện hành, còn khoản bổ sung riêng là 250.000 đồng; mỗi giao dịch chỉ có một hiệu lực tiền.

</details>

## Checklist nghiệm thu

- [ ] Từ một dòng bảng kê truy được mã giao dịch tiền, vận đơn/lần giao và chứng từ thu hoặc hoàn; quét kiện và ảnh giao hàng không nhân dòng tiền.
- [ ] Gửi lại cùng khóa giao dịch và cùng nội dung không làm đổi số giao dịch có hiệu lực; cùng khóa khác số tiền tạo ngoại lệ thay vì tự ghi đè.
- [ ] Hai lần thu thật trên cùng vận đơn được giữ riêng khi có định danh và căn cứ hợp lệ, không bị loại vì chỉ trùng vận đơn.
- [ ] Giao một phần chỉ ghi COD được phép và đã thu cho phần giao; số chưa thu còn hiển thị ở nghĩa vụ còn lại.
- [ ] Mỗi dòng có đúng ca, người thu, điểm chịu trách nhiệm, đối tác và loại tiền theo dữ liệu có hiệu lực; hồ sơ hiện tại không làm đổi bản lịch sử.
- [ ] Thu gộp trừ hoàn bằng COD thuần; tiền mặt thuần cộng phi tiền mặt thuần bằng COD thuần; mọi tổng bốn chiều khớp chi tiết trong cùng phạm vi và phiên bản.
- [ ] Khoản chuyển trực tiếp đối tác có xác nhận nơi nhận tiền, không tính vào tiền mặt nhân viên phải nộp hoặc yêu cầu chuyển lại cho đối tác.
- [ ] Khoản đồng bộ muộn được xác minh thời điểm thu; khoản hoàn đến trước thu được chờ liên kết; bản bổ sung giữ bản cũ, phần tăng/giảm và tổng lũy kế riêng.
- [ ] Chỉ phiếu nộp đã xác nhận, phân bổ đúng ca mới được cộng; một chứng từ không đồng thời giảm nghĩa vụ và tăng số đã nộp trong cùng phép đối chiếu.
- [ ] Mỗi chênh lệch, thiếu đối tác hoặc thiếu bằng chứng đều có số tiền theo dõi nếu biết, người xử lý và quy tắc chặn/chấp nhận chốt; không có thu/hoàn giả để cân số.
- [ ] Bản xem và xuất dùng cùng ảnh chụp dữ liệu, thời điểm và phiên bản; người chỉ được xem một đối tác không nhận dữ liệu hoặc chứng từ của đối tác khác.

## Tổng kết

Một bảng kê tốt giữ được ba mối liên hệ cùng lúc: hàng đã giao trong phạm vi nào, tiền khách thực trả là bao nhiêu và trách nhiệm giữ/chuyển tiền đang thuộc về ai. Khi ba mối liên hệ này được lưu rõ, tổng theo ca, nhân viên, điểm nhận hay đối tác đều là những cách kiểm tra chéo cùng một sự thật nghiệp vụ, thay vì bốn bộ số liệu phải sửa tay cho khớp.

## Tài liệu tham khảo

Các liên kết sau dẫn đến cổng chính thức; dùng tên tài liệu/chuyên mục để tra cứu tại nguồn. Cách phân ca, quyền chốt và thẩm quyền điều chỉnh trong bài là quy tắc minh họa cần được doanh nghiệp thống nhất, không phải quy định mặc định do các chuẩn dưới đây áp đặt.

1. [Tổng công ty Bưu điện Việt Nam (Vietnam Post)](https://vnpost.vn/) – Tra chuyên mục dịch vụ phát hàng thu tiền (COD) để đối chiếu phạm vi thu hộ và hoàn trả tiền; điều kiện áp dụng thực tế phải lấy từ thỏa thuận dịch vụ của đối tác.
2. [GS1 – EPCIS và Core Business Vocabulary](https://www.gs1.org/) – Tra bộ chuẩn EPCIS/CBV về sự kiện truy xuất hàng hóa, thời điểm và địa điểm nghiệp vụ để thiết kế liên kết nhật ký quét, kiện và lần bàn giao; sự kiện hàng hóa không thay thế chứng từ xác nhận khoản thu.
3. [ISO 20022 – Cash Management message definitions](https://www.iso20022.org/) – Tra định nghĩa thông điệp sao kê và thông báo ghi nợ/ghi có, như BankToCustomerStatement và BankToCustomerDebitCreditNotification, để phân tích tham chiếu xác nhận tiền qua ngân hàng khi đối chiếu COD phi tiền mặt; tên trường cụ thể còn phụ thuộc dữ liệu ngân hàng thực tế.
