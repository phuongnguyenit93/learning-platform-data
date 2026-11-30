# Retention của audit log

## 1. Audit log cần giữ bao lâu?

Một nhân viên xem hồ sơ khách hàng lúc 09:00. Hệ thống ghi lại ai đã xem, xem hồ sơ nào, hành động gì, kết quả ra sao và thời điểm xảy ra. Bản ghi đó giúp điều tra truy cập trái phép hoặc xác minh việc thực hiện quy trình. Nhưng nếu lưu mã người dùng, địa chỉ IP và lịch sử truy cập **vĩnh viễn**, chính hệ thống kiểm toán lại trở thành kho dữ liệu cá nhân có nguy cơ bị lạm dụng hoặc rò rỉ.

**Retention của audit log** là chính sách và cơ chế xác định **những bản ghi kiểm toán nào cần lưu, lưu vì mục đích gì, trong bao lâu, ở đâu, ai được truy cập và khi nào phải xóa hoặc xử lý kết thúc vòng đời**. Thời hạn lưu giữ phải đủ để đáp ứng yêu cầu kiểm toán, điều tra, an ninh và nghĩa vụ áp dụng, đồng thời tránh giữ dữ liệu lâu hơn mức cần thiết.

Trong module **SECURITY_DATA_PROTECTION_PRIVACY**, chủ đề này gắn trực tiếp với việc bảo vệ quyền riêng tư trong toàn bộ vòng đời dữ liệu cá nhân: giới hạn mục đích, giảm thu thập, thông báo minh bạch, quyền của chủ thể dữ liệu, Privacy by Design, chia sẻ có kiểm soát, xóa dữ liệu và đánh giá tác động quyền riêng tư. Retention là quyết định cần được đưa vào thiết kế hệ thống từ đầu, không phải tác vụ dọn dẹp khi ổ đĩa sắp đầy.

### Sau bài này, bạn có thể

- Phân biệt audit log với application log và security telemetry; hiểu vì sao audit log có thể chứa dữ liệu cá nhân.
- Xây dựng chính sách lưu giữ có cơ sở theo **mục đích, loại sự kiện, nghĩa vụ, mức rủi ro và nơi lưu trữ**.
- Thiết kế vòng đời thu thập → lưu nóng → lưu trữ hạn chế → xóa, bao gồm bản sao, bản xuất và dữ liệu dự phòng.
- Xử lý ngoại lệ như điều tra sự cố hoặc yêu cầu bảo toàn chứng cứ mà không biến ngoại lệ thành lưu giữ vô thời hạn.
- Đo lường, giám sát và chứng minh chính sách retention được thực thi.

## 2. Audit log là gì, và dữ liệu nào bên trong nhạy cảm?

Audit log ghi lại những sự kiện cần tạo **dấu vết giải trình**: đăng nhập, thay đổi quyền, truy cập dữ liệu, xuất dữ liệu, xóa hồ sơ, sửa cấu hình bảo mật, phê duyệt hoặc từ chối một hành động. Nó trả lời những câu hỏi như **ai, làm gì, với đối tượng nào, khi nào, kết quả gì, bằng thẩm quyền nào**.

Audit log khác với một số dạng nhật ký khác:

| Dạng dữ liệu | Mục đích điển hình | Ví dụ | Ý nghĩa đối với retention |
| --- | --- | --- | --- |
| **Audit log** | Truy vết và giải trình hành động quan trọng | Nhân viên A xem hồ sơ B; quản trị viên sửa quyền | Cần tính toàn vẹn, quyền truy cập chặt, thời hạn theo nghĩa vụ và nhu cầu điều tra |
| **Application/debug log** | Tìm lỗi và giám sát hoạt động phần mềm | Lỗi kết nối, mã phản hồi, thời gian thực thi | Thường có thể giữ ngắn hơn; cần ngăn vô tình ghi dữ liệu nhạy cảm trong request/response |
| **Security telemetry** | Phát hiện và ứng phó đe dọa | Lần đăng nhập thất bại, địa chỉ mạng, thiết bị | Thời hạn liên quan thời gian phát hiện/điều tra; địa chỉ IP và định danh thiết bị có thể là dữ liệu cá nhân |
| **Business transaction record** | Ghi nhận sự kiện nghiệp vụ chính thức | Giao dịch, biên nhận, phê duyệt | Có thể chịu yêu cầu lưu riêng; không đồng nhất chính sách của hồ sơ nghiệp vụ với nhật ký kỹ thuật |

Một bản audit log vẫn có thể là **dữ liệu cá nhân** ngay cả khi không ghi họ tên. Mã tài khoản, mã khách hàng, địa chỉ IP, định danh phiên, dấu vết hành vi và dữ liệu kết hợp từ hệ thống khác có thể xác định hoặc liên kết tới một người. Hash một mã người dùng bằng thuật toán thông thường không tự động biến bản ghi thành vô danh; định danh giả (pseudonym) vẫn có thể liên kết lại và cần bảo vệ.

Để giảm rủi ro, audit log thường **không cần** ghi: mật khẩu, access token, OTP, số tài khoản đầy đủ, nội dung hồ sơ, request body nguyên vẹn, dữ liệu sức khỏe, bản sao hình ảnh giấy tờ, dữ liệu biểu mẫu tự do hoặc nội dung trả về cho người dùng. Việc ghi *đã xem hồ sơ có mã X* thường đáp ứng mục đích truy vết tốt hơn ghi *toàn bộ nội dung hồ sơ X*.

## 3. Hai yêu cầu phải cân bằng

**Giữ đủ để có thể giải trình.** Nếu log bị xóa trước khi phát hiện gian lận hoặc truy cập sai, tổ chức có thể mất khả năng tái dựng sự kiện, chứng minh hành động quản trị hoặc đáp ứng yêu cầu kiểm toán. Đặc biệt, sự kiện thay đổi quyền, truy cập dữ liệu nhạy cảm và xuất dữ liệu cần được đánh giá theo rủi ro.

**Không giữ lâu hơn cần thiết.** Mỗi tháng lưu thêm làm tăng phạm vi dữ liệu có thể bị lộ, số nhân sự hoặc nhà cung cấp có khả năng tiếp cận, chi phí lưu trữ và khó khăn khi thực hiện yêu cầu liên quan tới dữ liệu cá nhân. Retention không được xác định đơn giản bằng “càng dài càng an toàn”.

Thời hạn đúng không có một con số chung cho mọi hệ thống. Nó phụ thuộc vào loại log, quy định áp dụng theo quốc gia/ngành, cam kết hợp đồng, yêu cầu kiểm toán, khoảng thời gian có thể phát hiện sự cố, mức rủi ro và thiết kế xử lý dữ liệu. **Các con số trong ví dụ sau chỉ dùng để minh họa cách lập chính sách, không phải thời hạn bắt buộc theo pháp luật hoặc tiêu chuẩn.**

Một quyết định có thể diễn đạt như sau:

> Giữ nhật ký truy cập hồ sơ nhạy cảm trong thời hạn đã được phê duyệt để phát hiện và điều tra truy cập sai. Chỉ lưu những trường phục vụ mục đích đó, giới hạn người xem và tự động xóa sau hạn, trừ ngoại lệ có cơ sở được ghi nhận và rà soát.

## 4. Lập bảng retention theo loại sự kiện

Không nên chọn một TTL cho mọi log ngay khi chưa kiểm kê. Trước hết, phân nhóm sự kiện, mục đích và nơi lưu.

| Nhóm sự kiện | Mục đích giữ | Ví dụ chính sách *giả định* | Kiểm soát đi kèm |
| --- | --- | --- | --- |
| Đăng nhập và thay đổi xác thực | Phát hiện truy cập bất thường, điều tra sự cố | 90 ngày tra cứu thường xuyên + 275 ngày kho truy cập hạn chế = tổng 365 ngày | Ẩn/giảm định danh mạng khi có thể, giới hạn tìm kiếm theo nhân sự |
| Truy cập hoặc xuất dữ liệu cá nhân nhạy cảm | Giải trình ai đã truy cập hay xuất dữ liệu | 90 ngày tra cứu thường xuyên + 275 ngày kho hạn chế = tổng 365 ngày | Ghi mã hành động, mã đối tượng và kết quả; không ghi dữ liệu gốc |
| Thay đổi quyền và cấu hình bảo mật | Truy vết trách nhiệm và điều tra thay đổi trái phép | 365 ngày, xét yêu cầu dài hơn nếu thực sự có căn cứ | Tính toàn vẹn, kiểm soát quyền xóa và tách quyền người quản trị |
| Thao tác ứng dụng thông thường ít rủi ro | Chẩn đoán vận hành | 30 ngày | Trường dữ liệu tối thiểu, tự xóa thường xuyên |
| Debug log chứa dữ liệu dễ nhận diện | Khắc phục lỗi ngắn hạn | 7 ngày hoặc ít hơn nếu đủ mục đích | Lọc dữ liệu ngay khi thu thập; không dùng log làm nơi lưu bản sao dữ liệu |
| Sự kiện thực hiện yêu cầu xóa dữ liệu | Chứng minh quy trình xử lý yêu cầu | Theo kỳ lưu hồ sơ chứng minh tuân thủ đã phê duyệt | Ghi trạng thái, thời điểm, mã tham chiếu; không lưu lại dữ liệu vừa xóa |

Ví dụ trên thể hiện ba quyết định **khác nhau**: thời hạn tổng, vị trí/mức truy cập theo giai đoạn và kiểu dữ liệu được phép ghi. Không suy ra một thời hạn là đúng cho tổ chức chỉ vì được dùng trong ví dụ.

Một **retention register** nên ghi tối thiểu:

1. Tên nhóm sự kiện, mục đích ghi log và đơn vị chịu trách nhiệm.
2. Danh sách trường dữ liệu và đánh giá chúng có thể nhận diện cá nhân đến mức nào.
3. Cơ sở pháp lý/nghĩa vụ áp dụng hoặc lý do nghiệp vụ đã được phê duyệt; nguồn tài liệu và ngày rà soát.
4. Mốc bắt đầu tính hạn, thời hạn từng giai đoạn, hạn cuối xóa và quy tắc ngoại lệ.
5. Nơi lưu chính, kho tìm kiếm, bộ nhớ đệm, bản xuất, hệ thống quan sát, nhà cung cấp và bản sao dự phòng.
6. Phân quyền truy cập, phương pháp bảo vệ tính toàn vẹn, phương pháp xóa và cách thu thập bằng chứng thực thi.

Người phụ trách bảo mật, bảo vệ dữ liệu, pháp chế và nghiệp vụ nên cùng xem xét chính sách khi nội dung liên quan tới nghĩa vụ pháp lý hoặc dữ liệu nhạy cảm. Không tự diễn giải rằng mọi yêu cầu lưu của ngành đều áp dụng cho mọi loại log.

## 5. Vòng đời: từ ghi sự kiện đến xóa

~~~mermaid
flowchart TD
    A[Ứng dụng phát sinh sự kiện] --> B[Chuẩn hóa và loại bỏ trường nhạy cảm]
    B --> C[Áp chính sách theo nhóm sự kiện]
    C --> D[Kho tra cứu thường xuyên / hot]
    D --> E{Đến hạn chuyển giai đoạn?}
    E -->|Chưa| D
    E -->|Rồi| F[Kho hạn chế / archive]
    F --> G{Đến hạn xóa?}
    G -->|Chưa| F
    G -->|Rồi| H{Có ngoại lệ bảo toàn hợp lệ?}
    H -->|Có| I[Giới hạn, cô lập và rà soát ngoại lệ]
    I --> J{Ngoại lệ đã kết thúc?}
    J -->|Chưa| I
    J -->|Rồi| K[Xóa an toàn]
    H -->|Không| K
    K --> L[Ghi chứng cứ hoàn tất không chứa log gốc]
~~~

### 5.1. Thu thập có mục đích và giảm dữ liệu từ đầu

Sự kiện nên có schema xác định trước. Ví dụ:

~~~json
{
  "eventId": "evt-84d2",
  "occurredAt": "2026-06-15T03:10:00Z",
  "ingestedAt": "2026-06-15T03:10:01Z",
  "eventType": "customer.record.view",
  "actorRef": "staff-182",
  "subjectRef": "customer-42",
  "outcome": "allowed",
  "purposeCode": "SUPPORT_CASE",
  "correlationId": "req-f31a",
  "retentionClass": "SENSITIVE_ACCESS"
}
~~~

Trong thực tế, các mã tham chiếu vẫn phải được kiểm soát như dữ liệu có thể liên kết tới cá nhân. Không ghi tên, số điện thoại, email và nội dung hồ sơ nếu mục đích kiểm toán không cần chúng. Không chấp nhận trường “details” chứa chuỗi tự do khi không có bộ lọc và quy tắc phân loại dữ liệu.

**Phân loại retention tại lúc ghi** giúp hệ thống thực thi chính sách nhất quán. Hạn xóa có thể là một metadata được tính bởi dịch vụ tin cậy, nhưng phải được kiểm tra lại khi chính sách thay đổi hoặc phát hiện sai phân loại. Người gọi API không được tự chọn nhãn retention dài hơn để né xóa.

### 5.2. Lưu nóng và lưu hạn chế

Kho **hot** phục vụ tra cứu thường xuyên hoặc cảnh báo gần thời gian thực. Kho **archive** phục vụ truy xuất ít hơn, chậm hơn và thường có quyền hạn chế hơn. Chuyển từ hot sang archive **không làm mới** thời hạn giữ: nếu retention tổng là 365 ngày tính từ thời điểm sự kiện hợp lệ, thời hạn đó vẫn là giới hạn của bản ghi qua cả hai kho.

Biện pháp cần áp dụng ở các giai đoạn:

- Mã hóa dữ liệu lúc truyền và lúc lưu; quản lý khóa và quyền giải mã phù hợp.
- Phân quyền theo vai trò và mục đích, nguyên tắc quyền tối thiểu, tách nhiệm vụ người vận hành và người phê duyệt ngoại lệ.
- Bảo vệ tính toàn vẹn: hạn chế quyền sửa/xóa, theo dõi truy cập, ký hoặc tạo dấu kiểm chứng khi cần; không nhầm **bất biến trong thời gian phải giữ** với **giữ mãi mãi**.
- Không mặc định chuyển tất cả log sang bên thứ ba; kiểm soát hợp đồng, vị trí xử lý, quyền truy cập, khả năng xóa và các nghĩa vụ liên quan trước khi chia sẻ.

### 5.3. Xóa và bằng chứng xóa

Đến thời hạn, bản ghi phải được loại khỏi kho tra cứu, archive, chỉ mục, bộ nhớ đệm, bản xuất do hệ thống quản lý và các bản sao thuộc phạm vi kiểm soát theo thiết kế. Xóa ở UI hoặc ẩn khỏi truy vấn chưa phải là xóa dữ liệu.

Với hệ thống lưu theo khối hoặc cơ chế sao lưu không hỗ trợ xóa từng bản ghi, chính sách cần xác định **thời hạn tồn tại tối đa của bản sao**, quyền truy cập hạn chế, cách loại trừ khỏi khôi phục, cơ chế xóa khi vòng đời bản sao kết thúc và cách kiểm tra sau khi khôi phục. Không khẳng định “đã xóa tất cả” khi bản sao còn có thể được khôi phục mà chưa có biện pháp xử lý.

Cần phân biệt:

| Trạng thái | Điều gì đã xảy ra? | Có thể gọi là đã xóa hoàn tất? |
| --- | --- | --- |
| Ẩn trong giao diện | Không trả về trong màn hình truy vấn thường | Chưa |
| Hết hạn ở index tìm kiếm | Công cụ tìm kiếm không còn hiển thị | Chưa, nếu kho gốc hoặc bản sao còn |
| Xóa bản ghi ở kho chính | Dữ liệu không còn tại kho chính | Cần kiểm tra các bản sao/đường khôi phục trong phạm vi |
| Xóa toàn bộ theo vòng đời đã định | Các kho, chỉ mục và bản sao đã được xử lý đúng chính sách và được xác minh | Có thể ghi nhận hoàn tất trong phạm vi đã mô tả |

**Chứng cứ xóa** nên là thông tin điều hành ở mức tổng hợp: tên nhóm log, khoảng thời gian, số lượng bản ghi/khối được xử lý, thời điểm chạy, kết quả và mã phiên xử lý. Chứng cứ đó không được sao chép lại nội dung audit log đã xóa. Chính bản ghi chứng cứ cũng cần có thời hạn lưu theo mục đích.

## 6. Đặt mốc tính thời hạn sao cho nhất quán

Cần phân biệt ba thời điểm:

- **occurredAt:** lúc hành động được ghi nhận là xảy ra;
- **ingestedAt:** lúc hệ thống ghi nhận log vào kho;
- **retention deadline:** thời điểm bản ghi phải được xử lý hết hạn theo chính sách.

Với log sự kiện, một cách phổ biến là tính từ occurredAt sau khi đã xác minh nguồn thời gian. Nhưng có hệ thống nhận log muộn, lệch đồng hồ hoặc có bản ghi bổ sung để điều tra. Cách chọn mốc phải được **định nghĩa trong chính sách**, không tự động lấy thời điểm mới nhất để gia hạn vô hạn.

Ví dụ: một sự kiện xảy ra ngày 01/01, được chuyển từ một thiết bị ngoại tuyến lên máy chủ vào 10/01. Nếu chính sách quy định giữ 90 ngày từ lúc sự kiện xảy ra, ngày 10/01 không tự tạo thêm 90 ngày. Hệ thống nên phát hiện bản ghi đến muộn, xác thực timestamp, áp dụng hạn theo mốc được phê duyệt và xử lý trường hợp nó đã hết hạn.

Một số nghĩa vụ có thể yêu cầu tính từ **thời điểm đóng vụ việc, kết thúc hợp đồng hoặc sự kiện pháp lý khác**, không phải occurredAt. Hãy mô tả cụ thể điều kiện kích hoạt, phạm vi dữ liệu, hạn cuối và người phê duyệt. Tránh dùng mốc mơ hồ như “giữ đến khi không cần” mà không có quy trình rà soát.

## 7. Ngoại lệ: điều tra, tranh chấp và bảo toàn chứng cứ

Nếu một cuộc điều tra hợp lệ đang diễn ra trước thời điểm xóa, tổ chức có thể cần **tạm giữ một tập log cụ thể** theo căn cứ phù hợp. Cơ chế này thường được gọi là **legal hold** hoặc **investigation hold**, nhưng thẩm quyền và điều kiện áp dụng phải được xác định theo bối cảnh tổ chức và luật hiện hành.

Một hold có kiểm soát cần:

1. Mã vụ việc, mục đích cụ thể, căn cứ, người đề xuất và người phê duyệt được ủy quyền.
2. Phạm vi hẹp nhất có thể: loại sự kiện, khoảng thời gian, các chủ thể hoặc đối tượng liên quan.
3. Ngày bắt đầu, lịch rà soát định kỳ, người sở hữu và điều kiện chấm dứt; không tự động kéo dài vô hạn.
4. Kho giữ riêng hoặc quyền truy cập hạn chế, ghi lại mọi lần tra cứu hoặc xuất dữ liệu phục vụ điều tra.
5. Quy trình **giải phóng hold** và xóa ngay khi bản ghi đã quá hạn bình thường và không còn lý do hợp lệ để tiếp tục giữ.

Nếu lưu trữ được cấu hình bất biến hoặc thời hạn giữ tối thiểu ở hạ tầng, cần thiết kế sao cho bảo vệ tính toàn vẹn trong khoảng cần giữ mà vẫn cho phép kết thúc vòng đời đúng hạn. Không sử dụng cơ chế khóa lưu trữ vĩnh viễn chỉ để đơn giản hóa vận hành.

**Ví dụ:** 100.000 bản ghi truy cập trong tháng đã đến hạn xóa, nhưng có 12 bản ghi liên quan đến một sự cố đang được giữ có phê duyệt. Không nên giữ lại cả 100.000 bản ghi nếu có thể cô lập 12 bản ghi cần thiết một cách tin cậy. Trong kho xóa theo phân vùng, có thể chuyển 12 bản ghi sang kho giữ riêng có kiểm toán và đối soát đầy đủ **trước khi** xóa phân vùng gốc; tránh thao tác nửa chừng làm mất chứng cứ.

## 8. Triển khai chính sách bằng cơ chế có thể kiểm chứng

### 8.1. Mẫu cấu hình minh họa

~~~yaml
# CHI LA VI DU: khong phai thoi han bat buoc
policyVersion: "2026-01"
classes:
  SENSITIVE_ACCESS:
    timestampBasis: occurredAt
    hotDays: 90
    totalDays: 365
    archiveAccessRole: audit-investigator
  APP_OPERATION:
    timestampBasis: occurredAt
    hotDays: 30
    totalDays: 90
    archiveAccessRole: ops-investigator
  DEBUG:
    timestampBasis: ingestedAt
    hotDays: 7
    totalDays: 7
    archiveAccessRole: none
~~~

Trong triển khai thực tế, bản cấu hình cần được quản lý phiên bản, phê duyệt thay đổi, kiểm tra tính hợp lệ và ánh xạ rõ đến nhóm sự kiện. Mọi thay đổi thời hạn nên đánh giá tác động lên dữ liệu đã ghi, thời hạn pháp lý, bản sao, chỉ mục và ngoại lệ đang mở. Không được vô tình tạo khoảng trống mà hệ thống không biết nhóm log nào phải xóa.

### 8.2. Quy trình tự động xóa

Ví dụ giả mã độc lập với công nghệ lưu trữ:

~~~text
for each retentionClass in approvedPolicy:
    cutoff = calculateCutoff(policy, trustedClock)
    candidates = findExpiredRecords(retentionClass, cutoff)

    for each boundedBatch in candidates:
        verifyBatchScopeAndPolicyVersion(boundedBatch)
        held = findValidHolds(boundedBatch)
        verifyHeldRecordsArePreserved(held)
        deletable = boundedBatch excluding held

        deleteFromPrimaryAndManagedIndexes(deletable)
        recordAggregateDeletionReceipt(
            retentionClass,
            policyVersion,
            timeWindow,
            count,
            outcome
        )

    reconcileArchiveAndBackupLifecycle(retentionClass)
    alertIfFailuresOrOverdueRecordsRemain()
~~~

Trong production, luồng này cần xử lý tính nhất quán và lỗi giữa các bước. Ví dụ, nếu job xóa index nhưng chưa xóa kho gốc, bản ghi vẫn tồn tại và job cần được chạy lại an toàn. Nếu hold mới được phê duyệt ngay trong lúc job đang chuẩn bị xóa, phải có cơ chế đồng bộ để không xóa nhầm bản ghi đang được bảo toàn.

Các thuộc tính mong muốn của công việc xóa:

- **Idempotent:** chạy lại không xóa ngoài phạm vi hoặc tạo chứng cứ sai.
- **Có kiểm tra trước (dry run):** dự đoán số bản ghi, phạm vi và hold, đặc biệt khi đổi chính sách.
- **Giới hạn lô:** tránh khóa kho hoặc làm gián đoạn hệ thống giám sát.
- **Tách quyền:** người sửa chính sách không mặc nhiên có quyền tự ý xóa lịch sử kiểm toán.
- **Quan sát được:** theo dõi độ trễ, tỷ lệ lỗi, số bản ghi quá hạn, khoảng trống và trạng thái bản sao.
- **Khôi phục có kiểm soát:** nếu phải phục hồi dữ liệu từ backup, áp lại retention và hold hiện hành trước khi phục vụ truy vấn.

### 8.3. Các bẫy về kỹ thuật

| Bẫy | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ đặt TTL cho index tìm kiếm | Dữ liệu gốc vẫn nằm ở object storage hoặc data lake | Lập bản đồ mọi kho và lifecycle tương ứng |
| Chuyển archive bằng cách sao chép rồi quên xóa nguồn | Một sự kiện có nhiều bản, tổng diện tích rủi ro tăng | Đối soát chuyển giai đoạn, xóa nguồn và bản sao không cần thiết |
| Dùng ingestedAt cho mọi log đến muộn | Một số bản ghi được giữ dài hơn mục đích ban đầu | Xác định mốc theo chính sách và xử lý lateness |
| Xóa theo phân vùng chứa cả bản ghi đang hold | Có thể mất chứng cứ hoặc phải giữ quá nhiều | Phân tách hold tin cậy trước khi xóa phân vùng |
| Coi mã hash là ẩn danh hoàn toàn | Vẫn liên kết được hành vi theo người | Phân loại là dữ liệu có thể nhận diện; quản lý khóa/ánh xạ và quyền truy cập |
| Khôi phục backup mà không áp lại hạn | Dữ liệu đã hết hạn xuất hiện trở lại | Bộ lọc hậu khôi phục, kiểm tra chính sách và quy trình đối soát |
| Giữ mãi deletion receipts vì “log của log” | Tạo lớp dữ liệu cá nhân mới không có hạn | Chứng cứ tổng hợp, không chứa payload, cũng có retention riêng |

## 9. Quyền của chủ thể dữ liệu và thông báo minh bạch

Một người có thể yêu cầu biết dữ liệu cá nhân đang được xử lý thế nào hoặc yêu cầu xóa trong phạm vi quyền mà pháp luật áp dụng cho phép. **Không thể trả lời đơn giản rằng “audit log thì luôn được miễn xóa”**, cũng không thể tự động xóa mọi dấu vết ngay khi nhận yêu cầu nếu có nghĩa vụ giữ hoặc căn cứ hợp lệ khác.

Quy trình cần:

- Xác định dữ liệu nào trong audit log liên quan đến người yêu cầu, kể cả định danh giả có khả năng liên kết.
- Đối chiếu quyền cụ thể và nghĩa vụ giữ dữ liệu ở phạm vi pháp lý áp dụng; lưu lý do ra quyết định.
- Nếu phải tiếp tục giữ, hạn chế truy cập và sử dụng đúng mục đích được phép; không dùng log cho phân tích hành vi hoặc tiếp thị nếu không có mục đích/cơ sở phù hợp.
- Nếu phải xóa, thực thi qua kho chính, hệ thống tìm kiếm, bản xuất và lịch sao lưu theo chính sách; cung cấp phản hồi chính xác về phạm vi và các ngoại lệ.
- Khi phản hồi yêu cầu truy cập, xem xét quyền và quyền riêng tư của **người khác** có mặt trong cùng bản ghi.

Thông báo quyền riêng tư và tài liệu nội bộ cần trình bày rõ ở mức phù hợp: nhóm sự kiện được ghi, mục đích, người có thể truy cập, nơi chia sẻ, nguyên tắc thời hạn và quyền của chủ thể dữ liệu. Việc logging vốn được thực hiện để bảo vệ hệ thống không làm mất đi yêu cầu minh bạch và giới hạn mục đích.

## 10. Giám sát chính cơ chế retention

Một chính sách ghi trên tài liệu nhưng không được thực thi có thể tạo cảm giác an toàn sai. Hệ thống cần giám sát **cả khả năng lưu đủ log cần thiết và khả năng xóa đúng hạn**.

| Tín hiệu | Ý nghĩa | Hành động khi bất thường |
| --- | --- | --- |
| Số lượng bản ghi quá hạn theo nhóm | Log còn tồn tại ngoài thời hạn mà không có ngoại lệ hợp lệ | Kiểm tra job xóa, queue và mapping chính sách |
| Tuổi của bản ghi cũ nhất chưa được xử lý | Phát hiện backlog hoặc kho bị bỏ sót | Phân tích độ trễ từng kho, lên kế hoạch xử lý |
| Lần chạy xóa gần nhất / tỷ lệ thất bại | Khả năng vận hành của cơ chế xóa | Cảnh báo và chạy lại có kiểm soát |
| Số lượng hold và ngày rà soát quá hạn | Ngoại lệ có nguy cơ kéo dài vô hạn | Yêu cầu chủ sở hữu rà soát hoặc giải phóng hold |
| Mức tăng dung lượng ở archive và backup | Dấu hiệu sao chép/trữ lâu ngoài dự kiến | Đối soát nguồn và phạm vi lifecycle |
| Số lần truy cập/xuất audit log | Rủi ro người nội bộ lạm dụng | Rà soát quyền, phát hiện truy cập bất thường |
| Sự kiện không có retentionClass hợp lệ | Log có thể rơi khỏi quy trình xóa | Cách ly/đánh dấu để phân loại nhanh; không mặc định giữ vĩnh viễn |

Ví dụ chỉ số:

~~~text
expired_unheld_records_count{class="SENSITIVE_ACCESS"} = 0
retention_delete_job_success{class="SENSITIVE_ACCESS"} = 1
holds_past_review_due_count = 0
unknown_retention_class_records_count = 0
~~~

Các số 0 hoặc 1 chỉ minh họa trạng thái mong muốn ở thời điểm kiểm tra; ngưỡng và SLO cần xác định phù hợp với tần suất job, đặc tính hệ thống và ngoại lệ đã phê duyệt. Khi tổng hợp chỉ số, hạn chế gắn mã cá nhân hoặc mã hồ sơ vào nhãn metric vì chúng có thể sinh ra dữ liệu mới, được lưu ở một hệ thống giám sát khác với retention khác.

Định kỳ có thể lấy mẫu kiểm chứng rằng một bản ghi thử nghiệm đã hết hạn không còn truy cập được ở **mọi kho thuộc phạm vi**, và bằng chứng cho thấy đã xử lý cả bản sao. Các bằng chứng kiểm tra cũng phải tuân thủ giới hạn dữ liệu và thời gian lưu.

## 11. Tình huống thực hành: audit log của nền tảng hỗ trợ khách hàng

**Bối cảnh:** nền tảng ghi mọi lần nhân viên xem hồ sơ, sửa số liên lạc, xuất danh sách và thay đổi quyền. Dữ liệu được đẩy sang một hệ thống phân tích, lưu trong kho tra cứu và nhân bản để dự phòng.

**Vấn đề:** đội vận hành cấu hình chỉ mục xóa sau 90 ngày, nhưng object storage giữ file log gốc không thời hạn; công cụ phân tích vẫn giữ bản sao chứa email và IP. Khách hàng yêu cầu xóa hồ sơ thì hệ thống xóa bảng dữ liệu chính, còn các nhật ký này vẫn có thể tra cứu.

**Cách xử lý có cơ sở:**

1. Lập sơ đồ luồng dữ liệu và kiểm kê tất cả nơi nhận log, trường dữ liệu và người truy cập; phân biệt log truy cập nhạy cảm với debug log.
2. Bỏ email và payload hồ sơ ra khỏi log phát sinh; giữ mã tham chiếu, loại sự kiện, thời gian, kết quả và mục đích nếu đủ cho kiểm toán.
3. Phê duyệt retention register theo loại sự kiện và nghĩa vụ. Ví dụ lớp truy cập nhạy cảm tổng 365 ngày, lớp debug 7 ngày **chỉ khi các mốc này đã được đánh giá là phù hợp**.
4. Cấu hình tự động chuyển/xóa cho cả index, kho gốc, công cụ phân tích và bản sao. Đối chiếu bằng số lượng theo giai đoạn và xử lý lịch khôi phục backup.
5. Tạo luồng hold có phê duyệt, phạm vi hẹp và ngày rà soát; giới hạn truy cập kho log đang giữ.
6. Làm rõ cách xử lý yêu cầu quyền riêng tư: có trường hợp được xóa theo chính sách, có trường hợp phải giữ với căn cứ hợp lệ và hạn chế sử dụng. Ghi lại quyết định và thông tin phản hồi phù hợp.

**Câu hỏi suy ngẫm:**

- Nếu kho chính xóa sau 90 ngày còn bản sao lưu 18 tháng, tổ chức có thể nói retention là 90 ngày không? Vì sao?
- Nếu dữ liệu trong log chỉ còn mã tài khoản, có còn được xem là dữ liệu có thể nhận diện không?
- Nếu có 15 sự kiện cần bảo toàn cho điều tra, giải pháp nào tránh giữ thêm hàng triệu sự kiện không liên quan?
- Nếu backup được phục hồi, bước nào giúp bảo đảm bản ghi đã quá hạn không quay lại hệ thống khai thác?

## 12. Checklist trước khi áp dụng chính sách

| Kiểm tra | Điều kiện đạt |
| --- | --- |
| Mục đích và cơ sở | Mỗi nhóm audit log có mục đích, người sở hữu, căn cứ và ngày phê duyệt |
| Tối thiểu hóa | Schema không lưu payload, secret và dữ liệu cá nhân không cần thiết |
| Phân loại | Mọi sự kiện có retentionClass hợp lệ và nguồn tính mốc thời gian rõ ràng |
| Thời hạn | Kho hot, archive, index, cache, bản xuất và backup có quy tắc lưu/xóa được ghi nhận |
| Quyền truy cập | Người tìm kiếm, xuất, sửa chính sách, phê duyệt hold và vận hành xóa được phân quyền phù hợp |
| Tính toàn vẹn | Dấu vết quan trọng được bảo vệ khỏi sửa/xóa trái phép trong thời gian cần giữ |
| Ngoại lệ | Hold có căn cứ, phạm vi hẹp, chủ sở hữu, mốc rà soát và điều kiện kết thúc |
| Xóa | Có quy trình tự động, chạy lại an toàn, đối soát, bằng chứng tổng hợp không chứa dữ liệu gốc |
| Khôi phục | Có cách áp lại chính sách retention sau restore, tránh làm sống lại log đã hết hạn |
| Giám sát | Có cảnh báo job lỗi, log quá hạn, nhóm chưa phân loại và hold quá hạn rà soát |
| Quyền riêng tư | Có hướng xử lý yêu cầu của chủ thể dữ liệu và thông báo minh bạch phù hợp |
| Rà soát | Chính sách được kiểm tra khi thay đổi hệ thống, mục đích, nhà cung cấp hoặc nghĩa vụ áp dụng |

## 13. Ghi nhớ

- **Audit log giúp giải trình nhưng cũng là nguồn dữ liệu nhạy cảm.** Mã định danh và dấu vết hành vi vẫn có thể là dữ liệu cá nhân.
- **Retention là chính sách theo mục đích và nghĩa vụ, không phải một con số chung.** Cần xác định mốc tính, tổng thời gian giữ, giai đoạn truy cập và hạn xóa.
- **Đừng chỉ xóa khỏi giao diện hoặc index.** Phải kiểm soát kho gốc, archive, bản xuất, hệ thống giám sát, sao lưu và khả năng khôi phục.
- **Hold phải có giới hạn và người chịu trách nhiệm.** Đảm bảo bảo toàn chứng cứ cần thiết nhưng không giữ cả kho dữ liệu vô thời hạn.
- **Privacy by Design áp dụng suốt vòng đời:** ghi vừa đủ, bảo vệ tính toàn vẹn, cấp quyền tối thiểu, thông báo minh bạch, hỗ trợ quyền chủ thể dữ liệu và kiểm tra được việc xóa đúng hạn.
