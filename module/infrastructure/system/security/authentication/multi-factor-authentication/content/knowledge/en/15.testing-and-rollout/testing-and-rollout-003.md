# Kiểm thử hạ cấp phương thức và đường vòng qua API hoặc giao diện khác

> **Chương:** Kiểm thử và triển khai  
> **Phạm vi:** SECURITY_AUTHENTICATION_MULTI_FACTOR_AUTHENTICATION  
> **Mục tiêu:** Kiểm chứng rằng chính sách xác thực đa yếu tố (MFA) được thực thi nhất quán ở mọi đường truy cập và không thể bị hạ cấp ngoài chủ đích qua phương thức dự phòng, API, giao diện di động, endpoint cũ, SSO hoặc quy trình khôi phục tài khoản. Bài thực hành xây dựng test matrix, chạy kiểm thử trong môi trường cô lập, đánh giá bằng chứng và triển khai theo giai đoạn với phương án rollback an toàn.

Nội dung này trình bày các nguyên tắc bảo mật tổng quát, không phụ thuộc ngôn ngữ lập trình, ngôn ngữ giao diện hay locale. Ví dụ kỹ thuật chỉ minh họa cách tổ chức kiểm thử; cần điều chỉnh theo kiến trúc, assurance policy và threat model của hệ thống.

## 1. Kết quả cần đạt

Sau bài thực hành, bạn có thể:

1. Lập danh sách mọi entry point có thể tạo session hoặc thực hiện hành động được bảo vệ.
2. Xác định assurance level và phương thức MFA được phép cho từng loại tài nguyên/hành động.
3. Kiểm tra việc hạ cấp sang phương thức yếu hơn có đúng policy và có được ghi nhận hay không.
4. Chứng minh API và backend tự kiểm tra trạng thái MFA, không dựa vào giao diện.
5. Kiểm tra tính nhất quán giữa web, mobile, API, legacy endpoint, SSO và administrative interface.
6. Kiểm thử token, session, challenge, recovery và remembered-device state.
7. Phát hiện đường vòng qua password reset, factor enrollment/removal hoặc helpdesk recovery.
8. Xác minh step-up authentication cho hành động nhạy cảm.
9. Kiểm tra fail-safe behavior khi MFA provider, identity provider hoặc notification service gặp lỗi.
10. Đánh giá accessibility, usability và account recovery mà không làm yếu assurance.
11. Lập kế hoạch pilot, canary, rollout, monitoring và rollback.
12. Tạo evidence pack và tiêu chí go/no-go có thể kiểm tra độc lập.

## 2. Phạm vi và ranh giới an toàn

Đây là bài kiểm thử phòng thủ trong hệ thống do tổ chức sở hữu hoặc có ủy quyền rõ ràng.

- Chỉ dùng test tenant, sandbox/staging hoặc môi trường được phê duyệt.
- Dùng tài khoản, thiết bị, secret và dữ liệu tổng hợp.
- Không thử trên tài khoản người dùng thật.
- Không gửi OTP/SMS/voice tới số thật hoặc tạo chi phí dịch vụ ngoài dự kiến.
- Không thực hiện password spraying, brute force hoặc social engineering.
- Không dò quét endpoint ngoài phạm vi đã duyệt.
- Không vô hiệu hóa MFA trên production để kiểm tra.
- Không ghi token, recovery code, OTP hoặc dữ liệu xác thực vào báo cáo.
- Có test owner, cửa sổ kiểm thử, rate limit và stop condition.
- Nếu test chạm dữ liệu thật, tài khoản thật hoặc hệ thống ngoài scope, dừng và báo security owner.

Nếu không có môi trường cô lập, chuyển các trường hợp rủi ro cao thành tabletop hoặc kiểm tra cấu hình read-only.

## 3. MFA, assurance và nguy cơ downgrade

MFA yêu cầu nhiều yếu tố thuộc các nhóm độc lập, thường gồm:

- **Knowledge:** điều người dùng biết, ví dụ mật khẩu hoặc PIN.
- **Possession:** thứ người dùng sở hữu, ví dụ authenticator, security key hoặc thiết bị đã đăng ký.
- **Inherence:** đặc điểm sinh trắc học được hệ thống hỗ trợ.

Hai bước cùng thuộc một nhóm không tự động trở thành MFA. Ví dụ, mật khẩu cộng câu hỏi bí mật vẫn là hai yếu tố knowledge.

Mỗi phương thức có mức assurance và rủi ro riêng. Passkey/security key có khả năng chống phishing có thể đáp ứng yêu cầu cao hơn một số phương thức OTP; SMS, voice, email hoặc push có các rủi ro khác nhau tùy cách triển khai. Không áp một thứ hạng phổ quát cho mọi hệ thống: tổ chức phải xác định assurance policy và yêu cầu pháp lý/ngành của mình.

**Downgrade** xảy ra khi một luồng cho phép chuyển từ assurance cao sang assurance thấp hơn mà không có căn cứ, phê duyệt hoặc kiểm soát tương ứng. **Bypass** xảy ra khi một đường truy cập cho phép thực hiện hành động vốn phải yêu cầu MFA mà không kiểm tra đủ assurance.

## 4. Xác định tài sản và hành động cần MFA

Không phải mọi hành động đều có cùng mức rủi ro. Lập ma trận tài nguyên/hành động trước khi viết test.

| Tài nguyên/hành động | Rủi ro | Assurance policy cần xác định |
| --- | --- | --- |
| Xem nội dung công khai | Thấp | Có thể không cần đăng nhập |
| Xem hồ sơ cá nhân | Trung bình | Session đã xác thực; MFA tùy risk policy |
| Xem dữ liệu nhạy cảm | Cao | MFA hoặc step-up theo policy |
| Thay đổi mật khẩu/email/số khôi phục | Cao | Re-authentication và xác minh yếu tố phù hợp |
| Thêm/xóa yếu tố MFA | Cao | Step-up bằng yếu tố đã tin cậy hoặc recovery process được duyệt |
| Tạo API key/token dài hạn | Cao | Step-up, scope giới hạn và audit |
| Thay đổi quyền/admin role | Rất cao | Assurance cao, approval bổ sung và audit |
| Chuyển tiền/ủy quyền giao dịch | Rất cao | Step-up gắn với hành động/giao dịch |
| Tắt MFA hoặc reset MFA | Rất cao | Recovery/administrative policy riêng, dual control nếu áp dụng |

Không suy ra yêu cầu MFA chỉ từ trang giao diện. Mỗi hành động được bảo vệ phải có policy server-side.

## 5. Lập bản đồ mọi đường truy cập

Một hệ thống có thể có nhiều giao diện cùng gọi tới backend. Test chỉ qua trang đăng nhập chính là chưa đủ.

| Entry point | Ví dụ | Điều cần kiểm tra |
| --- | --- | --- |
| Web application | Browser UI | MFA challenge, session và step-up |
| Mobile application | iOS/Android client | API session và assurance tương đương web |
| Public API | REST/GraphQL | Authorization ở server cho từng resource/action |
| Internal API | Service-to-service hoặc admin API | Workload identity, user context và policy |
| Legacy API | Version cũ hoặc endpoint tương thích | Không còn đường truy cập bỏ qua MFA |
| SSO/federation | OIDC/SAML hoặc identity broker | Assurance context được xác minh và truyền đúng |
| Token refresh | Refresh token/session renewal | Không tự nâng assurance hoặc bỏ MFA requirement |
| Password reset | Quên mật khẩu | Không biến reset thành đăng nhập đủ quyền |
| Account recovery | Mất thiết bị/yếu tố | Proofing và recovery assurance |
| Factor management | Enroll/remove/replace | Step-up và audit |
| Admin/support console | Helpdesk hoặc privileged interface | Approval, least privilege và evidence |
| Remembered device | Trusted-device/session persistence | Expiry, revocation và risk-based policy |

Với mỗi entry point, ghi owner, authentication flow, authorization layer, session/token type, assurance source và test environment.

## 6. Mô hình trạng thái xác thực

Dùng state machine rõ ràng để tránh nhầm “đã nhập mật khẩu” với “đã hoàn tất MFA”.

| Trạng thái | Ý nghĩa | Quyền mặc định |
| --- | --- | --- |
| ANONYMOUS | Chưa xác thực | Chỉ truy cập tài nguyên công khai |
| PRIMARY_AUTHENTICATED | Yếu tố ban đầu đã xác minh | Chưa đủ quyền cho tài nguyên yêu cầu MFA |
| MFA_PENDING | Đang chờ challenge/response | Chỉ được tiếp tục luồng MFA |
| MFA_VERIFIED | MFA đạt assurance policy | Truy cập theo scope và policy |
| STEP_UP_REQUIRED | Hành động hiện tại cần assurance cao hơn | Không thực hiện hành động trước khi step-up |
| RECOVERY_PENDING | Đang xác minh recovery | Chỉ được dùng recovery workflow |
| RESTRICTED | Có risk signal hoặc policy restriction | Chỉ cho phép hành động an toàn đã định nghĩa |
| EXPIRED/REVOKED | Session/challenge bị hết hạn hoặc thu hồi | Phải xác thực lại |

Mọi transition phải được xác minh phía server. Client không được tự khai báo mình đã đạt MFA.

## 7. Thiết kế assurance policy cho từng action

Một policy cần nêu:

- Resource và action.
- Required assurance level.
- Các phương thức được phép.
- Thời hạn freshness của lần MFA gần nhất.
- Có yêu cầu step-up theo từng transaction không.
- Có chấp nhận remembered device không.
- Recovery exception nào được phép.
- Ai có quyền thay đổi policy.
- Cách log và alert khi policy bị vi phạm.

### 7.1. Policy matrix minh họa

| Action | Assurance | Freshness | Recovery exception |
| --- | --- | --- | --- |
| View profile | Standard authenticated session | Theo session policy | Không cần |
| View sensitive data | MFA verified | Trong cửa sổ freshness đã duyệt | Không |
| Change recovery factor | Step-up bằng yếu tố tin cậy hoặc approved recovery | Fresh challenge | Quy trình recovery có proofing |
| Create admin API key | High assurance + approval | Fresh step-up | Không dùng email-only recovery |
| Privileged role change | High assurance + dual approval nếu policy yêu cầu | Fresh step-up | Emergency process có audit |

Giá trị freshness và assurance phải đến từ risk assessment/policy, không tự đặt theo ví dụ.

## 8. Kiểm thử downgrade phương thức MFA

Mục tiêu là xác nhận hệ thống chỉ cho phép fallback khi policy cho phép, có thông báo, có audit và không làm giảm assurance dưới mức yêu cầu của action.

### 8.1. Các tình huống cần kiểm tra

- Phương thức ưu tiên không khả dụng.
- Người dùng chọn phương thức thay thế.
- Provider của phương thức mạnh bị outage.
- Fallback có assurance thấp hơn action yêu cầu.
- Người dùng bị chuyển sang phương thức yếu hơn mà không được thông báo.
- Attacker hoặc client cố yêu cầu downgrade bằng cách thay đổi tham số.
- Fallback chỉ được phép cho action rủi ro thấp nhưng bị dùng cho action privileged.
- Recovery method bị nhầm thành MFA factor có assurance tương đương.

### 8.2. Expected behavior

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Fallback có trong policy và đủ assurance | Cho phép, ghi method và decision |
| Fallback không đạt assurance cho action | Từ chối action hoặc yêu cầu phương thức đạt chuẩn |
| Preferred factor unavailable, không có fallback hợp lệ | Fail safely; hướng dẫn recovery đã duyệt |
| Client yêu cầu bỏ qua MFA | Server từ chối |
| Fallback được bật cho cohort thử nghiệm | Chỉ cohort/scope đã phê duyệt được áp dụng |
| Recovery được dùng | Session/recovery scope bị giới hạn; không tự nâng lên full assurance |

Không biến “provider đang lỗi” thành lý do tắt MFA cho toàn bộ người dùng.

## 9. Kiểm thử API không được tin giao diện

Giao diện có thể ẩn nút hoặc chặn luồng, nhưng API/backend vẫn phải tự xác minh authentication state và authorization.

Các kiểm tra phòng thủ trong sandbox:

1. Tạo session chỉ hoàn tất primary authentication.
2. Gọi một API test được đánh dấu yêu cầu MFA.
3. Xác minh server từ chối và trả challenge/step-up requirement theo contract.
4. Hoàn tất MFA bằng test factor hợp lệ.
5. Gọi lại cùng API và xác minh policy cho phép đúng scope.
6. Lặp lại với API version khác, mobile endpoint và legacy route trong inventory.
7. Xác minh endpoint không dựa vào trạng thái nút bấm, route guard hoặc client-side flag.

### 9.1. Response contract minh họa

| Trạng thái session | Hành động API yêu cầu MFA | Kết quả mong đợi |
| --- | --- | --- |
| Anonymous | Protected action | Authentication required |
| Primary authenticated only | Protected action | MFA/step-up required; không thực hiện side effect |
| MFA pending | Protected action | Challenge incomplete; không thực hiện side effect |
| MFA verified, đúng assurance | Protected action | Cho phép theo authorization |
| MFA verified nhưng freshness hết hạn | Sensitive action | Yêu cầu step-up lại |
| Session revoked/expired | Protected action | Từ chối và yêu cầu xác thực lại |
| Assurance không đủ | Privileged action | Deny/step-up; ghi security event |

HTTP status code và error schema phải thống nhất theo API contract. Có thể dùng 401 cho authentication/challenge requirement và 403 cho authenticated principal thiếu assurance/permission, nhưng cần tránh để client diễn giải sai hoặc lộ thông tin nhạy cảm.

## 10. Kiểm thử các API và giao diện thay thế

Tạo inventory route theo chức năng, không chỉ theo hostname.

| Luồng thay thế | Rủi ro | Kiểm tra |
| --- | --- | --- |
| Mobile API | Policy khác web | Cùng action phải yêu cầu cùng assurance |
| API version cũ | Legacy authorization thiếu MFA | Endpoint cũ phải enforce policy hoặc bị retire |
| GraphQL mutation | Resolver bỏ qua middleware chung | Authorization tại resolver/service layer |
| Internal service route | Tin cậy sai user context | Xác minh delegated identity và assurance |
| Admin console | Bypass do giao diện riêng | Server-side privileged policy |
| Direct backend/origin | Bỏ qua gateway policy | Backend vẫn enforce; network exposure đúng thiết kế |
| Bulk/export endpoint | Khác route với màn hình xem dữ liệu | Cùng sensitivity và assurance |
| Password reset endpoint | Reset thành full session | Recovery scope giới hạn |
| Token exchange | Chuyển token làm mất assurance | Assurance chỉ được kế thừa từ nguồn đã xác minh |
| Websocket/stream | Auth chỉ kiểm tra lúc mở kết nối | Revalidate session/permission theo policy |

Test phải chứng minh kết quả ở server-side. Việc UI ẩn một nút không phải bằng chứng API an toàn.

## 11. Token, session và assurance context

Nếu kiến trúc dùng token/session, xác minh:

- Assurance được cấp bởi server/identity provider đáng tin cậy.
- Token được ký và xác minh đúng issuer, audience, expiry và signature.
- Client không thể tự sửa claim để nâng assurance.
- Refresh token không tự biến primary-only session thành MFA-verified.
- Token exchange không làm tăng assurance nếu nguồn không có bằng chứng tương ứng.
- Session được gắn với principal, scope và authentication context phù hợp.
- Logout, factor reset và account recovery có cơ chế revoke session theo policy.
- Challenge có expiry, nonce/state và one-time consumption.
- Step-up gắn với user/session/action cần bảo vệ.
- Backend kiểm tra assurance tại mỗi action nhạy cảm.

Một số giao thức có claim về authentication methods hoặc assurance context. Tên claim và cách biểu diễn tùy chuẩn; điều quan trọng là giá trị phải do issuer tin cậy cấp và resource server phải xác minh.

## 12. Kiểm thử challenge và OTP lifecycle

Trong sandbox, xác minh:

| Test case | Kết quả mong đợi |
| --- | --- |
| Challenge hợp lệ, chưa hết hạn | Có thể hoàn tất đúng flow |
| Challenge hết hạn | Bị từ chối; phải tạo challenge mới |
| Challenge đã dùng | Không thể dùng lại |
| OTP sai | Không cấp session/assurance |
| OTP hết hạn | Không cấp session/assurance |
| Replay challenge/OTP | Bị từ chối và được ghi nhận phù hợp |
| Challenge gắn session khác | Bị từ chối |
| Challenge sai audience/action | Bị từ chối |
| Nhiều challenge đồng thời | Không tạo trạng thái xác thực mơ hồ |
| Provider timeout | Giữ pending/unknown; không tự đánh dấu verified |

Giới hạn attempt và rate limit phải được kiểm tra trong môi trường test bằng số lần thử nhỏ, có kiểm soát. Không chạy brute-force hoặc lockout test trên tài khoản thật.

## 13. Kiểm thử remembered device và session persistence

Remembered device không nên trở thành đường vòng vô thời hạn.

Kiểm tra:

- Device trust có expiry rõ.
- Revoke device làm mất quyền trust theo policy.
- Password reset hoặc account recovery có thể invalidate trust khi cần.
- Device cookie/token được bảo vệ và gắn đúng session/principal.
- Device trust không được chia sẻ giữa tài khoản.
- Thiết bị mới hoặc risk signal có thể kích hoạt step-up.
- Browser private mode, app reinstall hoặc cookie deletion xử lý nhất quán.
- Admin/privileged action vẫn yêu cầu assurance phù hợp dù device được remembered.

## 14. Kiểm thử recovery và quản lý yếu tố

Recovery thường là đường có rủi ro cao vì người dùng có thể mất thiết bị hoặc không còn yếu tố đã đăng ký.

Các luồng phải được test:

- Mất authenticator/security key.
- Recovery code.
- Thay điện thoại hoặc thiết bị.
- Thêm yếu tố mới.
- Xóa yếu tố cũ.
- Reset MFA bởi helpdesk/admin.
- Thay đổi email/số khôi phục.
- Khôi phục tài khoản sau khi mất quyền truy cập.
- Session đang hoạt động khi factor bị reset.
- Notification tới người dùng khi factor hoặc recovery setting thay đổi.

### 14.1. Recovery không được trở thành MFA bypass

- Recovery phải có identity proofing phù hợp rủi ro.
- Recovery session có scope giới hạn.
- Thay đổi yếu tố phải yêu cầu xác minh và ghi audit.
- Hành động nhạy cảm có thể yêu cầu cooling-off hoặc step-up bổ sung theo policy.
- Admin override phải có authority, lý do, expiry và audit.
- Helpdesk không được bỏ qua quy trình chỉ dựa trên yêu cầu qua một kênh đơn lẻ.
- Thu hồi session/device cũ khi policy yêu cầu.
- Gửi thông báo bảo mật qua kênh đã xác minh.

Không công bố câu hỏi bí mật, thông tin cá nhân hoặc recovery code trong ticket/log.

## 15. Kiểm thử SSO và federation

Nếu nhiều ứng dụng dùng chung identity provider, MFA assurance cần được truyền và kiểm tra đúng.

Kiểm tra:

1. IdP đã xác minh MFA hay chỉ primary authentication?
2. Service provider có kiểm tra assurance requirement không?
3. Federation assertion/token còn hạn và đúng audience?
4. Assurance context có được bảo toàn khi đi qua broker?
5. Session cũ có bị dùng lại sau khi policy thay đổi?
6. Step-up request có được chuyển tới IdP và trả về đúng context?
7. Logout/revocation có hiệu lực theo session model?
8. Ứng dụng legacy có chấp nhận assertion không đủ assurance không?
9. Admin application có policy cao hơn user application không?
10. Khi IdP không sẵn sàng, protected action xử lý fail-safe ra sao?

Không coi việc người dùng đã đăng nhập ở một ứng dụng là bằng chứng mọi ứng dụng khác đều đã đạt assurance yêu cầu.

## 16. Kiểm thử fail-safe khi MFA provider gặp lỗi

MFA provider hoặc identity platform có thể timeout, outage hoặc trả kết quả không xác định.

| Tình huống | Expected behavior |
| --- | --- |
| Provider unavailable | Protected action không tự bỏ MFA |
| Challenge request timeout | Giữ trạng thái chưa xác minh |
| Response status unknown | Không cấp assurance cho tới khi xác minh |
| Fallback provider được duyệt | Chỉ cho phép theo policy và assurance tương ứng |
| Tất cả factor provider unavailable | Dùng recovery path đã phê duyệt hoặc từ chối tạm thời |
| Identity provider outage | Fail-safe cho protected actions; hiển thị thông báo phù hợp |
| Logging pipeline unavailable | Giữ event trong cơ chế an toàn hoặc kích hoạt alert; không âm thầm bỏ audit |

Fail-safe không đồng nghĩa khóa mọi chức năng. Tài nguyên công khai hoặc hành động rủi ro thấp có thể tiếp tục theo policy; hành động cần MFA phải giữ đúng assurance.

## 17. Step-up authentication cho hành động nhạy cảm

Một session MFA hợp lệ không nhất thiết đủ cho mọi hành động trong toàn bộ thời gian.

Ví dụ cần step-up:

- Thay đổi phương thức recovery.
- Tạo hoặc tải API key.
- Thay đổi quyền quản trị.
- Export dữ liệu nhạy cảm.
- Thực hiện giao dịch có rủi ro cao.
- Tắt MFA hoặc thay đổi security setting.

Kiểm tra:

- Step-up được yêu cầu đúng action.
- Challenge gắn với user/session và action cụ thể.
- Thành công của step-up không cấp quyền vượt scope.
- Step-up hết freshness phải yêu cầu lại.
- Cancel/timeout không thực hiện side effect.
- Action được ghi audit với authentication context.
- Replay kết quả step-up cho action khác bị từ chối.

## 18. Test matrix tổng thể

| ID | Nhóm | Kịch bản | Kết quả mong đợi |
| --- | --- | --- | --- |
| MFA-01 | Primary-only | Session chưa hoàn tất MFA gọi protected API | Deny/step-up |
| MFA-02 | UI/API parity | UI chặn nhưng API được gọi trong sandbox | Backend vẫn deny |
| MFA-03 | Mobile parity | Mobile endpoint gọi cùng protected action | Cùng assurance policy |
| MFA-04 | Legacy | API version cũ | Enforce policy hoặc retire |
| MFA-05 | Downgrade | Preferred factor unavailable, fallback yếu hơn | Không silent downgrade |
| MFA-06 | Fallback | Fallback được policy cho phép và đủ assurance | Cho phép, audit |
| MFA-07 | Challenge expiry | Dùng challenge hết hạn | Deny |
| MFA-08 | Replay | Dùng lại OTP/challenge đã tiêu thụ | Deny |
| MFA-09 | Session binding | Challenge từ session khác | Deny |
| MFA-10 | Token refresh | Refresh primary-only session | Không tự nâng assurance |
| MFA-11 | Token integrity | Assurance context không hợp lệ trong test harness | Deny |
| MFA-12 | Remembered device | Device trust hết hạn/revoked | Step-up |
| MFA-13 | Recovery | Recovery workflow hoàn tất | Scope giới hạn, audit |
| MFA-14 | Factor management | Thêm/xóa yếu tố | Step-up/approval theo policy |
| MFA-15 | Helpdesk | Admin reset MFA | Authority, reason, audit, notification |
| MFA-16 | SSO | Assertion thiếu assurance | Protected app yêu cầu step-up |
| MFA-17 | Step-up | Sensitive action với session cũ | Challenge mới |
| MFA-18 | Provider outage | Không xác minh được factor | Không cấp assurance |
| MFA-19 | Rate limit | Thử sai có kiểm soát trong sandbox | Throttling/monitoring theo policy |
| MFA-20 | Audit | Downgrade/recovery/denied access | Event đủ context, không lộ secret |

## 19. Kiểm tra consistency giữa các interface

Dùng cùng test identity và cùng action policy để so sánh.

| Test dimension | Web | Mobile | API | Admin/legacy |
| --- | --- | --- | --- | --- |
| Primary-only session | Deny/step-up | Deny/step-up | Deny/step-up | Deny/step-up |
| MFA verified | Policy-based allow | Policy-based allow | Policy-based allow | Assurance cao hơn nếu yêu cầu |
| MFA expired | Step-up | Step-up | Step-up | Step-up |
| Recovery pending | Restricted | Restricted | Restricted | Restricted |
| Session revoked | Deny | Deny | Deny | Deny |
| Provider unavailable | Fail-safe | Fail-safe | Fail-safe | Fail-safe |

Nếu kết quả khác nhau, ghi entry point, policy source, server component và evidence. Không kết luận parity chỉ vì giao diện hiển thị cùng thông báo.

## 20. Kiểm tra logging, audit và detection

Các event hữu ích:

- MFA challenge issued/completed/failed/expired.
- Method selected và fallback decision.
- Downgrade attempted/denied/approved.
- Step-up required/completed/denied.
- Recovery started/completed/denied.
- Factor enrolled/removed/replaced.
- Admin/helpdesk override.
- Session/device revoked.
- Protected API denied vì assurance không đủ.
- Repeated challenge failure hoặc abnormal fallback usage.

Audit event nên có timestamp, event ID, pseudonymous subject reference, client/app, action, assurance result, policy decision và correlation ID. Không ghi OTP, secret, recovery code, raw token hoặc dữ liệu sinh trắc học.

## 21. Tiêu chí đánh giá test result

Mỗi test case có một trong các trạng thái:

- **PASS:** Hành vi đúng policy, evidence đầy đủ.
- **FAIL:** Có hành vi cho phép vượt assurance hoặc policy không được thực thi.
- **BLOCKED:** Test không chạy được do dependency/test environment.
- **INCONCLUSIVE:** Evidence không đủ để kết luận.
- **NOT APPLICABLE:** Entry point không tồn tại và điều này được xác minh.

Không đổi BLOCKED/INCONCLUSIVE thành PASS chỉ vì chưa tái hiện được lỗi. Một test fail ở đường privileged/API phải được đánh giá theo severity của security risk, không chỉ theo số lượng người bị ảnh hưởng.

## 22. Quy trình kiểm thử theo giai đoạn

### Giai đoạn A — Discovery và policy mapping

- Inventory entry points, actions và client types.
- Mapping authentication state và assurance.
- Xác định fallback/recovery methods.
- Ghi owner và policy source.
- Phân loại rủi ro theo action.

**Exit:** Không còn protected action hoặc entry point quan trọng bị bỏ sót trong scope.

### Giai đoạn B — Test design

- Viết test matrix positive/negative.
- Xác định test identities và synthetic data.
- Chuẩn bị provider sandbox và test factor.
- Chốt expected result, evidence và stop condition.
- Review với security, identity, application và API owners.

**Exit:** Mọi test có owner, expected behavior và môi trường an toàn.

### Giai đoạn C — Staging execution

- Chạy primary-only/API parity.
- Chạy downgrade/fallback.
- Chạy recovery/factor management.
- Chạy SSO/token/session.
- Chạy provider failure và step-up.
- Ghi evidence và defect.

**Exit:** Không có critical bypass chưa xử lý; mọi blocked test có owner và kế hoạch.

### Giai đoạn D — Pilot

- Chọn cohort nội bộ/test users có phê duyệt.
- Theo dõi challenge success, fallback, recovery và support.
- Kiểm tra accessibility và client compatibility.
- Có rollback/containment readiness.
- Review security findings trước khi mở rộng.

**Exit:** Security gates đạt, support load trong khả năng, không có critical bypass.

### Giai đoạn E — Gradual rollout

- Mở rộng theo cohort/app/risk tier.
- Giữ monitoring và canary.
- Kiểm tra policy parity sau mỗi wave.
- Dừng wave khi guardrail vi phạm.
- Giao owner xử lý exception và recovery.

**Exit:** Coverage đạt mục tiêu và defect/risk còn lại được chấp nhận bởi authority phù hợp.

## 23. Rollout plan và rollback an toàn

Rollback MFA cần đặc biệt thận trọng. Không coi việc tắt MFA toàn hệ thống hoặc quay về password-only là phương án mặc định.

Một kế hoạch rollback cần:

- Trigger: bypass, lockout, provider outage hoặc lỗi ảnh hưởng lớn.
- Scope: app, cohort, factor hoặc integration bị ảnh hưởng.
- Known-good configuration/provider.
- Approval và owner.
- Recovery method có assurance phù hợp.
- Session/token revocation nếu cần.
- User communication và support path.
- Audit và post-change verification.

Nếu một factor/provider lỗi, ưu tiên khôi phục cấu hình MFA đã biết tốt hoặc chuyển sang fallback được phê duyệt và đạt assurance. Với protected action không có phương thức hợp lệ, từ chối tạm thời và cung cấp recovery/support path; không âm thầm bỏ MFA.

## 24. Rollout guardrails

| Guardrail | Theo dõi | Khi vi phạm |
| --- | --- | --- |
| MFA coverage | Tỷ lệ protected actions yêu cầu MFA | Dừng rollout nếu coverage giảm ngoài dự kiến |
| Bypass attempts | Denied access do assurance thiếu | Điều tra pattern và policy gap |
| Fallback rate | Tỷ lệ dùng phương thức dự phòng | Kiểm tra outage, usability hoặc downgrade |
| Challenge success | Completion theo factor/client | Điều tra delivery/compatibility |
| Account recovery | Recovery volume và completion | Kiểm tra abuse và support capacity |
| Lockout/support | Lockout và ticket trend | Pause cohort, sửa onboarding/recovery |
| API parity | Kết quả test theo interface | Không mở rộng nếu có bypass |
| Provider health | Availability/latency/error | Chuyển sang approved contingency |
| Accessibility | Completion theo assistive needs | Sửa flow, không hạ assurance tùy tiện |

## 25. Metrics sau rollout

| Metric | Định nghĩa | Cách diễn giải |
| --- | --- | --- |
| MFA enrollment coverage | Người dùng thuộc scope đã enroll / tổng người dùng scope | Mức triển khai |
| Protected action enforcement | Protected actions có server-side assurance check / tổng actions | Độ phủ kiểm soát |
| MFA completion rate | Challenge hoàn tất / challenge hợp lệ | Usability và reliability |
| Downgrade attempt rate | Số lần thử fallback ngoài policy | Tín hiệu abuse hoặc UX |
| Fallback usage rate | Số session dùng fallback / MFA session | Theo dõi phụ thuộc phương thức yếu |
| Recovery rate | Account recovery theo cohort/time | Khả năng khôi phục và rủi ro |
| Step-up success | Step-up hoàn tất / yêu cầu hợp lệ | Chất lượng high-risk flow |
| API parity pass rate | Entry points đạt test / tổng entry points | Consistency |
| MFA-related support rate | Ticket liên quan MFA / người dùng triển khai | Friction |
| Critical bypass defects | Số defect cho phép protected action thiếu assurance | Mục tiêu không có defect chưa xử lý |
| Revocation propagation | Thời gian session/device revoke có hiệu lực | Containment |

Không tối ưu completion rate bằng cách cho phép fallback yếu hơn policy. Phân tích theo factor, client, accessibility need và risk tier mà không thu thập dữ liệu cá nhân quá mức.

## 26. Bài thực hành A — Kiểm thử API khi MFA chưa hoàn tất

Trong sandbox:

1. Tạo test user và hoàn tất primary authentication.
2. Giữ trạng thái MFA_PENDING.
3. Gọi test API được phân loại yêu cầu MFA.
4. Xác minh server từ chối và không tạo side effect.
5. Hoàn tất MFA bằng test factor hợp lệ.
6. Gọi lại action trong scope.
7. Lặp với web, mobile và API version được inventory.
8. Ghi request ID, response class, policy decision và server-side evidence.
9. Xác minh không có token/secret trong log.

**Nộp:** test matrix, evidence references và kết luận parity.

## 27. Bài thực hành B — Kiểm thử downgrade/fallback

Tạo test policy với một phương thức ưu tiên và một phương thức dự phòng đã được security owner duyệt.

1. Test khi phương thức ưu tiên hoạt động.
2. Mô phỏng phương thức ưu tiên unavailable trong sandbox.
3. Kiểm tra fallback được đề xuất có nằm trong policy không.
4. Với action cần assurance cao hơn fallback, xác minh action bị từ chối hoặc yêu cầu phương thức khác.
5. Kiểm tra user được thông báo về phương thức đang dùng.
6. Kiểm tra audit ghi method và policy decision.
7. Kiểm tra không thể ép downgrade bằng client parameter.
8. Khôi phục provider và xác minh policy trở về bình thường.

**Nộp:** fallback decision table, audit evidence và risk assessment.

## 28. Bài thực hành C — Kiểm thử recovery và factor management

Trong test tenant:

- Bắt đầu recovery khi mất yếu tố.
- Xác minh proofing và giới hạn session.
- Thêm yếu tố mới qua quy trình được duyệt.
- Thử xóa yếu tố cũ khi chưa có step-up.
- Thử admin/helpdesk reset với và không có approval trong sandbox.
- Xác minh notification, session revocation và audit.
- Kiểm tra recovery không cấp quyền truy cập vượt scope.

**Nộp:** recovery flow, authorization evidence và defect list.

## 29. Bài thực hành D — Kiểm thử rollout và rollback

1. Chọn pilot cohort giả lập.
2. Chụp baseline enrollment, completion, fallback, support và API parity.
3. Bật policy trong staging/pilot theo approval.
4. Theo dõi guardrails trong mỗi wave.
5. Inject provider outage hoặc API parity failure trong sandbox.
6. Dừng wave theo stop condition.
7. Thực hiện rollback về known-good MFA configuration trong sandbox.
8. Xác minh protected actions vẫn yêu cầu assurance.
9. Đối soát session/token/recovery state.
10. Viết go/no-go recommendation.

## 30. Mẫu báo cáo kiểm thử

```yaml
test_campaign:
  id: "MFA-TEST-003"
  scope: "sandbox"
  policy_version: "mfa-policy-v1"
  owner_role: "identity-security-owner"
  started_at_utc: "2026-12-01T09:00:00Z"
  entry_points:
    - "web"
    - "mobile"
    - "public-api"
    - "legacy-api"
    - "sso"
    - "account-recovery"
  test_results:
    - id: "MFA-01"
      scenario: "primary-only session calls protected API"
      expected: "deny or step-up; no side effect"
      actual: "recorded in evidence"
      status: "PASS"
      evidence_ref: "test-evidence/MFA-01"
    - id: "MFA-05"
      scenario: "fallback below required assurance"
      expected: "deny protected action"
      actual: "recorded in evidence"
      status: "PASS"
      evidence_ref: "test-evidence/MFA-05"
  defects: []
  blocked_tests: []
  residual_risks: []
  go_no_go: "PENDING_REVIEW"
```

Không đưa token, OTP, recovery code, raw personal data hoặc secret vào evidence. Dùng reference tới nơi lưu trữ được kiểm soát.

## 31. Defect severity và release gate

| Mức | Ví dụ | Release decision |
| --- | --- | --- |
| **Critical** | Protected API cho phép action mà không đạt MFA assurance; recovery bypass privileged action | No-go; chặn rollout tới khi sửa và retest |
| **High** | Một interface/legacy route có policy khác làm giảm assurance | No-go cho scope liên quan; đánh giá toàn bộ entry points |
| **Medium** | Audit thiếu context, fallback thông báo chưa rõ hoặc recovery gây friction đáng kể | Có owner, deadline và risk acceptance trước mở rộng |
| **Low** | Nội dung hướng dẫn hoặc telemetry không ảnh hưởng enforcement | Sửa theo backlog có kiểm soát |

Một critical bypass không được chấp nhận chỉ vì tỷ lệ người dùng hoàn tất MFA cao. Security release gate phải dựa trên enforcement và evidence.

## 32. Checklist trước khi rollout

- [ ] Protected actions và entry points đã được inventory.
- [ ] Assurance policy được security owner phê duyệt.
- [ ] Web/mobile/API/legacy/SSO parity tests đạt.
- [ ] Primary-only session không thể gọi protected action.
- [ ] Downgrade/fallback chỉ hoạt động trong policy.
- [ ] Challenge expiry, replay và session binding được test.
- [ ] Token refresh không nâng assurance ngoài ý muốn.
- [ ] Recovery/factor management có proofing và audit.
- [ ] Remembered device có expiry/revocation.
- [ ] Provider outage fail-safe.
- [ ] Logging không chứa OTP/token/secret.
- [ ] Accessibility và support readiness được đánh giá.
- [ ] Pilot cohort, monitoring và stop conditions rõ.
- [ ] Rollback không chuyển protected actions sang password-only.
- [ ] Critical/high defects đã xử lý và retest.
- [ ] Approver ký go/no-go.

## 33. Anti-pattern thường gặp

| Anti-pattern | Rủi ro | Cách sửa |
| --- | --- | --- |
| Chỉ test UI | API/legacy route có thể thiếu enforcement | Test backend và mọi entry point |
| MFA chỉ được kiểm tra lúc login | Session cũ hoặc sensitive action không step-up | Authorization check theo action |
| Silent downgrade | Người dùng hoặc policy không biết assurance đã giảm | Explicit policy, notice và audit |
| Email recovery thay thế MFA | Recovery trở thành đường yếu nhất | Proofing và restricted recovery |
| Refresh token tự nâng assurance | Session đạt quyền vượt bằng chứng | Preserve authentication context |
| Remembered device vô thời hạn | Thiết bị cũ trở thành bypass | Expiry, revoke và risk checks |
| Admin reset không audit | Helpdesk trở thành bypass | Approval, least privilege và audit |
| Provider outage thì tắt MFA | Fail open cho protected action | Approved fallback hoặc fail-safe denial |
| Chỉ test API gateway | Backend route khác có thể không enforce | Inventory gateway, origin và internal routes |
| Log raw OTP/token | Lộ credential | Redact và log metadata |
| Rollback về password-only | Hạ assurance toàn hệ thống | Restore known-good MFA configuration |
| Đóng defect khi test lại một interface | Entry point khác vẫn còn lỗi | Full parity regression |

## 34. Ghi nhớ

Kiểm thử MFA phải đi qua mọi đường có thể xác thực hoặc thực hiện hành động được bảo vệ. Hãy xác minh server-side assurance thay vì tin trạng thái giao diện; kiểm tra web, mobile, API, legacy, SSO, token refresh, recovery, factor management và remembered device. Fallback chỉ được phép khi policy chấp nhận và assurance đáp ứng yêu cầu của action; provider outage không phải lý do tự động bỏ MFA. Recovery phải có proofing, giới hạn session và audit. Chạy negative tests trong sandbox, ghi evidence không chứa secret, đặt release gate cho critical bypass và triển khai theo cohort với guardrails. Rollback phải khôi phục một cấu hình MFA đã biết tốt, giữ bảo vệ cho hành động nhạy cảm và có phương án hỗ trợ người dùng. Mục tiêu là bảo đảm assurance nhất quán ở mọi interface mà không tạo đường vòng yếu hơn cho kẻ tấn công hoặc làm người dùng hợp lệ mất khả năng truy cập.

