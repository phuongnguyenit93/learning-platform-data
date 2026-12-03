# Security review milestone

Một dự án có thể hoàn thành đúng tiến độ, đáp ứng yêu cầu nghiệp vụ và vượt qua kiểm thử chức năng nhưng vẫn tạo ra rủi ro an toàn thông tin nếu thiết kế, cấu hình hoặc cách vận hành chưa được xem xét đầy đủ. Ví dụ, một ứng dụng mới có thể xử lý dữ liệu nhạy cảm nhưng chưa giới hạn quyền truy cập; một tích hợp với nhà cung cấp có thể truyền dữ liệu qua kênh chưa được bảo vệ; hoặc một dịch vụ đã sẵn sàng phát hành nhưng chưa có phương án giám sát và ứng phó sự cố.

**Security review milestone (mốc rà soát an toàn thông tin)** là điểm kiểm tra được xác định trong vòng đời dự án hoặc sản phẩm, tại đó nhóm có trách nhiệm đánh giá các yêu cầu, rủi ro, kiểm soát và bằng chứng an toàn thông tin trước khi cho phép chuyển sang giai đoạn tiếp theo. Mốc rà soát tạo cơ hội phát hiện vấn đề khi còn có thể xử lý với chi phí và ảnh hưởng thấp hơn, đồng thời cung cấp căn cứ cho quyết định tiếp tục, tiếp tục có điều kiện, trì hoãn hoặc dừng.

Mốc rà soát không phải một cuộc kiểm tra duy nhất ở cuối dự án. Các rủi ro thay đổi theo vòng đời: từ ý tưởng, xác định yêu cầu, thiết kế, phát triển, kiểm thử, triển khai đến vận hành và kết thúc dịch vụ. Vì vậy, dự án cần xác định các mốc phù hợp với mức độ rủi ro, tính chất dữ liệu, công nghệ, nhà cung cấp và mức độ thay đổi. Mỗi mốc cần có mục tiêu, tiêu chí, người tham gia, bằng chứng và thẩm quyền quyết định rõ ràng.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích vai trò của security review milestone trong quản trị dự án và sản phẩm.
- Phân biệt mốc rà soát an toàn thông tin với kiểm thử bảo mật hoặc phê duyệt phát hành.
- Xác định các giai đoạn dự án cần rà soát dựa trên rủi ro và thay đổi.
- Xây dựng tiêu chí đầu vào, tiêu chí đầu ra và bằng chứng cho từng mốc.
- Phân công trách nhiệm giữa chủ sở hữu sản phẩm, dự án, an toàn thông tin, vận hành và các bên liên quan.
- Đánh giá phát hiện, rủi ro còn lại và điều kiện tiếp tục dự án.
- Quản lý ngoại lệ, quyết định chấp nhận rủi ro và hành động khắc phục.
- Theo dõi các cam kết sau phát hành và cập nhật rà soát khi sản phẩm thay đổi.

## 1. Security review milestone là gì?

Security review milestone là một điểm kiểm soát trong kế hoạch dự án hoặc vòng đời sản phẩm, nơi nhóm đánh giá xác định liệu các yêu cầu và rủi ro an toàn thông tin của giai đoạn hiện tại đã được xử lý ở mức phù hợp hay chưa. Kết quả được dùng để ra quyết định chuyển giai đoạn hoặc cho phép một hoạt động quan trọng như phê duyệt thiết kế, bắt đầu kiểm thử, triển khai môi trường thật hay phát hành sản phẩm.

Một mốc rà soát có thể gồm nhiều hoạt động: xem xét tài liệu, phỏng vấn, đánh giá kiến trúc, threat modeling, kiểm tra cấu hình, xem kết quả kiểm thử, rà soát hợp đồng hoặc xác minh bằng chứng vận hành. Phạm vi tùy thuộc mục tiêu của mốc và mức rủi ro.

### 1.1. Mục đích

- **Phát hiện sớm:** tìm khoảng trống bảo mật trước khi chúng trở thành phụ thuộc khó thay đổi.
- **Liên kết với rủi ro:** bảo đảm quyết định dự án xem xét tác động đến dữ liệu, dịch vụ, khách hàng và nghĩa vụ.
- **Làm rõ trách nhiệm:** xác định ai xử lý phát hiện, ai chấp nhận rủi ro và ai có quyền cho phép chuyển giai đoạn.
- **Tạo bằng chứng:** lưu hồ sơ về yêu cầu, đánh giá, kiểm thử, quyết định và điều kiện.
- **Quản lý thay đổi:** rà soát lại khi phạm vi, kiến trúc, dữ liệu hoặc nhà cung cấp thay đổi.
- **Hỗ trợ phát hành an toàn:** xác nhận các điều kiện cần thiết cho triển khai và vận hành đã sẵn sàng.

### 1.2. Phân biệt các hoạt động liên quan

| Hoạt động | Câu hỏi chính | Đầu ra |
|---|---|---|
| Security review milestone | Dự án có đủ cơ sở để chuyển giai đoạn theo tiêu chí an toàn thông tin không? | Kết quả rà soát, phát hiện, quyết định và điều kiện |
| Security testing | Thành phần hoặc hệ thống có điểm yếu nào theo phạm vi kiểm thử? | Kết quả quét, kiểm thử xâm nhập, kiểm thử mã hoặc cấu hình |
| Architecture review | Thiết kế có đáp ứng nguyên tắc và yêu cầu bảo mật không? | Nhận xét kiến trúc, rủi ro và quyết định thiết kế |
| Threat modeling | Tài sản, luồng dữ liệu, ranh giới tin cậy và mối đe dọa nào cần xử lý? | Mô hình đe dọa và biện pháp giảm thiểu |
| Release approval | Sản phẩm có đáp ứng điều kiện phát hành tổng thể không? | Quyết định phát hành theo thẩm quyền |
| Operational readiness review | Đội vận hành có đủ năng lực, quy trình và công cụ để duy trì dịch vụ không? | Xác nhận sẵn sàng vận hành và các điều kiện còn mở |

Các hoạt động có thể được tổ chức trong cùng một cuộc họp hoặc quy trình, nhưng cần giữ rõ mục tiêu và tiêu chí của từng phần. Một báo cáo kiểm thử bảo mật không tự động chứng minh mọi rủi ro dự án đã được quản lý; một biên bản phê duyệt phát hành cũng không thay thế bằng chứng kỹ thuật.

### 1.3. Mốc rà soát phải tương xứng với rủi ro

Một thay đổi giao diện không xử lý dữ liệu nhạy cảm có thể chỉ cần rà soát nhẹ. Một sản phẩm mới lưu dữ liệu khách hàng, kết nối với hệ thống thanh toán hoặc cho nhà cung cấp truy cập môi trường sản xuất cần rà soát sâu hơn. Mức độ rà soát nên dựa trên:

- Mức nhạy cảm và khối lượng dữ liệu.
- Mức độ quan trọng của dịch vụ đối với hoạt động.
- Quyền truy cập và mức đặc quyền.
- Mức độ phức tạp của kiến trúc và tích hợp.
- Công nghệ mới hoặc thành phần bên thứ ba.
- Mức độ thay đổi so với thiết kế đã được phê duyệt.
- Nghĩa vụ pháp lý, quản lý, hợp đồng và cam kết khách hàng.
- Lịch sử sự cố, phát hiện và điểm yếu đã biết.

## 2. Tích hợp mốc rà soát vào vòng đời dự án

Mốc rà soát cần được đặt tại thời điểm có quyết định quan trọng, khi thông tin đã đủ để đánh giá và trước khi nhóm tạo ra cam kết khó đảo ngược. Nếu rà soát quá sớm, chưa có thiết kế hoặc bằng chứng; nếu quá muộn, việc sửa có thể gây trễ tiến độ hoặc tăng chi phí.

### 2.1. Các giai đoạn điển hình

| Giai đoạn | Trọng tâm an toàn thông tin | Ví dụ đầu ra |
|---|---|---|
| Ý tưởng và khởi tạo | Phân loại dự án, mục tiêu, dữ liệu, tác động và nghĩa vụ sơ bộ | Đánh giá rủi ro ban đầu, phân loại mức rà soát |
| Yêu cầu và lựa chọn giải pháp | Yêu cầu bảo mật, quyền riêng tư, nhà cung cấp và tiêu chí nghiệm thu | Security requirements, đánh giá nhà cung cấp sơ bộ |
| Thiết kế kiến trúc | Ranh giới tin cậy, luồng dữ liệu, xác thực, phân quyền và mã hóa | Architecture review, threat model |
| Phát triển và cấu hình | Quy trình phát triển an toàn, quản lý bí mật, phụ thuộc và thay đổi | Kết quả code review, kiểm tra cấu hình và quản lý thành phần |
| Kiểm thử và xác minh | Kiểm thử bảo mật, xử lý phát hiện và xác minh kiểm soát | Báo cáo kiểm thử, bằng chứng khắc phục |
| Trước triển khai/phát hành | Sẵn sàng vận hành, giám sát, ứng phó, sao lưu và phê duyệt rủi ro | Release security decision, kế hoạch vận hành |
| Sau phát hành | Theo dõi thực tế, sự cố, thay đổi và điều kiện còn mở | Báo cáo giám sát, rà soát sau triển khai |
| Thay đổi lớn hoặc kết thúc | Đánh giá tác động thay đổi, di chuyển hoặc xóa dữ liệu | Change review, exit/retirement evidence |

Không phải dự án nào cũng cần một cuộc rà soát riêng cho mọi dòng trong bảng. Có thể kết hợp các mốc khi phạm vi nhỏ, nhưng cần bảo đảm các quyết định quan trọng có tiêu chí và bằng chứng phù hợp.

### 2.2. Đặt mốc theo quyết định

Mốc nên gắn với quyết định cụ thể, ví dụ:

- Trước khi phê duyệt ngân sách hoặc chọn nhà cung cấp.
- Trước khi chốt kiến trúc và luồng dữ liệu.
- Trước khi đưa dữ liệu thật vào môi trường kiểm thử.
- Trước khi mở kết nối với hệ thống nội bộ hoặc bên thứ ba.
- Trước khi triển khai lên môi trường sản xuất.
- Trước khi mở rộng người dùng, địa điểm hoặc loại dữ liệu.

Điểm quan trọng là nhóm dự án phải biết mốc nào là bắt buộc, điều kiện nào phải hoàn thành và ai có quyền đưa ra quyết định.

### 2.3. Quy trình tổng quát

<CodeBlock language="mermaid" editable>
flowchart TD
    A["Xác định giai đoạn và phạm vi"] --> B["Thu thập yêu cầu và bằng chứng"]
    B --> C["Đánh giá rủi ro và kiểm soát"]
    C --> D["Ghi nhận phát hiện và khoảng trống"]
    D --> E["Đề xuất khắc phục hoặc điều kiện"]
    E --> F{"Đạt tiêu chí chuyển giai đoạn?"}
    F -->|Có| G["Phê duyệt chuyển giai đoạn"]
    F -->|Có điều kiện| H["Phê duyệt điều kiện và thời hạn"]
    F -->|Không| I["Tạm dừng hoặc điều chỉnh kế hoạch"]
    H --> J["Theo dõi và xác minh điều kiện"]
    I --> B
    G --> K["Lưu hồ sơ và tiếp tục dự án"]
    J --> K
</CodeBlock>

## 3. Xác định phạm vi và phân loại dự án

Trước khi thiết kế mốc, cần hiểu dự án đang tạo hoặc thay đổi điều gì. Phạm vi không chỉ là tên ứng dụng; cần xem xét dữ liệu, quy trình, hạ tầng, người dùng, tích hợp và nhà cung cấp.

### 3.1. Thông tin cần thu thập

- Mục tiêu nghiệp vụ và chủ sở hữu sản phẩm.
- Phạm vi tính năng, dịch vụ và người dùng.
- Loại dữ liệu thu thập, tạo, xử lý, chia sẻ và lưu trữ.
- Pháp nhân, địa điểm và môi trường xử lý.
- Hệ thống nội bộ và bên ngoài có tích hợp.
- Danh sách nhà cung cấp, thư viện, dịch vụ SaaS và thành phần nguồn mở.
- Loại tài khoản, quyền đặc quyền và kênh truy cập từ xa.
- Mức độ quan trọng và thời gian gián đoạn có thể chịu.
- Yêu cầu pháp lý, quản lý, hợp đồng và chính sách nội bộ.
- Các quyết định kiến trúc, giả định và phụ thuộc đã biết.

### 3.2. Phân loại theo mức rủi ro

Tổ chức có thể sử dụng một mô hình phân loại đơn giản:

| Mức | Đặc điểm tham khảo | Cách rà soát |
|---|---|---|
| Cao | Xử lý dữ liệu nhạy cảm, dịch vụ trọng yếu, quyền đặc quyền rộng, tích hợp quan trọng hoặc công nghệ mới có tác động lớn | Rà soát nhiều giai đoạn, có chuyên gia, bằng chứng kỹ thuật và phê duyệt cấp phù hợp |
| Trung bình | Xử lý dữ liệu nội bộ hoặc khách hàng ở phạm vi giới hạn, tích hợp và quyền truy cập có kiểm soát | Rà soát các mốc chính, kiểm tra các kiểm soát trọng yếu và xử lý phát hiện |
| Thấp | Thay đổi nhỏ, dữ liệu ít nhạy cảm, không có quyền truy cập đáng kể và dễ đảo ngược | Rà soát rút gọn, xác nhận phạm vi và các yêu cầu cơ bản |

Ngưỡng phân loại cần được tổ chức định nghĩa. Một dự án nhỏ vẫn có thể thuộc mức cao nếu xử lý dữ liệu đặc biệt nhạy cảm hoặc tạo quyền truy cập vào hệ thống quan trọng.

### 3.3. Xác định thay đổi làm phát sinh rà soát lại

Phân loại ban đầu không có hiệu lực vĩnh viễn. Cần kích hoạt đánh giá lại khi:

- Thêm loại dữ liệu hoặc thay đổi mục đích xử lý.
- Thay đổi kiến trúc, nền tảng, khu vực lưu trữ hoặc luồng dữ liệu.
- Thêm nhà cung cấp, nhà cung cấp phụ hoặc tích hợp mới.
- Mở rộng quyền truy cập, nhóm người dùng hoặc phạm vi dịch vụ.
- Chuyển từ môi trường thử nghiệm sang sản xuất.
- Phát hiện lỗ hổng nghiêm trọng hoặc xảy ra sự cố.
- Thay đổi yêu cầu pháp lý, hợp đồng hoặc tiêu chí bảo mật.
- Có thay đổi lớn về cách triển khai, vận hành hoặc khả năng khôi phục.

## 4. Thiết kế tiêu chí cho từng mốc

Một mốc rà soát có thể được tổ chức theo ba nhóm tiêu chí: điều kiện đầu vào, nội dung đánh giá và điều kiện đầu ra. Tiêu chí cần cụ thể, có thể kiểm chứng và gắn với rủi ro.

### 4.1. Tiêu chí đầu vào

Trước khi bắt đầu rà soát, cần có đủ thông tin để hiểu đối tượng:

- Mô tả dự án và phạm vi đã được xác nhận.
- Chủ sở hữu nghiệp vụ, kỹ thuật và sản phẩm.
- Phân loại dữ liệu và sơ đồ luồng dữ liệu sơ bộ.
- Kiến trúc hoặc thiết kế hiện tại.
- Danh sách tích hợp và nhà cung cấp.
- Yêu cầu an toàn thông tin và nghĩa vụ liên quan.
- Rủi ro đã nhận diện và các quyết định trước đó.
- Phiên bản tài liệu cần được xem xét.

Nếu đầu vào thiếu, nhóm rà soát cần ghi rõ phần chưa có, người cung cấp và thời hạn. Không nên kết luận rằng một nội dung không có rủi ro chỉ vì chưa có thông tin.

### 4.2. Tiêu chí nội dung

Tùy giai đoạn, có thể xem xét:

| Lĩnh vực | Câu hỏi rà soát |
|---|---|
| Quản trị | Có chủ sở hữu, người phê duyệt và cơ chế quản lý rủi ro không? |
| Dữ liệu | Dữ liệu được phân loại, giới hạn mục đích, bảo vệ và lưu giữ thế nào? |
| Danh tính và truy cập | Người dùng, dịch vụ và tài khoản đặc quyền có được xác thực và phân quyền phù hợp không? |
| Kiến trúc | Ranh giới tin cậy, luồng dữ liệu và điểm tích hợp đã được phân tích chưa? |
| Phát triển | Có quản lý mã nguồn, bí mật, phụ thuộc, kiểm thử và thay đổi an toàn không? |
| Hạ tầng | Cấu hình, phân đoạn, bản vá, mã hóa và quản lý nhật ký có phù hợp không? |
| Nhà cung cấp | Phạm vi dịch vụ, quyền truy cập, trách nhiệm và bằng chứng đã được đánh giá chưa? |
| Kiểm thử | Phát hiện có được phân loại, khắc phục hoặc chấp nhận theo thẩm quyền không? |
| Vận hành | Có giám sát, ứng phó sự cố, sao lưu, phục hồi và hỗ trợ không? |
| Tuân thủ | Nghĩa vụ áp dụng và cam kết hợp đồng đã được xác định chưa? |

### 4.3. Tiêu chí đầu ra

Kết quả rà soát cần cho biết:

- Phạm vi và phiên bản được đánh giá.
- Các tiêu chí đã kiểm tra và bằng chứng tham chiếu.
- Phát hiện, mức độ và tác động.
- Khoảng trống chưa xử lý và giả định.
- Hành động khắc phục, chủ sở hữu và thời hạn.
- Rủi ro còn lại và phương án xử lý.
- Điều kiện chuyển giai đoạn hoặc điều kiện phát hành.
- Người rà soát, người phê duyệt và ngày quyết định.

## 5. Mốc rà soát theo vòng đời

### 5.1. Mốc khởi tạo và xác định yêu cầu

Ở giai đoạn khởi tạo, mục tiêu là xác định mức độ rủi ro sơ bộ và yêu cầu an toàn thông tin cần đưa vào phạm vi dự án. Nếu đợi đến cuối dự án mới hỏi về dữ liệu, nghĩa vụ hoặc quyền truy cập, thiết kế có thể đã cố định.

Các câu hỏi cần xem:

- Sản phẩm giải quyết mục tiêu nghiệp vụ nào?
- Có dữ liệu cá nhân, dữ liệu nhạy cảm hoặc dữ liệu quan trọng không?
- Ai là chủ sở hữu dữ liệu và dịch vụ?
- Có nhà cung cấp hoặc bên thứ ba tham gia không?
- Dịch vụ ảnh hưởng đến quy trình trọng yếu nào?
- Có nghĩa vụ hoặc cam kết đặc thù không?
- Những rủi ro ban đầu nào cần được phân tích sâu?

Đầu ra có thể gồm phân loại dự án, đánh giá rủi ro sơ bộ, yêu cầu bảo mật cấp cao, danh sách bên liên quan và kế hoạch các mốc rà soát.

### 5.2. Mốc yêu cầu và lựa chọn nhà cung cấp

Yêu cầu bảo mật cần được đưa vào tài liệu yêu cầu, tiêu chí lựa chọn và điều kiện nghiệm thu. Nếu mua dịch vụ bên ngoài, cần thực hiện thẩm định phù hợp với mức rủi ro.

Nội dung xem xét:

- Yêu cầu xác thực, phân quyền, mã hóa và nhật ký.
- Yêu cầu lưu giữ, xuất, trả và xóa dữ liệu.
- Vị trí xử lý và quyền truy cập của nhà cung cấp.
- Thông báo sự cố, thời hạn và cơ chế phối hợp.
- Bằng chứng đảm bảo, quyền kiểm tra và xử lý phát hiện.
- Nhà cung cấp phụ và thay đổi trong chuỗi cung ứng.
- SLA, liên tục kinh doanh và kế hoạch thoát.

Đầu ra có thể là yêu cầu bảo mật được phê duyệt, đánh giá nhà cung cấp, điều khoản hợp đồng cần có và danh sách rủi ro chưa giải quyết trước khi lựa chọn.

### 5.3. Mốc rà soát kiến trúc và thiết kế

Đây là thời điểm kiểm tra cách giải pháp xử lý ranh giới tin cậy, dữ liệu, danh tính, tích hợp và các tình huống đe dọa. Nhóm có thể sử dụng threat modeling, architecture review và phân tích luồng dữ liệu.

Nội dung cần xem:

- Sơ đồ thành phần, vùng mạng và ranh giới tin cậy.
- Luồng dữ liệu và các điểm nhận, truyền, lưu hoặc xuất dữ liệu.
- Cơ chế xác thực, ủy quyền và quản lý phiên.
- Bảo vệ API, khóa, token và bí mật.
- Mã hóa khi truyền và khi lưu, cùng quản lý khóa.
- Ghi nhật ký, giám sát và khả năng truy vết.
- Phân tách môi trường và nguyên tắc đặc quyền tối thiểu.
- Rủi ro từ thành phần bên thứ ba và tích hợp.
- Phương án dự phòng, sao lưu và phục hồi.

Đầu ra gồm nhận xét thiết kế, mô hình đe dọa, quyết định kiến trúc, yêu cầu bổ sung và rủi ro cần theo dõi. Nếu có rủi ro chưa xử lý, cần ghi rõ tác động đến các quyết định thiết kế tiếp theo.

### 5.4. Mốc phát triển và cấu hình

Trong giai đoạn phát triển, nhóm rà soát việc triển khai các yêu cầu đã được phê duyệt:

- Quy trình kiểm tra mã và phê duyệt thay đổi.
- Phân tích mã tĩnh hoặc kiểm tra bảo mật phù hợp.
- Quản lý thư viện, gói phụ thuộc và thành phần nguồn mở.
- Quản lý bí mật, khóa và thông tin xác thực.
- Bảo vệ nhánh mã, pipeline và quyền triển khai.
- Cấu hình an toàn cho ứng dụng, hạ tầng và dịch vụ đám mây.
- Tách biệt dữ liệu thử nghiệm và dữ liệu thật.
- Theo dõi lỗ hổng và cập nhật thành phần.

Không nên chỉ dựa vào việc công cụ quét không báo lỗi. Cần xem phạm vi quét, cấu hình, phiên bản, ngoại lệ và cách xử lý phát hiện. Một số rủi ro kiến trúc hoặc logic nghiệp vụ có thể không được công cụ tự động phát hiện.

### 5.5. Mốc kiểm thử và xác minh

Trước khi triển khai, cần đánh giá bằng chứng cho thấy các kiểm soát quan trọng đã được thử nghiệm. Tùy sản phẩm, có thể gồm:

- Kiểm thử xác thực và phân quyền.
- Kiểm thử xử lý dữ liệu và kiểm soát đầu vào.
- Kiểm thử API và tích hợp.
- Kiểm tra cấu hình, phân đoạn và bề mặt tấn công.
- Kiểm thử lỗ hổng và kiểm thử xâm nhập theo phạm vi.
- Kiểm tra quản lý bí mật và khóa.
- Kiểm tra nhật ký, cảnh báo và quy trình phản ứng.
- Thử khôi phục, sao lưu và phương án dự phòng.

Phát hiện cần được phân loại theo mức độ, khả năng khai thác, tác động, phạm vi và khả năng giảm thiểu. Việc đóng phát hiện phải có bằng chứng xác minh; không nên chỉ dựa trên trạng thái “fixed” do người phát triển cập nhật.

### 5.6. Mốc trước triển khai và phát hành

Mốc trước phát hành kiểm tra liệu sản phẩm có sẵn sàng được đưa vào môi trường thật trong phạm vi đã phê duyệt hay không. Đây thường là mốc có quyết định rõ ràng và cần phối hợp giữa sản phẩm, dự án, an toàn thông tin, vận hành và chủ sở hữu rủi ro.

Các nội dung cần xác nhận:

- Phạm vi phát hành khớp với phạm vi đã được rà soát.
- Các phát hiện nghiêm trọng đã được xử lý hoặc có quyết định hợp lệ.
- Cấu hình sản xuất và quyền triển khai đã được kiểm tra.
- Giám sát, cảnh báo, nhật ký và đầu mối ứng phó đã sẵn sàng.
- Sao lưu, khôi phục và phương án quay lui đã được xác định.
- Tài liệu vận hành và hỗ trợ đã hoàn thiện.
- Nhà cung cấp và tích hợp đã đáp ứng điều kiện.
- Nghĩa vụ thông báo và cam kết liên quan đã được xem xét.
- Rủi ro còn lại, điều kiện và thời hạn đã được ghi nhận.

Đầu ra là khuyến nghị hoặc quyết định an toàn thông tin phục vụ quy trình phát hành. Quyền phê duyệt phát hành tổng thể vẫn theo cơ chế quản trị dự án/sản phẩm của tổ chức.

### 5.7. Mốc sau phát hành

Sau phát hành, rủi ro thực tế có thể khác giả định. Cần theo dõi:

- Lỗ hổng mới và cập nhật thành phần.
- Hành vi người dùng và truy cập bất thường.
- Sự cố, cảnh báo và thời gian phản ứng.
- Hiệu lực của kiểm soát và ngoại lệ còn mở.
- Thay đổi nhà cung cấp, dữ liệu, tính năng hoặc cấu hình.
- Khả năng đáp ứng SLA, sao lưu và phục hồi.
- Hành động khắc phục đã cam kết trước phát hành.

Rà soát sau phát hành giúp xác nhận điều kiện được phê duyệt thực sự được thực hiện và phát hiện các vấn đề chỉ xuất hiện trong môi trường thật.

## 6. Quy trình thực hiện một security review milestone

Một mốc rà soát nên có quy trình thống nhất để nhóm dự án biết cần chuẩn bị gì và người đánh giá biết cách đưa ra kết luận.

### 6.1. Chuẩn bị

1. Xác định tên mốc, giai đoạn và quyết định cần hỗ trợ.
2. Xác nhận phạm vi, phiên bản sản phẩm và thay đổi kể từ lần rà soát trước.
3. Xác định mức rủi ro và tiêu chí áp dụng.
4. Chỉ định người rà soát, chủ sở hữu và người có thẩm quyền.
5. Gửi danh sách đầu vào, bằng chứng và thời hạn chuẩn bị.
6. Xác định cách xử lý thông tin nhạy cảm và quyền truy cập hồ sơ.

### 6.2. Đánh giá

Người rà soát kiểm tra bằng chứng theo tiêu chí, trao đổi với các vai trò liên quan và xác minh những điểm chưa rõ. Cần phân biệt:

- Nội dung đã có bằng chứng đầy đủ.
- Nội dung được tuyên bố nhưng chưa có bằng chứng.
- Nội dung chưa triển khai.
- Nội dung không áp dụng có căn cứ.
- Nội dung chưa thể kết luận vì thiếu thông tin.

### 6.3. Ghi nhận phát hiện

Mỗi phát hiện nên có:

- Mã và mô tả.
- Tiêu chí hoặc yêu cầu liên quan.
- Bằng chứng quan sát được.
- Điều kiện hoặc nguyên nhân.
- Tác động và kịch bản rủi ro.
- Mức độ và lý do xếp mức.
- Hành động đề xuất.
- Người chịu trách nhiệm và thời hạn.
- Trạng thái xác minh.

Phát hiện cần được viết đủ rõ để nhóm dự án hiểu vấn đề và có thể xác định hành động. Tránh chỉ ghi “cần tăng cường bảo mật” mà không nêu điều gì chưa đạt và bằng chứng nào hỗ trợ nhận định.

### 6.4. Ra quyết định tại mốc

Kết quả có thể được phân thành:

| Kết quả | Ý nghĩa | Điều kiện |
|---|---|---|
| Pass | Đáp ứng tiêu chí chuyển giai đoạn | Bằng chứng đầy đủ, không còn vấn đề ngăn cản |
| Pass with conditions | Có thể tiếp tục với điều kiện được phê duyệt | Điều kiện, người phụ trách, thời hạn và cách xác minh rõ |
| Hold | Chưa được chuyển giai đoạn hoặc phát hành | Còn khoảng trống nghiêm trọng hoặc thiếu căn cứ cần thiết |
| Rework | Cần sửa thiết kế, phạm vi hoặc triển khai rồi rà soát lại | Có kế hoạch làm lại và mốc đánh giá tiếp theo |
| Not applicable | Một tiêu chí không áp dụng cho phạm vi cụ thể | Có lý do và người có thẩm quyền xác nhận |

Các tên trạng thái có thể thay đổi theo quy trình nội bộ. Điều quan trọng là định nghĩa rõ điều kiện để tránh việc các nhóm diễn giải khác nhau.

### 6.5. Theo dõi sau quyết định

Mọi điều kiện cần được ghi vào danh sách hành động, có người chịu trách nhiệm, thời hạn và bằng chứng đóng. Nếu điều kiện quá hạn hoặc rủi ro tăng, cần chuyển cấp và đánh giá lại quyết định. Không nên để một quyết định “pass with conditions” trở thành sự chấp thuận vô thời hạn.

## 7. Tiêu chí mức độ phát hiện và xử lý

Mức độ phát hiện cần phản ánh tác động, khả năng khai thác, phạm vi và khả năng giảm thiểu. Một mô hình đơn giản có thể chia:

| Mức | Đặc điểm tham khảo | Hướng xử lý |
|---|---|---|
| Critical | Có thể dẫn đến kiểm soát trái phép nghiêm trọng, lộ dữ liệu lớn hoặc gián đoạn dịch vụ trọng yếu; có khả năng khai thác thực tế | Thường yêu cầu dừng chuyển giai đoạn/phát hành cho đến khi xử lý hoặc có quyết định đặc biệt theo thẩm quyền |
| High | Tác động lớn đến dữ liệu, quyền hoặc dịch vụ; kiểm soát quan trọng chưa hiệu lực | Cần khắc phục trước mốc hoặc đánh giá và phê duyệt điều kiện ở cấp phù hợp |
| Medium | Có ảnh hưởng đáng kể nhưng phạm vi hoặc khả năng khai thác được giới hạn | Có kế hoạch xử lý, thời hạn và biện pháp giảm thiểu |
| Low | Tác động hạn chế, có kiểm soát bù trừ phù hợp | Theo dõi và xử lý theo kế hoạch |
| Observation | Cơ hội cải thiện hoặc vấn đề chưa tạo ra phát hiện theo tiêu chí hiện tại | Ghi nhận và xem xét trong cải tiến |

Định nghĩa mức độ cần phù hợp với phương pháp quản trị rủi ro của tổ chức. Không nên chỉ dựa vào điểm CVSS hoặc một công cụ quét để quyết định mức độ tổng thể; cần xem bối cảnh sản phẩm, dữ liệu, quyền và khả năng khai thác.

### 7.1. Phân biệt mức độ kỹ thuật và mức rủi ro nghiệp vụ

Một lỗ hổng có điểm kỹ thuật cao có thể có mức phơi nhiễm thấp nếu thành phần không thể truy cập từ bên ngoài và có biện pháp bảo vệ bổ sung đã được xác minh. Ngược lại, một lỗi có điểm kỹ thuật trung bình có thể tạo rủi ro cao nếu cho phép truy cập dữ liệu quan trọng trong môi trường sản xuất.

Do đó, đánh giá cần kết hợp:

- Mức nghiêm trọng kỹ thuật.
- Khả năng khai thác và điều kiện khai thác.
- Mức độ phơi nhiễm.
- Giá trị và độ nhạy cảm của tài sản.
- Tác động đến khách hàng và hoạt động.
- Kiểm soát bù trừ và bằng chứng hiệu lực.
- Nghĩa vụ và cam kết có liên quan.

### 7.2. Điều kiện đóng phát hiện

Một phát hiện chỉ nên đóng khi:

- Nguyên nhân hoặc điều kiện đã được xử lý theo kế hoạch.
- Thay đổi đã triển khai đúng phạm vi.
- Kiểm thử lại hoặc xác minh độc lập cho thấy kết quả đạt.
- Bằng chứng được lưu và liên kết với mã phát hiện.
- Rủi ro còn lại được đánh giá.
- Người có trách nhiệm xác nhận kết quả.

Nếu chỉ có kế hoạch hoặc cam kết sửa trong tương lai, trạng thái phải thể hiện đang xử lý hoặc được chấp nhận có điều kiện, không phải đã đóng.

## 8. Quản lý rủi ro còn lại và ngoại lệ

Không phải mọi rủi ro đều có thể loại bỏ trước khi phát hành. Tuy nhiên, rủi ro còn lại phải được hiểu, đánh giá và xử lý theo thẩm quyền.

### 8.1. Nội dung hồ sơ chấp nhận rủi ro

- Mã rủi ro và phát hiện liên quan.
- Sản phẩm, hệ thống, dữ liệu và phạm vi được chấp nhận.
- Nguyên nhân, sự kiện và hệ quả.
- Kiểm soát hiện có và bằng chứng về hiệu lực.
- Các phương án đã xem xét.
- Lý do đề nghị chấp nhận.
- Mức rủi ro còn lại và giới hạn đánh giá.
- Người đề xuất, người rà soát và người phê duyệt.
- Điều kiện, biện pháp bù trừ và thời hạn.
- Sự kiện kích hoạt đánh giá lại.

### 8.2. Thẩm quyền chấp nhận

Người quản lý dự án hoặc chủ sở hữu sản phẩm có thể chịu trách nhiệm về tiến độ và kết quả sản phẩm, nhưng không mặc nhiên có quyền chấp nhận mọi mức rủi ro an toàn thông tin. Cần tuân thủ ma trận thẩm quyền, khẩu vị rủi ro và chính sách của tổ chức.

Rủi ro có tác động lớn, liên quan dữ liệu nhạy cảm, nghĩa vụ bắt buộc hoặc dịch vụ trọng yếu có thể cần cấp phê duyệt cao hơn và tham vấn pháp chế, tuân thủ hoặc lãnh đạo an toàn thông tin.

Quyết định chấp nhận rủi ro nội bộ không tự động miễn trừ nghĩa vụ pháp lý hoặc cam kết hợp đồng. Nếu một yêu cầu bắt buộc chưa được đáp ứng, cần xử lý theo quy định và tham vấn người có thẩm quyền.

### 8.3. Kiểm soát bù trừ

Kiểm soát bù trừ là biện pháp thay thế hoặc bổ sung để giảm rủi ro khi kiểm soát dự kiến chưa thể triển khai. Ví dụ, nếu chưa thể hoàn thành tích hợp giám sát tập trung trước phát hành, nhóm có thể áp dụng giám sát thủ công có người trực, giới hạn phạm vi người dùng và tăng tần suất rà soát trong thời gian ngắn.

Biện pháp bù trừ cần có:

- Mục tiêu và rủi ro được xử lý.
- Phạm vi và giới hạn.
- Người vận hành và người giám sát.
- Tần suất và tiêu chí đạt.
- Bằng chứng cần lưu.
- Thời hạn áp dụng và điều kiện kết thúc.

Không nên coi một biện pháp tạm thời là tương đương kiểm soát dài hạn nếu chưa đánh giá hiệu lực.

## 9. Bằng chứng và hồ sơ của mốc rà soát

Hồ sơ mốc rà soát giúp người khác hiểu dự án đã được đánh giá theo tiêu chí nào và quyết định dựa trên bằng chứng gì. Hồ sơ cũng là cơ sở để theo dõi điều kiện và phục vụ kiểm toán.

### 9.1. Bộ hồ sơ cơ bản

| Hồ sơ | Nội dung |
|---|---|
| Thông tin dự án | Mục tiêu, phạm vi, chủ sở hữu, phiên bản và lịch trình |
| Phân loại rủi ro | Mức rủi ro, yếu tố quyết định và ngày đánh giá |
| Yêu cầu bảo mật | Yêu cầu chức năng và phi chức năng có liên quan |
| Kiến trúc và dữ liệu | Sơ đồ thành phần, luồng dữ liệu, ranh giới tin cậy |
| Mô hình đe dọa | Tài sản, mối đe dọa, điểm yếu và biện pháp |
| Đánh giá nhà cung cấp | Phạm vi, quyền, dữ liệu, bằng chứng và rủi ro còn lại |
| Kết quả kiểm thử | Báo cáo, phạm vi, phát hiện, ngoại lệ và xác minh |
| Danh sách phát hiện | Mức độ, chủ sở hữu, thời hạn và trạng thái |
| Quyết định | Kết quả mốc, người phê duyệt và điều kiện |
| Kế hoạch khắc phục | Hành động, thời hạn, nguồn lực và bằng chứng đóng |
| Sẵn sàng vận hành | Giám sát, ứng phó, sao lưu, hỗ trợ và quay lui |
| Rà soát sau phát hành | Sự cố, chỉ số, thay đổi và điều kiện còn mở |

### 9.2. Chất lượng bằng chứng

Bằng chứng cần:

- Có nguồn và phiên bản rõ.
- Đúng phạm vi và thời điểm.
- Đầy đủ để hỗ trợ nhận định.
- Có thể kiểm tra hoặc tái hiện khi phù hợp.
- Được bảo vệ khỏi truy cập hoặc sửa đổi trái phép.
- Liên kết với tiêu chí, phát hiện và quyết định.

Ví dụ, ảnh chụp cấu hình xác thực chỉ thể hiện một trạng thái tại một thời điểm. Để đánh giá kiểm soát vận hành, có thể cần thêm phạm vi tài khoản, chính sách áp dụng, nhật ký thay đổi và kết quả kiểm tra. Một báo cáo kiểm thử cũng cần ghi rõ phiên bản, môi trường, phạm vi và ngoại lệ.

### 9.3. Quản lý phiên bản và thay đổi

Mỗi mốc cần ghi phiên bản sản phẩm và tài liệu được rà soát. Nếu nhóm thay đổi kiến trúc hoặc phạm vi sau khi được phê duyệt, cần xác định liệu thay đổi có làm mất hiệu lực kết luận trước đó không. Hồ sơ cũ cần được giữ lại để truy nguyên, không ghi đè mất lịch sử.

## 10. Vai trò và trách nhiệm

Mốc rà soát cần phối hợp nhiều vai trò. Phân công rõ giúp tránh tình trạng nhóm an toàn thông tin chịu trách nhiệm cho mọi quyết định trong khi chủ sở hữu nghiệp vụ và kỹ thuật không nhận trách nhiệm xử lý rủi ro.

| Vai trò | Trách nhiệm thường gặp |
|---|---|
| Nhà tài trợ dự án | Bảo đảm nguồn lực, xử lý vấn đề vượt thẩm quyền và giám sát mục tiêu |
| Chủ sở hữu sản phẩm/nghiệp vụ | Xác định mục tiêu, dữ liệu, tác động và chấp nhận kết quả nghiệp vụ |
| Quản lý dự án | Đưa mốc vào kế hoạch, điều phối đầu vào, theo dõi hành động và báo cáo tiến độ |
| Kiến trúc sư | Cung cấp thiết kế, giải thích ranh giới tin cậy và xử lý vấn đề kiến trúc |
| Nhóm phát triển | Triển khai yêu cầu, khắc phục lỗi và cung cấp bằng chứng kỹ thuật |
| An toàn thông tin | Xác định tiêu chí, tư vấn rủi ro, thực hiện hoặc điều phối rà soát |
| Vận hành/SRE | Đánh giá giám sát, ứng phó, sao lưu, phục hồi và khả năng hỗ trợ |
| Pháp chế/tuân thủ | Rà soát nghĩa vụ, hợp đồng và vấn đề tuân thủ |
| Mua sắm/quản lý nhà cung cấp | Điều phối thẩm định và điều khoản với bên ngoài |
| Người có thẩm quyền | Quyết định chuyển giai đoạn, ngoại lệ hoặc chấp nhận rủi ro theo quy định |

### 10.1. RACI minh họa

| Hoạt động | Chủ sở hữu sản phẩm | Quản lý dự án | An toàn thông tin | Kỹ thuật/Vận hành | Người phê duyệt |
|---|---|---|---|---|---|
| Phân loại dự án | A | R | R/C | C | I |
| Xác định yêu cầu | A | R | R/C | R/C | I |
| Chuẩn bị bằng chứng | C | A/R | C | R | I |
| Đánh giá và phát hiện | C | C | A/R | C | I |
| Khắc phục | A | R | C | R | I |
| Đánh giá rủi ro còn lại | A/R | C | R/C | C | I |
| Quyết định mốc | C | R | C | C | A |
| Theo dõi điều kiện | A | R | C | R | I |

R = Responsible (thực hiện), A = Accountable (chịu trách nhiệm cuối cùng), C = Consulted (được tham vấn), I = Informed (được thông báo). Đây là mô hình minh họa; tổ chức cần điều chỉnh theo cơ cấu, ma trận thẩm quyền và mức rủi ro. Người có quyền phê duyệt phải được xác định trước khi diễn ra mốc.

## 11. Quản lý ngoại lệ và thay đổi phạm vi

Dự án có thể cần thay đổi kế hoạch do phụ thuộc kỹ thuật, yêu cầu kinh doanh hoặc phát hiện mới. Mọi thay đổi ảnh hưởng đến rủi ro cần được đánh giá trước khi triển khai.

### 11.1. Hồ sơ ngoại lệ

Một ngoại lệ cần ghi:

- Tiêu chí hoặc kiểm soát chưa đáp ứng.
- Lý do và phạm vi.
- Rủi ro phát sinh và tác động có thể xảy ra.
- Biện pháp bù trừ.
- Người chịu trách nhiệm và người phê duyệt.
- Thời hạn và kế hoạch khắc phục dài hạn.
- Bằng chứng theo dõi và điều kiện thu hồi.

### 11.2. Thay đổi sau khi đã qua mốc

Nếu sau khi qua mốc kiến trúc thay đổi, nhà cung cấp mới được thêm hoặc dữ liệu mới được đưa vào, nhóm phải đánh giá lại phạm vi và tiêu chí. Không nên giả định phê duyệt cũ vẫn bao phủ thay đổi mới.

Có thể dùng cơ chế change impact assessment để xác định:

1. Thành phần và tài sản bị thay đổi.
2. Ranh giới tin cậy và luồng dữ liệu bị ảnh hưởng.
3. Yêu cầu và kiểm soát liên quan.
4. Rủi ro mới hoặc mức rủi ro tăng.
5. Bằng chứng cần cập nhật.
6. Mốc rà soát lại và thẩm quyền phê duyệt.

### 11.3. Điều kiện hết hạn

Ngoại lệ và chấp nhận rủi ro cần có ngày hết hạn hoặc điều kiện xem xét lại. Khi hết hạn, nếu chưa hoàn tất hành động, phải đánh giá lại và xin quyết định theo thẩm quyền. Không nên tự động gia hạn chỉ vì dự án vẫn đang hoạt động.

## 12. Ví dụ thực hành: mốc an toàn thông tin trước phát hành ứng dụng

Một doanh nghiệp phát triển ứng dụng quản lý hồ sơ khách hàng. Ứng dụng chạy trên nền tảng đám mây, tích hợp dịch vụ gửi thông báo và cho nhân viên hỗ trợ truy cập một số dữ liệu để xử lý yêu cầu.

### 12.1. Phân loại và phạm vi

Dự án được xếp mức rủi ro cao vì xử lý dữ liệu khách hàng, có tích hợp bên ngoài và hỗ trợ từ xa. Phạm vi rà soát trước phát hành gồm:

- Ứng dụng web và API.
- Cơ sở dữ liệu khách hàng.
- Cơ chế đăng nhập và phân quyền.
- Dịch vụ gửi thông báo.
- Tài khoản hỗ trợ và quyền truy cập của nhà cung cấp.
- Nhật ký, giám sát, sao lưu và khôi phục.

### 12.2. Tiêu chí trước phát hành

| Lĩnh vực | Tiêu chí | Bằng chứng |
|---|---|---|
| Truy cập | Quyền theo vai trò, tài khoản đặc quyền được giới hạn và xác thực phù hợp | Ma trận quyền, cấu hình, kết quả kiểm tra |
| Dữ liệu | Dữ liệu được phân loại, truyền và lưu theo yêu cầu | Sơ đồ luồng, cấu hình mã hóa, kiểm tra chia sẻ |
| API | Xác thực, ủy quyền và kiểm soát đầu vào phù hợp | Kết quả kiểm thử API và cấu hình |
| Thành phần | Phụ thuộc được quản lý và phát hiện nghiêm trọng được xử lý | Danh mục thành phần, kết quả quét và kế hoạch cập nhật |
| Giám sát | Sự kiện quan trọng được ghi nhận và cảnh báo đến đúng đầu mối | Cấu hình log, cảnh báo thử nghiệm và quy trình xử lý |
| Phục hồi | Có bản sao lưu và khả năng khôi phục phù hợp | Báo cáo sao lưu, kết quả thử khôi phục |
| Nhà cung cấp | Quyền hỗ trợ, thông báo sự cố và trách nhiệm được xác định | Đánh giá nhà cung cấp, hợp đồng và nhật ký truy cập |
| Vận hành | Có đầu mối, tài liệu hỗ trợ và kế hoạch quay lui | Runbook, danh sách trực và kế hoạch triển khai |

### 12.3. Kết quả rà soát minh họa

Nhóm rà soát phát hiện tài khoản hỗ trợ của nhà cung cấp có quyền truy cập rộng và chưa có cơ chế tự hết hạn. Ngoài ra, cảnh báo đăng nhập đặc quyền chưa được thử nghiệm xuyên suốt từ nguồn nhật ký đến người trực.

Nhóm đánh giá:

- Tài khoản hỗ trợ có thể truy cập dữ liệu khách hàng ngoài nhu cầu công việc.
- Thiếu cơ chế hết hạn làm tăng thời gian phơi nhiễm nếu quyền không được thu hồi.
- Cảnh báo chưa được kiểm thử có thể làm chậm phát hiện truy cập bất thường.

Hành động yêu cầu trước phát hành có thể gồm giới hạn quyền theo phạm vi, phê duyệt từng phiên, đặt thời hạn, lưu nhật ký và xác minh thu hồi. Nhóm vận hành cần thử cảnh báo từ nguồn đến người nhận và ghi bằng chứng.

### 12.4. Quyết định mốc

Nếu các phát hiện được xử lý và xác minh, nhóm có thể đề xuất pass. Nếu còn một phát hiện mức thấp với biện pháp bù trừ đã được phê duyệt, có thể đề xuất pass with conditions theo quy trình. Nếu quyền hỗ trợ rộng vẫn tồn tại và chưa có kiểm soát phù hợp, mốc có thể hold cho đến khi xử lý.

Người có thẩm quyền xem xét bằng chứng, rủi ro còn lại và điều kiện trước khi quyết định. Biên bản cần ghi rõ phiên bản ứng dụng được đánh giá để tránh dùng kết luận cho một bản phát hành khác.

### 12.5. Sau phát hành

Trong giai đoạn theo dõi, nhóm kiểm tra quyền hỗ trợ, cảnh báo, sự cố và hành động còn mở. Nếu nhà cung cấp thay đổi cơ chế hỗ trợ hoặc ứng dụng bổ sung loại dữ liệu mới, cần đánh giá tác động và có thể kích hoạt mốc rà soát bổ sung.

## 13. Chỉ số theo dõi hiệu quả của mốc rà soát

Chỉ số giúp tổ chức biết mốc rà soát có được thực hiện đúng lúc và tạo ra kết quả có ích hay không. Cần kết hợp chỉ số tiến độ, chất lượng và rủi ro.

| Chỉ số | Ý nghĩa | Lưu ý |
|---|---|---|
| Tỷ lệ dự án được phân loại trước thiết kế | Mức độ đưa an toàn thông tin vào sớm | Cần xác định dự án thuộc phạm vi |
| Tỷ lệ mốc hoàn thành đúng thời điểm | Mức tích hợp vào kế hoạch | Hoàn thành đúng lịch không đồng nghĩa đánh giá đủ sâu |
| Tỷ lệ phát hiện được xác minh trước phát hành | Mức xử lý phát hiện | Phân loại theo mức độ và không gộp ngoại lệ chưa đóng |
| Số phát hiện nghiêm trọng còn mở tại phát hành | Rủi ro còn lại tại thời điểm triển khai | Cần xem từng phát hiện và quyết định |
| Tỷ lệ điều kiện quá hạn | Mức độ thực hiện cam kết sau phê duyệt | Theo dõi chủ sở hữu và chuyển cấp |
| Tỷ lệ thay đổi lớn được rà soát lại | Khả năng duy trì tính phù hợp | Cần định nghĩa thế nào là thay đổi lớn |
| Số sự cố sau phát hành liên quan phát hiện đã biết | Tín hiệu về chất lượng đánh giá và khắc phục | Cần phân tích nguyên nhân, không quy kết chỉ từ tương quan |

Không nên dùng số lượng phát hiện thấp làm mục tiêu duy nhất. Nếu nhóm rà soát bị áp lực giảm phát hiện, vấn đề có thể bị ghi nhẹ hoặc bỏ qua. Mục tiêu nên là nhận diện đúng, xử lý phù hợp và giảm rủi ro thực tế.

## 14. Những lỗi thường gặp khi triển khai security review milestone

| Lỗi | Hệ quả | Cách hạn chế |
|---|---|---|
| Chỉ rà soát ở cuối dự án | Vấn đề kiến trúc khó sửa và tốn chi phí | Đặt mốc từ khởi tạo đến vận hành |
| Dùng một checklist cho mọi dự án | Không phù hợp mức rủi ro và phạm vi | Phân loại và điều chỉnh tiêu chí |
| Mốc không gắn với quyết định | Kết quả không ảnh hưởng tiến độ hoặc phạm vi | Xác định quyết định cần hỗ trợ và thẩm quyền |
| Tiêu chí mơ hồ | Nhóm không biết thế nào là đạt | Viết tiêu chí kiểm chứng được |
| Chỉ xem tài liệu | Bỏ qua tình trạng triển khai và vận hành | Kết hợp kiểm tra kỹ thuật, dữ liệu và bằng chứng |
| Dựa vào kết quả công cụ đơn lẻ | Bỏ sót rủi ro kiến trúc hoặc logic nghiệp vụ | Kết hợp nhiều phương pháp và chuyên môn |
| Không có chủ sở hữu phát hiện | Hành động bị trì hoãn | Gán người phụ trách và thời hạn |
| Chấp nhận rủi ro sai thẩm quyền | Quyết định không hợp lệ theo quản trị nội bộ | Xác định ma trận thẩm quyền trước mốc |
| Pass có điều kiện nhưng không theo dõi | Điều kiện trở thành cam kết bị quên | Có danh sách theo dõi, cảnh báo và chuyển cấp |
| Thay đổi phạm vi nhưng không rà soát lại | Kết luận cũ không còn phù hợp | Gắn rà soát với quản lý thay đổi |
| Không lưu phiên bản | Không biết kết luận áp dụng cho bản nào | Ghi phiên bản sản phẩm và tài liệu |
| Không rà soát sau phát hành | Không nhận ra rủi ro mới trong vận hành | Theo dõi và đánh giá lại theo sự kiện |

## 15. Mẫu hồ sơ security review milestone

Có thể sử dụng cấu trúc sau để chuẩn bị và ghi nhận một mốc:

    MÃ DỰ ÁN / SẢN PHẨM:
    TÊN MỐC:
    GIAI ĐOẠN:
    PHIÊN BẢN / PHẠM VI ĐƯỢC RÀ SOÁT:
    CHỦ SỞ HỮU SẢN PHẨM:
    QUẢN LÝ DỰ ÁN:
    NGƯỜI RÀ SOÁT:
    NGƯỜI CÓ THẨM QUYỀN:

    1. MỤC TIÊU VÀ PHẠM VI
       Mục tiêu nghiệp vụ:
       Hệ thống / dữ liệu / người dùng:
       Tích hợp / nhà cung cấp:
       Nội dung bao gồm:
       Nội dung loại trừ và lý do:

    2. RỦI RO VÀ YÊU CẦU
       Phân loại rủi ro:
       Kịch bản rủi ro chính:
       Yêu cầu bảo mật:
       Nghĩa vụ và cam kết liên quan:

    3. TIÊU CHÍ VÀ BẰNG CHỨNG
       Tiêu chí đã kiểm tra:
       Bằng chứng tham chiếu:
       Phạm vi / giới hạn bằng chứng:
       Nội dung chưa thể kết luận:

    4. PHÁT HIỆN
       Mã / mô tả:
       Mức độ:
       Tác động:
       Hành động:
       Chủ sở hữu:
       Thời hạn:
       Bằng chứng xác minh:

    5. RỦI RO CÒN LẠI
       Mức rủi ro:
       Kiểm soát bù trừ:
       Điều kiện / thời hạn:
       Sự kiện kích hoạt rà soát lại:

    6. QUYẾT ĐỊNH
       Pass / Pass with conditions / Hold / Rework:
       Lý do:
       Người phê duyệt:
       Ngày và phiên bản quyết định:

    7. THEO DÕI
       Hành động còn mở:
       Người phụ trách:
       Mốc kiểm tra:
       Trạng thái và bằng chứng đóng:

Mẫu cần được điều chỉnh theo quy trình và ma trận thẩm quyền của tổ chức. Không điền giả định thành dữ kiện; phần chưa xác minh cần được ghi rõ người phụ trách và thời hạn.

## 16. Danh sách kiểm tra cho người tham gia mốc

Trước mốc rà soát:

- Phạm vi và phiên bản sản phẩm đã được xác định chưa?
- Mức rủi ro và tiêu chí áp dụng đã được thống nhất chưa?
- Các tài liệu, sơ đồ và bằng chứng cần thiết đã sẵn sàng chưa?
- Người rà soát và người phê duyệt đã được chỉ định chưa?
- Các phát hiện từ mốc trước đã có trạng thái và chủ sở hữu chưa?

Trong mốc rà soát:

- Bằng chứng có đúng phạm vi và thời điểm không?
- Tiêu chí có được áp dụng nhất quán không?
- Có nội dung nào chỉ được tuyên bố mà chưa được xác minh không?
- Phát hiện có mô tả tác động và rủi ro cụ thể không?
- Các ý kiến khác nhau và giả định có được ghi nhận không?

Sau mốc rà soát:

- Quyết định có ghi rõ người phê duyệt và phiên bản không?
- Điều kiện có người phụ trách, thời hạn và cách xác minh không?
- Rủi ro còn lại có được cập nhật không?
- Thay đổi phạm vi có kích hoạt rà soát bổ sung không?
- Hồ sơ có thể truy vết và được bảo vệ phù hợp không?

## 17. Tự kiểm tra

### Câu hỏi 1

Một dự án đã hoàn thành kiểm thử xâm nhập và không có phát hiện nghiêm trọng. Vì sao vẫn cần security review milestone trước phát hành?

**Gợi ý:** kiểm thử xâm nhập chỉ bao phủ phạm vi và thời điểm đã kiểm tra. Mốc rà soát còn xem xét yêu cầu, dữ liệu, kiến trúc, nhà cung cấp, quyền truy cập, giám sát, sao lưu, ứng phó, nghĩa vụ và rủi ro còn lại. Kết quả kiểm thử không tự chứng minh mọi điều kiện phát hành đã đạt.

### Câu hỏi 2

Một thay đổi nhỏ trong sản phẩm bổ sung tính năng xuất dữ liệu khách hàng sang nhà cung cấp mới. Có cần đánh giá lại mức rủi ro và mốc rà soát không?

**Gợi ý:** có thể cần. Dù thay đổi giao diện hoặc chức năng nhỏ, luồng dữ liệu và bên xử lý mới có thể làm thay đổi phạm vi, nghĩa vụ, quyền truy cập và rủi ro. Cần thực hiện change impact assessment để xác định mức rà soát phù hợp.

### Câu hỏi 3

Nhóm dự án đề nghị “pass with conditions” vì một phát hiện mức trung bình chưa được xử lý. Những thông tin nào cần có trước khi phê duyệt?

**Gợi ý:** cần mô tả phát hiện, tác động, rủi ro còn lại, biện pháp bù trừ, người chịu trách nhiệm, thời hạn, tiêu chí xác minh, sự kiện kích hoạt rà soát lại và người có thẩm quyền. Cần xác định điều kiện có phù hợp với khẩu vị và nghĩa vụ áp dụng không.

### Câu hỏi 4

Sau khi sản phẩm được phê duyệt kiến trúc, nhóm thay đổi nhà cung cấp xác thực và chuyển dữ liệu sang khu vực khác. Có thể dùng kết luận kiến trúc cũ không?

**Gợi ý:** không nên mặc định. Thay đổi nhà cung cấp và địa điểm dữ liệu có thể ảnh hưởng ranh giới tin cậy, quyền truy cập, nghĩa vụ, hợp đồng và luồng dữ liệu. Cần đánh giá tác động, cập nhật bằng chứng và thực hiện mốc rà soát bổ sung theo mức rủi ro.

### Bài tập thực hành

Chọn một dự án giả định như ứng dụng quản lý nhân sự, cổng khách hàng, nền tảng thanh toán hoặc dịch vụ lưu trữ dữ liệu. Hãy thiết kế ba mốc rà soát: khởi tạo, thiết kế và trước phát hành.

| Nội dung | Yêu cầu |
|---|---|
| Phân loại | Xác định mức rủi ro và yếu tố quyết định |
| Mốc | Nêu quyết định mà mỗi mốc hỗ trợ |
| Tiêu chí | Xác định điều kiện đầu vào, nội dung kiểm tra và đầu ra |
| Bằng chứng | Liệt kê tài liệu, cấu hình, nhật ký hoặc kết quả kiểm thử |
| Vai trò | Gán người chuẩn bị, người rà soát và người phê duyệt |
| Phát hiện | Đặt cách phân loại, theo dõi và xác minh |
| Quyết định | Xác định điều kiện pass, pass with conditions hoặc hold |
| Thay đổi | Nêu sự kiện làm phải rà soát lại |

Sau khi hoàn thành, hãy kiểm tra liệu một người không tham gia dự án có thể hiểu mốc đó nhằm quyết định điều gì, bằng chứng nào hỗ trợ quyết định và ai chịu trách nhiệm cho phần rủi ro còn lại hay không.

## Ghi nhớ

Security review milestone là điểm kiểm tra có mục tiêu và tiêu chí rõ ràng trong vòng đời dự án hoặc sản phẩm, giúp xác định liệu rủi ro và yêu cầu an toàn thông tin đã được xử lý đủ để chuyển giai đoạn hay chưa. Mốc cần được thiết kế theo mức rủi ro, gắn với quyết định, có người chịu trách nhiệm, bằng chứng và thẩm quyền phê duyệt. Rà soát nên diễn ra từ khởi tạo đến vận hành, được kích hoạt lại khi phạm vi hoặc bối cảnh thay đổi. Phát hiện và rủi ro còn lại phải có hành động, thời hạn và cơ chế xác minh; phê duyệt có điều kiện không được trở thành cam kết vô thời hạn.
