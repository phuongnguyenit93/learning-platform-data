# Control owner

## Control owner là ai?

Trong module `SECURITY_GOVERNANCE_RISK`, **control owner (chủ sở hữu kiểm soát)** là người được giao trách nhiệm bảo đảm một biện pháp kiểm soát an toàn thông tin được thiết kế phù hợp, triển khai, vận hành, theo dõi và cải thiện theo mục tiêu đã xác định. Người này chịu trách nhiệm về trạng thái và hiệu quả của kiểm soát trong phạm vi được giao, đồng thời cung cấp thông tin và bằng chứng để tổ chức đánh giá rủi ro còn lại.

Một kiểm soát có thể là quy trình phê duyệt quyền truy cập, cấu hình xác thực đa yếu tố, hoạt động sao lưu, giám sát log, rà soát nhà cung cấp hoặc quy trình thu hồi tài khoản. Control owner không nhất thiết tự thực hiện mọi thao tác. Họ có thể phân công công việc cho nhân viên vận hành hoặc nhóm kỹ thuật, nhưng vẫn phải bảo đảm có người thực hiện, có tiêu chí kiểm tra, có bằng chứng và có cách xử lý khi kiểm soát không đạt.

Ví dụ, với kiểm soát thu hồi quyền khi nhân viên nghỉ việc, bộ phận quản trị danh tính có thể là control owner. Nhân viên vận hành IAM thực hiện vô hiệu hóa tài khoản; bộ phận nhân sự cung cấp thông tin nghỉ việc; chủ sở hữu ứng dụng xác nhận tài khoản cục bộ hoặc quyền đặc thù; nhóm giám sát kiểm tra log. Control owner điều phối các bên, bảo đảm thời hạn và tiêu chí được đáp ứng, theo dõi ngoại lệ và báo cáo kết quả.

## 1. Phân biệt control owner với các vai trò liên quan

Các vai trò quản trị thường phối hợp trên cùng một rủi ro nhưng chịu trách nhiệm cho những phần việc khác nhau. Nếu gộp tất cả vào một khái niệm “người phụ trách bảo mật”, tổ chức dễ bỏ sót người có quyền quyết định hoặc người chịu trách nhiệm về hoạt động hằng ngày.

| Vai trò | Trách nhiệm chính | Ví dụ trong kiểm soát thu hồi quyền |
|---|---|---|
| **Risk owner** (chủ sở hữu rủi ro) | Chịu trách nhiệm theo dõi rủi ro và quyết định phương án ứng phó hoặc chấp nhận rủi ro còn lại trong thẩm quyền | Lãnh đạo đơn vị sở hữu dịch vụ chịu trách nhiệm về rủi ro tài khoản người nghỉ việc còn hoạt động |
| **Control owner** (chủ sở hữu kiểm soát) | Bảo đảm kiểm soát được thiết kế, vận hành, giám sát và có bằng chứng phù hợp | Quản lý IAM chịu trách nhiệm về quy trình và hiệu quả thu hồi quyền |
| **Control operator** (người vận hành kiểm soát) | Thực hiện một hoặc nhiều bước cụ thể theo quy trình | Chuyên viên IAM vô hiệu hóa tài khoản và lưu kết quả |
| **Asset hoặc service owner** (chủ sở hữu tài sản/dịch vụ) | Chịu trách nhiệm về mục đích, giá trị, yêu cầu và rủi ro của tài sản hoặc dịch vụ | Chủ sở hữu ứng dụng xác định tài khoản nào có quyền vào ứng dụng và xác nhận quyền đặc thù |
| **Process owner** (chủ sở hữu quy trình) | Chịu trách nhiệm về quy trình nghiệp vụ đầu cuối, đầu vào, đầu ra và các điểm bàn giao | Quản lý quy trình nhân sự bảo đảm sự kiện nghỉ việc được ghi nhận và thông báo đúng lúc |
| **Risk hoặc security function** | Đưa ra phương pháp, tư vấn, theo dõi tổng thể và thách thức các đánh giá theo chức năng được giao | Bộ phận an toàn thông tin xây dựng yêu cầu tối thiểu và theo dõi rủi ro truy cập |
| **Assurance hoặc internal audit** | Đánh giá độc lập hoặc cung cấp mức đảm bảo theo phạm vi và điều lệ của mình | Kiểm toán kiểm tra mẫu hồ sơ và đánh giá thiết kế, vận hành kiểm soát |

Một người có thể đảm nhiệm nhiều vai trò trong tổ chức nhỏ, nhưng cần ghi rõ vai trò nào đang được thực hiện và thẩm quyền tương ứng. Ví dụ, control owner có thể đồng thời là process owner; điều đó không tự động trao cho họ quyền chấp nhận mọi rủi ro còn lại. Quyết định chấp nhận rủi ro phải thuộc đúng risk owner hoặc cấp được ủy quyền.

## 2. Control owner chịu trách nhiệm xuyên suốt vòng đời kiểm soát

Trách nhiệm của control owner bắt đầu từ lúc nhận diện nhu cầu kiểm soát và tiếp tục cho đến khi kiểm soát được thay đổi hoặc ngừng sử dụng. Các hoạt động chính gồm:

1. **Hiểu mục tiêu và rủi ro:** xác định rủi ro hoặc yêu cầu mà kiểm soát cần xử lý, tài sản và dữ liệu liên quan, mức rủi ro mục tiêu và giới hạn cần tuân thủ.
2. **Thiết kế kiểm soát:** xác định hoạt động, phạm vi, tần suất, điều kiện kích hoạt, tiêu chí đạt, vai trò thực hiện, nguồn lực và bằng chứng cần tạo.
3. **Triển khai và chuẩn bị:** bảo đảm quy trình, công cụ, cấu hình, hướng dẫn, quyền truy cập và nhân sự đã sẵn sàng trước khi đưa kiểm soát vào vận hành.
4. **Vận hành hoặc điều phối vận hành:** phân công người thực hiện, xử lý phụ thuộc và bảo đảm hoạt động diễn ra đúng thời điểm.
5. **Theo dõi và đánh giá:** kiểm tra việc thực hiện, chất lượng đầu ra, ngoại lệ, xu hướng và hiệu quả thiết kế cũng như vận hành.
6. **Xử lý sai lệch:** ghi nhận phát hiện, đánh giá tác động, triển khai biện pháp tạm thời, giao hành động khắc phục và chuyển cấp khi cần.
7. **Báo cáo và cung cấp bằng chứng:** duy trì hồ sơ có thể truy xuất, thông báo trạng thái, giới hạn và rủi ro còn lại cho các bên có thẩm quyền.
8. **Rà soát khi có thay đổi:** đánh giá lại kiểm soát khi hệ thống, dữ liệu, nhà cung cấp, mối đe dọa hoặc yêu cầu pháp lý thay đổi.
9. **Điều chỉnh hoặc ngừng kiểm soát:** đề xuất thay thế, hợp nhất hoặc loại bỏ khi kiểm soát không còn phù hợp, đồng thời đánh giá rủi ro phát sinh từ thay đổi.

Control owner không chỉ nhận một nhiệm vụ rồi chờ đến kỳ kiểm toán. Họ cần duy trì hiểu biết về trạng thái kiểm soát trong suốt thời gian kiểm soát được sử dụng.

## 3. Xác định mục tiêu và phạm vi kiểm soát

Một kiểm soát chỉ có thể được quản lý tốt khi mục tiêu và ranh giới của nó rõ ràng. Mục tiêu nên mô tả kết quả cần đạt, gắn với rủi ro hoặc yêu cầu cụ thể. Phạm vi cần cho biết hệ thống, dữ liệu, người dùng, đơn vị, môi trường và thời kỳ được bao phủ.

Ví dụ, câu “quản lý tài khoản đặc quyền” quá rộng để vận hành và kiểm tra. Mục tiêu cụ thể hơn có thể là: “Mọi tài khoản có quyền quản trị trên các hệ thống xử lý dữ liệu khách hàng phải được phê duyệt, gắn với một chủ thể chịu trách nhiệm, sử dụng xác thực phù hợp và được rà soát theo chu kỳ đã phê duyệt.”

Khi xác định phạm vi, control owner cần làm rõ:

- Những hệ thống, tenant, môi trường và loại tài khoản nào thuộc phạm vi?
- Tài khoản con người, tài khoản dịch vụ, tài khoản khẩn cấp và tài khoản của nhà cung cấp có được xử lý theo yêu cầu riêng không?
- Nguồn nào được dùng để xác định tổng thể tài khoản?
- Có tài khoản cục bộ hoặc quyền được cấp trực tiếp trong ứng dụng mà hệ thống IAM trung tâm không quản lý không?
- Ai có thể yêu cầu, phê duyệt, cấp, sửa đổi và thu hồi quyền?
- Có ngoại lệ hoặc hệ thống cũ chưa hỗ trợ cơ chế kiểm soát chuẩn không?

Phạm vi cần được đối chiếu với danh mục tài sản và quan hệ phụ thuộc. Nếu danh mục tài sản không đầy đủ, kiểm soát có thể hoạt động tốt trên những hệ thống đã biết nhưng bỏ sót tài khoản ở hệ thống khác. Control owner cần phối hợp với chủ sở hữu tài sản và các nhóm kỹ thuật để xác nhận tổng thể.

## 4. Thiết kế kiểm soát có thể thực hiện và kiểm chứng

Thiết kế kiểm soát cần cân bằng giữa mức giảm rủi ro, tính khả thi, chi phí và tác động đến hoạt động. Control owner nên làm rõ các yếu tố sau:

| Yếu tố thiết kế | Câu hỏi cần trả lời |
|---|---|
| Mục tiêu | Kiểm soát cần ngăn ngừa, phát hiện hoặc khắc phục điều gì? |
| Rủi ro | Kịch bản rủi ro nào được xử lý và rủi ro nào vẫn còn? |
| Phạm vi | Hệ thống, dữ liệu, tài khoản, giao dịch và đơn vị nào được bao phủ? |
| Loại kiểm soát | Kiểm soát phòng ngừa, phát hiện, khắc phục hay kết hợp? |
| Cách thực hiện | Hoạt động thủ công, tự động hay có cả hai? |
| Tần suất hoặc sự kiện | Liên tục, theo lịch hay khi có sự kiện như nghỉ việc hoặc thay đổi quyền? |
| Vai trò | Ai thực hiện, ai kiểm tra, ai phê duyệt và ai xử lý ngoại lệ? |
| Tiêu chí đạt | Điều kiện cụ thể nào chứng minh kiểm soát đã được thực hiện đúng? |
| Bằng chứng | Hồ sơ, log, kết quả cấu hình hoặc xác nhận nào được tạo và lưu? |
| Ngoại lệ | Trường hợp nào được phép ngoại lệ, ai phê duyệt và thời hạn ra sao? |
| Phụ thuộc | Kiểm soát cần dữ liệu, hệ thống, nhà cung cấp hoặc nhóm nào hỗ trợ? |
| Khả năng phục hồi | Nếu kiểm soát hoặc hệ thống hỗ trợ bị gián đoạn thì xử lý thế nào? |

Một thiết kế tốt phải có thể thực hiện lặp lại và kiểm tra được. Nếu quy trình nói “rà soát định kỳ” nhưng không nêu chu kỳ, tổng thể, người thực hiện và bằng chứng đầu ra, control owner khó chứng minh hoạt động đã diễn ra. Nếu tiêu chí đạt không rõ, các nhóm có thể đánh giá cùng một kết quả theo cách khác nhau.

### Phòng ngừa, phát hiện và khắc phục

- **Kiểm soát phòng ngừa (preventive):** giảm khả năng sự kiện xảy ra, ví dụ yêu cầu phê duyệt trước khi cấp quyền quản trị.
- **Kiểm soát phát hiện (detective):** nhận biết sự kiện hoặc sai lệch, ví dụ cảnh báo khi tài khoản đặc quyền đăng nhập ngoài khung thời gian cho phép.
- **Kiểm soát khắc phục (corrective):** giảm hậu quả hoặc khôi phục trạng thái an toàn, ví dụ vô hiệu hóa tài khoản bị xâm nhập và thu hồi token.

Một rủi ro quan trọng thường cần nhiều kiểm soát bổ trợ. Phê duyệt trước khi cấp quyền có thể phòng ngừa cấp sai, rà soát quyền giúp phát hiện quyền không còn phù hợp, còn quy trình thu hồi khẩn cấp giúp giảm tác động khi tài khoản bị xâm nhập. Control owner cần hiểu vai trò của kiểm soát mình phụ trách trong toàn bộ tập hợp kiểm soát.

## 5. Bảo đảm có quyền hạn, năng lực và nguồn lực

Giao trách nhiệm mà không trao quyền hoặc nguồn lực sẽ khiến control owner không thể bảo đảm kết quả. Người được chỉ định cần có khả năng tiếp cận dữ liệu, nhân sự và hệ thống liên quan; có quyền yêu cầu hành động; hiểu hoạt động kiểm soát; và có kênh chuyển cấp khi các nhóm phụ thuộc không phối hợp.

Khi bổ nhiệm control owner, tổ chức nên xem xét:

- **Thẩm quyền:** người đó có thể yêu cầu thực hiện, dừng hoặc sửa hoạt động kiểm soát trong phạm vi nào?
- **Năng lực:** họ có hiểu rủi ro, công nghệ, quy trình và tiêu chí kiểm tra không?
- **Nguồn lực:** có đủ nhân sự, thời gian, ngân sách và công cụ để vận hành kiểm soát không?
- **Quyền truy cập:** họ có nhận được dữ liệu cần thiết để xác minh phạm vi và kết quả không?
- **Tính liên tục:** ai thay thế khi người phụ trách vắng mặt hoặc chuyển vị trí?
- **Xung đột lợi ích:** người tự thực hiện kiểm soát có đồng thời tự phê duyệt hoặc tự đánh giá kết quả của mình không?

Với kiểm soát trọng yếu, nên có người dự phòng và quy trình bàn giao. Khi control owner thay đổi, tổ chức cần chuyển giao tài liệu thiết kế, lịch thực hiện, ngoại lệ đang mở, chỉ số, bằng chứng và các rủi ro chưa được giải quyết. Trách nhiệm không nên phụ thuộc vào trí nhớ hoặc hộp thư của một cá nhân.

## 6. Phân công và giám sát công việc vận hành

Control owner có thể giao các thao tác cho control operator hoặc nhóm dịch vụ, nhưng việc phân công phải cụ thể. Mỗi nhiệm vụ nên có người thực hiện, người kiểm tra khi cần, thời hạn, đầu vào, đầu ra và cách ghi nhận kết quả.

Ví dụ, kiểm soát rà soát quyền truy cập hàng quý có thể phân công như sau:

| Hoạt động | Người thực hiện | Vai trò của control owner |
|---|---|---|
| Trích xuất danh sách tài khoản | Nhóm IAM | Xác định nguồn và kiểm tra tính đầy đủ của dữ liệu |
| Xác nhận quyền cần thiết | Chủ sở hữu ứng dụng và quản lý nghiệp vụ | Bảo đảm mọi hệ thống thuộc phạm vi có người xác nhận |
| Thu hồi quyền không còn phù hợp | Nhóm IAM hoặc quản trị hệ thống | Theo dõi thời hạn và kiểm tra kết quả thu hồi |
| Xem xét ngoại lệ | Risk owner hoặc cấp có thẩm quyền | Chuẩn bị thông tin, đánh giá tác động và theo dõi điều kiện ngoại lệ |
| Kiểm tra mẫu và bằng chứng | Nhóm kiểm soát hoặc assurance theo phân công | Bảo đảm phương pháp kiểm tra phù hợp và phát hiện được ghi nhận |
| Báo cáo kết quả | Control owner hoặc người được ủy quyền | Xác nhận trạng thái, hạn chế và hành động cần thiết |

Phân công không làm mất nhu cầu giám sát. Control owner cần xem xét việc thực hiện có đúng hạn, đúng tổng thể và đúng tiêu chí không; đồng thời kiểm tra các trường hợp bị bỏ sót hoặc lặp lại. Việc chỉ nhận một email thông báo “đã hoàn tất” mà không kiểm tra đầu ra sẽ không đủ để đánh giá kiểm soát.

## 7. Bằng chứng là một phần của thiết kế kiểm soát

Kiểm soát nên tạo ra bằng chứng ngay trong quá trình vận hành. Nếu đợi đến khi kiểm toán yêu cầu mới thu thập hồ sơ, bằng chứng có thể thiếu, không đầy đủ hoặc được tạo hồi tố.

Control owner cần xác định tối thiểu:

- Bằng chứng nào chứng minh hoạt động đã được thực hiện?
- Bằng chứng nào cho thấy hoạt động bao phủ đúng phạm vi và đúng thời gian?
- Có thể xác định người thực hiện, người phê duyệt và dấu thời gian không?
- Có ghi lại ngoại lệ, lỗi, lần thực hiện thất bại và hành động khắc phục không?
- Bằng chứng được lưu ở đâu, ai được truy cập và lưu trong bao lâu?
- Có thể truy xuất bản gốc hoặc nguồn dữ liệu để kiểm tra lại không?

Ví dụ, hồ sơ rà soát quyền nên bao gồm danh sách tài khoản được trích xuất, thời điểm trích xuất, hệ thống nguồn, người xác nhận, quyết định giữ hoặc thu hồi quyền, yêu cầu xử lý, thời điểm hoàn tất và các trường hợp ngoại lệ. Một bảng tính chỉ có cột “đã rà soát” không đủ để chứng minh ai đã rà soát quyền nào và kết quả được xử lý ra sao.

Bằng chứng cũng cần được bảo vệ. Log có thể chứa thông tin cá nhân hoặc dữ liệu nhạy cảm; ảnh chụp màn hình có thể để lộ bí mật; báo cáo xuất từ hệ thống có thể bị chỉnh sửa. Control owner nên áp dụng quyền truy cập, che dữ liệu khi cần, quản lý phiên bản và tuân thủ thời hạn lưu giữ.

## 8. Theo dõi hiệu quả thiết kế và vận hành

Control owner cần phân biệt hai lớp đánh giá:

- **Hiệu quả thiết kế:** kiểm soát có xử lý đúng nguyên nhân hoặc hậu quả của rủi ro trong phạm vi dự kiến không?
- **Hiệu quả vận hành:** kiểm soát có được thực hiện đều đặn, đúng cách và tạo ra kết quả theo tiêu chí không?

Ví dụ, chính sách yêu cầu tài khoản đặc quyền dùng MFA có thể có thiết kế phù hợp. Nhưng nếu một số hệ thống cũ không tích hợp với IdP, tài khoản khẩn cấp không được kiểm tra hoặc đường truy cập qua giao thức khác bỏ qua MFA, kiểm soát có thể không bao phủ đủ phạm vi. Ngay cả khi cấu hình đúng, cần kiểm tra tài khoản thực tế và log xác thực để đánh giá vận hành.

Các phương pháp theo dõi có thể gồm:

- Kiểm tra cấu hình và trạng thái kỹ thuật từ hệ thống nguồn.
- Đối chiếu danh mục tài sản, danh sách người dùng và tài khoản.
- Kiểm tra mẫu hồ sơ thực hiện hoặc toàn bộ tổng thể khi cần.
- Xem xét log, cảnh báo, lỗi, sự cố và ngoại lệ.
- Thực hiện thử nghiệm hoặc diễn tập để xác nhận kiểm soát có tạo ra kết quả mong đợi.
- Thu thập phản hồi từ người vận hành và chủ sở hữu hệ thống.
- Đánh giá độc lập theo kế hoạch assurance hoặc kiểm toán.

Không nên suy rộng kết quả từ một mẫu nhỏ nếu phương pháp chọn mẫu không hỗ trợ kết luận đó. Báo cáo cần nêu tổng thể, cách chọn mẫu, khoảng thời gian, số trường hợp đạt/không đạt và các giới hạn.

## 9. Sử dụng chỉ số để quản lý kiểm soát

Chỉ số giúp control owner nhận biết kiểm soát có đang được thực hiện và có xu hướng suy giảm hay không. Mỗi chỉ số cần có định nghĩa, công thức, nguồn, phạm vi, tần suất, chủ sở hữu và ngưỡng hành động.

Một số chỉ số minh họa:

| Chỉ số | Cách hiểu | Câu hỏi cần điều tra khi kết quả xấu |
|---|---|---|
| Tỷ lệ thực hiện đúng hạn | Số lần kiểm soát hoàn tất đúng hạn / tổng số lần đến hạn | Thiếu nhân sự, phụ thuộc chậm hay quy trình không phù hợp? |
| Tỷ lệ bao phủ | Số tài sản hoặc đối tượng được kiểm soát / tổng thể thuộc phạm vi | Có hệ thống hoặc tài khoản chưa được phát hiện không? |
| Tỷ lệ ngoại lệ | Số trường hợp không đáp ứng tiêu chí / tổng số trường hợp kiểm tra | Nguyên nhân là lỗi lặp lại, cấu hình hay hướng dẫn? |
| Thời gian khắc phục | Thời gian từ lúc phát hiện đến khi xử lý xong | Hành động có bị tắc ở khâu phê duyệt hoặc bàn giao không? |
| Tỷ lệ tái diễn | Số phát hiện lặp lại / tổng phát hiện trong kỳ | Biện pháp khắc phục có xử lý nguyên nhân gốc không? |
| Tuổi ngoại lệ | Thời gian ngoại lệ còn hiệu lực hoặc đã quá hạn | Ngoại lệ có được xem xét lại và có người chấp nhận đúng thẩm quyền không? |

Chỉ số không thay thế việc xem xét nội dung. Tỷ lệ hoàn thành 100% có thể vẫn che giấu vấn đề nếu tổng thể thiếu đối tượng hoặc tiêu chí quá dễ. Control owner cần kiểm tra nguồn dữ liệu, ngoại lệ và các trường hợp thất bại để giải thích đúng ý nghĩa con số.

## 10. Quản lý phát hiện, sai lệch và ngoại lệ

Khi kiểm soát không đạt, control owner cần bảo đảm vấn đề được ghi nhận, đánh giá và xử lý. Không nên sửa số liệu báo cáo để làm cho chỉ số đẹp hơn hoặc tự đóng phát hiện khi chưa có bằng chứng.

Quy trình xử lý thường gồm:

1. Ghi nhận phát hiện với thời điểm, phạm vi, bằng chứng và tiêu chí không đạt.
2. Đánh giá tác động và khả năng ảnh hưởng đến các đối tượng khác.
3. Xác định nguyên nhân gốc, chẳng hạn dữ liệu đầu vào thiếu, quy trình lỗi thời, cấu hình sai, thiếu nguồn lực hoặc nhà cung cấp không thực hiện đúng.
4. Áp dụng biện pháp tạm thời để giảm rủi ro trong khi chờ khắc phục.
5. Giao hành động, người phụ trách, thời hạn và tiêu chí hoàn thành.
6. Chuyển cấp cho risk owner hoặc lãnh đạo nếu rủi ro vượt khẩu vị, ảnh hưởng lớn hoặc cần quyết định ngoài thẩm quyền.
7. Kiểm tra lại kết quả và lưu bằng chứng trước khi đóng phát hiện.
8. Cập nhật thiết kế, hướng dẫn, đào tạo hoặc chỉ số nếu cần ngăn tái diễn.

Control owner có thể đề xuất ngoại lệ khi có lý do hợp lý, nhưng không nên tự phê duyệt chấp nhận rủi ro vượt thẩm quyền. Hồ sơ ngoại lệ cần nêu lý do, phạm vi, tác động, biện pháp bù trừ, risk owner, người phê duyệt, ngày hết hạn và điều kiện xem xét lại. Ngoại lệ hết hạn phải được đưa trở lại trạng thái cần xử lý hoặc phê duyệt lại theo quy trình.

## 11. Phối hợp với nhà cung cấp và kiểm soát chia sẻ

Một phần kiểm soát có thể do nhà cung cấp thực hiện, nhưng tổ chức vẫn cần xác định trách nhiệm của mình. Control owner cần hiểu hợp đồng, mô hình dịch vụ, trách nhiệm chia sẻ, dữ liệu mà nhà cung cấp xử lý và bằng chứng có thể nhận được.

Ví dụ, nhà cung cấp cloud chịu trách nhiệm vận hành hạ tầng vật lý, còn khách hàng có thể chịu trách nhiệm cấu hình IAM, phân loại dữ liệu, thiết lập quyền truy cập và giám sát tài khoản. Nếu kiểm soát phụ thuộc vào dịch vụ của bên thứ ba, control owner cần xác định:

- Phần kiểm soát nào do nhà cung cấp thực hiện và phần nào do tổ chức thực hiện?
- Bằng chứng nào được cung cấp, ở định dạng nào và theo chu kỳ nào?
- Báo cáo hoặc chứng chỉ của nhà cung cấp bao phủ dịch vụ, địa điểm và thời kỳ nào?
- Các kiểm soát phụ thuộc vào hành động của khách hàng có được xác định rõ không?
- Khi nhà cung cấp thay đổi hoặc gặp sự cố, ai đánh giá tác động và thông báo cho risk owner?
- Có phương án thay thế hoặc biện pháp giảm thiểu khi dịch vụ không khả dụng không?

Không nên xem một chứng chỉ chung của nhà cung cấp là bằng chứng đủ cho mọi cấu hình và cách sử dụng dịch vụ của tổ chức. Control owner cần bổ sung bằng chứng về cấu hình và vận hành thuộc phạm vi khách hàng.

## 12. Phối hợp trách nhiệm và sử dụng ma trận RACI

Ma trận RACI có thể giúp làm rõ ai thực hiện (Responsible), ai chịu trách nhiệm cuối cùng (Accountable), ai được tham vấn (Consulted) và ai cần được thông báo (Informed). Với mỗi hoạt động quan trọng, nên xác định rõ người chịu trách nhiệm cuối cùng và tránh để nhiều người cùng nghĩ rằng người khác sẽ xử lý.

Ví dụ RACI rút gọn cho kiểm soát thu hồi quyền:

| Hoạt động | HR process owner | Control owner (IAM) | Control operator | Application owner | Risk owner |
|---|---|---|---|---|---|
| Ghi nhận sự kiện nghỉ việc | A/R | I | I | I | I |
| Gửi thông tin đến IAM | R | A | I | I | I |
| Vô hiệu hóa danh tính trung tâm | I | A | R | C | I |
| Thu hồi tài khoản cục bộ | I | C | R | A | I |
| Kiểm tra kết quả và ngoại lệ | C | A/R | C | C | I |
| Quyết định chấp nhận rủi ro còn lại | I | C | I | C | A/R |

Ma trận chỉ là ví dụ; tổ chức cần điều chỉnh theo cơ cấu và quyền hạn thực tế. RACI cũng không thay thế quy trình, tiêu chí hoặc bằng chứng. Nếu không có thời hạn và cơ chế chuyển cấp, ma trận có thể chỉ mô tả vai trò trên giấy.

## 13. Tình huống thực tế: kiểm soát thu hồi quyền khi nhân viên nghỉ việc

Một doanh nghiệp có hệ thống quản lý khách hàng, hệ thống tài chính và nền tảng hỗ trợ nội bộ. Nhân viên có thể được cấp tài khoản trên nhiều hệ thống; một số quyền được quản lý qua IAM trung tâm, một số tài khoản cục bộ do từng nhóm ứng dụng quản lý.

Doanh nghiệp giao cho quản lý IAM làm control owner của kiểm soát thu hồi quyền. Quy trình yêu cầu tài khoản trung tâm bị vô hiệu hóa sau khi nhận thông báo nghỉ việc; chủ sở hữu ứng dụng phải xác nhận và thu hồi quyền cục bộ; kết quả được lưu trong phiếu yêu cầu.

Trong một đợt kiểm tra, nhóm governance đối chiếu danh sách nhân sự nghỉ việc với danh sách tài khoản và log. Họ phát hiện một tài khoản IAM đã bị vô hiệu hóa đúng hạn, nhưng tài khoản cục bộ trên hệ thống hỗ trợ vẫn hoạt động thêm ba ngày. Phiếu yêu cầu chỉ ghi “đã khóa tài khoản” mà không liệt kê hệ thống đã kiểm tra.

Control owner cần làm rõ:

1. Danh sách hệ thống và tài khoản cục bộ có đầy đủ không?
2. Thông báo nghỉ việc có đến đúng chủ sở hữu ứng dụng không?
3. Trách nhiệm thu hồi quyền cục bộ đã được giao rõ chưa?
4. Tiêu chí hoàn thành có yêu cầu xác nhận tất cả hệ thống thuộc phạm vi không?
5. Có log hoặc bằng chứng cho thấy tài khoản còn hoạt động trong ba ngày đã được sử dụng không?
6. Có trường hợp tương tự ở nhân viên khác hoặc hệ thống khác không?

Biện pháp khắc phục có thể gồm cập nhật danh mục ứng dụng, tích hợp thông báo nghỉ việc, xác định SLA thu hồi quyền, tạo danh sách kiểm tra theo từng người, bổ sung xác nhận từ chủ sở hữu ứng dụng và tự động đối chiếu trạng thái tài khoản. Control owner theo dõi việc triển khai và kiểm tra lại mẫu sau khắc phục. Risk owner đánh giá tác động của khoảng thời gian tài khoản còn hoạt động và quyết định xử lý rủi ro còn lại theo thẩm quyền.

Tình huống cho thấy control owner cần quản lý hiệu quả của toàn bộ kiểm soát trong phạm vi, kể cả các bước được thực hiện bởi nhóm khác. Nếu một bước phụ thuộc không có chủ sở hữu hoặc bằng chứng, kiểm soát đầu cuối vẫn có thể thất bại.

## 14. Hồ sơ mô tả một kiểm soát

Control owner nên duy trì một hồ sơ ngắn gọn nhưng đủ để người khác hiểu mục tiêu, cách vận hành và cách đánh giá kiểm soát. Mẫu minh họa:

| Trường | Nội dung ví dụ |
|---|---|
| Mã và tên kiểm soát | IAM-LEAVER-01 — Thu hồi quyền khi nhân viên nghỉ việc |
| Mục tiêu | Ngăn tài khoản của người không còn làm việc truy cập hệ thống |
| Rủi ro liên quan | Tài khoản còn hoạt động bị lạm dụng hoặc bị chiếm quyền |
| Phạm vi | Nhân viên, nhà thầu và tài khoản trên các hệ thống được liệt kê |
| Control owner | Quản lý IAM |
| Control operator | Chuyên viên IAM và quản trị viên ứng dụng |
| Chủ sở hữu quy trình đầu vào | HR process owner |
| Tần suất/kích hoạt | Khi có sự kiện nghỉ việc hoặc kết thúc hợp đồng |
| Mô tả hoạt động | Nhận thông báo, vô hiệu hóa danh tính, thu hồi quyền ứng dụng và xác minh |
| Tiêu chí đạt | Tất cả tài khoản thuộc phạm vi bị thu hồi trong SLA đã phê duyệt |
| Bằng chứng | Thông báo HR, phiếu yêu cầu, trạng thái tài khoản, log và xác nhận ứng dụng |
| Chỉ số | Tỷ lệ thu hồi đúng SLA; số tài khoản còn hoạt động sau ngày kết thúc |
| Ngoại lệ | Loại tài khoản, lý do, biện pháp bù trừ, risk owner và ngày hết hạn |
| Rà soát hiệu quả | Đối chiếu danh sách nghỉ việc với tài khoản và log theo chu kỳ |
| Hành động khi không đạt | Điều tra, vô hiệu hóa, đánh giá tác động, khắc phục và chuyển cấp |
| Ngày/phiên bản | Ngày phê duyệt, lần cập nhật gần nhất và người xác nhận |

Hồ sơ phải phù hợp với kiểm soát thực tế. Nếu thay đổi hệ thống hoặc SLA, control owner cần cập nhật hồ sơ, thông báo các bên liên quan và lưu dấu vết phê duyệt.

## 15. Những sai lầm thường gặp của control owner

| Sai lầm | Hệ quả | Cách cải thiện |
|---|---|---|
| Chỉ đứng tên trong tài liệu | Không có người theo dõi trạng thái và hiệu quả thực tế | Gắn trách nhiệm với nhiệm vụ, quyền hạn và lịch rà soát cụ thể |
| Tự làm mọi việc | Dễ quá tải, thiếu kiểm tra độc lập và phụ thuộc cá nhân | Phân công control operator và người kiểm tra phù hợp |
| Không xác định tổng thể thuộc phạm vi | Kiểm soát tốt trên danh sách thiếu nhưng bỏ sót tài sản | Đối chiếu danh mục, nguồn hệ thống và xác nhận chủ sở hữu |
| Chỉ theo dõi việc hoàn thành | Không biết kiểm soát có đạt mục tiêu hay không | Đo chất lượng, ngoại lệ, độ bao phủ và kết quả |
| Dùng bằng chứng không đủ | Không thể chứng minh phạm vi hoặc thời điểm thực hiện | Thiết kế bằng chứng và tiêu chí từ đầu |
| Tự chấp nhận rủi ro vượt thẩm quyền | Quyết định không hợp lệ và trách nhiệm bị mơ hồ | Chuyển risk owner hoặc cấp được ủy quyền phê duyệt |
| Không quản lý phụ thuộc | Các bước do nhóm khác hoặc nhà cung cấp thực hiện bị bỏ sót | Ghi RACI, SLA, đầu mối và bằng chứng bàn giao |
| Gia hạn ngoại lệ liên tục | Rủi ro kéo dài mà không được đánh giá lại | Đặt thời hạn, điều kiện kết thúc và rà soát trước khi hết hạn |
| Không cập nhật khi hệ thống thay đổi | Kiểm soát không còn bao phủ kiến trúc hoặc dữ liệu mới | Liên kết với quản lý thay đổi và rà soát phạm vi |
| Đóng phát hiện khi chỉ có lời xác nhận | Vấn đề có thể tái diễn và không thể kiểm chứng | Yêu cầu bằng chứng và kiểm tra lại trước khi đóng |

## 16. Cách đánh giá một control owner có thực hiện tốt vai trò không

Việc đánh giá không nên dựa vào số lượng tài liệu hoặc số cuộc họp. Có thể xem xét các dấu hiệu sau:

- Kiểm soát có mục tiêu, phạm vi, tiêu chí và người vận hành rõ ràng.
- Tổng thể thuộc phạm vi được xác nhận và cập nhật khi có thay đổi.
- Hoạt động được thực hiện đúng tần suất hoặc sự kiện kích hoạt.
- Bằng chứng đủ để truy xuất người thực hiện, thời điểm, phạm vi và kết quả.
- Ngoại lệ và sai lệch được ghi nhận, đánh giá tác động và giao xử lý.
- Rủi ro vượt ngưỡng được chuyển cấp đúng lúc.
- Chỉ số phản ánh chất lượng và hiệu quả, có nguồn và quy tắc hành động.
- Các phụ thuộc nội bộ và bên thứ ba được điều phối rõ ràng.
- Kiểm soát được kiểm tra lại sau thay đổi hoặc khắc phục.
- Tài liệu và trạng thái được bàn giao khi người phụ trách thay đổi.

Kết quả kiểm tra cần được xem trong bối cảnh. Một kiểm soát có nhiều ngoại lệ không nhất thiết cho thấy control owner yếu nếu họ phát hiện, báo cáo và xử lý minh bạch; ngược lại, báo cáo không có ngoại lệ chưa chứng minh vai trò được thực hiện tốt nếu phạm vi và phương pháp kiểm tra không đáng tin.

## Tự kiểm tra

Khi nhận trách nhiệm control owner, hãy tự hỏi:

- Tôi hiểu rủi ro và mục tiêu mà kiểm soát cần xử lý chưa?
- Phạm vi, tiêu chí đạt, tần suất và sự kiện kích hoạt đã rõ chưa?
- Tôi có đủ thẩm quyền, năng lực, nguồn lực và quyền truy cập cần thiết không?
- Người thực hiện và người kiểm tra có được phân công rõ không?
- Bằng chứng có được tạo trong quá trình vận hành và lưu ở nơi có kiểm soát không?
- Tôi có theo dõi cả hiệu quả thiết kế, hiệu quả vận hành và các ngoại lệ không?
- Tôi biết khi nào cần chuyển cấp cho risk owner hoặc lãnh đạo không?
- Các phụ thuộc và trách nhiệm của nhà cung cấp có được xác định không?
- Có quy trình xem xét khi hệ thống, dữ liệu hoặc yêu cầu thay đổi không?

Nếu chưa thể trả lời, cần ghi nhận khoảng trống, xác định người hỗ trợ và thời hạn hoàn thiện. Một control owner hiệu quả giúp tổ chức biết kiểm soát đang làm gì, đang bao phủ những gì, bằng chứng nào chứng minh kết quả và khi nào cần quyết định tiếp theo.

## Kết luận

Control owner chịu trách nhiệm bảo đảm một kiểm soát có mục tiêu và phạm vi rõ, được thiết kế phù hợp, có người vận hành, có nguồn lực, được theo dõi và tạo ra bằng chứng có thể kiểm chứng. Vai trò này cần phối hợp với risk owner, chủ sở hữu tài sản, chủ sở hữu quy trình, nhóm vận hành, chức năng an toàn thông tin và nhà cung cấp để các bước kiểm soát được nối liền.

Khi phát hiện sai lệch, control owner phải ghi nhận, đánh giá, tổ chức khắc phục và chuyển cấp những quyết định vượt thẩm quyền. Họ cung cấp thông tin về hiệu quả kiểm soát và rủi ro còn lại để người có thẩm quyền quyết định. Nhờ đó, trách nhiệm kiểm soát trở thành hoạt động quản trị liên tục, hỗ trợ bảo vệ tài sản, dữ liệu và mục tiêu của tổ chức.
