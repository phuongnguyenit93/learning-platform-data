# Ngăn cấu hình cục bộ và giá trị thử nghiệm đi vào môi trường sản xuất

Trong quá trình phát triển, ứng dụng thường cần các giá trị thuận tiện cho lập trình viên: endpoint `localhost`, database chạy trên máy cá nhân, tài khoản thử nghiệm, mock payment gateway, debug mode hoặc feature flag đang bật để kiểm tra một chức năng. Những giá trị này giúp vòng lặp phát triển nhanh hơn, nhưng có thể gây lỗi nghiêm trọng nếu vô tình được đóng vào artifact hoặc sử dụng trong production.

Rủi ro không chỉ là ứng dụng kết nối nhầm tới một máy chủ. Cấu hình thử nghiệm có thể làm mất dữ liệu, bỏ qua xác thực, gửi thông báo giả, dùng khóa ký không hợp lệ, làm lộ dữ liệu mẫu hoặc khiến hệ thống báo thành công trong khi nghiệp vụ thật chưa được thực hiện. Vì vậy, cần thiết kế quy trình để cấu hình cục bộ và giá trị thử nghiệm được nhận diện, kiểm soát và chặn trước khi phát hành.

Mục tiêu là để mỗi môi trường nhận đúng cấu hình đã được phê duyệt, trong khi artifact được build và kiểm thử có thể được promote nhất quán. Production phải khởi động với các dependency, endpoint, quyền và chế độ vận hành rõ ràng; nếu thiếu một giá trị bắt buộc hoặc phát hiện cấu hình không an toàn, pipeline hay ứng dụng cần từ chối tiếp tục.

## 1. Nhận diện cấu hình cục bộ và giá trị thử nghiệm

Cấu hình cục bộ (local configuration) thường chỉ phục vụ máy phát triển hoặc môi trường cá nhân. Giá trị thử nghiệm (test value) được dùng để kiểm tra logic, tích hợp hoặc hành vi lỗi mà không tác động tới hệ thống thật.

Một số ví dụ thường gặp:

| Nhóm | Ví dụ | Vì sao không phù hợp với production? |
|---|---|---|
| Endpoint cục bộ | `http://localhost:8080`, `127.0.0.1`, hostname `host.docker.internal` | Có thể trỏ về chính container/host production hoặc không phân giải được |
| Database thử nghiệm | `jdbc:postgresql://localhost/testdb`, database `demo` | Dữ liệu không phải dữ liệu production; có thể làm ứng dụng khởi động sai hoặc ghi nhầm dữ liệu |
| Tài khoản mẫu | `admin/admin`, `test-user`, mật khẩu mặc định | Dễ đoán, có quyền không phù hợp hoặc không được quản lý vòng đời |
| Dịch vụ giả lập | Mock payment, fake SMTP, stub identity provider | Request có thể không đi qua quy trình nghiệp vụ và kiểm soát thật |
| Chế độ debug | `DEBUG=true`, stack trace chi tiết, verbose SQL | Có thể lộ thông tin nội bộ, dữ liệu hoặc cấu trúc hệ thống |
| Khóa thử nghiệm | Test API key, certificate tự ký, signing key dùng chung | Không được bên tích hợp production tin cậy hoặc có thể bị lạm dụng |
| Feature flag | Bật thử nghiệm cho mọi người dùng, bỏ qua kiểm tra | Có thể mở chức năng chưa sẵn sàng hoặc làm thay đổi hành vi ngoài dự kiến |
| Dữ liệu mẫu | Seed data, fixture, file giả | Có thể ghi đè, trộn lẫn hoặc làm sai lệch dữ liệu thật |

Không phải mọi giá trị có chữ `test` đều nguy hiểm, và không phải mọi giá trị production đều có tên dễ nhận biết. Việc kiểm soát cần dựa vào loại giá trị, nguồn cấp, đích kết nối, quyền và chính sách môi trường. Ví dụ, một hostname nội bộ không có chữ `prod` vẫn có thể là endpoint production; ngược lại, một service tên `test-runner` có thể là thành phần hợp lệ trong pipeline.

## 2. Tách cấu hình theo môi trường bằng nguồn cấp rõ ràng

Ứng dụng có thể dùng nhiều nguồn cấu hình: giá trị mặc định trong code, file cấu hình, biến môi trường, tham số command line hoặc config service. Cần quy định nguồn nào được phép cấp giá trị cho từng môi trường và nguồn nào có độ ưu tiên cao hơn.

Một cách tổ chức phổ biến là:

- Cấu hình mặc định trong code chỉ chứa giá trị an toàn, không nhạy cảm và phù hợp cho nhiều môi trường.
- File local như `.env.local` hoặc `application-local.yml` chỉ được nạp khi chạy chế độ local.
- File cấu hình kiểm thử như `application-test.yml` chỉ được nạp trong test runner hoặc môi trường test được cô lập.
- Cấu hình staging và production được cấp từ pipeline, nền tảng triển khai hoặc config service có quyền truy cập được kiểm soát.
- Secret được lấy từ secret manager hoặc workload identity, không lấy từ file local được commit.

Ví dụ cấu trúc file:

```text
config/
  application-default.yml
  application-local.example.yml
  application-test.yml
  application-staging.yml
  application-production.yml
```

`application-local.example.yml` có thể được commit để mô tả tên biến và cấu trúc cần thiết, nhưng file chứa giá trị cá nhân như password hoặc token thật nên nằm trong `.gitignore`. File example cần dùng placeholder rõ ràng, chẳng hạn `CHANGE_ME`, và không được tự động nạp trong production.

Việc phân tách theo tên file chỉ hữu ích khi cơ chế chọn profile được kiểm soát. Nếu production có thể bật profile `local` bằng một biến môi trường hoặc tham số không được kiểm tra, file local vẫn có thể bị nạp. Do đó, phải xác thực profile được phép ngay tại pipeline và khi ứng dụng khởi động.

## 3. Profile và chế độ chạy phải được chọn một cách tường minh

Profile (hoặc environment mode) quyết định nhóm cấu hình mà ứng dụng sẽ nạp. Ví dụ, Spring có thể dùng `spring.profiles.active`, còn ứng dụng khác có thể dùng `APP_ENV` hoặc `NODE_ENV`. Tên và cách chọn profile tùy framework, nhưng nguyên tắc chung là phải có một giá trị xác định, được cấp từ môi trường triển khai.

Ví dụ:

```bash
# Local development
APP_ENV=local
PAYMENT_MODE=stub
DATABASE_HOST=127.0.0.1

# Production workload
APP_ENV=production
PAYMENT_MODE=live
DATABASE_HOST=db.production.internal
```

Đoạn minh họa cho thấy chế độ local và production có endpoint và tích hợp khác nhau. Trong production, `APP_ENV` cần được nền tảng cấp rõ ràng; không nên dựa vào việc biến này tình cờ không tồn tại rồi để ứng dụng tự chọn `local` làm mặc định.

Các quy tắc nên áp dụng:

1. Production phải có profile được chỉ định tường minh.
2. Chỉ chấp nhận tập profile hợp lệ; từ chối các profile dành cho local, test hoặc demo khi chạy production.
3. Không cho profile thử nghiệm ghi đè cấu hình production qua thứ tự nạp file ngoài dự kiến.
4. Ghi nhận tên profile và config revision trong log khởi động, nhưng không ghi giá trị secret.
5. Kiểm thử đường khởi động production để chắc chắn profile đúng được chọn.

Nếu ứng dụng hỗ trợ nhiều profile kết hợp, cần xác định rõ tổ hợp nào được phép. Một profile `production,debug` có thể vô tình bật endpoint chẩn đoán hoặc ghi log nhạy cảm; nếu không có trường hợp sử dụng đã phê duyệt, nên từ chối tổ hợp đó.

## 4. Không đóng giá trị local hoặc test vào artifact

Artifact cần được tạo từ đầu vào build có thể kiểm soát. Các file `.env`, file cấu hình cá nhân, database dump, fixture, mock server binary hoặc credential thử nghiệm không nên bị đóng gói vào container image hay package phát hành trừ khi có lý do được phê duyệt và nội dung đã được làm sạch.

Với Docker, cần dùng `.dockerignore` để loại trừ file không cần thiết khỏi build context:

```dockerignore
.env
.env.*
!.env.example
application-local.yml
application-test.yml
*.pem
*.key
test-data/
fixtures/
```

Đây là ví dụ cần điều chỉnh theo repository. Nếu một file cấu hình không bí mật nhưng thật sự cần trong image, hãy đưa vào bằng một bước build rõ ràng và kiểm tra nội dung cuối cùng. `.dockerignore` giúp ngăn file đi vào build context, nhưng không thay thế secret scanning hoặc kiểm tra image sau khi build.

Không truyền secret qua Docker build argument hoặc ghi secret trong Dockerfile. Build argument có thể xuất hiện trong metadata hoặc lịch sử build tùy cách dùng; secret cần được cung cấp qua cơ chế build secret khi thật sự cần ở giai đoạn build, hoặc tốt hơn là chỉ inject khi chạy nếu ứng dụng không cần secret trong quá trình build.

Với frontend, mọi biến được nhúng vào JavaScript bundle có thể được người dùng tải xuống và đọc. Không đặt API secret, private key, mật khẩu hoặc token có quyền cao vào biến build-time của frontend. Nếu trình duyệt cần gọi backend, hãy dùng endpoint công khai phù hợp và để backend giữ credential nhạy cảm.

## 5. Kiểm tra cấu hình production theo hướng fail-closed

Fail-closed nghĩa là hệ thống từ chối khởi động hoặc từ chối phát hành khi không thể xác minh điều kiện an toàn. Điều này đặc biệt quan trọng với endpoint, profile, credential và chế độ tích hợp.

Một bước kiểm tra production có thể xác minh:

- `APP_ENV` đúng là `production`.
- Không bật profile `local`, `test`, `demo` hoặc debug ngoài chính sách.
- Database host, API endpoint và domain nằm trong danh sách cho phép của môi trường.
- Payment, email, identity và storage dùng provider/endpoint production được phê duyệt.
- Credential tham chiếu đúng secret store và có quyền tối thiểu.
- Không dùng password mặc định, test token, certificate tự ký hoặc signing key đã biết là dùng cho test.
- Debug endpoint, mock server và test fixture không được kích hoạt.
- Các biến bắt buộc có mặt, đúng kiểu dữ liệu và không còn placeholder như `CHANGE_ME`.

Ví dụ pseudocode kiểm tra:

```text
if APP_ENV != "production":
    rejectStartup("production profile required")

if profile contains any of ["local", "test", "demo"]:
    rejectStartup("non-production profile is forbidden")

if PAYMENT_MODE != "live":
    rejectStartup("payment provider must be live")

if DATABASE_HOST not in approvedProductionHosts:
    rejectStartup("database endpoint is not approved")

if anyRequiredValueIsPlaceholder():
    rejectStartup("required configuration is incomplete")
```

Danh sách host và provider hợp lệ nên được quản lý theo môi trường, không hard-code tùy tiện vào nhiều nơi. Với hệ thống có nhiều vùng hoặc tài khoản cloud, danh sách cần phân biệt đúng môi trường và tài khoản được phép.

Fail-closed cần đi cùng thông báo có ích. Log nên cho biết tên trường và lý do không hợp lệ, nhưng không in giá trị secret. Nếu thiếu credential, có thể ghi `DATABASE_PASSWORD: missing` thay vì in nội dung nhận được.

## 6. Phân biệt mock, stub, sandbox và hệ thống thật

Các hệ thống giả lập là công cụ kiểm thử hữu ích nếu ranh giới sử dụng được kiểm soát.

- **Mock:** mô phỏng một dependency và có thể xác minh cách ứng dụng tương tác với nó.
- **Stub:** trả về phản hồi đã định trước cho một lời gọi hoặc kịch bản cụ thể.
- **Fake implementation:** một triển khai đơn giản thay thế hệ thống thật, ví dụ fake repository lưu dữ liệu trong bộ nhớ.
- **Sandbox:** môi trường do nhà cung cấp cung cấp để thử tích hợp với hành vi gần giống production nhưng dùng dữ liệu và credential thử nghiệm.
- **Production provider:** hệ thống thật xử lý giao dịch, gửi thông báo hoặc truy cập dữ liệu thực.

Không nên chỉ dựa vào tên biến `PAYMENT_MODE` để bảo đảm không gọi nhầm provider. Cần kiểm tra đồng thời endpoint, credential, account/project ID và chính sách network. Ví dụ, token sandbox được dùng với URL production có thể bị từ chối; ngược lại, live token được cấu hình vào môi trường test có thể tạo giao dịch thật ngoài ý muốn.

Với các tích hợp có tác động bên ngoài như thanh toán, SMS, email hoặc tạo tài khoản, nên có một cổng kiểm soát rõ trước khi cho phép gửi request thật. Test tự động cần dùng fake/sandbox credential có giới hạn, còn production workload chỉ nhận credential live qua secret manager. Nếu nền tảng hỗ trợ network egress policy, có thể giới hạn đích kết nối theo nhu cầu của workload.

## 7. Kiểm soát ở pipeline CI/CD trước khi phát hành

Việc ngăn cấu hình sai nên diễn ra ở nhiều lớp. Kiểm tra khi commit giúp phát hiện sớm; kiểm tra khi build xác nhận artifact không chứa file hoặc secret ngoài dự kiến; kiểm tra trước deploy xác nhận cấu hình môi trường đúng; kiểm tra lúc khởi động là lớp bảo vệ cuối cùng.

Một pipeline có thể tổ chức các cổng kiểm tra như sau:

1. **Source checks:** quét secret, kiểm tra file `.env` cá nhân, file cấu hình local và fixture có bị thêm nhầm vào danh sách đóng gói hay không.
2. **Build checks:** build artifact một lần, lưu digest, quét nội dung package/image và kiểm tra metadata.
3. **Test checks:** chạy unit/integration test với mock hoặc sandbox; xác minh test credential chỉ được cấp cho job test.
4. **Artifact promotion:** promote đúng artifact đã test; không build lại với giá trị production để tạo một binary/image khác.
5. **Production config validation:** xác minh profile, endpoint allowlist, secret reference, feature flag và giá trị bắt buộc.
6. **Deployment admission:** chặn manifest hoặc release request nếu bật debug, mock provider, local profile hoặc dùng image không được phê duyệt.
7. **Runtime verification:** kiểm tra config revision, provider mode, health check và tín hiệu nghiệp vụ sau khi instance mới khởi động.

Ví dụ quy tắc kiểm tra đơn giản cho pipeline:

```text
assert APP_ENV == "production"
assert PAYMENT_MODE == "live"
assert DATABASE_HOST in PRODUCTION_DATABASE_ALLOWLIST
assert noValueMatchesPlaceholderPattern(config)
assert noLocalOrTestProfileEnabled(config)
assert artifactDigest == testedArtifactDigest
assert secretReferencesUseProductionScope(config)
```

Các assertion là điều kiện minh họa. Trong pipeline thật, nên triển khai bằng schema validation, policy-as-code hoặc script kiểm tra có kiểm thử. Kết quả cần chỉ rõ rule nào thất bại và release bị chặn ở bước nào.

## 8. Feature flag và debug controls trong production

Feature flag cho phép bật/tắt chức năng mà không cần tạo artifact mới. Điều này hữu ích khi rollout dần hoặc tắt nhanh một tính năng gây lỗi, nhưng flag thử nghiệm cần được quản lý như cấu hình production có chủ sở hữu và phạm vi áp dụng rõ.

Một số nguyên tắc:

- Đặt trạng thái mặc định an toàn cho production; không tự bật flag thử nghiệm chỉ vì thiếu giá trị.
- Giới hạn người dùng, tenant hoặc tỷ lệ traffic được phép nhận tính năng.
- Ghi nhận ai thay đổi flag, lý do, thời gian và phạm vi tác động.
- Xác định ngày hết hạn hoặc điều kiện dọn flag tạm thời.
- Không dùng feature flag làm cơ chế bảo mật thay cho authorization ở backend.
- Kiểm soát debug endpoint và diagnostic mode riêng; không để một flag tiện lợi mở quyền truy cập quản trị.

Ví dụ, `FEATURE_NEW_CHECKOUT` có thể được bật cho một nhóm nội bộ ở staging. Khi triển khai production, flag phải mặc định tắt và chỉ được bật theo rollout plan đã duyệt. Nếu flag thay đổi hành vi xử lý dữ liệu hoặc hợp đồng API, cần kiểm thử cả trạng thái bật và tắt.

## 9. Phát hiện cấu hình sai sau khi triển khai

Ngay cả khi pipeline đã kiểm tra, cấu hình có thể bị thay đổi thủ công hoặc bị một hệ thống khác ghi đè. Vì vậy, runtime cần cung cấp đủ thông tin để phát hiện cấu hình sai mà không làm lộ dữ liệu nhạy cảm.

Các biện pháp hữu ích:

- Ghi `environment`, `config revision`, artifact digest và provider mode vào log khởi động.
- Xuất metric cho trạng thái cấu hình hợp lệ, thời điểm load config và số lần reload thất bại.
- Cảnh báo khi workload production báo profile local/test, debug mode hoặc provider sandbox.
- So sánh cấu hình thực tế với revision được phê duyệt; chỉ báo trạng thái và tên trường, không xuất secret.
- Theo dõi kết nối đến dependency để phát hiện ứng dụng đang gọi sai endpoint hoặc account.
- Gắn deployment ID vào log, trace và audit để xác định thay đổi nào đưa cấu hình sai vào môi trường.

Nếu phát hiện production đang dùng cấu hình thử nghiệm, cần đánh giá tác động trước khi thay đổi nóng. Ví dụ, chuyển payment provider từ sandbox sang live có thể yêu cầu credential, account, callback URL và kiểm tra đối soát cùng lúc. Chỉ sửa một biến đơn lẻ có thể khiến giao dịch bị lỗi hoặc tạo trạng thái không nhất quán. Nên áp dụng một config revision đầy đủ, kiểm tra trước và có kế hoạch khôi phục.

## 10. Ví dụ: ngăn mock payment và localhost vào production

Một ứng dụng thương mại điện tử có file cấu hình local:

```yaml
app:
  profile: local
database:
  url: jdbc:postgresql://localhost/commerce_dev
payment:
  mode: stub
  endpoint: http://localhost:9090/mock-payment
debug:
  enabled: true
```

File này giúp lập trình viên chạy ứng dụng và kiểm thử luồng đặt hàng trên máy cá nhân. Production cần cấu hình được cấp riêng:

```yaml
app:
  profile: production
database:
  url: jdbc:postgresql://db.production.internal/commerce
payment:
  mode: live
  endpoint: https://payments.example.com/api
debug:
  enabled: false
```

Credential database và payment không nằm trong các file trên. Workload nhận chúng từ secret manager bằng danh tính riêng. Pipeline xác minh profile là `production`, endpoint nằm trong allowlist, `payment.mode` là `live`, debug bị tắt, artifact digest khớp bản đã kiểm thử và secret reference thuộc production scope.

Sau khi triển khai, smoke test cần xác nhận API sẵn sàng và tích hợp có thể kết nối theo cơ chế kiểm tra an toàn. Không nên tạo giao dịch thật chỉ để chứng minh endpoint hoạt động; dùng health/status endpoint hoặc giao dịch kiểm thử được nhà cung cấp cho phép. Log khởi động chỉ ghi provider mode và config revision, không ghi token hay mật khẩu.

## 11. Những sai lầm thường gặp

- **Để `local` làm profile mặc định cho mọi môi trường:** production có thể khởi động với database hoặc provider sai khi thiếu biến môi trường.
- **Chỉ kiểm tra tên biến:** `PAYMENT_MODE=live` không đủ nếu endpoint hoặc credential vẫn là sandbox.
- **Cho rằng `.gitignore` bảo vệ mọi thứ:** file đã được commit trước đó vẫn có trong lịch sử Git; file cũng có thể lọt vào Docker build context hoặc artifact qua cách đóng gói khác.
- **Dùng mock trong production để tránh lỗi tích hợp:** ứng dụng có thể báo thành công giả và làm sai dữ liệu nghiệp vụ.
- **Đưa biến frontend bí mật vào bundle:** mọi giá trị gửi tới trình duyệt đều có thể bị người dùng xem.
- **Bật debug để điều tra rồi quên tắt:** debug có thể lộ dữ liệu hoặc mở endpoint không phù hợp.
- **Dùng test credential ở production hoặc live credential ở test:** cả hai đều có thể gây tác động ngoài dự kiến.
- **Chỉ kiểm tra ở CI:** cấu hình có thể drift sau deploy; runtime cần phát hiện profile và provider không đúng.
- **Cho phép thiếu giá trị rồi dùng default tiện lợi:** với endpoint và credential bắt buộc, thiếu cấu hình nên làm release hoặc startup thất bại rõ ràng.

Trước mỗi lần phát hành, hãy xác nhận profile production, endpoint và provider được phép, secret reference đúng scope, debug/mock bị vô hiệu hóa, artifact không chứa cấu hình cá nhân và digest khớp artifact đã kiểm thử. Sau phát hành, tiếp tục theo dõi config revision và trạng thái runtime. Các cổng kiểm tra này giúp giữ sự tiện lợi của môi trường phát triển mà không để giá trị thử nghiệm tác động tới dữ liệu và người dùng production.
