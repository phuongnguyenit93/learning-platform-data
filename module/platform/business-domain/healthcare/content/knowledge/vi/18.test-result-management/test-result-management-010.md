# Kết thúc lượt khám khi kết quả trả sau và giao trách nhiệm theo dõi

> **Trọng tâm bài học:** Đóng một lượt trên hệ thống hành chính không có nghĩa là mọi kết quả đã về, mọi người nhận đã xác nhận, mọi khoản phí đã tất toán hoặc mọi nghĩa vụ theo dõi đã hoàn thành. **Nguyên tắc cốt lõi:** Giữ riêng từng vòng đời, bảo toàn mọi nghĩa vụ còn mở với một đầu mối chịu trách nhiệm hiện hành, bằng chứng giao nhận đúng phiên bản và khả năng đối soát sau đóng lượt.
>
> Tất cả nhân vật, mã, số tiền, ngày giờ và quy tắc thời hạn dưới đây đều là **giả lập để học nghiệp vụ**. “Kết thúc lượt” trong bài chỉ là thao tác hành chính. Bài không xác định người bệnh có thể rời cơ sở hay không, không đưa ra chỉ định, không lựa chọn xét nghiệm, không diễn giải kết quả và không hướng dẫn chẩn đoán hoặc điều trị. Mọi quyết định chuyên môn là đầu vào đã được vai trò có thẩm quyền xác lập ngoài phạm vi bài. Mốc rà công việc trong ví dụ không phải thời hạn an toàn hay mức độ khẩn cấp chuyên môn.

## Mục tiêu học tập

Người học có thể:

1. Phân biệt ít nhất năm trạng thái độc lập khi kết thúc hành chính một lượt có kết quả trả sau.
2. Lập danh sách nghĩa vụ trả sau đủ người chịu trách nhiệm, phạm vi, mốc rà và bằng chứng nhận việc.
3. Thiết kế chuyển giao không có thời điểm vô chủ, kể cả khi người được giao từ chối hoặc mất quyền truy cập.
4. Theo vết báo cáo mới và báo cáo sửa đổi đến đúng phiên bản, không dùng xác nhận phiên bản cũ cho phiên bản mới.
5. Đối chiếu phí theo từng bên trả, tách nghĩa vụ tài chính khỏi thực thu và khỏi trạng thái kết quả.
6. Viết tiêu chí nghiệm thu cho đóng hành chính, giao nhận và xử lý ngoại lệ mà không tự đưa vào một quyết định chuyên môn.

## 1. Vấn đề nghiệp vụ cần giải quyết

Một hệ thống có thể có nút **Kết thúc lượt** trong khi một số dịch vụ gắn với lượt chưa tạo được báo cáo được phép phát hành. Nếu nút này đồng thời đóng hàng đợi kết quả, xóa người phụ trách hoặc ngừng các cảnh báo công việc, nghĩa vụ trả sau dễ bị mất. Ngược lại, giữ toàn bộ lượt ở trạng thái “đang diễn ra” vô thời hạn chỉ để chờ một báo cáo sẽ làm sai báo cáo sử dụng quầy, thời gian hành chính và đối soát lượt.

Giải pháp không phải chọn giữa “đóng tất cả” và “mở tất cả”. Cần tách vòng đời của từng đối tượng và có quan hệ truy vết giữa chúng:

- Lượt đã hoàn tất công việc hành chính theo đầu vào được duyệt.
- Một hoặc nhiều nghĩa vụ trả kết quả vẫn mở, có phạm vi cụ thể.
- Người hoặc hàng đợi được chỉ định chưa mặc nhiên là người đã chấp nhận trách nhiệm.
- Khi báo cáo được phép phát hành, từng phiên bản phải đi đúng tuyến nhận và được theo dõi theo quy định của tổ chức.
- Khoản phải thu, khoản đã thu và khoản điều chỉnh có thể còn mở ở hệ thống tài chính, độc lập với trạng thái hành chính của lượt.

Ví dụ sai điển hình: nhân viên đóng lượt `ENC-SIM-410`; hệ thống gửi một thông báo “đã chuyển” rồi gỡ tên người giao. Đơn vị nhận chưa nhận trách nhiệm, báo cáo chưa có, người trực ca sau không tìm thấy việc. Hệ thống không bị lỗi truyền tin nhưng quy trình nghiệp vụ đã để một khoảng trống trách nhiệm.

Nền tảng phân tích yêu cầu, xác định actor, sự kiện và bất biến thuộc `BUSINESS_ANALYSIS`. Trong `BUSINESS_DOMAIN_HEALTHCARE`, BA áp dụng nền tảng đó vào chuỗi hồ sơ, lịch, lượt, yêu cầu dịch vụ, kết quả và viện phí/bảo hiểm, không thay thế quyết định chuyên môn.

## 2. Từ vựng và các đối tượng không được gộp

| Đối tượng | Câu hỏi nghiệp vụ nó trả lời | Điều không được suy ra từ nó |
|---|---|---|
| Hồ sơ chủ thể | Dữ liệu đang gắn với định danh nào, định danh được xác minh theo quy trình nào? | Hai lượt gần nhau không tự chứng minh là cùng chủ thể |
| Lịch hẹn | Một lần dự kiến tương tác được đặt khi nào, ở đơn vị nào? | Lịch kết thúc không có nghĩa lượt thực tế đã kết thúc |
| Lượt | Phạm vi tương tác nào đang được quản lý và đã hoàn tất hành chính chưa? | Đóng hành chính không có nghĩa kết quả đã về hoặc đã được xem |
| Yêu cầu dịch vụ | Nghĩa vụ dịch vụ nào đã được tạo từ đầu vào có thẩm quyền? | Yêu cầu tồn tại không có nghĩa dịch vụ đã thực hiện hay được tính phí hợp lệ |
| Lần thực hiện | Sự kiện thực hiện nào có bằng chứng và liên hệ với yêu cầu nào? | Không tự xác định trạng thái phát hành báo cáo |
| Báo cáo kết quả | Tài liệu/kết quả nào, thuộc chuỗi nghiệp vụ nào, ở trạng thái phát hành nào? | Có bản nháp không có nghĩa được cung cấp cho mọi người nhận |
| Phiên bản báo cáo | Bản dữ liệu cụ thể nào đã được phê duyệt, gửi, xem hoặc thay thế? | Xác nhận với bản v1 không tự áp dụng cho v2 |
| Nghĩa vụ trả sau | Công việc còn phải được thực hiện, ai chịu trách nhiệm và khi nào rà? | Có nghĩa vụ không có nghĩa đã có báo cáo để phát hành |
| Lần chuyển giao | Đề nghị giao việc nào đã được bên nào chấp nhận hay từ chối? | Gửi thành công không có nghĩa nhận trách nhiệm thành công |
| Lần liên hệ/thông báo | Thông tin nào đã thử gửi cho người nhận nào qua kênh nào? | Kênh trả ACK không chứng minh người nhận đã đọc, hiểu hay hoàn tất công việc |
| Tài khoản phí | Phí, điều chỉnh, bên chịu trách nhiệm và dòng tiền liên quan là gì? | Đã thu tiền không có nghĩa kết quả hoàn tất; có kết quả không tự sinh lần thu mới |

Cần gắn định danh ổn định cho mỗi đối tượng. Không dùng duy nhất tên hiển thị hoặc số điện thoại để nối dữ liệu. Với quan hệ quan trọng, ghi cả định danh nguồn và bằng chứng liên kết được xác minh. Mã lượt không phải mã báo cáo, mã báo cáo không phải mã nghĩa vụ và mã nghĩa vụ không phải mã giao dịch tài chính.

### Năm câu “xong” phải được hỏi riêng

1. Công việc hành chính của lượt đã xong chưa?
2. Việc tạo/phát hành các báo cáo đã xong chưa?
3. Người có trách nhiệm đã tiếp nhận việc xử lý theo quy trình chưa?
4. Việc cung cấp thông tin cho người nhận được phép đã có bằng chứng phù hợp chưa?
5. Phí và dòng tiền đã được đối soát chưa?

Giao diện có thể trình bày năm nhãn cạnh nhau. Không nên gom thành một dấu tích xanh “hoàn tất” mà không nói rõ phạm vi.

## 3. Nguyên tắc đóng hành chính nhưng không đóng nghĩa vụ

Trong mô hình giả lập của bài, đóng hành chính chỉ được ghi nhận khi có đủ đầu vào và điều kiện hành chính đã được chính sách tổ chức xác định. Hệ thống không tự diễn giải một trường dữ liệu kết quả để quyết định việc này.

### 3.1. Bộ điều kiện cần kiểm tra

| Điều kiện hành chính giả lập | Bằng chứng cần lưu | Nếu chưa đáp ứng |
|---|---|---|
| Có đầu vào hợp lệ cho phép thực hiện thao tác hành chính | Mã nguồn quyết định, người có thẩm quyền, thời điểm và phạm vi | Không tự tạo thay; chuyển người phụ trách xử lý thiếu đầu vào |
| Định danh lượt và các quan hệ chính đã xác minh | Chủ thể, lượt, yêu cầu dịch vụ, danh sách báo cáo/nghĩa vụ | Tạm chặn thao tác đang có liên kết mâu thuẫn; mở việc xác minh |
| Danh mục việc trả sau được chốt tại thời điểm đóng | Bản chụp danh sách có số phiên bản, không chỉ tổng số | Đối soát dữ liệu nguồn, xử lý lỗi tải danh sách |
| Mỗi nghĩa vụ còn mở có một đầu mối chịu trách nhiệm hiện hành | Người/nhóm chịu trách nhiệm, bằng chứng chấp nhận và dự phòng | Giữ đầu mối đang có; hoặc chuyển tuyến ngoại lệ có người nhận rõ ràng |
| Kênh liên hệ và đối tượng nhận được ghi theo quyền hiện hành | Mục đích, phạm vi, nguồn xác minh, giới hạn hiệu lực | Ghi việc cần xác minh, không gửi tùy tiện |
| Phí còn mở có người chịu trách nhiệm đối soát | Từng bên, số tiền, trạng thái tranh chấp/điều chỉnh, mã việc tài chính | Chuyển xử lý tài chính theo chính sách, không giả tạo tất toán |
| Sự kiện đóng và các việc còn mở có thể được ghi bền vững | Mã thao tác, phiên bản dữ liệu, nhật ký và kết quả ghi | Không hiển thị thành công nếu chưa bảo đảm được tính nhất quán |

Trong tổ chức giả lập, một lượt có thể đóng hành chính khi còn công nợ đã được ghi nhận đúng quy trình. Đây là chính sách của ví dụ, không phải quy định mặc định cho mọi cơ sở. Dù chính sách cho đóng hay yêu cầu xử lý bổ sung, không được dùng công nợ để xóa hoặc bỏ theo dõi nghĩa vụ kết quả.

### 3.2. Bất biến nghiệp vụ

- **Không mất việc:** mọi nghĩa vụ chưa kết thúc hợp lệ vẫn xuất hiện trong hàng đợi sau khi đóng lượt.
- **Không vô chủ:** mọi nghĩa vụ mở có đúng một đầu mối chịu trách nhiệm chính hiện hành. Có thể có cộng tác viên nhưng không mơ hồ “ai cũng chịu trách nhiệm”.
- **Không chuyển bằng sự im lặng:** hết thời gian chờ nhận việc không tự coi là chấp nhận.
- **Không đổi quá khứ:** sự kiện đóng hành chính và bản chụp nghĩa vụ tại thời điểm đóng được giữ lại; cập nhật sau đó là sự kiện có liên hệ, không sửa lén bản chụp cũ.
- **Không nhầm phiên bản:** báo cáo sửa đổi không kế thừa trạng thái đã xem/đã nhận của bản bị thay thế.
- **Không lẫn tài chính:** đóng lượt không tự tất toán; sửa báo cáo không tự thu thêm; hủy nghĩa vụ không tự tạo hoàn tiền.
- **Không mở quyền bằng giao việc:** nhận trách nhiệm và được đọc nội dung là hai điều kiện khác nhau. Thiếu quyền phải có đường xử lý, không phải lý do để đánh dấu xong.

## 4. Mô hình trạng thái nhiều trục

Các mã sau là **mã nghiệp vụ nội bộ của bài học**, không phải một bộ mã FHIR dùng trực tiếp.

| Trục | Trạng thái minh họa | Ghi chú |
|---|---|---|
| Hành chính lượt | `OPEN`, `CLOSING`, `CLOSED_ADMIN`, `CORRECTION_PENDING` | `CLOSED_ADMIN` chỉ nói về hành chính |
| Sự sẵn sàng báo cáo | `EXPECTED`, `DRAFT`, `RELEASED`, `SUPERSEDED`, `VOIDED_BY_AUTHORITY` | Việc phê duyệt/phát hành/hủy do vai trò được phép cung cấp |
| Nghĩa vụ theo dõi | `OPEN_EXPECTED`, `AWAITING_RELEASE`, `AWAITING_REQUIRED_ACTION`, `COMPLETED_WITH_EVIDENCE`, `CANCELLED_WITH_AUTHORITY` | Điều kiện hoàn thành phụ thuộc loại nghĩa vụ và đầu vào có thẩm quyền |
| Chuyển giao | `OFFERED`, `ACCEPTED`, `REJECTED`, `EXPIRED`, `REVOKED` | Chỉ `ACCEPTED` hợp lệ mới làm đổi đầu mối theo quy tắc bài |
| Thông báo | `QUEUED`, `SENT`, `TECH_ACK`, `DELIVERY_FAILED`, `RECIPIENT_CONFIRMED` | Không đồng nhất với nghĩa vụ đã hoàn thành |
| Đối soát phí | `OPEN`, `PARTLY_RECONCILED`, `RECONCILED`, `ADJUSTMENT_PENDING` | Theo từng dòng và từng bên trả |

Một bản ghi hợp lệ có thể là:

```text
Lượt ENC-SIM-410: CLOSED_ADMIN
Nghĩa vụ OBL-SIM-B: AWAITING_RELEASE
Đầu mối chính: TEAM-RETURN-1, nhận việc qua HDO-SIM-02
Báo cáo dự kiến: REP-SIM-B, chưa có phiên bản được phép phát hành
Mốc rà hành chính: M1, 09:00 ngày học tập D+1
Phí: còn phải thu 400.000 đồng từ bên bảo hiểm giả lập
```

Bản ghi này không mâu thuẫn. Mâu thuẫn là hiển thị `CLOSED_ADMIN` rồi bỏ `OBL-SIM-B` khỏi hàng đợi hoặc coi tài khoản không còn số dư.

```mermaid
flowchart TD
    A["Đầu vào hành chính đã được người có thẩm quyền xác lập"] --> B["Chụp danh sách nghĩa vụ và phí còn mở"]
    B --> C{"Liên kết dữ liệu và đầu mối hợp lệ?"}
    C -->|Chưa| D["Giữ người chịu trách nhiệm hiện hành và xử lý ngoại lệ"]
    D --> B
    C -->|Có| E["Ghi đóng hành chính cùng tham chiếu danh sách việc"]
    E --> F["Lượt CLOSED_ADMIN"]
    E --> G["Hàng đợi nghĩa vụ trả sau tiếp tục hoạt động"]
    E --> H["Đối soát phí theo từng bên tiếp tục hoạt động"]
    G --> I["Báo cáo được phép phát hành hoặc có sự kiện ngoại lệ"]
    I --> J["Kiểm tra phiên bản, quyền và tuyến nhận"]
    J --> K["Theo dõi bằng chứng công việc theo quy trình đã duyệt"]
    K --> L{"Đủ bằng chứng hoàn thành đúng phạm vi?"}
    L -->|Chưa| G
    L -->|Có| M["Đóng nghĩa vụ cụ thể và giữ lịch sử"]
```

Sơ đồ mô tả quản lý dữ liệu và trách nhiệm, không phải quy trình ra quyết định chuyên môn. Các nghĩa vụ khác của cùng lượt không tự đóng khi một nhánh đạt `COMPLETED_WITH_EVIDENCE`.

## 5. Gói bàn giao phải nói rõ “giao cái gì”

### 5.1. Khi kết quả chưa có

Không thể yêu cầu người nhận xác nhận đã nhận bản báo cáo chưa tồn tại. Thay vào đó, họ chấp nhận **nghĩa vụ theo dõi sự xuất hiện và luân chuyển của báo cáo dự kiến**. Gói giao việc tối thiểu gồm:

| Nhóm dữ liệu | Nội dung |
|---|---|
| Danh tính công việc | Mã nghĩa vụ, loại nghĩa vụ, phiên bản công việc, lượt và định danh chủ thể đã xác minh |
| Phạm vi dự kiến | Yêu cầu dịch vụ/lần thực hiện liên quan, mã báo cáo dự kiến hoặc khóa tương quan được kiểm soát |
| Tình trạng tại lúc giao | Chưa có báo cáo, đang chờ phê duyệt, lỗi liên kết hoặc ngoại lệ khác; không dùng nhãn chung “chưa xong” |
| Người chịu trách nhiệm | Đầu mối hiện hành, người/nhóm được đề nghị nhận, thành viên được ghi nhận chấp nhận thay mặt nhóm theo quyền |
| Ranh giới công việc | Theo dõi đến sự kiện nào, phải ghi bằng chứng gì, công việc nào phải chuyển cho vai trò khác |
| Mốc rà | Ngày giờ giả lập, múi giờ, người rà, điều kiện phát hiện trễ, tuyến ngoại lệ |
| Quyền và mục đích | Phạm vi tối thiểu cần xem, nguồn quyền, giới hạn hiệu lực, người nhận bên ngoài nếu được phép |
| Phí liên quan | Tham chiếu tài khoản và việc đối soát; không sao chép toàn bộ thông tin tài chính vào thông báo |
| Chứng cứ nhận | Ai chấp nhận, thời điểm, vai trò, phiên bản gói bàn giao, điều kiện/giới hạn nếu có |

Một nhóm dùng chung phải có người trực hoặc cơ chế phân công được nhận diện. “Đã chuyển về khoa” mà không có cơ chế nhận việc và thay ca không đáp ứng nguyên tắc có đầu mối.

### 5.2. Khi báo cáo đã có phiên bản được phép phát hành

Sau khi nguồn có thẩm quyền phát sinh sự kiện phát hành, việc xử lý phải gắn với `reportId + businessVersion + releaseState`. Bản ghi kỹ thuật của hệ thống nguồn và phiên bản nội dung nghiệp vụ cần được phân biệt. Một số hệ thống có nhiều lần cập nhật siêu dữ liệu mà không phát hành phiên bản nội dung mới; BA phải chốt quy tắc ánh xạ thay vì coi mọi lần lưu là một báo cáo mới.

Các bằng chứng nên tách riêng:

1. Nhận trách nhiệm theo dõi nghĩa vụ trước khi có báo cáo.
2. Hệ thống đã nhận sự kiện về đúng phiên bản báo cáo.
3. Người có quyền được thông báo về phiên bản đó.
4. Người được yêu cầu xác nhận đã xác nhận đúng hành động trong phạm vi vai trò.
5. Kết quả công việc cần thiết theo quy trình đã duyệt đã được ghi nhận.

Việc một người bấm “đã nhận công việc” không chứng minh họ đã đọc báo cáo. Việc một người đọc báo cáo không tự chứng minh tất cả bước cần thiết theo quy trình đã hoàn thành. Hệ thống chỉ lưu loại bằng chứng thực sự có.

## 6. Chuyển giao trách nhiệm không để khoảng trống

### 6.1. Quy tắc hai bước

**Bước đề nghị:** đầu mối hiện hành tạo một đề nghị giao việc. Ghi rõ phiên bản gói giao, bên dự kiến nhận và thời điểm chờ phản hồi. Lúc này đầu mối hiện hành vẫn chịu trách nhiệm chính.

**Bước chấp nhận:** người nhận có thẩm quyền xác nhận đúng gói giao còn hiệu lực. Trong cùng thao tác nghiệp vụ nhất quán, hệ thống ghi bằng chứng chấp nhận và thay đầu mối chính. Đầu mối cũ vẫn còn trong lịch sử nhưng không còn là người chịu trách nhiệm hiện hành.

```mermaid
sequenceDiagram
    participant A as Đầu mối hiện hành A
    participant S as Hệ thống công việc
    participant B as Đầu mối dự kiến B
    participant C as Điều phối ngoại lệ
    A->>S: Đề nghị giao OBL-B, gói HDO-2 phiên bản 1
    S->>B: Thông báo tối thiểu về việc cần nhận
    Note over A,S: A vẫn là đầu mối chính
    alt B chấp nhận đúng phiên bản và còn thẩm quyền
        B->>S: Chấp nhận HDO-2 phiên bản 1
        S->>S: Ghi bằng chứng và đổi đầu mối một cách nhất quán
        S-->>A: B đã nhận trách nhiệm
    else B từ chối hoặc hết mốc nhận
        B-->>S: Từ chối có lý do hoặc không có phản hồi hợp lệ
        S->>C: Tạo ngoại lệ có người phụ trách
        Note over A,C: Không tự bỏ A, không coi im lặng là chấp nhận
    end
```

### 6.2. Cạnh tranh và thay đổi trong lúc giao

| Tình huống | Quy tắc xử lý giả lập |
|---|---|
| Hai người cùng nhận một việc | Chỉ một chấp nhận thắng theo phiên bản hiện hành; người còn lại thấy trạng thái mới và không tạo chủ sở hữu thứ hai |
| Người nhận xác nhận một gói cũ sau khi phạm vi đã đổi | Từ chối xác nhận cũ; trình bày phần thay đổi tối thiểu và yêu cầu xác nhận gói mới |
| Người giao hủy đề nghị trước khi được nhận | Đề nghị thành `REVOKED`; chủ hiện hành không thay đổi |
| Đề nghị hết hiệu lực nhưng người nhận bấm liên kết cũ | Không áp dụng hồi tố; xử lý theo trạng thái hiện hành |
| Người giao hết ca khi bên nhận chưa chấp nhận | Thực hiện cơ chế dự phòng/điều phối theo chính sách đã duyệt; phải có bên nhận trách nhiệm rõ ràng, không chỉ đổi tên hộp thư |
| Hệ thống báo lỗi sau thao tác chấp nhận | Tra cứu theo mã thao tác; không yêu cầu bấm lặp vô hạn, không tạo hai lần chuyển giao |
| Người nhận đủ thẩm quyền nhận việc nhưng chưa được xem báo cáo | Giữ việc mở, khởi tạo xử lý cấp quyền tối thiểu hoặc tái phân công; không dùng tài khoản người khác |

Một thao tác tạo việc ngoại lệ cũng phải có người phụ trách. “Đẩy lên cấp trên” nhưng không có ai tiếp nhận chỉ chuyển khoảng trống sang nơi khác.

## 7. Mốc rà giả lập và hàng đợi sau đóng lượt

Mốc rà trong bài là thời điểm kiểm tra **tình trạng công việc và dữ liệu**, không phải thời hạn diễn giải hay xử trí chuyên môn. Khi tổ chức có chính sách chuyên môn riêng, hệ thống tiếp nhận nó từ cấu hình/đầu vào có thẩm quyền; BA không suy ra từ giá trị kết quả.

Hàng đợi sau đóng nên lọc được theo:

- Đầu mối chính hiện hành và đơn vị dự phòng.
- Nghĩa vụ đang chờ nguồn kết quả, chờ nhận việc, chờ xác minh quyền hoặc chờ bằng chứng hoàn thành.
- Mốc rà đã đến nhưng chưa ghi nhận rà; mốc rà được đổi có lý do và người cho phép.
- Báo cáo đã có phiên bản mới nhưng nghĩa vụ tương ứng chưa được tạo hoặc chưa được liên kết.
- Gửi thất bại; có ACK kỹ thuật nhưng chưa có phản hồi nghiệp vụ được yêu cầu.
- Nghĩa vụ liên quan lượt đóng nhưng không có chủ, không có ngày rà hoặc có chủ đã ngừng hoạt động.

Không xóa hàng đợi sau khi in phiếu đóng hành chính. Không coi việc báo cáo chưa có vào ngày dự kiến là “dịch vụ không tồn tại”. Nó là một ngoại lệ cần kiểm tra tình trạng nguồn, liên kết và trách nhiệm.

### Ví dụ lịch rà hành chính

| Mốc | Thời điểm giả lập | Người rà | Câu hỏi kiểm tra | Hành động dữ liệu nếu thiếu |
|---|---|---|---|---|
| M0 | D0, 16:00 | Điều phối lượt | Danh sách nghĩa vụ đã chụp đủ và có đầu mối nhận chưa? | Giữ trách nhiệm hiện hành, xử lý thiếu liên kết/giao việc |
| M1 | D+1, 09:00 | Điều phối trả sau | Nguồn báo cáo có sự kiện mới không; sự kiện đã vào hàng đợi chưa? | Kiểm tra nguồn và mở ngoại lệ tích hợp nếu cần |
| M2 | D+1, 15:00 | Đầu mối nghĩa vụ | Bằng chứng công việc yêu cầu đã đủ theo phạm vi được giao chưa? | Giữ nghĩa vụ mở; ghi lý do và tuyến xử lý được duyệt |
| M3 | D+2, 09:00 | Đối soát tài chính | Khoản bên bảo hiểm dự kiến trả đã có chứng từ thực thu chưa? | Ghi công nợ, không sửa trạng thái kết quả |

Mốc D+1 hay D+2 không áp dụng cho trường hợp thực tế. Không dùng bảng này như lịch hướng dẫn chăm sóc người bệnh.

## 8. Phiên bản, sửa đổi và các sự kiện trả sau

### 8.1. Kết quả mới không phải lần khám mới mặc định

Một báo cáo được phát hành sau khi lượt đóng vẫn tham chiếu đúng lượt và yêu cầu dịch vụ nguồn. Không tạo thêm lượt hoặc sao chép yêu cầu chỉ để đưa báo cáo vào một màn hình còn mở. Nếu có một tương tác mới thực sự cần quản lý riêng, việc tạo lượt mới tuân theo đầu vào và quy trình đã duyệt; vẫn giữ quan hệ nguồn gốc với lượt cũ.

### 8.2. Sửa báo cáo sau khi đã có xác nhận

Giả sử `REP-SIM-B/v1` đã được cung cấp đúng phạm vi. Sau đó nguồn có thẩm quyền phát hành `REP-SIM-B/v2` với quan hệ thay thế. Hệ thống phải:

1. Giữ bản v1, trạng thái lịch sử và bằng chứng ai đã nhận/xem v1.
2. Ghi quan hệ v2 thay thế v1, lý do sửa ở phạm vi người dùng được phép biết và nguồn phê duyệt.
3. Tạo công việc phiên bản mới hoặc mở một nhánh nghĩa vụ mới có liên hệ rõ ràng; không sửa bằng chứng v1 thành v2.
4. Xác minh lại tuyến người nhận và quyền tại thời điểm xử lý v2.
5. Đánh dấu v1 không còn là bản hiện hành tại nơi có quyền hiển thị; không xóa dấu vết trước đó.
6. Theo dõi công việc đối với v2 cho đến khi đủ bằng chứng theo quy trình đã duyệt.

Nếu nghĩa vụ gốc đã hoàn tất trước v2, có thể giữ nguyên việc hoàn tất lịch sử của nghĩa vụ v1 và tạo nghĩa vụ bổ sung cho v2. Như vậy báo cáo “đã xong tại thời điểm T” vẫn đúng, đồng thời màn hình hiện tại cho thấy có việc mới. Không âm thầm đổi lịch sử thành “chưa bao giờ hoàn tất”.

### 8.3. Chốt danh sách và xử lý sự kiện đến muộn

Bản chụp tại đóng hành chính phải có thời điểm cắt dữ liệu và phiên bản tập nghĩa vụ. Sự kiện phát sinh sau thời điểm đó được thêm bằng quan hệ bổ sung. Một sự kiện nghiệp vụ có định danh ổn định; nhận lặp không sinh thêm việc, thêm lần thu hay thêm thông báo không kiểm soát.

Ví dụ khóa chống lặp của bài: `sourceEventId + eventType + targetBusinessVersion`. Khóa này chỉ là thiết kế minh họa; cần chốt phạm vi duy nhất và chính sách xử lý sự kiện nguồn sửa nội dung. Nhận cùng mã sự kiện nhưng nội dung mâu thuẫn phải được cách ly để xác minh, không tự ghi đè.

## 9. Quyền truy cập, người nhận và bằng chứng

### 9.1. Phân biệt ba chủ thể

- **Người chịu trách nhiệm công việc:** chịu trách nhiệm bảo đảm nghĩa vụ được xử lý theo vai trò.
- **Người được phép truy cập nội dung:** có quyền hiện hành với đúng mục đích và phạm vi.
- **Người nhận thông tin cuối:** người được phép nhận qua kênh đã xác minh; có thể khác người quản lý công việc.

Ba chủ thể có thể trùng nhau nhưng không nên mặc định. Điều phối viên chỉ cần biết “đang chờ nhận việc” có thể không cần đọc toàn văn báo cáo. Nhân viên tài chính cần đối soát phí có thể không cần thấy nội dung chuyên môn. Người đại diện từng được phép nhận trước đây cần được kiểm tra phạm vi/hiệu lực hiện tại theo chính sách, không coi dữ liệu liên hệ cũ là quyền vĩnh viễn.

### 9.2. Ma trận quyền minh họa

| Vai trò giả lập | Được làm trong bài | Không được tự làm |
|---|---|---|
| Nhân viên hành chính lượt | Ghi thao tác đóng theo đầu vào được duyệt, xem tóm tắt việc còn mở | Phê duyệt báo cáo, diễn giải kết quả, tự quyết định kết thúc chuyên môn |
| Điều phối trả sau | Theo dõi hàng đợi, đề nghị phân công, kiểm tra bằng chứng nhận việc theo quyền | Tự cho mình quyền đọc mọi nội dung, coi gửi tin là xong |
| Người nhận trách nhiệm được ủy quyền | Nhận đúng phạm vi, ghi bằng chứng công việc của vai trò | Nhận thay người khác bằng tài khoản dùng chung không truy nguyên |
| Vai trò nguồn phát hành | Cung cấp sự kiện phê duyệt/phát hành/sửa đổi theo quyền ngoài phạm vi bài | Bị hệ thống hành chính suy đoán thay một quyết định chuyên môn |
| Nhân viên tài chính | Xử lý dòng phí, phân bổ bên trả, chứng từ thu/hoàn theo quyền | Sửa báo cáo, đóng nghĩa vụ trả kết quả để khớp sổ |
| Người kiểm tra được phép | Xem nhật ký trong phạm vi phục vụ kiểm tra | Thay đổi bằng chứng gốc mà không có sự kiện hiệu chỉnh |

### 9.3. Nội dung thông báo tối thiểu

Thông báo thử nghiệm chỉ nên nói có công việc cần xử lý và hướng người được phép đến hệ thống kiểm soát truy cập. Không đưa nội dung báo cáo, định danh đầy đủ, thông tin bảo hiểm hoặc đường dẫn chứa mã bí mật vào phần xem trước.

Ví dụ giao diện giả lập, không phải tin nhắn được gửi thật:

```text
Có công việc trả sau OBL-SIM-B cần xác nhận trong hệ thống nội bộ.
Phạm vi: tiếp nhận nghĩa vụ theo dõi báo cáo dự kiến.
Gói giao việc: HDO-SIM-02, phiên bản 1.
Vui lòng đăng nhập để kiểm tra quyền và phản hồi.
```

Khi một quyền nhận thông tin bị thu hồi, dừng các lần gửi chưa diễn ra trong phạm vi bị thu hồi, hủy hiệu lực truy cập theo chính sách và giữ bằng chứng lịch sử phù hợp. Không xóa người chịu trách nhiệm công việc như một tác dụng phụ. Điều phối phải tìm tuyến nhận hợp lệ khác; nghĩa vụ còn mở vẫn có chủ trong lúc xử lý.

### 9.4. Nhật ký phải trả lời được câu hỏi kiểm tra

Với mỗi sự kiện đóng lượt, giao/nhận việc, từ chối truy cập, phát hành phiên bản, gửi thất bại và hoàn tất nghĩa vụ, lưu ít nhất: mã sự kiện, thời điểm phát sinh và tiếp nhận, chủ thể thực hiện, vai trò, đối tượng/phiên bản, mục đích, kết quả, lý do và mã tương quan. Không ghi toàn văn nội dung nhạy cảm vào log chỉ để dễ tìm kiếm.

Bằng chứng nguồn gốc phiên bản cho biết ai/cái gì tạo hoặc sửa bản dữ liệu. Nhật ký sử dụng cho biết sự kiện truy cập/thao tác xảy ra thế nào. Hai loại bằng chứng hỗ trợ nhau, không thay thế nhau. Thời hạn lưu, quyền đọc log và cơ chế sửa sai là chính sách quản trị được tổ chức xác lập, không suy từ ví dụ trong bài.

## 10. Sản phẩm mẫu: đóng lượt nhưng còn hai nghĩa vụ

### 10.1. Dữ kiện cố định

Tại cơ sở giả lập `CS-SIM-A`, chủ thể hư cấu `SUB-SIM-041` có lượt `ENC-SIM-410`. Thời điểm D0, 16:00 là mốc học tập, không gắn với một người bệnh thật. Đầu vào `ADM-INPUT-17` do vai trò có thẩm quyền cung cấp đã xác định có thể thực hiện công việc kết thúc hành chính theo chính sách giả lập. Không có dữ liệu chuyên môn hoặc lý do chuyên môn nào được suy ra trong bài.

Có ba dòng dịch vụ ký hiệu A, B, C; ký hiệu không biểu thị loại xét nghiệm hay can thiệp. Quyết định tạo/hủy các yêu cầu đã có từ nguồn có thẩm quyền, chỉ được dùng như dữ kiện.

| Dòng | Giá giả lập | Người bệnh chịu | Bảo hiểm giả lập chịu | Trạng thái dữ liệu đầu vào tại D0 |
|---|---:|---:|---:|---|
| A | 300.000 | 100.000 | 200.000 | Phiên bản báo cáo được phép phát hành đã có; công việc liên quan có đủ bằng chứng hoàn thành |
| B | 900.000 | 300.000 | 600.000 | Có nghĩa vụ tạo/trả báo cáo dự kiến, chưa có phiên bản được phép phát hành |
| C | 400.000 | 400.000 | 0 | Đã có quyết định hủy hợp lệ sau khi thu tiền; chờ thực hiện hoàn tiền |
| **Tổng ban đầu** | **1.600.000** | **800.000** | **800.000** | Phân bổ theo thỏa thuận giả lập đã được chấp nhận |

Tại D0:

- Người bệnh giả lập đã nộp 800.000 đồng, có chứng từ `RCPT-P-01`.
- Bảo hiểm giả lập đã thực trả 400.000 đồng, có chứng từ `RCPT-I-01`; 400.000 đồng còn lại chưa thu.
- Nguồn có thẩm quyền duyệt điều chỉnh hủy dòng C là 400.000 đồng. Toàn bộ dòng C do người bệnh chịu, nên đề nghị hoàn 400.000 đồng chỉ thuộc bên đã nộp khoản này.
- Đề nghị hoàn `RF-SIM-01` được duyệt nhưng **chưa có bằng chứng chuyển tiền hoàn thành** tại D0.
- Đầu mối ban đầu của nghĩa vụ B là `COORD-A`; `TEAM-RETURN-1` được đề nghị nhận qua `HDO-SIM-02`.
- Điều phối tài chính `FIN-A` đã chấp nhận việc `FIN-SIM-03` về công nợ và hoàn tiền.

Hai nghĩa vụ còn mở khi đóng hành chính là `OBL-SIM-B` về báo cáo trả sau và `FIN-SIM-03` về xử lý tài chính. Chúng có liên hệ với cùng lượt nhưng có phạm vi và điều kiện hoàn thành khác nhau.

### 10.2. Trình tự giao nhận và đóng hành chính

| Thời điểm học tập | Sự kiện | Trạng thái sau sự kiện |
|---|---|---|
| D0, 15:40 | `COORD-A` gửi đề nghị nhận nghĩa vụ B, gói phiên bản 1 | `HDO-SIM-02=OFFERED`; `COORD-A` vẫn là chủ |
| D0, 15:42 | Kênh nội bộ trả ACK kỹ thuật | Chỉ ghi `TECH_ACK`; chưa đổi chủ |
| D0, 15:50 | Thành viên `STAFF-B` có quyền thay mặt `TEAM-RETURN-1` chấp nhận gói 1 | Ghi người chấp nhận, quyền thay mặt nhóm, thời điểm, phạm vi; đổi chủ hiện hành thành nhóm |
| D0, 15:55 | Chốt danh sách nghĩa vụ phiên bản 1 gồm B và việc tài chính | Lưu `CLOSE-SNAPSHOT-01`, mốc cắt dữ liệu, chủ từng việc và mốc rà |
| D0, 16:00 | Nhân viên có quyền ghi kết thúc hành chính dựa trên `ADM-INPUT-17` | `ENC-SIM-410=CLOSED_ADMIN`; B và việc tài chính vẫn mở |
| D+1, 09:00 | Tới mốc rà M1, chưa có sự kiện phát hành B | Chủ B ghi kết quả rà, kiểm tra tình trạng nguồn theo quy trình; không đánh dấu hoàn thành |
| D+1, 10:00 | Nguồn cung cấp sự kiện hợp lệ `REP-SIM-B/v1=RELEASED` | Liên kết B, tạo việc theo phiên bản; kiểm tra lại tuyến nhận/quyền |
| D+1, 10:05 | Thông báo đến người nhận được phép thất bại | Ghi lỗi giao nhận, giữ việc mở và có chủ; không sửa trạng thái lượt |
| D+1, 11:00 | Kênh được phép khác có bằng chứng phù hợp theo chính sách giả lập | Ghi đúng loại bằng chứng; chưa tự kết luận các công việc khác hoàn tất |
| D+1, 13:00 | Vai trò có thẩm quyền ghi đủ bằng chứng công việc cần thiết của v1 theo quy trình | Đóng nghĩa vụ phiên bản v1, giữ lịch sử |
| D+1, 14:00 | Nguồn phát hành v2 thay v1 | Tạo nghĩa vụ bổ sung `OBL-SIM-B-V2`, có chủ/mốc rà và kiểm tra quyền mới; không kế thừa xác nhận v1 |

Hàng lúc 13:00 không mô tả nội dung xử lý chuyên môn. Hệ thống chỉ nhận bằng chứng hoàn thành từ vai trò được phép, cùng loại hành động và tham chiếu phù hợp. Người học không được tự điền một quyết định chẩn đoán hoặc điều trị vào chỗ đó.

### 10.3. Đối soát phí không phụ thuộc báo cáo đến sớm hay muộn

Sau điều chỉnh hủy C:

```text
Phí thuần = 1.600.000 - 400.000 = 1.200.000 đồng
Trách nhiệm người bệnh thuần = 800.000 - 400.000 = 400.000 đồng
Trách nhiệm bảo hiểm thuần = 800.000 đồng
Tổng trách nhiệm = 400.000 + 800.000 = 1.200.000 đồng
```

Tại D0, vì hoàn tiền chưa thực hiện:

| Chỉ tiêu | Người bệnh | Bảo hiểm | Tổng |
|---|---:|---:|---:|
| Trách nhiệm phí thuần | 400.000 | 800.000 | 1.200.000 |
| Tiền đã nhận | 800.000 | 400.000 | 1.200.000 |
| Tiền đã hoàn thực tế | 0 | 0 | 0 |
| Tiền thuần đã nhận | 800.000 | 400.000 | 1.200.000 |
| Số còn phải thu | 0 | 400.000 | 400.000 |
| Nghĩa vụ phải hoàn | 400.000 | 0 | 400.000 |

Tổng tiền đã nhận bằng tổng phí thuần ở thời điểm này **không** chứng minh đã tất toán. Tổ chức còn nợ hoàn 400.000 đồng cho người bệnh và còn phải thu 400.000 đồng từ bảo hiểm. Không bù trừ hai bên để tuyên bố cả hai đã thanh toán đủ.

Tại D+1, giả sử `RF-SIM-01` có chứng từ xác nhận hoàn thành 400.000 đồng:

```text
Tiền thuần đã nhận từ người bệnh = 800.000 - 400.000 = 400.000
Tiền thuần đã nhận từ bảo hiểm = 400.000
Tổng tiền thuần = 800.000
Còn phải thu từ bảo hiểm = 800.000 - 400.000 = 400.000
Phí thuần 1.200.000 = tiền thuần 800.000 + phải thu 400.000
```

Tại D+2, nếu bảo hiểm trả nốt 400.000 đồng và có chứng từ đối chiếu, số phải thu mới về 0. `FIN-SIM-03` chỉ được hoàn tất khi đủ bằng chứng cho cả phần thu còn lại và hoàn tiền trong phạm vi được giao. Nếu việc được tách thành hai công việc con, phải ghi rõ cách tổng hợp trạng thái cha.

Phát hành `REP-SIM-B/v1` hay `v2` không tự làm thay đổi các con số trên. Nếu có điều chỉnh phí độc lập, phải có quyết định và chứng từ nghiệp vụ riêng, không lấy sự kiện sửa kết quả làm lệnh thu/hoàn. Không hoàn lại 400.000 đồng cho bảo hiểm vì bảo hiểm không chịu và không nộp tiền cho dòng C trong dữ kiện.

### 10.4. Điều kiện nghiệm thu của tình huống

- Trước 15:50, hệ thống vẫn hiển thị `COORD-A` chịu trách nhiệm B dù đã có ACK kỹ thuật.
- Sau 15:50, tra được ai đã thay mặt nhóm chấp nhận, gói nào, phiên bản nào và quyền nào.
- Tại 16:00, trạng thái đóng hành chính không làm mất B hoặc việc tài chính khỏi hàng đợi.
- Lần rà M1 chưa có báo cáo chỉ ghi nhận ngoại lệ/tình trạng, không tạo bằng chứng báo cáo đã được nhận.
- Sự kiện v1 đến lặp hai lần chỉ tạo một công việc phiên bản v1 và không tạo khoản thu trùng.
- Lỗi gửi 10:05 giữ nghĩa vụ mở, có chủ và có đường xử lý; không đặt trạng thái “đã thông báo thành công”.
- V2 giữ được v1 và xác nhận lịch sử, đồng thời tạo việc mới chưa được hoàn tất bằng xác nhận v1.
- Trước khi hoàn tiền có chứng từ, màn hình không trừ 400.000 đồng khỏi số tiền thực giữ.
- Dù tổng tiền tại D0 khớp phí thuần, hệ thống vẫn hiện đúng một khoản phải hoàn và một khoản phải thu của hai bên khác nhau.

### 10.5. Bộ quy tắc đầu ra và lý do thiết kế

Bộ đặc tả nghiệm thu của ca gồm bảng trạng thái tại mục 10.2, bảng đối soát từng bên tại mục 10.3 và các điều kiện tại mục 10.4. Bảng quyết định dưới đây chốt hành vi đầu-cuối để nhóm vận hành có thể kiểm thử mà không cần đọc nội dung chuyên môn của báo cáo.

| Mã | Given: điều kiện đã có | When: sự kiện | Then: đầu ra kiểm chứng được |
|---|---|---|---|
| AC-01 | Gói 1 còn hiệu lực, nhóm chưa nhận | Kênh trả ACK lúc 15:42 | Lưu ACK; chủ B vẫn là COORD-A; không xóa việc khỏi hàng đợi |
| AC-02 | STAFF-B có quyền nhận thay nhóm và đang nhận đúng gói 1 | Chấp nhận lúc 15:50 | Bằng chứng HDO-SIM-02 và chủ TEAM-RETURN-1 được ghi nhất quán; giữ chủ cũ trong lịch sử |
| AC-03 | ADM-INPUT-17 hợp lệ, bản chụp chứa B và FIN-SIM-03, các điều kiện hành chính đều đạt | Ghi đóng lúc 16:00 | Lượt CLOSED_ADMIN; hai nghĩa vụ vẫn mở với chủ và mốc rà; không tất toán tài chính |
| AC-04 | REP-SIM-B/v1 đã có đủ bằng chứng công việc; nguồn phát hành v2 thay v1 | Nhận v2 lần đầu, rồi nhận lại cùng sự kiện | Chỉ một nghĩa vụ bổ sung OBL-SIM-B-V2 có chủ/mốc rà; không dùng xác nhận v1 và không tạo phí mới |
| AC-05 | RF-SIM-01 mới được duyệt, chưa có chứng từ thực hoàn | Xem đối soát tại D0 | Thực giữ 1.200.000; phải hoàn người bệnh 400.000 và phải thu bảo hiểm 400.000 vẫn hiện riêng |

Ba điểm phân tích thiết kế:

1. **Chốt bản chụp, không chốt mọi vòng đời:** CLOSE-SNAPSHOT-01 chứng minh còn việc gì tại D0; các sự kiện v1/v2 bổ sung về sau không làm sai báo cáo lịch sử. Nhờ vậy không cần mở lượt giả hay sửa ngược thời điểm đóng.
2. **Đổi chủ bằng bằng chứng chấp nhận đúng gói:** gói bàn giao có phiên bản để người nhận biết chính xác mình nhận gì. ACK chỉ chứng minh kênh hoạt động; nếu dùng nó để đổi chủ thì khoảng 15:42–15:50 bên cũ có thể đã bị gỡ còn bên mới chưa thực sự chấp nhận trách nhiệm.
3. **Tách sổ bên trả và phiên bản báo cáo:** trách nhiệm phí xuất phát từ dòng dịch vụ/điều chỉnh hợp lệ, không xuất phát từ số lần báo cáo đến. Vì thế tổng tiền khớp không che hai nghĩa vụ ngược chiều, và v2 không tự tạo lần thu mới.

**Nhánh ngoại lệ có đầu ra rõ:** nếu gửi lúc 10:05 thất bại, giữ việc phiên bản v1 mở tại TEAM-RETURN-1, lưu lần gửi lỗi và giao xử lý kênh hợp lệ theo quyền. Nếu không có quyền với kênh thay thế thì chưa gửi nội dung, không lấy lỗi kênh làm lý do đóng nghĩa vụ; tuyến điều phối phải tiếp nhận việc xử lý. Chỉ bằng chứng thực sự đủ theo quy trình ở 13:00 mới cho phép đóng nhánh v1, không đóng sẵn nhánh v2 xuất hiện sau đó.

## 11. Ngoại lệ cần mô tả trong đặc tả

| Ngoại lệ | Phát hiện bằng | Xử lý dữ liệu/trách nhiệm | Bằng chứng không được làm mất |
|---|---|---|---|
| Danh sách trả sau tải lỗi lúc đóng | Không có phiên bản chụp danh sách hoặc tổng nguồn không khớp | Không giả định danh sách rỗng; xử lý lỗi và giữ chủ hiện hành | Lỗi nguồn, lần thử, người quyết định xử lý ngoại lệ |
| Người nhận việc từ chối | Phản hồi nghiệp vụ có lý do | Đề nghị thành từ chối; chủ cũ tiếp tục hoặc có bên dự phòng nhận hợp lệ | Gói giao, phản hồi, thời điểm và chủ trong từng khoảng |
| Không có phản hồi trước mốc rà | Hàng đợi mốc rà | Chuyển điều phối đã được duyệt, không tự nhận thay | Mốc gốc, các lần nhắc, quyết định đổi mốc |
| Báo cáo đến nhưng không khớp chủ thể/yêu cầu | Kiểm tra quan hệ và định danh | Cách ly liên kết nghi vấn, giao xác minh; không phát tán bản nghi sai | Dữ liệu nguồn theo quyền, lý do cách ly, người xác minh |
| Hai hồ sơ được nghi trùng sau khi đóng | Tín hiệu nghi trùng có nguồn | Chuyển người có quyền xác minh và phê duyệt trước mọi hợp nhất; giữ quan hệ nguồn, không tự đổi người nhận | Định danh trước/sau, người phê duyệt, ảnh hưởng nghĩa vụ/quyền/phí |
| Có hai lịch gần nhau cho cùng chủ thể | Mã lịch và lượt có quan hệ riêng | Xác minh lịch nào dẫn đến lượt nào; không hủy nghĩa vụ hoặc cộng phí chỉ vì cùng ngày | Từng lịch, lượt, yêu cầu và quyết định điều chỉnh |
| Dịch vụ bị hủy sau khi thu | Quyết định hủy hợp lệ cùng dòng phí gốc | Tách hủy dịch vụ, điều chỉnh phí và hoàn tiền; theo dõi từng bên | Lệnh hủy, phê duyệt điều chỉnh, người nhận hoàn và chứng từ thực hoàn |
| Báo cáo bị nguồn rút hiệu lực | Sự kiện được phép từ nguồn có thẩm quyền | Đánh dấu hiệu lực theo nguồn, tạo việc xử lý tuyến nhận/lịch sử; không xóa báo cáo | Phiên bản đã từng cung cấp, người nhận, lý do và thời điểm hiệu lực |
| Quyền người nhận hết hiệu lực | Kiểm tra quyền tại thời điểm xử lý | Ngừng gửi phần không được phép, chuyển tuyến hợp lệ; giữ nghĩa vụ có chủ | Quyết định từ chối quyền, lịch sử các lần gửi hợp lệ trước đó |
| Sự kiện đến ngoài thứ tự | So thứ tự/phiên bản và thời điểm nguồn | Không đưa bản cũ thành hiện hành chỉ vì tới sau; ghi nhận để đối soát | Thời điểm phát sinh, tiếp nhận, phiên bản và khóa sự kiện |
| Hệ thống nguồn không kết nối | Trạng thái tích hợp và đối soát nguồn | Ghi việc kiểm tra và tuyến dự phòng được duyệt, không đánh dấu hoàn thành tự động | Khoảng gián đoạn và danh sách sự kiện cần đối soát |

Lỗi định danh hoặc quyền có thể cần hạn chế việc phát hành thông tin trong khi xác minh, nhưng không làm biến mất trách nhiệm theo dõi. Không tự chẩn đoán mức độ quan trọng của báo cáo để quyết định bỏ qua một kiểm tra hành chính.

## 12. Dữ liệu tối thiểu và kiểm soát tính nhất quán

Một mẫu logic dùng để thảo luận yêu cầu, không phải payload chuẩn triển khai:

```text
FollowUpObligation
  obligationId: OBL-SIM-B
  obligationRevision: 3
  subjectRef: SUB-SIM-041
  encounterRef: ENC-SIM-410
  sourceRequestRef: REQ-SIM-B
  expectedReportRef: REP-SIM-B
  currentReleasedVersion: v1 hoặc chưa có
  obligationScope: theo dõi chuỗi trả sau theo quy trình được duyệt
  currentOwner: TEAM-RETURN-1
  acceptedHandoverRef: HDO-SIM-02/revision-1
  nextReviewAt: mốc học tập có múi giờ
  reviewPolicyRef: POLICY-SIM-RETURN
  status: AWAITING_REQUIRED_ACTION
  accessContextRef: tham chiếu quyền và mục đích
  financialWorkRef: FIN-SIM-03
  closureSnapshotRef: CLOSE-SNAPSHOT-01
  completionEvidenceRefs: các bằng chứng đúng phạm vi nếu đã có
```

Mẫu này không chứa nội dung kết quả, thông tin liên hệ thật hoặc mật khẩu. Mã tham chiếu cho phép những vai trò khác nhau xem đúng phần họ cần.

### 12.1. Kiểm soát tại điểm ghi

- Đóng hành chính và bảo toàn danh sách việc cần có tính nhất quán: nếu không thể ghi liên hệ nghĩa vụ thì không báo thành công hoàn toàn.
- Chấp nhận chuyển giao kiểm tra phiên bản đề nghị, trạng thái hiện hành, quyền người nhận và đầu mối cũ trước khi đổi chủ.
- Hoàn tất nghĩa vụ cần loại bằng chứng phù hợp, đúng phiên bản và đúng vai trò, không chỉ có ô ghi chú tự do “xong”.
- Xử lý sự kiện lặp phải có khóa đối chiếu; gửi lại sau lỗi không làm sinh chủ thứ hai hoặc phí thứ hai.
- Việc khắc phục dữ liệu sai là một thao tác có lý do và thẩm quyền, giữ dấu vết trước/sau; không sửa trực tiếp log cũ để cho khớp màn hình.

### 12.2. Đối soát định kỳ ở mức nghiệp vụ

Đối soát không chỉ đếm số báo cáo. Cần so ít nhất bốn tập:

1. Yêu cầu/lần thực hiện còn nghĩa vụ trả sau theo nguồn.
2. Báo cáo và phiên bản được nguồn thông báo/phát hành.
3. Công việc tương ứng cùng chủ hiện hành và bằng chứng.
4. Dòng phí, điều chỉnh và dòng tiền của từng bên.

Ví dụ một báo cáo v2 có trong nguồn nhưng không có nghĩa vụ theo phiên bản là lỗi cần xử lý dù tổng số báo cáo bằng tổng số công việc. Ngược lại, hai lần truyền cùng v1 không phải hai nghĩa vụ độc lập. Báo cáo quản trị nên nêu rõ đơn vị đếm: lượt, báo cáo, phiên bản hay nghĩa vụ.

## 13. Câu hỏi khai thác yêu cầu với đơn vị vận hành

Các câu hỏi này phục vụ BA xác định chính sách có thẩm quyền, không dùng để BA tự quyết chính sách:

- “Đóng lượt” trên từng màn hình hiện nay đóng công việc hành chính nào? Có đang vô tình đóng hàng đợi khác không?
- Nguồn nào cung cấp đầu vào cho thao tác đóng, và ai được ghi nhận thao tác đó?
- Tập nghĩa vụ trả sau được xác định từ đối tượng nào? Cách chứng minh danh sách đầy đủ là gì?
- Ai đang chịu trách nhiệm trong khoảng từ lúc đề nghị giao đến khi bên nhận chấp nhận?
- Một nhóm nhận việc bằng cơ chế nào? Ai có quyền nhận thay và thay ca được chứng minh ra sao?
- Xác nhận “đã nhận” đang có nghĩa nhận công việc, nhận thông báo, xem bản báo cáo hay hoàn thành hành động nào?
- Khi có bản sửa đổi, người nào phải nhận việc mới? Ai định nghĩa điều kiện hoàn thành mà hệ thống được phép ghi?
- Nếu người nhận mất quyền hoặc liên hệ không còn hợp lệ, tuyến thay thế nào đã được phê duyệt?
- Mốc rà được cấu hình ở đâu, ai cho phép đổi và báo cáo nào phát hiện việc quá mốc?
- Quy trình điều chỉnh/hủy dịch vụ có tách khỏi thu/hoàn và phân bổ bên trả không?
- Những báo cáo nào cần chốt số tại một thời điểm, và bằng chứng sau thời điểm đó được bổ sung thế nào?

Đầu ra nên là bảng quyết định, từ điển trạng thái và tiêu chí nghiệm thu được chủ quy trình xác nhận. Không dùng tên một tài nguyên chuẩn để thay cho câu trả lời nghiệp vụ còn thiếu.

## Lỗi thường gặp và cách sửa

| Lỗi | Vì sao nguy hiểm cho nghiệp vụ | Cách sửa |
|---|---|---|
| Một trường `completed=true` cho mọi thứ | Không biết xong hành chính, kết quả hay phí | Tách các trục trạng thái và giải thích trên giao diện |
| Đóng lượt thì xóa việc trong inbox | Nghĩa vụ trả sau không còn được quản lý | Hàng đợi dựa vào nghĩa vụ, không chỉ lượt đang mở |
| Gửi email thành công thì đổi chủ | Chưa có bằng chứng người có thẩm quyền nhận | Hai bước đề nghị/chấp nhận, giữ chủ cũ đến khi hợp lệ |
| Người nghỉ ca bị xóa ngay khỏi nghĩa vụ | Không còn truy được khoảng trách nhiệm | Chuyển giao/dự phòng có bằng chứng, giữ lịch sử |
| Dùng xác nhận v1 cho v2 | Che mất việc cần thực hiện với bản hiện hành | Công việc và xác nhận gắn phiên bản cụ thể |
| Đọc được báo cáo là coi đã hoàn tất | Truy cập không tương đương thực hiện công việc | Điều kiện hoàn tất theo loại bằng chứng được duyệt |
| Gán quyền rộng để giải quyết việc tồn | Mở quá phạm vi và khó kiểm tra | Quyền tối thiểu, tuyến xử lý thiếu quyền có chủ |
| Gộp phải thu bảo hiểm với phải hoàn người bệnh | Tổng khớp nhưng quyền lợi từng bên sai | Sổ phụ theo bên, tách nghĩa vụ và tiền thực tế |
| Sửa báo cáo tự động sinh phí mới | Trùng thu không có căn cứ riêng | Điều chỉnh phí có quy trình và chứng cứ độc lập |
| Xóa báo cáo cũ hoặc lần gửi thất bại | Mất khả năng giải thích lịch sử | Giữ phiên bản, trạng thái và quan hệ thay thế có kiểm soát |
| Tự tạo lượt mới để chứa kết quả trả sau | Đứt nguồn gốc, dễ lặp lịch/phí | Giữ liên kết lượt/yêu cầu gốc; lượt mới cần đầu vào hợp lệ riêng |

## Bài thực hành

Bốn bài dưới đây độc lập, không cộng tiền hoặc trộn mã giữa các ca. Mọi thời điểm là mốc học tập giả lập; các đầu vào chuyên môn đều ngoài phạm vi.

### Bài 1: Phân loại các trạng thái không đồng nghĩa

Đầu vào: lượt ENC-EX-601 đã CLOSED_ADMIN hợp lệ; báo cáo R601 chưa được phát hành; nghĩa vụ O601 do TEAM-601 đã nhận hợp lệ phụ trách; chưa gửi thông báo vì chưa có báo cáo; tài chính còn phải thu bảo hiểm giả lập 150.000 đồng, không có khoản phải hoàn. Mốc rà hành chính M601 đã được cấu hình và chưa đến.

Đầu ra: lập bảng sáu trục ở mục 4, ghi trạng thái hoặc bằng chứng hiện có của mỗi trục; chỉ ra hai kết luận “đã xong” không được suy từ CLOSED_ADMIN. Không tự giả định một thông báo đã được tạo.

### Bài 2: Đề nghị bị từ chối đúng lúc hết ca

Đầu vào: O602 có chủ hiện hành A602. Đề nghị H602 còn hiệu lực đến 17:00 ngày học tập, bên nhận B602 đã từ chối có lý do lúc 16:55; A602 hết ca lúc 17:00. Chính sách dự phòng giả lập đã duyệt cho phép C602 nhận thay; người trực có quyền của C602 chấp nhận gói dự phòng H602-R lúc 16:58, việc đổi chủ được ghi thành công cùng bằng chứng. Lúc 17:02, B602 bấm lại liên kết H602 đã bị từ chối.

Đầu ra: viết bảng chủ hiện hành tại 16:54, 16:56, 16:59 và 17:02; nêu kết quả xử lý liên kết cũ và tối thiểu ba bằng chứng phải giữ. Không áp dụng cơ chế “hết ca thì xóa chủ”.

### Bài 3: Lỗi khi lưu bản chụp đóng lượt

Đầu vào: ENC-EX-603 đang OPEN; lệnh CL603 có đầu vào đóng hành chính hợp lệ, hai nghĩa vụ O603-A và O603-B đều có chủ/mốc rà. Khi xử lý CL603, hệ thống không lưu được liên hệ bản chụp với O603-B; bộ ghi của ca bảo đảm thao tác đóng thất bại thì toàn bộ thay đổi của CL603 được hủy. Người dùng thử lại cùng mã CL603 sau khi lỗi được khắc phục; chưa có thay đổi nghiệp vụ nào khác.

Đầu ra: viết ba tiêu chí Given–When–Then cho lần đầu thất bại, lần thử lại thành công và một lần gửi lại sau thành công; quy định trạng thái lượt, số sự kiện đóng thành công và số nghĩa vụ còn mở. Không coi lỗi tải/lưu là danh sách rỗng.

### Bài 4: Đặc tả tổng hợp bàn giao, phiên bản và đối soát

Dùng dữ liệu sau, **không cộng dồn với tình huống ENC-SIM-410**. Tất cả là dữ liệu giả lập.

Lượt `ENC-EX-520` có đầu vào hợp lệ cho thao tác kết thúc hành chính. Có nghĩa vụ `OBL-EX-D` đang chờ báo cáo dự kiến D và do `COORD-X` chịu trách nhiệm. Lúc 16:00, `COORD-X` đề nghị giao cho `TEAM-Y` qua `HDO-EX-01`, gói phiên bản 1. Lúc 16:02, kênh trả ACK kỹ thuật. Lúc 16:05, phạm vi gói được bổ sung một đầu việc đối soát liên kết, tạo phiên bản 2. Lúc 16:10, người `STAFF-Y` bấm chấp nhận liên kết phiên bản 1. Chưa có chấp nhận phiên bản 2.

Ngày học tập sau đó, D/v1 được nguồn phát hành và các công việc liên quan v1 được ghi đủ bằng chứng đúng quy trình. Sau đó nguồn phát hành D/v2 thay v1. Một người đại diện trước đây từng có quyền nhận thông tin, nhưng quyền đó đã hết hiệu lực trước khi hệ thống định gửi thông báo v2.

Dữ liệu phí độc lập của bài tập:

| Dòng | Phí trước điều chỉnh | Người bệnh chịu | Bảo hiểm chịu |
|---|---:|---:|---:|
| D | 700.000 | 200.000 | 500.000 |
| E | 300.000 | 300.000 | 0 |

Người bệnh đã nộp 500.000 đồng, bảo hiểm đã nộp 200.000 đồng. Nguồn có thẩm quyền quyết định hủy E sau thu và đã duyệt hoàn 300.000 đồng; chưa thực hiện hoàn.

Yêu cầu đầu ra Bài 4:

1. Xác định chủ hiện hành của `OBL-EX-D` lúc 16:02 và sau 16:10. Giải thích vì sao.
2. Liệt kê dữ liệu còn thiếu để gói phiên bản 2 có thể được nhận hợp lệ và để lượt được đóng theo chính sách giả lập.
3. Đề xuất cách ghi nghĩa vụ cho D/v2 mà vẫn giữ đúng lịch sử v1. Quyền của người đại diện hết hiệu lực ảnh hưởng phần nào và không được làm mất phần nào?
4. Tính phí thuần, trách nhiệm thuần từng bên, tiền thực giữ, còn phải thu và phải hoàn tại thời điểm chưa hoàn. Sau khi hoàn có chứng từ, tính lại tiền thuần và khoản còn phải thu.
5. Viết bốn tiêu chí nghiệm thu, trong đó có một trường hợp sự kiện v2 đến lặp và một trường hợp thiếu quyền người nhận.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án Bài 1–4 sau khi tự làm</summary>

**Bài 1.** Hành chính: CLOSED_ADMIN; báo cáo: EXPECTED, chưa có bản được phép phát hành; nghĩa vụ: AWAITING_RELEASE, chủ TEAM-601, có M601; chuyển giao: ACCEPTED theo bằng chứng nhận của nhóm; thông báo: chưa khởi tạo nên chưa gán SENT/TECH_ACK/RECIPIENT_CONFIRMED; phí: OPEN, phải thu bảo hiểm 150.000, phải hoàn 0. Không suy báo cáo đã phát hành hoặc tài chính đã đối soát xong từ trạng thái hành chính, vì đó là các trục độc lập.

**Bài 2.** Chủ lần lượt là A602, A602, C602, C602. Từ chối không đổi chủ; lần nhận dự phòng hợp lệ lúc 16:58 mới đổi chủ nhất quán. Lần bấm 17:02 bị từ chối theo trạng thái H602, không đảo về B602. Giữ gói H602 và phản hồi từ chối 16:55; gói H602-R với người có quyền nhận lúc 16:58; lịch sử chủ trước/sau cùng mốc rà, lý do dự phòng và sự kiện bấm liên kết cũ. Nhờ vậy không có khoảng trống khi A602 hết ca.

**Bài 3.** (1) Given ENC-EX-603 đang OPEN và hai nghĩa vụ còn mở; When CL603 không lưu đủ liên hệ O603-B; Then giao dịch thất bại, lượt vẫn OPEN, số sự kiện đóng thành công bằng 0, cả hai nghĩa vụ và chủ/mốc rà không bị xóa. (2) Given lỗi đã khắc phục và không có thay đổi khác; When thử lại CL603; Then chỉ ghi một lần đóng thành công, CLOSED_ADMIN liên kết đủ hai nghĩa vụ còn mở có chủ. (3) Given CL603 đã thành công; When nhận lại cùng mã và cùng nội dung; Then trả lại kết quả cũ, vẫn một sự kiện đóng và hai nghĩa vụ, không tạo thêm bản sao. Các tiêu chí cùng kiểm chứng tính nhất quán và chống lặp, không chỉ thông báo giao diện.

**Bài 4: đối chiếu năm yêu cầu:**

1. `COORD-X` vẫn là chủ tại 16:02 vì chỉ có ACK kỹ thuật. Sau 16:10 vẫn chưa đổi chủ: chấp nhận phiên bản 1 đã cũ không hợp lệ cho phạm vi phiên bản 2. Cần phản hồi rõ và giữ việc có chủ, không coi đây là lỗi tự động đã giải quyết.
2. Cần phạm vi phiên bản 2, người có thẩm quyền nhận thay nhóm, bằng chứng chấp nhận còn hiệu lực, mốc rà, dự phòng, quyền/mục đích và bản chụp việc còn mở. Các điều kiện đóng khác phải dựa trên chính sách và đầu vào được duyệt; không suy từ nội dung báo cáo.
3. Giữ nghĩa vụ và bằng chứng v1 đã hoàn tất, tạo nghĩa vụ bổ sung liên kết D/v2 với chủ và mốc rà riêng. Không dùng xác nhận v1 cho v2. Không gửi v2 cho người đại diện đã hết quyền; xử lý tuyến nhận hợp lệ khác. Việc mất quyền không xóa nghĩa vụ hoặc lịch sử đã có.
4. Phí ban đầu 1.000.000; sau hủy E còn 700.000. Người bệnh chịu 200.000, bảo hiểm chịu 500.000. Chưa hoàn: tiền thực giữ 700.000 gồm 500.000 người bệnh và 200.000 bảo hiểm; phải hoàn người bệnh 300.000, phải thu bảo hiểm 300.000. Hai khoản không bù trừ cho nhau. Sau thực hoàn: tiền thuần 400.000 gồm 200.000 mỗi bên; còn phải thu bảo hiểm 300.000, phải hoàn bằng 0. Phí thuần 700.000 = tiền thuần 400.000 + phải thu 300.000.
5. Bốn tiêu chí gợi ý: (a) Given COORD-X đang là chủ, When nhận ACK kỹ thuật 16:02, Then COORD-X vẫn là chủ vì chưa có chấp nhận nghiệp vụ. (b) Given gói 2 đã thay gói 1, When STAFF-Y chấp nhận liên kết gói 1, Then không đổi chủ và yêu cầu xác nhận gói hiện hành vì phạm vi đã đổi. (c) Given một công việc D/v2 đã được tạo, When cùng sự kiện D/v2 đến lặp với cùng nội dung, Then vẫn chỉ một công việc D/v2, không tạo phí mới vì truyền lặp không phải nghĩa vụ mới. (d) Given quyền đại diện hết hiệu lực trước lần gửi, When hệ thống định gửi v2, Then chặn cung cấp nội dung, giữ nghĩa vụ mở và giao xử lý tuyến nhận hợp lệ vì mất quyền không xóa trách nhiệm. Có thể bổ sung tiêu chí không trừ tiền hoàn dự kiến khỏi thực giữ trước khi có chứng từ.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao “đã gửi thông báo” không đủ để chứng minh người nhận đã chấp nhận nghĩa vụ?
2. Có thể cùng lúc hiển thị CLOSED_ADMIN và AWAITING_RELEASE không? Vì sao?
3. Vì sao một lần cập nhật siêu dữ liệu ở hệ thống nguồn chưa chắc là phiên bản báo cáo nghiệp vụ mới?
4. Nếu nhóm đủ thẩm quyền nhận việc nhưng chưa có quyền đọc nội dung, điều gì phải tiếp tục tồn tại?
5. Vì sao tổng tiền thực nhận bằng phí thuần vẫn chưa chứng minh từng bên đã tất toán?
6. Bản chụp tại thời điểm đóng, bằng chứng nguồn gốc phiên bản và nhật ký truy cập trả lời ba loại câu hỏi khác nhau nào?

<details>
<summary>Mở đáp án câu hỏi tự kiểm tra 1–6</summary>

1. Gửi/ACK là bằng chứng kênh trao đổi, không chứng minh ý chí nhận đúng phạm vi công việc. Chỉ xác nhận hợp lệ của bên có thẩm quyền đối với gói còn hiệu lực mới làm đổi chủ theo thiết kế bài.
2. Có. Trục hành chính của lượt độc lập với sự sẵn sàng báo cáo và nghĩa vụ trả sau; phải giữ hàng đợi có chủ/mốc rà để sự độc lập đó không làm mất việc.
3. Nguồn có thể chỉ thay siêu dữ liệu mà không phát hành nội dung mới. Cần quy tắc ánh xạ phiên bản nghiệp vụ và trạng thái phát hành được xác nhận, nếu không sẽ sinh việc hoặc thông báo trùng.
4. Nghĩa vụ mở với chủ hiện hành, phạm vi và mốc rà vẫn tồn tại. Cần việc xử lý quyền tối thiểu hoặc chuyển giao hợp lệ có bằng chứng; không cho mượn tài khoản, không tự coi hoàn thành vì thiếu quyền.
5. Một bên có thể nộp thừa còn bên kia nộp thiếu, như D0 vừa phải hoàn người bệnh vừa phải thu bảo hiểm 400.000 đồng. Phải kiểm tra từng bên và chứng từ thực thu/hoàn thay vì bù tổng.
6. Bản chụp trả lời “tại lúc đóng còn việc gì, ai chịu trách nhiệm”; bằng chứng nguồn gốc trả lời “ai/nguồn nào tạo hoặc sửa phiên bản”; nhật ký trả lời “ai truy cập/thao tác, khi nào, kết quả gì”. Không loại nào tự thay bằng chứng hoàn tất nghĩa vụ theo quy trình.

</details>

## Checklist nghiệm thu

- [ ] Định nghĩa CLOSED_ADMIN chỉ giới hạn hành chính, không suy quyết định chuyên môn hoặc trạng thái tài chính.
- [ ] Bộ trạng thái tách lượt, báo cáo, nghĩa vụ, chuyển giao, thông báo và phí; nhãn “đã xong” ghi rõ phạm vi.
- [ ] Bản chụp lúc đóng có mã/phiên bản, mốc cắt và liên kết đủ nghĩa vụ từ nguồn; lỗi tải/lưu không biến thành danh sách rỗng.
- [ ] Mỗi nghĩa vụ mở có đúng một chủ chính hiện hành, mốc rà có múi giờ và tuyến dự phòng đã được duyệt.
- [ ] Thử ACK, từ chối, hết hạn, nhận gói cũ và hai người nhận đồng thời không làm mất chủ hoặc sinh hai chủ.
- [ ] Đổi chủ có bằng chứng người nhận, vai trò, gói/phiên bản và thời điểm; lỗi ghi không để chủ mới tách khỏi bằng chứng.
- [ ] Báo cáo v2 giữ lịch sử v1, có công việc mới theo đúng phiên bản và không kế thừa xác nhận v1.
- [ ] Sự kiện lặp và sự kiện đến sai thứ tự không sinh việc/phí trùng hoặc đưa bản cũ thành hiện hành.
- [ ] Quyền và tuyến nhận được kiểm tra tại thời điểm sử dụng; thu hồi quyền dừng gửi không hợp lệ nhưng giữ nghĩa vụ có chủ.
- [ ] Sổ từng bên phân biệt trách nhiệm phí, tiền thực thu, tiền thực hoàn, phải thu và phải hoàn; duyệt hoàn chưa làm giảm tiền thực giữ.
- [ ] Nhật ký và nguồn gốc phiên bản đủ mã tương quan, vai trò, thời điểm, kết quả; không chứa nội dung chuyên môn hoặc dữ liệu thật không cần thiết.
- [ ] Ca nghiệm thu dùng dữ liệu giả lập, có nhánh lỗi giao nhận/lưu dữ liệu, đầu ra đối soát và đầu vào có thẩm quyền; không tự quyết chẩn đoán/điều trị.

## 14. Liên hệ mô hình chuẩn và giới hạn áp dụng

Bài dùng HL7 FHIR R4 v4.0.1 để tham khảo cách phân tách tài nguyên dữ liệu, không tuyên bố mô hình nội bộ ở trên là một cấu hình FHIR hoàn chỉnh. Chính sách đóng lượt, bàn giao hai bước, quyền nhận, mốc rà và điều kiện hoàn thành trong bài là thiết kế nghiệp vụ giả lập cần tổ chức xác nhận. Không có điều khoản pháp luật địa phương hoặc nghĩa vụ chuyên môn nào được suy ra từ việc một tài nguyên tồn tại.

## 15. Tóm tắt vận dụng

Kết thúc hành chính là sự kiện có phạm vi rõ, không phải cách xóa các việc chưa xong. Thiết kế tốt giữ được danh sách nghĩa vụ, một đầu mối chịu trách nhiệm hiện hành, xác nhận giao nhận đúng gói, kiểm soát quyền tại thời điểm sử dụng, lịch sử từng phiên bản và sổ phí theo từng bên. Khi kết quả về sau hoặc có bản sửa đổi, công việc tiếp tục qua đúng quan hệ nguồn mà không cần sửa quá khứ của lượt.

Câu hỏi kiểm tra cuối cùng cho BA là: **Sau khi đóng hành chính, một người có quyền có thể chứng minh còn việc gì, ai đã nhận trách nhiệm, việc đó thuộc phiên bản nào, đang chờ điều kiện gì và từng bên còn phải thu/hoàn bao nhiêu không?** Nếu chưa trả lời được, trạng thái “đã đóng” mới chỉ là nhãn trên màn hình, chưa phải một quy trình quản lý nghĩa vụ trả sau có thể kiểm tra.

## Tài liệu tham khảo

- [HL7 FHIR R4: Encounter](https://hl7.org/fhir/R4/encounter.html) mô tả tương tác và vòng đời lượt trong nhiều bối cảnh; cách tổ chức quy định ranh giới lượt có thể khác nhau. Vì vậy phải xác định ý nghĩa “đóng hành chính” trước khi ánh xạ sang trạng thái trao đổi dữ liệu, không tự đưa mã nội bộ `CLOSED_ADMIN` vào bộ mã chuẩn.
- [HL7 FHIR R4: Task](https://hl7.org/fhir/R4/task.html) cung cấp mô hình theo dõi một hoạt động và tiến trình công việc. Từ đó có thể tham khảo cách biểu diễn việc trả sau; quy tắc ai nhận, bằng chứng nào đủ và cách không để vô chủ vẫn cần đặc tả rõ cho triển khai.
- [HL7 FHIR R4: DiagnosticReport](https://hl7.org/fhir/R4/diagnosticreport.html) tách báo cáo khỏi thông tin yêu cầu và các thành phần kết quả liên quan. Bài chỉ quản lý định danh, trạng thái phát hành và quan hệ phiên bản của báo cáo, không hướng dẫn tạo hoặc diễn giải nội dung chuyên môn.
- [HL7 FHIR R4: Communication](https://hl7.org/fhir/R4/communication.html) giúp tham khảo bản ghi trao đổi thông tin. Một sự kiện trao đổi không tự thay cho bằng chứng nhận trách nhiệm công việc hoặc hoàn tất các bước nghiệp vụ.
- [HL7 FHIR R4: Provenance](https://hl7.org/fhir/R4/provenance.html) mô tả nguồn gốc và hoạt động ảnh hưởng đến phiên bản tài nguyên. Bài vận dụng ý tưởng giữ quan hệ nguồn và phiên bản khi có sửa đổi, không xóa bằng chứng của bản trước.
- [HL7 FHIR R4: AuditEvent](https://hl7.org/fhir/R4/auditevent.html) phục vụ ghi nhận sự kiện cho kiểm tra an ninh và sử dụng dữ liệu. Nhật ký truy cập/thao tác không đồng nghĩa mọi nghĩa vụ kết quả đã hoàn thành; cũng không thay thế bằng chứng nguồn gốc phiên bản.
- [HL7 FHIR R4: Account](https://hl7.org/fhir/R4/account.html) mô tả tài khoản liên hệ các khoản phí, thanh toán và điều chỉnh; phép phân bổ/số dư chi tiết cần được quản lý trong hệ thống tài chính. Không coi một tài nguyên Account tự chứa đầy đủ sổ thu, hoàn và công nợ của tình huống.

Các trang chính thức trên đã được mở đối chiếu khi soạn bài. Việc chọn cố định R4 nhằm giữ nhất quán tài liệu học, không khẳng định R4 là phiên bản mới nhất hoặc phù hợp mọi dự án.
