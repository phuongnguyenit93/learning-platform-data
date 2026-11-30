# Quản lý phiên bản chính sách

## 1. Mục tiêu học tập

Sau bài học này, bạn có thể:

1. Giải thích vì sao **quản lý phiên bản chính sách (policy version management)** là một phần thiết yếu của quản trị quyền riêng tư, không chỉ là thao tác sửa một trang văn bản.
2. Phân biệt **chính sách nội bộ, thông báo quyền riêng tư công khai, văn bản đồng ý, quy tắc kỹ thuật, lịch lưu giữ, tài liệu nhà cung cấp và bản ghi bằng chứng** để quản lý phiên bản đúng đối tượng.
3. Thiết kế vòng đời **đề xuất → đánh giá → phê duyệt → công bố → triển khai → kiểm chứng → giám sát → thay thế/lưu trữ** cho mỗi thay đổi.
4. Phân biệt **số phiên bản, ngày phê duyệt, ngày công bố, ngày hiệu lực, thời điểm người dùng thấy nội dung và phiên bản chính sách thực thi**.
5. Xây dựng cơ chế lưu **lịch sử không bị ghi đè, bằng chứng thông báo/đồng ý khi áp dụng, phiên bản theo khu vực/ngôn ngữ và truy xuất chính sách tại thời điểm quá khứ**.
6. Đồng bộ những thay đổi về **mục đích, quyền truy cập, bên nhận, lưu giữ, xóa, hạn chế xử lý và dữ liệu dùng cho AI** tới quy trình và hệ thống thật.
7. Kiểm thử phát hành, thay đổi khẩn cấp, rollback, tương thích ngược và phát hiện **policy drift**: văn bản nói một điều nhưng hệ thống vẫn làm điều khác.
8. Phân công trách nhiệm giữa product, privacy/legal, DPO, security, data governance, engineering, vendor management và lãnh đạo theo nguyên tắc **Privacy by Design**.

> **Ý chính:** Một chính sách quyền riêng tư chỉ có giá trị vận hành khi tổ chức biết **phiên bản nào được duyệt, có hiệu lực khi nào, áp dụng cho ai và hoạt động nào, đã được công bố ra sao, hệ thống nào thực thi, và bằng chứng nào chứng minh điều đó**. “Đã cập nhật trang chính sách” không đồng nghĩa đã thay đổi việc xử lý dữ liệu.

**Lưu ý pháp lý:** Bài học tập trung vào thiết kế hệ thống và quản trị. Quy định về nội dung thông báo, căn cứ xử lý, đồng ý, quyền của chủ thể, thời hạn, lưu trữ bằng chứng hoặc thông báo khi thay đổi **tùy hệ thống pháp luật và bối cảnh**. Một số ví dụ nhắc tới GDPR để giải thích khái niệm; không được mặc định mọi yêu cầu của GDPR áp dụng nguyên vẹn tại Việt Nam. Tổ chức cần thẩm định văn bản hiện hành theo khu vực, vai trò xử lý, ngành và loại dữ liệu trước khi chốt quy tắc.

## 2. “Quản lý phiên bản chính sách” thực sự là gì?

**Quản lý phiên bản chính sách** là quá trình kiểm soát sự hình thành, thay đổi, phê duyệt, thời điểm hiệu lực, phạm vi áp dụng, công bố, triển khai, lưu trữ và truy vết **các quy tắc và cam kết điều chỉnh việc xử lý dữ liệu**.

Nó cần trả lời đồng thời:

- **Chính sách nào?** Thông báo công khai, quy trình nội bộ hay quy tắc kỹ thuật?
- **Nội dung nào thay đổi?** Mục đích, loại dữ liệu, bên nhận, thời hạn, quyền, lựa chọn hay trách nhiệm?
- **Phiên bản nào?** Có mã và lịch sử rõ, không ghi đè bản cũ.
- **Áp dụng từ lúc nào và cho ai?** Theo loại người dùng, vùng pháp lý, sản phẩm, kênh, loại dữ liệu và thời gian.
- **Ai đã đánh giá/phê duyệt?** Có thể truy vết trách nhiệm.
- **Người bị ảnh hưởng được thông tin ra sao?** Có bằng chứng phù hợp khi pháp luật yêu cầu.
- **Các hệ thống thực thi phiên bản nào?** SDK, API, data pipeline, AI, retention, đối tác.
- **Nếu có lỗi thì xử lý thế nào?** Ngừng phát hành, rollback, khắc phục, thông báo và kiểm chứng.

### 2.1. Một ví dụ điển hình

Nền tảng học tập đang thu tiến độ để hiển thị bài cần hoàn thành. Nhóm sản phẩm muốn bổ sung sử dụng tiến độ cho **đánh giá khả năng bỏ học bằng AI**.

Nếu chỉ sửa câu “chúng tôi có thể phân tích dữ liệu để cải thiện dịch vụ” trong trang quyền riêng tư rồi bật pipeline AI, tổ chức chưa chứng minh được:

1. Mục đích mới đã được đánh giá về tính cần thiết và điều kiện pháp lý.
2. Dữ liệu đầu vào, đầu ra dự đoán, thời hạn và bên nhận được xác định.
3. Người học đã được cung cấp thông tin phù hợp.
4. Lựa chọn hoặc đồng ý nếu cần được thực hiện theo điều kiện áp dụng.
5. Quyền hạn chế/chỉnh sửa/xóa có thể tác động tới dữ liệu dẫn xuất.
6. Pipeline chỉ bật khi điều kiện cho **đúng mục đích** đã đáp ứng.

**Versioning tốt** liên kết thay đổi chính sách với thay đổi sản phẩm và bằng chứng; nó không dùng một câu chữ mới để hợp thức hóa hoạt động cũ hoặc mục đích chưa đủ điều kiện.

## 3. Những loại “chính sách” cần phân biệt

Từ *policy* thường bị dùng cho nhiều đối tượng khác nhau. Chúng liên quan nhưng **không nên được thay thế hoặc phiên bản hóa như cùng một file**.

| Loại tài liệu/quy tắc | Đối tượng sử dụng | Ví dụ thay đổi | Bằng chứng cần liên kết |
| --- | --- | --- | --- |
| **Thông báo quyền riêng tư (privacy notice)** | Cá nhân có dữ liệu | Bổ sung thông tin về loại bên nhận hoặc mục đích | Bản công bố, phạm vi, thời điểm hiển thị/thông báo |
| **Chính sách bảo vệ dữ liệu nội bộ** | Nhân viên/bộ phận | Yêu cầu đánh giá trước khi chia sẻ cho vendor | Phiên bản được duyệt, phổ biến và đào tạo |
| **Danh mục mục đích xử lý** | Product, privacy, hệ thống | Thêm mục đích phân tích đã thẩm định | Đánh giá căn cứ/điều kiện và owner |
| **Chính sách đồng ý/lựa chọn** | Product, consent service | Thay đổi lựa chọn theo mục đích | Văn bản hiển thị, trạng thái lựa chọn, bằng chứng sự kiện |
| **Chính sách truy cập theo mục đích** | IAM, API, data/ML | Giáo viên chỉ đọc tiến độ của lớp phụ trách | Policy code, test, deploy và audit |
| **Lịch lưu giữ/xóa** | Data governance, engineering | Rút ngắn thời hạn giữ sự kiện phân tích | Data inventory, job, xác nhận dọn dữ liệu |
| **Quy trình quyền chủ thể** | Bộ phận hỗ trợ/privacy | Bổ sung luồng hạn chế xử lý | SOP, đào tạo, ticket và xác nhận downstream |
| **Quy trình ứng phó sự cố** | Security/legal/privacy | Đổi đầu mối và điều kiện escalation | Diễn tập, phiên bản runbook |
| **Điều khoản với vendor / DPA** | Procurement, legal, đối tác | Bổ sung nhà thầu phụ hoặc mục đích | Hợp đồng hiệu lực, thông báo thay đổi, data flow |
| **DPIA/PIA và hồ sơ đánh giá** | Quản trị rủi ro | Đánh giá lại sau khi tích hợp AI | Bản đánh giá, rủi ro, quyết định và biện pháp |
| **Bản ghi hoạt động xử lý** | Quản trị/tuân thủ | Thêm nguồn dữ liệu hoặc nơi lưu | Data map, chủ sở hữu, lịch sử thay đổi |

**Điểm quan trọng:** Thay đổi **privacy notice** không tự thay đổi **consent**, không tự cập nhật **retention job**, và không tự sửa **quyền của một nhà cung cấp**. Các đối tượng này cần có liên kết và người chịu trách nhiệm riêng.

## 4. Chính sách nội bộ và thông báo công khai không đồng nhất

### 4.1. Chính sách nội bộ

Chính sách nội bộ xác định **quy tắc và trách nhiệm tổ chức**. Ví dụ:

- Bất kỳ mục đích mới nào cũng phải có owner và đánh giá điều kiện xử lý.
- Quyền truy cập dữ liệu nhạy cảm phải giới hạn theo nhiệm vụ.
- Không đưa dữ liệu sản xuất vào công cụ AI chưa được đánh giá.
- Nhà cung cấp phải được kiểm tra về khả năng xử lý yêu cầu xóa.
- Dữ liệu đến hạn phải được xóa/giảm định danh theo lịch đã duyệt.

Việc phổ biến tài liệu nội bộ có thể yêu cầu nhân viên hoàn thành đào tạo hoặc xác nhận đã đọc theo chính sách của tổ chức, nhưng **xác nhận của nhân viên không thay cho việc kiểm soát hệ thống**.

### 4.2. Thông báo quyền riêng tư công khai

Thông báo công khai mô tả cho cá nhân **cách dữ liệu của họ được xử lý** ở mức chi tiết và hình thức được pháp luật áp dụng yêu cầu. Nó cần phản ánh tình hình thực tế; không nên dùng để mở một quyền xử lý mới chỉ bằng cách thêm câu chữ quá rộng.

### 4.3. Văn bản đồng ý là đối tượng khác

Khi một xử lý dựa vào đồng ý, **nội dung lời đề nghị đồng ý**, mục đích, lựa chọn, thời điểm và bằng chứng cá nhân đã thực hiện hành động là một phần lịch sử cần quản lý riêng.

Người dùng bấm “Đồng ý” với phiên bản A **không mặc nhiên đồng ý** với mục đích mới xuất hiện trong phiên bản B. Ngược lại, **mỗi lần sửa lỗi chính tả hoặc bố cục** cũng không tự động có nghĩa phải thu lại sự đồng ý. Phải đánh giá sự thay đổi về bản chất, điều kiện luật và phạm vi lựa chọn.

## 5. Vì sao quản lý phiên bản là yêu cầu quản trị thực chất?

### 5.1. Tái dựng lời cam kết tại một thời điểm

Khi một người hỏi “Ngày tôi đăng ký, công ty thông báo điều gì về việc dùng điểm học tập?”, tổ chức cần có thể xác định **bản thông báo và nội dung lựa chọn đúng thời điểm đó**, không chỉ bản trang web đang hiển thị hôm nay.

### 5.2. Ngăn trôi lệch giữa văn bản và phần mềm

Nếu chính sách mới ghi “không chia sẻ mã thiết bị cho SDK phân tích” nhưng thư viện vẫn gửi mã này, hệ thống có **policy drift**. Version control giúp định danh thay đổi kỳ vọng, nhưng chỉ có kiểm thử luồng thật mới phát hiện chênh lệch.

### 5.3. Tránh cập nhật âm thầm làm thay đổi quyền của cá nhân

Thay đổi một đoạn về mục đích hoặc bên nhận có thể ảnh hưởng đáng kể tới kỳ vọng và quyền. Cần đánh giá việc thông tin, lựa chọn hoặc thủ tục bổ sung **trước khi mở rộng xử lý**, trong phạm vi pháp luật áp dụng.

### 5.4. Tăng năng lực xử lý sự cố và kiểm toán

Khi một sự cố xảy ra, đội ứng cứu cần biết:

- Quy tắc nào đang có hiệu lực.
- Cấu hình thực tế dùng phiên bản nào.
- Ai phê duyệt thay đổi và triển khai lúc nào.
- Những người dùng/luồng dữ liệu bị ảnh hưởng.
- Có thể tắt tính năng hoặc khôi phục cấu hình an toàn không.

### 5.5. Bảo đảm việc xóa và lưu giữ có lịch sử

Nếu lịch giữ dữ liệu chuyển từ một thời hạn sang thời hạn khác, cần biết **dữ liệu nào chịu quy tắc mới**, cách xử lý dữ liệu cũ và các nghĩa vụ khác còn hiệu lực. Một thay đổi trên bảng tài liệu không tự xóa dữ liệu đã lưu quá hạn.

## 6. Từ vựng cốt lõi: không chỉ có “v1” và “v2”

| Thuật ngữ | Ý nghĩa | Sai lầm thường gặp |
| --- | --- | --- |
| **Policy ID** | Định danh một chính sách/nhóm quy tắc ổn định | Dùng tên file có thể đổi như mã duy nhất |
| **Revision** | Bản sửa trong quá trình soạn hoặc sau khi phát hành | Đồng nhất mọi revision với bản có hiệu lực |
| **Version** | Bản được định danh, có nội dung đóng băng | Ghi đè nội dung v1 nhưng vẫn giữ nhãn v1 |
| **Draft** | Đang soạn, chưa có hiệu lực | Dùng bản nháp để điều khiển production |
| **Review / approved** | Đang thẩm định / đã phê duyệt | Cho rằng được duyệt đồng nghĩa đã công bố và triển khai |
| **Published** | Bản được công bố tới phạm vi liên quan | Công bố trước nhưng hệ thống đã thực thi sau hoặc ngược lại |
| **Effective** | Thời điểm quy tắc có hiệu lực theo đánh giá áp dụng | Coi ngày chỉnh file là ngày hiệu lực |
| **Retired / superseded** | Được thay thế đối với phạm vi tương ứng | Xóa mất bản cũ nên không thể tái dựng lịch sử |
| **Archived** | Lưu bản lịch sử có kiểm soát | Mở bản lưu trữ như thể là chính sách hiện hành |
| **Applicable scope** | Khu vực, sản phẩm, chủ thể, mục đích, dữ liệu bị chi phối | Một phiên bản toàn cầu mặc định phù hợp mọi nơi |
| **Enforced version** | Phiên bản đang được hệ thống thực thi | Tin rằng số trên website luôn bằng số trong dịch vụ |
| **Evidence / attestation** | Bằng chứng thông báo, lựa chọn, phê duyệt hoặc kiểm chứng | Một checkbox “đã thông báo” không có thời điểm và nội dung |

### 6.1. Một chính sách có thể “được duyệt” nhưng chưa “có hiệu lực”

Ví dụ:
- Ngày 1/12: legal và privacy phê duyệt bản `3.0`.
- Ngày 3/12: thông báo bản mới được công bố cho nhóm người dùng liên quan.
- Ngày 10/12: những thay đổi đủ điều kiện mới được áp dụng trong hệ thống theo mốc hiệu lực được phê duyệt.
- Trong khoảng 3–10/12: phải biết chính xác **quy tắc nào tiếp tục áp dụng**, không thể dựa vào số lớn nhất.

Không nên đặt `latest_version` đồng nghĩa `effective_version` trong mọi trường hợp.

### 6.2. Một bản được thay thế vẫn có giá trị lịch sử

Không xóa bản thông báo cũ chỉ vì không còn hiện trên trang chính. Những bản cũ có thể cần để giải thích **tại thời điểm một hoạt động diễn ra, cá nhân được thông tin gì**, theo mục đích và thời hạn giữ bằng chứng phù hợp.

## 7. Mô hình gói chính sách và các quan hệ phụ thuộc

Thay vì quản lý một file khổng lồ, có thể xây một **policy package** theo chức năng.

```mermaid
flowchart TD
    A["Policy package release"] --> B["Thông báo quyền riêng tư"]
    A --> C["Purpose registry và cơ sở xử lý"]
    A --> D["Quy tắc consent / lựa chọn"]
    A --> E["Retention và deletion schedule"]
    A --> F["Access-control rules"]
    A --> G["Vendor / subprocessor mapping"]
    A --> H["Rights handling SOP"]
    C --> I["Pipeline / API / AI deployment"]
    D --> I
    E --> I
    F --> I
    G --> I
    B --> J["Công bố / thông tin cho cá nhân"]
    I --> K["Kiểm thử và bằng chứng thực thi"]
    J --> K
```

**Policy package release** là một khái niệm quản trị để **khóa những phiên bản liên quan** tại một lần thay đổi. Nó không yêu cầu mọi tài liệu phải tăng số phiên bản cùng lúc.

Ví dụ gói `PRIVACY-RELEASE-2026-12-A` có thể tham chiếu:
- Privacy notice: `4.1`.
- Purpose registry: `8`.
- Consent copy: `2.3`.
- Retention policy: `5.0`.
- Vendor registry: `12`.
- Access policy: `7.2`.

Nếu chỉ privacy notice sửa lỗi hiển thị, không nhất thiết phải phát hành lại mọi policy kỹ thuật. Nhưng **quan hệ phụ thuộc phải được đánh giá và ghi rõ**.

## 8. Vòng đời quản lý phiên bản từ đề xuất tới lưu trữ

```mermaid
flowchart TD
    A["Trigger: luật, sản phẩm, dữ liệu, vendor, sự cố"] --> B["Tạo đề xuất và bản nháp"]
    B --> C["Phân loại thay đổi và lập data flow"]
    C --> D["Đánh giá quyền, mục đích, tác động, điều kiện pháp lý"]
    D --> E{"Cần sửa hoặc bổ sung đánh giá?"}
    E -- "Có" --> B
    E -- "Không" --> F["Review chuyên môn và phê duyệt có thẩm quyền"]
    F --> G["Đóng băng nội dung và phiên bản"]
    G --> H["Lập kế hoạch công bố, hiệu lực và rollout"]
    H --> I["Kiểm thử trước production và thông báo khi áp dụng"]
    I --> J["Triển khai đồng bộ văn bản + hệ thống"]
    J --> K["Đối soát, theo dõi drift và quyền cá nhân"]
    K --> L{"Có lỗi hoặc thay đổi đáng kể?"}
    L -- "Có" --> M["Ngừng luồng / sửa hoặc rollback có kiểm soát"]
    M --> C
    L -- "Không" --> N["Lưu bản lịch sử, lên lịch rà soát"]
    N --> A
```

### 8.1. Mỗi cổng phải có điều kiện đầu ra

- **Draft:** Có tác giả, lý do, phạm vi, so sánh thay đổi.
- **Review:** Có đánh giá của các bên chịu trách nhiệm, đặc biệt khi dữ liệu nhạy cảm hoặc mục đích mới.
- **Approved:** Có quyết định đúng thẩm quyền; phiên bản không còn bị sửa âm thầm.
- **Ready:** Có kiểm thử, lịch hiệu lực, kế hoạch thông báo và rollback khi thích hợp.
- **Released:** Có bằng chứng công bố, cấu hình vận hành và phạm vi được bật.
- **Verified:** Có đối soát hoạt động thực tế, không chỉ thông báo “deploy succeeded”.
- **Archived:** Có bản lịch sử và metadata truy vấn trong thời hạn phù hợp.

### 8.2. Không cho phát hành một chiều

Nếu một bản đã công bố nhưng hệ thống kỹ thuật chưa sẵn sàng, phải có cơ chế **điều phối/giảm chức năng** để không tuyên bố sai. Nếu hệ thống bật trước khi hoạt động đủ điều kiện, cần ngăn luồng ngay và đánh giá hậu quả đã phát sinh.

## 9. Những thay đổi nào cần tạo phiên bản mới?

Không chỉ khi luật thay đổi. Những sự kiện thường phải đưa vào quy trình:

1. **Mục đích xử lý** mới, thay đổi hoặc bị dừng.
2. Thêm/bớt **loại dữ liệu** hoặc nguồn thu, kể cả dữ liệu dẫn xuất.
3. Bổ sung **AI, profiling hoặc quyết định tự động**.
4. Thêm bên nhận hoặc thay đổi khả năng sử dụng lại dữ liệu của vendor.
5. Chuyển dữ liệu sang nơi lưu/truy cập hoặc subprocessor khác.
6. Thay đổi **thời hạn lưu**, xóa hoặc quy trình archive.
7. Thay đổi **quyền của chủ thể, cách liên hệ hoặc quy trình thực thi**.
8. Thay đổi cơ chế **đồng ý/lựa chọn**, văn bản hoặc mục đích.
9. Sửa điều khoản **bảo vệ trẻ em, dữ liệu nhạy cảm** hoặc nhóm dễ bị tổn thương.
10. Phát hiện văn bản hiện tại mô tả sai hoạt động thực tế.
11. Thay đổi nghĩa vụ theo luật áp dụng hoặc yêu cầu của cơ quan có thẩm quyền.
12. Sự cố làm phát lộ thiếu sót, cần cập nhật chính sách và kiểm soát.
13. Chỉnh sửa **ngôn ngữ, hình thức, khả năng truy cập** mà không đổi nghĩa.
14. Thay đổi **đầu mối liên hệ, đơn vị pháp lý hoặc tên dịch vụ**.

**Không phải tất cả đều cần cùng cách thông báo hoặc cùng cơ chế cấp lại sự đồng ý.** Mức ảnh hưởng và điều kiện phải được đánh giá theo từng trường hợp.

## 10. Phân loại mức độ thay đổi theo bản chất

Có thể dùng bốn nhóm **quản trị nội bộ**, không coi là phân loại pháp luật cứng:

| Nhóm | Ví dụ | Hướng xử lý |
| --- | --- | --- |
| **Editorial** | Chính tả, liên kết, dễ đọc hơn nhưng không đổi nội dung thực chất | Peer review, lưu diff, kiểm tra bản dịch |
| **Clarification** | Làm rõ bên nhận đã có, mô tả chính xác cách xử lý | Đánh giá có thay đổi thông tin trọng yếu hay không |
| **Operational** | Đổi đầu mối quyền cá nhân, quy trình nội bộ, kiểm soát mới | Kiểm tra các hệ thống và trách nhiệm liên quan |
| **Material** | Mục đích mới, loại dữ liệu mới, vendor dùng lại, retention tăng, AI ảnh hưởng cá nhân | Thẩm định sâu, có thể cần thông tin/đồng ý/thủ tục khác trước thực thi |

### 10.1. Không xác định “material” chỉ bằng số dòng đổi

Một sửa đổi ngắn như “có thể dùng điểm học tập để nhắm quảng cáo” có tác động lớn hơn việc viết lại hàng chục đoạn nhằm tăng khả năng đọc.

**So sánh phải đặt trên hành vi xử lý và tác động tới cá nhân**, không chỉ độ dài văn bản hoặc cách đánh số.

### 10.2. Thay đổi câu chữ có thể chỉ là dấu hiệu của một xử lý đã diễn ra sai

Nếu đội kiểm tra phát hiện SDK thực tế thu vị trí từ lâu nhưng notice chưa đề cập, không được đơn giản đánh dấu “clarification” rồi tiếp tục như chưa có gì. Cần đánh giá **lịch sử hoạt động, phạm vi ảnh hưởng, nghĩa vụ và biện pháp khắc phục**, có thể gồm xử lý sự cố privacy.

## 11. Quy trình đánh giá tác động của mỗi thay đổi

Một **change request** nên trả lời:

- **Lý do:** Yêu cầu luật, chức năng, lỗi hay cải thiện trải nghiệm?
- **Trước/sau:** Mô tả xử lý hiện tại và dự kiến bằng ngôn ngữ cụ thể.
- **Phạm vi:** Sản phẩm, nhóm người, khu vực, bản dữ liệu, kênh và khoảng thời gian.
- **Mục đích:** Thay đổi mới có tương thích mục đích ban đầu không?
- **Tính cần thiết:** Có thể không thu hoặc giảm dữ liệu/bên nhận không?
- **Điều kiện xử lý:** Căn cứ pháp lý, consent khi áp dụng, các ngoại lệ và quyền.
- **Minh bạch:** Thông báo cần thay đổi những gì, người dùng phải nhận thế nào?
- **Hệ thống:** API, SDK, warehouse, ML, cache, queue, search, backup, vendor.
- **Retention:** Dữ liệu mới và cũ chịu lịch nào?
- **Rủi ro:** Tác động trực tiếp/gián tiếp với cá nhân; có cần PIA/DPIA không?
- **Thực thi:** Policy code, migration, test, owner, rollback/kill switch.
- **Bằng chứng:** Cần lưu các sự kiện/phê duyệt/kiểm chứng nào?

### 11.1. Ma trận impact mapping

| Thành phần thay đổi | Đầu ra thường cần |
| --- | --- |
| Privacy notice | Bản nội dung, bản dịch, phạm vi áp dụng |
| Consent | Lựa chọn đúng mục đích, bằng chứng, xử lý bản ghi trước đó |
| Purpose registry | Mã mục đích, mô tả, căn cứ tham chiếu, owner |
| API/access policy | Quyền thao tác/bản ghi/trường, deny tests |
| SDK | Điều kiện khởi tạo, payload allowlist, kiểm tra traffic |
| Analytics/AI | Mục đích huấn luyện/suy luận, nguồn, đầu ra dẫn xuất |
| Vendor | Phạm vi dữ liệu, nơi xử lý, subprocessor, điều khoản |
| Retention | Lịch giữ/xóa, migration và backup |
| DSAR/rights | Khả năng tiếp nhận, thực thi và phản hồi với dữ liệu mới |
| Incident response | Phân loại lỗi, giám sát và kênh escalation |

Không nên đóng change request chỉ với dấu tick “privacy reviewed” mà thiếu **các đầu ra cần cập nhật thực tế**.

## 12. Phiên bản là mã định danh, không phải kết luận pháp lý

### 12.1. Cách đặt phiên bản

Các nhóm có thể dùng:
- `2026.12` theo đợt phát hành.
- `4.2.1` theo ba mức thay đổi.
- `privacy-notice-2026-12-10-en` cho biến thể ngôn ngữ.
- `POLICY-ACCESS-v18` cho quy tắc kỹ thuật.
- Commit hash hoặc immutable artifact ID để nhận diện nội dung chính xác.

Không có một chuẩn phiên bản chung bắt buộc cho mọi privacy policy.

### 12.2. Mượn Semantic Versioning một cách có giới hạn

Có thể quy ước:
- **Major:** thay đổi phạm vi/mục đích đáng kể.
- **Minor:** bổ sung quy trình/điều kiện không nhất thiết làm đổi nền tảng.
- **Patch:** sửa câu chữ không đổi nghĩa.

Tuy nhiên, **major/minor/patch không quyết định có cần thông báo, thu lại đồng ý hay thực hiện DPIA**. Điều đó phụ thuộc bản chất thay đổi và điều kiện pháp lý. Một bản `4.2.1` đôi khi vẫn tác động tới quyền nếu cách phân loại ban đầu sai.

### 12.3. Bản giống số nhưng khác nội dung là lỗi nghiêm trọng

Không nên sửa nội dung một bản `v3.0` đang có hiệu lực rồi tiếp tục gọi là `v3.0`. Nó phá khả năng trả lời “người dùng đã thấy bản nào?” và khiến hash hoặc bằng chứng phê duyệt vô nghĩa.

Khi cần đính chính, phát hành **revision/erratum có ID mới** và liên kết bản trước.

## 13. Thời gian của chính sách: ít nhất bốn mốc khác nhau

Một hệ thống quản trị tốt có thể lưu:

| Mốc | Ý nghĩa |
| --- | --- |
| `created_at` | Tạo bản nháp |
| `approved_at` | Được duyệt về nội dung/phạm vi |
| `published_at` | Được công bố ở kênh xác định |
| `effective_from` | Quy tắc bắt đầu có hiệu lực cho phạm vi được xác định |
| `effective_to` | Mốc hết hiệu lực hoặc được thay thế, nếu có |
| `deployed_at` | Hệ thống bắt đầu chạy bản policy/config |
| `verified_at` | Kiểm chứng các hệ thống liên quan đã hoạt động đúng |
| `viewed_at` | Cá nhân được ghi nhận đã mở/xem bản nếu có chứng cứ phù hợp |
| `notified_at` | Thông báo được gửi/phát hành theo kênh |
| `acknowledged_at` | Cá nhân xác nhận nhận/đọc nếu cơ chế đó có |
| `consent_action_at` | Cá nhân thực hiện hành vi đồng ý/rút lại nếu áp dụng |
| `recorded_at` | Sự kiện được lưu vào hệ thống bằng chứng |

### 13.1. Không đồng nhất “đã gửi” với “đã đọc”

`notified_at` chứng minh có hoạt động thông báo theo kênh, **không tự chứng minh** người nhận đã đọc, hiểu hoặc đồng ý. `acknowledged_at` cũng không tự tương đương **consent hợp lệ cho mục đích mới**.

### 13.2. Hai chiều thời gian trong bản ghi

Một kỹ thuật quản trị gọi là **bitemporal modeling** phân biệt:
- **Thời gian hiệu lực (valid/effective time):** Quy tắc được xem là áp dụng cho hoạt động trong khoảng nào.
- **Thời gian ghi nhận (transaction/record time):** Hệ thống biết hoặc ghi thay đổi lúc nào.

Ví dụ ngày 12/12 mới phát hiện một cấu hình đã sai kể từ 10/12. Không nên bí mật ghi đè lịch sử thành “đã đúng từ 10/12”. Phải lưu **phát hiện, sửa, hiệu lực mới và sự kiện đã xảy ra** để có thể điều tra.

### 13.3. Kỹ thuật sử dụng mốc chuẩn

- Dùng timestamp có timezone rõ, ví dụ UTC ISO 8601.
- Mốc hiệu lực **do hệ thống có thẩm quyền xác lập**, không tin đồng hồ trình duyệt.
- Định nghĩa quy tắc khoảng thời gian rõ, ví dụ `[effective_from, effective_to)`.
- Quản lý trạng thái thay thế để không có hai chính sách mâu thuẫn cùng hiệu lực trong cùng phạm vi.
- Kiểm thử khi người dùng đang ở múi giờ khác, job batch trễ hoặc event đến sai thứ tự.

## 14. Phạm vi áp dụng: cùng lúc có thể nhiều phiên bản hợp lệ

Một chính sách có thể khác theo **quốc gia/vùng áp dụng, sản phẩm, nhóm chủ thể, mục đích, pháp nhân hoặc kênh**.

Ví dụ:
- Bản thông báo dành cho học viên ở khu vực A.
- Phần thông tin bổ sung về xử lý dữ liệu trẻ em.
- Quy trình nội bộ dành cho nhân viên.
- Bản mới có hiệu lực với một mục đích từ 10/12, trong khi hoạt động khác vẫn theo bộ quy tắc chưa đổi.

### 14.1. Định nghĩa scope rõ, không chỉ “global”

Một scope có thể gồm:

```yaml
scope:
  product: learning_platform
  audience: learners
  jurisdiction_profile: reviewed_profile_A
  processing_purpose: optional_course_analytics
  language: vi
  channel: web_app
```

Ví dụ chỉ cho thấy mô hình, không chỉ ra nghĩa vụ pháp luật cụ thể của khu vực A.

### 14.2. Xử lý chồng lấn chính sách

Khi một người dùng thuộc nhiều phạm vi, phải xác định **quy tắc ưu tiên dựa trên đánh giá pháp lý và nghiệp vụ có thẩm quyền**. Không nên mặc định “phiên bản số lớn nhất thắng” hoặc tự chọn quy tắc ít hạn chế nhất.

### 14.3. Đổi khu vực hoặc pháp nhân

Nếu doanh nghiệp triển khai tại khu vực mới, không nên sao chép nguyên notice cũ, đổi tên nước rồi coi điều kiện xử lý tương đương. Cần thẩm định điều khoản áp dụng, vai trò, quyền chủ thể và khả năng thực thi trong sản phẩm.

## 15. Quản lý phiên bản nhiều ngôn ngữ

### 15.1. “Cùng nghĩa” quan trọng hơn chỉ cùng số

Một văn bản tiếng Việt, tiếng Anh và ngôn ngữ khác có thể cùng thuộc **cùng một bản chính sách logic**, nhưng cần xác định bản dịch có thực sự phản ánh đúng:
- Mục đích.
- Loại dữ liệu.
- Bên nhận.
- Quyền và lựa chọn.
- Thời hạn/tiêu chí lưu.
- Kênh liên hệ.
- Ngôn ngữ dễ hiểu cho nhóm người dùng.

Không nên công bố bản tiếng Anh đã có mục đích AI mới trong khi bản tiếng Việt còn mô tả cũ, rồi cho người dùng Việt Nam chịu điều kiện của bản họ chưa nhận được.

### 15.2. Bản logic và bản ngôn ngữ

Có thể quản lý:
- `logical_policy_version`: bản nội dung đã được thẩm định.
- `locale_artifact_version`: bản dịch cụ thể.
- `translation_status`: draft/reviewed/approved.
- `content_hash`: dấu vết nguyên vẹn của văn bản ngôn ngữ đó.
- `effective_scope`: người dùng/kênh chịu phạm vi.
- `canonical_reference`: bản gốc để đối chiếu khi cần.

### 15.3. Không dùng dịch máy chưa kiểm tra cho thay đổi quan trọng

Một cách dịch sai “may” thành “will”, “if” thành “always” hoặc nhầm “được chọn” thành “bắt buộc” có thể làm sai quyền của người dùng. Những thay đổi ảnh hưởng căn cứ, quyền và lựa chọn cần **review ngôn ngữ và pháp lý** thích hợp trước khi công bố.

## 16. Chính sách mới có áp dụng hồi tố không?

### 16.1. Tránh suy luận “đổi notice hôm nay hợp thức hóa hôm qua”

Nếu một nhà cung cấp đã dùng dữ liệu vào mục đích chưa được đánh giá từ tháng trước, việc hôm nay viết thêm mục đích đó trong notice **không tự biến hoạt động quá khứ thành phù hợp**.

Cần:
1. Xác định hoạt động đã xảy ra, số người và dữ liệu bị ảnh hưởng.
2. Đánh giá điều kiện pháp lý và nghĩa vụ thực tế tại thời điểm xử lý.
3. Ngăn hoặc điều chỉnh những hoạt động không phù hợp đang tiếp tục.
4. Xem xét thông tin/khắc phục/sự cố hoặc quyền chủ thể khi cần.
5. Lưu hồ sơ về thay đổi, không viết lại lịch sử.

### 16.2. Dữ liệu cũ không tự được dùng cho mục đích mới

Thay đổi chính sách có thể áp dụng cho dữ liệu đã thu trước đây **chỉ khi có cơ sở và điều kiện xử lý phù hợp**. Không thể kết luận phổ quát là “được” hoặc “không được” chỉ từ ngày thu. Cần đánh giá mục đích, tính tương thích, minh bạch, lựa chọn, loại dữ liệu và những giới hạn luật định.

### 16.3. Chính sách retention thay đổi cũng cần xử lý lịch sử

Nếu quy tắc lưu giữ được rút ngắn, có thể phải rà soát **dữ liệu cũ đã vượt tiêu chí mới** và cách xóa/giảm định danh trong phạm vi áp dụng.

Nếu quy tắc được kéo dài, không nên mặc định tiếp tục giữ toàn bộ dữ liệu cũ chỉ vì ngày hiệu lực mới đã đến. Cần thẩm định mục đích, tính cần thiết, nghĩa vụ thông tin, điều kiện và quyền còn hiệu lực.

## 17. Thông báo thay đổi chính sách cho người dùng

### 17.1. Trước hết phải biết thay đổi có ý nghĩa gì với cá nhân

Không phải mọi chỉnh sửa đều cần cùng mức thông báo; điều này phụ thuộc pháp luật, bối cảnh và sự thay đổi thực chất. Nên đánh giá:
- Người dùng sẽ bất ngờ hoặc chịu tác động đáng kể không?
- Có thêm mục đích, bên nhận hoặc loại dữ liệu không?
- Quyền hoặc cách thực hiện quyền có thay đổi không?
- Có cần hành động từ cá nhân, ví dụ lựa chọn khi điều kiện pháp lý yêu cầu?
- Thời điểm nào cần thông tin để cá nhân có thể lựa chọn thực chất?
- Có những kênh nào bảo đảm thông tin đến đúng nhóm chịu ảnh hưởng?

### 17.2. Mô hình thông báo nhiều lớp

Có thể dùng:
1. **Tóm tắt ngắn:** Những thay đổi chính, vì sao và ngày hiệu lực.
2. **Liên kết tới bản đầy đủ:** Có mã version, ngày cập nhật và phạm vi.
3. **Chi tiết theo mục đích:** Dữ liệu, xử lý, bên nhận, retention và quyền liên quan.
4. **Công cụ lựa chọn:** Khi cần, cho người dùng thực hiện lựa chọn cụ thể.
5. **Kênh hỗ trợ:** Hỏi đáp và thực hiện quyền.

Không nên dùng một banner “chúng tôi có chính sách mới, tiếp tục dùng nghĩa là đồng ý mọi mục đích” như cơ chế chung cho mọi hoạt động. **Việc tiếp tục sử dụng dịch vụ không mặc nhiên đáp ứng điều kiện của sự đồng ý theo mọi chế độ pháp lý**.

### 17.3. Bằng chứng thông báo không phải bằng chứng đồng ý

| Sự kiện | Có thể chứng minh | Không tự chứng minh |
| --- | --- | --- |
| Công bố trang chính sách | Bản tồn tại tại URL/kênh ở mốc tương ứng | Cá nhân đã đọc |
| Gửi email | Một hoạt động gửi thông báo | Email đã được đọc hoặc đồng ý |
| Hiện banner | Giao diện có thể hiển thị theo điều kiện kỹ thuật | Người dùng đã hiểu và đồng ý |
| Click xem chi tiết | Người dùng mở nội dung | Họ đồng ý một mục đích mới |
| Hành vi consent hợp lệ theo điều kiện áp dụng | Một sự lựa chọn cho phạm vi được trình bày | Mọi xử lý khác cùng hợp lệ |

**Hãy lưu đúng loại sự kiện**, không đổi tên `notified` thành `consented` vì dễ triển khai hơn.

## 18. Consent gắn với phiên bản nào?

### 18.1. Không đủ nếu chỉ lưu `consent=true`

Với hoạt động thực sự dựa trên đồng ý, có thể cần:
- Chủ thể hoặc tài khoản liên quan.
- **Mục đích cụ thể** và phạm vi lựa chọn.
- Bản nội dung/wording đã được hiển thị hoặc tham chiếu nguyên vẹn.
- Phiên bản, ngôn ngữ và kênh thu lựa chọn.
- Hành động và thời điểm.
- Trạng thái thay đổi/rút lại.
- Nguồn bằng chứng phù hợp, không quá mức.
- Cách áp dụng lựa chọn cho downstream và vendor.

### 18.2. Ví dụ sự kiện lựa chọn

```json
{
  "event_id": "choice-event-20261204-0102",
  "subject_ref": "LEARNER-102",
  "purpose_id": "OPTIONAL_COURSE_ANALYTICS",
  "action": "grant",
  "choice_text_version": "analytics-choice-3.1-vi",
  "privacy_notice_version": "privacy-notice-4.0-vi",
  "ui_channel": "account_privacy_settings",
  "occurred_at": "2026-12-04T08:30:00Z",
  "recorded_at": "2026-12-04T08:30:01Z",
  "correlation_id": "session-ref-0102"
}
```

Đây là ví dụ dữ liệu giả. **Không suy ra hành vi grant đủ hợp lệ chỉ từ các trường JSON**: vẫn cần xem điều kiện pháp lý về nội dung, tính tự nguyện, nhận thức, quyền lựa chọn và cơ chế thực tế. Tránh đưa tên, email, vị trí hoặc toàn bộ hồ sơ vào event không cần thiết.

### 18.3. Khi chính sách thay đổi có cần xin lại đồng ý?

Câu trả lời không dựa vào version `major` hay `minor`, mà vào **bản chất mục đích và điều kiện áp dụng**.

- Chỉnh dấu câu, bố cục hoặc liên kết không đổi phạm vi xử lý **không tự** là lý do yêu cầu mọi người đồng ý lại.
- Thêm một **mục đích tùy chọn độc lập** đang dựa vào đồng ý có thể cần cơ chế thu lựa chọn riêng trước khi xử lý.
- Thay đổi cách sử dụng, bên nhận hoặc đặc điểm quan trọng của một mục đích có thể cần đánh giá lại **tính đầy đủ của lời đồng ý trước**.
- Rút lại đồng ý phải có tác dụng theo điều kiện pháp luật áp dụng; không được tự bật lại chỉ vì notice có phiên bản mới.

**Hãy lưu kết luận và lý do về việc cần hay không cần thu lại lựa chọn** như một quyết định có trách nhiệm.

## 19. Ma trận RACI cho quản lý phiên bản

RACI: **R – Responsible** (trực tiếp làm), **A – Accountable** (chịu trách nhiệm cuối trong quy trình), **C – Consulted** (tham vấn), **I – Informed** (được thông tin).

Bảng là ví dụ quản trị; trách nhiệm pháp lý của controller/processor không bị thay đổi bởi cách gán RACI nội bộ.

| Hoạt động | Product | Privacy/Legal | DPO | Engineering/Data | Security | Lãnh đạo có thẩm quyền |
| --- | --- | --- | --- | --- | --- | --- |
| Đề xuất mục đích mới | R | C | C | C | C | A |
| Đánh giá điều kiện pháp lý | C | R | C/giám sát | C | I | A theo cơ cấu |
| Soạn/review notice | C | R | C | C | I | A theo quy trình |
| Xây policy kỹ thuật | C | C | C | R | R/C | A thuộc owner |
| Thiết kế consent UX | R | C | C | R | C | A thuộc owner |
| DPIA/PIA khi cần | R | R | C/giám sát | C | C | A theo cơ cấu |
| Phê duyệt phát hành | R | C | C | C | C | A |
| Triển khai và đối soát | I | C | I/giám sát | R | R/C | A thuộc owner |
| Thông báo thay đổi | R | R/C | C | C | I | A theo cơ cấu |
| Kiểm tra drift | C | R/C | C/giám sát | R | R | A thuộc owner |
| Rollback/ứng cứu | R | C | C | R | R | A theo mức sự cố |
| Lưu bản lịch sử/bằng chứng | I | R/C | C | R | C | A theo owner |

### 19.1. DPO không tự trở thành người phê duyệt mọi hoạt động

Nếu DPO được chỉ định trong khuôn khổ yêu cầu độc lập, DPO có chức năng tư vấn/giám sát và tránh xung đột lợi ích theo quy định áp dụng. **DPO được tham vấn không tự thay thế người có trách nhiệm quyết định** hoặc làm hợp pháp một hoạt động chưa đủ điều kiện.

### 19.2. Có một owner điều phối toàn bộ release

Có thể chỉ định **policy release owner** theo từng nhóm thay đổi, chịu trách nhiệm bảo đảm văn bản, hệ thống, kênh thông báo, vendor và bằng chứng được kiểm tra trước khi chuyển trạng thái hoàn thành.

## 20. Nguồn sự thật và kho lưu chính sách

### 20.1. Không dùng trang web hiện tại làm kho lịch sử duy nhất

Nếu CMS chỉ giữ nội dung cuối, người quản trị không thể tái dựng bản cá nhân đã thấy tại một ngày cũ. Cần **nguồn sự thật có phiên bản** và cơ chế xuất bản có truy vết.

Một thiết kế có thể gồm:
- Kho version control hoặc document management có lịch sử tin cậy.
- Mã policy ID và version bất biến.
- Metadata phê duyệt, scope, ngày hiệu lực.
- Bản PDF/HTML/Markdown nguyên vẹn của mỗi bản công bố.
- Hash hoặc chữ ký/biện pháp nguyên vẹn phù hợp.
- Tham chiếu tới phiên bản hệ thống triển khai.
- Quyền đọc lịch sử được phân tách với quyền sửa chính sách.
- Retention cho bằng chứng theo mục đích và nghĩa vụ.

### 20.2. Git hữu ích nhưng không đủ

Git hỗ trợ diff, review, lịch sử commit và tag. Tuy nhiên:
- Commit không tự chứng minh **người có thẩm quyền pháp lý đã phê duyệt**.
- Tag không tự chứng minh nội dung **đã công bố cho cá nhân**.
- Merge không tự chứng minh **API và SDK đã áp dụng**.
- Repository không tự cung cấp **bằng chứng lựa chọn theo mục đích**.
- Quyền rewrite lịch sử hoặc xóa nhánh cần kiểm soát.

Cần kết hợp công cụ kỹ thuật với **quy trình phê duyệt và lưu sự kiện công bố/triển khai**.

### 20.3. Tách nội dung và metadata

Nội dung văn bản có thể lưu thành artifact bất biến, còn metadata lưu:
- Policy identity và version.
- Scope và locale.
- Hash, vị trí bản nguyên.
- Reviewer/approver role.
- Trạng thái công bố/hiệu lực.
- Quan hệ với bản trước và release package.
- Link tới impact assessment và test.
- Ngày dự kiến rà soát tiếp theo.

Không nhúng dữ liệu cá nhân của người dùng vào một file policy dùng rộng trong nội bộ nếu chỉ cần ID và tham chiếu.

## 21. Mô hình dữ liệu policy registry

Một ví dụ YAML **giả lập**, thiên về quản lý phát hành:

```yaml
policy_id: PRIVACY_NOTICE_LEARNERS
logical_version: "4.1"
artifact_id: notice-learners-4.1-vi
artifact_hash: sha256:example-digest-not-a-real-hash
language: vi
scope:
  product: learning_platform
  audience: learners
  jurisdiction_profile: reviewed-profile-A
status: approved_not_effective
created_at: "2026-11-30T08:00:00Z"
approved_at: "2026-12-02T04:00:00Z"
published_at: null
effective_from: "2026-12-10T00:00:00Z"
effective_to: null
supersedes: notice-learners-4.0-vi
change_request_ref: CHG-2026-120
legal_assessment_ref: ASSESS-2026-120
release_package_ref: PRIVACY-RELEASE-2026-12-A
owned_by: privacy_policy_team
required_dependencies:
  - purpose-registry-8
  - consent-copy-3.1-vi
  - retention-schedule-5
  - vendor-registry-12
required_checks:
  - translation_review
  - publication_verified
  - consent_migration_review
  - runtime_policy_verification
  - downstream_vendor_review
```

### 21.1. Các trường dữ liệu quan trọng

- `artifact_hash` là giá trị minh họa; thực tế cần tạo từ **bytes của bản công bố chính xác**.
- `approved_not_effective` nghĩa nội dung được duyệt nhưng **chưa được sử dụng như bản hiệu lực**.
- `supersedes` giúp tìm bản trước.
- `required_dependencies` thể hiện những nơi khác cần kiểm tra; không chứng minh chúng đã được cập nhật.
- `jurisdiction_profile` phải trỏ tới một đánh giá pháp lý được quản trị, không chỉ mã do client chọn.

### 21.2. Không sửa trực tiếp bản đã đóng băng

Sau khi `approved` và đặc biệt khi đã `published`, thay đổi nội dung nên tạo **artifact/version mới**. Nếu cần bổ sung metadata phát hành, dùng sự kiện hoặc bản ghi phụ có lịch sử, tránh âm thầm thay nội dung mà không đổi ID.

## 22. Versioned policy as code

### 22.1. Chính sách có thể điều khiển phần mềm

Những quy tắc như “đối với mục đích analytics tùy chọn, chỉ được gửi các sự kiện đã duyệt khi điều kiện còn hiệu lực” có thể được triển khai như **policy-as-code**.

Tuy nhiên cần phân biệt:
- **Văn bản công khai:** giải thích cho cá nhân.
- **Đánh giá pháp lý:** xác định điều kiện và ràng buộc.
- **Cấu hình/policy code:** thực thi giới hạn đã được phê duyệt.
- **Runtime state:** consent, hạn chế, quyền truy cập hoặc dữ liệu cần xóa hiện hành.

**Mã kiểm tra không tạo căn cứ pháp lý**, và **thông báo công khai không tự ngăn hành vi kỹ thuật**.

### 22.2. Hợp đồng giữa policy registry và PEP

Một request xử lý dữ liệu có thể cần:
- Mục đích gắn với workflow đáng tin.
- Phiên bản quy tắc có hiệu lực đối với phạm vi.
- Actor/role/quan hệ với dữ liệu.
- Dữ liệu và thao tác tối thiểu.
- Trạng thái quyền của cá nhân **tại thời điểm thực hiện**.
- Đích nhận và thỏa thuận liên quan.
- Quy tắc retention và những ngoại lệ được thẩm định.
- Kết quả allow/deny/review có lý do và phạm vi.

Không nên cho frontend tự điền `policy_version=4.1` hoặc `purpose=research` rồi tin đó là quyền hợp lệ.

### 22.3. Một chính sách cũ không được dùng để bypass quyền mới

Một job được lên lịch khi bản A còn hiệu lực có thể thực hiện sau khi người dùng rút lại lựa chọn hoặc xuất hiện hạn chế xử lý. Không được tự dùng “pinned old policy” để tiếp tục hoạt động không còn đủ điều kiện.

**Version pinning để tái hiện quyết định lịch sử** khác với **áp dụng chính sách/điều kiện mới nhất phải xét tại thời điểm thực thi**.

## 23. Ví dụ thuật toán chọn phiên bản có hiệu lực

Đoạn JavaScript dưới đây minh họa **chọn bản được phê duyệt và có hiệu lực theo một scope tin cậy**. Nó không tự xác định quyền hoặc điều kiện pháp lý.

```javascript
const policyVersions = [
  {
    id: "analytics-policy-v2",
    version: 2,
    scopeKey: "learning_platform:optional_analytics:profile_A",
    status: "effective",
    effectiveFrom: "2026-11-01T00:00:00Z",
    effectiveTo: "2026-12-10T00:00:00Z"
  },
  {
    id: "analytics-policy-v3",
    version: 3,
    scopeKey: "learning_platform:optional_analytics:profile_A",
    status: "effective",
    effectiveFrom: "2026-12-10T00:00:00Z",
    effectiveTo: null
  }
];

function resolveEffectivePolicy({ scopeKey, at }) {
  const timestamp = Date.parse(at);
  if (!Number.isFinite(timestamp)) {
    return { status: "deny_or_review", reason: "INVALID_TIME" };
  }

  const matches = policyVersions.filter((policy) => {
    const from = Date.parse(policy.effectiveFrom);
    const to = policy.effectiveTo
      ? Date.parse(policy.effectiveTo)
      : Number.POSITIVE_INFINITY;

    return policy.status === "effective" &&
      policy.scopeKey === scopeKey &&
      from <= timestamp &&
      timestamp < to;
  });

  if (matches.length !== 1) {
    // Không tự chọn policy có số lớn nhất nếu scope chồng lấn.
    return { status: "deny_or_review", reason: "POLICY_AMBIGUOUS" };
  }

  return { status: "resolved", policyId: matches[0].id };
}

resolveEffectivePolicy({
  scopeKey: "learning_platform:optional_analytics:profile_A",
  at: "2026-12-11T08:00:00Z"
});
// { status: "resolved", policyId: "analytics-policy-v3" }
```

### 23.1. Giới hạn quan trọng

1. `at` phải đến từ **thời gian tin cậy** theo loại quyết định; không nhận timestamp tự do từ client để bypass bản hiện hành.
2. Ví dụ không tự xét consent, hạn chế, căn cứ pháp lý, dữ liệu nào, bên nhận nào và thao tác nào.
3. Một trạng thái `effective` là metadata nội bộ; không tự chứng minh đã công bố/thực thi đủ.
4. Với dữ liệu đa phạm vi, cần thiết kế quy tắc scope, ưu tiên và xung đột đã được thẩm định; không chỉ nối chuỗi.
5. Nếu có hai bản chồng lấn hoặc không có bản nào, hệ thống minh họa trả **deny_or_review**, không mở quyền.
6. Việc xử lý thực tế phải kiểm tra **runtime rights state mới** ở điểm cần thiết, kể cả khi chính sách đã xác định được phiên bản.
7. Mã này là **ví dụ kiến trúc**; hệ thống sản xuất cần persistence, concurrency, kiểm soát thay đổi, phân phối và kiểm toán tương ứng.

## 24. Audit trail của vòng đời chính sách

### 24.1. Những sự kiện nên có

| Sự kiện | Điều cần chứng minh |
| --- | --- |
| `policy_drafted` | Có đề xuất, tác giả và phạm vi |
| `impact_assessed` | Đã đánh giá mục đích, dữ liệu, quyền và rủi ro |
| `policy_reviewed` | Ý kiến của các chức năng cần tham vấn |
| `policy_approved` | Người có thẩm quyền phê duyệt nội dung |
| `artifact_frozen` | Nội dung bản được đóng băng/hash |
| `policy_published` | Kênh/phạm vi và thời điểm công bố |
| `notification_sent` | Đã gửi thông tin tới nhóm chịu tác động theo kênh |
| `runtime_deployed` | Hệ thống bắt đầu dùng cấu hình/policy liên quan |
| `runtime_verified` | Đã kiểm tra trạng thái thực thi thật |
| `policy_superseded` | Bản bị thay thế trong phạm vi |
| `rollback_initiated` | Quyết định và nguyên nhân khôi phục/điều chỉnh |
| `remediation_completed` | Đã xử lý hậu quả và đối soát khi có lỗi |

### 24.2. Mẫu event không lộ dữ liệu thừa

```json
{
  "event_id": "policy-event-20261210-0021",
  "policy_id": "PRIVACY_NOTICE_LEARNERS",
  "artifact_id": "notice-learners-4.1-vi",
  "event_type": "policy_published",
  "scope_ref": "learning-platform-learners-profile-A",
  "channel": "privacy_page",
  "release_ref": "PRIVACY-RELEASE-2026-12-A",
  "actor_role": "authorized_release_operator",
  "recorded_at": "2026-12-10T00:01:00Z",
  "evidence_ref": "controlled-publication-record"
}
```

Các giá trị giả lập. Có thể dùng ID tham chiếu tới bằng chứng xuất bản, screenshot kiểm chứng hoặc log đã bảo vệ. Không cần ghi toàn bộ hồ sơ cá nhân hay token truy cập vào event này.

### 24.3. Bất biến và quyền sửa

Với bản ghi dùng để chứng minh lịch sử, nên hạn chế quyền ghi đè, dùng append-only event hoặc cơ chế audit tương đương khi phù hợp, phân quyền người phê duyệt và người triển khai. Nếu phát hiện lỗi metadata, ghi **event đính chính** có liên kết thay vì xóa âm thầm.

**Bất biến không có nghĩa giữ vĩnh viễn:** Các bằng chứng có chứa dữ liệu cá nhân vẫn cần mục đích, chính sách lưu và biện pháp bảo vệ phù hợp.

## 25. Triển khai chính sách trên nhiều hệ thống

### 25.1. Một thay đổi có thể đòi rollout nhiều đích

```mermaid
flowchart LR
    A["Release đã được duyệt"] --> B["CMS / privacy notice"]
    A --> C["Consent service"]
    A --> D["Purpose registry"]
    A --> E["API / access-control PEP"]
    A --> F["ETL / warehouse / ML"]
    A --> G["Retention / deletion jobs"]
    A --> H["Vendor integration"]
    B --> I["Release reconciliation"]
    C --> I
    D --> I
    E --> I
    F --> I
    G --> I
    H --> I
    I --> J{"Mọi điều kiện bắt buộc đã đáp ứng?"}
    J -- "Chưa" --> K["Giữ luồng nhạy cảm ở trạng thái an toàn"]
    J -- "Rồi" --> L["Xác nhận release theo phạm vi"]
```

Nếu một bản privacy notice được công bố nhưng consent service và SDK chưa sẵn sàng, **không mặc định bật luồng xử lý mới**. Cần chiến lược điều phối đã duyệt, ví dụ feature flag giữ tính năng tắt tới khi đủ điều kiện.

### 25.2. Đừng nhầm “cùng version” là “cùng hành vi”

Hai dịch vụ cùng báo `v3` vẫn có thể dùng các phiên bản cấu hình khác nhau hoặc hoạt động sai do cache, biến môi trường, schema và job cũ. Kiểm chứng cần xem **hành vi và dữ liệu thực tế**.

### 25.3. Kiểm soát thay đổi tại điểm xử lý

- API: kiểm tra mục đích, trường trả về, bên nhận.
- SDK: kiểm tra khi nào khởi tạo, endpoint và payload.
- Warehouse: kiểm tra job, bản sao, quyền export.
- ML/AI: kiểm tra dữ liệu huấn luyện/suy luận, output, log và mục đích mới.
- Retention: kiểm tra lịch chạy, dữ liệu đã quá hạn và backup/restore.
- Vendor: kiểm tra hợp đồng, subprocessor và khả năng xóa.
- Rights service: kiểm tra việc thay đổi chính sách có ảnh hưởng tới yêu cầu đang chờ không.

## 26. Phiên bản chính sách và quyền chủ thể dữ liệu

### 26.1. Khi nhận một yêu cầu, đôi khi phải nhìn vào lịch sử

Ví dụ người dùng hỏi: “Tại sao dữ liệu tôi đã chia sẻ vào tháng 9 được dùng cho gợi ý từ tháng 11?”

Đội xử lý quyền có thể cần truy xuất:
1. Nội dung notice và lựa chọn tại **thời điểm thu**.
2. Mục đích/cơ sở xử lý được đánh giá khi **sử dụng**.
3. Những thay đổi chính sách giữa hai mốc.
4. Bằng chứng thông báo, consent hoặc cơ chế khác nếu áp dụng.
5. Dữ liệu đã chuyển cho những bên nhận nào.
6. Cơ chế sửa, xóa, hạn chế hoặc phản đối theo điều kiện quyền thực tế.

Chỉ đưa link notice hiện tại có thể không đủ trả lời câu hỏi lịch sử.

### 26.2. Chính sách mới không được xóa trạng thái quyền còn hiệu lực

Một yêu cầu **hạn chế xử lý** đang có hiệu lực không tự hết chỉ vì hệ thống chuyển sang policy version mới. Tương tự, **rút đồng ý** không tự bị hủy hoặc được ghi đè thành `granted` khi đổi tên mục đích.

Cần thiết kế migration để liên kết những trạng thái quyền cũ với mục đích mới, và **không tự cho phép** khi không xác định được tương đương hợp lệ.

### 26.3. Luồng xóa phải xem dữ liệu lịch sử

Nếu bản mới giới hạn lưu ngắn hơn, đội rights/deletion phải biết dữ liệu còn thuộc phạm vi và xử lý những bản sao đã tạo trước đó theo điều kiện liên quan.

## 27. Chính sách lưu giữ: quản lý phiên bản khó ở đâu?

### 27.1. Đổi quy tắc không tự dọn dữ liệu

Giả sử phiên bản A cho giữ sự kiện phân tích tới một tiêu chí; bản B giảm đáng kể thời gian lưu. Những nguồn cần xét:
- Sự kiện đang ở database hoạt động.
- Data warehouse và bảng tổng hợp mức cá nhân.
- File export của nhà phân tích.
- Cache, search index.
- Log, backup và snapshot.
- Vendor và subprocessor.
- Feature store và dữ liệu dẫn xuất.

### 27.2. Migration phải phân biệt dữ liệu cũ và mới

Một change request tốt ghi rõ:
- Những tập dữ liệu nào chịu lịch mới.
- Có căn cứ/điều kiện giữ nào khác cần xét không.
- Dữ liệu lịch sử nào cần xóa/giảm định danh.
- Bản sao có cách xử lý và giới hạn riêng nào.
- Mốc đối soát và trách nhiệm owner.
- Hành vi của restore từ backup cũ.

### 27.3. Không coi retention ngắn hơn là đủ để xóa mọi hồ sơ

Có thể có những dữ liệu phải giữ vì nghĩa vụ khác hoặc cần cho tranh chấp hợp lệ. Hãy phân tách **loại dữ liệu, mục đích, phạm vi và điều kiện giữ**, tránh chạy job xóa toàn bộ chỉ vì đổi một số ngày.

### 27.4. “Lịch mới” phải gắn với hành vi thực thi

Một bản `retention-policy-v5` được duyệt nhưng cron `delete-old-analytics` vẫn dùng tham số cũ là ví dụ policy drift. Cần kiểm thử job trên dữ liệu giả, kiểm tra số lượng/loại bản ghi bị ảnh hưởng và có phương án sửa nếu lỗi.

## 28. Vendor và hợp đồng khi chính sách thay đổi

### 28.1. Bên ngoài không tự biết phiên bản nội bộ mới

Khi tổ chức đổi mục đích, thời hạn, cơ chế ngừng xử lý hoặc quyền chủ thể, các bên nhận có thể cần thay đổi tương ứng theo vai trò và nghĩa vụ.

Ví dụ: bên gửi SMS đang giữ tệp xuất từ trước. Một chính sách mới quy định gửi theo lựa chọn hiện hành nhưng vendor vẫn dùng danh sách cũ. **Bản notice mới không chặn được chiến dịch** nếu không có cơ chế cập nhật/đối soát.

### 28.2. Kiểm tra hợp đồng/điều khoản theo bản

Có thể phải quản lý:
- Version của DPA hoặc điều khoản chia sẻ.
- Điều kiện sử dụng lại, xử lý phụ và nơi dữ liệu được lưu.
- Retention/deletion và cách chứng minh.
- Thời hạn/kênh thông báo thay đổi nhà thầu phụ.
- Trách nhiệm xử lý quyền của cá nhân.
- Yêu cầu sự cố và thông báo theo chế độ áp dụng.
- Cơ chế chấm dứt, trả/xóa dữ liệu.
- Phiên bản cấu hình tương ứng trong dịch vụ.

**Đừng chỉ cập nhật hợp đồng mà bỏ hành vi thực tế**, hoặc chỉ thay API mà không kiểm tra quyền nhà cung cấp.

### 28.3. Thay đổi từ phía vendor cũng là trigger

Nếu một SDK hoặc API AI bổ sung mục đích huấn luyện, log dài hơn hoặc subprocessor mới, **hồ sơ chính sách của tổ chức có thể phải đánh giá lại**, kể cả khi tổ chức chưa sửa code của mình.

## 29. Rollback: khi nào khôi phục được, khi nào không?

### 29.1. Phân biệt rollback tài liệu và rollback xử lý

Một chính sách có thể được thay thế bằng bản đính chính. Nhưng **dữ liệu đã gửi cho bên nhận** hoặc những quyết định đã đưa ra không thể được “undo” chỉ bằng đổi lại một file.

Do đó cần phân biệt:
- **Rollback nội dung:** Đưa lại bản công bố phù hợp hoặc phát hành bản sửa có ID mới.
- **Rollback cấu hình:** Tắt feature flag, policy code hoặc SDK.
- **Khắc phục hậu quả:** Xác định dữ liệu đã xử lý, bên nhận, người bị ảnh hưởng, quyền và nghĩa vụ liên quan.
- **Bằng chứng:** Ghi rõ các mốc và quyết định, không xóa lịch sử phiên bản lỗi.

### 29.2. Không ghi đè phiên bản cũ để “quay về”

Nếu `v4` có lỗi, không nên sửa nội dung v4 thành nội dung v3 nhưng vẫn gọi là v4. Tốt hơn là tạo **bản điều chỉnh/rollback release có ID riêng** trỏ tới artifact đã biết, kèm thời điểm và phạm vi.

### 29.3. Chính sách khẩn cấp

Đôi khi tổ chức cần **chặn ngay** một hoạt động có rủi ro cao trong khi tài liệu đang chờ phê duyệt. Quy trình có thể cho phép hành động bảo vệ khẩn cấp đã được ủy quyền, rồi bổ sung đánh giá/đính chính đầy đủ. Không dùng lý do “khẩn cấp” để **tự mở rộng xử lý dữ liệu** hoặc bỏ qua các điều kiện bắt buộc.

### 29.4. Kiểm chứng sau rollback

- Feature thực sự đã dừng?
- SDK có còn gửi dữ liệu hay giữ queue?
- Dữ liệu đã được chuyển tới vendor nào?
- Có cần xử lý quyền, thông tin, điều tra hoặc thông báo theo luật?
- Có chính sách nào khác phụ thuộc bản bị rollback?
- Có ai đang dùng bản cache hoặc đường dẫn tài liệu cũ?
- Có bản ghi giải thích điều gì đã xảy ra và biện pháp khắc phục?

## 30. Policy drift: phát hiện và xử lý sự không khớp

**Policy drift** là sự khác nhau giữa **quy tắc được phê duyệt/công bố** và **hành vi xử lý thực tế**.

### 30.1. Ví dụ drift thường gặp

| Cam kết hoặc quy tắc | Hành vi sai lệch | Kiểm tra |
| --- | --- | --- |
| “Chỉ gửi sự kiện tổng hợp” | SDK gửi ID mức cá nhân | Traffic và payload test |
| “Rút đồng ý sẽ ngừng analytics” | Event cũ vẫn đi qua queue | Consumer test và audit |
| “Giữ dữ liệu theo lịch v5” | Job xóa còn tham số v4 | Runtime config và số liệu dọn dữ liệu |
| “Giáo viên chỉ xem lớp mình” | API export trả toàn bộ trường | Access/authorization test |
| “Không dùng ticket để huấn luyện” | Vendor bật training reuse | Cấu hình, hợp đồng, audit vendor |
| “Chỉ đối tác A nhận” | Subprocessor B được thêm | Danh mục bên nhận và giám sát |
| “Đã xóa hồ sơ theo quyền” | Warehouse chứa bản sao đang dùng | Data lineage và đối soát |
| “Chính sách v4.1 đã có hiệu lực” | Một ứng dụng mobile hiển thị v3.8 | Test version theo kênh/vùng |

### 30.2. Phát hiện tự động và kiểm tra con người

Có thể:
- Đối chiếu version runtime với release manifest.
- Kiểm thử contract của API/SDK và danh sách trường cho phép.
- Kiểm tra thay đổi schema, URL và endpoint.
- Chạy test có các trạng thái consent/hạn chế khác nhau.
- Kiểm tra bản dịch và ngày hiệu lực ở nhiều kênh.
- Theo dõi phản hồi vendor về thay đổi retention/subprocessor.
- Kiểm toán mẫu quyết định quan trọng và yêu cầu quyền đã xử lý.

Tuy nhiên, công cụ kỹ thuật có thể không tự phân biệt **một mục đích có hợp lý về mặt pháp lý hay tác động tới cá nhân**; cần thẩm định chuyên môn.

## 31. Kiểm thử phát hành theo ma trận

| Trường hợp | Điều cần thử | Kết quả mong đợi |
| --- | --- | --- |
| Bản nháp chưa duyệt | API/CMS nhận ID draft | Không tự trở thành policy đang hiệu lực |
| Approved nhưng chưa published/effective | Thử xử lý dựa vào mục đích mới | Không tự cấp quyền trước khi đủ điều kiện |
| Hai bản chồng hiệu lực cùng scope | Resolver gặp xung đột | Chặn/chuyển xem xét, không tự chọn bản mới nhất |
| Thiếu bản dịch đã duyệt | Người dùng chọn ngôn ngữ liên quan | Không hiển thị bản sai hoặc ngầm áp bản khác |
| Consent cũ với mục đích mới | User đã grant bản A | Không tự suy grant cho mục đích B |
| Rút consent sau khi job lên lịch | Consumer chạy muộn | Dùng trạng thái quyền phù hợp ở điểm thực thi |
| Hạn chế xử lý còn hiệu lực | Policy release mới | Không tự gỡ hạn chế |
| API export vượt trường | Quy tắc mới chặn PII thừa | Trả đúng scope/deny |
| SDK bổ sung trường | Bản nâng cấp có payload mới | Phát hiện/chặn trước gửi nếu chưa duyệt |
| Warehouse dùng retention cũ | Batch job sau release | Phát hiện sai lệch, không tuyên bố hoàn tất |
| Mobile offline dùng notice cũ | Client không cập nhật | Có chiến lược đồng bộ/giới hạn xử lý đã duyệt |
| Vendor chưa xác nhận thay đổi | Điều kiện phụ thuộc chưa hoàn tất | Không mở luồng nhạy cảm phụ thuộc |
| Khôi phục từ backup | Registry/consent bị lùi phiên bản | Tái đồng bộ trạng thái quyền trước khi xử lý |
| Rollback config | Tính năng bị tắt | Không gửi thêm dữ liệu; ghi vết và đánh giá dữ liệu cũ |
| Truy vấn lịch sử | Tìm nội dung ngày trước | Trả đúng artifact và mốc có bằng chứng |

### 31.1. Test nội dung và hành vi

Một snapshot test trang HTML không chứng minh API đã dừng xử lý. Một unit test policy quyết định “deny” không chứng minh bản sao trong warehouse bị xóa. Cần phối hợp:
- Review nội dung và bản dịch.
- Test luồng dữ liệu thật bằng dữ liệu giả.
- Test quyền truy cập và các trạng thái quyền.
- Test tích hợp vendor và đồng bộ.
- Đối soát dữ liệu dẫn xuất.
- Kiểm chứng lịch hiệu lực, thông báo và evidence.

## 32. Tình huống thực hành 1: Thêm SDK phân tích hành vi

### 32.1. Bối cảnh

Nền tảng học tập đã có notice `v2.4` mô tả việc hiển thị tiến độ và nhắc học. Nhóm sản phẩm muốn thêm SDK đo tương tác để “cải thiện trải nghiệm”. SDK mặc định gửi **mã thiết bị, trang đã xem và thời gian hoạt động** tới nhà cung cấp.

### 32.2. Vì sao đây có thể là thay đổi trọng yếu?

- Bổ sung một **bên nhận/luồng dữ liệu**.
- Phát sinh **theo dõi hành vi** và khả năng liên kết người dùng.
- Cần xác định mục đích phân tích có riêng với vận hành cốt lõi không.
- Có thể cần điều kiện lựa chọn/đồng ý theo luật áp dụng.
- Có thể có **subprocessor và retention** riêng.
- Dữ liệu sự kiện đã gửi có thể khó xóa nếu không thiết kế từ đầu.
- Nếu có trẻ em, mức tác động và điều kiện có thể nghiêm ngặt hơn.

### 32.3. Kế hoạch phiên bản

| Thành phần | Hành động |
| --- | --- |
| Privacy notice | Đánh giá bổ sung mục đích, loại dữ liệu và bên nhận; tạo artifact mới |
| Purpose registry | Tạo/điều chỉnh mục đích `OPTIONAL_ANALYTICS` có đánh giá |
| Consent/lựa chọn | Xem cần cơ chế riêng không; lưu phiên bản wording khi áp dụng |
| SDK | Chặn khởi tạo ngoài điều kiện, gửi event allowlist |
| Vendor | Đánh giá hợp đồng, reuse, log, subprocessor và quyền xóa |
| Retention | Định thời hạn cần thiết cho event/log/vendor |
| Rights | Bảo đảm xử lý lựa chọn thay đổi và yêu cầu quyền |
| Release | Chỉ mở feature sau kiểm chứng cấu hình, nội dung và điều kiện |

### 32.4. Một kịch bản lỗi

CMS báo notice `v3.0` được published ngày 5/12, nhưng app phát hành SDK ngay 4/12. Không nên sửa `published_at` thành 4/12 để che lỗi. Phải **ghi nhận mốc thật**, khoanh dữ liệu bị gửi sớm, đánh giá nghĩa vụ, khắc phục và ngăn lặp lại.

**Bài học:** Quản lý phiên bản là quản lý **thời gian và phạm vi thực thi**, không chỉ lịch sử câu chữ.

## 33. Tình huống thực hành 2: Dùng dữ liệu hỗ trợ để huấn luyện AI

### 33.1. Bối cảnh

Tổ chức đang lưu ticket để giải quyết yêu cầu của học viên. Bản notice hiện tại mô tả mục đích hỗ trợ. Một nhóm muốn gửi ticket cũ cho API AI bên ngoài để **huấn luyện mô hình tóm tắt và phân loại khiếu nại**.

### 33.2. Những câu hỏi trước khi sửa notice

1. Đây là **mục đích mới** hay được đánh giá tương thích theo điều kiện nào?
2. Ticket có dữ liệu của **trẻ em, người thứ ba, sức khỏe hoặc hoàn cảnh gia đình** không?
3. Có cần **toàn bộ văn bản** hay chỉ dữ liệu đã được giảm đáng kể?
4. Đầu ra mô hình, embedding và log có liên quan cá nhân không?
5. Vendor có dùng dữ liệu cho **mô hình chung/khách hàng khác** không?
6. Điều kiện xử lý/đồng ý nếu áp dụng có được đáp ứng không?
7. Quyền truy cập, xóa, hạn chế và phản đối có thể thực hiện với dữ liệu cũ và bên ngoài không?
8. Cần PIA/DPIA hoặc đánh giá rủi ro nào?
9. Bản notice mới có đủ thông tin và có cần thông báo/lựa chọn trước khi xử lý không?
10. Điều kiện nào buộc không triển khai hoặc chọn phương án nội bộ?

### 33.3. Cách phát hành có kiểm soát

Không dùng quy trình “update đoạn AI trong notice → send all historical tickets”. Thay vào đó:
- Đánh giá mục đích và giảm dữ liệu.
- Quản lý release package cho notice, purpose registry, API AI, vendor và retention.
- Kiểm chứng lựa chọn/quyền và điều kiện cho dữ liệu lịch sử.
- Test với dữ liệu giả.
- Chỉ bật xử lý đủ phạm vi được phê duyệt.
- Lưu kết luận và bằng chứng thực thi.

**Bài học:** Thay đổi version **không tự mở quyền hồi tố** để huấn luyện từ dữ liệu đã thu cho mục đích khác.

## 34. Tình huống thực hành 3: Rút ngắn lịch lưu dữ liệu

### 34.1. Bối cảnh

Một tổ chức nhận thấy bản ghi tương tác dùng cho báo cáo chỉ cần một thời hạn ngắn hơn. Nhóm privacy duyệt bản retention `v5`. Tuy nhiên, warehouse, job export và một đối tác phân tích vẫn dùng lịch cũ.

### 34.2. Cần quản lý nhiều bản đồng thời

- Retention policy `v5` đã được duyệt.
- Job xóa trên database đã chuyển cấu hình.
- Pipeline warehouse chưa đổi.
- Vendor chưa xác nhận cách xóa lịch sử.
- Backup tồn tại theo cơ chế khác.
- Trang notice có mô tả thời hạn cần được đánh giá và cập nhật khi áp dụng.

**Không ghi release “đã hoàn thành”** chỉ vì job ở database chính chạy thành công.

### 34.3. Quy trình xử lý

1. Khoanh loại dữ liệu và nguồn/bản sao.
2. Xác định mục đích/điều kiện giữ và ngoại lệ thực sự áp dụng.
3. Tạo migration cho dữ liệu cũ theo phạm vi.
4. Cập nhật job và policy ở từng đích.
5. Kiểm thử dữ liệu giả, đo số lượng tác động và các trường hợp lỗi.
6. Theo dõi ACK hoặc bằng chứng đối soát vendor.
7. Kiểm tra restore không hồi sinh dữ liệu ngoài điều kiện.
8. Phản hồi quyền chủ thể và mô tả công khai chính xác nếu liên quan.

**Bài học:** Chính sách lưu giữ có phiên bản mới chỉ có ý nghĩa khi **vòng đời dữ liệu cũng thay đổi đúng**.

## 35. Tình huống thực hành 4: Hai ngôn ngữ, hai phiên bản khác nhau

### 35.1. Bối cảnh

Một ứng dụng cung cấp privacy notice bằng tiếng Việt và tiếng Anh. Bản tiếng Anh `v4.0` đã cập nhật về nhà cung cấp phân tích mới; bản tiếng Việt `v3.6` chưa được sửa. Người dùng Việt Nam vẫn nhìn thấy bản v3.6, nhưng backend đã gửi dữ liệu theo tích hợp mới.

### 35.2. Những vấn đề cần xem

- Phạm vi người dùng bị ảnh hưởng và **ngôn ngữ thông tin phù hợp**.
- Mục đích và bên nhận mới có đủ điều kiện xử lý không.
- Các bản ngôn ngữ cần được review/đồng bộ logic thế nào.
- CMS, app mobile, trang web và email đang hiển thị bản nào.
- Bằng chứng thực tế về công bố, thông tin và lựa chọn khi áp dụng.
- Có cần ngừng luồng, khắc phục hoặc đánh giá xử lý đã xảy ra không.

### 35.3. Quy tắc phát hành

Nếu một thay đổi trọng yếu đòi bản tiếng Việt được cung cấp phù hợp cho người dùng trong phạm vi, **không bật tích hợp chỉ vì bản tiếng Anh đã sẵn**. Cần release gate bảo đảm các artifact cần thiết đã được duyệt và công bố trước mốc vận hành được xác lập.

**Bài học:** Quản lý version đa ngôn ngữ không phải sao chép nhãn `4.0`; phải kiểm tra **nội dung, phạm vi và thời điểm người dùng thực sự có thể tiếp cận**.

## 36. Tình huống thực hành 5: Chính sách mới và quyền hạn chế cũ

### 36.1. Bối cảnh

Học viên A tranh chấp điểm bài số 5 và đã có một yêu cầu hạn chế xử lý được đánh giá và áp dụng đối với việc dùng điểm đó cho quyết định học bổng. Một đợt triển khai policy mới đưa ra mô hình xét học bổng cải tiến, có endpoint và data mart mới.

### 36.2. Nguy cơ khi thay version

- Restriction registry vẫn có hạn chế.
- Endpoint mới chỉ kiểm tra version access policy mà không kiểm tra restriction registry.
- Data mart dùng bản sao điểm từ trước yêu cầu.
- Pipeline tự động tái tính và quyết định học bổng.

**Lỗi:** Thay đổi phiên bản phần mềm vô tình bỏ qua **trạng thái quyền cá nhân còn hiệu lực**.

### 36.3. Biện pháp

- Trong release checklist, xác định các trạng thái quyền phải được bảo toàn.
- Test dữ liệu có hạn chế/chỉnh sửa/consent đã rút.
- Dùng data lineage để truy vết điểm nguồn và đầu ra.
- Không cho quy tắc mới tự xóa/mặc định hóa các hạn chế cũ.
- Có người chịu trách nhiệm đánh giá điều kiện gỡ hạn chế theo luật áp dụng.
- Đối soát trước khi cho quyết định mới chạy trên dữ liệu nhạy cảm.

**Bài học:** Phiên bản policy là một chiều của điều kiện xử lý; **quyền cá nhân là trạng thái độc lập phải được tôn trọng xuyên release**.

## 37. Checklist quản trị phiên bản chính sách

- [ ] Mỗi policy có **ID, owner, loại, phạm vi và nguồn sự thật**.
- [ ] Tách thông báo công khai, nội dung consent, policy nội bộ, purpose, access, retention và vendor.
- [ ] Lưu **artifact bất biến** cho từng bản đã được duyệt/công bố; không ghi đè lịch sử.
- [ ] Có diff mô tả thay đổi **hành vi xử lý**, không chỉ thay câu chữ.
- [ ] Có đánh giá mức độ ảnh hưởng và điều kiện pháp lý theo phạm vi thực tế.
- [ ] Mục đích mới được thẩm định trước khi cho phép xử lý.
- [ ] Đã xác định cần **thông báo, lựa chọn hoặc đồng ý mới** hay không, theo điều kiện áp dụng.
- [ ] Tài liệu dịch được review, đúng nghĩa và đúng phạm vi người dùng.
- [ ] Tách `approved_at`, `published_at`, `effective_from`, `deployed_at` và `verified_at`.
- [ ] Không tự coi bản mới nhất là bản đang hiệu lực ở mọi nơi.
- [ ] Có cách xác định phiên bản theo khu vực, pháp nhân, sản phẩm, ngôn ngữ và nhóm chủ thể.
- [ ] Có mapping từ release package sang phiên bản consent/purpose/retention/vendor/access.
- [ ] Policy-as-code được kiểm soát tại PEP và không tin trường mục đích do client khai.
- [ ] Không tự cho phép dùng dữ liệu lịch sử cho mục đích mới.
- [ ] Consent cũ không tự chuyển thành consent cho mục đích khác.
- [ ] Hạn chế/xóa/chỉnh sửa và lựa chọn hiện hành được bảo toàn xuyên migration.
- [ ] API, SDK, warehouse, AI và retention job được kiểm chứng với dữ liệu giả.
- [ ] Có đối soát bên nhận và subprocessor khi phạm vi chia sẻ thay đổi.
- [ ] Kiểm tra bản sao, backup, restore và feature store khi đổi retention/mục đích.
- [ ] Không tuyên bố đã thông báo/được đồng ý dựa trên một log không đủ chứng minh.
- [ ] Audit trail phân biệt đề xuất, duyệt, công bố, triển khai và hiệu lực thực tế.
- [ ] Có cơ chế rollback và xử lý hậu quả, không viết lại lịch sử phiên bản lỗi.
- [ ] Có người có thẩm quyền quyết định rủi ro và DPO được tham vấn khi phù hợp.
- [ ] Cần PIA/DPIA hoặc đánh giá tương đương theo tiêu chí áp dụng đã được sàng lọc.
- [ ] Có lịch rà soát và trigger khi luật, vendor, SDK, AI hoặc hoạt động dữ liệu thay đổi.
- [ ] Khi chưa đủ điều kiện, các luồng nhạy cảm vẫn ở trạng thái an toàn thay vì mở quyền.
- [ ] Có bằng chứng **runtime thực thi đúng bản được áp dụng**, không chỉ cùng số version.
- [ ] Hồ sơ lịch sử có retention, bảo mật và giới hạn truy cập phù hợp.
- [ ] Người dùng có thể tiếp cận thông tin rõ ràng về bản hiện hành và kênh thực hiện quyền.

## 38. Những hiểu nhầm thường gặp

**“Quản lý phiên bản chính sách là đổi ngày ở chân trang.”** Không đúng. Cần quản lý nội dung, hiệu lực, phạm vi, phê duyệt, công bố, thực thi và lịch sử.

**“Cứ viết thêm mục đích vào privacy notice là được sử dụng dữ liệu cũ.”** Không đúng. Cần đánh giá mục đích, điều kiện áp dụng và những ràng buộc đối với dữ liệu đã thu.

**“V3 luôn có hiệu lực hơn V2.”** Không nhất thiết. Version số lớn hơn có thể còn draft, chỉ áp dụng tại khu vực khác hoặc chưa đến mốc hiệu lực.

**“Đã phê duyệt nghĩa là đã thông báo.”** Không đúng. Phê duyệt nội bộ và việc cá nhân được cung cấp thông tin là các sự kiện khác.

**“Đã gửi email thì có thể xem là người dùng đồng ý.”** Không đúng. Thông báo và consent là hai loại sự kiện có nội dung và điều kiện khác nhau.

**“Mọi thay đổi chính sách đều bắt buộc thu lại đồng ý.”** Không có kết luận chung như vậy. Phải đánh giá bản chất thay đổi và căn cứ xử lý.

**“Đổi số phiên bản consent tự làm thay đổi trạng thái đồng ý.”** Không đúng. Lựa chọn thực tế và phạm vi của nó phải được quản lý độc lập.

**“Đã dùng Git thì đủ tuân thủ.”** Không đủ. Git không tự chứng minh công bố, lựa chọn, runtime và nghĩa vụ pháp lý.

**“Bản tiếng Anh cập nhật rồi thì người dùng đọc tiếng Việt đã được thông tin.”** Không tự động. Cần bảo đảm thông tin phù hợp và phạm vi ngôn ngữ thực tế.

**“Sửa chữ nhỏ không thể là thay đổi trọng yếu.”** Không đúng. Một cụm từ ngắn có thể thay toàn bộ mục đích hoặc bên nhận.

**“Rollback code sẽ thu hồi dữ liệu đã gửi.”** Không đúng. Dữ liệu đã chuyển/đầu ra đã tạo có thể cần xử lý hậu quả riêng.

**“Một job được tạo trước ngày hiệu lực có thể bỏ qua quyền mới mãi mãi.”** Không đúng. Cần xét trạng thái quyền khi thao tác thực sự chạy và quy định áp dụng.

**“Đổi retention policy là dữ liệu cũ tự xóa.”** Không đúng. Cần migration, job, backup và đối soát.

**“Mọi hệ thống hiển thị cùng version thì hành vi chắc chắn giống nhau.”** Không đúng. Cấu hình, cache, dữ liệu và đường phụ có thể gây drift.

**“Tất cả chính sách phải có cùng số version.”** Không cần thiết. Nên quản lý quan hệ phụ thuộc và release package.

**“Bản cũ không còn hiệu lực thì nên xóa khỏi kho.”** Không mặc định. Có thể cần tái dựng lời cam kết và quyết định tại thời điểm lịch sử, trong phạm vi lưu bằng chứng hợp lệ.

**“Cờ `published=true` chứng minh người dùng đã đọc.”** Không đúng. Cần phân biệt chứng cứ công bố, gửi, xem, xác nhận và consent.

**“Policy-as-code thay được đội privacy/pháp chế.”** Không đúng. Mã chỉ thực thi ràng buộc đã được xác định; việc đánh giá điều kiện pháp luật vẫn cần chuyên môn và trách nhiệm.

**“DPO đã xem chính sách thì công ty hết trách nhiệm.”** Không đúng. Chức năng DPO không thay nghĩa vụ của tổ chức và người quyết định.

**“Có thể ghi đè ngày hiệu lực quá khứ để sửa hồ sơ.”** Không nên. Phải ghi nhận sự kiện và đính chính với lịch sử trung thực.

## 39. Câu hỏi tự kiểm tra

1. Phân biệt privacy notice, nội dung consent, access policy và retention schedule. Vì sao không nên coi chúng là một file?
2. Một bản `v4` đã được duyệt nhưng chưa có hiệu lực. Bản nào nên áp dụng cho hoạt động hôm nay?
3. Vì sao **số version** không đủ để suy ra một hoạt động có hợp pháp hoặc đã được thông báo?
4. Nêu các mốc cần tách giữa phê duyệt, công bố, hiệu lực, triển khai và kiểm chứng.
5. Tại sao cập nhật notice không tự làm dữ liệu đã thu cho mục đích A được dùng cho mục đích B?
6. Mỗi change request nên chứa những thông tin nào để đánh giá tác động?
7. Một câu sửa ngắn có thể là thay đổi trọng yếu không? Nêu ví dụ.
8. Privacy notice có hai ngôn ngữ nhưng bản dịch chưa cập nhật. Rủi ro vận hành là gì?
9. `consent=true` có đủ để chứng minh người dùng đã đồng ý cho mục đích phân tích mới không?
10. Khi thay đổi lời đề nghị đồng ý, dựa vào điều gì để quyết định có cần yêu cầu lựa chọn mới?
11. Policy registry cần lưu gì để tái dựng bản hiệu lực vào một ngày trong quá khứ?
12. Vì sao phải phân biệt `notified_at` và `consent_action_at`?
13. Nếu API cho phép mục đích mới nhưng SDK chưa được kiểm tra, đã nên công bố release “verified” chưa?
14. Một bản mới giảm thời hạn retention. Những nơi nào phải được kiểm tra ngoài database nguồn?
15. Nếu một vendor chưa xác nhận dừng xử lý sau khi rút lựa chọn, có thể xem yêu cầu đã hoàn tất không?
16. “Policy drift” là gì? Hãy nêu ví dụ liên quan SDK hoặc job xóa.
17. Một job batch được lên lịch trước ngày effective nhưng chạy sau đó. Cần lưu ý gì?
18. Khi rollback, tại sao không được đơn giản thay nội dung v4 bằng v3 mà giữ nhãn v4?
19. Một người dùng yêu cầu lý do dữ liệu tháng 9 được xử lý tháng 11. Cần dữ liệu lịch sử nào?
20. Một hạn chế xử lý đang còn hiệu lực; vì sao policy mới không được tự gỡ nó?
21. Những ai cần được tham gia thay đổi mục đích mới, vendor mới hoặc AI?
22. Git cung cấp những lợi ích gì và còn thiếu bằng chứng gì?
23. Vì sao việc hiệu lực có thể cần hai trục thời gian valid và transaction?
24. Một bản policy nhận được trạng thái `approved`; có nên cho production dùng ngay không?
25. Nêu các loại kiểm thử tối thiểu để chứng minh bản chính sách mới thực sự được thực thi đúng.

**Gợi ý trả lời:**

1. Notice giải thích cho cá nhân; consent ghi lời mời/lựa chọn; access giới hạn thao tác; retention quy định giữ/xóa. Chúng có vòng đời và bằng chứng khác.
2. Bản được xác định đang hiệu lực cho **đúng scope và thời điểm**, không mặc định v4.
3. Version là ID quản trị; chưa chứng minh đủ căn cứ, điều kiện, việc công bố hoặc hành vi thực tế.
4. `approved_at`, `published_at`, `effective_from`, `deployed_at`, `verified_at`; thêm mốc thông báo/lựa chọn khi cần.
5. Mục đích mới có điều kiện và quyền riêng; văn bản không hợp thức hóa xử lý không đủ điều kiện.
6. Before/after, mục đích, dữ liệu, người bị ảnh hưởng, bên nhận, điều kiện pháp lý, rủi ro, hệ thống, retention, owner và bằng chứng.
7. Có. Một câu mở thêm “dữ liệu học tập được dùng quảng cáo” có thể thay đổi lớn.
8. Người dùng không nhận được thông tin phù hợp, runtime xử lý khác lời công bố; có thể phải ngừng luồng và khắc phục.
9. Không; cần phạm vi mục đích, wording, thời điểm và bằng chứng hành động theo điều kiện pháp luật.
10. Bản chất mục đích, sự thay đổi phạm vi và điều kiện đồng ý áp dụng; không chỉ major/minor.
11. ID, version, artifact nguyên vẹn, scope, thời điểm, trạng thái, bản trước và lịch sử công bố/hiệu lực.
12. Gửi thông báo không tự chứng minh sự đồng ý; hai sự kiện khác bản chất.
13. Chưa; cần kiểm chứng các thành phần và điều kiện liên quan trước khi nói đã thực thi.
14. Cache, warehouse, export, log, backup, vendor, subprocessor và dữ liệu dẫn xuất khi có.
15. Không nên tự coi đã hoàn tất trong phạm vi cần đối soát; phải xử lý lỗi/ngoại lệ theo điều kiện liên quan.
16. Văn bản/quy tắc không khớp hành vi; ví dụ SDK vẫn gửi ID khi notice nói chỉ thống kê tổng hợp.
17. Kiểm tra mốc hiệu lực, trạng thái quyền và policy ở điểm thực thi thay vì chỉ lúc lên lịch.
18. Phá lịch sử và bằng chứng; cần bản điều chỉnh/rollback riêng có ID và thời điểm rõ.
19. Notice, purpose, consent/lựa chọn, access/runtime, vendor/luồng và đánh giá tại cả hai thời điểm.
20. Quyền của cá nhân có trạng thái độc lập; chỉ gỡ theo điều kiện áp dụng.
21. Product, privacy/legal, DPO khi phù hợp, engineering, security, data governance, vendor và người phê duyệt.
22. Git có diff/review/history; chưa tự chứng minh thông báo, consent, hiệu lực hoặc runtime.
23. Để phân biệt khi quy tắc được xem là áp dụng với khi hệ thống ghi nhận nó, tránh viết lại lịch sử.
24. Không mặc định; cần công bố, mốc hiệu lực, kiểm tra phụ thuộc và các điều kiện khác.
25. Nội dung/bản dịch, phạm vi/thời gian, consent/rights, API/SDK/ETL/AI, vendor, retention, rollback và audit.

## 40. Ghi nhớ

- **Quản lý phiên bản chính sách là quản trị sự thay đổi của hoạt động xử lý**, không phải chỉ sửa câu chữ và số version.
- **Mỗi loại policy có phạm vi riêng**: thông báo công khai, lời mời consent, mục đích, truy cập, retention, vendor và quy trình quyền. Cần liên kết bằng release package và hồ sơ thay đổi.
- **Ngày phê duyệt, công bố, hiệu lực, triển khai và kiểm chứng không đồng nhất**. Chính sách mới nhất chưa chắc là bản áp dụng cho một cá nhân ở thời điểm cụ thể.
- **Bản lịch sử phải có thể tái dựng** mà không ghi đè nội dung, đồng thời vẫn bảo vệ và giới hạn thời hạn lưu bằng chứng.
- **Thay notice không tự tạo căn cứ, consent hoặc quyền dùng dữ liệu cũ cho mục đích mới**; phải đánh giá điều kiện pháp lý và tác động thực tế.
- **Privacy by Design đòi đồng bộ văn bản với hệ thống**: API, SDK, data pipeline, AI, bên nhận, retention, backup và cơ chế thực hiện quyền.
- **Công bố không bằng thông báo; thông báo không bằng đồng ý; deploy không bằng kiểm chứng.** Cần bằng chứng phù hợp cho từng sự kiện.
- **Rollback không làm mất dữ liệu đã chuyển**, vì vậy phải có khả năng ngừng luồng, điều tra, khắc phục và ghi vết trung thực.
- **Policy drift là tín hiệu phải hành động**, không chỉ là chênh lệch tài liệu; cần owner, test, monitoring và giải trình.

Câu hỏi tổng kết: **“Nếu ngày mai một người hỏi chính sách nào đã áp dụng cho dữ liệu của họ tại một thời điểm trong quá khứ, chúng ta có truy xuất được bản nội dung chính xác, căn cứ và phạm vi, bằng chứng thông báo/lựa chọn nếu cần, các hệ thống đã thực thi, cùng người chịu trách nhiệm về thay đổi hay không?”**
