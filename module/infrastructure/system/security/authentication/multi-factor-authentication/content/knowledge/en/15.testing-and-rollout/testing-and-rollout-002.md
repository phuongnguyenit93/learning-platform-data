# Kiểm thử hết hạn, phát lại, tranh chấp và sử dụng thử thách sai phiên

## Mục tiêu học tập

Sau bài học, người học có thể:

- Mô tả vòng đời MFA challenge và các trạng thái hợp lệ trong quá trình xác thực.
- Phân biệt thời hạn của challenge, OTP, TOTP time step, pre-authentication session và phiên đã xác thực.
- Xác định chính xác thời điểm challenge hết hạn và kiểm thử các ranh giới trước, đúng tại và sau thời điểm đó.
- Phát hiện replay của OTP, TOTP, push approval, WebAuthn assertion và recovery code theo quy tắc riêng của từng loại.
- Xác minh một proof chỉ được tiêu thụ một lần dù request bị retry hoặc đến đồng thời.
- Thiết kế kiểm thử race condition giữa verify, resend, revoke, expire, logout và nhiều node xử lý.
- Kiểm tra challenge được ràng buộc với đúng user, authentication transaction, pre-auth session, purpose và context.
- Phát hiện việc dùng challenge của user khác, phiên khác, giao dịch khác hoặc luồng xác thực khác.
- Phân biệt cross-device flow hợp lệ có handoff được bảo vệ với việc tái sử dụng challenge không đúng phiên.
- Kiểm thử giới hạn số lần thử, resend, lockout, throttling và chống account enumeration.
- Đánh giá khác biệt giữa OTP qua SMS/email, TOTP, push approval, passkey/WebAuthn và recovery code.
- Sử dụng test clock, test fixture, concurrency barrier và dữ liệu tổng hợp để kiểm thử an toàn, có thể lặp lại.
- Thu thập evidence và telemetry mà không ghi OTP, seed, cookie, token hoặc dữ liệu xác thực nhạy cảm.
- Xác định điều kiện release, rollback và phản ứng khi phát hiện lỗi chấp nhận challenge hết hạn, replay hoặc sai phiên.

Bài thuộc chương **Kiểm thử và triển khai** của module **SECURITY_AUTHENTICATION_MULTI_FACTOR_AUTHENTICATION**. Module giúp hiểu bản chất xác thực đa yếu tố và các yếu tố liên quan. MFA là một chủ đề bảo mật tổng quát, áp dụng độc lập với ngôn ngữ lập trình, framework hay runtime cụ thể. Vì vậy, bài tập trung vào thuộc tính bảo mật, trạng thái giao thức, ranh giới tin cậy và hành vi quan sát được của hệ thống; ví dụ không phụ thuộc một ngôn ngữ lập trình.

> **Nguyên tắc:** Một challenge chỉ được chấp nhận khi còn hiệu lực, thuộc đúng danh tính và giao dịch xác thực, được tạo cho đúng mục đích, đáp ứng chính sách yếu tố và chưa từng được tiêu thụ. Hệ thống phải giữ các thuộc tính này ngay cả khi request bị retry, đến đồng thời, đi qua nhiều máy chủ hoặc được gửi lại từ một phiên khác.

## 1. Vì sao phải kiểm thử các ranh giới của MFA?

MFA bổ sung một yếu tố xác thực ngoài yếu tố ban đầu, thường là mật khẩu hoặc một yếu tố đã được xác minh. Nhưng hệ thống MFA vẫn có thể bị vượt qua nếu quản lý challenge sai.

Một challenge hợp lệ về mặt mật mã nhưng được chấp nhận sau khi hết hạn có thể cho phép dùng lại proof cũ. OTP đúng nhưng thuộc tài khoản khác không được phép xác thực user hiện tại. Push approval hợp lệ cho giao dịch A không được phép phê duyệt giao dịch B. WebAuthn assertion đã được chấp nhận không được tái sử dụng để mở một phiên mới. Challenge được phát hành cho pre-auth session A không được tự động dùng trong session B.

Các lỗi thường xuất hiện ở ranh giới:

- Thời điểm hết hạn và cách so sánh timestamp.
- Retry sau khi response bị mất.
- Hai request verify cùng tới một thời điểm.
- Resend tạo challenge mới nhưng challenge cũ vẫn còn hiệu lực ngoài dự kiến.
- Nhiều application node cập nhật trạng thái không đồng bộ.
- Challenge không gắn với đúng user hoặc authentication transaction.
- Session ID thay đổi nhưng challenge vẫn được chấp nhận theo session cũ.
- Push approval không gắn với hành động mà user nhìn thấy.
- TOTP cùng time step được chấp nhận nhiều lần.
- Recovery code được sử dụng đồng thời ở hai request.
- Logout hoặc revoke không vô hiệu hóa challenge đang chờ.

Kiểm thử phải chứng minh các invariant bảo mật được giữ trong tình huống bình thường, lỗi mạng, retry và concurrency.

## 2. Phạm vi tổng quát, không phụ thuộc ngôn ngữ lập trình

Các bài kiểm thử áp dụng cho mọi hệ thống có bước MFA challenge/response, bất kể hệ thống được triển khai bằng ngôn ngữ, framework, database hay nền tảng nào.

Điều cần kiểm tra là:

- Hệ thống phát hành challenge như thế nào.
- Challenge được liên kết với danh tính và phiên nào.
- Điều kiện nào khiến challenge hợp lệ.
- Hệ thống ghi nhận việc proof đã được sử dụng ra sao.
- Trạng thái được cập nhật nhất quán như thế nào.
- Quy tắc xử lý khi request đến đồng thời hoặc lặp lại.
- Những dữ liệu nào được ghi log và bảo vệ.
- Hành vi bên ngoài có đúng policy hay không.

Không cần kiểm tra cú pháp hoặc thư viện cụ thể để xác minh các thuộc tính này. Có thể dùng test harness, API client, test clock, browser automation, protocol test hoặc công cụ kiểm thử tương đương của tổ chức.

## 3. Các thuật ngữ cần thống nhất

| Thuật ngữ | Ý nghĩa trong bài |
| --- | --- |
| Factor | Yếu tố xác thực, ví dụ possession, knowledge hoặc inherence |
| Challenge | Thử thách do hệ thống phát hành để yêu cầu proof |
| Response/proof | Bằng chứng do authenticator hoặc user cung cấp |
| Challenge ID | Định danh challenge, không phải secret |
| Authentication transaction | Một lần đăng nhập/xác thực cụ thể |
| Pre-auth session | Phiên tạm sau bước đầu nhưng trước khi MFA hoàn tất |
| Authenticated session | Phiên có quyền sau khi hoàn tất các bước xác thực |
| Expiry | Thời điểm challenge không còn được chấp nhận |
| Replay | Tái sử dụng proof/challenge đã dùng hoặc không còn hợp lệ |
| Race condition | Nhiều thao tác đồng thời làm trạng thái cuối không đúng |
| Binding | Ràng buộc challenge với đúng user, phiên, giao dịch và mục đích |
| Consumption | Chuyển challenge/proof sang trạng thái đã sử dụng |
| Resend | Gửi lại hoặc phát hành challenge mới theo chính sách |
| Cross-device flow | Luồng xác thực có chủ đích bắt đầu trên thiết bị này và hoàn tất trên thiết bị khác |

Các hệ thống có thể dùng tên trạng thái hoặc đối tượng khác nhau. Cần ánh xạ thuật ngữ trong bài vào mô hình thực tế trước khi viết test.

## 4. Threat model cho expiry, replay, race và wrong-session

Bắt đầu bằng việc xác định tài sản cần bảo vệ:

- Tài khoản và danh tính người dùng.
- Pre-authentication transaction.
- MFA enrollment và authenticator binding.
- Challenge, nonce, OTP, recovery code và proof.
- Session identifier và token sau xác thực.
- Giao dịch nhạy cảm cần step-up authentication.
- Audit evidence và trạng thái lockout.

Các tình huống đe dọa cần xét:

1. Kẻ tấn công dùng lại proof đã được chấp nhận.
2. Proof cũ được gửi sau khi challenge hết hạn.
3. Hai request cùng tiêu thụ một challenge.
4. Challenge của một tài khoản được dùng cho tài khoản khác.
5. Challenge của phiên đăng nhập A được dùng trong phiên B.
6. Challenge của hành động A được dùng cho hành động B.
7. Resend hoặc logout không vô hiệu hóa challenge theo policy.
8. Đồng hồ hoặc dữ liệu trạng thái không đồng nhất giữa các node.
9. Request retry tạo thêm phiên đã xác thực.
10. Lỗi kiểm tra trạng thái khiến hệ thống fail-open.

Threat model cần ghi attacker capability, trust boundary, expected control và evidence. Không giả định mọi request trùng lặp đều là tấn công; mạng có thể retry hợp lệ, nhưng hệ thống vẫn phải bảo toàn single-use semantics.

## 5. Mô hình dữ liệu và binding của challenge

Một challenge thường cần được liên kết với tập ngữ cảnh đủ để hệ thống xác định proof đang trả lời câu hỏi nào.

Các thuộc tính có thể gồm:

- Challenge ID duy nhất.
- Subject/user reference.
- Authentication transaction ID.
- Pre-auth session reference hoặc binding token.
- Factor/authenticator reference.
- Purpose: login, step-up, enrollment, recovery hoặc transaction approval.
- Issued-at và expiry.
- Nonce hoặc challenge value.
- State và attempt count.
- Delivery/channel metadata.
- Device/browser context khi policy yêu cầu.
- Tenant/realm hoặc relying party context.
- Origin/audience/action context nếu giao thức cần.

Không phải mọi trường đều phải được lưu trong một record. Điều quan trọng là verifier có thể kiểm tra đúng binding và không nhận proof chỉ vì giá trị proof có vẻ đúng.

## 6. Vòng đời và trạng thái challenge

Một state model có thể gồm:

| Trạng thái | Ý nghĩa | Có thể verify? |
| --- | --- | --- |
| Created | Đã phát hành trong hệ thống | Chỉ khi mọi precondition đạt |
| Pending delivery | Đang chờ gửi tới authenticator | Theo policy; chưa suy ra user đã nhận |
| Active | Đang chờ proof và chưa hết hạn | Có |
| Consumed | Proof đã được chấp nhận và challenge đã dùng | Không |
| Expired | Đã qua expiry | Không |
| Superseded | Bị challenge mới thay thế theo policy | Không |
| Revoked | Bị vô hiệu hóa do logout, revoke hoặc security event | Không |
| Locked | Đạt giới hạn thử sai | Không cho tới khi policy cho phép |
| Failed | Kết thúc không thành công | Không |

State transition cần được xác định trước. Ví dụ chuyển Active sang Consumed phải là thao tác có tính nguyên tử. Không nên để hai request cùng đọc Active, cả hai đều verify thành công rồi mới ghi Consumed.

## 7. Các invariant bảo mật cần kiểm chứng

Một test plan tốt biến policy thành các mệnh đề có thể kiểm tra:

- Challenge hết hạn không bao giờ được chấp nhận.
- Challenge đã consumed không thể tạo một lần xác thực độc lập khác.
- Challenge bị revoke hoặc supersede không thể được dùng.
- Challenge chỉ hợp lệ với đúng subject và authentication transaction.
- Challenge chỉ hợp lệ cho đúng purpose và authenticator.
- Proof thành công không thể được chuyển sang session khác ngoài luồng cross-device được thiết kế.
- Một challenge không tạo ra nhiều authenticated session ngoài idempotency behavior đã định.
- Thao tác verify đồng thời không vượt qua single-use rule.
- Attempt count và rate limit không bị bypass bởi concurrency hoặc nhiều node.
- Khi trạng thái không thể xác minh, hệ thống không tự động chấp nhận.
- Không log hoặc hiển thị secret/proof trong response, telemetry hay error message.
- Mọi kết quả quan trọng có audit evidence mà không chứa dữ liệu xác thực thô.

## 8. Hết hạn là gì và được đo ở đâu?

Expiry là thời điểm challenge không còn được chấp nhận. Nó phải được kiểm tra ở phía server hoặc thành phần verifier có thẩm quyền, không dựa vào đồng hồ trên thiết bị người dùng.

Một policy có thể định nghĩa:

- issued_at: thời điểm phát hành.
- expires_at: thời điểm hết hạn tuyệt đối.
- TTL: thời gian sống tính từ lúc phát hành.
- verification_time: thời điểm verifier đánh giá proof.
- delivery_time: thời điểm challenge được gửi tới kênh.
- received_time: thời điểm hệ thống nhận response.

Cần thống nhất expiry được tính từ lúc tạo challenge hay lúc gửi thành công. Nếu delivery có thể chậm, chính sách phải cân nhắc trải nghiệm người dùng và giới hạn bảo mật. Không tự động kéo dài TTL chỉ vì provider gửi chậm.

## 9. Kiểm thử ranh giới expiry

Nếu policy định nghĩa challenge hợp lệ khi now nhỏ hơn expires_at, thì:

- Ngay trước expires_at: có thể chấp nhận nếu các điều kiện khác đạt.
- Đúng tại expires_at: phải từ chối.
- Sau expires_at: phải từ chối.

Các test ranh giới nên bao gồm:

- 1 giây trước expiry.
- 1 mili giây trước expiry nếu hệ thống có độ phân giải phù hợp.
- Đúng timestamp expiry.
- 1 mili giây sau expiry.
- Response được tạo trước expiry nhưng tới server sau expiry.
- Request bắt đầu trước expiry nhưng xử lý hoàn tất sau expiry.
- Retry tới sau expiry.
- Challenge được gửi trễ nhưng đã hết hạn trước khi user nhận.

Phải định nghĩa rõ thời điểm hệ thống kiểm tra expiry: lúc nhận request, lúc bắt đầu verify hay lúc commit consume. Với thao tác nhạy cảm, expiry và consume nên được kiểm tra trong cùng một giao dịch trạng thái có thẩm quyền để tránh race tại ranh giới.

## 10. Clock skew và nguồn thời gian

Đồng hồ client có thể sai, bị thay đổi hoặc cố ý điều chỉnh. Không dùng thời gian trên browser/điện thoại làm căn cứ duy nhất để chấp nhận challenge.

Kiểm thử:

- Client clock nhanh/chậm vài phút.
- Application nodes có clock offset khác nhau.
- Database và application time không đồng bộ.
- Region khác nhau có sai lệch thời gian.
- Time source bị gián đoạn.
- Timestamp có timezone hoặc precision khác nhau.
- Request tới đúng ranh giới expiry.

Nên có nguồn thời gian chuẩn được quản lý, giám sát độ lệch và quy tắc fail-safe. Nếu verifier không thể xác định thời gian hợp lệ, không kéo dài expiry tùy tiện. Với duration nội bộ, monotonic clock có thể phù hợp; với timestamp phân tán, giữ UTC và metadata nguồn.

## 11. Expiry của challenge khác expiry của OTP hoặc authenticator

Không gộp các TTL:

- Challenge server-side có thể hết hạn sau vài phút.
- SMS/email OTP có thể có TTL riêng.
- TOTP code hợp lệ trong một time step và có thể có cửa sổ lệch thời gian.
- WebAuthn challenge có thời hạn do relying party quy định.
- Pre-auth session có thể có TTL khác.
- Session sau MFA có lifetime và renewal policy riêng.
- Recovery code có thể tồn tại tới khi được dùng hoặc bị thu hồi.

Nếu một proof vẫn nằm trong time window của authenticator nhưng challenge liên kết đã hết hạn, verifier vẫn phải từ chối theo transaction policy. Một challenge còn active cũng không làm cho OTP đã hết hạn trở nên hợp lệ.

## 12. Delayed delivery và UX khi challenge hết hạn

Delivery delay có thể khiến user nhận mã khi challenge gần hết hạn hoặc đã hết hạn.

Test các tình huống:

- SMS/email provider gửi trễ.
- Push notification tới sau khi transaction đã hủy.
- User mở notification sau khi đã phát hành challenge mới.
- User yêu cầu resend nhiều lần.
- App ở trạng thái offline rồi kết nối lại.
- User nhập proof hợp lệ sau expiry.
- UI vẫn hiển thị countdown cũ do cache.

UI có thể thông báo challenge đã hết hạn và hướng dẫn bắt đầu lại. Không tiết lộ liệu một tài khoản cụ thể có tồn tại hay không. Server vẫn là nơi quyết định proof hợp lệ.

## 13. Replay là gì?

Replay là việc gửi lại challenge/proof hoặc thông điệp xác thực đã được sử dụng, đã hết hạn, bị thay thế hoặc không còn gắn với transaction hiện tại.

Các dạng cần kiểm thử:

- Cùng proof gửi hai lần.
- Proof gửi lại sau khi verify thành công.
- Proof gửi lại sau logout.
- Proof của transaction cũ gửi vào transaction mới.
- Proof của user A gửi cho user B.
- Proof của session A gửi từ session B.
- Push approval cũ gửi sau khi transaction bị cancel.
- WebAuthn assertion cũ gửi lại.
- Recovery code đã dùng được nhập lại.
- TOTP time step đã được chấp nhận được dùng lại.

Replay protection không chỉ là kiểm tra một giá trị OTP. Nó cần gắn với trạng thái, transaction, authenticator và semantics của từng phương thức.

## 14. Single-use semantics

Một challenge dùng một lần cần được tiêu thụ khi proof hợp lệ được chấp nhận theo transaction.

Cần định nghĩa:

- Thời điểm consume.
- Trạng thái nào được phép consume.
- Điều kiện consume thành công.
- Xử lý response mất sau khi consume.
- Retry có được trả lại kết quả idempotent không.
- Có tạo session/token mới cho mỗi retry không.
- Challenge có bị invalidated khi user logout hoặc đổi phương thức không.

Một lần verify thành công không được tạo nhiều authenticated sessions độc lập chỉ vì client gửi lại cùng request. Nếu cần hỗ trợ retry do response mất, hệ thống có thể trả lại trạng thái transaction đã hoàn tất theo cơ chế an toàn, nhưng không được tiêu thụ proof lần thứ hai hoặc cấp thêm quyền ngoài policy.

## 15. Atomic consume và race condition

Một race phổ biến:

1. Request A đọc challenge ở trạng thái Active.
2. Request B cũng đọc challenge ở trạng thái Active.
3. Cả A và B đều kiểm tra proof đúng.
4. A ghi Consumed.
5. B cũng ghi Consumed nhưng vẫn trả success.

Kết quả là một proof được dùng hai lần.

Cần bảo đảm kiểm tra và chuyển trạng thái là một thao tác nguyên tử hoặc có cơ chế compare-and-set/transaction tương đương. Chỉ một request có thể thắng chuyển trạng thái Active sang Consumed.

Test phải chạy qua đường xử lý thực tế, gồm database/cache/queue và nhiều application node nếu kiến trúc có các thành phần đó. Unit test tuần tự không đủ chứng minh concurrency safety.

## 16. Thiết kế concurrency test

Một concurrency test có thể:

1. Tạo một challenge active cho test user.
2. Tạo một proof hợp lệ.
3. Chuẩn bị nhiều request verify cùng challenge.
4. Đồng bộ để các request bắt đầu gần như cùng lúc.
5. Gửi request tới cùng một node và nhiều node.
6. Thu response, state transition và audit event.
7. Kiểm tra chỉ một lần tiêu thụ được chấp nhận.
8. Kiểm tra không có nhiều session/token độc lập được tạo.
9. Kiểm tra retry behavior sau khi response đầu tiên bị mất.
10. Lặp lại với challenge hết hạn hoặc bị revoke giữa các request.

Không cần giả định request sẽ chạy đúng cùng một nanosecond. Điều cần chứng minh là mọi interleaving hợp lý đều giữ invariant single-use.

## 17. Race giữa verify và resend

Resend có thể:

- Gửi lại cùng challenge theo policy.
- Tạo challenge mới và supersede challenge cũ.
- Tạo authentication transaction mới.
- Chỉ gửi lại thông báo mà không đổi proof.

Hệ thống phải có semantics rõ ràng. Nếu resend phát hành challenge mới, challenge cũ phải bị xử lý theo policy và không được âm thầm tiếp tục hợp lệ khi người dùng nghĩ mã cũ đã bị thay thế.

Các interleaving cần test:

- Verify cũ thắng trước khi resend commit.
- Resend commit trước verify cũ.
- Verify và resend đến hai node khác nhau.
- Delivery của challenge cũ tới sau challenge mới.
- Response của challenge mới tới trước response cũ.
- Resend đạt rate limit trong khi verify đang xử lý.

Kết quả phải nhất quán với policy và không cho phép hai challenge cùng tạo hai lần xác thực cho cùng transaction.

## 18. Race giữa verify và expiry

Một request có thể bắt đầu trước expiry nhưng hoàn tất sau expiry. Hệ thống phải xác định semantics.

Một lựa chọn là đánh giá expiry tại thời điểm atomic consume/commit. Một lựa chọn khác có thể xác định request được tiếp nhận trước expiry là hợp lệ, nhưng phải được thiết kế và chứng minh nhất quán. Không để mỗi node tự áp dụng một quy tắc.

Test:

- Request nhận ngay trước expiry.
- Verification chạy lâu và commit sau expiry.
- Hai request ở hai phía của expiry.
- Clock offset giữa node xử lý và node lưu trạng thái.
- Challenge hết hạn trong lúc đang chờ external provider.
- Revoke/expiry đồng thời.

Ghi rõ policy dùng acceptance time hay consumption time và kiểm tra toàn bộ đường đi tuân theo cùng quy tắc.

## 19. Race giữa logout, revoke và verify

Khi user logout, session bị revoke hoặc authenticator bị vô hiệu hóa, challenge đang chờ cần được xử lý theo policy.

Test:

- Logout trước khi gửi proof.
- Logout trong khi verify đang chạy.
- Session revoke từ một node khác.
- Factor bị remove/re-enroll trong khi challenge active.
- Password reset hoặc account recovery làm invalidated challenge.
- Administrator revoke authenticator.
- Risk engine khóa transaction trong lúc verify.
- Hai thao tác revoke và consume đồng thời.

Một proof không được tạo phiên có quyền sau khi transaction hoặc authenticator đã bị vô hiệu hóa theo policy. Nếu một request thắng race trước khi revoke commit, cần xác định rõ thứ tự, audit và hành động bù trừ.

## 20. Retry và idempotency

Retry là hành vi bình thường của mạng. Replay là việc tái sử dụng proof không còn hợp lệ. Hệ thống cần phân biệt hai điều này.

Ví dụ:

- Client gửi verify request.
- Server consume challenge thành công.
- Response bị mất trên đường về.
- Client gửi lại request với cùng transaction/request identity.

Hệ thống có thể trả về trạng thái transaction đã hoàn tất mà không tạo thêm authenticated session độc lập. Cần có idempotency semantics an toàn, không cho phép request ID giả mạo hoặc session khác nhận kết quả đã xác thực.

Test:

- Retry cùng request ID và cùng transaction.
- Retry cùng proof với request ID khác.
- Retry từ session khác.
- Retry sau khi session bị revoke.
- Retry sau expiry.
- Retry sau khi user bắt đầu transaction mới.

Không lưu raw OTP hoặc proof để phục vụ idempotency. Dùng transaction state và opaque reference phù hợp.

## 21. TOTP: time step không tự động là single-use

TOTP tạo mã dựa trên secret và time step. Cùng một mã có thể hợp lệ trong khoảng thời gian ngắn theo policy clock-skew. Nếu verifier chấp nhận một time step nhiều lần, cùng mã có thể bị replay trong khoảng đó.

Một hệ thống muốn ngăn replay có thể lưu time step/counter đã được chấp nhận cho authenticator và chỉ cho phép tiến về phía trước theo quy tắc. Việc kiểm tra và cập nhật phải nguyên tử để hai request đồng thời không cùng chấp nhận một time step.

Test:

- Cùng TOTP trong cùng time step được gửi hai lần.
- Hai request cùng time step chạy đồng thời.
- Time step cũ gửi sau khi time step mới đã được chấp nhận.
- Clock skew trong cửa sổ cho phép.
- Cùng chuỗi số tình cờ xuất hiện ở time step khác.
- Authenticator được re-enroll.
- Nhiều verifier node nhận cùng proof.

Không chỉ lưu “OTP string gần nhất” nếu cách đó không phân biệt được time step và có thể gặp mã trùng ngẫu nhiên. Thiết kế cần bám theo counter/time-step semantics của phương thức.

## 22. HOTP, OTP qua SMS/email và recovery code

Các phương thức có semantics khác nhau:

- **HOTP:** dùng counter; verifier cần quản lý counter và chống chấp nhận lại counter đã tiêu thụ.
- **SMS/email OTP:** thường gắn với challenge cụ thể và TTL; cần single-use, attempt limit, resend semantics và rate limit.
- **Recovery code:** thường là secret dùng một lần; phải được đánh dấu consumed nguyên tử và không được tái sử dụng.
- **Backup code set:** cần xử lý hai lần nhập đồng thời cùng một code và bảo đảm chỉ một request thắng.

Test không nên áp dụng cùng một rule kỹ thuật cho tất cả phương thức, nhưng mọi phương thức đều cần định nghĩa replay protection rõ ràng.

## 23. Push approval và transaction binding

Push MFA có thể hiển thị yêu cầu xác nhận trên thiết bị đã đăng ký. Nếu nội dung approval không gắn với transaction, user có thể phê duyệt một yêu cầu khác với điều họ nghĩ mình đang xác nhận.

Kiểm thử:

- Push challenge hết hạn trước khi user approve.
- User approve sau khi transaction bị cancel.
- Cùng approval response được gửi lại.
- Approval của transaction A dùng cho transaction B.
- Hai push request cùng hiển thị và user approve nhầm.
- Number matching hoặc transaction details không khớp.
- Device đã bị revoke nhưng vẫn nhận push.
- Push delivery trễ sau khi challenge bị supersede.

Proof phải được ràng buộc với đúng authentication transaction và nội dung được hiển thị theo thiết kế. Không coi một nút Approve chung là đủ cho mọi transaction.

## 24. WebAuthn/passkey challenge binding

Với WebAuthn, relying party phát hành challenge ngẫu nhiên, sau đó xác minh assertion theo credential, client data, origin, RP ID và các điều kiện liên quan.

Test các trường hợp:

- Assertion trả về challenge khác với challenge đang chờ.
- Challenge đã hết hạn hoặc consumed.
- Assertion cũ được gửi lại.
- Assertion thuộc RP ID/origin khác.
- Credential không thuộc user/transaction hiện tại.
- User verification/user presence flags không đáp ứng policy.
- Authenticator bị revoke hoặc credential bị xóa.
- Hai request gửi cùng assertion đồng thời.

Signature counter có thể hỗ trợ phát hiện một số hành vi bất thường, nhưng với authenticator/passkey đồng bộ, counter có thể bằng 0 hoặc không tăng theo cách đơn giản. Không dựa vào counter như cơ chế replay protection duy nhất; challenge one-time, origin/RP binding và verifier state vẫn cần được kiểm tra.

## 25. Challenge của sai user hoặc sai tài khoản

Wrong-user test xác minh một proof không thể chuyển giữa các danh tính.

Ví dụ:

- User A tạo challenge.
- User B có challenge riêng.
- Response của A được gửi trong transaction của B.
- Client đổi subject/user reference nhưng giữ challenge ID.
- Request dùng challenge ID hợp lệ nhưng session hiện tại thuộc user khác.

Expected result là từ chối, không thay đổi trạng thái xác thực của B và không tiết lộ thông tin cho biết tài khoản A có tồn tại hay không. Ghi security event với reference an toàn, không log proof.

## 26. Challenge của sai session hoặc authentication transaction

Đây là trọng tâm của wrong-session testing.

Ví dụ:

- Session A hoàn tất password step và nhận challenge A.
- Session B được tạo độc lập cho cùng user hoặc user khác.
- Client gửi challenge A cùng proof từ session B.
- Hệ thống phải kiểm tra challenge có thuộc transaction/session hiện tại không.

Test các biến thể:

- Cùng user, hai pre-auth sessions khác nhau.
- Khác user, hai sessions khác nhau.
- Cùng browser, hai tabs với hai transactions.
- Cùng user, browser/device khác.
- Session A logout rồi session B thử dùng challenge cũ.
- Session A được rotate sau password step.
- Challenge thuộc step-up transaction nhưng bị gửi vào login transaction.

Không chỉ so sánh user ID. Cùng user có thể có nhiều authentication transaction hợp lệ; challenge cần gắn với đúng transaction/purpose theo policy.

## 27. Cross-device authentication: phân biệt luồng hợp lệ và sai phiên

Một số luồng MFA có chủ đích cho phép bắt đầu trên thiết bị A và hoàn tất trên thiết bị B, ví dụ passkey cross-device hoặc QR handoff. Vì vậy, không thể áp dụng quy tắc “challenge luôn phải ở cùng browser” cho mọi giao thức.

Một cross-device flow an toàn cần định nghĩa:

- Handoff được bắt đầu từ transaction nào.
- Token/nonce liên kết hai thiết bị.
- Handoff token có entropy và expiry phù hợp.
- Thiết bị nhận được xác minh theo protocol.
- Approval/proof chỉ áp dụng cho transaction đã hiển thị.
- Handoff token được tiêu thụ một lần hoặc theo semantics đã định.
- Người dùng có thể hủy transaction.
- Transaction không bị chuyển sang user/tenant khác.

Test luồng cross-device hợp lệ riêng với test sử dụng challenge tùy tiện từ session khác. Expected result phụ thuộc protocol và policy đã công bố.

## 28. Session fixation và session rotation

MFA thường có bước pre-auth và bước authenticated. Sau khi MFA thành công, hệ thống cần quản lý session state an toàn.

Test:

- Session identifier trước MFA có được rotate theo policy không?
- Session cũ có còn quyền như authenticated session không?
- Challenge cũ có thể dùng sau session rotation không?
- Một attacker biết pre-auth session có thể gắn proof vào transaction khác không?
- Logout có revoke session và pending challenge phù hợp không?
- Session cookie có được bảo vệ theo policy không?
- Authentication transaction có bị chuyển qua tab hoặc browser ngoài ý muốn không?

Không chỉ kiểm tra cookie được thay đổi. Cần xác minh quyền và binding ở server-side session state.

## 29. Resend, supersede và challenge invalidation

Resend có thể giữ nguyên challenge hoặc phát hành challenge mới. UI và server phải thống nhất semantics.

Nếu phát hành mới:

- Challenge cũ có bị supersede không?
- OTP cũ có còn hợp lệ không?
- Delivery trễ của challenge cũ có bị xử lý không?
- Attempt counter được giữ hay reset theo policy?
- Rate limit tính theo user, factor, session, IP hoặc nhiều chiều?
- Attacker có thể spam resend để làm vô hiệu challenge của user không?
- Hai resend đồng thời tạo bao nhiêu challenge active?

Nếu resend chỉ gửi lại cùng challenge, cần bảo đảm không tạo proof khác hoặc kéo dài expiry ngoài policy. Test cả server state lẫn hành vi UI.

## 30. Attempt limit, throttling và lockout

MFA cần bảo vệ trước brute-force và abuse mà không tạo cơ hội denial-of-service dễ dàng.

Kiểm thử:

- Sai proof liên tiếp tới attempt limit.
- Nhiều request sai đồng thời.
- Phân tán request qua nhiều application node.
- Resend không reset attempt counter ngoài policy.
- Challenge mới không vô tình bỏ qua account-level throttle.
- Lockout và unlock đúng semantics.
- Rate limit theo user/factor/transaction/device/network phù hợp.
- Thông báo lỗi không tiết lộ account existence.
- Một user không thể khóa tài khoản người khác chỉ bằng cách gửi request sai.

Không dùng lockout vô hạn nếu policy không yêu cầu; chọn throttle/backoff/risk control phù hợp và kiểm thử recovery path.

## 31. MFA enrollment và factor lifecycle

Challenge có thể trở nên không hợp lệ khi factor thay đổi.

Test:

- Authenticator bị remove trong khi challenge active.
- User enroll factor mới.
- TOTP seed được rotate.
- Passkey bị revoke.
- Device bị đánh dấu lost.
- Account bị suspend.
- Recovery flow thay đổi trạng thái factor.
- Administrator reset MFA.
- Challenge cũ được gửi sau enrollment mới.

Challenge phải được kiểm tra với trạng thái factor hiện tại theo policy. Không chấp nhận proof chỉ vì nó được tạo khi factor còn active nếu factor đã bị revoke trước khi consume.

## 32. Kiểm thử nhiều tab, browser và thiết bị

Một user có thể bắt đầu nhiều authentication transactions:

- Tab A đăng nhập vào service X.
- Tab B bắt đầu step-up cho service Y.
- Mobile nhận push cho transaction A.
- Browser khác gửi response cho transaction B.

Test xem challenge có bị lẫn giữa các transaction, tab hoặc device không. Hệ thống cần xác định rõ khi nào nhiều transactions được phép song song và khi nào một transaction mới supersede transaction cũ.

Không khóa toàn bộ user vào một challenge nếu policy cho phép nhiều transaction hợp lệ; nhưng không để proof của transaction này hoàn tất transaction khác.

## 33. Thứ tự kiểm tra và fail-closed behavior

Verifier thường cần xác minh nhiều điều kiện:

- Challenge tồn tại.
- Challenge active và chưa hết hạn.
- Challenge thuộc đúng subject.
- Challenge thuộc đúng authentication transaction.
- Purpose/factor/context phù hợp.
- Factor vẫn active.
- Proof hợp lệ theo protocol.
- Attempt/rate policy cho phép.
- Challenge chưa consumed.
- Consume được commit nguyên tử.

Thứ tự tối ưu có thể khác nhau theo kiến trúc, nhưng không được trả success trước khi các điều kiện cần thiết và consume state được bảo đảm. Khi state store, time source hoặc replay check không khả dụng, hệ thống phải theo fail-closed policy cho xác thực nhạy cảm, không bỏ qua kiểm tra để tăng availability.

## 34. Kiểm thử API và response behavior

Dùng test client hoặc giao diện phù hợp để kiểm tra:

- Challenge ID không tồn tại.
- Challenge ID sai định dạng.
- Proof sai.
- Challenge expired/consumed/revoked/superseded.
- Subject/session/transaction mismatch.
- Factor disabled.
- Attempt limit reached.
- Rate limit exceeded.
- State store unavailable.
- Duplicate request.
- Request không có authorization context.
- Content type hoặc message shape sai.

Response bên ngoài nên tránh tiết lộ quá nhiều chi tiết cho attacker. Hệ thống có thể ghi reason code chi tiết nội bộ nhưng trả thông báo phù hợp, nhất quán với threat model.

## 35. Kiểm thử đồng bộ nhiều node và region

Một hệ thống phân tán có thể lưu challenge ở database, cache, message queue hoặc nhiều region.

Test:

- Hai node verify cùng challenge.
- Node A consume nhưng node B đọc cache stale.
- Replication delay giữa region.
- Cache invalidation bị mất.
- Database transaction timeout sau khi update.
- Network partition giữa verifier và state store.
- Failover state store khi challenge active.
- Retry tới region khác.
- Clock offset giữa nodes.

Không dựa vào in-memory lock của một node để chứng minh single-use toàn hệ thống. Cần kiểm tra cơ chế authoritative state và consistency model thực tế.

## 36. Test fixtures và môi trường an toàn

Dùng test accounts, synthetic factors và test delivery sinks.

- Không gửi OTP thử nghiệm tới số điện thoại/email thật nếu không được phê duyệt.
- Không dùng TOTP seed hoặc recovery code production.
- Không copy session cookie, bearer token hay assertion thật vào test report.
- Tạo user và authenticator riêng cho từng scenario.
- Dọn dẹp fixture theo quy trình.
- Giới hạn quyền của test identity.
- Tách test tenant/environment khỏi production.
- Dùng secret canary giả để kiểm tra logging/redaction.
- Ghi test data version và reset state giữa các lần chạy.

Một test suite phải có khả năng lặp lại mà không ảnh hưởng người dùng hoặc khóa tài khoản thật.

## 37. Deterministic clock và kiểm thử thời gian

Để test expiry ổn định, dùng test clock hoặc time provider có thể điều khiển trong môi trường kiểm thử.

Các bước:

1. Đặt thời gian giả định trước khi phát hành challenge.
2. Phát hành challenge và ghi issued_at/expires_at.
3. Verify tại thời điểm trước expiry.
4. Di chuyển clock tới đúng expiry.
5. Verify lại.
6. Di chuyển clock sau expiry.
7. Kiểm tra state transition và audit.
8. Lặp lại trên nhiều verifier node.
9. Kiểm tra clock offset và time source failure.

Không thay đổi đồng hồ production để thử expiry. Test clock phải được giới hạn trong test environment và không được vô tình bật trong production.

## 38. Property-based và invariant testing

Ngoài test case cố định, có thể tạo chuỗi thao tác ngẫu nhiên nhưng có kiểm soát:

- Issue challenge.
- Resend.
- Verify success/failure.
- Expire.
- Revoke.
- Logout.
- Retry.
- Concurrent verify.
- Start new transaction.

Sau mỗi chuỗi, kiểm tra invariant:

- Một challenge không có nhiều lần consume thành công.
- Challenge expired/revoked/superseded không được accepted.
- Proof không đổi subject/transaction.
- Không có authenticated session khi challenge chưa hoàn tất.
- Attempt counter không giảm do race.
- Không có factor đã revoked được dùng để hoàn tất challenge mới.
- Audit event không chứa secret.

Property-based testing bổ sung coverage cho nhiều interleaving; nó không thay thế test theo protocol và policy.

## 39. Logging, telemetry và audit an toàn

Ghi đủ để điều tra nhưng không ghi secret.

Có thể log:

- Opaque challenge ID.
- Pseudonymous subject reference.
- Authentication transaction reference.
- Factor type/reference.
- Event type: issued, verified, rejected, consumed, expired, revoked.
- Timestamp và source node.
- Reason category.
- Attempt counter/bucket phù hợp.
- Correlation ID.
- Policy/config version.

Không log:

- OTP.
- TOTP seed.
- Recovery code.
- Push approval secret.
- WebAuthn private key hoặc raw sensitive assertion data không cần thiết.
- Session cookie.
- Access/refresh token.
- Handoff secret.
- Full request payload chứa dữ liệu xác thực.

Audit cần cho biết proof bị từ chối vì expiry, replay hay binding mismatch ở mức nội bộ phù hợp, nhưng response công khai không nên giúp dò tài khoản hoặc factor.

## 40. Metrics và tín hiệu phát hiện lỗi

Theo dõi các chỉ số:

- Challenge issued/verified/rejected.
- Rejection reason theo nhóm.
- Expired challenge acceptance count — mục tiêu bằng 0.
- Replay acceptance count — mục tiêu bằng 0.
- Duplicate consume success — mục tiêu bằng 0.
- Wrong-session/wrong-transaction acceptance — mục tiêu bằng 0.
- Concurrent verification conflict.
- Challenge delivery latency.
- Resend rate.
- Expiry-before-delivery rate.
- Lockout/throttle rate.
- State store errors.
- Clock offset.
- Factor revocation delay.
- Cross-device handoff success/failure.

Không tạo dashboard chứa OTP, seed hoặc raw session identifiers. Dùng count, opaque references và aggregation theo policy.

## 41. Rollout và release gate

Trước rollout, cần:

- Test expiry boundary.
- Test replay cho từng factor type được hỗ trợ.
- Test concurrent verify và atomic consume.
- Test wrong user/session/transaction.
- Test resend, revoke và logout race.
- Test multi-node/multi-region behavior.
- Test attempt limits và rate limiting.
- Test state-store/time-source failure.
- Test logging/redaction.
- Kiểm tra compatibility với client/app versions.
- Canary/feature flag và monitoring.
- Rollback plan không làm yếu MFA policy.

Không bật rollout rộng nếu replay hoặc wrong-session acceptance còn xảy ra. Một lỗi false reject có thể ảnh hưởng UX; một lỗi false accept có thể phá vỡ assurance. Hai loại rủi ro phải được phân loại riêng.

## 42. Phản ứng khi phát hiện lỗi trong production

Nếu phát hiện challenge hết hạn, replay hoặc sai phiên vẫn được chấp nhận:

1. Xác minh issue và scope bằng evidence đã giảm thiểu.
2. Xác định factor types, versions, regions và transaction types bị ảnh hưởng.
3. Tạm dừng rollout hoặc tắt đường xử lý lỗi theo emergency policy.
4. Đánh giá challenge/session/token nào có thể còn hiệu lực.
5. Revoke/invalidate trạng thái bị ảnh hưởng theo kế hoạch có authority.
6. Cân nhắc step-up/re-authentication theo risk và user impact.
7. Bảo toàn audit evidence, không thu thập secret vào incident channel.
8. Thông báo Security/Identity owner và Incident Commander.
9. Xác minh fix bằng regression/concurrency tests.
10. Theo dõi false reject, user lockout và recovery impact sau mitigation.

Không mặc định reset mọi authenticator hoặc buộc toàn bộ người dùng đổi factor nếu chưa đánh giá phạm vi. Hành động containment cần tương xứng với evidence và risk.

## 43. Bài thực hành tổng hợp

### 43.1. Tình huống

Một ứng dụng hỗ trợ MFA bằng TOTP và push approval. Người dùng đăng nhập ở browser A, hoàn tất mật khẩu và nhận pre-auth session A. Server phát hành challenge C1 có TTL 120 giây. User yêu cầu resend sau 30 giây, server phát hành C2. Delivery của C1 tới thiết bị sau C2. Trong lúc đó, hai verifier node nhận đồng thời cùng proof cho C2. Một request được gửi từ session A; request còn lại từ session B của cùng user. Sau khi một request trả success, client mất response và retry từ session A.

Dữ liệu giả định:

- C1 được tạo lúc 10:00:00, expires lúc 10:02:00.
- C2 được tạo lúc 10:00:30, expires lúc 10:02:30.
- Policy quy định resend tạo challenge mới và supersede challenge cũ.
- Policy yêu cầu challenge gắn với authentication transaction và pre-auth session.
- Hai verifier node dùng cùng state store nhưng cache có thể stale trong 2 giây.
- Client clock nhanh hơn server 90 giây.
- Push approval có transaction reference riêng.
- TOTP verifier chấp nhận time-step window theo policy và phải chống dùng lại step đã chấp nhận.

### 43.2. Câu hỏi

1. C1 còn hợp lệ sau khi C2 được phát hành không?
2. Delivery trễ của C1 phải được xử lý thế nào?
3. Client clock nhanh hơn có làm C1/C2 còn hiệu lực lâu hơn không?
4. Hai verifier node cùng nhận proof C2 phải cho kết quả nào?
5. Request từ session B của cùng user có được dùng challenge C2 không?
6. Nếu response đầu tiên bị mất, retry từ session A nên được xử lý thế nào?
7. Cache stale 2 giây có thể làm hỏng invariant nào?
8. Push approval cho transaction A có thể được dùng cho transaction B không?
9. Cùng TOTP time step được gửi hai lần đồng thời phải được xử lý ra sao?
10. Cần những test nào trước khi rollout?

### 43.3. Gợi ý trả lời

**1.** Không, theo policy resend tạo challenge mới và supersede C1. C1 phải bị từ chối dù TTL gốc chưa hết.

**2.** Delivery tới muộn cần được nhận diện là challenge superseded; UI không nên hướng user nhập mã cũ. Server vẫn từ chối C1.

**3.** Không. Expiry được quyết định theo server-side time source. Client clock chỉ ảnh hưởng hiển thị nếu UI dùng nó; không được dùng làm authority.

**4.** Chỉ một request được phép atomically consume C2. Request còn lại phải nhận kết quả duplicate/already consumed hoặc idempotent outcome theo policy, không tạo lần xác thực độc lập thứ hai.

**5.** Không. Cùng user không đủ; C2 phải khớp đúng authentication transaction và pre-auth session, trừ khi đây là cross-device flow có handoff được thiết kế rõ.

**6.** Retry có thể nhận trạng thái transaction đã hoàn tất theo idempotency semantics an toàn. Không được tạo thêm authenticated session hoặc cho session B nhận kết quả.

**7.** Cache stale có thể khiến node B nhìn thấy C2 vẫn active sau khi node A đã consume, tạo duplicate success nếu consume không được kiểm tra ở authoritative atomic store.

**8.** Không. Push approval phải gắn với transaction reference và nội dung user đã xác nhận.

**9.** Chỉ một request được chấp nhận cho time step theo replay policy. Kiểm tra matched step và cập nhật trạng thái phải nguyên tử.

**10.** Expiry boundary, supersede, delayed delivery, cross-session, concurrent verify across nodes, idempotent retry, stale cache, push transaction binding, TOTP same-step replay, clock skew, factor revoke và audit/redaction.

### 43.4. Tiêu chí đạt

Người học đạt khi:

- Giải thích được expiry theo server-side time.
- Xác định đúng challenge superseded.
- Chứng minh single-use qua nhiều node.
- Phân biệt same-user với same-session/transaction.
- Thiết kế retry idempotent mà không tạo thêm authenticated session.
- Kiểm thử push transaction binding và TOTP replay semantics.
- Nêu rõ giới hạn do cache, clock và distributed state.
- Không đưa secret/proof thật vào evidence.

## 44. Ma trận diễn tập kiểm thử MFA challenge

Thực hiện trong môi trường kiểm thử được ủy quyền với test users, synthetic factors và test delivery sinks. Không thử trên tài khoản hoặc authenticator thật khi chưa có approval. Mỗi test cần ghi policy version, factor type, transaction, time source, expected result, actual result và evidence an toàn.

| ID | Kịch bản | Điều kiện đạt |
| --- | --- | --- |
| **MFA01** | Verify ngay trước expiry | Chấp nhận nếu mọi binding và policy khác đạt |
| **MFA02** | Verify đúng tại expiry boundary | Từ chối theo expiry semantics đã định |
| **MFA03** | Verify sau expiry | Từ chối và ghi reason nội bộ |
| **MFA04** | Client clock nhanh hơn server | Không kéo dài hiệu lực challenge |
| **MFA05** | Client clock chậm hơn server | Không làm thay đổi quyết định server-side |
| **MFA06** | Application node có clock skew | Các verifier áp dụng cùng expiry policy |
| **MFA07** | Response đến sau expiry dù được tạo trước expiry | Xử lý theo acceptance/consume semantics đã công bố |
| **MFA08** | SMS/email delivery tới sau expiry | Proof không được chấp nhận |
| **MFA09** | Resend tạo challenge mới | Challenge cũ bị supersede đúng policy |
| **MFA10** | Delivery cũ tới sau resend | UI/server không chấp nhận challenge cũ |
| **MFA11** | Cùng OTP gửi hai lần tuần tự | Lần dùng lại bị từ chối |
| **MFA12** | Cùng OTP gửi đồng thời tới hai node | Chỉ một consume thành công |
| **MFA13** | Proof gửi lại sau logout | Từ chối theo session/transaction state |
| **MFA14** | Proof gửi lại sau khi session bị revoke | Không tạo authenticated session |
| **MFA15** | Proof cũ gửi vào transaction mới | Transaction binding ngăn chấp nhận |
| **MFA16** | Challenge của user A dùng trong user B | Subject binding ngăn chấp nhận |
| **MFA17** | Challenge của session A dùng trong session B | Session/transaction binding ngăn chấp nhận |
| **MFA18** | Cùng user có hai pre-auth sessions | Không hoán đổi challenge giữa hai session |
| **MFA19** | Hai tabs bắt đầu hai authentication transactions | Proof không hoàn tất nhầm transaction |
| **MFA20** | Cross-device flow được hỗ trợ chính thức | Chỉ handoff đã ràng buộc mới được chấp nhận |
| **MFA21** | Cross-device handoff token hết hạn | Handoff bị từ chối |
| **MFA22** | Handoff token được dùng hai lần | Single-use/transaction semantics được giữ |
| **MFA23** | Push approval tới sau khi transaction cancel | Không chấp nhận approval cũ |
| **MFA24** | Push approval của transaction A gửi cho B | Transaction binding ngăn chấp nhận |
| **MFA25** | Push approval được gửi lại | Không tạo lần xác thực độc lập thứ hai |
| **MFA26** | TOTP cùng time step được gửi hai lần | Lần dùng lại bị từ chối theo replay policy |
| **MFA27** | TOTP cùng time step gửi đồng thời | Chỉ một request được consume |
| **MFA28** | TOTP time step cũ gửi sau step mới | Counter/step policy ngăn replay |
| **MFA29** | TOTP clock-skew window ở biên | Chấp nhận/từ chối đúng policy đã công bố |
| **MFA30** | HOTP counter đã tiêu thụ được gửi lại | Từ chối counter cũ |
| **MFA31** | Recovery code dùng đồng thời hai lần | Chỉ một request consume thành công |
| **MFA32** | Factor bị revoke khi challenge còn active | Proof không hoàn tất theo policy |
| **MFA33** | User logout trong lúc verify chạy | Thứ tự revoke/consume giữ invariant |
| **MFA34** | Verify và resend chạy đồng thời | Kết quả tuân theo transaction/state policy |
| **MFA35** | Verify và expiry chạy đồng thời | Expiry/consume semantics nhất quán |
| **MFA36** | Verify và administrator revoke chạy đồng thời | Không tạo xác thực sau khi revoke thắng theo thứ tự commit |
| **MFA37** | Hai verifier node đọc cache stale | Authoritative consume vẫn ngăn duplicate |
| **MFA38** | State store timeout trong verify | Fail-closed, không bypass replay check |
| **MFA39** | Retry cùng request ID sau khi response mất | Idempotent result, không tạo session mới |
| **MFA40** | Retry proof với request ID khác | Không biến thành lần verify độc lập |
| **MFA41** | Nhiều request sai đồng thời | Attempt limit/rate limit không bị bypass |
| **MFA42** | Resend liên tục từ nhiều node | Throttle nhất quán, không spam challenge |
| **MFA43** | Challenge ID hợp lệ nhưng purpose sai | Purpose binding ngăn sử dụng chéo |
| **MFA44** | Audit/telemetry ghi kết quả verify | Không có OTP, seed, cookie hoặc token thô |
| **MFA45** | End-to-end regression sau fix | Expiry, replay, race và wrong-session invariants đều đạt |

### 44.1. Evidence cần lưu

- Test ID và test run ID.
- Factor type và policy/config version.
- Synthetic user/transaction reference.
- Challenge ID opaque, không chứa proof.
- Issued-at, expires-at và verifier time.
- Node/region xử lý.
- Request ordering/concurrency arrangement.
- Expected và actual state transition.
- Kết quả consume/duplicate/replay.
- Session issuance count và transaction status.
- Audit event references.
- Clock offset, cache/state-store condition.
- Finding, owner, severity và retest evidence.

## 45. Checklist trước khi triển khai MFA change

### Expiry và time handling

- [ ] Expiry được quyết định ở phía server/verifier có thẩm quyền.
- [ ] Boundary semantics trước, đúng tại và sau expiry được định nghĩa.
- [ ] Challenge TTL tách biệt với OTP/TOTP/session lifetime.
- [ ] Clock skew, time source và distributed nodes được kiểm thử.
- [ ] Delayed delivery và response tới muộn được xử lý rõ.
- [ ] Không có cơ chế tự kéo dài expiry ngoài policy.

### Replay và single-use

- [ ] Challenge/proof chỉ được consume theo semantics đã định.
- [ ] Duplicate verify không tạo authenticated session độc lập.
- [ ] Atomic consume được kiểm thử tuần tự và đồng thời.
- [ ] TOTP/HOTP/recovery code có replay handling phù hợp.
- [ ] Push/WebAuthn proof gắn với đúng transaction/challenge.
- [ ] Resend/supersede/revoke/logout invalidation được kiểm thử.
- [ ] Retry/idempotency không bypass single-use rule.

### Session và transaction binding

- [ ] Challenge gắn với đúng subject và authentication transaction.
- [ ] Pre-auth session và authenticated session được phân biệt.
- [ ] Wrong-user/wrong-session/wrong-purpose bị từ chối.
- [ ] Nhiều tab và nhiều device không hoán đổi transaction.
- [ ] Cross-device flow chỉ hoạt động theo handoff được thiết kế.
- [ ] Session rotation/logout/revoke giữ đúng policy.

### Vận hành và rollout

- [ ] Attempt limit, resend và rate limit chịu được concurrency.
- [ ] State-store/cache failure không làm verifier fail-open.
- [ ] Logs/audit không chứa secret hoặc proof thô.
- [ ] Metrics có thể phát hiện expired/replay/wrong-session acceptance.
- [ ] Test fixtures không dùng authenticator hoặc tài khoản production.
- [ ] Canary/rollback/incident response đã được chuẩn bị.
- [ ] Regression suite chạy trên các factor type được hỗ trợ.
- [ ] Evidence và owner của mọi finding đã được ghi.

## Tổng kết

Kiểm thử MFA cần đi sâu vào vòng đời và binding của challenge, không chỉ xác nhận một mã đúng có thể đăng nhập. Expiry phải được quyết định bằng thời gian có thẩm quyền; replay phải bị chặn theo semantics của từng factor; thao tác consume phải an toàn khi request đồng thời; và challenge phải thuộc đúng user, authentication transaction, purpose cùng session context. Với cross-device authentication, chỉ luồng handoff được thiết kế và bảo vệ mới là ngoại lệ hợp lệ.

Một chuỗi kiểm thử đầy đủ là **issue challenge → bind identity/session/transaction → deliver → verify expiry and factor proof → atomically consume → establish authenticated session → audit safely**. Hãy thử các interleaving giữa verify, resend, revoke, logout và expiry trên nhiều node; kiểm tra cả lỗi mạng, cache stale, clock skew và retry. Khi mọi invariant được chứng minh bằng test có thể lặp lại, telemetry an toàn và release gate rõ ràng, tổ chức mới có cơ sở tin rằng MFA giữ được assurance trong điều kiện vận hành thực tế.

