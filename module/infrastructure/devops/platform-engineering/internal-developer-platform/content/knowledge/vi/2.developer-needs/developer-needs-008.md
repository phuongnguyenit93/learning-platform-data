# Xác định nhu cầu khác nhau của dịch vụ mới và ứng dụng đang vận hành

Trong module `DEVOPS_INTERNAL_DEVELOPER_PLATFORM`, Internal Developer Platform (IDP) giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai thông qua những lộ trình chuẩn. Để nền tảng thực sự hữu ích, đội nền tảng cần hiểu rằng một nhóm bắt đầu xây dựng dịch vụ mới có nhu cầu khác với một nhóm đang duy trì ứng dụng đã chạy trong môi trường sản xuất.

Dịch vụ mới thường cần một con đường khởi tạo rõ ràng: chọn mẫu phù hợp, tạo repository, cấp môi trường, thiết lập pipeline và đưa các năng lực vận hành vào ngay từ đầu. Ứng dụng đang vận hành lại cần được tiếp nhận trong bối cảnh đã có mã nguồn, dữ liệu, người dùng, phụ thuộc, lịch sử sự cố và cam kết dịch vụ. Nhóm phát triển có thể muốn chuẩn hóa cách build hoặc triển khai, nhưng họ còn phải bảo vệ tính liên tục của hệ thống.

Nếu IDP chỉ cung cấp một template duy nhất cho mọi trường hợp, nền tảng có thể phục vụ tốt dự án mới nhưng tạo thêm rủi ro và công việc cho các ứng dụng hiện hữu. Nếu chỉ tập trung hỗ trợ từng hệ thống cũ, nền tảng lại khó tạo ra lộ trình tự phục vụ có thể tái sử dụng. Vì vậy, việc khám phá nhu cầu phải bắt đầu từ vòng đời và trạng thái thực tế của ứng dụng.

## 1. Vì sao phải phân biệt hai nhóm nhu cầu?

Cả hai nhóm đều có thể cần CI/CD, môi trường chạy, quản lý cấu hình, bảo mật, quan sát và hỗ trợ vận hành. Điểm khác biệt nằm ở điểm xuất phát, giới hạn thay đổi và kết quả mà nhóm muốn đạt được.

Với dịch vụ mới, đội phát triển có cơ hội lựa chọn cấu trúc và quy ước trước khi hệ thống tích lũy nhiều phụ thuộc. Họ thường quan tâm đến việc bắt đầu nhanh, hiểu rõ những gì template tạo ra và có thể triển khai một phiên bản đầu tiên an toàn.

Với ứng dụng đang vận hành, nhiều quyết định kỹ thuật đã được hình thành từ trước. Ứng dụng có thể sử dụng runtime cũ, pipeline riêng, cơ sở dữ liệu quan trọng, tích hợp với hệ thống khác hoặc quy trình phát hành bị giới hạn bởi giờ hoạt động. Một thay đổi có lợi cho tiêu chuẩn nền tảng vẫn có thể gây gián đoạn nếu không tính đến các ràng buộc này.

Đội nền tảng cần trả lời ba câu hỏi trước khi đề xuất giải pháp:

- Nhóm đang bắt đầu một hệ thống mới hay đang thay đổi một hệ thống có người dùng và dữ liệu?
- Kết quả cần đạt là khởi tạo nhanh, cải thiện một phần quy trình, giảm rủi ro vận hành hay chuyển đổi toàn bộ cách triển khai?
- Những điều kiện nào không thể thay đổi ngay, và nhóm có thể tiếp nhận thay đổi theo từng bước đến mức nào?

Phân loại đúng giúp đội nền tảng chọn đúng lộ trình, đặt mức tự động hóa phù hợp và tránh yêu cầu người dùng cung cấp những thông tin không cần thiết.

## 2. Nhu cầu của dịch vụ mới

Một dịch vụ mới thường chưa có lịch sử vận hành dài, chưa có nhiều phụ thuộc cần bảo toàn và có thể bắt đầu từ một kiến trúc được tổ chức hỗ trợ. Điều này tạo cơ hội áp dụng golden path ngay từ đầu.

### Khởi tạo nhanh nhưng có đủ nền tảng

Nhóm phát triển thường muốn giảm thời gian từ ý tưởng đến lần triển khai đầu tiên. Họ cần một quy trình có thể tạo ra các thành phần cơ bản như:

- Repository với cấu trúc và quy ước được thống nhất.
- Bộ khung ứng dụng hoặc template phù hợp với loại dịch vụ.
- Pipeline build, kiểm thử và triển khai có sẵn.
- Môi trường phát triển và các bước yêu cầu môi trường kiểm thử.
- Cấu hình định danh, quyền truy cập và quản lý secret theo chính sách.
- Tích hợp log, metric, trace, health check và cảnh báo cơ bản.
- Đăng ký service catalog với chủ sở hữu, tài liệu và thông tin liên hệ.

Mục tiêu không phải tạo ra thật nhiều thành phần trong một lần bấm. Người dùng cần hiểu những gì được tạo, tài nguyên nào sẽ phát sinh, quyền nào được cấp và bước tiếp theo là gì. Template nên có đầu vào tối thiểu, giá trị mặc định an toàn và tài liệu giải thích những lựa chọn quan trọng.

### Hướng dẫn lựa chọn thay vì buộc người dùng tự thiết kế mọi thứ

Một dự án mới vẫn có thể có yêu cầu khác nhau về giao thức, lưu trữ, xử lý nền hoặc mức độ quan trọng. IDP nên đưa ra một số mẫu được hỗ trợ, kèm tiêu chí lựa chọn và giới hạn của từng mẫu.

Ví dụ, một dịch vụ HTTP không lưu trạng thái có thể dùng mẫu triển khai tiêu chuẩn. Một dịch vụ xử lý tác vụ nền cần thêm cấu hình hàng đợi, khả năng retry và quan sát độ trễ xử lý. Nếu hai trường hợp dùng cùng một template mà không giải thích khác biệt, nhóm phát triển có thể phải tự bổ sung các phần quan trọng sau khi đã đưa dịch vụ vào hoạt động.

### Xây dựng khả năng vận hành từ đầu

Dịch vụ mới cần có chủ sở hữu và thông tin vận hành ngay khi được tạo. Những câu hỏi nên được trả lời sớm gồm:

- Ai chịu trách nhiệm về mã nguồn và vận hành dịch vụ?
- Dịch vụ xử lý loại dữ liệu nào và cần mức bảo vệ nào?
- Dịch vụ phụ thuộc vào những hệ thống hoặc tài nguyên nào?
- Làm sao biết dịch vụ đang khỏe mạnh và làm gì khi có cảnh báo?
- Ai được phép triển khai và quy trình khôi phục phiên bản trước là gì?

Đưa các câu trả lời vào template, catalog và pipeline giúp giảm việc bổ sung thủ công sau này. Đội nền tảng cũng có thể kiểm tra các thông tin bắt buộc trước khi cho phép tạo tài nguyên hoặc triển khai.

## 3. Nhu cầu của ứng dụng đang vận hành

Ứng dụng đang vận hành có bối cảnh khác. Nhóm phát triển thường không yêu cầu tạo lại toàn bộ hệ thống. Họ muốn cải thiện một hoặc vài điểm trong quy trình hiện tại mà vẫn duy trì dịch vụ cho người dùng.

### Hiểu hiện trạng trước khi chuẩn hóa

Trước khi đưa ứng dụng vào IDP, cần lập hồ sơ hiện trạng đủ để đánh giá cách tích hợp. Những thông tin thường cần gồm:

- Repository, ngôn ngữ, framework, runtime và cách build hiện tại.
- Môi trường đang có, cách cấp phát tài nguyên và cách quản lý cấu hình.
- Pipeline, công cụ phát hành, quy trình phê duyệt và lịch triển khai.
- Cơ sở dữ liệu, nơi lưu trữ dữ liệu, hệ thống tích hợp và phụ thuộc bên ngoài.
- Chủ sở hữu kỹ thuật, đội vận hành, mức độ quan trọng và thời gian hỗ trợ.
- Log, metric, trace, cảnh báo, lịch sử sự cố và quy trình khôi phục.
- Yêu cầu bảo mật, phân loại dữ liệu, kiểm toán và thời hạn lưu giữ.

Không phải ứng dụng nào cũng có đủ tài liệu. Một phần công việc khám phá là xác nhận thông tin với người đang vận hành, quan sát pipeline và đối chiếu cấu hình thực tế. Nếu chưa xác định được chủ sở hữu hoặc phụ thuộc quan trọng, đó là một rủi ro cần xử lý trước khi tự động hóa thay đổi có phạm vi lớn.

### Bảo toàn tính liên tục của dịch vụ

Ứng dụng hiện hữu có thể đang phục vụ khách hàng hoặc quy trình nghiệp vụ quan trọng. Thay đổi pipeline, quyền truy cập, network, runtime hay cách cấp secret đều có thể ảnh hưởng đến hoạt động.

Do đó, nhu cầu thường tập trung vào:

- Tích hợp từng phần với hệ thống build và triển khai hiện tại.
- Giảm thao tác thủ công nhưng giữ lại các bước kiểm soát cần thiết.
- Chuẩn hóa quản lý secret, quyền và cấu hình mà không làm lộ thông tin.
- Bổ sung quan sát để hiểu tình trạng ứng dụng và phát hiện lỗi.
- Cải thiện khả năng rollback, phục hồi và truy vết thay đổi.
- Lập kế hoạch nâng cấp runtime hoặc phụ thuộc theo khả năng tương thích.
- Có thể thử nghiệm thay đổi ở môi trường ít rủi ro trước khi áp dụng rộng.

Một ứng dụng có thể tham gia IDP theo từng năng lực. Ví dụ, nhóm chỉ cần đăng ký service catalog và bổ sung metadata trước; sau đó tích hợp kiểm tra mã nguồn, rồi mới chuyển một phần quy trình triển khai sang pipeline chuẩn. Cách tiếp cận này cho phép nhóm tạo giá trị sớm và học từ từng bước.

### Tôn trọng ràng buộc kỹ thuật và nghiệp vụ

Một số hệ thống có thể dùng thư viện đã ngừng hỗ trợ, phiên bản hệ điều hành đặc thù, thiết bị chuyên dụng hoặc giao thức tích hợp khó thay đổi. Những ứng dụng khác có thể chỉ được triển khai trong cửa sổ bảo trì hoặc cần phê duyệt từ bộ phận nghiệp vụ.

IDP cần ghi nhận các ràng buộc này và xác định phần nào có thể chuẩn hóa ngay. Nếu chưa thể chuyển sang pipeline mới, nền tảng có thể cung cấp hướng dẫn, kiểm tra trước phát hành hoặc tích hợp trạng thái triển khai vào catalog. Nếu ứng dụng chưa thể chạy trên runtime tiêu chuẩn, đội nền tảng có thể hỗ trợ một lộ trình chuyển đổi có thời hạn và người chịu trách nhiệm.

Điều quan trọng là phân biệt ngoại lệ có lý do với một quy trình riêng không được quản lý. Ngoại lệ cần có phạm vi, chủ sở hữu, rủi ro, biện pháp giảm thiểu và thời điểm xem xét lại.

## 4. So sánh nhu cầu theo vòng đời ứng dụng

Bảng dưới đây giúp đội nền tảng định hướng câu hỏi và lựa chọn năng lực phù hợp. Đây là xu hướng thường gặp; mỗi hệ thống vẫn cần được khám phá theo bối cảnh thực tế.

| Khía cạnh | Dịch vụ mới | Ứng dụng đang vận hành |
|---|---|---|
| Điểm xuất phát | Chưa có hoặc có rất ít thành phần triển khai | Đã có mã nguồn, môi trường và quy trình |
| Mục tiêu ban đầu | Khởi tạo nhanh, có đường triển khai đầu tiên | Cải thiện quy trình mà vẫn duy trì hoạt động |
| Kiến trúc | Có thể chọn mẫu được hỗ trợ | Phải hiểu và tôn trọng kiến trúc hiện tại |
| Build và release | Có thể dùng pipeline chuẩn từ đầu | Cần đánh giá khả năng tương thích và chuyển đổi từng bước |
| Dữ liệu và phụ thuộc | Xác định yêu cầu trước khi tạo tài nguyên | Phải kiểm kê dữ liệu và phụ thuộc đang tồn tại |
| Bảo mật | Áp dụng mặc định an toàn ngay khi khởi tạo | Đánh giá cấu hình hiện tại và xử lý chênh lệch |
| Quan sát | Thiết lập log, metric, trace và cảnh báo cơ bản | Kế thừa, bổ sung hoặc hợp nhất dữ liệu quan sát |
| Thay đổi | Có thể thay đổi sớm với chi phí tương đối thấp | Cần kế hoạch, kiểm thử, cửa sổ triển khai và rollback |
| Cách tiếp cận phù hợp | Golden path và template | Onboarding, tích hợp từng phần và lộ trình hiện đại hóa |
| Kết quả gần hạn | Giảm thời gian đến lần triển khai đầu tiên | Giảm thao tác thủ công và rủi ro của quy trình hiện tại |

Không nên dùng trạng thái “mới” hoặc “hiện hữu” làm tiêu chí duy nhất. Một dịch vụ vừa tạo có thể ngay lập tức trở thành hệ thống quan trọng nếu phục vụ luồng nghiệp vụ thiết yếu. Ngược lại, một ứng dụng đã tồn tại lâu nhưng ít người dùng và ít phụ thuộc có thể chuyển đổi khá đơn giản. Mức độ quan trọng, dữ liệu, phụ thuộc và khả năng khôi phục mới là các yếu tố quyết định mức rủi ro.

## 5. Khám phá nhu cầu bằng một bộ câu hỏi có cấu trúc

Đội nền tảng nên bắt đầu bằng cuộc trao đổi ngắn với người chịu trách nhiệm về dịch vụ, sau đó xác minh bằng dữ liệu và quy trình thực tế. Có thể tổ chức khám phá theo các nhóm câu hỏi sau.

### Bối cảnh và mục tiêu

- Đây là dịch vụ mới, ứng dụng đang vận hành hay hệ thống đang được chuyển đổi?
- Ai là người dùng cuối và tác vụ nghiệp vụ nào phụ thuộc vào ứng dụng?
- Vấn đề hiện tại khiến nhóm mất thời gian, tăng rủi ro hoặc khó phát hành là gì?
- Trong vài tháng tới, nhóm muốn thay đổi kết quả nào?

### Kiến trúc và phụ thuộc

- Ứng dụng chạy bằng ngôn ngữ, framework và runtime nào?
- Dữ liệu được lưu ở đâu, có yêu cầu sao lưu hoặc phục hồi nào?
- Dịch vụ giao tiếp với hệ thống nào và phụ thuộc nào có thể làm gián đoạn hoạt động?
- Có giới hạn về network, vị trí triển khai hoặc thiết bị không?

### Phát hành và vận hành

- Nhóm build, kiểm thử và triển khai bằng cách nào?
- Ai phê duyệt thay đổi và có cửa sổ phát hành cố định không?
- Nhóm dùng log, metric, trace và cảnh báo nào?
- Khi triển khai lỗi, nhóm khôi phục bằng cách nào và mất bao lâu?

### Bảo mật và tuân thủ

- Dịch vụ xử lý dữ liệu ở mức phân loại nào?
- Những quyền truy cập, kiểm soát và bằng chứng kiểm toán nào là bắt buộc?
- Secret và danh tính workload được quản lý ra sao?
- Có yêu cầu lưu giữ dữ liệu hoặc giới hạn truy cập đặc biệt không?

### Khả năng thay đổi

- Nhóm có thể thử quy trình mới ở môi trường nào?
- Thành phần nào có thể thay đổi ngay, thành phần nào phải giữ nguyên?
- Có thể chuyển đổi theo từng bước hay cần một cửa sổ thay đổi lớn?
- Ai chịu trách nhiệm chấp nhận rủi ro và xác nhận kết quả?

Không phải cuộc trao đổi nào cũng cần hỏi tất cả câu hỏi. Với dịch vụ mới, có thể tập trung vào mục tiêu, loại dịch vụ, dữ liệu, chủ sở hữu và mức bảo vệ. Với ứng dụng hiện hữu, cần dành nhiều thời gian hơn cho hiện trạng, phụ thuộc, quy trình phát hành và khả năng rollback.

## 6. Chuyển nhu cầu thành lộ trình IDP phù hợp

Sau khi khám phá, đội nền tảng có thể phân loại yêu cầu thành các lộ trình sản phẩm. Ví dụ:

1. **Create new service:** tạo dịch vụ từ template, cấu hình mặc định, pipeline và đăng ký catalog.
2. **Onboard existing service:** khai báo chủ sở hữu, metadata, môi trường, phụ thuộc và trạng thái vận hành.
3. **Adopt platform capabilities:** tích hợp từng năng lực như secret management, artifact registry, kiểm tra bảo mật hoặc quan sát.
4. **Modernize or migrate:** lập kế hoạch nâng cấp runtime, thay đổi kiến trúc hoặc chuyển pipeline theo từng giai đoạn.

Một ứng dụng hiện hữu không nhất thiết phải hoàn thành toàn bộ lộ trình hiện đại hóa mới được đưa vào catalog. Catalog có thể giúp hiển thị chủ sở hữu và mức độ sẵn sàng trước khi ứng dụng đạt mức tích hợp sâu hơn. Nền tảng nên biểu diễn trạng thái rõ ràng để người dùng hiểu ứng dụng đã được đăng ký, đã tích hợp năng lực nào và còn bước nào cần thực hiện.

Có thể dùng một mô hình trưởng thành đơn giản để trao đổi tiến độ:

| Mức | Trạng thái | Ví dụ năng lực |
|---|---|---|
| 1. Được ghi nhận | Có hồ sơ và chủ sở hữu | Catalog, tài liệu, phân loại dữ liệu, phụ thuộc |
| 2. Có thể quan sát | Có dữ liệu vận hành cơ bản | Health check, log, metric, cảnh báo |
| 3. Có quy trình chuẩn | Một phần build hoặc release theo chuẩn | Pipeline, kiểm tra chất lượng, quản lý artifact |
| 4. Tự phục vụ | Nhóm có thể tự thực hiện các tác vụ được phép | Cấp môi trường, triển khai, quản lý cấu hình |
| 5. Được cải tiến liên tục | Có mục tiêu và dữ liệu để cải tiến | SLO, theo dõi thay đổi, tối ưu chi phí và trải nghiệm |

Mô hình này là công cụ định hướng, không phải thang điểm bắt buộc áp dụng giống nhau cho mọi ứng dụng. Một hệ thống quan trọng có thể cần ưu tiên khả năng quan sát và phục hồi trước khi tự động hóa triển khai. Một dịch vụ mới có thể đạt mức tự phục vụ sớm hơn vì các thành phần được tạo theo chuẩn từ đầu.

## 7. Ví dụ: hai nhóm yêu cầu cùng một năng lực triển khai

Giả sử đội nền tảng cung cấp pipeline triển khai chuẩn.

**Nhóm A đang xây dựng dịch vụ mới.** Nhóm muốn tạo một API nội bộ, triển khai lên môi trường phát triển và kiểm thử, sau đó đưa vào sản xuất theo quy trình phê duyệt của tổ chức. Đội nền tảng có thể cung cấp template repository, pipeline build và test, kiểm tra bảo mật, quản lý artifact, cấu hình môi trường và hướng dẫn rollback. Nhóm cần khai báo chủ sở hữu, phân loại dữ liệu và mức độ quan trọng trước khi khởi tạo.

**Nhóm B đang vận hành ứng dụng lâu năm.** Ứng dụng có pipeline riêng, cơ sở dữ liệu quan trọng và lịch triển khai ngoài giờ làm việc. Nhóm muốn có kết quả kiểm tra bảo mật và theo dõi trạng thái phát hành tập trung, nhưng chưa thể thay đổi cách triển khai trong quý hiện tại. Đội nền tảng có thể tích hợp bước kiểm tra vào pipeline hiện tại, đưa metadata vào catalog và hiển thị trạng thái phát hành. Sau khi xác minh tính tương thích và khả năng rollback, hai bên mới thử chuyển một môi trường sang pipeline chuẩn.

Hai nhóm cùng quan tâm đến triển khai, nhưng giải pháp ban đầu khác nhau. Với nhóm A, giá trị đến từ việc sử dụng đường chuẩn ngay khi bắt đầu. Với nhóm B, giá trị đến từ việc giảm công việc thủ công và tăng khả năng kiểm soát trong giới hạn vận hành hiện tại.

## 8. Ưu tiên theo giá trị, rủi ro và khả năng tiếp nhận thay đổi

Khi có nhiều yêu cầu, đội nền tảng nên đánh giá ít nhất bốn yếu tố:

- **Giá trị đối với người dùng:** tác vụ xảy ra thường xuyên đến đâu, ảnh hưởng bao nhiêu nhóm và mức cản trở hiện tại lớn thế nào?
- **Rủi ro:** thay đổi có thể ảnh hưởng dữ liệu, tính sẵn sàng, bảo mật hoặc cam kết nghiệp vụ đến mức nào?
- **Khả năng tái sử dụng:** giải pháp có thể phục vụ nhiều dịch vụ hoặc chỉ dành riêng cho một hệ thống?
- **Khả năng tiếp nhận:** nhóm phát triển có đủ thời gian, quyền hạn và năng lực để áp dụng thay đổi không?

Một template mới có thể tạo giá trị lớn nếu nhiều nhóm chuẩn bị xây dựng cùng loại dịch vụ. Một tích hợp pipeline nhỏ cũng có thể rất quan trọng nếu nó loại bỏ bước thủ công dễ gây lỗi trong một ứng dụng trọng yếu. Ưu tiên nên dựa trên bằng chứng về kết quả và rủi ro, không chỉ dựa trên độ mới của công nghệ.

Với ứng dụng hiện hữu, nên chia thay đổi thành các bước có thể kiểm chứng. Mỗi bước cần xác định phạm vi, người chịu trách nhiệm, điều kiện thành công, cách quay lại trạng thái trước và thời điểm đánh giá. Không nên chuyển đồng loạt nhiều hệ thống quan trọng nếu đội nền tảng chưa có bằng chứng rằng quy trình mới tương thích và có thể vận hành ổn định.

## 9. Đo kết quả riêng cho từng hành trình

Một bộ chỉ số chung có thể cho biết sức khỏe tổng thể của IDP, nhưng cần thêm chỉ số theo từng hành trình để hiểu giá trị ở từng nhóm.

| Hành trình | Chỉ số phù hợp | Cách diễn giải |
|---|---|---|
| Tạo dịch vụ mới | Thời gian đến lần triển khai đầu tiên; tỷ lệ khởi tạo thành công; tỷ lệ dùng template | Người dùng có bắt đầu và triển khai nhanh hơn không? |
| Onboard ứng dụng hiện hữu | Thời gian hoàn tất hồ sơ; tỷ lệ xác định được chủ sở hữu và phụ thuộc; tỷ lệ ứng dụng có quan sát | Nền tảng có giúp hiểu và quản lý hiện trạng tốt hơn không? |
| Tích hợp pipeline | Tỷ lệ pipeline đạt chuẩn; tỷ lệ phát hành thành công; số thao tác thủ công | Quy trình có nhất quán và ít lỗi hơn không? |
| Hiện đại hóa | Tỷ lệ nâng cấp thành công; số ứng dụng còn dùng thành phần hết hỗ trợ; số sự cố liên quan chuyển đổi | Rủi ro kỹ thuật có giảm theo lộ trình không? |
| Trải nghiệm chung | Điểm nỗ lực sau tác vụ; số yêu cầu hỗ trợ lặp lại; mức sử dụng năng lực | Người dùng có dễ hoàn thành công việc và tự giải quyết vấn đề hơn không? |

Cần xác định mẫu số và phạm vi đo. Ví dụ, tỷ lệ ứng dụng có quan sát nên tính trên nhóm ứng dụng đã được xác định là đủ điều kiện, đồng thời công khai tiêu chí đủ điều kiện. Thời gian onboarding cũng cần tách thời gian đội nền tảng xử lý khỏi thời gian nhóm ứng dụng chờ cung cấp thông tin hoặc phê duyệt.

Đối với ứng dụng quan trọng, không nên xem tốc độ chuyển đổi là kết quả duy nhất. Cần theo dõi thêm sự cố, thời gian khôi phục, lỗi triển khai, mức độ đáp ứng SLO và các vi phạm chính sách. Một thay đổi chỉ tạo giá trị khi cải thiện khả năng làm việc mà vẫn duy trì mức kiểm soát và độ tin cậy cần thiết.

## 10. Những sai lầm thường gặp khi khám phá nhu cầu

**Áp một template cho mọi dịch vụ.** Các dịch vụ khác nhau về giao thức, dữ liệu, runtime và mức độ quan trọng. Template chung nên cung cấp nền tảng tối thiểu; những lựa chọn khác biệt cần được mô hình hóa và giải thích.

**Yêu cầu ứng dụng cũ viết lại trước khi được hỗ trợ.** Việc viết lại có chi phí và rủi ro lớn. Đội nền tảng nên tìm các năng lực có thể tích hợp từng phần, đồng thời lập lộ trình hiện đại hóa khi có lý do rõ ràng.

**Chỉ hỏi người quản lý mà không quan sát người thực hiện.** Người quản lý có thể mô tả mục tiêu, nhưng lập trình viên và người vận hành hiểu các bước thực tế, lỗi và thao tác lặp lại. Cần kết hợp nhiều góc nhìn.

**Đánh giá mức sẵn sàng chỉ bằng công nghệ.** Một ứng dụng dùng runtime hiện đại vẫn có thể có phụ thuộc khó thay đổi hoặc quy trình phê duyệt đặc thù. Cần xem cả kiến trúc, dữ liệu, vận hành, quyền hạn và nghiệp vụ.

**Đo số lượng tích hợp thay cho kết quả.** Số pipeline đã kết nối hoặc số ứng dụng có mặt trong catalog là đầu ra. Cần đo xem nhóm có giảm thời gian chờ, giảm thao tác thủ công, tăng khả năng quan sát hoặc giảm rủi ro hay không.

**Không quản lý ngoại lệ.** Ngoại lệ không có chủ sở hữu và thời hạn xem xét sẽ trở thành quy trình riêng khó duy trì. Mỗi ngoại lệ cần lý do, phạm vi, kiểm soát bù và kế hoạch xử lý.

## 11. Kết quả cần có sau một vòng khám phá

Trước khi đưa một nhóm vào lộ trình IDP, đội nền tảng nên có một bản ghi nhu cầu ngắn gọn, đủ để các bên thống nhất:

- Loại hành trình: tạo dịch vụ mới, onboard ứng dụng hiện hữu, tích hợp năng lực hay hiện đại hóa.
- Người dùng, chủ sở hữu dịch vụ và người chịu trách nhiệm vận hành.
- Công việc cần hoàn thành và vấn đề đang cản trở.
- Hiện trạng kiến trúc, môi trường, pipeline, dữ liệu và phụ thuộc liên quan.
- Yêu cầu về bảo mật, tuân thủ, độ tin cậy và khả năng phục hồi.
- Những ràng buộc không thể thay đổi ngay và các ngoại lệ cần quản lý.
- Lộ trình đề xuất, phạm vi thử nghiệm, tiêu chí thành công và cách quay lại khi có sự cố.

Sơ đồ sau thể hiện cách đưa nhu cầu vào lộ trình phù hợp:

~~~mermaid
flowchart TD
    A[Khám phá dịch vụ và công việc cần hoàn thành] --> B{Trạng thái vòng đời}
    B -->|Dịch vụ mới| C[Chọn golden path và template]
    B -->|Ứng dụng đang vận hành| D[Kiểm kê hiện trạng và phụ thuộc]
    C --> E[Thiết lập pipeline, bảo mật và quan sát]
    D --> F[Chọn năng lực có thể tích hợp từng phần]
    F --> G[Thử nghiệm và xác minh khả năng rollback]
    E --> H[Đo kết quả hành trình]
    G --> H
    H --> I[Phản hồi và cải tiến lộ trình IDP]
~~~

Khi khám phá nhu cầu theo cách này, đội nền tảng có thể xây dựng những lộ trình phù hợp với trạng thái thực tế của dịch vụ. Dịch vụ mới nhận được con đường khởi tạo có hướng dẫn và tiêu chuẩn ngay từ đầu; ứng dụng đang vận hành có cách tiếp cận tôn trọng dữ liệu, phụ thuộc và cam kết hiện hữu. Cả hai nhóm đều có thể tiếp cận năng lực của IDP theo từng bước, với kết quả và trách nhiệm được xác định rõ ràng.

