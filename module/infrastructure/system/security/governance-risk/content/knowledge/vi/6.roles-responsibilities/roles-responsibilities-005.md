# System owner

System owner (chủ sở hữu hệ thống) là người được tổ chức giao trách nhiệm giải trình đối với một hệ thống thông tin trong phạm vi đã xác định. Người này bảo đảm hệ thống có mục tiêu sử dụng rõ ràng, có chủ sở hữu và nguồn lực phù hợp, đáp ứng yêu cầu an toàn thông tin, được vận hành có kiểm soát và được xử lý rủi ro theo thẩm quyền.

Trong module **SECURITY_GOVERNANCE_RISK**, vai trò System owner kết nối quản trị với hoạt động kỹ thuật và nghiệp vụ. Chủ sở hữu hệ thống cần hiểu hệ thống phục vụ quy trình nào, xử lý tài sản và dữ liệu gì, phụ thuộc vào ai, có thể gây tác động gì khi xảy ra sự cố và bằng chứng nào chứng minh các biện pháp bảo vệ đang hoạt động.

System owner không nhất thiết là người trực tiếp cấu hình máy chủ, quản trị cơ sở dữ liệu hay xử lý mọi cảnh báo. Trách nhiệm chính là bảo đảm các công việc đó được giao đúng người, có tiêu chí, được giám sát và có quyết định khi rủi ro vượt giới hạn.

## 1. System owner trong cơ cấu governance

Một hệ thống thông tin thường liên quan đến nhiều đơn vị: nghiệp vụ sử dụng hệ thống, công nghệ thông tin vận hành hạ tầng, an toàn thông tin đặt yêu cầu bảo vệ, quản lý dữ liệu xác định cách sử dụng dữ liệu, nhà cung cấp hỗ trợ nền tảng và lãnh đạo phê duyệt rủi ro. Nếu không có một đầu mối chịu trách nhiệm giải trình tổng thể, các quyết định dễ bị chia cắt.

System owner là đầu mối chịu trách nhiệm bảo đảm hệ thống được quản lý xuyên suốt vòng đời. Vai trò này thường bao gồm:

- Xác định mục đích, phạm vi và mức độ quan trọng của hệ thống.
- Bảo đảm có yêu cầu nghiệp vụ, yêu cầu an toàn thông tin và yêu cầu tuân thủ phù hợp.
- Phân công các hoạt động thiết kế, phát triển, vận hành, bảo trì và giám sát.
- Bảo đảm rủi ro của hệ thống được nhận diện, đánh giá, xử lý và báo cáo.
- Theo dõi việc thực hiện kiểm soát và yêu cầu khắc phục khi phát hiện vấn đề.
- Đưa ra hoặc trình cấp có thẩm quyền các quyết định liên quan đến ngoại lệ, rủi ro còn lại và thay đổi lớn.
- Bảo đảm hồ sơ, tài liệu và bằng chứng của hệ thống có thể truy xuất.

System owner chịu trách nhiệm giải trình về kết quả quản lý hệ thống, kể cả khi nhiều công việc được giao cho nhóm kỹ thuật hoặc nhà cung cấp. Việc ủy quyền thực hiện không tự động chuyển toàn bộ trách nhiệm giải trình.

## 2. Phân biệt System owner với các vai trò liên quan

Tên gọi các vai trò có thể khác nhau giữa tổ chức. Điều quan trọng là xác định rõ trách nhiệm, quyền quyết định và mối quan hệ phối hợp, tránh dùng một chức danh để thay thế cho mọi trách nhiệm.

| Vai trò | Trọng tâm trách nhiệm | Quan hệ với System owner |
|---|---|---|
| System owner | Trách nhiệm giải trình tổng thể đối với hệ thống trong phạm vi được giao | Điều phối các quyết định và bảo đảm hệ thống được quản lý xuyên suốt vòng đời |
| Service owner | Chất lượng, kết quả và mức dịch vụ mà người dùng hoặc khách hàng nhận được | Có thể cùng một người; nếu khác nhau cần thống nhất yêu cầu dịch vụ và ưu tiên |
| Business owner hoặc process owner | Mục tiêu nghiệp vụ và quy trình được hệ thống hỗ trợ | Xác định nhu cầu, tác động nghiệp vụ và mức gián đoạn có thể chấp nhận |
| Data owner | Quyết định về dữ liệu, mục đích sử dụng, phân loại và quyền truy cập theo chính sách | Cung cấp yêu cầu bảo vệ dữ liệu được xử lý trong hệ thống |
| Asset owner | Quản lý một tài sản cụ thể và yêu cầu bảo vệ tài sản đó | Phối hợp khi hệ thống sử dụng tài sản thuộc quyền quản lý của đơn vị khác |
| Risk owner | Chịu trách nhiệm theo dõi và xử lý một rủi ro cụ thể, đề xuất chấp nhận theo thẩm quyền | Có thể là System owner nếu được giao; không mặc nhiên đồng nhất |
| Control owner | Thiết kế, vận hành và cung cấp bằng chứng cho một biện pháp kiểm soát | Báo cáo trạng thái và hiệu quả kiểm soát cho System owner |
| System administrator | Thực hiện cấu hình, quản trị tài khoản, bản vá, sao lưu và tác vụ kỹ thuật | Thực hiện công việc vận hành theo quy trình và phạm vi quyền được phê duyệt |
| CISO hoặc bộ phận an toàn thông tin | Thiết lập định hướng, tiêu chuẩn, tư vấn và giám sát an toàn thông tin | Hướng dẫn, thẩm định và báo cáo độc lập theo cơ cấu tổ chức |

Ví dụ, với hệ thống quản lý nhân sự, giám đốc nhân sự có thể là Business owner vì chịu trách nhiệm về quy trình nhân sự; một lãnh đạo công nghệ có thể là System owner; bộ phận nhân sự hoặc người được chỉ định là Data owner; nhóm hạ tầng là System administrator. Một người có thể kiêm nhiều vai trò trong tổ chức nhỏ, nhưng hồ sơ phải thể hiện rõ người đó đang thực hiện trách nhiệm nào và theo thẩm quyền nào.

Không nên mặc định người quản trị kỹ thuật là chủ sở hữu hệ thống. Người quản trị có thể biết cách cấu hình hệ thống nhưng không có thẩm quyền quyết định mức gián đoạn nghiệp vụ, mục đích xử lý dữ liệu hoặc chấp nhận rủi ro ảnh hưởng đến tổ chức.

## 3. Xác định và giao quyền cho System owner

Tổ chức cần chỉ định System owner bằng cơ chế có thể kiểm chứng, chẳng hạn quyết định phân công, danh mục hệ thống hoặc quy định trách nhiệm. Việc chỉ định nên dựa trên khả năng chịu trách nhiệm và quyền điều phối, không chỉ dựa vào vị trí kỹ thuật gần hệ thống nhất.

Người được giao vai trò cần có:

- Hiểu biết đủ về mục tiêu nghiệp vụ và cách hệ thống hỗ trợ quy trình.
- Khả năng phối hợp với các đơn vị nghiệp vụ, công nghệ, an toàn thông tin và nhà cung cấp.
- Quyền yêu cầu thông tin, nguồn lực và hành động khắc phục trong phạm vi được giao.
- Khả năng đưa ra quyết định vận hành hoặc trình cấp có thẩm quyền khi cần.
- Thời gian và nguồn lực để theo dõi hệ thống trong suốt vòng đời.

Văn bản giao trách nhiệm nên nêu tối thiểu:

1. Tên hệ thống và phạm vi trách nhiệm.
2. Người giữ vai trò chính và người thay thế khi vắng mặt.
3. Mục tiêu hoặc dịch vụ hệ thống hỗ trợ.
4. Quyền quyết định và giới hạn thẩm quyền.
5. Các đơn vị phối hợp và đầu mối báo cáo.
6. Nghĩa vụ rà soát, báo cáo và bàn giao khi thay đổi nhân sự.

Nếu một hệ thống phục vụ nhiều đơn vị, tổ chức cần xác định một System owner chịu trách nhiệm tổng thể và quy định cách các đơn vị cùng tham gia quyết định. Có thể bổ nhiệm các đầu mối thành phần hoặc chủ sở hữu ứng dụng, dữ liệu, hạ tầng; tuy nhiên, ranh giới giữa các vai trò phải rõ để không bỏ trống trách nhiệm.

## 4. Nắm phạm vi, mục tiêu và mức độ quan trọng của hệ thống

System owner cần duy trì mô tả hệ thống đủ rõ để các bên biết đối tượng đang được quản lý. Hồ sơ phạm vi nên bao gồm:

- Tên, mã định danh, mục đích và chức năng chính.
- Đơn vị sử dụng, nhóm người dùng và quy trình nghiệp vụ được hỗ trợ.
- Chủ sở hữu, người vận hành và các đầu mối hỗ trợ.
- Thành phần ứng dụng, hạ tầng, mạng, thiết bị, giao diện và môi trường triển khai.
- Loại dữ liệu được thu thập, xử lý, lưu trữ hoặc truyền đi.
- Các hệ thống nội bộ, dịch vụ đám mây và nhà cung cấp có liên quan.
- Địa điểm vận hành hoặc xử lý dữ liệu khi có ý nghĩa đối với rủi ro.
- Các giả định, giới hạn và thành phần nằm ngoài phạm vi.

Mức độ quan trọng cần được xác định dựa trên tác động nếu hệ thống mất tính bí mật, toàn vẹn hoặc sẵn sàng. Có thể xem xét thêm tác động tài chính, pháp lý, quyền riêng tư, an toàn con người, uy tín và khả năng duy trì hoạt động.

Một hệ thống hỗ trợ quy trình cốt lõi hoặc xử lý dữ liệu nhạy cảm có thể cần mức bảo vệ và giám sát cao hơn một hệ thống phụ trợ ít ảnh hưởng. System owner phối hợp với Business owner, Data owner và bộ phận an toàn thông tin để thống nhất phân loại theo tiêu chí của tổ chức.

Phạm vi và mức độ quan trọng cần được xem xét lại khi hệ thống thay đổi đáng kể, chẳng hạn bổ sung nhóm người dùng, kết nối dữ liệu mới, chuyển lên đám mây, thay đổi nhà cung cấp hoặc mở rộng sang quy trình khác.

## 5. Chuyển yêu cầu nghiệp vụ thành yêu cầu an toàn thông tin

System owner bảo đảm yêu cầu bảo vệ được xác định trước khi hệ thống được phát triển, mua sắm hoặc thay đổi. Yêu cầu cần xuất phát từ mục tiêu nghiệp vụ, loại dữ liệu, bối cảnh đe dọa, nghĩa vụ và khẩu vị rủi ro của tổ chức.

Các nhóm yêu cầu thường gồm:

| Nhóm yêu cầu | Câu hỏi cần làm rõ | Ví dụ |
|---|---|---|
| Định danh và xác thực | Ai được truy cập và cần chứng minh danh tính như thế nào? | Xác thực đa yếu tố cho tài khoản quản trị và truy cập từ xa |
| Phân quyền | Người dùng được làm gì và ai phê duyệt quyền? | Quyền theo vai trò, nguyên tắc đặc quyền tối thiểu |
| Bảo vệ dữ liệu | Dữ liệu được phân loại, mã hóa và lưu giữ ra sao? | Mã hóa dữ liệu nhạy cảm khi truyền và khi lưu |
| Nhật ký và giám sát | Sự kiện nào phải được ghi nhận và ai theo dõi? | Ghi nhật ký đăng nhập, thay đổi quyền và thao tác quản trị |
| Quản lý cấu hình và lỗ hổng | Cấu hình chuẩn, bản vá và điểm yếu được xử lý thế nào? | Rà soát cấu hình định kỳ, ưu tiên bản vá theo mức độ rủi ro |
| Sao lưu và khôi phục | Dữ liệu và dịch vụ cần phục hồi trong thời gian nào? | Xác định mục tiêu thời gian phục hồi và điểm phục hồi |
| Ứng phó sự cố | Ai nhận cảnh báo, quyết định cô lập và phối hợp điều tra? | Đầu mối trực, quy trình báo cáo và bảo toàn bằng chứng |
| Nhà cung cấp | Bên ngoài có thể truy cập hoặc ảnh hưởng đến hệ thống ra sao? | Phê duyệt truy cập hỗ trợ, giám sát nhà thầu phụ |
| Quyền riêng tư và tuân thủ | Hệ thống có yêu cầu về dữ liệu cá nhân, lưu trữ hoặc thông báo nào? | Giới hạn mục đích sử dụng, thời hạn lưu giữ và kiểm soát truy cập |

Yêu cầu cần có cách kiểm tra được. Chẳng hạn, “hệ thống phải an toàn” chưa đủ rõ; “tài khoản quản trị phải dùng xác thực đa yếu tố, được cấp theo phê duyệt và rà soát định kỳ” có thể chuyển thành tiêu chí kiểm tra và bằng chứng.

System owner phối hợp với chuyên gia để xác định giải pháp kỹ thuật. Người giữ vai trò này không cần tự thiết kế mọi cơ chế, nhưng cần bảo đảm yêu cầu được chuyển thành nhiệm vụ, có người chịu trách nhiệm, thời hạn và cách xác minh.

## 6. Quản lý rủi ro và quyết định về hệ thống

System owner cần bảo đảm rủi ro gắn với hệ thống được ghi nhận và có người chịu trách nhiệm. Quá trình thường gồm:

1. Nhận diện kịch bản có thể ảnh hưởng đến hệ thống và mục tiêu nghiệp vụ.
2. Phân tích khả năng xảy ra, tác động và kiểm soát đang vận hành.
3. So sánh kết quả với tiêu chí và khẩu vị rủi ro.
4. Chọn cách xử lý: tránh, giảm thiểu, chia sẻ hoặc chấp nhận.
5. Giao người thực hiện, thời hạn, nguồn lực và bằng chứng cần có.
6. Đánh giá rủi ro còn lại và theo dõi sau xử lý.

Ví dụ, một ứng dụng cũ không còn được nhà sản xuất hỗ trợ có thể chứa lỗ hổng chưa có bản vá. System owner cần phối hợp với nhóm kỹ thuật xác định mức phơi lộ, dữ liệu bị ảnh hưởng, khả năng khai thác và phương án nâng cấp hoặc thay thế. Nếu chưa thể nâng cấp ngay, cần có biện pháp giảm thiểu tạm thời, thời hạn xử lý, người chịu trách nhiệm và kế hoạch theo dõi.

System owner có thể đề xuất chấp nhận rủi ro hoặc phê duyệt trong giới hạn được ủy quyền. Việc chấp nhận phải do đúng cấp có thẩm quyền thực hiện và cần lưu lại phạm vi, căn cứ, mức rủi ro, thời hạn, điều kiện rà soát và người phê duyệt. Một cuộc trao đổi miệng hoặc việc không phản hồi không được xem là quyết định chấp nhận hợp lệ.

Rủi ro còn lại cần được đánh giá sau khi kiểm tra biện pháp kiểm soát. Không nên chỉ dựa vào kế hoạch dự kiến hoặc việc công cụ đã được mua để kết luận rủi ro đã giảm.

## 7. Quản lý truy cập và thay đổi cấu hình

System owner bảo đảm quyền truy cập phù hợp với mục đích công việc và được kiểm soát trong toàn bộ vòng đời tài khoản. Quy trình quản lý truy cập nên xác định:

- Ai có thể đề nghị cấp quyền và ai phê duyệt.
- Cách xác định vai trò và mức quyền cần thiết.
- Điều kiện cấp quyền đặc quyền hoặc truy cập từ bên ngoài.
- Cách xác thực, quản lý thông tin đăng nhập và bảo vệ tài khoản dịch vụ.
- Tần suất rà soát quyền và cách xử lý quyền không còn cần thiết.
- Thời hạn thu hồi quyền khi nhân sự chuyển vị trí hoặc rời tổ chức.
- Cách ghi nhận và kiểm tra các thao tác quản trị quan trọng.

System administrator thực hiện cấp hoặc thay đổi quyền theo phê duyệt. System owner theo dõi việc rà soát và xử lý các trường hợp ngoại lệ, quyền dư thừa hoặc tài khoản không rõ chủ sở hữu. Với hệ thống nhạy cảm, việc người phê duyệt quyền cũng là người trực tiếp thực hiện có thể tạo xung đột nhiệm vụ; tổ chức nên áp dụng phân tách trách nhiệm phù hợp.

Thay đổi hệ thống cần được quản lý có kiểm soát. Mỗi thay đổi quan trọng nên có mục đích, đánh giá tác động, đánh giá rủi ro, người phê duyệt, kế hoạch kiểm thử, phương án quay lui và bằng chứng sau triển khai. Thay đổi khẩn cấp vẫn cần được ghi nhận và rà soát sau khi thực hiện.

Các thay đổi có thể ảnh hưởng đến bảo mật gồm:

- Nâng cấp phiên bản, thay đổi cấu hình hoặc kiến trúc.
- Thêm tích hợp, API, kết nối mạng hoặc nguồn dữ liệu.
- Cấp quyền mới cho người dùng, tài khoản dịch vụ hoặc nhà cung cấp.
- Chuyển môi trường, trung tâm dữ liệu hoặc nền tảng đám mây.
- Thay đổi cơ chế xác thực, mã hóa, sao lưu hoặc giám sát.
- Thay đổi mục đích sử dụng hoặc mở rộng nhóm người dùng.

System owner cần bảo đảm các thay đổi làm thay đổi phạm vi hoặc mức rủi ro được đưa vào hồ sơ hệ thống và đánh giá lại khi cần.

## 8. Giám sát vận hành, sự cố và tính liên tục

Trong giai đoạn vận hành, System owner theo dõi hệ thống có đáp ứng mục tiêu dịch vụ và yêu cầu an toàn thông tin hay không. Việc giám sát có thể do các nhóm chuyên trách thực hiện, nhưng System owner cần nhận báo cáo có ý nghĩa và thúc đẩy quyết định khi phát hiện vấn đề.

Các nội dung cần theo dõi gồm:

- Tính sẵn sàng, hiệu năng và các sự cố ảnh hưởng đến người dùng.
- Cảnh báo an toàn thông tin, hoạt động bất thường và truy cập đặc quyền.
- Lỗ hổng, bản vá, cấu hình sai và phát hiện kiểm thử.
- Trạng thái sao lưu, kết quả thử khôi phục và khả năng duy trì dịch vụ.
- Tình trạng tài khoản, quyền truy cập và các kết nối bên ngoài.
- Vấn đề của nhà cung cấp, vi phạm mức dịch vụ và thay đổi phụ thuộc.
- Hành động khắc phục quá hạn và rủi ro còn lại chưa được giải quyết.

Khi có sự cố, System owner phối hợp với nhóm ứng phó để xác định tác động đến hệ thống và nghiệp vụ, hỗ trợ quyết định ưu tiên phục hồi, thông báo cho các bên liên quan và bảo đảm hành động khắc phục được theo dõi. Nhóm ứng phó sự cố có thể chỉ huy xử lý kỹ thuật theo quy trình; System owner cung cấp bối cảnh nghiệp vụ và thực hiện quyết định trong phạm vi thẩm quyền.

Với hệ thống quan trọng, System owner cần bảo đảm có kế hoạch liên tục và khôi phục phù hợp. Hai chỉ tiêu thường gặp là:

- **RTO (Recovery Time Objective):** thời gian mục tiêu để khôi phục dịch vụ sau gián đoạn.
- **RPO (Recovery Point Objective):** mức mất dữ liệu tối đa có thể chấp nhận, thể hiện qua khoảng thời gian dữ liệu có thể bị mất.

RTO và RPO cần được thống nhất với chủ sở hữu nghiệp vụ dựa trên tác động và khả năng thực tế. Kế hoạch chỉ đáng tin khi được kiểm thử, phát hiện được ghi nhận và vấn đề sau kiểm thử có người xử lý.

## 9. Làm việc với nhà cung cấp và mô hình trách nhiệm chia sẻ

Hệ thống có thể sử dụng phần mềm, hạ tầng, dịch vụ lưu trữ hoặc hỗ trợ từ nhà cung cấp bên ngoài. System owner cần hiểu dịch vụ nào phụ thuộc vào nhà cung cấp, dữ liệu nào được chia sẻ, quyền truy cập nào được cấp và cách nhà cung cấp xử lý sự cố.

Các trách nhiệm cần được làm rõ:

- Phạm vi dịch vụ, thành phần do nhà cung cấp vận hành và thành phần tổ chức tự quản lý.
- Cách cấp, giám sát và thu hồi quyền truy cập hỗ trợ.
- Yêu cầu bảo vệ dữ liệu, vị trí xử lý và sử dụng nhà thầu phụ.
- Cách thông báo sự cố, phối hợp điều tra và cung cấp bằng chứng.
- Cam kết về tính sẵn sàng, sao lưu, khôi phục và hỗ trợ chuyển đổi.
- Cách xử lý dữ liệu, tài khoản và kết nối khi kết thúc hợp đồng.

Với dịch vụ đám mây, trách nhiệm thường được chia sẻ giữa nhà cung cấp và khách hàng, nhưng ranh giới thay đổi theo mô hình IaaS, PaaS hoặc SaaS. System owner cần làm rõ những kiểm soát mà nhà cung cấp chịu trách nhiệm và những cấu hình, danh tính, dữ liệu hoặc ứng dụng mà tổ chức vẫn phải quản lý. Không nên giả định rằng sử dụng dịch vụ được chứng nhận đồng nghĩa hệ thống của tổ chức tự động đáp ứng mọi yêu cầu.

## 10. Quản lý tài liệu và bằng chứng

System owner cần bảo đảm hồ sơ hệ thống đủ để người có trách nhiệm hiểu trạng thái, kiểm tra quyết định và truy xuất bằng chứng. Hồ sơ có thể gồm:

| Hồ sơ hoặc bằng chứng | Nội dung cần thể hiện |
|---|---|
| Hồ sơ hệ thống | Mục đích, phạm vi, chủ sở hữu, người dùng, thành phần và phụ thuộc |
| Phân loại hệ thống và dữ liệu | Mức độ quan trọng, loại dữ liệu và yêu cầu bảo vệ |
| Yêu cầu an toàn thông tin | Tiêu chí xác thực, phân quyền, bảo vệ dữ liệu, giám sát và khôi phục |
| Sơ đồ kiến trúc và luồng dữ liệu | Thành phần, kết nối, ranh giới tin cậy và luồng dữ liệu |
| Hồ sơ rủi ro | Kịch bản, đánh giá, biện pháp xử lý, rủi ro còn lại và quyết định |
| Hồ sơ truy cập | Yêu cầu, phê duyệt, rà soát và thu hồi quyền |
| Hồ sơ thay đổi | Đề xuất, đánh giá tác động, phê duyệt, kiểm thử và kết quả triển khai |
| Hồ sơ vận hành | Nhật ký, cảnh báo, sự cố, bản vá, sao lưu và kết quả khôi phục |
| Hồ sơ nhà cung cấp | Hợp đồng, thẩm định, trách nhiệm, phụ thuộc và bằng chứng |
| Hồ sơ rà soát | Biên bản, phát hiện, hành động khắc phục và quyết định của lãnh đạo |

Một bằng chứng tốt cần xác định nguồn, thời điểm, phạm vi, người tạo hoặc phê duyệt và mối liên hệ với yêu cầu được kiểm tra. Chẳng hạn, danh sách tài khoản tại một thời điểm có thể cho biết trạng thái quyền truy cập, nhưng để chứng minh việc rà soát quyền được thực hiện đúng chu kỳ, cần có cả yêu cầu rà soát, người xác nhận, kết quả và bằng chứng xử lý quyền không phù hợp.

Hồ sơ phải được bảo vệ khỏi truy cập hoặc sửa đổi trái phép và được lưu theo quy định của tổ chức. System owner cần biết nơi lưu hồ sơ chính thức và người có quyền cập nhật, tránh nhiều bản không đồng nhất.

## 11. Phối hợp và báo cáo theo thẩm quyền

System owner cần duy trì cơ chế phối hợp với các bên liên quan. Mỗi quyết định quan trọng phải đến đúng người có quyền và có đủ thông tin để cân nhắc.

| Hoạt động | System owner | Đơn vị phối hợp chính |
|---|---|---|
| Xác định phạm vi và mục tiêu hệ thống | Chịu trách nhiệm điều phối và xác nhận | Business owner, Service owner, kiến trúc sư |
| Phân loại dữ liệu | Bảo đảm yêu cầu được áp dụng vào hệ thống | Data owner, bộ phận quyền riêng tư |
| Xác định yêu cầu bảo mật | Bảo đảm yêu cầu được thống nhất và triển khai | An toàn thông tin, công nghệ thông tin |
| Vận hành và bảo trì | Theo dõi kết quả và xử lý vấn đề | System administrator, đội vận hành |
| Đánh giá rủi ro | Bảo đảm rủi ro có chủ sở hữu và kế hoạch | Risk owner, an toàn thông tin, nghiệp vụ |
| Phê duyệt thay đổi lớn | Quyết định hoặc trình cấp có thẩm quyền | Hội đồng thay đổi, nghiệp vụ, kỹ thuật |
| Ứng phó sự cố | Cung cấp bối cảnh, đánh giá tác động và phối hợp quyết định | Đội ứng phó sự cố, truyền thông, pháp chế |
| Rà soát độc lập | Cung cấp hồ sơ và theo dõi khắc phục | Kiểm toán nội bộ, bộ phận tuân thủ |

Báo cáo định kỳ cho lãnh đạo nên tập trung vào:

- Trạng thái hệ thống và mức độ đáp ứng mục tiêu.
- Các rủi ro trọng yếu, xu hướng và rủi ro còn lại.
- Sự cố, điểm yếu và phát hiện chưa được khắc phục.
- Thay đổi quan trọng và phụ thuộc nhà cung cấp.
- Tình trạng kiểm soát, sao lưu, khôi phục và truy cập.
- Nguồn lực hoặc quyết định cần lãnh đạo hỗ trợ.

Khi báo cáo một vấn đề, nên trình bày tác động, khả năng xảy ra, phương án, chi phí hoặc thời hạn, người chịu trách nhiệm và quyết định cần đưa ra. Điều này giúp lãnh đạo cân nhắc dựa trên rủi ro và mục tiêu thay vì chỉ nhận một danh sách cảnh báo kỹ thuật.

## 12. Ví dụ thực hành: System owner của hệ thống quản lý học vụ

Một trường đại học sử dụng hệ thống quản lý học vụ để đăng ký học phần, lưu kết quả học tập và quản lý hồ sơ sinh viên. Hệ thống được vận hành trên hạ tầng đám mây; nhà cung cấp hỗ trợ kỹ thuật; giảng viên, phòng đào tạo và sinh viên có các quyền sử dụng khác nhau.

Giả sử lãnh đạo giao Giám đốc Công nghệ làm System owner. Người này chịu trách nhiệm giải trình về hệ thống và phối hợp với Trưởng phòng Đào tạo là Business owner, Data owner được chỉ định cho dữ liệu sinh viên, nhóm vận hành và bộ phận an toàn thông tin.

**Bước 1 — Xác định phạm vi:** System owner ghi nhận chức năng, người dùng, dữ liệu, ứng dụng, cơ sở dữ liệu, hạ tầng đám mây, kết nối định danh và dịch vụ hỗ trợ. Các thành phần nằm ngoài quyền kiểm soát trực tiếp vẫn được ghi vào sơ đồ phụ thuộc.

**Bước 2 — Xác định yêu cầu:** Business owner xác định thời gian đăng ký học và các kỳ cao điểm; Data owner xác định yêu cầu đối với dữ liệu sinh viên; an toàn thông tin đề xuất xác thực, phân quyền, mã hóa, ghi nhật ký và giám sát.

**Bước 3 — Đánh giá rủi ro:** Một kịch bản là tài khoản giảng viên bị chiếm quyền và bị sử dụng để sửa kết quả học tập. System owner bảo đảm rủi ro được đánh giá, xác định chủ sở hữu, biện pháp kiểm soát và thời hạn xử lý.

**Bước 4 — Tổ chức kiểm soát:** Nhóm vận hành triển khai xác thực phù hợp, giới hạn quyền, giám sát thao tác nhạy cảm và kiểm tra sao lưu. System owner theo dõi bằng chứng và yêu cầu xử lý phát hiện.

**Bước 5 — Quản lý thay đổi:** Khi tích hợp thêm ứng dụng di động, System owner yêu cầu đánh giá luồng dữ liệu, quyền truy cập, kiểm thử và phê duyệt trước khi triển khai.

**Bước 6 — Theo dõi và báo cáo:** System owner nhận báo cáo về sự cố, quyền truy cập, lỗ hổng, tính sẵn sàng và kết quả khôi phục; trình lãnh đạo quyết định khi rủi ro vượt thẩm quyền.

Nếu nhà cung cấp đám mây gặp sự cố, nhóm kỹ thuật xử lý khôi phục theo kế hoạch. System owner phối hợp với Business owner để ưu tiên dịch vụ, xác định tác động đến kỳ đăng ký học và cập nhật lãnh đạo về thời gian phục hồi dự kiến.

Ví dụ cho thấy System owner giữ trách nhiệm điều phối và giải trình, còn các đơn vị chuyên môn thực hiện công việc theo phạm vi được giao.

## 13. Những sai lầm thường gặp

- Chỉ định System owner theo chức danh kỹ thuật mà không xác định quyền quyết định và trách nhiệm.
- Coi System owner là người trực tiếp làm mọi công việc vận hành.
- Không xác định ranh giới giữa System owner, Service owner, Data owner và Risk owner.
- Không cập nhật hồ sơ khi hệ thống thay đổi kiến trúc, dữ liệu, người dùng hoặc nhà cung cấp.
- Để quyền truy cập đặc quyền tồn tại mà không có phê duyệt và rà soát.
- Chấp nhận rủi ro vượt thẩm quyền hoặc không ghi lại thời hạn và điều kiện rà soát.
- Chỉ theo dõi việc cài đặt công cụ mà không xác minh hiệu quả kiểm soát.
- Không thử khôi phục hoặc không theo dõi vấn đề phát hiện trong diễn tập.
- Không lưu bằng chứng vận hành, khiến tổ chức khó chứng minh kiểm soát trong kiểm toán.
- Cho rằng nhà cung cấp chịu toàn bộ trách nhiệm đối với hệ thống thuê ngoài.

## 14. Danh sách tự rà soát dành cho System owner

System owner có thể sử dụng các câu hỏi sau trong cuộc rà soát định kỳ:

| Câu hỏi | Bằng chứng gợi ý |
|---|---|
| Hệ thống có mục đích, phạm vi và chủ sở hữu được ghi nhận không? | Hồ sơ hệ thống và quyết định phân công |
| Dữ liệu và mức độ quan trọng đã được phân loại chưa? | Hồ sơ phân loại được Data owner xác nhận |
| Các yêu cầu an toàn thông tin có thể kiểm tra được không? | Tiêu chuẩn cấu hình, yêu cầu kiểm soát và tiêu chí nghiệm thu |
| Rủi ro trọng yếu có người chịu trách nhiệm và kế hoạch xử lý không? | Sổ đăng ký rủi ro và kế hoạch xử lý |
| Quyền truy cập có được phê duyệt, rà soát và thu hồi đúng lúc không? | Hồ sơ cấp quyền, rà soát và thu hồi |
| Thay đổi có được đánh giá tác động và phê duyệt không? | Hồ sơ quản lý thay đổi |
| Các kiểm soát có bằng chứng vận hành không? | Nhật ký, báo cáo giám sát và kết quả kiểm tra |
| Sao lưu và khôi phục có được kiểm thử không? | Kết quả diễn tập, biên bản kiểm thử và hành động khắc phục |
| Trách nhiệm nhà cung cấp có rõ ràng không? | Hợp đồng, đánh giá nhà cung cấp và hồ sơ truy cập |
| Các phát hiện và ngoại lệ có được theo dõi đến khi đóng không? | Danh sách hành động, người phụ trách và ngày hoàn tất |
| Lãnh đạo có nhận được báo cáo và quyết định cần thiết không? | Báo cáo định kỳ, biên bản và quyết định phê duyệt |

Nếu một câu trả lời là “chưa”, System owner cần xác định mức ảnh hưởng, người chịu trách nhiệm, thời hạn và cách xử lý. Những vấn đề vượt thẩm quyền cần được báo cáo kịp thời.

## 15. Tự kiểm tra kết quả học tập

Sau khi hoàn thành bài học, người học cần có khả năng:

1. Giải thích vai trò giải trình của System owner trong governance và quản lý rủi ro an toàn thông tin.
2. Phân biệt System owner với Service owner, Business owner, Data owner, Risk owner, Control owner và System administrator.
3. Xác định phạm vi, mục tiêu, dữ liệu, thành phần và phụ thuộc của một hệ thống.
4. Chuyển yêu cầu nghiệp vụ thành yêu cầu an toàn thông tin có thể kiểm tra.
5. Phối hợp nhận diện, đánh giá, xử lý và theo dõi rủi ro hệ thống.
6. Bảo đảm quyền truy cập, thay đổi, vận hành và ứng phó sự cố được quản lý theo trách nhiệm.
7. Xác định ranh giới trách nhiệm với nhà cung cấp và dịch vụ đám mây.
8. Duy trì hồ sơ, bằng chứng và báo cáo hỗ trợ quyết định quản lý.

Một System owner thực hiện tốt vai trò giúp tổ chức luôn biết hệ thống phục vụ mục tiêu nào, ai chịu trách nhiệm, rủi ro nào đang tồn tại, kiểm soát nào cần được duy trì và quyết định nào cần được đưa ra. Đây là nền tảng để hệ thống được vận hành có trách nhiệm, phù hợp với khẩu vị rủi ro và có bằng chứng phục vụ giám sát, kiểm toán.
