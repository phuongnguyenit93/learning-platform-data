# Regulated data

Trong chương **Phân loại mức độ** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, **regulated data** là dữ liệu mà việc thu thập, sử dụng, lưu trữ, truy cập, truyền, công bố, giữ lại hoặc xóa chịu **yêu cầu cụ thể từ pháp luật, quy định chuyên ngành, tiêu chuẩn/khung nghĩa vụ có hiệu lực đối với tổ chức, hoặc cam kết hợp đồng**. Tổ chức không thể chỉ hỏi dữ liệu “nhạy cảm hay không”; còn phải xác định **quy tắc nào áp dụng, áp dụng cho hoạt động nào, bên nào chịu trách nhiệm và hệ thống nào thực thi**.

Ví dụ, số điện thoại người mua có thể thuộc phạm vi pháp luật về dữ liệu cá nhân; một bộ thông tin thẻ thanh toán có thể thuộc phạm vi PCI DSS nếu tổ chức lưu trữ, xử lý hoặc truyền dữ liệu tài khoản thẻ trong môi trường áp dụng; hồ sơ sức khỏe tại một chủ thể thuộc phạm vi HIPAA của Hoa Kỳ có nghĩa vụ khác với thông tin sức khỏe trong một ứng dụng không thuộc HIPAA. Nhãn “regulated” vì vậy phụ thuộc **loại dữ liệu, chủ thể tham gia, hoạt động xử lý, khu vực pháp lý và phạm vi nghĩa vụ thực tế**.

Trong bài này, từ “regulated” được dùng theo nghĩa quản trị rộng, bao gồm cả nghĩa vụ pháp lý và nghĩa vụ ngành/hợp đồng được áp dụng. Cần **ghi rõ nguồn nghĩa vụ** để không gọi một tiêu chuẩn ngành là luật, hoặc tự động áp quy tắc của nước khác cho mọi dữ liệu.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **regulated data**, **sensitive data**, **personal data** và **confidential data**.
2. Xác định vì sao một tài sản dữ liệu thuộc hoặc không thuộc phạm vi yêu cầu cụ thể.
3. Gắn các thuộc tính nghĩa vụ lên nhãn nội bộ, đồng thời đánh giá hậu quả về **bí mật (C)**, **toàn vẹn (I)** và **sẵn sàng (A)**.
4. Thiết kế record kiểm kê có nguồn nghĩa vụ, căn cứ, người chịu trách nhiệm, mục đích và bên nhận.
5. Tối thiểu hóa dữ liệu regulated qua thu thập, sử dụng, masking, tokenization, báo cáo và chia sẻ.
6. Quản lý retention, xóa, log, bản sao, backup, môi trường thử nghiệm và quyền truy cập.
7. Lập quy trình rà soát khi quy định, vai trò xử lý hoặc kiến trúc hệ thống thay đổi.
8. Đưa ra bằng chứng kiểm soát để phục vụ kiểm tra và trách nhiệm giải trình.

## 2. Regulated data không phải một nhãn độ nhạy cảm duy nhất

Một số tổ chức có các nhãn nội bộ như **Public, Internal, Confidential, Restricted**. Đây thường là thang mức tác động và cách xử lý thông tin. Trong khi đó, **regulated** là một thuộc tính về **nghĩa vụ và điều kiện áp dụng**, có thể xuất hiện ở bất kỳ mức nào.

| Thuộc tính | Trả lời câu hỏi | Ví dụ |
|---|---|---|
| **Sensitivity / Impact level** | Nếu bị lộ, sửa hoặc không truy cập được, hậu quả ra sao? | Mức tác động về bí mật T2 và toàn vẹn T3 |
| **Regulatory / obligation tag** | Quy định hay cam kết cụ thể nào áp dụng cho dữ liệu và hoạt động? | Pháp luật dữ liệu cá nhân; PCI DSS nếu nằm trong phạm vi |
| **Data category** | Dữ liệu thuộc nhóm nào? | Định danh, sức khỏe, giao dịch thanh toán, hồ sơ nhân sự |
| **Handling policy** | Phải thu thập, truy cập, chia sẻ, giữ và xóa thế nào? | Giới hạn trường, theo vai trò, bảo vệ backup, retention theo căn cứ |
| **Processing purpose** | Dữ liệu được xử lý để đạt kết quả nào? | Giao đơn, thanh toán, kiểm tra yêu cầu hỗ trợ |
| **Legal/contractual role** | Tổ chức quyết định mục đích hay thực hiện theo chỉ dẫn? | Vai trò cụ thể theo luật và hợp đồng áp dụng |

**Một bản ghi dữ liệu có thể vừa là “Confidential” vừa mang thẻ “Personal data—VN”; một báo cáo công khai có thể có mức bí mật thấp nhưng vẫn chịu yêu cầu về tính chính xác, giới hạn công bố hoặc lưu hồ sơ.** Không được coi regulated đồng nghĩa luôn “T3”, hay cho rằng nhãn “Public” loại bỏ mọi nghĩa vụ.

Ví dụ:

- Dữ liệu cá nhân của một khách hàng vẫn cần được xử lý theo quy tắc áp dụng, dù chỉ một nhân viên có quyền xem.
- Hồ sơ cá nhân đã được đồng ý công bố một phần không tự biến toàn bộ hồ sơ gốc thành dữ liệu công khai.
- Tập tổng hợp đã được đánh giá không còn nhận diện cá nhân có thể có yêu cầu khác với dữ liệu gốc, nhưng phải lưu bằng chứng cách biến đổi và kiểm chứng suy ngược.
- Một bản hợp đồng thương mại có thể rất bí mật dù không chứa dữ liệu cá nhân chịu quy định riêng.

### 2.1. Vì sao chỉ một cột classification là chưa đủ?

Giả sử bảng khách hàng có giá trị **classification: confidential**. Trường này không cho biết:

- Có bao nhiêu loại nghĩa vụ đang áp dụng?
- Chủ thể dữ liệu thuộc khu vực pháp lý nào?
- Công ty đang là bên quyết định mục đích hay xử lý theo chỉ dẫn?
- Có được dùng dữ liệu cho marketing không?
- Bên nhận là ai, có được chuyển tiếp cho nhà thầu phụ không?
- Cần giữ hồ sơ theo mốc nào và khi nào phải xóa?
- Dữ liệu được xử lý ở production, log, backup, test và các hệ thống nào?

Vì vậy, nên kết hợp **nhãn tác động** với **các tag nghĩa vụ, mục đích và metadata vòng đời**. Tag phải dẫn tới biện pháp có thể kiểm tra, không chỉ để trang trí trong data catalog.

## 3. Những nguồn nghĩa vụ có thể khiến dữ liệu được xem là regulated

Regulated data là khái niệm vận hành theo phạm vi. Một nhóm dữ liệu có thể cùng lúc chịu nhiều nguồn nghĩa vụ.

| Nguồn nghĩa vụ | Ví dụ cần kiểm tra | Điều không nên tự kết luận |
|---|---|---|
| **Luật bảo vệ dữ liệu cá nhân** | Dữ liệu gắn hoặc có thể liên kết tới một cá nhân trong hoạt động xử lý thuộc phạm vi luật | Mọi quốc gia có cùng loại dữ liệu nhạy cảm và cùng điều kiện xử lý |
| **Quy định lĩnh vực** | Nghĩa vụ về hồ sơ y tế, ngân hàng, viễn thông hoặc lĩnh vực chuyên biệt | Tên ngành tự đủ để suy ra điều khoản áp dụng |
| **Quy định đối với thông tin được kiểm soát đặc biệt** | Bí mật nhà nước, thông tin chịu kiểm soát xuất khẩu hoặc hồ sơ công theo phạm vi luật | Có thể tùy ý đổi nhãn “regulated” thành cấp bí mật pháp lý |
| **Tiêu chuẩn ngành hoặc chương trình tuân thủ** | PCI DSS đối với dữ liệu tài khoản thẻ trong phạm vi áp dụng | PCI DSS là luật của mọi quốc gia |
| **Hợp đồng và phụ lục xử lý** | Điều khoản giới hạn mục đích, nơi lưu, bên xử lý phụ, xóa/hoàn trả | Có hợp đồng nghĩa là được thu thập mọi trường dữ liệu |
| **Chính sách nội bộ được phê duyệt** | Yêu cầu bảo vệ hồ sơ lương hoặc dữ liệu định danh trong hệ thống | Nội bộ tự tạo ra nghĩa vụ pháp lý mới |

Cơ sở phân loại phải được ghi bằng **nguồn chính thức và phiên bản cụ thể**. Không suy ra nghĩa vụ từ tên file như *patient.csv* hoặc *card_data*. Có thể có dữ liệu tên giống nhau nhưng thuộc thực thể, hệ thống và khu vực pháp lý khác nhau.

### 3.1. Ví dụ ở Việt Nam

**Luật Bảo vệ dữ liệu cá nhân số 91/2025/QH15**, có hiệu lực từ **01/01/2026**, cùng **Nghị định số 356/2025/NĐ-CP**, có hiệu lực cùng ngày, là các nguồn cần xem xét đối với hoạt động thuộc phạm vi tại Việt Nam. Khi xác định tag regulated, phải đối chiếu đầy đủ phạm vi, định nghĩa, loại dữ liệu, hoạt động, quyền và trách nhiệm tương ứng.

Không dùng nhãn “dữ liệu cá nhân nhạy cảm” như bản sao của nhãn “Restricted” nội bộ. **Một thuật ngữ được định nghĩa trong luật phải theo đúng định nghĩa và điều kiện của luật đó**; mức độ nghiêm trọng theo C/I/A là đánh giá riêng.

Đối với một tài sản có hoạt động tại nhiều nơi, cần xác định các quy định đang có hiệu lực **tại thời điểm đánh giá** và chế độ chuyển tiếp nếu có. Không lấy cách phân loại trước đây làm mặc định vĩnh viễn.

### 3.2. Ví dụ về GDPR

Trong các hoạt động thuộc phạm vi **GDPR của Liên minh châu Âu**:

- Điều 5 đặt ra các nguyên tắc liên quan đến tính hợp pháp, mục đích, tối thiểu hóa, chính xác, giới hạn lưu trữ, bảo mật và trách nhiệm giải trình.
- Điều 6 xác định các cơ sở xử lý dữ liệu cá nhân theo phạm vi quy định.
- Điều 9 quy định về những **nhóm dữ liệu cá nhân đặc biệt** và điều kiện xử lý phù hợp; không thể áp Điều 9 như nhau cho mọi trường họ tên hoặc email.
- Điều 28 liên quan đến quan hệ controller–processor và hợp đồng/chỉ dẫn xử lý.
- Điều 32 liên quan đến bảo mật của hoạt động xử lý, áp dụng cách tiếp cận phù hợp rủi ro.

Các nội dung này chỉ là ví dụ để thiết kế câu hỏi quản trị; không có nghĩa mọi tổ chức xử lý dữ liệu cá nhân đều thuộc GDPR.

### 3.3. Ví dụ về HIPAA

**HIPAA của Hoa Kỳ** có các quy tắc bảo vệ thông tin sức khỏe áp dụng cho **covered entities** và **business associates** trong phạm vi xác định. Không phải mọi ứng dụng thu thập dữ liệu sức khỏe đều tự động là covered entity hoặc business associate.

Vì vậy, khi một bảng có trường chẩn đoán bệnh hoặc lịch hẹn khám, câu hỏi đúng là **ai xử lý, cho ai, trong quan hệ gì và theo điều kiện nào**, rồi mới kết luận phạm vi HIPAA và các nghĩa vụ về PHI (protected health information).

### 3.4. Ví dụ về PCI DSS

**PCI DSS** là tiêu chuẩn bảo mật của ngành thẻ thanh toán với phạm vi áp dụng được xác định theo môi trường và yêu cầu liên quan, **không phải một đạo luật về dữ liệu cá nhân**. Khi một tổ chức lưu trữ, xử lý hoặc truyền dữ liệu tài khoản thẻ trong phạm vi, các yêu cầu phù hợp có thể liên quan đến bảo vệ, kiểm soát truy cập, kiểm tra và tối thiểu hóa dữ liệu.

PCI Security Standards Council nêu rõ PCI DSS **không đặt một thời hạn lưu tối thiểu/tối đa chung** cho cardholder data; chính sách lưu phải giới hạn theo yêu cầu hợp pháp, quy định hoặc nghiệp vụ. **Sensitive authentication data** thuộc phạm vi bị cấm lưu sau bước authorization theo PCI DSS, kể cả khi được mã hóa, theo các điều kiện tiêu chuẩn áp dụng. Cần kiểm tra loại dữ liệu và giai đoạn giao dịch, không nhầm toàn bộ dữ liệu thanh toán với nhóm bị cấm lưu.

## 4. Phân biệt các nhóm dữ liệu dễ bị gọi chung là regulated

| Nhóm | Câu hỏi nhận diện | Ví dụ | Lưu ý |
|---|---|---|---|
| **Personal data** | Có xác định hoặc có thể xác định cá nhân theo luật áp dụng không? | Tên kết hợp địa chỉ và mã đơn | Mã giả hay định danh gián tiếp vẫn cần đánh giá |
| **Sensitive/special personal data** | Có thuộc nhóm được pháp luật liên quan định nghĩa đặc biệt không? | Một số loại thông tin sức khỏe hoặc sinh trắc | Danh mục và điều kiện khác theo từng luật |
| **Payment account data** | Có thuộc dữ liệu tài khoản trong phạm vi chương trình thẻ không? | PAN và dữ liệu thẻ theo định nghĩa liên quan | Phân biệt cardholder data và sensitive authentication data |
| **Health-related data** | Tổ chức/hoạt động xử lý có nằm trong phạm vi nghĩa vụ y tế không? | Hồ sơ điều trị, kết quả xét nghiệm | Không tự động gán HIPAA cho mọi ứng dụng sức khỏe |
| **Employment data** | Có nghĩa vụ lao động, quyền riêng tư hoặc giữ hồ sơ phù hợp không? | Bảng lương, hồ sơ ứng viên | Chỉ giữ phần cần thiết và đúng mục đích |
| **Financial/regulated sector records** | Có nghĩa vụ theo loại nghiệp vụ và tổ chức không? | Hồ sơ giao dịch, chứng từ đối soát | Nguồn nghĩa vụ và thời hạn phải xác minh |
| **Government/restricted records** | Có quy định pháp lý riêng về mức bí mật, quản lý và công bố không? | Hồ sơ thuộc chế độ bảo mật nhà nước khi được xác định hợp lệ | Không tự chọn cấp bí mật theo nhãn thương mại |
| **Contractually restricted data** | Có cam kết bảo mật và giới hạn dùng/chia sẻ không? | Dữ liệu đối tác được nhận theo thỏa thuận | Không mặc nhiên tương đương nghĩa vụ dữ liệu cá nhân |

**Một trường có thể thuộc nhiều nhóm.** Ví dụ, thông tin cá nhân trong một hoạt động thanh toán có thể vừa mang tag cá nhân, vừa nằm trong phạm vi xử lý thẻ nếu bản thân dữ liệu thuộc định nghĩa tương ứng. Không gộp các tag thành một từ “regulated” rồi bỏ mất cách xử lý riêng.

## 5. Phân loại theo hai trục: tác động và nghĩa vụ

Tổ chức nên thiết kế mô hình gồm:

- **Trục A — Impact classification:** đánh giá C/I/A và nhãn nội bộ như Công khai, Nội bộ, Mật, Hạn chế nghiêm ngặt.
- **Trục B — Obligation classification:** các tag có nguồn xác minh, điều kiện áp dụng, mục đích, bên nhận và yêu cầu xử lý.

Một ma trận minh họa:

| Tài sản | Mức C/I/A minh họa | Tag nghĩa vụ | Cách xử lý rút ra |
|---|---|---|---|
| Trang chính sách công khai | C thấp, I đáng kể, A tùy nhu cầu | Quy tắc công bố/phiên bản | Cho đọc rộng, hạn chế sửa, lưu bản đã phê duyệt |
| Hồ sơ giao hàng một khách | C đáng kể, I đáng kể | Dữ liệu cá nhân nếu thuộc luật áp dụng | Giới hạn trường, mục đích, quyền và thời hạn |
| Kho dữ liệu khách hàng nhiều năm | C có thể rất cao do quy mô, I cao | Nhiều nghĩa vụ tùy loại nội dung | Phân vùng, giảm export, kiểm soát bản sao |
| PAN trong môi trường thanh toán có phạm vi PCI DSS | C cao; I tùy nghiệp vụ | PCI DSS + nghĩa vụ khác nếu có | Đánh giá scope, bảo vệ lưu trữ, retention và xóa |
| Hồ sơ điều trị tại đơn vị thuộc HIPAA | C cao, I có thể rất cao | HIPAA/PHI, nghĩa vụ khác nếu có | Kiểm soát quyền theo vai trò, điều kiện chia sẻ, audit |
| Token đăng nhập | C và I rất cao | An ninh hệ thống, có thể liên quan dữ liệu cá nhân | Không ghi log, giới hạn TTL, lưu bí mật an toàn |

Các mức độ nêu trên chỉ dùng để **giải thích cách phân tích**, không phải quyết định tự động cho mọi tổ chức. Dữ liệu cùng một loại có thể thay đổi tác động khi bị gom hàng loạt, liên kết với nguồn khác hoặc trở thành đầu vào quyết định quan trọng.

### 5.1. Quy tắc áp dụng kiểm soát

Một mô hình thực hành:

> **Handling requirements = kiểm soát theo tác động C/I/A + các nghĩa vụ bắt buộc đang áp dụng + điều kiện mục đích và chia sẻ.**

Không được hạ yêu cầu chỉ vì một trục có mức thấp. Ví dụ, một báo cáo tài chính được công bố hợp lệ có thể có mức bí mật thấp nhưng cần kiểm soát toàn vẹn và giữ dấu vết phiên bản; một bản sao dữ liệu cá nhân đã mã hóa vẫn phải đáp ứng các nghĩa vụ liên quan trong suốt thời gian tồn tại.

Nếu nhiều nghĩa vụ cùng áp dụng mà có xung đột, không tùy tiện chọn “quy tắc dễ nhất”. Ghi rõ xung đột và chuyển đánh giá cho người có thẩm quyền; phân tách dữ liệu/mục đích nếu cần và áp biện pháp bảo vệ tạm thời theo chính sách.

## 6. Các câu hỏi để xác định regulated status

Để xét một tài sản, cần xác định ngữ cảnh thay vì dùng nhận dạng từ khóa đơn thuần.

1. **Tổ chức là ai?** Mô hình hoạt động, khách hàng, đơn vị nhận và vai trò thực tế?
2. **Dữ liệu thuộc về ai/đến từ đâu?** Người dùng, nhân viên, đối tác hay một nguồn công khai?
3. **Nội dung gồm gì?** Định danh, sức khỏe, thanh toán, bí mật ngành, hồ sơ được bảo vệ?
4. **Dữ liệu xử lý ở đâu?** Quốc gia/vùng, hệ thống production, đám mây, bên thứ ba?
5. **Mục đích thực tế là gì?** Hoàn tất đơn, điều trị, đối soát, marketing, phân tích?
6. **Hoạt động cụ thể là gì?** Thu thập, truy xuất, chuyển, lưu, biến đổi, công bố hay xóa?
7. **Nguồn nghĩa vụ nào có thể áp dụng?** Văn bản pháp luật, điều kiện ngành hoặc hợp đồng nào?
8. **Có ngoại lệ hoặc điều kiện đặc thù?** Vai trò, loại dữ liệu, giai đoạn giao dịch, phạm vi người nhận?
9. **Ai xác minh và phê duyệt?** Data owner, Legal/Privacy, Security, compliance hoặc đầu mối có thẩm quyền?
10. **Hệ thống sẽ thực hiện và chứng minh thế nào?** Quyền, trường, log, retention, deletion, backup?

Không đủ thông tin thì dùng trạng thái **pending_review** và kiểm soát tạm tương xứng. Không tự đánh dấu dữ liệu “không regulated” chỉ vì ứng dụng không lưu họ tên hoặc nhóm kỹ thuật chưa tìm thấy điều khoản pháp lý.

### 6.1. Kịch bản nhầm lẫn phổ biến

Một nhà phát triển lập luận: “Trường customer_id chỉ là chuỗi ngẫu nhiên, vậy không phải dữ liệu cá nhân”. Nhưng dịch vụ hỗ trợ có thể dùng customer_id để tra hồ sơ định danh. Cần xét khả năng liên kết và quyền truy cập **trong hệ sinh thái thực tế**, không chỉ nhìn giá trị một trường đứng riêng.

Tương tự, một bảng xét nghiệm được thay tên bằng mã ngẫu nhiên có thể vẫn là dữ liệu liên quan đến cá nhân nếu tồn tại bảng ánh xạ hoặc có thể suy ra từ bộ thuộc tính khác. Việc token hóa hoặc giả danh không tự động loại bỏ nghĩa vụ.

## 7. Quy trình gắn nhãn regulated data

~~~mermaid
flowchart TD
    A["Kiểm kê tài sản, trường và bản sao"] --> B["Xác định mục đích, chủ thể, bên tham gia"]
    B --> C["Kiểm tra phạm vi luật, ngành, hợp đồng"]
    C --> D{"Đủ căn cứ xác định?"}
    D -->|Chưa| E["Pending review + bảo vệ tạm phù hợp"]
    E --> B
    D -->|Có| F["Ghi tag nghĩa vụ + nguồn + điều kiện áp dụng"]
    F --> G["Đánh giá tác động C, I, A"]
    G --> H["Xây handling policy và kiểm soát kỹ thuật"]
    H --> I["Kiểm tra API, log, bản sao, retention, xóa"]
    I --> J["Phê duyệt, ghi evidence, rà soát khi thay đổi"]
    J --> B
~~~

**Bước 1 — Kiểm kê tài sản và lineage.** Không dừng ở bảng dữ liệu chính. Ghi API, file xuất, ETL, cache, search index, topic, log, backup, snapshot, test và dữ liệu tại bên nhận.

**Bước 2 — Xác định mục đích và vai trò.** Cùng một nội dung có thể được xử lý theo các hoạt động khác nhau, nên cần phân biệt hoạt động thay vì dán nhãn pháp lý chung cho toàn bộ doanh nghiệp.

**Bước 3 — Xác định nghĩa vụ.** Người có thẩm quyền kiểm tra phạm vi, định nghĩa, điều kiện, ngày hiệu lực, ngoại lệ và cam kết hợp đồng. Ghi bản điều khoản hoặc tài liệu pháp lý chính thức được dùng để ra quyết định.

**Bước 4 — Gắn nhiều thuộc tính.** Lưu danh sách tag thay vì một giá trị duy nhất. Mỗi tag nên có **nguồn, trạng thái xác minh, lý do áp dụng, chủ sở hữu đánh giá và ngày rà soát**.

**Bước 5 — Đánh giá tác động.** Tính nghiêm trọng C/I/A không được suy chỉ từ tên tag. Khi dữ liệu được tập hợp quy mô lớn hoặc dùng để ra quyết định có hệ quả lớn, đánh giá lại.

**Bước 6 — Chuyển thành handling policy.** Quy tắc thu thập, truy cập, chia sẻ, masking, retention, xóa và bằng chứng phải gắn với hệ thống.

**Bước 7 — Kiểm tra thực tế.** Xác nhận các biện pháp đã được cấu hình và hoạt động qua audit, test API, kiểm tra job, kiểm thử backup/restore.

## 8. Metadata của regulated data trong data inventory

Một record nên đủ để người khác truy vết được quyết định mà không phải đoán.

| Trường metadata | Ý nghĩa |
|---|---|
| **asset_id / version** | Tài sản được quản trị và phiên bản |
| **field_categories** | Loại dữ liệu, độ chi tiết, quy mô |
| **processing_activities** | Mục đích và thao tác sử dụng dữ liệu |
| **data_subjects** | Nhóm người có dữ liệu nếu liên quan |
| **legal_jurisdictions** | Các khu vực/văn bản cần kiểm tra |
| **obligation_tags** | Danh sách nghĩa vụ, nguồn và tình trạng |
| **classification_C_I_A** | Tác động riêng về bí mật, toàn vẹn, sẵn sàng |
| **owner / custodian** | Người quyết định nghiệp vụ và nhóm thực thi |
| **source / stores / lineage** | Nơi phát sinh, nơi lưu và điểm chia sẻ |
| **sharing_constraints** | Bên nhận, trường, mục đích, quyền |
| **retention_policy** | Trigger, thời hạn, hold và xử lý khi hết hạn |
| **handling_controls** | Masking, mã hóa, phân quyền, audit, test |
| **review / evidence** | Người đánh giá, ngày hiệu lực, bằng chứng |

Không nhập **giá trị dữ liệu regulated thực** vào catalog chỉ để mô tả chúng. Dùng tên trường, loại và ID tài sản; đối với chứng cứ pháp lý hoặc hợp đồng, lưu tham chiếu tới kho tài liệu được phân quyền.

### 8.1. Điều gì xảy ra khi một bảng chứa nhiều loại dữ liệu?

Một bảng **orders** có thể chứa mã đơn, email khách, giá trị thanh toán, ghi chú giao hàng và một trường đánh giá rủi ro. Một tag pháp lý ở cấp bảng có thể giúp cảnh báo, nhưng để thực thi đúng chính sách cần xác định **trường hoặc nhóm trường nào** chịu điều kiện nào.

Gợi ý:

- Gắn tag ở cấp trường nếu cách sử dụng và yêu cầu khác nhau.
- Gắn mức bảo vệ cho bảng hoặc bản export tương xứng với trường nhạy cảm nhất mà người nhận có thể truy cập.
- Xây view/API giới hạn trường theo nhiệm vụ.
- Đánh giá lại dữ liệu dẫn xuất; tổng hợp/biến đổi không tự động làm đầu ra hết regulated.
- Ghi luồng nào đã nhận các trường regulated và ai là custodian của bản sao.

## 9. Quy định xử lý theo nhãn: một ma trận minh họa

Trong thực tế, nghĩa vụ rất khác nhau. Bảng sau chỉ minh họa **cấu trúc policy overlay** để người học hiểu cách kết hợp yêu cầu:

| Hoạt động | Dữ liệu nội bộ thông thường | Dữ liệu regulated theo điều kiện áp dụng |
|---|---|---|
| Thu thập | Chỉ đủ mục đích | Xác minh căn cứ/điều kiện, giới hạn trường bắt buộc |
| Gắn nhãn | C/I/A và độ nhạy cảm | C/I/A + tag nghĩa vụ, phạm vi và người duyệt |
| Truy cập | RBAC theo tác vụ | Kiểm tra quyền theo mục đích/role/record, theo dõi truy cập theo yêu cầu |
| Hiển thị | Chỉ thông tin cần cho tác vụ | Masking hoặc redaction phù hợp, hạn chế dữ liệu ở API |
| Chia sẻ | Bên nhận được duyệt | Kiểm tra căn cứ chia sẻ, điều kiện nhà cung cấp, vùng lưu và downstream |
| Log | Tránh secrets và payload không cần | Có biện pháp chặn dữ liệu regulated dư, retention/audit phù hợp |
| Dữ liệu test | Có thể dùng bản giả lập | Ưu tiên dữ liệu tổng hợp/giả lập, đánh giá ngoại lệ dữ liệu thật |
| Backup | Bảo vệ quyền/khóa/restore | Cùng xem xét mức tác động và nghĩa vụ đối với nội dung, xác định lịch hết hạn |
| Retention | Theo mục đích và chính sách | Theo mục đích + căn cứ/ngoại lệ được xác minh, có bằng chứng |
| Xóa | Xóa đúng phạm vi và lịch | Xử lý cả bản sao, sự kiện đến muộn, bên nhận và ngoại lệ pháp lý |

**Không được coi bảng là danh sách điều kiện đủ để tuân thủ từng luật.** Mỗi tag phải ánh xạ đến yêu cầu thực tế và người phê duyệt. Ví dụ, PCI DSS có yêu cầu riêng đối với loại dữ liệu xác thực nhạy cảm; một policy nội bộ “lưu 30 ngày” không thể hợp thức hóa nội dung bị cấm lưu sau authorization trong phạm vi áp dụng.

## 10. Tối thiểu hóa: kiểm soát đầu tiên cho regulated data

Đối với dữ liệu được quản lý đặc biệt, **không thu thập** thông tin không cần thiết thường hiệu quả hơn cố mã hóa mọi thứ đã thu. Tối thiểu hóa cần áp dụng ở toàn bộ vòng đời:

1. **Trước khi thu thập:** chứng minh mục đích và điều kiện; không đưa trường “sau này có thể cần” vào biểu mẫu.
2. **Tại điểm nhận:** validate danh sách trường; từ chối payload không mong đợi nếu phù hợp.
3. **Trong ứng dụng:** service account chỉ đọc trường và bản ghi thuộc tác vụ.
4. **Tại API chia sẻ:** allowlist dữ liệu cho từng consumer, hạn chế truy cập hàng loạt.
5. **Trong pipeline:** lọc trước khi sang kho phân tích hoặc nhà cung cấp.
6. **Khi lưu lâu:** tách chứng từ tối thiểu khỏi chi tiết tạm thời; đặt trigger hết hạn riêng.
7. **Khi kết thúc mục đích:** thu hồi quyền, xóa hoặc chuyển đổi theo căn cứ thực tế.

Ví dụ, một dịch vụ phân tích doanh thu theo nhóm sản phẩm có thể dùng số đơn và tổng giá trị theo ngày; không cần nhận tên, số điện thoại, địa chỉ người mua chỉ để tạo báo cáo.

### 10.1. Giảm ở cả cột, hàng, tần suất và thời gian

| Chiều tối thiểu hóa | Câu hỏi | Biện pháp ví dụ |
|---|---|---|
| Cột | Có cần ngày sinh hay địa chỉ chính xác? | Bỏ trường hoặc dùng xác nhận thuộc nhóm tuổi |
| Hàng | Có cần toàn bộ khách hàng? | Chỉ đơn thuộc tenant/đối tác được phép |
| Độ chi tiết | Có cần từng người hay chỉ tổng? | Tổng hợp và kiểm tra nguy cơ suy ngược |
| Tần suất | Có cần gửi lại mọi hồ sơ mỗi giờ? | Gửi sự kiện thay đổi với dữ liệu tối thiểu |
| Thời gian | Có cần giữ sau khi tác vụ đã kết thúc? | TTL, archive hạn chế hoặc xóa theo trigger |
| Bên nhận | Bên nào thật sự cần trường này? | Scope riêng cho service và đối tác |

Một phép biến đổi có thể giảm rủi ro nhưng vẫn cần đánh giá dữ liệu đầu ra theo ngữ cảnh. Không mặc định bỏ tên đồng nghĩa dữ liệu đã được ẩn danh.

## 11. Masking, tokenization, giả danh và ẩn danh

Các kỹ thuật này có tác dụng khác nhau và không tự miễn nghĩa vụ:

| Biện pháp | Đặc điểm | Giới hạn cần hiểu |
|---|---|---|
| **Masking** | Che một phần giá trị trong UI hoặc response | Dữ liệu gốc vẫn tồn tại; phải bảo vệ API, nguồn và export |
| **Redaction** | Loại bỏ hoặc thay thế thông tin không cần hiển thị/gửi | Cần kiểm tra bản sao gốc trong log/queue và metadata |
| **Tokenization** | Thay giá trị bằng token, ánh xạ tại hệ thống được kiểm soát | Kho ánh xạ và quyền giải token trở thành mục tiêu bảo vệ |
| **Pseudonymization** | Thay định danh nhưng vẫn có khả năng liên kết lại | Có thể vẫn là dữ liệu cá nhân theo luật áp dụng |
| **Encryption** | Mã hóa nội dung, giải mã bằng khóa phù hợp | Quản lý khóa, quyền giải mã; không tự đổi mục đích/retention |
| **Aggregation** | Chuyển dữ liệu chi tiết thành nhóm hoặc số liệu tổng | Nhóm nhỏ vẫn có thể tiết lộ cá nhân |
| **Anonymization** | Xử lý nhằm loại khả năng nhận diện hợp lý theo bối cảnh | Phải có phương pháp và bằng chứng đánh giá tái nhận diện |

Ví dụ với thông tin liên hệ:

~~~text
Giá trị nguồn giả lập:         0901234567
Giá trị cho màn hình hỗ trợ:   ******4567
Giá trị trong log:            customer_ref=CUST-2081
Giá trị trong báo cáo nhóm:   count_orders=104
~~~

Mã khách hàng trong log vẫn có thể liên kết tới cá nhân qua hệ thống nội bộ. Vì vậy, log cần quyền và lịch giữ phù hợp. Nếu service trả số đầy đủ về trình duyệt rồi giao diện mới che, người dùng có thể xem response; hãy giới hạn ngay tại API khi vai trò không cần dữ liệu đầy đủ.

## 12. Chia sẻ regulated data: dữ liệu không dừng ở nguồn

Một bản copy sang hệ thống khác tạo điều kiện xử lý mới. Trước khi chia sẻ, cần hỏi:

- Bên nhận là **ai** và được phép xử lý dữ liệu để làm gì?
- Quan hệ là controller/processor, bên quyết định độc lập hay một loại vai trò khác theo quy định áp dụng?
- Có thỏa thuận phù hợp về mục đích, phạm vi, bảo mật, bên xử lý phụ, sự cố và xóa?
- Chia sẻ qua API, event, batch, file, SDK hay quyền truy cập trực tiếp?
- Mỗi bên nhận cần **trường và bản ghi nào**; có dùng dữ liệu giả lập/tổng hợp được không?
- Dữ liệu được lưu ở **vùng và môi trường** nào; có luồng chuyển tiếp hay xuyên biên giới cần đánh giá riêng không?
- Khi nguồn sửa/xóa/thu hồi, yêu cầu được chuyển tới đích và bản sao thế nào?
- Ai duy trì bằng chứng, kiểm tra và điều phối sự cố?

Một **data map** phù hợp phải thể hiện cả luồng chính và các đường dễ bỏ sót: log API gateway, queue dead-letter, báo cáo BI, file export, ứng dụng hỗ trợ, backup, snapshot và test.

### 12.1. Mô hình dòng dữ liệu minh họa

~~~mermaid
flowchart LR
    A["Dữ liệu sản xuất\nRegulated tags + C/I/A"] -->|API theo đơn| B["Dịch vụ hỗ trợ\nMasking theo quyền"]
    A -->|Chỉ dữ liệu cần giao| C["Đối tác vận chuyển\nĐiều kiện chia sẻ"]
    A -->|Tổng hợp trước khi truyền| D["Kho phân tích\nMục đích riêng"]
    A -->|Event tối thiểu| E["Message broker\nRetention của topic"]
    A -->|Backup mã hóa| F["Kho backup\nQuay vòng + kiểm tra restore"]
    B -->|Audit đã lọc| G["Hệ thống log\nQuyền + TTL"]
    A -.->|Chỉ dữ liệu giả lập/được duyệt| H["Dev/test\nHạn xóa riêng"]
~~~

Sơ đồ không ngụ ý mọi điểm được phép hoạt động. Mỗi mũi tên cần ID, data owner, custodian, trường và điều kiện chia sẻ; khi thêm bên nhận hoặc trường mới, phải đánh giá lại.

### 12.2. Đối tác và nhà cung cấp

Hợp đồng/DPA hoặc thỏa thuận tương ứng có thể giúp mô tả phạm vi, chỉ dẫn, trách nhiệm, retention và hỗ trợ yêu cầu của cá nhân, nhưng **một hợp đồng không tự tạo điều kiện hợp lệ để tổ chức nguồn thu thập hoặc chia sẻ quá mục đích**.

Việc gán vai trò pháp lý phải dựa trên hoạt động thực tế và định nghĩa theo luật đang áp dụng; không mặc định mọi đối tác đều là processor. Đội kỹ thuật cần liên kết ID hợp đồng và chính sách vào record điểm chia sẻ, đồng thời không đưa toàn văn bí mật hợp đồng vào log.

## 13. Regulated data và retention

Retention trả lời **giữ vì sao, giữ bao lâu, từ thời điểm nào, còn được dùng để làm gì và hết hạn xử lý ra sao**. Classification quyết định biện pháp bảo vệ; regulated tag bổ sung các nghĩa vụ áp dụng. Không có công thức **“regulated = lưu X ngày”** cho mọi loại dữ liệu.

Một chính sách retention cần:

| Trường | Ví dụ nội dung |
|---|---|
| **Asset / field scope** | Trường liên hệ để giao hàng, chứng từ giao dịch, log |
| **Purpose** | Giao đơn, giải quyết yêu cầu, đối soát |
| **Obligation source** | Văn bản/điều khoản đã xác minh, phiên bản |
| **Trigger** | Đơn hoàn thành, ticket đóng, hợp đồng kết thúc |
| **Duration/condition** | Thời lượng hoặc điều kiện giữ được phê duyệt |
| **Expiry action** | Xóa, giảm trường, archive hạn chế, ẩn danh được kiểm chứng |
| **Hold/exception** | Phạm vi bảo tồn, người phê duyệt, ngày rà soát |
| **Copies and recipients** | Database, cache, search, log, export, backup, bên thứ ba |
| **Evidence** | Job ID, hệ thống, policy version, kết quả, lỗi/ngoại lệ |

Ví dụ một giao dịch có thể cần thông tin địa chỉ trong thời gian giao hàng và hỗ trợ hợp lệ, nhưng chỉ một số trường của chứng từ được giữ lâu hơn vì căn cứ riêng. Không giữ tất cả trường đến thời hạn dài nhất nếu một phần không còn cần.

### 13.1. Những sai lầm với retention

- Chọn **ngày sửa record cuối cùng** làm mốc để kéo dài hạn giữ theo mọi lần cập nhật kỹ thuật.
- Gán thời hạn theo nhãn T2/T3 mà không kiểm tra mục đích và nghĩa vụ.
- Xóa ở bảng chính nhưng để dữ liệu quá hạn ở search index, export hoặc log.
- Giữ bản sao test vô thời hạn vì “chỉ phục vụ phát triển”.
- Cho rằng backup được mã hóa thì không cần lịch xóa.
- Dùng ngoại lệ bảo tồn không có phạm vi, người duyệt hoặc ngày rà soát.

Một ngoại lệ pháp lý hợp lệ có thể yêu cầu giữ lại **một tập hồ sơ cụ thể**, nhưng không cho phép tiếp tục dùng cho các mục đích không còn căn cứ. Khi ngoại lệ hết hiệu lực, áp lại quy tắc retention còn lại.

## 14. Bảo vệ log, bản sao, backup và dữ liệu test

Regulated data thường rò rỉ qua **đường dữ liệu phụ** hơn là đường nghiệp vụ chính đã có quyền chặt chẽ.

### 14.1. Log và telemetry

Không ghi nguyên request body hoặc token chỉ để tăng khả năng debug. Thay bằng mã tham chiếu và thông tin lỗi tối thiểu:

~~~text
Không phù hợp:
ERROR payment request pan=[full_card_number] cvv=[secret] token=[secret]

Phù hợp hơn:
ERROR payment request payment_ref=PAY-2026-281
error_code=PROCESSOR_TIMEOUT
~~~

Cả payment_ref vẫn có thể liên kết với hồ sơ khách hàng và cần quyền, retention. Đội ứng dụng chịu trách nhiệm lọc tại nguồn, đội observability chịu trách nhiệm vận hành kho log và bảo vệ các bản đã thu nhận.

Nếu log từng ghi dữ liệu trong phạm vi cần bảo vệ, hãy kiểm kê các bản ở hot storage, archive, dashboards, export, cảnh báo và backup, đánh giá phạm vi ảnh hưởng, kiểm soát quyền rồi xử lý theo quy trình.

### 14.2. Cache, search index và file export

- **Cache:** cần TTL và cơ chế hủy khi quyền hoặc mục đích thay đổi; chờ hết TTL không phải lúc nào đáp ứng yêu cầu.
- **Search index:** có thể chứa văn bản nguyên từ hồ sơ, gồm các trường mà giao diện không hiển thị. Phải kiểm soát quyền, mapping và đường xóa.
- **File export:** CSV, spreadsheet, PDF hoặc attachment có thể nằm trên thiết bị cá nhân, email hoặc SaaS. Cần giới hạn quyền xuất, trường, nơi nhận và thời hạn.
- **Derived data:** báo cáo đã băm hay tổng hợp phải đánh giá lại tính liên kết; không tự động hạ regulated tag.

### 14.3. Backup và khôi phục

Backup có thể bao trùm toàn bộ tập regulated data. Cần kiểm soát kho, quyền tải, mã hóa, khóa, vùng lưu, chu kỳ và quyền restore. Nếu backup bất biến không hỗ trợ xóa từng bản ghi, cần làm rõ cách xử lý phù hợp với nghĩa vụ thực tế, lịch hết hạn và biện pháp **tái áp xóa sau restore**.

Không mặc định xóa khóa là đủ nếu còn bản sao khóa, snapshot hoặc đường phục hồi khác. Không phục hồi một kho backup cũ trực tiếp vào môi trường test rộng quyền mà không đánh giá.

### 14.4. Dev/test

Ưu tiên **synthetic data** hoặc dữ liệu được tổng hợp/biến đổi và kiểm chứng, thay vì sao chép production trực tiếp. Một bản production được thay tên nhưng còn định danh gián tiếp hoặc bảng ánh xạ có thể vẫn thuộc phạm vi nghĩa vụ.

Nếu có ngoại lệ được phê duyệt sử dụng dữ liệu thật, cần xác định owner, mục đích, môi trường, quyền truy cập, bản sao, thời hạn, log và bằng chứng dọn dẹp sau kiểm thử.

## 15. Ví dụ áp dụng: một hệ thống thanh toán và đơn hàng

Giả sử nền tảng thương mại điện tử có dữ liệu địa chỉ giao hàng, mã đơn, thông tin thanh toán, token từ nhà cung cấp thanh toán, log và báo cáo.

### 15.1. Kiểm kê từng tài sản

| Tài sản | Câu hỏi regulated | Mục đích | Xử lý thiết kế |
|---|---|---|---|
| Tên, địa chỉ, số điện thoại nhận hàng | Thuộc phạm vi quy định dữ liệu cá nhân nào? | Giao hàng | Chỉ trường cần thiết, giới hạn bên giao |
| Mã đơn và tổng tiền | Có thể liên kết tới cá nhân? Có nghĩa vụ chứng từ? | Giao dịch/đối soát | Giữ phần cần, bảo vệ tính toàn vẹn |
| PAN nếu hệ thống trực tiếp xử lý | Có nằm trong phạm vi PCI DSS? | Thanh toán | Xem xét tránh lưu bằng hosted payment/token; kiểm tra scope thực |
| CVV/SAD nếu hệ thống tiếp nhận | Có bị cấm lưu sau authorization theo PCI DSS? | Xác thực thanh toán trong giai đoạn cho phép | Không lưu sau authorization theo yêu cầu áp dụng |
| Payment token từ processor | Token có thể được dùng để thanh toán/tra dữ liệu? | Gọi API thanh toán | Bảo vệ quyền, khóa, không mặc định ngoài phạm vi |
| Log lỗi thanh toán | Có chứa PAN, SAD, token, email không? | Điều tra lỗi | Redaction trước khi ghi, retention riêng |
| Backup hệ thống đơn | Chứa bản dữ liệu cá nhân và dữ liệu thẻ nếu có? | Phục hồi | Scope, mã hóa, khóa, rotation, restore test |
| Báo cáo doanh thu nhóm | Có thể suy ra người mua khi nhóm nhỏ? | Phân tích | Tổng hợp/kiểm tra rủi ro trước công bố |

Không thể kết luận “payment token luôn không thuộc PCI DSS” chỉ dựa trên tên token. Kiến trúc tokenization, quyền truy cập hệ thống gốc, khả năng đảo ngược và môi trường xung quanh quyết định phạm vi cần đánh giá.

### 15.2. Trước và sau tối thiểu hóa

**Trước:** Backend nhận toàn bộ thông tin thẻ và lưu full payload trong bảng đơn, log và bản sao test để “tiện debug”.

**Sau khi thiết kế lại theo nhu cầu:**

1. Nếu phù hợp mô hình sản phẩm, dùng giải pháp của nhà cung cấp thanh toán để giảm dữ liệu thẻ đi qua hệ thống.
2. Backend chỉ nhận mã tham chiếu giao dịch và trạng thái cần thiết cho nghiệp vụ.
3. Tách thông tin giao hàng khỏi thông tin dùng cho báo cáo.
4. API vận chuyển chỉ có các trường giao nhận và đơn được phân công.
5. Ngăn log chứa dữ liệu thanh toán, token nhạy cảm và thông tin liên hệ dư.
6. Retention của từng nhóm do mục đích và nghĩa vụ cụ thể quyết định.
7. Dùng dữ liệu thanh toán giả lập trong test và kiểm chứng cả snapshot/export.

**Không coi ví dụ này là chứng nhận tuân thủ PCI DSS.** Việc đánh giá phạm vi, thiết kế, kiểm thử và xác nhận tuân thủ cần theo quy trình chính thức phù hợp.

## 16. Mẫu record gắn regulated tag vào data catalog

Dưới đây là **YAML minh họa cho quản trị dữ liệu**, không phải định dạng của file metadata bài học và không phải một cam kết pháp lý tự có hiệu lực.

~~~yaml
asset_id: orders.delivery_contact
description: Thong tin lien he can thiet de giao hang
owner: order_business
custodian: order_platform
locations:
  primary: orders_db.delivery_contact
  copies:
    - delivery_search_index
    - delivery_cache
    - approved_partner_transfer
    - orders_db_backup
processing:
  purposes:
    - fulfill_approved_delivery
    - handle_approved_delivery_support
  data_subjects:
    - customers
    - recipients
  field_scope:
    - recipient_name
    - recipient_phone
    - shipping_address
    - approved_delivery_note
classification:
  confidentiality: T2
  integrity: T2
  availability: T1
  internal_label: confidential
  scheme: illustrative
regulated:
  status: assessed_in_scope
  tags:
    - id: personal_data_applicable_law
      obligation_reference: controlled_legal_record
      applicability_reason: identifiable_recipient_information
      legal_review: approved_for_documented_scope
      review_on:
        - processing_purpose_change
        - new_jurisdiction
        - new_recipient
  evidence_reference: protected_compliance_record
handling:
  access: minimum_roles_and_records
  api_fields: approved_allowlist_only
  export: separate_approval
  display: masking_by_task
  audit: reference_metadata_only
  test_data: synthetic_preferred
  third_party_transfer: approved_contract_and_scope
retention:
  policy_id: delivery_contact_policy
  start_event: approved_support_window_closed
  action_on_expiry: delete_or_minimize
  preserve_only_with_approved_valid_basis: true
  downstream_delete_tracking: required
  backup_rule: verified_rotation_and_restore_revalidation
review:
  owner: order_business
  on_change:
    - field_change
    - volume_change
    - purpose_change
    - recipient_change
    - legal_requirement_change
    - retention_change
~~~

Ví dụ trên **không gán một số ngày retention** vì thời hạn phải được xác minh theo hoạt động. Trường **status: assessed_in_scope** chỉ là minh họa một hồ sơ đã được người có thẩm quyền đánh giá; hệ thống thật không được tự đặt trạng thái duyệt bằng mã cứng.

### 16.1. Tại sao dùng danh sách tag?

Một data asset có thể cùng lúc chịu nhiều nghĩa vụ về thông tin cá nhân, thanh toán, hợp đồng hoặc lĩnh vực. Danh sách tag cho phép:

- Ghi **từng nguồn và điều kiện** thay vì một nhãn tổng hợp mơ hồ.
- Đánh giá lại độc lập khi một văn bản hoặc hợp đồng thay đổi.
- Ánh xạ các yêu cầu cụ thể đến kiểm soát.
- Theo dõi ngoại lệ và cơ chế phê duyệt theo tag.
- Tìm hệ thống/bản sao bị ảnh hưởng khi cần sửa policy.

Nếu hai quy tắc có vẻ mâu thuẫn, không xóa tag cũ để tránh việc kiểm tra. Ghi xung đột, phạm vi và người chịu trách nhiệm giải quyết.

## 17. Thực thi chính sách trong hệ thống

Một hệ thống áp dụng regulated tags có thể gồm:

- **Data catalog:** asset, nhãn, tag, mục đích, owner, custodian, lineage.
- **Policy registry:** phiên bản nghĩa vụ/kiểm soát, ngày hiệu lực, trạng thái phê duyệt.
- **API access control:** cấp quyền theo client, vai trò, bản ghi và mục đích.
- **Data transformation:** chỉ xuất field allowlist, redaction, masking, aggregate.
- **Retention engine:** xác định mốc hết hạn, duy trì hold, xóa/giảm trường.
- **Deletion tracking:** lan truyền xử lý tới hệ thống nhận và bản sao.
- **Observability:** audit metadata, phát hiện export bất thường và job lỗi.

### 17.1. Pseudocode kiểm tra trước khi chia sẻ

~~~text
function prepareDataShare(request, dataAsset):
    assert request.identity.isAuthenticated()

    policy = loadApprovedPolicy(dataAsset.id, request.purpose)
    assert policy.isActive()
    assert policy.legalScopeReviewedFor(request.jurisdiction)
    assert policy.recipientAllowed(request.recipient)
    assert policy.authorizedForRows(request.identity, request.rowScope)

    allowedFields = intersect(
        policy.fieldsFor(request.purpose),
        policy.fieldsFor(request.recipient)
    )

    payload = readOnlyApprovedFields(dataAsset, request.rowScope, allowedFields)
    assert payload.containsNoUnexpectedFields()

    payload = applyApprovedTransformations(payload, policy)
    recordMinimalAudit(policy.id, request.recipient.id, request.rowScope.id)

    return payload
~~~

Đoạn này là pseudocode học tập. **Phê duyệt không thể thay bằng một cờ boolean do developer tự đặt**; trạng thái phải dựa trên cơ chế xác minh thực sự. Khi triển khai cần xử lý tenant isolation, truy cập hàng loạt, concurrency, retry, sự kiện đến muộn, lỗi truyền, logging của middleware và xử lý bản sao ở đích.

### 17.2. Khi một tag thay đổi

Giả sử ứng dụng thêm tính năng lưu dữ liệu sức khỏe của người dùng. Không thể chỉ thêm tag vào bảng và coi công việc đã hoàn thành. Cần:

1. Xác định mục đích và cơ chế xử lý phù hợp theo luật đang áp dụng.
2. Xem loại dữ liệu và vai trò các bên có khiến nghĩa vụ mới áp dụng không.
3. Cập nhật inventory, classification, data map và các trường có khả năng liên kết.
4. Kiểm tra API, export, log, backup, pipeline và dữ liệu test có thu nhận trường mới không.
5. Cập nhật chính sách truy cập, chia sẻ, retention, xóa và quy trình sự cố.
6. Lưu bằng chứng thiết kế và các kết quả kiểm thử phù hợp.

## 18. Kiểm tra và bằng chứng cho regulated data

Không đủ nếu catalog ghi “đã regulated” nhưng hệ thống vẫn cho phép xuất bản ghi ngoài mục đích. Một số bằng chứng vận hành:

| Điều cần chứng minh | Cách kiểm tra | Giới hạn của bằng chứng |
|---|---|---|
| Nguồn nghĩa vụ đã được xác minh | Hồ sơ pháp lý/hợp đồng, phiên bản, phạm vi, người duyệt | Không tự chứng minh cấu hình kỹ thuật tuân thủ |
| Dữ liệu đã được kiểm kê | Data catalog, schema và lineage | Có thể bỏ sót file xuất thủ công |
| Quyền truy cập đúng mục đích | IAM, test quyền đối tượng và tenant | Không thay thế review quyền đặc biệt |
| Chia sẻ tối thiểu | Schema, field allowlist, kiểm thử response | Không bảo đảm mọi middleware/log đều lọc đúng |
| Dữ liệu test an toàn | Nguồn giả lập, biến đổi, kiểm tra khả năng nhận diện | Băm tên không phải ẩn danh thực chất |
| Retention thực thi | Policy, job, backlog quá hạn và kết quả xóa | Job thành công chưa chứng minh mọi bản sao đã xóa |
| Backup phù hợp | Policy rotation, bảo vệ khóa, thử restore | Backup mã hóa chưa chứng minh trạng thái xóa |
| Bên nhận thực hiện nghĩa vụ | Điều kiện chia sẻ, xác nhận xử lý, kiểm tra theo cơ chế | Tắt API không tự xóa dữ liệu đã chuyển |
| Review thay đổi | Lịch sử version và ticket phê duyệt | Biên bản cần gắn với trạng thái deployed thực tế |

### 18.1. Bộ kiểm thử nên có

- Tài khoản không có quyền không truy cập được dữ liệu regulated bằng ID đoán được.
- API chỉ trả trường allowlist và không tự lộ cột mới sau schema migration.
- Export hàng loạt cần scope riêng, có giới hạn và audit.
- Request, exception, trace và DLQ không chứa secrets hoặc dữ liệu cá nhân dư.
- Báo cáo tổng hợp không cho suy ra thông tin từ nhóm nhỏ theo tiêu chí được duyệt.
- Bộ test đã đến hạn được xử lý cùng snapshot, file và log.
- Yêu cầu xóa được truyền đến cache, search, kho phân tích và bên nhận thuộc phạm vi.
- Restore từ backup không làm dữ liệu đã xóa quay lại luồng đang hoạt động.
- Thay đổi mục đích, vùng xử lý hoặc nhà thầu phụ kích hoạt rà soát nghĩa vụ.

## 19. Sai lầm phổ biến

| Sai lầm | Hậu quả | Cách làm phù hợp |
|---|---|---|
| Coi regulated là một mức độ nhạy cảm duy nhất | Không biết nghĩa vụ nào áp dụng và vì sao | Tách impact level và obligation tags |
| Dùng danh sách dữ liệu “nhạy cảm” của một luật cho mọi nơi | Phân loại sai phạm vi | Xác định luật, thực thể, hoạt động và khu vực |
| Gọi PCI DSS là luật của mọi quốc gia | Nhầm nguồn và tính chất nghĩa vụ | Phân biệt chuẩn ngành/hợp đồng với quy định pháp luật |
| Gán HIPAA cho mọi dữ liệu sức khỏe | Mở rộng phạm vi thiếu căn cứ | Xác minh covered entity/business associate |
| Chỉ gắn tag ở bảng nguồn | Log, export, backup và SaaS bị bỏ sót | Kiểm kê lineage và bản sao |
| Có mã hóa nên bỏ regulated tag | Dữ liệu gốc và khóa vẫn tồn tại | Giữ phân loại theo phạm vi và hậu quả |
| Masking trên UI nhưng API trả đầy đủ | Lộ dữ liệu qua trình duyệt và export | Giảm dữ liệu trước điểm chia sẻ |
| Lưu mọi dữ liệu “cho chắc tuân thủ” | Tăng phạm vi và thời gian phơi nhiễm | Retention theo căn cứ cụ thể, giảm trường |
| Xóa mọi hồ sơ ngay khi hết hợp đồng | Có thể mất phần bắt buộc bảo tồn | Tách mục đích, trường, nghĩa vụ và hold |
| Xóa DB rồi coi là xong | Dữ liệu còn trong cache, log, backup | Tracking, rotation và restore test |
| Copy production sang test | Mở rộng người có quyền truy cập | Dùng synthetic data, kiểm soát ngoại lệ |
| Tự đánh dấu compliant bằng YAML | Không có bằng chứng triển khai | Review, kiểm thử, audit và xác nhận độc lập |

## 20. Tình huống luyện tập

### Tình huống A — “Có email là PCI DSS?”

Một hệ thống gửi email xác nhận đơn và không lưu, xử lý hay truyền dữ liệu tài khoản thẻ. Người quản trị cho rằng mọi dữ liệu của khách mua hàng phải gắn tag PCI DSS.

**Câu hỏi:** Có thể kết luận như vậy không?

**Gợi ý:** Không chỉ dựa trên việc có khách hàng thanh toán. Cần xác định thành phần/môi trường có lưu, xử lý hoặc truyền dữ liệu tài khoản thẻ trong phạm vi và các quy tắc liên quan. Email khách có thể thuộc nghĩa vụ dữ liệu cá nhân khác nhưng không tự động trở thành cardholder data.

### Tình huống B — Ứng dụng sức khỏe và HIPAA

Một ứng dụng theo dõi thói quen ngủ có thông tin người dùng. Nhóm kỹ thuật gắn tag HIPAA vì dữ liệu “liên quan sức khỏe”.

**Câu hỏi:** Cần xác minh điều gì?

**Gợi ý:** Loại thực thể, quan hệ xử lý và hoạt động có nằm trong phạm vi covered entity hoặc business associate không. Dù HIPAA không áp dụng, dữ liệu vẫn có thể chịu luật riêng tư khác và cần phân loại theo tác động thực tế.

### Tình huống C — Regulated data xuất hiện trong log

API đặt hàng dùng middleware ghi toàn bộ payload khi lỗi. Một trường thông tin thuộc phạm vi điều kiện xử lý đặc thù xuất hiện trong log và bản backup log.

**Câu hỏi:** Chỉ che trường ở UI có đủ không?

**Gợi ý:** Không. Cần sửa nguồn phát log, đánh giá phạm vi đã ghi, gắn nhãn và kiểm soát kho log hiện có, xác định retention/backup và xử lý theo quy trình. Kiểm tra cả traces, alert, dashboard và export.

### Tình huống D — Dữ liệu giả danh chia sẻ đối tác

Bên phân tích nhận mã người dùng và lịch sử mua hàng, không có tên hoặc email. Đối tác có dữ liệu phụ có thể ánh xạ mã với người thật.

**Câu hỏi:** Có thể hạ nhãn ngay và chia sẻ không hạn chế không?

**Gợi ý:** Không. Đánh giá khả năng liên kết, ngữ cảnh người nhận, mục đích, nghĩa vụ đang áp dụng, trường cần thiết và retention ở đích. Giả danh không tự động làm dữ liệu vô danh.

### Tình huống E — Giữ dữ liệu thẻ để debug

Đội vận hành lưu CVV sau authorization vào log mã hóa vì nghĩ mã hóa giúp hợp lệ theo PCI DSS.

**Câu hỏi:** Cách làm có phù hợp yêu cầu PCI DSS trong phạm vi áp dụng không?

**Gợi ý:** Không. PCI DSS cấm lưu sensitive authentication data sau authorization, kể cả khi mã hóa, với các điều kiện tiêu chuẩn liên quan. Cần xử lý dữ liệu đã ghi theo quy trình và sửa nguồn để không tiếp tục lưu.

### Tình huống F — Retention có nhiều mục đích

Một hồ sơ chứa địa chỉ giao hàng, ghi chú riêng của khách và mã giao dịch cần đối soát theo nghĩa vụ đã được xác minh. Nhóm kỹ thuật muốn gán một TTL duy nhất rất dài cho cả bản ghi.

**Câu hỏi:** Nên làm gì?

**Gợi ý:** Tách trường và mục đích, chỉ giữ dữ liệu cần cho căn cứ còn hiệu lực, hạn chế quyền ở archive, xóa trường hết nhu cầu. Classification và regulated tags cần theo phần dữ liệu thực tế còn tồn tại.

### Tình huống G — Restore làm sống lại dữ liệu đã xóa

Sau khi yêu cầu xóa hợp lệ được xử lý, một bản backup cũ được restore và dữ liệu quay lại báo cáo hỗ trợ.

**Câu hỏi:** Thiếu kiểm soát gì?

**Gợi ý:** Thiếu xác nhận trạng thái xóa sau restore, đường đồng bộ downstream và đối chiếu retention. Cần bảo vệ bản restore, tái áp các yêu cầu xử lý và xác minh trước khi phục vụ dữ liệu.

## 21. Checklist triển khai regulated data

- [ ] Có định nghĩa nhất quán về regulated data trong tổ chức.
- [ ] Tách nhãn tác động C/I/A với danh sách tag nghĩa vụ.
- [ ] Có nguồn chính thức, phiên bản, phạm vi, lý do và người xác minh cho từng tag.
- [ ] Ghi mục đích, loại dữ liệu, chủ thể, bên tham gia và vai trò thực tế.
- [ ] Kiểm kê trường, database, API, queue, ETL, dashboard, export, log, backup và test.
- [ ] Biết Data owner, Data steward, Data custodian và đầu mối Legal/Privacy.
- [ ] Xác định biện pháp hạn chế thu thập và chia sẻ dữ liệu tối thiểu.
- [ ] Phân quyền theo role, record, client và tác vụ ở nơi cần thiết.
- [ ] Thực thi masking/redaction trước điểm chia sẻ nếu bên nhận không cần giá trị gốc.
- [ ] Có cơ chế bảo vệ khóa, dữ liệu lưu/truyền và quyền xuất.
- [ ] Gắn retention với mục đích, nghĩa vụ, trigger, hold và expiry action.
- [ ] Theo dõi xóa tới cache, search, log, file export, backup, test và bên nhận.
- [ ] Có kiểm thử restore, replay và sự kiện đến muộn.
- [ ] Có quy trình xét đối tác, subprocessors, vùng lưu và thay đổi mục đích.
- [ ] Có bằng chứng kiểm tra chính sách thực tế và rà soát theo thay đổi pháp luật.
- [ ] Không tự đặt trạng thái compliant khi chưa có đánh giá và chứng cứ cần thiết.

## 22. Tài liệu tham khảo và phạm vi sử dụng

Các nguồn sau là điểm bắt đầu để kiểm chứng phạm vi pháp lý/tiêu chuẩn. Khi triển khai, phải đối chiếu **văn bản hiện hành, điều kiện áp dụng, nghĩa vụ cụ thể và phiên bản được tổ chức yêu cầu**.

1. **Việt Nam:** [Luật Bảo vệ dữ liệu cá nhân số 91/2025/QH15, Cổng thông tin Chính phủ](https://vanban.chinhphu.vn/?classid=1&docid=214590&pageid=27160), ban hành 26/06/2025, có hiệu lực 01/01/2026.
2. **Việt Nam:** [Nghị định số 356/2025/NĐ-CP, Cổng thông tin Chính phủ](https://vanban.chinhphu.vn/?classid=1&docid=216387&pageid=27160), ban hành 31/12/2025, có hiệu lực 01/01/2026.
3. **Liên minh châu Âu:** [GDPR — Regulation (EU) 2016/679, EUR-Lex](https://eur-lex.europa.eu/eli/reg/2016/679/oj), đặc biệt các Điều 5, 6, 9, 28 và 32 khi thuộc phạm vi áp dụng.
4. **Hoa Kỳ:** [HHS — Covered Entities and Business Associates](https://www.hhs.gov/hipaa/for-professionals/covered-entities/index.html), giúp xác định phạm vi chủ thể của HIPAA.
5. **Ngành thẻ:** [PCI Security Standards Council — FAQ về thời hạn lưu cardholder data](https://www.pcisecuritystandards.org/faqs/1318/), về retention và disposal.
6. **Ngành thẻ:** [PCI Security Standards Council — FAQ về sensitive authentication data trước/sau authorization](https://www.pcisecuritystandards.org/faqs/1154/), về giới hạn lưu thông tin xác thực thẻ.

Các liên kết và ví dụ mang tính giáo dục, không thay cho kết luận pháp lý hoặc đánh giá tuân thủ theo chương trình chính thức. Một tên luật, tag hoặc mã tiêu chuẩn trong catalog phải dẫn đến **quyết định được thẩm định, biện pháp được thực thi và bằng chứng kiểm chứng được**.

---

**Điểm cần ghi nhớ:** **Regulated data** là thuộc tính về **phạm vi nghĩa vụ áp dụng đối với dữ liệu và hoạt động xử lý**, cần quản trị song song với mức tác động bí mật, toàn vẹn và sẵn sàng. Muốn kiểm soát tốt, phải xác định rõ nguồn quy định, mục đích, vai trò, trường dữ liệu, hệ thống/bên nhận và vòng đời, sau đó chuyển kết luận thành giới hạn thu thập, masking, quyền truy cập, chia sẻ, retention, xóa và bảo vệ log, backup, test. Không có một nhãn “regulated” duy nhất hay một số ngày lưu cố định có thể thay thế việc đánh giá trong ngữ cảnh.
