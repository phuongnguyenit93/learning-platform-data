# Baseline và guideline

## Baseline và guideline trong quản trị an toàn thông tin

Trong module `SECURITY_GOVERNANCE_RISK`, tổ chức cần chuyển chính sách và tiêu chuẩn an toàn thông tin thành yêu cầu có thể áp dụng cho hệ thống, dữ liệu và con người. **Security baseline (đường cơ sở an toàn)** xác định tập hợp yêu cầu tối thiểu hoặc cấu hình chuẩn mà một nhóm tài sản phải đáp ứng. **Guideline (hướng dẫn)** đưa ra khuyến nghị và cách tiếp cận giúp các nhóm thực hiện yêu cầu nhất quán trong những tình huống cụ thể.

Hai loại tài liệu này bổ trợ nhau. Baseline thường chứa các yêu cầu có thể kiểm tra, chẳng hạn cấu hình mã hóa, xác thực, ghi log, phân quyền hoặc cập nhật bản vá. Guideline giải thích cách lựa chọn và triển khai biện pháp, cung cấp ví dụ, lưu ý và thực hành tốt. Baseline cho biết mức tối thiểu cần đạt; guideline hỗ trợ người thực hiện hiểu cách đạt mức đó và cân nhắc những tình huống có nhiều phương án.

Tên gọi và mức độ bắt buộc có thể khác nhau giữa các tổ chức. Vì vậy, tài liệu cần tuyên bố rõ baseline có phải yêu cầu bắt buộc hay không, ai phê duyệt, đối tượng nào thuộc phạm vi và cách xử lý ngoại lệ. Không nên dựa vào tên tài liệu để suy ra hiệu lực. Một guideline có thể chứa yêu cầu bắt buộc nếu chính sách hoặc tiêu chuẩn quy định như vậy; một baseline chỉ là tham khảo nếu tổ chức chưa phê duyệt hoặc chưa đưa nó vào phạm vi áp dụng.

## 1. Security baseline là gì?

Security baseline là tập hợp các yêu cầu bảo mật tối thiểu được xác định cho một loại tài sản, nền tảng, môi trường hoặc tình huống sử dụng. Baseline tạo ra điểm xuất phát thống nhất để thiết kế, triển khai, cấu hình và kiểm tra an toàn thông tin.

Ví dụ, baseline cho máy chủ Linux có thể quy định:

- Chỉ cài đặt thành phần và dịch vụ cần thiết cho mục đích vận hành.
- Tắt hoặc gỡ bỏ dịch vụ, cổng và tài khoản mặc định không cần thiết.
- Sử dụng xác thực phù hợp, hạn chế đăng nhập trực tiếp bằng tài khoản quản trị hệ thống và kiểm soát quyền đặc quyền.
- Cấu hình cập nhật bảo mật theo thời hạn dựa trên mức độ nghiêm trọng và khả năng khai thác.
- Bật ghi log các sự kiện quan trọng, đồng bộ thời gian và chuyển log đến nơi lưu trữ được bảo vệ.
- Áp dụng mã hóa khi lưu trữ hoặc truyền dữ liệu theo phân loại và yêu cầu của hệ thống.
- Thiết lập cơ chế sao lưu, giám sát và phục hồi phù hợp với mức độ quan trọng của dịch vụ.

Baseline không nhất thiết là một cấu hình duy nhất cho mọi máy chủ. Máy chủ cơ sở dữ liệu, máy chủ web, máy chủ xử lý dữ liệu nhạy cảm và máy chủ trong môi trường thử nghiệm có thể cần các profile khác nhau. Mỗi profile cần dựa trên mục đích, kiến trúc, dữ liệu, mối đe dọa và nghĩa vụ liên quan.

Baseline thường xác định trạng thái mong muốn và tiêu chí kiểm tra. Chi tiết thao tác thực hiện có thể nằm trong procedure hoặc work instruction. Ví dụ, baseline yêu cầu mã hóa ổ đĩa; hướng dẫn nêu cách chọn công nghệ phù hợp; quy trình mô tả cách triển khai và xác minh trên nền tảng cụ thể.

## 2. Guideline là gì?

Guideline là tài liệu hướng dẫn cách hiểu, lựa chọn hoặc triển khai một yêu cầu hay thực hành an toàn thông tin. Guideline thường mang tính khuyến nghị, cung cấp bối cảnh, ví dụ, lựa chọn và lưu ý giúp người thực hiện đạt mục tiêu.

Ví dụ, guideline về quản lý bí mật (secrets management) có thể hướng dẫn:

- Dùng secret manager hoặc cơ chế lưu trữ bí mật được tổ chức phê duyệt thay vì ghi khóa truy cập vào mã nguồn.
- Tạo bí mật riêng cho từng ứng dụng hoặc môi trường khi phù hợp.
- Giới hạn quyền đọc và sử dụng bí mật theo nhu cầu tối thiểu.
- Ưu tiên danh tính workload hoặc cơ chế cấp thông tin xác thực ngắn hạn khi nền tảng hỗ trợ.
- Luân chuyển bí mật theo chính sách, mức độ rủi ro và khi có dấu hiệu lộ lọt.
- Không đưa giá trị bí mật thật vào tài liệu, log, ticket hoặc ví dụ đào tạo.

Guideline có thể giải thích các phương án thay thế và tiêu chí lựa chọn. Chẳng hạn, một ứng dụng cũ chưa hỗ trợ secret manager có thể cần biện pháp tạm thời như kho bí mật được kiểm soát, quyền truy cập hạn chế và giám sát tăng cường. Guideline giúp nhóm kỹ thuật hiểu các lựa chọn; việc chấp nhận rủi ro hoặc ngoại lệ vẫn phải tuân theo thẩm quyền và quy trình của tổ chức.

Một guideline tốt không tạo ra sự mơ hồ về yêu cầu bắt buộc. Nếu một khuyến nghị trong guideline thực chất là yêu cầu phải tuân thủ, tài liệu cần dẫn chiếu đến policy, standard hoặc baseline có thẩm quyền tương ứng.

## 3. Phân biệt baseline, guideline và các loại tài liệu khác

Trong hệ thống tài liệu governance, nhiều loại tài liệu liên kết với nhau nhưng trả lời các câu hỏi khác nhau.

| Loại tài liệu | Câu hỏi chính | Nội dung điển hình | Tính chất thường gặp |
|---|---|---|---|
| **Policy (chính sách)** | Tổ chức cam kết và yêu cầu điều gì? | Nguyên tắc, phạm vi, trách nhiệm và định hướng quản trị | Bắt buộc ở cấp tổ chức |
| **Standard (tiêu chuẩn)** | Yêu cầu cụ thể nào phải được đáp ứng? | Quy tắc, ngưỡng, thông số và tiêu chí tối thiểu | Bắt buộc trong phạm vi đã công bố |
| **Baseline** | Trạng thái tối thiểu nào phải có cho một loại tài sản hoặc môi trường? | Cấu hình, thiết lập và yêu cầu bảo vệ theo profile | Thường bắt buộc khi được phê duyệt và áp dụng |
| **Guideline (hướng dẫn)** | Nên áp dụng yêu cầu như thế nào và cân nhắc điều gì? | Thực hành tốt, ví dụ, lựa chọn và khuyến nghị | Thường mang tính khuyến nghị |
| **Procedure (quy trình)** | Ai thực hiện công việc theo trình tự nào? | Các bước, đầu vào, đầu ra, vai trò và điểm phê duyệt | Bắt buộc với người thuộc phạm vi quy trình |
| **Work instruction (hướng dẫn công việc)** | Thao tác cụ thể được thực hiện ra sao? | Các bước kỹ thuật, lệnh, màn hình hoặc cấu hình | Hướng dẫn thao tác theo quy trình |
| **Checklist hoặc record (danh sách kiểm tra/hồ sơ)** | Đã kiểm tra hoặc thực hiện những gì? | Kết quả, dấu thời gian, người thực hiện và ngoại lệ | Bằng chứng thực hiện |

Ranh giới có thể khác nhau tùy hệ thống quản lý tài liệu. Một tổ chức có thể gọi tập hợp cấu hình chuẩn là hardening standard, configuration baseline hoặc secure configuration standard. Điều quan trọng là định nghĩa, thẩm quyền, phạm vi và mối liên hệ được ghi rõ.

### Quan hệ giữa các tài liệu

```mermaid
flowchart TD
    P[Policy: nguyên tắc và trách nhiệm] --> S[Standard: yêu cầu bắt buộc]
    S --> B[Baseline: trạng thái tối thiểu theo loại tài sản]
    S --> G[Guideline: cách tiếp cận và khuyến nghị]
    B --> R[Procedure / Work instruction: triển khai và xác minh]
    G --> R
    R --> E[Checklist / Record: bằng chứng thực hiện]
```

Sơ đồ mô tả quan hệ thường gặp, không phải thứ bậc pháp lý cố định cho mọi tổ chức. Khi có xung đột, cần áp dụng quy tắc ưu tiên đã được tổ chức phê duyệt, xem xét nghĩa vụ pháp lý và hợp đồng, sau đó chuyển cấp nếu chưa thể xác định yêu cầu nào chi phối.

## 4. Vì sao cần baseline và guideline?

Nếu không có baseline, mỗi nhóm có thể cấu hình hệ thống theo kinh nghiệm riêng. Một máy chủ có thể bật log đầy đủ, máy khác không ghi nhận sự kiện quản trị; một môi trường dùng MFA, môi trường khác vẫn dùng mật khẩu đơn; một nhóm áp dụng bản vá định kỳ, nhóm khác chỉ cập nhật khi có sự cố. Sự không nhất quán làm tăng bề mặt tấn công và khiến tổ chức khó xác minh mức bảo vệ.

Baseline giúp:

- Thiết lập mức bảo vệ tối thiểu và giảm cấu hình yếu hoặc mặc định không an toàn.
- Chuẩn hóa việc xây dựng, triển khai và kiểm tra hệ thống.
- Hỗ trợ tự động hóa cấu hình và phát hiện sai lệch.
- Tạo tiêu chí rõ cho mua sắm, nghiệm thu, quản lý thay đổi và kiểm toán.
- Giúp so sánh mức đáp ứng giữa các đơn vị hoặc môi trường.
- Cung cấp căn cứ cho đánh giá rủi ro và xử lý ngoại lệ.

Guideline giúp:

- Giải thích mục tiêu và lý do của yêu cầu.
- Chia sẻ thực hành tốt và kinh nghiệm triển khai.
- Giúp các nhóm chọn phương án phù hợp với công nghệ và bối cảnh.
- Giảm cách hiểu khác nhau khi áp dụng policy hoặc standard.
- Hỗ trợ đào tạo và nâng cao năng lực cho người thực hiện.
- Đưa ra hướng xử lý khi có nhiều lựa chọn kỹ thuật hoặc ràng buộc.

Baseline và guideline cũng giúp tổ chức mở rộng governance. Khi số lượng hệ thống tăng, yêu cầu được mô tả rõ và kiểm tra nhất quán sẽ giảm phụ thuộc vào hiểu biết riêng của từng cá nhân.

## 5. Xây dựng baseline dựa trên tài sản và rủi ro

Baseline không nên được tạo bằng cách sao chép một danh sách cấu hình rồi áp dụng đồng loạt. Trước hết, tổ chức cần hiểu tài sản, mục đích, dữ liệu, môi trường, mối đe dọa và mức độ quan trọng.

Một quy trình xây dựng baseline có thể gồm các bước:

1. **Xác định đối tượng:** chọn loại tài sản hoặc nền tảng, chẳng hạn máy chủ Linux, máy trạm, cơ sở dữ liệu, container, thiết bị mạng, tài khoản cloud hoặc ứng dụng SaaS.
2. **Xác định mục đích và phạm vi:** làm rõ môi trường, đơn vị, phiên bản, loại workload, vùng triển khai và trường hợp sử dụng.
3. **Đánh giá rủi ro:** xác định dữ liệu, quyền truy cập, mức độ quan trọng, mối đe dọa, điểm yếu và tác động nếu cấu hình không an toàn.
4. **Thu thập yêu cầu:** xem xét policy, standard, nghĩa vụ pháp lý, hợp đồng, yêu cầu khách hàng và kiến trúc tổ chức.
5. **Tham chiếu nguồn kỹ thuật:** sử dụng tài liệu nhà sản xuất, hướng dẫn hardening, benchmark phù hợp và kinh nghiệm vận hành; kiểm tra phiên bản và phạm vi của nguồn tham chiếu.
6. **Chọn kiểm soát và cấu hình:** xác định yêu cầu tối thiểu, giá trị cấu hình, điều kiện áp dụng và trường hợp không áp dụng.
7. **Đánh giá tác động:** kiểm tra tương thích, hiệu năng, khả năng vận hành, phục hồi và nguy cơ làm gián đoạn dịch vụ.
8. **Thử nghiệm:** áp dụng trên môi trường đại diện, kiểm tra bảo mật và chức năng, ghi nhận lỗi và điều chỉnh.
9. **Phê duyệt và công bố:** xác định chủ sở hữu, cấp phê duyệt, phiên bản, ngày hiệu lực và cách áp dụng.
10. **Triển khai và giám sát:** tích hợp baseline vào provisioning, cấu hình, quét tuân thủ và quản lý thay đổi.
11. **Rà soát và cập nhật:** xem xét khi nền tảng, rủi ro, yêu cầu hoặc nguồn tham chiếu thay đổi.

### Chọn nguồn tham chiếu

Tổ chức có thể tham khảo các nguồn như hướng dẫn hardening của nhà sản xuất, CIS Benchmarks, NIST publications, tiêu chuẩn ngành hoặc khuyến nghị của nhà cung cấp cloud. Đây là nguồn đầu vào để phân tích và điều chỉnh, không tự động trở thành yêu cầu nội bộ chỉ vì được công bố bởi một tổ chức uy tín.

Khi sử dụng benchmark, cần kiểm tra:

- Phiên bản benchmark có phù hợp với phiên bản hệ điều hành, phần mềm hoặc nền tảng đang dùng không?
- Profile được thiết kế cho máy chủ, máy trạm, môi trường cloud hay thiết bị chuyên dụng?
- Cấu hình có giả định về kiến trúc hoặc công cụ quản lý nhất định không?
- Yêu cầu nào ảnh hưởng đến tính sẵn sàng, hiệu năng hoặc khả năng tương thích?
- Có khuyến nghị nào đã lỗi thời hoặc không phù hợp với mối đe dọa hiện tại không?
- Tổ chức cần điều chỉnh gì để phù hợp với khẩu vị rủi ro và nghĩa vụ của mình?

Không nên tuyên bố hệ thống “đạt chuẩn” chỉ vì đã áp dụng một số cấu hình từ benchmark. Cần xác định rõ phạm vi kiểm tra, phiên bản, profile, các mục không áp dụng, ngoại lệ và bằng chứng.

## 6. Thiết kế baseline có thể kiểm tra

Mỗi yêu cầu baseline nên đủ rõ để người triển khai hiểu và người kiểm tra có thể xác định trạng thái đạt hoặc không đạt. Một yêu cầu tốt thường có:

- Mã định danh duy nhất.
- Mục tiêu bảo mật và rủi ro liên quan.
- Tài sản, phiên bản và môi trường áp dụng.
- Yêu cầu hoặc cấu hình mong muốn.
- Căn cứ hoặc nguồn tham chiếu.
- Cách xác minh và nguồn dữ liệu.
- Tần suất kiểm tra hoặc sự kiện kích hoạt.
- Chủ sở hữu và nhóm thực hiện.
- Ngoại lệ hoặc điều kiện không áp dụng.

Ví dụ, yêu cầu “bảo vệ log” chưa đủ cụ thể. Có thể chuyển thành yêu cầu rõ hơn: “Máy chủ thuộc phạm vi phải chuyển các sự kiện xác thực, thay đổi quyền đặc quyền và thay đổi cấu hình bảo mật đến nền tảng log tập trung được phê duyệt; thời gian hệ thống phải đồng bộ với nguồn thời gian của tổ chức; quyền xóa hoặc thay đổi log phải được hạn chế và ghi nhận.”

Giá trị cấu hình cụ thể như thời gian lưu log, thuật toán mã hóa, thời hạn vá hoặc ngưỡng khóa tài khoản cần được xác định dựa trên tiêu chuẩn kỹ thuật, phân loại dữ liệu, yêu cầu pháp lý, khả năng nền tảng và đánh giá rủi ro. Không nên tự đặt một con số chung nếu chưa có căn cứ hoặc chưa kiểm tra tính khả thi.

## 7. Xây dựng guideline hữu ích

Guideline cần giải thích cách áp dụng yêu cầu vào bối cảnh thực tế. Nó nên giúp người đọc hiểu mục tiêu, lựa chọn phương án và nhận biết những trường hợp cần xin ý kiến hoặc ngoại lệ.

Một guideline có thể gồm:

1. **Mục đích:** vấn đề hoặc yêu cầu mà hướng dẫn hỗ trợ.
2. **Đối tượng đọc:** vai trò, nhóm hoặc kỹ thuật viên sẽ sử dụng tài liệu.
3. **Phạm vi:** hệ thống, dữ liệu, môi trường hoặc tình huống liên quan.
4. **Nguyên tắc:** các tiêu chí cần cân nhắc khi lựa chọn giải pháp.
5. **Khuyến nghị:** cách làm nên ưu tiên và lý do.
6. **Các lựa chọn:** phương án phù hợp với nền tảng, mức độ rủi ro hoặc ràng buộc khác nhau.
7. **Ví dụ:** tình huống minh họa, cấu hình mẫu hoặc sơ đồ tham khảo.
8. **Điểm cần thận trọng:** giới hạn, tác động phụ, phụ thuộc và lỗi thường gặp.
9. **Liên kết:** policy, standard, baseline, procedure và đầu mối hỗ trợ.
10. **Quản lý tài liệu:** chủ sở hữu, phiên bản, ngày rà soát và trạng thái.

Guideline nên viết rõ khi nào một khuyến nghị có thể được điều chỉnh và khi nào cần phê duyệt. Ví dụ, hướng dẫn có thể khuyến nghị dùng danh tính workload thay cho khóa truy cập dài hạn; nếu nền tảng cũ chưa hỗ trợ, người thực hiện cần tham khảo phương án thay thế đã được phê duyệt hoặc đề xuất ngoại lệ có kiểm soát.

## 8. Phân loại baseline theo loại tài sản và môi trường

Một tổ chức có nhiều loại tài sản với chức năng và rủi ro khác nhau. Baseline có thể được chia thành các nhóm để tránh áp dụng sai cấu hình.

| Nhóm baseline | Thành phần thường được xem xét |
|---|---|
| Máy chủ và hệ điều hành | Dịch vụ, tài khoản mặc định, cập nhật, quyền, log, mã hóa và cấu hình mạng |
| Máy trạm và thiết bị di động | Mã hóa ổ đĩa, khóa màn hình, EDR, quản lý thiết bị, cập nhật và quyền cài đặt |
| Cơ sở dữ liệu | Xác thực, phân quyền, mã hóa, audit log, tài khoản quản trị và sao lưu |
| Thiết bị mạng | Giao thức quản trị, tài khoản, firmware, cấu hình quản trị, log và phân đoạn mạng |
| Nền tảng cloud | IAM, network security, encryption, logging, key management, backup và cấu hình dịch vụ |
| Container và orchestration | Image nguồn, đặc quyền container, secret, network policy, runtime và registry |
| Ứng dụng | Xác thực, quản lý phiên, kiểm soát đầu vào, bảo vệ API, logging và xử lý lỗi |
| Tài khoản và danh tính | MFA, quyền tối thiểu, tài khoản đặc quyền, vòng đời danh tính và rà soát quyền |

Ngoài loại tài sản, có thể xây dựng profile theo môi trường:

- **Production:** yêu cầu chặt chẽ hơn về quyền, giám sát, sao lưu, thay đổi và khả năng phục hồi.
- **Development:** cần kiểm soát kho mã nguồn, bí mật, công cụ CI/CD, quyền truy cập và dữ liệu thử nghiệm.
- **Testing hoặc staging:** cần quản lý dữ liệu sao chép, quyền và kết nối đến production.
- **Môi trường nhạy cảm hoặc trọng yếu:** có thể cần kiểm soát bổ sung dựa trên tác động và nghĩa vụ.
- **Hệ thống cũ hoặc chuyên dụng:** có thể cần baseline riêng do giới hạn tương thích, kèm biện pháp bù trừ và kế hoạch thay thế.

Profile cần có tiêu chí phân loại rõ. Một tài sản không nên tự chọn profile ít nghiêm ngặt hơn chỉ vì profile đó dễ triển khai.

## 9. Tailoring: điều chỉnh baseline theo bối cảnh

Tailoring là quá trình điều chỉnh baseline hoặc lựa chọn profile để phù hợp với bối cảnh của tài sản. Điều chỉnh có thể gồm chọn tập kiểm soát áp dụng, bổ sung yêu cầu, xác định mục không áp dụng hoặc dùng biện pháp thay thế tương đương.

Tailoring cần dựa trên căn cứ như:

- Mục đích và kiến trúc của tài sản.
- Loại dữ liệu, mức phân loại và nghĩa vụ liên quan.
- Mối đe dọa, khả năng khai thác và mức độ quan trọng.
- Khả năng kỹ thuật, giới hạn nền tảng và tương thích ứng dụng.
- Mô hình vận hành, nhà cung cấp và trách nhiệm chia sẻ.
- Tác động đến tính sẵn sàng, hiệu năng và khả năng phục hồi.
- Kiểm soát bù trừ và rủi ro còn lại.

Ví dụ, một thiết bị công nghiệp cũ có thể không hỗ trợ cơ chế xác thực hiện đại. Tổ chức có thể giới hạn kết nối mạng, đặt thiết bị trong vùng phân đoạn riêng, kiểm soát truy cập qua jump host, giám sát phiên và xây dựng kế hoạch thay thế. Biện pháp thay thế phải được đánh giá xem có giảm rủi ro tương đương trong bối cảnh cụ thể hay không.

Tailoring không phải cách tùy ý hạ thấp yêu cầu. Mọi điều chỉnh cần ghi rõ mục tiêu, lý do, phạm vi, người phê duyệt, rủi ro còn lại, biện pháp bù trừ và thời điểm xem xét lại. Nếu điều chỉnh làm thay đổi mức rủi ro vượt khẩu vị, cần chuyển đến risk owner hoặc cấp có thẩm quyền.

## 10. Quản lý ngoại lệ baseline

Ngoại lệ là trường hợp tài sản không thể đáp ứng một hoặc nhiều yêu cầu baseline trong điều kiện hiện tại. Ngoại lệ có thể cần thiết do giới hạn kỹ thuật, yêu cầu tương thích, hoạt động liên tục hoặc phụ thuộc nhà cung cấp. Tuy nhiên, ngoại lệ làm giảm mức bảo vệ dự kiến và cần được quản lý như một quyết định rủi ro.

Một yêu cầu ngoại lệ nên nêu:

- Tài sản, hệ thống, môi trường và yêu cầu baseline liên quan.
- Lý do không thể đáp ứng và bằng chứng hỗ trợ.
- Kịch bản rủi ro và tác động có thể xảy ra.
- Phạm vi và thời gian ngoại lệ.
- Biện pháp bù trừ, giới hạn truy cập hoặc giám sát tăng cường.
- Risk owner, control owner và người phê duyệt có thẩm quyền.
- Ngày bắt đầu, ngày hết hạn và điều kiện xem xét lại.
- Kế hoạch khắc phục hoặc thay thế nếu ngoại lệ không nên kéo dài.

Ví dụ, máy chủ cũ chưa hỗ trợ bản vá mới có thể được tạm thời đặt trong vùng mạng hạn chế, chỉ cho phép kết nối từ các máy chủ quản trị được kiểm soát, tăng giám sát và sao lưu trước khi thay đổi. Ngoại lệ cần thời hạn, người chịu trách nhiệm và kế hoạch nâng cấp hoặc thay thế. Không nên gia hạn tự động mà không đánh giá lại rủi ro.

Ngoại lệ phải được rà soát khi có thay đổi về mức độ khai thác, dữ liệu, kết nối, chức năng hoặc khả năng thay thế. Nếu biện pháp bù trừ không còn hoạt động hoặc rủi ro vượt ngưỡng, tổ chức cần thu hẹp phạm vi, dừng dịch vụ hoặc chuyển cấp quyết định.

## 11. Kiểm tra tuân thủ baseline

Baseline chỉ có giá trị khi tổ chức biết tài sản có đáp ứng yêu cầu hay không. Việc kiểm tra có thể thực hiện khi xây dựng, trước khi đưa vào vận hành, định kỳ, sau thay đổi hoặc khi xuất hiện dấu hiệu rủi ro.

Các phương pháp kiểm tra gồm:

- **Đánh giá cấu hình tự động:** dùng công cụ quản lý cấu hình, cloud posture management hoặc scanner để so sánh trạng thái với yêu cầu.
- **Kiểm tra thủ công:** rà soát cấu hình, hồ sơ, quy trình hoặc bằng chứng trên mẫu đại diện.
- **Kiểm tra khi triển khai:** xác minh image, template, pipeline hoặc cấu hình trước khi đưa tài sản vào production.
- **Giám sát liên tục:** phát hiện drift hoặc thay đổi ngoài quy trình.
- **Đánh giá độc lập:** assurance hoặc kiểm toán kiểm tra phương pháp, phạm vi và kết quả theo kế hoạch.

Kết quả kiểm tra cần phân biệt:

| Trạng thái | Ý nghĩa |
|---|---|
| Đạt (compliant) | Có bằng chứng cho thấy yêu cầu được đáp ứng trong phạm vi và thời điểm kiểm tra |
| Không đạt (non-compliant) | Có bằng chứng cho thấy trạng thái thực tế không đáp ứng yêu cầu |
| Không áp dụng (not applicable) | Có căn cứ cho thấy yêu cầu không liên quan đến tài sản hoặc profile đó |
| Chưa xác minh (not assessed/unknown) | Chưa có đủ dữ liệu hoặc chưa thực hiện kiểm tra |
| Ngoại lệ được phê duyệt | Không đáp ứng baseline nhưng có quyết định rủi ro và biện pháp bù trừ được phê duyệt |

Không nên gộp “chưa xác minh” vào “đạt”. Một tài sản không gửi dữ liệu về công cụ kiểm tra không có nghĩa tài sản đó tuân thủ. Cần xác định lý do thiếu dữ liệu, người phụ trách và bước xác minh.

## 12. Quản lý configuration drift

Configuration drift là sự sai lệch giữa cấu hình thực tế và baseline được phê duyệt. Drift có thể xuất hiện do thay đổi khẩn cấp, thao tác thủ công, cập nhật phần mềm, cấu hình tự động bị lỗi hoặc tài khoản có quyền cao thay đổi thiết lập.

Quy trình quản lý drift nên gồm:

1. Phát hiện sai lệch và xác định tài sản, yêu cầu bị ảnh hưởng.
2. Xác minh thay đổi có được phê duyệt hay thuộc ngoại lệ hợp lệ không.
3. Đánh giá tác động và mức rủi ro phát sinh.
4. Khôi phục baseline hoặc triển khai biện pháp thay thế đã phê duyệt.
5. Ghi nhận nguyên nhân, người thực hiện và bằng chứng xử lý.
6. Cập nhật quy trình hoặc automation nếu drift xuất phát từ thiết kế chưa phù hợp.

Không phải mọi sai lệch đều phải tự động khôi phục ngay. Một thay đổi có thể là biện pháp ứng phó khẩn cấp hoặc điều chỉnh đã được phê duyệt nhưng baseline chưa cập nhật. Vì vậy, hệ thống phát hiện drift cần kết hợp với dữ liệu thay đổi và hồ sơ ngoại lệ để tránh ghi đè một cấu hình hợp lệ.

## 13. Vòng đời và quản lý phiên bản

Baseline và guideline cần được quản lý như tài liệu có chủ sở hữu và vòng đời rõ ràng. Một baseline lỗi thời có thể yêu cầu cấu hình không còn phù hợp, bỏ sót mối đe dọa mới hoặc gây gián đoạn khi áp dụng.

Vòng đời thường gồm:

1. Đề xuất hoặc nhận diện nhu cầu tạo mới/cập nhật.
2. Xác định chủ sở hữu, phạm vi và nguồn tham chiếu.
3. Soạn yêu cầu hoặc khuyến nghị và đánh giá tác động.
4. Thử nghiệm trên môi trường đại diện.
5. Tham vấn các nhóm vận hành, kiến trúc, an toàn thông tin, nghiệp vụ và nhà cung cấp khi cần.
6. Phê duyệt đúng thẩm quyền và công bố phiên bản.
7. Triển khai, truyền thông, đào tạo và tích hợp vào quy trình.
8. Theo dõi tuân thủ, ngoại lệ và hiệu quả.
9. Rà soát định kỳ hoặc khi có sự kiện thay đổi.
10. Thay thế hoặc ngừng phiên bản cũ, lưu hồ sơ theo chính sách lưu giữ.

Mỗi tài liệu nên có mã, tên, chủ sở hữu, người phê duyệt, phiên bản, ngày hiệu lực, ngày rà soát tiếp theo, phạm vi, trạng thái và lịch sử thay đổi. Khi cập nhật, cần mô tả nội dung thay đổi, lý do, tài sản bị ảnh hưởng và cách xử lý các hệ thống chưa thể chuyển sang phiên bản mới.

Các sự kiện kích hoạt rà soát có thể gồm:

- Hệ điều hành, nền tảng, phần mềm hoặc dịch vụ cloud có phiên bản mới.
- Nhà sản xuất thay đổi hướng dẫn bảo mật hoặc ngừng hỗ trợ.
- Xuất hiện lỗ hổng hoặc kỹ thuật tấn công làm thay đổi giả định rủi ro.
- Tổ chức triển khai kiến trúc, loại dữ liệu hoặc mô hình vận hành mới.
- Kết quả kiểm toán, sự cố hoặc kiểm tra cho thấy baseline chưa hiệu quả.
- Thay đổi pháp lý, hợp đồng hoặc yêu cầu khách hàng.
- Ngoại lệ tăng nhiều hoặc kéo dài cho thấy baseline không còn khả thi.

## 14. Ví dụ: baseline cho máy chủ ứng dụng trong môi trường production

Giả sử một doanh nghiệp vận hành máy chủ Linux để cung cấp API xử lý dữ liệu khách hàng. Máy chủ thuộc môi trường production, được quản trị qua nền tảng cloud và có kết nối đến cơ sở dữ liệu.

Tổ chức xây dựng baseline dựa trên phân loại dữ liệu, mức độ quan trọng, kiến trúc, tiêu chuẩn nội bộ và hướng dẫn bảo mật phù hợp với phiên bản hệ điều hành. Một phần nội dung có thể gồm:

| Nhóm | Yêu cầu baseline minh họa | Cách xác minh |
|---|---|---|
| Thành phần cài đặt | Chỉ cài gói và dịch vụ cần cho chức năng máy chủ | Kiểm kê package và dịch vụ đang chạy |
| Tài khoản | Tắt tài khoản mặc định không cần thiết; quản lý quyền quản trị qua danh tính được kiểm soát | Đối chiếu danh sách tài khoản, nhóm quyền và log |
| Truy cập quản trị | Hạn chế nguồn truy cập, dùng xác thực phù hợp và ghi nhận phiên quản trị | Kiểm tra cấu hình mạng, IAM, MFA và log |
| Cập nhật | Theo dõi bản vá bảo mật và xử lý theo thời hạn được quy định | Đối chiếu phiên bản, báo cáo lỗ hổng và hồ sơ thay đổi |
| Log | Ghi nhận sự kiện xác thực, quản trị và thay đổi cấu hình; chuyển log đến nền tảng tập trung | Kiểm tra cấu hình logging và sự kiện thực tế |
| Mã hóa | Bảo vệ dữ liệu và kênh truyền theo phân loại, kiến trúc và tiêu chuẩn | Kiểm tra cấu hình lưu trữ, TLS và quản lý khóa |
| Sao lưu | Có bản sao phù hợp với yêu cầu khôi phục và được kiểm tra định kỳ | Xem lịch sử sao lưu và kết quả kiểm thử phục hồi |
| Giám sát | Có cảnh báo cho sự kiện quan trọng và đầu mối xử lý | Kiểm tra rule, cảnh báo thử và hồ sơ xử lý |

Guideline đi kèm có thể giải thích cách chọn image hệ điều hành, cách quản lý khóa, cách cấu hình log, cách kiểm tra bản vá và cách xử lý khi ứng dụng cần một dịch vụ đặc thù. Procedure mô tả thao tác triển khai và rollback; checklist nghiệm thu lưu kết quả kiểm tra trước khi đưa máy chủ vào production.

Nếu một ứng dụng cũ cần cổng hoặc dịch vụ không có trong baseline chung, nhóm vận hành không tự ý bỏ qua yêu cầu. Họ mô tả lý do, đánh giá tác động, đề xuất giới hạn mạng hoặc kiểm soát bù trừ, rồi gửi yêu cầu ngoại lệ cho người có thẩm quyền. Nếu được phê duyệt, ngoại lệ có phạm vi và thời hạn cụ thể; sau khi ứng dụng được nâng cấp, ngoại lệ được đóng bằng bằng chứng.

## 15. Ví dụ: guideline cho quản lý bí mật trong phát triển phần mềm

Một guideline về quản lý bí mật có thể hướng dẫn nhóm phát triển áp dụng các nguyên tắc sau:

- Không ghi mật khẩu, API key, token hoặc private key vào mã nguồn, file cấu hình được commit hay tài liệu dùng chung.
- Dùng kho bí mật được tổ chức phê duyệt và phân quyền theo ứng dụng, môi trường và vai trò.
- Ưu tiên danh tính workload và thông tin xác thực ngắn hạn nếu nền tảng hỗ trợ.
- Không dùng chung một bí mật giữa development, testing và production nếu có thể tách riêng.
- Hạn chế bí mật xuất hiện trong log, thông báo lỗi, ticket hoặc dữ liệu debug.
- Luân chuyển hoặc thu hồi bí mật khi có nghi ngờ lộ lọt, thay đổi nhân sự, thay đổi nhà cung cấp hoặc theo yêu cầu của tiêu chuẩn.
- Kiểm tra bí mật bằng công cụ phù hợp trong pipeline và xử lý phát hiện theo quy trình.
- Lưu bằng chứng về quyền truy cập, luân chuyển và xử lý sự cố mà không sao chép giá trị bí mật vào hồ sơ.

Guideline có thể đưa ví dụ về cách tham chiếu secret manager trong pipeline, cách phân quyền và cách xử lý một khóa bị commit nhầm. Nếu nhóm cần phương án khác do giới hạn nền tảng, họ cần đánh giá rủi ro và tham khảo quy trình ngoại lệ.

## 16. Vai trò và trách nhiệm trong quản lý baseline, guideline

Quản lý tài liệu cần có chủ sở hữu và cơ chế phối hợp rõ ràng.

| Vai trò | Trách nhiệm thường gặp |
|---|---|
| Chủ sở hữu policy/standard | Đảm bảo baseline và guideline phù hợp với yêu cầu cấp trên, khẩu vị rủi ro và nghĩa vụ |
| Baseline owner | Duy trì phạm vi, yêu cầu kỹ thuật, nguồn tham chiếu, phiên bản và quy trình rà soát |
| Guideline author hoặc maintainer | Soạn hướng dẫn, ví dụ, lựa chọn và lưu ý triển khai; cập nhật khi thực hành thay đổi |
| Control owner | Bảo đảm kiểm soát liên quan được triển khai, vận hành và tạo bằng chứng |
| System/service owner | Xác nhận tài sản thuộc phạm vi, mức quan trọng và tác động khi áp dụng |
| Nhóm vận hành/kỹ thuật | Thực hiện cấu hình, kiểm tra, khắc phục drift và cung cấp bằng chứng |
| Risk owner | Xem xét rủi ro còn lại và quyết định chấp nhận trong thẩm quyền |
| Security/risk function | Đưa ra phương pháp, tư vấn, giám sát mức tuân thủ và thách thức ngoại lệ |
| Cấp phê duyệt | Phê duyệt tài liệu và ngoại lệ theo chính sách ủy quyền |

Một người có thể kiêm nhiều vai trò ở tổ chức nhỏ, nhưng quyền soạn, phê duyệt, triển khai và đánh giá cần được xác định để quản lý xung đột lợi ích. Người viết baseline không nhất thiết là người duy nhất phê duyệt kết quả triển khai hoặc chấp nhận rủi ro ngoại lệ.

## 17. Bằng chứng và chỉ số quản lý baseline

Tổ chức cần lưu bằng chứng cho thấy baseline được phê duyệt, truyền đạt, áp dụng và kiểm tra. Hồ sơ có thể gồm:

- Phiên bản baseline và quyết định phê duyệt.
- Danh mục tài sản, profile và phạm vi áp dụng.
- Kết quả thử nghiệm và đánh giá tác động.
- Cấu hình triển khai hoặc trạng thái từ công cụ quản lý cấu hình.
- Báo cáo kiểm tra tuân thủ, nguồn dữ liệu và thời điểm trích xuất.
- Danh sách drift, phát hiện, hành động khắc phục và kết quả xác minh.
- Hồ sơ ngoại lệ, người phê duyệt, biện pháp bù trừ và ngày hết hạn.
- Kết quả rà soát định kỳ và lịch sử cập nhật.

Một số chỉ số có thể theo dõi:

| Chỉ số | Cách tính hoặc ý nghĩa |
|---|---|
| Tỷ lệ tài sản có baseline áp dụng | Số tài sản thuộc phạm vi đã gắn profile / tổng số tài sản thuộc phạm vi |
| Tỷ lệ tuân thủ | Số yêu cầu đạt / tổng số yêu cầu áp dụng đã đánh giá |
| Tỷ lệ tài sản chưa xác minh | Số tài sản chưa có kết quả kiểm tra / tổng số tài sản thuộc phạm vi |
| Tuổi drift | Thời gian từ lúc phát hiện sai lệch đến khi khắc phục hoặc có ngoại lệ |
| Tỷ lệ ngoại lệ quá hạn | Số ngoại lệ hết hạn chưa đóng hoặc chưa phê duyệt lại / tổng số ngoại lệ |
| Thời gian cập nhật baseline | Thời gian từ khi có thay đổi trọng yếu đến khi baseline được rà soát và xử lý |

Chỉ số cần có định nghĩa, nguồn dữ liệu, chủ sở hữu, chu kỳ và ngưỡng hành động. Tỷ lệ tuân thủ cao không tự chứng minh tài sản an toàn nếu phạm vi kiểm kê thiếu hoặc yêu cầu không còn phù hợp. Nên kết hợp chỉ số với kiểm tra mẫu, phân tích ngoại lệ, dữ liệu sự cố và đánh giá rủi ro.

## 18. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách cải thiện |
|---|---|---|
| Dùng một baseline cho mọi hệ thống | Yêu cầu không phù hợp với chức năng, môi trường hoặc mức rủi ro | Xây dựng profile theo loại tài sản và bối cảnh |
| Sao chép benchmark mà không thử nghiệm | Cấu hình có thể gây lỗi, giảm hiệu năng hoặc không phù hợp kiến trúc | Đánh giá tác động, thử nghiệm và tailoring trước khi áp dụng |
| Baseline dùng từ ngữ mơ hồ | Không thể xác định đạt hay không đạt | Viết yêu cầu có phạm vi, tiêu chí và phương pháp xác minh |
| Guideline chứa yêu cầu bắt buộc nhưng không nêu căn cứ | Người đọc không biết điều gì là bắt buộc | Dẫn chiếu policy/standard và phân biệt yêu cầu với khuyến nghị |
| Không có chủ sở hữu tài liệu | Baseline lỗi thời và ngoại lệ không được xử lý | Gán owner, người phê duyệt và lịch rà soát |
| Coi không có dữ liệu là tuân thủ | Bỏ sót tài sản hoặc khoảng trống giám sát | Phân biệt đạt, không đạt, không áp dụng và chưa xác minh |
| Ngoại lệ kéo dài vô thời hạn | Rủi ro giảm bảo vệ tích tụ và không được xem xét lại | Đặt thời hạn, biện pháp bù trừ và người phê duyệt |
| Chỉ kiểm tra khi kiểm toán yêu cầu | Drift tồn tại lâu và không được phát hiện | Tích hợp kiểm tra vào provisioning và giám sát liên tục |
| Không cập nhật khi công nghệ thay đổi | Yêu cầu có thể lỗi thời hoặc không còn khả thi | Dùng sự kiện thay đổi để kích hoạt rà soát |
| Đo tỷ lệ tuân thủ mà không kiểm tra chất lượng dữ liệu | Báo cáo có thể đẹp nhưng không phản ánh thực tế | Xác minh tổng thể, nguồn và các trường hợp không có dữ liệu |

## 19. Quy trình áp dụng baseline cho một tài sản mới

Khi một hệ thống hoặc tài sản mới được tạo, baseline nên được xem xét sớm trong vòng đời thay vì đợi đến khi kiểm toán.

```mermaid
flowchart TD
    A[Đăng ký tài sản và mục đích sử dụng] --> B[Phân loại dữ liệu và mức độ quan trọng]
    B --> C[Chọn baseline/profile phù hợp]
    C --> D[Triển khai cấu hình và kiểm soát]
    D --> E[Kiểm tra chức năng và tuân thủ]
    E --> F{Đáp ứng baseline?}
    F -->|Có| G[Phê duyệt nghiệm thu và lưu bằng chứng]
    F -->|Không| H[Khắc phục hoặc yêu cầu ngoại lệ]
    H --> I[Đánh giá rủi ro và phê duyệt đúng thẩm quyền]
    I --> E
    G --> J[Giám sát drift và rà soát định kỳ]
    J --> K[Thay đổi nền tảng hoặc rủi ro?]
    K -->|Có| C
    K -->|Không| J
```

Trình tự có thể được tự động hóa trong pipeline hoặc quy trình provisioning. Tuy nhiên, cần có cơ chế xử lý khi công cụ không đánh giá được một yêu cầu, khi dữ liệu nguồn thiếu hoặc khi ngoại lệ cần quyết định của con người.

## Tự kiểm tra

Khi xây dựng hoặc áp dụng baseline và guideline, hãy tự hỏi:

- Baseline có xác định rõ tài sản, phiên bản, môi trường và profile áp dụng không?
- Mỗi yêu cầu có mục tiêu, tiêu chí đạt và cách xác minh không?
- Nguồn tham chiếu có phù hợp và được kiểm tra phiên bản không?
- Baseline đã được thử nghiệm về bảo mật, chức năng và khả năng vận hành chưa?
- Guideline có phân biệt rõ khuyến nghị với yêu cầu bắt buộc không?
- Tailoring và ngoại lệ có căn cứ, người phê duyệt, thời hạn và biện pháp bù trừ không?
- Tổ chức có phân biệt trạng thái chưa xác minh với tuân thủ không?
- Có theo dõi drift và khắc phục theo mức độ rủi ro không?
- Tài liệu có chủ sở hữu, phiên bản, ngày hiệu lực và điều kiện rà soát không?
- Bằng chứng có thể truy xuất để hỗ trợ quyết định và kiểm toán không?

Nếu chưa thể trả lời, cần ghi rõ khoảng trống, người phụ trách và bước xác minh. Baseline tốt phải đủ cụ thể để kiểm tra và đủ phù hợp để triển khai; guideline tốt giúp người thực hiện hiểu yêu cầu, lựa chọn cách làm và nhận biết khi nào cần xin quyết định.

## Kết luận

Baseline và guideline giúp tổ chức chuyển chính sách và tiêu chuẩn thành thực hành an toàn thông tin nhất quán. Baseline xác định trạng thái tối thiểu cho loại tài sản hoặc môi trường; guideline giải thích cách tiếp cận, lựa chọn và lưu ý khi triển khai. Cả hai cần có phạm vi, chủ sở hữu, căn cứ, phiên bản và quan hệ rõ với policy, standard, procedure và hồ sơ bằng chứng.

Baseline cần được xây dựng dựa trên tài sản và rủi ro, thử nghiệm trước khi áp dụng, điều chỉnh có kiểm soát và kiểm tra liên tục. Ngoại lệ phải có lý do, người phê duyệt, thời hạn và biện pháp bù trừ. Khi các yêu cầu được quản lý theo vòng đời và có bằng chứng đáng tin cậy, tổ chức có thể đánh giá mức bảo vệ, phát hiện sai lệch và đưa ra quyết định về rủi ro còn lại một cách nhất quán.
