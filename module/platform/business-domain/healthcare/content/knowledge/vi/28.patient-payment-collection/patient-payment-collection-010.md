# Phân biệt người nộp tiền với người bệnh và bên có nghĩa vụ chi trả

> **Trọng tâm bài học:** Tách người bệnh, chủ thể nộp tiền và bên chịu từng phần phí để khoản nộp hộ không làm sai danh tính, công nợ hoặc người nhận hoàn. **Nguyên tắc cốt lõi:** Chỉ phân bổ tiền theo nguồn và phạm vi đã xác minh; quyết định cho xem bảng kê hay kết quả phải kiểm tra căn cứ quyền truy cập riêng, không suy từ việc đã trả tiền.

## Mục tiêu học tập

- Phân biệt ba vai trò trên một khoản nộp hộ và liên kết đúng hồ sơ người bệnh, lịch hẹn, lượt khám, dòng phí, chỉ định và kết quả.
- Lập bảng trách nhiệm theo dòng phí, tách phần dự kiến với phần đã xác nhận của từng bên.
- Tính tiền đang phân bổ, tiền chưa phân bổ, tiền đã hoàn và công nợ từng bên trong một ca giả lập có hủy dịch vụ.
- Đặc tả các bước nhận tiền, đảo phân bổ và hoàn có lưu nguồn, phiên bản và phê duyệt độc lập.
- Kiểm chứng việc ghi lặp thông báo không làm nhân đôi tiền nhận hoặc tiền hoàn.
- Xác định điểm dừng và người xử lý khi danh tính, mục đích nộp hộ hoặc quyền nhận thông tin chưa được xác minh.

## 1. Vì sao quầy thu tiền cần ba câu trả lời khác nhau?

Một người đưa tiền tại quầy có thể đang thanh toán hộ cho người bệnh, sử dụng khoản tài trợ đã được duyệt hoặc đại diện một tổ chức thanh toán nhiều hồ sơ. Nếu phần mềm chỉ có một trường “người trả tiền”, nhân viên dễ thay tên người bệnh bằng tên người nộp, chuyển toàn bộ công nợ sang người vừa thanh toán hoặc gửi kết quả cho người không có quyền nhận.

Trong nghiệp vụ thu tiền của cơ sở y tế, mỗi giao dịch cần trả lời riêng:

1. **Ai nhận dịch vụ?** Xác định người bệnh và lượt khám phát sinh khoản thu.
2. **Ai thực hiện khoản nộp này?** Xác định chủ thể nộp tiền, người thao tác hộ nếu có, nguồn thu và chứng từ nhận tiền.
3. **Khoản phí thuộc trách nhiệm chi trả của bên nào?** Xác định phần được phân bổ cho người bệnh, tổ chức bảo hiểm, đơn vị tài trợ hoặc bên khác theo căn cứ đã được xác nhận.

Còn một câu hỏi độc lập: **Ai được xem hoặc nhận loại thông tin nào?** Việc nộp tiền, tặng tiền hoặc được ghi là người thân không tự tạo quyền truy cập hồ sơ hay kết quả.

Bài học tập trung vào phân tích quy trình thu tiền, phân bổ viện phí, hoàn tiền và kiểm soát truy cập. Các mã có tiền tố `SIM-`, số tiền, thỏa thuận và quy tắc xử lý dưới đây đều là dữ liệu giả lập. Không có giao dịch thật; không suy ra quyền lợi bảo hiểm, nghĩa vụ pháp lý hoặc cách xử lý tài chính áp dụng cho một cơ sở cụ thể. Nội dung không hướng dẫn chẩn đoán hay điều trị.

Sau khi học, người học cần có thể tách ba vai trò trên một khoản thu, dựng bảng phân bổ theo từng dòng phí, đối chiếu tiền đã nhận với công nợ còn lại và chỉ ra trường hợp phải dừng để xác minh thay vì tự suy đoán.

## 2. Tách vai trò và tách đối tượng nghiệp vụ

### 2.1. Ba vai trò chính

| Vai trò | Trả lời câu hỏi | Phải có căn cứ gì trong hồ sơ vận hành? | Không được suy ra |
|---|---|---|---|
| Người bệnh | Dịch vụ được cung cấp cho ai? | Mã hồ sơ người bệnh, liên kết lượt khám và đối tượng phát sinh phí | Người bệnh luôn tự trả toàn bộ chi phí |
| Chủ thể nộp tiền | Ai cung cấp khoản tiền đang được ghi nhận? | Định danh tối thiểu phù hợp quy trình, tham chiếu khoản nhận, số tiền, kênh, phạm vi thanh toán hộ | Người này nhận dịch vụ, nhận toàn bộ nợ còn lại hoặc được xem kết quả |
| Bên có trách nhiệm chi trả | Bên nào được ghi nhận chịu khoản phí nào? | Căn cứ phân bổ, phạm vi dịch vụ, phiên bản, điều kiện và trạng thái xác nhận | Bên đó đã chuyển tiền, hoặc người đưa tiền chính là bên đó |

Trong bài, “trách nhiệm chi trả” là trách nhiệm được hệ thống vận hành ghi nhận theo các căn cứ giả lập đã được duyệt, không phải kết luận pháp lý. Một chủ thể có thể giữ nhiều vai trò nhưng từng vai trò phải được ghi nhận riêng.

Ví dụ, người bệnh `SIM-PT-2810` tự nộp 200.000 đồng vào phần tự trả thì cùng một chủ thể vừa là người bệnh, người nộp và bên chịu khoản phí đó. Nếu bạn của người bệnh nộp hộ 200.000 đồng, chỉ vai trò người nộp thay đổi. Lượt khám vẫn thuộc người bệnh cũ; phần trách nhiệm đã được thanh toán vẫn là phần tự trả của người bệnh.

### 2.2. Các vai trò liên quan dễ bị nhập nhằng

- **Người thao tác hoặc người mang tiền:** người đến quầy, sử dụng giao diện hay chuyển chứng từ. Khi nhân viên đại diện đơn vị đến nộp, cần tách người thao tác khỏi tổ chức cung cấp tiền. Không mặc định chủ tài khoản gửi tiền là người bệnh.
- **Người liên hệ:** đầu mối liên lạc trong một phạm vi cụ thể. Việc được ghi là người liên hệ không xác nhận quyền nhận mọi thông báo sức khỏe.
- **Người đại diện hoặc người được ủy quyền:** phải được xác minh căn cứ và phạm vi riêng. Quyền nộp hộ, quyền nhận chứng từ tài chính, quyền nhận kết quả và quyền thực hiện yêu cầu khác không được gộp thành một ô “đại diện toàn quyền”.
- **Bên bảo đảm hoặc bảo lãnh:** có thể chỉ chịu trách nhiệm khi một điều kiện phát sinh. Không ghi đè bên đang chịu phí chỉ vì có tên bên bảo lãnh. Cần làm rõ bảo lãnh cho dịch vụ nào, giới hạn nào, khi nào được sử dụng và ai xác nhận.
- **Bên được nhận hoàn tiền:** phải xác định từ nguồn tiền, phạm vi thanh toán hộ và hồ sơ xử lý được duyệt. Không tự chọn người bệnh hay người cầm phiếu. Quy tắc ưu tiên hoàn về nguồn gốc trong tình huống bài học là quy tắc giả lập, không phải quy định chung.

### 2.3. Không lấy chứng từ thu tiền làm hồ sơ người bệnh

Các đối tượng sau có mối liên hệ nhưng không thay thế nhau:

| Đối tượng | Nội dung quản lý | Liên quan đến thu tiền |
|---|---|---|
| Hồ sơ người bệnh | Danh tính và liên kết hồ sơ | Xác định đúng đối tượng nhận dịch vụ, không dùng tên người nộp thay vào |
| Lịch hẹn | Dự kiến thời gian, nguồn lực, trạng thái đặt lịch | Có thể có đặt cọc, nhưng chưa đồng nghĩa đã có dịch vụ thực hiện |
| Lượt khám | Lần tiếp nhận hoặc lần sử dụng dịch vụ được quản lý | Là phạm vi tập hợp các khoản phí; không lấy mã phiếu thu làm mã lượt |
| Chỉ định hoặc yêu cầu dịch vụ | Dịch vụ được yêu cầu và trạng thái xử lý | Liên kết dòng phí; thu tiền không tự xác nhận dịch vụ đã thực hiện |
| Kết quả | Nội dung được trả và phiên bản đã phát hành | Việc sửa kết quả có luồng chuyên môn riêng; không sửa phiếu thu để che phiên bản kết quả |
| Dòng phí và phân bổ trách nhiệm | Giá trị phí và phần mỗi bên chịu | Là cơ sở xác định thanh toán vào phần của bên nào |
| Khoản nhận tiền, phân bổ tiền, khoản hoàn | Luồng tiền và cách sử dụng khoản tiền | Một khoản nhận có thể được chia cho nhiều dòng; một dòng có thể nhận từ nhiều khoản |

Ví dụ, một bạn của người bệnh nộp hộ tiền cho lịch hẹn đã bị đặt trùng. Nhân viên không được tạo thêm lượt khám chỉ để “khớp” với tiền đã nhận. Trước hết phải xác minh đúng lịch, xác định khoản tiền đang gắn với đối tượng nào, rồi xử lý giữ khoản đặt cọc hoặc hoàn theo hồ sơ được duyệt.

## 3. Mô hình phân bổ: trách nhiệm và dòng tiền là hai lớp

### 3.1. Lớp trách nhiệm chi trả

Mỗi dòng phí cần ghi phần được phân cho từng bên, thay vì một tỷ lệ chung không rõ áp dụng ở đâu. Các trạng thái nghiệp vụ gợi ý cho bản phân bổ gồm:

- **Dự kiến:** số ước tính để trao đổi ban đầu, chưa phải khoản đã được chấp thuận.
- **Chờ xác nhận:** còn thiếu phản hồi hoặc chứng cứ theo quy trình.
- **Đã xác nhận:** có căn cứ, người xác nhận và phiên bản đủ để sử dụng cho bước thu hoặc theo dõi công nợ trong phạm vi quy định của ca giả lập.
- **Đang tranh chấp:** chưa giải quyết được khác biệt; không âm thầm chuyển sang phần người bệnh.
- **Đã bị thay thế:** giữ để truy vết, không cộng chung với phiên bản hiện hành.

Có thẻ hoặc thông tin bảo hiểm không đồng nghĩa bên bảo hiểm đã chấp nhận mọi dịch vụ hay đã thanh toán. Một khoản bảo lãnh dự kiến cũng không phải tiền thực nhận. Cần tách “dự kiến bảo hiểm chịu”, “đã xác nhận phần bảo hiểm chịu” và “đã nhận tiền từ bảo hiểm”.

### 3.2. Lớp nhận và sử dụng tiền

Khoản thu cần ghi nhận ít nhất:

| Nhóm thông tin | Thuộc tính nghiệp vụ cần làm rõ |
|---|---|
| Tham chiếu | Mã khoản nhận tiền, mã tham chiếu kênh, mã cơ sở và thời điểm ghi nhận |
| Chủ thể | Chủ thể nộp tiền, người thao tác hộ nếu có, người bệnh được hưởng và phạm vi lượt khám |
| Giá trị | Số tiền, đơn vị tiền, trạng thái thực nhận; tiền dự kiến chưa được coi là đã nhận |
| Mục đích | Thanh toán hộ phần của bên nào, theo chỉ dẫn nào, có giới hạn theo dòng phí hay không |
| Phân bổ tiền | Mã dòng phí, bên chịu phí được thanh toán, số tiền áp dụng, phiên bản căn cứ |
| Phần dư | Số chưa phân bổ, lý do, người xử lý tiếp theo, thời điểm cần rà soát |
| Sửa sai và hoàn | Liên kết giao dịch gốc, khoản đảo phân bổ, khoản hoàn được duyệt và trạng thái thực chi |
| Truy vết | Người tạo, người xác nhận, lý do thay đổi và bản ghi trước/sau |

Tách **chủ thể nộp tiền** khỏi **bên chịu phí được thanh toán** trong từng phân bổ tiền. Nếu `SIM-RP-2810` nộp hộ phần tự trả của `SIM-PT-2810`, chứng từ thu vẫn ghi nhận khoản tiền từ `SIM-RP-2810`, còn bảng công nợ giảm ở phần của `SIM-PT-2810`.

Không gom mọi khoản tiền vào “ví người bệnh” rồi mặc nhiên cho phép chuyển qua mọi lượt khám. Nếu có tài khoản tạm giữ trong thiết kế, phải giữ được nguồn, mục đích, phạm vi cho phép sử dụng, số dư và lịch sử từng khoản. Một người tài trợ cho hai người bệnh không có nghĩa khoản dư của người thứ nhất được tự bù cho người thứ hai.

### 3.3. Các quan hệ cần tồn tại trong dữ liệu

```mermaid
flowchart LR
    PT[Người bệnh] --> ENC[Lượt khám]
    ENC --> LINE[Dòng phí]
    LINE --> RESP[Phân bổ trách nhiệm theo phiên bản]
    PARTY[Bên chịu phí] --> RESP
    DEPOSITOR[Chủ thể nộp tiền] --> RECEIPT[Khoản nhận tiền]
    RECEIPT --> APPLY[Phân bổ tiền]
    RESP --> APPLY
    RECEIPT --> UNUSED[Tiền chưa phân bổ]
    RECEIPT --> REFUND[Hồ sơ hoàn liên kết nguồn]
    AUTH[Căn cứ quyền truy cập riêng] --> ACCESS[Phạm vi được xem hoặc nhận]
    PT --> AUTH
```

Không có cạnh từ “khoản nhận tiền” tới “quyền xem kết quả”. Quan hệ nghiệp vụ tiền có thể là thông tin đầu vào để xác minh chứng từ của chính khoản nộp, nhưng không đủ để cấp quyền truy cập hồ sơ sức khỏe.

Tên đối tượng trong sơ đồ là mô hình phân tích của bài học, không phải cấu trúc tích hợp bắt buộc hay thông điệp gửi đến cổng thanh toán.

## 4. Quy trình thu hộ và kiểm soát trách nhiệm

### Bước 1. Xác định đúng khoản cần thanh toán

Nhân viên quầy tra cứu qua mã tham chiếu hợp lệ, xác minh đúng người bệnh, lượt khám và dòng phí trong phạm vi được phép. Không đọc danh sách người bệnh trùng tên cho người tới nộp lựa chọn. Thông tin hiển thị để xác nhận phải tối thiểu, tránh tiết lộ việc một người đang sử dụng dịch vụ khi chưa có căn cứ chia sẻ.

Nếu lịch bị trùng, lượt chưa được mở hoặc hồ sơ đang có nghi vấn trùng danh tính, đánh dấu vấn đề để bộ phận có thẩm quyền xử lý. Không “sửa nhanh” người bệnh theo tên trên giao dịch chuyển tiền.

### Bước 2. Xác minh người nộp và phạm vi nộp hộ

Ghi rõ người cung cấp tiền khác người thao tác nếu tình huống cần. Nhân viên chỉ thu thập mức thông tin cần thiết theo quy trình đã được duyệt; không sao chép dữ liệu định danh nhạy cảm vào ghi chú tự do để thuận tiện.

Các câu cần làm rõ ở mức nghiệp vụ là: “Khoản này nộp cho lượt nào?”, “Thanh toán phần trách nhiệm nào?”, “Số tiền tối đa được sử dụng là bao nhiêu?”, “Nếu có dư thì xử lý theo lựa chọn nào đã được chấp thuận?”. Không yêu cầu khai thêm thông tin sức khỏe để chứng minh quyền nộp hộ.

Nếu nguồn thanh toán hoặc người nộp chưa rõ, tạo việc xác minh theo quy trình, không suy luận từ họ tên giống nhau. Việc chấp nhận một khoản nộp hộ còn phụ thuộc chính sách hợp lệ của cơ sở; bài học không đặt quy tắc chấp nhận mọi khoản tiền từ mọi người.

### Bước 3. Xem phiên bản phân bổ trách nhiệm hiện hành

Quầy thu phải thấy phần tự trả đã xác nhận, phần tổ chức chịu và phần chưa rõ; có thể chỉ cần số tiền và trạng thái chứ không cần nội dung kết quả. Không thu tiếp vào khoản đã được thanh toán đủ, đang chờ hoàn hoặc bị giữ do tranh chấp mà không giải quyết trạng thái tương ứng.

Nếu bên bảo hiểm đang chờ xác nhận, cần hiển thị rõ trạng thái. Không biến ước tính thành công nợ đã được xác nhận. Cũng không tự tăng phần người bệnh chỉ để quầy có thể đóng giao dịch.

### Bước 4. Ghi khoản nhận, rồi phân bổ theo chỉ dẫn

Chỉ trạng thái đủ căn cứ “đã nhận” mới được đưa vào tổng tiền thực thu. Một thông báo đang xử lý hoặc ảnh giao dịch chưa đối chiếu không tự làm phát sinh tiền đã nhận.

Phân bổ tiền vào đúng dòng phí và đúng phần trách nhiệm. Nếu 1.000.000 đồng được gửi để thanh toán phần tự trả 800.000 đồng, 200.000 đồng còn lại phải có trạng thái chưa phân bổ hoặc hướng xử lý được duyệt. Không dùng số dư này để giảm phần bảo hiểm chỉ vì tổng hóa đơn còn nợ.

Mã tham chiếu nhận tiền cần giúp phát hiện ghi lặp. Thông báo kênh gửi lại không được tạo thêm khoản nhận độc lập; người dùng không phải nộp thêm chỉ vì màn hình chưa cập nhật.

### Bước 5. Cấp chứng từ và thông báo đúng phạm vi

Xác nhận thu có thể cho người nộp biết khoản tiền của họ đã được ghi nhận và dùng cho phạm vi đã được xác minh. Những thông tin như toàn bộ dịch vụ, kết quả hoặc lịch sử nợ của người bệnh cần căn cứ chia sẻ riêng.

Đặc tả phải phân biệt xác nhận khoản nộp với chứng từ thuế hoặc hóa đơn. Tên bên mua, người nhận chứng từ, người nhận thông báo và người nộp không được tự động sao chép qua lại. Yêu cầu về chứng từ chính thức cần bộ phận phụ trách xác nhận; bài học không đặt quy tắc xuất hóa đơn thực tế.

### Bước 6. Đối chiếu, theo dõi phần còn lại và xử lý điều chỉnh

Sau thu, đối chiếu ba kết quả: tiền thực nhận, tiền đã phân bổ và số còn phải thu theo từng bên. Bộ phận đối soát theo dõi tiền chưa phân bổ và khoản hoàn đang chờ; bộ phận công nợ tiếp tục làm việc với bên chịu phần chưa thanh toán theo thẩm quyền.

Nếu phát sinh hủy dịch vụ hoặc thay đổi căn cứ bảo hiểm, phải lập phiên bản phân bổ mới và xử lý phần tiền bị ảnh hưởng. Lưu cả lịch sử gốc, không sửa lùi khoản nhận tiền để làm mất dấu người đã nộp.

## 5. Ví dụ hoàn chỉnh: một người nộp hộ, ba bên chịu phí

### 5.1. Bối cảnh và quy ước của ca giả lập

Tất cả số tiền trong tình huống tính bằng đồng, không áp dụng tỷ lệ quyền lợi bảo hiểm thực tế. Các dòng A–D chỉ là nhãn dịch vụ vận hành, không mô tả chỉ định chuyên môn.

- Người bệnh trưởng thành: `SIM-PT-2810`.
- Lịch hẹn hợp lệ: `SIM-APT-2810`; lượt khám: `SIM-ENC-2810`.
- Bạn của người bệnh: `SIM-RP-2810`, nộp bằng tiền của mình để thanh toán hộ phần tự trả của lượt này. Không có ủy quyền xem kết quả hoặc nhận toàn bộ bảng kê của người bệnh.
- Đơn vị tài trợ: `SIM-ORG-2810`; tổ chức bảo hiểm giả lập: `SIM-INS-2810`.
- Bản phân bổ `SIM-RESP-2810-v1` đã được bộ phận có thẩm quyền trong tình huống xác nhận. Đơn vị tài trợ và bảo hiểm chưa chuyển tiền.
- Khoản nhận `SIM-PAY-2810` là 1.000.000 đồng đã được đối chiếu là thực nhận. Người thao tác cũng là chủ thể nộp `SIM-RP-2810`.
- Chỉ dẫn đã ghi nhận: thanh toán đúng phần tự trả đã xác nhận của lượt này; không chuyển sang người bệnh khác hoặc phần của bên khác. Phần dư được giữ riêng để xử lý hoàn theo hồ sơ được duyệt.
- Quy tắc hoàn giả lập: sau đối chiếu và phê duyệt độc lập, hoàn cho chính nguồn của khoản nhận; trường hợp khác phải chuyển xử lý ngoại lệ, không tự đổi người nhận.

Bản phân bổ trách nhiệm ban đầu:

| Dòng phí | Giá trị | Người bệnh chịu | Đơn vị tài trợ chịu | Bảo hiểm giả lập chịu |
|---|---:|---:|---:|---:|
| `SIM-LINE-A` | 600.000 | 200.000 | 200.000 | 200.000 |
| `SIM-LINE-B` | 900.000 | 300.000 | 300.000 | 300.000 |
| `SIM-LINE-C` | 300.000 | 100.000 | 0 | 200.000 |
| `SIM-LINE-D` | 600.000 | 200.000 | 0 | 400.000 |
| **Tổng** | **2.400.000** | **800.000** | **500.000** | **1.100.000** |

Tên bạn của người bệnh không xuất hiện như bên chịu phí trong bảng trên. Điều này không phủ nhận họ cung cấp tiền; nó thể hiện đúng mục đích thanh toán hộ thay vì tiếp nhận nghĩa vụ cho mọi khoản khác.

### 5.2. Ghi nhận khoản nộp hộ

Khoản nhận 1.000.000 đồng được xử lý như sau:

| Đích phân bổ | Bên có phần trách nhiệm được thanh toán | Số tiền |
|---|---|---:|
| Dòng A | Người bệnh | 200.000 |
| Dòng B | Người bệnh | 300.000 |
| Dòng C | Người bệnh | 100.000 |
| Dòng D | Người bệnh | 200.000 |
| Chưa phân bổ, vẫn liên kết nguồn `SIM-PAY-2810` | Chưa thanh toán vào phần trách nhiệm nào | 200.000 |

Kết quả sau thu:

- Phần người bệnh còn phải trả theo v1: **0**.
- Đơn vị tài trợ còn phải trả: **500.000**.
- Bảo hiểm giả lập còn phải trả: **1.100.000**.
- Tổng còn phải thu từ các bên: **1.600.000**.
- Tiền thực nhận: **1.000.000**, trong đó áp dụng vào phí **800.000**, chưa phân bổ **200.000**.

Không được tính công nợ bằng `2.400.000 - 1.000.000 = 1.400.000`, vì 200.000 đồng dư chưa được phép thanh toán vào bất kỳ phần trách nhiệm nào. Hệ thống phải đồng thời hiển thị 1.600.000 đồng công nợ và 200.000 đồng tiền chưa phân bổ; không bù trừ ngầm để che sai mục đích sử dụng.

### 5.3. Hủy dịch vụ đã thu tiền và hoàn có lưu vết

Sau đó, dòng D được xác nhận **chưa thực hiện** và đã đủ căn cứ hủy theo quy trình giả lập. Nhân viên thu tiền không tự quyết định tình trạng thực hiện; bộ phận quản lý dịch vụ xác nhận, bộ phận phụ trách phí duyệt điều chỉnh.

Bản `SIM-RESP-2810-v2` thay thế v1 cho số liệu hiện hành. Dòng D giảm 600.000 đồng, gồm 200.000 đồng phần người bệnh và 400.000 đồng phần bảo hiểm. Không giảm phần đơn vị tài trợ vì đơn vị này không chịu phí dòng D.

Các bước cần có:

1. Ghi điều chỉnh giảm dòng D, tham chiếu dòng gốc và căn cứ hủy.
2. Giải phóng đúng phân bổ tiền 200.000 đồng đã áp vào phần người bệnh của dòng D; không xóa khoản nhận 1.000.000 đồng.
3. Liên kết 200.000 đồng vừa giải phóng với nguồn `SIM-PAY-2810`. Cộng với 200.000 đồng dư ban đầu, có 400.000 đồng chưa phân bổ được đề xuất hoàn.
4. Người có thẩm quyền độc lập kiểm tra nguồn, số tiền, khả năng hoàn trùng và người nhận theo quy tắc của ca.
5. Chỉ khi khoản hoàn `SIM-REF-2810` được đối chiếu là thực chi 400.000 đồng mới ghi tiền đã hoàn. Trạng thái “đã duyệt” chưa làm giảm tiền thực giữ.

Số liệu sau khi hoàn thành công:

| Chỉ tiêu | Giá trị hiện hành |
|---|---:|
| Phí ròng sau hủy | 1.800.000 |
| Trách nhiệm người bệnh / đơn vị tài trợ / bảo hiểm | 600.000 / 500.000 / 700.000 |
| Tiền nhận gộp từ người nộp hộ | 1.000.000 |
| Tiền đã hoàn về nguồn theo hồ sơ được duyệt | 400.000 |
| Tiền thực giữ ròng từ khoản nộp hộ | 600.000 |
| Tiền đang áp dụng vào phần người bệnh | 600.000 |
| Tiền chưa phân bổ sau hoàn | 0 |
| Công nợ người bệnh / đơn vị tài trợ / bảo hiểm | 0 / 500.000 / 700.000 |
| Tổng công nợ còn lại | 1.200.000 |

Hai đẳng thức đối chiếu cho riêng ca này:

```text
Tiền nhận gộp = Tiền đang phân bổ + Tiền chưa phân bổ + Tiền đã hoàn
1.000.000 = 600.000 + 0 + 400.000

Phí ròng hiện hành = Tiền đang phân bổ + Công nợ còn lại
1.800.000 = 600.000 + 1.200.000
```

Đây là các đẳng thức kiểm tra của ca giả lập không có khoản điều chỉnh khác, không phải công thức sổ kế toán chung. Nếu có khoản giảm giá, xóa nợ, thanh toán từ bên khác hoặc giao dịch bị đảo, cần mô hình hóa riêng rồi mới dùng phép đối chiếu tương ứng.

Trước khi hoàn thực chi, số đúng là đang phân bổ 600.000 đồng và chưa phân bổ 400.000 đồng, tổng tiền thực giữ vẫn là 1.000.000 đồng. Không vừa trừ 400.000 đồng khỏi tiền giữ vừa tiếp tục coi toàn bộ khoản đó là số dư có thể hoàn lần nữa.

### 5.4. Yêu cầu lấy kết quả sau khi thanh toán hộ

Sau khi nộp, `SIM-RP-2810` yêu cầu nhận kết quả với lý do “tôi đã trả tiền”. Hệ thống không cấp quyền từ sự kiện thanh toán. Nhân viên có thể xử lý yêu cầu xác nhận khoản nộp theo phạm vi đã xác minh; yêu cầu nhận kết quả phải qua quy trình quyền truy cập riêng.

Nếu sau đó có ủy quyền hợp lệ chỉ cho phép nhận chứng từ tài chính của khoản nộp, quyền đó vẫn không bao gồm kết quả. Nếu căn cứ cho phép nhận kết quả bị thu hồi hoặc hết hạn, yêu cầu nhận bản kết quả đã điều chỉnh cũng phải kiểm tra lại quyền tại thời điểm phát hành. Không dùng danh sách người đã nộp làm danh sách gửi tự động.

### 5.5. Tiêu chí chấp nhận cho tình huống

- Thay người nộp không làm thay `SIM-PT-2810`, `SIM-ENC-2810` hay bên chịu phí đã xác nhận.
- Sau thu ban đầu, chỉ phần người bệnh giảm 800.000 đồng; số dư 200.000 đồng giữ đúng nguồn và không bù sang bảo hiểm.
- Sau hủy D, cả v1, v2, khoản nhận gốc, đảo phân bổ và khoản hoàn đều truy vết được; chỉ phiên bản hiện hành được dùng tính số phải thu hiện tại.
- Ghi nhận hoàn thành công nhiều lần với cùng tham chiếu không làm hoàn vượt 400.000 đồng hoặc tạo khoản chi trùng.
- Trạng thái tài chính cuối ca đúng bảng; không có khoản thu hay khoản hoàn thật nào được thực hiện trong bài tập.
- Yêu cầu xem kết quả chỉ dựa trên vai trò người nộp bị từ chối theo quy tắc giả lập; sự kiện quyết định truy cập được lưu vết mà không chép nội dung kết quả vào nhật ký quầy thu.

### 5.6. Vì sao chọn thiết kế này?

Sản phẩm phân tích của ca gồm bảng trách nhiệm v1/v2, bảng phân bổ tiền, các trạng thái trước/sau hoàn và tiêu chí chấp nhận ở trên. Bốn quyết định thiết kế sau giải thích cách các đầu ra đó phối hợp:

| Điểm thiết kế | Lý do chọn | Cách kiểm chứng trong ca |
|---|---|---|
| Tách trách nhiệm khỏi tiền nhận và tiền phân bổ | Người nộp hộ không tiếp nhận phần nợ của tổ chức; tiền dư chưa có đích hợp lệ không phải tiền đã thanh toán vào phí | Sau thu, công nợ vẫn là 1.600.000 dù tiền giữ là 1.000.000; 200.000 chưa phân bổ không giảm phần bảo hiểm |
| Dùng phiên bản trách nhiệm và sự kiện đảo phân bổ | Hủy D phải giải thích được cả thay đổi phí lẫn nguồn tiền, không sửa lùi lịch sử thu | Truy từ v2 về v1, dòng D gốc, khoản đảo 200.000 và `SIM-PAY-2810` còn nguyên 1.000.000 |
| Tách duyệt hoàn, giữ chỗ và xác nhận thực chi | Khoản chờ hoàn vẫn là tiền đang giữ nhưng không còn được dùng để phân bổ mới; sự kiện gửi lại không được tạo lần chi khác | Trước thực chi: 400.000 chưa phân bổ được giữ chỗ; sau thực chi: hoàn 400.000, chưa phân bổ 0; xử lý lặp cùng tham chiếu không đổi số cuối |
| Tách quyền nhận thông tin khỏi vai trò tài chính | Người đưa tiền chỉ cần thông tin trong phạm vi khoản nộp; cấp rộng có thể lộ bảng kê hoặc kết quả | Yêu cầu của `SIM-RP-2810` không có căn cứ nhận kết quả phải bị từ chối hoặc chuyển xác minh; không đổi người nhận kết quả theo người nộp |

Nhánh biên cần đưa vào kiểm thử: nếu yêu cầu đổi người nhận hoàn hoặc căn cứ hủy chưa đầy đủ, hồ sơ chuyển sang chờ xử lý có người phụ trách; không tự chi tiền, không tự đổi bên chịu phí và không gửi thêm dữ liệu để giải quyết cho nhanh.

## 6. Quyền truy cập phải đi theo mục đích và căn cứ riêng

Bảng dưới là thiết kế quyền tối thiểu cho ca giả lập, không phải quy định pháp lý về quyền của người bệnh hay người đại diện ngoài thực tế.

| Chủ thể hoặc vai trò | Phạm vi nghiệp vụ có thể được cấp trong ca | Không được mặc nhiên cấp |
|---|---|---|
| Người nộp hộ | Xác nhận khoản tiền của chính mình, thông tin xử lý số dư hoặc hoàn thuộc khoản đó, trong phạm vi được xác minh | Toàn bộ bảng kê người bệnh, lịch sử sử dụng dịch vụ, kết quả hoặc quyền sửa hồ sơ |
| Người bệnh | Yêu cầu xem chứng từ, bảng kê hoặc kết quả qua luồng xác minh phù hợp từng loại | Chi tiết phương tiện thanh toán nhạy cảm của người nộp hộ hoặc mọi dữ liệu nội bộ |
| Đơn vị tài trợ | Dữ liệu tối thiểu cần cho phần được chấp thuận và đối soát theo căn cứ chia sẻ | Mọi kết quả của người bệnh chỉ vì tổ chức có trả tiền |
| Bộ phận bảo hiểm | Dữ liệu tối thiểu phục vụ xác nhận, gửi yêu cầu và đối chiếu theo căn cứ hợp lệ | Truy cập không giới hạn vào hồ sơ ngoài mục đích được phép |
| Nhân viên thu ngân | Số tiền, trạng thái, người nộp, phần trách nhiệm cần thu, thông tin định danh tối thiểu | Nội dung kết quả không cần cho công việc; tự cấp ủy quyền hoặc tự duyệt hoàn do mình tạo |
| Bộ phận công nợ và đối soát | Chi tiết phân bổ, tiền nhận, số dư và hồ sơ điều chỉnh theo nhiệm vụ | Quyền thay đổi danh tính người bệnh hay sửa kết quả |
| Bộ phận quản lý hồ sơ/quyền truy cập | Xác minh và xử lý yêu cầu chia sẻ trong thẩm quyền | Quyền sửa số tiền đã thu hoặc tự chuyển trách nhiệm chi trả |

Một liên kết xem phiếu thu không nên mở sang kết quả bằng cách đổi mã trên đường dẫn. Bản chụp phiếu thu hay mã tham chiếu cũng không đủ để cấp quyền quản lý toàn bộ hồ sơ. Cần tách chức năng xác minh khoản nộp, truy cập bảng kê và nhận kết quả.

Khi gửi thông báo, hệ thống dùng địa chỉ liên hệ đã xác minh theo đúng mục đích. Không thay địa chỉ liên hệ trả kết quả bằng số liên hệ của người nộp. Tiêu đề, nội dung xem trước và tệp đính kèm cũng phải nằm trong phạm vi được phép, không chỉ trang cuối cùng sau đăng nhập.

## 7. Ngoại lệ thường làm lẫn ba vai trò

| Tình huống | Xử lý vận hành cần đặc tả | Dấu vết cần giữ |
|---|---|---|
| Hai lịch cùng một người bệnh, một khoản đặt cọc | Xác minh lịch nào còn hiệu lực; không nhân đôi khoản nhận hoặc coi tiền cọc là dịch vụ đã thực hiện | Liên kết lịch cũ/mới, quyết định giữ, chuyển hoặc hoàn được duyệt |
| Một người nộp cho hai người bệnh | Phân bổ số tiền theo từng người và từng phạm vi cho phép; người này không được xem hồ sơ người kia qua màn hình tổng | Chi tiết phân bổ, phạm vi chỉ dẫn và phần dư của từng nguồn |
| Hai người lần lượt nộp hộ cùng một phần tự trả | Kiểm tra số còn thiếu ngay khi phân bổ; khoản đến sau có thể dư, không chuyển sang bên chịu khác | Hai nguồn nhận độc lập, thời điểm áp dụng và số chưa phân bổ |
| Phát hiện hồ sơ người bệnh trùng | Bộ phận được phân quyền rà soát và phê duyệt trước khi gộp; lập liên kết hồ sơ cũ/mới | Ai duyệt, lý do, mã nguồn; giữ nguyên chủ thể nộp và căn cứ trách nhiệm của từng giao dịch |
| Gộp hồ sơ làm các khoản tiền cùng xuất hiện | Đối chiếu từng khoản thực nhận; không suy ra hai phiếu thu là giao dịch trùng chỉ vì sau gộp cùng người bệnh | Tham chiếu kênh, lịch sử phân bổ, bảng ánh xạ hồ sơ; căn cứ xác định giao dịch ghi lặp nếu có |
| Bảo hiểm chấp nhận ít hơn dự kiến | Tạo chênh lệch cần giải quyết, xác minh căn cứ và thông báo qua luồng được phép; không tự đẩy sang người bệnh hoặc người nộp trước đó | Bản phản hồi, phiên bản phân bổ, quyết định xử lý và người xác nhận |
| Người nộp muốn chuyển tiền dư cho người bệnh khác | Tạm dừng chuyển; kiểm tra chủ thể, chỉ dẫn sử dụng tiền, quyền phê duyệt và trạng thái hoàn đang có | Yêu cầu, quyết định, phân bổ gốc và mới nếu được duyệt |
| Người bệnh và người nộp tranh chấp bên nhận hoàn | Giữ hồ sơ ở trạng thái cần xử lý; không tự kết luận quyền sở hữu hoặc chi tiền cho người xuất trình phiếu đầu tiên | Nguồn tiền, chứng từ, phạm vi nộp hộ, quyết định có thẩm quyền |
| Kết quả có phiên bản điều chỉnh | Giữ chuỗi kết quả gốc và bản thay thế; xác minh lại người được nhận. Chỉ điều chỉnh phí khi có sự kiện tài chính được duyệt riêng | Mã kết quả, phiên bản, căn cứ phát hành; liên kết điều chỉnh tài chính nếu thực sự có |
| Khoản nhận bị báo không thành công sau khi đã phân bổ | Chuyển đối soát theo quy trình; không xóa dữ liệu, không tự tạo khoản thu mới để che chênh lệch | Sự kiện kênh, quyết định xác nhận/đảo và phần trách nhiệm được mở lại nếu có |

Việc gộp hai hồ sơ người bệnh không gộp hai người nộp thành một người, không tự hợp nhất quyền truy cập và không biến mọi khoản tặng thành tài sản chung có thể bù trừ tự do. Tương tự, việc sửa kết quả không tự chứng minh đã thu sai hoặc phải hoàn tiền; hai luồng cần căn cứ và thẩm quyền riêng.

## 8. Quy tắc nghiệp vụ và kiểm soát cần đưa vào đặc tả

### 8.1. Các bất biến trong phạm vi bài học

1. Mỗi khoản phân bổ tiền phải truy được về khoản nhận, dòng phí, bên chịu phí được thanh toán và phiên bản căn cứ.
2. Một khoản tiền đã hoàn không đồng thời còn ở số dư có thể sử dụng. Khoản đang chờ hoàn cần được giữ chỗ theo quy trình để tránh vừa phân bổ tiếp vừa hoàn.
3. Không phân bổ vượt số tiền thực nhận khả dụng; không phân bổ vượt phần trách nhiệm còn phải thu nếu không có nghiệp vụ tạm ứng riêng được xác định rõ.
4. Tiền không rõ mục đích hoặc khoản dư có trạng thái và người xử lý; không ép bằng không bằng cách phân vào một bên tùy ý.
5. Người nộp hộ không trở thành bên chịu số nợ còn lại chỉ do đã nộp một lần. Thay đổi trách nhiệm phải có căn cứ riêng, không phải sửa tên trên chứng từ thu.
6. Chứng từ gốc và sự kiện điều chỉnh được giữ liên kết. Không xóa hoặc sửa lịch sử để thay người nộp, che phí đã hủy hay làm mất phiên bản phân bổ trước.
7. Trạng thái “đã thu đủ” phải nêu phạm vi: đủ phần người bệnh, đủ một dòng phí hay đủ toàn bộ lượt. Trong tình huống, đủ phần người bệnh vẫn còn công nợ tổ chức.
8. Quyết định được xem/nhận dữ liệu kiểm tra độc lập với quyết định được nộp tiền. Quyền phải được kiểm tra lại khi yêu cầu, không chỉ khi tạo quan hệ người thân ban đầu.

### 8.2. Phân công và điểm bàn giao

- **Tiếp nhận:** xác định đúng hồ sơ, lịch, lượt; chuyển yêu cầu xử lý trùng sang người có thẩm quyền, không sửa người bệnh theo tên người chuyển tiền.
- **Bộ phận xác nhận quyền lợi/phân bổ:** xác định phạm vi từng bên chịu, trạng thái dự kiến hay xác nhận và căn cứ của phiên bản hiện hành.
- **Thu ngân:** ghi người nộp, nhận và phân bổ đúng chỉ dẫn; chuyển khoản dư và bất thường tới đúng người xử lý.
- **Quản lý dịch vụ và bộ phận phụ trách phí:** xác nhận trạng thái thực hiện, căn cứ hủy và điều chỉnh phí trong phạm vi thẩm quyền.
- **Người duyệt hoàn độc lập:** kiểm tra nguồn, giới hạn, người nhận và nguy cơ trùng; không để người tạo yêu cầu tự duyệt toàn bộ chu trình.
- **Đối soát/công nợ:** đối chiếu kênh tiền, số dư, tiền hoàn và số còn phải thu từng bên; theo dõi hồ sơ chưa giải quyết.
- **Bộ phận phụ trách quyền truy cập:** xác minh yêu cầu nhận bảng kê/kết quả, phạm vi và hiệu lực căn cứ, tách khỏi quyền thu tiền.

Điểm bàn giao phải mang mã đối tượng và trạng thái, không chỉ lời nhắn “người nhà đã đóng tiền”. Ví dụ bàn giao đúng: “`SIM-PAY-2810` thực nhận 1.000.000; đã áp 800.000 vào phần người bệnh của `SIM-RESP-2810-v1`; còn 200.000 chưa phân bổ; chưa có quyền nhận kết quả cho người nộp”.

## Lỗi thường gặp và cách sửa

| Sai sót | Hậu quả | Cách khắc phục |
|---|---|---|
| Chỉ có một trường “người thanh toán” | Không biết ai đưa tiền, ai chịu phí, ai nhận dịch vụ | Tách ba vai trò và định nghĩa rõ từng trường trên màn hình, báo cáo, chứng từ |
| Tên trên chuyển tiền ghi đè tên người bệnh | Gắn sai lịch, lượt hoặc kết quả | Sửa sai qua luồng danh tính có thẩm quyền; thông tin kênh là thuộc tính giao dịch, không là nguồn thay danh tính |
| Hiển thị “còn nợ” bằng phí trừ mọi tiền đã nhận | Giảm sai công nợ khi còn tiền chưa phân bổ | Tách số tiền nhận, phân bổ, dư, hoàn và số còn phải thu theo bên |
| Gắn bảo hiểm là bên chịu toàn bộ khi có thẻ | Che phần chờ xác nhận hoặc bị từ chối | Ghi trạng thái, căn cứ và phiên bản phân bổ; có hàng đợi xử lý chênh lệch |
| Có phiếu thu là được xem kết quả | Tiết lộ dữ liệu ngoài phạm vi | Kiểm tra quyền riêng và kiểm thử cả thông báo, tệp xuất lẫn liên kết tải |
| Hoàn luôn cho người bệnh hoặc người cầm phiếu | Có thể trả sai chủ thể hoặc hoàn trùng | Kiểm tra nguồn, phạm vi nộp hộ và phê duyệt theo hồ sơ; tranh chấp phải chuyển xử lý |
| Hủy phí bằng cách sửa giảm số tiền phiếu thu | Không còn giải thích được tiền thật đã nhận và đã hoàn | Giữ khoản nhận gốc, điều chỉnh phí và phân bổ, liên kết khoản hoàn thực tế |
| Gộp hồ sơ tự động hợp nhất quyền và tiền dư | Dùng tiền sai mục đích, lộ dữ liệu | Giữ nguồn, rà soát quyền theo từng căn cứ và đối chiếu trước/sau gộp có phê duyệt |

## Bài thực hành

### Bài tập 1. Đọc đúng người nộp hộ

`SIM-PT-2811` có phần tự trả đã xác nhận 350.000 đồng. Đồng nghiệp `SIM-RP-2811` nộp hộ đúng 350.000 đồng bằng tiền của mình, không có ủy quyền nhận kết quả. Không có bên thứ ba chịu phí trong ca này.

Hãy ghi ba vai trò; xác định công nợ còn lại của người bệnh; nêu cách xử lý nếu người nộp yêu cầu toàn bộ kết quả vì đã trả đủ tiền.

### Bài tập 2. Hai nguồn nộp và hủy một phần

Đây là ca độc lập với tình huống xuyên suốt. Dịch vụ X có giá 900.000 đồng, người bệnh `SIM-PT-2812` chịu 300.000 đồng, tổ chức `SIM-ORG-2812` chịu 600.000 đồng; hai phần đều đã xác nhận. Người bệnh nộp 100.000 đồng trước; người bạn `SIM-RP-2812` nộp hộ 250.000 đồng sau với chỉ dẫn chỉ trả phần tự trả còn thiếu. Chưa có tiền từ tổ chức, không có khoản thu khác.

Sau đó có điều chỉnh giảm phí được duyệt 150.000 đồng, gồm giảm phần người bệnh 50.000 và phần tổ chức 100.000. Trong ca giả lập này, quy tắc phân bổ được xác định trước: giữ 100.000 đồng từ khoản người bệnh đã nộp vào phần tự trả; giảm 50.000 đồng đang phân bổ từ khoản bạn nộp. Phần dư được duyệt hoàn về nguồn của người bạn; đến thời điểm cần tính thì hoàn chưa thực chi.

Hãy xác định sau hai lần nộp và sau điều chỉnh: tiền đang phân bổ từng nguồn, số chưa phân bổ, công nợ từng bên, tiền thực giữ và số có thể đề xuất hoàn từ khoản người bạn. Không cộng ca này với ca `SIM-PT-2810`.

### Bài tập 3. Chọn điểm phải dừng

Một khoản tiền chuyển tới có tên người gửi gần giống hai hồ sơ đang chờ rà soát trùng. Nhân viên đề nghị gộp ngay hai hồ sơ, áp tiền vào mọi khoản nợ và gửi bảng kê cùng kết quả cho người gửi. Hãy chỉ ra ba quyết định độc lập cần xác minh trước, người xử lý từng quyết định và dấu vết cần lưu.

### Bài tập 4. Thiết kế nghiệm thu khi có sự kiện lặp và quyền hết hạn

Ca độc lập: `SIM-PT-2813` có lượt `SIM-ENC-2813`, chỉ một dòng phí 500.000 đồng do người bệnh chịu toàn bộ, đã xác nhận. `SIM-RP-2813` nộp hộ đúng 500.000 đồng từ tiền của mình theo chỉ dẫn trả phần này. Kênh đã xác nhận một khoản nhận `SIM-PAY-2813`, nhưng cùng thông báo xác nhận tới hệ thống hai lần với cùng tham chiếu. Sau đó, điều chỉnh giảm phí 200.000 đồng được duyệt; phần tiền tương ứng đã đảo phân bổ và được giữ chỗ chờ hoàn về nguồn gốc. Chưa có thực chi hoàn, không có khoản nhận hay điều chỉnh khác.

Người nộp từng có căn cứ nhận bản kết quả v1 nhưng căn cứ đó đã hết hạn. Nay bản kết quả v2 thay thế v1 được phát hành có lưu liên kết phiên bản; không có căn cứ mới và sự kiện sửa kết quả không kèm điều chỉnh phí nào khác.

Hãy lập: (a) bảng số cuối gồm phí ròng, tiền nhận, tiền phân bổ, tiền chưa phân bổ/giữ chỗ, tiền đã hoàn, tiền thực giữ và công nợ; (b) bốn tiêu chí Given–When–Then cho thông báo nhận lặp, hoàn còn chờ, yêu cầu nhận v2 và truy vết điều chỉnh; (c) các liên kết tối thiểu phải bàn giao cho đối soát và bộ phận quyền truy cập, không kèm nội dung kết quả.

### Gợi ý tự đối chiếu

<details>
<summary>Mở sau khi đã tự giải các bài tập</summary>

**Bài 1:** Người bệnh và bên chịu phần tự trả đều là `SIM-PT-2811`; người nộp là `SIM-RP-2811`. Công nợ phần đã xác nhận sau phân bổ là 0. Nộp đủ không tạo quyền nhận kết quả. Yêu cầu nhận kết quả chuyển qua luồng xác minh quyền riêng; chỉ xác nhận khoản nộp trong phạm vi được phép.

**Bài 2, sau hai lần nộp:** khoản của người bệnh phân bổ 100.000; khoản người bạn phân bổ 200.000, dư 50.000. Người bệnh còn nợ 0, tổ chức còn nợ 600.000. Tiền thực giữ 350.000, trong đó phân bổ 300.000 và chưa phân bổ 50.000.

**Bài 2, sau điều chỉnh và trước thực chi hoàn:** phí ròng 750.000; trách nhiệm người bệnh 250.000, tổ chức 500.000. Khoản người bệnh vẫn phân bổ 100.000; khoản người bạn chỉ phân bổ 150.000, chưa phân bổ 100.000, gồm dư cũ 50.000 và phần giải phóng 50.000. Công nợ người bệnh 0, tổ chức 500.000. Tiền thực giữ vẫn 350.000; số đề xuất hoàn từ nguồn người bạn là 100.000. Nếu sau đó hoàn thực chi thành công 100.000 thì tiền ròng giữ lại 250.000, chưa phân bổ 0; khoản nhận gốc 250.000 của người bạn vẫn được lưu cùng liên kết hoàn.

**Bài 3:** (1) Danh tính và việc gộp hồ sơ cần bộ phận có thẩm quyền rà soát, phê duyệt, giữ ánh xạ và lịch sử hồ sơ. (2) Khoản tiền dành cho ai và phần trách nhiệm nào cần quầy thu/đối soát xác minh nguồn, chỉ dẫn, đối tượng và căn cứ phân bổ; tên gần giống không đủ. (3) Người gửi được nhận thông tin nào cần xác minh quyền truy cập riêng, mục đích và phạm vi; lưu quyết định chia sẻ hoặc từ chối. Không thực hiện chuỗi hành động chỉ vì tiền đã tới.

**Bài 4:**

| Chỉ tiêu | Số cuối, đồng | Giải thích |
|---|---:|---|
| Phí ròng | 300.000 | Phí gốc 500.000 giảm theo quyết định 200.000 |
| Tiền nhận gộp | 500.000 | Hai thông báo cùng tham chiếu chỉ xác nhận một khoản nhận |
| Đang phân bổ | 300.000 | Đã giải phóng 200.000 khỏi phân bổ gốc |
| Chưa phân bổ | 200.000 | Toàn bộ được giữ chỗ chờ hoàn, không dùng tiếp |
| Đã hoàn thực chi | 0 | Duyệt hoàn không phải xác nhận tiền đã ra |
| Tiền thực giữ | 500.000 | Chưa phát sinh thực chi hoàn |
| Công nợ người bệnh | 0 | Phí ròng đã được phân bổ đủ; không có bên chịu phí khác |

Bốn tiêu chí nghiệm thu gợi ý:

1. **Given** `SIM-PAY-2813` đã ghi nhận 500.000, **When** nhận lại thông báo cùng tham chiếu, **Then** tiền nhận vẫn 500.000 và không có phân bổ thứ hai; số lần thông báo không phải số giao dịch thực nhận.
2. **Given** 200.000 đã giữ chỗ chờ hoàn, **When** xem bảng đối chiếu trước thực chi, **Then** tiền giữ vẫn 500.000, đã hoàn 0 và không thể phân bổ lại 200.000; tránh vừa dùng vừa hoàn cùng nguồn tiền.
3. **Given** căn cứ nhận v1 đã hết hạn và không có căn cứ mới, **When** người nộp yêu cầu v2, **Then** không phát hành v2 cho họ, chuyển xác minh và lưu quyết định; quyền cũ và khoản nộp không tạo quyền mới.
4. **Given** phí đã giảm và kết quả có v2, **When** rà soát lịch sử, **Then** truy được khoản nhận gốc, phân bổ gốc, sự kiện đảo 200.000, căn cứ giảm phí, hồ sơ hoàn đang chờ và liên kết v1/v2 riêng; không phát sinh giảm phí thêm chỉ vì kết quả được thay thế.

Đối soát nhận mã người bệnh/lượt, dòng phí và phiên bản trách nhiệm, khoản nhận/tham chiếu kênh, phân bổ/đảo, căn cứ giảm phí, hồ sơ giữ chỗ và hoàn. Bộ phận quyền truy cập nhận mã yêu cầu, chủ thể yêu cầu, mã kết quả v1/v2, căn cứ đã hết hạn, mục đích và quyết định xử lý. Các liên kết đủ truy vết nhưng không cần chép nội dung kết quả sang hồ sơ thu tiền.

</details>

## Câu hỏi tự kiểm tra

1. Một người bệnh tự nộp phần tự trả có thể giữ đồng thời cả ba vai trò không? Vì sao vẫn phải tách trường dữ liệu?
2. Vì sao số tiền chuyển tới chưa chắc bằng số tiền được dùng để giảm công nợ của lượt khám?
3. Khi nào nhãn “đã thu đủ” gây hiểu sai trong lượt có nhiều bên chịu phí?
4. Nếu hồ sơ người bệnh được gộp có phê duyệt, các khoản nộp và quyền truy cập có tự gộp theo không?
5. Bản kết quả được điều chỉnh có tự làm phát sinh hoàn tiền hoặc quyền gửi bản mới cho người từng nộp hộ không?
6. Vì sao cần giữ cả phiên bản phân bổ trách nhiệm cũ lẫn phiên bản hiện hành, nhưng không cộng cả hai khi tính công nợ?

<details>
<summary>Đáp án gợi ý cho sáu câu hỏi tự kiểm tra</summary>

1. **Có.** Một chủ thể có thể vừa nhận dịch vụ, vừa nộp tiền, vừa chịu phần phí đó. Tách trường giúp biểu diễn đúng khi người nộp hoặc bên chịu phí thay đổi, không buộc ba vai trò luôn là một.
2. Tiền có thể chưa xác nhận thực nhận, chưa rõ mục đích hoặc vượt phần được phép thanh toán. Chỉ số thực nhận được phân bổ hợp lệ vào phần trách nhiệm hiện hành mới giảm công nợ tương ứng; tiền dư phải theo dõi riêng.
3. Nhãn không nêu phạm vi có thể làm người đọc tưởng cả lượt đã hết nợ, dù mới đủ phần tự trả hoặc một dòng phí. Cần ghi rõ phạm vi và số còn phải thu của từng bên, không dùng tiền dư để che phần chưa thanh toán.
4. **Không.** Gộp hồ sơ là quyết định về danh tính, cần giữ ánh xạ và phê duyệt. Nguồn tiền, chỉ dẫn sử dụng, các khoản nhận độc lập và căn cứ quyền riêng vẫn cần đối chiếu, không hợp nhất tự động.
5. **Không.** Điều chỉnh phí cần căn cứ tài chính được duyệt riêng; gửi kết quả cần căn cứ quyền còn hiệu lực tại thời điểm yêu cầu hoặc phát hành. Chuỗi phiên bản kết quả chỉ giúp truy vết thay đổi, không giải quyết thay hai quyết định này.
6. Bản cũ giải thích số đã dùng tại thời điểm trước và liên kết các sự kiện điều chỉnh; bản hiện hành quyết định phần trách nhiệm còn hiệu lực. Cộng hai bản sẽ đếm trùng cùng khoản phí thay vì phản ánh việc thay thế.

</details>

## Checklist trước khi xuất bản

- [ ] Mỗi khoản nhận xác định riêng người bệnh, chủ thể nộp, người thao tác nếu có và bên có phần trách nhiệm được thanh toán.
- [ ] Liên kết hồ sơ, lịch hẹn, lượt khám, chỉ định/dịch vụ, dòng phí và kết quả không bị thay bằng mã phiếu thu hoặc tên trên chuyển tiền.
- [ ] Bảng trách nhiệm có căn cứ, trạng thái và phiên bản; phần dự kiến không trình bày như phần đã xác nhận hoặc tiền đã nhận.
- [ ] Từng phân bổ tiền truy được nguồn, dòng phí, bên chịu phí và chỉ dẫn; không vượt số thực nhận khả dụng hoặc phần còn thiếu hợp lệ.
- [ ] Tiền dư và tiền giữ chỗ chờ hoàn có số tiền, nguồn và người xử lý; không bị bù sang bên khác hoặc sử dụng lại khi đang chờ hoàn.
- [ ] Sau hủy dịch vụ đã thu, giữ khoản nhận gốc, căn cứ hủy, phiên bản trách nhiệm mới và sự kiện đảo phân bổ đúng nguồn.
- [ ] Bảng đối chiếu phân biệt rõ hoàn đề xuất, đã duyệt và thực chi; tiền thực giữ chỉ giảm khi có căn cứ thực chi trong ca.
- [ ] Kiểm thử thông báo nhận/hoàn gửi lặp không nhân đôi giao dịch, phân bổ hoặc số đã hoàn.
- [ ] Số còn phải thu được trình bày theo từng bên và chỉ dùng phiên bản hiện hành; nhãn “đủ” nêu đúng phạm vi.
- [ ] Trường hợp trùng lịch, nghi trùng hồ sơ, tranh chấp người nhận hoàn hoặc thiếu căn cứ được chuyển đúng vai trò; gộp hồ sơ cần phê duyệt và lưu ánh xạ.
- [ ] Quyền xem bảng kê/kết quả, thông báo và tệp tải được xác minh riêng tại thời điểm sử dụng; thanh toán, quan hệ người thân và kết quả v1 không tự cấp quyền với v2.
- [ ] Dữ liệu, khoản thu/hoàn và quy tắc trong bài đều giả lập; không có thông tin cá nhân thật, chứng từ thật hay hướng dẫn pháp lý, tài chính, chẩn đoán hoặc điều trị.

## Ghi nhớ

Kết luận thực hành: **đúng người bệnh, đúng người nộp, đúng bên chịu phí và đúng người được nhận thông tin** là bốn kết quả cần kiểm chứng riêng. Một phiếu thu thành công chỉ chứng minh được phạm vi tài chính đã được ghi nhận, không giải quyết thay ba vấn đề còn lại.

## Tài liệu tham khảo

Các nguồn dưới đây là tài liệu chính thức HL7 FHIR R4, dùng để đối chiếu cách tách khái niệm khi phân tích trao đổi dữ liệu. Các bảng phân bổ, trạng thái nội bộ, phép tính, quy tắc hoàn và phân quyền cụ thể trong bài là thiết kế tình huống giả lập, không được hiểu là quy định của FHIR hay quy định pháp luật.

- [HL7 FHIR R4: Patient](https://hl7.org/fhir/R4/patient.html) mô tả thông tin hành chính về đối tượng nhận dịch vụ. Phù hợp để phân biệt người bệnh với người tới nộp hộ.
- [HL7 FHIR R4: RelatedPerson](https://hl7.org/fhir/R4/relatedperson.html) mô tả người có quan hệ với người bệnh. Việc biểu diễn quan hệ là một khái niệm khác với quyết định cấp quyền cho một yêu cầu truy cập cụ thể.
- [HL7 FHIR R4: Account, định nghĩa chi tiết](https://hl7.org/fhir/R4/account-definitions.html) trình bày các khái niệm tài khoản, đối tượng phát sinh chi phí và phạm vi chi trả. Mô hình phân tích cần tiếp tục làm rõ giao dịch nhận tiền và phân bổ của hệ thống triển khai, không chỉ ghi một trường người trả.
- [HL7 FHIR R4: Coverage](https://hl7.org/fhir/R4/coverage.html) bao gồm bảo hiểm và hình thức tự chi trả; tài liệu cũng phân biệt tự chi trả với bảo đảm cho tài khoản. Sự tồn tại của thông tin Coverage không thay thế việc xác nhận giá trị phải trả của từng giao dịch.
- [HL7 FHIR R4: Consent](https://hl7.org/fhir/R4/consent.html) biểu diễn lựa chọn cho phép hoặc từ chối hành động trong phạm vi chính sách, mục đích và thời hạn. Không xem một bản ghi kỹ thuật là cơ chế tự thực thi toàn bộ kiểm soát truy cập.
