# Một giao dịch thanh toán cho nhiều lượt khám hoặc nhiều người bệnh

> **Trọng tâm bài học:** Mô hình hóa một nguồn thanh toán đã xác nhận thành nhiều dòng phân bổ đúng khoản phải thu, đúng bên chịu và đúng phiên bản, thay vì coi mỗi dòng là một lần nhận tiền mới. **Nguyên tắc cốt lõi:** Chỉ ghi bộ phân bổ đã được duyệt độc lập và kiểm tra lại tại điểm ghi; phần chưa rõ phải được giữ riêng, còn mỗi người bệnh chỉ nhận thông tin trong phạm vi của mình.

## Mục tiêu học tập

- Phân biệt giao dịch nguồn, dòng phân bổ, khoản phải thu và nghĩa vụ của từng bên trong quan hệ nhiều lượt hoặc nhiều người bệnh.
- Lập bảng phân bổ một nguồn cho ít nhất ba đích, tính phần còn lại và kiểm chứng bất biến bảo toàn tiền nguồn.
- Thiết kế điểm dừng khi quyền, số dư hoặc phiên bản thay đổi; kiểm chứng người lập không tự duyệt và yêu cầu gửi lại không bị ghi trùng.
- Xác định nội dung đầu ra riêng cho người nộp tiền, từng người bệnh và người đối soát mà không mở quyền xem chéo.
- Mô tả dấu vết đảo, giữ chỗ và xác nhận hoàn khi hủy dịch vụ; tách điều chỉnh kết quả hoặc hồ sơ trùng khỏi quyết định phân bổ tài chính.

## 1. Phạm vi nghiệp vụ

Một người có thể đề nghị thanh toán phần phải trả của hai lượt khám của mình trong một lần. Một bên chi trả cũng có thể đề nghị thanh toán cho nhiều người bệnh trong cùng một giao dịch. Khó khăn của cơ sở y tế nằm ở việc xác định **tiền được ghi nhận một lần nhưng được phân bổ cho những nghĩa vụ thanh toán nào, theo căn cứ và quyền hạn nào**.

Bài học thuộc nghiệp vụ thu tiền của BUSINESS_DOMAIN_HEALTHCARE. Nội dung tập trung vào liên kết giữa giao dịch thanh toán, khoản phải thu, lượt khám và bên chịu tiền. Kiến thức BA nền tảng không được trình bày lại. Tất cả mã, chủ thể, chứng từ và số tiền bên dưới đều giả lập; đơn vị là VND, không phát sinh giao dịch thật. Các quy tắc phê duyệt, ngưỡng và trạng thái là thiết kế minh họa cần được cơ sở xác nhận, không phải quy định tài chính, pháp lý hay hướng dẫn sử dụng phương tiện thanh toán.

Bài không hướng dẫn chẩn đoán, điều trị, thu tiền thật, chuyển tiền, sử dụng thông tin thẻ hoặc truy cập hồ sơ ngoài quyền hạn.

## 2. Phân biệt các đối tượng trước khi ghép khoản thanh toán

| Đối tượng | Ý nghĩa trong bài | Không được suy diễn |
|---|---|---|
| Hồ sơ người bệnh | Định danh người được phục vụ, quản lý trong miền hồ sơ | Cùng người nộp tiền không chứng minh cùng người bệnh |
| Lịch hẹn | Kế hoạch tiếp nhận trong tương lai | Hai lịch hẹn chưa chắc là hai lượt thực tế hoặc hai khoản phải thu |
| Lượt khám | Một lần phục vụ được ghi nhận theo quy trình của cơ sở | Thanh toán xong không đồng nghĩa lượt đã hoàn thành |
| Chỉ định dịch vụ | Yêu cầu cung cấp dịch vụ liên quan đến lượt | Một dòng phân bổ không được tạo, hủy hay thực hiện chỉ định |
| Kết quả | Thông tin đầu ra có quản lý phiên bản và quyền truy cập riêng | Người trả tiền không tự có quyền xem kết quả |
| Khoản phải thu | Số tiền còn phải thanh toán của một bên, theo căn cứ và phiên bản xác định | Tổng phí của lượt không luôn bằng phần người bệnh phải trả |
| Giao dịch nguồn | Bản ghi nghiệp vụ về một lần thanh toán đã được nguồn có thẩm quyền xác nhận trong mô phỏng | Yêu cầu thanh toán hoặc lời khai đã trả chưa đủ để đánh dấu đã nhận |
| Dòng phân bổ | Phần của giao dịch nguồn được áp vào đúng một khoản phải thu | Mỗi dòng không phải một giao dịch nhận tiền mới |
| Nhóm thanh toán | Tập mục tiêu được đề xuất thanh toán cùng nhau | Không phải hồ sơ người bệnh chung, không phải quyền xem chéo |

Một khoản phải thu có thể được thanh toán bằng nhiều giao dịch khác nhau. Vì vậy quan hệ tổng thể có thể là nhiều-nhiều, được tách qua dòng phân bổ. Bài này đi sâu chiều **một giao dịch nguồn đến nhiều khoản phải thu**. Không đặt duy nhất một `encounter_id` hoặc một `patient_id` trên giao dịch nguồn rồi dùng nó thay cho toàn bộ chi tiết.

Định danh người nộp tiền, bên chịu nghĩa vụ và người bệnh là ba vai trò độc lập. Người nộp tiền có thể thanh toán thay trong phạm vi đã được xác nhận, nhưng thao tác đó không tự thay đổi ai là bên chịu tiền và không tạo quyền truy cập bệnh án.

## 3. Mô hình liên kết tối thiểu

```mermaid
flowchart LR
    P["Giao dịch nguồn đã xác nhận"] --> A1["Dòng phân bổ 1"]
    P --> A2["Dòng phân bổ 2"]
    P --> A3["Dòng phân bổ 3"]
    P --> U["Phần chưa phân bổ"]
    A1 --> R1["Khoản phải thu thứ nhất"]
    A2 --> R2["Khoản phải thu thứ hai"]
    A3 --> R3["Khoản phải thu thứ ba"]
    R1 --> E1["Lượt thứ nhất"]
    R2 --> E2["Lượt thứ hai"]
    R3 --> E3["Lượt thứ ba"]
    E1 --> N1["Hồ sơ giả lập A"]
    E2 --> N1
    E3 --> N2["Hồ sơ giả lập B"]
```

Đây là sơ đồ quan hệ nghiệp vụ nội bộ dành cho người phân tích được phép xem bộ dữ liệu giả lập. Nó không mô tả màn hình hay nội dung phiếu dành cho người nộp tiền. Trên giao diện thanh toán giới hạn, các quan hệ đến hồ sơ được thay bằng mã tham chiếu không tiết lộ danh tính.

| Bản ghi | Dữ liệu nghiệp vụ cần nắm | Kiểm soát chính |
|---|---|---|
| Giao dịch nguồn | Mã nội bộ, tham chiếu nguồn, số tiền, tiền tệ, trạng thái xác nhận, cơ sở nhận | Một sự kiện nhận tiền chỉ được ghi nhận một lần |
| Yêu cầu phân bổ | Mã yêu cầu, phiên bản, danh sách mục tiêu, số tiền từng mục, căn cứ chỉ định phạm vi | Yêu cầu thay đổi phải được xem xét lại theo phiên bản |
| Dòng phân bổ đã ghi sổ | Mã dòng, giao dịch nguồn, khoản phải thu đích, số tiền, người duyệt, thời điểm, phiên bản công nợ | Không sửa đích hoặc số tiền đã ghi sổ bằng cách ghi đè |
| Khoản phải thu đích | Mã đích, lượt liên quan, bên chịu, giá trị nghĩa vụ, số đã thanh toán, số dư và phiên bản | Không áp tiền vượt phần còn được phép thanh toán |
| Khoản chưa phân bổ | Giao dịch nguồn, số tiền còn lại, lý do, vụ việc đối soát, người phụ trách | Không tự gắn người bệnh khi chưa có căn cứ |
| Quyền thực hiện | Chủ thể, mục đích, phạm vi đích được phép, hiệu lực, người xác nhận | Kiểm tra lại khi duyệt, ghi sổ và xuất thông tin |
| Dấu vết điều chỉnh | Liên kết dòng gốc, dòng đảo, dòng thay thế và lý do | Truy được diễn biến mà không xóa lịch sử |

`Mã tham chiếu không tiết lộ danh tính` trong bài là mã mờ do hệ thống cấp, chẳng hạn `Q-8C7` hoặc `Q-K4M`. Mã không chứa tên, ngày sinh, số điện thoại hay cấu trúc để người dùng suy ra quan hệ giữa những người bệnh. Có mã không có nghĩa là được phép truy cập; hệ thống vẫn phải kiểm tra quyền đối với mục tiêu đó.

Danh sách đích không nên được tạo bằng cách cho người nộp tiền tìm tên người bệnh trên toàn cơ sở. Bộ phận được phân quyền xác nhận phạm vi hỗ trợ từng người bệnh và cấp đúng mục tiêu thanh toán cần thiết. Nếu thiếu quyền hoặc căn cứ, dừng nhánh liên quan và chuyển xử lý theo quy trình nội bộ.

## 4. Các bất biến để đối soát một giao dịch

Các công thức dưới đây là quy tắc của mô hình học tập, không phải sơ đồ hạch toán kế toán.

### 4.1. Bảo toàn số tiền nguồn

Với một giao dịch nguồn đã xác nhận:

```text
Tổng tiền nguồn đã xác nhận
  = Tổng phân bổ còn hiệu lực
  + Tiền khả dụng chưa phân bổ
  + Tiền giữ chỗ cho yêu cầu hoàn đang chờ
  + Tiền đã hoàn được xác nhận
```

Các vế là những phần không chồng lấn của cùng một nguồn. Tiền giữ chỗ chờ hoàn được tách khỏi tiền khả dụng để không bị vừa phân bổ vừa hoàn. Tiền đã hoàn chỉ tăng khi có bằng chứng hoàn hoàn tất trong mô phỏng; phê duyệt đề nghị hoàn chưa phải đã hoàn.

Giá trị giao dịch gốc không bị sửa nhỏ đi sau khi hoàn. Dòng đảo phân bổ làm giảm phân bổ còn hiệu lực và đưa phần tương ứng về trạng thái chờ xử lý thích hợp, không tạo một lần nhận tiền mới. Bài giả định không có phí thanh toán, ngoại tệ hoặc tranh chấp giao dịch nguồn; nếu có thì cần mô hình riêng được phê duyệt.

### 4.2. Không thanh toán lấn nghĩa vụ bên khác

Với mỗi khoản phải thu đích:

```text
Dư còn phải thu của bên chịu
  = Nghĩa vụ của bên chịu theo phiên bản đã duyệt
  - Tổng tiền được phân bổ còn hiệu lực từ mọi nguồn cho khoản đó
```

Giả sử lượt có phí 600.000, trong đó người bệnh chịu 420.000 và bảo hiểm chịu 180.000 theo dữ liệu mô phỏng đã duyệt. Một đề nghị thanh toán thay phần người bệnh chỉ được áp vào 420.000 còn phải thu của phần này. Không dùng tiền thừa của nhóm để xóa luôn 180.000 của bảo hiểm. Khoản bảo hiểm được phân công chịu tiền cũng chưa phải khoản bảo hiểm đã trả.

### 4.3. Các bất biến khác

1. Mỗi dòng phân bổ có một đích duy nhất, một bên chịu xác định và một số tiền dương. Dòng đảo là sự kiện riêng có liên kết về dòng gốc.
2. Tổng các dòng đề xuất không vượt tiền nguồn khả dụng. Mỗi dòng cũng không vượt số dư đích hiện hành.
3. Mỗi lần duyệt phải gắn đúng phiên bản đề xuất và các phiên bản công nợ được kiểm tra. Phiên bản thay đổi làm cho đề xuất cũ cần được kiểm tra lại.
4. Cùng một yêu cầu gửi lại không tạo thêm nhận tiền, dòng phân bổ hay chứng từ mới. Sự kiện nguồn trùng được đưa về cùng bản ghi đã xử lý.
5. Tổng nhận tiền tính theo giao dịch nguồn duy nhất; tổng đã thanh toán cho từng lượt tính theo dòng phân bổ còn hiệu lực. Hai loại tổng không cộng dồn với nhau.
6. Quyền đối với đích A không kéo theo quyền đối với đích B dù cùng giao dịch nguồn.
7. Không đổi hồ sơ người bệnh, lịch hẹn, chỉ định, kết quả hoặc trạng thái hoàn thành lượt chỉ để làm cho tổng thanh toán khớp.
8. Đề nghị thanh toán nhiều người không phải bằng chứng để gộp hồ sơ trùng hoặc xác lập quan hệ đại diện giữa họ.

## 5. Tách trạng thái nguồn tiền và trạng thái phân bổ

Một nhãn `PAID` cho cả nhóm làm mất thông tin quan trọng. Cần ít nhất hai trục độc lập:

| Trục | Trạng thái minh họa | Câu hỏi trả lời |
|---|---|---|
| Nguồn tiền | Chờ xác nhận, đã xác nhận, có vấn đề cần đối soát | Có căn cứ ghi nhận tiền nguồn hay chưa? |
| Đề xuất phân bổ | Nháp, chờ duyệt, được duyệt, hết hiệu lực do đổi phiên bản, bị từ chối | Đã có quyết định đúng thẩm quyền cho danh sách đích này chưa? |
| Kết quả phân bổ | Chưa phân bổ, phân bổ một phần, phân bổ hết, đã điều chỉnh | Tiền nguồn đang được áp vào đâu? |
| Khoản phải thu | Chưa thanh toán, thanh toán một phần, đủ phần của bên chịu, cần xử lý điều chỉnh | Đích cụ thể còn thiếu bao nhiêu? |
| Vụ việc chưa rõ | Mở, đang xác minh, đã có quyết định, đã đóng | Ai đang chịu trách nhiệm xử lý khoản chưa xác định? |

Nguồn đã xác nhận nhưng mới phân bổ một phần là trạng thái hợp lệ. Không được biến khoản chưa xác định thành một khoản phải thu giả để làm trạng thái nhóm thành “phân bổ hết”. Ngược lại, phân bổ dự kiến đủ tất cả các lượt cũng không chứng minh nguồn tiền đã được nhận.

## 6. Quyền hạn và phê duyệt khi thanh toán nhiều người

Thiết kế mẫu áp dụng cơ chế người lập và người duyệt khác nhau cho phân bổ đa người bệnh và cho mọi đảo hoặc phân bổ lại sau ghi sổ. Cơ sở thực tế phải xác nhận vai trò, phạm vi, giới hạn và cơ chế thay thế trước khi triển khai.

| Vai trò giả lập | Được làm trong phạm vi được giao | Không mặc nhiên được làm |
|---|---|---|
| Người nộp tiền | Chỉ định mục tiêu thanh toán bằng mã được cấp; nhận thông tin về giao dịch của mình và phạm vi được phép | Xem hồ sơ, tên dịch vụ, kết quả hoặc nợ của người khác |
| Nhân viên xác minh phạm vi | Kiểm tra căn cứ thanh toán thay theo quy trình; xác nhận các đích được phép | Tự duyệt phân bổ mình lập hoặc tiết lộ hồ sơ ngoài mục đích |
| Nhân viên thu ngân | Lập bảng đề xuất từ các đích đã được cấp quyền và thông tin số tiền tối thiểu cần thiết | Tra cứu toàn bộ lịch sử khám để tìm đích cho tiền thừa |
| Người duyệt phân bổ | Xem đề xuất, căn cứ và thông tin tài chính cần thiết của các đích thuộc phạm vi được giao | Coi quyền duyệt tiền là quyền xem nội dung lâm sàng |
| Nhân viên đối soát | Xử lý tham chiếu nguồn, chênh lệch, vụ việc chưa rõ và lịch sử thay đổi trong phạm vi công việc | Tự chuyển khoản chưa rõ cho bất kỳ người bệnh nào |
| Người bệnh | Xem phần thông tin của chính mình theo quyền đã có | Xem các đích khác hoặc tổng nhóm nếu tổng đó làm lộ thông tin ngoài quyền |

Phải phân biệt **căn cứ cho phép thanh toán thay** với **quyền được nhận thông tin**. Một xác nhận đồng ý đưa tiền thanh toán không tự đủ cho mọi hình thức chia sẻ dữ liệu; phạm vi thông tin được cung cấp cần được kiểm tra riêng. Không suy ra quyền đại diện từ cùng họ, cùng địa chỉ, cùng số liên hệ hoặc lời giới thiệu là người nhà.

Người nộp tiền không cần được mở bệnh án để thanh toán. Nhân viên được giao xử lý tài chính cũng chỉ dùng dữ liệu tối thiểu phục vụ nhiệm vụ. Mã mờ, che tên trên màn hình và ghi nhật ký là các kiểm soát hỗ trợ; chúng không thay thế kiểm tra quyền phía hệ thống.

## 7. Luồng nghiệp vụ có điểm dừng rõ ràng

```mermaid
flowchart TD
    S["Nhận yêu cầu nhóm và tham chiếu nguồn giả lập"] --> P{"Nguồn đã được xác nhận?"}
    P -- Chưa --> W["Chờ xác nhận; chưa ghi nhận thanh toán cho đích"]
    P -- Rồi --> V["Xác minh phạm vi từng mục tiêu và số dư hiện hành"]
    V --> Q{"Mục tiêu và căn cứ đã rõ?"}
    Q -- Chưa rõ một phần --> U["Tách phần chưa rõ vào vụ việc; không gán người bệnh"]
    Q -- Đã rõ --> D["Lập đề xuất đúng phạm vi"]
    U --> D
    D --> A["Người có thẩm quyền duyệt phiên bản đề xuất"]
    A --> C{"Quyền, nguồn và số dư còn hợp lệ?"}
    C -- Không --> B["Dừng đề xuất; cập nhật và duyệt lại"]
    C -- Có --> G["Ghi trọn bộ các dòng đã duyệt một lần"]
    G --> R["Cập nhật số dư; tạo đầu ra theo quyền; đối soát"]
```

### Bước 1. Xác định phạm vi nhận tiền

Mô hình bài chỉ gộp các khoản thuộc cùng một đơn vị nhận tiền và cùng tiền tệ. Hai cơ sở dùng chung thương hiệu chưa chắc cùng đơn vị nhận tiền. Khoản thuộc đơn vị khác được tách quy trình thay vì tự tạo phân bổ chéo. Không tạo giao dịch thật trong bài tập.

### Bước 2. Xác minh nguồn và tính duy nhất

Dùng bản ghi nguồn đã xác nhận trong dữ liệu giả lập. Lưu mã tham chiếu nguồn tối thiểu cần thiết, không lưu thông tin xác thực thanh toán. Khi chưa xác nhận được nguồn, giữ ở hàng chờ; chưa giảm công nợ của bất kỳ người bệnh nào. Khi thông tin nguồn lặp lại, liên kết về bản ghi hiện có để đối soát, không tạo thêm nguồn.

### Bước 3. Chốt các mục tiêu được phép

Với từng đích, kiểm tra khoản phải thu, phiên bản trách nhiệm chi trả, phần còn phải thu và phạm vi thanh toán thay. Một lượt có thể có nhiều phần do các bên khác nhau chịu. Không dùng tổng phí của lượt thay cho số tiền còn phải thu đúng bên. Không tự tìm thêm người bệnh để hấp thụ tiền thừa.

### Bước 4. Lập và duyệt bảng phân bổ

Người lập trình bày từng đích, số tiền, căn cứ lựa chọn và phần chưa phân bổ. Người duyệt chấp thuận đúng phiên bản. Đổi một mục tiêu, tăng giảm số tiền hay đổi bên chịu đều tạo phiên bản đề xuất mới; không dùng phê duyệt cũ cho nội dung mới.

Thiết kế mẫu cho phép **phân bổ phần đã rõ và giữ riêng phần chưa rõ**, nhưng phải thể hiện lựa chọn này trong chính đề xuất được duyệt. Tất cả các dòng thuộc đề xuất đã duyệt được ghi như một bộ hoàn chỉnh: nếu một dòng không còn hợp lệ khi ghi, không tự ghi các dòng còn lại. Cần lập phiên bản mới cho tập dòng hợp lệ và duyệt lại. Nhờ đó không xuất hiện tình trạng phê duyệt ba dòng nhưng chỉ ghi được hai dòng mà không ai biết.

### Bước 5. Kiểm tra lại tại điểm ghi nhận

Kiểm tra lại số dư nguồn và đích, quyền còn hiệu lực, phiên bản công nợ và đề xuất, trạng thái lượt hoặc dịch vụ có ảnh hưởng tài chính, dấu hiệu yêu cầu trùng. Nếu quầy khác vừa thanh toán một đích, bảng cũ phải dừng, không tạo số dư âm. Thiết kế nghiệp vụ cần yêu cầu hệ thống ngăn hai thao tác đồng thời cùng sử dụng một phần tiền khả dụng.

### Bước 6. Phát hành đầu ra theo người nhận

Lưu liên kết giao dịch nguồn với các dòng đã ghi và phiếu phân bổ theo phiên bản. Tạo đầu ra tối thiểu cho từng nhóm người nhận. Ghi lại người thực hiện, người duyệt và các tham chiếu bằng chứng được bảo vệ. Không gửi bảng tổng hợp nhiều người bệnh cho tất cả thành viên nhóm.

### Bước 7. Theo dõi phần chưa phân bổ

Mở vụ việc có số tiền, lý do, người phụ trách và mốc rà soát theo chính sách giả lập của cơ sở. Phần chưa rõ không được tự coi là doanh thu, là tiền đặt cọc của một người bệnh hay là tiền được phép hoàn cho người đang yêu cầu. Khi có căn cứ mới, xác minh và xin quyết định riêng trước khi thay đổi trạng thái. Không có căn cứ thì tiếp tục giữ chưa phân bổ và chuyển người có thẩm quyền xử lý, không tự đoán.

## 8. Sản phẩm mẫu: một nguồn, ba lượt, hai người bệnh

### 8.1. Dữ kiện giả lập

Cơ sở Mô Phỏng S nhận yêu cầu thanh toán nhóm `G-7R2` từ chủ thể giả lập Z. Nguồn `PAY-6V8` có 1.500.000 đã được xác nhận trong bộ dữ liệu. Các khoản thuộc cùng đơn vị nhận tiền và cùng tiền tệ; trước tình huống chưa có phân bổ hay hoàn nào cho nguồn này. Quyền thanh toán thay của Z đã được nhân viên có thẩm quyền xác minh cho đúng ba mục tiêu trong bảng. Quyền này không cho Z xem bệnh án hoặc kết quả của A và B.

Bảng sau là **bản phân tích nội bộ giả lập**, không phải phiếu gửi Z hoặc màn hình của từng người bệnh:

| Mục tiêu thanh toán mờ | Quan hệ nội bộ giả lập | Tổng phí đã duyệt | Phần người bệnh chịu, còn phải thu | Phần bên khác chịu, chưa thu |
|---|---|---:|---:|---:|
| `Q-8C7` | A, lượt thứ nhất | 600.000 | 420.000 | Bảo hiểm: 180.000 |
| `Q-K4M` | A, lượt thứ hai | 450.000 | 280.000 | Bên tài trợ: 170.000 |
| `Q-T9X` | B, lượt thứ ba | 800.000 | 500.000 | Bảo hiểm: 300.000 |
| **Tổng** | Ba lượt độc lập | **1.850.000** | **1.200.000** | **650.000** |

Các phần bảo hiểm và tài trợ trong bảng là nghĩa vụ giả định đã được chốt cho bài tập, không mô tả cách tính quyền lợi thật. Chưa có tiền của các bên đó được xác nhận. Z chỉ đề nghị trả phần người bệnh của ba đích. Nội dung kèm nguồn còn có mã `X-UNK`, nhưng cơ sở chưa có căn cứ xác định mã đó ứng với khoản phải thu hoặc người bệnh nào. Số tiền vượt tổng đích đã rõ là 300.000.

### 8.2. Bảng đề xuất có thể duyệt

| Thành phần | Số tiền | Quyết định mẫu |
|---|---:|---|
| Phân bổ vào `Q-8C7` | 420.000 | Giảm đúng phần phải thu của người bệnh ở lượt thứ nhất |
| Phân bổ vào `Q-K4M` | 280.000 | Giảm đúng phần phải thu của người bệnh ở lượt thứ hai |
| Phân bổ vào `Q-T9X` | 500.000 | Giảm đúng phần phải thu của người bệnh ở lượt thứ ba |
| Chưa phân bổ, vụ việc `CASE-U7` | 300.000 | Chưa xác định đích; không gắn vào A, B hay người thứ ba |
| **Tổng nguồn** | **1.500.000** | **Không tạo thêm giao dịch nguồn** |

Nhân viên L lập đề xuất phiên bản 1, đính kèm tham chiếu căn cứ được bảo vệ. Người duyệt D độc lập xác nhận ba đích, số tiền, phạm vi hỗ trợ và cách giữ 300.000 trong vụ việc. Hệ thống kiểm tra lại quyền và số dư tại điểm ghi, rồi ghi ba dòng một lần.

Sau ghi nhận:

- Tổng nguồn đã xác nhận: 1.500.000.
- Tổng phân bổ còn hiệu lực: 420.000 + 280.000 + 500.000 = 1.200.000.
- Tiền chưa phân bổ: 300.000; giữ chỗ chờ hoàn: 0; đã hoàn: 0.
- Phần người bệnh còn phải thu ở ba mục tiêu: 0, nhưng bảo hiểm vẫn còn 480.000 và bên tài trợ vẫn còn 170.000.
- Tổng công nợ còn lại của ba lượt: 650.000, thuộc các bên khác. Không đánh dấu các bên này đã trả.
- Nguồn ở trạng thái đã xác nhận và phân bổ một phần. Vụ việc `CASE-U7` vẫn mở.

Các con số ở hai bảng có mục đích khác nhau: 1.850.000 là tổng phí ba lượt; 1.500.000 là số tiền nguồn; 1.200.000 là phần đã được phân bổ hợp lệ. Không lấy 1.850.000 trừ 1.500.000 để kết luận còn nợ 350.000 vì 300.000 trong nguồn chưa được gắn vào nghĩa vụ nào.

### 8.3. Vì sao không chia đều hoặc trả nợ cũ trước?

Chia đều 1.500.000 cho ba đích sẽ thành 500.000 mỗi đích, vượt phần còn phải thu của hai đích đầu. Tự ưu tiên lượt cũ cũng làm thay đổi chỉ định của người nộp tiền và có thể tác động đến người ngoài phạm vi được phép. Quy tắc phân bổ phải được xác nhận cùng danh sách đích; bài mẫu áp số tiền chỉ định đã duyệt, không áp chia đều hay tự động trả nợ cũ.

Nếu Z chỉ đưa tổng tiền mà chưa xác nhận danh sách đích, nhân viên lập đề xuất chờ xác minh, chưa ghi phân bổ. Hệ thống có thể hỗ trợ kiểm tra tổng trong phạm vi nhân viên được cấp, nhưng không tự suy ra người bệnh từ chuỗi nội dung hay tìm trên toàn bộ hồ sơ.

### 8.4. Ca chưa xác định được đối tượng

Đến mốc rà soát, `X-UNK` vẫn chưa được xác minh. `CASE-U7` ghi rõ: nguồn đã xác nhận, 300.000 còn lại, chưa xác định đối tượng, chưa có phê duyệt phân bổ hoặc hoàn cho phần này. Không tạo “người bệnh chưa biết”, không tạm dồn vào A và không chia cho bảo hiểm để khép số.

Nếu sau đó xuất hiện một đích ứng viên, việc khớp số tiền không đủ để nhận đích. Bộ phận có thẩm quyền phải xác minh mối liên hệ, phạm vi thanh toán thay và số dư trước khi lập đề xuất mới. Nếu không đủ căn cứ hoặc ngoài phạm vi, giữ nguyên trạng thái chưa phân bổ. Việc đóng một ca xử lý nội bộ không được làm mất 300.000 khỏi báo cáo kiểm soát.

### 8.5. Bộ tiêu chí nghiệm thu đầu-cuối

Bảng đề xuất mục 8.2, kết quả số dư, vụ việc mục 8.4 và các tiêu chí dưới đây hợp thành sản phẩm mẫu để nghiệm thu trên dữ liệu giả lập. Mỗi hàng là một lần kiểm chứng độc lập, bắt đầu từ dữ kiện nêu ở cột đầu; không cộng tác động giữa các hàng.

| Mã | Given: dữ kiện trước thao tác | When: hành động mô phỏng | Then: kết quả phải quan sát được |
|---|---|---|---|
| AC-1 | Nguồn và ba đích như mục 8.1; L lập, D có quyền đủ ba đích và khác L; phiên bản còn hợp lệ | D duyệt phiên bản 1, hệ thống kiểm tra lại rồi ghi | Một nguồn 1.500.000; đúng ba dòng 420.000, 280.000, 500.000; chưa phân bổ 300.000 trong CASE-U7; công nợ bảo hiểm 480.000 và tài trợ 170.000 không đổi |
| AC-2 | Đề xuất đa người bệnh do L lập, chưa có phê duyệt độc lập | L tự duyệt đề xuất của mình | Từ chối tự duyệt; không ghi dòng nào; lưu dấu lần thử và chuyển người có thẩm quyền độc lập, không dùng tài khoản khác của L để hợp thức hóa |
| AC-3 | D chỉ có quyền với hai đích đầu, chưa được cấp quyền với đích thứ ba | D yêu cầu duyệt cả bộ ba dòng | Không duyệt và không ghi bất kỳ dòng nào; không mở thông tin đích ngoài quyền cho D; chuyển phân công người có đủ phạm vi theo quy trình |
| AC-4 | AC-1 đã hoàn tất; không có điều chỉnh mới | Cùng yêu cầu và phiên bản được gửi lại | Trả lại kết quả đã ghi theo quyền hiện hành; vẫn một nguồn và ba dòng, không phát sinh nhận tiền hoặc chứng từ mới |
| AC-5 | Phiên bản 1 được duyệt nhưng chưa ghi; số dư Q-K4M bị giảm xuống dưới 280.000 bởi giao dịch hợp lệ khác | Kiểm tra tại điểm ghi | Không ghi cả ba dòng; lấy phiên bản số dư mới, lập và duyệt lại đề xuất; không âm đích, không tự ghi hai dòng còn lại |
| AC-6 | Sau AC-1, A chỉ có quyền nhận thông tin hai lượt của mình | A xem màn hình, xuất tệp hoặc nhận thông báo thanh toán | Chỉ có Q-8C7: 420.000 và Q-K4M: 280.000, tổng phần người bệnh của A đã trả 700.000; không có Q-T9X, tổng nguồn/nhóm, CASE-U7 hoặc liên kết dẫn đến dữ liệu của B |
| AC-7 | Sau AC-1, B chỉ có quyền nhận thông tin lượt của mình | B xem màn hình, xuất tệp hoặc nhận thông báo thanh toán | Chỉ có Q-T9X: 500.000, phần người bệnh của B còn phải thu 0; không có hai đích của A, tổng nguồn/nhóm hay liên kết mở rộng |
| AC-8 | Sau AC-1, đến mốc rà soát vẫn thiếu căn cứ cho X-UNK | Nhân viên đối soát rà soát CASE-U7 | Tiếp tục theo dõi 300.000 chưa phân bổ với người phụ trách và mốc rà soát; không gắn hồ sơ, không tự đánh dấu hoàn, không tự đóng chênh lệch |

Đầu ra trong AC-6 và AC-7 là các góc nhìn tách biệt, không phải hai bản sao của bảng nhóm rồi chỉ che tên. Kiểm thử bằng hai vai trò giả lập được cấp quyền riêng: xác nhận cả các trường bị loại bỏ, tham chiếu, tổng cộng và liên kết. Mã nguồn dùng chung không được trở thành đường dẫn để mở phiếu nhóm. Quyền phải được kiểm tra lại khi tải lại phiếu hoặc phát hành lại, không chỉ ở lần mở màn hình đầu tiên.

### 8.6. Các quyết định thiết kế và lý do

1. **Tách nguồn khỏi đích và nghĩa vụ từng bên:** 1.500.000 tồn tại một lần ở nguồn; ba dòng chỉ áp 1.200.000 vào phần người bệnh. Thiết kế này giữ nguyên 650.000 nghĩa vụ của các bên khác và tránh lấy tổng phí trừ tổng tiền nguồn để tính nợ sai.
2. **Duyệt độc lập theo phiên bản và ghi cả bộ:** Người duyệt khác người lập, có đủ phạm vi, chấp thuận đúng danh sách và số tiền. Kiểm tra lại ngay trước ghi giúp ngăn đề xuất cũ làm âm đích khi quầy khác vừa thu; thay đổi một dòng phải lập phiên bản và duyệt lại.
3. **Tách tiền chưa rõ bằng vụ việc:** 300.000 có chủ trách nhiệm nhưng chưa có người bệnh đích. Nhờ đó hệ thống vẫn bảo toàn tổng nguồn mà không buộc tạo hồ sơ giả hoặc suy đoán quan hệ giữa người trả và người bệnh.
4. **Tạo đầu ra theo người nhận:** Phiếu của A không mang tổng hoặc tham chiếu có thể làm lộ B và ngược lại. Quyền thanh toán thay chỉ dùng để xử lý khoản đã xác minh, không mở quyền xem kết quả hoặc bệnh án; việc che tên không thay được kiểm soát phạm vi.

## 9. Đầu ra: một nguồn không có nghĩa một phiếu chung cho tất cả

| Đầu ra | Người nhận mẫu | Phạm vi nội dung |
|---|---|---|
| Xác nhận giao dịch nguồn | Z trong phạm vi giao dịch của mình | Mã nguồn mờ, tổng nguồn đã xác nhận, tổng đã phân bổ, tổng chưa phân bổ và mã vụ việc; không tên hoặc chi tiết dịch vụ của người bệnh khác |
| Chi tiết phân bổ tối thiểu | Người có quyền nhận đúng phạm vi | Chỉ những mã mục tiêu và số tiền được phép công bố; có mã mờ vẫn cần kiểm tra quyền |
| Thông tin thanh toán của A | A hoặc người được phép riêng | Hai lượt của A và phần liên quan; không hiện B, tổng nhóm hoặc số dư có thể suy ra B |
| Thông tin thanh toán của B | B hoặc người được phép riêng | Chỉ lượt của B và phần liên quan; không hiện hai lượt của A |
| Bảng đối soát nội bộ | Nhân viên tài chính được phân công | Một nguồn, các dòng liên kết, tổng còn lại, lịch sử, phiên bản và tham chiếu căn cứ cần thiết |

Xác nhận giao dịch nguồn, phiếu phân bổ và hóa đơn hoặc chứng từ theo quy trình của cơ sở là các khái niệm khác nhau. Bài không mặc định một giao dịch bắt buộc sinh đúng một hóa đơn hay được phép gộp hóa đơn nhiều người. Nội dung và cách phát hành chứng từ chính thức cần được xác nhận trong phạm vi nghiệp vụ tương ứng.

Đầu ra không chứa chẩn đoán, nội dung kết quả, thông tin xác thực thanh toán hoặc bản sao tài liệu xác minh không cần thiết. Màn hình, tệp xuất và thông báo đều phải áp dụng cùng giới hạn. Lưu một bảng được che tên nhưng còn đường dẫn mở hồ sơ khác vẫn chưa bảo đảm phân quyền.

## 10. Khi thay đổi sau khi đã phân bổ

### 10.1. Hủy dịch vụ đã thu tiền

Tiếp tục tình huống ở mục 8. Một phần dịch vụ trong lượt thứ hai được hủy theo quyết định nghiệp vụ giả lập có thẩm quyền. Giá trị giảm 150.000, gồm 100.000 phần người bệnh và 50.000 phần bên tài trợ. Không suy ra mức giảm từ việc đơn thuần đổi trạng thái chỉ định; bộ phận có thẩm quyền phải duyệt tác động tài chính và phiên bản công nợ mới.

| Chỉ tiêu | Trước điều chỉnh | Sau điều chỉnh được duyệt |
|---|---:|---:|
| Tổng phí ba lượt | 1.850.000 | 1.700.000 |
| Nghĩa vụ phần người bệnh | 1.200.000 | 1.100.000 |
| Nghĩa vụ bảo hiểm và tài trợ | 650.000 | 600.000 |
| Phân bổ từ nguồn sau khi đảo 100.000 | 1.200.000 | 1.100.000 |

Chỉ đảo 100.000 trong dòng liên quan `Q-K4M`. Phần 50.000 của bên tài trợ chưa được thanh toán nên giảm nghĩa vụ bên tài trợ, không hoàn từ tiền của Z. Các dòng của `Q-8C7` và `Q-T9X` giữ nguyên. Đảo phân bổ cần lý do, liên kết dòng gốc, người lập và người duyệt độc lập trong thiết kế mẫu.

Diễn biến số tiền nguồn:

| Mốc mô phỏng | Phân bổ còn hiệu lực | Tiền khả dụng chưa phân bổ | Giữ chỗ chờ hoàn | Đã hoàn xác nhận | Tổng |
|---|---:|---:|---:|---:|---:|
| Sau phân bổ ban đầu | 1.200.000 | 300.000 | 0 | 0 | 1.500.000 |
| Sau đảo 100.000 được duyệt | 1.100.000 | 400.000 | 0 | 0 | 1.500.000 |
| Đề nghị hoàn 100.000 đã được duyệt và giữ chỗ | 1.100.000 | 300.000 | 100.000 | 0 | 1.500.000 |
| Chỉ sau khi có xác nhận hoàn hoàn tất giả lập | 1.100.000 | 300.000 | 0 | 100.000 | 1.500.000 |

Trong 400.000 sau đảo, 300.000 vẫn là phần chưa rõ của `CASE-U7`; 100.000 có nguồn gốc từ dòng đã đảo và phải được theo dõi riêng. Không trộn hai lý do chỉ vì cùng trạng thái chưa phân bổ. Việc duyệt người nhận và quy trình hoàn thuộc phạm vi được phân công riêng; không mặc định người bệnh hay người đang cầm phiếu là người được nhận hoàn.

Bảng cuối chỉ mô tả kết quả giả định khi bộ dữ liệu cung cấp bằng chứng hoàn đã hoàn tất. Không yêu cầu người học thực hiện hoàn, nhập tài khoản hay thao tác phương tiện thanh toán. Nếu đề nghị hoàn bị hủy hoặc thất bại được xác nhận, giải phóng đúng phần giữ chỗ trở lại số dư chưa phân bổ, không tăng phần đã hoàn.

### 10.2. Sai đích phân bổ

Phát hiện một dòng đã áp sai đích phải mở vụ việc và xử lý theo thẩm quyền. Giữ nguyên bản ghi gốc, tạo dòng đảo có liên kết, rồi lập dòng thay thế được duyệt nếu đủ căn cứ. Không thay trực tiếp mã người bệnh hay lượt trên dòng cũ. Tiền chỉ được đưa sang đích khác khi quyền, căn cứ và số dư đích mới đều đã được xác minh.

Sai đích là vấn đề phân bổ tài chính, không phải lý do gộp hai hồ sơ người bệnh. Nếu có nghi vấn hồ sơ trùng, chuyển quy trình quản lý hồ sơ; chưa có quyết định hợp lệ thì vẫn tách các hồ sơ và quyền của chúng.

### 10.3. Điều chỉnh kết quả

Kết quả phiên bản mới phải liên kết bản trước theo quy trình quản lý kết quả; không sửa hoặc xóa bản cũ để khớp phiếu thanh toán. Người nộp tiền không được xem kết quả chỉ vì đã thanh toán. Điều chỉnh kết quả không tự thay đổi số tiền hoặc mở quyền xem. Nếu có tác động phí, cần một quyết định tài chính riêng, nêu khoản đích và phiên bản liên quan. Không đưa nội dung kết quả vào lý do điều chỉnh trên phiếu nhóm.

### 10.4. Đặt trùng lịch hoặc hủy lịch

Hai lịch hẹn trùng nhau không đủ để kết luận có hai khoản phải thu hợp lệ. Cần đối chiếu lịch, lượt thực tế và căn cứ tính phí trong phạm vi được phép. Không tạo thêm dòng phân bổ theo số lượng lịch hẹn. Hủy lịch cũng không tự đảo một dòng đã phân bổ cho lượt đã phát sinh dịch vụ; cần quyết định theo đúng trạng thái và quy tắc phí đã được duyệt.

## 11. Ngoại lệ cần ghi vào đặc tả

| Ngoại lệ | Cách xử lý nghiệp vụ mẫu | Điều cần chứng minh |
|---|---|---|
| Số nguồn nhỏ hơn tổng đề xuất | Dừng đề xuất; yêu cầu lựa chọn số tiền và đích mới rồi duyệt lại | Không ghi các dòng vượt tiền nguồn hoặc tự chọn người bị thiếu |
| Số nguồn lớn hơn tổng đích hợp lệ | Phân bổ phần đã rõ nếu đã duyệt; giữ phần dư tách biệt | Không tự biến phần dư thành tiền đặt cọc hoặc thanh toán bên khác |
| Một đích bị thanh toán ở quầy khác | Dừng bộ dòng đang ghi; lấy số dư mới, lập lại đề xuất | Không có đích âm, không áp hai lần |
| Người nộp tiền yêu cầu thêm người vào nhóm | Xác minh đích và phạm vi; tạo phiên bản mới | Không mở quyền xem chéo hoặc dùng lại phê duyệt cũ |
| Quyền đối với một đích hết hiệu lực trước ghi | Dừng đề xuất liên quan; xác minh lại qua người có thẩm quyền | Không ghi dựa trên ảnh chụp quyền đã cũ |
| Cùng sự kiện nguồn đến nhiều lần | Giữ một bản ghi nguồn và dấu vết tiếp nhận lặp | Tổng nhận tiền và số dòng đã ghi không tăng |
| Thuộc hai đơn vị nhận tiền khác nhau | Tách phạm vi xử lý; không tự phân bổ chéo | Đúng đơn vị chịu trách nhiệm và nguồn đối soát |
| Không xác định được `X-UNK` | Duy trì `CASE-U7` chưa phân bổ; có chủ trách nhiệm và mốc rà soát | Không tạo hồ sơ giả hoặc tiết lộ dữ liệu để đi tìm đích |
| Phiếu bị yêu cầu in lại | Kiểm tra quyền hiện hành và ghi dấu bản phát hành lại | Không sinh thêm nhận tiền hoặc làm lộ đích ngoài quyền |
| Dữ liệu nguồn bị đánh dấu có vấn đề sau phân bổ | Mở vụ việc, ngăn thay đổi không được duyệt, chờ quyết định có thẩm quyền | Không tự xóa nguồn hoặc tự coi người bệnh phải trả lại ngay |

Nếu đơn vị cho phép tự động phân bổ ở một số trường hợp, đặc tả phải nêu chính xác phạm vi, quy tắc, điều kiện dừng và cách người có thẩm quyền phê duyệt chính sách. Bài mẫu không cho phép tự động suy đoán đối tượng từ tiền thừa hoặc tự mở rộng phạm vi đa người bệnh.

## 12. Đối soát và dấu vết vận hành

Cần đối soát theo ba lớp khác nhau:

1. **Nguồn:** một bản ghi xác nhận nguồn duy nhất tương ứng một sự kiện nguồn; kiểm tra tổng, trạng thái và tham chiếu. Không nhân tổng nguồn theo số dòng phân bổ.
2. **Phân bổ:** tổng còn hiệu lực, số dư chưa phân bổ, giữ chỗ chờ hoàn và đã hoàn phải khớp bất biến. Dòng đảo và thay thế truy ngược được về bản gốc.
3. **Khoản phải thu:** phần được giảm đúng bên chịu, đúng lượt, đúng phiên bản. Tổng nghĩa vụ các bên không thay đổi chỉ vì người nộp tiền khác người bệnh.

Báo cáo nguồn có thể ghi một dòng `PAY-6V8 = 1.500.000`. Báo cáo phân bổ ban đầu có ba dòng tổng 1.200.000. Báo cáo chưa phân bổ có một dòng 300.000. Ghép ba báo cáo thành 3.000.000 “đã thu” là sai vì đếm lại các cách nhìn của cùng nguồn.

Dấu vết cần ghi đủ: mã vụ việc hoặc yêu cầu, phiên bản trước và sau, dòng gốc và dòng đảo, lý do theo danh mục, người lập, người duyệt, thời điểm, phạm vi và tham chiếu bằng chứng. Chỉ người có quyền mới mở được bằng chứng; nhật ký thông thường không sao chép bệnh án, thông tin xác thực thanh toán hay dữ liệu riêng của các đích không liên quan.

Các chỉ số theo dõi hữu ích gồm: số tiền nguồn chưa phân bổ theo tuổi vụ việc; số đề xuất bị dừng vì đổi số dư; số sự kiện nguồn trùng đã được nhận diện; số vụ việc sai đích; tỷ lệ đầu ra được phát hành đúng phạm vi. Chỉ số phục vụ kiểm soát quy trình, không dùng số hồ sơ có chung người nộp tiền để suy đoán quan hệ cá nhân.

## 13. Câu hỏi cần chốt với chủ quy trình

- Đơn vị có cho phép một nguồn trả nhiều lượt hoặc nhiều người không? Những phạm vi nào bắt buộc tách?
- Ai có thẩm quyền xác nhận việc thanh toán thay và thông tin nào được phép cung cấp cho từng người nhận?
- Khi chỉ một phần đích rõ ràng, có được phân bổ phần đó không, hay toàn bộ yêu cầu phải chờ? Quyết định được ghi ở đâu?
- Người lập và người duyệt cần tách ở những trường hợp nào? Nếu người duyệt không có quyền với một đích thì chuyển việc cho ai?
- Số dư phần người bệnh, bảo hiểm, tài trợ được chốt theo phiên bản nào? Cách xử lý khi nghĩa vụ thay đổi sau phân bổ là gì?
- Ai xử lý tiền chưa phân bổ, bao lâu rà soát, bằng chứng nào đủ để đóng vụ việc hoặc đề nghị hoàn?
- Đầu ra nào là xác nhận nguồn, đầu ra nào là bảng phân bổ, đầu ra nào là chứng từ chính thức? Ai được nhận từng loại?
- Báo cáo cuối ca kiểm tra cả ba lớp nguồn, phân bổ và khoản phải thu bằng cách nào?

Không nên chốt thiết kế chỉ bằng câu “cho phép thanh toán nhóm”. Cần trả lời được các câu hỏi trên bằng quyết định cụ thể trong phạm vi cơ sở.

## Lỗi thường gặp và cách sửa

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Lưu toàn bộ tiền vào lượt đầu tiên | Lượt đầu thừa, lượt sau còn nợ, báo cáo sai | Tách nguồn và dòng phân bổ đến từng khoản phải thu |
| Chỉ liên kết đến người bệnh, không đến khoản phải thu | Không biết tiền trả cho lượt nào và bên nào | Đích là khoản phải thu có phiên bản, liên kết lượt và bên chịu |
| Cứ cùng người trả là được gộp hồ sơ | Sai định danh và mở rộng quyền trái phạm vi | Tách quy trình hồ sơ khỏi quy trình thanh toán |
| Cho người trả xem mọi đích để chọn | Lộ lịch sử hoặc thông tin tài chính của người khác | Xác minh phạm vi riêng, dùng mã mờ và tối thiểu hóa đầu ra |
| Tự chia đều hoặc ưu tiên nợ cũ | Sai chỉ định và sai số dư từng người | Dùng đề xuất đích và số tiền đã được duyệt |
| Đánh dấu tất cả các bên đã trả sau khi thu phần người bệnh | Mất công nợ bảo hiểm hoặc tài trợ | Trạng thái thanh toán theo từng phần nghĩa vụ |
| Gộp tiền chưa rõ vào tiền thừa được phép hoàn | Trả sai đối tượng hoặc mất dấu chênh lệch | Tách lý do, căn cứ và vụ việc cho từng phần |
| Sửa dòng cũ khi đổi đích | Không giải trình được lịch sử và phiếu đã phát hành | Ghi đảo, thay thế và phê duyệt mới có liên kết |
| Tăng “đã hoàn” ngay khi duyệt | Báo cáo tiền và số dư không khớp | Phân biệt duyệt, giữ chỗ và xác nhận hoàn hoàn tất |

## Bài thực hành

Các bài dưới đây độc lập với tình huống `PAY-6V8`, không cộng số tiền giữa các bài. Chỉ lập bảng và mô tả quyết định bằng dữ liệu giả lập, không thực hiện thanh toán.

### Bài 1. Nhiều lượt của cùng một người

Nguồn xác nhận 900.000, cùng đơn vị nhận tiền. Hai đích đã được xác minh quyền: `Q-A2R` có phần người bệnh còn phải thu 350.000; `Q-D8W` có phần người bệnh còn phải thu 450.000. Không có chỉ định hợp lệ cho phần nguồn còn lại, không có phí hoặc hoàn trước đó.

Lập bảng phân bổ, tính phần chưa phân bổ và nêu trạng thái nguồn, hai đích. Giải thích vì sao không cộng phần còn lại vào lượt cũ hơn.

### Bài 2. Đích có nhiều bên chịu

Một đích có tổng phí 1.000.000: người bệnh chịu 250.000, bảo hiểm chịu 750.000, cả hai chưa thanh toán. Nguồn xác nhận 400.000 có chỉ định chỉ thanh toán phần người bệnh cho đích này. Quyền thanh toán thay đã được xác minh đúng phạm vi.

Xác định số phân bổ tối đa theo chỉ định, phần chưa phân bổ và nghĩa vụ còn lại từng bên. Nêu thông tin người nộp tiền được nhận, không đưa nội dung kết quả vào lời giải.

### Bài 3. Một mục tiêu không xác định

Nguồn xác nhận 700.000. Một đích đã rõ có số dư 400.000, phần còn lại được người nộp tiền nhắc bằng mã không xác minh được. Đơn vị cho phép ghi phần đã rõ sau khi người duyệt chấp thuận. Một nhân viên đề nghị tìm người có tên gần giống rồi gắn 300.000 vào đó.

Mô tả vì sao phải từ chối đề nghị này, bảng phân bổ được phép lập và nội dung vụ việc còn mở. Nêu điều kiện phải có trước khi ghi thêm một phân bổ.

### Bài 4. Số dư thay đổi trước khi ghi

Đề xuất đã duyệt gồm 200.000 vào `Q-J3F` và 300.000 vào `Q-N5H`, sử dụng nguồn 500.000. Trước khi ghi, một giao dịch độc lập hợp lệ đã thanh toán đủ `Q-J3F`. Theo thiết kế bài, bộ dòng đã duyệt phải ghi trọn bộ hoặc không ghi.

Nêu cách dừng và lập lại đề xuất; chỉ ra vì sao không tự chuyển 200.000 sang `Q-N5H` hoặc tự ghi riêng dòng 300.000 bằng phê duyệt cũ.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

### Bài 1

| Thành phần | Phân bổ còn hiệu lực | Phần người bệnh còn phải thu |
|---|---:|---:|
| Q-A2R | 350.000 | 0 |
| Q-D8W | 450.000 | 0 |

Tổng phân bổ 800.000; chưa phân bổ 100.000; giữ chỗ và đã hoàn đều 0. Nguồn đã xác nhận, phân bổ một phần; hai đích đủ phần người bệnh sau khi đề xuất được duyệt và ghi hợp lệ. Đưa 100.000 vào lượt cũ hơn sẽ vượt số dư đã cho và không có chỉ định hợp lệ. Cần theo dõi phần này riêng, không tự gọi là đặt cọc hoặc hoàn.

### Bài 2

Phân bổ tối đa 250.000 vào phần người bệnh; 150.000 của nguồn vẫn chưa phân bổ. Nghĩa vụ còn phải thu: người bệnh 0, bảo hiểm 750.000; không lấy phần dư để xóa nghĩa vụ bảo hiểm vì chỉ định chỉ cho phần người bệnh. Đối soát nguồn: 400.000 = 250.000 + 150.000 + 0 + 0.

Người nộp tiền được nhận xác nhận nguồn 400.000, đã phân bổ 250.000 và còn 150.000 trong phạm vi giao dịch của mình. Chỉ công bố mã đích và thông tin liên quan khi quyền nhận thông tin đã được xác minh riêng. Không tự đưa số dư bảo hiểm, lịch sử, bệnh án hay kết quả vào phiếu chỉ vì có quyền thanh toán thay.

### Bài 3

Chỉ đề xuất 400.000 cho đích đã rõ; sau duyệt độc lập và kiểm tra lại, ghi một dòng 400.000, giữ 300.000 chưa phân bổ. Nguồn 700.000 đã xác nhận và phân bổ một phần. Vụ việc mở phải có nguồn liên quan, 300.000, lý do chưa xác định đích, người phụ trách, mốc rà soát và tham chiếu bằng chứng được bảo vệ.

Không tìm tên gần giống để gắn tiền: sự tương tự không chứng minh đúng người, đúng khoản phải thu hoặc quyền thanh toán thay, đồng thời có thể lộ dữ liệu ngoài phạm vi. Trước phân bổ mới cần xác minh đích bằng căn cứ được phép, quyền và chỉ định thanh toán, bên chịu, số dư hiện hành, cùng đơn vị và tiền tệ; lập phiên bản đề xuất mới và có phê duyệt đúng thẩm quyền. Nếu vẫn thiếu căn cứ thì tiếp tục giữ 300.000, không tự đoán.

### Bài 4

Dừng cả bộ dòng cũ trước khi ghi vì Q-J3F không còn số dư 200.000; nguồn này chưa được phân bổ nên 500.000 vẫn chưa phân bổ. Giữ lịch sử đề xuất đã duyệt và ghi lý do không còn hợp lệ; không đảo giao dịch hợp lệ của quầy khác.

Sau xác minh lại quyền, chỉ định và số dư Q-N5H, có thể lập phiên bản mới đề xuất 300.000 vào Q-N5H và giữ 200.000 chưa phân bổ, rồi duyệt độc lập và ghi. Sau ghi hợp lệ: 500.000 = 300.000 + 200.000 + 0 + 0. Không tự chuyển 200.000 sang Q-N5H vì chưa có chỉ định hoặc bằng chứng còn được trả thêm. Không tự ghi riêng 300.000 theo phê duyệt cũ vì đó là phê duyệt cho cả bộ hai dòng, không phải quyền chọn một phần bất kỳ.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao ba dòng phân bổ từ một nguồn không phải ba lần cơ sở nhận tiền?
2. Người nộp tiền khác người bệnh có tự trở thành bên chịu nghĩa vụ hoặc được xem kết quả không? Vì sao?
3. Nguồn đã xác nhận nhưng chỉ phân bổ một phần có phải trạng thái lỗi cần ép đóng không?
4. Vì sao người duyệt khác người lập vẫn chưa đủ điều kiện duyệt một nhóm nhiều người bệnh?
5. Che tên trên phiếu nhóm đã đủ để phát hành cùng phiếu cho từng người bệnh chưa? Cần kiểm tra thêm gì?
6. Khi điều chỉnh kết quả tạo phiên bản mới hoặc phát hiện hai lịch hẹn trùng, điều gì ngăn hệ thống tự sửa phân bổ đã ghi?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Nguồn ghi một sự kiện nhận tiền; các dòng chỉ mô tả cách dùng từng phần của nguồn đó để giảm khoản phải thu. Tổng thu lấy từ nguồn duy nhất, không cộng nguồn với tổng dòng vì sẽ đếm lặp cùng tiền.
2. Không. Người nộp tiền, bên chịu và người bệnh là các vai trò độc lập; thanh toán thay không đổi nghĩa vụ gốc hoặc tự cấp quyền xem. Quyền nhận thông tin phải được xác minh riêng theo từng phạm vi.
3. Không nhất thiết. Khi đích chưa rõ, trạng thái một phần cùng vụ việc có trách nhiệm và mốc rà soát là hợp lệ. Ép đóng bằng hồ sơ giả hoặc phân bổ suy đoán sẽ làm sai cả đích và quyền truy cập.
4. Ngoài độc lập, người duyệt phải có đúng thẩm quyền, đủ phạm vi của từng đích và duyệt đúng phiên bản còn hợp lệ. Thiếu quyền ở một đích thì không được xem hoặc duyệt đích đó chỉ vì nằm cùng nhóm.
5. Chưa đủ. Tổng nguồn, tổng nhóm, mã đích khác, tệp xuất, thông báo và liên kết có thể làm lộ thông tin. Cần tạo góc nhìn riêng và kiểm tra quyền với dữ liệu, tổng cộng, tham chiếu cùng quyền hiện hành khi phát hành lại.
6. Lịch hẹn, lượt, chỉ định, kết quả và khoản phải thu có vòng đời khác nhau. Kết quả mới phải giữ liên kết phiên bản; lịch trùng phải được xác minh lượt và căn cứ phí. Chỉ quyết định tài chính riêng đúng thẩm quyền mới làm căn cứ đảo hoặc thay thế phân bổ, không ghi đè dòng cũ.

</details>

## Checklist trước khi xuất bản

- [ ] Phân biệt hồ sơ, lịch hẹn, lượt, chỉ định, kết quả, nguồn tiền và khoản phải thu; không dùng một mã thay mọi đối tượng.
- [ ] Mỗi sự kiện nguồn giả lập chỉ được ghi một lần; gửi lại cùng yêu cầu không tăng nguồn, dòng phân bổ hoặc chứng từ.
- [ ] Mỗi dòng chỉ đến một khoản phải thu đúng bên chịu, có số tiền dương không vượt số dư và có phiên bản kiểm tra được.
- [ ] Tổng nguồn bằng phân bổ còn hiệu lực cộng chưa phân bổ, giữ chỗ và đã hoàn; không cộng đúp các báo cáo.
- [ ] Phần người bệnh, bảo hiểm và tài trợ cộng đúng tổng phí; thu phần người bệnh không đánh dấu các bên còn lại đã trả.
- [ ] Người duyệt khác người lập, có đủ phạm vi từng đích và duyệt đúng phiên bản; có ca kiểm thử tự duyệt bị từ chối.
- [ ] Đổi số dư, quyền hoặc danh sách trước ghi làm dừng cả bộ cũ; đề xuất mới được kiểm tra và duyệt lại.
- [ ] Phần chưa rõ có số tiền, lý do, chủ trách nhiệm, mốc rà soát; không bị gắn người bệnh hoặc hoàn tự động.
- [ ] Kiểm thử riêng màn hình, tệp xuất, thông báo và phiếu phát hành lại của A và B; không có đích, tổng hay liên kết ngoài quyền.
- [ ] Hủy dịch vụ hoặc sai đích có quyết định và dòng đảo liên kết; giữ chỗ chờ hoàn tách khỏi đã hoàn được xác nhận.
- [ ] Điều chỉnh kết quả giữ lịch sử và không tự đổi phí; nghi vấn hồ sơ trùng chuyển đúng quy trình, không gộp theo người trả tiền.
- [ ] Tất cả mã, số tiền, chủ thể và bằng chứng đều giả lập; không có dữ liệu nhận dạng thật, thông tin xác thực, thao tác tiền thật hoặc hướng dẫn lâm sàng.

## Tài liệu tham khảo

- [HL7 FHIR R4 — PaymentReconciliation](https://hl7.org/fhir/R4/paymentreconciliation.html): mô tả liên hệ giữa khoản thanh toán gộp và chi tiết phân bổ phục vụ đối soát. Tài nguyên có bối cảnh chi trả bảo hiểm; bài chỉ tham khảo nguyên tắc tách tổng nguồn khỏi chi tiết, không khẳng định toàn bộ tình huống thu tại quầy là một hồ sơ FHIR chuẩn.
- [HL7 FHIR R4 — Account](https://hl7.org/fhir/R4/account.html): phân biệt hồ sơ tài khoản tài chính và trách nhiệm các bên; tính toán số dư, phân bổ nghĩa vụ là xử lý của hệ thống nghiệp vụ. Mô hình khoản phải thu và trạng thái trong bài là thiết kế minh họa, không sao chép một cấu trúc FHIR hoàn chỉnh.
- [HL7 FHIR R4 — Security Labels](https://hl7.org/fhir/R4/security-labels.html): nhãn bảo mật hỗ trợ quyết định truy cập trong một khung chính sách; nhãn đơn lẻ không thay thế chính sách, căn cứ và thực thi quyền. Các kiểm soát đa người bệnh trong bài cần được thiết kế và kiểm chứng riêng.

Các nguồn trên là tài liệu kỹ thuật tham khảo theo bản R4, không phải căn cứ tự động cho phép chia sẻ dữ liệu, gộp chứng từ hoặc xử lý tiền thật tại một cơ sở cụ thể.
