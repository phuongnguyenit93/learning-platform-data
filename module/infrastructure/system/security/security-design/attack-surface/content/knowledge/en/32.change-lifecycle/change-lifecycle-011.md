# Remove stale DNS

## Bối cảnh

DNS là lớp định tuyến tên miền tới địa chỉ hoặc dịch vụ. Trong quá trình phát triển, triển khai, di chuyển và ngừng hệ thống, bản ghi DNS thường được tạo nhanh nhưng ít được rà soát khi tài sản bị thay thế. Một hostname cũ có thể tiếp tục trỏ tới IP đã được cấp lại, một CNAME có thể trỏ tới dịch vụ cloud đã bị xóa, hoặc một bản ghi wildcard có thể mở rộng phạm vi phân giải ngoài dự kiến.

Stale DNS là bản ghi không còn phục vụ mục đích hiện tại, không còn chủ sở hữu hoặc không còn khớp với vòng đời tài sản. Một trường hợp nguy hiểm là dangling DNS: bản ghi vẫn trỏ tới tài nguyên đích không còn được chủ sở hữu kiểm soát. Kẻ tấn công có thể đăng ký hoặc tạo lại tài nguyên đích theo cơ chế của nhà cung cấp, sau đó phục vụ nội dung dưới hostname hợp pháp của tổ chức. Rủi ro này thường được gọi là subdomain takeover.

Loại bỏ bản ghi cũ giúp thu hẹp bề mặt tấn công, tránh định tuyến tới tài sản không còn quản lý và giảm khả năng chiếm quyền hostname. Tuy nhiên, xóa DNS có thể làm gián đoạn ứng dụng, email, xác minh tên miền hoặc tích hợp của đối tác. Vì vậy, cần xác minh trạng thái bản ghi, chủ sở hữu và phụ thuộc trước khi thay đổi; sau thay đổi phải kiểm tra kết quả trên máy chủ DNS có thẩm quyền và theo dõi ảnh hưởng trong thời gian phù hợp với TTL.

## Kết quả cần đạt

Sau bài học, người học có thể:

- Nhận diện bản ghi DNS cũ, không có chủ sở hữu và bản ghi trỏ tới tài nguyên không còn được kiểm soát.
- Phân biệt stale DNS với dangling DNS và hiểu nguy cơ subdomain takeover.
- Thu thập bằng chứng, xác định phụ thuộc và đánh giá tác động trước khi xóa.
- Lập trình tự ngừng dịch vụ, loại bỏ bản ghi và giải phóng tài nguyên an toàn.
- Xác minh thay đổi, xử lý cache DNS và ngăn bản ghi cũ tái xuất hiện.

## 1. DNS nằm trong bề mặt tấn công như thế nào?

Một tên miền có thể dẫn tới website, API, cổng quản trị, VPN, hệ thống email, dịch vụ xác minh hoặc nền tảng của nhà cung cấp. Mỗi bản ghi công khai là một phần của bản đồ truy cập. Bản ghi cũ có thể tiết lộ tên hệ thống nội bộ, tạo đường dẫn tới tài nguyên không còn được bảo vệ hoặc khiến người dùng kết nối tới đích không mong muốn.

Một số loại bản ghi thường cần rà soát:

| Loại bản ghi | Chức năng | Rủi ro khi lỗi thời |
|---|---|---|
| A / AAAA | Ánh xạ hostname tới địa chỉ IPv4 / IPv6 | Trỏ tới IP cũ, IP được cấp lại hoặc dịch vụ không còn thuộc tổ chức |
| CNAME | Bí danh trỏ tới hostname khác | Đích cloud hoặc SaaS đã bị xóa nhưng alias vẫn còn |
| NS | Chỉ định máy chủ DNS có thẩm quyền cho zone hoặc delegation | Delegation cũ có thể chuyển quyền kiểm soát một nhánh tên miền |
| MX | Chỉ định máy chủ nhận email | Email có thể đi tới hệ thống cũ hoặc nhà cung cấp không còn được quản lý |
| TXT | Lưu dữ liệu xác minh, SPF, DKIM, DMARC và thông tin tích hợp | Token xác minh cũ hoặc chính sách email lỗi thời có thể tồn tại lâu |
| SRV | Công bố dịch vụ và cổng | Client có thể tiếp tục tìm tới dịch vụ đã ngừng |
| CAA | Giới hạn tổ chức phát hành chứng thư | Chính sách cũ có thể không còn phản ánh nhà cung cấp được phép |
| PTR | Ánh xạ địa chỉ IP về hostname | Reverse DNS sai lệch có thể ảnh hưởng kiểm tra và vận hành |

Không phải mọi bản ghi cũ đều có thể xóa ngay. Một TXT có thể được dùng để chứng minh quyền sở hữu cho một nhà cung cấp; một MX có thể phục vụ luồng email chuyển tiếp; một NS có thể là delegation của zone con vẫn hoạt động. Cần xác định mục đích trước khi thay đổi.

## 2. Phân biệt stale record và dangling record

**Stale record** là bản ghi không còn cần thiết hoặc thông tin đích không còn khớp với thiết kế hiện tại. Ví dụ, tên `old-api.example.com` vẫn trỏ tới máy chủ đã ngừng vận hành. Nếu máy chủ đã được thu hồi và IP được trả lại pool, bản ghi có thể dẫn người dùng tới một chủ thể khác trong tương lai.

**Dangling record** là bản ghi tham chiếu tới đích không còn tồn tại hoặc không còn được tổ chức kiểm soát, trong khi bản ghi DNS vẫn được công bố. Ví dụ, CNAME trỏ tới một ứng dụng trên nền tảng SaaS đã bị xóa. Nếu nền tảng cho phép người khác đăng ký lại định danh tương ứng, kẻ tấn công có thể chiếm đích và phục vụ nội dung dưới hostname của tổ chức.

**Subdomain takeover** xảy ra khi kẻ tấn công chiếm được tài nguyên đích của một bản ghi dangling và khiến hostname thuộc tổ chức trỏ tới nội dung do họ kiểm soát. Tùy ứng dụng, hậu quả có thể gồm phishing dưới tên miền đáng tin cậy, phát tán nội dung độc hại, thu thập thông tin xác thực, lạm dụng cookie hoặc vượt qua một số cơ chế tin cậy dựa trên hostname.

Một bản ghi trả về NXDOMAIN không tự động chứng minh rằng bản ghi cha đã an toàn. Cần kiểm tra chuỗi CNAME, delegation, wildcard, trạng thái tài nguyên ở nhà cung cấp và khả năng một bên khác đăng ký lại đích. Ngược lại, một đích đang phản hồi cũng không chứng minh nó thuộc quyền kiểm soát của tổ chức; cần đối chiếu chủ sở hữu và tài khoản nhà cung cấp.

## 3. Phát hiện bản ghi cần xem xét

Nguồn kiểm kê nên kết hợp:

- Zone file và cấu hình DNS có thẩm quyền từ từng nhà cung cấp.
- Danh sách tên miền đã đăng ký, subdomain và delegation.
- CMDB hoặc inventory liên kết hostname với ứng dụng, IP, cloud resource và chủ sở hữu.
- Cloud inventory, cấu hình load balancer, storage, CDN, container ingress và dịch vụ SaaS.
- DNS query log, resolver log, web access log và telemetry ứng dụng.
- Hồ sơ thay đổi, ticket triển khai, kế hoạch di chuyển và biên bản ngừng dịch vụ.
- Kết quả rà soát bề mặt Internet và dữ liệu chứng thư số.

So sánh bản ghi với tài sản hiện hữu để tìm các trường hợp: không có chủ sở hữu, đích không phân giải, đích trả lỗi của nhà cung cấp, IP không còn thuộc tổ chức, CNAME trỏ tới tài nguyên đã xóa, NS trỏ tới máy chủ không còn quản lý hoặc tên miền không có hoạt động trong thời gian dài.

Không dùng riêng việc “không thấy truy vấn gần đây” để kết luận bản ghi không còn cần thiết. Một dịch vụ khẩn cấp, hệ thống theo mùa hoặc tích hợp ít sử dụng có thể không có lưu lượng trong thời gian quan sát. Cần kết hợp dữ liệu vận hành với xác nhận của chủ sở hữu.

## 4. Xác minh và đánh giá tác động

Với mỗi bản ghi ứng viên, thu thập các thông tin sau:

1. Tên đầy đủ, loại bản ghi, giá trị, TTL, zone và máy chủ DNS có thẩm quyền.
2. Chủ sở hữu kỹ thuật, ứng dụng, môi trường và mục đích nghiệp vụ.
3. Tài nguyên đích, tài khoản cloud hoặc nhà cung cấp sở hữu tài nguyên đó.
4. Trạng thái tài nguyên: đang hoạt động, đã ngừng, đã xóa, hết hạn hay không xác định.
5. Lưu lượng và client phụ thuộc, bao gồm client nội bộ, đối tác và tác vụ tự động.
6. Quan hệ với chứng thư TLS, email, SSO, xác minh tên miền và các bản ghi liên quan.
7. Bằng chứng cho thấy đích có thể bị bên khác đăng ký hoặc kiểm soát lại.

Kiểm tra từ máy chủ DNS có thẩm quyền để phân biệt dữ liệu gốc với kết quả cache của resolver. Lần theo CNAME đến đích cuối cùng, xác định nhà cung cấp và kiểm tra trạng thái tài nguyên qua kênh quản trị được tổ chức ủy quyền. Không thử đăng ký hoặc chiếm tài nguyên của bên thứ ba để “xác minh” takeover; dùng bằng chứng cấu hình, trạng thái tài khoản và quy trình xác minh an toàn của nhà cung cấp.

Đánh giá tác động theo phạm vi tên miền, loại dịch vụ, lượng người dùng, dữ liệu và mức tin cậy mà hostname có được. Bản ghi trỏ tới cổng đăng nhập hoặc API có thể tạo tác động lớn hơn một hostname thử nghiệm không được sử dụng. Một bản ghi MX hoặc NS có thể ảnh hưởng nhiều hệ thống hơn một A record đơn lẻ.

## 5. Lập kế hoạch loại bỏ an toàn

Trước khi xóa, xác nhận rằng chủ sở hữu dịch vụ đã chấp thuận và các client phụ thuộc có kế hoạch chuyển đổi. Đối với dịch vụ đang được ngừng theo lịch, lập thứ tự thay đổi rõ ràng:

1. Xác định client, tích hợp, chứng thư, redirect, email và automation đang dùng hostname.
2. Thông báo thời điểm thay đổi và cung cấp hostname thay thế nếu cần.
3. Chuyển client sang đích mới hoặc ngừng truy cập theo kế hoạch.
4. Xác minh lưu lượng tới hostname cũ đã giảm về mức chấp nhận được và không còn phụ thuộc quan trọng.
5. Xóa bản ghi DNS cũ khỏi zone có thẩm quyền.
6. Xác minh câu trả lời DNS và theo dõi lỗi sau thay đổi.
7. Chỉ giải phóng tài nguyên đích sau khi đã loại bỏ tham chiếu DNS có thể cho phép người khác chiếm lại hostname.

Trình tự có thể khác với bản ghi dangling đã được xác nhận. Nếu CNAME đang trỏ tới tài nguyên bên ngoài không còn được kiểm soát và có nguy cơ takeover, hãy ưu tiên gỡ tham chiếu DNS theo quy trình ứng phó thay đổi khẩn cấp, sau đó hoàn tất điều tra và cập nhật hồ sơ. Không trì hoãn việc loại bỏ một đường takeover đã xác nhận chỉ để chờ chu kỳ bảo trì thông thường.

Với bản ghi đang hoạt động nhưng cần di chuyển, có thể giảm TTL trước thời điểm chuyển đổi để rút ngắn thời gian cache giữ giá trị cũ. Việc giảm TTL cần thực hiện đủ sớm để resolver nhận TTL mới trước khi đổi bản ghi. TTL thấp không xóa cache đã được lưu theo TTL trước đó và không bảo đảm mọi client tuân thủ chuẩn DNS.

## 6. Thực hiện thay đổi và kiểm soát quyền

Thay đổi phải đi qua tài khoản quản trị DNS được bảo vệ MFA, quyền tối thiểu và quy trình phê duyệt phù hợp. Ghi nhận zone, record set, giá trị cũ, giá trị mới, người yêu cầu, người phê duyệt, thời điểm và lý do. Với thay đổi tự động, lưu phiên bản cấu hình hoặc commit để có thể truy nguyên.

Trước khi xóa, xuất hoặc lưu bản ghi hiện tại theo cơ chế quản lý cấu hình của tổ chức. Xác định kế hoạch rollback nếu phát hiện phụ thuộc bị bỏ sót. Không khôi phục lại một CNAME dangling tới tài nguyên có thể bị bên khác chiếm; trong trường hợp đó, rollback phải dùng đích đã được xác minh thuộc quyền kiểm soát của tổ chức.

Nếu cần xóa nhiều bản ghi, chia thành nhóm theo zone, ứng dụng hoặc chủ sở hữu. Thực hiện theo từng đợt, xác minh sau mỗi đợt và giữ khả năng dừng khi có lỗi. Các bản ghi NS, MX, TXT xác minh tên miền và CAA thường có tác động rộng; yêu cầu rà soát kỹ hơn trước khi thay đổi.

## 7. Xác minh sau khi xóa

Sau thay đổi, kiểm tra ít nhất:

- Máy chủ DNS có thẩm quyền không còn trả về bản ghi đã xóa.
- Các resolver quan trọng trả kết quả phù hợp sau khi cache hết hạn.
- Chuỗi CNAME hoặc delegation không còn trỏ tới tài nguyên không được kiểm soát.
- Ứng dụng, API, email, xác minh tên miền và tích hợp phụ thuộc vẫn hoạt động theo thiết kế.
- Không xuất hiện hostname thay thế hoặc bản ghi tự động được tái tạo ngoài dự kiến.
- Log ứng dụng, DNS và giám sát không cho thấy lỗi tăng bất thường.

Lưu ý rằng xóa bản ghi khỏi zone không làm mất hiệu lực ngay mọi cache. Resolver có thể giữ câu trả lời cũ tới khi TTL hết hạn; một số client có thể cache lâu hơn hoặc dùng DNS riêng. Theo dõi trong khoảng thời gian phù hợp với TTL trước và sau thay đổi, mức quan trọng của dịch vụ và hành vi client.

Nếu phát hiện gián đoạn, xác định nguyên nhân trước khi khôi phục. Có thể cần khôi phục một bản ghi hợp lệ, cập nhật client hoặc sửa cấu hình ứng dụng. Không khôi phục một tham chiếu dangling chỉ để làm dịch vụ phản hồi tạm thời.

## 8. Ngăn stale DNS tái xuất hiện

DNS cần được quản lý cùng vòng đời tài sản. Khi tạo hostname, yêu cầu metadata gồm chủ sở hữu, ứng dụng, môi trường, mục đích, tài nguyên đích và ngày rà soát. Khi tạo hoặc xóa tài nguyên cloud, pipeline cần kiểm tra các record phụ thuộc. Khi ngừng dịch vụ, checklist decommission phải có bước xử lý DNS, chứng thư, redirect, secrets và inventory.

Các biện pháp phòng ngừa hữu ích:

- Quản lý zone dưới dạng cấu hình có phiên bản và kiểm soát thay đổi.
- Tự động phát hiện record không khớp với cloud inventory hoặc tài khoản nhà cung cấp.
- Gắn nhãn chủ sở hữu và thời hạn rà soát cho hostname tạm thời.
- Kiểm tra dangling CNAME và delegation định kỳ.
- Giới hạn quyền tạo, sửa và xóa bản ghi; bật audit log.
- Tích hợp DNS với quy trình cấp phát và thu hồi tài nguyên.
- Rà soát wildcard record và các bản ghi dùng cho xác minh tên miền.
- Có cảnh báo khi đích của record bị xóa hoặc chuyển quyền sở hữu.

Không nên xóa tự động chỉ dựa trên tuổi bản ghi hoặc không có query log. Tự động hóa nên tạo ứng viên, thu thập bằng chứng và yêu cầu xác nhận theo chính sách. Chỉ tự động xóa khi tổ chức có quy tắc rõ, phạm vi nhỏ, khả năng rollback an toàn và đã kiểm thử trên loại bản ghi tương ứng.

## 9. Ví dụ: CNAME tới dịch vụ đã ngừng

Một nhóm sản phẩm tạo `preview.example.com` dưới dạng CNAME trỏ tới một ứng dụng preview trên nền tảng SaaS. Sau khi dự án kết thúc, nhóm xóa ứng dụng ở nhà cung cấp nhưng quên xóa CNAME. Zone DNS vẫn công bố alias. Một bên khác có thể tạo tài nguyên mới với định danh tương ứng nếu nhà cung cấp cho phép đăng ký lại.

Đội bảo mật phát hiện đích trả về trạng thái không còn được cấu hình. Họ đối chiếu inventory, xác nhận chủ sở hữu dự án và kiểm tra tài khoản SaaS để xác nhận ứng dụng đã bị xóa. Vì hostname không còn mục đích sử dụng và có nguy cơ takeover, đội DNS gỡ CNAME theo quy trình khẩn cấp, xác minh authoritative answer và kiểm tra các resolver quan trọng. Sau đó, họ cập nhật inventory, đóng ticket với bằng chứng và bổ sung kiểm tra dangling CNAME vào quy trình decommission.

Nếu hostname vẫn được sử dụng bởi một nhóm khác, đội xử lý phải xác minh phụ thuộc và chuyển dịch vụ sang đích được kiểm soát trước khi hoàn tất thay đổi. Không coi việc một nhóm dự án đã ngừng hoạt động là bằng chứng rằng hostname không còn người dùng.

## 10. Bằng chứng và chỉ số vận hành

Mỗi bản ghi được xử lý nên lưu: tên và loại record, zone, giá trị trước/sau, TTL, tài nguyên đích, chủ sở hữu, nguồn phát hiện, bằng chứng trạng thái đích, đánh giá tác động, phê duyệt, thời gian thay đổi, kết quả authoritative lookup và kết quả theo dõi sau thay đổi.

Theo dõi các chỉ số sau:

- Số bản ghi không có chủ sở hữu hoặc không gắn với tài sản trong inventory.
- Số dangling CNAME, delegation hoặc record trỏ tới tài nguyên đã xóa.
- Thời gian từ phát hiện tới xác nhận và loại bỏ dangling record.
- Tỷ lệ thay đổi DNS có chủ sở hữu, phê duyệt và bằng chứng sau xử lý.
- Số lần gián đoạn do xóa nhầm bản ghi và thời gian khôi phục.
- Tỷ lệ record tạm thời được rà soát hoặc tự động hết hạn đúng quy trình.
- Số tài nguyên cloud được giải phóng khi vẫn còn DNS tham chiếu.

Chỉ số không nên khuyến khích xóa càng nhiều càng tốt. Mục tiêu là giảm bản ghi không còn cần thiết mà không làm hỏng dịch vụ hợp lệ. Theo dõi cả số lượng stale record giảm và số sự cố do thay đổi để đánh giá chất lượng.

## 11. Sai lầm thường gặp

**Xóa theo tuổi bản ghi.** Bản ghi lâu năm vẫn có thể phục vụ hệ thống quan trọng. Cần xác nhận chủ sở hữu, phụ thuộc và lưu lượng.

**Chỉ kiểm tra phân giải DNS.** Một CNAME có thể phân giải nhưng đích vẫn do bên khác kiểm soát. Cần xác minh quyền sở hữu tài nguyên tại nhà cung cấp.

**Giải phóng tài nguyên trước khi gỡ DNS.** Nếu hostname còn trỏ tới tài nguyên cloud hoặc SaaS đã được giải phóng, người khác có thể đăng ký lại đích và chiếm hostname.

**Tin rằng TTL bằng thời gian lan truyền chính xác.** Resolver và client có thể cache khác nhau. Phải xác minh trên nhiều resolver và theo dõi ứng dụng.

**Không quản lý bản ghi tự động.** Pipeline có thể tạo lại record sau khi đội vận hành xóa thủ công. Cần sửa nguồn cấu hình hoặc quy trình cấp phát.

## 12. Checklist loại bỏ

- [ ] Bản ghi đã được đối chiếu với zone có thẩm quyền và inventory.
- [ ] Chủ sở hữu, mục đích và phụ thuộc của hostname đã được xác minh.
- [ ] Tài nguyên đích và quyền kiểm soát tại nhà cung cấp đã được kiểm tra.
- [ ] Nguy cơ dangling DNS hoặc subdomain takeover đã được đánh giá.
- [ ] Các client và tích hợp phụ thuộc có kế hoạch chuyển đổi hoặc ngừng.
- [ ] Thay đổi có phê duyệt, bản ghi giá trị cũ và phương án rollback an toàn.
- [ ] Bản ghi đã được xóa trước khi giải phóng tài nguyên có thể bị chiếm lại.
- [ ] Authoritative DNS và resolver quan trọng đã được kiểm tra sau thay đổi.
- [ ] Ứng dụng, email, chứng thư và tích hợp liên quan đã được giám sát.
- [ ] Inventory, tài liệu và quy trình decommission đã được cập nhật.

## 13. Bài tập áp dụng

Một tổ chức rà soát zone công khai và tìm thấy ba bản ghi: `old-api.example.com` là A record trỏ tới IP cloud đã trả về pool; `files.example.com` là CNAME tới một dịch vụ lưu trữ SaaS đã bị xóa; `mail.example.com` là MX record không có query log trong 45 ngày. Cả ba bản ghi đều không có chủ sở hữu rõ ràng trong inventory.

Hãy lập kế hoạch xử lý:

1. Xác định nguồn dữ liệu cần kiểm tra cho từng bản ghi và cách xác minh quyền kiểm soát đích.
2. Phân tích rủi ro nếu IP được cấp lại hoặc tài nguyên SaaS có thể được đăng ký lại.
3. Xác định thông tin cần có trước khi quyết định với MX record.
4. Sắp xếp thứ tự xử lý, người chịu trách nhiệm, cách thông báo và phương án rollback.
5. Viết các bước xác minh sau khi xóa và cách cập nhật quy trình decommission.

Không kết luận rằng MX đã lỗi thời chỉ vì không có query log. Hãy tìm xác nhận từ chủ sở hữu email, nhà cung cấp và cấu hình mail flow trước khi thay đổi. Với hai record trỏ tới tài nguyên không còn được kiểm soát, ưu tiên xác minh và loại bỏ tham chiếu có nguy cơ takeover.

## Kết luận

Loại bỏ stale DNS là một phần của quản lý vòng đời tài sản và giảm bề mặt tấn công. Hãy kiểm kê record từ nguồn có thẩm quyền, xác minh đích và phụ thuộc, xử lý dangling record kịp thời, phối hợp thứ tự gỡ DNS với giải phóng tài nguyên, rồi kiểm tra kết quả sau thay đổi. Gắn chủ sở hữu và kiểm tra DNS vào quy trình cấp phát, di chuyển và ngừng dịch vụ để tránh các tham chiếu cũ quay trở lại.
