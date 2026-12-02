# Các giai đoạn của data lifecycle

> **Chương:** Vòng đời dữ liệu  
> **Phạm vi:** SECURITY_DATA_PROTECTION_PRIVACY — bảo vệ quyền riêng tư trong toàn bộ vòng đời dữ liệu cá nhân, từ xác định mục đích và giảm thu thập đến minh bạch, thực hiện quyền của chủ thể dữ liệu, quản lý chia sẻ, lưu giữ, xóa và đánh giá tác động quyền riêng tư.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Mô tả các giai đoạn chính của **data lifecycle** và giải thích vì sao quyết định ở giai đoạn đầu ảnh hưởng đến các giai đoạn sau.
2. Phân biệt **thu thập**, **lưu trữ**, **sử dụng**, **chia sẻ**, **lưu giữ** và **kết thúc xử lý**, kể cả khi dữ liệu đi qua nhiều hệ thống.
3. Xác định các câu hỏi và biện pháp bảo vệ quyền riêng tư phù hợp cho từng giai đoạn theo cách tiếp cận **Privacy by Design**.
4. Nhận diện dữ liệu cá nhân tại cơ sở dữ liệu chính, log, cache, bản sao lưu, kho phân tích, nhà cung cấp và kết quả suy luận.
5. Thiết kế bản kiểm kê luồng dữ liệu, quy tắc lưu giữ và quy trình thực hiện quyền của chủ thể dữ liệu có thể kiểm chứng.
6. Thực hiện đánh giá tác động quyền riêng tư sơ bộ khi mục đích, đối tác hoặc cách xử lý dữ liệu thay đổi.

## 1. Vì sao cần nhìn dữ liệu theo vòng đời?

Một người học tạo tài khoản trên nền tảng đào tạo. Họ nhập email và tên hiển thị, chọn khung giờ nhắc học và bắt đầu hoàn thành bài. Dịch vụ lưu tiến độ, hệ thống gửi thông báo, bộ phận phân tích tạo báo cáo tỷ lệ hoàn thành, còn công cụ vận hành ghi log phục vụ xử lý sự cố.

Sáu tháng sau, người học muốn đóng tài khoản và yêu cầu xử lý dữ liệu liên quan. Nếu nhóm kỹ thuật chỉ biết đến bảng hồ sơ tài khoản, họ có thể bỏ sót:

- Tiến độ trong kho dữ liệu học tập.
- Lịch sử sự kiện trong kho phân tích.
- Dữ liệu liên hệ tại nhà cung cấp gửi thông báo.
- Cookie hoặc định danh trong công cụ phân tích.
- Log và tệp xuất dùng để hỗ trợ khách hàng.
- Cache, bản sao lưu và dữ liệu suy luận về nhu cầu hỗ trợ học tập.

**Vòng đời dữ liệu (data lifecycle)** là cách nhìn toàn bộ hành trình của dữ liệu từ khi phát sinh nhu cầu xử lý đến khi việc xử lý kết thúc. Nó giúp tổ chức biết **dữ liệu nào tồn tại, vì sao tồn tại, ở đâu, ai sử dụng, lưu bao lâu và kết thúc ra sao**.

Với dữ liệu cá nhân, vòng đời không chỉ là bài toán lưu trữ. Mỗi bước có thể tác động đến quyền riêng tư, sự an toàn, khả năng tự chủ và quyền lợi của con người.

## 2. Bản đồ tổng thể: các giai đoạn của data lifecycle

Không có một cách đặt tên giai đoạn áp dụng cho mọi tổ chức. Trong bài này, sử dụng mô hình thực hành gồm:

1. **Xác định mục đích và thiết kế** (*plan/design*).
2. **Thu thập hoặc tiếp nhận** (*collect/acquire*).
3. **Phân loại, kiểm tra và lưu trữ** (*classify/validate/store*).
4. **Truy cập, sử dụng và biến đổi** (*access/use/process*).
5. **Chia sẻ hoặc chuyển giao có kiểm soát** (*share/disclose/transfer*).
6. **Lưu giữ, rà soát và bảo vệ trong vận hành** (*retain/maintain*).
7. **Kết thúc xử lý: xóa, ẩn danh phù hợp hoặc lưu theo ngoại lệ có căn cứ** (*dispose/erase/anonymize*).

~~~mermaid
flowchart TD
    A[1. Xác định mục đích và thiết kế] --> B[2. Thu thập hoặc tiếp nhận]
    B --> C[3. Phân loại, kiểm tra và lưu trữ]
    C --> D[4. Sử dụng, xử lý, biến đổi]
    D --> E[5. Chia sẻ hoặc chuyển giao]
    D --> F[6. Lưu giữ và rà soát]
    E --> F
    F --> D
    F --> G[7. Xóa / ẩn danh / kết thúc xử lý]
    D -. Mục đích mới cần đánh giá lại .-> A
    E -. Bên nhận thay đổi .-> A
~~~

Mô hình này là **bản đồ trách nhiệm**, không phải một đường thẳng chỉ đi qua mỗi giai đoạn một lần. Dữ liệu có thể được sử dụng nhiều lần, tạo ra dữ liệu mới, đi qua hệ thống khác hoặc quay lại giai đoạn thiết kế khi nhu cầu thay đổi.

### 2.1. Dữ liệu phát sinh có vòng đời riêng

Ví dụ, người học gửi câu trả lời bài kiểm tra (**dữ liệu đầu vào**), hệ thống tính điểm (**dữ liệu dẫn xuất**) và mô hình đưa ra dự đoán “cần hỗ trợ” (**dữ liệu suy luận**). Mỗi bản ghi mới có thể cần mục đích, giới hạn truy cập và quy tắc lưu giữ riêng.

Không nên mặc nhiên cho rằng xóa dữ liệu gốc sẽ khiến mọi kết quả dẫn xuất biến mất. Những đối tượng như báo cáo xuất, chỉ mục tìm kiếm hoặc điểm số phải được kiểm kê và có quy trình xử lý phù hợp.

### 2.2. Vai trò của Privacy by Design

**Privacy by Design** đưa yêu cầu quyền riêng tư vào ngay giai đoạn xây dựng sản phẩm, mô hình dữ liệu, API, luồng xử lý và vận hành. Điều này quan trọng vì quyết định ở đầu vòng đời ảnh hưởng đến giai đoạn cuối:

- Thu thập ít dữ liệu hơn thì có ít bản sao và ít dữ liệu phải xóa hơn.
- Tách dữ liệu theo mục đích thì dễ giới hạn quyền truy cập và thời gian lưu hơn.
- Thiết kế điểm kết thúc xử lý từ đầu thì giảm nguy cơ dữ liệu bị bỏ quên trong kho phụ.
- Ghi nhận nơi dữ liệu được chia sẻ thì có khả năng gửi yêu cầu cập nhật hoặc xóa đến bên nhận.

## 3. Giai đoạn 1 — Xác định mục đích và thiết kế

Đây là giai đoạn quan trọng **trước khi** có một trường dữ liệu mới trong hệ thống.

**Câu hỏi cốt lõi:** *Tại sao chúng ta cần xử lý dữ liệu này, và có thể đạt cùng mục đích với ít thông tin hơn không?*

### 3.1. Chuyển yêu cầu sản phẩm thành mục đích xử lý

Yêu cầu mơ hồ: “Thu thập nhiều thông tin người học để cải thiện trải nghiệm”.

Yêu cầu cụ thể: “Lưu ID bài học đã hoàn thành theo tài khoản để người học tiếp tục từ vị trí cũ khi đăng nhập trên thiết bị khác”.

Mục đích thứ hai giúp xác định dữ liệu có thể cần (ID tài khoản, ID bài học, trạng thái hoàn thành), dữ liệu chưa rõ sự cần thiết (tọa độ GPS chính xác, danh bạ điện thoại) và thời điểm dữ liệu không còn cần cho chức năng.

### 3.2. Các quyết định đầu vào

| Quyết định | Câu hỏi cần trả lời | Kết quả mong đợi |
| --- | --- | --- |
| **Mục đích** | Hoạt động xử lý phục vụ nhu cầu gì? | Mục đích cụ thể, có thể giải thích và kiểm chứng. |
| **Cơ sở xử lý** | Có cơ sở hợp lệ nào theo quy định áp dụng? | Căn cứ được xem xét cho từng hoạt động và bối cảnh. |
| **Nhóm dữ liệu** | Những trường hoặc sự kiện nào thực sự cần? | Danh sách dữ liệu tối thiểu và giải thích tính cần thiết. |
| **Chủ thể dữ liệu** | Ai có dữ liệu được xử lý, kể cả người không đăng ký? | Nhận diện nhóm bị ảnh hưởng và hoàn cảnh đặc thù. |
| **Thông báo và quyền** | Người dùng cần biết gì, lựa chọn gì, yêu cầu gì? | Nội dung thông báo và luồng thực hiện quyền khả thi. |
| **Luồng và bên nhận** | Dữ liệu đi đâu, ai xem hoặc xử lý tiếp? | Sơ đồ luồng và các bên có trách nhiệm. |
| **Lưu giữ/kết thúc** | Khi nào không còn nhu cầu và kết thúc xử lý bằng cách nào? | Quy tắc thời hạn lưu và thiết kế xóa ngay từ đầu. |
| **Rủi ro/tác động** | Nếu sai mục đích, sai dữ liệu hoặc bị lạm dụng thì ai chịu hại? | Đánh giá rủi ro và biện pháp giảm thiểu trước khi phát hành. |

Không nên coi **sự đồng ý** là cơ sở duy nhất cho mọi xử lý, hoặc coi việc người dùng nhập thông tin là cho phép dùng vào mọi mục đích. Cơ sở xử lý, điều kiện thông báo, quyền và ngoại lệ phải được xác định theo luật và hoàn cảnh cụ thể.

### 3.3. Privacy by Default

Cài đặt mặc định nên giới hạn thu thập, sử dụng và chia sẻ ở phạm vi cần thiết cho chức năng. Nếu tính năng nhắc học chỉ cần múi giờ người học lựa chọn, không nên mặc định bật GPS chính xác. Nếu tính năng học cá nhân không đòi hỏi công khai tiến độ, hồ sơ nên bắt đầu ở trạng thái có phạm vi xem phù hợp.

**Đầu ra giai đoạn 1:** yêu cầu thiết kế nêu rõ mục đích, dữ liệu cần thiết, cơ sở xử lý được xem xét, người chịu trách nhiệm, luồng dữ liệu, thông báo, rủi ro, thời hạn lưu và tiêu chí kết thúc xử lý.

## 4. Giai đoạn 2 — Thu thập hoặc tiếp nhận dữ liệu

Dữ liệu đi vào hệ thống bằng nhiều con đường, không chỉ qua biểu mẫu:

- **Người dùng cung cấp:** email, tên hiển thị, câu trả lời, tệp tải lên, lựa chọn cài đặt.
- **Hệ thống quan sát:** hoạt động nhấn nút, thời điểm truy cập, IP, mã phiên, sự kiện học tập, log lỗi.
- **Hệ thống suy luận/tạo ra:** điểm số, phân nhóm người học, dự đoán nhu cầu hỗ trợ.
- **Bên thứ ba chuyển đến:** dữ liệu được một dịch vụ hỗ trợ hoặc đối tác gửi sang theo phạm vi đã xác định.

### 4.1. Thu thập tối thiểu

Tối thiểu hóa dữ liệu gồm nhiều mức:

1. **Ít trường hơn:** không hỏi địa chỉ nhà để người học đọc bài trực tuyến khi không có nhu cầu phù hợp.
2. **Độ chính xác vừa đủ:** chọn khu vực hoặc múi giờ thay vì GPS nếu chức năng không cần vị trí chính xác.
3. **Tần suất vừa đủ:** ghi trạng thái hoàn thành thay vì mọi chuyển động chuột nếu chỉ cần tính tiến độ.
4. **Ít liên kết hơn:** không truyền cùng một mã định danh ổn định cho nhiều nhà cung cấp khi không cần.
5. **Đúng thời điểm:** chỉ thu thập thông tin bổ sung khi tính năng cần đến, với điều kiện và thông báo phù hợp.

**Ví dụ:** chức năng lưu tiến độ cá nhân có thể cần ID tài khoản và ID bài học. Báo cáo cải thiện nội dung có thể chỉ cần số lượt hoàn thành được tổng hợp phù hợp. Không nhất thiết dùng cùng bộ dữ liệu định danh cho cả hai mục đích.

### 4.2. Minh bạch tại điểm thu thập

Trước hoặc tại thời điểm phù hợp, người có dữ liệu cần được thông tin theo yêu cầu áp dụng về loại dữ liệu, mục đích, bên xử lý, bên nhận, thời gian hoặc tiêu chí lưu và quyền liên quan. Có thể kết hợp thông báo ngắn ngay trong giao diện với thông tin đầy đủ dễ truy cập.

Đối với dữ liệu thu thập tự động, nhóm phát triển cần kiểm tra SDK, cookie, log và telemetry. Một trường “không xuất hiện trên form” không có nghĩa nó không được thu thập hoặc không cần đánh giá tính minh bạch.

### 4.3. Rủi ro điển hình ở điểm thu thập

| Rủi ro | Tình huống | Biện pháp giảm thiểu |
| --- | --- | --- |
| Thu thập quá mức | Yêu cầu giấy tờ để xem nội dung không cần xác minh danh tính | Loại trường không cần hoặc thiết kế phương thức chứng minh ít dữ liệu hơn. |
| Dữ liệu nhạy cảm trong URL | Từ khóa tìm kiếm riêng tư xuất hiện trong query string và log | Tránh đưa nội dung nhạy cảm vào URL hoặc log. |
| Thu thập không rõ nguồn | SDK tự gửi mã thiết bị và sự kiện đến đối tác | Kiểm tra lưu lượng thực tế và điều chỉnh tích hợp. |
| Dữ liệu của người khác | Người dùng tải ảnh hoặc tài liệu chứa dữ liệu bên thứ ba | Hướng dẫn upload tối thiểu, kiểm soát xử lý và quyền truy cập. |
| Thông báo lệch thực tế | Chính sách chỉ nói về email nhưng hệ thống theo dõi hành vi chi tiết | Sửa luồng xử lý hoặc nội dung thông báo và căn cứ cho phù hợp. |

**Đầu ra giai đoạn 2:** dữ liệu được nhận trong phạm vi đã xác định, có nguồn gốc có thể truy vết ở mức cần thiết, được thông báo phù hợp và không phát sinh thu thập “ẩn” ngoài thiết kế.

## 5. Giai đoạn 3 — Phân loại, kiểm tra và lưu trữ

Ngay sau khi tiếp nhận, dữ liệu cần được quản trị theo đúng mức độ nhận diện, nội dung, mục đích và yêu cầu bảo vệ.

### 5.1. Phân loại không chỉ theo tên trường

| Đặc điểm | Ví dụ | Ý nghĩa với thiết kế |
| --- | --- | --- |
| Định danh trực tiếp | Email gắn tài khoản, số định danh | Cần hạn chế người xem, chia sẻ và sao chép. |
| Định danh gián tiếp | Cookie ID, mã thiết bị, IP kết hợp với lịch sử | Có thể nhận diện khi liên kết; không mặc định là vô danh. |
| Dữ liệu hành vi | Bài đã đọc, giờ truy cập, tần suất dùng dịch vụ | Có thể bộc lộ thói quen và hỗ trợ suy luận vượt kỳ vọng. |
| Dữ liệu có tính nhạy cảm | Thông tin sức khỏe, sinh trắc học dùng để nhận diện, dữ liệu được luật phân loại đặc biệt | Có thể cần biện pháp bổ sung theo quy định áp dụng. |
| Dữ liệu dẫn xuất | Điểm rủi ro, dự đoán tiến độ, hồ sơ sở thích | Có thể là dữ liệu cá nhân dù do thuật toán tạo ra. |

### 5.2. Chất lượng và độ tin cậy

Dữ liệu không chính xác có thể dẫn đến quyết định sai. Những biện pháp thích hợp có thể gồm:

- Kiểm tra định dạng và các ràng buộc tối thiểu ngay ở điểm nhập.
- Phân biệt thông tin người dùng tự khai với thông tin đã được xác minh nếu mục đích cần.
- Cho phép người dùng sửa dữ liệu có thể cập nhật theo các quyền áp dụng.
- Nhận diện lỗi đồng bộ, dữ liệu trùng lặp hoặc sự kiện bị mất do mất mạng.
- Tránh suy ra kết luận chắc chắn từ tín hiệu yếu, như lấy thời gian mở trang làm thước đo trực tiếp của sự tập trung.

Không thu thập thêm dữ liệu xác minh chỉ vì khả năng kỹ thuật sẵn có; mức xác minh phải phục vụ nhu cầu và căn cứ cụ thể.

### 5.3. Lưu trữ an toàn và kiểm soát truy cập

Nhóm kỹ thuật thường cần kết hợp mã hóa, xác thực, phân quyền theo nhiệm vụ, kiểm soát khóa, ghi nhật ký phù hợp, kiểm soát bản sao và giám sát sự cố. Một hệ thống an toàn vẫn cần đánh giá mục đích xử lý: **bảo mật thông tin và bảo vệ quyền riêng tư liên quan nhưng không thay thế nhau**.

Ví dụ, hỗ trợ viên được phân quyền hợp lệ để xử lý yêu cầu thanh toán cũng không nhất thiết cần xem toàn bộ lịch sử bài học, điểm dự đoán hoặc ghi chú tư vấn.

### 5.4. Tách dữ liệu theo mục đích

Có thể thiết kế:

- **Kho tài khoản:** dữ liệu liên hệ, xác thực và trạng thái tài khoản.
- **Kho tiến độ:** trạng thái bài học theo tài khoản.
- **Kho báo cáo nội dung:** thống kê đã giảm độ chi tiết, giới hạn nguy cơ nhận diện.
- **Kho log vận hành:** nhật ký cần thiết phục vụ an ninh/khắc phục lỗi với quyền và vòng đời riêng.

Các kho không nhất thiết phải là cơ sở dữ liệu vật lý khác nhau, nhưng việc tách logic, quyền, mục đích, thời gian lưu và các đường truy cập phải đủ rõ để quản trị.

**Đầu ra giai đoạn 3:** dữ liệu được phân loại, kiểm tra chất lượng tương xứng và lưu trong môi trường có quyền, biện pháp bảo vệ và quy tắc quản trị cụ thể.

## 6. Giai đoạn 4 — Truy cập, sử dụng và biến đổi

Đây là giai đoạn dữ liệu tạo ra giá trị cho người dùng và tổ chức. Nó cũng là thời điểm dữ liệu dễ bị dùng ngoài mục đích hoặc kết hợp để tạo ra thông tin mới.

### 6.1. Giới hạn theo mục đích

Nếu email được thu thập để gửi thông báo lớp học, việc dùng lại danh sách ấy cho chiến dịch tiếp thị hoặc cung cấp cho đối tác là một mục đích khác. Cần đánh giá tính phù hợp, cơ sở xử lý và các nghĩa vụ liên quan trước khi mở rộng.

Một cách kiểm soát kỹ thuật là gắn các tập dữ liệu và API với mục đích cụ thể trong tài liệu và hệ thống phân quyền. Người quản trị không nên được cấp khả năng truy vấn mọi dữ liệu chỉ vì việc đó thuận tiện.

### 6.2. Dữ liệu gốc, dữ liệu dẫn xuất và kết luận

| Đối tượng | Phát sinh từ đâu | Rủi ro cần nhận diện |
| --- | --- | --- |
| Người học nhấn **Hoàn thành bài A** | Sự kiện tương tác | Gắn nhầm tài khoản hoặc gửi quá nhiều trường kèm theo. |
| Người học hoàn thành 4/10 bài | Tính toán từ trạng thái bài | Dữ liệu tiến độ sai hoặc không đồng bộ. |
| Hệ thống gắn nhãn “có nguy cơ nghỉ học” | Quy tắc/mô hình dự đoán | Dự đoán sai, bị diễn giải như sự thật hoặc dùng cho quyết định bất lợi. |

Kết quả suy luận có thể là dữ liệu cá nhân nếu liên quan đến người có thể nhận diện; cần được kiểm soát xuyên suốt vòng đời và xem xét cập nhật khi đầu vào thay đổi. Không mặc nhiên coi đầu ra của mô hình là ẩn danh.

### 6.3. Giả danh, ẩn danh và tổng hợp

- **Giả danh (pseudonymization):** thay định danh trực tiếp bằng một mã khác. Nếu vẫn có thể đối chiếu hoặc tái nhận diện, dữ liệu thường vẫn cần được quản trị như dữ liệu cá nhân.
- **Ẩn danh (anonymization):** xử lý để không thể nhận diện cá nhân theo tiêu chuẩn và bối cảnh áp dụng; cần đánh giá nguy cơ tái nhận diện từ dữ liệu còn lại và nguồn bổ sung.
- **Tổng hợp (aggregation):** tính số liệu theo nhóm. Tổng hợp có thể giảm rủi ro nhưng nhóm quá nhỏ hoặc bộ lọc quá chi tiết vẫn có thể bộc lộ một người.

Không nên gọi dữ liệu là “ẩn danh” chỉ vì đã xóa tên, đổi ID, băm email hoặc xây dựng một biểu đồ tổng hợp.

### 6.4. Kiểm tra quyền truy cập và tính chính xác của việc sử dụng

Các điểm kiểm soát thường gồm kiểm tra cả cấp API lẫn giao diện, nguyên tắc quyền tối thiểu, tách vai trò, giám sát dữ liệu xuất và kiểm thử tác động khi kết quả được dùng để hỗ trợ hoặc đánh giá con người.

**Đầu ra giai đoạn 4:** mọi mục đích sử dụng và biến đổi có thể được giải thích; các dữ liệu phát sinh quan trọng được quản trị; giới hạn truy cập và xử lý sai lệch có quy trình thực tế.

## 7. Giai đoạn 5 — Chia sẻ và chuyển giao

Chia sẻ có thể diễn ra qua API, xuất tệp, email, SDK, nhà cung cấp dịch vụ, đội nhóm nội bộ hoặc chuyển dữ liệu sang hệ thống khác. Không nên chỉ đếm các đối tác bên ngoài; **truy cập nội bộ vượt nhiệm vụ cũng là một rủi ro quyền riêng tư**.

### 7.1. Bảng câu hỏi trước khi chia sẻ

| Câu hỏi | Vì sao quan trọng? |
| --- | --- |
| Bên nhận là ai và nhận để thực hiện mục đích gì? | Xác định trách nhiệm và giới hạn việc sử dụng tiếp. |
| Những trường hoặc sự kiện nào được chia sẻ? | Tránh gửi thừa dữ liệu hoặc định danh không cần thiết. |
| Bên nhận có được kết hợp với dữ liệu khác không? | Việc liên kết có thể làm tăng khả năng nhận diện và suy luận. |
| Có nhà thầu phụ hoặc chuyển tiếp đến hệ thống khác không? | Vòng đời dữ liệu có thể mở rộng ngoài hệ thống gốc. |
| Có chuyển qua phạm vi địa lý/pháp lý khác không? | Có thể phát sinh nghĩa vụ chuyển dữ liệu theo quy định áp dụng. |
| Dữ liệu được giữ, bảo vệ, trả lại hoặc xóa thế nào? | Quyền của cá nhân và quy trình kết thúc xử lý phải khả thi. |
| Ai xử lý yêu cầu truy cập/sửa/xóa và sự cố? | Tránh không có đầu mối chịu trách nhiệm. |

### 7.2. Ví dụ: tích hợp dịch vụ gửi nhắc học

Để gửi nhắc học qua email, nhà cung cấp có thể chỉ cần địa chỉ nhận, nội dung cần gửi và một mã giao dịch cần thiết. Thông thường không cần gửi toàn bộ lịch sử điểm kiểm tra hoặc danh sách bài đã đọc nếu chúng không phục vụ việc gửi thông báo.

Biện pháp thiết kế gồm giới hạn payload ở máy chủ, kiểm tra trường tự động trong SDK, ràng buộc mục đích và thời gian lưu phù hợp, kiểm soát truy cập tại nhà cung cấp và có luồng thông báo khi người học thay đổi thông tin liên hệ hoặc yêu cầu xử lý dữ liệu.

**Đầu ra giai đoạn 5:** biết dữ liệu đã đi đâu, bên nhận được làm gì, nghĩa vụ và biện pháp tương ứng, cũng như cách xử lý khi cần cập nhật, hạn chế hoặc chấm dứt chia sẻ.

## 8. Giai đoạn 6 — Lưu giữ, bảo trì và rà soát

**Retention** là quyết định dữ liệu tồn tại trong bao lâu và dựa trên nhu cầu nào. Một dữ liệu còn trong hệ thống dù không được mở xem vẫn có thể tạo rủi ro bị truy cập, sử dụng lại hoặc lộ trong tương lai.

### 8.1. Không có một thời hạn lưu duy nhất cho mọi dữ liệu

Thời hạn hoặc tiêu chí lưu nên gắn với **nhóm dữ liệu và mục đích**:

| Loại dữ liệu | Mục đích ví dụ | Tiêu chí rà soát lưu giữ |
| --- | --- | --- |
| Hồ sơ tài khoản | Cung cấp và quản trị tài khoản | Còn cần để duy trì dịch vụ và đáp ứng nghĩa vụ áp dụng hay không? |
| Trạng thái tiến độ | Cho phép người học tiếp tục khóa học | Còn phục vụ tiến độ và kỳ vọng của người học không? |
| Sự kiện phân tích thô | Tạo số liệu hiệu quả bài học | Sau khi tổng hợp cần giữ dữ liệu thô ở cấp cá nhân không? |
| Log vận hành/an ninh | Xử lý lỗi, phát hiện sự cố và điều tra phù hợp | Giữ bao lâu đủ cho nhu cầu vận hành/an ninh và nghĩa vụ liên quan? |
| Dữ liệu tại nhà cung cấp thông báo | Phân phối và kiểm tra thông báo | Khi hoàn thành dịch vụ có thể xóa/giới hạn bản ghi nào? |
| Hồ sơ chứng minh việc thực hiện yêu cầu | Giải trình việc giải quyết yêu cầu | Cần giữ bằng chứng nào ở mức tối thiểu và theo căn cứ nào? |

Không nên đặt cùng một thời hạn chỉ vì dữ liệu nằm chung một database. Có dữ liệu cần giữ ngắn, có dữ liệu có thể phải giữ theo nghĩa vụ có căn cứ; quy tắc thực tế phải được xác định theo hoạt động và luật áp dụng.

### 8.2. “Lưu trữ lạnh” không tự giải quyết quyền riêng tư

Chuyển dữ liệu vào kho lưu trữ ít truy cập có thể giảm chi phí và bề mặt truy cập, nhưng **không tự biến việc lưu giữ kéo dài thành cần thiết**. Kho lưu trữ vẫn cần giới hạn quyền, mã hóa phù hợp, tiêu chí xóa và khả năng đáp ứng yêu cầu có căn cứ.

### 8.3. Data retention policy có thể được biểu diễn thế nào?

Ví dụ cấu hình **minh họa cấu trúc**, không quy định thời hạn pháp lý:

~~~yaml
dataset: learning_events_raw
purpose: "Tính báo cáo hiệu quả nội dung"
data_subject: "Người học"
owner: "Nhóm dữ liệu"
identifiability: "Có thể liên kết với tài khoản"
retention:
  criterion: "Kết thúc sau khi đã tổng hợp và hết nhu cầu kiểm tra"
  legal_exception: "Xem xét theo nghĩa vụ áp dụng nếu có"
storage_locations:
  - "event_store"
  - "analytics_staging"
downstream:
  - "content_metrics_aggregated"
end_of_life:
  action: "Xóa sự kiện thô khi đủ điều kiện"
  verification: "Đối soát kho gốc, kho trung gian và nhà cung cấp"
~~~

Cấu hình này minh họa các **trường cần quản trị**, chưa phải chính sách đầy đủ hay script thi hành. Với hệ thống thật cần có thời hạn/điều kiện rõ ràng, người phê duyệt, cách áp dụng, quy trình ngoại lệ và bằng chứng thực thi phù hợp.

### 8.4. Rà soát là công việc liên tục

Thời hạn và cơ chế bảo vệ cần được rà soát khi mục đích xử lý thay đổi, thêm nhóm người dùng hoặc dữ liệu nhạy cảm, kết nối nhà cung cấp mới, thêm pipeline hoặc có thay đổi quy định áp dụng.

**Đầu ra giai đoạn 6:** dữ liệu và bản sao có chủ sở hữu, mục đích, cơ sở giữ lại, hạn xử lý và bằng chứng rà soát.

## 9. Giai đoạn 7 — Kết thúc xử lý: xóa, ẩn danh hoặc lưu theo ngoại lệ có căn cứ

Đây không chỉ là thao tác xóa bản ghi tài khoản. Dữ liệu có thể tồn tại trong nhiều lớp và có những mối quan hệ phụ thuộc:

~~~mermaid
flowchart TD
    U[Hồ sơ người học] --> A[(Cơ sở dữ liệu chính)]
    U --> B[(Tiến độ học tập)]
    U --> C[(Kho sự kiện và báo cáo)]
    U --> D[(Log / Cache / Index)]
    U --> E[(Bản sao lưu)]
    U --> F[Nhà cung cấp]
    B --> G[Kết quả suy luận]
    A -. Đánh giá quyền / ngoại lệ .-> X[Quy trình kết thúc xử lý]
    B -. Phạm vi yêu cầu .-> X
    C -. Thời hạn / điều kiện .-> X
    D -. Chu kỳ xóa .-> X
    E -. Chính sách khôi phục .-> X
    F -. Nghĩa vụ hợp đồng .-> X
    G -. Dữ liệu phát sinh .-> X
~~~

### 9.1. Phân biệt các phương án kết thúc

| Biện pháp | Ý nghĩa | Điểm cần thận trọng |
| --- | --- | --- |
| **Xóa dữ liệu** | Loại dữ liệu khỏi phạm vi lưu giữ/xử lý theo quy trình áp dụng | Phải tính đến bản sao, chỉ mục, hệ thống phụ và bên nhận. |
| **Ẩn danh phù hợp** | Xử lý để không còn khả năng nhận diện theo tiêu chuẩn và bối cảnh áp dụng | Chỉ xóa tên hoặc đổi ID không tự chứng minh ẩn danh; cần xem rủi ro tái nhận diện. |
| **Hạn chế xử lý** | Tiếp tục giữ nhưng giới hạn hoạt động được phép khi có căn cứ | Cần cơ chế kỹ thuật và giám sát tránh sử dụng ngoài giới hạn. |
| **Giữ theo ngoại lệ hợp lệ** | Một phần dữ liệu vẫn phải hoặc được phép giữ theo nghĩa vụ/căn cứ áp dụng | Không được mặc nhiên sử dụng dữ liệu giữ lại cho mục đích khác. |

Việc đáp ứng yêu cầu xóa hoặc kết thúc xử lý phụ thuộc quy định, điều kiện và ngoại lệ áp dụng. Không nên hứa xóa mọi thứ ngay tức khắc khi hệ thống hay nghĩa vụ pháp lý không cho phép, nhưng cũng không thể viện cớ có bản sao lưu để giữ vô hạn.

### 9.2. Quy trình thực hiện yêu cầu xóa

1. **Tiếp nhận và xác minh phù hợp:** biết ai yêu cầu và quyền đối với dữ liệu nào, không thu thập thêm thông tin vượt mức cần thiết.
2. **Đánh giá phạm vi và căn cứ:** xem yêu cầu áp dụng đến đâu, những ngoại lệ hoặc nghĩa vụ giữ lại nào liên quan.
3. **Tìm nơi dữ liệu tồn tại:** database, event store, log, cache, tìm kiếm, tệp export, hệ thống hỗ trợ, đối tác, dữ liệu suy luận và bản sao lưu.
4. **Thực hiện hành động phù hợp:** xóa, giới hạn, ẩn danh thực sự hoặc giữ trong phạm vi có căn cứ; phối hợp bên nhận.
5. **Chống tái tạo ngoài ý muốn:** kiểm tra hệ thống đồng bộ, công việc hàng đợi và quy trình khôi phục.
6. **Xác minh và phản hồi:** đối soát kết quả, lưu bằng chứng tối thiểu, phản hồi theo thủ tục và thời hạn áp dụng.

### 9.3. Bản sao lưu và sự cố khôi phục

Hệ thống sao lưu có thể không hỗ trợ xóa một bản ghi ở mọi snapshot ngay lập tức. Khi đó cần có cơ chế vòng đời bản sao lưu, giới hạn truy cập, quản trị khôi phục và biện pháp không tái đưa dữ liệu đã xóa trở lại hoạt động thông thường. Những giải pháp như **xóa khóa mã hóa** chỉ hữu ích nếu kiến trúc thực sự bảo đảm dữ liệu tương ứng không thể được giải mã bằng khóa hoặc bản sao khác; không nên mặc nhiên coi đây là xóa hoàn toàn.

**Đầu ra giai đoạn 7:** kết thúc xử lý có phạm vi rõ ràng, áp dụng đến các bản sao liên quan và có chứng cứ xác minh, cùng giải thích phù hợp cho người bị ảnh hưởng.

## 10. Các yêu cầu xuyên suốt mọi giai đoạn

Một số trách nhiệm không chỉ xuất hiện ở một giai đoạn:

| Yêu cầu | Thực hành xuyên suốt |
| --- | --- |
| **Mục đích và cơ sở xử lý** | Đánh giá trước khi thu thập; rà soát khi dữ liệu được dùng cho mục đích mới. |
| **Tối thiểu hóa** | Giảm trường đầu vào, chi tiết sự kiện, số người xem, số bên nhận và thời gian lưu. |
| **Minh bạch** | Thông báo đúng điểm tương tác; cập nhật khi hoạt động xử lý thay đổi. |
| **Tính chính xác** | Sửa lỗi đầu vào và kiểm tra kết quả dẫn xuất/suy luận có liên quan. |
| **An toàn thông tin** | Phân quyền, bảo mật khi truyền/lưu, giám sát và xử lý sự cố tương xứng. |
| **Quyền của chủ thể dữ liệu** | Có đường tìm dữ liệu, đánh giá yêu cầu và thực thi trong hệ thống thật. |
| **Trách nhiệm giải trình** | Có chủ sở hữu, mô tả hoạt động xử lý, quyết định và bằng chứng kiểm tra. |
| **Đánh giá tác động** | Xem xét hậu quả đối với người có dữ liệu theo mức rủi ro và yêu cầu áp dụng. |

### 10.1. Quyền của chủ thể dữ liệu cần truy theo vòng đời

Tùy quy định áp dụng, cá nhân có thể có quyền được thông tin, truy cập, chỉnh sửa, yêu cầu xóa, phản đối, rút lại sự đồng ý hoặc các quyền khác. Một yêu cầu thường đi qua nhiều giai đoạn:

~~~mermaid
flowchart LR
    A[Tiếp nhận yêu cầu] --> B[Xác minh phù hợp]
    B --> C[Định vị dữ liệu và bên nhận]
    C --> D[Đánh giá quyền và ngoại lệ]
    D --> E[Thực hiện trong các hệ thống]
    E --> F[Xác minh, phản hồi, lưu chứng cứ tối thiểu]
~~~

**Ví dụ:** khi người học sửa email, ngoài bảng tài khoản cần kiểm tra dịch vụ thông báo, danh sách đối tác được phép xử lý và dữ liệu đồng bộ. Khi người học yêu cầu xóa, phải xác định dữ liệu phát sinh nào còn gắn với tài khoản và dữ liệu nào phải giữ theo nghĩa vụ phù hợp.

### 10.2. Đánh giá tác động quyền riêng tư

**Privacy Impact Assessment (PIA)** hoặc **Data Protection Impact Assessment (DPIA)**, tùy khung áp dụng, giúp xem trước rủi ro đối với cá nhân khi xử lý dữ liệu ở mức độ nhạy cảm, quy mô hoặc hình thức có tác động đáng kể. Tên gọi, ngưỡng bắt buộc, thủ tục và nghĩa vụ hồ sơ khác nhau theo quy định.

Cần hỏi:

1. Hoạt động nào được đề xuất và mục đích cụ thể là gì?
2. Ai bị ảnh hưởng, kể cả những người không trực tiếp đăng ký dịch vụ?
3. Dữ liệu và luồng xử lý có cần thiết, tương xứng không?
4. Dữ liệu có bị liên kết, suy luận, giám sát hoặc chuyển cho bên khác không?
5. Hậu quả có thể là mất tự chủ, bộc lộ đời sống riêng, sai lệch đánh giá, phân biệt đối xử hoặc tổn thất tài chính không?
6. Biện pháp giảm thiểu nào có thể kiểm chứng, và rủi ro còn lại do ai chịu trách nhiệm?
7. Khi nào cần đánh giá lại, chẳng hạn khi bổ sung mô hình AI, SDK hoặc mục đích mới?

Đánh giá tác động phải xem xét **con người bị ảnh hưởng**, không chỉ liệt kê các lỗ hổng bảo mật.

## 11. Quản lý luồng dữ liệu trong hệ thống thực tế

Một ứng dụng thường có nhiều điểm dữ liệu nằm ngoài database chính. Sơ đồ ví dụ:

~~~mermaid
flowchart TD
    S[Người học] -->|Email, lựa chọn| W[Ứng dụng web]
    W -->|Dữ liệu tài khoản| A[(Account DB)]
    W -->|Hoàn thành bài| P[(Progress DB)]
    W -->|Sự kiện tối thiểu| Q[Event Queue]
    Q --> L[(Analytics Store)]
    L --> T[Báo cáo tổng hợp]
    W -->|Log cần thiết| O[(Operational Logs)]
    W -->|Yêu cầu gửi thông báo| N[Notification Provider]
    A --> B[(Backup)]
    P --> B
    A -. Cập nhật / xóa có căn cứ .-> R[Quy trình quyền và vòng đời]
    P -. Cập nhật / xóa có căn cứ .-> R
    L -. Rà soát thời hạn lưu .-> R
    O -. Rà soát thời hạn lưu .-> R
    N -. Phối hợp bên nhận .-> R
    B -. Chính sách backup/restore .-> R
~~~

### 11.1. Cách lập bản đồ dữ liệu

Chọn một sự kiện, chẳng hạn lesson_completed, rồi ghi nhận:

- **Nguồn:** phát sinh từ thao tác nào, có kèm định danh không?
- **Đường truyền:** đi qua API, hàng đợi, service, SDK hoặc đối tác nào?
- **Nơi lưu:** kho chính, log, staging, warehouse, cache, sao lưu nào?
- **Mục đích:** từng bên dùng dữ liệu để làm gì?
- **Quyền truy cập:** ai được xem, sửa, xuất hay kết hợp?
- **Dữ liệu phát sinh:** báo cáo, điểm số, dự đoán hoặc cảnh báo nào?
- **Thời hạn/tiêu chí:** khi nào phải rà soát hoặc kết thúc xử lý?
- **Luồng quyền:** nếu có yêu cầu truy cập/sửa/xóa, hệ thống nào phải tham gia?

Không nên vẽ sơ đồ chỉ từ tài liệu API. Cần so sánh với **lưu lượng và dữ liệu chạy thật**, đặc biệt các trường tự động thu thập của SDK, log hệ thống và công cụ phân tích.

### 11.2. Bảng kiểm kê dữ liệu theo mục đích

| Tập dữ liệu | Mục đích | Kho chính / bản sao | Đối tượng truy cập | Tiêu chí kết thúc |
| --- | --- | --- | --- | --- |
| Thông tin tài khoản | Xác thực, duy trì tài khoản | Account DB, backup; dịch vụ liên quan | Người học; dịch vụ tài khoản; hỗ trợ có phân quyền | Khi không còn cần phục vụ tài khoản hoặc có yêu cầu hợp lệ, xét nghĩa vụ lưu. |
| Trạng thái học tập | Ghi nhớ tiến độ | Progress DB, backup | Người học; dịch vụ học tập; cố vấn được phân quyền nếu cần | Khi hết nhu cầu lưu tiến độ và các căn cứ giữ khác. |
| Event phân tích thô | Tạo số liệu nội dung | Queue, analytics staging, log cần thiết | Nhóm phân tích có quyền | Sau khi mục đích đã hoàn thành và hết nhu cầu kiểm tra hợp lệ. |
| Báo cáo nội dung | Đánh giá bài học | Kho báo cáo | Nhóm nội dung | Rà soát khả năng nhận diện và nhu cầu duy trì báo cáo. |
| Dữ liệu gửi thông báo | Gửi tin nhắn | Dịch vụ gửi và hồ sơ liên quan | Nhà cung cấp theo phạm vi hợp đồng | Theo nhu cầu gửi, hỗ trợ và nghĩa vụ được xác định. |

Các tiêu chí trên là **ví dụ về cách đặt câu hỏi**, không quy định một thời hạn lưu chung. Hệ thống thực tế cần thống nhất điều kiện có thể thi hành và trách nhiệm phê duyệt.

## 12. Case study: một yêu cầu xóa tài khoản xuyên qua data lifecycle

### 12.1. Hệ thống ban đầu

Một nền tảng học trực tuyến dùng:

- Account DB lưu hồ sơ đăng nhập.
- Progress DB lưu bài đã hoàn thành.
- Hàng đợi phát sự kiện hoàn thành bài học.
- Kho phân tích lưu sự kiện thô cùng mã tài khoản.
- Dịch vụ thông báo lưu địa chỉ email và lịch sử gửi.
- Công cụ giám sát có thể ghi địa chỉ IP và yêu cầu lỗi.
- Bản sao lưu định kỳ của các hệ thống quan trọng.

Người học nhấn **Đóng tài khoản và gửi yêu cầu xóa dữ liệu**. Nhóm kỹ thuật chỉ xóa bản ghi trong Account DB rồi trả lời “đã xóa toàn bộ dữ liệu”.

### 12.2. Chẩn đoán theo từng giai đoạn

| Giai đoạn | Thiếu sót | Cách sửa |
| --- | --- | --- |
| **Thiết kế** | Chưa có bản đồ nơi dữ liệu liên quan được lưu | Gắn nguồn, mục đích, kho, bản sao và bên nhận trong kiểm kê. |
| **Thu thập** | Sự kiện chứa mã tài khoản dù báo cáo chỉ cần thống kê tổng hợp | Xem xét giảm dữ liệu thô hoặc tách mục đích/định danh. |
| **Lưu trữ** | Kho phụ không có chủ sở hữu vòng đời | Quy định người chịu trách nhiệm và tiêu chí lưu cho từng tập dữ liệu. |
| **Sử dụng** | Nhãn dự đoán học tập không được liên kết với quy trình sửa/xóa | Xác định kết quả dẫn xuất phụ thuộc vào dữ liệu nào. |
| **Chia sẻ** | Không biết dịch vụ thông báo giữ thông tin bao lâu | Xác nhận luồng chia sẻ và quy trình phối hợp bên nhận. |
| **Lưu giữ** | Event store và log không có lịch rà soát | Có chính sách lưu, cơ chế thi hành và bằng chứng đối soát. |
| **Kết thúc** | Chỉ xóa Account DB | Xử lý phạm vi yêu cầu trên các kho liên quan; quản trị backup/restore và ngoại lệ hợp lệ. |

### 12.3. Thiết kế lại quy trình

1. Tiếp nhận yêu cầu; xác minh và đánh giá căn cứ, phạm vi, các trường hợp ngoại lệ.
2. Tra cứu bản kiểm kê dữ liệu để biết các kho và bên nhận liên quan.
3. Gửi công việc có kiểm soát cho từng hệ thống cần xử lý, bao gồm kho dữ liệu dẫn xuất khi phù hợp.
4. Theo dõi kết quả, lỗi và trường hợp không thể xử lý ngay vì có nghĩa vụ lưu hoặc hạn chế kỹ thuật đã được quản trị.
5. Kiểm tra không tái tạo lại dữ liệu đã xóa qua đồng bộ hoặc khôi phục bản sao lưu.
6. Phản hồi người học và lưu chứng cứ tối thiểu theo yêu cầu áp dụng.

Mô hình trạng thái minh họa:

~~~text
RECEIVED
  -> IDENTITY_CHECKED
  -> SCOPE_AND_EXCEPTIONS_REVIEWED
  -> PROCESSING_IN_SYSTEMS
  -> VERIFIED
  -> RESPONDED

Trường hợp có ngoại lệ hoặc vấn đề kỹ thuật:
  -> NEEDS_REVIEW / PARTIAL_WITH_JUSTIFICATION
  -> RESOLUTION
  -> VERIFIED
~~~

Đây là cách đặt tên trạng thái ví dụ; tổ chức cần thiết kế quy trình phù hợp quyền và nghĩa vụ thực tế. **Không đánh dấu thành công khi còn hệ thống phụ chưa xác minh**, trừ khi kết quả và ngoại lệ đã được đánh giá và diễn giải đúng.

### 12.4. Phương pháp kiểm chứng sau thay đổi

Nhóm kỹ thuật nên có tài khoản thử với dữ liệu mẫu ở các kho tương ứng, thực hiện luồng đóng tài khoản rồi kiểm tra:

- Dữ liệu gốc đã được xử lý đúng.
- Kết quả dẫn xuất và bản sao liên quan được xử lý theo phạm vi.
- Cache và chỉ mục không còn làm lộ hoặc tái tạo dữ liệu ngoài ý muốn.
- Bên nhận thực hiện trách nhiệm theo thỏa thuận và quy định.
- Việc khôi phục bản sao lưu không hồi sinh dữ liệu đã kết thúc xử lý.
- Log kiểm toán cung cấp bằng chứng cần thiết nhưng không lưu thừa dữ liệu cá nhân.
- Phản hồi gửi đến người yêu cầu mô tả đúng kết quả thực tế.

## 13. Những tình huống đặc biệt thường bị bỏ sót

### 13.1. Dữ liệu nằm trong log

Truy vết lỗi, URL, IP, user agent hoặc nội dung ngoại lệ có thể tạo ra dữ liệu cá nhân. Log phục vụ an toàn và vận hành có thể cần được giữ theo tiêu chí riêng, nhưng phải giới hạn trường ghi nhận, quyền truy cập, mục đích và thời hạn.

### 13.2. Dữ liệu trong môi trường thử nghiệm

Sao chép hồ sơ thực từ sản xuất sang môi trường thử nghiệm có thể tạo thêm vòng đời dữ liệu ngoài dự kiến. Nên ưu tiên dữ liệu tổng hợp hoặc dữ liệu giả lập phù hợp và quản trị mọi ngoại lệ dùng dữ liệu thật.

### 13.3. Dữ liệu trong cache và search index

Thao tác cập nhật/xóa ở database chính chưa chắc lan sang cache, công cụ tìm kiếm hoặc báo cáo được tạo trước đó. Cần cơ chế đồng bộ, thời gian hiệu lực, kiểm thử và khả năng phát hiện bản ghi còn sót.

### 13.4. Dữ liệu dùng để đào tạo mô hình

Thông tin gốc có thể đã được dùng để huấn luyện mô hình hoặc tạo đặc trưng. Cần xem xét vòng đời của tập huấn luyện, dữ liệu trung gian, điểm suy luận và tác động của yêu cầu xử lý dữ liệu theo luật và khả năng kỹ thuật tương ứng. Không nên khẳng định xóa một hàng trong database sẽ tự loại bỏ mọi ảnh hưởng của nó khỏi mô hình đã huấn luyện.

### 13.5. Dữ liệu tại nhà cung cấp và nhà thầu phụ

Đường đi của dữ liệu có thể tiếp tục qua nhiều bên. Khi thay nhà cung cấp hoặc ngừng dịch vụ, cần xác định nghĩa vụ hoàn trả, xóa, hạn chế xử lý và bằng chứng thực hiện, kể cả nhà thầu phụ trong phạm vi liên quan.

### 13.6. Dữ liệu được lưu vì nghĩa vụ khác

Một phần thông tin có thể cần giữ để đáp ứng nghĩa vụ hoặc bảo vệ quyền lợi có căn cứ. Quy trình phải phân biệt lý do giữ lại với quyền sử dụng tiếp: **được phép tiếp tục giữ cho một mục đích không có nghĩa được sử dụng cho mọi mục đích khác**.

## 14. Đo lường hiệu quả quản trị vòng đời

Có thể theo dõi các chỉ số vận hành thay vì chỉ báo cáo số chính sách đã viết:

| Chỉ số | Câu hỏi kiểm chứng | Hành động khi phát hiện vấn đề |
| --- | --- | --- |
| **Tỷ lệ tập dữ liệu có chủ sở hữu** | Tập dữ liệu cá nhân nào chưa xác định người chịu trách nhiệm? | Bổ sung chủ sở hữu và thông tin quản trị. |
| **Tỷ lệ luồng có mục đích rõ** | Có sự kiện/SDK nào thiếu mục đích hoặc cơ sở xử lý được xem xét? | Rà soát nhu cầu và dừng/giới hạn luồng chưa rõ. |
| **Tỷ lệ tập dữ liệu có quy tắc lưu** | Kho nào chưa có thời hạn hoặc tiêu chí kết thúc? | Xây dựng quy tắc có thể thi hành. |
| **Kết quả thực hiện quyền** | Có yêu cầu nào không định vị được dữ liệu hoặc xử lý sai phạm vi? | Cải thiện kiểm kê và phối hợp. |
| **Kiểm tra xóa** | Dữ liệu có tồn tại trở lại qua cache, restore hoặc đồng bộ? | Sửa đường tái tạo và bổ sung kiểm thử. |
| **Chênh lệch thiết kế với thực tế** | SDK, log hoặc đối tác có thu thập vượt tài liệu? | Kiểm tra payload và điều chỉnh. |
| **Thay đổi chưa đánh giá** | Có mục đích hoặc luồng mới nào vượt phạm vi đã duyệt? | Đánh giá tác động và quyết định trước khi mở rộng. |

Mục tiêu là **bằng chứng hành động có thể kiểm tra**, không chỉ hoàn thiện hồ sơ trên giấy.

## 15. Những hiểu lầm thường gặp

**“Data lifecycle bắt đầu khi dữ liệu được ghi vào database.”**  
Thực tế bắt đầu từ lúc xác định mục đích và thiết kế thu thập. Quyết định không thu dữ liệu không cần thiết là một biện pháp bảo vệ hiệu quả.

**“Data lifecycle là chu trình ETL (Extract–Transform–Load).”**  
ETL là một kỹ thuật chuyển và xử lý dữ liệu, có thể nằm trong vòng đời. Data lifecycle bao quát cả mục đích, quyền, chia sẻ, lưu giữ và kết thúc xử lý.

**“Hệ thống có mã hóa thì mọi giai đoạn đã an toàn về quyền riêng tư.”**  
Mã hóa giảm một số rủi ro bảo mật; không xác định dữ liệu có thực sự cần thu thập, chia sẻ hoặc giữ lâu hay không.

**“Dữ liệu tổng hợp luôn là dữ liệu ẩn danh.”**  
Số liệu theo nhóm quá nhỏ hoặc kết hợp bộ lọc có thể khiến một người bị nhận diện; cần đánh giá theo ngữ cảnh.

**“Chỉ xóa bảng tài khoản là đáp ứng mọi yêu cầu xóa.”**  
Kho tiến độ, log, event store, báo cáo, cache, bên nhận và dữ liệu dẫn xuất có thể vẫn tồn tại; cần xem phạm vi và ngoại lệ áp dụng.

**“Bản sao lưu được miễn mọi quy tắc vì chỉ dùng khi sự cố.”**  
Bản sao lưu vẫn cần quản trị thời hạn, quyền truy cập, khôi phục và rủi ro tái tạo dữ liệu đã xóa.

**“Dữ liệu đã tồn tại nên có thể sử dụng cho mục đích mới.”**  
Sự sẵn có về kỹ thuật không thay thế việc đánh giá mục đích, cơ sở xử lý, thông báo và các quyền liên quan.

## 16. Bài tập thực hành

Một nền tảng học ngoại ngữ muốn ra mắt tính năng **Nhắc luyện tập thông minh**. Nhóm phát triển đề xuất:

- Thu số điện thoại, GPS, tên hiển thị và khung giờ học do người dùng chọn.
- Ghi mọi lần mở ứng dụng, thời điểm tập luyện và nội dung phát âm người dùng tải lên.
- Dùng mô hình AI tính “điểm kiên trì”, chia sẻ cho cố vấn và một nhà cung cấp phân tích bên ngoài.
- Giữ toàn bộ sự kiện thô và âm thanh không thời hạn để “có thể cải thiện mô hình trong tương lai”.
- Cho người dùng đóng tài khoản nhưng chỉ xóa bản ghi tại Account DB.

**Hãy thực hiện:**

1. Vẽ hoặc mô tả đủ bảy giai đoạn vòng đời đối với tính năng này.
2. Chỉ ra ít nhất năm quyết định có thể gây rủi ro quyền riêng tư.
3. Đề xuất dữ liệu tối thiểu nếu chức năng chính chỉ là nhắc học theo giờ người dùng muốn.
4. Xác định các hệ thống và bản sao cần quản trị khi người dùng đóng tài khoản.
5. Nêu ba câu hỏi cần làm rõ trước khi chia sẻ “điểm kiên trì” cho bên ngoài.
6. Đề xuất hai kiểm tra trước khi phát hành và hai kiểm tra định kỳ sau khi vận hành.

<details>
<summary>Gợi ý đối chiếu</summary>

- **Thiết kế:** mục đích nhắc học là cụ thể nhưng chưa giải thích được GPS, âm thanh hoặc chấm điểm. **Thu thập:** loại bỏ thông tin không cần; ưu tiên giờ/kênh nhắc do người dùng chọn. **Lưu trữ:** phân loại dữ liệu âm thanh, định danh và sự kiện; có quyền truy cập phù hợp. **Sử dụng:** giới hạn dữ liệu vào mục đích đã nêu, kiểm tra hệ quả của điểm AI. **Chia sẻ:** đánh giá bên nhận, trường dữ liệu, mục đích dùng tiếp và nghĩa vụ. **Lưu giữ:** đặt tiêu chí riêng cho thông tin nhắc học, dữ liệu thô và kết quả suy luận. **Kết thúc:** xử lý dữ liệu liên quan ở mọi hệ thống và bên nhận, có ngoại lệ theo căn cứ áp dụng.
- Rủi ro gồm thu thập GPS không cần thiết, lịch sử hành vi quá chi tiết, suy luận sai về người học, chia sẻ nhãn ra ngoài, lưu vô thời hạn, thiếu minh bạch, không thực hiện quyền trên hệ thống phụ và nguy cơ bộc lộ âm thanh.
- Nếu chỉ nhắc giờ, có thể cần kênh liên hệ, khung giờ, trạng thái bật/tắt và thông tin kỹ thuật tối thiểu để gửi; không hiển nhiên cần GPS chính xác hay điểm AI.
- Cần kiểm kê cơ sở dữ liệu tài khoản, lịch nhắc, kho sự kiện, âm thanh, dữ liệu mô hình, cache, log, backup, báo cáo đã xuất và nhà cung cấp.
- Cần hỏi vì sao bên nhận cần điểm cá nhân, họ được phép dùng nó vào mục đích gì và có thể liên kết/chia sẻ lại không, lưu giữ và xóa ra sao; đồng thời kiểm tra cơ sở xử lý và tác động đến người học.
- Trước phát hành: kiểm tra lưu lượng thực tế và phân quyền API; diễn tập luồng quyền/xóa. Sau phát hành: kiểm tra sự kiện SDK phát sinh ngoài tài liệu và đối soát chính sách lưu/xóa, đánh giá tác động nếu mục đích thay đổi.

</details>

## 17. Checklist áp dụng cho tính năng mới

- [ ] Có mục đích xử lý cụ thể và cơ sở xử lý được xem xét theo quy định áp dụng.
- [ ] Đã xác định **chủ thể dữ liệu**, bao gồm người bị ảnh hưởng gián tiếp.
- [ ] Chỉ thu thập **trường, độ chi tiết, tần suất** thực sự cần.
- [ ] Thông báo, lựa chọn và cơ chế thực hiện quyền phản ánh hoạt động xử lý thật.
- [ ] Đã kiểm kê nguồn, hệ thống, API, sự kiện, log, SDK, bên nhận và dữ liệu dẫn xuất.
- [ ] Dữ liệu được phân loại, bảo vệ, phân quyền và kiểm soát chất lượng tương xứng.
- [ ] Mọi mục đích sử dụng, biến đổi hoặc suy luận đều được xem xét và giới hạn.
- [ ] Việc chia sẻ có mục đích, phạm vi, trách nhiệm và đường xử lý yêu cầu rõ ràng.
- [ ] Mỗi nhóm dữ liệu và bản sao có **thời hạn hoặc tiêu chí lưu giữ** và chủ sở hữu.
- [ ] Có quy trình kết thúc xử lý cho dữ liệu gốc, dữ liệu dẫn xuất, cache, log, backup và đối tác theo phạm vi áp dụng.
- [ ] Đã đánh giá rủi ro **đối với con người**, nhất là giám sát, suy luận và quyết định có tác động đáng kể.
- [ ] Đã kiểm tra bằng luồng dữ liệu thực tế; có lịch rà soát khi mục đích, kiến trúc hoặc đối tác thay đổi.

## 18. Ghi nhớ nhanh và thuật ngữ

| Thuật ngữ | Ý nghĩa |
| --- | --- |
| **Data lifecycle** | Toàn bộ hành trình dữ liệu từ xác định mục đích/thiết kế đến kết thúc xử lý. |
| **Data inventory** | Bản kiểm kê dữ liệu, hệ thống, mục đích, chủ sở hữu, bên nhận và vòng đời. |
| **Data flow mapping** | Sơ đồ chỉ ra dữ liệu đi từ đâu, qua hệ thống nào, đến những bên nào. |
| **Data minimization** | Giới hạn dữ liệu ở mức cần thiết, phù hợp và tương xứng với mục đích. |
| **Purpose limitation** | Giới hạn xử lý trong phạm vi mục đích được xác định và được phép. |
| **Retention** | Quy tắc thời hạn hoặc tiêu chí tiếp tục lưu dữ liệu. |
| **Deletion / erasure** | Kết thúc lưu giữ/xử lý bằng cách xóa theo quy trình và phạm vi áp dụng. |
| **Anonymization** | Xử lý dữ liệu để không thể nhận diện cá nhân theo chuẩn và bối cảnh áp dụng. |
| **Pseudonymization** | Thay định danh bằng mã khác nhưng có thể còn khả năng liên kết/tái nhận diện. |
| **Privacy by Design / Default** | Tích hợp bảo vệ quyền riêng tư từ lúc thiết kế, với cài đặt mặc định phù hợp mục đích. |
| **PIA / DPIA** | Phương pháp đánh giá tác động/rủi ro quyền riêng tư và biện pháp kiểm soát. |

**Câu hỏi kết thúc mỗi giai đoạn:** *Dữ liệu này đang phục vụ mục đích nào, ai có thể bị ảnh hưởng, ai có thể sử dụng nó, khi nào không còn cần nữa và làm sao chúng ta kiểm chứng điều đó?*

### Tài liệu tham khảo định hướng

- [NIST Privacy Framework](https://www.nist.gov/privacy-framework) — cách tổ chức quản trị rủi ro quyền riêng tư.
- [OECD Privacy Guidelines](https://www.oecd.org/en/topics/sub-issues/privacy-and-data-protection.html) — các nguyên tắc về quyền riêng tư và quản trị luồng dữ liệu cá nhân.
- [GDPR — Regulation (EU) 2016/679](https://eur-lex.europa.eu/eli/reg/2016/679/oj) — ví dụ về một khung quy định bảo vệ dữ liệu cá nhân; chỉ áp dụng trong phạm vi hiệu lực và điều kiện liên quan.

> **Lưu ý áp dụng:** bài học mô tả nguyên tắc và cách thiết kế, không ấn định cơ sở xử lý, thời hạn lưu hoặc thời hạn thực hiện quyền cho mọi hệ thống. Khi triển khai thực tế cần kiểm tra luật, hợp đồng, chính sách, đối tượng dữ liệu và bối cảnh xử lý cụ thể.
