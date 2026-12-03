# Standard và policy

Trong quản trị an toàn thông tin, **policy (chính sách)** và **standard (tiêu chuẩn)** là hai loại tài liệu quan trọng giúp chuyển định hướng quản trị thành yêu cầu có thể áp dụng và kiểm tra. Chính sách thể hiện cam kết, nguyên tắc và yêu cầu ở cấp tổ chức; tiêu chuẩn cụ thể hóa những yêu cầu bắt buộc cần đáp ứng trong một lĩnh vực hoặc nhóm hệ thống. Chúng giúp các đơn vị hiểu điều gì phải được bảo vệ, mức tối thiểu cần đạt và ai chịu trách nhiệm.

Trong module **SECURITY_GOVERNANCE_RISK**, chính sách và tiêu chuẩn là công cụ để triển khai quyết định quản trị rủi ro an toàn thông tin. Chúng liên kết việc nhận diện tài sản, khẩu vị rủi ro, đánh giá tác động, lựa chọn kiểm soát và theo dõi rủi ro còn lại. Khi được xây dựng và duy trì đúng cách, chúng tạo căn cứ nhất quán cho hoạt động, phê duyệt ngoại lệ, giám sát tuân thủ và cung cấp bằng chứng phục vụ kiểm toán.

Policy và standard thường nằm trong một hệ thống tài liệu rộng hơn, cùng với guideline (hướng dẫn) và procedure (quy trình). Tên gọi có thể khác nhau giữa các tổ chức, vì vậy doanh nghiệp cần quy định rõ định nghĩa, mức độ bắt buộc, thẩm quyền phê duyệt và quan hệ giữa các loại tài liệu. Một tài liệu có tiêu đề “guideline” nhưng được hợp đồng hoặc chính sách viện dẫn như yêu cầu bắt buộc vẫn có thể tạo nghĩa vụ phải tuân thủ.

## 1. Policy và standard khác nhau như thế nào?

**Policy** trả lời các câu hỏi: tổ chức cam kết điều gì, vì sao yêu cầu đó quan trọng, phạm vi nào phải tuân theo và ai chịu trách nhiệm ở cấp cao. Chính sách thường được viết ở mức nguyên tắc để ổn định qua nhiều thay đổi công nghệ.

**Standard** trả lời các câu hỏi: yêu cầu tối thiểu cụ thể là gì, áp dụng cho đối tượng nào, điều kiện nào được xem là đạt và bằng chứng nào có thể xác minh. Tiêu chuẩn thường có yêu cầu rõ ràng, có thể đo lường hoặc kiểm tra, giúp các đơn vị triển khai nhất quán.

| Tiêu chí | Policy (Chính sách) | Standard (Tiêu chuẩn) |
|---|---|---|
| Mục đích | Định hướng, cam kết và thiết lập nguyên tắc quản trị | Cụ thể hóa yêu cầu bắt buộc để thực hiện chính sách |
| Câu hỏi chính | Tổ chức yêu cầu và cam kết điều gì? | Mức tối thiểu nào phải được đáp ứng? |
| Mức độ chi tiết | Cấp cao, áp dụng rộng | Chi tiết hơn, tập trung vào một lĩnh vực hoặc nhóm đối tượng |
| Nội dung | Mục tiêu, phạm vi, nguyên tắc, trách nhiệm, thẩm quyền, tuân thủ và ngoại lệ | Thông số, tiêu chí, cấu hình, mức tối thiểu, điều kiện đạt và cách xác minh |
| Tính ổn định | Thường thay đổi chậm, cần phê duyệt ở cấp có thẩm quyền cao | Có thể được cập nhật thường xuyên hơn khi công nghệ hoặc rủi ro thay đổi |
| Người sử dụng | Lãnh đạo, quản lý, nhân viên và các bên thuộc phạm vi | Chủ sở hữu hệ thống, kiến trúc sư, kỹ sư, quản trị viên, nhà cung cấp và người kiểm tra |
| Ví dụ | Chính sách kiểm soát truy cập yêu cầu chỉ cấp quyền cần thiết cho công việc | Tiêu chuẩn quy định xác thực mạnh cho tài khoản đặc quyền, thời hạn phiên và yêu cầu ghi nhật ký |

Chính sách không nên cố gắng chứa mọi thông số kỹ thuật. Nếu chính sách ghi chi tiết một cấu hình cụ thể, mỗi thay đổi công nghệ có thể buộc doanh nghiệp sửa và phê duyệt lại tài liệu cấp cao. Ngược lại, tiêu chuẩn không nên tự đặt ra mục tiêu hoặc ngoại lệ trái với chính sách. Tiêu chuẩn phải thể hiện cách đáp ứng chính sách trong một phạm vi xác định.

## 2. Phân biệt policy, standard, guideline và procedure

Bốn loại tài liệu thường được dùng cùng nhau. Mỗi loại giải quyết một câu hỏi khác nhau:

| Loại tài liệu | Vai trò | Cách diễn đạt thường gặp | Ví dụ trong kiểm soát truy cập |
|---|---|---|---|
| Policy – Chính sách | Đặt cam kết và nguyên tắc cấp tổ chức | “Tổ chức phải…”; “Mọi quyền truy cập phải…” | Quyền truy cập phải được cấp theo nhu cầu công việc và được chủ sở hữu phê duyệt |
| Standard – Tiêu chuẩn | Xác định yêu cầu tối thiểu có thể kiểm tra | “Hệ thống thuộc phạm vi phải…”; “Tối thiểu…” | Tài khoản đặc quyền phải dùng xác thực đa yếu tố và danh tính cá nhân |
| Guideline – Hướng dẫn | Đưa ra khuyến nghị hoặc cách làm được khuyến khích | “Nên…”; “Có thể cân nhắc…” | Khuyến nghị dùng khóa bảo mật phần cứng cho nhóm quản trị có rủi ro cao |
| Procedure – Quy trình | Mô tả trình tự thực hiện, vai trò và điểm kiểm soát | “Bước 1…”; “Người yêu cầu gửi…” | Các bước yêu cầu, phê duyệt, cấp, rà soát và thu hồi quyền |

Guideline hỗ trợ người thực hiện lựa chọn cách áp dụng phù hợp khi có nhiều phương án được chấp nhận. Guideline thường mang tính khuyến nghị, nhưng cần ghi rõ nếu một phần của nó là bắt buộc do được policy, standard, hợp đồng hoặc yêu cầu pháp lý viện dẫn.

Procedure mô tả ai làm gì, theo thứ tự nào, dùng hệ thống hoặc biểu mẫu nào và lưu bằng chứng ở đâu. Quy trình giúp tiêu chuẩn trở thành công việc thực tế. Nếu chỉ có tiêu chuẩn mà không có quy trình, nhân viên có thể biết yêu cầu nhưng không biết cách thực hiện và xử lý trường hợp ngoại lệ.

Một số tổ chức còn dùng các loại tài liệu khác như baseline (cấu hình nền), playbook (kịch bản thao tác), checklist (danh sách kiểm tra), architecture principle (nguyên tắc kiến trúc) hoặc control specification (đặc tả kiểm soát). Chúng nên được định nghĩa trong hệ thống quản lý tài liệu để tránh trùng lặp hoặc mâu thuẫn.

## 3. Quan hệ phân cấp và liên kết giữa các tài liệu

Một cấu trúc thường gặp là:

```mermaid
flowchart TD
    A[Chiến lược và khẩu vị rủi ro] --> B[Policy / Chính sách]
    B --> C[Standard / Tiêu chuẩn]
    C --> D[Procedure / Quy trình]
    C --> E[Guideline / Hướng dẫn]
    D --> F[Biểu mẫu, nhật ký và bằng chứng]
    E --> F
    F --> G[Giám sát, đánh giá và cải tiến]
    G --> A
```

Đây là mô hình định hướng, không phải cấu trúc cứng. Một chính sách có thể được hỗ trợ bởi nhiều tiêu chuẩn; một tiêu chuẩn có thể được thực hiện bằng nhiều quy trình; một quy trình có thể viện dẫn nhiều hướng dẫn hoặc biểu mẫu. Một số tiêu chuẩn kỹ thuật có thể liên kết trực tiếp với chính sách và kiểm soát mà không cần một quy trình riêng.

Điều quan trọng là duy trì quan hệ truy vết. Với mỗi yêu cầu trong policy, doanh nghiệp cần biết tiêu chuẩn nào cụ thể hóa nó, quy trình nào triển khai, kiểm soát nào chứng minh việc tuân thủ và ai chịu trách nhiệm. Nếu một tiêu chuẩn được sửa, cần xác định chính sách, quy trình, hệ thống, hợp đồng và bằng chứng nào bị ảnh hưởng.

### 3.1. Ví dụ về một chuỗi tài liệu

Giả sử chính sách an toàn thông tin nêu nguyên tắc bảo vệ thông tin nhạy cảm:

- **Policy:** Thông tin nhạy cảm phải được bảo vệ trong quá trình lưu trữ và truyền tải; quyền truy cập phải được giới hạn và có thể truy vết.
- **Standard:** Dữ liệu thuộc nhóm nhạy cảm phải được mã hóa bằng cơ chế được phê duyệt khi truyền qua mạng không tin cậy và khi lưu trữ trong hệ thống thuộc phạm vi; khóa mã hóa phải được quản lý theo yêu cầu của tổ chức.
- **Procedure:** Chủ sở hữu dữ liệu phân loại thông tin; đội vận hành yêu cầu và triển khai cấu hình; người kiểm tra xác minh cấu hình; bằng chứng được lưu trong hồ sơ kiểm soát.
- **Guideline:** Khuyến nghị chọn giao thức và cấu hình mã hóa phù hợp với nền tảng, đồng thời tránh tự xây dựng thuật toán mật mã.
- **Evidence:** Kết quả kiểm tra cấu hình, hồ sơ phê duyệt, nhật ký thay đổi và biên bản rà soát.

Chuỗi này giúp người kiểm toán đi từ cam kết cấp tổ chức đến yêu cầu kỹ thuật, hoạt động thực tế và bằng chứng.

## 4. Nguyên tắc xây dựng policy và standard

### 4.1. Xuất phát từ mục tiêu và rủi ro

Không nên tạo tài liệu chỉ vì một tổ chức khác có tài liệu tương tự. Mỗi chính sách hoặc tiêu chuẩn cần giải quyết một nhu cầu quản trị cụ thể: bảo vệ dữ liệu, kiểm soát truy cập, quản lý tài sản, phát triển an toàn, vận hành, ứng phó sự cố, quản lý nhà cung cấp hoặc đáp ứng nghĩa vụ.

Trước khi soạn thảo, cần xác định mục tiêu, bối cảnh, tài sản và quy trình liên quan, kịch bản rủi ro, khẩu vị rủi ro, yêu cầu pháp lý hoặc hợp đồng và kiểm soát hiện có. Những thông tin này giúp lựa chọn mức yêu cầu phù hợp, tránh quy định quá nhẹ so với rủi ro hoặc quá nặng đến mức không thể thực hiện.

### 4.2. Rõ ràng, nhất quán và có thể kiểm tra

Yêu cầu nên dùng từ ngữ đơn nghĩa, xác định đối tượng và điều kiện áp dụng. Tránh các cụm từ mơ hồ như “bảo mật phù hợp”, “thường xuyên”, “kịp thời” hoặc “mật khẩu đủ mạnh” nếu không có tiêu chí hoặc tài liệu tham chiếu giải thích.

Với tiêu chuẩn, cần mô tả cách xác định tuân thủ. Ví dụ, thay vì viết “hệ thống cần được cập nhật thường xuyên”, có thể xác định phạm vi tài sản, mức độ ưu tiên lỗ hổng, thời hạn xử lý theo mức nghiêm trọng, cách phê duyệt ngoại lệ và bằng chứng theo dõi. Các con số cụ thể phải do tổ chức đánh giá và phê duyệt dựa trên rủi ro và năng lực thực tế.

### 4.3. Phù hợp với quy mô và mức độ rủi ro

Yêu cầu phải đủ để bảo vệ mục tiêu nhưng có thể thực hiện, duy trì và kiểm tra. Hệ thống xử lý dữ liệu nhạy cảm hoặc hỗ trợ dịch vụ trọng yếu có thể cần yêu cầu nghiêm ngặt hơn môi trường thử nghiệm cô lập. Nếu áp dụng các mức khác nhau, tiêu chuẩn cần nêu tiêu chí phân loại và ai có quyền xác nhận phạm vi.

### 4.4. Không mâu thuẫn với nghĩa vụ và tài liệu khác

Chính sách và tiêu chuẩn phải được đối chiếu với nghĩa vụ pháp lý, hợp đồng, yêu cầu khách hàng, quy định nội bộ và các chính sách liên quan. Nếu có xung đột, cần có cơ chế xác định yêu cầu ưu tiên và xin ý kiến pháp chế hoặc chức năng có thẩm quyền. Không nên tự ý chọn yêu cầu dễ thực hiện hơn.

### 4.5. Có chủ sở hữu và thẩm quyền rõ ràng

Mỗi tài liệu cần có người chịu trách nhiệm về nội dung, người rà soát chuyên môn, người phê duyệt, phạm vi áp dụng, ngày hiệu lực và chu kỳ rà soát. Người soạn không mặc nhiên có quyền phê duyệt. Chính sách cấp doanh nghiệp thường cần cấp điều hành hoặc cơ quan quản trị được ủy quyền phê duyệt; tiêu chuẩn có thể được CISO hoặc chủ sở hữu lĩnh vực phê duyệt theo ma trận thẩm quyền.

### 4.6. Hỗ trợ ngoại lệ có kiểm soát

Không phải lúc nào hệ thống cũng đáp ứng được tiêu chuẩn ngay lập tức. Cần quy định cách đề nghị ngoại lệ, nội dung đánh giá, người phê duyệt, biện pháp bù đắp, thời hạn và điều kiện rà soát. Ngoại lệ không được dùng để bỏ qua nghĩa vụ bắt buộc. Nếu yêu cầu pháp lý hoặc hợp đồng không thể đáp ứng, cần xử lý theo cơ chế pháp chế và tuân thủ.

## 5. Cấu trúc đề xuất cho một policy

Một chính sách cấp tổ chức thường có các thành phần sau. Tùy mức độ phức tạp, có thể gộp hoặc tách các phần, nhưng cần bảo đảm nội dung dễ hiểu và có thể quản lý.

| Thành phần | Nội dung |
|---|---|
| Mục đích | Vì sao chính sách được ban hành và rủi ro/mục tiêu nào cần quản trị |
| Phạm vi | Pháp nhân, đơn vị, nhân sự, hệ thống, dữ liệu, địa điểm và bên thứ ba thuộc phạm vi |
| Nguyên tắc và yêu cầu | Cam kết, yêu cầu bắt buộc và kết quả cần đạt |
| Vai trò và trách nhiệm | Chủ sở hữu chính sách, người thực hiện, người giám sát, người phê duyệt và tuyến báo cáo |
| Tuân thủ | Cách xử lý khi không đáp ứng, trách nhiệm báo cáo và hậu quả theo quy định tổ chức |
| Ngoại lệ | Điều kiện, quy trình, thẩm quyền, thời hạn và biện pháp bù đắp |
| Liên kết tài liệu | Tiêu chuẩn, quy trình, hướng dẫn và tài liệu liên quan |
| Quản lý tài liệu | Mã tài liệu, phiên bản, người lập/rà soát/phê duyệt, ngày hiệu lực và chu kỳ rà soát |

Chính sách nên dùng ngôn ngữ ổn định và tập trung vào yêu cầu quản trị. Chi tiết cấu hình, danh sách sản phẩm hoặc thao tác thay đổi thường xuyên nên nằm trong tiêu chuẩn, quy trình hoặc tài liệu kỹ thuật được kiểm soát riêng.

## 6. Cấu trúc đề xuất cho một standard

Tiêu chuẩn cần chuyển nguyên tắc thành yêu cầu cụ thể. Một cấu trúc tham khảo:

| Thành phần | Nội dung |
|---|---|
| Mục tiêu và liên kết | Chính sách, rủi ro và kiểm soát mà tiêu chuẩn hỗ trợ |
| Phạm vi và đối tượng | Loại hệ thống, dữ liệu, tài khoản, người dùng, môi trường hoặc nhà cung cấp áp dụng |
| Thuật ngữ và định nghĩa | Cách hiểu các khái niệm có thể gây nhầm lẫn |
| Yêu cầu bắt buộc | Các điều kiện cần đáp ứng, viết rõ và có thể xác minh |
| Mức hoặc profile | Các mức yêu cầu theo phân loại tài sản hoặc bối cảnh rủi ro |
| Cách xác minh | Phương pháp kiểm tra, nguồn bằng chứng và tiêu chí đạt |
| Trách nhiệm | Chủ sở hữu tiêu chuẩn, đơn vị triển khai, người kiểm tra và người phê duyệt ngoại lệ |
| Ngoại lệ | Cách đánh giá, phê duyệt, ghi nhận, thời hạn và rà soát |
| Tài liệu tham chiếu | Chính sách, quy trình, hướng dẫn, chuẩn bên ngoài và baseline liên quan |
| Lịch sử phiên bản | Ngày hiệu lực, thay đổi, người rà soát và phê duyệt |

Mỗi yêu cầu nên có mã hoặc định danh ổn định nếu cần theo dõi qua nhiều tài liệu. Định danh giúp ánh xạ yêu cầu với kiểm soát, hệ thống, bằng chứng, phát hiện và kế hoạch khắc phục.

### 6.1. Viết yêu cầu tiêu chuẩn có thể kiểm tra

Một yêu cầu tốt nên xác định:

1. **Đối tượng:** thành phần nào phải tuân thủ?
2. **Hành động hoặc trạng thái:** cần làm gì hoặc phải đạt trạng thái nào?
3. **Điều kiện:** trong tình huống hoặc phạm vi nào?
4. **Mức yêu cầu:** mức tối thiểu, thời hạn hoặc tiêu chí nào áp dụng?
5. **Bằng chứng:** kiểm tra bằng cách nào?

Ví dụ, yêu cầu “Tài khoản quản trị phải được bảo vệ an toàn” khó kiểm tra. Có thể cụ thể hóa thành nhiều yêu cầu: mỗi người quản trị dùng danh tính riêng; xác thực đa yếu tố được bật; quyền được cấp theo nhiệm vụ; hoạt động đặc quyền được ghi nhật ký; quyền được rà soát theo chu kỳ do tổ chức phê duyệt. Cần nêu phạm vi hệ thống, ngoại lệ và cách xác minh cho từng yêu cầu.

## 7. Quy trình xây dựng và phê duyệt

```mermaid
flowchart TD
    A[Nhận diện nhu cầu và rủi ro] --> B[Xác định mục tiêu và phạm vi]
    B --> C[Thu thập nghĩa vụ và thực tiễn hiện tại]
    C --> D[Soạn policy hoặc standard]
    D --> E[Rà soát với các bên liên quan]
    E --> F[Kiểm tra khả thi và khả năng xác minh]
    F --> G[Phê duyệt đúng thẩm quyền]
    G --> H[Ban hành và truyền thông]
    H --> I[Triển khai, giám sát và lưu bằng chứng]
    I --> J[Rà soát, cập nhật hoặc thu hồi]
    J --> A
```

### Bước 1. Xác định nhu cầu

Nhu cầu có thể xuất phát từ chiến lược, đánh giá rủi ro, sự cố, phát hiện kiểm toán, thay đổi công nghệ, yêu cầu khách hàng, nghĩa vụ mới hoặc thiếu nhất quán giữa các đơn vị. Ghi rõ vấn đề và kết quả mong đợi trước khi quyết định cần tạo mới hay cập nhật tài liệu hiện có.

### Bước 2. Xác định mục tiêu và phạm vi

Làm rõ mục tiêu, đối tượng, đơn vị, hệ thống, dữ liệu, địa điểm, nhà cung cấp và giai đoạn vòng đời áp dụng. Nếu tiêu chuẩn có nhiều profile, xác định tiêu chí phân loại và người xác nhận cấp độ.

### Bước 3. Thu thập yêu cầu và đánh giá khoảng trống

Đối chiếu chính sách hiện hành, nghĩa vụ pháp lý và hợp đồng, tiêu chuẩn ngành hoặc khuôn khổ được lựa chọn, kiểm soát hiện có và năng lực thực hiện. Xác định mâu thuẫn, khoảng trống và những điểm cần quyết định.

### Bước 4. Soạn thảo

Viết yêu cầu theo đúng cấp tài liệu. Policy nêu nguyên tắc, trách nhiệm và thẩm quyền; standard nêu yêu cầu cụ thể; guideline đưa khuyến nghị; procedure nêu trình tự công việc. Liên kết tài liệu mới với tài liệu liên quan để tránh tạo hai nguồn quy định cùng một vấn đề.

### Bước 5. Rà soát liên chức năng

Tham vấn chủ sở hữu nghiệp vụ, dữ liệu, hệ thống, CISO, quản trị rủi ro, pháp chế, tuân thủ, nhân sự, mua sắm và vận hành. Kiểm tra thuật ngữ, phạm vi, tính khả thi, tác động chi phí, ngoại lệ, trách nhiệm và khả năng thu thập bằng chứng.

### Bước 6. Kiểm tra khả thi và khả năng xác minh

Thử áp dụng yêu cầu với một số hệ thống hoặc quy trình đại diện. Xác định liệu đơn vị có hiểu yêu cầu giống nhau không, có công cụ để thực hiện không và người kiểm tra có thể xác định tuân thủ không. Sửa yêu cầu mơ hồ hoặc không khả thi trước khi trình phê duyệt.

### Bước 7. Phê duyệt

Trình đúng cấp theo ma trận thẩm quyền. Hồ sơ phê duyệt nên nêu mục tiêu, căn cứ, thay đổi chính, tác động, chi phí, rủi ro, phạm vi, ngày hiệu lực và cơ chế ngoại lệ. Ghi lại quyết định và phiên bản được phê duyệt.

### Bước 8. Ban hành và truyền thông

Đưa tài liệu vào kho có kiểm soát, thông báo đến đối tượng áp dụng, cung cấp hướng dẫn và đào tạo khi cần. Đơn vị cần biết nơi tìm phiên bản có hiệu lực, thời điểm áp dụng và đầu mối giải đáp.

### Bước 9. Triển khai và giám sát

Chuyển yêu cầu thành nhiệm vụ, kiểm soát và trách nhiệm. Theo dõi mức độ áp dụng, ngoại lệ, vấn đề, phát hiện và bằng chứng. Nếu yêu cầu không thể thực hiện, cần ghi nhận khoảng trống và xử lý theo quy trình ngoại lệ hoặc kế hoạch khắc phục.

### Bước 10. Rà soát, cập nhật hoặc thu hồi

Rà soát theo chu kỳ và khi có thay đổi quan trọng. Khi thay thế tài liệu, cần chỉ rõ phiên bản mới, thời điểm hết hiệu lực của phiên bản cũ, các quy trình bị ảnh hưởng và hành động chuyển tiếp.

## 8. Quản lý ngoại lệ đối với policy và standard

Ngoại lệ là sự chấp thuận có kiểm soát cho phép một đối tượng không đáp ứng một yêu cầu cụ thể trong phạm vi và thời gian xác định. Ngoại lệ cần được quản trị như một rủi ro, không phải cách bỏ qua tài liệu.

Một yêu cầu ngoại lệ nên có:

- tài liệu, điều khoản và hệ thống hoặc quy trình bị ảnh hưởng;
- lý do không thể đáp ứng và thời hạn dự kiến để khắc phục;
- kịch bản rủi ro, tác động và mức rủi ro còn lại;
- biện pháp bù đắp và giới hạn vận hành;
- chủ sở hữu rủi ro, người đề xuất và cấp phê duyệt;
- ngày bắt đầu, ngày hết hạn và chu kỳ rà soát;
- điều kiện thu hồi ngoại lệ hoặc kích hoạt escalation;
- bằng chứng cho thấy biện pháp bù đắp đang hoạt động.

Ngoại lệ phải được phê duyệt bởi người có thẩm quyền đối với mức rủi ro liên quan. CISO có thể đánh giá chuyên môn và đề xuất biện pháp, nhưng không mặc nhiên có quyền chấp nhận mọi rủi ro kinh doanh. Ngoại lệ không được dùng để miễn trừ nghĩa vụ pháp lý, hợp đồng hoặc yêu cầu bắt buộc mà doanh nghiệp không có quyền miễn.

Khi ngoại lệ hết hạn, chủ sở hữu cần hoàn tất khắc phục, xin gia hạn có căn cứ hoặc dừng hoạt động liên quan theo quyết định. Ngoại lệ kéo dài nhiều lần cần được xem xét như dấu hiệu tiêu chuẩn không phù hợp, thiếu nguồn lực hoặc trách nhiệm chưa rõ.

## 9. Ví dụ: xây dựng policy và standard về kiểm soát truy cập

Một doanh nghiệp xử lý dữ liệu khách hàng trên nhiều hệ thống nội bộ và nền tảng đám mây. Đánh giá rủi ro phát hiện tài khoản đặc quyền có quyền rộng, một số tài khoản dùng chung và việc rà soát quyền chưa đồng đều.

**Chính sách kiểm soát truy cập** đặt ra cam kết cấp doanh nghiệp: quyền truy cập phải dựa trên nhu cầu công việc, được phê duyệt bởi chủ sở hữu có thẩm quyền, được rà soát và thu hồi khi không còn cần thiết. Tài khoản đặc quyền phải được kiểm soát chặt và hoạt động quan trọng có thể truy vết.

**Tiêu chuẩn kiểm soát truy cập** cụ thể hóa yêu cầu cho từng nhóm đối tượng. Ví dụ:

| Nhóm yêu cầu | Nội dung tiêu chuẩn minh họa | Bằng chứng có thể kiểm tra |
|---|---|---|
| Danh tính | Người dùng và quản trị viên có danh tính riêng; tài khoản dùng chung chỉ được phép trong trường hợp ngoại lệ được phê duyệt | Danh sách tài khoản, hồ sơ cấp quyền và ngoại lệ |
| Xác thực | Tài khoản đặc quyền và truy cập từ xa vào hệ thống thuộc phạm vi phải dùng xác thực đa yếu tố theo profile đã duyệt | Cấu hình định danh, kết quả kiểm tra xác thực |
| Quyền hạn | Quyền được cấp theo nhiệm vụ và mức tối thiểu; quyền đặc quyền có giới hạn và được kiểm soát | Ma trận quyền, hồ sơ phê duyệt, cấu hình vai trò |
| Rà soát | Quyền được rà soát theo chu kỳ dựa trên mức độ trọng yếu và rủi ro | Biên bản rà soát, danh sách quyền được xác nhận |
| Thu hồi | Quyền phải được thu hồi khi người dùng rời tổ chức hoặc thay đổi vai trò theo thời hạn được quy định | Nhật ký thu hồi, dữ liệu từ hệ thống nhân sự và định danh |
| Nhật ký | Hoạt động đặc quyền cần được ghi nhận và bảo vệ để hỗ trợ giám sát, điều tra | Nhật ký, cấu hình lưu giữ và kết quả kiểm tra |

**Quy trình quản lý quyền** quy định người dùng gửi yêu cầu, quản lý phê duyệt, chủ sở hữu hệ thống cấp quyền, bộ phận vận hành ghi nhận và chủ sở hữu rà soát theo lịch. **Hướng dẫn** có thể đề xuất cách thiết kế vai trò hoặc cách thực hiện rà soát hiệu quả.

Khi một hệ thống cũ chưa hỗ trợ xác thực đa yếu tố, chủ sở hữu hệ thống cần đề xuất ngoại lệ với đánh giá rủi ro, biện pháp bù đắp, kế hoạch nâng cấp và thời hạn. Người có thẩm quyền phê duyệt trong giới hạn được giao. CISO theo dõi rủi ro và báo cáo nếu ngoại lệ vượt ngưỡng hoặc không được xử lý đúng hạn.

## 10. Ánh xạ policy và standard với rủi ro, kiểm soát và bằng chứng

Để chứng minh tài liệu có hiệu lực, doanh nghiệp cần duy trì mối liên kết giữa yêu cầu và hoạt động. Một cách đơn giản là dùng ma trận truy vết:

| Chính sách | Tiêu chuẩn | Kiểm soát/quy trình | Chủ sở hữu | Bằng chứng |
|---|---|---|---|---|
| Chính sách quản lý tài sản | Tiêu chuẩn kiểm kê và phân loại tài sản | Quy trình đăng ký, cập nhật và thu hồi tài sản | Chủ sở hữu tài sản / IT | Danh mục tài sản, biên bản đối chiếu |
| Chính sách kiểm soát truy cập | Tiêu chuẩn xác thực và phân quyền | Quy trình cấp, rà soát, thu hồi quyền | Chủ sở hữu hệ thống / IAM | Hồ sơ phê duyệt, cấu hình, nhật ký rà soát |
| Chính sách bảo vệ dữ liệu | Tiêu chuẩn mã hóa và xử lý dữ liệu | Quy trình phân loại, truyền, lưu và xóa dữ liệu | Chủ sở hữu dữ liệu | Hồ sơ phân loại, kết quả kiểm tra cấu hình |
| Chính sách quản lý lỗ hổng | Tiêu chuẩn ưu tiên và thời hạn xử lý | Quy trình quét, phân loại, khắc phục và xác minh | Chủ sở hữu hệ thống / vận hành | Báo cáo quét, ticket, kết quả kiểm tra lại |
| Chính sách quản lý nhà cung cấp | Tiêu chuẩn đánh giá nhà cung cấp theo mức trọng yếu | Quy trình thẩm định, theo dõi và kết thúc hợp đồng | Chủ sở hữu hợp đồng / mua sắm | Hồ sơ đánh giá, điều khoản, báo cáo giám sát |

Ma trận truy vết giúp trả lời: yêu cầu này bắt nguồn từ đâu, ai thực hiện, kiểm soát nào đáp ứng và bằng chứng nào chứng minh. Nó cũng hỗ trợ đánh giá tác động khi một chính sách hoặc tiêu chuẩn thay đổi.

## 11. Quản lý phiên bản và vòng đời tài liệu

Policy và standard cần được quản lý như tài sản thông tin có chủ sở hữu. Một kho tài liệu có kiểm soát nên hỗ trợ:

- định danh duy nhất, tên, chủ sở hữu, phạm vi và trạng thái tài liệu;
- phiên bản, ngày soạn, ngày rà soát, ngày phê duyệt và ngày hiệu lực;
- lịch sử thay đổi và lý do sửa đổi;
- phân quyền đọc, sửa, phê duyệt và ban hành;
- liên kết đến tài liệu thay thế, quy trình và kiểm soát liên quan;
- thông báo cho người bị ảnh hưởng khi có phiên bản mới;
- lưu trữ phiên bản cũ để truy vết, đồng thời ngăn người dùng nhầm với phiên bản hiện hành.

Rà soát định kỳ nên được bổ sung bằng các sự kiện kích hoạt: thay đổi pháp luật hoặc hợp đồng, sự cố nghiêm trọng, phát hiện kiểm toán, công nghệ mới, sáp nhập, thay đổi nhà cung cấp, thay đổi khẩu vị rủi ro hoặc nhiều ngoại lệ phát sinh. Tần suất cụ thể do tổ chức xác định theo mức độ rủi ro và quy định nội bộ.

Khi sửa tài liệu, cần đánh giá tác động đến hệ thống, hợp đồng, quy trình, đào tạo, biểu mẫu, chỉ số và bằng chứng. Không nên chỉ thay nội dung trong kho mà không thông báo hoặc chuyển đổi cách thực hiện.

## 12. Triển khai và thúc đẩy tuân thủ

Ban hành tài liệu không đồng nghĩa với việc nhân viên đã hiểu hoặc tổ chức đã tuân thủ. Triển khai cần có kế hoạch chuyển đổi từ yêu cầu sang thực tế:

1. Xác định đối tượng cần biết và nhóm phải trực tiếp thực hiện.
2. Truyền thông mục tiêu, phạm vi, ngày hiệu lực và trách nhiệm.
3. Cung cấp quy trình, hướng dẫn, công cụ và biểu mẫu phù hợp.
4. Đào tạo theo vai trò; kiểm tra mức hiểu đối với yêu cầu trọng yếu.
5. Chỉ định chủ sở hữu kiểm soát và nguồn lực triển khai.
6. Xác định thời hạn chuyển tiếp và xử lý khoảng trống hiện tại.
7. Giám sát tuân thủ, ngoại lệ và vấn đề phát sinh.
8. Cập nhật tài liệu khi yêu cầu không còn phù hợp hoặc khó áp dụng.

Việc thúc đẩy tuân thủ cần kết hợp hỗ trợ và trách nhiệm. Nếu một yêu cầu liên tục bị vi phạm, cần tìm hiểu nguyên nhân: nhân viên chưa hiểu, quy trình khó dùng, công cụ thiếu, yêu cầu mâu thuẫn hay quản lý không thực thi. Chỉ nhắc nhở hoặc xử phạt mà không xử lý nguyên nhân có thể không cải thiện rủi ro.

## 13. Đo lường hiệu quả policy và standard

Không nên đánh giá chất lượng tài liệu bằng số lượng chính sách đã ban hành. Cần xem xét liệu tài liệu có giúp giảm rủi ro, làm rõ trách nhiệm và tạo ra kiểm soát vận hành được hay không.

| Nhóm chỉ số | Ví dụ | Ý nghĩa |
|---|---|---|
| Mức bao phủ | Tỷ lệ hệ thống hoặc đơn vị thuộc phạm vi đã được xác định và có chủ sở hữu | Cho biết yêu cầu đã đến đúng đối tượng chưa |
| Mức độ hiểu | Kết quả đào tạo, khảo sát hiểu biết hoặc kiểm tra theo vai trò | Cho biết người thực hiện có hiểu yêu cầu không |
| Tuân thủ | Tỷ lệ yêu cầu đạt, số phát hiện, số ngoại lệ và thời gian tồn tại | Cho biết khoảng cách giữa tài liệu và thực tế |
| Hiệu lực kiểm soát | Kết quả kiểm tra, số lần kiểm soát thất bại, tác động rủi ro | Cho biết yêu cầu có giảm rủi ro như dự kiến không |
| Quản lý tài liệu | Tỷ lệ tài liệu được rà soát đúng hạn, số tài liệu trùng hoặc mâu thuẫn | Cho biết hệ thống tài liệu có được duy trì không |
| Ngoại lệ | Số ngoại lệ quá hạn, gia hạn lặp lại hoặc thiếu biện pháp bù đắp | Cho biết tiêu chuẩn có phù hợp và được thực hiện không |
| Cải tiến | Thời gian xử lý phát hiện, số vấn đề tái diễn và mức giảm rủi ro | Cho biết tổ chức có học từ kết quả giám sát không |

Mỗi chỉ số cần định nghĩa, nguồn dữ liệu, chủ sở hữu, tần suất và ngưỡng hành động. Tỷ lệ tuân thủ cao không tự động chứng minh rủi ro thấp nếu yêu cầu không bao phủ đúng tài sản hoặc cách kiểm tra không hiệu quả. Nên kết hợp chỉ số với kiểm tra thực tế, sự cố và đánh giá độc lập.

## 14. Những sai lầm thường gặp

- **Nhầm policy với standard:** chính sách chứa quá nhiều thông số kỹ thuật hoặc tiêu chuẩn chỉ lặp lại nguyên tắc chung. Cần giữ đúng vai trò và mức chi tiết của từng loại tài liệu.
- **Viết yêu cầu mơ hồ:** dùng từ “phù hợp”, “thường xuyên” hoặc “kịp thời” mà không có tiêu chí. Cần xác định phạm vi, điều kiện, mức yêu cầu và cách xác minh.
- **Sao chép tài liệu mẫu:** đưa yêu cầu không phù hợp với quy mô, công nghệ, nghĩa vụ hoặc khẩu vị rủi ro. Cần đánh giá bối cảnh và thử áp dụng.
- **Không xác định chủ sở hữu:** không ai chịu trách nhiệm cập nhật hoặc giải thích tài liệu. Cần chỉ định chủ sở hữu và người phê duyệt.
- **Tài liệu không liên kết với kiểm soát:** yêu cầu tồn tại nhưng không có quy trình, người thực hiện hoặc bằng chứng. Cần duy trì ma trận truy vết.
- **Ban hành mà không triển khai:** nhân viên không được truyền thông hoặc đào tạo, công cụ không hỗ trợ yêu cầu. Cần có kế hoạch chuyển đổi và giám sát.
- **Ngoại lệ vô thời hạn:** hệ thống không đáp ứng tiêu chuẩn nhưng không có kế hoạch hoặc ngày rà soát. Cần giới hạn phạm vi và thời gian, đánh giá rủi ro và biện pháp bù đắp.
- **Không rà soát khi bối cảnh thay đổi:** tài liệu lỗi thời sau sự cố, thay đổi công nghệ hoặc nghĩa vụ. Cần có chu kỳ và sự kiện kích hoạt rà soát.
- **Đo số lượng thay vì hiệu quả:** nhiều tài liệu được ban hành nhưng rủi ro không giảm. Cần theo dõi hiệu lực kiểm soát và kết quả thực tế.

## 15. Câu hỏi kiểm tra trước khi ban hành

Trước khi phê duyệt một policy hoặc standard, người soạn và người rà soát có thể kiểm tra:

1. Tài liệu giải quyết mục tiêu hoặc rủi ro nào của doanh nghiệp?
2. Tài liệu có đúng loại: policy, standard, guideline hay procedure không?
3. Phạm vi, đối tượng, điều kiện áp dụng và thuật ngữ đã rõ chưa?
4. Yêu cầu có nhất quán với khẩu vị rủi ro, nghĩa vụ và chính sách khác không?
5. Yêu cầu bắt buộc có đủ cụ thể để triển khai và kiểm tra không?
6. Đơn vị có công cụ, năng lực, ngân sách và thời gian để đáp ứng không?
7. Ai là chủ sở hữu, người rà soát và người phê duyệt?
8. Ngoại lệ được đánh giá, phê duyệt, giới hạn thời gian và theo dõi thế nào?
9. Quy trình, hướng dẫn, kiểm soát và bằng chứng nào hỗ trợ tài liệu?
10. Khi nào tài liệu cần được rà soát, cập nhật hoặc thu hồi?

Nếu một yêu cầu chưa thể xác minh, cần bổ sung tiêu chí hoặc chỉ rõ nguồn tham chiếu. Nếu yêu cầu chưa khả thi, cần xử lý khoảng trống và rủi ro trước khi ban hành hoặc thiết lập lộ trình có phê duyệt.

## Kết luận

Policy và standard là hai tầng tài liệu bổ trợ nhau trong hệ thống quản trị an toàn thông tin. Chính sách thiết lập cam kết, nguyên tắc, phạm vi và trách nhiệm; tiêu chuẩn chuyển những nguyên tắc đó thành yêu cầu bắt buộc, cụ thể và có thể kiểm tra. Guideline hỗ trợ lựa chọn cách làm, còn procedure mô tả trình tự thực hiện. Khi các tài liệu được xây dựng dựa trên mục tiêu và rủi ro, phê duyệt đúng thẩm quyền, liên kết với kiểm soát và bằng chứng, triển khai đến đúng đối tượng và rà soát theo thay đổi, doanh nghiệp có thể quản trị yêu cầu nhất quán và theo dõi được rủi ro còn lại.
