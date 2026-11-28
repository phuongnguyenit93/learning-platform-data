# Dynamic application test

## Bối cảnh

Ứng dụng khi chạy có thể bộc lộ những điểm yếu không dễ nhận ra khi chỉ đọc mã nguồn hoặc kiểm tra cấu hình tĩnh. Một route có thể thiếu kiểm tra quyền, dữ liệu đầu vào có thể đi qua nhiều lớp xử lý, session có thể được quản lý sai hoặc API gateway có thể áp dụng chính sách khác với ứng dụng phía sau. Những hành vi này chỉ được quan sát đầy đủ khi gửi yêu cầu tới ứng dụng đang hoạt động và phân tích phản hồi.

Dynamic Application Security Testing (DAST), hay kiểm thử bảo mật ứng dụng động, đánh giá ứng dụng từ bên ngoài trong lúc ứng dụng đang chạy. Công cụ hoặc người kiểm thử gửi request, theo dõi response và kiểm tra cách hệ thống xử lý đầu vào, danh tính, phiên, quyền, dữ liệu và lỗi. DAST thường không cần truy cập source code, vì vậy có thể phát hiện vấn đề ở runtime, cấu hình triển khai, reverse proxy, API gateway và các thành phần tích hợp.

Trong quản lý bề mặt tấn công, DAST giúp xác minh các điểm vào thực sự hoạt động như thế nào: endpoint nào được công bố, chức năng nào cần xác thực, dữ liệu nào có thể truy cập, giới hạn nào được áp dụng và các thành phần có tạo ra đường tấn công ngoài thiết kế hay không. Kết quả cần được liên kết với tài sản, môi trường, owner và bằng chứng để khắc phục, sau đó kiểm thử lại.

## Kết quả cần đạt

Sau bài học, người học có thể:

- Giải thích mục đích, phạm vi và giới hạn của DAST.
- Phân biệt DAST với SAST, SCA, IAST và kiểm thử xâm nhập.
- Chuẩn bị môi trường, tài khoản, dữ liệu và phạm vi kiểm thử an toàn.
- Thiết lập kiểm thử cho website, SPA và API đang chạy.
- Đánh giá xác thực, ủy quyền, session, đầu vào, đầu ra và cấu hình runtime.
- Triage kết quả, xác minh false positive và lập kế hoạch khắc phục.
- Tích hợp DAST vào quy trình release và kiểm thử lại sau thay đổi.

## 1. DAST kiểm tra điều gì?

DAST quan sát ứng dụng qua giao diện mà client có thể sử dụng. Tùy phạm vi, client có thể là trình duyệt, API client, ứng dụng mobile hoặc một công cụ kiểm thử tự động. DAST tập trung vào hành vi của ứng dụng đang chạy, ví dụ:

- Route, endpoint, phương thức và chức năng được công bố.
- Cách server xác thực danh tính và kiểm tra quyền trên từng tài nguyên.
- Cách ứng dụng xử lý input, encode output và phản hồi lỗi.
- Quản lý session, cookie, token, logout và timeout.
- Upload, download, export, search và các thao tác nghiệp vụ.
- CORS, security headers, TLS, cache, redirect và cấu hình proxy.
- API schema, version, rate limit và cách xử lý request không hợp lệ.
- Tương tác với database, storage, queue, webhook và dịch vụ bên ngoài.

Một DAST scan thường có thể phát hiện một số lỗi injection, XSS, cấu hình sai, thông tin rò rỉ và điểm vào chưa được bảo vệ. Tuy nhiên, công cụ không tự hiểu mọi quy tắc nghiệp vụ. Các vấn đề như một người dùng có thể duyệt quy trình phê duyệt của người khác hoặc một thao tác hợp lệ về kỹ thuật nhưng sai chính sách kinh doanh thường cần kịch bản thủ công có ngữ cảnh.

## 2. DAST và các phương pháp kiểm thử khác

Các phương pháp bổ trợ cho nhau:

| Phương pháp | Thời điểm và dữ liệu | Điểm mạnh | Giới hạn thường gặp |
|---|---|---|---|
| SAST | Phân tích source code hoặc bytecode mà không cần chạy ứng dụng | Tìm luồng dữ liệu nguy hiểm, API sử dụng sai và lỗi trong mã | Có thể thiếu ngữ cảnh triển khai hoặc tạo false positive |
| SCA | Phân tích dependency và thành phần bên thứ ba | Phát hiện thư viện, phiên bản và license có rủi ro | Không chứng minh thành phần dễ bị khai thác trong runtime |
| DAST | Gửi request tới ứng dụng đang chạy | Quan sát hành vi thực tế qua ranh giới ứng dụng | Chỉ bao phủ route và trạng thái đã được kiểm tra |
| IAST | Thu thập thông tin từ ứng dụng đang chạy qua agent hoặc instrumentation | Liên kết request với vị trí xử lý bên trong | Cần tích hợp agent và có thể không bao phủ mọi môi trường |
| Penetration testing | Kiểm thử có mục tiêu do chuyên gia thực hiện | Đánh giá attack path, logic nghiệp vụ và chuỗi điểm yếu | Phụ thuộc phạm vi, thời gian và kỹ năng của đội kiểm thử |

DAST không thay thế SAST hoặc SCA. Một kết quả DAST sạch chỉ cho biết các kịch bản và điểm vào đã kiểm tra chưa cho thấy vấn đề theo cấu hình scan. Nó không chứng minh ứng dụng không có lỗi trong code path chưa được thực thi.

## 3. Xác định phạm vi và ủy quyền

Trước khi chạy DAST, ghi rõ:

1. Ứng dụng, hostname, IP, API, version và môi trường được phép kiểm thử.
2. Các route, vai trò người dùng và luồng nghiệp vụ nằm trong phạm vi.
3. Thời gian, nguồn mạng, giới hạn request và mức concurrency.
4. Loại scan được phép: passive, active mức thấp hay kiểm thử thủ công có kiểm soát.
5. Những chức năng không được gọi, như thanh toán thật, gửi email/SMS, xóa dữ liệu hoặc thay đổi quyền production.
6. Tài khoản thử nghiệm, dữ liệu giả, cách reset và đầu mối hỗ trợ.
7. Điều kiện dừng khi có lỗi dịch vụ, tăng tải, dữ liệu thật xuất hiện hoặc phát hiện nghiêm trọng.
8. Nơi lưu report, cách che dữ liệu và người được phép truy cập.

Ưu tiên môi trường staging hoặc test có cấu hình gần production. Nếu chỉ có thể kiểm tra production, cần phê duyệt riêng, giới hạn chặt request và chỉ dùng các phép thử không làm thay đổi trạng thái. Không chạy active scan mặc định trên hệ thống chưa được ủy quyền. Không mở rộng crawl sang hostname bên thứ ba hoặc dịch vụ ngoài phạm vi khi gặp redirect hoặc liên kết ngoài.

## 4. Chuẩn bị môi trường và dữ liệu thử nghiệm

DAST có thể tạo nhiều request, làm thay đổi session hoặc kích hoạt chức năng nghiệp vụ. Chuẩn bị trước:

- Bản triển khai và cấu hình tương ứng với phiên bản cần đánh giá.
- Tài khoản thử nghiệm theo vai trò, tenant và mức quyền.
- Dữ liệu giả có thể tạo lại hoặc xóa theo quy trình.
- Hộp thư, webhook receiver và dịch vụ mock dành riêng cho kiểm thử nếu cần.
- Nhật ký ứng dụng, gateway và hệ thống giám sát để đối chiếu request.
- Cách khôi phục trạng thái sau kiểm thử và người có quyền dừng scan.

Không dùng tài khoản khách hàng hoặc dữ liệu cá nhân thật làm fixture nếu không cần thiết. Không dùng tài khoản quản trị production cho scan tự động nếu có thể cấp vai trò giới hạn. Credential thử nghiệm phải được lưu an toàn, có thời hạn và thu hồi sau khi hoàn tất.

## 5. Lập bản đồ ứng dụng trước khi scan

Một DAST scan chỉ kiểm tra được những route và trạng thái mà nó khám phá hoặc được cung cấp. Trước khi chạy, thu thập:

- Sitemap, route list và điều hướng chính của website.
- OpenAPI/Swagger hoặc API catalog đã được phê duyệt.
- Luồng đăng nhập, đăng xuất, reset password và MFA.
- Vai trò, tenant và chức năng theo quyền.
- Các chức năng upload, download, search, export và webhook.
- SPA route, API gọi nền, GraphQL, WebSocket hoặc gRPC gateway nếu có.
- Các hostname phụ trợ, CDN, static storage và service dependency trong phạm vi.

Tạo danh sách route dự kiến và gắn nhãn public, authenticated, role-specific hoặc admin-only. Đối chiếu route do scanner phát hiện với danh sách thiết kế để tìm endpoint mới, route cũ và điểm vào chưa có owner.

## 6. Crawl và khám phá route

Crawl giúp tìm liên kết và request có thể truy cập từ các điểm bắt đầu. Có thể kết hợp crawl tự động với điều hướng thủ công qua các luồng nghiệp vụ. Với SPA, scanner có thể cần trình duyệt thật hoặc cấu hình hỗ trợ JavaScript để quan sát route và API được gọi sau khi trang tải.

Kiểm soát crawl bằng:

- Danh sách hostname và context được phép.
- Giới hạn độ sâu, số URL, thời gian và concurrency.
- Loại trừ logout, delete, purchase, send, invite và các route làm thay đổi dữ liệu.
- Quy tắc không theo redirect ra ngoài phạm vi.
- Bộ lọc query parameter và đường dẫn sinh động để tránh vòng lặp.
- Tài khoản và trạng thái session dành riêng cho từng vai trò.

Không để crawler tự gửi form hoặc thực hiện mọi action mà không đánh giá tác động. Những route thay đổi trạng thái cần được đánh dấu rõ và kiểm tra bằng test case riêng với dữ liệu giả.

## 7. Kiểm tra xác thực và session

Với từng luồng xác thực, kiểm tra:

- Đăng nhập sai, thiếu trường hoặc định dạng không hợp lệ được xử lý an toàn.
- Session ID được thay mới sau khi đăng nhập hoặc thay đổi quyền.
- Cookie có thuộc tính phù hợp như Secure, HttpOnly và SameSite.
- Session hết hạn theo idle timeout và absolute timeout đã định nghĩa.
- Logout vô hiệu hóa session hoặc token theo thiết kế.
- Reset password và MFA recovery không tạo đường vòng yếu hơn.
- Redirect sau đăng nhập chỉ tới đích được phép.
- Thông báo lỗi không tiết lộ quá mức trạng thái tài khoản hoặc chi tiết nội bộ.

DAST có thể dùng nhiều session để kiểm tra trạng thái khác nhau. Không chia sẻ một session quản trị cho nhiều scan đồng thời vì kết quả có thể lẫn trạng thái hoặc làm mất hiệu lực token. Ghi rõ cách scanner lấy và làm mới session; khi xác thực thất bại, kết quả của route được bảo vệ có thể không đáng tin.

## 8. Kiểm tra authorization và ranh giới tenant

Xác thực cho biết chủ thể là ai; authorization quyết định chủ thể được phép làm gì. DAST cần kiểm tra các route bằng vai trò và dữ liệu thử nghiệm khác nhau:

- Người dùng thường không truy cập được chức năng quản trị.
- Người dùng thuộc tenant A không xem hoặc sửa dữ liệu tenant B.
- Người dùng không sở hữu đối tượng không thể đọc, cập nhật hoặc xóa đối tượng đó.
- Vai trò chỉ đọc không thể thực hiện thao tác thay đổi.
- Tài khoản bị vô hiệu hóa hoặc session đã hết hạn không tiếp tục truy cập.
- API backend thực thi kiểm tra quyền độc lập với việc giao diện có ẩn nút hay không.

Sử dụng hai hoặc nhiều tài khoản thử nghiệm do chủ hệ thống cấp, với đối tượng giả đã biết. Không dò ID thật hoặc thử truy cập dữ liệu khách hàng khác. Ghi request và response đã che, vai trò, tenant, đối tượng thử và kết quả mong đợi.

## 9. Kiểm tra xử lý input và output

DAST gửi dữ liệu thử nghiệm vào các điểm nhập liệu như query parameter, path, JSON body, form, header, cookie và upload. Mục tiêu là xác định ứng dụng có xác thực, chuẩn hóa và xử lý dữ liệu an toàn không.

Các nhóm cần xem xét:

- Injection vào truy vấn dữ liệu, template, command hoặc biểu thức.
- XSS phản chiếu, lưu trữ hoặc dựa trên DOM.
- Path traversal và truy cập tệp ngoài phạm vi cho phép.
- SSRF trong chức năng lấy URL hoặc tích hợp server-to-server.
- Deserialization hoặc parser xử lý dữ liệu không tin cậy.
- Validation sai kiểu, giới hạn độ dài và cấu trúc JSON/XML.
- Encoding output và xử lý ký tự đặc biệt theo ngữ cảnh.
- Thông báo lỗi làm lộ stack trace, đường dẫn hoặc cấu hình.

Trong scan tự động, dùng payload an toàn của công cụ và giới hạn ở môi trường được phê duyệt. Không sử dụng payload phá hoại, không đọc file hệ thống, không thực thi lệnh, không gọi tới metadata service thật hoặc endpoint ngoài phạm vi. Khi cần chứng minh vấn đề, ưu tiên dấu hiệu phản hồi vô hại và dữ liệu giả.

## 10. Kiểm tra API

API thường có nhiều route và schema hơn phần giao diện. Nếu có OpenAPI hoặc schema đã phê duyệt, nhập vào công cụ DAST để tăng độ bao phủ. Kiểm tra:

- Route, method và content type đúng với hợp đồng.
- Authentication và authorization theo từng operation.
- Kiểu dữ liệu, required field, enum, giới hạn số lượng và độ dài.
- Object-level và function-level authorization.
- Phản hồi chỉ chứa trường cần thiết, không lộ secret hoặc dữ liệu nội bộ.
- Rate limit, quota, pagination và giới hạn tài nguyên.
- Version cũ, endpoint deprecated và route không còn trong catalog.
- CORS, cache, error handling và header bảo mật.

Với GraphQL, kiểm tra schema và quyền ở resolver trong môi trường được phép; không tạo truy vấn lồng sâu hoặc truy vấn gây tải lớn. Với WebSocket, kiểm tra xác thực lúc thiết lập kết nối và quyền của từng message. Với gRPC, dùng schema và gateway được cung cấp, đồng thời giới hạn phương thức có thể làm thay đổi dữ liệu.

## 11. Kiểm tra upload, download và luồng nghiệp vụ

Các chức năng file và workflow có thể tạo điểm phơi lộ lớn. Trong môi trường test, sử dụng file vô hại, dung lượng nhỏ và dữ liệu giả. Kiểm tra:

- Kiểu file, phần mở rộng, MIME type và giới hạn dung lượng.
- Tên file, đường dẫn lưu và quyền truy cập sau upload.
- Quyền đọc hoặc xóa file theo owner và tenant.
- Nội dung trả về khi download và header xử lý file.
- File tạm, preview, export và URL ký có thời hạn.
- Quy trình duyệt, phê duyệt, hoàn tiền, thay đổi email hoặc reset tài khoản.
- Chống lặp thao tác và xác minh trạng thái chuyển tiếp hợp lệ.

Không kích hoạt thanh toán, gửi thông báo thật, xóa dữ liệu hoặc thay đổi trạng thái kinh doanh trên production. Tạo stub hoặc sandbox cho dịch vụ ngoài và dùng tài khoản thử nghiệm. Nếu không thể tạo môi trường an toàn, đánh dấu chức năng cần kiểm thử thủ công có phê duyệt riêng.

## 12. Kiểm tra cấu hình runtime và kênh truyền

DAST có thể quan sát các cấu hình được trình duyệt hoặc API client nhìn thấy:

- TLS, chứng thư, redirect HTTP sang HTTPS và hostname.
- Security headers như Content-Security-Policy, HSTS, X-Content-Type-Options và Referrer-Policy.
- Cookie flags, CORS và chính sách cache.
- Server banner, debug header và lỗi chi tiết.
- Directory listing, file mặc định, source map và tài liệu API.
- Redirect tới hostname ngoài, URL mở và callback.
- Thông tin nhạy cảm trong response header hoặc body.

Không kết luận một header thiếu là lỗ hổng nghiêm trọng nếu chưa đánh giá chức năng và mô hình đe dọa. Ghi cấu hình quan sát, route và tác động. Một số header chỉ phù hợp với loại ứng dụng hoặc nội dung nhất định.

## 13. Ví dụ chạy DAST baseline

OWASP ZAP có chế độ baseline phù hợp để crawl và thực hiện passive scan với mức tác động thấp hơn active scan. Ví dụ dưới đây minh họa kiểm tra một ứng dụng staging đã được phê duyệt:

```bash
docker run --rm -t \
  ghcr.io/zaproxy/zaproxy:stable \
  zap-baseline.py \
  -t https://staging.example.invalid \
  -r zap-baseline-report.html \
  -J zap-baseline-report.json
```

Xác nhận phiên bản image và cú pháp theo tài liệu của phiên bản được tổ chức phê duyệt. Đảm bảo hostname nằm trong phạm vi, report được lưu an toàn và scanner không theo redirect ra ngoài. Baseline scan chủ yếu hỗ trợ crawl và passive checks; nó không thay thế active scan hoặc kiểm thử nghiệp vụ.

Active scan có thể gửi payload thay đổi cách ứng dụng xử lý dữ liệu và tạo tải. Chỉ bật trong môi trường test hoặc staging có dữ liệu giả, với chính sách scan, giới hạn tốc độ, danh sách loại trừ và điều kiện dừng đã được phê duyệt. Không dùng ví dụ này làm lý do chạy active scan trên một website bất kỳ.

## 14. Quản lý độ bao phủ

Một báo cáo DAST cần thể hiện phần nào đã được kiểm tra và phần nào chưa. Theo dõi:

- Số route phát hiện so với route trong inventory hoặc API catalog.
- Số route public, authenticated, role-specific và admin-only đã được kiểm tra.
- Số vai trò, tenant và trạng thái session được bao phủ.
- Số request thành công, bị chặn, lỗi hoặc không thể kiểm tra.
- Các route bị loại trừ và lý do.
- Các chức năng cần thao tác thủ công hoặc dữ liệu đặc biệt.
- Môi trường, phiên bản build, thời gian và cấu hình scanner.

Không dùng số lượng request làm đại diện duy nhất cho độ bao phủ. Một scan có hàng nghìn request nhưng chỉ đi qua trang chủ có thể bỏ sót API và workflow quan trọng. Đối chiếu route, vai trò, dữ liệu và trạng thái với kế hoạch kiểm thử.

## 15. Triage và xác minh phát hiện

Mỗi cảnh báo cần được xem xét trước khi chuyển thành finding. Xác minh:

1. Request có nằm trong phạm vi và có được tạo bởi scanner đúng phiên không?
2. Điều kiện có thể tái hiện trên cùng phiên bản và môi trường không?
3. Phản hồi có thực sự chứng minh tác động hay chỉ là heuristic?
4. Có kiểm soát ở gateway hoặc lớp khác làm thay đổi kết quả không?
5. Dữ liệu thử có phải dữ liệu giả và có ảnh hưởng trạng thái không?
6. Phát hiện đã có ticket hoặc ngoại lệ hợp lệ chưa?

Phân loại kết quả thành confirmed, likely, needs manual review, false positive hoặc not applicable. Giữ request/response đã che, route, thời gian, công cụ, rule ID và điều kiện tái hiện. Không đính kèm cookie, token, mật khẩu hoặc dữ liệu cá nhân thật vào report.

Severity kỹ thuật cần được đánh giá cùng exposure, tài sản, dữ liệu, khả năng khai thác và attack path. Một lỗi chỉ lộ stack trace có tác động khác với lỗi cho phép truy cập hồ sơ của tenant khác. Không gán mức ưu tiên chỉ dựa trên nhãn của scanner.

## 16. Khắc phục và kiểm thử lại

Khi finding được xác nhận:

- Liên kết finding với owner ứng dụng, API, hạ tầng hoặc nhà cung cấp.
- Mô tả nguyên nhân gốc và đường tấn công có thể xảy ra.
- Chọn biện pháp sửa code, policy, gateway, cấu hình hoặc quyền.
- Xác định mitigation nếu chưa thể sửa ngay.
- Đặt tiêu chí nghiệm thu, phạm vi regression và thời hạn.
- Triển khai qua quy trình thay đổi có kiểm soát.
- Chạy lại test case và scan phù hợp trên phiên bản mới.
- Kiểm tra không làm hỏng chức năng hợp lệ và không tạo lỗi mới.

Không đóng finding chỉ vì scanner không còn cảnh báo. Cần xác minh cùng route, vai trò, request và điều kiện ban đầu; kiểm tra cả những route tương tự hoặc instance khác có cùng nguyên nhân. Nếu scan không thể tái hiện do thay đổi môi trường, ghi rõ giới hạn và dùng bằng chứng cấu hình hoặc kiểm thử bổ sung.

## 17. Tích hợp DAST vào SDLC và CI/CD

Có thể bố trí các lớp kiểm thử theo giai đoạn:

- Khi pull request: chạy unit/integration security tests và kiểm tra route mới.
- Sau deploy lên ephemeral environment: chạy DAST baseline với dữ liệu giả.
- Trước release: chạy scan có xác thực theo vai trò và API schema.
- Định kỳ trên staging: rà soát route, cấu hình và dependency runtime.
- Sau thay đổi lớn: kiểm tra lại các điểm vào, trust boundary và workflow liên quan.
- Sau sự cố: kiểm thử xác nhận biện pháp khắc phục và tìm đường truy cập tương tự.

Pipeline cần lưu phiên bản scanner, cấu hình, phạm vi và report có kiểm soát. Định nghĩa điều kiện fail cho finding nghiêm trọng, cơ chế triage và ngoại lệ có thời hạn. Không để scan tự động làm gián đoạn production hoặc tạo thay đổi dữ liệu không được phê duyệt.

## 18. Chỉ số và quản trị kết quả

Theo dõi các chỉ số:

- Tỷ lệ ứng dụng và API quan trọng có DAST trong chu kỳ release.
- Tỷ lệ route và vai trò được bao phủ so với kế hoạch.
- Số finding xác nhận theo mức severity và loại điểm yếu.
- Tỷ lệ false positive và cảnh báo cần xác minh thủ công.
- Thời gian từ phát hiện đến owner nhận việc và khắc phục.
- Tỷ lệ finding được xác minh lại sau thay đổi.
- Số route mới hoặc route không có owner được phát hiện.
- Số lần scan bị dừng do lỗi, tải hoặc phạm vi sai.
- Tỷ lệ ngoại lệ quá hạn và finding tái xuất hiện.

Đánh giá xu hướng theo ứng dụng, môi trường và nhóm owner. Một ứng dụng có ít finding nhưng coverage thấp không nhất thiết an toàn hơn ứng dụng có nhiều finding được phát hiện nhờ scan sâu. Báo cáo cần thể hiện cả rủi ro lẫn độ bao phủ.

## 19. Sai lầm thường gặp

**Chạy scan mà không xác định phạm vi.** Crawler có thể theo redirect hoặc link ra hệ thống ngoài. Khóa hostname, context và giới hạn trước khi chạy.

**Chỉ scan khi chưa đăng nhập.** Nhiều chức năng và dữ liệu chỉ xuất hiện sau xác thực. Cần kiểm thử theo vai trò và tenant bằng tài khoản thử nghiệm.

**Tin rằng một scan sạch chứng minh ứng dụng an toàn.** Route chưa khám phá, workflow chưa chạy và logic nghiệp vụ vẫn có thể chứa lỗi.

**Bật active scan trên production theo mặc định.** Payload và request lặp có thể gây tải hoặc thay đổi trạng thái. Dùng môi trường test và dữ liệu giả.

**Bỏ qua lỗi xác thực của scanner.** Nếu session hết hạn, route được bảo vệ có thể chưa được kiểm tra. Theo dõi coverage và trạng thái đăng nhập.

**Đóng finding theo nhãn công cụ.** Cần xác minh tác động, điều kiện và bằng chứng trước khi phân loại.

**Không kiểm thử lại sau sửa.** Một thay đổi ở gateway có thể không áp dụng cho mọi route hoặc instance. Lặp lại test case ban đầu và kiểm tra vùng lân cận.

## 20. Checklist DAST

- [ ] Phạm vi, môi trường, hostname và ủy quyền đã được ghi nhận.
- [ ] Tài khoản thử nghiệm, vai trò, tenant và dữ liệu giả đã sẵn sàng.
- [ ] Route, API schema và workflow quan trọng đã được lập danh sách.
- [ ] Crawler có giới hạn độ sâu, concurrency, redirect và route loại trừ.
- [ ] Passive và active scan được phân biệt, mức scan được phê duyệt.
- [ ] Đã kiểm tra xác thực, session, authorization và ranh giới tenant.
- [ ] Đã kiểm tra input/output, API, upload/download và cấu hình runtime phù hợp.
- [ ] Các thao tác làm thay đổi trạng thái có sandbox và dữ liệu thử riêng.
- [ ] Report có coverage, phiên bản scanner, cấu hình và bằng chứng đã che.
- [ ] Finding đã được triage, gán owner, mức ưu tiên và tiêu chí khắc phục.
- [ ] Kiểm thử lại xác nhận sửa lỗi và không phá chức năng hợp lệ.
- [ ] Kết quả được đưa vào quy trình release và inventory bề mặt tấn công.

## 21. Bài tập áp dụng

Một ứng dụng quản lý đơn hàng có website SPA, API REST, trang quản trị, upload hóa đơn và webhook từ nhà cung cấp vận chuyển. Chủ hệ thống cung cấp staging có dữ liệu giả và ba tài khoản thử nghiệm: khách hàng, nhân viên hỗ trợ và quản trị viên. API catalog có 42 route; inventory chỉ ghi nhận 35 route. Scan baseline tìm thấy 48 route, trong đó một số route trùng theo version và một route debug chưa có owner.

Hãy lập kế hoạch DAST:

1. Xác định phạm vi, loại scan, giới hạn request và điều kiện dừng.
2. Lập ma trận route theo public, authenticated, role-specific và admin-only.
3. Chọn luồng kiểm thử cho ba vai trò, tenant và session.
4. Xác định cách kiểm tra upload, API authorization, webhook, cache và lỗi runtime bằng dữ liệu giả.
5. Đối chiếu 42 route trong catalog, 35 route trong inventory và 48 route scanner phát hiện; phân loại phần chênh lệch cần xác minh.
6. Xác định bằng chứng và cách triage route debug chưa có owner.
7. Viết tiêu chí nghiệm thu và kiểm thử lại sau khi khắc phục.
8. Đề xuất chỉ số coverage và quy trình đưa DAST vào mỗi lần release.

Đầu ra cần có scope statement, route matrix, test case, cấu hình scan, danh sách finding giả lập, owner, tiêu chí dừng và kế hoạch retest. Không chạy thử trên hệ thống thật ngoài môi trường được cấp.

## Kết luận

DAST kiểm tra hành vi bảo mật của ứng dụng khi đang chạy, qua những request và trạng thái mà client thực sự có thể tiếp cận. Xác định phạm vi và môi trường an toàn, lập bản đồ route, kiểm thử theo vai trò, đánh giá input/output và cấu hình runtime, rồi triage bằng chứng và xác minh sau khắc phục. Khi được tích hợp vào release và theo dõi cùng độ bao phủ, DAST giúp tổ chức phát hiện điểm yếu tại các ranh giới ứng dụng đang vận hành và giữ bề mặt tấn công phù hợp với thiết kế.
