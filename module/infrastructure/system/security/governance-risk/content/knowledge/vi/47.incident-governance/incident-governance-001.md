# Phạm vi quản trị sự cố

Một cảnh báo đăng nhập bất thường có thể chỉ liên quan đến một tài khoản, nhưng cũng có thể là dấu hiệu của việc chiếm quyền trên nhiều hệ thống. Một máy chủ bị mã hóa có thể gây gián đoạn một ứng dụng, kéo theo ảnh hưởng đến quy trình bán hàng, dữ liệu khách hàng, nhà cung cấp và nghĩa vụ thông báo. Nếu tổ chức không xác định rõ phạm vi quản trị sự cố, các nhóm có thể bỏ sót tài sản bị ảnh hưởng, điều tra trùng lặp, chậm chuyển cấp hoặc đưa ra quyết định dựa trên thông tin không đầy đủ.

**Phạm vi quản trị sự cố (incident governance scope)** xác định những loại sự kiện và sự cố, tài sản, dữ liệu, dịch vụ, đơn vị, bên thứ ba, địa bàn, hoạt động và quyết định nào thuộc hệ thống quản trị sự cố của tổ chức. Phạm vi cũng làm rõ ranh giới trách nhiệm, các trường hợp cần phối hợp với quy trình khác, điều kiện mở rộng phạm vi và các giới hạn đã được chấp thuận.

Trong module SECURITY_GOVERNANCE_RISK, xác định phạm vi sự cố giúp kết nối nhận diện tài sản, đánh giá tác động, khẩu vị rủi ro, nghĩa vụ tuân thủ, kiểm soát vận hành và bằng chứng. Tổ chức cần biết sự cố nào phải được quản lý, ai có quyền điều phối, nguồn lực nào có thể được huy động, thông tin nào cần bảo vệ và khi nào phải chuyển cấp. Bài học tập trung vào cách xây dựng phạm vi rõ ràng, có thể áp dụng nhất quán và điều chỉnh được khi thông tin thay đổi.

## 1. Phạm vi quản trị sự cố là gì?

Phạm vi quản trị sự cố là tập hợp các ranh giới và quy tắc xác định một sự kiện hoặc sự cố thuộc cơ chế quản trị nào, những thành phần nào cần được xem xét và ai chịu trách nhiệm. Phạm vi cần được mô tả đủ cụ thể để các nhóm nhận biết khi nào phải kích hoạt quy trình, nhưng đủ linh hoạt để mở rộng khi điều tra cho thấy ảnh hưởng lớn hơn dự kiến.

Phạm vi thường bao gồm:

- **Loại sự cố:** an ninh thông tin, quyền riêng tư, dữ liệu, công nghệ, vận hành, nhà cung cấp hoặc sự cố vật lý có ảnh hưởng đến tài sản thông tin.
- **Tài sản và dịch vụ:** hệ thống, ứng dụng, mạng, thiết bị, dữ liệu, nền tảng đám mây, dịch vụ nghiệp vụ và hạ tầng hỗ trợ.
- **Đơn vị và pháp nhân:** bộ phận nội bộ, chi nhánh, công ty thành viên hoặc đơn vị được tổ chức quản lý.
- **Bên thứ ba:** nhà cung cấp, nhà thầu phụ, đối tác tích hợp và đơn vị cung cấp dịch vụ dùng chung.
- **Địa bàn và môi trường:** văn phòng, trung tâm dữ liệu, môi trường đám mây, thiết bị từ xa, môi trường phát triển, kiểm thử và sản xuất.
- **Hoạt động quản trị:** tiếp nhận, phân loại, đánh giá, điều phối, ngăn chặn, khôi phục, thông báo, báo cáo và rút kinh nghiệm.
- **Thẩm quyền:** người có quyền kích hoạt, chỉ huy, phê duyệt hành động, chấp nhận rủi ro và đóng sự cố.
- **Thông tin và bằng chứng:** dữ liệu cần thu thập, bảo vệ, chia sẻ, lưu giữ và truy xuất.
- **Điều kiện mở rộng hoặc chuyển giao:** dấu hiệu cho thấy sự cố vượt ranh giới ban đầu hoặc cần quy trình chuyên biệt.

Phạm vi không chỉ là danh sách hệ thống. Nó còn xác định trách nhiệm và quyền quyết định trong suốt quá trình xử lý. Một hệ thống có thể thuộc phạm vi kỹ thuật của đội CNTT nhưng ảnh hưởng đến dữ liệu khách hàng, nghĩa vụ hợp đồng và hoạt động kinh doanh; do đó cần cơ chế phối hợp liên chức năng.

## 2. Vì sao cần xác định phạm vi?

Phạm vi rõ ràng giúp tổ chức phản ứng nhất quán và tránh bỏ sót các ảnh hưởng liên quan. Khi có sự cố, thời gian thường hạn chế và thông tin ban đầu chưa đầy đủ. Nếu không có ranh giới quản trị đã định nghĩa, các nhóm có thể tranh luận về trách nhiệm hoặc chờ xác nhận trong khi rủi ro tiếp tục tăng.

Các mục tiêu chính:

**Nhận diện đầy đủ:** xác định loại sự cố, tài sản, dữ liệu, dịch vụ và bên liên quan có thể bị ảnh hưởng.

**Kích hoạt đúng quy trình:** phân biệt sự kiện thông thường, sự cố an ninh, gián đoạn dịch vụ, vi phạm dữ liệu và tình huống cần ứng phó khẩn cấp.

**Phân định trách nhiệm:** làm rõ người tiếp nhận, người điều phối, chủ sở hữu dịch vụ, chủ sở hữu rủi ro và người có quyền quyết định.

**Huy động nguồn lực:** xác định đội ngũ chuyên môn, nhà cung cấp, pháp chế, truyền thông, nhân sự và lãnh đạo cần tham gia.

**Đáp ứng nghĩa vụ:** phát hiện các nghĩa vụ thông báo, báo cáo, bảo toàn hồ sơ hoặc phối hợp với cơ quan có thẩm quyền.

**Bảo vệ bằng chứng:** xác định thông tin nào cần được thu thập, ai được truy cập và cách bảo toàn tính toàn vẹn.

**Quản lý rủi ro còn lại:** ghi nhận giới hạn điều tra, thành phần chưa thể xác minh và nguy cơ vẫn tồn tại sau khi khôi phục.

**Hỗ trợ cải tiến:** tạo cơ sở phân tích xu hướng, sự cố tái diễn, khoảng trống kiểm soát và mức độ sẵn sàng.

Một phạm vi quá hẹp có thể bỏ sót ảnh hưởng xuyên hệ thống hoặc bên thứ ba. Một phạm vi quá rộng nhưng không có tiêu chí ưu tiên có thể làm phân tán nguồn lực. Phạm vi cần được thiết kế theo rủi ro và có cách mở rộng khi xuất hiện bằng chứng mới.

## 3. Phân biệt sự kiện, cảnh báo, sự cố và khủng hoảng

Các thuật ngữ cần được định nghĩa thống nhất để tránh kích hoạt quá mức hoặc bỏ qua dấu hiệu quan trọng.

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Event – Sự kiện | Một quan sát hoặc thay đổi có thể liên quan đến hoạt động hệ thống | Một tài khoản đăng nhập thành công |
| Alert – Cảnh báo | Tín hiệu được tạo bởi hệ thống giám sát hoặc người dùng, cần được đánh giá | Nhiều lần đăng nhập thất bại từ một nguồn |
| Security incident – Sự cố an ninh | Sự kiện hoặc chuỗi sự kiện có dấu hiệu ảnh hưởng đến bí mật, toàn vẹn, sẵn sàng hoặc yêu cầu an ninh | Tài khoản bị chiếm quyền và truy cập dữ liệu trái phép |
| Privacy/data incident – Sự cố quyền riêng tư/dữ liệu | Sự kiện có thể ảnh hưởng đến dữ liệu cá nhân hoặc quyền của chủ thể dữ liệu | Tệp chứa thông tin cá nhân được chia sẻ nhầm |
| Service/operational incident – Sự cố dịch vụ/vận hành | Gián đoạn hoặc suy giảm dịch vụ vượt ngưỡng vận hành đã xác định | Hệ thống giao dịch không xử lý được yêu cầu |
| Crisis – Khủng hoảng | Tình huống có tác động nghiêm trọng, liên chức năng hoặc kéo dài, cần cơ chế điều hành cấp cao | Sự cố diện rộng ảnh hưởng hoạt động thiết yếu và niềm tin khách hàng |

Một cảnh báo không tự động là sự cố. Nhóm tiếp nhận cần đánh giá độ tin cậy, phạm vi và tác động. Ngược lại, một sự cố có thể chưa tạo cảnh báo tự động; báo cáo từ nhân viên, khách hàng hoặc nhà cung cấp vẫn có thể là nguồn kích hoạt.

Khủng hoảng thường là trạng thái quản trị cấp cao hơn, không thay thế hồ sơ sự cố kỹ thuật. Một sự cố có thể được quản lý đồng thời bởi incident response và cơ chế quản trị khủng hoảng nếu tác động vượt ngưỡng.

## 4. Những loại sự cố thuộc phạm vi

Tổ chức cần xác định loại sự cố được quản lý theo chính sách. Danh mục nên bao quát các rủi ro thực tế của tổ chức và được rà soát khi dịch vụ, dữ liệu hoặc mô hình vận hành thay đổi.

### 4.1. Sự cố an ninh thông tin

Ví dụ:

- Truy cập trái phép hoặc chiếm quyền tài khoản.
- Mã độc, ransomware hoặc hành vi phá hoại.
- Rò rỉ, mất mát hoặc sửa đổi dữ liệu trái phép.
- Lỗ hổng bị khai thác hoặc kiểm soát bảo mật bị vô hiệu hóa.
- Tấn công từ chối dịch vụ hoặc hoạt động gây suy giảm dịch vụ.
- Mất thiết bị có chứa dữ liệu hoặc thông tin xác thực.
- Cấu hình sai làm lộ tài nguyên hoặc mở quyền truy cập không phù hợp.
- Lạm dụng quyền nội bộ hoặc hành vi vi phạm chính sách an ninh.

### 4.2. Sự cố dữ liệu và quyền riêng tư

Ví dụ:

- Gửi nhầm dữ liệu cho người nhận không được phép.
- Mất thiết bị hoặc phương tiện lưu trữ có dữ liệu cá nhân.
- Truy cập hoặc sử dụng dữ liệu ngoài mục đích.
- Dữ liệu bị sửa, xóa hoặc công bố không phù hợp.
- Dữ liệu không được xóa theo yêu cầu đã xác minh.
- Lỗi xử lý làm ảnh hưởng đến tính chính xác hoặc khả năng truy cập dữ liệu.

Một sự cố dữ liệu có thể đồng thời là sự cố an ninh, quyền riêng tư, hợp đồng hoặc tuân thủ. Cần liên kết các quy trình để tránh đánh giá riêng lẻ làm bỏ sót nghĩa vụ.

### 4.3. Sự cố công nghệ và vận hành

Ví dụ:

- Hỏng phần cứng hoặc phần mềm gây gián đoạn trọng yếu.
- Mất kết nối mạng hoặc dịch vụ nền tảng.
- Lỗi thay đổi làm mất dữ liệu hoặc ảnh hưởng chức năng.
- Sao lưu thất bại hoặc không thể khôi phục.
- Sai lệch dữ liệu ảnh hưởng quyết định hoặc giao dịch.
- Hệ thống giám sát, xác thực hoặc kiểm soát truy cập không hoạt động.

Không phải mọi lỗi vận hành đều là sự cố an ninh. Tuy nhiên, nếu lỗi có thể làm suy giảm kiểm soát, gây mất dữ liệu hoặc ảnh hưởng tài sản trọng yếu, cần được xem xét trong cơ chế quản trị sự cố có liên quan.

### 4.4. Sự cố bên thứ ba và chuỗi cung ứng

Ví dụ:

- Nhà cung cấp thông báo bị xâm phạm.
- Dịch vụ bên ngoài gián đoạn ảnh hưởng hoạt động của tổ chức.
- Nhà thầu phụ truy cập dữ liệu ngoài phạm vi.
- Nhà cung cấp không đáp ứng cam kết bảo mật hoặc thông báo.
- Thành phần phần mềm hoặc dịch vụ phụ thuộc có vấn đề an ninh.

Tổ chức cần định nghĩa khi nào sự kiện tại nhà cung cấp được xem là sự cố của tổ chức, khi nào chỉ là thông tin rủi ro cần theo dõi và cách xác minh mức ảnh hưởng đến tài sản nội bộ.

### 4.5. Sự cố vật lý và môi trường

Ví dụ:

- Mất thiết bị, máy tính hoặc phương tiện lưu trữ.
- Truy cập trái phép vào khu vực hạn chế.
- Cháy, ngập, mất điện hoặc sự kiện môi trường ảnh hưởng trung tâm dữ liệu.
- Thiết bị bị can thiệp hoặc phá hoại.

Những sự kiện này có thể được điều phối bởi an toàn cơ sở vật chất hoặc liên tục kinh doanh, nhưng cần liên kết với quản trị sự cố an ninh nếu ảnh hưởng đến dữ liệu, hệ thống hoặc khả năng vận hành.

## 5. Xác định ranh giới tổ chức và pháp nhân

Phạm vi cần nêu rõ tổ chức, pháp nhân và đơn vị nào chịu sự điều chỉnh. Một tập đoàn có thể có nhiều công ty thành viên, chi nhánh, liên doanh hoặc đơn vị vận hành chung. Không nên mặc định tất cả đều thuộc cùng một quy trình hoặc cùng một thẩm quyền.

Các câu hỏi cần trả lời:

- Chính sách áp dụng cho pháp nhân nào?
- Có bao gồm chi nhánh, văn phòng và đơn vị ở nước ngoài không?
- Công ty thành viên tự quản lý sự cố hay dùng cơ chế tập đoàn?
- Dịch vụ dùng chung do đơn vị nào điều phối?
- Ai có quyền chỉ huy khi sự cố ảnh hưởng nhiều pháp nhân?
- Cơ chế chia sẻ dữ liệu sự cố giữa các đơn vị là gì?
- Có yêu cầu hợp đồng hoặc quy định riêng cho từng pháp nhân không?

Nếu một sự cố ảnh hưởng nhiều pháp nhân, cần có cơ chế điều phối chung và xác định rõ người chịu trách nhiệm cho nghĩa vụ riêng của từng pháp nhân. Không nên để một quyết định nội bộ của đơn vị này mặc nhiên thay thế thẩm quyền của đơn vị khác.

## 6. Xác định phạm vi tài sản, hệ thống và dịch vụ

Phạm vi cần bao gồm các thành phần có thể tạo ra, xử lý, lưu trữ, truyền hoặc hỗ trợ tài sản thông tin. Danh mục tài sản là đầu vào quan trọng nhưng cần bổ sung quan hệ phụ thuộc và chủ sở hữu.

Các nhóm tài sản có thể gồm:

| Nhóm | Ví dụ |
|---|---|
| Ứng dụng | Web, mobile, API, hệ thống nghiệp vụ |
| Hạ tầng | Máy chủ, mạng, thiết bị lưu trữ, nền tảng ảo hóa |
| Dịch vụ đám mây | IaaS, PaaS, SaaS, tenant và tài khoản quản trị |
| Danh tính và truy cập | IAM, SSO, MFA, tài khoản đặc quyền |
| Dữ liệu | Cơ sở dữ liệu, kho dữ liệu, bản sao lưu, nhật ký |
| Thiết bị đầu cuối | Máy tính, thiết bị di động, máy chủ tại chi nhánh |
| Công cụ phát triển | Repository, CI/CD, registry và secret store |
| Hệ thống giám sát | SIEM, EDR, log platform, cảnh báo |
| Hạ tầng vật lý | Phòng máy, trung tâm dữ liệu, thiết bị mạng |
| Dịch vụ hỗ trợ | DNS, email, chứng thư, kết nối và dịch vụ định danh |

Cần xác định hệ thống sản xuất, phát triển, kiểm thử, dự phòng và môi trường của nhà cung cấp có nằm trong phạm vi hay không. Môi trường thử nghiệm có thể chứa dữ liệu thật hoặc bí mật sản xuất nên không được loại khỏi phạm vi chỉ vì tên gọi là non-production.

### Phụ thuộc và luồng dữ liệu

Một ứng dụng có thể phụ thuộc vào danh tính, DNS, mạng, nhà cung cấp thanh toán, dịch vụ lưu trữ và hệ thống gửi thông báo. Phạm vi ban đầu cần xác định các phụ thuộc trọng yếu để khi có sự cố có thể mở rộng đánh giá nhanh.

Sơ đồ phụ thuộc nên thể hiện:

- Dịch vụ nghiệp vụ và hệ thống hỗ trợ.
- Luồng dữ liệu giữa các thành phần.
- Điểm tích hợp và tài khoản dịch vụ.
- Nhà cung cấp hoặc nhà thầu phụ.
- Vùng mạng và môi trường.
- Chủ sở hữu và đầu mối liên hệ.

Không cần liệt kê mọi thành phần kỹ thuật ở cấp cấu hình trong chính sách phạm vi. Chi tiết nên được duy trì trong danh mục tài sản, sơ đồ kiến trúc và hồ sơ dịch vụ liên kết.

## 7. Xác định phạm vi dữ liệu

Dữ liệu cần được phân loại theo mức độ nhạy cảm, chủ thể, mục đích và nghĩa vụ liên quan. Một sự cố có thể ảnh hưởng đến nhiều nhóm dữ liệu với yêu cầu xử lý khác nhau.

Các nhóm cần xem xét:

- Dữ liệu cá nhân và dữ liệu nhạy cảm.
- Dữ liệu khách hàng, đối tác và nhà cung cấp.
- Dữ liệu tài chính, giao dịch và kế toán.
- Bí mật kinh doanh và tài sản trí tuệ.
- Thông tin xác thực, khóa và bí mật kỹ thuật.
- Nhật ký, bản ghi kiểm toán và dữ liệu giám sát.
- Dữ liệu cấu hình và metadata.
- Bản sao lưu, snapshot, tệp xuất và dữ liệu trong môi trường thử nghiệm.

Phạm vi cần xác định dữ liệu ở trạng thái lưu trữ, truyền, xử lý và bản sao. Khi có sự cố, không nên chỉ xem cơ sở dữ liệu chính; dữ liệu có thể tồn tại trong cache, log, email, ticket, thiết bị đầu cuối, kho lưu trữ hoặc nhà thầu phụ.

Một danh mục dữ liệu tốt cần liên kết với data owner, system owner, vị trí, luồng xử lý, thời hạn lưu giữ và nghĩa vụ. Nếu thông tin chưa đầy đủ, phải ghi nhận khoảng trống và giao người xác minh.

## 8. Phạm vi bên thứ ba và chuỗi cung ứng

Sự cố tại bên thứ ba có thể ảnh hưởng đến tổ chức ngay cả khi hệ thống của tổ chức chưa có dấu hiệu xâm phạm. Ví dụ, nhà cung cấp quản lý danh tính có thể bị gián đoạn; nhà cung cấp dịch vụ lưu trữ có thể thông báo truy cập trái phép; nhà thầu phụ có thể xử lý dữ liệu ngoài phạm vi.

Phạm vi cần xác định:

- Nhà cung cấp nào cung cấp dịch vụ trọng yếu.
- Dữ liệu hoặc tài sản nào được chia sẻ.
- Quyền truy cập trực tiếp và gián tiếp.
- Nhà thầu phụ và các tầng phụ thuộc.
- Kênh nhận thông báo sự cố.
- Nghĩa vụ phối hợp điều tra và cung cấp bằng chứng.
- Người chịu trách nhiệm phía tổ chức.
- Cơ chế đánh giá ảnh hưởng và chuyển cấp.

Cần phân biệt ba trường hợp:

1. **Sự cố của nhà cung cấp chưa ảnh hưởng đến tổ chức:** ghi nhận, xác minh và theo dõi theo quy trình rủi ro bên thứ ba.
2. **Sự cố có khả năng ảnh hưởng đến tài sản hoặc dữ liệu của tổ chức:** kích hoạt đánh giá và phối hợp điều tra theo phạm vi liên quan.
3. **Sự cố đã ảnh hưởng hoặc làm gián đoạn dịch vụ của tổ chức:** quản lý như sự cố của tổ chức, đồng thời phối hợp với nhà cung cấp.

Không nên chờ nhà cung cấp kết luận cuối cùng mới đánh giá rủi ro nội bộ. Tổ chức cần sử dụng thông tin hiện có, ghi rõ mức độ chưa chắc chắn và cập nhật khi có bằng chứng mới.

## 9. Phạm vi địa lý, môi trường và thời gian

Sự cố có thể vượt qua ranh giới địa lý và môi trường. Một tài khoản từ xa, dịch vụ đám mây hoặc nhà thầu phụ ở khu vực khác vẫn có thể ảnh hưởng đến dữ liệu và hoạt động của tổ chức.

Phạm vi cần xem xét:

- Địa điểm văn phòng, chi nhánh và trung tâm dữ liệu.
- Khu vực lưu trữ và xử lý dữ liệu.
- Vị trí nhân viên hoặc nhà cung cấp truy cập từ xa.
- Môi trường on-premises, cloud, hybrid và SaaS.
- Môi trường production, staging, development và test.
- Khu vực dự phòng và phục hồi thảm họa.
- Múi giờ và thời điểm sự kiện xảy ra.
- Thời gian dữ liệu hoặc tài khoản bị ảnh hưởng.

Cần chuẩn hóa thời gian trong hồ sơ sự cố, ví dụ lưu thời gian UTC và múi giờ địa phương khi cần. Điều này giúp đối chiếu log từ nhiều hệ thống và xác định thời hạn thông báo hoặc báo cáo.

Phạm vi thời gian cũng cần xác định khoảng điều tra. Một sự cố được phát hiện hôm nay có thể đã bắt đầu từ trước; không nên giới hạn điều tra vào thời điểm cảnh báo đầu tiên nếu có dấu hiệu hoạt động trước đó.

## 10. Phạm vi hoạt động trong vòng đời sự cố

Quản trị sự cố không chỉ bao gồm thời điểm ngăn chặn hoặc khôi phục. Phạm vi cần bao quát toàn bộ vòng đời để tránh khoảng trống trách nhiệm.

| Giai đoạn | Hoạt động | Kết quả mong đợi |
|---|---|---|
| Chuẩn bị | Chính sách, vai trò, công cụ, đào tạo, diễn tập và liên hệ | Sẵn sàng ứng phó |
| Tiếp nhận | Nhận báo cáo, cảnh báo và thông tin từ bên liên quan | Hồ sơ ban đầu |
| Phân loại | Xác định loại, mức độ, độ tin cậy và phạm vi sơ bộ | Quyết định kích hoạt |
| Đánh giá | Phân tích tài sản, dữ liệu, tác động và phụ thuộc | Bức tranh tình huống |
| Điều phối | Chỉ định incident lead, nhóm xử lý và thẩm quyền | Kế hoạch ứng phó |
| Ngăn chặn | Hạn chế lan rộng và giảm phơi lộ | Rủi ro tức thời được kiểm soát |
| Loại bỏ nguyên nhân | Xử lý nguyên nhân hoặc thành phần bị xâm phạm | Điều kiện an toàn hơn |
| Khôi phục | Khôi phục dịch vụ và xác minh tính toàn vẹn | Hoạt động trở lại có kiểm soát |
| Thông báo/báo cáo | Thông tin cho các bên theo nghĩa vụ và thẩm quyền | Thông báo có căn cứ |
| Đóng sự cố | Xác minh tiêu chí đóng và rủi ro còn lại | Hồ sơ được đóng hoặc chuyển theo dõi |
| Rút kinh nghiệm | Phân tích nguyên nhân, cải thiện kiểm soát và theo dõi hành động | Bài học và cải tiến |

Một số giai đoạn có thể diễn ra song song. Ví dụ, thông báo có thể cần thực hiện trong khi điều tra vẫn tiếp tục. Phạm vi cần xác định ai điều phối và ai phê duyệt để tránh chờ đến khi mọi thông tin đã hoàn chỉnh mới thực hiện nghĩa vụ có thời hạn.

## 11. Phạm vi theo mức độ nghiêm trọng

Không phải mọi sự cố đều cần cùng mức điều phối. Tổ chức nên xác định thang phân loại và ngưỡng kích hoạt phù hợp với mức độ tác động.

Các yếu tố có thể dùng để đánh giá:

- Ảnh hưởng đến bí mật, toàn vẹn và sẵn sàng.
- Mức độ nhạy cảm và số lượng dữ liệu.
- Tính trọng yếu của dịch vụ.
- Số người dùng, khách hàng hoặc đơn vị bị ảnh hưởng.
- Khả năng lan rộng hoặc tái diễn.
- Mức độ kiểm soát được tình huống.
- Nghĩa vụ pháp lý, hợp đồng và thời hạn.
- Ảnh hưởng tài chính, uy tín và hoạt động.
- Tác động đến an toàn con người hoặc cơ sở vật chất.
- Sự tham gia của nhà cung cấp hoặc nhiều pháp nhân.

### Thang mức độ minh họa

| Mức | Đặc điểm | Cơ chế quản trị gợi ý |
|---|---|---|
| Sev 1 – Nghiêm trọng | Ảnh hưởng diện rộng, tài sản trọng yếu, dữ liệu nhạy cảm hoặc hoạt động thiết yếu; có thể vượt khả năng xử lý thông thường | Kích hoạt chỉ huy sự cố, chuyển cấp lãnh đạo, phối hợp liên chức năng và cập nhật thường xuyên |
| Sev 2 – Cao | Ảnh hưởng đáng kể đến dịch vụ hoặc dữ liệu, cần nhiều nhóm phối hợp | Incident lead, nhóm xử lý chuyên môn và báo cáo quản lý |
| Sev 3 – Trung bình | Phạm vi giới hạn, có thể kiểm soát bằng quy trình hiện có | Nhóm chuyên trách xử lý và theo dõi theo lịch |
| Sev 4 – Thấp | Ảnh hưởng nhỏ, đã được giới hạn hoặc chưa xác nhận có tác động | Xử lý theo quy trình tiêu chuẩn, lưu hồ sơ và theo dõi nếu cần |

Tên mức và ngưỡng phải được tổ chức phê duyệt. Không nên chỉ dựa vào số lượng người dùng hoặc giá trị tài chính. Một sự cố ảnh hưởng đến một tài khoản đặc quyền có thể nghiêm trọng nếu tài khoản đó kiểm soát hệ thống trọng yếu.

## 12. Xác định ranh giới giữa incident response và các quy trình khác

Quản trị sự cố liên quan đến nhiều quy trình nhưng không thay thế tất cả. Cần xác định điểm giao và cách chuyển giao.

| Quy trình liên quan | Phần việc có thể giao nhau | Ranh giới cần làm rõ |
|---|---|---|
| Business continuity | Duy trì hoạt động thiết yếu, phương án dự phòng | BCP điều phối tính liên tục; incident response xử lý sự kiện và nguyên nhân |
| Disaster recovery | Khôi phục hạ tầng, dữ liệu và dịch vụ | DR tập trung khôi phục; incident governance quản lý quyết định, tác động và phối hợp |
| Crisis management | Điều hành tình huống nghiêm trọng ở cấp tổ chức | Crisis management quản lý chiến lược, truyền thông và nguồn lực cấp cao |
| Problem management | Phân tích nguyên nhân gốc và ngăn tái diễn | Problem management thường theo dõi vấn đề sau khi tình huống cấp bách được kiểm soát |
| Change management | Kiểm soát thay đổi cần thiết để ngăn chặn hoặc khôi phục | Emergency change quản lý thay đổi kỹ thuật; incident response điều phối bối cảnh sự cố |
| Privacy management | Đánh giá ảnh hưởng dữ liệu cá nhân và nghĩa vụ liên quan | Privacy process xử lý đánh giá và thông báo theo vai trò, thẩm quyền |
| Legal/compliance | Diễn giải nghĩa vụ, bảo toàn hồ sơ và báo cáo | Pháp chế/tuân thủ tư vấn và theo dõi nghĩa vụ; incident lead điều phối xử lý |
| Fraud investigation | Điều tra gian lận hoặc hành vi lạm dụng | Nhóm điều tra xử lý chuyên môn; incident governance điều phối ảnh hưởng hệ thống và rủi ro |
| Physical security | Bảo vệ cơ sở, thiết bị và con người | An ninh cơ sở vật chất điều phối hiện trường; incident governance liên kết ảnh hưởng thông tin |
| Vendor management | Phối hợp nhà cung cấp và nghĩa vụ hợp đồng | Vendor management quản lý quan hệ; incident response điều phối sự cố cụ thể |

Một sự cố có thể kích hoạt nhiều quy trình cùng lúc. Cần chỉ định người điều phối tổng thể và người phụ trách từng luồng chuyên môn, đồng thời duy trì mã liên kết giữa các hồ sơ.

## 13. Những trường hợp nằm ngoài phạm vi và cách xử lý

Phạm vi cần mô tả những trường hợp không thuộc cơ chế sự cố cụ thể, nhưng không nên tạo ra khoảng trống khiến thông tin quan trọng bị bỏ qua.

Ví dụ có thể không cần kích hoạt incident response đầy đủ:

- Cảnh báo đã được xác minh là hoạt động hợp lệ.
- Yêu cầu hỗ trợ thông thường không có dấu hiệu ảnh hưởng an ninh hoặc dịch vụ.
- Lỗi nhỏ đã được xử lý trong quy trình vận hành tiêu chuẩn và không vượt ngưỡng sự cố.
- Lỗ hổng được ghi nhận trong quy trình quản lý lỗ hổng, chưa có dấu hiệu khai thác hoặc tác động; tuy vậy vẫn cần theo dõi theo chính sách.
- Sự kiện thuộc phạm vi của đơn vị khác và không ảnh hưởng tài sản hoặc nghĩa vụ của tổ chức.

Tuy nhiên, cần có tiêu chí chuyển đổi. Một cảnh báo ban đầu được xem là false positive có thể cần mở lại nếu xuất hiện bằng chứng mới. Một lỗi vận hành có thể trở thành sự cố nếu ảnh hưởng vượt ngưỡng hoặc làm suy giảm kiểm soát an ninh.

Không nên ghi “nhà cung cấp tự chịu trách nhiệm” như một lý do loại sự cố ra khỏi phạm vi khi dịch vụ hoặc dữ liệu của tổ chức bị ảnh hưởng. Tổ chức vẫn cần đánh giá tác động và nghĩa vụ của mình.

## 14. Tiêu chí kích hoạt và mở rộng phạm vi

Phạm vi ban đầu thường dựa trên thông tin chưa đầy đủ. Cần định nghĩa sự kiện nào yêu cầu mở rộng điều tra, huy động thêm nhóm hoặc chuyển cấp.

Các dấu hiệu mở rộng:

- Phát hiện thêm tài khoản, thiết bị hoặc hệ thống liên quan.
- Có dấu hiệu truy cập dữ liệu ngoài phạm vi ban đầu.
- Tài sản bị ảnh hưởng phụ thuộc vào hệ thống khác.
- Nhà cung cấp hoặc nhà thầu phụ xác nhận ảnh hưởng rộng hơn.
- Sự cố lan sang pháp nhân, địa bàn hoặc khách hàng khác.
- Mức độ nghiêm trọng tăng hoặc không thể kiểm soát theo kế hoạch.
- Xuất hiện nghĩa vụ thông báo hoặc báo cáo mới.
- Có dấu hiệu ảnh hưởng đến an toàn con người, hoạt động thiết yếu hoặc khủng hoảng.
- Bằng chứng mới làm thay đổi giả định ban đầu.
- Biện pháp ngăn chặn tạo tác động phụ đến dịch vụ khác.

### Quy tắc mở rộng

Khi có dấu hiệu đáng tin cậy, incident lead cần:

1. Ghi nhận bằng chứng và lý do mở rộng.
2. Xác định tài sản, dữ liệu, đơn vị hoặc bên liên quan mới.
3. Đánh giá mức độ và tác động.
4. Huy động người phụ trách và chuyên gia tương ứng.
5. Cập nhật kế hoạch, người nhận thông tin và thời hạn.
6. Liên kết các hồ sơ hoặc quy trình được kích hoạt.
7. Thông báo cho cấp có thẩm quyền theo ngưỡng.

Không cần chờ chứng minh đầy đủ mới mở rộng đánh giá nếu việc chờ có thể làm tăng thiệt hại. Tuy nhiên, cần phân biệt phạm vi đang nghi ngờ với phạm vi đã xác nhận và ghi rõ độ tin cậy của thông tin.

## 15. Thẩm quyền và ranh giới trách nhiệm

Phạm vi quản trị phải trả lời ai có quyền ra quyết định và giới hạn của từng vai trò.

| Vai trò | Trách nhiệm trong phạm vi |
|---|---|
| Hội đồng quản trị/ủy ban phù hợp | Giám sát các sự cố trọng yếu và rủi ro vượt giới hạn theo mô hình quản trị |
| Lãnh đạo điều hành | Cung cấp nguồn lực, quyết định chiến lược và phê duyệt vấn đề thuộc thẩm quyền |
| Incident commander/incident lead | Điều phối ứng phó tổng thể, xác định ưu tiên và duy trì bức tranh tình huống |
| Incident manager | Quản lý quy trình, hồ sơ, trạng thái, cuộc họp và chuyển cấp |
| Security lead/SOC | Phân tích cảnh báo, điều tra kỹ thuật và đề xuất biện pháp an ninh |
| Service owner | Đánh giá ảnh hưởng dịch vụ, quyết định vận hành trong phạm vi được giao |
| Data owner | Xác định dữ liệu và tác động, phối hợp xử lý và bảo toàn dữ liệu |
| Privacy officer/pháp chế | Tư vấn nghĩa vụ quyền riêng tư, hợp đồng, thông báo và bảo toàn hồ sơ |
| GRC/tuân thủ | Theo dõi rủi ro, nghĩa vụ, bằng chứng và báo cáo |
| Truyền thông | Chuẩn bị thông tin đối ngoại theo phê duyệt |
| Nhân sự | Xử lý vấn đề liên quan nhân viên và kênh thông tin nội bộ |
| Quản lý nhà cung cấp | Điều phối nghĩa vụ và thông tin từ bên thứ ba |
| Nhóm kỹ thuật/vận hành | Thực hiện ngăn chặn, thay đổi, khôi phục và xác minh |
| Kiểm toán nội bộ | Đánh giá độc lập sau sự cố theo phạm vi được giao |

Incident commander không mặc nhiên có quyền chấp nhận mọi rủi ro, tiết lộ mọi dữ liệu hoặc quyết định mọi nghĩa vụ pháp lý. Ma trận thẩm quyền cần xác định hành động nào được thực hiện ngay, hành động nào cần phê duyệt và trường hợp nào phải chuyển cấp.

## 16. Phân định phạm vi thông tin và chia sẻ

Hồ sơ sự cố có thể chứa dữ liệu cá nhân, thông tin xác thực, sơ đồ kiến trúc, lỗ hổng, thông tin khách hàng và tài liệu pháp lý. Không phải mọi người tham gia đều cần truy cập toàn bộ thông tin.

Cần xác định:

- Ai được xem hồ sơ tổng thể?
- Ai được xem bằng chứng kỹ thuật hoặc dữ liệu nhạy cảm?
- Ai có quyền chia sẻ với nhà cung cấp, khách hàng hoặc cơ quan bên ngoài?
- Kênh trao đổi nào được phê duyệt?
- Có cần phân tách hồ sơ điều tra, hồ sơ quản trị và hồ sơ truyền thông không?
- Cách ghi nhận người truy cập và thay đổi hồ sơ là gì?
- Thông tin nào cần ẩn danh, giảm thiểu hoặc hạn chế khi báo cáo?

Nguyên tắc tối thiểu quyền truy cập cần được áp dụng nhưng không được cản trở người có trách nhiệm thực hiện nhiệm vụ. Khi cần chia sẻ bằng chứng, cần xác định mục đích, phạm vi tối thiểu, căn cứ, người phê duyệt và kênh truyền an toàn.

Không nên sử dụng email cá nhân, công cụ trao đổi không được phê duyệt hoặc kho lưu trữ công khai để chuyển bằng chứng sự cố nhạy cảm. Việc chia sẻ cần tuân theo chính sách an ninh, quyền riêng tư và quản lý hồ sơ.

## 17. Phạm vi nghĩa vụ thông báo và báo cáo

Một sự cố có thể kích hoạt nghĩa vụ thông báo cho khách hàng, đối tác, cơ quan có thẩm quyền, chủ thể dữ liệu hoặc bên bảo hiểm. Phạm vi quản trị cần xác định ai chịu trách nhiệm nhận diện và điều phối nghĩa vụ này.

Các câu hỏi cần xem xét:

- Có nghĩa vụ pháp lý hoặc hợp đồng nào áp dụng không?
- Sự kiện nào kích hoạt nghĩa vụ?
- Thời điểm nào bắt đầu tính thời hạn?
- Ai xác minh phạm vi và mức ảnh hưởng?
- Ai chuẩn bị, rà soát và phê duyệt nội dung?
- Người nhận và kênh gửi là ai?
- Có yêu cầu cập nhật tiếp theo không?
- Bằng chứng gửi và biên nhận được lưu ở đâu?

Không nên tự suy đoán thời hạn hoặc ngưỡng pháp lý. Cần xác minh nguồn, pháp nhân, địa bàn, vai trò xử lý dữ liệu và điều khoản cụ thể với pháp chế hoặc chuyên gia có thẩm quyền.

Thông báo có thể cần thực hiện trước khi điều tra hoàn tất. Phạm vi quản trị cần cho phép gửi thông tin sơ bộ có căn cứ và cập nhật sau, nếu phù hợp với nghĩa vụ áp dụng. Không nên trì hoãn nghĩa vụ đã được xác minh chỉ vì chưa có toàn bộ kết luận kỹ thuật.

## 18. Xác định mức độ và ưu tiên theo tác động

Phạm vi cần gắn với phương pháp phân loại mức độ để điều phối nguồn lực nhất quán. Một sự cố nhỏ về số lượng nhưng ảnh hưởng tài khoản hoặc dữ liệu trọng yếu có thể cần ưu tiên cao.

Các chiều đánh giá:

- **Confidentiality:** dữ liệu có bị truy cập hoặc tiết lộ trái phép không?
- **Integrity:** dữ liệu hoặc cấu hình có bị thay đổi, phá hủy hoặc làm sai lệch không?
- **Availability:** dịch vụ có bị gián đoạn hoặc suy giảm không?
- **Scope:** bao nhiêu hệ thống, người dùng, khách hàng và pháp nhân có thể bị ảnh hưởng?
- **Criticality:** tài sản hoặc quy trình có trọng yếu không?
- **Exploitability/continuation:** nguy cơ có đang tiếp diễn hoặc lan rộng không?
- **Obligations:** có nghĩa vụ thông báo, báo cáo hoặc bảo toàn không?
- **Recoverability:** có thể khôi phục và xác minh trong thời gian phù hợp không?

Không nên dùng một điểm số tổng hợp để che khuất một yếu tố nghiêm trọng. Ví dụ, số lượng bản ghi bị ảnh hưởng ít nhưng chứa dữ liệu xác thực đặc quyền có thể tạo rủi ro rất cao.

Mức độ cần được cập nhật khi có thông tin mới. Hồ sơ nên lưu mức ban đầu, các lần thay đổi, lý do và người phê duyệt để có thể giải thích tại sao ưu tiên được điều chỉnh.

## 19. Phạm vi điều tra và bảo toàn bằng chứng

Điều tra cần xác định câu hỏi cần trả lời, khoảng thời gian, hệ thống, dữ liệu và nguồn bằng chứng. Phạm vi quá rộng có thể tiêu tốn nguồn lực; quá hẹp có thể bỏ sót dấu hiệu lan rộng.

Một kế hoạch điều tra nên xác định:

- Giả thuyết hoặc câu hỏi điều tra.
- Hệ thống và tài sản cần kiểm tra.
- Khoảng thời gian cần xem xét.
- Nguồn log, thiết bị, dữ liệu và người cần phỏng vấn.
- Người thu thập, người quản lý và người phân tích.
- Cách bảo toàn tính toàn vẹn và chuỗi quản lý bằng chứng.
- Hạn chế truy cập và quy tắc chia sẻ.
- Điều kiện mở rộng hoặc kết thúc điều tra.

### Bảo toàn bằng chứng

Bằng chứng có thể gồm log, ảnh đĩa, bản ghi mạng, email, ticket, cấu hình, thông báo nhà cung cấp và lời khai. Cần ghi nguồn, thời điểm thu thập, người thu thập, phương pháp, vị trí lưu và các lần chuyển giao.

Nếu có khả năng tranh chấp hoặc điều tra chính thức, cần phối hợp pháp chế và người có thẩm quyền về yêu cầu bảo toàn. Không nên xóa hoặc thay đổi dữ liệu có liên quan trước khi xác định nghĩa vụ bảo toàn.

Phạm vi điều tra có thể thay đổi theo phát hiện mới. Mỗi lần mở rộng cần ghi lý do, nguồn thông tin và tài sản mới liên quan.

## 20. Mẫu mô tả phạm vi quản trị sự cố

Một tuyên bố phạm vi có thể được viết theo cấu trúc sau và điều chỉnh theo tổ chức:

~~~text
Tên phạm vi:
Phạm vi quản trị sự cố an ninh thông tin và vận hành

Mục tiêu:
Tiếp nhận, đánh giá, điều phối, xử lý, khôi phục và rút kinh nghiệm
đối với sự kiện có thể ảnh hưởng đến tài sản, dữ liệu, dịch vụ hoặc
nghĩa vụ của tổ chức.

Đối tượng áp dụng:
Các pháp nhân, đơn vị, nhân viên, nhà thầu và nhà cung cấp được nêu
trong chính sách và hợp đồng áp dụng.

Tài sản:
Ứng dụng, hạ tầng, mạng, dữ liệu, thiết bị, nền tảng đám mây,
danh tính, dịch vụ hỗ trợ và tài sản thông tin liên quan.

Loại sự cố:
An ninh thông tin, dữ liệu/quyền riêng tư, công nghệ/vận hành,
bên thứ ba và sự cố vật lý có ảnh hưởng đến tài sản thông tin.

Hoạt động:
Chuẩn bị, tiếp nhận, phân loại, đánh giá, điều phối, ngăn chặn,
loại bỏ nguyên nhân, khôi phục, thông báo, đóng và cải tiến.

Trách nhiệm:
Theo ma trận vai trò, thẩm quyền và cơ chế chuyển cấp được phê duyệt.

Ranh giới:
Các quy trình BCP, DR, crisis, privacy, legal, fraud và vendor
management được liên kết bằng cơ chế phối hợp và mã hồ sơ.

Ngoại lệ:
Các trường hợp loại trừ phải có căn cứ, người phê duyệt và
đầu mối chuyển giao phù hợp.

Rà soát:
Khi thay đổi tổ chức, tài sản, dịch vụ, nghĩa vụ hoặc sau sự cố
trọng yếu và theo chu kỳ đã phê duyệt.
~~~

Mẫu này là khung tham khảo, không phải tuyên bố áp dụng sẵn. Tổ chức cần thay bằng pháp nhân, hệ thống, dịch vụ, vai trò và quy tắc thực tế.

## 21. Quản lý giả định, giới hạn và điểm chưa rõ

Khi sự cố mới được phát hiện, thông tin có thể thiếu hoặc mâu thuẫn. Phạm vi cần phân biệt:

- **Đã xác nhận:** có bằng chứng hỗ trợ.
- **Đang nghi ngờ:** có dấu hiệu nhưng chưa đủ căn cứ kết luận.
- **Chưa xác định:** chưa có thông tin cần thiết.
- **Ngoài phạm vi đã đánh giá:** chưa được kiểm tra theo quyết định hoặc giới hạn cụ thể.
- **Không áp dụng:** có căn cứ cho thấy thành phần hoặc nghĩa vụ không liên quan.

Không nên đánh đồng “chưa phát hiện” với “không bị ảnh hưởng”. Nếu log không đầy đủ hoặc nhà cung cấp chưa cung cấp dữ liệu, cần ghi giới hạn và đánh giá tác động của việc thiếu thông tin.

Các giả định cần có người xác nhận và thời hạn kiểm tra lại. Ví dụ, nhóm có thể tạm giả định một môi trường thử nghiệm không chứa dữ liệu thật, nhưng cần xác minh danh mục và luồng dữ liệu trước khi loại môi trường đó khỏi điều tra.

## 22. Thay đổi phạm vi và quản lý phiên bản

Phạm vi có thể thay đổi khi tổ chức mở rộng dịch vụ, sáp nhập, triển khai công nghệ mới, thay đổi nhà cung cấp hoặc sau khi phát hiện khoảng trống. Cần quản lý thay đổi để mọi nhóm dùng cùng một phiên bản.

Một quy trình cập nhật có thể gồm:

1. Đề xuất thay đổi và nêu lý do.
2. Xác định đơn vị, tài sản, dữ liệu và quy trình bị ảnh hưởng.
3. Đánh giá tác động đến vai trò, thẩm quyền, công cụ và nghĩa vụ.
4. Tham vấn các chủ sở hữu liên quan.
5. Phê duyệt theo cơ chế quản trị.
6. Cập nhật chính sách, danh mục, sơ đồ và hướng dẫn.
7. Truyền thông và đào tạo cho các nhóm bị ảnh hưởng.
8. Xác minh khả năng áp dụng và lưu phiên bản.

Trong một sự cố đang diễn ra, incident lead có thể cần mở rộng phạm vi xử lý ngay khi có dấu hiệu đáng tin cậy. Việc cập nhật chính sách dài hạn có thể thực hiện sau, nhưng quyết định mở rộng trong hồ sơ sự cố phải được ghi nhận tức thời.

## 23. Chỉ số đánh giá mức độ bao phủ phạm vi

Chỉ số giúp đánh giá phạm vi có đầy đủ và có thể vận hành hay không. Một số chỉ số tham khảo:

| Chỉ số | Ý nghĩa |
|---|---|
| Tỷ lệ tài sản trọng yếu có chủ sở hữu và đầu mối sự cố | Đo khả năng xác định người chịu trách nhiệm |
| Tỷ lệ dịch vụ trọng yếu có kịch bản và phụ thuộc được lập bản đồ | Đo mức độ hiểu phạm vi kỹ thuật/nghiệp vụ |
| Tỷ lệ nhà cung cấp trọng yếu có đầu mối và nghĩa vụ sự cố rõ | Đo khả năng phối hợp bên thứ ba |
| Tỷ lệ loại sự cố có tiêu chí kích hoạt | Đo độ rõ của phân loại |
| Tỷ lệ sự cố được phân loại lại sau tiếp nhận | Có thể cho thấy tiêu chí ban đầu chưa rõ hoặc thông tin đầu vào thay đổi |
| Thời gian từ phát hiện đến xác định phạm vi sơ bộ | Đo khả năng hình thành bức tranh tình huống |
| Số sự cố phát hiện tài sản ngoài danh mục | Phát hiện khoảng trống quản lý tài sản |
| Tỷ lệ hồ sơ có nguồn và bằng chứng truy vết được | Đo khả năng giải trình |
| Số lần mở rộng phạm vi do bỏ sót phụ thuộc | Nhận diện vấn đề trong lập bản đồ |
| Tỷ lệ hành động cải tiến phạm vi hoàn thành đúng hạn | Đo hiệu quả cải tiến |

Không nên đặt mục tiêu bằng không cho số lần mở rộng phạm vi. Điều tra tốt có thể phát hiện ảnh hưởng mới và mở rộng kịp thời. Cần phân biệt mở rộng hợp lý do thông tin mới với mở rộng muộn vì thiếu chuẩn bị hoặc bỏ sót tài sản đã biết.

## 24. Ví dụ thực hành: Sự cố tài khoản quản trị

Một tổ chức phát hiện tài khoản quản trị trên nền tảng đám mây có hoạt động bất thường. Ban đầu, cảnh báo chỉ liên quan một tài khoản. Khi phân tích, nhóm phát hiện tài khoản có quyền truy cập nhiều tenant, kho dữ liệu và công cụ triển khai.

### 24.1. Phạm vi ban đầu

- Tài khoản quản trị và phiên đăng nhập.
- Tenant đám mây nơi phát sinh cảnh báo.
- Nhật ký xác thực và hoạt động quản trị.
- Chủ sở hữu tài khoản và nhóm vận hành.
- Hệ thống có thể bị ảnh hưởng trực tiếp.

### 24.2. Phạm vi mở rộng

Khi xác định tài khoản có quyền trên nhiều tenant, cần mở rộng đến:

- Các tenant và tài nguyên liên quan.
- Kho dữ liệu và dịch vụ lưu trữ.
- Pipeline triển khai và secret store.
- Tài khoản dịch vụ hoặc token có thể bị truy cập.
- Nhật ký, cấu hình và thay đổi phát sinh trong khoảng thời gian điều tra.
- Nhà cung cấp hỗ trợ quản trị nếu có quyền liên quan.
- Dữ liệu khách hàng và nghĩa vụ thông báo có thể bị kích hoạt.

### 24.3. Vai trò

Incident lead điều phối; SOC phân tích dấu hiệu; cloud operations thu hồi quyền theo phê duyệt; chủ sở hữu dịch vụ đánh giá tác động; pháp chế và privacy xác minh nghĩa vụ; GRC theo dõi rủi ro và bằng chứng; lãnh đạo được chuyển cấp nếu ảnh hưởng vượt ngưỡng.

### 24.4. Kết quả cần ghi

Hồ sơ cần tách rõ tài nguyên đã xác nhận bị ảnh hưởng, tài nguyên đang nghi ngờ, phần chưa thể kiểm tra và lý do. Nếu nhật ký của một tenant không đầy đủ, không thể kết luận tenant đó không bị ảnh hưởng chỉ vì chưa thấy dấu hiệu.

## 25. Ví dụ thực hành: Sự cố tại nhà cung cấp SaaS

Một nhà cung cấp SaaS thông báo có hoạt động truy cập bất thường vào môi trường của họ. Tổ chức đang sử dụng dịch vụ để lưu ticket hỗ trợ và một phần dữ liệu khách hàng.

Phạm vi quản trị cần xem xét:

- Tenant và cấu hình của tổ chức trên dịch vụ SaaS.
- Loại dữ liệu, trường dữ liệu và tệp đính kèm.
- Tài khoản nhân viên, quản trị viên và tích hợp API.
- Log truy cập, lịch sử xuất dữ liệu và thay đổi cấu hình.
- Nhà thầu phụ và vùng lưu trữ liên quan.
- Thời gian phơi lộ và các khách hàng/đơn vị bị ảnh hưởng.
- Nghĩa vụ hợp đồng, thông báo và quyền yêu cầu bằng chứng.
- Phương án hạn chế truy cập, xuất dữ liệu hoặc chuyển dịch vụ.

Nếu nhà cung cấp chưa xác nhận dữ liệu của tổ chức bị truy cập, trạng thái cần được ghi là đang đánh giá, không phải không bị ảnh hưởng. Tổ chức nên yêu cầu thông tin theo hợp đồng, rà soát log phía mình, xác định dữ liệu và tài khoản liên quan, đánh giá rủi ro và cập nhật khi có bằng chứng mới.

## 26. Những sai lầm thường gặp

**Chỉ xác định phạm vi theo hệ thống chính.** Dữ liệu, bản sao, tài khoản dịch vụ, nhà thầu phụ và hệ thống hỗ trợ có thể bị bỏ sót.

**Coi mọi cảnh báo là sự cố.** Cần phân loại và xác minh để sử dụng nguồn lực phù hợp.

**Chờ xác nhận đầy đủ mới mở rộng.** Nếu có dấu hiệu đáng tin cậy, cần mở rộng đánh giá kịp thời và ghi rõ phần nghi ngờ.

**Loại nhà cung cấp khỏi phạm vi.** Sự cố bên thứ ba có thể ảnh hưởng dữ liệu, dịch vụ và nghĩa vụ của tổ chức.

**Không phân định incident response với BCP, DR và crisis management.** Các quy trình có thể chạy song song; cần người điều phối và ranh giới rõ.

**Không định nghĩa thẩm quyền.** Nhóm xử lý có thể chậm hành động hoặc đưa ra quyết định vượt quyền.

**Đồng nhất chưa phát hiện với không bị ảnh hưởng.** Thiếu log hoặc dữ liệu từ nhà cung cấp là một giới hạn cần ghi nhận.

**Không quản lý thông tin nhạy cảm.** Chia sẻ hồ sơ quá rộng có thể tạo thêm sự cố.

**Không cập nhật phạm vi khi tài sản hoặc dịch vụ thay đổi.** Chính sách và danh mục cũ có thể không phản ánh thực tế.

**Không ghi lại lý do loại trừ.** Người rà soát sau này không thể biết vì sao một tài sản hoặc nghĩa vụ bị loại khỏi đánh giá.

## 27. Bài tập tình huống

Một doanh nghiệp sử dụng nền tảng đám mây để vận hành cổng khách hàng. Nền tảng tích hợp với hệ thống định danh nội bộ, dịch vụ gửi email, cổng thanh toán và nhà cung cấp hỗ trợ vận hành. SOC phát hiện một tài khoản dịch vụ tạo nhiều yêu cầu API bất thường. Ban đầu chưa rõ hoạt động này là lỗi tích hợp hay truy cập trái phép.

Thông tin hiện có:

- Tài khoản dịch vụ có quyền đọc dữ liệu khách hàng.
- Một số API token được lưu trong pipeline triển khai.
- Nhà cung cấp hỗ trợ có quyền truy cập từ xa theo lịch.
- Log của cổng API đầy đủ nhưng log của một dịch vụ phụ chưa được đồng bộ.
- Chưa xác định có dữ liệu được xuất ra ngoài hay không.

### Nhiệm vụ

1. Xác định sự kiện, cảnh báo và điều kiện nào có thể làm phát sinh sự cố.
2. Lập phạm vi ban đầu gồm tài sản, dữ liệu, hệ thống, đơn vị và bên thứ ba.
3. Xác định các phụ thuộc cần đưa vào phạm vi mở rộng.
4. Phân biệt phần đã xác nhận, đang nghi ngờ và chưa xác định.
5. Xác định vai trò và thẩm quyền cần kích hoạt.
6. Nêu các quy trình liên quan có thể chạy song song.
7. Xác định nghĩa vụ thông báo hoặc báo cáo cần được kiểm tra.
8. Đề xuất bằng chứng cần bảo toàn và giới hạn chia sẻ.
9. Xác định điều kiện mở rộng hoặc chuyển cấp.
10. Đề xuất tiêu chí để đóng sự cố và theo dõi rủi ro còn lại.

### Gợi ý phân tích

Phạm vi ban đầu nên gồm tài khoản dịch vụ, API gateway, dữ liệu khách hàng mà tài khoản có thể đọc, token liên quan, pipeline triển khai, hệ thống định danh và log. Do tài khoản có thể truy cập dữ liệu khách hàng, cần đánh giá cả tính bí mật và khả năng xuất dữ liệu.

Nhà cung cấp hỗ trợ và các dịch vụ phụ cần được đưa vào đánh giá vì có quyền truy cập hoặc quan hệ phụ thuộc. Log thiếu không chứng minh không có hoạt động; cần ghi rõ giới hạn, yêu cầu dữ liệu từ nguồn liên quan và đánh giá khả năng bảo toàn.

Incident lead điều phối; SOC và cloud operations điều tra; chủ sở hữu dữ liệu đánh giá loại dữ liệu; pháp chế/privacy xác minh nghĩa vụ; vendor owner phối hợp nhà cung cấp; lãnh đạo được chuyển cấp nếu mức độ hoặc nghĩa vụ vượt ngưỡng. Có thể kích hoạt emergency change nếu cần thu hồi token hoặc giới hạn quyền ngay, đồng thời duy trì hồ sơ incident riêng.

Sự cố chỉ nên đóng khi phạm vi đã được đánh giá ở mức phù hợp, hoạt động bất thường đã được kiểm soát, ảnh hưởng dữ liệu được xác định hoặc giới hạn đã ghi nhận, nghĩa vụ đã được xử lý, bằng chứng được bảo toàn và rủi ro còn lại có chủ sở hữu.

## 28. Tự kiểm tra kiến thức

**Câu 1.** Phạm vi quản trị sự cố xác định điều gì?

- A. Chỉ tên hệ thống bị cảnh báo.
- B. Loại sự cố, tài sản, dữ liệu, đơn vị, bên thứ ba, hoạt động, trách nhiệm và ranh giới quản trị.
- C. Chỉ danh sách người trực SOC.
- D. Chỉ thời gian khôi phục dịch vụ.

Đáp án: **B**. Phạm vi cần bao quát cả ranh giới, trách nhiệm, thẩm quyền và điều kiện phối hợp.

**Câu 2.** Một cảnh báo có tự động trở thành sự cố không?

Đáp án: **Không**. Cần đánh giá độ tin cậy, dấu hiệu ảnh hưởng và tiêu chí kích hoạt. Tuy nhiên, cảnh báo cần được xử lý theo quy trình tiếp nhận và phân loại.

**Câu 3.** Vì sao phải xem xét nhà thầu phụ trong phạm vi?

Đáp án gợi ý: Nhà thầu phụ có thể lưu trữ dữ liệu, vận hành thành phần hoặc có quyền truy cập. Sự cố tại họ có thể ảnh hưởng tài sản và nghĩa vụ của tổ chức.

**Câu 4.** Nếu chưa có log của một hệ thống phụ, có thể kết luận hệ thống đó không bị ảnh hưởng không?

Đáp án: **Không**. Đây là giới hạn bằng chứng. Cần ghi nhận trạng thái chưa xác định, tìm nguồn thay thế và đánh giá rủi ro do thiếu thông tin.

**Câu 5.** Incident response có thay thế BCP và DR không?

Đáp án: **Không**. Incident response điều phối xử lý sự kiện; BCP duy trì hoạt động và DR khôi phục công nghệ. Các quy trình có thể phối hợp trong cùng một tình huống.

**Câu 6.** Khi nào cần mở rộng phạm vi?

Đáp án gợi ý: Khi có dấu hiệu đáng tin cậy về tài sản, dữ liệu, đơn vị, địa bàn hoặc nhà cung cấp khác bị ảnh hưởng; khi mức độ tăng hoặc nghĩa vụ mới được kích hoạt.

**Câu 7.** Vì sao phải phân biệt đã xác nhận, đang nghi ngờ và chưa xác định?

Đáp án gợi ý: Để người ra quyết định hiểu độ tin cậy của thông tin, tránh kết luận quá mức và xác định việc cần điều tra tiếp.

**Câu 8.** Hồ sơ phạm vi sự cố cần được cập nhật khi nào?

Đáp án gợi ý: Khi có bằng chứng mới, thay đổi mức độ, mở rộng tài sản hoặc bên liên quan, kích hoạt nghĩa vụ mới hoặc khi tổ chức thay đổi dịch vụ, tài sản và mô hình vận hành.

---

Phạm vi quản trị sự cố giúp tổ chức biết sự kiện nào cần được xử lý, tài sản và bên liên quan nào phải được xem xét, ai có quyền điều phối và khi nào cần mở rộng hoặc chuyển cấp. Khi phạm vi được xác định theo rủi ro, liên kết với danh mục tài sản, nghĩa vụ, quy trình và bằng chứng, tổ chức có thể phản ứng nhất quán, tránh bỏ sót ảnh hưởng và giải trình rõ ràng về những gì đã được xác nhận cũng như giới hạn còn tồn tại.
