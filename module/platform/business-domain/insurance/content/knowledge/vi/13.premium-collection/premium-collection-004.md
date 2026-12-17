# Định danh khoản thu bằng hợp đồng, kỳ phí và người nộp

> **Trọng tâm bài học:** định danh đúng khoản thu theo hợp đồng hoặc hồ sơ, nghĩa vụ kỳ phí có phiên bản và người nộp, thay vì ghép theo tên hay số tiền. **Nguyên tắc cốt lõi:** định danh giao dịch tiền, xác minh đích nghiệp vụ và kiểm chứng người nộp là ba việc liên quan nhưng không thay thế nhau; chỉ phân bổ khi điều kiện sản phẩm, kênh thu và thẩm quyền đã được đáp ứng.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt bên mua bảo hiểm, người được bảo hiểm, người thụ hưởng và người nộp tiền.
- Mô tả được một khoản thu bằng mã giao dịch, đích hợp đồng/hồ sơ, nghĩa vụ phí, mục đích và thông tin người nộp.
- Tách dữ liệu gốc, kết quả nhận diện, đề xuất ghép và quyết định phân bổ đã xác minh.
- Xử lý thiếu kỳ phí, nhầm hợp đồng, nộp thay, thu gộp, nộp từng phần, tiền thừa và thông báo giao dịch trùng.
- Đề xuất quy tắc nghiệp vụ, bảng quyết định, dấu vết kiểm toán và tiêu chí nghiệm thu có thể kiểm thử.
- Bàn giao đúng dữ kiện thu phí mà không tự kết luận mọi quyền lợi bảo hiểm đã có hiệu lực.

## 1. Vì sao nhận được tiền vẫn chưa biết kỳ phí nào đã được đóng?

Một sao kê ghi nhận doanh nghiệp bảo hiểm đã nhận 6.000.000 đồng. Nội dung chuyển khoản là “Lan dong phi thang 7”. Trong hệ thống có hai bên mua cùng tên Lan, một người có hai hợp đồng và một hợp đồng vừa thay đổi định kỳ đóng phí. Nếu hệ thống tìm tên gần giống rồi tự đánh dấu kỳ tháng 7 đã thanh toán, tiền có thể bị gắn sai hợp đồng, sai nghĩa vụ hoặc sai mục đích. Sai sót này còn có thể làm phát sinh nhắc phí không đúng, hoàn tiền sai người hoặc cung cấp thông tin không đáng tin cậy cho bộ phận giải quyết quyền lợi.

Bài học này thuộc nghiệp vụ **thu phí bảo hiểm** của BUSINESS_DOMAIN_INSURANCE. Trọng tâm không phải cách kết nối ngân hàng, mà là cách xác định khoản tiền đang phục vụ nghĩa vụ nào trong vòng đời bảo hiểm: hồ sơ yêu cầu bảo hiểm, phát hành hợp đồng, thu phí định kỳ, thay đổi hợp đồng và tái tục. Khi đi sang khâu giải quyết quyền lợi, kết quả thu phí chỉ là một đầu vào; nó không tự thay thế việc xác định hiệu lực và phạm vi bảo hiểm.

Toàn bộ mã, tên người, doanh nghiệp, số tiền, quy tắc và tình huống thực hành trong bài là **dữ liệu giả định để học**, không phải hướng dẫn thanh toán cho một doanh nghiệp cụ thể. Không sử dụng các mã minh họa để chuyển tiền thật. Những quy tắc có nhãn “giả định sản phẩm” cần được xác nhận lại bằng tài liệu sản phẩm và quy trình được phê duyệt khi áp dụng thực tế.

## 2. Sáu đối tượng phải tách riêng trong mô hình nghiệp vụ

### 2.1. Các vai trò con người không đồng nhất

| Vai trò | Ý nghĩa trong phân tích nghiệp vụ | Không được suy ra chỉ từ vai trò này |
| --- | --- | --- |
| Bên mua bảo hiểm | Chủ thể giao kết và thực hiện nghĩa vụ theo hợp đồng, theo thỏa thuận và pháp luật áp dụng | Không nhất thiết là người được bảo hiểm hoặc chủ tài khoản chuyển tiền |
| Người được bảo hiểm | Đối tượng con người có tính mạng, sức khỏe hoặc lợi ích được bảo hiểm trong phạm vi sản phẩm | Không mặc nhiên có quyền đổi đích phân bổ hoặc nhận hoàn tiền |
| Người thụ hưởng | Chủ thể nhận quyền lợi theo chỉ định và điều kiện áp dụng | Không mặc nhiên là người nộp phí hoặc người được tra cứu mọi dữ liệu hợp đồng |
| Người nộp tiền | Cá nhân/tổ chức thực hiện hoặc được ghi nhận thực hiện việc nộp tiền | Không tự trở thành bên mua, người được bảo hiểm hay người thụ hưởng |
| Chủ tài khoản nguồn | Chủ thể đứng tên tài khoản/thẻ/nguồn tiền ghi trên chứng từ | Không luôn đồng nhất với người thao tác hoặc người yêu cầu nộp thay |
| Người yêu cầu tra soát | Chủ thể gửi yêu cầu làm rõ hoặc sửa thông tin | Không tự có thẩm quyền chuyển tiền giữa các hợp đồng |

Ví dụ: hợp đồng `HD-GD-031` do chị Vân làm bên mua, bảo hiểm cho con là Mai, người thụ hưởng theo chỉ định là một chủ thể khác. Anh Bình chuyển tiền từ tài khoản của mình để hỗ trợ chị Vân đóng phí. Hệ thống cần giữ bốn vai trò này riêng. Việc anh Bình nộp tiền không tự sửa thông tin bên mua và cũng không tự cho anh quyền xem hồ sơ sức khỏe của Mai.

Cần xác nhận chính sách chấp nhận người nộp thay, xác minh nguồn tiền và hồ sơ liên quan theo sản phẩm, kênh và quy định tuân thủ áp dụng. Không thiết kế quy tắc “khác tên bên mua thì từ chối mọi khoản thu”, cũng không thiết kế quy tắc “cứ nhận được tiền là chấp nhận mọi người nộp”. Cả hai đều bỏ qua bối cảnh cần kiểm chứng.

### 2.2. Khoản thu, nghĩa vụ phí và phân bổ

| Đối tượng | Câu hỏi nó trả lời | Ví dụ giả định |
| --- | --- | --- |
| Giao dịch nguồn | Kênh thu đã ghi nhận sự kiện tiền nào? | Giao dịch ngân hàng `TX-A001`, 4.000.000 đồng |
| Khoản thu nội bộ | Doanh nghiệp đang theo dõi khoản tiền nhận nào? | `RC-0001`, liên kết `TX-A001` |
| Hồ sơ/hợp đồng đích | Tiền được chỉ định cho quan hệ bảo hiểm nào? | `HD-GD-031`, không phải `HS-0031` |
| Nghĩa vụ phí | Phải đóng khoản gì, cho kỳ nào, theo phiên bản nào? | `OB-031-07`, phí định kỳ quý III |
| Phân bổ khoản thu | Bao nhiêu tiền của khoản thu được áp vào nghĩa vụ nào? | `AL-0001`: 4.000.000 đồng vào `OB-031-07` |
| Số dư chờ xử lý | Phần tiền đã nhận nhưng chưa có đích phân bổ hợp lệ là bao nhiêu? | 1.000.000 đồng chờ xác minh mục đích |

Một khoản thu có thể được phân bổ cho nhiều nghĩa vụ nếu sản phẩm và quy trình cho phép; một nghĩa vụ có thể nhận tiền từ nhiều khoản thu. Vì vậy quan hệ phổ biến cần cân nhắc là **nhiều khoản thu – nhiều nghĩa vụ**, thông qua các dòng phân bổ có mã riêng. Không ép `một số hợp đồng + một số tiền` thành khóa duy nhất của mọi giao dịch.

Trong sản phẩm liên kết đầu tư, thu một khoản tiền còn có thể dẫn đến bước xử lý khác như khấu trừ chi phí hoặc phân bổ vào tài khoản theo điều khoản. Trong bảo hiểm nhóm, một lần chuyển có thể kèm bảng kê nhiều thành viên. Bài học không đồng nhất những bước đó với thu phí định kỳ của ví dụ cá nhân; cần mô hình hóa đúng sản phẩm thay vì dùng một phép ghép cho tất cả.

### 2.3. Năm mệnh đề không thể thay thế nhau

1. **Khách hàng đã yêu cầu thanh toán:** mới có lệnh hoặc phiên khởi tạo.
2. **Kênh thanh toán báo thành công:** có kết quả từ kênh theo ý nghĩa cụ thể của kênh đó.
3. **Doanh nghiệp đã xác nhận khoản thu:** đã đối chiếu theo nguồn và quy trình được công nhận.
4. **Khoản thu đã được phân bổ:** đã xác định đích và ghi nhận số tiền vào nghĩa vụ.
5. **Hợp đồng/quyền lợi đang có hiệu lực:** là kết quả áp dụng điều khoản, trạng thái và mốc thời gian liên quan.

Một biên lai chuyển tiền không thay thế toàn bộ chuỗi trên. Ngược lại, việc dữ liệu phân bổ về chậm cũng không cho phép tự kết luận hợp đồng mất hiệu lực. BA phải làm rõ nguồn quyết định ngày ghi nhận đóng phí và bộ phận chịu trách nhiệm đánh giá hiệu lực.

## 3. Bộ định danh tối thiểu: hợp đồng, kỳ phí, người nộp và dấu vết tiền

### 3.1. Định danh đích trước khi nhìn số tiền

Đích nghiệp vụ cần có loại tham chiếu: hồ sơ yêu cầu bảo hiểm, hợp đồng đã phát hành hoặc một đối tượng khác được sản phẩm cho phép. Hai chuỗi giống nhau ở hai hệ thống chưa chắc chỉ cùng một đối tượng. Cặp `loại tham chiếu + đơn vị phát hành + mã chuẩn` phải tra cứu được đến một bản ghi duy nhất trong phạm vi xác định.

| Nhóm dữ liệu | Thuộc tính gợi ý | Mục đích kiểm chứng |
| --- | --- | --- |
| Phạm vi doanh nghiệp | Mã doanh nghiệp/đơn vị thu, tài khoản nhận, kênh thu | Không gắn khoản tiền ở sai đơn vị hoặc sai tài khoản nhận |
| Đích hợp đồng | Loại tham chiếu, mã hồ sơ, mã hợp đồng, hệ thống quản lý | Phân biệt hồ sơ chờ phát hành với hợp đồng đã có |
| Nghĩa vụ phí | Mã nghĩa vụ, loại phí/mục đích, số thứ tự kỳ, ngày đến hạn | Không dùng một tháng trên nội dung để đoán mọi khoản phải đóng |
| Phiên bản | Phiên bản lịch phí, thay đổi có hiệu lực, thời điểm tra cứu | Tránh áp lịch cũ sau khi có thay đổi định kỳ |
| Phạm vi sản phẩm | Hợp đồng chính, sản phẩm bổ trợ, nhóm/thành viên nếu cần | Không tự chia khoản tổng cho quyền lợi chưa có quy tắc |
| Giá trị | Số tiền gốc, tiền tệ, số tiền được xác nhận, số tiền đã phân bổ | Không âm thầm coi tiền ngoại tệ là đồng Việt Nam |
| Người nộp | Mã chủ thể nếu đã có, tên nguồn, quan hệ khai báo, trạng thái xác minh | Giữ riêng người nộp và bên mua, xác định điều kiện nộp thay |
| Dấu vết nguồn | Mã giao dịch của kênh, ngày giao dịch, nguồn bằng chứng, mã khoản thu | Phát hiện gửi lại và truy được chứng từ gốc |
| Quyết định | Người/hệ thống quyết định, căn cứ, phiên bản quy tắc, thời điểm | Giải thích được vì sao đã ghép và ai được phép sửa |

Danh sách trên là gợi ý thiết kế, không phải yêu cầu thu thập mọi thông tin cá nhân ở mọi kênh. Chỉ yêu cầu dữ liệu cần thiết, đúng căn cứ và phân quyền; không tự thêm giấy tờ định danh đầy đủ vào màn hình cho tất cả nhân viên chỉ để “dễ tìm”.

### 3.2. Kỳ phí không chỉ là tháng/năm

“Kỳ 07/2027” có thể được khách dùng để nói ngày chuyển tiền trong tháng 7, kỳ quý bắt đầu tháng 7, ngày đến hạn trong tháng 7 hoặc khoản nợ cũ được trả trong tháng 7. Phải có trường riêng để phân biệt:

- `due_date`: ngày đến hạn theo lịch phí được áp dụng.
- `installment_id`: mã nghĩa vụ không đổi khi chỉ thay đổi nhãn hiển thị.
- `schedule_version`: phiên bản lịch làm căn cứ.
- `payment_purpose`: phí định kỳ, phí ban đầu, đóng thêm, hoàn trả tạm ứng hoặc mục đích được sản phẩm quy định.
- `coverage_period_hint`: gợi ý kỳ bảo hiểm nếu có; không tự xem đây là ngày bắt đầu hiệu lực.
- `customer_period_text`: nguyên văn kỳ do khách khai báo, tách khỏi kỳ đã xác minh.

Nếu một thay đổi hợp đồng thay thế hoặc hủy nghĩa vụ cũ, phải có liên kết giữa nghĩa vụ cũ và nghĩa vụ mới. Không đổi âm thầm mã kỳ trong lịch sử của các phân bổ đã duyệt. Người tra soát cần biết tại thời điểm quyết định, hệ thống đã sử dụng phiên bản nào.

### 3.3. Người nộp là một dữ kiện cần đối chiếu, không phải khóa hợp đồng

Tên không dấu, tên viết tắt và tên có lỗi ký tự có thể dùng để tìm ứng viên. Chúng không đủ để khẳng định hai người là một. Số điện thoại cũng có thể thay đổi, dùng chung hoặc do người khác nhập. Chỉ định danh theo tập bằng chứng được nghiệp vụ chấp nhận và tránh trình bày kết quả dò tên như kết luận đã xác minh.

Ví dụ, khoản chuyển có tên nguồn “NGUYEN VAN BINH”, nội dung nhắc “VAN HD-GD-031”. Có thể xác định một hợp đồng ứng viên nhờ mã rõ ràng. Chưa thể tự kết luận Bình là bên mua Vân hoặc tự cập nhật hồ sơ chủ thể. Nếu kênh không cung cấp đủ dữ liệu người nộp, ghi “chưa xác minh/không được kênh cung cấp”, không bịa tên từ chủ hợp đồng để lấp trường bắt buộc.

### 3.4. Mẫu bản ghi phân tích minh họa

```json
{
  "receipt_id": "RC-0001",
  "source": {
    "provider": "BANK_DEMO",
    "receiving_account_ref": "ACCT-INS-DEMO",
    "transaction_id": "TX-A001",
    "currency": "VND",
    "confirmed_amount": 4000000,
    "raw_narration": "HD-GD-031 phi quy 3 2027 Binh nop thay"
  },
  "target": {
    "reference_type": "ISSUED_POLICY",
    "policy_id": "HD-GD-031",
    "obligation_id": "OB-031-07",
    "schedule_version": "SCH-031-V2",
    "purpose": "REGULAR_PREMIUM"
  },
  "payer": {
    "declared_party_id": "PTY-BINH",
    "policyholder_party_id": "PTY-VAN",
    "relationship_status": "VERIFIED_FOR_THIS_PAYMENT"
  },
  "allocation": {
    "allocation_id": "AL-0001",
    "amount": 4000000,
    "status": "APPROVED",
    "evidence_ref": "EV-001"
  }
}
```

Mẫu này không chứa tài khoản thật, không phải hợp đồng API bắt buộc. Nếu dữ liệu đến chưa đủ, phần `target` có thể chỉ là ứng viên chưa được xác minh. Không gắn trạng thái `APPROVED` mặc định vì một bộ phân tích đã nhận ra chuỗi giống số hợp đồng.

## 4. Từ nội dung chuyển khoản đến quyết định phân bổ

### 4.1. Giữ bốn lớp dữ liệu

**Lớp 1: dữ liệu nguồn bất biến.** Lưu nguyên văn nội dung, mã nguồn, nguồn cung cấp, dấu thời gian và tham chiếu chứng từ. Khi chuẩn hóa tên hoặc loại khoảng trắng, không ghi đè dữ liệu gốc. Chứng từ bổ sung có phiên bản và người cung cấp riêng.

**Lớp 2: dữ liệu đã trích xuất.** Bộ phân tích có thể nhận ra mã `HD-GD-031`, số tháng và một tên người. Kết quả phải ghi nguồn, cách trích xuất và trạng thái chưa kiểm chứng. Không khẳng định sự thật nghiệp vụ bằng việc chuỗi khớp định dạng.

**Lớp 3: ứng viên ghép.** Hệ thống tra được một hoặc nhiều hồ sơ/hợp đồng và nghĩa vụ có thể liên quan. Mỗi ứng viên kèm bằng chứng ủng hộ, mâu thuẫn và thông tin thiếu. Điểm tin cậy hỗ trợ xếp hàng xử lý, không tự tạo quyền ghi sổ ngoài quy tắc đã duyệt.

**Lớp 4: quyết định đã xác minh.** Người có thẩm quyền hoặc quy tắc tự động được phê duyệt xác nhận đích, số tiền, người nộp và điều kiện chấp nhận. Dòng phân bổ lưu căn cứ, thời điểm và phiên bản quyết định. Mọi thay đổi sau đó là điều chỉnh có dấu vết, không phải sửa mất lịch sử.

### 4.2. Chuỗi xử lý gợi ý

```mermaid
flowchart TD
    A[Nhận sự kiện từ kênh thu] --> B[Kiểm chứng nguồn và định danh giao dịch]
    B --> C{Là thông báo gửi lại?}
    C -->|Có| D[Liên kết với khoản thu đã có và kiểm tra sai khác]
    C -->|Không| E[Ghi khoản thu cùng dữ liệu gốc]
    E --> F[Trích xuất hợp đồng kỳ phí mục đích người nộp]
    F --> G[Tra ứng viên và phiên bản lịch phí]
    G --> H{Đủ điều kiện ghép duy nhất?}
    H -->|Chưa| I[Chờ xác minh với lý do và chủ sở hữu]
    I --> G
    H -->|Đủ| J[Kiểm tra số dư tiền và nghĩa vụ trong cùng lần xác nhận]
    J --> K{Các điều kiện còn hợp lệ?}
    K -->|Không| I
    K -->|Có| L[Ghi phân bổ và dấu vết quyết định]
    L --> M[Thông báo đúng trạng thái và bàn giao dữ kiện]
```

Đây là luồng nghiệp vụ mẫu. Từng hệ thống có thể tách nhận tiền, đối chiếu và phân bổ thành các bước khác nhau. Điều bắt buộc là không bỏ qua sự phân biệt giữa tiền đã đến, đích đã rõ và nghĩa vụ đã được ghi giảm.

### 4.3. Khi nào có thể ghép tự động?

Một cấu hình giả định chỉ cho ghép tự động khi tất cả điều kiện sau đúng:

1. Nguồn tiền thuộc kênh được chấp nhận, giao dịch được xác nhận theo quy trình của kênh.
2. Khóa giao dịch nguồn không tạo một khoản thu tiền thứ hai cho cùng một sự kiện.
3. Tham chiếu tra ra đúng một hồ sơ/hợp đồng trong phạm vi doanh nghiệp nhận.
4. Mục đích thanh toán được xác định, hợp lệ với loại đối tượng và trạng thái hiện có.
5. Nghĩa vụ hoặc quy tắc chọn nghĩa vụ đã được xác định rõ, không mâu thuẫn với chỉ định hợp lệ của khách.
6. Phiên bản lịch phí còn là căn cứ đúng cho việc phân bổ này.
7. Điều kiện người nộp, kênh, tiền tệ và số tiền đáp ứng quy tắc sản phẩm.
8. Số tiền khả dụng và phần nghĩa vụ còn thiếu được kiểm tra lại tại lúc xác nhận.
9. Không có cờ tra soát, phong tỏa, giao dịch đảo hoặc bằng chứng mâu thuẫn chưa xử lý.
10. Quyết định được ghi nhận đầy đủ, có thể giải thích và điều chỉnh theo thẩm quyền.

Không cần buộc khách gõ mã kỳ nội bộ nếu kênh đã cho chọn một nghĩa vụ cụ thể và truyền tham chiếu được bảo vệ. Nhưng nếu chỉ có số hợp đồng, không được giả định mọi sản phẩm đều phân bổ vào kỳ đến hạn gần nhất. Quy tắc ưu tiên kỳ cũ, kỳ hiện tại hoặc khoản đóng trước phải được nghiệp vụ sản phẩm phê duyệt.

### 4.4. Bảng quyết định những tình huống thường gặp

| Tình huống | Đã xác định được gì? | Cách xử lý nghiệp vụ mẫu | Điều không được tự làm |
| --- | --- | --- | --- |
| Mã hợp đồng hợp lệ, một nghĩa vụ được chỉ định, đủ bằng chứng | Đích duy nhất và nghĩa vụ rõ | Kiểm tra các điều kiện còn lại rồi phân bổ | Bỏ qua kiểm chứng nguồn vì mã hợp đồng đúng |
| Mã hợp đồng hợp lệ, có hai kỳ đang mở, nội dung chỉ ghi “đóng phí” | Biết hợp đồng, chưa chắc biết kỳ | Áp quy tắc ưu tiên đã duyệt nếu đủ điều kiện; nếu không thì chờ làm rõ | Chọn tùy ý kỳ có số tiền bằng khoản chuyển |
| Mã hợp đồng không tồn tại, tên gần giống một bên mua | Chỉ có ứng viên yếu | Chờ tra soát, giữ tiền chưa phân bổ | Tự sửa một chữ số để ghép |
| Số hồ sơ đã được chuyển thành hợp đồng | Có liên hệ hồ sơ–hợp đồng | Tra liên kết chuyển đổi, loại phí và việc ghi nhận trước đó | Tạo thêm một khoản thu khi đổi tham chiếu |
| Tên người nộp khác bên mua | Có khác biệt vai trò | Xác minh theo chính sách nộp thay áp dụng | Đổi bên mua cho trùng người chuyển |
| Nội dung hợp đồng A, phiếu chỉ định hợp lệ nói B | Có bằng chứng mâu thuẫn | Chặn tự động, xác minh và phê duyệt quyết định | Ưu tiên bằng chứng mới nhất chỉ vì đến sau |
| Tiền thu nhiều hơn nghĩa vụ | Có phần dư | Phân bổ phần được phép; giữ dư đúng loại trạng thái | Tự nạp vào quyền lợi bổ trợ hoặc hoàn cho người gọi điện |
| Hai thông báo cùng giao dịch nguồn | Có khả năng gửi lại | So sánh khóa và dữ liệu, liên kết cùng khoản thu | Ghi thu thêm tiền lần nữa |
| Hai giao dịch nguồn khác nhau, cùng tiền và nội dung | Có thể là hai lần nộp thật | Đối chiếu nguồn độc lập; xử lý hai khoản theo thực tế | Xóa một giao dịch chỉ vì trông giống nhau |
| Tiền đến tài khoản không thuộc kênh doanh nghiệp chấp nhận | Chưa chứng minh doanh nghiệp nhận hợp lệ | Điều tra và hướng dẫn theo quy trình được duyệt | Coi ảnh chụp là đã đóng phí cho doanh nghiệp |

## 5. Chọn đúng kỳ phí trong vòng đời hợp đồng

### 5.1. Phí cho hồ sơ yêu cầu bảo hiểm và phí hợp đồng đã phát hành

Một hồ sơ đang thẩm định có thể đã có khoản tiền nộp theo quy trình sản phẩm nhưng chưa có hợp đồng được chấp thuận. Định danh khoản thu khi đó phải giữ loại tham chiếu hồ sơ và mục đích ban đầu. Không vì chưa có mã hợp đồng mà tạo hợp đồng giả; cũng không vì đã nhận tiền mà tự đánh dấu thẩm định hoàn tất.

Khi phát hành hợp đồng, cần quy tắc chuyển liên kết khoản thu đã có sang nghĩa vụ phù hợp, giữ một dấu vết tiền duy nhất. Việc hồ sơ bị từ chối, hủy hoặc cần bổ sung phí dẫn đến các xử lý riêng. Hoàn lại khoản nộp ban đầu cần đúng điều kiện, chủ thể nhận và phê duyệt; không chỉ đổi số hợp đồng trên một dòng đã ghi sổ.

### 5.2. Kỳ quá hạn, kỳ hiện tại và kỳ đóng trước

Giả sử hợp đồng có nghĩa vụ kỳ II còn thiếu 1.000.000 đồng và kỳ III đến hạn 6.000.000 đồng. Người nộp chuyển 6.000.000 đồng ghi rõ kỳ III. Có ít nhất ba thiết kế có thể gặp: ưu tiên kỳ cũ theo quy tắc sản phẩm; tôn trọng chỉ định hợp lệ kỳ III; hoặc giữ chờ vì chỉ định mâu thuẫn điều kiện thu. BA phải chốt thiết kế có căn cứ, không tự tuyên bố phương án nào là quy tắc pháp lý cho mọi loại bảo hiểm.

Nếu quy tắc yêu cầu trả kỳ cũ trước, thông tin này cần xuất hiện trước khi khách xác nhận thanh toán và trong kết quả phân bổ. Một giao dịch không thể hiển thị “đã đóng đủ kỳ III” nếu thực tế chỉ 5.000.000 đồng vào kỳ III và 1.000.000 đồng vào kỳ II.

### 5.3. Thay đổi định kỳ đóng phí hoặc điều chỉnh hợp đồng

Ví dụ giả định: lịch `SCH-V1` quy định đóng hàng tháng; thay đổi được chấp thuận có hiệu lực từ 01/07/2027 chuyển sang hàng quý trong `SCH-V2`. Một lệnh được tạo từ ngày 25/06 với tham chiếu tháng 7 cũ nhưng hoàn tất sau thời điểm thay đổi cần được kiểm tra lại theo quy tắc chuyển tiếp đã duyệt. Không xóa lịch cũ để làm tham chiếu trở nên vô nghĩa, cũng không duy trì cả nghĩa vụ tháng và quý rồi thu hai lần.

BA cần ghi rõ: thời điểm nào quyết định lịch áp dụng; nghĩa vụ nào bị thay thế; tiền đã phân bổ trước khi thay đổi được xử lý ra sao; ai duyệt phần chênh lệch; khách nhận thông báo gì. Nếu dữ kiện chưa rõ, đưa vào hàng chờ có lý do “lịch phí thay đổi”, không đẩy sang trạng thái chung chung “lỗi hệ thống”.

### 5.4. Phí chính, phí bổ trợ và khoản khác

Không dùng nhãn chung “phí bảo hiểm” để trộn phí định kỳ với hoàn trả tạm ứng hoặc khoản đóng thêm. Việc một hợp đồng có nhiều sản phẩm bổ trợ không có nghĩa nhân viên có quyền tùy ý chia tiền theo từng quyền lợi. Có sản phẩm thu một khoản tổng theo lịch; có sản phẩm cần chi tiết khác. Mô hình nghĩa vụ và phân bổ phải theo cấu trúc được phê duyệt của chính sản phẩm đó.

Nếu cần phân rã phí, lưu mức tổng, thành phần và phiên bản biểu phí. Kiểm soát tổng thành phần bằng tổng nghĩa vụ và quy tắc làm tròn. Không dùng tiền hoàn trả tạm ứng để đánh dấu kỳ phí định kỳ đã đủ chỉ vì cả hai cùng mang một mã hợp đồng.

## 6. Kiểm soát số tiền, giao dịch trùng và phân bổ đồng thời

### 6.1. Ba số dư cần tính độc lập

Trong mô hình bài học, với cùng tiền tệ và tại cùng thời điểm chốt:

```text
Tiền thu ròng được xác nhận
  = Tổng khoản thu đã xác nhận - Tổng khoản đảo/hoàn đã ghi nhận hợp lệ

Tiền còn khả dụng của một khoản thu
  = Giá trị được xác nhận còn lại của khoản thu
    - Tổng phân bổ đang có hiệu lực
    - Khoản giữ chỗ còn hiệu lực nếu quy trình có giữ chỗ

Phí còn thiếu của một nghĩa vụ
  = Số phải đóng đang áp dụng
    - Tổng phân bổ đang có hiệu lực vào nghĩa vụ
    - Các khoản giảm trừ được nghiệp vụ chấp thuận nếu có
```

Không cộng khoản giữ chỗ như phân bổ đã hoàn tất. Không trừ phí ngân hàng khỏi số tiền phải đóng khi chưa có quy tắc chịu phí. Không bù trừ hai tiền tệ bằng tỷ giá tự chọn. Nếu mô hình sổ dùng cách biểu diễn khác, BA vẫn phải chỉ rõ số nào là tiền thật đã nhận, số nào đã cam kết và số nào đã làm giảm nghĩa vụ.

Trong ví dụ không có phí ngân hàng, lãi, tỷ giá, thuế tách riêng hay giảm trừ: một khoản thu 4.000.000 đồng đã phân bổ 3.000.000 đồng thì còn khả dụng 1.000.000 đồng. Nếu nghĩa vụ còn thiếu 2.000.000 đồng, không được phân bổ 2.000.000 đồng từ khoản thu đó chỉ vì màn hình nghĩa vụ cho phép nhập.

### 6.2. Phân biệt gửi lại thông báo với nộp tiền hai lần

**Thông báo trùng:** cùng một giao dịch nguồn được kênh gửi nhiều lần. Khoản thu không tăng; hệ thống lưu thêm dấu vết tiếp nhận nếu cần. Khóa chống ghi nhận lặp phải được xác định theo phạm vi bảo đảm duy nhất của kênh, có thể gồm đơn vị cung cấp, tài khoản nhận và mã giao dịch. Không mặc định mã giao dịch duy nhất trên toàn bộ các ngân hàng.

**Hai lần nộp thật:** hai giao dịch nguồn đã được xác nhận độc lập, dù cùng số tiền, người nộp và nội dung. Cả hai đều cần được ghi nhận. Khoản thứ hai có thể thành tiền chưa phân bổ hoặc được phân bổ theo chỉ định hợp lệ; không biến mất vì thuật toán tìm giống.

**Cùng khóa, nội dung khác:** nếu nguồn gửi lại cùng mã nhưng số tiền hoặc tiền tệ khác, đây là mâu thuẫn cần điều tra. Không tạo giao dịch tiền mới để “cho khớp” và không âm thầm sửa khoản thu đã phân bổ. BA cần trạng thái ngoại lệ và người xử lý rõ ràng.

**Hồ sơ bổ sung:** người nộp gửi thêm chứng từ cho yêu cầu tra soát cũ không tạo khoản thu mới. Gắn tài liệu vào đúng vụ tra soát, kiểm chứng chứng từ có nói đến cùng giao dịch và giữ lịch sử bản trước. Số hồ sơ hỗ trợ không phải khóa giao dịch ngân hàng.

### 6.3. Đồng thời: hai người không được dùng cùng một triệu đồng

Nhân viên A và B cùng mở `RC-0009`, thấy còn khả dụng 1.000.000 đồng. A muốn phân bổ vào kỳ III, B muốn phân bổ vào kỳ IV. Nếu hệ thống chỉ kiểm tra lúc mở màn hình, cả hai có thể lưu thành công và sử dụng 2.000.000 đồng từ nguồn chỉ có 1.000.000 đồng.

Yêu cầu nghiệp vụ cần nêu kết quả: **tổng phân bổ có hiệu lực không vượt số tiền được phép sử dụng**, dù nhiều thao tác đồng thời. Ở lúc xác nhận phải kiểm tra lại số dư, trạng thái khoản thu, phiên bản nghĩa vụ và thẩm quyền. Một thao tác thành công làm thay đổi điều kiện của thao tác còn lại; thao tác còn lại phải được từ chối hoặc yêu cầu tính lại, không báo thành công giả.

Tương tự, hai khoản thu khác nhau không được làm cùng một nghĩa vụ bị ghi nhận vượt mức cho phép do cùng đọc một số dư cũ. Cho phép tiền thừa ở hợp đồng không đồng nghĩa cho phép nghĩa vụ định kỳ được thanh toán vượt mức. Phần dư cần một đối tượng hoặc loại số dư có quy tắc riêng.

### 6.4. Điều chỉnh và đảo giao dịch

Khi phân bổ nhầm, giữ nguyên khoản thu gốc và tạo quyết định điều chỉnh liên kết các dòng liên quan. Ví dụ một triệu đồng đã vào sai kỳ được hủy hiệu lực phân bổ cũ và ghi phân bổ mới theo phê duyệt. Không sửa mất kỳ cũ trên dòng đã được xác nhận rồi để người kiểm toán không thể tái dựng diễn biến.

Khi nguồn báo đảo tiền, cần kiểm chứng đó là đảo thực hay thông báo trùng, xác định khoản thu và các phân bổ bị ảnh hưởng. Quy trình có thể thu hồi phân bổ và mở lại nghĩa vụ. Nhưng hậu quả đối với hiệu lực, gia hạn, tái tục và yêu cầu quyền lợi phải đi qua quy tắc sản phẩm và thẩm quyền tương ứng. Không mặc định “đảo tiền hôm nay = hủy hiệu lực hồi tố từ đầu hợp đồng”.

## 7. Ví dụ hoàn chỉnh: nộp thay, nộp từng phần và gửi lại chứng từ

### 7.1. Dữ kiện cố định của tình huống

Doanh nghiệp giả định **Bảo hiểm Minh Hải Demo** có sản phẩm cá nhân **An Gia Demo**. Tất cả số tiền dưới đây là VND. Không có phí kênh, tỷ giá, lãi hay giảm trừ. Tình huống độc lập với các bài tập cuối bài.

| Thuộc tính | Giá trị giả định |
| --- | --- |
| Hợp đồng | `HD-GD-031` |
| Bên mua | Vân, mã `PTY-VAN` |
| Người được bảo hiểm | Mai, mã `PTY-MAI` |
| Người thụ hưởng | Theo chỉ định riêng, không dùng để ghép khoản thu |
| Người nộp thay đã được xác minh cho các giao dịch nêu dưới | Bình, mã `PTY-BINH` |
| Phiên bản lịch phí | `SCH-031-V2`, áp dụng cho các nghĩa vụ trong ví dụ |
| Nghĩa vụ kỳ III | `OB-031-07`, đến hạn 01/07/2027, phải đóng 6.000.000 |
| Nghĩa vụ kỳ IV | `OB-031-10`, đến hạn 01/10/2027, phải đóng 6.000.000 |
| Đích cùng tên dễ nhầm | `HD-GD-032`, cũng có người liên hệ tên Vân nhưng là hợp đồng khác |

**Quy tắc giả định đã được phê duyệt:** chấp nhận nộp từng phần và người nộp thay khi đủ điều kiện xác minh; không có nợ kỳ trước; chỉ phân bổ vào kỳ được chỉ định hợp lệ; không tự chuyển phần thừa sang kỳ sau; chỉ định kỳ sau cần căn cứ được chấp nhận. Việc ghi nhận từng phần không có nghĩa quyền lợi đã có hiệu lực theo tỷ lệ số tiền đã nộp.

Ba sự kiện nguồn thực tế được kênh xác nhận:

| Khoản thu | Giao dịch nguồn | Số tiền | Nội dung nguồn và tình trạng ban đầu |
| --- | --- | ---: | --- |
| `RC-0001` | `TX-A001` | 4.000.000 | Ghi `HD-GD-031`, kỳ III, Bình nộp thay; đủ căn cứ |
| `RC-0002` | `TX-A002` | 3.000.000 | Ghi `HD-GD-032`, nhưng chứng từ yêu cầu chỉ định `HD-GD-031` kỳ III; có mâu thuẫn |
| `RC-0003` | `TX-A003` | 1.000.000 | Đích `HD-GD-031`, kỳ IV; đủ căn cứ theo quy tắc đóng trước giả định |

Kênh còn gửi lại thông báo `TX-A001` một lần. Sau đó Bình gửi lại ảnh chứng từ `TX-A002` trong một yêu cầu bổ sung. Hai việc gửi lại này **không làm tổng tiền tăng thêm**.

### 7.2. Bước 1: ghi nhận tiền nhưng chưa đoán đích mâu thuẫn

Với `RC-0001`, nguồn hợp lệ, đích và kỳ duy nhất, người nộp đã được xác minh theo quy tắc tình huống. Hệ thống ghi `AL-0001` là 4.000.000 đồng vào `OB-031-07`. Nghĩa vụ còn thiếu 2.000.000 đồng.

Với `RC-0002`, doanh nghiệp đã xác nhận có 3.000.000 đồng nhưng chưa đủ căn cứ chọn giữa hai chỉ định. Ghi số tiền chưa phân bổ 3.000.000 đồng, mở vụ tra soát `INV-0002`, lý do “mâu thuẫn hợp đồng đích”, chủ sở hữu là bộ phận thu phí. Không tạm đưa vào `HD-GD-032` chỉ để giảm hàng chờ, cũng không tự ưu tiên `HD-GD-031` vì nhân viên biết Bình thường nộp cho Vân.

Thông báo gửi lại `TX-A001` phải liên kết `RC-0001`. Nếu có thêm một khoản thu 4.000.000 đồng ở bước này, tổng tiền sẽ sai dù cuối cùng các kỳ trông như đã đủ.

### 7.3. Bước 2: hồ sơ bổ sung giải quyết mâu thuẫn, không tạo tiền mới

Giả sử quy trình đã nhận và kiểm chứng được yêu cầu chỉ định hợp lệ, bằng chứng nguồn và phê duyệt cần thiết cho `INV-0002`: `TX-A002` thực sự dành cho `HD-GD-031` kỳ III; mã `032` trên nội dung là nhập nhầm. Nhân viên lưu bằng chứng `EV-002`, người phê duyệt và thời điểm; nội dung chuyển khoản gốc vẫn giữ `HD-GD-032`.

Tại lúc xác nhận, hệ thống kiểm tra lại `OB-031-07` còn thiếu 2.000.000 đồng và `RC-0002` còn khả dụng 3.000.000 đồng. Ghi `AL-0002` là 2.000.000 đồng vào kỳ III. Còn 1.000.000 đồng của `RC-0002` ở trạng thái “chưa phân bổ, chờ chỉ định phần dư”. Kỳ III đã đủ 6.000.000 đồng; kỳ IV chưa nhận đồng nào từ khoản này.

Ảnh chứng từ bổ sung chỉ làm vụ tra soát có thêm bằng chứng. Hệ thống kiểm tra nó thuộc `TX-A002`, không tạo `RC-0002B`. Một bản sao chứng từ không phải lần chuyển tiền thứ hai.

### 7.4. Bước 3: chỉ định phần dư và khoản đóng trước

Sau đó có chỉ định hợp lệ được phê duyệt cho phép chuyển phần dư 1.000.000 đồng của `RC-0002` vào `OB-031-10`. Ghi `AL-0003` với căn cứ mới; không sửa `AL-0002` thành 3.000.000 đồng vào kỳ III. `RC-0003` được ghi `AL-0004` là 1.000.000 đồng vào kỳ IV theo chỉ định của chính khoản này.

| Dòng phân bổ có hiệu lực | Từ khoản thu | Vào nghĩa vụ | Số tiền | Căn cứ |
| --- | --- | --- | ---: | --- |
| `AL-0001` | `RC-0001` | `OB-031-07` | 4.000.000 | Chỉ định ban đầu đã xác minh |
| `AL-0002` | `RC-0002` | `OB-031-07` | 2.000.000 | Kết luận tra soát `INV-0002` |
| `AL-0003` | `RC-0002` | `OB-031-10` | 1.000.000 | Chỉ định phần dư được phê duyệt |
| `AL-0004` | `RC-0003` | `OB-031-10` | 1.000.000 | Chỉ định đóng trước hợp lệ |

Đối chiếu sau cùng:

```text
Tiền nguồn thực nhận = 4.000.000 + 3.000.000 + 1.000.000 = 8.000.000
Tổng phân bổ        = 4.000.000 + 2.000.000 + 1.000.000 + 1.000.000 = 8.000.000
Tiền chưa phân bổ   = 0

Kỳ III: đã phân bổ 6.000.000 / phải đóng 6.000.000 => còn thiếu 0
Kỳ IV : đã phân bổ 2.000.000 / phải đóng 6.000.000 => còn thiếu 4.000.000
```

Không được báo “đã đóng đủ hai kỳ” chỉ vì cả hai kỳ đều đã có tiền. Không được cộng thành 15.000.000 đồng bằng cách tính cả lần gửi lại thông báo và bản ảnh bổ sung như thu mới.

### 7.5. Mẫu kết luận bàn giao đã điền

| Trường bàn giao | Nội dung của tình huống |
| --- | --- |
| Đích được xác minh | `HD-GD-031`; lịch `SCH-031-V2` |
| Nguồn tiền thực tế | `TX-A001`, `TX-A002`, `TX-A003`; tổng 8.000.000 VND |
| Vai trò người nộp | Bình nộp thay; không đổi bên mua Vân hoặc người được bảo hiểm Mai |
| Kết quả kỳ III | `OB-031-07`: đã phân bổ 6.000.000, còn thiếu 0 |
| Kết quả kỳ IV | `OB-031-10`: đã phân bổ 2.000.000, còn thiếu 4.000.000 |
| Ngoại lệ đã xử lý | Mã hợp đồng sai trong `TX-A002`; quyết định và bằng chứng tại `INV-0002` |
| Chống ghi nhận lặp | Thông báo gửi lại `TX-A001` và chứng từ bổ sung `TX-A002` không tạo tiền mới |
| Căn cứ kiểm tra hiệu lực | Bộ phận có thẩm quyền dùng điều khoản, lịch sử hợp đồng và ngày liên quan; không suy từ bảng này đơn lẻ |
| Thông tin còn chờ | Không còn tiền chờ phân bổ; không có yêu cầu kết luận quyền lợi trong phạm vi tình huống |

### 7.6. Nếu bị đảo một phần sau khi đã phân bổ?

Đây là nhánh thay thế để phân tích, **không cộng thêm vào kết quả cơ sở**. Giả sử nguồn xác nhận đảo 1.000.000 đồng thuộc `RC-0002` và quyết định xử lý hợp lệ thu hồi đúng `AL-0003`. Khi đó tiền thu ròng là 7.000.000 đồng, tổng phân bổ còn hiệu lực là 7.000.000 đồng. Kỳ III vẫn đủ 6.000.000 đồng; kỳ IV còn 1.000.000 đồng từ `RC-0003`, còn thiếu 5.000.000 đồng.

Kết quả trên chỉ đúng với quyết định thu hồi cụ thể đã nêu. Nếu đảo tiền có phạm vi khác hoặc cần điều tra, không được tùy chọn dòng thu hồi để làm đẹp số dư. Đồng thời phải chuyển dữ kiện cho bước đánh giá tác động theo sản phẩm; bảng số dư không tự quyết định hồi tố hiệu lực.

### 7.7. Vì sao chọn các quyết định thiết kế này?

1. **Tách giao dịch nguồn, khoản thu và phân bổ:** ba sự kiện tiền tạo ba khoản thu, nhưng bốn dòng phân bổ vì `RC-0002` phục vụ hai nghĩa vụ. Thiết kế này giữ được tổng nguồn 8.000.000 đồng và truy vết từng đồng khi điều chỉnh; nếu chỉ lưu một ô “đã đóng” trên hợp đồng sẽ mất cả nguồn lẫn phần dư.
2. **Giữ nguyên mã sai, thêm kết luận tra soát có căn cứ:** nội dung `HD-GD-032` không bị ghi đè dù quyết định đã xác minh đích `HD-GD-031`. Nhờ vậy người kiểm tra giải thích được vì sao ban đầu chờ xử lý và vì sao `AL-0002` hợp lệ; ảnh bổ sung chỉ tăng bằng chứng, không tăng tiền.
3. **Tách đủ kỳ, tiền thừa và hiệu lực quyền lợi:** chỉ 2.000.000 đồng của `RC-0002` lấp phần thiếu kỳ III; phần dư chờ chỉ định riêng trước khi vào kỳ IV. Điều này ngăn tự đóng trước trái quy tắc và không biến kết quả phân bổ thành quyết định hiệu lực bảo hiểm; trường bàn giao đã chỉ rõ bộ phận có thẩm quyền cần đánh giá tiếp khi có yêu cầu.

## 8. Ngoại lệ cần thiết kế rõ thay vì đẩy hết sang xử lý tay

### 8.1. Một khoản chuyển cho nhiều hợp đồng

Công ty giả định Nam Sơn chuyển 30.000.000 đồng và cung cấp bảng kê ba hợp đồng: 10.000.000, 12.000.000 và 8.000.000 đồng. Phải kiểm tra tổng bảng kê bằng khoản thu, từng hợp đồng và nghĩa vụ còn hợp lệ, người lập bảng kê có thẩm quyền và từng dòng đáp ứng quy tắc nộp thay. Việc người nộp là doanh nghiệp không tự chứng minh mọi hợp đồng trong bảng kê đều được chấp nhận.

Nếu một dòng sai, cần quy tắc cho phép phân bổ phần hợp lệ hay giữ toàn bộ. Không tự chia đều 10.000.000 đồng cho ba hợp đồng. Sửa bảng kê cần phiên bản; không ghi thêm bảng kê mới thành một lần chuyển mới. Nếu được phép ghi một phần, kết quả phải thể hiện dòng nào đã phân bổ, dòng nào chờ và số tiền chưa phân bổ còn lại.

### 8.2. Một kỳ phí từ nhiều người nộp

Nghĩa vụ 5.000.000 đồng có hai khoản thu 2.000.000 và 3.000.000 đồng từ hai người khác nhau. Nếu đủ điều kiện chấp nhận và nộp từng phần, hai dòng phân bổ có thể hoàn tất nghĩa vụ. Không gộp hai người thành một hồ sơ chủ thể hoặc mất dấu nguồn của khoản 2.000.000 đồng. Nếu sau này một khoản bị đảo, phải biết phần nào bị ảnh hưởng.

Cũng không mặc định hệ thống được chia sẻ thông tin đầy đủ của người nộp thứ nhất cho người nộp thứ hai. Thông báo cho từng người theo phạm vi được phép; thông tin nghĩa vụ và hợp đồng cho bên mua theo kênh đã xác thực.

### 8.3. Hợp đồng đã chấm dứt hoặc đang khôi phục hiệu lực

Tiền đến có thể thuộc yêu cầu khôi phục, khoản còn phải xử lý hoặc một khoản nộp nhầm. Không ghép như phí tái tục bình thường chỉ vì tra được số hợp đồng. Cần xác định loại yêu cầu, điều kiện sức khỏe/thẩm định nếu sản phẩm có, nghĩa vụ tiền, người có thẩm quyền và trạng thái xử lý. Thu đủ số tiền yêu cầu không nhất thiết là điều kiện duy nhất để khôi phục.

Màn hình cần diễn đạt “đã nhận tiền chờ xử lý yêu cầu khôi phục” nếu đó là trạng thái thực tế, thay vì “hợp đồng đã có hiệu lực”. Nếu không thể tiếp nhận cho mục đích đó, chuyển quy trình tra soát/hoàn theo điều kiện áp dụng.

### 8.4. Tiền thừa và yêu cầu hoàn cho người khác

Tiền thừa không phải một kỳ phí ẩn. Ghi riêng số dư, chủ sở hữu xử lý, lý do và lựa chọn theo quy trình: chờ chỉ định, đóng trước nếu được phép, hoàn hoặc xử lý khác được phê duyệt. Cần phân biệt người có quyền yêu cầu, người nhận hợp lệ và nguồn tài khoản ban đầu; không đưa một quy tắc hoàn tiền cố định cho mọi sản phẩm.

Một người gọi nói “tôi là người đã chuyển, hoàn sang tài khoản của em tôi” chưa đủ căn cứ cho quyết định. Kiểm chứng danh tính, bằng chứng, điều kiện và thẩm quyền theo quy trình áp dụng. Không để tính năng sửa người nộp trở thành đường tắt đổi người nhận hoàn.

### 8.5. Lệch số tiền hoặc bị khấu trừ phí kênh

Nếu khách chuyển 5.000.000 đồng nhưng chứng từ nguồn được xác nhận cho doanh nghiệp chỉ là 4.990.000 đồng, cần biết phí 10.000 đồng do ai chịu và quy tắc ghi nhận nào được phê duyệt. Bài toán định danh không cho phép tự bù 10.000 đồng bằng số tiền khách khai. Giữ các trường số tiền gốc, số tiền ghi nhận, phí và cách xử lý nếu mô hình có dùng.

Không sử dụng ngưỡng “lệch dưới 1% coi như đủ” trừ khi có chính sách được phê duyệt đúng phạm vi. Một ngưỡng làm tròn phục vụ kỹ thuật cũng không tự là chính sách miễn nghĩa vụ phí.

## 9. Dấu thời gian và tác động tới đánh giá quyền lợi

### 9.1. Không gộp mọi ngày thành “ngày đóng phí”

| Mốc | Nó mô tả gì? | Rủi ro nếu dùng thay mốc khác |
| --- | --- | --- |
| Thời điểm khởi tạo | Khách bắt đầu lệnh | Có thể chưa có tiền hoàn tất |
| Thời điểm giao dịch của nguồn | Kênh ghi nhận theo định nghĩa của kênh | Có thể khác ngày hạch toán/giá trị |
| Ngày nhận tiền/giá trị được xác nhận | Dữ kiện tài chính theo nguồn và quy trình | Chưa chắc đã có đích nghĩa vụ hợp lệ |
| Thời điểm hệ thống tiếp nhận | Thông báo đến doanh nghiệp | Có thể trễ vì gửi lại hoặc sự cố |
| Thời điểm xác minh | Hoàn tất kiểm chứng đích và người nộp | Không tự thay thế mốc được điều khoản công nhận |
| Thời điểm phân bổ | Ghi phân bổ vào nghĩa vụ | Có thể xảy ra sau sự kiện bảo hiểm |
| Ngày đến hạn | Nghĩa vụ theo lịch phí | Không phải thời điểm tiền đã nhận |
| Thời điểm thay đổi có hiệu lực | Mốc áp dụng thay đổi hợp đồng | Không phải ngày nhân viên nhập thay đổi |

Đối với mỗi loại mốc, cần định nghĩa nguồn, múi giờ hoặc quy ước ngày nghiệp vụ và quyền điều chỉnh. Không cắt bỏ thời gian nguồn rồi dựa vào ngày máy chủ để xử lý trường hợp sát thời điểm thay đổi. Nếu hai nguồn mâu thuẫn, lưu ngoại lệ và kết luận có căn cứ.

### 9.2. Tình huống quyền lợi phát sinh khi tra soát chưa xong

Giả sử sự kiện bảo hiểm xảy ra ngày 03/07/2027; doanh nghiệp nhận dữ liệu tiền ngày 02/07 nhưng đến 05/07 mới xác minh xong đích. Bộ phận quyền lợi cần cả dấu thời gian và căn cứ xác nhận, không chỉ trạng thái hiện tại “đã đủ phí”. Bộ phận thu phí không được tùy ý lùi ngày để tạo hiệu lực, cũng không được mặc định lấy ngày phân bổ 05/07 để phủ nhận mọi tác động của việc tiền đã được nhận trước đó.

Khi đánh giá hồ sơ quyền lợi, phải dùng **phiên bản hợp đồng có hiệu lực tại ngày xảy ra sự kiện** và quy tắc áp dụng để xác định phạm vi bảo hiểm, mức khấu trừ, giới hạn, loại trừ và số tiền còn được chi trả. Quyết định phân bổ được ghi sau sự kiện có thể bổ sung bằng chứng về khoản tiền trước đó, nhưng không tự làm thay đổi thời điểm hiệu lực của điều khoản.

### 9.3. Hai loại hạn mức không được trộn

Hạn mức/số dư khả dụng của khoản thu dùng để tránh sử dụng cùng một khoản tiền nhiều lần. Hạn mức quyền lợi dùng để kiểm soát mức chi trả theo hợp đồng và sản phẩm. Chúng có khóa, kỳ tính, phạm vi và nguồn biến động khác nhau. Đóng thêm phí không tự cộng vào hạn mức quyền lợi; nhiều khoản thu không tự tạo nhiều quyền yêu cầu cho cùng một sự kiện.

Nếu có nhiều hồ sơ yêu cầu quyền lợi cùng dùng một hạn mức, bộ phận quyền lợi cần kiểm chứng hồ sơ bổ sung, yêu cầu trùng và các khoản đã cam kết/đã chi theo sản phẩm. Thu phí phải cung cấp liên kết đúng hợp đồng, người được bảo hiểm và phiên bản, không tạo hồ sơ quyền lợi mới chỉ vì khách gửi lại biên lai. Đây là điểm bàn giao giữa nghiệp vụ, không phải lý do để đưa phép tính chi trả vào màn hình phân bổ phí.

## 10. Đặc tả quy tắc và tiêu chí nghiệm thu

### 10.1. Danh mục quy tắc minh họa có thể truy vết

| Mã | Quy tắc mẫu | Dữ liệu/căn cứ cần chốt |
| --- | --- | --- |
| `BR-01` | Một sự kiện nguồn xác nhận không được tạo nhiều lần tăng tiền vì gửi lại thông báo | Phạm vi duy nhất của khóa giao dịch từng kênh |
| `BR-02` | Dữ liệu nguồn được giữ nguyên, thông tin sửa là một lớp quyết định riêng | Chính sách lưu và đối chiếu chứng từ |
| `BR-03` | Chỉ phân bổ khi đích nghiệp vụ được xác minh đủ theo quy tắc áp dụng | Mức bằng chứng và thẩm quyền cho từng trường hợp |
| `BR-04` | Kỳ phí được xác định bằng nghĩa vụ và phiên bản lịch, không chỉ nhãn tháng | Cách phiên bản hóa, thay thế và chuyển tiếp lịch |
| `BR-05` | Không tự đổi các vai trò bảo hiểm theo người chuyển tiền | Mô hình chủ thể và quy trình thay đổi hợp đồng |
| `BR-06` | Nộp thay, nộp từng phần, đóng trước và phần dư theo cấu hình sản phẩm | Điều kiện chấp nhận và các ngoại lệ |
| `BR-07` | Tổng phân bổ có hiệu lực không vượt số tiền được phép sử dụng | Cách xử lý giữ chỗ, đảo/hoàn và đồng thời |
| `BR-08` | Không phân bổ vượt mức nghĩa vụ nếu sản phẩm không cho phép | Phần dư đi đâu, có tự ưu tiên hay không |
| `BR-09` | Bằng chứng bổ sung không tự tạo khoản thu hoặc nghĩa vụ mới | Liên kết vụ tra soát, giao dịch, tài liệu và phiên bản |
| `BR-10` | Sửa phân bổ có dấu vết và đúng thẩm quyền | Vai trò lập/duyệt, lý do và bằng chứng |
| `BR-11` | Thông báo phản ánh đúng tiền nhận, phân bổ và phần còn thiếu | Mẫu nội dung, đối tượng được nhận, kênh gửi |
| `BR-12` | Kết luận hiệu lực/quyền lợi thuộc quy trình riêng có căn cứ thời gian | Điểm bàn giao và dữ liệu lịch sử cần cung cấp |

Các mã trên phục vụ ví dụ của bài. Khi dùng trong dự án cần gắn nguồn quy tắc sản phẩm, chủ sở hữu phê duyệt, ngày bắt đầu áp dụng và trường hợp ngoại lệ. Không biến giả định của ví dụ thành yêu cầu chung cho toàn thị trường.

### 10.2. Tiêu chí nghiệm thu cụ thể

**AC-01 – Nộp thay không làm đổi vai trò:** Cho hợp đồng có bên mua Vân, người được bảo hiểm Mai; khoản thu của Bình đủ điều kiện nộp thay và có đích duy nhất. Khi phân bổ thành công, lưu Bình ở vai trò người nộp; bên mua và người được bảo hiểm giữ nguyên; có căn cứ xác minh nộp thay.

**AC-02 – Nội dung mâu thuẫn:** Cho khoản thu có nội dung chỉ A nhưng bằng chứng chỉ định B chưa được kết luận. Khi hệ thống nhận giao dịch, tiền được ghi nhận theo nguồn nhưng chưa giảm nghĩa vụ A hoặc B; có lý do chờ, chủ sở hữu và đường dẫn bằng chứng được phân quyền.

**AC-03 – Gửi lại không tăng tiền:** Cho `TX-X1` đã tạo khoản thu và phân bổ. Khi cùng kênh/tài khoản/phạm vi khóa gửi lại cùng sự kiện, tổng thu và tổng phân bổ không tăng; có thể truy thông báo mới về bản ghi cũ.

**AC-04 – Hai lần nộp thật:** Cho `TX-X1` và `TX-X2` được nguồn xác nhận là hai giao dịch độc lập cùng số tiền và nội dung. Khi tiếp nhận, giữ được cả hai khoản thu; lần thứ hai không bị xóa bởi phép so sánh tên, tiền và ngày giống nhau. Việc phân bổ lần hai còn phải tuân thủ số dư và quy tắc phần dư.

**AC-05 – Nộp một phần:** Cho nghĩa vụ 6.000.000 đồng, đã có 4.000.000 đồng, khoản thu mới 3.000.000 đồng, quy tắc chỉ cho đóng phần còn thiếu. Khi phân bổ 2.000.000 đồng, nghĩa vụ hết thiếu và khoản thu mới còn 1.000.000 đồng chưa phân bổ; không tự đánh dấu kỳ sau đã được đóng.

**AC-06 – Xung đột đồng thời:** Cho khoản thu còn 1.000.000 đồng; hai người cùng đề nghị phân bổ toàn bộ số đó vào hai nghĩa vụ khác nhau. Khi xác nhận gần đồng thời, tổng phân bổ tăng tối đa 1.000.000 đồng; thao tác không còn điều kiện hợp lệ nhận kết quả yêu cầu kiểm tra lại, không báo thành công.

**AC-07 – Lịch phí thay đổi:** Cho tham chiếu thanh toán được tạo theo lịch V1 và một thay đổi lịch V2 được chấp thuận theo quy tắc chuyển tiếp. Khi tiếp nhận sau thay đổi, hệ thống xác định lịch áp dụng và nghĩa vụ hợp lệ; nếu chưa đủ dữ liệu thì giữ chờ; không thu đồng thời một nghĩa vụ bị thay thế và nghĩa vụ thay thế mà không có căn cứ.

**AC-08 – Bổ sung chứng từ:** Cho vụ tra soát đang mở liên kết `RC-X`. Khi nhận bản chứng từ bổ sung của cùng giao dịch, lưu phiên bản tài liệu và kết quả kiểm chứng; số khoản thu không tăng; dữ liệu gốc không bị sửa mất.

**AC-09 – Người yêu cầu thiếu thẩm quyền:** Cho một người chỉ biết số hợp đồng nhưng không đủ điều kiện xem hoặc yêu cầu đổi đích. Khi họ tra cứu hoặc đề nghị chuyển phân bổ, không lộ thông tin cá nhân/chi tiết hợp đồng ngoài phạm vi được phép và không thay đổi sổ; hướng dẫn quy trình xác thực phù hợp.

**AC-10 – Tách thông báo nhận tiền và đủ kỳ:** Cho khoản thu đã xác nhận nhưng chưa có đích hợp lệ. Khi gửi thông báo, nội dung chỉ xác nhận sự kiện được phép công bố và trạng thái chờ; không ghi “đã hoàn tất nghĩa vụ kỳ phí” hay “quyền lợi đã có hiệu lực”.

**AC-11 – Tra cứu lịch sử:** Cho một phân bổ được điều chỉnh sau khi xảy ra sự kiện bảo hiểm. Khi người có thẩm quyền tra cứu, thấy được khoản thu gốc, các mốc thời gian, phân bổ trước/sau, lý do và căn cứ; không chỉ có trạng thái hiện tại làm mất diễn biến.

**AC-12 – Cùng khóa khác số tiền:** Cho nguồn gửi lại mã giao dịch cũ nhưng số tiền khác. Khi tiếp nhận, không tạo tăng tiền hoặc sửa số tiền đã phân bổ tự động; phát sinh ngoại lệ dữ liệu mâu thuẫn để kiểm tra theo quy trình.

### 10.3. Chỉ số theo dõi chất lượng định danh

- Tỷ lệ khoản thu được ghép duy nhất ngay lần đầu, tách theo kênh và sản phẩm.
- Số tiền và tuổi của hàng chờ chưa phân bổ, tách lý do thiếu mã, mâu thuẫn đích, người nộp hoặc lịch phí.
- Tỷ lệ phân bổ bị điều chỉnh vì sai hợp đồng, sai kỳ hoặc sai mục đích.
- Số thông báo gửi lại đã chặn ghi thu trùng; theo dõi riêng trường hợp mâu thuẫn cùng khóa.
- Số trường hợp nhắc phí sai do dữ liệu thu/phân bổ chưa được bàn giao hoặc chưa xử lý ngoại lệ.
- Thời gian từ nhận đủ bằng chứng đến quyết định, không chỉ từ nhận thông báo đầu tiên.

Tỷ lệ ghép tự động cao không phải mục tiêu duy nhất. Nếu đạt tỷ lệ đó bằng cách đoán những trường hợp đáng lẽ phải chờ xác minh, chất lượng nghiệp vụ đang giảm. Báo cáo cần chỉ rõ mẫu số và không che các khoản chờ bằng việc chuyển sang một hợp đồng tạm không có căn cứ.

## Lỗi thường gặp và cách sửa

| Lỗi | Hậu quả nghiệp vụ | Cách tiếp cận đúng |
| --- | --- | --- |
| Dùng tên người nộp làm khóa hợp đồng | Ghép nhầm người trùng tên, bỏ sót nộp thay | Lấy tham chiếu hợp đồng/hồ sơ làm đích; xác minh vai trò riêng |
| Xem số hợp đồng đúng là đủ | Sai mục đích, kỳ hoặc điều kiện nộp | Kiểm tra đầy đủ đích, nghĩa vụ, phiên bản, nguồn và người nộp |
| Đoán kỳ bằng số tiền trùng | Chọn nhầm hai kỳ cùng mức phí | Dùng chỉ định hoặc quy tắc ưu tiên đã được duyệt |
| Đổi nội dung nguồn thành nội dung đã sửa | Mất dấu nguyên nhân tra soát | Giữ gốc, thêm quyết định hiệu chỉnh có căn cứ |
| Coi ảnh chuyển tiền là khoản thu mới | Ghi tiền hai lần | Liên kết chứng từ với giao dịch nguồn đã kiểm chứng |
| Xóa giao dịch thứ hai vì giống giao dịch đầu | Mất một lần nộp thực | Phân biệt bằng khóa và xác nhận nguồn, không chỉ độ giống |
| Coi khác tên bên mua là gian lận đã xác định | Từ chối sai người nộp thay hợp lệ | Thực hiện kiểm chứng theo chính sách và mức bằng chứng |
| Tự phân tiền thừa vào kỳ sau | Sai chỉ định, sai điều kiện đóng trước | Giữ dư đúng trạng thái, xin căn cứ theo quy trình |
| Chỉ kiểm tra số dư lúc mở màn hình | Hai thao tác dùng cùng một nguồn tiền | Kiểm tra lại tại điểm xác nhận và bảo đảm giới hạn tổng |
| Sửa lịch mới lên toàn bộ lịch sử | Không giải thích được kỳ đã đóng trước đây | Phiên bản hóa và giữ liên kết nghĩa vụ cũ–mới |
| Thu đủ tiền là bật hiệu lực mọi quyền lợi | Bỏ qua phát hành, khôi phục và điều khoản | Bàn giao dữ kiện cho quy trình hiệu lực có thẩm quyền |
| Coi đóng phí là cộng hạn mức bồi thường | Làm sai số tiền có thể chi | Tách sổ phí với hạn mức quyền lợi theo sản phẩm |
| Lấy ngày hệ thống nhận thay mọi mốc | Sai phân tích khoản đến chậm hoặc sự kiện sát hạn | Giữ từng loại thời gian và quy tắc sử dụng |
| Ai gửi biên lai cũng được xem hợp đồng | Lộ thông tin cá nhân | Xác thực và phân quyền theo vai trò, mục đích |
| Trạng thái “chờ” không có người xử lý | Tiền treo lâu, khách bị nhắc phí sai | Ghi lý do, chủ sở hữu, thời hạn nội bộ và bước tiếp theo |
| Hoàn tiền theo số tài khoản mới do người gọi cung cấp | Hoàn sai người, khó thu hồi | Kiểm chứng quyền yêu cầu và đích hoàn theo quy trình |

## Bài thực hành

Mỗi bài dưới đây là một tình huống riêng, không dùng số dư của bài khác hoặc của tình huống xuyên suốt. Không có tài khoản thật. Khi đề chưa cho chính sách sản phẩm, câu trả lời cần chỉ rõ điều cần xác nhận thay vì tự đặt thành quy tắc chung.

### Bài 1 – Tách vai trò và đích

Hợp đồng `HD-BT-101` có bên mua là Dung, người được bảo hiểm là Hải, người thụ hưởng là Trúc. Nam chuyển 2.500.000 đồng với nội dung có đúng mã hợp đồng và mục đích phí định kỳ. Kênh đã xác nhận tiền, nhưng hệ thống chưa có kết quả kiểm chứng điều kiện nộp thay.

Yêu cầu: xác định bốn vai trò; nêu đã biết và chưa biết; đề xuất trạng thái khoản thu và việc không được tự sửa trên hợp đồng.

<details>
<summary>Gợi ý tự đối chiếu bài 1</summary>

Dung vẫn là bên mua, Hải là người được bảo hiểm, Trúc là người thụ hưởng, Nam là người nộp. Đã có khoản tiền và đích ứng viên rõ; chưa biết điều kiện nộp thay có được đáp ứng hay không, kỳ nghĩa vụ cụ thể hoặc quy tắc chọn kỳ nếu đề chưa cung cấp. Có thể ghi nhận khoản thu theo quy trình nhưng giữ chưa phân bổ/chờ xác minh các điều kiện còn thiếu. Không đổi bên mua thành Nam, không dùng tên Trúc để dò nghĩa vụ và không báo quyền lợi có hiệu lực chỉ từ lần chuyển này. Không cần yêu cầu mọi giấy tờ tùy ý; cần bộ bằng chứng đúng chính sách được áp dụng.

</details>

### Bài 2 – Một kỳ, hai khoản thu và phần dư

Nghĩa vụ `OB-BT-202` phải đóng 7.000.000 đồng. Đã có phân bổ có hiệu lực 2.000.000 đồng từ khoản thu cũ. Khoản thu mới `RC-BT-202` được xác nhận 6.000.000 đồng, đích và kỳ hợp lệ. Quy tắc giả định chỉ cho phân bổ phần thiếu; phần dư chờ chỉ định, không tự sang kỳ sau. Không có giữ chỗ, đảo/hoàn hoặc giảm trừ.

Yêu cầu: tính số phân bổ mới tối đa, số dư của khoản thu mới và phần nghĩa vụ còn thiếu; soạn một câu kết quả không gây hiểu nhầm.

<details>
<summary>Gợi ý tự đối chiếu bài 2</summary>

Nghĩa vụ còn thiếu trước xử lý là 7.000.000 − 2.000.000 = 5.000.000 đồng. Phân bổ mới tối đa 5.000.000 đồng. Khoản thu mới còn 1.000.000 đồng chưa phân bổ; nghĩa vụ còn thiếu 0. Câu kết quả có thể là: “Kỳ `OB-BT-202` đã được phân bổ đủ 7.000.000 đồng; khoản thu `RC-BT-202` còn 1.000.000 đồng chờ chỉ định.” Không nói toàn bộ 6.000.000 đồng đã vào kỳ này và không khẳng định kỳ sau đã được đóng.

</details>

### Bài 3 – Gửi lại hay hai lần nộp?

Cùng tài khoản nhận và cùng kênh, hệ thống có các thông điệp đã kiểm chứng:

| Thông điệp | Mã giao dịch nguồn | Số tiền | Ghi chú |
| --- | --- | ---: | --- |
| `M1` | `BT-TX-301` | 3.000.000 | Tiếp nhận lần đầu |
| `M2` | `BT-TX-301` | 3.000.000 | Nguồn xác nhận gửi lại cùng sự kiện của `M1` |
| `M3` | `BT-TX-302` | 3.000.000 | Nguồn xác nhận một lần chuyển riêng |
| `M4` | Không tạo giao dịch nguồn mới | Không áp dụng | Khách gửi bản sao chứng từ `BT-TX-301` |

Yêu cầu: tính tổng thu thực tế, số khoản thu và liên kết hồ sơ; nêu cách xử lý nếu xuất hiện `M5` cùng mã `BT-TX-301` nhưng 3.500.000 đồng.

<details>
<summary>Gợi ý tự đối chiếu bài 3</summary>

Có hai sự kiện tiền thực tế và hai khoản thu với tổng 6.000.000 đồng. `M2` liên kết khoản thu từ `BT-TX-301`, không tăng tiền. `M4` là bằng chứng bổ sung của giao dịch đó, không phải khoản thu thứ ba. `M3` vẫn được ghi nhận dù giống số tiền hoặc nội dung. `M5` tạo ngoại lệ cùng khóa nhưng dữ liệu mâu thuẫn để kiểm chứng nguồn; không tự tăng 3.500.000 đồng, không thay số tiền đã phân bổ và không coi đây là lần chuyển độc lập nếu chưa có căn cứ.

</details>

### Bài 4 – Lịch thay đổi và hai thao tác đồng thời

Hợp đồng `HD-BT-404` đã có thay đổi được phê duyệt: nghĩa vụ tháng 7 cũ `OB-OLD` được thay bằng nghĩa vụ quý `OB-NEW` theo lịch V2, có hiệu lực từ 01/07/2027. Quy tắc chuyển tiếp giả định yêu cầu tham chiếu `OB-OLD` sau mốc này phải được kiểm chứng, không tự phân bổ vào nghĩa vụ cũ. Khoản thu `RC-BT-404` có 2.000.000 đồng, còn nguyên khả dụng, nhưng nội dung vẫn nhắc `OB-OLD`.

Sau khi kiểm chứng hợp lệ để phân bổ vào `OB-NEW`, hai nhân viên đồng thời đề nghị dùng toàn bộ 2.000.000 đồng: một vào `OB-NEW`, một vào nghĩa vụ khác. Chưa có thao tác nào được xác nhận ở thời điểm mở màn hình.

Yêu cầu: nêu xử lý trước và sau kiểm chứng; viết hai tiêu chí nghiệm thu về lịch phí và giới hạn sử dụng tiền.

<details>
<summary>Gợi ý tự đối chiếu bài 4</summary>

Trước kiểm chứng, khoản thu giữ chờ vì tham chiếu nghĩa vụ đã được thay thế; lưu V1/V2, liên kết cũ–mới và quy tắc chuyển tiếp. Không tạo cả hai nghĩa vụ phải thu chỉ vì nhận hai tham chiếu. Sau kiểm chứng, chỉ đề xuất được phép mới đủ điều kiện xác nhận. Nếu cả hai đề xuất đều đủ điều kiện khác, cơ chế xác nhận vẫn phải bảo đảm tổng tăng phân bổ không quá 2.000.000 đồng; thao tác sau không được dùng số dư đã cũ. Tiêu chí lịch: nhận tham chiếu cũ sau mốc chuyển tiếp không tự giảm nghĩa vụ cũ. Tiêu chí tiền: hai yêu cầu đồng thời không làm tổng phân bổ của khoản thu vượt 2.000.000 đồng, kết quả thất bại/xung đột được hiển thị rõ.

</details>

### Bài 5 – Bàn giao cho hồ sơ quyền lợi có bổ sung và hạn mức chung

Hợp đồng `HD-BT-505` có khoản tiền nguồn được xác nhận ngày 10/08/2027 nhưng hoàn tất tra soát đích ngày 13/08/2027. Sự kiện bảo hiểm xảy ra ngày 11/08/2027. Hệ thống có hợp đồng phiên bản V1 áp dụng tại ngày sự kiện và một thay đổi V2 chỉ có hiệu lực từ 01/09/2027. Khách gửi bổ sung biên lai vào một hồ sơ quyền lợi đang mở. Ngoài ra có hồ sơ khác có khả năng cùng sử dụng một hạn mức của sản phẩm; chưa có số liệu cam kết/chi trả và chưa kết luận có trùng yêu cầu hay không.

Yêu cầu: lập danh sách dữ kiện thu phí cần bàn giao; chỉ ra phiên bản dùng khi đánh giá sự kiện; nêu điều chưa thể kết luận và cách kiểm chứng hồ sơ bổ sung/hạn mức.

<details>
<summary>Gợi ý tự đối chiếu bài 5</summary>

Bàn giao khoản thu và giao dịch nguồn, số tiền/tiền tệ, ngày nguồn được xác nhận, ngày tiếp nhận/xác minh/phân bổ, đích nghĩa vụ, phiên bản lịch phí, bằng chứng và kết luận tra soát; không lùi ngày tùy ý. Đánh giá phạm vi bảo hiểm cho sự kiện 11/08 dùng V1 theo dữ kiện đề, không dùng V2 chỉ vì hiện tại đã có V2. Biên lai bổ sung được liên kết hồ sơ đang mở, kiểm chứng cùng giao dịch, không tạo tiền hoặc yêu cầu mới. Chưa đủ dữ liệu để kết luận được chi hay còn bao nhiêu hạn mức; cần kiểm tra điều khoản V1, khấu trừ, giới hạn, loại trừ, trạng thái hiệu lực theo quy tắc và các hồ sơ cùng dùng hạn mức, số đã cam kết/đã chi cùng cơ chế chống trùng theo sản phẩm. Không lấy tổng phí đã nộp làm hạn mức còn lại.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao người nộp tiền không thể dùng làm khóa duy nhất để tìm hợp đồng?
2. Nội dung ghi đúng hợp đồng nhưng chỉ ghi “đóng phí” có luôn đủ để chọn kỳ không?
3. Khoản thu khác dòng phân bổ ở điểm nào?
4. Khi khách gửi thêm biên lai cho vụ tra soát cũ, số tiền thu có tăng không?
5. Hai giao dịch khác mã nhưng cùng người, tiền và ngày có chắc là giao dịch trùng không?
6. Tại sao cần giữ phiên bản lịch phí bên cạnh mã nghĩa vụ?
7. Nhận đủ phí có đủ để xác định mọi quyền lợi có hiệu lực không?
8. Nếu cùng một triệu đồng được hai nhân viên phân bổ đồng thời, yêu cầu kết quả bắt buộc là gì?

<details>
<summary>Đáp án ngắn để tự kiểm tra</summary>

1. Một người có thể nộp cho nhiều hợp đồng; nhiều người có thể nộp cho một hợp đồng; tên có thể trùng hoặc khác bên mua. Vai trò người nộp không định danh duy nhất đích.
2. Không. Cần nghĩa vụ cụ thể hoặc quy tắc chọn nghĩa vụ được phê duyệt, kiểm tra mục đích và các kỳ đang mở.
3. Khoản thu theo dõi tiền nhận; phân bổ là phần tiền của khoản thu được áp vào một nghĩa vụ. Quan hệ có thể nhiều–nhiều.
4. Không chỉ vì có thêm tài liệu. Phải kiểm chứng có sự kiện tiền mới hay chỉ bổ sung bằng chứng của sự kiện cũ.
5. Không. Phải dùng khóa và bằng chứng theo phạm vi bảo đảm của nguồn để phân biệt hai lần nộp thật với gửi lại.
6. Để giải thích lịch nào áp dụng, xử lý nghĩa vụ thay thế và tái dựng quyết định khi hợp đồng thay đổi.
7. Không. Còn điều kiện phát hành/khôi phục, điều khoản và các mốc áp dụng; đánh giá sự kiện theo phiên bản hợp đồng có hiệu lực tại ngày sự kiện.
8. Tổng phân bổ có hiệu lực không vượt một triệu đồng khả dụng; thao tác mất điều kiện phải bị chặn/tính lại và trả kết quả rõ, không thành công giả.

</details>

## Checklist nghiệm thu

- [ ] Đã tách bên mua, người được bảo hiểm, người thụ hưởng, người nộp và chủ tài khoản nguồn.
- [ ] Đã phân biệt hồ sơ yêu cầu bảo hiểm với hợp đồng đã phát hành và liên kết chuyển đổi.
- [ ] Đã có mã khoản thu độc lập với mã nghĩa vụ và mã dòng phân bổ.
- [ ] Đã chốt phạm vi duy nhất của khóa giao dịch theo từng kênh, không chống trùng chỉ bằng tên và số tiền.
- [ ] Đã giữ nguyên dữ liệu gốc, kết quả trích xuất và quyết định đã xác minh ở các lớp riêng.
- [ ] Đã xác định mục đích thanh toán, không trộn phí định kỳ với hoàn trả tạm ứng hoặc đóng thêm.
- [ ] Đã mô tả kỳ phí bằng nghĩa vụ, ngày đến hạn và phiên bản lịch thay vì chỉ tháng/năm.
- [ ] Đã có quy tắc chuyển tiếp khi thay đổi lịch phí, phát hành hoặc khôi phục hợp đồng.
- [ ] Đã xác nhận điều kiện nộp thay, nộp từng phần, thu gộp và đóng trước theo sản phẩm.
- [ ] Đã làm rõ phần dư đi đâu và ai được quyền chỉ định hoặc yêu cầu hoàn.
- [ ] Đã tính riêng tiền được xác nhận, tiền khả dụng, phân bổ có hiệu lực và nghĩa vụ còn thiếu.
- [ ] Đã kiểm soát đồng thời ở cả phía khoản thu và phía nghĩa vụ.
- [ ] Đã xử lý riêng gửi lại thông báo, hai lần nộp thật và cùng khóa nhưng dữ liệu mâu thuẫn.
- [ ] Đã có liên kết và kiểm chứng hồ sơ bổ sung mà không tạo tiền mới.
- [ ] Đã có lý do chờ, chủ sở hữu và bước tiếp theo cho từng ngoại lệ.
- [ ] Đã lưu quyết định điều chỉnh/đảo cùng bằng chứng, không sửa mất lịch sử.
- [ ] Đã phân biệt các mốc thời gian và nguồn quyết định ngày ghi nhận theo quy tắc áp dụng.
- [ ] Đã thiết kế thông báo không đánh đồng nhận tiền, phân bổ đủ kỳ và hiệu lực quyền lợi.
- [ ] Đã phân quyền xem, sửa, duyệt và nhận thông tin theo đúng vai trò.
- [ ] Đã bàn giao lịch sử thu phí và phiên bản hợp đồng phục vụ đánh giá sự kiện, không trộn số dư phí với hạn mức quyền lợi.

## Tổng kết

Một khoản thu được định danh tốt phải trả lời được: **tiền nào, từ nguồn nào, cho hợp đồng/hồ sơ nào, vì mục đích gì, vào nghĩa vụ và phiên bản kỳ phí nào, do ai nộp, dựa trên bằng chứng nào**. Giữ riêng sự kiện tiền, quyết định phân bổ và kết luận hiệu lực giúp xử lý được cả trường hợp thông thường lẫn nộp thay, tiền thừa, nhầm đích, chứng từ bổ sung và nhiều thao tác đồng thời. Chất lượng không nằm ở số lượng giao dịch ghép tự động, mà ở khả năng ghép đúng, giải thích được và sửa có kiểm soát khi xuất hiện bằng chứng mới.

## Tài liệu tham khảo

Những nguồn dưới đây được kiểm tra ngày **17/12/2026**. Chúng minh họa cách một số doanh nghiệp Việt Nam tổ chức thông tin thanh toán; không phải quy tắc chung cho mọi doanh nghiệp hoặc mọi sản phẩm. Kênh thu, biểu mẫu và yêu cầu thông tin có thể thay đổi; khi triển khai phải kiểm tra lại phiên bản hiện hành và tài liệu nội bộ được phê duyệt.

1. **AIA Việt Nam – Phương thức thanh toán phí bảo hiểm.** Trang hướng dẫn yêu cầu tham chiếu hồ sơ/hợp đồng, thông tin bên mua, mục đích và thông tin liên hệ khi chuyển khoản; luồng thanh toán hóa đơn có bước kiểm tra thông tin trước thanh toán và cung cấp chứng từ. Đây là ví dụ thực tế cho việc kết hợp đích với mục đích, không tìm chỉ bằng tên. [Nguồn AIA](https://www.aia.com.vn/vi/dich-vu/cac-kenh-dong-phi-bao-hiem.html).
2. **Prudential Việt Nam – Kênh thanh toán phí bảo hiểm.** Hướng dẫn chuyển khoản tách thông tin chủ hợp đồng với tên người nộp và lý do chuyển tiền; các mục đích có thể khác nhau ngay trên cùng hợp đồng. Đây là căn cứ minh họa cho việc không đồng nhất người nộp với bên mua và không gom mọi khoản vào phí định kỳ. Không suy từ trang này ra quy tắc phân bổ, điều kiện nộp thay hay hiệu lực cho sản phẩm khác. [Nguồn Prudential](https://www.prudential.com.vn/vi/cham-soc-khach-hang/kenh-thanh-toan-phi-bao-hiem/).
3. **Prudential Việt Nam – Cổng thanh toán trực tuyến.** Biểu mẫu hiển thị nhóm thông tin hợp đồng/hồ sơ, lý do và số tiền; thông tin người nộp nằm ở nhóm riêng, có quan hệ với bên mua. Cấu trúc này minh họa trực tiếp việc tách vai trò và đích thanh toán. Việc trường thông tin xuất hiện trên biểu mẫu không có nghĩa dự án khác phải thu thập y hệt. [Cổng thanh toán chính thức](https://portal.prudential.com.vn/onlinepayment/payment).

Các công thức số dư, mã đối tượng, quy tắc giả định, bảng quyết định và tiêu chí nghiệm thu trong bài là **mô hình phân tích được xây dựng cho mục tiêu học tập**, không được các nguồn trên xác nhận là thiết kế hệ thống nội bộ của họ. Bài không sao chép danh sách tài khoản nhận tiền và không hướng dẫn thực hiện chuyển tiền thật.

