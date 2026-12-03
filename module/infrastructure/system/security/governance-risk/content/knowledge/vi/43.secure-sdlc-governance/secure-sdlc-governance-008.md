# Risk sau phát hành

Risk sau phát hành là rủi ro an toàn thông tin còn tồn tại, mới phát sinh hoặc thay đổi sau khi sản phẩm, ứng dụng, hệ thống hay dịch vụ đã được đưa vào môi trường vận hành. Rủi ro có thể đến từ lỗ hổng mới được công bố, thay đổi cấu hình, hành vi sử dụng thực tế, dữ liệu mới, tích hợp mới, phụ thuộc bên thứ ba, thay đổi môi trường hoặc sự cố đã xảy ra.

Trong module **SECURITY_GOVERNANCE_RISK**, quản trị rủi ro sau phát hành là phần nối tiếp của Secure SDLC governance. Việc hoàn tất kiểm thử và phê duyệt trước go-live không có nghĩa sản phẩm sẽ an toàn trong toàn bộ vòng đời. Sau khi phát hành, tổ chức cần tiếp tục quan sát, đánh giá, xử lý và chấp nhận rủi ro theo thẩm quyền; đồng thời đưa bài học vận hành trở lại yêu cầu, thiết kế, kiểm thử và quyết định phát hành ở các phiên bản tiếp theo.

Mục tiêu là duy trì mức rủi ro trong giới hạn đã phê duyệt, phát hiện sớm thay đổi làm mất hiệu lực kiểm soát, xử lý vấn đề theo mức độ ưu tiên và lưu bằng chứng để giải trình. Quản trị sau phát hành cần có chủ sở hữu, tín hiệu kích hoạt, thời hạn phản ứng, phương án giảm thiểu, cơ chế ngoại lệ và tiêu chí đóng rõ ràng.

## 1. Vì sao rủi ro sau phát hành cần được quản trị?

Trước khi phát hành, nhóm phát triển và an toàn thông tin đánh giá sản phẩm trong phạm vi môi trường, dữ liệu, kiến trúc và giả định đã biết. Sau go-live, những điều kiện đó có thể thay đổi. Người dùng sử dụng chức năng theo cách khác dự kiến; hệ thống tích hợp thêm API; nhà cung cấp cập nhật dịch vụ; một thư viện xuất hiện lỗ hổng mới; hoặc kẻ tấn công tìm ra cách khai thác mà kiểm thử trước phát hành chưa phát hiện.

Nếu không có quản trị sau phát hành, tổ chức có thể:

- Không nhận biết lỗ hổng mới ảnh hưởng đến thành phần đang sử dụng.
- Để cấu hình sản xuất lệch khỏi baseline đã được phê duyệt.
- Không phát hiện tài khoản, quyền hoặc API mới mở rộng bề mặt tấn công.
- Chậm xử lý lỗ hổng đang bị khai thác ngoài thực tế.
- Không đánh giá lại rủi ro khi dữ liệu hoặc mức độ trọng yếu thay đổi.
- Duy trì ngoại lệ quá hạn hoặc kiểm soát bù đắp không còn hiệu lực.
- Không chuyển bài học từ sự cố vào backlog và quy trình phát triển.
- Không có bằng chứng cho thấy rủi ro đã được theo dõi và xử lý.

Quản trị sau phát hành giúp sản phẩm tiếp tục đáp ứng yêu cầu an toàn trong điều kiện vận hành thực tế, thay vì chỉ đáp ứng tại thời điểm kiểm thử.

## 2. Phân biệt rủi ro sau phát hành với rủi ro trước phát hành

Rủi ro có thể tồn tại xuyên suốt vòng đời, nhưng nguồn thông tin và cách xử lý thay đổi theo giai đoạn.

| Giai đoạn | Câu hỏi quản trị | Ví dụ |
|---|---|---|
| Yêu cầu và thiết kế | Rủi ro nào cần được xử lý ngay từ đầu? | Quyền truy cập API chưa được phân tách |
| Phát triển | Mã nguồn và thành phần có được xây dựng an toàn không? | Lỗi kiểm tra đầu vào |
| Kiểm thử trước phát hành | Các yêu cầu và kiểm soát có đạt tiêu chí không? | Kiểm thử phát hiện truy cập trái phép |
| Go-live | Rủi ro còn lại có được đánh giá và phê duyệt không? | Một lỗ hổng mức thấp được chấp nhận có thời hạn |
| Sau phát hành | Điều kiện thực tế có làm thay đổi rủi ro không? | Lỗ hổng mới trong thư viện đang chạy |
| Thay đổi lớn hoặc ngừng dịch vụ | Rủi ro có được đánh giá lại khi nâng cấp, di chuyển hoặc kết thúc không? | Chuyển cloud hoặc hết hỗ trợ phiên bản |

Rủi ro sau phát hành không chỉ là lỗi mới phát hiện. Một rủi ro đã biết trước go-live vẫn thuộc phạm vi quản trị sau phát hành nếu chưa được xử lý hoặc chấp nhận trong thời hạn. Ngược lại, một phát hiện vận hành có thể cho thấy đánh giá trước phát hành đã thiếu giả định hoặc phạm vi.

## 3. Phạm vi quản trị

Phạm vi cần bao gồm sản phẩm và các thành phần hỗ trợ để cung cấp dịch vụ.

Có thể gồm:

- Ứng dụng web, mobile, API và dịch vụ backend.
- Hạ tầng cloud, máy chủ, container và nền tảng điều phối.
- Cơ sở dữ liệu, kho dữ liệu, hàng đợi và hệ thống lưu trữ.
- Danh tính, quyền truy cập, tài khoản dịch vụ và bí mật.
- Thư viện, package, image, runtime và thành phần bên thứ ba.
- Pipeline triển khai, repository, CI/CD và công cụ quản trị.
- Log, telemetry, hệ thống giám sát và cảnh báo.
- Tích hợp với đối tác, nhà cung cấp và hệ thống nội bộ.
- Dữ liệu thực tế, luồng dữ liệu và môi trường xử lý.
- Quy trình nghiệp vụ và nhóm người dùng chịu ảnh hưởng.
- Kiểm soát bù đắp, ngoại lệ và hành động xử lý đang mở.

Cần xác định rõ môi trường thuộc phạm vi: production, staging, disaster recovery, vùng dự phòng, môi trường hỗ trợ và các tài khoản quản trị. Không nên giả định rủi ro chỉ nằm trong ứng dụng; một thành phần nền tảng hoặc pipeline triển khai bị xâm phạm có thể ảnh hưởng nhiều sản phẩm.

## 4. Nguyên tắc quản trị sau phát hành

Một chương trình hiệu quả nên dựa trên các nguyên tắc sau:

1. **Liên tục:** theo dõi rủi ro trong toàn bộ thời gian sản phẩm còn hoạt động.
2. **Theo rủi ro:** ưu tiên dựa trên khả năng khai thác, tác động và bối cảnh tài sản.
3. **Có chủ sở hữu:** mỗi rủi ro và hành động phải có người chịu trách nhiệm.
4. **Có tín hiệu kích hoạt:** quy định sự kiện nào yêu cầu đánh giá lại hoặc leo thang.
5. **Có bằng chứng:** quyết định phải truy xuất được đến dữ liệu và kiểm tra.
6. **Có thời hạn:** hành động và ngoại lệ phải có mốc hoàn thành hoặc rà soát.
7. **Có khả năng phản ứng:** chuẩn bị phương án giảm thiểu, cô lập, rollback hoặc dừng chức năng.
8. **Có phản hồi:** đưa kết quả vận hành trở lại quy trình SDLC.
9. **Có kiểm soát thay đổi:** mọi thay đổi ảnh hưởng rủi ro phải được đánh giá trước hoặc ngay khi triển khai theo quy trình khẩn cấp.
10. **Có xem xét độc lập:** rủi ro trọng yếu và ngoại lệ cần được rà soát bởi vai trò phù hợp.

Không phải mọi cảnh báo đều là rủi ro trọng yếu. Quy trình cần lọc tín hiệu, xác minh phạm vi và đánh giá tác động để tránh bỏ sót vấn đề nghiêm trọng hoặc làm quá tải đội vận hành.

## 5. Nguồn tín hiệu sau phát hành

Rủi ro có thể được nhận diện từ nhiều nguồn. Cần xác định nguồn nào đáng tin, ai tiếp nhận và cách chuyển thông tin thành hồ sơ rủi ro.

| Nguồn | Tín hiệu điển hình | Hành động ban đầu |
|---|---|---|
| Vulnerability management | CVE mới, bản vá, phát hiện quét | Xác định thành phần và phiên bản bị ảnh hưởng |
| Threat intelligence | Chiến dịch tấn công, exploit đang được sử dụng | Đối chiếu với bề mặt phơi lộ |
| SOC/SIEM/EDR | Cảnh báo, hành vi bất thường, sự kiện xác thực | Điều tra và xác định khả năng liên quan |
| Application monitoring | Lỗi bất thường, lưu lượng tăng, hành vi lệch chuẩn | Kiểm tra chức năng và khả năng lạm dụng |
| Cloud/security posture | Cấu hình công khai, quyền quá rộng, drift | Xác minh tài nguyên và phạm vi ảnh hưởng |
| Penetration test/red team | Lỗ hổng hoặc đường tấn công mới | Tạo finding và kế hoạch xử lý |
| Bug bounty/user report | Báo cáo lỗ hổng từ bên ngoài | Tiếp nhận, phân loại và xác minh |
| Incident/problem management | Sự cố, near miss, nguyên nhân gốc | Đánh giá rủi ro tái diễn |
| Change/release management | Thay đổi kiến trúc, tính năng hoặc cấu hình | Đánh giá tác động đến threat model |
| Vendor/subprocessor | Sự cố hoặc thay đổi từ nhà cung cấp | Đánh giá phụ thuộc và nghĩa vụ thông báo |
| Audit/compliance | Phát hiện kiểm toán, thay đổi nghĩa vụ | Đánh giá khoảng trống và thời hạn |
| Customer/business feedback | Lạm dụng chức năng, dữ liệu hoặc quy trình | Kiểm tra giả định nghiệp vụ |

Một nguồn có thể tạo nhiều cảnh báo trùng lặp. Cần liên kết bằng mã finding, asset ID, service ID hoặc vulnerability ID để tránh xử lý trùng và giữ được lịch sử.

## 6. Vòng đời xử lý rủi ro sau phát hành

Quy trình nên đưa một tín hiệu từ lúc tiếp nhận đến khi đóng hoặc chấp nhận có kiểm soát.

Các bước điển hình:

1. Tiếp nhận tín hiệu và ghi nhận nguồn.
2. Xác minh tính đúng và loại bỏ trùng lặp.
3. Xác định sản phẩm, phiên bản, tài sản và môi trường bị ảnh hưởng.
4. Đánh giá khả năng khai thác và tác động nghiệp vụ.
5. Xác định rủi ro vốn có và kiểm soát hiện hữu.
6. Chọn biện pháp xử lý và mức ưu tiên.
7. Giao chủ sở hữu, thời hạn và nguồn lực.
8. Triển khai biện pháp, kiểm thử và xác minh.
9. Đánh giá residual risk và phê duyệt nếu cần.
10. Theo dõi, đóng hồ sơ và cập nhật tài liệu SDLC.

Nếu phát hiện có dấu hiệu khai thác đang diễn ra, cần kích hoạt quy trình incident response ngay. Không chờ hoàn tất quy trình chấm điểm rủi ro thông thường mới thực hiện hành động bảo vệ khẩn cấp.

~~~mermaid
flowchart TD
    A[Tín hiệu sau phát hành] --> B[Tiếp nhận và xác minh]
    B --> C[Xác định tài sản, phiên bản và phạm vi]
    C --> D[Đánh giá khả năng khai thác và tác động]
    D --> E[Đánh giá rủi ro và kiểm soát hiện hữu]
    E --> F[Chọn phương án xử lý]
    F --> G[Phân công owner và thời hạn]
    G --> H[Triển khai biện pháp]
    H --> I[Kiểm thử và xác minh]
    I --> J[Đánh giá residual risk]
    J --> K{Đạt tiêu chí đóng?}
    K -->|Có| L[Đóng hồ sơ và cập nhật SDLC]
    K -->|Chưa| F
~~~

## 7. Phân loại rủi ro sau phát hành

Phân loại giúp nhóm xử lý hiểu loại vấn đề và chọn quy trình phù hợp.

Các nhóm thường gặp:

- **Vulnerability risk:** lỗ hổng trong mã, thư viện, hệ điều hành hoặc cấu hình.
- **Exposure risk:** tài nguyên, dữ liệu hoặc giao diện bị phơi lộ ngoài dự kiến.
- **Identity and access risk:** quyền dư thừa, tài khoản không dùng, bí mật bị lộ.
- **Configuration drift:** cấu hình thực tế lệch khỏi baseline.
- **Change-induced risk:** rủi ro mới do thay đổi tính năng, kiến trúc hoặc tích hợp.
- **Supply-chain risk:** thành phần, nhà cung cấp hoặc pipeline bị ảnh hưởng.
- **Data and privacy risk:** sử dụng, truy cập, lưu giữ hoặc chia sẻ dữ liệu sai mục đích.
- **Operational control risk:** giám sát, sao lưu, vá lỗi hoặc quy trình vận hành không hiệu lực.
- **Availability and resilience risk:** gián đoạn, quá tải, mất khả năng phục hồi.
- **Compliance risk:** thay đổi nghĩa vụ hoặc phát hiện không đáp ứng yêu cầu.
- **Abuse and fraud risk:** chức năng hợp lệ bị sử dụng để gian lận hoặc lạm dụng.

Một phát hiện có thể thuộc nhiều nhóm. Cần chọn nhóm chính để báo cáo và thêm nhãn phụ để lọc, nhưng không nên để taxonomy thay thế mô tả kịch bản rủi ro.

## 8. Xác định phạm vi ảnh hưởng

Trước khi chấm điểm, cần biết thành phần nào thực sự bị ảnh hưởng. Tên sản phẩm hoặc một CVE đơn lẻ chưa đủ xác định phạm vi.

Cần xác minh:

- Phiên bản, build, package hoặc image đang chạy.
- Thành phần được triển khai ở môi trường nào.
- Tài sản và dịch vụ phụ thuộc.
- Chức năng nào sử dụng thành phần.
- Có bật tính năng hoặc cấu hình dễ bị ảnh hưởng không.
- Tài nguyên có thể truy cập từ Internet hay mạng nội bộ.
- Dữ liệu nào được xử lý.
- Tài khoản và quyền nào có thể bị tác động.
- Có bản vá, workaround hoặc cấu hình giảm thiểu không.
- Nhà cung cấp hoặc subprocessor có liên quan không.

Đối với lỗ hổng thư viện, cần kiểm tra dependency tree và bản build thực tế, không chỉ xem package được khai báo trực tiếp. Đối với cấu hình cloud, cần xác minh tài nguyên đang tồn tại và trạng thái thực tế, không chỉ dựa vào template.

Nếu chưa thể xác định đầy đủ phạm vi, phải ghi rõ phần chưa biết và áp dụng biện pháp thận trọng phù hợp với mức độ nghiêm trọng.

## 9. Đánh giá mức độ rủi ro

Không nên dùng một điểm kỹ thuật duy nhất để quyết định ưu tiên. Đánh giá cần kết hợp mức nghiêm trọng kỹ thuật với bối cảnh vận hành và nghiệp vụ.

Các yếu tố cần xem xét:

- Mức độ nghiêm trọng của điểm yếu.
- Khả năng khai thác từ xa hoặc yêu cầu quyền ban đầu.
- Có exploit công khai hoặc dấu hiệu khai thác thực tế không.
- Tài sản có phơi lộ Internet hay không.
- Mức trọng yếu của dịch vụ.
- Độ nhạy cảm của dữ liệu.
- Phạm vi quyền có thể đạt được.
- Khả năng lan sang hệ thống khác.
- Kiểm soát bù đắp có hiệu lực hay không.
- Khả năng vá, rollback hoặc cô lập.
- Nghĩa vụ pháp lý, hợp đồng và khách hàng.

CVSS có thể hỗ trợ mô tả mức độ nghiêm trọng kỹ thuật của lỗ hổng, nhưng không tự quyết định thứ tự xử lý trong tổ chức. Một lỗ hổng có điểm kỹ thuật cao nhưng thành phần không được sử dụng hoặc không thể tiếp cận có thể có mức phơi lộ khác với lỗ hổng thấp hơn đang bị khai thác trên hệ thống trọng yếu.

Cần lưu lại dữ liệu đầu vào, giả định, người đánh giá và lý do điều chỉnh ưu tiên.

## 10. Đánh giá khả năng khai thác và threat intelligence

Khả năng khai thác thay đổi theo thời gian. Một lỗ hổng chưa có exploit tại thời điểm phát hành có thể trở nên nguy hiểm sau khi mã khai thác được công bố hoặc chiến dịch tấn công bắt đầu.

Nguồn thông tin có thể gồm:

- Thông báo từ nhà cung cấp sản phẩm hoặc thành phần.
- Cơ sở dữ liệu lỗ hổng và advisory.
- Threat intelligence nội bộ hoặc bên ngoài.
- Cảnh báo từ cơ quan có thẩm quyền.
- Telemetry của SOC và hệ thống phát hiện.
- Báo cáo từ nhà nghiên cứu hoặc chương trình tiếp nhận lỗ hổng.
- Thông tin từ ISAC hoặc cộng đồng ngành khi phù hợp.

Cần đánh giá tính cập nhật, độ tin cậy và khả năng áp dụng vào môi trường của tổ chức. Một cảnh báo toàn ngành không có nghĩa mọi hệ thống đều bị ảnh hưởng; cần đối chiếu phiên bản, cấu hình, phơi lộ và dấu hiệu thực tế.

Khi có bằng chứng khai thác trong môi trường của tổ chức, chuyển sang quy trình ứng phó sự cố theo tiêu chí đã quy định.

## 11. Quản lý lỗ hổng sau phát hành

Vulnerability management là một quy trình liên tục gồm nhận diện, phân loại, ưu tiên, xử lý và xác minh lỗ hổng.

Các hoạt động nên có:

- Kiểm kê tài sản và thành phần đang vận hành.
- Quét lỗ hổng theo phạm vi và tần suất phù hợp.
- Theo dõi advisory và thay đổi trạng thái lỗ hổng.
- Đối chiếu phiên bản và dependency thực tế.
- Đánh giá khả năng khai thác và tác động.
- Giao thời hạn xử lý theo mức rủi ro.
- Kiểm tra bản vá hoặc workaround.
- Xác minh sau khắc phục.
- Quản lý ngoại lệ và lỗ hổng không thể vá.
- Báo cáo tồn đọng và xu hướng.

Quét lỗ hổng không thay thế kiểm thử xâm nhập hoặc đánh giá thiết kế. Mỗi phương pháp có phạm vi và giới hạn riêng. Cần kết hợp dữ liệu từ nhiều nguồn để tránh bỏ sót tài sản hoặc lỗ hổng không được công cụ phát hiện.

## 12. Ưu tiên xử lý và SLA

SLA xử lý lỗ hổng nên dựa trên khẩu vị rủi ro và khả năng vận hành. Không có một thời hạn duy nhất phù hợp cho mọi tổ chức, sản phẩm và môi trường.

Có thể xác định các mức ưu tiên như sau:

| Mức ưu tiên | Dấu hiệu điển hình | Hướng xử lý |
|---|---|---|
| Khẩn cấp | Đang bị khai thác, ảnh hưởng tài sản trọng yếu hoặc có nguy cơ lan rộng | Kích hoạt incident/vulnerability emergency process, cô lập hoặc giảm phơi lộ ngay |
| Cao | Khả năng khai thác đáng kể, tài sản trọng yếu hoặc dữ liệu nhạy cảm | Ưu tiên vá/giảm thiểu trong thời hạn ngắn đã quy định |
| Trung bình | Có điều kiện khai thác hoặc tác động giới hạn | Đưa vào kế hoạch xử lý có thời hạn và theo dõi |
| Thấp | Khả năng khai thác và tác động thấp trong bối cảnh hiện tại | Xử lý theo chu kỳ, ghi nhận lý do và rà soát khi bối cảnh đổi |

Bảng chỉ là ví dụ phân tầng. Tổ chức cần định nghĩa tiêu chí, thời hạn, ngoại lệ và cấp leo thang. Nếu một lỗ hổng được nâng mức do exploit xuất hiện, đồng hồ SLA cần được đánh giá lại theo chính sách.

Không nên đóng SLA chỉ vì đã tạo ticket hoặc lên kế hoạch. Thời điểm hoàn tất cần dựa trên trạng thái khắc phục đã được xác minh.

## 13. Quản lý cấu hình drift

Configuration drift là tình trạng cấu hình thực tế khác với baseline, thiết kế hoặc trạng thái được phê duyệt. Drift có thể phát sinh do thao tác thủ công, triển khai khẩn cấp, tự động hóa lỗi, thay đổi nhà cung cấp hoặc cấu hình tạm thời không được hoàn nguyên.

Ví dụ:

- Storage bucket chuyển từ private sang public.
- Security group mở thêm cổng không cần thiết.
- MFA bị tắt cho một nhóm tài khoản.
- Logging bị giảm hoặc dừng gửi.
- Quyền IAM được mở rộng ngoài phạm vi.
- Cấu hình TLS hoặc mã hóa bị hạ cấp.
- Bản sao lưu bị thay đổi lịch hoặc quyền xóa.

Cần có baseline, công cụ phát hiện drift, quy trình xác minh, chủ sở hữu và cách khôi phục. Không phải mọi khác biệt đều là sai lệch nguy hiểm; cần đối chiếu với thay đổi đã phê duyệt và bối cảnh. Drift chưa được phê duyệt cần được đánh giá rủi ro và xử lý theo mức độ.

## 14. Đánh giá rủi ro khi có thay đổi sau phát hành

Thay đổi sau go-live có thể làm vô hiệu một phần đánh giá trước phát hành. Cần xác định thay đổi nào yêu cầu security review, threat model update hoặc kiểm thử lại.

Ví dụ thay đổi đáng chú ý:

- Thêm API, chức năng hoặc loại dữ liệu mới.
- Thay đổi cơ chế xác thực hoặc phân quyền.
- Tích hợp với đối tác hoặc dịch vụ bên ngoài.
- Thay đổi nhà cung cấp cloud hoặc vị trí dữ liệu.
- Nâng cấp framework, runtime hoặc thư viện lớn.
- Thay đổi kiến trúc mạng hoặc ranh giới tin cậy.
- Thêm luồng xử lý tự động hoặc AI.
- Thay đổi chính sách lưu giữ hoặc chia sẻ dữ liệu.
- Mở rộng người dùng hoặc khu vực triển khai.
- Thay đổi pipeline build và deploy.

Đánh giá tác động cần diễn ra trước thay đổi thông thường. Với thay đổi khẩn cấp, phải có kiểm soát phê duyệt, ghi nhận lý do, biện pháp giảm thiểu và rà soát sau triển khai trong thời hạn quy định.

## 15. Theo dõi hiệu lực kiểm soát trong vận hành

Kiểm soát được thiết kế trước phát hành cần được xác minh trong môi trường thực tế. Một cấu hình đúng tại thời điểm go-live có thể thay đổi sau đó.

Các kiểm soát nên theo dõi:

- Xác thực mạnh và quản lý danh tính.
- Quyền đặc quyền và rà soát truy cập.
- Mã hóa dữ liệu và quản lý khóa.
- Logging, monitoring và cảnh báo.
- Quản lý bản vá và lỗ hổng.
- Sao lưu, khôi phục và kiểm thử phục hồi.
- Phân đoạn mạng và bảo vệ endpoint.
- Quản lý bí mật và chứng thư.
- Kiểm soát thay đổi và pipeline triển khai.
- Quản lý nhà cung cấp và truy cập hỗ trợ.

Cần xác định cách kiểm tra tự động, kiểm tra thủ công và bằng chứng cần lưu. Nếu một kiểm soát ngừng hoạt động, cần đánh giá khoảng thời gian bị ảnh hưởng và residual risk, không chỉ sửa cấu hình rồi bỏ qua lịch sử.

## 16. Giám sát ứng dụng và telemetry

Telemetry giúp quan sát hành vi của sản phẩm trong môi trường thực tế. Nguồn có thể gồm log, metric, trace, audit event và cảnh báo an toàn thông tin.

Cần xác định:

- Sự kiện nào cần ghi nhận.
- Dữ liệu nào không được ghi vì yêu cầu quyền riêng tư hoặc bí mật.
- Nguồn log và độ bao phủ.
- Đồng bộ thời gian và tính toàn vẹn.
- Thời gian lưu giữ và quyền truy cập.
- Cách phát hiện mất nguồn log.
- Cách tương quan sự kiện giữa ứng dụng và hạ tầng.
- Người tiếp nhận và xử lý cảnh báo.
- Điều kiện tạo incident hoặc risk record.

Không nên thu thập càng nhiều dữ liệu càng tốt mà không xác định mục đích. Telemetry cần cân bằng giữa khả năng phát hiện, bảo vệ dữ liệu, chi phí và năng lực xử lý cảnh báo.

## 17. Quản lý incident và near miss

Incident là sự kiện đã hoặc có khả năng gây ảnh hưởng đến an toàn thông tin, dịch vụ hoặc dữ liệu theo định nghĩa nội bộ. Near miss là tình huống suýt gây hậu quả hoặc đã được ngăn chặn trước khi tác động đáng kể xảy ra.

Sau sự cố, cần đánh giá:

- Tài sản, dữ liệu và dịch vụ bị ảnh hưởng.
- Cơ chế xâm nhập hoặc nguyên nhân.
- Kiểm soát nào đã thất bại hoặc không được áp dụng.
- Thời gian phát hiện và phản ứng.
- Phạm vi lan truyền.
- Tác động và nghĩa vụ thông báo.
- Biện pháp khắc phục và phục hồi.
- Rủi ro tái diễn.
- Hành động cần đưa vào backlog phát triển hoặc vận hành.

Near miss cũng cần được ghi nhận khi cung cấp bài học quan trọng. Không nên chỉ ghi nhận sự cố đã gây thiệt hại vì điều đó làm mất cơ hội xử lý sớm các điểm yếu.

## 18. Phân biệt incident, vulnerability, finding và risk

Một tín hiệu có thể được ghi trong nhiều hệ thống, nhưng cần phân biệt các đối tượng để tránh nhầm trạng thái.

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Vulnerability | Điểm yếu có thể bị khai thác | Thư viện có lỗi kiểm tra quyền |
| Finding | Kết quả phát hiện từ kiểm tra hoặc đánh giá | Báo cáo kiểm thử phát hiện API thiếu authorization |
| Incident | Sự kiện đã xảy ra hoặc đang diễn ra và đáp ứng tiêu chí incident | Tài khoản bị sử dụng trái phép |
| Risk | Khả năng sự kiện xảy ra và gây hậu quả | Kẻ tấn công có thể truy cập dữ liệu khách hàng qua API |
| Problem/root cause | Nguyên nhân nền hoặc vấn đề gây ra một hay nhiều sự kiện | Quy trình kiểm tra quyền không có test regression |
| Action/remediation | Công việc được giao để xử lý | Bổ sung authorization và kiểm thử hồi quy |

Một vulnerability có thể tạo ra một risk nhưng chưa phải incident. Một incident có thể tạo nhiều finding và risk record. Cần liên kết các ID để giữ quan hệ mà không gộp tất cả thành một loại hồ sơ.

## 19. Rủi ro từ thành phần và chuỗi cung ứng phần mềm

Sau phát hành, thư viện, package, image hoặc dịch vụ bên thứ ba có thể xuất hiện lỗ hổng hoặc thay đổi trạng thái hỗ trợ.

Cần duy trì:

- SBOM hoặc danh mục thành phần phù hợp với sản phẩm.
- Phiên bản thực tế được triển khai.
- Nguồn tải và quy trình xác minh thành phần.
- Trạng thái hỗ trợ và vòng đời.
- Thông tin lỗ hổng và advisory.
- Thành phần chuyển tiếp hoặc phụ thuộc bắc cầu.
- Quy trình cập nhật, thay thế và kiểm thử tương thích.
- Kiểm soát pipeline và kho artifact.
- Quyền truy cập của nhà cung cấp và maintainer.
- Kế hoạch xử lý khi package bị gỡ bỏ, chiếm quyền hoặc không còn bảo trì.

SBOM là đầu vào để xác định thành phần có liên quan; nó không tự chứng minh sản phẩm an toàn hoặc mọi thành phần đều đang được sử dụng. Cần đối chiếu với build và runtime thực tế.

Khi có lỗ hổng trong dependency, cần xác định sản phẩm nào chứa thành phần, phiên bản nào được triển khai, chức năng có gọi đến phần dễ bị ảnh hưởng hay không và có biện pháp giảm thiểu khả thi không.

## 20. Rủi ro từ nhà cung cấp và dịch vụ bên ngoài

Sản phẩm có thể phụ thuộc vào cloud, SaaS, API đối tác, dịch vụ xác thực, CDN, thanh toán hoặc nền tảng giám sát. Thay đổi hoặc sự cố tại nhà cung cấp có thể làm thay đổi rủi ro sau phát hành.

Cần theo dõi:

- Advisory và thông báo sự cố của nhà cung cấp.
- Thay đổi dịch vụ, vùng xử lý hoặc nhà thầu phụ.
- Thay đổi API, xác thực và chính sách truy cập.
- Báo cáo assurance và ngoại lệ.
- SLA, khả năng phục hồi và thông tin gián đoạn.
- Quyền truy cập của nhân viên hỗ trợ.
- Mức tập trung và phụ thuộc chung.
- Khả năng xuất dữ liệu và thoát dịch vụ.

Khi nhà cung cấp thay đổi điều kiện, cần xác định tác động đến threat model, data flow, hợp đồng và kiểm soát. Không nên chỉ chuyển thông báo nhà cung cấp đến đội vận hành mà không có người đánh giá ảnh hưởng.

## 21. Quản trị security debt và ngoại lệ

Security debt là phần công việc bảo mật còn tồn tại do lựa chọn kỹ thuật, giới hạn nguồn lực hoặc quyết định trì hoãn. Nó có thể bao gồm lỗ hổng chưa xử lý, kiến trúc cũ, kiểm soát thủ công, thành phần hết hỗ trợ hoặc thiếu bằng chứng.

Ngoại lệ cần có:

- Yêu cầu hoặc kiểm soát chưa đáp ứng.
- Lý do và căn cứ.
- Phạm vi hệ thống, dữ liệu và người dùng.
- Kịch bản và mức rủi ro.
- Biện pháp bù đắp.
- Residual risk.
- Người chịu trách nhiệm và cấp phê duyệt.
- Thời hạn hết hiệu lực hoặc ngày rà soát.
- Kế hoạch xử lý dài hạn.
- Điều kiện buộc đánh giá lại.

Không nên coi ngoại lệ đã phê duyệt là rủi ro đã được giải quyết. Ngoại lệ chỉ cho phép duy trì trạng thái trong điều kiện và thời hạn nhất định theo thẩm quyền. Nếu kiểm soát bù đắp thất bại hoặc bối cảnh thay đổi, cần đánh giá lại ngay.

## 22. Chọn phương án xử lý rủi ro

Các phương án xử lý cần được chọn theo rủi ro, tác động nghiệp vụ và khả năng triển khai.

| Phương án | Khi sử dụng | Ví dụ |
|---|---|---|
| Mitigate | Có thể giảm khả năng xảy ra hoặc tác động | Vá lỗi, tăng xác thực, phân đoạn mạng |
| Avoid | Ngừng hoặc không sử dụng chức năng tạo rủi ro | Tắt endpoint chưa thể bảo vệ |
| Transfer/share | Chia sẻ một phần tác động qua hợp đồng hoặc bảo hiểm khi phù hợp | Điều khoản trách nhiệm và hỗ trợ sự cố |
| Accept | Chấp nhận residual risk đúng thẩm quyền và trong giới hạn | Chấp nhận lỗi thấp có biện pháp giám sát và thời hạn |
| Contain | Giới hạn phạm vi ảnh hưởng trong khi điều tra hoặc xử lý | Cô lập tài nguyên hoặc giới hạn truy cập |

Chuyển giao không loại bỏ trách nhiệm quản trị của tổ chức. Bảo hiểm hoặc điều khoản hợp đồng không thay thế kiểm soát kỹ thuật và nghĩa vụ pháp lý. Với sự cố đang diễn ra, containment và incident response có thể cần ưu tiên trước khi chọn phương án dài hạn.

## 23. Vá lỗi, giảm thiểu và xác minh sau khắc phục

Một bản vá chỉ được coi là hoàn tất khi đã triển khai đúng phạm vi và được xác minh. Việc cài đặt thành công trên một máy không chứng minh tất cả tài sản bị ảnh hưởng đã được xử lý.

Quy trình nên gồm:

1. Xác định tài sản và phiên bản bị ảnh hưởng.
2. Kiểm tra bản vá hoặc workaround từ nguồn tin cậy.
3. Đánh giá tương thích và tác động nghiệp vụ.
4. Lập kế hoạch triển khai và rollback.
5. Kiểm thử ở môi trường phù hợp.
6. Triển khai theo nhóm hoặc mức độ ưu tiên.
7. Xác minh phiên bản, cấu hình và trạng thái runtime.
8. Quét hoặc kiểm tra lại để xác nhận lỗ hổng đã được xử lý.
9. Ghi nhận tài sản không thể vá và biện pháp bù đắp.
10. Cập nhật risk register và đóng finding khi đủ điều kiện.

Nếu bản vá làm phát sinh lỗi hoặc không thể triển khai, cần đánh giá rủi ro của việc trì hoãn và chọn biện pháp tạm thời như giảm phơi lộ, tắt chức năng, giới hạn quyền hoặc tăng giám sát. Biện pháp tạm thời cần có ngày hết hạn và kế hoạch xử lý tiếp theo.

## 24. Kiểm soát phát hành nóng và thay đổi khẩn cấp

Có tình huống cần triển khai bản vá hoặc thay đổi bảo mật nhanh hơn quy trình thông thường. Quy trình khẩn cấp cần cân bằng tốc độ với khả năng kiểm soát.

Tối thiểu cần:

- Tiêu chí xác định thay đổi khẩn cấp.
- Người có thẩm quyền phê duyệt.
- Đánh giá rủi ro và phạm vi tác động tối thiểu.
- Kiểm thử phù hợp với mức độ khẩn cấp.
- Kế hoạch rollback hoặc phương án giảm thiểu.
- Ghi nhận thời điểm, người thực hiện và thay đổi.
- Giám sát tăng cường sau triển khai.
- Rà soát hậu kiểm trong thời hạn quy định.

Không nên dùng nhãn emergency để bỏ qua kiểm soát tùy tiện. Nếu một bước bắt buộc không thể thực hiện trước triển khai, cần ghi rõ lý do, biện pháp thay thế và người chấp thuận, sau đó hoàn tất hậu kiểm.

## 25. Đánh giá rủi ro khi thay đổi dữ liệu và hành vi sử dụng

Sau go-live, sản phẩm có thể được dùng với quy mô hoặc mục đích khác dự kiến. Điều này có thể làm thay đổi mức rủi ro dù mã nguồn không đổi.

Ví dụ:

- Số lượng người dùng tăng nhanh.
- Sản phẩm bắt đầu xử lý loại dữ liệu nhạy cảm hơn.
- Khách hàng sử dụng API theo cách tạo tải hoặc quyền truy cập mới.
- Một chức năng được dùng cho quy trình nghiệp vụ trọng yếu.
- Dữ liệu được chia sẻ với đối tác mới.
- Một nhóm người dùng có quyền cao hơn dự kiến.
- Chức năng mới được bật bằng feature flag.

Cần theo dõi thay đổi về dữ liệu, người dùng, mục đích, lưu lượng, địa lý và phụ thuộc. Khi thay đổi vượt giả định thiết kế, cần đánh giá lại threat model, privacy impact và kiểm soát cần thiết.

## 26. Đánh giá rủi ro về dữ liệu và quyền riêng tư sau phát hành

Rủi ro dữ liệu có thể thay đổi khi sản phẩm thu thập thêm trường dữ liệu, mở rộng mục đích sử dụng, thêm tích hợp hoặc thay đổi thời hạn lưu giữ.

Cần xem xét:

- Loại và độ nhạy cảm dữ liệu đang thực tế được xử lý.
- Mục đích sử dụng và quyền truy cập.
- Luồng dữ liệu mới hoặc thay đổi.
- Dữ liệu log và telemetry có chứa thông tin nhạy cảm không.
- Thời hạn lưu giữ và cơ chế xóa.
- Quyền của chủ thể dữ liệu khi áp dụng.
- Nhà cung cấp và vị trí xử lý.
- Sự cố, truy cập trái phép hoặc xuất dữ liệu bất thường.
- Khả năng đáp ứng yêu cầu pháp lý và hợp đồng.

Nếu phát hiện sản phẩm xử lý dữ liệu ngoài phạm vi được phê duyệt, cần hạn chế hoạt động phù hợp, thông báo vai trò có trách nhiệm và đánh giá nghĩa vụ liên quan. Không nên chờ đến kỳ rà soát quyền riêng tư tiếp theo.

## 27. Tái đánh giá threat model sau phát hành

Threat model trước phát hành là mô hình dựa trên kiến trúc, luồng dữ liệu, ranh giới tin cậy và giả định tại thời điểm đó. Khi các yếu tố thay đổi, threat model cần được cập nhật.

Các trigger có thể gồm:

- Thêm chức năng hoặc API mới.
- Thay đổi ranh giới mạng hoặc trust boundary.
- Tích hợp nhà cung cấp mới.
- Thay đổi loại dữ liệu hoặc mục đích xử lý.
- Lỗ hổng hoặc kỹ thuật tấn công mới.
- Incident hoặc near miss.
- Thay đổi kiến trúc hoặc môi trường triển khai.
- Thay đổi quyền quản trị hoặc mô hình vận hành.

Việc cập nhật có thể tập trung vào phần bị ảnh hưởng, không nhất thiết làm lại toàn bộ threat model. Kết quả cần chỉ ra threat mới, đường tấn công, kiểm soát hiện hữu, khoảng trống và hành động.

## 28. Theo dõi rủi ro và residual risk

Risk register cần phản ánh trạng thái hiện tại. Một hồ sơ sau phát hành nên liên kết với sản phẩm, phiên bản, tài sản, finding, incident, change và hành động.

Các trường thông tin gợi ý:

| Trường | Nội dung |
|---|---|
| Risk ID | Mã định danh ổn định |
| Product/service | Sản phẩm hoặc dịch vụ bị ảnh hưởng |
| Asset/component | Tài sản, package, API hoặc cấu hình |
| Trigger/source | Nguồn phát hiện hoặc sự kiện kích hoạt |
| Scenario | Nguyên nhân, sự kiện và hậu quả |
| Affected versions | Phiên bản và môi trường |
| Inherent risk | Mức rủi ro trước kiểm soát |
| Existing controls | Kiểm soát hiện hữu và bằng chứng |
| Treatment | Biện pháp xử lý và hành động |
| Owner | Risk owner và action owner |
| Due date | Thời hạn xử lý |
| Residual risk | Mức rủi ro sau xử lý |
| Acceptance | Người phê duyệt, điều kiện và hạn |
| Evidence links | Finding, ticket, log, test và approval |
| Review trigger/date | Sự kiện và ngày đánh giá lại |

Residual risk cần được đánh giá sau khi xác minh biện pháp đã triển khai và vận hành. Không nên giảm mức rủi ro chỉ vì ticket được đánh dấu Done hoặc bản vá đã được phê duyệt.

## 29. Cơ chế chấp nhận rủi ro sau phát hành

Có trường hợp rủi ro không thể xử lý ngay vì giới hạn kỹ thuật, tương thích, phụ thuộc nhà cung cấp hoặc chi phí. Khi đó, việc chấp nhận cần có căn cứ và thời hạn.

Hồ sơ chấp nhận cần nêu:

- Kịch bản và tài sản bị ảnh hưởng.
- Mức rủi ro vốn có và residual risk.
- Lý do chưa thể xử lý.
- Phương án thay thế đã xem xét.
- Kiểm soát bù đắp và cách xác minh.
- Tác động nếu sự kiện xảy ra.
- Người chịu trách nhiệm.
- Cấp phê duyệt theo khẩu vị và thẩm quyền.
- Ngày hết hạn hoặc rà soát.
- Trigger buộc đánh giá lại.

Chấp nhận rủi ro không được dùng để miễn trừ nghĩa vụ pháp lý, hợp đồng hoặc yêu cầu bắt buộc. Nếu rủi ro vượt khẩu vị, cần leo thang, giảm phạm vi, tắt chức năng hoặc dừng dịch vụ theo thẩm quyền.

## 30. Quản lý end-of-life và end-of-support

Thành phần hoặc nền tảng hết hỗ trợ thường không còn nhận bản vá bảo mật. Đây là nguồn rủi ro đáng chú ý sau phát hành.

Cần theo dõi:

- Ngày hết hỗ trợ của hệ điều hành, runtime, thư viện và thiết bị.
- Thành phần không còn được nhà cung cấp duy trì.
- Khả năng nâng cấp hoặc thay thế.
- Tác động tương thích và nghiệp vụ.
- Mức phơi lộ và khả năng khai thác.
- Biện pháp cô lập hoặc giảm quyền trong thời gian chuyển tiếp.
- Kế hoạch thay thế, ngân sách và mốc hoàn thành.
- Điều kiện ngừng sử dụng.

Không nên coi việc hệ thống vẫn chạy là bằng chứng có thể tiếp tục sử dụng an toàn. Nếu phải duy trì thành phần hết hỗ trợ, cần đánh giá rủi ro riêng, giới hạn phơi lộ, tăng giám sát và có kế hoạch kết thúc rõ ràng.

## 31. Tự động hóa và continuous control monitoring

Tự động hóa có thể giúp phát hiện nhanh cấu hình sai, quyền bất thường, lỗ hổng hoặc kiểm soát không hoạt động. Tuy nhiên, kết quả tự động cần được quản trị.

Các ví dụ:

- Quét cấu hình cloud theo baseline.
- Phát hiện tài khoản đặc quyền mới.
- Kiểm tra tuổi của bản vá.
- Theo dõi nguồn log ngừng gửi.
- Phát hiện package có advisory mới.
- Kiểm tra secret bị lộ trong repository.
- Đối chiếu tài sản thực tế với CMDB.
- Theo dõi thời hạn ngoại lệ và hành động.
- Cảnh báo dữ liệu được xuất bất thường.

Cần xác định quy tắc, nguồn dữ liệu, độ chính xác, false positive, false negative, người xử lý và cách lưu bằng chứng. Tự động hóa không thay thế trách nhiệm đánh giá và quyết định; một cảnh báo sai hoặc dữ liệu đầu vào thiếu có thể dẫn đến kết luận sai.

## 32. Chỉ số quản trị rủi ro sau phát hành

Chỉ số cần phản ánh cả khối lượng vấn đề, tốc độ xử lý và mức độ rủi ro còn lại.

| Chỉ số | Ý nghĩa | Cách diễn giải |
|---|---|---|
| Open vulnerabilities by severity | Số lỗ hổng đang mở theo mức | Xem cùng tuổi tồn đọng và mức phơi lộ |
| Mean time to remediate | Thời gian trung bình từ xác nhận đến khắc phục | Phân nhóm theo mức rủi ro |
| SLA breach rate | Tỷ lệ finding quá hạn | Theo dõi nguyên nhân và ngoại lệ |
| Exploited vulnerability exposure | Tài sản có lỗ hổng đang bị khai thác | Cần ưu tiên theo asset criticality |
| Critical asset coverage | Tỷ lệ tài sản trọng yếu được quét/giám sát | Phản ánh độ bao phủ |
| Configuration drift count | Số sai lệch baseline chưa xử lý | Phân loại theo mức ảnh hưởng |
| Risk acceptance overdue | Ngoại lệ quá hạn | Đánh giá lại và leo thang |
| Incident recurrence rate | Tỷ lệ sự cố tái diễn | Phản ánh hiệu quả xử lý nguyên nhân gốc |
| Control failure duration | Thời gian kiểm soát trọng yếu mất hiệu lực | Đánh giá exposure window |
| Post-release risk review coverage | Tỷ lệ sản phẩm có rà soát đúng lịch | Đánh giá kỷ luật quản trị |
| Remediation verification rate | Tỷ lệ hành động được xác minh sau hoàn tất | Phân biệt Done với hiệu lực |
| End-of-support exposure | Tài sản đang dùng thành phần hết hỗ trợ | Theo dõi kế hoạch thay thế |

Mỗi chỉ số cần định nghĩa, công thức, phạm vi, nguồn dữ liệu, chủ sở hữu, tần suất và ngưỡng hành động. Không nên tối ưu một chỉ số đơn lẻ; ví dụ giảm số finding bằng cách đóng ticket nhanh nhưng không xác minh có thể làm chất lượng quản trị suy giảm.

## 33. Vai trò và trách nhiệm

Quản trị sau phát hành cần phối hợp giữa đội sản phẩm, vận hành, an toàn thông tin và quản lý rủi ro.

| Vai trò | Trách nhiệm |
|---|---|
| Product owner | Chịu trách nhiệm ưu tiên sản phẩm và quyết định nghiệp vụ |
| Service/system owner | Quản lý dịch vụ, tài sản và mức sẵn sàng |
| Engineering owner | Đánh giá mã, dependency và triển khai khắc phục |
| DevSecOps/platform team | Quản lý pipeline, runtime, cấu hình và telemetry |
| Security operations/SOC | Phát hiện, điều tra và phối hợp incident |
| Vulnerability manager | Điều phối phân loại, ưu tiên và xác minh lỗ hổng |
| Risk owner | Đánh giá và chịu trách nhiệm rủi ro còn lại |
| CISO/security governance | Định hướng chính sách, ngưỡng và leo thang |
| Privacy/legal/compliance | Đánh giá nghĩa vụ dữ liệu và tuân thủ |
| Vendor owner | Theo dõi rủi ro và cam kết nhà cung cấp |
| Change/release manager | Quản lý thay đổi, phê duyệt và rollback |
| Internal audit | Đánh giá độc lập theo kế hoạch và phạm vi |

Cần xác định ai có quyền tắt chức năng, cô lập tài sản, phát hành bản vá khẩn cấp và chấp nhận residual risk. Trách nhiệm phải được quy định trước để giảm chậm trễ khi xảy ra tình huống khẩn cấp.

## 34. Báo cáo và cơ chế leo thang

Báo cáo nên tập trung vào những thông tin giúp người có thẩm quyền quyết định.

Một báo cáo định kỳ có thể nêu:

- Rủi ro mới và rủi ro tăng mức.
- Lỗ hổng đang bị khai thác hoặc có mức ưu tiên khẩn cấp.
- Tài sản và dịch vụ trọng yếu bị ảnh hưởng.
- Finding quá hạn và nguyên nhân.
- Kiểm soát trọng yếu mất hiệu lực.
- Ngoại lệ và residual risk sắp hết hạn.
- Sự cố, near miss và bài học.
- Thay đổi nhà cung cấp hoặc phụ thuộc.
- Tình trạng end-of-support.
- Hành động cần quyết định hoặc nguồn lực.

Cơ chế leo thang cần có trigger cụ thể như dấu hiệu khai thác, ảnh hưởng dữ liệu nhạy cảm, gián đoạn dịch vụ trọng yếu, vượt khẩu vị, vi phạm SLA hoặc ngoại lệ quá hạn. Không nên chờ đến kỳ họp định kỳ khi rủi ro cần phản ứng ngay.

## 35. Đưa bài học vận hành trở lại Secure SDLC

Quản trị sau phát hành có giá trị khi kết quả được chuyển về các giai đoạn trước của vòng đời.

Ví dụ:

- Lỗ hổng do thiếu kiểm tra authorization dẫn đến bổ sung security requirement và test case.
- Drift cấu hình dẫn đến chuẩn hóa Infrastructure as Code và policy-as-code.
- Sự cố do secret bị lộ dẫn đến cải thiện secret scanning và quy trình luân chuyển.
- Lỗ hổng dependency dẫn đến cải thiện SBOM, dependency review và cập nhật package.
- Cảnh báo không được xử lý dẫn đến thay đổi ownership, lịch trực và playbook.
- Dữ liệu vượt phạm vi dẫn đến cập nhật data inventory, privacy review và acceptance criteria.
- Rollback thất bại dẫn đến cải thiện release strategy và kiểm thử phục hồi.

Bài học cần có owner, hành động, deadline và cách xác minh. Không nên chỉ tổ chức buổi retrospective rồi lưu biên bản mà không chuyển thành thay đổi có thể kiểm tra trong backlog, tiêu chuẩn hoặc pipeline.

## 36. Ví dụ thực hành: Lỗ hổng mới trong API đang vận hành

Một API quản lý hồ sơ khách hàng đã được phát hành và kiểm thử trước go-live. Nhà cung cấp framework công bố lỗ hổng có thể ảnh hưởng đến phiên bản mà dịch vụ đang sử dụng.

**Tiếp nhận:** nhóm vulnerability management nhận advisory và tạo finding, liên kết với component và sản phẩm.

**Xác minh:** đội kỹ thuật đối chiếu phiên bản trong build và runtime, kiểm tra endpoint sử dụng thành phần, môi trường phơi lộ và điều kiện khai thác.

**Đánh giá:** nhóm an toàn thông tin kết hợp mức nghiêm trọng kỹ thuật, khả năng khai thác, dữ liệu khách hàng và mức trọng yếu của API để xác định ưu tiên.

**Xử lý:** đội kỹ thuật chuẩn bị bản vá, kiểm thử tương thích và phương án rollback. Trong thời gian chờ, tổ chức có thể giới hạn endpoint hoặc tăng giám sát nếu biện pháp đó thực sự giảm phơi lộ.

**Xác minh:** sau triển khai, kiểm tra phiên bản runtime, quét lại, kiểm thử chức năng liên quan và xem log để đánh giá có dấu hiệu khai thác trước đó không.

**Đóng:** cập nhật risk register, lưu bằng chứng, đánh giá residual risk và đóng finding khi tiêu chí hoàn tất đạt yêu cầu. Nếu có dấu hiệu xâm nhập, chuyển sang incident response và bảo toàn bằng chứng.

## 37. Ví dụ thực hành: Configuration drift trên cloud

Một sản phẩm lưu tệp đính kèm trong object storage. Baseline yêu cầu bucket không công khai, mã hóa được bật và quyền truy cập chỉ dành cho dịch vụ ứng dụng. Sau một thay đổi vận hành, một bucket bị chuyển sang trạng thái public.

**Phát hiện:** công cụ posture management cảnh báo cấu hình khác baseline.

**Xác minh:** nhóm cloud xác định bucket, dữ liệu, thời điểm thay đổi, principal thực hiện và phạm vi truy cập công khai.

**Đánh giá:** nếu dữ liệu nhạy cảm có thể truy cập từ Internet, cần đánh giá sự cố dữ liệu và nghĩa vụ thông báo theo quy trình áp dụng.

**Containment:** hạn chế truy cập công khai, bảo toàn log và kiểm tra các bản sao hoặc bucket liên quan.

**Khắc phục:** khôi phục baseline, rà soát quyền, kiểm tra pipeline và xác định vì sao thay đổi không qua phê duyệt.

**Phòng ngừa:** triển khai policy-as-code, cảnh báo drift, phân tách quyền thay đổi và kiểm thử quy tắc trước khi áp dụng.

**Bài học SDLC:** cập nhật yêu cầu về cấu hình lưu trữ, tiêu chí nghiệm thu và kiểm tra tự động trong pipeline.

## 38. Những sai lầm thường gặp

- Coi go-live là thời điểm kết thúc quản trị an toàn thông tin.
- Chỉ xử lý finding trước phát hành mà không theo dõi sau đó.
- Ưu tiên lỗ hổng chỉ theo điểm kỹ thuật, bỏ qua tài sản và khả năng khai thác.
- Không đối chiếu phiên bản thực tế với SBOM hoặc danh mục thành phần.
- Không theo dõi cấu hình drift và quyền mới phát sinh.
- Đóng ticket khi đã triển khai bản vá nhưng chưa xác minh.
- Chấp nhận ngoại lệ không có thời hạn hoặc người chịu trách nhiệm.
- Không liên kết vulnerability, finding, incident và risk record.
- Không tái đánh giá threat model khi kiến trúc hoặc dữ liệu thay đổi.
- Thu thập telemetry nhưng không có người xử lý cảnh báo.
- Không quản lý thành phần hết hỗ trợ.
- Không kiểm tra tác động từ nhà cung cấp và nhà thầu phụ.
- Không chuyển bài học sự cố về yêu cầu và kiểm thử.
- Báo cáo số lượng finding mà không thể hiện mức rủi ro còn lại.

## 39. Danh sách tự rà soát risk sau phát hành

| Câu hỏi | Bằng chứng hoặc hành động cần có |
|---|---|
| Sản phẩm và tài sản trong phạm vi đã được xác định chưa? | Product/service inventory, CMDB và owner |
| Có nguồn tín hiệu và người tiếp nhận không? | Advisory, SOC, scanner, vendor notice và workflow |
| Phiên bản và phạm vi ảnh hưởng được xác minh chưa? | Build/runtime inventory, SBOM và dependency map |
| Rủi ro được ưu tiên theo bối cảnh không? | Exploitability, asset criticality, data impact và rationale |
| Có SLA và cơ chế leo thang không? | Policy, due date và escalation record |
| Cấu hình drift có được phát hiện không? | Baseline, posture scan và change record |
| Kiểm soát trọng yếu có được theo dõi không? | Continuous control monitoring và bằng chứng |
| Incident và near miss có được chuyển thành risk/action không? | Incident record, root cause và linked risk |
| Ngoại lệ có owner, hạn và biện pháp bù đắp không? | Risk acceptance và review date |
| Thành phần hết hỗ trợ có kế hoạch xử lý không? | Lifecycle inventory và migration plan |
| Khắc phục đã được xác minh chưa? | Retest, scan, runtime check và sign-off |
| Residual risk có được đánh giá lại không? | Risk register và phê duyệt |
| Bài học có quay lại SDLC không? | Requirement, design, test và backlog change |
| Báo cáo có phản ánh xu hướng và rủi ro trọng yếu không? | KPI/KRI, aging và executive report |

## 40. Tự kiểm tra kết quả học tập

Sau khi hoàn thành bài học, người học cần có khả năng:

1. Giải thích rủi ro sau phát hành và vai trò của nó trong Secure SDLC governance.
2. Nhận diện nguồn tín hiệu từ vulnerability management, SOC, threat intelligence, change và nhà cung cấp.
3. Xác định phạm vi ảnh hưởng theo sản phẩm, phiên bản, tài sản và môi trường.
4. Đánh giá rủi ro theo khả năng khai thác, tác động và mức trọng yếu nghiệp vụ.
5. Quản lý lỗ hổng, configuration drift và thành phần hết hỗ trợ.
6. Đánh giá tác động của thay đổi, dữ liệu mới và tích hợp mới.
7. Phối hợp incident response và quản trị near miss.
8. Chọn phương án xử lý, kiểm soát bù đắp và chấp nhận residual risk đúng thẩm quyền.
9. Theo dõi hiệu lực kiểm soát, chỉ số và bằng chứng sau go-live.
10. Đưa bài học vận hành trở lại yêu cầu, thiết kế, kiểm thử và quy trình phát hành.

Risk sau phát hành là hoạt động liên tục trong vòng đời sản phẩm. Khi tổ chức theo dõi tín hiệu thực tế, xác minh phạm vi, ưu tiên theo bối cảnh, xử lý có thời hạn và kiểm tra hiệu lực sau khắc phục, rủi ro có thể được duy trì trong giới hạn phù hợp. Việc đưa bài học vận hành trở lại Secure SDLC giúp các phiên bản tiếp theo giảm lặp lại lỗi và cải thiện chất lượng kiểm soát ngay từ đầu.
