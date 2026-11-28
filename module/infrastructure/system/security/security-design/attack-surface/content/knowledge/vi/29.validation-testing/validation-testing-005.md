# Unauthenticated testing

## Bối cảnh

Một phần bề mặt tấn công có thể được tiếp cận mà không cần đăng nhập. Website công khai, API, endpoint hỗ trợ, trang quản trị, tài liệu API, tệp tĩnh, webhook và dịch vụ hạ tầng đều có thể phản hồi yêu cầu ẩn danh. Một số điểm được thiết kế để công khai; những điểm khác chỉ nên hoạt động sau khi xác thực. Nếu ranh giới này bị cấu hình sai, người ngoài có thể đọc dữ liệu, truy cập chức năng nội bộ hoặc thu thập thông tin giúp chuẩn bị một cuộc tấn công tiếp theo.

Unauthenticated testing là hoạt động kiểm tra hệ thống từ trạng thái không có danh tính đã được xác thực, nhằm xác định những tài nguyên và chức năng nào có thể truy cập ẩn danh, dữ liệu nào bị tiết lộ và các ranh giới xác thực có được thực thi đúng hay không. Hoạt động này giúp xác minh bề mặt công khai theo góc nhìn của một người chưa đăng nhập.

Phép thử cần bắt đầu từ phạm vi được ủy quyền, danh sách tài sản và hợp đồng truy cập mong đợi. Không phải mọi phản hồi HTTP 200 đều là lỗ hổng: nội dung công khai có thể được phép truy cập. Ngược lại, một trang đăng nhập trả về 200 không chứng minh tài nguyên phía sau đã được bảo vệ. Người kiểm thử phải xem xét nội dung phản hồi, hành vi chuyển hướng, dữ liệu trả về, cookie, cache và các tác động có thể xảy ra.

## Kết quả cần đạt

Sau bài học, người học có thể:

- Xác định phạm vi và điều kiện an toàn cho kiểm thử ẩn danh.
- Lập danh sách điểm vào công khai từ inventory và nguồn discovery được phép.
- Kiểm tra xác thực ở website, API, tệp tĩnh và giao diện quản trị bằng yêu cầu không kèm thông tin xác thực.
- Phân biệt truy cập công khai được thiết kế với truy cập trái phép.
- Thu thập bằng chứng tối thiểu, đánh giá tác động và lập báo cáo có thể tái hiện.
- Kiểm thử lại sau khắc phục để xác nhận ranh giới xác thực đã được thực thi.

## 1. Mục tiêu và giới hạn của kiểm thử ẩn danh

Kiểm thử ẩn danh trả lời câu hỏi: “Một client chưa đăng nhập có thể nhìn thấy hoặc thực hiện điều gì?”. Phép thử không cần sử dụng tài khoản hợp lệ, cookie phiên đã xác thực hoặc token truy cập. Nếu công cụ tự động gửi cookie từ phiên trước, kết quả không còn đại diện cho trạng thái ẩn danh.

Các mục tiêu thường gặp:

- Xác nhận tài nguyên cần bảo vệ không thể đọc trực tiếp khi chưa đăng nhập.
- Phát hiện API hoặc route mới bị công bố ngoài dự kiến.
- Kiểm tra dữ liệu nhạy cảm có xuất hiện trong HTML, JSON, JavaScript, source map, tệp backup hoặc thông báo lỗi hay không.
- Kiểm tra giao diện quản trị, endpoint debug, health detail và tài liệu API có công khai quá mức hay không.
- Xác định metadata có thể hỗ trợ lập bản đồ hệ thống, như phiên bản, tên nội bộ, stack trace hoặc cấu hình.
- Kiểm tra chính sách cache và CDN để tránh nội dung riêng tư bị phục vụ cho client ẩn danh.

Kiểm thử này không chứng minh toàn bộ cơ chế xác thực và ủy quyền an toàn. Nó chỉ đánh giá những đường truy cập không có danh tính xác thực. Sau đó, các phép thử có tài khoản với vai trò khác nhau cần xác minh quyền theo đối tượng và chức năng.

## 2. Xác định phạm vi và quy tắc thực hiện

Trước khi gửi yêu cầu, xác nhận bằng văn bản:

1. Tên miền, IP, ứng dụng, API và môi trường được phép kiểm thử.
2. Khoảng thời gian, nguồn mạng và giới hạn tốc độ yêu cầu.
3. Những loại yêu cầu được phép, chẳng hạn GET, HEAD và OPTIONS.
4. Những endpoint hoặc dữ liệu nhạy cảm cần tránh truy xuất sâu.
5. Đầu mối liên hệ khi dịch vụ chậm, lỗi hoặc phát sinh ảnh hưởng.
6. Cách lưu bằng chứng, che dữ liệu và thời hạn lưu giữ.
7. Điều kiện dừng và quy trình thông báo phát hiện nghiêm trọng.

Ưu tiên kiểm tra thụ động và yêu cầu đọc không làm thay đổi trạng thái. Chỉ sử dụng POST, PUT, PATCH hoặc DELETE khi có endpoint thử nghiệm riêng, dữ liệu giả và chấp thuận cụ thể. Không thử đăng nhập hàng loạt, dò mật khẩu, gây tải lớn, tạo tài khoản thật, thay đổi dữ liệu khách hàng hoặc vượt ra ngoài phạm vi được giao.

Nếu phát hiện tài nguyên nhạy cảm có thể truy cập ẩn danh, chỉ thu thập lượng bằng chứng tối thiểu để chứng minh vấn đề. Không tải toàn bộ cơ sở dữ liệu, tài liệu khách hàng, backup hoặc secret. Dừng truy cập sâu, ghi nhận URL, thời gian, loại dữ liệu và một mẫu đã được che phù hợp với chính sách, sau đó thông báo theo quy trình.

## 3. Lập bản đồ điểm vào ẩn danh

Kết hợp các nguồn được phép để lập danh sách điểm kiểm tra:

| Nguồn | Điểm có thể tìm thấy | Câu hỏi kiểm tra |
|---|---|---|
| Asset inventory và DNS | Hostname, subdomain, IP, CNAME | Tài sản nào được công bố và owner là ai? |
| EASM hoặc discovery đã phê duyệt | Cổng, dịch vụ, banner và thay đổi public | Dịch vụ nào phản hồi từ vùng Internet? |
| Website và liên kết điều hướng | Route, form, tệp tĩnh, trang trợ giúp | Nội dung nào được phép xem khi chưa đăng nhập? |
| API gateway và OpenAPI | API route, version, schema và endpoint | Route nào cần xác thực, route nào công khai có chủ đích? |
| JavaScript và source map được công bố | Đường dẫn API, tên chức năng và cấu hình client | Có lộ endpoint nội bộ hoặc dữ liệu nhạy cảm không? |
| CDN và object storage | Tệp, ảnh, tài liệu, bản sao và cache | Quyền đọc công khai có đúng với phân loại dữ liệu? |
| Cloud và service catalog | Cổng quản trị, health check, dashboard | Có giao diện vận hành bị phơi lộ ngoài dự kiến? |
| Chứng thư số và lịch sử thay đổi | Hostname và dịch vụ mới | Có điểm vào chưa được đưa vào inventory? |

Mỗi điểm vào cần có ID, URL hoặc địa chỉ, phương thức, môi trường, owner, mục đích, yêu cầu xác thực theo thiết kế và nguồn phát hiện. Không coi mọi hostname tìm thấy đều thuộc phạm vi; xác minh quyền sở hữu và ủy quyền trước khi kiểm thử.

## 4. Thiết lập trạng thái ẩn danh đúng cách

Một phép thử ẩn danh phải loại bỏ thông tin xác thực có thể tự động được gửi kèm. Tạo phiên kiểm thử riêng, không nhập thông tin đăng nhập, không dùng cookie cũ và không thêm `Authorization` header. Kiểm tra cấu hình proxy, trình duyệt và công cụ để tránh tự động gắn token.

Với API, gửi yêu cầu không có header xác thực. Ví dụ dưới đây dùng tên miền giả lập dành cho tài liệu:

```bash
curl --include --max-time 10 \
  --header 'Accept: application/json' \
  'https://api.example.invalid/v1/account/profile'
```

Lệnh không theo redirect tự động và không kèm cookie hay bearer token. Nếu phản hồi là chuyển hướng, xem `Location` trước khi quyết định có tiếp tục. Không tự động theo redirect sang hostname khác khi chưa xác minh hostname đó nằm trong phạm vi.

Có thể kiểm tra metadata của endpoint bằng HEAD nếu dịch vụ hỗ trợ:

```bash
curl --head --max-time 10 \
  'https://api.example.invalid/v1/account/profile'
```

HEAD có thể được xử lý khác GET tùy ứng dụng. Vì vậy, kết quả HEAD không thay thế việc xác minh phản hồi GET trong phạm vi an toàn. Ghi rõ phương thức đã dùng trong bằng chứng.

Với trình duyệt, dùng cửa sổ riêng tư hoặc profile thử nghiệm sạch, xóa cookie và storage của ứng dụng trước khi bắt đầu. Xác minh request không chứa cookie phiên, token hoặc client certificate ngoài dự kiến. Không dùng profile cá nhân đang đăng nhập vào dịch vụ thật.

## 5. Kiểm tra hành vi HTTP và quyết định truy cập

Không đánh giá chỉ bằng status code. Xem đồng thời:

- Status code và chuỗi redirect.
- Nội dung body, schema JSON và dữ liệu thực tế.
- Header `WWW-Authenticate`, `Location`, `Cache-Control`, `Set-Cookie` và header CORS.
- Thời gian phản hồi, kích thước và loại nội dung.
- Thông báo lỗi, stack trace, tên máy chủ và metadata nội bộ.
- Việc cùng URL có trả nội dung khác nhau theo cookie hoặc cache key hay không.

Một số cách phản hồi thường gặp:

| Phản hồi | Cách diễn giải | Việc cần xác minh |
|---|---|---|
| `200 OK` | Yêu cầu được xử lý | Nội dung có thực sự được phép công khai không? |
| `301` / `302` / `307` / `308` | Chuyển hướng | Đích có phải trang đăng nhập hoặc hostname hợp lệ trong phạm vi? |
| `401 Unauthorized` | Thiếu hoặc không có thông tin xác thực hợp lệ | Có challenge phù hợp và không trả dữ liệu bảo vệ trong body không? |
| `403 Forbidden` | Server từ chối yêu cầu | Quyền truy cập bị chặn ở phía server hay chỉ bị ẩn ở giao diện? |
| `404 Not Found` | Không tìm thấy hoặc cố ý che sự tồn tại | Có nhất quán với hợp đồng API và các route tương tự không? |
| `5xx` | Lỗi phía server | Có lộ stack trace, cấu hình hoặc dữ liệu nội bộ không? |

Ứng dụng có thể dùng 404 để che endpoint được bảo vệ hoặc chuyển hướng tới trang đăng nhập. Không bắt buộc mọi tài nguyên riêng tư phải trả 401. Tiêu chí đúng là client ẩn danh không nhận được nội dung hoặc khả năng thực hiện hành động ngoài thiết kế.

## 6. Kiểm tra website và giao diện quản trị

Kiểm tra các nhóm route sau bằng trạng thái chưa đăng nhập:

- Trang tài khoản, hồ sơ, lịch sử đơn hàng và dữ liệu cá nhân.
- Trang quản trị, dashboard vận hành và chức năng hỗ trợ.
- Route debug, metrics, profiling, diagnostics và health detail.
- Trang tìm kiếm, export, báo cáo, download và preview.
- Trang tài liệu nội bộ, source map, file cấu hình hoặc artifact triển khai.
- Endpoint dùng cho reset, invite, xác minh và thay đổi thông tin tài khoản.

Với từng route, xác định kỳ vọng công khai. Trang marketing hoặc tài liệu sản phẩm có thể trả 200; trang hồ sơ cá nhân phải yêu cầu danh tính. Nếu route riêng tư trả HTML khung giao diện nhưng dữ liệu được tải từ API khác, kiểm tra API đó riêng. Ẩn nút hoặc chuyển hướng bằng JavaScript không phải kiểm soát truy cập phía server.

Kiểm tra cả URL trực tiếp, không chỉ điều hướng từ trang chủ. Một liên kết không xuất hiện trên giao diện vẫn có thể được truy cập nếu server không kiểm tra xác thực. Tuy nhiên, chỉ sử dụng route thu được từ nguồn trong phạm vi; không mở rộng dò quét ngoài kế hoạch.

## 7. Kiểm tra API không có thông tin xác thực

Đối chiếu API catalog hoặc hợp đồng OpenAPI với kết quả quan sát. Với mỗi route, xác định:

1. Route được thiết kế công khai hay yêu cầu xác thực.
2. Phương thức và loại dữ liệu trả về.
3. Các tham số có thể làm thay đổi đối tượng hoặc phạm vi dữ liệu.
4. Có dữ liệu cá nhân, bí mật, metadata vận hành hoặc thông tin nội bộ không.
5. Hành vi khi thiếu token, token sai định dạng hoặc header xác thực bị bỏ trống.
6. Cache và CDN có thể lưu phản hồi riêng tư như thế nào.

Ví dụ yêu cầu ẩn danh tới endpoint hồ sơ:

```http
GET /v1/users/me HTTP/1.1
Host: api.example.invalid
Accept: application/json
Connection: close
```

Kết quả mong đợi là server từ chối hoặc chuyển hướng theo hợp đồng mà không trả hồ sơ người dùng. Nếu nhận được dữ liệu, ghi lại các trường xuất hiện và dừng trước khi thử thu thập thêm hồ sơ khác.

Kiểm tra các route export, search, report, file download và endpoint tra cứu theo ID vì chúng thường trả dữ liệu có giá trị. Trong kiểm thử ẩn danh, dùng ID thử nghiệm được cấp và không thử liệt kê ID thật. Nếu endpoint được thiết kế công khai, xác minh dữ liệu được giới hạn đúng với mục đích công khai.

## 8. Kiểm tra tệp tĩnh, storage và cache

Tệp tĩnh thường được phục vụ trực tiếp bởi web server, CDN hoặc object storage nên có thể không đi qua middleware xác thực của ứng dụng. Rà soát:

- Tệp export, backup, bản dump, log và archive.
- File cấu hình, source map, artifact build và tệp tạm.
- Tài liệu nội bộ, hợp đồng, hóa đơn hoặc tệp tải lên của người dùng.
- Directory listing và đường dẫn mặc định của storage.
- URL download có chữ ký và thời hạn, nếu hệ thống sử dụng cơ chế đó.

Một tệp có thể được công khai có chủ đích. Đối chiếu phân loại dữ liệu và chính sách chia sẻ trước khi kết luận. Không tải hàng loạt hoặc mở rộng đường dẫn để tìm dữ liệu ngoài phạm vi.

Đặc biệt chú ý cache. Phản hồi chứa dữ liệu riêng tư cần có chính sách phù hợp, thường là `Cache-Control: no-store` hoặc cấu hình tương đương theo kiến trúc. Kiểm tra CDN có phân biệt đúng cache key theo danh tính hay không. Một phản hồi riêng tư bị cache và phục vụ cho client ẩn danh là lỗi kiểm soát nghiêm trọng, ngay cả khi origin yêu cầu đăng nhập.

## 9. Kiểm tra thông tin rò rỉ và cấu hình phản hồi

Yêu cầu ẩn danh có thể tiết lộ thông tin giúp đối thủ lập bản đồ hệ thống. Đánh giá:

- Stack trace, exception, đường dẫn file và tên package.
- Phiên bản framework, server, thư viện hoặc dịch vụ chưa được che phù hợp.
- Tên host nội bộ, subnet, account ID, bucket, queue và tên môi trường.
- Header debug, trace ID hoặc thông tin triển khai không cần công khai.
- Schema API, endpoint nội bộ, ví dụ request chứa dữ liệu thật hoặc secret.
- Thông báo lỗi xác nhận sự tồn tại của tài khoản, tài nguyên hoặc tenant.

Không phải mọi metadata đều là lỗ hổng. Cần đánh giá mức nhạy cảm, khả năng hỗ trợ tấn công tiếp theo và yêu cầu công khai của sản phẩm. Không công bố chi tiết khai thác trong báo cáo gửi rộng; đặt bằng chứng nhạy cảm trong kho có phân quyền.

## 10. CORS, phương thức HTTP và các endpoint phụ trợ

Kiểm tra CORS trong bối cảnh trình duyệt: origin nào được phép đọc phản hồi, có dùng credential hay không và server có phản chiếu origin tùy ý không. CORS không thay thế xác thực; một API vẫn phải kiểm tra danh tính và quyền ở phía server. `Access-Control-Allow-Origin: *` không tự động là lỗ hổng nếu tài nguyên thực sự công khai và không dùng credential.

Có thể dùng OPTIONS để xem các phương thức được công bố:

```bash
curl --include --max-time 10 \
  --request OPTIONS \
  --header 'Origin: https://client.example.invalid' \
  --header 'Access-Control-Request-Method: GET' \
  'https://api.example.invalid/v1/public-catalog'
```

Kết quả OPTIONS chỉ là metadata về cách server xử lý preflight hoặc phương thức; nó không chứng minh GET hay thao tác thực tế được bảo vệ. Không gửi phương thức làm thay đổi dữ liệu tới endpoint sản xuất trong kiểm thử ẩn danh nếu chưa có chấp thuận và dữ liệu thử nghiệm riêng.

Rà soát các endpoint phụ trợ như `/health`, `/ready`, `/metrics`, `/debug`, `/docs` và `/openapi` chỉ khi chúng nằm trong danh sách kiểm tra được phép. Health check tối giản có thể công khai để phục vụ load balancer; thông tin dependency, cấu hình và trạng thái nội bộ chi tiết thường cần giới hạn.

## 11. Kiểm tra luồng xác thực và khôi phục từ trạng thái ẩn danh

Một số endpoint phải công khai để người dùng bắt đầu đăng nhập hoặc khôi phục tài khoản. Cần đánh giá dữ liệu và tác động của chúng:

- Trang đăng nhập không tiết lộ mật khẩu, token hoặc trạng thái phiên cũ.
- Đăng ký không tạo tài khoản với quyền mặc định quá rộng.
- Reset password không tiết lộ token, không xác nhận quá chi tiết tài khoản tồn tại và không cho phép tái sử dụng mã đã dùng.
- Invite và verify email có token đủ ngẫu nhiên, giới hạn mục đích và thời hạn.
- Endpoint bắt đầu MFA enrollment không cho phép người chưa xác thực tự gắn yếu tố vào tài khoản khác.
- Luồng khôi phục không làm suy yếu mức xác thực của tài khoản có rủi ro cao.

Ở bước ẩn danh, kiểm tra các phản hồi ban đầu và giới hạn tốc độ bằng số lượng nhỏ, được phê duyệt. Không thực hiện gửi hàng loạt email, SMS hoặc push notification. Không dùng địa chỉ thật của người khác. Nếu cần xác minh hành vi tiếp theo, sử dụng tài khoản và hộp thư thử nghiệm do chủ hệ thống cung cấp.

## 12. Ví dụ quy trình kiểm thử an toàn

Giả sử phạm vi có website `shop.example.invalid` và API `api.example.invalid`. Chủ hệ thống xác nhận trang danh mục công khai, trong khi hồ sơ khách hàng và trang quản trị phải yêu cầu đăng nhập.

| Bước | Yêu cầu ẩn danh | Kỳ vọng | Bằng chứng cần lưu |
|---|---|---|---|
| 1 | GET trang danh mục | 200 với nội dung công khai đã duyệt | URL, status và loại nội dung |
| 2 | GET API danh mục | Chỉ trả trường công khai | Schema và trường phản hồi |
| 3 | GET API hồ sơ | Từ chối hoặc chuyển tới đăng nhập, không trả hồ sơ | Status, header và body đã che |
| 4 | GET trang quản trị | Không hiển thị dữ liệu hay chức năng quản trị | Status và hành vi redirect |
| 5 | GET health endpoint | Chỉ trả trạng thái tối thiểu nếu được phép | Trường được công bố và owner xác nhận |
| 6 | HEAD tệp export thử nghiệm | Không cho đọc tệp riêng tư | Header, content length nếu có |
| 7 | GET lại URL riêng tư sau phản hồi đã xác thực trong môi trường thử | Không nhận dữ liệu từ cache của phiên khác | Cache header và kết quả kiểm tra sạch |

Nếu bước 3 trả về `200` cùng dữ liệu hồ sơ, dừng kiểm thử tại đó. Ghi nhận một mẫu tối thiểu đã che và thông báo ngay theo quy trình. Không thử tăng dần ID hoặc tải hồ sơ khác để xác định quy mô ảnh hưởng; việc xác định phạm vi dữ liệu cần được điều phối riêng.

## 13. Quy trình thực hiện từ đầu đến cuối

1. **Xác nhận phạm vi:** khóa danh sách hostname, ứng dụng, API, môi trường và nguồn mạng.
2. **Xác định hợp đồng truy cập:** phân loại endpoint công khai, endpoint yêu cầu xác thực và endpoint chỉ dành cho vận hành.
3. **Lập danh sách kiểm tra:** lấy route từ inventory, API catalog và nguồn discovery được phép.
4. **Tạo client sạch:** bỏ cookie, token, header xác thực và trạng thái đăng nhập.
5. **Gửi yêu cầu tối thiểu:** ưu tiên GET, HEAD và OPTIONS trong giới hạn tốc độ.
6. **Đọc toàn bộ ngữ cảnh phản hồi:** status, redirect, body, header, cache và dữ liệu.
7. **Đối chiếu kỳ vọng:** xác định truy cập công khai hợp lệ hay vượt ranh giới.
8. **Ghi bằng chứng:** lưu request, response đã che, thời điểm, công cụ và môi trường.
9. **Đánh giá và thông báo:** xác định tác động, mức ưu tiên, owner và hành động tiếp theo.
10. **Kiểm thử lại:** xác minh tài nguyên được bảo vệ khi không có xác thực sau khi khắc phục.

```mermaid
flowchart TD
    A[Chốt phạm vi và ủy quyền] --> B[Lập danh sách điểm vào]
    B --> C[Phân loại công khai và cần xác thực]
    C --> D[Tạo client ẩn danh sạch]
    D --> E[Gửi yêu cầu an toàn]
    E --> F[Phân tích status, body, header và cache]
    F --> G{Có truy cập hoặc lộ dữ liệu ngoài thiết kế?}
    G -- Không --> H[Ghi kết quả và bằng chứng]
    G -- Có --> I[Dừng truy cập sâu, bảo toàn bằng chứng tối thiểu]
    I --> J[Thông báo owner và xử lý]
    H --> K[Tổng hợp báo cáo]
    J --> K
    K --> L[Kiểm thử lại sau khắc phục]
```

## 14. Ghi nhận và đánh giá phát hiện

Một phát hiện nên bao gồm:

- ID, tiêu đề và tài sản bị ảnh hưởng.
- URL, phương thức, thời gian, môi trường và nguồn mạng.
- Trạng thái xác thực của client tại thời điểm kiểm thử.
- Request và response đã loại bỏ cookie, token, dữ liệu cá nhân và bí mật.
- Hành vi mong đợi theo thiết kế và hành vi quan sát được.
- Loại dữ liệu hoặc chức năng bị lộ, không sao chép dữ liệu quá mức cần thiết.
- Điều kiện tái hiện an toàn và bước kiểm tra đã thực hiện.
- Tác động, mức ưu tiên, owner, khuyến nghị và thời hạn.
- Giới hạn kiểm thử và những điều chưa xác minh.

Đánh giá severity và risk theo loại dữ liệu, mức phơi lộ, khả năng khai thác, quyền có thể đạt được và phạm vi tài sản. Một trang công khai có thêm phiên bản framework có thể là thông tin rò rỉ mức thấp; API trả hồ sơ cá nhân khi không có xác thực có thể là rủi ro nghiêm trọng. Không gán mức độ chỉ dựa trên status code.

## 15. Khắc phục và xác minh lại

Biện pháp khắc phục phụ thuộc nguyên nhân:

- Thực thi xác thực và ủy quyền ở phía server tại mọi route cần bảo vệ.
- Đặt middleware hoặc policy dùng chung ở API gateway và từng service, tránh dựa vào kiểm tra ở giao diện.
- Chặn truy cập trực tiếp tới object storage hoặc tệp riêng tư; dùng URL ký có thời hạn và phạm vi phù hợp.
- Loại bỏ endpoint debug, route cũ, source map hoặc artifact không cần công khai.
- Giới hạn dữ liệu health và diagnostics; tắt stack trace chi tiết ở production.
- Cấu hình cache để nội dung riêng tư không được chia sẻ giữa các client.
- Rà soát CORS, redirect và endpoint khôi phục để không tạo đường vòng xác thực.
- Cập nhật API catalog và inventory để phản ánh yêu cầu xác thực mới.

Sau khi triển khai, lặp lại cùng yêu cầu ẩn danh từ client sạch. Xác minh server không trả nội dung riêng tư, không thực hiện hành động và không phục vụ dữ liệu cũ từ cache. Kiểm tra các route liên quan và các bản triển khai khác trong phạm vi. Nếu cần xác nhận chức năng công khai vẫn hoạt động, kiểm tra riêng các endpoint được phép.

## 16. Chỉ số và giám sát liên tục

Để theo dõi chất lượng bề mặt công khai, có thể đo:

- Tỷ lệ endpoint đã phân loại rõ công khai hoặc yêu cầu xác thực.
- Số endpoint nhạy cảm phản hồi dữ liệu khi không có danh tính.
- Số route mới chưa được đưa vào API catalog hoặc inventory.
- Số giao diện quản trị, debug và health detail được phát hiện công khai.
- Tỷ lệ phát hiện được xác minh và tỷ lệ false positive.
- Thời gian từ phát hiện đến khi owner xác nhận và khắc phục.
- Tỷ lệ khắc phục được xác minh bằng yêu cầu ẩn danh lặp lại.
- Số lỗi do cache hoặc CDN phục vụ nội dung riêng tư sai ngữ cảnh.

Đưa kiểm tra ẩn danh vào quy trình release cho route mới và vào lịch rà soát định kỳ cho tài sản public. Khi endpoint hoặc trust boundary thay đổi, cập nhật bộ kiểm tra tương ứng. Theo dõi drift để phát hiện route bị công bố lại sau triển khai.

## 17. Sai lầm thường gặp

**Coi mọi phản hồi 200 là lỗ hổng.** Nội dung công khai có thể được phép. Phải đối chiếu với hợp đồng truy cập và dữ liệu thực tế.

**Coi trang đăng nhập là bằng chứng đủ.** Giao diện có thể chuyển hướng nhưng API hoặc tệp phía sau vẫn công khai. Kiểm tra từng route và nguồn dữ liệu.

**Dùng phiên đã đăng nhập mà quên cookie.** Kết quả không còn là kiểm thử ẩn danh. Tạo client sạch và xác nhận không có token.

**Chỉ kiểm tra giao diện.** Kiểm soát truy cập phải được thực thi ở server, API, storage và CDN.

**Tải dữ liệu để chứng minh quy mô.** Một mẫu tối thiểu đủ chứng minh truy cập trái phép. Truy cập sâu có thể gây lộ dữ liệu và vượt phạm vi.

**Bỏ qua cache.** Origin có thể được bảo vệ trong khi CDN vẫn phục vụ nội dung riêng tư đã lưu. Kiểm tra đường phân phối thực tế.

**Không kiểm tra lại sau khi vá.** Thay đổi cấu hình có thể không áp dụng trên mọi instance hoặc route. Lặp lại phép thử bằng client ẩn danh sạch.

## 18. Checklist kiểm thử ẩn danh

- [ ] Phạm vi, nguồn mạng, thời gian và loại request đã được phê duyệt.
- [ ] Danh sách hostname, route, API và tài sản đã được xác minh thuộc phạm vi.
- [ ] Endpoint đã được phân loại theo yêu cầu công khai hoặc xác thực.
- [ ] Client kiểm thử không có cookie, token hoặc thông tin xác thực lưu sẵn.
- [ ] Đã kiểm tra website, API, tệp tĩnh, quản trị và endpoint phụ trợ phù hợp.
- [ ] Đã xem status, redirect, body, header, CORS và cache.
- [ ] Không truy cập sâu hoặc tải hàng loạt dữ liệu nhạy cảm.
- [ ] Bằng chứng đã được che và lưu trong kho có kiểm soát.
- [ ] Phát hiện có owner, tác động, mức ưu tiên và khuyến nghị rõ ràng.
- [ ] Đã kiểm thử lại bằng client ẩn danh sau khắc phục.
- [ ] Inventory và API catalog đã được cập nhật khi có điểm vào mới.

## 19. Bài tập áp dụng

Một ứng dụng thương mại điện tử có các điểm vào sau trong phạm vi được phê duyệt: trang danh mục sản phẩm, API hồ sơ khách hàng, endpoint tải hóa đơn, trang quản trị, health check và tài liệu OpenAPI. Chủ hệ thống cho biết danh mục sản phẩm và health status tối thiểu được phép công khai; các mục còn lại cần xác thực.

Khi kiểm tra bằng client sạch, người học nhận được các kết quả giả lập:

| Điểm vào | Kết quả quan sát |
|---|---|
| `GET /catalog` | 200, chỉ có tên và giá sản phẩm |
| `GET /api/profile` | 200, trả email và địa chỉ của tài khoản thử nghiệm |
| `GET /invoice/test-id` | 302 tới trang đăng nhập |
| `GET /admin` | 200, trả HTML đăng nhập; chưa thấy dữ liệu quản trị |
| `GET /health` | 200, trả `{"status":"ok"}` |
| `GET /openapi.json` | 200, công bố route và schema của toàn bộ API |

Hãy thực hiện các yêu cầu:

1. Phân loại kết quả nào phù hợp với thiết kế, kết quả nào cần điều tra hoặc báo cáo.
2. Giải thích vì sao phản hồi 200 ở trang quản trị và tài liệu OpenAPI cần kiểm tra nội dung và chính sách công khai trước khi kết luận.
3. Xác định bằng chứng tối thiểu cần lưu cho API hồ sơ đang trả dữ liệu khi không có xác thực.
4. Đề xuất cách khắc phục ở server, gateway và cache nếu có nguy cơ phục vụ dữ liệu riêng tư.
5. Viết tiêu chí kiểm thử lại cho từng điểm vào sau khi sửa.
6. Nêu giới hạn để tránh truy cập thêm dữ liệu thật hoặc thực hiện thao tác làm thay đổi trạng thái.

Đầu ra cần có bảng endpoint, kỳ vọng truy cập, kết quả quan sát, bằng chứng, mức ưu tiên, owner và tiêu chí xác minh lại. Trong tình huống API hồ sơ trả dữ liệu riêng tư, dừng truy cập sâu sau khi thu thập bằng chứng tối thiểu và thông báo theo quy trình.

## Kết luận

Unauthenticated testing cho biết bề mặt công khai thực sự phản hồi như thế nào với một client chưa đăng nhập. Xác định rõ phạm vi và hợp đồng truy cập, tạo phiên sạch, kiểm tra từng điểm vào bằng yêu cầu an toàn, phân tích nội dung và cache, rồi ghi bằng chứng tối thiểu. Khi phát hiện truy cập vượt thiết kế, thông báo owner, khắc phục ở phía server và kiểm thử lại để xác nhận dữ liệu cùng chức năng được bảo vệ đúng cách.
