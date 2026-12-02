# Security headers

## Mục tiêu

Security headers là các HTTP response header hướng dẫn trình duyệt áp dụng những giới hạn bảo mật khi hiển thị hoặc xử lý nội dung từ ứng dụng. Cấu hình phù hợp có thể giảm nguy cơ clickjacking, thực thi nội dung ngoài dự kiến, gửi referrer quá mức, sử dụng tính năng trình duyệt không cần thiết và truy cập tài nguyên chéo nguồn không được phép.

Header là một lớp hardening trong kiến trúc web. Hiệu quả phụ thuộc vào nơi header được thêm, loại response, cấu hình HTTPS, nội dung thực tế và cách ứng dụng tích hợp tài nguyên bên ngoài. Một header có giá trị quá rộng hoặc không tương thích có thể làm hỏng chức năng; một header chỉ xuất hiện ở trang chính nhưng thiếu ở trang lỗi, redirect hoặc API response có thể tạo khoảng trống.

Sau bài học, người học có thể:

- Chọn security header phù hợp với mục tiêu và loại ứng dụng.
- Thiết lập CSP, HSTS, chống framing, MIME sniffing và các chính sách trình duyệt khác.
- Triển khai header nhất quán qua CDN, reverse proxy và ứng dụng.
- Kiểm thử hiệu lực, phát hiện header trùng hoặc xung đột và triển khai theo giai đoạn.
- Theo dõi thay đổi nội dung và rà soát lại policy khi kiến trúc web thay đổi.

## 1. Vai trò và giới hạn của security headers

Security headers bổ sung một lớp bảo vệ ở phía trình duyệt. Chúng có thể giảm tác động của một số lỗi web, nhưng không thay thế kiểm soát phía server. Ví dụ, Content Security Policy có thể hạn chế nguồn script mà trình duyệt thực thi, nhưng không sửa lỗi phân quyền API; HSTS yêu cầu trình duyệt dùng HTTPS, nhưng không tự cấu hình TLS đúng; `X-Content-Type-Options` hạn chế MIME sniffing, nhưng không xác thực nội dung upload.

Đánh giá header theo ba câu hỏi:

1. **Mục tiêu bảo vệ:** ngăn loại hành vi nào và ở phía trình duyệt hay server?
2. **Phạm vi áp dụng:** host, path, loại response và môi trường nào nhận header?
3. **Tác động chức năng:** header có ảnh hưởng script, frame, font, media, API hoặc tích hợp bên ngoài không?

Không sao chép một bộ header chung vào mọi ứng dụng mà không kiểm tra kiến trúc. Ứng dụng server-rendered, SPA, API thuần JSON, portal nội bộ và ứng dụng nhúng trong iframe có nhu cầu khác nhau.

## 2. Các header quan trọng

| Header | Mục đích | Cấu hình thường dùng và lưu ý |
|---|---|---|
| `Strict-Transport-Security` | Yêu cầu trình duyệt chỉ kết nối HTTPS trong thời gian chỉ định | `max-age` đủ dài; chỉ thêm `includeSubDomains` khi mọi subdomain đã hỗ trợ HTTPS |
| `Content-Security-Policy` | Giới hạn nguồn script, style, image, font, frame, connect và loại nội dung được tải | Bắt đầu với policy dựa trên nhu cầu thực tế; ưu tiên nonce/hash cho script inline |
| `X-Content-Type-Options` | Ngăn trình duyệt tự suy đoán MIME type | Giá trị `nosniff`; server phải gửi Content-Type chính xác |
| `X-Frame-Options` | Hạn chế trang bị nhúng trong frame | `DENY` hoặc `SAMEORIGIN`; dùng CSP `frame-ancestors` cho policy linh hoạt hơn |
| `Referrer-Policy` | Kiểm soát thông tin referrer được gửi sang đích khác | `strict-origin-when-cross-origin` là lựa chọn phổ biến; dữ liệu nhạy cảm trong URL vẫn cần loại bỏ |
| `Permissions-Policy` | Giới hạn quyền sử dụng tính năng trình duyệt | Chỉ cho phép camera, microphone, geolocation và các tính năng cần thiết |
| `Cross-Origin-Opener-Policy` | Tách browsing context khỏi cửa sổ nguồn khác | `same-origin` có thể tăng cô lập nhưng ảnh hưởng tích hợp cửa sổ và đăng nhập |
| `Cross-Origin-Resource-Policy` | Hạn chế nguồn khác tải tài nguyên của ứng dụng | Chọn `same-origin`, `same-site` hoặc `cross-origin` theo nhu cầu chia sẻ |
| `Cross-Origin-Embedder-Policy` | Kiểm soát việc nhúng tài nguyên cross-origin | `require-corp` hoặc chế độ phù hợp có thể cần điều chỉnh tài nguyên bên thứ ba |
| `Cache-Control` | Hạn chế lưu cache cho response nhạy cảm | Dùng `no-store` cho nội dung cần bảo vệ; cân nhắc hiệu năng và luồng cache |

Không phải mọi header đều phù hợp với mọi endpoint. API JSON có thể cần cache policy và MIME chính xác nhưng không cần toàn bộ policy script của trang HTML. Các header cross-origin cần được chọn theo cách ứng dụng dùng popup, iframe, worker, media và tài nguyên bên thứ ba.

## 3. Content Security Policy

CSP là một trong những header quan trọng nhất để giảm nguy cơ thực thi script hoặc tải tài nguyên từ nguồn ngoài dự kiến. Policy thường dùng các directive:

- `default-src`: nguồn mặc định khi directive cụ thể không được khai báo.
- `script-src`: nguồn script, nonce hoặc hash được phép.
- `style-src`: nguồn stylesheet và style inline.
- `img-src`, `font-src`, `media-src`: nguồn ảnh, font và media.
- `connect-src`: đích cho fetch, XHR, WebSocket và kết nối tương tự.
- `frame-src`: nguồn frame mà trang có thể nhúng.
- `frame-ancestors`: nguồn được phép nhúng trang hiện tại.
- `object-src`: kiểm soát plugin object; thường đặt `none` nếu không cần.
- `base-uri`: giới hạn URL base của tài liệu.
- `form-action`: giới hạn đích gửi form.
- `upgrade-insecure-requests`: yêu cầu trình duyệt nâng URL HTTP lên HTTPS trong ngữ cảnh phù hợp.

Ví dụ policy khởi đầu để thảo luận và điều chỉnh:

```http
Content-Security-Policy: default-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'; form-action 'self'; script-src 'self' 'nonce-{per-response-value}'; upgrade-insecure-requests
```

Đây là mẫu minh họa, không phải cấu hình có thể dùng nguyên trạng cho mọi site. Thay nonce bằng giá trị ngẫu nhiên đủ mạnh, sinh riêng cho từng response và gắn đúng vào script được phép. Không dùng một nonce cố định hoặc tái sử dụng giữa người dùng. Nếu ứng dụng dùng script inline, ưu tiên nonce hoặc hash thay vì thêm `'unsafe-inline'`. Tránh `'unsafe-eval'` trừ khi có nhu cầu đã được đánh giá và kế hoạch loại bỏ.

Trước khi bật enforcement, triển khai `Content-Security-Policy-Report-Only` để quan sát vi phạm. Thu thập report có kiểm soát, phân loại nguồn hợp lệ và không hợp lệ, sửa tài nguyên hoặc policy, sau đó chuyển sang enforcement. Endpoint nhận report cần giới hạn lưu lượng và tránh lưu thông tin nhạy cảm trong URL hoặc payload báo cáo.

## 4. HSTS và cấu hình HTTPS

HSTS giúp trình duyệt đã nhận policy tự động dùng HTTPS trong thời gian `max-age`. Chỉ gửi HSTS qua kết nối HTTPS hợp lệ. Nếu thêm `includeSubDomains`, mọi subdomain trong phạm vi đều phải hỗ trợ HTTPS; một subdomain cũ chỉ có HTTP có thể bị người dùng không truy cập được. `preload` là cam kết vận hành rộng hơn và cần rà soát điều kiện, khả năng duy trì HTTPS cùng quy trình gỡ khỏi danh sách preload trước khi sử dụng.

Ví dụ:

```http
Strict-Transport-Security: max-age=31536000
```

Chọn thời hạn theo mức sẵn sàng của hạ tầng. Có thể tăng dần `max-age` trong giai đoạn rollout. Kiểm tra redirect HTTP sang HTTPS, certificate, subdomain, endpoint callback và dịch vụ bên thứ ba trước khi bật policy dài hạn.

## 5. Chống framing và MIME sniffing

`X-Frame-Options` và CSP `frame-ancestors` giúp hạn chế clickjacking bằng cách kiểm soát site nào được nhúng trang. Nếu ứng dụng cần được nhúng trong portal hoặc đối tác, chỉ định chính xác nguồn tin cậy trong `frame-ancestors` và kiểm tra mọi luồng. `X-Frame-Options` vẫn hữu ích cho khả năng tương thích trình duyệt cũ, nhưng không hỗ trợ danh sách origin linh hoạt như CSP.

Ví dụ:

```http
X-Frame-Options: DENY
X-Content-Type-Options: nosniff
```

Chọn `DENY` khi trang không được nhúng ở bất kỳ đâu; `SAMEORIGIN` khi cần nhúng cùng origin. `nosniff` yêu cầu server gửi MIME type chính xác, đặc biệt với JavaScript và stylesheet. Kiểm tra trang download và upload để tránh trình duyệt diễn giải nội dung do người dùng cung cấp theo ngữ cảnh thực thi.

## 6. Referrer, Permissions và cross-origin isolation

`Referrer-Policy` giúp giảm thông tin URL được gửi trong header Referer khi điều hướng hoặc tải tài nguyên. Policy `strict-origin-when-cross-origin` thường chỉ gửi origin khi đi cross-origin và giữ URL đầy đủ hơn trong cùng origin qua HTTPS. Tuy vậy, không đặt token hoặc dữ liệu nhạy cảm trong query string vì referrer policy không thay thế thiết kế URL an toàn.

`Permissions-Policy` giới hạn tính năng trình duyệt mà trang có thể sử dụng. Ví dụ, ứng dụng không cần camera hoặc microphone có thể tắt các tính năng đó; nếu cần geolocation, chỉ cấp cho origin phù hợp. Cú pháp và khả năng hỗ trợ cần được kiểm tra trên các trình duyệt mục tiêu.

Các header `Cross-Origin-Opener-Policy`, `Cross-Origin-Resource-Policy` và `Cross-Origin-Embedder-Policy` hỗ trợ cô lập ngữ cảnh và tài nguyên cross-origin. Chúng có thể ảnh hưởng popup đăng nhập, thanh toán, iframe, CDN, font, worker và tài nguyên bên thứ ba. Chỉ bật chế độ nghiêm ngặt sau khi kiểm kê phụ thuộc và kiểm thử các luồng cần chia sẻ.

## 7. Triển khai header đúng vị trí

Header có thể được thêm ở ứng dụng, reverse proxy, load balancer, CDN hoặc API gateway. Chọn một nơi quản lý chính cho mỗi header để tránh response có nhiều giá trị xung đột. Nếu nhiều lớp cùng ghi header, xác định thứ tự ghi đè và kiểm tra kết quả cuối cùng ở client.

Kiểm tra các loại response:

- Trang HTML thành công và trang xác thực.
- Response redirect, lỗi 4xx/5xx và trang bảo trì.
- API JSON và endpoint tải tệp.
- Trang do CDN hoặc reverse proxy tạo.
- Subdomain, host alias và môi trường staging/production.
- Response từ ứng dụng nhúng hoặc đường dẫn legacy.

Không chỉ kiểm tra cấu hình source. Một middleware có thể thêm header cho response thành công nhưng bỏ qua exception; CDN có thể ghi đè policy; hoặc cache có thể phục vụ response cũ. Xác minh từ bên ngoài qua HTTPS và từ các vùng mạng phù hợp.

## 8. Kế hoạch rollout và kiểm thử

Thực hiện theo các bước:

1. Lập inventory domain, subdomain, ứng dụng, endpoint và nguồn tài nguyên bên ngoài.
2. Thu thập response header hiện tại cho trang thành công, redirect, lỗi và API.
3. Chọn policy theo loại ứng dụng và yêu cầu nghiệp vụ.
4. Triển khai CSP ở chế độ Report-Only và phân tích vi phạm.
5. Bổ sung hoặc sửa nonce, hash, allowlist và tài nguyên cần thiết.
6. Bật enforcement theo nhóm ứng dụng hoặc môi trường.
7. Kiểm tra HTTPS, framing, MIME, referrer, permissions và cross-origin flow.
8. Xác minh response ở CDN, gateway, app, error page và subdomain.
9. Theo dõi lỗi trình duyệt, báo cáo CSP và phản hồi người dùng sau rollout.

Ma trận kiểm thử gợi ý:

| Mã | Kiểm tra | Kết quả mong đợi |
|---|---|---|
| H01 | Truy cập site qua HTTP | Chuyển sang HTTPS theo chính sách |
| H02 | Đọc response HTTPS | HSTS có giá trị và phạm vi đúng |
| H03 | Trang không được phép nhúng | Trình duyệt chặn framing theo policy |
| H04 | Trang cần nhúng trong portal được duyệt | Chỉ origin được phép có thể nhúng |
| H05 | Tài nguyên có MIME sai | `nosniff` được áp dụng và server trả MIME chính xác |
| H06 | Script không có nonce/hash hợp lệ | CSP chặn theo policy enforcement |
| H07 | Script hợp lệ có nonce đúng response | Được thực thi; nonce không tái sử dụng |
| H08 | Điều hướng cross-origin | Referrer không tiết lộ path/query nhạy cảm |
| H09 | Trang yêu cầu camera/microphone | Chỉ tính năng và origin được phép hoạt động |
| H10 | Trang lỗi hoặc redirect | Header bắt buộc vẫn hiện diện |
| H11 | Tài nguyên CDN/font/worker | Cross-origin policy không làm hỏng luồng được phê duyệt |
| H12 | Response chứa dữ liệu nhạy cảm | Cache-Control phù hợp, không lưu ngoài dự kiến |

Kiểm tra header bằng công cụ HTTP client, trình duyệt và kiểm thử tự động. Ví dụ đọc header của một endpoint được phép:

```bash
curl -sS -D - -o /dev/null https://app.example.test/
```

Đọc toàn bộ response chain khi có redirect và kiểm tra cả trang lỗi. Không kết luận từ một endpoint duy nhất.

## 9. Ví dụ: triển khai CSP cho portal

Một portal dùng script từ origin chính, một CDN đã được phê duyệt và một dịch vụ thanh toán trong iframe. Ban đầu, nhóm bật CSP Report-Only và phát hiện nhiều script inline, font từ CDN và kết nối WebSocket không được liệt kê. Nhóm xác minh từng nguồn với owner, thay script inline bằng nonce theo response, giới hạn `connect-src`, và khai báo chính xác origin thanh toán trong `frame-src` cùng `frame-ancestors` theo luồng thực tế.

Sau khi report giảm về các vi phạm đã hiểu, nhóm bật enforcement ở staging, kiểm thử đăng nhập, thanh toán, upload, preview và hỗ trợ. Tiếp đó triển khai canary production, theo dõi lỗi CSP và rollback nếu chức năng quan trọng bị chặn. Policy được lưu trong cấu hình có review và được kiểm tra lại khi thêm CDN hoặc tích hợp mới.

## 10. Những lỗi thường gặp

- **Dùng CSP quá rộng:** `*` hoặc `'unsafe-inline'` làm giảm giá trị bảo vệ. Dùng nguồn cụ thể, nonce/hash và Report-Only trước enforcement.
- **Nonce cố định:** cho phép tái sử dụng giá trị giữa response. Sinh nonce mới cho mỗi response và gắn đúng script.
- **Bật HSTS cho subdomain chưa sẵn sàng:** có thể làm dịch vụ không truy cập được. Kiểm kê HTTPS trước `includeSubDomains` hoặc preload.
- **Chỉ đặt header ở trang chính:** bỏ sót error page, redirect, API hoặc CDN response. Kiểm tra nhiều loại response.
- **Header trùng hoặc xung đột:** trình duyệt có thể xử lý policy ngoài dự kiến. Quản lý một nguồn cấu hình chính và xác minh response cuối.
- **Coi CORS là security header thay thế authorization:** CORS kiểm soát việc trình duyệt cho phép JavaScript đọc response; server vẫn phải xác thực và phân quyền mọi request.
- **Bật COEP/COOP mà không kiểm tra tích hợp:** có thể phá popup, iframe hoặc tài nguyên bên thứ ba. Kiểm thử luồng cross-origin trước rollout.
- **Tin rằng header thay thế bảo mật server:** header không sửa lỗi phân quyền, injection hoặc kiểm soát dữ liệu. Duy trì kiểm soát phía server.
- **Giữ header lỗi thời:** `X-XSS-Protection` không còn là biện pháp hiện đại đáng tin cậy; ưu tiên CSP và sửa lỗi đầu vào/đầu ra.

## 11. Checklist security headers

- [ ] Lập danh sách domain, subdomain, ứng dụng và response type.
- [ ] Bảo đảm HTTPS và kiểm tra certificate trước khi bật HSTS dài hạn.
- [ ] Chọn CSP theo tài nguyên thực tế; dùng nonce/hash và Report-Only để rollout.
- [ ] Đặt `X-Content-Type-Options: nosniff` và MIME type chính xác.
- [ ] Chọn `frame-ancestors` và X-Frame-Options theo nhu cầu nhúng.
- [ ] Chọn Referrer-Policy và Permissions-Policy phù hợp chức năng.
- [ ] Đánh giá COOP, CORP và COEP với popup, iframe, CDN và worker.
- [ ] Đặt Cache-Control phù hợp cho response chứa dữ liệu nhạy cảm.
- [ ] Kiểm tra header ở trang thành công, lỗi, redirect, API và CDN.
- [ ] Phát hiện header trùng, thiếu hoặc bị ghi đè giữa các lớp.
- [ ] Kiểm thử chức năng, theo dõi CSP report và ghi nhận owner/policy version.
- [ ] Rà soát lại khi thêm domain, script, CDN hoặc tích hợp mới.

## Kết luận

Security headers tạo lớp hardening hữu ích khi policy được chọn theo cách ứng dụng hoạt động và được áp dụng nhất quán trên response thực tế. Ưu tiên CSP có kiểm soát, HSTS sau khi xác minh HTTPS, chống framing và MIME sniffing, cùng policy referrer, permissions và cross-origin phù hợp. Kiểm thử qua từng lớp triển khai, theo dõi lỗi sau rollout và cập nhật policy khi kiến trúc thay đổi để duy trì hiệu quả bảo vệ.
