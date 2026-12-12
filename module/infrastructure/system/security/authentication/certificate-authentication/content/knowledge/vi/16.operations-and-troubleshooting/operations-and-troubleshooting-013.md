# Tài liệu hóa cấu hình, trách nhiệm vận hành và kiểm tra định kỳ

Một hệ thống xác thực bằng chứng chỉ số chỉ có thể vận hành an toàn khi tổ chức biết chính xác mình đang tin cậy CA nào, cấu hình được triển khai ở đâu, ai chịu trách nhiệm cho từng hoạt động và bằng chứng nào chứng minh các kiểm soát vẫn hoạt động. Những thông tin này cần được ghi thành tài liệu có chủ sở hữu, phiên bản, lịch rà soát và quy trình cập nhật.

Tài liệu hóa không phải là việc ghi lại mọi giá trị kỹ thuật một lần rồi để nguyên. Cấu hình PKI thay đổi theo vòng đời chứng chỉ, thuật toán, thiết bị, dịch vụ, nhân sự và yêu cầu bảo mật. Vì vậy, tài liệu phải phản ánh trạng thái thực tế, nêu rõ nguồn dữ liệu, phân biệt cấu hình được phê duyệt với cấu hình đang chạy và lưu lại lịch sử thay đổi. Kiểm tra định kỳ giúp phát hiện cấu hình lệch chuẩn, credential sắp hết hạn, trust anchor không còn phù hợp, quyền vận hành quá rộng hoặc quy trình ứng cứu không còn khả dụng.

Bài học trình bày cách tài liệu hóa cấu hình, phân công trách nhiệm vận hành và xây dựng chương trình kiểm tra định kỳ cho hệ thống xác thực bằng chứng chỉ. Nội dung thuộc phạm vi PKI và bảo mật tổng quát, độc lập với ngôn ngữ lập trình và nền tảng triển khai.

## 1. Mục tiêu của tài liệu vận hành PKI

Tài liệu vận hành cần giúp người có trách nhiệm trả lời được các câu hỏi:

- Hệ thống đang sử dụng những CA, trust anchor và profile chứng chỉ nào?
- Chứng chỉ được cấp cho loại chủ thể và mục đích nào?
- Khóa riêng được tạo, lưu giữ, sử dụng, sao lưu và hủy theo quy trình nào?
- Thành phần nào xác minh chứng chỉ và thành phần nào đưa ra quyết định phân quyền?
- Ai có quyền phê duyệt, thực hiện, kiểm tra và ứng cứu?
- Khi chứng chỉ sắp hết hạn, bị thu hồi hoặc khóa bị nghi lộ, phải làm gì?
- Kiểm tra nào phải chạy định kỳ, tần suất dựa trên yếu tố nào và lưu bằng chứng ở đâu?
- Làm sao biết cấu hình thực tế khớp với baseline đã phê duyệt?
- Các ngoại lệ còn hiệu lực là gì, ai chấp nhận rủi ro và khi nào phải xem xét lại?

Tài liệu tốt giúp hoạt động lặp lại được bởi người có thẩm quyền, kể cả khi người vận hành chính vắng mặt. Tài liệu cũng hỗ trợ kiểm toán, điều tra sự cố, bàn giao, thay đổi nhà cung cấp và khôi phục dịch vụ.

## 2. Bộ tài liệu cần có

Không nhất thiết mọi tổ chức phải tạo một tài liệu riêng cho từng chủ đề. Có thể tổ chức thành một bộ tài liệu có liên kết, miễn là phạm vi, chủ sở hữu và phiên bản rõ ràng.

| Tài liệu | Nội dung chính | Người dùng chính |
|---|---|---|
| Chính sách chứng chỉ (Certificate Policy, CP) | Mục đích, loại chủ thể, mức bảo đảm và quy tắc sử dụng chứng chỉ | Chủ sở hữu chính sách, RA, CA, bên dựa vào chứng chỉ |
| Tuyên bố thực hành CA (Certification Practice Statement, CPS) | Cách CA thực hiện cấp phát, quản lý, thu hồi và bảo vệ khóa | Đội PKI, kiểm toán, đối tác |
| Kiến trúc PKI | Phân cấp CA, trust anchor, luồng yêu cầu, điểm xác minh và miền tin cậy | Kiến trúc sư, vận hành, bảo mật |
| Baseline cấu hình | Giá trị và trạng thái cấu hình được phê duyệt cho từng thành phần | Vận hành, quản trị cấu hình |
| Danh mục tài sản và chứng chỉ | CA, thiết bị, dịch vụ, chủ sở hữu, chứng chỉ và thời hạn | Đội PKI, chủ dịch vụ |
| Quy trình vận hành (SOP) | Các thao tác thường ngày, kiểm tra, phê duyệt và lưu bằng chứng | Nhân viên vận hành |
| Runbook xử lý sự cố | Các bước chẩn đoán, cô lập, khôi phục và chuyển cấp | Vận hành, SOC, hỗ trợ |
| Ma trận trách nhiệm | Vai trò, quyền hạn, người thay thế và phân tách nhiệm vụ | Quản lý dịch vụ, kiểm toán |
| Kế hoạch liên tục và khôi phục | Sao lưu, phục hồi, hoạt động khi CA hoặc dịch vụ trạng thái lỗi | Chủ dịch vụ, đội khôi phục |
| Báo cáo rà soát định kỳ | Kết quả kiểm tra, phát hiện, ngoại lệ, hành động và thời hạn | Chủ sở hữu rủi ro, quản lý |

CP và CPS có thể được kết hợp hoặc tách riêng theo mô hình quản trị và tiêu chuẩn áp dụng. Điều quan trọng là phân biệt quy tắc tổ chức cam kết với cách triển khai kỹ thuật thực tế.

## 3. Phân biệt thiết kế, cấu hình được duyệt và trạng thái thực tế

Một lỗi tài liệu thường gặp là trộn lẫn ba trạng thái:

1. **Thiết kế mong muốn:** kiến trúc và hành vi mà tổ chức dự định triển khai.
2. **Baseline được phê duyệt:** cấu hình cụ thể đã được chấp thuận, có phiên bản và người phê duyệt.
3. **Cấu hình thực tế (as-built/as-operated):** trạng thái đang tồn tại trên hệ thống tại thời điểm kiểm tra.

Ba trạng thái này có thể khác nhau. Ví dụ, thiết kế yêu cầu mọi kết nối quản trị dùng xác thực chứng chỉ; baseline quy định chỉ trust một CA quản trị; nhưng một thành phần đang chạy vẫn có một root cũ trong trust store.

Tài liệu cần ghi:
- Trạng thái nào đang được mô tả.
- Ngày và thời điểm thu thập.
- Nguồn dữ liệu hoặc công cụ kiểm tra.
- Người thực hiện và người xác minh.
- Phạm vi thiết bị/dịch vụ được kiểm tra.
- Sai lệch so với baseline và cách xử lý.

Không ghi cấu hình dự kiến như thể đó là cấu hình đã triển khai. Nếu chưa thể xác minh một thành phần, phải đánh dấu chưa xác nhận và tạo hành động theo dõi.

## 4. Sơ đồ kiến trúc và luồng tin cậy

Sơ đồ cần thể hiện ranh giới tin cậy, không chỉ liệt kê máy chủ. Một sơ đồ PKI có thể bao gồm:

~~~text
                  Quản trị / Phê duyệt
                          |
                          v
                   Root CA (offline)
                          |
                    ký CA trung gian
                          |
                          v
                    Issuing CA
                     /       \
                    /         \
             RA / Enrollment  CRL / OCSP
                  |                |
                  v                v
          Người dùng / Thiết bị  Bên xác minh
                  |                ^
                  | chứng chỉ      |
                  v                |
             Client / Workload ----+
                  |
                  | TLS / chữ ký / proof of possession
                  v
              Dịch vụ đích
                  |
                  v
              Authorization
~~~

Sơ đồ nên nêu rõ:
- Root CA và CA trung gian nào đang hoạt động.
- Thành phần nào giữ hoặc sử dụng khóa CA.
- Điểm nhận yêu cầu cấp và điểm phê duyệt.
- Nơi công bố CRL, OCSP hoặc thông tin trạng thái.
- Trust store nào được sử dụng ở từng nhóm bên xác minh.
- Luồng xác thực và luồng phân quyền.
- Kênh quản trị và ranh giới mạng.
- Thành phần bên thứ ba hoặc dịch vụ phụ thuộc.
- Đường đi trong chế độ dự phòng và khôi phục.

Mỗi sơ đồ cần có tên, phiên bản, ngày cập nhật, người sở hữu và liên kết tới tài liệu chi tiết. Nếu kiến trúc có nhiều miền tin cậy, cần thể hiện miền nào chấp nhận CA nào và vì mục đích gì.

## 5. Baseline cấu hình cần ghi lại

Baseline mô tả trạng thái được phê duyệt. Các mục thường cần ghi gồm:

| Nhóm | Thông tin cần ghi |
|---|---|
| CA | Tên định danh, vai trò, issuer, serial, fingerprint và trạng thái |
| Khóa CA | Loại khóa, thuật toán, tham số, nơi bảo vệ, quyền sử dụng và người quản lý |
| Chứng chỉ | Profile, EKU, Key Usage, thời hạn, thuật toán và quy tắc đặt tên |
| Trust store | Chủ sở hữu, phạm vi, trust anchor, trust purpose và phiên bản |
| Enrollment | Điều kiện đăng ký, xác minh danh tính, phê duyệt và kênh cấp |
| Revocation | CRL/OCSP, thời gian phát hành, thời hạn, cache và quy trình khẩn cấp |
| Giao thức | Phiên bản và bộ thuật toán được phép, chính sách xác thực máy khách |
| Quản trị | Vai trò, quyền, phê duyệt nhiều bên và tài khoản khẩn cấp |
| Giám sát | Chỉ số, cảnh báo, nguồn log và người nhận cảnh báo |
| Sao lưu | Phạm vi, tần suất, mã hóa, người giữ quyền và kết quả phục hồi thử |

Không nên đưa khóa riêng, PIN, mật khẩu, seed, mã mở khóa, recovery secret hoặc thông tin xác thực có thể sử dụng trực tiếp vào tài liệu. Tài liệu chỉ mô tả vị trí lưu giữ, quy trình truy cập và người chịu trách nhiệm. Bí mật phải nằm trong kho được bảo vệ riêng, với quyền truy cập và audit phù hợp.

## 6. Hồ sơ CA và trust anchor

Với mỗi CA, cần có hồ sơ định danh ổn định, bao gồm:
- Tên và mã định danh nội bộ.
- Vai trò: root, policy CA, issuing CA hoặc CA chuyên dụng.
- Subject và Issuer.
- Serial number và fingerprint chứng chỉ.
- Fingerprint SPKI nếu được quản lý.
- Thời hạn và trạng thái hoạt động.
- Basic Constraints, Key Usage và policy liên quan.
- Trust anchor và trust store phụ thuộc.
- CA cấp trên và các CA cấp dưới.
- Người sở hữu nghiệp vụ và người vận hành.
- Ngày tạo, ngày bắt đầu hoạt động, ngày ngừng phát hành và ngày dự kiến loại bỏ.

Một CA có thể có nhiều chứng chỉ hoặc cross-certificate. Cần định danh từng chứng chỉ riêng, tránh gộp chúng chỉ vì Subject giống nhau. Khi có rollover, tài liệu phải chỉ ra quan hệ giữa root cũ, root mới, khóa cũ, khóa mới và các đường dẫn chứng thực.

## 7. Danh mục chứng chỉ và chủ sở hữu

Danh mục chứng chỉ (certificate inventory) cần giúp tổ chức biết chứng chỉ nào đang được sử dụng, ai chịu trách nhiệm và điều gì xảy ra khi nó hết hạn hoặc bị thu hồi.

Các trường thông tin thường gồm:

| Trường | Ý nghĩa |
|---|---|
| Credential ID | Mã định danh nội bộ của chứng chỉ |
| Subject / SAN | Danh tính hoặc định danh được chứng chỉ xác nhận |
| Issuer / Serial | CA phát hành và số sê-ri |
| Fingerprint | Định danh bản chứng chỉ cụ thể |
| Loại chủ thể | Máy chủ, người dùng, thiết bị, workload hoặc mục đích khác |
| EKU / Key Usage | Mục đích sử dụng được phép |
| Not Before / Not After | Thời gian hiệu lực |
| Trạng thái | Đang dùng, sắp hết hạn, thu hồi, thay thế hoặc ngừng |
| Dịch vụ phụ thuộc | Ứng dụng, endpoint hoặc giao dịch sử dụng chứng chỉ |
| Chủ sở hữu | Người/đội chịu trách nhiệm nghiệp vụ |
| Người vận hành | Đội thực hiện gia hạn, thay thế và xử lý sự cố |
| Kế hoạch gia hạn | Thời gian bắt đầu, lead time và cách thay thế |
| Nguồn dữ liệu | CA, discovery, cấu hình dịch vụ hoặc inventory khác |

Không phải mọi chứng chỉ đều có thể được phát hiện tự động. Cần kết hợp dữ liệu từ CA, hệ thống quản lý tài sản, discovery mạng, cấu hình dịch vụ và xác nhận của chủ sở hữu. Những chứng chỉ không có chủ sở hữu phải được xử lý như một phát hiện quản trị.

## 8. Tài liệu hóa profile chứng chỉ

Mỗi profile nên mô tả:
- Tên và mục đích.
- Loại chủ thể được cấp.
- Điều kiện định danh và phê duyệt.
- Subject/SAN được phép và quy tắc chuẩn hóa.
- Basic Constraints.
- Key Usage và Extended Key Usage.
- Thuật toán, kích thước khóa và tham số.
- Thời hạn chứng chỉ.
- Quy tắc gia hạn và cấp lại.
- Cơ chế thu hồi và thời hạn xử lý.
- Policy OID hoặc extension bắt buộc.
- Các bên xác minh và phạm vi tin cậy.
- Phiên bản profile và ngày hiệu lực.

Profile cần có ví dụ hợp lệ và không hợp lệ. Điều này giúp người yêu cầu, RA, CA và bên xác minh hiểu cùng một quy tắc. Không nên chỉ ghi “chứng chỉ máy chủ” mà bỏ qua SAN, EKU, thuật toán và điều kiện xác minh tên.

Khi thay profile, cần đánh giá chứng chỉ đang hoạt động có còn phù hợp không, có phải cấp lại hay không và các bên xác minh đã hỗ trợ thay đổi chưa.

## 9. Tài liệu hóa quy trình enrollment và cấp phát

Quy trình cấp chứng chỉ cần mô tả từ lúc yêu cầu đến khi credential sẵn sàng sử dụng:

1. Ai được quyền yêu cầu và cho loại chủ thể nào?
2. Danh tính hoặc quyền sở hữu được xác minh bằng nguồn nào?
3. Khóa được tạo ở đâu và ai kiểm soát?
4. CSR hoặc yêu cầu cấp được kiểm tra thế nào?
5. Ai phê duyệt?
6. CA áp dụng profile nào?
7. Chứng chỉ được phân phối qua kênh nào?
8. Người nhận xác minh chứng chỉ và khóa tương ứng ra sao?
9. Inventory được cập nhật ở thời điểm nào?
10. Bằng chứng cấp phát được lưu ở đâu?

Cần ghi rõ các nhánh ngoại lệ: yêu cầu khẩn cấp, cấp cho thiết bị ngoại tuyến, cấp lại khi khóa nghi lộ, chứng chỉ cho workload tự động và trường hợp không xác minh được danh tính.

Không ghi nội dung CSR có dữ liệu cá nhân hoặc khóa công khai nhạy cảm vào tài liệu tổng quát nếu không cần. Lưu hồ sơ giao dịch trong hệ thống quản lý phù hợp và giới hạn quyền truy cập.

## 10. Tài liệu hóa quy trình gia hạn, thay thế và thu hồi

Vòng đời chứng chỉ cần có quy trình cho từng trạng thái:

- Sắp hết hạn.
- Hết hạn.
- Gia hạn cùng khóa hoặc cấp khóa mới.
- Thay đổi Subject/SAN hoặc mục đích.
- Khóa riêng nghi bị lộ.
- Thiết bị mất hoặc ngừng hoạt động.
- Người dùng rời tổ chức hoặc đổi vai trò.
- CA hoặc profile bị thay đổi.
- Chứng chỉ được cấp nhầm.
- Dịch vụ cần dừng sử dụng chứng chỉ.

Tài liệu cần quy định thời điểm bắt đầu gia hạn, ai nhận cảnh báo, ai thực hiện thay thế, cách kiểm tra sau triển khai và cách xử lý nếu gia hạn thất bại. Không nên chờ đến sát ngày hết hạn mới liên hệ chủ sở hữu.

Với thu hồi, phải xác định lý do, người có quyền yêu cầu, người phê duyệt, SLA xử lý, cách cập nhật CRL/OCSP và cách thông báo tới bên phụ thuộc. Khi khóa bị compromise, cần có đường xử lý khẩn cấp ngoài quy trình thông thường.

## 11. Tài liệu hóa xác minh và trust store

Mỗi bên xác minh cần có tài liệu về:
- Trust store nào được sử dụng.
- Ai có quyền thay đổi trust anchor.
- Root CA được tin cho mục đích nào.
- Có ràng buộc tên, policy hoặc namespace không.
- Cách kiểm tra đường dẫn chứng thực.
- Cách kiểm tra thời hạn và trạng thái thu hồi.
- Cách xác minh SAN hoặc danh tính tham chiếu.
- Chính sách thuật toán và kích thước khóa.
- Cách xử lý chứng chỉ không hợp lệ hoặc thiếu trạng thái.
- Cách cập nhật và xác nhận trust store.

Nếu ứng dụng có trust store riêng, cần ghi riêng chủ sở hữu và quy trình cập nhật. Không giả định cập nhật trust store của hệ điều hành sẽ tự cập nhật mọi ứng dụng, thiết bị hoặc thư viện.

Tài liệu cần chỉ rõ fail-closed hay ngoại lệ có kiểm soát khi không truy vấn được CRL/OCSP. Hành vi này phải phù hợp mức rủi ro và được phê duyệt; không để mỗi ứng dụng tự quyết định.

## 12. Tài liệu hóa bảo vệ khóa và quyền truy cập

Khóa CA và khóa của chủ thể có mức độ nhạy cảm khác nhau. Tài liệu cần mô tả:
- Nơi tạo khóa và loại bộ bảo vệ.
- Khóa có được phép xuất hay không.
- Ai có quyền yêu cầu thao tác ký.
- Ai có quyền quản trị thiết bị bảo vệ khóa.
- Cơ chế kiểm soát nhiều người (dual control hoặc quorum) nếu áp dụng.
- Quy trình sao lưu và phục hồi.
- Cách xoay vòng, thay thế và hủy khóa.
- Cách ghi nhận nghi thức sử dụng khóa.
- Cách ứng cứu khi có nghi ngờ lộ khóa.

Không ghi seed, PIN, mật khẩu, mã phục hồi hoặc đường dẫn truy cập bí mật vào tài liệu thông thường. Tài liệu có thể chỉ ra tên kho bí mật, chủ sở hữu và quy trình xin quyền, nhưng không chứa giá trị bí mật.

Quyền truy cập cần được cấp theo vai trò và nhiệm vụ, có thời hạn khi phù hợp, được rà soát và thu hồi khi nhân sự thay đổi. Quyền quản trị hệ thống không tự động đồng nghĩa với quyền sử dụng khóa CA.

## 13. Phân công trách nhiệm vận hành

Một hệ thống PKI thường có nhiều vai trò. Một người có thể đảm nhiệm nhiều vai trò trong tổ chức nhỏ, nhưng các nhiệm vụ xung đột cần được phân tách theo mức rủi ro.

| Vai trò | Trách nhiệm chính |
|---|---|
| Chủ sở hữu dịch vụ PKI | Chịu trách nhiệm kết quả, ngân sách, mức dịch vụ và rủi ro |
| Chủ sở hữu chính sách | Phê duyệt CP, CPS, profile và quy tắc tin cậy |
| Root CA custodian | Bảo vệ quyền kiểm soát root và tổ chức nghi thức sử dụng khóa |
| CA operator | Thực hiện thao tác CA theo quy trình và phê duyệt |
| Registration Authority (RA) | Xác minh danh tính, quyền yêu cầu và thông tin đăng ký |
| Đội vận hành hạ tầng | Duy trì thành phần, mạng, lưu trữ, giám sát và sao lưu |
| Đội bảo mật/SOC | Theo dõi sự kiện, đánh giá rủi ro và điều phối ứng cứu |
| Chủ sở hữu ứng dụng | Xác nhận nhu cầu chứng chỉ, triển khai thay thế và kiểm tra dịch vụ |
| Service desk | Hỗ trợ người dùng, tiếp nhận sự cố và chuyển cấp |
| Kiểm toán/tuân thủ | Đánh giá độc lập việc tuân thủ và bằng chứng |
| Nhà cung cấp | Thực hiện phần việc theo hợp đồng và phạm vi được ủy quyền |

Tên vai trò có thể khác nhau, nhưng trách nhiệm phải được gán cho một người hoặc nhóm cụ thể. Không để một hoạt động quan trọng chỉ có tên phòng ban chung mà không có đầu mối chịu trách nhiệm.

## 14. Dùng ma trận RACI để làm rõ trách nhiệm

RACI là cách mô tả ai thực hiện và ai chịu trách nhiệm cuối cùng:

- **R (Responsible):** trực tiếp thực hiện công việc.
- **A (Accountable):** chịu trách nhiệm cuối cùng và phê duyệt kết quả.
- **C (Consulted):** được tham vấn trước hoặc trong khi thực hiện.
- **I (Informed):** được thông báo về kết quả.

Ví dụ minh họa:

| Hoạt động | Chủ PKI | CA Operator | RA | Bảo mật | Chủ ứng dụng | Kiểm toán |
|---|---|---|---|---|---|---|
| Phê duyệt CP/CPS | A | C | C | C | C | I |
| Xác minh yêu cầu chứng chỉ | I | C | R/A* | C | C | I |
| Phát hành chứng chỉ | A | R | C | I | I | I |
| Thay đổi trust store | A | R | I | C | C | I |
| Thu hồi khẩn cấp | A | R | C | R/C | I | I |
| Rà soát quyền CA | A | C | I | R | I | C |
| Kiểm tra dịch vụ sau gia hạn | I | C | I | C | R/A* | I |
| Kiểm toán độc lập | I | C | C | C | C | R/A |

Dấu A* cần được xác định theo mô hình quản trị thực tế; một hoạt động chỉ nên có một bên chịu trách nhiệm cuối cùng. Ma trận ví dụ không thay thế quyết định phân quyền của tổ chức.

RACI cần được rà soát khi thay đổi nhân sự, nhà cung cấp, mô hình CA hoặc ranh giới dịch vụ. Một vai trò có thể có người dự phòng nhưng không nên để quyền phê duyệt và thực hiện cùng tập trung vào một cá nhân khi chính sách yêu cầu phân tách.

## 15. Phân tách nhiệm vụ và kiểm soát nhiều người

Một số hoạt động có ảnh hưởng lớn cần nhiều người tham gia độc lập:
- Tạo hoặc thay đổi root CA.
- Mở quyền sử dụng khóa gốc.
- Khôi phục khóa hoặc dữ liệu CA.
- Thay đổi trust anchor diện rộng.
- Phê duyệt profile có mức bảo đảm cao.
- Thu hồi hàng loạt chứng chỉ.
- Thay khóa ký gói cập nhật trust store.

Tài liệu cần quy định:
- Số người tối thiểu tham gia.
- Vai trò được phép tham gia.
- Ai khởi tạo, ai xác minh và ai phê duyệt.
- Cách ghi nhận từng bước.
- Xử lý khi một người vắng mặt.
- Cách kiểm tra không có một người tự hoàn thành toàn bộ chu trình.
- Cách lưu bằng chứng mà không làm lộ bí mật.

Kiểm soát nhiều người không chỉ là hai người cùng có mặt. Mỗi người cần có danh tính riêng, quyền riêng và trách nhiệm có thể kiểm toán.

## 16. Quyền khẩn cấp và tài khoản đặc quyền

Một số tình huống cần truy cập khẩn cấp, ví dụ thu hồi credential, khôi phục dịch vụ hoặc xử lý khóa bị nghi lộ. Quyền khẩn cấp cần được định nghĩa trước, không tạo tùy tiện khi sự cố xảy ra.

Tài liệu nên nêu:
- Điều kiện kích hoạt quyền khẩn cấp.
- Người có thẩm quyền cho phép.
- Cách xác minh người yêu cầu.
- Phạm vi và thời hạn quyền.
- Cơ chế giám sát trong khi sử dụng.
- Ghi nhận lý do và hành động.
- Rà soát sau khi kết thúc.
- Thu hồi quyền tạm thời và xoay vòng credential nếu cần.

Quyền khẩn cấp không nên trở thành tài khoản dùng chung không kiểm soát. Nếu có tài khoản break-glass, thông tin xác thực cần được giữ trong hệ thống bảo vệ riêng và mọi lần sử dụng phải tạo cảnh báo, audit và review sau sự kiện.

## 17. Runbook cho hoạt động thường ngày

Runbook mô tả thao tác có thể lặp lại và tiêu chí xác nhận kết quả. Mỗi runbook nên có:
- Mục đích và phạm vi.
- Điều kiện tiên quyết.
- Vai trò được phép thực hiện.
- Phê duyệt cần có.
- Các bước thực hiện theo thứ tự.
- Kết quả mong đợi ở từng bước.
- Điểm dừng và điều kiện rollback.
- Cách xác minh sau thao tác.
- Cách ghi log và lưu bằng chứng.
- Người cần thông báo khi thành công hoặc thất bại.

Các runbook thường cần:
- Xử lý yêu cầu cấp chứng chỉ.
- Gia hạn và thay chứng chỉ dịch vụ.
- Thu hồi chứng chỉ.
- Cập nhật trust store.
- Kiểm tra CRL/OCSP.
- Xoay vòng chứng chỉ của CA trung gian.
- Rà soát quyền quản trị.
- Sao lưu và kiểm tra backup.
- Khôi phục dịch vụ CA.
- Ứng cứu khi nghi lộ khóa.
- Xử lý lỗi chain building và xác thực.
- Thêm hoặc loại bỏ ứng dụng khỏi miền tin cậy.

Runbook cần được kiểm tra sau thay đổi lớn và diễn tập định kỳ. Một tài liệu chưa từng được thử bởi người khác ngoài tác giả có thể thiếu quyền, bước hoặc thông tin quan trọng.

## 18. Chương trình kiểm tra định kỳ dựa trên rủi ro

Không có một tần suất cố định phù hợp với mọi tổ chức. Tần suất cần dựa trên mức độ quan trọng của CA, độ nhạy của dữ liệu, tốc độ thay đổi, khả năng phát hiện và hậu quả nếu kiểm soát thất bại.

Có thể xây dựng lịch tham khảo:

| Chu kỳ tham khảo | Hạng mục | Mục tiêu |
|---|---|---|
| Liên tục hoặc theo sự kiện | Cảnh báo CA, lỗi xác minh, thay đổi trust store, trạng thái thu hồi | Phát hiện bất thường sớm |
| Hằng ngày hoặc theo ca | Dashboard, job phát hành CRL/OCSP, hàng đợi cấp phát, lỗi dịch vụ | Xác nhận vận hành ổn định |
| Hằng tuần | Chứng chỉ sắp hết hạn, lỗi đồng bộ, backlog thu hồi, cảnh báo chưa xử lý | Xử lý vấn đề trước khi ảnh hưởng |
| Hằng tháng | Inventory, tài khoản đặc quyền, cấu hình lệch baseline, trạng thái backup | Kiểm soát thay đổi và quyền |
| Hằng quý hoặc theo mức rủi ro | Rà soát RACI, trust store, profile, ngoại lệ, quyền CA và runbook | Xác nhận quản trị còn phù hợp |
| Hằng năm hoặc theo yêu cầu | Diễn tập khôi phục, đánh giá kiến trúc, kiểm toán độc lập, rà soát CP/CPS | Kiểm tra khả năng phục hồi và tuân thủ |

Đây là lịch tham khảo, không phải chuẩn bắt buộc. Root CA offline, CA phát hành chứng chỉ diện rộng hoặc hệ thống phục vụ giao dịch quan trọng có thể cần kiểm soát dày hơn. Các sự kiện như lộ khóa, thay đổi nhà cung cấp, thay thuật toán hoặc phát hiện lỗ hổng phải kích hoạt rà soát ngay, không chờ tới kỳ định sẵn.

## 19. Kiểm tra sức khỏe CA và dịch vụ PKI

Kiểm tra sức khỏe nên bao gồm:
- CA có sẵn sàng và xử lý yêu cầu theo mức dịch vụ không?
- Hàng đợi cấp phát hoặc phê duyệt có bị tồn đọng không?
- Thời gian hệ thống có đồng bộ và đáng tin cậy không?
- Dịch vụ công bố CRL/OCSP có hoạt động không?
- CRL có được phát hành đúng lịch và còn hiệu lực không?
- OCSP responder có trả trạng thái đúng và có phản hồi mới không?
- Chứng chỉ CA trung gian và chứng chỉ dịch vụ có sắp hết hạn không?
- Log có được chuyển tới nơi lưu trữ và có cảnh báo khi gián đoạn không?
- Sao lưu có thành công và có thể khôi phục không?
- Có lỗi xác minh tăng bất thường hoặc thay đổi cấu hình ngoài kế hoạch không?

Kiểm tra cần có ngưỡng và hành động. Ví dụ, cảnh báo CRL sắp hết hiệu lực phải chỉ rõ người nhận, thời gian xử lý và hành động nếu không thể phát hành CRL mới.

## 20. Kiểm tra vòng đời chứng chỉ

Một chương trình kiểm tra định kỳ cần phát hiện:
- Chứng chỉ sắp hết hạn hoặc đã hết hạn.
- Chứng chỉ không có chủ sở hữu.
- Chứng chỉ không còn được sử dụng nhưng vẫn còn hiệu lực.
- Chứng chỉ có SAN hoặc EKU sai mục đích.
- Chứng chỉ được cấp bởi CA không còn được phê duyệt.
- Chứng chỉ có thuật toán hoặc kích thước khóa không còn đáp ứng chính sách.
- Chứng chỉ bị thu hồi nhưng dịch vụ vẫn sử dụng.
- Chứng chỉ mới đã cấp nhưng dịch vụ chưa triển khai.
- Chứng chỉ bị cấp trùng hoặc ánh xạ sai tài khoản.

Thời gian cảnh báo trước hạn nên tính theo thời gian cần để xác minh yêu cầu, phê duyệt, phát hành, triển khai và kiểm tra. Dịch vụ có quy trình thay thế phức tạp cần lead time dài hơn.

Cần kiểm tra cả ngày hết hạn và tình trạng thực tế. Một chứng chỉ còn hạn nhưng đã bị thu hồi hoặc gắn với tài khoản đã vô hiệu hóa vẫn không nên được chấp nhận.

## 21. Kiểm tra trust store và cấu hình xác minh

Định kỳ đối chiếu trust store thực tế với baseline:
- Root CA có được phê duyệt không?
- Có root thử nghiệm hoặc root không rõ nguồn không?
- Root đã bị distrust có xuất hiện lại không?
- Phạm vi trust purpose có rộng hơn yêu cầu không?
- Ứng dụng có trust store riêng đã được kiểm kê không?
- Có cấu hình bỏ qua kiểm tra tên, thời hạn hoặc trạng thái thu hồi không?
- Có chế độ chấp nhận chứng chỉ không hợp lệ trong môi trường sản xuất không?
- Cấu hình thuật toán có còn đáp ứng chính sách?
- Có đường truy cập trực tiếp bỏ qua proxy hoặc điểm xác thực bắt buộc không?

Kết quả cần lưu fingerprint, nguồn phát hiện, thiết bị hoặc dịch vụ, trạng thái baseline, mức rủi ro và hành động xử lý. Không chỉ ghi “đã kiểm tra, không có vấn đề” nếu không có bằng chứng truy xuất được.

## 22. Kiểm tra quyền và hoạt động quản trị

Quyền cần được rà soát theo nguyên tắc quyền tối thiểu:
- Người còn làm việc có đúng quyền cần thiết không?
- Tài khoản đã nghỉ hoặc đổi vai trò đã bị thu hồi chưa?
- Có tài khoản dùng chung hoặc không có chủ sở hữu không?
- Quyền quản trị CA có bị cấp rộng hơn nhiệm vụ không?
- Người phê duyệt có đồng thời thực hiện thao tác bị cấm theo phân tách nhiệm vụ không?
- Quyền truy cập khóa có được kiểm soát riêng với quyền quản trị hệ thống không?
- Quyền nhà cung cấp còn đúng phạm vi hợp đồng không?
- Quyền khẩn cấp có được kiểm kê và kiểm tra audit sau sử dụng không?
- Có đăng nhập hoặc thao tác ngoài giờ, từ nguồn bất thường hoặc không có ticket không?

Rà soát cần xác minh cả quyền được cấu hình và quyền thực tế có thể sử dụng. Danh sách nhóm người dùng không đủ nếu có quyền kế thừa, vai trò lồng nhau hoặc quyền quản trị từ một hệ thống khác.

## 23. Kiểm tra sao lưu và khả năng khôi phục

Sao lưu thành công không đồng nghĩa có thể phục hồi. Chương trình kiểm tra cần:
- Xác định dữ liệu và cấu hình nào phải sao lưu.
- Phân biệt backup khóa CA, cơ sở dữ liệu, log, cấu hình và trust store.
- Xác minh mã hóa và kiểm soát quyền truy cập bản sao lưu.
- Kiểm tra tính toàn vẹn và khả năng đọc.
- Xác minh quy trình nhiều người khi phục hồi khóa nhạy cảm.
- Thử phục hồi trong môi trường kiểm soát.
- Đo thời gian phục hồi và so sánh với mục tiêu dịch vụ.
- Kiểm tra bản phục hồi không đưa root hoặc cấu hình đã bị distrust trở lại.
- Ghi nhận kết quả, lỗi và hành động khắc phục.

Không đưa bí mật khôi phục vào tài liệu hoặc báo cáo. Tài liệu cần chỉ ra quy trình, vai trò và nơi lưu giữ được bảo vệ. Với khóa root, việc phục hồi phải tuân thủ nghi thức và kiểm soát nhiều người đã phê duyệt.

## 24. Kiểm tra log, giám sát và cảnh báo

Nguồn log có thể gồm CA, RA, dịch vụ xác minh, CRL/OCSP responder, hệ thống quản lý thiết bị, proxy, backend và hệ thống quản trị khóa.

Các sự kiện cần theo dõi:
- Tạo, phê duyệt, phát hành và thu hồi chứng chỉ.
- Thay đổi profile hoặc cấu hình CA.
- Thêm/xóa trust anchor.
- Thay đổi quyền hoặc vai trò quản trị.
- Thao tác sử dụng khóa nhạy cảm.
- Lỗi xác minh chứng chỉ tăng bất thường.
- Trạng thái CRL/OCSP lỗi hoặc quá hạn.
- Truy cập khẩn cấp và sử dụng tài khoản đặc quyền.
- Thay đổi cấu hình không có ticket hoặc phê duyệt.
- Sao lưu thất bại hoặc phục hồi ngoài lịch.
- Chứng chỉ bị thu hồi tiếp tục được sử dụng.

Log cần có thời gian đồng bộ, định danh tác nhân, hành động, đối tượng, kết quả và nguồn. Không ghi khóa riêng, PIN, mật khẩu hoặc dữ liệu xác thực bí mật. Phải xác định nơi lưu, quyền truy cập, thời gian lưu giữ và cách bảo vệ tính toàn vẹn.

## 25. Quản lý thay đổi và kiểm soát cấu hình lệch chuẩn

Mọi thay đổi có ảnh hưởng tới trust hoặc xác thực cần được quản lý:
1. Mô tả lý do và phạm vi.
2. Đánh giá tác động tới chứng chỉ, trust store và dịch vụ phụ thuộc.
3. Xác định rủi ro và phương án kiểm thử.
4. Có người phê duyệt phù hợp.
5. Ghi phiên bản cấu hình trước và sau.
6. Triển khai theo giai đoạn nếu phù hợp.
7. Xác minh kết quả và cập nhật inventory.
8. Đóng thay đổi khi có bằng chứng.
9. Nếu thất bại, thực hiện phương án phục hồi đã phê duyệt.

Configuration drift là khác biệt giữa cấu hình thực tế và baseline. Drift có thể xuất hiện do thay đổi khẩn cấp, thao tác thủ công, cập nhật tự động, lỗi đồng bộ hoặc hành vi trái phép.

Không phải mọi drift đều là sự cố bảo mật, nhưng mọi drift cần được phân loại. Sai lệch được phê duyệt phải có thời hạn và chủ sở hữu; sai lệch không rõ nguồn cần được điều tra.

## 26. Quản lý ngoại lệ và chấp nhận rủi ro

Có thể có hệ thống không hỗ trợ profile mới, thiết bị không thể cập nhật hoặc dịch vụ chưa thể thay chứng chỉ trong thời hạn. Ngoại lệ cần được quản lý thay vì để tồn tại ngầm.

Mỗi ngoại lệ cần có:
- Mô tả hệ thống và cấu hình khác baseline.
- Lý do và ràng buộc kỹ thuật/nghiệp vụ.
- Rủi ro cụ thể.
- Biện pháp bù trừ.
- Chủ sở hữu chấp nhận rủi ro.
- Người phê duyệt.
- Ngày bắt đầu và ngày hết hạn.
- Điều kiện chấm dứt ngoại lệ.
- Ngày rà soát tiếp theo.
- Bằng chứng theo dõi.

Ngoại lệ không nên tự gia hạn. Khi hết hạn, phải chuyển thành tuân thủ, được phê duyệt lại với lý do mới hoặc bị ngừng sử dụng. Với root CA bị compromise hoặc khóa riêng bị lộ, ngoại lệ giữ niềm tin cũ cần được xem xét ở mức ứng cứu nghiêm trọng.

## 27. Quản lý nhà cung cấp và dịch vụ bên ngoài

Nếu CA, HSM, OCSP, dịch vụ quản lý chứng chỉ hoặc hệ thống giám sát do nhà cung cấp vận hành, tổ chức vẫn cần xác định trách nhiệm và quyền kiểm soát của mình.

Tài liệu cần nêu:
- Phạm vi dịch vụ và ranh giới trách nhiệm.
- Ai sở hữu khóa, ai có thể sử dụng và ai quản trị thiết bị.
- Cách phê duyệt yêu cầu cấp/thu hồi.
- Quy trình thông báo sự cố và thời hạn phản hồi.
- Quyền kiểm toán và nhận bằng chứng.
- Quy trình thay đổi, bảo trì và nâng cấp.
- Quản lý nhân sự nhà cung cấp và quyền truy cập.
- Vị trí dữ liệu, thời hạn lưu và quy trình xóa.
- Khả năng xuất dữ liệu và chuyển nhà cung cấp.
- Kế hoạch chấm dứt hợp đồng và thu hồi credential.

Không nên mặc định nhà cung cấp chịu toàn bộ trách nhiệm vì họ vận hành thành phần kỹ thuật. Chủ sở hữu dịch vụ vẫn cần xác định ai phê duyệt trust, ai chịu trách nhiệm với danh tính và ai quyết định mức rủi ro chấp nhận.

## 28. Mẫu hồ sơ kiểm tra định kỳ

Một biên bản kiểm tra nên có các trường tối thiểu:

| Trường | Nội dung |
|---|---|
| Review ID | Mã lần kiểm tra |
| Phạm vi | CA, trust store, dịch vụ hoặc nhóm chứng chỉ |
| Kỳ kiểm tra | Ngày bắt đầu và kết thúc |
| Người thực hiện | Danh tính và vai trò |
| Người xác minh | Người kiểm tra độc lập nếu cần |
| Baseline version | Phiên bản chuẩn dùng để so sánh |
| Nguồn bằng chứng | Log, inventory, cấu hình, kết quả kiểm tra |
| Hạng mục | Nội dung kiểm tra cụ thể |
| Kết quả | Pass, Fail, Not Applicable hoặc Unknown |
| Phát hiện | Mô tả sai lệch và bằng chứng |
| Mức độ | Phân loại theo rủi ro |
| Hành động | Việc cần làm và biện pháp tạm thời |
| Chủ sở hữu | Người/đội chịu trách nhiệm |
| Hạn xử lý | Ngày cần hoàn thành |
| Trạng thái | Open, In Progress, Resolved, Accepted |
| Phê duyệt | Người chấp nhận kết quả hoặc ngoại lệ |

Không dùng trạng thái “Pass” nếu chưa có bằng chứng. “Unknown” là kết quả có ý nghĩa: nó cho biết tổ chức chưa đủ dữ liệu và cần một hành động để xác minh.

## 29. Chỉ số vận hành và tiêu chí hoàn thành

Chỉ số nên phản ánh rủi ro và khả năng kiểm soát, không chỉ số lượng hoạt động.

Ví dụ:
- Tỷ lệ chứng chỉ có chủ sở hữu rõ ràng.
- Tỷ lệ chứng chỉ được gia hạn trước ngưỡng cảnh báo.
- Số chứng chỉ quá hạn đang được dịch vụ sử dụng.
- Số chứng chỉ bị thu hồi nhưng còn được chấp nhận.
- Tỷ lệ trust store đã đối chiếu với baseline.
- Số root không được phê duyệt được phát hiện.
- Tỷ lệ quyền CA được rà soát đúng hạn.
- Số tài khoản đặc quyền không có người sở hữu.
- Tỷ lệ bản sao lưu có phục hồi thử thành công.
- Tuổi của phát hiện cấu hình lệch chuẩn.
- Số ngoại lệ quá hạn.
- Thời gian phát hiện và xử lý lỗi CRL/OCSP.
- Tỷ lệ runbook quan trọng đã được diễn tập.

Mỗi chỉ số cần có định nghĩa, nguồn dữ liệu, chủ sở hữu, chu kỳ báo cáo và ngưỡng hành động. Không tối ưu số liệu bằng cách loại khỏi mẫu số các thiết bị ngoại tuyến hoặc chứng chỉ chưa được inventory mà không công bố rõ phạm vi.

## 30. Ví dụ kế hoạch kiểm tra một quý

Một kế hoạch quý có thể tổ chức theo các hoạt động sau:

| Giai đoạn | Hoạt động | Đầu ra |
|---|---|---|
| Đầu kỳ | Xác nhận phạm vi, chủ sở hữu và baseline | Danh sách tài sản và kế hoạch |
| Tuần đầu | Kiểm tra chứng chỉ sắp hết hạn, CRL/OCSP và lỗi dịch vụ | Báo cáo vận hành |
| Tuần tiếp | Rà soát trust store, root CA và cấu hình xác minh | Danh sách drift và root cần xử lý |
| Giữa kỳ | Rà soát quyền CA, RA và tài khoản khẩn cấp | Biên bản quyền và hành động |
| Cuối kỳ | Kiểm tra backup/restore và một số runbook trọng yếu | Kết quả diễn tập |
| Kết thúc | Đóng phát hiện, đánh giá ngoại lệ và phê duyệt rủi ro còn lại | Báo cáo kỳ và kế hoạch tiếp theo |

Lịch thực tế cần điều chỉnh theo mức rủi ro và yêu cầu tuân thủ. Root CA offline hoặc hệ thống xác thực cho dịch vụ trọng yếu có thể cần nghi thức kiểm tra riêng và người chứng kiến độc lập.

## 31. Tình huống luyện tập

**Tình huống 1: Tài liệu ghi một CA nhưng hệ thống đang dùng CA khác**

Sơ đồ kiến trúc ghi Issuing CA A, nhưng kiểm tra cấu hình dịch vụ cho thấy chứng chỉ mới được cấp bởi Issuing CA B. Có thể chỉ sửa tên trong sơ đồ không?

Chưa đủ. Cần xác minh CA B đã được phê duyệt chưa, profile và trust path có phù hợp không, thay đổi được thực hiện bởi ai và dịch vụ nào phụ thuộc. Sau khi phân loại, cập nhật baseline/as-built, inventory, phê duyệt và audit trail.

**Tình huống 2: Chứng chỉ không có chủ sở hữu**

Inventory phát hiện nhiều chứng chỉ đang hoạt động nhưng không xác định được đội chịu trách nhiệm. Nên xử lý thế nào?

Gắn phát hiện với từng chứng chỉ, truy vết dịch vụ và nguồn cấp, yêu cầu xác nhận từ chủ ứng dụng/hạ tầng và đặt thời hạn. Nếu không tìm được chủ sở hữu hoặc mục đích hợp lệ, đánh giá việc thay thế hoặc thu hồi theo quy trình, tránh xóa ngay gây gián đoạn.

**Tình huống 3: Một người vừa phê duyệt vừa thực hiện thao tác CA**

Một quản trị viên có quyền duyệt yêu cầu và trực tiếp phát hành chứng chỉ. Điều này có luôn bị cấm không?

Không phải mọi hoạt động đều có cùng mức kiểm soát, nhưng với thao tác nhạy cảm, việc một người tự yêu cầu, phê duyệt và thực hiện làm mất tính độc lập. Cần áp dụng phân tách nhiệm vụ hoặc kiểm soát bù trừ được phê duyệt và kiểm toán.

**Tình huống 4: Kiểm tra định kỳ báo Pass nhưng không có bằng chứng**

Báo cáo ghi “đã kiểm tra trust store, không có vấn đề” nhưng không có danh sách thiết bị, fingerprint hay nguồn dữ liệu. Có thể chấp nhận không?

Không nên ghi Pass. Kết quả phải chuyển thành Unknown hoặc chưa đủ bằng chứng, sau đó xác định phạm vi, thu thập dữ liệu và thực hiện lại kiểm tra có thể truy xuất.

**Tình huống 5: Backup thành công nhưng chưa từng phục hồi thử**

Dashboard báo tất cả backup PKI thành công trong nhiều tháng. Có đủ cơ sở kết luận khả năng khôi phục tốt không?

Không. Backup thành công chỉ chứng minh dữ liệu đã được sao lưu theo tác vụ. Cần phục hồi thử trong môi trường kiểm soát, kiểm tra tính toàn vẹn, quyền truy cập, khả năng dùng lại và thời gian phục hồi.

**Tình huống 6: Ngoại lệ đã hết hạn**

Một hệ thống cũ được miễn yêu cầu thuật toán mới. Ngày hết hạn ngoại lệ đã qua nhưng hệ thống vẫn hoạt động. Cần làm gì?

Ghi nhận ngoại lệ quá hạn, đánh giá rủi ro hiện tại, thông báo chủ sở hữu và người chấp nhận rủi ro, rồi yêu cầu nâng cấp, ngừng sử dụng hoặc phê duyệt ngoại lệ mới có thời hạn. Không tự coi ngoại lệ cũ còn hiệu lực.

**Tình huống 7: Nhà cung cấp vận hành CA nhưng hợp đồng không nêu quyền kiểm toán**

Nhà cung cấp thực hiện cấp và thu hồi chứng chỉ, nhưng tổ chức không thể nhận log hoặc bằng chứng. Vấn đề là gì?

Trách nhiệm và khả năng giám sát chưa được quy định đủ. Cần làm rõ quyền kiểm toán, thời hạn cung cấp log, thông báo sự cố, quyền phê duyệt và cách xác minh kết quả trong hợp đồng hoặc phụ lục vận hành.

**Tình huống 8: Cấu hình lệch baseline sau thay đổi khẩn cấp**

Đội vận hành thay trust store để khắc phục sự cố nhưng chưa cập nhật tài liệu và chưa có thời hạn ngoại lệ. Cần làm gì sau khi dịch vụ ổn định?

Tạo hồ sơ thay đổi hồi tố theo quy trình khẩn cấp, ghi lý do và người phê duyệt, so sánh trạng thái thực tế với baseline, đánh giá rủi ro, cập nhật tài liệu và đặt thời hạn để hợp thức hóa hoặc hoàn nguyên thay đổi.

## 32. Checklist tài liệu hóa và kiểm tra định kỳ

Trước khi xác nhận chương trình vận hành PKI đầy đủ, hãy kiểm tra:

- Có CP/CPS hoặc tài liệu chính sách và thực hành tương đương không?
- Có sơ đồ kiến trúc, miền tin cậy và luồng xác thực cập nhật không?
- Baseline được phân biệt với cấu hình thực tế và có phiên bản không?
- Có hồ sơ CA, root, khóa, profile và trust store không?
- Certificate inventory có chủ sở hữu, mục đích và thời hạn không?
- Quy trình enrollment, gia hạn, thay thế và thu hồi có rõ không?
- Có mô tả bảo vệ khóa và nơi lưu bí mật mà không ghi giá trị bí mật không?
- RACI có người chịu trách nhiệm cuối cùng và phân tách nhiệm vụ không?
- Có quy trình quyền khẩn cấp và rà soát sau sử dụng không?
- Runbook có điều kiện tiên quyết, bước xác minh và điểm dừng không?
- Lịch kiểm tra dựa trên rủi ro và có kiểm tra theo sự kiện không?
- Có đối chiếu trust store và phát hiện cấu hình lệch baseline không?
- Có kiểm tra CRL/OCSP, thời hạn chứng chỉ và trạng thái thu hồi không?
- Có kiểm tra quyền, log, backup và khả năng restore không?
- Phát hiện có chủ sở hữu, hạn xử lý và bằng chứng đóng không?
- Ngoại lệ có người chấp nhận rủi ro và ngày hết hạn không?
- Nhà cung cấp có trách nhiệm và quyền kiểm toán được ghi rõ không?
- Chỉ số có định nghĩa, nguồn dữ liệu và ngưỡng hành động không?
- Runbook và kế hoạch khôi phục đã được diễn tập chưa?
- Tài liệu được rà soát sau thay đổi lớn và có lịch cập nhật tiếp theo không?

## 33. Quy trình ra quyết định

Khi xây dựng hoặc rà soát tài liệu vận hành PKI, hãy thực hiện theo trình tự:

1. **Xác định phạm vi:** liệt kê CA, trust store, chứng chỉ, dịch vụ, người dùng và nhà cung cấp liên quan.
2. **Thu thập trạng thái thực tế:** lấy cấu hình và inventory từ nguồn có thẩm quyền; ghi ngày và nguồn dữ liệu.
3. **Đối chiếu baseline:** phân biệt thiết kế, cấu hình được phê duyệt và trạng thái đang chạy.
4. **Tài liệu hóa vòng đời:** mô tả enrollment, cấp, gia hạn, thu hồi, thay thế và xử lý credential bị lộ.
5. **Phân công trách nhiệm:** lập RACI, chỉ định chủ sở hữu, người dự phòng và phân tách nhiệm vụ.
6. **Chuẩn hóa runbook:** ghi điều kiện, bước thực hiện, phê duyệt, điểm dừng và bằng chứng.
7. **Thiết kế lịch kiểm tra:** chọn tần suất theo mức rủi ro, mức độ quan trọng và tốc độ thay đổi.
8. **Thu thập bằng chứng:** lưu kết quả kiểm tra, log, inventory, fingerprint và xác nhận có thể truy xuất.
9. **Xử lý phát hiện:** phân loại rủi ro, giao chủ sở hữu, đặt hạn và theo dõi tới khi đóng.
10. **Quản lý ngoại lệ:** ghi lý do, biện pháp bù trừ, người chấp nhận và ngày hết hạn.
11. **Rà soát và cập nhật:** cập nhật tài liệu sau thay đổi, sự cố, diễn tập hoặc thay đổi trách nhiệm.
12. **Kiểm toán:** xác nhận tài liệu phản ánh thực tế và các kiểm soát có bằng chứng vận hành.

Tài liệu hóa cấu hình, trách nhiệm và kiểm tra định kỳ tạo nên khả năng vận hành có thể kiểm chứng cho hệ thống PKI. Baseline cho biết tổ chức đã phê duyệt điều gì; inventory và kiểm tra as-built cho biết điều gì thực sự đang chạy; RACI và runbook chỉ rõ ai thực hiện và ai chịu trách nhiệm; bằng chứng kiểm tra cho thấy kiểm soát có hoạt động hay không. Khi các thành phần này được cập nhật cùng vòng đời chứng chỉ và thay đổi kiến trúc, tổ chức có thể phát hiện sai lệch sớm, xử lý sự cố nhất quán và duy trì mức tin cậy phù hợp.
