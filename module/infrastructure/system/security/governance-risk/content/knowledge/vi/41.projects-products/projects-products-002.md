# Product security risk

Rủi ro an toàn thông tin trong dự án và sản phẩm (product security risk) là khả năng một điểm yếu, quyết định thiết kế, lỗi triển khai, phụ thuộc hoặc cách vận hành làm ảnh hưởng đến tính bí mật, toàn vẹn, sẵn sàng và quyền riêng tư của dữ liệu, hệ thống, người dùng hoặc hoạt động kinh doanh. Rủi ro có thể xuất hiện từ lúc hình thành ý tưởng, trong quá trình thiết kế và phát triển, khi tích hợp nhà cung cấp, lúc phát hành, cũng như trong suốt thời gian sản phẩm được vận hành và bảo trì.

Quản trị rủi ro an toàn thông tin trong dự án và sản phẩm là việc đưa yêu cầu bảo mật, đánh giá rủi ro, quyết định xử lý và bằng chứng vào vòng đời phát triển. Mục tiêu là nhận diện sớm các rủi ro có thể ảnh hưởng đến mục tiêu sản phẩm, lựa chọn biện pháp phù hợp, xác định ai có quyền chấp nhận rủi ro còn lại và duy trì khả năng giám sát sau phát hành.

Một sản phẩm có thể đáp ứng yêu cầu chức năng và tiến độ nhưng vẫn tạo ra rủi ro lớn nếu thiết kế quyền truy cập quá rộng, lưu dữ liệu không cần thiết, dùng thành phần lỗi thời hoặc thiếu khả năng khôi phục. Vì vậy, an toàn thông tin cần được xem xét cùng yêu cầu nghiệp vụ, kiến trúc, trải nghiệm người dùng, vận hành và chi phí trong toàn bộ vòng đời.

## Product security risk là gì?

Product security risk là rủi ro gắn với một sản phẩm, dịch vụ hoặc thành phần được phát triển, mua, tích hợp hay thay đổi. Phạm vi có thể gồm ứng dụng web/mobile, API, nền tảng SaaS, thiết bị IoT, phần mềm nội bộ, dịch vụ cloud, thư viện, mô hình AI hoặc một tính năng mới.

Rủi ro thường hình thành từ sự kết hợp của:

- **Tài sản và mục tiêu cần bảo vệ:** dữ liệu khách hàng, thông tin xác thực, mã nguồn, khóa, giao dịch, dịch vụ và uy tín.
- **Mối đe dọa:** đối tượng hoặc điều kiện có thể gây hại, như kẻ tấn công, người dùng nội bộ lạm quyền, lỗi vận hành hoặc sự cố nhà cung cấp.
- **Điểm yếu:** lỗi thiết kế, cấu hình, mã nguồn, quy trình, quyền truy cập hoặc kiểm soát.
- **Mức phơi bày:** khả năng tiếp cận qua Internet, API, thiết bị, tích hợp, tài khoản hoặc nhà cung cấp.
- **Hậu quả:** mất dữ liệu, gian lận, gián đoạn, vi phạm nghĩa vụ, tổn hại người dùng hoặc thiệt hại tài chính/danh tiếng.
- **Kiểm soát hiện có:** biện pháp phòng ngừa, phát hiện, ứng phó và phục hồi có thể làm giảm khả năng hoặc tác động.

Product security risk khác với lỗi kỹ thuật đơn lẻ. Một lỗ hổng là một điểm yếu; rủi ro phụ thuộc vào khả năng bị khai thác, phạm vi phơi bày, tài sản bị ảnh hưởng, kiểm soát và hậu quả. Cùng một lỗ hổng có thể tạo mức rủi ro khác nhau ở hai sản phẩm vì dữ liệu, quyền, kiến trúc và bối cảnh vận hành khác nhau.

## Vì sao cần quản trị rủi ro ngay trong dự án?

Quyết định ở giai đoạn đầu thường định hình mức độ an toàn của sản phẩm trong nhiều năm. Nếu kiến trúc không hỗ trợ phân tách dữ liệu, kiểm soát truy cập hoặc ghi log, việc khắc phục sau phát hành có thể tốn kém và làm gián đoạn khách hàng. Nếu nhà cung cấp được tích hợp mà chưa đánh giá quyền truy cập và luồng dữ liệu, tổ chức có thể phát hiện phụ thuộc quan trọng quá muộn.

Quản trị rủi ro từ sớm giúp:

- phát hiện vấn đề trước khi chi phí thay đổi tăng cao;
- đưa yêu cầu bảo mật vào backlog, tiêu chí nghiệm thu và hợp đồng;
- lựa chọn kiến trúc, công nghệ và nhà cung cấp phù hợp;
- tránh thu thập dữ liệu hoặc cấp quyền vượt nhu cầu;
- giảm lỗi nghiêm trọng trước khi phát hành;
- xác định ngoại lệ và người có thẩm quyền chấp nhận;
- chuẩn bị giám sát, ứng phó và khôi phục trước khi có người dùng thật;
- duy trì bằng chứng cho assurance, kiểm toán và trách nhiệm giải trình.

Quản trị rủi ro không nên chỉ diễn ra ở một buổi review trước release. Mục đích, dữ liệu, kiến trúc, thư viện, nhà cung cấp và mối đe dọa có thể thay đổi trong quá trình phát triển và vận hành. Mỗi thay đổi trọng yếu cần kích hoạt đánh giá lại phù hợp.

## Nguyên tắc quản trị rủi ro an toàn thông tin trong dự án và sản phẩm

- **Theo rủi ro:** tập trung nguồn lực vào tài sản, luồng dữ liệu, chức năng và điểm phơi bày có hậu quả lớn.
- **Tích hợp vào vòng đời:** đưa yêu cầu và kiểm tra vào các giai đoạn, thay vì chờ đến cuối dự án.
- **Bảo mật theo thiết kế:** cân nhắc bảo mật và quyền riêng tư ngay khi xác định mục tiêu, kiến trúc và trải nghiệm.
- **Trách nhiệm rõ ràng:** mỗi rủi ro có chủ sở hữu; mỗi kiểm soát có người thiết kế/vận hành; quyết định chấp nhận thuộc đúng thẩm quyền.
- **Có thể kiểm chứng:** yêu cầu có tiêu chí nghiệm thu, nguồn bằng chứng và cách xác minh.
- **Tương xứng:** mức kiểm soát phù hợp với dữ liệu, mức truy cập, độ trọng yếu và khả năng chịu đựng rủi ro.
- **Liên tục:** đánh giá lại khi có thay đổi, sự cố, phát hiện mới hoặc thông tin về mối đe dọa.
- **Có thể phục hồi:** giả định rằng phòng ngừa có thể thất bại và thiết kế khả năng phát hiện, ứng phó, khôi phục.
- **Minh bạch về ngoại lệ:** ghi nhận lý do, tác động, biện pháp bù trừ, thời hạn và người phê duyệt.

Không phải dự án nào cũng cần cùng một bộ hồ sơ hoặc cùng mức kiểm thử. Một thay đổi giao diện ít tác động có thể cần đánh giá gọn; một sản phẩm xử lý dữ liệu nhạy cảm, có quyền quản trị rộng hoặc phục vụ hoạt động trọng yếu cần quy trình sâu hơn.

## Phân loại dự án và sản phẩm theo mức rủi ro

Phân loại ban đầu giúp xác định mức review, chuyên môn và bằng chứng cần thiết. Tổ chức có thể xây dựng tiêu chí theo quy mô và ngành của mình.

| Mức tham khảo | Đặc điểm dự án/sản phẩm | Cách tiếp cận quản trị |
|---|---|---|
| Thấp | Thay đổi nhỏ, không xử lý dữ liệu nhạy cảm, không mở bề mặt truy cập mới và không ảnh hưởng dịch vụ trọng yếu | Sàng lọc nhanh, kiểm tra tiêu chuẩn cơ bản và xác nhận chủ sở hữu |
| Trung bình | Có dữ liệu nội bộ/khách hàng giới hạn, tích hợp hệ thống hoặc thay đổi quyền truy cập | Đánh giá rủi ro có cấu trúc, threat modeling phù hợp, kiểm thử bảo mật và rà soát trước phát hành |
| Cao | Xử lý dữ liệu nhạy cảm, mở API công khai, tích hợp thanh toán/định danh hoặc có quyền truy cập rộng | Review kiến trúc chuyên sâu, đánh giá quyền riêng tư, kiểm thử độc lập theo rủi ro và release gate rõ |
| Trọng yếu | Hỗ trợ hoạt động thiết yếu, quản lý tài sản quan trọng, ảnh hưởng lớn nếu bị xâm phạm hoặc gián đoạn | Governance cấp cao, đánh giá độc lập, kiểm thử phục hồi, giám sát tăng cường và quyết định rủi ro theo thẩm quyền cao hơn |

Phân loại cần dựa trên tác động và mức phơi bày thực tế, không chỉ dựa trên ngân sách hoặc kích thước nhóm phát triển. Một dịch vụ nhỏ có quyền truy cập vào hệ thống định danh hoặc dữ liệu nhạy cảm vẫn có thể có mức rủi ro cao.

Các tiêu chí sàng lọc có thể gồm:

- loại dữ liệu và nhóm người dùng;
- mức độ công khai và khả năng tiếp cận từ bên ngoài;
- quyền của ứng dụng, dịch vụ và tài khoản vận hành;
- mức độ trọng yếu của chức năng và thời gian gián đoạn có thể chịu đựng;
- kết nối với hệ thống nội bộ, API và nhà cung cấp;
- mức độ thay đổi kiến trúc hoặc công nghệ;
- sử dụng mã nguồn mở, thành phần bên thứ ba và mô hình AI;
- yêu cầu pháp lý, hợp đồng và tiêu chuẩn nội bộ;
- khả năng giám sát, ứng phó và khôi phục.

## Quản trị rủi ro theo vòng đời dự án và sản phẩm

Quy trình nên bắt đầu từ ý tưởng và tiếp tục qua thiết kế, xây dựng, kiểm thử, phát hành, vận hành, thay đổi và kết thúc vòng đời.

~~~mermaid
flowchart TD
    A[Ý tưởng và đề xuất sản phẩm] --> B[Sàng lọc và phân loại rủi ro]
    B --> C[Yêu cầu bảo mật và quyền riêng tư]
    C --> D[Thiết kế kiến trúc và threat modeling]
    D --> E[Phát triển và quản lý phụ thuộc]
    E --> F[Kiểm thử và xác minh kiểm soát]
    F --> G{Đạt release criteria?}
    G -->|Chưa| H[Khắc phục hoặc trình ngoại lệ]
    H --> F
    G -->|Đạt| I[Phê duyệt và phát hành]
    I --> J[Giám sát, ứng phó và bảo trì]
    J --> K[Thay đổi hoặc kết thúc vòng đời]
    K --> B
~~~

### 1. Ý tưởng và khởi tạo

Ở giai đoạn đề xuất, nhóm cần mô tả mục tiêu sản phẩm, nhóm người dùng, dữ liệu, dịch vụ phụ thuộc, mô hình triển khai và lợi ích dự kiến. Đây là lúc xác định chủ sở hữu sản phẩm, chủ sở hữu dữ liệu, người phụ trách kỹ thuật và đầu mối an toàn thông tin.

Hoạt động cần thực hiện:

- xác định mục đích và phạm vi sản phẩm;
- nhận diện dữ liệu và tài sản quan trọng;
- xác định người dùng, vai trò và kênh truy cập;
- lập sơ đồ tích hợp và phụ thuộc sơ bộ;
- sàng lọc quyền riêng tư và nghĩa vụ tuân thủ;
- phân loại mức rủi ro ban đầu;
- ước lượng nguồn lực cho bảo mật, kiểm thử và vận hành.

Kết quả có thể là security intake hoặc project risk brief, trong đó nêu phạm vi, giả định, rủi ro ban đầu, yêu cầu review và người chịu trách nhiệm.

### 2. Phân tích yêu cầu

Yêu cầu bảo mật cần được viết thành điều kiện có thể kiểm tra, gắn với chức năng và tiêu chí nghiệm thu. Ví dụ:

- chỉ người dùng đã xác thực và được cấp quyền mới xem được hồ sơ;
- người dùng chỉ truy cập dữ liệu thuộc phạm vi được phép;
- thao tác quản trị phải được ghi log và có thể truy xuất;
- dữ liệu nhạy cảm được bảo vệ khi truyền và lưu theo tiêu chuẩn nội bộ;
- token và phiên đăng nhập có thời hạn, có thể thu hồi;
- chức năng xuất dữ liệu có giới hạn, ghi nhận và phê duyệt phù hợp;
- hệ thống có thể khôi phục theo mục tiêu đã thống nhất;
- sự kiện bảo mật được chuyển đến đầu mối giám sát.

Yêu cầu phi chức năng cần bao gồm bảo mật, quyền riêng tư, tính sẵn sàng, khả năng phục hồi, khả năng quan sát và vận hành. Nếu chỉ ghi “ứng dụng phải an toàn”, nhóm không có tiêu chí rõ để thiết kế và kiểm thử.

### 3. Thiết kế kiến trúc và threat modeling

Ở giai đoạn thiết kế, nhóm cần mô tả thành phần, luồng dữ liệu, ranh giới tin cậy, danh tính, quyền, giao diện và phụ thuộc. Threat modeling giúp suy nghĩ có cấu trúc về cách sản phẩm có thể bị lạm dụng hoặc thất bại.

Các câu hỏi cần xem xét:

- tài sản nào có giá trị và hậu quả nếu bị lộ, sửa hoặc mất khả dụng?
- ai có thể tương tác với hệ thống và qua kênh nào?
- dữ liệu đi qua thành phần hoặc bên thứ ba nào?
- ranh giới tin cậy nằm ở đâu?
- chức năng nào có quyền cao hoặc xử lý dữ liệu nhạy cảm?
- kẻ tấn công hoặc người dùng nội bộ có thể lạm dụng luồng nào?
- kiểm soát nào phòng ngừa, phát hiện, ứng phó và phục hồi?

Có thể dùng STRIDE, attack tree, misuse case hoặc phương pháp phù hợp khác. Công cụ chỉ hỗ trợ tư duy; chất lượng phụ thuộc vào hiểu biết về kiến trúc, mục tiêu và bối cảnh. Kết quả threat modeling cần chuyển thành rủi ro, yêu cầu, quyết định thiết kế và hành động có chủ sở hữu.

### 4. Phát triển và tích hợp

Trong quá trình xây dựng, rủi ro có thể phát sinh từ mã nguồn, thư viện, cấu hình, bí mật, pipeline, môi trường và quyền của đội phát triển. Các thực hành cần xem xét:

- rà soát mã theo mức rủi ro;
- phân tích mã tĩnh (SAST) và kiểm tra thành phần phụ thuộc (SCA);
- quét bí mật và thông tin xác thực trong repository;
- quản lý phiên bản và nguồn gốc artifact;
- bảo vệ pipeline CI/CD và tài khoản triển khai;
- tách biệt môi trường phát triển, kiểm thử và sản xuất;
- giới hạn dữ liệu thật trong môi trường thử nghiệm;
- kiểm soát thay đổi cấu hình và quyền merge/release;
- theo dõi lỗ hổng trong thư viện và thành phần bên thứ ba.

Kết quả công cụ cần được phân loại và xác minh. Một cảnh báo tự động không nhất thiết là lỗ hổng có thể khai thác; ngược lại, không có cảnh báo không chứng minh mã an toàn. Cần kết hợp review, kiểm thử và phân tích bối cảnh.

### 5. Kiểm thử và xác minh

Trước khi phát hành, nhóm cần kiểm tra các yêu cầu và kiểm soát đã xác định. Phương pháp có thể gồm:

- kiểm thử chức năng bảo mật và phân quyền;
- kiểm thử xác thực, quản lý phiên và kiểm soát truy cập;
- kiểm thử API, xác thực đầu vào và xử lý lỗi;
- kiểm tra cấu hình cloud, mạng và môi trường;
- kiểm tra lỗ hổng và thành phần phụ thuộc;
- kiểm thử xâm nhập theo phạm vi và rủi ro;
- kiểm thử khôi phục và khả năng vận hành;
- kiểm tra log, cảnh báo và quy trình ứng phó;
- xác minh quyền riêng tư, lưu giữ và xóa dữ liệu.

Phạm vi, môi trường, dữ liệu thử nghiệm, tiêu chí đạt và cách xử lý phát hiện cần được thống nhất. Kiểm thử trên môi trường thật cần được phê duyệt và kiểm soát để tránh ảnh hưởng người dùng hoặc dữ liệu.

### 6. Phát hành

Release gate là điểm kiểm soát trước khi sản phẩm được đưa vào sử dụng. Quyết định phát hành cần dựa trên mức độ đáp ứng yêu cầu, tình trạng phát hiện, rủi ro còn lại, khả năng giám sát và phương án khôi phục.

Trước khi phát hành, cần xác nhận:

- các yêu cầu bảo mật trọng yếu đã được kiểm thử;
- lỗ hổng và phát hiện có mức độ nghiêm trọng cao đã được xử lý hoặc có quyết định ngoại lệ hợp lệ;
- cấu hình và quyền truy cập sản xuất được kiểm tra;
- bí mật và khóa được quản lý đúng;
- log, cảnh báo và đầu mối ứng phó đã sẵn sàng;
- sao lưu, khôi phục và rollback đã được chuẩn bị;
- tài liệu vận hành và hướng dẫn hỗ trợ đã hoàn tất;
- rủi ro còn lại được ghi nhận và phê duyệt đúng thẩm quyền.

Không nên xem việc hoàn tất sprint hoặc đạt tiến độ kinh doanh là bằng chứng sản phẩm đã sẵn sàng về an toàn thông tin. Nếu điều kiện release gate chưa đạt, cần khắc phục, giảm phạm vi phát hành hoặc chuyển cấp quyết định theo quy trình.

### 7. Vận hành và bảo trì

Sau phát hành, sản phẩm tiếp tục chịu ảnh hưởng từ thay đổi mối đe dọa, lỗ hổng mới, thay đổi người dùng, dữ liệu, nhà cung cấp và cấu hình. Cần duy trì:

- giám sát log, cảnh báo và hành vi bất thường;
- quản lý lỗ hổng, bản vá và cấu hình;
- rà soát tài khoản, quyền và bí mật;
- theo dõi thành phần phụ thuộc và thông báo bảo mật;
- sao lưu, kiểm thử khôi phục và diễn tập ứng phó;
- đánh giá rủi ro khi thêm tính năng hoặc tích hợp;
- quản lý sự cố và hành động khắc phục;
- rà soát định kỳ rủi ro còn lại và ngoại lệ.

### 8. Kết thúc vòng đời

Khi sản phẩm hoặc thành phần ngừng sử dụng, cần xử lý dữ liệu, tài khoản, khóa, tài sản, kết nối và phụ thuộc. Cần xác định việc lưu trữ hoặc xóa dữ liệu, thu hồi quyền, tắt endpoint, lưu bằng chứng cần thiết và chuyển giao trách nhiệm nếu dịch vụ được thay thế.

Một sản phẩm ngừng phát triển nhưng vẫn chạy trên Internet vẫn là tài sản có rủi ro. Cần có kế hoạch ngừng dịch vụ, thời hạn hỗ trợ, thông báo người dùng và xác minh việc loại bỏ khỏi môi trường.

## Quản lý yêu cầu bảo mật và tiêu chí nghiệm thu

Security requirements cần được liên kết với rủi ro và tiêu chí nghiệm thu để có thể xác minh trong backlog và pipeline.

| Nhóm yêu cầu | Ví dụ yêu cầu | Cách xác minh |
|---|---|---|
| Xác thực | Tài khoản quản trị phải dùng MFA | Kiểm tra cấu hình và thử đăng nhập |
| Phân quyền | Người dùng chỉ truy cập tài nguyên thuộc tenant của mình | Kiểm thử phân quyền và kiểm tra truy vấn dữ liệu |
| Bảo vệ dữ liệu | Dữ liệu nhạy cảm được mã hóa khi truyền và lưu | Kiểm tra cấu hình TLS, mã hóa lưu trữ và quản lý khóa |
| Quản lý phiên | Phiên hết hạn và có thể thu hồi | Kiểm thử timeout, logout và thu hồi token |
| Ghi log | Thao tác quản trị được ghi nhận có định danh và thời gian | Kiểm tra sự kiện, nguồn log và khả năng truy xuất |
| Khôi phục | Dữ liệu và dịch vụ có thể khôi phục theo mục tiêu | Thử khôi phục và đo RTO/RPO thực tế |
| Quyền riêng tư | Chỉ thu thập trường dữ liệu cần cho mục đích đã duyệt | Review schema, luồng dữ liệu và hành vi sản phẩm |
| Quản lý phụ thuộc | Thành phần có nguồn gốc và trạng thái lỗ hổng được theo dõi | Kiểm tra SBOM, kết quả SCA và quy trình cập nhật |

Mỗi yêu cầu nên có mã, mức độ ưu tiên, chủ sở hữu, nguồn gốc, tiêu chí đạt, cách kiểm thử và liên kết đến rủi ro. Khi yêu cầu thay đổi, cần đánh giá tác động đến kiến trúc, kiểm thử, hợp đồng và bằng chứng đã tạo.

## Threat modeling và quản lý kịch bản rủi ro

Threat modeling nên được thực hiện khi kiến trúc được hình thành và cập nhật khi thay đổi đáng kể. Một quy trình đơn giản có thể gồm:

1. xác định mục tiêu, phạm vi và giả định;
2. lập sơ đồ thành phần, luồng dữ liệu và ranh giới tin cậy;
3. xác định tài sản, vai trò và quyền;
4. nhận diện mối đe dọa và cách lạm dụng;
5. phân tích điểm yếu, điều kiện khai thác và hậu quả;
6. đánh giá kiểm soát hiện có;
7. xác định rủi ro vốn có và rủi ro còn lại;
8. đề xuất biện pháp, người phụ trách và thời hạn;
9. xác minh biện pháp và cập nhật mô hình khi có thay đổi.

Ví dụ với API quản lý đơn hàng, kịch bản có thể là người dùng sửa mã tenant trong yêu cầu để truy cập đơn hàng của khách hàng khác. Tài sản là dữ liệu đơn hàng; điểm yếu là kiểm tra quyền ở cấp đối tượng không đầy đủ; hậu quả là lộ dữ liệu và vi phạm cam kết. Kiểm soát có thể gồm kiểm tra quyền ở phía máy chủ, kiểm thử truy cập chéo tenant, log truy cập bất thường và giám sát. Việc chỉ xác thực người dùng không đủ nếu hệ thống không xác minh quyền trên từng đối tượng.

Threat model không phải danh sách tất cả mối đe dọa có thể tưởng tượng. Nên ưu tiên kịch bản có tính thực tế, tài sản quan trọng, đường khai thác rõ và hậu quả đáng kể. Các giả định chưa xác minh cần được ghi lại.

## Quyền riêng tư và dữ liệu trong sản phẩm

Sản phẩm có xử lý dữ liệu cá nhân hoặc dữ liệu nhạy cảm cần tích hợp privacy risk assessment với đánh giá an toàn thông tin. Một hệ thống có thể không bị xâm nhập nhưng vẫn tạo rủi ro nếu thu thập quá mức, dùng dữ liệu sai mục đích, chia sẻ không phù hợp hoặc lưu giữ quá lâu.

Các câu hỏi cần đặt ra:

- mục đích xử lý đã rõ và được phê duyệt chưa?
- loại dữ liệu nào thật sự cần thiết?
- vai trò của tổ chức và nhà cung cấp trong từng hoạt động là gì?
- dữ liệu được lưu, truyền và truy cập ở đâu?
- cá nhân được thông tin và thực hiện quyền bằng cách nào?
- thời hạn lưu giữ và cơ chế xóa đã được thiết kế chưa?
- dữ liệu có được dùng trong log, telemetry, analytics hoặc môi trường thử nghiệm không?
- có cần sàng lọc hoặc DPIA theo quy định áp dụng không?

Privacy by design nên được đưa vào yêu cầu và kiến trúc. Có thể giảm dữ liệu, dùng dữ liệu tổng hợp/ẩn danh khi phù hợp, tách dữ liệu theo tenant, giới hạn log, kiểm soát xuất dữ liệu và thiết kế mặc định ít xâm phạm.

## Rủi ro từ nhà cung cấp và thành phần phụ thuộc

Sản phẩm hiện đại thường phụ thuộc thư viện mã nguồn mở, API bên ngoài, nền tảng cloud, dịch vụ định danh, cổng thanh toán, công cụ analytics và đội phát triển thuê ngoài. Mỗi phụ thuộc có thể tạo thêm bề mặt tấn công hoặc ảnh hưởng đến tính sẵn sàng.

Quản lý phụ thuộc cần xem xét:

- danh sách thành phần và phiên bản, có thể dùng Software Bill of Materials (SBOM);
- nguồn gốc, giấy phép và người duy trì thành phần;
- thông báo lỗ hổng và thời gian hỗ trợ;
- quyền truy cập của nhà cung cấp vào môi trường;
- luồng dữ liệu và vị trí xử lý;
- mức độ tập trung vào một nhà cung cấp;
- khả năng thay thế, xuất dữ liệu và chuyển dịch vụ;
- điều khoản sự cố, audit, khắc phục và xóa dữ liệu.

Không nên xem một thành phần phổ biến hoặc có nhiều người dùng là mặc nhiên an toàn. Cần theo dõi phiên bản, cấu hình, mức sử dụng thực tế và khả năng bị khai thác trong sản phẩm cụ thể. Khi nhà cung cấp thông báo sự cố hoặc lỗ hổng, chủ sở hữu sản phẩm cần đánh giá mức ảnh hưởng và cập nhật risk register.

## Đánh giá và ưu tiên rủi ro

Mỗi kịch bản cần được mô tả đủ để đánh giá khả năng, tác động và kiểm soát. Một cấu trúc hữu ích là:

**Nguồn/điều kiện → sự kiện → tài sản bị ảnh hưởng → hậu quả.**

Ví dụ: “Do API không kiểm tra quyền ở cấp đối tượng, người dùng đã xác thực có thể truy cập đơn hàng của tenant khác, dẫn đến lộ dữ liệu khách hàng và vi phạm nghĩa vụ hợp đồng.”

Khi đánh giá, cần xem xét:

- khả năng tiếp cận và mức phơi bày;
- mức độ dễ khai thác và kỹ năng cần thiết;
- mức đặc quyền và khả năng di chuyển ngang;
- độ nhạy cảm và quy mô dữ liệu;
- mức độ trọng yếu của dịch vụ;
- khả năng phát hiện và thời gian phản ứng;
- tác động pháp lý, tài chính, vận hành, quyền riêng tư và danh tiếng;
- hiệu lực thực tế của kiểm soát.

Không nên dựa vào một điểm số duy nhất mà không giải thích giả định. Nếu dùng thang định tính, cần định nghĩa tiêu chí cho từng mức và áp dụng nhất quán. Nếu có nhiều chiều tác động, nên giữ lại thông tin theo chiều thay vì che mất hậu quả quan trọng trong một điểm tổng hợp.

## Release gate và quản lý phát hiện

Release gate là quyết định có điều kiện dựa trên bằng chứng. Có thể phân loại phát hiện theo mức nghiêm trọng, phạm vi, khả năng khai thác, độ nhạy cảm dữ liệu và mức ảnh hưởng.

| Trạng thái phát hiện | Hướng xử lý trước phát hành |
|---|---|
| Nghiêm trọng/rất cao | Thông thường phải khắc phục và kiểm tra lại trước khi phát hành; nếu có lý do đặc biệt, cần chuyển cấp theo cơ chế ngoại lệ được phê duyệt |
| Cao | Ưu tiên khắc phục trước release; nếu còn tồn tại cần đánh giá tác động, biện pháp bù trừ và phê duyệt đúng thẩm quyền |
| Trung bình | Lập kế hoạch xử lý có thời hạn; xác định điều kiện phát hành và giám sát bổ sung nếu phù hợp |
| Thấp | Ghi nhận backlog, chủ sở hữu và thời hạn xử lý theo chính sách |
| Chưa xác minh | Không tự coi là đã xử lý; cần làm rõ phạm vi, khả năng khai thác và bằng chứng |

Đây là hướng dẫn tham khảo, không thay thế ngưỡng phát hành được tổ chức phê duyệt. Một phát hiện có mức điểm trung bình vẫn có thể chặn release nếu liên quan đến nghĩa vụ bắt buộc hoặc dữ liệu đặc biệt nhạy cảm. Ngược lại, mức nghiêm trọng cần được đánh giá trong bối cảnh sản phẩm, nhưng mọi ngoại lệ phải có căn cứ và thẩm quyền.

## Ngoại lệ và chấp nhận rủi ro

Không phải mọi phát hiện đều có thể khắc phục ngay. Ngoại lệ cần có hồ sơ bao gồm:

- mô tả kịch bản và phát hiện;
- tài sản, dữ liệu, chức năng và người dùng bị ảnh hưởng;
- mức rủi ro hiện tại và căn cứ đánh giá;
- lý do chưa thể khắc phục;
- biện pháp bù trừ và cách giám sát;
- thời hạn ngoại lệ và mốc khắc phục;
- chủ sở hữu rủi ro và người phê duyệt;
- điều kiện phải đánh giá lại hoặc dừng phát hành.

Chấp nhận rủi ro là quyết định quản trị, không phải kết luận kỹ thuật rằng điểm yếu không còn nguy hiểm. Chủ sở hữu sản phẩm có thể đề xuất phương án, nhưng người phê duyệt phải đúng thẩm quyền theo mức rủi ro và khẩu vị. Nghĩa vụ pháp lý, hợp đồng hoặc yêu cầu bắt buộc không thể được bỏ qua chỉ bằng một quyết định chấp nhận nội bộ.

## Governance và vai trò trong dự án

| Vai trò | Trách nhiệm chính |
|---|---|
| Sponsor/ban điều hành | Bảo đảm mục tiêu, nguồn lực và quyết định rủi ro vượt thẩm quyền dự án |
| Product owner | Sở hữu mục tiêu, ưu tiên, phạm vi và trade-off của sản phẩm; bảo đảm yêu cầu bảo mật được đưa vào backlog |
| Project manager/delivery lead | Tích hợp hoạt động bảo mật vào kế hoạch, mốc, phụ thuộc và báo cáo |
| Security architect/AppSec | Tư vấn kiến trúc, threat modeling, yêu cầu và review kỹ thuật |
| Developer/engineering lead | Triển khai kiểm soát, xử lý phát hiện và duy trì chất lượng mã |
| QA/test lead | Đưa kiểm thử bảo mật vào kế hoạch, quản lý kết quả và xác minh khắc phục |
| Chủ sở hữu dữ liệu/quyền riêng tư | Xác định mục đích, phạm vi dữ liệu, quyền cá nhân và đánh giá tác động |
| Vận hành/SRE | Chuẩn bị giám sát, ứng phó, sao lưu, khôi phục và quản lý thay đổi |
| Quản lý nhà cung cấp/mua sắm | Thẩm định phụ thuộc, hợp đồng, bằng chứng và thay đổi nhà cung cấp |
| Risk owner/người phê duyệt | Đánh giá và chấp nhận rủi ro còn lại theo thẩm quyền |
| Assurance/kiểm toán nội bộ | Đánh giá độc lập governance và bằng chứng; không sở hữu thay kiểm soát dự án |

Vai trò có thể kết hợp tùy quy mô, nhưng cần tránh xung đột lợi ích khi một người vừa vận hành kiểm soát vừa tự đưa ra kết luận độc lập về hiệu lực của chính kiểm soát đó. RACI hoặc ma trận trách nhiệm có thể được dùng để xác định ai Responsible, Accountable, Consulted và Informed cho từng hoạt động.

## Quản lý trong mô hình Agile và DevOps

Trong Agile, yêu cầu bảo mật cần được chia nhỏ thành backlog item, acceptance criteria và technical task. Không nên đợi đến cuối dự án mới thực hiện review lớn.

Thực hành có thể gồm:

- security story cho chức năng có dữ liệu hoặc quyền nhạy cảm;
- threat modeling khi thêm luồng dữ liệu, API hoặc ranh giới tin cậy;
- tiêu chí bảo mật trong Definition of Ready/Definition of Done;
- SAST, SCA, secret scanning và kiểm tra cấu hình trong CI/CD;
- review thủ công cho thay đổi có rủi ro cao;
- theo dõi phát hiện như backlog có mức ưu tiên và chủ sở hữu;
- kiểm tra release gate trước khi triển khai;
- giám sát sau release và phản hồi vào backlog.

Tự động hóa giúp kiểm tra thường xuyên nhưng không thay thế quyết định rủi ro. Pipeline cần có quy tắc rõ cho loại phát hiện nào chặn build, loại nào tạo cảnh báo, ai có quyền override và bằng chứng nào phải lưu. Override cần được ghi nhận, có thời hạn và không trở thành cách bỏ qua kiểm soát thường xuyên.

## Chỉ số theo dõi product security risk

Chỉ số cần phản ánh cả mức bao phủ hoạt động và kết quả kiểm soát. Không nên chỉ tối ưu số lượng lỗ hổng đã đóng vì có thể khuyến khích đóng ticket mà không xử lý nguyên nhân.

| Chỉ số | Ý nghĩa | Lưu ý |
|---|---|---|
| Tỷ lệ dự án được security triage | Mức độ bao phủ sàng lọc rủi ro | Mẫu số phải lấy từ danh mục dự án/sản phẩm đầy đủ |
| Tỷ lệ yêu cầu bảo mật có acceptance criteria | Mức độ đưa bảo mật vào backlog | Kiểm tra chất lượng tiêu chí, không chỉ đếm trường đã điền |
| Số phát hiện nghiêm trọng còn mở trước release | Rủi ro chưa được xử lý tại cổng phát hành | Phân biệt phát hiện mới, ngoại lệ hợp lệ và phát hiện quá hạn |
| Thời gian xử lý lỗ hổng theo mức độ | Tốc độ khắc phục | Định nghĩa thời điểm bắt đầu, kết thúc và ngoại lệ |
| Tỷ lệ phụ thuộc có SBOM hoặc inventory | Khả năng nhìn thấy chuỗi cung ứng phần mềm | SBOM cần cập nhật và gắn với artifact thực tế |
| Tỷ lệ threat model được cập nhật khi thay đổi lớn | Mức độ phản ánh kiến trúc hiện tại | Xác định rõ thay đổi nào kích hoạt review |
| Tỷ lệ kiểm soát release được xác minh | Mức độ sẵn sàng trước phát hành | Dựa trên bằng chứng và tiêu chí, không chỉ tự xác nhận |
| Sự cố sau phát hành và thời gian phát hiện | Hiệu lực kiểm soát và giám sát trong vận hành | Phân tích nguyên nhân, mức độ và xu hướng |
| Tỷ lệ ngoại lệ quá hạn | Mức độ tích lũy rủi ro còn lại | Theo dõi người phê duyệt và hành động khắc phục |

Chỉ số cần có định nghĩa, nguồn dữ liệu, chủ sở hữu, tần suất, ngưỡng và hành động khi vượt ngưỡng. Một tỷ lệ thấp có thể phản ánh phạm vi nhỏ hoặc thiếu ghi nhận; cần kiểm tra chất lượng dữ liệu trước khi diễn giải.

## Ví dụ: phát triển nền tảng SaaS quản lý đơn hàng

Một doanh nghiệp phát triển nền tảng SaaS cho nhiều khách hàng. Sản phẩm có cổng web, API công khai, dịch vụ định danh, cơ sở dữ liệu dùng chung theo mô hình multi-tenant và tích hợp cổng thanh toán. Dữ liệu gồm thông tin tài khoản, đơn hàng, địa chỉ giao nhận và lịch sử thanh toán được tham chiếu.

Trong giai đoạn khởi tạo, nhóm phân loại sản phẩm ở mức cao vì xử lý dữ liệu khách hàng, có API công khai và tích hợp thanh toán. Chủ sở hữu sản phẩm lập danh sách tài sản, luồng dữ liệu và nhà cung cấp. Nhóm quyền riêng tư xác định mục đích, dữ liệu cần thiết, thời hạn lưu giữ và nghĩa vụ áp dụng.

Trong thiết kế, threat modeling nhận diện kịch bản người dùng của tenant A thay đổi mã đối tượng để truy cập đơn hàng tenant B. Nhóm xác định kiểm tra quyền ở cấp đối tượng phải được thực hiện phía máy chủ trên mọi endpoint, bổ sung kiểm thử chéo tenant và log truy cập bất thường. Một kịch bản khác liên quan đến token dịch vụ bị lộ trong pipeline; biện pháp gồm secret scanning, kho bí mật tập trung, quyền pipeline tối thiểu và khả năng thu hồi token.

Trong phát triển, CI/CD chạy SAST, SCA và secret scanning; thành phần phụ thuộc được ghi trong SBOM. Phát hiện nghiêm trọng được xử lý trước khi release. Kiểm thử bảo mật xác minh quyền truy cập chéo tenant, giới hạn tốc độ API, quản lý phiên và khả năng khôi phục. Nhóm vận hành chuẩn bị log, cảnh báo, sao lưu và playbook ứng phó.

Trước phát hành, nhóm rà soát các phát hiện còn mở. Một thư viện có mức rủi ro cao chưa thể thay thế ngay được đề xuất ngoại lệ, nhưng sau đánh giá, nhóm quyết định không đưa chức năng phụ thuộc thư viện đó vào đợt phát hành; tính năng được phát hành sau khi nâng phiên bản và kiểm thử lại. Các rủi ro còn lại khác được ghi nhận, phê duyệt theo thẩm quyền và theo dõi.

Sau phát hành, nhóm theo dõi cảnh báo, lỗ hổng trong phụ thuộc, sự cố, thay đổi nhà cung cấp và các yêu cầu mới. Khi bổ sung tính năng xuất dữ liệu, threat model và đánh giá quyền riêng tư được cập nhật trước khi triển khai. Ví dụ cho thấy product security risk gắn với quyết định sản phẩm và kỹ thuật trong suốt vòng đời.

## Những sai lầm thường gặp

- **Chỉ review bảo mật trước release:** phát hiện muộn khiến việc sửa kiến trúc và luồng dữ liệu tốn kém.
- **Đánh giá mọi dự án như nhau:** không phân bổ nguồn lực theo mức rủi ro và độ trọng yếu.
- **Coi quét công cụ là đánh giá rủi ro đầy đủ:** bỏ qua kiến trúc, quyền, dữ liệu, nhà cung cấp và tác động nghiệp vụ.
- **Không có chủ sở hữu rủi ro:** phát hiện tồn tại nhưng không ai chịu trách nhiệm xử lý hoặc trình quyết định.
- **Yêu cầu bảo mật quá chung:** không có tiêu chí nghiệm thu và bằng chứng xác minh.
- **Không cập nhật threat model:** kiến trúc thay đổi nhưng phân tích rủi ro vẫn dùng giả định cũ.
- **Bỏ qua phụ thuộc:** không biết thành phần nào có lỗ hổng hoặc nhà cung cấp nào có quyền truy cập.
- **Đưa dữ liệu thật vào môi trường thử nghiệm không kiểm soát:** tạo thêm rủi ro rò rỉ và truy cập không phù hợp.
- **Đánh giá thấp rủi ro quyền riêng tư:** tập trung vào xâm nhập nhưng bỏ qua mục đích, tối thiểu hóa và lưu giữ.
- **Chấp nhận ngoại lệ vô thời hạn:** rủi ro tồn tại mà không có điều kiện, giám sát hoặc ngày xem xét lại.
- **Coi phát hành thành công là sản phẩm an toàn:** không duy trì giám sát, vá lỗi và ứng phó sau release.
- **Không có kế hoạch kết thúc vòng đời:** tài khoản, endpoint, dữ liệu và thành phần cũ tiếp tục phơi bày.

## Tự kiểm tra product security risk

Trước khi phát hành hoặc thay đổi lớn một sản phẩm, hãy xác nhận mục tiêu, phạm vi và chủ sở hữu rõ; sản phẩm đã được phân loại rủi ro; tài sản, dữ liệu, luồng và phụ thuộc đã được lập bản đồ; yêu cầu bảo mật có tiêu chí nghiệm thu; threat modeling đã xem xét ranh giới tin cậy và cách lạm dụng; privacy risk được sàng lọc và DPIA được thực hiện khi cần; nhà cung cấp và thành phần phụ thuộc có inventory và biện pháp quản lý; kiểm thử phù hợp với mức rủi ro đã hoàn tất; phát hiện được xác minh và có quyết định xử lý; release gate có bằng chứng; ngoại lệ có người phê duyệt, thời hạn và biện pháp bù trừ; giám sát, ứng phó và khôi phục sẵn sàng; và kế hoạch bảo trì/kết thúc vòng đời đã xác định. Nếu không thể truy xuất từ một rủi ro đến yêu cầu, kiểm soát, bằng chứng và người chịu trách nhiệm, governance của sản phẩm chưa đủ cơ sở để hỗ trợ quyết định phát hành.
