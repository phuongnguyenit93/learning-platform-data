# Phân loại mức độ sự cố

> **Chương:** Sự cố và vi phạm dữ liệu  
> **Bối cảnh:** Bảo vệ quyền riêng tư trong toàn bộ vòng đời dữ liệu cá nhân: xác định mục đích, giảm thu thập, thông báo minh bạch, quyền của chủ thể dữ liệu, Privacy by Design, quản lý chia sẻ, lưu giữ, xóa dữ liệu và đánh giá tác động quyền riêng tư.

## 1. Vì sao phải phân loại mức độ sự cố?

Không phải mọi cảnh báo bảo mật đều gây hậu quả như nhau. Một truy vấn thất bại có thể là lỗi kỹ thuật đơn giản; một email gửi nhầm có thể tiết lộ địa chỉ của một người; còn việc công khai hồ sơ sức khỏe của nhiều người, trong đó có trẻ em, có thể tạo rủi ro nghiêm trọng cho quyền riêng tư và an toàn của họ.

**Phân loại mức độ sự cố (incident severity classification)** giúp tổ chức quyết định mức ưu tiên, người cần tham gia, phạm vi ứng phó, tài nguyên cần huy động và thời điểm phải đánh giá các nghĩa vụ pháp lý. Phân loại tốt phải phản ánh **tác động đến con người và dữ liệu**, không chỉ mức độ hỏng hóc của máy chủ hoặc số dòng log chứa lỗi.

Trong mô-đun **SECURITY_DATA_PROTECTION_PRIVACY**, trọng tâm là sự cố liên quan đến **dữ liệu cá nhân**: dữ liệu có thể bị mất tính bí mật, toàn vẹn hoặc khả dụng trong các hoạt động thu thập, sử dụng, chia sẻ, lưu giữ và xóa. Mức độ được xác định dựa trên tình huống thực tế và khả năng gây hại, kể cả khi thông tin ban đầu chưa đầy đủ.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt sự kiện bất thường, sự cố an toàn thông tin và vi phạm dữ liệu cá nhân.
2. Thu thập các dữ kiện tối thiểu để đánh giá mức độ mà không làm lộ thêm dữ liệu.
3. Sử dụng các tiêu chí: loại dữ liệu, mức nhạy cảm, số người bị ảnh hưởng, khả năng nhận diện, mức độ truy cập trái phép, hậu quả và khả năng khắc phục.
4. Áp dụng một ma trận mức độ minh họa, nhận diện trường hợp phải nâng cấp khẩn cấp.
5. Phân biệt **mức độ ưu tiên ứng phó** với **nghĩa vụ báo cáo/thông báo** theo pháp luật áp dụng.
6. Cập nhật phân loại theo bằng chứng mới, ghi nhận quyết định và phối hợp xử lý đúng vai trò.

## 2. Những khái niệm phải phân biệt

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Sự kiện (event)** | Điều xảy ra và được hệ thống hoặc con người ghi nhận; chưa chắc là sự cố. | Có nhiều lần đăng nhập thất bại hoặc một cảnh báo quyền truy cập. |
| **Sự cố an toàn thông tin** | Sự kiện hoặc chuỗi sự kiện ảnh hưởng hoặc đe dọa bí mật, toàn vẹn, khả dụng hay hoạt động an toàn của hệ thống. | Tài khoản quản trị bị chiếm quyền, ransomware, dịch vụ bị tấn công. |
| **Vi phạm dữ liệu cá nhân (personal data breach)** | Sự cố an toàn dẫn đến hoặc có nguy cơ liên quan đến việc hủy, mất, thay đổi, tiết lộ trái phép hoặc truy cập trái phép dữ liệu cá nhân, theo định nghĩa pháp luật áp dụng. | File thông tin khách hàng bị công khai; một người không được phép đọc hồ sơ bệnh án. |
| **Near miss** | Sự kiện suýt gây hậu quả nhưng kiểm soát đã chặn trước khi xảy ra vi phạm cần xác nhận. | Phát hiện quy tắc chia sẻ file quá rộng trước khi file nhạy cảm được tải lên. |
| **Mức độ nghiêm trọng (severity)** | Đánh giá mức tác động và sự cấp bách phục vụ điều hành ứng phó. | SEV-1 cần huy động ứng phó khẩn cấp; SEV-3 xử lý theo quy trình có theo dõi. |
| **Khả năng xảy ra / độ tin cậy bằng chứng** | Mức độ chắc chắn về giả thuyết vi phạm, khác với hậu quả nếu vi phạm là thật. | Chưa xác minh có ai tải dữ liệu, nhưng file nhạy cảm đang công khai trên mạng. |
| **Nghĩa vụ báo cáo/thông báo** | Quyết định pháp lý theo loại sự cố, ngưỡng tác động, phạm vi và thời hạn áp dụng. | Có thể cần thông báo cơ quan có thẩm quyền hoặc người bị ảnh hưởng theo quy định. |
| **Ưu tiên xử lý (priority)** | Thứ tự huy động nguồn lực, có thể tính thêm mức lây lan và thời gian cần chặn. | Một credential đang hoạt động cần thu hồi ngay dù chưa xác định số dữ liệu đã bị xem. |

**Lưu ý cốt lõi:** Một sự cố an ninh không nhất thiết là vi phạm dữ liệu cá nhân; ngược lại, một lỗi nghiệp vụ không có mã độc vẫn có thể gây vi phạm dữ liệu, chẳng hạn gửi hồ sơ đúng hệ thống nhưng sai người nhận. Phân loại sơ bộ phải phản ánh sự không chắc chắn và được cập nhật khi có chứng cứ.

### 2.1. Ba dạng tác động đến dữ liệu

- **Mất tính bí mật (confidentiality):** Người không có thẩm quyền có thể đọc, sao chép hoặc nhận dữ liệu. Ví dụ, bucket lưu giấy tờ định danh được mở công khai.
- **Mất tính toàn vẹn (integrity):** Dữ liệu bị sửa, ghép nhầm hoặc làm sai lệch. Ví dụ, kết quả xét nghiệm bị gắn nhầm vào hồ sơ bệnh nhân khác.
- **Mất tính khả dụng (availability):** Người có quyền không thể truy cập dữ liệu khi cần. Ví dụ, mã độc làm mất khả năng truy xuất hồ sơ điều trị trong một khoảng thời gian có ý nghĩa.

Một sự cố có thể ảnh hưởng đồng thời cả ba. **Sự cố quyền riêng tư không chỉ là rò rỉ dữ liệu ra ngoài**; mất hoặc sửa sai dữ liệu cá nhân cũng có thể gây tổn hại cho người liên quan.

### 2.2. Mức độ nghiêm trọng khác với trạng thái xử lý

`SEV-1` là mức độ tác động, còn `investigating`, `contained`, `recovering`, `closed` là các trạng thái xử lý. Khi hệ thống đã được cô lập, sự cố có thể không còn lan rộng nhưng vẫn giữ mức độ cao vì hậu quả đã xảy ra. Không hạ severity chỉ để phản ánh tiến độ khắc phục.

## 3. Những thông tin cần có ở bước phân loại ban đầu

Không nhất thiết phải biết mọi câu trả lời mới được phản ứng. Khi phát hiện dấu hiệu đáng lo ngại, nhóm trực cần **chặn nguy cơ đang tiếp diễn và báo đúng người** đồng thời với việc thu thập chứng cứ.

| Câu hỏi | Ví dụ thông tin cần ghi nhận | Vì sao ảnh hưởng mức độ? |
| --- | --- | --- |
| Điều gì đã xảy ra, khi nào? | Mã cảnh báo, lần đầu phát hiện, thời điểm nghi phát sinh | Xác định mức khẩn cấp, thời gian phơi lộ và mốc cho đánh giá nghĩa vụ. |
| Dữ liệu gì liên quan? | Hồ sơ khám bệnh, thông tin liên lạc, lịch sử vị trí, token | Mức nhạy cảm và hậu quả khi sử dụng sai khác nhau. |
| Dữ liệu thuộc về ai? | Khách hàng, nhân viên, trẻ em, người cần bảo vệ đặc biệt | Chủ thể dễ bị tổn thương có thể chịu hậu quả lớn hơn. |
| Có bao nhiêu người/bản ghi? | Số ước tính, khoảng tối thiểu–tối đa, độ tin cậy | Quy mô ảnh hưởng; con số chưa rõ phải được ghi là chưa rõ. |
| Có thể xác định cá nhân không? | Tên trực tiếp, mã định danh, khả năng ghép dữ liệu, khóa giải mã | Khả năng liên kết/tái định danh làm thay đổi mức độ rủi ro. |
| Ai đã hoặc có thể truy cập? | Người nhận nhầm, tài khoản nội bộ, bên ngoài, công khai Internet | Mức độ kiểm soát với người nhận và khả năng lan truyền dữ liệu. |
| Bằng chứng gì về việc sử dụng/sao chép? | Audit event, truy vấn, request, file download, thông báo từ đối tác | Xác định phạm vi ảnh hưởng nhưng thiếu log không chứng minh không có truy cập. |
| Dữ liệu được bảo vệ thế nào? | Mã hóa và quản lý khóa, token hóa, phân quyền, thời hạn tồn tại | Biện pháp có hiệu lực có thể giảm rủi ro khai thác; phải xác minh thực tế. |
| Hậu quả cho con người? | Lừa đảo, thiệt hại tài chính, bị theo dõi, kỳ thị, chậm chăm sóc | Yếu tố trọng tâm của phân loại sự cố privacy. |
| Sự cố còn diễn ra không? | Endpoint còn công khai, tài khoản còn hoạt động, dữ liệu tiếp tục gửi sai | Cần ưu tiên cô lập ngay. |
| Có dữ liệu ở bên thứ ba không? | Nhà cung cấp analytics, CRM, đối tác giao hàng | Có thể tăng phạm vi ảnh hưởng, độ khó kiểm soát và nghĩa vụ phối hợp. |
| Cần đánh giá pháp lý nào? | Quốc gia/chủ thể liên quan, hợp đồng, dữ liệu chuyên ngành | Nghĩa vụ thông báo có thể chạy theo mốc thời gian riêng. |

**Không thu thập lại toàn bộ dữ liệu bị lộ vào ticket sự cố để chứng minh mức độ.** Hãy dùng mã tham chiếu, loại dữ liệu, số bản ghi ước tính, ví dụ được làm sạch và vị trí lưu bằng chứng có kiểm soát. Bằng chứng gốc phải được bảo vệ theo quy trình điều tra.

## 4. Tiêu chí xác định mức độ nghiêm trọng

Không nên đánh giá dựa vào một chỉ báo duy nhất. Ít bản ghi không đồng nghĩa tác động thấp; nhiều bản ghi cũng không nhất thiết có hậu quả ngang nhau nếu nội dung, khả năng khai thác và người nhận khác nhau.

### 4.1. Tính chất và độ nhạy cảm của dữ liệu

Những dữ liệu thường cần đánh giá nghiêm ngặt gồm hồ sơ sức khỏe, thông tin tài chính, giấy tờ định danh, dữ liệu sinh trắc, mật khẩu/token, vị trí chính xác, thông tin riêng tư về đời sống cá nhân và dữ liệu có thể gây phân biệt đối xử. Dữ liệu của trẻ em hoặc người dễ bị tổn thương cũng có thể làm tăng mức tác động.

Ví dụ, lộ một danh sách mã lỗi kỹ thuật không chứa cá nhân khác với lộ danh sách học sinh kèm địa chỉ và hồ sơ hỗ trợ tâm lý. Cần kiểm tra cả **trường tự do, ảnh, file đính kèm và suy luận** vì những dữ liệu này có thể chứa thông tin nhạy cảm mà schema không nói rõ.

### 4.2. Quy mô, thời lượng và phạm vi lan truyền

Xem xét số người bị ảnh hưởng, số trường dữ liệu, lịch sử bao lâu, có bao nhiêu dịch vụ/bên nhận, dữ liệu đã được tải hoặc sao chép hay chưa và khả năng thu hồi bản sao.

Ví dụ, một lỗi API hiển thị địa chỉ một khách cho người dùng khác trong vài giây có thể có phạm vi hạn chế; một liên kết công khai tồn tại hàng tháng hoặc dữ liệu đã đồng bộ đến nhiều đối tác thường khó kiểm soát hơn. Nhưng **công khai thời gian ngắn vẫn có thể nghiêm trọng** khi dữ liệu cực kỳ nhạy cảm hoặc đã bị tải về.

### 4.3. Khả năng nhận diện và khai thác

Email, số điện thoại, ID ứng dụng và dấu thời gian có thể được liên kết với dữ liệu khác. Cần đánh giá liệu người nhận có thể nhận diện đối tượng, dùng dữ liệu để lừa đảo, theo dõi, chiếm tài khoản hoặc gây tổn hại hay không.

Một bản xuất đã được mã hóa mạnh, khóa được bảo vệ độc lập và chưa có bằng chứng khóa bị lộ có thể mang rủi ro thấp hơn bản plaintext tương đương. Tuy nhiên, việc đánh giá cần kiểm chứng thuật toán, thiết kế, khóa, log, backup và khả năng đọc dữ liệu của người nhận. **Nhãn “encrypted” không tự giảm mức độ.**

### 4.4. Chủ thể và hậu quả thực tế

Rủi ro có thể tăng đáng kể khi liên quan đến trẻ em, bệnh nhân, người bị bạo lực, người có nguy cơ bị theo dõi, người đang ở hoàn cảnh phụ thuộc hoặc khi dữ liệu tiết lộ tình trạng riêng tư đặc biệt. Hậu quả có thể là thiệt hại tài chính, an toàn thể chất, kỳ thị, xâm phạm danh dự, mất khả năng tiếp cận dịch vụ hoặc ảnh hưởng lâu dài.

### 4.5. Tình trạng sự cố và khả năng chặn

Một hành vi truy cập trái phép đang diễn ra cần được chặn ngay, kể cả khi chưa xác định số người bị ảnh hưởng. Tình trạng endpoint công khai, tài khoản bị chiếm quyền hoặc khóa API bị lộ có thể làm sự cố leo thang nhanh. Ngược lại, dữ liệu đã được thu hồi và có bằng chứng độc lập rằng người nhận không tiếp tục xử lý có thể giảm một số rủi ro, nhưng không tự xóa hậu quả đã xảy ra.

## 5. Ma trận mức độ sự cố minh họa

Nhiều tổ chức dùng bốn mức; bài học sử dụng **SEV-1 đến SEV-4** để minh họa. Đây là **khung vận hành tham khảo**, không phải phân loại pháp lý chuẩn hóa hay yêu cầu cố định cho mọi tổ chức.

| Mức | Đặc điểm điển hình | Hành động ban đầu | Người tham gia |
| --- | --- | --- | --- |
| **SEV-1 — Nghiêm trọng/khẩn cấp** | Có dấu hiệu hậu quả rất lớn cho quyền/lợi ích hoặc an toàn; dữ liệu đặc biệt nhạy cảm có nguy cơ bị khai thác nghiêm trọng; lộ quy mô lớn và còn lan rộng; tấn công đang tiếp diễn với khả năng ảnh hưởng đáng kể. | Kích hoạt quy trình ứng phó khẩn cấp; chặn lan rộng, bảo vệ bằng chứng, liên hệ đầu mối privacy/pháp lý và lãnh đạo có thẩm quyền ngay theo quy trình. | Chỉ huy sự cố, security/IR, kỹ thuật, privacy/DPO, pháp lý, truyền thông khi cần, chủ sở hữu hệ thống. |
| **SEV-2 — Cao** | Có truy cập/tiết lộ trái phép dữ liệu cá nhân đáng kể; dữ liệu nhạy cảm hoặc chủ thể dễ tổn thương; nguy cơ hậu quả cao nhưng đã tương đối khoanh vùng hoặc chưa thấy tác động cực kỳ nghiêm trọng. | Ưu tiên xử lý cao; lập nhóm điều tra, chặn nguồn, phân tích phạm vi và đánh giá nghĩa vụ thông báo kịp thời. | Security/IR, owner, privacy/pháp lý và bộ phận liên quan. |
| **SEV-3 — Trung bình** | Phạm vi hạn chế, dữ liệu ít nhạy cảm hơn, rủi ro gây hại có thể kiểm soát; vẫn có dấu hiệu vi phạm hoặc thiếu chắc chắn cần điều tra. | Khắc phục theo quy trình ưu tiên, theo dõi, thu thập chứng cứ, rà soát privacy và điều chỉnh mức nếu xuất hiện bằng chứng mới. | Chủ sở hữu hệ thống, security, privacy theo tiêu chí kích hoạt. |
| **SEV-4 — Thấp** | Dấu hiệu ít tác động, phạm vi rất hạn chế, đã kiểm chứng các biện pháp giảm rủi ro có hiệu lực và không có chỉ báo hậu quả đáng kể. | Ghi nhận, xác minh, sửa nguyên nhân, theo dõi và đóng sau khi đủ bằng chứng. | Nhóm vận hành/chủ sở hữu và đầu mối kiểm soát theo quy trình. |

**Cảnh báo:** “Không biết đã có ai đọc chưa” không phải bằng chứng để xếp SEV-4. Nếu chưa xác minh phạm vi và tác động, hãy ghi **phân loại tạm thời** và nâng mức thận trọng theo chỉ báo rủi ro, đặc biệt khi dữ liệu nhạy cảm có thể đang công khai.

### 5.1. Khi nào cần nâng cấp ngay?

Những dấu hiệu sau nên kích hoạt quy trình thông báo và đánh giá mức cao hơn ngay, không chờ tính điểm:

- Có bằng chứng hoặc dấu hiệu đáng tin rằng hồ sơ nhạy cảm của nhiều người, đặc biệt trẻ em, bị công khai hoặc bị lấy trái phép.
- Credential/khóa đang hoạt động bị lộ và có khả năng mở quyền truy cập hàng loạt dữ liệu cá nhân.
- Sự cố có thể gây nguy cơ trực tiếp đến an toàn thể chất, theo dõi vị trí, đe dọa hoặc kỳ thị nghiêm trọng.
- Kẻ tấn công vẫn có đường truy cập và việc trích xuất dữ liệu có thể đang tiếp tục.
- Dữ liệu bị sửa/mất có nguy cơ làm người dùng nhận quyết định sai, chậm điều trị hoặc mất dịch vụ thiết yếu.
- Có nhiều hệ thống, nhà cung cấp hoặc thị trường liên quan khiến phạm vi có thể tăng nhanh.

Đây là **chỉ báo để huy động và đánh giá**, không phải kết luận tự động rằng một sự cố chắc chắn thuộc SEV-1 hay bắt buộc thông báo theo mọi luật.

### 5.2. Các trường hợp không nên dùng số bản ghi làm tiêu chí duy nhất

Một hồ sơ chứa địa chỉ nơi trú ẩn của người đang bị bạo lực có thể dẫn đến nguy cơ nghiêm trọng dù chỉ một người bị ảnh hưởng. Trong khi đó, một số lượng lớn bản ghi đã mã hóa với khóa thực sự độc lập và chưa bị lộ có thể có mức nguy cơ khai thác khác. Cả hai đều cần đánh giá bằng chứng về **loại dữ liệu, người nhận, khả năng sử dụng, hậu quả và kiểm soát thực tế**.

## 6. Quy trình triage và phân loại ban đầu

### 6.1. Luồng quyết định

```mermaid
flowchart TD
    A[Phát hiện cảnh báo hoặc báo cáo] --> B[Kiểm tra an toàn trước mắt và ghi nhận mốc thời gian]
    B --> C{Có dấu hiệu tác động tới dữ liệu cá nhân?}
    C -->|Chưa rõ| D[Gắn trạng thái nghi vấn; điều tra có ưu tiên]
    C -->|Có| E[Thu thập loại dữ liệu, chủ thể, phạm vi, khả năng truy cập]
    D --> E
    E --> F{Có dấu hiệu nguy hại lớn hoặc rủi ro đang lan rộng?}
    F -->|Có| G[Ưu tiên mức cao; kích hoạt người chịu trách nhiệm]
    F -->|Không hoặc chưa đủ| H[Đánh giá ma trận, chọn mức tạm thời]
    G --> I[Cô lập, bảo toàn chứng cứ, đánh giá nghĩa vụ]
    H --> I
    I --> J[Đánh giá lại theo bằng chứng mới]
    J --> K{Tác động hoặc phạm vi thay đổi?}
    K -->|Có| E
    K -->|Không| L[Ghi nhận quyết định, tiếp tục khắc phục]
```

Sơ đồ này có hai nguyên tắc: **cô lập nguy cơ đang diễn ra không phải đợi phân loại cuối cùng**, và **phân loại luôn có thể được cập nhật**. Một hệ thống không có đủ log cần được điều tra thêm, chứ không tự suy là an toàn.

### 6.2. Các bước thực hiện

1. **Tiếp nhận và cấp mã sự cố:** Ghi nguồn báo, thời điểm nhận biết, hệ thống liên quan, người trực và mô tả ngắn không chứa dữ liệu cá nhân thô.
2. **Kiểm tra tác động đang xảy ra:** Nếu dữ liệu còn công khai, tài khoản bị lạm dụng hoặc quá trình chia sẻ sai tiếp diễn, thực hiện biện pháp cô lập được phép theo runbook.
3. **Phân biệt giả thuyết và chứng cứ:** Ghi “nghi vấn truy cập”, “đã xác nhận truy cập”, “đã xác nhận tải dữ liệu”, “chưa có chứng cứ” bằng thuật ngữ nhất quán.
4. **Nhận diện dữ liệu và đối tượng:** Chọn nhóm dữ liệu, loại chủ thể, khả năng định danh, ước tính số người, nước/khu vực liên quan.
5. **Đánh giá tác động và chỉ báo nâng cấp:** Xem confidentiality, integrity, availability, hậu quả cho con người, phạm vi lan truyền và tình trạng hoạt động.
6. **Gán mức độ tạm thời:** Ghi SEV, lý do, độ tin cậy, người quyết định và thời điểm phải xem xét lại.
7. **Kích hoạt đầu mối:** Bảo mật, privacy/pháp lý, chủ sở hữu, nhà cung cấp và lãnh đạo theo mức/điều kiện.
8. **Theo dõi và tái phân loại:** Tăng/giảm mức khi bằng chứng thay đổi; duy trì lịch sử quyết định và nghĩa vụ đánh giá.

### 6.3. Một phiếu đánh giá ngắn có thể dùng ngay

```yaml
incident_id: INC-DEMO-001
discovered_at: 2026-11-30T03:20:00Z
event_type: suspected_unauthorized_access
data_categories: [customer_contact, shipping_address]
data_subject_group: customers
estimated_subjects: unknown
access_evidence: under_investigation
exposure_status: potentially_ongoing
privacy_harm: potential_fraud_or_targeted_contact
provisional_severity: SEV-2
confidence: low
assigned_owner: incident_commander
legal_notification_review: required
next_review_reason: confirm_public_access_and_download_logs
```

Các giá trị này đều là **ví dụ giả lập**. Trường `legal_notification_review: required` nghĩa là phải rà soát nghĩa vụ, **không khẳng định đã có nghĩa vụ thông báo**. Không lưu tên, email hoặc bản sao hồ sơ thật trong phiếu đánh giá nếu không cần thiết.

## 7. Chấm điểm hỗ trợ quyết định: lợi ích và giới hạn

Khi nhiều đội cùng phân loại, một bảng điểm định tính có thể giúp tránh bỏ sót tiêu chí. Nhưng **điểm số không thay thế đánh giá chuyên môn**: một rủi ro cực kỳ nghiêm trọng cho một cá nhân vẫn có thể yêu cầu ưu tiên khẩn cấp dù điểm tổng không cao.

### 7.1. Thang điểm minh họa

Cho mỗi trục mức 0–3, trong đó 0 là rủi ro thấp theo bằng chứng đã xác minh và 3 là rất cao. Dấu “?” nghĩa là **chưa đủ dữ kiện**, không chấm thành 0.

| Trục | 0 điểm (đã kiểm chứng rủi ro thấp) | 1–2 điểm (tăng dần) | 3 điểm (rất cao) |
| --- | --- | --- | --- |
| **Độ nhạy cảm/hậu quả dữ liệu** | Không xác định dữ liệu cá nhân hoặc không có nội dung gây hại theo bằng chứng | Có dữ liệu định danh, địa chỉ, tài chính hoặc dữ liệu nhạy cảm ở phạm vi khác nhau | Có nguy cơ tổn hại đặc biệt nghiêm trọng từ dữ liệu sức khỏe, định danh, vị trí hoặc tương tự |
| **Chủ thể và hậu quả con người** | Không có người bị ảnh hưởng đã xác định theo bằng chứng | Có thể gây phiền toái, gian lận hoặc ảnh hưởng đáng kể | Có nguy cơ đến an toàn thể chất, kỳ thị nặng hoặc tác động dài hạn với người dễ bị tổn thương |
| **Phạm vi/khả năng lan truyền** | Không có dữ liệu ra khỏi phạm vi được kiểm soát theo bằng chứng | Truy cập giới hạn, số lượng ít hoặc chưa rõ mức sao chép | Phơi lộ công khai, tải hàng loạt hoặc nhiều bên nhận/điểm sao chép |
| **Khả năng sử dụng và nhận diện** | Dữ liệu không thể khai thác theo biện pháp đã kiểm chứng | Có thể liên kết hoặc nhận diện với nỗ lực nhất định | Dữ liệu plaintext, trực tiếp nhận diện và dễ bị sử dụng trái phép |
| **Tính đang diễn ra/khó khắc phục** | Đã xác nhận cô lập, khả năng thu hồi cao | Còn khả năng truy cập hoặc khó thu hồi một số bản sao | Đang trích xuất, lây lan hoặc hậu quả khó đảo ngược |

Giả sử tất cả trục đã có bằng chứng, tổng `0–15` có thể là **tín hiệu tham khảo**:

| Tổng điểm minh họa | Mức độ tham khảo ban đầu |
| --- | --- |
| 12–15 | Xem xét SEV-1 ngay |
| 8–11 | Xem xét SEV-2 hoặc cao hơn theo chỉ báo |
| 4–7 | Xem xét SEV-3, đồng thời kiểm tra dấu hiệu nâng cấp |
| 0–3 | Xem xét SEV-4 nếu đã xác nhận phạm vi và tác động thấp |

**Không dùng công thức này như quy tắc pháp lý hoặc thuật toán tự quyết.** Nếu có một dấu hiệu nghiêm trọng ở mục 5.1, phải nâng cấp để đánh giá dù điểm tổng thấp. Khi nhiều trục chưa rõ, không tạo ra “điểm thấp” do điền 0 cho dữ liệu còn thiếu.

### 7.2. Quy tắc xử lý thông tin chưa chắc chắn

Một đánh giá nên ghi riêng:

- **Đã xác nhận:** dữ liệu nào, hệ thống nào, thời gian nào, bản ghi nào có bằng chứng.
- **Có căn cứ nghi ngờ:** chỉ báo truy cập, người nhận, đường dữ liệu, khả năng khai thác.
- **Chưa biết:** quy mô, số lượt tải, việc sử dụng sau nhận, dữ liệu ở các bản sao.
- **Giả định và lý do:** tại sao gán SEV tạm thời.
- **Điều kiện tái phân loại:** bằng chứng cần tìm, ai chịu trách nhiệm, khi nào xem xét tiếp.

Cách tách này ngăn tình trạng “không thấy truy cập trong log” bị diễn đạt thành “chắc chắn không ai truy cập”, nhất là khi log bị thiếu hoặc thời hạn lưu đã hết.

## 8. Các tình huống và mức phân loại sơ bộ

Những ví dụ dưới đây **không phải kết luận mặc định**. Mức cuối phải dựa trên bằng chứng, phạm vi và hậu quả ở hệ thống thật.

| Tình huống | Dữ kiện ban đầu | Mức minh họa | Vì sao cần lưu ý? |
| --- | --- | --- | --- |
| Email hóa đơn gửi nhầm | Một hóa đơn chứa tên/địa chỉ gửi cho một người nhận ngoài tổ chức, họ xác nhận đã nhận | SEV-3 tạm thời; có thể tăng nếu thông tin đặc biệt | Có tiết lộ sai người nhận; cần đánh giá độ nhạy cảm, khả năng thu hồi và việc chia sẻ tiếp. |
| Bucket ảnh giấy tờ công khai | Nhiều tệp nhận diện khách hàng có thể tải từ Internet | SEV-1/SEV-2 cần đánh giá khẩn | Có nguy cơ giả mạo, truy cập không giới hạn; phải chặn trước và xác minh phạm vi. |
| Mất laptop đã mã hóa | Thiết bị chứa dữ liệu khách hàng bị thất lạc; xác minh mã hóa mạnh, khóa không bị lộ và thiết bị khóa phù hợp | Có thể SEV-3/SEV-4 sau xác minh | Nguy cơ khai thác phụ thuộc thực tế mã hóa, khóa, quyền và bản sao. |
| Token truy cập lộ trong log | Token còn hạn và có quyền đọc nhiều hồ sơ | Ít nhất cần ưu tiên cao để thu hồi, có thể SEV-1/2 | Cần vô hiệu hóa credential và rà soát dấu vết; chưa biết dữ liệu nào đã bị truy cập. |
| Hồ sơ của một trẻ bị gửi nhầm | Tệp gồm địa chỉ nơi ở và thông tin sức khỏe gửi cho người lạ | Có thể SEV-1/SEV-2 | Số người ít nhưng hậu quả và nhóm chủ thể có thể đặc biệt nghiêm trọng. |
| Lỗi phân quyền nội bộ | Một nhân viên xem hồ sơ khách hàng ngoài nhiệm vụ | SEV-2/SEV-3 tùy loại dữ liệu, số lần và việc lạm dụng | Quyền truy cập nội bộ không làm hoạt động ngoài thẩm quyền trở nên hợp lệ. |
| Ransomware khóa dữ liệu | Hệ thống khám bệnh không truy cập được hồ sơ trong thời gian quan trọng | Có thể SEV-1 dù chưa thấy exfiltration | Mất khả dụng có thể gây hại đến chăm sóc người bệnh; vẫn điều tra nguy cơ lộ dữ liệu. |
| Cập nhật sai kết quả | Kết quả xét nghiệm của người A bị gắn sang người B | SEV-1/SEV-2 tùy hậu quả | Tác động đồng thời đến tính toàn vẹn, bí mật và quyết định điều trị. |
| Analytics nhận thừa vị trí | SDK gửi tọa độ chính xác và ID của người dùng cho nhà cung cấp ngoài phạm vi công bố | SEV-2/SEV-3; có thể cao hơn nếu quy mô/lịch sử lớn | Vi phạm có thể kéo dài âm thầm và mở rộng qua dữ liệu bên thứ ba. |
| Cảnh báo giả | Hệ thống kiểm tra cho thấy dữ liệu thử nghiệm hoàn toàn giả, không có dữ liệu cá nhân bị ảnh hưởng | Có thể đóng như false positive/near miss | Vẫn ghi nhận cải tiến kiểm soát; không gọi là vi phạm đã xác nhận nếu không có căn cứ. |

### 8.1. Vì sao sự cố ít người vẫn có thể cần ưu tiên cao?

Giả sử chỉ một hồ sơ chứa tên, địa chỉ nơi trú ẩn và thông tin liên lạc của người đang chịu nguy cơ bạo lực bị gửi cho người không phù hợp. Tiêu chí “số người = 1” không thể đại diện cho nguy cơ bị tìm kiếm và tổn hại thể chất. Việc phân loại phải xét **hậu quả với cá nhân cụ thể**, mức độ kiểm soát người nhận và khả năng ngăn lan truyền.

### 8.2. Vì sao sự cố có nhiều bản ghi chưa chắc đều cùng mức?

Một hệ thống mất thiết bị lưu bản sao mã hóa không đồng nghĩa toàn bộ dữ liệu đó đã bị đọc. Nếu chứng minh được thuật toán bảo vệ phù hợp, khóa được giữ tách biệt, không có plaintext hoặc phiên đăng nhập mở, mức rủi ro đọc dữ liệu có thể giảm. Tuy vậy, cần xem khả năng khôi phục dữ liệu, khóa trên máy, backup, sự cố liên quan và các nghĩa vụ pháp lý. **Không tự kết luận không có vi phạm chỉ vì storage được mô tả là mã hóa.**

## 9. Mức độ sự cố và nghĩa vụ báo cáo/thông báo

Một trong những nhầm lẫn nguy hiểm nhất là coi **SEV-1 đồng nghĩa phải thông báo** và **SEV-4 đồng nghĩa không cần thông báo**. Đây là hai quyết định độc lập, dù dùng chung bằng chứng.

| Câu hỏi | Phân loại severity | Đánh giá báo cáo/thông báo |
| --- | --- | --- |
| Mục đích | Huy động và ưu tiên ứng phó, giảm tổn hại | Xác định nghĩa vụ theo luật, quy định và hợp đồng áp dụng |
| Ai quyết định? | Chỉ huy sự cố cùng security, owner và privacy theo chính sách | Bộ phận privacy/pháp lý cùng người có thẩm quyền theo quy định |
| Dữ liệu đầu vào | Mức tác động, tình trạng lan rộng, tính nhạy cảm, hậu quả | Định nghĩa pháp lý về vi phạm, ngưỡng rủi ro, phạm vi chủ thể, nơi xử lý, mốc thời gian và ngoại lệ |
| Kết quả | SEV và kế hoạch huy động | Có/không/chưa đủ dữ kiện để báo cáo; đối tượng nhận; nội dung và thời hạn nếu áp dụng |
| Khi nào xem lại? | Khi có chứng cứ mới hoặc tình trạng thay đổi | Khi có thông tin làm đổi nghĩa vụ hoặc mốc thời hạn theo luật áp dụng |

### 9.1. Mốc thời gian pháp lý phải được theo dõi riêng

Quy định về việc báo cáo cho cơ quan có thẩm quyền và thông báo cho chủ thể dữ liệu **thay đổi theo quốc gia, vai trò tổ chức, loại dữ liệu, loại sự cố, mức rủi ro và thời điểm biết hoặc xác nhận sự cố**. Bài học không đưa ra một con số giờ/ngày áp dụng chung.

Ngay từ lúc phát hiện sự cố có dấu hiệu liên quan dữ liệu cá nhân, cần ghi mốc thời gian được biết, bằng chứng, chủ thể có liên quan và chuyển đầu mối pháp lý/privacy để xác định **thời hạn thực tế**. Một sự cố xếp SEV-3 vẫn có thể cần báo cáo theo quy định cụ thể; một sự cố vận hành rất nghiêm trọng không liên quan dữ liệu cá nhân có thể có các nghĩa vụ khác.

### 9.2. Nội dung cần chuẩn bị để đánh giá thông báo

Tùy yêu cầu áp dụng, các nhóm thường cần tập hợp:

- Tóm tắt bản chất sự cố và mốc thời gian phát hiện/xảy ra.
- Nhóm dữ liệu cá nhân, nhóm người và quy mô ước tính, cùng độ chắc chắn của từng con số.
- Khả năng hậu quả đối với người liên quan và biện pháp bảo vệ đã có.
- Biện pháp đã thực hiện để ngăn lan rộng, khắc phục và giảm tác động.
- Điểm liên hệ, phương án giải thích và hướng dẫn bảo vệ bản thân nếu phải thông báo cho người liên quan.
- Các phần thông tin chưa rõ, kế hoạch cập nhật và căn cứ ra quyết định.

Không nên trì hoãn việc chuyển thông tin cho nhóm có thẩm quyền chỉ vì chưa có đủ con số cuối cùng. Đồng thời, **không tự công bố danh tính, dữ liệu cá nhân, chi tiết có thể cản trở điều tra hoặc thông tin chưa kiểm chứng** trong thông báo công khai.

## 10. Ai chịu trách nhiệm trong quá trình phân loại?

Trách nhiệm cụ thể thay đổi theo tổ chức, nhưng phân loại một sự cố privacy thường cần nhiều góc nhìn. Không nên để một kỹ sư trực tự quyết toàn bộ tác động đối với quyền của chủ thể dữ liệu và nghĩa vụ pháp lý.

| Vai trò | Đóng góp chính |
| --- | --- |
| **Người phát hiện/đội vận hành** | Báo nhanh, giữ thông tin ban đầu, thực hiện biện pháp chặn được ủy quyền. |
| **Incident commander / điều phối** | Quyết định mức độ vận hành tạm thời, phân công, điều phối, theo dõi các mốc và tổ chức tái phân loại. |
| **Security/Incident Response** | Điều tra nguyên nhân, bằng chứng truy cập, hệ thống bị ảnh hưởng, phạm vi khai thác và biện pháp cô lập. |
| **Chủ sở hữu hệ thống/dữ liệu** | Giải thích ý nghĩa trường dữ liệu, người dùng bị tác động, luồng nghiệp vụ và cách giảm tác động. |
| **Privacy/DPO hoặc đầu mối bảo vệ dữ liệu** | Đánh giá nguy cơ đối với cá nhân, mục đích xử lý, nhóm dễ bị tổn thương, quyền chủ thể và yêu cầu thông báo liên quan. |
| **Pháp lý/tuân thủ** | Xác định luật, hợp đồng, ngưỡng và thời hạn báo cáo/thông báo cụ thể. |
| **Bên thứ ba/nhà cung cấp** | Cung cấp thông tin về dữ liệu, thời điểm, biện pháp chặn, log và nghĩa vụ phối hợp theo thỏa thuận. |
| **Truyền thông/chăm sóc khách hàng** | Chuẩn bị thông điệp được phê duyệt, hỗ trợ người bị ảnh hưởng và tránh công bố dữ liệu nhạy cảm. |

### 10.1. Thông báo nội bộ theo mức độ

Ví dụ quy tắc vận hành (cần điều chỉnh theo tổ chức):

- **SEV-1:** Kích hoạt cầu nối ứng phó khẩn, chỉ huy sự cố, security, chủ sở hữu dữ liệu và privacy/pháp lý; escalations theo cơ chế có thẩm quyền.
- **SEV-2:** Phân công nhóm điều tra ưu tiên cao, đầu mối privacy/pháp lý tham gia sớm.
- **SEV-3:** Có chủ sở hữu, hạn xử lý, bằng chứng và điều kiện nâng cấp; rà soát privacy theo tiêu chí cụ thể.
- **SEV-4:** Ghi nhận nguyên nhân, biện pháp phòng ngừa và quyết định đóng có kiểm chứng.

Việc chuyển cấp phải dựa trên **nguy cơ còn lại** và **tính cấp bách**, không phụ thuộc giờ hành chính nếu sự cố đang gây hại.

## 11. Phân loại lại khi có bằng chứng mới

Phân loại là một **đánh giá theo thời điểm**, không phải nhãn bất biến. Ban đầu có thể biết một link lưu trữ sai quyền; sau đó phát hiện file chứa dữ liệu sức khỏe, được tải về từ bên ngoài và liên quan nhiều người. Mức độ phải được xem xét lại ngay.

### 11.1. Những tín hiệu cần tái phân loại

**Cân nhắc nâng mức khi:**

- Phát hiện thêm loại dữ liệu nhạy cảm, dữ liệu trẻ em hoặc nhóm dễ tổn thương.
- Số người hoặc phạm vi hệ thống bị ảnh hưởng tăng đáng kể.
- Có chứng cứ tải xuống, chia sẻ hoặc sử dụng dữ liệu ngoài dự kiến.
- Biện pháp mã hóa được phát hiện không hiệu quả hoặc khóa cũng bị lộ.
- Xuất hiện hậu quả thực tế như lừa đảo, bị theo dõi, sai quyết định y tế.
- Endpoint/cấp quyền vẫn tiếp tục bị lợi dụng sau biện pháp chặn ban đầu.

**Chỉ cân nhắc hạ mức khi:**

- Bằng chứng đáng tin cho thấy phạm vi thực tế nhỏ hơn giả thuyết ban đầu.
- Biện pháp bảo vệ có hiệu lực đã được xác minh và nguy cơ khai thác giảm.
- Không còn dấu hiệu lan rộng và các hậu quả đã được đánh giá đầy đủ.
- Người có thẩm quyền chấp thuận quyết định cùng phần giải thích và tài liệu hỗ trợ.

Không hạ mức chỉ vì hệ thống đã chạy lại, đội ứng phó bận hoặc không phát hiện thêm alert.

### 11.2. Mẫu nhật ký quyết định phân loại

| Thời điểm minh họa | Thông tin mới | Mức/độ tin cậy | Quyết định và lý do |
| --- | --- | --- | --- |
| 09:10 | Phát hiện endpoint cho phép truy cập ngoài dự kiến; chưa biết dữ liệu | SEV-2, độ tin cậy thấp | Chặn endpoint, huy động owner/security/privacy để xác minh. |
| 09:30 | Xác nhận endpoint trả về địa chỉ, số điện thoại; có nhiều request không được phép | SEV-2, độ tin cậy trung bình | Phân tích số bản ghi và khả năng tải; đánh giá nghĩa vụ thông báo. |
| 10:05 | Phát hiện một nhóm bản ghi có hồ sơ sức khỏe và truy cập từ ngoài tổ chức | SEV-1, độ tin cậy cao hơn | Nâng mức vì loại dữ liệu và khả năng gây hại; kích hoạt ứng phó khẩn. |
| 13:00 | Đã cô lập nguồn, đang xác định số người liên quan | Giữ SEV-1 | Hết lan rộng chưa xóa được hậu quả; tiếp tục điều tra và đánh giá quyền chủ thể. |

Mốc thời gian và SEV trong bảng là **ví dụ**, không phải quy định phản ứng trong một số phút cố định. Việc ghi lại lịch sử quyết định giúp giải thích vì sao mức độ thay đổi khi thông tin thay đổi.

## 12. Bảo toàn bằng chứng và giảm nguy cơ rò rỉ trong điều tra

Điều tra vi phạm dữ liệu rất dễ tạo ra **vi phạm thứ hai** nếu nhân viên chép dữ liệu gốc vào ticket, email, chat, bảng tính hoặc thiết bị cá nhân.

### 12.1. Nguyên tắc bằng chứng tối thiểu, có kiểm soát

1. Ghi mã sự cố, mã hệ thống, loại dữ liệu, số lượng ước tính và dấu thời gian bằng những trường đã định nghĩa.
2. Giữ bản gốc bằng cơ chế bảo toàn phù hợp, giới hạn quyền, ghi nhận người truy cập và thay đổi.
3. Dùng dữ liệu giả, trích đoạn làm sạch hoặc mã tham chiếu khi cần minh họa; không gửi nguyên hồ sơ nhạy cảm trong báo cáo thường.
4. Khi cần phân tích dữ liệu thật, dùng môi trường và quyền được phê duyệt; hạn chế xuất hàng loạt.
5. Ghi lại giả định, nguồn chứng cứ và mức chắc chắn; tránh diễn đạt suy luận thành sự thật.
6. Điều phối việc xóa, hạn chế lưu giữ và bảo toàn chứng cứ để không làm mất tài liệu cần thiết cho điều tra hoặc nghĩa vụ áp dụng.

### 12.2. Bảo mật trong thông báo và phối hợp

Thông báo nội bộ có thể chứa sơ đồ hệ thống, thông tin khai thác hoặc nhóm người bị ảnh hưởng. Chỉ chia sẻ cho nhóm có nhiệm vụ, qua kênh phù hợp. Nếu có nhà cung cấp tham gia, xác minh đầu mối được ủy quyền, cách chuyển bằng chứng và thỏa thuận xử lý dữ liệu; không gửi bản xuất dữ liệu cá nhân tràn lan chỉ để “giúp họ kiểm tra”.

## 13. Privacy by Design và phân loại sự cố trong toàn bộ vòng đời

Mức độ sự cố không được xem xét tách rời cách hệ thống thu thập và xử lý dữ liệu ngay từ đầu. Các quyết định thiết kế trước đó có thể trực tiếp làm giảm hoặc tăng hậu quả khi có sự cố.

| Giai đoạn vòng đời | Yếu tố ảnh hưởng mức độ nếu có sự cố | Biện pháp Privacy by Design |
| --- | --- | --- |
| **Xác định mục đích** | Dữ liệu bị thu không có mục đích cần thiết làm tăng bề mặt ảnh hưởng | Loại bỏ hoạt động xử lý thừa, phân tách mục đích và người nhận. |
| **Thu thập** | Form/SDK lấy định danh, vị trí, sức khỏe không cần thiết | Thu ít trường hơn; ưu tiên dữ liệu gần đúng/tổng hợp. |
| **Sử dụng/truy cập** | Quyền rộng khiến một tài khoản bị lộ xem được nhiều hồ sơ | Least privilege, kiểm tra theo vai trò và mục đích, giới hạn truy vấn hàng loạt. |
| **Chia sẻ** | Dữ liệu đi nhiều đối tác khó biết ai đã nhận/sao chép | Kiểm kê bên nhận, chuyển tối thiểu, hợp đồng và điểm kiểm soát. |
| **Lưu trữ** | Log, backup và file export tạo thêm bản sao khó bảo vệ | Mã hóa có quản lý khóa, phân quyền, giám sát và phân loại theo rủi ro. |
| **Thời hạn lưu** | Kho dữ liệu nhiều năm làm số người bị ảnh hưởng tăng khi lộ | Retention theo mục đích, xóa có kiểm soát và rà soát bản sao. |
| **Quyền của chủ thể** | Không thể tìm/sửa/xóa dữ liệu dẫn đến hậu quả kéo dài | Data lineage, quy trình đáp ứng yêu cầu và xác minh người đại diện khi cần. |
| **Giám sát và ứng phó** | Thiếu phát hiện kéo dài thời gian lộ; log quá nhiều lại tạo thêm rủi ro | Ghi sự kiện tối thiểu, cảnh báo bất thường, runbook, phân loại lại dựa trên chứng cứ. |

Ví dụ, một hệ thống chỉ giữ dữ liệu giao hàng trong thời hạn thực sự cần thiết sẽ có ít bản ghi bị ảnh hưởng hơn nếu xảy ra lộ database sau nhiều năm. Đây là tác dụng trực tiếp của **tối thiểu hóa và giới hạn lưu giữ** đối với hậu quả sự cố.

### 13.1. Phân loại sự cố và Privacy Impact Assessment

Đánh giá tác động quyền riêng tư (PIA/DPIA hoặc quy trình tương ứng) có thể giúp xác định trước các kịch bản: lộ dữ liệu gì, ai có thể bị hại, đâu là dấu hiệu mức cao và kiểm soát nào phải có. Sau sự cố, kết quả điều tra cần được phản hồi vào thiết kế để cập nhật phân loại dữ liệu, quyền truy cập, retention, nhà cung cấp và bài kiểm tra phòng ngừa.

Đây là chu trình hai chiều: **đánh giá rủi ro trước giúp phân loại nhanh hơn; sự cố thực tế giúp sửa đánh giá rủi ro và thiết kế tương lai**.

## 14. Ví dụ pseudocode hỗ trợ triage mức độ

Mã dưới đây cho thấy cách một hệ thống **gợi ý mức tạm thời và yêu cầu người có thẩm quyền xem xét**. Công cụ không thay thế đánh giá pháp lý, quyết định của incident commander hoặc bằng chứng thực tế.

```ts
type Severity = "SEV-1" | "SEV-2" | "SEV-3" | "SEV-4";
type Confidence = "low" | "medium" | "high";

interface PrivacyIncidentSignals {
  personalDataPossiblyAffected: boolean;
  sensitiveData: boolean | null;       // null = chưa xác định
  vulnerableSubjects: boolean | null;  // trẻ em/người dễ bị tổn thương
  exposedToUntrustedParty: boolean | null;
  ongoingAccess: boolean | null;
  largeOrExpandingScope: boolean | null;
  severeHumanHarmPossible: boolean | null;
  effectiveEncryptionVerified: boolean | null;
}

interface TriageRecommendation {
  provisionalSeverity: Severity | "NEEDS_REVIEW";
  confidence: Confidence;
  urgentEscalation: boolean;
  reasons: string[];
}

function triageIncident(s: PrivacyIncidentSignals): TriageRecommendation {
  const unknowns = [
    s.sensitiveData,
    s.vulnerableSubjects,
    s.exposedToUntrustedParty,
    s.ongoingAccess,
    s.largeOrExpandingScope,
    s.severeHumanHarmPossible,
    s.effectiveEncryptionVerified
  ].filter(v => v === null).length;

  const reasons: string[] = [];

  if (!s.personalDataPossiblyAffected) {
    return {
      provisionalSeverity: "NEEDS_REVIEW",
      confidence: "low",
      urgentEscalation: false,
      reasons: ["Cần xác minh liệu dữ liệu cá nhân có liên quan hay không"]
    };
  }

  if (s.severeHumanHarmPossible === true) {
    reasons.push("Có chỉ báo nguy cơ gây hại rất lớn cho con người");
    return {
      provisionalSeverity: "SEV-1",
      confidence: unknowns ? "medium" : "high",
      urgentEscalation: true,
      reasons
    };
  }

  if (
    s.ongoingAccess === true ||
    (s.exposedToUntrustedParty === true &&
      (s.sensitiveData === true || s.largeOrExpandingScope === true))
  ) {
    reasons.push("Có thể còn lan rộng hoặc lộ dữ liệu nhạy cảm/quy mô lớn");
    return {
      provisionalSeverity: "SEV-2",
      confidence: unknowns ? "low" : "medium",
      urgentEscalation: true,
      reasons
    };
  }

  if (unknowns >= 3) {
    return {
      provisionalSeverity: "NEEDS_REVIEW",
      confidence: "low",
      urgentEscalation: true,
      reasons: ["Thiếu nhiều dữ kiện; cần xác minh trước khi giảm mức"]
    };
  }

  if (
    s.sensitiveData === true ||
    s.vulnerableSubjects === true ||
    s.exposedToUntrustedParty === true
  ) {
    return {
      provisionalSeverity: "SEV-3",
      confidence: unknowns ? "low" : "medium",
      urgentEscalation: true,
      reasons: ["Có dữ liệu/chủ thể hoặc khả năng tiếp xúc cần xem xét"]
    };
  }

  return {
    provisionalSeverity: "SEV-4",
    confidence: unknowns ? "low" : "medium",
    urgentEscalation: false,
    reasons: ["Các chỉ báo hiện có cho thấy tác động thấp; cần xác minh"]
  };
}
```

**Giới hạn:** Đây là mã minh họa cho cách không coi `unknown` là `false`. Mã không xét toàn bộ loại sự cố, thời gian, tính toàn vẹn/khả dụng, nghĩa vụ theo khu vực, bằng chứng hay các dấu hiệu nâng cấp khác. Không dùng nó làm công cụ tự đóng sự cố hoặc tự quyết định thông báo. Thực tế cần cấu hình chính sách được phê duyệt, rà soát định kỳ, kiểm tra trường hợp biên và đường escalations cho mọi nghi vấn nghiêm trọng.

### 14.1. Không để công cụ tự động tạo thêm rủi ro privacy

Khi xây dashboard triage, chỉ gửi **tín hiệu và metadata cần thiết**, như mã sự cố, nhóm dữ liệu, số lượng ước tính, trạng thái phơi lộ và mã bằng chứng. Không đưa toàn bộ hồ sơ bệnh án, dữ liệu trẻ em hoặc token vào pipeline phân loại tự động để “tính điểm”. Nếu dùng dịch vụ AI hoặc công cụ bên thứ ba phân tích, phải đánh giá riêng mục đích, dữ liệu chuyển ra ngoài, khả năng lưu lại và trách nhiệm của bên nhận.

## 15. Bài tập tình huống

Một nền tảng học trực tuyến dành cho học sinh có chức năng nộp hồ sơ hỗ trợ học tập. Một bản cập nhật làm API trả về kết quả của học sinh khác khi truy vấn một mã hồ sơ. Đội vận hành ban đầu thấy 12 request bất thường, chưa biết bao nhiêu request đã tải được nội dung. Hồ sơ gồm tên, lớp, email người đại diện, nhận xét giáo viên và có thể chứa thông tin sức khỏe hoặc hoàn cảnh gia đình. Bộ phận kỹ thuật đã đóng endpoint trong 20 phút; nhà cung cấp APM vẫn giữ một số response mẫu để gỡ lỗi.

**Yêu cầu:**

1. Phân biệt những điều đã biết, điều nghi ngờ và điều chưa rõ.
2. Xác định các tiêu chí khiến sự cố này cần được ưu tiên cao dù ban đầu chỉ có 12 request.
3. Gợi ý mức SEV **tạm thời**, người cần tham gia và các việc phải làm ngay.
4. Nêu vì sao tắt endpoint chưa đủ để kết luận sự cố đã xử lý xong.
5. Cho biết bộ phận nào phải đánh giá nghĩa vụ báo cáo/thông báo và cần những dữ kiện nào.

### Hướng giải tham khảo

**(1) Bằng chứng và khoảng trống:** Đã biết API có lỗi phân quyền và đã có request bất thường; endpoint đã bị đóng. Chưa rõ số người/bản ghi thật bị đọc, danh tính người gọi, nội dung response từng request, có tải/lan truyền dữ liệu hay không và dữ liệu nào đã được APM lưu. Ghi các thông tin này theo trạng thái riêng, không khẳng định “chỉ 12 người” hoặc “đã rò rỉ toàn bộ”.

**(2) Yếu tố tăng mức:** Đối tượng là trẻ em; ghi chú tự do có thể chứa thông tin sức khỏe/hoàn cảnh riêng tư; có truy cập chéo hồ sơ; có khả năng tồn tại bản sao trong APM; hậu quả đối với học sinh có thể vượt ra ngoài phạm vi kỹ thuật.

**(3) Phân loại tạm thời:** Có cơ sở xem xét **SEV-2** và sẵn sàng nâng **SEV-1** nếu xác nhận dữ liệu đặc biệt nhạy cảm bị lấy hoặc nguy cơ gây hại rất lớn. Huy động security/IR, owner hệ thống, privacy/pháp lý và đầu mối nhà cung cấp. Chặn đường truy cập, bảo vệ bằng chứng, rà soát quyền và kiểm tra những endpoint tương tự.

**(4) Việc còn lại:** Phân tích truy vấn thực tế, dữ liệu trả về, trạng thái log/APM, các bản sao và khả năng bị người ngoài truy cập; giới hạn truy cập dữ liệu đã lưu; rà soát dữ liệu cần giữ/xóa và cập nhật phân loại. Endpoint đã tắt không thu hồi được bản sao đã bị tải.

**(5) Báo cáo/thông báo:** Nhóm privacy/pháp lý cùng người được giao trách nhiệm phải đánh giá theo quy định áp dụng: thời điểm biết, loại dữ liệu, số chủ thể, tác động, bằng chứng, biện pháp giảm thiểu và các nghĩa vụ cụ thể. Mức SEV chỉ hỗ trợ mức ưu tiên, không thay quyết định pháp lý.

## 16. Checklist khi phân loại mức độ sự cố

- [ ] Có mã sự cố, người chịu trách nhiệm, thời điểm phát hiện và mốc diễn biến.
- [ ] Phân biệt sự kiện, nghi vấn và vi phạm dữ liệu đã được xác nhận.
- [ ] Đã xem xét tác động đến bí mật, toàn vẹn **và** khả dụng của dữ liệu.
- [ ] Đã nhận diện loại dữ liệu, khả năng định danh và dữ liệu nhạy cảm có thể nằm trong ghi chú, tệp hoặc bản sao.
- [ ] Đã xem xét trẻ em, người dễ bị tổn thương và hậu quả cụ thể đến con người.
- [ ] Đã ước tính số người, phạm vi hệ thống, thời gian phơi lộ, khả năng truy cập hoặc tải xuống và độ tin cậy.
- [ ] Đã xác minh biện pháp giảm rủi ro thực tế như mã hóa, khóa, phân quyền; không dựa vào tên cấu hình.
- [ ] Đã kiểm tra sự cố còn đang diễn ra và thực hiện cô lập phù hợp trước khi chờ kết luận cuối.
- [ ] Đã gắn SEV tạm thời với lý do, nguồn chứng cứ, thông tin chưa rõ và mốc xem lại.
- [ ] Đã kích hoạt đúng vai trò security, owner, privacy/pháp lý, lãnh đạo hoặc nhà cung cấp theo tình huống.
- [ ] Đã đánh giá độc lập nghĩa vụ báo cáo/thông báo và theo dõi mốc thời gian pháp lý áp dụng.
- [ ] Đã bảo vệ bằng chứng, hạn chế log/export dữ liệu thật vào ticket, chat hoặc công cụ bên thứ ba.
- [ ] Đã phân biệt mức độ sự cố với tiến độ xử lý, không hạ mức vì chỉ mới đóng endpoint.
- [ ] Đã có cơ chế tái phân loại khi xuất hiện bằng chứng về dữ liệu nhạy cảm, phạm vi hoặc hậu quả mới.
- [ ] Đã gắn kết quả sự cố với cải tiến Privacy by Design, giảm thu thập, chia sẻ, retention và quyền của chủ thể dữ liệu.

## 17. Ghi nhớ

**Phân loại mức độ sự cố là đánh giá mức tác động và sự cấp bách dựa trên bằng chứng hiện có**, đặc biệt đối với quyền và lợi ích của người liên quan. Không chỉ nhìn vào số bản ghi, thời gian downtime hoặc số cảnh báo: cần xét loại dữ liệu, tính nhạy cảm, đối tượng bị ảnh hưởng, khả năng nhận diện và khai thác, tình trạng lan rộng, tính toàn vẹn/khả dụng và khả năng gây hại thực tế. Mức SEV ban đầu có thể thay đổi khi có thông tin mới và phải được ghi nhận minh bạch. **Nghĩa vụ báo cáo/thông báo là quyết định pháp lý riêng**, cần được đánh giá theo quy định áp dụng. Phân loại đúng giúp tổ chức bảo vệ người dùng nhanh hơn, đồng thời cải thiện thiết kế hệ thống theo nguyên tắc **Privacy by Design**.
